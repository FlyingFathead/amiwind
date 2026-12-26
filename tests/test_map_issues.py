# SPDX-License-Identifier: GPL-3.0-only
"""The bug register on the Toolkit Map (tools/map_issues.py): the Issues layer from the register's own entries, the
entries without a place listed with their reason, and a place proposal (aw-map-place-1) checked and applied through
the register's own command (bug_register.py set ID --coordinates, source "map"). Synthetic entries only."""
import datetime
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'src', ROOT / 'tools'):
    sys.path.insert(0, str(p))
import bug_register as br  # noqa: E402
import map_issues as mi  # noqa: E402

NOW = datetime.datetime(2026, 12, 26, 10, 0, 0, tzinfo=datetime.timezone.utc)


def entry(i, **extra):
    b = {'id': i, 'title': 'a test entry ' + i, 'state': 'open'}
    b.update(extra)
    return b


BUGS = [entry('MAPTEST-OUT-77', coordinates={'source': 'hud', 'global_xyz': [-10957.4, -72364, 282], 'cell': '-2,-9'},
              map={'id': 'seyda_neen', 'type': 'exterior', 'game': 'morrowind'}),
        entry('MAPTEST-ROOM-77', map={'id': 'census_office', 'type': 'interior', 'game': 'morrowind'},
              coordinates={'source': 'hud', 'local_xyz': [1, 2, 3]}),
        entry('MAPTEST-NONE-77'),
        entry('MAPTEST-SEEN-77', reports=[{'at': '2026-12-20', 'version': 'v0.0.76',
                                           'coordinates': {'source': 'hud', 'global_xyz': [100, 200, 300]}}]),
        entry('MAPTEST-CLOSED-77', state='closed', coordinates={'source': 'hud', 'global_xyz': [5, 6, 7]})]


class Layer(unittest.TestCase):
    def setUp(self):
        self.doc = mi.issues(BUGS, rooms={'census and excise office': {'map': 'census_office'}}, rel=[], now=NOW)
        self.by = {e['id']: e for e in self.doc['entries']}

    def test_places_come_from_the_register_rows(self):
        self.assertEqual(self.doc['format'], 'aw-map-issues-1')
        self.assertEqual(self.by['MAPTEST-OUT-77']['global'], [-10957, -72364, 282])
        self.assertEqual(self.by['MAPTEST-ROOM-77']['room'], 'census and excise office')   # counted on its door
        self.assertIsNone(self.by['MAPTEST-ROOM-77']['global'])
        self.assertEqual(self.by['MAPTEST-SEEN-77']['sightings'][0]['global'], [100, 200, 300])
        self.assertEqual(self.by['MAPTEST-CLOSED-77']['status'], 'closed')

    def test_an_entry_without_a_place_is_listed_never_guessed(self):
        self.assertNotIn('MAPTEST-NONE-77', self.by)
        none = [w for w in self.doc['without_place'] if w['id'] == 'MAPTEST-NONE-77']
        self.assertEqual(len(none), 1)
        self.assertEqual(none[0]['why'], 'no place recorded')
        doc = mi.issues(BUGS, rooms={}, rel=[], now=NOW)                  # a room the lists do not hold
        why = {w['id']: w['why'] for w in doc['without_place']}
        self.assertIn('census_office', why['MAPTEST-ROOM-77'])

    def test_location_row_of_the_dev_tracker(self):
        loc = mi.entry_location(BUGS[0])
        self.assertTrue(loc['recorded'] and loc['on_map'])
        self.assertFalse(mi.entry_location(BUGS[2])['on_map'])
        self.assertTrue(mi.entry_location(BUGS[3])['on_map'])            # through its sighting

    def test_find(self):
        self.assertEqual(mi.find(BUGS, 'maptest-out-77')[0]['id'], 'MAPTEST-OUT-77')
        self.assertEqual({r['id'] for r in mi.find(BUGS, 'test entry')}, {b['id'] for b in BUGS})
        self.assertEqual(mi.find(BUGS, ''), [])


class Proposal(unittest.TestCase):
    IDS = {b['id'] for b in BUGS}

    def body(self, **extra):
        b = {'entry': 'MAPTEST-NONE-77', 'global_xyz': [-10957.4, -72364.6, 282.2], 'z_from': 'land',
             'cell': [-2, -9], 'cell_name': 'Seyda Neen', 'region': 'Bitter Coast Region', 'game_map': 'a95821fdce108c46',
             'note': 'by the census office door'}
        b.update(extra)
        return b

    def test_a_good_proposal(self):
        doc = mi.proposal(self.body(), self.IDS, now=NOW)
        self.assertEqual(doc['global_xyz'], [-10957, -72365, 282])
        self.assertEqual((doc['marked'], doc['marked_by'], doc['kind']), ('2026-12-26 10:00:00 UTC', 'the maintainer', 'exterior'))
        self.assertEqual(mi.check(doc, self.IDS), [])
        self.assertEqual(mi.proposal_name(doc), 'MAPTEST-NONE-77-20261226-100000.json')

    def test_bad_proposals_are_refused_with_the_reason(self):
        for extra, why in (({'entry': 'NOT-IN-THE-REGISTER'}, 'no register entry'), ({'cell': [0, 0]}, 'not the cell of'),
                           ({'z_from': 'guess'}, 'z_from is one of'), ({'note': 'a | b'}, 'note is one line'),
                           ({'local_xyz': [1, 2, 3]}, 'unknown field'), ({'global_xyz': [1, 2]}, 'global_xyz is')):
            with self.assertRaises(ValueError) as e:
                mi.proposal(self.body(**extra), self.IDS, now=NOW)
            self.assertIn(why, str(e.exception), extra)

    def test_applied_through_the_register_command_with_source_map(self):
        doc = mi.proposal(self.body(), self.IDS, now=NOW)
        ran = []
        argv = mi.apply(doc, bugs=BUGS, run=lambda a: ran.append(a) or 0)
        self.assertEqual(ran, [argv])
        self.assertEqual(argv[:3], ['set', 'MAPTEST-NONE-77', '--coordinates'])
        coords = json.loads(argv[3])
        self.assertEqual(coords, {'source': 'map', 'global_xyz': [-10957, -72365, 282], 'cell': '-2,-9 Seyda Neen',
                                  'region': 'Bitter Coast Region'})
        self.assertEqual(br.coordinates_problems(coords), [])               # the register's own check takes it
        self.assertIn('a spot marked on the Toolkit Map', br.coordinates_text(coords))
        self.assertEqual(mi.apply(doc, bugs=BUGS, dry_run=True, run=lambda a: 1 / 0), argv)   # a dry run runs nothing

    def test_apply_keeps_what_the_register_holds(self):
        doc = mi.proposal(self.body(entry='MAPTEST-OUT-77', cell=None), self.IDS, now=NOW)
        with self.assertRaises(ValueError):                                 # coordinates already: --replace only
            mi.apply(doc, bugs=BUGS, run=lambda a: 0)
        self.assertTrue(mi.apply(doc, bugs=BUGS, replace=True, dry_run=True))
        held = mi.proposal(self.body(entry='MAPTEST-CLOSED-77', global_xyz=[5, 6, 7], cell=None), self.IDS, now=NOW)
        self.assertTrue(mi.held(held, BUGS))
        with self.assertRaises(ValueError):
            mi.apply(held, bugs=BUGS, replace=True, dry_run=True)
        room = mi.proposal(self.body(entry='MAPTEST-ROOM-77', cell=None), self.IDS, now=NOW)
        with self.assertRaises(ValueError):                                 # an interior entry's place is its room
            mi.apply(room, bugs=BUGS, replace=True, dry_run=True)


if __name__ == '__main__':
    unittest.main()
