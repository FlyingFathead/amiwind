"""TORCH-FUEL-29: the light the player holds burns down, as the original's.

The rule (OpenMW 0.53 apps/openmw/mwmechanics/actors.cpp updateEquippedLight, read for it; the UESP Morrowind:Lights
page): only the player's light burns, while it is shown in the hand and the game runs (not paused, not while waiting or
resting: Actors::rest runs no updateEquippedLight); a record time of -1 never runs out; at 0 one copy is taken from the
inventory and the hand is empty. The pure rules and the numbers are the native fixture's (tests/aga_inventory_test.c:
AW_InventoryLightBurn, AW_InventoryLightLeft); these tests hold the wiring: where the burn runs, where it does not, and
what tells it the light is lit. The held light's look is the look book's (HELD-LIGHT-IN-HAND), untouched here.
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine/aga/src'
sys.path.insert(0, str(SRC))
sys.path.insert(1, str(ROOT / 'tools'))


def code(name):
    return re.sub(r'/\*.*?\*/|//[^\n]*', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


def body(text, start):
    """The function that starts with START, to its closing brace at the start of a line."""
    at = text.index(start)
    return text[at:text.index('\n}', at) + 2]


class TorchFuelTests(unittest.TestCase):
    def test_the_burn_runs_with_the_unpaused_single_player_frame(self):
        # SV_Physics runs only when the game is not paused, no menu, console or window holds the world (host.c)
        phys = code('sv_phys.c')
        self.assertRegex(phys, r'if \(svs\.maxclients == 1 && aw_light_frame\)\s+'
                               r'AW_SPIKE_STAGE \(AW_SP_ITEMS, aw_light_frame \(\(float\)host_frametime\)\);')
        self.assertEqual(phys.count('aw_light_frame ('), 1)
        physics = phys[phys.index('void SV_Physics (void)'):]
        self.assertIn('aw_light_frame ((float)host_frametime)', physics[:physics.index('\n}')])
        host = code('host.c')
        self.assertRegex(host, r'if \(!sv\.paused && !AW_ModalWorldFrozen\(\) && \(svs\.maxclients > 1 \|\| '
                               r'key_dest == key_game\) \)\s+SV_Physics \(\);')

    def test_waiting_and_resting_burn_nothing(self):
        # the waited hours recharge enchantments (aw_magic_frame) but burn no light (OpenMW Actors::rest)
        wait = code('aw_wait.c')
        self.assertIn('aw_magic_frame', wait)
        self.assertNotIn('aw_light_frame', wait)
        for path in sorted(SRC.glob('*.c')):
            if path.name in ('sv_phys.c', 'aw_inventory.c', 'aw_state.c'):
                continue
            text = re.sub(r'/\*.*?\*/|//[^\n]*', '', path.read_text(encoding='latin-1'), flags=re.S)
            self.assertNotIn('aw_light_frame', text, path.name)

    def test_only_the_lit_held_light_of_the_player_burns(self):
        inv = code('aw_inventory.c')
        self.assertIn('aw_light_frame=inv_light_frame;', body(inv, 'void AW_InventoryInit(void){'))
        frame = body(inv, 'static void inv_light_frame(float seconds){')
        # lit now (aw_torch.c light_lit: shown in the hand, not put out with V, not put away), a light, not endless
        self.assertIn('!aw_inventory_light_lit()', frame)
        self.assertIn('!AW_InventoryEquippedItem(AW_SLOT_LEFT,&item) || !(item.flags&AW_INV_LIGHT)', frame)
        self.assertIn('item.light_time==AW_LIGHT_INFINITE)return;', frame)
        self.assertIn('AW_InventoryLightBurn(&aw_state,&item,seconds)', frame)
        # the gear's state kept before the hand empties, and the change told, as every unequip does
        self.assertLess(frame.index('AW_CombatEquipmentStore();'), frame.index('AW_CombatEquipmentChanged();'))
        self.assertIn('int AW_TorchHeldLit(void){return light_lit();}', code('aw_torch.c'))
        self.assertIn('aw_inventory_light_lit=AW_TorchHeldLit;', code('aw_debug_torch.c'))
        # the NPCs' carried lights never burn (the original burns the player's alone): aw_items.c has no burn
        self.assertNotIn('AW_InventoryLightBurn', code('aw_items.c'))
        self.assertNotIn('AW_LightBurn', code('aw_items.c'))

    def test_the_time_left_is_the_worn_copys_condition(self):
        # a share of the record's time on the worn copy (its own instance when the kind has more): saved, dropped and
        # picked up with it as a weapon's condition is; never the enchantment charge, which the recharge raises
        inv = code('aw_inventory.c')
        left = body(inv, 'float AW_InventoryLightLeft(const aw_state_t *s,const aw_inventory_item_t *item){')
        self.assertIn('return AW_InventorySlotCondition(s,AW_SLOT_LEFT)*(float)item->light_time;', left)
        burn = body(inv, 'int AW_InventoryLightBurn(aw_state_t *s,const aw_inventory_item_t *item,float seconds){')
        self.assertIn('AW_InventorySlotSetCondition(s,AW_SLOT_LEFT,share>1?1:share);return 1;', burn)
        self.assertNotIn('AW_ITEM_CHARGE', burn)
        # burnt out: the light goes out (PLAYER-LIGHT-WATER-NOT-OUT-73 made it one function with the water's): the worn
        # copy itself goes first, then one of the kind; the hand empty
        self.assertIn('out=AW_InventoryLightOut(s,item);\n        AW_TX_CAUSE_END();', burn)   # its transaction cause
        self.assertIn('return out;', burn[burn.index('out=AW_InventoryLightOut(s,item);'):])
        out = body(inv, 'int AW_InventoryLightOut(aw_state_t *s,const aw_inventory_item_t *item){')
        self.assertLess(out.index('AW_ItemInstRemove(s,k);'), out.index('AW_ItemAdd(s,item->id,-1)'))
        self.assertIn('slot_clear(s,AW_SLOT_LEFT);', out)
        self.assertNotIn('light_time', out)      # the water takes a light whatever its time, -1 included
        # the rules are pure: above the rules-only line, so the native fixture runs them
        rules_end = re.search(r'#ifndef AW_INVENTORY_RULES_ONLY[ \t]*\n#include "aw_ledger\.h"', inv)
        self.assertIsNotNone(rules_end)
        self.assertLess(inv.index('int AW_InventoryLightBurn('), rules_end.start())
        self.assertLess(inv.index('float AW_InventoryLightLeft('), rules_end.start())
        self.assertLess(inv.index('int AW_InventoryLightOut('), rules_end.start())

    def test_the_catalogue_keeps_the_record_times(self):
        # the record's time is the catalogue row's light_time (bytes 504..507): -1 for a light that never runs out (the
        # debug torch too), 0 for one already burnt out (LIGHT-TIME-ZERO-BURNT-OUT-73: every time below 1 but -1; before
        # it every time below 1 was -1); the engine's row check reads 0 (tests/aga_inventory_metadata_test.c), and the
        # catalogue's numbers are tests/test_inventory_assets.py's
        prep = (ROOT / 'tools/prepare_inventory.py').read_text(encoding='utf-8')
        self.assertIn('light=dict(source=identifier,time=LIGHT_INFINITE if time==LIGHT_INFINITE else '
                      'max(0,min(time,1000000)),', prep)
        self.assertNotIn('LIGHT_INFINITE if time<1', prep)
        self.assertIn('LIGHT_INFINITE=-1', prep)
        row = body(code('aw_inventory.c'), 'static int inv_parse_row(const byte *row,aw_inventory_item_t *out){')
        self.assertIn('(value.light_time!=AW_LIGHT_INFINITE && (value.light_time<0 || value.light_time>1000000))', row)

    def test_the_lit_held_light_goes_out_in_the_water(self):
        # PLAYER-LIGHT-WATER-NOT-OUT-73 (OpenMW 0.53 actors.cpp updateEquippedLight 1137-1146): the player's lit held light
        # goes out when the player swims, a light of -1 included (the water is looked at before the endless light's
        # return), by the people carriers' own swimming test, once a second
        inv = code('aw_inventory.c')
        frame = body(inv, 'static void inv_light_frame(float seconds){')
        self.assertLess(frame.index('!aw_inventory_light_lit()'), frame.index('if(inv_light_wet()){'))
        self.assertLess(frame.index('if(inv_light_wet()){'), frame.index('item.light_time==AW_LIGHT_INFINITE)return;'))
        wet = frame[frame.index('if(inv_light_wet()){'):frame.index('item.light_time==AW_LIGHT_INFINITE)return;')]
        self.assertIn('AW_InventoryLightOut(&aw_state,&item)', wet)
        self.assertLess(wet.index('AW_CombatEquipmentStore();'), wet.index('AW_CombatEquipmentChanged();'))
        test = body(inv, 'static int inv_light_wet(void){')
        self.assertIn('torso[2]+=16;', test)
        self.assertIn('waterlevel>=2 || SV_PointContents(torso)<=CONTENTS_WATER', test)
        self.assertIn('light_water_at=sv.time+1;', test)
        # the same test as the carriers' (aw_items.c), where the people's lights go out
        items = code('aw_items.c')
        self.assertIn('torso[2]+=16;', items)
        self.assertIn('c->wet=a->v.waterlevel>=2 || SV_PointContents(torso)<=CONTENTS_WATER;', items)
        # nowhere else takes the player's held light for the water
        self.assertEqual(inv.count('inv_light_wet()'), 1)

    def test_the_water_plays_torch_out_for_the_player(self):
        # PLAYER-LIGHT-WATER-SOUND-73 (OpenMW 0.53 actors.cpp updateEquippedLight 1142-1145: playSound "torch out", the
        # player's alone, on the listener): played once the light is out, through a hook kept out of aw_inventory.h
        inv = code('aw_inventory.c')
        frame = body(inv, 'static void inv_light_frame(float seconds){')
        wet = frame[frame.index('if(inv_light_wet()){'):frame.index('item.light_time==AW_LIGHT_INFINITE)return;')]
        self.assertLess(wet.index('out=AW_InventoryLightOut(&aw_state,&item);'), wet.index('if(!out){'))
        self.assertLess(wet.index('if(!out){'),
                        wet.index('if(aw_inventory_light_out_sound)aw_inventory_light_out_sound();'))
        self.assertEqual(inv.count('aw_inventory_light_out_sound()'), 1)   # the burnt-out light plays none (OpenMW)
        self.assertIn('void (*aw_inventory_light_out_sound)(void);', inv)
        self.assertNotIn('aw_inventory_light_out_sound', (SRC / 'aw_inventory.h').read_text(encoding='utf-8'))
        host = code('aw_mwhost.c')
        self.assertIn('aw_inventory_light_out_sound=light_out_sound;', body(host, 'void AW_MwscriptInit(void){'))
        play = body(host, 'static void light_out_sound(void){')
        self.assertIn('light_out_row=console_sound_row("torch out");', play)
        # on the listener at the record's volume, no falloff, channel 0 (never cuts another of the player's sounds)
        self.assertIn('S_StartSound(cl.viewentity,0,s,r_origin,gain,0);', play)
        self.assertIn('gain=vol/255.0f;', play)
        # the script stage interns the row by its id (no script and no record field names it)
        from mwscript import objectsound
        self.assertIn('torch out', objectsound.ENGINE_SOUNDS)
        prep = (ROOT / 'tools/prepare_mwscript.py').read_text(encoding='utf-8')
        self.assertIn('engine_sound_report = actor_key_sounds(program, ENGINE_SOUNDS)', prep)
        self.assertIn("'engine_sounds': engine_sound_report,", prep)


if __name__ == '__main__':
    unittest.main()
