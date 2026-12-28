# SPDX-License-Identifier: GPL-3.0-only
"""The index of a folder of waypoint files (tools/waypoint_index.py, index.txt): names that fit classic FFS, ids
never reused, a revision's line replacing the old one, lookups by id, file and title, the check against the folder,
and a round trip of a title with a TAB and a letter outside ASCII. Temporary folders only."""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import waypoint_index as wi  # noqa: E402


class Names(unittest.TestCase):
    def test_slug(self):
        self.assertEqual(wi.slug('Seyda Neen to Balmora'), 'seyda_neen_to_balmora.awpoint')
        self.assertEqual(wi.slug("Ald'ruhn to Ald\u2019ruhn"), 'aldruhn_to_aldruhn.awpoint')
        self.assertEqual(wi.slug('\u00c9bonheart, the long way!'), 'ebonheart_the_long_way.awpoint')
        self.assertEqual(wi.slug(''), 'route.awpoint')
        self.assertEqual(wi.slug('!!!'), 'route.awpoint')
        long = wi.slug('Seyda Neen to Caldera Mine and back')
        self.assertEqual(long, 'seyda_neen_to_caldera.awpoint')       # cut to 22, no _ left at its end
        for t in ('Seyda Neen to Caldera Mine and back', 'x' * 200, 'Gnisis Eggmine to Ald Velothi'):
            self.assertLessEqual(len(wi.slug(t)), wi.NAME_MAX)
            self.assertTrue(wi.FILE.match(wi.slug(t)), t)

    def test_numbered_names_stay_within_30(self):
        base = 'a' * 22 + '.awpoint'
        self.assertEqual(len(base), 30)
        self.assertEqual(wi.with_suffix(base, 1), base)
        self.assertEqual(wi.with_suffix(base, 2), 'a' * 20 + '_2.awpoint')
        self.assertEqual(wi.with_suffix(base, 999), 'a' * 18 + '_999.awpoint')
        self.assertEqual(wi.with_suffix('seyda_neen_to_caldera.awpoint', 2), 'seyda_neen_to_calder_2.awpoint')
        for n in (2, 10, 999):
            self.assertTrue(wi.FILE.match(wi.with_suffix(base, n)))

    def test_free_file_passes_names_taken_by_a_line_or_a_file(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / 'seyda_neen_to_balmor_2.awpoint').write_text('x', encoding='ascii')
            rows = [{'file': 'seyda_neen_to_balmora.awpoint'}]
            self.assertEqual(wi.free_file(t, rows, 'Seyda Neen to Balmora'), 'seyda_neen_to_balmor_3.awpoint')
            self.assertEqual(wi.free_file(t, [], 'Seyda Neen to Pelagiad'), 'seyda_neen_to_pelagiad.awpoint')

    def test_ascii_text(self):
        self.assertEqual(wi.ascii_text('a\tb\nc\r\x7fd'), 'a b c d')
        self.assertEqual(wi.ascii_text('Caf\u00e9 \u2014 \u201cquoted\u201d \u65e5'), 'Cafe - "quoted" ?')
        self.assertEqual(wi.field('title', 'x' * 100), 'x' * 80)


class Index(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, name):
        (self.dir / name).write_text('AWPOINT 1\nEXTERIOR\n1 2 3\n', encoding='ascii')
        return name

    def test_round_trip_with_a_tab_and_a_letter_outside_ascii(self):
        self.assertEqual(wi.read(self.dir), [])
        name = self.put(wi.slug('Pelagiad to \u00c9bonheart'))
        row = wi.add(self.dir, name, 'Pelagiad\tto \u00c9bonheart \u2014 the long way', 'Pelagiad',
                     '\u00c9bonheart', None, 'by the road,\nthen the bridge')
        self.assertEqual(row['id'], 'r001')
        data = (self.dir / wi.INDEX).read_bytes()
        data.decode('ascii')                                          # plain ASCII, line feeds
        self.assertNotIn(b'\r', data)
        lines = data.decode('ascii').split('\n')
        self.assertEqual(lines[0], '# awpoint index v1')
        self.assertEqual(lines[1].split('\t'), ['r001', 'pelagiad_to_ebonheart.awpoint',
                                                'Pelagiad to Ebonheart - the long way', 'Pelagiad', 'Ebonheart', '',
                                                'by the road, then the bridge'])
        self.assertEqual(lines[2], '')
        got = wi.read(self.dir)
        self.assertEqual({k: got[0][k] for k in wi.FIELDS}, {k: row[k] for k in wi.FIELDS})
        self.assertEqual(wi.check(self.dir), [])

    def test_a_revision_replaces_and_ids_are_never_reused(self):
        a = wi.add(self.dir, self.put('seyda_neen_to_balmora.awpoint'), 'Seyda Neen to Balmora', 'Seyda Neen', 'Balmora')
        b = wi.add(self.dir, self.put('seyda_neen_to_pelagiad.awpoint'), 'Seyda Neen to Pelagiad')
        c = wi.add(self.dir, self.put('seyda_neen_to_balmor_2.awpoint'), 'Seyda Neen to Balmora', replaces=a['id'])
        self.assertEqual([a['id'], b['id'], c['id']], ['r001', 'r002', 'r003'])
        rows = wi.read(self.dir)
        self.assertEqual(wi.next_id(rows), 'r004')
        self.assertEqual(wi.next_id([{'id': 'r007'}, {'id': 'r002'}]), 'r008')
        self.assertEqual(wi.next_id([]), 'r001')
        self.assertEqual([r['id'] for r in wi.current(rows)], ['r002', 'r003'])
        self.assertEqual(wi.find(rows, 'seyda neen to BALMORA')['id'], 'r003')   # by title: the one not replaced
        self.assertEqual(wi.find(rows, 'r001')['file'], 'seyda_neen_to_balmora.awpoint')   # by id: exact
        self.assertEqual(wi.find(rows, 'seyda_neen_to_balmora')['id'], 'r001')   # by file, without .awpoint
        self.assertEqual(wi.find(rows, 'seyda_neen_to_balmor_2.awpoint')['id'], 'r003')
        self.assertIsNone(wi.find(rows, 'r009'))
        self.assertIsNone(wi.find(rows, 'Balmora to Seyda Neen'))
        self.assertIsNone(wi.find(rows, ''))
        self.assertEqual(wi.check(self.dir), [])

    def test_refusals(self):
        wi.add(self.dir, self.put('seyda_neen_to_balmora.awpoint'), 'Seyda Neen to Balmora')
        for name, why in (('seyda_neen_to_balmora.awpoint', 'has a line'), ('Seyda-Neen.awpoint', 'a to z'),
                          ('a' * 23 + '.awpoint', 'at most 30'), ('missing.awpoint', 'is not in')):
            if name.startswith('Seyda') or len(name) > 30:
                (self.dir / name).write_text('x', encoding='ascii')
            with self.assertRaises(ValueError) as e:
                wi.add(self.dir, name, 'a title')
            self.assertIn(why, str(e.exception), name)
        with self.assertRaises(ValueError):
            wi.add(self.dir, self.put('other.awpoint'), 'Other', replaces='r042')

    def test_reading_a_file_that_is_no_index(self):
        f = self.dir / wi.INDEX
        for text, why in (('r001\ta.awpoint\tA\t\t\t\t\n', 'line 1'), ('# awpoint index v1\nr001\ta.awpoint\tA\n', 'line 2: 3 fields'),
                          ('# awpoint index v1\nr001\ta.awpoint\tCaf\u00e9\t\t\t\t\n', 'not plain ASCII')):
            f.write_bytes(text.encode('utf-8'))
            with self.assertRaises(ValueError) as e:
                wi.read(self.dir)
            self.assertIn(why, str(e.exception))
            self.assertIn(why, wi.check(self.dir)[0])
        f.write_text('# awpoint index v1\n# a comment\n\nr001\ta.awpoint\tA\t\t\t\t\n', encoding='ascii')
        self.assertEqual([r['line'] for r in wi.read(self.dir)], [4])

    def test_check_finds_what_does_not_fit(self):
        self.put('loose.awpoint')
        self.put('twice.awpoint')
        (self.dir / wi.INDEX).write_text('\n'.join([
            wi.HEADER,
            'r001\ttwice.awpoint\tTwice\t\t\t\t',
            'r001\tgone.awpoint\tGone\t\t\t\t',
            'r002\ttwice.awpoint\tAgain\t\t\t\t',
            'x7\t%s.awpoint\tLong\t\t\t\t' % ('l' * 25),
            'r003\tTwice.awpoint\tBad name\t\t\tr009\t',
        ]) + '\n', encoding='ascii')
        problems = '\n'.join(wi.check(self.dir))
        for want in ('line 3: the id r001 again (line 2)', 'line 3: r001 is not above', 'line 3: gone.awpoint is not in the folder',
                     'line 4: twice.awpoint again (line 2)', "line 5: 'x7' is not an id", 'is over 30 characters',
                     'line 6: Twice.awpoint is not a waypoint file name', 'line 6: replaces r009',
                     'loose.awpoint has no line in index.txt'):
            self.assertIn(want, problems)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(wi.main(['check', str(self.dir)]), 1)
        self.assertIn('problem(s)', out.getvalue())

    def test_a_retired_route_keeps_its_line_and_is_looked_for_in_retired(self):
        """MAP-PATH-PICK-AND-RETIRE-77: a route retired (its file moved into retired/) keeps its index line and gains
        a '# retired' comment line; the check looks for its file there; a '# put back' line undoes it, and the newest
        line of an id decides. The lines are made plain like the fields, and refused over 512 bytes."""
        a = wi.add(self.dir, self.put('balmora_loop.awpoint'), 'Balmora loop')
        wi.add(self.dir, self.put('pelagiad.awpoint'), 'Pelagiad')
        self.assertEqual(wi.retired(self.dir), {})
        (self.dir / wi.RETIRED).mkdir()
        (self.dir / 'balmora_loop.awpoint').rename(self.dir / wi.RETIRED / 'balmora_loop.awpoint')
        self.assertIn('index.txt line 2: balmora_loop.awpoint is not in the folder', wi.check(self.dir))
        wi.note(self.dir, wi.RETIRED_MARK, a['id'], 'balmora_loop.awpoint', 'retired/balmora_loop.awpoint',
                '2026-12-28 05:10:02 UTC', 'the maintainer', 'a stray\tfirst point \u2014 on Red Mountain')
        self.assertEqual(wi.check(self.dir), [])
        self.assertEqual(wi.retired(self.dir), {'r001': {'file': 'balmora_loop.awpoint', 'moved': 'retired/balmora_loop.awpoint',
                                                         'at': '2026-12-28 05:10:02 UTC', 'who': 'the maintainer',
                                                         'why': 'a stray first point - on Red Mountain'}})
        self.assertEqual([r['id'] for r in wi.read(self.dir)], ['r001', 'r002'], 'its line stays')
        self.assertEqual(wi.next_id(wi.read(self.dir)), 'r003', 'its id is never used again')
        (self.dir / wi.RETIRED / 'balmora_loop.awpoint').rename(self.dir / wi.RETIRED / 'elsewhere.txt')
        self.assertIn('index.txt line 2: balmora_loop.awpoint is retired, and retired/balmora_loop.awpoint is not there',
                      wi.check(self.dir))
        (self.dir / wi.RETIRED / 'elsewhere.txt').rename(self.dir / 'balmora_loop.awpoint')
        wi.note(self.dir, wi.BACK_MARK, a['id'], 'balmora_loop.awpoint', '2026-12-28 05:11:00 UTC', 'the maintainer')
        self.assertEqual((wi.retired(self.dir), wi.check(self.dir)), ({}, []))
        lines = (self.dir / wi.INDEX).read_text(encoding='ascii').split('\n')
        self.assertEqual([l.split('\t')[0] for l in lines], [wi.HEADER, 'r001', 'r002', '# retired', '# put back', ''])
        with self.assertRaises(ValueError):
            wi.note(self.dir, '# gone', a['id'])
        with self.assertRaises(ValueError):
            wi.note(self.dir, wi.RETIRED_MARK, a['id'], 'x' * 520)
        self.assertEqual(len((self.dir / wi.INDEX).read_text(encoding='ascii').split('\n')), 6, 'nothing written')

    def test_the_range_of_generated_folders(self):
        self.put('a.awpoint')
        (self.dir / wi.INDEX).write_text(wi.HEADER + '\nr900001\ta.awpoint\tA\t\t\t\t\n', encoding='ascii')
        self.assertIn('r900001 is in the range reserved for generated folders', '\n'.join(wi.check(self.dir)))
        (self.dir / wi.QUEUE_MARK).write_text('# id\n', encoding='utf-8')
        self.assertEqual(wi.check(self.dir), [])
        self.assertEqual(wi.add(self.dir, self.put('b.awpoint'), 'B')['id'], 'r900002')
        (self.dir / wi.INDEX).write_text(wi.HEADER + '\nr001\ta.awpoint\tA\t\t\t\t\n', encoding='ascii')
        self.assertIn('r001 in a generated folder', '\n'.join(wi.check(self.dir)))
        self.assertEqual((wi.reserved('r899999'), wi.reserved('r900000'), wi.reserved('q001')), (False, True, False))
        self.assertEqual(wi.reserved_id(59), 'r900059')
        with self.assertRaises(ValueError):
            wi.reserved_id(0)

    def test_a_map_folder_never_takes_an_id_of_the_range(self):
        self.put('a.awpoint')
        (self.dir / wi.INDEX).write_text(wi.HEADER + '\nr899999\ta.awpoint\tA\t\t\t\t\n', encoding='ascii')
        with self.assertRaises(ValueError):
            wi.add(self.dir, self.put('b.awpoint'), 'B')
        mark = self.dir / 'empty'
        mark.mkdir()
        (mark / wi.QUEUE_MARK).write_text('# id\n', encoding='utf-8')
        (mark / 'c.awpoint').write_bytes((self.dir / 'a.awpoint').read_bytes())
        self.assertEqual(wi.add(mark, mark / 'c.awpoint', 'C')['id'], 'r900001')

    def test_list_and_a_clean_check(self):
        wi.add(self.dir, self.put('a.awpoint'), 'A')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(wi.main(['check', str(self.dir)]), 0)
            self.assertEqual(wi.main(['list', str(self.dir)]), 0)
        self.assertIn('in order', out.getvalue())
        self.assertIn('r001  a.awpoint', out.getvalue())


if __name__ == '__main__':
    unittest.main()
