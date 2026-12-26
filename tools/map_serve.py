#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The Map page's part of the Toolkit's server (tools/toolkit_serve.py; amiwind-toolkit/map.html; docs/TOOLKIT_MAP.md):
the game map's files, the saved paths, the waypoint library, the Map's inbox, the run trails, the route check
and the bug register's places. Standard library only (the route check runs its numpy work in a throwaway container).

THE FOLDERS are Toolkit settings, kept in the Toolkit's settings file (~/.amiwind-toolkit/settings.json, the one that
keeps the gallery's place; --settings FILE changes it) under "map", set with

  python3 tools/map_serve.py settings [--game-map DIR] [--inbox DIR] [--library DIR] [--runs DIR] [--notify FILE]

A running server reads the file again within seconds when it changes; the server option of the same name
(--game-map, --map-inbox, --map-library, --map-runs, --map-notify) wins over the file. Without either:
  game_map   none (the page says how to make one: the build's game-map folder, or tools/game_map.py make)
  inbox      ~/.amiwind-toolkit/map/inbox      everything the page writes: saved paths and what the maintainer leaves
                                               for the coordinator to finish (below)
  library    tests/macros/waypoints of this checkout, read only: the waypoint library the Map draws
  runs       none                              run folders holding a trail.json (aw-run-trail-1)
  notify     none                              an events file (JSON lines): one line for every file the page writes
                                               (post_event), so whoever watches it sees a new save or comment at once

THE INBOX (format: docs/TOOLKIT_MAP.md "The Map's inbox") is a drop folder: one inside a git checkout is refused
(nothing is written into a repository from a page). Its subfolders:
  saved/     seyda_neen_to_balmora.awpoint  Save as .awpoint: every save its own file, never overwritten, named from its
             index.txt                      title (the typed one, else the places at its two ends) and listed in the
                                            folder's index (tools/waypoint_index.py); a changed path is a new file
                                            (NAME_2 ...) whose line replaces the old one's, the same path again writes
                                            nothing
             checks.txt                     the route checks list (tools/route_checks.py), written again after every
                                            save and commit: each route VERIFIED only by a passed walk in
             walks.txt                      walks.txt, which the playtest that walks the routes writes
  examples/  FROM-to-TO.awpoint             Save as an example: a route between two named places, for the library
  paths/     path-YYYYMMDD-HHMMSS.awpoint   Commit path: a path as drawn, with whatever was given (no title, a note about
                                            the whole path word for word, notes on some points, or nothing); its head
                                            says "# state: unfinished"
  comments/  comment-YYYYMMDD-HHMMSS.json   a comment on a spot, a marker or a layer's item (aw-map-comment-1)
  places/    ENTRY-YYYYMMDD-HHMMSS.json     Mark spot for an entry (aw-map-place-1, tools/map_issues.py)
An item is finished when ITEM.done.json (aw-map-inbox-done-1: what became of it) lies beside it; until then the Map
shows it as waiting for the coordinator. A file of the same name is moved into its folder's history/ first, never
removed; the server never removes an inbox file.

THE ROUTES
  GET  /game-map/index.json, /game-map/maps/ID/...       the map's files, read only
  GET  /map-paths/state.json                              the folders, the limits, whether this browser may write (and
                                                          then its token), the route check's builds
  GET  /map-paths/list.json, /map-paths/file/NAME.awpoint the saved paths (the inbox's saved/, by its index), every one,
                                                          each with its route check (verified or not, what to look at)
  POST /map-paths/save {path, from, to, passes}           Save as .awpoint: into saved/ and its index (save_route)
  GET  /map-library/list.json                             the library's routes with their status (waypoint_presets)
  GET  /map-inbox/list.json                               the inbox's items, waiting or finished
  POST /map-inbox/example {start, end, awpoint}           Save as an example
  POST /map-inbox/path {awpoint, note}                    Commit path
  POST /map-inbox/comment {kind, about, global_xyz, note} a comment
  POST /map-inbox/place {entry, global_xyz, ...}          Mark spot for an entry (tools/map_issues.py proposal)
  GET  /map-runs/list.json, /map-runs/RUN/trail.json
  POST /map-route/check {run, mode, points, swim}         Validate / Plan (--map-route-image ...)
  GET  /map-issues/issues.json                            the Issues layer (tools/map_issues.py issues, from the
                                                          register itself, made again when the register changes)
  GET  /map-issues/find.json?q=WORDS                      entries by id or title, for Mark spot
Every write is taken only as JSON from a page of this server itself (toolkit_serve.page_write_refusal), from a
browser that may write (this machine, or one the Dev Tracker's access lets write), with the token GET
/map-paths/state.json gives it.
"""
import argparse
import datetime
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / 'tools') not in sys.path:
    sys.path.insert(0, str(ROOT / 'tools'))
import map_paths  # noqa: E402
import route_checks  # noqa: E402
import waypoint_index  # noqa: E402

GAME_MAP_TYPES = {'.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png',
                  '.f32': 'application/octet-stream', '.u16': 'application/octet-stream'}
PATH_POST_MAX = 1 << 20          # one path's save (4096 points with their notes fit)
WARNINGS_MAX = 20                # crossing warnings written into a saved path's head (and one "and N more")
CHECK_POST_MAX = 64 * 1024       # a route check's request
PLACE_POST_MAX = 16 * 1024       # a place proposal
COMMENT_POST_MAX = 32 * 1024     # a comment
INBOX = ('saved', 'examples', 'paths', 'comments', 'places')
EVENT_SOURCE = 'toolkit-map'
PASSES_MAX = 12                      # the places a saved path's description names at most
COMMENT_FORMAT = 'aw-map-comment-1'
DONE_FORMAT = 'aw-map-inbox-done-1'
COMMENT_KINDS = ('spot', 'marker', 'place', 'transport', 'aw', 'issue', 'path', 'door', 'cell')
NOTE_MAX = 4000
INBOX_LIST_MAX = 500
RUN_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$')
PATH_PART = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$')
# A part of a /game-map/ path: a tile or height file west or south of the origin is named with a minus ("-1_0.webp",
# heights/-3_-2.f32); "." and ".." stay refused.
GAME_MAP_PART = re.compile(r'^-?[A-Za-z0-9][A-Za-z0-9._-]{0,127}$')
TRAIL_MAX = 16 << 20
ROUTE_TIMEOUT = 300
DOCKER_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$')
DOCKER_IMAGE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._/:@-]{0,254}$')
SETTINGS_KEY = 'map'
FOLDERS = ('game_map', 'inbox', 'library', 'runs')
FILES = ('notify',)                  # settings that name a file, not a folder
SETTINGS = FOLDERS + FILES
DROP = ('inbox',)                    # never inside a git checkout
LIBRARY = ROOT / 'tests' / 'macros' / 'waypoints'
SETTINGS_MAX = 64 * 1024
FIND_MAX = 20


def inside_git(folder):
    """The checkout FOLDER lies in (a folder holding .git among it and its parents), else None."""
    p = Path(folder).expanduser().resolve()
    for c in (p, *p.parents):
        if (c / '.git').exists():
            return c
    return None


def utc_stamp():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')


def file_stamp():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d-%H%M%S')


def free_name(folder, stem, ext):
    """STEM.EXT in FOLDER, or STEM-2.EXT, STEM-3.EXT ... the first that is not there (an inbox item is never replaced)."""
    name, k = stem + ext, 1
    while (folder / name).exists():
        k += 1
        name = '%s-%d%s' % (stem, k, ext)
    return name


def check_comment(body, stamp):
    """A comment for the inbox (aw-map-comment-1), checked: {kind, about, global_xyz, cell, map, note}; the note kept
    word for word (1 to NOTE_MAX characters, line ends as given); a ValueError naming what is wrong otherwise."""
    if not isinstance(body, dict):
        raise ValueError('the body is {kind, about, global_xyz, note}')
    kind = body.get('kind') or 'spot'
    if kind not in COMMENT_KINDS:
        raise ValueError('kind is one of ' + ', '.join(COMMENT_KINDS))
    about = body.get('about') or ''
    if not isinstance(about, str) or len(about) > 200 or any(ord(c) < 32 for c in about):
        raise ValueError('about is what the comment is on: up to 200 characters on one line')
    note = body.get('note')
    if not isinstance(note, str) or not note.strip():
        raise ValueError('a comment has its text')
    if len(note) > NOTE_MAX:
        raise ValueError('a comment is at most %d characters' % NOTE_MAX)
    g = body.get('global_xyz')
    if not isinstance(g, list) or len(g) != 3 or not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                                                         for v in g):
        raise ValueError('global_xyz is [x, y, z], the spot in the game\'s global units')
    g = [map_paths._int(v) for v in g]
    the_map = body.get('map')
    if the_map is not None and (not isinstance(the_map, str) or not re.match(r'^[0-9a-f]{1,64}$', the_map)):
        raise ValueError('map is the id of the map it was made on')
    return {'format': COMMENT_FORMAT, 'kind': kind, 'about': about.strip(), 'global_xyz': g,
            'cell': map_paths.cell_of(g[0], g[1]), 'map': the_map, 'note': note, 'made': stamp,
            'drawn_by': map_paths.DRAWN_BY}


def check_done(doc, item):
    """The finishing record beside an inbox item (ITEM.done.json, aw-map-inbox-done-1) as the Map shows it, or None
    when it is not one: {finished, by, result, note}."""
    if not isinstance(doc, dict) or doc.get('format') != DONE_FORMAT or doc.get('item') != item:
        return None
    result = doc.get('result') if isinstance(doc.get('result'), dict) else {}
    return {'finished': str(doc.get('finished') or '')[:64], 'by': str(doc.get('by') or '')[:64],
            'result': {k: (v if isinstance(v, (int, float, bool)) or v is None else str(v)[:300])
                       for k, v in list(result.items())[:16]},
            'note': str(doc.get('note') or '')[:2000]}


def local_stamp():
    """The time now as local and UTC ('YYYY-MM-DD HH:MM +HHMM / YYYY-MM-DD HH:MM UTC')."""
    now = datetime.datetime.now().astimezone()
    off = now.utcoffset() or datetime.timedelta(0)
    mins = int(off.total_seconds() // 60)
    return '%s %s%02d%02d / %s UTC' % (now.strftime('%Y-%m-%d %H:%M'), '+' if mins >= 0 else '-', abs(mins) // 60,
                                       abs(mins) % 60, now.astimezone(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M'))


def event_line(what, path, about=None):
    """One event for the events file: {t, at, source, kind, text}, TEXT 'map inbox: WHAT PATH - ABOUT' (ABOUT the
    title or the note, on one line, cut to 200 characters)."""
    text = 'map inbox: %s %s' % (what, path)
    if about:
        about = ' '.join(str(about).split())
        text += ' - ' + (about if len(about) <= 200 else about[:199] + '...')
    return {'t': int(time.time()), 'at': local_stamp(), 'source': EVENT_SOURCE, 'kind': 'EVENT', 'text': text[:4000]}


def post_event(file, event):
    """EVENT appended to the events FILE as one JSON line; never raises (a save is kept whether or not its event is
    written): True when it was written. A last line cut off by a torn write is left on its own line."""
    try:
        line = json.dumps(event)
        clean = True
        try:
            with open(file, 'rb') as f:
                f.seek(0, 2)
                if f.tell():
                    f.seek(-1, 2)
                    clean = f.read(1) == b'\n'
        except OSError:
            pass
        with open(file, 'a', encoding='utf-8', newline='\n') as f:
            f.write(('' if clean else '\n') + line + '\n')
        return True
    except (OSError, TypeError, ValueError):
        return False


def revision_key(text):
    """What a saved path is, for "is this save the same path again": its parsed content (the engine's rules), without
    the rows that change on every save (when it was saved, the page's comment rows)."""
    got = map_paths.parse_awpoint(text)
    return json.dumps([got['name'], got['title'], got['note'], got['colour'], got['place'], got['followground'],
                       got['points'], got['notes'], got['nodes'], got['point_comments'], got['find']], sort_keys=True)


def end_name(value):
    """A place name the page sends for one end of a path (or one it passes), cleaned as an index field; '' for none."""
    if value is None:
        return ''
    if not isinstance(value, str) or len(value) > 200:
        raise ValueError('a place name is a short text')
    return waypoint_index.field('from', value)


def route_title(path, frm='', to=''):
    """A saved path's title: the one typed; else from the places at its two ends ("Seyda Neen to Balmora"; "Around
    Seyda Neen" when both ends are the same place; "From A" or "To B" with one); else the path's own name."""
    if path.get('title'):
        return path['title']
    if frm and to:
        title = 'Around %s' % frm if frm.casefold() == to.casefold() else '%s to %s' % (frm, to)
    elif frm or to:
        title = 'From %s' % frm if frm else 'To %s' % to
    else:
        title = path['name']
    return map_paths.clean_title(waypoint_index.field('title', title))


def route_description(path, passes=()):
    """A saved path's description for the index: its note, on one line, when it has one; else its length along the
    ground (X and Y, in game units, 8192 to a cell), its points and the places it passes in order."""
    if path.get('note'):
        return waypoint_index.field('description', path['note'])
    pts = [p['g'] for p in path['points']]
    units = sum(((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5 for a, b in zip(pts, pts[1:]))
    text = '%d game units (%.1f cells), %d point%s' % (round(units), units / map_paths.CELL, len(pts),
                                                        '' if len(pts) == 1 else 's')
    names = []
    for p in passes or ():
        n = end_name(p)
        if n and n not in names:
            names.append(n)
    if names:
        text += ', through ' + ', '.join(names[:PASSES_MAX])
    return waypoint_index.field('description', text)


def save_route(folder, title, text, frm='', to='', desc=''):
    """TEXT, a path's .awpoint titled TITLE, put into FOLDER and its index (tools/waypoint_index.py), nothing
    overwritten: (row, 'new' | 'revision' | 'unchanged'). The current line of that title (the newest no other line
    replaces) is the path saved before: when its file holds the same path (revision_key), nothing is written; else
    the file is a new one (the title's name, NAME_2, NAME_3 ... where taken) whose line replaces it."""
    rows = waypoint_index.read(folder)
    before = waypoint_index.find_title(rows, title)
    if before is not None:
        try:
            if revision_key((folder / before['file']).read_text(encoding='utf-8')) == revision_key(text):
                return before, 'unchanged'
        except (OSError, ValueError, UnicodeDecodeError):
            pass
    name = waypoint_index.free_file(folder, rows, title)
    with open(folder / name, 'x', encoding='utf-8', newline='\n') as f:
        f.write(text)
    row = waypoint_index.add(folder, name, title, frm, to, before['id'] if before else None, desc)
    return row, 'new' if before is None else 'revision'


def _move_aside(path):
    """An earlier file at PATH moved into its folder's history/ (named with the time), never removed."""
    if path.exists():
        history = path.parent / 'history'
        history.mkdir(parents=True, exist_ok=True)
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        os.replace(path, history / ('%s.%s%s' % (path.stem, stamp, path.suffix)))


def _write(path, text):
    part = path.with_name(path.name + '.%d.part' % os.getpid())
    part.write_text(text, encoding='utf-8', newline='\n')
    _move_aside(path)
    os.replace(part, path)


# ---- the settings ----
def default_settings():
    """The Toolkit's settings file (toolkit_serve.default_settings: ~/.amiwind-toolkit/settings.json)."""
    return Path.home() / '.amiwind-toolkit' / 'settings.json'


def default_folders(home=None):
    """The folders a server uses when neither its options nor the settings file name them."""
    base = Path(home or Path.home()) / '.amiwind-toolkit' / 'map'
    return {'game_map': None, 'inbox': base / 'inbox', 'library': LIBRARY if LIBRARY.is_dir() else None,
            'runs': None, 'notify': None}


def read_settings(path):
    try:
        p = Path(path)
        if p.stat().st_size > SETTINGS_MAX:
            return {}
        data = json.loads(p.read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}


def write_settings(values, settings=None):
    """The settings command: VALUES {folder name: full path} kept in the settings file's "map"; its other keys stay as
    they were, the file written whole or not at all. Returns (the file, the map settings now)."""
    path = Path(settings).expanduser() if settings else default_settings()
    data = {}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as e:
            raise ValueError('the settings file cannot be read, so it is left as it is: %s (%s)' % (path, e))
        if not isinstance(data, dict):
            raise ValueError('the settings file is not a JSON object, so it is left as it is: %s' % path)
    kept = dict(data.get(SETTINGS_KEY) or {}) if isinstance(data.get(SETTINGS_KEY), dict) else {}
    for name, folder in values.items():
        if name not in SETTINGS:
            raise ValueError('unknown map setting %s' % name)
        if folder in (None, ''):
            continue
        if folder == 'none':
            kept.pop(name, None)
            continue
        p = Path(folder).expanduser()
        if not p.is_absolute():
            raise ValueError('%s: give the full path (%s)' % (name, folder))
        if name in FILES:
            if p.is_dir() or not p.parent.is_dir():
                raise ValueError('%s: %s is a file in an existing folder (the events file, JSON lines)' % (name, p))
            kept[name] = str(p)
            continue
        if name == 'game_map' and not (p / 'index.json').is_file():
            raise ValueError('game_map: %s holds no index.json (the folder tools/game_map.py make wrote)' % p)
        if name in DROP and inside_git(p) is not None:
            raise ValueError('%s: %s lies inside the checkout %s; a drop folder is outside any checkout'
                             % (name, p, inside_git(p)))
        kept[name] = str(p)
    data[SETTINGS_KEY] = kept
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + '.%d.part' % os.getpid())
    part.write_text(json.dumps(data, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    os.replace(part, path)
    return path, kept


class Folders:
    """The Map's folders: the server's options (FIXED) win, then the settings file's "map" (read again at most every
    two seconds when the file changed), then the defaults."""

    def __init__(self, fixed=None, settings=None, defaults=None):
        self.fixed = {k: Path(v) for k, v in (fixed or {}).items() if v}
        self.settings = Path(settings) if settings else None
        self.defaults = default_folders() if defaults is None else defaults
        self.lock = threading.Lock()
        self.seen, self.looked, self.kept = None, None, {}

    def _kept(self):
        if self.settings is None:
            return {}
        with self.lock:
            now = time.monotonic()
            if self.looked is not None and now - self.looked < 2.0:
                return self.kept
            self.looked = now
            try:
                st = self.settings.stat()
                seen = (st.st_mtime_ns, st.st_size)
            except OSError:
                seen = None
            if seen != self.seen:
                self.seen = seen
                got = read_settings(self.settings).get(SETTINGS_KEY) if seen else None
                self.kept = {k: Path(v) for k, v in (got or {}).items() if k in SETTINGS and isinstance(v, str) and v}
            return self.kept

    def get(self, name):
        if name in self.fixed:
            return self.fixed[name]
        kept = self._kept()
        if name in kept:
            return kept[name]
        d = self.defaults.get(name)
        return Path(d) if d else None

    def where(self, name):
        return 'option' if name in self.fixed else 'settings' if name in self._kept() else \
            'default' if self.defaults.get(name) else None


class RouteChecker:
    """Runs tools/map_route_check.py in a throwaway container, one check at a time. The command is fixed when the
    server starts from the operator's options; a page only names a build run (checked) and sends points (checked by
    the script)."""

    def __init__(self, image, data, builds=None, volume=None, timeout=ROUTE_TIMEOUT, docker='docker', name='aw-maproute',
                 masters=None, runner=None):
        if not DOCKER_IMAGE.match(image or ''):
            raise ValueError('--map-route-image: not a Docker image name')
        if not DOCKER_NAME.match(name):
            raise ValueError('not a container name')
        if (builds is None) == (volume is None):
            raise ValueError('give --map-route-builds DIR or --map-route-volume VOLUME[:PATH]')
        self.image, self.data, self.docker, self.name, self.timeout = image, Path(data), docker, name, timeout
        self.builds = Path(builds) if builds is not None else None
        self.volume, self.vpath = None, ''
        if volume is not None:
            self.volume, _, path = volume.partition(':')
            self.vpath = path.strip('/')
            if not DOCKER_NAME.match(self.volume) or any(not PATH_PART.match(p) for p in self.vpath.split('/') if p):
                raise ValueError('--map-route-volume: VOLUME[:PATH], a volume name and a plain path inside it')
        for p in (ROOT, self.data) + ((self.builds,) if self.builds else ()):
            if ',' in str(Path(p).resolve()):
                raise ValueError('the repository, Data Files and builds paths must not contain a comma')
        if masters is not None:
            masters = ','.join(m.strip() for m in masters.split(',') if m.strip())
            if not re.match(r'^[A-Za-z0-9 ._,-]{1,200}$', masters):
                raise ValueError('--map-route-masters: a comma list of master names')
        self.masters = masters
        self.lock = threading.Lock()
        self.count = 0
        self.runner = runner or self._run

    def runs(self):
        """The build runs of --map-route-builds that hold a CHIM world (newest first); None for a volume (not
        listed: the page names the run)."""
        if self.builds is None:
            return None
        out = []
        try:
            for p in self.builds.iterdir():
                if p.is_dir() and RUN_NAME.match(p.name) and ((p / 'chim-world' / 'chim' / 'world.cwi').is_file() or
                                                              (p / 'chim' / 'world.cwi').is_file()):
                    out.append((p.stat().st_mtime, p.name))
        except OSError:
            return []
        return [n for _, n in sorted(out, reverse=True)]

    def command(self, run, count=True):
        if not RUN_NAME.match(run or ''):
            raise ValueError('a build run is named with A-Z a-z 0-9 . _ -')
        builds = ('type=bind,source=%s,target=/builds,readonly' % self.builds.resolve() if self.builds is not None
                  else 'type=volume,source=%s,target=/builds,readonly' % self.volume)
        world = '/builds/' + (self.vpath + '/' if self.vpath else '') + run
        if count:
            self.count += 1
        return [self.docker, 'run', '-i', '--rm', '--pull', 'never', '--network', 'none', '--read-only',
                '--name', '%s-%d' % (self.name, self.count),
                '--label', 'amiwind.job=mapdraw', '--label', 'amiwind.purpose=route-check',
                '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--user', '1000:1000',
                '--cpus', '4', '--memory', '4g',
                *(['-e', 'AMIWIND_MASTERS=' + self.masters] if self.masters else []),
                '--mount', 'type=bind,source=%s,target=/src,readonly' % ROOT,
                '--mount', 'type=bind,source=%s,target=/data,readonly' % self.data.resolve(),
                '--mount', builds,
                '-w', '/src', self.image, 'python3', '-I', '/src/tools/map_route_check.py',
                '--data-files', '/data', '--world', world, '--request', '-']

    def _run(self, command, text, timeout):
        try:
            out = subprocess.run(command, input=text, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            subprocess.run([self.docker, 'kill', command[command.index('--name') + 1]], capture_output=True,
                           timeout=30)
            return None, 'the check took longer than %d s and was stopped' % timeout
        except OSError as error:
            return None, 'the container could not be started (%s)' % error
        lines = [line for line in (out.stdout or '').splitlines() if line.startswith('{')]
        if lines:
            return lines[-1], None
        last = (out.stderr or out.stdout or '').strip().splitlines()[-1:]
        return None, 'the check failed: %s' % (last[0][:300] if last else 'exit %d' % out.returncode)

    def check(self, run, request):
        """(status, answer) of one check; 409 while another one runs."""
        if not self.lock.acquire(blocking=False):
            return 409, {'ok': False, 'error': 'a route check runs already: one at a time'}
        try:
            command = self.command(run)
            text, error = self.runner(command, json.dumps(request), self.timeout)
            if error:
                return 504 if 'longer' in error else 502, {'ok': False, 'error': error}
            try:
                answer = json.loads(text)
            except ValueError:
                return 502, {'ok': False, 'error': 'the check did not answer JSON'}
            answer['command'] = ' '.join(command)
            return 200, answer
        finally:
            self.lock.release()


class Register:
    """The bug register as the Map reads it (tools/map_issues.py over tools/bug_register.py): the Issues document and
    the entry ids, made again when one of the register's files changes. LOAD and ROOMS replace the register's reader
    and the room lists (tests)."""

    def __init__(self, load=None, rooms=None, files=None):
        self.load, self.rooms, self.files = load, rooms, files
        self.lock = threading.Lock()
        self.seen, self.doc, self.bugs = None, None, None

    def _files(self):
        if self.files is not None:
            return list(self.files)
        import bug_register as br
        return [br.DATA] + [Path(p) for p in br.archive_paths()]

    def _stamp(self):
        out = []
        for f in self._files():
            try:
                st = Path(f).stat()
                out.append((str(f), st.st_mtime_ns, st.st_size))
            except OSError:
                out.append((str(f), None, None))
        return tuple(out)

    def current(self):
        """(the register's entries, the Issues document)."""
        import map_issues
        with self.lock:
            stamp = self._stamp()
            if stamp != self.seen or self.doc is None:
                if self.rooms is None:                      # the repo's room lists, read once (about 3 s)
                    try:
                        from mwscript.rooms import room_table
                        self.rooms = room_table()
                    except (ImportError, OSError, ValueError):
                        self.rooms = {}
                bugs = self.load() if self.load else map_issues.br.load()
                self.doc = map_issues.issues(bugs, rooms=self.rooms)
                self.bugs, self.seen = bugs, stamp
            return self.bugs, self.doc


class MapService:
    """The Map page's routes (see the module's text). FOLDERS: a Folders; REFUSAL is toolkit_serve.page_write_refusal;
    MAY_WRITE(handler) says whether the browser may write; REGISTER a Register (None: the repository's own)."""

    def __init__(self, folders=None, route=None, refusal=None, may_write=None, register=None):
        self.folders = folders if folders is not None else Folders()
        self.route = route
        self.refusal, self.may_write = refusal, may_write
        self.register = register if register is not None else Register()
        self.token = secrets.token_urlsafe(24)
        self.lock = threading.Lock()
        self._objects = (None, None)
        self._checks = (None, None)

    def folder(self, name):
        return self.folders.get(name)

    def _checks_key(self, folder):
        """What the route checks of FOLDER are made from: its index, walks and route files and the map's objects."""
        try:
            files = sorted((f.name, f.stat().st_mtime_ns, f.stat().st_size) for f in folder.iterdir()
                           if f.suffix == '.awpoint' or f.name in (waypoint_index.INDEX, route_checks.WALKS))
        except OSError:
            return None
        objects = self.objects()
        return (str(folder), tuple(files), id(objects), len(objects))

    def route_checks(self, folder):
        """{id: the route check of that saved route (tools/route_checks.py route_rows)} of the saved folder, made again
        when its files or the map change; {} without a folder or an index that reads."""
        if folder is None or not folder.is_dir():
            return {}
        key = self._checks_key(folder)
        if key is None or self._checks[0] != key:
            try:
                rows, _ = route_checks.route_rows(folder, self.objects() or None)
            except (OSError, ValueError):
                rows = []
            self._checks = (key, {r['id']: r for r in rows})
        return self._checks[1]

    def write_checks(self, folder):
        """FOLDER/checks.txt written again (tools/route_checks.py): None when written, else what stopped it."""
        if folder is None or not folder.is_dir():
            return None
        try:
            route_checks.write(folder, self.objects() or None, utc_stamp())
        except (OSError, ValueError) as error:
            return str(error)
        return None

    # --- reading ---

    def objects(self):
        """The served game map's placed objects (map_paths.object_rows), read again when its objects file changes; []
        without a map or a map made without them."""
        gm = self.folder('game_map')
        try:
            index = json.loads((gm / 'index.json').read_text(encoding='utf-8'))
            f = gm / index['root'] / index['layers']['objects']
            key = (str(f), f.stat().st_mtime_ns, f.stat().st_size)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return []
        if self._objects[0] != key:
            try:
                rows = map_paths.object_rows(json.loads(f.read_text(encoding='utf-8')))
            except (OSError, ValueError):
                rows = []
            self._objects = (key, rows)
        return self._objects[1]

    def crossing_warnings(self, path):
        """One line for each leg of PATH (aw-map-path-1) that runs into a placed object of the served map
        (map_paths.crossings), at most WARNINGS_MAX and a last "and N more"."""
        objects = self.objects()
        if not objects:
            return []
        hits = map_paths.crossings([p['g'] for p in path['points']], objects)
        lines = [map_paths.crossing_text(h) for h in hits[:WARNINGS_MAX]]
        if len(hits) > WARNINGS_MAX:
            lines.append('and %d more' % (len(hits) - WARNINGS_MAX))
        return lines

    def map_id(self):
        gm = self.folder('game_map')
        try:
            return json.loads((gm / 'index.json').read_text(encoding='utf-8')).get('id') if gm else None
        except (OSError, ValueError, AttributeError, TypeError):
            return None

    def state(self, h):
        writer = bool(self.may_write(h)) if self.may_write else False
        doc = {'ok': True, 'map': self.map_id(), 'route_check': self.route is not None, 'writer': writer,
               'folders': {k: {'set': self.folder(k) is not None, 'from': self.folders.where(k)} for k in SETTINGS},
               'limits': {'points': map_paths.MAX_POINTS, 'notes': map_paths.MAX_NOTES, 'note': map_paths.MAX_NOTE,
                          'title': map_paths.MAX_TITLE, 'check_points': 64, 'free_note': NOTE_MAX,
                          'name': 39, 'line': map_paths.MAX_LINE, 'post': PATH_POST_MAX},
               'settings_command': 'python3 tools/map_serve.py settings --game-map /full/path/to/the/map'}
        if writer:
            doc['token'] = self.token
            doc['folders'] = {k: dict(v, path=str(self.folder(k)) if self.folder(k) else None)
                              for k, v in doc['folders'].items()}
        if self.route is not None:
            doc['builds'] = self.route.runs()
            doc['route_image'] = self.route.image
        else:
            doc['route_why'] = ('no route check: start the server with --map-route-image IMAGE --map-route-data DIR '
                                'and --map-route-builds DIR (or --map-route-volume VOLUME[:PATH])')
        return doc

    def get(self, h, parts, query=''):
        """GET /game-map/..., /map-paths/..., /map-runs/..., /map-route/..., /map-issues/..., /map-inbox/...,
        /map-library/...; False when PARTS is not ours."""
        if not parts or parts[0] not in ('game-map', 'map-paths', 'map-runs', 'map-route', 'map-issues', 'map-inbox',
                                         'map-library'):
            return False
        if parts[0] == 'game-map':
            gm = self.folder('game_map')
            if gm is None:
                h.send_json({'ok': False, 'error': 'no game map: the build\'s game-map folder, or tools/game_map.py make; '
                                                   'then python3 tools/map_serve.py settings --game-map DIR'}, 404)
                return True
            rest = parts[1:]
            if not rest or any(not GAME_MAP_PART.match(p) for p in rest) or Path(rest[-1]).suffix not in GAME_MAP_TYPES:
                h.send_json({'ok': False, 'error': 'unknown'}, 404)
                return True
            f = gm.joinpath(*rest)
            if not f.is_file():
                h.send_json({'ok': False, 'error': 'not in the map'}, 404)
                return True
            h.send_bytes(f.read_bytes(), GAME_MAP_TYPES[f.suffix])
            return True
        if parts in (['map-paths', 'state.json'], ['map-route', 'state.json']):
            h.send_json(self.state(h))
            return True
        if parts[0] == 'map-paths':
            inbox = self.folder('inbox')
            folder = inbox / 'saved' if inbox is not None else None
            if parts == ['map-paths', 'list.json']:
                checked = waypoint_index.check(folder) if folder is not None and folder.is_dir() else []
                listed, checks = self.list_paths(folder), self.route_checks(folder)
                for item in listed:
                    c = checks.get(item['id'])
                    item['check'] = None if c is None else {
                        'verified': c['verified'], 'in_game': c['in_game'], 'map_check': c['map_check'],
                        'look': c['look'][:40], 'under_deck': c['under_deck'], 'walkable': c['walkable'],
                        'steep': route_checks.steep_text(c['steep']), 'ends': c['ends']}
                h.send_json({'ok': True, 'folder': str(folder) if folder is not None and self.may_write and
                             self.may_write(h) else None, 'paths': listed, 'index_problems': checked[:20]})
                return True
            if len(parts) == 3 and parts[1] == 'file' and folder is not None:
                stem, _, ext = parts[2].rpartition('.')
                f = folder / parts[2]
                if map_paths.NAME.match(stem) and ext == 'awpoint' and f.is_file() and f.stat().st_size <= PATH_POST_MAX:
                    h.send_bytes(f.read_bytes(), 'text/plain; charset=utf-8')
                    return True
            h.send_json({'ok': False, 'error': 'unknown'}, 404)
            return True
        if parts[0] == 'map-runs':
            folder = self.folder('runs')
            if folder is None:
                h.send_json({'ok': False, 'error': 'no runs folder: python3 tools/map_serve.py settings --runs DIR'}, 404)
                return True
            if parts == ['map-runs', 'list.json']:
                h.send_json({'ok': True, 'runs': self.list_runs(folder)})
                return True
            if len(parts) == 3 and parts[2] == 'trail.json' and RUN_NAME.match(parts[1]):
                f = folder / parts[1] / 'trail.json'
                if f.is_file() and f.stat().st_size <= TRAIL_MAX:
                    h.send_bytes(f.read_bytes(), 'application/json')
                    return True
            h.send_json({'ok': False, 'error': 'unknown'}, 404)
            return True
        if parts[0] == 'map-issues':
            try:
                bugs, doc = self.register.current()
            except (OSError, ValueError, KeyError) as error:
                h.send_json({'ok': False, 'error': 'the register cannot be read: %s' % error}, 503)
                return True
            if parts == ['map-issues', 'issues.json']:
                h.send_json(doc)
                return True
            if parts == ['map-issues', 'find.json']:
                import map_issues
                words = (parse_qs(query).get('q') or [''])[0][:200]
                h.send_json({'ok': True, 'found': map_issues.find(bugs, words, FIND_MAX)})
                return True
            h.send_json({'ok': False, 'error': 'unknown'}, 404)
            return True
        if parts == ['map-inbox', 'list.json']:
            h.send_json(self.list_inbox())
            return True
        if parts == ['map-library', 'list.json']:
            h.send_json(self.list_library())
            return True
        h.send_json({'ok': False, 'error': 'unknown'}, 404)
        return True

    @staticmethod
    def list_paths(folder):
        """The saved paths (the inbox's saved/) by its index (tools/waypoint_index.py): [{id, file, title, from, to,
        replaces, replaced_by, description, points, saved, followground}], the newest line first, the full title from
        the index; then any .awpoint without a line (id None, its own TITLE); a file that does not read by the
        engine's rules is left out. ('index' says what the index's check found.)"""
        out = []
        if folder is None or not folder.is_dir():
            return out
        try:
            rows = waypoint_index.read(folder)
        except ValueError:
            rows = []
        by = {r['replaces']: r['id'] for r in rows if r['replaces']}
        listed = {r['file'] for r in rows}
        loose = sorted((f for f in folder.glob('*.awpoint') if f.name not in listed and map_paths.NAME.match(f.stem)),
                       key=lambda f: f.stat().st_mtime, reverse=True)
        items = [(r, folder / r['file']) for r in reversed(rows)] + [(None, f) for f in loose]
        for row, f in items[:INBOX_LIST_MAX]:
            try:
                if f.stat().st_size > PATH_POST_MAX:
                    continue
                got = map_paths.parse_awpoint(f.read_text(encoding='utf-8'))
            except (OSError, ValueError, UnicodeDecodeError):
                continue
            item = {'id': None, 'file': f.name, 'title': got['title'] or f.stem, 'from': '', 'to': '', 'replaces': '',
                    'replaced_by': None, 'description': '', 'name': got['name'] or f.stem,
                    'points': len(got['points']), 'saved': got['head'].get('saved'),
                    'followground': got['followground']}
            if row:
                item.update({k: row[k] for k in ('id', 'title', 'from', 'to', 'replaces', 'description')},
                            replaced_by=by.get(row['id']))
            out.append(item)
        return out

    @staticmethod
    def list_runs(folder):
        out = []
        try:
            for p in folder.iterdir():
                if p.is_dir() and RUN_NAME.match(p.name) and (p / 'trail.json').is_file():
                    out.append((p.stat().st_mtime, p.name))
        except OSError:
            return []
        rows = []
        for t, n in sorted(out, reverse=True)[:200]:
            passed = None
            try:
                doc = json.loads((folder / n / 'trail.json').read_text(encoding='utf-8'))
                r = doc.get('result')
                passed = r.get('passed') if isinstance(r, dict) else (r == 'passed' if isinstance(r, str) else None)
            except (OSError, ValueError, AttributeError):
                pass
            rows.append({'run': n, 'when': round(t), 'passed': passed})
        return rows

    @staticmethod
    def _done(folder, name):
        f = folder / (name.rsplit('.', 1)[0] + '.done.json')
        if not f.is_file():
            return None
        try:
            if f.stat().st_size > 64 * 1024:
                return None
            return check_done(json.loads(f.read_text(encoding='utf-8')), name)
        except (OSError, ValueError):
            return None

    def list_inbox(self):
        """{ok, folder set, items: [{kind, file, state waiting|finished, done, ...}]}: every item of the inbox's
        subfolders (the newest INBOX_LIST_MAX of each), with what the Map draws of it. A place proposal the register
        already holds counts as finished (the register's own place is the finished one)."""
        import map_issues
        inbox = self.folder('inbox')
        out = {'ok': True, 'set': inbox is not None, 'items': [], 'unreadable': []}
        if inbox is None or not inbox.is_dir():
            return out
        bugs = None
        for kind in INBOX:
            folder = inbox / kind
            if not folder.is_dir():
                continue
            ext = '.json' if kind in ('comments', 'places') else '.awpoint'
            files = sorted(f for f in folder.iterdir() if f.is_file() and f.suffix == ext and
                           not f.name.endswith('.done.json') and not f.name.endswith('.part'))
            for f in files[-INBOX_LIST_MAX:]:
                try:
                    if f.stat().st_size > PATH_POST_MAX:
                        raise ValueError('too large')
                    text = f.read_text(encoding='utf-8')
                    row = {'kind': kind, 'file': f.name, 'made': round(f.stat().st_mtime)}
                    if ext == '.awpoint':
                        got = map_paths.parse_awpoint(text)
                        if got['place'] != 'EXTERIOR':
                            raise ValueError('an interior path')
                        row.update({'title': got['title'], 'note': got['note'], 'head': got['head'],
                                    'points': got['points'], 'notes': got['notes'], 'nodes': got['nodes'],
                                    'colour': got['colour']})
                    elif kind == 'comments':
                        doc = json.loads(text)
                        if not isinstance(doc, dict) or doc.get('format') != COMMENT_FORMAT:
                            raise ValueError('not an aw-map-comment-1 file')
                        row.update({k: doc.get(k) for k in ('about', 'global_xyz', 'cell', 'note', 'made')})
                        row['comment_kind'] = doc.get('kind')
                    else:
                        doc = json.loads(text)
                        problem = map_issues.check(doc)
                        if problem:
                            raise ValueError(problem)
                        if bugs is None:
                            try:
                                bugs = self.register.current()[0]
                            except (OSError, ValueError, KeyError):
                                bugs = []
                        row.update({'entry': doc['entry'], 'global_xyz': doc['global_xyz'], 'marked': doc.get('marked'),
                                    'note': doc.get('note'), 'held': bool(map_issues.held(doc, bugs))})
                except (OSError, ValueError, UnicodeDecodeError, KeyError, TypeError) as error:
                    out['unreadable'].append({'kind': kind, 'file': f.name, 'error': str(error)[:200]})
                    continue
                done = self._done(folder, f.name)
                row['done'] = done
                row['state'] = 'finished' if done or row.get('held') else 'waiting'
                out['items'].append(row)
        return out

    def list_library(self):
        """{ok, folder set, status_from, routes: [{file, title, from, to, state, point, points, notes, nodes, error}]}
        of the waypoint library: each file read by the engine's rules; its status from the tries ledger by
        tools/waypoint_presets.py (verified, failed with its point, or drawn) when this checkout has it and the folder
        is its tests/macros/waypoints, else "drawn" with status_from saying why."""
        folder = self.folder('library')
        out = {'ok': True, 'set': folder is not None, 'routes': [], 'status_from': None}
        if folder is None or not folder.is_dir():
            return out
        status, why = {}, None
        root = folder.parents[2] if len(folder.parents) > 2 and folder.parts[-3:] == ('tests', 'macros', 'waypoints') \
            else None
        if root is None:
            why = 'the library folder is not a checkout\'s tests/macros/waypoints: every route shown as drawn'
        else:
            try:
                import waypoint_presets as wp
                files = wp.library(root)
                status = wp.status_of([f for f in files if not f['error']], wp.ledger_rows(root))
                why = 'tests/macros/tries.json, by tools/waypoint_presets.py'
            except ImportError:
                why = 'tools/waypoint_presets.py is not in this checkout: every route shown as drawn'
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
                why = 'the tries ledger could not be read (%s): every route shown as drawn' % str(error)[:200]
        out['status_from'] = why
        for f in sorted(folder.glob('*.awpoint'))[:1000]:
            row = {'file': f.name, 'title': None, 'from': None, 'to': None, 'state': 'drawn', 'point': None,
                   'points': [], 'notes': [], 'nodes': [], 'error': None}
            try:
                got = map_paths.parse_awpoint(f.read_text(encoding='utf-8'))
                if got['place'] != 'EXTERIOR':
                    raise ValueError('an interior route (not drawn on the world map)')
                row.update({'title': got['title'], 'from': got['head'].get('from'), 'to': got['head'].get('to'),
                            'points': got['points'], 'notes': got['notes'], 'nodes': got['nodes']})
            except (OSError, ValueError, UnicodeDecodeError) as error:
                row['error'] = str(error)[:200]
            s = status.get(f.name)
            if s:
                row['state'] = s.get('state', 'drawn')
                row['point'] = s.get('point')
                row['run'] = s.get('run')
                row['version'] = s.get('version')
            out['routes'].append(row)
        return out

    # --- writing ---

    def _body(self, h, most, what):
        """The POST's JSON body, or None after the refusal was answered."""
        try:
            length = int(h.headers.get('Content-Length') or -1)
        except ValueError:
            length = None
        refused = self.refusal(h.headers, h.server.server_address[0], length, what, most) if self.refusal else None
        if refused is None and not (self.may_write and self.may_write(h)):
            refused = 403, 'this browser may not write here (only this machine, or one the access lets write)'
        if refused is None and not secrets.compare_digest(h.headers.get('X-Map-Token') or '', self.token):
            refused = 403, 'the page is not this server\'s (reload it)'
        if refused:
            if length and 0 < length <= most:
                h.rfile.read(length)              # read and dropped: the answer reaches the page before the close
            h.send_json({'ok': False, 'error': refused[1]}, refused[0])
            return None
        try:
            return json.loads(h.rfile.read(length).decode('utf-8'))
        except (UnicodeDecodeError, ValueError):
            h.send_json({'ok': False, 'error': 'the body is not JSON'}, 400)
            return None

    def _drop(self, h, sub):
        """The inbox's subfolder SUB, made when missing, or None after a refusal was answered."""
        inbox = self.folder('inbox')
        if inbox is None:
            h.send_json({'ok': False, 'error': 'no inbox folder: python3 tools/map_serve.py settings --inbox DIR'}, 404)
            return None
        git = inside_git(inbox)
        if git is not None:
            h.send_json({'ok': False, 'error': 'the inbox folder %s lies inside the checkout %s: the inbox is outside '
                                               'any checkout' % (inbox, git)}, 409)
            return None
        return inbox / sub

    def post(self, h, parts):
        if parts == ['map-paths', 'save']:
            return self.save(h)
        if parts == ['map-route', 'check']:
            return self.check(h)
        if len(parts) == 2 and parts[0] == 'map-inbox':
            fn = {'example': self.example, 'place': self.propose, 'path': self.commit, 'comment': self.comment}
            if parts[1] in fn:
                return fn[parts[1]](h)
        return False

    def commit(self, h):
        """Commit path: the path as drawn, into the inbox's paths/ (map_paths.inbox_awpoint)."""
        body = self._body(h, PATH_POST_MAX, 'a committed path')
        if body is None:
            return True
        folder = self._drop(h, 'paths')
        if folder is None:
            return True
        try:
            if not isinstance(body, dict):
                raise ValueError('the body is {awpoint, note}')
            stem = 'path-' + file_stamp()
            with self.lock:
                folder.mkdir(parents=True, exist_ok=True)
                name = free_name(folder, stem, '.awpoint')
                name, text = map_paths.inbox_awpoint(body.get('awpoint') or '', body.get('note'), utc_stamp(),
                                                     name[:-len('.awpoint')])
                _write(folder / name, text)
        except ValueError as error:
            h.send_json({'ok': False, 'error': str(error)}, 400)
            return True
        got = map_paths.parse_awpoint(text)
        notified = self.event('committed path', folder / name, got['title'] or got['note'] or 'no title given')
        with self.lock:
            checks = self.write_checks(folder.parent / 'saved')
        h.send_json({'ok': True, 'file': 'paths/' + name, 'text': text, 'notified': notified, 'checks_problem': checks})
        return True

    def comment(self, h):
        body = self._body(h, COMMENT_POST_MAX, 'a comment')
        if body is None:
            return True
        folder = self._drop(h, 'comments')
        if folder is None:
            return True
        try:
            doc = check_comment(body, utc_stamp())
        except ValueError as error:
            h.send_json({'ok': False, 'error': str(error)}, 400)
            return True
        with self.lock:
            folder.mkdir(parents=True, exist_ok=True)
            name = free_name(folder, 'comment-' + file_stamp(), '.json')
            _write(folder / name, json.dumps(doc, indent=1) + '\n')
        notified = self.event('comment on %s' % (doc['about'] or doc['kind']), folder / name, doc['note'])
        h.send_json({'ok': True, 'file': 'comments/' + name, 'comment': doc, 'notified': notified})
        return True

    def event(self, what, path, about=None):
        """One line in the events file (the notify setting) for a file the page wrote: True when written, False when
        it could not be, None when no events file is set."""
        file = self.folder('notify')
        if file is None:
            return None
        return post_event(file, event_line(what, path, about))

    def save(self, h):
        """Save as .awpoint: the path into the inbox's saved/ and its index (save_route: a new file, a new one that
        replaces the path of the same title, or nothing when it is the same path again). The body: {path (aw-map-
        path-1), from, to (the places at its two ends, the page's nearest named places, or none), passes (the places
        it passes, in order)}; no title typed: one from its ends (route_title); no note: a description of its length
        and the places it passes (route_description)."""
        body = self._body(h, PATH_POST_MAX, 'a map path')
        if body is None:
            return True
        folder = self._drop(h, 'saved')
        if folder is None:
            return True
        try:
            if not isinstance(body, dict):
                raise ValueError('the body is {path, from, to, passes}')
            path = map_paths.check_path(body.get('path'))
            frm, to = end_name(body.get('from')), end_name(body.get('to'))
            passes = body.get('passes') or []
            if not isinstance(passes, list) or len(passes) > 200:
                raise ValueError('passes is a list of place names')
            path['title'] = title = route_title(path, frm, to)
            desc = route_description(path, passes)
            warnings = self.crossing_warnings(path)
            head = [map_paths.comment_line('saved: ' + utc_stamp()),
                    map_paths.comment_line('drawn by: ' + map_paths.DRAWN_BY)]
            head += [map_paths.comment_line('warning: ' + w) for w in warnings]
            text = map_paths.path_awpoint(path, head=head)
            with self.lock:
                folder.mkdir(parents=True, exist_ok=True)
                row, how = save_route(folder, title, text, frm, to, desc)
                checks = self.write_checks(folder)
        except ValueError as error:
            h.send_json({'ok': False, 'error': str(error)}, 400)
            return True
        notified = None
        if how != 'unchanged':
            what = 'saved path %s' % row['id'] if how == 'new' else 'saved path %s, replaces %s' % (row['id'],
                                                                                                 row['replaces'])
            if warnings:
                what += ', with %d crossing warning%s' % (len(warnings), '' if len(warnings) == 1 else 's')
            notified = self.event(what, folder / row['file'], row['title'])
        h.send_json({'ok': True, 'how': how, 'id': row['id'], 'file': 'saved/' + row['file'], 'title': row['title'],
                     'from': row['from'], 'to': row['to'], 'replaces': row['replaces'],
                     'description': row['description'], 'folder': str(folder), 'notified': notified,
                     'warnings': warnings, 'checks_problem': checks})
        return True

    def example(self, h):
        body = self._body(h, PATH_POST_MAX, 'an example route')
        if body is None:
            return True
        folder = self._drop(h, 'examples')
        if folder is None:
            return True
        try:
            if not isinstance(body, dict):
                raise ValueError('the body is {start, end, awpoint}')
            name, text = map_paths.example_awpoint(body.get('awpoint') or '', body.get('start'), body.get('end'),
                                                   utc_stamp())
        except ValueError as error:
            h.send_json({'ok': False, 'error': str(error)}, 400)
            return True
        with self.lock:
            folder.mkdir(parents=True, exist_ok=True)
            _write(folder / name, text)
        notified = self.event('example route', folder / name, map_paths.parse_awpoint(text)['title'])
        h.send_json({'ok': True, 'file': 'examples/' + name, 'text': text, 'notified': notified})
        return True

    def propose(self, h):
        import map_issues
        body = self._body(h, PLACE_POST_MAX, 'a place proposal')
        if body is None:
            return True
        folder = self._drop(h, 'places')
        if folder is None:
            return True
        try:
            bugs = self.register.current()[0]
        except (OSError, ValueError, KeyError) as error:
            h.send_json({'ok': False, 'error': 'the register cannot be read: %s' % error}, 503)
            return True
        try:
            doc = map_issues.proposal(body, {b['id'] for b in bugs})
        except ValueError as error:
            h.send_json({'ok': False, 'error': str(error)}, 400)
            return True
        with self.lock:
            folder.mkdir(parents=True, exist_ok=True)
            name = map_issues.proposal_name(doc)
            name = free_name(folder, name[:-len('.json')], '.json')
            _write(folder / name, json.dumps(doc, indent=1) + '\n')
        notified = self.event('place proposal for %s' % doc['entry'], folder / name, doc.get('note'))
        h.send_json({'ok': True, 'file': 'places/' + name, 'notified': notified,
                     'proposal': {'file': name, 'entry': doc['entry'], 'global_xyz': doc['global_xyz'],
                                  'marked': doc['marked']}})
        return True

    def check(self, h):
        if self.route is None:
            h.send_json({'ok': False, 'error': self.state(h)['route_why']}, 503)
            return True
        body = self._body(h, CHECK_POST_MAX, 'a route check')
        if body is None:
            return True
        if not isinstance(body, dict):
            h.send_json({'ok': False, 'error': 'the body is {run, mode, points}'}, 400)
            return True
        run = body.get('run')
        try:
            self.route.command(run, count=False)
        except ValueError as error:
            h.send_json({'ok': False, 'error': str(error)}, 400)
            return True
        runs = self.route.runs()
        if runs is not None and run not in runs:
            h.send_json({'ok': False, 'error': 'no build world named %s (a build run folder with a CHIM world)' % run},
                        404)
            return True
        request = {'mode': body.get('mode'), 'points': body.get('points'), 'swim': bool(body.get('swim'))}
        t0 = time.time()
        status, answer = self.route.check(run, request)
        answer.setdefault('seconds', round(time.time() - t0, 1))
        h.send_json(answer, status)
        return True


def main(argv=None):
    ap = argparse.ArgumentParser(description='The Map\'s folders in the Toolkit\'s settings file.')
    sub = ap.add_subparsers(dest='cmd', required=True)
    st = sub.add_parser('settings', help='keep the Map\'s folders in the settings file (a running server reads it)')
    for name in FOLDERS:
        st.add_argument('--' + name.replace('_', '-'), metavar='DIR', help='the %s folder, its full path ("none" '
                                                                           'forgets it)' % name.replace('_', ' '))
    st.add_argument('--notify', metavar='FILE', help='the events file: one JSON line for every file the Map page '
                                                     'writes, its full path ("none" forgets it)')
    st.add_argument('--settings', type=Path, metavar='FILE', help='the settings file (default '
                                                                  '~/.amiwind-toolkit/settings.json)')
    sh = sub.add_parser('show', help='the folders a server would use now')
    sh.add_argument('--settings', type=Path, metavar='FILE')
    a = ap.parse_args(argv)
    if a.cmd == 'settings':
        values = {n: getattr(a, n) for n in SETTINGS}
        try:
            path, kept = write_settings(values, a.settings)
        except ValueError as e:
            print('map settings: %s' % e, file=sys.stderr)
            return 1
        print('map settings: kept in %s (a running Toolkit reads them within seconds)' % path)
    folders = Folders(settings=(a.settings or default_settings()))
    for n in SETTINGS:
        print('  %-9s %s (%s)' % (n, folders.get(n) or '-', folders.where(n) or 'not set'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
