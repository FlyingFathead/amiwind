#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Probe or run one trusted awbatch over a dedicated Linux tty or FS-UAE loopback."""
import argparse
from contextlib import contextmanager, nullcontext
from datetime import datetime, timezone
import hashlib
import json
import math
import os
import re
import select
import socket
import stat
import sys
import time

from aw_serial import Link, private


class Transport:
    """Socket interface for Link, with one deadline per complete exchange."""
    def __init__(self, fd, deadline):
        self.fd = fd
        self.deadline = deadline
        self.sent = self.received = 0

    def wait(self, writing):
        remaining = self.until - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("serial deadline expired")
        r, w, _ = select.select([] if writing else [self.fd],
                                [self.fd] if writing else [], [], remaining)
        if not r and not w:
            raise TimeoutError("no serial response before deadline")

    def sendall(self, data):
        self.until = min(self.deadline, time.monotonic() + 8)
        while data:
            self.wait(True)
            try:
                n = os.write(self.fd, data)
            except BlockingIOError:
                continue
            if n <= 0:
                raise EOFError("serial write stopped")
            self.sent += n
            data = data[n:]

    def recv(self, size):
        while True:
            self.wait(False)
            try:
                data = os.read(self.fd, size)
            except BlockingIOError:
                continue
            self.received += len(data)
            return data


@contextmanager
def serial_port(path):
    if os.name != "posix":
        raise ValueError("physical serial requires a Linux tty")
    import fcntl
    import termios
    import tty
    # Allow stable /dev/serial/by-id links. Exclude the system console.
    path = os.path.realpath(path)
    if not re.fullmatch(r"/dev/(?:tty(?:USB|ACM|AMA|S|THS|O|SC|mxc)|pts/)[0-9]+", path):
        raise ValueError("expected a dedicated Linux serial tty")
    fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        if not stat.S_ISCHR(os.fstat(fd).st_mode) or not os.isatty(fd):
            raise ValueError("device is not a tty")
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        saved = termios.tcgetattr(fd)
        try:
            tty.setraw(fd, termios.TCSANOW)
            attrs = termios.tcgetattr(fd)
            attrs[0] &= ~(termios.IXON | termios.IXOFF | termios.IXANY)
            attrs[2] &= ~(termios.PARENB | termios.CSTOPB | termios.CSIZE | termios.CRTSCTS)
            attrs[2] |= termios.CLOCAL | termios.CREAD | termios.CS8
            attrs[4] = attrs[5] = termios.B38400
            termios.tcsetattr(fd, termios.TCSANOW, attrs)
            if select.select([fd], [], [], 0)[0]:
                raise ValueError("unexpected pending input, check the serial session")
            yield fd
        finally:
            termios.tcsetattr(fd, termios.TCSANOW, saved)
    finally:
        os.close(fd)


@contextmanager
def connection(args, deadline):
    if args.device:
        with serial_port(args.device) as fd:
            yield Transport(fd, deadline)
    else:
        with socket.create_connection(("127.0.0.1", args.port),
                                      timeout=min(8, args.timeout)) as sock:
            sock.setblocking(False)
            yield Transport(sock.fileno(), deadline)


def read_batch(path):
    with open(path, "rb") as src:
        data = src.read(4097)
    if not 1 <= len(data) <= 4096 or b"\0" in data:
        raise ValueError("batch must be 1..4096 non-NUL bytes")
    lines = data.strip(b" \r\n").split(b"\n")
    header = lines[0].split()
    if (len(header) < 5 or header[:2] != [b"awbatch", b"begin"]
            or not re.fullmatch(rb"[A-Za-z0-9_.-]{1,31}", header[2])
            or lines[-1].split() != [b"awbatch", b"end", header[2]]):
        raise ValueError("expected awbatch begin and matching end")
    keys = header[3::2]
    if len(keys) != len(header[4::2]) or keys.count(b"steps") != 1:
        raise ValueError("expected one steps count")
    count = int(header[4 + 2 * keys.index(b"steps")])
    if not 1 <= count <= 64:
        raise ValueError("expected 1..64 steps")
    return data, header[2].decode(), count


# The state reply as aw_serial_amiga.h link_state writes it: KEY VALUE lines, each ended by LF, the last one "end", and
# no other control byte (C0 but LF, DEL, C1). The bytes are checked before they are decoded: str.splitlines() would
# also end a line at CR, a vertical tab, a form feed, 0x1C-0x1E or 0x85.
STATE_CONTROL = re.compile(rb"[\x00-\x09\x0b-\x1f\x7f-\x9f]")


def state(link):
    raw = link.request(b"S")
    if STATE_CONTROL.search(raw):
        raise ValueError("invalid state: a control byte other than LF")
    lines = raw.decode("latin1").split("\n")
    if len(lines) < 2 or lines.pop() != "" or lines[-1] != "end":
        raise ValueError("incomplete state")
    values = {}
    for line in lines[:-1]:
        key, sep, value = line.partition(" ")
        if not sep or key in values:
            raise ValueError("ambiguous state")
        # link_state writes every key from its first byte, one word up to the line's first space; "end" is the reply's
        # last line, never a key. A key holding any other space (0xA0, the Latin-1 no-break space) is no key of the
        # guest's: it is refused as it is, never stripped or kept as an extension key.
        if not key or key == "end" or any(ch.isspace() for ch in key):
            raise ValueError("invalid state key")
        values[key] = value
    if not {"ticks", "screen", "scene", "batch"} <= values.keys():
        raise ValueError("missing state fields")
    guest_numbers(values["ticks"], 1, "ticks")   # "ticks %lu", whether or not the samples are tracked
    return values


# The executor's batch line (aw_exec.c AW_ExecStateLine): ID STATE ENDED COUNT, empty before the first batch.
# batch_end() writes ended=count for every finished batch, so a finished batch reports all its steps ended.
BUSY = ("submitted", "accepted", "running")
FINISHED = ("completed", "failed", "cancelled", "timed-out", "hang", "refused")
BATCH_ID = re.compile(r"[A-Za-z0-9_.-]{1,31}")   # aw_exec_rules.c id_ok
# A number as the guest writes it (%lu, or %d of a count): ASCII decimal, no sign, no leading zero, no separator.
DIGITS = re.compile(r"0|[1-9][0-9]{0,9}")
GUEST_ULONG = 0xFFFFFFFF   # unsigned long on the guest is 32 bits
METER_MS = 4000000000   # aw_serial_meter.h starts again past 4,000,000 s


def guest_numbers(text, count, what):
    """COUNT numbers of a state value, one space apart as the guest prints them, each within an unsigned long.
    ValueError for anything else: another separator, a sign, a leading zero, a value the guest cannot hold."""
    fields = text.split(" ")
    if len(fields) != count or not all(DIGITS.fullmatch(x) and int(x) <= GUEST_ULONG for x in fields):
        raise ValueError("invalid " + what)
    return [int(x) for x in fields]


def batch_line(text):
    """(ID, STATE, ENDED, COUNT) of a batch line, None when no batch has run (the empty value, and only that).
    ValueError when it is anything else: the four fields one ASCII space apart as the executor writes them ("%s %s %d
    %d"), no other separator, no space before, after or doubled (the same rule as guest_numbers)."""
    if text == "":
        return None
    parts = text.split(" ")
    if (len(parts) != 4 or not BATCH_ID.fullmatch(parts[0]) or parts[1] not in BUSY + FINISHED
            or not DIGITS.fullmatch(parts[2]) or not DIGITS.fullmatch(parts[3])):
        raise ValueError("malformed batch state")
    ended, count = int(parts[2]), int(parts[3])
    # aw_exec.c AW_ExecSubmit refuses a batch without steps before it becomes the batch the line reports, as it
    # refuses a handler without steps: a batch the line names has 1 to 64 steps.
    if not 1 <= count <= 64 or ended > count or (parts[1] in FINISHED and ended != count):
        raise ValueError("impossible batch step count")
    return parts[0], parts[1], ended, count


def log_tail(link):
    counter, sep, tail = link.request(b"L").partition(b"\n")
    if not sep or not re.fullmatch(rb"[0-9a-f]{8}", counter):
        raise ValueError("invalid log count")
    return int(counter, 16), tail


def meter_conflict(report, later, why, carried=None, read=None):
    """Readings of the run that cannot all be its meter's (collect_metrics): none stays the run's timing; the run's
    readings so far, the last of them, the later one (None for a reply without the line) and, when the elapsed range
    carried from the earlier readings missed the later one's own (READ), both ranges are kept; the receipt is
    inconclusive."""
    conflict = {"earlier": report.pop("frame_intervals"), "later": later, "later_poll": report.get("polls", 0),
                "readings": report.pop("frame_meter")["readings"]}
    if carried:
        conflict["elapsed_half_ms"] = {"carried": carried, "read": read}
    report["frame_intervals_conflict"] = conflict
    raise ValueError(why)


def collect_metrics(snapshot, report):
    if "free_bytes" in snapshot:
        # aw_serial_amiga.h link_state: "free_bytes %lu %lu", AvailMem(MEMF_FAST) and AvailMem(MEMF_CHIP)
        fast, chip = guest_numbers(snapshot["free_bytes"], 2, "memory reading")
        for key, value in (("fast", fast), ("chip", chip)):
            metric = report.setdefault(key + "_free_bytes", {"first": value, "min_sample": value})
            metric.update(last=value, min_sample=min(metric["min_sample"], value))
    if "intervals" in snapshot:
        # aw_serial_meter.h serial_meter_text: "intervals %s %lu %lu %lu", the batch, frames, elapsed and longest.
        # Checked in every reply that has it. Before the run it is an earlier batch's meter: checked the same way,
        # never counted for this batch.
        mine = report.get("accepted")
        batch, _, numbers = snapshot["intervals"].partition(" ")
        n, total, worst = guest_numbers(numbers, 3, "interval readings")
        if mine and batch != report["batch_id"]:
            raise ValueError("timing belongs to another batch")
        if not mine and not BATCH_ID.fullmatch(batch):   # the meter's ID is a batch ID (aw_serial_wire.h)
            raise ValueError("invalid interval readings")
        # serial_meter_text rounds the elapsed and the longest interval to the millisecond once each, and the
        # longest interval is at least the mean: worst + 0.5 >= (total - 0.5) / n. One frame is one sample, so its
        # elapsed and its longest interval are the same value rounded the same way: equal.
        if not (n >= 1 and 0 < total <= METER_MS and worst <= total and n * (2 * worst + 1) + 1 >= 2 * total
                and (n > 1 or worst == total)):
            raise ValueError("invalid interval readings")
        if mine:
            reading = {"count": n, "elapsed_ms": total, "mean_ms": round(total / n, 3), "max_ms": worst}
            # One meter per run: serial_meter_start clears it when the run is accepted, and serial_meter_sample only
            # adds an interval of zero or more and counts it. So between two readings of the same run the count, the
            # elapsed time and the longest interval never go down, and while the count stands neither of the others
            # moves. Two readings that break this are contradictory timing: neither stays the run's reading, both are
            # kept for inspection, and the receipt is inconclusive (main). An earlier batch's reading (before the
            # run) is never stored here, so it is never compared.
            earlier = report.get("frame_intervals")
            meter = report.setdefault("frame_meter", {"readings": [], "elapsed_half_ms": None})
            # The elapsed time is rounded once, half up: a reading of T ms is a true time within [T - 0.5, T + 0.5],
            # in half milliseconds [2T - 1, 2T + 1] (its upper end allowed too, a margin for the rounding). Its N
            # frames are each at most the longest interval, under MAX + 0.5, so the time is also at most
            # N (2 MAX + 1) half ms: the first reading's range too, not only what later frames add (the check above
            # leaves its lower end within that).
            low, high = 2 * total - 1, min(2 * total + 1, n * (2 * worst + 1))
            read = [low, high]
            if earlier:
                k, d, rose = n - earlier["count"], total - earlier["elapsed_ms"], worst > earlier["max_ms"]
                if k < 0 or d < 0 or worst < earlier["max_ms"] or (k == 0 and (d or rose)):
                    meter_conflict(report, reading, "contradictory interval readings")
                # The true elapsed time is carried from reading to reading, never taken afresh from each rounding:
                # the K frames added since the last reading are each at most the longest interval, under MAX + 0.5
                # (2 MAX + 1 half ms), and when the longest interval grew, it is one of them, at least MAX - 0.5
                # (2 MAX - 1). The range the earlier readings leave, grown by that, must meet this reading's own.
                carried = [meter["elapsed_half_ms"][0] + (2 * worst - 1 if rose else 0),
                           meter["elapsed_half_ms"][1] + k * (2 * worst + 1)]
                low, high = max(low, carried[0]), min(high, carried[1])
                if low > high:
                    meter_conflict(report, reading, "contradictory interval readings", carried, read)
            if reading != earlier:
                meter["readings"].append([report.get("polls", 0), n, total, worst])
            meter["elapsed_half_ms"] = [low, high]
            report["frame_intervals"] = reading
    elif report.get("accepted") and "frame_intervals" in report:
        # serial_meter_text writes the run's line whenever its meter holds a frame, and the meter loses its frames only
        # to the next run's start, or to its own reset past 4,000,000 s, after which no line comes back. So a reply
        # without the line after a reading of the run has lost the meter: contradictory timing, as above.
        meter_conflict(report, None, "interval readings lost")


def add_track_options(p):
    p.add_argument("--track", metavar="FILE", help="new Toolkit live position file (.jsonl)")
    p.add_argument("--session", help="emulator session ID")
    p.add_argument("--route", help="operator route ID")
    p.add_argument("--save", help="starting save ID or digest")


def track_metadata(args):
    meta = {k: getattr(args, k) for k in ("session", "build", "route", "save") if getattr(args, k)}
    if args.track and not meta.get("session"):
        raise ValueError("--track requires --session")
    if any(len(v)>128 or not v.isprintable() for v in meta.values()):
        raise ValueError("invalid session metadata")
    return meta


def sample(track, meta, snap):
    if track is None:
        return
    xyz = [int(x) for x in snap["global"].split()] if "global" in snap and snap["screen"]=="game" else None
    if xyz is not None and (len(xyz)!=3 or any(abs(x)>10000000 for x in xyz)):
        raise ValueError("bad exterior coordinates")
    point = dict(meta, format="aw-live-position-1", time_ms=time.time_ns()//1000000,
                 ticks=int(snap["ticks"]), scene=snap["scene"], screen=snap["screen"],
                 heading=int(snap["heading"]) % 360 if "heading" in snap else None,
                 batch=snap["batch"], health=snap.get("health"))
    point["global"] = xyz
    track.write((json.dumps(point, ensure_ascii=True, separators=(",", ":")) + "\n").encode())
    track.flush()


def perform(args, report):
    if args.run:
        data, name, steps = read_batch(args.run)
        report.update(batch_id=name, steps=steps, bytes=len(data),
                      sha256=hashlib.sha256(data).hexdigest())
    start = time.monotonic()
    deadline = start + args.timeout
    meta = report["context"] = track_metadata(args)
    with (private(args.track) if args.track else nullcontext()) as track, connection(args, deadline) as transport:
        try:
            link = Link(transport)
            report["handshake_ms"] = round((time.monotonic() - start) * 1000, 2)
            before = report["before"] = state(link)
            sample(track, meta, before)
            collect_metrics(before, report)
            if not args.run:
                return "probed"
            if "free_bytes" not in before:
                raise ValueError("guest telemetry missing, refused to run")
            # Run only after no batch or a finished one with another ID; any other state refuses the run.
            try:
                previous = batch_line(before["batch"])
            except ValueError as exc:
                raise ValueError(f"{exc}, refused to run") from None
            if previous and (previous[1] not in FINISHED or previous[0] == name):
                raise ValueError("busy or reused batch ID, refused to run")
            baseline, _ = log_tail(link)
            token = link.put(data)
            if link.get() != data:
                raise ValueError("readback mismatch, refused to run")
            report["verified"] = True
            # No retries, including when the device disappears after receiving R.
            report["run_requested"] = True
            requested = time.monotonic()
            if link.request(b"R", token) != ("accepted " + name).encode():
                raise ValueError("wrong acceptance")
            report["accepted"] = True
            report["accept_ms"] = round((time.monotonic() - requested) * 1000, 2)
            while True:
                snap = report["last"] = state(link)
                report["polls"] = report.get("polls", 0) + 1
                # From here on a bad receipt is inconclusive (main), never a verdict and never resubmitted.
                parts = batch_line(snap["batch"])
                if parts is None or parts[0] != name or parts[3] != steps:
                    raise ValueError("unmatched batch result")
                sample(track, meta, snap)
                collect_metrics(snap, report)
                status = parts[1]
                if status in ("accepted", "running"):
                    time.sleep(min(0.25, max(0, deadline - time.monotonic())))
                    continue
                if status == "completed":
                    if "intervals" not in snap or "free_bytes" not in snap:
                        raise ValueError("completed without terminal telemetry")
                    result = "passed"
                elif status in FINISHED:
                    result = "failed"
                else:
                    raise ValueError("unexpected final state")
                report["terminal"] = status
                report["result_ms"] = round((time.monotonic() - requested) * 1000, 2)
                counter, tail = log_tail(link)
                delta = (counter - baseline) & 0xffffffff
                report["log_bytes"] = delta
                report["log_truncated"] = delta > len(tail)
                report["log_tail"] = tail[-delta:].decode("latin1") if delta else ""
                return result
        finally:
            report.update(tx_bytes=transport.sent, rx_bytes=transport.received)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    target = p.add_mutually_exclusive_group(required=True)
    target.add_argument("--device", help="dedicated Linux serial tty at 38400 8N1")
    target.add_argument("--port", type=int, help="FS-UAE loopback TCP port")
    p.add_argument("--run", metavar="FILE", help="explicitly run a trusted awbatch (default probe only)")
    p.add_argument("--timeout", type=float, default=90, help="overall seconds")
    p.add_argument("--report", required=True, help="new private JSON receipt")
    p.add_argument("--build", required=True, help="operator-supplied build or image identifier")
    add_track_options(p)
    args = p.parse_args(argv)
    if not math.isfinite(args.timeout) or not 0 < args.timeout <= 7200:
        p.error("timeout must be positive and at most 7200 s")
    if args.port is not None and not 1 <= args.port <= 65535:
        p.error("invalid port")
    report = {"started": datetime.now(timezone.utc).isoformat(),
              "operator_build": args.build, "device": args.device, "port": args.port,
              "run_requested": False, "accepted": False, "result": "error"}
    try:
        # Reserve the receipt before any side effect on the guest.
        fd = os.open(args.report, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            start = time.monotonic()
            try:
                report["result"] = perform(args, report)
            except (Exception, KeyboardInterrupt) as exc:
                # Every failure, expected or not, still writes the receipt; after the run request it is inconclusive.
                report["error"] = str(exc) or ("interrupted" if isinstance(exc, KeyboardInterrupt)
                                               else type(exc).__name__)
                if report["run_requested"]:
                    report["result"] = "inconclusive"
                    report["advice"] = "Check guest state and log before another run. Do not replay."
            report["total_ms"] = round((time.monotonic() - start) * 1000, 2)
            json.dump(report, output, indent=2, sort_keys=True)
            output.write("\n")
    except OSError as exc:
        print(f"report error, inspect guest before retrying: {exc}", file=sys.stderr)
        return 2
    print(report["result"], args.report)
    return {"passed": 0, "probed": 0, "failed": 1}.get(report["result"], 2)


if __name__ == "__main__":
    sys.exit(main())
