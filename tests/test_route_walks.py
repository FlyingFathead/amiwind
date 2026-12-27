# SPDX-License-Identifier: GPL-3.0-only
"""The saved routes from drawn to verified (tools/route_walks.py): one walk session for every route that no other line
replaces, with its start (a kept save at its first point, else its town's map and the setup step dbg tp) and the list
to launch them from; the walks of finished runs read back into walk records (passed, failed at point N, or intervened
when something stood in for the player between the walk's start line and its done line, the setup before it never
counted); and the finishing records beside the inbox items, written and kept up to date by the tools, so a checked
route is never left waiting on the Map's list and a passed walk turns it verified. Synthetic routes, runs and inboxes
in temporary folders only, never the game's."""
import contextlib
import datetime
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'src', ROOT / 'tools'):
    sys.path.insert(0, str(p))
import awpoint  # noqa: E402
import map_serve as ms  # noqa: E402
import route_checks as rc  # noqa: E402
import route_walks as rw  # noqa: E402
import toolkit_serve  # noqa: E402
import waypoint_index  # noqa: E402
import waypoint_presets as wp  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
BALMORA = [(-20000, -14000, 200), (-19000, -14000, 210), (-18000, -14000, 220)]   # cell -3,-2: Balmora's
WILDS = [(40000, 40000, 900), (41000, 40000, 950)]                                # cell 4,4: no town's
PLACE = ('map balmora, Exterior, cell -3,-2 (West Gash Region / Balmora), local 10 20 30, global -18000 -14000 220, '
         'facing N 000 P:0')


DOCK = 'dock ref 9 ex_t_dock_01'


def start_map(folder, version=8, name='map'):
    """A synthetic game map in FOLDER/NAME (tools/game_map.py make's layout, made by its VERSION: from 8 on it reads
    the walking surfaces from the collision): Balmora's cell -3,-2 of land at 200 (its first column of points one unit
    higher), its water at -50, no other land; a dock walked on at 700 over the point -20000 -14000."""
    import struct
    m = folder / name
    root = m / 'maps' / 'x'
    (root / 'heights').mkdir(parents=True)
    (m / 'index.json').write_text(json.dumps(dict({'id': 'mapx', 'root': 'maps/x', 'sea_level': 0.0, 'layers': {
        'heights': 'heights/{x}_{y}.f32', 'names': 'names.json', 'objects': 'objects.json'}},
        **({'tool_version': version} if version else {}))), encoding='utf-8')
    heights = [201.0 if i == 0 else 200.0 for j in range(65) for i in range(65)]
    (root / 'heights' / '-3_-2.f32').write_bytes(struct.pack('<4225f', *heights))
    (root / 'names.json').write_text(json.dumps({'format': 'x', 'regions': [], 'cells': [
        {'cell': [-3, -2], 'name': 'Balmora', 'region': '', 'water': -50.0}]}), encoding='utf-8')
    dock = ['dock', 'ex_t_dock_01', -3, -2, 720, [-20100, -14100, -19900, -14100, -19900, -13900, -20100, -13900], 9,
            600, None, None, [-20100, -14100, 100, 2, 2, 700, 700, 700, 700]]
    (root / 'objects.json').write_text(json.dumps({'format': rc.map_paths.OBJECTS_FORMAT, 'objects': [dock]}),
                                       encoding='utf-8')
    return m


def awpoint_text(title, points, find=None, interior=None):
    lines = ['AWPOINT 1', 'TITLE ' + title, '# from: here', '# to: there', '# drawn by: the maintainer',
             'INTERIOR "%s"' % interior if interior else 'EXTERIOR', 'FOLLOWGROUND on']
    lines += ['%d %d %d' % p for p in points]
    return '\n'.join(lines + ([find] if find else [])) + '\n'


def start_line(stem, raw, first=1, last=None, total=None, rest=''):
    total = total or last
    return ('goto: route "R": %d points from waypoints/%s.awpoint: points %d to %d of its %d%s (the open world), by '
            'run, path, each walked from where the last one ended, 16 read at a time; followground on (the default); '
            'file %d bytes, fnv1a %08x' % (abs(last - first) + 1, stem, first, last, total, rest, len(raw),
                                           awpoint.fnv1a(raw)))


def done_line(stem, first, last, outcome='reached', kind='waypoint-assisted', detail='point -1 -2 -3 (walked 40 '
              'units in 1 s)', lane=''):
    tail = '' if outcome == 'reached' else ', from %d or resume walks on from there' % last
    return ('goto: done: %s: %s; at %s; %s; route local, waypoint %s, points %d to %d%s%s' % (
        outcome if outcome == 'reached' else 'failed: blocked', detail, PLACE, kind, stem, first, last, tail, lane))


class Folder(unittest.TestCase):
    """A saved/ folder of an inbox: r001 (replaced by r002) and r002 in Balmora, r003 in the wilds, r004 in a room,
    r005 a file the game refuses, r006 a missing file."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.inbox = self.dir / 'inbox'
        self.saved = self.inbox / 'saved'
        self.saved.mkdir(parents=True)
        self.files = {'r001': ('into_town.awpoint', awpoint_text('Into town', BALMORA[:2]), ''),
                      'r002': ('into_town_2.awpoint', awpoint_text('Into town (checked)', BALMORA), 'r001'),
                      'r003': ('the_wilds.awpoint', awpoint_text('The wilds', WILDS), ''),
                      'r004': ('a_room.awpoint', awpoint_text('A room', [(1, 2, 3), (4, 5, 6)], interior='r1'), ''),
                      'r005': ('broken.awpoint', 'AWPOINT 1\nEXTERIOR\n1 2\n', ''),
                      'r006': ('gone.awpoint', None, '')}
        for rid, (name, text, replaces) in self.files.items():
            if text is not None:
                (self.saved / name).write_text(text, encoding='ascii', newline='\n')
            else:
                (self.saved / name).write_text(awpoint_text('Gone', WILDS), encoding='ascii', newline='\n')
            waypoint_index.add(self.saved, name, name[:-len('.awpoint')].replace('_', ' '), None, None, replaces)
        (self.saved / 'gone.awpoint').rename(self.dir / 'gone.awpoint')    # its line stands, its file does not
        self.out = self.dir / 'batch'

    def tearDown(self):
        self.tmp.cleanup()

    def raw(self, rid):
        return (self.saved / self.files[rid][0]).read_bytes()


class Batch(Folder):
    def test_a_session_for_every_current_route_and_the_refused_named(self):
        rows, refused = rw.batch(self.saved, self.out, ROOT, saves=[], stamp='2026-12-26 12:00 UTC')
        self.assertEqual([r['id'] for r in rows], ['r002', 'r003'])           # r001 is replaced by r002: no session
        self.assertEqual([(i, f) for i, f, _ in refused], [('r004', 'a_room.awpoint'), ('r005', 'broken.awpoint'),
                                                           ('r006', 'gone.awpoint')])
        self.assertIn('in a room', refused[0][2])
        self.assertIn('refused as the game reads it: line 3', refused[1][2])
        self.assertIn('not read', refused[2][2])
        town, wilds = rows
        self.assertEqual((town['start'], town['place'], town['harness']),
                         ('map balmora', '-20000 -14000 264', '--script r002_into_town_2.session --map balmora'))
        self.assertEqual((wilds['start'], wilds['place']), ('map seyda', '40000 40000 964'))
        self.assertIn('no town map holds cell 4,4', wilds['why'])
        steps = (self.out / town['session']).read_text(encoding='ascii').split('\n')
        self.assertTrue(steps[0].startswith('# route r002: "into town 2", from ? to ?; 3 points, 2000 units; start '
                                            'map balmora (the town map balmora holds cell -3,-2)'))
        self.assertIn('generated by tools/route_walks.py batch (route r002 of index.txt)', steps[1])
        self.assertIn('then dbg tp -20000 -14000 264 to the route\'s start: a setup step, not part of the walk',
                      '\n'.join(steps))
        cmds = [s for s in steps if s.startswith(('cmd ', 'waitfor ', 'until ', 'awpoint ', 'saw ')) or s == 'mark']
        self.assertEqual(cmds, ['awpoint waypoints/into_town_2 %d' % (len(self.raw('r002').split(b'\n')) - 1),
                                'until loaded 180', 'cmd dbg tp -20000 -14000 264', 'until loaded 120',
                                'cmd dbg writemap on into_town_2', 'mark', 'cmd dbg goto waypoint into_town_2 run path',
                                'saw 1800 goto: done', 'cmd dbg writemap off'])
        listed = (self.out / rw.BATCH).read_text(encoding='ascii').split('\n')
        self.assertEqual(listed[0], '%s: written by tools/route_walks.py batch at 2026-12-26 12:00 UTC from %s, '
                                    'never by hand' % (rw.BATCH_HEADER, self.saved))
        self.assertIn('# refused: r005 broken.awpoint: refused as the game reads it: line 3', '\n'.join(listed))
        body = [l.split('\t') for l in listed if l.startswith('r0')]
        self.assertEqual([len(b) for b in body], [len(rw.BATCH_COLUMNS)] * 2)
        self.assertEqual(body[0][:8], ['r002', 'into_town_2.awpoint', 'r002_into_town_2.session', 'map balmora',
                                       '-20000 -14000 264', '3', '2000', '5'])         # 2000 units at 393.6 a second
        self.assertEqual(sorted(p.name for p in self.out.iterdir()),
                         sorted([rw.BATCH, 'r002_into_town_2.session', 'r003_the_wilds.session']))
        self.assertEqual(rw.main(['batch', str(self.saved), '--out', str(self.dir / 'b2')]), 1)   # refused: exit 1

    def test_assist_declares_the_debug_help_and_sets_it_up_before_the_walk(self):
        """ROUTE-WALK-DEBUG-ASSIST-77: --assist writes the declared debug help into every session: one line in its
        head, its setup steps after the start and before the walk's start line (never part of the walk), and the
        list says so; without it nothing of it is written."""
        rows, _ = rw.batch(self.saved, self.out, ROOT, saves=[], stamp='2026-12-26 12:00 UTC', assist=True)
        steps = (self.out / rows[0]['session']).read_text(encoding='ascii').split('\n')
        head = steps[:steps.index(next(s for s in steps if s and not s.startswith('#')))]
        self.assertIn(wp.assist_head(), head)
        self.assertEqual(wp.assist_head(), '# walked with debug help: god mode, every attribute and skill 100, '
                                           'fightallhostiles on, smite on: it verifies the path, never the play')
        self.assertEqual(wp.declared_help(steps), 'god mode, every attribute and skill 100, fightallhostiles on, '
                                                  'smite on')
        cmds = [s for s in steps if s.startswith(('cmd ', 'wait', 'until ', 'awpoint ', 'saw ')) or s == 'mark']
        self.assertEqual(cmds, ['awpoint waypoints/into_town_2 %d' % (len(self.raw('r002').split(b'\n')) - 1),
                                'until loaded 180', 'cmd dbg tp -20000 -14000 264', 'until loaded 120',
                                'cmd dbg god on', 'wait 1', 'cmd dbg maxstats', 'wait 1',
                                'cmd dbg fightallhostiles on', 'wait 1', 'cmd dbg smite on', 'wait 1',
                                'cmd dbg writemap on into_town_2', 'mark', 'cmd dbg goto waypoint into_town_2 run path',
                                'saw 1800 goto: done', 'cmd dbg writemap off'])
        self.assertEqual(rw.session_why(steps, 'into_town_2'), [])          # the setup never counts as intervening
        self.assertEqual(rw.session_help(steps, 'into_town_2'), wp.declared_help(steps))
        listed = (self.out / rw.BATCH).read_text(encoding='ascii')
        self.assertIn('# debug help: every session declares it in its head and sets it up before its walk (god mode, '
                      'every attribute and skill 100, fightallhostiles on, smite on): a walk with it verifies the path, '
                      'never the play\n', listed)
        # without --assist: no help in the sessions, the list says none
        rows, _ = rw.batch(self.saved, self.dir / 'plain', ROOT, saves=[])
        plain = (self.dir / 'plain' / rows[0]['session']).read_text(encoding='ascii')
        self.assertNotIn('debug help', plain)
        self.assertNotIn('dbg god', plain)
        self.assertIn('\n# debug help: none (--assist', (self.dir / 'plain' / rw.BATCH).read_text(encoding='ascii'))
        # the command line, and a try of one file
        self.assertEqual(rw.main(['batch', str(self.saved), '--out', str(self.dir / 'b3'), '--assist']), 1)
        self.assertIn(wp.assist_head(), (self.dir / 'b3' / rows[0]['session']).read_text(encoding='ascii'))
        out = self.dir / 'try.session'
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(wp.main(['--root', str(ROOT), 'try', str(self.saved / 'into_town_2.awpoint'), '--start',
                                      'map balmora', '--assist', '--out', str(out)]), 0)
        tried = out.read_text(encoding='ascii').split('\n')
        self.assertEqual(tried[0], wp.assist_head())
        self.assertLess(tried.index('cmd dbg smite on'), tried.index('cmd dbg goto waypoint into_town_2 run path'))

    def test_a_kept_save_at_the_first_point_starts_it(self):
        save = {'entry': 'quests/x', 'save': 'at_town', 'start': 'save file at_town from quests/x', 'place': PLACE,
                'global': (-20100, -14100, 200)}
        kept = self.dir / 'saves'
        (kept / 'files').mkdir(parents=True)
        (kept / 'files' / 'at_town.aws').write_bytes(b'a save')
        rows, _ = rw.batch(self.saved, self.out, ROOT, given={'quests/x': str(kept)}, saves=[save])
        self.assertEqual((rows[0]['start'], rows[0]['place'], rows[0]['harness']),
                         ('save file at_town from quests/x', '-', '--script r002_into_town_2.session --saves-in %s'
                          % kept))
        text = (self.out / rows[0]['session']).read_text(encoding='ascii')
        self.assertNotIn('dbg tp', text)                     # it stands there: no setup step
        self.assertIn('\ncmd dbg loadgame file at_town\n', text)
        self.assertIn('the save at_town stands 141 units from the first point', rows[0]['why'])
        # without its saves folder: the map and the place step, and the save it could start from named
        rows, _ = rw.batch(self.saved, self.out, ROOT, saves=[save])
        self.assertEqual(rows[0]['start'], 'map balmora')
        self.assertIn('--saves quests/x=DIR starts from it', rows[0]['why'])
        far = dict(save, **{'global': (0, 0, 0)})
        rows, _ = rw.batch(self.saved, self.out, ROOT, given={'quests/x': '/s'}, saves=[far])
        self.assertEqual(rows[0]['start'], 'map balmora')
        self.assertIn('the nearest kept save, at_town (quests/x), is', rows[0]['why'])

    def test_the_kept_saves_from_the_library_and_its_tries(self):
        root = self.dir / 'root'
        lib = root / 'tests' / 'macros' / 'quests'
        lib.mkdir(parents=True)
        (lib / 'x.awdbg').write_text('#% saves: at_town\ndbg savegame file at_town\n', encoding='latin-1')
        (lib / 'y.awdbg').write_text('#% saves: indoors\n', encoding='latin-1')
        rows = [{'entry': 'quests/x', 'result': 'PASS', 'version': 'v0.0.77-dev1', 'date': '2026-12-25', 'time': '1',
                 'place': 'map seyda, Exterior, cell -2,-9 (r), local 1 2 3, global -10 -20 30, facing N'},
                {'entry': 'quests/x', 'result': 'PASS', 'version': 'v0.0.77-dev2', 'date': '2026-12-26', 'time': '1',
                 'place': PLACE},
                {'entry': 'quests/x', 'result': 'FAILED', 'version': 'v0.0.77-dev3', 'date': '2026-12-27',
                 'time': '1', 'place': 'map seyda, Exterior, cell 0,0 (r), local 1 2 3, global 1 2 3, facing N'},
                {'entry': 'quests/y', 'result': 'PASS', 'version': 'v0.0.77-dev2', 'date': '2026-12-26', 'time': '1',
                 'place': 'map r1, Interior, cell "a room", local 1 2 3, facing N'}]
        got = rw.kept_saves(root, rows)
        self.assertEqual(got, [{'entry': 'quests/x', 'save': 'at_town', 'start': 'save file at_town from quests/x',
                                'place': PLACE, 'global': (-18000, -14000, 220)}])   # the newest PASS; no room

    def test_the_wait_follows_the_length_and_verified_routes_are_skipped(self):
        long = [(-20000 + 100000 * (k % 2), -14000, 200) for k in range(10)]    # 900000 units
        (self.saved / 'into_town_2.awpoint').write_text(awpoint_text('Long', long), encoding='ascii', newline='\n')
        rows, _ = rw.batch(self.saved, self.out, ROOT, saves=[])
        self.assertEqual((rows[0]['expected'], rows[0]['timeout']), (2287, 9147))   # 900000 / 393.6, 4 times it
        rows, _ = rw.batch(self.saved, self.out, ROOT, how='walk', saves=[])
        self.assertEqual(rows[0]['expected'], 4797)                                 # at 187.6 a second
        self.assertIn('goto waypoint into_town_2 walk path', (self.out / rows[0]['session']).read_text())
        (self.saved / 'walks.txt').write_text(rc.WALKS_HEADER_V1 + '\nr002\tpassed\tv1\trun\t2026-12-26 10:00 UTC\n',
                                              encoding='utf-8')
        rows, _ = rw.batch(self.saved, self.out, ROOT, skip_verified=True, saves=[])
        self.assertEqual([r['id'] for r in rows], ['r003'])
        self.assertIn('# skipped, verified already: r002', (self.out / rw.BATCH).read_text(encoding='ascii'))

    def test_each_start_is_checked_on_the_map_before_its_walk(self):
        """With a map, a route whose start puts the player under the deck its first point is walked on gets no
        session: refused with both heights. A synthetic map: the land at 200 in Balmora's cell, a dock at 700 over
        r002's first point."""
        game_map = start_map(self.dir)
        ground = (rc.map_objects(game_map), rc.MapGround(game_map))
        rows, refused = rw.batch(self.saved, self.out, ROOT, saves=[], ground=ground, map_name='mapx')
        self.assertEqual([r['id'] for r in rows], ['r003'])
        why = dict((i, w) for i, _, w in refused)['r002']
        self.assertEqual(why, 'start check: the start lands on the land at Z 200 (dbg tp to Z 264), 500 under the '
                              'first point\'s surface, %s at Z 700: more than a step (34)' % DOCK)
        listed = (self.out / rw.BATCH).read_text(encoding='ascii')
        self.assertIn('# refused: r002 into_town_2.awpoint: start check: ', listed)
        self.assertIn('# start check: each start against the surface its first point is walked on, on the map mapx',
                      listed)
        steps = (self.out / rows[0]['session']).read_text(encoding='ascii').split('\n')
        self.assertTrue(steps[1].startswith('# start check: the start lands on the water at Z 0'), steps[1])
        rows, refused = rw.batch(self.saved, self.out, ROOT, saves=[])          # without a map: not made
        self.assertEqual([r['id'] for r in rows], ['r002', 'r003'])
        self.assertIn('# start check: not made (no --map)', (self.out / rw.BATCH).read_text(encoding='ascii'))

    def test_the_deck_line_carries_its_z_and_the_start_passes_through_it(self):
        """The route as drawn (its first point at the land under the dock) is refused; its marked copy keeps every
        point line byte for byte and adds '# deck: ... z 700', and through that line its start passes: the setup's
        dbg tp goes 64 over the deck's Z, never the drawn one."""
        game_map = start_map(self.dir)
        drawn = self.saved / 'into_town_2.awpoint'
        before = drawn.read_bytes()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(rw.main(['start', str(drawn), '--map', str(game_map)]), 1)
        self.assertIn('into_town_2.awpoint: start REFUSED: the start lands on the land at Z 200', out.getvalue())
        copy = self.dir / 'into_town_deck.awpoint'
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(rw.main(['decks', str(drawn), '--out', str(copy), '--map', str(game_map)]), 0)
        self.assertIn('point 1: Z 200 as drawn, walked at Z 700 on %s' % DOCK, out.getvalue())
        self.assertIn('the copy\'s point 1: Z 200 as drawn, written at Z 700, the walking surface measured under it on '
                      '%s' % DOCK, out.getvalue())
        self.assertEqual(drawn.read_bytes(), before)                             # the file as drawn, never changed
        text = copy.read_text(encoding='ascii')
        # the walked copy: the point on the measured deck walked at its height, X and Y as drawn, the drawn Z beside it
        self.assertIn('\n-20000 -14000 700\n# deck: %s z 700\n# drawn z 200\n-19000 -14000 210\n' % DOCK, text)
        self.assertIn('# decks: 1 point walked on a deck: its walking surface\'s Z in the \'# deck:\' line (map mapx)\n',
                      text)
        self.assertIn('# heights: 1 point at the Z of the walking surface measured under it (map mapx)\n', text)
        new_lines = [l for l in text.split('\n') if not l.startswith(('# deck: ', '# decks: ', '# heights: ',
                                                                     '# drawn z '))]
        old_lines = before.decode('ascii').split('\n')
        self.assertEqual(len(new_lines), len(old_lines))
        for new, old in zip(new_lines, old_lines):                           # every other line byte for byte, but
            if new != old:                                                    # the Z of the point on the deck
                self.assertEqual((new.split()[:2], old.split()[:2], new.split()[2]), (old.split()[:2],
                                                                                      new.split()[:2], '700'))
        got, was = awpoint.read(text.encode('ascii')).points, awpoint.read(before).points
        self.assertEqual([tuple(p[:2]) for p in got], [tuple(p[:2]) for p in was])
        self.assertEqual([p[2] for p in got], [700] + [p[2] for p in was[1:]])  # as the game reads it
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(rw.main(['start', str(copy), '--map', str(game_map)]), 0)
            self.assertEqual(rw.main(['decks', str(drawn), '--out', str(copy), '--map', str(game_map)]), 2)  # exists
        self.assertIn('start ok: the start lands on %s at Z 700 (dbg tp to Z 764)' % DOCK, out.getvalue())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(rw.main(['start', str(drawn), '--map', str(self.dir / 'nomap')]), 2)
        # the batch over the marked file: no refusal, the tp 64 over the deck
        drawn.write_text(text, encoding='ascii', newline='\n')
        ground = (rc.map_objects(game_map), rc.MapGround(game_map))
        rows, refused = rw.batch(self.saved, self.out, ROOT, saves=[], ground=ground, map_name='mapx')
        self.assertEqual([r['id'] for r in rows], ['r002', 'r003'])
        self.assertNotIn('r002', [i for i, _, _ in refused])
        self.assertEqual(rows[0]['place'], '-20000 -14000 764')
        steps = (self.out / rows[0]['session']).read_text(encoding='ascii')
        self.assertIn('-20000 -14000 764', steps)
        self.assertIn('# start check: the start lands on %s at Z 700' % DOCK, steps)

    def test_a_map_that_has_not_read_the_walking_surfaces_is_refused(self):
        """A map made before tools/game_map.py read the decks' walking surfaces from their collision (version 8) has no
        height for a point on a deck: start, decks and batch refuse it, naming the map and its version, and write
        nothing (the code before took the deck's top)."""
        drawn = self.saved / 'into_town_2.awpoint'
        for version, words in ((2, 'version 2'), (None, 'version unknown')):
            game_map = start_map(self.dir, version, 'map%s' % version)
            copy = self.dir / ('copy%s.awpoint' % version)
            for argv in (['start', str(drawn)], ['decks', str(drawn), '--out', str(copy)],
                         ['batch', str(self.saved), '--out', str(self.out)]):
                err = io.StringIO()
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                    self.assertEqual(rw.main(argv + ['--map', str(game_map)]), 2, argv)
                self.assertIn('the map mapx was made by tools/game_map.py %s: ' % words, err.getvalue())
                self.assertIn('make the map again', err.getvalue())
            self.assertFalse(copy.exists())
            self.assertFalse((self.out / rw.BATCH).exists())
        # a point on a deck that map has not read: said UNMEASURED, its line and mark left as they are, exit 1
        game_map = start_map(self.dir, 8, 'map8')
        objects = json.loads((game_map / 'maps' / 'x' / 'objects.json').read_text(encoding='utf-8'))
        objects['objects'][0][10] = None
        (game_map / 'maps' / 'x' / 'objects.json').write_text(json.dumps(objects), encoding='utf-8')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(rw.main(['decks', str(drawn), '--out', str(self.dir / 'c8.awpoint'), '--map',
                                      str(game_map)]), 1)
        self.assertIn('point 1: Z 200 as drawn, UNMEASURED: on %s, whose walking surface the map has not read' % DOCK,
                      out.getvalue())
        self.assertIn('0 deck mark(s) put, changed or taken off, 1 unmeasured', out.getvalue())
        self.assertFalse((self.dir / 'c8.awpoint').exists())                   # nothing to write: no copy

    def test_the_points_on_a_bridge_become_one_straight_leg_on_its_deck(self):
        """decks writes a route's points on a bridge as one straight leg along its deck, at the deck's height, from
        where the route comes onto it to where it leaves it; the walk then names a stop there as a failure at that
        bridge. A synthetic bridge 1024 long at 640 over the land at 200, in Balmora's cell."""
        game_map = start_map(self.dir)
        objects = json.loads((game_map / 'maps' / 'x' / 'objects.json').read_text(encoding='utf-8'))
        bridge = ['bridge', 'ex_t_bridge_07', -3, -2, 700, [-19008, -13952, -17984, -13952, -17984, -13888, -19008,
                                                            -13888], 77, 560, None, None,
                  [-19008, -13952, 32, 32, 2] + [640 + i for _ in range(2) for i in range(32)]]
        objects['objects'].append(bridge)
        (game_map / 'maps' / 'x' / 'objects.json').write_text(json.dumps(objects), encoding='utf-8')
        drawn = self.dir / 'across.awpoint'
        drawn.write_text(awpoint_text('Across', [(-19400, -13920, 200), (-18700, -13920, 200), (-18300, -13920, 200),
                                                 (-17600, -13920, 200)]), encoding='ascii', newline='\n')
        copy = self.dir / 'across_walked.awpoint'
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(rw.main(['decks', str(drawn), '--out', str(copy), '--map', str(game_map)]), 0)
        name = 'bridge ref 77 ex_t_bridge_07'
        self.assertIn('points 2-3 on %s: walked as one straight leg on its deck, Z 641 to 671, from -18976 -13920 641 '
                      'to -18016 -13920 671' % name, out.getvalue())
        self.assertIn('1 of 1 bridge stretch(es) walked as one straight leg', out.getvalue())
        walked = copy.read_text(encoding='ascii')
        pts = awpoint.read(walked.encode('ascii')).points
        self.assertEqual([tuple(p) for p in pts], [(-19400, -13920, 200), (-18976, -13920, 641),
                                                  (-18016, -13920, 671), (-17600, -13920, 200)])   # on its deck
        self.assertIn('# bridge: %s; drawn points 2-3 walked as one straight leg on its deck' % name, walked)
        self.assertEqual(rc.map_paths.bridge_stop(walked, 3), 'at the bridge %s: stopped on its deck (its straight '
                                                              'leg, points 2-3)' % name)

    def test_the_map_s_land_and_water_read_without_numpy(self):
        g = rc.MapGround(start_map(self.dir))
        self.assertAlmostEqual(g.land(-20000, -14000), 200.0, places=3)
        self.assertAlmostEqual(g.land(-24576 + 64, -16384 + 64), 200.0 + 0.5, places=3)  # bilinear, the slope's half
        self.assertIsNone(g.land(40000, 40000))
        self.assertEqual((g.water(-20000, -14000), g.water(40000, 40000)), (-50.0, 0.0))  # the cell's, else the sea
        with self.assertRaises(ValueError):
            rc.MapGround(self.dir / 'nomap')

    def test_the_towns_of_the_tree(self):
        towns = dict(rw.town_maps(ROOT))
        self.assertEqual((towns['seyda'], towns['balmora']), ((-3, -11, 1, -7), (-4, -3, -1, 0)))
        self.assertEqual(rw.town_map(rw.town_maps(ROOT), -10198, -71534), 'seyda')
        self.assertIsNone(rw.town_map(rw.town_maps(ROOT), 108108, -61871))


class Run:
    """A finished run folder: its console log, its session (script.txt) and its SESSION-REPORT.json."""

    @staticmethod
    def make(folder, lines, script=None, image='/vol/build/2026_12_26_v0.0.77-dev2_full-v0.0.77-dev2_67e0a78/image'):
        folder = Path(folder)
        (folder / 'logs').mkdir(parents=True)
        (folder / 'logs' / 'console.log').write_text('\n'.join(lines) + '\n', encoding='latin-1')
        if script is not None:
            (folder / 'script.txt').write_text('\n'.join(script) + '\n', encoding='latin-1')
        if image:
            (folder / 'SESSION-REPORT.json').write_text(json.dumps({'image': image}), encoding='utf-8')
        at = datetime.datetime(2026, 12, 26, 12, 0, tzinfo=datetime.timezone.utc).timestamp()
        os.utime(folder / 'logs' / 'console.log', (at, at))
        return folder


SETUP = ['Debug teleport: the point at -20000 -14000 (map balmora); placed at 1 2 3 instead.',
         ']dbg tp -20000 -14000 264']
SESSION = ['# a try', 'awpoint waypoints/into_town_2 2', 'AWPOINT 1', 'cmd dbg tp 1 2 3', 'until loaded 180',
           'cmd dbg tp -20000 -14000 264', 'until loaded 120', 'cmd dbg writemap on into_town_2',
           'cmd dbg goto waypoint into_town_2 run path', 'saw 1800 goto: done',
           'cmd dbg writemap off', 'cmd dbg tp 5 6 7']


class Walked(Folder):
    def walk(self, *extra, kind='waypoint-assisted', script=SESSION, lane='', name='run-1', outcome='reached'):
        raw = self.raw('r002')
        lines = SETUP + [start_line('into_town_2', raw, 1, 3)] + list(extra) + [
            done_line('into_town_2', 1, 3, outcome, kind, lane=lane)]
        return Run.make(self.dir / name, lines, script)

    def records(self, *runs, build=None):
        return rw.walk_records(self.saved, runs, build)

    def test_a_walk_of_its_own_passes_and_the_setup_tp_never_counts(self):
        records, notes = self.records(self.walk())
        self.assertEqual(notes, [])
        raw = self.raw('r002')
        self.assertEqual(records, [{'id': 'r002', 'result': 'passed', 'build': 'v0.0.77-dev2 67e0a78', 'run': 'run-1',
                                    'utc': '2026-12-26 12:00 UTC', 'file': 'into_town_2.awpoint', 'bytes': len(raw),
                                    'fnv1a': '%08x' % awpoint.fnv1a(raw), 'point': None, 'place': PLACE,
                                    'why': '-'}])
        records, _ = self.records(self.walk(kind='full gameplay', name='run-2'))
        self.assertEqual(records[0]['result'], 'passed')

    def test_a_teleport_inside_the_walk_makes_it_intervened(self):
        cases = {'teleport-assisted': dict(kind='teleport-assisted'),
                 'debug-assisted': dict(kind='debug-assisted (dbg levitate)'),
                 'assisted lane': dict(lane=', in the assisted lane (dbg lane: the teleport where the walk or flight '
                                            'stops)'),
                 'a teleport inside the walk': dict(),
                 'the step "dbg tp 9 9 9" inside the walk (teleport)': dict(),
                 'the session step "dbg tp 4 4 4" ran during the walk (teleport)': dict()}
        extra = {'a teleport inside the walk': ['Debug teleport: x at 1 2 (map balmora); placed at 1 2 3 instead.'],
                 'the step "dbg tp 9 9 9" inside the walk (teleport)': [']dbg tp 9 9 9']}
        for k, (why, args) in enumerate(cases.items()):
            script = SESSION
            if why.startswith('the session step'):
                script = SESSION[:9] + ['cmd dbg tp 4 4 4'] + SESSION[9:]
            run = self.walk(*extra.get(why, []), script=script, name='run-%d' % k, **args)
            records, _ = self.records(run)
            self.assertEqual(records[0]['result'], 'intervened', why)
            self.assertIn(why, records[0]['why'])
        # a STUCK that took the teleport says so in the done line's detail
        raw = self.raw('r002')
        line = done_line('into_town_2', 1, 3, detail='point 1 2 3 (walked 9 units in 1 s), after a STUCK (dbg '
                                                     'stucktest)')
        run = Run.make(self.dir / 'stuck', [start_line('into_town_2', raw, 1, 3), line], SESSION)
        self.assertEqual(self.records(run)[0][0]['why'], 'a STUCK took the teleport')

    def test_a_failed_walk_names_its_point_and_place_and_odd_runs_are_said(self):
        run = self.walk(outcome='failed')
        records, _ = self.records(run)
        self.assertEqual((records[0]['result'], records[0]['point'], records[0]['place']), ('failed', 3, PLACE))
        self.assertTrue(records[0]['why'].startswith('failed: blocked: point -1 -2 -3'))
        raw = self.raw('r002')
        reverse = Run.make(self.dir / 'back', [start_line('into_town_2', raw, 3, 1, 3, ', reverse'),
                                               done_line('into_town_2', 3, 1)])
        other = Run.make(self.dir / 'other', [start_line('elsewhere', raw, 1, 3), done_line('elsewhere', 1, 3)])
        bare = Run.make(self.dir / 'bare', [start_line('into_town_2', raw, 1, 3), done_line('into_town_2', 1, 3)],
                        image=None)
        empty = self.dir / 'empty'
        empty.mkdir()
        records, notes = self.records(reverse, other, bare, empty)
        self.assertEqual(records, [])
        self.assertIn('walked in part or in reverse only', notes[0])
        self.assertIn('waypoints/elsewhere.awpoint, which is no route of', notes[1])
        self.assertIn('names no image built by a named build: give --build', notes[2])
        self.assertIn('no console log', notes[3])
        records, _ = self.records(bare, build='v0.0.77-dev2')
        self.assertEqual(records[0]['build'], 'v0.0.77-dev2')

    def test_a_stop_on_a_bridge_is_a_failure_at_that_bridge(self):
        """A walk of a route written with a straight leg over a bridge (map_paths.straight_bridges) that stops on it is
        recorded as a failure at that bridge, never a way round below it; once the file has changed since the walk,
        its points may be others, and no bridge is said."""
        name = self.saved / 'into_town_2.awpoint'
        lines = name.read_text(encoding='ascii').split('\n')
        at = lines.index('%d %d %d' % BALMORA[1])
        lines[at:at] = ['# bridge: bridge ref 77 ex_t_bridge_07; drawn points 2-2 walked as one straight leg on its '
                        'deck, Z 210 to 220']
        name.write_text('\n'.join(lines), encoding='ascii', newline='\n')
        run = self.walk(outcome='failed')
        records, _ = self.records(run)
        self.assertEqual((records[0]['result'], records[0]['point']), ('failed', 3))
        self.assertTrue(records[0]['why'].startswith('at the bridge bridge ref 77 ex_t_bridge_07: stopped on its deck '
                                                     '(its straight leg, points 2-3); failed: blocked: point -1 -2 -3'),
                        records[0]['why'])
        name.write_text(name.read_text(encoding='ascii') + '# later\n', encoding='ascii', newline='\n')
        records, _ = self.records(run)
        self.assertTrue(records[0]['why'].startswith('failed: blocked: point -1 -2 -3'), records[0]['why'])

    def test_the_record_says_which_points_were_walked_at_a_measured_height(self):
        """A walked copy whose points 1 and 2 carry their measured deck's height (their drawn Z in '# drawn z' lines,
        map_paths.walked_heights): the walk record lists them, passed or failed."""
        name = self.saved / 'into_town_2.awpoint'
        lines = name.read_text(encoding='ascii').split('\n')
        for k in (1, 0):
            at = lines.index('%d %d %d' % BALMORA[k])
            lines[at + 1:at + 1] = ['# deck: dock ref 9 ex_t_dock_01 z %d' % BALMORA[k][2], '# drawn z 150']
        name.write_text('\n'.join(lines), encoding='ascii', newline='\n')
        records, _ = self.records(self.walk())
        self.assertEqual((records[0]['result'], records[0]['why']),
                         ('passed', 'its Z from the measured walking surface at points 1-2'))
        records, _ = self.records(self.walk(outcome='failed', name='run-2'))
        self.assertTrue(records[0]['why'].startswith('failed: blocked: point -1 -2 -3'), records[0]['why'])
        self.assertTrue(records[0]['why'].endswith('; its Z from the measured walking surface at points 1-2'))

    def test_walked_turns_the_route_verified_and_a_changed_file_back(self):
        (self.saved / rc.CHECKS).write_text('# route checks v1\nr002\tinto_town_2.awpoint\tNOT VERIFIED\tnot walked\t'
                                            '1 to look at\t2\tleg 1 a_house (ref 7)\t1:40\t-\t-\n', encoding='utf-8')
        records, notes, rows = rw.walked(self.saved, [self.walk()], stamp='2026-12-26 12:30 UTC')
        rows = {r['id']: r for r in rows}
        self.assertTrue(rows['r002']['verified'])
        self.assertFalse(rows['r001']['verified'])
        self.assertEqual(rows['r002']['in_game'], 'passed on v0.0.77-dev2 67e0a78 run run-1 2026-12-26 12:00 UTC')
        walks = (self.saved / rc.WALKS).read_text(encoding='utf-8').split('\n')
        self.assertEqual(walks[0], rc.WALKS_HEADER)
        self.assertEqual(walks[1].split('\t')[:6], ['r002', 'passed', 'v0.0.77-dev2 67e0a78', 'run-1',
                                                    '2026-12-26 12:00 UTC', 'into_town_2.awpoint'])
        checks = (self.saved / rc.CHECKS).read_text(encoding='utf-8')
        # VERIFIED, the map check as the page wrote it kept (no game map given here)
        self.assertIn('\nr002\tinto_town_2.awpoint\tVERIFIED\tpassed on v0.0.77-dev2 67e0a78 run run-1 2026-12-26 '
                      '12:00 UTC\t1 to look at\t2\tleg 1 a_house (ref 7)\t1:40\t', checks)
        # a failed walk after it: the newest decides
        rw.walked(self.saved, [self.walk(outcome='failed', name='run-2')])
        rows = {r['id']: r for r in rc.route_rows(self.saved, None)[0]}
        self.assertFalse(rows['r002']['verified'])
        self.assertTrue(rows['r002']['in_game'].startswith('failed at point 3 on v0.0.77-dev2 67e0a78 run run-2 '
                                                           '2026-12-26 12:00 UTC; at map balmora'))
        rw.walked(self.saved, [self.walk(name='run-3')])
        self.assertTrue({r['id']: r for r in rc.route_rows(self.saved, None)[0]}['r002']['verified'])
        with open(self.saved / 'into_town_2.awpoint', 'a', encoding='ascii', newline='\n') as f:
            f.write('# a comment added since\n')
        rows = {r['id']: r for r in rc.route_rows(self.saved, None)[0]}
        self.assertFalse(rows['r002']['verified'])
        self.assertIn('but the file changed since', rows['r002']['in_game'])
        self.assertEqual(rw.main(['walked', str(self.saved), str(self.dir / 'run-1')]), 0)
        self.assertEqual(rw.main(['walked', str(self.saved), str(self.dir / 'nothing')]), 1)

    def test_a_walk_with_debug_help_is_recorded_so_from_its_session(self):
        """ROUTE-WALK-DEBUG-ASSIST-77: the help is read from the session the run ran (its script.txt): the head's
        declaration, and any debug help set up before the walk that the head does not declare; a walk with it is
        walked with debug help (passed: the path verified, never the play), and read-back takes no flag for it."""
        words = 'god mode, every attribute and skill 100, fightallhostiles on, smite on'
        assisted = [wp.assist_head()] + SESSION[:7] + wp.assist_steps() + SESSION[7:]
        records, notes = self.records(self.walk(script=assisted))
        self.assertEqual(notes, [])
        self.assertEqual((records[0]['result'], records[0]['why']), ('passed', rc.HELP_ITEM % words))
        records, notes, rows = rw.walked(self.saved, [self.dir / 'run-1'], stamp='2026-12-26 12:30 UTC')
        rows = {r['id']: r for r in rows}
        self.assertTrue(rows['r002']['verified'])
        self.assertEqual(rows['r002']['in_game'], 'passed with debug help (%s) on v0.0.77-dev2 67e0a78 run run-1 '
                                                  '2026-12-26 12:00 UTC: the path verified, never the play' % words)
        self.assertEqual(rows['r002']['walk_mark']['help'], words)
        walks = (self.saved / rc.WALKS).read_text(encoding='utf-8').split('\n')
        self.assertEqual(walks[1].split('\t')[1], 'passed')
        self.assertEqual(walks[1].split('\t')[-1], rc.HELP_ITEM % words)
        # failed, or a teleport inside the walk: the reason, and the help beside it
        records, _ = self.records(self.walk(script=assisted, outcome='failed', name='run-2'))
        self.assertEqual(records[0]['result'], 'failed')
        self.assertTrue(records[0]['why'].startswith('failed: blocked: point -1 -2 -3'))
        self.assertTrue(records[0]['why'].endswith('; ' + rc.HELP_ITEM % words))
        records, _ = self.records(self.walk('Debug teleport: x at 1 2 (map balmora); placed at 1 2 3 instead.',
                                            script=assisted, name='run-3'))
        self.assertEqual(records[0]['result'], 'intervened')
        self.assertEqual(rc.walk_help(records[0])[0], words)
        # help set up before the walk that the head does not declare counts all the same, each step named
        undeclared = SESSION[:7] + ['cmd dbg god on', 'cmd dbg fightallhostiles on 2048', 'cmd dbg fightallhostiles '
                                    'status', 'cmd dbg writemap on x'] + SESSION[7:]
        records, _ = self.records(self.walk(script=undeclared, name='run-4'))
        self.assertEqual((records[0]['result'], records[0]['why']), ('passed', rc.HELP_ITEM % (
            'setup steps the head does not declare: "dbg god on" (god), "dbg fightallhostiles on 2048" (a fight '
            'played for the player)')))
        # the declared steps are the head's: a smite the head declares is not named again
        self.assertEqual(rw.session_help([wp.assist_head(), 'cmd dbg smite on 4096',
                                          'cmd dbg goto waypoint into_town_2 run path'], 'into_town_2'), words)
        # the plain session: no help (the setup teleport is the start, never help)
        self.assertEqual(rw.session_help(SESSION, 'into_town_2'), '')
        # read back from the session only: walked takes no flag for it
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            rw.main(['walked', str(self.saved), str(self.dir / 'run-1'), '--assist'])

    def test_the_engine_prints_what_the_reader_matches(self):
        interact = (SRC / 'aw_interact.c').read_text(encoding='latin-1')
        scene = (SRC / 'aw_scene.c').read_text(encoding='latin-1')
        for words in ('"teleport-assisted":ix.fly_debug?"debug-assisted (dbg levitate)"', '", in the assisted lane (',
                      '"%s, after a STUCK (dbg stucktest)"', '"%s: done: %s: %s %s; at %s; %s; route %s"'):
            self.assertIn(words, interact)
        for words in ('"Debug teleport: %s at', '"Teleport to the map marker: ', '"dbg tp: the load has arrived; '):
            self.assertIn(words, scene)
        self.assertIn('"dbg tp id: at %s: map', (SRC / 'aw_tpplaces.c').read_text(encoding='latin-1'))
        self.assertIn("key_lines[edit_line][0] = ']'", (SRC / 'keys.c').read_text(encoding='latin-1'))


class Records(Folder):
    """The finishing records (ITEM.done.json): written by the tools, read by the Map's list."""

    def setUp(self):
        super().setUp()
        (self.inbox / 'examples').mkdir()
        self.drawn = self.inbox / 'examples' / 'his_way_in.awpoint'
        self.drawn.write_text(awpoint_text('His way in', BALMORA), encoding='ascii', newline='\n')
        self.service = ms.MapService(ms.Folders({'inbox': self.inbox, 'notify': self.dir / 'events.jsonl'},
                                                settings=None, defaults={}),
                                     refusal=toolkit_serve.page_write_refusal, may_write=lambda h: True,
                                     register=ms.Register(load=lambda: [], rooms={}, files=[]))

    def listed(self):
        return {(i['kind'], i['file']): i for i in self.service.list_inbox()['items']}

    def test_a_checked_route_is_finished_and_a_walk_turns_it_verified(self):
        self.assertEqual(self.listed()[('examples', 'his_way_in.awpoint')]['state'], 'waiting')
        fixed = self.dir / 'fixed.awpoint'
        fixed.write_text(awpoint_text('His way in (checked)', BALMORA + [(-17000, -14000, 230)]), encoding='ascii',
                         newline='\n')
        rid, out = rw.checked(self.saved, items=['examples/his_way_in.awpoint'], note='his points kept, the end added',
                              copy=fixed, title='His way in (checked)', replaces='r002', stamp='2026-12-26 12:00 UTC')
        self.assertEqual(rid, 'r007')
        self.assertEqual([(p.name, how) for p, how in out],
                         [('his_way_in_checked.done.json', 'written'), ('into_town_2.done.json', 'written'),
                          ('his_way_in.done.json', 'written')])
        listed = self.listed()
        for key in (('examples', 'his_way_in.awpoint'), ('saved', 'his_way_in_checked.awpoint'),
                    ('saved', 'into_town_2.awpoint')):
            self.assertEqual(listed[key]['state'], 'finished', key)             # never left waiting
        drawn = listed[('examples', 'his_way_in.awpoint')]['done']
        self.assertEqual((drawn['by'], drawn['result']['index'], drawn['result']['checked_copy'],
                          drawn['result']['verified']), ('the coordinator', 'r007', 'saved/his_way_in_checked.awpoint',
                                                         False))
        self.assertEqual(drawn['note'].split('\n')[0], 'his points kept, the end added.')
        self.assertTrue(drawn['note'].split('\n')[1].startswith('Status: NOT VERIFIED (not walked): it counts as '
                                                                'verified only when a walk in the game passes'))
        old = listed[('saved', 'into_town_2.awpoint')]['done']
        self.assertEqual(old['result']['replaced_by'], 'r007')
        self.assertIn('Status: replaced by its checked copy r007 (his_way_in_checked.awpoint), whose walks decide: '
                      'NOT VERIFIED', old['note'])
        # a walk of the checked copy passes: every record of it says verified, by the tools alone
        raw = (self.saved / 'his_way_in_checked.awpoint').read_bytes()
        run = Run.make(self.dir / 'run-1', [start_line('his_way_in_checked', raw, 1, 4),
                                            done_line('his_way_in_checked', 1, 4)], SESSION)
        rw.walked(self.saved, [run], stamp='2026-12-26 13:00 UTC')
        listed = self.listed()
        for key in (('examples', 'his_way_in.awpoint'), ('saved', 'his_way_in_checked.awpoint'),
                    ('saved', 'into_town_2.awpoint')):
            done = listed[key]['done']
            self.assertIs(done['result']['verified'], True, key)
            self.assertEqual(done['result']['in_game'], 'passed on v0.0.77-dev2 67e0a78 run run-1 2026-12-26 '
                                                        '12:00 UTC')
            self.assertIn('VERIFIED: walked in the game to its end', done['note'].split('\n')[-1])
            self.assertEqual(done['finished'], '2026-12-26 12:00 UTC')            # when it was checked: kept
        doc = json.loads((self.inbox / 'examples' / 'his_way_in.done.json').read_text(encoding='utf-8'))
        self.assertEqual(doc['updated'], '2026-12-26 13:00 UTC')
        self.assertEqual(rc.refresh_done(self.saved), [])                         # nothing changed: nothing written
        # checked again: the records already there are kept as they are
        _, out = rw.checked(self.saved, 'r007', items=['examples/his_way_in.awpoint'])
        self.assertEqual({how for _, how in out}, {'kept'})

    def test_the_first_status_words_are_put_right_and_the_check_kept(self):
        """A record written before the tools did (its note ending in the coordinator's status words) gets the tools'
        status line; its check's own words stay."""
        doc = {'format': 'aw-map-inbox-done-1', 'item': 'into_town_2.awpoint', 'finished': '2026-12-26 03:00 UTC',
               'by': 'the coordinator', 'result': {'index': 'r002', 'replaced_by': None, 'verified': False,
                                                   'in_game': 'not walked'},
               'note': 'checked on the map (no crossing to look at); NOT VERIFIED: it counts as verified only when a '
                       'walk in the game passes (saved/walks.txt).'}
        rc.write_done(self.saved / 'into_town_2.done.json', doc)
        doc2 = dict(doc, item='his_way_in.awpoint', note='checked: clear; the gate noted. Checked on the map, NOT '
                    'VERIFIED: it counts as verified only when a walk in the game passes (saved/walks.txt).',
                    result={'index': 'r001', 'checked_copy': 'saved/into_town_2.awpoint', 'verified': False,
                            'in_game': 'not walked yet'})
        rc.write_done(self.inbox / 'examples' / 'his_way_in.done.json', doc2)
        rc.append_walks(self.saved, [{'id': 'r002', 'result': 'passed', 'build': 'v1', 'run': 'run-1',
                                      'utc': '2026-12-26 12:00 UTC', 'file': 'into_town_2.awpoint',
                                      'bytes': len(self.raw('r002')), 'fnv1a': '%08x' % awpoint.fnv1a(self.raw('r002')),
                                      'point': None, 'place': PLACE, 'why': None}])
        written = rc.refresh_done(self.saved, stamp='2026-12-26 12:05 UTC')
        self.assertEqual(sorted(p.name for p in written), ['his_way_in.done.json', 'into_town_2.done.json'])
        got = json.loads((self.saved / 'into_town_2.done.json').read_text(encoding='utf-8'))
        self.assertEqual(got['note'], 'checked on the map (no crossing to look at).\nStatus: VERIFIED: walked in the '
                                      'game to its end (passed on v1 run run-1 2026-12-26 12:00 UTC).')
        self.assertEqual((got['result']['verified'], got['finished']), (True, '2026-12-26 03:00 UTC'))
        got = json.loads((self.inbox / 'examples' / 'his_way_in.done.json').read_text(encoding='utf-8'))
        self.assertEqual(got['note'].split('\n')[0], 'checked: clear; the gate noted.')
        self.assertEqual((got['result']['replaced_by'], got['result']['verified']), ('r002', True))
        self.assertIn('Status: replaced by its checked copy r002', got['note'])

    def test_the_two_readers_agree_on_the_record(self):
        self.assertEqual(rc.DONE_FORMAT, ms.DONE_FORMAT)
        rc.write_done(self.inbox / 'examples' / 'his_way_in.done.json',
                      rw.new_record(self.drawn, {'index': 'r002', 'verified': False}, 'checked', 'the coordinator',
                                    '2026-12-26 12:00 UTC'))
        self.assertEqual(self.listed()[('examples', 'his_way_in.awpoint')]['done']['result'],
                         {'index': 'r002', 'verified': False})
        self.assertEqual(rc.done_path(self.drawn).name, 'his_way_in.done.json')
        for bad in ('examples/../x.awpoint', 'comments/x.json', 'examples/missing.awpoint', 'his_way_in.awpoint'):
            with self.assertRaises(ValueError, msg=bad):
                rw.item_path(self.saved, bad)

    def test_a_copy_the_game_refuses_is_not_written(self):
        bad = self.dir / 'bad.awpoint'
        bad.write_text('AWPOINT 1\nEXTERIOR\n1 2\n', encoding='ascii')
        with self.assertRaises(ValueError):
            rw.checked(self.saved, copy=bad, title='Bad')
        self.assertEqual(len(waypoint_index.read(self.saved)), 6)
        self.assertEqual(rw.main(['checked', str(self.saved)]), 2)                  # no id and no copy
        self.assertEqual(rw.main(['checked', str(self.saved), 'r099']), 2)
        self.assertEqual(rw.main(['checked', str(self.saved), 'r003', '--note', 'clear']), 0)
        self.assertTrue((self.saved / 'the_wilds.done.json').is_file())
        self.assertEqual(rw.main(['done', str(self.saved)]), 0)


class SessionGrammar(Folder):
    """ROUTE-WALK-SESSION-WAITFOR-77: every generated session step is one the harness's probe reads at a session's top
    level (tools/engine_smoke.py: its verbs, and each wait's seconds where its own split puts them). Before, the walk's
    wait was written "waitfor line goto: done timeout S", which the probe reads as the state wait "waitfor KEY SECS
    TEXT": "goto:" as the seconds stopped every session at the walk's start, quoted or not."""

    SMOKE = (ROOT / 'tools' / 'engine_smoke.py').read_text(encoding='utf-8')

    def top_steps(self, text):
        out, skip = [], 0
        for line in text.split('\n'):
            if skip:
                skip -= 1
                continue
            if line.startswith('awpoint '):
                skip = int(line.split()[2])
            if line.strip() and not line.startswith('#'):
                out.append(line)
        return out

    def probe_reads(self, step):
        """The probe's own split and the arithmetic on the step's seconds, run by sh: 0 when it reads them."""
        verb, _, rest = step.partition(' ')
        secs = {'saw': '$1', 'waitfor': '$2', 'until': '$2'}.get(verb)
        if secs is None or rest.split()[:1] == ['loaded']:
            return 0
        prog = 'line=$1; set -- ${line#%s }; s=%s; : $((s*1))' % (verb, secs)
        return subprocess.run(['sh', '-c', prog, 'probe', step], capture_output=True).returncode

    def test_every_step_reads_as_the_probe_reads_it(self):
        for words in ('saw\\ *) set -- ${line#saw }; saw "$@";;', 'saw(){ secs=$1; shift;', 'mark) M0=$(clines)',
                      'waitfor\\ *) set -- ${line#waitfor }; wait_for "$@";;', 'wait_for(){ k=$1; secs=$2;'):
            self.assertIn(words, self.SMOKE)
        verbs = re.search(r"LIVE_VERBS='\^\((?P<v>[a-z|]+)\)", self.SMOKE).group('v').split('|')
        rows, _ = rw.batch(self.saved, self.out, ROOT, saves=[])
        helped, _ = rw.batch(self.saved, self.dir / 'assist', ROOT, saves=[], assist=True)
        text, _ = wp.try_session(ROOT, str(self.saved / 'into_town_2.awpoint'), 'map balmora', place=(1, 2, 3))
        for session in [(self.out / r['session']).read_text(encoding='ascii') for r in rows] + [text] + [
                (self.dir / 'assist' / r['session']).read_text(encoding='ascii') for r in helped]:
            steps = self.top_steps(session)
            self.assertIn('saw 1800 goto: done', steps)
            for step in steps:
                self.assertIn(step.split()[0], verbs, step)
                self.assertFalse(step.startswith('waitfor line'), step)
                if shutil.which('sh'):
                    self.assertEqual(self.probe_reads(step), 0, step)
        # the old wait, as the probe read it: refused, quoted or not
        if shutil.which('sh'):
            for old in ('waitfor line goto: done timeout 1800', 'waitfor line "goto: done" timeout 1800'):
                self.assertNotEqual(self.probe_reads(old), 0, old)


class SessionSteps(unittest.TestCase):
    def test_only_the_steps_while_the_walk_runs_count(self):
        self.assertEqual(rw.session_why(SESSION, 'into_town_2'), [])          # the tp before and after: setup
        steps = SESSION[:9] + ['cmd dbg god', 'walkto 1 2'] + SESSION[9:]
        self.assertEqual(rw.session_why(steps, 'into_town_2'),
                         ['the session step "dbg god" ran during the walk (god)'])
        self.assertEqual(rw.session_why(steps, 'another'), [])
        # a file body's lines are the file's, never steps
        body = ['awpoint waypoints/into_town_2 3', 'cmd dbg goto waypoint into_town_2', 'cmd dbg god', 'x',
                'cmd dbg goto waypoint into_town_2 run', 'waitfor line goto: done timeout 9']
        self.assertEqual(rw.session_why(body, 'into_town_2'), [])


if __name__ == '__main__':
    unittest.main()
