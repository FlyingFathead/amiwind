#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The path files of the Toolkit's Map page (amiwind-toolkit/map.html): read, written and checked here, the same rules as
the page's own (amiwind-toolkit/map-core.js; tests/test_map_paths.py and tests/test_toolkit_map.js hold both to them).

THREE KINDS OF FILE, KEPT APART (an intended route is never mixed with movement that was recorded):
  NAME.awpoint   a route to walk (dbg goto waypoint NAME), plain text, read here by the rules of the engine's own reader
                 (engine/aga/src/aw_route_rules.c AW_WaypointReadLine; docs/FS-UAE-DEVELOPMENT.md "Waypoint files"),
                 written as the page writes it:
                   AWPOINT 1                        the first line, exactly
                   TITLE Seyda Neen to Pelagiad using regular roads
                                                    optional, at most one, before the first point: 1 to 80 printable
                                                    ASCII characters the engine prints when the route starts and ends
                   # from: Seyda Neen               comments (never shown): the page writes its own here, and an
                   # name=seyda-neen-to-pelagiad colour=#4da3ff     example's from, to and drawn by rows
                   EXTERIOR                         the place (or INTERIOR "MAP": a room's map, 1 to 39 bytes, the
                                                    points in its own units)
                   FOLLOWGROUND on                  optional, at most one, after the place and before the first point
                                                    (absent means on): on, the walker keeps to the ground (or swims
                                                    where the ground is under water) and each point's Z is the surface
                                                    there, filled in by the Map; off, each point's Z is its own
                   -14416 -18800 379                one point a line: X Y Z, signed whole numbers of up to 7 digits,
                                                    the original's global units outdoors (the debug HUD's GLOBAL;
                                                    X east, Y north, Z the height)
                   # deck: bridge ref 32858 ex_hlaalu_bridge_06 z 864
                                                    the deck the point before it is walked on (deck_mark: its kind,
                                                    reference and record, then z and the Z of the deck's walking
                                                    surface there): a follow-ground point on a bridge, a dock, a
                                                    platform, a walkway or a canton. The point's own line stays as
                                                    drawn (a route drawn before the map knew the deck has the land or
                                                    the water under it there); the walk tools, the checks and the Map
                                                    take the deck's Z (walked_z; mark_decks). The engine passes
                                                    comments by. A mark without z (written before the mark carried
                                                    it) leaves the point's own Z the one walked
                   # comment: the reeds hide a ledge, keep left
                                                    the maintainer's comment on the point before it, for the reader of
                                                    the file (never shown in the game: the engine passes comments by);
                                                    a long one goes on in '# comment+ ' lines, a second line of it
                                                    starts its own '# comment: ' line (note_lines; up to 1000
                                                    characters a point)
                   NOTE needs a swim or water walking to cross here
                                                    a note of the point before it (up to 4 a point, each 1 to 120
                                                    printable ASCII characters); the engine prints it in the console
                                                    when the walker reaches that point
                   FIND door ref 113864             optional, at most one, after the last point (only comments after
                                                    it): who or what to find there, FIND npc RECORD, FIND npc ref N,
                                                    FIND door RECORD, FIND door ref N (a record id with a blank in
                                                    double quotes)
                 A line is at most 128 bytes and holds no control character but a tab; a blank line or a comment
                 passes anywhere; at least one point, 4096 at most.
  NAME.json      the page's own editable save, format aw-map-path-1: the name, the time it was made, the map it was
                 drawn on (the map's id), its colour, its kind (manual: drawn by hand; assisted: planned between
                 destinations against a build's world; recorded: imported from a recorded walk) and its points, each
                 {"g": [x, y, z], "cell": [cx, cy], "local": [lx, ly, lz], "zsrc": "own" | "land" | "floor" |
                 "water" | "world", "notes": ["...", ...], "comment": "...", "deck": "..."} (the notes as in the
                 .awpoint; the comment the point's '# comment:' lines; water: a swim point, its Z the water's level;
                 world: a point placed on a bridge, dock or walkway, its Z the piece's walking surface until Validate
                 writes the build's; deck: the piece a follow-ground point is walked on and the Z of its walking
                 surface there, its '# deck:' line, the point's own Z kept as drawn), "note": the path's own
                 comment ('# note:' lines in the head), "followground": true | false and "find": {kind, record | ref}
                 or absent.
  NAME.route     a recorded walk (dbg route record NAME in the game; schema "aw-route 1",
                 engine/aga/src/aw_route_rules.h): read only, never written here. It is drawn as recorded movement, and
                 an intended route made from it (simplify(), then awpoint_text) is a new file.
A run's trail (format aw-run-trail-1, a run folder's trail.json) is read the same way: recorded movement.

THE NUMBERS the steepness check uses are the engine's: AW_WALKABLE_Z 0.69 (engine/aga/src/quakedef.h; tools/player_hull.py
WALKABLE_Z), the steepest ground a walker stands on, a rise of sqrt(1 - 0.69^2) / 0.69 = 1.0487 per unit of run (46.4
degrees); and a step of STEP_HEIGHT 8.5 map units, 34 global units, which is climbed whatever the run.
"""
import json
import math
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'tools', ROOT / 'src'):      # src first: tools/mwad.py is not the mwad package
    if str(_p) in sys.path:
        sys.path.remove(str(_p))
    sys.path.insert(0, str(_p))

from player_hull import MAXS, MINS, STEP_HEIGHT, WALKABLE_Z  # noqa: E402

CELL = 8192
MAP_SCALE = 0.25                     # map (engine) units per global unit
STEP_UNITS = STEP_HEIGHT / MAP_SCALE  # 34 global units
SLOPE_RISE = math.sqrt(1 - WALKABLE_Z * WALKABLE_Z) / WALKABLE_Z
AWPOINT_MAGIC = 'AWPOINT 1'
PATH_FORMAT = 'aw-map-path-1'
ROUTE_SCHEMA = 'aw-route 1'
TRAIL_FORMAT = 'aw-run-trail-1'
NAME = re.compile(r'^[A-Za-z0-9_-]{1,39}$')         # a waypoint file's name (aw_route_rules.h AW_WAYPOINT_NAME 40)
ROUTE_NAME = re.compile(r'^[A-Za-z0-9_-]{1,31}$')   # a recorded walk's name (AW_ROUTE_NAME 32)
COLOUR = re.compile(r'^#[0-9A-Fa-f]{6}$')
KINDS = ('manual', 'assisted', 'recorded')
ZSRC = ('own', 'land', 'floor', 'water', 'world')   # where a point's Z came from (water: a follow-ground swim point;
#   world: on a deck, its top as the map reads it until Validate gives the build's height, which is then 'floor')
DECK_ZSRC = ('land', 'water', 'world')  # the follow-ground points a deck mark is kept on (mark_decks): never a height
#   the build gave (floor) or a point's own
MAX_POINTS = 4096                    # points of one path at most (AW_WAYPOINT_POINTS)
MAX_COORD = 10 ** 7                  # a coordinate has 7 digits at most (AW_WAYPOINT_DIGITS)
MAX_TEXT = 1 << 20                   # an .awpoint's text at most (4096 points with their notes)
MAX_LINE = 128                       # bytes of one line at most (AW_WAYPOINT_LINE)
MAP_MAX = 39                         # bytes of an INTERIOR "MAP" at most (AW_ROUTE_MAP 40)
MAX_NOTES = 4                        # notes on one point at most
MAX_NOTE = 120                       # characters in one note at most (printable ASCII)
NOTE = re.compile(r'^[\x20-\x7e]{1,%d}$' % MAX_NOTE)
MAX_TITLE = 80                       # characters in a route's title at most (printable ASCII)
TITLE = re.compile(r'^[\x20-\x7e]{1,%d}$' % MAX_TITLE)
MAX_FREE_NOTE = 4000                 # characters of the path's own note ('# note:' lines) at most
MAX_COMMENT = 1000                   # characters of one point's comment ('# comment:' lines) at most
COMMENT = 'comment'                  # the label of a point's comment lines


def clean_comment(text):
    """A point's comment checked: None or blank is none; else the text with each line's end blanks and the whole
    text's outer blank lines taken off (so no written line ends in a blank), at most MAX_COMMENT characters, no
    control character but a tab and a line end; a ValueError otherwise."""
    if text is None:
        return None
    if not isinstance(text, str):
        raise ValueError('a comment is a text')
    lines = [line.rstrip(' \t') for line in text.replace('\r\n', '\n').replace('\r', '\n').split('\n')]
    text = '\n'.join(lines).strip('\n')
    if not text.strip():
        return None
    if any((ord(c) < 32 and c not in '\t\n') or ord(c) == 127 for c in text):
        raise ValueError('a comment holds no control character but a tab')
    if len(text) > MAX_COMMENT:
        raise ValueError('a comment is at most %d characters' % MAX_COMMENT)
    return text


def clean_title(title):
    """A route's title checked: None or empty is none; else 1 to MAX_TITLE printable ASCII characters (its ends
    trimmed); a ValueError otherwise."""
    if title is None:
        return None
    text = title.strip() if isinstance(title, str) else None
    if text is None:
        raise ValueError('a title is a text')
    if not text:
        return None
    if not TITLE.match(text):
        raise ValueError('a title is 1 to %d printable ASCII characters' % MAX_TITLE)
    return text


CLIMB = 256                         # a leg that climbs or drops this much or more is labelled with its rise
PROFILE_STEP = 64.0                  # units between two samples of the elevation profile
STEEP_RUN = 128.0                    # a slope is judged over at least this run (two land squares' worth of samples)


def clean_name(name, rule=NAME, most=39):
    """NAME if it is 1 to 39 of A-Z a-z 0-9 - _ (a waypoint file's name, AW_WAYPOINT_NAME), else ValueError."""
    if not isinstance(name, str) or not rule.match(name):
        raise ValueError('a name is 1 to %d of A-Z a-z 0-9 - _' % most)
    return name


def comment_line(text):
    """'# TEXT' as one line of at most MAX_LINE bytes (its UTF-8 bytes; cut at a character), line ends taken out."""
    body = '# ' + str(text).replace('\r', ' ').replace('\n', ' ').replace('\t', ' ').strip()
    body = ''.join(c for c in body if ord(c) >= 32 and ord(c) != 127)
    while len(body.encode('utf-8')) > MAX_LINE:
        body = body[:-1]
    return body


def note_lines(label, text):
    """A free text kept word for word in comment lines of at most MAX_LINE bytes: each line of TEXT starts a
    '# LABEL: ' line, and what does not fit goes on in '# LABEL+ ' lines, joined back with nothing between
    (read_note). A tab is kept (the engine passes it); another control character is written as its \\xNN escape. A
    line is counted in its UTF-8 bytes, as the engine counts them. A line that goes on is never cut after a blank (the
    blanks start the next line), and an empty line of TEXT is '# LABEL:', so a written line ends in a blank only
    where TEXT's own line does (or a run of blanks is longer than a line)."""
    out = []
    for line in str(text).replace('\r\n', '\n').replace('\r', '\n').split('\n'):
        line = ''.join(c if c == '\t' or (ord(c) >= 32 and ord(c) != 127) else '\\x%02x' % ord(c) for c in line)
        head = '# %s: ' % label
        while True:
            room, cut = MAX_LINE - len(head.encode('utf-8')), 0
            for k in range(len(line) + 1):
                if len(line[:k].encode('utf-8')) > room:
                    break
                cut = k
            back = cut
            while cut < len(line) and back > 0 and line[back - 1] in ' \t':
                back -= 1
            cut = back or cut
            out.append(head + line[:cut] if cut else head.rstrip())
            line = line[cut:]
            head = '# %s+ ' % label
            if not line:
                break
    return out


def read_note(comments, label):
    """The text note_lines wrote under LABEL, from a file's comment bodies (each without its '#' and the one blank
    after it, its other blanks kept: comment_body), or None."""
    lines = []
    for c in comments:
        if c.startswith(label + ': ') or c == label + ':':
            lines.append(c[len(label) + 2:])
        elif c.startswith(label + '+ ') and lines:
            lines[-1] += c[len(label) + 2:]
    return '\n'.join(lines) if lines else None


def comment_body(p):
    """A comment line P (its leading blanks already off) as note_lines wrote it: without its '#' and the one blank
    after it; the text's own blanks kept, at both ends."""
    body = p[1:]
    return body[1:] if body.startswith(' ') else body


def is_label_line(body, label):
    """BODY (comment_body) is one of LABEL's lines: 'LABEL: ', 'LABEL:' or 'LABEL+ '."""
    return body.startswith(label + ': ') or body == label + ':' or body.startswith(label + '+ ')


def cell_of(x, y):
    return [math.floor(x / CELL), math.floor(y / CELL)]


def cell_local(x, y, z):
    """The engine's local coordinates of a global point in its cell's frame (tools/chim/regions.py frame_row: a cell
    frame's origin is the cell's centre, z 0; local = (global - origin) x 0.25). A build that puts the point in a
    town's or a region's frame shows other local numbers on its HUD (their origins are their own)."""
    cx, cy = cell_of(x, y)
    return [(x - (cx * CELL + CELL / 2)) * MAP_SCALE, (y - (cy * CELL + CELL / 2)) * MAP_SCALE, z * MAP_SCALE]


def _int(v):
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
        raise ValueError('a coordinate is a finite number')
    n = int(math.floor(v + 0.5))         # half up, as the page's Math.round (map-core.js gameUnits)
    if abs(n) >= MAX_COORD:
        raise ValueError('a coordinate is out of range')
    return n


def _comment(text):
    text = str(text).replace('\r', ' ').replace('\n', ' ').strip()
    return text[:240]


def clean_notes(notes):
    """A point's notes checked: at most MAX_NOTES, each 1 to MAX_NOTE printable ASCII characters (its ends trimmed);
    a ValueError otherwise."""
    if notes is None:
        return []
    if not isinstance(notes, (list, tuple)):
        raise ValueError('notes are a list of texts')
    out = []
    for note in notes:
        text = note.strip() if isinstance(note, str) else None
        if not text:
            continue
        if not NOTE.match(text):
            raise ValueError('a note is 1 to %d printable ASCII characters' % MAX_NOTE)
        out.append(text)
    if len(out) > MAX_NOTES:
        raise ValueError('a point has at most %d notes' % MAX_NOTES)
    return out


NODE = re.compile(r'^(door|place|transport|aw|path|pin):[\x20-\x7e]{1,100}$')


def clean_node(node):
    """A point's node (the marker it was snapped to on the Map page, kept so the route is joined to it): KIND:ID,
    KIND one of door (a door's reference), place (a named place), transport (a travel service's reference), aw (an
    AmiWind debug command), path (another path's point), pin; ID 1 to 100 printable ASCII characters. None for none."""
    if node is None or node == '':
        return None
    if not isinstance(node, str) or not NODE.match(node.strip()):
        raise ValueError('a node is KIND:ID (door, place, transport, aw, path or pin; 1 to 100 printable ASCII)')
    return node.strip()


DECK_MARK = re.compile(r'^([a-z_]{1,16}) ref ([0-9]{1,9}) ([\x21-\x7e][\x20-\x7e]{0,63}?)(?: z ([+-]?[0-9]{1,7}))?$')


def deck_mark(o, z=None):
    """The mark of a point a follow-ground path walks on the deck O (object_rows: a bridge, a dock, a platform, a
    walkway, a canton walked on; deck_at): 'KIND ref N RECORD z Z', its kind, its reference number (0 unknown), its
    record id (printable ASCII, at most 64 characters) and Z, the height of its walking surface under the point
    (whole global units; without Z, no ' z' part), written in the point's '# deck:' line (clean_deck)."""
    ident = ''.join(c if ' ' <= c <= '~' else '?' for c in str(o['id'])).strip()[:64].strip() or '?'
    return clean_deck('%s ref %d %s%s' % (o['kind'] if re.match(r'^[a-z_]{1,16}$', str(o['kind'])) else 'other',
                                          max(0, int(o.get('ref') or 0)), ident,
                                          '' if z is None else ' z %d' % _int(z)))


def clean_deck(mark):
    """A point's deck mark (deck_mark), its '# deck:' line after the point in an .awpoint: the deck the point is walked
    on and its walking surface's Z there, for the walk tools, the route checks and the Map (the engine passes comments
    by). None for none; a ValueError for another text. A mark without its ' z Z' (written before the mark carried
    it) is still a mark: deck_z gives None for it."""
    if mark is None or mark == '':
        return None
    if not isinstance(mark, str) or not DECK_MARK.match(mark.strip()):
        raise ValueError('a deck mark is KIND ref N RECORD z Z (a kind, a reference number, a record id of 1 to 64 '
                         'printable ASCII, the Z of its walking surface)')
    return mark.strip()


def deck_z(mark):
    """The Z of the walking surface a point's deck MARK carries (its ' z Z'), or None: no mark, or a mark without it."""
    m = DECK_MARK.match(mark.strip()) if isinstance(mark, str) else None
    return int(m.group(4)) if m and m.group(4) is not None else None


def deck_name(mark):
    """A deck MARK without its ' z Z': 'KIND ref N RECORD', which deck it is (None for no mark)."""
    m = DECK_MARK.match(mark.strip()) if isinstance(mark, str) else None
    return '%s ref %s %s' % m.group(1, 2, 3) if m else None


def walked_z(z, mark, followground=True):
    """The height a follow-ground point at its own (drawn) Z with its deck MARK is walked at: the Z of the deck's
    walking surface the mark carries (deck_z), else its own Z. With follow ground off every point's Z is its own."""
    w = deck_z(mark) if followground else None
    return z if w is None else w


def walked_points(got):
    """The points [x, y, z] of a path as they are walked, each Z walked_z's: GOT a parsed .awpoint (parse_awpoint:
    points, decks, followground) or a page save (check_path: points with g and deck, followground). The points' own
    Z, as drawn, are never changed: the list is a new one."""
    ground = got.get('followground', True)
    if got.get('points') and isinstance(got['points'][0], dict):
        return [[p['g'][0], p['g'][1], walked_z(p['g'][2], p.get('deck'), ground)] for p in got['points']]
    decks = got.get('decks') or [None] * len(got['points'])
    return [[p[0], p[1], walked_z(p[2], d, ground)] for p, d in zip(got['points'], decks)]


FOLLOWGROUND = 'FOLLOWGROUND'        # after the place, before the first point. on (absent means on): every point a
#                                      walk point on the surface, its Z the ground's (or the water's, a swim point)
#                                      height; off: each point's Z its own (the game reads that once fly legs land)
FIND_KINDS = ('npc', 'door')         # what a FIND line looks for after the last point
FIND_RECORD = re.compile(r'^[\x20\x21\x23-\x7e]{1,64}$')     # a record id: printable ASCII, no double quote
FIND_REF = re.compile(r'^[0-9]{1,10}$')
FIND_REF_MAX = 0xffffffff


def clean_find(find):
    """A path's end (FIND, after its last point: who or what to find once the last point is reached), checked:
    {'kind': 'npc' or 'door', 'record': a record id} or {'kind', 'ref': a placed reference's number}; None for none;
    a ValueError otherwise. A record id is 1 to 64 printable ASCII characters without a double quote; a reference a
    whole number 1 to 4294967295."""
    if find is None or find == {}:
        return None
    if not isinstance(find, dict) or find.get('kind') not in FIND_KINDS:
        raise ValueError('FIND looks for an npc or a door')
    has_record, has_ref = find.get('record') not in (None, ''), find.get('ref') not in (None, '')
    if has_record == has_ref:
        raise ValueError('FIND names its target: a record id or a reference (ref N), one of them')
    if has_ref:
        ref = find['ref']
        if isinstance(ref, str) and FIND_REF.match(ref):
            ref = int(ref)
        if not isinstance(ref, int) or isinstance(ref, bool) or not 1 <= ref <= FIND_REF_MAX:
            raise ValueError('a FIND reference is a whole number 1 to %d' % FIND_REF_MAX)
        return {'kind': find['kind'], 'ref': ref}
    record = find['record'].strip(' \t') if isinstance(find['record'], str) else None
    if not record or not FIND_RECORD.match(record):
        raise ValueError('a FIND record id is 1 to 64 printable ASCII characters without a double quote')
    return {'kind': find['kind'], 'record': record}


def find_line(find):
    """The FIND line of a checked end (clean_find): FIND KIND RECORD, FIND KIND "RECORD" when it holds a blank (as the
    console takes such an id) or is the word ref, or FIND KIND ref REFERENCE."""
    if 'ref' in find:
        return 'FIND %s ref %d' % (find['kind'], find['ref'])
    record = find['record']
    if ' ' in record or '\t' in record or record == 'ref':
        record = '"%s"' % record
    return 'FIND %s %s' % (find['kind'], record)


def parse_find(text):
    """The end a FIND line's TEXT (what follows FIND) names: {'kind', 'record'} or {'kind', 'ref'}; a ValueError
    saying what is wrong (an unknown kind, no target, a bad reference or record id)."""
    words = text.split(None, 1)
    if not words:
        raise ValueError('a FIND without its kind and target (FIND npc RECORD, FIND npc ref REFERENCE, FIND door ...)')
    kind = words[0]
    if kind not in FIND_KINDS:
        raise ValueError('an unknown FIND kind %r (npc or door)' % kind[:20])
    rest = words[1].strip(' \t') if len(words) > 1 else ''
    if not rest:
        raise ValueError('FIND %s without its target (a record id, or ref and a reference)' % kind)
    if rest == 'ref' or rest.startswith(('ref ', 'ref\t')):
        ref = rest[3:].strip(' \t')
        if not ref:
            raise ValueError('FIND %s ref without its reference' % kind)
        if not FIND_REF.match(ref) or not 1 <= int(ref) <= FIND_REF_MAX:
            raise ValueError('a bad FIND reference %r (a whole number 1 to %d)' % (ref[:20], FIND_REF_MAX))
        return {'kind': kind, 'ref': int(ref)}
    if rest.startswith('"'):
        if len(rest) < 3 or not rest.endswith('"') or '"' in rest[1:-1]:
            raise ValueError('a quoted FIND record id is "ID", one pair of quotes around it')
        record = rest[1:-1]
    elif any(c in rest for c in ' \t"'):
        raise ValueError('a FIND record id with a blank is quoted: FIND npc "caius cosades"')
    else:
        record = rest
    return clean_find({'kind': kind, 'record': record})


MAX_USES = 4                         # USE lines before one point at most (AW_WAYPOINT_USES; ROUTE-SWITCH-PRESS-77)


def clean_use(use):
    """A switch used on the way to a point (USE, before that point; ROUTE-SWITCH-PRESS-77), checked: {'ref': a placed
    reference's number} or {'record': an activator's record id}; a ValueError otherwise (the record id and the reference
    as a FIND's, clean_find)."""
    if not isinstance(use, dict):
        raise ValueError('a USE names its switch: {"ref": N} or {"record": ID}')
    has_record, has_ref = use.get('record') not in (None, ''), use.get('ref') not in (None, '')
    if has_record == has_ref:
        raise ValueError('a USE names its switch: a record id or a reference (ref N), one of them')
    if has_ref:
        ref = use['ref']
        if isinstance(ref, str) and FIND_REF.match(ref):
            ref = int(ref)
        if not isinstance(ref, int) or isinstance(ref, bool) or not 1 <= ref <= FIND_REF_MAX:
            raise ValueError('a USE reference is a whole number 1 to %d' % FIND_REF_MAX)
        return {'ref': ref}
    record = use['record'].strip(' \t') if isinstance(use['record'], str) else None
    if not record or not FIND_RECORD.match(record):
        raise ValueError('a USE record id is 1 to 64 printable ASCII characters without a double quote')
    return {'record': record}


def clean_uses(uses):
    """A point's USE lines (clean_use each), at most MAX_USES; [] for none."""
    if uses is None:
        return []
    if not isinstance(uses, list) or len(uses) > MAX_USES:
        raise ValueError('a point has at most %d USE lines' % MAX_USES)
    return [clean_use(u) for u in uses]


def use_line(use):
    """The USE line of a checked switch (clean_use): USE ref REFERENCE, USE activator RECORD, or USE activator "RECORD"
    when it holds a blank or is the word ref."""
    if 'ref' in use:
        return 'USE ref %d' % use['ref']
    record = use['record']
    if ' ' in record or '\t' in record or record == 'ref':
        record = '"%s"' % record
    return 'USE activator %s' % record


def parse_use(text):
    """The switch a USE line's TEXT (what follows USE) names: {'ref'} or {'record'}; a ValueError saying what is wrong."""
    words = text.split(None, 1)
    if not words or words[0] not in ('ref', 'activator'):
        raise ValueError('USE ref N or USE activator TARGET: what is used first')
    rest = text
    if words[0] == 'activator':
        rest = words[1].strip(' \t') if len(words) > 1 else ''
        if not rest:
            raise ValueError('USE activator without its target (a record id, an id in quotes, or ref N)')
    if rest == 'ref' or rest.startswith(('ref ', 'ref\t')):
        ref = rest[3:].strip(' \t')
        if not FIND_REF.match(ref) or not 1 <= int(ref) <= FIND_REF_MAX:
            raise ValueError('USE ref N, a reference of 1 to 10 digits, above 0')
        return {'ref': int(ref)}
    if rest.startswith('"'):
        if len(rest) < 3 or not rest.endswith('"') or '"' in rest[1:-1]:
            raise ValueError('a quoted USE record id is "ID", one pair of quotes around it')
        record = rest[1:-1]
    elif any(c in rest for c in ' \t"'):
        raise ValueError('a USE record id with a blank is quoted: USE activator "a switch"')
    else:
        record = rest
    return clean_use({'record': record})


def awpoint_text(points, name=None, colour=None, comments=(), place=None, notes=None, title=None, head=(),
                 nodes=None, find=None, followground=True, point_comments=None, decks=None, uses=None, places=None):
    """The .awpoint text of POINTS ([x, y, z] global units). PLACE None is EXTERIOR; ('INTERIOR', 'MAP') a room.
    NOTES: one list of note texts per point (or None), written as NOTE lines after their point. NODES: one node per
    point (clean_node, or None), written as a '# node: KIND:ID' comment right after its point (the engine passes
    comments by). DECKS: one deck mark per point (clean_deck, or None), its '# deck:' line after the point and its
    node; only with FOLLOWGROUND on. POINT_COMMENTS: one comment per point (clean_comment, or None), written in
    '# comment:' lines (note_lines) after its point, its node and its deck, before its notes. TITLE: the route's
    title, the line after AWPOINT 1.
    HEAD: comment lines written as they are
    (note_lines), first; then the name and colour, then COMMENTS, one line each (comment_line); then the place.
    FIND (clean_find): the line after the last point (and its notes) naming who or what to find there.
    FOLLOWGROUND on (FOLLOWGROUND True: the points' Z the ground's height, a note) or off (their Z their own), always
    written, the line after the place. USES (ROUTE-SWITCH-PRESS-77): one list of switches per point (clean_uses, or
    None), written as USE lines right before their point (after the point before it and its notes). PLACES: the
    places picked for its fields (clean_places; MAP-SAVE-PICKED-PLACES-77), one '# FIELD place:' row each
    (place_line), after HEAD."""
    if not points:
        raise ValueError('a path has at least one point')
    if len(points) > MAX_POINTS:
        raise ValueError('a path has at most %d points' % MAX_POINTS)
    if place is None:
        where = 'EXTERIOR'
    else:
        room = str(place[1])
        if place[0] != 'INTERIOR' or not room or '"' in room or any(ord(c) < 32 for c in room) or \
                len(room.encode('utf-8')) > MAP_MAX:
            raise ValueError('an interior is INTERIOR "MAP": its map, 1 to %d bytes, no quote' % MAP_MAX)
        where = 'INTERIOR "%s"' % room
    lines = [AWPOINT_MAGIC]
    title = clean_title(title)
    if title:
        lines.append('TITLE ' + title)
    for h in head:
        if not h.startswith('#') or len(h.encode('utf-8')) > MAX_LINE or any(ord(c) < 32 and c != '\t' for c in h):
            raise ValueError('a head line is a comment of at most %d bytes' % MAX_LINE)
        lines.append(h)
    lines.extend(place_line(p) for p in clean_places(places))
    meta = []
    if name is not None:
        meta.append('name=' + clean_name(name))
    if colour is not None:
        if not COLOUR.match(colour):
            raise ValueError('a colour is #rrggbb')
        meta.append('colour=' + colour.lower())
    if meta:
        lines.append('# ' + ' '.join(meta))
    lines.extend(comment_line(c) for c in comments if _comment(c))
    lines.append(where)
    lines.append('%s %s' % (FOLLOWGROUND, 'on' if followground else 'off'))
    if notes is not None and len(notes) != len(points):
        raise ValueError('one list of notes per point')
    if nodes is not None and len(nodes) != len(points):
        raise ValueError('one node (or None) per point')
    if decks is not None and len(decks) != len(points):
        raise ValueError('one deck mark (or None) per point')
    if point_comments is not None and len(point_comments) != len(points):
        raise ValueError('one comment (or None) per point')
    if uses is not None and len(uses) != len(points):
        raise ValueError('one list of USE lines (or None) per point')
    for k, p in enumerate(points):
        if len(p) < 3:
            raise ValueError('a point is X Y Z')
        lines.extend(use_line(u) for u in clean_uses(uses[k] if uses else None))
        lines.append('%d %d %d' % (_int(p[0]), _int(p[1]), _int(p[2])))
        node = clean_node(nodes[k]) if nodes else None
        if node:
            lines.append('# node: ' + node)
        deck = clean_deck(decks[k]) if decks and followground else None
        if deck:
            lines.append('# deck: ' + deck)
        remark = clean_comment(point_comments[k]) if point_comments else None
        if remark:
            lines.extend(note_lines(COMMENT, remark))
        lines.extend('NOTE ' + n for n in clean_notes(notes[k] if notes else None))
    find = clean_find(find)
    if find:
        line = find_line(find)
        if len(line.encode('utf-8')) > MAX_LINE:
            raise ValueError('the FIND line is longer than a waypoint line (%d bytes)' % MAX_LINE)
        lines.append(line)
    text = '\n'.join(lines) + '\n'
    if len(text) > MAX_TEXT:
        raise ValueError('an .awpoint is at most %d bytes (shorten the comments)' % MAX_TEXT)
    return text


def _word_text(p, word):
    """P is WORD alone or WORD, blanks and a text: the text without its outer blanks; None for another word."""
    if not p.startswith(word):
        return None
    t = p[len(word):]
    if t and t[0] not in ' \t':
        return None
    return t.strip(' \t')


POINT_LINE = re.compile(r'^([+-]?\d{1,7})[ \t]+([+-]?\d{1,7})[ \t]+([+-]?\d{1,7})[ \t]*$')
HEAD_ROWS = ('from', 'to', 'drawn by', 'saved', 'committed', 'state', 'from place', 'to place', 'title place',
             'note place')

# ---- a place picked from the page's place suggestions for a field of the path (MAP-SAVE-PICKED-PLACES-77): that very
# place, kept beside the typed text, so of two places of one name the one picked stays. In a page save (aw-map-path-1)
# the optional list "places"; in an .awpoint its '# FIELD place:' comment rows, one a place (every reader of the
# game's rules passes a comment by; an older file without them reads as before) ----
PLACE_FIELDS = ('from', 'to', 'title', 'note')
PLACE_ROW = re.compile(r'^(from|to|title|note) place: (.*)$')
PLACE_TEXT_MAX = 64                  # characters of a picked place's name, region, interior or through at most
PLACES_MAX = 8                       # picked places of the title, and of the note, at most
PLACE_KIND = re.compile(r'[a-z][a-z _-]{0,23}')                # the whole kind (fullmatch)
BRACKET_NOTE = re.compile(r'^(.*?\S)\s*\(([^()]*)\)\s*$')   # "Vemynal (towards)": a place, then a note of one's own


def place_text(value):
    """A text of a picked place (its name, region, interior or through): accents dropped, printable ASCII, blanks run
    together, a ';' made a ',' (the row's separator), at most PLACE_TEXT_MAX characters; None for none; a ValueError
    for what is not a text."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError('a place\'s name, region, interior and through are texts')
    t = ''.join(c for c in unicodedata.normalize('NFKD', value) if not unicodedata.combining(c))
    t = re.sub(r'[^\x20-\x7e]', ' ', t).replace(';', ',')
    t = re.sub(r' +', ' ', t).strip()[:PLACE_TEXT_MAX].strip()
    return t or None


def _place_pair(v):
    """[X, Y] of a cell or a place's global position ([x, y] or [x, y, z], its first two whole, half up), else None."""
    if not isinstance(v, (list, tuple)) or len(v) not in (2, 3):
        return None
    try:
        return [_int(v[0]), _int(v[1])]
    except ValueError:
        return None


def clean_place(value):
    """A picked place checked: {field (PLACE_FIELDS), name, kind, region, cell [x, y], at [x, y] (global units),
    interior (true for a room, as the place index has it), through (the place a room is reached through)}: kind,
    region, cell, at and through None when it has none; a ValueError for one without its field or name. Its own
    words only: the place index's row as the page offered it (map-core.js cleanPlace, the same rules)."""
    if not isinstance(value, dict):
        raise ValueError('a picked place is {field, name, ...}')
    field = value.get('field')
    if field not in PLACE_FIELDS:
        raise ValueError('a picked place is for one of ' + ', '.join(PLACE_FIELDS))
    name = place_text(value.get('name')) if isinstance(value.get('name'), str) else None
    if not name or not re.search(r'[A-Za-z0-9]', name):
        raise ValueError('a picked place has its name')
    kind, region, through = value.get('kind'), value.get('region'), value.get('through')
    return {'field': field, 'name': name,
            'kind': kind if isinstance(kind, str) and PLACE_KIND.fullmatch(kind) else None,
            'region': place_text(region) if isinstance(region, str) else None,
            'cell': _place_pair(value.get('cell')), 'at': _place_pair(value.get('at')),
            'interior': value.get('interior') is True,
            'through': place_text(through) if isinstance(through, str) else None}


def place_held(field, name, text):
    """The field's TEXT still holds the picked place NAME (in any capitals, blanks, underscores or hyphens: place_key):
    From or To starts with that name as a whole word, alone or followed by a note of its own ("Vemynal (towards)",
    and "Vemynal towards" as an example's file writes it, example_place) or another name after a comma ("Wind Stone,
    Solstheim"); the title or the note has it among its words. A text edited away from the name holds it no more."""
    if not isinstance(text, str) or not text.strip():
        return False
    k, t = place_key(name), place_key(text)
    if field in ('from', 'to'):
        return re.match(re.escape(k) + r'(?![a-z0-9])', t) is not None
    return re.search(r'(?<![a-z0-9])' + re.escape(k) + r'(?![a-z0-9])', t) is not None


def clean_places(value, texts=None):
    """The picked places of a path: VALUE a list (anything else: none), each clean_place, one that does not read left
    out (never a refusal); of those, the ones the path's fields still hold (TEXTS {field: its text}: place_held; a
    field not in TEXTS is not checked), one for From and one for To (the last given), at most PLACES_MAX each for the
    title and the note, each name once a field; in PLACE_FIELDS' order."""
    if not isinstance(value, list):
        return []
    texts = texts or {}
    out = []
    for v in value[:4 * PLACES_MAX]:
        try:
            p = clean_place(v)
        except ValueError:
            continue
        f = p['field']
        if f in texts and not place_held(f, p['name'], texts[f]):
            continue
        out = [q for q in out if q['field'] != f or (f in ('title', 'note') and
                                                       place_key(q['name']) != place_key(p['name']))]
        if f in ('title', 'note') and sum(1 for q in out if q['field'] == f) >= PLACES_MAX:
            continue
        out.append(p)
    return sorted(out, key=lambda p: PLACE_FIELDS.index(p['field']))


def place_line(place):
    """A picked place as its .awpoint comment row: '# FIELD place: NAME; cell X Y; at X Y; kind K; interior; region R;
    through T', the parts it has, the last ones left out where the row would pass MAX_LINE bytes (the name never)."""
    p = clean_place(place)
    parts = [p['name']]
    if p['cell']:
        parts.append('cell %d %d' % tuple(p['cell']))
    if p['at']:
        parts.append('at %d %d' % tuple(p['at']))
    if p['kind']:
        parts.append('kind ' + p['kind'])
    if p['interior']:
        parts.append('interior')
    parts += ['%s %s' % (k, p[k]) for k in ('region', 'through') if p[k]]
    head = '# %s place: ' % p['field']
    while len(parts) > 1 and len(head + '; '.join(parts)) > MAX_LINE:
        parts.pop()
    return head + '; '.join(parts)


def parse_place_line(field, rest):
    """A '# FIELD place: ...' row's text after its label (place_line) as clean_place gives it, or None when it does
    not read as one; a part it does not know is passed by."""
    bits = [b.strip() for b in str(rest).split(';')]
    value = {'field': field, 'name': bits[0]}
    for b in bits[1:]:
        key, _, v = b.partition(' ')
        v = v.strip()
        if key in ('cell', 'at') and key not in value:
            nums = v.split()
            if len(nums) == 2 and all(re.match(r'^[+-]?\d{1,7}$', n) for n in nums):
                value[key] = [int(n) for n in nums]
        elif key == 'interior' and not v:
            value['interior'] = True
        elif key in ('kind', 'region', 'through') and v and key not in value:
            value[key] = v
    try:
        return clean_place(value)
    except ValueError:
        return None


def read_places(comments, texts=None):
    """The picked places of an .awpoint's comment rows COMMENTS (their text after '#', parse_awpoint), clean_places
    with TEXTS."""
    got = []
    for c in comments:
        m = PLACE_ROW.match(c)
        p = parse_place_line(m.group(1), m.group(2)) if m else None
        if p is not None:
            got.append(p)
    return clean_places(got, texts)


def parse_awpoint(text):
    """{'place': 'EXTERIOR' or ['INTERIOR', map], 'title', 'name', 'colour', 'comments', 'head', 'note', 'points',
    'notes'} of an .awpoint text, read by the engine's rules (AW_WaypointReadLine; the host twin tools/awpoint.py):
    notes one list per point; head the comment rows "from:", "to:", "drawn by:", "saved:", "committed:", "state:";
    note the "note:" text (note_lines); point_comments one comment per point (its '# comment:' lines after it, or
    None; never in comments); nodes and decks one per point (its '# node:' and '# deck:' lines, clean_node and
    clean_deck, or None); find the FIND line's end (parse_find), at most one, after a point, with only comments
    after it; uses one list per point of the switches used on the way to it (its USE lines before it, parse_use;
    ROUTE-SWITCH-PRESS-77); places the places picked for its fields (its '# FIELD place:' rows, read_places; those of
    the title and the note only while the title and the note hold them, those of From and To while its "from:" and
    "to:" rows do, when it has them; MAP-SAVE-PICKED-PLACES-77; none in a file without the rows). A ValueError naming
    the line otherwise."""
    if len(text) > MAX_TEXT:
        raise ValueError('an .awpoint is at most %d bytes' % MAX_TEXT)
    lines = text.split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    out = {'place': None, 'title': None, 'name': None, 'colour': None, 'comments': [], 'head': {}, 'note': None,
           'points': [], 'notes': [], 'nodes': [], 'decks': [], 'point_comments': [], 'find': None,
           'followground': True, 'uses': [], 'places': []}
    ground_line = False
    pending, use_at = [], 0          # the USE lines before the next point, and the last one's line
    bodies, remarks = [], []         # the comments as written (comment_body), and each point's comment lines
    for number, line in enumerate(lines, 1):
        if line.endswith('\r'):
            line = line[:-1]
        if len(line.encode('utf-8')) > MAX_LINE:
            raise ValueError('line %d: longer than a waypoint line (%d bytes)' % (number, MAX_LINE))
        if any(ord(c) < 32 and c != '\t' for c in line):
            raise ValueError('line %d: a control character' % number)
        if number == 1:
            if line != AWPOINT_MAGIC:
                raise ValueError('line 1: not a waypoint file (its first line is not %s)' % AWPOINT_MAGIC)
            continue
        p = line.lstrip(' \t')
        if not p or p[0] == '#':
            if p:
                body, raw = p[1:].strip(), comment_body(p)
                if body.startswith('node: ') and out['points'] and out['nodes'][-1] is None:
                    try:
                        out['nodes'][-1] = clean_node(body[6:])
                        continue
                    except ValueError:
                        pass
                if body.startswith('deck: ') and out['points'] and out['decks'][-1] is None:
                    try:
                        out['decks'][-1] = clean_deck(body[6:])
                        continue
                    except ValueError:
                        pass
                if out['points'] and is_label_line(raw, COMMENT):
                    remarks[-1].append(raw)
                    continue
                bodies.append(raw)
                out['comments'].append(body)
                words = dict(w.split('=', 1) for w in body.split() if '=' in w)
                if 'name' in words and out['name'] is None and NAME.match(words['name']):
                    out['name'] = words['name']
                if 'colour' in words and out['colour'] is None and COLOUR.match(words['colour']):
                    out['colour'] = words['colour'].lower()
                for row in HEAD_ROWS:
                    if body.startswith(row + ': ') and row not in out['head']:
                        out['head'][row] = body[len(row) + 2:].strip()
            continue
        t = _word_text(p, 'TITLE')
        if t is not None:
            if out['points']:
                raise ValueError('line %d: a TITLE after a point (the title comes before the first point)' % number)
            if out['title'] is not None:
                raise ValueError('line %d: a second TITLE (a file has one at most)' % number)
            if not t:
                raise ValueError('line %d: a TITLE without its text' % number)
            if not TITLE.match(t):
                raise ValueError('line %d: a title is 1 to %d printable ASCII characters' % (number, MAX_TITLE))
            out['title'] = t
            continue
        t = _word_text(p, 'FIND')
        if t is not None:
            if out['find'] is not None:
                raise ValueError('line %d: a second FIND (a file has one at most)' % number)
            if not out['points']:
                raise ValueError('line %d: a FIND before a point (FIND comes after the last point)' % number)
            if pending:
                raise ValueError('line %d: a USE after the last point (it is used on the way to the point after it)'
                                 % use_at)
            try:
                out['find'] = parse_find(t)
            except ValueError as error:
                raise ValueError('line %d: %s' % (number, error)) from None
            continue
        if out['find'] is not None:
            raise ValueError('line %d: only comments may follow the FIND line' % number)
        if out['place'] is None:
            m = re.match(r'^INTERIOR "([^"]+)"$', p)
            if p == 'EXTERIOR':
                out['place'] = 'EXTERIOR'
            elif m and len(m.group(1).encode('utf-8')) <= MAP_MAX:
                out['place'] = ['INTERIOR', m.group(1)]
            elif p.startswith('INTERIOR "'):
                raise ValueError('line %d: INTERIOR "MAP": the room\'s map in quotes, at most %d bytes' % (number, MAP_MAX))
            else:
                raise ValueError('line %d: the place first: EXTERIOR or INTERIOR "MAP"' % number)
            continue
        t = _word_text(p, 'FOLLOWGROUND')
        if t is not None:
            if out['points']:
                raise ValueError('line %d: a FOLLOWGROUND after a point (it comes after the place, before the first '
                                 'point)' % number)
            if ground_line:
                raise ValueError('line %d: a second FOLLOWGROUND (a file has one at most)' % number)
            if t not in ('on', 'off'):
                raise ValueError('line %d: FOLLOWGROUND is on or off' % number)
            out['followground'] = t == 'on'
            ground_line = True
            continue
        t = _word_text(p, 'USE')   # ROUTE-SWITCH-PRESS-77
        if t is not None:
            if len(pending) >= MAX_USES:
                raise ValueError('line %d: more than %d USE lines before one point' % (number, MAX_USES))
            try:
                pending.append(parse_use(t))
            except ValueError as error:
                raise ValueError('line %d: %s' % (number, error)) from None
            use_at = number
            continue
        t = _word_text(p, 'NOTE')
        if t is not None:
            if not out['points']:
                raise ValueError('line %d: a NOTE before the first point (a note belongs to the point before it)'
                                 % number)
            if pending:
                raise ValueError('line %d: a NOTE after a USE (a note belongs to the point before it: put it before '
                                 'the USE)' % number)
            if not t:
                raise ValueError('line %d: a NOTE without its text' % number)
            if not NOTE.match(t):
                raise ValueError('line %d: a note is 1 to %d printable ASCII characters' % (number, MAX_NOTE))
            if len(out['notes'][-1]) >= MAX_NOTES:
                raise ValueError('line %d: more than %d NOTE lines for one point' % (number, MAX_NOTES))
            out['notes'][-1].append(t)
            continue
        if len(out['points']) >= MAX_POINTS:
            raise ValueError('line %d: more points than a waypoint file holds (%d)' % (number, MAX_POINTS))
        m = POINT_LINE.match(p)
        if not m:
            raise ValueError('line %d: a point is X Y Z: three signed whole numbers of up to 7 digits' % number)
        out['points'].append([int(v) for v in m.groups()])
        out['notes'].append([])
        out['nodes'].append(None)
        out['decks'].append(None)
        out['uses'].append(pending)
        pending = []
        remarks.append([])
    if not lines:
        raise ValueError('empty (no %s line)' % AWPOINT_MAGIC)
    if out['place'] is None:
        raise ValueError('no place line (EXTERIOR or INTERIOR "MAP")')
    if not out['points']:
        raise ValueError('no point')
    if pending:
        raise ValueError('line %d: a USE after the last point (it is used on the way to the point after it)' % use_at)
    out['note'] = read_note(bodies, 'note')
    out['point_comments'] = [read_note(r, COMMENT) for r in remarks]
    texts = {'title': out['title'] or '', 'note': out['note'] or ''}
    texts.update({k: out['head'][k] for k in ('from', 'to') if k in out['head']})
    out['places'] = read_places(out['comments'], texts)
    return out


def parse_route(text):
    """The recorded walk of an "aw-route 1" file: {'name', 'build', 'units', 'segments': [{'world', 'map', 'at',
    'points': [{'p': [x, y, z], 'f': yaw, 'cell': [cx, cy] or None}], 'left': 'door' | 'gap' | None, 'door': ref}],
    'end': [points, segs, doors]}. A ValueError naming the line otherwise (the engine's reader refuses the same)."""
    lines = text.replace('\r\n', '\n').split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    if not lines or lines[0].strip() != ROUTE_SCHEMA:
        raise ValueError('line 1: not "aw-route 1"')
    out = {'name': None, 'build': None, 'units': None, 'segments': [], 'end': None}
    seg = None
    number_re = r'-?\d+(?:\.\d+)?'
    for number, raw in enumerate(lines[1:], 2):
        if len(raw) > 300:
            raise ValueError('line %d: longer than 300 bytes' % number)
        line = raw.strip()
        if not line:
            continue
        word, _, rest = line.partition(' ')
        if out['end'] is not None:
            raise ValueError('line %d: after the end line' % number)
        if word == 'name':
            out['name'] = clean_name(rest.strip(), ROUTE_NAME, 31)
        elif word == 'build':
            out['build'] = rest.strip()[:31]
        elif word == 'units':
            out['units'] = rest.strip()
        elif word == 'seg':
            kind = rest.split()
            if kind == ['world']:
                seg = {'world': True, 'map': None}
            elif len(kind) == 2 and kind[0] == 'room':
                seg = {'world': False, 'map': kind[1][:39]}
            else:
                raise ValueError('line %d: seg world or seg room MAP' % number)
            seg.update(at=None, points=[], left=None, door=None)
            out['segments'].append(seg)
            if len(out['segments']) > 16:
                raise ValueError('line %d: more than 16 segments' % number)
        elif word in ('at', 'p', 'door', 'gap'):
            if seg is None:
                raise ValueError('line %d: %s before a seg line' % (number, word))
            if seg['left'] is not None:
                raise ValueError('line %d: the segment was already left' % number)
            if word == 'at':
                seg['at'] = rest.strip()
            elif word == 'p':
                m = re.match(r'^(%s) (%s) (%s) f (-?\d+)(?: cell (-?\d+),(-?\d+))?$' % ((number_re,) * 3), rest.strip())
                if not m:
                    raise ValueError('line %d: p X Y Z f YAW [cell CX,CY]' % number)
                p = [float(m.group(i)) for i in (1, 2, 3)]
                if any(abs(v) >= MAX_COORD for v in p):
                    raise ValueError('line %d: a coordinate is out of range' % number)
                seg['points'].append({'p': p, 'f': int(m.group(4)),
                                      'cell': [int(m.group(5)), int(m.group(6))] if m.group(5) else None})
                if sum(len(s['points']) for s in out['segments']) > 256:
                    raise ValueError('line %d: more than 256 points' % number)
            elif word == 'door':
                if not re.match(r'^\d+$', rest.strip()):
                    raise ValueError('line %d: door REFERENCE (a number)' % number)
                seg['left'], seg['door'] = 'door', int(rest.strip())
            else:
                seg['left'] = 'gap'
        elif word == 'end':
            m = re.match(r'^(\d+) points (\d+) segments (\d+) doors$', rest.strip())
            if not m:
                raise ValueError('line %d: end N points N segments N doors' % number)
            out['end'] = [int(m.group(i)) for i in (1, 2, 3)]
        else:
            raise ValueError('line %d: unknown line %r' % (number, word[:20]))
    if out['end'] is None:
        raise ValueError('no end line')
    points = sum(len(s['points']) for s in out['segments'])
    doors = sum(1 for s in out['segments'] if s['left'] == 'door')
    if out['end'] != [points, len(out['segments']), doors]:
        raise ValueError('the end line says %d points %d segments %d doors, the file holds %d %d %d' % (
            *out['end'], points, len(out['segments']), doors))
    return out


def parse_trail(value):
    """A run's trail (aw-run-trail-1, a dict or its JSON text) checked: the points with a global position kept in order,
    the events kept with their kind and text. A ValueError when it is not one."""
    if isinstance(value, (str, bytes)):
        value = json.loads(value)
    if not isinstance(value, dict) or value.get('format') != TRAIL_FORMAT:
        raise ValueError('not an aw-run-trail-1 file')
    points = []
    for p in value.get('points') or []:
        g = p.get('global') if isinstance(p, dict) else None
        if isinstance(g, list) and len(g) >= 3 and all(isinstance(v, (int, float)) for v in g[:3]):
            points.append(dict(p, **{'global': [float(v) for v in g[:3]]}))
    events = [e for e in value.get('events') or [] if isinstance(e, dict) and isinstance(e.get('kind'), str)]
    return dict(value, points=points, events=events)


# --- the crossing check: a leg of a path that runs into a placed object (amiwind-toolkit/map-core.js crossings) ---
OBJECTS_FORMAT = 'aw-game-map-objects-1'
WALKER_HEIGHT = (MAXS[2] - MINS[2]) / MAP_SCALE     # 133 global units: the engine's standing hull (player_hull)
SWIM_DEPTH = WALKER_HEIGHT / 2                      # 66.5 global units: how far a swimmer at the water's surface
#   is taken to reach under it, AN ESTIMATE OF THE SURFACE, not his measured depth in the game. The engine swims the
#   player while the middle of his box is in the water (engine/aga/src/sv_phys.c SV_CheckWater: point[2] = origin[2] +
#   (mins[2] + maxs[2]) * 0.5, waterlevel 2, "return ent->v.waterlevel > 1"), and a swimmer has no gravity
#   (engine/aga/src/aw_walk.c AW_WalkPlayer: swimming=SV_CheckWater(p), SV_AddGravity only when not swimming): those
#   lines say when he swims, not how deep he floats; the map takes the middle of his box at the water line, its bottom
#   half his height under it.
#   A swimmer steps up as a walker does (sv_phys.c SV_WalkMove: SV_StepRulesStep with "oldonground ||
#   ent->v.waterlevel"), so what stops him is more than a step over that bottom (tools/game_map.py sea_band)
OPEN_KINDS = ('door',)                              # walked through: never in the way
WORKED_KINDS = ('switch',)                          # worked, not walked into (a pylon, a lever): never in the way
GROUND_KINDS = ('ground',)                          # flat on the land or the water, walked over: never in the way
SEABED_KINDS = ('seabed',)                          # a rock's part under the water (tools/game_map.py seabed.json):
#   drawn only, never in the way, never stood on (its rock's row at the water line is)
DECK_KINDS = ('bridge', 'dock')                     # walked on: in the way only for a point on the ground under the deck
WALKWAY_NAME = re.compile(r'canal|walkway|ramp|striderport|^ex_vivec_bt?_', re.I)   # walked on too, whatever their
#   kind: a canal's sides, a silt strider's port, and the Vivec-style bridge pieces (ex_vivec_b_01, _b_t_01, _b_tb_01,
#   _bt_01, _b_wb_01, _b_wb_gap_01, _b_gap_t_01, _b_gap_b_01: in their models the walked surface is the piece's top
#   surface along its whole length, the flat pieces 64 under their rails, the long ones climbing as ramps)
WALKED_BUILDING = re.compile(r'^ex_vivec_c_', re.I)  # a building walked on outside: the Vivec cantons (and Molag
#   Mar's, the same models), whose outer platforms, walkways and stairs are part of their model (walked_building)
GATE_NAME = re.compile(r'gate', re.I)               # a wall's gate: its outline holds the opening, which is not read
DECK_DEPTH = 176.0                                  # a point this far below a deck's top is still on it: its posts,
#   rails or parapet stand above the planks, and the walking surface is not read. Measured on the deck models' own
#   broad plank level: the Seyda Neen platforms (ex_common_plat_*) 132 under their posts, the Imperial bridges 137,
#   the Dwemer bridges 160, the docks 115, the Vivec pieces 11 to 66; rope bridges (274 to 430) stay beyond it.
#   Only for a deck without its walking surface (a map made before tools/game_map.py TOOL_VERSION 3)
DECK_SLACK = 64.0                                   # with its walking surface (walk_levels): a point within this of a
#   level there is on it; one lower than the highest level by more, and near none, lies under the deck
STAIR_ALONG = math.cos(math.radians(35))            # a leg within 35 degrees of a stair's axis walks along it,
STAIR_END = 0.25                                    # entering and leaving by its ends (the outer quarter of its length)
INSIDE_MIN = 16.0                                   # units of a leg inside an outline before it counts (past it; a
#   rock standing in the water from it on: one of its 16-unit squares crossed squarely counts, a corner of one clipped
#   shorter does not)
BAND_SLACK = 1e-6                                   # the rounding a leg's units inside a rock's squares may carry
DOOR_NEAR = 96.0                                    # an end of a leg this near a door's outline goes in by that door:
DOOR_REACH = 256.0                                  # the units of the leg at that end may cross the wall it is in
STAIR_NAME = re.compile(r'step|stair', re.I)


def is_deck(kind, ident):
    """A placed object walked on (a bridge, a dock, a platform, a walkway; never a wall's gate): object_rows 'deck'."""
    return not GATE_NAME.search(ident) and (kind in DECK_KINDS or bool(WALKWAY_NAME.search(ident)))


def walked_on(kind, ident):
    """The objects tools/game_map.py reads a walking surface for: the decks (is_deck), the steps and stairs
    (object_rows 'stair') and the buildings walked on outside (WALKED_BUILDING: object_rows 'walked')."""
    return is_deck(kind, ident) or (bool(STAIR_NAME.search(ident) or WALKED_BUILDING.search(ident)) and
                                    not GATE_NAME.search(ident))


def land_under(kind, ident):
    """The objects tools/game_map.py reads the land under for (land_grid): the steps and stairs, which a walker steps
    onto from the land (stair_walked); never a deck or a building walked on outside, which a walker reaches from a
    bridge or a quay."""
    return walked_on(kind, ident) and not is_deck(kind, ident) and not WALKED_BUILDING.search(ident)


def object_rows(value):
    """The placed objects of a game map's objects.json (tools/game_map.py OBJECT_ROW), as dicts: kind, id, ref, top,
    bottom, poly [[x, y], ...], box [x0, y0, x1, y1], axis [x, y] or None, stair (its name says steps or stairs), title
    (the row's {name, from, more, to} or None: object_title), walk (a deck's or a stair's walking surface grid or None:
    walk_levels), ground (the land's height under each of a stair's squares, or None: ground_at), walked (a building
    walked on outside: WALKED_BUILDING), lava (a lava pool's {dps, visible [[x0, y0, x1, y1], ...]}, the kind lava;
    else None: lava_crossing), switch (a switch's {script, acts [{verb, id, ref}]}, the kind switch: what its script
    does to which object, tools/game_map.py switch_acts; else None), solid (False when its model has no collision in
    the game: the row's collision field 0, tools/game_map.py collision_field), hit and hitbox (the outline and box the
    crossing check tests: its collision outline when the row carries one, else its outline), band (a rock standing in
    the water: the squares where it is in the way of a swimmer at the surface or a walker, {x0, y0, step, nx, ny,
    runs [[row j, first square i, squares n, its cell's water], ...]}, tools/game_map.py sea_band; its outline is
    then the convex outline of those squares, and the crossing check and the floors test the squares themselves:
    band_parts; else None).
    An older row without the reference, bottom and axis reads as reference 0, bottom None (below everything), no axis;
    one without a title or a walking surface, as None; one without its collision field, as solid by its outline."""
    if not isinstance(value, dict) or value.get('format') != OBJECTS_FORMAT:
        raise ValueError('not a game map objects file (%s)' % OBJECTS_FORMAT)
    out = []
    for row in value.get('objects') or []:
        if not isinstance(row, list) or len(row) < 6 or not isinstance(row[5], list) or len(row[5]) < 6:
            continue
        flat = row[5]
        poly = [[float(flat[i]), float(flat[i + 1])] for i in range(0, len(flat) - 1, 2)]
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        extra = list(row[6:14]) + [None] * (14 - max(len(row), 6))
        c = extra[7]
        hit = [[float(c[i]), float(c[i + 1])] for i in range(0, len(c) - 1, 2)] \
            if isinstance(c, list) and len(c) >= 6 else poly
        hx, hy = [p[0] for p in hit], [p[1] for p in hit]
        axis = extra[2] if isinstance(extra[2], list) and len(extra[2]) == 2 else None
        lava = extra[6] if str(row[0]) == 'lava' and isinstance(extra[6], dict) else None
        if lava is not None:
            visible = [[float(v) for v in r] for r in lava.get('visible') or []
                       if isinstance(r, list) and len(r) == 4 and r[2] > r[0] and r[3] > r[1]]
            lava = {'dps': float(lava.get('dps') or 0), 'visible': visible}
        switch = extra[6] if str(row[0]) == 'switch' and isinstance(extra[6], dict) else None
        if switch is not None:
            switch = {'script': str(switch.get('script') or ''),
                      'acts': [{'verb': str(a.get('verb') or ''), 'id': str(a.get('id') or ''),
                                'ref': a['ref'] if type(a.get('ref')) is int and a['ref'] > 0 else None}
                               for a in switch.get('acts') or [] if isinstance(a, dict)]}
        title = extra[3] if isinstance(extra[3], dict) else None
        walk = extra[4] if isinstance(extra[4], list) and len(extra[4]) >= 5 and \
            len(extra[4]) == 5 + int(extra[4][3]) * int(extra[4][4]) else None
        ground = extra[5] if walk and isinstance(extra[5], list) and len(extra[5]) == len(walk) - 5 else None
        kind, ident = str(row[0]), str(row[1])
        gate = bool(GATE_NAME.search(ident)) and kind not in WORKED_KINDS     # a gate's switch is no wall's gate
        out.append({'kind': kind, 'id': ident, 'ref': int(extra[0] or 0), 'top': float(row[4]),
                    'bottom': None if extra[1] is None else float(extra[1]), 'poly': poly,
                    'box': [min(xs), min(ys), max(xs), max(ys)], 'axis': axis,
                    'stair': bool(STAIR_NAME.search(ident)) and not gate,
                    'deck': is_deck(kind, ident), 'gate': gate, 'title': title, 'walk': walk, 'ground': ground,
                    'walked': bool(WALKED_BUILDING.search(ident)) and not gate, 'lava': lava, 'switch': switch,
                    'solid': not (type(c) is int and c == 0), 'hit': hit,
                    'hitbox': [min(hx), min(hy), max(hx), max(hy)], 'band': band_field(row[14] if len(row) > 14 else None)})
    return out


def band_field(b):
    """A row's band field (tools/game_map.py OBJECT_ROW: [x0, y0, step, nx, ny, j, i, n, water, ...]) as object_rows
    gives it, {x0, y0, step, nx, ny, runs [[j, i, n, water], ...]}, or None when it is not one: a run is a row J of
    the grid, its first square I and N squares east of it, inside the grid, and the water level WATER of the cell it
    lies in."""
    if not isinstance(b, list) or len(b) < 9 or (len(b) - 5) % 4 or \
            not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in b):
        return None
    nx, ny, step = b[3], b[4], b[2]
    if type(nx) is not int or type(ny) is not int or nx < 1 or ny < 1 or step <= 0:
        return None
    runs = []
    for k in range(5, len(b), 4):
        j, i, n, w = b[k:k + 4]
        if not (type(j) is int and type(i) is int and type(n) is int and 0 <= j < ny and 0 <= i and n > 0 and
                i + n <= nx):
            return None
        runs.append([j, i, n, float(w)])
    return {'x0': float(b[0]), 'y0': float(b[1]), 'step': float(step), 'nx': nx, 'ny': ny, 'runs': runs}


def band_rect(band, run):
    """The square outline [[x, y], ...] (counter-clockwise) of one run [j, i, n, water] of BAND (band_field)."""
    j, i, n = run[:3]
    x0, x1 = band['x0'] + i * band['step'], band['x0'] + (i + n) * band['step']
    y0, y1 = band['y0'] + j * band['step'], band['y0'] + (j + 1) * band['step']
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def band_parts(a, b, band):
    """[[t0, t1, waters], ...]: the parts of the segment A-B (level, x y) inside the squares of BAND (band_field), as
    fractions of the segment, in their order along it, never overlapping: each run is a rectangle, a convex piece
    clip_convex clips; where two runs' parts meet or overlap (a leg along the line between two rows) the segment is
    cut at their ends and each piece lists the water levels of the runs over it (WATERS, sorted), so a length is
    counted once and each piece is judged by its own cell's water; a gap between the squares (an inlet, two lobes)
    stays a gap."""
    lo_x, hi_x, lo_y, hi_y = min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])
    parts = []
    for run in band['runs']:
        r = band_rect(band, run)
        if r[0][0] > hi_x or r[1][0] < lo_x or r[0][1] > hi_y or r[2][1] < lo_y:
            continue
        got = clip_convex(a, b, r)
        if got is not None and got[1] > got[0]:
            parts.append((got[0], got[1], run[3]))
    cuts = sorted({t for p in parts for t in p[:2]})
    out = []
    for t0, t1 in zip(cuts, cuts[1:]):
        waters = sorted({w for p0, p1, w in parts if p0 <= t0 and t1 <= p1})
        if not waters:
            continue
        if out and out[-1][1] == t0 and out[-1][2] == waters:
            out[-1][1] = t1
        else:
            out.append([t0, t1, waters])
    return out


def z_window(za, dz, p0, p1, lo, hi, open_hi=False):
    """The part (t0, t1) of P0 to P1 (fractions of a leg whose height is ZA + t * DZ) where that height lies from LO
    to HI (HI itself left out when OPEN_HI; either may be infinite), or None. The height runs linearly along the leg,
    so the part is one interval; a level leg (DZ 0) is in it whole or not at all."""
    if dz == 0:
        return (p0, p1) if lo <= za and (za < hi if open_hi else za <= hi) else None
    t_lo, t_hi = (lo - za) / dz, (hi - za) / dz
    if dz < 0:
        t_lo, t_hi = t_hi, t_lo
    t0, t1 = max(p0, t_lo), min(p1, t_hi)
    return (t0, t1) if t1 > t0 else None


def band_kept(a, b, band, lo, hi, top, bottom):
    """[[t0, t1], ...]: the parts of the leg A-B (fractions, in order, never overlapping) from LO to HI where a rock
    standing in the water (BAND: band_field; TOP and BOTTOM its own, BOTTOM None below everything) is in the way: inside
    its squares (band_parts), and there either at the water's surface of the square's own cell (the leg's height
    within a step, STEP_UNITS, of that water) or, by the rock's top and bottom as for a rock on the land, lower than a
    step under its top and not under its bottom by more than the walker (WALKER_HEIGHT). The leg's height runs
    linearly along it, so each of these holds on one interval of a part (z_window): each part is cut to the union of
    those intervals, never judged by one height for the whole part, and the result is the same however the leg is
    split into shorter legs."""
    za, dz = a[2], b[2] - a[2]
    solid_lo = -math.inf if bottom is None else bottom - WALKER_HEIGHT
    kept = []
    for p0, p1, waters in band_parts(a, b, band):
        p0, p1 = max(p0, lo), min(p1, hi)
        if p1 <= p0:
            continue
        spans = [z_window(za, dz, p0, p1, w - STEP_UNITS, w + STEP_UNITS) for w in waters]
        spans.append(z_window(za, dz, p0, p1, solid_lo, top - STEP_UNITS, open_hi=True))
        for t0, t1 in sorted(s for s in spans if s):
            if kept and t0 <= kept[-1][1]:
                kept[-1][1] = max(kept[-1][1], t1)
            else:
                kept.append([t0, t1])
    return kept


def band_holds(band, x, y):
    """BAND (band_field) holds the point X Y: it lies in one of its squares, on its edge too (any of its four sides:
    a point on the line between two rows is in both)."""
    s = band['step']
    for j, i, n in (r[:3] for r in band['runs']):
        if band['y0'] + j * s <= y <= band['y0'] + (j + 1) * s and band['x0'] + i * s <= x <= band['x0'] + (i + n) * s:
            return True
    return False


def readable_id(ident):
    """A record id as words: ex_velothi_entrance_02 -> "Velothi entrance 02" (its exterior or interior prefix left
    out, its parts split at _), never a name the game does not have: the page says it is the id's."""
    parts = [p for p in re.split(r'[_\s]+', ident) if p]
    if len(parts) > 1 and parts[0].lower() in ('ex', 'in'):
        parts = parts[1:]
    text = ' '.join(parts) or ident
    return text[:1].upper() + text[1:]


def object_title(o):
    """The title an object (object_rows) is shown with, top to bottom: its record's game name; else the interior a
    door on it leads into (tools/game_map.py object_titles: 'more' other interiors counted); else its id as words with
    its kind. {'text', 'from': 'record' | 'door' | 'id', 'more': N, 'to': where a door leads or None}."""
    t = o.get('title') or {}
    if t.get('name'):
        return {'text': t['name'], 'from': t.get('from') or 'record', 'more': int(t.get('more') or 0), 'to': t.get('to')}
    return {'text': '%s (%s)' % (readable_id(o['id']), o['kind']), 'from': 'id', 'more': 0, 'to': t.get('to')}


def walk_levels(o, x, y):
    """The levels a deck O (object_rows) can be stood on at X Y, from its walking surface (tools/game_map.py
    walk_grid), the most sampled first: [] where it has none there (outside its grid, or nothing to stand on), None
    for an object without a walking surface."""
    w = o.get('walk')
    if not w:
        return None
    x0, y0, step, nx, ny = w[0], w[1], w[2], int(w[3]), int(w[4])
    i, j = math.floor((x - x0) / step), math.floor((y - y0) / step)
    if not (0 <= i < nx and 0 <= j < ny):
        return []
    v = w[5 + j * nx + i]
    return [] if v is None else [float(h) for h in v] if isinstance(v, list) else [float(v)]


SURFACE_TOOL_VERSION = 8   # tools/game_map.py TOOL_VERSION from which every walked-on object carries its walking surface
#   read from its collision (version 1 rows have no reference number either; 3 to 7 read it from the drawn faces)


def surface_problem(index):
    """Why the game map of INDEX (its index.json) gives no height for a point on a deck, a stair or a building walked
    on outside, or None when it gives them: a map made before tools/game_map.py read their walking surfaces from their
    collision (its tool_version under SURFACE_TOOL_VERSION), or one made without its placed objects."""
    v = index.get('tool_version') if isinstance(index, dict) else None
    if type(v) is not int or v < SURFACE_TOOL_VERSION:
        return ('the map %s was made by tools/game_map.py version %s: its decks\', stairs\' and cantons\' walking '
                'surfaces are not read from their collision (version %d reads them), so a point on one is '
                'unmeasured; make the map again (tools/game_map.py make)' % (
                    index.get('id') if isinstance(index, dict) else '?', v if v is not None else 'unknown',
                    SURFACE_TOOL_VERSION))
    if not (index.get('layers') or {}).get('objects'):
        return 'the map %s was made without its placed objects: no deck, stair or canton height' % index.get('id')
    return None


def walked_row(o):
    """The object O (object_rows) is walked on: a deck, steps or stairs, or a building walked on outside (a Vivec
    canton), the rows tools/game_map.py reads a walking surface for (walked_on)."""
    return bool(o.get('deck') or o.get('stair') or o.get('walked'))


def deck_height(o, x, y, near=None):
    """The height follow ground gives a point at X Y on the deck O: of the levels of its walking surface there
    (walk_levels), the one nearest NEAR (the height the walker comes from: the path's point before) or, without it,
    the one it is most often at; None where it has none, and None for an object whose walking surface the map has
    not read (UNMEASURED: never its top, which is its posts, rails, parapet or mast, and never the land under it)."""
    lv = walk_levels(o, x, y)
    if not lv:
        return None
    return lv[0] if near is None else min(lv, key=lambda v: abs(v - near))


def under_deck(o, x, y, z):
    """The point X Y Z lies on the ground or the water under the deck O (its outline holding X Y): lower than its
    highest level there by more than DECK_SLACK and within DECK_SLACK of none of them (walk_levels); for a deck
    without a walking surface, lower than its top by more than DECK_DEPTH."""
    lv = walk_levels(o, x, y)
    if lv is None:
        return z < o['top'] - DECK_DEPTH
    return bool(lv) and z < max(lv) - DECK_SLACK and all(abs(z - h) > DECK_SLACK for h in lv)


def _holds(o, x, y):
    return o.get('solid', True) and o['box'][0] <= x <= o['box'][2] and o['box'][1] <= y <= o['box'][3] and \
        point_poly_distance((x, y), o['poly']) == 0.0


def deck_at(x, y, objects, near=None, stairs=False):
    """The deck (a bridge, a dock, a platform, a walkway: object_rows 'deck'), or the building walked on outside (a
    Vivec canton: 'walked'), and with STAIRS the steps and stairs too, whose outline holds the point X Y and that has a
    place to stand there on its walking surface (deck_height), or None: where follow ground takes the deck, not the
    land or the water under it. Of several (a walkway over a pier, steps under a bridge), the one whose level there is
    nearest NEAR, the height the walker comes from (within a step of it when one is), the higher of two as near; without
    NEAR the highest (a deck's main level, the top platform of a silt strider's port). An object whose walking surface
    the map has not read is none of them (unmeasured_at); a piece without collision in the game (object_rows 'solid'
    false) is stood on by no one: no deck."""
    best, best_key = None, None
    for o in objects:
        if (o['deck'] or o.get('walked') or (stairs and o.get('stair'))) and _holds(o, x, y):
            z = deck_height(o, x, y, near)
            if z is None:
                continue
            key = (-z,) if near is None else (abs(z - near), -z)
            if best is None or key < best_key:
                best, best_key = o, key
    return best


def unmeasured_at(x, y, objects, stairs=False):
    """The deck or the building walked on outside (with STAIRS the steps and stairs too) whose outline holds X Y and
    whose walking surface the map has not read (a map made before tools/game_map.py SURFACE_TOOL_VERSION, or a model
    whose collision gave none), or None: a point there is UNMEASURED, given no height (never the object's top, never
    the land under it)."""
    for o in objects or ():
        if (o['deck'] or o.get('walked') or (stairs and o.get('stair'))) and walk_levels(o, x, y) is None and \
                _holds(o, x, y):
            return o
    return None


def deck_holds(x, y, objects):
    """The deck (deck_at, its walking surface read or not: unmeasured_at's decks) whose outline holds X Y, or None: whether
    a point stands where a deck is (the route network's question, not the height it is walked at)."""
    o = deck_at(x, y, objects)
    if o is None:
        o = unmeasured_at(x, y, objects)
        o = o if o is not None and o['deck'] else None
    return o


def clip_convex(a, b, poly):
    """(t0, t1): the part of the segment A-B (level, x y) inside the convex outline POLY, as fractions of the
    segment, or None when it misses it (Cyrus-Beck; either winding)."""
    n = len(poly)
    if n < 3:
        return None
    turn = sum(poly[i - 1][0] * poly[i][1] - poly[i][0] * poly[i - 1][1] for i in range(n))
    if turn == 0:
        return None
    sign = 1.0 if turn > 0 else -1.0
    dx, dy = b[0] - a[0], b[1] - a[1]
    t0, t1 = 0.0, 1.0
    for i in range(n):
        p, q = poly[i - 1], poly[i]
        nx, ny = -(q[1] - p[1]) * sign, (q[0] - p[0]) * sign        # the edge's inward normal
        num = nx * (a[0] - p[0]) + ny * (a[1] - p[1])
        den = nx * dx + ny * dy
        if den == 0:
            if num < 0:
                return None
            continue
        t = -num / den
        if den > 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return None
    return t0, t1


def point_poly_distance(p, poly):
    """The level distance from P to the outline POLY (0 inside it)."""
    sides = [(q[0] - o[0]) * (p[1] - o[1]) - (q[1] - o[1]) * (p[0] - o[0]) for o, q in zip(poly[-1:] + poly[:-1], poly)]
    if len(poly) >= 3 and (all(s >= 0 for s in sides) or all(s <= 0 for s in sides)):
        return 0.0
    return min(_segment_distance(p, poly[i - 1], poly[i]) for i in range(len(poly)))


def _segment_distance(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = dx * dx + dy * dy
    t = 0.0 if d == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / d))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def crossings(points, objects):
    """Every leg of a path (POINTS [[x, y, z], ...], global units) that runs into a placed object (OBJECTS:
    object_rows): [{'leg': i (from point i to point i + 1, 0-based), 'id', 'ref', 'kind', 'why', 'at': [x, y] where it
    goes in, 'inside': units of the leg inside}], in the order of the legs. A leg counts when more than INSIDE_MIN
    units of it lie inside the object's outline, except:
      a door: walked through;
      a switch (WORKED_KINDS: a pylon or a lever the player works): worked, not walked into;
      a ground piece (GROUND_KINDS: an ice sheet, pond scum, a rug): walked over;
      an object whose model has no collision in the game (object_rows 'solid' False: an NC string, an empty
      RootCollisionNode): walked through;
      an object whose bottom is above the walker's head there (WALKER_HEIGHT over the leg's height: an arch, a sign),
      or whose top is within a step of it (STEP_UNITS: a kerb, a rug);
      a deck walked on (a bridge, a dock, a platform, a canal's side: object_rows 'deck'): a leg that goes on and off
      by its ends, or whose points on it are on it (under_deck: near a level of its walking surface there, or above
      them; without the surface, within DECK_DEPTH of its top); a point on it lower lies on the ground or the water
      under the deck: "goes under the deck of" it, head room or not;
      steps and stairs walked along their axis (within 35 degrees of it, going in and out by their ends), or, for
      those whose axis is not read from their model, walked on their walking surface (stair_walked);
      a building walked on outside (a Vivec canton: object_rows 'walked'), walked on its platforms and walkways
      (walked_building);
      the DOOR_REACH units at an end of a leg that is within DOOR_NEAR of a door's outline (going in by that door).
    A stair entered by its side is "enters the stairs from the side"; a wall's gate "passes the gate" (its outline
    holds the opening, which is not read: "gate: opening not checked"); any other "runs into". The outlines are the
    objects' convex outlines on the ground (tools/game_map.py; its collision outline where its row carries one,
    object_rows 'hit'; a rock's, its part above the land): an arch's opening or a building's inner court is inside its
    outline, so a leg through one is listed too. A rock standing in the water (object_rows 'band') is checked by its
    squares, not its outline (band_parts: a gap between them stays a gap, the parts inside summed, counted from
    INSIDE_MIN on), and where the leg is at the water's surface (within a step of the water level its squares were
    read for, each cell's own) by those alone, whatever its top and bottom: they are already the part a swimmer at the
    surface, or a walker in the shallows, meets (game_map.py sea_band); each place of the leg is judged by its own
    height, the leg's height running linearly between its points (band_kept).
    A lava pool (the kind lava) is not in the way but in the leg's path: a leg with a place in its visible part at the
    lava's surface or under it (lava_crossing) "crosses lava"; one over it on a bridge, or on the land that buries
    a part of it, does not."""
    cells = _grid(objects)
    out = []
    for i in range(len(points) - 1):
        a, b = points[i], points[i + 1]
        run = math.hypot(b[0] - a[0], b[1] - a[1])
        if run == 0:
            continue
        box = [min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])]
        around = _near(objects, cells, box, DOOR_NEAR)
        near = [o for o in around if o['kind'] == 'door' and not (
            o['box'][0] > box[2] + DOOR_NEAR or o['box'][2] < box[0] - DOOR_NEAR or
            o['box'][1] > box[3] + DOOR_NEAR or o['box'][3] < box[1] - DOOR_NEAR)]
        door_a = any(point_poly_distance(a, o['poly']) <= DOOR_NEAR for o in near)
        door_b = any(point_poly_distance(b, o['poly']) <= DOOR_NEAR for o in near)
        hits = []
        for o in around:
            if o['kind'] in OPEN_KINDS or o['kind'] in WORKED_KINDS or o['kind'] in GROUND_KINDS or \
                    o['kind'] in SEABED_KINDS:
                continue
            if o['kind'] == 'lava':
                if o['box'][0] > box[2] or o['box'][2] < box[0] or o['box'][1] > box[3] or o['box'][3] < box[1]:
                    continue
                got = lava_crossing(a, b, run, o)
                if got:
                    hits.append({'leg': i, 'id': o['id'], 'ref': o['ref'], 'kind': o['kind'], 'why': LAVA,
                                 'at': got[0], 'inside': got[1]})
                continue
            hb = o.get('hitbox') or o['box']
            if not o.get('solid', True) or hb[0] > box[2] or hb[2] < box[0] or hb[1] > box[3] or hb[3] < box[1]:
                continue
            band = o.get('band')
            if band is not None:
                # a rock standing in the water: the leg inside its squares (band_parts), a door's reach taken off each
                # part; where the leg is at the water's surface of its own cell (within a step of that run's water: a
                # swim point's height is the water's) it counts whatever the rock's top and bottom, its squares being
                # already what a swimmer there meets (game_map.py sea_band); elsewhere by the top and bottom, as for a
                # rock on the land; each place of the leg by its own height (band_kept), their sum counts from
                # INSIDE_MIN on (one square crossed squarely)
                lo = min(1.0, DOOR_REACH / run) if door_a else 0.0
                hi = max(0.0, 1.0 - DOOR_REACH / run) if door_b else 1.0
                kept = band_kept(a, b, band, lo, hi, o['top'], o['bottom'])
                inside = sum((p1 - p0) * run for p0, p1 in kept)
                if not kept or inside < INSIDE_MIN - BAND_SLACK:
                    continue
                got = (kept[0][0], kept[-1][1])
                t0, t1 = got
                why = 'passes the gate' if o['gate'] else 'runs into'
            else:
                got = clip_convex(a, b, o.get('hit') or o['poly'])
                if got is None:
                    continue
                t0, t1 = got
                if door_a:
                    t0 = max(t0, min(1.0, DOOR_REACH / run))
                if door_b:
                    t1 = min(t1, max(0.0, 1.0 - DOOR_REACH / run))
                inside = (t1 - t0) * run
                if inside <= INSIDE_MIN:
                    continue
                z = a[2] + (t0 + t1) / 2 * (b[2] - a[2])
                if o['deck']:
                    # a leg that goes on and off by the deck's ends is on it; a point of the leg on the deck counts
                    # only when it lies on the ground or the water under it (a path drawn along a bridge before follow
                    # ground took the deck)
                    low = [p[2] for p, inside in ((a, got[0] <= 1e-9), (b, got[1] >= 1 - 1e-9))
                           if inside and under_deck(o, p[0], p[1], p[2])]
                    if not low:
                        continue
                    why = 'goes under the deck of'
                elif o['bottom'] is not None and o['bottom'] > z + WALKER_HEIGHT:
                    continue
                elif o['top'] <= z + STEP_UNITS:
                    continue
                elif o['gate']:
                    why = 'passes the gate'
                else:
                    why = 'runs into'
            if o.get('walked') and o.get('walk') and walked_building(a, b, run, got, o):
                continue
            if o['stair'] and not o['deck']:
                if o['axis'] and _along(a, b, run, got, o):
                    continue
                if not o['axis'] and o.get('walk') and stair_walked(a, b, run, got, o):
                    continue
                why = 'enters the stairs from the side' if o['axis'] or o.get('walk') else \
                    'runs into the stairs (their axis unknown)'
            at = [_int(a[0] + t0 * (b[0] - a[0])), _int(a[1] + t0 * (b[1] - a[1]))]
            hits.append({'leg': i, 'id': o['id'], 'ref': o['ref'], 'kind': o['kind'], 'why': why, 'at': at,
                         'inside': _int(inside)})
        out.extend(sorted(hits, key=lambda h: (-h['inside'], h['id'], h['ref'])))
    return out


LAVA = 'crosses lava'            # a leg's why at a lava pool (crossings, lava_crossing)
LAVA_SAMPLE = 16.0               # units between two places of a leg read against a lava pool


def lava_crossing(a, b, run, o):
    """([x, y] where the leg A-B (RUN units long, level) first reaches lava, the units of it in lava) for the lava pool
    O (object_rows 'lava'), or None: a place of the leg (every LAVA_SAMPLE units, its height between the leg's ends)
    in the pool's visible part (where the land lies below the lava) and at most a step (STEP_UNITS) over its surface,
    the walker's feet in the lava. Without its visible part, its outline counts."""
    visible = o['lava']['visible'] if o.get('lava') else None
    n = max(1, int(math.ceil(run / LAVA_SAMPLE)))
    first, count = None, 0
    for k in range(n + 1):
        t = k / n
        x, y, z = a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), a[2] + t * (b[2] - a[2])
        if z > o['top'] + STEP_UNITS:
            continue
        if visible is None:
            inside = point_poly_distance((x, y), o['poly']) == 0
        else:
            inside = any(r[0] <= x <= r[2] and r[1] <= y <= r[3] for r in visible)
        if inside:
            count += 1
            first = first or [_int(x), _int(y)]
    return (first, _int(count * run / n)) if count else None


class LavaGround:
    """The land's lava rock squares of a game map (tools/game_map.py: squares.u16, a cell's 16 x 16 ground squares'
    texture numbers rows south to north in the order of the index's cells; the textures whose "lava" is true): the
    texture id at a place (at), or None where the ground is no lava rock."""

    def __init__(self, cells, squares, textures):
        lava = {int(t['n']): str(t['id']) for t in textures or [] if t.get('lava')}
        self.names, self.cells = lava, {}
        if not lava:
            return
        for k, (cx, cy) in enumerate(cells):
            part = squares[k * 256:(k + 1) * 256]
            if any(int(v) in lava for v in part):
                self.cells[(int(cx), int(cy))] = [int(v) for v in part]

    def at(self, x, y):
        cx, cy = math.floor(x / 8192), math.floor(y / 8192)
        part = self.cells.get((cx, cy))
        if part is None:
            return None
        i = min(15, int((x - cx * 8192) // 512))
        j = min(15, int((y - cy * 8192) // 512))
        return self.names.get(part[j * 16 + i])


def lava_ground_of(index, root):
    """The LavaGround of a made map (INDEX its index.json, ROOT the folder its "root" names), or None: its textures
    name no lava rock (a map made before tools/game_map.py TOOL_VERSION 4) or it has no squares file."""
    import array
    import sys
    from pathlib import Path
    textures = index.get('textures') or []
    name = (index.get('layers') or {}).get('squares')
    if not any(t.get('lava') for t in textures) or not name:
        return None
    try:
        raw = (Path(root) / name).read_bytes()
    except OSError:
        return None
    squares = array.array('H')
    squares.frombytes(raw[:len(raw) // 2 * 2])
    if sys.byteorder != 'little':
        squares.byteswap()
    return LavaGround(index.get('cells') or [], squares, textures)


LAVA_GROUND_SAMPLE = 64.0        # units between two places of a leg read against the lava rock ground


def lava_ground_legs(points, ground):
    """The legs of POINTS over lava rock ground (GROUND a LavaGround, or None): [{'leg': i, 'textures': [ids]}], in
    the order of the legs. It is information, never a crossing: the game hurts no one on a land texture (only a lava
    pool's script does)."""
    if ground is None or not ground.cells:
        return []
    out = []
    for i in range(len(points) - 1):
        a, b = points[i], points[i + 1]
        n = max(1, int(math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / LAVA_GROUND_SAMPLE)))
        got = {ground.at(a[0] + k / n * (b[0] - a[0]), a[1] + k / n * (b[1] - a[1])) for k in range(n + 1)}
        got.discard(None)
        if got:
            out.append({'leg': i, 'textures': sorted(got)})
    return out


def lava_ground_text(legs, numbers=None):
    """One line about LEGS (lava_ground_legs): "on lava rock ground (a land texture; it does not hurt): legs 3-4,
    7-8 (MA_lava03, MA_lavarock)", or '' for none."""
    if not legs:
        return ''
    first = [leg['leg'] + 1 if numbers is None else numbers[leg['leg']] for leg in legs]
    names = sorted({t for leg in legs for t in leg['textures']})
    return 'on lava rock ground (a land texture; it does not hurt): leg%s %s (%s)' % (
        's' if len(legs) > 1 else '', ', '.join('%d-%d' % (f, f + 1) for f in first), ', '.join(names))


GRID = 1024.0                    # the side of a square of the objects' lookup grid (global units)
_GRID_KEPT = [None, None]        # the list last indexed (held, so its id is never another's) and its grid


def _grid(objects):
    """{(gx, gy): [index into OBJECTS, ...]}: the objects whose box reaches each GRID square, made once per list."""
    if _GRID_KEPT[0] is objects and _GRID_KEPT[1][0] == len(objects):
        return _GRID_KEPT[1][1]
    cells = {}
    for n, o in enumerate(objects):
        x0, y0, x1, y1 = o['box']
        if o.get('hitbox'):                # a collision outline reaching past the drawn one
            hb = o['hitbox']
            x0, y0, x1, y1 = min(x0, hb[0]), min(y0, hb[1]), max(x1, hb[2]), max(y1, hb[3])
        for gx in range(math.floor(x0 / GRID), math.floor(x1 / GRID) + 1):
            for gy in range(math.floor(y0 / GRID), math.floor(y1 / GRID) + 1):
                cells.setdefault((gx, gy), []).append(n)
    _GRID_KEPT[:] = [objects, (len(objects), cells)]
    return cells


def _near(objects, cells, box, margin):
    """The objects whose box may reach BOX grown by MARGIN, in their order in OBJECTS."""
    found = set()
    for gx in range(math.floor((box[0] - margin) / GRID), math.floor((box[2] + margin) / GRID) + 1):
        for gy in range(math.floor((box[1] - margin) / GRID), math.floor((box[3] + margin) / GRID) + 1):
            found.update(cells.get((gx, gy), ()))
    return [objects[n] for n in sorted(found)]


def pieces_walked(points, objects):
    """The decks and stairs (object_rows 'deck' or 'stair') whose outline a leg of POINTS runs inside for more than
    INSIDE_MIN units: the walked-on pieces the crossing check let a leg over or along (or listed), in OBJECTS' order."""
    cells, seen = _grid(objects), set()
    for i in range(len(points) - 1):
        a, b = points[i], points[i + 1]
        run = math.hypot(b[0] - a[0], b[1] - a[1])
        if run == 0:
            continue
        box = [min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])]
        for o in _near(objects, cells, box, 0.0):
            if (o['deck'] or o['stair'] or o.get('walked')) and id(o) not in seen:
                got = clip_convex(a, b, o['poly'])
                if got and (got[1] - got[0]) * run > INSIDE_MIN:
                    seen.add(id(o))
    return [o for o in objects if id(o) in seen]


STAIR_SAMPLE = 16.0              # units between two points of a leg read on a stair's walking surface (stair_walked)
STAIR_RISE = 2 * STEP_UNITS      # the most the surface may rise or fall between two of them (68): the steps as their
#                                  model draws them (Ald'ruhn's Redoran steps drop 62 at a riser) on the walking
#                                  surface's 32-unit grid; a stair's side wall stands 160 to 380 over its treads


def ground_at(o, x, y):
    """The land's height under the stairs O at X Y, as tools/game_map.py read it into the row beside its walking
    surface (one for each of its squares), or None (no land there, or a row without it)."""
    w, g = o.get('walk'), o.get('ground')
    if not w or not g:
        return None
    nx, ny = int(w[3]), int(w[4])
    i, j = math.floor((x - w[0]) / w[2]), math.floor((y - w[1]) / w[2])
    if not (0 <= i < nx and 0 <= j < ny):
        return None
    v = g[j * nx + i]
    return None if v is None else float(v)


def stair_walked(a, b, run, got, o):
    """The leg A-B (its part GOT = (t0, t1) inside the outline of the stairs O, RUN its level length) walks up or down
    the stairs on their walking surface (walk_levels): where it first meets the surface, the walker steps on from the
    height it comes from (on_stairs); from there, every STAIR_SAMPLE units, the nearest level rises or falls by at
    most STAIR_RISE; where it last meets the surface, it steps off the same way. For stairs whose axis is not read
    from their model (a curved flight, one that climbs along both its sides): a leg through their side meets a level
    far over the ground it comes from, or a rise no step makes. A leg that meets no surface at all only crosses the
    outline."""
    t0, t1 = got
    n = max(1, math.ceil((t1 - t0) * run / STAIR_SAMPLE))
    level, last = None, None
    for k in range(n + 1):
        t = t0 + (t1 - t0) * k / n
        x, y, z = a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), a[2] + t * (b[2] - a[2])
        lv = walk_levels(o, x, y)
        if not lv:
            continue
        last = (t, x, y, z, lv)
        if level is None:
            level = on_stairs(o, lv, x, y, z, t0 <= 1e-9 and k == 0)
            if level is None:
                return False
            continue
        near = min(lv, key=lambda h: abs(h - level))
        if abs(near - level) > STAIR_RISE:
            return False
        level = near
    if level is None:
        return True
    t, x, y, z, lv = last
    return on_stairs(o, [level], x, y, z, t1 >= 1 - 1e-9 and t >= t1 - 1e-9) is not None


def walked_building(a, b, run, got, o):
    """The leg A-B (its part GOT = (t0, t1) inside the outline of the building O, RUN its level length) keeps to the
    platforms and walkways of a building walked on outside (a Vivec canton, its walking surface walk_levels): the
    walker starts at the leg's height where it goes in (a point of the path on the building: that point's height);
    every STAIR_SAMPLE units, a level within STAIR_RISE of the walker, or of the leg's own height there (the path
    drawn over a walkway that carries the walker, its points on the walkway's ends), is stepped onto (up or down);
    where the building's only levels are lower than the walker (its base under the water, a platform below), nothing
    of it is under foot and the walker keeps the leg's own height (on a bridge, in the water); where a level stands
    higher with none at either height, the leg runs into it (the building's wall, a platform's side seen from the
    water). The surface holds the tops of things only, so a leg that swims under a platform is listed too."""
    t0, t1 = got
    n = max(1, math.ceil((t1 - t0) * run / STAIR_SAMPLE))
    h = None
    for k in range(n + 1):
        t = t0 + (t1 - t0) * k / n
        x, y, z = a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), a[2] + t * (b[2] - a[2])
        if h is None:
            h = z
        lv = walk_levels(o, x, y)
        if not lv:
            continue
        near = [v for v in lv if abs(v - h) <= STAIR_RISE or abs(v - z) <= STAIR_RISE]
        if near:
            h = min(near, key=lambda v: abs(v - h))
        elif all(v < h - STAIR_RISE for v in lv):
            h = z
        else:
            return False
    return True


def on_stairs(o, levels, x, y, z, point):
    """The level of LEVELS (the stairs O's walking surface at X Y) a walker steps onto there, or None: for a POINT of
    the path on the stairs, the level within DECK_SLACK of its height Z, or the one nearest to it when Z is the land
    under the stairs (follow ground gave the point the land's height: ground_at); for a leg coming from off the stairs,
    the level within DECK_SLACK of the land there (or of the leg's height where the land is not known)."""
    g = ground_at(o, x, y)
    near = lambda h: min(levels, key=lambda v: abs(v - h))
    if point:
        if abs(near(z) - z) <= DECK_SLACK or (g is not None and abs(z - g) <= DECK_SLACK):
            return near(z)
        return None
    start = z if g is None else g
    return near(start) if abs(near(start) - start) <= DECK_SLACK else None


def _along(a, b, run, got, o):
    """The leg A-B walks along the stair O: within 35 degrees of its axis, going in and out by its ends."""
    ax, ay = o['axis']
    dx, dy = (b[0] - a[0]) / run, (b[1] - a[1]) / run
    if abs(dx * ax + dy * ay) < STAIR_ALONG:
        return False
    proj = [p[0] * ax + p[1] * ay for p in o['poly']]
    lo, hi = min(proj), max(proj)
    band = STAIR_END * (hi - lo)
    for t, inside in ((got[0], got[0] == 0.0), (got[1], got[1] == 1.0)):
        if inside:
            continue                                 # this end of the leg is on the stairs
        s = (a[0] + t * (b[0] - a[0])) * ax + (a[1] + t * (b[1] - a[1])) * ay
        if lo + band < s < hi - band:
            return False
    return True


def crossing_text(hit, numbers=None):
    """One line about a crossing: "leg 3-4 runs into ex_hlaalu_steps_04 (ref 32634)", "leg 5-6 crosses lava:
    in_lava_1024 (ref 8123)"; NUMBERS the points' numbers as shown (1-based by default)."""
    first = hit['leg'] + 1 if numbers is None else numbers[hit['leg']]
    return 'leg %d-%d %s%s %s%s%s' % (first, first + 1, hit['why'], ':' if hit['why'] == LAVA else '', hit['id'],
                                    ' (ref %d)' % hit['ref'] if hit['ref'] else '',
                                    '; gate: opening not checked' if hit['why'] == 'passes the gate' else '')


def _side(p, a, b):
    """The distance of P from the line A-B, level (x y only)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = math.hypot(dx, dy)
    if d == 0:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (d * d)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def simplify(points, side, rise=None):
    """POINTS ([x, y, z, ...]) with fewer points: every dropped point lies within SIDE units to the side of the
    straight line between the points kept around it, and (RISE given) within RISE units of its height along that line
    (a stair's landing is kept). The first and the last are always kept (Ramer-Douglas-Peucker)."""
    if len(points) < 3:
        return [list(p) for p in points]
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        i, j = stack.pop()
        worst, at = -1.0, None
        a, b = points[i], points[j]
        run = math.hypot(b[0] - a[0], b[1] - a[1])
        for k in range(i + 1, j):
            p = points[k]
            off = _side(p, a, b)
            over = off > side
            if rise is not None:
                t = 0.0 if run == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * (b[0] - a[0]) +
                                                            (p[1] - a[1]) * (b[1] - a[1])) / (run * run)))
                dz = abs(p[2] - (a[2] + t * (b[2] - a[2])))
                over = over or dz > rise
                off = max(off, dz * side / rise if rise else dz)
            if over and off > worst:
                worst, at = off, k
        if at is not None:
            keep[at] = True
            stack.append((i, at))
            stack.append((at, j))
    return [list(p) for p, k in zip(points, keep) if k]


def route_paths(route, side=24.0, rise=24.0):
    """A recorded walk as intended paths, one per open-world segment, each simplified (side and rise as the engine
    keeps its points: AW_ROUTE_SIDE, AW_ROUTE_RISE) and named after the segment and how it was left (a door, a gap):
    [{'points': [[x, y, z], ...], 'left': ..., 'door': ...}]. A room's segment is in its own units and is left out
    (the map shows the open world)."""
    out = []
    for seg in route['segments']:
        if not seg['world'] or not seg['points']:
            continue
        pts = [s['p'] for s in seg['points']]
        out.append({'points': [[round(v) for v in p] for p in simplify(pts, side, rise)], 'left': seg['left'],
                    'door': seg['door'], 'recorded': len(pts)})
    return out


def check_path(value, map_id=None):
    """The page's save (aw-map-path-1), checked and cleaned: name, created, map, colour, kind, points; a ValueError
    naming what is wrong otherwise. MAP_ID, when given, is the map it must have been drawn on."""
    if not isinstance(value, dict) or value.get('format') != PATH_FORMAT:
        raise ValueError('not an aw-map-path-1 file')
    name = clean_name(value.get('name'))
    created = value.get('created')
    if not isinstance(created, str) or not 1 <= len(created) <= 64:
        raise ValueError('created is a time stamp text')
    colour = value.get('colour') or '#4da3ff'
    if not COLOUR.match(colour):
        raise ValueError('a colour is #rrggbb')
    kind = value.get('kind') or 'manual'
    if kind not in KINDS:
        raise ValueError('kind is one of ' + ', '.join(KINDS))
    the_map = value.get('map')
    if the_map is not None and (not isinstance(the_map, str) or not re.match(r'^[0-9a-f]{1,64}$', the_map)):
        raise ValueError('map is the id of the map it was drawn on')
    if map_id is not None and the_map not in (None, map_id):
        raise ValueError('drawn on another map (%s, not %s)' % (the_map, map_id))
    raw = value.get('points')
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_POINTS:
        raise ValueError('a path has 1 to %d points' % MAX_POINTS)
    points = []
    for p in raw:
        g = p.get('g') if isinstance(p, dict) else None
        if not isinstance(g, list) or len(g) != 3:
            raise ValueError('a point is {"g": [x, y, z], ...}')
        x, y, z = (_int(v) for v in g)
        zsrc = p.get('zsrc', 'land')
        if zsrc not in ZSRC:
            raise ValueError('zsrc is one of ' + ', '.join(ZSRC))
        row = {'g': [x, y, z], 'cell': cell_of(x, y), 'local': [round(v, 2) for v in cell_local(x, y, z)],
               'zsrc': zsrc}
        notes = clean_notes(p.get('notes'))
        if notes:
            row['notes'] = notes
        node = clean_node(p.get('node'))
        if node:
            row['node'] = node
        deck = clean_deck(p.get('deck'))
        if deck and zsrc in DECK_ZSRC:
            row['deck'] = deck
        remark = clean_comment(p.get('comment'))
        if remark:
            row['comment'] = remark
        uses = clean_uses(p.get('uses'))   # ROUTE-SWITCH-PRESS-77: the switches used on the way to it
        if uses:
            row['uses'] = uses
        points.append(row)
    out = {'format': PATH_FORMAT, 'name': name, 'created': created, 'map': the_map, 'colour': colour.lower(),
           'kind': kind, 'points': points}
    title = clean_title(value.get('title'))
    if title:
        out['title'] = title
    find = clean_find(value.get('find'))
    if find:
        out['find'] = find
    ground = value.get('followground', True)
    if not isinstance(ground, bool):
        raise ValueError('followground is true or false')
    out['followground'] = ground
    if not ground:                                      # every point's Z its own: none is walked on a deck
        for row in points:
            row.pop('deck', None)
    note = value.get('note')
    if note is not None and not isinstance(note, str):
        raise ValueError('a note is a text')
    if note and note.strip():
        if len(note) > MAX_FREE_NOTE:
            raise ValueError('a note is at most %d characters' % MAX_FREE_NOTE)
        out['note'] = note
    # the places picked for its fields (optional, MAP-SAVE-PICKED-PLACES-77): those its title, note, from and to still
    # hold (From and To as the page typed them, when it sent them); a save without them reads as before
    texts = {'title': out.get('title') or '', 'note': out.get('note') or ''}
    texts.update({k: value[k] for k in ('from', 'to') if isinstance(value.get(k), str)})
    places = clean_places(value.get('places'), texts)
    if places:
        out['places'] = places
    return out


def path_awpoint(path, head=()):
    """The .awpoint text of a checked aw-map-path-1 save (check_path), its points' Z as they are (follow ground on: the
    surface's, filled in by the page; off: each point's own), its FOLLOWGROUND and FIND lines; the path's own note
    about it kept word for word in '# note:' lines (note_lines), each point's comment in '# comment:' lines after
    it, each point walked on a deck its '# deck:' line (its deck mark, with the Z of the deck's walking surface; the
    point's own line as it is); HEAD further comment rows first; the places picked for its fields after them, one
    '# FIELD place:' row each (MAP-SAVE-PICKED-PLACES-77)."""
    comments = ['kind=%s map=%s created=%s' % (path['kind'], path['map'] or '-', path['created'].replace(' ', '_'))]
    head = list(head) + (note_lines('note', path['note']) if path.get('note') else [])
    return awpoint_text([p['g'] for p in path['points']], path['name'], path['colour'], comments,
                        notes=[p.get('notes') for p in path['points']], title=path.get('title'), head=head,
                        nodes=[p.get('node') for p in path['points']], find=path.get('find'),
                        followground=path.get('followground', True),
                        point_comments=[p.get('comment') for p in path['points']],
                        decks=[p.get('deck') if p.get('zsrc', 'land') in DECK_ZSRC else None
                               for p in path['points']],
                        uses=[p.get('uses') for p in path['points']], places=path.get('places'))


def awpoint_path(text, name=None, created='', map_id=None, kind='manual'):
    """An .awpoint read back as a page save (aw-map-path-1): its points with their own Z, as drawn, their notes,
    nodes, deck marks (a follow-ground point's '# deck:' line, kept on its "land" point) and comments, its title, its
    note and the places picked for its fields."""
    got = parse_awpoint(text)
    if got['place'] != 'EXTERIOR':
        raise ValueError('an interior path is not drawn on the world map')
    ground = got['followground']
    return check_path({'format': PATH_FORMAT, 'name': name or got['name'] or 'imported', 'created': created or '-',
                       'map': map_id, 'colour': got['colour'] or '#4da3ff', 'kind': kind, 'title': got['title'],
                       'note': got['note'], 'find': got['find'], 'followground': ground, 'places': got['places'],
                       'points': [{'g': p, 'zsrc': 'land' if ground else 'own', 'notes': n, 'node': d,
                                   'deck': k if ground else None, 'comment': c, 'uses': u}
                                  for p, n, d, k, c, u in zip(got['points'], got['notes'], got['nodes'], got['decks'],
                                                              got['point_comments'], got['uses'])]})


def deck_near(o, x, y, z, prev):
    """The height a follow-ground point at X Y Z picks the level of the deck O by (deck_height's NEAR): its own Z when
    it is on the deck or above it, else (under it: under_deck, the land's or the water's height there, as a path
    saved before the map knew the deck has it) the height the walker comes from, PREV (the walked height of the
    point before, walked_z), and without one (the first point) None: the deck's main level (the one most of it is
    at there, the top of a silt strider's port where the strider stands)."""
    return prev if o is not None and under_deck(o, x, y, z) else z


def deck_place(x, y, z, prev, objects):
    """Where follow ground walks a point at X Y Z on a deck of OBJECTS (deck_at with the steps and stairs, deck_near;
    PREV the walked height of the point before, or None): (the deck's row, its height there); (the row, None) where
    the only one holding X Y has no walking surface read (unmeasured_at: UNMEASURED, no height); None where none
    holds X Y."""
    near = deck_near(deck_at(x, y, objects, near=z, stairs=True), x, y, z, prev)
    o = deck_at(x, y, objects, near=near, stairs=True)
    if o is None:
        u = unmeasured_at(x, y, objects, stairs=True)
        return None if u is None else (u, None)
    return o, _int(deck_height(o, x, y, near))


def mark_decks(path, objects, unmeasured=None):
    """Mark the follow-ground points of PATH (check_path) that lie on a deck, steps or stairs or a canton of OBJECTS
    (object_rows; deck_place) with what they are walked on and the Z of its walking surface there (deck_mark), as the
    Map page does once it has read the map's objects: in order, each where deck_place puts it (by its walked height,
    walked_z, when it is on the deck; one at the height under the deck by the walked height of the point before, the
    first point then on the deck's main level). A point's own Z, its line as drawn, is NEVER changed; a point no deck
    holds loses a mark it had. A point on an object whose walking surface the map has not read is UNMEASURED: given no
    height, its mark (if it has one) left as it is, and listed in UNMEASURED (a list, when given: {'point', 'z', 'deck':
    the object's mark without a Z}). A point whose height came from the build (floor) or is its own, and every point
    of a path with follow ground off, is left as it is. Returns the marks put, changed or taken off: [{'point': n (from
    1), 'z': its own Z, kept, 'walked': the deck's Z (None for a mark taken off), 'deck': the mark or None}]; PATH's
    points' deck marks are changed in place, nothing else."""
    changed = []
    if not objects or not path.get('followground', True):
        return changed
    prev = None
    for k, p in enumerate(path['points']):
        x, y, z = p['g']
        if p.get('zsrc', 'land') in DECK_ZSRC:
            got = deck_place(x, y, walked_z(z, p.get('deck')), prev, objects)
            if got is not None and got[1] is None:
                if unmeasured is not None:
                    unmeasured.append({'point': k + 1, 'z': z, 'deck': deck_mark(got[0])})
                prev = walked_z(z, p.get('deck'))
                continue
            mark = deck_mark(got[0], got[1]) if got is not None else None
            if mark != (p.get('deck') or None):
                changed.append({'point': k + 1, 'z': z, 'walked': got[1] if got else None, 'deck': mark})
            if mark:
                p['deck'] = mark
            else:
                p.pop('deck', None)
        prev = walked_z(z, p.get('deck'))
    return changed


def marked_text(text, objects, what='the map', unmeasured=None):
    """A follow-ground .awpoint TEXT with its points marked on the decks of OBJECTS as mark_decks marks them (the
    save's rule): (the new text, the marks as mark_decks returns them; the points it could not measure in UNMEASURED,
    as mark_decks lists them, their lines left as they are). Only '# deck:' lines change: a marked point gets its
    '# deck: KIND ref N RECORD z Z' line after it (after its '# node:' line, an old '# deck:' line replaced), a point
    no deck holds loses its old one, and a comment before the place says how many points and against what (WHAT).
    Every other line, each point's own line first, is kept byte for byte. TEXT itself (the file as the maintainer drew
    it) is never changed: the caller writes a copy."""
    got = parse_awpoint(text)
    if got['place'] != 'EXTERIOR' or not got['followground']:
        return text, []
    path = {'followground': True, 'points': [{'g': list(p), 'zsrc': 'land', 'deck': d}
                                             for p, d in zip(got['points'], got['decks'])]}
    changed = mark_decks(path, objects, unmeasured)
    if not changed:
        return text, []
    marks = {c['point'] - 1: c for c in changed}
    lines = text.split('\n')
    eol = '\r' if lines and lines[0].endswith('\r') else ''     # a file written with CR LF keeps them
    out, k, skip, placed = [], -1, False, False
    for line in lines:
        p = line.lstrip(' \t').rstrip('\r')
        if skip and p.startswith('#') and p[1:].strip().startswith('node: '):
            out.append(line)
            continue
        if skip and p.startswith('#') and p[1:].strip().startswith('deck: '):
            continue                                       # the old mark: the new one follows (or none)
        if skip:
            if marks[k]['deck']:
                out.append('# deck: ' + marks[k]['deck'] + eol)
            skip = False
        if p and p[0] != '#' and POINT_LINE.match(p):
            k += 1
            skip = k in marks
        elif not placed and p == 'EXTERIOR':
            n = sum(1 for c in changed if c['deck'])
            out.append(comment_line('decks: %d point%s walked on a deck: its walking surface\'s Z in the \'# deck:\' '
                                    'line (%s); every point as drawn' % (n, '' if n == 1 else 's', what))[:MAX_LINE]
                       + eol)
            placed = True
        out.append(line)
    if skip and marks[k]['deck']:
        out.append('# deck: ' + marks[k]['deck'] + eol)
    new = '\n'.join(out)
    parse_awpoint(new)                                     # read as the engine reads it, or a ValueError
    return new, changed


# ---- the bridges: walked across in one straight leg on the deck ----
# A route's points on one bridge are walked as one straight leg along its deck, from where the route comes onto the
# deck to where it leaves it, at the deck's height, the bridge itself the landmark (the maintainer's order,
# 2026-12-27; ROUTE-WALK-BRIDGE-STRAIGHT-77).
BRIDGE_NAME = re.compile(r'bridge|^ex_vivec_bt?_', re.I)   # a deck that spans: a rope, Dwemer, Imperial, Hlaalu or root
#   bridge, a natural arch, a Vivec bridge piece; never a platform, a dock, a canal side or a silt strider's port
BRIDGE_LINE = re.compile(r'^#\s*bridge:\s*([a-z_]{1,16} ref [0-9]{1,9} [^;]{1,64}?);\s*drawn points (\d+)-(\d+) '
                         r'(walked as one straight leg|kept as drawn)')
BRIDGE_END = 16.0      # an end of the straight leg stands this far inside the end of the deck's squares
BRIDGE_ALONG = 30.0    # degrees: a route this near the line along a bridge's deck walks that line


def is_bridge(o):
    """The deck O (object_rows) is a bridge the walk crosses in one straight leg along its deck: a deck whose record
    says bridge, or a Vivec bridge piece (BRIDGE_NAME)."""
    return bool(o.get('deck') and BRIDGE_NAME.search(o['id']) and not GATE_NAME.search(o['id']))


def deck_line(o):
    """The line along the bridge O's walking surface (walk_grid): (mx, my, ux, uy, lo, hi), the middle of its squares,
    the direction it is longest in (the squares' principal axis, a unit vector) and how far its squares reach along
    it each way from the middle; None without two squares to stand on."""
    w = o.get('walk')
    if not w:
        return None
    x0, y0, step, nx, ny = w[0], w[1], w[2], int(w[3]), int(w[4])
    pts = [(x0 + (i + 0.5) * step, y0 + (j + 0.5) * step) for j in range(ny) for i in range(nx)
           if w[5 + j * nx + i] is not None]
    if len(pts) < 2:
        return None
    mx, my = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    sxx = sum((p[0] - mx) ** 2 for p in pts)
    syy = sum((p[1] - my) ** 2 for p in pts)
    sxy = sum((p[0] - mx) * (p[1] - my) for p in pts)
    a = 0.5 * math.atan2(2 * sxy, sxx - syy)
    ux, uy = math.cos(a), math.sin(a)
    along = [(p[0] - mx) * ux + (p[1] - my) * uy for p in pts]
    return mx, my, ux, uy, min(along), max(along)


def _on_deck(o, x, y):
    return _holds(o, x, y) and bool(walk_levels(o, x, y))


def _deck_crossing(a, b, o, first):
    """The first (FIRST) or the last place of the leg A-B, every STAIR_SAMPLE units, on the bridge O's walking
    surface; None when none is."""
    n = max(1, math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / STAIR_SAMPLE))
    for k in (range(n + 1) if first else range(n, -1, -1)):
        x, y = a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n
        if _on_deck(o, x, y):
            return x, y
    return None


def _deck_end(o, line, xy):
    """XY put on the bridge's line (deck_line), BRIDGE_END inside its ends, then moved towards its middle a sample at
    a time until it stands on the deck: (x, y), or None."""
    mx, my, ux, uy, lo, hi = line
    t = (xy[0] - mx) * ux + (xy[1] - my) * uy
    t = min(max(t, lo + BRIDGE_END), hi - BRIDGE_END)
    for _ in range(8):
        x, y = mx + t * ux, my + t * uy
        if _on_deck(o, x, y):
            return x, y
        t -= math.copysign(min(STAIR_SAMPLE, abs(t)), t)
    return None


def _straight_leg(o, a, b, z):
    """The straight leg A-B (x, y) walked on the bridge O's deck from the level Z at A: (the level at B, None) when
    every STAIR_SAMPLE units it stands on the deck and the level it is on rises or falls by at most STAIR_RISE, else
    (None, why)."""
    n = max(1, math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / STAIR_SAMPLE))
    level = z
    for k in range(n + 1):
        x, y = a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n
        lv = walk_levels(o, x, y) if _holds(o, x, y) else []
        if not lv:
            return None, 'its deck bends at %d %d' % (_int(x), _int(y))
        near = min(lv, key=lambda v: abs(v - level))
        if abs(near - level) > STAIR_RISE:
            return None, 'a rise of %d at %d %d that no step makes' % (_int(abs(near - level)), _int(x), _int(y))
        level = near
    return level, None


def bridge_stretches(text, objects):
    """The bridge stretches of the follow-ground route TEXT (an .awpoint, its points marked on the decks: mark_decks,
    marked_text): each run of consecutive points whose '# deck:' marks name one bridge of OBJECTS (is_bridge) ->
    [{'first', 'last' (0-based point numbers), 'bridge' (the row), 'name' (its mark without a Z: KIND ref N RECORD),
    'straight' (True: walked as one straight leg), 'entry', 'exit' ([x, y, z] on its deck, or None), 'why'}]. The
    straight leg runs from where the route comes onto the deck (the leg from the point before; the first point itself
    when the route starts on it) to where it leaves it (the leg to the point after; the last point when it ends on
    it), both put on the line along the deck (deck_line), the entry at the deck's level nearest the height the walker
    comes from and every STAIR_SAMPLE units on the deck (_straight_leg). Kept as drawn ('straight' False, 'why' the
    numbers): a stretch the straight line leaves the deck on, one with a rise no step makes, one that only touches the
    bridge, one of whose points carries a NOTE, a node or a USE before it (after the first)."""
    got = parse_awpoint(text)
    if got['place'] != 'EXTERIOR' or not got['followground']:
        return []
    by_name = {}
    for o in objects or ():
        if is_bridge(o) and o.get('walk'):
            by_name.setdefault(deck_mark(o), o)
    pts, decks = got['points'], got['decks']
    done = {b['first'] - 1 for b in bridge_legs(text)}        # a stretch walked already ('# bridge:' before it)
    runs, k = [], 0
    while k < len(pts):
        name = deck_name(decks[k]) if decks[k] else None
        o = by_name.get(name)
        if o is None:
            k += 1
            continue
        j = k
        while j + 1 < len(pts) and decks[j + 1] and deck_name(decks[j + 1]) == name:
            j += 1
        if k not in done:
            runs.append((k, j, o, name))
        k = j + 1
    out = []
    for i, j, o, name in runs:
        s = {'first': i, 'last': j, 'bridge': o, 'name': name, 'straight': False, 'entry': None, 'exit': None,
             'why': None}
        out.append(s)
        busy = [n + 1 for n in range(i, j + 1) if got['notes'][n] or got['nodes'][n] or (n > i and got['uses'][n])]
        if busy:
            s['why'] = 'point %d carries a NOTE, a node or a USE before it' % busy[0]
            continue
        line = deck_line(o)
        came = walked_z(pts[i - 1][2], decks[i - 1]) if i else walked_z(pts[i][2], decks[i])
        ra = (pts[i][0], pts[i][1]) if i == 0 else \
            _deck_crossing(pts[i - 1], pts[i], o, True) or (pts[i][0], pts[i][1])
        rb = (pts[j][0], pts[j][1]) if j == len(pts) - 1 else \
            _deck_crossing(pts[j], pts[j + 1], o, False) or (pts[j][0], pts[j][1])
        # the line along the deck when the route goes along it (within BRIDGE_ALONG degrees), its ends where the
        # route comes on and goes off (its first and last points themselves at the route's own start and end); else,
        # or when that line leaves the deck, the route's own way across it: where it comes onto the deck to where it
        # leaves it
        tries = []
        run = math.hypot(rb[0] - ra[0], rb[1] - ra[1])
        if line is not None and run > 0 and \
                abs((rb[0] - ra[0]) * line[2] + (rb[1] - ra[1]) * line[3]) / run >= math.cos(math.radians(BRIDGE_ALONG)):
            tries.append((ra if i == 0 else _deck_end(o, line, ra), rb if j == len(pts) - 1 else _deck_end(o, line, rb)))
        tries.append((ra, rb))
        why = None              # kept as drawn: why the last try (the route's own way across the deck) failed
        for a, b in tries:
            if a is None or b is None:
                why = 'no deck at the end of the line along it'
                continue
            if math.hypot(b[0] - a[0], b[1] - a[1]) < 2 * STAIR_SAMPLE:
                why = 'the route only touches the bridge (%d units on it)' % _int(math.hypot(b[0] - a[0], b[1] - a[1]))
                continue
            za = deck_height(o, a[0], a[1], came)
            zb, why = _straight_leg(o, a, b, za) if za is not None else (None, 'no deck under its entry')
            if why is None:
                break
        if why:
            s['why'] = why
            continue
        s.update(straight=True, entry=[_int(a[0]), _int(a[1]), _int(za)], exit=[_int(b[0]), _int(b[1]), _int(zb)],
                 why='walked as one straight leg on its deck, Z %d to %d' % (_int(za), _int(zb)))
    return out


def straight_bridges(text, objects, what='the map'):
    """The follow-ground route TEXT (marked on the decks: marked_text) as it is walked across its bridges
    (bridge_stretches): (the new text, the stretches). A stretch walked as one straight leg has its points' lines,
    with their '# deck:' and comment lines, replaced by a '# bridge: KIND ref N RECORD; drawn points A-B walked as one
    straight leg ...' line and two points, its entry and its exit on the deck, each with its '# deck:' line (their Z
    the deck's); a stretch kept as drawn gets a '# bridge: ...; drawn points A-B kept as drawn: WHY' line before its
    first point; a comment before the place says how many and against what (WHAT). Every other line is kept byte for
    byte; TEXT itself (the route as drawn) is never changed: the caller writes a copy. Read back as the engine reads
    it, or a ValueError."""
    stretches = bridge_stretches(text, objects)
    if not stretches:
        return text, []
    at = {s['first']: s for s in stretches}
    lines = text.split('\n')
    eol = '\r' if lines and lines[0].endswith('\r') else ''
    out, k, dropping, placed = [], -1, None, False
    for line in lines:
        p = line.lstrip(' \t').rstrip('\r')
        if p and p[0] != '#' and POINT_LINE.match(p):
            k += 1
            if dropping is not None and k <= dropping:
                continue
            dropping = None
            s = at.get(k)
            if s is not None:
                head = '%s; drawn points %d-%d ' % (s['name'], s['first'] + 1, s['last'] + 1)
                out.append(comment_line('bridge: ' + head + (s['why'] if s['straight'] else
                                                             'kept as drawn: ' + s['why'])) + eol)
                if s['straight']:
                    for e in (s['entry'], s['exit']):
                        out.append('%d %d %d%s' % (e[0], e[1], e[2], eol))
                        out.append('# deck: ' + deck_mark(s['bridge'], e[2]) + eol)
                    dropping = s['last']
                    continue
            out.append(line)
            continue
        if dropping is not None:
            word = p.split(None, 1)[0] if p else ''
            if word in ('USE', 'FIND'):
                dropping = None                  # the point after the stretch's USE, or the route's FIND
                out.append(line)
            elif not p:
                out.append(line)
            continue                             # a dropped point's node, deck and comment lines
        if not placed and p == 'EXTERIOR':
            n = sum(1 for s in stretches if s['straight'])
            out.append(comment_line('bridges: %d of %d bridge stretch%s walked as one straight leg (%s)' % (
                n, len(stretches), '' if len(stretches) == 1 else 'es', what)) + eol)
            placed = True
        out.append(line)
    new = '\n'.join(out)
    parse_awpoint(new)
    return new, stretches


# ---- the walked copy: a point on a measured walking surface walked at its height ----
DRAWN_LINE = re.compile(r'^#\s*drawn z ([+-]?[0-9]{1,7})\s*$')   # the point's Z as he drew it, in the walked copy
LAST_NUMBER = re.compile(r'^(.*?)([+-]?[0-9]{1,7})([ \t]*)$')


def drawn_heights(text):
    """{point number (from 1): its Z as drawn} of the walked copy TEXT: each point whose line carries the height of
    its measured walking surface (walked_heights) and its own drawn Z in a '# drawn z Z' line after it."""
    out, k = {}, 0
    for line in text.split('\n'):
        p = line.strip()
        if p and p[0] != '#' and POINT_LINE.match(p):
            k += 1
            continue
        m = DRAWN_LINE.match(p)
        if m and k and k not in out:
            out[k] = int(m.group(1))
    return out


def walked_heights(text, objects, what='the map'):
    """The copy of the follow-ground route TEXT (marked on the decks: marked_text) the walk is given: each point whose
    '# deck:' mark names an object of OBJECTS whose walking surface this map has read, with a level within a unit of
    the mark's Z at the point's X Y, gets that Z in its own line (X and Y as drawn, every separator kept), and its Z as
    drawn in a '# drawn z Z' line after its '# node:' and '# deck:' lines. A mark that names no such object or no such
    level (an unmeasured object, a mark written from an object's top on a map that had not read its walking surface)
    is never written into the point. Every other line is kept byte for byte, but for the '# decks:' comment, which no
    longer says every point is as drawn, and a '# heights:' comment before the place. The walk then arrives on the
    deck, its stairs and landings, never on the land under them. (the new text, [{'point' (from 1), 'drawn', 'z',
    'deck'}]); TEXT itself is never changed, the caller writes a copy. Read back as the engine reads it, or a
    ValueError."""
    got = parse_awpoint(text)
    if got['place'] != 'EXTERIOR' or not got['followground']:
        return text, []
    by_name = {}
    for o in objects or ():
        if walked_row(o) and o.get('walk'):
            by_name.setdefault(deck_mark(o), o)
    kept = drawn_heights(text)
    writes = {}
    for k, (p, mark) in enumerate(zip(got['points'], got['decks'])):
        z = deck_z(mark)
        o = by_name.get(deck_name(mark)) if mark else None
        if z is None or o is None or p[2] == z or not any(abs(v - z) <= 1 for v in walk_levels(o, p[0], p[1]) or ()):
            continue
        writes[k] = {'point': k + 1, 'drawn': kept.get(k + 1, p[2]), 'z': z, 'deck': deck_name(mark)}
    if not writes:
        return text, []
    lines = text.split('\n')
    eol = '\r' if lines and lines[0].endswith('\r') else ''
    out, k, pending, placed = [], -1, None, False
    for line in lines:
        p = line.lstrip(' \t').rstrip('\r')
        body = p[1:].strip() if p.startswith('#') else None
        if pending is not None and body is not None and (body.startswith('node: ') or body.startswith('deck: ')):
            out.append(line)
            continue
        if pending is not None:
            if pending['point'] not in kept:
                out.append(comment_line('drawn z %d' % pending['drawn']) + eol)
            pending = None
        if p and p[0] != '#' and POINT_LINE.match(p):
            k += 1
            if k in writes:
                m = LAST_NUMBER.match(line.rstrip('\r'))
                out.append(m.group(1) + str(writes[k]['z']) + m.group(3) + eol)
                pending = writes[k]
                continue
        elif body is not None and body.startswith('decks: ') and body.endswith('; every point as drawn'):
            out.append(line.rstrip('\r')[:-len('; every point as drawn')] + eol)
            continue
        elif not placed and p == 'EXTERIOR':
            n = len(writes)
            out.append(comment_line('heights: %d point%s at the Z of the walking surface measured under it (%s)' % (
                n, '' if n == 1 else 's', what)) + eol)
            placed = True
        out.append(line)
    if pending is not None and pending['point'] not in kept:
        out.append(comment_line('drawn z %d' % pending['drawn']) + eol)
    new = '\n'.join(out)
    parse_awpoint(new)
    return new, [writes[k] for k in sorted(writes)]


def measured_points(text):
    """The points (from 1) of the walked copy TEXT whose Z came from a measured walking surface: those with a '# drawn
    z' line (walked_heights) and the entry and exit of each bridge's straight leg (straight_bridges)."""
    got = set(drawn_heights(text))
    for b in bridge_legs(text):
        if b['straight']:
            got.update((b['first'], b['last']))
    return sorted(got)


def point_ranges(points):
    """[1, 2, 3, 7] -> '1-3, 7'."""
    runs = []
    for n in points:
        if runs and n == runs[-1][1] + 1:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    return ', '.join('%d' % a if a == b else '%d-%d' % (a, b) for a, b in runs)


def bridge_legs(text):
    """The bridges of a walked route TEXT (straight_bridges' '# bridge:' lines), in its own point numbers (from 1):
    [{'bridge': KIND ref N RECORD, 'first', 'last' (its entry and exit for a straight leg, its drawn points' first and
    last otherwise), 'straight'}], for the walk records: a stop on a bridge is a failure at that bridge."""
    out, k, pending = [], 0, None
    for line in text.split('\n'):
        p = line.strip()
        m = BRIDGE_LINE.match(p)
        if m:
            pending = m
            continue
        if p and p[0] != '#' and POINT_LINE.match(p):
            k += 1
            if pending is not None:
                straight = pending.group(4).startswith('walked')
                span = 1 if straight else int(pending.group(3)) - int(pending.group(2))
                out.append({'bridge': pending.group(1).strip(), 'first': k, 'last': k + span, 'straight': straight})
                pending = None
    return out


def bridge_stop(text, point, short=False):
    """What a walk that stopped at POINT (from 1) of the walked route TEXT stopped at when it is a bridge's
    (bridge_legs): 'at the bridge KIND ref N RECORD: ...' (SHORT: 'at KIND ref N RECORD: on its deck, points A-B' or
    'before its deck, point N', the same bridge and points in fewer words), else None. A stop on a bridge is a failure
    there, never a way round below it."""
    for b in bridge_legs(text):
        if b['first'] <= point <= b['last']:
            if b['straight'] and point == b['first']:
                if short:
                    return 'at %s: before its deck, point %d' % (b['bridge'], point)
                return 'at the bridge %s: stopped before its deck (the leg onto it, point %d)' % (b['bridge'], point)
            if short:
                return 'at %s: on its deck, points %d-%d' % (b['bridge'], b['first'], b['last'])
            return 'at the bridge %s: stopped on its deck (%s, points %d-%d)' % (
                b['bridge'], 'its straight leg' if b['straight'] else 'its points as drawn', b['first'], b['last'])
    return None


ORIGIN_ABOVE_FEET = -MINS[2] / MAP_SCALE   # 66.5 global units: the player's origin (the debug HUD's global Z) over his feet


def point_surface(x, y, z, objects, land, water=None, prev=None):
    """The surface a follow-ground route's point at X Y Z (its walked height, walked_z) is walked on, as the Map page
    and its save mark it (mark_decks): the deck
    holding X Y (deck_place, by PREV, the point before, or for the first point none: its main level when Z is the
    height under it; steps, stairs and cantons too) {'what': 'deck', 'deck': its mark, 'z': its walking surface
    there}; one whose walking surface the map has not read {'what': 'unmeasured', 'deck': its mark, 'z': None}, never
    its top or the land under it; else the land {'what': 'land', 'z': LAND(x, y)}, or the water's surface where the
    land lies under WATER(x, y) {'what': 'water'}; {'what': 'none', 'z': None} where the map has neither."""
    got = deck_place(x, y, z, prev, objects or [])
    if got is not None:
        if got[1] is None:
            return {'what': 'unmeasured', 'deck': deck_mark(got[0]), 'z': None}
        return {'what': 'deck', 'deck': deck_mark(got[0]), 'z': float(got[1])}
    g = land(x, y) if land else None
    w = water(x, y) if water else None
    if g is not None and (w is None or g >= w):
        return {'what': 'land', 'deck': None, 'z': float(g)}
    if w is not None:
        return {'what': 'water', 'deck': None, 'z': float(w)}
    return {'what': 'none', 'deck': None, 'z': None}


def floors_at(x, y, objects, land, water=None):
    """[{'z', 'what', 'deck'}], highest first: every height the map says a player can stand at at X Y: the land (or
    the water's surface over it), each level of the walking surface of an object holding X Y (a deck, a stair, a
    canton: walk_levels; 'deck' its mark), the top of a solid object without one holding X Y in its collision outline
    (a rock, a wall, a roof: 'object'); never a piece without collision, a ground piece or a door, and never the top
    of a deck, a stair or a canton whose walking surface the map has not read (unmeasured_at: no floor of its)."""
    out = []
    g = land(x, y) if land else None
    w = water(x, y) if water else None
    if g is not None and (w is None or g >= w):
        out.append({'z': float(g), 'what': 'land', 'deck': None})
    elif w is not None:
        out.append({'z': float(w), 'what': 'water', 'deck': None})
    for o in objects or ():
        if not o.get('solid', True) or o['kind'] in GROUND_KINDS or o['kind'] in SEABED_KINDS or o['kind'] == 'door':
            continue
        levels = walk_levels(o, x, y) if o.get('walk') else None
        if levels:
            if o['box'][0] <= x <= o['box'][2] and o['box'][1] <= y <= o['box'][3] and \
                    point_poly_distance((x, y), o['poly']) == 0.0:
                out += [{'z': float(h), 'what': 'deck', 'deck': deck_mark(o)} for h in levels]
        elif levels is None and not walked_row(o) and o['hitbox'][0] <= x <= o['hitbox'][2] and \
                o['hitbox'][1] <= y <= o['hitbox'][3] and \
                (band_holds(o['band'], x, y) if o.get('band') else point_poly_distance((x, y), o['hit']) == 0.0):
            out.append({'z': float(o['top']), 'what': 'object', 'deck': deck_mark(o)})
    return sorted(out, key=lambda f: -f['z'])


def _surface_text(s):
    if s['what'] == 'deck' or s['what'] == 'object':
        return '%s at Z %d' % (s['deck'], round(s['z']))
    return 'the %s at Z %d' % (s['what'], round(s['z'])) if s['z'] is not None else 'no land or water'


def start_check(first, objects, land, water=None, tp=None, stands=None, deck=None):
    """Whether a walk's start stands on the surface its route's first point is walked on (point_surface), checked on
    the map before the walk starts. FIRST the point (x, y, z) as drawn, DECK its '# deck:' mark (or None): with the
    Z of a deck's walking surface in it, the point is walked at that Z (walked_z), its own Z kept as drawn; the
    start either TP, the height of the setup's dbg tp at FIRST's X Y (it lands on the first floor at or below it,
    floors_at), or STANDS, a save's place (x, y, z: the debug HUD's global, the player's origin, ORIGIN_ABOVE_FEET
    over the player's feet, on the floor there nearest them).
    {'ok', 'surface', 'start' ({'z' the player's feet, 'what', 'deck'} or None), 'off' (the feet less the surface's
    Z, or None), 'walked' (the Z the point is walked at), 'why' (the numbers)}. Refused (ok False): a start under or
    over the surface by more than a step (STEP_UNITS; a save on the very surface the point is on, the land of a road
    300 units on, is never refused for the slope between them), no surface at the point, no floor to land on."""
    x, y, z = first[:3]
    walked = walked_z(z, deck)
    surface = point_surface(x, y, walked, objects, land, water)
    out = {'ok': False, 'surface': surface, 'start': None, 'off': None, 'walked': walked}
    noted = '' if walked == z else '; the first point walked at Z %d by its \'# deck:\' line, its own Z %d as ' \
                                   'drawn' % (walked, z)
    if surface['what'] == 'unmeasured':
        out['why'] = 'the first point %d %d %d is on %s, whose walking surface the map has not read: UNMEASURED, no ' \
                     'height (a map made by tools/game_map.py version %d or later reads it)' % (
                         x, y, z, deck_name(surface['deck']), SURFACE_TOOL_VERSION)
        return out
    if surface['z'] is None:
        out['why'] = 'the first point %d %d %d has no land or water under it on the map' % (x, y, z)
        return out
    held = unmeasured_at(x, y, objects, stairs=True) if tp is not None else \
        unmeasured_at(stands[0], stands[1], objects, stairs=True)
    if held is not None:
        out['why'] = 'the start is on %s, whose walking surface the map has not read: UNMEASURED, no height to judge ' \
                     'it by' % deck_name(deck_mark(held))
        return out
    if tp is not None:
        floors = [f for f in floors_at(x, y, objects, land, water) if f['z'] <= tp]
        if not floors:
            out['why'] = 'the dbg tp to %d %d %d has no floor at or below it on the map' % (x, y, tp)
            return out
        out['start'] = start = floors[0]
        how = 'lands on %s (dbg tp to Z %d)' % (_surface_text(start), tp)
        same = False
    else:
        sx, sy, sz = stands[:3]
        feet = sz - ORIGIN_ABOVE_FEET
        floors = floors_at(sx, sy, objects, land, water)
        if not floors:
            out['why'] = 'the save\'s place %d %d %d has no floor on the map' % (sx, sy, sz)
            return out
        start = min(floors, key=lambda f: abs(f['z'] - feet))
        out['start'] = dict(start, z=float(feet))
        how = 'stands on %s (the save at %d %d %d, the player\'s feet at %d)' % (_surface_text(start), sx, sy, sz,
                                                                                 round(feet))
        same = start['what'] == surface['what'] and start['deck'] == surface['deck']
    out['off'] = off = out['start']['z'] - surface['z']
    if same or abs(off) <= STEP_UNITS:
        out['ok'] = True
        out['why'] = 'the start %s: the first point\'s surface, %s (%+d)%s' % (how, _surface_text(surface),
                                                                              round(off), noted)
    else:
        out['why'] = 'the start %s, %d %s the first point\'s surface, %s: more than a step (%d)%s' % (
            how, abs(round(off)), 'under' if off < 0 else 'over', _surface_text(surface), round(STEP_UNITS), noted)
    return out


EXAMPLE_PLACE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9 \',_-]{0,39}$')
# a From or To that is a stretch of road or path rather than a named place ("Road (local)", "a nearby road", "path"):
# the place check says nothing about it (map-core.js ROAD_STRETCH, the same words)
ROAD_STRETCH = re.compile(r'\b(?:road|roads|path|paths|trail|track|roadside|crossroads?)\b', re.I)
DRAWN_BY = 'the maintainer'          # who draws on the Map page: a role, never a person's name
# the head rows an example or a commit writes itself (its own, from the file's fields): never copied from the file's
# comments as well; the picked places' rows (MAP-SAVE-PICKED-PLACES-77) are written again from its places
OWN_ROWS = ('name=', 'from:', 'to:', 'drawn by:', 'saved:', 'committed:', 'state:', 'note:', 'note+', 'warning:',
            'place:', 'from place:', 'to place:', 'title place:', 'note place:')


def example_place(place):
    """A place name as an example's file keeps it: cleaned, never refused for its characters (the maintainer's
    "Road (local)" was refused for its brackets, MAP-EXAMPLE-PLACE-CHARS-REFUSED-77): accents dropped, every character
    but letters, digits, spaces and ' , _ - made a space, the spaces run together, the ends trimmed of punctuation,
    and a name over 40 characters cut at its last whole word. A ValueError only when no letter or digit is left. The
    page cleans the same way (map-core.js examplePlace)."""
    if not isinstance(place, str):
        raise ValueError('a place name is text')
    text = ''.join(c for c in unicodedata.normalize('NFKD', place) if not unicodedata.combining(c))
    text = re.sub(r"[^A-Za-z0-9 ',_-]", ' ', text)
    text = re.sub(r' +', ' ', text).strip(" ',_-")
    if len(text) > 40:
        cut = text[:41].rfind(' ')
        text = (text[:cut] if cut > 0 else text[:40]).strip(" ',_-")
    if not re.search(r'[A-Za-z0-9]', text) or not EXAMPLE_PLACE.match(text):
        raise ValueError('a place name needs a letter or a digit')
    return text


def example_slug(place):
    """A place's name as part of a library file's name (the waypoint library's FROM-to-TO.awpoint,
    tests/macros/waypoints/README.md): its words in lower case, a-z 0-9, joined by -, from the cleaned name
    (example_place); a ValueError only when it has no letter or digit."""
    slug = '-'.join(re.findall(r'[a-z0-9]+', example_place(place).lower()))
    if not slug:
        raise ValueError('a place name needs a letter or a digit')
    return slug


def _fnv1a32(text):
    h = 0x811c9dc5
    for c in text.encode('ascii'):
        h = ((h ^ c) * 0x01000193) & 0xffffffff
    return h


def _fit_words(slug, most):
    """SLUG cut to MOST characters by whole words from its end (a place's own name is its last words: 'solstheim-
    bloodskal-barrow' keeps 'bloodskal-barrow'); a single word longer than MOST is cut."""
    if len(slug) <= most:
        return slug
    out = ''
    for word in reversed(slug.split('-')):
        longer = word if not out else word + '-' + out
        if len(longer) > most:
            break
        out = longer
    return out or slug[:most].strip('-')


SAME_PLACE = 'the start and the end are the same place'     # a loop: a warning, never a refusal


def same_place(start, end):
    """START and END name one place (their example_slug words are the same): a loop, drawn out from a place and back
    to it, which is road like any other route (MAP-SAME-START-END-REFUSED-77); the page asks the same
    (map-core.js samePlace)."""
    return example_slug(start) == example_slug(end)


STRAY_MIN = 4 * CELL        # an end leg this long or longer (four cells) ...
STRAY_TIMES = 10            # ... and more than ten times every other leg: a stray end


def stray_ends(points):
    """The ends of POINTS ([[x, y, ...], ...]) that look put there by mistake (MAP-DRAW-STRAY-FIRST-POINT-77): the
    first or the last point of a path of three points or more whose leg is STRAY_MIN units or longer and more than
    STRAY_TIMES times every leg between the two ends (the other leg, on three points), as a first point left far off
    (a route through Balmora that starts on Red Mountain); both ends can be stray. [{point (from 1), at [x, y], to
    (the point next to it), length, longest (of the legs it is compared with)}], the first end first; a warning,
    never a refusal. The page finds the same (map-core.js strayEnds)."""
    if len(points) < 3:
        return []
    legs = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:])]
    last = len(points) - 1
    mid = legs[1:-1] if len(legs) > 2 else None
    out = []
    for leg, point, to, rest in ((legs[0], 1, 2, mid or legs[1:]), (legs[-1], last + 1, last, mid or legs[:-1])):
        longest = max(rest)
        if leg >= STRAY_MIN and leg > STRAY_TIMES * longest:
            p = points[point - 1]
            out.append({'point': point, 'at': [_int(p[0]), _int(p[1])], 'to': to, 'length': _int(leg),
                        'longest': _int(longest)})
    return out


def stray_text(stray):
    """One line for a stray end (stray_ends), as the page says it (map-core.js strayText); with its '# warning: ' a
    file's head line of at most MAX_LINE bytes, whatever the numbers."""
    return 'stray end? point %d (%d %d) is %d units from point %d; the legs between: %d at most' % (
        stray['point'], stray['at'][0], stray['at'][1], stray['length'], stray['to'], stray['longest'])


def example_name(start, end):
    """The library file's name of an example from START to END (no extension): FROM-to-TO, the engine's waypoint
    name of 1 to 39 characters (AW_WAYPOINT_NAME 40); a loop, whose START and END are one place (same_place), is
    around-PLACE. A longer one is shortened by whole words, never refused: each end keeps its last words in its share
    of 30 characters (a loop's place in 27), and '-' plus four hex digits of the full name's FNV-1a keep two examples
    apart (MAP-EXAMPLE-NAME-TOO-LONG-77); the place names stay word for word in its # from: and # to: lines and its
    title. The page makes the same name (map-core.js exampleName)."""
    a, b = example_slug(start), example_slug(end)
    if a == b:
        name = 'around-' + a
        if NAME.match(name):
            return name
        return 'around-%s-%04x' % (_fit_words(a, 39 - len('around-') - len('-0000')), _fnv1a32(name) & 0xffff)
    name = a + '-to-' + b
    if NAME.match(name):
        return name
    room = 39 - len('-to-') - len('-0000')
    keep_a = min(len(a), max(room // 2, room - len(b)))
    return '%s-to-%s-%04x' % (_fit_words(a, keep_a), _fit_words(b, room - keep_a), _fnv1a32(name) & 0xffff)


def _stamp_ok(stamp):
    if not isinstance(stamp, str) or not re.match(r'^[0-9: +\-/UTC]{10,40}$', stamp):
        raise ValueError('the stamp is a date and time')
    return stamp


def example_awpoint(text, start, end, stamp):
    """An example route (A to B) as a file for the waypoint library: (FROM-to-TO.awpoint, its text). TEXT is the
    route's .awpoint as the page exports it, read by the engine's rules (parse_awpoint); the head comments name the
    start (# from:), the end (# to:), who drew it (# drawn by:, a role) and when it was saved, as the library's README
    asks; the title is the route's own, else "START to END". A loop, its start and end one place (same_place), is
    named around-PLACE, titled "Around PLACE" when it has no title of its own, and its head says so in one warning
    line: a warning, never a refusal (a drawn route is road whatever its ends)."""
    got = parse_awpoint(text)
    if got['place'] != 'EXTERIOR':
        raise ValueError('an example route is an exterior route')
    name = example_name(start, end)
    loop = same_place(start, end)
    start, end = example_place(start), example_place(end)
    head = [comment_line('from: ' + start), comment_line('to: ' + end),
            comment_line('drawn by: ' + DRAWN_BY), comment_line('saved: ' + _stamp_ok(stamp))]
    if loop:
        head.append(comment_line('warning: ' + SAME_PLACE))
    if got['note']:
        head += note_lines('note', got['note'])
    comments = [c for c in got['comments'] if not c.startswith(OWN_ROWS)][:8]
    title = got['title'] or clean_title((('Around %s' % start.strip()) if loop else
                                         ('%s to %s' % (start.strip(), end.strip())))[:MAX_TITLE])
    # the places picked for its fields, those its start and end (and its title) still hold
    places = clean_places(got['places'], {'from': start, 'to': end, 'title': title})
    return name + '.awpoint', awpoint_text(got['points'], name, got['colour'], comments, notes=got['notes'],
                                           title=title, head=head, nodes=got['nodes'], find=got['find'],
                                           followground=got['followground'],
                                           point_comments=got['point_comments'], uses=got['uses'], places=places)


def inbox_awpoint(text, note, stamp, stem):
    """A path committed to the Map's inbox (map_serve.py; docs/TOOLKIT_MAP.md "The Map's inbox"): (STEM.awpoint,
    its text). TEXT is the path's .awpoint as the page exports it (read by the engine's rules); NOTE the maintainer's
    free text about the whole path, kept word for word in '# note:' lines (note_lines; None or '' for none, else the
    file's own note); the head says it is unfinished (with "no title given" when it has no TITLE), who drew it and
    when it was committed."""
    got = parse_awpoint(text)
    if got['place'] != 'EXTERIOR':
        raise ValueError('a committed path is an exterior path')
    clean_name(stem)
    head = [comment_line('state: unfinished' + ('' if got['title'] else ', no title given')),
            comment_line('drawn by: ' + DRAWN_BY), comment_line('committed: ' + _stamp_ok(stamp))]
    if note is not None and not isinstance(note, str):
        raise ValueError('a note is a text')
    if note and len(note) > MAX_FREE_NOTE:
        raise ValueError('a note is at most %d characters' % MAX_FREE_NOTE)
    note = note if note and note.strip() else got['note']
    if note:
        head += note_lines('note', note)
    comments = [c for c in got['comments'] if not c.startswith(OWN_ROWS)][:8]
    places = clean_places(got['places'], {'note': note or ''})   # a note given here: its own picks only where held
    return stem + '.awpoint', awpoint_text(got['points'], stem, got['colour'], comments, notes=got['notes'],
                                           title=got['title'], head=head, nodes=got['nodes'], find=got['find'],
                                           followground=got['followground'],
                                           point_comments=got['point_comments'], uses=got['uses'], places=places)


def profile(points, land, own=None, step=PROFILE_STEP):
    """The elevation profile of a path: POINTS [[x, y, z], ...]; LAND(x, y) the land's height (None where there is no
    land); OWN [bool per point] whether a point's Z is its own (a floor: a bridge deck, a recorded height) rather than
    the land's (default: all own). Returns {'samples': [[d, x, y, land, walked, leg]], 'legs': [...]} where WALKED
    is the height walked: the land, except where the path's own height (straight between two points with their own Z)
    lies more than a step above the land (a deck, a bridge, a balcony): there the path's own height. The land is
    never taken as the walked height under a deck. Each leg: {'i', 'run', 'rise', 'grade', 'steepest', 'steep',
    'climb'}: steepest = the steepest rise per run of the walked height over at least STEEP_RUN; steep when it is
    past the engine's walkable slope (SLOPE_RISE) and the rise there is more than a step; climb when the leg rises or
    drops CLIMB or more."""
    own = [True] * len(points) if own is None else list(own)
    samples, legs, d0 = [], [], 0.0
    for i, (a, b) in enumerate(zip(points, points[1:])):
        run = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(math.ceil(run / step)))
        rows = []
        for k in range(n + 1):
            t = k / n
            x, y = a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])
            g = land(x, y)
            chord = None
            if own[i] and own[i + 1]:
                chord = a[2] + t * (b[2] - a[2])
            elif own[i] and t == 0:
                chord = a[2]
            elif own[i + 1] and t == 1:
                chord = b[2]
            if g is None:
                walked = chord if chord is not None else (a[2] + t * (b[2] - a[2]))
            elif chord is not None and chord > g + STEP_UNITS:
                walked = chord
            else:
                walked = g
            rows.append([d0 + t * run, x, y, g, walked, i])
        seg = rows
        samples.extend(rows[1:] if samples else rows)
        steepest, steep = 0.0, False
        for u, r in enumerate(seg):
            for v in range(u + 1, len(seg)):
                dd = seg[v][0] - r[0]
                if dd >= STEEP_RUN - 1e-9:
                    rise_here = abs(seg[v][4] - r[4])
                    g_here = rise_here / dd
                    if g_here > steepest:
                        steepest = g_here
                    if g_here > SLOPE_RISE and rise_here > STEP_UNITS:
                        steep = True
                    break
        rise = b[2] - a[2]
        legs.append({'i': i, 'run': run, 'rise': rise, 'grade': (abs(rise) / run) if run else (math.inf if rise else 0.0),
                     'steepest': steepest, 'steep': steep or (run > 0 and abs(rise) / run > SLOPE_RISE and
                                                               abs(rise) > STEP_UNITS),
                     'climb': abs(rise) >= CLIMB})
        d0 += run
    if not samples and points:
        p = points[0]
        samples.append([0.0, p[0], p[1], land(p[0], p[1]), p[2], 0])
    return {'samples': samples, 'legs': legs}


def degrees(grade):
    return math.degrees(math.atan(grade)) if math.isfinite(grade) else 90.0


# ---- THE PLACE INDEX: the game's own spelling of every named place, for the save form's title, from, to and notes.
# A made map holds it (tools/game_map.py place-index.json: the regions, the named exterior places, every interior at
# its door from outside, tools/poi_checklist.py); a map made before it gives the place markers (places_from_markers).
# The page's twin is amiwind-toolkit/map-core.js placeIndex; tests/test_toolkit_map.py holds both to the same answers.
PLACE_INDEX_FORMAT = 'aw-game-map-place-index-1'
PLACE_KINDS_FIRST = ('place', 'region')          # listed before the interiors when the match is as good
CONNECTIVES = frozenset(('to', 'from', 'via', 'around', 'through', 'past', 'then', 'and', 'or', 'by', 'using', 'along',
                         'the', 'a', 'an', 'of', 'in', 'at', 'on', 'near', 'into', 'onto', 'over', 'up', 'down',
                         'back', 'with', 'without', 'road', 'roads', 'way', 'route'))
TITLE_SPAN = 8                                   # the most words a place name of a title is read over
NEAR_SPAN = 4                                    # the most words a misspelt one is
NEAR_START_LETTERS = 6                           # the fewest letters a title's run has to be read as a name's beginning
PLACE_QUALIFIER = re.compile(r'(\s*[,()]\s*)')   # a field's place and what qualifies it: "Wind Stone, Solstheim"


def place_index_rows(value):
    """The place index of a made map (format aw-game-map-place-index-1, its rows [name, kind, region, cell x, cell y,
    x, y, z, interior, through]) as dicts {name, kind, region, cell, at, interior, through}: cell [cx, cy] and at
    [x, y, z] (z None where unknown) or None for a place with no known door."""
    if not isinstance(value, dict) or value.get('format') != PLACE_INDEX_FORMAT:
        raise ValueError('not a place index (%s)' % PLACE_INDEX_FORMAT)
    out = []
    for r in value.get('places') or []:
        r = list(r) + [None] * (10 - len(r))
        name = r[0]
        if not isinstance(name, str) or not name.strip():
            continue
        cell = [int(r[3]), int(r[4])] if r[3] is not None and r[4] is not None else None
        at = [float(r[5]), float(r[6]), None if r[7] is None else float(r[7])] if r[5] is not None and \
            r[6] is not None else None
        out.append({'name': name, 'kind': r[1] or 'place', 'region': r[2] or '', 'cell': cell, 'at': at,
                    'interior': bool(r[8]), 'through': r[9] or None})
    return out


def places_from_markers(places):
    """The place index of a map made before it held one, from its place markers (places.json): the regions, the named
    places (and each cell name a marker stands for), the doors' destinations, each name once."""
    out, seen = [], set()

    def add(name, kind, region, cell, at, interior):
        if isinstance(name, str) and name.strip() and name.lower() not in seen:
            seen.add(name.lower())
            out.append({'name': name, 'kind': kind, 'region': region or '', 'cell': cell, 'at': at,
                        'interior': interior, 'through': None})
    if not isinstance(places, dict):
        return out
    for r in places.get('regions') or []:
        add(r.get('name'), 'region', r.get('name'), None, [float(r['x']), float(r['y']), None], False)
    for p in places.get('places') or []:
        cells = p.get('cells') or []
        cell = [int(cells[0][0]), int(cells[0][1])] if cells else None
        for name in [p.get('name')] + list(p.get('names') or []):
            add(name, 'place', '', cell, [float(p['x']), float(p['y']), None], False)
    for d in places.get('doors') or []:
        add(d.get('name'), 'interior' if d.get('interior') else 'place', '', list(d['cell']) if d.get('cell') else None,
            [float(d['x']), float(d['y']), float(d['z']) if d.get('z') is not None else None], bool(d.get('interior')))
    return out


ISLANDS = ('Vvardenfell', 'Solstheim')            # the islands the game's regions lie on: no record names Vvardenfell
#   as a place (its regions carry their own names; Solstheim's are named "Solstheim, Brodir Grove Region" and so on)
REGION_WORD = re.compile(r'\s+Region$', re.I)


def place_extras(rows, places):
    """The names a save's place check knows beside ROWS (place_index_rows or places_from_markers), as rows of the same
    form, each name ROWS do not hold already, in this order: each region's own name without its island and the word
    Region ("Solstheim, Brodir Grove Region" is also "Brodir Grove", "West Gash Region" also "West Gash"), kind region;
    the islands, a region's island before its comma and ISLANDS, kind island; and the named landmarks of PLACES (the
    made map's places.json): an activator the player works whose name no other one carries, such as the Wind Stone and
    the Beast Stone, kind landmark ("Switch" or "Dwarven Crank" name several: a kind of thing, not a place). A map
    keeps no other named landmark (a shrine, a ruin with no door), so none is known here."""
    known = {place_compact(place_key(r['name'])) for r in rows or []}
    out = []

    def add(name, kind, region, cell, at):
        c = place_compact(place_key(name))
        if len(c) >= 2 and c not in known:
            known.add(c)
            out.append({'name': name, 'kind': kind, 'region': region or '', 'cell': cell, 'at': at, 'interior': False,
                        'through': None})
    for r in rows or []:
        if r['kind'] != 'region':
            continue
        island, _, own = r['name'].rpartition(',')
        add(REGION_WORD.sub('', own.strip()), 'region', r['name'], r['cell'], r['at'])
        if island.strip():
            add(island.strip(), 'island', '', None, None)
    for name in ISLANDS:
        add(name, 'island', '', None, None)
    switches = places.get('switches') if isinstance(places, dict) else None
    switches = [s for s in switches or [] if isinstance(s, dict) and isinstance(s.get('name'), str) and s['name'].strip()]
    count = {}
    for s in switches:
        count[place_key(s['name'])] = count.get(place_key(s['name']), 0) + 1
    for s in switches:
        if count[place_key(s['name'])] == 1:
            add(s['name'].strip(), 'landmark', '', [int(s['cell'][0]), int(s['cell'][1])] if s.get('cell') else None,
                [float(s['x']), float(s['y']), float(s['z']) if s.get('z') is not None else None])
    return out


def with_place_extras(rows, places):
    """ROWS and their place_extras from PLACES (places.json): the rows a save's place check reads."""
    rows = list(rows or [])
    return rows + place_extras(rows, places)


def place_key(text):
    """A place name as it is compared: lower case, underscores and hyphens a blank, every run of blanks one, the
    typographic apostrophes the plain one ("Tel_Vos" and "tel vos", "Ald-ruhn" and "ald ruhn" are one key)."""
    t = str(text or '').replace('\u2019', "'").replace('\u2018', "'").replace('`', "'")
    t = re.sub(r'[_\-]+', ' ', t)
    return re.sub(r'\s+', ' ', t).strip().lower()


def place_compact(key):
    """A key with only its letters and digits ("uvirith's grave" -> "uvirithsgrave"): what a match is measured on."""
    return re.sub(r'[^a-z0-9]', '', key)


def near_limit(n):
    """The most letters a near spelling may differ by in a name of N letters and digits: none under 4, 1 up to 6,
    else 2."""
    return 0 if n < 4 else 1 if n <= 6 else 2


def edit_distance(a, b, most):
    """The letters to change, add, drop or swap (two next to each other) to turn A into B (the optimal string alignment
    distance), or MOST + 1 when it is more than MOST."""
    if abs(len(a) - len(b)) > most:
        return most + 1
    prev2, prev = None, list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        low = cur[0]
        for j in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            v = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            if prev2 is not None and i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                v = min(v, prev2[j - 2] + 1)
            cur[j] = v
            low = min(low, v)
        if low > most:
            return most + 1
        prev2, prev = prev, cur
    return prev[len(b)] if prev[len(b)] <= most else most + 1


class PlaceIndex:
    """The place index ROWS (place_index_rows or places_from_markers) and the lookups the save form makes on it:
    matches (as you type), check (a place field: from, to), title (the place names in a title) and lines (what a save
    says about them). Never anything put in by itself: each answer offers the game's spelling, the page puts it in on a
    click."""

    def __init__(self, rows):
        self.rows = list(rows or [])
        self.keyed = [(r, place_key(r['name']), place_compact(place_key(r['name']))) for r in self.rows]
        self.by_compact = {}
        for r, _, c in self.keyed:
            self.by_compact.setdefault(c, []).append(r)

    @staticmethod
    def _rank(row):
        k = row['kind']
        return PLACE_KINDS_FIRST.index(k) if k in PLACE_KINDS_FIRST else len(PLACE_KINDS_FIRST)

    @staticmethod
    def _out(row, how, distance):
        return {'name': row['name'], 'kind': row['kind'], 'region': row['region'], 'cell': row['cell'],
                'at': row['at'], 'interior': row['interior'], 'through': row['through'], 'how': how,
                'distance': distance}

    def matches(self, typed, n=8, prefix=True):
        """The places TYPED may mean, the best first (at most N): {name, kind, region, cell, at, interior, through,
        how, distance}, how one of 'same' (as the game spells it), 'spelling' (the same name in other capitals,
        blanks, underscores or hyphens), 'starts' (a name it begins), 'word' (a word of a name it begins), 'contains',
        'near' (a near spelling of the whole name) and, with PREFIX, 'near start' (a near spelling of a name's
        beginning); fewer than 2 letters or digits: none."""
        text = str(typed or '').strip()
        k = place_key(text)
        c = place_compact(k)
        if len(c) < 2:
            return []
        lim = near_limit(len(c))
        got = []
        for r, rk, rc in self.keyed:
            if rc == c:
                how, tier, d = ('same' if r['name'] == text else 'spelling'), 0, 0
            elif rk.startswith(k) or rc.startswith(c):
                how, tier, d = 'starts', 1, 0
            elif (' ' + k) in (' ' + rk):
                how, tier, d = 'word', 2, 0
            elif c in rc:
                how, tier, d = 'contains', 3, 0
            elif not lim:
                continue
            else:
                d = edit_distance(c, rc, lim)
                if d <= lim:
                    how, tier = 'near', 4
                elif prefix and len(rc) > len(c):
                    d = min(edit_distance(c, rc[:m], lim) for m in (len(c) - 1, len(c), len(c) + 1) if 0 < m <= len(rc))
                    if d > lim:
                        continue
                    how, tier = 'near start', 5
                else:
                    continue
            got.append(((tier, d, self._rank(r), len(r['name']), r['name'].lower(), r['name']), r, how, d))
        got.sort(key=lambda g: g[0])
        return [self._out(r, how, d) for _, r, how, d in got[:n]]

    def check(self, typed):
        """A place field (from, to) as typed: {typed, how, place, nearest}: how 'empty', 'same' (the game's name as
        the game spells it), 'spelling' (the game's name in another spelling: place is the game's), 'near' (no place
        of that name: place is the nearest, nearest the next ones) or 'none' (nothing near). A name qualified by
        another after a comma or in brackets ("Wind Stone, Solstheim", "Wind Stone (Solstheim)") that is no name of
        its own is read part by part: when every part is a place, the field is (place: the parts in the game's
        spelling, the commas and brackets kept). Else a name followed by a note of one's own in brackets ("Vemynal
        (towards)", MAP-PLACE-CHECK-FLAGS-LANDMARKS-77) is that name, the note kept as it is (note: its text; place:
        the name in the game's spelling and the note in its brackets; nearest: the next names)."""
        text = str(typed or '').strip()
        if not text:
            return {'typed': text, 'how': 'empty', 'place': None, 'nearest': []}
        got = self.matches(text, 4)
        if got and got[0]['how'] in ('same', 'spelling'):
            return {'typed': text, 'how': got[0]['how'], 'place': got[0]['name'], 'nearest': []}
        bits = PLACE_QUALIFIER.split(text)
        if len(bits) > 1:
            parts = [self.check(b) if k % 2 == 0 and b else None for k, b in enumerate(bits)]
            said = [p for p in parts if p is not None]
            if len(said) > 1 and all(p['how'] in ('same', 'spelling', 'near') for p in said):
                how = 'same' if all(p['how'] == 'same' for p in said) else 'spelling' if all(
                    p['how'] != 'near' for p in said) else 'near'
                return {'typed': text, 'how': how, 'place': ''.join(b if p is None else p['place'] for b, p in zip(
                    bits, parts)), 'nearest': []}
        m = BRACKET_NOTE.match(text)
        if m and m.group(2).strip():
            base = self.check(m.group(1))
            if base['how'] in ('same', 'spelling', 'near') and '(' not in base['place']:
                note = m.group(2).strip()
                return {'typed': text, 'how': base['how'], 'place': '%s (%s)' % (base['place'], note),
                        'nearest': base['nearest'], 'note': note}
        if got:
            return {'typed': text, 'how': 'near', 'place': got[0]['name'], 'nearest': [g['name'] for g in got[1:]]}
        return {'typed': text, 'how': 'none', 'place': None, 'nearest': []}

    def title(self, title):
        """The place names in a title: {text, parts, suggested}. TEXT is the title with underscores as blanks;
        PARTS the runs of its words that name a place, left to right, each {start, end (in TEXT), typed, how
        ('same', 'spelling' or 'near'), place, nearest}: the longest run (up to TITLE_SPAN words) that is a place's
        name in any capitals, else the longest (up to NEAR_SPAN words, starting with a capital and not with a word
        such as to, from or via) that is a near spelling of one (or, of NEAR_START_LETTERS letters or more, of the
        beginning of one: "Erabenimsum" for Erabenimsun Camp; a run from the title's first word only when its
        nearest is a whole name); SUGGESTED the text with every part the game's
        spelling (offered, never put in by itself)."""
        text = re.sub(r'\s+', ' ', re.sub(r'_+', ' ', str(title or ''))).strip()
        words = [(m.start(), m.end()) for m in re.finditer(r"[^\s,;:()/]+", text)]
        parts, i = [], 0
        while i < len(words):
            found = None
            for j in range(min(len(words), i + TITLE_SPAN) - 1, i - 1, -1):
                span = text[words[i][0]:words[j][1]]
                rows = self.by_compact.get(place_compact(place_key(span)))
                if rows:
                    best = sorted(rows, key=lambda r: (r['name'] != span, self._rank(r), r['name']))[0]
                    found = (j, {'start': words[i][0], 'end': words[j][1], 'typed': span,
                                 'how': 'same' if best['name'] == span else 'spelling', 'place': best['name'],
                                 'nearest': []})
                    break
            first = text[words[i][0]:words[i][1]]
            if found is None and re.match('[A-Z]', first) and first.lower() not in CONNECTIVES:
                for j in range(min(len(words), i + NEAR_SPAN) - 1, i - 1, -1):
                    span = text[words[i][0]:words[j][1]]
                    last = text[words[j][0]:words[j][1]].lower()
                    if j > i and last in CONNECTIVES:
                        continue
                    long_enough = len(place_compact(place_key(span))) >= NEAR_START_LETTERS
                    got = [g for g in self.matches(span, 3) if g['how'] == 'near' or (
                        g['how'] == 'near start' and long_enough)]
                    # the title's first word has its capital from the start of the sentence, not from a name: a run
                    # from it is read as a misspelt name only when it is near a whole name ("Another" is near only
                    # the beginning of "Rotheran", and names no place)
                    if got and i == 0 and got[0]['how'] != 'near':
                        got = []
                    if got:
                        found = (j, {'start': words[i][0], 'end': words[j][1], 'typed': span, 'how': 'near',
                                     'place': got[0]['name'], 'nearest': [g['name'] for g in got[1:]]})
                        break
            if found is None:
                i += 1
                continue
            parts.append(found[1])
            i = found[0] + 1
        suggested, at = [], 0
        for p in parts:
            suggested += [text[at:p['start']], p['place']]
            at = p['end']
        suggested.append(text[at:])
        return {'text': text, 'parts': parts, 'suggested': ''.join(suggested)}

    def lines(self, title='', frm='', to='', places=None):
        """What a save says about the place names its title, from and to hold, one line each that is not the game's
        own (empty when all are): 'title: "Uvirith's grave" is "Uvirith's Grave" in the game', 'to: "Molag Maar"
        names no place; the nearest: Molag Mar', 'from: "Xyz" names no place'. A place picked from the page's
        suggestions (PLACES, clean_places: MAP-SAVE-PICKED-PLACES-77) is never said: a From or To that still holds its
        pick (place_held), a part of the title that is a picked name."""
        out = []
        picked = clean_places(places, {'title': title or '', 'from': frm or '', 'to': to or ''})
        held = {p['field'] for p in picked}
        title_picks = {place_key(p['name']) for p in picked if p['field'] == 'title'}
        t = self.title(title) if title else None
        if t and t['text'] != str(title).strip():
            out.append('title: "%s" is "%s" with blanks' % (str(title).strip(), t['text']))
        for p in (t['parts'] if t else []):
            if place_key(p['typed']) in title_picks:
                continue
            if p['how'] == 'spelling':
                out.append('title: "%s" is "%s" in the game' % (p['typed'], p['place']))
            elif p['how'] == 'near':
                out.append('title: "%s" names no place; the nearest: %s' % (p['typed'], ', '.join(
                    [p['place']] + p['nearest'])))
        for field, value in (('from', frm), ('to', to)):
            if field in held:
                continue        # the place he picked for it
            c = self.check(value)
            if c['how'] in ('near', 'none') and ROAD_STRETCH.search(str(value or '')):
                continue        # "Road (local)", "a nearby road", "path": a stretch of road, not a place to look up
            if c['how'] == 'spelling':
                out.append('%s: "%s" is "%s" in the game' % (field, c['typed'], c['place']))
            elif c['how'] == 'near':
                out.append('%s: "%s" names no place; the nearest: %s' % (field, c['typed'], ', '.join(
                    [c['place']] + c['nearest'])))
            elif c['how'] == 'none':
                out.append('%s: "%s" names no place' % (field, c['typed']))
        return out


def place_index_of(index, root):
    """The PlaceIndex of a made map (its index.json INDEX, its folder ROOT): its place index layer, else its place
    markers (places_from_markers), else None; with the names place_extras finds in its place markers (the regions' own
    names, the islands, the named landmarks)."""
    layers = (index or {}).get('layers') or {}
    try:
        places = json.loads((Path(root) / layers['places']).read_text(encoding='utf-8')) if layers.get('places') else None
    except (OSError, ValueError, TypeError):
        places = None                                   # no landmarks then; the place index still answers
    try:
        if layers.get('place_index'):
            return PlaceIndex(with_place_extras(place_index_rows(json.loads((Path(root) / layers['place_index']).read_text(
                encoding='utf-8'))), places))
        if places is not None:
            return PlaceIndex(with_place_extras(places_from_markers(places), places))
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return None
