# SPDX-License-Identifier: GPL-3.0-only
"""The area sounds (SOUND-MARKERS-58, v0.0.70): the sound markers' and the scripted objects' loops and the placed
lights' own sounds on one route beside the mixer's eight entity channels (engine/aga/src/aw_arealoop.c; its native
test is tests/aga_arealoop_test.c in test_aga_native_source). Here: the engine's wiring (a script's 3D loop is an
area source with OpenMW's volume curve and hearing distances, never an entity channel's sound, and never restarted at
the script's own object; the lights' rows are read at the map change; the mixer's hooks), the builder's LSND rows
(tools/mwscript/compiler.py light_sounds, awms.py light_sound_section) and the setting's console line."""
import re
import struct
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))

from mwscript import awms  # noqa: E402
from mwscript.compiler import (BIND_INTERIOR, BIND_PRESENTED, light_sound_order,  # noqa: E402
                               light_sounds)
from mwscript.codegen import Table  # noqa: E402


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


def body(name, head):
    text = code(name)
    start = text.index(head)
    depth, i = 0, text.index('{', start)
    while True:
        if text[i] == '{':
            depth += 1
        elif text[i] == '}':
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
        i += 1


class EngineWiringTests(unittest.TestCase):
    def test_a_script_loop_is_an_area_source_not_an_entity_channel_sound(self):
        # Until v0.0.70 a PlayLoopSound3D(VP) took one of the eight entity channels (S_StartSound) and started again
        # from the script's own object each time its sample ended: a cave's drips could take a voice's channel
        host = body('aw_mwhost.c', 'static void host_sound(')
        loop = host[host.index('if(how==AW_MWSND_LOOP){'):]
        loop = loop[:loop.index('return;\n    }') + len('return;\n    }')]
        self.assertIn('AW_AreaLoopStart(AW_AREALOOP_SCRIPT(slot),s,at,gain*AW_AreaLoopRecordVolume(vol),'
                      'near_units*0.25f,', loop)
        self.assertIn('far_units*0.25f,loop_reference(instance,target))', loop)
        self.assertNotIn('S_StartSound', loop)
        self.assertIn('loops[slot].until=1.0e30f', loop)   # GetSoundPlaying reads 1 until StopSound
        # the one-shot path never meets a loop: it ends one of the same sound on the object first
        self.assertIn('if(loops[slot].used && loops[slot].area){AW_AreaLoopStop(AW_AREALOOP_SCRIPT(slot));', host)

    def test_a_named_object_without_an_entity_sounds_where_it_stands(self):
        # MWSCRIPT-SOUND-NO-ENTITY-72 (OpenMW 0.53 soundextensions.cpp OpPlaySound3D: playSound3D on any reference, at its
        # place): the two spherical doors Dagoth Ur's first form opens play "Door Stone Open" from his script; they are
        # scripted movers with no entity of their own, and the sound was dropped
        host = body('aw_mwhost.c', 'static void host_sound(')
        fallback = 'if(ref && (AW_MoverOrigin(ref,at) || (AW_MoverAdopt(ref,NULL) && AW_MoverOrigin(ref,at)))){entity=0;placed=1;}'
        self.assertIn('uint32_t ref=transform_reference(instance,target);', host)
        self.assertIn(fallback, host)
        self.assertIn('if(entity<0 && target!=AW_MWVM_PLAYER && target!=AW_MWVM_SELF){', host)
        self.assertLess(host.index(fallback), host.index('if(entity<0 || !AW_MwvmSound('))
        # counted only where a sound really starts: after S_StartSound, after a loop's area source started
        self.assertLess(host.index('S_StartSound(loops[slot].entity,CHAN_SCRIPT,s,at,gain,attenuation);'),
                        host.rindex('sounds_played++;'))
        self.assertIn('far_units*0.25f,loop_reference(instance,target))){loops[slot].area=0;sounds_missed++;}', host)
        self.assertEqual(host.count('if(slot<0){sounds_missed++;return;}'), 2)
        status = code('aw_mwhost.c')
        self.assertIn('script sounds: %lu played, %lu of them at a placement "\n', status)
        self.assertIn('"without an entity, %lu not played (no place, no sample)\\n",placed_turns,sounds_played,sounds_placed,',
                      status)

    def test_the_tick_never_restarts_an_area_loop(self):
        tick = body('aw_mwhost.c', 'void AW_MwscriptTick(float dt){')
        area = tick.index('if(loops[i].area){')
        restart = tick.index('host_sound(instance,AW_MWVM_SELF,sound,AW_MWSND_LOOP,gain,1.0f);')
        self.assertLess(area, restart)
        self.assertIn('AW_AreaLoopMove(AW_AREALOOP_SCRIPT(i),e->v.origin);', tick)
        self.assertIn('if(area_settle_pending){area_settle_pending=0;AW_AreaLoopSettle();}', tick)
        stop = body('aw_mwhost.c', 'static void loop_stop(int i){')
        self.assertIn('AW_AreaLoopStop(AW_AREALOOP_SCRIPT(i))', stop)

    def test_the_map_change_resets_and_reads_the_light_sounds(self):
        attach = body('aw_mwhost.c', 'static void attach_map(void){')
        self.assertIn('AW_AreaLoopReset();', attach)
        self.assertLess(attach.index('attach_light_sounds(f,base,outdoors,room,shift);'), attach.index('fclose(f);\n'
                                                                                                        '    VectorCopy'))
        reset = body('aw_mwhost.c', 'void AW_MwscriptServerReset(void){')
        self.assertIn('AW_AreaLoopReset();', reset)
        lights = body('aw_mwhost.c', 'static void attach_light_sounds(')
        self.assertIn('AW_MwvmSection("LSND",&offset,&rows,&bytes)', lights)
        self.assertIn('AW_AreaLoopStart(AW_AREALOOP_LIGHT(r),s,local,AW_AreaLoopRecordVolume(vol),', lights)
        self.assertIn('local[i]=source[i]*0.25f+shift[i]', lights)
        self.assertIn('AW_WorldContains(sv.name,local)', lights)
        self.assertIn('aw_arealoop_gone=AW_ObjectDisabled;', code('aw_mwhost.c'))

    def test_the_mixer_calls_the_route(self):
        dma = code('snd_dma.c')
        self.assertIn('S_AreaUpdateHook (listener_origin, listener_right);',
                      body('snd_dma.c', 'void S_Update(vec3_t origin'))
        self.assertIn('if (S_AreaUsesHook && S_AreaUsesHook (sfx))', body('snd_dma.c', 'qboolean S_SfxFree (sfx_t *sfx)'))
        self.assertIn('S_AreaSilenceHook ();', body('snd_dma.c', 'void S_StopAllSounds(qboolean clear)\n{'))
        paint = body('snd_mix.c', 'void S_PaintChannels(int endtime)')
        self.assertIn('if (S_AreaPaintHook && !debug_movie && !aw_loading_music)', paint)
        self.assertLess(paint.index('S_AreaPaintHook (paintedtime, end);'), paint.index('S_TransferPaintBuffer(end);'))
        self.assertIn('AW_AreaLoopInit ();', code('host.c'))
        self.assertIn(' aw_arealoop.c ', (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8'))
        files = (ROOT / 'tools/release-files.json').read_text(encoding='utf-8')
        for name in ('aw_arealoop.c', 'aw_arealoop.h'):
            self.assertIn('"engine/aga/src/%s"' % name, files)
        self.assertIn('void (*S_AreaUpdateHook)', dma)

    def test_the_route_never_takes_an_entity_channel(self):
        route = code('aw_arealoop.c')
        for call in ('S_StartSound', 'SND_PickChannel', 'S_StopSound', 'S_StaticSound'):
            self.assertNotIn(call, route)
        self.assertIsNone(re.search(r'channels\[[^\]]*\]\.\w+\s*=(?!=)', route))   # the entity channels only read
        # the mixer never reads a sample from disk: only what is in memory is painted
        paint = body('aw_arealoop.c', 'void AW_AreaLoopPaint(int start,int end){')
        self.assertNotIn('S_LoadSound', paint)
        self.assertIn('Cache_Check(&m->sfx->cache)', paint)

    def test_no_function_the_68040_fpu_lacks(self):
        # the engine build refuses code that reaches an instruction the 68040's FPU does not have (fpu-unimplemented):
        # OpenMW's volume curve is worked out by squaring its step, never with pow, exp or log
        route = code('aw_arealoop.c')
        for name in ('pow', 'powf', 'exp', 'expf', 'log', 'log10', 'sin', 'cos', 'atan2'):
            self.assertIsNone(re.search(r'\b%s\s*\(' % name, route), name)
        self.assertIn('#define VOLUME_STEP 0.9849978762491597', route)

    def test_the_setting_and_its_console_line(self):
        route = code('aw_arealoop.c')
        self.assertIn('static cvar_t area_sounds={"aw_area_sounds","1",true,false,1};', route)
        self.assertIn('Cmd_AddCommand("aw_areasounds_cmd",command);', route)
        lines = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8').splitlines()
        row = [line for line in lines if line.startswith('AUDIO|areasounds|')]
        self.assertEqual(len(row), 1)
        self.assertEqual(row[0].split('|')[2], 'aw_areasounds_cmd')
        self.assertIn('default on, saved', row[0])
        self.assertIn('no argument toggles; status]', row[0])
        self.assertIn('`dbg areasounds`', (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))


def program(lights, placed, addon=(), rooms=None, mapped=('fire 40', 'power light 50')):
    data = SimpleNamespace(light_sounds=lights, _placed_mw=list(placed), _placed_addon=list(addon),
                           interior_numbers=rooms or {})
    p = SimpleNamespace(data=data, sounds=Table(), presented={})

    def sound(name, script):
        key = name.casefold()
        if key in p.sounds.index:
            return p.sounds.index[key]
        return p.sounds.get(key, {'id': name, 'resolved': key in mapped})
    p.sound = sound
    return p


def ref(number, ident, interior=False, cell=(0, 0), position=(10.4, 20.6, 30.0), master=None):
    out = {'reference': number, 'id': ident, 'interior': interior, 'cell': cell, 'position': list(position)}
    if master:
        out['master'] = master
    return out


class LightSoundRowsTests(unittest.TestCase):
    LIGHTS = {'light_com_torch_01': ('fire 40', 0x0B), 'light_dwrv_lamp': ('power light 50', 0),
              'light_off': ('fire 40', 0x20), 'light_unmapped': ('bm big fire', 0)}

    def test_rows_follow_openmw_and_sort_outdoors_first_then_rooms(self):
        placed = [ref(30, 'light_com_torch_01', True, 'Arrille\'s Tradehouse', (1, 2, 3)),
                  ref(10, 'Light_Com_Torch_01', False, (-2, -9)),
                  ref(20, 'light_dwrv_lamp', True, 'Arkngthand, Hall of Centrifuge'),
                  ref(25, 'light_off', True, 'Arrille\'s Tradehouse'),
                  ref(26, 'light_unmapped', False, (1, 1)),
                  ref(27, 'misc_com_bucket_01', True, 'Arrille\'s Tradehouse'),
                  ref(31, 'light_com_torch_01', True, 'Arrille\'s Tradehouse')]
        rooms = {'arrille\'s tradehouse': 7, 'arkngthand, hall of centrifuge': 3}
        p = program(self.LIGHTS, placed, rooms=rooms)
        rows, counts = light_sounds(p)
        self.assertEqual([r['reference'] for r in rows], [10, 20, 30, 31])   # outdoors, then rooms 3 and 7
        self.assertEqual(counts, {'outdoors': 1, 'rooms': 3, 'off_by_default': 1, 'sound_not_mapped': 1})
        out, hall, inn = rows[0], rows[1], rows[2]
        self.assertEqual((out['flags'], out['cell'], out['position']), (0, (-2, -9), [10, 21, 30]))
        self.assertEqual((hall['flags'], hall['cell']), (BIND_INTERIOR, 3))
        self.assertEqual((inn['flags'], inn['cell'], inn['position']), (BIND_INTERIOR, 7, [1, 2, 3]))
        self.assertEqual(p.sounds.rows[out['sound']]['id'], 'fire 40')
        self.assertEqual(p.sounds.rows[hall['sound']]['id'], 'power light 50')
        self.assertEqual(out['sound'], inn['sound'])   # one SNDS row a sound

    def test_only_the_bound_expansions_lights(self):
        addon = [ref(0x10000005, 'light_dwrv_lamp', True, 'Mournhold Temple', master='Tribunal.esm'),
                 ref(0x20000006, 'light_dwrv_lamp', False, (-20, 20), master='Bloodmoon.esm')]
        p = program(self.LIGHTS, [], addon=addon, rooms={'mournhold temple': 900})
        self.assertEqual(light_sounds(p)[0], [])
        rows = light_sounds(program(self.LIGHTS, [], addon=addon, rooms={'mournhold temple': 900}),
                            addons=('Tribunal.esm',))[0]
        self.assertEqual([r['reference'] for r in rows], [0x10000005])

    def test_the_section_bytes_and_the_order_check(self):
        rows = [{'reference': 10, 'sound': 3, 'flags': 0, 'cell': (-2, -9), 'position': [1, -2, 3]},
                {'reference': 40, 'sound': 4, 'flags': BIND_INTERIOR | BIND_PRESENTED, 'cell': 9, 'position': [5, 6, 7]},
                {'reference': 30, 'sound': 3, 'flags': BIND_INTERIOR, 'cell': 7, 'position': [8, 9, 10]}]
        self.assertEqual(sorted(rows, key=light_sound_order), rows)   # a presented district's row is outdoors
        raw, n = awms.light_sound_section(rows)
        self.assertEqual((n, len(raw)), (3, 72))
        self.assertEqual(struct.unpack('>IHHhhiii', raw[:24]), (10, 3, 0, -2, -9, 1, -2, 3))
        self.assertEqual(struct.unpack('>IHHHhiii', raw[48:]), (30, 3, BIND_INTERIOR, 7, 0, 8, 9, 10))
        with self.assertRaises(ValueError):
            awms.light_sound_section(list(reversed(rows)))

    def test_the_file_carries_the_section_on_disk(self):
        self.assertIn('LSND', awms.ORDER)
        self.assertGreater(awms.ORDER.index('LSND'), awms.ORDER.index('BIND'))   # on disk, not resident
        host = code('aw_mwhost.c')
        limit = int(re.search(r'#define AW_MWSCRIPT_SECTIONS (\d+)', host).group(1))
        self.assertGreaterEqual(limit, len(awms.ORDER) + 8)


if __name__ == '__main__':
    unittest.main()
