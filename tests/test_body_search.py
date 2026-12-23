# SPDX-License-Identifier: GPL-3.0-only
"""BODY-SEARCH-NOT-ACTOR-RECORD-70: a body's search shows what the person or creature carried at its death, the one
store of its things: its actor record (docs/ACTOR_STATE.md "A body's things"). Before, the search read the body's
game-data list from the area tables with the world change list's deltas, a second copy that never saw what a script, a
conversation or Companion Share gave the person or took from it.

The original's rule as OpenMW 0.51 keeps it (read, not copied): a dead actor's inventory is its live inventory store
(apps/openmw/mwclass/npc.cpp 846-855 and creature.cpp 462 getContainerStore, filled once from the record's list,
npc.cpp 383-389), the store the scripts' AddItem and RemoveItem change (apps/openmw/mwscript/containerextensions.cpp
158, 271-283) and the container window shows for a dead actor (apps/openmw/mwgui/container.cpp 163-175, activate's
ActionOpen in npc.cpp 814-823); the barter gold is a pool apart from it (npc.cpp 376, creature.cpp 166).

Natively: tests/aga_body_search_test.c plays the real search, strip, item table, world change list and actor record on
this module's actor table (tests/test_actorstate.py's game data set); the record's view of a body and the move of an
old save's body changes onto it run in tests/test_actorstate.py. Here also the source contracts of the wiring."""
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]

import test_aga_native_source as native  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
ASAN = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


def body(text, start):
    i = text.index(start)
    return text[i:text.index('\n}', i) + 2]


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class BodySearchNativeTests(unittest.TestCase):
    def test_the_body_holds_what_its_record_holds(self):
        import test_actorstate as base
        prog, raw, _sizes = base.build()
        t = prog.actors
        with tempfile.TemporaryDirectory() as tmp:
            awm = Path(tmp) / 'a.awm'
            awm.write_bytes(raw)
            sources = [Path(native.SOURCE) / 'src' / n for n in
                       ('aw_corpse.c', 'aw_inventory.c', 'aw_cstrip.c', 'aw_cstrip_rules.c', 'aw_state.c', 'aw_ledger.c',
                        'aw_ledger_drops.c', 'mathlib.c', 'aw_msgbox_rules.c', 'aw_layout.c', 'aw_actorstate.c')]
            native.NativeSourceTests().compile_run(
                'aga_body_search_test.c', sources, cflags=ASAN,
                arguments=[str(awm), str(t.item_index['test_sword']), str(t.item_index['test_ring']),
                           str(t.item_index['test_cuirass'])])


class BodySearchWiringTests(unittest.TestCase):
    def test_the_search_opens_the_body_not_a_container(self):
        corpse = code('aw_corpse.c')
        use = body(corpse, 'static int corpse_use(void){')
        self.assertIn('return aw_body_open(reference,e->v.netname?pr_strings+e->v.netname:"");', use)
        self.assertNotIn('aw_container_open', use)
        self.assertIn('if(aw_body_open && reference)aw_body_open(reference,', body(corpse, 'int AW_CorpseActivate('))
        self.assertIn('int (*aw_body_open)(unsigned reference,const char *name);', code('aw_inventory.c'))
        self.assertIn('aw_body_open=body_open;', body(code('aw_cstrip.c'), 'void AW_CStripInit(void){'))

    def test_the_strip_reads_and_moves_the_record_for_a_body(self):
        strip = code('aw_cstrip.c')
        opened = body(strip, 'static int body_open(unsigned reference,const char *name){')
        # the record's side when the script host has the actor's record; else its game data (no record to differ); a
        # body either way (CORPSE-DISPOSE-MISSING-65: its window offers Dispose of Corpse)
        self.assertIn('return strip_open_as(reference,name,0,(body_record(reference)?STRIP_BODY:STRIP_CONTAINER)|STRIP_CORPSE);',
                      opened)
        fill = body(strip, 'static void strip_fill(void){')
        self.assertIn('if(strip->share || strip->body)n=share_contents(items,AW_CONTAINER_ITEMS);', fill)
        act = body(strip, 'static void strip_act(int how){')
        self.assertEqual(act.count('on_record()?share_move('), 3)
        # a body holds no container data and is never theft
        self.assertIn('if(side==STRIP_CONTAINER)AW_ContainerHold(reference);',
                      body(strip, 'static int strip_open_as(unsigned reference,const char *name,int owned,int side){'))

    def test_the_host_moves_an_old_saves_body_changes_onto_the_record(self):
        host = code('aw_mwhost.c')
        items = body(host, 'static int share_items(unsigned reference,aw_cstrip_entry_t *out,int max){')
        self.assertIn('if(share_dead(reference))body_merge(a,reference);', items)
        merge = body(host, 'static void body_merge(aw_actor_t *a,uint32_t reference){')
        self.assertIn('m=AW_LedgerContentOf(&aw_ledger,reference,&first)', merge)
        self.assertIn('AW_ActorBodyMerge(a,reference,c,n,rolled);', merge)
        self.assertIn('AW_LedgerContentDrop(&aw_ledger,reference);', merge)
        self.assertLess(merge.index('AW_ActorBodyMerge('), merge.index('AW_LedgerContentDrop('))
        # the profit is a living companion's: a body's take or put never changes it (no share window on the dead)
        move = body(host, 'static int share_move(unsigned reference,const char *id,int count,int put,const char **why){')
        self.assertIn('if(share_here(reference) && share_local(reference,SHARE_PROFIT,&profit))', move)


if __name__ == '__main__':
    unittest.main()
