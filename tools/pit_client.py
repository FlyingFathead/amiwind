#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Vivec Arena Pit v1 logger and optional PC sparring guest. Python 3.9+.
Decode a one-direction capture offline, or use a dedicated local serial port.
Taunts are log records only. A paired taunt follows a control or play snapshot
with matching addresses and sequence. This does not imply a voice was played.
Offline decoding needs no dependencies. Live serial requires pySerial.
"""
import argparse
import binascii
import json
import math
import os
import re
import secrets
import socket
import struct
import sys
import time
from contextlib import nullcontext
from pathlib import Path

HEADER = struct.Struct("<BBIIH")
OFFER, READY, CONTROL, SNAPSHOT, ACK, TAUNT = range(1, 7)
OP = ("", "offer", "ready", "control", "snapshot", "result_ack", "taunt")
LENGTH = (0, 4, 4, 7, 41, 4, 4)
PHASE = ("", "play", "host_win", "guest_win", "draw")
BUTTONS = ("attack", "block", "knocked", "dead")
PERIOD = 1 / 20


def packet(op, local, peer, seq, data):
    raw = HEADER.pack(0xd1, op, local, peer, seq) + data
    raw += struct.pack("<H", binascii.crc_hqx(raw, 0xffff))
    # Pit packets are always shorter than one full COBS block.
    return b"".join(bytes([len(s)+1]) + s for s in raw.split(b"\0")) + b"\0"


def fighter(raw):
    xyz = [int.from_bytes(raw[i:i+3], "little", signed=True)/256 for i in (0, 3, 6)]
    yaw, pitch, hp, stamina, flags = struct.unpack_from("<HhHhB", raw, 9)
    if max(map(abs, xyz)) > 32000 or abs(pitch) > 16384 or flags > 15:
        raise ValueError("invalid_player")
    return dict(xyz=xyz, yaw=yaw, pitch=pitch, hp=hp/16, fatigue=stamina/16,
                flags=[name for i, name in enumerate(BUTTONS) if flags & (1 << i)])


def decode(frame):
    raw = bytearray()
    i = 0
    while i < len(frame):
        end = i + frame[i]
        if end <= i or end > len(frame):
            raise ValueError("bad_cobs")
        raw.extend(frame[i+1:end])
        if end < len(frame):
            raw.append(0)
        i = end
    if len(raw) < 14:
        raise ValueError("short_frame")
    if binascii.crc_hqx(raw[:-2], 0xffff) != int.from_bytes(raw[-2:], "little"):
        raise ValueError("bad_crc")
    tag, op, src, dst, seq = HEADER.unpack_from(raw)
    data = raw[12:-2]
    if tag != 0xd1 or not 1 <= op <= TAUNT or len(data) != LENGTH[op]:
        raise ValueError("bad_format")
    if not src or (op == OFFER) != (dst == 0):
        raise ValueError("bad_address")
    e = dict(kind=OP[op], role="host" if op in (OFFER, SNAPSHOT) else "guest",
             src=src, dst=dst, seq=seq, wire_bytes=len(frame)+1)
    if op in (OFFER, READY):
        content = int.from_bytes(data, "little")
        if not content:
            raise ValueError("zero_content")
        e.update(content_id=f"{content:08x}")
    elif op == TAUNT:
        slot, index = struct.unpack("<HH", data)
        if slot >= 20:
            raise ValueError("invalid_taunt")
        # Either player may send this. Only the preceding gameplay frame identifies the role.
        e.update(role=None, slot=slot, race=slot // 2, female=bool(slot & 1), attack_index=index)
    elif op == CONTROL:
        fwd, side, yaw, pitch, mask = struct.unpack("<BBHhB", data)
        if max(fwd, side) == 255 or abs(pitch) > 16384 or mask > 3:
            raise ValueError("invalid_control")
        e.update(forward=fwd-127, side=side-127, yaw=yaw, pitch=pitch,
                 attack=bool(mask & 1), block=bool(mask & 2))
    elif op == SNAPSHOT:
        tick, phase = struct.unpack_from("<IB", data)
        if not 1 <= phase <= 4:
            raise ValueError("invalid_phase")
        e.update(tick=tick, phase=PHASE[phase], host=fighter(data[5:23]),
                 guest=fighter(data[23:]))
    else:
        e.update(tick=int.from_bytes(data, "little"))
    return e


class Stream:
    """Bounded resynchronisation. Offsets count bytes in the raw input."""
    def __init__(self):
        self.buf = bytearray()
        self.long = False
        self.offset = 0

    def feed(self, data):
        for b in data:
            self.offset += 1
            if b:
                if len(self.buf) < 80:
                    self.buf.append(b)
                else:
                    self.long = True
            elif self.buf:
                try:
                    if self.long:
                        raise ValueError("oversize")
                    e = decode(self.buf)
                except ValueError as ex:
                    e = dict(kind="error", reason=str(ex))
                self.buf.clear()
                self.long = False
                yield dict(e, end_offset=self.offset)

    def finish(self):
        if self.buf:
            yield dict(kind="error", reason="truncated", end_offset=self.offset)


def delta(seq, last):
    return 1 if last is None else (seq-last) & 65535


class Observer:
    """Annotate gaps and HP changes. Never infer which swing caused damage."""
    def __init__(self):
        self.seen = {}
        self.view = None
        self.taunt_parent = None

    def note(self, event, *, transmitted=False):
        # A local write can intervene while the next inbound record is still incomplete.
        parent = self.taunt_parent
        if not transmitted:
            self.taunt_parent = None
        if "seq" not in event:
            return event
        e = event.copy()
        if e["kind"] == "taunt":
            e["paired"] = (not transmitted and parent is not None and
                           parent[:3] == (e["src"], e["dst"], e["seq"]))
            if e["paired"]:
                e["role"] = parent[3]
            return e  # The shared sequence is neither a duplicate nor a new gameplay frame.
        prev = self.seen.get(e["role"])
        if prev and prev[0] == e["src"]:
            d = delta(e["seq"], prev[1])
            if d == 0 or d >= 32768:
                e["order"] = "duplicate" if d == 0 else "old"
                return e
            if d > 1:
                e["sequence_gap"] = d - 1
        self.seen[e["role"]] = (e["src"], e["seq"])
        if e["kind"] == "offer":
            self.view = None
        if e["kind"] == "snapshot":
            p = self.view
            if p and (p["src"], p["dst"]) == (e["src"], e["dst"]):
                if e["tick"] < p["tick"]:
                    e["order"] = "older_tick"
                    return e
                e["tick_delta"] = e["tick"] - p["tick"]
                e["hp_delta"] = {k: e[k]["hp"] - p[k]["hp"] for k in ("host", "guest")}
            self.view = e
        if not transmitted and (e["kind"] == "control" or
                                (e["kind"] == "snapshot" and e["phase"] == "play")):
            self.taunt_parent = (e["src"], e["dst"], e["seq"], e["role"])
        return e


def button_data(view):
    a, b = view["host"], view["guest"]
    dx, dy = (a["xyz"][i]-b["xyz"][i] for i in (0, 1))
    yaw = round(math.atan2(dy, dx) * 65536/math.tau) & 65535
    fwd = attack = 0
    if not ({"knocked", "dead"} & set(b["flags"])) and "dead" not in a["flags"]:
        if math.hypot(dx, dy) > 22:
            fwd = 127
        else:
            attack = 1
    return struct.pack("<BBHhB", 127+fwd, 127, yaw, 0, attack)


class Guest:
    """One local match. Only reply to this host. Coalesce backlogged frames."""
    def __init__(self, expected, now, local=None):
        self.expected = expected
        self.local = local or secrets.randbelow(0xffffffff)+1
        self.host = self.last_seq = self.final = None
        self.tick = -1
        self.last = self.next_tx = now
        self.started = now
        self.sent = 0
        self.pending = None
        self.result_time = None

    def status(self, now):
        if self.final is not None:
            return "complete" if now-self.result_time >= 2 else None
        if self.tick < 0:
            return "pair_timeout" if now-self.started >= 30 else None
        if now-self.last >= 2:
            return "link_lost"
        if now-self.last >= 0.160:
            return "delayed"
        return None

    def accept(self, e, now):
        if e["kind"] not in ("offer", "snapshot"):
            return
        if self.status(now) in ("pair_timeout", "link_lost", "complete"):
            return
        if self.host is not None and e["src"] != self.host:
            return
        if not 0 < delta(e["seq"], self.last_seq) < 32768:
            return
        if e["kind"] == "offer":
            if self.tick >= 0:
                return
            if e["content_id"] != self.expected:
                raise ValueError("Pit content differs. Use matching game data.")
            self.host = e["src"]
            self.pending = (READY, struct.pack("<I", int(self.expected, 16)))
        elif self.host is None or not self.sent or e["dst"] != self.local or e["tick"] < self.tick:
            return
        elif self.final is not None and self.final != (e["tick"], e["phase"]):
            return
        elif e["phase"] == "play":
            self.tick = e["tick"]
            self.pending = (CONTROL, button_data(e))
        else:
            self.tick = e["tick"]
            if self.final is None:
                self.result_time = now
            self.final = (self.tick, e["phase"])
            self.pending = (ACK, struct.pack("<I", self.tick))
        self.last_seq = e["seq"]
        self.last = now

    def poll(self, now):
        if self.status(now):
            self.pending = None
            return
        if self.pending is None or now < self.next_tx:
            return
        op, data = self.pending
        self.pending = None
        self.sent += 1
        self.next_tx = now + PERIOD
        return packet(op, self.local, self.host, self.sent & 65535, data)


def replay(stream, write):
    wire, observer = Stream(), Observer()
    while True:
        data = stream.read(4096)
        if not data:
            break
        for e in wire.feed(data):
            write(observer.note(e))
    for e in wire.finish():
        write(e)


def live(port, expected, write, clock=time.monotonic, record=None):
    start = clock()
    guest = Guest(expected, start) if expected else None
    wire, observer = Stream(), Observer()
    delayed = False
    try:
        while True:
            # read(1) waits at most 5 ms. Drain at most one bounded batch.
            try:
                data = port.read(min(384, max(1, port.in_waiting)))
            except EOFError:
                done = guest is not None and guest.final is not None and guest.pending is None
                write(dict(kind="complete" if done else "stream_closed", ms=round((clock()-start)*1000, 3)))
                return 0 if done or not guest else 2
            if data and record is not None:
                record.write(data)
            now = clock()
            ms = round((now-start)*1000, 3)
            if guest:
                state = guest.status(now)
                if state in ("complete", "link_lost", "pair_timeout"):
                    write(dict(kind=state, ms=ms))
                    return 0 if state == "complete" else 2
                if state == "delayed" and not delayed:
                    write(dict(kind="delayed", ms=ms))
                    delayed = True
            for e in wire.feed(data):
                write(dict(observer.note(e), direction="rx", ms=ms))
                if guest:
                    guest.accept(e, now)
            if guest:
                if delayed and not guest.status(now):
                    write(dict(kind="resumed", ms=ms))
                    delayed = False
                send = guest.poll(clock())
                if send:
                    if port.write(send) != len(send):
                        raise OSError("Short serial write")
                    write(dict(observer.note(decode(send[:-1]), transmitted=True), direction="tx",
                               ms=round((clock()-start)*1000, 3)))
    finally:
        for e in wire.finish():
            write(e)


def content_id(room, paths):
    """Match pit_content on four resolved files from a local export."""
    h = 2166136261
    def mix(value):
        nonlocal h
        h = ((h ^ value) * 16777619) & 0xffffffff
    for value in room.encode("ascii"):
        mix(value)
    for path in paths:
        with path.open("rb") as inp:
            n = os.fstat(inp.fileno()).st_size
            if not 1 <= n <= 0x7fffffff:
                raise ValueError("Missing or invalid Pit data")
            mix(n)
            while n:
                chunk = inp.read(min(n, 65536))
                if not chunk:
                    raise ValueError("Short read")
                for value in chunk:
                    mix(value)
                n -= len(chunk)
    return f"{h:08x}"


class Loopback:
    """Dedicated raw emulator serial stream, restricted to this machine."""
    in_waiting = 384

    def __init__(self, conn):
        self.conn = conn

    def read(self, n):
        self.conn.settimeout(.005)
        try:
            b = self.conn.recv(n)
        except socket.timeout:
            return b""
        if not b:
            raise EOFError("Emulator closed the serial stream")
        return b

    def write(self, data):
        self.conn.settimeout(.1)
        self.conn.sendall(data)
        return len(data)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--read", metavar="FILE", help="one raw Pit capture, or - for stdin")
    mode.add_argument("--loopback", type=int, metavar="PORT", help="raw emulator serial on 127.0.0.1")
    mode.add_argument("--port", "--device", help="local serial port, receive only unless --spar")
    mode.add_argument("--fingerprint", nargs=3, metavar=("ROOM", "MAP", "GAMEDIR"),
                      help="calculate the expected ID from the resolved files")
    parser.add_argument("--spar", action="store_true", help="join a test host as player 2")
    parser.add_argument("--expect", help="expected eight hexadecimal content ID digits")
    parser.add_argument("--log", type=Path, help="new JSON Lines file, required with --port")
    parser.add_argument("--cable-connected", action="store_true",
                        help="confirm the cable is already connected, required with --port")
    parser.add_argument("--record", type=Path, help="also keep received bytes in a new raw file")
    parser.add_argument("--baud", type=int, choices=(9600, 19200, 38400), default=38400,
                        help="speed of the local serial port with --port: the one chosen in the game's Arena setup "
                             "(9600 is only for debugging)")
    a = parser.parse_args(argv)
    if a.loopback is not None and not 1 <= a.loopback <= 65535:
        parser.error("Invalid local port.")
    if a.record and not (a.port or a.loopback):
        parser.error("Use --record with a serial stream.")
    if a.spar != (a.expect is not None) or (a.spar and not (a.port or a.loopback)):
        parser.error("Use --spar and --expect together, only with --port or --loopback.")
    if a.expect is not None and (not re.fullmatch("[a-fA-F0-9]{8}", a.expect) or not int(a.expect,16)):
        parser.error("Expected a nonzero eight-digit hexadecimal content ID.")
    if a.fingerprint:
        if a.log:
            parser.error("The fingerprint is printed directly.")
        room, map_file, root = a.fingerprint
        print(content_id(room, [Path(map_file), Path(root)/"arena/fighters.txt",
                                Path(root)/"arena/player.txt", Path(root)/"combat/settings.txt"]))
        return 0
    if (a.port or a.loopback) and not a.log:
        parser.error("Use --log with a new file for a live stream.")
    if a.port:
        if not a.cable_connected:
            parser.error("If using a real Amiga, power off both computers before connecting "
                         "or disconnecting the cable. Once connected, power on, restart, "
                         "then use --cable-connected.")
        try:
            import serial
        except ImportError:
            parser.error("Live serial needs pySerial. Offline replay works without it.")
    with a.log.open("x", encoding="utf-8", newline="\n", buffering=1) if a.log else nullcontext(sys.stdout) as out:
        def write(event):
            print(json.dumps(event, separators=(",", ":")), file=out)
            if event["kind"] in ("link_lost", "pair_timeout", "delayed", "resumed", "complete"):
                print(event["kind"], file=sys.stderr)
        if a.read is not None:
            with nullcontext(sys.stdin.buffer) if a.read == "-" else open(a.read, "rb") as f:
                replay(f, write)
            return 0
        # A dedicated two-endpoint local link. No serial URL handlers.
        kwargs = {"exclusive": True} if os.name == "posix" else {}
        def connect():
            if a.loopback:
                return socket.create_connection(("127.0.0.1", a.loopback), timeout=8)
            return serial.Serial(a.port, a.baud, bytesize=8, parity="N", stopbits=1,
                                 xonxoff=False, rtscts=False, dsrdtr=False, timeout=.005,
                                 write_timeout=.1, **kwargs)
        with a.record.open("xb") if a.record else nullcontext() as raw, connect() as channel:
            port = Loopback(channel) if a.loopback else channel
            print("PC is player 2. Choose Host on the Amiga within 30 s." if a.spar
                  else "Listening only. Press Ctrl+C to end.", file=sys.stderr)
            try:
                return live(port, a.expect.lower() if a.spar else None, write, record=raw)
            except (ValueError, OSError) as exc:
                write(dict(kind="stopped", detail=str(exc)))
                raise


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError) as error:
        sys.exit(str(error))
    except KeyboardInterrupt:
        sys.exit(130)
