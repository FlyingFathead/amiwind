#!/usr/bin/env python3
"""The route checks list: every saved route of a folder (the map inbox's saved/, by its index, tools/waypoint_index.py)
with what the map check finds on it and whether it was walked in the game to its end.

  python3 tools/route_checks.py FOLDER [--map MAPDIR] [--switches TABLE] [--print]

writes FOLDER/checks.txt (a generated file, never edited by hand), one TAB-separated line per route of the index:

  id  file  verified  in game  map check  walkable pieces  to look at  steep legs (points)  ends  replaced by

VERIFIED means walked in the game to its end and nothing else: the newest walk record of the route in FOLDER/walks.txt
says "passed". The map check alone never verifies a route. walks.txt is written by the playtest that walks the routes,
one line per walk, the newest last:

  # walks v1: id, passed|failed, build, run, UTC
  r005<TAB>passed<TAB>v0.0.77-dev1<TAB>followmap-r005-1<TAB>2026-12-26 03:00 UTC

THE MAP CHECK is each leg against the placed objects of a game map made by tools/game_map.py (tools/map_paths.py
crossings: what it lists is "to look at"; a wall gate reads "gate: opening not checked"; points on a deck at the
height of the ground under it are said apart, "heights under a deck on legs ...") and the slope between the points'
own heights (legs over STEEP_DEGREES, those over the engine's walk limit marked *, a climb on stairs marked so; the
heights are the points' own, so a deck or a stair the map does not read the height of can read steep), and, with or
without a map, each gate of the switch table (config/route-switches.json, tools/route_switches.py: a portcullis or a
door a switch moves) a leg passes with no USE line of its switch before the leg's end point: "leg 1
ex_gg_portcullis_01 (ref 248226) (its switch not used: USE ref 296005 before point 2)". WALKABLE PIECES counts the
bridges, docks, platforms, canal sides, strider ports and stairs the route goes over or along. ENDS is the route's
FIND line (the door or person it ends by finding), or none. REPLACED BY is the index line that replaces it (its
checked version). The page (tools/map_serve.py) writes the file after every save and commit and shows each route's
VERIFIED or NOT VERIFIED with what there is to look at.

Exit 0 when written, 2 when FOLDER has no readable index."""
import argparse
import datetime
import json
import math
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import map_paths  # noqa: E402
import route_switches  # noqa: E402
import waypoint_index  # noqa: E402

CHECKS = 'checks.txt'
WALKS = 'walks.txt'
HEADER = '# route checks v1'
WALKS_HEADER = '# walks v1: id, passed|failed, build, run, UTC'
WALK_FIELDS = ('id', 'result', 'build', 'run', 'utc')
RESULTS = ('passed', 'failed')
WALK_FIELD_MAX = 128
STEEP_DEGREES = 30               # a leg steeper than this between its points' own heights is listed
WALK_LIMIT = math.degrees(math.atan(map_paths.SLOPE_RISE))  # the engine's: 46.4 degrees (map_paths WALKABLE_Z)
COLUMNS = ('id', 'file', 'verified', 'in game', 'map check', 'walkable pieces', 'to look at', 'steep legs (points)',
           'ends', 'replaced by')
UNDER_DECK = 'goes under the deck of'     # a height to put right, not a way through something: said apart
NOTE = {'passes the gate': 'gate: opening not checked',
        'enters the stairs from the side': 'stairs entered from the side',
        'runs into the stairs (their axis unknown)': 'stairs, their axis unknown'}
ON_STAIRS = 0.5                  # a steep leg at least this share of its run inside steps or stairs is a stair climb


def read_walks(folder):
    """({id: [walk, ...] in the file's order}, [problem, ...]) of FOLDER/walks.txt; each walk {id, result, build, run,
    utc, line}. A line that is not a walk record is left out and named among the problems."""
    path = Path(folder) / WALKS
    try:
        text = path.read_text(encoding='utf-8')
    except FileNotFoundError:
        return {}, []
    except (OSError, UnicodeDecodeError) as error:
        return {}, ['%s: not read (%s)' % (WALKS, error)]
    walks, problems = {}, []
    for n, line in enumerate(text.split('\n'), 1):
        line = line.rstrip('\r')
        if not line.strip() or line.startswith('#'):
            continue
        parts = line.split('\t')
        if len(parts) != len(WALK_FIELDS):
            problems.append('%s line %d: %d fields, a walk record has %d (%s) separated by a TAB'
                            % (WALKS, n, len(parts), len(WALK_FIELDS), ', '.join(WALK_FIELDS)))
            continue
        walk = dict(zip(WALK_FIELDS, (p.strip() for p in parts)))
        if not waypoint_index.ID.match(walk['id']):
            problems.append('%s line %d: "%s" is not a route id (r001)' % (WALKS, n, walk['id'][:40]))
            continue
        if walk['result'] not in RESULTS:
            problems.append('%s line %d: the result is passed or failed, not "%s"' % (WALKS, n, walk['result'][:40]))
            continue
        if any(not v or len(v) > WALK_FIELD_MAX or '\t' in v for v in parts[2:]):
            problems.append('%s line %d: build, run and UTC are each 1 to %d characters' % (WALKS, n, WALK_FIELD_MAX))
            continue
        walk['line'] = n
        walks.setdefault(walk['id'], []).append(walk)
    return walks, problems


def steep_legs(points, objects=None):
    """[(leg, degrees, over the walk limit, on stairs)] of POINTS' legs steeper than STEEP_DEGREES between the points'
    own heights (leg k from point k to k + 1, 1-based); a rise within a step (map_paths STEP_UNITS) is never listed.
    On stairs: at least ON_STAIRS of the leg's run inside the outline of steps or stairs of OBJECTS (a stair climb)."""
    stairs = [o for o in objects or [] if o['stair']]
    out = []
    for i in range(len(points) - 1):
        a, b = points[i], points[i + 1]
        rise, run = abs(b[2] - a[2]), math.hypot(b[0] - a[0], b[1] - a[1])
        if rise <= map_paths.STEP_UNITS:
            continue
        deg = 90.0 if run == 0 else math.degrees(math.atan(rise / run))
        if deg > STEEP_DEGREES:
            inside = 0.0
            for o in stairs:
                if o['box'][0] <= max(a[0], b[0]) and o['box'][2] >= min(a[0], b[0]) and \
                        o['box'][1] <= max(a[1], b[1]) and o['box'][3] >= min(a[1], b[1]):
                    got = map_paths.clip_convex(a, b, o['poly']) if run else None
                    if got:
                        inside = max(inside, got[1] - got[0])
            out.append((i + 1, int(round(deg)), deg > WALK_LIMIT, run > 0 and inside >= ON_STAIRS))
    return out


def steep_text(steep):
    return ' '.join('%d:%d%s%s' % (k, d, '*' if over else '', ' (stairs)' if stairs else '')
                    for k, d, over, stairs in steep) or '-'


def legs_text(legs):
    """"15-17 42" for the legs 15, 16, 17 and 42."""
    out, run = [], []
    for k in sorted(set(legs)):
        if run and k == run[-1] + 1:
            run.append(k)
            continue
        if run:
            out.append('%d-%d' % (run[0], run[-1]) if len(run) > 1 else str(run[0]))
        run = [k]
    if run:
        out.append('%d-%d' % (run[0], run[-1]) if len(run) > 1 else str(run[0]))
    return ' '.join(out)


def look_items(hits):
    """The crossing check's HITS as "to look at" items: "leg 125 terrain_rock_ma_550 (ref 192346)", with what is not
    checked or why it is listed; one per leg and object; a point at the ground under a deck is not one of them (a
    height, said in the map check)."""
    out, seen = [], set()
    for h in sorted(hits, key=lambda h: (h['leg'], h['id'], h['ref'])):
        key = (h['leg'], h['id'], h['ref'])
        if key in seen or h['why'] == UNDER_DECK:
            continue
        seen.add(key)
        text = 'leg %d %s%s' % (h['leg'] + 1, h['id'], ' (ref %d)' % h['ref'] if h['ref'] else '')
        if h['why'] in NOTE:
            text += ' (%s)' % NOTE[h['why']]
        out.append(text)
    return out


def switch_items(got, switches):
    """The "to look at" items of a read route GOT (map_paths.parse_awpoint) against the switch table SWITCHES
    (tools/route_switches.py load): each gate a leg passes (its end to a FIND door included) with no USE line of its
    switch; an interior route has none (the table is outdoors only)."""
    if not switches or got['place'] != 'EXTERIOR':
        return []
    return route_switches.look_texts(route_switches.passes(got['points'], got['uses'], switches, got['find']),
                                     len(got['points']))


def check_route(path, objects, switches=None):
    """One route's map check: {map_check, walkable, look, steep, ends, points} for an .awpoint file PATH against
    OBJECTS (map_paths.object_rows; None: no map to check against) and the switch table SWITCHES (route_switches.load;
    None: none): a gate passed without a USE of its switch is listed to look at, with or without a map."""
    try:
        got = map_paths.parse_awpoint(Path(path).read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {'map_check': 'the file is missing', 'walkable': None, 'look': [], 'steep': [], 'ends': '-',
                'points': 0}
    except (OSError, ValueError, UnicodeDecodeError) as error:
        return {'map_check': 'not read: %s' % error, 'walkable': None, 'look': [], 'steep': [], 'ends': '-',
                'points': 0}
    points = got['points']
    out = {'steep': steep_legs(points, objects), 'points': len(points), 'under_deck': [],
           'ends': map_paths.find_line(got['find']) if got['find'] else 'no door (no FIND line)'}
    gates = switch_items(got, switches)
    if not objects:
        out.update(map_check='not checked: no map with its placed objects' +
                   ('; %d gate(s) passed without their switch' % len(gates) if gates else ''),
                   walkable=None, look=gates)
        return out
    hits = map_paths.crossings(points, objects)
    look = look_items(hits) + gates
    under = sorted({h['leg'] + 1 for h in hits if h['why'] == UNDER_DECK})
    listed = {(h['id'], h['ref']) for h in hits if h['why'] != UNDER_DECK}
    text = 'no crossing to look at' if not look else '%d to look at' % len(look)
    if under:
        text += '; heights under a deck on leg%s %s' % ('s' if len(under) > 1 else '', legs_text(under))
    out.update(look=look, under_deck=under, map_check=text,
               walkable=sum(1 for o in map_paths.pieces_walked(points, objects) if (o['id'], o['ref']) not in listed))
    return out


def route_rows(folder, objects, switches=None):
    """(rows, problems): one row per index line of FOLDER (in the index's order) with its check, its walks and what
    replaces it: {id, file, title, verified, in_game, walk (the newest, or None), map_check, walkable, look, steep,
    ends, replaced_by}. SWITCHES the switch table (route_switches.load; None: the repo's config/route-switches.json).
    Raises ValueError for an index that does not read (waypoint_index.read) or a switch table that is not one."""
    folder = Path(folder)
    switches = route_switches.load() if switches is None else switches
    rows = waypoint_index.read(folder)
    walks, problems = read_walks(folder)
    by = {r['replaces']: r['id'] for r in rows if r['replaces']}
    known = {r['id'] for r in rows}
    problems += ['%s: a walk of %s, which is not in the index' % (WALKS, k) for k in sorted(walks) if k not in known]
    out = []
    for r in rows:
        walk = walks.get(r['id'], [None])[-1]
        row = {'id': r['id'], 'file': r['file'], 'title': r['title'], 'replaced_by': by.get(r['id']), 'walk': walk,
               'verified': bool(walk and walk['result'] == 'passed'),
               'in_game': '%s on %s run %s %s' % (walk['result'], walk['build'], walk['run'], walk['utc'])
               if walk else 'not walked'}
        row.update(check_route(folder / r['file'], objects, switches))
        out.append(row)
    return out, problems


def checks_text(rows, problems, stamp):
    """The checks.txt text of ROWS (route_rows), written at STAMP."""
    lines = ['%s: written by tools/route_checks.py at %s, never by hand' % (HEADER, stamp),
             '# map check = each leg against the map\'s placed objects and the slope between the points\' own heights; '
             'it does not verify a route',
             '# verified = walked in the game to its end (the newest walk record in %s passed); until then every route '
             'is NOT VERIFIED' % WALKS,
             '# steep legs: leg:degrees over %d degrees between the points\' heights, * over the engine\'s %.1f degree '
             'walk limit, (stairs) on steps or stairs' % (STEEP_DEGREES, WALK_LIMIT),
             '# heights under a deck: points on a bridge, dock or walkway at the height of the ground or water under '
             'it (the walk in the game follows the ground; Validate gives the deck\'s height)']
    lines += ['# problem: %s' % p for p in problems]
    lines.append('# ' + '\t'.join(COLUMNS))
    for r in rows:
        cells = [r['id'], r['file'], 'VERIFIED' if r['verified'] else 'NOT VERIFIED', r['in_game'], r['map_check'],
                 '-' if r['walkable'] is None else str(r['walkable']), '; '.join(r['look']) or '-',
                 steep_text(r['steep']),
                 r['ends'], r['replaced_by'] or '-']
        lines.append('\t'.join(c.replace('\t', ' ').replace('\n', ' ') for c in cells))
    return '\n'.join(lines) + '\n'


def write(folder, objects, stamp=None, switches=None):
    """Write FOLDER/checks.txt (route_rows, checks_text) in one step (a whole new file put in place); its rows."""
    folder = Path(folder)
    rows, problems = route_rows(folder, objects, switches)
    stamp = stamp or datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    text = checks_text(rows, problems, stamp)
    tmp = folder / ('.%s.%d.tmp' % (CHECKS, os.getpid()))
    tmp.write_text(text, encoding='utf-8', newline='\n')
    os.replace(tmp, folder / CHECKS)
    return rows


def map_objects(map_folder):
    """The placed objects (map_paths.object_rows) of the game map in MAP_FOLDER (tools/game_map.py make), [] for a
    map made without them; a ValueError when it is no map."""
    folder = Path(map_folder)
    try:
        index = json.loads((folder / 'index.json').read_text(encoding='utf-8'))
        f = folder / index['root'] / index['layers']['objects']
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise ValueError('%s is not a game map (%s)' % (folder, error)) from None
    if not f.is_file():
        return []
    return map_paths.object_rows(json.loads(f.read_text(encoding='utf-8')))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('folder', help='the folder of saved routes and their index.txt (the map inbox\'s saved/)')
    ap.add_argument('--map', help='the game map folder (tools/game_map.py make) whose placed objects are checked')
    ap.add_argument('--switches', default=str(route_switches.TABLE),
                    help='the switch table (tools/route_switches.py make): gates passed without a USE of their switch')
    ap.add_argument('--print', action='store_true', help='print the list as well')
    a = ap.parse_args(argv)
    try:
        objects = map_objects(a.map) if a.map else None
        rows = write(a.folder, objects, switches=route_switches.load(a.switches))
    except (OSError, ValueError) as error:
        print('route checks: %s' % error, file=sys.stderr)
        return 2
    if a.print:
        print((Path(a.folder) / CHECKS).read_text(encoding='utf-8'), end='')
    print('%s: %d route(s), %d verified, %d with something to look at' % (
        Path(a.folder) / CHECKS, len(rows), sum(r['verified'] for r in rows), sum(bool(r['look']) for r in rows)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
