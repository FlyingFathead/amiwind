#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Waypoint files (DBG-READMAP-ROUTE-77): the host's twin of the engine's reader, engine/aga/src/aw_route_rules.c
AW_WaypointReadLine, line for line and word for word, so a file the library ships or a page draws is refused here with
the very line the game would print, before any session runs it (tests/test_waypoint.py holds the two to the same
answers on the same files).

A waypoint file is a way meant to be walked (dbg goto waypoint NAME, docs/WAYPOINT_PATHS.md):

    AWPOINT 1                 the first line
    TITLE TEXT                the route's title, if it has one: at most one, before the first point, 1 to 80 printable
                              ASCII characters
    EXTERIOR                  the place: the open world, its points in the original's global units, or
    INTERIOR "MAP"            the room of map MAP (1 to 39 bytes) in its own units
    # TEXT                    a comment (never shown); a blank line passes too
    X Y Z                     a point: three signed whole numbers of up to 7 digits, blanks apart
    NOTE TEXT                 a note of the point before it, printed when the walk reaches it: 1 to 120 printable
                              ASCII characters, at most 4 a point
    FOLLOWGROUND on           the walk follows the surface it moves on, a point's Z a hint only (on when absent
                              too): at most one, after the place line, before the first point; off is refused
                              (not yet: fly legs come later)
    FIND npc ID               after the last point, at most one, nothing but comments after it: the person or
    FIND door ref N           door walked to and faced in use reach (ID a record id, in quotes when it holds a
                              blank, 1 to 63 characters; N a reference of 1 to 10 digits)
    USE ref N                 a switch used on the way to the point after it (ROUTE-SWITCH-PRESS-77): walked to,
    USE activator ID          faced and used with the use key, then its scripted movers waited for until they
                              stand still; after the place line, before that point, at most 4 before one point,
                              never after the last point, no NOTE after it (ID and N as FIND's)

Each line is at most 128 bytes (a CR before its line end left out). One point at least, 4096 at most.

    python3 tools/awpoint.py check FILE ...      every file read as the game reads it: OK with its counts, or the
                                                 refusal "FILE: line N: ...", exit 1
    python3 tools/awpoint.py show FILE           its title, place, points and notes, one a line
"""
import argparse
import re
import sys
from pathlib import Path

SCHEMA = 'AWPOINT 1'
EXT = '.awpoint'
NAME_MAX = 39          # aw_route_rules.h AW_WAYPOINT_NAME 40
MAP_MAX = 39           # AW_ROUTE_MAP 40
POINTS = 4096          # AW_WAYPOINT_POINTS
LINE = 128             # AW_WAYPOINT_LINE
NOTE = 120             # AW_WAYPOINT_NOTE
NOTES = 4              # AW_WAYPOINT_NOTES
TITLE = 80             # AW_WAYPOINT_TITLE
DIGITS = 7             # AW_WAYPOINT_DIGITS
FIND_ID = 63           # AW_WAYPOINT_FIND_ID 64, its end byte apart
REF_DIGITS = 10        # AW_WAYPOINT_REF_DIGITS
FIND_KINDS = ('npc', 'door')   # AW_WAYPOINT_FIND_NPC, AW_WAYPOINT_FIND_DOOR
USES = 4               # AW_WAYPOINT_USES: USE lines before one point at most
USES_SAID = 1024       # tests/aga_awpoint_check.c USES_SAID: the USE lines said, cut there
USE_AFTER_LAST = 'a USE after the last point (it is used on the way to the point after it)'
HASH0 = 0x811c9dc5     # AW_WAYPOINT_HASH0
NAME = re.compile(r'^[A-Za-z0-9_-]{1,%d}$' % NAME_MAX)
POINT_WORDS = 'a point is X Y Z, three signed whole numbers of up to 7 digits'


class AwpointError(ValueError):
    """A refused file: the engine's words, "line N: ..." or the end's own."""


def fnv1a(data, h=HASH0):
    """The FNV-1a 32-bit hash of the bytes DATA from H (aw_route_rules.c AW_WaypointHash): the start line's fnv1a."""
    for b in data:
        h = ((h ^ b) * 0x01000193) & 0xffffffff
    return h


def name_ok(name):
    """1 to 39 of A-Z a-z 0-9 - _ (aw_route_rules.c AW_WaypointNameOk)."""
    return bool(NAME.match(name or ''))


def stem(word):
    """WORD, NAME or NAME.awpoint (the ending in any case), as its NAME; None when it is no name (AW_WaypointStem)."""
    w = word or ''
    if len(w) > len(EXT) and w[-len(EXT):].lower() == EXT:
        w = w[:-len(EXT)]
    return w if name_ok(w) else None


def _word_text(p, word):
    """P is WORD alone or WORD, blanks and a text: the text without its outer blanks; None another word."""
    if not p.startswith(word):
        return None
    t = p[len(word):]
    if t and t[0] not in ' \t':
        return None
    return t.strip(' \t')


def _printable(t):
    return all(32 <= ord(c) <= 126 for c in t)


def _signed_whole(p, i):
    """(the number at P[I], the index past it), or None: a sign, then 1 to DIGITS digits."""
    j = i
    if j < len(p) and p[j] in '+-':
        j += 1
    k = j
    while k < len(p) and '0' <= p[k] <= '9':
        k += 1
        if k - j > DIGITS:
            return None
    if k == j:
        return None
    return int(p[i:k]), k


class Waypoints:
    """A file read whole: its title ('' none), interior (True INTERIOR), map, points [(x, y, z)], notes {point number
    from 1: [text, ...]}, its lines read, ground (the FOLLOWGROUND on line's number, 0 none: on all the same), and
    its FIND: find (the kind, '' none), find_ref (0: by its record id), find_id ('' by its reference), find_line; its
    USE lines (ROUTE-SWITCH-PRESS-77): uses [(the point number it is used before, from 1; ref, 0 by its record id;
    record id, '' by its reference; its line)] in the file's order."""

    def __init__(self):
        self.title, self.interior, self.map = '', False, ''
        self.points, self.notes, self.lines = [], {}, 0
        self.ground, self.find, self.find_ref, self.find_id, self.find_line = 0, '', 0, '', 0
        self.uses = []

    def find_words(self):
        """The FIND line's target as the engine says it: 'npc ref 32637', 'door "an id"'; '' none."""
        if not self.find:
            return ''
        return '%s ref %d' % (self.find, self.find_ref) if self.find_ref else '%s %s' % (self.find, self.find_id)

    def uses_words(self):
        """The USE lines by the point each is used before, as tests/aga_awpoint_check.c says them:
        '2:ref 296005;2:activator ex_gg_gateswitch_02' (cut where it cuts them)."""
        said = ''
        for before, ref, rid, _line in self.uses:
            if len(said) < USES_SAID - (FIND_ID + 1) - 24:
                said += '%s%d:%s' % (';' if said else '', before, 'ref %d' % ref if ref else 'activator %s' % rid)
        return said


def use_target(t, refuse):
    """USE ref N, USE activator ref N, USE activator ID, USE activator "ID": the words after USE as (ref, record id)
    (aw_route_rules.c use_words): ref 0 by its record id, record id '' by its reference."""
    def word(p, w):
        return p.startswith(w) and (len(p) == len(w) or p[len(w)] in ' \t')
    p = t
    if word(p, 'activator'):
        p = p[9:].lstrip(' \t')
        if not p:
            refuse('USE activator without its target (a record id, an id in quotes, or ref N)')
        by_ref = word(p, 'ref')
    elif word(p, 'ref'):
        by_ref = True
    else:
        refuse('USE ref N or USE activator TARGET: what is used first')
    if by_ref:
        q = p[3:].lstrip(' \t')
        n = 0
        while n < len(q) and '0' <= q[n] <= '9':
            n += 1
        if not n or n > REF_DIGITS or n != len(q) or not 0 < int(q) <= 0xffffffff:
            refuse('USE ref N, a reference of 1 to 10 digits, above 0')
        return int(q), ''
    if p[0] == '"':
        q = p.find('"', 1)
        n = q - 1 if q > 0 else 0
        if q < 0 or not _printable(p[1:1 + n]) or not n or n > FIND_ID or q + 1 != len(p):
            refuse('USE activator "ID": a record id of 1 to 63 characters in quotes, nothing after it')
        return 0, p[1:q]
    n, ok = 0, True
    while n < len(p) and p[n] not in ' \t':
        if not 33 <= ord(p[n]) <= 126 or p[n] == '"':
            ok = False
        n += 1
    if not ok or n < 1 or n > FIND_ID:
        refuse('USE activator ID: a record id of 1 to 63 printable characters, in quotes when it holds a blank')
    if n != len(p):
        refuse('USE activator ID: nothing after its target')
    return 0, p


def _find_words(w, t, refuse):
    """FIND KIND TARGET's words after FIND (aw_route_rules.c find_words): the kind and the target into W."""
    if t.startswith('npc') and (len(t) == 3 or t[3] in ' \t'):
        kind, p = 'npc', t[3:]
    elif t.startswith('door') and (len(t) == 4 or t[4] in ' \t'):
        kind, p = 'door', t[4:]
    else:
        refuse('FIND npc TARGET or FIND door TARGET: the kind first')
    p = p.lstrip(' \t')
    if not p:
        refuse('FIND %s without its target (a record id, an id in quotes, or ref N)' % kind)
    if p.startswith('ref') and (len(p) == 3 or p[3] in ' \t'):
        q = p[3:].lstrip(' \t')
        n = 0
        while n < len(q) and '0' <= q[n] <= '9':
            n += 1
        if not n or n > REF_DIGITS or n != len(q) or not 0 < int(q) <= 0xffffffff:
            refuse('FIND %s ref N, a reference of 1 to 10 digits, above 0' % kind)
        w.find, w.find_ref, w.find_id = kind, int(q), ''
        return
    if p[0] == '"':
        q = p.find('"', 1)
        n = q - 1 if q > 0 else 0
        if q < 0 or not _printable(p[1:1 + n]) or not n or n > FIND_ID or q + 1 != len(p):
            refuse('FIND %s "ID": a record id of 1 to 63 characters in quotes, nothing after it' % kind)
        w.find, w.find_ref, w.find_id = kind, 0, p[1:q]
        return
    n, ok = 0, True
    while n < len(p) and p[n] not in ' \t':
        if not 33 <= ord(p[n]) <= 126 or p[n] == '"':
            ok = False
        n += 1
    if not ok or n < 1 or n > FIND_ID:
        refuse('FIND %s ID: a record id of 1 to 63 printable characters, in quotes when it holds a blank' % kind)
    if n != len(p):
        refuse('FIND %s ID: nothing after its target' % kind)
    w.find, w.find_ref, w.find_id = kind, 0, p


def read(data):
    """The bytes (or text) DATA read as the game reads them (AW_WaypointReadLine, then AW_WaypointReadEnd): a
    Waypoints, or AwpointError with the engine's words."""
    if isinstance(data, str):
        data = data.encode('latin-1')
    w = Waypoints()
    stage = 0
    pending = []    # the USE lines before the next point so far
    pieces = data.split(b'\n')
    if pieces and pieces[-1] == b'':
        pieces.pop()            # the last line's end (fgets reads no line after it)
    for number, raw in enumerate(pieces, 1):
        w.lines = number

        def refuse(text):
            raise AwpointError('line %d: %s' % (number, text))
        if raw.endswith(b'\r'):
            raw = raw[:-1]
        if len(raw) > LINE:
            refuse('longer than a waypoint line (128 bytes)')
        line = raw.decode('latin-1')
        if any(ord(c) < 32 and c != '\t' for c in line):
            refuse('a control character')
        if stage == 0:
            if line != SCHEMA:
                refuse('not a waypoint file (its first line is not %s)' % SCHEMA)
            stage = 1
            continue
        p = line.lstrip(' \t')
        if not p or p[0] == '#':
            continue
        if stage == 3:   # after the FIND: comments only
            if _word_text(p, 'FIND') is not None:
                refuse('a second FIND (a file has one at most)')
            refuse('a line after the FIND (it comes after the last point; comments only after it)')
        t = _word_text(p, 'TITLE')
        if t is not None:
            if w.points:
                refuse('a TITLE after a point (the title comes before the first point)')
            if w.title:
                refuse('a second TITLE (a file has one at most)')
            if not t:
                refuse('a TITLE without its text')
            if len(t) > TITLE:
                refuse('a TITLE longer than 80 characters')
            if not _printable(t):
                refuse("a TITLE of printable ASCII only (the console font's characters)")
            w.title = t
            continue
        if stage == 1:
            if p == 'EXTERIOR':
                w.interior, stage = False, 2
                continue
            if p.startswith('INTERIOR "'):
                m = p[10:]
                q = m.find('"')
                if q <= 0 or q + 1 != len(m) or q >= MAP_MAX + 1:
                    refuse('INTERIOR "MAP": the room\'s map in quotes, at most 39 bytes')
                w.interior, w.map, stage = True, m[:q], 2
                continue
            refuse('the place first: EXTERIOR or INTERIOR "MAP"')
        t = _word_text(p, 'FOLLOWGROUND')   # AWPOINT-FOLLOWGROUND-77
        if t is not None:
            if w.points:
                refuse('a FOLLOWGROUND after a point (it comes before the first point)')
            if w.ground:
                refuse('a second FOLLOWGROUND (a file has one at most)')
            if t == 'off':
                refuse('FOLLOWGROUND off: not yet: fly legs come later')
            if t != 'on':
                refuse('FOLLOWGROUND on: the one value it takes (off: not yet: fly legs come later)')
            w.ground = number
            continue
        t = _word_text(p, 'FIND')
        if t is not None:
            if not w.points:
                refuse('a FIND before the first point (it comes after the last point)')
            if pending:
                raise AwpointError('line %d: %s' % (pending[-1][3], USE_AFTER_LAST))
            _find_words(w, t, refuse)
            w.find_line, stage = number, 3
            continue
        t = _word_text(p, 'USE')   # ROUTE-SWITCH-PRESS-77
        if t is not None:
            if len(pending) >= USES:
                refuse('more than 4 USE lines before one point')
            ref, rid = use_target(t, refuse)
            pending.append((len(w.points) + 1, ref, rid, number))
            w.uses.append(pending[-1])
            continue
        t = _word_text(p, 'NOTE')
        if t is not None:
            if not w.points:
                refuse('a NOTE before the first point (a note belongs to the point before it)')
            if pending:
                refuse('a NOTE after a USE (a note belongs to the point before it: put it before the USE)')
            if not t:
                refuse('a NOTE without its text')
            if len(t) > NOTE:
                refuse('a NOTE longer than 120 characters')
            if not _printable(t):
                refuse("a NOTE of printable ASCII only (the console font's characters)")
            mine = w.notes.setdefault(len(w.points), [])
            if len(mine) >= NOTES:
                refuse('more than 4 NOTE lines for one point')
            mine.append(t)
            continue
        if len(w.points) >= POINTS:
            refuse('more points than a waypoint file holds (4096)')
        xyz, i = [], 0
        for k in range(3):
            got = _signed_whole(p, i)
            if got is None:
                refuse(POINT_WORDS)
            xyz.append(got[0])
            i = got[1]
            if k < 2 and (i >= len(p) or p[i] not in ' \t'):
                refuse(POINT_WORDS)
            while i < len(p) and p[i] in ' \t':
                i += 1
        if i != len(p):
            refuse(POINT_WORDS)
        w.points.append(tuple(xyz))
        pending = []
    if stage < 1:
        raise AwpointError('empty (no %s line)' % SCHEMA)
    if stage < 2:
        raise AwpointError('no place line (EXTERIOR or INTERIOR "MAP")')
    if not w.points:
        raise AwpointError('no point')
    if pending:
        raise AwpointError('line %d: %s' % (pending[-1][3], USE_AFTER_LAST))
    return w


def read_file(path):
    """The file PATH read (read); AwpointError names the file."""
    path = Path(path)
    try:
        return read(path.read_bytes())
    except AwpointError as err:
        raise AwpointError('%s: %s' % (path.name, err))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('check', help='every file read as the game reads it')
    c.add_argument('files', nargs='+')
    s = sub.add_parser('show', help='a file\'s title, place, points and notes')
    s.add_argument('file')
    a = ap.parse_args(argv)
    if a.cmd == 'check':
        bad = 0
        for f in a.files:
            p = Path(f)
            if p.suffix != EXT or not stem(p.name):
                print('%s: a waypoint file is NAME%s, NAME 1 to %d of A-Z a-z 0-9 - _' % (p.name, EXT, NAME_MAX))
                bad += 1
                continue
            try:
                w = read_file(p)
            except (AwpointError, OSError) as err:
                print(err)
                bad += 1
                continue
            raw = p.read_bytes()
            print('%s: OK, %d points, %d notes, %s%s%s; %d bytes, fnv1a %08x' % (
                p.name, len(w.points), sum(len(v) for v in w.notes.values()),
                'room %s' % w.map if w.interior else 'the open world',
                ', title "%s"' % w.title if w.title else ', no title',
                ', then find %s' % w.find_words() if w.find else '', len(raw), fnv1a(raw)))
        return 1 if bad else 0
    w = read_file(a.file)
    print('title: %s' % (w.title or '(none)'))
    print('place: %s' % ('INTERIOR "%s"' % w.map if w.interior else 'EXTERIOR'))
    print('followground: on (%s)' % ('line %d' % w.ground if w.ground else 'no line: on all the same'))
    for i, p in enumerate(w.points, 1):
        print('point %d: %d %d %d' % ((i,) + p))
        for n in w.notes.get(i, ()):
            print('  note: %s' % n)
    if w.find:
        print('find: %s (line %d)' % (w.find_words(), w.find_line))
    return 0


if __name__ == '__main__':
    sys.exit(main())
