# SPDX-License-Identifier: GPL-3.0-only
"""Telekinesis (TELEKINESIS-EFFECT-73, docs/MAGIC_EFFECTS.md "Telekinesis").

Rules from OpenMW 0.53 (read, not copied): apps/openmw/mwworld/worldimp.cpp 913-945 (getFocusObject: the focus ray
asked to the activation distance plus feetToGameUnits(the effect's magnitude); past the activation distance the object
the ray meets first is the focus only when its class allows Telekinesis, else nothing is) and 3469-3474 (a foot is 21.33
game units rounded up, 22), mwclass/actor.cpp 60-63 (never a person or creature), mwclass/door.cpp 247-253 (never a load
door unlocked and untrapped), 125-139 (a door used at range glows in the effect's colour for 1 second) and 184-192 (a
load door used at range takes no one through), mwworld/class.hpp 320 (every other kind allows it),
mwworld/actiontrap.cpp 10-35 (a trap sprung farther than the activation distance is cast on the object itself).

The rules by number run here (tests/aga_telekinesis_test.c); the uses at range run in the native fixtures of
tests/test_aga_native_source.py (items and containers: aga_focus_pickup_test.c; load doors and persons:
aga_scene_test.c; ordinary doors and traps: aga_hinged_door_test.c, its "telekinesis" set). Here the wiring, the cost
and the guard that the files CHIM world stages key stay untouched."""
import json
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'tests'))
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
NATIVE = os.name != 'nt' and shutil.which('cc')


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


def bare(name):
    return re.sub(r'/\*.*?\*/', '', code(name), flags=re.S)


def body(text, start):
    at = text.index(start)
    depth, i = 0, text.index('{', at)
    for j in range(i, len(text)):
        depth += {'{': 1, '}': -1}.get(text[j], 0)
        if depth == 0:
            return text[at:j + 1]
    raise AssertionError('unbalanced ' + start)


class Rules(unittest.TestCase):
    @unittest.skipUnless(NATIVE, 'native fixtures run on Linux with a C compiler, including the Docker gate')
    def test_the_rules_by_number(self):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_telekinesis_test.c', [SRC / 'aw_activate_rules.c'], cflags=UBSAN)

    def test_the_numbers_are_the_original_s(self):
        header = code('aw_activate.h')
        self.assertIn('#define AW_EFFECT_TELEKINESIS 59', header)
        self.assertIn('#define AW_TELEKINESIS_UNITS_PER_FOOT 22.0f', header)
        self.assertIn('#define AW_TELEKINESIS_MAP_SCALE 0.25f', header)
        rules = body(bare('aw_activate_rules.c'), 'int AW_FocusTelekinesis(')
        self.assertIn('if(kind==AW_FOCUS_ACTOR)return AW_FOCUS_NONE;', rules)
        self.assertIn('if(kind==AW_FOCUS_DOOR && open)return AW_FOCUS_NONE;', rules)
        self.assertIn('int AW_UseAtRange(float distance,float base){return distance>base;}', bare('aw_activate_rules.c'))

    def test_the_native_uses_at_range_stay_in_the_suite(self):
        native = (ROOT / 'tests' / 'test_aga_native_source.py').read_text(encoding='utf-8')
        self.assertIn('["touch"], ["telekinesis"]]', native)
        self.assertIn('static void telekinesis_mode(void)', (ROOT / 'tests' / 'aga_hinged_door_test.c').read_text(encoding='utf-8'))
        self.assertIn('telekinesis: load doors at range ok', (ROOT / 'tests' / 'aga_scene_test.c').read_text(encoding='utf-8'))
        pickup = (ROOT / 'tests' / 'aga_focus_pickup_test.c').read_text(encoding='utf-8')
        self.assertIn('telekinesis %g feet: the quill taken at %g, not at %g', pickup)
        # FOCUS-REACH-ITEM-ORIGIN-58 is kept: its block is still there, and checked again with the effect gone
        self.assertIn('origin past the reach, near face within it: no focus', pickup)
        self.assertIn('with the effect gone FOCUS-REACH-ITEM-ORIGIN-58 holds as before', pickup)


class Wiring(unittest.TestCase):
    def test_one_read_a_frame_given_to_every_aim(self):
        scene = bare('aw_scene.c')
        extra = body(scene, 'static float telekinesis_extra(edict_t *p) {')
        self.assertIn('if(use_extra_frame==host_framecount)return use_extra;', extra)
        self.assertIn('aw_combat_effect_magnitude(p,AW_EFFECT_TELEKINESIS)', extra)   # the pool and always-active spells
        self.assertIn('AW_InventoryReachExtra(use_extra);', extra)
        self.assertIn('if(aw_hinged_reach)aw_hinged_reach(use_extra);', extra)
        focus = body(scene, 'static int focus_kind(void) {')
        self.assertIn('telekinesis_clear();return AW_FOCUS_NONE;}', focus)      # no game: the reach back to its own
        self.assertIn('extra=telekinesis_extra(p);', focus)
        self.assertIn('cached_extra==extra', focus)
        self.assertIn('if(!e && extra>0){', focus)   # a person within his own reach first, as without the effect
        self.assertIn('AW_NPCTargetReach(p,cl.viewangles,USE_ACTOR_REACH+extra)', focus)
        self.assertIn('door_open_way(door_aim_row)', focus)
        self.assertLess(focus.index('focus_held_kind=AW_FocusChoose(&aim,focus_held_kind);'),
                        focus.index('if(extra>0)focus_held_kind=AW_FocusTelekinesis('))
        # held by a person or an open load door at range: nothing behind it is shown or used this frame
        self.assertLess(focus.index('if(extra>0)focus_held_kind=AW_FocusTelekinesis('),
                        focus.index('if(extra>0 && focus_held_kind==AW_FOCUS_NONE){AW_InventoryReachExtra(0);'
                                    'if(aw_hinged_reach)aw_hinged_reach(0);}'))
        self.assertIn('door_along(USE_DOOR_REACH+use_extra,USE_DOOR_REACH,&closest)', body(scene, 'static int aimed_door(void) {'))
        use = body(scene, 'int AW_SceneUse(void) {')
        self.assertIn('use_link(i,AW_UseAtRange(door_aim,USE_DOOR_REACH))', use)
        link = body(scene, 'static int use_link(int i,int far) {')
        self.assertIn('aw_load_door_lock(links[i].reference,far?2:1)', link)
        self.assertLess(link.index('aw_load_door_lock(links[i].reference,far?2:1)'), link.index('if(far)return 1;'))
        self.assertIn('return use_link(i,0);', body(scene, 'int AW_SceneActivate(unsigned reference) {'))   # a script's Activate: at hand
        inventory = bare('aw_inventory.c')
        self.assertIn('void AW_InventoryReachExtra(float extra){use_extra=extra>0?extra:0;}', inventory)
        for start in ('static int inv_target(void){', 'static int ledger_target(void){', 'static int placed_target(void){',
                      'void AW_PlacedAimReport(void){'):
            self.assertIn('AW_ActivateDistance()+use_extra', body(inventory, start), start)
        self.assertIn('return aimed_in(HD_REACH+use_extra);', bare('aw_hinged_door.c'))
        init = body(bare('aw_hinged_door.c'), 'void AW_HingedDoorInit(void){')
        self.assertIn('aw_hinged_reach=reach_extra;', init)

    def test_traps_at_range_go_off_at_the_object(self):
        hinged = bare('aw_hinged_door.c')
        spring = body(hinged, 'int AW_TrapSpring(unsigned reference){')
        self.assertIn('if(trap_far)traps_sprung++;', spring)
        self.assertIn('else if(aw_trap_cast && aw_trap_cast(spell))traps_sprung++;', spring)
        self.assertIn('if(aw_trap_sound)aw_trap_sound(reference,1);', spring)   # Disarm Trap Fail, as at hand
        self.assertIn('trap_far=use==2;sprung=AW_TrapSpring(reference);trap_far=0;',
                      body(hinged, 'int AW_HingedDoorLoadLock(unsigned reference,int use){'))
        self.assertIn('aw_trap_spring_far=trap_spring_far;', body(hinged, 'void AW_HingedDoorInit(void){'))
        inventory = bare('aw_inventory.c')
        opened = body(inventory, 'static int container_open(focus_row_t *row){')
        self.assertIn('int far=use_far;', opened)
        self.assertLess(opened.index('use_far=0;'), opened.index('if(row->kind!='))   # this use's alone, every path
        self.assertIn('if((far && aw_trap_spring_far)?aw_trap_spring_far(row->reference):', opened)
        self.assertIn('use_far=inventory_allowed() && placed_aim>AW_ActivateDistance();',
                      body(inventory, 'static int placed_use(void){'))

    def test_the_door_glow_and_its_cost(self):
        self.assertIn('aw_scene_glow=aw_door_glow=AW_MagicGlow;', bare('aw_mwhost.c'))
        magic = bare('aw_magic.c')
        glow = body(magic, 'int AW_MagicGlow(const float mins[3],const float maxs[3],int mgef,float seconds) {')
        self.assertIn('if(!aw_magic_fx.value || !mins || !maxs || !(seconds>0) || !load_table())return 0;', glow)
        self.assertIn('AW_FxParticles(at,GLOW_EACH,spread,still,2,seconds,rgb[0],rgb[1],rgb[2],0)', glow)
        rows = int(re.search(r'#define GLOW_ROWS (\d+)', magic).group(1))
        columns = int(re.search(r'#define GLOW_COLUMNS (\d+)', magic).group(1))
        each = int(re.search(r'#define GLOW_EACH (\d+)', magic).group(1))
        self.assertLessEqual(rows * columns * each, 72)   # particles a glow asks for, for 1 second
        self.assertIn('if(!force && aimed_at>HD_REACH){', body(bare('aw_hinged_door.c'), 'static int use(int force){'))
        self.assertIn('aw_scene_glow(lo,hi,AW_EFFECT_TELEKINESIS,1.0f);', body(bare('aw_scene.c'), 'static void door_glow('))

    def test_the_files_chim_stages_key_stay_untouched(self):
        # quakedef.h, aw_inventory.h and the outdoor harvest are part of CHIM world stage keys: a change there rebuilds the
        # world. The new names are declared beside their makers and callers instead.
        for name in ('quakedef.h', 'aw_inventory.h', 'aw_harvest_runtime.h', 'aw_harvest_runtime.c'):
            text = code(name)
            for word in ('TELEKINESIS', 'Telekinesis', 'AW_InventoryReachExtra', 'aw_trap_spring_far', 'AW_MagicGlow'):
                self.assertNotIn(word, text, name)
        self.assertIn('void AW_InventoryReachExtra(float extra);', code('aw_scene.c'))
        self.assertIn('void AW_InventoryReachExtra(float extra);', code('aw_inventory.c'))

    def test_the_effect_table_says_in_the_engine(self):
        table = json.loads((ROOT / 'docs' / 'magic-parity.json').read_text(encoding='utf-8'))
        row = next(r for r in table['rows'] if r['effect'] == 59)
        self.assertEqual(row['openmw'], 'Telekinesis')
        self.assertIn(row['state'], ('engine', 'works'))
        self.assertTrue(any(n['file'] == 'aw_scene.c' for n in row['engine']['named']))


if __name__ == '__main__':
    unittest.main()
