# SPDX-License-Identifier: GPL-3.0-only
"""The falling weather drawn against the original (WEATHER-RAIN-67, v0.0.70): the rain's drops as the original's
streaks (meshes/raindrop.nif: drops 32.4 units long, faint white), the ash storms' own specks as a fourth form for the
maintainer's choice (ashcloud.nif, blightcloud.nif), the cost line of dbg atmos status, and the falling weather still
off by default in this step (its default comes after the frame cost is measured).

The streak drawer itself is native-tested in tests/aga_rain_streak_test.c (d_part.c D_DrawParticleStreak did not exist
before); here its wiring in r_part.c and aw_atmos.c."""
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'tools'))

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
class StreakNativeTests(unittest.TestCase):
    def test_a_drop_is_a_translucent_streak_along_its_fall(self):
        native.NativeSourceTests().compile_run('aga_rain_streak_test.c', [SRC / 'd_part.c'], cflags=UBSAN)


class StreakWiringTests(unittest.TestCase):
    def test_the_particle_pass_draws_a_streak_through_its_table(self):
        part = code('r_part.c')
        self.assertIn('pt_awstreak', code('d_iface.h'))
        draw = body('r_part.c', 'void R_DrawParticles (void)')
        self.assertIn('if (p->type == pt_awstreak && aw_streak_draw && aw_streak_tables && (int)p->ramp >= 0 &&', draw)
        self.assertIn('aw_streak_draw (p, aw_streak_tables[(int)p->ramp]);', draw)
        self.assertIn('D_DrawParticle (p);', draw)                         # every other particle as before
        self.assertIn('case pt_awstreak:', draw)
        # no new symbol for the tests that link r_part.c: the drawer and the clock are hooks (NULL: dots, untimed)
        self.assertIn('void (*aw_streak_draw)(particle_t *pparticle, const byte *table);', part)
        self.assertIn('double (*aw_part_clock)(void);', part)
        self.assertNotIn('D_DrawParticleStreak (p', part)

    def test_the_rain_takes_the_streaks_and_the_ash_its_fourth_form(self):
        atmos = code('aw_atmos.c')
        self.assertIn('static cvar_t aw_rain_look={"aw_rain_look","1"};', atmos)
        update = body('aw_atmos.c', 'static void precip_update(void)')
        self.assertIn('if(aw_rain_look.value>0)streak=STREAK_RAIN;', update)
        self.assertIn('if(streak>=0 && streak_ready[streak])streak_particles(at,n,half,vel,rand_v,life,streak);', update)
        self.assertIn('else AW_FxParticles(at,n,half,vel,rand_v,life,r,g,b,0);', update)   # dots until ready, and 0
        self.assertIn('vel[2]=-ASH_SPECK_FALL;', update)
        self.assertIn('streak=AW_WeatherCurrent()==AW_WEATHER_BLIGHT?STREAK_BLIGHT:STREAK_ASH;', update)
        self.assertIn('#define ASH_SPECK_FALL 225.0f', atmos)              # 900 a second, a quarter
        # the tables: the 256 colours each with the drop over them, a part a frame (no palette search in one frame)
        build = body('aw_atmos.c', 'static void streak_build_step(void)')
        self.assertIn('int end=streak_built+16,', build)
        self.assertIn('streak_table[t][i]=(byte)AW_UIColor(rgb[0],rgb[1],rgb[2]);', build)
        self.assertIn('if(streak_built<STREAK_TABLES*256)streak_build_step();', update)
        init = body('aw_atmos.c', 'void AW_AtmosInit(void)')
        self.assertIn('aw_streak_tables=streak_ready;aw_streak_draw=D_DrawParticleStreak;aw_part_clock=Sys_FloatTime;',
                      init)
        self.assertEqual(int(re.search(r'#define STREAK_TABLES (\d+)', atmos).group(1)),
                         int(re.search(r'#define AW_STREAK_TABLES (\d+)', code('r_part.c')).group(1)))

    def test_the_blizzard_falls_as_the_originals(self):
        # BLIZZARD-FLAKES-SLOWER-THAN-ORIGINAL-70: blizzard.nif's flakes leave the emitter at 210 a second, about 20
        # degrees off the vertical along the wind (its pull's (-0.342, 0, -0.94), turned toward the storm); before, the
        # snow's 14.4 down with a 20 drift
        atmos = code('aw_atmos.c')
        self.assertIn('#define BLIZZARD_FLAKE_SPEED 52.5f', atmos)
        self.assertIn('#define BLIZZARD_FLAKE_ALONG 0.342f', atmos)
        self.assertIn('#define BLIZZARD_FLAKE_DOWN 0.9397f', atmos)
        update = body('aw_atmos.c', 'static void precip_update(void)')
        self.assertIn('if(aw_blizzard_look.value>0){', update)
        self.assertIn('vel[0]=dir[0]*BLIZZARD_FLAKE_SPEED*BLIZZARD_FLAKE_ALONG;vel[1]=dir[1]*BLIZZARD_FLAKE_SPEED*'
                      'BLIZZARD_FLAKE_ALONG;', update)
        self.assertIn('vel[2]=-BLIZZARD_FLAKE_SPEED*BLIZZARD_FLAKE_DOWN;', update)
        self.assertIn('}else{vel[0]=dir[0]*BLIZZARD_WIND;vel[1]=dir[1]*BLIZZARD_WIND;}', update)   # 0: as before
        self.assertIn('static cvar_t aw_blizzard_look={"aw_blizzard_look","1"};', atmos)
        self.assertIn('Cvar_RegisterVariable(&aw_blizzard_look);', atmos)
        # the numbers: about 3.4 times the old fall, the slant 20 degrees off the vertical
        down, along = 52.5 * 0.9397, 52.5 * 0.342
        self.assertAlmostEqual(down / (143.75 * 0.1), 3.43, places=2)
        self.assertAlmostEqual(along / down, 0.364, places=3)            # tan 20 degrees
        lines = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
        self.assertEqual(len([l for l in lines if l.startswith('VIDEO|blizzardlook|aw_blizzard_look|0..1 (not saved, '
                                                                'default 1)')]), 1)
        self.assertIn('`dbg blizzardlook`', (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))

    def test_the_status_line_and_the_console(self):
        atmos = code('aw_atmos.c')
        self.assertIn('Cmd_AddCommand("aw_atmos_status",atmos_status);', atmos)
        self.assertIn('Cvar_RegisterVariable(&aw_rain_look);', atmos)
        lines = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
        self.assertEqual(len([l for l in lines if l.startswith('VIDEO|atmos status|aw_atmos_status|')]), 1)
        self.assertEqual(len([l for l in lines if l.startswith('VIDEO|rainlook|aw_rain_look|0..1 (not saved, default 1)')]),
                         1)
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('`dbg atmos status`', page)
        self.assertIn('`dbg rainlook`', page)

    def test_the_falling_weather_on_by_default_and_for_a_configuration_saved_before(self):
        # on by default once its frame cost on the 68040 and the Pi was measured (its own step, merged after that A/B)
        atmos = code('aw_atmos.c')
        self.assertIn('static cvar_t aw_atmos={"aw_atmos","3",true};', atmos)
        # a config.cfg saved with the old default holds aw_atmos 2, which no menu set: the falling weather's bit once
        self.assertIn('if(level<4)Cvar_SetValue(aw_atmos.name,(float)((int)aw_atmos.value|ATMOS_PRECIP));',
                      body('aw_atmos.c', 'static void atmos_migrate(int level)'))
        self.assertIn('aw_atmos_migrate=atmos_migrate;', body('aw_atmos.c', 'void AW_AtmosInit(void)'))
        fog = code('aw_fog.c')
        self.assertIn('#define DEFAULTS_LEVEL 5', fog)
        self.assertIn('if(level<4 && aw_atmos_migrate)aw_atmos_migrate(level);', body('aw_fog.c',
                                                                                       'static void horizon_migrate(void) {'))
        row = [l for l in (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
               if l.startswith('VIDEO|atmos|aw_atmos|')][0]
        self.assertIn('(saved, default 3)', row)

    def test_the_way_to_turn_the_rain_on_is_said_when_it_rains(self):
        # RAIN-DROPS-NOT-DRAWN-BY-DEFAULT-73: with the falling weather switched off, the first rain of the session prints
        # once how to turn it on; in rain or heavy rain only, never while the drops already fall
        update = body('aw_atmos.c', 'void AW_AtmosUpdate(void)')
        hint = update.split('}else{', 1)[1]
        self.assertIn('if((k==AW_PRECIP_RAIN || k==AW_PRECIP_HEAVY_RAIN) && s>0){', hint)
        self.assertIn('rain_hint_said=1;', hint)
        self.assertIn('dbg atmos 3 turns it on', hint)
        self.assertNotIn('dbg atmos 3 turns it on', update.split('}else{', 1)[0])

    def test_listed_and_no_function_the_68040_fpu_lacks(self):
        files = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        for name in ('tests/test_falling_weather.py', 'tests/aga_rain_streak_test.c'):
            self.assertIn('"%s"' % name, files)
        for name in ('aw_atmos.c', 'd_part.c', 'r_part.c'):
            text = code(name)
            for fn in ('pow', 'powf', 'exp', 'expf', 'log', 'logf', 'sin', 'sinf', 'cos', 'cosf', 'atan2', 'fmod', 'fabs'):
                self.assertIsNone(re.search(r'(?<![\w.])%s\s*\(' % fn, text), (name, fn))


if __name__ == '__main__':
    unittest.main()
