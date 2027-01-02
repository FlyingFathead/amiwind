# SPDX-License-Identifier: GPL-3.0-only
"""The loot window's stacks and a body's Dispose of Corpse (engine/aga/src/aw_cstrip.c, docs/INVENTORY.md "The container
strip").

LOOT-STACK-TAKEN-ONE-BY-ONE-76: a stack taken from a container or a body, or put into it, asks how many first, as the
original's count dialog does (OpenMW 0.51 apps/openmw/mwgui/container.cpp onItemSelected 86-109 and
inventorywindow.cpp 337-349: a stack opens the count dialog with the game's sTake over the thing's name; Ctrl takes one,
Shift the whole stack without it; countdialog.cpp openCountDialog: the slider at the whole stack). The box is the world
UI's count box (aw_worldui.c), shown over the strip. Before: Enter and a click moved one thing, always.

CORPSE-DISPOSE-MISSING-65: a dead actor's loot window offers Dispose of Corpse (container.cpp
onDisposeCorpseButtonClicked 280-342: everything taken as Take All takes it, then the body deleted; a Persistent body has
no button, sDisposeCorpseFail). The actors' list keeps a disposed actor dead and its body gone across maps, saves and
loads (tests/aga_actors_test.c dispose, run by tests/test_aw_actors_native.py). Before: no button and no key.

Natively: tests/aga_container_strip_open_test.c (the real strip, item table and world change list; the count box and a
body's record as fakes) and tests/aga_worldui_test.c count_box_over (the real box)."""
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]

import test_aga_native_source as native  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
ASAN = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']
STRIP_SOURCES = ('aw_inventory.c', 'aw_cstrip.c', 'aw_cstrip_rules.c', 'aw_state.c', 'aw_ledger.c', 'aw_ledger_drops.c',
                 'mathlib.c', 'aw_msgbox_rules.c', 'aw_layout.c')
WORLDUI_SOURCES = ('aw_worldui.c', 'aw_mapfog.c', 'aw_mapmarks.c', 'aw_listbox_rules.c', 'aw_msgbox_rules.c',
                   'aw_questbook.c', 'aw_jhist.c', 'aw_ledger.c', 'aw_textdef.c', 'aw_inventory.c', 'aw_state.c',
                   'aw_save_codec.c', 'mathlib.c')


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


def body(text, start):
    i = text.index(start)
    return text[i:text.index('\n}', i) + 2]


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class LootWindowNativeTests(unittest.TestCase):
    def strip(self, part):
        native.NativeSourceTests().compile_run('aga_container_strip_open_test.c',
                                               [Path(native.SOURCE) / 'src' / n for n in STRIP_SOURCES],
                                               cflags=ASAN, arguments=[part])

    def test_a_stack_asks_how_many_both_ways(self):
        # Enter or a click on the selected cell over a stack opens the count box (sTake over the name, 1 to the stack);
        # OK with N moves N (theft of N from an owned basket, none for a put); Cancel nothing; one thing at once; a
        # bound thing refused before any box; Ctrl one and Shift the stack without the box; the strip's close closes it
        self.strip('stack')

    def test_dispose_of_corpse_takes_all_then_the_body_goes(self):
        # the button at the name rows' right end and the key named in the key line; a click or the key: Take All, the
        # window closed, the body disposed of; a body that must stay: no button, the game's refusal; the host refusing,
        # a take the player cannot carry, a chest and a build without the hook
        self.strip('dispose')

    def test_long_names_clear_the_second_name_and_the_buttons(self):
        # the title and the Inventory side's name for a container, a body and a share, on 320 x 200 and 320 x 256 in both
        # console fonts, with the longest names of the game and names of 1 to 48 of the widest letter: nothing over
        # anything else, a click on each name its own side, a short name where it always was (LOOT-WINDOW-LAYOUT-60)
        self.strip('names')

    def test_the_world_ui_count_box_over_the_strip(self):
        native.NativeSourceTests().compile_run(
            'aga_worldui_test.c', [Path(native.SOURCE) / 'src' / n for n in WORLDUI_SOURCES],
            defines=['AW_INVENTORY_RULES_ONLY', 'AW_TEXTDEF_HOST_TEST'],
            cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'], argument_sets=[('count_box_over',)])


class LootWindowWiringTests(unittest.TestCase):
    def test_the_script_host_gives_the_strip_its_dispose(self):
        # aw_mwhost.c: a body may go when its actor is dead and its record not Persistent; the going frees an actor
        # through the actors' list (dead and cleared for good) and detaches its script, a body placed dead is deleted
        # as SetDelete deletes (object_set_deleted)
        host = code('aw_mwhost.c')
        self.assertIn('aw_cstrip_share.disposable=share_disposable;aw_cstrip_share.dispose=share_dispose;', host)
        may = body(host, 'static int share_disposable(unsigned reference){')
        self.assertIn('AW_ActorIsDead(e) && !(AW_PlacedRefFlags(reference)&AW_REFS_PERSISTENT)', may)
        go = body(host, 'static int share_dispose(unsigned reference){')
        self.assertIn('if(AW_PlacedRefFlags(reference)&AW_REFS_PERSISTENT){corpses_kept++;return -1;}', go)
        self.assertIn('if((gone=AW_ActorsDispose(e))!=1){corpses_kept+=gone<0;return gone;}', go)
        self.assertIn('AW_MwvmDetach(reference);', go)
        self.assertIn('}else object_set_deleted(reference,1);', go)
        self.assertLess(go.index('AW_ActorsDispose(e)'), go.index('AW_MwvmDetach(reference);'))

    def test_the_game_words_are_read_in_one_pass(self):
        # the count box's sTake and Dispose of Corpse's words (tools/prepare_levelup.py TEXTS), one read of the file
        strip = code('aw_cstrip.c')
        words = body(strip, 'static void strip_words(void){')
        self.assertIn('AW_LevelupGameRead(keys,3,text[0],(int)sizeof(text[0]),NULL,0,NULL,NULL)', words)
        self.assertNotIn('AW_LevelupGameText', words)
        import prepare_levelup
        for key in ('sTake', 'sDisposeofCorpse', 'sDisposeCorpseFail'):
            self.assertIn(key, prepare_levelup.TEXTS)

    def test_the_count_box_is_the_world_uis_own(self):
        # one count box: the strip opens the world UI's (aw_statswin.h), never a box of its own
        strip = code('aw_cstrip.c')
        self.assertIn('AW_WorldUICountBoxOver(strip->take_word,', body(strip, 'static void strip_stack(void){'))
        self.assertNotIn('count_box', strip)
        ui = code('aw_worldui.c')
        over = body(ui, 'int AW_WorldUICountBoxOver(const char *label,const char *item,int max,void (*ok)(int count)){')
        self.assertIn('count_box_open(item,max,ok);', over)
        self.assertIn('count_box.count=max;count_over=1;', over)


if __name__ == '__main__':
    unittest.main()
