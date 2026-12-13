# SPDX-License-Identifier: GPL-3.0-only
"""'dbg aw hors' (DBG-HORS-AFTER-CENSUS-67) and, since DBG-HORS0-SCRIPTED-STATE-73, 'dbg aw hors 0': the script
AW_AfterCensus read from the game's own chargen scripts (tools/mwscript/aftercensus.py, config/after-census.json) on
small stand-ins of those scripts; the message box check run on its result (DBG-HORS-TUTORIAL-BOX-LEFT-72: no box of
the opening shows on its own afterwards); and the engine's route: New Game's own reset, Hors, the script started after
the new game's own start, the arrival at the census exit door, or for the 0 form at Seyda Neen's centre."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
from mwscript import aftercensus as A  # noqa: E402
from mwscript.gamedata import Script  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'

SCRIPTS = {
    'CharGenClassNPC': 'begin CharGenClassNPC\nshort state\nfloat timer\nif ( state == 0 )\n"CharGen Boat"->Disable\n'
                       'DisablePlayerControls\nset state to 10\nelseif ( state == 10 )\nEnableClassMenu\n'
                       'set state to 17\nelseif ( state == 17 )\nset timer to 0\nEnableStatsMenu\n'
                       'EnablePlayerControls\nStartScript RaceCheck\nset state to -1\nendif\nend',
    'CharGenStatsSheet': 'begin CharGenStatsSheet\nshort state\nshort OnPCAdd\nif ( OnPCAdd == 1 )\n'
                         'EnableInventoryMenu\nset state to 20\nendif\nend',
    'CharGenDoorGuardTalker': 'begin CharGenDoorGuardTalker\nshort done\n"CharGen Door Hall"->Unlock\n'
                              '"CharGen Door Hall"->PlaySound3D, "Open Lock"\nenableplayerfighting\nset done to 1\nend',
    # the dagger as the game writes it: no hint once CharGenState is -1, the take passed on; its equip hint only during
    # the registration
    'CharGenDagger': 'begin CharGenDagger\nshort done\nshort OnPCEquip\nif ( CharGenState == -1 )\n'
                     'if ( OnActivate == 1 )\nActivate\nreturn\nendif\nendif\nif ( OnActivate == 1 )\nif ( done == 0 )\n'
                     'MessageBox "equip hint" "Ok"\nset done to 1\nendif\nActivate\nendif\nif ( OnPCEquip == 1 )\n'
                     'if ( CharGenState != -1)\nif ( done == 1 )\nMessageBox "swing hint" "Ok"\nset done to 2\nendif\n'
                     'endif\nendif\nend',
    'CharGenFatigueBarrel': 'begin CharGenFatigueBarrel\nshort done\nif ( menumode == 1)\nreturn\nendif\n'
                            'if ( done == 0 )\nif ( GetDistance, Player < 400 )\nenablemapmenu\n'
                            'MessageBox "map hint", "Ok"\nEnablePlayerJumping\nset done to 1\nendif\nendif\nend',
    'CharGen_ring_keley': 'begin CharGen_ring_keley\nshort state\nshort OnPCAdd\nif ( CharGenState == -1 )\nreturn\n'
                          'endif\nif ( OnPCAdd == 1 )\nif ( State == 0 )\nEnableMagicMenu\nMessageBox "magic hint" "Ok"\n'
                          'set state to 10\nreturn\nendif\nendif\nif ( state == 10 )\nMessageBox "cast hint" "Ok"\n'
                          'set state to 30\nendif\nend',
    'CharGenDoorEnterCaptain': 'begin CharGenDoorEnterCaptain\nshort done\nif (done == 1)\nreturn\nendif\n'
                               'if ( OnActivate == 1 )\nif ( player->GetItemCount, "ring_keley" < 1 )\n'
                               'MessageBox "ring hint" "Ok"\nelse\nset done to 1\nActivate\nendif\nendif\nEnd',
    'CharGenDialogueMessage': 'begin CharGenDialogueMessage\nshort done\nshort state\nif ( menumode == 1)\nreturn\n'
                              'endif\nif ( done == 0 )\nif ( GetDistance, Player < 300 )\nif ( Xbox == 1 )\n'
                              'MessageBox "talk hint, pad" "Ok"\nelse\nMessageBox "talk hint" "Ok"\nendif\n'
                              'set done to 1\nendif\nendif\nend',
    'CharGenDoorExitCaptain': 'begin CharGenDoorExitCaptain\nshort done\nset done to 1\nset CharGenState to -1\n'
                              'enablemapmenu ; safety\nend',
    # the street door's journal hint: the last box of the opening, as the player walks out
    'CharGenJournalMessage': 'begin CharGenJournalMessage\nshort done\nif ( menumode == 1)\nreturn\nendif\n'
                             'if ( done == 0 )\nif ( GetDistance, Player < 300 )\nMessageBox "journal hint, '
                             'on your own now" "Ok"\nset done to 1\nendif\nendif\nend CharGenJournalMessage',
}
# off the path: the bed's hint (on the player's use only) and the back room's pick-up hints (registration only)
SIDE_SCRIPTS = {
    'CharGenBed': 'begin CharGenBed\nshort done\nif ( MenuMode == 1 )\nreturn\nendif\nif ( OnActivate == 1 )\n'
                  'if ( done == 0 )\nMessageBox "bed hint" "Ok"\nEnableRest\nset done to 1\nreturn\nendif\n'
                  'ShowRestMenu\nendif\nend',
    'CharGenStuffRoom': 'begin CharGenStuffRoom\nshort MessageState\nif ( MenuMode == 1 )\nreturn\nendif\n'
                        'if ( CharGenState == -1 )\nreturn\nendif\nif ( MessageState == 0)\nif ( GetStandingPC == 1)\n'
                        'MessageBox "dagger hint" "Ok"\nset MessageState to 1\nendif\nendif\nend CharGenStuffRoom',
    # a hint of another town: not where the path goes, never checked
    'FarHint': 'begin FarHint\nshort done\nif ( done == 0 )\nMessageBox "far hint" "Ok"\nset done to 1\nendif\nend',
}
CONFIG = {'scripts': list(SCRIPTS), 'local_values': {}, 'speaker': 'chargen captain', 'skip_functions': ['showmap'],
          'window_openers': ['enableclassmenu']}
OFFICE = 'Seyda Neen, Census and Excise Office'
COURTYARD = (-2, -9)                   # the exterior cell of the courtyard barrel, the captain's door and the street door
# (record id, type, script, place: the office or an exterior cell)
PLACED = [('chargen class', 'NPC_', 'CharGenClassNPC', OFFICE), ('chargen statssheet', 'BOOK', 'CharGenStatsSheet', OFFICE),
          ('chargen door guard', 'NPC_', 'CharGenDoorGuardTalker', OFFICE),
          ('chargen dagger', 'WEAP', 'CharGenDagger', OFFICE),
          ('chargen barrel fatigue', 'CONT', 'CharGenFatigueBarrel', COURTYARD),
          ('chargen door captain', 'DOOR', 'CharGenDoorEnterCaptain', COURTYARD),
          ('chargen captain', 'NPC_', 'CharGenDialogueMessage', OFFICE),
          ('CharGen Exit Door', 'DOOR', 'CharGenDoorExitCaptain', OFFICE),
          ('chargendoorjournal', 'DOOR', 'CharGenJournalMessage', COURTYARD),
          ('CharGen_Bed', 'ACTI', 'CharGenBed', OFFICE), ('chargen stuff room', 'ACTI', 'CharGenStuffRoom', OFFICE),
          ('far hint', 'ACTI', 'FarHint', (5, 5))]


class Data:
    """The parts of mwscript.gamedata.GameData the generator reads."""

    def __init__(self):
        self.scripts = {k.casefold(): Script(k, 'Morrowind.esm', v, len(v), len(v), {}, [])
                        for k, v in list(SCRIPTS.items()) + list(SIDE_SCRIPTS.items())}
        self.globals = {'chargenstate': ('s', 0, 'CharGenState'), 'xbox': ('s', 0, 'Xbox')}
        self.bases = {i.casefold(): (t, s.casefold()) for i, t, s, _ in PLACED}
        self.bases['ring_keley'] = ('CLOT', 'chargen_ring_keley')
        self.references = [{'id': i, 'reference': n, 'script': s.casefold(), 'interior': isinstance(place, str),
                            'cell': place} for n, (i, _, s, place) in enumerate(PLACED, 1)]
        self.holder_refs = [{'reference': 172851, 'id': 'chargen barrel fatigue', 'type': 'CONT', 'interior': False,
                             'cell': COURTYARD}]
        self.holdings = {'chargen barrel fatigue': ['ring_keley']}
        self.results = {
            ('chargen captain', ';if pc does not have stats sheet'): None,
            ('chargen captain', 'player->removeitem "chargen statssheet", 1\r\nset state to -1'): None,
            ('chargen captain', 'Journal, "A1_1_FindSpymaster", 1\r\nplayer->AddItem, "bk_a1_1_caiuspackage", 1\r\n'
                                'player->Additem, "Gold_001", 87\r\naddtopic "Caius Cosades"'): None,
            ('chargen captain', 'ShowMap Balmora'): None,
            ('fargoth', 'player->AddItem "something" 1'): None}


class Generated(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text, cls.report = A.generate(Data(), CONFIG)
        cls.lines = cls.text.splitlines()

    def test_framed_and_run_once(self):
        self.assertEqual(self.lines[0], 'begin AW_AfterCensus')
        self.assertEqual(self.lines[-2:], ['StopScript AW_AfterCensus', 'end AW_AfterCensus'])

    def test_the_release_value_of_chargenstate(self):
        self.assertIn('set CharGenState to -1', self.lines)

    def test_locals_end_where_the_scripts_end(self):
        for line in ('set "chargen class".state to -1', 'set "chargen door guard".done to 1',
                     'set "chargen captain".done to 1', 'set "CharGen Exit Door".done to 1'):
            self.assertIn(line, self.lines)
        self.assertFalse(any('timer' in l or 'OnPCAdd' in l for l in self.lines))      # ends at 0; the engine's own
        self.assertFalse(any('"chargen dagger".' in l or 'ring_keley".' in l for l in self.lines))   # items: with them

    def test_lasting_switches_on_and_the_windows_left_out(self):
        for word in ('EnableStatsMenu', 'EnablePlayerControls', 'EnableInventoryMenu', 'enableplayerfighting',
                     'EnableMagicMenu', 'enablemapmenu'):
            self.assertIn(word, self.lines)
        self.assertNotIn('EnableClassMenu', self.lines)
        self.assertNotIn('DisablePlayerControls', self.lines)                      # the later Enable is the last word
        self.assertEqual(self.report['switches_left_off'], [])

    def test_doors_objects_and_script_starts(self):
        self.assertIn('"CharGen Door Hall"->Unlock', self.lines)
        self.assertIn('"CharGen Boat"->Disable', self.lines)
        self.assertIn('StartScript RaceCheck', self.lines)
        self.assertFalse(any('PlaySound3D' in l for l in self.lines))

    def test_the_dagger_taken_the_papers_handed_in_the_ring_by_its_container(self):
        self.assertIn('player->AddItem "chargen dagger" 1', self.lines)
        self.assertIn('"chargen dagger"->Disable', self.lines)
        self.assertIn('"chargen statssheet"->Disable', self.lines)
        self.assertFalse(any('AddItem "chargen statssheet"' in l or 'removeitem "chargen statssheet"' in l
                             for l in self.lines))
        self.assertFalse(any('ring_keley' in l for l in self.lines))
        self.assertIn('ring_keley', json.dumps(self.report['taken_elsewhere']))

    def test_the_speakers_results_run_as_he_runs_them(self):
        for line in ('set "chargen captain".state to -1', 'Journal, "A1_1_FindSpymaster", 1',
                     'player->AddItem, "bk_a1_1_caiuspackage", 1', 'player->Additem, "Gold_001", 87',
                     'addtopic "Caius Cosades"'):
            self.assertIn(line, self.lines)
        self.assertFalse(any('ShowMap' in l or 'something' in l for l in self.lines))

    def test_missing_game_data_stops_the_build(self):
        with self.assertRaises(ValueError):
            A.generate(Data(), dict(CONFIG, scripts=CONFIG['scripts'] + ['CharGenNoSuch']))
        with self.assertRaises(ValueError):
            A.generate(Data(), dict(CONFIG, local_values={'CharGenDagger.done': 'set done to 9'}))
        with self.assertRaises(ValueError):
            A.generate(Data(), dict(CONFIG, speaker='nobody'))

    def test_the_shipped_config_names_the_path(self):
        cfg = A.load_config()
        # DBG-HORS-TUTORIAL-BOX-LEFT-72: the path ends outside, at the street door's journal hint, after the exit door
        self.assertEqual(cfg['scripts'][-2:], ['CharGenDoorExitCaptain', 'CharGenJournalMessage'])
        self.assertIn('CharGen_ring_keley', cfg['scripts'])
        self.assertEqual(cfg['speaker'], 'chargen captain')

    def test_the_shipped_config_ends_every_box_on_the_stand_ins(self):
        # the shipped path on the stand-ins: the check passes and the journal hint is shown (on the config before,
        # without CharGenJournalMessage, the check stops the build)
        text, report = A.generate(Data(), A.load_config())
        self.assertIn('set "chargendoorjournal".done to 1', text.splitlines())
        self.assertEqual(report['message_boxes']['automatic'], [])

    def test_inject_adds_it_once_and_leaves_data_without_the_opening(self):
        data = Data()
        self.assertIsNotNone(A.inject(data, CONFIG))
        self.assertIn('aw_aftercensus', data.scripts)
        empty = Data()
        empty.scripts = {}
        self.assertIsNone(A.inject(empty, CONFIG))


class MessageBoxes(unittest.TestCase):
    """DBG-HORS-TUTORIAL-BOX-LEFT-72 / DBG-HORS0-SCRIPTED-STATE-73: every script with a MessageBox placed where the path's
    own scripts stand, run from the state the generated script leaves."""

    def test_no_box_shows_on_its_own_after_the_path(self):
        report = A.generate(Data(), CONFIG)[1]['message_boxes']
        self.assertEqual(report['automatic'], [])
        checked = {b['script'] for b in report['checked']}
        self.assertEqual(checked, {'CharGenDagger', 'CharGenFatigueBarrel', 'CharGen_ring_keley',
                                   'CharGenDoorEnterCaptain', 'CharGenDialogueMessage', 'CharGenJournalMessage',
                                   'CharGenBed', 'CharGenStuffRoom'})              # the far hint is not on the way
        self.assertEqual({b['place'] for b in report['checked']}, {OFFICE.casefold(), 'exterior -2,-9'})

    def test_a_box_on_the_players_own_act_is_listed_not_refused(self):
        report = A.generate(Data(), CONFIG)[1]['message_boxes']
        self.assertEqual([(b['script'], b['box']) for b in report['on_the_players_act']],
                         [('CharGenBed', 'MessageBox "bed hint" "Ok"')])
        # the dagger: no hint once CharGenState is -1, its take passed on (the path's own assumption kept)
        self.assertFalse(any(b['script'] == 'CharGenDagger' for b in report['automatic'] + report['on_the_players_act']))

    def test_the_path_without_the_journal_hint_stops_the_build(self):
        # the shipped path before DBG-HORS-TUTORIAL-BOX-LEFT-72: the street door's hint was left waiting on arrival
        with self.assertRaises(ValueError) as stop:
            A.generate(Data(), dict(CONFIG, scripts=[s for s in CONFIG['scripts'] if s != 'CharGenJournalMessage']))
        self.assertIn('CharGenJournalMessage on chargendoorjournal (exterior -2,-9)', str(stop.exception))
        self.assertIn('journal hint, on your own now', str(stop.exception))
        self.assertNotIn('CharGenBed', str(stop.exception))

    def test_the_engine_preset_alone_leaves_the_opening_boxes(self):
        # what 'dbg aw hors 0' gave before DBG-HORS0-SCRIPTED-STATE-73: CharGenState -1 and no AW_AfterCensus; near the
        # census office the courtyard barrel's and the street door's hints came again, inside Sellus Gravius's
        report = A.message_boxes(Data(), CONFIG, [], {'chargenstate': -1.0})
        self.assertEqual({b['script'] for b in report['automatic']},
                         {'CharGenFatigueBarrel', 'CharGenJournalMessage', 'CharGenDialogueMessage'})
        self.assertEqual(len([b for b in report['automatic'] if b['script'] == 'CharGenDialogueMessage']), 2)

    def test_a_box_behind_a_value_the_script_reaches_on_a_later_frame(self):
        # the ring's second hint shows a frame after the first; the first needs the ring taken (the player's act), so
        # the second does too; with the registration still running (no CharGenState -1) both are reachable
        data = Data()
        report = A.message_boxes(data, CONFIG, [], {})
        ring = [b['box'] for b in report['on_the_players_act'] if b['script'] == 'CharGen_ring_keley']
        self.assertEqual(ring, ['MessageBox "magic hint" "Ok"', 'MessageBox "cast hint" "Ok"'])
        self.assertFalse(any(b['script'] == 'CharGen_ring_keley' for b in report['automatic']))


class Engine(unittest.TestCase):
    def test_the_bare_command_resets_presets_starts_and_walks_out(self):
        scene = (SRC / 'aw_scene.c').read_text(encoding='utf-8')
        census = scene[scene.index('static void hors_census(int at_centre)'):scene.index('static void hors_command(void)')]
        order = [census.index(s) for s in ('aw_game_reset(1)', 'AW_CharacterHorsCensus()', 'AW_MwscriptAfterCensus()',
                                           'if(!at_centre){', 'read_links_for("census")', 'CENSUS_EXIT_DOOR',
                                           'load_scene(&links[i],1)', 'r.arrival[2]=64;r.yaw=90;', 'load_scene(&r,1)')]
        self.assertEqual(order, sorted(order))
        command = scene[scene.index('static void hors_command(void)'):]
        command = command[:command.index('\n}\n')]
        self.assertIn('at_centre=Cmd_Argc()==2;', command)
        self.assertIn('if(sv.active && svs.clients){hors_census(at_centre);return;}', command)
        self.assertIn('hors_after_start=at_centre?2:1;', command)                     # from the main menu: both forms
        self.assertIn('r.arrival[2]=64;r.yaw=90;', command)
        self.assertIn('Cbuf_AddText(hors_after_start==2?"aw_debug_hors 0\\n":"aw_debug_hors\\n");', scene)
        self.assertIn('#define CENSUS_EXIT_DOOR 119659u', scene)

    def test_the_0_form_is_the_same_state_with_no_preset_of_its_own(self):
        # DBG-HORS0-SCRIPTED-STATE-73: 'dbg aw hors 0' runs the one writer of the state (hors_census): no engine preset
        # (AW_CharacterHors, whose AW_CaptainDuties wrote Sellus Gravius's duties a second way), no reset or load of
        # its own; New Game's reset comes first in hors_census (HORS-IN-PLAY-NO-NEW-GAME-RESET-67)
        scene = (SRC / 'aw_scene.c').read_text(encoding='utf-8')
        command = scene[scene.index('static void hors_command(void)'):]
        command = command[:command.index('\n}\n')]
        for absent in ('AW_CharacterHors()', 'AW_CharacterPreset(', 'AW_CaptainDuties', 'aw_game_reset', 'AW_SaveReset',
                       'load_scene(', 'AW_MwscriptAfterCensus'):
            self.assertNotIn(absent, command)
        self.assertEqual(scene.count('hors_census('), 2)                                # its definition and this call

    def test_the_script_starts_after_the_new_games_own_start(self):
        host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8')
        # New Game drops a pending start; since DBG-AW-ENDGAME-START-72 'dbg aw nerevarine''s too (endgame_row, its wait,
        # and the count of ticks it waited for the player's body, endgame_body)
        self.assertIn('static void new_game_hook(void){new_game_pending=1;new_game_started=0;after_census_row=-1;'
                      'endgame_body=0;endgame_row=-1;endgame_wait=0;}', host)
        tick = host[host.index('void AW_MwscriptTick(float dt)'):]
        self.assertLess(tick.index('new_game_controls();'), tick.index('after_census_start();'))
        start = host[host.index('static void after_census_start(void)'):]
        self.assertIn('if(after_census_row<0 || new_game_pending)return;', start)

    def test_the_preset_leaves_the_duties_to_the_script(self):
        text = (SRC / 'aw_character.c').read_text(encoding='utf-8')
        self.assertIn('AW_CourtyardTakeRing();if(duties)AW_CaptainDuties();', text)
        self.assertIn('int AW_CharacterHorsCensus(void){return preset("nord","barbarian","charioteer",0,"Hors",0);}',
                      text)
        self.assertIn('return preset(race,clas,birth,female,name,1);', text)


if __name__ == '__main__':
    unittest.main()
