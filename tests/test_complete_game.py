# SPDX-License-Identifier: GPL-3.0-only
"""The road to a feature-complete game (tools/complete_game.py, COMPLETE-GAME-VIEW-70): docs/complete-game.json is valid
against its schema and backed by the trackers it is drawn from, the generated blocks of docs/ROADMAP.md and the
history page's reconcile marks are current (a stale page fails here), every open box of the old checklists is
reconciled, and the links into the moved log still land."""
import copy
import io
import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'tools', ROOT / 'src'):          # src first (TEST-WORKER-SYSPATH-32): inserted last, it comes first
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import complete_game as C  # noqa: E402
import doc_toc  # noqa: E402


class Road(unittest.TestCase):
    def setUp(self):
        self.doc = C.load()

    def test_data_valid_and_pages_current(self):
        self.assertEqual(C.problems(self.doc), [])
        self.assertEqual(C.page_problems(self.doc), [],
                         'docs/ROADMAP.md or the history page is stale: run tools/complete_game.py render')

    def test_the_schema_fixes_the_states_and_the_ways(self):
        schema = json.loads(C.SCHEMA.read_text(encoding='utf-8'))
        self.assertEqual(tuple(schema['$defs']['state']['enum']), C.STATES)
        self.assertEqual(tuple(schema['$defs']['way']['enum']), C.WAYS)
        self.assertEqual(tuple(schema['$defs']['area_key']['enum']), C.AREAS)
        self.assertEqual(set(schema['$defs']['tracker']['enum']), {'progress', 'game-features', 'mwscript', 'census',
                                                                  'quests'})

    def test_every_tracker_row_is_a_line_of_the_road(self):
        keys = {f['key'] for f in self.doc['features']}
        gf = json.loads(C.GAME_FEATURES.read_text(encoding='utf-8'))
        self.assertLessEqual({f['id'] for f in gf['features']}, keys)
        self.assertLessEqual(set(C.tracker_records()), keys)
        self.assertEqual({f['area'] for f in self.doc['features']}, set(C.AREAS))
        self.assertEqual(len([f for f in self.doc['features'] if f['source']['tracker'] == 'census']), 37)

    def test_the_checks_refuse_what_their_trackers_do_not_back(self):
        def refused(change, word):
            doc = copy.deepcopy(self.doc)
            change(doc)
            found = C.problems(doc)
            self.assertTrue(any(word in p for p in found), (word, found[:5]))

        def rec(doc, tracker, state=None):
            return next(f for f in doc['features'] if f['source']['tracker'] == tracker
                        and (state is None or f['state'] == state))
        refused(lambda d: rec(d, 'game-features').update(state='finished'), 'is not one of')
        refused(lambda d: rec(d, 'census').pop('source'), 'source is required')
        refused(lambda d: rec(d, 'game-features', 'partial').update(state='plays'), 'not what its tracker gives')
        refused(lambda d: rec(d, 'progress').update(measured={'ready': 1, 'total': 2}), 'not what its tracker gives')
        # any census line that does not play yet and names register entries (the data's states move as work lands:
        # v0.0.70-dev4 left no census line "missing")
        refused(lambda d: next(f for f in d['features'] if f['source']['tracker'] == 'census' and f['state'] != 'plays'
                               and f['bugs']).update(state='plays'), 'register entries')
        refused(lambda d: rec(d, 'quests').update(state='plays'), 'play session')
        refused(lambda d: rec(d, 'census', 'partial').update(missing=''), 'says what is missing')
        refused(lambda d: rec(d, 'census').update(way=['everyone']), 'is not one of')
        refused(lambda d: rec(d, 'census').update(bugs=['NO-SUCH-ENTRY-99']), 'not in docs/bugs/bugs.json')
        refused(lambda d: d['features'].remove(rec(d, 'mwscript')), 'the data has no record')
        refused(lambda d: d['reconcile'][0].update(went='carried', feature='no-such-feature'), 'carried needs')
        refused(lambda d: d['outside'].append({'key': d['features'][0]['key'], 'name': 'twice'}), 'a key is used once')

    def test_every_open_box_of_the_old_checklists_is_reconciled(self):
        text = C.HISTORY.read_text(encoding='utf-8')
        placed = C.reconcile_lines(self.doc, text)
        self.assertEqual(len(placed), 112)
        self.assertEqual(len({n for n, _ in placed}), 112)
        self.assertEqual(text.count('_(Reconciled 28 November 2026: '), 112)
        lines = text.split('\n')
        for n, r in placed:
            self.assertEqual(lines[n].lstrip().startswith('- [x]'), r['went'] == 'shipped', r['match'])
        marked = {n for n, _ in placed}
        for n, line in enumerate(lines):
            m = C.BOX.match(line)
            if m and m.group(2) == ' ':
                self.assertIn(n, marked, line[:80])
        counts = C.reconcile_counts(self.doc)
        self.assertEqual(sum(counts.values()), 112)

    def test_links_into_the_moved_log_still_land(self):
        road = C.ROADMAP.read_text(encoding='utf-8')
        history = C.HISTORY.read_text(encoding='utf-8')
        here, there = doc_toc.anchors(road), doc_toc.anchors(history)
        for r in self.doc['redirects']:
            self.assertIn(r['anchor'], here)
            self.assertIn(r['anchor'], there)
        self.assertIn('the-road-to-a-feature-complete-game', here)

    def test_the_road_names_the_version_and_adds_up(self):
        road = C.ROADMAP.read_text(encoding='utf-8')
        version = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
        self.assertIn('AmiWind v%s._' % version, road)
        t = C.tally(self.doc['features'])
        self.assertIn('**%d play as the original**, %d are partial, %d are missing and %d are not checked in play yet'
                      % (t['plays'], t['partial'], t['missing'], t['not-checked']), road)
        self.assertEqual(sum(t.values()), len(self.doc['features']))

    def test_the_road_prints_counts_of_the_work_list_never_its_ids(self):
        road = C.ROADMAP.read_text(encoding='utf-8')
        block = road.split(C.BEGIN % 'COMPLETE-GAME')[1].split(C.END % 'COMPLETE-GAME')[0]
        named = set(re.findall(r'\b[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+\b', block))
        bugs = {b for f in self.doc['features'] for b in f['bugs']}
        self.assertLessEqual(named, bugs)            # every capital id on the block is a register entry it links

    def test_the_check_and_set_refuse_a_work_item_id_before_any_page_is_drawn(self):
        # COMPLETE-GAME-CHECK-MISSES-PRIVATE-IDS-70: gate 13902 failed late on the test above, after the check (run by
        # the pregate and by the docs scribe) had passed a gap text naming a work item; the check now refuses it
        item = 'PICKPROBE-HELD-MODEL-70'
        rec = next(f for f in self.doc['features'] if f['source']['tracker'] == 'census' and f['state'] == 'partial')
        for change in (lambda d: self._rec(d, rec['key']).update(missing='The held tool is drawn as the hand (%s).' % item),
                       lambda d: d.update(intro=d['intro'] + ' See %s.' % item),
                       # cut first, so the text's own length limit (1200) cannot hide the id check
                       lambda d: d['plan'][0].update(text=d['plan'][0]['text'][:900] + ' ' + item),
                       lambda d: d['outside'][0].update(name=d['outside'][0]['name'] + ' ' + item)):
            doc = copy.deepcopy(self.doc)
            change(doc)
            found = C.problems(doc)
            self.assertTrue(any('names %s' % item in p for p in found), found[:5])
        # a register entry the data links may be named; the evidence (not shown on a page) is not read
        linked = next(b for f in self.doc['features'] for b in f['bugs'])
        doc = copy.deepcopy(self.doc)
        self._rec(doc, rec['key']).update(missing='Still open: %s.' % linked, evidence='Gated with %s.' % item)
        self.assertEqual(C.problems(doc), [])
        # set refuses at write time and writes nothing
        with mock.patch.object(C, 'save') as save, mock.patch('sys.stdout', new_callable=io.StringIO) as said:
            rc = C.main(['set', rec['key'], 'missing=The held tool is drawn as the hand (%s).' % item])
        self.assertEqual(rc, 1)
        save.assert_not_called()
        self.assertIn('names %s' % item, said.getvalue())

    @staticmethod
    def _rec(doc, key):
        return next(f for f in doc['features'] if f['key'] == key)

    def test_the_schema_reader_catches_its_own_rules(self):
        schema = {'type': 'object', 'additionalProperties': False, 'required': ['a'],
                  'properties': {'a': {'type': 'integer', 'minimum': 0}, 'b': {'enum': ['x']}}}
        self.assertEqual(C.validate({'a': 1}, schema), [])
        self.assertTrue(C.validate({'a': True}, schema))           # a boolean is not a whole number
        self.assertTrue(C.validate({'a': -1}, schema))
        self.assertTrue(C.validate({'b': 'x'}, schema))            # a is required
        self.assertTrue(C.validate({'a': 1, 'c': 0}, schema))      # no other field
        self.assertTrue(C.validate({'a': 1, 'b': 'y'}, schema))


if __name__ == '__main__':
    unittest.main()
