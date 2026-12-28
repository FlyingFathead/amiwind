#!/usr/bin/env python3
"""The route checks list: every saved route of a folder (the map inbox's saved/, by its index, tools/waypoint_index.py)
with what the map check finds on it and whether it was walked in the game to its end.

  python3 tools/route_checks.py FOLDER [--map MAPDIR] [--switches TABLE] [--print]

writes FOLDER/checks.txt (a generated file, never edited by hand), one TAB-separated line per route of the index:

  id  file  verified  in game  map check  walkable pieces  to look at  steep legs (points)  ends  replaced by

VERIFIED means walked in the game to its end and nothing else: the newest walk record of the route in FOLDER/walks.txt
says "passed", and the bytes and FNV-1a it walked are the route file's now (a v2 record; a v1 record has no bytes).
The map check alone never verifies a route. walks.txt is written by tools/route_walks.py walked from the runs' console
logs (append_walks here, never by hand), one line per walk, the newest last:

  # walks v2: id, passed|failed|intervened|not walked, build, run, UTC, file, bytes, fnv1a, point, place, why ...
  r005<TAB>passed<TAB>v0.0.77-dev2<TAB>RUN<TAB>2026-12-26 13:00 UTC<TAB>seyda_neen_to_moonmo_2.awpoint<TAB>21907<TAB>
      0a1b2c3d<TAB>-<TAB>map seyda, Exterior, cell ..., global X Y Z, facing ...<TAB>-
  r005<TAB>passed<TAB>v0.0.77-dev1<TAB>followmap-r005-1<TAB>2026-12-26 03:00 UTC        (a v1 line: its first five)
  r059<TAB>passed<TAB>...<TAB>walked with debug help: god mode, every attribute and skill 100, fightallhostiles on,
      smite on: it verifies the path, never the play                                     (with debug help, below)

FAILED is a walk that ended before its end (POINT: the point it failed at, the one resume walks on from; WHY: the
done line's words); INTERVENED one that something stood in for the player in (a teleport, dbg levitate, the assisted
lane, a debug step between its start line and its done line: WHY names it); neither verifies. NOT WALKED is a session
of the route that ended before its walk began (no start line of it in the console: the map did not load, the game
stopped; WHY the session's own result, PLACE the map it last loaded and the setup position): it says nothing of the
path, so the route's verdict stays its newest walk's, the session said beside it (ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77,
a failed walk names why). A walk WITH DEBUG HELP
(its session declared it or set it up before the walk: god mode, raised stats, fights, smite) names it in its WHY as
one item, "walked with debug help: WORDS: it verifies the path, never the play" (HELP_ITEM): passed, the route is
VERIFIED as a path and its in-game words say "passed with debug help (WORDS)"; it never verifies the play. A route's FINISHING
RECORDS (ITEM.done.json, aw-map-inbox-done-1, beside its saved file and beside the inbox items it was checked from)
say the same: refresh_done brings them up to date with every checks.txt written.

A record of an id from r900000 up (the range of generated folders, tools/waypoint_index.py RESERVED_FROM) in a folder
that is not a generated one is never credited: it is named among the problems and left out (creditable).

THE MAP CHECK is each leg against the placed objects of a game map made by tools/game_map.py (tools/map_paths.py
crossings, each point at its walked height: a point's '# deck:' line gives the Z of the deck it is walked on, its own
line kept as drawn, map_paths.walked_points: what it lists is "to look at"; a wall gate reads "gate: opening not
checked"; points on a deck at the height of the ground under it, without a '# deck:' line, are said apart, "heights
under a deck on legs ..."; a leg into a lava pool's visible part
at its surface "crosses lava", listed to look at; a leg over the land's lava rock is said in the map check as
information, "on lava rock ground ... legs ...", never a crossing: the game hurts only in a pool) and the slope between the points'
own heights (legs over STEEP_DEGREES, those over the engine's walk limit marked *, a climb on stairs marked so; the
heights are the points' own, so a deck or a stair the map does not read the height of can read steep), and, with or
without a map, each gate of the switch table (config/route-switches.json, tools/route_switches.py: a portcullis or a
door a switch moves) a leg passes with no USE line of its switch before the leg's end point: "leg 1
ex_gg_portcullis_01 (ref 248226) (its switch not used: USE ref 296005 before point 2)"; and, with or without a map, a
first or last point far off the rest (map_paths.stray_ends, a stray end): "point 1 stray end (90579 units from point
2)", listed first. WALKABLE PIECES counts the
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
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import awpoint  # noqa: E402
import map_paths  # noqa: E402
import route_switches  # noqa: E402
import waypoint_index  # noqa: E402

CHECKS = 'checks.txt'
WALKS = 'walks.txt'
HEADER = '# route checks v1'
WALKS_HEADER_V1 = '# walks v1: id, passed|failed, build, run, UTC'
WALKS_HEADER = ('# walks v2: id, passed|failed|intervened|not walked, build, run, UTC, file, bytes, fnv1a, point, '
                'place, why (a v1 line has the first five)')
WALK_FIELDS_V1 = ('id', 'result', 'build', 'run', 'utc')
WALK_FIELDS = WALK_FIELDS_V1 + ('file', 'bytes', 'fnv1a', 'point', 'place', 'why')
NOT_WALKED = 'not walked'       # a session that ended before its walk began: never a verdict on the path
RESULTS = ('passed', 'failed', 'intervened', NOT_WALKED)
WALK_FIELD_MAX = 128
WALK_TEXT_MAX = 400             # the place and why fields
FNV = re.compile(r'^[0-9a-f]{8}$')
# WALKED WITH DEBUG HELP: a walk whose session declared debug help or set it up before the walk
# (tools/route_walks.py session_help; tools/waypoint_presets.py ASSIST: god mode, raised stats, fights, smite) names
# it in its why, one item of these words, never cut. Passed, it verifies the path, never the play: the route is
# VERIFIED as walkable and its in-game words say with debug help. The v2 record carries it as it is.
HELP_ITEM = 'walked with debug help: %s: it verifies the path, never the play'
HELP = re.compile(r'(?:^|; )walked with debug help: (?P<help>[^;]*?): it verifies the path, never the play(?=;|$)')
# the finishing record beside an inbox item (tools/map_serve.py DONE_FORMAT and check_done; the tests hold them equal)
DONE_FORMAT = 'aw-map-inbox-done-1'
DONE_SUFFIX = '.done.json'
DONE_FOLDERS = ('saved', 'examples', 'paths')    # the inbox's route folders; their records name an index line
DONE_MAX = 64 * 1024
STATUS = 'Status: '             # the record note's last line, written here: the route's status now
# the status words the coordinator's records were first written with (before refresh_done): left out when it writes
OLD_STATUS = re.compile(r'(?:[;,.]?\s*(?:Checked on the map, )?NOT VERIFIED: it counts as verified only when a walk in '
                        r'the game passes \(saved/walks\.txt\)\.|\s*Not walked in the game\.)\s*$')
STEEP_DEGREES = 30               # a leg steeper than this between its points' own heights is listed
WALK_LIMIT = math.degrees(math.atan(map_paths.SLOPE_RISE))  # the engine's: 46.4 degrees (map_paths WALKABLE_Z)
COLUMNS = ('id', 'file', 'verified', 'in game', 'map check', 'walkable pieces', 'to look at', 'steep legs (points)',
           'ends', 'replaced by')
UNDER_DECK = 'goes under the deck of'     # a height to put right, not a way through something: said apart
NOTE = {'passes the gate': 'gate: opening not checked',
        'enters the stairs from the side': 'stairs entered from the side',
        'runs into the stairs (their axis unknown)': 'stairs, their axis unknown',
        map_paths.LAVA: 'lava: it hurts'}
ON_STAIRS = 0.5                  # a steep leg at least this share of its run inside steps or stairs is a stair climb


def parse_walk(line):
    """(walk, None) for a walk record LINE (v1: its five fields; v2: all of WALK_FIELDS, bytes an int, point an int or
    None), or (None, why it is not one)."""
    parts = [p.strip() for p in line.rstrip('\r').split('\t')]
    if len(parts) not in (len(WALK_FIELDS_V1), len(WALK_FIELDS)):
        return None, '%d fields, a walk record has %d (%s) or %d (%s) separated by a TAB' % (
            len(parts), len(WALK_FIELDS_V1), ', '.join(WALK_FIELDS_V1), len(WALK_FIELDS), ', '.join(WALK_FIELDS))
    walk = dict(zip(WALK_FIELDS, parts))
    if not waypoint_index.ID.match(walk['id']):
        return None, '"%s" is not a route id (r001)' % walk['id'][:40]
    if walk['result'] not in RESULTS:
        return None, 'the result is passed, failed or intervened (or not walked), not "%s"' % walk['result'][:40]
    if len(parts) == len(WALK_FIELDS_V1) and walk['result'] == 'intervened':
        return None, 'an intervened walk is a v2 record (it names why)'
    if len(parts) == len(WALK_FIELDS_V1) and walk['result'] == NOT_WALKED:
        return None, 'a session not walked is a v2 record (it names why)'
    if any(not v or len(v) > WALK_FIELD_MAX for v in parts[2:5]):
        return None, 'build, run and UTC are each 1 to %d characters' % WALK_FIELD_MAX
    if len(parts) == len(WALK_FIELDS_V1):
        return walk, None
    if not waypoint_index.FILE.match(walk['file']):
        return None, '"%s" is not a route file name' % walk['file'][:40]
    if not walk['bytes'].isdigit() or not FNV.match(walk['fnv1a']):
        return None, 'bytes is the walked file\'s size and fnv1a its 8 hex digits, as the walk printed them'
    if not (walk['point'] == '-' or walk['point'].isdigit() and int(walk['point']) > 0):
        return None, 'point is the point a walk failed at (from 1), or - for none'
    if (walk['result'] == 'failed') != (walk['point'] != '-'):
        return None, 'a failed walk names its point and only a failed one'
    if any(not walk[k] or len(walk[k]) > WALK_TEXT_MAX for k in ('place', 'why')):
        return None, 'place and why are each 1 to %d characters (- for none)' % WALK_TEXT_MAX
    if walk['result'] == 'intervened' and walk['why'] == '-':
        return None, 'an intervened walk names why'
    if walk['result'] == NOT_WALKED and walk['why'] == '-':
        return None, 'a session not walked names why'
    walk['bytes'] = int(walk['bytes'])
    walk['point'] = None if walk['point'] == '-' else int(walk['point'])
    return walk, None


def creditable(folder, walk_id):
    """True when a walk record of WALK_ID may be credited in FOLDER's walks.txt: an id of the range reserved for
    generated folders (waypoint_index.RESERVED_FROM and up) only in a generated folder (waypoint_index.generated),
    so a walk of a generated link is never credited to a route of the map. A writer of walks.txt asks this first."""
    return not waypoint_index.reserved(walk_id) or waypoint_index.generated(folder)


def read_walks(folder):
    """({id: [walk, ...] in the file's order}, [problem, ...]) of FOLDER/walks.txt; each walk {id, result, build, run,
    utc, line} (parse_walk; a v2 record also file, bytes, fnv1a, point, place, why). A line that is not a walk record
    is left out and named among the problems."""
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
        walk, why = parse_walk(line)
        if why:
            problems.append('%s line %d: %s' % (WALKS, n, why))
            continue
        if not creditable(folder, walk['id']):
            problems.append('%s line %d: %s is a generated walk\'s id (r%d and up) in a folder of routes: never '
                            'credited' % (WALKS, n, walk['id'], waypoint_index.RESERVED_FROM))
            continue
        walk['line'] = n
        walks.setdefault(walk['id'], []).append(walk)
    return walks, problems


def walk_line(record):
    """The v2 walks.txt line of RECORD ({id, result, build, run, utc, file, bytes, fnv1a, point, place, why}): blanks for
    TABs and line ends, point None as -, an empty place or why as -; ValueError when it would not read back."""
    cells = []
    for k in WALK_FIELDS:
        v = record.get(k)
        v = re.sub(r'[\t\r\n]+', ' ', '' if v is None else str(v)).strip()
        cells.append(v or ('-' if k in ('point', 'place', 'why') else ''))
    line = '\t'.join(cells)
    walk, why = parse_walk(line)
    if why:
        raise ValueError('a walk record of %s that would not read back: %s' % (record.get('id'), why))
    return line


def append_walks(folder, records):
    """Append RECORDS (walk_line) to FOLDER/walks.txt in one step (a whole new file put in place): the lines already
    there kept as they are, the v2 header first (a v1 header line made the v2 one). Every record is checked before
    anything is written. The lines written."""
    lines = [walk_line(r) for r in records]
    path = Path(folder) / WALKS
    try:
        old = path.read_text(encoding='utf-8').split('\n')
    except FileNotFoundError:
        old = []
    if old and old[-1] == '':
        old.pop()
    if old and old[0].rstrip('\r') == WALKS_HEADER_V1:
        old[0] = WALKS_HEADER
    if not old or not old[0].startswith('# walks v'):
        old.insert(0, WALKS_HEADER)
    tmp = Path(folder) / ('.%s.%d.tmp' % (WALKS, os.getpid()))
    tmp.write_text('\n'.join(old + lines) + '\n', encoding='utf-8', newline='\n')
    os.replace(tmp, path)
    return lines


def help_item(words):
    """The help item of WORDS (HELP_ITEM) exactly as with_help writes it into a record (its words with no tab, line end
    or ';', cut so the item fits WALK_TEXT_MAX); '' for none. The one formatter: a record's room for the rest is
    counted from it (tools/route_walks.py walk_records)."""
    words = re.sub(r'[\t\r\n;]+', ' ', words or '').strip()
    return HELP_ITEM % words[:WALK_TEXT_MAX - len(HELP_ITEM) - 2] if words else ''


def with_help(why, words):
    """WHY (a walk record's why, '' for none) with the help item of WORDS (help_item; '' or None: WHY as it is) after
    it: WHY cut first so the whole stays within WALK_TEXT_MAX and the item is never cut."""
    item = help_item(words)
    if not item:
        return why
    room = WALK_TEXT_MAX - len(item) - 2
    return '; '.join(x for x in (why[:room].rstrip('; ') if why else '', item) if x)


def walk_help(walk):
    """(help words, why without them) of a walk record WALK: the debug help its why names (HELP), None when it names
    none; the rest of its why, None when nothing is left."""
    why = walk.get('why') if walk and walk.get('why') not in (None, '', '-') else ''
    m = HELP.search(why)
    if not m:
        return None, why or None
    rest = (why[:m.start()] + why[m.end():]).strip('; ').strip()
    return m.group('help'), rest or None


def file_key(path):
    """(bytes, fnv1a) of the file at PATH as a walk prints them, None when it does not read."""
    try:
        raw = Path(path).read_bytes()
    except OSError:
        return None
    return len(raw), '%08x' % awpoint.fnv1a(raw)


def walk_status(walk, now):
    """(verified, in game words) of a route whose newest walk record is WALK (None: not walked) and whose file reads
    NOW (file_key) today."""
    if not walk:
        return False, 'not walked'
    on = 'on %s run %s %s' % (walk['build'], walk['run'], walk['utc'])
    if 'bytes' not in walk:                       # a v1 record: no bytes to compare
        return walk['result'] == 'passed', '%s %s' % (walk['result'], on)
    walked = (walk['bytes'], walk['fnv1a'])
    if walk['result'] == 'passed':
        helped, _ = walk_help(walk)
        how = 'passed with debug help (%s)' % helped if helped else 'passed'
        if now == walked:
            return True, '%s %s%s' % (how, on, ': the path verified, never the play' if helped else '')
        return False, '%s %s, but the file changed since (walked %d bytes fnv1a %s; now %s)' % (
            how, on, walked[0], walked[1], '%d bytes fnv1a %s' % now if now else 'it does not read')
    if walk['result'] == 'failed':
        return False, 'failed at point %d %s; at %s%s' % (walk['point'], on, walk['place'],
                                                           '' if walk['why'] == '-' else '; ' + walk['why'])
    if walk['result'] == NOT_WALKED:
        return False, 'not walked: a session %s ended before the walk began: %s; at %s' % (on, walk['why'],
                                                                                         walk['place'])
    return False, 'intervened %s: %s; at %s' % (on, walk['why'], walk['place'])


def newest_walk(records):
    """(walk, session) of a route's walk records RECORDS (in walks.txt's order; None or []: none): WALK the newest that
    walked (passed, failed or intervened), else the newest record, else None; SESSION the newest not walked record
    after WALK (a session that ended before its walk began), else None. A session that never walked says nothing of
    the path, so the verdict stays WALK's."""
    records = records or []
    walked = [w for w in records if w['result'] != NOT_WALKED]
    if not walked:
        return (records[-1] if records else None), None
    after = [w for w in records[records.index(walked[-1]) + 1:] if w['result'] == NOT_WALKED]
    return walked[-1], (after[-1] if after else None)


PLACE_GLOBAL = re.compile(r'\bExterior\b.*?\bglobal (-?\d+) (-?\d+) (-?\d+)')
WAYPOINT_OF = re.compile(r'\(waypoint (\d+) of (\d+)\)')
# the waypoint a failed walk was heading for, as its words give it: "point X Y Z (waypoint N of M)"
TARGET_POINT = re.compile(r'\bpoint (-?\d+) (-?\d+) (-?\d+) \(waypoint (\d+) of \d+\)')


def walk_mark(walk, now=None, points=None):
    """What the Map marks for a route whose newest walk record is WALK (None: not walked, no mark), whose file reads NOW
    (file_key) and holds POINTS points: {result, point, of, global, place, why, help, build, run, utc, changed}. HELP:
    the debug help the walk was run with (walk_help; None: none), WHY its why without it. GLOBAL: the
    X Y Z after "global" of an outdoor place (where the walk stopped or ended), else None; OF: the route's waypoints
    as the failed walk's words count them ("(waypoint N of M)" for its point), else POINTS; CHANGED: the file is no
    longer the one walked (a v2 record's bytes and FNV-1a; a v1 record has none to compare). The page draws it
    (amiwind-toolkit/map-core.js walkMark: a failed walk red over the route's colour and a red X where it stopped)."""
    if not walk or walk['result'] == NOT_WALKED:   # a session that never walked: nothing on the map to mark
        return None
    place = walk.get('place') if walk.get('place') not in (None, '', '-') else None
    helped, why = walk_help(walk)
    point = walk.get('point')
    g = PLACE_GLOBAL.search(place or '')
    of = next((int(m.group(2)) for m in WAYPOINT_OF.finditer(why or '') if point is None or int(m.group(1)) == point),
              None)
    # TARGET: the waypoint the failed walk did not reach, where its own words put it (the file as walked, which may
    # have changed since), so the Map can join the X to it
    target = next(([int(m.group(1)), int(m.group(2)), int(m.group(3))] for m in TARGET_POINT.finditer(why or '')
                   if point is None or int(m.group(4)) == point), None) if walk['result'] == 'failed' else None
    return {'result': walk['result'], 'point': point, 'of': of if of is not None else (points or None),
            'target': target,
            'global': [int(g.group(1)), int(g.group(2)), int(g.group(3))] if g else None, 'place': place, 'why': why,
            'help': helped, 'build': walk['build'], 'run': walk['run'], 'utc': walk['utc'],
            'changed': 'bytes' in walk and now != (walk['bytes'], walk['fnv1a'])}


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


def stray_items(points):
    """A first or last point of POINTS far off the rest (map_paths.stray_ends: a stray end) as "to look at" items:
    "point 1 stray end (90579 units from point 2)"."""
    return ['point %d stray end (%d units from point %d)' % (s['point'], s['length'], s['to'])
            for s in map_paths.stray_ends(points)]


def check_route(path, objects, switches=None, ground=None):
    """One route's map check: {map_check, walkable, look, steep, ends, points, lava_ground} for an .awpoint file PATH
    against OBJECTS (map_paths.object_rows; None: no map to check against), the switch table SWITCHES
    (route_switches.load; None: none): a gate passed without a USE of its switch is listed to look at, with or without
    a map; and the map's lava rock GROUND (map_paths.LavaGround, or None), said in the map check as information."""
    try:
        got = map_paths.parse_awpoint(Path(path).read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {'map_check': 'the file is missing', 'walkable': None, 'look': [], 'steep': [], 'ends': '-',
                'points': 0, 'lava_ground': []}
    except (OSError, ValueError, UnicodeDecodeError) as error:
        return {'map_check': 'not read: %s' % error, 'walkable': None, 'look': [], 'steep': [], 'ends': '-',
                'points': 0, 'lava_ground': []}
    points = map_paths.walked_points(got)      # each at its walked height: a deck's Z from its '# deck:' line
    out = {'steep': steep_legs(points, objects), 'points': len(points), 'under_deck': [], 'lava_ground': [],
           'ends': map_paths.find_line(got['find']) if got['find'] else 'no door (no FIND line)'}
    gates = switch_items(got, switches)
    strays = stray_items(points)
    if not objects:
        out.update(map_check='not checked: no map with its placed objects' +
                   ('; %d gate(s) passed without their switch' % len(gates) if gates else '') +
                   ('; %d stray end point(s)' % len(strays) if strays else ''),
                   walkable=None, look=strays + gates)
        return out
    hits = map_paths.crossings(points, objects)
    look = strays + look_items(hits) + gates
    under = sorted({h['leg'] + 1 for h in hits if h['why'] == UNDER_DECK})
    listed = {(h['id'], h['ref']) for h in hits if h['why'] != UNDER_DECK}
    text = 'no crossing to look at' if not look else '%d to look at' % len(look)
    if under:
        text += '; heights under a deck on leg%s %s' % ('s' if len(under) > 1 else '', legs_text(under))
    rock = map_paths.lava_ground_legs(points, ground)
    if rock:
        text += '; ' + map_paths.lava_ground_text(rock)
    out.update(look=look, under_deck=under, map_check=text, lava_ground=[leg['leg'] + 1 for leg in rock],
               walkable=sum(1 for o in map_paths.pieces_walked(points, objects) if (o['id'], o['ref']) not in listed))
    return out


def route_rows(folder, objects, switches=None, ground=None):
    """(rows, problems): one row per index line of FOLDER (in the index's order) with its check (check_route, against
    OBJECTS, the switch table SWITCHES and the lava rock GROUND), its walks and what replaces it: {id, file, title,
    verified, in_game, walk (the newest, or None), walk_mark (what the Map marks for it, walk_mark), map_check,
    walkable, look, steep, ends, lava_ground, replaced_by, retired}. A retired route (waypoint_index.retired: its file
    moved into retired/) keeps its row, its walks read from the moved file, with retired its record and no check.
    SWITCHES the switch table (route_switches.load; None: the repo's config/route-switches.json). Raises ValueError
    for an index that does not read (waypoint_index.read) or a switch table that is not one."""
    folder = Path(folder)
    switches = route_switches.load() if switches is None else switches
    rows = waypoint_index.read(folder)
    walks, problems = read_walks(folder)
    by = {r['replaces']: r['id'] for r in rows if r['replaces']}
    known = {r['id'] for r in rows}
    problems += ['%s: a walk of %s, which is not in the index' % (WALKS, k) for k in sorted(walks) if k not in known]
    gone = waypoint_index.retired(folder)
    out = []
    for r in rows:
        walk, session = newest_walk(walks.get(r['id']))
        moved = gone.get(r['id'])
        now = file_key(folder / (moved['moved'] if moved else r['file']))
        verified, in_game = walk_status(walk, now)
        if session:                 # a later session that ended before its walk began, said after the verdict
            in_game += '; then %s' % walk_status(session, now)[1]
        row = {'id': r['id'], 'file': r['file'], 'title': r['title'], 'replaced_by': by.get(r['id']), 'walk': walk,
               'verified': verified, 'in_game': in_game, 'retired': moved}
        if moved:
            # taken off the map (its file in retired/, waypoint_index.retired): listed, never checked or looked at
            row.update({'map_check': 'retired (%s)%s' % (moved['moved'], ': ' + moved['why'] if moved['why'] else ''),
                        'walkable': None, 'look': [], 'steep': [], 'ends': '-', 'points': 0, 'under_deck': [],
                        'lava_ground': [], 'walk_mark': None})
        else:
            row.update(check_route(folder / r['file'], objects, switches, ground))
            row['walk_mark'] = walk_mark(walk, now, row['points'])
        out.append(row)
    return out, problems


def checks_text(rows, problems, stamp):
    """The checks.txt text of ROWS (route_rows), written at STAMP."""
    lines = ['%s: written by tools/route_checks.py at %s, never by hand' % (HEADER, stamp),
             '# map check = each leg against the map\'s placed objects and the slope between the points\' own heights; '
             'it does not verify a route',
             '# verified = walked in the game to its end (the newest walk record in %s passed, on the bytes the file '
             'holds now); until then every route is NOT VERIFIED' % WALKS,
             '# with debug help = walked with the debug help its session declared or set up before the walk (god '
             'mode, raised stats, fights, smite): it verifies the path, never the play',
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
        if r.get('map_cells'):
            cells[4:8] = r['map_cells']
        lines.append('\t'.join(c.replace('\t', ' ').replace('\n', ' ') for c in cells))
    return '\n'.join(lines) + '\n'


def utc_stamp():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')


def old_map_cells(folder):
    """{id: (file, [map check, walkable pieces, to look at, steep legs])} of the checks.txt FOLDER holds now; {} when it
    holds none that reads."""
    try:
        text = (Path(folder) / CHECKS).read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError):
        return {}
    out = {}
    for line in text.split('\n'):
        cells = line.split('\t')
        if len(cells) == len(COLUMNS) and waypoint_index.ID.match(cells[0]):
            out[cells[0]] = (cells[1], cells[4:8])
    return out


def write(folder, objects, stamp=None, switches=None, ground=None, keep_map=False):
    """Write FOLDER/checks.txt (route_rows against OBJECTS, the switch table SWITCHES and the lava rock GROUND,
    checks_text) in one step (a whole new file put in place), then bring the inbox's finishing records up to date with
    it (refresh_done); its rows. KEEP_MAP, with no OBJECTS: each route's map check columns as the checks.txt there now
    has them for the same file (the page's check against the game map, which a walk record does not change), the map
    check of a route it does not hold made without a map."""
    folder = Path(folder)
    old = old_map_cells(folder) if keep_map and objects is None else {}
    rows, problems = route_rows(folder, objects, switches, ground)
    for r in rows:
        if r['id'] in old and old[r['id']][0] == r['file'] and not r.get('retired'):     # a retired one says so
            r['map_cells'] = old[r['id']][1]
    stamp = stamp or utc_stamp()
    text = checks_text(rows, problems, stamp)
    tmp = folder / ('.%s.%d.tmp' % (CHECKS, os.getpid()))
    tmp.write_text(text, encoding='utf-8', newline='\n')
    os.replace(tmp, folder / CHECKS)
    refresh_done(folder, rows, stamp)
    return rows


# ---- the finishing records (ITEM.done.json beside an inbox item) ----

def done_path(item):
    """The finishing record's path beside the inbox item ITEM (NAME.awpoint: NAME.done.json, as the Map reads it)."""
    item = Path(item)
    return item.with_name(item.name.rsplit('.', 1)[0] + DONE_SUFFIX)


def done_folders(folder):
    """The folders whose finishing records name FOLDER's index lines: FOLDER, and when it is an inbox's saved/ its
    sibling examples/ and paths/ (the items the routes were checked from)."""
    folder = Path(folder)
    out = [folder]
    if folder.name == 'saved':
        out += [folder.parent / k for k in DONE_FOLDERS if k != 'saved' and (folder.parent / k).is_dir()]
    return out


def current_of(rid, by):
    """The index line that stands for RID now: RID, or the line that replaces it, followed to the end (BY: {replaced id:
    the id replacing it})."""
    seen = {rid}
    while rid in by and by[rid] not in seen:
        rid = by[rid]
        seen.add(rid)
    return rid


def status_line(rid, rows, by):
    """The note's status line of a record of index line RID, from ROWS ({id: route_rows row})."""
    cur = current_of(rid, by)
    row = rows[cur]
    head = '' if cur == rid else 'replaced by its checked copy %s (%s), whose walks decide: ' % (cur, row['file'])
    if row['verified']:
        return STATUS + head + 'VERIFIED: walked in the game to its end (%s).' % row['in_game']
    return STATUS + head + 'NOT VERIFIED (%s): it counts as verified only when a walk in the game passes (saved/%s).' % (
        row['in_game'], WALKS)


def note_with_status(note, line):
    """NOTE with its status line (the last line, STATUS ...) put as LINE: an earlier status line, or the status words
    the record was first written with (OLD_STATUS), left out; the check's own words kept."""
    text = str(note or '')
    k = text.find('\n' + STATUS)
    if k >= 0:
        text = text[:k]
    elif text.startswith(STATUS):
        text = ''
    text = OLD_STATUS.sub('', text).rstrip()
    if text and text[-1] not in '.!?':
        text += '.'
    return (text + '\n' if text else '') + line


def done_update(doc, rows, by):
    """DOC (a finishing record whose result names an index line of ROWS) with its route's status now: result verified,
    in_game (the walks of the line that stands for it now), replaced_by, and the note's status line; DOC itself when it
    is not such a record."""
    result = doc.get('result') if isinstance(doc, dict) else None
    if doc.get('format') != DONE_FORMAT or not isinstance(result, dict) or result.get('index') not in rows:
        return doc
    rid = result['index']
    cur = current_of(rid, by)
    new = dict(doc)
    res = dict(result)
    res['verified'], res['in_game'] = rows[cur]['verified'], rows[cur]['in_game']
    if rid in by:
        res['replaced_by'] = by[rid]
    if cur != rid and cur != by.get(rid):
        res['stands_for_it'] = cur
    new['result'] = res
    new['note'] = note_with_status(doc.get('note'), status_line(rid, rows, by))
    return new


def write_done(path, doc):
    """DOC written at PATH in one step (a whole new file put in place), as the records are written: JSON, indent 1."""
    path = Path(path)
    tmp = path.with_name('.%s.%d.tmp' % (path.name, os.getpid()))
    tmp.write_text(json.dumps(doc, indent=1) + '\n', encoding='utf-8', newline='\n')
    os.replace(tmp, path)


def refresh_done(folder, rows=None, stamp=None):
    """Bring every finishing record of FOLDER's inbox (done_folders) whose result names an index line of FOLDER up to
    date with its route's status (done_update), each written only when it changed, with an updated stamp; ROWS: the
    route_rows of FOLDER (read when None). The paths written. A record that does not read is left as it is."""
    folder = Path(folder)
    if rows is None:
        rows = route_rows(folder, None)[0]
    by_id = {r['id']: r for r in rows}
    by = {r['id']: r['replaced_by'] for r in rows if r['replaced_by']}
    written = []
    for d in done_folders(folder):
        for f in sorted(d.glob('*' + DONE_SUFFIX)):
            try:
                if f.stat().st_size > DONE_MAX:
                    continue
                doc = json.loads(f.read_text(encoding='utf-8'))
            except (OSError, ValueError, UnicodeDecodeError):
                continue
            if not isinstance(doc, dict):
                continue
            new = done_update(doc, by_id, by)
            if new is doc or new == doc:
                continue
            new['updated'] = stamp or utc_stamp()
            write_done(f, new)
            written.append(f)
    return written


def map_objects(map_folder, surfaces=False):
    """The placed objects (map_paths.object_rows) of the game map in MAP_FOLDER (tools/game_map.py make), [] for a
    map made without them; a ValueError when it is no map. With SURFACES (the heights of points on decks, stairs and
    cantons: the start check, the deck marks) a ValueError too for a map that gives none of them (map_paths.
    surface_problem: made before tools/game_map.py read them from the collision, or without its placed objects),
    never its objects' tops or the land under them in their place."""
    folder = Path(map_folder)
    try:
        index = json.loads((folder / 'index.json').read_text(encoding='utf-8'))
        f = folder / index['root'] / index['layers']['objects']
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise ValueError('%s is not a game map (%s)' % (folder, error)) from None
    if surfaces:
        why = map_paths.surface_problem(index)
        if why is None and not f.is_file():
            why = 'the map %s was made without its placed objects (no %s)' % (index.get('id'), f.name)
        if why:
            raise ValueError('%s: %s' % (folder, why))
    if not f.is_file():
        return []
    return map_paths.object_rows(json.loads(f.read_text(encoding='utf-8')))


class MapGround:
    """The land's height and the water's level of the game map in MAP_FOLDER, read without numpy: the land bilinear
    between the 128-unit points of the map's heights files (tools/game_map.py LandHeights' rule; None where the map
    has no land), the water each exterior cell's own (names.json, its CELL WHGT) else the map's sea level (the Map
    page's rule). land(x, y) and water(x, y) are what map_paths.point_surface, floors_at and start_check read."""

    VERTS, VERTEX, CELL = 65, 128, 8192

    def __init__(self, map_folder):
        folder = Path(map_folder)
        try:
            index = json.loads((folder / 'index.json').read_text(encoding='utf-8'))
            self.root = folder / index['root']
            self.heights = index['layers']['heights']
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise ValueError('%s is not a game map (%s)' % (folder, error)) from None
        self.sea = float(index.get('sea_level') or 0.0)
        self.cells, self.waters = {}, {}
        try:
            names = json.loads((self.root / index['layers']['names']).read_text(encoding='utf-8'))
            for c in names.get('cells') or []:
                if isinstance(c.get('water'), (int, float)):
                    self.waters[tuple(c['cell'])] = float(c['water'])
        except (OSError, ValueError, KeyError, TypeError):
            pass

    def grid(self, cx, cy):
        if (cx, cy) not in self.cells:
            import struct
            f = self.root / self.heights.replace('{x}', str(cx)).replace('{y}', str(cy))
            n = self.VERTS * self.VERTS
            data = f.read_bytes() if f.is_file() else b''
            self.cells[cx, cy] = struct.unpack('<%df' % n, data) if len(data) == 4 * n else None
        return self.cells[cx, cy]

    def land(self, x, y):
        cx, cy = math.floor(x / self.CELL), math.floor(y / self.CELL)
        h = self.grid(cx, cy)
        if h is None:
            return None
        u, v = (x - cx * self.CELL) / self.VERTEX, (y - cy * self.CELL) / self.VERTEX
        i, j = min(int(u), self.VERTS - 2), min(int(v), self.VERTS - 2)
        fu, fv, n = u - i, v - j, self.VERTS
        return (h[j * n + i] * (1 - fu) * (1 - fv) + h[j * n + i + 1] * fu * (1 - fv) + h[(j + 1) * n + i] *
                (1 - fu) * fv + h[(j + 1) * n + i + 1] * fu * fv)

    def water(self, x, y):
        return self.waters.get((math.floor(x / self.CELL), math.floor(y / self.CELL)), self.sea)


def map_lava_ground(map_folder):
    """The lava rock ground (map_paths.LavaGround) of the game map in MAP_FOLDER, or None (a map made without it)."""
    folder = Path(map_folder)
    try:
        index = json.loads((folder / 'index.json').read_text(encoding='utf-8'))
        return map_paths.lava_ground_of(index, folder / index['root'])
    except (OSError, ValueError, KeyError, TypeError):
        return None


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
        rows = write(a.folder, objects, switches=route_switches.load(a.switches),
                     ground=map_lava_ground(a.map) if a.map else None)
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
