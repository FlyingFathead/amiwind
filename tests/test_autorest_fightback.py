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

The behaviour runs natively: tests/aga_fight_test.c (the switch's words and steps), tests/aga_goto_test.c (the rule that
starts a fight back), tests/aga_wait_test.c (dbg rest healed and AW_RestHealedBegin). Here the wiring in the source,
which the native fixtures do not link (aw_fight.c and aw_interact.c are engine-only). Each check fails on the
v0.0.77-dev4 tree (53894f169), which has none of it."""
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
        start = function(self.fight, 'int AW_FightBackStart(char *why,int size){')
        self.assertIn('char once[]="once"', start)
        self.assertIn('AW_FightArgs(AW_FIGHT_CMD_ALL,1,argv,&a,said,sizeof(said))', start)
        self.assertIn('start(&a);', start)
        self.assertIn('if(fight.on)return 1;', start)   # a fight already running takes the attacker


class TheWalkFightsBack(unittest.TestCase):
    def setUp(self):
        self.glue = uncommented(code('aw_interact.c'))

    def test_asked_first_in_every_frame_of_a_run(self):
        frame = function(self.glue, 'static void ix_frame(usercmd_t *cmd){')
        self.assertIn('if(fb_hold(cmd))return;', frame)
        self.assertLess(frame.index('if(fb_hold(cmd))return;'), frame.index('if(down_hold(cmd))return;'))
        self.assertLess(frame.index('if(fb_hold(cmd))return;'), frame.index('if(box_hold(cmd))return;'))

    def test_the_fight_moves_the_player_while_it_runs(self):
        hold = function(self.glue, 'static int fb_hold(usercmd_t *cmd){')
        self.assertIn('if(AW_FightBackRunning())return 1;', hold)
        fight = function(self.glue, 'static int fb_fight(edict_t *p,const char *who,float d,unsigned long r,usercmd_t *cmd){')
        self.assertIn('AW_FightBackStart(why,sizeof(why))', fight)
        self.assertIn('stop_run_key();', fight)
        attacker = function(self.glue, 'static const char *fb_attacker(edict_t *p,float *distance,unsigned long *reference){')
        self.assertIn('AW_InteractFightBackDue(walking,same,alive,keys,d,water,p->v.waterlevel>=1,fb_kept(r))', attacker)

    def test_resumed_with_every_clock_moved_on(self):
        release = function(self.glue, 'static void fb_release(edict_t *p,usercmd_t *cmd,const char *what){')
        for part in ('AW_InteractHold(held);', 'AW_ScriptHeld(held);', 'AW_InteractWalkStart(&ix.walk,realtime);',
                     'stage(IX_FACE);', 'if(fb.run_was)run_key();'):
            self.assertIn(part, release, part)
        hold = function(self.glue, 'void AW_InteractHold(double seconds){')
        self.assertIn('if(fb.at!=0)fb.at+=seconds;', hold)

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
