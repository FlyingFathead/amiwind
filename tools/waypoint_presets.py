#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""The waypoint library's routes and their status (DBG-READMAP-ROUTE-77; tests/macros/waypoints/README.md): which
route files a run walked to their end, which failed and where, and which were never run, read from the record every
run already leaves, the tries ledger (tests/macros/tries.json, written by tools/macro_library.py try), never from a
ledger of their own and never typed.

A route's status:
  drawn                  no try walked this file's bytes (a new file, or one edited since its last walk)
  verified               the newest try that walked these bytes walked every point, 1 to the last, to
                         "goto: done: reached" (its build, date and run named)
  failed at point N      the newest try that walked these bytes ended "goto: done: failed" at point N (a file's
                         FIND that failed: "failed at its FIND after point N"; one found counts as reached)
A try names a walk by the file's name, its bytes and their FNV-1a, as the engine's start line prints them, and the
SHA-256 of the bytes it walked (the run folder's copy, or the library's file when its bytes are the ones walked).
A file whose bytes changed after its run is drawn again: the status follows the bytes, not the name.

    python3 tools/waypoint_presets.py status              every route: its start, end, title, points and status
    python3 tools/waypoint_presets.py find FROM TO [--any]  the verified routes from FROM to TO (place names as the
                                                          file names and titles say them: "seyda neen", "Balmora");
                                                          --any adds the drawn and failed ones, marked not verified
    python3 tools/waypoint_presets.py walks RUN           the walks of waypoint files a run folder's console log holds
    python3 tools/waypoint_presets.py check               every file read as the game reads it (tools/awpoint.py), its
                                                          name FROM-to-TO.awpoint, its head comments; the README's index
                                                          as generated (tools/macro_library.py index write writes it)
"""
import argparse
import hashlib
import re
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import awpoint  # noqa: E402

FOLDER = 'tests/macros/waypoints'
README = FOLDER + '/README.md'
# a library file's name (docs/WAYPOINT_PATHS.md "Names and the index"): lower-case words of a-z 0-9 joined by _, at
# most the game disk's 30 characters with its .awpoint; after the places at its ends when it has no typed name,
# FROM_to_TO (seyda_neen_to_pelagiad), cut to fit
NAME_MAX = 30
FILE_NAME = re.compile(r'^[a-z0-9]+(?:_[a-z0-9]+)*\.awpoint$')
PLACES = re.compile(r'^(?P<from>[a-z0-9]+(?:_[a-z0-9]+)*?)_to_(?P<to>[a-z0-9]+(?:_[a-z0-9]+)*)\.awpoint$')
INDEX = 'index.txt'   # the route index beside the files (tools/waypoint_index.py writes it)
HEAD_ROWS = ('# from: ', '# to: ', '# drawn by: ')
# the engine's lines (engine/aga/src/aw_interact.c waypoint_command and finish)
START = re.compile(r'^goto: route "(?P<title>[^"]*)": (?P<count>\d+) points from waypoints/(?P<stem>[A-Za-z0-9_-]+)'
                   r'\.awpoint: points (?P<first>\d+) to (?P<last>\d+) of its (?P<total>\d+)(?P<rest>.*?); file '
                   r'(?P<bytes>\d+) bytes, fnv1a (?P<fnv>[0-9a-f]{8})\s*$')
DONE = re.compile(r'^goto: done: (?P<outcome>reached|failed)\b')
FAILED_AT = re.compile(r'\bfrom (?P<point>\d+) or resume walks on from there\b')
# the FIND after the last point (aw_interact.c finish and wp_find_go): its own line, and a failed one's done words
FIND_FOUND = re.compile(r'^goto: find: found: ')
FIND_FAILED = re.compile(r'^goto: find: (?:FAILED|REFUSED): ')
FIND_AGAIN = re.compile(r'\bits points all reached: resume walks the FIND again\b')
OUTCOMES = ('reached', 'failed', 'partial')
# the done line's parts (aw_interact.c finish: "goto: done: OUTCOME: LABEL DETAIL; at PLACE; KIND; route ROUTE"; the
# detail never holds "; at ", the place no ";")
DONE_PARTS = re.compile(r'^goto: done: (?P<said>.*?); at (?P<place>[^;]*); (?P<kind>[^;]*); route (?P<route>.*)$')
ASSISTED_KINDS = ('teleport-assisted', 'debug-assisted')     # run_kind: a teleport, or dbg levitate's own flight
ASSISTED_LANE = ', in the assisted lane ('                   # lane_words
STUCK_TP = 'after a STUCK (dbg stucktest)'                   # a STUCK that took the teleport, in the detail
# a teleport's own lines (aw_scene.c, aw_tpplaces.c) and a command typed at the console ("]" and its words) or a
# batch's step, printed between a walk's start line and its done line: the walk was not the player's alone
WALK_TELEPORT = re.compile(r'^(?:Debug teleport: |Teleport to the map marker: |dbg tp id: at |dbg tp: the load has '
                           r'arrived; )')
WALK_TYPED = re.compile(r'^\](?P<text>.+)$')
WALK_STEP = re.compile(r'^batch \S+ step \d+/\d+ (?:completed|passed)(?: in [0-9.]+ s)?: (?P<text>.*)$')


def window_why(lines):
    """[why] of the console LINES printed inside a walk (between its start line and its done line) that stood in for
    the player: a teleport's own line, or a typed command or batch step that tools/macro_library.py counts as a
    shortcut (BYPASSES); [] when none did."""
    out, steps = [], []
    for line in lines:
        if WALK_TELEPORT.match(line):
            out.append('a teleport inside the walk (%s)' % line.strip()[:120])
            continue
        m = WALK_TYPED.match(line) or WALK_STEP.match(line)
        if m:
            steps.append(m.group('text').strip())
    if steps:
        ml = _macro_library()
        for text, found in zip(steps, ml.line_shortcuts(steps)):
            hit = sorted(k for k in found if k in ml.BYPASSES)
            if hit:
                out.append('the step "%s" inside the walk (%s)' % (text[:80], ', '.join(hit)))
    return out


def done_why(line):
    """[why] of a walk's done LINE that says something stood in for the player: its kind (teleport-assisted,
    debug-assisted), the assisted lane, a STUCK's teleport; [] for a walk of the player's own (full gameplay, or
    waypoint-assisted: the route chosen by the file, walked by the player's keys)."""
    m = DONE_PARTS.match(line)
    if not m:
        return []
    out = []
    if m.group('kind').startswith(ASSISTED_KINDS):
        out.append('its done line says %s' % m.group('kind'))
    if ASSISTED_LANE in m.group('route'):
        out.append('walked in the assisted lane')
    if STUCK_TP in m.group('said'):
        out.append('a STUCK took the teleport')
    return out


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def place_words(text):
    """A place's name as a query compares it: lower case, words apart ("Fort-Moonmoth" = "fort moonmoth")."""
    return ' '.join(re.findall(r'[a-z0-9]+', str(text).lower()))


def _index():
    import waypoint_index   # the route index's one reader and writer (index.txt), shared with the Toolkit's map page
    return waypoint_index


def title_ends(title):
    """(from, to) as a title "FROM to TO[ using ...]" writes them, in their own case, or (None, None)."""
    m = re.match(r'^(?P<from>.+?) to (?P<to>.+?)(?: using | by | via | \(|$)', title or '')
    return (m.group('from').strip(), m.group('to').strip()) if m else (None, None)


def title_places(title):
    """(from, to) as a title "FROM to TO[ using ...| by ...| (...)]" says them, or (None, None)."""
    m = re.match(r'^(?P<from>.+?) to (?P<to>.+?)(?: using | by | via | \(|$)', title or '')
    return (place_words(m.group('from')), place_words(m.group('to'))) if m else (None, None)


def library(root):
    """[{name, rel, path, from, to, title, points, notes, bytes, fnv1a, sha256, error, head}] of every file in the
    folder, by name; error: the reader's or the name's refusal ('' none)."""
    out = []
    folder = Path(root) / FOLDER
    for p in sorted(folder.glob('*')) if folder.is_dir() else ():
        if p.name in ('README.md', INDEX) or not p.is_file():
            continue
        raw = p.read_bytes()
        r = {'name': p.name, 'rel': 'waypoints/' + p.name, 'path': p, 'from': '', 'to': '', 'title': '', 'points': 0,
             'notes': 0, 'bytes': len(raw), 'fnv1a': '%08x' % awpoint.fnv1a(raw), 'sha256': sha256(raw), 'error': '',
             'head': {}}
        m = PLACES.match(p.name)
        if p.suffix != awpoint.EXT:
            r['error'] = ('not a waypoint file (NAME%s; the README and the index are the folder\'s other files)'
                          % awpoint.EXT)
        elif not FILE_NAME.match(p.name) or len(p.name) > NAME_MAX or not awpoint.stem(p.name):
            r['error'] = ('a waypoint file of the library is named by lower-case words of a-z 0-9 joined by _, at most '
                          '%d characters with its %s (the game disk\'s names): FROM_to_TO, cut to fit, or a name '
                          'of its own' % (NAME_MAX, awpoint.EXT))
        else:
            if m:
                r['from'], r['to'] = place_words(m.group('from')), place_words(m.group('to'))
            try:
                w = awpoint.read(raw)
            except awpoint.AwpointError as err:
                r['error'] = str(err)
            else:
                r['title'], r['points'] = w.title, len(w.points)
                r['notes'] = sum(len(v) for v in w.notes.values())
                for line in raw.decode('latin-1').split('\n'):
                    for h in HEAD_ROWS:
                        if line.startswith(h) and h not in r['head']:
                            r['head'][h] = line[len(h):].strip()
                missing = [h.strip() for h in HEAD_ROWS if not r['head'].get(h)]
                if missing:
                    r['error'] = ('its head comments name the start, the end and who drew it (a role): %s missing'
                                  % ', '.join(missing))
                elif not raw.endswith(b'\n') or b'\r' in raw:
                    r['error'] = 'its lines end with LF only, the last one too (the bytes a session carries as they are)'
        out.append(r)
    return out


# ---- the walks a run holds ----

def walks(lines):
    """{(stem, bytes, fnv1a): {stem, bytes, fnv1a, points, outcome, point, walks}} of the waypoint walks in the console
    LINES, in order: a walk is its start line and the next done line. Points 1 to the last walked forward, each walk
    from where the last one ended or before it (a resume, from N), make it "reached" when the last walk reached its end;
    a last forward walk that failed makes it "failed" at the point it names; anything else (a part walked, a walk in
    reverse) is "partial" and decides no status. The file's FIND (find: found or failed, after its last point): a
    walk is reached only with it found; a FIND that failed makes the walk failed at the last point, its FIND again
    on resume (a walk of the FIND alone starts at that point). Each also keeps its last forward walk's done line
    (done) and that line's index in LINES (done_at: two walks may print the same done line), the place it ended at
    (place) and its kind, and why (every forward walk's done_why and window_why: what stood in for the player between
    its start line and its done line; [] none, the steps before the start line never counted)."""
    out, cur, find, window = {}, None, '', []
    for at, line in enumerate(lines):
        m = START.match(line)
        if m:
            key = (m.group('stem'), int(m.group('bytes')), m.group('fnv'))
            w = out.setdefault(key, {'stem': key[0], 'bytes': key[1], 'fnv1a': key[2], 'points': int(m.group('total')),
                                     'upto': 0, 'outcome': 'partial', 'point': None, 'walks': 0, 'done': '',
                                     'done_at': None, 'place': '', 'kind': '', 'why': []})
            w['walks'] += 1
            cur, find = (key, int(m.group('first')), int(m.group('last')), ', reverse' in m.group('rest')), ''
            window = []
            continue
        if cur and FIND_FOUND.match(line):
            find = 'found'
            continue
        if cur and FIND_FAILED.match(line):
            find = 'failed'
            continue
        d = DONE.match(line)
        if cur and not d:
            window.append(line)
            continue
        if d and cur:
            key, first, last, reverse = cur
            w, cur = out[key], None
            if reverse:
                continue   # a walk back decides nothing of the route as drawn
            forward = first <= w['upto'] + 1
            w.pop('find', None)
            parts = DONE_PARTS.match(line)
            w['done'], w['done_at'] = line.strip(), at
            w['place'], w['kind'] = (parts.group('place').strip(), parts.group('kind').strip()) if parts else ('', '')
            w['why'] += [y for y in done_why(line) + window_why(window) if y not in w['why']]
            if d.group('outcome') == 'reached':
                if forward:
                    w['upto'] = max(w['upto'], last)
                w['outcome'], w['point'] = ('reached' if w['upto'] >= w['points'] else 'partial'), None
                if find == 'found':
                    w['find'] = 'found'
            elif FIND_AGAIN.search(line):
                if forward:
                    w['upto'] = max(w['upto'], last)
                w['outcome'], w['point'], w['find'] = 'failed', last, 'failed'
            else:
                f = FAILED_AT.search(line)
                point = int(f.group('point')) if f else None
                if forward and point:
                    w['upto'] = max(w['upto'], point - 1)
                w['outcome'], w['point'] = 'failed', point
    return out


CONSOLE_LOGS = ('logs/console.log', 'awctl/console.log')   # a run's game console, the harness's copy first


def console_lines(run):
    """(the console log's path, its lines) of the finished run folder RUN, read-only; (None, []) when it has none."""
    for rel in CONSOLE_LOGS:
        p = Path(run) / rel
        if p.is_file():
            return p, p.read_text(encoding='latin-1', errors='replace').split('\n')
    return None, []


def run_walks(lines, run=None, root=None):
    """The walks of LINES as a try row's waypoints field: [{file, sha256, fnv1a, bytes, points, outcome, point,
    walks}], by file. The SHA-256 is of the bytes walked: a copy in the run folder RUN (the session's remote folder)
    whose bytes and FNV-1a are the start line's, else the library's file in ROOT when its are; '' when neither is."""
    out = []
    for (stem, size, fnv), w in sorted(walks(lines).items()):
        digest = ''
        cands = sorted(Path(run).rglob(stem + awpoint.EXT)) if run else []
        if root:
            cands.append(Path(root) / FOLDER / (stem + awpoint.EXT))
        for c in cands:
            try:
                raw = c.read_bytes()
            except OSError:
                continue
            if len(raw) == size and '%08x' % awpoint.fnv1a(raw) == fnv:
                digest = sha256(raw)
                break
        out.append({'file': 'waypoints/%s%s' % (stem, awpoint.EXT), 'sha256': digest, 'fnv1a': fnv, 'bytes': size,
                    'points': w['points'], 'outcome': w['outcome'], 'point': w['point'], 'walks': w['walks']})
        if w.get('find'):
            out[-1]['find'] = w['find']
    return out


# ---- the status, from the tries ledger ----

def _macro_library():
    import macro_library
    return macro_library


def ledger_rows(root):
    """The tries of the ledger that pass its check (tools/macro_library.py ledger: the schema and each row's seal)."""
    ml = _macro_library()
    lib = types.SimpleNamespace(root=Path(root), base=Path(root) / ml.LIBRARY, coverage=False)
    rows, _ = ml.ledger(lib)
    return rows


def status_of(files, rows):
    """{file name: {state, build, version, date, run, point, entry}} of FILES from the tries ROWS: the newest try (by
    version, date, time and the ledger's order) whose walk of the file has its bytes' SHA-256 and an end."""
    ml = _macro_library()
    out = {}
    for f in files:
        best = None
        for i, r in enumerate(rows):
            for w in r.get('waypoints') or ():
                if w['file'] != f['rel'] or not w['sha256'] or w['sha256'] != f['sha256'] or \
                        w['outcome'] not in ('reached', 'failed'):
                    continue
                k = ml.try_order(r, i)
                if best is None or k > best[0]:
                    best = (k, r, w)
        if best is None:
            out[f['name']] = {'state': 'drawn'}
            continue
        _, r, w = best
        out[f['name']] = {'state': 'verified' if w['outcome'] == 'reached' else 'failed', 'point': w['point'],
                          'find': w.get('find', ''),
                          'build': r['build'], 'version': r['version'], 'date': r['date'], 'run': r['run'],
                          'entry': r['entry']}
    return out


def status_words(s):
    if s['state'] == 'drawn':
        return 'drawn (never walked to an end in a recorded try)'
    run = '%s, %s, run %s (%s)' % (s['version'], s['date'], s['run'], s['entry'])
    if s['state'] == 'verified':
        return 'verified: %s' % run
    if s.get('find') == 'failed':
        return 'failed at its FIND after point %s: %s' % (s['point'] if s['point'] else '?', run)
    return 'failed at point %s: %s' % (s['point'] if s['point'] else '?', run)


def esc(text):
    return str(text).replace('|', '\\|').replace('\n', ' ')


# ---- the README, generated ----

ABOUT = r'''# Waypoint files: routes to walk

A waypoint file is a way meant to be walked: the points of a road, a path round an obstacle, the way through a
town. `dbg goto waypoint NAME` walks it point after point with the player's own movement (dbg goto's walk, the same
as `dbg goto route`), never a teleport. A route here that a recorded run walked to its end is a **preset**: the way
to take from one place to another when in doubt. Every file here ships in the game image (`awdbg/waypoints/`), with
the route index beside them. The format line by line, the commands, the index and what the walk prints:
[Waypoint paths](../../../docs/WAYPOINT_PATHS.md).

## The format

```
AWPOINT 1
TITLE Seyda Neen to Pelagiad using regular roads
# from: Seyda Neen, by the Balmora signpost
# to: Pelagiad, at the Balmora signpost west of the town
# drawn by: the map page (a role: the map page, a macro's points, a playtester)
EXTERIOR
FOLLOWGROUND on
-10768 -67728 243
NOTE requires swimming or Water Walking to get across here
-10640 -67792 216
```

Every line kind (`AWPOINT 1`, `TITLE`, `EXTERIOR` or `INTERIOR "MAP"`, `FOLLOWGROUND on`, the points, `NOTE`,
comments, the closing `FIND npc ...` or `FIND door ...`) and every refusal: [Waypoint
paths](../../../docs/WAYPOINT_PATHS.md#the-format-line-by-line).

## The library's files

- Named by lower-case words of a-z and 0-9 joined by `_`, at most 30 characters with `.awpoint` (the game disk's
  names): after the places at its ends, `FROM_to_TO.awpoint` (`seyda_neen_to_pelagiad.awpoint`), cut to fit, or a
  name of its own. The title holds the places in full. A second route between the same places, titled
  "FROM to TO (alternative N)", ends its name with `_N`, that same N (`balmora_to_balmora_2.awpoint`).
- The head comments name the start (`# from:`), the end (`# to:`) and who drew it (`# drawn by:`, a role, never a
  person's name). Coordinates only: no game data.
- Lines end with LF only. `python3 tools/waypoint_presets.py check` reads every file as the game reads it (the
  engine's reader and its host twin, tools/awpoint.py, are held to the same answers by tests/test_waypoint.py).
- Most routes here are public routes: paths drawn and saved on the Toolkit map, their points as saved, their titles
  and ends in the game's place names, their index descriptions generated from their points, and none of the words of
  whoever drew them (`# drawn by: the map page` and a `# public route:` line in the head). `tools/public_routes.py`
  makes them from a saved folder and checks them: [Public routes](../../../docs/TOOLKIT_MAP.md#public-routes).

## How a macro walks one

```
call quests/main/seg_waypoint seyda_neen_to_pelagiad "run path"
```

`quests/main/seg_waypoint FILE HOW` walks the file by `dbg goto waypoint FILE HOW`: `"run path"` the whole file,
`"run path to 88"` its first 88 points, `"run path from 89"` the rest; a point the walk does not reach is walked
again from that point (`resume`), a fight on the way first, never skipped and never a teleport. A walk the game
refuses before its first step stops the run: with nothing kept to resume, `resume` is the whole file from its first
point, its USE lines too. A session that runs a macro carries the waypoint files its macros name (`awpoint waypoints/NAME N`, tools/macro_library.py
session). At the console: `dbg goto waypoint ID|NAME|"TITLE" [walk|run] [path] [from N] [to M] [reverse]
[resume] [followground on]`, `dbg goto waypoint list [WORD ...] [N]` (the index, 20 routes a page; with words only
the routes that hold them), `dbg goto status`, `dbg goto stop`.

## Status: from the runs, never typed

A route's status comes from the tries ledger ([tests/macros/tries.json](../tries.json)), the record of every run
`tools/macro_library.py try` reads: **verified** when the newest try that walked this file's very bytes walked every
point to `goto: done: reached` (its build, date and run named; a file's FIND found counts as part of it), **failed at
point N** when it ended failed there (**failed at its FIND after point N** when only its FIND failed),
**drawn** when no try walked these bytes (a new file, or one edited since). `python3 tools/waypoint_presets.py find
FROM TO` prints the verified routes between two places; `--any` adds the others, marked not verified. The table below
is generated with the pages of the library (`tools/macro_library.py index write`); do not edit it.

## The routes
'''


def render_readme(root, rows, generated_line):
    """The README's text: the fixed part above and the routes' table from the files and ROWS (the tries)."""
    files = library(root)
    st = status_of([f for f in files if not f['error']], rows)
    try:
        ids = {r['file']: r['id'] for r in _index().read(Path(root) / FOLDER)}
    except ValueError:
        ids = {}   # the check names it (problems)
    out = [ABOUT.rstrip('\n'), '', generated_line, '',
           '| Id | Start | End | Title | Points | Status | The run behind it |',
           '| --- | --- | --- | --- | --- | --- | --- |']
    for f in files:
        if f['error']:
            out.append('| %s | %s | | | | refused: %s | |' % (ids.get(f['name'], ''), esc(f['name']), esc(f['error'])))
            continue
        s = st[f['name']]
        state = {'drawn': 'drawn', 'verified': 'verified', 'failed': 'failed at %spoint %s' % (
            'its FIND after ' if s.get('find') == 'failed' else '', s.get('point'))}[s['state']]
        behind = '' if s['state'] == 'drawn' else '%s, %s, run `%s` (`%s`)' % (s['version'], s['date'], s['run'],
                                                                              s['entry'])
        out.append('| %s | %s | %s | %s ([%s](%s)) | %d | %s | %s |' % (
            '`%s`' % ids[f['name']] if f['name'] in ids else '',
            esc(f['head'].get('# from: ', f['from'])), esc(f['head'].get('# to: ', f['to'])),
            esc(f['title'] or '(no title)'), f['name'], f['name'], f['points'], state, esc(behind)))
    if not files:
        out.append('| | (none yet) | | | | | |')
    # a long index gets its contents list as every long public page does (tools/doc_toc.py: 150 lines, 3 headings),
    # written here so the page stays the generated one
    import doc_toc
    return doc_toc.render('\n'.join(out) + '\n')


def problems(root):
    """The refusals of the folder's files (their names, their reading, their head comments) and of its route index
    (tools/waypoint_index.py check: every file its line, ids never reused, each line's fields)."""
    out = ['%s/%s: %s' % (FOLDER, f['name'], f['error']) for f in library(root) if f['error']]
    folder = Path(root) / FOLDER
    if folder.is_dir():
        out += ['%s/%s (tools/waypoint_presets.py add NAME writes a file\'s line)' % (FOLDER, p)
                for p in _index().check(folder)]
    return out


def add(root, name, replaces=None, description=None):
    """The index line of the library's file NAME, added to index.txt (tools/waypoint_index.py add): its title, the
    places at its ends (its title's FROM to TO, else its head comments), REPLACES (the id it revises) and DESCRIPTION
    (default: its head comments' start and end; never its count of points, which a corrected file changes while its
    index line stays). The row; ValueError when the file is refused or the index takes no line for it."""
    name = name if name.endswith(awpoint.EXT) else name + awpoint.EXT
    f = next((x for x in library(root) if x['name'] == name), None)
    if f is None:
        raise ValueError('%s: not a file of %s' % (name, FOLDER))
    if f['error']:
        raise ValueError('%s: %s' % (name, f['error']))
    frm, to = title_ends(f['title'])
    frm = frm or f['head'].get('# from: ', '').split(',')[0]
    to = to or f['head'].get('# to: ', '').split(',')[0]
    if description is None:
        description = 'from %s; to %s' % (f['head'].get('# from: ', ''), f['head'].get('# to: ', ''))
    return _index().add(Path(root) / FOLDER, name, f['title'], frm, to, replaces, description)


def readme_problems(root, rows):
    """The README as it stands against the one generated from the files and the tries ROWS: a missing, stale or hand
    edited index is refused (its "Generated from" line's version is not compared, as for the library's pages)."""
    ml = _macro_library()
    p = Path(root) / README
    want = render_readme(root, rows, ml._generated_line(Path(root), FOLDER, None))
    if not p.is_file():
        return ['%s is missing: run tools/macro_library.py index write' % README]
    cur = p.read_text(encoding='utf-8')
    if ml.index_body(cur) != ml.index_body(want) or not ml.GENERATED_HEAD.search(cur):
        return ['%s is stale or edited by hand: run tools/macro_library.py index write' % README]
    return []


def find(root, rows, start, end, any_state=False):
    """[(file, its status)] of the routes from START to END: by the file's name (FROM_to_TO) or its title's "FROM to
    TO"; the verified ones, and with ANY_STATE the others too."""
    a, b = place_words(start), place_words(end)
    files = [f for f in library(root) if not f['error']]
    st = status_of(files, rows)
    out = []
    for f in files:
        tf, tt = title_places(f['title'])
        if (a, b) not in ((f['from'], f['to']), (tf, tt)):
            continue
        if st[f['name']]['state'] == 'verified' or any_state:
            out.append((f, st[f['name']]))
    out.sort(key=lambda x: (x[1]['state'] != 'verified', x[0]['name']))
    return out


# ---- a try in a playtest ----

TRY_TIMEOUT = 1800   # seconds the session waits for the walk's one done line
DONE_WAIT = 'goto: done'   # the text of that line the session waits for (no point line holds it)
# THE DECLARED DEBUG HELP of a route walk (--assist; docs/WAYPOINT_PATHS.md "From a drawn route to a verified one"):
# a route walk tests the path, not the character, so it may start with these, each its words and the setup step that
# turns it on, after the start and before the walk's start line (never part of the walk). The session's head says so
# in one line (ASSIST_HEAD, the words, ASSIST_TAIL) and tools/route_walks.py walked reads it from there (run/script.txt):
# such a walk is recorded as walked with debug help, which verifies the path, never the play. The main quest's played
# runs never use it (no debug shortcut there).
ASSIST = (('god mode', 'dbg god on'),
          ('every attribute and skill 100', 'dbg maxstats'),
          ('fightallhostiles on', 'dbg fightallhostiles on'),
          ('smite on', 'dbg smite on'))
ASSIST_HEAD = '# walked with debug help: '
ASSIST_TAIL = ': it verifies the path, never the play'


def assist_head():
    """The session head's line that declares the debug help (ASSIST): ASSIST_HEAD, its words, ASSIST_TAIL."""
    return ASSIST_HEAD + ', '.join(w for w, _ in ASSIST) + ASSIST_TAIL


def assist_steps():
    """The setup steps of the debug help (ASSIST) after a comment line, each followed by a second's wait."""
    out = ['# the declared debug help (the head says it): setup steps before the walk, never part of it']
    for _, step in ASSIST:
        out += ['cmd ' + step, 'wait 1']
    return out


def declared_help(script):
    """The debug help words the session head of SCRIPT (a session's lines: its comment lines before its first step)
    declares (the ASSIST_HEAD line), or None when it declares none."""
    for raw in script:
        line = raw.strip()
        if line and not line.startswith('#'):
            break
        if line.startswith(ASSIST_HEAD.strip()):
            words = line[len(ASSIST_HEAD.strip()):].strip()
            if words.endswith(ASSIST_TAIL):
                words = words[:-len(ASSIST_TAIL)].strip()
            return words.replace(';', ',') or None
    return None


def try_session(root, name, start=None, saves=None, how='run', path=True, place=None, timeout=TRY_TIMEOUT,
                made_by='tools/waypoint_presets.py try', assist=False):
    """(the harness session that walks the waypoint file NAME once, its start map or None), for tools/engine_smoke.py
    --script: the file carried into the session's remote folder (awpoint waypoints/STEM N, as a macro session carries
    one), the trail on around the walk (dbg writemap on STEM), dbg goto waypoint STEM HOW [path], and the session
    waits for its one done line (goto: done, TIMEOUT seconds at most; MADE_BY names the command in the session's
    head: tools/route_walks.py batch writes one for each saved route). NAME: a file of the library (NAME or
    NAME.awpoint) or a path to one (a route the map page drew, before it is in the library). START: an entry's start
    form (tools/macro_library.py parse_start): map ID (the harness's --map), save NAME from ENTRY or save file NAME
    from ENTRY (SAVES: the saves folder a run of ENTRY kept), in-play; none: the harness's own start. The walk
    starts where the player stands: the start puts him at the route's first point or the walk refuses. PLACE (X Y
    Z, the debug HUD's global): after the start, dbg tp there, a setup step as a save's place is (a route's first
    point that no save stands at); the walk itself never teleports. ASSIST: the declared debug help (ASSIST, the
    head's first line says it; its setup steps after the start and the place, before the walk). ValueError when the
    file does not read or the start or the place cannot be used."""
    ml = _macro_library()
    root = Path(root)
    p = Path(name)
    if not p.is_file():
        p = root / FOLDER / (name if name.endswith(awpoint.EXT) else name + awpoint.EXT)
    if not p.is_file():
        raise ValueError('%s: no such waypoint file (a name in %s, or a path)' % (name, FOLDER))
    stem = awpoint.stem(p.name)
    if not stem:
        raise ValueError('%s: a waypoint file is named by 1 to %d of A-Z a-z 0-9 - _ and %s' % (p.name, awpoint.NAME_MAX,
                                                                                         awpoint.EXT))
    raw = p.read_bytes()
    try:
        w = awpoint.read(raw)
    except awpoint.AwpointError as err:
        raise ValueError('%s: %s (dbg goto waypoint refuses it whole)' % (p.name, err)) from None
    if how not in ('walk', 'run'):
        raise ValueError('--how walk or run, not %s' % how)
    if not isinstance(timeout, int) or isinstance(timeout, bool) or timeout < 1:
        raise ValueError('the wait for the done line is a whole number of seconds above 0, not %r' % (timeout,))
    try:
        body = raw.decode('ascii').split('\n')
    except UnicodeDecodeError:
        raise ValueError('%s: a byte over 127 (a comment\'s, the only place one reads): a session carries ASCII '
                         'lines' % p.name) from None
    if body and body[-1] == '':
        body.pop()
    start_map, load = None, []
    s = ml.parse_start(start) if start else {'kind': 'in-play'}
    if s['kind'] == 'title':
        raise ValueError('start: title: a walk needs a game in play (map ID, a save, or in-play)')
    if s['kind'] == 'map':
        start_map = s['map']
    if s['kind'] == 'save':
        if saves is None:
            raise ValueError('start: %s: name the saves folder a run of %s kept (--saves DIR)' % (start, s['from']))
        if s.get('file'):
            if not (Path(saves) / 'files' / (s['save'] + '.aws')).is_file():
                raise ValueError('start: %s: %s holds no files/%s.aws' % (start, saves, s['save']))
            load = ['mark', 'cmd dbg loadgame file %s' % s['save'], 'saw 300 Game restored', 'until loaded 300']
        else:
            load = ['mark', 'cmd aw_quickload %s 0' % ml.save_character(saves), 'saw 300 Game restored',
                    'until loaded 300']
    elif saves is not None:
        raise ValueError('start: %s is not a save: no saves folder goes with it' % (start or 'in-play'))
    if place is not None:
        try:
            xyz = [int(v) for v in place]
        except (TypeError, ValueError):
            xyz = []
        if len(xyz) != 3 or any(len(str(abs(v))) > awpoint.DIGITS for v in xyz):
            raise ValueError('place: X Y Z, three whole numbers of up to %d digits (the debug HUD\'s global), not '
                             '%s' % (awpoint.DIGITS, ' '.join(str(v) for v in place)))
        load = load + ['cmd dbg tp %d %d %d' % tuple(xyz), 'until loaded 120']
    out = ([assist_head()] if assist else []) + ['# a try of the waypoint file %s (%d points%s), generated by %s; do not edit: '
           'regenerate' % (p.name, len(w.points), ', "%s"' % w.title if w.title else '', made_by),
           '# its file into the remote folder\'s awdbg/waypoints/, then the walk as the console walks it'] + (
        ['# its start: %s, then dbg tp %d %d %d to the route\'s start: a setup step, not part of the walk, which '
         'never teleports' % (start or 'the harness\'s own', xyz[0], xyz[1], xyz[2])] if place is not None else []) + [
           'awpoint waypoints/%s %d' % (stem, len(body))] + body
    # the walk's done line waited for by the harness's own console wait (tools/engine_smoke.py: "mark", then "saw SECS
    # TEXT", the console from the mark): a session's top-level "waitfor" is the state wait "waitfor KEY SECS TEXT", and
    # "waitfor line ..." there stopped every session at the walk's start (the TEXT read as the seconds;
    # ROUTE-WALK-SESSION-WAITFOR-77); "waitfor line TEXT timeout S" is a step of a game batch, not of a session
    out += ['until loaded 180'] + load + (assist_steps() if assist else []) + [
        'cmd dbg writemap on %s' % stem,
        'mark',
        'cmd dbg goto waypoint %s %s%s' % (stem, how, ' path' if path else ''),
        'saw %d %s' % (timeout, DONE_WAIT),
        'cmd dbg writemap off']
    return '\n'.join(out) + '\n', start_map


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--root', default=str(HERE.parent), help='the tree (default: this one)')
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('status', help='every route with its status')
    f = sub.add_parser('find', help='the verified routes between two places')
    f.add_argument('start')
    f.add_argument('end')
    f.add_argument('--any', action='store_true', help='the drawn and failed ones too, marked not verified')
    w = sub.add_parser('walks', help='the waypoint walks of a run folder')
    w.add_argument('run')
    sub.add_parser('check', help='the files and the README index')
    i = sub.add_parser('add', help='a file\'s line in the route index (index.txt)')
    i.add_argument('file', help='a file of the library (NAME or NAME.awpoint)')
    i.add_argument('--replaces', help='the id of the route it revises')
    i.add_argument('--description', help='its line\'s description (default: its points, start and end)')
    t = sub.add_parser('try', help='a harness session that walks one file (tools/engine_smoke.py --script)')
    t.add_argument('file', help='a file of the library (NAME or NAME.awpoint) or a path to one')
    t.add_argument('--start', help='an entry\'s start form: map ID, save NAME from ENTRY, save file NAME from ENTRY, '
                                  'in-play (default: the harness\'s own start)')
    t.add_argument('--saves', help='the saves folder a run of the start\'s ENTRY kept (with a save start)')
    t.add_argument('--how', default='run', choices=('walk', 'run'))
    t.add_argument('--no-path', action='store_true', help='without the path grid (dbg goto\'s path word)')
    t.add_argument('--place', nargs=3, metavar=('X', 'Y', 'Z'),
                   help='after the start, dbg tp to this place at the route\'s start (the debug HUD\'s global): a '
                        'setup step, never part of the walk')
    t.add_argument('--assist', action='store_true',
                   help='with the declared debug help (%s): set up before the walk, said in the session\'s head; a '
                        'walk with it verifies the path, never the play' % ', '.join(w for w, _ in ASSIST))
    t.add_argument('--out', help='the session file to write (default: print it)')
    a = ap.parse_args(argv)
    root = Path(a.root)
    if a.cmd == 'add':
        try:
            row = add(root, a.file, a.replaces, a.description)
        except ValueError as err:
            print('add: %s' % err)
            return 1
        print('%s: %s is %s in %s/%s; then: python3 tools/macro_library.py index write' % (
            row['file'], row['title'], row['id'], FOLDER, INDEX))
        return 0
    if a.cmd == 'try':
        try:
            text, start_map = try_session(root, a.file, a.start, a.saves, a.how, not a.no_path, a.place,
                                          assist=a.assist)
        except (ValueError, _macro_library().MacroError) as err:
            print('try: %s' % err)
            return 1
        if not a.out:
            sys.stdout.write(text)
            return 0
        Path(a.out).write_text(text, encoding='ascii', newline='\n')
        print('wrote %s; run it: python3 tools/engine_smoke.py --script %s%s%s; read the walk: python3 '
              'tools/waypoint_presets.py walks RUN' % (a.out, a.out, ' --map %s' % start_map if start_map else '',
                                                       ' --saves-in %s' % a.saves if a.saves else ''))
        return 0
    if a.cmd == 'check':
        bad = problems(root) + readme_problems(root, ledger_rows(root))
        for line in bad:
            print(line)
        if not bad:
            print('%d waypoint files, the README index current' % len(library(root)))
        return 1 if bad else 0
    if a.cmd == 'walks':
        run = Path(a.run)
        log, lines = console_lines(run)
        if log is None:
            print('%s: no console log (%s)' % (run, ' or '.join(CONSOLE_LOGS)))
            return 1
        got = run_walks(lines, run, root)
        for x in got:
            print('%s: %s%s, %d walk(s); %d bytes, fnv1a %s, sha256 %s' % (
                x['file'], x['outcome'], ' at point %d' % x['point'] if x['point'] else '', x['walks'], x['bytes'],
                x['fnv1a'], x['sha256'] or '(no copy of the walked bytes found)'))
        if not got:
            print('no waypoint walk in %s' % logs[0])
        return 0
    rows = ledger_rows(root)
    if a.cmd == 'status':
        files = library(root)
        st = status_of([x for x in files if not x['error']], rows)
        for x in files:
            print('%s: %s' % (x['name'], 'refused: ' + x['error'] if x['error'] else '%s; "%s", %d points' % (
                status_words(st[x['name']]), x['title'] or '(no title)', x['points'])))
        return 0
    got = find(root, rows, a.start, a.end, a.any)
    for x, s in got:
        print('%s%s: "%s", %d points; %s' % (x['rel'], '' if s['state'] == 'verified' else ' (NOT VERIFIED)',
                                             x['title'] or '(no title)', x['points'], status_words(s)))
    if not got:
        print('no %sroute from %s to %s in %s%s' % ('' if a.any else 'verified ', a.start, a.end, FOLDER,
                                                    '' if a.any else ' (--any lists the drawn and failed ones too)'))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
