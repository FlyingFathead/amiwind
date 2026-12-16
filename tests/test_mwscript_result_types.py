# SPDX-License-Identifier: GPL-3.0-only
"""The value the engine's script host hands back has the type the compiler gave the function (GETPCSLEEP-NOT-CARRIED-OUT-67).

The compiler (tools/mwscript/functions.py, codegen.py notyet) declares each function's result: 'f' a fraction, any
other a whole number; the script's comparisons and sums read the value as declared. The host (engine/aga/src/
aw_mwhost.c) writes result->f or result->i. A mismatch reads the other field's bits: GetPCSleep wrote a fraction until
v0.0.67, so a script's whole-number "GetPCSleep == 1" read 1065353216 and never held (the Dark Brotherhood attack of
Tribunal's dbAttackScript never came). This walks every host case and every "function==AWF_X" result of the host and
fails on any function whose result field is not the declared one.

The rest's side of the same bug: the hours of a rest pass over the frames (aw_wait.c AW_RestTick, called every frame from
host.c before the scripts run, also while the world is held under the window), so a script sees GetPCSleep 1 in at
least one frame of every rest (OpenMW 0.51 waitdialog.hpp getSleeping, timeadvancer.cpp); the rules themselves run
natively in tests/aga_wait_test.c (test_aga_native_source)."""
import re
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'tools', ROOT / 'src'):          # src first on the path (TEST-WORKER-SYSPATH-32)
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from mwscript.functions import FUNCTIONS  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


def field(ret):
    """The result field a declared return letter is read from."""
    return 'f' if ret == 'f' else 'i'


def host_results(text):
    """[(function names, the fields written)] of every host case group of TEXT that writes a result (its body up to the
    next case label or the end of its switch), and of every 'function==AWF_X' test followed by a result write."""
    out = []
    parts = re.split(r'((?:case AWF_\w+:\s*)+)', text)
    for k in range(1, len(parts), 2):
        labels = [m.lower() for m in re.findall(r'case AWF_(\w+):', parts[k])]
        body = re.split(r'\n\}\n', parts[k + 1] if k + 1 < len(parts) else '')[0]
        writes = set(re.findall(r'result->(i|f)\s*=', body))
        if writes:
            out.append((labels, writes))
    for m in re.finditer(r'function==AWF_(\w+)\)\s*\{?\s*result->(i|f)\s*=', text):
        out.append(([m.group(1).lower()], {m.group(2)}))
    return out


def mismatches(text):
    """The host results whose field differs from what the compiler declares: a lone function writing the other field,
    or a group writing a field none of its value functions declares, or missing one they declare."""
    bad = []
    for names, writes in host_results(text):
        declared = {n: FUNCTIONS[n].ret for n in names if n in FUNCTIONS}
        want = {field(r) for r in declared.values() if r != '-'}
        if len(names) == 1 and want and writes != want:
            bad.append((names[0], declared.get(names[0]), sorted(writes)))
        elif len(names) > 1 and want and (writes - want or want - writes):
            bad.append((','.join(names), sorted(declared.items()), sorted(writes)))
    return bad


class HostResultTypes(unittest.TestCase):
    def test_every_host_result_has_the_compilers_type(self):
        text = code('aw_mwhost.c')
        self.assertGreater(len(host_results(text)), 40)      # the walk reaches the host's cases
        self.assertEqual(mismatches(text), [])

    def test_the_walk_catches_the_old_getpcsleep(self):
        # the regression guard on the v0.0.66 form: a whole-number function written as a fraction fails
        old = 'switch(function){\n    case AWF_GETPCSLEEP:result->f=(float)AW_RestSleeping();return AW_MWVM_CALL_READ;\n}\n'
        self.assertEqual(mismatches(old), [('getpcsleep', 'l', ['f'])])
        self.assertEqual(FUNCTIONS['getpcsleep'].ret, 'l')
        self.assertIn('result->i=AW_RestSleeping();return AW_MWVM_CALL_READ;', code('aw_mwhost.c'))


def _sub(tag, data):
    if isinstance(data, str):
        data = data.encode('cp1252') + b'\0'
    return tag.encode('ascii') + struct.pack('<I', len(data)) + data


def _record(tag, *subs):
    payload = b''.join(subs)
    return tag.encode('ascii') + struct.pack('<III', len(payload), 0, 0) + payload


def _scpt(name, text):
    head = name.encode('cp1252').ljust(32, b'\0') + struct.pack('<5I', 0, 0, 0, 0, 0)
    return _record('SCPT', _sub('SCHD', head), _sub('SCTX', text.encode('cp1252')))


class SleepReadCompiles(unittest.TestCase):
    def test_getpcsleep_is_a_whole_volatile_read_carried_out(self):
        # the compiler's side (a synthetic master, no game data): GetPCSleep goes to the host as a whole-number value
        # (flags 0x80, no 0x40) and is carried out; reading it makes the script VOLATILE (v0.0.67: the hours of a rest
        # pass over a few frames without the state generation moving, so a quiet reader would sleep through them)
        from mwscript.gamedata import GameData
        from mwscript.compiler import compile_program
        from mwscript.codegen import SCRIPT_VOLATILE, SCRIPT_NOTYET
        from mwscript.functions import FUNCTION_NUMBERS
        from mwscript import awms
        text = ('Begin SleepWatch\nshort woke\nif ( GetPCSleep == 1 )\n\tif ( woke == 0 )\n\t\tWakeUpPC\n'
                '\t\tset woke to 1\n\tendif\nendif\nEnd SleepWatch\n')
        tmp = Path(tempfile.mkdtemp(prefix='aw-sleep-read-'))
        try:
            (tmp / 'Morrowind.esm').write_bytes(_record('TES3', _sub('HEDR', b'\0' * 300)) + _scpt('SleepWatch', text))
            data = GameData().load(tmp)
            _prog, compiled = compile_program(data, None)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        watch = next(c for c in compiled if c.name == 'SleepWatch')
        self.assertEqual(watch.notyet, [])
        self.assertFalse(watch.flags & SCRIPT_NOTYET)
        self.assertTrue(watch.flags & SCRIPT_VOLATILE)
        calls = [a for _, n, a in awms.decode(watch.code) if n == 'NOTYET']
        self.assertEqual([a[0] for a in calls], [FUNCTION_NUMBERS['getpcsleep'], FUNCTION_NUMBERS['wakeuppc']])
        self.assertEqual(calls[0][2], 0x80)                  # a value, a whole number, no numbers handed over
        self.assertEqual(calls[1][2], 0)                     # WakeUpPC: no value


class RestInterruption(unittest.TestCase):
    def test_a_rest_cut_short_brings_the_regions_creature(self):
        # REST-CUT-NO-CREATURE-67 (OpenMW 0.51 waitdialog.cpp onWaitingInterrupted, worldimp.cpp spawnRandomCreature):
        # before v0.0.67 nothing set aw_rest_spawn, so a rest cut short brought no creature. The engine's host sets it
        # to rest_creature: one pick of the sleep list at the player's level from the actor table, 220 units in front
        # of the player as a summon appears, its record's script attached; the interruption's line also goes to the log
        host = code('aw_mwhost.c')
        self.assertIn('aw_rest_spawn=rest_creature;', host)
        creature = host[host.index('static void rest_creature(const char *sleep_list){'):]
        creature = creature[:creature.index('\n}\n')]
        self.assertIn('#define REST_CREATURE_DISTANCE (220*0.25f)', host)
        self.assertIn('text=AW_ActorsLevelledText(sleep_list,key,&n,&hash)', creature)
        self.assertIn('place_spot(base,yaw,REST_CREATURE_DISTANCE,0,1,local);', creature)
        self.assertIn('AW_ActorsPlaceRow(key,local,yaw+180)?AW_ActorsSpawnVisitor(', creature)
        self.assertIn('AW_MwvmLevelledScript(hash,&script)', creature)
        wait = code('aw_wait.c')
        cut = wait[wait.index('    if(interrupted){'):]
        cut = cut[:cut.index('        return;\n    }')]
        self.assertIn('Con_Printf("rest: %s (after %ld of %ld h, sleep list %s)\\n"', cut)
        self.assertIn('if(aw_rest_spawn && rest_list[0])aw_rest_spawn(rest_list);', cut)


class DebugRestSleepScripts(unittest.TestCase):
    def test_dbg_rest_reports_the_sleep_scripts_outcome(self):
        # DBG-REST-73: dbg rest / dbg wait (aw_wait.c, tests/aga_wait_test.c) call the host around the hours: at the
        # start the WakeUpPC and placement counts and a watch on dbAttackScript's Random (counted, never changed:
        # tests/test_mwvm_forced_roll_native.py); at the report, a frame after the end, the counts again and the
        # script's own variables by name (LOCN, as OnPCHitMe): its roll dbchance, its chance othermod (Tribunal.esm
        # dbattackScript: othermod = 90/70/50/40/20 by playerLevel less attackmod, attackmod = attackonce x 10; it
        # attacks when dbchance <= othermod)
        host = code('aw_mwhost.c')
        self.assertIn('aw_rest_debug_scripts=sleep_report;', host)
        report = host[host.index('static void sleep_report(int phase){'):]
        report = report[:report.index('\n}\n')]
        self.assertIn('AW_MwvmWatchRandom(s);', report)
        self.assertIn('sleep_watch.wakes=wakeups;sleep_watch.places=places;', report)
        self.assertIn('if(!sleep_local(s,"dbchance",&roll) || !sleep_local(s,"othermod",&chance))', report)
        self.assertIn('roll<=chance?"at or under it: the assassin comes":"over it: no assassin this sleep"', report)
        self.assertIn('if(phase==2){AW_MwvmWatchRandom(-1);return;}', report)
        local = host[host.index('static int sleep_local('):host.index('static void sleep_report(')]
        self.assertIn('AW_LedgerNameHash(name)&0x3FFFFFFFu', local)
        self.assertIn('script_names_done();locn_now_script=-1;', local)
        vm = code('aw_mwvm.c')
        self.assertIn('if(watched_random>=0 && (int)in->script==watched_random){watched_draws++;watched_last=sp[-1].f;}',
                      vm)
        wait = code('aw_wait.c')
        self.assertIn('Cmd_AddCommand("aw_rest_hours",debug_rest_command);', wait)
        self.assertIn('Cmd_AddCommand("aw_wait_hours",debug_wait_command);', wait)
        start = wait[wait.index('static void debug_start(int sleeping)'):wait.index('static void debug_report(void)')]
        self.assertLess(start.index('if(!AW_RestOpen(bed)){'), start.index('rest_run(count);'))   # the window's path
        # DEBUG-ZERO-COST-DEFAULT-73: off, the frame's only work while no rest runs is one flag test; its report the
        # frame after the end. Fails on a tick that calls into the debug code every frame. Since
        # PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74 the flag is rest_after: set by a dbg rest's start and by every rest's end
        # (its end line), cleared once the frame after it has said them
        tick = wait[wait.index('void AW_RestTick(void)'):wait.index('static void rest_finish(int woken)\n{')]
        self.assertIn('if(!rest_running){if(rest_after)rest_after_frame();return;}', tick)
        self.assertEqual(tick.count('debug_abandon();'), tick.count('if(debug_rest)debug_abandon();'))
        after = wait[wait.index('static void rest_after_frame(void)'):wait.index('void AW_RestTick(void)')]
        self.assertIn('if(debug_rest){if(debug_due)debug_report();else debug_abandon();}', after)
        self.assertIn('rest_after=0;', after)
        self.assertIn('rest_after=1;', start)
        between = wait[wait.index('void AW_WaitTick(void) {'):]
        between = between[:between.index('if(!date_names_read)')]
        self.assertIn('if(debug_rest)debug_abandon();', between)


class RestEndCause(unittest.TestCase):
    """PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: every rest ends with one line naming its one cause (aw_rest.h; the causes a
    native run reaches are played in tests/aga_wait_test.c rest_end_lines). These are the paths it cannot reach."""

    def test_the_window_closed_by_other_code_is_its_own_cause_never_a_wakeuppc(self):
        wait = code('aw_wait.c')
        tick = wait[wait.index('void AW_RestTick(void)'):wait.index('static void rest_finish(int woken)\n{')]
        # before: rest_finish(1), the same end as a script's WakeUpPC
        self.assertIn('if(modal!=3){rest_stop=0;rest_finish(2);return;}', tick)
        self.assertNotIn('rest_finish(1)', tick)
        finish = wait[wait.index('static void rest_finish(int woken)\n{'):wait.index('void AW_RestPass(int many')]
        self.assertIn('rest_end.kind=woken==1?END_WAKEUP:woken?END_WINDOW:interrupted?END_WILDERNESS:full?END_FULL:'
                      'END_NOCLOCK;', finish)
        self.assertIn('rest_end.due=1;rest_after=1;', finish)
        line = wait[wait.index('static void rest_end_line(void)'):wait.index('static void rest_lost(void)')]
        self.assertIn('"rest: ended: the window closed by other code after %ld of %ld hour%s, not a WakeUpPC"', line)
        self.assertIn('"rest: ended: no clock after %ld of %ld hour%s"', line)
        self.assertIn('Con_Printf("; at %s\\n",place);', line)
        wake = wait[wait.index('int AW_RestWake(void){'):]
        self.assertIn('if(rest_running)rest_finish(1);else close_modal();', wake[:wake.index('\n}\n')])

    def test_the_game_left_during_the_hours_ends_the_rest_with_a_line(self):
        wait = code('aw_wait.c')
        lost = wait[wait.index('static void rest_lost(void)'):wait.index('static void rest_after_frame(void)')]
        self.assertLess(lost.index('if(rest_end.due)rest_end_line();'), lost.index('if(rest_running)'))
        self.assertIn('the game ended or was left after %ld of %ld hour%s; at no game', lost)
        tick = wait[wait.index('void AW_RestTick(void)'):wait.index('static void rest_finish(int woken)\n{')]
        self.assertLess(tick.index('rest_lost();'), tick.index('if(debug_rest)debug_abandon();'))
        between = wait[wait.index('void AW_WaitTick(void) {'):]
        between = between[:between.index('if(!date_names_read)')]
        self.assertLess(between.index('rest_lost();'), between.index('if(debug_rest)debug_abandon();'))

    def test_the_host_names_the_waker_and_the_placer_only_while_a_rest_listens(self):
        host = code('aw_mwhost.c')
        wake = host[host.index('case AWF_WAKEUPPC:{'):]
        wake = wake[:wake.index('return 1;}')]
        self.assertIn('if(AW_RestWatching())script_who(instance,who,sizeof(who));', wake)
        self.assertIn('if(AW_RestWakeBy(who)){wakeups++;AW_MwvmStateChanged();}', wake)
        self.assertNotIn('AW_RestWake()', wake)
        place = host[host.index('static int place_call('):]
        place = place[:place.index('\n}\n')]
        self.assertIn('if(made && (aw_event_placed || AW_RestWatching()))placed_tell(instance,&r,function);', place)
        creature = host[host.index('static void rest_creature(const char *sleep_list){'):]
        creature = creature[:creature.index('\n}\n')]
        self.assertIn('AW_RestPlaced(what,NULL,NULL);', creature)
        who = host[host.index('static void script_who(int instance,char *out,int capacity){'):]
        who = who[:who.index('\n}\n')]
        for words in ('"the engine"', '"script %s on reference %lu"', '"global script %s on reference %lu"',
                      '"global script %s"'):
            self.assertIn(words, who)


class RestHoursOverFrames(unittest.TestCase):
    def test_the_rest_ticks_every_frame_before_the_scripts(self):
        host = code('host.c')
        frame = host[host.index('aw_load_phase = "frame: ticks (save, intro, wait)";'):]
        tick = frame.index('        AW_RestTick();')
        self.assertNotIn('AW_ModalWorldFrozen', frame[frame.rindex('\n', 0, tick):tick + 20])   # not held with the world
        self.assertLess(tick, frame.index('AW_MwscriptTick('))
        self.assertIn('#include "aw_rest.h"', host)

    def test_getpcsleep_reads_the_hours_passing_not_the_open_window(self):
        wait = code('aw_wait.c')
        self.assertIn('int AW_RestSleeping(void){return modal==3 && rest_sleeping && rest_running;}', wait)
        run = wait[wait.index('static void rest_run(int wanted)'):wait.index('void AW_RestTick(void)')]
        self.assertNotIn('AW_ClockAdvance', run)              # Enter starts the hours, it does not pass them
        self.assertIn('rest_running=1;', run)
        tick = wait[wait.index('void AW_RestTick(void)'):wait.index('static void rest_finish(int woken)\n{')]
        self.assertIn('if(rest_done>=end){rest_finish(0);return;}', tick)   # the end comes a frame after the last hour
        self.assertIn('AW_ClockAdvance(3600000)', tick)
        wake = wait[wait.index('int AW_RestWake(void){'):]
        self.assertIn('if(rest_running)rest_finish(1);else close_modal();', wake[:wake.index('\n}\n')])


if __name__ == '__main__':
    unittest.main()
