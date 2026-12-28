# SPDX-License-Identifier: GPL-3.0-only
"""The Save game and Load game lists show each slot's title, character, place and time (SAVE-SLOT-TITLES-SHOWN-77).

Before, every row named only its slot ("Quicksave", "Manual 1") and the selected one's facts read "name / map id / L1";
a manual save never asked for a title, so after a save nothing showed what it held. Natively, with the real writer,
reader, codec and menu (tests/aga_save_list_test.c): the rows show the slot and its title or "Empty", the character
and level, the place and the game time; a manual save asks for its title and the list shows it right after the save;
a save of a build before the titles shows the default made from its own head; the list asks the disk for each file's
head only; the Load game list shows the same rows. The rules (tests/aga_save_titles_test.c, aw_savelist_rules.c): the
head of the codec's own bytes, the title in the label and its default, the title field's keys. Here: the list reads
its rows when it opens, never while it draws, from the head only; the title costs no new field, section or feature bit,
so a save loads in the builds before and after; the build, release and docs carry it."""
import os
import shutil
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
CHECKED = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def function(text, head, end='\n}\n'):
    start = text.index(head)
    return text[start:text.index(end, start) + len(end)]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Native(unittest.TestCase):
    def test_lists_show_titles_and_facts_and_a_manual_save_asks_for_its_title(self):
        # fails on 53894f169: the rows read "Quicksave", "Manual 1 (empty)", nothing asks for a title, and opening the
        # list reads every save whole
        sources = [SRC / n for n in ('aw_save.c', 'aw_save_codec.c', 'aw_ledger.c', 'aw_jhist.c', 'aw_questbook.c',
                                     'aw_savemenu.c', 'mathlib.c')]
        if (SRC / 'aw_savelist_rules.c').exists():
            sources.append(SRC / 'aw_savelist_rules.c')
        native.NativeSourceTests().compile_run('aga_save_list_test.c', sources,
                                               cflags=[*CHECKED, '-Wl,--wrap=fread'])

    def test_head_title_and_field_rules(self):
        native.NativeSourceTests().compile_run(
            'aga_save_titles_test.c', [SRC / n for n in ('aw_savelist_rules.c', 'aw_save_codec.c', 'aw_ledger.c',
                                                         'aw_jhist.c', 'mathlib.c')], cflags=CHECKED)


class OneReadAtOpen(unittest.TestCase):
    """The rows are read once, when the list opens or after a save, from each file's first bytes."""

    def test_rows_are_read_at_open_from_the_head_never_while_drawing(self):
        menu = code('aw_savemenu.c')
        refresh = function(menu, 'static void refresh(void)')
        self.assertIn('AW_SaveSlotSummary(', refresh)
        draw = function(menu, 'void AW_SaveMenuDraw(void)')
        for reader in ('AW_SaveSlotSummary(', 'AW_SaveSlotState(', 'AW_SaveDescription(', 'fopen(', 'refresh('):
            self.assertNotIn(reader, draw)
        save = code('aw_save.c')
        head = function(save, 'static int read_head(')
        self.assertIn('fread(buffer,1,AW_SAVE_HEAD_BYTES,f)', head)
        self.assertNotIn('fseek', head)   # no seek (CHIM-SEYDA-BALMORA-LOAD-HANG-43)
        summary = function(save, 'int AW_SaveSlotSummary(')
        self.assertNotIn('read_whole', summary)
        self.assertNotIn('AW_SaveDecode', summary)

    def test_the_title_is_the_label_and_the_lines_name_the_slot(self):
        save = code('aw_save.c')
        write = function(save, 'int AW_SaveWrite(int slot)')
        # the file's label is the title; the console lines and the last-save line keep the slot's name, which the
        # quest ladder and dbg save status read ("Saved Quicksave (...)")
        self.assertIn('strcpy(name,label);\n    if(write_title[0])strcpy(label,write_title);', write)
        self.assertIn('Con_Printf("Saved %s (%ld bytes, generation %lu).\\n",name,', write)
        titled = function(save, 'int AW_SaveWriteTitled(')
        self.assertIn('slot<AW_SAVE_MANUAL_FIRST || slot>AW_SAVE_MANUAL_LAST', titled)
        # no new field, section or feature bit: a title fits the label (29 characters and its end), so a titled save
        # loads in an older build, and an older save here
        header = (SRC / 'aw_savelist.h').read_text(encoding='latin-1')
        self.assertIn('#define AW_SAVE_TITLE_MAX 29', header)
        self.assertNotIn('AWS5', code('aw_save_codec.c'))

    def test_build_release_and_docs_carry_it(self):
        makefile = (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8')
        self.assertRegex(makefile, r'\baw_savecmd\.c aw_savelist_rules\.c\b')
        listed = set((ROOT / 'tools/release-files.json').read_text(encoding='utf-8').split('"'))
        for path in ('engine/aga/src/aw_savelist.h', 'engine/aga/src/aw_savelist_rules.c', 'tests/aga_save_list_test.c',
                     'tests/aga_save_titles_test.c', 'tests/test_save_titles.py'):
            self.assertIn(path, listed)
        docs = (ROOT / 'docs/SAVEGAME_PLAN.md').read_text(encoding='utf-8')
        self.assertIn("## The save list and a manual save's title (v0.0.77)", docs)
        menu = code('aw_savemenu.c')
        self.assertIn('"Type a title  Enter: save  Esc: back"', menu)
        # the player's key reference says how the list and the title field work
        keys = (ROOT / 'docs/KEYMAPS.md').read_text(encoding='utf-8')
        self.assertIn('Enter on a manual slot opens a title field', keys)


if __name__ == '__main__':
    unittest.main()
