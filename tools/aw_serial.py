# SPDX-License-Identifier: GPL-3.0-or-later
"""Local serial console, script transfer and logs for one trusted debug session."""
import argparse
from contextlib import contextmanager
import os
import select
import time
import re
import secrets
import socket
import sys
import zlib

DUMP_HELD_BACK = ("the log dump is held back in this build; use log for a snapshot or log --follow FILE to keep "
                  "the console stream")


class Refused(ValueError):
    """Guest refused a framed request and the link is still synchronized."""


class DumpHeldBack(ValueError):
    """The log dump is held back in this build: refused before any request, file or folder."""


def hx(n):
    return f"{n:08x}".encode()


def frame(seq, op, payload=b""):
    body = hx(seq) + op + payload.hex().encode()
    return b"@" + body + b"*" + hx(zlib.crc32(body)) + b"\n"


def decode(line):
    if len(line) < 20 or line[:1] != b"@" or line[-10:-9] != b"*" or line[-1:] != b"\n":
        raise ValueError("bad serial frame")
    if hx(zlib.crc32(line[1:-10])) != line[-9:-1]:
        raise ValueError("bad serial checksum")
    return int(line[1:9], 16), line[9:10], bytes.fromhex(line[10:-10].decode("ascii"))


class Link:
    def __init__(self, sock):
        self.sock = sock
        self.seq = 0
        self.seq = int(self.request(b"?"), 16)
        if not self.seq:
            raise ValueError("sequence exhausted")

    def request(self, op, payload=b""):
        if len(payload) > 256 or self.seq > 0xffffffff:
            raise ValueError("request too large or sequence exhausted")
        self.sock.sendall(frame(self.seq, op, payload))
        data = bytearray()
        while len(data) <= 1044:
            chunk = self.sock.recv(1045 - len(data))
            if not chunk:
                raise EOFError("serial link closed")
            data.extend(chunk)
            if b"\n" in chunk:
                break
        seq, result, body = decode(bytes(data))
        if seq != self.seq or result not in (b"A", b"E"):
            raise ValueError("unexpected response")
        self.seq += 1
        if result == b"E":
            raise Refused(body.decode("ascii", "replace"))
        return body

    def put(self, data, script=False):
        if not 1 <= len(data) <= (65536 if script else 4096) or b"\0" in data:
            raise ValueError("empty, oversized or binary script/batch")
        token = hx(self.seq)
        self.request(b"U" if script else b"B", hx(len(data)) + hx(zlib.crc32(data)))
        for start in range(0, len(data), 256):
            end = min(start + 256, len(data))
            if self.request(b"P", data[start:end]) != hx(end):
                raise ValueError("wrong upload offset")
        return token

    def get(self, limit=4096):
        data = bytearray()
        while len(data) < limit:
            part = self.request(b"G", hx(len(data)))
            if len(part) > 256:
                raise ValueError("oversized reply")
            data.extend(part)
            if len(part) < 256:
                break
        return bytes(data)

    def command(self, text):
        data, name = command_batch(text)
        token = self.put(data)
        if self.get() != data:
            raise ValueError("command readback mismatch")
        reply = self.request(b"R", token)
        if reply != ("accepted " + name).encode():
            raise ValueError("wrong acceptance")
        return reply

    def script(self, data):
        token = self.put(data, script=True)
        if self.get(65536) != data:
            raise ValueError("script readback mismatch")
        expected = b"accepted serial-" + token + b".awdbg"
        if self.request(b"X", token) != expected:
            raise ValueError("wrong script acceptance")
        return expected

    def history(self, cursor=None):
        """Absolute byte and LF counters, modulo 2**32. Read a fixed window."""
        h = self.request(b"D")
        if not re.fullmatch(rb"[0-9a-f]{32}[01]{2}", h):
            raise ValueError("invalid log header")
        end, size, lines, discarded = (int(h[i:i+8], 16) for i in range(0, 32, 8))
        lost, partial = (v == 49 for v in h[32:])
        if size > 16384 or (lost and size != 16384) or (not lost and (end != size or discarded or partial)):
            raise ValueError("inconsistent log header")
        start = discarded
        if cursor is not None:
            delta = (end - cursor[0]) & 0xffffffff
            if delta > size:
                missing = (discarded - cursor[1]) & 0xffffffff
                raise ValueError(f"log gap: {delta-size} bytes, {missing} line endings lost or guest restarted")
            start, size = cursor[1], delta
            lost = partial = False
        data = bytearray()
        while len(data) < size:
            offset = (end - size + len(data)) & 0xffffffff
            length = min(512, size - len(data))
            chunk = self.request(b"D", hx(offset) + hx(length))
            if len(chunk) != length:
                raise ValueError("short log range")
            data.extend(chunk)
        if (start + data.count(b"\n")) & 0xffffffff != lines:
            raise ValueError("log line sequence mismatch")
        return (end, lines), bytes(data), start, lost, partial

    def dump(self, key, output):
        size = self.request(b"F", key)
        if not re.fullmatch(rb"[0-7][0-9a-f]{7}", size):
            raise ValueError("invalid file size")
        size = int(size, 16)
        crc = 0
        for at in range(0, size, 512):
            chunk = self.request(b"J", hx(at))
            if len(chunk) != min(512, size - at):
                raise ValueError("short file read")
            output.write(chunk)
            crc = zlib.crc32(chunk, crc)
        if self.request(b"K") != hx(crc):
            raise ValueError("file checksum mismatch")
        return size, crc


def command_batch(text):
    validate_command(text)
    name = "ser_" + secrets.token_hex(8)
    data = f"awbatch begin {name} steps 1\n{text}\nawbatch end {name}\n"
    return data.encode("ascii"), name


def validate_command(text):
    if (not text.strip() or not text.isascii() or not text.isprintable()
            or len(text) > 255 or any(x in text for x in (";", "|", ">>"))):
        raise ValueError("expected one printable ASCII command of 1..255 characters")



def log_key(name):
    if name in ("qconsole", "profile"):
        return name.encode()
    kind, _, segment = name.partition(":")
    keys = {"log": "l", "walk": "w", "combat": "c", "frames": "f"}
    if kind not in keys or not re.fullmatch("[A-Za-z0-9_-]{1,26}", segment):
        raise ValueError("expected qconsole, profile or log:/walk:/combat:/frames:NAME")
    return (keys[kind] + ":" + segment).encode()


@contextmanager
def private(path):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        yield stream


def save_dump(link, name, path):
    """Held back in this build: raises DumpHeldBack before any request, file or folder. The dump's publication (a
    private staging folder, the read back, a hard link and the last look) is not in this build; it lives on the
    branch v0.0.77-serialr3 with its tests. Link.dump, the raw transfer into a buffer the caller supplies, stays."""
    raise DumpHeldBack(DUMP_HELD_BACK)


def display(data):
    # No terminal control sequences from the guest.
    text = "".join(chr(c) if 32 <= c < 127 or c in (9, 10) else f"\\x{c:02x}" for c in data)
    print(text, end="", flush=True)


def stream(link, output=None, interactive=False, duration=None, track=None, meta=None):
    """Preserve the original bytes. A separate index maps line IDs to byte offsets."""
    from aw_serial_run import sample, state
    next_sample = 0
    cursor = None
    history = []
    deadline = time.monotonic() + duration if duration else None
    if output:
        raw, index = output
    while True:
        cursor, data, line, lost, partial = link.history(cursor)
        if lost:
            print(f"INCOMPLETE before attach: {line} line endings discarded, partial={partial}", file=sys.stderr)
        if output:
            offset = raw.tell()
            if offset == 0 and data:
                index.write(f"first {line+1} discarded {line} partial {int(partial)}\n".encode())
            raw.write(data)
            for i, byte in enumerate(data):
                if byte == 10:
                    line = (line + 1) & 0xffffffff
                    index.write(f"{line} {offset+i+1}\n".encode())
            raw.flush()
            index.flush()
        if interactive:
            display(data)
        if track and time.monotonic() >= next_sample:
            sample(track, meta, state(link))
            next_sample = time.monotonic() + 0.25
        if deadline is not None and time.monotonic() >= deadline:
            return
        if not interactive:
            time.sleep(0.1)
            continue
        if not select.select([sys.stdin], [], [], 0.1)[0]:
            continue
        text = sys.stdin.readline()
        if not text or text.strip() == "/quit":
            return
        text = text.strip()
        if not text:
            continue
        try:
            if text == "/history":
                for i, old in enumerate(history, 1):
                    print(i, old)
            elif text == "/state":
                display(link.request(b"S"))
            elif text.startswith("/script "):
                print(link.script(script_bytes(text[8:])).decode())
            elif text.startswith("/"):
                print("/history  /state  /script FILE  /quit  or enter a game command")
            else:
                try:
                    validate_command(text)
                except ValueError as exc:
                    print(exc,file=sys.stderr)
                    continue
                history.append(text)
                history = history[-100:]
                print(link.command(text).decode(), flush=True)
        except Refused as exc:
            print("Guest refused:", exc, file=sys.stderr)


def script_bytes(path):
    with open(path, "rb") as src:
        return src.read(65537)


def dispatch(args, link):
    if args.action == "dump":   # held back in this build: refused before any request
        raise DumpHeldBack(DUMP_HELD_BACK)
    if args.action == "watch":
        from aw_serial_run import sample, state, track_metadata
        if not args.track:
            raise ValueError("watch requires --track and --session")
        meta = track_metadata(args)
        with private(args.track) as track:
            end = time.monotonic() + args.seconds if args.seconds else None
            while True:
                sample(track, meta, state(link))
                if end and time.monotonic() >= end:
                    return
                time.sleep(0.25)
    elif args.action == "put":
        with open(args.path, "rb") as source:
            print(link.put(source.read(4097)).decode())
    elif args.action == "run":
        print(link.request(b"R", args.token.encode("ascii")).decode())
    elif args.action == "cmd":
        print(link.command(args.command).decode())
    elif args.action == "script":
        print(link.script(script_bytes(args.path)).decode())
    elif args.action == "get":
        sys.stdout.buffer.write(link.get())
    elif args.action in ("console", "log") and (args.action == "console" or args.follow):
        if args.action == "console":
            print("Serial console. /history  /state  /script FILE  /quit", flush=True)
        from aw_serial_run import track_metadata
        from contextlib import nullcontext
        meta = track_metadata(args)
        with (private(args.track) if args.track else nullcontext()) as track:
            return capture(args, link, track, meta)
    elif args.action == "state":
        sys.stdout.buffer.write(link.request(b"S"))
    elif args.action == "log":
        sys.stdout.buffer.write(link.request(b"L"))
    else:   # an action this tool does not know: refused before any request
        raise ValueError(f"unknown action: {args.action}")


def capture(args, link, track, meta):
    if args.follow:
        with private(args.follow) as raw, private(args.follow + ".lines") as idx:
            try:
                stream(link, (raw, idx), args.action == "console", args.seconds, track, meta)
            except KeyboardInterrupt:
                idx.write(b"stopped by operator\n")
                raise
            except (OSError, EOFError, ValueError) as exc:
                idx.write(f"incomplete {exc}\n".encode())
                raise
            idx.write(b"stopped\n")
    else:
        stream(link, interactive=True, duration=args.seconds, track=track, meta=meta)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    target = p.add_mutually_exclusive_group()
    target.add_argument("--port", type=int, help="emulator loopback port (default 1234)")
    target.add_argument("--device", help="dedicated Linux serial tty at 38400 8N1")
    sub = p.add_subparsers(dest="action", required=True)
    for op in ("state", "get"):
        sub.add_parser(op)
    from aw_serial_run import add_track_options
    watch = sub.add_parser("watch", help="sample position for the Toolkit map")
    add_track_options(watch)
    watch.add_argument("--build")
    watch.add_argument("--seconds", type=int)
    for op in ("log", "console"):
        parser = sub.add_parser(op, help="snapshot or follow" if op=="log" else "live commands and replies")
        add_track_options(parser)
        parser.add_argument("--build")
        parser.add_argument("--follow", metavar="FILE", help="new raw log and .lines index")
        parser.add_argument("--seconds", type=int, help="end capture after N seconds")
    # Held back in this build: refused below with whatever follows it, before any connection or file is opened.
    sub.add_parser("dump", add_help=False, help="held back in this build: use log, or log --follow FILE")
    sub.add_parser("script", help="verify then execute a trusted .awdbg file").add_argument("path")
    sub.add_parser("put").add_argument("path")
    sub.add_parser("run").add_argument("token")
    sub.add_parser("cmd").add_argument("command")
    args, extra = p.parse_known_args()
    if args.action == "dump":
        p.exit(2, f"{p.prog} dump: {DUMP_HELD_BACK}\n")
    if extra:
        p.error("unrecognized arguments: " + " ".join(extra))
    if args.port is None:
        args.port = 1234
    if not 1 <= args.port <= 65535:
        p.error("invalid port")
    if getattr(args, "seconds", None) is not None and (args.seconds < 1 or
            (args.action == "log" and not args.follow)):
        p.error("use a positive --seconds with --follow or console")
    if args.action=="log" and args.track and not args.follow:
        p.error("use watch or add --follow FILE")
    if args.device:
        from aw_serial_run import serial_port, Transport
        with serial_port(args.device) as fd:
            dispatch(args, Link(Transport(fd, float("inf"))))
    else:
        with socket.create_connection(("127.0.0.1", args.port), timeout=8) as sock:
            dispatch(args, Link(sock))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except (EOFError, OSError, ValueError) as exc:
        sys.exit(f"{exc}. Check state before retrying. A missing reply may mean the command ran.")
