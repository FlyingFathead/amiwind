# SPDX-License-Identifier: GPL-3.0-only
"""A rest until healed after each fight, and a walk that fights back when it is attacked (PLAYTHROUGH-HEALTH-CHECK-REST-77).

Seen: an automated playthrough walked on hurt after its fights, and a rest asked by hand was refused while an enemy
was near; on the Pi, on the v0.0.77-dev4 image, a cliff racer attacked the player during a `dbg goto` route walk on
Molag Amur (cell 0,-2, global 1417 -12689 2196) and the walk went on without fighting back.

The change, in the engine:
- `dbg autorest on / off / status` (engine/aga/src/aw_fight.c, its steps aw_fight_rules.c AW_AutorestStep): after each
  fight of the player's, the rest window's own Until Healed (aw_wait.c AW_RestHealedBegin: the window opened from code
  with its refusals and lines, its H key's hours begun as the H key begins them, the report the frame after the end);
  nothing restored by the command itself. Enemies near: asked again once none is near. `dbg rest healed` is the same
  rest by hand.
- a `dbg goto` / `dbg interact` walk holds when an actor fights the player within the actors processing range
  (aw_interact_rules.c AW_InteractFightBackDue), starts `dbg fightallhostiles once` (aw_fight.c AW_FightBackStart),
  leaves the move to the fight while it runs, holds for dbg autorest's rest, then goes on from where the player stands
  with its clocks and the step executor's moved on by the time held; dbg stucktest's automatic watch leaves it alone.

Round 2 (the review of ec750c5199): healed is the live health against its maximum, never the hours passed (an
Endurance of 0 restores no health an hour: "no progress"); how a fight's recovery ended is kept apart from its number
(aw_fight.h AW_AutorestRecovery), so a walk never travels on hurt after a rest that was refused, given up or did not
come in time: it ends failed with the reason, no point or leg after it; the step executor's clocks are held while the
walk holds, as the time passes (aw_menudelay.h AW_ScriptHold), not credited at the release.

The behaviour runs natively, on frames: tests/aga_goto_test.c fightback_recovery_checks (dbg autorest's rules and the
walk's hold together, the rest's hours by the rest window's own rules: only Wait offered, enemies near past 300 s,
Endurance 0, a rest past 360 s, a level-up; no step on hurt after each), tests/aga_exec_test.c part 14 (a waitfor and
a batch with 2 s left, held 5 s, keep their 2 s; the release-only credit as the control that times out),
tests/aga_menudelay_test.c (the held clock's hold over frames), tests/aga_fight_test.c (the switch's words and steps),
tests/aga_wait_test.c (dbg rest healed and AW_RestHealedBegin, NOT healed at Endurance 0). Here only the wiring in the
source that the native fixtures do not link (aw_fight.c and aw_interact.c are engine-only): that the engine calls those
rules and does what they return. The first checks fail on the v0.0.77-dev4 tree (53894f169), which has none of it; the
round-2 ones on ec750c5199."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def function(text, head, end='\n}\n'):
    start = text.index(head)
    return text[start:text.index(end, start) + len(end)]


class TheRestAfterAFight(unittest.TestCase):
    def setUp(self):
        self.fight = uncommented(code('aw_fight.c'))
        self.wait = uncommented(code('aw_wait.c'))

    def section(self):
        start = self.fight.index('static int autorest_on(void){return ar.on;}')
        return self.fight[start:self.fight.index('static void fight_frame(void){', start)]

    def test_the_rest_is_the_windows_own_until_healed(self):
        begin = function(self.wait, 'int AW_RestHealedBegin(char *why,int size)')
        # the window opened with its refusals, its Until Healed's hours, begun as its H key begins them
        self.assertIn('if(!AW_RestOpen(0)){', begin)
        self.assertIn('rest_run(rest_until);', begin)
        self.assertLess(begin.index('if(!AW_RestOpen(0)){'), begin.index('rest_run(rest_until);'))
        self.assertIn('if(!rest_sleeping){', begin)   # where the window offers only Wait: no wait instead
        self.assertIn('debug_rest=3;', begin)         # reported the frame after its end, as dbg rest is
        for restore in ('AW_RestRestore', 'rest_store', 'v.health=', 'current['):
            self.assertNotIn(restore, begin, restore)
        # dbg rest healed: the same hours by hand
        start = function(self.wait, 'static void debug_start(int sleeping)')
        self.assertIn('count=rest_until;', start)
        self.assertIn('!Q_strcasecmp(Cmd_Argv(1),"healed")', start)

    def test_nothing_is_restored_by_the_switch(self):
        section = self.section()
        self.assertIn('AW_RestHealedBegin(why,sizeof(why))', section)
        for write in (r'v\.health\s*=(?!=)', r'current\[\d\]\s*=(?!=)', r'AW_RestRestore', r'AW_LevelupRestore',
                      r'aw_levelup restore'):
            self.assertIsNone(re.search(write, section), write)

    def test_off_costs_one_pointer_test(self):
        arm = [l for l in self.fight.splitlines() if l.startswith('static void arm(void){')]
        self.assertEqual(len(arm), 1)
        self.assertIn('autorest_on()?frame:NULL;', arm[0])
        frame = function(self.fight, 'static void frame(void){')
        self.assertIn('if(ar.on)autorest_frame();', frame)
        self.assertLess(frame.index('if(fight.on)fight_frame();'), frame.index('if(ar.on)autorest_frame();'))
        reset = function(self.fight, 'static void fight_reset(int new_game){')
        self.assertIn('memset(&ar,0,sizeof(ar));', reset)
        self.assertIn('Cmd_AddCommand("aw_autorest",autorest_command);', self.fight)

    def test_the_fight_back_is_fightallhostiles_once(self):
        start = function(self.fight, 'int AW_FightBackStart(char *why,int size,unsigned *owned){')
        self.assertIn('char once[]="once"', start)
        self.assertIn('AW_FightArgs(AW_FIGHT_CMD_ALL,1,argv,&a,said,sizeof(said))', start)
        self.assertIn('start(&a);', start)
        self.assertIn('if(fight.on)return 1;', start)   # a fight already running takes the attacker
        # ... and is never the walk's own (its end on the real glue: tests/test_fightback_glue.py)
        self.assertLess(start.index('if(owned)*owned=0;'), start.index('if(fight.on)return 1;'))
        self.assertIn('fight.walk=1;\n    if(owned)*owned=fight.serial;', start)

    def test_healed_is_read_from_the_live_health(self):
        # round 2: the step is given the live health against the current maximum and the hours apart; the rule that
        # judges them (no progress at Endurance 0, never healed) is aga_fight_test.c's and aga_goto_test.c's
        frame = function(self.fight, 'static void autorest_frame(void){')
        self.assertIn('v.full=AW_RestHealedAllHours();', frame)
        self.assertIn('v.injured=ar_injured(p);v.health_now=p->v.health;v.health_at_ask=ar.health_at_ask;v.end=ar.end;', frame)
        self.assertIn('ar.end=AW_AutorestEnd(ar.end,act);', frame)
        self.assertLess(frame.index('ar.state=AW_AutorestStep(ar.state,&v,&act);'),
                        frame.index('ar.end=AW_AutorestEnd(ar.end,act);'))
        self.assertIn('static int ar_injured(edict_t *p){return p->v.health<aw_character.maximum[0];}', self.fight)
        ask = function(self.fight, 'static void ar_ask(edict_t *p){')
        self.assertIn('ar.state=AW_AutorestAsked(r,&ar.end);', ask)
        self.assertNotIn('AW_RestHealedFull', self.fight + self.wait)   # the hours alone never read as healed
        self.assertNotIn('AW_AutorestOwed', self.fight)                  # the number alone never read as the outcome
        report = function(self.wait, 'static void debug_report(void)')
        self.assertIn('if(b.health<b.health_max)', report)
        # round 4: at its maximum before the level-up box's choices, no verdict (the controller's line is the outcome)
        self.assertIn('else if(debug_level_up)', report)
        self.assertLess(report.index('if(b.health<b.health_max)'), report.index('else if(debug_level_up)'))


class TheWalkFightsBack(unittest.TestCase):
    def setUp(self):
        self.glue = uncommented(code('aw_interact.c'))

    def test_asked_first_in_every_frame_of_a_run(self):
        frame = function(self.glue, 'static void ix_frame(usercmd_t *cmd){')
        self.assertIn('if(fb_hold(cmd))return;', frame)
        self.assertLess(frame.index('if(fb_hold(cmd))return;'), frame.index('if(down_hold(cmd))return;'))
        self.assertLess(frame.index('if(fb_hold(cmd))return;'), frame.index('if(box_hold(cmd))return;'))

    def test_each_frame_does_what_the_rule_says(self):
        # the decision is aw_interact_rules.c AW_InteractFightBackStep, run on frames in aga_goto_test.c; here the glue
        # feeds it the live recovery and does each act: only WALK lets the walk's own frame go on, a STOP ends the run
        hold = function(self.glue, 'static int fb_hold(usercmd_t *cmd){')
        self.assertIn('v.recovery=AW_AutorestRecovery(&request,&v.injured,NULL,0);', hold)
        self.assertIn('act=AW_InteractFightBackStep(&v,&why);', hold)
        self.assertIn('case AW_IX_FB_WALK:return 0;', hold)
        self.assertIn('fb_stop(why,was,e,k);', hold)
        self.assertIn('if(!AW_InteractFightBackMoves(act))cmd->forwardmove=cmd->sidemove=cmd->upmove=0;', hold)
        self.assertLess(hold.index('v.recovery=AW_AutorestRecovery('), hold.index('act=AW_InteractFightBackStep('))
        stop = function(self.glue, 'static void fb_stop(int why,int was,int e,int k){')
        self.assertLess(stop.index('fb_off();'), stop.index('fail("interrupted"'))
        # died (fight, rest), the box, expired, hurt, blocked; round 3: kept (no room), failed (given up before)
        self.assertEqual(stop.count('fail("interrupted"'), 8)
        fight = function(self.glue, 'static void fb_fight(edict_t *p,const char *who,float d,unsigned long r,usercmd_t *cmd){')
        self.assertIn('AW_FightBackStart(why,sizeof(why),&fb.fighter)', fight)
        self.assertIn('if(was==FB_OFF)fb_begin();', fight)
        attacker = function(self.glue, 'static const char *fb_attacker(edict_t *p,int setting_out,float *distance,'
                                       'unsigned long *reference){')
        self.assertIn('AW_InteractFightBackDue(walking,same,alive,keys,d,water,p->v.waterlevel>=1,fb_kept(r))', attacker)
        self.assertIn('walking=setting_out || fb_walking() ||', attacker)
        self.assertIn('who=fb_attacker(p,0,&d,&r);', hold)
        # round 5: a way about to set out reads who fights him as a walking frame does, and fights back first
        view = function(self.glue, 'static void fb_set_out_view(aw_ix_fb_view_t *v,unsigned long *request,char *why,'
                                   'int size,fb_foe_t *foe){')
        self.assertIn('f.who=fb_attacker(p,1,&f.d,&f.r);', view)
        self.assertIn('v->fighting_kept=fb_all_kept(p);', view)
        sets = function(self.glue, 'static int fb_sets_out(const char *way){')
        self.assertIn('if(act==AW_IX_FB_START_FIGHT && p && foe.who){fb_fight_first(p,way,&foe);return 0;}', sets)
        self.assertLess(sets.index('fb_fight_first('), sets.index('if(act!=AW_IX_FB_STOP)return 1;'))

    def test_no_leg_sets_out_hurt(self):
        # a point reached with a point, a leg or a FIND after it asks the same rule before the next leg is walked
        finish = function(self.glue, 'static void finish(const char *outcome,const char *detail){')
        self.assertIn('if(fb_leg_stops(fb_leg_said+n,(int)sizeof(fb_leg_said)-n)){outcome="failed: interrupted";', finish)
        self.assertLess(finish.index('fb_leg_stops('),
                        finish.index('next=AW_InteractNextLeg(rt.r.points,rt.point,wp_more(),outcome);'))
        legs = function(self.glue, 'static int fb_leg_stops(char *why,int size){')
        self.assertIn('return AW_InteractFightBackStep(&v,&w)==AW_IX_FB_STOP;', legs)

    def test_the_executor_s_clocks_held_as_the_hold_passes(self):
        # the held clock's rules and the executor's deadlines over frames are aga_menudelay_test.c and aga_exec_test.c
        # part 14; here: the hold turned on where it begins, renewed every frame it holds, off wherever it ends, and
        # never credited again at the release (that would count the same seconds twice)
        begin = function(self.glue, 'static void fb_begin(void){')
        self.assertIn('AW_ScriptHold(AW_SH_WALK_FIGHT,1);', begin)
        off = function(self.glue, 'static void fb_off(void){')
        self.assertIn('AW_ScriptHold(AW_SH_WALK_FIGHT,0);', off)
        hold = function(self.glue, 'static int fb_hold(usercmd_t *cmd){')
        self.assertIn('if(was!=FB_OFF)AW_ScriptHold(AW_SH_WALK_FIGHT,1);', hold)
        release = function(self.glue, 'static void fb_release(edict_t *p,usercmd_t *cmd,const char *what){')
        for part in ('fb_off();', 'if(held>0)AW_InteractHold(held);', 'AW_InteractWalkStart(&ix.walk,realtime);',
                     'stage(IX_FACE);', 'if(fb.run_was)run_key();'):
            self.assertIn(part, release, part)
        self.assertNotIn('AW_ScriptHeld', release)
        finish = function(self.glue, 'static void finish(const char *outcome,const char *detail){')
        self.assertIn('ended:\n    ix.stage=IX_OFF;aw_interact_frame=NULL;\n    fb_off();', finish)
        reset = function(self.glue, 'static void interact_reset(int new_game){')
        self.assertLess(reset.index('fb_off();'), reset.index('memset(&fb,0,sizeof(fb));'))   # its clock hold off too
        clocks = function(self.glue, 'void AW_InteractHold(double seconds){')
        self.assertIn('if(fb.at!=0)fb.at+=seconds;', clocks)
        menudelay = uncommented(code('aw_menudelay.c'))
        # round 4: every hold and every read with the host's frame count (a long frame never ends a renewed hold)
        frame = '(unsigned long)host_framecount'
        self.assertIn('if(holder>=0 && holder<32)AW_MdHoldAt(&md,1u<<holder,on,realtime,%s);' % frame, menudelay)
        self.assertIn('static double held_seconds(void){return AW_MdHeldNowAt(&md,realtime,%s);}' % frame, menudelay)
        self.assertIn('double AW_MenuDelayHeld(void){return AW_MdHeldNowAt(&md,realtime,%s);}' % frame, menudelay)

    def test_reset_with_the_run(self):
        reset = function(self.glue, 'static void interact_reset(int new_game){')
        self.assertIn('memset(&fb,0,sizeof(fb));', reset)
        self.assertIn('if(!next)memset(&fb.w,0,sizeof(fb.w));', self.glue)

    def test_stucktest_leaves_the_fight_alone(self):
        glue = uncommented(code('aw_stucktest.c'))
        sent = function(glue, 'static void sent(const usercmd_t *cmd){')
        pinned = '(st.mode==AW_ST_AUTO && !aw_interact_frame)'
        self.assertIn(pinned, sent)
        self.assertIn('if(st.mode==AW_ST_AUTO && AW_InteractFightBack()){', sent)
        self.assertLess(sent.index(pinned), sent.index('AW_InteractFightBack()'))
        self.assertLess(sent.index('AW_InteractFightBack()'), sent.index('AW_StuckWatch('))

    def test_the_rest_waits_for_the_walk(self):
        self.assertIn('int AW_InteractRestMay(void){return !aw_interact_frame || ix.stage==IX_OFF || fb.state==FB_REST;}',
                      self.glue)
        self.assertIn('AW_InteractRestMay()', uncommented(code('aw_fight.c')))


class ListedAndDocumented(unittest.TestCase):
    def test_the_rows_and_pages(self):
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        rows = {l.split('|')[1]: l for l in catalogue.splitlines() if l.startswith('PLAYTESTING|')}
        self.assertTrue(rows['autorest'].startswith('PLAYTESTING|autorest|aw_autorest|on / off / status: '))
        self.assertIn('Until Healed', rows['autorest'])
        self.assertIn('nothing restored by it', rows['autorest'])
        self.assertIn('healed', rows['rest'])
        self.assertIn('within the use reach', rows['rest'])
        self.assertIn('a dbg goto walk attacked fights back, then holds for it', rows['autorest'])
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg autorest` |', page)
        resting = (ROOT / 'docs' / 'RESTING.md').read_text(encoding='utf-8')
        self.assertIn('## Resting after a fight', resting)
        self.assertIn('`dbg rest healed`', resting)
        walks = (ROOT / 'docs' / 'WAYPOINT_PATHS.md').read_text(encoding='utf-8')
        self.assertIn('### Attacked on the way (v0.0.77)', walks)
        self.assertIn('**A rest after each fight (v0.0.77).**', (ROOT / 'docs' / 'COMBAT.md').read_text(encoding='utf-8'))
        usage = function(uncommented(code('aw_interact.c')), 'static void usage(int use){')
        self.assertIn('attacked on the way', usage)


if __name__ == '__main__':
    unittest.main()
