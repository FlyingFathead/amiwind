# SPDX-License-Identifier: GPL-3.0-only
"""The storm sprites (BLIGHT-WIND-SPRITES-68, v0.0.70): in an ash storm, a blight storm and a blizzard, small sprites fly
almost horizontally across the view along the storm's wind, grey-brown, red-brown, white and blue, in five looks after
id Software's cheap particles (aw_stormfx.h), with a count and a pixel budget; DemoWind shows the five looks (effects 5
to 9); dbg atmos status prints its cost line every time and the storm sprites' lines; a debug word that a numeric
setting does not know is refused (DBG-SETTING-WORD-SILENT-70: dbg atmos status on an image whose command list had no
status entry set aw_atmos to 0 silently).

The rules and the drawing are native-tested in tests/aga_stormfx_test.c; the router in tests/aga_console_test.c (run by
tests/test_aga_native_source.py); here their wiring into the game, DemoWind, the command list and the docs."""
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


def catalogue():
    return (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class StormSpritesNativeTests(unittest.TestCase):
    def test_the_motes_fly_along_the_wind_in_their_colours_within_the_budget(self):
        native.NativeSourceTests().compile_run('aga_stormfx_test.c', [SRC / 'aw_stormfx_rules.c',
                                                                     SRC / 'aw_stormfx_draw.c'], cflags=UBSAN)


class StormSpritesGameTests(unittest.TestCase):
    def test_the_game_steps_them_outdoors_in_a_storm_and_draws_them_after_the_particles(self):
        part = code('r_part.c')
        # a hook, not a call: the tests that link r_part.c get no new symbol (NULL: none)
        self.assertIn('void (*aw_stormfx_draw)(void);', part)
        draw = body('r_part.c', 'void R_DrawParticles (void)')
        self.assertLess(draw.index('r_part_frames++;'), draw.index('aw_stormfx_draw ();'))
        game = code('aw_stormfx.c')
        self.assertIn('aw_stormfx_draw=storm_draw;', body('aw_stormfx.c', 'void AW_StormFxInit(void)'))
        update = body('aw_stormfx.c', 'void AW_StormFxUpdate(void)')
        self.assertIn('kind=AW_StormFxKind(AW_WeatherFalling(&strength),AW_WeatherCurrent());', update)
        # the look of this storm: the setting's (by storm, the default) through the one rule, after the kind is known
        self.assertIn('look=AW_StormFxLookFor(AW_StormFxLookSetting(),kind);', update)
        self.assertLess(update.index('kind=AW_StormFxKind('), update.index('look=AW_StormFxLookFor('))
        self.assertIn('storm_look=look;', update)
        self.assertIn('if(!AW_WeatherStorm(dir)){dir[0]=0;dir[1]=1;}', update)
        self.assertIn('AW_StormFxStep(&storm,kind,look,dir,r_refdef.vieworg,vpn,last_want,seconds);', update)
        self.assertIn('last_want=AW_StormFxBudget(look,AW_StormFxCountSetting(),strength,AW_WEATHER_STEPS);', update)
        self.assertIn('AW_StormFxColoursStep(&storm_colours,kind,16);', update)    # a part a frame, no long frame
        sdraw = body('aw_stormfx.c', 'static void storm_draw(void)')
        self.assertIn('v.zbuffer=d_pzbuffer;', sdraw)                            # behind the nearer surfaces
        self.assertIn('int look=storm_look;', sdraw)                             # drawn in the look they were stepped in
        self.assertIn('AW_StormFxDraw(&storm,look,&v,&storm_colours.paint,AW_STORMFX_PIXELS,&counts);', sdraw)
        # the settings: not saved, each storm its own look by default (the maintainer's choice, v0.0.70-dev7; the
        # streaks everywhere before), each look's own count
        self.assertIn('static cvar_t aw_stormfx={"aw_stormfx","6"};', game)
        self.assertNotIn('static cvar_t aw_stormfx={"aw_stormfx","2"};', game)
        self.assertIn('static cvar_t aw_stormfx_count={"aw_stormfx_count","0"};', game)
        atmos = body('aw_atmos.c', 'void AW_AtmosUpdate(void)')
        self.assertIn('AW_StormFxIndoors();return;}', atmos)                      # none in a room
        self.assertLess(atmos.index('AW_StormFxIndoors();'), atmos.index('AW_StormFxUpdate();'))
        self.assertIn('AW_StormFxInit();', body('aw_atmos.c', 'void AW_AtmosInit(void)'))
        make =(ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        for name in ('aw_stormfx_rules.c', 'aw_stormfx_draw.c', 'aw_stormfx.c'):
            self.assertIn(name, make)

    def test_the_status_prints_its_cost_line_every_time_and_the_storm_sprites(self):
        # DBG-SETTING-WORD-SILENT-70 / the brief's cost line: before, the "Since the last status" line was printed only
        # when a frame had been drawn since; the storm sprites add their own two lines
        status = body('aw_atmos.c', 'static void atmos_status(void)')
        self.assertNotIn('if(frames)', status)
        self.assertIn('Con_Printf("Since the last status: %lu frames; the update %ld us a frame; particles drawn %lu a frame',
                      status)
        self.assertIn('AW_StormFxStatus();', status)
        lines = body('aw_stormfx.c', 'void AW_StormFxStatus(void)')
        self.assertIn('Storm sprites (aw_stormfx %d: %s; aw_stormfx_count %d): %s drawn as %s,', lines)
        self.assertIn('storm.alive?AW_StormFxLookName(storm_look):"-"', lines)  # the look of this storm, by storm
        self.assertIn('Storm sprites since the last status: %lu steps in %ld us a step; %lu frames drawn in %ld us a frame',
                      lines)

    def test_a_numeric_setting_refuses_a_word_its_help_does_not_name(self):
        route = body('aw_console.c', 'static int route_format(route_t *r,int argc,char **argv,int j,const char *args,char *out,int capacity)')
        self.assertIn('else if(var->string && plain_number(var->string) && !plain_number(token) && '
                      '!help_names(r->arguments,token))', route)
        # no entry of the shipped list routes onto a setting with a word its help does not name, and no setting's help
        # names the words of a longer entry of its own (status, count): a missing entry is then an unknown command
        for line in catalogue()[1:]:
            if not line or line.startswith('#'):
                continue
            group, words, command, help_ = line.split('|', 3)
            if words in ('atmos', 'stormsprites'):
                for word in ('status', 'count'):
                    self.assertIsNone(re.search(r'(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])' % word, help_, re.I),
                                      (words, word))

    def test_each_storm_has_its_own_look_by_default(self):
        # BLIGHT-WIND-SPRITES-68, the maintainer's choice from the clips of the five looks (29 November 2026): the big
        # square sprites in ash and blight storms, the streaks in blizzards; before, one look (the streaks) everywhere
        header = code('aw_stormfx.h')
        self.assertIn('#define AW_STORMFX_BY_STORM 6', header)
        rules = code('aw_stormfx_rules.c')
        self.assertIn('static const int storm_looks[AW_STORMFX_KINDS]={AW_STORMFX_SPRITES,AW_STORMFX_SPRITES,'
                      'AW_STORMFX_STREAKS};', rules)
        self.assertIn('if(setting==AW_STORMFX_BY_STORM)return AW_StormFxStormLook(kind);',
                      body('aw_stormfx_rules.c', 'int AW_StormFxLookFor(int setting,int kind)'))
        self.assertIn('return look<0 || look>AW_STORMFX_BY_STORM?0:look;',
                      body('aw_stormfx.c', 'int AW_StormFxLookSetting(void)'))
        help_ = [l for l in catalogue() if l.startswith('VIDEO|stormsprites|aw_stormfx|')][0]
        self.assertIn('0..6 (not saved, default 6)', help_)
        self.assertIn('6 each storm its own look: sprites in ash and blight storms, streaks in blizzards', help_)
        # DemoWind still shows every look whatever the setting: effects 5 to 9 are looks 1 to 5
        self.assertIn('int look=dw.effect-DW_STORM+1,kind=dw.step,want;',
                      body('aw_demowind.c', 'static void dw_storm(double now,double *step_ms,double *draw_ms,'
                                            'unsigned long *pixels)'))
        sky = (ROOT / 'docs' / 'DAY_NIGHT_AND_SKY.md').read_text(encoding='utf-8')
        self.assertIn('By default (`dbg stormsprites 6`, since v0.0.70-dev7) each storm has its own look', sky)

    def test_the_command_list_and_the_docs(self):
        lines = catalogue()
        self.assertEqual(len([l for l in lines if l.startswith('VIDEO|stormsprites|aw_stormfx|0..6 (not saved, default 6)')]),
                         1)
        self.assertEqual(len([l for l in lines if l.startswith('VIDEO|stormsprites count|aw_stormfx_count|0..192 ')]), 1)
        demo = [l for l in lines if l.startswith('PLAYTESTING|demowind|aw_demowind|')]
        self.assertEqual(len(demo), 1)
        self.assertIn('effect 1-14', demo[0])                                  # 10-14 the effect kinds (v0.0.72)
        self.assertIn('storm 0-2', demo[0])
        for l in lines:
            self.assertLess(len(l), 384, l[:60])                               # aw_console.c DEBUG_LINE
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('`dbg stormsprites`', page)
        self.assertIn('`dbg stormsprites count`', page)
        sky = (ROOT / 'docs' / 'DAY_NIGHT_AND_SKY.md').read_text(encoding='utf-8')
        self.assertIn('Storm sprites (v0.0.70; `dbg stormsprites`', sky)
        demowind = (ROOT / 'docs' / 'DEMOWIND.md').read_text(encoding='utf-8')
        self.assertIn('Storm sprites', demowind)
        self.assertIn('`dbg demowind storm', demowind)


class StormSpritesDemoWindTests(unittest.TestCase):
    def test_effects_five_to_nine_are_the_five_looks_in_the_three_storms(self):
        demo = code('aw_demowind.c')
        # 14 since v0.0.72: effects 10 to 14 are the effect kinds (tests/test_effect_kinds.py), after the storm's five
        self.assertIn('#define DW_EFFECTS 14', demo)
        self.assertIn('#define DW_STORM 4', demo)
        self.assertIn('#define DW_EFX 9', demo)
        storm = body('aw_demowind.c', 'static void dw_storm(double now,double *step_ms,double *draw_ms,unsigned long *pixels)')
        # the game's own code: the same step, the same drawing, the setting's count
        self.assertIn('want=AW_StormFxBudget(look,AW_StormFxCountSetting(),1,1);', storm)
        self.assertIn('AW_StormFxStep(dw.storm,kind,look,dw_wind,eye,forward,want,seconds);', storm)
        self.assertIn('*pixels=AW_StormFxDraw(dw.storm,look,&v,&dw.storm_colours[kind].paint,AW_STORMFX_PIXELS,NULL);', storm)
        self.assertIn('v.zbuffer=NULL;', storm)
        # the backdrop is drawn before the clock starts: only the step and the drawing are timed
        self.assertLess(storm.index('dw_storm_backdrop('), storm.index('t0=Sys_FloatTime();'))
        bake = body('aw_demowind.c', 'static void dw_bake(void)')
        self.assertIn('AW_StormFxColoursStep(&dw.storm_colours[kind],kind,AW_STORMFX_TABLE_ENTRIES);', bake)
        select = body('aw_demowind.c', 'static void dw_select(int effect,int step)')
        # the storm's three only for the storm sprites (the effect kinds after them keep the eight distances)
        self.assertIn('if(dw.effect>=DW_STORM && dw.effect<DW_EFX && step>AW_STORMFX_KINDS-1)step=AW_STORMFX_KINDS-1;',
                      select)
        command = body('aw_demowind.c', 'static void dw_command(void)')
        self.assertIn('!Q_strcasecmp((char *)a,"storm")', command)
        self.assertIn('dw_select(dw.effect>=DW_STORM && dw.effect<DW_EFX?dw.effect:DW_STORM,', command)
        # the storm sprites' frames come after the effect kinds' dispatch, so effects 10-14 never draw as a storm
        draw = body('aw_demowind.c', 'void AW_DemoWindDraw(void)')
        self.assertLess(draw.index('if(dw.effect>=DW_EFX){dw_efx_frame();return;}'),
                        draw.index('if(dw.effect>=DW_STORM){dw_storm_frame();return;}'))
        # allocated on dbg demowind on, freed with the rest on off
        start = body('aw_demowind.c', 'static int dw_start(void)')
        self.assertIn('dw.storm=AW_TryMalloc(sizeof(aw_stormfx_t));', start)
        self.assertIn('free(dw.storm);free(dw.storm_colours);', body('aw_demowind.c', 'static void dw_free(void)'))

    def test_listed_and_no_function_the_68040_fpu_lacks(self):
        files = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        for name in ('tests/test_storm_sprites.py', 'tests/aga_stormfx_test.c', 'engine/aga/src/aw_stormfx.h',
                     'engine/aga/src/aw_stormfx.c', 'engine/aga/src/aw_stormfx_rules.c', 'engine/aga/src/aw_stormfx_draw.c'):
            self.assertIn('"%s"' % name, files)
        for name in ('aw_stormfx.c', 'aw_stormfx_rules.c', 'aw_stormfx_draw.c', 'aw_demowind.c'):
            text = code(name)
            for fn in ('pow', 'powf', 'exp', 'expf', 'log', 'logf', 'sin', 'sinf', 'cos', 'cosf', 'atan2', 'fmod', 'fabs',
                       'sqrt', 'sqrtf', 'rand'):
                self.assertIsNone(re.search(r'(?<![\w.])%s\s*\(' % fn, text), (name, fn))


if __name__ == '__main__':
    unittest.main()
