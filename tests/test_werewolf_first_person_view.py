# SPDX-License-Identifier: GPL-3.0-only
"""The werewolf's first-person view (WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69, v0.0.74): its field of view, the overlay over
the view, its eye height and the HUD's hand-to-hand picture, as the original shows them (OpenMW 0.51, read for the rules
only: mwworld/player.cpp 469-482, mwgui/hud.cpp 447-451, mwgui/windowmanagerimp.cpp 483-488 and 2380-2387,
mwrender/camera.cpp 87-99 and 361-367, mwrender/renderingmanager.cpp 1205).

Natively: the rules (engine/aga/src/aw_were_view.c, tests/aga_were_view_test.c) and the HUD box without the werewolf's
row (tests/aga_hud_icons_test.c built with -DAW_TEST_NO_WERE_ROW; with the row it runs in test_aga_native_source.py).
The builder (tools/werewolf_view.py, prepare_combat.py, prepare_icons.py) on synthetic data only; no picture of the game
is used or stored. The engine's wiring (screen.c, aw_view.c, aw_icons.c) and dbg werewolf's lines by their text."""
import io
import os
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine/aga/src'
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(1, str(ROOT / 'tools'))
sys.path.insert(2, str(Path(__file__).resolve().parent))

import werewolf_view  # noqa: E402

SANITIZE = ['-Wall', '-Werror=implicit-function-declaration', '-fsanitize=address,undefined', '-fno-sanitize-recover=all']


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


def body(text, head):
    """The function that starts at HEAD, to its closing brace at the start of a line."""
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


def picture(size, pixel):
    """A synthetic RGBA picture: PIXEL(x, y) -> (r, g, b, a), as PNG bytes."""
    from PIL import Image
    image = Image.new('RGBA', size)
    image.putdata([pixel(x, y) for y in range(size[1]) for x in range(size[0])])
    out = io.BytesIO()
    image.save(out, 'PNG')
    return out.getvalue()


def vignette(x, y, size=128):
    """Dark at the edges, clear in the middle, as the original's overlay is shaped (its colour 23 12 12)."""
    d = max(abs(x - (size - 1) / 2), abs(y - (size - 1) / 2)) / (size / 2)
    return (23, 12, 12, int(round(12 + 218 * d ** 2)))


class Files:
    """A stand-in for the game data reader."""
    def __init__(self, files):
        self.files = dict(files)

    def read(self, name):
        if name not in self.files:
            raise KeyError(name)
        return self.files[name]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class NativeRules(unittest.TestCase):
    def test_the_view_rules_and_the_overlay_drawing(self):
        import test_aga_native_source as native
        native.NativeSourceTests.compile_run(self, 'aga_were_view_test.c', [SRC / 'aw_were_view.c'], cflags=SANITIZE)

    def test_hud_box_without_the_werewolf_row_shows_the_own_hand(self):
        import test_aga_native_source as native
        native.NativeSourceTests.compile_run(self, 'aga_hud_icons_test.c', [SRC / 'aw_icons.c'],
                                             defines=['AW_TEST_NO_WERE_ROW'], cflags=SANITIZE)


class Builder(unittest.TestCase):
    def test_fov_from_morrowind_ini_and_the_shipped_value(self):
        self.assertEqual(werewolf_view.fov_setting(text='[General]\r\nWerewolf FOV=100\r\n'), (100.0, None))
        self.assertEqual(werewolf_view.fov_setting(text='[General]\nWerewolf FOV = 85\n[Other]\nWerewolf FOV=5\n'),
                         (85.0, None))
        self.assertEqual(werewolf_view.fov_setting(text='[General]\nWerewolf FOV=0\n'), (0.0, None))   # no change
        for text in ('[Water]\nWerewolf FOV=90\n', '[General]\n;Werewolf FOV=90\n', '[General]\nWerewolf FOV=wide\n',
                     '[General]\nWerewolf FOV=400\n'):
            value, note = werewolf_view.fov_setting(text=text)
            self.assertEqual(value, 100.0)
            self.assertTrue(note)
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / 'Data Files'
            data.mkdir()
            self.assertEqual(werewolf_view.fov_setting(data), (100.0, 'no Morrowind.ini'))
            (Path(tmp) / 'Morrowind.ini').write_bytes(b'[General]\r\nWerewolf FOV=110\r\n')
            self.assertEqual(werewolf_view.fov_setting(data), (110.0, None))

    def test_combat_lines_without_the_werewolf_skeleton_carry_the_fov_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'Morrowind.ini').write_bytes(b'[General]\r\nWerewolf FOV=100\r\n')
            lines, report = werewolf_view.combat_lines(tmp, Files({}))
        self.assertEqual(lines, ['werewolf General_Werewolf_FOV 100'])
        self.assertIn('absent', report['eye'])
        self.assertEqual(report['fov'], 100.0)

    def test_eye_ratio_is_the_werewolf_camera_over_the_players(self):
        class Skeleton:
            def __init__(self, assets, path):
                if path not in assets.files:
                    raise KeyError(path)
                self.z, self.events, self.nodes = assets.files[path], {'idle: start': 2.0}, {'camera'}

            def pose(self, time):
                import numpy as np
                matrix = np.eye(4)
                matrix[3, 2] = self.z + (time - 2.0) * 100   # another frame would give another height
                return lambda name: matrix
        import npc_geometry
        saved = npc_geometry.Skeleton
        npc_geometry.Skeleton = Skeleton
        try:
            ratio, report = werewolf_view.eye_ratio(Files({werewolf_view.PLAYER_1ST: 124.7052,
                                                           werewolf_view.WEREWOLF_1ST: 114.5775}))
            none, missing = werewolf_view.eye_ratio(Files({werewolf_view.PLAYER_1ST: 124.7052}))
        finally:
            npc_geometry.Skeleton = saved
        self.assertEqual(ratio, round(114.5775 / 124.7052, 6))
        self.assertEqual(report['werewolf_time'], 2.0)
        self.assertIsNone(none)
        self.assertIn('absent', missing)

    def test_overlay_file_is_the_pictures_opacity_as_light_table_rows(self):
        data, report = werewolf_view.overlay_bytes(picture((128, 128), vignette))
        self.assertEqual(data[:4], b'AWO1')
        width, height = struct.unpack_from('<HH', data, 4)
        self.assertEqual((width, height), (64, 64))
        self.assertEqual(len(data), 12 + 64 * 64)
        self.assertEqual(list(data[8:11]), [23, 12, 12])
        levels = data[12:]
        self.assertTrue(all(level < 64 for level in levels))
        centre, corner = levels[32 * 64 + 32], levels[0]
        self.assertLessEqual(centre, 4)               # alpha about 12: row 3, 1 - 3/63 of the light
        self.assertGreaterEqual(corner, 54)           # alpha about 230: the light table's darkest row
        self.assertEqual(report['bytes'], 4108)
        # a picture smaller than 64 keeps its own size
        data, _ = werewolf_view.overlay_bytes(picture((16, 8), lambda x, y: (0, 0, 0, 255)))
        self.assertEqual(struct.unpack_from('<HH', data, 4), (16, 8))
        self.assertEqual(set(data[12:]), {63})

    def test_overlay_written_only_when_the_game_has_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIn('absent', werewolf_view.write_overlay(Files({}), tmp))
            self.assertFalse((Path(tmp) / werewolf_view.OVERLAY_FILE).exists())
            report = werewolf_view.write_overlay(Files({werewolf_view.OVERLAY_SOURCE: picture((128, 128), vignette)}), tmp)
            self.assertEqual((Path(tmp) / werewolf_view.OVERLAY_FILE).stat().st_size, report['bytes'])

    def test_the_image_step_knows_the_file(self):
        import sky_palette_overlay
        self.assertEqual(sky_palette_overlay.unknown_formats([werewolf_view.OVERLAY_FILE]), [])

    def test_hud_row_and_overlay_through_the_icon_step(self):
        import test_hud_icons as hud
        import prepare_icons
        assets = hud.Assets()
        assets.files[werewolf_view.HAND[1]] = hud.png((32, 32), (122, 96, 55, 255))
        assets.files[werewolf_view.OVERLAY_SOURCE] = picture((64, 64), lambda x, y: vignette(x, y, 64))
        with tempfile.TemporaryDirectory() as tmp:
            report = prepare_icons.prepare(assets, tmp, {}, hud.PALETTE, hud.COLOURS)
            _, rows = hud.table(tmp)
            self.assertEqual(rows[werewolf_view.HAND[0]][0], werewolf_view.HAND[1])
            self.assertEqual(hud.picture(tmp, rows[werewolf_view.HAND[0]][1])[1:3], (18, 18))   # skill:26's size
            self.assertEqual(report['held'], {})
            self.assertTrue((Path(tmp) / werewolf_view.OVERLAY_FILE).is_file())
            self.assertEqual(report['werewolf_overlay']['cells'], [64, 64])
        with tempfile.TemporaryDirectory() as tmp:
            report = prepare_icons.prepare(hud.Assets(), tmp, {}, hud.PALETTE, hud.COLOURS)   # no Bloodmoon
            _, rows = hud.table(tmp)
            self.assertNotIn(werewolf_view.HAND[0], rows)
            self.assertIn('absent', report['werewolf_hand'])
            self.assertIn('absent', report['werewolf_overlay'])
            self.assertEqual(report['held'], {})

    def test_combat_step_writes_the_lines(self):
        text = (ROOT / 'tools/prepare_combat.py').read_text(encoding='utf-8')
        at = text.index('\ndef prepare(data_files, id1')
        end = text.find('\ndef ', at + 1)
        prepare = text[at:end if end > 0 else len(text)]
        self.assertIn('from werewolf_view import combat_lines as werewolf_view_lines', prepare)
        self.assertIn('were_lines, were_view = werewolf_view_lines(data_files, assets)', prepare)
        self.assertIn("'werewolf_view': were_view", prepare)
        self.assertLess(prepare.index('lines += were_lines'),
                        prepare.index("(id1 / 'combat/settings.txt').write_text("))


class EngineWiring(unittest.TestCase):
    def test_the_field_of_view_is_drawn_not_set(self):
        screen = code('screen.c')
        calc = body(screen, 'static void SCR_CalcRefdef (void)')
        self.assertIn('r_refdef.fov_x = SCR_ViewFov ();', calc)
        self.assertNotIn('r_refdef.fov_x = scr_fov.value;', calc)
        self.assertIn('return aw_view_fov ? aw_view_fov (scr_fov.value) : scr_fov.value;', screen)
        update = body(screen, 'void SCR_UpdateScreen (void)')
        self.assertIn('if (oldfov != SCR_ViewFov ())', update)
        # the claws keep their own projection: the arms' test reads the setting, never the werewolf's 100
        self.assertIn('if (scr_fov.value <= 90.0)', code('r_main.c'))
        self.assertNotIn('Cvar_SetValue ("fov"', code('aw_view.c'))
        self.assertNotIn('Cvar_SetValue("fov"', code('aw_view.c'))

    def test_the_overlay_goes_over_the_world_under_the_rest(self):
        update = body(code('screen.c'), 'void SCR_UpdateScreen (void)')
        drawn = update.index('V_RenderView ();')
        overlay = update.index('aw_view_overlay ();')
        self.assertLess(drawn, overlay)
        self.assertLess(overlay, update.index('AW_DemoWindDraw ();'))
        self.assertLess(overlay, update.index('Sbar_Draw ();'))
        self.assertIn('if (aw_view_overlay && !AW_DemoWindActive () && !AW_ModalWorldHidden ())', update)

    def test_the_view_applies_it_in_the_werewolfs_first_person_only(self):
        view = code('aw_view.c')
        first = body(view, 'static int were_first(void) {')
        self.assertIn('if(!aw_move_werewolf)return 0;', first)
        self.assertIn('AW_WereViewFirstPerson(1,owned,AW_Vanished(p),AW_ViewCameraMove()!=AW_VIEW_CAM_NONE || '
                      'AW_PhotoModeActive())', first)
        overlay = body(view, 'static void view_overlay(void) {')
        self.assertIn('if(!first || !were_overlay_cvar.value)return;', overlay)
        self.assertIn('AW_WereViewOverlayOn(first,1,were_overlay_load(),texel,r_framecount,were_view.last_frame)', overlay)
        self.assertIn('AW_WereOverlayDraw(vid.buffer,vid.rowbytes,x,y,w,h,were_view.map,host_colormap)', overlay)
        self.assertIn('return were_view.fov_drawn=AW_WereViewFov(fov,first,were_view.fov);',
                      body(view, 'static float view_fov(float fov) {'))
        frame = body(view, 'void AW_ViewFrame(void) {')
        self.assertLess(frame.index('p=local_player();'), frame.index('were_eye_frame(p);'))
        self.assertLess(frame.index('were_eye_frame(p);'), frame.index('orbit_frame(dt,forced);'))
        init = body(view, 'void AW_ViewInit(void) {')
        self.assertIn('Cvar_RegisterVariable(&were_overlay_cvar);aw_view_fov=view_fov;aw_view_overlay=view_overlay;', init)
        self.assertIn('static cvar_t were_overlay_cvar={"aw_werewolf_overlay","1",true};', view)
        read = body(view, 'static void were_view_read(void) {')
        self.assertIn('"General_Werewolf_FOV"', read)
        self.assertIn('"eye_1st_ratio"', read)
        self.assertIn('were_view.fov=AW_WERE_VIEW_FOV_SHIPPED;', read)

    def test_the_hud_box_in_the_form(self):
        icons = code('aw_icons.c')
        boxes = body(icons, 'static int hud_original_boxes(int y,int boxes) {')
        self.assertIn('if(armed || !aw_move_werewolf || !hud_were_hand(x+1,y+1))hud_icon(SLOT_WEAPON,key,x+1,y+1);', boxes)
        self.assertIn('AW_IconLoad(t,AW_WERE_HUD_KEY)', body(icons, 'static int hud_were_hand(int x,int y) {'))
        self.assertIn('#define AW_WERE_HUD_KEY "hud:werewolf"', code('aw_were_view.h'))
        self.assertEqual(werewolf_view.HAND[0], 'hud:werewolf')

    def test_dbg_werewolf_names_the_field_of_view_the_overlay_the_eye_and_the_box(self):
        view = code('aw_view.c')
        status = body(view, 'void AW_ViewWerewolfStatus(void) {')
        self.assertIn('were_view_status();', status)
        lines = body(view, 'static void were_view_status(void) {')
        for text in ('"  field of view: %g in the werewolf\'s first person (%s), the setting\'s %g otherwise; drawn now with %g "',
                     '"  overlay: %s; aw_werewolf_overlay %g; its picture %s; drawn over %lu frames, %ld pixels the last (%.1f ms)\\n"',
                     '"  eye: own %.2f above the feet, in the form %.2f (%s); the view offset now %.2f above the feet; moved "',
                     '"  HUD hand-to-hand box in the form: %s\\n"'):
            self.assertIn(text, lines)
        rows = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        row = next(line for line in rows.splitlines() if line.startswith('PLAYTESTING|werewolf|'))
        for words in ('field of view', 'overlay', 'eye height', 'hand-to-hand'):
            self.assertIn(words, row)
        page = (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn(row.split('|', 3)[3], page)

    def test_dbg_werewolf_names_the_death_camera_only_when_it_runs(self):
        # with aw_camera death off the dead player stays in first person (begin_death sets AW_VIEW_DEATH only with it
        # on); the view line said "the death camera" for every death until v0.0.74
        status = body(code('aw_view.c'), 'void AW_ViewWerewolfStatus(void) {')
        self.assertIn('death.stage==AW_DEATH_NONE?"":view.mode==AW_VIEW_DEATH?", the death camera":', status)
        self.assertIn('", dead without the death camera"', status)
        self.assertNotIn('death.stage!=AW_DEATH_NONE?", the death camera":""', status)

    def test_the_module_is_built(self):
        self.assertIn(' aw_were_rules.c aw_were_view.c ', (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
