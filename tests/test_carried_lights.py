# SPDX-License-Identifier: GPL-3.0-only
"""NPC-CARRIED-LIGHTS-ONLY-GUARDS-69, NPC-TORCH-NOT-PUT-AWAY-69: every actor whose own record carries a light holds it
lit at night, as the original does, and puts it away by day; in a fight its shield comes first.

The original (OpenMW, read, not copied; the rule written out in engine/aga/src/aw_items.c above AW_ItemsLeftHand):
apps/openmw/mwmechanics/actors.cpp updateEquippedLight 1053-1109 (a non-player actor with a light it can carry equips it
while torches are out, the light over anything but a shield in a fight; by day it is put away), 1137-1146 (it goes out
in water), apps/openmw/mwworld/worldimp.cpp useTorches 3086-3104 (outdoors the dark hours in a weather that lets torches
out; indoors a room where sleeping is allowed and the ambient light is at most 201), apps/openmw/mwrender/
npcanimation.cpp 984-1032 (a two-handed draw hides the left hand; the light is drawn as its own mesh).

Before (v0.0.69-dev8): only an actor model whose item tag named the standard torch carried one (the guard classes), so
of the 47 NPC records that carry a carriable light 37 never showed it (Fargoth among them); never indoors; put away in
an ash storm; the torch kept the shield hand in a fight; nothing in water.

On small synthetic game data; no game data in the repo."""
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]

import test_actorstate as base  # noqa: E402
import test_aga_native_source as native  # noqa: E402
from mwscript.gamedata import GameData  # noqa: E402
from mwscript.compiler import compile_program, bindings  # noqa: E402
from mwscript import awms  # noqa: E402
from mwscript import actors  # noqa: E402
import night_lighting as NL  # noqa: E402

UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
NONE = 0xFFFF
TORCH_MESH = 'l\\Light_Torch10.nif'
LANTERN_MESH = 'l\\Light_Com_Lantern_01.NIF'


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


def body(text, head):
    start = text.index(head)
    return text[start:text.index('\n}\n', start)]


def lhdt(radius, flags, time=-1):
    """LIGH LHDT: weight, value, time, radius, colour, flags (OpenMW esm3 loadligh.hpp)."""
    return struct.pack('<fiii4BI', 1.0, 5, time, radius, 255, 200, 120, 0, flags)


def master_bytes():
    sub, record, npco = base.sub, base.record, base.npco
    npdt = struct.pack('<h8B27BB3HBBbBi', 5, *range(50, 58), *range(10, 37), 0, 50, 20, 100, 40, 1, 2, 0, 30)

    def npc(ident, *items):
        return record('NPC_', sub('NAME', ident), sub('RNAM', 'Test Race'), sub('CNAM', 'Test Class'),
                      sub('NPDT', npdt), sub('FLAG', struct.pack('<I', 0)), *[npco(c, i) for c, i in items])
    return b''.join([
        base.master_bytes(),
        # the torch Fargoth carries (carry 2 | fire 16 | flicker 8; never burns out), a lantern (carry 2, pulse 128),
        # a lamp that cannot be carried (no carry flag: a placed light)
        record('LIGH', sub('NAME', 'test_torch'), sub('MODL', TORCH_MESH), sub('LHDT', lhdt(128, 2 | 8 | 16))),
        record('LIGH', sub('NAME', 'test_lantern'), sub('MODL', LANTERN_MESH), sub('LHDT', lhdt(64, 2 | 128))),
        record('LIGH', sub('NAME', 'test_lamp'), sub('MODL', 'l\\lamp.nif'), sub('LHDT', lhdt(300, 1))),
        record('MISC', sub('NAME', 'test_misc'), sub('MODL', 'm\\misc.nif')),
        # a resident with no weapon: a misc item, the fixed lamp, then the torch (the first light it can carry)
        npc('light_npc', (1, 'test_misc'), (1, 'test_lamp'), (2, 'test_torch'), (1, 'test_lantern')),
        npc('lantern_npc', (1, 'test_lantern')),
        npc('lampless_npc', (1, 'test_lamp'), (1, 'test_misc')),
    ])


def build():
    tmp = Path(tempfile.mkdtemp(prefix='aw-lights-'))
    try:
        (tmp / 'Morrowind.esm').write_bytes(master_bytes())
        data = GameData().load(tmp)
        prog, compiled = compile_program(data, handwritten=())
        raw, _sizes = awms.write(prog, compiled, bindings(prog, compiled))
        return prog, raw
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


class ActorTableTests(unittest.TestCase):
    """The actor table marks every light an actor can carry (tools/mwscript/actors.py carried_light)."""

    @classmethod
    def setUpClass(cls):
        cls.prog, cls.raw = build()
        cls.f = awms.read(cls.raw)
        cls.names = awms.strings(cls.f)
        cls.t = cls.prog.actors

    def row(self, ident):
        at = 32 * self.t.item_index[ident]
        kind, typ, health, rating = struct.unpack_from('>BBHH', self.f['AITM'], at + 2)
        flags, = struct.unpack_from('>H', self.f['AITM'], at + 14)
        held, = struct.unpack_from('>H', self.f['AITM'], at + 30)
        return kind, typ, rating, flags, None if held == NONE else self.names[held]

    def test_a_carriable_light_is_marked_with_its_own_model_radius_and_flicker(self):
        # BEFORE: an other item of type 0 with no held model, like any misc item
        self.assertEqual(self.row('test_torch'), (actors.ITEM_OTHER, actors.OTHER_CARRIED_LIGHT, 128,
                                                  actors.CARRIED_LIGHT_FLICKERS | actors.CARRIED_LIGHT_FIRE,
                                                  actors.held_model(TORCH_MESH)))
        self.assertEqual(self.row('test_lantern'), (actors.ITEM_OTHER, actors.OTHER_CARRIED_LIGHT, 64,
                                                    actors.CARRIED_LIGHT_FLICKERS, actors.held_model(LANTERN_MESH)))
        self.assertTrue(self.row('test_torch')[4].startswith('progs/items/m'))

    def test_a_fixed_light_and_any_other_item_stay_as_they_were(self):
        self.assertEqual(self.row('test_lamp'), (actors.ITEM_OTHER, 0, 0, 0, None))
        self.assertEqual(self.row('test_misc'), (actors.ITEM_OTHER, 0, 0, 0, None))
        self.assertEqual(actors.carried_light([('LHDT', lhdt(10, 1))]), {})
        self.assertEqual(actors.carried_light([('LHDT', b'short')]), {})

    def test_the_held_light_is_the_item_model_tables_and_the_held_light_files(self):
        import prepare_inventory
        import prepare_item_models
        import held_lights
        for mesh in (TORCH_MESH, LANTERN_MESH):
            model = actors.held_model(mesh)
            self.assertEqual(model, prepare_item_models.model_path(prepare_inventory.mesh_key(mesh)))
            self.assertTrue(held_lights.sidecar_path(model).endswith('.hld'))
        # the AITM flags are the held light file's catalogue flags without the written bit
        self.assertEqual(held_lights.catalogue_flags(2 | 8 | 16) & 3,
                         actors.CARRIED_LIGHT_FLICKERS | actors.CARRIED_LIGHT_FIRE)
        self.assertEqual(held_lights.FLICKERS, actors.LIGHT_FLICKERS)
        self.assertEqual(held_lights.FIRE, actors.LIGHT_FIRE)


HARNESS = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_actorstate.h"
static unsigned char *file;static long size;
static int rd(void *c,uint32_t off,void *out,uint32_t n){(void)c;if(off+n>(uint32_t)size)return 1;memcpy(out,file+off,n);return 0;}
int main(int argc,char **argv){
    FILE *f=fopen(argv[1],"rb");aw_actorstate_io_t io={rd,NULL};int i,got,radius,flags,item,count;aw_actor_t *a;
    char model[AW_ACTOR_HELD_PATH];
    fseek(f,0,SEEK_END);size=ftell(f);fseek(f,0,SEEK_SET);file=malloc(size);if(fread(file,1,size,f)!=(size_t)size)return 2;fclose(f);
    if(!AW_ActorStateOpen(file,(uint32_t)size,&io))return 3;
    for(i=2;i<argc;i++){
        got=AW_ActorCarriedLight(NULL,AW_ActorFind(argv[i]),model,&radius,&flags,&item,&count);
        printf("%s %d [%s] %d %d %d\n",argv[i],got,model,radius,flags,count);
    }
    /* the live record: two torches taken away (a theft, put out in water): the lantern after them is the light */
    a=AW_ActorGet(77,AW_ActorFind("light_npc"),1);
    got=AW_ActorCarriedLight(a,AW_ActorFind("light_npc"),model,&radius,&flags,&item,&count);
    if(got!=1 || !AW_ActorRemoveItem(a,item,2))return 4;
    got=AW_ActorCarriedLight(a,AW_ActorFind("light_npc"),model,&radius,&flags,&item,&count);
    printf("taken %d [%s] %d %d %d\n",got,model,radius,flags,count);
    got=AW_ActorCarriedLight(NULL,-1,model,&radius,&flags,&item,&count);printf("norow %d\n",got);
    AW_ActorStateClose();
    got=AW_ActorCarriedLight(NULL,0,model,&radius,&flags,&item,&count);printf("closed %d\n",got);
    return 0;
}
'''


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class EngineReaderTests(unittest.TestCase):
    """aw_actorstate.c AW_ActorCarriedLight on the table above: the first light of the record's own list it can
    carry, with what play took away counted."""

    @classmethod
    def setUpClass(cls):
        cls.prog, raw = build()
        cls.tmp = Path(tempfile.mkdtemp(prefix='aw-lights-native-'))
        (cls.tmp / 'table.awm').write_bytes(raw)
        (cls.tmp / 'h.c').write_text(HARNESS, encoding='utf-8')
        built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wno-unused-parameter', '-Wshadow',
                                '-fsanitize=undefined,address', '-fno-sanitize-recover=all', '-I' + str(SRC),
                                str(cls.tmp / 'h.c'), str(SRC / 'aw_actorstate.c'), '-o', str(cls.tmp / 'h')],
                               capture_output=True, text=True)
        assert built.returncode == 0, built.stdout + built.stderr
        r = subprocess.run([str(cls.tmp / 'h'), str(cls.tmp / 'table.awm'), 'light_npc', 'lantern_npc',
                            'lampless_npc', 'test_rat'], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        cls.out = dict(line.split(' ', 1) for line in r.stdout.splitlines())

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_the_first_light_it_can_carry_is_its_light(self):
        # light_npc: the misc item and the fixed lamp are passed over, the torch (two of them) is its light
        self.assertEqual(self.out['light_npc'], '1 [%s] 128 3 2' % actors.held_model(TORCH_MESH))
        self.assertEqual(self.out['lantern_npc'], '1 [%s] 64 1 1' % actors.held_model(LANTERN_MESH))

    def test_no_light_it_can_carry_is_none(self):
        self.assertEqual(self.out['lampless_npc'], '0 [] 0 0 0')
        self.assertEqual(self.out['test_rat'], '0 [] 0 0 0')
        self.assertEqual(self.out['norow'], '-1')
        self.assertEqual(self.out['closed'], '-1')

    def test_a_light_taken_away_is_gone_and_the_next_one_counts(self):
        self.assertEqual(self.out['taken'], '1 [%s] 64 1 1' % actors.held_model(LANTERN_MESH))


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class RuleNativeTests(unittest.TestCase):
    def test_the_left_hand_by_the_original_rule_and_the_census(self):
        # an ordinary resident lit at night outdoors, put away by day and in water; the shield first in a fight; a
        # two-handed draw hides the hand; 10 of 47 carriers lit before, 47 of 47 now; the stick figure's scale
        native.NativeSourceTests().compile_run('aga_items_lights_test.c', [SRC / 'aw_items.c'],
                                               defines=('AW_ITEMS_HOST_TEST',), cflags=UBSAN)

    def test_the_weathers_that_let_lights_out(self):
        # the ash storm keeps them out (BEFORE: put away), rain, thunder, blight, snow and a blizzard do not
        native.NativeSourceTests().compile_run('aga_weather_torches_test.c', [SRC / 'aw_weather_rules.c'],
                                               cflags=UBSAN)


def cell(name, flags, ambient=None):
    sub, record = base.sub, base.record
    subs = [sub('NAME', name), sub('DATA', struct.pack('<Iii', flags, 0, 0))]
    if ambient is not None:
        r, g, b = ambient
        subs.append(sub('AMBI', struct.pack('<IIIf', r | g << 8 | b << 16 | 255 << 24, 0, 0, 1.0)))
    return record('CELL', *subs)


class TorchRoomsTests(unittest.TestCase):
    """The image's torch rooms (tools/night_lighting.py torch_rooms, world/torch-rooms.awt; aw_guard_torch.c)."""

    def test_the_rooms_where_the_original_takes_lights_out(self):
        raw = b''.join([
            cell('Test Cave', 0x01, (20, 20, 20)),               # dark, sleep allowed: a torch room
            cell('Edge Cave', 0x01, (67, 67, 67)),               # 201 exactly: still dark
            cell('Bright Hall', 0x01, (68, 67, 67)),             # 202: bright
            cell('Shop', 0x01 | 0x04, (10, 10, 10)),             # dark but no sleeping: not
            cell('Old Tomb', 0x01),                              # no AMBI: ambient 0, dark
            cell('Mournhold Square', 0x01 | 0x80, (30, 30, 30)), # a quasi-exterior counts as indoors
            cell('Wilderness', 0x00, (0, 0, 0)),                 # an exterior: never a room
        ])
        table, report = NL.torch_rooms(raw)
        keys = sorted(NL.room_hash(n) for n in ('Test Cave', 'Edge Cave', 'Old Tomb', 'Mournhold Square'))
        self.assertEqual(table, b'AWTR' + struct.pack('<I', 4) + b''.join(struct.pack('<I', k) for k in keys))
        self.assertEqual(report, {'interiors': 6, 'no_sleep': 1, 'bright': 1, 'without_ambient': 1, 'rooms': 4})
        self.assertEqual(NL.check_torch_rooms(table), 4)

    def test_the_key_is_the_engines(self):
        # the same constants tests/aga_guard_torch_test.c checks AW_CarriedLightRoomHash against
        self.assertEqual(NL.room_hash('Test Cave'), 0xeb7103fa)
        self.assertEqual(NL.room_hash('test cave'), 0xeb7103fa)
        self.assertEqual(NL.room_hash('bright hall'), 0xaf8208d4)
        for name in ('engine/aga/src/aw_guard_torch.c', 'tests/aga_guard_torch_test.c'):
            self.assertIn('0xeb7103fa' if 'tests' in name else '2166136261u', (ROOT / name).read_text(encoding='utf-8'))
        self.assertEqual(NL.TORCH_ROOMS_MAX, int(re.search(r'#define TORCH_ROOMS_MAX (\d+)',
                                                           code('aw_guard_torch.c')).group(1)))
        self.assertIn('COM_FOpenFile("world/torch-rooms.awt",&file)', code('aw_guard_torch.c'))
        self.assertEqual(NL.TORCH_ROOMS, 'world/torch-rooms.awt')

    def test_a_bad_table_is_refused(self):
        good, _ = NL.torch_rooms(cell('Test Cave', 0x01, (1, 1, 1)))
        for bad in (b'AWTX' + good[4:], good[:-1], good[:4] + struct.pack('<I', 2) + good[8:],
                    b'AWTR' + struct.pack('<I', 2) + struct.pack('<II', 5, 5)):
            with self.subTest(bad=bad[:12]), self.assertRaises(ValueError):
                NL.check_torch_rooms(bad)

    def test_the_stage_writes_the_table_beside_the_others_and_not_into_the_save_fingerprint(self):
        stage = (ROOT / 'tools' / 'night_lighting.py').read_text(encoding='utf-8')
        self.assertIn("TORCH_ROOMS: torches}", stage)
        self.assertNotIn(NL.TORCH_ROOMS, NL.TABLES)      # no saved state names a room's light rule
        import sky_palette_overlay
        self.assertIn('.awt', sky_palette_overlay.OPAQUE)


class EngineWiringTests(unittest.TestCase):
    def setUp(self):
        self.items = code('aw_items.c')
        self.torch = code('aw_guard_torch.c')

    def test_every_actor_with_a_light_of_its_own_is_a_carrier(self):
        prep = body(self.items, 'void AW_ItemsPrep(edict_t *actor) {')
        # asked for every actor at its spawn, its tag's torch only when its record has none or cannot say
        self.assertIn('got=aw_items_light(actor,lmodel,light);', prep)
        self.assertIn('if(got>0 && lt<0)lt=stick_entry(m);', prep)
        self.assertIn('lown=table[lt].skel && table[lt].bone[1]>=0?light_model(lmodel):-1;', prep)
        self.assertNotIn('if(carries_light(t)){', prep)          # BEFORE: only a model whose tag named the torch
        host = code('aw_mwhost.c')
        self.assertIn('aw_items_light=items_light;aw_items_light_out=items_light_out;', host)
        self.assertIn('AW_ActorCarriedLight(a,row,model,&light[0],&light[2],&light[3],&light[4])',
                      body(host, 'static int items_light('))

    def test_the_stick_figure_bones_are_the_builders(self):
        import skeletal_actor
        bones = skeletal_actor.STICK_BONES
        self.assertEqual(int(re.search(r'#define STICK_WEAPON_BONE (\d+)', self.items).group(1)),
                         bones.index('weapon bone'))
        self.assertEqual(int(re.search(r'#define STICK_SHIELD_BONE (\d+)', self.items).group(1)),
                         bones.index('shield bone'))
        # the shape test and the actor's scale (stick_shape, since ACTOR-RANGED-WEAPON-NOT-HELD-69 shared by the light
        # carriers' entry and the armed actors' without a tag), then the entry made from them (stick_new)
        shape = body(self.items, 'static int stick_shape(model_t *m,float scale[3]) {')
        self.assertIn('AW_SkelLeftArmRoot(tab,STICK_SHIELD_BONE,STICK_WEAPON_BONE)<0', shape)
        self.assertIn('AW_ItemsActorScale(pmdl->scale,block.pose_step,scale)', shape)
        made = body(self.items, 'static int stick_new(model_t *m,unsigned long *made) {')
        self.assertIn('if(!stick_shape(m,fresh.scale) || (at=table_slot())<0)return -1;', made)
        self.assertIn('fresh.bone[0]=STICK_WEAPON_BONE;fresh.bone[1]=STICK_SHIELD_BONE;', made)
        self.assertIn('static int stick_entry(model_t *m) {return stick_new(m,&carried_derived);}', self.items)

    def test_the_left_hand_follows_the_rule_every_frame(self):
        update = body(self.items, 'void AW_ItemsCarriedUpdate(void) {')
        self.assertIn('left=AW_ItemsLeftHand(c->count>0,out,fight==1,shield,hides,c->wet);', update)
        self.assertIn('if(left!=AW_ITEMS_LEFT_LIGHT){light_free(i);continue;}', update)
        self.assertIn('aw_items_light_out(a,c->record_item)', update)         # a light put out in water is gone
        self.assertIn('e->v.classname=item_classname();', update)            # one string a level
        show = body(self.items, 'int AW_ItemsShow(edict_t *actor,edict_t *out[AW_ITEMS_KINDS]) {')
        self.assertNotIn('AW_GuardTorchWanted', show)                         # BEFORE: the torch kept the shield's hand
        self.assertNotIn('ED_NewString', show)                                # HELD-ITEM-NAME-HUNK-GROWS-68
        self.assertEqual(self.items.count('ED_NewString('), 1)

    def test_a_light_put_away_is_released(self):
        free = body(self.items, 'static void light_free(int i) {')
        self.assertIn('ED_Free(carriers[i].light);', free)
        self.assertIn('light_of_edict[n]=0;', free)
        self.assertIn('holding_of_edict[n]=0;', free)
        for head in ('void AW_ItemsSceneReset(void) {', 'static void level_check(void) {'):
            self.assertIn('light_model_count=0;memset(light_models,0,sizeof(light_models));', body(self.items, head))

    def test_the_arm_and_the_flames_are_per_actor_not_per_model(self):
        layer = body(self.items, 'int AW_ItemsTorchLayer(const model_t *m,const void *skel_table,int frame,'
                                 'float *layer_frame,int *root) {')
        self.assertIn('(c=holding(EDICT_NUM(c)))<0', layer)
        self.assertNotIn('AW_GuardTorchWanted', layer)
        self.assertIn('r_alias_layer_entity = e;', code('r_alias.c'))
        update = body(self.torch, 'void AW_GuardTorchUpdate(void)')
        self.assertIn('AW_ItemsCarriedLight(index,fl,&count,&reach,&flicker)', update)
        self.assertNotIn('AW_ItemsLightEmitter(', update)                      # BEFORE: by its model
        draw = body(self.torch, 'void AW_GuardTorchDraw(void)')
        self.assertIn('AW_HeldFlameDraw(guards[i].at[k],guards[i].shape[k],0);', draw)

    def test_the_rule_indoors_and_in_the_ash_storm(self):
        rule = body(self.torch, 'static int automatic_torch(void)')
        self.assertIn('AW_WeatherTorchesNow()', rule)
        self.assertIn('torch_room_now()', rule)
        self.assertNotIn('AW_WeatherFalling', rule)                          # BEFORE: anything falling, ash too
        self.assertIn('torches=AW_WeatherTorches(state.current,state.next,state.progress);', code('aw_weather.c'))

    def test_the_budget_is_named_counted_and_bounded(self):
        # a plain setting, no new cvar (tests/test_resident_registry.py: the resident registry does not grow)
        self.assertIn('int aw_carried_lights=2;', self.torch)
        self.assertNotIn('"aw_carried_lights"', self.torch)
        update = body(self.torch, 'void AW_GuardTorchUpdate(void)')
        self.assertIn('last_budget=budget=AW_CarriedLightBudget((float)aw_carried_lights,GUARD_LIGHTS);', update)
        self.assertIn('else if(!g->light_key)last_light_beyond++;', update)
        torch_h = (SRC / 'aw_torch.h').read_text(encoding='utf-8')
        count = int(re.search(r'#define AW_GUARD_TORCH_LIGHT_COUNT (\d+)', torch_h).group(1))
        key = int(re.search(r'#define AW_GUARD_TORCH_LIGHT_KEY \(-0x([0-9A-Fa-f]+)\)', torch_h).group(1), 16)
        lamp = int(re.search(r'#define AW_LAMP_LIGHT_KEY \(-0x([0-9A-Fa-f]+)\)', torch_h).group(1), 16)
        self.assertLess(key + count - 1, lamp)       # the carried lights' keys end above the night lamps'
        # the console's own words for it
        cmds = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('budget N', next(line for line in cmds.splitlines() if '|guardtorch|' in line))


if __name__ == '__main__':
    unittest.main()
