#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The saved routes of the Map's inbox, from drawn to checked to walked to verified (docs/WAYPOINT_PATHS.md "From a
drawn route to a verified one"; docs/TOOLKIT_MAP.md "The Map's inbox"). SAVED is the inbox's saved/ folder: its
.awpoint files, its index (tools/waypoint_index.py), the route checks list checks.txt and the walk records walks.txt
(tools/route_checks.py, their one reader and writer).

    python3 tools/route_walks.py batch SAVED --out DIR [--how run|walk] [--saves ENTRY=DIR ...] [--skip-verified]
                                       [--map MAP] [--assist]

one test-harness session for every route of the index that no other line replaces (tools/waypoint_presets.py
try_session: the file carried, the trail on, dbg goto waypoint STEM run path, the done line waited for), each with its
start, and DIR/walks-batch.txt, the list to launch them from. The start: a save another entry of the macro library
keeps (its newest passed try ended within SAVE_REACH of the route's first point; given with --saves ENTRY=DIR, the
saves folder a run of ENTRY kept), else the map of the town that holds the first point's cell (config/towns.json and
the town's owned_cells), or the debug start's map seyda when no town holds it, and the setup step dbg tp X Y Z at the
first point (its X Y, Z its height plus PLACE_RISE: the first floor at or below it, the floor under the point; the
height the Z of the deck in the point's '# deck:' line when it has one, else its own as drawn), said in the
session's head and never part of the walk. The head names the route's two ends as its index line has them, each
with the very place picked for it on the Map page when the file keeps one (its '# from place:' and '# to place:'
rows, map_paths.parse_awpoint places: its name and cell; MAP-SAVE-PICKED-PLACES-77), never a name looked up again.
A route whose file does not read as the game reads it, or that
is in a room, gets no session: the list names it and why, and the command exits 1. With --map MAP (a game map,
tools/game_map.py make) each start is checked on the map first, the start check below: a start under or over the
surface its first point is walked on by more than a step gets no session, refused with the numbers. With --assist
every session walks with the declared debug help (tools/waypoint_presets.py ASSIST: god mode, every attribute and
skill 100, dbg fightallhostiles on, dbg smite on): its head says so in one line, the '# walked with debug help: ...'
line, and its setup steps run after the start and before the walk's start line, never part of the walk. A walk run
that way is recorded as walked with debug help: it verifies the path, never the play.

    python3 tools/route_walks.py start FILE ... --map MAP

THE START CHECK alone, before any walk (map_paths.start_check): for each route file, the surface its first point is
walked on (a deck, bridge, dock or walkway under it, its walking surface read from its collision, at the Z its
'# deck:' line gives when it has one; else the land, or the water over it) and where the batch's start puts the
player (the dbg tp at the first point lands on the first floor at or below it: the land, a deck's levels, a solid
object's top); ok within a step (map_paths.STEP_UNITS, 34), else refused, with both heights and what they are. Exit 1
when one is refused.

    python3 tools/route_walks.py decks FILE --out COPY --map MAP

a copy of a route file with its follow-ground points on the decks, steps, stairs and cantons under them marked, as
the Map page's save marks them (map_paths.marked_text, mark_decks: a point at the height of the land or the water under
a deck is walked on the deck's level nearest the point before, the first point on its main level): a '# deck: KIND ref
N RECORD z Z' line after each such point, every point's own line kept byte for byte; then every bridge stretch (the
route's points on one bridge, map_paths.straight_bridges) written as one straight leg along its deck, from where the
route comes onto it to where it leaves it, at the deck's height, a '# bridge:' line before it, or kept as drawn with
the reason; then the walked copy's heights (map_paths.walked_heights): a point whose '# deck:' line names an object
whose walking surface this map has read gets that Z in its own line, X and Y as drawn, its drawn Z in a '# drawn z'
line after it, so the walk arrives on the deck's level and never on the land under it; every other point's own line
kept byte for byte. A point on an object whose walking surface the map has not read is said UNMEASURED and given no height
(exit 1); a map made before tools/game_map.py read the walking surfaces from the collision (map_paths.
SURFACE_TOOL_VERSION) is refused, for start and batch too. The file as drawn is never changed, and COPY is a new
file (never one that exists).

    python3 tools/route_walks.py walked SAVED RUN [RUN ...] [--build BUILD]

the walks the runs' console logs hold (tools/waypoint_presets.py walks), each matched to the route of SAVED whose file
it walked, appended to SAVED/walks.txt as one walk record each (route_checks.append_walks): passed (every point and
its FIND reached, nothing in the walk stood in for the player), failed at point N, or intervened (a teleport or
another debug step inside the walk: the setup before its start line never counts), with the bytes and FNV-1a the walk
printed and the place it ended at; a walk that stopped at a point of a bridge stretch (its file's '# bridge:' lines)
failed at that bridge, said first; a walk that failed with the player dead names what killed him, read from the same
console log (death_words: the killing blow, who, which attack or spell, the damage and over what time, his health
before it, and the hostiles attacking him then), never the bare death alone; a walk of a walked copy lists the points
whose Z came from the measured walking surface (its '# drawn z' lines and its bridges' straight legs). A walk whose
session (the run's script.txt) declares debug help in its head, or sets any up before the walk (session_help: a
setup step the macro checker counts as a shortcut, the start's teleport apart, or a fight played for the player), is
walked with debug help: its why names the help in the words route_checks.HELP_ITEM gives (passed: the path verified,
never the play), read from the session, never from a flag typed at read-back, and never cut. Then checks.txt and the
finishing records are written again.

    python3 tools/route_walks.py checked SAVED ID [--item KIND/FILE ...] [--note TEXT] [--by ROLE]
    python3 tools/route_walks.py checked SAVED --copy FILE --title TITLE [--from A] [--to B] [--replaces ID]
                                       [--description TEXT] [--item KIND/FILE ...] [--note TEXT] [--by ROLE]

a route checked on the map: its finishing record (ITEM.done.json, aw-map-inbox-done-1, route_checks.write_done) beside
its file in saved/, beside each route it replaces and beside each inbox ITEM it was checked from (examples/X.awpoint,
paths/path-....awpoint); with --copy the checked copy is first written into SAVED with its index line, in the same
step. Each record says whether the route is verified (route_checks.refresh_done keeps it so after every walk).

    python3 tools/route_walks.py done SAVED

the finishing records of SAVED's inbox brought up to date with the walk records (route_checks.write does it too, with
every checks.txt it writes).
"""
import argparse
import datetime
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import awpoint  # noqa: E402
import map_files  # noqa: E402
import map_paths  # noqa: E402
import route_checks  # noqa: E402
import waypoint_index  # noqa: E402
import waypoint_presets  # noqa: E402

ROOT = HERE.parent
CELL = 8192                     # original units to an exterior cell
# the walking and running pace of a new character in original units a second (docs/PLAYER_MOVEMENT.md, a new Nord male
# Barbarian: 46.9 and 98.4 AmiWind units a second, the world at a quarter); the expected time of a walk, never a limit
PACE = {'walk': 187.6, 'run': 393.6}
PACE_FROM = 'a new character (docs/PLAYER_MOVEMENT.md: walk 46.9, run 98.4 AmiWind units/s, x4 in original units)'
TIMEOUT_FACTOR = 4              # the session waits this many times the expected time for the done line ...
PLACE_RISE = 64                 # dbg tp X Y Z lands on the first floor at or below Z: the drawn height plus this
SAVE_REACH = 512                # a kept save stands at a route's first point within this many units of it (X Y)
DEFAULT_MAP = 'seyda'           # the debug start's map when no town holds the first point's cell
BATCH = 'walks-batch.txt'
BATCH_HEADER = '# route walks batch v1'
BATCH_COLUMNS = ('id', 'file', 'session', 'start', 'place', 'points', 'units', 'expected s', 'timeout s', 'harness')
SAVES_ROW = re.compile(r'^#% saves: *(?P<names>.+?)\s*$', re.M)
PLACE_GLOBAL = re.compile(r'\bExterior\b.*\bglobal (?P<x>-?\d+) (?P<y>-?\d+) (?P<z>-?\d+)')
PLACE_MAP = re.compile(r'^map (?P<map>\S+),')


utc_stamp = route_checks.utc_stamp


def route_units(points):
    """The length of POINTS along their legs, in original units (their own heights included)."""
    return sum(math.dist(a, b) for a, b in zip(points, points[1:]))


def cell_of(x, y):
    return math.floor(x / CELL), math.floor(y / CELL)


# ---- the start ----

def town_maps(root):
    """[(map, (x0, y0, x1, y1))] of the towns an image ships (config/towns.json: Seyda Neen and Balmora, and every town
    with shipped_since that is not withdrawn), each by the cells its config owns (owned_cells, inclusive)."""
    try:
        table = json.loads((Path(root) / 'config' / 'towns.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    out = []
    for i, row in enumerate(table.get('towns') or []):
        if not isinstance(row, dict) or row.get('withdrawn') or not (i < 2 or row.get('shipped_since')):
            continue
        try:
            cfg = json.loads((Path(root) / 'config' / row['config']).read_text(encoding='utf-8'))
            (ax, ay), (bx, by) = cfg['owned_cells']
        except (OSError, ValueError, KeyError, TypeError):
            continue
        name = (row.get('town') or {}).get('map') or (cfg.get('town') or {}).get('map') or row.get('id')
        if name:
            out.append((name, (min(ax, bx), min(ay, by), max(ax, bx), max(ay, by))))
    return out


def town_map(towns, x, y):
    """The map of the first town of TOWNS whose cells hold X Y, or None."""
    cx, cy = cell_of(x, y)
    return next((m for m, (x0, y0, x1, y1) in towns if x0 <= cx <= x1 and y0 <= cy <= y1), None)


def kept_saves(root, rows=None):
    """[{entry, save, start, place, global (x, y, z)}] of the saves the macro library's entries keep outdoors: an entry
    with a saves row, at the place its newest passed try of the tries ledger ended (its place field, Exterior, its
    global X Y Z). START is the entry's start form for it: "save file NAME from ENTRY" when the entry writes that
    named file (dbg savegame file NAME), else "save NAME from ENTRY" (its character's quicksave)."""
    import macro_library as ml
    base = Path(root) / ml.LIBRARY
    heads = {}
    for f in sorted(base.rglob('*.awdbg')) if base.is_dir() else ():
        text = f.read_text(encoding='latin-1')
        m = SAVES_ROW.search(text)
        if m:
            name = f.relative_to(base).as_posix()[:-len('.awdbg')]
            heads[name] = (m.group('names').split(), ml.named_save_files(text.split('\n')))
    if rows is None:
        rows = waypoint_presets.ledger_rows(root)
    newest = {}
    for i, r in enumerate(rows):
        if r.get('entry') in heads and r.get('result') == 'PASS' and PLACE_GLOBAL.search(str(r.get('place') or '')):
            k = ml.try_order(r, i)
            if r['entry'] not in newest or k > newest[r['entry']][0]:
                newest[r['entry']] = (k, r)
    out = []
    for entry, (_, r) in sorted(newest.items()):
        g = PLACE_GLOBAL.search(r['place'])
        names, files = heads[entry]
        for save in names:
            form = 'save file %s from %s' % (save, entry) if save.lower() in files else 'save %s from %s' % (save,
                                                                                                             entry)
            out.append({'entry': entry, 'save': save, 'start': form, 'place': r['place'],
                        'global': (int(g.group('x')), int(g.group('y')), int(g.group('z')))})
    return out


def route_start(first, towns, saves, given):
    """{start, place, saves, map, why} for a route whose first point is FIRST: a kept save of SAVES within SAVE_REACH
    of it whose entry GIVEN ({entry: saves folder}) names; else the town map (or DEFAULT_MAP) and the place step."""
    near = sorted((math.hypot(s['global'][0] - first[0], s['global'][1] - first[1]), s) for s in saves) \
        if saves else []
    near = [(d, s) for d, s in near]
    close = [(d, s) for d, s in near if d <= SAVE_REACH]
    for d, s in close:
        if s['entry'] in given:
            return {'start': s['start'], 'place': None, 'saves': given[s['entry']], 'map': None,
                    'stands': s['global'],
                    'why': 'the save %s stands %d units from the first point' % (s['save'], round(d))}
    m = town_map(towns, first[0], first[1])
    cx, cy = cell_of(first[0], first[1])
    why = ('the town map %s holds cell %d,%d' % (m, cx, cy) if m else
           'no town map holds cell %d,%d: map %s, the dbg tp loads the place' % (cx, cy, DEFAULT_MAP))
    if close:
        why += '; the save %s (%s) stands %d units from it: --saves %s=DIR starts from it' % (
            close[0][1]['save'], close[0][1]['entry'], round(close[0][0]), close[0][1]['entry'])
    elif near:
        why += '; the nearest kept save, %s (%s), is %d units away (over %d)' % (
            near[0][1]['save'], near[0][1]['entry'], round(near[0][0]), SAVE_REACH)
    return {'start': 'map %s' % (m or DEFAULT_MAP), 'place': (first[0], first[1], first[2] + PLACE_RISE),
            'saves': None, 'map': m or DEFAULT_MAP, 'stands': None, 'why': why}


def map_id_of(map_folder):
    """The id of the game map in MAP_FOLDER (its index.json), or its folder's name when it has none."""
    try:
        return json.loads((Path(map_folder) / 'index.json').read_text(encoding='utf-8')).get('id') or \
            Path(map_folder).name
    except (OSError, ValueError, AttributeError):
        return Path(map_folder).name


def first_deck(raw):
    """The '# deck:' mark of a follow-ground route file's first point (RAW its bytes; map_paths.parse_awpoint): the
    deck it is walked on and the Z of its walking surface there; None when it has none (or the file does not read)."""
    try:
        got = map_paths.parse_awpoint(raw.decode('utf-8'))
    except (UnicodeDecodeError, ValueError):
        return None
    return got['decks'][0] if got['followground'] and got['decks'] else None


def picked_ends(raw):
    """The places picked on the Map page for a route file's From and To (RAW its bytes; map_paths.parse_awpoint
    places, MAP-SAVE-PICKED-PLACES-77): {'from': place, 'to': place}, each only when the file keeps one; {} for a file
    without them (or one that does not read)."""
    try:
        got = map_paths.parse_awpoint(raw.decode('utf-8'))
    except (UnicodeDecodeError, ValueError):
        return {}
    return {p['field']: p for p in got['places'] if p['field'] in ('from', 'to')}


def end_text(name, place=None):
    """One end of a route as a session's head names it: NAME (its index line's from or to; else the picked place's
    name; else '?'), with the place picked for it, PLACE (picked_ends), when there is one: its name and its cell (or
    its global X Y)."""
    if place is None:
        return name or '?'
    where = 'cell %d,%d' % tuple(place['cell']) if place.get('cell') else \
        'at %d %d' % tuple(place['at']) if place.get('at') else ''
    return '%s (picked: %s%s)' % (name or place['name'], place['name'], ', ' + where if where else '')


def walked_first(first, deck):
    """The first point FIRST (x, y, z as drawn) as it is walked: its Z the deck's from its mark DECK (map_paths.walked_z),
    else its own. The point in the file is never changed."""
    return (first[0], first[1], map_paths.walked_z(first[2], deck))


def start_check(first, st, ground, deck=None):
    """The start ST (route_start) of a route whose first point is FIRST (as drawn, DECK its '# deck:' mark or None)
    checked on the map before its walk: map_paths.start_check against GROUND, (objects, a route_checks.MapGround):
    the setup's dbg tp at the first point, or the save's place. None without a map."""
    if ground is None:
        return None
    objects, land = ground
    if st.get('place'):
        return map_paths.start_check(first, objects, land.land, land.water, tp=st['place'][2], deck=deck)
    if st.get('stands'):
        return map_paths.start_check(first, objects, land.land, land.water, stands=st['stands'], deck=deck)
    return None


# ---- the batch ----

def batch(saved, out, root=ROOT, how='run', given=None, skip_verified=False, saves=None, stamp=None, ground=None,
          map_name=None, assist=False):
    """Write a session for every current route of SAVED into OUT and OUT/walks-batch.txt, a route retired on the Map
    (waypoint_index.retired) left out on a line of its own; (rows, refused): the rows
    written [{id, file, session, start, place, points, units, expected, timeout, harness, why}] and the refused ones
    [(id, file, why)]. SAVES: the kept saves (kept_saves; None reads the library's). GROUND (objects, a
    route_checks.MapGround of the map MAP_NAME): each start checked on the map first (start_check): a start under or
    over the surface its first point is walked on by more than a step gets no session, refused with the numbers.
    ASSIST: every session with the declared debug help (waypoint_presets.ASSIST), said in its head and the list's."""
    saved, out = Path(saved), Path(out)
    index = waypoint_index.read(saved)          # ValueError: no index that reads
    gone = waypoint_index.retired(saved)        # retired on the Map (its file in retired/): no session, said apart
    current = [r for r in waypoint_index.current(index) if r['id'] not in gone]
    retired = [r['id'] for r in waypoint_index.current(index) if r['id'] in gone]
    verified = set()
    if skip_verified:
        checked, _ = route_checks.route_rows(saved, None)
        verified = {r['id'] for r in checked if r['verified']}
    towns = town_maps(root)
    if saves is None:
        try:
            saves = kept_saves(root)
        except Exception as error:   # the library's ledger is optional here: the map start needs none of it
            print('batch: the kept saves not read (%s): every route starts by its map' % error, file=sys.stderr)
            saves = []
    given = given or {}
    out.mkdir(parents=True, exist_ok=True)
    rows, refused, skipped = [], [], []
    for r in current:
        if r['id'] in verified:
            skipped.append(r['id'])
            continue
        path = saved / r['file']
        try:
            raw = path.read_bytes()
            w = awpoint.read(raw)
        except OSError as error:
            refused.append((r['id'], r['file'], 'not read: %s' % error))
            continue
        except awpoint.AwpointError as error:
            refused.append((r['id'], r['file'], 'refused as the game reads it: %s' % error))
            continue
        if w.interior:
            refused.append((r['id'], r['file'], 'a route in a room (INTERIOR "%s"): this batch starts outdoor routes '
                                                'only' % w.map))
            continue
        first, deck = w.points[0], first_deck(raw)
        st = route_start(walked_first(first, deck), towns, saves, given)    # the dbg tp over the deck it is walked on
        checked = start_check(first, st, ground, deck)     # every route the game walks follows the ground
        if checked is not None and not checked['ok']:
            refused.append((r['id'], r['file'], 'start check: %s' % checked['why']))
            continue
        units = route_units(w.points)
        expected = units / PACE[how]
        timeout = max(waypoint_presets.TRY_TIMEOUT, int(math.ceil(expected * TIMEOUT_FACTOR)))
        try:
            text, start_map = waypoint_presets.try_session(
                ROOT if root is None else root, str(path), st['start'], st['saves'], how, True, st['place'], timeout,
                'tools/route_walks.py batch (route %s of %s)' % (r['id'], waypoint_index.INDEX), assist)
        except ValueError as error:
            refused.append((r['id'], r['file'], str(error)))
            continue
        session = out / ('%s_%s.session' % (r['id'], r['file'][:-len(awpoint.EXT)]))
        ends = picked_ends(raw)
        head = '# route %s: "%s", from %s to %s; %d points, %d units; start %s (%s)\n' % (
            r['id'], r['title'], end_text(r['from'], ends.get('from')), end_text(r['to'], ends.get('to')),
            len(w.points), round(units), st['start'], st['why'])
        if checked is not None:
            head += '# start check: %s\n' % checked['why']
        session.write_text(head + text, encoding='ascii', newline='\n')
        harness = '--script %s' % session.name + (' --map %s' % start_map if start_map else '') + (
            ' --saves-in %s' % st['saves'] if st['saves'] else '')
        rows.append({'id': r['id'], 'file': r['file'], 'session': session.name, 'start': st['start'],
                     'place': '%d %d %d' % st['place'] if st['place'] else '-', 'points': len(w.points),
                     'units': round(units), 'expected': round(expected), 'timeout': timeout, 'harness': harness,
                     'why': st['why']})
    stamp = stamp or utc_stamp()
    lines = ['%s: written by tools/route_walks.py batch at %s from %s, never by hand' % (BATCH_HEADER, stamp, saved),
             '# one session a route of the index that no other line replaces; run each: python3 tools/engine_smoke.py '
             '... HARNESS (the session from this folder); read the walks back: python3 tools/route_walks.py walked '
             'SAVED RUN ...',
             '# start: the session\'s start; place: its setup step dbg tp X Y Z at the first point (its height plus '
             '%d: the floor under it; the height the deck\'s Z from the point\'s \'# deck:\' line when it has one, '
             'else its own as drawn), never part of the walk' % PLACE_RISE,
             '# expected: the route\'s length at the %s pace of %s, %.1f units/s; timeout: the session\'s wait for the '
             'done line, %d times that, at least %d s' % (how, PACE_FROM, PACE[how], TIMEOUT_FACTOR,
                                                           waypoint_presets.TRY_TIMEOUT),
             '# start check: %s' % (
                 'each start against the surface its first point is walked on, on the map %s (a start more than a '
                 'step, %d, under or over it is refused)' % (map_name or '?', round(map_paths.STEP_UNITS))
                 if ground is not None else 'not made (no --map)'),
             '# debug help: %s' % (
                 'every session declares it in its head and sets it up before its walk (%s): a walk with it verifies '
                 'the path, never the play' % ', '.join(w for w, _ in waypoint_presets.ASSIST) if assist else
                 'none (--assist: god mode, raised stats, fights and smite set up before each walk)')]
    lines += ['# refused: %s %s: %s' % x for x in refused]
    lines += ['# skipped, verified already: %s' % ' '.join(skipped)] if skipped else []
    lines += ['# left out, retired on the Map: %s' % ' '.join(retired)] if retired else []
    lines.append('# ' + '\t'.join(BATCH_COLUMNS))
    for x in rows:
        lines.append('\t'.join(str(x[k]) for k in ('id', 'file', 'session', 'start', 'place', 'points', 'units',
                                                    'expected', 'timeout', 'harness')))
    lines.append('# %d session(s), %d refused; expected %d s of walking in all (the sessions\' own start apart)' % (
        len(rows), len(refused), sum(x['expected'] for x in rows)))
    (out / BATCH).write_text('\n'.join(lines) + '\n', encoding='ascii', newline='\n')
    return rows, refused


# ---- the walks a run holds, as walk records ----

def session_why(script, stem):
    """[why] of the session steps of SCRIPT (a run's script.txt lines) that ran while the walk of STEM ran: after its
    `cmd dbg goto waypoint STEM` step and before the step that waits for its done line (saw SECS goto: done), a step that
    tools/macro_library.py counts as a shortcut (a cmd step's command, a host step's word). The setup before the walk
    (its dbg tp to the first point) is never one of them."""
    import macro_library as ml
    out, inside, skip, steps = [], False, 0, []
    goto = re.compile(r'^cmd\s+dbg\s+goto\s+waypoint\s+%s(?:\.awpoint)?(?:\s|$)' % re.escape(stem), re.I)
    for raw in script:
        line = raw.strip()
        if skip:
            skip -= 1
            continue
        m = re.match(r'^awpoint\s+\S+\s+(\d+)\s*$', line)
        if m:
            skip = int(m.group(1))
            continue
        if not line or line.startswith('#'):
            continue
        if goto.match(line):
            inside = True
            continue
        if inside and line.startswith(('saw ', 'waitfor ')) and waypoint_presets.DONE_WAIT in line:
            inside = False
            continue
        if inside:
            word = line.split(None, 1)[0].lower()
            if word == 'cmd':
                steps.append(line.split(None, 1)[1] if ' ' in line else '')
            elif word in ml.HOST_SHORTCUTS:
                steps.append(line)
    for text, found in zip(steps, ml.line_shortcuts(steps)):
        hit = sorted(k for k in found if k in ml.BYPASSES)
        if hit:
            out.append('the session step "%s" ran during the walk (%s)' % (text[:80], ', '.join(hit)))
    return out


# a fight played for the player in a session's setup (tools/macro_library.py counts it as no shortcut: the player's
# own controls), debug help all the same
FIGHT_STEP = re.compile(r'^(?:dbg\s+(?:fightallhostiles|npcattack)|aw_fightallhostiles|aw_npcattack)\b'
                        r'(?!\s+(?:off|status)\s*$)', re.I)
HELP_MAX = 200                  # the help words a walk record carries at most


def session_help(script, stem):
    """The debug help words of the walk of STEM in SCRIPT (the lines of the session the run ran, its script.txt), ''
    for none: the words its head declares (waypoint_presets.declared_help), then the setup steps before the walk's
    `cmd dbg goto waypoint STEM` step that are debug help the head does not declare: a step tools/macro_library.py
    counts as a shortcut other than a teleport (the setup dbg tp to the first point is the start, never help), or a
    fight played for the player (FIGHT_STEP). Read from the session itself, never from a flag typed at read-back.
    Within HELP_MAX by whole entries (help_choices)."""
    return help_choices(*help_entries(script, stem))[0]


def help_choices(declared, other):
    """The help words of the entries DECLARED and OTHER (help_entries), richest first, each within HELP_MAX: every
    entry, then fewer whole entries and the count of those left out (" and N more"), an entry naming god mode kept to
    the last; [''] for none. An entry is never cut (only one longer than HELP_MAX alone, cut after a whole word)."""
    entries = [(0, k, d) for k, d in enumerate(declared)] + [(1, k, o) for k, o in enumerate(other)]
    if not entries:
        return ['']
    first = sorted(entries, key=lambda e: ('god' not in e[2].lower(), e[0], e[1]))   # god mode first, then in order
    out = []
    for n in range(len(entries), 0, -1):
        kept = sorted(first[:n])                # in their own order
        dec, oth = [e[2] for e in kept if e[0] == 0], [e[2] for e in kept if e[0] == 1]
        words = ', '.join(([', '.join(dec)] if dec else []) + (
            ['setup steps the head does not declare: ' + ', '.join(oth)] if oth else []))
        words = (words + (' and %d more' % (len(entries) - n) if n < len(entries) else '')).replace(';', ',')
        if len(words) <= HELP_MAX and words not in out:
            out.append(words)
    return out or [cut_words(words, HELP_MAX)]


def help_entries(script, stem):
    """([the words the head of SCRIPT declares, each], [each setup step before the walk of STEM that is debug help the
    head does not declare, as '"STEP" (WHAT)']) (session_help)."""
    import macro_library as ml
    declared = waypoint_presets.declared_help(script)
    words = [w.strip() for w in declared.split(', ') if w.strip()] if declared else []
    known = {' '.join(step.split()[:2]).lower() for _, step in waypoint_presets.ASSIST} if declared else set()
    goto = re.compile(r'^cmd\s+dbg\s+goto\s+waypoint\s+%s(?:\.awpoint)?(?:\s|$)' % re.escape(stem), re.I)
    steps, skip = [], 0
    for raw in script:
        line = raw.strip()
        if skip:
            skip -= 1
            continue
        m = re.match(r'^awpoint\s+\S+\s+(\d+)\s*$', line)
        if m:
            skip = int(m.group(1))
            continue
        if not line or line.startswith('#'):
            continue
        if goto.match(line):
            break
        if line.split(None, 1)[0].lower() == 'cmd' and ' ' in line:
            steps.append(line.split(None, 1)[1].strip())
    other = []
    for text, found in zip(steps, ml.line_shortcuts(steps)):
        if ' '.join(text.split()[:2]).lower() in known:
            continue
        hit = sorted(k for k in found if k in ml.BYPASSES and k != 'teleport')
        if not hit and FIGHT_STEP.match(text):
            hit = ['a fight played for the player']
        if hit:
            other.append('"%s" (%s)' % (text[:60].replace('"', "'"), ', '.join(hit)))
    return words, other


def run_build(run):
    """The build a run's image came from, as 'vX.Y.Z-devN COMMIT' (its SESSION-REPORT.json image's build run name,
    tools/macro_library.py run_build), the build run's whole name when it does not read so; '' when it names none."""
    import macro_library as ml
    name = ml.run_build(ml.run_report(Path(run)))
    m = ml.BUILD_RUN.match(name) if name else None
    return '%s %s' % (m.group('version'), m.group('commit')) if m else name


def walked_file(saved, row, size, fnv):
    """The text of ROW's route (SAVED/its file) when it is the very file walked (SIZE bytes, its FNV-1a FNV), else
    None (changed since the walk, or unread)."""
    try:
        raw = (Path(saved) / row['file']).read_bytes()
        if len(raw) != size or '%08x' % awpoint.fnv1a(raw) != fnv:
            return None
        return raw.decode('utf-8')
    except (OSError, UnicodeDecodeError):
        return None


def measured_note(text, short=False):
    """What the walk record says of the walked copy TEXT's heights: the points whose Z came from a measured walking
    surface (map_paths.measured_points), or None; SHORT: the same points in fewer words."""
    got = map_paths.measured_points(text) if text else []
    words = 'measured Z at points %s' if short else 'its Z from the measured walking surface at points %s'
    return words % map_paths.point_ranges(got) if got else None


# ---- a walk that ended with the player dead: what killed him (ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77) ----
# the engine's lines (engine/aga/src): the done line's words (aw_interact.c died_words: what hurt him last, typed: WHO's
# blow, WHO's shot or the world's cause), the death (aw_view.c begin_death), a blow or a shot on him (aw_combat.c
# print_swing_at: the same line for both, a shot's after its "shoots" line), a spell cast and landing on him
# (aw_combat.c, its "is cast" line; aw_mwhost.c AW_MwscriptLandFrom), its damage effects' second (aw_combat.c hurt_say,
# printed once a second, so after the death), the killing line (aw_combat.c: right after the blow or the shot that
# killed him, the attacker's name; AW_CombatHurtPlayer: the world damage's cause, the same words) and the fights that
# start on him and end (aw_combat.c); all but the first two print with the combat readout on
DIED_SAID = 'the player died'
DIED = re.compile(r'^You have died\.')
KILLED_BY = re.compile(r'^Combat: you have been killed by (?P<cause>.+?)\s*$')
BLOW_ON_YOU = re.compile(r'^Combat: (?P<who>.+?) -> you: (?:chance -?\d+ roll -?\d+|no dice) '
                         r'HIT(?P<critical> CRITICAL)?.*? (?P<damage>\d+\.\d) health(?: KNOCKDOWN)? '
                         r'\((?P<attack>[^,()]+), swing')
SWING_ON_YOU = re.compile(r'^Combat: (?P<who>.+?) -> you: ')            # any blow or shot at him, whatever it did
SHOOTS = re.compile(r'^Combat: (?P<who>.+?) shoots \(\d+ left\)\s*$')    # a round leaves (aw_combat.c npc_shoot)
# what hurt him last, by the engine (aw_interact.c died_words; aw_combat.c hurt_last: "WHO's blow|shot, D health", or
# a spell's effect or the world's cause, "WHAT, D health"), kept whether or not the combat readout prints
LAST_HURT = re.compile(r"\(last hurt (?P<ago>[\d.]+) s before: (?P<what>[^()]*?)\)")
TYPED = re.compile(r"^(?P<who>.+?)'s (?P<kind>blow|shot), (?P<damage>[\d.]+) health$")
CAST = re.compile(r"^Combat: (?P<who>.+?)'s (?P<spell>.+?) is cast \(")
LANDS = re.compile(r"^Combat: (?P<caster>.+?)'s (?P<spell>.+?) on you: (?P<effect>.+?) lands, magnitude ")
LANDED = re.compile(r"^Combat: (?P<caster>.+?)'s (?P<spell>.+?) on you: \d+ of \d+ effects landed, "
                    r"health (?P<before>-?[\d.]+) -> (?P<after>-?[\d.]+)")    # aw_mwhost.c: its own before, after
EFFECT_TOOK = re.compile(r'^Combat: (?P<effect>.+?) took (?P<health>[\d.]+) health from you in (?P<secs>[\d.]+) s '
                         r'\(health (?P<left>-?[\d.]+) left\)')
FIGHT_START = re.compile(r'^Combat: (?P<who>.+?) \(level -?\d+\) attacks(?: with its claws \(a werewolf\))?; seed \d+; '
                         r'edict (?P<edict>\d+), started by .*; target the player\s*$')
FIGHT_END = re.compile(r'^Combat: (?P<who>.+?) (?:is dead\s*$|flees \(health |cannot fight you \(|cannot reach you and '
                       r'flees|cannot fight .*: its fight ends)')
# the damage effects the readout sums by name (aw_combat.c hurt_effect and hurt_words), by effect number
HURT_EFFECTS = {23: 'Damage Health', 27: 'Poison', 14: 'Fire Damage', 15: 'Shock Damage', 16: 'Frost Damage',
                86: 'Absorb Health', 135: 'Sun Damage'}
DEATH_AFTER = 60        # lines after the death that may still hold the second of damage effects that ended him
DEATH_BEFORE = 200      # lines before the done line a death line may stand at (the done line came first, or after it)
DEAD_IN_GOD = 'dead with god mode declared: a fault of its own'
ZERO = 0.05             # health at or below this is none (the lines print one decimal, a blow's damage cut to it)
READ_SLACK = 0.15       # two readings of his health further apart than this: a change came between (one decimal each)


def effect_name(words):
    """The damage effect a landing's WORDS name ("effect 15" or its name), as the readout's second names it."""
    m = re.match(r'^effect (\d+)$', words.strip())
    return HURT_EFFECTS.get(int(m.group(1)), 'A damage effect') if m else words.strip()


def death_parts(lines, done, at=None):
    """What killed the player and who was attacking him, of the walk whose done line is DONE (its text, as
    waypoint_presets.walks keeps it) in the console LINES, at index AT there (its done_at: two walks may print the
    same done line; None: the last line that is DONE), None when DONE is not there: {'kill': the kill's words in
    full, 'short' and 'tiny': the same in fewer characters, 'evidence' and 'evidence_short': his last hurt ('' when
    the kill is shown: none needed), said after the kill's words with 'join', 'who': the hostiles whose fight on him
    had started and not ended, by their newest start (newest last)}. The death is the "You have died." line of that
    walk: between its start line and the next walk's, the first after DONE, else the last before it, else DONE itself
    (a console that ends at the done line); one of an earlier walk is never its death.

    The kill is named only on a line's evidence: the engine's killing line (the blow or the shot just before it whose
    attacker it names, else the world's damage it names); else the last change of his health before the death when its
    own values took him from some health to none (a blow or a shot from the health the lines last read, a spell's
    landing by its own "health A -> B", one damage effect's second); else one damage effect's second printed just after
    the death that left him none; with the spell that landed it and its caster, and his health before it. Each change
    is judged by its own values: a later reading never makes an earlier hit the kill, and a reading on the other side
    of none from the health the lines kept, or further from it than READ_SLACK (a change not printed), drops the hit
    before it. Damage effects printed together in one second (aw_combat.c hurt_say: one line each, in a fixed order,
    each with the same health left) are one event: when two or more of them left him none, they are named together
    and which of them ended him, and his health just before it, are said unconfirmed. With no evidence the killing
    event is said unconfirmed. Unconfirmed, the done line's last hurt (the engine's own, kept with the combat readout
    off too) is EVIDENCE, else the last hurt printed, never as the kill. A blow is a shot when the done line's last hurt
    types it so, else when its attacker's "shoots" line came after his last swing at him. Everything is of his last
    life: an earlier death clears the fights, his health, the casts and their landings, and the damage seconds printed
    after it (its own, the dead body's: health none left) stay with it. Up to e626a3429d a landing's or an effect's
    reading of no health made the last blow the kill whatever that blow left him, and of effects printed together the
    first after the death, or the last before it, was named the kill; up to 73b6c1b280 a reading of 0.1 after a hit
    that left him none was within the slack and the hit stayed the kill, and an earlier death's second printed after it
    was the next life's kill; up to b12886ef9a a console that ended at the done line made the death of the walk before
    it this walk's, and its second this walk's kill; up to 8004ccc59c two walks of one route that printed the same
    done line both read the death of the last."""
    if at is None or not 0 <= at < len(lines) or lines[at].strip() != done:
        at = max((k for k, line in enumerate(lines) if line.strip() == done), default=None)
    if at is None:
        return None
    begun = max((k for k in range(at) if waypoint_presets.START.match(lines[k])), default=-1)   # this walk's start
    ends = min((k for k in range(at + 1, len(lines)) if waypoint_presets.START.match(lines[k])), default=len(lines))
    deaths = [k for k in range(max(begun + 1, at - DEATH_BEFORE), min(ends, at + DEATH_AFTER)) if DIED.match(lines[k])]
    after = [k for k in deaths if k > at]
    dead = after[0] if after else deaths[-1] if deaths else at
    # an event: (kind, what, his health before it or None, after it or None); kinds blow, shot, world, landing,
    # effects (WHAT the list of its seconds' matches, printed together)
    fights, health, casts, lands, last, killing, shooting = {}, None, {}, {}, None, None, {}

    def read(before):
        """A landing's reading of his health BEFORE it: one on the other side of none from the health kept, or
        further from it than the lines' rounding, means a change not printed came between, so the last change printed
        is no longer the last"""
        nonlocal last
        if before is not None and health is not None and (
                (before > ZERO) != (health > ZERO) or abs(before - health) > READ_SLACK):
            last = None

    joined = False                              # the line before was an effect's second
    mourning = None                             # an earlier death's line: its own seconds after it stay with it
    for k, line in enumerate(lines[:dead]):
        line = line.rstrip('\r')
        m = EFFECT_TOOK.match(line)
        if mourning is not None:
            if k - mourning > DEATH_AFTER or waypoint_presets.START.match(line) or BLOW_ON_YOU.match(line) or \
                    LANDED.match(line) or (m and float(m.group('left')) > ZERO):
                mourning = None                 # he lives again: a new walk, a hurt, his health read above none
            elif m:
                continue                        # the dead body's second: the earlier death's, never this life's
        if m:
            took, left = float(m.group('health')), float(m.group('left'))
            seconds = last[1] if joined and last and last[0] == 'effects' else None
            if seconds and m.group('left') == seconds[0].group('left') and m.group('secs') == seconds[0].group('secs') \
                    and m.group('effect') not in [s.group('effect') for s in seconds]:
                seconds.append(m)               # the same report: the same health left, another effect
                last = ('effects', seconds, last[2] + took, left)
            else:
                last = ('effects', [m], left + took, left)
            health, joined = left, True
            continue
        joined = False
        if DIED.match(line):                    # an earlier death: that life's fights, health, casts and kill end
            fights, health, casts, lands, last, killing, shooting = {}, None, {}, {}, None, None, {}
            mourning = k
            continue
        m = FIGHT_START.match(line)
        if m:
            fights.pop(m.group('edict'), None)
            fights[m.group('edict')] = m.group('who')
            continue
        m = FIGHT_END.match(line)
        if m:
            ended = [e for e, who in fights.items() if who == m.group('who')]
            if ended:
                fights.pop(ended[-1])
            continue
        m = KILLED_BY.match(line)
        if m:
            # the blow or shot that killed him, named by its attacker; else the world's damage (its health before: he
            # is hurt by nothing else in between). Up to 30e2c3b714 every killing line was read as the world's, and the
            # health after the blow said as the health before it
            cause = m.group('cause')
            if last and last[0] in ('blow', 'shot') and last[1].group('who') == cause:
                killing = last
            else:
                killing = ('world', cause, health, 0.0)
            last, health = killing, 0.0
            continue
        m = BLOW_ON_YOU.match(line)
        if m:
            damage = float(m.group('damage'))
            now = None if health is None else max(0.0, health - damage)
            last = ('shot' if shooting.pop(m.group('who'), False) else 'blow', m, health, now)
            health = now
            continue
        m = SHOOTS.match(line)
        if m:
            shooting[m.group('who')] = True
            continue
        m = SWING_ON_YOU.match(line)
        if m:                                   # a swing or shot that took no health: his next one is his own
            shooting.pop(m.group('who'), None)
            continue
        m = CAST.match(line)
        if m:
            casts[m.group('spell')] = m.group('who')
            continue
        m = LANDS.match(line)
        if m:                                   # by its effect, the newest last
            name = effect_name(m.group('effect')).lower()
            lands.pop(name, None)
            lands[name] = (casts.get(m.group('spell'), m.group('caster')), m.group('spell'))
            continue
        m = LANDED.match(line)
        if m:                                   # its own before and after (aw_mwhost.c: the landing's health)
            was, now = float(m.group('before')), float(m.group('after'))
            read(was)
            if now <= ZERO < was or now < was - READ_SLACK:     # from some health to none first, then the slack
                last = ('landing', m, was, now)
            health = now
    gone = None                                 # the second printed just after the death that left him none
    for line in lines[dead + 1:dead + 1 + DEATH_AFTER]:
        line = line.rstrip('\r')
        m = EFFECT_TOOK.match(line)
        if gone:
            if m and m.group('left') == gone[1][0].group('left') and m.group('secs') == gone[1][0].group('secs') \
                    and m.group('effect') not in [s.group('effect') for s in gone[1]]:
                gone[1].append(m)
                gone = ('effects', gone[1], gone[2] + float(m.group('health')), gone[3])
                continue
            break
        if DIED.match(line) or waypoint_presets.START.match(line):
            break
        if m and float(m.group('left')) <= ZERO:
            gone = ('effects', [m], float(m.group('left')) + float(m.group('health')), float(m.group('left')))

    def ended(e):                               # by its own values: from some health to none
        return e is not None and e[2] is not None and e[3] is not None and e[2] > ZERO and e[3] <= ZERO
    if killing:                                 # the engine's own killing line
        kill = killing
    elif ended(last):
        kill = last
    else:
        kill = gone
    hook = LAST_HURT.search(done)               # the engine's own last hurt, in the done line
    typed = TYPED.match(hook.group('what').strip()) if hook else None
    if kill and kill[0] in ('blow', 'shot') and typed and typed.group('who') == kill[1].group('who'):
        kill = (typed.group('kind'),) + kill[1:]

    def before(h):
        return ', health %.1f before' % h if h is not None else ', his health before it not printed'

    def landed_by(name):
        known = {v.lower() for v in HURT_EFFECTS.values()}
        other = [v for n, v in lands.items() if n not in known]    # "A damage effect": one the readout does not name
        return lands.get(name.lower()) or (other[-1] if name == 'A damage effect' and other else None)

    def hurt_words(k):
        if k[0] == 'world':
            return '%s (the world\'s damage)%s' % (k[1], before(k[2]))
        if k[0] == 'landing':
            m = k[1]
            return '%s\'s %s, on its landing: health %s -> %s' % (m.group('caster'), m.group('spell'),
                                                                  m.group('before'), m.group('after'))
        if k[0] == 'effects' and len(k[1]) > 1:   # printed together: their health left alone is shared
            parts = []
            for m in k[1]:
                by = landed_by(m.group('effect'))
                parts.append('%s %s%s' % (m.group('effect').lower(), m.group('health'),
                                          ' (%s\'s %s)' % by if by else ''))
            return '%s in %s s, health %s left' % (', '.join(parts), k[1][0].group('secs'), k[1][0].group('left'))
        m = k[1][0] if k[0] == 'effects' else k[1]
        if k[0] == 'shot':                      # a shot prints as a first attack: its attack words are not its own
            return '%s\'s shot: %s health%s%s' % (
                m.group('who'), m.group('damage'), ', critical' if m.group('critical') else '', before(k[2]))
        if k[0] == 'blow':
            return '%s\'s blow (%s): %s health%s%s' % (
                m.group('who'), m.group('attack'), m.group('damage'), ', critical' if m.group('critical') else '',
                before(k[2]))
        name = m.group('effect')
        hurt = '%s %s in %s s' % (name.lower(), m.group('health'), m.group('secs'))
        by = landed_by(name)
        return ('%s\'s %s: %s' % (by[0], by[1], hurt) if by else
                '%s (no printed landing identifies this effect)' % hurt) + before(k[2])

    def short_effect(name):                     # "fire", "shock", "poison": the readout's name, shorter
        name = name.lower()
        return name[:-len(' damage')] if name.endswith(' damage') else name
    together = kill is not None and kill[0] == 'effects' and len(kill[1]) > 1
    got = {'evidence': '', 'evidence_short': '', 'join': '; '}
    if kill and not together:
        got['kill'] = got['short'] = got['tiny'] = 'killed by ' + hurt_words(kill)
    else:
        if together:
            effects = ', '.join('%s %s' % (short_effect(m.group('effect')), m.group('health')) for m in kill[1])
            got['kill'] = 'the killing event unconfirmed: damage effects printed together left him no health, ' \
                          'which of them ended him and his health just before it not printed: ' + hurt_words(kill)
            got['short'] = 'the kill unconfirmed: %s printed together in %s s left him none' % (
                effects, kill[1][0].group('secs'))
            got['tiny'] = 'the kill unconfirmed: %s together in %s s' % (effects, kill[1][0].group('secs'))
        else:
            got['kill'] = 'the killing event unconfirmed: no killing line and no hurt that left him no health ' \
                          'printed (the combat readout prints them)'
            got['short'] = 'the kill unconfirmed: no line shows what ended him'
            got['tiny'] = 'the kill unconfirmed'
        if hook:                                # the engine's evidence, kept whole; an older printed hurt is not it
            what = '%s, %s s before' % (hook.group('what').strip(), hook.group('ago'))
            got['evidence'], got['evidence_short'] = 'his last hurt by the engine: ' + what, \
                "the engine's last hurt: " + what
        elif not together and last:
            got['evidence'] = 'the last hurt it printed, not shown to end him: ' + hurt_words(last)
            got['evidence_short'] = 'last printed hurt: ' + hurt_words(last)
        elif not together:
            got['evidence'], got['evidence_short'], got['join'] = 'the done line names no last hurt', \
                'no last hurt named', ', and '
    got['who'] = list(dict.fromkeys(reversed(list(fights.values()))))[::-1]
    return got


def death_items(parts):
    """(the kill's, the attackers') alternatives of a death's PARTS (death_parts), richest first, as the record says
    them: the kill's words in full, shorter, shortest, then with his last hurt said shorter (that last hurt whole in
    each); the attackers all, then the newest only ("and N more"), then none ('')."""
    def said(kill, evidence):
        return kill + (parts['join'] + evidence if evidence else '')
    kills = [said(parts['kill'], parts['evidence']), said(parts['short'], parts['evidence']),
             said(parts['tiny'], parts['evidence']), said(parts['tiny'], parts['evidence_short'])]
    who = parts['who']
    attackers = ['attacking: ' + ', '.join(who[-n:]) + (' and %d more' % (len(who) - n) if n < len(who) else '')
                 for n in range(len(who), 0, -1)] or ['attacking: no fight on him seen to start and not end']
    return list(dict.fromkeys(kills)), attackers + ['']


def death_words(lines, done):
    """[what killed him, who was attacking him] of the walk whose done line is DONE in the console LINES, in full
    (death_parts); [] when DONE is not there."""
    parts = death_parts(lines, done)
    return [items[0] for items in death_items(parts)] if parts else []


def cut_words(text, room):
    """TEXT within ROOM characters: whole when it fits, else cut after a whole word, a bracket left open and a
    separator at the end dropped with it; '' when not even its first word fits. Never a word or a bracket cut."""
    text = text.strip()
    if len(text) <= room:
        return text
    cut = text[:room + 1]
    cut = cut[:cut.rfind(' ')] if ' ' in cut else ''
    while cut.count('(') > cut.count(')'):
        cut = cut[:cut.rfind('(')]
    return cut.rstrip(' ,;:(')


def fit_items(slots, order, room):
    """The record's items within ROOM characters, each counted with its "; ": SLOTS {name: [its alternatives, richest
    first, '' for left out]}, in the record's order; the richest that fits, the slots giving way one step at a time in
    ORDER (a slot's name once for each step). {name: the chosen alternative} (the last tried when nothing fits)."""
    at = dict.fromkeys(slots, 0)

    def cost():
        return sum(len(slots[k][at[k]]) + 2 for k in slots if slots[k][at[k]])
    for k in [None] + list(order):
        if k is not None:
            at[k] = min(at[k] + 1, len(slots[k]) - 1)
        if cost() <= room:
            break
    return {k: slots[k][at[k]] for k in slots}


# ---- a session that ended before its walk began (ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77: a failed walk names why) ----
# the session's steps (batch's sessions: the file carried, the setup dbg tp, the walk's goto step) and its report
# (the emulator session's SESSION-REPORT.json: its result line, the maps it loaded)
REPORT = 'SESSION-REPORT.json'
CARRIED = re.compile(r'^awpoint\s+waypoints/(?P<stem>[A-Za-z0-9_-]+?)(?:\.awpoint)?\s+(?P<lines>\d+)\s*$')
SETUP_TP = re.compile(r'^cmd\s+dbg\s+tp\s+(?P<at>-?\d+(?:\.\d+)?\s+-?\d+(?:\.\d+)?\s+-?\d+(?:\.\d+)?)\s*$', re.I)
GOTO_STEP = re.compile(r'^cmd\s+dbg\s+goto\s+waypoint\s+(?P<stem>[A-Za-z0-9_-]+?)(?:\.awpoint)?(?:\s|$)', re.I)
RESULT_HEAD = re.compile(r'^(?:\d\d:\d\d:\d\d\s+)?(?:\S+\s+)?RESULT\s+\S+\s+')    # "23:15:36 smoke RESULT FAIL "
MAP_LOADED = re.compile(r'\bmap maps/(?P<map>[^\s,;()]+?)(?:%s)\b'      # the map file's extensions: map_files
                        % '|'.join(re.escape(ext) for ext in map_files.MAP_EXTS))
CLAUSE_END = re.compile(r':\s|;\s|\s\(')
WALKED_COPY = 'awctl/awdbg/waypoints/%s' + awpoint.EXT     # the file as the session put it for the game


def session_walks(script):
    """[(stem, the file's text as the session carries it or None, the setup dbg tp's X Y Z before it or None)] of the
    walks SCRIPT (a session's lines, its script.txt) runs, in order, each stem once."""
    out, carried, tp, k, seen = [], {}, None, 0, set()
    lines = [raw.rstrip('\r') for raw in script]
    while k < len(lines):
        line = lines[k].strip()
        m = CARRIED.match(line)
        if m:
            n = int(m.group('lines'))
            carried[m.group('stem')] = '\n'.join(lines[k + 1:k + 1 + n]) + '\n'
            k += 1 + n
            continue
        m = SETUP_TP.match(line)
        if m:
            tp = ' '.join(m.group('at').split())
        m = GOTO_STEP.match(line)
        if m and m.group('stem') not in seen:
            seen.add(m.group('stem'))
            out.append((m.group('stem'), carried.get(m.group('stem')), tp))
        k += 1
    return out


def session_end(run):
    """(why, the map it last loaded or None, the map it started on or None) of the session RUN from its
    SESSION-REPORT.json: WHY its result line's first clause ("the map did not load and settle in 120 s"), or what
    stands in for it when the report has none."""
    import macro_library as ml
    report = ml.run_report(Path(run))
    result = str(report.get('result') or '').strip()
    why = CLAUSE_END.split(RESULT_HEAD.sub('', result), 1)[0].strip()
    if not report:
        why = 'the session left no %s' % REPORT
    elif not why:
        why = 'its %s gives no result' % REPORT
    m = MAP_LOADED.search(result)
    maps = (report.get('clock') or {}).get('maps') if isinstance(report.get('clock'), dict) else None
    loaded = m.group('map') if m else (map_files.map_stem(maps[-1])
                                       if isinstance(maps, list) and maps and maps[-1] != 'none' else None)
    return why[:200], loaded, report.get('map') or None


def not_walked(run, row, stem, carried, tp, b, utc):
    """The walk record of the session RUN that ended before its walk of ROW (STEM) began (result
    route_checks.NOT_WALKED): its file the one the session put for the game (WALKED_COPY), else the text it carries
    (CARRIED), else None when neither reads (nothing to name the bytes by); WHY the session's own result
    (session_end), PLACE the map it last loaded and the setup position TP."""
    try:
        raw = (Path(run) / (WALKED_COPY % stem)).read_bytes()
    except OSError:
        raw = carried.encode('latin-1') if carried is not None else None
    if raw is None:
        return None
    why, loaded, started = session_end(run)
    kind = next((k for k, word in (('Exterior', 'EXTERIOR'), ('Interior', 'INTERIOR'))
                 if any(x.strip().startswith(word) for x in raw.decode('latin-1').split('\n'))), None)
    place = ', '.join(x for x in ('map %s' % (loaded or started or 'not named'), kind) if x)
    place += (', the setup position global %s (its dbg tp%s)' % (tp, ' from map %s' % started if started else '')
              if tp else ', before any setup position')
    return {'id': row['id'], 'result': route_checks.NOT_WALKED, 'build': b, 'run': Path(run).name, 'utc': utc,
            'file': row['file'], 'bytes': len(raw), 'fnv1a': '%08x' % awpoint.fnv1a(raw), 'point': None,
            'place': place[:route_checks.WALK_TEXT_MAX], 'why': why}


def walk_records(saved, runs, build=None):
    """(records, notes): one walk record (route_checks.append_walks) per walk of a route of SAVED's index that the runs
    RUNS hold (tools/waypoint_presets.py walks: a route walked to its end over its resumes, or failed), matched to the
    route by the file it walked, and one "not walked" record per walk a run's session ran (its script.txt) that never
    began (no start line of it in its console log, or no console log beside its SESSION-REPORT.json: not_walked);
    NOTES say what was not recorded and why (no console log or session, the build not named, a file that is no route of
    SAVED, a walk that did not end or only walked a part)."""
    rows = waypoint_index.read(saved)
    by_stem = {r['file'][:-len(awpoint.EXT)]: r for r in rows}
    records, notes = [], []
    for run in runs:
        run = Path(run)
        log, lines = waypoint_presets.console_lines(run)
        try:
            script = (run / 'script.txt').read_text(encoding='latin-1').split('\n')
        except OSError:
            script = []
        planned = session_walks(script)
        if log is None and not (planned and (run / REPORT).is_file()):
            notes.append('%s: no console log (%s): nothing read' % (run, ' or '.join(waypoint_presets.CONSOLE_LOGS)))
            continue
        b = build or run_build(run)
        if not b:
            notes.append('%s: its SESSION-REPORT.json names no image built by a named build: give --build' % run)
            continue
        utc = datetime.datetime.fromtimestamp((log or run / REPORT).stat().st_mtime, datetime.timezone.utc).strftime(
            '%Y-%m-%d %H:%M UTC')
        got = waypoint_presets.walks(lines)
        begun = {m.group('stem') for m in map(waypoint_presets.START.match, lines) if m}   # ended or not
        for stem, carried, tp in planned:
            if stem in begun:
                continue
            row = by_stem.get(stem)
            record = not_walked(run, row, stem, carried, tp, b, utc) if row else None
            if record:
                records.append(record)
            else:
                notes.append('%s: its session ended before its walk of waypoints/%s%s began, %s: not recorded' % (
                    run, stem, awpoint.EXT, 'which is no route of %s' % saved if not row else
                    'and neither the file it put for the game nor the text it carries reads'))
        if not got and not planned:
            notes.append('%s: no waypoint walk in its console log' % run)
        for (stem, size, fnv), w in sorted(got.items()):
            row = by_stem.get(stem)
            if not row:
                notes.append('%s: a walk of waypoints/%s%s, which is no route of %s: not recorded' % (
                    run, stem, awpoint.EXT, saved))
                continue
            if w['outcome'] == 'partial':
                notes.append('%s: %s (%s) walked in part or in reverse only, %d walk(s): not recorded' % (
                    run, row['id'], row['file'], w['walks']))
                continue
            why = list(w['why']) + [y for y in session_why(script, stem) if y not in w['why']]
            parts = waypoint_presets.DONE_PARTS.match(w['done'])
            said = parts.group('said').strip() if parts else w['done']
            walked = walked_file(saved, row, size, fnv)
            helps = help_choices(*help_entries(script, stem))   # the help words, richest first (session_help)
            helped = helps[0]
            item = route_checks.help_item(helped)        # the help item as with_help writes it: the rest's room
            room = route_checks.WALK_TEXT_MAX - (len(item) + 2 if item else 0)
            note = measured_note(walked)                 # the points walked at a measured height, said
            if w['outcome'] == 'reached':
                result, point, text = ('intervened' if why else 'passed'), None, '; '.join(why)
                if note:
                    text = '; '.join([t for t in (text, note) if t])
                    if len(text) > room:                 # the help item follows: the note is never cut
                        text = text[:room - len(note) - 2] + '; ' + note
            else:
                result, point = 'failed', w['point'] or w['upto'] + 1
                # ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77: a stop on a bridge first (a failure there), the done line's
                # words, dead: what killed him with his last hurt, who attacked him, the god-mode fault; the measured
                # note last; the help item after them all. Whole items only, never one cut in two. Reserved first:
                # the kill's shortest words with his last hurt and the fault, the help item said in fewer whole
                # entries (help_choices: god mode named, the count of the rest) until it fits beside them. Then in
                # the room left (fit_items) the wording of the kill, the attackers (to none), the done line's words,
                # the note's and the bridge's wording give way
                dying = death_parts(lines, w['done'], w.get('done_at')) if DIED_SAID in said else None
                kills, attackers = death_items(dying) if dying else ([''], [''])
                fault = DEAD_IN_GOD if dying and 'god' in helped.lower() else ''
                need = sum(len(t) + 2 for t in (kills[-1], fault) if t)
                helped = next((h for h in helps if len(route_checks.help_item(h)) + need <= route_checks.WALK_TEXT_MAX),
                              helps[-1])
                item = route_checks.help_item(helped)
                room = route_checks.WALK_TEXT_MAX - (len(item) + 2 if item else 0)
                if need > room + 2:                      # beyond any engine line today: the kill cut after a word
                    kills = kills[:-1] + [cut_words(kills[-1], room - (len(fault) + 2 if fault else 0))]
                stop = map_paths.bridge_stop(walked, point) if walked else None
                slots = {'at': [stop, map_paths.bridge_stop(walked, point, short=True), ''] if stop else [''],
                         'said': [cut_words(said, 40), cut_words(': '.join(said.split(': ')[:2]), 40), ''],
                         'kill': kills, 'attackers': attackers,
                         'fault': [fault],
                         'why': ['; '.join(why), ''],
                         'note': [note, measured_note(walked, short=True), ''] if note else ['']}
                got = fit_items(slots, ['kill'] + ['attackers'] * len(attackers) + [
                    'said', 'note', 'at', 'kill', 'kill', 'said', 'why', 'note', 'at'], room + 2)
                if got['said'] and got['said'] == slots['said'][0]:     # the done line's words: what is left, to 200
                    spare = room + 2 - sum(len(v) + 2 for v in got.values() if v)
                    got['said'] = cut_words(said, min(200, len(got['said']) + spare))
                text = '; '.join(v for v in got.values() if v)
            # the debug help the session declared or set up before the walk: a walk with it is walked with debug
            # help (passed: the path verified, never the play), the words in its why, never cut (last, so the rest is
            # cut first)
            text = route_checks.with_help(text, helped)
            records.append({'id': row['id'], 'result': result, 'build': b, 'run': run.name, 'utc': utc,
                            'file': row['file'], 'bytes': size, 'fnv1a': fnv, 'point': point,
                            'place': w['place'][:route_checks.WALK_TEXT_MAX] or '-',
                            'why': text[:route_checks.WALK_TEXT_MAX] or '-'})
    return records, notes


def walked(saved, runs, build=None, objects=None, stamp=None):
    """The walks of RUNS appended to SAVED/walks.txt (walk_records, route_checks.append_walks), then checks.txt and the
    finishing records written again (route_checks.write: the map check as it stands kept when no map is given):
    (records, notes, rows)."""
    records, notes = walk_records(saved, runs, build)
    if records:
        route_checks.append_walks(saved, records)
    rows = route_checks.write(saved, objects, stamp, keep_map=True)
    return records, notes, rows


# ---- a route checked: its finishing records ----

def item_path(saved, item):
    """The inbox item ITEM (KIND/NAME.awpoint, KIND one of route_checks.DONE_FOLDERS) beside SAVED; ValueError when it is
    not one or not there."""
    kind, _, name = str(item).replace('\\', '/').partition('/')
    if kind not in route_checks.DONE_FOLDERS or not name or '/' in name or not name.endswith(awpoint.EXT) or \
            name.startswith('.'):
        raise ValueError('--item is KIND/NAME%s of the inbox (KIND %s), not %r' % (
            awpoint.EXT, ', '.join(route_checks.DONE_FOLDERS), item))
    p = Path(saved).parent / kind / name
    if not p.is_file():
        raise ValueError('%s is not in the inbox (%s)' % (item, p))
    return p


def new_record(item, result, note, by, stamp):
    return {'format': route_checks.DONE_FORMAT, 'item': Path(item).name, 'finished': stamp, 'by': by,
            'result': result, 'note': note}


def checked(saved, rid=None, items=(), note='', by='the coordinator', copy=None, title=None, frm=None, to=None,
            replaces=None, description=None, objects=None, stamp=None):
    """A route of SAVED checked on the map: (the index line's id, [(record path, 'written' | 'kept')]). COPY (a file):
    the checked copy written into SAVED first under a free name for TITLE (waypoint_index.free_file; read as the game
    reads it, else ValueError) and its index line added (FROM, TO, REPLACES, DESCRIPTION); else RID names the line. Its
    finishing records are written where none stands yet: beside its own file, beside the file of the line it replaces
    and beside each inbox ITEM it was checked from (examples/NAME.awpoint, paths/NAME.awpoint); a record already there
    is kept as it is. Then checks.txt and every record's status (route_checks.write, refresh_done)."""
    saved = Path(saved)
    stamp = stamp or utc_stamp()
    paths = [item_path(saved, i) for i in items or ()]       # every item checked before anything is written
    if copy is not None:
        if not title:
            raise ValueError('a checked copy has its title (--title)')
        raw = Path(copy).read_bytes()
        try:
            awpoint.read(raw)
        except awpoint.AwpointError as error:
            raise ValueError('%s: refused as the game reads it: %s' % (copy, error)) from None
        if b'\r' in raw or not raw.endswith(b'\n'):
            raise ValueError('%s: its lines end with LF only, the last one too' % copy)
        rows = waypoint_index.read(saved)
        if replaces and not any(r['id'] == replaces for r in rows):
            raise ValueError('--replaces %s names no line of %s' % (replaces, saved / waypoint_index.INDEX))
        name = waypoint_index.free_file(saved, rows, title)
        (saved / name).write_bytes(raw)
        rid = waypoint_index.add(saved, name, title, frm, to, replaces, description)['id']
    rows = waypoint_index.read(saved)
    row = next((r for r in rows if r['id'] == rid), None)
    if row is None:
        raise ValueError('%s is no line of %s' % (rid, saved / waypoint_index.INDEX))
    words = (note or '').strip() or 'checked on the map'
    todo = [(saved / row['file'], {'index': rid, 'replaced_by': None, 'verified': False, 'in_game': 'not walked'},
             words)]
    old = next((r for r in rows if r['id'] == row['replaces']), None) if row['replaces'] else None
    if old:
        todo.append((saved / old['file'], {'index': old['id'], 'replaced_by': rid, 'verified': False,
                                            'in_game': 'not walked'},
                     'replaced by its checked copy %s (%s): use that one.' % (rid, row['file'])))
    for p in paths:
        todo.append((p, {'index': rid, 'checked_copy': 'saved/' + row['file'], 'verified': False,
                         'in_game': 'not walked'}, words))
    out = []
    for item, result, text in todo:
        d = route_checks.done_path(item)
        if d.exists():
            out.append((d, 'kept'))
            continue
        route_checks.write_done(d, new_record(item, result, text, by, stamp))
        out.append((d, 'written'))
    route_checks.write(saved, objects, stamp, keep_map=True)
    return rid, out


def given_saves(values):
    """{ENTRY: DIR} of --saves ENTRY=DIR options; ValueError for one without its = ."""
    out = {}
    for v in values or ():
        entry, sep, folder = v.partition('=')
        if not sep or not entry or not folder:
            raise ValueError('--saves ENTRY=DIR (the saves folder a run of ENTRY kept), not %r' % v)
        out[entry] = folder
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--root', default=str(ROOT), help='the tree whose macro library and town table are read')
    sub = ap.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('batch', help='a session for every route of the folder, and the list to launch them from')
    b.add_argument('saved', help='the folder of saved routes and their index.txt (the map inbox\'s saved/)')
    b.add_argument('--out', required=True, help='the folder the sessions and walks-batch.txt are written into')
    b.add_argument('--how', default='run', choices=('walk', 'run'))
    b.add_argument('--saves', action='append', metavar='ENTRY=DIR',
                   help='the saves folder a run of ENTRY kept: a route whose first point its save stands at starts '
                        'from it')
    b.add_argument('--skip-verified', action='store_true', help='no session for a route verified already')
    b.add_argument('--map', help='the game map folder each start is checked against before its walk (start_check)')
    b.add_argument('--assist', action='store_true',
                   help='every session with the declared debug help (%s), said in its head, set up before its walk: '
                        'a walk with it verifies the path, never the play' % ', '.join(
                            w for w, _ in waypoint_presets.ASSIST))
    s = sub.add_parser('start', help='each route file\'s start checked on the map, before any walk')
    s.add_argument('files', nargs='+', help='the route files (.awpoint)')
    s.add_argument('--map', required=True, help='the game map folder (tools/game_map.py make)')
    k = sub.add_parser('decks', help='a copy of a route file with its points on the decks under them, marked')
    k.add_argument('file', help='the route file as drawn (never changed)')
    k.add_argument('--out', required=True, help='the copy to write (a new file; never one that exists)')
    k.add_argument('--map', required=True, help='the game map folder (tools/game_map.py make)')
    w = sub.add_parser('walked', help='the walks of finished runs into walks.txt, then the checks and the records')
    w.add_argument('saved')
    w.add_argument('runs', nargs='+', help='the finished runs\' folders (their console log, script.txt and '
                                           'SESSION-REPORT.json)')
    w.add_argument('--build', help='the build the runs\' image came from, when their reports do not name it')
    w.add_argument('--map', help='the game map folder the map check is made against (else it is kept as it stands)')
    c = sub.add_parser('checked', help='a route checked on the map: its finishing records, its checked copy')
    c.add_argument('saved')
    c.add_argument('id', nargs='?', help='the index line checked (none with --copy)')
    c.add_argument('--copy', help='the checked copy to write into the folder with its index line')
    c.add_argument('--title')
    c.add_argument('--from', dest='frm')
    c.add_argument('--to')
    c.add_argument('--replaces')
    c.add_argument('--description')
    c.add_argument('--item', action='append', default=[], help='the inbox item it was checked from: KIND/NAME.awpoint')
    c.add_argument('--note', default='', help='what the check found, one line in plain words')
    c.add_argument('--by', default='the coordinator', help='who checked it, a role')
    c.add_argument('--map', help='the game map folder the map check is made against (else it is kept as it stands)')
    d = sub.add_parser('done', help='the finishing records of the folder\'s inbox brought up to date')
    d.add_argument('saved')
    a = ap.parse_args(argv)
    root = Path(a.root)
    ground = None
    if a.cmd in ('batch', 'start', 'decks') and a.map:
        try:      # the heights of points on decks, stairs and cantons: a map that reads their walking surfaces
            ground = (route_checks.map_objects(a.map, surfaces=True), route_checks.MapGround(a.map))
        except ValueError as error:
            print('%s: %s' % (a.cmd, error), file=sys.stderr)
            return 2
    if a.cmd == 'start':
        towns, bad = town_maps(root), 0
        for name in a.files:
            try:
                w = awpoint.read(Path(name).read_bytes())
            except (OSError, awpoint.AwpointError) as error:
                print('%s: not read as the game reads it: %s' % (name, error))
                bad += 1
                continue
            if w.interior:
                print('%s: a route in a room: no start check' % name)
                continue
            deck = first_deck(Path(name).read_bytes())
            got = start_check(w.points[0], route_start(walked_first(w.points[0], deck), towns, [], {}), ground, deck)
            print('%s: %s: %s' % (name, 'start ok' if got['ok'] else 'start REFUSED', got['why']))
            bad += not got['ok']
        return 1 if bad else 0
    if a.cmd == 'decks':
        unmeasured = []
        try:
            text = Path(a.file).read_bytes().decode('utf-8')    # its line ends as they are
            what = 'map %s' % map_id_of(a.map)
            new, marks = map_paths.marked_text(text, ground[0], what, unmeasured)
            new, bridges = map_paths.straight_bridges(new, ground[0], what)    # every bridge: one straight leg
            new, heights = map_paths.walked_heights(new, ground[0], what)      # walked at the measured height
            if marks or bridges or heights:
                with open(a.out, 'xb') as f:
                    f.write(new.encode('utf-8'))
        except (OSError, ValueError) as error:
            print('decks: %s' % error, file=sys.stderr)
            return 2
        for c in marks:
            print('point %d: Z %d as drawn, %s' % (
                c['point'], c['z'], 'walked at Z %d on %s' % (c['walked'], map_paths.deck_name(c['deck']))
                if c['deck'] else 'on no deck: its old mark taken off'))
        for u in unmeasured:
            print('point %d: Z %d as drawn, UNMEASURED: on %s, whose walking surface the map has not read: no '
                  'height given, its line and mark left as they are' % (u['point'], u['z'], u['deck']))
        for s in bridges:
            print('points %d-%d on %s: %s%s' % (
                s['first'] + 1, s['last'] + 1, s['name'], s['why'] if s['straight'] else 'kept as drawn: ' + s['why'],
                ', from %d %d %d to %d %d %d' % tuple(s['entry'] + s['exit']) if s['straight'] else ''))
        for h in heights:
            print('the copy\'s point %d: Z %d as drawn, written at Z %d, the walking surface measured under it on %s; '
                  'its drawn Z in its \'# drawn z\' line' % (h['point'], h['drawn'], h['z'], h['deck']))
        print('%s: %d deck mark(s) put, changed or taken off, %d unmeasured, %d of %d bridge stretch(es) walked as one '
              'straight leg, %d point(s) written at their measured height; every other point as drawn%s' % (
                  a.out if marks or bridges or heights else a.file, len(marks), len(unmeasured),
                  sum(1 for s in bridges if s['straight']), len(bridges), len(heights),
                  '' if marks or bridges or heights else '; no copy written'))
        return 1 if unmeasured else 0
    if a.cmd in ('walked', 'checked'):
        try:
            objects = route_checks.map_objects(a.map) if a.map else None
        except ValueError as error:
            print('%s: %s' % (a.cmd, error), file=sys.stderr)
            return 2
    if a.cmd == 'walked':
        try:
            records, notes, rows = walked(a.saved, a.runs, a.build, objects)
        except (OSError, ValueError) as error:
            print('walked: %s' % error, file=sys.stderr)
            return 2
        for x in records:
            print('%s %s: %s%s on %s run %s; at %s%s' % (
                x['id'], x['file'], x['result'], ' at point %d' % x['point'] if x['point'] else '', x['build'],
                x['run'], x['place'], '' if x['why'] == '-' else '; ' + x['why']))
        for n in notes:
            print(n)
        print('%s: %d walk record(s) added; %d of %d route(s) verified' % (
            Path(a.saved) / route_checks.WALKS, len(records), sum(r['verified'] for r in rows), len(rows)))
        return 0 if records else 1
    if a.cmd == 'checked':
        if (a.copy is None) == (a.id is None):
            print('checked: the index line ID, or --copy FILE --title TITLE for a new checked copy', file=sys.stderr)
            return 2
        try:
            rid, out = checked(a.saved, a.id, a.item, a.note, a.by, a.copy, a.title, a.frm, a.to, a.replaces,
                               a.description, objects)
        except (OSError, ValueError) as error:
            print('checked: %s' % error, file=sys.stderr)
            return 2
        for p, how in out:
            print('%s: %s' % (p, how))
        print('%s checked; its records written or kept, every record\'s status brought up to date' % rid)
        return 0
    if a.cmd == 'done':
        try:
            written = route_checks.refresh_done(a.saved)
        except (OSError, ValueError) as error:
            print('done: %s' % error, file=sys.stderr)
            return 2
        for p in written:
            print('%s: brought up to date' % p)
        print('%d finishing record(s) brought up to date' % len(written))
        return 0
    if a.cmd == 'batch':
        try:
            rows, refused = batch(a.saved, a.out, root, a.how, given_saves(a.saves), a.skip_verified, ground=ground,
                                  map_name=map_id_of(a.map) if a.map else None, assist=a.assist)
        except (OSError, ValueError) as error:
            print('batch: %s' % error, file=sys.stderr)
            return 2
        for x in rows:
            print('%s %s: %s, %d points, %d units, about %d s; %s' % (x['id'], x['file'], x['start'], x['points'],
                                                                     x['units'], x['expected'], x['harness']))
        for x in refused:
            print('%s %s: REFUSED: %s' % x)
        print('%s: %d session(s), %d refused' % (Path(a.out) / BATCH, len(rows), len(refused)))
        return 1 if refused else 0
    return 2


if __name__ == '__main__':
    sys.exit(main())
