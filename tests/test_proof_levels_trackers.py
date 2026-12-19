# SPDX-License-Identifier: GPL-3.0-only
"""The proof levels in the trackers (PROOF-LEVELS-AUTO-TRIES-75): the road to a feature-complete game
(tools/complete_game.py), the game parity tracker (tools/game_features.py) and the bug register (tools/bug_register.py)
read the proof in play of the macro library (tools/macro_library.py: 0 not seen in play, 1 seen in play by an automated
run, 2 confirmed by a reviewer, 3 approved by the maintainer).

- complete_game: a row's level is the lowest of its checks' levels; a move to seen in play is refused below level 1 and
  names the checks with no played PASS; a row already at seen or beyond with level 0 is never moved back, it is named as
  a check warning; the roadmap's tables show each row's level.
- game_features: each row shows the lowest level of the claims on it (by the claim's row, a part's claim with its row),
  "no macro yet" when no claim names it; a reader, the data is not written.
- bug_register: a "confirmed in play" step is refused while a claim naming the entry is at level 0; with no claim naming
  it the step is recorded as before, with a note; the maintainer's stage is unchanged.
"""
import copy
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'tests'))
import bug_register  # noqa: E402
import complete_game as C  # noqa: E402
import game_features as F  # noqa: E402
import macro_library as ml  # noqa: E402
from test_macro_tries import Lab, SIDE  # noqa: E402

NOTES = 'docs/releases/notes/RELEASE-v0.0.74.md#company'


class CompleteGameTests(unittest.TestCase):
    def setUp(self):
        self.doc = C.load()
        self.moves = C.load_moves()
        self.bugs = C.register()

    def below_seen(self):
        """A feature whose stage is below seen in play, and the evidence that would move it there."""
        st = C.stages(self.doc, self.moves)
        row = next(f['key'] for f in self.doc['features'] if st[f['key']][0] in ('missing', 'built', 'tested'))
        ev = {'by': 'developer', 'commit': 'abc1234', 'gate': 1, 'test': 'tests/test_complete_game.py',
              'gallery': 'G-0001'}
        return row, ev

    def plan(self, row, ev, proofs):
        return C.plan_move(copy.deepcopy(self.doc), copy.deepcopy(self.moves), self.bugs, row, 'seen', ev,
                           'Seen in play in a recorded run.', proofs=proofs)

    def test_a_move_to_seen_needs_level_one(self):
        row, ev = self.below_seen()
        recs, bad = self.plan(row, ev, {})
        self.assertIsNone(recs)
        self.assertTrue(any('no check of the macro library names %s yet' % row in b for b in bad), bad)
        recs, bad = self.plan(row, ev, {row: (0, [('mechanics/a/one', 0, 'WRITTEN'), ('mechanics/a/two', 1, 'PASSED'),
                                                  ('claim no-entry', 0, 'MISSING')])})
        self.assertIsNone(recs)
        self.assertEqual(len(bad), 1, bad)
        self.assertIn('the proof in play of %s is level 0, not seen in play (the lowest of its 3 checks); no played PASS '
                      'yet: mechanics/a/one, claim no-entry' % row, bad[0])
        self.assertNotIn('mechanics/a/two', bad[0])
        recs, bad = self.plan(row, ev, {row: (1, [('mechanics/a/one', 1, 'PASSED'), ('mechanics/a/two', 2, 'PASSED')])})
        self.assertEqual(bad, [])
        self.assertEqual(recs[-1]['to'], 'seen')
        # the gallery is still needed beside the level
        recs, bad = self.plan(row, dict(ev, gallery=None), {row: (2, [('mechanics/a/one', 2, 'PASSED')])})
        self.assertTrue(any('to seen: the gallery entry' in b for b in bad), bad)

    def test_a_move_back_needs_no_level(self):
        st = C.stages(self.doc, self.moves)
        bugs = self.bugs
        row = next((f['key'] for f in self.doc['features'] if st[f['key']][0] == 'plays'
                    and C.linked_open(self.doc, bugs, f['key'])), None)
        if row is None:
            # No playing feature has an open entry linked today (the confirmed entries were closed on 2026-12-18): the
            # case is made here, one open entry linked to the first playing row, never skipped (an unexpected skip
            # fails the gate's suite).
            row = next((f['key'] for f in self.doc['features'] if st[f['key']][0] == 'plays'), None)
            self.assertIsNotNone(row, 'no feature plays today')
            bugs = copy.deepcopy(self.bugs)
            bugs['TEST-OPEN-FAULT-LINKED-75'] = {'id': 'TEST-OPEN-FAULT-LINKED-75', 'state': sorted(C.OPEN_BUG)[0],
                                                 'feature': row, 'title': 'An open fault made by the test'}
        entry = C.linked_open(self.doc, bugs, row)[0]
        recs, bad = C.plan_move(copy.deepcopy(self.doc), copy.deepcopy(self.moves), bugs, row, 'seen',
                                {'by': 'developer', 'commit': 'abc1234', 'entry': entry}, 'An open fault.', proofs={})
        self.assertEqual(bad, [])
        self.assertEqual(recs[0]['kind'], 'regression')

    def test_rows_seen_before_the_levels_are_warned_never_moved(self):
        st = C.stages(self.doc, self.moves)
        seen = sorted(k for k, (s, _) in st.items() if s in ('seen', 'plays'))
        if not seen:
            self.skipTest('no row stands at seen in play or beyond today')
        warned = C.proof_warnings(self.doc, self.moves, {})
        self.assertEqual(len(warned), len(seen))
        for w in warned:
            self.assertIn('seen by an older move, no proof level yet', w)
        proofs = {seen[0]: (1, [('mechanics/a/one', 1, 'PASSED')])}
        warned = C.proof_warnings(self.doc, self.moves, proofs)
        self.assertEqual(len(warned), len(seen) - 1)
        self.assertFalse(any(w.startswith(seen[0] + ' (') for w in warned))
        # level 0 with checks names the checks with no played PASS
        warned = C.proof_warnings(self.doc, self.moves, {seen[0]: (0, [('mechanics/a/one', 0, 'WRITTEN')])})
        self.assertTrue(any(w.startswith(seen[0] + ' (') and 'no played PASS: mechanics/a/one' in w for w in warned))
        # nothing is moved by it: the stages stand as they were
        self.assertEqual(C.stages(self.doc, self.moves), st)

    def test_the_check_prints_the_warnings_and_passes(self):
        with mock.patch.object(C, 'problems', return_value=[]), \
                mock.patch.object(C, 'page_problems', return_value=[]), \
                mock.patch.object(C, 'proof_warnings', return_value=['row-a (seen in play since v0.0.70): seen by an '
                                                                     'older move, no proof level yet (no check names '
                                                                     'it)']), \
                mock.patch('sys.stdout', new_callable=io.StringIO) as said:
            rc = C.main(['check'])
        self.assertEqual(rc, 0)
        out = said.getvalue()
        self.assertIn('complete game: warning: row-a (seen in play since v0.0.70): seen by an older move, no proof '
                      'level yet', out)
        self.assertIn('complete game: 1 row at seen in play or beyond with no proof level yet', out)
        self.assertIn('complete game ok:', out)

    def test_the_rows_level_is_the_lowest_of_its_checks(self):
        C._PROOFS.pop(str(ROOT), None)
        proofs = C.row_proofs(ROOT)
        items = ml.row_checks(ml.Library(ROOT))
        self.assertEqual(set(proofs), {it['row'] for it in items})
        for it in items:
            want = min(c['level']['level'] for c in it['checks'])
            self.assertEqual(proofs[it['row']][0], want, it['row'])
            self.assertEqual(len(proofs[it['row']][1]), len(it['checks']))

    def test_the_roadmap_tables_show_the_level(self):
        self.assertEqual(C.proof_cell('no-such-row', {}), 'no check yet')
        self.assertEqual(C.proof_cell('x', {'x': (1, [('a', 1, 'PASSED'), ('b', 2, 'PASSED')])}),
                         '1, seen in play by an automated run (2 checks)')
        self.assertEqual(C.proof_cell('x', {'x': (0, [('a', 0, 'WRITTEN')])}), '0, not seen in play (1 check)')
        a = self.doc['areas'][0]
        feats = self.doc['features']
        row = next(f['key'] for f in feats if f['area'] == a['key'])
        lines = C.area_table(self.doc, a, feats, C.stages(self.doc, self.moves), set(), self.bugs,
                             {row: (3, [('a', 3, 'PASSED')])})
        self.assertIn('| What it is | Where it stands | Proof in play | Whose rules | What is missing | Open tasks |', lines)
        self.assertTrue(any('| 3, approved by the maintainer (1 check) |' in ln for ln in lines))
        road = C.ROADMAP.read_text(encoding='utf-8')
        self.assertIn('| What it is | Where it stands | Proof in play | Whose rules | What is missing | Open tasks |', road)


class GameFeaturesTests(unittest.TestCase):
    def test_a_rows_level_is_the_lowest_of_its_claims(self):
        self.assertEqual(F.proof_cell('x', {}), 'no macro yet')
        levels = {'x': [('c1', {'level': 2, 'entry': 'mechanics/a/one'}), ('c2', {'level': 1, 'entry': 'mechanics/b'})],
                  'y': [('c3', {'level': 1, 'entry': 'mechanics/a/one'}), ('c4', {'level': 0, 'entry': None})]}
        self.assertEqual(F.proof_cell('x', levels), '1, seen in play by an automated run (2 claims)')
        self.assertEqual(F.proof_cell('y', levels), '0, not seen in play (2 claims, 1 with no macro yet)')

    def test_the_claims_are_read_by_their_row_and_a_parts_with_its_row(self):
        levels = F.claim_levels(ROOT)
        lib = ml.Library(ROOT)
        claims = [c for c in lib.claims()['claims'] if isinstance(c.get('row'), str)]
        road = json.loads((ROOT / 'docs' / 'complete-game.json').read_text(encoding='utf-8'))
        parent = {c['key']: c['parent'] for c in road.get('children') or []}
        self.assertEqual(sum(len(v) for v in levels.values()), len(claims))
        for c in claims:
            k = c['row']
            while k in parent:
                k = parent[k]
            got = dict(levels[k])[c['id']]
            self.assertEqual(got['level'], ml.proof_level(lib, c)['level'], c['id'])
        on_parts = [c for c in claims if c['row'] in parent]
        for c in on_parts:
            self.assertNotIn(c['row'], levels)

    def test_the_page_shows_the_level_beside_each_row(self):
        doc = F.load()
        first = doc['features'][0]['id']
        page = F.render(doc, {first: [('c1', {'level': 1, 'entry': 'mechanics/a/one'})]})
        self.assertIn('| System | State | Proof in play | What |', page)
        row = next(ln for ln in page.splitlines() if ln.startswith('| %s | ' % doc['features'][0]['name']))
        self.assertIn('| 1, seen in play by an automated run (1 claim) |', row)
        other = next(ln for ln in page.splitlines() if ln.startswith('| %s | ' % doc['features'][1]['name']))
        self.assertIn('| no macro yet |', other)
        self.assertEqual(F.load(), doc)                 # a reader: the data is not changed
        self.assertIn('| System | State | Proof in play | What |', F.OUT.read_text(encoding='utf-8'))


class BugRegisterTests(unittest.TestCase):
    def setUp(self):
        self.lab = Lab(self)
        (self.lab.base / 'claims.json').write_text(json.dumps({'schema': 'claims 1', 'claims': [
            {'id': 'ring-returned', 'source': NOTES, 'what': 'Fargoth takes his ring back and thanks the player',
             'row': 'quest-side-vvardenfell', 'register': ['RING-NOT-TAKEN-75'], 'todo': [], 'macro': SIDE,
             'proof': []},
            {'id': 'follower-door', 'source': NOTES, 'what': 'A follower goes through a load door with the player',
             'row': 'followers', 'register': ['FOLLOWER-DOOR-75'], 'todo': [], 'macro': None, 'proof': [],
             'why': 'no entry yet: one that walks a follower through a door is to be written'}]}), encoding='utf-8')

    def test_confirmed_in_play_needs_a_played_pass_of_the_claim(self):
        refusal, note = bug_register.play_proof('RING-NOT-TAKEN-75', self.lab.lib())
        self.assertIsNone(note)
        self.assertIn('RING-NOT-TAKEN-75: "confirmed in play" refused: the claim naming it is at proof level 0, not seen '
                      'in play: ring-returned (%s: level 0)' % SIDE, refusal)
        ml.record_try(self.lab.lib(), SIDE, self.lab.explore_run(), 'v0.0.74-dev5', 'de10711')
        refusal, note = bug_register.play_proof('RING-NOT-TAKEN-75', self.lab.lib())
        self.assertIsNone(refusal)
        self.assertEqual(note, 'proof in play of RING-NOT-TAKEN-75: level 1, seen in play by an automated run: '
                               'ring-returned (%s: level 1)' % SIDE)
        # a claim with no entry is level 0
        refusal, _ = bug_register.play_proof('FOLLOWER-DOOR-75', self.lab.lib())
        self.assertIn('follower-door (no entry yet: level 0)', refusal)

    def test_an_entry_no_claim_names_is_confirmed_with_a_note(self):
        refusal, note = bug_register.play_proof('NO-CLAIM-NAMES-IT-75', self.lab.lib())
        self.assertIsNone(refusal)
        self.assertIn('no claim of tests/macros/claims.json names NO-CLAIM-NAMES-IT-75', note)

    def test_the_step_command_refuses_and_writes_nothing(self):
        bid = bug_register.load()[0]['id']
        refused = '%s: "confirmed in play" refused: a test refusal' % bid
        with mock.patch.object(bug_register, 'play_proof', return_value=(refused, None)) as proof, \
                mock.patch.object(bug_register, 'save') as save, \
                mock.patch.object(bug_register, 'write_file') as write:
            with self.assertRaises(SystemExit) as stop:
                bug_register.main(['step', bid, '--stage', 'confirmed in play', '--who', 'an end-of-quest session',
                                   '--where', 'v0.0.75-dev2 (ea624e6)', '--when', '2026-12-18', '--how', 'a session',
                                   '--why', 'the fault was not seen'])
        self.assertEqual(str(stop.exception), refused)
        proof.assert_called_once_with(bid)
        save.assert_not_called()
        write.assert_not_called()

    def test_the_other_confirmed_stages_are_unchanged(self):
        source = (ROOT / 'tools' / 'bug_register.py').read_text(encoding='utf-8')
        self.assertIn("if args.stage == PROOF_STAGE:", source)
        self.assertEqual(bug_register.PROOF_STAGE, 'confirmed in play')
        self.assertIn('confirmed by the maintainer', bug_register.STAGES)
        self.assertNotEqual(bug_register.PROOF_STAGE, 'confirmed by the maintainer')
        self.assertEqual(bug_register.PROOF_LEVEL_NAMES, ml.PROOF_LEVELS)
        self.assertEqual(C.PROOF_LEVEL_NAMES, ml.PROOF_LEVELS)
        self.assertEqual(F.PROOF_LEVEL_NAMES, ml.PROOF_LEVELS)


if __name__ == '__main__':
    unittest.main()
