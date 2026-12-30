# SPDX-License-Identifier: GPL-3.0-only
"""The travel services (TRAVEL-SERVICES-CHIM-51): the builder's table (tools/prepare_travel.py), the engine's rules
(tests/aga_travel_test.c over engine/aga/src/aw_travel_rules.c) and the wiring (aw_scene.c, Makefile, the image step).

Rules from OpenMW file apps/openmw/mwgui/travelwindow.cpp: an interior provider charges fMagesGuildTravel and no time
passes; one outdoors charges the 3D distance / fTravelMult (at least 1) and the ride takes the 2D distance /
fTravelTimeMult hours."""
import os
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
SRC = ROOT / 'engine' / 'aga' / 'src'

import prepare_travel  # noqa: E402

SETTINGS = {'ftravelmult': 4000.0, 'ftraveltimemult': 16000.0, 'fmagesguildtravel': 10.0}


def dodt(x, y, z, rz=0.0):
    return ('DODT', struct.pack('<6f', x, y, z, 0.0, 0.0, rz))


class TableTests(unittest.TestCase):
    def test_destinations_read_dodt_and_the_dnam_after_it(self):
        fields = [('NAME', b'x\0'), dodt(1, 2, 3, 1.5), ('DNAM', b'Balmora, Guild of Mages\0'), dodt(4, 5, 6)]
        out = prepare_travel.destinations(fields)
        self.assertEqual([d['cell'] for d in out], ['Balmora, Guild of Mages', ''])
        self.assertEqual(out[1]['position'], [4.0, 5.0, 6.0])
        with self.assertRaises(ValueError):
            prepare_travel.destinations([('DODT', b'\0' * 12)])

    def test_openmw_price_and_hours(self):
        # outdoors: 3D / fTravelMult truncated, at least 1; hours from the 2D distance
        self.assertEqual(prepare_travel.price_hours([0, 0, 0], [40000, 3000, 0], False, SETTINGS), (10, 2))
        self.assertEqual(prepare_travel.price_hours([0, 0, 0], [10, 0, 0], False, SETTINGS), (1, 0))
        # an interior provider (a guild guide): the guild price, no time
        self.assertEqual(prepare_travel.price_hours([0, 0, 0], [90000, 0, 0], True, SETTINGS), (10, 0))
        # fTravelMult 0: the distance itself (OpenMW's guard)
        self.assertEqual(prepare_travel.price_hours([0, 0, 0], [5000, 0, 0], False, dict(SETTINGS, ftravelmult=0.0)),
                         (5000, 0))

    def provider(self, dests):
        return {'kind': 'NPC_', 'name': 'Test', 'master': 'Morrowind.esm', 'destinations': dests}

    def test_table_resolves_by_the_door_rule_and_lists_what_the_image_lacks(self):
        d_town = {'position': [100.0, 200.0, 300.0], 'rotation_radians': [0, 0, 0], 'cell': ''}
        d_region = {'position': [8192.0 * 3 + 10, 8192.0 * 2 + 10, 50.0], 'rotation_radians': [0, 0, 0], 'cell': ''}
        d_room = {'position': [10.0, 20.0, 30.0], 'rotation_radians': [0, 0, 0], 'cell': 'Some Room'}
        d_gone = {'position': [-200000.0, 150000.0, 0.0], 'rotation_radians': [0, 0, 0], 'cell': ''}
        providers = {'strider': self.provider([d_town, d_region, d_gone]), 'guide': self.provider([d_room])}
        cells = [{'name': '', 'flags': 0, 'x': 0, 'y': 0, 'region': 'ascadian isles region',
                  'refs': [{'id': 'Strider', 'number': 1, 'position': [0.0, 0.0, 0.0]}]},
                 {'name': 'Guild', 'flags': 1, 'x': 0, 'y': 0, 'region': '',
                  'refs': [{'id': 'guide', 'number': 2, 'position': [5.0, 5.0, 5.0]}]},
                 {'name': 'Pelagiad', 'flags': 0, 'x': 3, 'y': 2, 'region': '', 'refs': []}]
        regions = {'ascadian isles region': 'Ascadian Isles Region'}
        towns = [('balmora', (-1000, -1000, 1000, 1000), (0.0, 0.0))]
        frames = {(3, 2): ('vf0007', [6144.0, 4096.0, 0.0])}
        rooms = {'some room': 'ri0123456789'}
        rows, left = prepare_travel.table(providers, SETTINGS, cells, regions, rooms, towns, frames)
        by = {(r['provider'], r['label']): r for r in rows}
        town = by[('strider', 'Ascadian Isles Region')]
        self.assertEqual(town['map'], 'balmora')
        self.assertFalse(town['interior'])
        region = by[('strider', 'Pelagiad')]
        self.assertEqual(region['map'], 'vf0007')
        self.assertEqual(region['price'], int((((8192 * 3 + 10) ** 2 + (8192 * 2 + 10) ** 2 + 50 ** 2) ** .5) / 4000))
        room = by[('guide', 'Some Room')]
        self.assertEqual((room['map'], room['interior'], room['price'], room['hours']), ('ri0123456789', True, 10, 0))
        self.assertEqual([(x['provider'], x['reason'].split(' ')[0]) for x in left], [('strider', 'exterior')])

    def test_text_matches_the_engine_format(self):
        row = {'provider': 'darvame hleran', 'interior': False, 'map': 'balmora', 'arrival': [1.0, 2.0, 3.0],
               'yaw': 90.0, 'source': [4.0, 5.0, 6.0], 'price': 5, 'hours': 1, 'label': 'Balmora'}
        text = prepare_travel.text([row], SETTINGS)
        self.assertEqual(text.splitlines(), ['AWT1|4000.000|16000.000|10',
                                             'D|darvame hleran|0|balmora|1.000|2.000|3.000|90.000|4.0|5.0|6.0|5|1|Balmora'])
        with self.assertRaises(ValueError):
            prepare_travel.text([dict(row, map='a-map-name-too-long')], SETTINGS)
        self.assertEqual(prepare_travel.clean_label('A|B\tC' + 'x' * 80), ('ABC' + 'x' * 80)[:47])

    def test_the_menu_holds_every_provider_of_the_masters(self):
        # the most destinations one provider has in the three masters is 4 (the menu's rows with Cancel)
        self.assertEqual(prepare_travel.ROWS_PER_PROVIDER, 4)
        self.assertIn('#define AW_TRAVEL_ROWS 4', (SRC / 'aw_travel.h').read_text(encoding='utf-8'))


class PointerTests(unittest.TestCase):
    """TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: the travel menu takes the pointer as the game's other windows do, and the
    status bars are not drawn behind it (the native checks: tests/aga_scene_test.c, aga_menu_test.c, aga_hud_test.c,
    aga_ui_test.c)."""

    @staticmethod
    def body(text, start):
        i = text.index(start)
        return text[i:text.index('\n}', i) + 2]

    def test_one_rectangle_rule_for_the_drawing_and_the_click(self):
        scene = (SRC / 'aw_scene.c').read_text(encoding='utf-8')
        draw = self.body(scene, 'int AW_TravelDraw(void) {')
        self.assertIn('travel_row_rect(i,&x,&y,&w,&h);', draw)
        self.assertIn('hover=travel_hover(NULL);', draw)
        self.assertNotIn('61+i*18', draw)   # the rows' places come from travel_row_rect alone
        hover = self.body(scene, 'static int travel_hover(const char **why){')
        self.assertIn('travel_row_rect(i,&x,&y,&w,&h);', hover)
        self.assertIn('AW_MenuPointer(&px,&py);', hover)   # the menus' pointer, never one of its own
        key = self.body(scene, 'int AW_TravelKey(int key) {')
        click = key.index('if(key==K_MOUSE1){')
        self.assertLess(click, key.index('if(key==K_ESCAPE || (key==K_ENTER && travel_choice==travel_count-1)){'))
        self.assertIn('travel_choice=row;travel_message=NULL;key=K_ENTER;', key)
        self.assertIn('if(aw_worldui_sound && AW_UIClickSound())(void)aw_worldui_sound("Menu Click");', key)
        # the pointer starts where the conversation's was
        self.assertIn('{int x,y;AW_WorldUIPointer(&x,&y);AW_MenuPointerPlace(x,y);}',
                      self.body(scene, 'static int travel_use(void) {'))

    def test_the_menus_pointer_over_the_box_and_no_hud_behind_it(self):
        menu = (SRC / 'aw_menu.c').read_text(encoding='utf-8')
        self.assertIn('if(AW_TravelDraw()){if(AW_TravelBoxUp())cursor_here();return;}', self.body(menu, 'void M_Draw(void){'))
        mouse = self.body(menu, 'void AW_MenuMouse(int dx,int dy){')
        # the duel's notice box (MULTIPLAYER-ARENA-DUEL-76) holds the pointer the same way, in the same early return
        self.assertLess(mouse.index('if(AW_TravelBoxUp() || pit_notice)return;'), mouse.index('row=mouse_row();'))
        hud = self.body((SRC / 'aw_ui.c').read_text(encoding='utf-8'), 'void AW_UIHud(void) {')
        self.assertLess(hud.index('AW_UIFill(0,r_refdef.vrect.y+r_refdef.vrect.height,vid.width,vid.height,black);'),
                        hud.index('if(AW_TravelBoxUp())return;'))
        self.assertLess(hud.index('if(AW_TravelBoxUp())return;'), hud.index('AW_UIBar('))
        sbar = self.body((SRC / 'aw_hud.c').read_text(encoding='utf-8'), 'void Sbar_Draw(void) {')
        self.assertIn('if(!AW_TravelBoxUp())AW_NpcLodDrawLabels();', sbar)
        # declared beside their makers and callers: quakedef.h is keyed by the CHIM world stages
        self.assertNotIn('AW_TravelBoxUp', (SRC / 'quakedef.h').read_text(encoding='utf-8'))

    def test_dbg_pointer_names_the_row_and_is_written_down(self):
        dialwin = (SRC / 'aw_dialwin.c').read_text(encoding='utf-8')
        report = self.body(dialwin, 'static void pointer_report(void){')
        self.assertIn('(window travel, key_dest %d)', report)
        self.assertIn('AW_TravelHoverReport();', report)
        self.assertIn('else if(!AW_WorldUIActive() && AW_TravelBoxUp())AW_MenuPointer(&x,&y);',
                      self.body(dialwin, 'static void pointer_command(void){'))
        self.assertIn('Travel hover: row %d', (SRC / 'aw_scene.c').read_text(encoding='utf-8'))
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('in a conversation, the inventory or the travel menu what is lit under it', catalogue)
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('in a conversation, the inventory or the travel menu what is lit under it', page)
        guide = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('`Travel hover: row 2 "Gnisis" (40 79 240 18)`', guide)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class RuleTests(unittest.TestCase):
    def test_rows_price_and_hours(self):
        # and dbg travel ride's row by its number or destination (DBG-TRAVEL-SERVICE-75, AW_TravelPick)
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_travel_test.c', [SRC / 'aw_travel_rules.c'],
                                               cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])


class WiringTests(unittest.TestCase):
    def test_engine_opens_the_services_by_record_id_and_keeps_the_town_ride(self):
        scene = (SRC / 'aw_scene.c').read_text(encoding='utf-8')
        self.assertIn('COM_FOpenFile("travel.txt",&f)', scene)
        self.assertIn('GetEdictFieldValue((edict_t *)e,"aw_source_id")', scene)
        # the old two-town ride stays (DON'T DELETE ANY METHOD), but a caravaner's own travel record comes first: the
        # town table's ride only for a strider with no row of his own (BALMORA-STRIDER-TOWN-TABLE-ONLY-75; before it
        # the town table was asked first and Seyda Neen's and Balmora's striders never offered their own destinations)
        self.assertIn('static int travel_town_ride(const edict_t *e) {', scene)
        self.assertIn('town->travel_npc', scene[scene.index('static int travel_town_ride('):])
        target = scene[scene.index('static edict_t *travel_target(void) {'):scene.index('static int travel_use(void)')]
        self.assertLess(target.index('travel_service(e)'), target.index('travel_town_ride(e)'))
        offers = scene[scene.index('int AW_SceneTravelOffers(edict_t *e) {'):scene.index('void AW_SceneTravelWith(')]
        self.assertLess(offers.index('travel_service(e)'), offers.index('travel_town_ride(e)'))
        use = scene[scene.index('static int travel_use(void)'):scene.index('static void travel_ride(int i)')]
        self.assertIn('if(!travel_service(e) && travel_town_ride(e)){', use)
        ride = scene[scene.index('static void travel_ride(int i)'):scene.index('int AW_TravelKey(int key)')]
        # paid only when the ride can start: the map and the Fast RAM check first, then the gold, then the clock
        self.assertLess(ride.index('AW_SceneEntryRefuse'), ride.index('AW_ItemAdd(&aw_state,"gold_001",-travel_price[i])'))
        self.assertLess(ride.index('AW_ItemAdd'), ride.index('AW_RestPass'))
        self.assertIn('load_scene(&r,0);', ride)
        self.assertIn('travel_rows_for=NULL;', scene[scene.index('static void load_scene('):])

    def test_the_fare_is_the_originals(self):
        # TRANSACTIONS-AS-ORIGINAL-75 (TRAVEL-FARE-NOT-AS-ORIGINAL-75, TRAVEL-MENU-AFTER-CONVERSATION-75,
        # TRAINING-TRAVEL-HOURS-NO-REST-75; OpenMW apps/openmw/mwgui/travelwindow.cpp lines 59-83 and 213-214): the
        # distance's price, then the followers who come along (the first rides free: AW_TravelFare, tests/aga_travel_test.c),
        # then the provider's barter offer at the disposition the conversation had when Travel was chosen; the ride's
        # hours slept. Before: the distance's price alone, the clock moved alone, and the conversation's change lost.
        scene = (SRC / 'aw_scene.c').read_text(encoding='utf-8')
        use = scene[scene.index('static int travel_use(void)'):scene.index('static void travel_ride(int i)')]
        cost, fare = use.index('AW_TravelCost(&travel_rows,i,player'), use.index('AW_TravelFare(travel_price[i],followers)')
        offer = use.index('AW_DialTravelOffers(e,travel_price,travel_rows.count)')
        self.assertLess(cost, fare)
        self.assertLess(fare, offer)
        self.assertIn('aw_mwscript_followers(svs.clients[0].edict,company,8)', use)
        ride = scene[scene.index('static void travel_ride(int i)'):scene.index('int AW_TravelKey(int key)')]
        self.assertIn('AW_RestPass(travel_hours[i]>720?720:travel_hours[i],1);', ride)
        self.assertNotIn('AW_ClockAdvance', ride)
        dial = (SRC / 'aw_dialwin.c').read_text(encoding='utf-8')
        # the offer's figures are kept at the Travel answer, before the window closes (the goodbye puts the talk's
        # change away), and used once by that provider's menu
        answer = dial[dial.index('if(list[r]==CODE_TRAVEL){'):]
        answer = answer[:answer.index('return;')]
        self.assertIn('if(!no){travel_offer_keep();travel_after=1;}', answer)
        keep = dial[dial.index('static void travel_offer_keep(void){'):dial.index('int AW_DialTravelOffers(')]
        self.assertIn('travel_offer.disposition=disposition;travel_offer.with=speaker;', keep)
        offers = dial[dial.index('int AW_DialTravelOffers('):]
        offers = offers[:offers.index('\n}\n')]
        self.assertIn('AW_DialBarterOffer(&table,fares[i],1,&travel_offer.player,&travel_offer.npc,', offers)
        self.assertIn('if(!e || e!=travel_offer.with)', offers)
        self.assertEqual(offers.count('memset(&travel_offer,0,sizeof(travel_offer));'), 2)
        # the training's two hours waited, not the clock alone (trainingwindow.cpp lines 222-223)
        train = dial[dial.index('static void train(int k){'):dial.index('static void travel_offer_keep(void){')]
        self.assertIn('AW_RestPass(2,0);', train)
        self.assertNotIn('AW_ClockAdvance', train)

    def test_built_into_the_engine_and_the_image(self):
        make = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_travel_rules.c aw_scene.c', make)
        aga = (ROOT / 'tools' / 'build_aga.py').read_text(encoding='utf-8')
        doors = aga[aga.index('def write_world_doors('):aga.index('def write_door_check(')]
        self.assertIn('prepare_travel.write(id1, args.data_files, rooms, towns, regions, room_offsets())', doors)

    def test_dbg_travel_presses_the_menus_own_keys(self):
        # DBG-TRAVEL-SERVICE-75: dbg travel ride and close press the travel menu's keys through Key_Event, as the
        # keyboard gives them; the row, the fare, the clock and the load stay the menu's own (AW_TravelKey, travel_ride):
        # the command never sets the row, opens or closes the menu, pays, moves the clock or loads a place itself
        scene = (SRC / 'aw_scene.c').read_text(encoding='utf-8')
        engine = ''.join(f.read_text(encoding='latin-1') for f in sorted(SRC.glob('*.c')))
        self.assertEqual(engine.count('Cmd_AddCommand("aw_travel"'), 1)
        self.assertIn('Cmd_AddCommand("aw_travel",travel_command);', scene)
        self.assertIn('static void travel_press(int key) {Key_Event(key,true);Key_Event(key,false);}', scene)
        command = scene[scene.index('static void travel_command(void) {'):scene.index('/* aw_debug_torch.c: the player')]
        for key in ('travel_press(K_DOWNARROW);', 'travel_press(K_ENTER);', 'travel_press(K_ESCAPE);'):
            self.assertIn(key, command)
        self.assertIn('AW_TravelPick(words,labels,i,why,sizeof(why))', command)
        for banned in ('travel_ride(', 'load_scene(', 'AW_ItemAdd(', 'AW_ClockAdvance(', 'travel_choice=', 'travel_open=',
                       'AW_TravelKey(', 'travel_use(', 'AW_SceneTeleport', 'teleport'):
            self.assertNotIn(banned, command)
        # a key reaches the menu only while it holds the keys: no press under the console or another window
        self.assertLess(command.index('if(key_dest!=key_menu){'), command.index('travel_press(K_ESCAPE);'))
        # each Down arrow checked, the fare checked against the row's price after Enter
        self.assertIn('travel_choice!=(before+1)%travel_count', command)
        self.assertIn('gold-AW_StateGet(&aw_state,AW_ITEM,"gold_001")!=price', command)

    def test_dbg_travel_written_down(self):
        rows = [r for r in (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').split('\n')
                if r.startswith('PLAYTESTING|travel|')]
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0].startswith('PLAYTESTING|travel|aw_travel|'))
        for word in ('status', 'ride ROW', 'close', 'Down arrow and Enter', 'never a teleport', 'done: or FAILED:'):
            self.assertIn(word, rows[0])
        self.assertIn('| `dbg travel` |', (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))
        dev = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('### Travelling by script', dev)
        self.assertIn('  - [Travelling by script](#travelling-by-script)', dev)
        for text in ('dbg autodialogue guided service:travel', 'waitfor screen menu timeout 10', 'dbg travel ride 1',
                     'waitfor line "travel: ride: done:" timeout 5', 'travel: ride: FAILED: no row 3: the menu has 1 destination'):
            self.assertIn(text, dev)
        self.assertIn('`dbg travel`', (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8'))

    def test_write_reads_only_the_masters_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                prepare_travel.read_masters(tmp)


if __name__ == '__main__':
    unittest.main()
