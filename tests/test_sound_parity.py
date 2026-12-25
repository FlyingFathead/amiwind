# SPDX-License-Identifier: GPL-3.0-only
"""Every sound the original plays has a route in AmiWind's sound table (tools/sound_parity.py, docs/SOUND_PARITY.md),
and every call site of OpenMW's code that plays one is an event row of its own.

The repository's own table must pass the check; the check itself must refuse each kind of gap: a sound the original
plays with no counterpart, a call site no event covers, a missing sound without an open register entry (an event: nor a
row handed on to be filed), an entry that is fixed while the table says missing, code that no longer asks for a sound,
code that now plays what the table calls missing, a history whose last run has other figures, a stale page, and a route
or an event that covers nothing. A run whose figures moved appends one line to the history; the SFX parity row's
figures are computed from the event rows."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import sound_parity as sp  # noqa: E402

ENGINE = 'engine/aga/src/aw_test.c'
CODE = 'static void door(void){S_StartSound(1,4,"Door Stone Open",o,1,1);}\n'


def census():
    return {'format': sp.CENSUS_FORMAT, 'soundgen_keys': {'land': 2}, 'openmw': {'commit': 'c0ffee1234', 'tree': 'ab'},
            'records': [
                {'id': 'Door Stone Open', 'file': 'Fx\\envrn\\stndr_op.wav', 'has_file': True,
                 'users': [{'kind': 'DOOR.SNAM', 'count': 3, 'examples': ['door_a']}]},
                {'id': 'book page', 'file': 'Fx\\BOOKPAG1.wav', 'has_file': True,
                 'users': [{'kind': 'OPENMW', 'where': 'apps/openmw/mwgui/bookwindow.cpp:206'}]},
                {'id': 'Unused Sound', 'file': 'Fx\\x.wav', 'has_file': True, 'users': []},
            ],
            'sites': [
                {'where': 'apps/openmw/mwgui/bookwindow.cpp:206', 'call': 'playSound', 'in': 'BookWindow::onNextPage',
                 'ids': ['book page']},
                {'where': 'apps/openmw/mwclass/door.cpp:197', 'call': 'playSound3D', 'in': 'Door::activate',
                 'via': "the door's opening sound"},
                {'where': 'apps/openmw/mwgui/windowmanagerimp.cpp:2480', 'call': 'playSound',
                 'in': 'WindowManager::playSound', 'expr': 'soundId'},
            ]}


def routes():
    return {'format': sp.ROUTES_FORMAT, 'routes': [
        {'key': 'doors', 'event': 'A door opens', 'match': [{'kind': 'DOOR.SNAM'}], 'state': 'plays',
         'plays_at': [[ENGINE, 'S_StartSound(1,4,"Door Stone Open"']]},
        {'key': 'books', 'event': 'A book page turns', 'match': [{'kind': 'OPENMW', 'id': 'book page'}],
         'state': 'missing', 'expect': [[ENGINE, 'book_page_sound();']], 'register': ['BOOK-SILENT-1']},
    ], 'events': [
        {'key': 'relays', 'event': 'A call that passes on its caller\'s sound', 'state': 'not-a-sound',
         'sites': [{'file': r'mwgui/windowmanagerimp\.cpp', 'in': r'::playSound$'}], 'note': 'its callers are the rows'},
        {'key': 'door-opens', 'event': 'A door opens', 'state': 'plays', 'sites': [{'file': r'mwclass/door\.cpp'}],
         'plays_at': [[ENGINE, 'S_StartSound(1,4,"Door Stone Open"']]},
        {'key': 'book-pages', 'event': 'A book page turns', 'state': 'missing',
         'sites': [{'file': r'mwgui/bookwindow\.cpp'}], 'register': ['BOOK-SILENT-1']},
    ]}


BUGS = {'BOOK-SILENT-1': 'open', 'OLD-FIXED-1': 'fixed'}


class Fixture:
    def __init__(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        (self.root / ENGINE).parent.mkdir(parents=True)
        (self.root / ENGINE).write_text(CODE, encoding='utf-8')
        self.page = self.root / 'PAGE.md'
        self.history = self.root / 'history.json'

    def record_run(self, census_data, routes_data, what='table', commit='0000000001'):
        sp.append_history(sp.history_line(sp.figures(census_data, routes_data, self.root), what, census_data,
                                          at='2026-12-24 00:00 UTC', version='v0.0.0-test', commit=commit,
                                          root=self.root), self.history)

    def write_page(self, census_data, routes_data):
        runs = sp.read_history(self.history)
        self.page.write_text('# Page\n\n' + '\n\n'.join(sp.render_block(n, census_data, routes_data, self.root, runs)
                                                       for n in sp.BLOCK) + '\n', encoding='utf-8')

    def check(self, census_data, routes_data, bugs=BUGS):
        return sp.check(census_data, routes_data, page=self.page, bugs=bugs, root=self.root, history=self.history)


class TheRepositoryTable(unittest.TestCase):
    def test_every_sound_of_the_original_has_its_route(self):
        problems = sp.check()
        self.assertEqual(problems, [], '\n'.join(problems))

    def test_the_census_and_the_routes_are_well_formed(self):
        census_data, routes_data = sp.load_json(sp.CENSUS), sp.load_json(sp.ROUTES)
        self.assertEqual(census_data['format'], sp.CENSUS_FORMAT)
        self.assertEqual(routes_data['format'], sp.ROUTES_FORMAT)
        self.assertGreater(len(census_data['records']), 400)
        self.assertGreater(len(census_data['sites']), 150)
        self.assertTrue(census_data['openmw'].get('commit') or census_data['openmw'].get('tree'))
        for r in routes_data['routes']:
            self.assertIn(r['state'], sp.STATES, r['key'])
            for m in r['match']:
                self.assertTrue(set(m) <= {'kind', 'id', 'where'}, (r['key'], m))
        for e in routes_data['events']:
            self.assertIn(e['state'], sp.STATES, e['key'])
            for m in e['sites']:
                self.assertTrue(set(m) <= {'file', 'in', 'what', 'call', 'line'}, (e['key'], m))

    def test_the_census_keeps_no_game_text(self):
        """only ids, file names, kinds, places and counts: no script text, no dialogue text; a call site holds its
        place in OpenMW's code, its function and call, and the record ids or the code expression it plays"""
        census_data = sp.load_json(sp.CENSUS)
        allowed = {'id', 'file', 'has_file', 'masters', 'volume', 'min', 'max', 'users'}
        use_keys = {'kind', 'where', 'count', 'examples'}
        for rec in census_data['records']:
            self.assertTrue(set(rec) <= allowed, rec['id'])
            for u in rec['users']:
                self.assertTrue(set(u) <= use_keys, (rec['id'], u))
        ids = {r['id'] for r in census_data['records']} | set(census_data.get('unknown_ids', []))
        for s in census_data['sites']:
            self.assertTrue(set(s) <= {'where', 'call', 'in', 'ids', 'expr', 'via', 'to', 'topic'}, s)
            self.assertTrue(s['where'].startswith(('apps/openmw/', 'files/')), s['where'])
            for i in s.get('ids', []):
                self.assertIn(i, ids, s['where'])

    def test_every_call_site_is_one_event_row(self):
        census_data, routes_data = sp.load_json(sp.CENSUS), sp.load_json(sp.ROUTES)
        rows, per_event, unmatched, counts, kinds = sp.build_events(census_data, routes_data)
        self.assertEqual(unmatched, [])
        site_rows = [r for r in rows if r['kind'] in sp.SITE_KINDS]
        self.assertEqual(sorted(r['where'] for r in site_rows), sorted(s['where'] for s in census_data['sites']))
        self.assertEqual(sum(per_event.values()), len(census_data['sites']))
        for r in rows:
            self.assertIn(r['state'], sp.EVENT_STATES + ('relay',), r)
            if r['state'] in ('partly', 'missing'):
                self.assertTrue(r['register'], r)                   # an entry, or a row waiting to be filed
        self.assertEqual(sum(counts.values()), len(rows))
        self.assertEqual({s: sum(c.get(s, 0) for c in kinds.values()) for s in counts}, counts)

    def test_the_history_is_a_listed_json_file_with_one_run_per_line(self):
        """the release takes it as a distributable file (a .jsonl was refused by tools/release.py allowed_files)"""
        import release
        name = 'config/' + sp.HISTORY.name
        self.assertIn(name, release.allowed_files(sp.ROOT))
        text = sp.HISTORY.read_text(encoding='utf-8')
        data = json.loads(text)
        self.assertEqual(data['schema'], sp.HISTORY_SCHEMA)
        self.assertEqual(len(text.splitlines()), len(data['runs']) + 5)       # braces, schema, list brackets
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'history.json'
            sp.write_history(data['runs'], path)
            self.assertEqual(path.read_text(encoding='utf-8'), text)        # written by the tool, never by hand
            sp.append_history(data['runs'][-1], path)
            self.assertEqual(len(path.read_text(encoding='utf-8').splitlines()), len(text.splitlines()) + 1)
            path.write_text('[]', encoding='utf-8')
            with self.assertRaises(ValueError):
                sp.read_history(path)

    def test_the_history_holds_the_last_run(self):
        runs = sp.read_history()
        self.assertGreaterEqual(len(runs), 2)
        fig = sp.figures(sp.load_json(sp.CENSUS), sp.load_json(sp.ROUTES))
        self.assertTrue(sp.same_figures(runs[-1], fig))
        for line in runs:
            self.assertTrue({'at', 'version', 'commit', 'openmw', 'what', 'records', 'routes'} <= set(line), line)
            self.assertIn(line['what'], ('census', 'table'))
        self.assertEqual(runs[0]['what'], 'census')

    def test_the_page_shows_the_last_run_and_the_one_before(self):
        page = sp.PAGE.read_text(encoding='utf-8')
        self.assertIn('**The last run:**', page)
        self.assertIn('**The run before:**', page)
        self.assertIn('**What changed:**', page)

    def test_the_tracker_row_figures(self):
        t = sp.tracker_figures(sp.figures(sp.load_json(sp.CENSUS), sp.load_json(sp.ROUTES)))
        self.assertEqual(t['in_game'], t['plays'] + t['partly'] + t['missing'])
        self.assertEqual(t['events'], t['in_game'] + t['outside'] + t['unused'])
        self.assertGreater(t['plays'], 0)
        self.assertGreater(t['relays'], 0)

    def test_the_rows_waiting_to_be_filed_are_listed(self):
        waiting = [e['key'] for e in sp.load_json(sp.ROUTES)['events'] if e.get('to_file')]
        for key in waiting:
            e = next(x for x in sp.load_json(sp.ROUTES)['events'] if x['key'] == key)
            self.assertIn(e['state'], sp.NEEDS_REGISTER)
            self.assertFalse(e.get('register'))


class TheCheckRefuses(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()
        self.addCleanup(self.f.dir.cleanup)
        self.census, self.routes = census(), routes()
        self.f.record_run(self.census, self.routes)
        self.f.write_page(self.census, self.routes)

    def rewrite(self, c, r):
        """the table changed: its run recorded and the page written again, so only the change itself is judged"""
        self.f.record_run(c, r, commit='0000000002')
        self.f.write_page(c, r)

    def test_a_good_table_passes(self):
        self.assertEqual(self.f.check(self.census, self.routes), [])

    def test_a_sound_of_the_original_without_a_route(self):
        c = copy.deepcopy(self.census)
        c['records'].append({'id': 'Menu Size', 'file': 'Fx\\menu.wav', 'has_file': True,
                             'users': [{'kind': 'OPENMW', 'where': 'apps/openmw/mwgui/windowmanagerimp.cpp:999'}]})
        problems = self.f.check(c, self.routes)
        self.assertTrue(any('Menu Size' in p and 'matches no route' in p for p in problems), problems)

    def test_a_call_site_without_an_event(self):
        c = copy.deepcopy(self.census)
        c['sites'].append({'where': 'apps/openmw/mwgui/journalwindow.cpp:655', 'call': 'playSound',
                           'in': 'JournalWindowImpl::notifyClose', 'ids': ['book close']})
        problems = self.f.check(c, self.routes)
        self.assertTrue(any('journalwindow.cpp:655' in p and 'matches no event' in p for p in problems), problems)

    def test_an_event_that_covers_nothing(self):
        r = copy.deepcopy(self.routes)
        r['events'].append({'key': 'gone', 'event': 'A site the census no longer has', 'state': 'outside',
                            'sites': [{'file': r'mwgui/nowindow\.cpp'}], 'note': 'not the game'})
        self.rewrite(self.census, r)
        problems = self.f.check(self.census, r)
        self.assertIn('event gone: matches no call site of the census (a stale event)', problems)

    def test_a_missing_event_without_its_entry(self):
        r = copy.deepcopy(self.routes)
        del r['events'][2]['register']
        self.rewrite(self.census, r)
        problems = self.f.check(self.census, r)
        self.assertIn('book-pages: missing names the open register entry that holds it', problems)

    def test_a_missing_event_waiting_to_be_filed_passes(self):
        r = copy.deepcopy(self.routes)
        del r['events'][2]['register']
        r['events'][2]['to_file'] = 'book-pages'
        self.rewrite(self.census, r)
        self.assertEqual(self.f.check(self.census, r), [])
        rows = sp.build_events(self.census, r, self.f.root)[0]
        self.assertIn('to be filed (book-pages)', next(x for x in rows if x['event'] == 'book-pages')['register'])

    def test_to_file_only_on_an_event_that_does_not_play_and_has_no_entry(self):
        for where, change in (('with an entry', lambda r: r['events'][2].update(to_file='x')),
                              ('on a playing event', lambda r: r['events'][1].update(to_file='x')),
                              ('on a route', lambda r: r['routes'][1].update(to_file='x')),
                              ('empty', lambda r: (r['events'][2].pop('register'), r['events'][2].update(to_file='')))):
            r = copy.deepcopy(self.routes)
            change(r)
            problems = sp.check_routes(r, BUGS, self.f.root)
            self.assertTrue(any('to_file names the row' in p for p in problems), (where, problems))

    def test_a_missing_sound_without_a_register_entry(self):
        r = copy.deepcopy(self.routes)
        del r['routes'][1]['register']
        self.rewrite(self.census, r)
        problems = self.f.check(self.census, r)
        self.assertTrue(any('books: missing names the open register entry' in p for p in problems), problems)

    def test_a_register_entry_that_is_not_there(self):
        r = copy.deepcopy(self.routes)
        r['routes'][1]['register'] = ['NO-SUCH-ENTRY-1']
        self.rewrite(self.census, r)
        problems = self.f.check(self.census, r)
        self.assertTrue(any('NO-SUCH-ENTRY-1 is not in the register' in p for p in problems), problems)

    def test_a_missing_sound_whose_entry_is_fixed(self):
        r = copy.deepcopy(self.routes)
        r['routes'][1]['register'] = ['OLD-FIXED-1']
        r['events'][2]['register'] = ['OLD-FIXED-1']
        self.rewrite(self.census, r)
        problems = self.f.check(self.census, r)
        self.assertTrue(any(p.startswith('books:') and 'OLD-FIXED-1 is fixed' in p for p in problems), problems)
        self.assertTrue(any(p.startswith('book-pages:') and 'OLD-FIXED-1 is fixed' in p for p in problems), problems)

    def test_code_that_no_longer_asks_for_the_sound(self):
        (self.f.root / ENGINE).write_text('static void door(void){}\n', encoding='utf-8')
        problems = self.f.check(self.census, self.routes)
        self.assertTrue(any(p.startswith('doors: the anchor') and 'is not in the code' in p for p in problems), problems)
        self.assertTrue(any(p.startswith('door-opens: the anchor') for p in problems), problems)

    def test_code_that_plays_what_the_table_calls_missing(self):
        (self.f.root / ENGINE).write_text(CODE + 'static void page(void){book_page_sound();}\n', encoding='utf-8')
        problems = self.f.check(self.census, self.routes)
        self.assertTrue(any('books: missing, and its expected anchor' in p and 'stale' in p for p in problems),
                        problems)

    def test_a_route_that_covers_nothing(self):
        r = copy.deepcopy(self.routes)
        r['routes'].append({'key': 'gone', 'event': 'An event the census no longer has', 'state': 'outside',
                            'match': [{'kind': 'OPENMW', 'id': 'No Such Sound'}], 'note': 'not the game'})
        self.rewrite(self.census, r)
        problems = self.f.check(self.census, r)
        self.assertIn('route gone: matches no use of the census (a stale route)', problems)

    def test_a_plays_route_without_its_code(self):
        r = copy.deepcopy(self.routes)
        del r['routes'][0]['plays_at']
        self.rewrite(self.census, r)
        problems = self.f.check(self.census, r)
        self.assertTrue(any('doors: plays names the code' in p for p in problems), problems)

    def test_an_outside_route_without_its_reason(self):
        r = copy.deepcopy(self.routes)
        r['routes'][1] = {'key': 'books', 'event': 'A book page turns', 'state': 'outside',
                          'match': [{'kind': 'OPENMW', 'id': 'book page'}]}
        self.rewrite(self.census, r)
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

    def test_a_history_whose_last_run_has_other_figures(self):
        r = copy.deepcopy(self.routes)
        r['events'][2]['state'] = 'outside'
        r['events'][2]['note'] = 'not the game'
        del r['events'][2]['register']
        self.f.write_page(self.census, r)
        problems = self.f.check(self.census, r)
        self.assertTrue(any('its last run' in p and 'other figures' in p for p in problems), problems)

    def test_no_history(self):
        self.f.history.write_text('', encoding='utf-8')
        self.f.write_page(self.census, self.routes)
        problems = self.f.check(self.census, self.routes)
        self.assertTrue(any('no run yet' in p for p in problems), problems)

    def test_a_moved_line_is_not_a_stale_page(self):
        """the page names files with their line; a line that drifted is not a change of the table"""
        (self.f.root / ENGINE).write_text('\n\n' + CODE, encoding='utf-8')
        self.assertEqual(self.f.check(self.census, self.routes), [])


class TheEventRows(unittest.TestCase):
    def test_one_row_per_call_site_and_per_record_use(self):
        f = Fixture()
        self.addCleanup(f.dir.cleanup)
        rows, per_event, unmatched, counts, kinds = sp.build_events(census(), routes(), f.root)
        self.assertEqual(unmatched, [])
        self.assertEqual(per_event, {'relays': 1, 'door-opens': 1, 'book-pages': 1})
        # the three call sites, the door record's field (the book's only use is OpenMW's: its site is its row), the
        # unused record
        self.assertEqual(len(rows), 5)
        self.assertEqual(counts, {'plays': 2, 'partly': 0, 'missing': 1, 'outside': 0, 'unused': 1, 'relay': 1})
        self.assertEqual(kinds, {'OpenMW code': {'plays': 1, 'missing': 1, 'relay': 1}, 'doors': {'plays': 1},
                                 'records nothing uses': {'unused': 1}})
        door = next(r for r in rows if r['event'] == 'door-opens')
        self.assertEqual(door['ours'], f'{ENGINE}:1')
        self.assertEqual(next(r for r in rows if r['event'] == 'book-pages')['ours'], 'none')

    def test_a_relay_is_listed_and_not_counted(self):
        f = Fixture()
        self.addCleanup(f.dir.cleanup)
        t = sp.tracker_figures(sp.figures(census(), routes(), f.root))
        self.assertEqual(t, {'events': 4, 'in_game': 3, 'plays': 2, 'partly': 0, 'missing': 1, 'outside': 0,
                             'unused': 1, 'relays': 1})
        page = sp.render_events(census(), routes(), f.root)
        self.assertIn('| mwgui/windowmanagerimp.cpp:2480 | WindowManager::playSound | soundId | `relays` | relay | - |',
                      page)

    def test_site_matchers(self):
        site = {'where': 'apps/openmw/mwmechanics/character.cpp:2261', 'call': 'playSound3D',
                'in': 'CharacterController::update', 'ids': ['Health Damage']}
        self.assertTrue(sp.site_matches({'file': r'mwmechanics/character\.cpp', 'line': 2261}, site))
        self.assertFalse(sp.site_matches({'file': r'mwmechanics/character\.cpp', 'line': 226}, site))
        self.assertTrue(sp.site_matches({'what': '^health damage$'}, site))       # what: any case
        self.assertTrue(sp.site_matches({'in': '::update$', 'call': 'playSound3D'}, site))
        self.assertFalse(sp.site_matches({'call': 'playSound'}, site))             # call: the whole name
        first, second = {'key': 'a', 'sites': [{'line': 2261}]}, {'key': 'b', 'sites': [{'file': 'character'}]}
        self.assertIs(sp.event_of([first, second], site), first)
        self.assertIs(sp.event_of([second, first], site), second)
        self.assertIsNone(sp.event_of([{'key': 'c', 'sites': [{'file': 'door'}]}], site))


class TheHistory(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()
        self.addCleanup(self.f.dir.cleanup)
        (self.f.root / 'config').mkdir()
        self.census_path, self.routes_path = self.f.root / 'config' / 'c.json', self.f.root / 'config' / 'r.json'
        self.census_path.write_text(json.dumps(census()), encoding='utf-8')
        self.routes_path.write_text(json.dumps(routes()), encoding='utf-8')
        self.f.page.write_text('# Page\n\n' + '\n\n'.join(f'{a}\n{b}' for a, b in sp.BLOCK.values()) + '\n',
                               encoding='utf-8')
        self.patches = mock.patch.multiple(sp, CENSUS=self.census_path, ROUTES=self.routes_path, PAGE=self.f.page,
                                           HISTORY=self.f.history, ROOT=self.f.root)
        self.patches.start()
        self.addCleanup(self.patches.stop)

    def render(self):
        with mock.patch('builtins.print'):
            self.assertEqual(sp.cmd_render(None), 0)
        return sp.read_history(self.f.history)

    def test_render_appends_a_run_only_when_the_figures_move(self):
        runs = self.render()
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0]['what'], 'table')
        self.assertEqual(runs[0]['openmw'], 'c0ffee1234')
        self.assertEqual(runs[0]['events']['missing'], 1)
        self.assertEqual(len(self.render()), 1)                     # nothing moved: no new line
        r = routes()
        r['events'][2].update(state='plays', plays_at=[[ENGINE, 'S_StartSound(1,4,"Door Stone Open"']])
        del r['events'][2]['register']
        self.routes_path.write_text(json.dumps(r), encoding='utf-8')
        runs = self.render()
        self.assertEqual(len(runs), 2)
        self.assertEqual((runs[1]['events']['plays'], runs[1]['events']['missing']), (3, 0))
        page = self.f.page.read_text(encoding='utf-8')
        self.assertIn('**What changed:** events: plays +1, missing -1; records: no change; routes: no change.', page)
        self.assertEqual(sp.check(page=self.f.page, bugs=BUGS, root=self.f.root, history=self.f.history), [])

    def test_the_page_names_the_last_run_and_the_one_before(self):
        a = {'at': '2026-12-24 01:00 UTC', 'version': 'v1', 'commit': 'aaaa', 'openmw': 'cafe', 'what': 'census',
             'records': {'plays': 1}, 'routes': {'plays': 1}, 'events': None, 'kinds': None}
        b = dict(a, at='2026-12-24 02:00 UTC', commit='bbbb', what='table', records={'plays': 2},
                 events={'plays': 5, 'missing': 1, 'relay': 2})
        text = sp.render_history([a, b])
        self.assertIn('**The last run:** 2026-12-24 02:00 UTC, v1 at commit bbbb, OpenMW cafe, the table changed. '
                      'Event rows: plays 5, partly 0, missing 1, outside 0, unused 0, relays 2.', text)
        self.assertIn('**The run before:** 2026-12-24 01:00 UTC, v1 at commit aaaa, OpenMW cafe, a census. Event rows: '
                      'not counted then.', text)
        self.assertIn('**What changed:** events: not counted before; records: plays +1; routes: no change.', text)
        self.assertIn('No run is recorded yet.', sp.render_history([]))

    def test_the_tracker_command_writes_the_rows_figures(self):
        out = self.f.root / 'figures.json'
        with mock.patch('builtins.print'):
            self.assertEqual(sp.cmd_tracker(mock.Mock(out=str(out))), 0)
        data = json.loads(out.read_text(encoding='utf-8'))
        self.assertEqual(data['schema'], sp.TRACKER_SCHEMA)
        self.assertEqual(data['measured']['in_game'], 3)
        self.assertEqual(data['measured']['plays'], 2)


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
