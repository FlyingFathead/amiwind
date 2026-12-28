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
        # list reads every save whole. Its round 2 checks fail on 12abde6f53: a slot whose head was not read is
        # "unreadable" or "Empty" and written over unasked; a damaged-only slot's a file is written over; the load
        # question names the newest head while the load takes the save before it, and a save changed after the
        # question loads unasked; a day past the clock's overflows the date; a typed "Quicksave" becomes the default.
        # fopen and malloc are wrapped to fail on cue (a disk error, no memory for a head or an item block), fwrite to
        # cut a write over a watched file short; a float turned into a whole number out of its range stops the run.
        # Fails on 13618b8f63 too: with one file not read and the other's item block refused, the writer opened the
        # slot's only good save for writing. The real item table (aw_state.c) is linked for the save that carries one.
        # Its round 3 checks fail on 7f53e883cc: an item block, name pool or instance allocation refused in a decode
        # read as a damaged file, so the only good save or the newest was written over; with the folder listing failed
        # or the character left out of it, the save list's rows read Empty and Enter wrote over unasked; a file written
        # again between the load's check and its read, or before the yes with the same file and number, loaded
        # unasked. realloc, opendir and readdir are wrapped for those.
        # Its round 4 checks fail on 64fb761051: a load whose look over the character's saves could not read one file
        # whole (its item block refused, or a disk error) kept a generation number below that file's save; the next
        # save into that slot went to the other file under it and read back fine, the slot still loaded the older save
        # and the second save wrote over the first (both sides, and at the very number); a save into another slot was
        # numbered under it too; the writer wrote a missing file beside one it could not read, under that file's number
        # or without knowing it. The load now ends at its spawn here (AW_SaveSpawn), so a save follows it.
        sources = [SRC / n for n in ('aw_save.c', 'aw_save_codec.c', 'aw_ledger.c', 'aw_jhist.c', 'aw_questbook.c',
                                     'aw_savemenu.c', 'aw_state.c', 'mathlib.c')]
        if (SRC / 'aw_savelist_rules.c').exists():
            sources.append(SRC / 'aw_savelist_rules.c')
        native.NativeSourceTests().compile_run('aga_save_list_test.c', sources,
                                               cflags=[*CHECKED, '-fsanitize=float-cast-overflow', '-Wl,--wrap=fread',
                                                       '-Wl,--wrap=fopen', '-Wl,--wrap=malloc', '-Wl,--wrap=fwrite',
                                                       '-Wl,--wrap=realloc', '-Wl,--wrap=opendir',
                                                       '-Wl,--wrap=readdir'])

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

    def test_the_head_keeps_the_clocks_days_and_the_load_reads_one_slot_whole(self):
        # the head's last day is the clock's own (aw_clock.c AW_ClockEnsure takes no other)
        header = (SRC / 'aw_savelist.h').read_text(encoding='latin-1')
        self.assertRegex(code('aw_clock.c'), r'#define MAX_DAYS 365000\b')
        self.assertIn('#define AW_SAVE_HEAD_DAYS_MAX 365000', header)
        # the load list reads the selected slot whole only when it is chosen, never at open or while drawing
        menu = code('aw_savemenu.c')
        self.assertNotIn('AW_SaveSlotCheck(', function(menu, 'static void refresh(void)'))
        self.assertNotIn('AW_SaveSlotCheck(', function(menu, 'void AW_SaveMenuDraw(void)'))
        self.assertIn('AW_SaveSlotCheck(', function(menu, 'static void load_ask(int again)'))
        # the yes loads only the save the question named
        self.assertIn('AW_SaveReadChecked(', function(menu, 'int AW_SaveMenuKey(int key)'))
        self.assertNotIn('AW_SaveRead(', function(menu, 'int AW_SaveMenuKey(int key)'))
        # ... compared on the read that loads, before the generation numbers are set and anything queued
        read = function(code('aw_save.c'), 'int AW_SaveRead(uint32_t profile,int slot)')
        final = read.index('read_file_changes(profile,slot,generation,&candidate,&pending_changes)')
        self.assertLess(final, read.index('not_asked(generation,&candidate,read_bytes,read_sum)'))
        self.assertLess(read.index('not_asked(generation,&candidate,read_bytes,read_sum)'), read.index('AW_SceneMapSize('))
        # round 4: the load's number is the highest of the character's saves, a file not read whole counted by its
        # head (profile_top); when one could not be read at all, the next save reads them again before it is numbered
        self.assertIn('if(!profile_top(profile,&candidate.sequence,&other)){\n        top_unsure=1;', read)
        self.assertLess(read.index('profile_top(profile,&candidate.sequence,&other)'),
                        read.index('return load_decoded(&candidate);'))
        self.assertNotIn('newest_info(profile,i,&other)', read)
        top = function(code('aw_save.c'), 'static int profile_top(uint32_t profile,uint32_t *top,aw_save_t *other)')
        self.assertIn('if(newest_found[g]==READ_DOUBT){', top)
        self.assertIn('head_sequence(profile,i,g,&at)', top)
        # the number of a file not read whole is read without the heap: a shortage of memory never leaves it unknown;
        # round 5: and only from bytes that check whole (the length and the codec's checksum), never the head alone
        head = function(code('aw_save.c'), 'static int head_sequence(uint32_t profile,int slot,int generation,uint32_t *at)')
        self.assertIn('unsigned char b[256];', head)
        self.assertNotIn('alloc(', head)
        self.assertIn('crc=AW_SaveCrcStep(0xffffffffU,b+12,56);', head)
        self.assertIn('whole=!left && fgetc(f)==EOF && (crc^0xffffffffU)==sum;', head)
        self.assertLess(head.index('whole=!left'), head.index('if(whole)*at=sequence;'))
        self.assertIn('static uint32_t crc32(const unsigned char *p,int n)'
                      '{return AW_SaveCrcStep(0xffffffffU,p,n)^0xffffffffU;}', code('aw_save_codec.c'))
        # round 5: the save is refused while the files still cannot all be read, before it is numbered or encoded; its
        # number is worked out apart from the game's, which changes only once the file is opened for writing
        write = function(code('aw_save.c'), 'int AW_SaveWrite(int slot)')
        self.assertIn('if(top_unsure && !profile_top(world.profile,&next,&check)){', write)
        self.assertLess(write.index('if(top_unsure && !profile_top(world.profile,&next,&check)){'),
                        write.index('world.sequence=next;'))
        self.assertLess(write.index('world.sequence=next;'),
                        write.index('if(!(raw=encode_world(label,1,&n))){world.sequence=kept;return 0;}'))
        self.assertLess(write.index('last_written_slot=slot;'), write.index('top_unsure=0;'))
        self.assertNotIn('profile_top(world.profile,&world.sequence', write)
        # the named file's load looks over the character's saves as a slot's load does
        named = function(code('aw_save.c'), 'int AW_SaveReadFile(const char *name)')
        self.assertIn('if(!profile_top(candidate.profile,&candidate.sequence,&other)){\n        top_unsure=1;', named)
        self.assertNotIn('newest_info(', named)
        # the save list writes the running character's slots: never read from the folder listing in save mode
        opened = function(menu, 'int AW_SaveMenuOpen(int loading)')
        self.assertIn('profiles[0]=AW_SaveProfile();', opened)
        self.assertLess(opened.index('profiles[0]=AW_SaveProfile();'), opened.index('AW_SaveProfiles('))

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
