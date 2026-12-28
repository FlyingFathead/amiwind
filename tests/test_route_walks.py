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


C_LITERAL = r'"(?:[^"\\]|\\.)*"'


def c_formats(body, call):
    """The format strings of BODY's CALL calls, in order: each call's first string literal joined with the literals
    right after it (a C string split over lines)"""
    out, at = [], body.find(call)
    while at >= 0:
        m = re.compile(r'%s(?:\s*%s)*' % (C_LITERAL, C_LITERAL)).search(body, at)
        out.append(''.join(s[1:-1] for s in re.findall(C_LITERAL, m.group(0))))
        at = body.find(call, m.end())
    return out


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

    def test_the_head_names_the_places_picked_for_its_ends(self):
        # MAP-SAVE-PICKED-PLACES-77: the very places picked on the Map page for From and To (its '# from place:' and
        # '# to place:' rows, comments every reader of the game's rules passes by), named in the session's head beside
        # its index line's names, never a name looked up again
        rows = ['# from place: Balmora; cell -3 -2; at -20480 -12288; kind place; region West Gash Region',
                '# to place: Balmora, Guild of Mages; cell -3 -2; at -19000 -14000; kind guild; interior; through '
                'Balmora']
        plain = awpoint_text('Picked', BALMORA).replace('# from: here\n# to: there\n',
                                                        '# from: Balmora\n# to: Balmora, Guild of Mages\n')
        text = plain.replace('# drawn by: the maintainer\n', '# drawn by: the maintainer\n' + '\n'.join(rows) + '\n')
        self.assertEqual(awpoint.read(text.encode('ascii')).points, awpoint.read(plain.encode('ascii')).points)
        (self.saved / 'picked.awpoint').write_text(text, encoding='ascii', newline='\n')
        rid = waypoint_index.add(self.saved, 'picked.awpoint', 'Picked', 'Balmora', None, None)['id']
        self.assertEqual(rw.picked_ends(plain.encode('ascii')), {})
        got, _ = rw.batch(self.saved, self.out, ROOT, saves=[], stamp='2026-12-28 03:00 UTC')
        row = next(r for r in got if r['id'] == rid)
        head = (self.out / row['session']).read_text(encoding='ascii').split('\n')[0]
        self.assertTrue(head.startswith('# route %s: "Picked", from Balmora (picked: Balmora, cell -3,-2) to Balmora, '
                                        'Guild of Mages (picked: Balmora, Guild of Mages, cell -3,-2); 3 points' % rid),
                        head)
        # a route without them: as before
        town = next(r for r in got if r['id'] == 'r002')
        self.assertIn(', from ? to ?; 3 points',
                      (self.out / town['session']).read_text(encoding='ascii').split('\n')[0])
        self.assertEqual((rw.end_text('', None), rw.end_text('Vemynal (towards)', {'name': 'Vemynal', 'cell': None,
                                                                                    'at': [20480, 69632]})),
                         ('?', 'Vemynal (towards) (picked: Vemynal, at 20480 69632)'))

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

    def test_a_retired_route_gets_no_session(self):
        """MAP-PATH-PICK-AND-RETIRE-77: a route retired on the Map (its file moved into retired/, a '# retired' line
        in the index) is left out of the batch and said on its own line, never refused as a file that does not read;
        put back, it is walked again."""
        (self.saved / 'retired').mkdir()
        (self.saved / 'the_wilds.awpoint').rename(self.saved / 'retired' / 'the_wilds.awpoint')
        waypoint_index.note(self.saved, waypoint_index.RETIRED_MARK, 'r003', 'the_wilds.awpoint',
                            'retired/the_wilds.awpoint', '2026-12-28 05:10:02 UTC', 'the maintainer', 'drawn twice')
        rows, refused = rw.batch(self.saved, self.out, ROOT, saves=[])
        self.assertEqual([r['id'] for r in rows], ['r002'])
        self.assertNotIn('r003', [i for i, _, _ in refused])
        self.assertIn('\n# left out, retired on the Map: r003\n', (self.out / rw.BATCH).read_text(encoding='ascii'))
        (self.saved / 'retired' / 'the_wilds.awpoint').rename(self.saved / 'the_wilds.awpoint')
        waypoint_index.note(self.saved, waypoint_index.BACK_MARK, 'r003', 'the_wilds.awpoint', '2026-12-28 05:11 UTC',
                            'the maintainer')
        rows, _ = rw.batch(self.saved, self.out, ROOT, saves=[])
        self.assertEqual([r['id'] for r in rows], ['r002', 'r003'])
        self.assertNotIn('retired on the Map', (self.out / rw.BATCH).read_text(encoding='ascii'))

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

    def died(self, *lines, script=SESSION, name='dead', said='the player died'):
        """A run whose walk of into_town_2 failed with the player dead: LINES between its start line and its done line,
        then the death line and the second after it as the engine prints them (the death after the done line); SAID
        the done line's words for the death (aw_interact.c died_words)"""
        raw = self.raw('r002')
        at = lines.index('DONE') if 'DONE' in lines else len(lines)
        done = done_line('into_town_2', 1, 3, 'failed', detail='point -1 -2 -3 (waypoint 3 of 3) the local route was '
                                                                'stopped: ' + said)
        out = [start_line('into_town_2', raw, 1, 3)] + list(lines[:at]) + [done] + list(lines[at + 1:])
        return Run.make(self.dir / name, out, script)

    def test_a_walk_that_ended_with_the_player_dead_names_what_killed_him(self):
        """ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77: a walk that failed with the player dead names the killing blow (who,
        which attack or spell, the damage and over what time), his health before it and the hostiles attacking him,
        read from the run's console; before, its record said only that the player died. The console is a walk's on
        v0.0.77-dev3 (tests/route_walk_death_console.txt: Tureynulal to Odrosal, dead at its point 25 of 41, map
        vf1343, cell 5,9, Red Mountain Region, global 44708 73868 8858), its start and done lines this folder's"""
        console = [line for line in (ROOT / 'tests' / 'route_walk_death_console.txt').read_text(
            encoding='latin-1').split('\n') if line and not line.startswith('# ')]
        done = next(line for line in console if line.startswith('goto: done: '))
        killed = ("killed by ash_slave's Spark: shock damage 10.2 in 1.0 s, health 10.2 before",
                  'attacking: corprus_stalker, cliff racer, rat_blighted, ash_slave')
        self.assertEqual(tuple(rw.death_words(console, done)), killed)
        # the record: the done line's words, then what killed him, never the death alone
        lines = [line for line in console if not line.startswith(('goto: route "', 'goto: done: '))]
        lines[lines.index('You have died.'):lines.index('You have died.') + 1] = ['DONE', 'You have died.']
        records, notes = self.records(self.died(*lines))
        self.assertEqual(notes, [])
        self.assertEqual((records[0]['result'], records[0]['point']), ('failed', 3))
        self.assertEqual(records[0]['why'], 'failed: blocked: point -1 -2 -3 (waypoint 3 of 3) the local route was '
                                            'stopped: the player died; ' + '; '.join(killed))
        # a blow that took the last of his health; a fight that ended is no longer attacking
        start = 'Combat: %s (level 9) attacks; seed 1; edict %d, started by on sight (Fight 90); target the player'
        blow = [start % ('dremora', 7), start % ('scamp', 8), 'Combat: Fire Damage took 6.0 health from you in 1.0 s '
                '(health 4.0 left)', 'Combat: scamp is dead', 'Combat: dremora -> you: chance 70 roll 12 HIT 4.0 '
                'health (slash, swing 90%)', 'DONE', 'You have died.']
        records, _ = self.records(self.died(*blow, name='blow'))
        self.assertIn("the player died; killed by dremora's blow (slash): 4.0 health, health 4.0 before; attacking: "
                      'dremora', records[0]['why'])
        # a world damage that killed him; nothing printed at all (the combat readout off)
        records, _ = self.records(self.died('Combat: you have been killed by a fall', 'DONE', 'You have died.',
                                            name='fall'))
        self.assertIn("killed by a fall (the world's damage), his health before it not printed; attacking: no fight "
                      'on him seen to start and not end', records[0]['why'])
        records, _ = self.records(self.died('DONE', 'You have died.', name='quiet'))
        self.assertIn('the player died; the killing event unconfirmed: no killing line and no hurt that left him no '
                      'health printed (the combat readout prints them), and the done line names no last hurt; '
                      'attacking: no fight on him seen to start and not end', records[0]['why'])
        # dead with god mode declared: a fault of its own, said, and the help item kept whole at the end
        assisted = [wp.assist_head()] + SESSION[:7] + wp.assist_steps() + SESSION[7:]
        records, _ = self.records(self.died(*lines, script=assisted, name='god'))
        why = records[0]['why']
        self.assertIn('; '.join(killed) + '; ' + rw.DEAD_IN_GOD, why)
        self.assertTrue(why.endswith(rc.HELP_ITEM % 'god mode, every attribute and skill 100, fightallhostiles on, '
                                                     'smite on'), why)
        self.assertLessEqual(len(why), rc.WALK_TEXT_MAX)
        # a walk that failed alive is read as before
        records, _ = self.records(self.walk(outcome='failed', name='alive'))
        self.assertNotIn('killed by', records[0]['why'])

    def test_the_killing_line_keeps_the_blow_or_shot_it_names(self):
        """ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77 (the review of 30e2c3b714): the engine prints the same killing line for a
        blow, a shot and the world's damage (aw_combat.c: the attacker's name, or the cause). The blow or shot just
        before it whose attacker it names is the kill, with the health before it; a shot is said a shot (its "shoots"
        line before it, or the done line's last hurt); a fall after a blow that did not kill is the world's; a spell
        of an earlier life is never blamed for a later death. Up to 30e2c3b714 the killing line made every one of them
        the world's damage, with the health after the blow as the health before, and a caster of an earlier life
        stayed on the effect's name."""
        start = 'Combat: %s (level 9) attacks; seed 1; edict %d, started by on sight (Fight 90); target the player'
        burn = 'Combat: Fire Damage took 6.0 health from you in 1.0 s (health %s left)'
        swing = 'Combat: %s -> you: chance 60 roll %d %s (%s, swing 100%%)'
        # the 4 health dremora: its slash, then the killing line that names it
        blow = [start % ('dremora', 7), burn % '4.0', 'Combat: dremora -> you: chance 70 roll 12 HIT 4.0 health '
                '(slash, swing 90%)', 'Combat: you have been killed by dremora', 'DONE', 'You have died.']
        records, _ = self.records(self.died(*blow, name='slain'))
        self.assertIn("the player died; killed by dremora's blow (slash): 4.0 health, health 4.0 before; attacking: "
                      'dremora', records[0]['why'])
        # a shot: a miss, its round leaves ("shoots"), it lands (printed as a first attack), the killing line
        shot = [start % ('archer', 8), burn % '5.0', swing % ('archer', 80, 'miss', 'chop'),
                'Combat: archer shoots (9 left)', swing % ('archer', 20, 'HIT 5.0 health', 'chop'),
                'Combat: you have been killed by archer', 'DONE', 'You have died.']
        records, _ = self.records(self.died(*shot, name='shot'))
        self.assertIn("the player died; killed by archer's shot: 5.0 health, health 5.0 before; attacking: archer",
                      records[0]['why'])
        # the same archer's blow after his shot landed: a blow of his own
        close = [start % ('archer', 8), burn % '7.0', 'Combat: archer shoots (8 left)',
                 swing % ('archer', 20, 'HIT 2.0 health', 'chop'), swing % ('archer', 20, 'HIT 5.0 health', 'slash'),
                 'Combat: you have been killed by archer', 'DONE', 'You have died.']
        records, _ = self.records(self.died(*close, name='close'))
        self.assertIn("killed by archer's blow (slash): 5.0 health, health 5.0 before", records[0]['why'])
        # no "shoots" line printed: the done line's last hurt types it a shot
        typed = [start % ('archer', 8), burn % '5.0', swing % ('archer', 20, 'HIT 5.0 health', 'chop'),
                 'Combat: you have been killed by archer', 'DONE', 'You have died.']
        records, _ = self.records(self.died(*typed, name='typed', said="the player died (last hurt 0.0 s before: "
                                                                       "archer's shot, 5.0 health)"))
        self.assertIn("killed by archer's shot: 5.0 health, health 5.0 before", records[0]['why'])
        # a fall after a blow that left him 5: the fall's, with the 5 before it
        fall = [start % ('dremora', 7), burn % '7.0', swing % ('dremora', 12, 'HIT 2.0 health', 'slash'),
                'Combat: you have been killed by a fall', 'DONE', 'You have died.']
        records, _ = self.records(self.died(*fall, name='fall2'))
        self.assertIn("killed by a fall (the world's damage), health 5.0 before; attacking: dremora", records[0]['why'])
        # an earlier life: the ash slave's Spark landed and he died; in the next life a shock with no landing of its
        # own is not blamed on it
        raw = self.raw('r002')
        earlier = ["Combat: ash_slave's Spark is cast (roll 10, chance 80 %)",
                   "Combat: ash_slave's Spark on you: effect 15 lands, magnitude 10.0 for 1 s (resisted 0 %)",
                   'You have died.']
        done = done_line('into_town_2', 1, 3, 'failed', detail='point -1 -2 -3 (waypoint 3 of 3) the local route was '
                                                                'stopped: the player died')
        run = Run.make(self.dir / 'lives', earlier + [
            start_line('into_town_2', raw, 1, 3), 'Combat: Shock Damage took 6.0 health from you in 1.0 s (health 0.0 '
            'left)', done, 'You have died.'], SESSION)
        records, _ = self.records(run)
        self.assertIn('the player died; killed by shock damage 6.0 in 1.0 s (no printed landing identifies this '
                      'effect), health 6.0 before', records[0]['why'])
        self.assertNotIn('ash_slave', records[0]['why'])
        # the earlier death's own second printed just after it (the real console's delayed shock, the dead body's
        # none left) stays with that death: the next walk prints no hurt, so its kill is unconfirmed with the engine's
        # last hurt kept. Up to 73b6c1b280 that second was the next life's kill
        hook = "the player died (last hurt 0.0 s before: archer's shot, 5.0 health)"
        done = done_line('into_town_2', 1, 3, 'failed', detail='point -1 -2 -3 (waypoint 3 of 3) the local route was '
                                                                'stopped: ' + hook)
        delayed = 'Combat: Shock Damage took 10.2 health from you in 1.0 s (health 0.0 left)'
        # the death is this walk's, between its start line and the next walk's: the console cut just after the done
        # line (no death after it) and a death before the done line are this walk's own, never the earlier walk's.
        # Up to b12886ef9a a console that ended at the done line took the earlier death as this walk's, and its
        # delayed shock as the kill
        unconfirmed = (hook + '; the killing event unconfirmed: no killing line and no hurt that left him no health '
                       "printed (the combat readout prints them); his last hurt by the engine: archer's shot, 5.0 "
                       'health, 0.0 s before; attacking: no fight on him seen to start and not end')
        walk = [delayed, start_line('into_town_2', raw, 1, 3)]
        for name, tail in (('mourned', [done, 'You have died.']), ('cut-at-done', [done]),
                           ('died-before-done', ['You have died.', done])):
            records, _ = self.records(Run.make(self.dir / name, earlier + walk + tail, SESSION))
            why = records[0]['why']
            self.assertIn(unconfirmed, why, name)
            self.assertNotIn('killed by', why, name)
            self.assertNotIn('shock damage', why.lower(), name)

    def test_each_walk_of_a_route_reads_its_own_death(self):
        """ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77 (the review of 8004ccc59c): two walks of one route in one console, the
        file changed between them (two walks by its bytes and fnv1a), both failed at the same place with the same done
        line and no last hurt in it, each followed by its death and its own damage second: each record names its own
        kill, read at its own done line's place in the console (waypoint_presets.walks done_at). Up to 8004ccc59c both
        read the death after the last of the two done lines."""
        raw = self.raw('r002')
        again = raw + b'# walked again\n'
        done = done_line('into_town_2', 1, 3, 'failed', detail='point -1 -2 -3 (waypoint 3 of 3) the local route was '
                                                                'stopped: the player died')
        took = 'Combat: %s Damage took %s health from you in 1.0 s (health 0.0 left)'
        lines = [start_line('into_town_2', raw, 1, 3), done, 'You have died.', took % ('Fire', '1.0'),
                 start_line('into_town_2', again, 1, 3), done, 'You have died.', took % ('Shock', '4.0')]
        records, _ = self.records(Run.make(self.dir / 'twice', lines, SESSION))
        why = {r['fnv1a']: r['why'] for r in records}
        self.assertEqual(sorted(why), sorted('%08x' % awpoint.fnv1a(x) for x in (raw, again)))
        for text, effect, damage in ((raw, 'fire', '1.0'), (again, 'shock', '4.0')):
            got = why['%08x' % awpoint.fnv1a(text)]
            self.assertIn('the player died; killed by %s damage %s in 1.0 s (no printed landing identifies this '
                          'effect), health %s before; attacking: no fight on him seen to start and not end' % (
                              effect, damage, damage), got)
            self.assertNotIn({'fire': 'shock', 'shock': 'fire'}[effect], got)

    def test_with_the_readout_off_the_engine_s_last_hurt_is_kept_and_the_kill_unconfirmed(self):
        """ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77 (the review of cec6ba7664): with the combat readout off the console
        prints no blow, shot or killing line (aw_combat.c print_swing and the killing lines print only with it), while
        the done line still names what hurt him last (aw_interact.c died_words). The record keeps that as the engine's
        last hurt and says the killing event is unconfirmed; a hurt printed before the readout went off is never made
        the kill. Up to cec6ba7664 the first said that nothing named the kill and the second named the older blow the
        killer."""
        hook = "the player died (last hurt 0.0 s before: archer's shot, 5.0 health)"
        unconfirmed = ('the killing event unconfirmed: no killing line and no hurt that left him no health printed '
                       '(the combat readout prints them)')
        engine = "; his last hurt by the engine: archer's shot, 5.0 health, 0.0 s before"
        # nothing printed at all: the hook's words kept, the kill unconfirmed
        records, _ = self.records(self.died('DONE', 'You have died.', name='dark', said=hook))
        why = records[0]['why']
        self.assertIn(hook + '; ' + unconfirmed + engine + '; attacking: no fight on him seen to start and not end',
                      why)
        self.assertNotIn('killed by', why)
        # the readout on for an earlier blow that left him 5, then off: that blow is not the kill
        start = 'Combat: dremora (level 9) attacks; seed 1; edict 7, started by on sight (Fight 90); target the player'
        earlier = [start, 'Combat: Fire Damage took 6.0 health from you in 1.0 s (health 7.0 left)',
                   'Combat: dremora -> you: chance 60 roll 12 HIT 2.0 health (slash, swing 100%)', 'DONE',
                   'You have died.']
        records, _ = self.records(self.died(*earlier, name='later', said=hook))
        why = records[0]['why']
        self.assertIn('; ' + unconfirmed + engine + '; attacking: dremora', why)
        self.assertNotIn('killed by', why)
        # no hook: the last hurt printed, said as not shown to end him
        records, _ = self.records(self.died(*earlier, name='nohook'))
        why = records[0]['why']
        self.assertIn('the player died; ' + unconfirmed + "; the last hurt it printed, not shown to end him: dremora's "
                      'blow (slash): 2.0 health, health 7.0 before; attacking: dremora', why)
        self.assertNotIn('killed by', why)

    def test_each_hurt_is_judged_by_its_own_health_before_and_after(self):
        """ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77 (the review of e626a3429d): a later reading of his health never makes an
        earlier hit the kill. The dremora's slash took him from 7 to 5; a spell's landing then took him from 5 to none
        (aw_mwhost.c prints the landing's own before and after), its damage second after the death: the landing is the
        kill, the dremora never. A reading that disagrees with the health kept (a change not printed) drops the hit
        before it. Up to e626a3429d the landing's reading of none made the 2 health slash the kill."""
        start = 'Combat: dremora (level 9) attacks; seed 1; edict 7, started by on sight (Fight 90); target the player'
        earlier = [start, 'Combat: Fire Damage took 6.0 health from you in 1.0 s (health 7.0 left)',
                   'Combat: dremora -> you: chance 60 roll 12 HIT 2.0 health (slash, swing 100%)']
        spark = ["Combat: Ash Slave's Spark on you: 1 of 1 effects landed, health 5.0 -> 0.0", 'DONE', 'You have died.',
                 'Combat: Shock Damage took 5.0 health from you in 1.0 s (health 0.0 left)']
        records, _ = self.records(self.died(*earlier + spark, name='landed', said='the player died (last hurt 0.0 s '
                                                                                  'before: Shock Damage, 5.0 health)'))
        why = records[0]['why']
        self.assertIn("the player died (last hurt 0.0 s before: Shock Damage, 5.0 health); killed by Ash Slave's "
                      'Spark, on its landing: health 5.0 -> 0.0; attacking: dremora', why)
        self.assertNotIn("dremora's", why)
        # the slash "left him none" by the health kept, but a landing then read him alive at 6: a change not printed
        stale = [start, 'Combat: Fire Damage took 6.0 health from you in 1.0 s (health 2.0 left)',
                 'Combat: dremora -> you: chance 60 roll 12 HIT 2.0 health (slash, swing 100%)',
                 "Combat: Ash Slave's Spark on you: 1 of 1 effects landed, health 6.0 -> 6.0", 'DONE', 'You have died.']
        records, _ = self.records(self.died(*stale, name='stale'))
        why = records[0]['why']
        self.assertIn('the player died; the killing event unconfirmed: no killing line and no hurt that left him no '
                      'health printed (the combat readout prints them), and the done line names no last hurt; '
                      'attacking: dremora', why)
        self.assertNotIn('killed by', why)
        # the same slash, then a landing read on the other side of none, however close: alive at 0.1, the slash
        # was not the kill. Its own 0.1 -> 0.0 makes the landing the kill; its own 0.1 -> 0.1 leaves the second
        # printed after the death the kill. Up to 73b6c1b280 both were within the slack, and the slash the kill
        hook = 'the player died (last hurt 0.0 s before: Shock Damage, 0.1 health)'
        died = ['DONE', 'You have died.', 'Combat: Shock Damage took 0.1 health from you in 1.0 s (health 0.0 left)']
        for name, reading, kill in (
                ('edge-none', '0.1 -> 0.0', "Ash Slave's Spark, on its landing: health 0.1 -> 0.0"),
                ('edge-alive', '0.1 -> 0.1', 'shock damage 0.1 in 1.0 s (no printed landing identifies this effect), '
                                             'health 0.1 before')):
            edge = stale[:3] + ["Combat: Ash Slave's Spark on you: 1 of 1 effects landed, health " + reading] + died
            records, _ = self.records(self.died(*edge, name=name, said=hook))
            why = records[0]['why']
            self.assertIn(hook + '; killed by ' + kill + '; attacking: dremora', why)
            self.assertNotIn("dremora's", why)

    def test_damage_effects_printed_together_leave_the_kill_unconfirmed(self):
        """ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77 (the review of e626a3429d): the readout prints one line a damage effect
        a second, in a fixed order, each with the same health left (aw_combat.c hurt_say). A player at 5 who took 1
        fire and 4 shock in one second reads "0.0 left" on both lines, fire first, whether they print after the death
        or before it: they are named together, and which ended him and his health just before it are said unconfirmed,
        with the engine's last hurt kept. Up to e626a3429d the fire was the kill after the death (with 1.0 before) and
        the shock before it."""
        start = ('Combat: ash_slave (level 9) attacks; seed 1; edict 9, started by on sight (Fight 90); target the '
                 'player')
        frost = 'Combat: Frost Damage took 3.0 health from you in 1.0 s (health 5.0 left)'
        cast = "Combat: ash_slave's Fireball is cast (roll 10, chance 80 %)"
        both = ['Combat: Fire Damage took 1.0 health from you in 1.0 s (health 0.0 left)',
                'Combat: Shock Damage took 4.0 health from you in 1.0 s (health 0.0 left)']
        said = 'the player died (last hurt 0.0 s before: Shock Damage, 4.0 health)'
        # the done line's own words are cut to make room (walk_records): the engine's last hurt is kept in the death's
        expected = ('; the killing event unconfirmed: damage effects printed together left him no health, which of '
                    'them ended him and his health just before it not printed: fire damage 1.0, shock damage 4.0 in '
                    '1.0 s, health 0.0 left; his last hurt by the engine: Shock Damage, 4.0 health, 0.0 s before; '
                    'attacking: ash_slave')
        placements = (('after', [start, frost, cast, 'DONE', 'You have died.'] + both),
                      ('before', [start, frost, cast] + both + ['DONE', 'You have died.']))
        for name, lines in placements:
            records, _ = self.records(self.died(*lines, name='together-' + name, said=said))
            why = records[0]['why']
            self.assertIn(expected, why, name)
            self.assertNotIn('killed by', why, name)
        # with god mode declared the help item, the god-mode fault and the engine's last hurt get their room first:
        # the effects are said shorter and the done line's own words cut, all within the record's characters. Up to
        # 73b6c1b280 the death's words were cut at "his last hurt", the fault with them
        assisted = [wp.assist_head()] + SESSION[:7] + wp.assist_steps() + SESSION[7:]
        item = rc.HELP_ITEM % 'god mode, every attribute and skill 100, fightallhostiles on, smite on'
        short = ('; the kill unconfirmed: fire 1.0, shock 4.0 printed together in 1.0 s left him none; his last hurt '
                 'by the engine: Shock Damage, 4.0 health, 0.0 s before; attacking: ash_slave; %s; ' % rw.DEAD_IN_GOD)
        for name, lines in placements:
            records, _ = self.records(self.died(*lines, script=assisted, name='god-together-' + name, said=said))
            why = records[0]['why']
            self.assertIn(short, why, name)
            self.assertTrue(why.endswith(item), why)
            self.assertLessEqual(len(why), rc.WALK_TEXT_MAX, name)
            self.assertNotIn('killed by', why, name)
        # the help set up before the walk, not declared by the head (each step named: 176 characters), and a longer
        # setup that fills the help's 200: the kill's shortest words with the engine's last hurt and the fault are
        # kept whole, the help said in fewer whole entries with the count of the rest, god mode named. Up to
        # 8004ccc59c the help was kept whole and the fault cut ("a faul", "dead with g"), and the 200 cut in a word
        steps = {'undeclared': wp.assist_steps(),
                 'long': ['cmd dbg god on', 'cmd dbg maxstats', 'cmd dbg fightallhostiles on 2048',
                          'cmd dbg fightallhostiles on 4096', 'cmd dbg smite on', 'cmd dbg npcattack fargoth']}
        kept = ("; the engine's last hurt: Shock Damage, 4.0 health, 0.0 s before; %s; walked with debug help: "
                'setup steps the head does not declare: "dbg god on" (god), ' % rw.DEAD_IN_GOD)
        for kind, setup in steps.items():
            script = SESSION[:7] + setup + SESSION[7:]
            self.assertLessEqual(len(rw.session_help(script, 'into_town_2')), rw.HELP_MAX, kind)
            for name, lines in placements:
                records, _ = self.records(self.died(*lines, script=script, name='%s-%s' % (kind, name), said=said))
                why = records[0]['why']
                self.assertTrue(why.startswith('the kill unconfirmed: fire 1.0, shock 4.0 together in 1.0 s' + kept),
                                why)
                self.assertLessEqual(len(why), rc.WALK_TEXT_MAX, name)
                words = rc.walk_help(records[0])[0]
                self.assertRegex(words, r'\) and \d more$', why)
                self.assertTrue(why.endswith(rc.HELP_ITEM % words), why)
        long = rw.session_help(SESSION[:7] + steps['long'] + SESSION[7:], 'into_town_2')
        self.assertEqual(long, 'setup steps the head does not declare: "dbg god on" (god), "dbg maxstats" (set-stats), '
                               '"dbg fightallhostiles on 2048" (a fight played for the player) and 3 more')
        # one effect alone in its second is still the kill (the real console's Spark, above)
        records, _ = self.records(self.died(start, frost, cast, 'DONE', 'You have died.', both[1].replace(
            '4.0 health', '5.0 health'), name='alone'))
        self.assertIn('the player died; killed by shock damage 5.0 in 1.0 s (no printed landing identifies this '
                      'effect), health 5.0 before; attacking: ash_slave', records[0]['why'])
        # and stopped on a measured bridge too (its stop first, the points walked at its deck's height last), with and
        # without an attacker: every item whole. The attackers go, then the done line's words, the note's, the bridge's
        # and the kill's wording are said shorter; the kill unconfirmed, the engine's last hurt, the fault, the
        # bridge, its points and the help item stay. Up to b12886ef9a the kill's words were cut to "th" behind the
        # attacker, the last hurt lost, and with no attacker the fault cut too
        path = self.saved / 'into_town_2.awpoint'
        drawn = path.read_text(encoding='ascii').split('\n')
        at = drawn.index('%d %d %d' % BALMORA[1])
        drawn[at:at] = ['# bridge: bridge ref 77 ex_t_bridge_07; drawn points 2-2 walked as one straight leg on its '
                        'deck, Z 210 to 220']
        path.write_text('\n'.join(drawn), encoding='ascii', newline='\n')
        whole = ("at bridge ref 77 ex_t_bridge_07: on its deck, points 2-3; the kill unconfirmed: fire 1.0, shock 4.0 "
                 "together in 1.0 s; the engine's last hurt: Shock Damage, 4.0 health, 0.0 s before; %s; measured Z "
                 'at points 2-3; %s' % (rw.DEAD_IN_GOD, item))
        for name, lines in placements + tuple((n + '-alone', [x for x in v if x != start]) for n, v in placements):
            records, _ = self.records(self.died(*lines, script=assisted, name='bridge-' + name, said=said))
            why = records[0]['why']
            self.assertEqual(why, whole, name)
            self.assertLessEqual(len(why), rc.WALK_TEXT_MAX, name)
            self.assertEqual(rc.walk_help(records[0])[0], 'god mode, every attribute and skill 100, fightallhostiles '
                                                          'on, smite on', name)
        # a cut is after a whole word, never inside one or inside brackets
        self.assertEqual(rw.cut_words('failed: blocked: point -1 -2 -3 (waypoint 3 of 3) the route', 40),
                         'failed: blocked: point -1 -2 -3')
        self.assertEqual(rw.cut_words('blocked: in the way: a_rock', 16), 'blocked: in the')

    def test_what_blocks_a_corridor_leg_survives_the_cut(self):
        """ROUTE-WALK-DETOUR-LEAVES-LINE-77 (the review of 30e2c3b714): a walk blocked with its plan's search kept to
        the leg's corridor names what is in its way first in its done line (aw_interact.c lr_corridor_words, the
        object's words from aw_pathfind.c AW_PathfindLocalWall), so the record's cut to 200 characters keeps the
        object's name and reference, behind a waypoint's point and long signed coordinates, and a candidate is said
        one. The line is built from the engine's own formats; up to 30e2c3b714 the corridor's numbers came first and
        the name was cut off."""
        glue = (SRC / 'aw_interact.c').read_text(encoding='latin-1')
        body = glue[glue.index('static void lr_corridor_words('):]
        body = body[:body.index('\n}\n')]
        formats = c_formats(body, 'Q_snprintf(')
        way = next((f for f in formats if f.startswith('in the way%s: ')), None)
        self.assertEqual(way, 'in the way%s: %s, the step closed at local %ld %ld %ld%s')
        band = next(f for f in formats if 'searched only within' in f)
        self.assertEqual(band, "; the local route searched only within %ld of the leg's drawn line (from local %ld %ld "
                               "to %ld %ld), %ld steps closed at that edge")
        self.assertLess(body.index('"in the way%s: '), body.index('searched only within'))
        self.assertIn('candidate?" (a candidate)":""', body)
        wall = (SRC / 'aw_pathfind.c').read_text(encoding='latin-1')
        wall = wall[wall.index('int AW_PathfindLocalWall('):]
        model = c_formats(wall[:wall.index('\n}\n')], 'words(')[0]
        self.assertEqual(model, '%s (reference %u, model %u) at local %ld %ld %ld')
        name = 'terrain_rock_rm_12_redmountain'
        what = model % (name, 4294967295, 4294967295, -123456, -123456, -12345)
        for candidate in (' (a candidate)', ''):
            words = way % (candidate, what, -123456, -123456, -12345, ' (global -1234567 -1234567 -123456)') + band % (
                64, -123456, -123456, -123456, -123456, 1234)
            detail = ('point -123456 -123456 -12345 (waypoint 125 of 141, swim) ' + words + "; no way to point 125 "
                      "of 141 within the local route's lattices (the widest 64 by 64 points 16 apart, 1008 units a "
                      'side, searched to its end) round local -123456 -123456 -12345')
            raw = self.raw('r002')
            run = Run.make(self.dir / ('wall%d' % len(candidate)), [
                start_line('into_town_2', raw, 1, 3), done_line('into_town_2', 1, 3, 'failed', detail=detail)],
                SESSION)
            why = self.records(run)[0][0]['why']
            self.assertTrue(why.startswith('failed: blocked: point -123456 -123456 -12345 (waypoint 125 of 141, '
                                           'swim) in the way%s: ' % candidate), why)
            self.assertIn(name + ' (reference 4294967295, model 4294967295)', why[:200])

    def test_the_engine_prints_what_the_reader_matches(self):
        interact = (SRC / 'aw_interact.c').read_text(encoding='latin-1')
        # ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77: the lines death_words reads, and the done line's last hurt
        combat = (SRC / 'aw_combat.c').read_text(encoding='latin-1')
        for words in ('"Combat: %s -> %s: chance %ld roll %ld %s%s"',
                      '"Combat: %s took %.1f health from you in %.1f s (health %.1f left)\\n"',
                      '"Combat: you have been killed by %s\\n"', '"Combat: %s\'s %s %s (roll %d, chance %.0f %%)\\n"',
                      '"Combat: %s (level %ld) %s%s; seed %lu; edict %d, started by %s; target %s\\n"',
                      '"Combat: %s is dead\\n"', '"Combat: %s cannot reach you and flees (at ',
                      'aw_combat_last_hurt=hurt_last_words', '"Combat: %s shoots (%d left)\\n"',
                      'hurt_last(s->f.name,"shot",out.damage);', 'hurt_last(s->f.name,"blow",out.damage);'):
            self.assertIn(words, combat)
        # the killing line right after the blow's and the shot's own line, naming the attacker
        for head in ('    print_swing(s->f.name,"you",0,s->f.creature==1,&out);', ):
            at = combat.index(head)
            self.assertIn('if(readout.value)Con_Printf("Combat: you have been killed by %s\\n",s->f.name);',
                          combat[at:at + 400])
        mwhost = (SRC / 'aw_mwhost.c').read_text(encoding='latin-1')
        self.assertIn('"Combat: %s\'s %s on you: %s lands, magnitude %.1f for %.0f s (resisted %.0f %%)\\n"', mwhost)
        self.assertIn('"Combat: %s\'s %s on you: %d of %d effects landed, health %.1f -> %.1f\\n"', mwhost)
        self.assertIn('Con_Printf("You have died.%s\\n"', (SRC / 'aw_view.c').read_text(encoding='latin-1'))
        self.assertIn('"the player died (last hurt %.1f s before: %s)"', interact)
        self.assertEqual(interact.count('AW_PlayerDead()?"the player died":'), 0)
        scene = (SRC / 'aw_scene.c').read_text(encoding='latin-1')
        for words in ('"teleport-assisted":ix.fly_debug?"debug-assisted (dbg levitate)"', '", in the assisted lane (',
                      '"%s, after a STUCK (dbg stucktest)"', '"%s: done: %s: %s %s; at %s; %s; route %s"'):
            self.assertIn(words, interact)
        for words in ('"Debug teleport: %s at', '"Teleport to the map marker: ', '"dbg tp: the load has arrived; '):
            self.assertIn(words, scene)
        self.assertIn('"dbg tp id: at %s: map', (SRC / 'aw_tpplaces.c').read_text(encoding='latin-1'))
        self.assertIn("key_lines[edit_line][0] = ']'", (SRC / 'keys.c').read_text(encoding='latin-1'))


NOT_WALKED = ROOT / 'tests' / 'route_walk_not_walked'     # a session of route r186 that ended before its walk began
R186 = 'local_road_to_solsthei.awpoint'


class NotWalked(unittest.TestCase):
    """A route walk session of route r186 on v0.0.77-dev5 (tests/route_walk_not_walked: its SESSION-REPORT.json,
    script.txt, its console log's last lines and the file it put for the game) that ended before its walk began: the
    map its setup teleport loaded (sl0070) never settled. The read-back writes it as "not walked" with the session's
    own reason, the map and the setup position, where it wrote nothing before; the route's verdict stays its newest
    walk's (ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77: a failed walk names why)."""

    PLACE = 'map sl0070, Exterior, the setup position global -183528 199898 1379 (its dbg tp from map seyda)'
    WHY = 'the map did not load and settle in 120 s'

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.saved = self.dir / 'saved'
        self.saved.mkdir()
        shutil.copyfile(NOT_WALKED / R186, self.saved / R186)
        (self.saved / waypoint_index.INDEX).write_text(
            '%s\nr186\t%s\tLocal road to Solstheim, Bjorn\t(Local Road)\tSolstheim, Bjorn\t\t\n' % (
                waypoint_index.HEADER, R186), encoding='ascii', newline='\n')
        self.run = self.session('r186-20261228-010948')
        self.raw = (NOT_WALKED / R186).read_bytes()

    def tearDown(self):
        self.tmp.cleanup()

    def session(self, name, copy=True, report=True):
        """The fixture's run folder as the session left it: its console log, script, report, and (COPY) the file it
        put for the game."""
        run = self.dir / name
        (run / 'logs').mkdir(parents=True)
        shutil.copyfile(NOT_WALKED / 'console.txt', run / 'logs' / 'console.log')
        shutil.copyfile(NOT_WALKED / 'script.txt', run / 'script.txt')
        if report:
            shutil.copyfile(NOT_WALKED / 'SESSION-REPORT.json', run / 'SESSION-REPORT.json')
        if copy:
            (run / 'awctl' / 'awdbg' / 'waypoints').mkdir(parents=True)
            shutil.copyfile(NOT_WALKED / R186, run / 'awctl' / 'awdbg' / 'waypoints' / R186)
        at = datetime.datetime(2026, 12, 27, 23, 15, tzinfo=datetime.timezone.utc).timestamp()
        os.utime(run / 'logs' / 'console.log', (at, at))
        return run

    def test_a_session_that_ended_before_its_walk_began_is_written_not_walked(self):
        records, notes = rw.walk_records(self.saved, [self.run])
        self.assertEqual(notes, [])
        self.assertEqual(records, [{'id': 'r186', 'result': rc.NOT_WALKED, 'build': 'v0.0.77-dev5 a050128',
                                    'run': 'r186-20261228-010948', 'utc': '2026-12-27 23:15 UTC', 'file': R186,
                                    'bytes': len(self.raw), 'fnv1a': '%08x' % awpoint.fnv1a(self.raw), 'point': None,
                                    'place': self.PLACE, 'why': self.WHY}])
        # the session's steps: the file it carries, the setup position before the walk's goto step
        script = (NOT_WALKED / 'script.txt').read_text(encoding='latin-1').split('\n')
        self.assertEqual(rw.session_walks(script), [('local_road_to_solsthei', self.raw.decode('ascii'),
                                                     '-183528 199898 1379')])
        # without the file it put for the game, the text it carries names the same bytes
        records, _ = rw.walk_records(self.saved, [self.session('no-copy', copy=False)])
        self.assertEqual((records[0]['bytes'], records[0]['fnv1a']), (len(self.raw), '%08x' % awpoint.fnv1a(self.raw)))
        # a session without its report: the build given, the reason says the report is missing
        records, _ = rw.walk_records(self.saved, [self.session('no-report', report=False)], build='v0.0.77-dev5')
        self.assertEqual(records[0]['why'], 'the session left no SESSION-REPORT.json')
        # a session whose walk began is never "not walked"
        run = self.session('begun')
        with open(run / 'logs' / 'console.log', 'a', encoding='latin-1') as f:
            f.write(start_line('local_road_to_solsthei', self.raw, 1, 5) + '\n')
        records, _ = rw.walk_records(self.saved, [run])
        self.assertEqual(records, [])
        # the record reads back; a v1 line or one without its why is no such record
        line = rc.walk_line(rw.walk_records(self.saved, [self.run])[0][0])
        self.assertIsNone(rc.parse_walk(line)[1])
        self.assertIn('a v2 record', rc.parse_walk('r186\tnot walked\tv0.0.77-dev5\trun\t2026-12-27 23:15 UTC')[1])
        self.assertIn('names why', rc.parse_walk(line[:line.rindex('\t')] + '\t-')[1])

    def test_the_read_back_writes_it_and_the_verdict_stays_the_newest_walks(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(rw.main(['walked', str(self.saved), str(self.run)]), 0)     # before: exit 1, nothing
        self.assertIn('r186 %s: not walked on v0.0.77-dev5 a050128 run r186-20261228-010948; at %s; %s' % (
            R186, self.PLACE, self.WHY), out.getvalue())
        walks, problems = rc.read_walks(self.saved)
        self.assertEqual((problems, [w['result'] for w in walks['r186']]), ([], [rc.NOT_WALKED]))
        _, _, rows = rw.walked(self.saved, [], stamp='2026-12-28 00:00 UTC')
        self.assertEqual((rows[0]['verified'], rows[0]['walk_mark']), (False, None))      # nothing on the map to mark
        self.assertEqual(rows[0]['in_game'], 'not walked: a session on v0.0.77-dev5 a050128 run r186-20261228-010948 '
                                             '2026-12-27 23:15 UTC ended before the walk began: %s; at %s' % (
                                                 self.WHY, self.PLACE))
        # a walk that passed before it: the route stays verified, the session said after the verdict
        passed = {'id': 'r186', 'result': 'passed', 'build': 'v0.0.77-dev4 0123abc', 'run': 'run-0',
                  'utc': '2026-12-26 12:00 UTC', 'file': R186, 'bytes': len(self.raw),
                  'fnv1a': '%08x' % awpoint.fnv1a(self.raw), 'point': None, 'place': 'map seyda', 'why': None}
        (self.saved / rc.WALKS).rename(self.dir / 'walks-first.txt')
        rc.append_walks(self.saved, [passed])
        _, _, rows = rw.walked(self.saved, [self.run], stamp='2026-12-28 00:00 UTC')
        self.assertTrue(rows[0]['verified'])
        self.assertEqual(rows[0]['walk']['result'], 'passed')
        self.assertEqual(rows[0]['walk_mark']['result'], 'passed')
        self.assertTrue(rows[0]['in_game'].startswith('passed on v0.0.77-dev4 0123abc run run-0 2026-12-26 12:00 UTC; '
                                                      'then not walked: a session on v0.0.77-dev5'), rows[0]['in_game'])
        self.assertEqual(rc.newest_walk([]), (None, None))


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


DIED_HARNESS = r'''#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#define Q_snprintf snprintf
enum {FB_FIGHT=1};
static struct {int stage;} ix;
static const char *const stage_words[]={"walking to its point"};
static char said[640];
static void fail(const char *reason,const char *fmt,...){
    va_list ap;(void)reason;va_start(ap,fmt);vsnprintf(said,sizeof(said),fmt,ap);va_end(ap);
}
@HOOK@
@WORDS@
static void died_case(int was,int e,int k){
@CASE@
}
static const char *hurt(float *ago){*ago=1.5f;return "dremora's blow, 4.0 health";}
int main(void){
    (void)died_words;   /* the died case may not call it (up to 30e2c3b714): its words then show it */
    died_case(FB_FIGHT,2,1);puts(said);
    died_case(0,2,1);puts(said);
    aw_combat_last_hurt=hurt;
    died_case(FB_FIGHT,2,1);puts(said);
    died_case(0,2,1);puts(said);
    return 0;
}
'''


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class FightBackDeath(unittest.TestCase):
    """ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77 (the review of 30e2c3b714): a walk that dies in dbg autorest's fight back,
    or while the walk holds for the rest, says what hurt him last as every other death of a walk says it (aw_interact.c
    fb_stop's died case through died_words; nothing else of the fight back is changed here); with the hook null (a
    fixture, nothing hurt him) the words as before. Built and run from the engine's own source: died_words, its hook
    and fb_stop's died case. Up to 30e2c3b714 both deaths said only that the player died."""

    def test_the_fight_back_and_the_rest_deaths_say_the_last_hurt(self):
        glue = (SRC / 'aw_interact.c').read_text(encoding='latin-1')
        hook = 'const char *(*aw_combat_last_hurt)(float *ago);'
        self.assertIn('\n' + hook + '\n', glue)
        words = glue[glue.index('static const char *died_words(void){'):]
        words = words[:words.index('\n}\n') + 3]
        stop = glue[glue.index('static void fb_stop(int why,int was,int e,int k){'):]
        stop = stop[:stop.index('\n}\n')]
        case = stop[stop.index('case AW_IX_FB_WHY_DIED:'):]
        case = case[case.index('\n') + 1:case.index('break;')]
        source = DIED_HARNESS.replace('@HOOK@', hook).replace('@WORDS@', words).replace('@CASE@', case)
        with tempfile.TemporaryDirectory() as tmp:
            c, exe = Path(tmp) / 'died.c', Path(tmp) / 'died'
            c.write_text(source, encoding='latin-1')
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', str(c), '-o', str(exe)],
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr + source)
            out = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60).stdout.split('\n')
        last = "the player died (last hurt 1.5 s before: dremora's blow, 4.0 health)"
        self.assertEqual(out[:4], ['the player died in the fight back (2 enemies met, 1 killed) while walking to its '
                                   'point', 'the player died while the walk held for the rest',
                                   last + ' in the fight back (2 enemies met, 1 killed) while walking to its point',
                                   last + ' while the walk held for the rest'])
        # the died case alone calls it, at both of its ends; no other end of fb_stop says the death words
        died = stop[stop.index('case AW_IX_FB_WHY_DIED:'):]
        died = died[:died.index('break;')]
        self.assertEqual(died.count('died_words()'), 2)
        self.assertEqual(died.count('fail("interrupted"'), 2)
        self.assertEqual(stop.count('died_words()'), 2)
        # the walk-on-hurt stops (restfight, RESTFIGHT): one more fighter than the walk keeps, and a given-up
        # recovery; each its own one end and its own words, never the death words
        for why, said in (('KEPT', 'the walk keeps %d fighters already'),
                          ('FAILED', "a walk gave up on dbg autorest's recovery after the fight")):
            part = stop[stop.index('case AW_IX_FB_WHY_%s:' % why):]
            part = part[:part.index('break;')]
            self.assertEqual(part.count('fail("interrupted"'), 1, why)
            self.assertIn(said, part, why)
            self.assertNotIn('died_words', part, why)


if __name__ == '__main__':
    unittest.main()
