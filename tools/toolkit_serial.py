#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Host-side companion to the public Toolkit Serial tab. No serial I/O until pairing."""
import argparse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import queue
import re
import secrets
import stat
import threading
import time
from types import SimpleNamespace

import aw_serial

PORT = 2381
BLOCK = 65536
LOG = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,199}\.(?:session|timeline)")
ACTIVE = ("opening", "live", "closing")
QUIET = 10      # seconds without a word from the paired tab before a new code from the host may take its place


def log_info(folder, name):
    if not isinstance(name, str) or not LOG.fullmatch(name):
        raise ValueError("Select a serial transcript or timeline.")
    info = (folder / name).lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("Select a regular capture file.")
    return info


def recent(folder):
    logs = []
    for entry in folder.iterdir():
        try:
            info = log_info(folder, entry.name)
        except (OSError, ValueError):
            continue
        logs.append(dict(name=entry.name, size=info.st_size, mtime=info.st_mtime))
    return sorted(logs, key=lambda item: item["mtime"], reverse=True)[:100]


def read_log(folder, name, offset):
    info = log_info(folder, name)
    if type(offset) is not int or offset < -1:
        raise ValueError("Invalid byte offset.")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(folder / name, flags), "rb") as stream:
        opened = os.fstat(stream.fileno())
        if not os.path.samestat(info, opened) or not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1:
            raise ValueError("Capture changed. Select the file again.")
        size = opened.st_size
        start = max(0, size - BLOCK) if offset == -1 or offset > size else offset
        stream.seek(start)
        data = stream.read(min(BLOCK, size - start))
    return dict(text=data.decode("ascii", "replace"), start=start, offset=start + len(data), size=size)


class SerialHub:
    """One bridge worker owns the link. Browsers only follow its flushed files."""

    def __init__(self, logs, port=None, device=None):
        self.logs = Path(logs).resolve(strict=True)
        if not self.logs.is_dir():
            raise ValueError("Select a private capture folder.")
        if port is not None and (device or not 1 <= port <= 65535 or port == PORT):
            raise ValueError("Choose one serial target and a separate emulator port.")
        self.port, self.device = port, device
        self.target = "Linux tty" if device else (f"Emulator 127.0.0.1:{port}" if port else "")
        self.lock = threading.Lock()
        self.worker = None
        self.session = self.token = self.code = self.error = ""
        self.state = "idle"
        # The one command, and where it is: "" none, "pending" queued here, "in flight" handed to the bridge,
        # "cancelled" never sent. Read and changed only under the lock.
        self.command = self.stage = self.why = ""
        self.renew()

    def renew(self):
        if self.target:
            self.code = secrets.token_hex(6)
            self.expiry = time.monotonic() + 90
            print(f"Toolkit Serial · {self.target} · one-time code {self.code} (90 seconds)", flush=True)

    def quiet(self):
        """Under the lock. The paired tab of a running session has gone silent: reloaded, closed or suspended. The code
        printed on the host then pairs another tab with the same session; the old tab's key ends there."""
        return self.state in ("opening", "live") and time.monotonic() - self.last_seen > QUIET

    def connect(self, code):
        again = self.quiet()
        if not self.target or (self.state in ACTIVE and not again):
            raise ValueError("No available target.")
        if time.monotonic() >= self.expiry or not self.code or not secrets.compare_digest(self.code, code):
            self.renew()
            raise ValueError("Pairing refused or expired. Check the new code on the host.")
        self.code = ""
        self.token = secrets.token_hex(24)
        self.last_seen = time.monotonic()
        if again:       # the link, its logs and a command under way stay as they are
            return dict(token=self.token, session=self.session)
        self.inbox = queue.Queue(maxsize=1)
        name = datetime.now(timezone.utc).strftime("serial-%Y%m%dT%H%M%SZ-") + secrets.token_hex(4) + ".log"
        self.session = name + ".session"
        self.state, self.error = "opening", ""
        self.command = self.stage = self.why = ""
        args = SimpleNamespace(device=self.device, port=self.port, follow=str(self.logs / name),
                               version_report=False)
        self.worker = threading.Thread(target=self.run, args=(args,), name="serial-bridge")
        self.worker.start()
        return dict(token=self.token)

    def run(self, args):
        error = ""
        try:
            aw_serial.paired_terminal(args, None, self, aw_serial.TerminalInput(), [], None)
        except Exception as exc:
            # The HTTP client never sees host paths or tracebacks.
            error = f"Serial session ended ({type(exc).__name__}). Check the host and guest console."
            if isinstance(exc, aw_serial.CaptureIncomplete):
                error = "Command accepted. Console capture incomplete. Do not resend."
            print(error, exc, flush=True)
        finally:
            with self.lock:
                self.state = "error" if error else "closed"
                self.error, self.token = error, ""
                if self.stage == "in flight":
                    self.stage = ""
                self.renew()

    def end(self, why):
        """Under the lock. The end of the session cancels a command that the bridge has not taken, and no other."""
        self.state = "closing"
        if self.stage == "pending":
            self.stage, self.why = "cancelled", why

    def expire(self, now):
        """Under the lock, before refreshing the paired tab, pairing another or handing off the next command."""
        if self.state in ("opening", "live") and now - self.last_seen > 120:
            self.end("no contact from the paired tab")

    def cancelled(self):
        """Under the lock. The command cancelled before send in this session, or an empty string."""
        return self.command if self.stage == "cancelled" else ""

    def unsent(self):
        """The bridge's last question before it closes its logs: the cancelled command and why, or None. After it no
        command is taken. A session that nobody asked to end is one that the bridge itself has lost."""
        with self.lock:
            self.end("bridge error")
            return (self.command, self.why) if self.cancelled() else None

    def sendall(self, data):
        # terminal_pump writes and flushes the same bytes in .session before this call.
        pass

    def receive(self, timeout):
        # Entered only after the handshake and initial console poll have succeeded.
        with self.lock:
            if self.state == "opening":
                self.state = "live"
            if self.stage == "in flight":
                self.stage = ""  # The bridge is back for the next one.
            self.expire(time.monotonic())
            if self.state == "closing":
                return b"/quit\n"
        try:
            data = self.inbox.get(timeout=timeout)
        except queue.Empty:
            return None
        with self.lock:
            # Sent or cancelled is decided here, once: the session may have ended after the bytes left the queue.
            self.expire(time.monotonic())
            if self.stage != "pending":
                return b"/quit\n"
            self.stage = "in flight"
        return data

    def close(self):
        with self.lock:
            if self.state in ACTIVE:
                self.end("serial helper stopped")
            worker = self.worker
        if worker:
            worker.join()

    def api(self, action, data):
        if not isinstance(data, dict):
            raise ValueError("Expected a JSON object.")
        if action == "logs":
            return dict(logs=recent(self.logs))
        if action == "read":
            return read_log(self.logs, data.get("name"), data.get("offset", -1))
        with self.lock:
            key = data.get("token", "")
            owner = bool(self.token and isinstance(key, str) and key.isascii() and secrets.compare_digest(self.token, key))
            now = time.monotonic()
            # A slow console read may have kept the worker out of receive for the entire timeout. Looked at before every
            # status and connect, whoever asks: a takeover counts the old tab's silence, it never renews a session past it.
            if action in ("status", "connect") or (owner and action == "command"):
                self.expire(now)
            if action == "status":
                if owner and self.state in ("opening", "live"):
                    self.last_seen = now
                free = bool(self.target) and (self.state not in ACTIVE or self.quiet())
                if free and (not self.code or time.monotonic() >= self.expiry):
                    self.renew()
                return dict(state=self.state, target=self.target, session=self.session,
                            owner=owner, busy=self.stage in ("pending", "in flight"), error=self.error,
                            cancelled=self.cancelled(), pair=free)
            if action == "connect":
                code = data.get("code")
                if not isinstance(code, str) or not code.isascii():
                    raise ValueError("Use the code from the host window.")
                return self.connect(code)
            if not owner or self.state not in ("opening", "live"):
                raise ValueError("Only the paired tab can control this session.")
            if action == "disconnect":
                self.end("disconnect")
                return dict(closing=True, cancelled=self.cancelled())
            if action != "command" or self.state != "live" or self.stage:
                raise ValueError("Wait for the live session to be ready.")
            text = data.get("text")
            if not isinstance(text, str):
                raise ValueError("Expected one command.")
            aw_serial.validate_command(text)
            text = text.strip()
            if text.startswith("/") and text not in ("/state", "/version", "/history", "/link"):
                raise ValueError("Use /state, /version, /history or /link.")
            self.inbox.put_nowait(text.encode("ascii") + b"\n")
            self.command, self.stage = text, "pending"
            self.last_seen = now
            return dict(queued=True)



class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def allowed(self):
        return (self.client_address[0] == "127.0.0.1" and
                self.headers.get_all("Host") == [f"127.0.0.1:{self.server.server_port}"] and
                self.headers.get_all("Origin") == [self.server.origin])

    def respond(self, status, result):
        body = json.dumps(result, ensure_ascii=True).encode("ascii")
        self.send_response(status)
        if self.allowed():
            self.send_header("Access-Control-Allow-Origin", self.server.origin)
            self.send_header("Access-Control-Allow-Methods", "POST")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.respond(200 if self.allowed() else 403, {})

    def do_POST(self):
        if not self.allowed():
            return self.respond(403, {})
        if (self.headers.get_all("Content-Type") != ["application/json"] or "Transfer-Encoding" in self.headers
                or len(self.headers.get_all("Content-Length", [])) != 1 or
                not self.path.startswith("/") or self.path.count("/") != 1):
            return self.respond(400, {"error": "Expected a JSON request."})
        try:
            length = int(self.headers["Content-Length"])
            if not 0 < length <= 2048:
                raise ValueError("Invalid request size.")
            raw = self.rfile.read(length)
            if len(raw) != length:
                raise ValueError("Incomplete request.")
            result = self.server.hub.api(self.path[1:], json.loads(raw))
        except (json.JSONDecodeError, UnicodeError, RecursionError):
            return self.respond(400, {"error": "Invalid JSON."})
        except ValueError as exc:
            return self.respond(400, {"error": str(exc)})
        except OSError:
            return self.respond(404, {"error": "Capture unavailable. Refresh the log list."})
        return self.respond(200, result)


def make_server(hub, origin="http://localhost:8090", port=PORT):
    match = re.fullmatch(r"http://(?:127\.0\.0\.1|localhost):([1-9][0-9]{0,4})", origin)
    if not match or not 1 <= int(match[1]) <= 65535 or int(match[1]) == port:
        raise ValueError("Use the exact local Toolkit origin, e.g. http://localhost:8090")
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.origin, server.hub = origin, hub
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--logs", type=Path, required=True, help="private serial capture folder")
    parser.add_argument("--origin", default="http://localhost:8090", help="exact local Toolkit origin")
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--device", help="dedicated Linux serial tty")
    target.add_argument("--port", type=int, help="emulator TCP serial port on 127.0.0.1")
    args = parser.parse_args()
    try:
        args.logs.mkdir(mode=0o700, parents=True, exist_ok=True)
        hub = SerialHub(args.logs, args.port, args.device)
        with make_server(hub, args.origin) as server:
            print(f"Open {args.origin}/amiwind-toolkit/index.html?served=1#serial", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                hub.close()
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
