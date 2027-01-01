# SPDX-License-Identifier: GPL-3.0-only
"""Photo mode (dbg photomode / dbg killhud) and the crosshair preference:
source contracts for the parts the native fixtures do not compile (screen.c,
host.c, view.c), the shipped defaults and the key bindings. The behaviour is
exercised by tests/aga_photo_test.c, aga_menu_test.c and aga_keymap_test.c."""
import re
import unittest
from pathlib import Path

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


class PhotoModeSourceTests(unittest.TestCase):
    def test_full_screen_view_uses_the_intermission_size(self):
        calc = body(source('screen.c'), 'SCR_CalcRefdef')
        # Photo mode and the vanity orbit share one full-view predicate (aw_vanity_fullview).
        self.assertIn('AW_PhotoModeActive ()', body(source('screen.c'), 'static int SCR_AWFullView'))
        self.assertRegex(calc, r'if \(cl\.intermission \|\| SCR_AWFullView \(\)\)\s*size = 120;')
        # Neither the reserved HUD strip nor the coordinate strip shrinks the view.
        self.assertIn('!cl.intermission && !SCR_AWFullView () && sb_lines < 48', calc)
        self.assertIn('AW_DebugCoordsEnabled() && !SCR_AWFullView () && sb_lines < 12', calc)

    def test_prompts_names_subtitles_and_pause_are_skipped_and_notice_drawn(self):
        update = body(source('screen.c'), 'SCR_UpdateScreen')
        self.assertRegex(update, r'if \(!AW_PhotoModeActive\(\)\)\s*SCR_DrawPause \(\);')
        # (the vanity orbit's full view hides them too: !vanity)
        self.assertRegex(update, r'if \(!AW_PhotoModeActive\(\) && !vanity\)\s*AW_SceneDraw\(\);')
        # PHOTO-GALLERY-TEXT-33: test-room and gallery instruction text is hidden.
        # (bare: the orbit's full view, not a death's, which keeps the Arena's screens: DEATH-VIEW-FULL-SCREEN-79)
        self.assertRegex(update, r'if \(!AW_PhotoModeActive\(\) && \(!bare \|\| [^\n]*\)\)\s*AW_GalleryDraw\(\);')
        # The message box is drawn in photo mode only for photo mode's own notice.
        # With the HUD hidden (Ctrl+Alt+H, UI-HUD-TOGGLE-KEY-51) messages and dialogue stay.
        self.assertRegex(update, r'if \(\(!AW_PhotoModeActive\(\) && \(!bare \|\| aw_hud_hidden\)\) \|\| '
                                 r'AW_PhotoNoticeShowing\(\)\)\s*AW_UIDraw\(\);')
        self.assertLess(update.index('AW_PhotoDraw ()'), update.index('if (!vanity)\n            Sbar_Draw ();'))
        # Notices use AmiWind's message box (the Wait refusal's), not a centre print.
        photo = source('aw_photo.c')
        self.assertIn('AW_UISubtitle("",text,seconds);', body(photo, 'show'))
        self.assertNotIn('CenterPrint', photo)
        self.assertNotIn('SCR_ClassicCenterPrint', source('screen.c'))
        self.assertIn('if(AW_PhotoModeActive() && h<72)h=72;', body(source('aw_ui.c'), 'AW_UIDraw'))
        # Game messages still go to subtitles; the original Quake body is kept.
        self.assertIn('AW_UICenterMessage(str);', body(source('screen.c'), 'SCR_CenterPrint'))

    def test_config_is_written_with_pre_photo_settings(self):
        shutdown = body(source('host.c'), 'Host_Shutdown')
        self.assertLess(shutdown.index('AW_PhotoConfigRestore ();'), shutdown.index('Host_WriteConfiguration ();'))

    def test_crosshair_is_quakes_saved_cvar_and_on_by_default(self):
        self.assertIn('cvar_t\tcrosshair = {"crosshair", "0", true};', (SRC / 'view.c').read_text(encoding='utf-8'))
        self.assertIn('if (crosshair.value)', source('view.c'))
        self.assertRegex((ROOT / 'tools' / 'prepare_quake.py').read_text(encoding='utf-8'), r'\ncrosshair 1\n')
        photo = source('aw_photo.c')
        self.assertIn('"crosshair"', photo)
        self.assertIn('Cvar_SetValue("crosshair"', photo)

    def test_default_sensitivity_unchanged_and_saved(self):
        # OPTIONS-MOUSE-SENSITIVITY-48: the menu and dbg sensitivity edit Quake's own saved setting; its
        # default stays 3 in the engine and in the shipped default.cfg.
        self.assertIn('cvar_t\tsensitivity = {"sensitivity","3", true};', (SRC / 'cl_main.c').read_text(encoding='utf-8'))
        self.assertIn('cvar_t\tm_pitch = {"m_pitch","0.022", true};', (SRC / 'cl_main.c').read_text(encoding='utf-8'))
        self.assertRegex((ROOT / 'tools' / 'prepare_quake.py').read_text(encoding='utf-8'), r'\nsensitivity 3\n')
        self.assertIn('mouse_x *= sensitivity.value;', source('in_amiga.c'))
        photo = source('aw_photo.c')
        self.assertIn('Cvar_SetValue("sensitivity",tenths/10.0f);', photo)
        self.assertIn('Cmd_AddCommand("aw_sensitivity",sensitivity_command);', photo)
        header = (SRC / 'quakedef.h').read_text(encoding='utf-8')
        for line in ('#define AW_SENSITIVITY_MENU_MIN 5', '#define AW_SENSITIVITY_MENU_MAX 100',
                     '#define AW_SENSITIVITY_CONSOLE_MIN 1', '#define AW_SENSITIVITY_CONSOLE_MAX 200'):
            self.assertIn(line, header)

    def test_crosshair_style_saved_and_classic_look_kept(self):
        # OPTIONS-CROSSHAIR-STYLE-48: colour and shape are saved settings, default 0 = Warm white, Cross.
        photo = source('aw_photo.c')
        self.assertIn('static cvar_t crosshair_colour={"aw_crosshair_colour","0",true};', photo)
        self.assertIn('static cvar_t crosshair_shape={"aw_crosshair_shape","0",true};', photo)
        self.assertIn('{"Warm white","Yellow","Green","Blue"}', photo)
        self.assertIn('{"Cross","Open cross","Small cross","Dot"}', photo)
        view = source('view.c')
        draw = body(view, 'void AW_CrosshairDraw')
        # Classic + Cross is the old draw call itself, byte for byte the same pixels.
        # (the owned-item cue, off by default, draws the cross in its own red instead)
        self.assertRegex(draw, r"if \(!shape && !colour && !owned\)\s*\{\s*Draw_Character \(x, y, '\+'\);\s*return;")
        self.assertIn('int aw_crosshair_owned_cue = 0;', view)
        self.assertIn('AW_CrosshairDraw (x, y);', view)
        # The pick crosshair (dbg companion pick) keeps its own red cross and its white "picking" one.
        self.assertRegex(view, r"if \(pick == 1\)\s*Draw_Character \(x, y, '\+'\);")
        self.assertIn('Draw_Fill(x,y+3,8,2,red);Draw_Fill(x+3,y,2,8,red);', source('aw_companion.c'))
        # No per-frame palette search: the entry is cached per colour and palette; a palette set switch rewrites the
        # palette in place (PALETTE-PER-AREA-72), so its serial is part of the key and the entry follows the switch.
        colour = body(view, 'static int V_CrosshairColour')
        self.assertIn('if (value == cached_value && host_basepal == cached_palette && v_palette_serial == cached_serial)',
                      colour)
        self.assertIn('cached_serial = v_palette_serial;', colour)

    def test_options_pages_and_full_screen(self):
        menu = source('aw_menu.c')
        self.assertIn('{"Prefs","Audio","Controls","Video"}', menu)
        for text in ('"Show crosshairs: On"', '"Crosshair colour: %s"', '"Crosshair shape: %s"', '"Mouse sensitivity"',
                     '"Invert Y axis: On"', '"Reset to defaults"', '"Extra RAM: Automatic"', '"Photo mode"'):
            self.assertIn(text, menu)
        self.assertIn('Cvar_SetValue("m_pitch",-Cvar_VariableValue("m_pitch"));', menu)
        self.assertIn('AW_UIBox(0,0,vid.width,vid.height);', body(menu, 'static void options_draw'))
        self.assertIn('aw_menu_fullscreen=fullscreen;', menu)
        # The world is not drawn behind the full-screen Options panel, whatever aw_modal_black says.
        hidden = body(source('aw_ui.c'), 'int AW_ModalWorldHidden')
        self.assertIn('if(aw_menu_fullscreen && aw_menu_fullscreen() && !cl.intermission && !death_prompt())return 1;', hidden)
        self.assertRegex(body(source('screen.c'), 'SCR_UpdateScreen'), r'if\(!AW_ModalWorldHidden\(\)\) \{\s*VID_LockBuffer \(\);\s*V_RenderView \(\);')

    def test_photo_mode_switches_and_saved_settings(self):
        photo = source('aw_photo.c')
        self.assertIn('{"aw_photomode_nofog","0",true}', photo)
        self.assertIn('{"aw_photomode_noclip","1",true}', photo)
        self.assertIn('{"aw_photomode_hands","0",true}', photo)
        for name in ('crosshair', 'aw_fog', '_aw_debug_all', '_aw_debug_coords', 'aw_ui_hud', 'aw_compass', 'aw_ui_frame',
                     'r_drawviewmodel'):
            self.assertIn('"%s"' % name, body(photo, 'enter') + photo[:photo.index('static char saved_values')])
        # Every saved name is a setting the engine registers.
        registered = set()
        for f in SRC.glob('*.c'):
            registered.update(re.findall(r'cvar_t\s+\w+\s*=\s*\{\s*"([^"]+)"', f.read_text(encoding='latin-1')))
        for name in ('crosshair', 'aw_fog', '_aw_debug_all', '_aw_debug_coords', 'aw_ui_hud', 'aw_compass', 'aw_ui_frame',
                     'r_drawviewmodel'):
            self.assertIn(name, registered)
        # Hiding the hands model leaves the torch's eye light: the light does not read r_drawviewmodel.
        torch = source('aw_torch.c')
        self.assertNotIn('r_drawviewmodel', body(torch, 'AW_TorchUpdate'))
        self.assertIn('!r_drawviewmodel.value', body(torch, 'AW_TorchDraw'))
        self.assertIn('if (!r_drawviewmodel.value', body(source('r_main.c'), 'R_DrawViewModel'))
        # Ctrl+H is dbg hud itself, not a second overlay.
        self.assertIn('amiwind_show_debug 1', photo)

    def test_debug_strip_spans_the_full_width_in_photo_mode(self):
        # PHOTO-DEBUG-STRIP-33
        draw = body(source('aw_hud.c'), 'Sbar_Draw')
        self.assertIn('if(AW_PhotoModeActive())Draw_Fill(0,vid.height-18,vid.width,18,255);', draw)
        self.assertIn('else if(!AW_PhotoModeActive())AW_SmallString(HUD_RIGHT_X,vid.height-lift-8,"WASD / F10 console");', draw)

    def test_right_click_leaves_inspect_mode_and_the_key_help_says_so(self):
        # INSPECT-NO-RIGHT-CLICK-EXIT-42: keys.c offers the right/middle button to inspect mode before the photo
        # keys and every game binding (+aw_alt), only in game; the key help lists it.
        event = body(source('keys.c'), 'Key_Event')
        hook = event.index('if (down && key_dest == key_game && taken != 4 && aw_inspect_key && aw_inspect_key(key)) return;')
        self.assertLess(event.index("key == '`' || key == K_F10"), hook)
        self.assertLess(hook, event.index('keydown[K_CTRL] && AW_PhotoKey(key)'))
        self.assertIn('{"Right click","Leave inspect (dbg hud)"}', source('aw_wait.c'))
        inspect = source('aw_inspect.c')
        self.assertIn('if(!enabled || (k!=K_MOUSE3 && k!=K_MOUSE2))return 0;', inspect)
        self.assertIn('aw_inspect_key=key;', inspect)
        # INSPECT-OVER-VIEWPORT-42: while inspect is on, the strip under the view grows by the lines
        # under the stat bars ("underneath the player stats HUD", the maintainer).
        self.assertIn('if (AW_InspectEnabled() && !cl.intermission && !SCR_AWFullView () && sb_lines < AW_INSPECT_SB_LINES) '
                      'sb_lines = AW_INSPECT_SB_LINES;', source('screen.c'))
        self.assertIn('#define AW_INSPECT_SB_LINES (48+AW_INSPECT_LIFT)', source('aw_inspect.h'))
        ui = source('aw_ui.c')
        self.assertIn('int i,boxes,y=vid.height-26-hud_lift();', ui)
        self.assertIn('aw_ui_hud_lift=AW_InspectHudLift;', source('aw_hud.c'))

    def test_light_gallery_strip_hidden_unless_debug_hud(self):
        draw = body(source('aw_hud.c'), 'Sbar_Draw')
        self.assertIn('if((!AW_PhotoModeActive() || AW_DebugOverlaysEnabled()) && AW_LightGalleryDraw())return;', draw)
        # Its keys do not depend on drawing.
        self.assertNotIn('AW_PhotoModeActive', body(source('aw_wait.c'), 'AW_WaitKey'))

    def test_bindings_f10_console_f_hands_and_photo_keys_before_bindings(self):
        keymaps = (ROOT / 'config' / 'keymaps.cfg').read_text(encoding='utf-8')
        self.assertIn('bind "F10" toggleconsole', keymaps)
        self.assertIn('bind "f" "impulse 202"', keymaps)
        self.assertIn('bind "CTRL" +aw_sneak', keymaps)   # SNEAK-58: sneak; fast flight in debug noclip
        self.assertNotRegex(keymaps.lower(), r'bind "?(h|ctrl\+f|ctrl\+h)"? ')
        event = body(source('keys.c'), 'Key_Event')
        console = event.index("key == '`' || key == K_F10")
        photo = event.index('keydown[K_CTRL] && AW_PhotoKey(key)')
        self.assertLess(console, photo)
        self.assertLess(photo, event.index('AW_GalleryKey('))

    def test_console_opening_reminds_and_init_registers(self):
        self.assertIn('AW_PhotoConsoleReminder();', body(source('console.c'), 'Con_ToggleConsole_f'))
        self.assertIn('AW_PhotoInit();', body(source('aw_debug.c'), 'AW_DebugInit'))
        self.assertIn('aw_photo.c', (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8'))

    def test_catalogue_names_and_docs(self):
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        for words, handler in (('photomode', 'aw_photomode'), ('killhud', 'aw_photomode'),
                               ('crosshair', 'aw_crosshair'), ('crosshairs', 'aw_crosshair'),
                               ('sensitivity', 'aw_sensitivity')):
            self.assertRegex(catalogue, r'\n[A-Z /]+\|%s\|%s\|' % (words, handler))
        keymaps_doc = (ROOT / 'docs' / 'KEYMAPS.md').read_text(encoding='utf-8')
        for text in ('Ctrl+F', 'Ctrl+H', 'dbg photomode', 'Options > Prefs > Show crosshairs', 'dbg crosshair colour',
                     'dbg sensitivity', 'Invert Y axis', '[ Prefs ]  [ Audio ]  [ Controls ]  [ Video ]'):
            self.assertIn(text, keymaps_doc)


if __name__ == '__main__':
    unittest.main()
