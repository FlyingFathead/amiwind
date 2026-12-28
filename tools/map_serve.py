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
                                            folder's index (tools/waypoint_index.py); a changed path (or its From
                                            or To alone) is a new file (NAME_2 ...) whose line replaces the old
                                            one's, the same path again writes nothing
             checks.txt                     the route checks list (tools/route_checks.py), written again after every
                                            save and commit: each route VERIFIED only by a passed walk in
             walks.txt                      walks.txt, which the playtest that walks the routes writes
             links.json                     the route network (aw-route-links-1), which the tool that joins the saved
                                            routes writes: its "overlay" rows are the Map's validation overlay, read
                                            as given (overlay_rows), never worked out again here or in the page
  examples/  FROM-to-TO.awpoint            Save as an example: a route between two named places, for the library
  paths/     path-YYYYMMDD-HHMMSS.awpoint   Commit path: a path as drawn, with whatever was given (no title, a note about
                                            the whole path word for word, notes on some points, or nothing); its head
                                            says "# state: unfinished"
  comments/  comment-YYYYMMDD-HHMMSS.json   a comment on a spot, a marker or a layer's item (aw-map-comment-1)
  places/    ENTRY-YYYYMMDD-HHMMSS.json     Mark spot for an entry (aw-map-place-1, tools/map_issues.py)
An item is finished when ITEM.done.json (aw-map-inbox-done-1: what became of it) lies beside it; until then the Map
shows it as waiting for the coordinator. A file of the same name is moved into its folder's history/ first, never
removed; the server never removes an inbox file. A drawn path retired from the map (Retire) is moved into its
folder's retired/ with its finishing record, under its own name (NAME-2 ... where taken), and a line in
retired/RETIRED.txt says when, who and why; a saved path's index keeps its line and gains a '# retired' one
(tools/waypoint_index.py). Put back moves it home again under its own name.

THE ROUTES
  GET  /game-map/index.json, /game-map/maps/ID/...       the map's files, read only
  GET  /map-paths/state.json                              the folders, the limits, whether this browser may write (and
                                                          then its token), the route check's builds
  GET  /map-paths/list.json, /map-paths/file/NAME.awpoint the saved paths (the inbox's saved/, by its index), every one,
                                                          each with its route check (verified or not, what to look at,
                                                          its newest walk: route_checks.walk_mark)
  GET  /map-paths/links.json                              the validation overlay: saved/links.json's "overlay" rows
                                                          (overlay_rows), its counts and what could not be drawn
  POST /map-paths/save {path, from, to, passes}           Save as .awpoint: into saved/ and its index (save_route)
  POST /map-paths/retire {kind, file, why}                Retire: a drawn path of saved/, paths/ or examples/ moved
                                                          into that folder's retired/ (retire), never removed
  POST /map-paths/put-back {kind, file}                   Put back: the retired path moved home again (put_back)
  GET  /map-library/list.json                             the library's routes with their status (waypoint_presets)
  GET  /map-inbox/list.json                               the inbox's items, waiting or finished
  POST /map-inbox/example {start, end, awpoint}           Save as an example
  POST /map-inbox/path {awpoint, note}                    Commit path
  POST /map-inbox/comment {kind, about, global_xyz, note} a comment
  POST /map-inbox/place {entry, global_xyz, ...}          Mark spot for an entry (tools/map_issues.py proposal)
  GET  /map-runs/list.json, /map-runs/RUN/trail.json
  POST /map-route/check {run, mode, points, swim, walker} Validate / Plan (--map-route-image ...); walker v2 or v1,
                                                          the planner's walker for Plan (ROUTE_WALKERS; v2 unnamed)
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
import route_switches  # noqa: E402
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
ROUTE_WALKERS = ('v2', 'v1')     # tools/walk_route.py WALKERS, its DEFAULT_WALKER first: the walkers a route check's
#   Plan asks for (map_route_check.py checks the name again; this server is not tied to the planner's imports)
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
# The validation overlay (GET /map-paths/links.json; the Map's "Validation" layer): the route network file in the
# inbox's saved/ folder, written by the tool that joins the saved routes, and the statuses its "overlay" rows carry
# (the page's colours: amiwind-toolkit/map-core.js OVERLAY_STATUS). A row is read as given, never worked out again.
LINKS_FILE = 'links.json'
LINKS_FORMAT = 'aw-route-links-1'
LINKS_MAX = 64 << 20
OVERLAY_STATUSES = ('drawn', 'alternate', 'generated', 'awaiting a walk', 'failed')
OVERLAY_POINTS_MAX = 8192
OVERLAY_ROWS_MAX = 20000
OVERLAY_TEXT = re.compile(r'[\x20-\x7e]{1,80}')     # fullmatch: a whole id, kind, verdict or queue name
OVERLAY_DROPPED_MAX = 20


def _overlay_point(p):
    return (isinstance(p, list) and len(p) == 3 and
            all(isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) <= 1e7 for v in p))


def overlay_row(row):
    """One row of a route network file's "overlay" (aw-route-links-1) as the page draws it: {status, kind, id, line,
    verdict, queue}, every value as the file gives it (verdict and queue None where it has none); or (None, why) for a
    row the page cannot draw. The page's twin: map-core.js overlayRow."""
    if not isinstance(row, dict):
        return None, 'not an object'
    if row.get('status') not in OVERLAY_STATUSES:
        return None, 'its status is none of ' + ', '.join(OVERLAY_STATUSES)
    for key in ('kind', 'id'):
        if not isinstance(row.get(key), str) or not OVERLAY_TEXT.fullmatch(row[key]):
            return None, 'its %s is not 1 to 80 printable characters' % key
    line = row.get('line')
    if not isinstance(line, list) or not 2 <= len(line) <= OVERLAY_POINTS_MAX or not all(map(_overlay_point, line)):
        return None, 'its line is not 2 to %d points of X Y Z' % OVERLAY_POINTS_MAX
    out = {'status': row['status'], 'kind': row['kind'], 'id': row['id'], 'line': line}
    for key in ('verdict', 'queue'):
        v = row.get(key)
        if v is not None and (not isinstance(v, str) or not OVERLAY_TEXT.fullmatch(v)):
            return None, 'its %s is not 1 to 80 printable characters' % key
        out[key] = v
    return out, None


def overlay_rows(doc):
    """The validation overlay of the route network file DOC (aw-route-links-1): (rows, dropped), the rows its "overlay"
    gives that the page can draw (overlay_row), in its order, and each one it cannot ({'row': its place, 'why'}).
    ValueError for a file that is no such network."""
    if not isinstance(doc, dict) or doc.get('format') != LINKS_FORMAT:
        raise ValueError('not a route network file (format %s)' % LINKS_FORMAT)
    given = doc.get('overlay')
    if not isinstance(given, list):
        raise ValueError('it has no "overlay" rows')
    if len(given) > OVERLAY_ROWS_MAX:
        raise ValueError('%d overlay rows, more than %d' % (len(given), OVERLAY_ROWS_MAX))
    rows, dropped = [], []
    for k, row in enumerate(given):
        got, why = overlay_row(row)
        if got is not None:
            rows.append(got)
        else:
            dropped.append({'row': k + 1, 'why': why})
    return rows, dropped


def overlay_answer(folder):
    """The answer of GET /map-paths/links.json for the saved/ folder FOLDER: {ok, file, format, counts (by status, of
    the rows drawn), overlay, dropped (the first OVERLAY_DROPPED_MAX), dropped_count, why}; ok False with why when the
    file is there but no route network; ok True, no rows and why when there is none yet."""
    f = folder / LINKS_FILE if folder is not None else None
    base = {'ok': True, 'file': 'saved/' + LINKS_FILE, 'format': LINKS_FORMAT, 'counts': {}, 'overlay': [],
            'dropped': [], 'dropped_count': 0, 'why': None}
    if f is None or not f.is_file():
        return dict(base, file=None, why='no saved/%s in the Map\'s inbox yet: the tool that joins the saved routes '
                                         'writes the route network there' % LINKS_FILE)
    try:
        if f.stat().st_size > LINKS_MAX:
            raise ValueError('larger than %d bytes' % LINKS_MAX)
        rows, dropped = overlay_rows(json.loads(f.read_text(encoding='utf-8')))
    except (OSError, ValueError) as error:
        return dict(base, ok=False, why='saved/%s: %s' % (LINKS_FILE, error))
    counts = {s: 0 for s in OVERLAY_STATUSES}
    for r in rows:
        counts[r['status']] += 1
    return dict(base, counts=counts, overlay=rows, dropped=dropped[:OVERLAY_DROPPED_MAX], dropped_count=len(dropped))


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


# ---- retired paths (MAP-PATH-PICK-AND-RETIRE-77): a drawn path taken off the map is moved into retired/ beside it,
# never removed or changed, with a line saying when, who and why; put back moves it home again ----
RETIRE_KINDS = ('saved', 'paths', 'examples')     # the inbox folders of drawn paths
RETIRED = waypoint_index.RETIRED                 # the subfolder of each
RETIRED_LOG = 'RETIRED.txt'                      # its record: one line per retire and per put back, the newest last
RETIRED_HEADER = '# retired v1: action, UTC, who, kind, file, moved to, id, why'
RETIRE_WHY_MAX = 200                             # characters of the reason at most
RETIRE_POST_MAX = 4096
RETIRE_FILE = re.compile(r'^[A-Za-z0-9_][A-Za-z0-9_.-]{0,79}\.awpoint$')
EXT, DONE_EXT = '.awpoint', '.done.json'          # a route file and its finishing record beside it (_done)


def free_pair(back, stem):
    """STEM, or STEM-2, STEM-3 ...: the first for which neither STEM.awpoint nor STEM.done.json is in BACK, so a move
    into it replaces nothing."""
    name, k = stem, 1
    while (back / (name + EXT)).exists() or (back / (name + DONE_EXT)).exists():
        k += 1
        name = '%s-%d' % (stem, k)
    return name


def retire_request(body, why_needed):
    """A retire or put-back body checked: (kind, file, why): KIND one of RETIRE_KINDS, FILE a route file's name
    (no folder), WHY the reason made one plain line (waypoint_index.ascii_text), needed when WHY_NEEDED; a ValueError
    naming what is wrong otherwise."""
    if not isinstance(body, dict):
        raise ValueError('the body is {kind, file, why}')
    kind, name = body.get('kind'), body.get('file')
    if kind not in RETIRE_KINDS:
        raise ValueError('kind is one of ' + ', '.join(RETIRE_KINDS))
    if not isinstance(name, str) or not RETIRE_FILE.match(name):
        raise ValueError('file is the name of a route file (.awpoint) in that folder')
    why = body.get('why')
    if why is not None and not isinstance(why, str):
        raise ValueError('why is a text')
    why = waypoint_index.ascii_text(why or '')
    if len(why) > RETIRE_WHY_MAX:
        raise ValueError('why is at most %d characters' % RETIRE_WHY_MAX)
    if why_needed and not why:
        raise ValueError('say why it is retired: the reason is kept with it')
    return kind, name, why


def retired_log(back):
    """{moved name: {action, at, who, kind, file, moved, id, why}} of BACK/RETIRED_LOG (a kind's retired/ folder), the
    newest line of each file moved there; {} for none."""
    try:
        text = (back / RETIRED_LOG).read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError):
        return {}
    out = {}
    for line in text.split('\n'):
        parts = line.split('\t')
        if len(parts) == 8 and parts[0] in ('retired', 'put back'):
            row = dict(zip(('action', 'at', 'who', 'kind', 'file', 'moved', 'id', 'why'), parts))
            out[row['moved']] = row
    return out


def log_retired(back, action, at, kind, name, moved, row_id, why):
    """One line of BACK/RETIRED_LOG (made with its header when missing): ACTION 'retired' or 'put back'."""
    path = back / RETIRED_LOG
    old = path.read_text(encoding='utf-8') if path.exists() else RETIRED_HEADER + '\n'
    line = '\t'.join(waypoint_index.ascii_text(v) for v in (action, at, map_paths.DRAWN_BY, kind, name, moved,
                                                            row_id or '-', why or '-'))
    part = path.with_name(path.name + '.%d.part' % os.getpid())        # its lines only grow: written whole, in place
    part.write_text(old + ('' if old.endswith('\n') else '\n') + line + '\n', encoding='utf-8', newline='\n')
    os.replace(part, path)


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
    """What a saved path is, for "is this save the same path again": its parsed content (the engine's rules) and its
    points' deck marks (a save that marks a point on a deck, its own line as drawn, is a new file) and the places
    picked for its fields (a file without any has the key it had before), without the rows that change on every save
    (when it was saved, the page's comment rows)."""
    got = map_paths.parse_awpoint(text)
    key = [got['name'], got['title'], got['note'], got['colour'], got['place'], got['followground'], got['points'],
           got['notes'], got['nodes'], got['point_comments'], got['find'], got['decks']]
    if got['places']:            # another place picked for a field is another path (MAP-SAVE-PICKED-PLACES-77)
        key.append(got['places'])
    return json.dumps(key, sort_keys=True)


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
    replaces) is the path saved before: when its file holds the same path (revision_key) and its line the same two
    ends (FRM and TO, which the file leaves out), nothing is written; else the file is a new one (the title's name,
    NAME_2, NAME_3 ... where taken) whose line replaces it, so a From or To changed alone is saved too. A retired
    route (waypoint_index.retired) is never the path saved before: a path of its title saved again is a new route."""
    rows = waypoint_index.read(folder)
    gone = waypoint_index.retired(folder)
    before = waypoint_index.find_title([r for r in rows if r['id'] not in gone], title)
    if before is not None and (before['from'], before['to']) == (waypoint_index.field('from', frm),
                                                                waypoint_index.field('to', to)):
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
        self._ground = (None, None)
        self._places = (None, None)
        self._checks = (None, None)
        self._links = (None, None)

    def folder(self, name):
        return self.folders.get(name)

    def overlay(self, folder):
        """overlay_answer for the saved/ folder FOLDER, read again only when its links.json changes."""
        f = folder / LINKS_FILE if folder is not None else None
        try:
            st = f.stat() if f is not None else None
            key = (str(f), st.st_mtime_ns, st.st_size) if st is not None else None
        except OSError:
            key = None
        with self.lock:
            if key is not None and self._links[0] == key:
                return self._links[1]
        got = overlay_answer(folder)
        if key is not None:
            with self.lock:
                self._links = (key, got)
        return got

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
                rows, _ = route_checks.route_rows(folder, self.objects() or None, ground=self.lava_ground())
            except (OSError, ValueError):
                rows = []
            self._checks = (key, {r['id']: r for r in rows})
        return self._checks[1]

    def write_checks(self, folder):
        """FOLDER/checks.txt written again (tools/route_checks.py): None when written, else what stopped it."""
        if folder is None or not folder.is_dir():
            return None
        try:
            route_checks.write(folder, self.objects() or None, utc_stamp(), ground=self.lava_ground())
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

    def lava_ground(self):
        """The served game map's lava rock ground (map_paths.LavaGround: information for the route checks, never a
        warning), read again when its squares file changes; None without a map or a map made without it."""
        gm = self.folder('game_map')
        try:
            index = json.loads((gm / 'index.json').read_text(encoding='utf-8'))
            root = gm / index['root']
            f = root / index['layers']['squares']
            key = (str(f), f.stat().st_mtime_ns, f.stat().st_size, index.get('id'))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return None
        if self._ground[0] != key:
            self._ground = (key, map_paths.lava_ground_of(index, root))
        return self._ground[1]

    def place_index(self):
        """The served game map's place index (map_paths.PlaceIndex: its place-index.json, else its place markers), read
        again when that file changes; None without a map."""
        gm = self.folder('game_map')
        try:
            index = json.loads((gm / 'index.json').read_text(encoding='utf-8'))
            root = gm / index['root']
            layer = index['layers'].get('place_index') or index['layers']['places']
            f = root / layer
            key = (str(f), f.stat().st_mtime_ns, f.stat().st_size, index.get('id'))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return None
        if self._places[0] != key:
            self._places = (key, map_paths.place_index_of(index, root))
        return self._places[1]

    def place_names(self, title, frm, to, places=None):
        """What a save says about its title's, from's and to's place names (map_paths.PlaceIndex lines: a name that is
        not the game's own spelling, or names no place; never a place picked from the page's suggestions, PLACES), at
        most WARNINGS_MAX; none without a map."""
        index = self.place_index()
        return index.lines(title or '', frm or '', to or '', places)[:WARNINGS_MAX] if index is not None else []

    def mark_decks(self, path, unmeasured=None):
        """PATH's follow-ground points on a deck of the served map marked with the deck and the Z of its walking
        surface there (map_paths.mark_decks: a point at the height under the deck, drawn before the map knew it, by
        the point before, the first one on the deck's main level), when PATH was drawn on the served map (or names
        none): the marks put, changed or taken off, [] otherwise. No point's own Z is changed; a point on an object
        whose walking surface the served map has not read is UNMEASURED, listed in UNMEASURED, given no height."""
        if path.get('map') not in (None, self.map_id()):
            return []
        return map_paths.mark_decks(path, self.objects(), unmeasured)

    def switch_uses(self, path):
        """The switches PATH must press on its way, put in for it (the maintainer's ask, 2026-12-26: a route through
        Ghostgate presses its button by itself; ROUTE-SWITCH-PRESS-77): every leg that passes a gate of the switch table
        (config/route-switches.json, read from the game's records) with no USE of its switch gets a USE of the switch on
        the side it comes from, before the leg's end point (route_switches.propose_uses); PATH's points changed in
        place. -> [{'point' (1-based), 'ref' (the switch), 'gate' (its reference), 'id' (the gate's record)}] of the
        ones put in; [] with no table."""
        try:
            table = route_switches.load()
        except ValueError:
            return []
        if not table.get('gates'):
            return []
        pts = [p['g'] for p in path['points']]
        uses = [list(p.get('uses') or []) for p in path['points']]
        found = route_switches.passes(pts, uses, table, path.get('find'))
        new = route_switches.propose_uses(pts, uses, table, path.get('find'))
        added = []
        for k, (old, now) in enumerate(zip(uses, new)):
            for u in now:
                if u in old:
                    continue
                gate = next((f for f in found if f['switch'] == u.get('ref') and not f['used'] and
                             ((len(pts) - 1 if f['end'] else f['leg'] + 1) == k)), None)
                added.append({'point': k + 1, 'ref': u.get('ref'), 'gate': gate['gate'] if gate else None,
                              'id': gate['id'] if gate else None})
            if now:
                path['points'][k]['uses'] = map_paths.clean_uses(now)
        return added

    def crossing_warnings(self, path):
        """One line for each leg of PATH (aw-map-path-1) that runs into a placed object of the served map
        (map_paths.crossings, each point at its walked height: a deck's Z from its mark, map_paths.walked_points), at
        most WARNINGS_MAX and a last "and N more"."""
        objects = self.objects()
        if not objects:
            return []
        hits = map_paths.crossings(map_paths.walked_points(path), objects)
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
            doc['walkers'] = list(ROUTE_WALKERS)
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
            if parts == ['map-paths', 'links.json']:
                h.send_json(self.overlay(folder))
                return True
            if parts == ['map-paths', 'list.json']:
                checked = waypoint_index.check(folder) if folder is not None and folder.is_dir() else []
                listed, checks = self.list_paths(folder), self.route_checks(folder)
                for item in listed:
                    c = checks.get(item['id'])
                    item['check'] = None if c is None else {
                        'verified': c['verified'], 'in_game': c['in_game'], 'map_check': c['map_check'],
                        'look': c['look'][:40], 'under_deck': c.get('under_deck') or [], 'walkable': c['walkable'],
                        'steep': route_checks.steep_text(c['steep']), 'ends': c['ends'], 'walk': c.get('walk_mark')}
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
        engine's rules is left out. A retired route (its file in retired/, waypoint_index.retired) is listed with
        retired {moved, at, why}, read from where it was moved; every other item has retired None. ('index' says what
        the index's check found.)"""
        out = []
        if folder is None or not folder.is_dir():
            return out
        try:
            rows = waypoint_index.read(folder)
        except ValueError:
            rows = []
        gone = waypoint_index.retired(folder)
        by = {r['replaces']: r['id'] for r in rows if r['replaces']}
        listed = {r['file'] for r in rows}
        loose = sorted((f for f in folder.glob('*.awpoint') if f.name not in listed and map_paths.NAME.match(f.stem)),
                       key=lambda f: f.stat().st_mtime, reverse=True)
        items = [(r, folder / (gone[r['id']]['moved'] if r['id'] in gone else r['file'])) for r in reversed(rows)]
        items += [(None, f) for f in loose]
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
                    'followground': got['followground'], 'retired': None}
            if row:
                item.update({k: row[k] for k in ('id', 'file', 'title', 'from', 'to', 'replaces', 'description')},
                            replaced_by=by.get(row['id']))
                if row['id'] in gone:
                    item['retired'] = {k: gone[row['id']][k] for k in ('moved', 'at', 'why')}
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
        # the drawn paths retired from paths/ and examples/ (their retired/RETIRED.txt), for Put back, and a saved
        # file retired without an index line; the saved paths of the index come with /map-paths/list.json
        out['retired'] = []
        for kind in RETIRE_KINDS:
            back = inbox / kind / RETIRED
            for r in retired_log(back).values():
                if r['action'] == 'retired' and (back / r['moved']).is_file() and (kind != 'saved' or r['id'] == '-'):
                    out['retired'].append({k: r[k] for k in ('kind', 'file', 'moved', 'at', 'why')})
        out['retired'].sort(key=lambda r: r['at'], reverse=True)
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
        if parts == ['map-paths', 'retire']:
            return self.retire(h)
        if parts == ['map-paths', 'put-back']:
            return self.put_back(h)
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

    def retire(self, h):
        """Retire (MAP-PATH-PICK-AND-RETIRE-77): a drawn path taken off the map. The body {kind (saved, paths or
        examples), file (its name in that folder), why (the reason, kept with it)}: the file, and its finishing record
        beside it, moved into the folder's retired/ (under its own name, or NAME-2 ... where that is taken), never
        removed or changed; a line in retired/RETIRED.txt (when, who, why) and, for a saved path, a '# retired' line
        in the folder's index (waypoint_index.note), whose own line stays (its id is never reused). Put back
        (put_back) moves it home again."""
        body = self._body(h, RETIRE_POST_MAX, 'a retire')
        if body is None:
            return True
        try:
            kind, name, why = retire_request(body, True)
        except ValueError as error:
            h.send_json({'ok': False, 'error': str(error)}, 400)
            return True
        folder = self._drop(h, kind)
        if folder is None:
            return True
        at, row, title = utc_stamp(), None, None
        with self.lock:
            if not (folder / name).is_file():
                h.send_json({'ok': False, 'error': '%s/%s is not there: retired already, or never saved' % (kind, name)},
                            404)
                return True
            if kind == 'saved':
                try:
                    row = next((r for r in waypoint_index.read(folder) if r['file'] == name), None)
                except ValueError as error:
                    h.send_json({'ok': False, 'error': 'the saved paths\' index does not read: %s' % error}, 409)
                    return True
            try:
                title = (row or {}).get('title') or map_paths.parse_awpoint(
                    (folder / name).read_text(encoding='utf-8'))['title']
            except (OSError, ValueError, UnicodeDecodeError):
                title = None
            back = folder / RETIRED
            back.mkdir(exist_ok=True)
            moved = free_pair(back, name[:-len(EXT)])
            os.replace(folder / name, back / (moved + EXT))
            done = folder / (name[:-len(EXT)] + DONE_EXT)
            if done.is_file():
                os.replace(done, back / (moved + DONE_EXT))
            if row:
                waypoint_index.note(folder, waypoint_index.RETIRED_MARK, row['id'], name, RETIRED + '/' + moved + EXT,
                                    at, map_paths.DRAWN_BY, why)
            log_retired(back, 'retired', at, kind, name, moved + EXT, row and row['id'], why)
            checks = self.write_checks(folder) if kind == 'saved' else None
        where = '%s/%s/%s' % (kind, RETIRED, moved + EXT)
        notified = self.event('retired path %s' % (row['id'] if row else kind + '/' + name), back / (moved + EXT), why)
        h.send_json({'ok': True, 'kind': kind, 'file': name, 'moved': where, 'id': row['id'] if row else None,
                     'title': title, 'at': at, 'why': why, 'notified': notified, 'checks_problem': checks})
        return True

    def put_back(self, h):
        """Put back (the undo of retire): the body {kind, file (the name it had in its folder)}: the newest retired
        file of that name moved home from retired/ under that name, its finishing record with it, a 'put back' line in
        retired/RETIRED.txt and, for a saved path, a '# put back' line in the index. Refused when nothing of that name
        is retired or a file of that name is in the folder again (nothing is moved then)."""
        body = self._body(h, RETIRE_POST_MAX, 'a put back')
        if body is None:
            return True
        try:
            kind, name, _ = retire_request(body, False)
        except ValueError as error:
            h.send_json({'ok': False, 'error': str(error)}, 400)
            return True
        folder = self._drop(h, kind)
        if folder is None:
            return True
        at, back, row = utc_stamp(), folder / RETIRED, None
        with self.lock:
            moved = None
            if kind == 'saved':
                try:
                    row = next((r for r in waypoint_index.read(folder) if r['file'] == name), None)
                except ValueError as error:
                    h.send_json({'ok': False, 'error': 'the saved paths\' index does not read: %s' % error}, 409)
                    return True
            if row:                     # a saved path of the index: its '# retired' line says where it went
                rec = waypoint_index.retired(folder).get(row['id'])
                rel = rec['moved'] if rec else ''
                if rel.startswith(RETIRED + '/') and RETIRE_FILE.match(rel[len(RETIRED) + 1:]):
                    moved = rel[len(RETIRED) + 1:]
            else:                       # any other: the newest retire of that name in RETIRED.txt
                log = [r for r in retired_log(back).values() if r['file'] == name and r['action'] == 'retired']
                if log and RETIRE_FILE.match(log[-1]['moved']):
                    moved = log[-1]['moved']
            if moved is None or not (back / moved).is_file():
                h.send_json({'ok': False, 'error': '%s/%s is not retired' % (kind, name)}, 404)
                return True
            if (folder / name).exists() or (folder / (name[:-len(EXT)] + DONE_EXT)).exists():
                h.send_json({'ok': False, 'error': '%s/%s is in the folder again: nothing was moved' % (kind, name)}, 409)
                return True
            os.replace(back / moved, folder / name)
            done = back / (moved[:-len(EXT)] + DONE_EXT)
            if done.is_file():
                os.replace(done, folder / (name[:-len(EXT)] + DONE_EXT))
            if row:
                waypoint_index.note(folder, waypoint_index.BACK_MARK, row['id'], name, at, map_paths.DRAWN_BY)
            log_retired(back, 'put back', at, kind, name, moved, row and row['id'], '')
            checks = self.write_checks(folder) if kind == 'saved' else None
        notified = self.event('put back path %s' % (row['id'] if row else kind + '/' + name), folder / name,
                              row['title'] if row else None)
        h.send_json({'ok': True, 'kind': kind, 'file': kind + '/' + name, 'id': row['id'] if row else None,
                     'at': at, 'notified': notified, 'checks_problem': checks})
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
        replaces the path of the same title, or nothing when it is the same path with the same ends again; the
        answer's from and to are the ends its index line holds, which the page compares with its own). The body:
        {path (aw-map-path-1), from, to (the places at its two ends, the page's nearest named places, or none),
        passes (the places it passes, in order)}; no title typed: one from its ends (route_title); no note: a
        description of its length and the places it passes (route_description). A typed title, from or to that is not
        the game's own spelling of a place, or names none, is said in the answer's "names", the file's '# place:' lines
        and the event line, never refused (place_names); a place picked from the page's suggestions for a field (the
        path's "places") is kept in the file's '# FIELD place:' rows and never said. A follow-ground point on a deck of
        the served map is saved as drawn, its own Z kept, with its '# deck:' line naming the deck and the Z of its
        walking surface there (mark_decks); the marks the save put, changed or took off are the answer's "decks"
        ([{point, z (its own, kept), walked, deck}]), which the page takes; the crossing check reads each point at its
        walked height. A first or last point far off the rest (map_paths.stray_ends) is said in a '# warning:' line
        and the answer's "strays", never refused."""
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
            # the places picked for its fields that its from and to (as sent) still hold: its '# FIELD place:' rows
            places = map_paths.clean_places(path.get('places'), {'from': frm, 'to': to})
            if places:
                path['places'] = places
            else:
                path.pop('places', None)
            names = self.place_names(path.get('title'), frm, to, places)       # the typed title, from and to
            path['title'] = title = route_title(path, frm, to)
            desc = route_description(path, passes)
            unmeasured = []
            decks = self.mark_decks(path, unmeasured)
            switched = self.switch_uses(path)        # a gate on the way: its switch pressed (USE) before it
            warnings = self.crossing_warnings(path)
            # a first or last point far off the rest (a stray end, MAP-DRAW-STRAY-FIRST-POINT-77): a warning line
            strays = [map_paths.stray_text(s) for s in map_paths.stray_ends(map_paths.walked_points(path))]
            head = [map_paths.comment_line('saved: ' + utc_stamp()),
                    map_paths.comment_line('drawn by: ' + map_paths.DRAWN_BY)]
            head += [map_paths.comment_line('warning: point %d is on %s, whose walking surface the map has not read: '
                                            'unmeasured, no height given' % (u['point'], u['deck']))
                     for u in unmeasured[:WARNINGS_MAX]]
            head += [map_paths.comment_line('switch: %s (ref %s) passed: its switch ref %s used before point %d, put in '
                                            'by the map' % (s['id'] or 'a gate', s['gate'] or '?', s['ref'], s['point']))
                     for s in switched]
            head += [map_paths.comment_line('warning: ' + w) for w in strays + warnings]
            head += [map_paths.comment_line('place: ' + n) for n in names]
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
            if strays:
                what += ', with %d stray end point%s to look at' % (len(strays), '' if len(strays) == 1 else 's')
            if warnings:
                what += ', with %d crossing warning%s' % (len(warnings), '' if len(warnings) == 1 else 's')
            if names:
                what += ', with %d place name%s to look at' % (len(names), '' if len(names) == 1 else 's')
            marked = sum(1 for d in decks if d['deck'])
            if marked:
                what += ', %d point%s marked on the deck under %s' % (marked, '' if marked == 1 else 's',
                                                                     'it' if marked == 1 else 'them')
            if switched:
                what += ', %d switch%s put in (USE)' % (len(switched), '' if len(switched) == 1 else 'es')
            notified = self.event(what, folder / row['file'], row['title'])
        h.send_json({'ok': True, 'how': how, 'id': row['id'], 'file': 'saved/' + row['file'], 'title': row['title'],
                     'from': row['from'], 'to': row['to'], 'replaces': row['replaces'],
                     'description': row['description'], 'folder': str(folder), 'notified': notified,
                     'warnings': warnings, 'strays': strays, 'names': names, 'checks_problem': checks, 'decks': decks,
                     'unmeasured': unmeasured, 'switches': switched})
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
        # a loop (its start and end one place) is saved with its warning line: said, never refused
        warnings = [map_paths.SAME_PLACE] if map_paths.same_place(body.get('start'), body.get('end')) else []
        h.send_json({'ok': True, 'file': 'examples/' + name, 'text': text, 'notified': notified, 'warnings': warnings})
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
            h.send_json({'ok': False, 'error': 'the body is {run, mode, points, swim, walker}'}, 400)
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
        walker = body.get('walker')
        if walker is not None and walker not in ROUTE_WALKERS:
            h.send_json({'ok': False, 'error': 'walker is %s' % ' or '.join(ROUTE_WALKERS)}, 400)
            return True
        request = {'mode': body.get('mode'), 'points': body.get('points'), 'swim': bool(body.get('swim'))}
        if walker is not None:
            request['walker'] = walker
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
