# SPDX-License-Identifier: GPL-3.0-only
"""The playthrough report (tools/playthrough_report.py; PLAYTHROUGH-REPORT-FILES-73).

The session folders here are made the way tools/engine_smoke.py leaves them (logs/console.log, logs/steps.log,
logs/script-NAME.result, shots/*.png), their lines in the forms of the game's script executor
(engine/aga/src/aw_exec.c, aw_script.c), the go-to and use lines (aw_interact.c) and the stats gym (aw_gym.c): a run
that passes, one that fails at a timed-out wait, one that stalls, one whose station line breaks its rule, a harness
session without a script, and a refused script. Each is read into its row, and the batch into one summary and a CSV.
"""
import csv
import io
import os
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import playthrough_report as pr  # noqa: E402

SHOOT = 'gym/tour_shoot'
MOVE = 'gym/tour_movement'
PLACE_SEYDA = ('map seyda, Exterior, cell -2,-9 (Bitter Coast Region), local 266 36 74, global -10198 -71534 232, '
               'facing NE 045 P:0')
PLACE_LATER = 'map gym, Interior, cell "unknown", local -60 80 17, facing E 090 P:0'


def call_line(name, text):
    """The line number of TEXT in the library entry NAME (the origin a step of that call reports)."""
    lines = (ROOT / 'tests' / 'macros' / (name + '.awdbg')).read_text(encoding='utf-8').splitlines()
    return lines.index(text) + 1


def step(batch, k, n, state, secs, text, detail, name, line):
    return 'batch %s step %d/%d %s in %.1f s: %s%s at %s.awdbg:%d' % (batch, k, n, state, secs, text,
                                                                     ' (%s)' % detail if detail else '', name, line)


class Runs:
    """Session folders under one batch folder."""

    def __init__(self, base):
        self.base = Path(base)

    def run(self, folder, console=(), steps=(), results=None, shots=(), script=None):
        r = self.base / folder
        (r / 'logs').mkdir(parents=True)
        (r / 'shots').mkdir()
        (r / 'logs' / 'console.log').write_text(''.join(x + '\n' for x in console), encoding='utf-8')
        (r / 'logs' / 'steps.log').write_text(''.join(x + '\n' for x in steps), encoding='utf-8')
        for name, lines in (results or {}).items():
            (r / 'logs' / ('script-%s.result' % name.replace('/', '-'))).write_text(
                ''.join(x + '\n' for x in lines), encoding='utf-8')
        for shot, when in shots:
            p = r / 'shots' / shot
            p.write_bytes(b'\x89PNG\r\n\x1a\n')
            os.utime(p, (when, when))
        if script is not None:
            (r / 'script.txt').write_text(script, encoding='utf-8')
        return r


def day_time(epoch):
    return time.strftime('%H:%M:%S', time.gmtime(epoch))


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='playthrough-'))
        self.addCleanup(lambda: __import__('shutil').rmtree(self.tmp, True))
        self.runs = Runs(self.tmp / 'batch')
        self.t0 = 1765770000   # an epoch: the runs' stills and harness times are set from it

    # ---- the made runs ----
    def make_pass(self, folder='a-pass', jump_uses=10):
        line = call_line(MOVE, 'call gym/move_jump 10')
        console = ['dbgscript %s.awdbg started: 35 steps from awdbg/%s.awdbg' % (MOVE, MOVE),
                   step('dbgs1-1', 1, 35, 'completed', 0.1, 'dbg aw hors 0', '', MOVE, 19),
                   'Gym: logging to saves/gym-003.csv',
                   step('dbgs1-1', 20, 35, 'completed', 0.0, 'dbg gym jump 10', '', MOVE, line),
                   'Gym: jumping in place; dbg gym stop ends it.',
                   'Gym: jump, 10 of 10 jumps, %d skill uses, 14.2 s (done).' % jump_uses,
                   step('dbgs1-1', 23, 35, 'completed', 14.3, 'waitfor line "Gym: jump, 10 of 10 jumps, 10 skill '
                        'uses" timeout 1', 'line seen', MOVE, line),
                   'batch dbgs1-1 done: completed (35 completed, 0 failed, 0 timed-out, 0 hang, 0 cancelled, 0 '
                   'not-run) in 410.5 s',
                   'dbgscript %s.awdbg done: completed (35 of 35 steps ended, 0 not completed) in 410.5 s' % MOVE]
        steps = ['%s script %s sent (timeout 2700 s)' % (day_time(self.t0), MOVE),
                 '%s script %s: PASS after 411 s' % (day_time(self.t0 + 411), MOVE),
                 '%s smoke RESULT PASS script run' % day_time(self.t0 + 420)]
        return self.runs.run(folder, console, steps, shots=[('final.png', self.t0 + 420)])

    def make_failure(self, folder='b-failure'):
        line = call_line(SHOOT, 'call gym/ring_shoot 10 bow')
        fail = step('dbgs2-1', 26, 40, 'timed-out', 1.0, 'waitfor line "Gym: shoot, 10 of 10 shots, " timeout 1',
                    'not true after 1.0 s (timeout 1 s): map gym, scene gym, screen game, in play', SHOOT, line)
        console = ['dbgscript %s.awdbg started: 40 steps from awdbg/%s.awdbg' % (SHOOT, SHOOT),
                   step('dbgs2-1', 1, 40, 'completed', 0.1, 'dbg aw hors 0', '', SHOOT, 19),
                   'interact: done: reached: a signpost; at %s; full gameplay; route straight' % PLACE_SEYDA,
                   step('dbgs2-1', 23, 40, 'completed', 0.0, 'dbg gym shoot 10 bow', '', SHOOT, line),
                   'Gym: shoot, 7 of 10 shots, 3 hits, 4 missed, 3 stopped short, 0 lost, 3 Marksman uses, 0 other '
                   'skill uses, 0 partner resets (three shots in a row ended without a roll).',
                   step('dbgs2-1', 25, 40, 'completed', 20.0, 'waitfor line "Gym: shoot, " timeout 900', 'line seen',
                        SHOOT, line),
                   fail,
                   'Gym: the ring is in the gym (dbg gym first).',
                   'dbg tp id: at somewhere: %s' % PLACE_LATER,
                   'batch dbgs2-1 done: timed-out (25 completed, 0 failed, 1 timed-out, 0 hang, 0 cancelled, 14 '
                   'not-run) in 301.0 s',
                   'dbgscript %s.awdbg done: timed-out (26 of 40 steps ended, 1 not completed) in 301.0 s' % SHOOT]
        steps = ['%s script %s sent (timeout 3000 s)' % (day_time(self.t0), SHOOT),
                 '%s script %s: dbgscript %s.awdbg done: timed-out (26 of 40 steps ended, 1 not completed) in 301.0 '
                 's' % (day_time(self.t0 + 301), SHOOT, SHOOT),
                 '%s smoke RESULT FAIL script %s: dbgscript %s.awdbg done: timed-out' % (day_time(self.t0 + 305),
                                                                                       SHOOT, SHOOT)]
        shots = [('early.png', self.t0 + 10), ('near.png', self.t0 + 300),
                 ('script-%s-fail.png' % SHOOT.replace('/', '-'), self.t0 + 302), ('final.png', self.t0 + 305)]
        return self.runs.run(folder, console, steps, shots=shots)

    def make_stall(self, folder='c-stall'):
        hors = call_line(MOVE, 'call smoke/hors_new_game')   # a called macro's steps carry the call's line
        console = ['dbgscript %s.awdbg started: 35 steps from awdbg/%s.awdbg' % (MOVE, MOVE),
                   step('dbgs3-1', 1, 35, 'completed', 0.1, 'dbg aw hors 0', '', MOVE, hors),
                   step('dbgs3-1', 2, 35, 'completed', 9.0, 'waitfor line "walked out of the census office, at '
                        'Seyda Neen" timeout 120', 'line seen', MOVE, hors),
                   'Gym: in the stats gym. dbg gym or F2: the menu; dbg gym leave: back with every gain.']
        steps = ['%s script %s sent (timeout 2700 s)' % (day_time(self.t0), MOVE),
                 '%s smoke RESULT FAIL script %s: no end in 2760 s (map gym, screen game)' % (
                     day_time(self.t0 + 2760), MOVE)]
        shots = [('script-%s-no-end.png' % MOVE.replace('/', '-'), self.t0 + 2760)]
        return self.runs.run(folder, console, steps, shots=shots)

    def rows(self, *paths):
        rows, runs, results, missing = pr.report([str(p) for p in paths])
        return rows

    # ---- the rows ----
    def test_a_pass(self):
        (row,) = self.rows(self.make_pass())
        self.assertEqual(row['verdict'], 'PASSED')
        self.assertEqual((row['macro'], row['steps_ended'], row['steps'], row['seconds']), (MOVE, 35, 35, 410.5))
        self.assertEqual(row['run_result'], 'PASS script run')
        self.assertIn('gym log saves/gym-003.csv (tools/gym_reference.py check)', row['notes'])
        self.assertEqual((row['step'], row['still'], row['problems']), ('', '', ''))

    def test_every_row_lists_what_happened(self):
        # PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: what ended each rest and the box, dialogue and attack lines of dbg events,
        # in order, passed or not; the journal's Event lines and dbg rest's own lines are not among them
        happened = ['Event: Message box (by global script ex_dream; buttons 1: [Ok]; at %s; text: A dream.)' % PLACE_SEYDA,
                    'Event: Message box button (by global script ex_dream; pressed 1 of 1: [Ok]; at %s)' % PLACE_SEYDA,
                    'rest: ended: woken by a WakeUpPC from global script ex_dream after 2 of 8 hours; at %s' % PLACE_SEYDA,
                    'Event: Attack (attacker: ex_assassin, reference 9300, at local 1 2 3; cause: script dbattackScript\'s '
                    'StartCombat (run on ref 0, the actor ref 9300); placed by PlaceAtPC from global script '
                    'dbattackScript; at %s)' % PLACE_SEYDA]
        run = self.make_pass()
        log = run / 'logs' / 'console.log'
        lines = log.read_text(encoding='utf-8').splitlines()
        lines[3:3] = [happened[0], 'Event: Journal updated (id: A1_Dreams, index 1)', happened[1], happened[2],
                      'dbg rest: after: health 80/80; woken after 2 of 8 hours (a script\'s WakeUpPC); now 12:00',
                      happened[3]]
        log.write_text(''.join(x + '\n' for x in lines), encoding='utf-8')
        rows, runs, results, missing = pr.report([str(run)])
        self.assertEqual(rows[0]['verdict'], 'PASSED')
        self.assertEqual(rows[0]['happened'].split('\n'), happened)
        text = pr.summary(rows, runs, results, missing)
        self.assertIn('\n'.join('  happened: %s' % h for h in happened), text)
        (other,) = self.rows(self.make_failure())
        self.assertEqual(other['happened'], '')

    def test_a_failure_names_the_step_the_wait_what_was_seen_the_place_and_the_still(self):
        run = self.make_failure()
        (row,) = self.rows(run)
        self.assertEqual(row['verdict'], 'FAILED')
        self.assertEqual(row['step'], '26/40 timed-out')
        self.assertEqual(row['batch'], 'dbgs2-1')
        self.assertEqual(row['origin'], '%s.awdbg:%d' % (SHOOT, call_line(SHOOT, 'call gym/ring_shoot 10 bow')))
        self.assertEqual(row['waited_for'], 'Gym: shoot, 10 of 10 shots, ')
        self.assertEqual(row['seen'], 'map gym, scene gym, screen game, in play')
        # the last place before the failing step, never one printed after it
        self.assertEqual(row['place'], PLACE_SEYDA)
        # the called macro's own place rows (tests/macros/gym/ring_shoot.awdbg)
        self.assertEqual(row['macro_place'], 'map gym interior local -60 80 17 facing 90 tilt 0')
        # the harness's own still of this failure, though another was taken nearer in time
        self.assertEqual(Path(row['still']).name, 'script-gym-tour_shoot-fail.png')
        self.assertIn('done: timed-out', row['problems'])
        self.assertEqual((row['steps_ended'], row['steps'], row['seconds']), (26, 40, 301.0))
        # what the game printed during the failing wait and the step before it: the short end line it did print
        self.assertTrue(row['lines_near'].startswith('Gym: shoot, 7 of 10 shots, 3 hits'), row['lines_near'])

    def test_without_its_own_still_the_nearest_in_time(self):
        run = self.make_failure()
        (run / 'shots' / 'script-gym-tour_shoot-fail.png').rename(run / 'shots' / 'other.png')
        os.utime(run / 'shots' / 'other.png', (self.t0 + 900, self.t0 + 900))
        (row,) = self.rows(run)
        # the harness logged the script's end at t0 + 301: near.png (t0 + 300) is the nearest
        self.assertEqual(Path(row['still']).name, 'near.png')

    def test_a_stall(self):
        (row,) = self.rows(self.make_stall())
        self.assertEqual(row['verdict'], 'STALLED')
        self.assertEqual(row['step'], '2/35 completed, the last step that ended')
        self.assertEqual((row['waited_for'], row['seen']), ('', ''))
        self.assertEqual(row['place'], 'map gym (the stats gym)')
        # the place rows of the macro the step came from (tests/macros/smoke/hors_new_game.awdbg)
        self.assertEqual(row['macro_place'], 'map seyda exterior base region "Bitter Coast Region" local 0 0 64 '
                                             'facing 0 tilt 0')
        self.assertEqual(row['lines_near'], 'Gym: in the stats gym. dbg gym or F2: the menu; dbg gym leave: back '
                                            'with every gain.')
        self.assertEqual(Path(row['still']).name, 'script-gym-tour_movement-no-end.png')
        self.assertIn('no done line', row['problems'])
        self.assertIn('no end in 2760 s', row['run_result'])
        self.assertEqual(row['steps_ended'], 2)

    def test_a_hung_step_is_a_stall(self):
        run = self.make_pass('d-hang')
        log = run / 'logs' / 'console.log'
        text = log.read_text(encoding='utf-8').replace(
            'batch dbgs1-1 step 20/35 completed in 0.0 s: dbg gym jump 10',
            'batch dbgs1-1 step 20/35 hang in 120.0 s: dbg gym jump 10').replace(
            'done: completed (35 of 35 steps ended, 0 not completed)', 'done: hang (20 of 35 steps ended, 1 not '
            'completed)')
        log.write_text(text, encoding='utf-8')
        (row,) = self.rows(run)
        self.assertEqual((row['verdict'], row['step']), ('STALLED', '20/35 hang'))

    def test_a_station_line_that_breaks_its_rule_fails_the_run(self):
        (row,) = self.rows(self.make_pass(jump_uses=9))
        self.assertEqual(row['verdict'], 'FAILED')
        self.assertIn('jump: the Acrobatics uses are not the jumps (9 uses, 10 expected)', row['problems'])
        # the row names the station line, the step that waited for it, and that macro's place
        self.assertEqual(row['step_text'], 'Gym: jump, 10 of 10 jumps, 9 skill uses, 14.2 s (done).')
        self.assertEqual(row['origin'], '%s.awdbg:%d' % (MOVE, call_line(MOVE, 'call gym/move_jump 10')))
        self.assertEqual(row['macro_place'], 'map gym interior local 100 80 17 facing 90 tilt 0')
        self.assertEqual(Path(row['still']).name, 'final.png')
        # GYM-SHOOT-PARTNER-RESET-SHOTS-STOP-SHORT-74: the shooting line names its Marksman uses apart; a blow of the
        # partner's on the player's armour is one of the other uses and breaks nothing (0); a Marksman use past the hits
        # does (1); a line of v0.0.74-dev4 or before ("U skill uses") is judged by its one count as before (2, 3)
        lines = {0: 'Gym: shoot, 10 of 10 shots, 4 hits, 6 missed, 0 stopped short, 0 lost, 4 Marksman uses, 1 other '
                    'skill uses, 0 partner resets (done).',
                 1: 'Gym: shoot, 10 of 10 shots, 4 hits, 6 missed, 0 stopped short, 0 lost, 5 Marksman uses, 0 other '
                    'skill uses, 0 partner resets (done).',
                 2: 'Gym: shoot, 10 of 10 shots, 4 hits, 6 missed, 0 stopped short, 0 lost, 4 skill uses, 0 partner '
                    'resets (done).',
                 3: 'Gym: shoot, 10 of 10 shots, 4 hits, 6 missed, 0 stopped short, 0 lost, 5 skill uses, 0 partner '
                    'resets (done).',
                 4: 'Gym: cast, 20 of 20 tries, 6 succeeded, 6 skill uses, 1 restores (done).',
                 5: 'Gym: cast, 20 of 20 tries, 6 succeeded, 7 skill uses, 1 restores (done).',
                 6: 'Gym: fall, 6 of 6 falls, 4 hurt, 1 knocked down, 3 skill uses, 0 rests (done).',
                 7: 'Gym: fall, 6 of 6 falls, 4 hurt, 1 knocked down, 4 skill uses, 0 rests (done).'}
        breaks = pr.station_breaks(lines)
        self.assertEqual([(no, why.split(':')[0]) for no, why in breaks],
                         [(1, 'shoot'), (3, 'shoot'), (5, 'cast'), (7, 'fall')])
        problems = [why for _, why in breaks]
        self.assertIn('(5 uses, 4 expected)', problems[0])
        self.assertIn('(5 uses, 4 expected)', problems[1])
        self.assertIn('(7 uses, 6 expected)', problems[2])
        self.assertIn('(4 uses, 3 expected)', problems[3])

    def test_the_result_file_decides_the_steps_and_the_console_the_place(self):
        run = self.make_failure('e-quiet')
        log = run / 'logs' / 'console.log'
        lines = log.read_text(encoding='utf-8').splitlines()
        quiet = [x for x in lines if not x.startswith('batch ')]   # dbgscript --quiet: no step lines on the console
        log.write_text('\n'.join(quiet) + '\n', encoding='utf-8')
        res = run / 'logs' / 'script-gym-tour_shoot.result'
        res.write_text('\n'.join([x for x in lines if x.startswith(('dbgscript', 'batch '))] + ['end']) + '\n',
                       encoding='utf-8')
        (row,) = self.rows(run)
        self.assertEqual((row['verdict'], row['step']), ('FAILED', '26/40 timed-out'))
        self.assertEqual(row['waited_for'], 'Gym: shoot, 10 of 10 shots, ')
        self.assertTrue(row['place'])

    def test_an_until_names_its_condition(self):
        s = pr.ql.Step(0, pr.ql.STEP.match(step(
            'dbgs1-2', 9, 30, 'failed', 600.0, 'end', 'until line "goto: done: reached" tries 4: not true after 4 '
            'tries: map seyda, scene seyda, screen game, in play', 'quests/main/x', 50)))
        self.assertEqual(pr.waited_for(s), 'goto: done: reached')
        self.assertEqual(pr.seen_text(s), 'map seyda, scene seyda, screen game, in play')
        s = pr.ql.Step(0, pr.ql.STEP.match(step('dbgs1-2', 3, 30, 'failed', 0.0, 'assert journal A1_1_FindSpymaster '
                                                '= 14', 'assert failed: journal A1_1_FindSpymaster 1', 'q', 7)))
        self.assertEqual(pr.waited_for(s), 'journal A1_1_FindSpymaster = 14')
        self.assertEqual(pr.seen_text(s), 'journal A1_1_FindSpymaster 1')

    def test_a_refused_script_fails(self):
        run = self.runs.run('f-refused', ['dbgscript %s.awdbg refused: an empty step (nothing of it runs)' % SHOOT],
                            ['%s smoke RESULT FAIL script %s: dbgscript %s.awdbg refused: an empty step' % (
                                day_time(self.t0), SHOOT, SHOOT)])
        (row,) = self.rows(run)
        self.assertEqual(row['verdict'], 'FAILED')
        self.assertIn('refused: an empty step', row['problems'])

    def test_a_harness_session_without_a_script(self):
        head = '# tests/macros/sweep/bar_flap_meldor.session run by name (generated)\n'
        fail = 'batch a02 step 3/4 timed-out in 30.0 s: waitfor line flap timeout 30 (not true after 30.0 s ' \
               '(timeout 30 s): map bmmeldor, scene bmmeldor, screen game, in play)'
        run = self.runs.run('g-harness', ['batch a02 step 1/4 completed in 0.1 s: dbg tp id x', fail],
                            ['%s smoke RESULT FAIL batch a02: timed-out' % day_time(self.t0)],
                            shots=[('a.png', self.t0)], script=head)
        (row,) = self.rows(run)
        self.assertEqual((row['macro'], row['verdict'], row['step']), ('sweep/bar_flap_meldor', 'FAILED',
                                                                       '3/4 timed-out'))
        self.assertEqual(row['waited_for'], 'flap')
        run = self.runs.run('h-harness', [], ['%s smoke RESULT PASS' % day_time(self.t0)], script=head)
        (row,) = self.rows(run)
        self.assertEqual(row['verdict'], 'PASSED')
        run = self.runs.run('i-harness', [], ['%s smoke RESULT FAIL the game stopped taking commands: x' %
                                              day_time(self.t0)])
        (row,) = self.rows(run)
        self.assertEqual((row['macro'], row['verdict']), ('i-harness', 'STALLED'))

    def test_a_quest_macro_carries_the_ladders_verdict(self):
        q = 'quests/main/opening_seyda_to_caius'
        run = self.runs.run('j-quest', ['dbgscript %s.awdbg refused: an empty step' % q],
                            ['%s smoke RESULT FAIL script %s' % (day_time(self.t0), q)])
        (row,) = self.rows(run)
        self.assertTrue(row['notes'].startswith('QUEST RESULT FAIL'), row['notes'])

    def test_lines_as_a_real_run_printed_them(self):
        """Lines of a run of the main quest's opening (v0.0.74-dev3), as its console log and result file hold them."""
        q = 'quests/main/opening_seyda_to_caius'
        o = 'at %s.awdbg' % q
        ran = [
            'dbgscript %s.awdbg started: 155 steps from AWCTL:awdbg/%s.awdbg' % (q, q),
            'batch dbgs1-2 step 45/64 completed in 0.000 s: assert item bk_a1_1_caiuspackage = 1 (item '
            'bk_a1_1_caiuspackage: 1 carried) %s:147' % o,
            'interact: start: person caius cosades, reference 67647, base game, map bmcaius (Interior) at -9 -48 18; '
            'by auto, over the path grid',
            'batch dbgs1-2 step 46/64 completed in 0.000 s: dbg interact ref 67647 auto path %s:148' % o,
            'Long frame 901 ms f3398 stages: server 764 screen 130 ents 761',
            '  its files in order (ms into the frame): +8 levelup/settings.txt',
            'interact: done: dialogue opened: caius cosades (with Caius Cosades, reference 67647, disposition 50, '
            'was 50); at map bmcaius, Interior, cell "Balmora, Caius Cosades\' House", local 40 -57 34, facing W 281 '
            'P:8; full gameplay; route straight (the target nearer than the path grid)',
            'batch dbgs1-2 step 47/64 completed in 1.208 s: waitfor line "interact: done" timeout 300 (map bmcaius, '
            'scene bmcaius, screen dialogue, not in play) %s:149' % o,
            'batch dbgs1-2 step 48/64 completed in 0.000 s: waitfor line "interact: done: dialogue opened" timeout 1 '
            '(map bmcaius, scene bmcaius, screen dialogue, not in play) %s:150' % o,
            'Autodialogue: REFUSED: :: expected topic:NAME, link:NAME, choice:N or goodbye',
            'batch dbgs1-2 step 49/64 completed in 0.000 s: dbg autodialogue guided topic:report_to_caius_cosades '
            '%s:151' % o,
            'batch dbgs1-2 step 50/64 timed-out in 120.000 s: waitfor line "Autodialogue: done" timeout 120 (not '
            'true after 120.000 s (timeout 120.000 s): map bmcaius, scene bmcaius, screen dialogue, not in play) '
            '%s:152' % o,
            'batch dbgs1-2 step 51/64 not-run: waitfor line "Autodialogue: done: OK" timeout 1',
            'batch dbgs1-2 step 52/64 not-run: dbg autodialogue guided choice:1',
            'batch dbgs1-2 done: timed-out (41 completed, 0 failed, 1 timed-out, 0 hang, 0 cancelled, 14 not-run, '
            '8 skipped) in 156.399 s',
            'dbgscript %s.awdbg done: timed-out (126 of 155 steps ended, 15 not completed) in 234.294 s' % q]
        run = self.runs.run('k-real', ran, [
            '01:33:56 script %s sent (timeout 3600 s)' % q,
            '01:37:54 script %s: dbgscript %s.awdbg done: timed-out (126 of 155 steps ended, 15 not completed) in '
            '234.294 s' % (q, q),
            '01:38:08 smoke RESULT FAIL script %s: dbgscript %s.awdbg done: timed-out (126 of 155 steps ended, 15 '
            'not completed) in 234.294 s' % (q, q)],
            results={q: [x for x in ran if x.startswith(('dbgscript', 'batch '))] + ['end']},
            shots=[('final.png', self.t0), ('script-quests-main-opening_seyda_to_caius-fail.png', self.t0)])
        (row,) = self.rows(run)
        self.assertEqual((row['verdict'], row['step'], row['origin']), ('FAILED', '50/64 timed-out', q + '.awdbg:152'))
        self.assertEqual((row['steps_ended'], row['steps'], row['seconds']), (126, 155, 234.294))
        self.assertEqual(row['waited_for'], 'Autodialogue: done')
        self.assertEqual(row['seen'], 'map bmcaius, scene bmcaius, screen dialogue, not in play')
        self.assertEqual(row['place'], 'map bmcaius, Interior, cell "Balmora, Caius Cosades\' House", local 40 -57 '
                                       '34, facing W 281 P:8')
        # the refusal the command step before printed: the cause the wait never saw
        self.assertEqual(row['lines_near'], 'Autodialogue: REFUSED: :: expected topic:NAME, link:NAME, choice:N or '
                                            'goodbye')
        self.assertEqual(Path(row['still']).name, 'script-quests-main-opening_seyda_to_caius-fail.png')
        self.assertTrue(row['notes'].startswith('QUEST RESULT FAIL'), row['notes'])
        self.assertIn('not completed', row['run_result'])

    # ---- the batch ----
    def test_a_batch_folder_one_summary_and_its_csv(self):
        self.make_pass()
        self.make_failure()
        self.make_stall()
        out = self.tmp / 'report.txt'
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = pr.main([str(self.tmp / 'batch'), '--out', str(out)])
        self.assertEqual(code, 1)
        text = out.read_text(encoding='utf-8')
        self.assertEqual(text.splitlines()[0], 'Playthrough report: 3 macros in 3 session folders: 1 passed, '
                                               '1 failed, 1 stalled')
        self.assertEqual(buf.getvalue().strip(), text.splitlines()[0])
        self.assertIn('PASSED   gym/tour_movement (35 of 35 steps in 410.5 s)', text)
        self.assertIn('  waited for: Gym: shoot, 10 of 10 shots, ', text)
        self.assertIn('  place: %s' % PLACE_SEYDA, text)
        self.assertIn('STALLED  gym/tour_movement (2 of 35 steps)', text)
        rows = list(csv.DictReader(io.StringIO(out.with_suffix('.csv').read_text(encoding='utf-8'))))
        self.assertEqual([r['verdict'] for r in rows], ['PASSED', 'FAILED', 'STALLED'])
        self.assertEqual(list(rows[0].keys()), list(pr.COLUMNS))
        self.assertEqual(rows[1]['seen'], 'map gym, scene gym, screen game, in play')

    def test_the_reader_ships_and_its_page_says_how(self):
        import json
        files = set(json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')))
        self.assertLessEqual({'tools/playthrough_report.py', 'tests/test_playthrough_report.py'}, files)
        self.assertIn('tools/playthrough_report.py', (ROOT / 'tests/macros/README.md').read_text(encoding='utf-8'))

    def test_the_exit_codes(self):
        self.make_pass()
        with redirect_stdout(io.StringIO()):
            self.assertEqual(pr.main([str(self.tmp / 'batch')]), 0)
            self.assertEqual(pr.main([str(self.tmp / 'nothing-here')]), 2)
            self.assertEqual(pr.main([str(self.tmp / 'batch'), str(self.tmp / 'nothing-here')]), 1)
        buf = io.StringIO()
        with redirect_stdout(buf):
            pr.main([str(self.tmp / 'batch'), '--json'])
        self.assertIn('"verdict": "PASSED"', buf.getvalue())


    def test_the_segment_tables_give_each_row_its_frames_and_blows(self):
        """PLAYTHROUGH-REPORT-FILES-73: the frame and combat tables of dbg logtofile (engine/aga/src/aw_shotlog.c, as
        the session brings the game folder's logs/ out into game-logs/) give the run's rows their figures; a run
        without them leaves the columns empty and the summary says so."""
        r = self.make_pass()
        seg = r / 'game-logs' / 'gym__tour_movement'
        seg.mkdir(parents=True)
        (seg / 'frames.csv').write_text(
            'second,game_time,map,cell,local_x,local_y,local_z,facing,tilt,frames,fps,mean_frame_ms,worst_frame_ms,'
            'heap_used_bytes,free_fast_bytes\n'
            '1.00,16.8.427 09:05,seyda,CELL -2 -9,266,36,74,045,0,20,20.0,50.0,80.0,1024,9000000\n'
            '2.00,16.8.427 09:05,seyda,CELL -2 -9,300,40,74,045,0,10,10.0,100.0,400.0,1024,9000000\n'
            '3.00,16.8.427 09:06,gym,"INT 12 Gym, Ring",-60,80,17,090,0,30,30.0,33.3,40.0,1024,9000000\n',
            encoding='utf-8')
        (seg / 'combat.csv').write_text(
            'second,game_time,map,local_x,local_y,local_z,attacker,target,attack,outcome,critical,knockdown,damage,'
            'damage_to,chance,roll,target_fatigue,target_fatigue_max,target_health,target_health_max,target_state\n'
            '2.10,16.8.427 09:05,gym,-60,80,17,You,Gym partner,chop,hit,0,0,7.5,health,70,12,30,60,23,40,standing\n'
            '2.40,16.8.427 09:05,gym,-60,80,17,Gym partner,you,slash,miss,0,0,0.0,,40,77,,,,,\n'
            '2.70,16.8.427 09:05,gym,-60,80,17,Gym partner,you,thrust,hit,0,1,4.0,health,40,10,,,,,\n'
            '2.90,16.8.427 09:05,gym,-60,80,17,You,Gym partner,,down,,,,,,,,,,,\n', encoding='utf-8')
        bare = self.make_failure()
        rows, runs, results, missing = pr.report([str(self.runs.base)])
        row = next(x for x in rows if x['run'] == str(r))
        self.assertEqual(row['fps_mean'], '%.1f' % (60 / (20 * .05 + 10 * .1 + 30 * .0333)))
        self.assertEqual((row['fps_min'], row['worst_frame_ms']), ('10.0', '400.0'))
        self.assertEqual(row['slowest_second'], 'second 2.00 of gym__tour_movement: map seyda, cell CELL -2 -9, local '
                                                '300 40 74, facing 045, tilt 0, game time 16.8.427 09:05')
        self.assertEqual((row['blows'], row['hits'], row['damage_dealt'], row['damage_taken']), (3, 2, '7.5', '4.0'))
        other = next(x for x in rows if x['run'] == str(bare))
        self.assertEqual([other[c] for c in pr.TABLE_COLUMNS], [''] * len(pr.TABLE_COLUMNS))
        text = pr.summary(rows, runs, results, missing)
        self.assertIn('  frames: %s fps over the run, the slowest second 10.0 fps; the longest frame 400.0 ms at second '
                      '2.00 of gym__tour_movement' % row['fps_mean'], text)
        self.assertIn('  combat: 3 blows, 2 landed; 7.5 health dealt by the player, 4.0 taken', text)
        self.assertIn('  frames: no segment tables', text)
        listed = list(csv.DictReader(io.StringIO(pr.csv_text(rows))))
        self.assertEqual(next(x for x in listed if x['run'] == str(r))['fps_min'], '10.0')

if __name__ == '__main__':
    unittest.main()
