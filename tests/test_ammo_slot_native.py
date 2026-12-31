# SPDX-License-Identifier: GPL-3.0-only
"""INVENTORY-EQUIP-KINDS-NOT-YET-67: arrows and bolts are equipped in the ammunition slot, as the original does (OpenMW
0.53 mwclass/weapon.cpp getEquipmentSlots 84-106: the Ammo class goes to Slot_Ammunition as its stack). The real builder
stage (tools/prepare_inventory.py) writes the catalogue rows from a synthetic master; the real engine reader and rules
(tests/aga_ammo_slot_test.c: aw_inventory.c) equip them and give the shot its round through the two hooks of aw_combat.c
(aw_combat_player_round, aw_combat_player_spend_round); tests/aga_inventory_save_test.c saves the slot and its count.
GYM-SHOOT-RANGED-WEAPON-UNSEEN-74: the same fixture reads the fight's sheet of the player (aw_combat_equipment, bound by
AW_InventoryCombatBind) with a bow, a crossbow, a thrown weapon and a dagger in the right hand.
ARENA-LOADOUT-WEAPON-LOST-78: and with a set fighter's weapon loadout on, which leaves that sheet and his gear alone."""
import json
import os
import re
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):   # src first (TEST-WORKER-SYSPATH-32)
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import prepare_inventory as inv  # noqa: E402
from test_inventory_actions import catalogue, enchantment  # noqa: E402
from test_weapon_kit import MESH, master, record, shield, text, weapon  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'


def flagged(ident, name, weapon_type, chop, flags):
    """a weapon record whose WPDT flags are FLAGS (1 magical, 2 silver; PLAYER-SHOT-ROUND-ORDINARY-NOT-READ-74)"""
    wpdt = struct.pack('<fihhffH6Bi', .1, 1, weapon_type, 10, 1., 1., 20, *chop, *chop, *chop, flags)
    return record('WEAP', [('NAME', text(ident)), ('FNAM', text(name)), ('MODL', text(MESH)),
                           ('ITEX', text('w\\tx.tga')), ('WPDT', wpdt)])


def quiver_master():
    """test_weapon_kit's master (a bow, an iron arrow, a spell's bolt without a name) with a crossbow, its bolts, a
    thrown weapon, an enchanted arrow, a silver arrow and a magical thrown weapon"""
    raw = master() + enchantment('flame_arrow_en', 1)            # Cast When Strikes
    raw += weapon('steel crossbow', 'Steel Crossbow', 10, 60, (1, 20), weight=8., health=600, speed=1.)
    raw += weapon('iron bolt', 'Iron Bolt', 13, 1, (3, 6), weight=.1, health=10, speed=1.)
    raw += weapon('iron dart', 'Iron Dart', 11, 1, (2, 5), weight=.1, health=10, speed=1.)
    raw += weapon('flame arrow', 'Flame Arrow', 12, 3, (1, 4), weight=.1, health=10, speed=1.,
                  extra=[('ENAM', text('flame_arrow_en'))])
    raw += flagged('silver arrow', 'Silver Arrow', 12, (2, 4), 2)
    raw += flagged('spirit dart', 'Spirit Dart', 11, (2, 6), 1)
    raw += weapon('steel longsword', 'Steel Longsword', 1, 20, (2, 14), weight=20., health=900, speed=1.35)
    raw += shield('steel_shield', 'Steel Shield', 15., 50, health=300)
    return raw


def rows(id1):
    items = (id1 / 'inventory' / 'items.awi').read_bytes()
    out = {}
    for i in range(struct.unpack_from('<I', items, 4)[0]):
        row = items[8 + i * 512:8 + (i + 1) * 512]
        out[row[:64].split(b'\0')[0].decode()] = row
    return out


class AmmunitionSlotTests(unittest.TestCase):
    def test_the_builder_writes_the_ammunition_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            table = rows(catalogue(tmp, quiver_master()))
        for ident, weapon_field, chop in (('iron arrow', 13, (2, 3)), ('iron bolt', 14, (3, 6)), ('flame arrow', 13, (1, 4))):
            row = table[ident]
            slots, flags = struct.unpack_from('<II', row, 176)
            self.assertEqual(slots, 1 << inv.SLOT_AMMUNITION, ident)
            self.assertEqual(flags & 5, 5, ident)                                   # equip, supported
            self.assertEqual(struct.unpack_from('<ii', row, 440), (weapon_field, inv.MARKSMAN), ident)
            self.assertEqual(struct.unpack_from('<ii', row, 448), chop, ident)      # the round's own chop
        vfx = table['vfx_bolt']                                                     # no name of its own
        self.assertEqual(struct.unpack_from('<II', vfx, 176)[0], 0)
        self.assertEqual(struct.unpack_from('<II', vfx, 176)[1] & 1, 0)
        self.assertEqual(struct.unpack_from('<i', vfx, 440)[0], 0)
        self.assertEqual(inv.SLOT_AMMUNITION, 18)    # aw_inventory.h AW_SLOT_AMMUNITION

    @unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
    @unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
    def test_the_slot_and_the_shots_round(self):
        import test_aga_native_source as native
        with tempfile.TemporaryDirectory() as tmp:
            id1 = catalogue(tmp, quiver_master())
            native.NativeSourceTests().compile_run(
                'aga_ammo_slot_test.c',
                [SRC / n for n in ('aw_inventory.c', 'aw_state.c', 'aw_ledger.c', 'aw_ledger_drops.c', 'mathlib.c',
                                   'aw_combat_rules.c')],
                arguments=[str(id1)], cflags=['-fsanitize=address,undefined', '-fno-sanitize-recover=all'])

    @unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
    @unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
    def test_the_wear_command_gives_before_it_asks(self):
        """DBG-INVENTORY-WEAR-GIVES-FIRST-78: a weapon, a shield or ammunition the character does not carry yet is given
        and put on; what still cannot be put on is not kept. The command's own block, cut out of the engine's file."""
        import test_aga_native_source as native
        engine = (SRC / 'aw_inventory.c').read_text(encoding='latin-1')
        block = engine[engine.rindex('\n', 0, engine.index('!Q_strcasecmp(Cmd_Argv(1),"wear")){')) + 1:]
        with tempfile.TemporaryDirectory() as tmp:
            id1 = catalogue(tmp, quiver_master())
            (Path(tmp) / 'wear_slice.c').write_text(block[:block.index('\n    }\n') + 7], encoding='latin-1')
            native.NativeSourceTests().compile_run(
                'aga_inventory_wear_test.c',
                [SRC / n for n in ('aw_inventory.c', 'aw_state.c', 'aw_ledger.c', 'aw_ledger_drops.c', 'mathlib.c',
                                   'aw_combat_rules.c')],
                arguments=[str(id1)],
                cflags=['-I' + tmp, '-fsanitize=address,undefined', '-fno-sanitize-recover=all'])

    def test_the_loadouts_match_the_config_and_both_hands_ask_for_them(self):
        """ARENA-LOADOUT-WEAPON-LOST-78: the engine's table is config/arena_player.json's weapon and shield of every
        loadout that has a weapon; the hands, the ranged test, the ordinary-weapon test and a blow's enchantment ask for
        it first; whoever sets or drops the set fighter tells the hands."""
        inventory = (SRC / 'aw_inventory.c').read_text(encoding='utf-8')
        table = inventory[inventory.index('loadouts[]={'):]
        table = re.findall(r'\{"(\w+)","([^"]+)",(?:"(\w+)"|NULL)\}', table[:table.index('}};') + 2])
        config = json.loads((ROOT / 'config' / 'arena_player.json').read_text(encoding='utf-8'))['loadouts']
        wanted = [(name, row['weapon'], next((a for a in row['armor'] if 'shield' in a), ''))
                  for name, row in config.items() if row['weapon']]
        self.assertEqual(table, wanted)
        for name in ('inv_block_item', 'inv_weapon_item', 'inv_ranged', 'inv_weapon_normal'):
            body = inventory[inventory.index('static int %s(' % name):]
            self.assertIn('AW_InventoryHeldItem(', body[:body.index('\n}\n')], name)
        cast = (SRC / 'aw_cast.c').read_text(encoding='utf-8')
        strike = cast[cast.index('static void strike_enchant('):]
        self.assertIn('AW_InventoryHeldItem(AW_SLOT_RIGHT,&it)', strike[:strike.index('item_cast(')])
        for name in ('aw_arena.c', 'aw_combat.c'):
            text_ = (SRC / name).read_text(encoding='utf-8')
            sets = len(re.findall(r'aw_combat_player_preset=(?!=)', text_))
            self.assertEqual(sets, len(re.findall(r'(?<!void )AW_InventoryLoadout\(', text_)), name)

    def test_the_engine_binds_the_hooks_outside_the_keyed_header(self):
        inventory = (SRC / 'aw_inventory.c').read_text(encoding='utf-8')
        init = inventory[inventory.index('void AW_InventoryInit(void){'):]
        init = init[:init.index('\n}\n')]
        self.assertIn('AW_InventoryRoundsBind();', init)
        self.assertIn('AW_InventoryCombatBind();', init)                    # the fixture's binder is the engine's
        self.assertIn('aw_combat_equipment=inv_combat;aw_combat_equipment_store=inv_store;', inventory)
        self.assertIn('aw_combat_player_ranged=inv_ranged;aw_combat_player_weapon_normal=inv_weapon_normal;', inventory)
        self.assertIn('aw_combat_player_round=inv_round;aw_combat_player_spend_round=inv_spend_round;', inventory)
        # PLAYER-SHOT-ROUND-ORDINARY-NOT-READ-74: the round judged on its own, bound with the round's other hooks
        self.assertIn('aw_combat_player_round_normal=inv_round_normal;', inventory)
        combat = (SRC / 'aw_combat.c').read_text(encoding='utf-8')
        self.assertIn('int (*aw_combat_player_round)(unsigned char chop[2],int *enchanted,int *count);', combat)
        self.assertIn('int (*aw_combat_player_spend_round)(void);', combat)
        self.assertIn('int (*aw_combat_player_round_normal)(void);', combat)
        self.assertNotIn('aw_combat_player_round', (SRC / 'aw_combat.h').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
