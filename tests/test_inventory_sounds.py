"""INVENTORY-ACTIONS-NO-SOUND-73 (DBG-WINDOW-TARGETS-73, v0.0.73): every action of the inventory window plays the
original's sound for it, by the game's own sound records.

The rule (OpenMW 0.51 apps/openmw, read for it): equipping plays the item's up sound (an ActionEquip with
setSound(getUpSoundId): mwclass/weapon.cpp 311-313, armor.cpp 402-404, clothing.cpp 233-235); the one-step use of a worn
item drops it back with its down sound (mwgui/inventorywindow.cpp equipItem 467-484). A world drop
of a potion or ingredient makes no item sound. Other successful drops play the down sound alone. A left press
on a button plays Menu Click (mwinput/mousemanager.cpp
178-185). The ids per item kind and what the window asks for are proven in tests/aga_inventory_ui_test.c; these tests
hold the wiring between the engine's table of ids, the script stage that interns them in the compiled sound table, and
the engine's player that finds a row by its id.
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine/aga/src'
sys.path.insert(0, str(ROOT / 'tools'))


def code(name):
    return re.sub(r'/\*.*?\*/|//[^\n]*', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


def body(text, start):
    """The function that starts with START, to its closing brace at the start of a line."""
    at = text.index(start)
    return text[at:text.index('\n}', at) + 2]


class InventorySoundTests(unittest.TestCase):
    def test_every_id_the_engine_asks_for_is_interned_by_the_script_stage(self):
        from mwscript import objectsound
        inv = code('aw_inventory.c')
        table = inv[inv.index('static const char *const item_sounds[IS_KINDS][2]={'):]
        table = table[:table.index('};')]
        ids = set(re.findall(r'"([^"]+)"', table))
        self.assertEqual(len(ids), 42)                                     # 21 kinds, an up and a down each
        ui = code('aw_worldui.c')
        ids |= set(re.findall(r'inventory_sound\("([^"]+)"\)', ui))
        self.assertIn('Menu Click', ids)
        missing = sorted(i for i in ids if i not in objectsound.ENGINE_SOUNDS)
        self.assertEqual(missing, [])
        self.assertEqual(sorted(set(objectsound.INVENTORY_SOUNDS)), sorted(ids))
        self.assertIn('torch out', objectsound.ENGINE_SOUNDS)               # PLAYER-LIGHT-WATER-SOUND-73 kept
        prep = (ROOT / 'tools/prepare_mwscript.py').read_text(encoding='utf-8')
        self.assertIn('engine_sound_report = actor_key_sounds(program, ENGINE_SOUNDS)', prep)

    def test_the_player_finds_the_row_by_its_id_and_plays_it_on_the_listener(self):
        host = code('aw_mwhost.c')
        self.assertIn('aw_worldui_sound=ui_sound;', body(host, 'void AW_MwscriptInit(void){'))
        play = body(host, 'static int ui_sound(const char *id){')
        self.assertIn('row=console_sound_row(id);', play)
        self.assertIn('S_StartSound(cl.viewentity,0,s,r_origin,gain,0);', play)
        self.assertIn('gain=vol/255.0f;', play)
        self.assertIn('return 1;', play)
        self.assertEqual(host.count('aw_worldui_sound='), 1)

    def test_the_window_asks_only_after_the_action_was_done(self):
        ui = code('aw_worldui.c')
        action = body(ui, 'static void inventory_action(int action){')
        equip = action[action.index('if(action==1 && inventory_equippable(item)){'):action.index('}else if(action==3')]
        # the id is read before the item may move, asked only when the equip or unequip went through
        self.assertIn('const char *sound=AW_InventoryItemSound(item,!worn);', equip)
        self.assertIn('if(ok){AW_CombatEquipmentChanged();inventory_sound(sound);', equip)
        self.assertEqual(equip.count('inventory_sound('), 1)
        drop = action[action.index('}else if(action==2 && inventory_droppable(item)){'):]
        # The two consumable categories suppress even a single handling cue.
        self.assertIn('item->category==AW_INV_POTION || item->category==AW_INV_INGREDIENT', drop)
        self.assertIn('?NULL:AW_InventoryItemSound(item,0);', drop)
        self.assertIn('if(!id)return;', body(ui, 'static void inventory_sound(const char *id){'))
        self.assertLess(drop.index('ok=AW_InventoryDropHere(item,1);'), drop.index('if(ok)inventory_sound(down);'))
        self.assertEqual(drop.count('inventory_sound('), 1)
        self.assertNotIn('AW_InventoryItemSound(item,1)', drop)
        # and it says what was done, the item named (DROP-NAME-ONLY-BOX-78)
        self.assertIn('"Dropped %s.",name', drop)
        self.assertNotIn('Dropped one item.', drop)
        key = body(ui, 'static void inventory_key(int key){')
        self.assertIn('inventory_sound("Menu Click");inventory_action(what[row]);return;', key)
        self.assertIn('inventory_sound("Menu Click");\n                    inventory->category=i;', key)
        # the next category by the Tab key, as OpenMW's pad switches its filter (inventorywindow.cpp 1059-1086)
        self.assertIn('if(key==K_TAB){\n        inventory_sound("Menu Click");', key)
        # a click on a row selects it and asks for none (the original picks the item up: the drag is not in yet)
        rows = key[key.index('row=inventory->top+(mouse_y-INV_LIST_Y)/INV_ROW_H;\n            if(row<inventory->count){'):]
        self.assertNotIn('inventory_sound(', rows[:rows.index('inventory->selected=row;')])
        # drinking and eating keep their own sounds (aw_alchemy.c)
        alchemy = code('aw_alchemy.c')
        self.assertIn('sound(d,S_DRINK);', alchemy)
        self.assertIn('sound(d,S_SWALLOW);', alchemy)

    def test_a_world_drop_says_what_was_done(self):
        """DROP-NAME-ONLY-BOX-78: both world drops (the change list's and the map's) say "Dropped NAME." through
        aw_ui.c AW_UIDropped, never the item's name alone in the box."""
        inv = code('aw_inventory.c')
        self.assertEqual(inv.count('AW_UIDropped(item->name,count,2);return 1;'), 2)
        self.assertNotIn('AW_UIPickupNotice(item->name,2)', inv)
        ui = code('aw_ui.c')
        dropped = body(ui, 'void AW_UIDropped(const char *name,int count,double duration) {')
        self.assertIn('"Dropped %ld %s."', dropped)
        self.assertIn('"Dropped %s."', dropped)
        self.assertIn('!pickup_message.value', dropped)


class DebugCostsNothingTests(unittest.TestCase):
    """DEBUG-ZERO-COST-DEFAULT-73: dbg invrows and the pointer's hover line cost the frame nothing: the layout
    generation is worked out when the command reads it, the last sound is kept as a pointer, the reports run only from
    the commands."""

    def test_the_frame_does_no_report_work(self):
        ui = code('aw_worldui.c')
        draw = body(ui, 'static void inventory_draw(void){')
        self.assertNotIn('inventory_layout(', draw)
        self.assertNotIn('HoverReport', draw)
        self.assertEqual(ui.count('inventory_layout();'), 1)               # dbg invrows only
        self.assertIn('inventory_layout();right=inventory_list_right();', body(ui, 'static void inventory_rows_command(void){'))
        sound = body(ui, 'static void inventory_sound(const char *id){')
        self.assertIn('inv_sound_last=id;', sound)
        self.assertNotIn('strcpy', sound)
        callers = [m.start() for m in re.finditer(r'AW_InventoryHoverReport\(\);', ui)]
        self.assertEqual(len(callers), 1)                                  # inventory_rows_command
        dial = code('aw_dialwin.c')
        self.assertEqual(dial.count('AW_InventoryHoverReport();'), 1)       # the pointer command's report


if __name__ == '__main__':
    unittest.main()
