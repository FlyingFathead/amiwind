# SPDX-License-Identifier: GPL-3.0-only
"""The Toolkit Map's path files (tools/map_paths.py): the .awpoint as the engine's reader takes it (TITLE, the place,
FOLLOWGROUND, the points, NOTE, FIND), the page's save, the example and inbox files, the coordinates' one rounding,
and the elevation profile's climb. Synthetic paths only (no game data)."""
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import map_paths as mp  # noqa: E402

# place names as typed and as an example's file keeps them (map_paths.example_place; the page's examplePlace gives the
# same, tests/test_toolkit_map.py hands these to it)
PLACE_CLEAN = [('Road (local)', 'Road local'), ("Yakaridan Camp, Kitbael's Yurt", "Yakaridan Camp, Kitbael's Yurt"),
               ('  Seyda Neen  ', 'Seyda Neen'), ('Vivec: Foreign Quarter / Plaza', 'Vivec Foreign Quarter Plaza'),
               ('Ald-ruhn [Redoran]!', 'Ald-ruhn Redoran'), ('Hla Oad.', 'Hla Oad'), ('(Moonmoth) fort', 'Moonmoth fort'),
               ('Ébonheart', 'Ebonheart'), ('-Pelagiad-', 'Pelagiad'), ('Mournhold – Godsreach', 'Mournhold Godsreach'),
               ('Solstheim, the long road from Fort Frostmoth to Skaal Village',
                'Solstheim, the long road from Fort'),
               ('A' * 45, 'A' * 40)]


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
        # MAP-SAME-START-END-REFUSED-77: a start and an end at one place is a loop, road like any other route: its
        # example is around-PLACE, titled "Around PLACE" without a title of its own, with one warning line in its head,
        # never refused
        name, out = mp.example_awpoint(t, 'Seyda Neen', 'seyda neen', '2026-12-26 10:00:00 UTC')
        self.assertEqual(name, 'around-seyda-neen.awpoint')
        got = mp.parse_awpoint(out)
        self.assertEqual(got['head'], {'from': 'Seyda Neen', 'to': 'seyda neen', 'drawn by': 'the maintainer',
                                       'saved': '2026-12-26 10:00:00 UTC'})
        self.assertEqual(out.count('\n# warning: the start and the end are the same place\n'), 1)
        self.assertEqual((got['title'], got['points']), ('Around Seyda Neen', [[1, 2, 3], [4, 5, 6]]))
        # made again from its own file (a loop saved, then sent again): still one warning line
        self.assertEqual(mp.example_awpoint(out, 'Seyda Neen', 'Seyda Neen', '2026-12-26 10:00:00 UTC')[1]
                         .count('# warning:'), 1)
        self.assertEqual(mp.example_awpoint(t, 'Seyda Neen', 'Pelagiad', '2026-12-26 10:00:00 UTC')[1].count('# warning'),
                         0)
        self.assertEqual(mp.example_name('Ghostgate', 'GHOSTGATE'), 'around-ghostgate')
        self.assertTrue(mp.same_place('Ghostgate', 'ghostgate'))
        self.assertFalse(mp.same_place('Ghostgate', 'Ghostgate, Tower of Dawn'))
        long_loop = 'Solstheim, Bloodskal Barrow, the long way'
        # (a place name is cut to 40 characters by whole words, example_place: "... the long"; then its last words)
        self.assertEqual(mp.example_name(long_loop, long_loop), 'around-bloodskal-barrow-the-long-%04x'
                         % (mp._fnv1a32('around-solstheim-bloodskal-barrow-the-long') & 0xffff))
        self.assertTrue(mp.NAME.match(mp.example_name(long_loop, long_loop)))
        # MAP-EXAMPLE-NAME-TOO-LONG-77: a FROM-to-TO over the engine's 39 is shortened by whole words, never refused;
        # the place names stay word for word in the file (his "Road or path" to "Solstheim, Bloodskal Barrow" was
        # refused at 42 characters)
        name, out = mp.example_awpoint(t, 'Road or path', 'Solstheim, Bloodskal Barrow', '2026-12-26 19:56 UTC')
        self.assertEqual(name, 'road-or-path-to-bloodskal-barrow-%04x.awpoint'
                         % (mp._fnv1a32('road-or-path-to-solstheim-bloodskal-barrow') & 0xffff))
        self.assertEqual(mp.parse_awpoint(out)['head']['to'], 'Solstheim, Bloodskal Barrow')
        self.assertEqual(mp.parse_awpoint(out)['title'], 'Road or path to Solstheim, Bloodskal Barrow')
        long_name = mp.example_name('A very long place name for a start', 'and another long one')
        self.assertTrue(mp.NAME.match(long_name), long_name)
        self.assertNotEqual(long_name, mp.example_name('A very long place name for a start', 'and another long two'))
        self.assertEqual(mp._fnv1a32('a'), 0xe40c292c)                     # the FNV-1a 32 of "a" (map-core.js the same)
        self.assertEqual(mp.example_name('Seyda Neen', 'Pelagiad'), 'seyda-neen-to-pelagiad')     # short: unchanged
        # MAP-EXAMPLE-PLACE-CHARS-REFUSED-77: a place name is cleaned, never refused for its characters (his
        # "Road (local)" was refused for its brackets); only a name without a letter or digit is refused
        for raw, clean in PLACE_CLEAN:
            self.assertEqual(mp.example_place(raw), clean, raw)
        name, out = mp.example_awpoint(t, 'Road (local)', "Yakaridan Camp, Kitbael's Yurt", '2026-12-26 21:33 UTC')
        self.assertEqual(mp.parse_awpoint(out)['head']['from'], 'Road local')
        self.assertEqual(mp.parse_awpoint(out)['head']['to'], "Yakaridan Camp, Kitbael's Yurt")
        self.assertTrue(mp.NAME.match(name[:-len('.awpoint')]), name)
        for bad in ('', '   ', '()', '?!', None):
            with self.assertRaises(ValueError):
                mp.example_place(bad)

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


def port_rows(solid=True):
    """A synthetic strider's port, a dock 1024 x 256 walked on at two levels (its walking surface, game_map.py
    walk_grid: 256-unit squares, the most sampled level first): 1085 (its deck) over 609 for the first half, 864 over
    593 for the second; and a rock 64 high beside it (no walking surface: its top). The land is at 435."""
    walk = [0, 0, 256, 4, 1, [1085, 609], [1085, 609], [864, 593], [864, 593]]
    port = ['dock', 'ex_t_striderport_01', 0, 0, 1100, [0, 0, 1024, 0, 1024, 256, 0, 256], 41510, 400, None, None,
            walk, None, None, None if solid else 0]
    rock = ['rock', 'terrain_rock_t_02', 0, 0, 499, [2000, 0, 2100, 0, 2100, 100, 2000, 100], 77, 300]
    return mp.object_rows({'format': mp.OBJECTS_FORMAT, 'objects': [port, rock]})


def land(x, y):
    return 435.0


class Decks(unittest.TestCase):
    """A point on a deck keeps its own Z as drawn, byte for byte, and gets a '# deck:' line naming the deck and the
    Z of its walking surface there (mark_decks, marked_text); the walk tools and the checks take that Z (walked_z,
    walked_points); the start of a walk is checked against the surface its first point is walked on (start_check).
    Synthetic objects only."""

    NAME = 'dock ref 41510 ex_t_striderport_01'
    MARK = NAME + ' z 1085'

    def test_the_mark_carries_the_deck_s_z_and_round_trips(self):
        objects = port_rows()
        self.assertEqual(mp.deck_mark(objects[0], 1085), self.MARK)
        self.assertEqual(mp.deck_mark(objects[0]), self.NAME)                      # which deck alone
        self.assertEqual((mp.deck_z(self.MARK), mp.deck_name(self.MARK)), (1085, self.NAME))
        self.assertEqual((mp.deck_z(self.NAME), mp.deck_name(self.NAME)), (None, self.NAME))
        self.assertEqual(mp.deck_z('dock ref 1 ex_t_dock z -12'), -12)
        self.assertEqual((mp.deck_z(None), mp.deck_name(None)), (None, None))
        t = mp.awpoint_text([[100, 100, 435], [2050, 50, 435]], 'port', decks=[self.MARK, None])
        self.assertIn('\n100 100 435\n# deck: %s\n2050 50 435\n' % self.MARK, t)
        got = mp.parse_awpoint(t)
        self.assertEqual((got['points'], got['decks']), ([[100, 100, 435], [2050, 50, 435]], [self.MARK, None]))
        self.assertEqual(mp.walked_points(got), [[100, 100, 1085], [2050, 50, 435]])
        back = mp.awpoint_path(t)
        self.assertEqual([(p['g'], p['zsrc'], p.get('deck')) for p in back['points']],
                         [([100, 100, 435], 'land', self.MARK), ([2050, 50, 435], 'land', None)])
        doc = mp.check_path(save(back['points']))
        self.assertEqual((doc['points'][0]['g'], doc['points'][0]['deck']), ([100, 100, 435], self.MARK))
        self.assertNotIn('deck', doc['points'][1])
        self.assertEqual(mp.walked_points(doc), [[100, 100, 1085], [2050, 50, 435]])
        self.assertEqual(mp.path_awpoint(doc).count('# deck: '), 1)
        self.assertIn('\n100 100 435\n# deck: %s\n' % self.MARK, mp.path_awpoint(doc))
        # a mark on a point of its own height (follow ground off) or the build's is never written; a wrong one refused
        self.assertNotIn('# deck:', mp.awpoint_text([[1, 2, 3]], decks=[self.MARK], followground=False))
        off = mp.check_path(save([{'g': [1, 2, 3], 'zsrc': 'land', 'deck': self.MARK}], followground=False))
        self.assertNotIn('deck', off['points'][0])
        self.assertEqual(mp.walked_points(off), [[1, 2, 3]])
        self.assertNotIn('deck', mp.check_path(save([{'g': [1, 2, 3], 'zsrc': 'floor', 'deck': self.MARK}]))['points'][0])
        for bad in ('dock 41510', 'Dock ref 1 x', 'dock ref -1 x', 'dock ref 1 ' + 'x' * 65, 7):
            with self.assertRaises(ValueError):
                mp.clean_deck(bad)
        with self.assertRaises(ValueError):
            mp.awpoint_text([[1, 2, 3]], decks=[])
        longest = '# deck: ' + mp.deck_mark({'kind': 'a' * 16, 'id': 'x' * 64, 'ref': 999999999}, -9999999)
        self.assertLessEqual(len(longest), mp.MAX_LINE)

    def test_a_point_on_a_deck_keeps_its_own_z_and_is_marked(self):
        """The first point at the land under the port is walked on its deck's main level (where the strider stands),
        the next by the point before; one already on a level is walked on it; one off the deck is left alone. Every
        point's own Z stays as drawn."""
        objects = port_rows()
        drawn = [[100, 100, 435], [350, 100, 435], [600, 100, 435], [900, 100, 600], [1500, 100, 435]]
        path = mp.check_path(save([{'g': list(g), 'zsrc': 'land'} for g in drawn]))
        changed = mp.mark_decks(path, objects)
        self.assertEqual([(c['point'], c['z'], c['walked']) for c in changed],
                         [(1, 435, 1085), (2, 435, 1085), (3, 435, 864), (4, 600, 593)])
        self.assertEqual({mp.deck_name(c['deck']) for c in changed}, {self.NAME})
        self.assertEqual([p['g'] for p in path['points']], drawn)                 # as drawn, every one
        self.assertEqual([p['zsrc'] for p in path['points']], ['land'] * 5)
        self.assertEqual([mp.deck_z(p.get('deck')) for p in path['points']], [1085, 1085, 864, 593, None])
        self.assertEqual([p[2] for p in mp.walked_points(path)], [1085, 1085, 864, 593, 435])
        self.assertEqual(mp.mark_decks(path, objects), [])                      # marked: the same again
        own = mp.check_path(save([{'g': [100, 100, 435], 'zsrc': 'own'}], followground=False))
        self.assertEqual(mp.mark_decks(own, objects), [])                       # follow ground off: its own heights
        self.assertEqual((own['points'][0]['g'][2], own['points'][0].get('deck')), (435, None))
        self.assertEqual(mp.mark_decks(path, []), [])
        # a mark on a point no deck holds goes; the point stays as it was
        gone = mp.check_path(save([{'g': [1500, 100, 435], 'zsrc': 'land', 'deck': self.MARK}]))
        self.assertEqual(mp.mark_decks(gone, objects), [{'point': 1, 'z': 435, 'walked': None, 'deck': None}])
        self.assertEqual((gone['points'][0]['g'], gone['points'][0].get('deck')), ([1500, 100, 435], None))
        # without collision in the game the port is no deck: no one stands on it
        self.assertIsNone(mp.deck_at(100, 100, port_rows(solid=False)))
        flat = mp.check_path(save([{'g': [100, 100, 435], 'zsrc': 'land'}]))
        self.assertEqual(mp.mark_decks(flat, port_rows(solid=False)), [])

    def test_the_marked_copy_keeps_every_point_line_byte_for_byte(self):
        drawn = mp.awpoint_text([[100, 100, 435], [600, 100, 435], [1500, 100, 435]], 'port', title='The port',
                                nodes=['place:the port', None, None], point_comments=['the steps', None, None])
        new, changed = mp.marked_text(drawn, port_rows(), 'map ab12')
        self.assertEqual([(c['point'], c['z'], c['walked']) for c in changed], [(1, 435, 1085), (2, 435, 864)])
        lines = new.splitlines()
        at = lines.index('100 100 435')
        self.assertEqual(lines[at + 1:at + 3], ['# node: place:the port', '# deck: ' + self.MARK])
        self.assertEqual(lines[at + 3], '# comment: the steps')
        self.assertEqual(lines[lines.index('600 100 435') + 1], '# deck: %s z 864' % self.NAME)
        self.assertTrue(any(l.startswith('# decks: 2 points walked on a deck') and 'map ab12' in l
                            for l in lines[:lines.index('EXTERIOR')]))
        # only '# deck:' lines and that comment are new: every other line, each point's first, as it was
        self.assertEqual([l for l in lines if not l.startswith(('# deck: ', '# decks: '))], drawn.splitlines())
        got = mp.parse_awpoint(new)
        self.assertEqual(got['points'], mp.parse_awpoint(drawn)['points'])
        self.assertEqual(got['decks'], [self.MARK, self.NAME + ' z 864', None])
        self.assertEqual((got['title'], got['nodes'][0], got['point_comments'][0]), ('The port', 'place:the port',
                                                                                    'the steps'))
        self.assertEqual(mp.marked_text(new, port_rows()), (new, []))            # once is enough
        self.assertEqual(mp.marked_text(drawn, [])[1], [])
        # a file with CR LF line ends keeps them, its point lines byte for byte
        crlf = drawn.replace('\n', '\r\n')
        new2, _ = mp.marked_text(crlf, port_rows(), 'map ab12')
        self.assertIn('\r\n100 100 435\r\n# node: place:the port\r\n# deck: %s\r\n' % self.MARK, new2)
        self.assertNotIn('\n', new2.replace('\r\n', ''))

    def test_a_file_written_before_the_mark_carried_z_reads_back(self):
        """A point put on the deck with a mark without its Z (the earlier rule, which moved the point's line): its
        own Z is the one walked; marking it again adds the Z, its line kept as it is."""
        old = mp.awpoint_text([[100, 100, 1085], [600, 100, 864]], 'port', decks=[self.NAME, self.NAME])
        got = mp.parse_awpoint(old)
        self.assertEqual(got['decks'], [self.NAME, self.NAME])
        self.assertEqual(mp.walked_points(got), [[100, 100, 1085], [600, 100, 864]])
        new, changed = mp.marked_text(old, port_rows())
        self.assertEqual([(c['point'], c['z'], c['walked']) for c in changed], [(1, 1085, 1085), (2, 864, 864)])
        self.assertEqual(mp.parse_awpoint(new)['points'], [[100, 100, 1085], [600, 100, 864]])
        self.assertEqual(mp.parse_awpoint(new)['decks'], [self.MARK, self.NAME + ' z 864'])

    def test_the_start_is_checked_against_the_first_point_s_surface(self):
        objects = port_rows()
        # the setup's dbg tp 64 over a point saved at the land under the port lands on the land, 650 under the deck
        got = mp.start_check([100, 100, 435], objects, land, tp=499)
        self.assertFalse(got['ok'])
        self.assertEqual((got['surface']['what'], got['surface']['z'], got['start']['what'], got['off']),
                         ('deck', 1085.0, 'land', -650.0))
        self.assertIn('650 under the first point\'s surface, %s at Z 1085' % self.NAME, got['why'])
        self.assertIn('the land at Z 435 (dbg tp to Z 499)', got['why'])
        # the point as drawn with its '# deck:' line: walked at the deck's Z, the tp over the deck lands on it
        got = mp.start_check([100, 100, 435], objects, land, tp=1085 + 64, deck=self.MARK)
        self.assertTrue(got['ok'], got['why'])
        self.assertEqual((got['start']['what'], got['off'], got['walked']), ('deck', 0.0, 1085))
        self.assertIn('walked at Z 1085 by its \'# deck:\' line, its own Z 435 as drawn', got['why'])
        got = mp.start_check([100, 100, 1085], objects, land, tp=1149)
        self.assertTrue(got['ok'], got['why'])
        self.assertEqual((got['start']['what'], got['off']), ('deck', 0.0))
        # a save's place: his origin 66.5 over his feet; on the deck passes, on the land under it does not
        self.assertTrue(mp.start_check([100, 100, 1085], objects, land, stands=[110, 90, 1085 + 66.5])['ok'])
        got = mp.start_check([100, 100, 1085], objects, land, stands=[110, 90, 480])
        self.assertFalse(got['ok'])
        self.assertIn('stands on the land at Z 435', got['why'])
        # on the same surface a slope between the save and the point is no refusal; a step off it is
        slope = mp.start_check([1500, 100, 1185], objects, lambda x, y: 435.0 + x / 2, stands=[1200, 100, 1035 + 66.5])
        self.assertTrue(slope['ok'], slope['why'])
        self.assertEqual(slope['off'], -150.0)
        self.assertTrue(mp.start_check([1500, 100, 435], objects, land, tp=435 + 64)['ok'])
        # the rock's top is a floor the tp lands on; under its top and the point on the land beside it: off by 64
        got = mp.start_check([1500, 100, 435], objects, land, tp=600)
        self.assertTrue(got['ok'])
        rock = mp.start_check([2050, 50, 435], objects, land, tp=600)
        self.assertFalse(rock['ok'])
        self.assertEqual((rock['start']['what'], rock['off']), ('object', 64.0))
        self.assertIn('64 over the first point\'s surface', rock['why'])
        self.assertEqual(mp.STEP_UNITS, 34)
        # no land on the map: no surface, refused
        self.assertFalse(mp.start_check([5000, 5000, 0], [], lambda x, y: None, tp=64)['ok'])
        self.assertEqual(mp.start_check([5000, 5000, -50], [], lambda x, y: -200.0, lambda x, y: 0.0, tp=14)
                         ['surface']['what'], 'water')


# ---- the measured places. The levels below are what a game map of tools/game_map.py version 8 (map fce966bdcb8e278a,
# made 2026-12-27) reads under the maintainer's route points: a few numbers each, no model or other game data. The
# rows are made here from those numbers (game_map.py OBJECT_ROW: the walking surface in 32-unit squares).
def deck_row(kind, ident, ref, top, cells):
    """A placed object walked on: its walking surface the squares CELLS {(i, j): a level or [levels]} (square i j from
    X i*32, Y j*32), its outline their box, its bottom 700 under its top."""
    i0, j0 = min(i for i, _ in cells), min(j for _, j in cells)
    nx, ny = max(i for i, _ in cells) - i0 + 1, max(j for _, j in cells) - j0 + 1
    x0, y0, x1, y1 = 32 * i0, 32 * j0, 32 * (i0 + nx), 32 * (j0 + ny)
    return [kind, ident, 0, 0, top, [x0, y0, x1, y0, x1, y1, x0, y1], ref, top - 700, None, None,
            [x0, y0, 32, nx, ny] + [cells.get((i0 + i, j0 + j)) for j in range(ny) for i in range(nx)]]


def rows(*raw):
    return mp.object_rows({'format': mp.OBJECTS_FORMAT, 'objects': list(raw)})


def square(x, y):
    return math.floor(x / 32), math.floor(y / 32)


# Balmora's silt strider port (ex_hlaalu_striderport_01, ref 41510, its top 1095, the land 430 to 525 under it) and
# its two walkways (ex_hlaalu_bridge_05 and _06, their tops 874): r009's and r010's first seven points as drawn, and
# the level each one's square has (None: on no object)
R009 = [((-21325, -18170, 430), 1085), ((-21289, -17965, 470), 942), ((-21230, -17825, 525), 864),
        ((-21047, -17774, 559), 864), ((-20974, -17569, 551), 839), ((-20967, -17321, 498), 595),
        ((-20967, -17196, 488), None)]
R010 = [((-21382, -18156, 435), 1085), ((-21358, -17992, 461), 973), ((-21391, -17846, 491), 864),
        ((-21531, -17774, 486), 864), ((-21565, -17572, 487), 838), ((-21579, -17345, 488), 626),
        ((-21570, -17152, 488), None)]
PORT_NAME, B06, B05 = 'building ref 41510 ex_hlaalu_striderport_01', 'bridge ref 32858 ex_hlaalu_bridge_06', \
    'bridge ref 32856 ex_hlaalu_bridge_05'


def strider_port(walk=True):
    """The port and its walkways as a map reads them: each with the squares of R009's and R010's points on it (WALK
    False: a map made before the walking surfaces were read, tools/game_map.py versions 1 and 2)."""
    on = {'port': {}, 'b06': {}, 'b05': {}}
    for route, walkway in ((R009, 'b06'), (R010, 'b05')):
        for k, ((x, y, _), level) in enumerate(route):
            if level is not None:
                on['port' if k < 3 else walkway][square(x, y)] = level
    made = [deck_row('building', 'ex_hlaalu_striderport_01', 41510, 1095, on['port']),
            deck_row('bridge', 'ex_hlaalu_bridge_06', 32858, 874, on['b06']),
            deck_row('bridge', 'ex_hlaalu_bridge_05', 32856, 874, on['b05'])]
    if not walk:
        for row in made:
            row[10] = None
    return rows(*made)


def span(ident, ref, top, a, b, profile, half=96, rail=64):
    """A rope bridge as a map reads it, made from the levels it measured along its deck: the deck from A to B (x y,
    its ends' middles), PROFILE [(t, z), ...] its level T units from A (straight between), HALF wide each side of the
    line; its squares over RAIL from the line hold a second level 70 higher (the rope rails, as the map reads them)."""
    n = math.hypot(b[0] - a[0], b[1] - a[1])
    ux, uy = (b[0] - a[0]) / n, (b[1] - a[1]) / n
    cells = {}
    for i in range(math.floor((min(a[0], b[0]) - half) / 32), math.floor((max(a[0], b[0]) + half) / 32) + 1):
        for j in range(math.floor((min(a[1], b[1]) - half) / 32), math.floor((max(a[1], b[1]) + half) / 32) + 1):
            cx, cy = 32 * i + 16, 32 * j + 16
            t, d = (cx - a[0]) * ux + (cy - a[1]) * uy, abs((cy - a[1]) * ux - (cx - a[0]) * uy)
            if 0 <= t <= n and d <= half:
                k = max(m for m in range(len(profile) - 1) if profile[m][0] <= t) if t < profile[-1][0] else \
                    len(profile) - 2
                (t0, z0), (t1, z1) = profile[k], profile[k + 1]
                z = round(z0 + (z1 - z0) * min(1.0, (t - t0) / (t1 - t0)))
                cells[(i, j)] = [z, z + 70] if d > rail else z
    return rows(deck_row('bridge', ident, ref, top, cells))[0]


def r019_bridge():
    """r019's rope bridge (ex_ropebridge_1024_01, ref 367174, its top 818): its deck 585 at its west end, 480 at
    mid-span, 588 at its east end."""
    return span('ex_ropebridge_1024_01', 367174, 818, (49104, -46694), (51023, -45882),
                [(0, 585), (16, 585), (80, 574), (144, 558), (272, 537), (528, 513), (784, 488), (1040, 480),
                 (1296, 491), (1552, 513), (1808, 538), (1936, 562), (2000, 580), (2064, 588), (2083, 588)])


def r030_bridge():
    """r030's rope bridge (ex_ropebridge_2048_01, ref 204446, its top 11141): its deck 10915 at its north end, 10707
    at mid-span, 10910 at its south end."""
    return span('ex_ropebridge_2048_01', 204446, 11141, (33273, 64872), (30402, 61918),
                [(0, 10915), (24, 10915), (280, 10849), (536, 10815), (1048, 10747), (1560, 10722), (2072, 10707),
                 (2584, 10718), (3096, 10749), (3608, 10812), (3864, 10851), (4120, 10908)])


# r019 (Balmora to Suran) points 88 to 93 and r030 (Tureynulal to Odrosal) points 31 to 37 as drawn: his point 91 and
# his points 33 to 35 at the rope bridges' tops (818, 11141), their decks far under them
R019 = {88: (46473, -46847, 785), 89: (48724, -46905, 705), 90: (49047, -46723, 620), 91: (49225, -46653, 818),
        92: (51098, -45853, 570), 93: (51815, -45858, 469)}
R030 = {31: (33750, 65253, 11032), 32: (33395, 64958, 10908), 33: (33070, 64623, 11141), 34: (32115, 63678, 11141),
        35: (30803, 62334, 11141), 36: (30301, 61773, 10888), 37: (30071, 61029, 10895)}


def r108_bridge(walk=True):
    """r108's rope bridge (ex_ropebridge_01, ref 67428, its top 686): its deck 473 at its west end, 402 at mid-span,
    479 at its east end (WALK False: as a map made before the walking surfaces were read has it)."""
    b = span('ex_ropebridge_01', 67428, 686, (-29361, -29716), (-27824, -30191),
             [(0, 473), (16, 473), (96, 459), (224, 438), (352, 426), (480, 414), (608, 407), (736, 403), (864, 402),
              (992, 405), (1120, 409), (1248, 423), (1376, 438), (1504, 463), (1592, 479), (1609, 479)])
    return b if walk else dict(b, walk=None)


# r108 (the road to Shulk Egg Mine) points 62 to 66 as saved: his point 64 at the bridge's top (686), with the mark
# the page gave it on a map that had not read the deck: the top again
R108 = {62: (-27408, -30345, 510), 63: (-27737, -30327, 490), 64: (-27841, -30192, 686), 65: (-29432, -29691, 464),
        66: (-29731, -29399, 534)}
R108_SAVED = {64: 'bridge ref 67428 ex_ropebridge_01 z 686'}


def route(points, notes=None, decks=None):
    """A follow-ground route with POINTS {n: (x, y, z)} at their own numbers n (the points before them far off, on
    nothing), NOTES {n: text}, DECKS {n: its '# deck:' mark}."""
    first = min(points)
    pts = [[60000 + 100 * k, 90000, 0] for k in range(first - 1)] + [list(points[n]) for n in sorted(points)]
    return mp.awpoint_text(pts, 'r', title='A route',
                           notes=[[notes[k + 1]] if notes and k + 1 in notes else None for k in range(len(pts))],
                           decks=[(decks or {}).get(k + 1) for k in range(len(pts))])


def near(p, q, units):
    return math.hypot(p[0] - q[0], p[1] - q[1]) <= units


class Unmeasured(unittest.TestCase):
    """An object whose walking surface the map has not read (a map made before tools/game_map.py read it from the
    collision) gives no height: a point on it is UNMEASURED and said so, never given the object's top (its posts, its
    rails, a mast) nor the land under it (ROUTE-WALK-STRIDER-STAIRS-77). The code before gave the port's top, 1095."""

    def test_the_port_on_an_old_map_gives_no_height(self):
        objects = strider_port(walk=False)
        port = objects[0]
        (x, y, z), _ = R009[0]
        self.assertIsNone(mp.walk_levels(port, x, y))
        self.assertIsNone(mp.deck_height(port, x, y))                          # never its top, 1095
        self.assertIsNone(mp.deck_height(port, x, y, 430))
        self.assertIsNone(mp.deck_at(x, y, objects))
        self.assertIs(mp.unmeasured_at(x, y, objects), port)
        self.assertIs(mp.deck_holds(x, y, objects), port)                      # still a deck where it stands
        self.assertEqual(mp.deck_place(x, y, z, None, objects), (port, None))
        surface = mp.point_surface(x, y, z, objects, lambda *_: 430.0)
        self.assertEqual((surface['what'], surface['z']), ('unmeasured', None))  # nor the land under it
        self.assertEqual([f['what'] for f in mp.floors_at(x, y, objects, lambda *_: 430.0)], ['land'])  # no top floor
        got = mp.start_check([x, y, z], objects, lambda *_: 430.0, tp=z + 64)
        self.assertFalse(got['ok'])
        self.assertIn('ex_hlaalu_striderport_01, whose walking surface the map has not read: UNMEASURED', got['why'])
        # the route marked on that map: no mark put, each point on the port or a walkway said unmeasured
        for drawn in (R009, R010):
            text = route({k + 1: p for k, (p, _) in enumerate(drawn)})
            unmeasured = []
            self.assertEqual(mp.marked_text(text, objects, 'map old', unmeasured), (text, []))
            self.assertEqual([u['point'] for u in unmeasured], [1, 2, 3, 4, 5, 6])
            self.assertEqual({u['deck'] for u in unmeasured}, {PORT_NAME, B06 if drawn is R009 else B05})
        # a mark the route had is kept, never taken off for a deck the map has not read
        marked = mp.awpoint_text([list(R009[0][0])], 'r', decks=[PORT_NAME + ' z 1085'])
        self.assertEqual(mp.marked_text(marked, objects), (marked, []))

    def test_a_map_says_why_it_gives_no_heights(self):
        self.assertEqual(mp.SURFACE_TOOL_VERSION, 8)
        self.assertIsNone(mp.surface_problem({'id': 'm8', 'tool_version': 8, 'layers': {'objects': 'objects.json'}}))
        for index, words in (({'id': 'm1', 'tool_version': 1, 'layers': {'objects': 'o'}}, 'version 1'),
                             ({'id': 'm2', 'tool_version': 2, 'layers': {'objects': 'o'}}, 'version 2'),
                             ({'id': 'mx', 'layers': {'objects': 'o'}}, 'version unknown'),
                             ({'id': 'm9', 'tool_version': 9, 'layers': {}}, 'without its placed objects')):
            self.assertIn(words, mp.surface_problem(index))


class StriderPort(unittest.TestCase):
    """On a map that reads the walking surfaces, r009's points 1 to 6 and r010's 1 to 6 are walked on the port's top
    platform, its stair and landing and its walkways: between its top platform (1085) and the ground, never its top
    (1095) or a walkway's (874), never the land they were drawn at; each mark names the object by its reference."""

    def test_r009_and_r010_on_the_port_and_its_walkways(self):
        objects = strider_port()
        for drawn, walkway in ((R009, B06), (R010, B05)):
            text = route({k + 1: p for k, (p, _) in enumerate(drawn)})
            new, _ = mp.marked_text(text, objects, 'map v8')
            got = mp.parse_awpoint(new)
            self.assertEqual(got['points'], [list(p) for p, _ in drawn])         # every point as drawn
            self.assertEqual([mp.deck_z(d) for d in got['decks']], [level for _, level in drawn])
            self.assertEqual([mp.deck_name(d) for d in got['decks']], [PORT_NAME] * 3 + [walkway] * 3 + [None])
            for ((x, y, z), _), mark in zip(drawn[:6], got['decks']):
                self.assertTrue(z < mp.deck_z(mark) <= 1085, mark)
            # the start: the setup's teleport 64 over the first point's walked height, on the port's top platform
            self.assertTrue(mp.start_check(got['points'][0], objects, lambda *_: 430.0, tp=1085 + 64,
                                           deck=got['decks'][0])['ok'])
            self.assertFalse(mp.start_check(got['points'][0], objects, lambda *_: 430.0, tp=got['points'][0][2] + 64)
                             ['ok'])                                             # 64 over the land: under the port

    def test_the_walked_copy_carries_the_measured_heights(self):
        """The copy the walk is given (walked_heights, after marked_text and straight_bridges) writes the measured
        Z into the line of each point on a measured walking surface, X and Y as drawn, the drawn Z in a '# drawn z'
        line: r010's points 1 to 3 at 1085, 973 and 864 on the port, so the walk arrives on its platform, stair and
        landing, never on the land under them. The file as drawn and the marked copy stay as they were."""
        objects = strider_port()
        drawn = route({k + 1: p for k, (p, _) in enumerate(R010)})
        before = str(drawn)
        marked, _ = mp.marked_text(drawn, objects, 'map v8')
        bridged, _ = mp.straight_bridges(marked, objects, 'map v8')
        walked, heights = mp.walked_heights(bridged, objects, 'map v8')
        self.assertEqual(drawn, before)
        self.assertEqual([l for l in marked.split('\n') if mp.POINT_LINE.match(l)],
                         [l for l in drawn.split('\n') if mp.POINT_LINE.match(l)])  # the marked copy: as drawn
        bridge = B05
        self.assertEqual([(h['point'], h['drawn'], h['z'], h['deck']) for h in heights],
                         [(1, 435, 1085, PORT_NAME), (2, 461, 973, PORT_NAME), (3, 491, 864, PORT_NAME),
                          (4, 486, 864, bridge), (5, 487, 838, bridge), (6, 488, 626, bridge)])
        got, was = mp.parse_awpoint(walked), mp.parse_awpoint(drawn)
        self.assertEqual(got['points'][:3], [[-21382, -18156, 1085], [-21358, -17992, 973], [-21391, -17846, 864]])
        self.assertEqual([p[:2] for p in got['points']], [p[:2] for p in was['points']])   # X Y as drawn
        self.assertEqual(mp.drawn_heights(walked), {1: 435, 2: 461, 3: 491, 4: 486, 5: 487, 6: 488})
        self.assertIn('\n-21382 -18156 1085\n# deck: %s z 1085\n# drawn z 435\n' % PORT_NAME, walked)
        self.assertEqual(got['decks'], mp.parse_awpoint(marked)['decks'])
        for (x, y, z), mark in zip(got['points'], got['decks']):           # every point: X Y as drawn, Z its deck's
            if mark:
                self.assertTrue(abs(z - mp.deck_z(mark)) <= 1, (x, y, z, mark))
        self.assertEqual(mp.measured_points(walked), list(range(1, 7)))
        for line in walked.split('\n'):
            self.assertLessEqual(len(line.encode('ascii')), mp.MAX_LINE, line)
        self.assertEqual(mp.walked_heights(walked, objects), (walked, []))  # once is enough
        self.assertEqual(mp.marked_text(walked, objects)[1], [])
        # only a measured surface: on a map that has not read it nothing is written, nor from a mark of a top
        self.assertEqual(mp.walked_heights(marked, strider_port(walk=False)), (marked, []))
        top = mp.awpoint_text([list(R010[0][0])], 'r', decks=[PORT_NAME + ' z 1095'])
        self.assertEqual(mp.walked_heights(top, objects), (top, []))
        self.assertEqual(mp.point_ranges([1, 2, 3, 5, 7, 8]), '1-3, 5, 7-8')


class Nearest(unittest.TestCase):
    """Of two levels over one place (a pier's planks under a walkway), a point takes the one nearest the height the
    walk comes from, never the highest; steps and stairs are walked on their treads."""

    @staticmethod
    def objects():
        return rows(deck_row('dock', 'ex_t_pier_02', 5, 40, {(i, j): 20 for i in range(8) for j in range(2)}),
                    deck_row('bridge', 'ex_t_bridge_09', 6, 330, {(i, j): 300 for i in range(2, 6) for j in range(2)}),
                    deck_row('building', 'ex_t_steps_09', 7, 200, {(i, j): 24 + 40 * (i - 31)
                                                                  for i in range(31, 35) for j in range(2)}))

    def test_the_nearest_level_not_the_highest(self):
        objects = self.objects()
        self.assertEqual(mp.deck_at(100, 30, objects, 22)['id'], 'ex_t_pier_02')     # the highest: the walkway, 300
        self.assertEqual(mp.deck_at(100, 30, objects, 290)['id'], 'ex_t_bridge_09')
        self.assertEqual(mp.deck_at(100, 30, objects)['id'], 'ex_t_bridge_09')        # no height to go by: the top
        path = mp.check_path(save([{'g': [20, 30, 22], 'zsrc': 'land'}, {'g': [100, 30, 22], 'zsrc': 'land'},
                                   {'g': [150, 30, 300], 'zsrc': 'land'}]))
        mp.mark_decks(path, objects)
        self.assertEqual([p['deck'] for p in path['points']], ['dock ref 5 ex_t_pier_02 z 20'] * 2 +
                         ['bridge ref 6 ex_t_bridge_09 z 300'])

    def test_steps_are_walked_on_their_treads(self):
        objects = self.objects()
        self.assertIsNone(mp.deck_at(1080, 30, objects))                      # the decks alone: no steps
        self.assertEqual(mp.deck_at(1080, 30, objects, 100, stairs=True)['id'], 'ex_t_steps_09')
        path = mp.check_path(save([{'g': [1080, 30, 0], 'zsrc': 'land'}]))
        mp.mark_decks(path, objects)
        self.assertEqual(path['points'][0]['deck'], 'building ref 7 ex_t_steps_09 z 104')   # its tread, not the land
        self.assertEqual(path['points'][0]['g'], [1080, 30, 0])


class Bridges(unittest.TestCase):
    """Every bridge is walked in a straight line along its deck: the route's points on one bridge are one bridge
    stretch, walked as one straight leg from where the route comes onto the deck to where it leaves it, at the deck's
    height, the bridge the landmark; a stop on it is a failure at that bridge (ROUTE-WALK-BRIDGE-STRAIGHT-77)."""

    @staticmethod
    def walked(points, bridge, notes=None):
        marked, _ = mp.marked_text(route(points, notes), [bridge], 'map v8')
        return marked, mp.straight_bridges(marked, [bridge], 'map v8')

    def test_r019_point_91_on_the_rope_bridge(self):
        b = r019_bridge()
        x, y, z = R019[91]
        self.assertTrue(abs(mp.deck_place(x, y, z, 620, [b])[1] - 558) <= 5)  # its deck: never 818, nor the land 499
        marked, (new, stretches) = self.walked(R019, b)
        self.assertEqual([(s['first'] + 1, s['last'] + 1, s['name'], s['straight']) for s in stretches],
                         [(91, 91, 'bridge ref 367174 ex_ropebridge_1024_01', True)])
        s = stretches[0]
        self.assertTrue(near(s['entry'], (49119, -46688), 48) and abs(s['entry'][2] - 585) <= 10, s['entry'])
        self.assertTrue(near(s['exit'], (50994, -45894), 48) and abs(s['exit'][2] - 588) <= 10, s['exit'])
        got = mp.parse_awpoint(new)
        self.assertEqual(got['points'][87:], [list(R019[88]), list(R019[89]), list(R019[90]), s['entry'], s['exit'],
                                              list(R019[92]), list(R019[93])])   # his point 91: one straight leg
        self.assertEqual([mp.deck_z(d) for d in got['decks'][90:92]], [s['entry'][2], s['exit'][2]])
        self.assertIn('\n# bridge: bridge ref 367174 ex_ropebridge_1024_01; drawn points 91-91 walked as one straight '
                      'leg on its deck, Z ', new)
        self.assertEqual(mp.parse_awpoint(marked)['points'][90], list(R019[91]))   # the route as drawn: kept
        import awpoint
        self.assertEqual(len(awpoint.read(new.encode('ascii')).points), len(got['points']))    # the game reads it
        # every STAIR_SAMPLE units of the leg stands on the deck
        n = math.ceil(math.hypot(s['exit'][0] - s['entry'][0], s['exit'][1] - s['entry'][1]) / mp.STAIR_SAMPLE)
        for k in range(n + 1):
            self.assertTrue(mp.walk_levels(b, s['entry'][0] + (s['exit'][0] - s['entry'][0]) * k / n,
                                           s['entry'][1] + (s['exit'][1] - s['entry'][1]) * k / n), k)
        self.assertEqual(mp.straight_bridges(marked, [])[0], marked)            # no map: as drawn

    def test_r030_points_33_to_35_on_the_rope_bridge(self):
        b = r030_bridge()
        marked, (new, stretches) = self.walked(R030, b)
        drawn = mp.parse_awpoint(marked)
        for n, level in ((33, 10846), (34, 10718), (35, 10807)):               # each on the deck, never 11141
            self.assertTrue(abs(mp.deck_z(drawn['decks'][n - 1]) - level) <= 15, (n, drawn['decks'][n - 1]))
        self.assertEqual([(s['first'] + 1, s['last'] + 1, s['straight']) for s in stretches], [(33, 35, True)])
        s = stretches[0]
        self.assertTrue(near(s['entry'], (33256, 64854), 48) and abs(s['entry'][2] - 10915) <= 10, s['entry'])
        self.assertTrue(near(s['exit'], (30413, 61929), 48) and abs(s['exit'][2] - 10905) <= 10, s['exit'])
        self.assertEqual(mp.parse_awpoint(new)['points'][30:], [list(R030[31]), list(R030[32]), s['entry'], s['exit'],
                                                                list(R030[36]), list(R030[37])])
        self.assertIn('\n# bridge: bridge ref 204446 ex_ropebridge_2048_01; drawn points 33-35 walked as one straight '
                      'leg', new)
        # a stop at the bridge is a failure there, in the walked file's own point numbers
        self.assertEqual(mp.bridge_legs(new), [{'bridge': 'bridge ref 204446 ex_ropebridge_2048_01', 'first': 33,
                                                'last': 34, 'straight': True}])
        self.assertEqual(mp.bridge_stop(new, 34), 'at the bridge bridge ref 204446 ex_ropebridge_2048_01: stopped on '
                                                  'its deck (its straight leg, points 33-34)')
        self.assertIn('stopped before its deck (the leg onto it, point 33)', mp.bridge_stop(new, 33))
        self.assertIsNone(mp.bridge_stop(new, 35))
        self.assertEqual(mp.straight_bridges(new, [b]), (new, []))              # walked once is enough
        self.assertEqual(mp.marked_text(new, [b]), (new, []))

    def test_r108_point_64_on_the_rope_bridge(self):
        """His point 64 was saved at the bridge's top with a mark of the top (686) from a map that had not read the
        deck: on such a map it is unmeasured; on a map that reads it, it is walked on the deck, the bridge one straight
        leg from its east end to its west end."""
        text = route(R108, decks=R108_SAVED)
        unmeasured = []
        self.assertEqual(mp.marked_text(text, [r108_bridge(walk=False)], 'map old', unmeasured), (text, []))
        self.assertEqual(unmeasured, [{'point': 64, 'z': 686, 'deck': 'bridge ref 67428 ex_ropebridge_01'}])
        b = r108_bridge()
        marked, changed = mp.marked_text(text, [b], 'map v8')
        self.assertEqual([(c['point'], c['z']) for c in changed], [(64, 686)])
        self.assertTrue(abs(changed[0]['walked'] - 475) <= 10, changed)              # its deck, not its top 686
        new, stretches = mp.straight_bridges(marked, [b], 'map v8')
        self.assertEqual([(s['first'] + 1, s['last'] + 1, s['straight']) for s in stretches], [(64, 64, True)])
        s = stretches[0]
        self.assertTrue(near(s['entry'], (-27839, -30186), 48) and abs(s['entry'][2] - 479) <= 10, s['entry'])
        self.assertTrue(near(s['exit'], (-29342, -29722), 48) and abs(s['exit'][2] - 470) <= 10, s['exit'])
        self.assertEqual(mp.parse_awpoint(new)['points'][61:], [list(R108[62]), list(R108[63]), s['entry'], s['exit'],
                                                                list(R108[65]), list(R108[66])])
        self.assertNotIn(' z 686', new)

    def test_a_stretch_the_line_cannot_keep_to_is_kept_as_drawn(self):
        b = r030_bridge()
        marked, (new, stretches) = self.walked(R030, b, notes={34: 'the view'})
        self.assertEqual([(s['straight'], s['why']) for s in stretches],
                         [(False, 'point 34 carries a NOTE, a node or a USE before it')])
        self.assertEqual(mp.parse_awpoint(new)['points'], mp.parse_awpoint(marked)['points'])
        self.assertIn('; drawn points 33-35 kept as drawn: point 34', new)
        self.assertIn('stopped on its deck (its points as drawn, points 33-35)', mp.bridge_stop(new, 34))
        # a bridge that turns a corner: the straight line from where the route comes on to where it goes off leaves
        # its deck
        corner = rows(deck_row('bridge', 'ex_t_bridge_lcurved_09', 9, 400,
                               dict([((i, j), 300) for i in range(0, 33) for j in range(-1, 1)] +
                                    [((i, j), 300) for i in range(31, 33) for j in range(1, 33)])))[0]
        bent = {1: (-300, 0, 300), 2: (500, 0, 300), 3: (1000, 0, 300), 4: (1030, 500, 300), 5: (1030, 1400, 300)}
        _, (new, stretches) = self.walked(bent, corner)
        self.assertEqual([(s['first'] + 1, s['last'] + 1, s['straight']) for s in stretches], [(2, 4, False)])
        self.assertIn('its deck bends at', stretches[0]['why'])
        # a platform, a dock or a silt strider's port is no bridge
        for ident, kind, is_one in (('ex_common_plat_end', 'bridge', False), ('ex_hlaalu_striderport_01', 'building',
                                                                              False), ('ex_t_pier_02', 'dock', False),
                                    ('ex_dwrv_bridge00', 'bridge', True), ('ex_vivec_b_01', 'building', True),
                                    ('ex_hlaalu_bridge_05', 'bridge', True), ('ex_t_wall_gate_01', 'bridge', False)):
            self.assertEqual(mp.is_bridge({'deck': mp.is_deck(kind, ident), 'id': ident}), is_one, ident)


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
