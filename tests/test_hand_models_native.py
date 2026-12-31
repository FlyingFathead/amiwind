# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path
import os
import shutil
import unittest
import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine/aga/src'


@unittest.skipIf(os.name=='nt','native fixtures run in Linux Docker')
@unittest.skipUnless(shutil.which('cc'),'requires a C compiler')
class HandModelsNative(unittest.TestCase):
    compile_run=native.NativeSourceTests.compile_run

    def test_race_sex_hand_model_pairs_preserve_frames_and_reset(self):
        self.compile_run('aga_hand_models_test.c',[Path(native.SOURCE)/'src/aw_hand_models.c'],
                         cflags=['-fsanitize=address,undefined','-fno-sanitize-recover=all'])

    def test_legacy_torch_cache_retirement_checks_exact_ownership(self):
        self.compile_run('aga_torch_cache_retirement_test.c',[],
                         cflags=['-fsanitize=address,undefined','-fno-sanitize-recover=all'])

    def test_lockpick_or_probe_held_on_the_arms_weapon_bone(self):
        # PICKPROBE-HELD-MODEL-70: the real aw_hand_models.c draws a lockpick's or probe's own model on the arms from
        # parts' weapon bone at the pickprobe stance (the one-handed one on an older table), never on the baked arms
        self.compile_run('aga_hand_pickprobe_test.c',[Path(native.SOURCE)/'src/aw_hand_models.c',
                                                      Path(native.SOURCE)/'src/mathlib.c'],
                         cflags=['-fsanitize=address,undefined','-fno-sanitize-recover=all'])


class PickProbeWiring(unittest.TestCase):
    """PICKPROBE-HELD-MODEL-70 (v0.0.73): the pieces around the hold: the inventory's hand item hook takes a lockpick or
    probe, the third-person body's stance takes it as the original's PickProbe type, the arms read its stance, and
    `dbg camera` names the item first person drew."""

    def test_the_hand_item_hook_takes_a_lockpick_or_probe(self):
        inventory = (SRC / 'aw_inventory.c').read_text(encoding='utf-8')
        hook = inventory[inventory.index('static int inv_weapon_item('):]
        hook = hook[:hook.index('\n}\n')]
        tool = hook.index('(item.flags&AW_INV_TOOL) && (item.tool_kind==AW_TOOL_PICK || item.tool_kind==AW_TOOL_PROBE)')
        self.assertLess(tool, hook.index('item.category!=AW_INV_WEAPON'))
        self.assertIn('*weapon=AW_HAND_PICKPROBE_ITEM;strcpy(model,item.model);return 1;', hook)
        self.assertIn('#include "aw_hand_models.h"', inventory)
        # the same test as the strike key's tool (aw_security.c tool_in_hand)
        security = ' '.join((SRC / 'aw_security.c').read_text(encoding='utf-8').split())
        self.assertIn('(it->flags&AW_INV_TOOL) && (it->tool_kind==AW_TOOL_PICK || it->tool_kind==AW_TOOL_PROBE)',
                      security)

    def test_third_person_body_takes_the_pickprobe_stance(self):
        view = (SRC / 'aw_view.c').read_text(encoding='utf-8')
        self.assertIn('if(!aw_magic_readied && body_right_tool())in.weapon=AW_PW_PICKPROBE;', view)
        tool = view[view.index('static int body_right_tool(void){'):]
        self.assertIn('right->tool_kind==AW_TOOL_PICK || right->tool_kind==AW_TOOL_PROBE', tool[:tool.index('\n}\n')])
        self.assertIn('const aw_inventory_item_t *right=parts_hand_item(0);', tool)    # the kept row, no disk read
        # the held item in the right hand of the third-person body: any item with a model while drawn (a tool too)
        draws = view[view.index('static void parts_draws(edict_t *p) {'):]
        self.assertIn('if(!kind){if(!drawn || !right)continue;item=right;}', draws[:draws.index('\n}\n')])
        # a pickprobe group without the draw's keys takes the one-handed long blade's, never its whole group
        self.assertIn('!strcmp(o.group,"pickprobe") && strcmp(o.start,"start")', view)

    def test_the_arms_read_the_pickprobe_stance(self):
        view = (SRC / 'aw_view.c').read_text(encoding='utf-8')
        self.assertIn('#define HAND_PART_STANCES 14', view)   # pickprobe (11), the werewolf's sneak (12, 13)
        hands = (SRC / 'aw_hand_models.h').read_text(encoding='utf-8')
        self.assertIn('#define AW_HAND_PICKPROBE_ITEM 64', hands)
        self.assertIn('#define AW_HAND_PICKPROBE_STANCE 11', hands)

    def test_readied_and_put_away_with_the_items_sound(self):
        # sound parity: the original plays a weapon's or tool's up sound as it is drawn and its down sound as it is put
        # away (OpenMW 0.51 character.cpp updateWeaponState); the presses ask the hook (tests/aga_ready_magic_test.c), the
        # hook plays the right hand's ready sound (tests/aga_inventory_ui_test.c) through the inventory's sound player,
        # whose ids the script stage interns
        host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8')
        self.assertIn('aw_hands_item_sound=hands_item_sound;', host)
        hook = host[host.index('static void hands_item_sound(int up){'):]
        hook = hook[:hook.index('\n}\n')]
        # what the hand fights with: a practice loadout's weapon before his own (ARENA-LOADOUT-WEAPON-LOST-78)
        self.assertIn('if(!AW_InventoryHeldItem(AW_SLOT_RIGHT,&it) || !(id=AW_InventoryReadySound(&it,up)))return;', hook)
        # WEREWOLF-PLAYER-NO-ATTACK-73: in werewolf form no item sound (the claws hold nothing): a WolfEquip at the
        # readying, before the item is looked at (tests/test_werewolf_sounds.py)
        self.assertLess(hook.index('if(aw_move_werewolf){'), hook.index('if(!AW_InventoryHeldItem('))
        self.assertIn('wolf_sound("WolfEquip")', hook[:hook.index('if(!AW_InventoryHeldItem(')])
        self.assertIn('ui_sound(id)', hook)
        import sys
        sys.path.insert(0, str(ROOT / 'tools'))
        from mwscript import objectsound
        for ident in ('Item Lockpick Up', 'Item Lockpick Down', 'Item Probe Up', 'Item Probe Down'):
            self.assertIn(ident, objectsound.ENGINE_SOUNDS)
        import json
        routes = json.loads((ROOT / 'config/sound-parity.json').read_text(encoding='utf-8'))['routes']
        route, = [r for r in routes if r['key'] == 'item-up-down']
        anchor = ['engine/aga/src/aw_mwhost.c', 'Con_DPrintf("Hands: %s %s\\n",id,ui_sound(id)']
        self.assertIn(anchor, route['plays_at'])
        self.assertIn(anchor[1], hook)

    def test_dbg_camera_names_the_first_person_item(self):
        view = (SRC / 'aw_view.c').read_text(encoding='utf-8')
        self.assertIn('First-person right hand: %s, stance %d%s, %s\\n', view)
        self.assertIn('First-person right hand: no item model drawn%s\\n', view)
        doc = (ROOT / 'docs/THIRD_PERSON.md').read_text(encoding='utf-8')     # the page `dbg camera` points to
        self.assertIn('First-person right hand', doc)


if __name__ == '__main__':
    unittest.main()
