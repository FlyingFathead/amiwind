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
                        [--why-todo ID] [--why-register ID]
  live_feed.py step     --live DIR --session ID --n N [--of M] --text TEXT
  live_feed.py result   --live DIR --session ID --text LINE
  live_feed.py where    --live DIR --session ID [--map M] [--space interior|exterior] [--cell C] [--region R]
                        [--local "X Y Z"] [--global "X Y Z"] [--facing DEG] [--tilt DEG] [--clicked TEXT]
  live_feed.py update   --live DIR --session ID [--n N [--of M] --text TEXT] [--result LINE] [the where options]
                        the step, the result and the place in one write (an empty place option is passed over)
  live_feed.py frame    --live DIR --session ID --file PICTURE     (copied in whole; PICTURE itself is left as it is)
  live_feed.py grab     --live DIR --session ID --input :99 [--input-format x11grab] [--width 512] [--every S]
                        one still of a screen through ffmpeg (or one every S seconds until the session ends)
  live_feed.py stalled  --live DIR --session ID [--text WHY]
  live_feed.py finish   --live DIR --session ID --state passed|failed [--text LINE] [--clip FILE] [--still FILE ...]
                        [--gallery INDEX --media-root DIR [--what TEXT] [--going-on TEXT] [--repo CHECKOUT]]
  live_feed.py list     --live DIR [--json]           the sessions as the Toolkit lists them
  live_feed.py settings --live DIR [--settings FILE]  the folder a Toolkit server started without --live shows
  live_feed.py self-test

Writes are best effort: a status or a picture that cannot be written is said on stderr and the run goes on (exit 0;
--strict makes it exit 1). A wrong argument (a session id, a state, a session that has not started) is refused with
exit 2. finish exits 3 when the run's end is written but its files could not be added to the gallery.
"""
import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import zlib
from pathlib import Path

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
            'recent', 'version', 'commit', 'build', 'started', 'updated', 'ended', 'stall_after_s', 'seq', 'gallery')
REQUIRED = ('format', 'schema', 'session', 'run', 'macro', 'state', 'started', 'updated', 'seq')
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
    return isinstance(v, (int, float)) and not isinstance(v, bool)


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
    for k in ('started', 'updated', 'seq', 'stall_after_s'):
        if k in doc and doc[k] is not None and not _number(doc[k]):
            out.append('%s is not a number' % k)
    if doc.get('ended') is not None and not _number(doc['ended']):
        out.append('ended is not a number')
    step = doc.get('step')
    if step is not None and not (isinstance(step, dict) and all(step.get(k) is None or _number(step[k]) for k in ('n', 'of'))):
        out.append('step is {"n", "of", "text"}')
    for k in ('where', 'why', 'gallery'):
        if doc.get(k) is not None and not isinstance(doc[k], dict):
            out.append('%s is an object' % k)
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

class LiveSession:
    """One session's live status and picture. Every call writes the status whole (or the picture whole) and returns
    True; a write that fails is said once on stderr and returns False (STRICT: raises), so a full disk never stops the
    run itself. One writer per session's status: the harness; the picture may come from another process."""

    def __init__(self, live, session, strict=False):
        self.root = Path(live)
        self.session = check_session(session)
        self.folder = self.root / session
        self.strict = strict
        self.doc = None
        self.lock = threading.Lock()
        self.last_error = None
        self._said = False

    # -- the status
    def _load(self):
        if self.doc is None:
            try:
                doc = json.loads((self.folder / STATUS).read_text(encoding='utf-8'))
            except (OSError, ValueError):
                doc = None
            if doc is None or status_problems(doc, self.session):
                raise Refused('the session %s has not started (live_feed.py start)' % self.session)
            self.doc = doc
        return self.doc

    def _fail(self, exc, what=STATUS):
        self.last_error = '%s: %s' % (type(exc).__name__, exc)
        if self.strict:
            raise exc
        if not self._said:
            print('live_feed: %s: %s not written: %s' % (self.session, what, self.last_error), file=sys.stderr, flush=True)
            self._said = True
        return False

    def _note(self, at, text):
        recent = self.doc.setdefault('recent', [])
        recent.append({'at': round(at, 3), 'text': one_line(text, TEXT_MAX['text'])})
        del recent[:-RECENT]

    def _write(self, at=None):
        doc = self.doc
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
              commit=None, build=None, why=None):
        """The session starts (running): its macro or script, the run id the gallery files it under (default: the
        session id), who runs it, how many steps it has. An earlier status of the same session is written over."""
        macro = one_line(macro or '', TEXT_MAX['macro'])
        if not macro:
            raise Refused('a session names its macro or script')
        try:
            stall_after = float(stall_after if stall_after is not None else STALL_AFTER_S)
        except (TypeError, ValueError):
            raise Refused('--stall-after is a number of seconds')
        if stall_after <= 0:
            raise Refused('--stall-after is a number of seconds above 0')
        now = time.time()
        doc = {'format': FORMAT, 'schema': SCHEMA, 'session': self.session,
               'run': one_line(run or self.session, TEXT_MAX['run']) or self.session, 'macro': macro, 'state': 'running',
               'step': {'n': 0, 'of': int(steps), 'text': ''} if steps else None, 'result': None, 'where': {},
               'recent': [], 'started': round(now, 3), 'updated': round(now, 3), 'ended': None,
               'stall_after_s': stall_after, 'seq': 0}
        for k, v in (('who', who), ('title', title), ('version', version), ('commit', commit), ('build', build)):
            if v:
                doc[k] = one_line(v, TEXT_MAX[k])
        if why:
            doc['why'] = _clean_why(why)
        with self.lock:
            self.doc = doc
            self._note(now, 'started: %s' % macro)
            return self._write(now)

    def update(self, n=None, text=None, of=None, result=None, place=None):
        """Any of the step (its number N, of how many, its TEXT), the last RESULT line and the PLACE, in one write (a
        shell harness's one call per step). A stalled session that moves to a step runs again."""
        cleaned = _clean_where(place) if place else {}
        if n is None and text is not None:
            raise Refused('a step has its number (--n)')
        with self.lock:
            doc = self._load()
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
        """The harness says the session stalled (it waits on something that does not come)."""
        with self.lock:
            doc = self._load()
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
        verdict and the files); the first end time is kept."""
        if state not in ENDED:
            raise Refused('a run ends passed or failed, not %r' % (state,))
        with self.lock:
            doc = self._load()
            now = time.time()
            again = doc.get('state') in ENDED and doc.get('ended') is not None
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
        if a.cmd == 'settings':
            path, folder = write_settings(a.live, a.settings)
            print('live settings: the live folder %s is kept in %s (a running Toolkit shows it within seconds)' % (folder, path))
            return 0
        s = LiveSession(a.live, a.session, strict=a.strict)
        if a.cmd == 'start':
            why = {'todo': a.why_todo or [], 'register': a.why_register or []}
            version, commit = a.version, a.commit
            if a.repo:
                import gallery_index
                version = version or gallery_index.repo_version(a.repo)
                commit = commit or gallery_index.repo_head(a.repo)
            ok = s.start(a.macro, a.run, a.who, a.title, a.steps, a.stall_after, version, commit, a.build,
                         why if why['todo'] or why['register'] else None)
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
        elif a.cmd == 'stalled':
            ok = s.stalled(a.text)
        else:
            out = s.finish(a.state, a.text, a.clip, a.still, a.gallery, a.media_root, a.what, a.going_on, a.repo)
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


if __name__ == '__main__':
    sys.exit(main())
