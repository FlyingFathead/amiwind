# SPDX-License-Identifier: GPL-3.0-only
"""'dbg aw nerevarine' (DBG-AW-ENDGAME-START-72): the script AW_EndgameStart read from the game's own records
(tools/mwscript/endgamestart.py, config/endgame-start.json) on small stand-ins of those records; the journals and the
results' INFO ids the game data reader keeps (tools/mwscript/gamedata.py); and the engine's route: New Game's own reset,
Hors after the census, the script started after AW_AfterCensus, the gear put on as the inventory window does, the
level-30 sheet, the arrival at the Facility Cavern's exit in the Lower Facility facing the first chamber's door. The
scene route's behaviour is tests/aga_scene_test.c's."""
import json
import re
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
from mwscript import endgamestart as E  # noqa: E402
from mwscript.gamedata import GameData, Script  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'

SCRIPTS = {
    'MoonAndStar': 'begin MoonAndStar\nshort pickedup\nif ( speech == 1 )\n\t"Azura Ring Light"->disable\n'
                   '\tJournal "A2_6_Incarnate" 50\n\tPCJoinFaction, Nerevarine\n\tStartScript All_Nerevarine\n'
                   '\taddtopic "Redoran Hortator"\nendif\nend',
    'All_Nerevarine': 'begin All_Nerevarine\nJournal B8_All_Nerevarine 50\nend All_Nerevarine',
    'wraithguardScript': 'begin wraithguardScript\nshort OnPCEquip\nset wraithguardEquipped to 1\nend',
    'EndGame': 'begin EndGame\nif ( GetJournalIndex C3_DestroyDagoth >= 50 )\nendif\nend',
}
CONFIG = {
    'script_blocks': [{'script': 'MoonAndStar', 'lines': ['"Azura Ring Light"->disable', 'Journal "A2_6_Incarnate" 50',
                                                          'PCJoinFaction, Nerevarine', 'StartScript All_Nerevarine',
                                                          'addtopic "Redoran Hortator"']}],
    'results': [{'info': '1389871372227023138', 'speaker': 'vivec_god', 'topic': 'business',
                 'lines': ['Journal "B8_MeetVivec" 50', 'player->additem "Wraithguard" 1',
                           'modFactionReaction Temple Nerevarine 10', 'wulf->enable'],
                 'dropped': ['ModDisposition 10']}],
    'items': [{'id': 'sunder', 'type': 'WEAP', 'count': 1},
              {'id': 'keening', 'type': 'WEAP', 'count': 1, 'placed': 261876},
              {'id': 'p_levitation_e', 'type': 'ALCH', 'count': 5}],
    'wear': ['wraithguard', 'sunder'],
    'unchanged': [{'journal': 'C3_DestroyDagoth', 'value': 0, 'read_by': ['EndGame']},
                  {'global': 'wraithguardEquipped', 'value': 0, 'read_by': ['wraithguardScript']}],
    'level': 30,
}
VIVEC = ';Vivec; CHOICE 8; ; \r\nJournal "B8_MeetVivec" 50\r\nplayer->additem "Wraithguard" 1\r\n' \
        'modFactionReaction Temple Nerevarine 10\r\nwulf->enable\r\nModDisposition 10'


class Data:
    """The parts of mwscript.gamedata.GameData the generator reads."""

    def __init__(self):
        self.scripts = {k.casefold(): Script(k, 'Morrowind.esm', v, len(v), len(v), {}, []) for k, v in SCRIPTS.items()}
        self.globals = {'wraithguardequipped': ('s', 0.0, 'wraithguardEquipped')}
        self.bases = {'sunder': ('WEAP', 'ouch_sunder'), 'keening': ('WEAP', 'ouch_keening'),
                      'wraithguard': ('ARMO', 'wraithguardscript'), 'p_levitation_e': ('ALCH', ''),
                      'azura ring light': ('LIGH', ''), 'wulf': ('NPC_', '')}
        self.object_refs = {'keening': [261876], 'azura ring light': [251180], 'wulf': [468996]}
        self.records = {'FACT': {'temple': [], 'nerevarine': []}}
        self.topics = {'redoran hortator': 'Redoran Hortator', 'business': 'business'}
        self.journals = {'a2_6_incarnate': ('A2_6_Incarnate', {0, 50}), 'b8_meetvivec': ('B8_MeetVivec', {1, 50, 55}),
                         'c3_destroydagoth': ('C3_DestroyDagoth', {0, 50})}
        self.result_infos = {'1389871372227023138': ('business', 'vivec_god', VIVEC)}
        self.cells = ['dagoth ur, lower facility']
        self.exteriors = {(2, 8): ('Dagoth Ur', 'red mountain region')}


class Generated(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text, cls.report = E.generate(Data(), CONFIG)
        cls.lines = cls.text.splitlines()

    def test_framed_and_run_once(self):
        self.assertEqual(self.lines[0], 'begin AW_EndgameStart')
        self.assertEqual(self.lines[-2:], ['StopScript AW_EndgameStart', 'end AW_EndgameStart'])

    def test_the_game_s_own_statements_in_order(self):
        body = [l for l in self.lines[2:-2]]
        self.assertEqual(body[:9], ['"Azura Ring Light"->disable', 'Journal "A2_6_Incarnate" 50',
                                    'PCJoinFaction, Nerevarine', 'StartScript All_Nerevarine',
                                    'addtopic "Redoran Hortator"', 'Journal "B8_MeetVivec" 50',
                                    'player->additem "Wraithguard" 1', 'modFactionReaction Temple Nerevarine 10',
                                    'wulf->enable'])
        self.assertNotIn('ModDisposition 10', self.lines)        # the speaker's own, dropped
        self.assertFalse(any('pickedup' in l or 'speech' in l for l in self.lines))

    def test_items_given_and_their_placement_switched_off(self):
        self.assertIn('player->AddItem "sunder" 1', self.lines)
        self.assertLess(self.lines.index('player->AddItem "keening" 1'), self.lines.index('"keening"->Disable'))
        self.assertIn('player->AddItem "p_levitation_e" 5', self.lines)
        self.assertFalse(any('"sunder"->Disable' in l for l in self.lines))   # carried by Dagoth Vemyn, not placed

    def test_the_report_names_every_record(self):
        rows = self.report['statements']
        self.assertEqual(rows[0]['reference'], 251180)
        vivec = [r for r in rows if r['source'].startswith('INFO 1389871372227023138')]
        self.assertEqual([r['kind'] for r in vivec], ['journal', 'additem', 'modfactionreaction', 'enable'])
        self.assertEqual(vivec[0]['journal'], 'B8_MeetVivec')
        self.assertEqual(vivec[0]['index'], 50)
        self.assertEqual(vivec[-1]['reference'], 468996)
        self.assertEqual([u.get('journal') or u.get('global') for u in self.report['unchanged']],
                         ['C3_DestroyDagoth', 'wraithguardEquipped'])

    def test_anything_the_game_data_lacks_stops_the_build(self):
        def broken(change):
            cfg = json.loads(json.dumps(CONFIG))
            change(cfg)
            with self.assertRaises(ValueError):
                E.generate(Data(), cfg)
        broken(lambda c: c['script_blocks'][0].update(script='NoSuchScript'))
        broken(lambda c: c['script_blocks'][0]['lines'].append('Journal "A2_6_Incarnate" 60'))   # not the script's
        broken(lambda c: c['results'][0].update(info='999'))
        broken(lambda c: c['results'][0].update(speaker='fargoth'))
        broken(lambda c: c['results'][0].update(dropped=[]))            # a statement neither kept nor dropped
        broken(lambda c: c['results'][0]['dropped'].append('ModDisposition 10'.replace('10', '99')))
        broken(lambda c: c['results'][0]['lines'].remove('wulf->enable'))
        broken(lambda c: c['items'].append({'id': 'no_such_item', 'type': 'WEAP', 'count': 1}))
        broken(lambda c: c['items'].append({'id': 'sunder', 'type': 'ARMO', 'count': 1}))
        broken(lambda c: c['items'][1].update(placed=1))
        broken(lambda c: c['wear'].append('keening_two'))
        broken(lambda c: c['unchanged'].append({'journal': 'B8_MeetVivec', 'value': 0, 'read_by': []}))   # written
        broken(lambda c: c['unchanged'][1].update(value=1))
        broken(lambda c: c['unchanged'][0]['read_by'].append('wraithguardScript'))

    def test_a_statement_kept_is_of_a_player_facing_kind_with_names_that_exist(self):
        data = Data()
        with self.assertRaises(ValueError):
            E.check_statement(data, 'ModDisposition 10', 'test')
        with self.assertRaises(ValueError):
            E.check_statement(data, 'Journal "B8_MeetVivec" 60', 'test')          # no such stage
        with self.assertRaises(ValueError):
            E.check_statement(data, 'modFactionReaction Temple Nobody 1', 'test')
        with self.assertRaises(ValueError):
            E.check_statement(data, '"nobody"->Enable', 'test')
        with self.assertRaises(ValueError):
            E.check_statement(data, 'fargoth->AddItem "sunder" 1', 'test')       # not the player
        data.object_refs['wulf'].append(1)
        with self.assertRaises(ValueError):
            E.check_statement(data, 'wulf->enable', 'test')                    # placed twice: which one
        self.assertEqual(E.check_statement(data, 'ShowMap "Dagoth Ur"', 'test'), ('showmap', {'cell': 'Dagoth Ur'}))

    def test_inject_adds_it_once_and_leaves_data_without_the_main_quest(self):
        data = Data()
        self.assertIsNotNone(E.inject(data, CONFIG))
        self.assertIn('aw_endgamestart', data.scripts)
        empty = Data()
        empty.scripts = {}
        self.assertIsNone(E.inject(empty, CONFIG))


def _record(tag, subs, flags=0):
    payload = b''.join(t.encode() + struct.pack('<I', len(d)) + d for t, d in subs)
    return tag.encode() + struct.pack('<III', len(payload), 0, flags) + payload


def _info(inam, index=0, speaker=b'', result=b''):
    subs = [('INAM', inam + b'\0'), ('DATA', struct.pack('<iibbbb', 0, index, 0, 0, 0, 0))]
    if speaker:
        subs.append(('ONAM', speaker + b'\0'))
    if result:
        subs.append(('BNAM', result))
    return _record('INFO', subs)


class GameDataReader(unittest.TestCase):
    def test_journal_stages_and_result_ids(self):
        raw = b''.join([
            _record('DIAL', [('NAME', b'B8_MeetVivec\0'), ('DATA', b'\x04')]),
            _info(b'11', 50), _info(b'12', 55),
            _record('INFO', [('INAM', b'14\0'), ('DATA', struct.pack('<iibbbb', 0, 60, 0, 0, 0, 0)),
                             ('DELE', b'\0\0\0\0')]),
            _record('DIAL', [('NAME', b'business\0'), ('DATA', b'\x00')]),
            _info(b'13', 0, b'vivec_god', b'Journal "B8_MeetVivec" 50\r\nplayer->additem "Wraithguard" 1'),
        ])
        data = GameData()
        data._master('Morrowind.esm', raw)
        self.assertEqual(data.journals, {'b8_meetvivec': ('B8_MeetVivec', {50, 55})})   # the deleted 60 left out
        self.assertEqual(data.result_infos, {'13': ('business', 'vivec_god',
                                                    'Journal "B8_MeetVivec" 50\r\nplayer->additem "Wraithguard" 1')})
        self.assertEqual(data.topics, {'business': 'business'})
        self.assertIn(('vivec_god', 'Journal "B8_MeetVivec" 50\r\nplayer->additem "Wraithguard" 1'), data.results)


class ShippedConfig(unittest.TestCase):
    def setUp(self):
        self.cfg = E.load_config()

    def test_the_engine_wears_what_the_config_lists(self):
        host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8')
        table = host[host.index('static const char *const endgame_wear[]={'):]
        table = table[:table.index('};')]
        self.assertEqual(re.findall(r'"([^"]+)"', table), self.cfg['wear'])
        self.assertEqual(self.cfg['wear'][0], 'wraithguard')       # first: wraithguardScript before Sunder's sting
        given = {i['id'] for i in self.cfg['items']} | {'wraithguard'}
        self.assertTrue(set(self.cfg['wear']) <= given)

    def test_the_place_and_the_level_are_the_engine_s(self):
        scene = (SRC / 'aw_scene.c').read_text(encoding='utf-8')
        place = self.cfg['place']
        self.assertIn('#define ENDGAME_CAVERN "%s"' % place['chamber_map'], scene)
        self.assertIn('#define ENDGAME_CAVERN_EXIT %du' % place['arrival_of_door'], scene)
        self.assertIn('#define ENDGAME_LEVEL %d' % self.cfg['level'], scene)
        self.assertEqual(place['room_map'], 'ri504cc05f5e')
        # a dict with both "cell" and "map" is a scene listing to tools/cell_progress.py our_maps (test_room_batches)
        self.assertFalse('cell' in place and 'map' in place)

    def test_the_shipped_config_gives_vivec_s_gift_and_keeps_the_ending_open(self):
        vivec = [r for r in self.cfg['results'] if r['speaker'] == 'vivec_god']
        self.assertIn('player->additem "Wraithguard" 1', vivec[0]['lines'])
        self.assertIn('Journal "B8_MeetVivec" 55', vivec[1]['lines'])
        self.assertFalse(any('C3_DestroyDagoth' in l for r in self.cfg['results'] for l in r['lines']))
        self.assertEqual({u.get('journal') or u.get('global') for u in self.cfg['unchanged']},
                         {'C3_DestroyDagoth', 'HeartDestroyed', 'DestroyBlight', 'wraithguardEquipped'})
        self.assertTrue({'sunder', 'keening', 'moon_and_star', 'p_levitation_e'} <=
                        {i['id'] for i in self.cfg['items']})


class Engine(unittest.TestCase):
    def test_the_command_resets_presets_starts_and_goes_to_the_door(self):
        scene = (SRC / 'aw_scene.c').read_text(encoding='utf-8')
        start = scene[scene.index('static void nerevarine_start(aw_scene_link_t *door)'):]
        start = start[:start.index('\n}\n')]
        order = [start.index(s) for s in ('aw_game_reset(1)', 'AW_CharacterHorsCensus()', 'AW_MwscriptAfterCensus()',
                                          'AW_MwscriptEndgameStart()', 'AW_LevelupEndgame(ENDGAME_LEVEL)',
                                          'load_scene(door,1)')]
        self.assertEqual(order, sorted(order))
        door = scene[scene.index('static int endgame_door(aw_scene_link_t *out)'):]
        door = door[:door.index('\n}\n')]
        self.assertIn('links[i].reference==ENDGAME_CAVERN_EXIT', door)
        self.assertIn('out->yaw=out->yaw>=180?out->yaw-180:out->yaw+180;', door)     # turned round: facing the door
        self.assertIn('Cmd_AddCommand("aw_debug_nerevarine",nerevarine_command);', scene)
        self.assertIn('if(nerevarine_after_start){nerevarine_after_start=0;Cbuf_AddText("aw_debug_nerevarine\\n");}',
                      scene)

    def test_the_script_starts_after_the_census_one_and_the_gear_goes_on_as_the_window_puts_it(self):
        host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8')
        tick = host[host.index('void AW_MwscriptTick(float dt)'):]
        self.assertLess(tick.index('after_census_start();'), tick.index('endgame_start();'))
        put_on = host[host.index('static int endgame_put_on(const char *id)'):]
        put_on = put_on[:put_on.index('\n}\n')]
        order = [put_on.index(s) for s in ('AW_InventoryCanEquip(&item)', 'equip_script(&item,0)',
                                           'AW_InventoryEquip(&aw_state,&item)', 'equip_script(&item,1)')]
        self.assertEqual(order, sorted(order))
        start = host[host.index('static void endgame_start(void)'):]
        self.assertIn('if(new_game_pending)return;', start[:start.index('\n}\n')])
        self.assertIn('endgame_row=-1;endgame_wait=0;}', host)                       # New Game drops it

    def test_the_gear_waits_for_the_player_s_body(self):
        # v0.0.72-dev6: the gear went on in the tick the script's items arrived, before the body's parts were loaded
        # again after Hors's race; AW_InventoryCanEquip refuses a weapon or a shield until AW_ViewEquipmentReady, so
        # Sunder and the tower shield were "not put on" (9 of 11 worn) and the body was assembled two frames later
        inventory = (SRC / 'aw_inventory.c').read_text(encoding='utf-8')
        can = inventory[inventory.index('int AW_InventoryCanEquip(const aw_inventory_item_t *item){'):]
        self.assertIn('return AW_ViewEquipmentReady();', can[:can.index('\n}\n')])
        host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8')
        start = host[host.index('static void endgame_start(void)'):]
        start = start[:start.index('\n}\n')]
        wait = 'if(!AW_ViewEquipmentReady() && ++endgame_body<ENDGAME_BODY_TICKS){endgame_wait=1;return;}'
        self.assertIn(wait, start)
        self.assertLess(start.index('carried<ENDGAME_WEAR'), start.index(wait))
        self.assertLess(start.index(wait), start.index('AW_CombatEquipmentStore();'))
        self.assertLess(start.index(wait), start.index('endgame_put_on(endgame_wear[i])'))
        self.assertIn('#define ENDGAME_BODY_TICKS 600', host)
        self.assertIn('endgame_body=0;endgame_row=-1;endgame_wait=0;}', host)       # New Game drops the wait too

    def test_gains_past_the_queue_still_run_their_scripts(self):
        # SCRIPT-GAINS-PAST-QUEUE-LOST-72: the debug start's script gives 29 items in one run; the gains past the
        # 8 the OnPCAdd queue holds were dropped, so Keening's and Sunder's carried scripts (ouch_keening, ouch_sunder,
        # which write C0_Act_C) never started before the next map change
        host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8')
        added = host[host.index('static void item_added(const char *id,int32_t count){'):]
        added = added[:added.index('\n}\n')]
        self.assertNotIn('npcadd>=PCADD_QUEUE)return;', added)
        self.assertIn('if(npcadd>=PCADD_QUEUE){pcadd_past=1;return;}', added)
        flush = host[host.index('static void pcadd_flush(void){'):]
        flush = flush[:flush.index('\n}\n')]
        self.assertIn('if(pcadd_past){pcadd_past=0;pcadd_overflows++;carried_sync();}', flush)
        self.assertLess(flush.index('npcadd=0;last_taken=0;'), flush.index('carried_sync();'))
        sync = host[host.index('static void carried_sync(void){'):]
        sync = sync[:sync.index('\n}\n')]
        self.assertIn('AW_MwvmScriptAttached(script))continue;', sync)            # a running one is not doubled
        self.assertIn('pcadd_overflows', host[host.index('carried item scripts: %lu started'):][:400])

    def test_the_sheet_follows_the_debug_commands_rules(self):
        text = (SRC / 'aw_levelup.c').read_text(encoding='utf-8')
        sheet = text[text.index('int AW_LevelupEndgame(int level)'):]
        sheet = sheet[:sheet.index('\n}\n')]
        order = [sheet.index(s) for s in ('AW_LevelupMax(', 'AW_LevelupSetLevel(', 'AW_LevelupRestore(')]
        self.assertEqual(order, sorted(order))

    def test_the_builder_injects_it_and_keys_its_config(self):
        text = (ROOT / 'tools' / 'prepare_mwscript.py').read_text(encoding='utf-8')
        self.assertIn("'endgame-start.json': sha(ENDGAME_START)", text)
        self.assertLess(text.index('after = after_census(data)'), text.index('endgame = endgame_start(data)'))
        self.assertLess(text.index('endgame = endgame_start(data)'), text.index('compile_program(data, mapper'))

    def test_the_session_starts_with_the_command_alone_and_walks_into_the_chamber(self):
        import journey_smoke as js
        path = ROOT / 'tests' / 'sessions' / 'endgame_start.txt'
        self.assertEqual(js.main(['check', str(path)]), 0)
        journey = js.parse(path.read_text(encoding='utf-8'))
        lines = journey['parts'][0]['lines']
        commands = [l for l in lines if l.startswith('cmd ') and not l.startswith('cmd echo ')]
        self.assertEqual(commands[:4], ['cmd developer 1', 'cmd dbg all on', 'cmd dbg headlamp off',
                                        'cmd dbg aw nerevarine'])
        # nothing given, raised, set or moved by hand: the command alone makes the character and the place
        for word in ('dbg give', 'dbg maxstats', 'dbg setlvl', 'dbg tp', 'journal ', 'setglobal', 'aw_view', 'noclip'):
            self.assertFalse(any(word in l for l in lines), word)
        walk = lines[lines.index('aimed 257763 10'):]
        self.assertEqual(walk[1:3], ['key e', 'waitfor map 90 ri71c3339d8b'])
        text = path.read_text(encoding='utf-8')
        self.assertIn('expect alive 258093 in list_cavern', text)
        # the kept index of B5_RedoranHort after its 70, 50, 60 is 70 (a lower Journal only dates its entry); the
        # v0.0.72-dev6 session wanted 60
        self.assertIn('expect j_redoran == 70', text)
        self.assertNotIn('expect j_redoran == 60', text)
        # god mode against the Lower Facility's ash vampire, off only for the four seconds of Wraithguard's check, read
        # in the first chamber after the door
        self.assertLess(lines.index('cmd dbg aw nerevarine'), lines.index('cmd dbg god on'))
        check = lines.index('cmd dbg god off')
        self.assertLess(lines.index('waitfor map 90 ri71c3339d8b'), check)
        self.assertEqual(lines[check + 1:check + 2], ['wait 4'])
        self.assertTrue(any(l == 'cmd dbg god on' for l in lines[check:]))

    def test_the_console_routes_it(self):
        rows = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
        self.assertTrue(any(r.split('|')[1:3] == ['aw nerevarine', 'aw_debug_nerevarine'] for r in rows if '|' in r))


class FullSession(unittest.TestCase):
    """tests/sessions/endgame_full.txt as the v0.0.72-dev6 run showed it must be: the session's own faults, not the game's.
    Step 9 recorded the entrance floor while the bridge and Akulakhan lie past the chamber's draw distance from there;
    step 10 started the walk out 23 s after the crank, into the inner doors turning back; step 12 used the cavern's cell
    door in noclip, where no load door takes the focus (aw_scene.c door_along: walking only)."""

    @classmethod
    def setUpClass(cls):
        cls.path = ROOT / 'tests' / 'sessions' / 'endgame_full.txt'
        cls.steps, current = {}, None
        for raw in cls.path.read_text(encoding='utf-8').splitlines():
            line = raw.strip()
            if not line or line.startswith('#'):
                continue
            if line.startswith('step '):
                current = cls.steps.setdefault(int(line.split()[1]), [])
            elif current is not None:
                current.append(line)

    def test_it_parses(self):
        import journey_smoke as js
        self.assertEqual(js.main(['check', str(self.path)]), 0)

    def test_the_end_is_walked_into_and_the_collapse_followed_within_the_draw_distance(self):
        end = self.steps[9]
        trigger = end.index('cmd dbg unstuck')
        seen = end.index('saw 20 dagoth_ur_2 is dead')
        self.assertLess(end.index('mark'), trigger)
        self.assertLess(trigger, seen)
        self.assertNotIn('cmd noclip', end[trigger:seen])                       # the detector's trigger is walked
        self.assertEqual(end[seen + 1], 'cmd noclip')
        views = [l for l in end[seen:end.index('recstop')] if l.startswith('cmd aw_view ')]
        self.assertIn('cmd aw_view -1 420 60 270 25', views)                    # above the bridge, looking down at it
        self.assertIn('cmd aw_view -250 950 -100 0 -10', views)                 # a part of Akulakhan moves in here
        self.assertNotIn('cmd aw_view -24 320 480 90 35', views)                # the entrance floor
        self.assertGreaterEqual(sum(int(l.split()[1]) for l in end[seen:end.index('recstop')]
                                    if l.startswith('wait ')), 27)              # Akulakhan's Death1, 26.6 s

    def test_the_walk_out_goes_through_the_revolving_drum_as_in_the_original(self):
        # Akula_innerdoors: the drum covers the north half closed and the south half open (9 s to 20 s after the
        # crank), then turns back until 29 s: in to its middle while it stands open, out south once it has turned back
        crank = self.steps[10]
        use = crank.index('key e')
        north = crank.index('probe walk_north aw_view walk -24 300')
        open_read = crank.index('probe inner_a_open akula_door00->getangle z')
        walk_in = crank.index('probe walk_drum aw_view walk -22 256')
        back = crank.index('probe inner_a_back akula_door00->getangle z')
        walk_out = crank.index('probe walk_out aw_view walk -24 236')
        self.assertEqual(north, use + 1)
        self.assertLess(north, open_read)
        self.assertEqual(walk_in, open_read + 1)                 # the walk in starts at once after the open read
        self.assertLess(walk_in, back)
        self.assertEqual(walk_out, back + 1)

        def waited(a, b):
            return sum(int(l.split()[1]) for l in crank[a:b] if l.startswith('wait '))
        # open by 9 s, still open (before 20 s) when the walk in ends, turned back (29 s) before the walk out
        self.assertGreaterEqual(waited(use, open_read), 9)
        self.assertLess(waited(use, walk_in) + 3, 20)
        self.assertGreaterEqual(waited(use, back), 29)
        self.assertIn('expect inner_a_back >= inner_a_before-10', crank)
        self.assertIn('expect has walk_out Walk to: reached', crank)
        self.assertNotIn('probe walk_out aw_view walk -30 236', crank)        # the dev6 walk straight through

    def test_the_cell_door_is_used_on_foot(self):
        door = self.steps[12]
        before = door[:door.index('key e')]
        self.assertEqual(before.count('cmd noclip'), 1)
        stand = before.index('probe door_stand dbg unstuck')
        self.assertLess(before.index('cmd noclip'), stand)
        self.assertLess(stand, before.index('probe door_walk aw_view walk 1196 969'))
        self.assertIn('expect has door_aim focus the load door', before)


if __name__ == '__main__':
    unittest.main()
