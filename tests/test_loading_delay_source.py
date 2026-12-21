"""Source contracts and extracted timer predicates; no compiler or game data.

These checks do not execute the engine. Real UI/mixer regression cases live in
aga_ui_test.c and aga_loading_audio_test.c for the existing Linux C harness.
"""
import ast
import math
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'


def source(name):
    text = (SRC / name).read_text(encoding='utf-8')
    return re.sub(r'/\*.*?\*/|//[^\n]*', '', text, flags=re.S)


def body(text, name):
    start = re.search(r'\b' + name + r'\s*\([^;{}]*\)\s*\{', text).end()
    depth = 1
    for end in range(start, len(text)):
        depth += (text[end] == '{') - (text[end] == '}')
        if not depth:
            return text[start:end]
    raise AssertionError('unclosed function: ' + name)


def predicate(expression, **values):
    """Evaluate only the arithmetic/comparison subset extracted from source."""
    expression = expression.replace('&&', ' and ').replace('||', ' or ')
    expression = re.sub(r'!(?!=)', ' not ', expression).strip()
    tree = ast.parse(expression, mode='eval')
    allowed = (ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.UnaryOp,
               ast.Not, ast.USub, ast.BinOp, ast.Sub, ast.Add, ast.Compare,
               ast.Gt, ast.GtE, ast.Lt, ast.LtE, ast.Eq, ast.NotEq,
               ast.Name, ast.Load, ast.Constant)
    if any(not isinstance(node, allowed) for node in ast.walk(tree)):
        raise AssertionError('unsupported timer predicate: ' + expression)
    return eval(compile(tree, '<production timer predicate>', 'eval'),
                {'__builtins__': {}}, values)


class LoadingDelaySourceTests(unittest.TestCase):
    def test_archived_default_and_config_seconds(self):
        ui = source('aw_ui.c')
        self.assertRegex(ui, r'region_loading_delay\s*=\s*\{\s*"aw_region_loading_delay","2",true\s*\}')
        self.assertIn('Cvar_RegisterVariable(&region_loading_delay)', body(ui, 'AW_UIInit'))
        config = (ROOT / 'config/game.cfg').read_text(encoding='utf-8')
        self.assertRegex(config, r'(?m)^aw_region_loading_delay 2$')
        self.assertIn('0 = instantly', config)
        self.assertIn('2 = after two seconds', config)
        # Cbuf splits unquoted semicolons before COM_Parse discards comments.
        # Default comments must not turn their second clause into commands.
        for line in config.splitlines():
            if line.lstrip().startswith('//'):
                self.assertNotIn(';', line)

    def test_extracted_clamps_are_finite_and_bounded(self):
        clamp = body(source('aw_ui.c'), 'AW_SetNextLoadingDelay')
        statements = re.findall(r'if\((.*?)\)seconds=([0-9.]+);', clamp)
        self.assertEqual(len(statements), 2)
        for supplied, expected in ((0, 0), (2, 2), (.25, .25), (-1, 0),
                                   (float('nan'), 0), (float('-inf'), 0),
                                   (60, 60), (1000, 60), (float('inf'), 60)):
            seconds = supplied
            for expression, result in statements:
                if predicate(expression, seconds=seconds):
                    seconds = float(result)
            self.assertEqual(seconds, expected)
            self.assertTrue(math.isfinite(seconds))

    def test_extracted_deadline_is_elapsed_real_time(self):
        timer = body(source('aw_ui.c'), 'AW_LoadingDelayExpired')
        self.assertLess(timer.index('if(!AW_LoadingDelayed())return 0;'), timer.index('Sys_FloatTime()'))
        expression = re.search(r'if\((now.*?)\)return 0;', timer).group(1)
        for elapsed, waiting in ((0, True), (1.999, True), (2, False), (2.001, False)):
            self.assertEqual(predicate(expression, now=10+elapsed,
                                       loading_started=10, loading_delay=2), waiting)
        self.assertIn('loading_delay=0;return 1;', timer)
        self.assertNotIn('realtime', timer)
        self.assertNotIn('host_frametime', timer)

    def test_reconnect_does_not_rearm_and_end_clears_pending_override(self):
        ui = source('aw_ui.c')
        begin = body(ui, 'AW_BeginLoadingStyle')
        self.assertLess(begin.index('if(loading_active)return;'), begin.index('loading_started='))
        self.assertIn('loading_delay=next_loading_delay;next_loading_delay=0;', begin)
        end = body(ui, 'AW_EndLoadingStyle')
        self.assertIn('loading_delay=loading_started=next_loading_delay=0;', end)
        self.assertIn('loading_region=next_loading_region=0;', end)
        self.assertIn('next_loading_style=-1;', end)
        self.assertIn('AW_EndLoadingStyle();', body(source('screen.c'), 'SCR_EndLoadingPlaque'))
        self.assertIn('SCR_EndLoadingPlaque', body(source('host.c'), 'Host_Error'))

    def test_only_accepted_automatic_crossings_arm_the_delay(self):
        scene = source('aw_scene.c')
        load = body(scene, 'load_scene')
        self.assertLess(load.index('AW_RegionSelect('), load.index('AW_SetNextLoadingDelay();'))
        self.assertRegex(load, r'if\(region_crossing\)\s*\{\s*AW_SetNextLoadingStyle\(.*?;\s*AW_SetNextLoadingDelay\(\);\s*\}')
        calls = [(p.name, source(p.name).count('AW_SetNextLoadingDelay();'))
                 for p in SRC.glob('*.c') if 'AW_SetNextLoadingDelay();' in source(p.name)]
        self.assertEqual(calls, [('aw_scene.c', 1)])
        self.assertIn('if(!pending)region_crossing=0;', body(scene, 'AW_SceneTick'))

    def test_begin_and_signon_do_not_draw_while_waiting(self):
        screen = source('screen.c')
        begin = body(screen, 'SCR_BeginLoadingPlaque')
        self.assertIn('if(!AW_LoadingDelayed())SCR_UpdateScreen ();', begin)
        self.assertIn('scr_disabled_for_loading = true;', begin)
        draw = body(screen, 'SCR_UpdateScreen')
        self.assertIn('SCR_LoadingUpdate();\n            return;', draw)
        self.assertIn('SCR_LoadingUpdate();\n        if(AW_LoadingDelayed())return;', draw)
        ui = body(source('aw_ui.c'), 'AW_UILoading')
        self.assertLess(ui.index('if(AW_LoadingDelayed())return;'), ui.index('memcpy('))

    def test_progress_draws_only_ui_and_has_no_allocation_or_renderer(self):
        update = body(source('screen.c'), 'SCR_LoadingUpdate')
        # a delayed short crossing draws once its delay has passed; otherwise only the loading bar's redraw while the
        # plaque is up (LOADING-PROGRESS-BAR-73: aw_ui.c AW_LoadBarDue, at most twice a second, only when it moved)
        self.assertIn('if(AW_LoadingDelayed()){if(!AW_LoadingDelayExpired())return;}', update)
        self.assertIn('else if(!scr_disabled_for_loading || !AW_LoadBarDue())return;', update)
        self.assertLess(update.index('if(!AW_LoadingDelayExpired())return;'), update.index('AW_UILoading();'))
        self.assertLess(update.index('AW_LoadBarDue()'), update.index('AW_UILoading();'))
        self.assertLess(update.index('VID_Update(&vrect)'), update.index('AW_LoadBarDrawn(Sys_FloatTime()-started);'))
        self.assertIn('V_UpdatePalette();', update)
        self.assertIn('VID_Update(&vrect)', update)
        self.assertIn('scr_drawloading=was_loading;', update)
        for forbidden in ('SCR_UpdateScreen(', 'V_RenderView(', 'R_RenderView(',
                          'malloc(', 'Hunk_', 'Cache_', 'COM_Load'):
            self.assertNotIn(forbidden, update)
        ui = source('aw_ui.c')
        self.assertIn('static byte background[64776],loading_background[64776];', ui)

    def test_silent_mode_registers_progress_and_audio_keeps_its_cadence(self):
        sound = source('snd_dma.c')
        initialize = body(sound, 'S_Init')
        self.assertLess(initialize.index('aw_load_audio_tick = S_LoadingUpdate;'), initialize.index('COM_CheckParm("-nosound")'))
        update = body(sound, 'S_LoadingUpdate')
        self.assertIn('if(!aw_loading_music || servicing)return;', update)
        self.assertIn('if(sound_started && !snd_blocked){', update)
        self.assertIn('if(!(now>=previous && now-previous<0.02)){', update)
        self.assertLess(update.index('servicing=1;'), update.index('CDAudio_Update();S_Update_();'))
        self.assertLess(update.index('CDAudio_Update();S_Update_();'), update.index('SCR_LoadingUpdate();'))
        self.assertRegex(update, r'\}\s*\}\s*SCR_LoadingUpdate\(\);\s*servicing=0;')

    def test_loading_bar_is_moved_by_the_loads_own_work(self):
        # LOADING-PROGRESS-BAR-73: every tick of the load (a read slice, an entity) and every step reached reach the bar
        # (snd_dma.c, set by screen.c), the room's models are counted as they load (chim/chim_room.c), and every step
        # the bar knows marks itself where it is set, also the steps that read nothing (the native checks of the bar
        # itself: tests/aga_ui_test.c)
        sound = source('snd_dma.c')
        update = body(sound, 'S_LoadingUpdate')
        self.assertLess(update.index('if(!aw_loading_music || servicing)return;'),
                        update.index('if(aw_load_bar)aw_load_bar(aw_load_phase,1);'))
        self.assertIn('if(aw_load_bar)aw_load_bar(aw_load_phase,0);', body(sound, 'S_LoadingMark'))
        self.assertIn('aw_load_phase="plaque";', body(sound, 'S_LoadingBegin'))
        init = body(source('screen.c'), 'SCR_Init')
        self.assertIn('aw_load_bar = AW_LoadBarWork;', init)
        self.assertIn('chim_room_progress = AW_LoadBarCount;', init)
        load = body(source('chim/chim_room.c'), 'RoomLoad')
        self.assertLess(load.index('chim_room_progress (0, room.models);'), load.index('ChimModels_Step (id, &budget);'))
        self.assertLess(load.index('ChimModels_Step (id, &budget);'), load.index('chim_room_progress (i + 1, room.models);'))
        ui = source('aw_ui.c')
        table = ui[ui.index('loadbar_steps[]='):ui.index('#define LOADBAR_STEPS')]
        steps = re.findall(r'\{"([^"]+)",([.0-9]+)f?\}', table)
        ends = [float(end) for _, end in steps]
        self.assertEqual(ends, sorted(ends))
        self.assertTrue(0 <= ends[0] and ends[-1] < 1)
        marked = set()
        for name in ('sv_main.c', 'cl_parse.c', 'host_cmd.c'):
            marked.update(re.findall(r'aw_load_phase = "([^"]+)";S_LoadingMark \(\);', source(name)))
        self.assertEqual(sorted(name for name, _ in steps if name != 'plaque'), sorted(marked))
        spawn = source('sv_main.c')
        self.assertLess(spawn.index('aw_load_phase = "server: scenery";'), spawn.index('AW_SceneryBegin(sv.worldmodel->entities);'))
        self.assertLess(spawn.index('AW_SceneryBegin(sv.worldmodel->entities);'), spawn.index('aw_load_phase = "server: entities";'))
        self.assertLess(spawn.index('aw_load_phase = "server: entities";'), spawn.index('ED_LoadFromFile (sv.worldmodel->entities);'))
        # aw_loading_bar 1 (saved) by default; 0 is the loading screen of before
        self.assertIn('static cvar_t loading_bar={"aw_loading_bar","1",true};', ui)
        self.assertIn('Cvar_RegisterVariable(&loading_bar);', body(ui, 'AW_UIInit'))
        self.assertIn('loadbar_begin();', body(ui, 'AW_BeginLoadingStyle'))
        self.assertIn('loadbar_finish();', body(ui, 'AW_EndLoadingStyle'))

    def test_every_file_call_of_a_load_ticks_the_bar(self):
        # LOADING-PROGRESS-BAR-73: the Seyda Neen start's first settle frame and its first server frame (1.0 and 0.7 s,
        # in a frame that was 95 % disk wait) gave no tick: every file lookup, open, read and seek ticks the load now
        # (aw_spike.h aw_load_disk_tick), under the plaque only and never from inside the service itself (the music's
        # own reads), and every step's line says its disk wait and lookups
        spike = source('aw_spike.h')
        bodies = spike[spike.index('#define AW_DISKWAIT_BODIES'):]
        for wrapper in ('AW_DiskFopen', 'AW_DiskFread', 'AW_DiskFseek'):
            code = bodies[bodies.index(wrapper + '('):]
            code = code[:code.index('return ')]
            self.assertLess(code.index('AW_DISK_END(t0);'), code.index('if(aw_load_disk_tick)aw_load_disk_tick();'))
        self.assertRegex(source('aw_spike.c'), r'\bvoid\s+\(\*aw_load_disk_tick\)\(void\);')
        find = body(source('common.c'), 'COM_FindFile')
        self.assertLess(find.index('AW_DISK_END (disk_t0);'), find.index('aw_load_disk_tick ();'))
        sound = source('snd_dma.c')
        self.assertIn('static void S_LoadingDiskTick(void){if(aw_loading_music && !servicing)S_LoadingUpdate();}', sound)
        self.assertIn('aw_load_disk_tick = S_LoadingDiskTick;', body(sound, 'S_Init'))
        self.assertIn('(disk %ld ms, %ld lookups)', body(source('aw_ui.c'), 'loadbar_close'))

    def test_automatic_black_indicator_keeps_font_palette_and_intro_black(self):
        ui = source('aw_ui.c')
        draw = body(ui, 'AW_UILoading')
        self.assertRegex(draw, r'if\(loading_blank\)\{\s*AW_UIFill\(.*loading_region\?AW_UIColor\(0,0,0\):0\);\s*if\(loading_region\)\{')
        # LOADING-BAR-GOLD-NOT-PINK-73: a region crossing's black is the game palette with the loading bar's colours
        # written into entries that screen does not use (the game palette itself without the bar)
        self.assertIn('loading_region?held_black_palette():loading_black_palette', body(ui, 'AW_UIMenuPalette'))
        self.assertIn('if(!host_basepal || !held_screen())return host_basepal;', body(ui, 'held_black_palette'))
        style = body(ui, 'AW_SetNextLoadingStyle')
        self.assertIn('next_loading_delay=0;next_loading_region=0;', style)
        self.assertNotIn('AW_SetNextLoadingDelay', source('aw_intro.c'))


if __name__ == '__main__':
    unittest.main()
