# SPDX-License-Identifier: GPL-3.0-only
"""The animated objects' own sounds (ACTIVATOR-OWN-SOUND-SILENT-70, v0.0.70): an activator, container, door or light
whose model has keyframes of its own loops its idle animation and plays each of its 'sound:' keys at the object as the
animation passes it (OpenMW 0.53 mwmechanics/character.cpp): the silt striders' call, the Clockwork City's spike traps.
Here: the builder's schedule from a keyframe file's text keys (tools/mwscript/objectsound.py idle_schedule; the keys of
the three masters' models, as their keyframe files carry them, give SHIPPED), the OSND rows of the placements and their
bytes, the file's section, and the engine's wiring (the rows read at the map change, each a timed one-shot of the area
route, never an entity channel; the clocks held while the game is paused). The engine's timed one-shots are tested
natively in tests/aga_arealoop_test.c (test_aga_native_source)."""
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
if str(ROOT / 'tests') not in sys.path:
    sys.path.append(str(ROOT / 'tests'))   # the shared fixtures (test_mwscript), behind src and tools

from mwscript import awms  # noqa: E402
from mwscript import objectsound as O  # noqa: E402
from mwscript.codegen import Table  # noqa: E402
from mwscript.compiler import BIND_INTERIOR, BIND_PRESENTED  # noqa: E402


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


# The text keys of the three masters' keyframe files with sound keys in their idle group, as the game data carries them
# (read 29 November 2026 with creature_pose.load_kf: times in seconds, the lines lower case)
STRIDER_KEYS = [(0.0666667, 'idle: start'), (6.6, 'sound: silt_1'), (13.2666664, 'sound: silt_2'),
                (26.6666660, 'idle: stop'), (26.6666660, 'idle2: start'), (26.6666660, 'idle2: loop start'),
                (36.7333336, 'sound: silt_3'), (53.3333321, 'idle2: stop'), (53.3333321, 'idle2: loop stop')]
SPIKE_KEYS = [(0.0, 'idle: start'), (0.0, 'sound: sothaspikes'), (0.5, 'sound: sothaspikes'),
              (1.0, 'sound: sothaspikes'), (1.5, 'sound: sothaspikes'), (2.5, 'idle: stop')]
WERE_KEYS = [(0.0, 'idle: start'), (0.1333333, 'sound: werehowl'), (2.0, 'idle: stop')]


class IdleScheduleTests(unittest.TestCase):
    def test_the_games_keys_give_the_shipped_table(self):
        def folded(schedule):
            return (schedule[0], tuple((t, s.casefold()) for t, s in schedule[1]))
        self.assertEqual(O.idle_schedule(STRIDER_KEYS), folded(O.SHIPPED['r/siltstrider.nif']))
        self.assertEqual(O.idle_schedule(SPIKE_KEYS), folded(O.SHIPPED['i/act_sotha_spikes.nif']))
        self.assertEqual(O.idle_schedule(WERE_KEYS), folded(O.SHIPPED['were_morph.nif']))
        self.assertEqual(O.SHIPPED['were_morph01.nif'], O.SHIPPED['were_morph.nif'])

    def test_only_the_idle_groups_keys(self):
        # Silt_3 lies in idle2, a group a script plays: not the looping idle's
        period, keys = O.idle_schedule(STRIDER_KEYS)
        self.assertEqual(period, 26.6)
        self.assertNotIn('silt_3', [s for _, s in keys])
        self.assertIsNone(O.idle_schedule([(0.0, 'open: start'), (0.5, 'sound: door'), (1.0, 'open: stop')]))
        self.assertIsNone(O.idle_schedule([(0.0, 'idle: start'), (1.0, 'idle: stop')]))   # no key: nothing to play

    def test_a_soundgen_key_in_an_idle_group_is_refused(self):
        with self.assertRaises(ValueError):
            O.idle_schedule([(0.0, 'idle: start'), (0.4, 'soundgen: moan'), (1.0, 'idle: stop')])

    def test_the_kinds_openmw_animates(self):
        self.assertEqual(O.ANIMATED, ('ACTI', 'CONT', 'DOOR', 'LIGH'))
        from mwscript import gamedata
        self.assertTrue(all(k in gamedata.SCRIPTED for k in O.ANIMATED))   # their placements are kept (_placed_mw)


def program(models, placed, addon=(), rooms=None, mapped=('silt_1', 'silt_2', 'sothaspikes'), presented=None):
    data = SimpleNamespace(object_models=models, _placed_mw=list(placed), _placed_addon=list(addon),
                           interior_numbers=rooms or {})
    p = SimpleNamespace(data=data, sounds=Table(), presented=presented or {})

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


class ObjectSoundRowsTests(unittest.TestCase):
    MODELS = {'a_siltstrider': 'r/siltstrider.nif', 'act_sotha_spikes': 'i/act_sotha_spikes.nif',
              'ex_common_door': 'x/ex_common_door.nif', 'bm_wereeffect': 'were_morph.nif'}

    def test_a_row_per_key_outdoors_first_then_the_rooms(self):
        placed = [ref(40, 'a_siltstrider', False, (-2, -9), (-11420.0, -70960.2, 760.0)),
                  ref(41, 'ex_common_door', False, (-2, -9)),
                  ref(12, 'A_SiltStrider', False, (-3, -2))]
        addon = [ref(0x10000020, 'act_sotha_spikes', True, 'Sotha Sil, Dome of Kasia', (1, 2, 3), 'Tribunal.esm')]
        p = program(self.MODELS, placed, addon=addon, rooms={'sotha sil, dome of kasia': 830})
        rows, counts = O.object_sounds(p, addons=('Tribunal.esm',))
        self.assertEqual([(r['reference'], r['offset']) for r in rows],
                         [(12, 653), (12, 1320), (40, 653), (40, 1320),
                          (0x10000020, 0), (0x10000020, 50), (0x10000020, 100), (0x10000020, 150)])
        self.assertEqual(counts, {'outdoors': 2, 'rooms': 1})
        strider = rows[2]
        self.assertEqual((strider['flags'], strider['cell'], strider['position'], strider['period']),
                         (0, (-2, -9), [-11420, -70960, 760], 2660))
        self.assertEqual(p.sounds.rows[strider['sound']]['id'], 'Silt_1')
        self.assertEqual(p.sounds.rows[rows[3]['sound']]['id'], 'Silt_2')
        spike = rows[4]
        self.assertEqual((spike['flags'], spike['cell'], spike['period']), (BIND_INTERIOR, 830, 250))
        self.assertEqual(len({r['sound'] for r in rows}), 3)    # one SNDS row a sound
        # the expansions' placements only for the worlds the image binds
        self.assertEqual(len(O.object_sounds(p)[0]), 4)

    def test_a_key_without_a_converted_file_is_left_out(self):
        p = program(self.MODELS, [ref(40, 'a_siltstrider')], mapped=('silt_1',))
        rows, counts = O.object_sounds(p)
        self.assertEqual([r['offset'] for r in rows], [653])
        self.assertEqual(counts, {'outdoors': 1, 'keys_not_mapped': 1})
        self.assertEqual(O.object_sounds(program(self.MODELS, [ref(40, 'a_siltstrider')], mapped=()))[1],
                         {'keys_not_mapped': 2})

    def test_a_presented_districts_object_keeps_its_moved_place(self):
        import mwscript.compiler as C
        moved = []
        original = C.presented_spot
        try:
            C.presented_spot = lambda program, r: moved.append(r['reference']) or [5.0, 6.0, 7.0]
            rows, _ = O.object_sounds(program(self.MODELS, [ref(40, 'a_siltstrider', True, 'Mournhold, Plaza')],
                                              rooms={'mournhold, plaza': 3}))
        finally:
            C.presented_spot = original
        self.assertEqual(moved, [40])
        self.assertEqual((rows[0]['flags'], rows[0]['position']), (BIND_INTERIOR | BIND_PRESENTED, [5, 6, 7]))

    def test_the_section_bytes_and_its_checks(self):
        rows = [{'reference': 12, 'sound': 3, 'flags': 0, 'cell': (-3, -2), 'position': [1, -2, 3], 'period': 2660,
                 'offset': 653},
                {'reference': 12, 'sound': 4, 'flags': 0, 'cell': (-3, -2), 'position': [1, -2, 3], 'period': 2660,
                 'offset': 1320},
                {'reference': 30, 'sound': 5, 'flags': BIND_INTERIOR, 'cell': 830, 'position': [8, 9, 10],
                 'period': 250, 'offset': 0}]
        raw, n = O.object_sound_section(rows)
        self.assertEqual((n, len(raw)), (3, 84))
        self.assertEqual(struct.unpack('>IHHhhiiiHH', raw[:28]), (12, 3, 0, -3, -2, 1, -2, 3, 2660, 653))
        self.assertEqual(struct.unpack('>IHHHhiiiHH', raw[56:]), (30, 5, BIND_INTERIOR, 830, 0, 8, 9, 10, 250, 0))
        self.assertEqual(O.object_sound_section([]), (b'', 0))
        with self.assertRaises(ValueError):
            O.object_sound_section([rows[1], rows[0], rows[2]])   # not in the order
        with self.assertRaises(ValueError):
            O.object_sound_section([dict(rows[0], offset=2660)])  # a key past its group's end
        self.assertEqual(O.centis(26.6), 2660)
        with self.assertRaises(ValueError):
            O.centis(700.0)


class FileAndStageTests(unittest.TestCase):
    def test_the_file_carries_the_section_on_disk(self):
        self.assertIn('OSND', awms.ORDER)
        self.assertGreater(awms.ORDER.index('OSND'), awms.ORDER.index('BIND'))   # on disk, read at the map change
        self.assertNotIn('OSND', awms.RESIDENT)
        limit = int(re.search(r'#define AW_MWSCRIPT_SECTIONS (\d+)', code('aw_mwhost.c')).group(1))
        self.assertGreaterEqual(limit, len(awms.ORDER) + 8)

    def test_the_stage_interns_the_sounds_before_the_file_is_written(self):
        stage = (ROOT / 'tools' / 'prepare_mwscript.py').read_text(encoding='utf-8')
        self.assertLess(stage.index('program.object_sounds, object_counts = object_sounds(program, addons=addons)'),
                        stage.index('raw, sizes = awms.write(program, compiled, binds, conf)'))
        self.assertIn("'object_sounds': dict(object_counts,", stage)
        from mwscript.ident import compiler_files
        self.assertIn(ROOT / 'tools' / 'mwscript' / 'objectsound.py', compiler_files())   # in the stage's unit key

    def test_the_file_carries_a_placed_striders_two_calls(self):
        import shutil
        import tempfile
        import test_mwscript as M
        from mwscript.compiler import bindings, compile_program
        from mwscript.gamedata import GameData
        from mwscript.media import MediaMap
        records = [M.soun('Silt_1', 'Cr\\silt\\silt01.wav', 255, 20, 100),
                   M.soun('Silt_2', 'Cr\\silt\\silt02.wav', 255, 20, 100),
                   M.record('ACTI', M.sub('NAME', 'a_siltstrider'), M.sub('MODL', 'r\\Siltstrider.NIF'),
                            M.sub('FNAM', 'Silt Strider')),
                   M.record('STAT', M.sub('NAME', 'ex_rock'), M.sub('MODL', 'r\\Siltstrider.NIF')),
                   M.cell_exterior(-3, -10, [(500, 'a_siltstrider', (-11420.0, -70960.0, 760.0)),
                                             (501, 'ex_rock', (0.0, 0.0, 0.0))])]
        cat = M.catalogue()
        for n, f in enumerate(('silt01', 'silt02')):
            cat['entries'].append({'source': 'sound/cr/silt/%s.wav' % f, 'category': 'effects', 'status': 'included',
                                   'path': 'sound/pool/a%016x.wav' % (0x5170000 + n), 'frames': 52000})
        d = Path(tempfile.mkdtemp(prefix='aw-object-sounds-'))
        try:
            (d / 'Morrowind.esm').write_bytes(M.master_bytes(records=records))
            data = GameData().load(d)
            prog, compiled = compile_program(data, MediaMap(data, cat, M.SOUNDTRACK), handwritten=(), rooms=M.ROOMS)
            prog.object_sounds, counts = O.object_sounds(prog)
            raw = awms.write(prog, compiled, bindings(prog, compiled))[0]
        finally:
            shutil.rmtree(d, ignore_errors=True)
        self.assertEqual(data.object_models.get('a_siltstrider'), 'r/siltstrider.nif')
        self.assertNotIn('ex_rock', data.object_models)          # a static is not animated, whatever its model
        self.assertEqual(counts, {'outdoors': 1})
        f = awms.read(raw)
        self.assertEqual((f['OSND_rows'], len(f['OSND'])), (2, 56))
        rows = [struct.unpack_from('>IHHhhiiiHH', f['OSND'], 28 * k) for k in range(2)]
        self.assertEqual([r[0] for r in rows], [500, 500])
        self.assertEqual([r[3:] for r in rows], [(-3, -10, -11420, -70960, 760, 2660, 653),
                                                 (-3, -10, -11420, -70960, 760, 2660, 1320)])

        def pool(k):
            return f['SNDS'][18 * k:18 * k + 8].hex()
        self.assertEqual([pool(r[1]) for r in rows], ['%016x' % 0x5170000, '%016x' % 0x5170001])
        self.assertEqual(f['SNDS'][18 * rows[0][1] + 10], 255)   # the record's volume byte
        # on disk: past the resident end, read at the map change only
        for i in range(struct.unpack_from('>H', raw, 6)[0]):
            tag, offset = struct.unpack_from('>4sI', raw, 16 + 16 * i)
            if tag == b'OSND':
                self.assertGreaterEqual(offset, f['resident'])


class EngineWiringTests(unittest.TestCase):
    def test_the_rows_are_read_at_the_map_change_as_timed_one_shots(self):
        attach = body('aw_mwhost.c', 'static void attach_map(void){')
        self.assertLess(attach.index('attach_light_sounds(f,base,outdoors,room,shift);'),
                        attach.index('attach_object_sounds(f,base,outdoors,room,shift);'))
        self.assertLess(attach.index('attach_object_sounds(f,base,outdoors,room,shift);'),
                        attach.index('fclose(f);\n    VectorCopy'))
        rows = body('aw_mwhost.c', 'static void attach_object_sounds(')
        self.assertIn('AW_MwvmSection("OSND",&offset,&rows,&bytes)', rows)
        self.assertIn('AW_AreaLoopPulse(AW_AREALOOP_OBJECT(r),s,local,AW_AreaLoopRecordVolume(vol),', rows)
        self.assertIn('((row[24]<<8)|row[25])/100.0f', rows)
        self.assertIn('((row[26]<<8)|row[27])/100.0f', rows)
        self.assertIn('local[i]=source[i]*0.25f+shift[i]', rows)
        self.assertIn('AW_WorldContains(sv.name,local)', rows)
        for call in ('S_StartSound', 'S_StaticSound', 'SND_PickChannel'):
            self.assertNotIn(call, rows)

    def test_the_route_plays_them_held_while_paused(self):
        update = body('aw_arealoop.c', 'void AW_AreaLoopUpdate(const vec3_t listener,const vec3_t right,float dt){')
        self.assertIn('if(!(aw_arealoop_paused && aw_arealoop_paused()))for(i=0;i<npulses;i++){', update)
        self.assertIn('while(q->next<=0)q->next+=q->period;', update)
        self.assertIn('if(on && !q->gone && AW_AreaLoopOnceAt(q->sfx,q->origin,q->volume,q->near_units,q->far_units))',
                      update)
        self.assertIn('if(gain<1.0f/512 && !o->started)continue;', update)
        reset = body('aw_arealoop.c', 'void AW_AreaLoopReset(void){')
        self.assertIn('npulses=0;', reset)
        settle = body('aw_arealoop.c', 'void AW_AreaLoopSettle(void){')
        self.assertIn('load(pulses[i].sfx,1);', settle)
        self.assertIn('aw_arealoop_paused=world_paused;', code('aw_weathersnd.c'))
        self.assertIn('paused=world_paused();', body('aw_weathersnd.c', 'static void weather_sound_frame(float dt){'))

    def test_the_status_and_the_console_line(self):
        self.assertIn('timed sounds (the animated objects\' keys)', code('aw_arealoop.c'))
        lines = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
        row = [line for line in lines if line.startswith('AUDIO|areasounds|')]
        self.assertEqual(len(row), 1)
        self.assertIn("the animated objects' calls (silt striders)", row[0])
        self.assertLessEqual(len(row[0].encode('utf-8')), 382)   # the engine's console line (aw_console.c DEBUG_LINE)
        self.assertIn("the animated objects' calls (silt striders)",
                      (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))
        files = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        for name in ('tools/mwscript/objectsound.py', 'tests/test_object_sounds.py'):
            self.assertIn('"%s"' % name, files)


if __name__ == '__main__':
    unittest.main()
