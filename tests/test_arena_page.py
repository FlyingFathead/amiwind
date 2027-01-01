# SPDX-License-Identifier: GPL-3.0-only
"""The Duel page of Extras > Vivec Arena (MULTIPLAYER-ARENA-DUEL-76): the approved picture, version 3.1, as it is.

- the file in the repository is the approved one and is what the builder stages and the source package accepts, by one
  digest; a changed one is refused by both;
- the engine's page (engine/aga/src/aw_arena_page.c) draws the four screens, one a button, byte for byte as the picture's
  own drawing module draws them. The digests below are those of that module's output on this picture; the first is the
  picture's own pixels. A page that draws anything else, moves a pixel or picks another colour fails here;
- the credit of the artwork is where it is promised: beside the file and in the credits page, and never on the screen.

The menu around the page (which key does what, the ways out, the memory and the palette given back) is
tests/aga_menu_test.c check_duel_page, run by tests/test_aga_native_source.py. A map change under the open page is here
(TheMapGoes): the engine's own map commands, cut from the sources, over the real menu and page. So is the recorder's
line, which is never drawn over the picture (NothingOverThePicture)."""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
SRC = ROOT / 'engine/aga/src'
PICTURE = ROOT / 'config/arena-duel.awb'
APPROVED = 'e9f3397f5577761ae49460b4cb700ddc17fa6618235bbbace9d9aa47eaf6d9bd'
SCREENS = ('f5979a5e14c8441745841cd138ebfcadf51c1efafc5c03a9bdde11dee41594b1',    # Host Duel lit: the picture's pixels
           '94abb1fac55f69086e7714830b6eff8a788f7b574839664ff88f2583e7ae572e',    # Join Duel
           '53e12f2a8cce2f4fdce1842007eaa294798181837058551e031be8e120eb05ca',    # Setup
           '2c17bdb8dbf1a91319c868a5d1046309dbfb17981ddd4f65098acb4245aa06ae')    # Back
CREDIT = 'Original artwork by FlyingFathead'


def sha(data):
    return hashlib.sha256(data).hexdigest()


class ThePicture(unittest.TestCase):
    def test_it_is_the_approved_file(self):
        raw = PICTURE.read_bytes()
        self.assertEqual(raw[:8], b'AWB2' + bytes((320 & 255, 320 >> 8, 200, 0)))
        self.assertEqual((len(raw), sha(raw)), (8 + 768 + 320 * 200, APPROVED))
        self.assertEqual(sha(raw[776:]), SCREENS[0])

    def test_builder_and_source_package_pin_it(self):
        import build_aga
        import release
        self.assertEqual(build_aga.ARENA_PICTURE_SHA256, APPROVED)
        self.assertEqual(release.MENU_PICTURE_SHA256, {'config/arena-duel.awb': APPROVED})
        with tempfile.TemporaryDirectory() as tmp:
            root, id1 = Path(tmp), Path(tmp) / 'id1'
            receipt = None
            id1.mkdir()
            receipt = build_aga.stage_debug_catalogues(id1)
            self.assertEqual((id1 / 'arena-duel.awb').read_bytes(), PICTURE.read_bytes())
            self.assertEqual(receipt['arena-duel.awb'], {'bytes': 64776, 'sha256': APPROVED})
            # one colour changed: the build stops before it stages anything
            shutil.copytree(ROOT / 'config', root / 'config')
            changed = bytearray(PICTURE.read_bytes())
            changed[8] ^= 1
            (root / 'config/arena-duel.awb').write_bytes(changed)
            (root / 'out').mkdir()
            with patch.object(build_aga, 'ROOT', root), self.assertRaisesRegex(ValueError, 'Vivec Arena picture'):
                build_aga.stage_debug_catalogues(root / 'out')
            self.assertEqual(list((root / 'out').iterdir()), [])

    def test_the_source_package_refuses_another_file(self):
        from release import inspect_source
        from test_release import fixture
        import json
        raw = PICTURE.read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'repo'
            fixture(root)
            name = 'config/arena-duel.awb'
            (root / 'config').mkdir(exist_ok=True)
            listing = root / 'tools/release-files.json'
            listing.write_text(json.dumps(json.loads(listing.read_text()) + [name]) + '\n')
            (root / name).write_bytes(raw)
            self.assertEqual(inspect_source(root)[name], raw)
            for label, data in (('one pixel changed', raw[:-1] + bytes((raw[-1] ^ 1,))), ('one byte short', raw[:-1]),
                                ('one byte more', raw + b'\0'), ('another magic', b'AWB1' + raw[4:])):
                with self.subTest(label):
                    (root / name).write_bytes(data)
                    with self.assertRaisesRegex(ValueError, 'Invalid menu picture: config/arena-duel.awb'):
                        inspect_source(root)

    def test_the_credit_is_beside_the_file_and_in_the_credits_and_not_on_the_screen(self):
        for name in ('config/arena-duel.md', 'docs/LICENSING_AND_CREDITS.md'):
            text = (ROOT / name).read_text(encoding='utf-8')
            self.assertIn(CREDIT, text, name)
            self.assertIn('fan tribute artwork', text, name)
        beside = (ROOT / 'config/arena-duel.md').read_text(encoding='utf-8')
        self.assertIn(APPROVED, beside)
        self.assertIn('Copyright (c) 2003 by Bitstream, Inc. All Rights Reserved.', beside)
        self.assertIn('Permission is hereby granted, free of charge', beside)
        for name in ('aw_arena_page.c', 'aw_menu.c'):
            self.assertNotIn('Original artwork', (SRC / name).read_text(encoding='utf-8'), name)

    def test_the_page_draws_no_text(self):
        """The picture is the page: the page's code calls nothing that writes a letter, a box or a frame."""
        code = re.sub(r'/\*.*?\*/', '', (SRC / 'aw_arena_page.c').read_text(encoding='utf-8'), flags=re.S)
        self.assertEqual(sorted(set(re.findall(r'\b(AW_UI\w+|Draw_\w+|AW_SmallString\w*)\s*\(', code))),
                         ['AW_UIBlackPalette', 'AW_UICursorColours', 'AW_UICursorMapped', 'AW_UIFill'])


@unittest.skipIf(os.name == 'nt', 'native helper fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'install a host C compiler')
class ThePage(unittest.TestCase):
    def test_the_four_screens_are_the_approved_module_s(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            exe = out / 'page'
            built = subprocess.run(
                ['cc', '-std=gnu89', '-O1', '-Wall', '-Wextra', '-Wno-unused-parameter', '-Wshadow', '-Wmissing-prototypes',
                 '-fsanitize=undefined', '-fno-sanitize-recover=all', '-ffunction-sections', '-Wl,--gc-sections',
                 '-Wl,--wrap=malloc', '-Wl,--wrap=free', '-Wl,--wrap=fclose', '-I' + str(SRC),
                 str(ROOT / 'tests/aga_arena_page_test.c'), str(SRC / 'aw_arena_page.c'), '-o', str(exe)],
                capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            self.assertNotIn('aw_arena_page.c:', built.stderr)      # the page's own file gives no warning
            run = subprocess.run([str(exe), str(PICTURE), str(out)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertEqual(tuple(sha((out / ('screen%d' % i)).read_bytes()) for i in range(4)), SCREENS)
            self.assertEqual((out / 'palette').read_bytes(), PICTURE.read_bytes()[8:776])


def cut(name, start, end):
    """The text of engine file NAME from START up to END, both in it exactly once from there."""
    text = (SRC / name).read_text(encoding='utf-8')
    at = text.index(start)
    return text[at:text.index(end, at)]


def map_commands():
    """The engine's own way to a new map, for tests/aga_arena_map_test.c: every line down to the clearing of the old map."""
    clear = '    Host_ClearMemory ();\n'
    spawn = cut('sv_main.c', 'void SV_SpawnServer (char *server)\n#endif\n{', '    {   /* the player\'s first-person arms')
    assert spawn.count(clear) == 1 and spawn.endswith(clear)
    return '\n'.join((
        cut('screen.c', 'void SCR_BeginLoadingPlaque (void)\n{', '/*\n===============\nSCR_EndLoadingPlaque'),
        cut('screen.c', 'void SCR_EndLoadingPlaque (void)\n{', '//====='),
        cut('aw_pit_game.inc', 'void AW_PitDisconnect(void){', 'static void pit_command(void){'),
        cut('cl_main.c', '#ifdef AW_PIT_LINK\nvoid AW_PitDisconnect(void);', 'void CL_Disconnect_f (void)'),
        cut('sv_main.c', 'char aw_spawn_why[160];', '#ifdef QUAKE2\nvoid SV_SpawnServer'),
        spawn.replace('#endif\n{', '{', 1) + '    spawn_rest(server);(void)i;(void)ent;(void)aw_world_start;(void)aw_world_time;\n'
        '    (void)aw_actors_start;(void)aw_actors_time;(void)aw_load_start;\n}\n',
        cut('host_cmd.c', 'static qboolean Host_JoinArgs (', '/*\n=====================\nHost_Connect_f')))


@unittest.skipIf(os.name == 'nt', 'native helper fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'install a host C compiler')
class TheMapGoes(unittest.TestCase):
    def test_the_picture_goes_before_anything_of_the_next_map_is_allocated(self):
        """changelevel, restart, map and reconnect with the page open, no menu frame drawn on the way: the picture's memory
        is free from the load's first step, the first frame after it is in the game's palette, and a refused map changes
        nothing."""
        import test_aga_native_source as native
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'arena_map_slice.inc').write_text(map_commands(), encoding='utf-8')
            native.NativeSourceTests().compile_run(
                'aga_arena_map_test.c', [SRC / 'aw_menu.c', SRC / 'aw_arena_page.c'], defines=['AW_PIT_LINK=1'],
                cflags=['-I' + tmp, '-fsanitize=undefined', '-fno-sanitize-recover=all'], arguments=[str(PICTURE)])

    def test_every_accepted_load_passes_the_two_places(self):
        """Every engine call that spawns a map comes after the loading screen's begin, which the page's drop opens."""
        plaque = cut('screen.c', 'void SCR_BeginLoadingPlaque (void)\n{', 'scr_disabled_for_loading = false;')
        self.assertLess(plaque.index('AW_MenuArenaLeave(1);'), plaque.index('S_LoadingBegin();'))
        spawn = cut('sv_main.c', 'void SV_SpawnServer (char *server)\n#endif\n{', 'PR_LoadProgs ();')
        self.assertLess(spawn.index('if (!SV_MapNameFits (server))'), spawn.index('SCR_BeginLoadingPlaque();'))
        self.assertLess(spawn.index('SCR_BeginLoadingPlaque();'), spawn.index('Host_ClearMemory ();'))
        disconnect = cut('cl_main.c', 'void CL_Disconnect (void)\n{', 'S_StopAllSounds (true);')
        self.assertIn('AW_PitDisconnect();', disconnect)
        pit = cut('aw_pit_game.inc', 'void AW_PitDisconnect(void){', 'static void pit_command(void){')
        self.assertLess(pit.index('AW_MenuArenaLeave(0);'), pit.index('pit_ask_menu=0;'))


@unittest.skipIf(os.name == 'nt', 'native helper fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'install a host C compiler')
class NothingOverThePicture(unittest.TestCase):
    def test_the_recorders_line_waits_while_the_picture_is_drawn(self):
        """Armed, recording, playing back, with a notice of one and of two lines: the frame with the picture is the picture
        alone, and the line is there in the first frame of everything else."""
        import test_aga_native_source as native
        end = cut('screen.c', '        SCR_DrawConsole ();\n        M_Draw ();\n', '\n    }\n\n    D_DisableBackBufferAccess ();')
        self.assertEqual(end.count('AW_RecorderDraw();'), 1)
        pieces = (cut('aw_recorder.c', 'const char *AW_RecorderSuffix(void)\n{', '/* THE MOUSE IN WINDOWS'),
                  cut('aw_recorder.c', 'static int line_chars(void){', 'void AW_RecorderDraw(void)\n{'),
                  cut('aw_recorder.c', 'void AW_RecorderDraw(void)\n{', '\n}\n') + '\n}\n',
                  'static void frame_end(int over_window){\n' + end + '\n}\n')
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'arena_recorder_slice.inc').write_text('\n'.join(pieces), encoding='utf-8')
            native.NativeSourceTests().compile_run(
                'aga_arena_recorder_test.c', [SRC / 'aw_menu.c', SRC / 'aw_arena_page.c'],
                cflags=['-I' + tmp, '-fsanitize=undefined', '-fno-sanitize-recover=all'], arguments=[str(PICTURE)])


def units_with(header):
    """The engine's C files that include HEADER, themselves or through another file they include."""
    includes = {p.name: set(re.findall(r'^[ \t]*#[ \t]*include[ \t]+"([^"]+)"', p.read_text(encoding='utf-8', errors='replace'),
                                       re.M)) for p in SRC.iterdir() if p.suffix in ('.c', '.h', '.inc')}
    has = {header}
    while True:
        more = {name for name, names in includes.items() if names & has} - has
        if not more:
            return sorted(name for name in has if name.endswith('.c'))
        has |= more


@unittest.skipUnless(shutil.which('make'), 'GNU make not installed')
class TheHeadersInTheMakefile(unittest.TestCase):
    def test_a_changed_header_alone_compiles_every_unit_that_includes_it(self):
        """engine/aga/Makefile names the Arena's three headers for each of them: make itself is asked, with finished objects
        and only the header newer. A unit that includes it and is not named would keep its old object."""
        headers = {'aw_arena_menu.h': {'aw_arena.c', 'aw_arena_page.c', 'aw_menu.c', 'screen.c'},
                   'aw_pit_wire.h': {'aw_arena.c', 'aw_pit_wire.c'}, 'aw_pit_serial.h': {'aw_arena.c', 'aw_pit_serial.c'}}
        including = {header: units_with(header) for header in headers}
        for header, least in headers.items():
            self.assertLessEqual(least, set(including[header]), header)
        units = sorted(set().union(*including.values()))
        self.assertNotIn('sbar.c', units)
        with tempfile.TemporaryDirectory() as tmp:
            choice = Path(tmp) / 'serial-link.choice'
            choice.write_text('in\n', encoding='utf-8')
            for unit in [*units, 'sbar.c']:
                (Path(tmp) / unit).with_suffix('.o').write_bytes(b'')

            def compiled(*changed):
                """The units make would compile with the files CHANGED newer than every object."""
                found = set()
                for unit in [*units, 'sbar.c']:
                    result = subprocess.run(
                        ['make', '-n', *(a for name in changed for a in ('-W', name)), '-o', 'build/version/amiwind_version.h',
                         '-o', str(choice), 'PYTHON=python3', 'OBJDIR=' + tmp, str((Path(tmp) / unit).with_suffix('.o'))],
                        cwd=ROOT / 'engine/aga', capture_output=True, text=True, timeout=120)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    if any(' -c -o ' in line and line.split()[-1] == 'src/' + unit for line in result.stdout.splitlines()):
                        found.add(unit)
                return sorted(found)
            self.assertEqual(compiled(), [])                                 # finished: nothing to do
            self.assertEqual(compiled('src/sbar.c'), ['sbar.c'])             # the question works
            for header, expected in including.items():
                with self.subTest(header=header):
                    self.assertEqual(compiled('src/' + header), expected)
            # the reading of the player's death: of these units only aw_arena.c includes it
            self.assertEqual([u for u in units if u in units_with('aw_actorhealth.h')], ['aw_arena.c'])
            self.assertEqual(compiled('src/aw_actorhealth.h'), ['aw_arena.c'])


if __name__ == '__main__':
    unittest.main()
