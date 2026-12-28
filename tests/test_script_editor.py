# SPDX-License-Identifier: GPL-3.0-only
"""Exercise the game editor through the panel and screen interfaces."""
import os
import shutil
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'


@unittest.skipUnless(os.name == 'posix' and shutil.which('cc'), 'Linux engine fixture')
class Editor(unittest.TestCase):
    def test_headless_edit_and_disk_round_trip(self):
        units = ('aw_scripteditor', 'aw_script', 'aw_screen_rules', 'aw_exec', 'aw_exec_rules',
                 'aw_remote', 'aw_scriptmenu_rules', 'common')
        native.NativeSourceTests().compile_run(
            'aga_scripteditor_test.c', [SRC / (u + '.c') for u in units],
            cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all',
                    '-DAW_EDITOR_FAULT_TESTS',
                    '-Wl,--wrap=write,--wrap=lstat,--wrap=link,--wrap=unlink,--wrap=stat,--wrap=linkat,--wrap=unlinkat,--wrap=fstatat'])

    def test_world_and_debug_hooks(self):
        def read(name):
            return (SRC / name).read_text(encoding='latin-1')
        self.assertIn('AW_ScriptEditorInit();', read('aw_debug.c'))
        self.assertIn('AW_ScriptEditorScreen(&k,px,py)', read('aw_screen.c'))
        self.assertIn('MIX(AW_ScriptEditorMark())', read('aw_screen.c'))
        self.assertIn('aw_editor_freeze ||', read('aw_ui.c'))
        world = read('aw_worldui.c')
        self.assertLess(world.index('if(modal==4 && aw_worldui_panel_text)'), world.index('if(key==K_F10 ||'))
        self.assertIn('aw_worldui_panel_text=0;', world)
        self.assertIn('#define DEBUG_ARGS 20', read('aw_console.c'))
        self.assertNotIn('AW_ExecSubmit(', read('aw_scripteditor.c'))
        self.assertIn('aw_scripteditor.c', (SRC.parent / 'Makefile').read_text())


class AmigaKeys(unittest.TestCase):
    """An Amiga keyboard has no Home, End or Page keys: the editor's own key list, the catalogue row and the
    page name the Amiga moves first, and the Help key is the raw key the engine reads as K_PAUSE."""

    def test_help_key_is_the_amiga_help_key(self):
        keys = (SRC / 'keys.c').read_text(encoding='latin-1')
        # raw 0x58..0x5F of Key_AmigaRaw: F9, F10, keypad ( ) / * =, then Help
        self.assertIn("K_F9, K_F10, '(', ')', '/', '*', '=', K_PAUSE,", keys)
        editor = (SRC / 'aw_scripteditor.c').read_text(encoding='latin-1')
        self.assertIn('if(k==K_PAUSE || k==K_F1){ed->help=1;return 1;}', editor)
        listed = editor[editor.index('keys_help[]={'):editor.index('#define HELP_LINES')]
        rows = [line.strip().rstrip(',};').strip('"') for line in listed.splitlines()[1:]]
        self.assertEqual(rows[0], 'Shift-Left/Right  line start/end')
        for row in rows:
            self.assertLessEqual(len(row), 32, row)   # one row of the 8-pixel font in the window
        for words in ('Shift-Up/Down', 'Ctrl-Up/Down', 'Ctrl-A/Ctrl-E', 'Home End PgUp PgDn', 'Ctrl-N', 'Ctrl-O',
                      'Ctrl-Shift-S', 'Tab/Shift-Tab', 'F2', 'F3', 'F5', 'Esc/F10'):
            self.assertTrue(any(words in row for row in rows), words)

    def test_docs_name_the_amiga_keys_first(self):
        page = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        section = page[page.index('**AmiWind Script Editor**'):page.index('**Taking logs out on floppy**')]
        for words in ('**Shift-Left**', '**Shift-Up**', '**Ctrl-Up**', 'Ctrl-A', '**Help**', '**F1**', 'editor:help',
                      'help=1'):
            self.assertIn(words, section)
        self.assertLess(section.index('Shift-Left'), section.index('Home, End, Page Up'))
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        row = next(line for line in catalogue.splitlines() if line.startswith('PLAYTESTING|script|'))
        for words in ('Shift-arrows', 'Ctrl-Up/Down', 'Help/F1'):
            self.assertIn(words, row)
