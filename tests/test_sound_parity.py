# SPDX-License-Identifier: GPL-3.0-only
"""Every sound the original plays has a route in AmiWind's sound table (tools/sound_parity.py, docs/SOUND_PARITY.md).

The repository's own table must pass the check; the check itself must refuse each kind of gap: a sound the original
plays with no counterpart, a missing sound without an open register entry, an entry that is fixed while the table says
missing, code that no longer asks for a sound, code that now plays what the table calls missing, a stale page, and a
route that covers nothing."""
import copy
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import sound_parity as sp  # noqa: E402

ENGINE = 'engine/aga/src/aw_test.c'
CODE = 'static void door(void){S_StartSound(1,4,"Door Stone Open",o,1,1);}\n'


def census():
    return {'format': sp.CENSUS_FORMAT, 'soundgen_keys': {'land': 2},
            'records': [
                {'id': 'Door Stone Open', 'file': 'Fx\\envrn\\stndr_op.wav', 'has_file': True,
                 'users': [{'kind': 'DOOR.SNAM', 'count': 3, 'examples': ['door_a']}]},
                {'id': 'book page', 'file': 'Fx\\BOOKPAG1.wav', 'has_file': True,
                 'users': [{'kind': 'OPENMW', 'where': 'apps/openmw/mwgui/bookwindow.cpp:206'}]},
                {'id': 'Unused Sound', 'file': 'Fx\\x.wav', 'has_file': True, 'users': []},
            ]}


def routes():
    return {'format': sp.ROUTES_FORMAT, 'routes': [
        {'key': 'doors', 'event': 'A door opens', 'match': [{'kind': 'DOOR.SNAM'}], 'state': 'plays',
         'plays_at': [[ENGINE, 'S_StartSound(1,4,"Door Stone Open"']]},
        {'key': 'books', 'event': 'A book page turns', 'match': [{'kind': 'OPENMW', 'id': 'book page'}],
         'state': 'missing', 'expect': [[ENGINE, 'book_page_sound();']], 'register': ['BOOK-SILENT-1']},
    ]}


BUGS = {'BOOK-SILENT-1': 'open', 'OLD-FIXED-1': 'fixed'}


class Fixture:
    def __init__(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        (self.root / ENGINE).parent.mkdir(parents=True)
        (self.root / ENGINE).write_text(CODE, encoding='utf-8')
        self.page = self.root / 'PAGE.md'

    def write_page(self, census_data, routes_data):
        self.page.write_text('# Page\n\n' + sp.render_routes(census_data, routes_data, self.root) + '\n\n' +
                             sp.render_records(census_data, routes_data, self.root) + '\n', encoding='utf-8')

    def check(self, census_data, routes_data, bugs=BUGS):
        return sp.check(census_data, routes_data, page=self.page, bugs=bugs, root=self.root)


class TheRepositoryTable(unittest.TestCase):
    def test_every_sound_of_the_original_has_its_route(self):
        problems = sp.check()
        self.assertEqual(problems, [], '\n'.join(problems))

    def test_the_census_and_the_routes_are_well_formed(self):
        census_data, routes_data = sp.load_json(sp.CENSUS), sp.load_json(sp.ROUTES)
        self.assertEqual(census_data['format'], sp.CENSUS_FORMAT)
        self.assertEqual(routes_data['format'], sp.ROUTES_FORMAT)
        self.assertGreater(len(census_data['records']), 400)
        for r in routes_data['routes']:
            self.assertIn(r['state'], sp.STATES, r['key'])
            for m in r['match']:
                self.assertTrue(set(m) <= {'kind', 'id', 'where'}, (r['key'], m))

    def test_the_census_keeps_no_game_text(self):
        """only ids, file names, kinds, places and counts: no script text, no dialogue text"""
        allowed = {'id', 'file', 'has_file', 'masters', 'volume', 'min', 'max', 'users'}
        use_keys = {'kind', 'where', 'count', 'examples'}
        for rec in sp.load_json(sp.CENSUS)['records']:
            self.assertTrue(set(rec) <= allowed, rec['id'])
            for u in rec['users']:
                self.assertTrue(set(u) <= use_keys, (rec['id'], u))


class TheCheckRefuses(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()
        self.addCleanup(self.f.dir.cleanup)
        self.census, self.routes = census(), routes()
        self.f.write_page(self.census, self.routes)

    def test_a_good_table_passes(self):
        self.assertEqual(self.f.check(self.census, self.routes), [])

    def test_a_sound_of_the_original_without_a_route(self):
        c = copy.deepcopy(self.census)
        c['records'].append({'id': 'Menu Size', 'file': 'Fx\\menu.wav', 'has_file': True,
                             'users': [{'kind': 'OPENMW', 'where': 'apps/openmw/mwgui/windowmanagerimp.cpp:999'}]})
        problems = self.f.check(c, self.routes)
        self.assertTrue(any('Menu Size' in p and 'matches no route' in p for p in problems), problems)

    def test_a_missing_sound_without_a_register_entry(self):
        r = copy.deepcopy(self.routes)
        del r['routes'][1]['register']
        self.f.write_page(self.census, r)
        problems = self.f.check(self.census, r)
        self.assertTrue(any('books: missing names the open register entry' in p for p in problems), problems)

    def test_a_register_entry_that_is_not_there(self):
        r = copy.deepcopy(self.routes)
        r['routes'][1]['register'] = ['NO-SUCH-ENTRY-1']
        self.f.write_page(self.census, r)
        problems = self.f.check(self.census, r)
        self.assertTrue(any('NO-SUCH-ENTRY-1 is not in the register' in p for p in problems), problems)

    def test_a_missing_sound_whose_entry_is_fixed(self):
        r = copy.deepcopy(self.routes)
        r['routes'][1]['register'] = ['OLD-FIXED-1']
        self.f.write_page(self.census, r)
        problems = self.f.check(self.census, r)
        self.assertTrue(any('OLD-FIXED-1 is fixed' in p for p in problems), problems)

    def test_code_that_no_longer_asks_for_the_sound(self):
        (self.f.root / ENGINE).write_text('static void door(void){}\n', encoding='utf-8')
        problems = self.f.check(self.census, self.routes)
        self.assertTrue(any(p.startswith('doors: the anchor') and 'is not in the code' in p for p in problems), problems)

    def test_code_that_plays_what_the_table_calls_missing(self):
        (self.f.root / ENGINE).write_text(CODE + 'static void page(void){book_page_sound();}\n', encoding='utf-8')
        problems = self.f.check(self.census, self.routes)
        self.assertTrue(any('books: missing, and its expected anchor' in p and 'stale' in p for p in problems),
                        problems)

    def test_a_route_that_covers_nothing(self):
        r = copy.deepcopy(self.routes)
        r['routes'].append({'key': 'gone', 'event': 'An event the census no longer has', 'state': 'outside',
                            'match': [{'kind': 'OPENMW', 'id': 'No Such Sound'}], 'note': 'not the game'})
        self.f.write_page(self.census, r)
        problems = self.f.check(self.census, r)
        self.assertIn('route gone: matches no use of the census (a stale route)', problems)

    def test_a_plays_route_without_its_code(self):
        r = copy.deepcopy(self.routes)
        del r['routes'][0]['plays_at']
        self.f.write_page(self.census, r)
        problems = self.f.check(self.census, r)
        self.assertTrue(any('doors: plays names the code' in p for p in problems), problems)

    def test_an_outside_route_without_its_reason(self):
        r = copy.deepcopy(self.routes)
        r['routes'][1] = {'key': 'books', 'event': 'A book page turns', 'state': 'outside',
                          'match': [{'kind': 'OPENMW', 'id': 'book page'}]}
        self.f.write_page(self.census, r)
        problems = self.f.check(self.census, r)
        self.assertIn('books: outside says why in its note', problems)

    def test_an_unknown_state(self):
        r = copy.deepcopy(self.routes)
        r['routes'][1]['state'] = 'fine'
        problems = self.f.check(self.census, r)
        self.assertTrue(any("state 'fine' is not one of" in p for p in problems), problems)

    def test_a_stale_page(self):
        r = copy.deepcopy(self.routes)
        r['routes'][1]['event'] = 'A book page turns, and the journal\'s'
        problems = self.f.check(self.census, r)
        self.assertTrue(any('the routes block is stale' in p for p in problems), problems)

    def test_a_moved_line_is_not_a_stale_page(self):
        """the page names files with their line; a line that drifted is not a change of the table"""
        (self.f.root / ENGINE).write_text('\n\n' + CODE, encoding='utf-8')
        self.assertEqual(self.f.check(self.census, self.routes), [])


class TheRows(unittest.TestCase):
    def test_row_states(self):
        self.assertEqual(sp.row_state([]), 'unused')
        self.assertEqual(sp.row_state(['outside']), 'outside')
        self.assertEqual(sp.row_state(['plays', 'partial']), 'plays')
        self.assertEqual(sp.row_state(['plays', 'missing']), 'partly')
        self.assertEqual(sp.row_state(['missing', 'not-implemented', 'outside']), 'missing')

    def test_the_first_route_takes_a_use(self):
        rec = {'id': 'Health Damage'}
        user = {'kind': 'OPENMW', 'where': 'apps/openmw/mwmechanics/character.cpp:2261'}
        first = {'key': 'a', 'match': [{'kind': 'OPENMW', 'id': 'health damage', 'where': 'character\\.cpp:2261$'}]}
        second = {'key': 'b', 'match': [{'kind': 'OPENMW', 'id': 'Health Damage'}]}
        self.assertIs(sp.route_of([first, second], rec, user), first)
        self.assertIs(sp.route_of([second, first], rec, user), second)
        self.assertIsNone(sp.route_of([{'key': 'c', 'match': [{'kind': 'DOOR.SNAM'}]}], rec, user))


class TheCensusReaders(unittest.TestCase):
    def test_script_uses(self):
        text = ('PlaySound "Item Gold Up"\n'
                'PlaySound3DVP "Door Stone Open" 1.0 1.0 ; PlaySound "commented"\n'
                'if ( GetSoundPlaying, "rain" == 0 )\n'
                'player->PlayLoopSound3DVP "Fire 40" 1 1\n')
        self.assertEqual(sp.script_uses(text), [('PlaySound', 'Item Gold Up'), ('PlaySound3DVP', 'Door Stone Open'),
                                                ('GetSoundPlaying', 'rain'), ('PlayLoopSound3DVP', 'Fire 40')])

    def test_a_semicolon_in_quotes_is_no_comment(self):
        self.assertEqual(sp.strip_script_comments('PlaySound "a;b" ; c'), 'PlaySound "a;b" ')

    def test_an_animated_model_counts_its_keyframe_file_once(self):
        names = ['meshes/r/guar.nif', 'meshes/r/xguar.kf', 'meshes/i/lever.nif', 'meshes/f/still.nif']
        self.assertEqual(sp.keyframes_only(names), {'meshes/r/xguar.kf', 'meshes/i/lever.nif', 'meshes/f/still.nif'})


if __name__ == '__main__':
    unittest.main()
