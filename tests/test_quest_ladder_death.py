# SPDX-License-Identifier: GPL-3.0-only
"""The quest runs' answer to the player's death waits for the death box (MACRO-DEATH-CHECK-BEFORE-BOX-76).

Every quest macro answers a death with tests/macros/quests/main/stop_on_event.awdbg (on death call
quests/main/stop_on_event death). On v0.0.76-dev3 that handler read the screen at the death and asserted one second
later. The game draws the death box only once the body's fall has run, so the report read "game" and the run's verdict
could not say whether the box came. The tests here cover four things. The handler's own steps are played against the
engine's timing: the fall's length comes from the body's death group (engine/aga/src/aw_view.c death_seconds), and the
pause before the question follows it (aw_death_pause, 1.5 s by default, since v0.0.79); the fall
counts game time, at most 0.1 s a frame (host.c Host_FilterTime); the executor's sleep and wait count real time, and it
runs one such step a frame (aw_exec.c). At every frame rate the bound covers, the steps read the box. The v0.0.76-dev3
steps, kept here as they were, read the screen before the box came. The engine rules the bound rests on are read from
the source. The verdict (tools/quest_ladder.py Verdict.interrupted) names the outcome: the box up, no box within the
bound, or a screen read with no wait for it. The judge's own line for a failed step no stage decided gains that outcome
for a death and nothing else: every other such line stays as it was.
"""
import math
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / p) for p in ('tests', 'tools', 'src')]
import quest_ladder_data as qld  # noqa: E402
from quest_ladder_data import HANDLER, MadeRun, judge, script_lines  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'

# the handler's steps on v0.0.76-dev3 (cad533837), before the wait: the screen read at the death, the assert after a
# second (that run: the assert 1.217 s after the death, at 52 frames a second, the box drawn later)
DEV3_STEPS = [(20, 'dbg screen'), (21, 'sleep 1'),
              (22, 'echo quest run stopped: event $1, which this run has no answer for'),
              (23, 'assert screen stopped-by-$1')]

# the falls of the v0.0.76-dev3 build's bodies (its player-view/id1), (frames, seconds a frame): the assembled body (the
# default, aw_view.c body_anim = parts_anim; view/parts_hm.txt, parts_hf, parts_km, parts_wm "death:N:14:0.1282"),
# the baked bodies (progs/body/*.anm "death:N:2:1.0417", "death:N:5:0.4167", "death:N:2:1.6667"); with no body 1.5 s
FALLS = {'assembled body': (14, 0.1282), 'baked body of 2 frames': (2, 1.0417), 'baked body of 5 frames': (5, 0.4167),
         'baked body of 2 long frames': (2, 1.6667)}
NO_BODY = 1.5
LATE = 2                   # the frames after the death in which the body does not move yet (tests/test_death_camera.py)
PAUSE = 1.5                # aw_view.c aw_death_pause, its default: the seconds between the fall and the question
GAME_FRAME = 0.1           # host.c Host_FilterTime: a frame's game time, at most
# the frame times the bound is claimed for (52 fps: the v0.0.76-dev3 run at its death; 0.88 s: 34 frames, those
# before the body moves, the longest fall and its pause, inside 30 s)
FRAMES = (1 / 60, 1 / 52, 1 / 25, 1 / 10, 0.25, 0.5, 0.75, 0.88)


def fall_seconds(frames, step):
    """aw_view.c begin_death: (count - 1) x step of the body's death group, and the pause after it."""
    return (frames - 1) * step + PAUSE


def falls():
    return [(name, fall_seconds(*g)) for name, g in FALLS.items()] + [('no body', NO_BODY + PAUSE)]


def play(steps, fall, frame, box=True, words='death'):
    """STEPS (file line, text) as the executor plays a handler from the frame the death was seen: one step a frame, a
    sleep or a wait holding frames until its real time has run (aw_exec.c: age = realtime - started, the condition
    read first), the handler stopped at its first step that does not complete. The fall counts game time,
    min(FRAME, 0.1) a frame (aw_view_rules.c AW_DeathStep); once it has run the screen reads "death" (the box) or,
    with no BOX (no save to load and no retry), "menu". Returns what the report and the assert read, the step that
    ended the handler, its state and the real seconds since the death."""
    game = min(frame, GAME_FRAME)
    fall += LATE * game

    def screen(f):
        if f * game + 1e-9 < fall:
            return 'game'
        return 'death' if box else 'menu'
    f, out, skip, report, read = 0, '', False, None, None
    for no, text in steps:
        text = text.replace('$1', words)
        if skip:
            skip = text != 'end'
            if skip:
                continue
        if text.startswith('echo '):
            out = text[5:]
        elif text.startswith('if line '):
            skip = text[8:].strip('"') not in out
        elif text.startswith(('sleep ', 'waitfor ')):
            m = re.match(r'^(?:sleep ([0-9.]+)|waitfor screen (\S+)(?: timeout ([0-9.]+))?)$', text)
            bound = float(m.group(1) or m.group(3) or 60)
            start = f
            while True:
                if m.group(2) and screen(f) == m.group(2):
                    break
                if (f - start) * frame + 1e-9 >= bound:
                    if m.group(2):
                        return {'report': report, 'assert': read, 'ended': text, 'state': 'timed-out',
                                'screen': screen(f), 'seconds': f * frame}
                    break
                f += 1
        elif text == 'dbg screen':
            report = screen(f)
        elif text.startswith('assert screen '):
            read = screen(f)
            if read != text.split()[2]:
                return {'report': report, 'assert': read, 'ended': text, 'state': 'failed', 'screen': read,
                        'seconds': f * frame}
        f += 1
    raise AssertionError('the handler ended with no step that fails: the run would go on')


def handler_steps():
    return script_lines(HANDLER)


def reads_the_box(steps):
    """Whether STEPS read the box at every fall and frame time the bound covers."""
    return all(play(steps, fall, frame)['report'] == 'death' == play(steps, fall, frame)['assert']
               for _, fall in falls() for frame in FRAMES)


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='latin-1'), flags=re.S)


def body(text, start):
    at = text.index(start)
    depth, i = 0, text.index('{', at)
    while True:
        depth += {'{': 1, '}': -1}.get(text[i], 0)
        if depth == 0:
            return text[at:i + 1]
        i += 1


class HandlerTimingTests(unittest.TestCase):
    def test_the_handler_reads_the_death_box_at_every_frame_rate_its_bound_covers(self):
        for name, fall in falls():
            for frame in FRAMES:
                with self.subTest(body=name, fall=fall, frame=frame):
                    r = play(handler_steps(), fall, frame)
                    self.assertEqual((r['report'], r['assert'], r['state']), ('death', 'death', 'failed'), r)
                    self.assertTrue(r['ended'].startswith('assert screen stopped-by-death'), r)
                    self.assertLess(r['seconds'], 30 + 4 * frame, r)   # the bound, and the steps after the wait
        self.assertTrue(reads_the_box(handler_steps()))

    def test_the_dev3_steps_read_the_screen_before_the_box_came(self):
        # the handler's steps read as before give the early assert: the report at the death, the assert a second later,
        # both on "game" while the box came at 1.67 s
        self.assertFalse(reads_the_box(DEV3_STEPS))
        fall = fall_seconds(*FALLS['assembled body'])
        r = play(DEV3_STEPS, fall, 1 / 52)
        self.assertEqual((r['report'], r['assert']), ('game', 'game'), r)
        self.assertLess(r['seconds'], fall)
        self.assertEqual(play(handler_steps(), fall, 1 / 52)['assert'], 'death')

    def test_a_death_with_no_box_fails_at_the_wait_naming_the_screen(self):
        # no save to load and no retry: the fall ends on the main menu (aw_view.c choose(AW_DEATH_MENU)), never a pass
        for name, fall in falls():
            with self.subTest(body=name):
                r = play(handler_steps(), fall, 1 / 52, box=False)
                self.assertEqual((r['state'], r['screen'], r['report']), ('timed-out', 'menu', None), r)
                self.assertEqual(r['ended'], 'waitfor screen death timeout 30')
                self.assertGreaterEqual(r['seconds'], 30)

    def test_an_event_other_than_a_death_is_not_waited_for(self):
        r = play(handler_steps(), 100, 1 / 52, words='arrest')   # (no fall: the screen stays the game's)
        self.assertEqual(r['ended'], 'assert screen stopped-by-arrest')
        self.assertLess(r['seconds'], 1)

    def test_the_bound_is_the_handlers_and_covers_the_longest_fall(self):
        waits = [t for _, t in handler_steps() if t.startswith('waitfor screen death')]
        self.assertEqual(waits, ['waitfor screen death timeout 30'])
        longest = max(fall for _, fall in falls())
        self.assertAlmostEqual(longest, 3.1667, places=3)
        frames = LATE + math.ceil(longest / GAME_FRAME - 1e-9)
        self.assertEqual(frames, 34)
        self.assertLessEqual(frames * max(FRAMES), 30)
        steps = [t for _, t in handler_steps()]
        self.assertLess(steps.index('waitfor screen death timeout 30'), steps.index('dbg screen'))
        self.assertEqual(steps[-1], 'assert screen stopped-by-$1')
        self.assertNotIn('sleep 1', steps)


class EngineRulesTests(unittest.TestCase):
    """The rules the bound rests on, as the engine has them."""

    def test_the_fall_is_the_bodys_death_group_or_one_and_a_half_seconds(self):
        part = body(code('aw_view.c'), 'static float death_seconds(void) {')
        self.assertIn('if(body_model && g->present && g->count>1)return (g->count-1)*g->step;', part)
        self.assertIn('return 1.5f;', part)
        self.assertIn('AW_DeathBegin(&death,death_seconds(),death_pause(),retry,saved);', code('aw_view.c'))
        self.assertIn('static cvar_t death_pause_cvar={"aw_death_pause","%.1f",true};' % PAUSE,
                      (SRC / 'aw_view.c').read_text(encoding='utf-8'))

    def test_the_box_comes_when_the_fall_has_run_in_the_frames_game_time(self):
        step = body(code('aw_view_rules.c'), 'int AW_DeathStep(aw_death_t *d,float dt,int body) {')
        self.assertIn('d->time+=dt;', step)
        self.assertIn('if(d->lain)d->lying+=dt;', step)
        self.assertIn('if(d->stage==AW_DEATH_FALLING && d->lain && d->lying>=d->pause)d->stage=d->count?AW_DEATH_ASK:'
                      'AW_DEATH_MAIN_MENU;', step)
        frame = body(code('aw_view.c'), 'void AW_ViewFrame(void) {')
        self.assertIn('float dt=(float)host_frametime;', frame)
        self.assertIn('else if(dead && !acted && !(death.stage==AW_DEATH_FALLING && AW_ModalWorldFrozen()) &&\n'
                      '            AW_DeathStep(&death,dt,death_body())==AW_DEATH_MAIN_MENU && !death_arena)choose(AW_DEATH_MENU);',
                      frame)
        host = re.sub(r'\s+', ' ', code('host.c'))
        self.assertIn('if (host_frametime > 0.1) host_frametime = 0.1;', host)

    def test_the_screen_reads_death_while_the_box_stands(self):
        self.assertIn('int AW_DeathBoxShown(void) {return death.stage==AW_DEATH_ASK && key_dest==key_game;}',
                      code('aw_view.c'))
        self.assertIn('if(aw_death_box_up && aw_death_box_up())return "death";', code('aw_remote.c'))

    def test_the_executors_sleep_and_wait_count_real_time(self):
        exec_c = code('aw_exec.c')
        self.assertIn('double age=realtime-s->started;', exec_c)
        self.assertIn('if(s->kind==AW_EXEC_SLEEP){\n        if(age>=s->seconds)step_end(AW_EXEC_COMPLETED,NULL);',
                      exec_c)
        self.assertIn('if(age>=s->seconds){\n        snprintf(why,sizeof(why),"not true after %s s (timeout %s s): %s"',
                      exec_c)


class DeathVerdictTests(unittest.TestCase):
    """What the verdict says of a death the run has no answer for, from the handler's own lines."""
    LEG6 = ('waitfor line "goto: done" timeout 900', 6)

    def verdict(self, run):
        v, line = judge(run.log())
        self.assertIsNotNone(v, 'no run read')
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 2 '), '\n'.join(v.lines()))
        self.assertIn('leg 6 of 9', line)
        return line

    def test_the_box_up_is_named_with_its_buttons(self):
        line = self.verdict(MadeRun(change={self.LEG6: {'event': 'death'}}))
        self.assertIn('interrupted by death, which the run has no answer for: died, the death box up (buttons load, '
                      'menu)', line)

    def test_a_box_that_never_came_is_its_own_failure(self):
        run = MadeRun(change={self.LEG6: {'event': 'death'}})
        run.game['death_box'] = None      # no save to load and no retry: the main menu
        line = self.verdict(run)
        self.assertIn('interrupted by death, which the run has no answer for: died, the death box did not appear '
                      'within 30 s (screen menu)', line)
        self.assertNotIn('death box up', line)

    def test_the_dev3_steps_are_named_a_read_with_no_wait(self):
        read = qld.script_lines
        with mock.patch.object(qld, 'script_lines', lambda path: DEV3_STEPS if path == HANDLER else read(path)):
            line = self.verdict(MadeRun(change={self.LEG6: {'event': 'death'}}))
        self.assertIn('interrupted by death, which the run has no answer for: died, the screen read with no wait for '
                      'the death box (screen game)', line)

    def test_another_event_keeps_its_words(self):
        line = self.verdict(MadeRun(change={self.LEG6: {'event': 'arrest'}}))
        self.assertIn('interrupted by arrest, which the run has no answer for', line)
        self.assertNotIn('died', line)


def outside(lines):
    """LINES with the stage armdagger's marks taken out: the judge's loop stops at a stage the run does not show (as
    with a log of v0.0.76-dev3, made before that stage), and a failed step after it is judged by the judge's own line
    (tools/quest_ladder.py Verdict.judge: "step failed: ...", outside the ladder)."""
    return [x for x in lines if 'echo ladder armdagger:' not in x and not x.startswith('ladder armdagger')]


def no_handler(lines):
    """LINES with the handler's run taken out and the waiting step failed by its own timeout instead."""
    out, skip = [], False
    for x in lines:
        skip = skip or x.startswith('batch q1 event ')
        if skip:
            skip = not (x.startswith('batch q1.on-') and ' done: ' in x)
            continue
        timeout = r' (not true after 900.000 s (timeout 900.000 s): the lines since the step before)\1'
        out.append(re.sub(r' \(handler [^)]*\)( at )', timeout, x))
    return out


class JudgesOwnLineTests(unittest.TestCase):
    """The judge's line for a failed step no stage decided gains the death's outcome and nothing else: every other such
    line stays as it was, character for character."""
    LEG6 = DeathVerdictTests.LEG6
    STEP = 'QUEST RESULT FAIL (stage road, outside the ladder): step failed: waitfor line "goto: done" timeout 900 ('

    def line(self, lines):
        v, line = judge(lines)
        self.assertIsNotNone(v, 'no run read')
        return line

    def test_a_failed_wait_with_no_handler_is_the_line_as_before(self):
        for event in ('death', 'arrest'):
            with self.subTest(event=event):
                line = self.line(no_handler(outside(MadeRun(change={self.LEG6: {'event': event}}).log())))
                self.assertEqual(line, self.STEP + 'not true after 900.000 s (timeout 900.000 s): the lines since the '
                                                   'step before)')

    def test_an_event_other_than_a_death_adds_nothing(self):
        for event in ('arrest', 'levelup'):
            with self.subTest(event=event):
                line = self.line(outside(MadeRun(change={self.LEG6: {'event': event}}).log()))
                self.assertEqual(line, self.STEP + 'handler quests/main/stop_on_event step 6/6 failed: assert screen '
                                                   'stopped-by-%s)' % event)

    def test_a_death_adds_its_outcome(self):
        line = self.line(outside(MadeRun(change={self.LEG6: {'event': 'death'}}).log()))
        self.assertEqual(line, self.STEP + 'handler quests/main/stop_on_event step 6/6 failed: assert screen '
                                           'stopped-by-death): interrupted by death, which the run has no answer for: '
                                           'died, the death box up (buttons load, menu)')


if __name__ == '__main__':
    unittest.main()
