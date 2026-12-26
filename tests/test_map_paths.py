# SPDX-License-Identifier: GPL-3.0-only
"""The Toolkit Map's path files (tools/map_paths.py): the .awpoint as the engine's reader takes it (TITLE, the place,
FOLLOWGROUND, the points, NOTE, FIND), the page's save, the example and inbox files, the coordinates' one rounding,
and the elevation profile's climb. Synthetic paths only (no game data)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import map_paths as mp  # noqa: E402


def text(*body, head=('AWPOINT 1',)):
    return '\n'.join(list(head) + list(body)) + '\n'


def save(points, **extra):
    doc = {'format': mp.PATH_FORMAT, 'name': 'seyda-test', 'created': '2026-12-26 10:00:00 UTC', 'map': 'ab12',
           'colour': '#4da3ff', 'kind': 'manual', 'points': points}
    doc.update(extra)
    return doc


class Format(unittest.TestCase):
    def test_round_trip_holds_every_part(self):
        t = mp.awpoint_text([[-10957, -72364, 282], [-11200, -72100, 300]], 'seyda-test', '#4DA3FF', ['kind=manual'],
                            notes=[['requires swimming or Water Walking to get across here'], []],
                            title='Seyda Neen to the census door', nodes=['door:113864', None],
                            find={'kind': 'npc', 'record': 'caius cosades'}, followground=False)
        lines = t.splitlines()
        self.assertEqual(lines[0], 'AWPOINT 1')
        self.assertEqual(lines[1], 'TITLE Seyda Neen to the census door')
        self.assertEqual(lines[lines.index('EXTERIOR') + 1], 'FOLLOWGROUND off')
        self.assertEqual(lines[-1], 'FIND npc "caius cosades"')
        got = mp.parse_awpoint(t)
        self.assertEqual(got['points'], [[-10957, -72364, 282], [-11200, -72100, 300]])
        self.assertEqual(got['notes'][0], ['requires swimming or Water Walking to get across here'])
        self.assertEqual(got['nodes'], ['door:113864', None])
        self.assertEqual(got['title'], 'Seyda Neen to the census door')
        self.assertEqual(got['find'], {'kind': 'npc', 'record': 'caius cosades'})
        self.assertFalse(got['followground'])
        self.assertEqual((got['name'], got['colour']), ('seyda-test', '#4da3ff'))
        for line in lines:
            self.assertLessEqual(len(line.encode('utf-8')), mp.MAX_LINE)

    def test_followground_is_on_by_default_and_written(self):
        t = mp.awpoint_text([[1, 2, 3]])
        self.assertIn('EXTERIOR\nFOLLOWGROUND on\n1 2 3\n', t)
        self.assertTrue(mp.parse_awpoint(text('EXTERIOR', '1 2 3'))['followground'])      # absent means on
        self.assertTrue(mp.parse_awpoint(t)['followground'])
        self.assertNotIn('# z', t)                                   # no height comment: Z is the number on the line

    def test_followground_refusals_name_the_line(self):
        cases = {text('EXTERIOR', '1 2 3', 'FOLLOWGROUND on'): 'line 4: a FOLLOWGROUND after a point',
                 text('EXTERIOR', 'FOLLOWGROUND on', 'FOLLOWGROUND off', '1 2 3'): 'line 4: a second FOLLOWGROUND',
                 text('EXTERIOR', 'FOLLOWGROUND yes', '1 2 3'): 'line 3: FOLLOWGROUND is on or off',
                 text('FOLLOWGROUND on', 'EXTERIOR', '1 2 3'): 'line 2: the place first'}
        for t, why in cases.items():
            with self.assertRaises(ValueError) as e:
                mp.parse_awpoint(t)
            self.assertIn(why, str(e.exception), t)

    def test_find_forms(self):
        for line, want in (('FIND npc fargoth', {'kind': 'npc', 'record': 'fargoth'}),
                           ('FIND npc "caius cosades"', {'kind': 'npc', 'record': 'caius cosades'}),
                           ('FIND npc ref 41523', {'kind': 'npc', 'ref': 41523}),
                           ('FIND door ref 113864', {'kind': 'door', 'ref': 113864}),
                           ('FIND door "ref"', {'kind': 'door', 'record': 'ref'}),
                           ('FIND door ex_common_door_01', {'kind': 'door', 'record': 'ex_common_door_01'})):
            got = mp.parse_awpoint(text('EXTERIOR', '1 2 3', line, '# a comment after it'))
            self.assertEqual(got['find'], want, line)
            self.assertEqual(mp.find_line(want), line)                 # the writer writes the same line back

    def test_find_refusals_name_the_line(self):
        cases = {text('EXTERIOR', 'FIND npc fargoth', '1 2 3'): 'line 3: a FIND before a point',
                 text('EXTERIOR', '1 2 3', 'FIND npc a', 'FIND npc b'): 'line 5: a second FIND',
                 text('EXTERIOR', '1 2 3', 'FIND creature x'): 'line 4: an unknown FIND kind',
                 text('EXTERIOR', '1 2 3', 'FIND npc'): 'line 4: FIND npc without its target',
                 text('EXTERIOR', '1 2 3', 'FIND'): 'line 4: a FIND without its kind',
                 text('EXTERIOR', '1 2 3', 'FIND npc ref'): 'line 4: FIND npc ref without its reference',
                 text('EXTERIOR', '1 2 3', 'FIND door ref 12x'): 'line 4: a bad FIND reference',
                 text('EXTERIOR', '1 2 3', 'FIND door ref 0'): 'line 4: a bad FIND reference',
                 text('EXTERIOR', '1 2 3', 'FIND npc caius cosades'): 'line 4: a FIND record id with a blank is quoted',
                 text('EXTERIOR', '1 2 3', 'FIND npc "caius'): 'line 4: a quoted FIND record id',
                 text('EXTERIOR', '1 2 3', 'FIND npc fargoth', '4 5 6'): 'line 5: only comments may follow the FIND line',
                 text('EXTERIOR', '1 2 3', 'FIND npc fargoth', 'NOTE late'): 'line 5: only comments may follow'}
        for t, why in cases.items():
            with self.assertRaises(ValueError) as e:
                mp.parse_awpoint(t)
            self.assertIn(why, str(e.exception), t)
        with self.assertRaises(ValueError):
            mp.awpoint_text([[1, 2, 3]], find={'kind': 'npc', 'record': 'x' * 65})
        with self.assertRaises(ValueError):
            mp.clean_find({'kind': 'npc', 'record': 'a', 'ref': 3})       # one target, never both

    def test_title_and_note_rules(self):
        with self.assertRaises(ValueError):
            mp.parse_awpoint(text('EXTERIOR', '1 2 3', 'TITLE late'))
        with self.assertRaises(ValueError):
            mp.parse_awpoint(text('TITLE ' + 'x' * 81, 'EXTERIOR', '1 2 3'))
        with self.assertRaises(ValueError) as e:
            mp.parse_awpoint(text('EXTERIOR', '1 2 3', *['NOTE n%d' % k for k in range(5)]))
        self.assertIn('line 8: more than 4 NOTE lines', str(e.exception))
        with self.assertRaises(ValueError):
            mp.clean_notes(['x' * 121])
        with self.assertRaises(ValueError):
            mp.parse_awpoint(text('EXTERIOR', '1 2 3', '# ' + 'x' * 127))            # a line over 128 bytes
        self.assertEqual(mp.clean_notes(['  keep to the road  ', '']), ['keep to the road'])

    def test_one_rounding_half_up_as_the_page(self):
        # the page rounds with Math.round (half up); the files and the server the same way
        for v, want in ((2.5, 3), (-2.5, -2), (-2.6, -3), (0.49, 0), (-0.5, 0), (1e6 + 0.5, 1000001)):
            self.assertEqual(mp._int(v), want, v)
        for bad in (float('nan'), float('inf'), True, '3', 10 ** 7):
            with self.assertRaises(ValueError):
                mp._int(bad)


class Saves(unittest.TestCase):
    def test_follow_ground_on_writes_the_surface_z_off_keeps_its_own(self):
        on = mp.check_path(save([{'g': [100, 200, 55], 'zsrc': 'land'}, {'g': [300, 200, 0], 'zsrc': 'water'}]))
        t = mp.path_awpoint(on)
        self.assertIn('FOLLOWGROUND on\n100 200 55\n300 200 0\n', t)
        back = mp.awpoint_path(t)
        self.assertTrue(back['followground'])
        self.assertEqual([p['g'] for p in back['points']], [[100, 200, 55], [300, 200, 0]])
        off = mp.check_path(save([{'g': [100, 200, 900], 'zsrc': 'own'}], followground=False))
        t = mp.path_awpoint(off)
        self.assertIn('FOLLOWGROUND off\n100 200 900\n', t)
        back = mp.awpoint_path(t)
        self.assertFalse(back['followground'])
        self.assertEqual(back['points'][0]['g'], [100, 200, 900])
        self.assertEqual(back['points'][0]['zsrc'], 'own')
        with self.assertRaises(ValueError):
            mp.check_path(save([{'g': [1, 2, 3]}], followground='yes'))
        with self.assertRaises(ValueError):
            mp.check_path(save([{'g': [1, 2, 3], 'zsrc': 'air'}]))

    def test_save_keeps_find_title_note_and_nodes(self):
        doc = mp.check_path(save([{'g': [1.4, 2.5, -2.5], 'notes': ['a'], 'node': 'place:Seyda Neen'}],
                                 title='A title', note='line one\nline two', find={'kind': 'door', 'ref': '113864'}))
        self.assertEqual(doc['points'][0]['g'], [1, 3, -2])
        self.assertEqual(doc['find'], {'kind': 'door', 'ref': 113864})
        back = mp.awpoint_path(mp.path_awpoint(doc))
        self.assertEqual((back['title'], back['note'], back['find']), ('A title', 'line one\nline two', doc['find']))
        self.assertEqual(back['points'][0]['node'], 'place:Seyda Neen')

    def test_point_comments_round_trip(self):
        comments = ['swim or Water Walking here\n\n\tthe reeds hide a ledge', None, ('ab ' * 90).strip(),
                    'caf\u00e9 ' * 40 + 'end', 'x' * mp.MAX_COMMENT]
        doc = mp.check_path(save([{'g': [k, k, k], 'comment': c, 'notes': ['n'] if k == 2 else []}
                                  for k, c in enumerate(comments)], note='the whole path: ' + ('w ' * 80).strip()))
        self.assertEqual([p.get('comment') for p in doc['points']], comments)
        text = mp.path_awpoint(doc)
        for line in text.splitlines():
            self.assertLessEqual(len(line.encode('utf-8')), mp.MAX_LINE)
            self.assertFalse(line.endswith((' ', '\t')), 'no written line ends in a blank: %r' % line)
        self.assertIn('# comment:\n', text)                                      # its empty line
        lines = text.splitlines()
        at = lines.index('2 2 2')
        self.assertTrue(lines[at + 1].startswith('# comment: ab ab') and lines[at + 2].startswith('# comment+ '))
        after = at + 1
        while lines[after].startswith('# comment'):
            after += 1
        self.assertEqual((after - at - 1, lines[after]), (3, 'NOTE n'))              # after its comment, its notes
        back = mp.awpoint_path(text)
        self.assertEqual([p.get('comment') for p in back['points']], comments)       # JSON -> .awpoint -> JSON
        self.assertEqual(back['note'], doc['note'])                                   # the path's own note too
        self.assertEqual(back['points'][2]['notes'], ['n'])
        got = mp.parse_awpoint(text)
        self.assertFalse(any(c.startswith('comment') for c in got['comments']), 'never a head comment')
        _, inbox = mp.inbox_awpoint(text, None, '2026-12-26 10:00:00 UTC', 'path-20261226-100000')
        self.assertEqual(mp.parse_awpoint(inbox)['point_comments'], comments)        # the inbox file keeps them
        _, example = mp.example_awpoint(text, 'Seyda Neen', 'Pelagiad', '2026-12-26 10:00:00 UTC')
        self.assertEqual(mp.parse_awpoint(example)['point_comments'], comments)      # and the library's
        self.assertEqual(mp.clean_comment('keep left  \r\nhere\t\n'), 'keep left\nhere')
        self.assertIsNone(mp.clean_comment(' \n '))
        for bad in ('a\x01b', 'x' * (mp.MAX_COMMENT + 1), 3):
            with self.assertRaises(ValueError):
                mp.clean_comment(bad)

    def test_example_file(self):
        t = mp.awpoint_text([[1, 2, 3], [4, 5, 6]], 'drawn', comments=['kind=manual'],
                            find={'kind': 'npc', 'record': 'fargoth'}, followground=True)
        name, out = mp.example_awpoint(t, 'Seyda Neen', 'Pelagiad', '2026-12-26 10:00:00 UTC')
        self.assertEqual(name, 'seyda-neen-to-pelagiad.awpoint')
        got = mp.parse_awpoint(out)
        self.assertEqual(got['head'], {'from': 'Seyda Neen', 'to': 'Pelagiad', 'drawn by': 'the maintainer',
                                       'saved': '2026-12-26 10:00:00 UTC'})
        self.assertEqual(got['title'], 'Seyda Neen to Pelagiad')                     # its own, else START to END
        self.assertEqual(got['find'], {'kind': 'npc', 'record': 'fargoth'})
        with self.assertRaises(ValueError):
            mp.example_awpoint(t, 'Seyda Neen', 'seyda neen', '2026-12-26 10:00:00 UTC')
        with self.assertRaises(ValueError):
            mp.example_awpoint(t, 'A very long place name for a start', 'and another long one', '2026-12-26 10:00 UTC')

    def test_inbox_file_keeps_the_note_word_for_word(self):
        note = 'go round the hill,\nnot over it\tplease\n' + 'x' * 300
        name, out = mp.inbox_awpoint(mp.awpoint_text([[1, 2, 3]], followground=False), note,
                                     '2026-12-26 10:00:00 UTC', 'path-20261226-100000')
        got = mp.parse_awpoint(out)
        self.assertEqual(name, 'path-20261226-100000.awpoint')
        self.assertEqual(got['note'], note)
        self.assertEqual(got['head']['state'], 'unfinished, no title given')
        self.assertFalse(got['followground'])
        for line in out.splitlines():
            self.assertLessEqual(len(line.encode('utf-8')), mp.MAX_LINE)


class Profile(unittest.TestCase):
    A, B = [-14416, -18800, 379], [-15920, -17296, 1129]      # a stretch that climbs 750 units from a bridge

    def test_the_climb_from_the_bridge_is_obvious(self):
        run = ((self.A[0] - self.B[0]) ** 2 + (self.A[1] - self.B[1]) ** 2) ** 0.5

        def land(x, y):                                       # a bank: flat at the deck, then a wall 750 high
            d = ((x - self.A[0]) ** 2 + (y - self.A[1]) ** 2) ** 0.5
            return 379 + 750 * min(1.0, max(0.0, (d - 1000) / 200))
        got = mp.profile([self.A, self.B], land, own=[False, False])
        leg = got['legs'][0]
        self.assertEqual(leg['rise'], 750)
        self.assertTrue(leg['climb'])                         # labelled with its rise
        self.assertTrue(leg['steep'])                         # past the walkable slope (AW_WALKABLE_Z 0.69)
        self.assertGreater(leg['steepest'], mp.SLOPE_RISE)
        self.assertAlmostEqual(got['samples'][-1][0], run, places=3)
        flat = mp.profile([self.A, [self.B[0], self.B[1], 379]], lambda x, y: 379.0, own=[False, False])
        self.assertFalse(flat['legs'][0]['steep'] or flat['legs'][0]['climb'])

    def test_a_deck_is_walked_on_never_the_riverbed_under_it(self):
        a, b = [0, 0, 379], [1024, 0, 379]                   # a bridge deck, both ends with their own Z
        got = mp.profile([a, b], lambda x, y: 100.0, own=[True, True])
        self.assertTrue(all(s[4] == 379 for s in got['samples']))
        self.assertTrue(all(s[3] == 100.0 for s in got['samples']))   # the land kept apart from the walked height
        self.assertFalse(got['legs'][0]['steep'])

    def test_simplify_keeps_the_climb(self):
        pts = [[0, 0, 0], [100, 0, 0], [200, 0, 400], [300, 0, 400]]
        kept = mp.simplify(pts, 24, rise=24)
        self.assertIn([200, 0, 400], kept)
        self.assertEqual(mp.simplify([[0, 0, 0], [100, 1, 0], [200, 0, 0]], 24), [[0, 0, 0], [200, 0, 0]])


if __name__ == '__main__':
    unittest.main()
