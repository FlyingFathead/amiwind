# SPDX-License-Identifier: GPL-3.0-only
"""The regions' random sounds (REGION-AMBIENT-SOUNDS-SILENT-70, v0.0.70): outdoors, one at a time, every 1 to 5 s after
the last one ended the region's list is walked in its order and the first sound whose roll 0..99 is under its chance
plays once with no place (OpenMW 0.53 mwsound/regionsoundselector.cpp, soundmanagerimp.cpp updateRegionSound), on the
area sounds' route (engine/aga/src/aw_regionsnd.c on the 2D one-shots of aw_arealoop.c). Here: the rules' native test
(tests/aga_region_sound_test.c), the builder's RSND rows (tools/mwscript/regionsound.py, gamedata's REGN lists), the
file's resident section, the constants on both sides, and the engine's wiring (outdoors only, the route only)."""
import os
import re
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
if str(ROOT / 'tests') not in sys.path:
    sys.path.append(str(ROOT / 'tests'))   # the shared fixtures (test_mwscript, test_aga_native_source), behind src and tools

from mwscript import awms  # noqa: E402
from mwscript import regionsound as R  # noqa: E402
from mwscript.codegen import Table  # noqa: E402

import test_aga_native_source as native  # noqa: E402

SANITIZE = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']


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


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class RegionSoundRuleTests(unittest.TestCase):
    def test_one_at_a_time_the_wait_the_walk_and_outdoors_only(self):
        native.NativeSourceTests().compile_run('aga_region_sound_test.c', [SRC / 'aw_regionsnd.c'], cflags=SANITIZE)


def program(lists, regions, mapped=('wind calm1', 'wind calm2', 'howl1', 'rocks1', 'bm wilderness')):
    data = SimpleNamespace(region_sounds=lists, base_regions=set(regions))
    p = SimpleNamespace(data=data, sounds=Table())

    def sound(name, script):
        key = name.casefold()
        if key in p.sounds.index:
            return p.sounds.index[key]
        return p.sounds.get(key, {'id': name, 'resolved': key in mapped})
    p.sound = sound
    return p


class RegionSoundRowsTests(unittest.TestCase):
    LISTS = {'bitter coast region': [('wind calm1', 4), ('wind calm2', 4)],
             'ashlands region': [('howl7', 1), ('howl1', 4), ('rocks1', 5)],
             'thirsk region': [],
             'felsaad coast region': [('BM Wilderness', 5)]}

    def test_rows_in_the_catalogues_order_each_list_in_its_records(self):
        regions = ('bitter coast region', 'ashlands region', 'thirsk region', 'felsaad coast region')
        p = program(self.LISTS, regions)
        rows, report = R.region_sound_rows(p)
        index = {r['id'].casefold(): i for i, r in enumerate(p.sounds.rows)}
        # the catalogue is the sorted ids: ashlands 0, bitter coast 1, felsaad coast 2, thirsk 3
        self.assertEqual(rows, [(0, R.NONE, 1), (0, index['howl1'], 4), (0, index['rocks1'], 5),
                                (1, index['wind calm1'], 4), (1, index['wind calm2'], 4),
                                (2, index['bm wilderness'], 5)])
        self.assertEqual(report, {'regions': 3, 'rows': 6, 'sounds': 6, 'not_mapped': ['howl7']})
        self.assertEqual(len(p.sounds.rows), 6)                   # each sound one SNDS row

    def test_a_region_outside_the_catalogue_has_no_rows(self):
        p = program(self.LISTS, ('ashlands region',))
        rows, report = R.region_sound_rows(p)
        self.assertEqual({r[0] for r in rows}, {0})
        self.assertEqual(report['regions'], 1)

    def test_the_section_bytes_and_its_checks(self):
        raw, n = R.region_sound_section([(0, 7, 1), (0, R.NONE, 100), (3, 9, 5)])
        self.assertEqual((n, len(raw)), (3, 18))
        self.assertEqual(struct.unpack('>HHBBHHBBHHBB', raw), (0, 7, 1, 0, 0, 0xFFFF, 100, 0, 3, 9, 5, 0))
        self.assertEqual(R.region_sound_section([]), (b'', 0))
        with self.assertRaises(ValueError):
            R.region_sound_section([(3, 9, 5), (0, 7, 1)])    # not by region
        with self.assertRaises(ValueError):
            R.region_sound_section([(0, 7, 101)])             # a chance over 100

    def test_the_constants_on_both_sides(self):
        head = (SRC / 'aw_regionsnd.h').read_text(encoding='utf-8')
        self.assertIn('#define AW_REGIONSND_MIN %.1ff' % R.MIN_SECONDS, head)
        self.assertIn('#define AW_REGIONSND_MAX %.1ff' % R.MAX_SECONDS, head)
        self.assertEqual((R.MIN_SECONDS, R.MAX_SECONDS), (1.0, 5.0))   # Morrowind.ini as it ships


class FileTests(unittest.TestCase):
    def test_the_game_datas_lists_and_the_file_carries_them_resident(self):
        import test_mwscript as M
        from mwscript.compiler import bindings, compile_program
        from mwscript.gamedata import GameData
        from mwscript.media import MediaMap

        def snam(sound, chance):
            return M.sub('SNAM', sound.encode('cp1252').ljust(32, b'\0') + bytes([chance]))
        records = [M.soun('wind calm1', 'Fx\\envrn\\wind_calm1.wav', 102), M.soun('howl1', 'Fx\\envrn\\howl1.wav', 255),
                   M.record('REGN', M.sub('NAME', 'Ashlands Region'), M.sub('FNAM', 'Ashlands Region'),
                            snam('howl1', 4), snam('wind calm1', 5)),
                   M.record('REGN', M.sub('NAME', 'Bitter Coast Region'), M.sub('FNAM', 'Bitter Coast Region'),
                            snam('wind calm1', 4))]
        cat = M.catalogue()
        for n, f in enumerate(('wind_calm1', 'howl1')):
            cat['entries'].append({'source': 'sound/fx/envrn/%s.wav' % f, 'category': 'effects', 'status': 'included',
                                   'path': 'sound/pool/a%016x.wav' % (0x7e9000 + n), 'frames': 22050})
        d = Path(tempfile.mkdtemp(prefix='aw-region-sounds-'))
        try:
            (d / 'Morrowind.esm').write_bytes(M.master_bytes(records=records))
            data = GameData().load(d)
            prog, compiled = compile_program(data, MediaMap(data, cat, M.SOUNDTRACK), handwritten=(), rooms=M.ROOMS)
            prog.region_sounds, report = R.region_sound_rows(prog)
            raw = awms.write(prog, compiled, bindings(prog, compiled))[0]
        finally:
            shutil.rmtree(d, ignore_errors=True)
        # the last record of a region wins: the fixture's own Bitter Coast record has no list, this one has one
        self.assertEqual(data.region_sounds['ashlands region'], [('howl1', 4), ('wind calm1', 5)])
        f = awms.read(raw)
        self.assertEqual((f['RSND_rows'], len(f['RSND'])), (3, 18))
        rows = [struct.unpack_from('>HHBB', f['RSND'], 6 * k) for k in range(3)]
        self.assertEqual([(r[0], r[2]) for r in rows], [(0, 4), (0, 5), (1, 4)])   # ashlands 0, bitter coast 1

        def pool(k):
            return f['SNDS'][18 * k:18 * k + 8].hex()
        self.assertEqual([pool(r[1]) for r in rows], ['%016x' % 0x7e9001, '%016x' % 0x7e9000, '%016x' % 0x7e9000])
        for i in range(struct.unpack_from('>H', raw, 6)[0]):
            tag, offset = struct.unpack_from('>4sI', raw, 16 + 16 * i)
            if tag == b'RSND':
                self.assertLess(offset + 18, f['resident'] + 1)    # resident: no disk read at a region change

    def test_the_section_is_resident_and_the_stage_writes_it(self):
        self.assertIn('RSND', awms.RESIDENT)
        self.assertLess(awms.ORDER.index('RSND'), awms.ORDER.index('CODE'))
        limit = int(re.search(r'#define AW_MWSCRIPT_SECTIONS (\d+)', code('aw_mwhost.c')).group(1))
        self.assertGreaterEqual(limit, len(awms.ORDER) + 8)
        stage = (ROOT / 'tools' / 'prepare_mwscript.py').read_text(encoding='utf-8')
        self.assertLess(stage.index('program.region_sounds, region_report = region_sound_rows(program)'),
                        stage.index('raw, sizes = awms.write(program, compiled, binds, conf)'))
        self.assertIn("'region_sounds': region_report,", stage)
        from mwscript.ident import compiler_files
        self.assertIn(ROOT / 'tools' / 'mwscript' / 'regionsound.py', compiler_files())


class EngineWiringTests(unittest.TestCase):
    def test_outdoors_only_on_the_route_only(self):
        snd = code('aw_regionsnd.c')
        for call in ('S_StartSound', 'S_LocalSound', 'SND_PickChannel', 'S_StaticSound', 'S_StopSound', 'S_LoadSound'):
            self.assertNotIn(call, snd)
        self.assertIsNone(re.search(r'channels\[', snd))
        frame = body('aw_regionsnd.c', 'void AW_RegionSoundFrame(float dt){')
        self.assertIn('int r=AW_AreaLoopOn()?AW_WeatherPlayerRegion():-1;', frame)
        self.assertIn('if(token && AW_AreaLoopOncePlaying(token))return;', frame)
        self.assertIn('if((token=AW_AreaLoopOnce(next_sfx,next_level))!=0)played++;', frame)
        # the next sound is held before its roll comes: the roll never reads from disk
        self.assertLess(frame.index('if(!next_rolled)roll_ahead();'), frame.index('token=AW_AreaLoopOnce('))
        ahead = body('aw_regionsnd.c', 'static void roll_ahead(void){')
        self.assertIn('AW_AreaLoopHold(next_sfx)', ahead)
        region = body('aw_weather.c', 'int AW_WeatherPlayerRegion(void)')
        self.assertIn('if(!player_source(source))return -1;', region)   # a room: none
        self.assertIn('return AW_RegionIndexAt(source);', region)
        outdoor = body('aw_weathersnd.c', 'static void outdoor_frame(float dt){')
        self.assertLess(outdoor.index('AW_RegionSoundFrame(dt);'), outdoor.index('weather_sound_frame(dt);'))
        init = body('aw_weathersnd.c', 'void AW_WeatherSoundInit(void){')
        self.assertIn('aw_arealoop_before=outdoor_frame;', init)
        self.assertIn('AW_RegionSoundInit();', init)
        vm = body('aw_mwvm.c', 'int AW_MwvmRegionSound(int row,int *chance){')
        self.assertIn('v=U16(vm.rsnd+6*row+2);', vm)
        self.assertIn('vm.rsnd=section("RSND",&vm.nrsnd,&len);', code('aw_mwvm.c'))

    def test_the_list_read_again_once_the_scripts_file_loads(self):
        # REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70: a session's first region is entered before the file is loaded (the
        # native test stubs the generation; here the engine's own load and reset count it up, and the frame compares it)
        frame = body('aw_regionsnd.c', 'void AW_RegionSoundFrame(float dt){')
        self.assertIn('if(r!=region){region=r;read_list();entered++;}', frame)
        self.assertIn('else if(list_generation!=AW_MwvmLoadGeneration())read_list();', frame)
        self.assertLess(frame.index('read_list();'), frame.index('if(!next_rolled)roll_ahead();'))
        reader = body('aw_regionsnd.c', 'static void read_list(void){')
        self.assertIn('list_generation=AW_MwvmLoadGeneration();', reader)
        self.assertIn('count=AW_MwvmRegionSounds(region,&first);', reader)
        load = body('aw_mwvm.c', 'int AW_MwvmLoad(const unsigned char *data,unsigned long bytes,const aw_mwvm_host_t *host){')
        self.assertLess(load.index('load_generation++;'), load.index('if(!data || bytes<16'))
        self.assertIn('load_generation++;', body('aw_mwvm.c', 'void AW_MwvmReset(void){'))
        self.assertIn('unsigned long AW_MwvmLoadGeneration(void);', (SRC / 'aw_mwvm.h').read_text(encoding='utf-8'))

    def test_no_function_the_68040_fpu_lacks(self):
        text = code('aw_regionsnd.c')
        for fn in ('pow', 'powf', 'exp', 'expf', 'log', 'log10', 'sin', 'cos', 'tan', 'atan2', 'fmod'):
            self.assertIsNone(re.search(r'\b%s\s*\(' % fn, text), fn)

    def test_the_status_the_console_line_and_the_build(self):
        self.assertIn('if(aw_arealoop_report)aw_arealoop_report();', code('aw_arealoop.c'))
        self.assertIn('aw_arealoop_report=AW_RegionSoundPrint;', code('aw_regionsnd.c'))
        lines = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
        row = [line for line in lines if line.startswith('AUDIO|areasounds|')]
        self.assertEqual(len(row), 1)
        self.assertIn("the regions' random sounds (winds, howls)", row[0])
        self.assertIn("the regions' random sounds (winds, howls)",
                      (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))
        self.assertIn(' aw_weathersnd.c aw_regionsnd.c ', (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8'))
        files = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        for name in ('engine/aga/src/aw_regionsnd.c', 'engine/aga/src/aw_regionsnd.h', 'tools/mwscript/regionsound.py',
                     'tests/aga_region_sound_test.c', 'tests/test_region_sounds.py'):
            self.assertIn('"%s"' % name, files)


if __name__ == '__main__':
    unittest.main()
