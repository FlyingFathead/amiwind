#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Public routes: the Toolkit map's saved paths made into routes of the waypoint library, tests/macros/waypoints, the
folder dbg goto waypoint walks from and the Map's Waypoint library layer draws (docs/TOOLKIT_MAP.md "Public routes").

A saved folder (the Map inbox's saved/: its .awpoint files and their index.txt) holds the paths as they were drawn,
with the words of whoever drew them: titles, notes, comments. A public route keeps a saved path's points and its
EXTERIOR, FOLLOWGROUND, USE and FIND lines as they are, and none of those words. A route in a room is not made public:
its INTERIOR line's map name is the text typed on the page, which nothing checks against the game's (plan leaves it
out, check refuses an INTERIOR line).

- its title is "FROM to TO" in the game's own place names (a loop's too: "Balmora to Balmora"), with
  " (alternative N)" when the library has a route of that title already, so a title the console takes keeps the
  route it took;
- its file name is the library's FROM_to_TO: whole words of its two ends, cut by whole words to fit 22 characters
  before .awpoint (the Amiga's 30 less .awpoint), other words of the ends when that name is taken; an alternative N
  takes the name of its plain title's route with _N. Only when no name of whole words fits are the words cut, each to
  a start of at least 4 letters (name_keeps_rule). The title keeps the full names;
- its ends are the index line's From and To, each matched to a game place name: as written, in the game's spelling,
  an interior cell by its full name, without a qualifier in brackets, or, when it names no place of the game, the
  place at that end of the path (the named cell it lies in, else the nearest named cell within 1.5 cells, else its
  region, as the Map names the ends of a path);
- its index description is generated from its points: its length along the ground in game units and cells, its
  points and the places it passes (every 1024 units, the cell's name, else its region, each once, at most 12), the
  form the Map writes for a path saved without a note;
- its head names its two ends with their cells, "the map page" as who drew it, and the line PUBLIC_MARK.

Which routes: every line of the saved index that is not retired; a line that a checked copy replaces (a line whose
title says "(checked" and whose replaces column names it) is left out, so only the newest checked copy goes in. A line
another kind of revision replaces stays in beside it (plan says so). Left out as well: a file without an index line;
a route whose point lines are those of a route the library holds already (one not made by this tool; compared byte for
byte, line ends aside); and of saved routes whose kept lines are the same (only their notes, comments or title told
them apart), every one but the newest, which goes in. plan names each route left out and why.

  python3 tools/public_routes.py plan SAVED                what goes in and what not, with why, and every place name
                                                           fixed, printed only: it writes nothing (the plan holds the
                                                           saved paths' own words: to keep it, put it in a private
                                                           place of your own, outside the checkout, never in a file
                                                           in it; --out is refused)
  python3 tools/public_routes.py write SAVED               the routes the library does not hold yet (by their points
                                                           and title) written into it with their index lines and
                                                           listed in tools/release-files.json, the whole set staged
                                                           and checked first; a write cut off on the way is completed
                                                           by the next one; then run
                                                           python3 tools/macro_library.py index write (its README)
  python3 tools/public_routes.py check                     the library's public routes against these rules (exit 1):
                                                           every route but OWN_ROUTES, its index line, the index's
                                                           lines, each listed once in tools/release-files.json

The game's place names come from the repository: the exterior cells and regions of
docs/chim/cell-progress-reference.json and the interior cells of config/room-batches*.json. Standard library only.
"""
import argparse
import difflib
import json
import math
import os
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import waypoint_index  # noqa: E402  the route index's one reader and writer

LIBRARY = 'tests/macros/waypoints'
CELLS = 'docs/chim/cell-progress-reference.json'
ROOMS = ('config/room-batches.json', 'config/room-batches-tribunal.json', 'config/room-batches-bloodmoon.json')
RELEASE_FILES = 'tools/release-files.json'
LIBRARY_FILES = ('index.txt', 'README.md')   # the library's files beside its routes (waypoint_index.INDEX, its page)
CELL = 8192                 # game units to an exterior cell (map_paths.CELL)
STEP = 1024                 # the places a path passes are looked up every 1024 units along it (map-core passedPlaces)
PASSES_MAX = 12             # the places a description names at most (map_serve.PASSES_MAX)
NEAR = 1.5                  # an end outside a named cell takes the nearest named cell's name within 1.5 cells
SPELLING = 0.85             # the least likeness of a typed name to the game's for a spelling fix
DRAWN_BY = '# drawn by: the map page'
PUBLIC_MARK = '# public route: made by tools/public_routes.py from a path saved on the Toolkit map, its points as saved'
CHECKED = re.compile(r'\(checked\b', re.I)
ALTERNATIVE = re.compile(r'^(?P<base>.+) \(alternative (?P<n>[0-9]+)\)$')
POINT = re.compile(r'^-?[0-9]+ -?[0-9]+ -?[0-9]+$')
# the line kinds a public route holds after its head. No INTERIOR: a room's map name is the text typed on the page,
# never checked against the game's, so a route in a room is not exported (plan leaves it out, check refuses the line)
KEEP = (POINT, re.compile(r'^EXTERIOR$'), re.compile(r'^FOLLOWGROUND (?:on|off)$'),
        re.compile(r'^USE ref [0-9]+$'), re.compile(r'^FIND (?:door|npc) ref [0-9]+$'))
INTERIOR_LINE = re.compile(r'^INTERIOR\b')
# The library's own routes, made before the public ones (by hand, or from a macro's road points): every other route
# of the library is a public route, checked as one whether or not its file holds PUBLIC_MARK. A new route of the
# library that is not made by this tool is added here by the change that adds it.
OWN_ROUTES = ('arkngthand_to_fighters.awpoint', 'balmora_east_to_caius.awpoint',
              'balmora_hills_to_caius.awpoint', 'caius_to_arkngthand.awpoint', 'caius_to_fighters.awpoint',
              'caius_to_mages.awpoint', 'caius_to_strider.awpoint', 'caius_to_temple.awpoint',
              'central_area_to_caius.awpoint', 'fighters_to_caius.awpoint', 'fighters_to_razor_hole.awpoint',
              'guild_to_arkngthand.awpoint', 'mages_to_caius.awpoint', 'mages_to_nalcarya.awpoint',
              'mages_to_ra_virr.awpoint', 'moonmoth_to_balmora.awpoint', 'moonmoth_to_caius.awpoint',
              'nalcarya_to_strider.awpoint', 'pelagiad_to_moonmoth.awpoint', 'ra_virr_to_strider.awpoint',
              'razor_hole_to_mages.awpoint', 'seyda_neen_to_caius.awpoint', 'seyda_neen_to_moonmoth.awpoint',
              'seyda_neen_to_pelagiad.awpoint', 'seyda_to_pelagiad.awpoint', 'signpost_to_caius.awpoint',
              'strider_port_to_caius.awpoint', 'strider_to_caius.awpoint', 'temple_to_mages.awpoint')
END_ROW = re.compile(r'^# (?P<which>from|to): (?P<name>.+) \(cell (?P<cx>-?[0-9]+),(?P<cy>-?[0-9]+), global '
                     r'(?P<x>-?[0-9]+) (?P<y>-?[0-9]+)\)$')
# The regions whose name in the game is not their record's (the cell reference names a region by its record): the
# names the game shows, as the repository's tables of them give them (docs/chim/CELL_WEIGHTS.md "Region",
# config/escort-table.json "cell"), and as the Map names them
REGION_NAMES = {'Sheogorad': 'Sheogorad Region', 'Molag Mar Region': 'Molag Amur Region',
                'Felsaad Coast Region': 'Solstheim, Felsaad Coast Region',
                'Hirstaang Forest Region': 'Solstheim, Hirstaang Forest',
                'Isinfier Plains Region': 'Solstheim, Isinfier Plains',
                'Moesring Mountains Region': 'Solstheim, Moesring Mountains'}
# the words of a person or a role, never in a public route's text (its places are the game's, the rest generated)
PERSON_WORDS = re.compile(r'(?i)\b(?:maintainer|coordinator|reviewer|worker|playtester|tester|his|her|him|my|our)\b')


class Names:
    """The game's place names: CELL {(x, y): name} (a named cell's name, else its region's), PLACES {its form for
    matching: the name} of every exterior and interior cell and region, ROOMS the interior names."""

    def __init__(self, root=ROOT):
        root = Path(root)
        cells = json.loads((root / CELLS).read_text(encoding='utf-8'))['cells']
        self.cell, self.regions = {}, set()
        for key, v in cells.items():
            x, y = (int(n) for n in key.split(','))
            n = v.get('name')
            if n:
                self.cell[(x, y)] = REGION_NAMES.get(n, n)
                if n.endswith(' Region') or n in REGION_NAMES:
                    self.regions.add(REGION_NAMES.get(n, n))
        self.rooms = set()
        for rel in ROOMS:
            p = root / rel
            if p.is_file():
                for b in json.loads(p.read_text(encoding='utf-8')).get('batches', ()):
                    self.rooms.update(r['room'] for r in b.get('rooms', ()) if r.get('room'))
        self.places = {}
        for n in sorted(set(self.cell.values()) | self.rooms):
            self.places.setdefault(norm(n), n)
        self.by_part = {}
        for n in sorted(self.rooms):
            if ', ' in n:
                lead, part = n.split(', ', 1)
                self.by_part.setdefault(norm(part), []).append(n)
                self.places.setdefault(norm(lead), lead)   # the place its rooms belong to ("Assurdirapal, Shrine")

    def named(self, x, y):
        """The named cell's name of cell X Y ('' for a cell named by its region only, or none)."""
        n = self.cell.get((x, y), '')
        return '' if n in self.regions else n

    def end_place(self, gx, gy):
        """The place an end of a path at global GX GY is named by (map-core endPlace)."""
        cx, cy = math.floor(gx / CELL), math.floor(gy / CELL)
        own = self.named(cx, cy)
        if own:
            return own
        best, bd = '', NEAR * CELL
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                n = self.named(cx + dx, cy + dy)
                d = math.hypot((cx + dx + 0.5) * CELL - gx, (cy + dy + 0.5) * CELL - gy)
                if n and d < bd:
                    bd, best = d, n
        return best or self.cell.get((cx, cy), '')

    def passed(self, pts):
        """The places a path of global PTS [(x, y)] passes, in order, each once (map-core passedPlaces)."""
        out = []

        def add(x, y):
            n = self.cell.get((math.floor(x / CELL), math.floor(y / CELL)), '')
            if n and n not in out:
                out.append(n)
        if pts:
            add(*pts[0])
        for a, b in zip(pts, pts[1:]):
            k = max(1, math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / STEP))
            for i in range(1, k + 1):
                add(a[0] + (b[0] - a[0]) * i / k, a[1] + (b[1] - a[1]) * i / k)
        return out

    def match(self, text):
        """(the game's name, how) for a typed place TEXT, or (None, why) when it names no place of the game."""
        text = waypoint_index.ascii_text(text or '')
        tries = [(text, '')]
        bare = re.sub(r'\s*\([^)]*\)\s*$', '', text)
        bare = re.sub(r'^(?:the|from|to)\s+', '', bare, flags=re.I).strip()
        if bare and bare != text:
            tries.append((bare, 'its qualifier left out'))
        for t, how in tries:
            k = norm(t)
            if k in self.places:
                n = self.places[k]
                return n, how or ('as written' if n == t else "the game's spelling")
            rooms = self.by_part.get(k, [])
            if len(rooms) == 1:
                return rooms[0], (how + '; ' if how else '') + "the interior cell's full name"
        for t, how in tries:
            near = difflib.get_close_matches(norm(t), list(self.places), n=2, cutoff=SPELLING)
            if near and (len(near) == 1 or difflib.SequenceMatcher(None, norm(t), near[0]).ratio() >
                         difflib.SequenceMatcher(None, norm(t), near[1]).ratio()):
                return self.places[near[0]], (how + '; ' if how else '') + "the game's spelling"
        return None, 'names no place of the game'

    def is_place(self, name):
        return norm(name) in self.places and self.places[norm(name)] == name


def norm(text):
    """A place name as names are compared: lower case letters and digits only (Ald'ruhn = Ald-ruhn = aldruhn)."""
    return re.sub(r'[^a-z0-9]+', '', waypoint_index.ascii_text(text).lower())


def body_lines(raw):
    """(the lines kept, the line kinds left out {kind: count}, the lines not understood) of a saved file RAW: from its
    first EXTERIOR or INTERIOR line on, its points and its EXTERIOR, FOLLOWGROUND, USE and FIND lines as they are (a CR
    before a line end taken off); its comments and NOTE lines left out; an INTERIOR line is one not understood (KEEP)."""
    lines = raw.decode('ascii').split('\n')
    start = next((i for i, l in enumerate(lines) if l.rstrip('\r') == 'EXTERIOR' or
                  l.rstrip('\r').startswith('INTERIOR ')), None)
    if start is None:
        return [], {}, ['no EXTERIOR or INTERIOR line']
    kept, dropped, odd = [], {}, []
    for line in lines[start:]:
        line = line.rstrip('\r')
        if not line.strip():
            continue
        if line.startswith('#') or line.startswith('NOTE'):
            kind = 'NOTE' if line.startswith('NOTE') else (re.match(r'#\s*([a-z+ ]*)', line).group(1).strip()
                                                         or 'comment')
            dropped[kind] = dropped.get(kind, 0) + 1
        elif any(k.match(line) for k in KEEP):
            kept.append(line)
        else:
            odd.append(line)
    return kept, dropped, odd


def points_of(kept):
    return [tuple(int(v) for v in l.split()) for l in kept if POINT.match(l)]


def describe(names, pts):
    """The index description of a route of global points PTS [(x, y, z)]: map_serve.route_description's form."""
    g = [(p[0], p[1]) for p in pts]
    units = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(g, g[1:]))
    text = '%d game units (%.1f cells), %d point%s' % (round(units), units / CELL, len(g), '' if len(g) == 1 else 's')
    passes = names.passed(g)
    if passes:
        text += ', through ' + ', '.join(passes[:PASSES_MAX])
    return waypoint_index.field('description', text)


def base_title(frm, to):
    """A public route's title: "FROM to TO" in the game's names, a loop's too ("Balmora to Balmora"), so its name and
    its title say the same places (tools/waypoint_presets.py title_places)."""
    return '%s to %s' % (frm, to)


TITLE_PLACES = re.compile(r'^(?P<from>.+?) to (?P<to>.+?)(?: using | by | via | \(|$)')   # waypoint_presets.title_places
NAME_PLACES = re.compile(r'^(?P<from>[a-z0-9]+(?:_[a-z0-9]+)*?)_to_(?P<to>[a-z0-9]+(?:_[a-z0-9]+)*)\.awpoint$')
WORDS_MAX = 6               # the words of an end a name is made from at most (its first six)


def words(text):
    """The words of a place name as a file name and a title are compared: lower case a-z and 0-9 runs."""
    return re.findall(r'[a-z0-9]+', waypoint_index.ascii_text(text or '').lower())


CUT_MIN = 4                 # a word cut to fit a name keeps at least its first 4 letters


def name_keeps_rule(name, title):
    """True when the file NAME is the library's FROM_to_TO for TITLE (tests/test_waypoint.py, the library's files): its
    FROM and TO words are words of the title's FROM and TO places, each side at least one; a title's own
    " (alternative N)" ends the name with _N, always (a name without it is its plain title's), and a trailing _N is
    there only for that; the name a waypoint file name of the game disk (waypoint_index.FILE: its stem at most
    STEM_MAX characters).

    The name's stem has at most waypoint_index.STEM_MAX = 22 characters: classic FFS, the Amiga's file system, holds a
    file name of at most 30 characters (waypoint_index.NAME_MAX), less the 8 of ".awpoint". When the title's places have
    no name of whole words within that (the shortest word of each end, "_to_" and the _N: "falensarano_to_falensarano"
    is 26), and only then, its words may be cut: each piece the start of a word of its place, at least CUT_MIN letters
    ("falensara_to_falensara"). Decided from the title alone."""
    m, t = NAME_PLACES.match(name), TITLE_PLACES.match(title or '')
    if not m or not t or not waypoint_index.FILE.match(name):
        return False
    to, suffix = m.group('to').split('_'), ''
    alt = ALTERNATIVE.match(title)
    if alt:
        if len(to) < 2 or to[-1] != alt.group('n'):
            return False   # an alternative's name ends with its own _N
        to, suffix = to[:-1], '_' + alt.group('n')
    frm = m.group('from').split('_')
    fw, tw = words(t.group('from')), words(t.group('to'))
    if not fw or not tw:
        return False
    if set(frm) <= set(fw) and set(to) <= set(tw):
        return True
    if whole_word_name_fits(fw, tw, suffix):
        return False
    return all(len(p) >= CUT_MIN and any(w.startswith(p) for w in ws) for ps, ws in ((frm, fw), (to, tw)) for p in ps)


def whole_word_name_fits(fw, tw, suffix=''):
    """True when ends of the words FW and TW have a FROM_to_TO name of whole words (with SUFFIX) within the stem's
    STEM_MAX characters: the shortest word of each end, "_to_" and the suffix."""
    return min(map(len, fw)) + len('_to_') + min(map(len, tw)) + len(suffix) <= waypoint_index.STEM_MAX


def cut_stems(frm, to, limit):
    """The stems of the ends FRM and TO when no name of whole words fits LIMIT: one word of each end (the first ones
    first), the longest piece cut by a letter at a time (the FROM's first when both are as long) until the stem fits,
    never below CUT_MIN letters."""
    out = []
    for f in words(frm)[:WORDS_MAX]:
        for t in words(to)[:WORDS_MAX]:
            a, b = f, t
            while len(a) + len('_to_') + len(b) > limit and max(len(a), len(b)) > CUT_MIN:
                if len(a) >= len(b):
                    a = a[:-1]
                else:
                    b = b[:-1]
            stem = a + '_to_' + b
            if len(stem) <= limit and stem not in out:
                out.append(stem)
    return out


def name_stems(frm, to, limit):
    """The stems FROM_to_TO of the words of the ends FRM and TO that fit LIMIT characters, the best first: each end's
    first word kept, both ends' words from their start, then the most characters."""
    fw, tw = words(frm)[:WORDS_MAX], words(to)[:WORDS_MAX]

    def parts(ws):
        return [[w for i, w in enumerate(ws) if mask >> i & 1] for mask in range(1, 1 << len(ws))]
    out = []
    for fs in parts(fw):
        for ts in parts(tw):
            stem = '_'.join(fs) + '_to_' + '_'.join(ts)
            if len(stem) <= limit:
                key = (fs[0] == fw[0], ts[0] == tw[0], fs == fw[:len(fs)] and ts == tw[:len(ts)], len(stem))
                out.append((tuple(-int(k) for k in key), stem))
    return [s for _, s in sorted(out)]


def end_row(which, name, pt):
    return '# %s: %s (cell %d,%d, global %d %d)' % (which, name, math.floor(pt[0] / CELL), math.floor(pt[1] / CELL),
                                                     pt[0], pt[1])


def route_text(title, frm, to, kept):
    pts = points_of(kept)
    head = ['AWPOINT 1', 'TITLE ' + title, end_row('from', frm, pts[0]), end_row('to', to, pts[-1]), DRAWN_BY,
            PUBLIC_MARK]
    return '\n'.join(head + kept) + '\n'


def plan(saved, names, root=None):
    """{'in': [...], 'out': [...]} of the saved folder SAVED: each route that goes in with its ends, how each was
    matched, its title (before the library's own titles are counted) and its kept lines; each left out with why.
    A saved route whose point lines are those of a route ROOT's library already holds (one not made by this tool:
    the same points, line for line and byte for byte, line ends aside) is left out as already in the library."""
    saved = Path(saved)
    same = {}
    if root is not None:
        folder = Path(root) / LIBRARY
        for r in waypoint_index.read(folder):
            try:
                raw = (folder / r['file']).read_bytes()
                if PUBLIC_MARK.encode() not in raw:
                    same.setdefault(points_text(raw), r)
            except (OSError, UnicodeDecodeError):
                pass
    rows = waypoint_index.read(saved)
    gone = waypoint_index.retired(saved)
    byid = {r['id']: r for r in rows}
    checked_over = {}
    for r in rows:
        if r['replaces'] and r['id'] not in gone and CHECKED.search(r['title']):
            checked_over[r['replaces']] = r['id']
    revised_by = {r['replaces']: r['id'] for r in rows if r['replaces'] and r['id'] not in gone}
    out, keep = [], []
    listed = {r['file'] for r in rows}
    for p in sorted(saved.glob('*' + waypoint_index.EXT)):
        if p.name not in listed:
            out.append({'id': '-', 'file': p.name, 'title': '', 'why': 'no index line'})
    for r in rows:
        item = {'id': r['id'], 'file': r['file'], 'title': r['title']}
        if r['id'] in gone:
            out.append(dict(item, why='retired'))
            continue
        if r['id'] in checked_over:
            out.append(dict(item, why='replaced by its checked copy %s' % checked_over[r['id']]))
            continue
        path = saved / r['file']
        try:
            raw = path.read_bytes()
        except OSError:
            out.append(dict(item, why='its file is not in the saved folder'))
            continue
        try:
            kept, dropped, odd = body_lines(raw)
        except UnicodeDecodeError:
            out.append(dict(item, why='not plain ASCII'))
            continue
        pts = points_of(kept)
        if any(INTERIOR_LINE.match(l) for l in odd):
            # its map name is never said here: it is the text typed on the page
            out.append(dict(item, why='a route in a room (an INTERIOR line): no interior is exported, its map name being '
                                      'none checked against the game\'s'))
            continue
        if odd or not pts:
            out.append(dict(item, why='lines this tool does not know: %s' % '; '.join(odd[:3]) if odd else
                            'no point'))
            continue
        twin = same.get(points_text(raw))
        if twin is not None:
            out.append(dict(item, why='already in the library as %s %s (the same points, byte for byte)' %
                            (twin['id'], twin['file']), same_as=twin))
            continue
        ends = {}
        for which, typed, pt in (('from', r['from'], pts[0]), ('to', r['to'], pts[-1])):
            name, how = names.match(typed) if typed else (None, 'empty')
            if name is None:
                name, how = names.end_place(pt[0], pt[1]), (how + ': the place at that end of the path')
            ends[which] = (typed, name, how)
        item.update(frm=ends['from'][1], to=ends['to'][1], ends=ends, kept=kept, dropped=dropped,
                    title_new=base_title(ends['from'][1], ends['to'][1]), description=describe(names, pts),
                    points=len(pts), revision_of=r['replaces'] if r['replaces'] and r['replaces'] in byid and
                    r['replaces'] not in checked_over else '',
                    revised_by=revised_by.get(r['id'], '') if r['id'] not in checked_over else '')
        keep.append(item)
    # saved routes whose kept lines are the same (only their notes, comments or title told them apart): the newest
    # goes in, each other one is left out naming it
    newest = {}
    for item in keep:
        body = '\n'.join(item['kept'])
        if body not in newest or id_number(item['id']) > id_number(newest[body]['id']):
            newest[body] = item
    for item in [i for i in keep if newest['\n'.join(i['kept'])] is not i]:
        twin = newest['\n'.join(item['kept'])]
        out.append({'id': item['id'], 'file': item['file'], 'title': item['title'],
                    'why': 'the same points as saved %s %s, which goes in (its kept lines are the same, byte for '
                           'byte)' % (twin['id'], twin['file'])})
    keep = [i for i in keep if newest['\n'.join(i['kept'])] is i]
    ids = {i['id'] for i in keep}
    for item in keep:
        item['revision_of'] = item['revision_of'] if item['revision_of'] in ids else ''
        item['revised_by'] = item['revised_by'] if item['revised_by'] in ids else ''
    return {'in': keep, 'out': out}


def id_number(rid):
    """The number of a saved index id (r042: 42)."""
    return int(rid[1:]) if rid[1:].isdigit() else -1


def points_text(raw):
    """The point lines of the waypoint file bytes RAW as one text, each line as it is written (its line end aside):
    the route's points as the walk reads them."""
    lines = raw.decode('ascii').split('\n')
    return '\n'.join(l[:-1] if l.endswith('\r') else l for l in lines if POINT.match(l.rstrip('\r')))


def library_public(root):
    """{points text: row} of the library's public routes (their file holds PUBLIC_MARK)."""
    folder = Path(root) / LIBRARY
    have = {}
    for r in waypoint_index.read(folder):
        p = folder / r['file']
        if p.is_file():
            raw = p.read_bytes()
            if PUBLIC_MARK.encode() in raw:
                have[(r['title'].split(' (alternative ')[0], points_key(raw))] = r
    return have


def points_key(raw):
    kept, _, _ = body_lines(raw)
    return '\n'.join(kept)


def free_title(base, rows):
    taken = {r['title'].casefold() for r in rows}
    if base.casefold() not in taken:
        return base
    n = 2
    while ('%s (alternative %d)' % (base, n)).casefold() in taken:
        n += 1
    return '%s (alternative %d)' % (base, n)


def macro_words(root):
    """The words of the macros' lines (not their comments) a waypoint file's name could be taken for: a session
    carries every library file a macro names (tools/macro_library.py closure_waypoints), so a new file never takes
    one of these names."""
    words = set()
    base = Path(root) / 'tests' / 'macros'
    for p in base.rglob('*'):
        if p.suffix in ('.awdbg', '.session', '.stack') and p.is_file():
            for line in p.read_text(encoding='utf-8', errors='replace').split('\n'):
                if not line.lstrip().startswith('#'):
                    words.update(w.lower() for w in re.findall(r'[A-Za-z0-9_-]{1,39}', line))
    return words


def free_name(folder, rows, title, frm, to, avoid):
    """The file name of a public route of TITLE from FRM to TO: FROM_to_TO of the ends' words (name_stems), the first
    that no line or file of the library holds and no macro line names; a route of TITLE " (alternative N)" takes the
    stem of the route of its plain title, else (that stem with _N over 22 characters, or taken) the best other stem of
    its ends that fits, always with _N."""
    alt = ALTERNATIVE.match(title)
    suffix = '_' + alt.group('n') if alt else ''
    limit = waypoint_index.STEM_MAX - len(suffix)
    taken = {r['file'] for r in rows}
    first = [r['file'][:-len(waypoint_index.EXT)] for r in rows if alt and r['title'] == alt.group('base')]
    stems = name_stems(frm, to, limit) or cut_stems(frm, to, limit)
    for stem in [s for s in first if len(s) <= limit] + stems:
        name = stem + suffix + waypoint_index.EXT
        if name not in taken and not (Path(folder) / name).exists() and stem + suffix not in avoid and \
                name_keeps_rule(name, title) and waypoint_index.FILE.match(name):
            return name
    raise ValueError('%s: every FROM_to_TO name of its ends is taken' % title)


def publish(path, data):
    """DATA as the new route file PATH, whole or not at all and never over a file there (waypoint_index.create_file: a
    finished temporary file of this writer's own, which no other file's name is, given PATH as its name, which fails
    when PATH is there): the identity of the file. A file that came there after the write looked keeps its bytes:
    FileExistsError; a file of another writer put where this one wrote is kept too: waypoint_index.ForeignFile. A write
    cut off leaves no PATH and no temporary file of its own."""
    return waypoint_index.create_file(path, data)


def staged_row(rows, name, title, frm, to, desc):
    """The index line waypoint_index.add gives the route file NAME after ROWS (its next id, its fields cleaned)."""
    return {'id': waypoint_index.next_id(rows), 'file': name, 'title': waypoint_index.field('title', title),
            'from': waypoint_index.field('from', frm), 'to': waypoint_index.field('to', to), 'replaces': '',
            'description': waypoint_index.field('description', desc)}


def write(saved, root=ROOT, names=None, listed=None):
    """The routes of SAVED's plan the library does not hold yet written into ROOT's library with their index lines
    and listed in the release file list: [(the saved id, 'new' | 'indexed' | 'already', its row)]; LISTED (a list),
    when given, gets the release list's paths added.

    The whole set is staged first: every new route's text and index line, each checked by the rules check() holds a
    public route to (route_problems); one that fails stops the write before anything is written. Then the files
    (each whole or not at all, and never over a file there: one that came after the write looked is kept and stops
    it, publish), their index lines in the plan's order, and the release list, each written through a temporary file
    of the writer's own (waypoint_index.private_part: no file there already is opened or taken over), each read back
    through its name before and after it is given its name or moved into place, and every route file read back again
    before the first index line: a file of another writer found there is kept, gets no line and is not listed
    (waypoint_index.ForeignFile). The library and the release list are one writer's while it writes (the note "THE
    WRITERS' OWN FILES" in tools/waypoint_index.py): another writer there at the same time is caught, never prevented.
    A write cut off
    on the way (a full disk) leaves a state that check() refuses and that the next write of the same folder completes:
    a route file there without its index line is given its line ('indexed', when its bytes are the ones this write
    makes for it), and every route of the plan the release list lacks is listed, its 'already' routes too."""
    root = Path(root)
    names = names or Names(root)
    folder = root / LIBRARY
    todo, refused = named(plan(saved, names, root)['in'], root)
    if refused:
        raise ValueError('nothing written: %d route(s) cannot be named or titled by the rules:\n%s'
                         % (len(refused), '\n'.join(refused)))
    rows = waypoint_index.read(folder)
    ids = {r['id']: r['file'] for r in rows}
    staged, sim = [], list(rows)
    for item, what, title, name, row in todo:
        if what == 'already':
            continue
        text = route_text(title, item['frm'], item['to'], item['kept']).encode('ascii')
        row = staged_row(sim, name, title, item['frm'], item['to'], item['description'])
        problems = route_problems('%s/%s' % (LIBRARY, name), name, text, row, names, folder, ids)
        if len(waypoint_index.line_of(row).encode('ascii')) > waypoint_index.LINE_MAX:
            problems.append('%s: its index line is over %d bytes' % (name, waypoint_index.LINE_MAX))
        if what == 'new' and (folder / name).exists():
            problems.append('%s: a file of that name is in the library already' % name)
        if problems:
            raise ValueError('nothing written: the staged route of saved %s is refused:\n%s'
                             % (item['id'], '\n'.join(problems)))
        sim.append(row)
        staged.append((item, what, title, name, text, row))
    made = {}   # the file name of each staged route: the identity of the file it is (made here, or adopted)
    for item, what, title, name, text, row in staged:
        if what == 'new':
            try:
                made[name] = publish(folder / name, text)
            except FileExistsError:
                raise ValueError('%s/%s: a file of that name came into the library while this write ran: it is kept as '
                                 'it is, nothing is written over it, and no index line is given to it; the routes '
                                 'before it are written without their index lines, which the next write gives them'
                                 % (LIBRARY, name)) from None
        else:   # 'indexed': a route file a write cut off left, its bytes this write's (named)
            made[name] = waypoint_index.file_id(os.lstat(folder / name))
    # every route file read back before the first index line: one that is not the file staged for it (replaced, or
    # other bytes in it) gets no line, and nothing is listed
    changed = [str(folder / name) for _i, _w, _t, name, text, _r in staged
               if not waypoint_index.holds(folder / name, made[name], text)]
    if changed:
        raise waypoint_index.ForeignFile('nothing indexed or listed: a route file is not the one staged for it', changed)
    result = []
    for item, what, title, name, row in todo:
        if what == 'already':
            result.append((item['id'], 'already', row))
    for item, what, title, name, text, want in staged:
        row = waypoint_index.add(folder, name, title, item['frm'], item['to'], None, item['description'])
        if row['id'] != want['id']:
            raise ValueError('%s: the index gave it %s, the staged set %s: the index changed while it was written'
                             % (name, row['id'], want['id']))
        result.append((item['id'], what, row))
    order = {item['id']: n for n, (item, *_rest) in enumerate(todo)}
    result.sort(key=lambda x: order[x[0]])
    paths = ['%s/%s' % (LIBRARY, row['file']) for _sid, _what, row in result]
    if paths:
        import macro_library
        added = macro_library.list_release_files(root, paths, prefix='tests/macros/')
        if listed is not None:
            listed.extend(added)
    return result


def unindexed(folder, rows):
    """{bytes: file name} of FOLDER's public route files that no line of ROWS names: what a write cut off between a
    route's file and its index line leaves."""
    lined = {r['file'] for r in rows}
    out = {}
    for p in sorted(Path(folder).glob('*' + waypoint_index.EXT)):
        if p.name not in lined:
            raw = p.read_bytes()
            if PUBLIC_MARK.encode() in raw:
                out.setdefault(raw, p.name)
    return out


def named(items, root):
    """([(item, 'new' | 'indexed' | 'already', title, name, the library row it is already)], [why a route cannot go
    in]) for the plan's ITEMS against ROOT's library, each title and name chosen as write() would write them in that
    order ('indexed': its file is in the library, the bytes this write makes for it, without its index line); nothing
    is written."""
    folder = Path(root) / LIBRARY
    have = library_public(root)
    avoid = macro_words(root)
    rows = [dict(r) for r in waypoint_index.read(folder)]
    orphans = unindexed(folder, rows)
    titles = [dict(r) for r in rows]
    entries, refused = [], []
    for item in items:
        key = (item['title_new'], '\n'.join(item['kept']))
        if key in have:
            entries.append([item, 'already', None, None, have[key]])
            continue
        title = free_title(item['title_new'], titles)   # the titles in the plan's order: the alternatives' numbers
        titles.append({'title': title, 'file': ''})
        bad = [what for what, value in (('title', title), ('from', item['frm']), ('to', item['to']))
               if waypoint_index.field(what, value) != value]
        if bad:
            refused.append('%s %s: its %s over the index\'s length' % (item['id'], item['file'], ', '.join(bad)))
            continue
        have[key] = {'title': title, 'file': ''}
        mine = orphans.get(route_text(title, item['frm'], item['to'], item['kept']).encode('ascii'))
        if mine is not None:   # its file was written by a write cut off before its index line
            rows.append({'file': mine, 'title': title})
            entries.append([item, 'indexed', title, mine, None])
            continue
        entries.append([item, 'new', title, None, None])
    # the names: the plain titles before their alternatives (which take their name), and of each, the routes with the
    # fewest names to choose from first, so a route whose ends allow one name only is never left without it
    for alternatives in (False, True):
        group = [e for e in entries if e[1] == 'new' and bool(ALTERNATIVE.match(e[2])) == alternatives]
        group.sort(key=lambda e: len(name_stems(e[0]['frm'], e[0]['to'], waypoint_index.STEM_MAX)))
        for e in group:
            try:
                e[3] = free_name(folder, rows, e[2], e[0]['frm'], e[0]['to'], avoid)
            except ValueError as error:
                refused.append('%s %s: %s' % (e[0]['id'], e[0]['file'], error))
                e[1] = 'refused'
                continue
            rows.append({'file': e[3], 'title': e[2]})
    return [tuple(e) for e in entries if e[1] != 'refused'], refused


def route_problems(where, name, raw, row, names, folder, ids):
    """The refusals of one public route: the file NAME (shown as WHERE) of bytes RAW with its index line ROW, in the
    library FOLDER whose index has the files IDS {id: file}; [] when it keeps the rules. Its lines are the head this
    tool writes and the kept kinds only (EXTERIOR first, no INTERIOR), its title and ends are game place names, its
    name is its places' and its index line's description is the one generated from its points. A refusal names the
    line, never its words: what was planted stays out of the check's output."""
    out = []
    try:
        text = raw.decode('ascii')
    except UnicodeDecodeError:
        return ['%s: not plain ASCII' % where]
    if '\r' in text or not text.endswith('\n'):
        out.append('%s: its lines end with LF only, the last one too' % where)
    lines = text.split('\n')[:-1]
    if len(lines) < 8 or lines[0] != 'AWPOINT 1' or not lines[1].startswith('TITLE ') or lines[4] != DRAWN_BY \
            or lines[5] != PUBLIC_MARK:
        return out + ['%s: its head is not AWPOINT 1, TITLE, # from:, # to:, %s and the public route line'
                      % (where, DRAWN_BY)]
    body = lines[6:]
    if body[0] != 'EXTERIOR':
        out.append('%s line 7: the line after its head is not EXTERIOR' % where)
    for n, line in enumerate(body, 7):
        if INTERIOR_LINE.match(line):
            out.append('%s line %d: an INTERIOR line: a public route is outdoors only (a room\'s map name is none '
                       'checked against the game\'s)' % (where, n))
        elif not any(k.match(line) for k in KEEP):
            out.append('%s line %d: a line a public route does not hold (a comment, a note or words)' % (where, n))
    pts = points_of([l for l in body if POINT.match(l)])
    if not pts:
        return out + ['%s: no point' % where]
    title = lines[1][len('TITLE '):]
    ends = {}
    for line, which, pt in ((lines[2], 'from', pts[0]), (lines[3], 'to', pts[-1])):
        m = END_ROW.match(line)
        if not m or m.group('which') != which:
            out.append('%s: its %s row is not "# %s: PLACE (cell X,Y, global X Y)"' % (where, which, which))
            continue
        if line != end_row(which, m.group('name'), pt):
            out.append('%s: its %s row does not name the cell and place of its %s point' %
                       (where, which, 'first' if which == 'from' else 'last'))
        if not names.is_place(m.group('name')):
            out.append('%s: its %s row\'s place is not a place name of the game' % (where, which))
        ends[which] = m.group('name')
    if len(ends) < 2:
        return out
    m = ALTERNATIVE.match(title)
    if (m.group('base') if m else title) != base_title(ends['from'], ends['to']):
        out.append('%s: its title is not "%s" (or that with " (alternative N)")' %
                   (where, base_title(ends['from'], ends['to'])))
    if (row['title'], row['from'], row['to']) != (title, ends['from'], ends['to']):
        out.append('%s: its index line\'s title, From and To are not the file\'s' % where)
    if not name_keeps_rule(name, title):
        out.append('%s: its name is not FROM_to_TO of the words of its title\'s places within %d characters (an '
                   'alternative N\'s ending with _N, and only its)' % (where, waypoint_index.STEM_MAX))
    want = describe(names, pts)
    if row['description'] != want:
        out.append('%s: its index description is not the one generated from its points ("%s")' % (where, want))
    if row['replaces'] and not (Path(folder) / ids.get(row['replaces'], '-')).is_file():
        # an id is named; anything else the column holds is words planted there, never repeated
        out.append('%s: it replaces %s, which is no route of the library' % (where, row['replaces'])
                   if waypoint_index.ID.match(row['replaces']) else
                   '%s: its index line\'s replaces is no id (r001, r002 ...)' % where)
    words = PERSON_WORDS.search(text + '\n' + waypoint_index.line_of(row))
    if words:
        out.append('%s: the word "%s" (a person or a role) in its text' % (where, words.group(0)))
    return out


def check(root=ROOT, names=None, own=OWN_ROUTES):
    """The refusals of the library's public routes; [] when all keep the rules. A public route is every route file of
    the library that is not one of its OWN routes (and an own one that holds PUBLIC_MARK), so a file whose mark was
    taken out is checked all the same; each is held to route_problems() and has its index line, and each is in the
    release file list exactly once. The library's index holds its first line and route lines only: a comment line
    (which the index's reader passes over) is refused, by its number, and so is a second line of a route or of an id.
    A file in the library that is no route, its index
    or its README, and one beside the release file list named after it, is refused by its name (a temporary file a
    write killed on the way left; the release check refuses it as a file it does not list)."""
    root = Path(root)
    names = names or Names(root)
    folder = root / LIBRARY
    index = '%s/%s' % (LIBRARY, waypoint_index.INDEX)
    try:
        rows = waypoint_index.read(folder)
        lines = (folder / waypoint_index.INDEX).read_bytes().decode('ascii').split('\n')
    except (OSError, ValueError, UnicodeDecodeError) as error:
        return ['%s: not read: %s' % (index, error)]
    out = ['%s line %d: a comment line: the library\'s index holds its first line and route lines only' % (index, n)
           for n, line in enumerate(lines[1:], 2) if line.startswith('#')]
    # a route has one index line and an id one route: a second line of either is refused by its number (whichever of
    # the two holds what was planted), never read past as the reader of the index would keep one of them
    first_file, first_id = {}, {}
    for r in rows:
        if r['file'] in first_file:
            out.append('%s line %d: the file of line %d again: a route has one index line' %
                       (index, r['line'], first_file[r['file']]))
        if r['id'] in first_id:
            out.append('%s line %d: the id of line %d again: an id is one route\'s' %
                       (index, r['line'], first_id[r['id']]))
        first_file.setdefault(r['file'], r['line'])
        first_id.setdefault(r['id'], r['line'])
    by_file = {r['file']: r for r in rows}
    ids = {r['id']: r['file'] for r in rows}
    try:
        listed = json.loads((root / RELEASE_FILES).read_text(encoding='utf-8'))
        times = Counter(listed)
    except (OSError, ValueError) as error:
        out.append('%s: not read: %s' % (RELEASE_FILES, error))
        times = None
    for p in sorted(folder.glob('*' + waypoint_index.EXT)):
        raw = p.read_bytes()
        if p.name in own and PUBLIC_MARK.encode() not in raw:
            continue
        where = '%s/%s' % (LIBRARY, p.name)
        row = by_file.get(p.name)
        if row is None:
            out.append('%s: no line in the library index' % where)
        else:
            out += route_problems(where, p.name, raw, row, names, folder, ids)
        if times is not None and times[where] != 1:
            out.append('%s: listed %d times in %s, a public route is listed once' % (where, times[where], RELEASE_FILES))
    for r in rows:
        if not (folder / r['file']).is_file():
            out.append('%s line %d: %s is not in the library' % (index, r['line'], r['file']))
    # a file of neither kind is what a write killed on the way leaves (its temporary file): named, never taken away
    stray = [p for p in sorted(folder.iterdir()) if p.is_file() and p.name not in LIBRARY_FILES
             and not p.name.endswith(waypoint_index.EXT)]
    stray += [p for p in sorted((root / RELEASE_FILES).parent.glob('*release-files.json?*'))]
    out += ['%s: neither a route, the index nor the README of the library, nor the release file list (a temporary '
            'file a write left?): a write leaves it as it is' % p.relative_to(root).as_posix() for p in stray]
    return out


def plan_lines(result, root=ROOT):
    """The plan as plain text lines against the library of ROOT: IN rows (the saved id and file, the title and file name
    write() gives it, or that it is in the library already), the routes write() refuses, OUT rows, then the place
    names fixed."""
    todo, refused = named(result['in'], root)
    lines = ['# public routes plan: %d in, %d left out, %d that cannot be named (private: it holds the saved paths\' '
             'own titles, ends and words; never into the repository)' %
             (len(result['in']) - len(refused), len(result['out']), len(refused))]
    fixes = []
    for it, what, title, name, row in todo:
        extra = []
        if it['revision_of']:
            extra.append('a revision of %s, which stays in beside it' % it['revision_of'])
        if it['revised_by']:
            extra.append('revised by %s (not a checked copy), both in' % it['revised_by'])
        if what == 'already':
            title, name = row['title'], row['file']
            extra.append('in the library already as %s' % row.get('id', ''))
        if what == 'indexed':
            extra.append('its file is in the library without its index line (a write cut off): its line is added')
        lines.append('IN\t%s\t%s\t%s\t%s\t%d points\t%s%s' % (it['id'], it['file'], name, title, it['points'],
                                                              it['description'],
                                                              ('\t' + '; '.join(extra)) if extra else ''))
    lines += ['REFUSED\t' + r for r in refused]
    for it in result['in']:
        for which in ('from', 'to'):
            typed, name, how = it['ends'][which]
            if typed != name:
                fixes.append('FIX\t%s\t%s\t"%s" -> "%s"\t%s' % (it['id'], which, typed, name, how))
    for it in result['out']:
        lines.append('OUT\t%s\t%s\t%s' % (it['id'], it['file'], it['why']))
    return lines + fixes


# the refusal of --out: a plan holds the saved paths' own titles, ends and words, and no file this tool could write
# is sure to stay out of the checkout while it writes (a folder on the way can be moved into it), so it writes none
OUT_REFUSED = ('--out is refused: the plan holds the saved paths\' own titles, ends and words, and is printed only; '
               'omit --out to print it, and to keep it, put it in a private place of your own, outside the checkout')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0], formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument('command', choices=('plan', 'write', 'check'))
    ap.add_argument('saved', nargs='?', help='the saved folder (the Map inbox\'s saved/)')
    ap.add_argument('--root', default=str(ROOT), help='the checkout (default: this one)')
    ap.add_argument('--out', help='refused: plan prints its list only (omit --out, and to keep it, put it in a private '
                                  'place of your own, outside the checkout)')
    a = ap.parse_args(argv)
    if a.out is not None:
        ap.error(OUT_REFUSED)   # before anything is read or written, whatever the command
    root = Path(a.root)
    if a.command == 'check':
        problems = check(root)
        print('\n'.join(problems) if problems else 'public routes: every one keeps its rules')
        return 1 if problems else 0
    if not a.saved:
        ap.error('%s needs the saved folder' % a.command)
    names = Names(root)
    if a.command == 'plan':
        print('\n'.join(plan_lines(plan(a.saved, names, root), root)))
        return 0
    listed = []
    done = write(a.saved, root, names, listed)
    count = Counter(what for _sid, what, _row in done)
    for sid, what, row in done:
        print('%s\t%s\t%s\t%s' % (sid, what, row['id'], row['file']))
    print('public routes: %d written, %d given the index line their file lacked, %d in the library already; %d listed '
          'in %s; next: python3 tools/macro_library.py index write'
          % (count['new'], count['indexed'], count['already'], len(listed), RELEASE_FILES))
    problems = check(root, names)
    if problems:
        print('\n'.join(problems))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
