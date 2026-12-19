# SPDX-License-Identifier: GPL-3.0-only
"""Breath and drowning under water (UNDERWATER-BREATH-62), god mode against every world damage
(GODMODE-LAVA-DEATH-62) and the effect layers CHIM leaves out (BLIGHT-CLOUD-HIDE-62): the rules natively, the
engine's wiring, the builder's settings and the scripts' Water Breathing calls."""
import json
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class BreathRuleTests(unittest.TestCase):
    def test_breath_falls_fills_and_drowns(self):
        native.NativeSourceTests().compile_run('aga_breath_rules_test.c', [SRC / 'aw_breath_rules.c'], cflags=UBSAN)


class BreathWiringTests(unittest.TestCase):
    def test_after_the_lava_through_the_one_damage_check(self):
        self.assertIn('AW_SPIKE_STAGE (AW_SP_LAVA, (AW_LavaPhysics (), AW_BreathPhysics ()));', code('sv_phys.c'))
        self.assertIn('AW_LavaInit();AW_BreathInit();', code('aw_debug.c'))
        self.assertIn('aw_breath_rules.c aw_breath.c', (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8'))
        breath = code('aw_breath.c')
        self.assertIn('AW_CombatHurtPlayer(loss,"drowning");', breath)
        self.assertIn('aw_combat_effect_magnitude(p,AW_EFFECT_WATER_BREATHING)', breath)   # abilities and effects
        self.assertIn('AW_ResetRegister("breath (drowning)",reset_breath,digest_breath);', breath)
        self.assertIn('Cmd_AddCommand("aw_breath",breath_command);', breath)
        self.assertIn('if(strncmp(line,"breath ",7))continue;', breath)
        self.assertIsNone(re.search(r'\b(malloc|calloc|realloc|Hunk_\w+|Z_Malloc|Cache_Alloc)\s*\(', breath))
        ui = code('aw_ui.c')
        self.assertIn('int (*aw_breath_bar)(float *fraction,int *flashing);', ui)
        self.assertIn('aw_breath_bar(&fraction,&flashing)', ui)

    def test_settings_and_sound_come_from_the_master(self):
        import prepare_combat
        self.assertEqual(prepare_combat.BREATH_SETTINGS, ('fHoldBreathTime', 'fSuffocationDamage'))
        self.assertEqual(prepare_combat.BREATH_SOUND, ('drown', 'drown'))
        text = (ROOT / 'tools' / 'prepare_combat.py').read_text(encoding='utf-8')
        self.assertIn("lines += [f'breath {name} {settings[name]:.6g}' for name in BREATH_SETTINGS]", text)
        self.assertIn("lines.append(f'breath sound combat/{key}.wav {seconds:.3f}')", text)
        # UNDERWATER-SOUND-SILENT-70: the "Underwater" record's file and volume byte, read by the engine's breath loader
        self.assertEqual(prepare_combat.UNDERWATER_SOUND, ('underwater', 'Underwater'))
        self.assertIn("lines.append(f'breath underwater combat/{key}.wav {first(fields, \"DATA\")[0]}')", text)
        self.assertIn('Q_sscanf(line+7,"underwater %63s %d",path,&volume_byte)==2', code('aw_breath.c'))
        header = (SRC / 'aw_breath.h').read_text(encoding='utf-8')
        self.assertIn('#define AW_BREATH_SETTING_COUNT %d' % len(prepare_combat.BREATH_SETTINGS), header)
        rules = code('aw_breath_rules.c')
        for name in prepare_combat.BREATH_SETTINGS:
            self.assertIn('"%s"' % name, rules)

    def test_the_underwater_loop_follows_the_camera(self):
        """UNDERWATER-SOUND-SILENT-70: OpenMW 0.53 plays the "Underwater" record looped while the camera is under water
        and ends it when the camera comes up (mwsound/soundmanagerimp.cpp, worldimp.cpp isUnderwater on the camera's
        position). Here: the view's place each frame before the breath, on the area sounds' third 2D loop (never one of
        the eight entity channels), its sample held for the dive and released at the surface."""
        breath = code('aw_breath.c')
        loop = breath[breath.index('static void underwater_loop(void) {'):]
        loop = loop[:loop.index('\n}\n')]
        self.assertIn('VectorCopy(r_refdef.vieworg,at);', loop)
        self.assertIn('listener_under=AW_BreathListenerUnder(SV_PointContents(at),AW_Interior(),at[2]);', loop)
        self.assertIn('under=listener_under && under_path[0];', loop)
        self.assertIn('AW_AreaLoopOn()', loop)
        self.assertIn('if(under_sfx){AW_AreaLoopFlat(UNDER_SLOT,NULL,0);AW_AreaLoopRelease(under_sfx);under_sfx=NULL;}', loop)
        self.assertIn('!AW_AreaLoopHold(under_sfx)', loop)
        self.assertIn('AW_AreaLoopFlat(UNDER_SLOT,under_sfx,AW_AreaLoopRecordVolume(under_volume));', loop)
        self.assertNotIn('S_StartSound', loop)
        physics = breath[breath.index('void AW_BreathPhysics(void) {'):]
        physics = physics[:physics.index('\n}\n')]
        self.assertLess(physics.index('underwater_loop();'), physics.index('breath_player();'))
        self.assertIn('#define UNDER_SLOT 2', breath)
        arealoop = (SRC / 'aw_arealoop.h').read_text(encoding='utf-8')
        self.assertIn('#define AW_AREALOOP_FLAT 4', arealoop)    # with the near-water loop, 3
        # the weather keeps its two 2D loops, 0 and 1
        self.assertIn('static wsound_t loops[2]={{-1,NULL,0},{-1,NULL,0}};', code('aw_weathersnd.c'))

    def test_the_near_water_loop_follows_the_original(self):
        """NEAR-WATER-SOUND-SILENT-70: OpenMW 0.53 loops the [Water] NearWaterOutdoorID / NearWaterIndoorID record at the
        record's volume times the near-water volume (mwsound/watersoundupdater.cpp getVolume, soundmanagerimp.cpp
        updateWaterSound): 1 with the camera under water; outdoors the share of an 8 x 8 grid of terrain points within
        1000 units of the player whose ground is under water, twice over, while his feet are within 1024 of the water
        level; indoors (512 - distance) / 512. Here: the CHIM far layer's ground (the water surface, 0, where the ground
        is under water) and the room's water plane, on the area sounds' fourth 2D loop."""
        breath = code('aw_breath.c')
        volume = breath[breath.index('static float near_water_volume(const edict_t *p,int inside) {'):]
        volume = volume[:volume.index('\n}\n')]
        self.assertIn('float feet=p->v.origin[2]+p->v.mins[2]', volume)
        self.assertIn('if(listener_under)return 1;', volume)
        self.assertIn('if(inside)has=AW_WaterPlaneHere(&water_z);', volume)
        self.assertIn('at[0]=p->v.origin[0]+AW_BreathNearWaterOffset(i,near_points,radius);', volume)
        self.assertIn('if(aw_chim_floor(at,&lowest,&surface) && surface<=0)sea++;', volume)
        self.assertIn('return AW_BreathNearWaterVolume(0,inside,has,water_z,feet,sea,near_points,near_indoor*NEAR_SCALE,',
                      volume)
        loop = breath[breath.index('static void near_water_loop(void) {'):]
        loop = loop[:loop.index('\n}\n')]
        self.assertIn('near_next=realtime+0.1;near_place=inside;near_level=near_water_volume(p,inside);', loop)
        self.assertIn('AW_AreaLoopOn()', loop)
        self.assertIn('AW_AreaLoopFlat(NEAR_SLOT,near_sfx,level*AW_AreaLoopRecordVolume(near_volume[which]));', loop)
        self.assertIn('else if(realtime-near_silent>=NEAR_KEEP){AW_AreaLoopRelease(near_sfx);near_sfx=NULL;near_silent=-1;}',
                      loop)
        self.assertNotIn('S_StartSound', loop)
        physics = breath[breath.index('void AW_BreathPhysics(void) {'):]
        physics = physics[:physics.index('\n}\n')]
        self.assertLess(physics.index('underwater_loop();'), physics.index('near_water_loop();'))
        self.assertLess(physics.index('near_water_loop();'), physics.index('breath_player();'))
        self.assertIn('#define NEAR_SLOT 3', breath)
        self.assertIn('#define NEAR_SCALE 0.25f', breath)
        self.assertIn('Q_sscanf(line+7,"nearwater %3s %63s %d",place,path,&volume_byte)==3', breath)
        self.assertIn('Q_sscanf(line+7,"nearrules %f %d %f %f",&radius,&points,&indoor,&outdoor)==4', breath)
        self.assertIn('int AW_WaterPlaneHere(float *z)', code('aw_water.c'))
        # the far layer keeps the water surface, 0, where the ground is under water and where there is no land
        self.assertRegex((SRC / 'chim' / 'chim_far.c').read_text(encoding='utf-8'), r'#define FLOOR_WATER\s+0\s')
        far = (ROOT / 'tools' / 'chim' / 'far.py').read_text(encoding='utf-8')
        self.assertIn('WATER_LEVEL = 0.0', far)
        self.assertIn('z = WATER_LEVEL if h is None else max(WATER_LEVEL, h * SCALE)', far)

    def test_the_near_water_lines_come_from_the_ini_and_the_records(self):
        import io
        import tempfile
        import wave
        import prepare_combat
        shipped = ('[Water]\nNearWaterRadius=1000\nNearWaterPoints=8\nNearWaterIndoorTolerance=512.0\n'
                   'NearWaterOutdoorTolerance=1024.0\nNearWaterIndoorID=Water Layer\nNearWaterOutdoorID=Water Layer\n')
        values, notes = prepare_combat.near_water_settings(ini_text=shipped)
        self.assertEqual((values, notes), (prepare_combat.NEAR_WATER_FALLBACK, []))
        values, notes = prepare_combat.near_water_settings(
            ini_text='[Water]\nNearWaterRadius=600\nNearWaterPoints=99\n;NearWaterOutdoorTolerance=5\n'
                     '[Other]\nNearWaterIndoorTolerance=5\n')
        self.assertEqual(values['nearwaterradius'], 600.0)
        self.assertEqual(values['nearwaterpoints'], 8)                  # out of range: the shipped value
        self.assertEqual(values['nearwaterindoortolerance'], 512.0)     # only [Water] counts
        self.assertEqual(values['nearwateroutdoortolerance'], 1024.0)   # a comment is no value
        self.assertIn('nearwaterpoints', notes)
        buffer = io.BytesIO()
        with wave.open(buffer, 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050); w.writeframes(b'\0\0' * 64)

        class Assets:
            def __init__(self):
                self.read_paths = []

            def read(self, source):
                self.read_paths.append(source)
                return buffer.getvalue()

        layer = [('NAME', b'Water Layer\0'), ('FNAM', b'Fx\\envrn\\watr_wave.wav\0'), ('DATA', bytes([102, 1, 15]))]
        other = [('NAME', b'Other Water\0'), ('FNAM', b'Fx\\envrn\\other.wav\0'), ('DATA', bytes([200, 0, 0]))]
        kinds = {'SOUN': {'water layer': layer, 'other water': other}}
        with tempfile.TemporaryDirectory() as folder:
            id1 = Path(folder)
            (id1 / 'sound/combat').mkdir(parents=True)
            assets = Assets()
            lines, records = prepare_combat.near_water_lines(kinds, assets, id1, prepare_combat.NEAR_WATER_FALLBACK)
            self.assertEqual(lines, ['breath nearwater out combat/nearwater.wav 102',
                                     'breath nearwater in combat/nearwater.wav 102',
                                     'breath nearrules 1000 8 512 1024'])
            self.assertEqual(records, {'out': 'Water Layer', 'in': 'Water Layer'})
            self.assertEqual(assets.read_paths, ['sound/fx/envrn/watr_wave.wav'])   # one record, read once
            self.assertTrue((id1 / 'sound/combat/nearwater.wav').is_file())
            indoor = dict(prepare_combat.NEAR_WATER_FALLBACK, nearwaterindoorid='Other Water')
            lines, records = prepare_combat.near_water_lines(kinds, Assets(), id1, indoor)
            self.assertEqual(lines[:2], ['breath nearwater out combat/nearwater.wav 102',
                                         'breath nearwater in combat/nearwater_in.wav 200'])
            missing = dict(prepare_combat.NEAR_WATER_FALLBACK, nearwateroutdoorid='No Such', nearwaterindoorid='No Such')
            self.assertEqual(prepare_combat.near_water_lines(kinds, Assets(), id1, missing), ([], {}))

    def test_the_command_is_listed(self):
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        self.assertRegex(catalogue, r'\n[A-Z /]+\|breath\|aw_breath\|')
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('`dbg breath`', page)


class GodModeTests(unittest.TestCase):
    def test_every_world_damage_and_every_script_loss_asks_god_mode(self):
        combat = code('aw_combat.c')
        body = combat[combat.index('int AW_CombatHurtPlayer(float damage,const char *cause) {'):]
        body = body[:body.index('\n}\n')]
        self.assertIn('AW_CombatGodWorldDamage((int)p->v.flags&FL_GODMODE,damage,&world_god_damage)', body)
        host = code('aw_mwhost.c')
        # not const since MWSCRIPT-DERIVED-MAXIMA-NOT-FOLLOWED-68: the followed magicka and fatigue maxima are written
        # back into the record (AW_LevelupSheetStore)
        store = host[host.index('static void player_store(aw_actor_t *a){'):]
        store = store[:store.index('\n}\n')]
        self.assertIn('AW_CombatGodHealth(((int)sv_player->v.flags&FL_GODMODE)!=0,sv_player->v.health,', store)
        # GODMODE-LAVA-DEATH-62 (v0.0.63-dev3): the maximum caps only when the change drained it
        self.assertIn('old_max=aw_character.maximum[0];', store)
        self.assertIn('a->dyn_base[0]<old_max?a->dyn_base[0]:0);', store)
        self.assertIn('God mode is on: no death', code('aw_view.c'))
        # the lava volume and the lava script both reach the player through the one check
        self.assertIn('AW_CombatHurtPlayer(AW_LavaDamage(lava_dps.value,dt),"lava")', code('aw_lava.c'))
        self.assertIn('AW_CombatHurtPlayer(hurt,"lava")', host)


class RaceWaterBreathingTests(unittest.TestCase):
    """UNDERWATER-BREATH-62 (v0.0.63-dev3): an Argonian read Water Breathing 0: the ability's effect has no magnitude
    (stored 0) and the kept value was not read again after the race changed (as many spells removed as added)."""

    def test_no_magnitude_counts_one_and_a_race_change_reads_again(self):
        state = code('aw_actorstate.c')
        passive = state[state.index('float AW_ActorPassiveMagnitude(const aw_actor_t *a,int effect){'):]
        passive = passive[:passive.index('\n}\n')]
        self.assertIn('unit=AW_ActorMagicEffect(effect,&mg) && (mg.flags&AW_MGEF_FLAG_NO_MAGNITUDE);', passive)
        self.assertIn('sum+=unit?1.0f:', passive)
        host = code('aw_mwhost.c')
        spells = host[host.index('static void creation_spells(aw_actor_t *a){'):]
        self.assertIn('creation_generation++;', spells[:spells.index('\n}\n')])
        # the kept answer is read again when the race's spells are applied again (the generation is in its key);
        # since v0.0.68 the answers are kept per actor (AW_ActorPassiveKept, AMBIENT-SOUND-READ-IN-FRAME-68), by the
        # same generation and by the list's own content, and its sums count a no-magnitude effect 1 a spell too
        self.assertIn('return AW_ActorPassiveKept(a,ref,effect,AW_EffectsGeneration()+creation_generation);', host)
        kept = state[state.index('float AW_ActorPassiveKept(const aw_actor_t *a,uint32_t ref,int effect,unsigned long generation){'):]
        kept = kept[:kept.index('\n}\n')]
        self.assertIn('passive_kept[i].generation==generation', kept)
        self.assertIn('passive_kept[i].mix==mix', kept)
        sums = state[state.index('int AW_ActorPassiveSums(const aw_actor_t *a,aw_passive_sum_t *out,int max,int *more){'):]
        self.assertIn('(mg.flags&AW_MGEF_FLAG_NO_MAGNITUDE))out[j].value=(float)hits[j];', sums[:sums.index('\n}\n')])

    def test_an_emptied_player_record_gets_the_race_spells_again(self):
        # v0.0.63-dev5 release check: a loaded game (and the arrival snapshot's restore) empties the actor pool, the
        # player's record with it, while the applied race stayed the same, so the race's abilities were never added
        # back; the pool's epoch makes creation_spells apply everything again (the harness in test_actorstate.py
        # shows the added ability gone after a load and the epoch moved)
        state = code('aw_actorstate.c')
        empty = state[state.index('static void pool_empty(void){'):]
        self.assertIn('pool_epoch++;', empty[:empty.index('\n}\n')])
        host = code('aw_mwhost.c')
        spells = host[host.index('static void creation_spells(aw_actor_t *a){'):]
        spells = spells[:spells.index('\n}\n')]
        self.assertIn('if(applied_epoch!=AW_ActorStateEpoch()){applied_race=applied_birth=applied_class=-2;applied_n=0;}',
                      spells)
        self.assertLess(spells.index('applied_epoch!=AW_ActorStateEpoch()'), spells.index('aw_character.race==applied_race'))
        self.assertIn('applied_epoch=AW_ActorStateEpoch();', spells)

    def test_the_argonian_breathing_is_a_cast_spell_never_always_active(self):
        """UNDERWATER-BREATH-62 (v0.0.72): the original's Argonian water breathing is the race's spell "argonian
        breathing" (Morrowind.esm: the Argonian race's spell list; its record a spell, type 0, cost 5, always succeeds,
        Water Breathing on self for 120 s), not an ability, and no race, birthsign or ability of the three masters gives
        water breathing for good. OpenMW 0.51 (read not copied, mwmechanics/activespells.cpp) applies every spell of an
        actor's list as always active except a spell and a power, which work only when cast; decided for the project on
        10 November 2026. So a castable spell or a power of the list never counts as always active: an Argonian breathes
        under water for the 120 s after casting it, and reads Water Breathing 0 before (as a play check of 3 December
        2026 saw, without casting). An always-active water breathing for the race would leave the original."""
        state = code('aw_actorstate.c')
        for head in ('float AW_ActorPassiveMagnitude(const aw_actor_t *a,int effect){',
                     'int AW_ActorPassiveSums(const aw_actor_t *a,aw_passive_sum_t *out,int max,int *more){'):
            fn = state[state.index(head):]
            fn = fn[:fn.index('\n}\n')]
            self.assertIn('if(type<0 || type==0 || type==5)continue;', fn, head)
        # the breath reads the active effects (a cast spell, a potion, a worn item) and the always-active list only
        breath = code('aw_breath.c')
        self.assertIn('return aw_combat_effect_magnitude(p,AW_EFFECT_WATER_BREATHING);', breath)
        self.assertNotIn('argonian', breath.lower())


class WaterBreathingScriptTests(unittest.TestCase):
    def test_get_set_and_mod_go_through_the_host(self):
        from mwscript.functions import FUNCTION_NUMBERS, HOST, HOST_EFFECTS
        names = ('getwaterbreathing', 'setwaterbreathing', 'modwaterbreathing')
        self.assertTrue(set(names) <= HOST)
        self.assertTrue({'setwaterbreathing', 'modwaterbreathing'} <= HOST_EFFECTS)
        header = (SRC / 'aw_mwcode.h').read_text(encoding='utf-8')
        for name in names:
            self.assertIn('#define AWF_%s %d' % (name.upper(), FUNCTION_NUMBERS[name]), header)
        self.assertIn('{AWF_GETWATERBREATHING,AWF_SETWATERBREATHING,AWF_MODWATERBREATHING,AW_EFFECT_WATER_BREATHING,-1,-1}',
                      code('aw_mwhost.c'))


class EffectLayerTests(unittest.TestCase):
    def test_the_blight_cloud_is_left_out_and_recorded(self):
        from chim.build import effect_layer_models, effect_layer_references
        models = effect_layer_models()
        self.assertIn('f/active_blight_large.nif', models)
        self.assertEqual(models['f/active_blight_large.nif']['bug'], 'CHIM-DAGOTH-UR-RUIN-CYLINDER-44')
        refs = [{'number': 7, 'model': 'f\\Active_Blight_Large.NIF', 'id': 'blight cloud'},
                {'number': 3, 'model': 'x\\ex_dwrv_ruin20.nif'},
                {'number': 5, 'model': 'meshes/f/active_blight_large.nif'}]
        kept, removed = effect_layer_references(refs, models)
        self.assertEqual([r['number'] for r in kept], [3])
        self.assertEqual(removed, [5, 7])
        self.assertEqual(effect_layer_references(refs[1:2], models), (refs[1:2], []))
        config = json.loads((ROOT / 'config' / 'chim-effect-layers.json').read_text(encoding='utf-8'))
        for entry in config['models'].values():
            self.assertTrue(entry['reason'] and entry['bug'])
        build = (ROOT / 'tools' / 'chim' / 'build.py').read_text(encoding='utf-8')
        self.assertIn("parity['effect_layers_removed'] = effect_removed", build)
        self.assertLess(build.index("parity['harvest_removed'] = sorted(removed)"),
                        build.index('selected, effect_removed = effect_layer_references(selected)'))


if __name__ == '__main__':
    unittest.main()
