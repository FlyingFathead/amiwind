# SPDX-License-Identifier: GPL-3.0-only
"""The one aim point of the automated walks, talks and fights (AIM-LEVEL-WALK-CENTRE-MASS-74): a person at three
quarters of its DRAWN height above its feet (its race and sex's height times its own scale, never the 33.25 box every
race shares), a creature at the middle of its drawn body (a mudcrab looked down at, a cliff racer in flight looked up
at), an object at its box's middle. Natively (tests/aga_aimpoint_test.c: a male wood elf at 0.90 and a high elf at
1.10, the creatures, the console's words; tests/aga_aim_agree_test.c: interact's face, the fight's aim and aw_aim's
view give the same point, which they did not before) and the engine's wiring: every caller (dbg interact, the fight
for dbg npcattack, npcloot and fightallhostiles, aw_aim actor and follow, and so the stats gym's ring) takes its point
from aw_aimpoint.c AW_AimPointOf; the walk keeps the view level; nothing runs while no aim does; the docs say it."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'tools'))
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def function(text, head):
    start = text.index(head)
    end = text.index('\n}\n', start)
    return text[start:end]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Rules(unittest.TestCase):
    def test_races_creatures_words_and_the_callers_box_rules(self):
        native.NativeSourceTests().compile_run(
            'aga_aimpoint_test.c', [SRC / 'aw_aimpoint_rules.c', SRC / 'aw_interact_rules.c', SRC / 'aw_listbox_rules.c',
                                    SRC / 'aw_fight_rules.c', SRC / 'aw_combat_rules.c', SRC / 'aw_aimat_rules.c',
                                    SRC / 'mathlib.c'], cflags=UBSAN)

    def test_interact_the_fight_and_aw_aim_give_the_same_point(self):
        # only the callers' own files: the one rule comes with them (test_aga_native_source.py AIM_POINT_USERS)
        native.NativeSourceTests().compile_run(
            'aga_aim_agree_test.c', [SRC / 'aw_interact_rules.c', SRC / 'aw_listbox_rules.c', SRC / 'aw_fight_rules.c',
                                     SRC / 'aw_combat_rules.c', SRC / 'aw_aimat_rules.c', SRC / 'mathlib.c'],
            cflags=UBSAN)

    def test_the_engine_files_compile_with_the_own_warnings(self):
        # the engine's half and its callers too: syntax with the engine's headers and the warnings the build gives the
        # project's own files (engine/aga/Makefile OWN_WARN_FLAGS), none allowed (aw_interact.c: test_pathfind_route.py)
        with tempfile.TemporaryDirectory() as tmp:
            native.tree_project_version().generate_native(ROOT / 'VERSION', Path(tmp))
            for name in ('aw_aimpoint.c', 'aw_aimpoint_rules.c', 'aw_fight.c', 'aw_fight_rules.c', 'aw_aimat.c',
                         'aw_aimat_rules.c'):
                r = subprocess.run(['cc', '-fsyntax-only', '-std=gnu89', '-Wall', '-Wextra', '-Wno-unused-parameter',
                                    '-Wno-missing-field-initializers', '-Wsign-compare', '-Wshadow',
                                    '-Wmissing-prototypes', '-include', str(ROOT / 'tests/aga_test_files.h'),
                                    '-I' + tmp, '-I' + str(SRC), str(SRC / name)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, '%s:\n%s' % (name, r.stderr[-3000:]))
                own = [line for line in r.stderr.splitlines() if 'warning:' in line and 'aga_test_files' not in line]
                self.assertEqual(own, [], name)


class EngineWiring(unittest.TestCase):
    def test_every_caller_takes_the_one_aim_point(self):
        # dbg interact's face: a person or creature by the rule, its half width still from its box
        interact = uncommented(code('aw_interact.c'))
        aim = function(interact, 'static int aim_now(void){')
        self.assertIn('AW_AimPointOf(e,&ix.aimed);VectorCopy(ix.aimed.point,ix.aim);', aim)
        self.assertNotIn('AW_InteractAimPoint(', interact)
        # the automated fight (dbg npcattack, npcloot, fightallhostiles): every frame, then turned and tilted to it
        fight = uncommented(code('aw_fight.c'))
        self.assertIn('AW_AimPointOf(e,aimed);', function(fight, 'static void aim_point('))
        step = function(fight, 'static void fight_step(')
        self.assertLess(step.index('aim_point(t,mid,&aimed);'), step.index('face(p,mid,&v.yaw_error,&v.pitch_error);'))
        self.assertNotIn('AW_FightAimHeight(', fight)
        self.assertNotIn('static int is_creature(', fight)          # the creature test is the rule's (one place)
        # aw_aim actor and follow, once and every frame
        aimat = uncommented(code('aw_aimat.c'))
        view = function(aimat, 'static float aimat_view(')
        self.assertIn('AW_AimPointOf(e,aimed);', view)
        self.assertIn('return AW_AimAtView(eye,aimed->point,yaw,pitch);', view)
        self.assertIn('aimat_view(p,e,NULL,&yaw,&pitch);', function(aimat, 'void AW_AimAtFrame(void){'))
        self.assertNotIn('AW_AimAtAngles(', aimat)
        # the stats gym's ring keeps its partner in view through aw_aim follow
        gym = code('aw_gym.c')
        self.assertIn('snprintf(c,sizeof(c),"aw_aim follow %s\\n",partner_id);Cbuf_AddText(c);', gym)
        # no engine file aims at a person or creature by a box share of its own any more
        for path in sorted(SRC.glob('*.c')):
            if path.name.endswith('_rules.c'):
                continue
            text = uncommented(path.read_text(encoding='latin-1'))
            for old in ('AW_InteractAimPoint(', 'AW_FightAimHeight(', 'AW_AimAtAngles('):
                self.assertNotIn(old, text, f'{path.name} calls {old}')
        for path in sorted(SRC.glob('*.[ch]')):
            text = path.read_text(encoding='latin-1')
            for old in ('AW_FIGHT_CHEST', 'AW_IX_FACE_SHARE', 'AW_IX_STANDING', 'AW_AIMAT_CHEST', 'AW_AIMAT_STANDING_HEIGHT'):
                self.assertNotIn(old, text, f'{path.name} keeps {old}')

    def test_the_numbers_live_in_one_place(self):
        head = code('aw_aimpoint.h')
        self.assertIn('#define AW_AIMPOINT_PERSON_HEIGHT 33.25f', head)
        self.assertIn('#define AW_AIMPOINT_PERSON_SHARE 0.75f', head)
        rules = uncommented(code('aw_aimpoint_rules.c'))
        self.assertIn('out->above=out->height*AW_AIMPOINT_PERSON_SHARE;', rules)
        self.assertIn('return AW_AIMPOINT_PERSON_HEIGHT*race_height*scale;', rules)
        # dbg npcaim's other heights of a person: here alone, and dbg interact's alone (DBG-INTERACT-FIND-LADDER-75): the
        # fights and aw_aim keep the one aim point
        self.assertIn('shares[AW_AIMPOINT_HEIGHTS]={AW_AIMPOINT_PERSON_SHARE,0.83f,0.90f,0.70f};', rules)
        callers = [p.name for p in sorted(SRC.glob('*.c')) if 'AW_AimPointHeight(' in uncommented(p.read_text(encoding='latin-1'))]
        self.assertEqual(callers, ['aw_aimpoint_rules.c', 'aw_interact.c'])
        # the callers' box rules are the rule with a box alone
        for name, head_line in (('aw_interact_rules.c', 'void AW_InteractAimPoint('),
                                ('aw_fight_rules.c', 'float AW_FightAimHeight('),
                                ('aw_aimat_rules.c', 'float AW_AimAtAngles(')):
            self.assertIn('AW_AimPointRule(&in,&a);', function(uncommented(code(name)), head_line), name)
        # no libm trigonometry in the rule (68040: mathlib.c's FPU-safe forms only)
        self.assertNotRegex(rules, r'\b(?:sin|cos|tan|atan2?|pow|exp)f?\s*\(')

    def test_the_engine_reads_race_scale_and_drawn_body(self):
        half = uncommented(code('aw_aimpoint.c'))
        of = function(half, 'int AW_AimPointOf(')
        # a creature: its own box, then its drawn frame's middle (the crosshair's pick box)
        self.assertIn('AW_CreatureOwnBox(e,lo,hi)', of)
        self.assertIn('AW_InspectFrameCentre(&cl_entities[n],in.frame_centre)', of)
        # a person: its record's race and sex, the recipe's height of it, the reference's own scale
        self.assertIn('aw_view_were_race(n,race,sizeof(race),&female)', of)
        self.assertIn('in.race_height=race_height_of(race,female);', of)
        self.assertIn('GetEdictFieldValue(e,"aw_scale")', of)
        race = function(half, 'static float race_height_of(')
        self.assertIn('COM_LoadHunkFile("view/parts.txt")', race)
        self.assertLess(race.index('AW_PartsRaceScales('), race.index('Hunk_FreeToLowMark(mark);'))
        self.assertIn('free(rows);', race)
        # the creature test is the fight's (its sheet, its record's kind, its class)
        creature = function(half, 'int AW_AimPointIsCreature(')
        self.assertLess(creature.index('AW_CombatFighter(e)'), creature.index('AW_ActorBase(row,&b)'))
        self.assertIn('"aw_creature"', creature)
        # nothing of its own runs: no command, no setting, no frame hook
        self.assertNotIn('Cmd_AddCommand(', half)
        self.assertNotIn('Cvar_RegisterVariable(', half)
        self.assertNotIn('aw_aimpoint', uncommented(code('host.c')) + uncommented(code('cl_main.c')))

    def test_the_walk_keeps_the_view_level(self):
        interact = uncommented(code('aw_interact.c'))
        # the straight walk and the path walk: the forward key, the view turned to the point and level
        self.assertIn('cl.viewangles[1]=(float)(Q_atan2(ix.aim[1]-p->v.origin[1],ix.aim[0]-p->v.origin[0])*180/M_PI);\n'
                      '    cl.viewangles[0]=0;cl.viewangles[2]=0;', interact)
        self.assertIn('cl.viewangles[0]=0;cl.viewangles[2]=0;', function(interact, 'static void face_way('))
        # only the face tilts the view (set_view, to the aim point once there)
        self.assertEqual(interact.count('cl.viewangles[0]=pitch;'), 1)
        self.assertIn('cl.viewangles[0]=pitch;', function(interact, 'static void set_view('))
        # LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75, the one exception: a flight steers up and down by the view's pitch (a
        # levitating player climbs and dives where he looks, aw_move.c), so fly_view tilts it, and only the flight's
        # frame calls it; no walk does
        self.assertEqual(interact.count('cl.viewangles[0]=tilt;'), 2)
        self.assertIn('cl.viewangles[0]=tilt;', function(interact, 'static void fly_view('))
        self.assertEqual(interact.count('fly_view('), 2)                       # its definition and one call
        self.assertIn('fly_view(pitch,yaw);', function(interact, 'static void fly_frame('))
        # DBG-GOTO-HINGED-DOOR-NAMED-MAP-74, the other: the crosshair moved over a hinged door in the walk's way till
        # the use key's focus is it (a little to a side, up or down among its positions); only the DOOR stage's frame
        # calls it, never a walk
        self.assertIn('cl.viewangles[1]+=turn;cl.viewangles[0]=tilt;', function(interact, 'static void door_view('))
        self.assertEqual(interact.count('door_view('), 3)                      # its definition and the door frame's two
        self.assertEqual(function(interact, 'static void door_frame(').count('door_view(p);'), 2)
        self.assertEqual(len(re.findall(r'cl\.viewangles\[0\]=(?!0;)', interact)), 3)   # nothing else tilts it
        for walk in ('static void face_way(',):
            self.assertNotIn('fly_view(', function(interact, walk))
            self.assertNotIn('door_view(', function(interact, walk))

    def test_the_console_names_the_aim(self):
        fight = uncommented(code('aw_fight.c'))
        self.assertIn('AW_AimPointWords(&aimed,aim_words,sizeof(aim_words));', fight)
        self.assertIn('tr.aim_kind=aim_words;', fight)
        interact = uncommented(code('aw_interact.c'))
        self.assertIn('AW_AimPointWords(&ix.aimed,at+4,(int)sizeof(at)-4);', function(interact, 'static void to_face('))
        self.assertIn('aimed at %s; %s', function(interact, 'static void to_face('))
        aimat = uncommented(code('aw_aimat.c'))
        self.assertIn('"aw_aim %s: aimed at %.1f %.1f %.1f: %s\\n"', aimat)

    def test_the_docs_say_it(self):
        # the help rows: dbg aim says the rule, the fight's row points at it; both within the game's catalogue line
        # (tools/console_commands_doc.py LINE_MAX, aw_console.c DEBUG_LINE: a longer line is refused)
        import console_commands_doc
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
        aim = next(line for line in catalogue if '|aim|aw_aim|' in line)
        self.assertIn('actor: to a person at 3/4 of its height, a creature at its drawn body\'s middle', aim)
        fight = next(line for line in catalogue if '|npcattack|aw_npcattack|' in line)
        self.assertIn('aimed as dbg aim actor', fight)
        for row in (aim, fight):
            self.assertLessEqual(len(row.encode('utf-8')), console_commands_doc.LINE_MAX)
        def doc(name):   # the page's words, its line breaks as spaces
            return ' '.join((ROOT / 'docs' / name).read_text(encoding='utf-8').split())
        self.assertIn('actor: to a person at 3/4 of its height', doc('AMIWIND_CONSOLE_COMMANDS.md'))
        combat = doc('COMBAT.md')
        self.assertIn('a person at three quarters of its drawn height above its feet', combat)
        self.assertIn('never its collision box', combat)
        self.assertNotIn("an NPC's chest (70 % of its height", combat)
        development = doc('FS-UAE-DEVELOPMENT.md')
        self.assertIn('a person at three quarters of its drawn height above its feet', development)
        self.assertNotIn('aimed at its upper chest', development)
        self.assertIn('While he walks the view stays level', development)
        self.assertIn('a person at three quarters of its drawn height', doc('STATS_GYM.md'))

    def test_the_files_are_listed(self):
        makefile = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_clock.c aw_wait.c aw_aimpoint_rules.c aw_aimpoint.c', makefile)
        listed = set(json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')))
        for name in ('engine/aga/src/aw_aimpoint.h', 'engine/aga/src/aw_aimpoint_rules.c', 'engine/aga/src/aw_aimpoint.c',
                     'tests/aga_aimpoint_test.c', 'tests/aga_aim_agree_test.c', 'tests/test_aimpoint.py'):
            self.assertIn(name, listed)


if __name__ == '__main__':
    unittest.main()
