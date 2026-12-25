# SPDX-License-Identifier: GPL-3.0-only
"""The sounds the original plays that the sound sweep of v0.0.76 gave the engine (SFX-ALL-MAPPED-73), each asked at the
original's moment through the windows' sound player (aw_inventory.h aw_worldui_sound: aw_mwhost.c ui_sound, the
record's own sound), each id in the image's engine sound list (tools/mwscript/objectsound.py ENGINE_SOUNDS), each a row
of the sound table that plays (config/sound-parity.json, docs/SOUND_PARITY.md); a refused action stays silent, as
OpenMW's (0.53, read, not copied):
  world-pickup        an item taken in the world, its up sound (mwworld/class.cpp defaultItemActivate 357):
                      aw_inventory.c taken_sound in take_row and in both paths of AW_InventoryUse
  book-take           a book or scroll taken from its window (bookwindow/scrollwindow): the same take
  container-window    the container window's one-step take or put, the thing's down sound (mwgui/itemtransfer.hpp
                      apply 69); Take All, the first thing's up sound (mwgui/container.cpp 259-267): aw_cstrip.c
  alchemy-ingredient  an ingredient put into a slot, Item Ingredient Up (mwgui/alchemywindow.cpp onSelectedItem 408):
                      aw_alchemy.c add (ALCHEMY-INGREDIENT-ADD-NO-SOUND-76)
  spell-bought        a spell bought, Item Gold Up (mwgui/spellbuyingwindow.cpp 197): aw_dialwin.c buy_spell
  dialogue-clicks     a topic, an answer, Goodbye and a list row chosen, Menu Click while the menus' click sound is on
                      (mwgui/dialogue.cpp 297, 303, 309): aw_dialwin.c dial_click
Before this change each was silent and the table called it missing; this test fails there."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'tools'))
import sound_parity as sp  # noqa: E402


def source(name):
    return (SRC / name).read_text(encoding='utf-8')


def body(text, start):
    """The function that starts with START, to its closing brace at column 0."""
    i = text.index(start)
    return text[i:text.index('\n}', i) + 2]


def table():
    return json.loads((ROOT / 'config' / 'sound-parity.json').read_text(encoding='utf-8'))


class TheEngineAsksTheSound(unittest.TestCase):
    def test_an_item_taken_in_the_world(self):
        inv = source('aw_inventory.c')
        helper = body(inv, 'static void taken_sound(const char *id){')
        self.assertIn('AW_InventoryItemSound(&it,1)', helper)               # the item's UP sound
        self.assertIn('aw_worldui_sound', helper)
        take = body(inv, 'static int take_row(focus_row_t *row){')
        self.assertEqual(take.count('taken_sound(item.id);'), 1)
        # after the item is the player's and the world has given it up; a refused take returns before it
        self.assertLess(take.index('if(!AW_ObjectTake(row->reference,stolen))'), take.index('taken_sound(item.id);'))
        self.assertLess(take.index('AW_InventoryRefused(row->name,item.id,1);return 1;'),
                        take.index('taken_sound(item.id);'))
        use = body(inv, 'int AW_InventoryUse(void){')
        # the world change list's drop: its id read before the row goes, the sound after the pick-up succeeded
        self.assertLess(use.index('if(!AW_LedgerPickup(&aw_state,&aw_ledger,map_drops[i].key))'),
                        use.index('if(id[0])taken_sound(id);'))
        # the player's own drop: the id copied before the pick-up empties the row
        self.assertLess(use.index('memcpy(id,aw_state.inventory.dropped[i].id,sizeof(id));'),
                        use.index('if(!AW_InventoryPickup(&aw_state,i))'))
        self.assertLess(use.index('if(!AW_InventoryPickup(&aw_state,i))'), use.index('     taken_sound(id);'))
        self.assertEqual(use.count('taken_sound('), 2)

    def test_a_book_taken_from_its_window_goes_through_the_same_take(self):
        reader = source('aw_reader.c')
        self.assertIn('return was_book && take?AW_PlacedTake(reference):1;', reader)
        placed = body(source('aw_inventory.c'), 'int AW_PlacedTake(')
        self.assertIn('take_row(', placed)

    def test_the_container_window(self):
        strip = source('aw_cstrip.c')
        helper = body(strip, 'static void strip_sound(const char *id,int up){')
        self.assertIn('AW_InventoryItemSound(&it,up)', helper)
        act = body(strip, 'static void strip_act(int how){')
        # Take All: the first row's id kept before the loop moves the rows, its UP sound once, only when a thing moved
        self.assertLess(act.index('Q_snprintf(first,sizeof(first),"%s",l->row[AW_CSTRIP_CONTAINER][0].id);'),
                        act.index('for(i=0;i<l->count[AW_CSTRIP_CONTAINER];i++){'))
        self.assertEqual(act.count('if(moved)strip_sound(first,1);'), 1)
        # one step, either way: the thing's DOWN sound, only when it moved; a refused put says so and stays silent
        self.assertEqual(act.count('if(moved)strip_sound(e->id,0);'), 2)
        self.assertIn('if(moved)strip_sound(e->id,0);\n        else AW_UISubtitle(strip->title,"Cannot put it here.",3);',
                      act)
        bound = act.index('AW_InventoryBoundLine(e->id)')
        self.assertNotIn('strip_sound', act[bound:act.index('}else{', bound)])   # a bound item stays: no sound

    def test_an_ingredient_put_into_a_slot(self):
        add = body(source('aw_alchemy.c'), 'static int add(int index){')
        call = 'if(aw_worldui_sound)(void)aw_worldui_sound("Item Ingredient Up");'
        self.assertEqual(add.count(call), 1)
        self.assertLess(add.index('win->slot[free_slot]=win->list[index].row;'), add.index(call))
        # the refusals return before it: one of each, no free slot
        self.assertLess(add.index('message(win->d->text[T_ONE_EACH]);return 0;'), add.index(call))
        self.assertLess(add.index('if(free_slot<0)return 0;'), add.index(call))

    def test_a_spell_bought(self):
        buy = body(source('aw_dialwin.c'), 'static void buy_spell(int k){')
        call = 'if(aw_worldui_sound!=NULL)(void)aw_worldui_sound("Item Gold Up");'
        self.assertEqual(buy.count(call), 1)
        self.assertLess(buy.index('paid(sale_price[k]);'), buy.index(call))
        # both refusals return before it, silent (since AUTODIAL-NO-SERVICE-ROW-STEP-76 each ends its pick first)
        self.assertLess(buy.index('if(AW_MwscriptPlayerGold(0)<sale_price[k]){pick_end(p,0,"not enough gold");return;}'),
                        buy.index(call))
        self.assertLess(buy.index('"no room for another spell in this build");return;}'), buy.index(call))   # no room
        self.assertLess(buy.index(call), buy.index('pick_end(p,1,NULL);'))   # the pick ends after the sound

    def test_the_dialogues_clicks(self):
        dial = source('aw_dialwin.c')
        self.assertIn('static void dial_click(void){if(aw_worldui_sound && AW_UIClickSound())'
                      '(void)aw_worldui_sound("Menu Click");}', dial)
        choice = body(dial, 'static void pick_choice(int k){')
        self.assertLess(choice.index('if(k<0 || k>=choice_count)return;'), choice.index('dial_click();'))
        link = body(dial, 'static void ask_link(int h){')
        self.assertLess(link.index('!link_on(hits[h].topic))return;'), link.index('dial_click();'))
        self.assertLess(link.index('dial_click();'), link.index('ask_topic(hits[h].topic);'))
        self.assertIn('if(on_goodbye(mouse_x,mouse_y)){dial_click();return 0;}', dial)
        self.assertIn('if(r==AW_LB_CHOSEN)dial_click();}', dial)       # a row chosen, never the divider row

    def test_the_ids_are_in_the_images_sound_list(self):
        from mwscript import objectsound
        for sound in ('Item Ingredient Up', 'Item Gold Up', 'Menu Click', 'Item Book Up', 'Item Misc Up',
                      'Item Misc Down', 'Item Weapon Longblade Up', 'Item Armor Heavy Down'):
            self.assertIn(sound, objectsound.ENGINE_SOUNDS, sound)

    def test_the_native_fixtures_have_the_sound_player(self):
        stubs = (ROOT / 'tests' / 'aga_hook_stubs.c').read_text(encoding='utf-8')
        self.assertIn('WEAK int (*aw_worldui_sound)(const char *id);', stubs)


class TheTablePlaysThem(unittest.TestCase):
    FIXED = {'world-pickup': ('aw_inventory.c', 'taken_sound(item.id);'),
             'book-take': ('aw_reader.c', 'return was_book && take?AW_PlacedTake(reference):1;'),
             'container-window': ('aw_cstrip.c', 'if(moved)strip_sound(e->id,0);'),
             'alchemy-ingredient': ('aw_alchemy.c', 'aw_worldui_sound("Item Ingredient Up");'),
             'spell-bought': ('aw_dialwin.c', 'aw_worldui_sound("Item Gold Up");'),
             'dialogue-clicks': ('aw_dialwin.c', 'aw_worldui_sound("Menu Click");')}

    def test_each_fixed_event_plays_at_its_code(self):
        events = {e['key']: e for e in table()['events']}
        for key, (name, text) in self.FIXED.items():
            e = events[key]
            self.assertEqual(e['state'], 'plays', key)
            self.assertFalse(e.get('register') or e.get('to_file'), key)
            self.assertTrue(any(a[0].endswith(name) and text in a[1] for a in e['plays_at']), (key, e['plays_at']))

    def test_each_fixed_call_site_is_a_playing_row(self):
        census_data, routes_data = sp.load_json(sp.CENSUS), sp.load_json(sp.ROUTES)
        rows = sp.build_events(census_data, routes_data)[0]
        want = {'apps/openmw/mwworld/class.cpp:357': 'world-pickup',
                'apps/openmw/mwgui/alchemywindow.cpp:408': 'alchemy-ingredient',
                'apps/openmw/mwgui/spellbuyingwindow.cpp:197': 'spell-bought',
                'apps/openmw/mwgui/dialogue.cpp:297': 'dialogue-clicks',
                'apps/openmw/mwgui/dialogue.cpp:303': 'dialogue-clicks',
                'apps/openmw/mwgui/dialogue.cpp:309': 'dialogue-clicks',
                'apps/openmw/mwgui/itemtransfer.hpp:69': 'container-window'}
        got = {r['where']: (r['event'], r['state']) for r in rows if r['where'] in want}
        self.assertEqual(got, {w: (k, 'plays') for w, k in want.items()})

    def test_the_routes_of_the_fixed_sounds(self):
        routes = {r['key']: r for r in table()['routes']}
        keys = [r['key'] for r in table()['routes']]
        self.assertEqual(routes['spell-bought']['state'], 'plays')
        self.assertEqual(routes['spell-bought']['match'],
                         [{'kind': 'OPENMW', 'id': 'Item Gold Up', 'where': 'spellbuyingwindow\\.cpp'}])
        self.assertLess(keys.index('spell-bought'), keys.index('dialogue-services'))
        self.assertNotIn('spellbuyingwindow', json.dumps(routes['dialogue-services']['match']))
        self.assertEqual(routes['dialogue-services']['state'], 'missing')    # a made spell, the guild guide's travel
        self.assertEqual(routes['book-take']['state'], 'plays')
        self.assertLess(keys.index('book-take'), keys.index('books-journal'))
        self.assertEqual(routes['books-journal']['state'], 'missing')
        anchors = json.dumps(routes['item-up-down']['plays_at'])
        for text in ('taken_sound(item.id);', 'if(moved)strip_sound(e->id,0);', 'if(moved)strip_sound(first,1);'):
            self.assertIn(json.dumps(text)[1:-1], anchors)
        self.assertIn('static void dial_click(void)', json.dumps(routes['menu-click']['plays_at']))

    def test_the_page_lists_them(self):
        page = (ROOT / 'docs' / 'SOUND_PARITY.md').read_text(encoding='utf-8')
        for key in self.FIXED:
            self.assertRegex(page, r'\| `%s` \| [^|]+ \| \d+ \| plays \|' % key)


if __name__ == '__main__':
    unittest.main()
