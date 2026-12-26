# SPDX-License-Identifier: GPL-3.0-only
"""The tries ledger of the macro library (tools/macro_library.py try, untried and the quest pages; tests/macros/README.md
"Tries and outcomes"; QUEST-TRIES-LEDGER-74).

The run folders here are made the way tools/engine_smoke.py leaves them (script.txt with its run-by-name head,
logs/console.log, logs/steps.log, SESSION-REPORT.json, shots/), their lines in the forms of the game's script executor
(engine/aga/src/aw_exec.c), dbg interact (aw_interact.c) and the autodialogue (aw_autodial_rules.c), the names and
numbers made up: a quest entry's run that stops at a refused guided step after the speaker was reached (a FAILED try
with its rung, on the quest ladder's own verdict), a run that asks the topics, lists a conversation's Choice rows and
takes one of them (a PASS whose listing leaves a row not tried), and a run that takes that row and fails on it. Each is
read into its ledger row; the rows are checked, rendered into the quest pages, and the rows not tried are listed. A
typed or edited row is refused, and so is a last-pass row the ledger did not write.
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import macro_library as ml  # noqa: E402

QUEST = 'quests/main/opening_seyda_to_caius'      # a quest the quest ladder knows (tools/quest_ladder.py QUESTS)
AT = QUEST + '.awdbg'
SIDE = 'quests/side/fargoth_ring'
SEYDA = ('map seyda, Exterior, cell -2,-9 (Bitter Coast Region / Seyda Neen), local 149 111 62, '
         'global -10666 -71235 251, facing NE 044 P:23')
NEAR_NPC = ('map seyda, Exterior, cell -2,-9 (Bitter Coast Region / Seyda Neen), local 229 89 54, '
            'global -10346 -71322 219, facing E 105 P:7')
CAIUS = 'map bmcaius, Interior, cell "Balmora, Caius Cosades\' House", local 40 -57 34, facing W 281 P:8'
REFUSED = 'Autodialogue: REFUSED: :: expected topic:NAME, link:NAME, choice:N or goodbye'
BUILD3 = '2026_12_15_v0.0.74-dev3_full-v0.0.74-dev3_d3b490c'
BUILD5 = '2026_12_15_v0.0.74-dev5_full-v0.0.74-dev5_de10711'


def head(**rows):
    base = {'what': 'A test entry of the tries ledger, nothing more', 'feature': 'tooling', 'register': 'none',
            'kind': 'full-gameplay', 'level': 'A', 'shortcuts': 'none', 'start': 'in-play', 'place': 'anywhere',
            'expect': 'in-play', 'budget': '60', 'last_pass': 'unrecorded'}
    base.update(rows)
    return ['#% macro 1'] + ['#%% %s: %s' % (k.replace('_', '-'), v) for k, v in base.items()] + ['#% end']


def opening_console():
    """A run of the quest entry: the start, nine road legs, Caius reached and the dialogue opened, then the guided
    step refused and the wait for its end timed out (the ladder: rung 3, stage report)."""
    lines, n = ['dbgscript %s started: 64 steps from %s' % (AT, AT)], [0]

    def step(text, line, state='completed', secs=0.0, detail='', batch='dbgs1-1'):
        n[0] += 1
        return 'batch %s step %d/64 %s in %.3f s: %s%s at %s:%d' % (batch, n[0], state, secs, text,
                                                                   ' (%s)' % detail if detail else '', AT, line)
    lines += [step('echo ladder start: the preset character with the package', 40), 'Created Hors: a preset character',
              step('dbg aw hors', 41), step('waitfor loaded timeout 60', 42, secs=4, detail='map seyda, in play'),
              step('assert journal A1_1_FindSpymaster = 1', 43, detail='journal A1_1_FindSpymaster: stage 1'),
              step('assert item bk_a1_1_caiuspackage = 1', 44, detail='item bk_a1_1_caiuspackage: 1 carried')]
    # the stage armdagger the opening plays before the road since v0.0.76 (quests/main/seg_arm_dagger,
    # DBG-FIGHT-FISTS-WEAPON-CARRIED-76): the census office's dagger put on with the window's own keys and readied
    lines += [step('echo ladder armdagger: the census office\'s dagger put on with the inventory window\'s own keys and '
                   'readied', 45),
              step('dbg logtofile r1-armdagger', 46),
              step('assert item "chargen dagger" >= 1', 47, detail='item chargen dagger: 1 carried'),
              step('dbg inventory equip "chargen dagger"', 48),
              'inventory: equip: done: 1 chargen dagger ("Chargen Dagger") with the inventory window\'s own keys (row 2 '
              'of 3, All; i, use, Esc), worn 0 -> 1; the window said "Chargen Dagger"; the inventory window closed',
              step('waitfor line "inventory: equip: done: 1 chargen dagger " timeout 10', 49, secs=2),
              step('dbg ready weapon', 50),
              'dbg ready: weapon: OK (chargen dagger)',
              step('waitfor line "weapon: OK" timeout 30', 51, secs=1),
              step('assert health > 0', 52, detail='health 40')]
    for leg in range(1, 10):
        lines += [step('echo ladder road: leg %d of 9' % leg, 50 + leg * 3),
                  'goto: done: reached: waypoint %d; at %s; full gameplay; route grid' % (leg, SEYDA),
                  step('waitfor line "goto: done" timeout 300', 51 + leg * 3, secs=9, detail='map seyda, in play')]
    lines += [step('waitfor map bmcaius timeout 300', 142, secs=1, detail='map bmcaius, in play', batch='dbgs1-2'),
              step('echo ladder report: Caius Cosades in his house', 143, batch='dbgs1-2'),
              step('waitfor alive "caius cosades" timeout 30', 144, detail='caius cosades: alive', batch='dbgs1-2'),
              step('assert map bmcaius', 145, detail='map bmcaius, in play', batch='dbgs1-2'),
              'interact: start: person caius cosades, reference 67647, base game, map bmcaius (Interior)',
              step('dbg interact ref 67647 auto path', 148, batch='dbgs1-2'),
              'interact: done: dialogue opened: caius cosades (with Caius Cosades, reference 67647, disposition 50, '
              'was 50); at %s; full gameplay; route straight' % CAIUS,
              step('waitfor line "interact: done" timeout 300', 149, secs=1, detail='screen dialogue', batch='dbgs1-2'),
              REFUSED,
              step('dbg autodialogue guided topic:report_to_caius_cosades', 151, batch='dbgs1-2'),
              step('waitfor line "Autodialogue: done" timeout 120', 152, state='timed-out', secs=120,
                   detail='not true after 120.000 s (timeout 120.000 s): screen dialogue, not in play', batch='dbgs1-2'),
              'batch dbgs1-2 step %d/64 not-run: waitfor line "Autodialogue: done: OK" timeout 1' % (n[0] + 1),
              'batch dbgs1-2 done: timed-out (49 completed, 0 failed, 1 timed-out, 0 hang, 0 cancelled, 14 not-run) '
              'in 156.399 s',
              'dbgscript %s done: timed-out (%d of 64 steps ended, 15 not completed) in 234.294 s' % (AT, n[0])]
    return lines


def explore_console():
    """A run of harness batches: the topics asked until a Choice, its rows listed (explore, then branch), the second
    row taken, the conversation closed; each report repeats the run before it."""
    return [
        'batch adexplore step 1/2 completed in 0.000 s: dbg autodialogue id fargoth explore',
        'Autodialogue: talking to fargoth (dbg interact)',
        'interact: done: dialogue opened: fargoth (with Fargoth, reference 128964, disposition 50, was 50); at %s; '
        'full gameplay; route straight' % NEAR_NPC,
        'Autodialogue: conversation open (Fargoth), generation 1',
        'Autodialogue: explore, 3 topic rows shown',
        'Autodialogue step 1/3 topic:latest rumors: "latest rumors" at 202 69 104 8, generation 1: pointer 1 1 to 2 2',
        'Autodialogue step 1/3 topic:latest rumors: OK: topic "latest rumors", INFO entry 14527, generation 2',
        'Autodialogue step 2/3 topic:ring: "ring" at 202 101 104 8, generation 2: pointer 2 2 to 3 3',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: MS_FargothRing, index 10)',
        'Autodialogue step 2/3 topic:ring: OK: topic "ring", INFO entry 22579, generation 3',
        'Autodialogue choice: choice:1 "No." at 18 168 100 8',
        'Autodialogue choice: choice:2 "Yes." at 18 176 120 8',
        'Autodialogue: done: OK (explore: 2 of 3 topics, stopped at a Choice of 2 rows, Fargoth)',
        'batch adexplore step 2/2 completed in 3.363 s: waitfor line "Autodialogue: done" timeout 240 (screen dialogue)',
        'Autodialogue report: explore with Fargoth, 2 of 3 steps',
        'Autodialogue report 1 topic:latest rumors: OK at 254 73: topic "latest rumors", INFO entry 14527',
        'Autodialogue report 2 topic:ring: OK at 254 105: topic "ring", INFO entry 22579',
        'Autodialogue: done: OK (explore: 2 of 3 topics, stopped at a Choice of 2 rows, Fargoth)',
        'Autodialogue: branch',
        'batch adbranch step 1/2 completed in 0.000 s: dbg autodialogue branch',
        'Autodialogue: conversation open (Fargoth), generation 1',
        'Autodialogue branch: choice:1 "No." at 18 168 100 8',
        'Autodialogue branch: choice:2 "Yes." at 18 176 120 8',
        'Autodialogue: done: OK (branch: 2 Choice rows, each its own run from the same save, Fargoth)',
        'batch adbranch step 2/2 completed in 0.000 s: waitfor line "Autodialogue: done" timeout 90 (screen dialogue)',
        'Autodialogue: guided, 2 steps: choice:2 button:goodbye',
        'batch adclose step 1/3 completed in 0.000 s: dbg autodialogue guided choice:2 goodbye',
        'Autodialogue: conversation open (Fargoth), generation 1',
        'Autodialogue step 1/2 choice:2: "Yes." at 18 176 120 8, generation 1: pointer 3 3 to 4 4',
        'Event: Journal updated (id: MS_FargothRing, index 100)',
        'Autodialogue step 1/2 choice:2: OK: topic "ring", INFO entry 22578, generation 2',
        'Autodialogue step 2/2 button:goodbye: "Goodbye" at 202 179 104 8, generation 2: pointer 4 4 to 5 5',
        'Autodialogue step 2/2 button:goodbye: OK: the conversation closed',
        'Autodialogue: done: OK (2 steps, Fargoth)',
        'batch adclose step 2/3 completed in 0.525 s: waitfor line "Autodialogue: done" timeout 180 (screen game)',
        'batch adclose step 3/3 completed in 0.000 s: waitfor journal MS_FargothRing = 100 timeout 10 (stage 100)',
        'Autodialogue report: guided with Fargoth, 2 of 2 steps',
        'Autodialogue report 1 choice:2: OK at 78 180: topic "ring", INFO entry 22578',
        'Autodialogue: done: OK (2 steps, Fargoth)']


def other_row_console():
    """A run that takes the first row from the start of the conversation and fails on it (a wrong answer)."""
    return [
        'batch adone step 1/2 completed in 0.000 s: dbg autodialogue id fargoth guided topic:ring choice:1',
        'interact: done: dialogue opened: fargoth (with Fargoth, reference 128964, disposition 50, was 50); at %s; '
        'full gameplay; route straight' % NEAR_NPC,
        'Autodialogue: guided, 2 steps: topic:ring choice:1',
        'Autodialogue: conversation open (Fargoth), generation 1',
        'Autodialogue step 1/2 topic:ring: OK: topic "ring", INFO entry 22579, generation 2',
        'Autodialogue step 2/2 choice:1: "No." at 18 168 100 8, generation 2: pointer 3 3 to 4 4',
        'Autodialogue: done: FAILED step 2/2 choice:1: WRONG OUTCOME: answered by INFO entry 22577, expected 22576',
        'batch adone step 2/2 timed-out in 1.000 s: waitfor line "Autodialogue: done: OK" timeout 1 (not true after '
        '1.000 s (timeout 1.000 s): screen dialogue)']


class Lab:
    """A library folder and run folders of its own; the library checked against the tree's tables."""

    def __init__(self, case):
        self.dir = Path(tempfile.mkdtemp(prefix='macro-tries-'))
        case.addCleanup(shutil.rmtree, self.dir, True)
        self.base = self.dir / 'macros'
        self.add(AT, head(feature='quest-main', what='The opening up to Caius, a test copy') +
                 ['waitfor loaded timeout 10', 'echo opening'])
        self.add(SIDE + '.session', head(feature='quest-side-vvardenfell', what='A ring returned, a test copy') +
                 ['cmd echo ring'])

    def add(self, rel, lines):
        p = self.base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')

    def lib(self):
        return ml.Library(ROOT, library=self.base)

    def run(self, folder, entry, console, result, build=None, stamp=None, shots=(), clips=()):
        r = self.dir / 'runs' / folder
        (r / 'logs').mkdir(parents=True)
        (r / 'shots').mkdir()
        suffix = '.awdbg' if entry == QUEST else '.session'
        (r / 'script.txt').write_text('# tests/macros/%s%s run by name (generated by tools/macro_library.py session; '
                                      'do not edit: regenerate)\n' % (entry, suffix), encoding='utf-8')
        (r / 'logs' / 'console.log').write_text('\n'.join(console) + '\n', encoding='utf-8')
        (r / 'logs' / 'steps.log').write_text(result + '\n', encoding='utf-8')
        if build:
            (r / 'SESSION-REPORT.json').write_text(json.dumps({'image': 'build/%s/image' % build,
                                                               'stamp_end': stamp}), encoding='utf-8')
        for name in shots:
            (r / 'shots' / name).write_bytes(b'\x89PNG\r\n\x1a\n')
        for name in clips:
            (r / 'shots' / name).write_bytes(b'\x00\x00\x00\x18ftypmp42')
        return r

    def opening_run(self, folder='quest_opening'):
        return self.run(folder, QUEST, opening_console(),
                        '01:38:08 smoke RESULT FAIL script %s: dbgscript %s done: timed-out' % (QUEST, AT),
                        BUILD3, '2026-12-15 03:38 +0200 / 2026-12-15 01:38 UTC',
                        shots=('script-quests-main-opening_seyda_to_caius-fail.png', 'final.png', 'map1.png'))

    def explore_run(self, folder='autodial_explore'):
        return self.run(folder, SIDE, explore_console(), '12:23:18 smoke RESULT PASS script, 76 s', BUILD5,
                        '2026-12-15 14:23 +0200 / 2026-12-15 12:23 UTC', shots=('x0-at-fargoth.png', 'final.png'),
                        clips=('autodial-explore.mp4',))

    def other_run(self, folder='autodial_other'):
        return self.run(folder, SIDE, other_row_console(), '12:40:02 smoke RESULT FAIL script, a batch step failed',
                        BUILD5, '2026-12-15 14:40 +0200 / 2026-12-15 12:40 UTC', shots=('final.png',))

    def ledger_text(self):
        return (self.base / 'tries.json').read_text(encoding='utf-8')


class TryTests(unittest.TestCase):
    def setUp(self):
        self.lab = Lab(self)

    def test_a_failed_try_keeps_its_kind_rung_step_line_place_and_stills(self):
        report = ml.record_try(self.lab.lib(), QUEST, self.lab.opening_run(), 'v0.0.74-dev3', 'd3b490c')
        self.assertTrue(report[0].startswith('TRY 1: %s FAILED in v0.0.74-dev3 (2026-12-15, run quest_opening)'
                                             % QUEST), report)
        rows, bad = ml.ledger(self.lab.lib())
        self.assertEqual(bad, [])
        r = rows[0]
        self.assertEqual((r['entry'], r['quest'], r['feature'], r['run'], r['build'], r['date'], r['time']),
                         (QUEST, 'quest-main', 'quest-main', 'quest_opening', BUILD3, '2026-12-15', '01:38'))
        f = r['failure']
        self.assertEqual((f['kind'], f['step'], f['origin']), ('timed-out', '39/64', AT + ':152'))
        self.assertEqual(f['text'], 'waitfor line "Autodialogue: done" timeout 120')
        self.assertEqual((f['rung'], f['rung_name'], f['stage']), (3, 'dialogue window open', 'report'))
        self.assertEqual(f['call'], 'dbg autodialogue guided topic:report_to_caius_cosades (%s:151)' % AT)
        self.assertEqual(f['line'], REFUSED)
        self.assertEqual(f['still'], 'shots/script-quests-main-opening_seyda_to_caius-fail.png')
        self.assertTrue(r['ladder'].startswith('QUEST RESULT FAIL evidence step 3 dialogue window open (stage report)'))
        self.assertEqual(r['place'], CAIUS)
        self.assertEqual(r['path'], [{'speaker': 'caius cosades', 'ref': '67647', 'topic': 'report to caius cosades',
                                      'after': [], 'step': 'topic:report to caius cosades', 'label': '',
                                      'entry': None, 'result': 'REFUSED'}])
        self.assertEqual(r['stills'], ['shots/final.png', 'shots/map1.png',
                                       'shots/script-quests-main-opening_seyda_to_caius-fail.png'])
        # by their names in the run, never a path of the machine
        self.assertNotIn(str(self.lab.dir), json.dumps(r))
        # a FAILED try leaves the last-pass row as it was
        self.assertEqual(self.lab.lib().get(QUEST)['header']['last-pass'], 'unrecorded')

    def test_a_pass_keeps_its_branch_path_and_the_rows_it_listed_and_moves_the_last_pass(self):
        lab = self.lab
        report = ml.record_try(lab.lib(), SIDE, lab.explore_run(), 'v0.0.74-dev5', 'de10711')
        self.assertIn('  last-pass: v0.0.74-dev5 de10711 2026-12-15 %s' % BUILD5, report)
        r = ml.ledger(lab.lib())[0][0]
        self.assertEqual((r['result'], r['failure'], r['quest']), ('PASS', None, 'quest-side-vvardenfell'))
        self.assertEqual([(s['step'], s['topic'], s['after'], s['entry'], s['result']) for s in r['path']],
                         [('topic:latest rumors', 'latest rumors', [], 14527, 'OK'),
                          ('topic:ring', 'ring', [], 22579, 'OK'),
                          ('choice:2', 'ring', [], 22578, 'OK'),
                          ('button:goodbye', 'ring', ['choice:2'], None, 'OK')])
        self.assertEqual(r['path'][2]['label'], 'Yes.')
        self.assertEqual({(s['speaker'], s['ref']) for s in r['path']}, {('fargoth', '128964')})
        # each row once, though explore, branch and the report listed it again
        self.assertEqual([(x['topic'], x['choice'], x['label']) for x in r['listed']],
                         [('ring', 'choice:1', 'No.'), ('ring', 'choice:2', 'Yes.')])
        self.assertEqual(r['journal'], [{'quest': 'MS_FargothRing', 'index': 10},
                                        {'quest': 'MS_FargothRing', 'index': 100}])
        self.assertEqual(r['place'], NEAR_NPC)
        self.assertEqual((r['stills'], r['clips']), (['shots/final.png', 'shots/x0-at-fargoth.png'],
                                                     ['shots/autodial-explore.mp4']))
        self.assertEqual(r['happened'], [])     # no rest and no box, dialogue or attack line in it
        lib = lab.lib()
        self.assertEqual(lib.get(SIDE)['header']['last-pass'], ml.last_pass_value(r))
        self.assertEqual(lib.check(), [])

    def test_a_try_keeps_what_happened(self):
        # PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: the dialogue window and its topic and choice, a rest's end and a box, as
        # the engine prints them (dbg events on box dialogue attack), kept on the try in order, printed by try
        happened = [
            ('dialogue', 'Event: Dialogue opened (by the player\'s activation; speaker: fargoth, reference 128964; '
                         'greeting: INFO entry 22570, topic greeting 0; at %s)' % NEAR_NPC),
            ('topic', 'Event: Dialogue topic (speaker: fargoth, reference 128964; topic: ring; answer: INFO entry '
                      '22579; at %s)' % NEAR_NPC),
            ('choice', 'Event: Dialogue choice (speaker: fargoth, reference 128964; choice 2: Yes.; answer: INFO entry '
                       '22578; at %s)' % NEAR_NPC),
            ('rest', 'rest: ended: a full wait of 1 hour; at %s' % NEAR_NPC),
            ('notice', 'Event: Message box notice (by the engine\'s journal update; no buttons, a timed notice; at %s; '
                       'text: Your journal has been updated.)' % NEAR_NPC)]
        console = explore_console()
        console.insert(console.index('Autodialogue: conversation open (Fargoth), generation 1') + 1, happened[0][1])
        console.insert(console.index('Autodialogue step 2/3 topic:ring: OK: topic "ring", INFO entry 22579, generation '
                                     '3'), happened[1][1])
        at = console.index('Event: Journal updated (id: MS_FargothRing, index 100)')
        console[at:at] = [happened[2][1], happened[3][1], happened[4][1]]
        run = self.lab.run('autodial_happened', SIDE, console, '12:23:18 smoke RESULT PASS script, 76 s', BUILD5,
                           '2026-12-15 14:23 +0200 / 2026-12-15 12:23 UTC')
        report = ml.record_try(self.lab.lib(), SIDE, run, 'v0.0.74-dev5', 'de10711')
        r = ml.ledger(self.lab.lib())[0][0]
        self.assertEqual([(h['kind'], h['line']) for h in r['happened']], happened)
        self.assertEqual([x for x in report if x.startswith('  happened: ')], ['  happened: %s' % t for _, t in happened])
        self.assertEqual(r['seal'], ml.seal_of(r))
        # a try written before the field: still a row of the ledger (the one field a row may lack)
        old = {k: v for k, v in r.items() if k != 'happened'}
        old['seal'] = ml.seal_of(old)
        self.assertEqual(ml.row_problems(old, ml.tries_schema(self.lab.lib())['$defs'], 'old'), [])
        # a kind the schema does not know is refused
        bad = dict(r, happened=[{'kind': 'journal', 'line': 'Event: Journal updated (id: X, index 1)'}])
        bad['seal'] = ml.seal_of(bad)
        self.assertTrue(ml.row_problems(bad, ml.tries_schema(self.lab.lib())['$defs'], 'bad'))

    def test_the_rows_listed_and_not_taken_are_not_tried_until_a_try_takes_them(self):
        lab = self.lab
        ml.record_try(lab.lib(), SIDE, lab.explore_run(), 'v0.0.74-dev5', 'de10711')
        rows = ml.ledger(lab.lib())[0]
        todo = ml.untried(lab.lib(), rows, 'quest-side-vvardenfell')
        self.assertEqual([(u['speaker'], u['ref'], u['topic'], u['choice'], u['label'], u['steps'], u['command'])
                          for u in todo],
                         [('fargoth', '128964', 'ring', 'choice:1', 'No.', ['topic:ring', 'choice:1'],
                           'dbg autodialogue id ref 128964 guided topic:ring choice:1')])
        self.assertEqual(todo[0]['listed_by']['run'], 'autodial_explore')
        self.assertEqual(ml.untried(lab.lib(), rows, SIDE), todo)        # by the entry as well
        self.assertEqual(ml.untried(lab.lib(), rows, 'quest-main'), [])
        # a try that takes it: no longer untried, and tried and failed where the step failed
        ml.record_try(lab.lib(), SIDE, lab.other_run(), 'v0.0.74-dev5', 'de10711')
        rows = ml.ledger(lab.lib())[0]
        self.assertEqual(ml.untried(lab.lib(), rows, 'quest-side-vvardenfell'), [])
        r = rows[1]
        self.assertEqual(r['result'], 'FAILED')
        self.assertEqual(r['path'][-1]['step'], 'choice:1')
        self.assertEqual(r['path'][-1]['result'], 'WRONG OUTCOME')
        self.assertEqual(r['failure']['call'], 'dbg autodialogue id fargoth guided topic:ring choice:1')
        self.assertTrue(r['failure']['line'].startswith('Autodialogue: done: FAILED step 2/2 choice:1: WRONG OUTCOME'))
        pt = ml.points_of(rows)[('fargoth', 'ring', ())]
        self.assertEqual(ml.branch_state(rows, pt['branches']['choice:1'])[0], 'failed')
        self.assertEqual(ml.branch_state(rows, pt['branches']['choice:2'])[0], 'passed')
        # the FAILED try left the last-pass row at the last PASS
        self.assertEqual(lab.lib().get(SIDE)['header']['last-pass'], ml.last_pass_value(rows[0]))
        self.assertEqual(lab.lib().check(), [])
        page = ml.render_quest_page(lab.lib(), 'quest-side-vvardenfell', rows, 'v0.0.74-dev6')
        self.assertIn('  - `choice:1` "No.": TRIED AND FAILED in v0.0.74-dev5 (2026-12-15, %s, run autodial_other): '
                      'WRONG OUTCOME; timed-out at step 2/2' % SIDE, page)
        self.assertIn('None: every Choice row a run listed was taken by a try.', page)

    def test_the_quest_pages_render_the_outcome_tree(self):
        lab = self.lab
        ml.record_try(lab.lib(), QUEST, lab.opening_run(), 'v0.0.74-dev3', 'd3b490c')
        ml.record_try(lab.lib(), SIDE, lab.explore_run(), 'v0.0.74-dev5', 'de10711')
        lib = lab.lib()
        pages = ml.render_pages(lib, 'v0.0.74-dev6')
        self.assertEqual(sorted(pages), [ml.INDEX, 'docs/macros/README.md', ml.CLAIMS_PAGE, ml.FEATURES_PAGE,
                                         'docs/macros/quest-main.md', 'docs/macros/quest-side-vvardenfell.md'])
        side = pages['docs/macros/quest-side-vvardenfell.md']
        self.assertIn('_Generated from `tests/macros/tries.json` with AmiWind v0.0.74-dev6._', side)
        self.assertIn('1 tries of 1 entries: 1 passed, 0 failed. Branches: 3 tried and passed, 0 tried and failed, 1 '
                      'not tried.', side)
        self.assertIn('### fargoth (reference 128964)', side)
        self.assertIn('- topic "ring": TRIED AND PASSED in v0.0.74-dev5 (2026-12-15, %s, run autodial_explore)' % SIDE,
                      side)
        self.assertIn('  - `choice:1` "No.": NOT TRIED (listed by v0.0.74-dev5 (2026-12-15, %s, run '
                      'autodial_explore))' % SIDE, side)
        self.assertIn('  - `choice:2` "Yes.": TRIED AND PASSED', side)
        self.assertIn('`dbg autodialogue id ref 128964 guided topic:ring choice:1`', side)
        self.assertIn('- `MS_FargothRing`: index 10 (PASS', side)
        main = pages['docs/macros/quest-main.md']
        self.assertIn('- topic "report to caius cosades": TRIED AND FAILED in v0.0.74-dev3 (2026-12-15, %s, run '
                      'quest_opening): REFUSED; evidence step 3 dialogue window open (stage report); timed-out at step 39/64 '
                      '(%s:152)' % (QUEST, AT), main)
        self.assertIn('`%s`' % REFUSED, main)
        self.assertIn('None listed yet: a run that lists', main)
        self.assertIn('`shots/script-quests-main-opening_seyda_to_caius-fail.png`', main)
        self.assertIn(CAIUS.replace('|', '\\|'), main)
        index = pages[ml.INDEX]
        self.assertIn('| Proof in play | Last try |', index)
        self.assertIn('FAILED v0.0.74-dev3 (2026-12-15)', index)
        self.assertIn('- [Side quests of Vvardenfell](macros/quest-side-vvardenfell.md) (`quest-side-vvardenfell`)',
                      index)
        readme = pages['docs/macros/README.md']
        self.assertIn('| [The main quest](quest-main.md) (`quest-main`) | 1 | 1 (0 passed, 1 failed) | 0 | 1 | 0 |',
                      readme)

    def test_a_typed_or_edited_row_is_refused(self):
        lab = self.lab
        ml.record_try(lab.lib(), SIDE, lab.explore_run(), 'v0.0.74-dev5', 'de10711')
        good = lab.ledger_text()
        p = lab.base / 'tries.json'
        # edited: one field of the row changed
        p.write_text(good.replace('"place": "map seyda', '"place": "map balmora'), encoding='utf-8')
        self.assertTrue(any('try 1: its seal is not the SHA-256 of its fields' in x for x in lab.lib().check()))
        # typed: a row without the seal the tool writes, put above the end line
        row = json.loads(good.splitlines()[4].strip().rstrip(','))
        row.update(run='typed_run', console='0' * 64, seal='1' * 64)
        typed = good.replace('  "the end of the list', '  %s,\n  "the end of the list' % json.dumps(row))
        p.write_text(typed, encoding='utf-8')
        self.assertTrue(any('try 2: its seal is not' in x for x in lab.lib().check()))
        # a row outside the schema, sealed or not
        row.pop('ladder')
        row['seal'] = ml.seal_of(row)
        p.write_text(good.replace('  "the end of the list', '  %s,\n  "the end of the list' % json.dumps(row)),
                     encoding='utf-8')
        self.assertTrue(any('try 2: ladder is missing' in x for x in lab.lib().check()))
        # the same run twice, and the file in another form
        p.write_text(good.replace('  "the end of the list', good.splitlines()[4] + '\n  "the end of the list'),
                     encoding='utf-8')
        self.assertTrue(any('the same run of %s as try 1' % SIDE in x for x in lab.lib().check()))
        p.write_text(json.dumps(json.loads(good), indent=2) + '\n', encoding='utf-8')
        self.assertTrue(any('is not in the form tools/macro_library.py try writes it' in x for x in lab.lib().check()))
        p.write_text(good, encoding='utf-8')
        self.assertEqual(lab.lib().check(), [])

    def test_the_last_pass_row_comes_from_the_ledger(self):
        lab = self.lab
        ml.record_try(lab.lib(), SIDE, lab.explore_run(), 'v0.0.74-dev5', 'de10711')
        p = lab.base / (SIDE + '.session')
        text = p.read_text(encoding='utf-8')
        p.write_text(text.replace('de10711 2026-12-15', 'abcdef1 2026-12-15'), encoding='utf-8')
        self.assertTrue(any('its last-pass row is not its last PASS try' in x for x in lab.lib().check()))
        p.write_text(text, encoding='utf-8')
        # an entry with no try: a row from before the ledger stands, a later one is refused
        q = lab.base / AT
        base = q.read_text(encoding='utf-8')
        q.write_text(base.replace('last-pass: unrecorded', 'last-pass: v0.0.74-dev1 ddea2a49b 2026-12-14 run1'),
                     encoding='utf-8')
        self.assertEqual(lab.lib().check(), [])
        q.write_text(base.replace('last-pass: unrecorded', 'last-pass: v0.0.74-dev6 ddea2a49b 2026-12-16 run1'),
                     encoding='utf-8')
        self.assertTrue(any('its last-pass row names no PASS try' in x for x in lab.lib().check()))

    def test_try_refuses(self):
        lab = self.lab
        run = lab.explore_run()
        for args, words in (((QUEST, run, 'v0.0.74-dev5', 'de10711'), 'ran %s, not %s' % (SIDE, QUEST)),
                            ((SIDE, run, 'v0.0.74-dev4', 'de10711'), 'do not agree'),
                            ((SIDE, run, 'v0.0.74-dev5', 'abcdef1'), 'do not agree'),
                            ((SIDE, lab.dir / 'nowhere', 'v0.0.74-dev5', 'de10711'), 'is not a run folder'),
                            (('quests/side/no_such', run, 'v0.0.74-dev5', 'de10711'), 'is no entry')):
            with self.assertRaises(ml.MacroError) as err:
                ml.record_try(lab.lib(), *args)
            self.assertIn(words, str(err.exception))
        with self.assertRaises(ml.MacroError) as err:
            ml.record_try(lab.lib(), SIDE, run, 'v0.0.74-dev5', 'de10711', '2026-12-16')
        self.assertIn('--date 2026-12-16 does not agree', str(err.exception))
        self.assertFalse((lab.base / 'tries.json').exists())
        ml.record_try(lab.lib(), SIDE, run, 'v0.0.74-dev5', 'de10711')
        with self.assertRaises(ml.MacroError) as err:
            ml.record_try(lab.lib(), SIDE, run, 'v0.0.74-dev5', 'de10711')
        self.assertIn('is try 1 of tests/macros/tries.json already', str(err.exception))
        (run / 'logs' / 'console.log').rename(run / 'console.moved')
        with self.assertRaises(ml.MacroError) as err:
            ml.record_try(lab.lib(), SIDE, run, 'v0.0.74-dev5', 'de10711')
        self.assertIn('has no console log', str(err.exception))

    def test_a_media_name_stays_in_the_run_folder(self):
        defs = json.loads((ROOT / ml.TRIES_SCHEMA).read_text(encoding='utf-8'))['$defs']
        for name in ('shots/final.png', 'shots/a still with spaces.png', 'shots/sub/x..y.png'):
            self.assertEqual(ml.validate(name, defs['name'], defs, 'n'), [], name)
        for name in ('/j/run/shots/final.png', 'shots/../../secret.png', '..', 'C:\\run\\final.png', ''):
            self.assertTrue(ml.validate(name, defs['name'], defs, 'n'), name)

    def test_versions_in_order(self):
        names = ['v0.0.75-dev1', 'v0.0.74', 'v0.0.74-rc1', 'v0.0.74-dev10', 'v0.0.74-dev3', 'v0.0.73']
        self.assertEqual(sorted(names, key=ml.version_key),
                         ['v0.0.73', 'v0.0.74-dev3', 'v0.0.74-dev10', 'v0.0.74-rc1', 'v0.0.74', 'v0.0.75-dev1'])


# A journey of two parts and a look book page, in the session language of tools/journey_smoke.py (PROOF-LEVELS-AUTO-
# TRIES-75): their run folders as the library's plan leaves them, each session's lines in the forms the harness writes
# (the JOURNEY STEP and PROBE markers echoed to the console, the smoke RESULT line in steps.log).
JOURNEY = ['part A', 'wait 1', 'step 1 the hold: the crate shows no overlay', 'probe one aw_placed aim',
           'expect has one overlay none', 'shot s1-crate', 'step 2 the street: the crate gives its item',
           'probe two aw_placed container 41429', 'expect has two 1 kinds of item', 'part B', 'wait 1',
           'step 3 the loaded game: the crate stays empty', 'probe three aw_placed container 41429',
           'expect has three 0 kinds of item']
PAGE = 'HELD-LIGHT-IN-HAND'                 # a page of tests/lookbook/pages.json
BUILD1 = '2026_12_18_v0.0.75-dev1_full-v0.0.75-dev1_15b584d'
HOLD = 'map prison, Interior, cell "Imperial Prison Ship", local 53 272 47, facing E 083 P:27'


LAB_JOURNEY = 'tests/sessions/journey_lab.txt'


class LabLibrary(ml.Library):
    """The library with the lab's own journey file read where the tree would hold it (LAB_JOURNEY)."""
    files = {}

    def target_text(self, e):
        f = e['header'].get('file')
        if f in self.files:
            return Path(self.files[f]).read_text(encoding='utf-8')
        return super().target_text(e)


class PartsLab(Lab):
    """The Lab with a journey entry (its journey file in the lab) and a look book page's entry."""

    def __init__(self, case):
        super().__init__(case)
        self.journey = self.dir / 'journey_lab.txt'
        self.journey.write_text('\n'.join(JOURNEY) + '\n', encoding='utf-8')
        self.add('routes/journey_lab.session', head(feature='containers', file=LAB_JOURNEY,
                                                    what='A journey of two parts, a test copy'))
        self.add('mechanics/carried-lights/held_light_lab.session',
                 head(feature='carried-lights', file='tests/lookbook/held_light_in_hand.txt', page=PAGE,
                      what='A look book page, a test copy'))

    def lib(self):
        lib = LabLibrary(ROOT, library=self.base)
        lib.files = {LAB_JOURNEY: self.journey}
        return lib

    def session(self, folder, console, result, stamp, shots=(), clips=()):
        (folder / 'logs').mkdir(parents=True)
        (folder / 'shots').mkdir()
        (folder / 'logs' / 'console.log').write_text('\n'.join(console) + '\n', encoding='utf-8')
        (folder / 'logs' / 'steps.log').write_text('\n'.join(result) + '\n', encoding='utf-8')
        (folder / 'SESSION-REPORT.json').write_text(json.dumps({'image': 'ws8/build/%s/image' % BUILD1,
                                                                'stamp_end': stamp}), encoding='utf-8')
        for name in shots:
            (folder / 'shots' / name).write_bytes(b'\x89PNG\r\n\x1a\n')
        for name in clips:
            (folder / 'shots' / name).write_bytes(b'\x00\x00\x00\x18ftypmp42')

    def journey_run(self, folder, a=None, b=None, source=None):
        """A journey run: A and B as (console, steps.log lines, shots, clips); None leaves the part not run."""
        js, _ = ml._judges()
        r = self.dir / 'runs' / folder
        js.write_scripts(source or self.journey, r / 'scripts')
        for name, part, stamp in (('A', a, '2026-12-18 09:10 +0200 / 2026-12-18 07:10 UTC'),
                                  ('B', b, '2026-12-18 09:20 +0200 / 2026-12-18 07:20 UTC')):
            if part is not None:
                self.session(r / name, part[0], part[1], stamp, *part[2:])
        return r

    def page_run(self, folder, answer, shots=('lb-final.png',), clips=('lookbook.mp4',)):
        js, _ = ml._judges()
        r = self.dir / 'runs' / folder
        (r / 'scripts').mkdir(parents=True)
        meta = {'journey': js.parse('\n'.join(['part A', 'wait 1', 'step 1 the page', 'probe lb1 aw_placed aim',
                                               'expect has lb1 overlay none']) + '\n'),
                'pages': {'1': PAGE}, 'stills': {}, 'marks': {}, 'overflow': {}}
        (r / 'scripts' / 'lookbook.json').write_text(json.dumps(meta), encoding='utf-8')
        self.session(r / 'run', ['JOURNEY STEP 1 ', HOLD, 'JOURNEY PROBE lb1', answer],
                     ['07:40:00 smoke RESULT PASS script, 90 s'], '2026-12-18 09:40 +0200 / 2026-12-18 07:40 UTC',
                     shots, clips)
        return r


def part_a(two='Container 41429, Crate: 1 kinds of item, lock 0'):
    return (['JOURNEY STEP 1 ', HOLD, 'JOURNEY PROBE one', 'aw_placed aim: overlay none', 'JOURNEY STEP 2 ',
             'JOURNEY PROBE two', two], ['07:10:00 smoke RESULT PASS script, 60 s'], ('s1-crate.png', 'final.png'),
            ('journey-a.mp4',))


def part_b(three='Container 41429, Crate: 0 kinds of item, lock 0'):
    return (['JOURNEY STEP 3 ', 'JOURNEY PROBE three', three], ['07:20:00 smoke RESULT PASS script, 40 s'],
            ('final.png',))


class PartsTryTests(unittest.TestCase):
    """A journey's and a look book page's try (tools/macro_library.py parts_try), judged again from the folder."""

    def setUp(self):
        self.lab = PartsLab(self)

    def test_a_journey_that_passes_is_one_try_of_all_its_parts(self):
        lab = self.lab
        run = lab.journey_run('journey_pass', part_a(), part_b())
        report = ml.record_try(lab.lib(), 'routes/journey_lab', run, 'v0.0.75-dev1', '15b584dd6')
        self.assertTrue(report[0].startswith('TRY 1: routes/journey_lab PASS in v0.0.75-dev1 (2026-12-18, run '
                                             'journey_pass)'), report)
        self.assertIn('  last-pass: v0.0.75-dev1 15b584dd6 2026-12-18 %s' % BUILD1, report)
        r = ml.ledger(lab.lib())[0][0]
        self.assertEqual((r['result'], r['failure'], r['build'], r['date'], r['time']),
                         ('PASS', None, BUILD1, '2026-12-18', '07:20'))
        self.assertEqual(r['stills'], ['A/shots/final.png', 'A/shots/s1-crate.png', 'B/shots/final.png'])
        self.assertEqual(r['clips'], ['A/shots/journey-a.mp4'])
        both = (run / 'A' / 'logs' / 'console.log').read_bytes() + (run / 'B' / 'logs' / 'console.log').read_bytes()
        self.assertEqual(r['console'], ml.hashlib.sha256(both).hexdigest())
        self.assertEqual(r['place'], HOLD)
        self.assertNotIn(str(lab.dir), json.dumps(r))

    def test_a_failed_check_is_the_journeys_failure_at_its_step(self):
        lab = self.lab
        run = lab.journey_run('journey_check', part_a(), part_b('Container 41429, Crate: 1 kinds of item, lock 0'))
        r = ml.read_try(lab.lib(), 'routes/journey_lab', run, 'v0.0.75-dev1', '15b584dd6')
        f = r['failure']
        self.assertEqual((r['result'], f['kind'], f['step']), ('FAILED', 'harness', '3/3'))
        self.assertTrue(f['text'].startswith('step 3 (the loaded game: the crate stays empty): has three 0 kinds of '
                                             'item'), f['text'])
        self.assertEqual(f['origin'], '%s:%d' % (LAB_JOURNEY, JOURNEY.index(
            'step 3 the loaded game: the crate stays empty') + 1))
        self.assertTrue(f['line'].startswith('JOURNEY RESULT FAIL 1 of 3 checks failed (steps 3)'), f['line'])
        self.assertEqual(f['still'], 'B/shots/final.png')

    def test_a_stopped_part_is_its_stop_with_the_still_of_it(self):
        lab = self.lab
        a = part_a()
        stopped = (a[0][:4], ['07:05:00 cmd echo JOURNEY STEP 1', '07:06:00 smoke RESULT FAIL aimed 42: no focus row '
                                                                    'of it'], ('aimed-missing-42.png', 'final.png'))
        run = lab.journey_run('journey_stop', stopped, None)
        r = ml.read_try(lab.lib(), 'routes/journey_lab', run, 'v0.0.75-dev1', '15b584dd6')
        f = r['failure']
        self.assertEqual((f['kind'], f['step'], f['still']), ('failed', '1/3', 'A/shots/aimed-missing-42.png'))
        self.assertEqual(f['text'], 'part A stopped in step 1: FAIL aimed 42: no focus row of it')
        self.assertIn('parts not run: B', f['line'])
        self.assertEqual(r['place'], HOLD)

    def test_a_journey_try_refuses(self):
        lab = self.lab
        other = lab.dir / 'another_journey.txt'
        other.write_text('\n'.join(JOURNEY) + '\n', encoding='utf-8')
        for run, args, words in (
                (lab.journey_run('other', part_a(), part_b(), source=other), ('v0.0.75-dev1', '15b584dd6'),
                 'ran the journey another_journey.txt, not journey_lab.txt'),
                (lab.journey_run('none', None, None), ('v0.0.75-dev1', '15b584dd6'), 'has no console log in any part'),
                (lab.journey_run('dev2', part_a(), part_b()), ('v0.0.75-dev2', '15b584dd6'), 'do not agree'),
                (lab.dir / 'runs' / 'empty', ('v0.0.75-dev1', '15b584dd6'), 'is not a run folder')):
            with self.assertRaises(ml.MacroError) as err:
                ml.read_try(lab.lib(), 'routes/journey_lab', run, *args)
            self.assertIn(words, str(err.exception))
        bare = lab.dir / 'runs' / 'bare'
        (bare / 'A' / 'logs').mkdir(parents=True)
        with self.assertRaises(ml.MacroError) as err:
            ml.read_try(lab.lib(), 'routes/journey_lab', bare, 'v0.0.75-dev1', '15b584dd6')
        self.assertIn('holds no journey', str(err.exception))

    def test_a_look_book_page_is_judged_again_from_its_session(self):
        lab = self.lab
        name = 'mechanics/carried-lights/held_light_lab'
        ok = ml.record_try(lab.lib(), name, lab.page_run('page_pass', 'aw_placed aim: overlay none'),
                           'v0.0.75-dev1', '15b584dd6')
        self.assertTrue(ok[0].startswith('TRY 1: %s PASS in v0.0.75-dev1' % name), ok)
        r = ml.ledger(lab.lib())[0][0]
        self.assertEqual((r['stills'], r['clips'], r['place']), (['run/shots/lb-final.png'],
                                                                 ['run/shots/lookbook.mp4'], HOLD))
        bad = ml.read_try(lab.lib(), name, lab.page_run('page_fail', 'aw_placed aim: overlay Lantern E: Take'),
                          'v0.0.75-dev1', '15b584dd6')
        f = bad['failure']
        self.assertEqual((bad['result'], f['kind'], f['step']), ('FAILED', 'harness', '1/1'))
        self.assertTrue(f['text'].startswith('step 1 (the page): has lb1 overlay none'), f['text'])
        self.assertTrue(f['line'].startswith('FAIL %s: ' % PAGE), f['line'])
        with self.assertRaises(ml.MacroError) as err:
            ml.read_try(lab.lib(), name, lab.journey_run('not_a_book', part_a(), part_b()), 'v0.0.75-dev1',
                        '15b584dd6')
        self.assertIn('holds no session of the look book page %s' % PAGE, str(err.exception))


class RealLedgerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = ml.Library(ROOT)

    def test_the_ledger_passes_and_the_pages_are_current(self):
        rows, bad = ml.ledger(self.lib)
        self.assertEqual(bad, [])
        self.assertTrue((ROOT / ml.TRIES).is_file())
        self.assertEqual(ml.pages_problems(self.lib), [], 'run tools/macro_library.py index write')

    def test_every_page_ships_and_says_what_it_is_generated_from(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import doc_toc
        listed = set(json.loads((ROOT / 'tools/release-files.json').read_text(encoding='utf-8')))
        for name in (ml.TRIES, ml.TRIES_SCHEMA, 'tests/test_macro_tries.py', ml.PAGES_INDEX):
            self.assertIn(name, listed)
        pages = sorted((ROOT / ml.PAGES).glob('*.md'))
        self.assertTrue(pages)
        for p in pages:
            rel = p.relative_to(ROOT).as_posix()
            self.assertIn(rel, listed)
            self.assertTrue(doc_toc.excluded(rel), rel)     # generated whole: no contents list is put into it
            lines = p.read_text(encoding='utf-8').split('\n')
            self.assertTrue(lines[0].startswith('# '), rel)
            self.assertEqual(lines[1], '', rel)
            self.assertTrue(lines[2].startswith('_Generated from `%s` with AmiWind v' % ml.TRIES), rel)

    def test_the_schema_is_json_schema(self):
        schema = json.loads((ROOT / ml.TRIES_SCHEMA).read_text(encoding='utf-8'))
        self.assertEqual(schema['$schema'], 'https://json-schema.org/draft/2020-12/schema')
        self.assertEqual(schema['$defs']['end']['const'], ml.TRIES_END)
        for d in ('row', 'failure', 'step', 'listed', 'journal', 'happening'):
            # a row's optional fields: happened, which the tries written before it do not have
            # (PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74; the tool writes it on every try), and took, the run's seconds,
            # written only when every session's report says them (PROOF-LEVELS-AUTO-TRIES-75; tests/test_macro_batch.py),
            # and waypoints, the waypoint files a run walked, written only when it walked one (DBG-READMAP-ROUTE-77;
            # tests/test_waypoint.py)
            optional = {'happened', 'took', 'waypoints'} if d == 'row' else set()
            self.assertEqual(sorted(schema['$defs'][d]['required']),
                             sorted(set(schema['$defs'][d]['properties']) - optional), d)

    def test_the_command_line(self):
        def run(*args):
            return subprocess.run([sys.executable, '-B', str(ROOT / 'tools/macro_library.py')] + list(args),
                                  capture_output=True, text=True, cwd=ROOT)
        out = run('record', 'smoke/in_play', '--version', 'v0.0.74-dev6', '--commit', 'abcdef1')
        self.assertEqual(out.returncode, 2)
        self.assertIn('one route', out.stdout)
        out = run('try', 'smoke/in_play')
        self.assertEqual(out.returncode, 2)
        self.assertIn('try NAME RUN_FOLDER --version V --commit SHA', out.stdout)
        out = run('untried', 'quest-main', '--json')
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertIsInstance(json.loads(out.stdout), list)

    def test_the_help_says_how(self):
        self.assertIn('try NAME RUN_FOLDER', ml.__doc__)
        self.assertIn('untried QUEST|NAME', ml.__doc__)


# QUEST-CHART-TELEPORT-RUNS-SHOWN-PASSED-75: four PASS rows of v0.0.75-dev2's ledger (rungs 23, 24, 26 and 27 of the main
# quest's ladder, their fields as the ledger holds them), each with a road leg teleported. The ladder of that day
# (tools/quest_ladder.py at e1f5daf21) refused a teleport only on a road leg at or after its stage's walk_from and wrote
# PASS; their entries' headers say waypoint-assisted today, and the chart labelled the passes with that kind
DEV2_BUILD = '2026_12_18_v0.0.75-dev2_full-v0.0.75-dev2_e1f5daf'


def dev2_row(name, time, road):
    return {'entry': 'quests/main/' + name, 'version': 'v0.0.75-dev2', 'build': DEV2_BUILD,
            'run': 'quests__main__' + name, 'date': '2026-12-18', 'time': time, 'result': 'PASS',
            'ladder': 'QUEST RESULT PASS: rungs 0 to 9 held; ' + road}


DEV2_TELEPORTED = (dev2_row('from_dagoth_gares_to_corprus_orders', '10:46', 'the road 1 legs, 0 without a teleport'),
                   dev2_row('from_corprus_orders_to_divayth_fyr', '10:49', 'the road 1 legs, 0 without a teleport'),
                   dev2_row('from_yagrum_boots_to_corprus_cured', '10:59', 'the road 4 legs, 3 without a teleport'),
                   dev2_row('from_corprus_cured_to_caius_recalled', '11:02', 'the road 1 legs, 0 without a teleport'))
# the same day's rows a debug intervention or a whole road walked decides (rungs 13, 20 and 21 of the ladder)
DEV2_BONEBITER = dev2_row('from_bonebiter_orders_to_bonebiter', '09:51', 'the road 1 legs, 0 without a teleport; debug '
                          'interventions: bowkit, restorekit; fights played: wraith (1 of 1 foes fought)')
DEV2_HULEEYA = dev2_row('from_mehra_milo_to_huleeya', '08:52', 'the road 7 legs, 7 without a teleport; fights played: '
                        'thugs (3 of 3 foes fought)')
DEV2_GARES = dev2_row('from_souls_rattle_to_dagoth_gares', '10:43', 'the road 0 legs, 0 without a teleport')
DEV5_GYM = {'entry': 'quests/main/from_blades_apprentice_to_vivec_informants', 'version': 'v0.0.74-dev5',
            'build': '2026_12_15_v0.0.74-dev5_full-v0.0.74-dev5_de10711',
            'run': 'from_blades_apprentice_to_vivec_informants_r6', 'date': '2026-12-15', 'time': '19:06',
            'result': 'PASS', 'ladder': 'QUEST RESULT PASS: rungs 0 to 9 held; the road 0 legs, 0 without a teleport; '
                                        'debug interventions: gymtwo, gymthree; level-ups played: boxtwo (level 2, 2 '
                                        'woken first), boxthree (level 3, 1 woken first)'}


class StoredRunsByTodaysRuleTests(unittest.TestCase):
    """QUEST-CHART-TELEPORT-RUNS-SHOWN-PASSED-75: every stored try is judged by today's rule, from its own ladder line:
    a PASS whose road counts show a leg teleported, which names debug interventions or which is INTERVENED is no played
    pass, and the chart shows it passed only through a declared intervention, with the kind its run shows."""

    @classmethod
    def setUpClass(cls):
        cls.lib = ml.Library(ROOT)

    def where(self, row):
        return '%s, build %s, run %s, %s' % (row['version'], row['build'], row['run'], row['date'])

    def test_the_dev2_rungs_that_teleported_their_road_are_no_played_pass(self):
        for row in DEV2_TELEPORTED:
            with self.subTest(entry=row['entry']):
                self.assertFalse(ml.played_pass(row))
                road = row['ladder'].split('; ', 1)[1]
                self.assertEqual(ml.run_kind(row), ('assisted', 'teleport-assisted', road))

    def test_the_chart_shows_them_intervened_with_the_kind_their_run_shows(self):
        for row in DEV2_TELEPORTED:
            name = row['entry']
            with self.subTest(entry=name):
                # the header says waypoint-assisted today; the run teleported, and the label is the run's
                self.assertEqual(self.lib.get(name)['header']['kind'], 'waypoint-assisted')
                state, text = ml.rung_state(self.lib, ml.last_of([row], passed=True), name)
                self.assertEqual(state, 'intervened')
                self.assertEqual(text, '`%s` (assisted, teleport-assisted: %s) passed only through a declared '
                                       'intervention (%s)' % (name, row['ladder'].split('; ', 1)[1], self.where(row)))
                self.assertEqual(ml.chart_state(self.lib, ml.last_of([row], passed=True), [name])[0], 'WRITTEN')

    def test_a_debug_intervention_named_by_the_verdict_is_no_played_pass(self):
        self.assertEqual(ml.run_kind(DEV5_GYM), ('assisted', 'debug-intervention', 'the road 0 legs, 0 without a '
                                                 'teleport; debug interventions: gymtwo, gymthree'))
        self.assertFalse(ml.played_pass(DEV5_GYM))
        # a teleported leg and a debug intervention: the teleport names the kind, both are said
        self.assertEqual(ml.run_kind(DEV2_BONEBITER), ('assisted', 'teleport-assisted', 'the road 1 legs, 0 without a '
                                                       'teleport; debug interventions: bowkit, restorekit'))
        state, text = ml.rung_state(self.lib, ml.last_of([DEV5_GYM], passed=True), DEV5_GYM['entry'])
        self.assertEqual(state, 'intervened')
        self.assertIn('(assisted, debug-intervention: the road 0 legs, 0 without a teleport; debug interventions: '
                      'gymtwo, gymthree) passed only through a declared intervention', text)

    def test_an_intervened_verdict_names_its_kind_by_its_shortcuts(self):
        line = ('QUEST RESULT INTERVENED (not a played pass): stage bowels rung 2 by teleport (the walk is played); the '
                'other rungs 0 to 9 held; the road 2 legs, 1 without a teleport')
        self.assertEqual(ml.run_kind(dict(DEV2_HULEEYA, ladder=line)), (
            'assisted', 'teleport-assisted', 'its verdict INTERVENED by teleport; the road 2 legs, 1 without a teleport'))
        line = ('QUEST RESULT INTERVENED (not a played pass): stage kit by give-items (a step that stands in for the '
                'player); the other rungs 0 to 9 held; the road 3 legs, 3 without a teleport')
        self.assertEqual(ml.run_kind(dict(DEV2_HULEEYA, ladder=line))[:2], ('assisted', 'debug-intervention'))
        self.assertEqual(ml.run_kind(dict(DEV2_HULEEYA, ladder='QUEST RESULT INTERVENED (stage box): box'))[:2],
                         ('assisted', 'debug-intervention'))

    def test_a_road_walked_whole_stays_a_played_pass(self):
        for row, road in ((DEV2_HULEEYA, 'the road 7 legs, 7 without a teleport'),
                          (DEV2_GARES, 'the road 0 legs, 0 without a teleport')):
            with self.subTest(entry=row['entry']):
                self.assertTrue(ml.played_pass(row))
                self.assertEqual(ml.run_kind(row), ('played', None, road))
                state, text = ml.rung_state(self.lib, ml.last_of([row], passed=True), row['entry'])
                self.assertEqual((state, text), ('passed', '`%s` (played: %s) passed in play (%s)' % (
                    row['entry'], road, self.where(row))))
        # a try of no quest the ladder knows has no ladder line: played by its words, unlabelled
        self.assertEqual(ml.run_kind(dict(DEV2_GARES, ladder='')), ('played', None, ''))
        self.assertFalse(ml.played_pass(dict(DEV2_GARES, result='FAILED')))

    def test_the_last_try_cells_say_intervened_for_an_assisted_pass(self):
        # the chain at a glance, the branches and the entries tables (main_chain._last, macro_library's tables) read
        # last_try_text: a PASS whose run teleported or named debug interventions is INTERVENED with its kind there
        # too, never PASS (on the parent the cell said PASS beside a chart that said intervened)
        for row in tuple(DEV2_TELEPORTED) + (DEV5_GYM, DEV2_BONEBITER):
            row = dict({'failure': None}, **row)   # the fixtures hold a pass's fields only; a pass has no failure
            with self.subTest(entry=row['entry']):
                cell = ml.last_try_text(row, True)
                kind, said = ml.run_kind(row)[1:]
                self.assertTrue(cell.startswith('INTERVENED (%s: %s) in %s (' % (kind, said, row['version'])), cell)
                self.assertNotIn('PASS', cell)
        for row in (DEV2_HULEEYA, DEV2_GARES):
            row = dict({'failure': None}, **row)
            with self.subTest(entry=row['entry']):
                self.assertTrue(ml.last_try_text(row, True).startswith('PASS in %s (' % row['version']))

    def test_no_row_of_the_ledger_with_a_teleported_leg_counts_as_played(self):
        rows, bad = ml.ledger(self.lib)
        self.assertEqual(bad, [])
        teleported = [r for r in rows if r['result'] == 'PASS' and any(
            int(m.group(2)) < int(m.group(1)) for m in [ml.ROAD_COUNTS.search(r['ladder'])] if m)]
        self.assertTrue(teleported)
        self.assertEqual([r['entry'] for r in teleported if ml.played_pass(r)], [])
        for it in ml.chart_rows(self.lib, rows):
            for state, text in it['rung_states']:
                if state == 'passed':
                    m = ml.ROAD_COUNTS.search(text)
                    self.assertFalse(m and int(m.group(2)) < int(m.group(1)), text)


if __name__ == '__main__':
    unittest.main()
