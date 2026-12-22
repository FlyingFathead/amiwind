# SPDX-License-Identifier: GPL-2.0-or-later
"""MAGIC-ACTIVE-EFFECTS-CAP-32-75: 64 active effects on the player and 96 in all. The pool was 32 and 64, while the
original and OpenMW keep a list that grows: the last fight's items and potions alone make 38, and past 32 neither a
potion nor a hostile effect that lasts did anything.

tests/aga_effect_pool_test.c runs the real engine/aga/src/aw_effects.c: the 38 at once, a full pool, the saved game (96
entries, an older save, a block of one too many, in all or for one share) and random steps against a look at every entry;
tests/aga_effect_block_test.c the load's own lines on that block."""
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
import test_aga_native_source as native  # noqa: E402

SRC = Path(native.SOURCE) / 'src'
CHECKS = ['-Wall', '-Werror', '-Wno-unused-function', '-fsanitize=address,undefined', '-fno-sanitize-recover=all']


def read(name):
    return (SRC / name).read_text(encoding='latin-1')


def number(text, name):
    found = re.findall(r'(?m)^#define %s (\d+)\b' % name, text)
    assert len(found) == 1, (name, found)
    return int(found[0])


class EffectPool(unittest.TestCase):
    def test_the_last_fight_a_full_pool_and_the_saves(self):
        native.NativeSourceTests.compile_run(self, 'aga_effect_pool_test.c', [SRC / 'aw_effects.c'], cflags=CHECKS)

    def test_every_answer_is_the_one_a_look_at_every_entry_gives(self):
        native.NativeSourceTests.compile_run(self, 'aga_effect_pool_test.c', [], defines=['POOL_INSIDE'], cflags=CHECKS)

    def test_effects_that_are_not_taken_leave_the_blocks_after_them(self):
        host = read('aw_mwhost.c')
        start = host.index('if(rest+6<=tail && !memcmp(p+rest,"AWEF",4)){')
        lines = host[start:host.index('if(rest+6<=tail && !memcmp(p+rest,"AWSL",4)){', start)]
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'effects_block.inc').write_text(lines, encoding='latin-1')
            native.NativeSourceTests.compile_run(self, 'aga_effect_block_test.c', [SRC / 'aw_effects.c'],
                                                 cflags=[*CHECKS, '-I' + tmp])

    def test_dbg_effects_counts_both_shares_and_what_was_refused(self):
        rows = read('aw_fxrow.c')
        self.assertIn('"Effect places: %d of %d on you, %d of %d on the others; refused for want of a place since the '
                      'start: %lu', rows)
        self.assertIn('i,AW_EFFECTS_PLAYER,AW_EffectsCount()-i,AW_EFFECTS_MAX-AW_EFFECTS_PLAYER,AW_EffectsRefused());', rows)

    def test_every_copy_of_the_players_list_holds_it_whole(self):
        player = number(read('aw_effects.h'), 'AW_EFFECTS_PLAYER')
        self.assertEqual(player, 64)
        self.assertEqual(number(read('aw_effects.h'), 'AW_EFFECTS_MAX'), 96)
        # what the goto and interact commands see (aw_interact.h includes no engine header)
        self.assertEqual(number(read('aw_interact.h'), 'AW_IX_FX'), player)
        # the icons under the view: the pool's and the always-active spells'
        self.assertGreaterEqual(number(read('aw_fxrow.h'), 'AW_FX_ENTRIES'), player + number(read('aw_fxrow.c'), 'PASSIVE'))
        # and the engine build stops when one of them is changed alone
        self.assertIn('#if AW_IX_FX!=AW_EFFECTS_PLAYER', read('aw_interact.c'))
        self.assertIn('#if AW_FX_ENTRIES<AW_EFFECTS_PLAYER+PASSIVE', read('aw_fxrow.c'))
        # a list of effects is as long as its owner can have: the player's whole share, or the others' (an actor's own)
        lists = {}
        for path in sorted(SRC.glob('*.c')):
            for names in re.findall(r'(?m)\baw_effect_info_t ([^;()]*\[[^;()]*);', path.read_text(encoding='latin-1')):
                for size in re.findall(r'\[([^\]]+)\]', names):
                    lists.setdefault(size, set()).add(path.name)
        self.assertEqual(sorted(lists), ['AW_EFFECTS_MAX-AW_EFFECTS_PLAYER', 'AW_EFFECTS_PLAYER', 'AW_IX_FX'], lists)
        self.assertEqual(lists['AW_EFFECTS_MAX-AW_EFFECTS_PLAYER'], {'aw_combat.c'})

    def test_the_passes_end_at_the_last_entry_in_use_by_a_switch_read_once_a_frame(self):
        effects, host = read('aw_effects.c'), read('aw_mwhost.c')
        self.assertIn('static cvar_t aw_fx_bound={"aw_fx_bound","1",true};', host)
        self.assertIn('Cvar_RegisterVariable(&aw_fx_bound);', host)
        self.assertEqual(host.count('AW_EffectsBounded('), 2)   # its declaration and the one call
        self.assertIn('    AW_EffectsBounded(aw_fx_bound.value>0);\n    if(AW_EffectsCount()){', host)
        # the one pass over all the places left looks for a free one; every entry is taken through free_slot or a load
        self.assertEqual(re.findall(r'for\([^;]*;[^;]*AW_EFFECTS_MAX[^;]*;', effects), ['for(i=0;i<AW_EFFECTS_MAX && fx[i].used;'])
        self.assertEqual(len(re.findall(r'[>.]used=1;', effects)), 5)
        self.assertEqual(len(re.findall(r'\(i=free_slot\([^=]*\)\)<0', effects)), 4)
        rows = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8').splitlines()
        self.assertEqual(len([r for r in rows if r.startswith('UI / CONSOLE|effects bound|aw_fx_bound|')]), 1)

    def test_what_runs_each_frame_takes_the_pool_in_one_pass(self):
        host = read('aw_mwhost.c')
        body = host[host.index('static void summons_tick(void){'):]
        body = body[:body.index('\n}\n')]
        self.assertIn('for(k=0;AW_EffectsNext(&k,&fx);){', body)
        self.assertNotIn('AW_EffectsAt(', host)


if __name__ == '__main__':
    unittest.main()
