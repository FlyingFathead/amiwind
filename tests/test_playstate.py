# SPDX-License-Identifier: GPL-3.0-only
"""dbg playstate: the play readout, a few short lines once a second on the console stream, for a game played over the
serial debug link (SERIAL-CONSOLE-PLAIN-TERMINAL-78; docs/EXPERIMENTAL-SERIAL.md "The play readout").

tests/aga_playstate_test.c runs the real command (aw_playstate.c) with a stubbed clock and game: every field of its
lines, "-" for none and "?" for not known, who fights the player and where the nearest are, a sample dropped while the one before is unread, the last hit forgotten with
its map and at New Game, the end with the serial link, nothing while it is off, and no record made and nothing of the
game changed. Each broken copy in BROKEN must fail there: a check that never fails decides nothing. The hits themselves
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
    'the sheet\'s health, not the player\'s': ('p->v.health,aw_character.maximum[0]', 'aw_character.current[0],aw_character.maximum[0]'),
    'a character not made yet given numbers': ('known=aw_character.valid,', 'known=1,'),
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
    'a sample queued': ('    if(!waiting || AW_RemoteLogRead(mark))sample();\n', '    sample();\n'),
    'a dropped sample not counted': ('samples++;\n    if(!waiting || AW_RemoteLogRead(mark))sample();\n',
                                     '\n    if(!waiting || AW_RemoteLogRead(mark)){samples++;sample();}\n'),
    'the mark of an earlier readout': ('hit.kind=NULL;second=-1;waiting=0;', 'hit.kind=NULL;second=-1;'),
    'missed seconds made up': ('second=(long)realtime;samples++;', 'second++;samples++;'),
    'a sample each frame': ('if((long)realtime==second || (', 'if(('),
    'a sample in a load': (' || (sv.active && cls.signon!=SIGNONS))return;', ')return;'),
    'a new map\'s hit kept': ('    hit.kind=on?kind:NULL;\n', '    if(on)hit.kind=kind;\n'),
    'New Game\'s hit kept': ('{(void)new_game;hit.kind=NULL;hit.number=0;}', '{(void)new_game;hit.number=0;}'),
    'the hit before off kept': ('hit.kind=NULL;second=-1;', 'second=-1;'),
    'on again starts anew': ('        if(!aw_playstate_frame)set(1);\n', '        set(1);\n'),
    'the hit hook left set': ('aw_combat_hit_seen=on?hit_seen:NULL;', 'aw_combat_hit_seen=hit_seen;'),
    'the frame hook left set': ('aw_playstate_frame=on?frame:NULL;', 'aw_playstate_frame=frame;'),
    'the link not heard': ('aw_serial_playstate_ended=on?link_ended:NULL;', 'aw_serial_playstate_ended=NULL;'),
    'the link\'s end not the readout\'s': ('static void link_ended(void){set(0);', 'static void link_ended(void){'),
    'lines over the view': ('    con_notify_quiet=1;con_asked_reply++;\n    for(', '    con_asked_reply++;\n    for('),
    'lines nobody asked for': ('    con_notify_quiet=1;con_asked_reply++;\n    for(', '    con_notify_quiet=1;\n    for('),
    'the console\'s own marks not given back': ('con_asked_reply--;con_notify_quiet=quiet;\n    waiting', 'con_asked_reply--;\n    waiting'),
    'the fights of others told as his': ('if(!fights || AW_CombatSlotState', 'if(AW_CombatSlotState'),
    'one that fights no one told': ('if(!fights || AW_CombatSlotState(list[i],NULL)!=1)continue;', 'if(!fights)continue;'),
    'the first in the list, not the nearest': ('k>0 && d<away[k-1];k--)', 'k>0 && 0;k--)'),
    'only the ones told counted': ('        count++;\n', '        if(count<FOES)count++;\n'),
    'the height in the distance': ('d=x*x+y*y;', 'd=x*x+y*y+(list[i]->v.origin[2]-p->v.origin[2])*(list[i]->v.origin[2]-p->v.origin[2]);'),
    'left told as right': ('cl.viewangles[YAW]-(float)(atan2(y,x)*180/M_PI)+720', '(float)(atan2(y,x)*180/M_PI)-cl.viewangles[YAW]+720'),
    'the way by the compass': ('cl.viewangles[YAW]-(float)(atan2', '90-(float)(atan2'),
    'a way of 360': ('+.5f)%360,', '+.5f),'),
    'New Game\'s count kept': ('{(void)new_game;hit.kind=NULL;hit.number=0;}', '{(void)new_game;hit.kind=NULL;}'),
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
        for word in ('once', 'on', 'off', 'P1', 'C1', 'E1', 'cost when on'):
            self.assertIn(word, rows[0][3])
        self.assertIn('| `dbg playstate` | - |', (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))

    def test_dbg_all_off_ends_it(self):
        self.assertIn('{"aw_playstate","aw_playstate off\\n"}', code('aw_hud.c'))

    def test_the_page_names_every_field_in_its_order(self):
        page = (ROOT / 'docs/EXPERIMENTAL-SERIAL.md').read_text(encoding='utf-8')
        page = page[page.index('## The play readout'):]
        page = page[:page.index('\n## ', 4)]
        unit = code('aw_playstate.c')
        for line in ('P1', 'C1', 'E1'):
            names = re.findall(r'(\w+)=%', re.search(r'"%s (.+?)\\n"' % line, unit).group(1))
            sample = re.search(r'^    %s (.+)$' % line, page, re.M).group(1)
            self.assertEqual([part.split('=')[0] for part in sample.split()], names)
            self.assertIn('%s %s' % (line, sample), unit)            # the source's own example is the page's
            for name in names:
                self.assertIn('`%s`' % name, page, line)

    def test_the_pc_side_takes_the_command(self):
        import aw_serial
        for word in ('once', 'on', 'off'):
            aw_serial.validate_command('dbg playstate ' + word)      # raises on a refused line


if __name__ == '__main__':
    unittest.main()
