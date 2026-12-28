#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Live feeds of scripted test sessions for the AmiWind Toolkit's Live Feed page (docs/LIVE_FEED.md): the format, the
writer a test harness calls while a session runs, and the reader the Toolkit server lists the sessions with. Python
standard library only. Nothing here runs inside the game: the picture is taken from the emulator's screen outside it.

THE LIVE FOLDER holds one folder per session, named by its id (letters, digits and . _ -, up to 81 characters), with:
  status.json  format "amiwind-live", schema 1 (config/schemas/amiwind-live-1.json): the macro or script, the step (its
               number, of how many, its text), the last result line, the place when known, the state (running, passed,
               failed, stalled) and the time of every update
  frame.png or frame.jpg   the newest picture of the session's screen
Both are written whole into a temporary file beside them (its name starts with a dot) and renamed into place, so a reader
never sees half a file. The reader also serves a picture only when it is a whole PNG or JPEG, so a picture another program
writes in place is never served half written either.

  live_feed.py start    --live DIR --session ID --macro NAME [--run RUN] [--who NAME] [--title TEXT] [--steps N]
                        [--stall-after S] [--version V] [--commit C] [--build B] [--repo CHECKOUT]
                        [--why-todo ID] [--why-register ID] [--print-run]
                        (--print-run: the run's id, start time and start id on stdout, "RUN STARTED START_ID", for
                        the calls below that name their run)
  live_feed.py step     --live DIR --session ID --n N [--of M] --text TEXT
  live_feed.py result   --live DIR --session ID --text LINE
  live_feed.py where    --live DIR --session ID [--map M] [--space interior|exterior] [--cell C] [--region R]
                        [--local "X Y Z"] [--global "X Y Z"] [--facing DEG] [--tilt DEG] [--clicked TEXT]
  live_feed.py update   --live DIR --session ID [--n N [--of M] --text TEXT] [--result LINE] [the where options]
                        the step, the result and the place in one write (an empty place option is passed over)
  live_feed.py frame    --live DIR --session ID --file PICTURE     (copied in whole; PICTURE itself is left as it is)
  live_feed.py grab     --live DIR --session ID --input :99 [--input-format x11grab] [--width 512] [--every S]
                        one still of a screen through ffmpeg (or one every S seconds until the session ends)
  live_feed.py stalled  --live DIR --session ID --expect-run RUN --expect-started T --expect-start-id ID [--text WHY]
  live_feed.py finish   --live DIR --session ID --expect-run RUN --expect-started T --expect-start-id ID
                        --state passed|failed
                        [--text LINE] [--clip FILE] [--still FILE ...]
                        [--gallery INDEX --media-root DIR [--what TEXT] [--going-on TEXT] [--repo CHECKOUT]]
  live_feed.py list     --live DIR [--json]           the sessions as the Toolkit lists them
  live_feed.py settings --live DIR [--settings FILE]  the folder a Toolkit server started without --live shows
  live_feed.py video    --live DIR --session ID [--lease stdin] [--test-pattern] [--for S]
                        the session's screen and sound as a live WebM stream on stdout, while someone watches
  live_feed.py relay    [--server URL] [--docker [DOCKER] | --local]
                        feed a Toolkit server the streams its players want (runs `video` where each session runs)
  live_feed.py self-test

LIVE VIDEO (docs/LIVE_FEED.md "Watching a session live"): a session started with `start --video` records how its screen
and sound can be captured (its X display, its PulseAudio source, the machine or container it runs in). Nothing is encoded
until someone opens the session's player in the Toolkit: the Toolkit server then lists the session as wanted
(/live/wanted.json), a relay that can reach the session (`live_feed.py relay`) runs `live_feed.py video` there and sends
its output to the server (POST /live/feed/ID), and the server passes it to the viewers in memory. The last viewer
leaving ends the feed, which ends the encoder. No video file is written anywhere.

Writes are best effort: a status or a picture that cannot be written is said on stderr and the run goes on (exit 0;
--strict makes it exit 1). A wrong argument (a session id, a state, a session that has not started) is refused with
exit 2. finish exits 3 when the run's end is written but its files could not be added to the gallery.

A STALL REPORT AND AN END NAME THEIR RUN (docs/LIVE_FEED.md "Late writers"): stalled and finish come from a writer that
started the run itself, or that names it: its run id, its start time AND its start id (--expect-run RUN --expect-started
T --expect-start-id ID, as start --print-run prints them; LiveSession expect=(RUN, T, ID)). Every start draws a start
id of its own (random), so no two runs share an identity, even where the slot's status went away and a new start came
in the same millisecond. A call by the session id alone is refused (exit 2) and
changes nothing, whichever run the session holds: one command-line call is a writer of its own, and by the session id
alone it cannot tell the run it was meant for from a run started in the slot since. A named run that the session no
longer holds is refused (finish: NOT RECORDED, exit 1, with or without --strict), and so is an end other than the one
the run recorded itself (passed stays passed). The gallery's second finish of the same run names it too.

ONE RUN, ONE END: every change of the status reads the latest status first, under a lock on the session folder, and
writes from it. A writer that named, started or read a run writes only to that run, whatever it reads later: once the
session was started again, its late steps, results, stall reports and finish are refused. A start binds its writer
only once it is written; a writer whose start was not written, or was refused, is bound to no run (bound() is None) and
reads and writes no status until one is, and a start that finds a status file it cannot read (a start time that is no
finite number among it) or a start time it cannot follow is refused (the run there could not be told apart from the
new one). A run that has ended (passed or failed) takes no
later step, result, place or stall report from any writer; only a second finish of the same run with the same end (the
gallery's) is taken, and it keeps the first end time. A writer bound to a run whose status cannot be read again writes
nothing (what it read before is never written back). A refused late write is said on stderr like a failed one
(--strict: exit 2). EVERY STATUS WRITER TAKES THE LOCK, OR WRITES NOTHING (start, step, result, place, stall report,
end): a lock that only some writers take keeps none of them apart, so where the session folder cannot be locked (a
system without flock, such as Windows, or a flock the system refuses on that folder) the call writes nothing, says
why like a failed write (--strict: exit 1; finish: NOT RECORDED, exit 1), and the run goes on.
"""
import argparse
import collections
import contextlib
import json
import math
import os
import re
import secrets
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import zlib
from pathlib import Path

try:
    import fcntl
except ImportError:           # a system without flock (Windows): the latest status is still read and checked, unlocked
    fcntl = None

sys.path.insert(0, str(Path(__file__).resolve().parent))

FORMAT, SCHEMA = 'amiwind-live', 1
LIST_FORMAT = 'amiwind-live-list'
STATUS = 'status.json'
FRAMES = ('frame.png', 'frame.jpg', 'frame.jpeg')
STATES = ('running', 'passed', 'failed', 'stalled')
ENDED = ('passed', 'failed')
SESSION_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$')
STALL_AFTER_S = 60.0          # a running session whose status has not moved for this long is shown as stalled
KEEP_HOURS = 12.0             # a session whose status has not moved for this long (an ended one) is no longer listed
MAX_SESSIONS = 64             # the most tiles a listing carries
MAX_STATUS = 64 * 1024        # the largest status file read
MAX_FRAME = 16 * 1024 * 1024  # the largest picture read
RECENT = 12                   # the update lines a status keeps, each with its time
SHOWN_RECENT = 5              # the update lines a listing row carries
TEXT_MAX = {'macro': 200, 'run': 200, 'who': 120, 'title': 300, 'text': 400, 'version': 80, 'commit': 80, 'build': 200}
TOP_KEYS = ('format', 'schema', 'session', 'run', 'macro', 'who', 'title', 'state', 'step', 'result', 'where', 'why',
            'recent', 'version', 'commit', 'build', 'started', 'updated', 'ended', 'stall_after_s', 'seq', 'gallery',
            'video', 'start_id')
REQUIRED = ('format', 'schema', 'session', 'run', 'macro', 'state', 'started', 'updated', 'seq')
START_ID_RE = re.compile(r'^[0-9a-f]{16}$')   # a start's own id: 64 random bits, drawn by each start (secrets)
PNG_SIG, PNG_END = b'\x89PNG\r\n\x1a\n', b'IEND\xaeB`\x82'
JPEG_SOI, JPEG_EOI = b'\xff\xd8\xff', b'\xff\xd9'
REPLACE_TRIES = 20            # a rename refused because a reader holds the file (some systems) is tried again
REPLACE_WAIT_S = 0.05


class Refused(ValueError):
    pass


def one_line(text, limit):
    """TEXT on one line (control characters and runs of spaces become one space), cut to LIMIT characters."""
    return ' '.join(re.sub(r'[\x00-\x1f\x7f]', ' ', str(text)).split())[:limit]


def check_session(session):
    if not isinstance(session, str) or not SESSION_RE.match(session):
        raise Refused('a session id is letters, digits and . _ - (up to 81 characters, a letter or digit first): %r'
                      % (session,))
    return session


def whole_picture(data):
    """The content type of DATA when it is a whole PNG (its signature and its end chunk) or JPEG (its start and end
    markers), else None: a picture caught while it is written is never shown."""
    if data.startswith(PNG_SIG) and data.endswith(PNG_END):
        return 'image/png'
    if data.startswith(JPEG_SOI) and data.rstrip(b'\x00').endswith(JPEG_EOI):
        return 'image/jpeg'
    return None


def tiny_png(width=4, height=3, rgb=(40, 80, 160)):
    """A whole PNG of one colour (the self-test's and the tests' picture)."""
    def chunk(kind, body):
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body) & 0xffffffff)
    row = b'\x00' + bytes(rgb) * width
    return (PNG_SIG + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(row * height)) + chunk(b'IEND', b''))


def write_whole(path, data):
    """DATA into PATH whole: written into a temporary file beside it (its name starts with a dot, so no reader takes it)
    and renamed into place. A rename refused because a reader has the file open is tried again for about a second."""
    path = Path(path)
    fd, tmp = tempfile.mkstemp(prefix='.%s.' % path.name, suffix='.part', dir=str(path.parent))
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
        os.chmod(tmp, 0o644)    # readable by a Toolkit server running as another user (a temporary file starts private)
        for attempt in range(REPLACE_TRIES):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if attempt == REPLACE_TRIES - 1:
                    raise
                time.sleep(REPLACE_WAIT_S)
    except BaseException:
        try:
            os.unlink(tmp)      # the writer's own temporary file, never anything else
        except OSError:
            pass
        raise


# ---- reading a live folder (the Toolkit server) -----------------------------------------------------------------

def check_folder(folder, full=False):
    """The live folder FOLDER resolved, or Refused: an existing folder (FULL: given by its full path, as the settings
    file keeps it)."""
    text = str(folder or '').strip()
    if not text:
        raise Refused('no live folder given')
    p = Path(text).expanduser()
    if full and not p.is_absolute():
        raise Refused('the live folder is a full path: %s' % text)
    if not p.is_dir():
        raise Refused('the live folder is not an existing folder: %s' % text)
    return p.resolve()


def _number(v):
    """A JSON number with a real value that a float holds: never a bool, NaN, an infinity, or an integer too large for a
    float (JSON as Python reads it has all of these)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False
    try:
        return math.isfinite(float(v))
    except OverflowError:
        return False


def _count(v, what):
    """A step's number or count WHAT as it is written: a whole number the reader takes (_number), else Refused, so a
    count no float holds (10**350) is never written into a status that its own reader would then refuse."""
    try:
        v = int(v)
    except (TypeError, ValueError, OverflowError):
        raise Refused('%s is a whole number: %r' % (what, v))
    if not _number(v):
        raise Refused('%s is a whole number that a float holds' % what)
    return v


def status_problems(doc, session=None):
    """What is wrong with a status DOC (of the session folder SESSION), as a list; empty when it is a status of this
    format."""
    if not isinstance(doc, dict):
        return ['the status is not a JSON object']
    out = []
    if doc.get('format') != FORMAT or doc.get('schema') != SCHEMA:
        return ['the status is not format %s schema %d' % (FORMAT, SCHEMA)]
    missing = [k for k in REQUIRED if k not in doc]
    if missing:
        out.append('missing ' + ', '.join(missing))
    unknown = sorted(set(doc) - set(TOP_KEYS))
    if unknown:
        out.append('unknown fields ' + ', '.join(unknown))
    if session is not None and doc.get('session') != session:
        out.append('its session %r is not its folder %r' % (doc.get('session'), session))
    for k in ('run', 'macro'):
        if k in doc and not (isinstance(doc[k], str) and doc[k].strip()):
            out.append('%s is empty' % k)
    if 'state' in doc and doc['state'] not in STATES:
        out.append('state %r is none of %s' % (doc['state'], ', '.join(STATES)))
    if 'started' in doc and not _number(doc['started']):
        out.append('started is not a number')     # part of the run's identity: never null, NaN or an infinity
    if doc.get('start_id') is not None and not (isinstance(doc['start_id'], str) and START_ID_RE.match(doc['start_id'])):
        out.append('start_id is not 16 hexadecimal digits')
    for k in ('updated', 'seq', 'stall_after_s'):
        if k in doc and doc[k] is not None and not _number(doc[k]):
            out.append('%s is not a number' % k)
    if doc.get('ended') is not None and not _number(doc['ended']):
        out.append('ended is not a number')
    step = doc.get('step')
    if step is not None and not (isinstance(step, dict) and all(step.get(k) is None or _number(step[k]) for k in ('n', 'of'))):
        out.append('step is {"n", "of", "text"}')
    for k in ('where', 'why', 'gallery', 'video'):
        if doc.get(k) is not None and not isinstance(doc[k], dict):
            out.append('%s is an object' % k)
    if isinstance(doc.get('video'), dict):
        try:
            clean_video(doc['video'])
        except Refused as e:
            out.append(str(e))
    if doc.get('recent') is not None and not (isinstance(doc['recent'], list)
                                              and all(isinstance(x, dict) for x in doc['recent'])):
        out.append('recent is a list of {"at", "text"}')
    return out


def read_status(folder):
    """The status of the session folder FOLDER, checked; Refused saying why it cannot be shown."""
    f = Path(folder) / STATUS
    if f.is_symlink() or not f.is_file():
        raise Refused('no %s' % STATUS)
    if f.stat().st_size > MAX_STATUS:
        raise Refused('%s is larger than %d bytes' % (STATUS, MAX_STATUS))
    try:
        doc = json.loads(f.read_text(encoding='utf-8'))
    except ValueError:
        raise Refused('%s is not whole JSON (is it written in place instead of renamed into place?)' % STATUS)
    problems = status_problems(doc, Path(folder).name)
    if problems:
        raise Refused('; '.join(problems))
    return doc


def newest_frame(folder):
    """(file name, its stat) of the session's newest picture (a plain file, never a link), or None."""
    best = None
    for name in FRAMES:
        p = Path(folder) / name
        try:
            if p.is_symlink():
                continue
            st = p.stat()
        except OSError:
            continue
        if not os.path.isfile(p):
            continue
        if best is None or st.st_mtime_ns > best[1].st_mtime_ns:
            best = (name, st)
    return best


def session_row(folder, now):
    """One tile of the listing: the status as the page shows it, its age, whether it is shown as stalled, its picture."""
    doc = read_status(folder)
    state = doc['state']
    updated = float(doc['updated'])
    stall_after = float(doc.get('stall_after_s') or STALL_AFTER_S)
    age = max(0.0, now - updated)
    stale = state == 'running' and age > stall_after
    frame = newest_frame(folder)
    row = {k: doc.get(k) for k in ('run', 'macro', 'who', 'title', 'step', 'result', 'where', 'why', 'version', 'commit',
                                   'build', 'started', 'ended', 'gallery') if doc.get(k) not in (None, '', {}, [])}
    row.update({'id': doc['session'], 'state': state, 'shown': 'stalled' if stale else state, 'stale': stale,
                'updated': updated, 'age_s': round(age, 1), 'stall_after_s': stall_after, 'seq': doc['seq'],
                'recent': (doc.get('recent') or [])[-SHOWN_RECENT:]})
    if frame:
        name, st = frame
        row['frame'] = {'name': name, 'at': round(st.st_mtime, 3), 'bytes': st.st_size,
                        'v': '%x-%x' % (st.st_size, st.st_mtime_ns)}
    video = doc.get('video')
    if isinstance(video, dict):     # only whether it can be watched; where it runs is for the relay (/live/wanted.json)
        row['video'] = {'off': video['off']} if video.get('off') else {'on': True, 'audio': video.get('audio') != 'none'}
    return row


def list_sessions(root, now=None, keep_hours=KEEP_HOURS, limit=MAX_SESSIONS):
    """The listing the Toolkit's Live Feed page reads (format amiwind-live-list): the sessions still running or stalled,
    in the order they started (a stable grid), then the ended ones, newest end first. A session whose status has not
    moved for KEEP_HOURS is no longer listed (counted as hidden; nothing is removed). A session folder whose status
    cannot be shown is an error row; anything else in the folder is passed over."""
    root = Path(root)
    now = time.time() if now is None else float(now)
    rows, errors, hidden, ignored = [], [], 0, 0
    try:
        entries = sorted(os.scandir(root), key=lambda e: e.name)
    except OSError as e:
        return {'ok': False, 'error': 'the live folder cannot be read: %s' % (e.strerror or e)}
    for e in entries:
        try:
            if e.name.startswith('.') or not e.is_dir(follow_symlinks=False):
                continue
        except OSError:
            continue
        if not SESSION_RE.match(e.name):
            ignored += 1
            continue
        try:
            st = os.stat(os.path.join(e.path, STATUS))
            if keep_hours is not None and keep_hours >= 0 and now - st.st_mtime > keep_hours * 3600:
                hidden += 1
                continue
            rows.append(session_row(Path(e.path), now))
        except FileNotFoundError:
            errors.append({'id': e.name, 'error': 'no %s yet' % STATUS})
        except (Refused, OSError) as exc:
            errors.append({'id': e.name, 'error': str(exc) if isinstance(exc, Refused) else 'unreadable'})
    live = sorted((r for r in rows if r['state'] not in ENDED), key=lambda r: (float(r.get('started') or 0), r['id']))
    ended = sorted((r for r in rows if r['state'] in ENDED),
                   key=lambda r: (-float(r.get('ended') or r['updated']), r['id']))
    ordered = live + ended
    counts = {s: sum(1 for r in rows if r['shown'] == s) for s in STATES}
    return {'ok': True, 'format': LIST_FORMAT, 'schema': SCHEMA, 'now': round(now, 3), 'keep_hours': keep_hours,
            'counts': counts, 'sessions': ordered[:limit], 'more': max(0, len(ordered) - limit),
            'errors': errors[:limit], 'hidden': hidden, 'ignored': ignored}


def read_frame(root, session):
    """(bytes, content type) of the session's newest picture, only when it is a whole PNG or JPEG; Refused otherwise."""
    check_session(session)
    folder = Path(root) / session
    if folder.is_symlink() or not folder.is_dir():
        raise Refused('no such session')
    found = newest_frame(folder)
    if not found:
        raise Refused('no picture yet')
    name, st = found
    if st.st_size > MAX_FRAME:
        raise Refused('the picture is larger than %d bytes' % MAX_FRAME)
    data = (folder / name).read_bytes()
    ctype = whole_picture(data)
    if not ctype:
        raise Refused('the picture is being written')
    return data, ctype


def default_settings():
    import toolkit_serve
    return toolkit_serve.default_settings()


def write_settings(folder, settings=None):
    """The settings command: the live folder kept in the Toolkit's settings file (default ~/.amiwind-toolkit/settings.json,
    the file that also keeps the gallery's place) as "live": {"folder": FULL PATH}; the file's other keys stay as they
    were and it is written whole or not at all. A Toolkit server started without --live reads the file again when it
    changes; the server itself never writes it. Returns (the settings file, the folder)."""
    path = Path(settings).expanduser() if settings else default_settings()
    folder = check_folder(folder, full=True)
    data = {}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as e:
            raise Refused('the settings file cannot be read, so it is left as it is: %s (%s)' % (path, e))
        if not isinstance(data, dict):
            raise Refused('the settings file is not a JSON object, so it is left as it is: %s' % path)
    data['live'] = {'folder': str(folder)}
    path.parent.mkdir(parents=True, exist_ok=True)
    write_whole(path, (json.dumps(data, indent=1, sort_keys=True) + '\n').encode('utf-8'))
    return path, folder


# ---- writing a session (a test harness) ---------------------------------------------------------------------------

@contextlib.contextmanager
def session_lock(folder, make=False):
    """The lock every writer of the session folder FOLDER holds while it reads the latest status and writes the next
    one: an exclusive flock on the folder itself, so no file is added beside the status. A harness, a second process of
    it and a coordinator that ends the run never write over each other's change. A folder that is not there (MAKE: made
    first) or cannot be opened, a system without flock, or a flock the system refuses gives no lock between processes,
    and then no status is written (LiveSession._unlocked): a lock keeps apart only writers that all take it. Yields
    whether the lock is held."""
    fd = None
    if fcntl is not None:
        try:
            if make:
                Path(folder).mkdir(parents=True, exist_ok=True)
            fd = os.open(str(folder), os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
            fcntl.flock(fd, fcntl.LOCK_EX)
        except OSError:
            if fd is not None:
                os.close(fd)
            fd = None
    try:
        yield fd is not None
    finally:
        if fd is not None:
            os.close(fd)        # closing the folder releases its lock


def incarnation(doc):
    """Which run of a session a status belongs to: its run id, its start time and its start id (a new start of the same
    session is a new run, even under the same run id and in the same millisecond: each start draws its own start id)."""
    return (doc.get('run'), doc.get('started'), doc.get('start_id'))


class LiveSession:
    """One session's live status and picture. Every call writes the status whole (or the picture whole) and returns
    True; a write that fails is said once on stderr and returns False (STRICT: raises), so a full disk never stops the
    run itself. Each change of the status reads the latest status first, under session_lock(), and writes from it, so
    more than one writer (the harness, the coordinator that ends a stopped run) never undo each other. A writer is bound
    with EXPECT=(run id, start time, start id) to that run from its first call, else to the run its own start wrote (once it is
    written), else to the run it first read, and never to a run it reads later (ident): once the session holds another
    run, its late calls are refused (said like a failed write; STRICT: Refused),
    and so are its calls while the status cannot be read again. A stall report and an end come only from a writer that
    started its run or was told to EXPECT it: one that only read a run is refused, since by the session alone it cannot
    tell its run from one started in the slot since. An ended run takes only a second finish of the same run with the
    same end. No status is written without the session lock (_unlocked). The picture may come from another process and
    is not part of the status."""

    def __init__(self, live, session, strict=False, expect=None):
        self.root = Path(live)
        self.session = check_session(session)
        self.folder = self.root / session
        self.strict = strict
        self.doc = None
        self.expect = None
        if expect is not None:
            run, started, start_id = (expect if isinstance(expect, (tuple, list)) and len(expect) == 3
                                      else (None, None, None))
            if (not (isinstance(run, str) and run.strip()) or isinstance(started, bool) or started is None
                    or not (isinstance(start_id, str) and START_ID_RE.match(start_id))):
                raise Refused('an expected run is its run id, its start time and its start id (--expect-run RUN '
                              '--expect-started T --expect-start-id ID, as start --print-run printed them)')
            try:
                started = float(started)
            except (TypeError, ValueError, OverflowError):
                raise Refused('the expected start time is a number of seconds since 1970: %r' % (started,))
            if not math.isfinite(started):
                raise Refused('the expected start time is a number of seconds since 1970, not %r' % (started,))
            self.expect = (run, started, start_id)
        # THE RUN THIS WRITER WRITES TO, (run id, start time, start id): the one it was told to EXPECT, else the one its own start
        # wrote, else the one it first read. Set once and only from those (a start counts only once it is written), never
        # from a status read later: a status of another run is refused, never taken in its place.
        self.ident = self.expect
        self.own = self.expect is not None   # started its run itself (written), or told which run it is for
        self._unstarted = False              # its last start was not written: it writes no status until one is
        self.lock = threading.Lock()
        self.last_error = None
        self._said = False

    def bound(self):
        """The (run id, start time, start id) this writer writes to (see ident), or None while it is bound to no run."""
        return self.ident

    # -- the status
    def _load(self):
        """The status of the run this writer is bound to, read when it has none of that run yet (a writer bound to no
        run is bound to the run it reads). Refused when the session has not started, or holds another run than the
        one this writer is bound to: nothing of that run is kept, so it never becomes this writer's run. Refused too,
        reading nothing, when this writer's last start was not written: it is bound to no run, and never to the run the
        session holds (a video lookup, a grab, and the run it names for another writer, bound(), stay empty)."""
        if self._unstarted:
            raise Refused('the last start of this writer of the session %s was not written; it is bound to no run, so '
                          'the run the session holds is never taken for its own' % self.session)
        if self.doc is None or (self.ident is not None and incarnation(self.doc) != self.ident):
            try:
                doc = json.loads((self.folder / STATUS).read_text(encoding='utf-8'))
            except (OSError, ValueError):
                doc = None
            if doc is None or status_problems(doc, self.session):
                raise Refused('the session %s has not started (live_feed.py start)' % self.session)
            if self.ident is not None and incarnation(doc) != self.ident:
                raise Refused('the session %s holds another run now (%s, started %s), not the run %s (started %s) this '
                              'writer is for' % (self.session, doc.get('run'), doc.get('started'), self.ident[0],
                                                 self.ident[1]))
            self.doc = doc
            if self.ident is None:
                self.ident = incarnation(doc)
        return self.doc

    def _read_status(self):
        """The session's status file as a start finds it: ('absent', None) when there is none; ('there', doc) when it
        is a status of this session; ('unreadable', why) when a file is there and cannot be read as one (a read that
        fails is never taken for no status)."""
        try:
            text = (self.folder / STATUS).read_text(encoding='utf-8')
        except FileNotFoundError:
            return 'absent', None
        except (OSError, ValueError) as exc:
            return 'unreadable', '%s: %s' % (type(exc).__name__, exc)
        try:
            doc = json.loads(text)
        except ValueError as exc:
            return 'unreadable', 'it is not JSON (%s)' % exc
        problems = status_problems(doc, self.session)
        if problems:
            return 'unreadable', 'it is no status of this session (%s)' % one_line('; '.join(problems), 200)
        return 'there', doc

    def _read_latest(self):
        """The status as it is on disk now, or None when it is not there or cannot be read as a status."""
        try:
            doc = json.loads((self.folder / STATUS).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return None
        return None if status_problems(doc, self.session) else doc

    def _latest(self, what, ending=False):
        """The status a change WHAT is made on, read again under the lock: the latest one on disk when it is the run this
        writer is bound to (a writer that has not yet read one is bound to it now). None when the change is refused: the
        session holds another run now, the run has ended and the change is no finish (ENDING), or this writer is bound
        to a run and the status cannot be read again (what it read before may be stale: it is never written back). A
        writer told to EXPECT a run is bound to it before it reads anything. A writer whose last start was not written
        writes nothing until a start of it is (it never writes to the run the session holds)."""
        if self._unstarted:
            self._fail(Refused('the last start of this writer of the session %s was not written; its %s is refused, so '
                               'it never goes to the run the session holds' % (self.session, what)))
            return None
        disk = self._read_latest()
        bound = self.bound()
        if disk is None:
            if bound is not None:
                self._fail(Refused('the status of the session %s cannot be read%s; the %s of the run %s (started %s) is '
                                   'refused and the status is left as it is'
                                   % (self.session, ' again' if self.doc is not None else '', what, bound[0], bound[1])))
                return None
            doc = self._load()
        else:
            if bound is not None and incarnation(disk) != bound:
                self._fail(Refused('the session %s holds another run now (%s, started %s); the late %s of the run %s '
                                   '(started %s) is refused' % (self.session, disk.get('run'), disk.get('started'), what,
                                                                bound[0], bound[1])))
                return None
            doc = self.doc = disk
            if self.ident is None:
                self.ident = incarnation(disk)
        if not ending and doc.get('state') in ENDED:
            self._fail(Refused('the run %s of the session %s has ended (%s); its late %s is refused'
                               % (doc.get('run'), self.session, doc['state'], what)))
            return None
        return doc

    def _unlocked(self, held, what):
        """True when the session lock is not held (HELD, session_lock()): then this writer writes no status, whichever
        it is. A change written without the lock could be written over by a writer that holds it, or write over one (a
        start that came in while a stop held the lock, then that stop's end). Said like a failed write (STRICT:
        OSError). The run itself goes on."""
        if held:
            return False
        bound = self.bound()
        self._fail(OSError('the session folder %s cannot be locked; the %s%s is not written: a change made without the '
                           'lock could write over, or be written over by, another writer of the session'
                           % (self.folder, what, '' if bound is None else ' of the run %s (started %s)' % bound[:2])))
        return True

    def _unnamed(self, what):
        """True when this writer neither started its run nor was told which run it is for (EXPECT): its stall report or
        end is refused (said like a failed write; STRICT: Refused) and nothing is written."""
        if self.own:
            return False
        if self._unstarted:
            self._fail(Refused('the start of this writer of the session %s was not written; its %s is refused and '
                               'nothing is written' % (self.session, what)))
            return True
        self._fail(Refused('a %s names the run it is for (its run id, start time and start id: --expect-run RUN '
                           '--expect-started T --expect-start-id ID; LiveSession expect=); by the session %s alone it is '
                           'refused and nothing is written'
                           % (what, self.session)))
        return True

    def _fail(self, exc, what=STATUS):
        self.last_error = '%s: %s' % (type(exc).__name__, exc)
        if self.strict:
            raise exc
        if not self._said:
            print('live_feed: %s: %s not written: %s' % (self.session, what, self.last_error), file=sys.stderr, flush=True)
            self._said = True
        return False

    def _note(self, at, text, doc=None):
        recent = (self.doc if doc is None else doc).setdefault('recent', [])
        recent.append({'at': round(at, 3), 'text': one_line(text, TEXT_MAX['text'])})
        del recent[:-RECENT]

    def _write(self, at=None, doc=None):
        doc = self.doc if doc is None else doc
        doc['updated'] = round(time.time() if at is None else at, 3)
        doc['seq'] = int(doc.get('seq') or 0) + 1
        body = (json.dumps(doc, indent=1, ensure_ascii=False) + '\n').encode('utf-8')
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            write_whole(self.folder / STATUS, body)
            return True
        except OSError as exc:
            return self._fail(exc)

    def start(self, macro, run=None, who=None, title=None, steps=None, stall_after=STALL_AFTER_S, version=None,
              commit=None, build=None, why=None, video=None):
        """The session starts (running): its macro or script, the run id the gallery files it under (default: the
        session id), who runs it, how many steps it has, and with VIDEO (video_capture()) how its screen and sound can be
        watched live. An earlier status of the same session is written over. The writer is bound to the new run only once
        its status is written. A start that is not written (no session lock, a status there that cannot be read: the run
        it holds could not be told apart from the new one, a start time that cannot be written after the last run's, or
        the write fails) writes nothing (False; STRICT: OSError or Refused), and this writer is then bound to no run
        (bound() is None, also when an earlier start of it was written) and reads and writes no status until a start of
        it is written: it never writes to the run the session holds, whose identity its own unwritten run could share.
        A start refused for its arguments (no macro, a stall time that is no finite number above 0) leaves the writer
        bound to no run the same way. Each written start draws a start id of its own (random), part of the run's
        identity, so a new run never takes an earlier run's identity, even where the earlier status went away."""
        with self.lock:
            # until a start is written the writer is bound to no run: not to the run of an earlier start of it (a retry,
            # also one refused for its arguments), and never to the run the session holds
            self.doc, self.ident, self.own, self._unstarted = None, None, False, True
            video = clean_video(video) if video else None
            macro = one_line(macro or '', TEXT_MAX['macro'])
            if not macro:
                raise Refused('a session names its macro or script')
            try:
                stall_after = float(stall_after if stall_after is not None else STALL_AFTER_S)
            except (TypeError, ValueError, OverflowError):
                raise Refused('--stall-after is a number of seconds')
            if not (math.isfinite(stall_after) and stall_after > 0):
                raise Refused('--stall-after is a number of seconds above 0, not %r' % (stall_after,))
            if steps:
                steps = _count(steps, 'the number of steps (--steps)')
            extra = {k: one_line(v, TEXT_MAX[k]) for k, v in (('who', who), ('title', title), ('version', version),
                                                              ('commit', commit), ('build', build)) if v}
            if why:
                extra['why'] = _clean_why(why)
            if video:
                extra['video'] = video
            return self._start(macro, run, steps, stall_after, extra)

    def _start(self, macro, run, steps, stall_after, extra):
        """start() under the writer's lock, the writer already bound to no run: the start written under the session
        lock, or nothing."""
        with session_lock(self.folder, make=True) as held:
            if self._unlocked(held, 'start'):
                return False
            now = round(time.time(), 3)
            kind, earlier = self._read_status()
            if kind == 'unreadable':
                # the run it holds cannot be told apart from the new one, which could get its very identity
                self._fail(Refused('the status of the session %s is there and cannot be read (%s): a start is refused, '
                                   'since the run it holds could not be told apart from the new one' % (self.session,
                                                                                                        earlier)))
                return False
            if kind == 'there':
                last = earlier['started']           # a real number: status_problems refuses null, NaN and infinities
                if last >= now:
                    now = round(last + 0.001, 3)    # a new run never shares its start time with the last one
                # the start time as it is written (JSON keeps a float exactly) must come after the last run's: where it
                # cannot (a start time so large that a millisecond no longer changes it), the start is refused
                if not json.loads(json.dumps(now)) > last:
                    self._fail(Refused('the run the session %s holds started at %r, and no later start time can be '
                                       'written after it: a start is refused, since the new run would share its '
                                       'identity' % (self.session, last)))
                    return False
            doc = {'format': FORMAT, 'schema': SCHEMA, 'session': self.session,
                   'run': one_line(run or self.session, TEXT_MAX['run']) or self.session, 'macro': macro,
                   'state': 'running', 'step': {'n': 0, 'of': int(steps), 'text': ''} if steps else None, 'result': None,
                   'where': {}, 'recent': [], 'started': now, 'updated': now, 'ended': None,
                   'stall_after_s': stall_after, 'seq': 0, 'start_id': secrets.token_hex(8)}
            doc.update(extra)
            self._note(now, 'started: %s' % macro, doc)
            if not self._write(now, doc):
                return False
            # written: only now is this writer the new run's own
            self.doc, self.ident, self.own, self._unstarted = doc, incarnation(doc), True, False
            return True

    def update(self, n=None, text=None, of=None, result=None, place=None):
        """Any of the step (its number N, of how many, its TEXT), the last RESULT line and the PLACE, in one write (a
        shell harness's one call per step). A stalled session that moves to a step runs again."""
        cleaned = _clean_where(place) if place else {}
        if n is None and text is not None:
            raise Refused('a step has its number (--n)')
        # the counts as they are written, checked before anything is read or written
        n = None if n is None else _count(n, 'the step\'s number (--n)')
        of = None if of is None else _count(of, 'the number of steps (--of)')
        what = 'step' if n is not None else 'result' if result is not None else 'place'
        with self.lock, session_lock(self.folder) as held:
            doc = self._latest(what)
            if doc is None or self._unlocked(held, what):
                return False
            now = time.time()
            if n is not None:
                of = of if of is not None else (doc.get('step') or {}).get('of')
                doc['step'] = {'n': int(n), 'of': int(of) if of is not None else None,
                               'text': one_line(text or '', TEXT_MAX['text'])}
                if doc['state'] == 'stalled':
                    doc['state'] = 'running'
                self._note(now, 'step %d%s: %s' % (int(n), ' of %d' % int(of) if of is not None else '', doc['step']['text']))
            if result is not None:
                doc['result'] = one_line(result, TEXT_MAX['text'])
                self._note(now, 'result: %s' % doc['result'])
            if cleaned:
                merged = dict(doc.get('where') or {})
                merged.update(cleaned)
                doc['where'] = merged
            return self._write(now)

    def step(self, n, text, of=None):
        """The step the run is at: its number (of how many) and its text. A stalled session that moves on runs again."""
        return self.update(n=n, text=text, of=of)

    def result(self, line):
        """The last result line (an assertion, a check, what the step found)."""
        return self.update(result=line or '')

    def where(self, **place):
        """Where the session is: the gallery's place fields (map, space, cell, region, clicked, local and global as
        "x y z" or three numbers, facing and tilt in degrees); merged over the place known so far."""
        _clean_where(place)                       # a wrong field is refused even when nothing else is given
        return self.update(place=place)

    def stalled(self, why=None):
        """The harness says the session stalled (it waits on something that does not come). Only from a writer that
        started the run or names it (EXPECT); refused otherwise (_unnamed)."""
        if self._unnamed('stall report'):
            return False
        with self.lock, session_lock(self.folder) as held:
            doc = self._latest('stall report')
            if doc is None or self._unlocked(held, 'stall report'):
                return False
            doc['state'] = 'stalled'
            if why:
                doc['result'] = one_line(why, TEXT_MAX['text'])
            self._note(time.time(), 'stalled' + (': %s' % one_line(why, TEXT_MAX['text']) if why else ''))
            return self._write()

    # -- the picture
    def frame(self, data=None, path=None):
        """The newest picture of the session's screen, from bytes DATA or the file PATH (left as it is): written whole
        as frame.png or frame.jpg. A picture that is not a whole PNG or JPEG is not written (False)."""
        try:
            if data is None:
                p = Path(path)
                if p.stat().st_size > MAX_FRAME:
                    return self._fail(Refused('the picture is larger than %d bytes' % MAX_FRAME), 'the picture')
                data = p.read_bytes()
        except OSError as exc:
            return self._fail(exc, 'the picture')
        ctype = whole_picture(data)
        if not ctype:
            return self._fail(Refused('not a whole PNG or JPEG picture'), 'the picture')
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            write_whole(self.folder / ('frame.png' if ctype == 'image/png' else 'frame.jpg'), data)
            return True
        except OSError as exc:
            return self._fail(exc, 'the picture')

    # -- the end
    def finish(self, state, text=None, clip=None, stills=(), gallery=None, media_root=None, what=None, going_on=None,
               repo=None):
        """The run ended (passed or failed), with its last line. With GALLERY (an index) and MEDIA_ROOT (its media
        folder), its recording CLIP and its STILLS (files inside the media folder) go into the gallery as entries of
        this run (tools/gallery_index.py: run, macro, result, session, place, why; each file with its own time), and the
        status names their ids, so the tile links to them. Returns {'written': bool, 'gallery': {...} or None}.
        A run may be finished twice: where it ran (at once, no gallery there) and then where its gallery is (the final
        verdict and the files); the first end time is kept. A finish comes only from a writer that started the run or
        names it (EXPECT=(run id, start time)), the gallery's second finish included; by the session alone it is refused
        (_unnamed). A finish for a run the session no longer holds (it was started again), an end other than the one the
        run recorded already, and a finish without the session lock are refused too: {'written': False, 'gallery':
        None} (STRICT: Refused, or OSError for the lock), and the status stays as it is."""
        if state not in ENDED:
            raise Refused('a run ends passed or failed, not %r' % (state,))
        if self._unnamed('finish'):
            return {'written': False, 'gallery': None}
        with self.lock, session_lock(self.folder) as held:
            doc = self._latest('finish', ending=True)
            if doc is None or self._unlocked(held, 'end (%s)' % state):
                return {'written': False, 'gallery': None}
            now = time.time()
            again = doc.get('state') in ENDED and doc.get('ended') is not None
            if again and doc['state'] != state:
                self._fail(Refused('the run %s (started %s) of the session %s has ended already (%s); an end as %s is not '
                                   'written over it' % (doc.get('run'), doc.get('started'), self.session, doc['state'],
                                                        state)))
                return {'written': False, 'gallery': None}
            line = '%s%s' % (state, ': %s' % one_line(text, TEXT_MAX['text']) if text else '')
            if not again or doc['state'] != state or (text and one_line(text, TEXT_MAX['text']) != doc.get('result')):
                self._note(now, line)
            doc['state'] = state
            if not again:
                doc['ended'] = round(now, 3)
            if text:
                doc['result'] = one_line(text, TEXT_MAX['text'])
            if not text and again:
                text = doc.get('result')          # the end line the first finish wrote
            written = self._write(now)            # the page shows the end at once, before the gallery is written
            files = [str(f) for f in ([clip] if clip else []) + list(stills or []) if f]
            if gallery is None or not files:
                return {'written': written, 'gallery': None}
            doc['gallery'] = self._to_gallery(doc, state, text, files, gallery, media_root, what, going_on, repo)
            written = self._write() and written
            return {'written': written, 'gallery': doc['gallery']}

    def _to_gallery(self, doc, state, text, files, gallery, media_root, what, going_on, repo):
        import gallery_index
        if media_root is None:
            return {'run': doc['run'], 'error': 'no media folder given (--media-root)'}
        result = state + (': ' + one_line(text, 180) if text else '')
        form = {'who': doc.get('who') or doc['run'], 'what': what or doc.get('title') or 'Scripted run of %s' % doc['macro'],
                'run': doc['run'], 'macro': doc['macro'], 'result': result[:200], 'session': {'id': self.session},
                'where': dict(doc.get('where') or {}), 'why': dict(doc.get('why') or {})}
        if going_on:
            form['going_on'] = going_on
        forms = [dict(form, media=f) for f in files]
        common = {'version': doc.get('version') or (gallery_index.repo_version(repo) if repo else None),
                  'build': doc.get('build'), 'commit': doc.get('commit') or (gallery_index.repo_head(repo) if repo else None)}
        common = {k: v for k, v in common.items() if v}
        try:
            autos = [dict(a, added_by='live_feed.py finish') for a in gallery_index.file_autos(forms, common, media_root)]
            done = gallery_index.add(gallery, media_root, forms, autos, allow_incomplete=True, update=True, thumbs=False)
        except (gallery_index.Refused, OSError, ValueError) as exc:
            return {'run': doc['run'], 'error': one_line(exc, 400)}
        return {'run': doc['run'], 'ids': [e['id'] for e, how in done if how in ('added', 'updated')]}


# The place and the reason, by the gallery's own rules (tools/gallery_index.py clean_where and clean_why; the tests
# hold the two the same). Written out here so the writer runs alone, as one file copied beside a session (an emulator
# container has no checkout): everything but the gallery hand-off of finish needs no other file.
WHERE_TEXT = ('map', 'map_file', 'scene', 'space', 'master', 'cell', 'region', 'clicked', 'screen', 'none', 'from')
WHERE_NUM = ('facing', 'tilt')
WHERE_XYZ = ('global', 'local')
SPACES = ('interior', 'exterior')
ITEM_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._:-]{0,79}$')
PLACE_TEXT = ('map', 'space', 'cell', 'region', 'clicked', 'scene', 'master')   # the text fields the command line takes


def _xyz(value):
    if isinstance(value, str):
        value = [v for v in re.split(r'[\s,]+', value.strip()) if v]
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise Refused('a position is three numbers x y z')
    try:
        return [round(float(v), 2) for v in value]
    except (TypeError, ValueError):
        raise Refused('a position is three numbers x y z')


def _clean_where(place):
    if not isinstance(place, dict):
        raise Refused('where is an object')
    out = {}
    for k, v in place.items():
        if v in (None, '', []):
            continue
        if k in WHERE_XYZ:
            out[k] = _xyz(v)
        elif k in WHERE_NUM:
            try:
                out[k] = round(float(v), 1)
            except (TypeError, ValueError):
                raise Refused('where.%s is a number of degrees' % k)
        elif k in WHERE_TEXT:
            out[k] = str(v)[:400]
        else:
            raise Refused('where has no field %r (fields: %s)' % (k, ', '.join(WHERE_TEXT + WHERE_NUM + WHERE_XYZ)))
    if out.get('space') and out['space'] not in SPACES:
        raise Refused('where.space is interior or exterior')
    return out


def _clean_why(why):
    if not isinstance(why, dict):
        raise Refused('why is an object')
    out = {}
    for k in ('todo', 'register'):
        ids = why.get(k) or []
        ids = [x.strip() for x in (ids.split(',') if isinstance(ids, str) else ids) if isinstance(x, str) and x.strip()]
        bad = [x for x in ids if not ITEM_RE.match(x)]
        if bad:
            raise Refused('why.%s: not an ID: %s' % (k, ', '.join(bad)))
        if ids:
            out[k] = ids
    if why.get('note'):
        out['note'] = str(why['note'])[:400]
    unknown = set(why) - {'todo', 'register', 'note'}
    if unknown:
        raise Refused('why has no field %s (fields: todo, register, note)' % ', '.join(sorted(unknown)))
    return out


def grab_command(ffmpeg, source, input_format='x11grab', width=None, size=None):
    """The ffmpeg command that takes one still of SOURCE (an X display such as :99 for x11grab, or any input ffmpeg
    reads) and writes it as a JPEG to its standard output."""
    cmd = [ffmpeg, '-hide_banner', '-loglevel', 'error', '-nostdin', '-f', input_format]
    if size:
        cmd += ['-video_size', size]
    cmd += ['-i', source, '-frames:v', '1']
    if width:
        cmd += ['-vf', 'scale=%d:-2' % int(width)]
    return cmd + ['-q:v', '5', '-f', 'image2pipe', '-c:v', 'mjpeg', '-']


def grab(session, ffmpeg, source, input_format='x11grab', width=None, size=None, every=None, until=None, timeout=20.0):
    """One still of the screen into the SESSION (a LiveSession) through ffmpeg; with EVERY, one every EVERY seconds
    until the session has ended (or UNTIL, an epoch). Returns how many stills were written."""
    cmd = grab_command(ffmpeg, source, input_format, width, size)
    made = 0
    while True:
        started = time.monotonic()
        try:
            done = subprocess.run(cmd, capture_output=True, timeout=timeout)
            if done.returncode == 0 and session.frame(data=done.stdout):
                made += 1
            elif done.returncode != 0:
                session._fail(OSError('ffmpeg: %s' % one_line(done.stderr.decode('utf-8', 'replace'), 300)), 'the picture')
        except (OSError, subprocess.SubprocessError) as exc:
            session._fail(exc if isinstance(exc, OSError) else OSError(str(exc)), 'the picture')
        if not every:
            return made
        try:
            state = json.loads((session.folder / STATUS).read_text(encoding='utf-8')).get('state')
        except (OSError, ValueError):
            state = None
        if state in ENDED or (until is not None and time.time() >= until):
            return made
        time.sleep(max(0.0, float(every) - (time.monotonic() - started)))


# ---- live video: a session's screen and sound while someone watches -------------------------------------------------
# Measured in a trial (docs/LIVE_FEED.md "What it costs"): VP8 at 1024x768, 25 frames a second and 1 Mbit/s with sound
# at 64 kbit/s takes about 0.2 of one core and 8.5 MB a minute; a cluster is complete on the pipe about 0.3 s after its
# first frame was captured. Fragmented MP4 (H.264 and AAC) cost about the same but arrived a second later, and needs
# Media Source code in the page; a WebM stream plays in a plain video element.

VIDEO_FPS = 25                # frames a second (half the PAL display's 50)
VIDEO_KBPS = 1000             # VP8 video, kbit/s
AUDIO_KBPS = 64               # libopus sound, kbit/s
VIDEO_THREADS = 2             # the encoder's threads: it never takes more than about two cores
VIDEO_NICE = 19               # the encoder runs at the lowest priority: where it shares processors with the emulator (a
                              # container's CPU limit counts both), the emulator comes first and the stream drops frames
CLUSTER_MS = 250              # a WebM cluster every quarter second: past the encoder, what a viewer waits for at most
VIDEO_STOP_S = 3.0            # the encoder's time to end by itself before it is ended hard
VIDEO_KEYS = ('display', 'size', 'audio', 'home', 'runtime', 'container', 'tool', 'live', 'off')
DISPLAY_RE = re.compile(r'^:[0-9]{1,4}(\.[0-9]{1,3})?$')
SIZE_RE = re.compile(r'^[1-9][0-9]{1,4}x[1-9][0-9]{1,4}$')
AUDIO_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.:@-]{0,127}$')
CONTAINER_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$')
ABS_PATH_RE = re.compile(r'^/[A-Za-z0-9._+/-]{0,400}$')


def clean_video(video):
    """A status's "video" (how the session can be watched live), checked: {"off": why}, or the capture: display (an X
    display such as :61, required), size (WIDTHxHEIGHT), audio (a PulseAudio source, or "none"), home and runtime (the
    session's HOME and XDG_RUNTIME_DIR, where its sound server's socket and cookie are), container (the container or
    machine the session runs in, as a relay names it), tool (this file's path there) and live (the live folder's path
    there). Refused naming the field."""
    if not isinstance(video, dict):
        raise Refused('video is an object')
    unknown = sorted(set(video) - set(VIDEO_KEYS))
    if unknown:
        raise Refused('video has no field %s (fields: %s)' % (', '.join(unknown), ', '.join(VIDEO_KEYS)))
    if video.get('off'):
        if len(video) != 1:
            raise Refused('video is {"off": why} alone, or the capture without "off"')
        return {'off': one_line(video['off'], TEXT_MAX['text'])}
    rules = (('display', DISPLAY_RE, True), ('size', SIZE_RE, False), ('audio', AUDIO_RE, False),
             ('home', ABS_PATH_RE, False), ('runtime', ABS_PATH_RE, False), ('container', CONTAINER_RE, False),
             ('tool', ABS_PATH_RE, False), ('live', ABS_PATH_RE, False))
    out = {}
    for k, rule, needed in rules:
        v = video.get(k)
        if v in (None, ''):
            if needed:
                raise Refused('video.%s is missing' % k)
            continue
        if not isinstance(v, str) or not rule.match(v) or '..' in v.split('/'):
            raise Refused('video.%s is not a valid value: %r' % (k, v))
        out[k] = v
    return out


def video_capture(live, env=None, size=None, audio=None, container=None, tool=None):
    """The "video" that start --video records: the session's X display and sound server from this process's environment
    (DISPLAY, HOME, XDG_RUNTIME_DIR), the container it runs in (the CONTAINER argument, else LIVE_CONTAINER from the
    environment, else this machine's host name, which in a container is its id), this file's own path and the live
    folder's. {"off": why} for a warp run
    (WARP=1: the emulator runs as fast as it can, so its picture and sound are not the game's pace, and every processor
    second goes to it), when there is no display, or when a value cannot be recorded, so a session never fails over it."""
    env = os.environ if env is None else env
    if env.get('WARP') == '1':
        return {'off': 'a warp run (the emulator runs as fast as it can): no live video'}
    display = env.get('DISPLAY') or ''
    if not DISPLAY_RE.match(display):
        return {'off': 'no X display to capture (DISPLAY is %s)' % (repr(display) if display else 'not set')}
    rec = {'display': display, 'size': size, 'audio': audio or 'default', 'home': env.get('HOME'),
           'runtime': env.get('XDG_RUNTIME_DIR'),
           'container': container or env.get('LIVE_CONTAINER') or socket.gethostname(),
           'tool': tool or str(Path(__file__).resolve()), 'live': str(Path(live).resolve())}
    try:
        return clean_video({k: v for k, v in rec.items() if v})
    except Refused as e:
        return {'off': 'the capture cannot be recorded: %s' % e}


def video_command(video, ffmpeg='ffmpeg', test_pattern=False, fps=VIDEO_FPS, kbps=VIDEO_KBPS, audio_kbps=AUDIO_KBPS,
                  threads=VIDEO_THREADS, seconds=None, out='pipe:1'):
    """The ffmpeg command that captures a session's screen (x11grab of its display, the whole screen unless the capture
    names a size) and sound (its PulseAudio source; "none": no sound) and writes them as a live WebM to OUT (standard
    output by default): VP8 and libopus, a keyframe every second, a cluster every CLUSTER_MS. TEST_PATTERN: ffmpeg's test
    picture and a tone instead, at the capture's size (1024x768 when it names none) and at real time."""
    video = clean_video(video)
    if video.get('off'):
        raise Refused('the session has no video: %s' % video['off'])
    audio = video.get('audio') or 'default'
    fps, kbps, audio_kbps, threads = int(fps), int(kbps), int(audio_kbps), int(threads)
    if not (1 <= fps <= 60 and 50 <= kbps <= 20000 and 8 <= audio_kbps <= 512 and 1 <= threads <= 16):
        raise Refused('the rate is 1-60 frames a second, 50-20000 kbit/s of video, 8-512 of sound, 1-16 threads')
    cmd = [ffmpeg, '-hide_banner', '-loglevel', 'error', '-nostdin']
    if test_pattern:
        cmd += ['-re', '-f', 'lavfi', '-i', 'testsrc2=size=%s:rate=%d' % (video.get('size') or '1024x768', fps)]
        if audio != 'none':
            cmd += ['-re', '-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=48000']
    else:
        cmd += ['-f', 'x11grab', '-draw_mouse', '0', '-framerate', str(fps)]
        if video.get('size'):
            cmd += ['-video_size', video['size']]
        cmd += ['-i', video['display']]
        if audio != 'none':
            cmd += ['-f', 'pulse', '-thread_queue_size', '1024', '-i', audio]
    if seconds:
        cmd += ['-t', '%g' % float(seconds)]
    cmd += ['-map', '0:v'] + (['-map', '1:a'] if audio != 'none' else [])
    cmd += ['-c:v', 'libvpx', '-deadline', 'realtime', '-cpu-used', '8', '-b:v', '%dk' % kbps,
            '-minrate', '%dk' % (kbps // 4), '-maxrate', '%dk' % kbps, '-bufsize', '%dk' % kbps, '-g', str(fps),
            '-keyint_min', str(fps), '-lag-in-frames', '0', '-error-resilient', '1', '-auto-alt-ref', '0',
            '-threads', str(threads), '-pix_fmt', 'yuv420p']
    if audio != 'none':
        cmd += ['-c:a', 'libopus', '-b:a', '%dk' % audio_kbps, '-ar', '48000']
    return cmd + ['-f', 'webm', '-live', '1', '-write_crc32', '0', '-cluster_time_limit', str(CLUSTER_MS),
                  '-cluster_size_limit', '1000000', '-flush_packets', '1', out]


def _stop(proc, wait_s=VIDEO_STOP_S):
    """End ffmpeg: asked first (SIGINT: it writes what it holds and ends), ended hard after WAIT_S."""
    if proc.poll() is not None:
        return
    try:
        proc.send_signal(signal.SIGINT)
        proc.wait(timeout=wait_s)
    except (OSError, subprocess.TimeoutExpired):
        proc.kill()
        proc.wait()


def run_video(session, ffmpeg='ffmpeg', lease=None, test_pattern=False, seconds=None, nice=VIDEO_NICE, poll_s=1.0,
              **opts):
    """The encoder for SESSION (a LiveSession of a running session started with --video), until the first of: the
    session ends (its status says passed or failed), LEASE (a binary stream: the relay's end of the pipe) reaches its
    end, SECONDS pass, this process is told to stop (SIGTERM, SIGINT, SIGHUP), or ffmpeg itself ends. ffmpeg writes to
    this process's standard output, runs NICE below this process's priority (the lowest, 19, by default) and gets
    VIDEO_STOP_S to end by itself. Nothing is written to disk. Returns (exit status, why it ended): 0 when it was stopped
    here, ffmpeg's own status when it ended by itself. Refused when the session has ended or has no video."""
    doc = session._load()
    if doc['state'] in ENDED:
        raise Refused('the session %s has ended (%s): there is nothing to watch live' % (session.session, doc['state']))
    if not isinstance(doc.get('video'), dict):
        raise Refused('the session %s was started without video (live_feed.py start --video)' % session.session)
    video = clean_video(doc['video'])
    if video.get('off'):
        raise Refused('the session %s has no video: %s' % (session.session, video['off']))
    cmd = video_command(video, ffmpeg, test_pattern, **opts)
    env = dict(os.environ)
    if not test_pattern:
        env['DISPLAY'] = video['display']
        env.update({name: video[k] for k, name in (('home', 'HOME'), ('runtime', 'XDG_RUNTIME_DIR')) if video.get(k)})
    stop, why = threading.Event(), ['']

    def end(reason):
        if not stop.is_set():
            why[0] = reason
            stop.set()

    def lower():
        if nice and hasattr(os, 'nice'):
            os.nice(int(nice))

    saved = {}
    if threading.current_thread() is threading.main_thread():
        for sig in (signal.SIGTERM, signal.SIGINT, getattr(signal, 'SIGHUP', None)):
            if sig is not None:
                saved[sig] = signal.signal(sig, lambda s, f: end('told to stop (signal %d)' % s))

    def watch_lease():
        try:
            while lease.read(4096):
                pass
        except (OSError, ValueError):
            pass
        end('the relay closed its end: nobody watches')

    began = time.monotonic()
    proc = None
    try:
        try:                    # started before any thread of ours, so nothing is held while it forks
            proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, env=env,
                                    preexec_fn=lower if os.name == 'posix' else None)
        except OSError as e:
            return 127, 'ffmpeg cannot start: %s' % e
        if lease is not None:
            threading.Thread(target=watch_lease, name='live-video-lease', daemon=True).start()
        while proc.poll() is None:
            if stop.wait(poll_s):
                break
            if seconds and time.monotonic() - began >= float(seconds):
                end('the time given is over (%gs)' % float(seconds))
                break
            try:
                state = json.loads((session.folder / STATUS).read_text(encoding='utf-8')).get('state')
            except (OSError, ValueError):
                state = None
            if state in ENDED:
                end('the session ended (%s)' % state)
                break
        if not stop.is_set() and not stop.wait(0.3):    # the relay closing both ends: its lease is the reason
            return proc.returncode, 'ffmpeg ended by itself (exit %s)' % proc.returncode
        _stop(proc)
        return 0, why[0]
    finally:
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait()
        for sig, old in saved.items():
            signal.signal(sig, old)


# The WebM stream as viewers get it. ffmpeg's webm muxer with -live 1 writes the EBML header, the Segment (its size
# unknown), Info and Tracks, then the clusters, each one whole. A viewer who joins late gets that header and then the
# stream from the newest video keyframe on: the cluster that holds it, cut to start at that block (its Timecode kept, so
# every block keeps its time), then every later cluster as it comes.
EBML_ID, SEGMENT_ID, CLUSTER_ID, TRACKS_ID, TRACK_ENTRY_ID = 0x1A45DFA3, 0x18538067, 0x1F43B675, 0x1654AE6B, 0xAE
TRACK_NUMBER_ID, TRACK_TYPE_ID, TIMECODE_ID = 0xD7, 0x83, 0xE7
SIMPLE_BLOCK_ID, BLOCK_GROUP_ID, BLOCK_ID, REFERENCE_BLOCK_ID = 0xA3, 0xA0, 0xA1, 0xFB
MAX_HEADER = 256 * 1024             # the most a stream's header may take before its first cluster
MAX_CLUSTER = 8 * 1024 * 1024       # the largest cluster taken


def read_vint(buf, i, keep_marker=False):
    """The EBML number at BUF[I]: (value, its length), or (None, 0) when BUF ends first. KEEP_MARKER (an element id)
    keeps the length marker in the value; a size of all ones (unknown) is -1."""
    if i >= len(buf):
        return None, 0
    first, n, mask = buf[i], 1, 0x80
    while n <= 8 and not first & mask:
        n, mask = n + 1, mask >> 1
    if n > 8:
        raise ValueError('not an EBML number at byte %d' % i)
    if i + n > len(buf):
        return None, 0
    v = first if keep_marker else first & (mask - 1)
    for k in range(1, n):
        v = (v << 8) | buf[i + k]
    if not keep_marker and v == (1 << (7 * n)) - 1:
        v = -1
    return v, n


def ebml_element(eid, body):
    """An element: its id, its size as an eight-byte EBML number, its body."""
    return eid.to_bytes((eid.bit_length() + 7) // 8, 'big') + b'\x01' + len(body).to_bytes(7, 'big') + bytes(body)


def ebml_children(buf, start, end):
    """(id, start, body start, end) of each element in BUF[START:END]; ValueError on a broken one."""
    i = start
    while i < end:
        eid, n1 = read_vint(buf, i, True)
        size, n2 = read_vint(buf, i + n1, False) if eid is not None else (None, 0)
        if eid is None or size is None or size < 0 or i + n1 + n2 + size > end:
            raise ValueError('a broken element at byte %d' % i)
        yield eid, i, i + n1 + n2, i + n1 + n2 + size
        i += n1 + n2 + size


class WebmFollower:
    """Reads a live WebM stream piece by piece: feed(DATA) gives back what is now whole, in order: ('header', bytes)
    once, then ('cluster', bytes, join) for each cluster, JOIN being the cluster cut to start at its first video keyframe
    (where a late viewer starts) or None when it holds none. Elements after the header other than clusters (Cues, Tags,
    Void) are passed over. ValueError on a stream that is not such a WebM."""

    def __init__(self):
        self.buf = bytearray()
        self.header = None
        self.video_track = None
        self.clusters = 0

    def feed(self, data):
        self.buf += data
        out = []
        while True:
            part = self._header() if self.header is None else self._cluster()
            if part is None:
                return out
            if part[0] != 'other':
                out.append(part)

    def _header(self):
        b = self.buf
        eid, n1 = read_vint(b, 0, True)
        if eid is None:
            return None
        if eid != EBML_ID:
            raise ValueError('not a WebM stream: it does not start with an EBML header')
        size, n2 = read_vint(b, n1, False)
        if size is None:
            return None
        i = n1 + n2 + size
        sid, m1 = read_vint(b, i, True)
        if sid is None:
            return None
        if sid != SEGMENT_ID:
            raise ValueError('not a WebM stream: no Segment after the EBML header')
        ssize, m2 = read_vint(b, i + m1, False)
        j = i + m1 + m2
        while ssize is not None:
            cid, k1 = read_vint(b, j, True)
            if cid is None:
                break
            if cid == CLUSTER_ID:
                if self.video_track is None:
                    raise ValueError('the stream has no video track')
                self.header = bytes(b[:j])
                del self.buf[:j]
                return ('header', self.header, None)
            csize, k2 = read_vint(b, j + k1, False)
            if csize is None:
                break
            if csize < 0:
                raise ValueError('an element of unknown size before the first cluster')
            if j + k1 + k2 + csize > len(b):
                break
            if cid == TRACKS_ID:
                self.video_track = self._video_track(b, j + k1 + k2, j + k1 + k2 + csize)
            j += k1 + k2 + csize
        if len(b) > MAX_HEADER:
            raise ValueError('no cluster within the first %d bytes' % MAX_HEADER)
        return None

    @staticmethod
    def _video_track(b, start, end):
        for eid, _, body, stop in ebml_children(b, start, end):
            if eid != TRACK_ENTRY_ID:
                continue
            number = kind = None
            for cid, _, cbody, cend in ebml_children(b, body, stop):
                if cid == TRACK_NUMBER_ID:
                    number = int.from_bytes(bytes(b[cbody:cend]), 'big')
                elif cid == TRACK_TYPE_ID:
                    kind = int.from_bytes(bytes(b[cbody:cend]), 'big')
            if kind == 1 and number:
                return number
        return None

    def _cluster(self):
        b = self.buf
        eid, n1 = read_vint(b, 0, True)
        if eid is None:
            return None
        size, n2 = read_vint(b, n1, False)
        if size is None:
            return None
        if size < 0:
            raise ValueError('an element of unknown size after the header (a live WebM writes whole clusters)')
        if size > MAX_CLUSTER:
            raise ValueError('a cluster of %d bytes, over %d' % (size, MAX_CLUSTER))
        end = n1 + n2 + size
        if end > len(b):
            return None
        data = bytes(b[:end])
        del self.buf[:end]
        if eid != CLUSTER_ID:
            return ('other', data, None)
        self.clusters += 1
        return ('cluster', data, self.join_part(data, n1 + n2))

    def _is_video_key(self, data, eid, body, end):
        if eid == SIMPLE_BLOCK_ID:
            track, t = read_vint(data, body, False)
            return track == self.video_track and body + t + 2 < end and bool(data[body + t + 2] & 0x80)
        if eid == BLOCK_GROUP_ID:        # a block group's block is a keyframe when it refers to no other block
            block = ref = None
            for gid, _, gbody, _ in ebml_children(data, body, end):
                if gid == BLOCK_ID:
                    block = gbody
                elif gid == REFERENCE_BLOCK_ID:
                    ref = True
            if block is not None and not ref:
                return read_vint(data, block, False)[0] == self.video_track
        return False

    def join_part(self, data, body_start):
        """The cluster DATA cut to start at its first video keyframe (its Timecode first), or None without one."""
        timecode = None
        for eid, start, body, end in ebml_children(data, body_start, len(data)):
            if eid == TIMECODE_ID:
                timecode = data[start:end]
            elif self._is_video_key(data, eid, body, end):
                return ebml_element(CLUSTER_ID, timecode + data[start:]) if timecode is not None else None
        return None


LINGER_S = 8.0                      # the feed goes on this long after the last viewer left (one who comes straight back)
FEED_WAIT_S = 20.0                  # how long a new viewer waits for the stream to start
VIEWER_MAX_BYTES = 4 * 1024 * 1024  # a viewer this far behind is cut off (about half a minute; its page offers to go live)
JOIN_MAX_BYTES = 8 * 1024 * 1024    # the most kept from the newest keyframe on, for viewers who join
MAX_VIEWERS = 16                    # viewers at once, every session together
MAX_FEEDS = 8                       # feeds at once


class Viewer:
    """One open player: what the stream has brought it and not yet sent. get() waits for the next bytes."""

    def __init__(self, session):
        self.session = session
        self.parts = collections.deque()
        self.queued = 0
        self.cond = threading.Condition()
        self.started = False
        self.closed = None              # why it ended, or None while it runs
        self.sent = 0

    def put(self, data):
        with self.cond:
            if self.closed is not None:
                return False
            if self.queued + len(data) > VIEWER_MAX_BYTES:
                self.closed = 'the viewer fell too far behind'
                self.cond.notify_all()
                return False
            self.parts.append(data)
            self.queued += len(data)
            self.cond.notify_all()
            return True

    def close(self, why):
        with self.cond:
            if self.closed is None:
                self.closed = why
            self.cond.notify_all()

    def get(self, timeout):
        """The next bytes; b'' when none came within TIMEOUT; None when the stream ended for this viewer (what was
        queued before that is given first, unless it fell behind)."""
        with self.cond:
            if not self.parts and self.closed is None:
                self.cond.wait(timeout)
            if self.parts and self.closed != 'the viewer fell too far behind':
                data = self.parts.popleft()
                self.queued -= len(data)
                self.sent += len(data)
                return data
            return None if self.closed is not None else b''


class VideoHub:
    """The Toolkit server's live video, all in memory: per session the viewers who have its player open and the one
    feed (a relay sending the session's stream) that serves them all. A session is wanted while it has a viewer, and for
    LINGER_S after the last one left; a feed for a session nobody wants ends. Nothing is written to disk."""

    class _Channel:
        def __init__(self):
            self.viewers = set()
            self.left_at = None
            self.feed = None
            self.follower = None
            self.since_key = []
            self.since_key_bytes = 0

    def __init__(self, clock=time.monotonic):
        self.lock = threading.Lock()
        self.channels = {}
        self.clock = clock
        self.relay_seen = None          # when a relay last asked what is wanted (seconds since 1970)
        self.feeds = 0

    def _channel(self, session):
        ch = self.channels.get(session)
        if ch is None:
            ch = self.channels[session] = VideoHub._Channel()
        return ch

    def _wanted(self, ch, now):
        return bool(ch.viewers) or (ch.left_at is not None and now - ch.left_at < LINGER_S)

    def join(self, session):
        """A player opens: its Viewer. When the stream already runs, the viewer gets its header and the stream from
        the newest keyframe at once."""
        check_session(session)
        with self.lock:
            if sum(len(c.viewers) for c in self.channels.values()) >= MAX_VIEWERS:
                raise Refused('%d viewers already watch' % MAX_VIEWERS)
            ch = self._channel(session)
            v = Viewer(session)
            ch.viewers.add(v)
            ch.left_at = None
            if ch.follower is not None and ch.follower.header and ch.since_key:
                v.started = v.put(ch.follower.header + b''.join(ch.since_key))
            return v

    def leave(self, viewer):
        viewer.close('the viewer left')
        with self.lock:
            ch = self.channels.get(viewer.session)
            if ch is not None and viewer in ch.viewers:
                ch.viewers.discard(viewer)
                if not ch.viewers:
                    ch.left_at = self.clock()
                self._forget(viewer.session, ch)

    def _forget(self, session, ch):
        if not ch.viewers and ch.feed is None and not self._wanted(ch, self.clock()):
            self.channels.pop(session, None)

    def wanted(self):
        """{session: {"viewers": n, "feeding": bool}} of the sessions a relay should feed now."""
        now = self.clock()
        with self.lock:
            for s, ch in list(self.channels.items()):
                self._forget(s, ch)
            return {s: {'viewers': len(ch.viewers), 'feeding': ch.feed is not None}
                    for s, ch in self.channels.items() if self._wanted(ch, now)}

    def info(self, session):
        with self.lock:
            ch = self.channels.get(session)
            return {'viewers': len(ch.viewers) if ch else 0, 'feeding': bool(ch and ch.feed is not None)}

    def start_feed(self, session):
        """A relay starts sending SESSION's stream: a token for feed() and end_feed(). Refused when nobody wants it,
        when it is fed already, or when MAX_FEEDS feeds run."""
        check_session(session)
        with self.lock:
            ch = self.channels.get(session)
            if ch is None or not self._wanted(ch, self.clock()):
                raise Refused('nobody watches %s' % session)
            if ch.feed is not None:
                raise Refused('%s is fed already' % session)
            if self.feeds >= MAX_FEEDS:
                raise Refused('%d feeds already run' % MAX_FEEDS)
            self.feeds += 1
            ch.feed = object()
            ch.follower, ch.since_key, ch.since_key_bytes = WebmFollower(), [], 0
            return (session, ch.feed)

    def feed(self, token, data):
        """Bytes of the stream: every whole cluster goes to the viewers. False when the feed should end: nobody has
        watched for LINGER_S. ValueError when the bytes are not a live WebM."""
        session, mark = token
        with self.lock:
            ch = self.channels.get(session)
            if ch is None or ch.feed is not mark:
                return False
            for kind, part, join in ch.follower.feed(data):
                if kind == 'header':
                    continue
                if join is not None:
                    ch.since_key, ch.since_key_bytes = [join], len(join)
                elif ch.since_key:
                    ch.since_key.append(part)
                    ch.since_key_bytes += len(part)
                    if ch.since_key_bytes > JOIN_MAX_BYTES:
                        ch.since_key, ch.since_key_bytes = [], 0     # no place to join until the next keyframe
                for v in list(ch.viewers):
                    if v.started:
                        v.put(part)
                    elif join is not None:
                        v.started = v.put(ch.follower.header + join)
            return self._wanted(ch, self.clock())

    def end_feed(self, token, why='the stream ended'):
        session, mark = token
        with self.lock:
            ch = self.channels.get(session)
            if ch is None or ch.feed is not mark:
                return
            self.feeds -= 1
            ch.feed, ch.follower, ch.since_key, ch.since_key_bytes = None, None, [], 0
            for v in list(ch.viewers):
                v.close(why)
            self._forget(session, ch)


# THE RELAY: between the Toolkit server and the sessions. It asks the server every RELAY_POLL_S which sessions someone
# watches (GET /live/wanted.json) and, for each one nobody feeds yet, runs `live_feed.py video` where the session runs
# and sends its output to the server (POST /live/feed/SESSION, chunked, Content-Type video/webm). The server ends the
# POST when nobody has watched for LINGER_S; the relay then closes the encoder's standard input (its lease) and output,
# which ends it. The relay runs only this command, built from checked names, never a command it is given.
RELAY_POLL_S = 1.0
RELAY_STOP_S = 8.0          # how long an encoder gets to end after its lease is closed, before it is ended hard


def relay_command(wanted, how='docker', docker='docker', python='python3', extra=()):
    """The command that runs the encoder for one row of /live/wanted.json: HOW "docker": `docker exec -i CONTAINER
    PYTHON TOOL video ...` in the session's container (the tool and live folder there, from the session's status);
    "local": this file, run by this Python, on this machine (the session runs here). Refused when a name is not valid."""
    session = check_session(wanted.get('session'))
    v = {}
    for k, rule in (('container', CONTAINER_RE), ('tool', ABS_PATH_RE), ('live', ABS_PATH_RE)):
        value = wanted.get(k)
        if value in (None, ''):
            continue
        if not isinstance(value, str) or not rule.match(value) or '..' in value.split('/'):
            raise Refused('%s: its %s is not a valid value: %r' % (session, k, value))
        v[k] = value
    tail = ['video', '--live', v.get('live') or '', '--session', session, '--lease', 'stdin'] + list(extra)
    if how == 'local':
        if not v.get('live'):
            raise Refused('%s: its status names no live folder' % session)
        return [sys.executable, str(Path(__file__).resolve())] + tail
    if how != 'docker':
        raise Refused('the relay runs the encoder by docker or locally, not %r' % how)
    if not (v.get('container') and v.get('tool') and v.get('live')):
        raise Refused('%s: its status names no container, tool or live folder (live_feed.py start --video)' % session)
    return [docker, 'exec', '-i', v['container'], python, v['tool']] + tail


def _feed_one(server, session, argv, log):
    """Run ARGV and send its standard output to SERVER as SESSION's stream until either side ends."""
    import http.client
    from urllib.parse import quote, urlsplit as split
    u = split(server)
    try:
        proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError as e:
        log('relay: %s: the encoder cannot start: %s' % (session, e))
        return
    import select
    sent, said = 0, ''
    conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=30)
    try:
        conn.putrequest('POST', '/live/feed/' + quote(session), skip_accept_encoding=True)
        conn.putheader('Content-Type', 'video/webm')
        conn.putheader('Transfer-Encoding', 'chunked')
        conn.endheaders()
        fd = proc.stdout.fileno()
        while True:
            data = os.read(fd, 65536)
            if not data:
                conn.send(b'0\r\n\r\n')
                break
            conn.send(b'%x\r\n' % len(data) + data + b'\r\n')
            sent += len(data)
            if select.select([conn.sock], [], [], 0)[0]:
                break                           # the server answered before the end: nobody watches any more
        r = conn.getresponse()
        said = '%s %s' % (r.status, r.read(2000).decode('utf-8', 'replace'))
    except (OSError, http.client.HTTPException) as e:
        said = 'the server ended the stream (%s)' % e.__class__.__name__
    finally:
        conn.close()
        for pipe in (proc.stdin, proc.stdout):
            try:
                pipe.close()                    # the lease ends: the encoder stops
            except OSError:
                pass
        try:
            proc.wait(timeout=RELAY_STOP_S)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        err = proc.stderr.read(4000).decode('utf-8', 'replace').strip().splitlines()
        proc.stderr.close()
        log('relay: %s: %d bytes sent; %s; the encoder: %s' % (session, sent, said, err[-1] if err else 'exit %s' % proc.returncode))


def relay(server, how='docker', docker='docker', python='python3', extra=(), stop=None, poll_s=RELAY_POLL_S, log=None):
    """Feed SERVER (http://127.0.0.1:8090) the sessions its players want, until STOP (a threading.Event) is set; each
    stream runs in its own thread and ends by itself. Returns the number of streams started."""
    import urllib.request
    stop = stop or threading.Event()
    log = log or (lambda line: print(line, file=sys.stderr, flush=True))
    running, started, last_error = {}, 0, None
    while not stop.is_set():
        try:
            with urllib.request.urlopen(server.rstrip('/') + '/live/wanted.json', timeout=5) as r:
                wanted = json.loads(r.read(1 << 20)).get('sessions') or []
            last_error = None
        except (OSError, ValueError) as e:
            if str(e) != last_error:
                log('relay: the server does not answer: %s' % e)
                last_error = str(e)
            wanted = []
        for session, t in list(running.items()):
            if not t.is_alive():
                del running[session]
        for w in wanted:
            session = w.get('session') if isinstance(w, dict) else None
            if session is None or w.get('feeding') or session in running:
                continue
            try:
                argv = relay_command(w, how, docker, python, extra)
            except Refused as e:
                log('relay: not fed: %s' % e)
                continue
            t = threading.Thread(target=_feed_one, args=(server, session, argv, log), name='live-relay-' + session, daemon=True)
            running[session] = t
            started += 1
            log('relay: %s: someone watches; the encoder starts: %s' % (session, ' '.join(argv)))
            t.start()
        stop.wait(poll_s)
    for t in running.values():
        t.join(RELAY_STOP_S + 2)
    return started


def synthetic_webm(clusters=6, key_every=3, payload=64):
    """A small live WebM made here (the self-test's and the tests' stream): (header, [clusters]). Track 1 is video,
    track 2 sound; every cluster holds one video block (a keyframe in every KEY_EVERY-th cluster, from the first) and
    one sound block, 40 ms apart."""
    def el(eid, body):
        return ebml_element(eid, body)

    def uint(eid, v):
        return el(eid, v.to_bytes(max(1, (v.bit_length() + 7) // 8), 'big'))
    ebml = el(EBML_ID, uint(0x4286, 1) + el(0x4282, b'webm') + uint(0x4287, 4) + uint(0x4285, 2))
    tracks = el(TRACKS_ID, el(TRACK_ENTRY_ID, uint(TRACK_NUMBER_ID, 1) + uint(TRACK_TYPE_ID, 1) + el(0x86, b'V_VP8'))
                + el(TRACK_ENTRY_ID, uint(TRACK_NUMBER_ID, 2) + uint(TRACK_TYPE_ID, 2) + el(0x86, b'A_OPUS')))
    header = ebml + SEGMENT_ID.to_bytes(4, 'big') + b'\x01\xff\xff\xff\xff\xff\xff\xff' + el(0x1549A966, uint(0x2AD7B1, 1000000)) + tracks
    out = []
    for n in range(clusters):
        key = 0x80 if n % key_every == 0 else 0x00
        video = el(SIMPLE_BLOCK_ID, b'\x81\x00\x00' + bytes([key]) + bytes([n % 256]) * payload)
        sound = el(SIMPLE_BLOCK_ID, b'\x82\x00\x28\x80' + bytes([0xA0 + n % 16]) * 16)
        out.append(el(CLUSTER_ID, uint(TIMECODE_ID, n * 250) + sound + video if n % 2 else uint(TIMECODE_ID, n * 250) + video + sound))
    return header, out


# ---- the command line ----------------------------------------------------------------------------------------------

def self_test():
    """The writer and the reader end to end in a scratch folder (tools/build_scratch.py, never the system temp folder);
    returns the number of checks. AssertionError names the check that failed."""
    import build_scratch
    with build_scratch.scratch_dir(prefix='live-feed-self-test-', keep_on_failure=False) as tmp:
        return _self_test(Path(tmp))


def _self_test(tmp):
    import gallery_index
    checks = [0]

    def want(ok, what):
        if not ok:
            raise AssertionError(what)
        checks[0] += 1

    live, media = tmp / 'live', tmp / 'media'
    live.mkdir()
    media.mkdir()
    s = LiveSession(live, 'run-a', strict=True)
    want(s.start('open-every-door', who='self-test', steps=3, stall_after=30), 'start')
    want(s.step(1, 'walk to the door') and s.result('the door is open'), 'a step and a result')
    want(s.where(map='seyda-neen', space='exterior', local='1 2 3', facing=90, tilt=-5), 'the place')
    want(s.frame(data=tiny_png()), 'a picture')
    row = list_sessions(live)['sessions'][0]
    want((row['id'], row['shown'], row['step']['n'], row['result']) == ('run-a', 'running', 1, 'the door is open'),
         'the listing shows the step and the result: %r' % row)
    want(row['frame']['name'] == 'frame.png' and read_frame(live, 'run-a') == (tiny_png(), 'image/png'),
         'the picture is served whole')
    # a picture another program writes in place, caught half written, is never served; the writer writes none
    half = live / 'run-a' / 'frame.jpg'
    half.write_bytes(JPEG_SOI + b'\xe0' + b'\x00' * 64)
    later = (live / 'run-a' / 'frame.png').stat().st_mtime + 1      # newer than the whole one on any file system
    os.utime(half, (later, later))
    try:
        read_frame(live, 'run-a')
        want(False, 'a half-written picture is not served')
    except Refused:
        want(True, '')
    try:
        s.frame(data=tiny_png()[:-6])
        want(False, 'a half picture is not written')
    except Refused:
        want(True, '')
    want(list_sessions(live, now=time.time() + 31)['sessions'][0]['shown'] == 'stalled',
         'a running session that does not move is shown stalled')
    still = media / 'run-a' / 'end.png'
    still.parent.mkdir()
    still.write_bytes(tiny_png())
    out = s.finish('passed', 'every door opened', stills=[still], gallery=tmp / 'g' / 'index.json', media_root=media)
    want(out['gallery'] and out['gallery'].get('ids'), 'the still went into the gallery: %r' % out)
    entry = gallery_index.read_index(tmp / 'g' / 'index.json')['entries'][0]
    want((entry['run'], entry['macro'], entry['result']) == ('run-a', 'open-every-door', 'passed: every door opened'),
         'the gallery entry names the run, the macro and the result')
    row = list_sessions(live)['sessions'][0]
    want((row['shown'], row['gallery']['ids']) == ('passed', out['gallery']['ids']), 'the ended tile names its entries')
    try:
        LiveSession(live, '../x')
        want(False, 'a session id with a path is refused')
    except Refused:
        want(True, '')
    # live video: the capture a session records, the encoder's command, and a stream passed to a viewer who joins late
    v = LiveSession(live, 'run-v', strict=True)
    cap = video_capture(live, env={'DISPLAY': ':61', 'HOME': '/out/home', 'XDG_RUNTIME_DIR': '/out/home/run'},
                        size='1024x768', audio='aw.monitor', container='aw-run-1', tool='/out/live_feed.py')
    want(v.start('m', video=cap) and list_sessions(live)['sessions'][0]['video'] == {'on': True, 'audio': True},
         'a session started with video says it can be watched: %r' % cap)
    want(video_capture(live, env={'DISPLAY': ':61', 'WARP': '1'}).get('off'), 'a warp run has no live video')
    cmd = video_command(cap)
    want(cmd[cmd.index('-f') + 1] == 'x11grab' and ':61' in cmd and 'aw.monitor' in cmd and cmd[-1] == 'pipe:1',
         'the encoder reads the display and the sound')
    hub = VideoHub()
    header, clusters = synthetic_webm(6, 3)
    early = hub.join('run-v')
    token = hub.start_feed('run-v')
    want(hub.feed(token, header + clusters[0] + clusters[1][:5]) and hub.feed(token, clusters[1][5:] + clusters[2]),
         'the stream is taken while someone watches')
    want(early.get(0) == header + clusters[0], 'the first viewer gets the header and the first cluster')
    hub.feed(token, clusters[3] + clusters[4])
    late = hub.join('run-v')
    got = late.get(0)
    want(got.startswith(header) and len(got) < len(header) + len(clusters[3]) + len(clusters[4]),
         'a late viewer gets the header and the stream from the newest keyframe on')
    hub.leave(early)
    hub.leave(late)
    want(hub.info('run-v') == {'viewers': 0, 'feeding': True}, 'the viewers left')
    hub.end_feed(token)
    return checks[0]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)

    def session_cmd(name, help_text):
        q = sub.add_parser(name, help=help_text)
        q.add_argument('--live', required=True, type=Path, help='the live folder')
        q.add_argument('--session', required=True, help='the session id (its folder in the live folder)')
        q.add_argument('--strict', action='store_true', help='exit 1 when the status or picture cannot be written')
        return q

    st = session_cmd('start', 'a session starts')
    st.add_argument('--macro', required=True, help='the macro or script it plays')
    st.add_argument('--run', help='the run id its files go into the gallery under (default: the session id)')
    st.add_argument('--who', help='who runs it (a person, a job, a test runner)')
    st.add_argument('--title', help='what it tests, one line')
    st.add_argument('--steps', type=int, help='how many steps it has')
    st.add_argument('--stall-after', type=float, default=STALL_AFTER_S,
                    help='seconds without an update after which the page shows it stalled (default %g)' % STALL_AFTER_S)
    st.add_argument('--version')
    st.add_argument('--commit')
    st.add_argument('--build')
    st.add_argument('--repo', type=Path, help='a checkout: its VERSION file and HEAD fill --version and --commit (reads them '
                                               'with tools/gallery_index.py beside this file)')
    st.add_argument('--why-todo', action='append', help='a task ID (repeat for more)')
    st.add_argument('--why-register', action='append', help='a bug ID (repeat for more)')
    st.add_argument('--video', action='store_true',
                    help='the session can be watched live: record its X display (DISPLAY), its sound server (HOME, '
                         'XDG_RUNTIME_DIR) and where it runs (LIVE_CONTAINER, else the host name), so a relay can '
                         'start live_feed.py video there while someone watches')
    st.add_argument('--video-size', help='with --video: the display size, WIDTHxHEIGHT (default: the whole screen)')
    st.add_argument('--video-audio', help='with --video: the PulseAudio source to hear (default: the default source; '
                                          '"none": no sound)')
    st.add_argument('--video-off', metavar='WHY', help='the session cannot be watched live, and why (a timing or '
                                                       'warp run); the player says so')
    st.add_argument('--print-run', action='store_true',
                    help='once the start is written: the run\'s id, start time and start id on standard output ("RUN '
                         'STARTED START_ID"), for the stall report and the end, which name their run (--expect-run, '
                         '--expect-started, --expect-start-id)')
    sp = session_cmd('step', 'the step the run is at')
    sp.add_argument('--n', required=True, type=int)
    sp.add_argument('--of', type=int)
    sp.add_argument('--text', required=True)
    rs = session_cmd('result', 'the last result line')
    rs.add_argument('--text', required=True)
    wh = session_cmd('where', 'where the session is in the game')
    up = session_cmd('update', 'any of the step, the last result and the place, in one write')
    up.add_argument('--n', type=int, help='the step\'s number')
    up.add_argument('--of', type=int)
    up.add_argument('--text', help='the step\'s text')
    up.add_argument('--result', help='the last result line')
    for q in (wh, up):
        for k in PLACE_TEXT:
            q.add_argument('--' + k)
        for k in ('local', 'global'):
            q.add_argument('--' + k, help='"x y z"')
        for k in ('facing', 'tilt'):
            q.add_argument('--' + k, help='degrees')
    fr = session_cmd('frame', 'the newest picture of the screen, from a file')
    fr.add_argument('--file', required=True, type=Path)
    gb = session_cmd('grab', 'one still of a screen through ffmpeg (or one every --every seconds)')
    gb.add_argument('--input', required=True, help='what ffmpeg reads: an X display such as :99 for x11grab')
    gb.add_argument('--input-format', default='x11grab')
    gb.add_argument('--size', help='the input size, WIDTHxHEIGHT (x11grab: the display size)')
    gb.add_argument('--width', type=int, help='scale the still to this width')
    gb.add_argument('--every', type=float, help='seconds between stills, until the session ends')
    gb.add_argument('--for', dest='for_s', type=float, help='with --every: stop after this many seconds')
    gb.add_argument('--ffmpeg', default=None, help='the ffmpeg to run (default: on the PATH)')
    sl = session_cmd('stalled', 'the harness says the session stalled')
    sl.add_argument('--text')
    fi = session_cmd('finish', 'the run ended; its recording and result go into the gallery')
    for q in (sl, fi):
        q.add_argument('--expect-run', metavar='RUN', help='the run it is for: its run id (with --expect-started; '
                                                            'required: by the session alone it is refused)')
        q.add_argument('--expect-started', metavar='T', help='the run\'s start time, as start --print-run printed it '
                                                              '(or the status\'s "started")')
        q.add_argument('--expect-start-id', metavar='ID', help='the run\'s start id, as start --print-run printed it '
                                                               '(or the status\'s "start_id")')
    fi.add_argument('--state', required=True, choices=ENDED)
    fi.add_argument('--text')
    fi.add_argument('--clip', type=Path, help='the run\'s recording (inside --media-root)')
    fi.add_argument('--still', type=Path, action='append', default=[], help='a still of the run (repeat for more)')
    fi.add_argument('--gallery', type=Path, help='the gallery index (tools/gallery_index.py) the files go into')
    fi.add_argument('--media-root', action='append', metavar='[NAME=]DIR', help='the gallery\'s media folder')
    fi.add_argument('--what', help='what the files show (default: the title, or "Scripted run of MACRO")')
    fi.add_argument('--going-on', help='what is going on in them')
    fi.add_argument('--repo', type=Path, help='a checkout: version and commit when the start gave none')
    ls = sub.add_parser('list', help='the sessions as the Toolkit lists them')
    ls.add_argument('--live', required=True, type=Path)
    ls.add_argument('--keep-hours', type=float, default=KEEP_HOURS)
    ls.add_argument('--json', action='store_true')
    vd = session_cmd('video', 'the session\'s screen and sound as a live WebM stream on standard output (a relay '
                              'runs this while someone watches; docs/LIVE_FEED.md "The relay")')
    vd.add_argument('--lease', choices=('stdin',), help='stdin: stop when standard input reaches its end (the relay '
                                                         'keeps it open while someone watches: docker exec -i)')
    vd.add_argument('--test-pattern', action='store_true', help='ffmpeg\'s test picture and a tone instead of the screen')
    vd.add_argument('--for', dest='for_s', type=float, help='stop after this many seconds')
    vd.add_argument('--ffmpeg', default=None, help='the ffmpeg to run (default: on the PATH)')
    rl = sub.add_parser('relay', help='feed a Toolkit server the live video of the sessions its players want')
    rl.add_argument('--server', default='http://127.0.0.1:8090', help='the Toolkit server (default %(default)s)')
    how = rl.add_mutually_exclusive_group()
    how.add_argument('--docker', metavar='DOCKER', nargs='?', const='docker', default='docker',
                     help='run the encoder in each session\'s container (docker exec -i; the default)')
    how.add_argument('--local', action='store_true', help='run the encoder here (the sessions run on this machine)')
    rl.add_argument('--python', default='python3', help='the Python in the session containers (default python3)')
    rl.add_argument('--test-pattern', action='store_true', help='the encoders send a test picture and a tone (a dry run)')
    se = sub.add_parser('settings', help='the live folder a Toolkit server started without --live shows')
    se.add_argument('--live', required=True, help='the live folder, its full path')
    se.add_argument('--settings', type=Path, metavar='FILE', help='the settings file (default ~/.amiwind-toolkit/settings.json)')
    sub.add_parser('self-test', help='the writer and the reader end to end in a temporary folder')
    a = p.parse_args(argv)

    try:
        if a.cmd == 'self-test':
            print('live_feed self-test: OK (%d checks)' % self_test())
            return 0
        if a.cmd == 'list':
            doc = list_sessions(check_folder(a.live), keep_hours=a.keep_hours)
            if a.json:
                print(json.dumps(doc, indent=1))
                return 0 if doc['ok'] else 1
            if not doc['ok']:
                print('live list: %s' % doc['error'])
                return 1
            for r in doc['sessions']:
                step = r.get('step') or {}
                print('%-24s %-8s %6.0fs  %s  step %s: %s  | %s' % (r['id'], r['shown'], r['age_s'], r['macro'],
                                                                   step.get('n', '-'), step.get('text', ''), r.get('result') or ''))
            for e in doc['errors']:
                print('%-24s ERROR    %s' % (e['id'], e['error']))
            print('live list: %d shown, %d hidden (older than %g h), %d errors' % (len(doc['sessions']), doc['hidden'],
                                                                                    doc['keep_hours'], len(doc['errors'])))
            return 0
        if a.cmd == 'relay':
            print('live relay: feeding %s (%s); stop with Ctrl+C' % (a.server, 'here' if a.local else 'docker exec'),
                  file=sys.stderr, flush=True)
            try:
                relay(a.server, 'local' if a.local else 'docker', a.docker, a.python,
                      ['--test-pattern'] if a.test_pattern else [])
            except KeyboardInterrupt:
                pass
            return 0
        if a.cmd == 'settings':
            path, folder = write_settings(a.live, a.settings)
            print('live settings: the live folder %s is kept in %s (a running Toolkit shows it within seconds)' % (folder, path))
            return 0
        expect = None
        if a.cmd in ('stalled', 'finish'):
            if a.expect_run is None or a.expect_started is None or a.expect_start_id is None:
                raise Refused('a %s names the run it is for: --expect-run RUN --expect-started T --expect-start-id ID '
                              '(as start --print-run printed them); by the session %s alone it is refused and nothing '
                              'is written' % ('stall report' if a.cmd == 'stalled' else 'finish', a.session))
            expect = (a.expect_run, a.expect_started, a.expect_start_id)
        s = LiveSession(a.live, a.session, strict=a.strict, expect=expect)
        if a.cmd == 'start':
            why = {'todo': a.why_todo or [], 'register': a.why_register or []}
            version, commit = a.version, a.commit
            if a.repo:
                import gallery_index
                version = version or gallery_index.repo_version(a.repo)
                commit = commit or gallery_index.repo_head(a.repo)
            video = None
            if a.video_off:
                video = {'off': a.video_off}
            elif a.video:
                video = video_capture(a.live, size=a.video_size, audio=a.video_audio)
            ok = s.start(a.macro, a.run, a.who, a.title, a.steps, a.stall_after, version, commit, a.build,
                         why if why['todo'] or why['register'] else None, video)
            if ok and a.print_run:
                print('%s %r %s' % (s.doc['run'], float(s.doc['started']), s.doc['start_id']))
        elif a.cmd == 'step':
            ok = s.step(a.n, a.text, a.of)
        elif a.cmd == 'result':
            ok = s.result(a.text)
        elif a.cmd in ('where', 'update'):
            place = {k: getattr(a, k) for k in PLACE_TEXT + WHERE_NUM + WHERE_XYZ}
            if a.cmd == 'where':
                ok = s.where(**place)
            else:
                ok = s.update(a.n, a.text, a.of, a.result, {k: v for k, v in place.items() if v not in (None, '')})
        elif a.cmd == 'frame':
            ok = s.frame(path=a.file)
        elif a.cmd == 'grab':
            ffmpeg = a.ffmpeg or shutil.which('ffmpeg')
            if not ffmpeg:
                raise Refused('no ffmpeg on the PATH (--ffmpeg PATH)')
            s._load()
            until = time.time() + a.for_s if a.for_s else None
            made = grab(s, ffmpeg, a.input, a.input_format, a.width, a.size, a.every, until)
            print('live grab: %d still(s) written for %s' % (made, a.session))
            ok = made > 0
        elif a.cmd == 'video':
            ffmpeg = a.ffmpeg or shutil.which('ffmpeg')
            if not ffmpeg:
                raise Refused('no ffmpeg on the PATH (--ffmpeg PATH)')
            lease = sys.stdin.buffer if a.lease == 'stdin' else None
            rc, why = run_video(s, ffmpeg, lease=lease, test_pattern=a.test_pattern, seconds=a.for_s)
            print('live video: %s: %s' % (a.session, why), file=sys.stderr)     # standard output is the stream
            return rc
        elif a.cmd == 'stalled':
            ok = s.stalled(a.text)
        else:
            try:
                out = s.finish(a.state, a.text, a.clip, a.still, a.gallery, a.media_root, a.what, a.going_on, a.repo)
            except (Refused, OSError) as e:          # a STRICT writer's refusal or failed write: said below
                s.last_error, out = '%s: %s' % (type(e).__name__, e), {'written': False, 'gallery': None}
                print('live_feed: %s: %s not written: %s' % (a.session, STATUS, s.last_error), file=sys.stderr)
            if not out['written']:
                # an end is never best effort: one that is not written (refused, no lock, a failed write) exits 1
                print('live_feed: %s: the end (%s) is NOT RECORDED: %s' % (a.session, a.state, s.last_error),
                      file=sys.stderr)
                return 1
            g = out['gallery']
            if g and g.get('error'):
                print('live finish: %s %s; NOT in the gallery: %s' % (a.session, a.state, g['error']))
                return 3
            if g:
                print('live finish: %s %s; in the gallery as run %s: %s' % (a.session, a.state, g['run'], ', '.join(g['ids'])))
            else:
                print('live finish: %s %s' % (a.session, a.state))
            ok = out['written']
        return 0 if ok or not a.strict else 1
    except Refused as e:
        print('live_feed: REFUSED: %s' % e, file=sys.stderr)
        return 2
    except OSError as e:          # a STRICT writer's failed write or missing lock (said here, never as a traceback)
        print('live_feed: %s: %s' % (getattr(a, 'session', '-'), e), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
