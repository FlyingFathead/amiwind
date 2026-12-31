# SPDX-License-Identifier: GPL-3.0-only
"""dbg playstate: the play readout, a few short lines once a second on the console stream, for a game played over the
serial debug link (SERIAL-CONSOLE-PLAIN-TERMINAL-78; docs/EXPERIMENTAL-SERIAL.md "The play readout").

tests/aga_playstate_test.c runs the real command (aw_playstate.c) with a stubbed clock and game: every field of its
lines, "-" for none and "?" for not known, who fights the player and where the nearest are, a sample dropped while the one before is unread, the last hit forgotten with
its map and at New Game, the end with the serial link, nothing while it is off, and no record made and nothing of the
game changed; and the one line of dbg playstate line (docs/EXPERIMENTAL-SERIAL.md): the opponent, whether a blow would
land, what stops him on each side, and a move that goes nowhere told once. Each broken copy in BROKEN must fail there: a check that never fails decides nothing. The hits themselves
(what a blow or a shot tells it) are in tests/aga_combat_test.c, the serial link's side in tests/test_aw_serial_cancel.py.
The source checks below hold the wiring: the hooks, the command, its help and pages."""
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(1, str(ROOT / 'tools'))

UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
# why -> (the text of aw_playstate.c, the broken text)
BROKEN = {
    'the eye for the origin': ('(long)p->v.origin[2]);v[0]', '(long)(p->v.origin[2]+p->v.view_ofs[2]));v[0]'),
    'the heading turned round': ('anglemod(90-cl.viewangles[YAW]+360)', 'anglemod(cl.viewangles[YAW]+360)'),
    'the sheet\'s health, not the player\'s': ('text[3],known,p->v.health', 'text[3],known,aw_character.current[0]'),
    'a character not made yet given numbers': ('float now,most;int i,known=aw_character.valid,', 'float now,most;int i,known=1,'),
    'a record made': ('AW_ActorHealthRecord(e,0)', 'AW_ActorHealthRecord(e,1)'),
    'no record given a number': ('v[0]=named(text[0],ref_of(e));v[1]="?";', 'v[0]=named(text[0],ref_of(e));v[1]="0/0";'),
    'the record before the fight sheet': ('if((f=AW_CombatFighter(e))!=NULL)', 'if((f=AW_ActorHealthRecord(e,0)?NULL:AW_CombatFighter(e))!=NULL)'),
    'anything aimed at': ('if(e && (c=pr_strings+e->v.classname,!strcmp(c,"aw_npc") || ', 'if(e && (c=pr_strings+e->v.classname,1 || '),
    'the enemy for the aim': ('if((e=AW_CombatEnemyNow())!=NULL)', 'if(e)'),
    'no reference, no name': ('n:-(long)NUM_FOR_EDICT(e)', 'n:0'),
    'an entity shown as a reference': ('if(ref<0){sprintf(out,"e%ld",-ref);return out;}', 'if(ref<0)ref=-ref;'),
    'off, the hits given as none': ('v[i]=p && i>2 && !aw_playstate_frame?"?":"-";', 'v[i]="-";'),
    'the damage cut': ('hit.tenths=(long)(damage*10+.5f);', 'hit.tenths=(long)damage*10;'),
    'the age in the game\'s own seconds': ('(realtime-hit.at)*1000', '(realtime-hit.at)'),
    'the hits not counted': ('if(on){hit.number++;', 'if(on){hit.number=1;'),
    'a sample queued': ('    if(waiting && !AW_RemoteLogRead(mark))return;\n    if(rate)', '    if(rate)'),
    'a dropped sample not counted': ('samples++;\n    if(waiting && !AW_RemoteLogRead(mark))return;\n',
                                     '\n    if(waiting && !AW_RemoteLogRead(mark))return;\n    samples++;\n'),
    'the mark of an earlier readout': ('hit.kind=NULL;second=-1;waiting=0;', 'hit.kind=NULL;second=-1;'),
    'missed seconds made up': ('second=now;samples++;', 'second++;samples++;'),
    'a sample each frame': ('    if(now==second)return;\n', ''),
    'a sample in a load': ('    if(sv.active && cls.signon!=SIGNONS)return;', '    '),
    'a new map\'s hit kept': ('    hit.kind=on?kind:NULL;\n', '    if(on)hit.kind=kind;\n'),
    'New Game\'s hit kept': ('hit.kind=NULL;hit.number=0;forget_push()', 'hit.number=0;forget_push()'),
    'the hit before off kept': ('hit.kind=NULL;second=-1;', 'second=-1;'),
    'on again starts anew': ('        if(!aw_playstate_frame || rate)set(1,0);\n', '        set(1,0);\n'),
    'the hit hook left set': ('aw_combat_hit_seen=on?hit_seen:NULL;', 'aw_combat_hit_seen=hit_seen;'),
    'the frame hook left set': ('aw_playstate_frame=on?frame:NULL;', 'aw_playstate_frame=frame;'),
    'the link not heard': ('aw_serial_playstate_ended=on?link_ended:NULL;', 'aw_serial_playstate_ended=NULL;'),
    'the link\'s end not the readout\'s': ('static void link_ended(void){set(0,0);', 'static void link_ended(void){'),
    'lines over the view': ('con_notify_quiet=1;con_asked_reply++;', 'con_asked_reply++;'),
    'lines nobody asked for': ('con_notify_quiet=1;con_asked_reply++;', 'con_notify_quiet=1;'),
    'the console\'s own marks not given back': ('con_asked_reply--;con_notify_quiet=quiet;', 'con_asked_reply--;'),
    'the fights of others told as his': ('if(!fights || AW_CombatSlotState', 'if(AW_CombatSlotState'),
    'one that fights no one told': ('if(!fights || AW_CombatSlotState(list[i],NULL)!=1)continue;', 'if(!fights)continue;'),
    'the first in the list, not the nearest': ('k>0 && d<away[k-1];k--)', 'k>0 && 0;k--)'),
    'only the ones told counted': ('        count++;\n', '        if(count<FOES)count++;\n'),
    'the height in the distance': ('d=x*x+y*y;', 'd=x*x+y*y+(list[i]->v.origin[2]-p->v.origin[2])*(list[i]->v.origin[2]-p->v.origin[2]);'),
    'left told as right': ('yaw-(float)(atan2(y,x)*180/M_PI)+720', '(float)(atan2(y,x)*180/M_PI)-yaw+720'),
    'the way by the compass': ('yaw-(float)(atan2', '90-(float)(atan2'),
    'a way of 360': ('+.5f)%360;', '+.5f);'),
    'New Game\'s count kept': ('hit.kind=NULL;hit.number=0;forget_push()', 'hit.kind=NULL;forget_push()'),
    # the line
    'the line gives the sheet\'s health': ('text[0],known,p->v.health', 'text[0],known,aw_character.current[0]'),
    'the line gives a character not made yet numbers': ('most,now;int i,known=aw_character.valid,', 'most,now;int i,known=1,'),
    'its facing as an actor\'s model lies': ('turned(o->v.angles[1]+90,-x,-y)', 'turned(o->v.angles[1],-x,-y)'),
    'its facing from him': ('turned(o->v.angles[1]+90,-x,-y)', 'turned(o->v.angles[1]+90,x,y)'),
    'a gap below nothing': ('d>0?(long)(d+.5f):0', '(long)(d+.5f)'),
    'a gap from the middles': ('d-=p->v.maxs[0]+o->v.maxs[0];', ''),
    'any blow that lands': ('AW_CombatBlowTarget(p,&gap,NULL)==e && ', 'AW_CombatBlowTarget(p,&gap,NULL) && '),
    'a blow out of reach lands': (' && gap<=AW_CombatReach(&aw_combat_settings,f)*.25f', ''),
    'the reach in the original\'s units': ('AW_CombatReach(&aw_combat_settings,f)*.25f', 'AW_CombatReach(&aw_combat_settings,f)'),
    'a blow with a bow': (' || (aw_combat_player_ranged && aw_combat_player_ranged()))', ')'),
    'left and right walls changed': ('turn[]={0,90,-90,180}', 'turn[]={0,-90,90,180}'),
    'walls by the map': ('clear_way(p,cl.viewangles[YAW]+turn[i]', 'clear_way(p,turn[i]'),
    'no step climbed': ('if(!climbs(p,at,x,y,by))return gone;', 'return gone;'),
    'a step climbed without room': ('else if(t.fraction<1)up=up*t.fraction', 'else if(0)up=up*t.fraction'),
    'walkable ground a wall': ('if(!t.allsolid && AW_WALKABLE(', 'if(0 && AW_WALKABLE('),
    'stuck told as clear': ('part=t.allsolid?0:t.fraction', 'part=t.fraction'),
    'stuck by a hair and no way out': ('{if(rules)return 0;}', 'return 0;'),
    'Morrowind\'s step out of something solid': ('{if(rules)return 0;}', ';'),
    'a creature climbed': ('if(k==SOLID_SLIDEBOX)*by=t.ent;\n            else if((!rules || k==SOLID_BSP) && ', 'if('),
    'the creature on the step not told': ('if(k==SOLID_SLIDEBOX)*by=t.ent;', 'if(k==SOLID_SLIDEBOX);'),
    'a step with sv_nostep': (' || sv_nostep.value', ''),
    'a step in a waterjump': (' || (flags&FL_WATERJUMP)', ''),
    'a step in the air by Quake\'s rules': (' || (!rules && !ground)', ''),
    'no step in water': (' || p->v.waterlevel>0', ''),
    'a step for one who flies': ('AW_VanishMovetype(p)!=MOVETYPE_WALK || ', ''),
    'down from a jump': ('if(rules && !ground && t.fraction*depth-AW_STEP_MARGIN>up)return 0;', ''),
    'Quake\'s step by Morrowind\'s rules': ('up=rules?AW_STEP_UP:STEPSIZE;', 'up=STEPSIZE;'),
    'Morrowind\'s step by Quake\'s rules': ('up=rules?AW_STEP_UP:STEPSIZE;', 'up=AW_STEP_UP;'),
    'Morrowind\'s way down by Quake\'s rules': ('depth=!rules?STEPSIZE+1:', 'depth='),
    'Quake\'s way down by Morrowind\'s rules': ('depth=!rules?STEPSIZE+1:', 'depth=1?STEPSIZE+1:'),
    'a lip climbed at the third try': ('if(rules && !i && reach>up-t.fraction*depth)return 0;', ''),
    'one slope for both rules, over a step': ('k==SOLID_BSP) && AW_WALKABLE(t.plane.normal[2])', 'k==SOLID_BSP) && t.plane.normal[2]>=AW_WALKABLE_Z'),
    'one slope for both rules, on the way': ('!t.allsolid && AW_WALKABLE(t.plane.normal[2])', '!t.allsolid && t.plane.normal[2]>=AW_WALKABLE_Z'),
    'nothing told behind a slope': ('            if(rise<0)rise=0;\n', '            return -1;\n'),
    'on in the air from a slope\'s end': ('if(!t.startsolid && !t.allsolid)at[2]+=(to[2]-at[2])*t.fraction;', ''),
    'come down on a creature from a slope': ('{*by=t.ent;return gone;}', ';'),
    'stairs without an end': ('looks<=LOOKS && ', ''),
    'the end of the look told as clear': ('return gone<length?-2-gone:-1;', 'return -1;'),
    'vanished and stopped by walls': ('if(AW_VanishMovetype(p)==MOVETYPE_NOCLIP)return -1;', ''),
    'a blow with a lockpick': ('AW_SecurityToolInHand() || ', ''),
    'a blow while vanished': (' || AW_Vanished(p))return "0";', ')return "0";'),
    'a spell told as a blow': ('aw_magic_readied || ', ''),
    'an edge of the area a wall': ('if(!e)return "bounds";', 'if(!e)return "wall";'),
    'a door an object': ('?"door":"object"', '?"object":"object"'),
    'a wall where there is no game': ('strcpy(wall,"-");', 'strcpy(wall,"F--,L--,R--,B--");'),
    'a line a second whatever is asked': ('(realtime*(rate?rate:1))', '(realtime)'),
    'the other form kept': ('if(!aw_playstate_frame || rate)set(1,0);', 'if(!aw_playstate_frame)set(1,0);'),
    'the line asked again starts anew': ("if(!aw_playstate_frame || rate!=times[0]-'0')set(1,times[0]-'0');", "set(1,times[0]-'0');"),
    'a rate of any digit': ("times[0]<='5' && !times[1]", "times[0]<='9' && !times[1]"),
    'a rate cut short': ("times[0]<='5' && !times[1]", "times[0]<='5'"),
    'a blocked move told each frame': ('if(push.hit || realtime-push.since', 'if(realtime-push.since'),
    'blocked at once': ('realtime-push.since<BLOCK_AFTER', 'realtime-push.since<0'),
    'a slow walk blocked': ('BLOCK_MOVED*BLOCK_MOVED)', '1000)'),
    'another way not its own': ('if(!push.on || way!=push.way || ', 'if(!push.on || '),
    'let go and still blocked': ('{push.on=push.hit=0;return;}', '{return;}'),
    'a window\'s keys a move': (' || strcmp(AW_RemoteScreen(),"game")', ''),
    'a blocked move told over an unread line': ('if(!blocked[0] || (waiting && !AW_RemoteLogRead(mark)))return;', 'if(!blocked[0])return;'),
    'a blocked move lost when he lets go': ('{push.on=push.hit=0;return;}', '{push.on=push.hit=0;blocked[0]=0;return;}'),
    'a blocked move told again and again': ('sent(quiet);\n    blocked[0]=0;\n', 'sent(quiet);\n'),
    'blocked and the line says not': ('    push.hit=1;\n', ''),
    'a blocked move not counted': ('AW_RemoteTicks(),++blocks);', 'AW_RemoteTicks(),blocks);'),
    'the old map\'s blocked move kept': ('    if(!on)forget_push();', '    '),
    'the old game\'s blocked move kept': ('hit.number=0;forget_push();blocks=0;', 'hit.number=0;blocks=0;'),
    'the old game\'s blocked moves counted': ('forget_push();blocks=0;', 'forget_push();'),
    'the move by his feet turned round': ('turned(0,c->forwardmove,-c->sidemove)', 'turned(0,c->forwardmove,c->sidemove)'),
    'what is in the way of the view, not the move': ('clear_way(p,cl.viewangles[YAW]-way,4', 'clear_way(p,cl.viewangles[YAW],4'),
    'nothing in the way told as a wall': ('<0?"none found":', '<0?"wall":'),
    'the last push kept over off': ('rate=times;forget_push();', 'rate=times;'),
}


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Readout(unittest.TestCase):
    def run_fixture(self, unit):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_playstate_test.c', [unit], cflags=UBSAN)

    def test_the_two_lines(self):
        self.run_fixture(SRC / 'aw_playstate.c')

    def test_each_broken_copy_fails(self):
        whole = code('aw_playstate.c')
        for why, (old, new) in BROKEN.items():
            with self.subTest(why=why), tempfile.TemporaryDirectory() as tmp:
                self.assertEqual(whole.count(old), 1, why)
                unit = Path(tmp) / 'aw_playstate.c'
                unit.write_text(whole.replace(old, new), encoding='utf-8')
                with self.assertRaises(AssertionError) as caught:
                    self.run_fixture(unit)
                # the fixture's own check failed, not the build (whose messages quote the macro)
                self.assertRegex(str(caught.exception), r'Assertion \S+aga_playstate_test\.c:\d+ ')


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


class Wiring(unittest.TestCase):
    def test_the_walks_own_numbers(self):
        # what stops him is asked as his walk moves him: sv_phys.c's numbers and conditions, the two kept the same here
        unit, walk = code('aw_playstate.c'), code('sv_phys.c')
        for name in ('STEPSIZE', 'AW_STEP_UP', 'AW_STEP_DOWN', 'AW_STEP_MIN1', 'AW_STEP_MIN2', 'AW_STEP_MARGIN'):
            values = [re.search(r'^#define\s+%s\s+([\d.]+)f' % name, text, re.M).group(1) for text in (unit, walk)]
            self.assertEqual(float(values[0]), float(values[1]), name)
        for words in ('if (ent->v.movetype != MOVETYPE_WALK || sv_nostep.value || ((int)ent->v.flags & FL_WATERJUMP))',
                      'if (!oldonground && ent->v.waterlevel == 0)', 'if ( (int)ent->v.flags & FL_WATERJUMP )',
                      'downtrace.ent->v.solid == SOLID_SLIDEBOX', 'if (downtrace.plane.normal[2] >= AW_WALKABLE_Z)',
                      'down.ent->v.solid == SOLID_BSP && AW_WALKABLE(down.plane.normal[2])',
                      'if (attempt == 2 && reach > up - down.fraction*depth)',
                      'if (!onground && down.fraction*depth - AW_STEP_MARGIN > up)',
                      'depth = attempt > 2 ? up : reach + up + AW_STEP_DOWN;'):
            self.assertEqual(walk.count(words), 1, words)

    def test_a_tool_in_the_hand_is_only_asked_for(self):
        security = code('aw_security.c')
        self.assertIn('int AW_SecurityToolInHand(void){aw_inventory_item_t it;return tool_in_hand(&it);}', security)
        # the strike itself: a tool and a vanished player strike no one (aw_combat.c player_strike)
        strike = code('aw_combat.c')
        strike = strike[strike.index('static void player_strike(edict_t *p) {'):]
        strike = strike[:strike.index('melee_target(')]
        self.assertLess(strike.index('aw_combat_player_ranged())'), strike.index('aw_combat_player_tool())return;'))
        self.assertIn('if(AW_Vanished(p)){vanish_blows++;return;}', strike)

    def test_off_it_costs_one_pointer_test_a_frame_and_one_a_hit(self):
        frame = code('aw_exec.c')
        self.assertEqual(frame.count('    if(aw_playstate_frame)aw_playstate_frame();'), 1)
        combat = code('aw_combat.c')
        self.assertIn('void (*aw_combat_hit_seen)(struct edict_s *from,struct edict_s *on,const char *kind,float damage);', combat)
        self.assertRegex(combat, r'static void hit_seen\([^)]*\)\s*\{\s*if\(!?aw_combat_hit_seen')
        # NULL until dbg playstate on: nothing else sets one
        for name in ('aw_playstate_frame', 'aw_combat_hit_seen', 'aw_serial_playstate_ended'):
            for path in sorted(SRC.glob('*.[ch]')):
                if path.name != 'aw_playstate.c':
                    self.assertNotRegex(path.read_text(encoding='utf-8'), name + r'\s*=[^=]', path.name)

    def test_every_blow_and_shot_and_a_new_map_tell_it(self):
        combat = code('aw_combat.c')
        for function in ('npc_strike', 'player_strike', 'shot_hit', 'player_shot_hit'):
            body = combat[re.search(r'^static [a-z_ *]+\b%s\([^;{]*\)\s*\{' % function, combat, re.M).start():]
            self.assertIn('hit_seen(', body[:body.index('\n}\n')], function)
        body = combat[combat.index('void AW_CombatServerReset(void)'):]
        self.assertIn('if(aw_combat_hit_seen)aw_combat_hit_seen(NULL,NULL,NULL,0);', body[:body.index('\n}\n')])
        self.assertIn('AW_CombatServerReset', code('sv_main.c'))
        # the world stage is keyed by these headers: the hook is not declared there
        for header in ('aw_combat.h', 'quakedef.h', 'aw_actorstate.h'):
            self.assertNotIn('playstate', code(header))
            self.assertNotIn('aw_combat_hit_seen', code(header))

    def test_the_command_is_built_registered_and_named(self):
        self.assertIn('Cmd_AddCommand("aw_playstate",command);', code('aw_playstate.c'))
        self.assertIn('{void AW_PlayStateInit(void);AW_PlayStateInit();}', code('aw_debug.c'))
        self.assertIn(' aw_playstate.c ', (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8'))
        rows = [line.split('|') for line in (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8').splitlines()
                if line.split('|')[1:2] == ['playstate']]
        self.assertEqual([row[:3] for row in rows], [['DIAGNOSTICS', 'playstate', 'aw_playstate']])
        for word in ('once', 'on', 'off', 'line 1-5', 'P1', 'C1', 'E1', 'BLOCKED', 'cost when on'):
            self.assertIn(word, rows[0][3])
        self.assertIn('| `dbg playstate` | - |', (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))

    def test_dbg_all_off_ends_it(self):
        self.assertIn('{"aw_playstate","aw_playstate off\\n"}', code('aw_hud.c'))

    def test_the_page_names_every_field_in_its_order(self):
        page = (ROOT / 'docs/EXPERIMENTAL-SERIAL.md').read_text(encoding='utf-8')
        page = page[page.index('## The play readout'):]
        page = page[:page.index('\n## ', 4)]
        unit = code('aw_playstate.c')
        whole = re.sub(r'"\s*\n\s*"', '', unit)                    # a format over two source lines
        for line in ('P1', 'C1', 'E1', 'S', 'BLOCKED'):
            names = re.findall(r'([\w@]+)=%', re.search(r'"%s (.+?)\\n"' % re.escape(line), whole).group(1))
            sample = re.search(r'^    %s (.+)$' % line, page, re.M).group(1)
            self.assertEqual([part.split('=')[0] for part in sample.split() if '=' in part], names)
            self.assertIn('%s %s' % (line, sample), unit)            # the source's own example is the page's
            for name in names:
                self.assertIn('`%s`' % name, page, line)

    def test_what_an_actor_does_has_a_word_for_each_state(self):
        combat = code('aw_combat.c')
        states = re.search(r'^enum \{(S_CHASE,[^}]+)\};', combat, re.M).group(1).split(',')
        body = combat[combat.index('const char *AW_CombatDoing(edict_t *e) {'):]
        words = re.findall(r'"(\w+)"', re.search(r'word\[\]=\{([^}]+)\};', body).group(1))
        self.assertEqual(dict(zip(states, words)), {
            'S_CHASE': 'idle', 'S_SWING': 'wind', 'S_HIT': 'hurt', 'S_KNOCK': 'down', 'S_DEAD': 'dead', 'S_FLEE': 'flee',
            'S_BLOCK': 'block', 'S_DODGE': 'dodge', 'S_CAST': 'cast'})
        self.assertEqual(len(states), len(words))
        body = body[:body.index('\n}\n')]
        self.assertIn('if(s->state==S_CHASE && s->f.moving)return "move";', body)
        self.assertIn('if(s->state==S_SWING && s->struck)return "swing";', body)
        page = (ROOT / 'docs/EXPERIMENTAL-SERIAL.md').read_text(encoding='utf-8')
        for word in words + ['move', 'swing']:
            self.assertIn('`%s`' % word, page)

    def test_the_pc_side_takes_the_command(self):
        import aw_serial
        for word in ('once', 'on', 'off', 'line', 'line 4'):
            aw_serial.validate_command('dbg playstate ' + word)      # raises on a refused line


if __name__ == '__main__':
    unittest.main()
