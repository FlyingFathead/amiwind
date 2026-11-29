# SPDX-License-Identifier: GPL-3.0-only
"""The weathers' sounds (WEATHER-SOUNDS-MISSING-68, v0.0.70): the rain's loop, the thunderstorm's heavy rain and its
thunder, the ash storm's, the blight storm's and the blizzard's loops, played with no place on the area sounds' route
(engine/aga/src/aw_weathersnd.c on the 2D sources of aw_arealoop.c, whose native test is tests/aga_arealoop_test.c).
Here: the rules' native test (tests/aga_weather_sound_test.c), the builder's WSND rows (tools/mwscript/weathersound.py,
awms.py) and their place in the file, the engine's wiring (the route only, never an entity channel; outdoors only; the
setting and its console line), and the reading of Morrowind.ini's weather sound lines (ini_sounds: the lines as the game
ships them give weathersound.SHIPPED; a tester with the game's data can compare its own file the same way)."""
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

from mwscript import awms  # noqa: E402
from mwscript import weathersound as W  # noqa: E402
from mwscript.codegen import Table  # noqa: E402

import test_aga_native_source as native  # noqa: E402

UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']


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
class WeatherSoundRuleTests(unittest.TestCase):
    def test_transition_volume_thunder_chance_and_flash(self):
        native.NativeSourceTests().compile_run('aga_weather_sound_test.c', [SRC / 'aw_weather_rules.c'], cflags=UBSAN)


def program(mapped=('rain', 'rain heavy', 'thunder0', 'thunder1', 'thunder2', 'thunder3', 'ashstorm', 'blight',
                    'bm blizzard')):
    p = SimpleNamespace(sounds=Table())

    def sound(name, script):
        key = name.casefold()
        if key in p.sounds.index:
            return p.sounds.index[key]
        return p.sounds.get(key, {'id': name, 'resolved': key in mapped})
    p.sound = sound
    return p


class WeatherSoundRowsTests(unittest.TestCase):
    def test_rows_follow_the_shipped_ids_in_the_weathers_order(self):
        p = program()
        rows, report = W.weather_sound_rows(p)
        self.assertEqual(len(rows), 10)
        index = {r['id'].casefold(): i for i, r in enumerate(p.sounds.rows)}
        none = [W.NONE] * 6
        for weather in ('Clear', 'Cloudy', 'Foggy', 'Overcast', 'Snow'):   # no sound of their own as the game ships
            self.assertEqual(rows[W.WEATHERS.index(weather)], none, weather)
        self.assertEqual(rows[4], [W.NONE, index['rain']] + [W.NONE] * 4)
        self.assertEqual(rows[5], [W.NONE, index['rain heavy'], index['thunder0'], index['thunder1'], index['thunder2'],
                                   index['thunder3']])
        self.assertEqual(rows[6], [index['ashstorm']] + [W.NONE] * 5)
        self.assertEqual(rows[7], [index['blight']] + [W.NONE] * 5)
        self.assertEqual(rows[9], [index['bm blizzard']] + [W.NONE] * 5)
        self.assertEqual(len(p.sounds.rows), 9)                      # each sound one SNDS row
        self.assertEqual(report['not_mapped'], [])
        self.assertEqual(report['sounds']['Thunderstorm']['thunder3'], 'Thunder3')

    def test_a_sound_without_a_converted_file_stays_silent(self):
        # a build without Bloodmoon has no BM Blizzard record (or no converted file): the blizzard's row stays none
        p = program(mapped=('rain',))
        rows, report = W.weather_sound_rows(p)
        self.assertEqual(rows[9], [W.NONE] * 6)
        self.assertEqual(rows[4][1] != W.NONE, True)
        self.assertIn('BM Blizzard', report['not_mapped'])
        self.assertEqual(rows[5], [W.NONE] * 6)

    def test_the_section_bytes(self):
        rows = [[W.NONE] * 6 for _ in W.WEATHERS]
        rows[5] = [W.NONE, 3, 4, 5, 6, 7]
        raw, n = W.weather_sound_section(rows)
        self.assertEqual((n, len(raw)), (10, 120))
        self.assertEqual(struct.unpack_from('>6H', raw, 60), (0xFFFF, 3, 4, 5, 6, 7))
        self.assertEqual(W.weather_sound_section([]), (b'', 0))     # an empty program: no section rows
        with self.assertRaises(ValueError):
            W.weather_sound_section(rows[:9])
        with self.assertRaises(ValueError):
            W.weather_sound_section([[0] * 5 for _ in W.WEATHERS])
        bad = [list(r) for r in rows]
        bad[0][0] = 0x10000
        with self.assertRaises(ValueError):
            W.weather_sound_section(bad)

    def test_the_file_carries_the_rows_resident(self):
        import test_mwscript as M
        from mwscript.compiler import compile_program, bindings
        from mwscript.gamedata import GameData
        from mwscript.media import MediaMap
        records = [M.soun('Rain', 'Fx\\envrn\\rain.wav', 204), M.soun('rain heavy', 'Fx\\envrn\\rainHVY.wav', 255),
                   M.soun('Thunder0', 'Fx\\envrn\\thndr_cls3.wav', 255), M.soun('Thunder1', 'Fx\\_Thunder0.wav', 255),
                   M.soun('Thunder2', 'Fx\\_Thunder1.wav', 255), M.soun('Thunder3', 'Fx\\envrn\\thndr_far2.wav', 255),
                   M.soun('Ashstorm', 'Fx\\envrn\\wind_lt.wav', 127), M.soun('Blight', 'Fx\\envrn\\wind_hvy.wav', 127)]
        files = ['envrn/rain', 'envrn/rainhvy', 'envrn/thndr_cls3', '_thunder0', '_thunder1', 'envrn/thndr_far2',
                 'envrn/wind_lt', 'envrn/wind_hvy']
        cat = M.catalogue()
        for n, f in enumerate(files):
            cat['entries'].append({'source': 'sound/fx/%s.wav' % f, 'category': 'effects', 'status': 'included',
                                   'path': 'sound/pool/a%016x.wav' % (0xabc000 + n), 'frames': 11025})
        d = Path(tempfile.mkdtemp(prefix='aw-weather-sounds-'))
        try:
            (d / 'Morrowind.esm').write_bytes(M.master_bytes(records=records))
            data = GameData().load(d)
            prog, compiled = compile_program(data, MediaMap(data, cat, M.SOUNDTRACK), handwritten=(), rooms=M.ROOMS)
            prog.weather_sounds, report = W.weather_sound_rows(prog)
            raw = awms.write(prog, compiled, bindings(prog, compiled))[0]
        finally:
            shutil.rmtree(d, ignore_errors=True)
        f = awms.read(raw)
        self.assertEqual((f['WSND_rows'], len(f['WSND'])), (10, 120))
        rows = [struct.unpack_from('>6H', f['WSND'], 12 * w) for w in range(10)]

        def pool(k):
            return f['SNDS'][18 * k:18 * k + 8].hex()
        self.assertEqual(pool(rows[4][1]), '%016x' % 0xabc000)               # rain: Fx\envrn\rain.wav
        self.assertEqual(f['SNDS'][18 * rows[4][1] + 10], 204)               # its record's volume byte
        self.assertEqual([pool(k) for k in rows[5][1:]], ['%016x' % (0xabc000 + n) for n in range(1, 6)])
        self.assertEqual(pool(rows[6][0]), '%016x' % (0xabc000 + 6))
        self.assertEqual(rows[9], (0xFFFF,) * 6)                             # no BM Blizzard in this data
        self.assertIn('BM Blizzard', report['not_mapped'])
        # resident: before the resident end, which the engine keeps in memory (no disk read at a weather's change)
        for i in range(struct.unpack_from('>H', raw, 6)[0]):
            tag, offset = struct.unpack_from('>4sI', raw, 16 + 16 * i)
            if tag == b'WSND':
                self.assertLess(offset + 120, f['resident'] + 1)

    def test_the_section_is_resident_and_fits_the_directory(self):
        self.assertIn('WSND', awms.RESIDENT)
        self.assertLess(awms.ORDER.index('WSND'), awms.ORDER.index('CODE'))
        limit = int(re.search(r'#define AW_MWSCRIPT_SECTIONS (\d+)', code('aw_mwhost.c')).group(1))
        self.assertGreaterEqual(limit, len(awms.ORDER) + 8)
        stage = (ROOT / 'tools' / 'prepare_mwscript.py').read_text(encoding='utf-8')
        self.assertLess(stage.index('program.weather_sounds, weather_report = weather_sound_rows(program)'),
                        stage.index('raw, sizes = awms.write(program, compiled, binds, conf)'))
        self.assertIn("'weather_sounds': weather_report,", stage)
        # the stage's unit key holds the compiler's files whole: the new module is one of them
        from mwscript.ident import compiler_files
        self.assertIn(ROOT / 'tools' / 'mwscript' / 'weathersound.py', compiler_files())


def ini_sounds(text):
    """{weather: {column: id}} of a Morrowind.ini's [Weather NAME] sections as OpenMW's esmfallbacks.lua reads them:
    the ambient loop ('None': none), the rain loop of a weather Using Precip ('rain' when it gives none), the four
    thunders. A tester with the game's data compares it with weathersound.SHIPPED (the game's own file is not in the
    repo)."""
    sections, name = {}, None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith('[') and line.endswith(']'):
            name = line[1:-1].strip().casefold()
        elif '=' in line and name:
            k, v = line.split('=', 1)
            sections.setdefault(name, {})[k.strip().casefold()] = v.strip()
    out = {}
    for weather in W.WEATHERS:
        fields, row = sections.get('weather ' + weather.casefold(), {}), {}
        ambient = fields.get('ambient loop sound id', 'None')
        if ambient.casefold() != 'none':
            row['ambient'] = ambient
        if fields.get('using precip') == '1':
            rain = fields.get('rain loop sound id', 'rain')
            if rain.casefold() != 'none':
                row['rain'] = rain
        for n in range(4):
            if fields.get('thunder sound id %d' % n):
                row['thunder%d' % n] = fields['thunder sound id %d' % n]
        if row:
            out[weather] = row
    return out


class ShippedIdsTests(unittest.TestCase):
    """The reading of a Morrowind.ini's weather sound lines (the lines as the game ships them, written here): the result
    is weathersound.SHIPPED. With the game's own file at hand: ini_sounds(its text) == SHIPPED, run by hand."""
    SHIPPED_LINES = '\r\n'.join([
        '[Weather Clear]', 'Ambient Loop Sound ID=None',
        '[Weather Cloudy]', 'Ambient Loop Sound ID=None',
        '[Weather Foggy]', 'Ambient Loop Sound ID=None',
        '[Weather Overcast]', 'Ambient Loop Sound ID=None',
        '[Weather Rain]', 'Using Precip=1', 'Rain Threshold=0.6', 'Rain Loop Sound ID=Rain', 'Ambient Loop Sound ID=None',
        '[Weather Thunderstorm]', 'Thunder Frequency=.4', 'Thunder Threshold=0.6', 'Thunder Sound ID 0=Thunder0',
        'Thunder Sound ID 1=Thunder1', 'Thunder Sound ID 2=Thunder2', 'Thunder Sound ID 3=Thunder3', 'Using Precip=1',
        'Rain Threshold=0.6', 'Rain Loop Sound ID=rain heavy', 'Ambient Loop Sound ID=None', 'Flash Decrement=4',
        '[Weather Ashstorm]', 'Ambient Loop Sound ID=ashstorm',
        '[Weather Blight]', 'Ambient Loop Sound ID=Blight',
        '[Weather Snow]', 'Ambient Loop Sound ID=None',
        '[Weather Blizzard]', 'Ambient Loop Sound ID=BM Blizzard'])

    def test_the_shipped_lines_read_as_the_table(self):
        self.assertEqual(ini_sounds(self.SHIPPED_LINES), W.SHIPPED)

    def test_a_weather_using_precip_without_a_rain_id_takes_rain(self):
        self.assertEqual(ini_sounds('[Weather Rain]\nUsing Precip=1\n')['Rain'], {'rain': 'rain'})
        self.assertNotIn('Snow', ini_sounds('[Weather Snow]\nUsing Precip=0\nRain Loop Sound ID=Rain\n'))


class EngineWiringTests(unittest.TestCase):
    def test_the_weather_plays_on_the_route_only(self):
        # never one of the eight entity channels: a voice, a footstep or a door is never cut by the rain
        snd = code('aw_weathersnd.c')
        for call in ('S_StartSound', 'S_LocalSound', 'SND_PickChannel', 'S_StaticSound', 'S_StopSound'):
            self.assertNotIn(call, snd)
        self.assertIsNone(re.search(r'channels\[', snd))
        frame = body('aw_weathersnd.c', 'static void weather_sound_frame(float dt){')
        self.assertIn('w=AW_WeatherSoundOf(current,next,progress,&level);', frame)
        self.assertIn('AW_AreaLoopFlat(0,loops[0].sfx,(float)level*loops[0].record);', frame)
        self.assertIn('AW_AreaLoopFlat(1,loops[1].sfx,(float)level*loops[1].record);', frame)
        self.assertIn('!AW_WeatherSoundState(&current,&next,&progress)){silence();return;}', frame)
        self.assertIn('paused=world_paused();', frame)
        self.assertIn('if(!paused){', frame)              # OpenMW isPaused: no new strike
        strike = body('aw_weathersnd.c', 'static void thunder_frame(int weather,double share,float dt,int sounds){')
        self.assertIn('AW_AreaLoopOnce(thunder.sfx,thunder.record)', strike)
        # the next strike's sound is held before the roll: a strike never reads from disk
        self.assertLess(strike.index('set_row(&thunder,'), strike.index('struck=AW_WeatherThunderStep('))
        rows = body('aw_weathersnd.c', 'static void set_row(wsound_t *w,int row){')
        self.assertLess(rows.index('AW_AreaLoopRelease(w->sfx);'), rows.index('AW_AreaLoopHold(w->sfx)'))
        # the outdoor 2D sounds' frame: the regions' random sounds, then the weather's (REGION-AMBIENT-SOUNDS-SILENT-70)
        self.assertIn('aw_arealoop_before=outdoor_frame;', code('aw_weathersnd.c'))
        self.assertIn('weather_sound_frame(dt);', body('aw_weathersnd.c', 'static void outdoor_frame(float dt){'))

    def test_outdoors_only_and_the_samples_from_the_sound_table(self):
        weather = code('aw_weather.c')
        state = body('aw_weather.c', 'int AW_WeatherSoundState(int *current,int *next,double *progress)')
        self.assertIn('!player_source(source))return 0;', state)   # a room: no weather sound (OpenMW stopSounds)
        self.assertIn('AW_WeatherSoundInit();', body('aw_weather.c', 'void AW_WeatherInit(void)'))
        self.assertIn('AW_WeatherSoundPrint();', weather)
        host = body('aw_mwhost.c', 'sfx_t *AW_MwscriptSoundSfx(int sound,float *level){')
        self.assertIn('*level=AW_AreaLoopRecordVolume(vol);', host)
        self.assertIn('pool_sound(hash)', host)
        vm = body('aw_mwvm.c', 'int AW_MwvmWeatherSound(int weather,int column){')
        self.assertIn('v=U16(vm.wsnd+12*weather+2*column);', vm)
        self.assertIn('vm.wsnd=section("WSND",&vm.nwsnd,&len);', code('aw_mwvm.c'))

    def test_the_flash_is_drawn_as_a_palette_shift(self):
        # THUNDER-FLASH-NOT-DRAWN-70: the strike's flash lights the picture (OpenMW adds it to the fog, ambient and sun
        # colours); here a palette shift, white at the flash's share, on the slot no power-up uses (a magic shell's tint
        # keeps it), under a script's fade; never per pixel
        client = code('client.h')
        self.assertLess(int(re.search(r'#define\s+CSHIFT_POWERUP\s+(\d+)', client).group(1)),
                        int(re.search(r'#define\s+CSHIFT_FADE\s+(\d+)', client).group(1)))
        # client.h is the CHIM world's (its stage keys read its facts): the flash adds no shift to it
        self.assertNotIn('FLASH', client)
        shift = body('aw_weathersnd.c', 'static void flash_shift(void){')
        self.assertIn('flash_percent=weather_flash.value>0?AW_WeatherFlashPercent(AW_WeatherFlash()):0;', shift)
        tint = body('aw_weathersnd.c', 'static int flash_tint(int rgb[3],int *percent){')
        self.assertIn('if(flash_percent<=0 || world_paused())return 0;', tint)   # a window over the game: no flash
        self.assertIn('rgb[0]=rgb[1]=rgb[2]=255;*percent=flash_percent;', tint)
        self.assertIn('aw_view_flash=flash_tint;', body('aw_weathersnd.c', 'void AW_WeatherSoundInit(void){'))
        powerup = body('view.c', 'void V_CalcPowerupCshift (void)')
        self.assertLess(powerup.index('aw_view_tint ('), powerup.index('aw_view_flash ('))   # the shell first
        self.assertLess(powerup.index('aw_view_flash ('), powerup.index('IT_QUAD'))
        # every frame outdoors (both ends of the weather's frame) and off in a room (silence)
        frame = body('aw_weathersnd.c', 'static void weather_sound_frame(float dt){')
        self.assertEqual(frame.count('flash_shift();'), 2)
        self.assertIn('flash_shift();', body('aw_weathersnd.c', 'static void silence(void){'))
        # the strikes come with the weather's sounds off too, silent: the flash does not depend on the sound setting
        self.assertIn('sounds=weather_sounds.value>0 && AW_AreaLoopOn();', frame)
        self.assertNotIn('!(weather_sounds.value>0) ||', frame)
        strike = body('aw_weathersnd.c', 'static void thunder_frame(int weather,double share,float dt,int sounds){')
        self.assertIn('set_row(&thunder,sounds?AW_MwvmWeatherSound(weather,AW_WEATHER_SOUND_THUNDER+next_distance):-1);',
                      strike)
        # the palette pass itself is untouched (the confirmed palette code): it walks every shift, the flash's slot too
        view = code('view.c')
        start = view.index('*newpal, *menupal;')                  # the AGA (not GLQUAKE) V_UpdatePalette
        update = view[start:view.index('VID_ShiftPalette (pal);', start)]
        self.assertIn('for (j=0 ; !menupal && j<NUM_CSHIFTS ; j++)', update)
        self.assertNotIn('flash', update)
        # nothing in the sky tables for it (r_sky.c builds them only when the weather's key changes)
        self.assertNotIn('AW_WeatherFlash', code('r_sky.c'))

    def test_the_flash_setting_and_its_console_line(self):
        snd = code('aw_weathersnd.c')
        self.assertIn('static cvar_t weather_flash={"aw_weather_flash","1",true};', snd)
        self.assertIn('Cvar_RegisterVariable(&weather_flash);', snd)
        command = body('aw_weather.c', 'static void weather_command(void)')
        self.assertIn('Cvar_SetValue("aw_weather_flash",!strcmp(Cmd_Argv(2),"on"));', command)
        lines = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
        row = [line for line in lines if '|weather|aw_weather_set|' in line][0]
        self.assertIn('flash on/off', row)
        self.assertIn('flash on/off', (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))
        self.assertIn('flash %s, shift %ld/256', snd)    # dbg weather prints it

    def test_no_function_the_68040_fpu_lacks(self):
        for name in ('aw_weathersnd.c', 'aw_weather_rules.c', 'aw_arealoop.c'):
            text = code(name)
            for fn in ('pow', 'powf', 'exp', 'expf', 'log', 'log10', 'sin', 'cos', 'tan', 'atan2', 'fmod'):
                self.assertIsNone(re.search(r'\b%s\s*\(' % fn, text), (name, fn))

    def test_the_setting_its_console_line_and_the_build(self):
        snd = code('aw_weathersnd.c')
        self.assertIn('static cvar_t weather_sounds={"aw_weather_sounds","1",true};', snd)
        command = body('aw_weather.c', 'static void weather_command(void)')
        self.assertIn('Cvar_SetValue("aw_weather_sounds",!strcmp(Cmd_Argv(2),"on"));', command)
        lines = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
        row = [line for line in lines if '|weather|aw_weather_set|' in line]
        self.assertEqual(len(row), 1)
        self.assertIn('sounds on/off', row[0])
        self.assertIn('sounds on/off', (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))
        makefile = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn(' aw_weather.c aw_weathersnd.c ', makefile)
        files = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        for name in ('engine/aga/src/aw_weathersnd.c', 'engine/aga/src/aw_weathersnd.h', 'tools/mwscript/weathersound.py',
                     'tests/aga_weather_sound_test.c', 'tests/test_weather_sounds.py'):
            self.assertIn('"%s"' % name, files)


if __name__ == '__main__':
    unittest.main()
