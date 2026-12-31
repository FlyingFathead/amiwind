# SPDX-License-Identifier: GPL-3.0-or-later
"""Local serial console, script transfer and logs for one trusted debug session."""
import argparse
from contextlib import contextmanager
import errno
import json
import os
from pathlib import Path
import select
import time
import re
import secrets
import socket
import stat
import sys
import tempfile
import zlib

# The log dump is held back unless one invocation asks for it with this exact word: nothing else turns it on (no
# environment variable, no configuration, nothing the guest sends).
DUMP_OPT_IN = "--enable-dump"
DUMP_HELD_BACK = ("the log dump is held back in this build; use log for a snapshot or log --follow FILE to keep "
                  f"the console stream, or give dump {DUMP_OPT_IN} to download one log in this run")


class Refused(ValueError):
    """Guest refused a framed request and the link is still synchronized."""


class CaptureIncomplete(ValueError):
    """The game accepted the command or script, then its immediate console read failed."""


class LogGap(ValueError):
    """Console output after the last read has left the guest's ring, or the guest restarted. The link still works."""


class DumpHeldBack(ValueError):
    """The log dump is held back unless asked for: refused before any request, file or folder."""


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
    def __init__(self, sock, timeline=None):
        self.sock = sock
        self.timeline = timeline
        self.seq = 0
        self.seq = int(self.request(b"?"), 16)
        if not self.seq:
            raise ValueError("sequence exhausted")

    def request(self, op, payload=b""):
        if len(payload) > 256 or self.seq > 0xffffffff:
            raise ValueError("request too large or sequence exhausted")
        packet = frame(self.seq, op, payload)
        if self.timeline:
            self.timeline.sending(self.seq, op, payload)
        self.sock.sendall(packet)
        data = bytearray()
        while len(data) <= 1044:
            chunk = self.sock.recv(1045 - len(data))
            if self.timeline and b"\n" in chunk:
                received = self.timeline.stamp()
            if not chunk:
                raise EOFError("serial link closed")
            data.extend(chunk)
            if b"\n" in chunk:
                break
        seq, result, body = decode(bytes(data))
        if seq != self.seq or result not in (b"A", b"E"):
            raise ValueError("unexpected response")
        if self.timeline:
            self.timeline.response(received, result, body)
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

    def stage_script(self, data):
        token = self.put(data, script=True)
        if self.get(65536) != data:
            raise ValueError("script readback mismatch")
        return token

    def script(self, data):
        token = self.stage_script(data)
        expected = b"accepted serial-" + token + b".awdbg"
        if self.request(b"X", token) != expected:
            raise ValueError("wrong script acceptance")
        return expected

    def receive_script(self, macro=None):
        """Read a complete RAM script or exactly one locally authorized macro."""
        if macro is None:
            header = self.request(b"H")
            if not re.fullmatch(rb"[0-9a-f]{16}", header):
                raise ValueError("invalid script header")
            size, crc = int(header[:8], 16), header[8:]
        else:
            if len(macro) > 57 or not re.fullmatch(r"[a-z]+(?:/[A-Za-z0-9_-]+)+", macro):
                raise ValueError("use TYPE/NAME without suffix, at most 57 characters")
            header = self.request(b"M", macro.encode("ascii"))
            if not re.fullmatch(rb"[0-9a-f]{8}", header):
                raise ValueError("invalid macro header")
            size = int(header, 16)
        if not 1 <= size <= 65536:
            raise ValueError("script size outside 1..65536 bytes")
        data = bytearray()
        op, limit = (b"G", 256) if macro is None else (b"J", 512)
        for offset in range(0, size, limit):
            block = self.request(op, hx(offset))
            if len(block) != min(limit, size - offset):
                raise ValueError("short or oversized script reply")
            data.extend(block)
        if macro is not None:
            crc = self.request(b"K")
        if hx(zlib.crc32(data)) != crc or b"\0" in data:
            raise ValueError("script checksum mismatch or binary script")
        return bytes(data)

    def history(self, cursor=None):
        """Absolute byte and LF counters, modulo 2**32. Read a fixed window."""
        end, size, lines, discarded, lost, partial = self.log_header()
        start = discarded
        if cursor is not None:
            delta = (end - cursor[0]) & 0xffffffff
            if delta > size:
                missing = (discarded - cursor[1]) & 0xffffffff
                raise LogGap(f"log gap: {delta-size} bytes, {missing} line endings lost or guest restarted")
            start, size = cursor[1], delta
            lost = partial = False
        data = self.log_range(end, size)
        if (start + data.count(b"\n")) & 0xffffffff != lines:
            raise ValueError("log line sequence mismatch")
        return (end, lines), data, start, lost, partial

    def log_header(self):
        h = self.request(b"D")
        if not re.fullmatch(rb"[0-9a-f]{32}[01]{2}", h):
            raise ValueError("invalid log header")
        end, size, lines, discarded = (int(h[i:i+8], 16) for i in range(0, 32, 8))
        lost, partial = (v == 49 for v in h[32:])
        if size > 16384 or (lost and size != 16384) or (not lost and (end != size or discarded or partial)):
            raise ValueError("inconsistent log header")
        return end, size, lines, discarded, lost, partial

    def log_range(self, end, size):
        """The SIZE bytes before the absolute byte END."""
        data = bytearray()
        while len(data) < size:
            offset = (end - size + len(data)) & 0xffffffff
            length = min(512, size - len(data))
            try:
                chunk = self.request(b"D", hx(offset) + hx(length))
            except Refused as exc:
                if str(exc) != "log range expired":
                    raise
                raise LogGap(str(exc)) from exc
            if len(chunk) != length:
                raise ValueError("short log range")
            data.extend(chunk)
        return bytes(data)

    def newest(self, limit=4096):
        """After a LogGap, as history(): the newest whole lines, from LIMIT bytes at most. That is a quarter of the
        ring, so a guest that goes on printing does not overrun this read too. Nothing says how much is missing: after
        a restart the guest counts from zero again."""
        end, size, lines, discarded, lost, _ = self.log_header()
        length = min(size, limit)
        data = self.log_range(end, length)
        # Read whole, the window must add up as in history(). Of a part, the line endings before it are not known.
        if length == size and (discarded + data.count(b"\n")) & 0xffffffff != lines:
            raise ValueError("log line sequence mismatch")
        inside = lost or length < size      # it may begin inside a line: that piece is left out, never joined to one
        cut = data.find(b"\n") + 1 if inside else 0
        data = data[cut:]
        return (end, lines), data, (lines - data.count(b"\n")) & 0xffffffff, False, inside and not cut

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


def same_file(a, b):
    return (a.st_dev, a.st_ino) == (b.st_dev, b.st_ino)


def is_ours(st, ours):
    """ST (a stat, None for no file) is the regular file this dump wrote; OURS is its stat."""
    return st is not None and stat.S_ISREG(st.st_mode) and same_file(st, ours)


def lstat_or_none(path):
    try:
        return os.lstat(path)
    except FileNotFoundError:
        return None


def lookup(path, ours):
    """None when PATH (lstat, never followed) is the regular file this dump wrote, OURS its stat; otherwise what is
    seen there instead. A lookup that fails proves nothing: it is reported as such, never taken for the dump's file."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return "is gone"
    except OSError as exc:
        return f"could not be looked up ({exc})"
    return None if is_ours(st, ours) else "holds another file"


def written(st):
    """What a write, a truncation or a change of the file's links changes: its length and its modification and
    change times (to the resolution of the file system's clock)."""
    return st.st_size, st.st_mtime_ns, st.st_ctime_ns


OPEN_NOW = (os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
            | getattr(os, "O_NOCTTY", 0))


def open_ours(path, ours):
    """PATH opened for reading when a lookup (never followed) shows the regular file this dump wrote, OURS its stat,
    and the file opened is that file; otherwise ValueError, with what is seen instead. The open never follows a
    symbolic link and never waits: a pipe or a device put on the name is never waited on, and no terminal is taken."""
    why = lookup(path, ours)
    if why is not None:
        raise ValueError(f"it {why}")
    stream = os.fdopen(os.open(path, OPEN_NOW), "rb")
    try:
        if not is_ours(os.fstat(stream.fileno()), ours):
            raise ValueError(ANOTHER_FILE)
    except BaseException:
        stream.close()
        raise
    return stream


def read_back(stream, size):
    """Length and CRC32 of the open file from its start; ValueError past SIZE bytes."""
    stream.seek(0)
    crc = length = 0
    for block in iter(lambda: stream.read(65536), b""):
        crc = zlib.crc32(block, crc)
        length += len(block)
        if length > size:
            raise ValueError("log readback too long")
    return length, crc


ANOTHER_FILE = "it is another file"
OTHER_BYTES = "it holds other bytes"
LONGER = "it is longer"
NAME_TAKEN = "the name was given to another file while it was read back"
WRITTEN_TO = "it was written to"


def unchanged(stream, name, ours, size, crc, mtime=None):
    """None when STREAM, open on NAME, is the file this dump wrote, reads back from its start as SIZE bytes with CRC,
    and shows no change across the read: after it, with the handle still open, NAME (lstat) is still that regular
    file, and the handle and NAME show the length and the modification and change times the handle showed before
    the read, and the modification time MTIME when it is given. Otherwise what differs (one of the reasons above).
    NAME is looked at after every read, whatever the read showed: when it no longer holds that file, that is what is
    returned (NAME_TAKEN), also when the bytes read differ or run longer."""
    before = os.fstat(stream.fileno())
    if not is_ours(before, ours):
        return ANOTHER_FILE
    try:
        content = None if read_back(stream, size) == (size, crc) else OTHER_BYTES
    except ValueError:
        content = LONGER
    after, public = os.fstat(stream.fileno()), lstat_or_none(name)
    if not is_ours(public, ours):
        return NAME_TAKEN
    if content:
        return content
    if not written(before) == written(after) == written(public) or (mtime is not None and after.st_mtime_ns != mtime):
        return WRITTEN_TO
    return None


class Received:
    """The dump's output as its bytes arrive: each block is written to STREAM and its length and CRC32 are counted
    here, apart from any file. What a name or a copy holds later is compared with this count, never with what the
    dump's file itself holds."""
    def __init__(self, stream):
        self.stream, self.length, self.crc = stream, 0, 0

    def write(self, block):
        self.stream.write(block)
        self.length += len(block)
        self.crc = zlib.crc32(block, self.crc)

    def counted(self):
        return self.length, self.crc


LOST = "lost"


def holds(hold, path, ours, received, still=False):
    """Whether PATH, a name looked up a moment ago as the dump's file OURS, holds the bytes received: RECEIVED is
    their length and CRC as counted when they arrived (Received). The file is read through HOLD, its own handle, and
    the handle and PATH are looked at after the read (unchanged). None when it reads back as them with no change seen
    across the read; LOST when PATH no longer holds that file after the read, whatever the read showed (other bytes,
    a longer file, a write, an error): it is looked up again then, with HOLD still open, and a lookup that fails counts
    as lost too, so that a name is never said to hold the dump's file when another file is on it; otherwise the line
    that says what was seen: other bytes, a write during the read, a read that failed (never taken for a change).
    STILL words it for a file that was read back as them before (after the publication's link)."""
    unknown = f": whether it {'still ' if still else ''}holds the bytes received is not known"
    if hold is None:
        return "it could not be opened again" + unknown
    try:
        why = unchanged(hold, path, ours, *received)
    except OSError as exc:
        # Not read, or the name not looked at after the read: the name is named only while a lookup shows the file.
        return LOST if lookup(path, ours) is not None else f"it could not be read back ({exc})" + unknown
    if why is None:
        return None
    # A mismatch names PATH only while it is seen to hold the dump's file now: otherwise its own handle is the way.
    if why == NAME_TAKEN or lookup(path, ours) is not None:
        return LOST
    if why == WRITTEN_TO:
        return "it was written to while it was read back" + unknown
    if why in (OTHER_BYTES, LONGER):
        return ("it no longer reads back as the bytes received: it was changed in place" if still
                else "it does not read back as the bytes received")
    return f"it could not be checked ({why})" + unknown


def name_copy(copy, got, received):
    """The lines for COPY, made through the dump's own handle and read back through its name as GOT (length and CRC):
    the bytes received only when GOT is RECEIVED, the count made as they arrived; otherwise an unverified copy of
    what the dump's file held when it was copied."""
    if got == received:
        return [f"the bytes received are in {copy}"]
    return [f"an unverified copy of the dump's file as it remained is in {copy}",
            "it does not read back as the bytes received"]


def left(stage, name):
    """The two lines for the private folder STAGE once the dump's file has been in it, NAME being the name it was
    published or kept under. Nothing in that folder is ever removed by this tool: a name can be removed only by name,
    and another program can put a file on it between any look and the removal, which no look can rule out. So the
    lines say what the folder may hold, never that it holds the dump, and what a second name of a file means."""
    return (f"{stage} is left: it may still hold a second name (a hard link) of {name}, which this tool never "
            f"removes, as no look can prove that name still holds this file when it is removed\n"
            f"a hard link is no independent backup: a write through either name changes both, the bytes stay "
            f"readable through it after {name} is removed (sensitive data too) and use space until every name is "
            f"gone; look at what {stage} holds before removing anything from it")


def remove_stage(stage):
    """STAGE removed while it is empty (os.rmdir never removes a folder that holds anything): only before the dump's
    file is made in it. What could not be done, or None; the folder is then left."""
    try:
        os.rmdir(stage)
    except OSError as exc:
        return f"{stage} is left: it could not be removed ({exc})"
    return None


RESCUED = "rescued-"
RESCUE_TRIES = 3


def verified(path, mine, length, crc):
    """None when PATH, looked up (never followed) and opened by its name, is the file MINE (the stat of a handle that
    is still open, so its number cannot be given to another file meanwhile), reads back from its start as LENGTH bytes
    with CRC, and shows no change across the read (unchanged); otherwise what is seen instead. Nothing is opened
    that the lookup does not show to be that regular file, and the open never waits (a pipe put there is not read)."""
    why = lookup(path, mine)
    if why is not None:
        return why
    try:
        stream = os.fdopen(os.open(path, OPEN_NOW), "rb")
    except OSError as exc:
        return f"could not be opened ({exc})"
    with stream:
        try:
            return unchanged(stream, path, mine, length, crc)
        except OSError as exc:
            return f"could not be read back ({exc})"


def rescue(stage, hold):
    """A new private copy, in STAGE, of the dump's file read through HOLD, its own open handle: for when no name is
    seen to hold that file. Its name is short whatever the dump's name is (RESCUED and a few random characters), so it
    fits wherever FILE.partial fits. The copy is named only after it is read back through that name, while its own
    handle and HOLD are still open (verified), as the file written and holding the bytes copied. A name that holds
    anything else then is left as it is and said so, and a new copy is made under a fresh name, RESCUE_TRIES copies
    at most. Returns the copy's path and its length and CRC as read back through that name; None, None when no copy
    could be made, read or verified, and that is said."""
    def say(line):
        print(line, file=sys.stderr)
    if hold is None:
        say("the bytes received could not be kept: the dump's file could not be opened again")
        return None, None
    for _ in range(RESCUE_TRIES):
        try:
            fd, copy = tempfile.mkstemp(prefix=RESCUED, dir=stage)
            with os.fdopen(fd, "wb") as out:
                mine = os.fstat(out.fileno())
                hold.seek(0)
                crc = length = 0
                for block in iter(lambda: hold.read(65536), b""):
                    out.write(block)
                    crc = zlib.crc32(block, crc)
                    length += len(block)
                out.flush()
                # Through its name, with both handles still open: what a reader of that name gets.
                why = verified(Path(copy), mine, length, crc)
        except OSError as exc:
            say(f"the bytes received could not be kept: {exc}")
            return None, None
        if why is None:
            return copy, (length, crc)
        say(f"{copy} could not be verified ({why}): it is left as it is")
    say(f"the bytes received could not be kept: no copy could be verified through its name ({RESCUE_TRIES} tries)")
    return None, None


def after_link_error(target, ours, exc):
    """What is on TARGET after a hard link to it reported the error EXC: a link can be made and its success still be
    reported as an error. ("ours", line) when a lookup (never followed) shows the dump's file OURS on it; ("unknown",
    line) when that lookup fails; (None, None) when TARGET is gone or holds another file. The line says what was seen,
    never that the name is confirmed."""
    try:
        st = os.lstat(target)
    except FileNotFoundError:
        return None, None
    except OSError as again:
        return "unknown", (f"{target} could not be looked up ({again}) after its link reported an error ({exc}): "
                           f"whether it holds the dump's file is not known")
    if is_ours(st, ours):
        return "ours", f"{target} holds the dump's file although its link reported an error ({exc})"
    return None, None


def keep_partial(stage, staged, kept, ours, hold, received):
    """A failure before the publication: the dump's file kept as KEPT (never over a file) when that name is free and
    is looked up again and seen to hold the dump's file; the staging folder is then left beside it and named (left).
    Otherwise it is named in the staging folder: the staging name only while it is seen to hold the dump's file, else
    a copy made there through HOLD (rescue). A name is said to hold the bytes received only when the dump's file, read
    through HOLD, reads back as RECEIVED (their length and CRC as counted when they arrived) with no change seen
    across the read (holds); a copy only when it reads back as them (name_copy). Otherwise the lines say that it is
    unverified and what was seen. A link to KEPT that reports an error is looked at (after_link_error): when KEPT holds
    the dump's file all the same, that is said and it is checked as kept; when it cannot be looked up, that is said
    and the dump's file is named in the staging folder. No name is removed. Every line goes to the error output."""
    def say(line):
        print(line, file=sys.stderr)
    def copy():
        made, got = rescue(stage, hold)
        if made:
            for line in name_copy(made, got, received):
                say(line)
    def staged_or_copy():
        # The staging name may have been given to another file after it was checked: it is named only when it is
        # seen to hold the dump's file now; otherwise the dump's own handle is the last way to its bytes.
        why = holds(hold, staged, ours, received) if lookup(staged, ours) is None else LOST
        if why is None:
            say(f"the bytes received are in {staged}")
        elif why != LOST:
            say(f"the dump's file is kept, unverified, in {staged}")
            say(why)
        else:
            copy()
    if lookup(staged, ours) is not None:
        say(f"{stage} kept: it holds no file or one this dump did not write")
        copy()
        return
    try:
        os.link(staged, kept)  # the dump's file, kept for a look, never over a file
    except OSError as exc:
        # A link can be made and still report an error: KEPT is looked at, and checked as kept when it holds the file.
        state, line = after_link_error(kept, ours, exc)
        if line:
            say(line)
        if state != "ours":
            staged_or_copy()
            return
    why = lookup(kept, ours)
    if why is None:
        why = holds(hold, kept, ours, received)
        if why is None:
            say(f"the bytes received are kept as {kept}")
            say(left(stage, kept))
            return
        if why != LOST:
            say(f"the dump's file is kept, unverified, as {kept}")
            say(why)
            say(left(stage, kept))
            return
        # What is on the name now: another file, none, or a lookup that fails.
        why = lookup(kept, ours) or "was given to another file while it was read back"
    say(f"{kept} {why}")
    staged_or_copy()


def keep_stage(stage, staged, ours, hold, size, crc):
    """A failure after the publication's link, before it is confirmed: nothing is removed or replaced. The dump's file
    is kept in the staging folder and named as unverified: the staging name only while it is looked up before and
    after the dump's file is read back through HOLD and holds it both times; otherwise a copy made through HOLD
    (rescue). "The dump is kept" and "it still reads back as the bytes received" only when that read shows SIZE bytes
    with CRC, the count made as they arrived, and the handle and the staging name show no change across it (holds),
    or the copy reads back as them. Otherwise the lines say what is kept, the dump's file or a copy of it as it
    remained, and what was seen: other bytes, a write during the read, a read that failed (never taken for a change).
    Every line goes to the error output."""
    def say(line):
        print(line, file=sys.stderr)
    why = holds(hold, staged, ours, (size, crc), still=True) if lookup(staged, ours) is None else LOST
    if why is None:
        say(f"the dump is kept, unverified, in {staged}")
        say("it still reads back as the bytes received")
        return
    if why != LOST:
        say(f"the dump's file is kept, unverified, in {staged}")
        say(why)
        return
    path, got = rescue(stage, hold)
    if path is None:
        return
    if got == (size, crc):
        say(f"the dump is kept, unverified, in {path}")
        say("it still reads back as the bytes received")
    else:
        for line in name_copy(path, got, (size, crc)):
            say(line)


def save_dump(link, name, path, *, enabled=False):
    """Held back unless ENABLED is True itself (the client's dump DUMP_OPT_IN, for that one invocation): otherwise it
    raises DumpHeldBack before any request, file or folder, also for a value that is only true, such as 1.

    The dump is written into a new private folder beside PATH, never under a name another program could know,
    read back from it, published under PATH with a hard link (never over a file), and the published name is read back
    (the same file, its length and CRC, no change across the read) before success is printed. An existing PATH or
    PATH.partial is refused before any request, and neither name is ever removed or replaced. Before the publication
    a failure leaves nothing under PATH and keeps the dump's file as PATH.partial when that name is free and is seen
    to hold it. After the link, a failure names the dump in the staging folder as unverified. A link that reports an
    error is looked at (after_link_error), as it may have been made: a PATH seen to hold the dump's file then, or one
    that cannot be looked up, is said to be not confirmed as published and is left as it is, and the failure is
    handled as one after the link when it holds the dump's file, as one before it otherwise. The staging name, for
    the dump's own handle, and PATH, for its read back, are opened only as open_ours does: looked up first, never
    followed, never waited on (a pipe or a device put on a name is not read), and used only when the file opened is
    the dump's. Every name is looked up
    again before it is named; when none is seen to hold the dump's file (another file on it, a lookup that fails, a
    check that fails), it is copied through the dump's own open handle into the staging folder, under a short name
    (rescued- and a few characters) that fits wherever PATH.partial fits, and named only once that name reads back as
    the copy. What is named is called the bytes received only when it reads back as them, as counted when they
    arrived (Received), with no change seen across that read; otherwise it is named as unverified, with what was
    seen. No name is removed once the dump's file is in the staging folder: after a correct
    publication, and with PATH.partial, the folder is left with a warning that names it (left). Only a folder still
    empty before the dump's file is made in it is removed."""
    if enabled is not True:
        raise DumpHeldBack(DUMP_HELD_BACK)
    key = log_key(name)
    dest = Path(path)
    kept = dest.with_name(dest.name + ".partial")
    if os.path.lexists(dest):
        raise ValueError("destination exists")
    if os.path.lexists(kept):
        raise FileExistsError(errno.EEXIST, "a partial dump of an earlier run is in the way", str(kept))
    stage = Path(tempfile.mkdtemp(prefix=".aw_serial-", dir=dest.parent))
    staged = stage / dest.name
    ours = hold = size = crc = None
    received = Received(None)
    linked = False
    try:
        with private(staged) as output:
            ours = os.fstat(output.fileno())
            # What arrives is counted apart from the file: the evidence a kept name or a copy is compared with.
            received = Received(output)
            # The dump's own handle: its bytes stay reachable through it whatever becomes of the names.
            try:
                hold = open_ours(staged, ours)
            except ValueError as exc:
                raise ValueError(f"{staged} is not the file this dump wrote ({exc})") from None
            size, crc = link.dump(key, received)
        # The guest CRC covers bytes received. Verify the closed staging file too.
        if unchanged(hold, staged, ours, size, crc):
            raise ValueError("log readback mismatch")
        mtime = os.fstat(hold.fileno()).st_mtime_ns
        try:
            os.link(staged, dest)  # exclusive publication: FileExistsError when the name was taken meanwhile
        except OSError as exc:
            # A link can be made and still report an error: PATH is looked at, never reported as published, and a
            # PATH that holds the dump's file is handled as after the link (no PATH.partial beside it).
            state, line = after_link_error(dest, ours, exc)
            if line:
                print(f"{line}; it is not confirmed as published and is left as it is", file=sys.stderr)
            linked = state == "ours"
            raise
        linked = True
        try:
            final = open_ours(dest, ours)
        except ValueError as exc:
            raise ValueError(f"{dest} is not the file read back ({exc}); it is left as it is") from None
        with final:
            why = unchanged(final, dest, ours, size, crc, mtime)
            if why:
                raise ValueError(f"{dest} is not the file read back ({why}); it is left as it is")
    except BaseException:
        try:
            if ours is None:
                # Before the dump's file was made: the folder is removed only while it is empty.
                problem = remove_stage(stage)
                if problem:
                    print(problem, file=sys.stderr)
            elif not linked:
                keep_partial(stage, staged, kept, ours, hold, received.counted())
            else:
                keep_stage(stage, staged, ours, hold, size, crc)
        except Exception as exc:   # never hide the failure itself; nothing more is removed
            print(f"the dump's files could not be checked: {exc}; {stage} is left as it is", file=sys.stderr)
            if ours is not None:
                # No name was seen to hold the bytes received: the dump's own handle is the last way to them.
                try:
                    copy, got = rescue(stage, hold)
                except Exception as again:
                    copy = None
                    print(f"the bytes received could not be kept: {again}", file=sys.stderr)
                if copy:
                    for line in name_copy(copy, got, received.counted()):
                        print(line, file=sys.stderr)
        raise
    finally:
        if hold is not None:
            hold.close()
    print(f"{size} bytes, crc32={crc:08x}", dest)
    print(f"warning: published and checked; {left(stage, dest)}", file=sys.stderr)


def display(data):
    # No terminal control sequences from the guest.
    text = "".join(chr(c) if 32 <= c < 127 or c in (9, 10) else f"\\x{c:02x}" for c in data)
    print(text, end="", flush=True)


# The console's typed input: one line is at most this many bytes before its line feed; a longer one is refused.
CONSOLE_LINE_MAX = 8192


class ConsoleInput:
    """The console's typed lines, read from the descriptor FD as the bytes come: select, then os.read of what is
    there, never a buffered readline (it can hold lines select no longer sees, or wait for the rest of one).

    A line is complete only at its line feed. Complete lines are queued in order and each comes out once; a read is
    made only when none is queued, so the queue holds at most one read's lines. A partial line is held up to LIMIT
    bytes: a line longer than that is refused with a message (when its bytes pass the limit, also before its line
    feed comes), and the rest of it, up to its line feed, is dropped unsent. eof is set when the writer has closed;
    a partial line left then is never sent."""

    def __init__(self, fd, limit=CONSOLE_LINE_MAX):
        self.fd = fd
        self.limit = limit
        self.partial = bytearray()
        self.lines = []
        self.skipping = False
        self.eof = False

    def read(self, timeout):
        """Wait up to TIMEOUT seconds for input and queue what complete lines it brings. Never reads while a line
        is queued or after the end."""
        if self.lines or self.eof or not select.select([self.fd], [], [], timeout)[0]:
            return
        data = os.read(self.fd, 4096)
        if not data:
            self.eof = True
            if self.partial and not self.skipping:
                print("console input ended inside a line; it is not sent", file=sys.stderr, flush=True)
            self.partial.clear()
            return
        self.feed(data)

    def feed(self, data):
        while data:
            cut = data.find(b"\n")
            part, data = (data, b"") if cut < 0 else (data[:cut], data[cut + 1:])
            if not self.skipping:
                self.partial += part
                if len(self.partial) > self.limit:
                    print(f"console line longer than {self.limit} bytes refused, not sent", file=sys.stderr,
                          flush=True)
                    self.partial.clear()
                    self.skipping = True
            if cut < 0:
                return
            if self.skipping:   # the line feed of a refused line: the next line starts after it
                self.skipping = False
            else:
                self.lines.append(bytes(self.partial))
                self.partial.clear()

    def next_line(self):
        return self.lines.pop(0)

    def quit_next(self):
        """True when the next queued line is /quit: the console then ends before any further guest request (a log
        poll or a position sample could wait for a silent guest). Blank lines before it, which send nothing, are
        dropped; no other line is passed over or looked past."""
        while self.lines and not os.fsdecode(self.lines[0]).strip():
            self.lines.pop(0)
        return bool(self.lines) and os.fsdecode(self.lines[0]).strip() == "/quit"


def stream(link, output=None, interactive=False, duration=None, track=None, meta=None):
    """Preserve the original bytes. A separate index maps line IDs to byte offsets.

    Interactive: every typed line is handled once, in order, as soon as its line feed has come, with the log polled
    before each one and while a line is only partly typed. With DURATION, no line is started at or after the end,
    also one that was complete before it. /quit, or the end of the input, ends the stream at once: a queued /quit
    is seen before the next log poll or position sample, so it needs no further answer from the guest."""
    from aw_serial_run import sample, state
    next_sample = 0
    cursor = None
    history = []
    deadline = time.monotonic() + duration if duration else None
    console = ConsoleInput(sys.stdin.fileno()) if interactive else None
    if output:
        raw, index = output
    while True:
        if console is not None and console.quit_next():
            return   # a local line: no guest request before it, none after it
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
        if not console.lines:
            # Nothing complete to send: wait briefly for input, then poll the log again (also while a line is
            # only partly typed) before a line that came is started.
            console.read(0.1)
            if console.eof and not console.lines:
                return
            continue
        text = os.fsdecode(console.next_line()).strip()
        if text == "/quit":
            return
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


def save_script(link, path, macro=None):
    dest = Path(path)
    if dest.suffix != ".awdbg" or os.path.lexists(dest):
        raise ValueError("choose a new .awdbg output")
    data = link.receive_script(macro)
    # In a trusted local output folder, publish only after a complete readback.
    # A competing destination causes the link to fail without overwriting it.
    with tempfile.TemporaryDirectory(prefix=".aw-script-", dir=dest.parent) as folder:
        staged = Path(folder) / "received"
        with private(staged) as out:
            if out.write(data) != len(data):
                raise OSError("short local script write")
            out.flush()
            os.fsync(out.fileno())
            ours = os.fstat(out.fileno())
        with open_ours(staged, ours) as stream:
            if stream.read(len(data) + 1) != data:
                raise ValueError("local script readback mismatch")
        os.link(staged, dest, follow_symlinks=False)
    print(f"received {len(data)} bytes, CRC32 {zlib.crc32(data):08x}, no execution")


def dispatch(args, link):
    if args.action == "dump":
        # Held back unless this invocation asked for it (DUMP_OPT_IN): refused before any request otherwise.
        if getattr(args, "enable_dump", None) is not True:
            raise DumpHeldBack(DUMP_HELD_BACK)
        return save_dump(link, args.name, args.output or args.name.replace(":", "-") + ".dump", enabled=True)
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
    elif args.action == "script-put":
        data = script_bytes(args.path)
        link.stage_script(data)
        print(f"staged {len(data)} bytes, CRC32 {zlib.crc32(data):08x}, no execution")
    elif args.action == "script-get":
        save_script(link, args.output, args.macro)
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


# One trusted local terminal. The game still uses the original checked frames.
def terminal_address(value):
    match = re.fullmatch(r"(127\.0\.0\.1|\[::1\]):([0-9]{1,5})", value)
    if not match or not 1 <= int(match[2]) <= 65535:
        raise ValueError("use 127.0.0.1:PORT or [::1]:PORT (1..65535)")
    return match[1].strip("[]"), int(match[2])


class TerminalInput:
    """Bounded ASCII lines. Ignore subnegotiation, decline options, never echo."""
    def __init__(self):
        self.line = bytearray()
        self.mode = self.option = 0
        self.cr = self.bad = False

    def feed(self, data, send):
        for b in data:
            if self.mode == 1:
                self.mode = 0
                if b in (251, 252, 253, 254):
                    self.option, self.mode = b, 2
                elif b == 250:
                    self.mode = 3
                elif b == 255:
                    self.bad = True
                elif b in (244, 248):
                    self.line.clear()
                    self.bad = False
                elif b == 247 and self.line:
                    self.line.pop()
                continue
            if self.mode == 2:
                if self.option in (251, 253):
                    send(bytes((255, 254 if self.option == 251 else 252, b)))
                self.mode = 0
                continue
            if self.mode == 3:
                if b == 255:
                    self.mode = 4
                continue
            if self.mode == 4:
                self.mode = 0 if b == 240 else 3
                continue
            if b == 255:
                self.mode = 1
                continue
            if self.cr and b in (0, 10):
                self.cr = False
                continue
            self.cr = b == 13
            if b in (10, 13):
                value = None if self.bad else self.line.decode("ascii").strip()
                self.bad = False
                self.line.clear()
                yield value
            elif b in (8, 127):
                if self.line:
                    self.line.pop()
            elif not 32 <= b < 127 or len(self.line) >= 255:
                self.bad = True
            else:
                self.line.append(b)


def terminal_text(data):
    # Console data cannot introduce a terminal escape, a carriage return or an IAC.
    return "".join(chr(b) if 32 <= b < 127 or b == 9 else "\r\n" if b == 10
                   else f"\\x{b:02x}" for b in data.replace(b"\r\n", b"\n")).encode("ascii")


def terminal_read(listener, client, seconds):
    if listener is None:  # The paired Toolkit tab supplies a bounded input queue.
        return client.receive(seconds)
    ready = select.select([listener, client], [], [], seconds)[0]
    if listener in ready:
        other, _ = listener.accept()
        with other:
            other.settimeout(.2)
            try:
                other.sendall(b"Busy. One local terminal only.\r\n")
            except OSError:
                pass
    if client in ready:
        return client.recv(1024)
    return None


def terminal_tty_profile(fd):
    """A kernel readback, not a measurement of the wire or the other serial port."""
    import termios as t
    a = t.tcgetattr(fd)
    if (a[4:6] != [t.B38400, t.B38400] or (a[2] & t.CSIZE) != t.CS8 or
            a[2] & (t.PARENB | t.CSTOPB | t.CRTSCTS) or a[0] & (t.IXON | t.IXOFF | t.IXANY)):
        raise ValueError("local tty did not retain 38400 8N1 with flow control off")
    return b"Linux tty readback OK. XON/XOFF off, RTS/CTS off."


class BridgeTimeline:
    """PC observations only. Keep the ordinary console and wire formats unchanged."""

    def __init__(self, stream):
        self.stream = stream
        self.start = time.monotonic_ns()
        self.pending = None
        self.ranges = []
        self.initial = True
        self.polls = 0
        self.longest_poll = 0

    @staticmethod
    def stamp():
        return time.monotonic_ns(), time.time_ns()

    def event(self, event, at=None, **fields):
        mono, wall = at or self.stamp()
        seconds, fraction = divmod(wall, 1_000_000_000)
        utc = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(seconds))
        row = dict(utc=f"{utc}.{fraction // 1000:06d}Z",
                   elapsed_ms=(mono - self.start) / 1_000_000, event=event, **fields)
        self.stream.write((json.dumps(row, ensure_ascii=True) + "\n").encode("ascii"))

    def sending(self, seq, op, payload):
        self.pending = (seq, op.decode("ascii"), bool(payload), self.stamp())

    def response(self, at, result, body):
        seq, op, has_data, sent = self.pending
        self.pending = None
        rtt = (at[0] - sent[0]) / 1_000_000
        if op == "D" and result == b"A":
            # Only publish ranges once the whole window and line count check out.
            if has_data:
                self.ranges.append((seq, sent, at, len(body)))
            else:
                self.longest_poll = max(self.longest_poll, rtt)
                self.polls += 1
                self.header = (seq, sent, at)
            return
        self.event("TX", sent, seq=seq, op=op)
        self.last_reply = at
        detail = {"reply": body.decode("latin-1")} if op == "S" or result == b"E" else {}
        self.event("ACK" if result == b"A" else "REFUSED", at, seq=seq, op=op, rtt_ms=rtt, **detail)
        self.stream.flush()

    def received(self, offset, data, line, lost, partial):
        if data:
            seq, sent, at = self.header
            self.event("POLL", at, seq=seq, polls=self.polls, max_poll_ms=self.longest_poll,
                       initial=self.initial, rtt_ms=(at[0] - sent[0]) / 1_000_000, lost=lost, partial=partial)
            start = len(data) - sum(size for *_, size in self.ranges)   # below 0: the cut line of Link.newest
            for seq, sent, at, size in self.ranges:
                end = start + size
                pos = max(start, 0)
                while pos < end:
                    lf = data.find(b"\n", pos, end)
                    stop = end if lf < 0 else lf + 1
                    self.event("RX", at, seq=seq, initial=self.initial, line=(line + 1) & 0xffffffff,
                               start=offset + pos, end=offset + stop, complete=lf >= 0,
                               rtt_ms=(at[0] - sent[0]) / 1_000_000,
                               text=data[pos:stop].decode("latin-1"))
                    if lf >= 0:
                        line = (line + 1) & 0xffffffff
                    pos = stop
                start = end
            self.ranges.clear()
            self.polls = 0
            self.longest_poll = 0
            self.stream.flush()
        self.initial = False

    def gap(self, offset, expired):
        """The next RX does not follow the last one. OFFSET: where the raw capture goes on."""
        self.ranges.clear()
        self.event("GAP", start=offset, reason="log range expired" if expired else "log overrun or guest restart")
        self.stream.flush()

    def close(self, reason, unsent=None):
        if self.pending:
            seq, op, _, sent = self.pending
            self.event("TX", sent, seq=seq, op=op)
        if unsent:
            self.event("CANCELLED", text=unsent[0], reason=unsent[1])
        if reason not in ("/quit", "terminal EOF"):
            self.event("ERROR", reason=reason)
        self.event("CLOSE", reason=reason)
        self.stream.flush()


@contextmanager
def terminal_link(args, timeline=None):
    if args.device:
        if os.name != "posix":
            raise ValueError("physical serial needs a Linux tty on this version")
        from aw_serial_run import serial_port, Transport
        with serial_port(args.device) as fd:
            profile = terminal_tty_profile(fd)
            yield Link(Transport(fd, float("inf")), timeline), profile
    else:
        with socket.create_connection(("127.0.0.1", args.port), timeout=8) as sock:
            yield Link(sock, timeline), b"Emulator loopback. No physical UART readback."


def terminal_pump(link, listener, client, reader, queued, output, script, version, now, status):
    cursor = None
    history = []
    carry = b""
    raw, index, transcript = output
    timeline = link.timeline
    first = True
    missed = False

    def show(data):
        if transcript:
            transcript.write(data)
            transcript.flush()
        client.sendall(data)

    def say(data):
        show(terminal_text(data.rstrip(b"\r\n") + b"\n"))

    def heading():
        say(b"----------------")
        say(("PC session start  " + now.astimezone().isoformat(timespec="seconds")).encode())
        say(("UTC session start " + now.isoformat(timespec="seconds")).encode())
        say(b"AmigaOS clock     not in the serial header")
        say(status)
        say(b"----------------")

    def read_log():
        """What the guest printed since the last read. After a gap, said once: the newest it still holds, or None when
        that is gone too (the next poll looks again). The session and an accepted command stand either way."""
        nonlocal carry, missed
        if not missed:
            try:
                return link.history(cursor)
            except LogGap as exc:
                missed, carry = True, b""
                if raw:
                    index.write(f"gap {raw.tell()}\n".encode())
                    index.flush()
                    timeline.gap(raw.tell(), exc.__cause__ is not None)
                show(b"\r\n")      # the last line shown may be only half of one
                say(b"GAP. The game printed more than the link could read, or it restarted. Output is missing here.")
        try:
            return link.newest()
        except LogGap:
            if timeline:
                timeline.ranges.clear()
            return None

    def update():
        nonlocal cursor, carry, missed
        got = read_log()
        if got is None:
            return
        cursor, data, line, lost, partial = got
        if raw:
            offset = raw.tell()
            start_line = line
            if missed:
                index.write(f"resumed {line+1} partial {int(partial)}\n".encode())
            elif offset == 0 and data:
                index.write(f"first {line+1} discarded {line} partial {int(partial)}\n".encode())
            raw.write(data)
            for i, byte in enumerate(data):
                if byte == 10:
                    line = (line + 1) & 0xffffffff
                    index.write(f"{line} {offset+i+1}\n".encode())
            raw.flush()
            index.flush()
            timeline.received(offset, data, start_line, lost, partial)
        missed = False
        if lost:
            say(b"INCOMPLETE before attach. See the line index for discarded output.")
        if data:
            data = carry + data
            carry = b"\r" if data.endswith(b"\r") else b""
            if carry:
                data = data[:-1]
            if data:
                show(terminal_text(data))

    heading()
    say(b"AmiWind console. /link  /state  /history  /version  /script NAME  /quit")
    if version:
        queued.insert(0, "dbg ver")
    due = 0
    while True:
        if first or time.monotonic() >= due:
            update()
            first = False
            due = time.monotonic() + .10
        if not queued:
            data = terminal_read(listener, client, max(0, due - time.monotonic()))
            if data == b"":
                return "terminal EOF"
            if data:
                queued.extend(reader.feed(data, client.sendall))
            if not queued:
                continue
            # A command just taken gets its INPUT line before the link is used again, so a failed poll cannot hide it.
        word = queued.pop(0)
        if word is None:
            say(b"Refused. Enter up to 255 printable ASCII characters.")
            continue
        if not word:
            continue
        if timeline:
            started = timeline.stamp()
            timeline.event("INPUT", started, text=word)
            timeline.stream.flush()
        if word == "/quit":
            if carry:
                show(terminal_text(carry))
            say(b"Closing PC session. To disable serial debug, enter aw_serial_debug 0 on the Amiga.")
            return "/quit"
        if transcript:
            transcript.write(b"> " + word.encode() + b"\r\n")
            transcript.flush()
        try:
            if word == "/link":
                say(status)
                continue
            if word == "/history":
                for i, item in enumerate(history, 1):
                    say(f"{i} {item}".encode())
                continue
            if word == "/state":
                say(link.request(b"S"))
                continue
            if word == "/version":
                heading()
                word = "dbg ver"
            if word.startswith("/script "):
                if script is None or word[8:] != script[0]:
                    say(b"Refused. Only the script selected at bridge launch is available.")
                    continue
                response = link.script(script[1])
            elif word.startswith("/"):
                say(b"/link  /state  /history  /version  /script NAME  /quit")
                continue
            else:
                try:
                    validate_command(word)
                except ValueError as exc:
                    say(str(exc).encode())
                    continue
                history.append(word)
                history = history[-100:]
                response = link.command(word)
            # Finish the synchronous request and poll once before consuming a queued /quit.
            if timeline:
                accepted = timeline.last_reply
                timeline.event("ACCEPTED", accepted, reply=response.decode("ascii"),
                               command_ms=(accepted[0] - started[0]) / 1_000_000)
                timeline.stream.flush()
            say(response)
        except Refused as exc:
            say(b"Refused by game: " + str(exc).encode("ascii", "replace"))
            continue
        # R or X succeeded. Failure of the first D does not undo that acceptance.
        try:
            update()
        except (EOFError, OSError, ValueError) as exc:
            # Refused is a ValueError. A broken link or an invalid log window also leaves the acceptance intact.
            cause = type(exc).__name__
            say(f"Capture incomplete after acceptance ({cause}). Do not resend.".encode("ascii"))
            raise CaptureIncomplete(str(exc)) from exc
        due = time.monotonic() + .10


def terminal_session(args, listener, client, code, script=None):
    client.settimeout(3)
    reader = TerminalInput()
    end = time.monotonic() + 90
    client.sendall(b"AmiWind local console. Enter the one-time code from the host window:\r\n")
    while True:
        remaining = end - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("terminal pairing expired")
        data = terminal_read(listener, client, remaining)
        if data == b"":
            return
        if not data:
            continue
        lines = list(reader.feed(data, client.sendall))
        if lines:
            if not secrets.compare_digest(lines.pop(0) or "", code):
                client.sendall(b"Pairing refused.\r\n")
                return
            break
    return paired_terminal(args, listener, client, reader, lines, script)


def paired_terminal(args, listener, client, reader, lines, script):
    """Run one already paired local terminal with the same capture and protocol."""
    from contextlib import ExitStack
    with ExitStack() as stack:
        files = [None] * 3
        timeline = None
        if args.follow:
            paths = [args.follow + suffix for suffix in ("", ".lines", ".session", ".timeline")]
            if any(os.path.lexists(path) for path in paths):
                raise ValueError("choose a new log name, including .lines, .session and .timeline")
            files = [stack.enter_context(private(path)) for path in paths]
            timeline = BridgeTimeline(files.pop())
        from datetime import datetime, timezone
        _, index, transcript = files
        now = datetime.now(timezone.utc)
        begin = time.monotonic()
        target = "Linux tty" if args.device else f"emulator 127.0.0.1:{args.port}"
        settings = "Fixed profile 38400 baud, 8N1 (8 data bits, no parity, 1 stop bit)."

        def record(message):
            if transcript:
                transcript.write(("\r\n" + message + "\r\n").encode("ascii"))
                transcript.flush()
            print(message, flush=True)

        record(f"UTC {now.isoformat(timespec='seconds')}  Opening {target}. {settings}")
        stage = "open or handshake"
        reason = "unexpected interruption"
        try:
            if timeline:
                timeline.event("OPEN", target=target, profile=settings)
                timeline.stream.flush()
            with terminal_link(args, timeline) as (link, profile):
                elapsed = (time.monotonic() - begin) * 1000
                stage = "session"
                if timeline:
                    timeline.event("READY", open_ms=elapsed, profile=profile.decode("ascii"))
                    timeline.stream.flush()
                status = (f"{target}. {settings}\n{profile.decode('ascii')}\n"
                          f"Serial handshake OK. Open and handshake took {elapsed:.1f} ms.").encode("ascii")
                print(status.decode("ascii"), flush=True)
                reason = terminal_pump(link, listener, client, reader, lines, files, script,
                                       args.version_report, now, status)
                stage = "host close"
        except KeyboardInterrupt:
            reason = f"operator interrupt during {stage}"
            if index:
                index.write(b"stopped by operator\n")
            raise
        except (EOFError, OSError, ValueError) as exc:
            reason = f"{stage} failed ({type(exc).__name__})"
            if index:
                index.write(b"incomplete " + type(exc).__name__.encode() + b"\n")
            raise
        finally:
            # The paired tab's command that the bridge never took. Nothing else in these logs names it.
            unsent = client.unsent() if listener is None else None
            if timeline:
                timeline.close(reason, unsent)
            if unsent:
                record(f"Cancelled before send ({unsent[1]}): {unsent[0]}")
            end = datetime.now(timezone.utc).isoformat(timespec="seconds")
            record(f"UTC {end}  PC session ended after {time.monotonic() - begin:.2f} s. {reason}. "
                   "Amiga port state unconfirmed.")
        if index:
            index.write(b"stopped\n")


def terminal_bridge(args):
    host, port = terminal_address(args.listen)
    if not args.device and host == "127.0.0.1" and port == args.port:
        raise ValueError("use different terminal and emulator ports")
    script = None
    if args.allow_script:
        name = Path(args.allow_script).name
        if not re.fullmatch(r"[A-Za-z0-9_.-]+\.awdbg", name):
            raise ValueError("select a local .awdbg file with a simple name")
        data = script_bytes(args.allow_script)
        if not 1 <= len(data) <= 65536 or b"\0" in data:
            raise ValueError("invalid script")
        script = name, data
    with socket.socket(socket.AF_INET6 if host == "::1" else socket.AF_INET) as listener:
        listener.bind((host, port))
        listener.listen(1)
        listener.settimeout(90)
        code = secrets.token_hex(6)
        print(f"Local terminal {args.listen}   One-time code {code}   Connect within 90 seconds.", flush=True)
        client, _ = listener.accept()
        with client:
            terminal_session(args, listener, client, code, script)



def main():
    p = argparse.ArgumentParser(description=__doc__)
    target = p.add_mutually_exclusive_group()
    target.add_argument("--port", type=int, help="emulator loopback port (default 1234)")
    target.add_argument("--device", help="dedicated Linux serial tty at 38400 8N1")
    sub = p.add_subparsers(dest="action", required=True)
    for op in ("state", "get"):
        sub.add_parser(op)
    from aw_serial_run import add_track_options
    bridge = sub.add_parser("bridge", allow_abbrev=False, help="one local Raw or Telnet terminal")
    bridge.add_argument("--listen", default="127.0.0.1:2323", help="127.0.0.1:PORT or [::1]:PORT")
    bridge.add_argument("--follow", metavar="FILE", help="new raw log, .lines index, .session transcript and .timeline timing log")
    bridge.add_argument("--allow-script", metavar="FILE.awdbg", help="make one named local script available")
    bridge.add_argument("--version-report", action="store_true", help="ask the game for dbg ver after pairing")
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
    # Held back unless asked for: without DUMP_OPT_IN on this run's command line (never after "--") it is refused
    # below, whatever else follows it, before any connection or file is opened; with it, its own arguments are read
    # only then. Any other command refuses the word as an unrecognized argument.
    sub.add_parser("dump", add_help=False,
                   help=f"held back: dump {DUMP_OPT_IN} NAME [-o FILE] downloads one known guest log in this run")
    sub.add_parser("script", help="verify then execute a trusted .awdbg file").add_argument("path")
    sub.add_parser("script-put", help="stage a script in guest RAM without running it").add_argument("path")
    receive = sub.add_parser("script-get", allow_abbrev=False, help="save the staged script or an approved guest macro")
    receive.add_argument("--macro", metavar="TYPE/NAME", help="exact -awserialexport=TYPE/NAME approved at guest start")
    receive.add_argument("-o", "--output", required=True, metavar="NEW.awdbg")
    sub.add_parser("put").add_argument("path")
    sub.add_parser("run").add_argument("token")
    sub.add_parser("cmd").add_argument("command")
    args, extra = p.parse_known_args()
    if args.action == "dump":
        # The opt-in counts only as an option of its own, never as a value after "--".
        if DUMP_OPT_IN not in (extra[:extra.index("--")] if "--" in extra else extra):
            p.exit(2, f"{p.prog} dump: {DUMP_HELD_BACK}\n")
        dump = argparse.ArgumentParser(prog=f"{p.prog} dump", allow_abbrev=False,
                                       description="Download one known guest log with CRC verification. Held back "
                                                   f"in this build: it runs only with {DUMP_OPT_IN}, in this run.")
        dump.add_argument(DUMP_OPT_IN, dest="enable_dump", action="store_true", required=True,
                          help="run the held-back dump in this invocation")
        dump.add_argument("name", help="qconsole, profile, log:NAME, combat:NAME, frames:NAME or walk:NAME")
        dump.add_argument("-o", "--output")
        dump.parse_args(extra, namespace=args)
        extra = []
    if extra:
        p.error("unrecognized arguments: " + " ".join(extra))
    if args.port is None:
        args.port = 1234
    if not 1 <= args.port <= 65535:
        p.error("invalid port")
    if args.action == "bridge":
        return terminal_bridge(args)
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
