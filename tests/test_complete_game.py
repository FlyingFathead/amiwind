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
import tempfile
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
                                                                  'quests', 'lights', 'sound-parity'})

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

    def test_the_sound_parity_row_is_drawn_from_its_figures_while_they_are_in_the_tree(self):
        """SFX-ALL-MAPPED-73: the readers know the tracker before the data holds its row (expand, then contract)"""
        self.assertIn('sound-parity', C.COMPUTED)
        if not C.SOUNDS.is_file():                     # the expand step: no figures in the tree, no row drawn
            self.assertNotIn('sound-parity', C.tracker_records())
            self.assertNotIn('sound-parity', {f['key'] for f in self.doc['features']})
        figures = {'events': 856, 'in_game': 778, 'plays': 409, 'partly': 253, 'missing': 116, 'outside': 31,
                   'unused': 47, 'relays': 20}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'sound-parity-figures.json'
            path.write_text(json.dumps({'schema': C.SOUNDS_SCHEMA, 'measured': figures}), encoding='utf-8')
            with mock.patch.object(C, 'SOUNDS', path):
                row = C.tracker_records()['sound-parity']
                self.assertEqual(row['source'], {'tracker': 'sound-parity', 'ref': 'events'})
                self.assertEqual((row['area'], row['state'], row['measured']), ('systems', 'partial', figures))
                self.assertIn('409 of the 778 event rows in the game play in the code', row['evidence'])
                self.assertIn('253 play in part and 116 not yet', row['missing'])
                doc = copy.deepcopy(self.doc)
                doc['features'] = [f for f in doc['features'] if f['key'] != 'sound-parity']
                self.assertIn('sound-parity: its tracker gives it, the data has no record (complete_game.py '
                              'measure)', C.problems(doc))
                doc['features'] = C.in_order(doc, C.redrawn(doc, C.register()))
                moves = copy.deepcopy(C.load_moves())
                # the contract step (the sound row in the tree's data) wrote its start record into the tree's moves;
                # the check is the measure's own: a row without one gets it, so the copy is taken without the row's
                moves['moves'] = [m for m in moves['moves'] if m['row'] != 'sound-parity']
                self.assertEqual(C.ensure_start(doc, moves), 1)             # the measure writes its start record
                self.assertEqual([p for p in C.problems(doc, moves=moves) if p.startswith('sound-parity:')], [])
                drawn = next(f for f in doc['features'] if f['key'] == 'sound-parity')
                drawn['measured'] = dict(figures, plays=410)
                self.assertTrue(any(p.startswith('sound-parity: measured') and 'not what its tracker gives' in p
                                    for p in C.problems(doc, moves=moves)))
            path.write_text(json.dumps({'schema': C.SOUNDS_SCHEMA, 'measured': dict(
                figures, in_game=409, partly=0, missing=0)}), encoding='utf-8')
            with mock.patch.object(C, 'SOUNDS', path):
                self.assertEqual(C.tracker_records()['sound-parity']['state'], 'not-checked')   # never plays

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
        self.assertIn('**%d of them play as in the original**, %d work but are not complete yet, %d are missing, and %d '
                      'are in the game but not yet tried in play' % (t['plays'], t['partial'], t['missing'],
                                                                     t['not-checked']), road)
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
                       # cut first, so the text's own length limit cannot hide the id check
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


class FeatureTree(unittest.TestCase):
    """The feature tree (TRACKER-FEATURE-LINKING-72): the parts of features followed on their own, every key of the
    tree a row a work item or a register entry may name, a part's state rolled up from its links and never typed."""
    ENDING = ('quest-main-ending-first-meeting', 'quest-main-ending-chamber-fight', 'quest-main-ending-heart',
              'quest-main-ending-collapse', 'quest-main-ending-azura')

    def setUp(self):
        self.doc = C.load()
        self.bugs = C.register()

    def refused(self, change, word, bugs=None):
        doc = copy.deepcopy(self.doc)
        change(doc)
        found = C.problems(doc, bugs if bugs is not None else self.bugs)
        self.assertTrue(any(word in p for p in found), (word, found[:5]))

    def test_the_main_quests_ending_is_a_part_with_its_five_steps(self):
        kids = {c['key']: c for c in C.children(self.doc)}
        self.assertEqual(kids['quest-main-ending']['parent'], 'quest-main')
        self.assertIn('endgame-tools', kids['quest-main-ending']['see_also'])
        self.assertEqual([k for k, c in kids.items() if c['parent'] == 'quest-main-ending'], list(self.ENDING))
        for k in self.ENDING + ('quest-main-ending',):
            self.assertEqual(C.top_feature(self.doc, k), 'quest-main', k)
        rows = C.row_keys(self.doc)
        self.assertEqual(len(rows), len(set(rows)))
        self.assertLessEqual(set(self.ENDING), set(rows))
        self.assertIn('builder', rows)                    # the outside parts are rows too
        self.assertIsNone(C.top_feature(self.doc, 'no-such-row'))

    def test_the_tree_refuses_a_part_out_of_place(self):
        part = {'key': 'quest-main-ending-extra', 'parent': 'no-such-feature', 'name': 'An extra step',
                'about': 'Something the ending does.'}
        self.refused(lambda d: d['children'].append(dict(part)), 'is no feature and no part of the tree')
        self.refused(lambda d: d['children'].append(dict(part, parent='builder')), 'is no feature and no part')

        def loop(d):
            kids = {c['key']: c for c in d['children']}
            kids['quest-main-ending']['parent'] = 'quest-main-ending-heart'
        self.refused(loop, 'its parents run in a loop')
        self.refused(lambda d: d['children'].append(dict(part, parent='quest-main', see_also=['no-such-row'])),
                     'is no other row of the tree')
        self.refused(lambda d: d['children'].append(dict(part, key='quest-main', parent='quest-hlaalu')),
                     'a key is used once')
        self.refused(lambda d: d['children'].append(dict(part, parent='quest-main', state='plays')),
                     'unknown field state')                 # a part has no state of its own
        self.refused(lambda d: d['children'].append(dict(part, parent='quest-main', about='See %s.'
                                                         % 'ENDGAME-SCRIPT-PARITY-AUDIT-72')), 'names ENDGAME')

    def test_a_register_entry_names_a_row_and_a_playing_feature_has_no_open_entry(self):
        bugs = copy.deepcopy(self.bugs)
        bugs['TREE-TEST-ENTRY-72'] = {'id': 'TREE-TEST-ENTRY-72', 'state': 'open', 'feature': 'no-such-row'}
        self.refused(lambda d: None, 'names the feature no-such-row, which is no row', bugs)
        plays = next(f for f in self.doc['features'] if f['state'] == 'plays')
        part = {'key': plays['key'] + '-step', 'parent': plays['key'], 'name': 'A step', 'about': 'One step of it.'}
        bugs['TREE-TEST-ENTRY-72']['feature'] = part['key']
        self.refused(lambda d: d['children'].append(dict(part)), 'its state rolled up from its links is open', bugs)
        bugs['TREE-TEST-ENTRY-72']['state'] = 'fixed'                  # a fixed entry does not hold the row back
        doc = copy.deepcopy(self.doc)
        doc['children'].append(dict(part))
        # a part of a feature that plays has its record begun at its parent's stage (ROADMAP-AUTO-SYNC-73: a feature
        # plays only while every part of it is seen in play)
        moves = C.load_moves()
        if moves['moves']:
            self.assertTrue(any(plays['key'] in p and 'is not seen in play' in p
                                for p in C.problems(doc, bugs, moves=moves)))
            recs, bad = C.plan_move(doc, moves, bugs, part['key'], 'plays', {'by': 'developer', 'commit': 'abc1234'},
                                    'One step of it.', start='plays')
            self.assertEqual(bad, [])
            moves['moves'] += recs
        self.assertEqual([p for p in C.problems(doc, bugs, moves=moves) if plays['key'] in p], [])

    def test_a_counted_row_reads_partial_while_an_open_fault_names_it(self):
        """A row the progress tracker counts (a land's open land or rooms) is computed: an open register entry that names
        it (or a part of it) in its feature field makes it partial, with the entry in its bugs and one line in its
        missing; closed again, the row is what the tracker alone gives; every other row is unchanged."""
        base = C.tracker_records(self.bugs, self.doc)
        row = next((k for k, r in base.items() if r['source']['tracker'] == 'progress' and r['state'] == 'plays'
                    and not C.open_by_row(self.bugs, self.doc).get(k)), None)
        if row is None:
            self.skipTest('no counted row plays today')
        bugs = copy.deepcopy(self.bugs)
        bugs['ROW-TEST-ENTRY-72'] = {'id': 'ROW-TEST-ENTRY-72', 'state': 'open', 'feature': row}
        got = C.tracker_records(bugs, self.doc)
        self.assertEqual(got[row]['state'], 'partial')
        self.assertEqual(got[row]['bugs'], ['ROW-TEST-ENTRY-72'])
        self.assertEqual(got[row]['missing'], '1 open fault found in play (ROW-TEST-ENTRY-72).')
        self.assertEqual({k: v for k, v in got.items() if k != row}, {k: v for k, v in base.items() if k != row})
        # the data measured with it passes the check: no "plays while open", the ids of missing are in its bugs, and
        # the measure records the row's move back with the entry that holds it (ROADMAP-AUTO-SYNC-73)
        doc = copy.deepcopy(self.doc)
        rec = next(f for f in doc['features'] if f['key'] == row)
        rec.update({k: got[row][k] for k in ('state', 'missing', 'bugs')})
        moves = C.load_moves()
        if moves['moves']:
            self.assertTrue(any(row in p and 'records the move back' in p for p in C.problems(doc, bugs, moves=moves)))
            self.assertEqual(C.auto_moves(doc, moves, bugs), (1, []))
        self.assertEqual([p for p in C.problems(doc, bugs, moves=moves) if row in p], [])
        # the stored row still saying plays is refused, twice over
        found = C.problems(copy.deepcopy(self.doc), bugs)
        self.assertTrue(any(row in p and 'not what its tracker gives' in p for p in found), found[:5])
        self.assertTrue(any(row in p and 'rolled up from its links is open' in p for p in found), found[:5])
        # closed (or no longer open): the row plays again, byte for byte what the tracker gives
        for state in ('fixed', 'closed'):
            bugs['ROW-TEST-ENTRY-72']['state'] = state
            self.assertEqual(C.tracker_records(bugs, self.doc), base)
        # an entry on a part of the row counts on the row
        doc = copy.deepcopy(self.doc)
        doc['children'].append({'key': row + '-step', 'parent': row, 'name': 'A step', 'about': 'One step of it.'})
        bugs['ROW-TEST-ENTRY-72'].update(state='open', feature=row + '-step')
        self.assertEqual(C.tracker_records(bugs, doc)[row]['state'], 'partial')
        self.assertEqual(C.tracker_records(bugs, None)[row], base[row])     # without the tree only the row's own key

    def test_a_move_back_needs_no_measure_first(self):
        """ROADMAP-MOVE-MEASURE-LOOP-73: a fault filed on a game parity row that plays, and another filed on a second
        row, left each command waiting for the other: measure refused while the first row played with an open fault, and
        the move of that row back refused while the second row's entries were not measured. A move draws the rows again
        from the trackers first, as the measure does, and then passes the check."""
        moves0 = C.load_moves()
        gf0 = json.loads(C.GAME_FEATURES.read_text(encoding='utf-8'))
        rows = [f for f in self.doc['features'] if f['source']['tracker'] == 'game-features']
        plays = next((f for f in rows if f['state'] == 'plays' and not C.linked_open(self.doc, self.bugs, f['key'])),
                     None)
        other = next((f for f in rows if plays and f['key'] != plays['key'] and f['state'] != 'plays'
                      and plays['key'] not in C.parts_below(self.doc, f['key'])), None)
        if not (plays and other and moves0['moves']):
            self.skipTest('no game parity row plays today, or no move is recorded yet')
        bugs = copy.deepcopy(self.bugs)
        bugs['MOVE-TEST-HOLD-73'] = {'id': 'MOVE-TEST-HOLD-73', 'state': 'open', 'feature': plays['key']}
        bugs['MOVE-TEST-OTHER-73'] = {'id': 'MOVE-TEST-OTHER-73', 'state': 'open', 'feature': other['key']}
        ev = {'by': 'developer', 'commit': 'abc1234', 'entry': 'MOVE-TEST-HOLD-73'}
        ours = (plays['key'], other['key'], 'MOVE-TEST')

        def mine(found):
            return [p for p in found if any(k in p for k in ours)]

        def move(doc, moves, gf):
            recs, bad = C.plan_move(doc, moves, bugs, plays['key'], 'seen', ev, 'An open fault holds it back.')
            self.assertEqual(bad, [])
            moves['moves'] += recs
            self.assertEqual(C.apply_move(doc, moves, gf, plays['key'], 'seen', 'One thing does not work yet.'), [])
            C.rebind_texts(moves, plays['key'], 'seen', hold=True)

        with mock.patch.object(C, 'register', return_value=bugs):
            # the measure refuses: the row plays with an open fault linked
            doc = copy.deepcopy(self.doc)
            doc['features'] = C.in_order(doc, C.redrawn(doc, bugs))
            self.assertTrue(any(plays['key'] in p and 'rolled up from its links is open' in p
                                for p in C.problems(doc, bugs, moves=copy.deepcopy(moves0))))
            # the move as it was (no measure first): refused by the other row's entry, not yet measured
            doc, moves, gf = copy.deepcopy(self.doc), copy.deepcopy(moves0), copy.deepcopy(gf0)
            move(doc, moves, gf)
            self.assertTrue(any(other['key'] in p and 'not what its tracker gives' in p
                                for p in C.problems(doc, bugs, moves=moves, gf=gf)))
            # the move now: the rows drawn again first, then nothing of either row or entry is refused
            doc, moves, gf = copy.deepcopy(self.doc), copy.deepcopy(moves0), copy.deepcopy(gf0)
            self.assertEqual(C.remeasured(doc, moves, bugs), [])
            move(doc, moves, gf)
            self.assertEqual(mine(C.problems(doc, bugs, moves=moves, gf=gf)), [])
            self.assertEqual(next(g for g in gf['features'] if g['id'] == plays['source']['ref'])['state'], 'partial')

    def test_a_counted_rows_fault_line_names_six_and_counts_the_rest(self):
        ids = ['ROW-TEST-%d-72' % n for n in range(1, 9)]
        self.assertEqual(C.faults_line(ids), '8 open faults found in play (ROW-TEST-1-72, ROW-TEST-2-72, ROW-TEST-3-72, '
                                             'ROW-TEST-4-72, ROW-TEST-5-72, ROW-TEST-6-72 and 2 more)')
        bugs = {'A-1': {'state': 'open', 'feature': 'x'}, 'B-1': {'state': 'fixed', 'feature': 'x'},
                'C-1': {'state': 'open'}}
        self.assertEqual(C.open_by_row(bugs), {'x': ['A-1']})

    def test_the_first_line_keeps_every_space_in_the_game_while_a_fault_holds_a_land_row(self):
        """ROADMAP-HEADLINE-SPACES-DROPPED-ON-FAULT-72: the first line's lead (every space of the three masters is in
        the game) comes from the counted spaces, never from the rows' states: an open fault that holds a land row at
        partial leaves the lead in place; a land row short of its total takes it away."""
        doc = copy.deepcopy(self.doc)
        lands = [f for f in doc['features'] if f['source']['tracker'] == 'progress']
        self.assertTrue(lands)
        for f in lands:
            f.update(state='plays', bugs=[], measured={'ready': 10, 'total': 10})
        lead = 'every one of the %s places of Vvardenfell, Mournhold and Solstheim' % (
            '{:,}'.format(10 * len(lands)))
        self.assertIn(lead, C.headline(doc))
        lands[0].update(state='partial', bugs=['ROW-TEST-ENTRY-72'])        # an open fault found in play holds it back
        self.assertIn(lead, C.headline(doc))
        lands[0].update(measured={'ready': 9, 'total': 10})                 # one space not in the game
        self.assertNotIn('places of Vvardenfell', C.headline(doc))

    def test_the_player_summary_names_what_is_in_the_game(self):
        """The maintainer, 13 December 2026: the road's first lines told a player nothing ("117 features in five
        areas", "18 quests" meaning 18 quest lines). The first line says what the rows are in the game's words, the
        summary under it names every row by where it stands, and the method text comes after the tables."""
        head = C.headline(self.doc)
        for word in ('features', 'five areas', 'Features'):
            self.assertNotIn(word, head)
        quests = sum(1 for f in self.doc['features'] if f['area'] == 'quests')
        if quests:
            self.assertIn('the %d quest lines' % quests, head)
        summary = '\n'.join(C.plain_lists(self.doc))
        for f in self.doc['features']:
            self.assertIn(f['name'], summary)
        block = C.block_complete(self.doc, {})
        self.assertLess(block.index(head), block.index('### How this road is kept'))
        first_table = next(n for n, l in enumerate(block) if l.startswith('### ') and l != '### How this road is kept')
        self.assertLess(first_table, block.index('### How this road is kept'))

    def test_the_roadmap_shows_the_parts_and_the_tree_command_lists_them(self):
        road = C.ROADMAP.read_text(encoding='utf-8')
        names = {c['key']: c['name'] for c in C.children(self.doc)}
        self.assertIn('| Part | Part of | What it covers |', road)
        at = [road.index('| %s |' % names[k]) for k in ('quest-main-ending',) + self.ENDING]
        self.assertEqual(at, sorted(at))                   # the parent first, its steps in the data's order
        lines = C.tree_lines(self.doc)
        top = lines.index(next(x for x in lines if x.startswith('  quest-main  ')))
        self.assertTrue(lines[top + 1].startswith('    quest-main-ending  '))
        self.assertTrue(all(lines[top + 2 + n].startswith('      %s  ' % k) for n, k in enumerate(self.ENDING)))
        with mock.patch('sys.stdout', new_callable=io.StringIO) as said:
            self.assertEqual(C.main(['areas']), 0)
        self.assertIn('quest-main-ending-heart\tpart of quest-main-ending\t', said.getvalue())

    def test_a_parts_work_counts_on_its_feature(self):
        per = {k: C.zero() for k in C.row_keys(self.doc)}
        per['quest-main-ending-heart']['P0'] = 2
        per['quest-main-ending']['P1'] = 1
        per['quest-main']['P0'] = 1
        out = C.roll_up(self.doc, per)
        self.assertEqual(out['quest-main'], {'P0': 3, 'P1': 1, 'P2': 0, 'P3': 0})
        self.assertEqual(out['quest-main-ending-heart']['P0'], 2)        # the part keeps its own count
        self.assertEqual(per['quest-main']['P0'], 1)                     # the counts given are not changed

    def test_add_takes_parts_and_replaces_them_by_key(self):
        part = {'key': 'quest-main-ending-heart', 'parent': 'quest-main-ending', 'name': 'The Heart',
                'about': 'The Heart breaks after its hits.'}
        doc = copy.deepcopy(self.doc)
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'parts.json'
            src.write_text(json.dumps({'children': [part]}), encoding='utf-8')
            with mock.patch.object(C, 'load', return_value=doc), mock.patch.object(C, 'save') as save, \
                    mock.patch('sys.stdout', new_callable=io.StringIO) as said:
                rc = C.main(['add', '--from', str(src)])
        self.assertEqual(rc, 0, said.getvalue())
        saved = save.call_args[0][0]
        heart = [c for c in saved['children'] if c['key'] == 'quest-main-ending-heart']
        self.assertEqual(heart, [part])
        self.assertEqual(len(saved['children']), len(self.doc['children']))
        self.assertIn('1 parts added or replaced', said.getvalue())


if __name__ == '__main__':
    unittest.main()
