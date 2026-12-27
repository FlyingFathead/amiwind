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
                 "water" | "world", "notes": ["...", ...], "comment": "..."} (the notes as in the .awpoint; the
                 comment the point's '# comment:' lines; water: a swim point, its Z the water's level; world: a point
                 on a bridge, dock or walkway, its Z the piece's top until Validate writes the build's), "note": the path's own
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
                 nodes=None, find=None, followground=True, point_comments=None, uses=None):
    """The .awpoint text of POINTS ([x, y, z] global units). PLACE None is EXTERIOR; ('INTERIOR', 'MAP') a room.
    NOTES: one list of note texts per point (or None), written as NOTE lines after their point. NODES: one node per
    point (clean_node, or None), written as a '# node: KIND:ID' comment right after its point (the engine passes
    comments by). POINT_COMMENTS: one comment per point (clean_comment, or None), written in '# comment:' lines
    (note_lines) after its point and its node, before its notes. TITLE: the route's title, the line after AWPOINT 1.
    HEAD: comment lines written as they are
    (note_lines), first; then the name and colour, then COMMENTS, one line each (comment_line); then the place.
    FIND (clean_find): the line after the last point (and its notes) naming who or what to find there.
    FOLLOWGROUND on (FOLLOWGROUND True: the points' Z the ground's height, a note) or off (their Z their own), always
    written, the line after the place. USES (ROUTE-SWITCH-PRESS-77): one list of switches per point (clean_uses, or
    None), written as USE lines right before their point (after the point before it and its notes)."""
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
HEAD_ROWS = ('from', 'to', 'drawn by', 'saved', 'committed', 'state')


def parse_awpoint(text):
    """{'place': 'EXTERIOR' or ['INTERIOR', map], 'title', 'name', 'colour', 'comments', 'head', 'note', 'points',
    'notes'} of an .awpoint text, read by the engine's rules (AW_WaypointReadLine; the host twin tools/awpoint.py):
    notes one list per point; head the comment rows "from:", "to:", "drawn by:", "saved:", "committed:", "state:";
    note the "note:" text (note_lines); point_comments one comment per point (its '# comment:' lines after it, or
    None; never in comments); find the FIND line's end (parse_find), at most one, after a point, with only comments
    after it; uses one list per point of the switches used on the way to it (its USE lines before it, parse_use;
    ROUTE-SWITCH-PRESS-77). A ValueError naming the line otherwise."""
    if len(text) > MAX_TEXT:
        raise ValueError('an .awpoint is at most %d bytes' % MAX_TEXT)
    lines = text.split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    out = {'place': None, 'title': None, 'name': None, 'colour': None, 'comments': [], 'head': {}, 'note': None,
           'points': [], 'notes': [], 'nodes': [], 'point_comments': [], 'find': None, 'followground': True,
           'uses': []}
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
OPEN_KINDS = ('door',)                              # walked through: never in the way
DECK_KINDS = ('bridge', 'dock')                     # walked on: in the way only for a point on the ground under the deck
WALKWAY_NAME = re.compile(r'canal|walkway|ramp|striderport', re.I)   # walked on too, whatever their kind (a
#                                                     canal's sides, a silt strider's port)
GATE_NAME = re.compile(r'gate', re.I)               # a wall's gate: its outline holds the opening, which is not read
DECK_DEPTH = 128.0                                  # a point this far below a deck's top is still on it (its posts,
#                                                     rails or parapet stand above the deck; the walking surface is not read)
STAIR_ALONG = math.cos(math.radians(35))            # a leg within 35 degrees of a stair's axis walks along it,
STAIR_END = 0.25                                    # entering and leaving by its ends (the outer quarter of its length)
INSIDE_MIN = 16.0                                   # units of a leg inside an outline before it counts
DOOR_NEAR = 96.0                                    # an end of a leg this near a door's outline goes in by that door:
DOOR_REACH = 256.0                                  # the units of the leg at that end may cross the wall it is in
STAIR_NAME = re.compile(r'step|stair', re.I)


def object_rows(value):
    """The placed objects of a game map's objects.json (tools/game_map.py OBJECT_ROW), as dicts: kind, id, ref, top,
    bottom, poly [[x, y], ...], box [x0, y0, x1, y1], axis [x, y] or None, stair (its name says steps or stairs). An
    older row without the reference, bottom and axis reads as reference 0, bottom None (below everything), no axis."""
    if not isinstance(value, dict) or value.get('format') != OBJECTS_FORMAT:
        raise ValueError('not a game map objects file (%s)' % OBJECTS_FORMAT)
    out = []
    for row in value.get('objects') or []:
        if not isinstance(row, list) or len(row) < 6 or not isinstance(row[5], list) or len(row[5]) < 6:
            continue
        flat = row[5]
        poly = [[float(flat[i]), float(flat[i + 1])] for i in range(0, len(flat) - 1, 2)]
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        extra = list(row[6:9]) + [None] * (9 - max(len(row), 6))
        axis = extra[2] if isinstance(extra[2], list) and len(extra[2]) == 2 else None
        kind, ident = str(row[0]), str(row[1])
        gate = bool(GATE_NAME.search(ident))
        out.append({'kind': kind, 'id': ident, 'ref': int(extra[0] or 0), 'top': float(row[4]),
                    'bottom': None if extra[1] is None else float(extra[1]), 'poly': poly,
                    'box': [min(xs), min(ys), max(xs), max(ys)], 'axis': axis,
                    'stair': bool(STAIR_NAME.search(ident)) and not gate,
                    'deck': not gate and (kind in DECK_KINDS or bool(WALKWAY_NAME.search(ident))), 'gate': gate})
    return out


def deck_at(x, y, objects):
    """The highest deck (a bridge, a dock, a platform, a walkway: object_rows 'deck') whose outline holds the point
    X Y, or None: where follow ground takes the deck, not the land or the water under it."""
    best = None
    for o in objects:
        if o['deck'] and o['box'][0] <= x <= o['box'][2] and o['box'][1] <= y <= o['box'][3] and \
                point_poly_distance((x, y), o['poly']) == 0.0 and (best is None or o['top'] > best['top']):
            best = o
    return best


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
      an object whose bottom is above the walker's head there (WALKER_HEIGHT over the leg's height: an arch, a sign),
      or whose top is within a step of it (STEP_UNITS: a kerb, a rug);
      a deck walked on (a bridge, a dock, a platform, a canal's side: object_rows 'deck'): a leg that goes on and off
      by its ends, or whose points on it are within DECK_DEPTH of its top; a point on it lower than that lies on the
      ground or the water under the deck: "goes under the deck of" it, head room or not;
      steps and stairs walked along their axis (within 35 degrees of it, going in and out by their ends);
      the DOOR_REACH units at an end of a leg that is within DOOR_NEAR of a door's outline (going in by that door).
    A stair entered by its side is "enters the stairs from the side"; a wall's gate "passes the gate" (its outline
    holds the opening, which is not read: "gate: opening not checked"); any other "runs into". The outlines are the
    objects' convex outlines on the ground (tools/game_map.py): an arch's opening or a building's inner court is inside
    its outline, so a leg through one is listed too."""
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
            if o['kind'] in OPEN_KINDS or o['box'][0] > box[2] or o['box'][2] < box[0] or o['box'][1] > box[3] or \
                    o['box'][3] < box[1]:
                continue
            got = clip_convex(a, b, o['poly'])
            if got is None:
                continue
            t0, t1 = got
            if door_a:
                t0 = max(t0, min(1.0, DOOR_REACH / run))
            if door_b:
                t1 = min(t1, max(0.0, 1.0 - DOOR_REACH / run))
            if (t1 - t0) * run <= INSIDE_MIN:
                continue
            z = a[2] + (t0 + t1) / 2 * (b[2] - a[2])
            if o['deck']:
                # a leg that goes on and off by the deck's ends is on it; a point of the leg on the deck counts only
                # when it lies on the ground or the water under it (a path drawn along a bridge before follow ground
                # took the deck)
                low = [p[2] for p, inside in ((a, got[0] <= 1e-9), (b, got[1] >= 1 - 1e-9))
                       if inside and p[2] < o['top'] - DECK_DEPTH]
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
            if o['stair'] and not o['deck']:
                if o['axis'] and _along(a, b, run, got, o):
                    continue
                why = 'enters the stairs from the side' if o['axis'] else 'runs into the stairs (their axis unknown)'
            at = [_int(a[0] + t0 * (b[0] - a[0])), _int(a[1] + t0 * (b[1] - a[1]))]
            hits.append({'leg': i, 'id': o['id'], 'ref': o['ref'], 'kind': o['kind'], 'why': why, 'at': at,
                         'inside': _int((t1 - t0) * run)})
        out.extend(sorted(hits, key=lambda h: (-h['inside'], h['id'], h['ref'])))
    return out


GRID = 1024.0                    # the side of a square of the objects' lookup grid (global units)
_GRID_KEPT = [None, None]        # the list last indexed (held, so its id is never another's) and its grid


def _grid(objects):
    """{(gx, gy): [index into OBJECTS, ...]}: the objects whose box reaches each GRID square, made once per list."""
    if _GRID_KEPT[0] is objects and _GRID_KEPT[1][0] == len(objects):
        return _GRID_KEPT[1][1]
    cells = {}
    for n, o in enumerate(objects):
        x0, y0, x1, y1 = o['box']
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
            if (o['deck'] or o['stair']) and id(o) not in seen:
                got = clip_convex(a, b, o['poly'])
                if got and (got[1] - got[0]) * run > INSIDE_MIN:
                    seen.add(id(o))
    return [o for o in objects if id(o) in seen]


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
    """One line about a crossing: "leg 3-4 runs into ex_hlaalu_steps_04 (ref 32634)"; NUMBERS the points' numbers as
    shown (1-based by default)."""
    first = hit['leg'] + 1 if numbers is None else numbers[hit['leg']]
    return 'leg %d-%d %s %s%s%s' % (first, first + 1, hit['why'], hit['id'],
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
    note = value.get('note')
    if note is not None and not isinstance(note, str):
        raise ValueError('a note is a text')
    if note and note.strip():
        if len(note) > MAX_FREE_NOTE:
            raise ValueError('a note is at most %d characters' % MAX_FREE_NOTE)
        out['note'] = note
    return out


def path_awpoint(path, head=()):
    """The .awpoint text of a checked aw-map-path-1 save (check_path), its points' Z as they are (follow ground on: the
    surface's, filled in by the page; off: each point's own), its FOLLOWGROUND and FIND lines; the path's own note
    about it kept word for word in '# note:' lines (note_lines), each point's comment in '# comment:' lines after
    it; HEAD further comment rows first."""
    comments = ['kind=%s map=%s created=%s' % (path['kind'], path['map'] or '-', path['created'].replace(' ', '_'))]
    head = list(head) + (note_lines('note', path['note']) if path.get('note') else [])
    return awpoint_text([p['g'] for p in path['points']], path['name'], path['colour'], comments,
                        notes=[p.get('notes') for p in path['points']], title=path.get('title'), head=head,
                        nodes=[p.get('node') for p in path['points']], find=path.get('find'),
                        followground=path.get('followground', True),
                        point_comments=[p.get('comment') for p in path['points']],
                        uses=[p.get('uses') for p in path['points']])


def awpoint_path(text, name=None, created='', map_id=None, kind='manual'):
    """An .awpoint read back as a page save (aw-map-path-1): its points with their own Z, their notes, nodes and
    comments, its title and its note."""
    got = parse_awpoint(text)
    if got['place'] != 'EXTERIOR':
        raise ValueError('an interior path is not drawn on the world map')
    return check_path({'format': PATH_FORMAT, 'name': name or got['name'] or 'imported', 'created': created or '-',
                       'map': map_id, 'colour': got['colour'] or '#4da3ff', 'kind': kind, 'title': got['title'],
                       'note': got['note'], 'find': got['find'], 'followground': got['followground'],
                       'points': [{'g': p, 'zsrc': 'land' if got['followground'] else 'own', 'notes': n, 'node': d,
                                   'comment': c, 'uses': u}
                                  for p, n, d, c, u in zip(got['points'], got['notes'], got['nodes'],
                                                           got['point_comments'], got['uses'])]})


EXAMPLE_PLACE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9 \',_-]{0,39}$')
DRAWN_BY = 'the maintainer'          # who draws on the Map page: a role, never a person's name
OWN_ROWS = ('name=', 'from:', 'to:', 'drawn by:', 'saved:', 'committed:', 'state:', 'note:', 'note+', 'warning:')


def example_slug(place):
    """A place's name as part of a library file's name (the waypoint library's FROM-to-TO.awpoint,
    tests/macros/waypoints/README.md): its words in lower case, a-z 0-9, joined by -; a ValueError when it is not 1
    to 40 letters, digits, spaces, ' , _ -."""
    if not isinstance(place, str) or not EXAMPLE_PLACE.match(place.strip()):
        raise ValueError('a place name is 1 to 40 letters, digits, spaces, \' , _ -')
    slug = '-'.join(re.findall(r'[a-z0-9]+', place.strip().lower()))
    if not slug:
        raise ValueError('a place name needs a letter or a digit')
    return slug


def _stamp_ok(stamp):
    if not isinstance(stamp, str) or not re.match(r'^[0-9: +\-/UTC]{10,40}$', stamp):
        raise ValueError('the stamp is a date and time')
    return stamp


def example_awpoint(text, start, end, stamp):
    """An example route (A to B) as a file for the waypoint library: (FROM-to-TO.awpoint, its text). TEXT is the
    route's .awpoint as the page exports it, read by the engine's rules (parse_awpoint); the head comments name the
    start (# from:), the end (# to:), who drew it (# drawn by:, a role) and when it was saved, as the library's README
    asks; the title is the route's own, else "START to END"."""
    got = parse_awpoint(text)
    if got['place'] != 'EXTERIOR':
        raise ValueError('an example route is an exterior route')
    a, b = example_slug(start), example_slug(end)
    if a == b:
        raise ValueError('the start and the end are the same place')
    name = a + '-to-' + b
    if not NAME.match(name):
        raise ValueError('FROM-to-TO is at most 39 characters (%s is %d): shorten the place names' % (name, len(name)))
    head = [comment_line('from: ' + start.strip()), comment_line('to: ' + end.strip()),
            comment_line('drawn by: ' + DRAWN_BY), comment_line('saved: ' + _stamp_ok(stamp))]
    if got['note']:
        head += note_lines('note', got['note'])
    comments = [c for c in got['comments'] if not c.startswith(OWN_ROWS)][:8]
    title = got['title'] or clean_title(('%s to %s' % (start.strip(), end.strip()))[:MAX_TITLE])
    return name + '.awpoint', awpoint_text(got['points'], name, got['colour'], comments, notes=got['notes'],
                                           title=title, head=head, nodes=got['nodes'], find=got['find'],
                                           followground=got['followground'],
                                           point_comments=got['point_comments'], uses=got['uses'])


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
    return stem + '.awpoint', awpoint_text(got['points'], stem, got['colour'], comments, notes=got['notes'],
                                           title=got['title'], head=head, nodes=got['nodes'], find=got['find'],
                                           followground=got['followground'],
                                           point_comments=got['point_comments'], uses=got['uses'])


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
