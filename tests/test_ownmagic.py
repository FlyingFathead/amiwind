# SPDX-License-Identifier: GPL-3.0-only
"""dbg interact ... magic (DBG-INTERACT-FIND-LADDER-75): the player's own magic used by a debug run for him. The rules and
the engine's half natively (tests/aga_ownmagic_test.c: what each policy lets a run use, the reserve, the order, the casts
that fail, a potion drunk, everything put back, on a stand-in of the game around it); here the engine's wiring: the frame
hook, the game's own windows and keys only, nothing given or written, the reader of an item's enchantment, the build's
lists. The words of the command and the ladder's rung: tests/test_goto_interact.py and tests/test_find_ladder.py. Fails on
an engine without it."""
import os
import re
import shutil
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def bare(name):
    return re.sub(r'/\*.*?\*/', '', code(name), flags=re.S)


def function(text, head):
    start = text.index(head)
    return text[start:text.index('\n}', start) + 2]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Native(unittest.TestCase):
    def test_the_rules_and_the_use(self):
        native.NativeSourceTests().compile_run(
            'aga_ownmagic_test.c', [SRC / 'aw_ownmagic_rules.c', SRC / 'aw_ownmagic.c'], cflags=UBSAN)


class Wiring(unittest.TestCase):
    def test_its_frame_is_the_executor_s_beside_autoheal_s(self):
        exec_c = bare('aw_exec.c')
        frame = function(exec_c, 'void AW_ExecFrame(')
        hook = 'if(aw_ownmagic_frame)aw_ownmagic_frame();'
        self.assertEqual(frame.count(hook), 1)
        self.assertLess(frame.index('if(aw_fight_frame)aw_fight_frame();'), frame.index(hook))
        self.assertLess(frame.index(hook), frame.index('if(!active)return;'))   # with no batch running too
        self.assertIn('\nvoid (*aw_ownmagic_frame)(void);', exec_c)

    def test_only_the_game_s_own_ways_use_it(self):
        text = bare('aw_ownmagic.c')
        # the windows' keys, the stance's key and the attack key: no effect, count, charge or magicka is written, no
        # console word gives or teleports
        for name in ('AW_EffectsAdd', 'AW_EffectsApply', 'AW_StateSet', 'AW_StateAdd', 'AW_MagicSetCharge', 'aw_give',
                     'aw_teleport', 'aw_tp', 'aw_character.current[1]=', 'aw_character.current[1]-=', 'v.origin',
                     'v.health='):
            self.assertNotIn(name, text)
        commands = re.findall(r'Cbuf_AddText\(([^)]*)\)', text)
        self.assertEqual(sorted(commands), ['"+attack\\n"', '"-attack\\n"', 'line'])
        self.assertIn('Q_snprintf(line,sizeof(line),"aw_magic select \\"%s\\"\\n",om.prev_item);Cbuf_AddText(line);', text)
        self.assertEqual(text.count('AW_WinKeysRun('), 2)   # one selects, one drinks
        # the move commands of the player are never touched
        for name in ('usercmd_t', 'cl.viewangles', '"+forward', '"+jump'):
            self.assertNotIn(name, text)

    def test_the_reader_is_the_cast_s_own(self):
        reader = function(bare('aw_cast.c'), 'int AW_CastItemEffects(const aw_inventory_item_t *it,aw_spell_effect_t *e,int '
                                             'max,int *cost){')
        self.assertIn('item_magic(it,&mg)', reader)
        self.assertIn('AW_CastItemCost(mg.cost,AW_ActorStat(p,AWA_SKILL+ENCHANT_SKILL))', reader)
        # declared where it is used, not in a header the world's stage keys read
        for name in ('aw_cast.h', 'aw_inventory.h', 'aw_actorstate.h', 'aw_effects.h'):
            self.assertNotIn('AW_CastItemEffects', code(name))

    def test_the_header_is_no_stage_s_key(self):
        for name in ('quakedef.h', 'host.c', 'aw_combat.h', 'aw_inventory.h', 'aw_scene.c'):
            self.assertNotIn('ownmagic', code(name))

    def test_the_build_and_the_release_list_it(self):
        makefile = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='latin-1')
        self.assertIn('aw_landing_rules.c aw_landing.c aw_ownmagic_rules.c aw_ownmagic.c', makefile)
        files = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        for name in ('engine/aga/src/aw_ownmagic.c', 'engine/aga/src/aw_ownmagic.h', 'engine/aga/src/aw_ownmagic_rules.c',
                     'tests/aga_ownmagic_test.c', 'tests/test_ownmagic.py'):
            self.assertEqual(files.count('"%s"' % name), 1, name)


if __name__ == '__main__':
    unittest.main()
