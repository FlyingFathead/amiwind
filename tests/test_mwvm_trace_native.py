# SPDX-License-Identifier: GPL-3.0-only
"""The bounded trace of one reference's script runs (NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74).

"chim actors ambient trace REF" writes, for that reference's script, what MenuMode, GetCurrentAIPackage, GetAIPackageDone
and GetPos returned to the script in each run, the locals it set and how the run ended, or why the tick passed it by
(aw_mwvm.c AW_MwvmTrace). A run's line equal to the last one is counted, not printed. Here a synthetic travel watch (as
Mehra Milo's script is: menu mode returns, done returns, package 1 sets travelNow, its end or Y past 1730 sets
travelDone) runs through the real interpreter on a file the builder's own compiler and writer made, twice placed, with
the host's answers on a schedule (tests/aga_mwvm_trace_test.c). Checked: the values as the opcodes returned them, the
locals set, a Wander with Y already past the line (nothing set: no success outside the travel), the menu's early
return, the far player's skip, the line at Y 1730 (not past it) and at 1731 (past it), the
repeats counted, nothing from the other placement, the budget's end, and the same locals tick by tick with the trace
on, off and cut short (a readout only). Synthetic data only; the native part runs in the Linux gate."""
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'
# src before tools (TEST-WORKER-SYSPATH-32): tools/mwad.py would otherwise shadow the src/mwad package
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]

from mwscript.gamedata import GameData  # noqa: E402
from mwscript.compiler import compile_program, bindings  # noqa: E402
from mwscript import awms  # noqa: E402
from test_mwscript import record, sub, scpt, glob, cell_exterior  # noqa: E402

TRACED, OTHER = 800, 801
SCRIPT = '''Begin TravelWatchTest
short travelDone
short travelNow
if ( MenuMode == 1 )
    return
endif
if ( travelDone == 1 )
    return
endif
if ( GetCurrentAIPackage == 1 )
    set travelNow to 1
    if ( GetAIPackageDone == 1 )
        set travelDone to 1
    elseif ( GetPos Y > 1730 )
        set travelDone to 1
    endif
    if ( travelDone == 1 )
        set WatchDone to ( WatchDone + 1 )
    endif
endif
End'''


def compiled():
    tmp = Path(tempfile.mkdtemp(prefix='aw-mwvm-trace-'))
    try:
        # the global it counts on is what makes it more than dead weight (an inert script is not bound)
        out = [record('TES3', sub('HEDR', b'\0' * 300)), glob('WatchDone', 's', 0), scpt('TravelWatchTest', SCRIPT),
               # an activator carries the script (its placements are bound in the file, as the lookout's are in
               # test_script_ai_package_done); the host answers the package queries, so no actor record is needed
               record('ACTI', sub('NAME', 'watch_test'), sub('SCRI', 'TravelWatchTest'))]
        out.append(cell_exterior(0, 0, [(TRACED, 'watch_test', (0, 0, 0)), (OTHER, 'watch_test', (16, 0, 0))]))
        (tmp / 'Morrowind.esm').write_bytes(b''.join(out))
        data = GameData().load(tmp)
        prog, comp = compile_program(data, None, handwritten=(), rooms={})
        raw, _ = awms.write(prog, comp, bindings(prog, comp), {'ops_per_run': 500})
        return raw
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class ScriptTraceNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from test_aga_native_source import NativeSourceTests
        raw = compiled()
        cls.runs = {}
        with tempfile.TemporaryDirectory(prefix='aw-mwvm-trace-native-') as tmp:
            tmp = Path(tmp)
            (tmp / 'test.awm').write_bytes(raw)
            sets, outs = [], {}
            for name, lines in (('on', 200), ('off', 0), ('short', 5)):
                outs[name] = tmp / ('%s.txt' % name)
                sets.append([str(outs[name]), str(tmp / 'test.awm'), str(TRACED), str(OTHER), str(lines)])
            case = cls('test_the_trace_changes_nothing')
            NativeSourceTests.compile_run(
                case, 'aga_mwvm_trace_test.c', [SRC / 'aw_mwvm.c'],
                cflags=['-Wall', '-fsanitize=address,undefined', '-fno-sanitize-recover=all'], argument_sets=sets)
            for name, path in outs.items():
                cls.runs[name] = path.read_text(encoding='ascii').splitlines()

    def trace(self, run='on'):
        return [l.split(' ', 2)[2] for l in self.runs[run] if l.startswith('T ')]

    def states(self, run):
        return [l for l in self.runs[run] if l.startswith('S ')]

    def test_the_trace_changes_nothing(self):
        for run in ('on', 'off', 'short'):
            self.assertIn('done', self.runs[run])
            self.assertIn('attached 2', self.runs[run])
        self.assertEqual(self.states('on'), self.states('off'))
        self.assertEqual(self.states('short'), self.states('off'))
        self.assertEqual(self.trace('off'), [])
        # the watch: nothing while it wanders, though Y is past the line; travelNow from the travel's first run,
        # travelDone once Y passed 1730 (tick 25); the other placement never
        self.assertEqual(self.states('off')[2], 'S 2 traced 0 0 other 0 0')
        self.assertEqual(self.states('off')[3], 'S 3 traced 0 1 other 0 0')
        self.assertEqual(self.states('off')[24], 'S 24 traced 0 1 other 0 0')
        self.assertEqual(self.states('off')[25], 'S 25 traced 1 1 other 0 0')

    def test_each_run_reads_as_the_opcodes_returned(self):
        lines = self.trace()
        # the Wander: the package read 0, nothing else asked or set
        self.assertEqual(lines[0], 'script f1 dt 0.250: menumode=0 package=0 end')
        self.assertEqual(lines[1], 'script f2 and on: the same again 2 times')
        self.assertRegex(lines[2], r'^script f4 dt 0\.250: menumode=0 package=1 local1=1 packagedone=0 getpos y=1700\.00 end$')
        self.assertRegex(lines[3], r'^script f5 dt 0\.250: .* getpos y=1705\.00 end$')
        # in the menu: MenuMode reads 1 and the script returns before anything else
        self.assertTrue(any(re.match(r'^script f19 dt 0\.250: menumode=1 return$', l) for l in lines), lines)
        # the player far away: the tick passes the script by
        self.assertTrue(any(re.match(r'^script f22 dt 0\.250: skipped, not active$', l) for l in lines), lines)
        # Y at the line is not past it; one unit more is
        at = next(l for l in lines if 'getpos y=1730.00' in l)
        self.assertNotIn('local0=1', at)
        past = next(l for l in lines if 'getpos y=1731.00' in l)
        self.assertRegex(past, r'getpos y=1731\.00 local0=1 end$')
        # done: every later run returns at once
        self.assertTrue(any(re.match(r'^script f27 dt 0\.250: menumode=0 return$', l) for l in lines), lines)

    def test_repeats_are_counted_and_the_other_placement_left_out(self):
        lines = self.trace()
        # standing short of the line (ticks 5 to 14): one line, then the count of the nine more
        self.assertIn('script f10 and on: the same again 9 times', lines)
        # the runs after the end: one line and its count, written when the trace stops
        self.assertTrue(lines[-1].startswith('script f') and 'the same again' in lines[-1], lines)
        # the other placement has no package: its runs would read package=-1, which the traced one never does
        self.assertFalse([l for l in lines if 'package=-1' in l], lines)

    def test_the_budget_ends_the_trace(self):
        lines = self.trace('short')
        self.assertEqual(len(lines), 6, lines)
        self.assertEqual(lines[-1], 'script trace: its line budget is used up, the trace stops')
        self.assertEqual(lines[:5], self.trace()[:5])



def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


def function(text, head):
    """The C definition starting at HEAD, to its closing brace at column 0."""
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


class AmbientTraceSourceTests(unittest.TestCase):
    """The actor side of the trace (aw_ambient.c): the console's command starts both parts with one reference and one
    budget, every think of that actor is read before and after, each reason a frame passes it by is told, and the
    readout writes nothing to the actor's slot or entity."""

    def test_the_command_starts_both_parts(self):
        ambient = code('aw_ambient.c')
        command = ambient[ambient.index('else if(!strcmp(a,"trace") && Cmd_Argc()>4){'):]
        command = command[:command.index('else if(!strcmp(a,"list")){')]
        self.assertIn('AW_MwvmTrace(atrace.ref>0?(uint32_t)ref:0,atrace.ref>0?lines:0,atrace_out);', command)
        self.assertIn('int lines=Cmd_Argc()>5?Q_atoi(Cmd_Argv(5)):2000;', command)
        self.assertIn('atrace.radius=Cmd_Argc()>6?(float)Q_atof(Cmd_Argv(6)):64;', command)

    def test_each_think_is_read_before_and_after_and_each_skip_told(self):
        ambient = code('aw_ambient.c')
        physics = function(ambient, 'void AW_AmbientPhysics(void) {')
        self.assertIn('atrace_think(s,"before",dt);AW_SPIKE_BEGIN(a0);st.thinks++;think(s,dt);atrace_think(s,"after",dt);',
                      physics)
        for why in ('its slot released (its entity freed or its reference changed)', 'beyond the actor range',
                    'another owner holds it (a companion, no think, hidden)', 'disabled', 'no slot holds it'):
            self.assertIn('atrace_skip("%s");' % why, physics)

    def test_the_readout_writes_nothing_to_the_actor(self):
        ambient = code('aw_ambient.c')
        body = function(ambient, 'static void atrace_think(slot_t *s,const char *when,float dt){')
        # no assignment to the slot or its entity, and none of the calls that move a walk on
        self.assertIsNone(re.search(r's->(?:\w+|\.|\[[^\]]*\]|->)*\s*(=(?!=)|\+\+|--|[-+*/|&]=)', body), body)
        for call in ('think(', 'travel_end(', 'release(', 'walk_frames(', 'SV_', 'AW_MwvmSetOrigin('):
            self.assertNotIn(call, body.replace('atrace_think(', ''))
        mwvm = code('aw_mwvm.c')
        run = function(mwvm, 'static int run(int k){')
        # in the interpreter every line written is behind the run's own flag
        self.assertEqual(run.count('trace_add('), run.count('if(tr){trace_add('), run)

    def test_every_package_end_names_its_reason(self):
        """NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: every travel, follow and escort end goes through package_end with
        its reason (counted, and the traced actor's "ai end" line); the walk's ends through travel_end's decision
        (AW_AmbientTravelEnd, driven in tests/aga_ambient_test.c); a fight, a death, a greeting and a followed actor that
        is not here are holds, told."""
        ambient = code('aw_ambient.c')
        self.assertNotRegex(ambient, r'travel_end\(s\)|follow_done\(s\)')
        walk = function(ambient, 'static void walk(slot_t *s,float dt) {')
        # a flyer's and a walker's last route point, and (v0.0.76) the straight leg strictly within its arrival
        self.assertEqual(walk.count('travel_end(s,AW_AMBIENT_END_ARRIVED);'), 3)
        # the old end rule's give-up after the obstacle check's rounds (v0.0.76): a flyer's, and a walker's (GROUND when
        # its last step waited for its ground); the ten stuck steps end no travel any more
        self.assertEqual(walk.count('travel_end(s,AW_AMBIENT_END_STUCK);'), 1)
        self.assertEqual(walk.count('travel_end(s,s->waited?AW_AMBIENT_END_GROUND:AW_AMBIENT_END_STUCK);'), 1)
        self.assertEqual(walk.count('AW_OBSTACLE_GIVE_UP'), 2)
        # the near end (AW_AmbientTravelNear: 2 s near the target), by its name
        self.assertEqual(walk.count('st.travels_near++;travel_end(s,AW_AMBIENT_END_PROXIMITY);return;}'), 1)
        self.assertNotIn('STUCK_STEPS){st.stuck++;travel_end', walk)
        end = function(ambient, 'static void travel_end(slot_t *s,int cause) {')
        self.assertIn('int why=AW_AmbientTravelEnd(cause,s->manual_walk,dx*dx+dy*dy+(flyer?dz*dz:0),'
                      'AW_AMBIENT_TRAVEL_ARRIVE);', end)
        self.assertLess(end.index('package_end(s,why,NULL);'), end.index('s->travel=2;'))
        done = function(ambient, 'static void follow_done(slot_t *s,int reason,const char *how) {')
        self.assertLess(done.index('package_end(s,reason,how);'), done.index('s->travel=2;'))
        # the kind package_end counts is read from s->travel, so it runs before the ended kind is written
        self.assertLess(done.index('package_end(s,reason,how);'), done.index('s->ended='))
        follow = function(ambient, 'static void follow_think(slot_t *s,float dt) {')
        for call in ('follow_done(s,AW_AMBIENT_END_DURATION,NULL);', 'follow_done(s,AW_AMBIENT_END_ARRIVED,NULL);'):
            self.assertIn(call, follow)
        # FOLLOW-DONE-READS-AS-TRAVEL-74: a followed actor that is not here is waited for (OpenMW aifollow.cpp), a hold
        # told on the trace, never an end
        absent = follow[follow.index('if(target_absent(t)){'):follow.index('VectorSubtract(t->v.origin,e->v.origin,d);')]
        self.assertIn('atrace_note(s,"held: the followed actor is not here, its follow waits");', absent)
        self.assertNotIn('follow_done(', absent)
        escort = function(ambient, 'static void escort_think(slot_t *s,float dt) {')
        for call in ('follow_done(s,AW_AMBIENT_END_DURATION,NULL);', 'follow_done(s,AW_AMBIENT_END_ARRIVED,NULL);'):
            self.assertIn(call, escort)
        self.assertIn('follow_done(s,AW_AMBIENT_END_INTERRUPTED,"the pursuit called off");',
                      function(ambient, 'static int pursue(edict_t *e,int on) {'))
        # a running package replaced, before the new one is set
        for head, by, new in (('int AW_AmbientTravel(edict_t *e,const float to[3]) {', 'a new travel', 's->travel=1;'),
                              ('int AW_AmbientFollow(edict_t *e,edict_t *target,float hours,const float *final) {',
                               'a follow', 's->travel=3;'),
                              ('int AW_AmbientPackage(edict_t *e,edict_t *target,int kind,float hours,const float *point,'
                               'long place) {', 'an escort', 's->travel=5;'),
                              ('int AW_AmbientWander(edict_t *e,int distance,int duration,int hour,const unsigned char '
                               'idle[8],int repeat) {', 'a wander', 's->travel=0;')):
            body = function(ambient, head)
            line = 'if(s->travel==1 || s->travel>=3)package_end(s,AW_AMBIENT_END_INTERRUPTED,"replaced by %s");' % by
            self.assertIn(line, body)
            self.assertLess(body.index(line), body.index(new))
        self.assertIn('if(s->travel==1 || s->travel>=3)package_end(s,AW_AMBIENT_END_INTERRUPTED,"its slot let go");',
                      function(ambient, 'static void release(slot_t *s,int give_back) {'))
        # counted per kind and reason; the trace line reads only an entity of the running world and writes no slot
        pend = function(ambient, 'static void package_end(slot_t *s,int reason,const char *how){')
        self.assertIn('st.ends[kind][reason]++;', pend)
        self.assertLess(pend.index('slots_world!=sv.worldmodel || s->e->free)return;'), pend.index('s->e->v.origin'))
        self.assertIsNone(re.search(r's->(?:\w+|\.|\[[^\]]*\]|->)*\s*(=(?!=)|\+\+|--|[-+*/|&]=)', pend), pend)
        self.assertIn('Con_Printf("  script package ends: %s\\n",b);', ambient)
        # the holds
        think = function(ambient, 'static void think(slot_t *s,float dt) {')
        self.assertIn('if(!s->fighting)atrace_note(s,fighting==2?"held: dead (a fight\'s body or placed dead), its package '
                      'stays as it was":', think)
        self.assertIn('if(!s->greeting){atrace_greeting(s,field(e,"aw_face_until",0)-(float)sv.time);', think)
        self.assertIn('if(s->greeting){atrace_greeting(s,0);', think)
        # the greeting holds a travel: its check comes before the walk, after the follow's and the escort's own thinks
        self.assertLess(think.index('if(s->travel==5){escort_think(s,dt);return;}'), think.index('aw_face_until'))
        self.assertLess(think.index('aw_face_until'), think.index('switch(s->state){'))

    def test_openmws_end_rule_is_a_shadow_on_every_script_travel(self):
        """NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: OpenMW's AiTravel end rule on our walker's path (aw_ambient.h
        AW_AmbientShadowTick, driven in tests/aga_ambient_test.c), diagnostics only: a note from the travel's start,
        a tick before each think, a record at its end, its replacement or the trace's end, the script and its quest
        from the script host; nothing it computes reaches the walk."""
        ambient = code('aw_ambient.c')
        physics = function(ambient, 'void AW_AmbientPhysics(void) {')
        self.assertLess(physics.index('if(s->travel==1)shadow_tick(s,dt);'), physics.index('think(s,dt);'))
        self.assertIn('note_start(s);', function(ambient, 'int AW_AmbientTravel(edict_t *e,const float to[3]) {'))
        tick = function(ambient, 'static void shadow_tick(slot_t *s,float dt){')
        self.assertIn('if(!n || AW_CombatSlotState(e,NULL))return;', tick)
        self.assertIn('field(e,"aw_face_until",0)>sv.time);', tick)
        # the shadow writes only its note: no slot field, no walk call
        for body in (tick, function(ambient, 'static void note_measure(slot_t *s,travel_note_t *n){')):
            self.assertIsNone(re.search(r's->(?:\w+|\.|\[[^\]]*\]|->)*\s*(=(?!=)|\+\+|--|[-+*/|&]=)', body), body)
            for call in ('travel_end(', 'follow_done(', 'stop_walk(', 'walk(', 'SV_LinkEdict('):
                self.assertNotIn(call, body)
        self.assertNotIn('shadow', function(ambient, 'static void travel_end(slot_t *s,int cause) {'))
        self.assertNotIn('note', function(ambient, 'static void walk(slot_t *s,float dt) {'))
        record = function(ambient, 'static int travel_record(slot_t *s,int reason,int final,char *out,int size){')
        self.assertIn('shadow_cells[AW_AmbientShadowCell(reason,r.openmw)]++;shadow_verdicts[r.verdict]++;', record)
        self.assertIn('r.verdict=AW_AmbientShadowVerdict(&n->w,reason,r.plane,r.half);r.left=n->w.timer;', record)
        self.assertIn('if(AW_AmbientShadowEarly(reason,r.verdict))shadow_early++;', record)
        self.assertIn('r.after=n->topic>=0 && r.before>=0?(long)AW_MwscriptQuestIndex(n->topic):-1;', record)
        self.assertIn('if(kind==0 && travel_record(s,reason,1,b,sizeof(b))){',
                      function(ambient, 'static void package_end(slot_t *s,int reason,const char *how){'))
        finish = function(ambient, 'static void atrace_finish(void){')
        self.assertIn('travel_record(&slots[i],AW_AMBIENT_NOT_ENDED,0,b,sizeof(b))', finish)
        self.assertIn('atrace_finish();atrace.ref=0;', ambient)
        self.assertIn('if(atrace.ref){atrace_same_out();atrace_finish();}', ambient)
        self.assertIn('aw_mwscript_travel_by=travel_by;', ambient)
        host = code('aw_mwhost.c')
        travel = host[host.index('case AWF_AITRAVEL:{'):host.index('case AWF_AIFOLLOW:{')]
        self.assertIn('if(aw_mwscript_travel_by)travel_origin(e,instance);', travel)
        origin = function(host, 'static void travel_origin(edict_t *e,int instance){')
        self.assertIn('int topic=AW_MwvmRunTopic(),known=', origin)
        self.assertIn('known?(long)host_journal_get(topic):-1,entry>=0?dialogue:NULL,entry);', origin)
        self.assertIn('if(!AW_DialResultOrigin(dialogue,sizeof(dialogue),&entry))entry=-1;', origin)
        # the dialogue answer is known exactly while its result script runs, in the window and in "dbg mwscript result"
        window = code('aw_dialwin.c')
        self.assertEqual(window.count('result_from(answer,topic);'), 2)
        for at in [n for n in range(len(window)) if window.startswith('result_from(answer,topic);', n)]:
            # 300: the result's transaction deal (DBG-GOLD-TRANSACTION-LOG-75) opens and closes between the two
            after = window[at:at + 300]
            self.assertLess(after.index('AW_MwscriptRunResult('), after.index('result_from(-1,-1);'), after)
        self.assertIn('(long)conv.answer[answer].entry', function(window, 'static void result_from(int answer,int topic){'))
        mwvm = code('aw_mwvm.c')
        run = function(mwvm, 'static int run(int k){')
        self.assertIn('run_topic=-1;', run)
        self.assertIn('run_topic=U16(pc);', run)
        self.assertIn('run_topic=topic;', run)


if __name__ == '__main__':
    unittest.main()
