# SPDX-License-Identifier: GPL-3.0-only
"""The tables, run models and helpers of the main quest ladder's tests (DBG-PLAYTHROUGH-73,
MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): the places and rooms (PLACES, ROOMS, BEHIND), the gold (GOLD_FLOORS, the STATED
saves, the kit's purse), the roads (ROAD_NEEDS), the models that print the game's lines for a macro's steps (MadeRun and
every rung's run), and judge(), script_lines() and chain_lines(). It holds no test case: tests/test_quest_ladder.py
imports it whole (so from test_quest_ladder import NAME and tql.NAME keep reaching every name), as do
tests/test_quest_ladder_prophecies.py and tests/test_quest_ladder_hortator.py, and discovery (tools/run_tests.py,
test*.py) never loads it as a test module.

Moved out of tests/test_quest_ladder.py unchanged, in its order, on 2026-12-20, when that module reached the release's
text limit (tools/release.py TEXT_LIMIT); a new rung's tables and model go here, its test cases into a test module
beside it."""
import io
import math
import re
import shlex
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import quest_ladder as ql  # noqa: E402

QUEST = 'quests/main/opening_seyda_to_caius'
MACRO = ROOT / 'tests' / 'macros' / (QUEST + '.awdbg')
HANDLER = ROOT / 'tests' / 'macros' / 'quests' / 'main' / 'stop_on_event.awdbg'
ORIGIN = QUEST + '.awdbg'
CHAIN = 'quests/main/opening_chain_to_hasphat'
CHAIN_STEPS = 1128    # chain_lines expands it to that many steps (296 before rung 1's legs 6 and 7 had road points,
                     # 624 before legs 3, 4, 5, 8 and 9 had theirs; 900 before leg 9's points on the stairs into
                     # Balmora gave way to one below them and the hasphat talk waited once per line, v0.0.77; 873
                     # before leg 9 walked the waypoint file balmora_east_to_caius, WALK-WEDGED-BALMORA-CAIUS-77)
BOX = 'quests/main/chain_to_puzzle_box'
BOX_STEPS = 1668     # chain_lines expands it to that many steps; 348 up to v0.0.74, with the console activate in
                     # reserve; 560 before rung 1's legs 6 and 7 had road points, 888 before the ark road's points,
                     # 1789 before leg 9's stairs into Balmora and the hasphat talk (v0.0.77, as CHAIN_STEPS)
                     # and its crank, 1497 before rung 1's legs 3, 4, 5, 8 and 9 and the ark road's cut stretch had
                     # theirs; 1762 before leg 9 walked the waypoint file balmora_east_to_caius (as CHAIN_STEPS);
                     # 1703 before the ark road walked the library's route guild_to_arkngthand (v0.0.78)
ROAD = ((363698, 363600, ((-2, -9), (-1, -9))),                        # rung 1's legs 2 to 8 that go by road
        (363600, 341492, ((-1, -9), (0, -9))),                         # points (legs 3, 4, 5 and 8 since
        (341492, 6130, ((0, -9), (0, -8), (-1, -8), (-1, -7))),        # v0.0.75-dev12, GOTO-AVOIDANCE-ONE-SIDE-
        (6130, 363568, ((-1, -7),)),                                   # ONLY-75): the signposts each leg runs
        (363568, 341563, ((-1, -7), (-1, -6), (-1, -5), (-1, -4))),    # from and to, and the cells its points lie
        (341563, 363253, ((-1, -4), (-1, -3))),                        # in (leg 9 too up to v0.0.76: LEG9)
        (363253, 323901, ((-1, -3), (-2, -3))))
# rung 1's leg 9 since v0.0.77 (WALK-WEDGED-BALMORA-CAIUS-77): from the signpost east of Balmora to the door of Caius's
# house by the library's waypoint file (quests/main/seg_waypoint), never road points over the hillside above the town;
# since v0.0.78 the file is signpost_to_caius, every leg checked on the collision (balmora_east_to_caius before it);
# the cells its points lie in (Balmora's map: east of the town, the south bridge, the west gate, the upper town)
LEG9 = (323901, 32637, 'signpost_to_caius', ((-2, -3), (-3, -3), (-3, -2), (-2, -2)))
INTERACT_WAITS = 4   # the box's use is the fourth 'waitfor line "interact: done" timeout 300' of the chain (the
                     # two shops' conversations before it since v0.0.75; Caius's talk waits for "dialogue opened"
                     # since v0.0.79)
# what the other roads stand in for when a leg teleports (their stages' 'needs' in tools/quest_ladder.py)
ROAD_NEEDS = 'the walk across map borders'
# what the opening's preset character stands in for (its start stage's 'needs'): the opening's road is walked since
# v0.0.75, every leg (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75)
START_NEEDS = 'the ship, the docks and the census office played'
# rung 0's waypoint save seyda_released (quests/main/opening_restart_to_seyda), where rung 1 starts since v0.0.75: out of
# the census office in Seyda Neen with the orders and the package (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75)
# (the census office's dagger too, taken in rung 0's stage dagger: rung 1 puts it on, stage armdagger)
SEYDA_RELEASED = {'map': 'seyda', 'journal': {'A1_1_FindSpymaster': 1},
                  'items': {'bk_a1_1_caiuspackage': 1, 'gold_001': 87, 'chargen dagger': 1}}
NOTES = 'quests/main/from_puzzle_box_to_hasphat_notes'
NOTES_STEPS = 189    # tools/macro_library.py expands it to that many steps (150 before the road back's points, 670
                     # before its cut stretch east of Balmora, 679 before leg 3 walked the library's road
                     # arkngthand_to_fighters, v0.0.79)
# what the waypoint save puzzle_box holds (the state at the end of the box chain's run, as its kept rung checks it)
# (the gold below is set from the ledger after it; rung 2's iron battle axe is carried from here to rung 15's sale)
PUZZLE_BOX = {'map': 'ri273ed45816', 'journal': {'A1_1_FindSpymaster': 18, 'A1_2_AntabolisInformant': 7},
              'items': {'misc_dwrv_ark_cube00': 1, 'gold_001': 287, 'bk_a1_1_caiuspackage': 0,
                        'iron battle axe': 1}}
SHARN = 'quests/main/from_hasphat_notes_to_sharn_orders'
SHARN_STEPS = 127    # tools/macro_library.py expands it to that many steps
# what the waypoint save hasphat_notes holds (as the notes rung's kept stage checks it)
HASPHAT_NOTES = {'map': 'bmfighters', 'journal': {'A1_1_FindSpymaster': 18, 'A1_2_AntabolisInformant': 15},
                 'items': {'misc_dwrv_ark_cube00': 0, 'bk_a1_2_antabolistocosades': 1, 'gold_001': 287,
                           'iron battle axe': 1}}
ERRAND = 'quests/main/from_sharn_orders_to_sharn_errand'
ERRAND_STEPS = 125    # tools/macro_library.py expands it to that many steps (100 before the library's road, v0.0.79)
# what the waypoint save sharn_orders holds (as the orders rung's kept stage checks it)
SHARN_ORDERS = {'map': 'bmcaius', 'journal': {'A1_1_FindSpymaster': 18, 'A1_2_AntabolisInformant': 20,
                                              'A1_4_MuzgobInformant': 1},
                'items': {'misc_dwrv_ark_cube00': 0, 'bk_a1_2_antabolistocosades': 0, 'gold_001': 287,
                          'iron battle axe': 1}}
SKULL = 'quests/main/from_sharn_errand_to_llevule_skull'
SKULL_STEPS = 68     # tools/macro_library.py expands it to that many steps
# what the waypoint save sharn_errand holds (as the errand rung's kept stage checks it)
SHARN_ERRAND = {'map': 'bmmages', 'journal': {'A1_1_FindSpymaster': 18, 'A1_2_AntabolisInformant': 20,
                                              'A1_4_MuzgobInformant': 12},
                'items': {'fireblade': 1, 'sc_taldamsscorcher': 2, 'sc_vitality': 2, 'gold_001': 287,
                          'iron battle axe': 1}}
CULT = 'quests/main/from_llevule_skull_to_sharn_notes'
CULT_STEPS = 1027     # tools/macro_library.py expands it to that many steps (each until's body once); 199 before
                     # legs 5 and 6 of the road back had road points, 511 before legs 2, 3, 4, 7 and 8 had theirs,
                     # 808 before leg 8's four points on the stairs into Balmora gave way to one below them (v0.0.77),
                     # 784 before leg 8 walked the waypoint file balmora_east_to_caius (WALK-WEDGED-BALMORA-CAIUS-77)
# what the waypoint save llevule_skull holds (as the tomb rung's kept stage checks it)
LLEVULE_SKULL = {'map': 'ri8c361151ce', 'journal': dict(SHARN_ERRAND['journal']),
                 'items': dict(SHARN_ERRAND['items'], misc_skull_llevule=1)}
# the waypoint run from llevule_skull: the skull given under errand, her notes under Nerevarine cult, goodbye
CULT_TALKS = (
    ('Errand', 4402, [
        'Event: Item removed (id: misc_skull_llevule, count 1, now 0)',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_4_MuzgobInformant, index 15)',
        'Event: Journal entry (id: A1_4_MuzgobInformant, index 15, text: I delivered the skull.)']),
    ('Nerevarine cult', 4420, [
        'Event: Item added (id: bk_a1_4_sharnsnotes, count 1, now 1)',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_4_MuzgobInformant, index 20)',
        'Event: Journal entry (id: A1_4_MuzgobInformant, index 20, text: Sharn gave me notes for Caius.)']),
    (None, -1, []),
)

# the road's targets: map, cell, region, local and global position (the macro's place rows), and how a run gets there
# in this model: a target in the map the player is in is walked to along the grid, one in another map teleported to
PLACES = {
    363698: ('activator', 'active_sign_balmora_01', 'seyda', '-2,-9', 'Bitter Coast Region', '-40 1132 70', '-11425 -67150 283'),
    363600: ('activator', 'active_sign_balmora_02', 'seyda', '-1,-9', 'Bitter Coast Region', '2330 441 264', '-1944 -69915 1057'),
    341492: ('activator', 'active_sign_balmora_02', 'seyda', '0,-9', 'Ascadian Isles Region', '3282 1084 184', '1867 -67343 737'),
    6130: ('activator', 'active_sign_balmora_01', 'vf0930', '-1,-7', 'Ascadian Isles Region', '588 -990 324', '-1740 -57208 1297'),
    363568: ('activator', 'active_sign_balmora_02', 'vf0930', '-1,-7', 'Ascadian Isles Region', '-139 232 242', '-4652 -52319 970'),
    341563: ('activator', 'active_sign_balmora_02', 'vf0939', '-1,-4', 'Ascadian Isles Region', '-431 649 159', '-5822 -26072 636'),
    363253: ('activator', 'active_sign_balmora_01', 'vf0940', '-1,-3', 'West Gash Region', '-760 376 242', '-7137 -18972 971'),
    323901: ('activator', 'active_sign_balmora_01', 'balmora', '-2,-3', 'West Gash Region', '2571 -1635 210', '-10194 -18828 843'),
    32637: ('door', 'hlaalu_loaddoor_ 02', 'balmora', '-2,-2', 'West Gash Region', '1305 -90 141', '-15259 -12649 564'),
    67647: ('person', 'caius cosades', 'bmcaius', None, None, '-8 -48 18', None),
    # the guild road's doors (seg_hasphat_favor since v0.0.75): out of Caius's house, into the Fighters Guild
    57327: ('door', 'in_hlaalu_loaddoor_01', 'bmcaius', None, None, '32 -96 48', None),
    32809: ('door', 'hlaalu_loaddoor_ 02', 'balmora', '-3,-2', 'West Gash Region', '-351 -357 165', '-21884 -13718 660'),
    # the ark road's doors (seg_ark_road since v0.0.75): out of the guild, Arkngthand's door (in cell 0,-2, which the
    # model puts on vf1025, the map the build's door bank gives that cell for the Hall's door out; no run has walked to
    # this door yet, its local unknown) and the crank that opens the gate before it, and the Hall of Centrifuge's upper
    # door to the cells
    56717: ('door', 'in_hlaalu_door', 'bmfighters', None, None, '80 96 0', None),
    83130: ('door', 'door_dwrv_double00', 'vf1025', '0,-2', 'Molag Amur Region', 'unknown', '3360 -15807 3746'),
    210972: ('activator', 'in_dwrv_crank_arkn', 'vf1025', '0,-2', 'Molag Amur Region', 'unknown', '3184 -14484 3564'),
    369436: ('door', 'door_dwrv_load00', 'ri0affe0bf72', None, None, '-408 580 176', None),
    # the way back out (seg_ark_out since v0.0.75): the cells' door to the Hall, the Hall's door out (to vf1025, cell
    # 0,-2, as the build's door bank gives it, with the bank's arrival local; its row in BEHIND)
    369138: ('door', 'door_dwrv_load00', 'ri273ed45816', None, None, '760 776 3696', None),
    369589: ('door', 'door_dwrv_load00', 'ri0affe0bf72', None, None, '-201 974 410', None),
    67614: ('person', 'hasphat antabolis', 'bmfighters', None, None, '210 -380 -250', None),
    67617: ('person', 'sharn gra-muzgob', 'bmmages', None, None, '122 -419 -182', None),
    # the Mages Guild's street door (seg_sharn_errand since v0.0.75), and its own door out to the street (the tomb road)
    41147: ('door', 'hlaalu_loaddoor_ 02', 'balmora', '-3,-2', 'West Gash Region', '-350 -434 161', '-21880 -14023 643'),
    41910: ('door', 'in_hlaalu_loaddoor_01', 'bmmages', None, None, '-128 -96 -32', None),
    # Ra'Virr's lower street door, his own door back out and Ra'Virr, the sale of rung 15 (MSQ-FULL-GAMEPLAY-NO-
    # SHORTCUTS-75); the street's local is the master place x 0.25 less the balmora map's origin (-5120 -3072 0)
    41148: ('door', 'hlaalu_loaddoor_ 02', 'balmora', '-3,-2', 'West Gash Region', '-433 -730 164', '-22212 -15206 657'),
    131950: ('door', 'in_hlaalu_door', 'bmravirr', None, None, '-96 -32 32', None),
    132059: ('person', 'ra\'virr', 'bmravirr', None, None, '-76 -88 4', None),
    # the tomb's way out (the road back to Sharn since v0.0.75)
    322676: ('door', 'in_velothismall_ndoor_01', 'ri8c361151ce', None, None, '295 1904 3632', None),
    376620: ('item', 'misc_skull_llevule', 'ri8c361151ce', None, None, '2559 4401 13262', None),
    369136: ('item', 'misc_dwrv_ark_cube00', 'ri273ed45816', None, None, '120 -64 30', None),
    57329: ('activator', 'active_de_p_bed_04', 'bmcaius', None, None, '-38 -7 25', None),
    # the tomb's doors: the master's placements (the door outside on the map seyda, its local from the map's centre;
    # inside, the map's local)
    148757: ('door', 'ex_velothi_loaddoor_01', 'seyda', '-1,-9', 'Bitter Coast Region', '2592 1342 176', '-898 -66312 705'),
    332331: ('door', 'in_velothismall_ndoor_01', 'ri8c361151ce', None, None, '1088 5636 13760', None),
    332329: ('door', 'in_velothismall_ndoor_01', 'ri8c361151ce', None, None, '2624 4868 13248', None),
    # Mehra Milo: the master's placement in the Library of Vivec (no run has reached her yet: the map's local unknown)
    294923: ('person', 'mehra milo', 'vpi011', None, None, 'unknown', None),
    # the silt striders' caravaners and the walked way to the Library and back (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, since
    # v0.0.75: seg_strider_to_vivec, seg_mehra_milo, seg_vivec_portway, seg_strider_to_balmora): the master's placements
    # (an exterior's local from its town map's centre, an interior's the master's quarter)
    270749: ('person', 'selvil sareloth', 'balmora', '-3,-3', 'West Gash Region', '-187 -1501 274', '-21227 -18292 1097'),
    363340: ('person', 'adondasi sadalvel', 'vivec_city', '3,-9', 'Ascadian Isles Region', '-112 5008 232',
             '32319 -72130 927'),
    117172: ('door', 'ex_velothi_loaddoor_01', 'vivec_city', '4,-12', 'Ascadian Isles Region', '272 -1388 168',
             '33855 -97711 670'),
    482637: ('door', 'in_velothismall_ndoor_01', 'vpi008', None, None, '1264 1232 3232', None),
    424780: ('door', 'velothi_sewer_door', 'voi016', None, None, '1652 232 100', None),
    203509: ('door', 'in_velothismall_ndoor_01', 'voi008', None, None, '736 -53 64', None),
    216486: ('door', 'in_velothismall_ndoor_01', 'voi024', None, None, '120 224 -32', None),
    # Ald-ruhn (rungs 13 and 14 since v0.0.75): the Ald Skar Inn's doors, the one outside on the open world's map the
    # v0.0.75-dev2 build gives cell -2,6 (vf0877; no run has walked there yet, its local unknown)
    8155: ('door', 'ex_redoran_hut_01_a', 'vf0877', '-2,6', 'Ashlands Region', 'unknown', '-14452 56032 2404'),
    # the two bookshops of rungs 11 and 13 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the books bought on their Barter pages)
    218138: ('person', 'jobasha', 'vqi016', None, None, '221 -36 -102', None),
    # Galbedir, whose scrolls rung 28 buys behind the Guild of Mages' lower street door (41147 above: a second row of it
    # here gave local -413 -537 155, which is not its master place less the balmora map's origin -5120 -3072 0, and
    # overrode the first)
    67621: ('person', 'galbedir', 'bmmages', None, None, '-137 -18 3', None),
    67618: ('person', 'ajira', 'bmmages', None, None, '-131 -187 -187', None),
    # the Balmora Temple and Nalcarya of White Haven's shop on rung 28's way (the third Open scroll, the Invisibility)
    232611: ('door', 'ex_velothi_loaddoor_01', 'balmora', '-3,-2', 'West Gash Region', '-1666 -114 871',
             '-22146 -8307 871'),
    243385: ('door', 'in_velothismall_ndoor_01', 'bmtemple', None, None, '881 1048 3684', None),
    259837: ('person', 'ilen faveran', 'bmtemple', None, None, '1060 1289 3689', None),
    32983: ('door', 'hlaalu_loaddoor_ 02', 'balmora', '-4,-2', 'West Gash Region', '-237 -1861 1104',
            '-24816 -10053 1104'),
    132076: ('door', 'in_hlaalu_loaddoor_01', 'bmnalcarya', None, None, '0 96 32', None),
    132148: ('person', 'nalcarya of white haven', 'bmnalcarya', None, None, '-55 1 4', None),
    10072: ('door', 'ex_redoran_hut_01_a', 'vf0877', '-2,6', 'Ashlands Region', 'unknown', '-13216 56720 2653'),
    13964: ('door', 'in_redoran_hut_door_01', 'rie9133221ca', None, None, '0 -96 -32', None),
    13965: ('person', 'codus callonus', 'rie9133221ca', None, None, '-19 88 -55', None),
    # the Ald-ruhn Temple of rung 20, its healers' Restore Health bought for the caves of Ilunibi
    182778: ('door', 'ex_velothi_loaddoor_01', 'vf0877', '-2,6', 'Ashlands Region', 'unknown', '-8315 55148 2849'),
    260016: ('door', 'in_velothismall_ndoor_01', 'ri0459bdc228', None, None, '800 1008 3680', None),
    259847: ('person', 'folvys andalor', 'ri0459bdc228', None, None, '1039 957 3750', None),
    259849: ('person', 'lloros sarano', 'ri0459bdc228', None, None, '1154 864 3687', None),
    40383: ('door', 'in_redoran_hut_door_01', 'ri62eedf6bdd', None, None, '96 -60 -24', None),
    # the Urshilaku Burial Caverns (rungs 16 and 17 since v0.0.75): the door outside on the map the v0.0.75-dev2 build
    # gives cell -3,16 (vf0814), and the burials' doors in and back
    78500: ('door', 'ex_cave_door_01', 'vf0814', '-3,16', 'Ashlands Region', 'unknown', '-21641 136255 864'),
    371495: ('door', 'door_cavern_doors10', 'ri387da53679', None, None, '773 1598 3200', None),
    372616: ('door', 'door_cavern_doors10', 'ria024431682', None, None, '-106 -763 47', None),
    470537: ('door', 'door_cavern_doors10', 'ri5e46caef95', None, None, '1271 2006 464', None),
    372475: ('door', 'door_cavern_doors10', 'ri784f882d6d', None, None, '1730 791 2951', None),
    470714: ('door', 'door_cavern_doors10', 'ri5e46caef95', None, None, '1208 2168 40', None),
    372595: ('door', 'door_cavern_doors10', 'ria024431682', None, None, '1017 423 112', None),
    371506: ('door', 'ex_cave_door_01', 'ri387da53679', None, None, '768 -465 3561', None),
    # Khuul's silt strider (rung 18 since v0.0.75), and Fort Buckmoth's gate (rung 19), on the open world's maps the
    # v0.0.75-dev2 build gives cells -9,16 and -2,5 (no run has walked there yet, their locals unknown)
    470783: ('person', 'seldus nerendus', 'vf0267', '-9,16', 'West Gash Region', 'unknown', '-65939 135592 975'),
    86260: ('door', 'ex_imp_loaddoor_03', 'vf0876', '-2,5', 'Ashlands Region', 'unknown', '-13688 43070 2693'),
    # the way to Gnaar Mok (rung 20 since v0.0.75): the fort's door out, Khuul's shipmaster on its dock, Druegh-jigger's
    # Rest's doors, on the open world's maps the v0.0.75-dev2 build gives cells -9,17 and -8,3
    352883: ('door', 'in_impsmall_loaddoor_01', 'rib1fd0c30b5', None, None, '0 -64 0', None),
    470782: ('person', 'talmeni drethan', 'vf0271', '-9,17', 'West Gash Region', 'unknown', '-69561 142138 94'),
    67931: ('door', 'ex_de_shack_door', 'vf0322', '-8,3', 'Bitter Coast Region', 'unknown', '-60667 27533 439'),
    231834: ('door', 'in_de_shack_door', 'ri1a7d76a4ea', None, None, '1104 1062 3638', None),
    # the way back out of Ilunibi (rung 23 since v0.0.75): the caves' doors up, and Gnaar Mok's shipmaster on its dock
    380679: ('door', 'door_cavern_doors10', 'ria8bd10187b', None, None, '-34 730 3126', None),
    379828: ('door', 'door_cavern_doors10', 'rief86434024', None, None, '1600 457 3896', None),
    380376: ('door', 'door_cavern_doors10', 'rif29f92c26d', None, None, '-104 2227 79', None),
    380125: ('door', 'door_cavern_doors10', 'rie27652d0e2', None, None, '977 1551 400', None),
    270750: ('person', 'valveli arelas', 'vf0322', '-8,3', 'Bitter Coast Region', 'unknown', '-58163 26617 19'),
    # the way to Tel Fyr (rung 24 since v0.0.75): Balmora's guild guide, Wolverine Hall's doors, Tel Fyr's door on the
    # open world's map the v0.0.75-dev2 build gives cell 15,1, the Onyx Hall's door up to the Hall of Fyr; since
    # v0.0.75-dev13 the hall's door into its Imperial Shrine and the shrine's door out onto the walls, in place of the
    # hall's ground door to the dock (GOTO-POINT-COUNTED-WHILE-BLOCKED-75)
    67615: ('person', 'masalinie merian', 'bmmages', None, None, '-157 -270 -188', None),
    369092: ('door', 'in_impsmall_loaddoor_01', 'rib0a7ba650e', None, None, '113 14 48', None),
    361236: ('door', 'in_impsmall_loaddoor_01', 'ri1fde52a8fa', None, None, '640 1056 3568', None),
    479561: ('door', 'in_impsmall_door_01', 'ri3b3af8cbbc', None, None, '15 -9 0', None),
    102895: ('door', 'ex_t_door_01', 'vf2244', '15,1', "Azura's Coast Region", 'unknown', '124388 15689 492'),
    370835: ('door', 'ex_t_door_02', 'rie868f5df61', None, None, '-26 -217 74', None),
    # the way back from Tel Fyr (rung 27 since v0.0.75): the Onyx Hall's door out; since v0.0.75-dev12 the Imperial
    # Shrine's outer door in Wolverine Hall's grounds (cell 18,3) and the shrine's door into the hall (rung 57's, whose
    # module sets the same), the hall's Mages Guild's door and guide
    370824: ('door', 'ex_t_door_02', 'rie868f5df61', None, None, '24 60 10', None),
    47976: ('door', 'ex_imp_loaddoor_02', 'vf2380', '18,3', "Azura's Coast Region", '-668 -78 366', '148880 28360 1464'),
    479599: ('door', 'in_impsmall_loaddoor_01', 'ri3b3af8cbbc', None, None, '-80 -56 8', None),
    361234: ('door', 'in_impsmall_loaddoor_01', 'ri1fde52a8fa', None, None, '640 992 3632', None),
    385404: ('person', 'iniel', 'rib0a7ba650e', None, None, '-18 109 17', None),
    # the shops of rungs 2 and 7 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, since v0.0.75): The Razor Hole's street door and
    # its door out, Thorek; Mebestien Ence's street door in Pelagiad (cell 0,-7, on the open world's map vf1017), his
    # door out, Mebestian Ence (the master's placements; an exterior's local from its map's centre)
    32815: ('door', 'hlaalu_loaddoor_ 02', 'balmora', '-3,-2', 'West Gash Region', '-568 47 160', '-22752 -12100 640'),
    56457: ('door', 'in_hlaalu_door', 'bmrazorhole', None, None, '-32 -32 -32', None),
    67598: ('person', 'thorek', 'bmrazorhole', None, None, '102 39 -61', None),
    3376: ('door', 'ex_common_door_01', 'vf1017', '0,-7', 'Ascadian Isles Region', '-317 -928 411', '2829 -56960 1644'),
    368294: ('door', 'in_c_door_wood_square', 'ri17582fcd43', None, None, '219 -41 189', None),
    368078: ('person', 'mebestian ence', 'ri17582fcd43', None, None, '129 -83 191', None),
    113973: ('door', 'ex_common_door_01', 'seyda', '-2,-9', 'Bitter Coast Region', '-88 700 111', '-12296 -70033 444'),
    331473: ('person', 'arrille', 'tradehouse', None, None, '-64 -65 34', None),
    331479: ('door', 'ex_nord_door_01', 'tradehouse', None, None, '-68 28 60', None),
}


# where each of those doors leads: the map behind it and the place the player stands there (the master's destination)
BEHIND = {32637: ('bmcaius', None),   # None: the done line's place is Caius's own (the model's first door)
          41147: ('bmmages', 'map bmmages, Interior, cell "Balmora, Guild of Mages", local -127 -60 -32, facing E'),
          232611: ('bmtemple', 'map bmtemple, Interior, cell "Balmora, Temple", local 916 1064 3704, facing S'),
          243385: ('balmora', 'map balmora, Exterior, cell -3,-2 (West Gash Region), local -1665 -272 876, global -22145 '
                              '-8464 876, facing S'),
          32983: ('bmnalcarya', 'map bmnalcarya, Interior, cell "Balmora, Nalcarya of White Haven: Fine Alchemist", '
                                'local 5 63 23, facing S'),
          132076: ('balmora', 'map balmora, Exterior, cell -4,-2 (West Gash Region), local -237 -2081 1077, global '
                              '-24813 -10273 1077, facing S'),
          10072: ('rie9133221ca', 'map rie9133221ca, Interior, cell "Ald-ruhn, Codus Callonus: Bookseller", local 0 -62 '
                                  '-43, facing N'),
          13964: ('vf0877', 'map vf0877, Exterior, cell -2,6 (Ashlands Region), global -13093 56807 2676, facing S'),
          182778: ('ri0459bdc228', 'map ri0459bdc228, Interior, cell "Ald-ruhn, Temple", local 832 1024 3704, facing E'),
          260016: ('vf0877', 'map vf0877, Exterior, cell -2,6 (Ashlands Region), global -8472 55150 2852, facing W'),
          57327: ('balmora', 'map balmora, Exterior, cell -2,-2 (West Gash Region), local 1304 -125 135, global -15263 '
                             '-12790 541, facing S'),
          32809: ('bmfighters', 'map bmfighters, Interior, cell "Balmora, Guild of Fighters", local 70 64 -8, facing E'),
          56717: ('balmora', 'map balmora, Exterior, cell -3,-2 (West Gash Region), local -417 -361 159, global -22148 '
                             '-13732 638, facing W'),
          83130: ('ri0affe0bf72', 'map ri0affe0bf72, Interior, cell "Arkngthand, Hall of Centrifuge", local -201 916 404, '
                                  'facing S'),
          369436: ('ri273ed45816', 'map ri273ed45816, Interior, cell "Arkngthand, Cells of Hollow Hand", local 760 744 '
                                   '3696, facing S'),
          369138: ('ri0affe0bf72', 'map ri0affe0bf72, Interior, cell "Arkngthand, Hall of Centrifuge", local -408 612 176, '
                                   'facing W'),
          369589: ('vf1025', 'map vf1025, Exterior, cell 0,-2 (Molag Amur Region), local -174 -788 967, global 3397 '
                             '-15440 3801, facing S'),
          41147: ('bmmages', 'map bmmages, Interior, cell "Balmora, Guild of Mages", local -127 -60 -32, facing E'),
          41910: ('balmora', 'map balmora, Exterior, cell -3,-2 (West Gash Region), local -397 -438 155, global -22067 '
                             '-14040 621, facing W'),
          41148: ('bmravirr', 'map bmravirr, Interior, cell "Balmora, Ra\'Virr: Trader", local -64 -16 23, facing E'),
          131950: ('balmora', 'map balmora, Exterior, cell -3,-2 (West Gash Region), local -474 -729 160, global '
                              '-22378 -15203 641, facing W'),
          32815: ('bmrazorhole', 'map bmrazorhole, Interior, cell "Balmora, The Razor Hole", local -21 3 -42, '
                                  'facing E'),
          56457: ('balmora', 'map balmora, Exterior, cell -3,-2 (West Gash Region), local -528 42 161, global -22593 '
                             '-12122 644, facing S'),
          3376: ('ri17582fcd43', 'map ri17582fcd43, Interior, cell "Pelagiad, Mebestien Ence: Trader", local 185 -24 '
                                 '210, facing W'),
          368294: ('vf1017', 'map vf1017, Exterior, cell 0,-7 (Ascadian Isles Region), local -318 -897 411, global 2826 '
                             '-56836 1643, facing S'),
          113973: ('tradehouse', 'map tradehouse, Interior, cell "Seyda Neen, Arrille\'s Tradehouse", local -61 -3 54, '
                                 'facing S'),
          331479: ('seyda', 'map seyda, Exterior, cell -2,-9 (Bitter Coast Region), local -284 396 83, global -12400 '
                            '-70096 332, facing N'),
          322676: ('seyda', 'map seyda, Exterior, cell -1,-9 (Bitter Coast Region), local 2614 1372 175, global -810 '
                            '-66192 700, facing NE'),
          # the walked way to the Library and back (the doors' destinations in the master, as locals)
          117172: ('vpi008', 'map vpi008, Interior, cell "Vivec, Hall of Wisdom", local 1312 1581 3194, facing E'),
          482637: ('vpi011', 'map vpi011, Interior, cell "Vivec, Library of Vivec", local -64 126 -9, facing E'),
          424780: ('voi008', 'map voi008, Interior, cell "Vivec, St. Olms Canalworks", local 668 48 -40, facing E'),
          203509: ('voi024', 'map voi024, Interior, cell "Vivec, St. Olms Waistworks", local 453 -128 -76, facing E'),
          216486: ('vivec_city', 'map vivec_city, Exterior, cell 4,-12 (Ascadian Isles Region), local 944 92 470, '
                                 'global 36543 -91791 1879, facing N'),
          8155: ('ri62eedf6bdd', 'map ri62eedf6bdd, Interior, cell "Ald-ruhn, Ald Skar Inn", local 93 -86 -33, facing E'),
          40383: ('vf0877', 'map vf0877, Exterior, cell -2,6 (Ashlands Region), local unknown, global -14372 55861 2446, '
                            'facing N'),
          78500: ('ri387da53679', 'map ri387da53679, Interior, cell "Urshilaku, Astral Burial", local 768 -424 3560, '
                                  'facing E'),
          371495: ('ria024431682', 'map ria024431682, Interior, cell "Urshilaku, Karma Burial", local 1033 387 110, '
                                   'facing E'),
          372616: ('ri5e46caef95', 'map ri5e46caef95, Interior, cell "Urshilaku, Laterus Burial", local 1222 2125 37, '
                                   'facing E'),
          470537: ('ri784f882d6d', 'map ri784f882d6d, Interior, cell "Urshilaku, Juno Burial", local 1683 772 2952, '
                                   'facing E'),
          372475: ('ri5e46caef95', 'map ri5e46caef95, Interior, cell "Urshilaku, Laterus Burial", local 1262 1968 464, '
                                   'facing E'),
          470714: ('ria024431682', 'map ria024431682, Interior, cell "Urshilaku, Karma Burial", local -122 -715 39, '
                                   'facing E'),
          372595: ('ri387da53679', 'map ri387da53679, Interior, cell "Urshilaku, Astral Burial", local 804 1556 3174, '
                                   'facing E'),
          371506: ('vf0814', 'map vf0814, Exterior, cell -3,16 (Ashlands Region), local unknown, global -21632 136480 '
                             '834, facing N'),
          86260: ('rib1fd0c30b5', 'map rib1fd0c30b5, Interior, cell "Buckmoth Legion Fort, Interior", local -1 -30 -8, '
                                  'facing N'),
          352883: ('vf0876', 'map vf0876, Exterior, cell -2,5 (Ashlands Region), local unknown, global -13564 43062 2674, '
                             'facing S'),
          67931: ('ri1a7d76a4ea', 'map ri1a7d76a4ea, Interior, cell "Gnaar Mok, Druegh-jigger\'s Rest", local 1068 1054 '
                                  '3645, facing W'),
          231834: ('vf0322', 'map vf0322, Exterior, cell -8,3 (Bitter Coast Region), local unknown, global -60639 27391 '
                             '452, facing E'),
          380679: ('rief86434024', 'map rief86434024, Interior, cell "Ilunibi, Blackened Heart", local 1220 -330 3830, '
                                   'facing E'),
          379828: ('rif29f92c26d', 'map rif29f92c26d, Interior, cell "Ilunibi, Marowak\'s Spine", local 554 525 80, '
                                   'facing E'),
          380376: ('rie27652d0e2', 'map rie27652d0e2, Interior, cell "Ilunibi, Carcass of the Saint", local -32 -180 '
                                   '206, facing E'),
          380125: ('vf0234', 'map vf0234, Exterior, cell -9,4 (Bitter Coast Region), local unknown, global -68233 34894 '
                             '318, facing E'),
          369092: ('ri1fde52a8fa', 'map ri1fde52a8fa, Interior, cell "Sadrith Mora, Wolverine Hall", local 640 958 3625, '
                                   'facing S'),
          # GOTO-POINT-COUNTED-WHILE-BLOCKED-75: the Imperial Shrine's two doors of rung 24 (and of rung 63, whose module
          # wrote its own rows for them until the dev12 line), each written once here, from Morrowind.esm: the hall's
          # door down to -320 -96 0 in the shrine, turned 0 (north), and the shrine's door out to 148896 28512 1472 in
          # cell 18,3, turned 0; the room's local the master over 4, the open world's the global over 4 less map vf2380's
          # origin 37888 7168 0 (regions.awr of the v0.0.75-dev11 image). Up to the dev12 line this row read "local
          # unknown", a form the engine never prints for an exterior (aw_interact.c place_words always gives the local
          # numbers), and the shrine's arrival z read 17, off the master's 0; rung 63's module set its rows over these
          # at import, the outer door "facing S" against the master's turn 0, so on the merged line 5a91bcfd0 rung 24's
          # test failed whenever that module was loaded first (a run of the 13 ladder modules together)
          361236: ('ri3b3af8cbbc', 'map ri3b3af8cbbc, Interior, cell "Sadrith Mora, Wolverine Hall: Imperial Shrine", '
                                   'local -80 -24 0, facing N'),
          479561: ('vf2380', 'map vf2380, Exterior, cell 18,3 (Azura\'s Coast Region), local -664 -40 368, global 148896 '
                             '28512 1472, facing N'),
          102895: ('rie868f5df61', 'map rie868f5df61, Interior, cell "Tower of Tel Fyr, Onyx Hall", local 27 26 14, '
                                   'facing S'),
          370835: ('ri7f818982ea', 'map ri7f818982ea, Interior, cell "Tower of Tel Fyr, Hall of Fyr", local 999 980 '
                                   '3602, facing E'),
          370712: ('rie868f5df61', 'map rie868f5df61, Interior, cell "Tower of Tel Fyr, Onyx Hall", local -66 -218 78, '
                                   'facing S'),
          370824: ('vf2244', 'map vf2244, Exterior, cell 15,1 (Azura\'s Coast Region), local unknown, global 124384 '
                             '15858 492, facing N'),
          47976: ('ri3b3af8cbbc', 'map ri3b3af8cbbc, Interior, cell "Sadrith Mora, Wolverine Hall: Imperial Shrine", '
                                  'local -16 -24 17, facing S'),
          479599: ('ri1fde52a8fa', 'map ri1fde52a8fa, Interior, cell "Sadrith Mora, Wolverine Hall", local 640 1016 '
                                   '3577, facing W'),
          361234: ('rib0a7ba650e', 'map rib0a7ba650e, Interior, cell "Sadrith Mora, Wolverine Hall: Mage\'s Guild", '
                                   'local 112 48 40, facing W')}


def outdoors(mp):
    """1 when MP is a map of the open world among the places, or one of its frames (vfNNNN, the build's map of an open
    world cell; a run walks over the borders between these)."""
    return mp.startswith('vf') or any(p[2] == mp and p[3] for p in PLACES.values())


ROOMS = {'bmrazorhole': 'Balmora, The Razor Hole', 'ri17582fcd43': 'Pelagiad, Mebestien Ence: Trader',
         'tradehouse': 'Seyda Neen, Arrille\'s Tradehouse',
         'bmravirr': 'Balmora, Ra\'Virr: Trader',
         'vqi016': 'Vivec, Jobasha\'s Rare Books', 'rie9133221ca': 'Ald-ruhn, Codus Callonus: Bookseller',
         'bmtemple': 'Balmora, Temple', 'bmnalcarya': 'Balmora, Nalcarya of White Haven: Fine Alchemist',
         'ri0459bdc228': 'Ald-ruhn, Temple',
         'bmcaius': 'Balmora, Caius Cosades\' House', 'bmfighters': 'Balmora, Guild of Fighters',
         'ri273ed45816': 'Arkngthand, Cells of Hollow Hand', 'bmmages': 'Balmora, Guild of Mages',
         'ri0affe0bf72': 'Arkngthand, Hall of Centrifuge',
         'ri8c361151ce': 'Andrano Ancestral Tomb', 'vpi011': 'Vivec, Library of Vivec',
         'vpi008': 'Vivec, Hall of Wisdom', 'voi016': 'Vivec, St. Olms Underworks',
         'voi008': 'Vivec, St. Olms Canalworks', 'voi024': 'Vivec, St. Olms Waistworks',
         'ri387da53679': 'Urshilaku, Astral Burial', 'ria024431682': 'Urshilaku, Karma Burial',
         'ri5e46caef95': 'Urshilaku, Laterus Burial', 'ri784f882d6d': 'Urshilaku, Juno Burial',
         'rib0a7ba650e': "Sadrith Mora, Wolverine Hall: Mage's Guild", 'ri1fde52a8fa': 'Sadrith Mora, Wolverine Hall',
         'ri3b3af8cbbc': 'Sadrith Mora, Wolverine Hall: Imperial Shrine'}
# what using an item prints (its script's lines first, then the interact done line), and dbg quest's status line
USES = {369136: [
    'Event: Journal notice (text: Your journal has been updated., shown)',
    'Event: Journal updated (id: A1_2_AntabolisInformant, index 7)',
    'Event: Journal entry (id: A1_2_AntabolisInformant, index 7, text: I found the Dwemer puzzle box.)',
    'Event: Quest status (id: A1_2_AntabolisInformant, name: Antabolis Informant, active)',
    'Event: Item added (id: misc_dwrv_ark_cube00, count 1, now 1)'],
    376620: ['Event: Item added (id: misc_skull_llevule, count 1, now 1)']}   # no script: the take alone
TITLES = {'A1_1_FindSpymaster': 'Report to Caius Cosades', 'A1_2_AntabolisInformant': 'Antabolis Informant',
          'A1_4_MuzgobInformant': 'Gra-Muzgob Informant'}
# the stages the image's journal marks finished (Tribunal.esm and Bloodmoon.esm, after Morrowind.esm, which marks none
# of these quests: tools/prepare_world_ui.py journal_assets)
FINISHED = {('A1_1_FindSpymaster', 18), ('A1_2_AntabolisInformant', 20), ('A1_4_MuzgobInformant', 55),
            ('A1_10_MehraMilo', 50), ('A1_7HuleeyaInformant', 50), ('A1_6_AddhiranirrInformant', 45),
            ('A1_V_VivecInformants', 50), ('A1_11_ZainsubaniInformant', 50)}
# the conversation, run by run (dbg autodialogue guided ...): the topic the window reports, an INFO entry of the
# dialogue table, and the Event lines its answer's script prints
TALKS = (
    ('Report to Caius Cosades', 4101, []),
    ('Report to Caius Cosades', 4102, ['Event: Item removed (id: bk_a1_1_caiuspackage, count 1, now 0)']),
    ('Report to Caius Cosades', 4104, [
        'Event: Journal updated (id: A1_1_FindSpymaster, index 14)',
        'Event: Journal entry (id: A1_1_FindSpymaster, index 14, text: I have joined the Blades.)',
        'Event: Quest status (id: A1_1_FindSpymaster, name: Report to Caius Cosades, active)',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Faction rank changed (id: Blades, rank 0, was -1)']),
    ('orders', 4210, [
        'Event: Journal updated (id: A1_1_FindSpymaster, index 18)',
        'Event: Journal entry (id: A1_1_FindSpymaster, index 18, text: Caius gave me 200 drakes.)',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Item added (id: gold_001, count 200, now 287)']),
    ('orders', 4212, []),
    ('orders', 4213, [
        'Event: Journal updated (id: A1_2_AntabolisInformant, index 1)',
        'Event: Journal entry (id: A1_2_AntabolisInformant, index 1, text: Caius told me to see Hasphat Antabolis.)',
        'Event: Quest status (id: A1_2_AntabolisInformant, name: Antabolis Informant, active)',
        'Event: Journal notice (text: Your journal has been updated., shown)']),
    (None, -1, []),
    # the chain's next rung (the opening's run ends before it)
    ('Favor', 4301, [
        'Event: Journal updated (id: A1_2_AntabolisInformant, index 5)',
        'Event: Journal entry (id: A1_2_AntabolisInformant, index 5, text: Hasphat wants a Dwemer puzzle box.)',
        'Event: Journal notice (text: Your journal has been updated., shown)']),
    (None, -1, []),
)
# the waypoint run from puzzle_box: the box given under favor, the notes under Sixth House, goodbye (the engine prints
# the notice first, then the journal line: engine/aga/src/aw_events.c)
NOTES_TALKS = (
    ('Favor', 4302, [
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_2_AntabolisInformant, index 10)',
        'Event: Journal entry (id: A1_2_AntabolisInformant, index 10, text: I gave Hasphat the puzzle box.)',
        'Event: Item removed (id: misc_dwrv_ark_cube00, count 1, now 0)']),
    ('Sixth House', 4310, [
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_2_AntabolisInformant, index 15)',
        'Event: Journal entry (id: A1_2_AntabolisInformant, index 15, text: Hasphat gave me notes for Caius.)',
        'Event: Item added (id: bk_a1_2_antabolistocosades, count 1, now 1)']),
    (None, -1, []),
)
# the waypoint run from hasphat_notes: the notes given under orders, the orders again, goodbye
SHARN_TALKS = (
    ('orders', 4216, [
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_2_AntabolisInformant, index 20)',
        'Event: Journal entry (id: A1_2_AntabolisInformant, index 20, text: I gave Caius the notes.)',
        'Event: Quest status (id: A1_2_AntabolisInformant, name: Antabolis Informant, finished)',
        'Event: Item removed (id: bk_a1_2_antabolistocosades, count 1, now 0)']),
    ('orders', 4214, [
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_4_MuzgobInformant, index 1)',
        'Event: Journal entry (id: A1_4_MuzgobInformant, index 1, text: Caius sent me to Sharn gra-Muzgob.)',
        'Event: Quest status (id: A1_4_MuzgobInformant, name: Gra-Muzgob Informant, active)']),
    (None, -1, []),
)
# the waypoint run from sharn_orders: Sharn's errand, her directions to the tomb with Fireblade, goodbye
ERRAND_TALKS = (
    ('Errand', 4401, [
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_4_MuzgobInformant, index 10)',
        'Event: Journal entry (id: A1_4_MuzgobInformant, index 10, text: Sharn wants the skull of Llevule Andrano.)',
        'Event: Topic added (id: necromancers)']),
    ('Andrano Ancestral Tomb', 4410, [
        'Event: Item added (id: fireblade, count 1, now 1)',
        'Event: Item added (id: sc_taldamsscorcher, count 2, now 2)',
        'Event: Item added (id: sc_vitality, count 2, now 2)',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_4_MuzgobInformant, index 12)',
        'Event: Journal entry (id: A1_4_MuzgobInformant, index 12, text: The tomb is south of Pelagiad.)']),
    (None, -1, []),
)
APPRENTICE = 'quests/main/from_sharn_notes_to_blades_apprentice'
APPRENTICE_STEPS = 125 # tools/macro_library.py expands it to that many steps (each until's body once)
# the waypoint run from sharn_notes: the notes given under orders (the promotion), the scrolls, goodbye
APPRENTICE_TALKS = (
    ('orders', 4230, [
        'Event: Item removed (id: bk_a1_4_sharnsnotes, count 1, now 0)',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_4_MuzgobInformant, index 25)',
        'Event: Journal entry (id: A1_4_MuzgobInformant, index 25, text: Caius was happy with the notes.)',
        'Event: Faction rank changed (id: Blades, rank 1, was 0)']),
    ('Blades Apprentice', 4240, [
        'Event: Item added (id: sc_divineintervention, count 1, now 1)',
        'Event: Item added (id: sc_almsiviintervention, count 1, now 1)',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_4_MuzgobInformant, index 55)',
        'Event: Journal entry (id: A1_4_MuzgobInformant, index 55, text: I am a Blades Apprentice.)']),
    (None, -1, []),
)


def chain_lines(path, args=(), at=None):
    """The steps of a macro with every call expanded as the executor expands it: the called macro's steps, its
    arguments put in for $1, $2 ..., each carrying the line of the call in the top-level file."""
    out = []
    for no, t in script_lines(path):
        for k in range(len(args), 0, -1):
            t = t.replace('$%d' % k, args[k - 1])
        if t.startswith('call '):
            words = shlex.split(t[5:])
            out += chain_lines(ROOT / 'tests' / 'macros' / (words[0] + '.awdbg'), words[1:], at or no)
        else:
            out.append((at or no, t))
    return out


def road_points(entry, after, to):
    """The dbg goto point lines of ENTRY (expanded) between its walk to the reference AFTER and its walk to TO (dbg
    goto ref TO run path, or the use of TO: dbg interact ref TO walk path, rung 1's leg 9 to Caius's door)."""
    texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (entry + '.awdbg'))]
    a = texts.index('dbg goto ref %d run path' % after)
    b = next(i for i, x in enumerate(texts) if i > a and x in ('dbg goto ref %d run path' % to,
                                                               'dbg interact ref %d walk path' % to))
    return [x for x in texts[a:b] if x.startswith('dbg goto point ')]


def leg_walks(entry, after, to):
    """The dbg goto waypoint lines of ENTRY (expanded) between its walk to the reference AFTER and its walk to or use of
    TO (as road_points): the library's waypoint files the leg walks (quests/main/seg_waypoint's first walk and its
    resume)."""
    texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (entry + '.awdbg'))]
    a = texts.index('dbg goto ref %d run path' % after)
    b = next(i for i, x in enumerate(texts) if i > a and x in ('dbg goto ref %d run path' % to,
                                                               'dbg interact ref %d walk path' % to))
    return [x for x in texts[a:b] if x.startswith('dbg goto waypoint ')]


def leg_points(entry, stage, n):
    """The dbg goto point lines of ENTRY (expanded) in leg N of STAGE: from its marker 'echo ladder STAGE: leg N of'
    to the leg's first walk to a reference or use of one."""
    texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (entry + '.awdbg'))]
    a = next(i for i, x in enumerate(texts) if x.startswith('echo ladder %s: leg %d of ' % (stage, n)))
    b = next(i for i, x in enumerate(texts) if i > a and x.startswith(('dbg goto ref ', 'dbg interact ref ')))
    return [x for x in texts[a:b] if x.startswith('dbg goto point ')]


WALK_GOODBYE = ['if screen dialogue', 'dbg autodialogue guided goodbye', 'waitfor line "Autodialogue: done" timeout 120', 'end']


# a fight's end line waited for, and read for how it ended (seg_walked_door_leg): no kill by a command
FIGHT_READS = ('waitfor line "killed, ', 'if line ", 0 killed, "')


def without_walk_goodbyes(texts):
    """The macro steps TEXTS without the Goodbye the shared walks say to a person who stops them to talk (since v0.0.79:
    seg_waypoint, seg_door_leg, seg_walked_door_leg, seg_road_point, seg_sharn_road). It is the first thing in the
    walk's own loop, right after its until; a rung's own goodbye stands after its talk's lines and stays."""
    out, at = [], 0
    while at < len(texts):
        if texts[at:at + 4] == WALK_GOODBYE and at and texts[at - 1].startswith('until '):
            at += 4
        else:
            out.append(texts[at])
            at += 1
    return out


def answers_asked(texts):
    """The guided answers of the macro steps TEXTS in order, without the shared walks' Goodbye (without_walk_goodbyes)."""
    return [t.split(' ', 3)[3] for t in without_walk_goodbyes(texts) if t.startswith('dbg autodialogue guided ')]


def script_lines(path):
    """The steps of a script file as the game reads them: (file line, text), comments and blank lines left out."""
    out = []
    for no, raw in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        t = raw.strip()
        if t and not t.startswith('#') and not t.startswith('//'):
            out.append((no, t))
    return out


def blocks(steps, i=0, closing=False):
    """The steps as a tree: ('step', no, text), ('if', no, text, body, end), ('until', no, text, body, end); an if's
    else is ('else', no, 'else') in its body, the steps after it its else part."""
    out = []
    while i < len(steps):
        no, t = steps[i]
        if t in ('end', 'endif'):
            if closing:
                return out, i
            raise ValueError('end without its block at line %d' % no)
        if t == 'else':
            if not closing:
                raise ValueError('else without its if at line %d' % no)
            out.append(('else', no, t))
            i += 1
            continue
        if t.startswith('if ') or t.startswith('until '):
            body, j = blocks(steps, i + 1, True)
            out.append((t.split(' ', 1)[0], no, t, body, steps[j][0]))
            i = j + 1
            continue
        out.append(('step', no, t))
        i += 1
    return out, i


class Stop(Exception):
    pass


# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a walk, the auto way without its teleport fallback (the shared road segments walk
# since v0.0.75: seg_spared_door_leg, seg_walked_door_leg, seg_urshilaku_door_out, seg_walk_to_door)
WALKED = re.compile(r'^(dbg (?:goto|interact) ref (\d+)) walk path$')
# the wares of the merchants' Barter pages the model knows (DBG-BARTER-BUY-BY-SCRIPT-75, MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75):
# the speaker's record id: {the ware's record id: (its name, its record value, its count on the page[, RESTOCKS])}; the
# value is the record's (Morrowind.esm); the page asks asked(speaker, value) for it (since v0.0.75: aw_dial.c
# AW_DialTradePrice with the speaker's TRADERS terms; before, the model charged the value itself); RESTOCKS marks a
# restocking entry of the speaker's record (a negative count): never used up, its count on the page again after each
# buy (engine/aga/src/aw_mwhost.c AW_MwscriptTrade, TRANSACTIONS-AS-ORIGINAL-75)
RESTOCKS = 'restocks'
WARES = {'jobasha': {'bk_progressoftruth': ('Progress of Truth', 150, 1)},
         'codus callonus': {'bk_words_of_the_wind': ('Words of the Wind', 45, 1)},
         'nibani maesa': {'p_restore_health_c': ('Cheap Restore Health', 15, 3, RESTOCKS),   # her record: x-3, x-1
                          'p_restore_health_s': ('Standard Restore Health Potion', 35, 1, RESTOCKS)},
         'folvys andalor': {'p_restore_health_c': ('Cheap Restore Health', 15, 5),   # her record; her chest:
                            'p_restore_health_s': ('Standard Restore Health Potion', 35, 5),
                            'p_restore_health_q': ('Quality Restore Health', 80, 2),
                            'p_restore_health_e': ('Exclusive Restore Health', 175, 2)},
         'ilen faveran': {'sc_ondusisunhinging': ('Scroll of Ondusi\'s Unhinging', 73, 1)},
         'nalcarya of white haven': {'p_invisibility_e': ('Exclusive Invisibility', 175, 1),
                                     'p_invisibility_s': ('Standard Potion of Invisibility', 35, 1)},
         'ajira': {'p_restore_agility_s': ('Standard Restore Agility', 35, 1),   # her chest (rung 62's Levitation too)
                   'p_levitation_s': ('Standard Rising Force Potion', 35, 1)},
         'sharn gra-muzgob': {'p_restore_agility_s': ('Standard Restore Agility', 35, 3),   # her chest
                              'p_restore_health_s': ('Standard Restore Health Potion', 35, 5),
                              'p_restore_health_q': ('Quality Restore Health', 80, 2)},
         'thorek': {'iron battle axe': ('Iron Battle Axe', 50, 1)},   # his shelf
         'mebestian ence': {'silver war axe': ('Silver War Axe', 120, 1)},   # his chest
         'galbedir': {'sc_ondusisunhinging': ('Scroll of Ondusi\'s Unhinging', 73, 2),
                      'sc_divineintervention': ('Scroll of Divine Intervention', 63, 2)},
         'lloros sarano': {'p_restore_health_c': ('Cheap Restore Health', 15, 5),
                           'p_restore_health_b': ('Bargain Restore Health', 5, 5)},
         'llether vari': {'sc_ondusisunhinging': ('Scroll of Ondusi\'s Unhinging', 73, 2, RESTOCKS)},   # his record: x-2
         # her chest chest_01_v_daynali (the invisibility, rung 50; the Standard Levitation, rung 60) and her crate
         # crate_01_tmtower (the Exclusive Levitation, rung 60), both hers (BARTER-STOCK-OWNED-CONTAINERS-MISSING-75)
         'daynali dren': {'p_invisibility_s': ('Standard Potion of Invisibility', 35, 1),
                          'p_levitation_s': ('Standard Rising Force Potion', 35, 1),
                          'p_levitation_e': ('Exclusive Rising Force Potion', 175, 1)},
         # rung 53: one of each on her, one of each in her closet de_p_closet_02_elegnan (reference 361417)
         'elegnan': {'exquisite_shirt_01': ('Exquisite Shirt', 120, 2), 'exquisite_skirt_01': ('Exquisite Skirt', 120, 2),
                     'exquisite_shoes_01': ('Exquisite Shoes', 80, 2)},
         # rung 54, only with a disease caught from Calvario: her record's x-1 (restocking)
         'sonummu zabamat': {'p_cure_common_s': ('Potion of Cure Common Disease', 20, 1, RESTOCKS)},
         # rung 55: her record's Potion_T_Bug_musk_01 x-1 (restocking)
         'bildren areleth': {'potion_t_bug_musk_01': ('Telvanni Bug Musk', 100, 1, RESTOCKS)},
         # rung 62: Folms Mirel's record (x-5, x-1, restocking); the others' owned chests chest_01_v_potion_al_*
         'folms mirel': {'sc_nerusislockjaw': ('Scroll of Nerusi\'s Lockjaw', 112, 5, RESTOCKS),
                         'sc_summongoldensaint': ('Scroll of Summon Golden Saint', 520, 1, RESTOCKS),
                         'sc_mark': ('Scroll of Mark', 85, 5, RESTOCKS),
                         'sc_leaguestep': ('Scroll of Leaguestep', 85, 5, RESTOCKS)},
         'anis seloth': {'p_levitation_s': ('Standard Rising Force Potion', 35, 1)},
         'ernand thierry': {'p_levitation_s': ('Standard Rising Force Potion', 35, 1),
                            'p_restore_health_q': ('Quality Restore Health', 80, 2)},
         'anarenen': {'p_levitation_s': ('Standard Rising Force Potion', 35, 1)},
         # rung 63: her owned chest de_r_chest_01_potion_al (reference 346764, lock 75) in Tel Aruhn's Tower Entry
         'brarayni sarys': {'p_levitation_s': ('Standard Rising Force Potion', 35, 1)},
         # rung 64: his owned chest chest_01_v_potion_al_02 (reference 437401, lock 75) outside in Sadrith Mora
         'arangaer': {'p_levitation_s': ('Standard Rising Force Potion', 35, 1)},
         # rung 65: his owned chest chest_01_v_potion_al_03 (reference 357905, lock 75) in Therana's Chamber
         'gils drelas': {'p_levitation_s': ('Standard Rising Force Potion', 35, 1)},
         # rung 71: his record's sc_ondusisunhinging x-1 (restocking: one on the page again after each trade)
         'miun_gei': {'sc_ondusisunhinging': ('Scroll of Ondusi\'s Unhinging', 73, 1, RESTOCKS)},
         # rung 73: Dileno Lloran's record's p_levitation_s x-2 and Janand Maulinie's sc_ondusisunhinging x-1 (both
         # restocking); Audenian Valius's record's sc_ondusisunhinging x-2 (restocking) and his owned chest
         # chest_small_01_soulgem (reference 204345, lock 10): three Misc_SoulGem_Petty
         # and the healing potions of the owned chests of Dileno Lloran (409134), Craeita Jullalian (338696), Ernand
         # Thierry (333452) and Sharn gra-Muzgob (332054), bought once each: a chest's wares run out in this build
         # (MERCHANT-RESTOCK-WARES-RUN-OUT-75); Folms Mirel's record's sc_mark and sc_leaguestep x-5 (restocking)
         'dileno lloran': {'p_levitation_s': ('Standard Rising Force Potion', 35, 2, RESTOCKS),
                           'p_restore_health_s': ('Standard Restore Health Potion', 35, 5),
                           'p_restore_health_q': ('Quality Restore Health', 80, 2)},
         'craeita jullalian': {'p_restore_health_q': ('Quality Restore Health', 80, 2)},
         'audenian valius': {'sc_ondusisunhinging': ('Scroll of Ondusi\'s Unhinging', 73, 2, RESTOCKS),
                             'misc_soulgem_petty': ('Petty Soul Gem', 10, 3)},
         'janand maulinie': {'sc_ondusisunhinging': ('Scroll of Ondusi\'s Unhinging', 73, 1, RESTOCKS)},
         # rung 75: Dronos Llervu's record's repair_prongs x-10 (restocking); the Standard Restore Health of Rilvase
         # Avani's chest (reference 341076, x-2) and Nilvyn Drothan's (409115, x-5): restocking in the masters, but a
         # chest's wares run out in this build (MERCHANT-RESTOCK-WARES-RUN-OUT-75), so no RESTOCKS mark
         'rilvase avani': {'p_restore_health_s': ('Standard Restore Health Potion', 35, 2)},
         'nilvyn drothan': {'p_restore_health_s': ('Standard Restore Health Potion', 35, 5),
                            'p_restore_health_q': ('Quality Restore Health Potion', 80, 2)},
         'faras thirano': {'sc_warriorsblessing': ('Scroll of Warrior\'s Blessing', 152, 2, RESTOCKS),
                           'sc_purityofbody': ('Scroll of Purity of Body', 119, 1, RESTOCKS)},
         'galore salvi': {'potion_local_liquor_01': ('Sujamma', 30, 5, RESTOCKS)},
         'dronos llervu': {'repair_prongs': ('Repair Prongs', 6, 10, RESTOCKS)}}
# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the trade terms of every merchant and guide of the main quest's ladder, read from
# their NPC_ records in Morrowind.esm (2026-12-19): (the record's disposition, its race, (Mercantile, Luck, Personality)).
# An autocalc record (a 12-byte NPDT, marked AUTO) has its stats worked out from its level, race and class by
# tools/prepare_combat.py autocalc, the rule engine/aga/src/aw_stats.c derive follows for the actor the engine prices
# with (aw_mwhost.c AW_MwscriptPersons reads its stats): Adondasi Sadalvel level 4, Blatta Hateria 13 (Pauper),
# Flacassia Fauseius 12 (Guild Guide), Navam Veran 0, Seldus Nerendus 3, Selvil Sareloth 1 (Caravaners), Talmeni Drethan
# 2, Valveli Arelas 4, Haema Farseer 4, Tonas Telvani 4 and Sedyni Veran 4 (Shipmasters; the last two the same race,
# class, level and sex, so the same stats)
AUTO = 'autocalc'
TRADERS = {'adondasi sadalvel': (50, 'Dark Elf', (33, 40, 37), AUTO), 'ajira': (50, 'Khajiit', (10, 50, 45)),
           'heifnir': (50, 'Nord', (18, 40, 55)), 'haema farseer': (50, 'Nord', (40, 40, 47), AUTO),
           'tonas telvani': (50, 'Dark Elf', (40, 40, 57), AUTO), 'sedyni veran': (50, 'Dark Elf', (40, 40, 57), AUTO),
           'daynali dren': (50, 'Dark Elf', (10, 50, 54)),
           'blatta hateria': (50, 'Imperial', (63, 50, 76), AUTO), 'codus callonus': (50, 'Imperial', (20, 40, 78)),
           'flacassia fauseius': (50, 'Imperial', (51, 40, 74), AUTO), 'folvys andalor': (50, 'Dark Elf', (10, 40, 66)),
           'galbedir': (50, 'Wood Elf', (10, 40, 45)), 'ilen faveran': (50, 'Dark Elf', (10, 40, 38)),
           'iniel': (50, 'High Elf', (6, 40, 57)), 'jobasha': (50, 'Khajiit', (30, 40, 79)),
           'llether vari': (50, 'Dark Elf', (10, 40, 44)),
           'lloros sarano': (50, 'Dark Elf', (10, 40, 55)), 'masalinie merian': (50, 'Breton', (41, 40, 64)),
           'mebestian ence': (50, 'Breton', (20, 40, 70)), 'nalcarya of white haven': (50, 'High Elf', (15, 50, 53)),
           'navam veran': (50, 'Dark Elf', (29, 40, 28), AUTO), 'nibani maesa': (50, 'Dark Elf', (10, 40, 79)),
           'seldus nerendus': (50, 'Dark Elf', (32, 40, 34), AUTO), 'selvil sareloth': (50, 'Dark Elf', (30, 40, 30), AUTO),
           # the Tribunal ladder's rung 2: Vivec's shipmaster (no faction, tools/prepare_combat.py autocalc at level 3)
           'ano andaram': (50, 'Dark Elf', (38, 40, 44), AUTO),
           'sharn gra-muzgob': (50, 'Orc', (10, 40, 45)), 'talmeni drethan': (50, 'Dark Elf', (36, 40, 52), AUTO),
           'thorek': (50, 'Nord', (25, 40, 35)), 'valveli arelas': (50, 'Dark Elf', (40, 40, 57), AUTO),
           'vevrana aryon': (50, 'Dark Elf', (7, 40, 51)), "ra'virr": (50, 'Khajiit', (20, 40, 59)),
           # rung 53's trader and clothier in Tel Mora, both of no faction
           'berwen': (50, 'Wood Elf', (20, 40, 55)), 'elegnan': (50, 'Wood Elf', (18, 40, 53)),
           # rung 54's wise woman of the Zainab, an Ashlander (her record's stats)
           'sonummu zabamat': (50, 'Dark Elf', (10, 40, 85)),
           # rung 55's enchanter and apothecary in Tel Aruhn, both of no faction (their records' stats)
           'maren uvaren': (50, 'Dark Elf', (20, 40, 50)), 'bildren areleth': (50, 'Dark Elf', (18, 40, 44)),
           # rung 56's shipmaster in Tel Aruhn, of no faction (his record's stats: a 52-byte NPDT, level 4)
           'daynas darys': (50, 'Dark Elf', (34, 40, 47)),
           # rung 60's boats (autocalc: Rindral Dralor a level 4 Rogue, Nireli Farys a level 3 and Gals Arethi a level 4
           # Shipmaster, all three Dark Elves of no faction) and Mistress Dratha (her record's own stats, House
           # Telvanni: her disposition toward the preset character is the Persuasion window's start)
           'rindral dralor': (50, 'Dark Elf', (33, 40, 45), AUTO), 'nireli farys': (50, 'Dark Elf', (38, 40, 54), AUTO),
           'gals arethi': (50, 'Dark Elf', (40, 40, 47), AUTO), 'dratha': (50, 'Dark Elf', (8, 40, 67)),
           # rung 60's sale in Molag Mar (their records' stats: Vasesius Viciulus an Imperial Trader Service, Hakar the
           # Candle a Nord Smith, both of no faction) and rung 62's merchants and guides (their records' stats: Folms
           # Mirel, Ernand Thierry and Anarenen of the Mages Guild, Anis Seloth of House Telvanni; autocalc: the guild
           # guides Emelia Duronia, a level 6 Imperial, and Erranil, a level 12 High Elf)
           'vasesius viciulus': (50, 'Imperial', (25, 40, 91)), 'hakar the candle': (50, 'Nord', (23, 40, 38)),
           'folms mirel': (50, 'Dark Elf', (10, 40, 43)), 'ernand thierry': (50, 'Breton', (10, 50, 47)),
           'anarenen': (50, 'High Elf', (10, 50, 46)), 'anis seloth': (50, 'Dark Elf', (10, 50, 57)),
           'emelia duronia': (50, 'Imperial', (45, 40, 61), AUTO), 'erranil': (50, 'High Elf', (41, 40, 64), AUTO),
           # rung 62's sale in Caldera (his record's stats: Verick Gemain a Breton Trader Service of no faction)
           'verick gemain': (50, 'Breton', (20, 40, 81)),
           # rung 63's merchants in Tel Aruhn (their records' stats: Brarayni Sarys a Dark Elf Alchemist Service, Barusi
           # Venim a Dark Elf Enchanter Service, both of House Telvanni)
           'brarayni sarys': (50, 'Dark Elf', (10, 50, 40)), 'barusi venim': (50, 'Dark Elf', (10, 40, 39)),
           # rung 64's alchemist in Sadrith Mora (his record's stats: Arangaer a Wood Elf Alchemist Service of no
           # faction) and Master Neloth (autocalc: a level 23 Dark Elf Mage of House Telvanni; his record's disposition 30
           # and his terms toward the preset character are the Persuasion window's start, 17)
           'arangaer': (50, 'Wood Elf', (12, 50, 50)), 'neloth': (30, 'Dark Elf', (7, 40, 61), AUTO),
           # rung 65's alchemist in Therana's Chamber and Mistress Therana (their records' stats: Gils Drelas a Dark Elf
           # Alchemist Service, level 15, Therana a Dark Elf Mage, level 44, both of House Telvanni; her record's
           # disposition 50 and her terms toward the preset character are the Persuasion window's start)
           'gils drelas': (50, 'Dark Elf', (10, 50, 43)), 'therana': (50, 'Dark Elf', (9, 40, 100)),
           # rung 67's sale in Vivec (autocalc: Lorbumol gro-Aglakh a level 19 Orc Smith of the Fighters Guild)
           'lorbumol gro-aglakh': (50, 'Orc', (7, 40, 41), AUTO),
           # rung 71's enchanter in Vivec's Foreign Quarter (autocalc: Miun-Gei a level 19 Argonian Enchanter Service of
           # no faction, tools/prepare_combat.py autocalc: Mercantile 7, Luck 40, Personality 46)
           'miun_gei': (50, 'Argonian', (7, 40, 46), AUTO),
           # rung 73's merchants in Vivec (their records' stats: Dileno Lloran a Dark Elf Priest Service of the Temple,
           # level 20, Janand Maulinie a Breton Enchanter Service of the Mages Guild, level 7; autocalc: Audenian
           # Valius a level 10 Imperial Enchanter Service of House Telvanni, tools/prepare_combat.py autocalc: Mercantile
           # 16, Luck 40, Personality 58)
           'dileno lloran': (50, 'Dark Elf', (10, 40, 67)), 'janand maulinie': (50, 'Breton', (10, 40, 45)),
           'craeita jullalian': (50, 'Imperial', (10, 50, 58)),
           'audenian valius': (50, 'Imperial', (16, 40, 58), AUTO),
           # rung 75's smith in Ghostgate (his record's stats: Dronos Llervu a Dark Elf Smith of House Redoran, level 14)
           # and its healers (Rilvase Avani a Dark Elf Healer Service of the Temple, level 9, Nilvyn Drothan a Dark Elf
           # Priest Service of the Temple, level 12)
           'rilvase avani': (50, 'Dark Elf', (10, 40, 64)), 'nilvyn drothan': (50, 'Dark Elf', (10, 40, 60)),
           'dronos llervu': (50, 'Dark Elf', (10, 40, 38)), 'faras thirano': (50, 'Dark Elf', (10, 40, 54)),
           'galore salvi': (50, 'Dark Elf', (10, 40, 79))}
# iBarterSuccessDisposition (Morrowind.esm GMST): what each accepted trade adds to the merchant's disposition for the
# rest of the conversation (engine/aga/src/aw_dialwin.c barter_disposition)
BARTER_SUCCESS = 1
# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the things the run sells, by record id: (the record's name, its value), Morrowind.esm
# (2026-12-19), the value the Sell page's offer is worked out from (aw_mwhost.c ware_of: the record's, the condition
# not counted); the thugs' gear of rung 10 (their NPC_ inventories: urven davor, ethys savil, favel gobor), the iron
# battle axe of rung 2, which the silver war axe of rung 7 replaced, and the two Scrolls of Taldam's Scorcher Sharn
# gra-Muzgob gives for her errand, which no rung reads; the thugs' throwing knives and stars, sold after their gear
# where the fight left any (never counted in the ledger); and rung 49's sale in Dagon Fel (the coordinator's decisions of
# 2026-12-19): the Bonebiter Bow of rung 16 and the two Scrolls of Vitality of Sharn's errands, which no later rung and
# no quest of the masters reads; and rung 50's sale in Tel Mora (the coordinator's decision of 2026-12-19): the four
# Standard Restore Agility of rung 15, which no filter or script of the masters names, and the Corprus weepings of rung
# 23, which only Sul-Matuul's third trial reads (A2_6_Incarnate 10)
SOLD = {'sc_taldamsscorcher': ('Scroll of Taldam\'s Scorcher', 74),
        'bonebiter_bow_unique': ('Bonebiter Bow of Sul-Senipul', 105), 'sc_vitality': ('Scroll of Vitality', 112),
        'p_restore_agility_s': ('Standard Restore Agility', 35), 'ingred_corprus_weepings_01': ('Corprus weepings', 50),
'common_shoes_02': ('Common Shoes', 2), 'cloth bracer left': ('Cloth Left Bracer', 3),
        'cloth bracer right': ('Cloth Right Bracer', 3), 'common_pants_02': ('Common Pants', 4),
        'common_shirt_02_h': ('Common Shirt', 4), 'common_shirt_02_hh': ('Common Shirt', 4),
        'netch_leather_boots': ('Netch Leather Boots', 10), 'steel dagger': ('Steel Dagger', 20),
        'netch_leather_greaves': ('Netch Leather Greaves', 22), 'steel tanto': ('Steel Tanto', 28),
        'netch_leather_cuirass': ('Netch Leather Cuirass', 35),
        'netch_leather_boiled_cuirass': ('Boiled Netch Leather Cuirass', 37),
        'steel shortsword': ('Steel Shortsword', 40), 'iron battle axe': ('Iron Battle Axe', 50),
        'steel throwing knife': ('Steel Throwing Knife', 4), 'steel throwing star': ('Steel Throwing Star', 3),
        # rung 53's sales in Tel Mora (the coordinator's decisions of 2026-12-20): what no INFO condition or script of
        # the three masters reads after Sul-Matuul's third trial (the reading of 2026-12-20): the four Scrolls
        # of Ondusi's Unhinging of rung 47, Progress of Truth of rung 11 (Caius's orders need it absent), the House
        # Dagoth cup of rung 35, the Ring of the Hortator of rung 46 and the Madstone of rung 52
        'sc_ondusisunhinging': ('Scroll of Ondusi\'s Unhinging', 73), 'bk_progressoftruth': ('Progress of Truth', 150),
        'misc_goblet_dagoth': ('House Dagoth cup', 500), 'hortatorring': ('Ring of the Hortator', 658),
        'madstone': ('Madstone of the Ahemmusa', 2000),
        # rung 55's sale in Tel Aruhn (the coordinator's decision of 2026-12-20): the Teeth of rung 46, which only Sul-
        # Matuul's AddItem names, sold to Maren Uvaren by Max Sale (her gold is less than her offer)
        'teeth': ('Teeth of the Urshilaku', 2400),
        # rung 60's sales in Molag Mar (the coordinator's decisions of 2026-12-20): the war lovers' loot no later
        # rung keeps, which no INFO condition or result and no script of the three masters names (the reading of
        # 2026-12-20): one of the two pairs of Bonemold Boots, Ranabi's two gauntlets and Racerbeak, Ulath-Pal's
        # Bonemold Shield, Ashu-Ahhe's Chitin War Axe and Mountain Spirit, Ahaz's Wind of Ahaz; and what the run has no
        # use for, which only an AddItem names: Sharn gra-Muzgob's Fireblade, Ashkhan Kaushad's Wedding Gift and the
        # Intervention scrolls (the run uses no Intervention)
        'bonemold_boots': ('Bonemold Boots', 100), 'bonedancer gauntlet': ('Bonedancer Gauntlet', 130),
        'boneweave gauntlet': ('Boneweave Gauntlet', 130), 'bonemold_shield': ('Bonemold Shield', 170),
        'mountain spirit': ('Mountain Spirit', 3600), 'chitin war axe': ('Chitin War Axe', 19),
        'fireblade': ('Fireblade', 25), 'sc_almsiviintervention': ('Scroll of Almsivi Intervention', 63),
        'sc_divineintervention': ('Scroll of Divine Intervention', 63),
        'exquisite_shirt_01_wedding': ('Ashkhan\'s Wedding Gift', 120), 'racerbeak': ('Racerbeak', 260),
        'wind of ahaz': ('Wind of Ahaz', 380),
        # rung 62's sale in Caldera (the coordinator's decision of 2026-12-20): the Shadow Shield of rung 37, a shield the
        # run fighting with a two-handed axe never wears, which only Sul-Matuul's third trial reads (A2_6_Incarnate 10,
        # behind his answer at 50); its Invisibility is not available after rung 62
        'shadow_shield': ('Shadow Shield', 2400),
        # rung 63's sale in Tel Aruhn (the coordinator's decision of 2026-12-20): Gothren's Daedric Dagger, taken from his
        # body, sold to Barusi Venim by Max Sale (his gold is less than his offer); the guards' weapons stay on them
        'daedric dagger': ('Daedric Dagger', 10000),
        # rung 67's sale in Vivec (the coordinator's decision of 2026-12-20): the Erabenimsun Ashkhan's axe of rung 59,
        # which no INFO condition or script of the three masters names after Han-Ammu's naming, sold to Lorbumol
        # gro-Aglakh by Max Sale (his gold is less than his offer): the gold of the Hlaalu votes bought by their rows
        'war_axe_airan_ammu': ('War Axe of Airan-Ammu', 14500),
        # rung 73's sales (the coordinator's decision of 2026-12-21): the Belt of the Hortator (Crassius Curio's) to
        # Audenian Valius in Vivec and the Thong of Zainab (Ashkhan Kaushad's) to Folms Mirel in Caldera. Outside the
        # INFO results that hand them out ("Hlaalu Hortator" and "Telvanni bride") no script, INFO condition or INFO
        # result of the three masters names either: the gold of the Scrolls of Mark and Leaguestep and of the healing
        # potions
        'hortatorbelt': ('Belt of the Hortator', 1460), 'thong': ('Thong of Zainab', 2400),
        # rung 79's sale below Ghostgate's Tower of Dusk (the declared side rung): the Dwemer Cuirass taken in Odrosal's
        # Dwemer Training Academy in rung 78 (reference 258067, no owner), which no INFO condition or result and no script
        # of the three masters names: the gold of the pillars and prongs before the last fights
        'dwemer_cuirass': ('Dwemer Cuirass', 1050),
        'amulet of 6th house': ('6th House Amulet', 2000)}
# the merchants' own gold (NPC_ NPDT), which a sale takes from; the model's other merchants hold 1000
MERCHANT_GOLD = {"ra'virr": 600, 'heifnir': 700, 'daynali dren': 3999, 'berwen': 600, 'elegnan': 300,
                 'sonummu zabamat': 200, 'maren uvaren': 750, 'bildren areleth': 325, 'vasesius viciulus': 1000,
                 'hakar the candle': 1300, 'folms mirel': 1050, 'ernand thierry': 300, 'anarenen': 400,
                 'anis seloth': 800, 'verick gemain': 1100, 'brarayni sarys': 450, 'barusi venim': 1200,
                 'arangaer': 500, 'gils drelas': 600, 'lorbumol gro-aglakh': 4000, 'miun_gei': 1500,
                 'dileno lloran': 500, 'audenian valius': 850, 'janand maulinie': 650, 'dronos llervu': 1050,
                 'rilvase avani': 350, 'nilvyn drothan': 150, 'craeita jullalian': 400,
                 'faras thirano': 1400, 'galore salvi': 650, 'galbedir': 900}
# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, the armour before the tomb (quests/main/from_tax_gold_to_armour): Arrille of Seyda
# Neen (Morrowind.esm, NPC arrille: a level 15 High Elf Trader of no faction, disposition 50, Mercantile 20, Luck 40,
# Personality 83, gold 800) and the pieces the crate 371117 and the basket 331661 of his tradehouse hold
TRADERS['arrille'] = (50, 'High Elf', (20, 40, 83))
MERCHANT_GOLD['arrille'] = 800
WARES['arrille'] = {'imperial_chain_cuirass': ('Imperial Chain Cuirass', 90, 1), 'chitin cuirass': ('Chitin Cuirass', 45, 1),
                    'iron_shield': ('Iron Shield', 34, 1), 'iron_helmet': ('Iron Helmet', 30, 1),
                    'imperial_chain_coif_helm': ('Imperial Chain Coif', 35, 1), 'chitin boots': ('Chitin Boots', 13, 1),
                    'chitin pauldron - left': ('Chitin Left Pauldron', 16, 1),
                    'chitin pauldron - right': ('Chitin Right Pauldron', 16, 1),
                    'chitin guantlet - left': ('Chitin Left Gauntlet', 9, 1),
                    'chitin guantlet - right': ('Chitin Right Gauntlet', 9, 1)}
# the Tribunal ladder's gold rung (STORYLINE-SMOKE-STACK-73, quests/tribunal/from_hideout_jumps_to_db_gear_sold): the
# smith Bols Indalen in Mournhold's Craftsmen's Hall (his record's stats, Tribunal.esm: a level 15 Dark Elf Smith of no
# faction), his own gold, and the Dark Brotherhood armour the Manor District's assassins wear (Tribunal.esm ARMO: the
# record's name and value)
TRADERS['bols indalen'] = (50, 'Dark Elf', (6, 40, 38))
MERCHANT_GOLD['bols indalen'] = 8000
# the ladder's paid training (STORYLINE-SMOKE-STACK-73, quests/tribunal/from_db_gear_sold_to_light_armor_trained): the
# trainer Bakh gro-Sham in Mournhold's The Winged Guar (Tribunal.esm, an Orc "agent" of no faction, autocalculated at
# level 35: Mercantile 71, Luck 40, Personality 100), the original's iTrainingMod (Morrowind.esm GMST), and the player's base
# skill where each paidtrain stage's lessons start in the model's run (the preset character's Light Armor as the armour
# worn since rung 0 raised it: the model's figure; in play the game's own base decides the price, and the rungs after it
# read the player's real gold at their start and end)
TRADERS['bakh gro-sham'] = (50, 'Orc', (71, 40, 100), AUTO)
TRAINING_MOD = 10
TRAINED_FROM = {(ql.TR_TRAINED, 'lessons'): 20}
SOLD.update({'darkbrotherhood helm': ('Dark Brotherhood Helm', 200),
             'darkbrotherhood cuirass': ('Dark Brotherhood Cuirass', 1000),
             'darkbrotherhood greaves': ('Dark Brotherhood Greaves', 100),
             'darkbrotherhood pauldron_l': ('Dark Brotherhood Left Pauldron', 500),
             'darkbrotherhood pauldron_r': ('Dark Brotherhood Right Pauldron', 500),
             'darkbrotherhood gauntlet_l': ('Dark Brotherhood Left Gauntlet', 200),
             'darkbrotherhood gauntlet_r': ('Dark Brotherhood Right Gauntlet', 200),
             'darkbrotherhood boots': ('Dark Brotherhood Boots', 500)})
# the faction of each ladder speaker who has one (NPC_ ANAM), and the reactions the faction term reads (FACT ANAM/INTV:
# each speaker's faction toward the factions the player joins on the main quest, the Blades and the Ashlanders, and
# their own), from Morrowind.esm (2026-12-19)
SPEAKER_FACTION = {'ajira': 'mages guild', 'flacassia fauseius': 'mages guild', 'galbedir': 'mages guild',
                   'iniel': 'mages guild', 'masalinie merian': 'mages guild', 'sharn gra-muzgob': 'mages guild',
                   'nibani maesa': 'ashlanders', 'lloros sarano': 'redoran', 'folvys andalor': 'temple',
                   'ilen faveran': 'temple', 'daynali dren': 'telvanni', 'sonummu zabamat': 'ashlanders',
                   'dratha': 'telvanni', 'folms mirel': 'mages guild', 'ernand thierry': 'mages guild',
                   'anarenen': 'mages guild', 'emelia duronia': 'mages guild', 'erranil': 'mages guild',
                   'anis seloth': 'telvanni', 'brarayni sarys': 'telvanni', 'barusi venim': 'telvanni',
                   'neloth': 'telvanni', 'gils drelas': 'telvanni', 'therana': 'telvanni',
                   'lorbumol gro-aglakh': 'fighters guild', 'dileno lloran': 'temple', 'audenian valius': 'telvanni',
                   'janand maulinie': 'mages guild', 'craeita jullalian': 'mages guild', 'dronos llervu': 'redoran',
                   'rilvase avani': 'temple',
                   'nilvyn drothan': 'temple', 'faras thirano': 'temple', 'galore salvi': 'redoran'}
FACTIONS = ('ashlanders', 'blades', 'fighters guild', 'mages guild', 'redoran', 'temple', 'telvanni')
REACTIONS = {('ashlanders', 'ashlanders'): 3, ('ashlanders', 'blades'): -1, ('blades', 'blades'): 3,
             ('blades', 'ashlanders'): -1, ('mages guild', 'ashlanders'): -1, ('redoran', 'ashlanders'): -2,
             ('temple', 'blades'): -1, ('temple', 'ashlanders'): -1,
             ('telvanni', 'telvanni'): 3, ('telvanni', 'ashlanders'): -1, ('telvanni', 'mages guild'): -3,
             ('telvanni', 'redoran'): -1, ('telvanni', 'temple'): -1,
             # rung 67's smith (FACT Fighters Guild; none toward the Blades or House Telvanni)
             ('fighters guild', 'fighters guild'): 3, ('fighters guild', 'ashlanders'): -2,
             ('fighters guild', 'mages guild'): 1, ('fighters guild', 'redoran'): 1, ('fighters guild', 'temple'): -1}
# the preset character (dbg aw hors: a Nord Barbarian, engine/aga/src/aw_character.c AW_CharacterHors), rested: the
# Nord's Personality 30 and Luck 40, Mercantile 5 (a miscellaneous skill of the class); the level-ups on the way are not
# counted (a term the prices rest on); the game settings the prices read (Morrowind.esm GMST)
HORS = dict(mercantile=5, luck=40, personality=30, fatigue=1.0, race='Nord')
TRADE = {'settings': {'fFatigueBase': 1.25, 'fFatigueMult': 0.5, 'fDispRaceMod': 5.0, 'fDispPersonalityMult': 0.5,
                      'fDispPersonalityBase': 50.0, 'fDispFactionMod': 3.0, 'fDispFactionRankBase': 1.0,
                      'fDispFactionRankMult': 0.5, 'fDispCrimeMod': 0.0, 'fDispDiseaseMod': -10.0,
                      'fDispWeaponDrawn': -5.0},
         'factions': list(FACTIONS),
         'reactions': [(FACTIONS.index(a), FACTIONS.index(b), r) for (a, b), r in sorted(REACTIONS.items())]}
GOLD = re.compile(r'gold_001, count (\d+)')
CENSUS_GOLD = 87   # the preset character's gold out of the census office (test_the_two_kits_fit_the_gold_carried)
FARE =re.compile(r'(\d+) gold before the barter|, (\d+) gold, \d+ hours')
# a rung's join or promotion (its effect or line: Event: Faction rank changed (id: FACTION, rank N))
RANK_EVENT = re.compile(r'Faction rank changed \\\(id: ([a-z ]+), rank (\d+)')


def trade_terms(speaker, ranks=None, trades=0):
    """(the speaker's terms for tools/dialogue_lut.py's prices, the derived disposition toward the preset character):
    the record's disposition, the same race's bonus, the Personality term and the faction term (aw_dial.c
    AW_DialDisposition, by tools/dialogue_lut.py derived_disposition): RANKS {faction: rank} the player holds then, the
    speaker's faction's reaction toward them (the lowest), or its own reaction for a member. TRADES: the trades accepted
    before in this conversation, each of which raised the speaker's disposition by iBarterSuccessDisposition (1 in
    Morrowind.esm) for the rest of it (engine/aga/src/aw_dialwin.c barter_disposition; the goodbye writes the original
    back, so the next conversation starts from the record's again)."""
    import dialogue_lut as D
    disposition, race, (merc, luck, pers) = TRADERS[speaker][:3]
    x = D.derived_disposition(TRADE, disposition + trades * BARTER_SUCCESS, race == HORS['race'], HORS['personality'],
                              0, SPEAKER_FACTION.get(speaker), {f: (r, False) for f, r in (ranks or {}).items()})
    return dict(mercantile=merc, luck=luck, personality=pers, fatigue=1.0), x


def asked(speaker, value, fare=False, buying=True, ranks=None, trades=0):
    """What SPEAKER's page asks the preset character for a ware of VALUE (aw_dial.c AW_DialTradePrice: the offer, at
    least three quarters of the value; BUYING false: what the page gives for it, at most three quarters), or for a ride
    whose fare is VALUE (FARE: AW_DialBarterOffer, no hold: aw_dialwin.c, the travel menu's fares); RANKS the player's
    faction ranks then (ranks_at); TRADES the trades accepted before in the same conversation (trade_terms)."""
    import dialogue_lut as D
    npc, disposition = trade_terms(speaker.lower(), ranks, trades)
    if fare:
        return D.barter_offer(TRADE, value, True, HORS, npc, disposition)
    return D.trade_price(TRADE, value, buying, HORS, npc, disposition)


_LIBRARY = []


def ladder_chain(last):
    """The entries from rung 1 (or the opening's restart) to LAST, by each entry's start row (save S from E)."""
    import macro_library as ml
    if not _LIBRARY:
        _LIBRARY.append(ml.Library(ROOT))
    lib = _LIBRARY[0]
    chain, at = [], last
    while at:
        chain.insert(0, at)
        entry = lib.get(at)
        if entry is None:   # a rung whose start row names an entry the library does not hold (yet): refused by name
            raise ValueError('the ladder\'s chain to %s: no entry %s in the macro library (named by the start row of %s)'
                             % (last, at, chain[1] if len(chain) > 1 else last))
        st = entry['header'].get('start') or {}
        # a rung on a stated start (STATED, in play) runs on through the last rung written before its stretch
        at = st.get('from') if st.get('kind') == 'save' else STATED.get(at, (None,))[0] if st.get('kind') == 'in-play' \
            else None
    return chain


# MSQ-HLAALU-HORTATOR-NOT-ON-LADDER-75 (the coordinator, 2026-12-20): rungs written on a stated start while the rungs
# before them are written: {the rung: (the last rung written before the stretch, the purse stated, the entry whose save
# it stands for)}. Its chain runs on through that rung (the faction ranks and prices it starts with), and the ledger
# sets the purse to the stated figure at its start, a named row ('stated: ...', never a reset to nothing); it stands
# only while that entry is missing. None now: the Hlaalu Hortator's rung 67 was written on one (the state rung 66's save
# telvanni_hortator was stated to leave on Vos' dock, through rung 62, the purse 1450) while the Telvanni rungs 63 to 66
# were written; since they were merged (2026-12-20) its start row is that save and its chain and purse run on through
# rung 66 (tests/test_quest_ladder_hlaalu.py).
YNGLING = 'quests/main/from_telvanni_hortator_to_yngling_vote'
STATED = {}


def rank_changes(spec):
    """{faction: rank} a ladder stage's joins and promotions set (its effects' and lines' rank events)."""
    out = {}
    for pat, _ in tuple(spec.get('effects') or ()) + tuple(spec.get('lines') or ()):
        m = RANK_EVENT.search(pat)
        if m:
            out[m.group(1)] = int(m.group(2))
    return out


_RANKS = {}


def ranks_at(quest):
    """The player's faction ranks as the rung QUEST starts ({faction: rank}): the joins and promotions of the rungs
    before it on its chain, read from tools/quest_ladder.py's stages."""
    if quest not in _RANKS:
        ranks = {}
        for name in ladder_chain(quest)[:-1]:
            for spec in ql.QUESTS.get(name, {}).get('stages', ()):
                ranks.update(rank_changes(spec))
        _RANKS[quest] = ranks
    return dict(_RANKS[quest])


def speaker_id(shown):
    """The record id behind the name SHOWN (ql.SHOWN_NAMES turned round; else the name in lower case), the key of the
    merchant tables."""
    return {v: k for k, v in ql.SHOWN_NAMES.items()}.get(shown, shown.lower())


def prices(speaker, value, count=1, ranks=None, after=0, buying=True):
    """The gold of each of COUNT trades of a thing of VALUE on SPEAKER's page, one by one as dbg barter buy or sell
    makes them, AFTER trades accepted before in the same conversation (each trade raises the disposition the next is
    priced at: trade_terms)."""
    return [asked(speaker, value, buying=buying, ranks=ranks, trades=after + k) for k in range(count)]


def buy_floor(speaker, value, reserve, ranks=None):
    """The gold the purse must hold before a purchase of VALUE from SPEAKER so that RESERVE stays after it, whatever he asks
    (quests/main/seg_buy_fitting, FLOOR): the reserve and his price with a weapon drawn (fDispWeaponDrawn off his
    disposition), the one thing on the way to him that raises it."""
    return reserve + asked(speaker, value, ranks=ranks, trades=int(TRADE['settings']['fDispWeaponDrawn']))


def fitting(spec, purse, ranks=None):
    """The pieces of a buy stage's spec 'order' the PURSE buys, one of each in the order, each while it holds the piece's
    gold floor (buy_floor): ((piece, 1), ...)."""
    out, who = [], spec['speaker']
    for item in spec['order']:
        value = WARES[who][item][1]
        if purse >= buy_floor(who, value, spec['reserve'], ranks):
            purse -= asked(who, value, ranks=ranks, trades=len(out))
            out.append((item, 1))
    return tuple(out)


def paid(speaker, item, count=1, quest=None, after=0):
    """The gold SPEAKER's page takes for COUNT of ITEM (WARES' value, as the page asks it, with the player's faction
    ranks as the rung QUEST starts, AFTER trades before in the conversation): the model's own price."""
    return sum(prices(speaker, WARES[speaker][item][1], count, ranks_at(quest) if quest else None, after))


def got(speaker, item, count=1, quest=None, after=0):
    """The gold SPEAKER's page gives for COUNT of the player's ITEM (SOLD's value, as the page offers it, with the
    player's faction ranks as the rung QUEST starts, AFTER trades before in the conversation)."""
    return sum(prices(speaker, SOLD[item][1], count, ranks_at(quest) if quest else None, after, buying=False))


def stage_trades(quest, sid):
    """The buy or sell stage SID of the rung QUEST, ware by ware as its one conversation makes them: (item, count, the
    gold of each trade), each priced after the trades before it (the same rule as ladder_gold); a sale by Max Sale
    (the spec's max) gets no more than the merchant's gold left (MERCHANT_GOLD), as ladder_gold counts it; none for a
    rung without that stage (the tests that need it then fail by name, not the module)."""
    found = [s for s in ql.QUESTS[quest]['stages'] if s['id'] == sid]
    if not found:
        return []
    spec = found[0]
    buying, rows, trades = spec['kind'] == 'buy', [], 0
    left = MERCHANT_GOLD.get(spec['speaker'], 1000)
    for item, count in spec.get('wares') or ((spec['item'], spec.get('count', 1)),):
        value = WARES[spec['speaker']][item][1] if buying else SOLD[item][1]
        each = prices(spec['speaker'], value, count, ranks_at(quest), trades, buying)
        if spec.get('max') and not buying:
            kept = []
            for price in each:
                price = left if price > left > 0 else price
                kept.append(price)
                left -= price
            each = kept
        rows.append((item, count, each))
        trades += count
    return rows


def stage_sales(quest, sid):
    """stage_trades of a sell stage."""
    return stage_trades(quest, sid)


def ride(speaker, fare, quest=None):
    """The gold SPEAKER's travel menu takes for a row whose master fare is FARE (as the menu asks it in rung QUEST)."""
    return asked(speaker, fare, fare=True, ranks=ranks_at(quest) if quest else None)


def offered(speaker, value, buying=True, ranks=None):
    """The offer on SPEAKER's page for a ware of VALUE before the page's hold (aw_dial.c AW_DialBarterOffer)."""
    import dialogue_lut as D
    npc, disposition = trade_terms(speaker.lower(), ranks)
    return D.barter_offer(TRADE, value, buying, HORS, npc, disposition)


def ladder_gold(last):
    """The main quest's gold, rung by rung, from rung 1 (quests/main/chain_to_puzzle_box, the census office's 87) to
    the entry LAST, by each entry's start row (save S from E): [(entry, [(stage id, gold change, what)])], each change
    in the stage's order: the rewards and tributes its lines and effects name (gold_001 with a count), its purchases
    (each ware at the price its speaker's page asks, from WARES' record values), its sales (each thing at what the
    page offers for it, from SOLD's record values), its paid rides (the fare its master names, as the speaker's
    page asks it) and the bribes its persuasion steps pay (BRIBES_PAID), each priced with the faction ranks the player
    holds at that stage (the joins and promotions of the stages before it); a buy or sell stage is one conversation,
    each of its trades one at a time, priced after the ones before it (prices), and a sale's every offer within the
    merchant's own gold then (MERCHANT_GOLD, plus what the rung paid it, less what it paid), else a ValueError. Read
    from tools/quest_ladder.py QUESTS, never typed."""
    chain = ladder_chain(last)
    out, ranks = [], {}
    for name in chain:
        changes = [('start', CENSUS_GOLD, 'the census office\'s gold')] if name == chain[0] else []
        held = {}   # each merchant's own gold in this rung's run: its record's, plus what it was paid, less what it paid
        for spec in ql.QUESTS[name]['stages']:
            for pat, _ in tuple(spec.get('effects') or ()) + tuple(spec.get('lines') or ()):
                m = GOLD.search(pat)
                if m:
                    n = int(m.group(1))
                    changes.append((spec['id'], -n if 'removed' in pat else n, 'reward or tribute'))
            if spec['kind'] == 'loot':   # a body the game places dead, its gold exact (stage_loot)
                changes.append((spec['id'], spec['purse_rise'], 'the gold on the body of %s' % spec['body']))
            if spec['kind'] in ('buy', 'sell'):   # one conversation: each trade raises the next one's disposition
                trades, who = 0, spec['speaker']
                wares = spec.get('wares')
                if spec.get('order'):   # the pieces the purse of this moment buys with its reserve kept
                    wares = fitting(spec, sum(c for _, rows in out for _, c, _ in rows) + sum(c for _, c, _ in changes),
                                    ranks)
                for item, count in wares if wares is not None else ((spec['item'], spec.get('count', 1)),):
                    buying = spec['kind'] == 'buy'
                    value = WARES[who][item][1] if buying else SOLD[item][1]
                    each = prices(who, value, count, ranks, trades, buying)
                    trades += count
                    purse = held.setdefault(who, MERCHANT_GOLD.get(who, 1000))
                    for k, price in enumerate(each):
                        # a sell stage with spec 'max' (the original's Max Sale, dbg barter sell ITEM N max, worker
                        # barterui75's word): an offer over the merchant's gold is set to that gold
                        if not buying and spec.get('max') and price > purse > 0:
                            price = each[k] = purse
                        # the Barter page refuses an offer the merchant cannot pay (aw_barter_rules.c AW_BarterSell,
                        # sBarterDialog2), and dbg barter sell makes no lower offer: a sale over its gold is no sale
                        if not buying and price > purse:
                            raise ValueError('%s: stage %s: %s offers %d for %s (%d of %d), and holds %d: the page '
                                             'refuses it, the merchant cannot pay' % (name, spec['id'], who, price, item,
                                                                                      k + 1, count, purse))
                        purse += price if buying else -price
                    held[who] = purse
                    at = '%d' % each[0] if each[0] == each[-1] else '%d to %d' % (each[0], each[-1])
                    changes.append((spec['id'], -sum(each) if buying else sum(each),
                                    '%d %s %s %s' % (count, item, 'at' if buying else 'sold at', at)))
            # QUEST-LADDER-BRIBES-NOT-IN-LEDGER-75: a persuasion step's bribes, each success's gold off the purse
            # (aw_dialwin.c persuade: the row's gold taken only on success); how many the game's rolls give is the
            # model's run's (BRIBES_PAID), never a free try
            for sid, _ in spec.get('steps') or ():
                if sid in ql.BRIBE:
                    if (name, spec['id']) not in BRIBES_PAID:
                        raise ValueError('%s: stage %s: %s names no count of successful bribes (BRIBES_PAID)' % (
                            name, spec['id'], sid))
                    n = BRIBES_PAID[(name, spec['id'])]
                    changes.append((spec['id'], -n * ql.BRIBE[sid], '%d successful %s of %d gold to %s (the model\'s '
                                                                    'run; the game\'s rolls decide)' % (
                                                                        n, sid, ql.BRIBE[sid], spec['speaker'])))
            if spec['kind'] == 'travel':
                m = FARE.search(spec.get('master', ''))
                if not m:   # an unread fare is never a free ride
                    raise ValueError('%s: travel stage %s names no fare in its master' % (name, spec['id']))
                fare = asked(spec['speaker'], int(m.group(1) or m.group(2)), fare=True, ranks=ranks)
                changes.append((spec['id'], -fare, 'the ride by %s' % spec['speaker']))
            # STORYLINE-SMOKE-STACK-73: a paidtrain stage's lessons, each priced as the trainer's page asks it (the
            # original's iTrainingMod times the base, through his barter offer: asked with fare), from the base the
            # model's run starts them at (TRAINED_FROM; in play the game's own base decides) up by one a lesson
            if spec['kind'] == 'paidtrain':
                if (name, spec['id']) not in TRAINED_FROM:
                    raise ValueError('%s: paidtrain stage %s names no base skill its lessons start from (TRAINED_FROM)'
                                     % (name, spec['id']))
                base = TRAINED_FROM[(name, spec['id'])]
                each = [asked(spec['speaker'], TRAINING_MOD * (base + k), fare=True, ranks=ranks)
                        for k in range(spec['lessons'])]
                changes.append((spec['id'], -sum(each), '%d lessons of %s from %d by %s at %d to %d' % (
                    spec['lessons'], spec['skill'], base, spec['speaker'], each[0], each[-1])))
            ranks.update(rank_changes(spec))
        out.append((name, changes))
    return out


# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (the coordinator, 2026-12-19: the ledger never resets to zero; a shortfall is covered
# by a counted sale of loot or named as a gap with its size): the rungs where the gold at the asked prices runs short and
# no counted sale of loot picked up on the road covers it yet. Each is named here; its size is the ledger's own
# (ledger()), never typed. None since rung 15's sale (gearsale, the coordinator's decision of 2026-12-19: the two
# Exclusive Restore Health of rung 20 left on Folvys Andalor's page, the thugs' gear of rung 10 sold to Ra'Virr; since
# v0.0.79 sold in rung 10, stage thugsale, rung 15's sale the axe and the scrolls): up to
# then rung 16 (the healing for the wraith on Nibani Maesa's page) lacked 67 and rung 18 (the two rides back to Caius,
# paid before his 800) 49. The tomb's foes (quests/main/tomb_walk_to_llevule_skull) are fought only when they attack,
# so no body there is certain, and loot that may not be there is never counted.
GAPS = {}
# QUEST-LADDER-BRIBES-NOT-IN-LEDGER-75 (the coordinator, 2026-12-20): the bribes a talk stage's persuade: step pays,
# (rung, stage): the successful tries of the model's run (each takes the row's gold, aw_dialwin.c persuade; a failure
# takes none). Rung 51's Hlireni Indavel: SafeRun's BRIBES, five successes of seven Bribe 10 (50 gold). In play the
# game's rolls decide (the persuasion formula's runs for her: a median of 70 gold, p90 140, at most the 155 the purse held);
# the rungs after it read the player's real gold at their start and end, beside the ledger's figure.
# Rung 59's Han-Ammu (the coordinator, 2026-12-20: Bribe 10 to disposition 90 with the weapon put away): seven
# successes of thirteen (70 gold, HanAmmuRun's BRIBES in tests/test_quest_ladder_zainab.py); in play from his derived 49
# the 160 the purse holds reach 90 in 89.1 % of the persuasion formula's runs (a median of 70 gold, p90 130).
# Rung 60's Mistress Dratha: DrathaVoteRun's DRATHA_BRIBES, three successes of four Bribe 100 from her 37 to 80
# (300 gold; her runs: a median of 300, p90 400).
# Rung 64's Master Neloth: NelothVoteRun's NELOTH_BRIBES, four successes of five Bribe 100 from his 17 to 70 (400 gold;
# his runs: a median of 400, p90 500).
# Rung 65's Mistress Therana: TheranaVoteRun's THERANA_BRIBES, four successes of five Bribe 100 from her 37 to 80 (400
# gold; her runs: a success 81 % of the time, a median of 400, p90 500).
# Rung 68's Orvas Dren: DrenVoteRun's DREN_BRIBES (tests/test_quest_ladder_hlaalu.py), five successes of six Bribe 100
# from his derived 0 to 70 (500 gold; his runs: a median of 500, p90 600, p99 700, the worst case allowed for 900).
DREN = 'quests/main/from_yngling_vote_to_dren_vote'
# Rung 69's two votes (Nevena Ules, Velanda Omani) take no gold: the ladder's purse passes through unchanged
OMANI = 'quests/main/from_dren_vote_to_omani_vote'
# Rung 70's Crassius Curio: his row takes 1000 drakes (no persuasion; his start checks that floor)
CURIO = 'quests/main/from_omani_vote_to_hlaalu_hortator'
# Rungs 71 and 72 (Hortator and Nerevarine): Miun-Gei's Open scrolls, Archcanon Saryoni's keys; Lord Vivec's plan
SARYONI = 'quests/main/from_hlaalu_hortator_to_saryoni_keys'
VIVEC_PLAN = 'quests/main/from_saryoni_keys_to_vivec_plan'
# Rung 73: the kit of the last rungs bought in Vivec, then the guild guide to Balmora (no income)
GHOSTGATE_KIT = 'quests/main/from_vivec_plan_to_ghostgate_kit'
# Rung 74: the road from the Guild of Mages of Balmora to Ghostgate walked and run (no gold)
GHOSTGATE = 'quests/main/from_ghostgate_kit_to_ghostgate'
BLESSED = 'quests/main/from_ghostgate_to_ghostgate_blessed'
# Rung 76: through Ghostgate by its switches to the Ghostgate Shrine (a soul gem, no gold)
GHOSTFENCE = 'quests/main/from_ghostgate_blessed_to_ghostfence'
# its fallback without the Mark (MARK-RECALL-73 not seen in play yet), over the same save
GHOSTFENCE_UNMARKED = GHOSTFENCE + '_unmarked'
# Rung 77: on foot to Citadel Vemynal, Dagoth Vemyn fought and Sunder taken from his body (no gold)
SUNDER = 'quests/main/from_ghostfence_to_sunder'
# Rung 78: on foot from Citadel Vemynal to Citadel Odrosal, Keening taken in its Tower (no gold)
KEENING = 'quests/main/from_sunder_to_keening'
# Rung 79: home by the Scroll of Leaguestep, the amulet and the cuirass sold, the last fights' things bought at
# Ghostgate; its fallback on foot (MARK-RECALL-73 not seen in play yet) over the same save
KEENING_SOLD = 'quests/main/from_keening_to_keening_sold'
KEENING_SOLD_ON_FOOT = KEENING_SOLD + '_on_foot'
# Rung 80: the gear repaired and the fight blessings renewed at Ghostgate, on foot round the crater's north rim and
# down to Dagoth Ur's citadel, its crank turned and its door run through (the prongs and the four donations)
FACILITY = 'quests/main/from_keening_sold_to_facility'
# Rung 81: Wraithguard and Sunder taken up, down through the Facility to its Cavern, Dagoth Ur spoken with and his
# first body fought to its death (nothing paid)
DAGOTH_UR = 'quests/main/from_facility_to_dagoth_ur'
# Rung 82: into Akulakhan's Chamber, the Heart of Lorkhan struck with Sunder and then with Keening until it falls, the
# end begun off the bridge (C3_DestroyDagoth 20; nothing paid)
HEART_STRUCK = 'quests/main/from_dagoth_ur_to_heart'
AZURA_END = 'quests/main/from_heart_to_the_end'
BRIBES_PAID = {('quests/main/from_potion_bought_to_ald_daedroth_safe', 'hlireni'): 5,
               ('quests/main/from_war_lovers_to_erabenimsun_nerevarine', 'hanammu'): 7,
               ('quests/main/from_erabenimsun_nerevarine_to_dratha_vote', 'dratha'): 3,
               ('quests/main/from_gothren_dead_to_neloth_vote', 'neloth'): 4,
               ('quests/main/from_neloth_vote_to_telvanni_named', 'therana'): 4, (DREN, 'dren'): 5,
               # the Tribunal ladder's rung 2: a Royal Guard of the Reception Area from his derived 39 to 40, one
               # success of one Bribe 10 (MournholdRun in tests/test_quest_ladder_tribunal.py)
               ('quests/tribunal/from_db_guard_word_to_mournhold', 'royalguard'): 1}
# The worst case a floor allows for (the coordinator, 2026-12-20, on rung 68: the start's floor is the worst case its
# header states, never the model's run, so a run that starts with too little stops at the start by name and never
# halfway through the bribes): (rung, stage): the successful bribes gold_floor counts for that stage in place of the
# model's BRIBES_PAID. Rung 68's Orvas Dren: nine Bribe 100, 900 gold, the worst case its header allows for.
BRIBES_WORST = {(DREN, 'dren'): 9}
BRIBE_ROW = re.compile(r'^\d+ successful ')
# The rungs whose gold checks are floors (the coordinator, 2026-12-20): after rung 51 the purse in play differs from the
# ledger's by what the game's rolls gave its bribes, so a check there asks only what the rung's next purchases need
# (gold_floor), and the console's real purse is read beside an echo of the ledger's figure: a check never fails while
# the purchases would go through.
GOLD_FLOORS = {'quests/main/from_ahemmusa_nerevarine_to_zainab_task',
               'quests/main/from_zainab_bride_asked_to_falura_presents',
               'quests/main/from_erabenimsun_nerevarine_to_dratha_vote',
               'quests/main/from_aryon_vote_to_telvanni_kit',
               'quests/main/from_telvanni_kit_to_gothren_dead',
               'quests/main/from_gothren_dead_to_neloth_vote',
               'quests/main/from_neloth_vote_to_telvanni_named',
               'quests/main/from_telvanni_named_to_telvanni_hortator', YNGLING, DREN, CURIO, SARYONI, GHOSTGATE_KIT,
               'quests/main/from_ghostgate_to_ghostgate_blessed', KEENING_SOLD, KEENING_SOLD_ON_FOOT,
               FACILITY}

# A sale's check that asks what a later rung's purchase needs, never the ledger's figure: (rung, stage): (the merchant of
# the next purchase, its ware, the gold that must stay after it). Rung 10's sale of the thugs' gear (since v0.0.79): in
# play the purse there was 19 under the ledger's (210 of 229) and the gear's wear lowers its offers, so the check asks
# what leaves 60 gold after Progress of Truth at Jobasha's highest price, for the ride of rung 12 and the next
STAGE_FLOORS = {('quests/main/from_mehra_milo_to_huleeya', 'thugsale'): ('jobasha', 'bk_progressoftruth', 60)}


def stage_floor(quest, sid):
    """The gold the check of the stage SID of the rung QUEST asks by STAGE_FLOORS, None where it names none."""
    if (quest, sid) not in STAGE_FLOORS:
        return None
    who, item, reserve = STAGE_FLOORS[(quest, sid)]
    return buy_floor(who, WARES[who][item][1], reserve)


def gold_floor(quest, sid):
    """What the rung QUEST's purchases and rides after its stage SID cost, up to its next income (a sale or a reward) or
    its end: the gold a check at that stage asks in a rung of GOLD_FLOORS. A stage's bribes count at their stated worst
    case where BRIBES_WORST names one (the model's run's count is what the ledger carries on)."""
    rows = dict(ledger(quest))[quest]
    order = [s['id'] for s in ql.QUESTS[quest]['stages']]
    later = [(st, c, what) for st, c, what, _ in rows if order.index(st) > order.index(sid)]
    need = 0
    for st, c, what in later:
        if c > 0:
            break
        if (quest, st) in BRIBES_WORST and BRIBE_ROW.match(what):   # each bribe's gold times the worst case's count
            c = c // BRIBES_PAID[(quest, st)] * BRIBES_WORST[(quest, st)]
        need -= c
    return need


def kept_stage(quest):
    """The stage at which the rung QUEST's keep reads its save: its last stage of kind kept (None where it has none)."""
    ids = [s['id'] for s in ql.QUESTS[quest]['stages'] if s['kind'] == 'kept']
    return ids[-1] if ids else None


def successors(quest):
    """The rungs the main chain (tests/macros/main-chain.json) plays after the rung QUEST (its entry, its keeper or a
    variant of it) that load a save QUEST writes: the next rung's entry and each variant of it that starts from one;
    [] for a rung off the chain."""
    import json
    import macro_library as ml
    if not _LIBRARY:
        _LIBRARY.append(ml.Library(ROOT))
    lib = _LIBRARY[0]
    rungs = json.loads((ROOT / 'tests' / 'macros' / 'main-chain.json').read_text(encoding='utf-8'))['rungs']
    saves = set(((lib.get(quest) or {}).get('header') or {}).get('saves') or ())
    for prev, cur in zip(rungs, rungs[1:]):
        if quest in {prev['entry'], prev.get('keeps_in')} | {v['entry'] for v in prev.get('variants', ())}:
            names = [cur['entry']] + [v['entry'] for v in cur.get('variants', ())]
            starts = [((lib.get(n) or {}).get('header') or {}).get('start') or {} for n in names]
            return [n for n, st in zip(names, starts) if st.get('kind') == 'save' and st.get('save') in saves]
    return []


def start_gold(quest):
    """The gold checks the start stage of the rung QUEST makes as its steps play: [N of each 'gold_001 >= N']."""
    first = ql.QUESTS[quest]['stages'][0]['id']
    stage, out = first, []
    for _, t in chain_lines(ROOT / 'tests' / 'macros' / (quest + '.awdbg')):
        m = STAGE_MARK.match(t)
        if m:
            stage = m.group(1)
        m = GOLD_CHECK.match(t)
        if m and stage == first:
            out.append(int(m.group(1)))
    return out


def keep_gold(quest):
    """The gold a check at the kept stage of the rung QUEST asks (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76: the keep
    reads what its successor's start reads): the gold check of the start of the rung the main chain plays next from its
    save (successors; the most of them over its variants; each start's own figure, held to the ledger by the checks of
    that rung), with what QUEST's own purchases after the kept stage take on top in a rung of GOLD_FLOORS. None where no
    such start checks the gold (a check at the keep is then the rung's own: gold_floor or the ledger's purse). After
    rung 51 the purse in play is what the game's rolls on the bribes left, so a keeper off GOLD_FLOORS there asks its
    successor's floor, never the ledger's figure."""
    asks = [n for s in successors(quest) if s in ql.QUESTS for n in start_gold(s)]
    if not asks:
        return None
    own = gold_floor(quest, kept_stage(quest)) if quest in GOLD_FLOORS else 0
    return own + max(asks)


def ledger(last):
    """The ladder's gold as the run carries it to the entry LAST: ladder_gold's changes in order with the purse after
    each, [(entry, [(stage id, change, what, purse after)])]. Where a change would take the purse below nothing in a
    rung GAPS names, a gap line before it covers exactly the shortfall ('gap: ...', named, its size the shortfall), so
    the rows after it hold what the run carries once that gold is earned; below nothing in a rung GAPS does not name is
    a ValueError. The purse is never set back to nothing."""
    out, purse = [], 0
    for name, changes in ladder_gold(last):
        rows = []
        if name in STATED:   # a stated start: the purse set to the figure stated for the missing rung's save, by name
            c, purse = STATED[name][1] - purse, STATED[name][1]
            rows.append(('start', c, 'stated: the purse %s\'s save is stated to leave' % STATED[name][2], purse))
        for st, c, what in changes:
            if purse + c < 0:
                if name not in GAPS:
                    raise ValueError('%s: stage %s: %s takes the purse from %d to %d, and no gap is named there' % (
                        name, st, what, purse, purse + c))
                short = -(purse + c)
                purse += short
                rows.append((st, short, 'gap: %s' % GAPS[name], purse))
            purse += c
            rows.append((st, c, what, purse))
        out.append((name, rows))
    return out


def ledger_points(last):
    """The purse each stage of the ladder's rungs to LAST has where its steps read the gold: {(entry, stage id): gold},
    the purse at the stage's start with the stage's own gold in (its reward, its gap) and its own payments not yet out:
    a gold check stands before what its stage pays and after what it is given."""
    rows = dict(ledger(last))
    points, purse = {}, 0
    for name in rows:
        mine = rows[name]
        for spec in ql.QUESTS[name]['stages']:
            own = [(c, w) for st, c, w, _ in mine if st == spec['id']]
            points[(name, spec['id'])] = purse + sum(c for c, w in own if c > 0 or w.startswith('stated: '))
            purse += sum(c for c, _ in own)
    return points


def saved_gold(quest):
    """The gold the waypoint save holds where the rung QUEST starts: the ledger's purse at its first stage, never a
    typed figure (the model's saves since v0.0.75). None where the ledger refuses the ladder before it (a shortfall no
    gap names): no figure stands in, the runs that read it fail by name and GoldLedgerTests says why."""
    try:
        return ledger_points(quest)[(quest, ql.QUESTS[quest]['stages'][0]['id'])]
    except ValueError:
        return None


def ql_stage(quest, sid):
    """The stage SID of the rung QUEST in the ladder (tools/quest_ladder.py QUESTS)."""
    return [s for s in ql.QUESTS[quest]['stages'] if s['id'] == sid][0]


# the first rungs' waypoint saves (above) hold the ledger's gold where the rung after each starts
for _save, _quest in ((SEYDA_RELEASED, QUEST), (PUZZLE_BOX, NOTES), (HASPHAT_NOTES, SHARN), (SHARN_ORDERS, ERRAND),
                      (SHARN_ERRAND, SKULL), (LLEVULE_SKULL, CULT)):
    _save['items']['gold_001'] = saved_gold(_quest)


def chain_sources(path, args=()):
    """chain_lines with each step's own file: (the file, its line, the text), every call expanded."""
    out = []
    for no, t in script_lines(path):
        for k in range(len(args), 0, -1):
            t = t.replace('$%d' % k, args[k - 1])
        if t.startswith('call '):
            words = shlex.split(t[5:])
            out += chain_sources(ROOT / 'tests' / 'macros' / (words[0] + '.awdbg'), words[1:])
        else:
            out.append((path, no, t))
    return out


# a check of the player's gold in a macro: assert item gold_001 >= N, or a wait for it
GOLD_CHECK = re.compile(r'^(?:assert|waitfor) item gold_001 >= (\d+)\b')
STAGE_MARK = re.compile(r'^echo ladder ([^\s:]+):')
# a run by the run key (rung 1's signpost legs since v0.0.75: opening_seyda_to_caius, seg_road_leg)
RAN = re.compile(r'^(dbg (?:goto|interact) ref (\d+)) run path$')
# GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75: a road point run to by the run key (quests/main/seg_road_point, rung 1's leg 2 since
# v0.0.75), the original's global units; without "path" a straight walk (rung 28's walk out from under the Temple
# canton's entrance before the drink, quests/main/seg_ministry_ascent, GOTO-FLY-NO-ROUTE-MINISTRY-ASCENT-75; rung 23's
# drop off Wolverine Hall's dock into the water, GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: a route plans no step down into water)
POINT = re.compile(r'^dbg goto point (-?\d+) (-?\d+) (-?\d+) (walk|run)( path)?$')
# DBG-READMAP-ROUTE-77, WALK-WEDGED-BALMORA-CAIUS-77: a waypoint file of the library walked by the run key over the path
# grid (quests/main/seg_waypoint; rung 1's leg 9 since v0.0.77), whole or a stretch of it (from N, to M: the ark road
# since v0.0.78), afresh or resumed where its last walk ended
WAYPOINT_WALK = re.compile(r'^dbg goto waypoint ([a-z0-9_]+) run path(?: from (\d+))?(?: to (\d+))?( resume)?$')
# the map a walked waypoint file goes over to at a point in one of these cells, the player on another map of the open
# world: Arkngthand's, the build's door tables' own map of its door and crank (PLACES), so the uses after it are there
WAYPOINT_MAPS = {(0, -2): 'vf1025'}
# the seconds the opening's character takes from one point of a waypoint file to the next on the way round Arkngthand's
# gate (points 139 to 149; a character with Speed and Athletics 100 ran them in 6), and the gate's crank and door
WAYPOINT_SECS = 0.9
CRANK, ARK_DOOR = 210972, 83130
# the open world's map of each cell the entries' road points cross between maps (the first of the cell's rows in the
# v0.0.76-dev2 image's world directory, world/regions.awr, the one the engine loads): a point in one of these cells, the
# player outdoors on another map, is walked to over the border (MadeRun.command); a point in another cell stays in the
# map in play, as the model had it before: quests/guilds/pilgrim_to_ald_velothi's road from Gnisis to Ald Velothi;
# Sadrith Mora's town (17,4 and 18,4, the main quest's rungs 64 and 65; 18,3 by Dirty Muriel's Cornerclub,
# quests/guilds/tenyeminwe_to_sadrith_dock); Tel Branora's dock (14,-13) and tower (15,-13), rung 65; the Ascadian
# Isles north and west of Vivec's own map (3,-8, 2,-8, 2,-7, 3,-7 and 1,-7), quests/guilds/tarvyn_to_pelagiad (the maps
# the main quest's Hlaalu rungs hold in tests/test_quest_ladder_hlaalu.py DREN_FRAMES and OMANI_FRAMES)
CELL_MAPS = {(-11, 10): 'vf0133', (-11, 11): 'vf0137', (-11, 12): 'vf0141', (-11, 13): 'vf0142', (-11, 14): 'vf0146',
             (-11, 15): 'vf0147', (17, 4): 'vf2332', (18, 4): 'vf2384', (18, 3): 'vf2380', (14, -13): 'vf2154',
             (15, -13): 'vf2218', (3, -8): 'vf1240', (2, -8): 'vf1160', (2, -7): 'vf1164', (3, -7): 'vf1244',
             (1, -7): 'vf1089'}
# QUEST-VERDICT-CAST-EFFECT-UNREAD-76: what a magic item's use lands on the player in the model, by the name its use line
# prints (the master's ENCH and BOOK records: effect number, magnitude, seconds; a range rolls its middle), and the
# creature each summoning effect calls up (the game setting sMagic...ID): engine/aga/src/aw_cast.c item_cast,
# aw_effects.c AW_EffectsLandBy and AW_EffectsRecast (the same item's source renews its effects), aw_mwhost.c
# summons_tick (one creature per effect and summoner: a renewal calls up none)
ITEM_EFFECTS = {'Shadow Shield': ((39, 1, 20), (77, 5, 20)),
                'Scroll of Summon Golden Saint': ((113, 1, 60),),
                "Scroll of Warrior's Blessing": ((75, 50, 2), (77, 50, 2), (117, 20, 60))}
SUMMONED = {113: 'golden saint_summon'}
SECONDS_A_STEP = 0.5   # the model's clock for the effects' seconds left: each step line half a second
MAGIC_LIST = ('aw_magicfx spell list', 'dbg cast spell list')   # the Magic list's read-out (aw_cast.c spell_command)


def echo_printed(words):
    """What the console prints for an echo (cmd.c Cmd_Echo_f): the parser's tokens (common.c COM_Parse), a space after each.
    A colon, a bracket or an apostrophe is a token of its own: 'leg 1: up' is printed 'leg 1 : up '."""
    return ''.join((m.group(0) if m.group(1) is None else m.group(1)) + ' '
                   for m in re.finditer(r'''"([^"]*)"?|[{}()':]|[^\s{}()':]+''', words))


class MadeRun:
    """The macro played against the model. CHANGE maps (step text, its occurrence from 1) to what differs there:
    out (the lines it prints instead, the model going on as the game would), instead (the lines it prints, nothing done
    for it in the model: a refusal, a use that never came), game (the model's state set after it), event (an event while
    it waits, whose handler stops the run). HOSTILE: the road legs (by reference, or a road's point by its (X, Y)) where someone fights
    the player on the first try.
    CUT: the log ends after that many step lines, with no done line. QUEST and TOTAL: the macro played (its calls
    expanded) and its step count. SAVED: the state a waypoint save holds, loaded before the script (map, journal,
    items); TALKS: the conversations of this run, in order. INERT: the stages whose magic item's use lands nothing on
    the player (the use line printed all the same); STALE: the stages whose use lands its effects without renewing one
    already running (the earlier one goes on, its seconds unchanged); SUMMON_AT: the summoned creature's distance from
    the player as the console reads it (None: not in the scene)."""

    console_saves = False   # the model's image says "Console saves:" in dbg save status (rung 49 on: SinnammuRun)

    def __init__(self, change=None, hostile=(), cut=None, quest=QUEST, total=155, saved=None, talks=None, inert=(),
                 stale=(), summon_at=131.0):
        self.inert, self.stale, self.summon_at = set(inert), set(stale), summon_at
        # the player's timed effects of items (effect: [magnitude, the step line it landed at, seconds]), the summons
        # to arrive with the next step, the ladder stage the run is in (its echo ladder marker)
        self.item_effects, self.arriving, self.magic_stage = {}, [], None
        self.change, self.hostile, self.cut = change or {}, set(hostile), cut
        self.origin, self.total, self.quest = quest + '.awdbg', total, quest
        if saved is None and quest == QUEST:   # rung 1 starts from rung 0's save since v0.0.75
            saved = SEYDA_RELEASED
        self.steps = chain_lines(ROOT / 'tests' / 'macros' / self.origin)
        self.lines = ['dbgscript %s started: %d steps from awdbg/%s' % (self.origin, total, self.origin)]
        self.game = {'map': 'seyda', 'journal': {}, 'items': {}, 'alive': True, 'screen': 'game', 'faction': {},
                     'speaker': 'Caius Cosades'}
        if saved:
            self.game.update(map=saved['map'], journal=dict(saved['journal']), items=dict(saved['items']))
        self.talks = talks or TALKS
        self.seen = {}
        self.k = 0
        self.seconds, self.walk_owed = 0.0, {}   # the run's seconds (its steps' and its road points'); keep_owed
        self.ended = 0
        self.talk = 0
        self.prev = []
        self.handlers = {}
        self.failed = None
        self.bid, self.of, self.answers = 'q1', 64, 0   # the batch whose steps run (a handler's: ID.on-EVENT-R)

    # -- the log --
    def step_line(self, no, text, state, detail='', secs=0.1, tries=None):
        self.k += 1
        if state != 'skipped':
            self.seconds += secs
        if self.cut is not None and self.k > self.cut and self.bid == 'q1':
            raise Stop()
        shown = 'try %d/%d: %s' % (tries[0], tries[1], text) if tries and tries[0] > 1 else text
        self.lines.append('batch %s step %d/%d %s in %.1f s: %s%s at %s:%d' % (
            self.bid, (self.k - 1) % self.of + 1, self.of, state, secs, shown, ' (%s)' % detail if detail else '',
            self.origin, no))

    def say(self, lines):
        self.lines += lines
        return lines

    def magic_model(self, text, out):
        """QUEST-VERDICT-CAST-EFFECT-UNREAD-76: the player's effects of magic items in the model, around a command's
        output OUT: a summon called up by the step before arrives first (aw_mwhost.c summon_spawn's line); a use line
        (ITEM_EFFECTS by its name) lands the item's effects, renewing the same ones (not in the stages STALE: there
        the earlier one keeps its seconds; in the stages INERT nothing lands); the Magic list's read-out prints them as
        engine/aga/src/aw_cast.c spell_command does; "ID"->getdistance player reads a summoned creature (SUMMON_AT)."""
        m = STAGE_MARK.match(text)
        if m:
            self.magic_stage = m.group(1)
        now = self.k

        def left(e):
            return e[2] - (now - e[1]) * SECONDS_A_STEP

        for number in [k for k, e in self.item_effects.items() if left(e) <= 0]:
            del self.item_effects[number]
        out = ['Summon: %s (effect %d, reference %d) by you.' % (SUMMONED[k], k, 0x40000000 + k)
               for k in self.arriving if k in self.item_effects] + list(out)
        self.arriving = []
        for x in list(out):
            used = ql.CAST_USE.match(x)
            if not used or used.group('name') not in ITEM_EFFECTS or self.magic_stage in self.inert:
                continue
            for number, mag, secs in ITEM_EFFECTS[used.group('name')]:
                if number in self.item_effects and self.magic_stage in self.stale:
                    continue
                if number in SUMMONED and number not in self.item_effects:
                    self.arriving.append(number)
                self.item_effects[number] = [mag, now, secs]
        if text in MAGIC_LIST:
            out += [' effect %d arg -1 magnitude %d %.0f s left (an item\'s)' % (k, e[0], left(e))
                    for k, e in sorted(self.item_effects.items())]
        for number, creature in SUMMONED.items():
            if text == '"%s"->getdistance player' % creature:
                here = number in self.item_effects and self.summon_at is not None
                out += ['getdistance -> %g' % self.summon_at] if here else \
                    ['getdistance: no such reference here: %s' % creature]
        return out

    # -- the model --
    def events(self, out):
        """The model's state after the Event lines printed."""
        for x in out:
            # a stage with no journal row is set alone (JOURNAL-NO-ROW-NOTICE-76): "Journal index set", no notice
            m = re.match(r'^Event: Journal (?:updated|index set) \(id: (\S+), index (\d+)[,)]', x)
            if m:
                self.game['journal'][m.group(1)] = int(m.group(2))
            m = re.match(r'^Event: Item (?:added|removed) \(id: ([^,]+), count \d+, now (\d+)\)', x)
            if m:
                self.game['items'][m.group(1)] = int(m.group(2))

    def gold_events(self, out):
        """A gold line among the model's own events (a talk's reward or tribute: its count the master's) says what the
        purse holds after it from the run's own gold, never the fixture's typed figure (the ledger's purse since
        v0.0.75)."""
        gold, res = self.game['items'].get('gold_001', 0), []
        for x in out:
            m = re.match(r'^(Event: Item (added|removed) \(id: gold_001, count (\d+), now )\d+(\).*)$', x)
            if m:
                gold += int(m.group(3)) if m.group(2) == 'added' else -int(m.group(3))
                x = '%s%d%s' % (m.group(1), gold, m.group(4))
            res.append(x)
        return res

    def place(self, ref):
        kind, oid, m, cell, region, local, glob = PLACES[ref]
        if cell:
            return 'map %s, Exterior, cell %s (%s), local %s, global %s, facing N' % (m, cell, region, local, glob)
        return 'map %s, Interior, cell "%s", local %s, facing E' % (m, ROOMS[m], local)

    def waypoint_walk(self, name, resume, first=None, last=None):
        """dbg goto waypoint NAME run path [from FIRST] [to LAST] [resume]: the library's file
        tests/macros/waypoints/NAME.awpoint read as the game reads it (tools/awpoint.py, the engine's reader's twin),
        its points FIRST to LAST walked in turn (WAYPOINT_MAPS: over a map border on the way), then, after its last
        point only, its FIND, the engine's lines (engine/aga/src/aw_interact.c, docs/WAYPOINT_PATHS.md "What the walk
        prints"): the start line (the route, the file's bytes and FNV-1a), a line for each point reached, a USE line's
        two before its point (Arkngthand's crank: use_crank), the FIND's two lines and the one done line, its place the
        FIND's target (or the last point). RESUME: from the point the last failed walk of the file ended at to that
        walk's own last point (walk_owed, kept by keep_owed as the engine's wp_failed is); with none kept, the whole
        file from its first point to its last, as the engine says it, its USE lines too. A walk started afresh forgets
        an earlier one's."""
        import awpoint
        raw = (ROOT / 'tests' / 'macros' / 'waypoints' / (name + '.awpoint')).read_bytes()
        w, g = awpoint.read(raw), self.game
        total, owed = len(w.points), self.walk_owed.get(name) if resume else None
        first, last = owed or (first or 1, last or total)
        if not resume:
            self.walk_owed.pop(name, None)
        assert 1 <= first <= last <= total, (name, first, last)
        find, crossed = w.find_words() if last == total else None, ''
        route = 'waypoint route "%s" (%s.awpoint), points %d to %d%s' % (w.title, name, first, last,
                                                                           ', find ' + find if find else '')
        out = ['goto: route "%s": %d points from waypoints/%s.awpoint: points %d to %d of its %d%s (the open world), '
               'by run, path, each walked from where the last one ended, 16 read at a time; followground on (the '
               'file\'s line %d)%s; file %d bytes, fnv1a %08x' % (
                   w.title, last - first + 1, name, first, last, total,
                   ', resumed where its last walk ended' if owed else ', nothing to resume: from its first' if resume
                   else '',
                   w.ground, '; then find ' + find if find else '', len(raw), awpoint.fnv1a(raw))]
        for k, (x, y, z) in list(enumerate(w.points, 1))[first - 1:last]:
            self.seconds += WAYPOINT_SECS
            for ref in [u[1] for u in w.uses if u[0] == k]:
                assert ref == CRANK, (name, 'no model for the USE line of', ref)
                said = self.use_crank()
                assert said.startswith('lever moved'), (name, 'no model for a USE that moves nothing')
                out.append('goto: use: done: ref %d: %s; before point %d of %d of route "%s" (%s.awpoint): waiting for '
                           'what it set going to stand still (1 s without a move, 60 s at most)' % (
                               ref, said, k, total, w.title, name))
                self.seconds += 10    # until its leaves stand still
            there = WAYPOINT_MAPS.get((x // 8192, y // 8192))
            if there and there != g['map'] and outdoors(g['map']):
                out.append('goto: map border: %s to %s by the engine\'s handoff, the player\'s place kept (12 from where '
                           'he stood); the walk goes on from map %s' % (g['map'], there, there))
                crossed, g['map'] = ', 1 map border walked over (%s to %s)' % (g['map'], there), there
            here = 'map %s, Exterior, cell %d,%d (West Gash Region), global %d %d %d, facing N' % (
                g['map'], x // 8192, y // 8192, x, y, z)
            label = 'point %d %d %d (waypoint %d of %d)' % (x, y, z, k, total)
            if k < last or find:
                out.append('goto: waypoint: point %d of %d reached: %s (walked 400 units in 3 s); at %s; '
                           'waypoint-assisted; route grid; on to %s' % (
                               k, total, label, here, 'point %d' % (k + 1) if k < last else 'its FIND: ' + find))
            else:
                out.append('goto: done: reached: %s (walked 400 units in 3 s); at %s; waypoint-assisted; route grid%s, '
                           '%s' % (label, here, crossed, route))
        if find:
            ref = w.find_ref
            kind, oid, mp, cell, region, local, glob = PLACES[ref]
            out += ['goto: find: %s after point %d of %d of route "%s" (%s.awpoint): ref %d run path usable' % (
                        find, total, total, w.title, name, ref),
                    'goto: find: found: %s, %s %s (reference %d): in use reach, the use key\'s focus on it; at %s' % (
                        find, kind, oid, ref, self.place(ref)),
                    'goto: done: reached: %s faced, 40 from the eye (use reach 48); at %s; waypoint-assisted; route '
                    'grid, 14 of 14 points walked, 0 seams, 0 side steps, 0 times round, %s' % (
                        oid, self.place(ref), route)]
        return out

    def keep_owed(self, name, out):
        """What a walk of the waypoint file NAME, its printed lines OUT, leaves to resume (aw_interact.c wp_failed): the
        point a failed one ended at and its stretch's last; nothing of one that reached its end; a refusal before the
        first step ("nothing walked") changes nothing."""
        done = next((x for x in reversed(out) if x.startswith('goto: done: ')), '')
        m = re.search(r', points \d+ to (\d+)(?:, find [^,]*)?, from (\d+) or resume walks on from there', done)
        if m:
            self.walk_owed[name] = int(m.group(2)), int(m.group(1))
        elif done.startswith('goto: done: reached'):
            self.walk_owed.pop(name, None)

    def gate(self):
        """Arkngthand's gate as its crank's script keeps it (Morrowind.esm, Arkn_doors): (start, timer) now. A use sets
        start 1; 2 after a second, the leaves turning until 9 and held open; 3 from 14, turning back; at 23 seconds both
        are 0 again and the leaves stand shut."""
        at = self.game.get('crank_at')
        t = None if at is None else self.seconds - at
        if t is None or t >= 23:
            return 0, 0.0
        return 1 if t < 1 else 2 if t < 14 else 3, t

    def use_crank(self):
        """A use of the crank: its script takes it only at rest, else nothing starts."""
        if self.gate()[0]:
            return 'failed: nothing happened: in_dwrv_crank_arkn no window, other scene, item, mover or door changed in ' \
                   '4 s after the use (scripted movers away from their start: 3, were 3)'
        self.game['crank_at'] = self.seconds
        return 'lever moved: in_dwrv_crank_arkn (scripted movers away from their start: 3, were 0)'

    def walked(self, auto, ref, n):
        """A walk (dbg goto or interact ... walk path): the model's auto way AUTO without its teleport. Its start line
        says walk; where the model's auto way takes the teleport, the walk fails instead, the player left where it
        began (engine/aga/src/aw_interact.c: a walk does not go through doors, and never teleports). A target of the
        open world on another map of it, the player outdoors, is walked to over the borders as the run is
        (walk_borders below; engine/aga/src/aw_interact_rules.c AW_InteractFarWay: a walk, a run and auto alike)."""
        at = self.game['map']
        if self.over_borders(ref):
            return self.walk_borders(auto, ref, n, 'walk')
        out = [x.replace('; by auto, over the path grid', '; by walk over the path grid') for x in self.command(auto, n)]
        done = [i for i, x in enumerate(out) if re.match(r'^(goto|interact): done: ', x)]
        if done and '; teleport-assisted' in out[done[-1]]:
            self.game['map'] = at
            out = out[:done[-1]] + ['%s: done: failed: not reached: reference %d is in another scene or past where the '
                                    'walk stopped, the player in %s; a walk does not go through doors (tp or auto '
                                    'teleports); at map %s; waypoint-assisted; route none' % (
                                        out[done[-1]].split(':')[0], ref, at, at)]
        return out

    def ran(self, auto, ref, n):
        """A run (dbg goto or interact ... run path): the player's own run key; over the open world's map borders as the
        walk (walk_borders below); anything else is the walk's (walked above)."""
        if self.over_borders(ref):
            return self.walk_borders(auto, ref, n, 'run')
        return [x.replace('; by walk over', '; by run over') for x in self.walked(auto, ref, n)]

    def over_borders(self, ref):
        """True when REF is placed in the open world on another map of it than the player's, and the player is
        outdoors: a walk or a run goes there over the map borders (aw_interact_rules.c AW_InteractFarWay)."""
        place, at = PLACES.get(ref), self.game['map']
        return bool(place and place[3] and place[2] != at and outdoors(at))

    def walk_borders(self, auto, ref, n, how):
        """A walk or a run (HOW) over the open world's map borders: along the grid and straight, the next map loaded by
        the game's own handoff at its border (engine/aga/src/aw_interact.c cross_frame), the plan made again there,
        the borders walked over named on the done line. The model's auto way AUTO gives the target's lines."""
        at, mp = self.game['map'], PLACES[ref][2]
        out = [x.replace('; by auto, over the path grid', '; by %s over the path grid' % how)
               for x in self.command(auto, n)]
        done = [i for i, x in enumerate(out) if re.match(r'^(goto|interact): done: ', x)][-1]
        border = '%s: map border: %s to %s by the engine\'s handoff, the player\'s place kept (12 from where he stood); ' \
                 'the walk goes on from map %s' % (out[done].split(':')[0], at, mp, mp)
        out[done] = out[done].replace('; teleport-assisted; route teleport fallback (the target is in map %s)' % mp,
                                      '; waypoint-assisted; route grid, 14 of 14 points walked, 0 seams, 0 side steps, '
                                      '0 times round, 2 plans, 1 map border walked over (%s to %s)' % (at, mp))
        return out[:done] + [border] + out[done:]

    def price(self, who, value, fare=False, buying=True):
        """What WHO asks the preset character for VALUE in this run's rung (asked, with the player's faction ranks as
        the rung starts: ranks_at), after the trades accepted in this conversation (the game's 'trades': each raised
        WHO's disposition by one, aw_dialwin.c barter_disposition; BUYING false: what WHO's page gives for it)."""
        return asked(who, value, fare=fare, buying=buying, ranks=ranks_at(self.quest),
                     trades=self.game.get('trades', {}).get(who, 0))

    @staticmethod
    def each(prices):
        """The done line's words for the gold of each trade (aw_barter_rules.c: one price, or the first and the last)."""
        return 'each %d' % prices[0] if prices[0] == prices[-1] else 'the first %d, the last %d' % (prices[0], prices[-1])

    def barter(self, text):
        """dbg barter status, buy and sell on the open conversation's Barter page (engine/aga/src/aw_barter_rules.c,
        its lines): the speaker's WARES at their price, bought one by one with the player's gold, or the player's things
        of SOLD sold one by one for what the page offers (from the merchant's gold: MERCHANT_GOLD, else 1000); each
        trade raises the speaker's disposition for the next (price); a ware not on the page, more than its count or too
        little gold is refused, nothing bought; a restocking ware keeps its count; a thing not carried is refused."""
        g = self.game
        who = speaker_id(g.get('speaker') or '')
        ref = g.get('speaker_ref', 0)
        wares = WARES.get(who, {}) if g['screen'] == 'dialogue' and (who in WARES or who in TRADERS) else None
        sold = g.setdefault('sold', {})
        trades = g.setdefault('trades', {})
        purse = g.setdefault('merchant_gold', {})
        gold = g['items'].get('gold_001', 0)
        if wares is None:
            return ['barter: FAILED: no merchant\'s conversation is open (the Barter row needs one)']
        merchant = purse.get(who, MERCHANT_GOLD.get(who, 1000))
        if text == 'dbg barter status':
            rows = [(i, w) for i, w in wares.items() if w[2] - sold.get((who, i), 0) > 0]
            return (['barter: open: Buy: %s (reference %d), %d ware%s, gold %d, the merchant\'s gold %d' % (
                g['speaker'], ref, len(rows), '' if len(rows) == 1 else 's', gold, merchant)] +
                ['barter: ware %d: %s "%s" (%d), %d gold, the offer on it %d' % (
                    k, i, w[0], w[2] - sold.get((who, i), 0), self.price(who, w[1]), self.price(who, w[1]))
                 for k, (i, w) in enumerate(rows)])
        m = re.match(r'^dbg barter sell ("[^"]+"|\S+)(?: (\d+))?( max)?$', text)
        if m:
            return self.sell(m.group(1).strip('"').lower(), int(m.group(2) or 1), bool(m.group(3)))
        m = re.match(r'^dbg barter buy ("[^"]+"|\S+)(?: (\d+))?$', text)
        item, count = m.group(1).strip('"').lower(), int(m.group(2) or 1)
        have = g['items'].get(item, 0)
        if item not in wares or wares[item][2] - sold.get((who, item), 0) < count:
            return ['barter: buy: REFUSED: %s: not on %s\'s page, or fewer than %d there; 0 of %d bought for 0 gold, '
                    'gold %d -> %d, carried %d -> %d; the Barter page closed' % (
                        item, g['speaker'], count, count, gold, gold, have, have)]
        # the price the page asks of the preset character (aw_dial.c AW_DialTradePrice, the speaker's record terms), the
        # value the record gives: the done line's gold is never the record's value
        name = wares[item][0]
        first = self.price(who, wares[item][1])
        if gold < sum(prices(who, wares[item][1], count, ranks_at(self.quest), trades.get(who, 0))):
            return ['barter: buy: REFUSED: not enough gold: %s "%s" costs %d gold, the player has %d (the page\'s own '
                    'refusal); 0 of %d bought for 0 gold, gold %d -> %d, carried %d -> %d; the Barter page closed' % (
                        item, name, first, gold, count, gold, gold, have, have)]
        out, each, now = [], [], gold
        for k in range(count):
            price = self.price(who, wares[item][1])
            out.append('barter: buy: %d of %d: %s "%s" for %d gold (the page asks %d), gold %d -> %d, carried %d -> %d'
                       % (k + 1, count, item, name, price, price, now, now - price, have + k, have + k + 1))
            now -= price
            each.append(price)
            trades[who] = trades.get(who, 0) + 1
        paid = sum(each)
        g['items'].update({'gold_001': gold - paid, item: have + count})
        purse[who] = merchant + paid
        if RESTOCKS not in wares[item][3:]:
            sold[(who, item)] = sold.get((who, item), 0) + count
        g['bartered'] = True
        return out + ['barter: buy: done: %d %s ("%s") from %s (reference %d) for %d gold (%s), gold %d -> %d, '
                      'carried %d -> %d, the merchant\'s gold %d -> %d; the Barter page closed' % (
                          count, item, name, g['speaker'], ref, paid, self.each(each), gold, gold - paid, have,
                          have + count, merchant, merchant + paid)]

    def sell(self, item, count, most=False):
        """dbg barter sell ITEM COUNT [max] (aw_barter_rules.c AW_BarterSell): the page's Sell row, the thing's row, one
        trade a time at the offer then, the gold from the merchant's purse; with max (the original's Max Sale, worker
        barterui75's word, not on this base yet) an offer over the merchant's gold is set to that gold, the done line
        saying both ("offered 750, the window asked 765")."""
        g = self.game
        who, ref = speaker_id(g['speaker']), g.get('speaker_ref', 0)
        trades, purse = g['trades'], g['merchant_gold']
        gold, have = g['items'].get('gold_001', 0), g['items'].get(item, 0)
        merchant = purse.get(who, MERCHANT_GOLD.get(who, 1000))
        name = SOLD[item][0] if item in SOLD else item
        if item not in SOLD or have < count:
            return ['barter: sell: REFUSED: not carried: %d %s "%s" asked, the player carries %d; the Barter page '
                    'closed' % (count, item, name, have)]
        out, each, now, left, asked = [], [], gold, merchant, []
        for k in range(count):
            price = self.price(who, SOLD[item][1], buying=False)
            asked.append(price)
            if most and price > left > 0:
                price = left
            if price > left:
                # the page's own refusal of an offer the merchant cannot pay (aw_barter_rules.c AW_BarterSell,
                # sBarterDialog2): the sales before it stand, the page closed
                got = sum(each)
                g['items'].update({'gold_001': gold + got, item: have - k})
                purse[who] = merchant - got
                return out + ['barter: sell: REFUSED: merchant cannot pay: %s "%s" sells for %d gold, %s (reference %d) '
                              'has %d (the page\'s own refusal, sBarterDialog2); %d of %d sold for %d gold, gold %d -> '
                              '%d, carried %d -> %d, the merchant\'s gold %d -> %d; the Barter page closed' % (
                                  item, name, price, g['speaker'], ref, left, k, count, got, gold, gold + got, have,
                                  have - k, merchant, merchant - got)]
            out.append('barter: sell: %d of %d: %s "%s" for %d gold (the page offers %d), gold %d -> %d, carried %d -> '
                       '%d, the merchant\'s gold %d -> %d' % (k + 1, count, item, name, price, price, now, now + price,
                                                             have - k, have - k - 1, left, left - price))
            now, left = now + price, left - price
            each.append(price)
            trades[who] = trades.get(who, 0) + 1
        got = sum(each)
        g['items'].update({'gold_001': gold + got, item: have - count})
        purse[who] = merchant - got
        g['bartered'] = True
        said = 'offered %d, the window asked %d' % (got, sum(asked)) if most else self.each(each)
        return out + ['barter: sell: done: %d %s ("%s") to %s (reference %d) for %d gold (%s), gold %d -> %d, carried '
                      '%d -> %d, the merchant\'s gold %d -> %d; the Barter page closed' % (
                          count, item, name, g['speaker'], ref, got, said, gold, gold + got, have,
                          have - count, merchant, merchant - got)]

    def command(self, text, n):
        g = self.game
        if text == '"in_dwrv_crank_arkn"->showvars':   # aw_mwhost.c AWF_SHOWVARS: a reference's locals by their slots
            if not outdoors(g['map']):
                return ['ShowVars: reference %d has no script locals here (no script attached or parked, or one with '
                        'none)' % CRANK]
            start, timer = self.gate()
            return ['ShowVars: script 311, 2 locals (Arkn_doors, reference %d)' % CRANK,
                    '  local 0 = %d / %g' % (int(timer * 8388608), timer),
                    '  local 1 = %d / %s' % (start, '0' if not start else '%ge-45' % (1.4013 * start))]
        if text == 'dbg interact ref %d walk path' % CRANK and outdoors(g['map']):
            g['map'] = PLACES[CRANK][2]
            return ['interact: start: activator in_dwrv_crank_arkn, reference %d, base, Exterior cell 0,-2 at global %s; '
                    'by walk over the path grid' % (CRANK, PLACES[CRANK][6]),
                    'interact: done: %s; at %s; waypoint-assisted; route grid, 14 of 14 points walked, 0 seams, 0 side '
                    'steps, 0 times round' % (self.use_crank().replace(
                        'in_dwrv_crank_arkn (scripted', 'in_dwrv_crank_arkn (reference %d) (scripted' % CRANK),
                        self.place(CRANK))]
        if text == 'dbg interact ref %d walk path' % ARK_DOOR and outdoors(g['map']) and not 7 <= self.gate()[1] < 17:
            # its leaves shut, or not turned far enough: the walk to the door stops at them
            g['map'] = PLACES[ARK_DOOR][2]
            return ['interact: done: failed: not reached: door_dwrv_double00 (reference %d) no nearer after going round, '
                    'in the way: arkn_door00 (reference 210967); at map vf1025, Exterior, cell 0,-2 (Molag Amur '
                    'Region), local unknown, global 3440 -15530 3672, facing S; waypoint-assisted; route grid, 2 of 3 '
                    'points walked, 0 seams, 1 side step, 1 time round' % ARK_DOOR]
        m = WALKED.match(text)
        if m:   # the model's own way to the target, as auto would take it, its teleport refused (walked above)
            return self.walked(m.group(1) + ' auto path', int(m.group(2)), n)
        m = RAN.match(text)
        if m:   # the same by the run key, over the map borders of the open world (ran above)
            return self.ran(m.group(1) + ' auto path', int(m.group(2)), n)
        m = POINT.match(text)
        if m:   # a road point: the engine's start and done lines (aw_interact.c command, spot_frame); in a cell of
            # CELL_MAPS on another map of the open world, the player outdoors, walked to over the border as the engine
            # walks it (ix.cross: the border's handoff line, cross_frame, and the done line's borders walked over)
            x, y, z = (int(v) for v in m.group(1, 2, 3))
            label = 'point %d %d %d' % (x, y, z)
            how = m.group(4) + (' over the path grid' if m.group(5) else '')
            at, there = g['map'], CELL_MAPS.get((x // 8192, y // 8192))
            crossed = bool(there and there != at and outdoors(at))
            if crossed:
                g['map'] = there
            return ['goto: start: %s, Exterior, global units; by %s' % (label, how)] + (
                ['goto: map border: %s to %s by the engine\'s handoff, the player\'s place kept (12 from where he '
                 'stood); the walk goes on from map %s' % (at, there, there)] if crossed else []) + [
                    'goto: done: reached: %s (walked 2100 units in 14 s; 20 from it on the level, within a route '
                    'point\'s reach 28); at map %s, Exterior, cell %d,%d (Bitter Coast Region), local %.0f %.0f %.0f, '
                    'global %d %d %d, facing E; waypoint-assisted; route straight%s' % (
                        label, g['map'], x // 8192, y // 8192, (x + 11264) / 4, (y + 71680) / 4, z / 4, x, y, z,
                        ', 1 map border walked over (%s to %s)' % (at, there) if crossed else '')]
        m = WAYPOINT_WALK.match(text)
        if m:   # a waypoint file of the library walked (waypoint_walk below)
            return self.waypoint_walk(m.group(1), bool(m.group(4)), *(int(v) if v else None for v in m.group(2, 3)))
        if text == 'aw_inventory use "p_restore_health_s"':   # Restore Health 10 for 5 s (Morrowind.esm), its drink
            if g['items'].get('p_restore_health_s', 0) < 1:
                return ['Diagnostic use refused: not carried.']
            g['items']['p_restore_health_s'] -= 1
            full = g.get('health_max', 80)
            g['health'] = min(full, g.get('health', full) + 50)
            return ['DIAGNOSTIC use p_restore_health_s: done.']
        if text == 'dbg rest healed':   # the rest window's Until Healed (aw_wait.c): a tenth of Endurance 50 an hour
            # the run's own maximum ('health_max', 80 unless a run says so); 'enemies': someone who would attack stands
            # near, so the window does not open at all, whatever the health; 'woken': someone breaks this one sleep
            # after an hour and fights him; 'level_up': this full rest opens the level-up box, the maximum raised in it
            full = g.get('health_max', 80)
            was = g.get('health', full)
            if g.get('enemies'):
                return ['Rest refused: enemies near: %s' % g['enemies'],
                        'dbg rest: REFUSED: You can\'t rest here enemies are nearby.']
            hours = -(-(full - was) // 5)
            if not hours:
                return ['dbg rest: OK: nothing to heal: health and magicka are full (the window offers no Until Healed), '
                        'no hours passed; health %d/%d, magicka 40/40, fatigue 180/180' % (full, full)]
            start = 'dbg rest healed: resting %d hours until healed (the window\'s Until Healed) from 17 Last Seed (Day ' \
                    '2) 10 a.m.; before: health %d/%d, magicka 40/40, fatigue 180/180' % (hours, was, full)
            if g.pop('woken', None):
                g['health'], g['hostile'] = min(was + 5, full), True
                return [start, 'rest: ended: the wilderness roll after 1 of %d hours: sleep list ex_bittercoast_sleep, '
                               '12 of 100; creature: nix-hound; at map %s, Exterior' % (hours, g['map']),
                        'dbg rest: after: health %d/%d, magicka 40/40, fatigue 180/180; interrupted after 1 of %d hours '
                        '(the wilderness roll); now 17 Last Seed (Day 2) 11 a.m.; 30 frames, 30 of them asleep '
                        '(GetPCSleep 1)%s' % (
                            g['health'], full, hours, '; NOT healed: health %d/%d, below its maximum' % (
                                g['health'], full) if g['health'] < full else '; healed: health at its maximum'),
                        'dbg rest: OK (kind: full gameplay: the rest window\'s own code, its clicks skipped)']
            g['health'], up = full, g.pop('level_up', None)
            if up:   # the line is written before the box's choices; the handler of levelup answers the box
                g['screen'], g['level_to'] = 'levelup', up
            return [start, 'dbg rest: after: health %d/%d, magicka 40/40, fatigue 180/180; %d of %d hours passed; now 17 '
                    'Last Seed (Day 2) 8 p.m.; 90 frames, 80 of them asleep (GetPCSleep 1)%s' % (
                        full, full, hours, hours, '; the level-up box opened; health %d/%d before the level-up box\'s '
                        'choices: not judged here' % (full, full) if up else '; healed: health at its maximum'),
                    'dbg rest: OK (kind: full gameplay: the rest window\'s own code, its clicks skipped)']
        m = re.match(r'^dbg pointer (to (\d+) (\d+)|down|up)$', text)
        if m and g['screen'] == 'levelup' and 'level_to' in g:   # aw_levelup.c: three coins, then the OK at 258 185
            if m.group(2):
                g['pointer'] = (int(m.group(2)), int(m.group(3)))
                return ['Pointer injected move 0 0', 'Pointer at %d %d (window open, key_dest 2)' % g['pointer']]
            if m.group(1) == 'down' and g.get('pointer') == (258, 185):
                g['level'], g['health_max'] = g.get('level', 1) + 1, g.pop('level_to')
                g['screen'] = 'game'
                return ['Pointer injected press', 'Level up: level %d, health %d/%d.' % (g['level'], g['health'],
                                                                                         g['health_max'])]
            return ['Pointer injected %s' % ('press' if m.group(1) == 'down' else 'release')]
        if text == 'dbg levelup':
            return ['Level %d, level progress 0/10' % g.get('level', 1)]
        if text in ('dbg autorest on', 'dbg autorest off'):   # aw_fight.c autorest_command
            g['autorest'] = text.endswith('on')
            return ['dbg autorest: on: after each fight of the player\'s, a rest until healed by the rest window\'s own '
                    'Until Healed (its refusals, its wilderness interruption and its level-up kept; enemies near: asked '
                    'again once none is near, 300 s at most); nothing restored by it' if g['autorest'] else
                    'dbg autorest: off (0 rests until healed asked, 0 healed)']
        if text.startswith('echo '):
            return [echo_printed(text[5:])]
        if text == 'dbg goto status':   # quests/main/seg_walked_door_leg's loop: the walk before it has ended
            return ['goto: nothing runs']
        if text == 'dbg aw hors':
            g.update(map='seyda', screen='game', alive=True)
            g['journal']['A1_1_FindSpymaster'] = 1
            # AW_AfterCensus, the state after the census office from the game's scripts: its dagger first, as the
            # engine prints it (the v0.0.76-dev3 run of chain_to_puzzle_box)
            g['items'].update({'bk_a1_1_caiuspackage': 1, 'gold_001': 87, 'chargen dagger': 1})
            return ['Event: Item added (id: chargen dagger, count 1, now 1)',
                    'Event: Journal updated (id: A1_1_FindSpymaster, index 1)',
                    'Event: Item added (id: bk_a1_1_caiuspackage, count 1, now 1)',
                    'Created Hors: Nord, Barbarian, The Steed; walked out of the census office.']
        m = re.match(r'^dbg (goto|interact) ref (\d+) (\w+) path$', text)
        if m:
            verb, ref = m.group(1), int(m.group(2))
            kind, oid, mp, cell, region, local, glob = PLACES[ref]
            how = 'waypoint-assisted' if mp == g['map'] else 'teleport-assisted'
            route = 'grid, 14 of 14 points walked, 0 seams, 0 side steps, 0 times round' if how != 'teleport-assisted' \
                else 'teleport fallback (the target is in map %s)' % mp
            start = '%s: start: %s %s, reference %d, base, %s; by auto, over the path grid' % (
                verb, kind, oid, ref, 'map %s (Interior) at %s' % (mp, local) if not cell else
                'Exterior cell %s at global %s' % (cell, glob))
            g['map'] = mp
            if verb == 'goto':
                done = 'goto: done: reached: %s faced, 40 from the eye (use reach 48); at %s; %s; route %s' % (
                    oid, self.place(ref), how, route)
            elif kind == 'door':
                g['map'], there = BEHIND.get(ref, BEHIND[32637])   # another door: the model's first, as before
                done = 'interact: done: door used: %s (reference %d); at %s; %s; route %s' % (
                    oid, ref, there or self.place(67647), how, route)
            elif kind == 'item':
                # the count before the take is what the model carries (QUEST-VERDICT-POTIONS-ASSUME-EMPTY-75: a save may
                # hold some already): the take's own Event line and its done line count on from it, as the engine's do
                have, took = g['items'].get(oid.lower(), 0), 1
                uses = []
                for x in USES[ref]:
                    e = re.match(r'^(Event: Item added \(id: %s, count (\d+), now )\d+(\).*)$' % re.escape(oid.lower()), x)
                    if e:
                        took = int(e.group(2))
                        x = '%s%d%s' % (e.group(1), have + took, e.group(3))
                    uses.append(x)
                return [start] + uses + [
                    'interact: done: item taken: %s (%s carried %d, was %d); at %s; full gameplay; route straight' % (
                        oid, oid, have + took, have, self.place(ref))]
            elif kind == 'activator':   # a crank (Arkngthand's, its script Arkn_doors): it and the gate's leaves turn
                done = 'interact: done: lever moved: %s (scripted movers away from their start: 3, were 0); at %s; ' \
                       '%s; route %s' % (oid, self.place(ref), how, route)
            else:
                # the shown name, as the engine prints it (QUEST-VERDICT-MERCHANT-ID-AS-NAME-75: ql.SHOWN_NAMES)
                g['screen'], g['speaker'], g['speaker_ref'] = 'dialogue', ql.SHOWN_NAMES.get(oid, oid.title()), ref
                done = 'interact: done: dialogue opened: %s (%s, disposition 50); at %s; full gameplay; ' \
                       'route straight' % (oid, g['speaker'], self.place(ref))
            return [start, done]
        if text == 'dbg barter status' or text.startswith(('dbg barter buy ', 'dbg barter sell ')):
            return self.barter(text)
        # the hands readied (aw_fight.c stance words) and, with magic ready, the attack key's cast of the selected item
        # (aw_cast.c: the button's cast_now, which dbg cast now also calls): the model's cast is its dbg cast now
        if text in ('dbg ready magic', 'dbg ready none'):
            g['magic'] = text.endswith('magic')
            return ['dbg ready: %s: OK in 0.4 s (1 step): readied: %s' % ((text.split()[-1],) * 2)]
        if text == '+attack' and g.get('magic'):
            return self.command('dbg cast now', n)
        if text in ('+attack', '-attack'):
            return []
        if text == 'dbg autodialogue guided goodbye' and g.get('bartered'):   # the merchant's conversation closed
            g['screen'], g['bartered'] = 'game', False
            return ['Autodialogue: guided, 1 step: button:goodbye',
                    'Autodialogue: conversation open (%s), generation 1' % g['speaker'],
                    'Autodialogue step 1/1 button:goodbye: OK: the conversation closed',
                    'Autodialogue: done: OK (1 step, %s)' % g['speaker']]
        if text.startswith('dbg autodialogue guided '):
            word = text.split(' ', 3)[3]
            topic, entry, events = self.talks[self.talk]
            self.talk += 1
            sid = ql.step_id(word) if word != 'goodbye' else 'button:goodbye'
            out = ['Autodialogue: guided, 1 step: %s' % ql.step_id(word),
                   'Autodialogue: conversation open (%s), generation 1' % g['speaker']]
            if topic is None:
                g['screen'] = 'game'
                out.append('Autodialogue step 1/1 %s: OK: the conversation closed' % sid)
            else:
                out.append('Autodialogue step 1/1 %s: OK: topic "%s", INFO entry %d, generation 2' % (sid, topic, entry))
            out.append('Autodialogue: done: OK (1 step, %s)' % g['speaker'])
            return out + events
        # DBG-SAVE-LOAD-CONSOLE-75: the console's saves on an image that has them (CONSOLE_SAVES; the earlier rungs'
        # runs play an image without them, as before): dbg save status's line (engine/aga/src/aw_save.c), a named
        # file's save and its load by the name, their lines as aw_savecmd.c prints them (tests/aga_savecmd_test.c)
        if text == 'dbg save status':
            return ['Console saves: dbg quicksave, dbg quickload, dbg savegame, dbg loadgame; manual slots used 0 of '
                    '4'] if self.console_saves else []
        m = re.match(r'^dbg (savegame|loadgame) file (\S+)$', text)
        if m and self.console_saves:
            name = m.group(2)
            path, files = 'DH0:AmiWind/id1/saves/files/%s.aws' % name, self.__dict__.setdefault('files', {})
            about = 'character Hors, level 4; game 3 Rain\'s Hand 2 p.m. (14:00, day 64); map %s' % g['map']
            if m.group(1) == 'savegame':
                files[name] = {'journal': dict(g['journal']), 'items': dict(g['items'])}
                return ['Saved File %s (204800 bytes, generation 9) to %s.' % (name, path),
                        'dbg savegame: saved file saves/files/%s.aws; %s; path %s' % (name, about, path)]
            if name not in files:
                return ['dbg loadgame: refused: saves/files/%s.aws is no save this build loads' % name]
            g['journal'], g['items'] = dict(files[name]['journal']), dict(files[name]['items'])
            return ['dbg loadgame: loading file saves/files/%s.aws; %s; path %s' % (name, about, path),
                    'Game restored: Hors.']
        if text == 'aw_quicksave':
            self.saved = {'journal': dict(g['journal']), 'items': dict(g['items'])}
            return ['Saved Quicksave (204800 bytes, generation 9).']
        if text == 'aw_quickload':
            g['journal'], g['items'] = dict(self.saved['journal']), dict(self.saved['items'])
            return ['Game restored: Hors.']
        if text in ('dbg quicksave', 'dbg quickload') and self.console_saves:
            # the console's quick save and load (aw_savecmd.c, tests/aga_savecmd_test.c): the slot and the file named
            about = 'slot 0 (Quicksave) file saves/p0000abcd/m00a.aws; character Hors, level 4; game 3 Rain\'s Hand 2 ' \
                    'p.m. (14:00, day 64); map %s' % g['map']
            if text == 'dbg quicksave':
                self.saved = {'journal': dict(g['journal']), 'items': dict(g['items'])}
                return ['Saved Quicksave (204800 bytes, generation 9).', 'dbg quicksave: saved %s' % about]
            g['journal'], g['items'] = dict(self.saved['journal']), dict(self.saved['items'])
            return ['dbg quickload: loading %s' % about, 'Game restored: Hors.']
        if text.startswith('dbg fightallhostiles'):
            g['hostile'] = False
            if 'fight_cost' in g:   # the health this run's fights take from him, each of them
                g['health'] = max(0, g.get('health', g.get('health_max', 80)) - g['fight_cost'])
            return ['dbg fightallhostiles: enemy 1: cliff racer (reference 9001, creature), 300 units away',
                    'dbg fightallhostiles: OK: all enemies down after 12.0 s: 1 enemy, 1 killed, 0 failed: 9 swings, '
                    '6 hits, 3 misses, 40 health dealt, 8 taken, 1 blocked, 0 heals; once']
        m = re.match(r'^dbg quest (\S+)$', text)
        if m:   # aw_questdbg.c show(): its head line
            q, v = m.group(1), g['journal'].get(m.group(1), 0)
            return ['%s (%s): stage %d now, %s; 6 stages' % (TITLES.get(q, q), q, v,
                                                             'finished' if (q, v) in FINISHED else 'active')]
        m = re.match(r'^player->getitemcount "?([^"\s]+)"?$', text)
        if m:   # aw_mwhost.c console_command: the count carried, the id as typed
            return ['getitemcount %s -> %d' % (m.group(1), g['items'].get(m.group(1).lower(), 0))]
        m = re.match(r'^player->additem "?([^"]+?)"? (\d+)$', text)
        if m:   # aw_events.c item_line, the id in lower case
            oid = m.group(1).lower()
            now = g['items'].get(oid, 0) + int(m.group(2))
            return ['Event: Item added (id: %s, count %s, now %d)' % (oid, m.group(2), now)]
        m = re.match(r'^dbg inventory equip "?([^"]+?)"?$', text)
        if m:   # aw_winkeys_rules.c: the inventory window's own equip, its done line (the record id in lower case)
            oid = m.group(1).lower()
            if not g['items'].get(oid):
                return ['inventory: equip: REFUSED: not carried: %s; the inventory window closed' % oid]
            g['right'] = oid
            return ['inventory: equip: done: 1 %s ("%s") with the inventory window\'s own keys (row 3 of 9, All; E), '
                    'worn 0 -> 1; the window said "Equipped %s"; the inventory window closed' % (
                        oid, oid.title(), oid.title())]
        if text == 'dbg ready weapon':   # aw_fight.c stance_end: the right hand's thing (the dagger, then the axe)
            return ['dbg ready: weapon: OK in 0.6 s (1 step): %s' % (g.get('right') or 'iron battle axe')]
        m = re.match(r'^"?([a-z0-9_]+)"?->activate$', text, re.I)
        if m:   # aw_mwhost.c console_special: the use passed to the object's own script, then its lines
            ref = next(r for r, p in PLACES.items() if p[1] == m.group(1).lower())
            return ['activate: used; its script\'s OnActivate takes it (reference %d).' % ref] + USES[ref]
        if text.startswith('dbg events'):
            return ['Events: %s' % text[11:]]
        m = re.match(r'^dbg autoheal (\d+) (potion|spell|any)$', text)
        if m:   # engine/aga/src/aw_fight.c heal_command: its line on being set (a swim's combat answer reads it)
            return ['dbg autoheal: on: at or below %s %% of the maximum health, a %s' % (m.group(1), {
                'potion': 'carried Restore Health potion', 'spell': 'known Restore Health spell',
                'any': 'carried Restore Health potion, else a known Restore Health spell'}[m.group(2)])]
        if text.startswith('dbg autoheal'):
            return ['dbg autoheal: %s' % text[13:]]
        if text == 'dbg screen':
            return ['aw-screen 1 {"r":"report","seq":7,"top":"%s"}' % self.game['screen']]
        return []

    def window_word(self, text, n):
        """DBG-WINDOW-KEYS-75 (barter75, since v0.0.75): dbg inventory use and dbg magic select work the inventory and
        Magic windows with their own keys (engine/aga/src/aw_winkeys_rules.c); the model plays them by its handlers of
        the same acts (the drink of aw_inventory use, the selection of aw_magic select) and prints their lines as the
        window words do (docs/FS-UAE-DEVELOPMENT.md "The windows by their own keys"). Anything else: command."""
        m = re.match(r'^dbg inventory use "?([^"\s]+)"?$', text)
        if m:
            oid = m.group(1).lower()
            have = self.game['items'].get(oid, 0)
            out = self.command('aw_inventory use "%s"' % oid, n)
            if not any(x.startswith('DIAGNOSTIC use %s: done' % oid) for x in out):
                return ['inventory: use: REFUSED: not carried: %s; the inventory window closed' % oid]
            name = oid.replace('_', ' ')
            return ['inventory: use: done: 1 %s ("%s") with the inventory window\'s own keys (row 2 of 9, All; E), '
                    'carried %d -> %d; the window said "Drank %s"; the inventory window closed' % (
                        oid, name, have, have - 1, name)] + [x for x in out if not x.startswith('DIAGNOSTIC use ')]
        m = re.match(r'^dbg magic select (\S+)$', text)
        if m:
            out = self.command('aw_magic select %s' % m.group(1), n)
            sel = [x for x in out if x.startswith('Selected magic item: ')]
            if not sel:
                return ['magic: select: REFUSED: not listed: %s is not on the Magic window\'s list; the Magic window '
                        'closed' % m.group(1)]
            name = sel[0][len('Selected magic item: '):].rstrip('.')
            return ['magic: select: done: %s ("%s"), a magic item, with the Magic window\'s own keys (row 9 of 9; '
                    'Enter); the window says "%s: cast once, 1 carried"; the Magic window closed' % (
                        m.group(1), name, name)] + [x for x in out if x not in sel]
        return self.command(text, n)

    def condition(self, cond, out):
        """True or False and what was seen, for a waitfor, assert, if or until condition."""
        g = self.game
        c = re.sub(r' timeout [0-9.]+$', '', cond)
        c = re.sub(r' tries \d+$', '', c)
        w = c.split(' ', 1)
        kind, arg = w[0], (w[1] if len(w) > 1 else '')
        if kind == 'line':
            want = arg.strip('"')
            return any(want in x for x in out), 'the lines since the step before'
        # aw_exec.c: loaded and map need the game in play (seen 2026-12-17: a dialogue window open on arrival kept
        # 'waitfor loaded' and 'waitfor map' false for 300 s, "screen dialogue, not in play")
        play = g['screen'] != 'dialogue'
        if kind == 'loaded':
            return play, 'map %s, %s' % (g['map'], 'in play' if play else 'screen dialogue, not in play')
        if kind == 'map':
            return play and arg in g['map'], 'map %s%s' % (g['map'], '' if play else ', screen dialogue, not in play')
        if kind == 'screen':
            return g['screen'] == arg, 'screen %s' % g['screen']
        if kind == 'alive':
            return g['alive'], '%s: %s' % (arg.strip('"'), 'alive (dead count 0)' if g['alive'] else 'dead')
        if kind == 'hostile':
            return bool(g.get('hostile')), 'hostile' if g.get('hostile') else 'no one fights the player'
        if kind in ('health', 'fatigue'):   # aw_exec_values.c: the player's own numbers, 80 and 180 unless a run says so
            full = g.get('health_max', 80) if kind == 'health' else 180
            have, (op, num) = g.get(kind, full), arg.split(' ', 1)
            shown = '%s %s of %d' % (kind, ('%.1f' % have).replace('.0', ''), full)   # number_text
            if num.endswith('%'):       # of the player's own maximum
                have, num = have / full * 100.0, num[:-1]
            ok = {'=': have == float(num), '>': have > float(num), '>=': have >= float(num), '<': have < float(num),
                  '<=': have <= float(num), '!=': have != float(num)}[op]
            return ok, shown
        if kind in ('journal', 'item'):
            ident, op, num = arg.rsplit(' ', 2)
            ident = ident.strip('"')
            have = (g['journal'] if kind == 'journal' else g['items']).get(ident, 0)
            ok = {'=': have == float(num), '>=': have >= float(num), '>': have > float(num), '<': have < float(num),
                  '<=': have <= float(num), '!=': have != float(num)}[op]
            return ok, ('journal %s: stage %d' % (ident, have) if kind == 'journal' else '%s: %d carried' % (ident, have))
        if kind == 'bounty':   # aw_exec_values.c: the player's bounty (aw_crime.c AW_StandingCrime)
            op, num = arg.split(' ', 1)
            have = g.get('bounty', 0)
            ok = {'=': have == float(num), '>': have > float(num), '>=': have >= float(num), '<': have < float(num),
                  '<=': have <= float(num), '!=': have != float(num)}[op]
            return ok, 'bounty %d' % have
        raise AssertionError('no model for the condition: ' + cond)

    def handler(self, event, no, text, n):
        """EVENT while TEXT waits: its handler (the on line's macro) runs and stops the run, its steps played as the
        executor plays them (engine/aga/src/aw_exec.c): an if's body skipped when it is false, a waitfor that holds
        once its screen is up and times out at its bound, the handler stopped at its first step that does not
        complete, the waiting step failed with it. The death box (MACRO-DEATH-CHECK-BEFORE-BOX-76): the game state
        'death_box' is the seconds after the death the box comes (the model's 3.2: the fall of the v0.0.76-dev3 body,
        1.667 s, aw_view.c death_seconds, and the 1.5 s pause after it, aw_death_pause), None for none (no save to load and no retry: the main menu); until then
        the screen reads game, in play, and a sleep or a wait moves the handler's clock."""
        name, words = self.handlers[event]
        bid, hsteps = 'q1.on-%s-1' % event, [(hno, ht.replace('$1', words)) for hno, ht in script_lines(HANDLER)]
        box = self.game.get('death_box', 3.2)
        self.lines.append('batch q1 event %s: handler %s' % (event, name))
        self.lines.append('batch %s accepted: %d steps, the handler of %s for step %d/64 of q1, within 3000 s'
                          % (bid, len(hsteps), event, (self.k % 64) + 1))

        def screen(t):
            if event != 'death':
                return event
            return 'death' if box is not None and t >= box else 'menu' if box is None and t >= 3.2 else 'game'

        def seen(t):
            s = screen(t)
            return 'map %s, scene %s, screen %s, %s' % (self.game['map'], self.game['map'], s,
                                                         'in play' if s == 'game' else 'not in play')
        clock, out, skip, ended = 0.0, [], None, None
        for i, (hno, ht) in enumerate(hsteps, 1):
            state, detail, took = 'completed', '', 0.0
            if skip is not None:
                if ht in ('end', 'endif'):
                    skip = None
                else:
                    self.lines.append('batch %s step %d/%d skipped: %s' % (bid, i, len(hsteps), ht))
                    continue
            elif ht.startswith('echo '):
                out = [echo_printed(ht[5:])]
                self.lines += out
            elif ht.startswith('if line '):
                ok = ht[8:].strip('"') in ''.join(out)
                detail = '%s: the lines since the step before' % ('true, then' if ok else 'false, to its end')
                skip = None if ok else i
            elif ht.startswith('sleep '):
                took = float(ht.split()[1])
            elif ht.startswith('waitfor screen '):
                want, bound = ht.split()[2], float(ht.split()[-1]) if ' timeout ' in ht else 60.0
                at = next((t / 10.0 for t in range(int(bound * 10) + 1) if screen(clock + t / 10.0) == want), None)
                if at is None:
                    state, took = 'timed-out', bound
                    detail = 'not true after %.3f s (timeout %.3f s): %s' % (bound, bound, seen(clock + bound))
                else:
                    took, detail = at, seen(clock + at)
            elif ht == 'dbg screen':
                self.lines.append('aw-screen 1 {"r":"report","seq":8,"top":"%s"}' % screen(clock))
                if screen(clock) == 'death':   # its buttons (aw_view.c AW_DeathBoxScreen; Y the first, N the menu)
                    self.lines += ['aw-screen 1 {"r":"target","win":"death","kind":"button","id":"button:%s","rect":'
                                   '[100,%d,120,12],"label":"%s","rec":null,"on":true,"hover":false,"sel":%s,'
                                   '"key":"%s"}'
                                   % (b, 110 + 16 * k, label, 'true' if not k else 'false', key)
                                   for k, (b, label, key) in enumerate((('load', 'Load the most recent save', 'Y'),
                                                                        ('menu', 'Main menu', 'N')))]
            elif ht.startswith('assert '):
                state, detail = 'failed', 'assert failed: ' + seen(clock)
            clock += took
            self.lines.append('batch %s step %d/%d %s in %.3f s: %s%s at %s:%d' % (
                bid, i, len(hsteps), state, took, ht, ' (%s)' % detail if detail else '', HANDLER.name, hno))
            if state != 'completed':
                ended = (i, state, ht)
                break
        if ended is None:
            raise AssertionError('the handler %s ended with no step that fails: the run would go on' % HANDLER.name)
        self.lines.append('batch %s done: failed (%d completed, 1 %s) in %.3f s' % (bid, ended[0] - 1, ended[1], clock))
        self.step_line(no, text, 'failed', 'handler %s step %d/%d %s: %s' % (name, ended[0], len(hsteps), ended[1],
                                                                             ended[2]), secs=20.0)
        self.failed = (no, text)
        raise Stop()

    def answer(self, no, text):
        """A message box over the game while TEXT waits, with a handler that answers it (an on line whose macro is not
        stop_on_event): the macro played as a batch of its own, then the waiting step resumes with the lines it had
        seen before (engine/aga/src/aw_exec.c handler_start, handler_end); a handler step that does not complete fails
        the waiting step, naming it."""
        event = self.game.get('screen')   # a message box, or the level-up box a rest opened
        if event not in ('messagebox', 'levelup') or event not in self.handlers or self.bid != 'q1':
            return    # (one handler at a time: an event while one runs is ignored, never queued)
        name, words = self.handlers[event]
        if name.endswith('stop_on_event'):
            return
        hsteps = script_lines(ROOT / 'tests' / 'macros' / (name + '.awdbg'))
        self.answers += 1
        held = (self.bid, self.of, self.k, self.origin, self.prev, self.failed)
        self.lines.append('batch q1 event %s: handler %s.awdbg' % (event, name))
        self.bid, self.of, self.k, self.origin = 'q1.on-%s-%d' % (event, self.answers), len(hsteps), 0, name + '.awdbg'
        self.lines.append('batch %s accepted: %d steps, the handler of %s for step %d/64 of q1, within 3000 s'
                          % (self.bid, len(hsteps), event, held[2] % 64 + 1))
        try:
            self.play(blocks(hsteps)[0])
            why = None
        except Stop:   # the engine's words (aw_exec.c handler_end): the handler's step that did not complete
            why = 'handler %s.awdbg step %d/%d failed: %s' % (name, (self.k - 1) % self.of + 1, self.of, self.failed[1])
        self.lines.append('batch %s done: %s in 1.0 s' % (self.bid, 'failed' if why else 'completed'))
        self.bid, self.of, self.k, self.origin, self.prev, self.failed = held
        if why:
            self.step_line(no, text, 'failed', why, secs=1.0)
            self.failed = (no, text)
            raise Stop()
        self.lines.append('batch q1 resume step %d/64: %s (handler %s.awdbg completed in 1.0 s)' % (
            self.k % 64 + 1, text, name))

    def mark(self, at_once=False):
        """Where a step of the batch starts in the lines (an until's end reads the last two: aw_exec.c, line_seen);
        AT_ONCE: an if, else, end or assert, over in the frame it starts, so it cuts no look back (aw_exec.c at_once):
        the last two are counted without those at the try's end."""
        self.marks = getattr(self, 'marks', [])
        self.marks.append((len(self.lines), at_once))

    def run_step(self, no, text, tries=None):
        self.mark(text.startswith('assert '))
        self.seen[text] = n = self.seen.get(text, 0) + 1    # its occurrence, the tries of an until counted
        ch = self.change.get((text, n), {})
        if text.startswith('on '):     # read before the run (aw_script.c check_handlers): no step of its own
            w = text.split()
            self.handlers[w[1]] = (w[3], ' '.join(w[4:]))
            return
        if text.startswith('sleep '):
            self.answer(no, text)
            self.step_line(no, text, 'completed', secs=float(text.split()[1]), tries=tries)
            self.prev = []
            return
        if text.startswith(('waitfor ', 'assert ')):
            if 'event' in ch:
                self.handler(ch['event'], no, text, n)
            if text.startswith('waitfor '):
                self.answer(no, text)
            ok, seen = self.condition(text.split(' ', 1)[1], self.prev)
            if ok:
                self.step_line(no, text, 'completed', seen, secs=0.5, tries=tries)
            else:
                timeout = re.search(r' timeout ([0-9.]+)$', text)
                detail = ('not true after %s s (timeout %s s): %s' % (timeout.group(1), timeout.group(1), seen)
                          if text.startswith('waitfor') else 'assert failed: %s' % seen)
                self.step_line(no, text, 'failed', detail, secs=float(timeout.group(1)) if timeout else 0.1,
                               tries=tries)
                self.failed = (no, text)
                raise Stop()
            return    # a waitfor's lines came while it waited, an assert took no time: the next step sees them too
        if 'instead' in ch:     # the command refused or ended short: its lines only, nothing the model does for it
            out = list(ch['instead'])
        else:
            out = self.gold_events(self.window_word(text, n))    # the model goes on as the game would, whatever this
            out = ch.get('out', out)                              # run prints
        m = WAYPOINT_WALK.match(text)
        if m:
            self.keep_owed(m.group(1), out)
        out = self.magic_model(text, out)
        self.events(out)
        if 'game' in ch:
            for k, v in ch['game'].items():
                if isinstance(v, dict):
                    self.game[k].update(v)
                else:
                    self.game[k] = v
        if self.game.get('screen') != 'dialogue':   # the conversation over: its trades' dispositions given back
            self.game['trades'] = {}                # (aw_dialwin.c: the goodbye writes the original back)
        self.say(out)
        self.step_line(no, text, 'completed', secs=0.1, tries=tries)
        self.prev = list(out)

    def play(self, tree):
        for node in tree:
            if node[0] == 'step':
                self.run_step(node[1], node[2])
            elif node[0] == 'if':
                _, no, text, body, end = node
                # an else splits the body (aw_exec.c: the if's detail "true, then", "false, else" or "false, to its
                # end"; the else step, when the then part ran, "the then part ran: to its end"; a branch not taken,
                # its else included, skipped)
                at = next((k for k, b in enumerate(body) if b[0] == 'else'), None)
                then, other = (body, []) if at is None else (body[:at], body[at + 1:])
                self.mark(True)     # the if and its end are steps of their own (an until's end may read them)
                ok, seen = self.condition(text.split(' ', 1)[1], self.prev)
                self.step_line(no, text, 'completed', '%s: %s' % (
                    'true, then' if ok else 'false, else' if at is not None else 'false, to its end', seen))
                if ok:
                    self.play(then)
                    if at is not None:
                        self.mark(True)
                        self.step_line(body[at][1], 'else', 'completed', 'the then part ran: to its end')
                        for b in other:
                            self.step_line(b[1], b[2], 'skipped')
                else:
                    for b in then + ([body[at]] if at is not None else []):
                        self.step_line(b[1], b[2], 'skipped')
                    self.play(other)
                self.mark(True)
                self.step_line(end, 'end', 'completed')
            else:
                _, no, text, body, end = node
                tries = int(re.search(r' tries (\d+)$', text).group(1))
                self.step_line(no, text, 'completed')
                for t in range(1, tries + 1):
                    said = ' '.join(b[2] for b in body if b[0] == 'step')
                    ref = re.search(r' ref (\d+) ', said)
                    point = re.search(r' point (-?\d+) (-?\d+) ', said)
                    if ref:   # a loop of uses or walks of a reference: someone fights the player on its first try
                        self.game['hostile'] = bool(t == 1 and int(ref.group(1)) in self.hostile)
                    elif point and (int(point.group(1)), int(point.group(2))) in self.hostile:
                        # a road's point named by its X Y (rung 69's swims): the same, its key kept for the fight
                        self.game['hostile'] = t == 1
                        self.game['hostile_at'] = (int(point.group(1)), int(point.group(2)))
                    first = len(self.lines)
                    self.marks = getattr(self, 'marks', [])
                    k0 = len(self.marks)
                    for b in body:
                        if b[0] == 'step':
                            self.run_step(b[1], b[2], (t, tries))
                        else:
                            self.play([b])
                    # the until's end reads a line condition as the engine does (aw_exec.c: at each step's start
                    # line_seen keeps the step before's texts only): the lines of the body's last step and the one
                    # before it, where a command's own lines arrive (this model prints them at the command's step),
                    # never a line of an earlier step of the try (seen on v0.0.75-dev2 2026-12-18: the yurt door's
                    # arrival line, three steps before the end, never ended seg_urshilaku_door_out's loop)
                    tail = self.marks[k0:]
                    while tail and tail[-1][1]:
                        tail.pop()
                    since = tail[-2][0] if len(tail) >= 2 else first
                    said = [x for x in self.lines[since:] if not x.startswith('batch ')]
                    ok, seen = self.condition(text.split(' ', 1)[1], said)
                    if ok:
                        self.step_line(end, 'end', 'completed', 'true after %d of %d tries: %s' % (t, tries, seen))
                        break
                    if t == tries:
                        self.step_line(end, 'end', 'failed', '%s: not true after %d tries: %s' % (text, tries, seen))
                        self.failed = (end, text)
                        raise Stop()
                    self.step_line(end, 'end', 'completed', 'false after try %d of %d, again: %s' % (t, tries, seen))
                self.prev = []

    def log(self):
        tree, _ = blocks(self.steps)
        try:
            self.play(tree)
            self.lines.append('dbgscript %s done: completed (%d of %d steps ended, 0 not completed) in 2104.6 s'
                              % (self.origin, self.total, self.total))
        except Stop:
            if self.failed:
                self.lines.append('batch q1 step %d/64 not-run: dbg events off' % 64)
                self.lines.append('dbgscript %s done: failed (%d of %d steps ended, 1 not completed); step %d: %s '
                                  'in 812.4 s' % (self.origin, self.k, self.total, self.k, self.failed[1]))
        return self.lines


def judge(lines):
    v = ql.verdict(lines)
    return v, v.result_line() if v else None


def held_by(by, rest):
    """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the result line of a run that held every rung, BY (flown, bypass) only through
    what stood in for the player, in the order of the quest's stages; REST the road and the rest as a pass shows them."""
    if not by:   # nothing stood in for the player: the pass itself
        return 'QUEST RESULT PASS: evidence steps 0 to 9 held; %s' % rest
    return ('QUEST RESULT INTERVENED (not a played pass): %s held only by a declared intervention; the other evidence steps 0 to 9 '
            'held; %s' % ('; '.join(by), rest))


def flown(stage, needs='no capability named'):
    """A stage whose goto or interact teleported: its rung 2 held by teleport, NEEDS the capability it stands in for."""
    return 'stage %s evidence step 2 by teleport (needs: %s)' % (stage, needs)


def bypass(stage, shortcut, rung=None, needs='no capability named'):
    """A stage that ran a declared bypass (tools/macro_library.py BYPASSES), at RUNG (0 in the start stage)."""
    return 'stage %s%s by %s (needs: %s)' % (stage, '' if rung is None else ' evidence step %d' % rung, shortcut, needs)


# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: what stands in for the player in the runs as the models play them, by stage
OPENING_HELD = [bypass('start', 'character-preset', 0, START_NEEDS)]
# rung 8 since v0.0.75: the levels earned by the player's own jumps (quests/main/seg_jump_level), nothing stands in;
# up to v0.0.74 two visits to the stats gym held stages gymtwo and gymthree by teleport, give-items and gym-workout
# the kits of rungs 2 and 7 name what they stand in for (tools/quest_ladder.py, the preps' needs)
# rungs 2 and 7 since v0.0.75 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): the axes and the potions bought on the Barter pages,
# the axes put on with the inventory window's own keys (DBG-WINDOW-KEYS-75): nothing stands in for the player
# (each purchase's gold is what the page asks, paid(): since v0.0.75 never the record's value)
BOX_PURCHASES = ('purchases played: axebuy (1 iron battle axe from Thorek for %d gold), healbuy (1 p_restore_health_s '
                 'from Sharn Gra-Muzgob for %d gold)' % (paid('thorek', 'iron battle axe'),
                                                         paid('sharn gra-muzgob', 'p_restore_health_s', 1, BOX)))
TOMB_PURCHASES = 'purchases played: axebuy (1 silver war axe from Mebestian Ence for %d gold)' % paid('mebestian ence',
                                                                                                     'silver war axe')
# since v0.0.75 the road from Balmora (the strider ridden) and the ascent (the player's own Levitate) are played
# since v0.0.75 rung 28 is played: the scrolls bought from Galbedir, the Open scroll cast by the player's own attack
# key with the magic readied, the strider ridden and the ascent flown
# CONSUME-SHORTCUT-INCONSISTENT-75 (barter75): a potion drunk with aw_inventory use is the consume shortcut, as
# dbg consume is, until the inventory window's own drink has a word; the stage that drinks one is held by it
# (the Temple's and the Mages Guild's prices there with the player's ranks of that rung: paid(..., _MINISTRY))
_MINISTRY = 'quests/main/from_caius_recalled_to_ministry_key'
MINISTRY_PASS = held_by([], 'the road 14 legs, 14 without a teleport; magic items cast: '
                        'quartersopen (sc_ondusisunhinging); services used: strider (Travel to Vivec, %d gold); '
                        'purchases played: templescroll (1 sc_ondusisunhinging from Ilen Faveran for %d gold), '
                        'scrollbuy (2 sc_ondusisunhinging from Galbedir for %d gold), scrollbuy (1 '
                        'sc_divineintervention from Galbedir for %d gold), invisbuy (1 p_invisibility_e from '
                        'Nalcarya Of White Haven for %d gold), invisbuy (1 p_invisibility_s from Nalcarya Of '
                        'White Haven for %d gold)' % (
                            ride('selvil sareloth', 18), paid('ilen faveran', 'sc_ondusisunhinging', 1, _MINISTRY),
                            paid('galbedir', 'sc_ondusisunhinging', 2, _MINISTRY),
                            paid('galbedir', 'sc_divineintervention', 1, _MINISTRY, after=2),
                            paid('nalcarya of white haven', 'p_invisibility_e'),
                            paid('nalcarya of white haven', 'p_invisibility_s', after=1)))
# the kits of rung 16 name what they stand in for (tools/quest_ladder.py, the preps' needs); the road is walked since
# v0.0.75
# rung 16 since v0.0.75: its healing bought from Nibani Maesa (a buy stage, played), the axe of rung 7 readied; the
# Restore Agility potions alone stay given, no merchant carrying them in its own record
# CONSUME-SHORTCUT-INCONSISTENT-75 (barter75): a potion drunk with aw_inventory use is the consume shortcut, as
# dbg consume is, until the inventory window's own drink has a word; the stage that drinks one is held by it
BOW_HELD = []   # bought in rung 15, drunk with the inventory window's own use since v0.0.75 (DBG-WINDOW-KEYS-75)
# since v0.0.75 the scrolls are cast by the player's own attack key with the magic readied, and the second Open scroll
# and Divine Intervention scroll are bought in rung 28: the kit's third Open scroll and Invisibility potions alone stay
FREED_KIT_NEEDS = ('the third Open scroll from another merchant on the road, and the Invisibility potions from the '
                   'things merchants own in their cells (BARTER-STOCK-OWNED-CONTAINERS-MISSING-75)')
FREED_HELD = []   # no kit since v0.0.75: all bought, the potions drunk with the inventory window's own use


def goto(ref, outcome, how='waypoint-assisted'):
    """A goto run's lines that end with OUTCOME (a reason after failed:)."""
    kind, oid, mp, cell, region, local, glob = PLACES[ref]
    return ['goto: start: %s %s, reference %d, base, Exterior cell %s at global %s; by auto, over the path grid'
            % (kind, oid, ref, cell, glob),
            'goto: done: %s: %s after 31 s; at map seyda, Exterior, cell 0,-9 (Ascadian Isles Region), local 3200 '
            '1000 180, global 1500 -67600 720, facing W; %s; route grid, 3 of 14 points walked, 0 seams, 2 side '
            'steps, 1 time round' % (outcome, oid, how)]


INFORMANTS = 'quests/main/from_blades_apprentice_to_vivec_informants'
INFORMANTS_STEPS = 169  # tools/macro_library.py expands it to that many steps (each until's body once; v0.0.76-dev1:
# seg_rest_bed's walk back to the bed after a fight, two steps in each of its two calls)
# the waypoint run from blades_apprentice, at level 3: Caius's orders for the Vivec informants, goodbye
INFORMANTS_TALKS = (
    ('orders', 4250, [
        'Event: Item added (id: gold_001, count 200, now 487)',
        'Event: Item added (id: bk_a1_v_vivecinformants, count 1, now 1)',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_V_VivecInformants, index 1)',
        'Event: Journal entry (id: A1_V_VivecInformants, index 1, text: Caius sent me to three informants in Vivec.)',
        'Event: Quest status (id: A1_V_VivecInformants, name: Vivec Informants, active)']),
    (None, -1, []),
)
BED = 57329
# the place the engine names at the bed (engine/aga/src/aw_interact.c place_words, as a v0.0.74 run printed it there)
BED_PLACE = 'map bmcaius, Interior, cell "Balmora, Caius Cosades\' House", local 0 -19 34, facing NW 337 P:0'


def box_geometry():
    """The level-up box's hit tests as engine/aga/src/aw_levelup.c box_key writes them: its numbers read from the
    source, the two tests checked to be written as this model plays them."""
    src = (ROOT / 'engine' / 'aga' / 'src' / 'aw_levelup.c').read_text(encoding='latin-1')
    g = {k: int(re.search(r'#define %s (\d+)' % k, src).group(1)) for k in ('ROW_Y', 'ROW_H', 'OK_X', 'OK_Y')}
    m = re.search(r'#define COL_X\(c\) \(\(c\)\?(\d+):(\d+)\)', src)
    g['COL'] = (int(m.group(2)), int(m.group(1)))
    g['tests'] = ('mouse_x>=OK_X-4 && mouse_x<OK_X+24 && mouse_y>=OK_Y-2 && mouse_y<OK_Y+8' in src and
                  'mouse_x>=x-12 && mouse_x<x+106 && mouse_y>=y-2 && mouse_y<y+ROW_H-2' in src and
                  'int x=COL_X(i/4),y=ROW_Y+(i%4)*ROW_H;' in src)
    return g


def box_hit(g, x, y):
    """What a press at X Y takes in the box: 'ok', an attribute's number (0 Strength ... 7 Luck), or None."""
    if g['OK_X'] - 4 <= x < g['OK_X'] + 24 and g['OK_Y'] - 2 <= y < g['OK_Y'] + 8:
        return 'ok'
    for i in range(8):
        cx, cy = g['COL'][i // 4], g['ROW_Y'] + (i % 4) * g['ROW_H']
        if cx - 12 <= x < cx + 106 and cy - 2 <= y < cy + g['ROW_H'] - 2:
            return i
    return None


class LevelRun(MadeRun):
    """MadeRun with the player's jump key, dbg jump, dbg levelup, dbg rest and the level-up box (engine/aga/src/
    aw_move.c, aw_levelup.c, aw_wait.c, aw_dialwin.c pointer_command, aw_msgbox.c): GAIN level progress a try of held
    jumps (JUMPS jumps a try, each a use of Acrobatics: the model raises Acrobatics by one for each point of level
    progress), WOKEN the rests a script wakes first, in order: 'assassin' (Tribunal's dbattackScript: its notice has no
    buttons, so no box, and an assassin who attacks), 'dream' (the main quest's Sleepers: a box with one button, Ok, and
    no one), or a number of rests woken with both. CHAIN: the buttons of the boxes a script shows one after the other
    once the box before is answered (as CharGen_ring_keley's two on v0.0.75-dev8), each new box's pointer in the
    screen's middle (aw_msgbox.c: a box opens with its pointer at the middle)."""

    BUTTON = (136, 119, 48, 22)   # the dream's box (seven lines) as its screen report gave it on v0.0.74-dev5
    JUMPS = 40

    def __init__(self, gain=2, woken=(), chain=(), **kw):
        super().__init__(**kw)
        woken = ['both'] * woken if isinstance(woken, int) else list(woken)
        self.gain, self.woken, self.box_g = gain, woken, box_geometry()
        self.button, self.chain = self.BUTTON, list(chain)
        self.game.update(level=1, progress=0, box=None, pointer=(160, 100), back=None, jumping=False, jumps=0,
                         acrobatics=15)

    def status(self):
        g = self.game
        return ['Level %d, level progress %d/10%s' % (g['level'], g['progress'],
                                                      ' (level-up due: rest)' if g['progress'] >= 10 else ''),
                'Attribute raises (multiplier): Str 0 (x1) Int 0 (x1)',
                'Acrobatics    %3d  40%% of %d.0 minor' % (g['acrobatics'], g['acrobatics'] + 1)]

    def command(self, text, n):
        g = self.game
        # the words as the console takes them (Cmd_TokenizeString): a quoted run is one word, its quotes left out
        w = [a or b for a, b in re.findall(r'"([^"]*)"|(\S+)', text)]
        if text == 'dbg levelup':
            return self.status()
        # the jump key held (+jump) and let go (-jump): the game jumps at each landing while it is held (aw_move.c
        # engine_jump); the console prints nothing for either
        if text == '+jump':
            g['jumping'] = True
            return []
        if text == '-jump':
            if g['jumping']:
                g['jumps'] += self.JUMPS
                g['progress'] += self.gain
                g['acrobatics'] += self.gain
            g['jumping'] = False
            return []
        if text == 'dbg jump':
            return ['Jump rules: the original\'s (aw_jump_rules 1); jumps made by them %d' % g['jumps']] + (
                ['The last jump (standing):'] if g['jumps'] else [])
        if text == 'dbg rest 8 bed %d' % BED:
            # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (v0.0.76-dev1): the use key's reach first (aw_wait.c debug_start,
            # aw_interact.c AW_InteractUseRange), the bed walked to before it
            out = ['dbg rest reach: the bed %d is 40.0 from the eye, within the use reach 48.0' % BED,
                   'dbg rest 8: resting 8 hours in the bed from 9 Last Seed 427, 10:00; before: health 80/80']
            if self.woken:
                kind = self.woken.pop(0)
                g.update(screen='game' if kind == 'assassin' else 'messagebox', hostile=kind != 'dream')
                # the rest's one end line comes first, the frame after the end (aw_wait.c rest_after_frame); the
                # waker and the placer as the host names them (aw_mwhost.c script_who). ex_dream and ex_assassin are
                # the model's ids; dbattackScript is the script the sleep scripts' line names
                return out + ['rest: ended: woken by a WakeUpPC from global script %s after 2 of 8 hours%s; at %s' % (
                                  'dbattackScript' if kind == 'assassin' else 'ex_dream',
                                  '; placed during the rest: ex_assassin (reference 9300) by PlaceAtPC from global '
                                  'script dbattackScript' if kind != 'dream' else '', BED_PLACE),
                              'dbg rest: after: health 80/80; woken after 2 of 8 hours (a script\'s WakeUpPC); now 9 '
                              'Last Seed 427, 12:00; 1 frame, 1 of them asleep (GetPCSleep 1)',
                              'sleep scripts: WakeUpPC 1, placements %d during the hours' % (kind != 'dream'),
                              'sleep scripts: dbAttackScript rolled %s of 0..99 (1 draw), chance 20 (20 for level band '
                              '1, less 0 for earlier attacks): %s' % (
                                  ('10', 'at or under it: the assassin comes') if kind != 'dream' else
                                  ('53', 'over it: no assassin this sleep')),
                              'dbg rest: OK (kind: full gameplay: the rest window\'s own code, its clicks skipped)']
            due = g['progress'] >= 10
            if due:
                g.update(screen='window', box=[])
            return out + ['rest: ended: %s; at %s' % ('the level-up box after a full rest of 8 hours' if due else
                                                      'a full rest of 8 hours, no level-up box', BED_PLACE),
                          'dbg rest: after: health 80/80; 8 of 8 hours passed; now 9 Last Seed 427, 18:00; 240 frames, '
                          '240 of them asleep (GetPCSleep 1)%s' % ('; the level-up box opened' if due else ''),
                          'dbg rest: OK (kind: full gameplay: the rest window\'s own code, its clicks skipped)']
        if w[:2] == ['dbg', 'pointer']:
            if w[2] in ('to', 'move'):
                if g['screen'] not in ('window', 'messagebox') and w[2] == 'to':
                    return ['Pointer: no window open']
                x, y = (int(w[3]), int(w[4])) if w[2] == 'to' else (g['pointer'][0] + int(w[3]),
                                                                      min(199, g['pointer'][1] + int(w[4])))
                dx, dy = x - g['pointer'][0], y - g['pointer'][1]
                g['pointer'] = (x, y)
                return ['Pointer injected move %d %d' % (dx, dy), 'Pointer at %d %d (window %s, key_dest %d)' % (
                    x, y, 'messagebox' if g['screen'] == 'messagebox' else 'open', 0 if g['screen'] == 'messagebox'
                    else 2)]
            if w[2] == 'up':
                return ['Pointer injected release']
            x, y = g['pointer']
            out = ['Pointer injected press']
            if g['screen'] == 'messagebox':
                bx, by, bw, bh = self.button
                if bx <= x < bx + bw and by <= y < by + bh:
                    if self.chain:   # the script's next box, opened as this one closes, its pointer in the middle
                        self.button, g['pointer'] = self.chain.pop(0), (160, 100)
                    else:
                        g['screen'] = 'game'
                        self.button = self.BUTTON
                return out
            if g['box'] is None:
                return out
            hit = box_hit(self.box_g, x, y)
            if hit == 'ok' and len(g['box']) == 3:
                g.update(level=g['level'] + 1, progress=g['progress'] - 10, box=None, screen='game')
                out.append('Level up: level %d, health 92/92.' % g['level'])
            elif isinstance(hit, int):
                if hit in g['box']:
                    g['box'].remove(hit)
                elif len(g['box']) < 3:
                    g['box'].append(hit)
                else:
                    g['box'][2] = hit
            return out
        if text == 'dbg screen' and g['box'] is not None:
            return ['aw-screen 1 {"r":"report","seq":7,"top":"levelup"}']
        if text == 'dbg screen' and g['screen'] == 'messagebox':   # aw_screen.c: the box's one target, its hover
            bx, by, bw, bh = self.button
            x, y = g['pointer']
            return ['aw-screen 1 {"r":"window","z":0,"name":"messagebox","gen":1,"modal":true,"rect":[10,49,300,102],'
                    '"title":null}',
                    'aw-screen 1 {"r":"target","win":"messagebox","kind":"button","id":"button:1","rect":[%d,%d,%d,%d],'
                    '"label":"Ok","rec":null,"on":true,"hover":%s,"sel":true,"key":"1"}' % (
                        bx, by, bw, bh, 'true' if bx <= x < bx + bw and by <= y < by + bh else 'false')]
        return super().command(text, n)


TOMB = 'quests/main/tomb_walk_to_llevule_skull'
TOMB_STEPS = 1392    # tools/macro_library.py expands it to that many steps (each until's body once); 264 up to
                     # v0.0.74, with a console facing before each hinged door; 326 before legs 5 and 6 of the road
                     # had road points, 750 before legs 3, 4 and 7, the shop's road, the crossroads' and the tomb
                     # door's had theirs, 1095 before legs 2 and 3 walked the library's road out of Balmora
                     # (guild_to_arkngthand, v0.0.79), 1354 before each hinged door was looked at first, 1364 before
                     # a foe out of his reach held no walk up (seg_tomb_fight_on)
# DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74: each hinged door's leaf closed, in map local units (the door model's box,
# tools/mesh_convert.py, placed by the master's position and yaw, divided by four): X from, X to, the Y of its face on
# the side the route comes from (the leaf is 2 units thick behind it)
TOMB_LEAVES = {332331: (240, 272, 1409), 332329: (624, 656, 1217)}
# The hinges, in route order (map local X Y): each leaf runs 32 units west of its hinge and opens a quarter turn
# clockwise seen from above (engine/aga/src/aw_hinged_door.c pose: the yaw falls by the amount open), into the side
# the route comes from; it stops while its next step would meet the player (AW_HingedDoorTick)
TOMB_HINGES = {332331: (272, 1409), 332329: (656, 1217)}
TOMB_LEAF = 32
TOMB_PLAYER = (7.32, 7.12)     # half the player's box in X and Y (engine/aga/qc/world.qc PutClientInServer)
TOMB_PAST = {332329: 332331, 376620: 332329}   # a walk's target, and the door its route goes through
# v0.0.74-dev5 r6, console.log:784 and 813: leg 4's walk on the grid from map local 247 1430, where leg 3's use left the
# player in the swing of 332331's leaf, so the leaf stopped across the doorway
TOMB_BLOCKED = ['goto: start: door in_velothismall_ndoor_01 (342 of 954), reference 332329, base game, map '
                'ri8c361151ce (Interior) at 656 1217 3312; by walk over the path grid',
                'goto: done: failed: blocked: in_velothismall_ndoor_01 (342 of 954) the link from the room\'s point 50 '
                'to the room\'s point 23 is blocked, 41 short of it, in the way: the map (a wall or a fixed shape); at '
                'map ri8c361151ce, Interior, cell "Andrano Ancestral Tomb", local 262 1424 3456, facing S 187 P:0; '
                'waypoint-assisted; route grid, 1 of 6 points walked, 0 seams, 10 side steps, 1 time round']


def in_swing(ref, at):
    """True when the player's box at AT (map local X Y) meets the quarter circle REF's leaf sweeps as it opens."""
    hx, hy = TOMB_HINGES[ref]
    x0, x1 = at[0] - TOMB_PLAYER[0], min(at[0] + TOMB_PLAYER[0], hx)
    y0, y1 = max(at[1] - TOMB_PLAYER[1], hy), at[1] + TOMB_PLAYER[1]
    if x0 > x1 or y0 > y1:
        return False
    nx, ny = min(max(hx, x0), x1), min(max(hy, y0), y1)
    return (nx - hx) ** 2 + (ny - hy) ** 2 < TOMB_LEAF ** 2


# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: every hinged door of the tomb (in_velothismall_ndoor_01, all CHIM placements): its hinge
# (map local, as dbg door list prints it), its leaf closed (X from, to, Y from, to: the model's collision table at the
# placed yaw) and a place to use it from on each side, out of the leaf's swing: first on the side it swings into, then on
# the other. Found on the v0.0.79-dev1 build's room with the engine's own trace (chim_placed_trace.c): the player's box
# against the leaf at each of its 91 whole degrees, the leaf in reach and in sight, and the straight way on through the
# open doorway free. Four of the corridors are as wide as the doorway: there the place lies past the use's 40 units, and the
# use walks the last ones and stops clear of the leaf too
TOMB_DOORS = {
    322677: ((720, 1537, 3504), (687.6, 720.2, 1534.6, 1538.4), (692, 1585, 3526), (688, 1507, 3520)),
    332323: ((688, 1727, 3504), (687.8, 720.4, 1725.6, 1729.4), (716, 1679, 3520), (700, 1757, 3520)),
    332327: ((799, 1392, 3312), (797.6, 801.4, 1359.6, 1392.2), (783, 1336, 3332), (831, 1386, 3328)),
    332329: ((656, 1217, 3312), (623.6, 656.2, 1214.6, 1218.4), (604, 1241, 3336), (630, 1187, 3328)),
    332331: ((272, 1409, 3440), (239.6, 272.2, 1406.6, 1410.4), (222, 1433, 3456), (250, 1377, 3456)),
    332333: ((400, 1601, 3504), (367.6, 400.2, 1598.6, 1602.4), (370, 1649, 3522), (370, 1571, 3520)),
    332335: ((400, 1601, 3408), (367.6, 400.2, 1598.6, 1602.4), (370, 1649, 3424), (370, 1571, 3424))}

# The two doors the trial goes through: a point before the open doorway and one past it, the walk between them by the
# forward key (quests/main/seg_tomb_trial_through). The player's box goes through from 24 to 10 units west of the hinge
# and nowhere else, from either side: the engine's trace over the v0.0.79-dev1 room ri8c361151ce, both leaves at 90
# degrees, one unit at a time (247 and 263 stop at 332331, 631 and 647 at 332329)
TOMB_THROUGH = {332331: ((258, 1437), (257, 1376)), 332329: ((642, 1245), (641, 1184))}
TOMB_FREE = (-24, -10)


# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the boxes the crosshair's pick takes the tomb's undead by (aw_inspect.c model_hit: the
# drawn model's frame box, its front along +Y), from the v0.0.79-dev1 build's models: low and high corner, map units
TOMB_BOXES = {'skeleton': ((-5.6, -13.0, -0.8), (6.6, 9.5, 33.5)), 'ancestor_ghost': ((-20.8, -31.6, -9.7), (18.9, 19.2, 42.9))}


def fight_camera_meets(box, gap, side, tilt):
    """Whether the middle ray of dbg cam fight at rest (aw_cam_rules.c AW_CamFightGoal: through the middle between the two, SIDE
    degrees off their line, TILT down) meets the BOX of a foe that faces the player GAP units from him, bounds to bounds"""
    (lo, hi), apart = box, gap + 2 * 7.32
    c, t = math.radians(side), math.radians(tilt)
    # the foe at 0 0 0 facing +Y, the player APART in front of him, his middle 16.6 over the floor
    ray = (math.sin(c) * math.cos(t), -math.cos(c) * math.cos(t), -math.sin(t))
    near, far = -1e9, 1e9
    for at, d, a, b in zip((0, apart / 2, 16.6), ray, lo, hi):
        if abs(d) < 1e-9:
            if not a <= at <= b:
                return False
            continue
        near, far = max(near, min((a - at) / d, (b - at) / d)), min(far, max((a - at) / d, (b - at) / d))
    return near <= far


def outline_gap(a, b):
    """The distance on the level between two convex outlines (corner lists), 0 when they meet."""
    for p in (a, b):
        for i in range(len(p)):
            nx, ny = p[i][1] - p[i - 1][1], p[i - 1][0] - p[i][0]
            pa, pb = [nx * x + ny * y for x, y in a], [nx * x + ny * y for x, y in b]
            if max(pa) < min(pb) or max(pb) < min(pa):
                best = 1e9
                for q, r in ((a, b), (b, a)):
                    for x, y in q:
                        for k in range(len(r)):
                            (x0, y0), (x1, y1) = r[k - 1], r[k]
                            t = ((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / ((x1 - x0) ** 2 + (y1 - y0) ** 2)
                            t = max(0.0, min(1.0, t))
                            best = min(best, math.hypot(x - x0 - t * (x1 - x0), y - y0 - t * (y1 - y0)))
                return best
    return 0.0


def leaf_gap(ref, at, step=3):
    """How far the player's box at AT (map local X Y) stays from REF's leaf on the level while it opens: the least over
    every STEP degrees of its quarter turn (engine/aga/src/aw_hinged_door.c pose: the yaw falls, clockwise from above)."""
    (hx, hy, _), (x0, x1, y0, y1), _, _ = TOMB_DOORS[ref]
    w, d = TOMB_PLAYER
    me = [(at[0] - w, at[1] - d), (at[0] + w, at[1] - d), (at[0] + w, at[1] + d), (at[0] - w, at[1] + d)]
    least = 1e9
    for a in range(0, 91, step):
        c, s = math.cos(math.radians(-a)), math.sin(math.radians(-a))
        least = min(least, outline_gap(me, [(hx + c * (x - hx) - s * (y - hy), hy + s * (x - hx) + c * (y - hy))
                                            for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]))
    return least


def tomb_side(at):
    """The side of the doors a walk's point AT is on, the route's side of the nearest door: 0 before 332331, 1 between
    the doors (the macro walks only to points beside a door, before it)."""
    near = [(hx - at[0]) ** 2 + (hy - at[1]) ** 2 for hx, hy in TOMB_HINGES.values()]
    return near.index(min(near))
# v0.0.74-dev5 r5, console.log:909: the use from beside the doorway of 332329, inside its hinge square, its five aim
# points over that square
TOMB_REFUSED = ('interact: done: failed: refused: in_velothismall_ndoor_01 (342 of 954) the use key\'s focus is '
                'nothing, not it (35 from the eye; 5 aim points over its box tried); at map ri8c361151ce, Interior, '
                'cell "Andrano Ancestral Tomb", local 678 1243 3328, facing SW 221 P:-24; full gameplay; route '
                'straight (the target nearer than the path grid)')


class TombRun(MadeRun):
    """MadeRun inside Andrano Ancestral Tomb: its load door from outside, its hinged doors opened (aw_interact_rules.c
    "door opened", or "door closed" for one already open), and the undead dbg fightallhostiles takes on (aw_fight.c's
    enemy lines), one of FOES a fight. A hinged door's use meets its leaf only from in front of it (the walk to X Y,
    dbg view walk; the use turns the view to the leaf itself, as the mouse does, since v0.0.75 with no dbg aim before
    it): otherwise the r5 refusal (TOMB_REFUSED). A door opened
    from inside its leaf's swing stays held across its doorway until a walk takes the player out of the swing; the walk
    on the grid through a door shut or held fails there (r6, TOMB_BLOCKED), and a walk to a point past it does not
    arrive. WALK_ENDS (a walk's target X Y: X Y) puts the player elsewhere when that walk ends."""

    FOES = [(441380, 'Skeleton Archer'), (331123, 'Bonewalker'), (452515, 'Skeleton')]

    def __init__(self, open_doors=(), foes=None, attacked=(), walk_ends=None, **kw):
        super().__init__(**kw)
        self.open_doors, self.foes = set(open_doors), list(self.FOES if foes is None else foes)
        self.attacked = set(attacked)   # the walks (by reference) attacked on the way: they run until stopped
        self.walking = None
        self.walk_ends = dict(walk_ends or {})
        self.stand, self.yaw = None, None
        self.room = 0          # the side of the doors the player is on: 0 before 332331, 1 between, 2 past 332329
        self.held = set()      # the doors whose leaf the player holds, standing in its swing
        self.kind, self.stuck = 'CHIM', set()   # dbg door list's word for the doors; the leaves something else holds

    def facing_the_leaf(self, ref):
        """1 when the player stands in front of REF's leaf, on the route's side within the use's reach (the use turns
        the view to the leaf itself)."""
        if ref not in TOMB_LEAVES or self.stand is None:
            return False
        lo, hi, face = TOMB_LEAVES[ref]
        x, y = self.stand
        if math.hypot(x - TOMB_DOORS[ref][2][0], y - TOMB_DOORS[ref][2][1]) <= 12:   # beside the doorway, off its free end
            return True
        return lo < x < hi and 0 < y - face <= 40

    def blocked(self, ref, how):
        """The lines of a walk to REF whose route meets a door shut or held across its doorway, or None."""
        past = TOMB_PAST.get(ref)
        if past is None or (past in self.open_doors and past not in self.held):
            if past is not None:
                self.room = max(self.room, list(TOMB_HINGES).index(past) + 1)
            return None
        if ref == 332329 and how == 'walk':
            return list(TOMB_BLOCKED)
        kind, oid, mp, cell, region, local, glob = PLACES[ref]
        start = 'goto: start: %s %s, reference %d, base, map %s (Interior) at %s; by %s, over the path grid' % (
            kind, oid, ref, mp, local, how)
        if how == 'walk':
            return [start, 'goto: done: failed: blocked: %s the link from the room\'s point 33 to the room\'s point 36 '
                    'is blocked, 30 short of it, in the way: the map (a wall or a fixed shape); at map ri8c361151ce, '
                    'Interior, cell "Andrano Ancestral Tomb", local 646 1244 3328, facing S 180 P:0; '
                    'waypoint-assisted; route grid, 1 of 3 points walked, 0 seams, 0 side steps, 1 time round' % oid]
        return [start, 'goto: done: reached: %s faced, 40 from the eye (use reach 48); at %s; teleport-assisted; route '
                'teleport fallback (the walk stopped 30 from it, in the way: the map (a wall or a fixed shape))' % (
                    oid, self.place(ref))]

    def command(self, text, n):
        g = self.game
        m = re.match(r'^dbg inventory equip "?([^"]+?)"?$', text)
        if m and m.group(1) in ('fireblade', 'silver war axe') and not g['items'].get(m.group(1)):
            return ['inventory: equip: REFUSED: not carried: %s; the inventory window closed' % m.group(1)]
        if m and m.group(1) in ('fireblade', 'silver war axe'):   # aw_winkeys_rules.c: the window's own equip
            g['right'] = m.group(1)
            return ['inventory: equip: done: 1 %s ("%s") with the inventory window\'s own keys (row 3 of 9, All; '
                    'E), worn 0 -> 1; the window said "Equipped %s"; the inventory window closed' % (
                        m.group(1), m.group(1).title(), m.group(1).title())]
        if text == 'dbg ready weapon':   # aw_fight.c stance_end: readied_words, the right hand's kind, name and id
            return ['dbg ready: weapon: OK in 0.9 s (2 steps): %s' % {
                'fireblade': 'short blade Fireblade (fireblade)',
                'silver war axe': 'axe Silver War Axe (silver war axe)'}.get(g.get('right'),
                                                                            'axe Iron Battle Axe (iron battle axe)')]
        m = re.match(r'^dbg view walk (-?\d+) (-?\d+)$', text)
        if m:   # aw_debug.c walkto_command, then walkto_move within 12 units of it; a point past a door never reached
            goal = (int(m.group(1)), int(m.group(2)))
            if tomb_side(goal) != self.room:
                return ['Walk to: %s %s.' % m.groups()]
            self.stand = self.walk_ends.get(goal, goal)
            self.held = {r for r in self.held if in_swing(r, self.stand)}   # out of its swing, the leaf turns on
            return ['Walk to: %s %s.' % m.groups(), 'Walk to: reached.']
        if text == 'dbg door list':      # aw_hinged_door.c, read only: each leaf's angle, the word for a turn, its hinge
            chim = len(TOMB_DOORS) if self.kind == 'CHIM' else 0
            return ['Hinged doors: 1128 in the table, 7 here (%d room map edicts, %d CHIM placements), 0 moving' % (
                len(TOMB_DOORS) - chim, chim)] + ['  %d %s %s lock 0 at %d %d %d' % (
                    d, self.kind, '0/90 deg' if d not in self.open_doors else
                    '17/90 deg opening' if d in self.stuck or d in self.held else '90/90 deg', *row[0])
                    for d, row in TOMB_DOORS.items()]
        m = re.match(r'^dbg aim (\d+) (-?\d+)$', text)
        if m:   # aw_debug.c aim: the view set, no line
            self.yaw = int(m.group(1))
            return []
        m = re.match(r'^dbg goto ref (\d+) (walk|auto) path$', text)
        if m:
            out = self.blocked(int(m.group(1)), m.group(2))
            if out:
                return out
        m = re.match(r'^dbg goto ref (\d+) walk path$', text)
        if m:   # a walk on the grid leaves wherever it ends: the stand and the facing are taken again after it
            self.stand, self.yaw = None, None
        if m and int(m.group(1)) in self.attacked:   # aw_interact.c: the start line, the walk going on
            ref = int(m.group(1))
            self.attacked.discard(ref)
            self.walking, g['hostile'] = ref, True
            kind, oid, mp, cell, region, local, glob = PLACES[ref]
            return ['goto: start: %s %s, reference %d, base, map %s (Interior) at %s; by walk, over the path grid' % (
                kind, oid, ref, mp, local)]
        if text == 'dbg goto status':
            if self.walking:
                return ['goto: walking, %s (door, reference %d), 4 s since it started (walk, path)' % (
                    PLACES[self.walking][1], self.walking), 'goto: route point 6 of 21, 0 side steps, 0 times round']
            return ['goto: nothing runs']
        if text == 'dbg goto stop':
            if not self.walking:
                return ['goto: nothing runs']
            ref, self.walking = self.walking, None
            return ['goto: done: failed: interrupted: stopped by dbg goto stop; at map ri8c361151ce, Interior, cell '
                    '"Andrano Ancestral Tomb", local 1500 6900 14400, facing S; waypoint-assisted; route grid, 6 of 21 '
                    'points walked, 0 seams, 0 side steps, 0 times round']
        m = re.match(r'^dbg interact ref (\d+) walk( path)?$', text)
        if m and int(m.group(1)) in (148757, 332331, 332329):
            ref = int(m.group(1))
            kind, oid, mp, cell, region, local, glob = PLACES[ref]
            start = 'interact: start: door %s, reference %d, base; by walk%s' % (
                oid, ref, ' over the path grid' if m.group(2) else '')
            if ref == 148757:
                g['map'] = 'ri8c361151ce'
                return [start, 'interact: done: door used: %s (reference %d); at map ri8c361151ce, Interior, cell '
                        '"Andrano Ancestral Tomb", local 1376 7552 14624, facing S; full gameplay; route straight (in '
                        'reach where the player stands: no walk)' % (oid, ref)]
            if not self.facing_the_leaf(ref):
                return [start, TOMB_REFUSED]
            was = ref in self.open_doors
            self.open_doors ^= {ref}
            self.held.discard(ref)
            if not was and in_swing(ref, self.stand):   # opened with the player in its swing: it stops against him
                self.held.add(ref)
            return [start, 'interact: done: door %s: %s (reference %d); at map ri8c361151ce, Interior, cell "Andrano '
                    'Ancestral Tomb", local %s, facing S; waypoint-assisted; route grid, 9 of 9 points walked, 0 seams, '
                    '0 side steps, 0 times round' % ('closed' if was else 'opened', oid, ref, local)]
        if text.startswith('dbg fightallhostiles') and self.foes:
            g['hostile'] = False
            ref, name = self.foes.pop(0)
            return ['dbg fightallhostiles: enemy 1: %s (reference %d, creature), 410 units away' % (name, ref),
                    'dbg fightallhostiles: OK: all enemies down after 21.0 s: 1 enemy, 1 killed, 0 failed: 14 swings, '
                    '8 hits, 6 misses, 60 health dealt, 22 taken, 2 blocked, 1 heals; once']
        return super().command(text, n)


MILO = 'quests/main/from_vivec_informants_to_mehra_milo'
MILO_STEPS = 217     # tools/macro_library.py expands it to that many steps (each until's body once); 113 up to
                     # v0.0.74, its one teleported leg from Balmora
MILO_REF = 294923
# the silt striders' travel menus (engine/aga/src/aw_scene.c travel_command, the caravaner's own destinations in the
# master's order since v0.0.75): label, map, fare, hours. The ridden rows are the master's (the arrival's town map, or
# the open world's map the v0.0.75-dev2 build gives the arrival's cell; the fare before the barter, which the menu
# shows as the speaker asks it: asked(..., fare=True), engine/aga/src/aw_dialwin.c; the hours); the other rows' maps
# are not read here, so the model calls them unread.
STRIDER_ROWS = {'Selvil Sareloth': [('Ald-ruhn', 'vf0801', 18, 4), ('Seyda Neen', 'seyda', 13, 3),
                                    ('Suran', 'unread', 20, 5), ('Vivec', 'vivec_city', 18, 4)],
                'Adondasi Sadalvel': [('Seyda Neen', 'unread', 10, 2), ('Suran', 'unread', 7, 1),
                                      ('Molag Mar', 'vf2010', 18, 4), ('Balmora', 'balmora', 19, 4)],
                'Navam Veran': [('Balmora', 'balmora', 18, 4), ('Khuul', 'vf0267', 23, 5), ('Maar Gan', 'unread', 11, 2),
                                ('Gnisis', 'vf0133', 19, 4)],
                'Seldus Nerendus': [('Maar Gan', 'unread', 14, 3), ('Ald-ruhn', 'vf0801', 23, 5),
                                    ('Gnisis', 'unread', 12, 3)],
                'Talmeni Drethan': [('Gnaar Mok', 'vf0322', 29, 7), ('Dagon Fel', 'vf1539', 34, 8)],
                # rung 49's ships (Morrowind.esm, their AI travel records in the master's order)
                'Haema Farseer': [('Tel Mora', 'vf2141', 20, 5), ('Sadrith Mora', 'unread', 41, 10),
                                  ('Khuul', 'unread', 34, 8), ('Tel Aruhn', 'unread', 38, 9)],
                # (rung 63's boat to Tel Aruhn, cell 15,5 on the open world's map vf2251; Sadrith Mora's 17,4 on vf2332)
                'Tonas Telvani': [('Sadrith Mora', 'vf2332', 21, 5), ('Dagon Fel', 'unread', 20, 5),
                                  ('Vos', 'vf2052', 1, 0), ('Tel Aruhn', 'vf2251', 19, 4)],
                # rung 50's boat to Tel Mora, rung 55's to Tel Aruhn and rung 57's to Sadrith Mora (Morrowind.esm, her
                # AI travel records in the master's order; Tel Aruhn's cell 15,5 on the open world's map vf2251, Sadrith
                # Mora's 17,4 on vf2332)
                'Sedyni Veran': [('Sadrith Mora', 'vf2332', 21, 5), ('Tel Aruhn', 'vf2251', 19, 4),
                                 ('Tel Mora', 'vf2141', 1, 0)],
                'Valveli Arelas': [('Khuul', 'vf0271', 29, 7), ('Hla Oad', 'unread', 16, 4)],
                'Masalinie Merian': [('Ald-ruhn, Guild of Mages', 'ride87a1e2dc', 10, 0),
                                     ('Vivec, Guild of Mages', 'vqi013', 10, 0),
                                     ("Sadrith Mora, Wolverine Hall: Mage's Guild", 'rib0a7ba650e', 10, 0),
                                     ('Caldera, Guild of Mages', 'ri57c6758922', 10, 0)],
                'Iniel': [('Ald-ruhn, Guild of Mages', 'ride87a1e2dc', 10, 0), ('Balmora, Guild of Mages', 'bmmages', 10, 0),
                          ('Vivec, Guild of Mages', 'vqi013', 10, 0), ('Caldera, Guild of Mages', 'ri57c6758922', 10, 0)],
                # rung 62's guides of Caldera and Ald-ruhn (Morrowind.esm, their travel records in the master's order)
                'Emelia Duronia': [('Balmora, Guild of Mages', 'bmmages', 10, 0),
                                   ('Ald-ruhn, Guild of Mages', 'ride87a1e2dc', 10, 0),
                                   ("Sadrith Mora, Wolverine Hall: Mage's Guild", 'rib0a7ba650e', 10, 0),
                                   ('Vivec, Guild of Mages', 'vqi013', 10, 0)],
                'Erranil': [('Balmora, Guild of Mages', 'bmmages', 10, 0), ('Vivec, Guild of Mages', 'vqi013', 10, 0),
                            ("Sadrith Mora, Wolverine Hall: Mage's Guild", 'rib0a7ba650e', 10, 0),
                            ('Caldera, Guild of Mages', 'ri57c6758922', 10, 0)],
                # rung 60's boats (Morrowind.esm, their AI travel records in the master's order; the dev8 build's
                # image/boot/id1/travel.txt gives the same rows)
                'Rindral Dralor': [('Vivec, Foreign Quarter', 'vivec_city', 19, 4), ('Hla Oad', 'vf0513', 40, 10),
                                   ('Tel Branora', 'vf2154', 10, 2)],
                'Nireli Farys': [('Vivec, Foreign Quarter', 'vivec_city', 21, 5), ('Molag Mar', 'vf2080', 10, 2),
                                 ('Sadrith Mora', 'vf2332', 35, 8), ('Ebonheart', 'vivec_city', 24, 6)],
                'Gals Arethi': [('Tel Branora', 'vf2154', 35, 8), ('Ebonheart', 'vivec_city', 46, 11),
                                ('Tel Mora', 'vf2141', 21, 5), ('Dagon Fel', 'vf1539', 41, 10)]}


def stage_fare(quest, stage):
    """The gold the model's travel menu takes for QUEST's travel stage STAGE: its speaker and row from the ladder
    (tools/quest_ladder.py), the row's master fare from STRIDER_ROWS, as that speaker asks it (ride)."""
    spec = next(s for s in ql.QUESTS[quest]['stages'] if s['id'] == stage)
    row = next(r for r in STRIDER_ROWS[spec['speaker'].title()] if r[0] == spec['row'])
    return ride(spec['speaker'], row[2], quest)


class StriderRun(MadeRun):
    """MadeRun with Vvardenfell's silt striders (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): a caravaner's Travel row chosen in
    his window (dbg autodialogue guided service:travel) closes it and opens his travel menu; dbg travel status lists
    its rows; dbg travel ride WHAT rides the row whose label matches (letters and digits, case ignored), the fare off
    the gold and the player in the row's map; player->getitemcount gold_001 reads the gold (aw_mwhost.c, the console's
    form "getitemcount gold_001 -> N")."""

    def command(self, text, n):
        g = self.game
        rows = STRIDER_ROWS.get(g.get('speaker'))
        if text == 'dbg autodialogue guided service:travel' and rows and g['screen'] == 'dialogue':
            g['screen'] = 'menu'
            return ['Autodialogue: guided, 1 step: service:travel',
                    'Autodialogue: conversation open (%s), generation 2' % g['speaker'],
                    'Autodialogue step 1/1 service:travel: OK: service "Travel" chosen, the conversation closed, '
                    'generation 3', 'Autodialogue: done: OK (1 step, %s)' % g['speaker']]
        if text == 'player->getitemcount gold_001':
            return ['getitemcount gold_001 -> %d' % g['items'].get('gold_001', 0)]
        # a Levitation potion drunk as the inventory's Use drinks it (aw_inventory use), and the player's own flight
        # by it (dbg goto ... fly: engine/aga/src/aw_interact.c; docs/FS-UAE-DEVELOPMENT.md "Go to and use")
        # (any of the master's Levitation potions: p_levitation_b, _c, _s, _q and _e; rung 60 drinks the Standard one)
        m = re.match(r'^aw_inventory use "(p_levitation_[bcsqe])"$', text)
        if m:
            potion = m.group(1)
            have = g['items'].get(potion, 0)
            if have < 1:
                return ['Diagnostic use refused: not carried.']
            g['levitating'] = True
            return ['DIAGNOSTIC use %s: done.' % potion,
                    'Event: Item removed (id: %s, count 1, now %d)' % (potion, have - 1)]
        if text == 'dbg levitate status':
            return ['dbg levitate: off']
        m = re.match(r'^dbg goto ref (\d+) fly$', text)
        if m:
            ref = int(m.group(1))
            kind, oid, mp, cell, region, local, glob = PLACES[ref]
            start = 'goto: start: %s %s, reference %d, base; by fly' % (kind, oid, ref)
            if not g.get('levitating') or mp != g['map']:
                return [start, 'goto: done: refused: the player is not levitating: no Levitate effect on him']
            # the flight takes its seconds: its done line comes after the still taken as it rises (seg_fly_to); the
            # planner's answer is the engine's route line (aw_interact.c fly_plan_frame: "route WORDS, N legs, K routes
            # tried; at PLACE"), the line seg_fly_to's wait on " routes " ends on
            self.flight = ['goto: done: reached: %s faced, 60 from the eye (use reach 72); at %s; full gameplay; '
                           'route fly, straight' % (oid, self.place(ref))]
            return [start, 'goto: fly: to %s from map %s: LEV, 50 units/s along the view; the route is chosen' % (
                oid, g['map']), 'goto: fly: route straight, 1 leg, 1 routes tried; at map %s' % g['map']]
        if text.startswith('dbg screenshot ') and getattr(self, 'flight', None):
            out, self.flight = self.flight, None
            return out
        if text == 'dbg travel status' and rows:
            if g['screen'] != 'menu':
                return ['travel: closed']
            return ['travel: open: Travel: %s, %d destinations, gold %d, row 1 selected' % (
                g['speaker'], len(rows), g['items'].get('gold_001', 0))] + [
                'travel: row %d: "%s" (map %s), %d gold, %d hours' % (i, r[0], r[1], self.price(g['speaker'], r[2], True),
                                                                      r[3]) for i, r in enumerate(rows, 1)] + [
                'travel: row %d: Cancel' % (len(rows) + 1)]
        if text.startswith('dbg travel ride ') and rows:
            if g['screen'] != 'menu':
                return ['travel: ride: FAILED: the travel menu is not open']
            key = ''.join(c for c in text[16:].lower() if c.isalnum())
            row = next((r for r in rows if ''.join(c for c in r[0].lower() if c.isalnum()) == key), None)
            if row is None:
                return ['travel: ride: FAILED: no row "%s"' % text[16:]]
            label, mp, fare, hours = row
            fare = self.price(g['speaker'], fare, True)   # the menu's fare: the master's, as the speaker asks it
            gold = g['items'].get('gold_001', 0)
            if gold < fare:
                return ['travel: ride: FAILED: "%s": You do not have enough gold.' % label]
            g['items']['gold_001'] = gold - fare
            g.update(screen='game', map=mp)
            return ['travel: ride: done: "%s" (map %s), %d gold paid, %d hours: the arrival loads' % (label, mp, fare,
                                                                                                       hours)]
        return super().command(text, n)


class MiloRun(StriderRun):
    """MadeRun in the Library of Vivec with Mehra Milo (Morrowind.esm, MehraMiloScript): her first greeting (Journal 10,
    AiTravel, Goodbye), her walk to the back of the library done after WALK more uses (her greeting meanwhile changes
    nothing), her greeting then (Journal 20, addtopic "Progress of Truth"), and her two topics. A greeting's lines come
    between the use's start line and its done line, as the game prints them (the greeting runs as the window opens)."""

    TOPICS = {'topic:progress_of_truth': ('Progress of Truth', 4601, 30, 'Mehra Milo told me of Progress of Truth.'),
              'topic:nerevarine_cult': ('Nerevarine cult', 4602, 50, 'Mehra Milo told me of the Nerevarine cult.')}
    START = ('interact: start: person mehra milo, reference %d, base game, map vpi011 (Interior) at -3 489 -94; '
             'by auto, over the path grid' % MILO_REF)
    DONE = ('interact: done: dialogue opened: mehra milo (with Mehra Milo, reference %d, disposition 50, was 50); at map '
            'vpi011, Interior, cell "Vivec, Library of Vivec", local unknown, facing E; full gameplay; route '
            'straight' % MILO_REF)

    def __init__(self, walk=1, **kw):
        super().__init__(**kw)
        self.walk = walk

    @staticmethod
    def journal(index, text):
        return ['Event: Journal notice (text: Your journal has been updated., shown)',
                'Event: Journal updated (id: A1_10_MehraMilo, index %d)' % index,
                'Event: Journal entry (id: A1_10_MehraMilo, index %d, text: %s)' % (index, text)]

    def command(self, text, n):
        g = self.game
        if text == 'dbg levelup':
            return ['Level 3, level progress 2/10']
        if text == 'dbg interact ref %d auto path' % MILO_REF:
            stage = g['journal'].get('A1_10_MehraMilo', 0)
            if stage == 0:
                said = self.journal(10, 'Mehra Milo asked me to follow her.')
            elif self.walk > 0:
                self.walk -= 1
                said = []
            else:
                said = self.journal(20, 'I found Mehra Milo in the back of the library.') + [
                    'Event: Topic added (id: Progress of Truth)']
            g['screen'], g['speaker'] = 'dialogue', 'Mehra Milo'
            return [self.START] + said + [self.DONE]
        if text.startswith('dbg autodialogue guided ') and g.get('speaker') == 'Mehra Milo':
            word = text.split(' ', 3)[3]
            if g['screen'] != 'dialogue':
                return ['Autodialogue: REFUSED: no conversation open (talk to someone first, or give id and the '
                        'speaker)']
            out = ['Autodialogue: guided, 1 step: %s' % ql.step_id(word),
                   'Autodialogue: conversation open (Mehra Milo), generation 1']
            if word == 'goodbye':
                g['screen'] = 'game'
                return out + ['Autodialogue step 1/1 button:goodbye: OK: the conversation closed',
                              'Autodialogue: done: OK (1 step, Mehra Milo)']
            topic, entry, index, note = self.TOPICS[word]
            return out + ['Autodialogue step 1/1 %s: OK: topic "%s", INFO entry %d, generation 2' % (
                ql.step_id(word), topic, entry), 'Autodialogue: done: OK (1 step, Mehra Milo)'] + self.journal(index, note)
        return super().command(text, n)


# her use's start line as a walk prints it (MadeRun.walked), and the rung's result as the model plays it
MILO_WALKED = MiloRun.START.replace('; by auto, over the path grid', '; by walk over the path grid')
# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: rung 9 played from Caius's house to her, no stage held by an intervention
MILO_PASS = ('QUEST RESULT PASS: evidence steps 0 to 9 held; the road 5 legs, 5 without a teleport; services used: strider '
             '(Travel to Vivec, %d gold)' % stage_fare(MILO, 'strider'))


HULEEYA = 'quests/main/from_mehra_milo_to_huleeya'
HULEEYA_STEPS = 414 # tools/macro_library.py expands it to that many steps (each until's body once); 188 walked
                    # door by door, and four seg_door_leg calls with the scene's sleep and load in each try; 199 since
                    # Jobasha's door waits on her journal (FOLLOWER-ARRIVES-IN-PLAYER-WAY-74, the 2026-12-17 fix5 run
                    # ended 199 of 199 steps); 211 before the thugs' bodies were looted; 247 while that was five
                    # searches by name (up to v0.0.79-dev2); since then three rounds over the three bodies, each
                    # search in an if of its own, the still and the checks of what is carried; 291 before the gear
                    # was sold in this rung (stages saleroad, thugsale and shopback)
HULEEYA_REF = 217856
CLUB_DOOR = 217865     # the Black Shalk Cornerclub's door to the Foreign Quarter Lower Waistworks
SHOP_DOOR = 216250     # the Lower Waistworks' door to Jobasha's Rare Books
MIUN_REF = 218883      # Miun-Gei in his shop in the Lower Waistworks, who buys the thugs' gear
PLACES[MIUN_REF] = ('person', 'miun_gei', 'vqi017', None, None, '12 -57 -26', None)
ROOMS['vqi017'] = 'Vivec, Miun-Gei: Enchanter'
THUGS = {217852: 'urven davor', 217853: 'ethys savil', 217854: 'favel gobor'}
# their bodies' things (their NPC_ inventories, Morrowind.esm; no gold), what dbg npcloot finds on them
THUG_GEAR = {217852: {'steel shortsword': 1, 'netch_leather_boiled_cuirass': 1, 'netch_leather_greaves': 1,
                      'netch_leather_boots': 1, 'cloth bracer left': 1, 'cloth bracer right': 1,
                      'steel throwing knife': 20},
             217853: {'steel tanto': 1, 'common_shirt_02_h': 1, 'common_shoes_02': 1, 'common_pants_02': 1,
                      'steel throwing star': 20},
             217854: {'steel dagger': 1, 'netch_leather_cuirass': 1, 'netch_leather_boots': 1,
                      'common_shirt_02_hh': 1, 'common_pants_02': 1}}
# what rung 10's sale (stage thugsale) counts on of it: all but the thrown weapons, of which the fight may have spent
# some
THUG_LOOT = {}
for _gear in THUG_GEAR.values():
    for _item, _n in _gear.items():
        if not _item.startswith('steel throwing'):
            THUG_LOOT[_item] = THUG_LOOT.get(_item, 0) + _n
# the walked roads' doors (DBG-PATHFIND-73): reference -> (the map it is used in, the map behind it, that place's words)
ROAD_DOORS = {216689: ('vpi011', 'vpi008', 'Interior, cell "Vivec, Hall of Wisdom"'),
              482647: ('vpi008', 'vivec_city', 'Exterior, cell 4,-12 (Ascadian Isles Region)'),
              186512: ('vivec_city', 'vqi007', 'Interior, cell "Vivec, Foreign Quarter Lower Waistworks"'),
              216242: ('vqi007', 'vqi005', 'Interior, cell "Vivec, Black Shalk Cornerclub"'),
              218155: ('vqi016', 'vqi007', 'Interior, cell "Vivec, Foreign Quarter Lower Waistworks"'),
              281812: ('vqi007', 'vqi017', 'Interior, cell "Vivec, Miun-Gei: Enchanter"'),
              218895: ('vqi017', 'vqi007', 'Interior, cell "Vivec, Foreign Quarter Lower Waistworks"'),
              216218: ('vqi007', 'vivec_city', 'Exterior, cell 3,-10 (Ascadian Isles Region)'),
              137082: ('vivec_city', 'voi024', 'Interior, cell "Vivec, St. Olms Waistworks"'),
              216482: ('voi024', 'voi008', 'Interior, cell "Vivec, St. Olms Canalworks"'),
              424452: ('voi008', 'voi016', 'Interior, cell "Vivec, St. Olms Underworks"'),
              424780: ('voi016', 'voi008', 'Interior, cell "Vivec, St. Olms Canalworks"'),
              203509: ('voi008', 'voi024', 'Interior, cell "Vivec, St. Olms Waistworks"')}


def road_door(game, text, flown=()):
    """The lines of `dbg interact ref R auto path` for a door R of ROAD_DOORS, else None: walked when the player is in
    the door's map and R is not in FLOWN, else the teleport fallback; the player is then in the map behind it."""
    m = re.match(r'^dbg interact ref (\d+) auto path$', text)
    if not m or int(m.group(1)) not in ROAD_DOORS:
        return None
    ref = int(m.group(1))
    here, there, words = ROAD_DOORS[ref]
    was = game['map']
    walked = was == here and ref not in flown
    how, route = ('waypoint-assisted', 'grid, 9 of 9 points walked, 0 seams, 0 side steps, 0 times round') \
        if walked else ('teleport-assisted', 'teleport fallback (the walk could not go on)')
    game['map'] = there
    return ['interact: start: door door, reference %d, base game, map %s (%s) at 0 0 0; by auto, over the path grid'
            % (ref, here, 'Exterior' if here == 'vivec_city' else 'Interior'),
            'interact: done: door used: door (reference %d); at map %s, %s, local unknown, facing E; %s; route %s'
            % (ref, there, words, how, route)]


class HuleeyaRun(MadeRun):
    """MadeRun from the Library of Vivec to Huleeya (Morrowind.esm, HuleeyaFollow): her three topics, the travel
    answer (Journal 18, the thugs' StartCombat), the thugs fought (FOUGHT: the references dbg fightallhostiles engages;
    DEAD: the ones read dead after it, each killed by the player but OTHERS: by another hand, quest_ladder_data.died),
    the two doors, and at Jobasha's her script (FOLLOWS: she came through the door,
    so her script sets 20 there; GREETS: its ForceGreeting opens the window). WALK: the kind of the walks' goto runs.
    UNDER: {a body: the body that lies on it}: the use key's focus finds the upper one only, until it is disposed of.
    FLOWN: the road's doors (references) whose walk the engine could not go on, so auto took the teleport there."""

    TOPICS = {"link:friend's_bookstore": ("friend's bookstore", 7101, 1, 'Huleeya asked me to travel with him.'),
              'link:troublesome_fools': ('troublesome fools', 7102, 2, 'Racist thugs are bothering Huleeya.'),
              'link:travel_together': ('travel together', 7103, None, None),
              'choice:1': ('travel together', 7104, 18, 'Huleeya will follow me to Jobasha\'s Rare Books.'),
              'link:nerevarine_cult': ('Nerevarine cult', 7105, 50, 'Huleeya told me of the Nerevarine cult.')}
    MAPS = {'library': 'vpi011', 'club': 'vqi005', 'works': 'vqi007', 'shop': 'vqi016'}
    CELLS = {'vqi005': 'Vivec, Black Shalk Cornerclub', 'vqi007': 'Vivec, Foreign Quarter Lower Waistworks',
             'vqi016': 'Vivec, Jobasha\'s Rare Books'}

    def __init__(self, follows=True, greets=True, fought=tuple(THUGS), dead=tuple(THUGS), walk='waypoint-assisted',
                 flown=(), shut=(), others=(), under=None, **kw):
        super().__init__(**kw)
        self.follows, self.greets, self.fought, self.dead, self.walk = follows, greets, fought, set(), walk
        self.under, self.gone = dict(under or {}), set()    # GONE: the bodies disposed of
        self.flown = set(flown)
        self.will_die, self.others = set(dead), set(others)
        self.shut = set(shut)    # bodies (references) whose container does not open for dbg npcloot
        self.bodies = {r: dict(gear) for r, gear in THUG_GEAR.items()}

    def loot(self, ref, items):
        """dbg npcloot REF [ITEM...] [dispose] on a thug's body (engine/aga/src/aw_fight.c: its first line, the body
        opened, each named stack taken, what the body keeps, the result line, the last line at map): a body not dead or
        not opened fails; a named thing not on it ends with "an item is not on the body". DISPOSE: then the window's own
        Dispose of Corpse, which takes all that is left and removes the body (its last line names no body's place); a
        body gone is refused. A body that lies under another (UNDER) is never reached: the search ends after its tries,
        as in play (v0.0.79-dev2: Favel Gobor under Urven Davor)."""
        name, g = THUGS[ref].title(), self.game
        dispose, items = items[-1:] == ['dispose'], [x for x in items if x != 'dispose']
        if ref in self.gone:
            return ['dbg npcloot: REFUSED: reference %d is not here' % ref]
        first = 'dbg npcloot: %s (reference %d, %s), 40 units away; the limit 60 s' % (name, ref, THUGS[ref])
        at = 'dbg npcloot: at map vqi005, Interior, cell "Vivec, Black Shalk Cornerclub", local 120 -40 -12, facing E ' \
             '090 P:30; %s at 150 -40 -28' % name
        if ref not in self.dead:
            return [first, 'dbg npcloot: FAILED: %s (reference %d) here but not dead' % (name, ref), at]
        over = self.under.get(ref)
        if over is not None and over not in self.gone:
            return [first, 'dbg npcloot: %s (reference %d): no aim on the body: in the use key\'s reach the walk round '
                    'used its tries and the use key\'s focus stayed on another person or creature: %s (entity 9, '
                    'reference %d, %s; a body)' % (name, ref, THUGS[over].title(), over, THUGS[over]),
                    'dbg npcloot: FAILED: %s (reference %d) the use key\'s focus never came onto its body (the reason '
                    'line above) after 13.1 s: 0 swings, 0 hits, 0 misses, 0 health dealt, 0 taken, 0 blocked, 0 '
                    'heals; normal play' % (name, ref), at]
        if ref in self.shut:
            return [first, 'dbg npcloot: FAILED: %s (reference %d) its body did not open after 10.0 s: 0 swings, 0 '
                    'hits, 0 misses, 0 health dealt, 0 taken, 0 blocked, 0 heals; normal play' % (name, ref), at]
        body = self.bodies[ref]
        out = [first, 'dbg npcloot: %s\'s body is open: %d items (%d kinds)' % (name, sum(body.values()), len(body))]
        taken, missing = [], 0

        def take(item):
            n = body.pop(item)
            out.append('Event: Item added (id: %s, count %d, now %d)' % (item, n, g['items'].get(item, 0) + n))
            taken.append(n)

        for item in items:
            if item not in body:
                out.append('dbg npcloot: %s is not on %s\'s body' % (item, name))
                missing += 1
                continue
            take(item)
        if dispose:
            out.append('dbg npcloot: %s\'s body: Dispose of Corpse, %d items on it' % (name, sum(body.values())))
            for item in list(body):
                take(item)
            self.gone.add(ref)
        elif body:
            out.append('dbg npcloot: %s\'s body keeps %d items' % (name, sum(body.values())))
        counts = '0 swings, 0 hits, 0 misses, 0 health dealt, 0 taken, 0 blocked, 0 heals; looted %d item%s (%d kind%s)' \
                 % (sum(taken), '' if sum(taken) == 1 else 's', len(taken), '' if len(taken) == 1 else 's')
        if dispose:
            return out + ['dbg npcloot: OK: %s (reference %d) looted and its body disposed of after 4.4 s: %s; normal '
                          'play' % (name, ref, counts), at.split(';')[0]]
        if missing:
            return out + ['dbg npcloot: FAILED: %s (reference %d) an item is not on the body after 6.2 s: %s; normal '
                          'play' % (name, ref, counts), at]
        return out + ['dbg npcloot: OK: %s (reference %d) looted after 6.2 s: %s; normal play' % (name, ref, counts), at]

    @staticmethod
    def journal(index, text):
        return ['Event: Journal notice (text: Your journal has been updated., shown)',
                'Event: Journal updated (id: A1_7HuleeyaInformant, index %d)' % index,
                'Event: Journal entry (id: A1_7HuleeyaInformant, index %d, text: %s)' % (index, text)]

    def at(self, m):
        return 'at map %s, Interior, cell "%s", local unknown, facing E' % (m, self.CELLS[m])

    def command(self, text, n):
        g = self.game
        if text == 'dbg levelup':
            return ['Level 3, level progress 5/10']
        if text == 'player->getitemcount gold_001':
            return ['getitemcount gold_001 -> %d' % g['items'].get('gold_001', 0)]
        door = road_door(g, text, self.flown)
        if door:
            return door
        m = re.match(r'^dbg npcloot (\d+) (.+)$', text)
        if m and int(m.group(1)) in THUGS:
            return self.loot(int(m.group(1)), shlex.split(m.group(2)))
        if text == 'dbg goto ref %d auto path' % HULEEYA_REF:
            walked = g['map'] == self.MAPS['club']
            g['map'] = self.MAPS['club']
            return ['goto: start: person huleeya, reference %d, base game, map vqi005 (Interior) at 172 -86 -12; '
                    'by auto, over the path grid' % HULEEYA_REF,
                    'goto: done: reached: huleeya faced, 40 from the eye (use reach 48); %s; %s' % (
                        self.at(g['map']), 'waypoint-assisted; route grid, 5 of 5 points walked, 0 seams, 0 side '
                        'steps, 0 times round' if walked else 'teleport-assisted; route teleport fallback (the '
                        'target is in map vqi005)')]
        if text == 'dbg interact ref %d auto path' % HULEEYA_REF:
            g['screen'], g['speaker'] = 'dialogue', 'Huleeya'
            return ['interact: start: person huleeya, reference %d, base game, map vqi005 (Interior) at 172 -86 '
                    '-12; by auto, over the path grid' % HULEEYA_REF,
                    'interact: done: dialogue opened: huleeya (with Huleeya, reference %d, disposition 40, was 40); %s; '
                    'full gameplay; route straight' % (HULEEYA_REF, self.at(g['map']))]
        m = re.match(r'^dbg (goto|interact) ref (\d+) walk path$', text)
        if m and int(m.group(2)) in (CLUB_DOOR, SHOP_DOOR):
            verb, ref = m.group(1), int(m.group(2))
            route = 'grid, 9 of 9 points walked, 0 seams, 0 side steps, 0 times round'
            start = '%s: start: door door, reference %d, base game, map %s (Interior) at 0 0 0; by walk, over the ' \
                    'path grid' % (verb, ref, g['map'])
            if verb == 'goto':
                return [start, 'goto: done: reached: door faced, 40 from the eye (use reach 48); %s; %s; route %s' % (
                    self.at(g['map']), self.walk, route)]
            g['map'] = self.MAPS['works'] if ref == CLUB_DOOR else self.MAPS['shop']
            out = [start, 'interact: done: door used: door (reference %d); %s; %s; route %s' % (
                ref, self.at(g['map']), self.walk, route)]
            if ref == SHOP_DOOR and self.follows and g['journal'].get('A1_7HuleeyaInformant', 0) < 20:
                # HuleeyaFollow, run in the shop: Journal 20, ForceGreeting; its follow is done after that
                out += self.journal(20, 'Huleeya has followed me to Jobasha\'s Rare Books.')
                if self.greets:
                    g['screen'], g['speaker'] = 'dialogue', 'Huleeya'
            return out
        if text.startswith('dbg autodialogue guided '):
            word = text.split(' ', 3)[3]
            if g['screen'] != 'dialogue':
                return ['Autodialogue: REFUSED: no conversation open (talk to someone first, or give id and the '
                        'speaker)']
            out = ['Autodialogue: guided, 1 step: %s' % ql.step_id(word),
                   'Autodialogue: conversation open (Huleeya), generation 1']
            if word == 'goodbye':
                g['screen'] = 'game'
                return out + ['Autodialogue step 1/1 button:goodbye: OK: the conversation closed',
                              'Autodialogue: done: OK (1 step, Huleeya)']
            topic, entry, index, note = self.TOPICS[word]
            out += ['Autodialogue step 1/1 %s: OK: topic "%s", INFO entry %d, generation 2' % (
                ql.step_id(word), topic, entry), 'Autodialogue: done: OK (1 step, Huleeya)']
            if index is not None:
                out += self.journal(index, note)
            if word == 'choice:1':     # the thugs' ModFight 40 and StartCombat Player
                g['hostile'] = True
            if word == 'link:nerevarine_cult':
                out.append('Event: Item added (id: bk_a1_7_huleeyainformant, count 1, now 1)')
            return out
        if text == 'dbg fightallhostiles once':
            g['hostile'] = False
            now = sorted(self.will_die - self.dead)
            self.dead |= self.will_die
            out = ['dbg fightallhostiles: enemy %d: %s (reference %d, npc), 120 units away' % (i, THUGS[r], r)
                   for i, r in enumerate(self.fought, 1)]
            for r in now:
                out += died(THUGS[r], r, 'other' if r in self.others else 'player')
            return out + ['dbg fightallhostiles: OK: all enemies down after 31.0 s: %d enemies, %d killed, 0 failed: 21 '
                          'swings, 14 hits, 7 misses, 160 health dealt, 22 taken, 3 blocked, 0 heals; once'
                          % (len(self.fought), len(self.fought))]
        return super().command(text, n)

    def condition(self, cond, out):
        c = re.sub(r' timeout [0-9.]+$', '', cond)
        if c.startswith('dead '):
            who = c[5:].strip('"')
            ok = any(THUGS[r] == who for r in self.dead)
            return ok, '%s: %s' % (who, 'dead (dead count 1)' if ok else 'alive (dead count 0)')
        return super().condition(cond, out)


# rung 10 as the model plays it: the thugs fought, their gear sold to Miun-Gei (stage thugsale)
HULEEYA_PASS = ('QUEST RESULT PASS: evidence steps 0 to 9 held; the road 11 legs, 11 without a teleport; fights played: '
                'thugs (3 of 3 foes fought); sales played: %s' % ', '.join(
                    "thugsale (%d %s to Miun-Gei for %d gold)" % (n, item, sum(each))
                    for item, n, each in stage_sales(HULEEYA, 'thugsale')))


DREAM = 'quests/main/dream_three_from_mehra_milo'
DREAM_STEPS = 149        # tools/macro_library.py expands it to that many steps (each until's body once); five
                         # seg_door_leg calls with the scene's sleep and load in each try
UNDERWORKS_REF = 294918  # Addhiranirr, the St. Olms Underworks (map voi016)


class DreamRun(LevelRun):
    """LevelRun from the save mehra_milo with the main quest's global script Sleepers as
    tests/macros/quests/main/seg_dream_rest.awdbg tells it (Morrowind.esm): dbg rest 8 is refused in the Library of
    Vivec (the window offers only Wait there); elsewhere, in a room of Vivec with A1_10_MehraMilo at 50 or more and
    A1_Dreams below 10, the rest is woken with the third dream (Journal A1_Dreams 10, WakeUpPC, a box with one button,
    Ok), else every hour passes asleep. SLEEPERS False: the script never wakes the sleeper; AGAIN: a box and a WakeUpPC
    on the second rest too (a dream that comes twice); ASSASSIN: the rests, by number, in which Tribunal's dbAttackScript
    places an assassin who attacks (its notice has no buttons); EXTRA: one more WakeUpPC in every rest, from a
    script with no box. FLOWN: the doors (references) whose walk the engine could not go on, so auto took the
    teleport there."""

    VIVEC = ('vpi011', 'voi016')
    NO_SLEEP = ('vpi011',)

    def __init__(self, sleepers=True, again=False, assassin=(), extra=0, flown=(), **kw):
        super().__init__(**kw)
        self.sleepers, self.again, self.assassin, self.extra, self.rests = sleepers, again, set(assassin), extra, 0
        self.flown = set(flown)
        self.game.update(level=3, progress=4)

    def command(self, text, n):
        g = self.game
        door = road_door(g, text, self.flown)
        if door:
            return door
        if text == 'dbg goto ref %d auto path' % UNDERWORKS_REF:
            walked = g['map'] == 'voi016'
            g['map'] = 'voi016'
            return ['goto: start: person addhiranirr, reference %d, base game, map voi016 (Interior) at 0 0 0; by auto, '
                    'over the path grid' % UNDERWORKS_REF,
                    'goto: done: reached: addhiranirr faced, 40 from the eye (use reach 48); at map voi016, Interior, '
                    'cell "Vivec, St. Olms Underworks", local unknown, facing E; %s' % (
                        'waypoint-assisted; route grid, 7 of 7 points walked, 0 seams, 0 side steps, 0 times round'
                        if walked else 'teleport-assisted; route teleport fallback (the target is in map voi016)')]
        if text == 'dbg rest 8':
            if g['map'] in self.NO_SLEEP:
                return ['dbg rest: REFUSED: you may not rest here (the window offers only Wait here: dbg wait waits)']
            self.rests += 1
            j = g['journal']
            dream = self.sleepers and g['map'] in self.VIVEC and j.get('A1_10_MehraMilo', 0) >= 50 and \
                j.get('A1_Dreams', 0) < 10
            box = dream or (self.again and self.rests == 2)
            killer = self.rests in self.assassin
            out = ['dbg rest 8: resting 8 hours from 12 Last Seed 427, 22:00; before: health 80/80, magicka 40/40, '
                   'fatigue 120/200']
            if dream:
                out += ['Event: Journal notice (text: Your journal has been updated., shown)',
                        'Event: Journal updated (id: A1_Dreams, index 10)',
                        'Event: Journal entry (id: A1_Dreams, index 10, text: A dream woke me in the night.)']
            if box:
                g['screen'] = 'messagebox'
            if killer:
                g['hostile'] = True
            woke = box or killer or self.extra
            frames = 1 if woke else 240
            return out + ['dbg rest: after: health 80/80, magicka 40/40, fatigue 160/200; %s; now 12 Last Seed 427, '
                          '%s; %d frame%s, %d of them asleep (GetPCSleep 1)' % (
                              "woken after 1 of 8 hours (a script's WakeUpPC, or the window closed)" if woke else
                              '8 of 8 hours passed', '23:00' if woke else '6:00', frames, '' if woke else 's', frames),
                          'sleep scripts: WakeUpPC %d, placements %d during the hours' % (
                              box + killer + self.extra, killer),
                          'sleep scripts: dbAttackScript rolled %s of 0..99 (1 draw), chance 20 (20 for level band 1, '
                          'less 0 for earlier attacks): %s' % (('10', 'at or under it: the assassin comes') if killer
                                                               else ('53', 'over it: no assassin this sleep')),
                          "dbg rest: OK (kind: full gameplay: the rest window's own code, its clicks skipped)"]
        return super().command(text, n)


ADDHIRANIRR = 'quests/main/from_huleeya_to_addhiranirr'
ADDHIRANIRR_STEPS = 304 # tools/macro_library.py expands it to that many steps (each until's body once); nine
                        # seg_door_leg calls with the scene's sleep and load in each try; 250 up to v0.0.74,
                        # without the book bought at its start and kept
CAT_REF = 294918         # Addhiranirr, the St. Olms Underworks
DUVIANUS_REF = 294922    # Duvianus Platorius of the Census and Excise Office, the St. Olms Waistworks


class AddhiranirrRun(MadeRun):
    """MadeRun from Jobasha's Rare Books to Addhiranirr (Morrowind.esm, A1_6_AddhiranirrInformant): her topic on
    Duvianus (12), his topic and the lie (15), her greeting's thanks once the index is 15 (30: THANKS, as the window
    opens, between the use's start and done lines), and the Sixth House cult (45). The journal texts are the model's
    own short lines, not the game's. FLOWN: the roads' doors (references) whose walk the engine could not go on,
    so auto took the teleport there."""

    TOPICS = {'link:census_and_excise_agent': ('Census and Excise agent', 6101, 12, 'Addhiranirr wants him gone.'),
              'topic:addhiranirr': ('Addhiranirr', 6102, None, None),
              'choice:1': ('Addhiranirr', 6103, 15, 'I said Addhiranirr took a gondola.'),
              'link:sixth_house_cult': ('Sixth House cult', 6104, 45, 'Addhiranirr told me of the smugglers.')}
    WHO = {CAT_REF: ('addhiranirr', 'Addhiranirr', 'voi016', 'Vivec, St. Olms Underworks'),
           DUVIANUS_REF: ('duvianus platorius', 'Duvianus Platorius', 'voi024', 'Vivec, St. Olms Waistworks')}

    def __init__(self, thanks=True, flown=(), **kw):
        super().__init__(**kw)
        self.thanks = thanks
        self.flown = set(flown)

    @staticmethod
    def journal(index, text):
        return ['Event: Journal notice (text: Your journal has been updated., shown)',
                'Event: Journal updated (id: A1_6_AddhiranirrInformant, index %d)' % index,
                'Event: Journal entry (id: A1_6_AddhiranirrInformant, index %d, text: %s)' % (index, text)]

    def command(self, text, n):
        g = self.game
        if text == 'dbg levelup':
            return ['Level 3, level progress 6/10']
        door = road_door(g, text, self.flown)
        if door:
            return door
        m = re.match(r'^dbg (goto|interact) ref (\d+) auto path$', text)
        if m and int(m.group(2)) in self.WHO:
            verb, ref = m.group(1), int(m.group(2))
            oid, name, mp, cell = self.WHO[ref]
            start = '%s: start: person %s, reference %d, base game, map %s (Interior) at 10 20 -30; by auto, over the ' \
                    'path grid' % (verb, oid, ref, mp)
            at = 'at map %s, Interior, cell "%s", local unknown, facing E' % (mp, cell)
            if verb == 'goto':
                teleport = g['map'] != mp
                g['map'] = mp
                return [start, 'goto: done: reached: %s faced, 40 from the eye (use reach 48); %s; %s; route %s' % (
                    oid, at, 'teleport-assisted' if teleport else 'waypoint-assisted',
                    'teleport fallback (the target is in map %s)' % mp if teleport else 'straight')]
            said = []
            stage = g['journal'].get('A1_6_AddhiranirrInformant', 0)
            if ref == CAT_REF and 15 <= stage < 30 and self.thanks:   # INFO 231077081982824335 as the window opens
                said = self.journal(30, 'Addhiranirr was pleased.')
            g['screen'], g['speaker'] = 'dialogue', name
            return [start] + said + ['interact: done: dialogue opened: %s (with %s, reference %d, disposition 50, was '
                                     '50); %s; full gameplay; route straight' % (oid, name, ref, at)]
        if text.startswith('dbg autodialogue guided '):
            word = text.split(' ', 3)[3]
            if g['screen'] != 'dialogue':
                return ['Autodialogue: REFUSED: no conversation open (talk to someone first, or give id and the '
                        'speaker)']
            out = ['Autodialogue: guided, 1 step: %s' % ql.step_id(word),
                   'Autodialogue: conversation open (%s), generation 1' % g['speaker']]
            if word == 'goodbye':
                g['screen'] = 'game'
                return out + ['Autodialogue step 1/1 button:goodbye: OK: the conversation closed',
                              'Autodialogue: done: OK (1 step, %s)' % g['speaker']]
            topic, entry, index, note = self.TOPICS[word]
            out += ['Autodialogue step 1/1 %s: OK: topic "%s", INFO entry %d, generation 2' % (
                ql.step_id(word), topic, entry), 'Autodialogue: done: OK (1 step, %s)' % g['speaker']]
            return out + (self.journal(index, note) if index is not None else [])
        return super().command(text, n)


REPORT = 'quests/main/from_addhiranirr_to_caius_report'
REPORT_STEPS = 267 # tools/macro_library.py expands it to that many steps (each until's body once); 87 up to
                   # v0.0.74, its one teleported leg from Vivec; 172 with the book given here; 169 before the walk to
                   # the caravaner had its road points
# the waypoint run from addhiranirr: the report under orders (the promotion), goodbye
REPORT_TALKS = (
    ('orders', 4310, [
        'Event: Item added (id: gold_001, count 200, now 487)',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_V_VivecInformants, index 50)',
        'Event: Journal entry (id: A1_V_VivecInformants, index 50, text: The Spymaster took my report.)',
        'Event: Faction rank changed (id: Blades, rank 2, was 1)']),
    (None, -1, []),
)


class ReportRun(StriderRun):
    """StriderRun from the St. Olms Underworks to Caius's house: the book given, the way up and out to Vivec's silt
    strider walked, the ride to Balmora, the way to Caius walked, orders (A1_V 50)."""

    def command(self, text, n):
        if text == 'dbg levelup':
            return ['Level 3, level progress 6/10']
        return super().command(text, n)


TRUTH_NEEDS = ('a purchase in a bookseller\'s barter window played by a script '
               '(DBG-BARTER-BUY-BY-SCRIPT-75)')
# the way back played and the book carried from rung 11, where it is bought (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75; up to
# v0.0.74 it was given here, the rung INTERVENED)
REPORT_PASS = ('QUEST RESULT PASS: evidence steps 0 to 9 held; the road 6 legs, 6 without a teleport; services used: striderback '
               '(Travel to Balmora, %d gold)' % stage_fare(REPORT, 'striderback'))


ZAINSUBANI = 'quests/main/from_caius_report_to_zainsubani'
ZAINSUBANI_STEPS = 279 # tools/macro_library.py expands it to that many steps (each until's body once); 130 up to
                       # v0.0.74, its one teleported leg from Balmora; 198 with the book given, no bookshop
HASSOUR_REF = 294909   # Hassour Zainsubani, the Ald Skar Inn
PLACES[HASSOUR_REF] = ('person', 'hassour zainsubani', 'ri62eedf6bdd', None, None, '188 -376 -57', None)
ROOMS['ri62eedf6bdd'] = 'Ald-ruhn, Ald Skar Inn'
TITLES['A1_11_ZainsubaniInformant'] = 'Zainsubani Informant'


def a1_11(index, text):
    return ['Event: Journal notice (text: Your journal has been updated., shown)',
            'Event: Journal updated (id: A1_11_ZainsubaniInformant, index %d)' % index,
            'Event: Journal entry (id: A1_11_ZainsubaniInformant, index %d, text: %s)' % (index, text)]


# the waypoint run from caius_report: Caius's orders, goodbye; business, the gift customs, thoughtful gift (Goodbye),
# goodbye; business, the gift, his notes, goodbye
ZAINSUBANI_TALKS = (
    ('orders', 4501, ['Event: Item added (id: gold_001, count 100, now 587)'] + a1_11(1, 'Caius sent me to Ald\'ruhn.')),
    (None, -1, []),
    ('business', 4510, []),
    ('business', 4511, []),
    ('thoughtful gift', 4512, a1_11(20, 'He loves poetry.')),
    (None, -1, []),
    ('business', 4520, []),
    ('thoughtful gift', 4513, ['Event: Item removed (id: bk_words_of_the_wind, count 1, now 0)'] +
     a1_11(32, 'I gave him Words of the Wind.')),
    ('Ashlanders', 4514, ['Event: Item added (id: bk_a1_11_zainsubaninotes, count 1, now 1)'] +
     a1_11(50, 'He gave me his notes.')),
    (None, -1, []),
)


class ZainsubaniRun(StriderRun):
    """StriderRun from Caius's house to the Ald Skar Inn: orders (A1_11 1), Balmora's silt strider to Ald-ruhn, the
    inn walked to, Hassour's customs (20), the gift (32), his notes (50)."""

    def command(self, text, n):
        if text == 'dbg levelup':
            return ['Level 3, level progress 6/10']
        return super().command(text, n)


URSHILAKU = 'quests/main/from_zainsubani_to_urshilaku_orders'
URSHILAKU_STEPS = 168  # tools/macro_library.py expands it to that many steps (each until's body once); 84 up to
                       # v0.0.74, its one teleported leg from Ald-ruhn
TITLES['A2_1_MeetSulMatuul'] = 'Meet Sul-Matuul'
# the waypoint run from zainsubani: orders and its three Continue choices, goodbye
URSHILAKU_TALKS = (
    ('orders', 4601, []),
    ('orders', 4602, []),
    ('orders', 4603, []),
    ('orders', 4604, [
        'Event: Faction rank changed (id: Blades, rank 3, was 2)',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A2_1_MeetSulMatuul, index 1)',
        'Event: Journal entry (id: A2_1_MeetSulMatuul, index 1, text: Caius sent me to the Urshilaku camp.)',
        'Event: Item added (id: gold_001, count 200, now 787)',
        'Event: Item added (id: bk_a1_1_packagedecoded, count 1, now 1)']),
    (None, -1, []),
)


RITE = 'quests/main/from_urshilaku_orders_to_bonebiter_orders'
RITE_STEPS = 542       # tools/macro_library.py expands it to that many steps (each until's body once); 148 up to
                       # v0.0.74, its one teleported leg from Balmora; 350 before Ra'Virr's two legs and his sale;
                       # 568 while the thugs' gear of rung 10 was sold here (13 things, two steps each)
ZABAMUND_REF, SUL_MATUUL_REF = 130268, 146607
PLACES[ZABAMUND_REF] = ('person', 'zabamund', 'ri46df5625c0', None, None, '11 150 -58', None)
PLACES[SUL_MATUUL_REF] = ('person', 'sul-matuul', 'ridb50846d67', None, None, '12 112 -48', None)
# the Urshilaku camp's yurt doors (Morrowind.esm): the doors out, inside a yurt (-> where they set the player down in
# the camp's exterior cell -4,18), and the doors in, in the camp (-> the yurt behind them); the camp's map as the release
# build's world manifest names it
CAMP_MAP = 'vf0747'
CAMP_EXITS = {130229: '-27541 149584 788', 130270: '-27305 149540 791', 130027: '-27096 151333 794'}
CAMP_EXIT_IDS = {130027: 'in_ashl_door_01'}   # the others in_ashl_door_02
CAMP_DOORS = {124311: ('ex_ashl_door_02', '-27202 149237 795', 'ridb50846d67'),
              129902: ('ex_ashl_door_01', '-26992 151768 834', 'rieaf921f000'),
              # Zabamund's yurt's door, the end of the run east from Khuul (rung 15 since v0.0.75)
              124319: ('ex_ashl_door_02', '-27740 149349 796', 'ri46df5625c0')}
# the doors' own places in the camp's map (Morrowind.esm, the global above quartered less vf0747's origin -7168 37888 0:
# MapOriginTests)
CAMP_DOOR_LOCAL = {124311: '368 -579 199', 129902: '420 54 209', 124319: '233 -551 199'}
for _ref, (_oid, _at, _behind) in CAMP_DOORS.items():
    PLACES[_ref] = ('door', _oid, CAMP_MAP, '-4,18', 'Ashlands Region', CAMP_DOOR_LOCAL[_ref], _at)


class CampRun(ZainsubaniRun):
    """ZainsubaniRun through the Urshilaku camp's yurt doors: a yurt's door out (dbg interact ... auto path) sets the
    player down in the camp's exterior cell, its arrival line naming it; the walk across the camp to a yurt's door (dbg
    goto ... walk path) reaches it (dbg goto status then says nothing runs), and its use loads the yurt behind it; the
    doors in FLOWN by the teleport fallback; CAMP the camp's map as the game spells it."""

    def __init__(self, flown=(), camp=CAMP_MAP, **kw):
        super().__init__(**kw)
        self.flown, self.camp = set(flown), camp

    def how(self, ref):
        return 'teleport-assisted; route teleport fallback (the walk stopped 30 from it, in the way: the map (a wall or ' \
               'a fixed shape))' if ref in self.flown else \
            'full gameplay; route grid, 3 of 3 points walked, 0 seams, 0 side steps, 0 times round'

    def command(self, text, n):
        g = self.game
        if text == 'dbg goto status':
            return ['goto: nothing runs']
        m = re.match(r'^dbg interact ref (\d+) auto path$', text)
        if m and int(m.group(1)) in CAMP_EXITS:
            ref = int(m.group(1))
            at = CAMP_EXITS[ref]
            g['map'] = self.camp
            oid = CAMP_EXIT_IDS.get(ref, 'in_ashl_door_02')
            return ['interact: start: door %s, reference %d, base; by auto, over the path grid' % (oid, ref),
                    'interact: done: door used: %s (reference %d); at map %s, Exterior, cell -4,18 (Ashlands '
                    'Region), local %s, global %s, facing N 000 P:10; %s' % (oid, ref, self.camp, at, at,
                                                                            self.how(ref))]
        if m and int(m.group(1)) in CAMP_DOORS:
            ref = int(m.group(1))
            oid, at, behind = CAMP_DOORS[ref]
            g['map'] = behind
            return ['interact: start: door %s, reference %d, base; by auto, over the path grid' % (oid, ref),
                    'interact: done: door used: %s (reference %d); at map %s, Interior, cell "%s", local 0 0 0, facing '
                    'S; %s' % (oid, ref, behind, ROOMS[behind], self.how(ref))]
        return super().command(text, n)
ROOMS['ri46df5625c0'] = "Urshilaku Camp, Zabamund's Yurt"
ROOMS['ridb50846d67'] = "Urshilaku Camp, Ashkhan's Yurt"


def a2_1(index, text):
    return ['Event: Journal notice (text: Your journal has been updated., shown)',
            'Event: Journal updated (id: A2_1_MeetSulMatuul, index %d)' % index,
            'Event: Journal entry (id: A2_1_MeetSulMatuul, index %d, text: %s)' % (index, text)]


# the waypoint run from urshilaku_orders: Zabamund's Nerevarine prophecies and the tribute's choice, goodbye; Sul-Matuul's
# Nerevarine prophecies and initiation rite (links), the burial caverns (link), goodbye
RITE_TALKS = (
    ('Nerevarine prophecies', 4701, []),
    ('Nerevarine prophecies', 4702, ['Event: Item removed (id: gold_001, count 200, now 787)'] +
     a2_1(35, 'Zabamund took the tribute.')),
    (None, -1, []),
    ('Nerevarine prophecies', 4710, ['Event: Topic added (id: initiation rite)']),
    ('initiation rite', 4711, ['Event: Topic added (id: Urshilaku burial caverns)'] +
     a2_1(40, 'Sul-Matuul sent me for the Bonebiter Bow.')),
    ('Urshilaku burial caverns', 4712, a2_1(42, 'The caverns lie south-southeast of the camp.')),
    (None, -1, []),
)


# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: rung 15 played from Caius's house to Sul-Matuul, no stage held by an intervention
# since slice 4: the iron battle axe and two scrolls sold to Ra'Virr on the way (stage gearsale, the two traderoad
# legs to his door and the two portroad legs back; up to v0.0.79-dev2 the thugs' gear of rung 10 too)
RITE_PASS = ('QUEST RESULT PASS: evidence steps 0 to 9 held; the road 13 legs, 13 without a teleport; services used: strider '
             '(Travel to Ald-ruhn, %d gold), striderkhuul (Travel to Khuul, %d gold); purchases played: ajirabuy (1 '
             'p_restore_agility_s from Ajira for %d gold), sharnbuy (3 p_restore_agility_s from Sharn Gra-Muzgob for %d '
             'gold); sales played: %s' % (
                 stage_fare(RITE, 'strider'), stage_fare(RITE, 'striderkhuul'),
                 paid('ajira', 'p_restore_agility_s', 1, RITE), paid('sharn gra-muzgob', 'p_restore_agility_s', 3, RITE),
                 ', '.join("gearsale (%d %s to Ra'Virr for %d gold)" % (n, item, sum(each))
                           for item, n, each in stage_sales(RITE, 'gearsale'))))


BOW = 'quests/main/from_bonebiter_orders_to_bonebiter'
BOW_STEPS = 453        # tools/macro_library.py expands it to that many steps (each until's and if's body once); 109 up
                       # to v0.0.74, its one teleported leg into Juno Burial; 240 with the kit given; 287 before the run
                       # to the caverns had its road points
WRAITH_REF = 372238
PLACES[WRAITH_REF] = ('creature', 'wraith_sul_senipul', 'ri784f882d6d', None, None, '4351 7189 12492', None)
ROOMS['ri784f882d6d'] = 'Urshilaku, Juno Burial'


class BowRun(CampRun):
    """MadeRun from the Ashkhan's yurt into Juno Burial: the kit, the road, the wraith fought (FOUGHT: it is engaged by
    dbg fightallhostiles; DIES: read dead after it, killed by KILLER: died), its body searched (LOOTS: the bow taken)."""

    def __init__(self, fought=True, dies=True, loots=True, killer='player', **kw):
        super().__init__(**kw)
        self.fought, self.dies, self.loots, self.dead, self.killer = fought, dies, loots, False, killer

    def command(self, text, n):
        g = self.game
        if text == 'dbg ready weapon':   # the weapon in hand over the saves: rung 7's silver war axe when carried
            if g['items'].get('silver war axe', 0) < 1:
                return ['dbg ready: weapon: OK in 0.6 s (1 step): readied: weapon Iron Battle Axe (iron battle axe)']
            return ['dbg ready: weapon: OK in 0.6 s (1 step): readied: weapon Silver War Axe (silver war axe)']
        if text == 'aw_inventory use "p_restore_agility_s"':   # aw_alchemy.c command: the drink and its line
            now = g['items'].get('p_restore_agility_s', 0)
            if now < 1:
                return ['Diagnostic use refused: not carried.']
            g['items']['p_restore_agility_s'] = now - 1
            return ['DIAGNOSTIC use p_restore_agility_s: done.']
        if text.startswith('dbg goto ref %d ' % WRAITH_REF):
            out = super().command(text, n)
            g['hostile'] = True       # the wraith attacks on sight (Fight 90)
            return out
        if text.startswith('dbg fightallhostiles'):
            g['hostile'] = False
            self.dead = self.dies
            enemy = ['dbg fightallhostiles: enemy 1: Wraith of Sul-Senipul (reference %d, creature), 90 units away'
                     % WRAITH_REF] if self.fought else []
            return enemy + (died('wraith_sul_senipul', WRAITH_REF, self.killer) if self.dies else []) + [
                'dbg fightallhostiles: OK: all enemies down after 64.0 s: 1 enemy, 1 killed, 0 failed: 41 swings, 30 '
                'hits, 11 misses, 204 health dealt, 96 taken, 2 blocked, 2 heals; once']
        if text == 'dbg pos':
            return ['dbg pos: map ri784f882d6d, Interior, local 4300 7190 12490, facing E 090 P:0']
        if text == 'dbg consume p_restore_agility_s':   # aw_alchemy.c consume_command: its two lines
            now = g['items'].get('p_restore_agility_s', 0)
            g['items']['p_restore_agility_s'] = now - 1
            return ['dbg consume: drank Standard Restore Agility (p_restore_agility_s): carried %d -> %d; before: health '
                    '65/65, magicka 40/40, fatigue 180/180; after: health 65/65, magicka 40/40, fatigue 180/180'
                    % (now, now - 1),
                    'dbg consume: OK (kind: the consume shortcut: the inventory window\'s Use without the window)']
        if text == 'dbg npcloot %d bonebiter_bow_unique' % WRAITH_REF:
            # aw_fight.c: its first line (who, how far, the limit), then the search, its result line and the last,
            # at map (the run on v0.0.74, 2026-12-18)
            first = 'dbg npcloot: Wraith of Sul-Senipul (reference %d, wraith_sul_senipul), 33 units away; the limit ' \
                    '60 s' % WRAITH_REF
            at = 'dbg npcloot: at map ri784f882d6d, Interior, cell "Urshilaku, Juno Burial", local 1117 1791 3126, ' \
                 'global not known here, facing W 282 P:37; Wraith of Sul-Senipul at 1087 1797 3109'
            if not self.loots:
                return [first, 'dbg npcloot: FAILED: Wraith of Sul-Senipul (reference %d) its body did not open after '
                        '10.0 s: 0 swings, 0 hits, 0 misses, 0 health dealt, 0 taken, 0 blocked, 0 heals; normal play'
                        % WRAITH_REF, at]
            return [first, 'dbg npcloot: Wraith of Sul-Senipul\'s body is open: 2 items (2 kinds)',
                    'Event: Item added (id: bonebiter_bow_unique, count 1, now 1)',
                    'dbg npcloot: Wraith of Sul-Senipul\'s body keeps 1 items',
                    'dbg npcloot: OK: Wraith of Sul-Senipul (reference %d) looted after 6.2 s: 0 swings, 0 hits, 0 '
                    'misses, 0 health dealt, 0 taken, 0 blocked, 0 heals; looted 1 item (1 kind); normal play'
                    % WRAITH_REF, at]
        return super().command(text, n)

    def condition(self, cond, out):
        c = re.sub(r' timeout [0-9.]+$', '', cond)
        if c.startswith('dead '):
            return self.dead, '%s: %s' % (c[5:].strip('"'), 'dead (dead count 1)' if self.dead else
                                           'alive (dead count 0)')
        return super().condition(cond, out)


NIBANI = 'quests/main/from_bonebiter_to_nibani_test'
NIBANI_STEPS = 610     # tools/macro_library.py expands it to that many steps (each until's body once); 216 up to
                       # v0.0.74, its one teleported leg from Juno Burial; 362 before the run to the camp had its
                       # road points
NIBANI_REF = 130071
PLACES[NIBANI_REF] = ('person', 'nibani maesa', 'rieaf921f000', None, None, '92 242 -154', None)
ROOMS['rieaf921f000'] = "Urshilaku Camp, Wise Woman's Yurt"
FINISHED.add(('A2_1_MeetSulMatuul', 60))
# the waypoint run from bonebiter: Sul-Matuul's initiation rite (link), goodbye; Nibani Maesa's Nerevarine prophecies
# (link) and its Continue, her prophecies' parts one by one, the two recited with their Continue buttons, the lost
# prophecies, her test, goodbye
NIBANI_TALKS = (
    ('initiation rite', 4801, ['Event: Faction rank changed (id: Ashlanders, rank 0, was -1)'] +
     a2_1(45, 'Sul-Matuul named me Clanfriend.')),
    (None, -1, []),
    ('Nerevarine prophecies', 4810, []),
    ('Nerevarine prophecies', 4811, ['Event: Topic added (id: pass the test)']),
    ('aspect and uncertain parents', 4812, a2_1(51, 'My aspect fits the prophecies.')),
    ('the moon-and-star', 4813, a2_1(52, 'The Nerevarine should bear the moon-and-star.')),
    ('Sleepers', 4814, a2_1(53, 'The sleepers and the prophecies are connected.')),
    ('the Stranger', 4815, []),
    ('the Stranger', 4816, []),
    ('the Stranger', 4817, a2_1(54, 'Nibani Maesa recited the Stranger.')),
    ('the Seven Visions', 4820, []),
    ('the Seven Visions', 4821, []),
    ('the Seven Visions', 4822, []),
    ('the Seven Visions', 4823, []),
    ('the Seven Visions', 4824, []),
    ('the Seven Visions', 4825, a2_1(55, 'Nibani Maesa recited the Seven Visions.')),
    ('lost prophecies', 4826, a2_1(56, 'The Dissident Priests may have the lost prophecies.')),
    ('pass the test', 4827, a2_1(60, 'I may become the Nerevarine.') + [
        'Event: Item added (id: bk_a2_1_sevenvisions, count 1, now 1)',
        'Event: Item added (id: bk_a2_1_thestranger, count 1, now 1)']),
    (None, -1, []),
)


SIXTH = 'quests/main/from_nibani_test_to_sixth_house_orders'
SIXTH_STEPS = 282      # tools/macro_library.py expands it to that many steps (each until's body once); 141 up to
                       # v0.0.74, its one teleported leg from the camp
TITLES['A2_2_6thHouse'] = 'Sixth House Base'


def a2_2(index, text):
    return ['Event: Journal notice (text: Your journal has been updated., shown)',
            'Event: Journal updated (id: A2_2_6thHouse, index %d)' % index,
            'Event: Journal entry (id: A2_2_6thHouse, index %d, text: %s)' % (index, text)]


# the waypoint run from nibani_test: Caius's orders (link) answered willing but cautious, goodbye; orders again (link),
# still cautious, goodbye; orders a third time (link), ready for anything and its Continue, the Sixth House base
# (link), goodbye
SIXTH_TALKS = (
    ('orders', 4901, []),
    ('orders', 4902, ['Event: Item added (id: gold_001, count 400, now 1187)'] +
     a2_2(1, 'Caius gave me 400 gold to train with first.')),
    (None, -1, []),
    ('orders', 4903, []),
    ('orders', 4904, a2_2(2, 'Caius suggests more freelance work.')),
    (None, -1, []),
    ('orders', 4905, []),
    ('orders', 4906, []),
    ('orders', 4907, ['Event: Item added (id: gold_001, count 400, now 1587)'] +
     a2_2(5, 'Caius sent me to a Sixth House base near Gnaar Mok.')),
    ('Sixth House base', 4908, a2_2(7, 'Raesa Pullia at Fort Buckmoth has the details.')),
    (None, -1, []),
)


# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: rung 18 played from the wise woman's yurt to Caius, no stage held by an
# intervention (since v0.0.75)
SIXTH_PASS = ('QUEST RESULT PASS: evidence steps 0 to 9 held; the road 5 legs, 5 without a teleport; services used: striderald'
              ' (Travel to Ald-ruhn, %d gold), striderback (Travel to Balmora, %d gold)' % (
                  stage_fare(SIXTH, 'striderald'), stage_fare(SIXTH, 'striderback')))


RAESA = 'quests/main/from_sixth_house_orders_to_raesa_report'
RAESA_STEPS = 222      # tools/macro_library.py expands it to that many steps (each until's body once); 81 up to
                       # v0.0.74, its one teleported leg from Balmora
RAESA_REF = 352879
PLACES[RAESA_REF] = ('person', 'raesa pullia', 'rib1fd0c30b5', None, None, '0 126 -30', None)
ROOMS['rib1fd0c30b5'] = 'Buckmoth Legion Fort, Interior'
# the waypoint run from sixth_house_orders: Raesa Pullia's Sixth House base (link) and its Continue, goodbye
RAESA_TALKS = (
    ('Sixth House base', 5001, ['Event: Topic added (id: Ilunibi)', 'Event: Topic added (id: Gnaar Mok)']),
    ('Sixth House base', 5002, a2_2(10, 'Raesa Pullia told me of the patrol and Ilunibi.')),
    (None, -1, []),
)


# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: rung 19 played from Caius's house to Raesa Pullia (since v0.0.75)
RAESA_PASS = ('QUEST RESULT PASS: evidence steps 0 to 9 held; the road 5 legs, 5 without a teleport; services used: strider '
              '(Travel to Ald-ruhn, %d gold)' % stage_fare(RAESA, 'strider'))


MOUTH = 'quests/main/from_raesa_report_to_ilunibi_mouth'
MOUTH_STEPS = 995       # tools/macro_library.py expands it to that many steps (each until's body once); 105 up to
                       # v0.0.74, its two teleported legs; 257 without the Ald-ruhn Temple's healers; 363 with her two
                       # Exclusive bought; 361 before the runs to the Temple's door and to Ilunibi had their road points
BALAN_REF, ILUNIBI_DOOR = 113180, 83166
PLACES[BALAN_REF] = ('person', 'balan', 'ri1a7d76a4ea', None, None, '1013 1061 3622', None)
PLACES[ILUNIBI_DOOR] = ('door', 'door_cavern_doors10', 'vf0234', '-9,4', 'Bitter Coast Region', 'unknown',
                        '-68330 34736 321')
ROOMS['ri1a7d76a4ea'] = "Gnaar Mok, Druegh-jigger's Rest"
ROOMS['rie27652d0e2'] = 'Ilunibi, Carcass of the Saint'
# the waypoint run from raesa_report: the scout's Ilunibi (ShowMap only, no journal line), goodbye
MOUTH_TALKS = (
    ('Ilunibi', 20013219441605812658, []),
    (None, -1, []),
)


class MouthRun(ZainsubaniRun):
    """ZainsubaniRun with the door of Ilunibi on Khartag Point used as the player uses it (dbg interact ... auto, no
    path: a straight walk, the form of quests/main/seg_tomb_entrance): it loads Ilunibi, Carcass of the Saint. SHUT: the
    use said nothing happened and no load followed (the door never used)."""

    def __init__(self, shut=False, **kw):
        super().__init__(**kw)
        self.shut = shut

    def command(self, text, n):
        if text in ('dbg interact ref %d auto' % ILUNIBI_DOOR, 'dbg interact ref %d walk' % ILUNIBI_DOOR):
            start = 'interact: start: door door_cavern_doors10, reference %d, base; by %s' % (ILUNIBI_DOOR,
                                                                                              text.split()[-1])
            if self.shut:
                return [start, 'interact: done: failed: nothing happened: door_cavern_doors10 (reference %d); at %s; '
                        'full gameplay; route straight (in reach where the player stands: no walk)' % (
                            ILUNIBI_DOOR, self.place(ILUNIBI_DOOR))]
            self.game['map'] = 'rie27652d0e2'
            return [start, 'interact: done: door used: door_cavern_doors10 (reference %d); at map rie27652d0e2, '
                    'Interior, cell "Ilunibi, Carcass of the Saint", local 3968 6048 1600, facing S; full gameplay; '
                    'route straight (in reach where the player stands: no walk)' % ILUNIBI_DOOR]
        return super().command(text, n)


# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: rung 20 played from Fort Buckmoth into Ilunibi (since v0.0.75); her two Exclusive
# stay on her page since slice 4, each trade priced after the ones before in its conversation
MOUTH_PASS = ('QUEST RESULT PASS: evidence steps 0 to 9 held; the road 11 legs, 11 without a teleport; services used: '
              'striderkhuul (Travel to Khuul, %d gold), ship (Travel to Gnaar Mok, %d gold); purchases played: %s' % (
                  stage_fare(MOUTH, 'striderkhuul'), stage_fare(MOUTH, 'ship'), ', '.join(
                      '%s (%d %s from %s for %d gold)' % (sid, n, item, who, sum(each))
                      for sid, who in (('healbuy', 'Folvys Andalor'), ('priestbuy', 'Lloros Sarano'))
                      for item, n, each in stage_trades(MOUTH, sid))))


CAVES = 'quests/main/from_ilunibi_mouth_to_souls_rattle'
CAVES_STEPS = 159      # tools/macro_library.py expands it to that many steps (each until's and if's body once);
                       # 138 with the thirty potions given
# the caves' load doors (Morrowind.esm, door_cavern_doors10): the door's room, its placement, the room behind it
CAVE_DOORS = {380133: ('rie27652d0e2', '-68 -842 828', 'rif29f92c26d'),
              380366: ('rif29f92c26d', '2146 2235 320', 'rief86434024'),
              379836: ('rief86434024', '5002 -1252 15322', 'ria8bd10187b')}
for _ref, (_room, _at, _behind) in CAVE_DOORS.items():
    PLACES[_ref] = ('door', 'door_cavern_doors10', _room, None, None, _at, None)
ROOMS['rif29f92c26d'] = "Ilunibi, Marowak's Spine"
ROOMS['rief86434024'] = 'Ilunibi, Blackened Heart'
ROOMS['ria8bd10187b'] = "Ilunibi, Soul's Rattle"


class CavesRun(MouthRun):
    """MouthRun inside the caves of Ilunibi. A walk on the grid to a door (dbg goto ... walk path) that someone attacks
    on the way runs until stopped (ATTACKED, by the door's reference: dbg goto status says it walks, and the loop's if
    hostile stops it and fights); any other walk reaches the door. The door's use (dbg interact ... auto path) loads the
    room behind it, by a walk (full gameplay) or, for the doors in FLOWN, by the teleport fallback. SHUT_AT: the doors
    whose use says nothing happened. FOES: the enemies dbg fightallhostiles takes on, one a fight (aw_fight.c's enemy
    line names the placed reference, a levelled point's own: engine/aga/src/aw_actors.c). WALLED: the doors whose walk
    someone attacks from where the player cannot get at him: every walk there is attacked, no fight brings him down, and
    the walk gets to the door only when it is waited for, not stopped. ENDS: how such a walk ends when it is waited for:
    reached, failed (the way is blocked), greeted (a person opens his window over it) or never."""

    FOES = [(409988, 'Ash Slave'), (409992, 'Corprus Stalker'), (409981, 'Scamp'), (380360, 'Dreamer')]

    def __init__(self, attacked=(), flown=(), shut_at=(), foes=None, walled=(), ends='reached', **kw):
        super().__init__(**kw)
        self.ends = ends
        self.attacked, self.flown, self.shut_at = set(attacked), set(flown), set(shut_at)
        self.walled = set(walled)
        self.foes = list(self.FOES if foes is None else foes)
        self.walking = None

    def run_step(self, no, text, tries=None):
        if text.startswith('waitfor line "goto: done"') and self.walking in self.walled and self.ends != 'never':
            ref, self.walking = self.walking, None      # waited for: it gets there, or ends on the way
            if self.ends == 'greeted':
                self.game.update(screen='dialogue', speaker='Eindel')
            self.prev = self.say(['goto: done: %s; at %s; waypoint-assisted; route grid, 21 of 21 points walked, 0 seams, 0 side '
                                  'steps, 0 times round' % ({
                                      'reached': 'reached: door_cavern_doors10 faced, 40 from the eye (use reach 48)',
                                      'failed': 'failed: blocked: door_cavern_doors10 the link from the room\'s point 5 to the '
                                                'room\'s point 6 is blocked',
                                      'greeted': 'failed: interrupted: door_cavern_doors10 the walk was stopped: a window or the '
                                                 'console opened'}[self.ends], self.place(ref))])
        super().run_step(no, text, tries)

    def command(self, text, n):
        g = self.game
        here = {r for r in self.walled if CAVE_DOORS[r][0] == g['map']}
        if text == 'dbg fightallhostiles once' and here:
            return ['dbg fightallhostiles: enemy 1: Dreamer (reference 380360, creature), 310 units away',
                    'dbg fightallhostiles: enemy 1: FAILED: Dreamer (reference 380360) not reached after 10.4 s',
                    'dbg fightallhostiles: OK: done after 11.0 s: 1 enemy, 0 killed, 1 failed: 0 swings, 0 hits, 0 misses, '
                    '0 health dealt, 0 taken, 0 blocked, 0 heals; once']
        m = re.match(r'^dbg interact ref (\d+) walk path$', text)
        if m and int(m.group(1)) in here:       # through the door, away from him
            g['hostile'] = False
        m = re.match(r'^dbg goto ref (\d+) walk path$', text)
        if m and int(m.group(1)) in self.attacked | self.walled:   # aw_interact.c: the start line, the walk going on
            ref = int(m.group(1))
            self.attacked.discard(ref)
            self.walking, g['hostile'] = ref, True
            return ['goto: start: door door_cavern_doors10, reference %d, base, map %s (Interior) at %s; by walk, over '
                    'the path grid' % (ref, CAVE_DOORS[ref][0], CAVE_DOORS[ref][1])]
        if text == 'dbg goto status':
            if self.walking:
                return ['goto: walking the path grid route, door_cavern_doors10 (door, reference %d), 4 s since it '
                        'started (walk, path)' % self.walking, 'goto: route point 6 of 21, 0 side steps, 0 times round']
            return ['goto: nothing runs']
        if text == 'dbg goto stop':
            if not self.walking:
                return ['goto: nothing runs']
            ref, self.walking = self.walking, None
            return ['goto: done: failed: interrupted: door_cavern_doors10 stopped by dbg goto stop; at %s; '
                    'waypoint-assisted; route grid, 6 of 21 points walked, 0 seams, 0 side steps, 0 times round'
                    % self.place(ref)]
        m = re.match(r'^dbg interact ref (\d+) auto path$', text)
        if m and int(m.group(1)) in CAVE_DOORS:
            ref = int(m.group(1))
            start = 'interact: start: door door_cavern_doors10, reference %d, base; by auto, over the path grid' % ref
            if ref in self.shut_at:
                return [start, 'interact: done: failed: nothing happened: door_cavern_doors10 (reference %d); at %s; '
                        'full gameplay; route straight (in reach where the player stands: no walk)' % (
                            ref, self.place(ref))]
            g['map'] = CAVE_DOORS[ref][2]
            how = 'teleport-assisted; route teleport fallback (the walk stopped 30 from it, in the way: the map (a ' \
                  'wall or a fixed shape))' if ref in self.flown else \
                'full gameplay; route straight (in reach where the player stands: no walk)'
            return [start, 'interact: done: door used: door_cavern_doors10 (reference %d); at map %s, Interior, cell '
                    '"%s", local 0 0 0, facing S; %s' % (ref, g['map'], ROOMS[g['map']], how)]
        if text.startswith('dbg fightallhostiles') and self.foes:
            g['hostile'] = False
            ref, name = self.foes.pop(0)
            return ['dbg fightallhostiles: enemy 1: %s (reference %d, creature), 410 units away' % (name, ref),
                    'dbg fightallhostiles: OK: all enemies down after 21.0 s: 1 enemy, 1 killed, 0 failed: 14 swings, '
                    '8 hits, 6 misses, 60 health dealt, 22 taken, 2 blocked, 1 heals; once']
        return super().command(text, n)


CAVEKIT_NEEDS = ('a purchase from a container its merchant owns on the Barter page '
                 '(BARTER-STOCK-OWNED-CONTAINERS-MISSING-75)')


GARES = 'quests/main/from_souls_rattle_to_dagoth_gares'
GARES_STEPS = 128     # tools/macro_library.py expands it to that many steps (each until's and if's body once)
GARES_REF = 470765
PLACES[GARES_REF] = ('creature', 'dagoth gares', 'ria8bd10187b', None, None, '4159 4787 12224', None)
FINISHED.add(('A2_2_6thHouse', 50))
RATTLE_PLACE = 'map ria8bd10187b, Interior, cell "Ilunibi, Soul\'s Rattle", local 4120 4010 12230, facing N'
GARES_FORCED = "a script's ForceGreeting from script CorprusOnPC on reference %d" % GARES_REF
# the waypoint run from souls_rattle: Dagoth Gares's answers in the window his greeting opened, in the order of their
# indexes: Dagoth Ur, Sixth House, Sixth House servants (its answer links our enemy), our enemy, Ilunibi shrine, Lord's
# friendship and its Continue, goodbye
GARES_TALKS = (
    ('Dagoth Ur', 5101, a2_2(40, 'Dagoth Gares spoke of his lord.')),
    ('Sixth House', 5102, a2_2(42, 'He spoke of the Sixth House.')),
    ('Sixth House servants', 5103, ['Event: Topic added (id: our enemy)'] + a2_2(44, 'He spoke of its servants.')),
    ('our enemy', 5104, a2_2(46, 'They treat me as an enemy.')),
    ('Ilunibi shrine', 5105, a2_2(48, 'He spoke of the shrine.')),
    ("Lord's friendship", 5106, []),
    ("Lord's friendship", 5107, a2_2(49, 'His lord offers friendship.')),
    (None, -1, []),
)
# his death's script (CorprusOnPC, OnDeath): corprus on the player, a box with one button, the journal's last entry
GARES_DEATH = ['Event: Death (id: dagoth gares, reference %d)' % GARES_REF,
               'Event: Spell added (id: corprus, actor: player)',
               'Event: Message box (by script CorprusOnPC on reference %d; buttons 1: [Ok]; at %s; text: his dying '
               'words.)' % (GARES_REF, RATTLE_PLACE)] + a2_2(50, 'Dagoth Gares died.') + [
                   'Event: Quest finished (id: A2_2_6thHouse, index 50)']


class GaresRun(LevelRun):
    """LevelRun (the level read, a box answered with the pointer and the screen report) in Soul's Rattle with Dagoth
    Gares: the walk to him (dbg goto ... walk path) meets AMBUSH first (a foe, by reference and name, that fights the
    player on the first walk: the loop's if hostile stops the walk and fights it), then his script greets the player
    (GREETS: the window opens and stops the walk, with dbg events dialogue's line naming BY as its opener; else the walk
    reaches him and nothing opens); his fight (dbg npcattack: SLAIN killed, else stopped at the limit) and his death's
    script (DEATH: its Event lines, the box over the game)."""

    def __init__(self, ambush=(380664, 'Dreamer'), greets=True, by=GARES_FORCED, slain=True, death=None, knocked=0,
                 **kw):
        super().__init__(**kw)
        self.ambush, self.greets, self.by, self.slain = ambush, greets, by, slain
        self.knocked = knocked     # fights given up first, the player knocked down (aw_fight.c no_swing_reason)
        self.death = GARES_DEATH if death is None else death
        self.walks, self.walking, self.dead = 0, False, False
        self.game.update(level=3, progress=1)

    def command(self, text, n):
        g = self.game
        start = 'goto: start: creature dagoth gares, reference %d, base, map ria8bd10187b (Interior) at 4159 4787 ' \
                '12224; by walk over the path grid' % GARES_REF
        if text == 'dbg goto ref %d walk path' % GARES_REF:
            self.walks += 1
            if self.ambush and self.walks == 1:     # aw_interact.c: the start line, the walk going on
                self.walking, g['hostile'] = True, True
                return [start]
            if self.greets:   # the window stops the walk (aw_interact.c: a window or the console opened)
                g.update(screen='dialogue', speaker='Dagoth Gares')
                return [start, 'Event: Dialogue opened (by %s; speaker: Dagoth Gares, reference %d; greeting: INFO '
                        'entry 5100, topic Greeting 1; at %s)' % (self.by, GARES_REF, RATTLE_PLACE),
                        'goto: done: failed: interrupted: dagoth gares the walk was stopped: a window or the console '
                        'opened; at %s; waypoint-assisted; route grid, 11 of 19 points walked, 0 seams, 0 side steps, 0 '
                        'times round' % RATTLE_PLACE]
            return [start, 'goto: done: reached: dagoth gares faced, 40 from the eye (use reach 48); at %s; '
                    'waypoint-assisted; route grid, 19 of 19 points walked, 0 seams, 0 side steps, 0 times round'
                    % RATTLE_PLACE]
        if text == 'dbg goto stop':
            if not self.walking:
                return ['goto: nothing runs']
            self.walking = False
            return ['goto: done: failed: interrupted: dagoth gares stopped by dbg goto stop; at %s; waypoint-assisted; '
                    'route grid, 6 of 19 points walked, 0 seams, 0 side steps, 0 times round' % RATTLE_PLACE]
        if text == 'dbg fightallhostiles once' and self.ambush:
            g['hostile'] = False
            ref, name = self.ambush
            return ['dbg fightallhostiles: enemy 1: %s (reference %d, npc), 380 units away' % (name, ref),
                    'dbg fightallhostiles: OK: all enemies down after 19.0 s: 1 enemy, 1 killed, 0 failed: 12 swings, '
                    '7 hits, 5 misses, 45 health dealt, 14 taken, 1 blocked, 0 heals; once']
        if text == 'dbg fightallhostiles off':
            return ['dbg fightallhostiles: off (no fight running)']
        if text == 'dbg npcattack %d noloot limit 600' % GARES_REF:
            first = 'dbg npcattack: Dagoth Gares (reference %d, dagoth gares), 120 units away; the limit 600 s' \
                    % GARES_REF
            at = 'dbg npcattack: at %s, global not known here; Dagoth Gares at 4159 4787 12224' % RATTLE_PLACE
            if self.knocked:   # the v0.0.75-dev2 run (2026-12-18): given up 9 s in, the player knocked down
                self.knocked -= 1
                return [first, 'dbg npcattack: 42 presses of the attack button in 2.0 s and no swing: the player is '
                        'knocked down or paralysed',
                        'dbg npcattack: FAILED: Dagoth Gares (reference %d) the attack button gave no swing (the reason '
                        'line above) after 9.0 s: 1 swings, 0 hits, 1 misses, 0 health dealt, 26 taken, 0 blocked, 0 '
                        'heals; normal play' % GARES_REF, at]
            if not self.slain:
                return [first, 'dbg npcattack: FAILED: Dagoth Gares (reference %d) stopped at the limit after 600.0 s: '
                        '300 swings, 150 hits, 150 misses, 180 health dealt, 90 taken, 9 blocked, 6 heals; normal '
                        'play' % GARES_REF, at]
            self.dead = True
            g['screen'] = 'messagebox'
            # the command holds for the keys while his death's box is up and ends once the handler has answered it:
            # its end lines come while the handler runs (the v0.0.75-dev2 run, 2026-12-18), in the log but never in
            # the lines of the step the handler interrupted (aw_exec.c: that step's line watch is put back as it was)
            self.held = ['dbg npcattack: waiting for the game to have the keys (close the console or the window)',
                         'dbg npcattack: OK: Dagoth Gares (reference %d) killed after 88.0 s: 52 swings, 31 hits, 21 '
                         'misses, 230 health dealt, 61 taken, 3 blocked, 2 heals; normal play' % GARES_REF, at]
            return [first] + list(self.death)
        return super().command(text, n)

    def answer(self, no, text):
        held, self.held = getattr(self, 'held', None), None
        before = len(self.lines)
        super().answer(no, text)
        if held:   # the box answered: the command's end lines before the handler's own end line
            done = [i for i in range(before, len(self.lines)) if self.lines[i].startswith('batch q1.on-')
                    and ' done: ' in self.lines[i]]
            at = done[-1] if done else len(self.lines)
            self.lines[at:at] = held

    def condition(self, cond, out):
        c = re.sub(r' (timeout|tries) [0-9.]+$', '', cond)   # a waitfor's timeout, an until's tries
        if c in ('dead "dagoth gares"', 'alive "dagoth gares"'):
            ok = self.dead if c.startswith('dead') else not self.dead
            return ok, 'dagoth gares: %s' % ('dead (dead count 1)' if self.dead else 'alive (dead count 0)')
        return super().condition(cond, out)


CURE = 'quests/main/from_dagoth_gares_to_corprus_orders'
CURE_STEPS = 715       # tools/macro_library.py expands it to that many steps (each until's body once); 95 up to
                       # v0.0.74, its one teleported leg from Soul's Rattle; 337 before the run over the shallows
                       # had its road points
TITLES['A2_3_CorprusCure'] = 'Corprus Cure'


def a2_3(index, text):
    return ['Event: Journal notice (text: Your journal has been updated., shown)',
            'Event: Journal updated (id: A2_3_CorprusCure, index %d)' % index,
            'Event: Journal entry (id: A2_3_CorprusCure, index %d, text: %s)' % (index, text)]


# the waypoint run from dagoth_gares: Caius's orders (link) and its two Continues, Tel Fyr (link), goodbye
CURE_TALKS = (
    ('orders', 5201, []),
    ('orders', 5202, []),
    ('orders', 5203, ['Event: Faction rank changed (id: Blades, rank 4, was 3)',
                      'Event: Item added (id: misc_dwrv_artifact50, count 1, now 1)',
                      'Event: Item added (id: gold_001, count 1000, now 2587)',
                      'Event: Item added (id: p_levitation_q, count 3, now 3)'] +
     a2_3(1, 'Caius sent me to Divayth Fyr at Tel Fyr to be cured.')),
    ('Tel Fyr', 5204, a2_3(5, 'Caius marked Tel Fyr on my map.')),
    (None, -1, []),
)


# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: rung 23 played from Soul's Rattle to Caius (since v0.0.75)
CURE_PASS = ('QUEST RESULT PASS: evidence steps 0 to 9 held; the road 9 legs, 9 without a teleport; services used: shipkhuul '
             '(Travel to Khuul, %d gold), striderald (Travel to Ald-ruhn, %d gold), striderback (Travel to Balmora, '
             '%d gold)' % (stage_fare(CURE, 'shipkhuul'), stage_fare(CURE, 'striderald'), stage_fare(CURE, 'striderback')))


FYR = 'quests/main/from_corprus_orders_to_divayth_fyr'
FYR_STEPS = 1122        # tools/macro_library.py expands it to that many steps (each until's body once); 98 up to
                       # v0.0.74, its one teleported leg from Balmora; 314 before its leg 3 was written out as the
                       # stairs' points, the drop off the dock and the planned swim (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75);
                       # 627 before it left Wolverine Hall by its Imperial Shrine and the land, not by the dock
                       # (GOTO-POINT-COUNTED-WHILE-BLOCKED-75, since v0.0.75-dev13)
FYR_REF = 370589
PLACES[FYR_REF] = ('person', 'divayth fyr', 'ri7f818982ea', None, None, '1034 1224 3711', None)
ROOMS['ri7f818982ea'] = 'Tower of Tel Fyr, Hall of Fyr'
# the waypoint run from corprus_orders: his greeting's offer answered with the gift (the greeting again, Choice 1),
# corprus disease from the topic list, the prophecies explained and its Continue, goodbye
FYR_TALKS = (
    ('Greeting 1', 5301, ['Event: Item removed (id: misc_dwrv_artifact50, count 1, now 0)'] +
     a2_3(15, 'I gave Divayth Fyr the Dwemer artifact.')),
    ('corprus disease', 5302, a2_3(20, 'Divayth Fyr spoke of corprus and the Nerevarine.')),
    ('corprus disease', 5303, []),
    ('corprus disease', 5304, a2_3(25, 'Divayth Fyr offered a potion for Yagrum Bagarn\'s boots.')),
    (None, -1, []),
)


# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: rung 24 played from Caius's house to Divayth Fyr (since v0.0.75)
# CONSUME-SHORTCUT-INCONSISTENT-75 (barter75): a potion drunk with aw_inventory use is the consume shortcut, as
# dbg consume is, until the inventory window's own drink has a word; the stage that drinks one is held by it
FYR_PASS = held_by([], 'the road 10 legs, 10 without a teleport; services used: guide '
            "(Travel to Sadrith Mora, Wolverine Hall: Mage's Guild, %d gold)" % stage_fare(FYR, 'guide'))


YAGRUM = 'quests/main/from_divayth_fyr_to_yagrum_boots'
YAGRUM_STEPS = 145     # tools/macro_library.py expands it to that many steps (each until's body once); 128 up to
                       # v0.0.74, its first door by the teleport fallback
YAGRUM_REF, VISTHA_REF = 234438, 103177
PLACES[YAGRUM_REF] = ('creature', 'yagrum bagarn', 'ri058151e676', None, None, '1227 5333 11990', None)
PLACES[VISTHA_REF] = ('person', 'vistha_kai', 'ri725a8367a0', None, None, '4 -130 139', None)
ROOMS['rie868f5df61'] = 'Tower of Tel Fyr, Onyx Hall'
ROOMS['ri725a8367a0'] = 'Corprusarium'
ROOMS['ri058151e676'] = 'Corprusarium Bowels'
# the load doors down from the Hall of Fyr (Morrowind.esm): the door's room, its placement, the room behind it
TEL_DOORS = {370712: ('ex_t_door_02', 'ri7f818982ea', '3846 3920 14392', 'rie868f5df61'),
             370825: ('ex_t_door_02', 'rie868f5df61', '96 -24 -336', 'ri725a8367a0'),
             160501: ('door_cavern_doors10', 'ri725a8367a0', '0 1892 250', 'ri058151e676')}
for _ref, (_oid, _room, _at, _behind) in TEL_DOORS.items():
    PLACES[_ref] = ('door', _oid, _room, None, None, _at, None)
VISTHA_WARNING = ['Event: Journal notice (text: Your journal has been updated., shown)',
                  'Event: Journal updated (id: A2_3_Corprus_Vistha, index 1)',
                  'Event: Journal entry (id: A2_3_Corprus_Vistha, index 1, text: Vistha-Kai warned me.)']
# the waypoint run from divayth_fyr: goodbye after Vistha-Kai's greeting; Yagrum Bagarn's Dwemer boots (link), goodbye
YAGRUM_TALKS = (
    (None, -1, []),
    ('Dwemer boots', 5401, ['Event: Item added (id: dwemer_boots of flying, count 1, now 1)'] +
     a2_3(40, 'Yagrum Bagarn gave me the boots.')),
    (None, -1, []),
)


class YagrumRun(ZainsubaniRun):
    """ZainsubaniRun down from the Hall of Fyr: each load door's use (dbg interact ... walk path) loads the room behind
    it, by a walk or, for the doors in FLOWN, a walk that cannot get there (the teleport fallback of the auto way,
    which a walk refuses), with the lines in DIED_AT (a door's reference -> Event lines) printed on its way; Vistha-Kai's
    use prints her greeting's journal lines before its done line (the greeting runs as the window opens). Since v0.0.75
    the first door, below Divayth Fyr's upper floor, is flown down to with one of Caius's Levitation potions."""

    def __init__(self, flown=(), died_at=None, **kw):
        super().__init__(**kw)
        self.flown, self.died_at = set(flown), dict(died_at or {})

    def command(self, text, n):
        g = self.game
        m = re.match(r'^dbg interact ref (\d+) auto path$', text)
        if m and int(m.group(1)) in TEL_DOORS:
            ref = int(m.group(1))
            oid, room, at, behind = TEL_DOORS[ref]
            g['map'] = behind
            how = 'teleport-assisted; route teleport fallback (no route on the path grid: the target\'s part of it is ' \
                  'not joined to the player\'s)' if ref in self.flown else \
                'full gameplay; route grid, 9 of 9 points walked, 0 seams, 0 side steps, 0 times round'
            return ['interact: start: door %s, reference %d, base; by auto, over the path grid' % (oid, ref)] + \
                self.died_at.get(ref, []) + [
                'interact: done: door used: %s (reference %d); at map %s, Interior, cell "%s", local 0 0 0, facing S; '
                '%s' % (oid, ref, behind, ROOMS[behind], how)]
        if text == 'dbg interact ref %d auto path' % VISTHA_REF:
            out = super().command(text, n)
            return out[:1] + VISTHA_WARNING + out[1:]
        return super().command(text, n)


# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: rung 25 played from Divayth Fyr's floor to Yagrum Bagarn (since v0.0.75)
# CONSUME-SHORTCUT-INCONSISTENT-75 (barter75): a potion drunk with aw_inventory use is the consume shortcut, as
# dbg consume is, until the inventory window's own drink has a word; the stage that drinks one is held by it
YAGRUM_PASS = held_by([], 'the road 4 legs, 4 without a teleport')


CURED = 'quests/main/from_yagrum_boots_to_corprus_cured'
CURED_STEPS = 133      # tools/macro_library.py expands it to that many steps (each until's body once); 121 up to
                       # v0.0.74, Divayth Fyr by the teleport fallback; 131 up to v0.0.76-dev4, before the kept save's
                       # potion count (LADDER-START-SAVE-FROM-SHORTCUT-CHAIN-76)
FINISHED.add(('A2_3_CorprusCure', 50))
# the load doors back up from the Corprusarium Bowels (Morrowind.esm)
TEL_DOORS.update({234571: ('door_cavern_doors10', 'ri058151e676', '5310 2294 12186', 'ri725a8367a0'),
                  103071: ('ex_t_door_02', 'ri725a8367a0', '22 -1352 202', 'rie868f5df61'),
                  370835: ('ex_t_door_02', 'rie868f5df61', '-102 -868 296', 'ri7f818982ea')})
for _ref in (234571, 103071, 370835):
    _oid, _room, _at, _behind = TEL_DOORS[_ref]
    PLACES[_ref] = ('door', _oid, _room, None, None, _at, None)
CURED_SPELLS = ['Event: Spell added (id: common disease immunity, actor: player)',
                'Event: Spell added (id: blight disease immunity, actor: player)',
                'Event: Spell added (id: corprus immunity, actor: player)',
                'Event: Spell removed (id: corprus, actor: player)']
# the waypoint run from yagrum_boots: Divayth Fyr's potion (topic), take it here (choice 1), two Continues, goodbye
CURED_TALKS = (
    ('potion', 5501, ['Event: Item removed (id: dwemer_boots of flying, count 1, now 0)']),
    ('potion', 5502, []),
    ('potion', 5503, []),
    ('potion', 5504, a2_3(50, 'Divayth Fyr gave me the potion.') +
     ['Event: Quest finished (id: A2_3_CorprusCure, index 50)'] + CURED_SPELLS),
    (None, -1, []),
)


class CuredRun(YagrumRun):
    """YagrumRun back up from the Bowels (no door flown); since v0.0.75 Divayth Fyr on the Hall of Fyr's upper floor is
    flown up to with the last of Caius's Levitation potions (the hall's path grid in two parts). The auto way's goto,
    the teleport fallback, stays modelled for the runs of the macros before it."""

    def __init__(self, **kw):
        kw.setdefault('flown', ())
        super().__init__(**kw)

    def command(self, text, n):
        if text == 'dbg goto ref %d auto path' % FYR_REF:
            kind, oid, mp, cell, region, local, glob = PLACES[FYR_REF]
            self.game['map'] = mp
            return ['goto: start: %s %s, reference %d, base, map %s (Interior) at %s; by auto, over the path grid' % (
                kind, oid, FYR_REF, mp, local),
                'goto: done: reached: %s faced, 40 from the eye (use reach 48); at %s; teleport-assisted; route '
                'teleport fallback (no route on the path grid: the target\'s part of it is not joined to the '
                'player\'s)' % (oid, self.place(FYR_REF))]
        return super().command(text, n)


# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: rung 26 played from the Bowels to Divayth Fyr (since v0.0.75)
# CONSUME-SHORTCUT-INCONSISTENT-75 (barter75): a potion drunk with aw_inventory use is the consume shortcut, as
# dbg consume is, until the inventory window's own drink has a word; the stage that drinks one is held by it
CURED_PASS = held_by([], 'the road 4 legs, 4 without a teleport')


RECALLED = 'quests/main/from_corprus_cured_to_caius_recalled'
RECALLED_STEPS = 1157   # tools/macro_library.py expands it to that many steps (each until's body once); 90 up to
                       # v0.0.74, its one teleported leg from Tel Fyr; 301 up to v0.0.75-dev11, its one run from Tel
                       # Fyr's door to Wolverine Hall's ground door (now 62 points and the shrine's door, its 6 legs)
TITLES.setdefault('A2_4_MiloGone', 'Mehra Milo and the Lost Prophecies')
TITLES.setdefault('A2_4_MiloCaiusGone', 'Mehra Milo and the Lost Prophecies')


def a2_4(quest, index, text):
    return ['Event: Journal notice (text: Your journal has been updated., shown)',
            'Event: Journal updated (id: %s, index %d)' % (quest, index),
            'Event: Journal entry (id: %s, index %d, text: %s)' % (quest, index, text)]


RECALLED_GIFTS = ['Event: Item added (id: gold_001, count 750, now 2550)',
                  'Event: Item added (id: caius_pants, count 1, now 1)',
                  'Event: Item added (id: caius_shirt, count 1, now 1)',
                  'Event: Item added (id: caius_ring, count 1, now 1)']
# the waypoint run from corprus_cured: the promotion to Operative (link), orders (topic), goodbye
RECALLED_TALKS = (
    ('promoted to Operative', 5601,
     RECALLED_GIFTS + a2_4('A2_4_MiloCaiusGone', 5, 'Caius gave me gold and his things.')),
    ('Orders', 5602, ['Event: Faction rank changed (id: Blades, rank 5, was 4)'] +
     a2_4('A2_4_MiloGone', 1, 'Caius was recalled to the Imperial City.')),
    (None, -1, []),
)


# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: rung 27 played from Divayth Fyr to Caius (since v0.0.75)
RECALLED_PASS = ('QUEST RESULT PASS: evidence steps 0 to 9 held; the road 10 legs, 10 without a teleport; services used: '
                 'guideback (Travel to Balmora, Guild of Mages, %d gold)' % stage_fare(RECALLED, 'guideback'))


# MSQ-ALT-ROUTE-DIVINE-INTERVENTION-75: rung 27's variant by Divine Intervention (tests/macros/main-chain.json, over the
# rung's saves): Caius's scroll cast in the Hall of Fyr to Wolverine Hall's DivineMarker, the rung's last three legs from
# there, its guild guide, the scroll bought again from Galbedir in Balmora
DIVINE = RECALLED + '_divine'
DIVINE_STEPS = 383     # tools/macro_library.py expands it to that many steps (each until's body once)
DIVINE_MARKER = 270723
# where each intervention leads from the Hall of Fyr, as the image's table lands it (tools/intervention_markers.py
# landing: the marker's feet in the original's units lifted 32, the marker's rotation 0 as the engine's yaw 90; the
# Temple marker by the same door search: Molag Mar's, reference 481623); the room's number is the image's, any here
DIVINE_LEADS = ('to Wolverine Hall (marker 270723, map global 148881.7 28453.8 1527.2, facing 90.0)',
                'to Molag Mar (marker 481623, map global 110666.0 -61664.9 2209.8, facing 90.0)')
# the same search from a place that leads elsewhere (the Holding Cells' answer: Ebonheart's marker, rung 29)
EBONHEART_LEADS = ('to Ebonheart (marker 270726, map global 8703.1 -100602.0 1415.6, facing 90.0)',
                   'to Vivec, Temple (marker 270725, map global 32878.6 -99093.0 1167.6, facing 0.0)')


class DivineRun(ZainsubaniRun):
    """ZainsubaniRun with Caius's Scroll of Divine Intervention: dbg mark spell's lines in the Hall of Fyr
    (engine/aga/src/aw_spellmark.c AW_SpellMarkReport, then AW_SpellInterventionReport: the game's mark, the scripts'
    leave to teleport, where each intervention leads; LEADS the two answers, TELEPORTING the scripts' leave), the scroll
    selected (aw_magic select, the model's play of dbg magic select) and cast (dbg cast now, the model's play of the
    attack key with magic ready): used up, and the player in Wolverine Hall's cell when the scripts allow it and the
    search leads there (Divine Intervention's land: AW_SpellInterventionLand), nothing else moved."""

    def __init__(self, leads=DIVINE_LEADS, teleporting=True, **kw):
        super().__init__(**kw)
        self.leads, self.teleporting, self.selected = leads, teleporting, None

    def command(self, text, n):
        g = self.game
        m = re.match(r'^aw_magic select (\S+)$', text)
        if m:   # engine/aga/src/aw_icons.c AW_MagicCommand
            if m.group(1) not in SCROLLS or g['items'].get(m.group(1), 0) < 1:
                return ['Cannot select that: not an owned Cast Once / Cast When Used item.']
            self.selected = m.group(1)
            return ['Selected magic item: %s.' % SCROLLS[self.selected]]
        if text == 'dbg cast now':   # engine/aga/src/aw_cast.c use_item: the effect lands, then the item's line
            oid = self.selected
            if not oid or g['items'].get(oid, 0) < 1:
                return []
            g['items'][oid] -= 1
            if oid == 'sc_divineintervention' and self.teleporting and '(marker %d, ' % DIVINE_MARKER in self.leads[0]:
                g['map'] = 'vf2380'
            return ['Used %s (cast once): 1 effects, %d left.' % (SCROLLS[oid], g['items'][oid])]
        if text == 'dbg mark spell':
            where = 'INT 1210 tower of tel fyr, hall of fyr by the room\'s doors'
            return ['The game\'s mark (the Mark spell): none.',
                    'Teleporting %s by the scripts. Since the start: 0 marks kept, 0 recalls, 0 refused, 0 recalls '
                    'without a mark, 0 on someone else, 0 not possible.' % ('allowed' if self.teleporting else 'disabled'),
                    'Divine Intervention from %s: %s.' % (where, self.leads[0]),
                    'Almsivi Intervention from %s: %s.' % (where, self.leads[1]),
                    'Since the start: 0 interventions, 0 refused, 0 with no marker or table, 0 to a place not held, 0 '
                    'on someone else, 0 not possible.']
        return super().command(text, n)


MINISTRY ='quests/main/from_caius_recalled_to_ministry_key'
MINISTRY_STEPS = 763   # tools/macro_library.py expands it to that many steps (each until's body once); 604 with
                       # the Canon Offices' way alone, 552 with the screen read after the load alone (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75); 551 before
                       # the Canon Offices' way round the Hall of Wisdom's held corridor (seg_wisdom_milo_door and
                       # seg_wisdom_out_south, INTERACT-WALK-BLOCKED-BY-WANDERER-75, 17 and 36 steps more); 203
                       # up to v0.0.74, its road from Balmora and its ascent by the teleport fallback, the scroll given;
                       # 500 before the Hall of Wisdom's other way round its held corridor (seg_wisdom_milo_door,
                       # seg_wisdom_out_south, LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75); 543 before two additions made
                       # apart on two branches from it: the walk out from under the canton's entrance before the drink
                       # (347d4fb66, 4 steps, GOTO-FLY-NO-ROUTE-MINISTRY-ASCENT-75), and the flight's wait ended by
                       # the planner's answer and the start's count of no potion carried (8d71b9dec and 467c460d4, 3
                       # and 1 steps, QUEST-VERDICT-POTIONS-ASSUME-EMPTY-75). Each branch wrote 547 for its own four,
                       # so the dev12 line's merge kept 547 while its macro holds both (the count test read 551 there)
# Vivec's Hall of Wisdom and Mehra Milo's quarters as the build ships them (tools/quest_ladder.py room_map: Vivec's
# rooms keep the town list's map names), and the Temple canton's exterior, Vivec's own frame
ROOMS['vpi008'] = 'Vivec, Hall of Wisdom'
ROOMS['vpi012'] = "Vivec, Milo's Quarters"
ROOMS['vpi003'] = 'Vivec, Canon Offices'
CANTON_MAP = 'vivec_city'
AMAYA_NOTE_REF, ALVELA_REF = 470785, 295994
PLACES[AMAYA_NOTE_REF] = ('book', 'bk_notetoamaya', 'vpi012', None, None, '-14 258 -29', None)
PLACES[470814] = ('item', 'p_levitation_q', 'vpi012', None, None, '-40 262 -29', None)
PLACES[470815] = ('item', 'p_levitation_q', 'vpi012', None, None, '-28 262 -29', None)
PLACES[ALVELA_REF] = ('person', 'alvela saram', CANTON_MAP, '3,-13', 'Ascadian Isles Region', '-251 -2297 831',
                      '31764 -101349 3323')
USES.update({470814: ['Event: Item added (id: p_levitation_q, count 1, now 1)'],
             470815: ['Event: Item added (id: p_levitation_q, count 1, now 2)']})
# the Hall of Wisdom's load doors walked (Morrowind.esm): the door's room, its placement, the room behind it; and the
# Hall's south door out to the canton (-> where it sets the player down in cell 4,-13: local, global)
MILO_DOORS = {482765: ('door_milo_quarters', 'vpi008', '5254 2860 13034', 'vpi012'),
              470787: ('door_hall_of_wisdom', 'vpi012', '0 -120 -28', 'vpi008')}
for _ref, (_oid, _room, _at, _behind) in MILO_DOORS.items():
    PLACES[_ref] = ('door', _oid, _room, None, None, _at, None)
CANTON_DOOR = 482638
# INTERACT-WALK-BLOCKED-BY-WANDERER-75: the Canon Offices' way round the Hall's held corridor (Morrowind.esm): each
# door's room, the room behind it, where it sets the player down there (local), and the part of the Hall it leaves him
# on: the gallery beside her quarters (217045), or a side gallery (217046 east, 217047 west) whose ramp joins the
# ground floor south of the corridor; the Hall's three doors into the offices (482713 from that gallery, 482714 and
# 482715 from the side galleries)
OFFICE_DOORS = {482713: ('vpi008', 'vpi003', '0 -2 -9', 'offices'),
                482714: ('vpi008', 'vpi003', '125 -60 -9', 'offices'),
                482715: ('vpi008', 'vpi003', '-128 -63 -10', 'offices'),
                217045: ('vpi003', 'vpi008', '1311 693 3256', 'gallery'),
                217046: ('vpi003', 'vpi008', '1441 497 3255', 'east'),
                217047: ('vpi003', 'vpi008', '1183 491 3256', 'west')}
# the Hall's parts south of the held corridor (in by the canton door, or on a side gallery, its ramp down to the south
# door), and the doors a walk reaches from them without the corridor; every other target of the Hall is north of it
SOUTH_PARTS, SOUTH_TARGETS = ('south', 'west', 'east'), (CANTON_DOOR, 482714, 482715)
NORTH_TARGETS = (482765, 482713, 482647)
# the Hall of Wisdom's door in the Temple canton (exterior cell 4,-13): rung 28's road from Balmora reaches it by the
# teleport fallback (the stage's needs: a silt strider ride), and it sets the player down inside the Hall
HALL_DOOR = 117196
PLACES[HALL_DOOR] = ('door', 'ex_velothi_loaddoor_01', CANTON_MAP, '4,-13', 'Ascadian Isles Region', '277 -2708 167',
                     '33874 -102991 669')
HALL_AT = 'map vpi008, Interior, cell "Vivec, Hall of Wisdom", local 1290 300 3168, facing N'
# a walk (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): the auto way without its teleport fallback
WALK_STEP = re.compile(r'^(dbg (?:goto|interact) ref (\d+)) walk path$')


def road_step(texts, verb, ref):
    """The index in TEXTS of the step that goes to REF (dbg goto or interact ref REF walk path; auto path while the
    shared segment that holds it still keeps the teleport fallback)."""
    for way in ('walk', 'auto'):
        if 'dbg %s ref %d %s path' % (verb, ref, way) in texts:
            return texts.index('dbg %s ref %d %s path' % (verb, ref, way))
    raise ValueError('no dbg %s ref %d walk path or auto path' % (verb, ref))
# her door, lock 20, owned by the Hall's Ordinator: its key is disabled for the whole game, so an Open scroll opens it
MILO_DOOR = 482765
BEHIND[HALL_DOOR] = ('vpi008', HALL_AT)   # the Hall's door used from the canton (rung 28 walks there since v0.0.75)
MILO_DOOR_AT = 'map vpi008, Interior, cell "Vivec, Hall of Wisdom", local 1290 711 3248, facing W 270 P:0'
WATCH = 'Watch (no theft): from ordinator wander here 2 NPCs in the alarm radius, %d would see it'
CANTON_AT = ('1105 3358 672', '33873 -103138 672')
NOTE_OPEN = 'reader: open: "Note to Amaya" (bk_notetoamaya, reference 470785), page 1 of 1; Take or Close'
NOTE_TAKEN = ['Event: Item added (id: bk_notetoamaya, count 1, now 1)',
              'reader: take: done: "Note to Amaya" (bk_notetoamaya, reference 470785) taken']
# the waypoint run from caius_recalled: Alvela Saram's visit (link) and its Continue (Choice 1), goodbye
MINISTRY_TALKS = (
    ('visit anyone', 143728122798129799, []),
    ('visit anyone', 26889233861670824623, ['Event: Item added (id: key_ministry_ext, count 1, now 1)'] +
     a2_4('A2_4_MiloGone', 15, 'Alvela Saram gave me the key to the Ministry of Truth.')),
    (None, -1, []),
)


class MinistryRun(CampRun):
    """CampRun through Vivec's Hall of Wisdom: her quarters' door and its way back (walked: dbg goto ... walk path,
    then the use), the Hall's south door out to the Temple canton (its arrival line names the exterior and cell 4,-13;
    CANTON the canton's map as the game spells it), her note read where it lies (its script's journal line, the reader
    open) and taken with dbg reader take, the potion drunk (aw_inventory use), and the flight to Alvela Saram by the
    teleport fallback (no route over the path grid up to the Ministry). HELD: Delmene Helas holds the Hall's
    ground-floor corridor (LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75, as on the v0.0.75-dev3 image and in the original): a
    walk over it, from a part of the Hall south of her (SOUTH_PARTS) to a target north of her (NORTH_TARGETS) or back,
    ends blocked by her; the Canon Offices' doors (OFFICE_DOORS), the Hall's north door and the canton's walkway round
    the Hall are free. OFFICE_HELD: the Canon Offices' way's doors whose walk someone holds
    (INTERACT-WALK-BLOCKED-BY-WANDERER-75): it ends blocked, the player left where it began."""

    def __init__(self, canton=CANTON_MAP, watchers=0, trespass=False, milo_shut=False, held=False, office_held=(),
                 **kw):
        super().__init__(**kw)
        self.canton = canton
        # where in the Hall the player is: south (in by its canton door 117196), north (in by 117172), gallery (back
        # from her quarters or from the Canon Offices beside them), west or east (a side gallery, from the offices)
        self.held, self.hall, self.office_held = held, 'south', set(office_held)
        # her door: WATCHERS the witness tests that name someone before one names no one; TRESPASS a witness walks in
        # after the test (the cast's trespass seen, a bounty); MILO_SHUT the scroll leaves the lock as it was
        self.watchers, self.trespass, self.milo_shut = watchers, trespass, milo_shut
        self.watches, self.milo_focus, self.milo_selected, self.milo_open = 0, False, False, False

    def command(self, text, n):
        g = self.game
        m = WALK_STEP.match(text)
        if m:
            return self.walked(m.group(1) + ' auto path', int(m.group(2)), n)
        m = re.match(r'^dbg (goto|interact) ref (\d+) auto path$', text)
        if m and self.held and g['map'] == 'vpi008':
            verb, ref = m.group(1), int(m.group(2))
            south = self.hall in SOUTH_PARTS
            if (south and ref in NORTH_TARGETS) or (not south and ref in SOUTH_TARGETS):
                # aw_interact.c plan_route: the link left out after going round her, no other way to the grid point
                # nearest the target (AW_RouteDetourBlocked); the player left where the walk stopped
                oid = {MILO_DOOR: 'door_milo_quarters', CANTON_DOOR: 'ex_vivec_door'}.get(ref, 'in_velothismall_ndoor_01')
                link = (3, 4) if south else (4, 3)
                return ['%s: start: door %s, reference %d, base; by auto, over the path grid' % (verb, oid, ref),
                        '%s: done: failed: blocked: %s the link from the room\'s point %d to the room\'s point %d is '
                        'blocked, in the way: delmene helas (reference 482631); no other way over the path grid: the '
                        'grid point nearest the target is reached only through it; at map vpi008, Interior, cell '
                        '"Vivec, Hall of Wisdom", local 1324 747 3184, facing N 357 P:0; waypoint-assisted; route grid, '
                        '4 of 19 points walked, 0 seams, 36 side steps, 1 time round' % ((verb, oid) + link)]
        if m and m.group(1) == 'interact' and int(m.group(2)) in OFFICE_DOORS:   # the Canon Offices' way
            ref = int(m.group(2))
            room, behind, at, part = OFFICE_DOORS[ref]
            start = 'interact: start: door in_velothismall_ndoor_01, reference %d, base; by auto, over the path grid' % ref
            if g['map'] != room:   # another scene: the auto way's teleport fallback (a walk fails there, walked above)
                g['map'], self.hall = behind, part
                return [start, 'interact: done: door used: in_velothismall_ndoor_01 (reference %d); at map %s; '
                        'teleport-assisted; route teleport fallback (not in the scene in play)' % (ref, behind)]
            if ref in self.office_held:
                # someone stands on the way's only link (the Canon Offices: adrusu rothrano by their grid point 5)
                return [start, 'interact: done: failed: blocked: the link from the room\'s point 5 to the room\'s '
                        'point 6 is blocked, in the way: adrusu rothrano (reference 217032); no other way over the path '
                        'grid: the grid point nearest the target is reached only through it; at map %s, Interior, cell '
                        '"%s", local 0 0 0, facing S; waypoint-assisted; route grid, 2 of 4 points walked, 0 seams, 12 '
                        'side steps, 1 time round' % (room, ROOMS[room])]
            g['map'], self.hall = behind, part
            return [start, 'interact: done: door used: in_velothismall_ndoor_01 (reference %d); at map %s, Interior, '
                    'cell "%s", local %s, facing S; %s' % (ref, behind, ROOMS[behind], at, self.how(ref))]
        if m and m.group(1) == 'interact' and int(m.group(2)) == 482647:   # the Hall's north door to the walkway
            return road_door(g, text)
        if m and m.group(1) == 'interact':
            self.hall = {117172: 'north', HALL_DOOR: 'south', 470787: 'gallery'}.get(int(m.group(2)), self.hall)
        if text == 'dbg interact ref %d auto path' % HALL_DOOR and g['map'] not in ('vivec_city', self.canton):
            # from Caius Cosades' house in Balmora: another scene, so the teleport fallback, then the door used
            g['map'] = 'vpi008'
            return ['interact: start: door ex_velothi_loaddoor_01, reference %d, base game, Exterior cell 4,-13 at '
                    'global 33874 -102991 669; by auto, over the path grid' % HALL_DOOR,
                    'interact: ex_velothi_loaddoor_01 is not in the scene in play (bmcaius); teleport-assisted',
                    'interact: done: door used: ex_velothi_loaddoor_01 (reference %d); at %s; teleport-assisted; route '
                    'teleport fallback (not in the scene in play)' % (HALL_DOOR, HALL_AT)]
        if text == 'dbg goto ref %d auto path' % MILO_DOOR:
            out = super().command(text, n)
            self.milo_focus = True
            return out
        if text == 'dbg interact ref %d auto path' % MILO_DOOR and not self.milo_open:
            return ['interact: start: door door_milo_quarters, reference %d, base; by auto, over the path grid' %
                    MILO_DOOR, 'interact: done: failed: refused: door_milo_quarters is locked (level 20) and stayed '
                    'shut; at %s; full gameplay; route straight' % MILO_DOOR_AT]
        if text == 'aw_placed crime watch "ordinator wander"':   # engine/aga/src/aw_crime.c status, a dry commit
            self.watches += 1
            return ['Crime: settings loaded, crimes 0, seen 0, bounty now %d; arrests 0, fines 0, jailed 0, calmed 0' %
                    g.get('bounty', 0), WATCH % (1 if self.watches <= self.watchers else 0)]
        if text == 'aw_magic select sc_ondusisunhinging':   # engine/aga/src/aw_icons.c AW_MagicCommand
            if g['items'].get('sc_ondusisunhinging', 0) < 1:
                return ['Cannot select that: not an owned Cast Once / Cast When Used item.']
            self.milo_selected = True
            return ['Selected magic item: Scroll of Ondusi\'s Unhinging.']
        if text == 'dbg cast now' and self.milo_selected:   # engine/aga/src/aw_cast.c use_item
            have = g['items'].get('sc_ondusisunhinging', 0)
            if have < 1:
                return []
            g['items']['sc_ondusisunhinging'] = have - 1
            out = []
            if self.milo_focus and not self.milo_shut:
                self.milo_open = True
                out.append('Event: Message box notice (by the engine; no buttons, a timed notice; at %s; text: Your '
                           'spell has unlocked its target.)' % MILO_DOOR_AT)
            if self.trespass:   # engine/aga/src/aw_security.c trespass: seen, reported (iCrimeTresspass 5)
                g['bounty'] = 5
            return out + ['Used Scroll of Ondusi\'s Unhinging (cast once): 1 effects, %d left.' % (have - 1)]
        m = re.match(r'^dbg interact ref (\d+) auto path$', text)
        if m and int(m.group(1)) in MILO_DOORS:
            ref = int(m.group(1))
            oid, room, at, behind = MILO_DOORS[ref]
            g['map'] = behind
            return ['interact: start: door %s, reference %d, base; by auto, over the path grid' % (oid, ref),
                    'interact: done: door used: %s (reference %d); at map %s, Interior, cell "%s", local 0 0 0, facing '
                    'S; %s' % (oid, ref, behind, ROOMS[behind], self.how(ref))]
        if m and int(m.group(1)) == CANTON_DOOR:
            g['map'] = self.canton
            return ['interact: start: door ex_vivec_door, reference %d, base; by auto, over the path grid' % CANTON_DOOR,
                    'interact: done: door used: ex_vivec_door (reference %d); at map %s, Exterior, cell 4,-13 (Ascadian '
                    'Isles Region), local %s, global %s, facing S 180 P:0; %s' % (
                        CANTON_DOOR, self.canton, CANTON_AT[0], CANTON_AT[1], self.how(CANTON_DOOR))]
        if m and int(m.group(1)) == AMAYA_NOTE_REF:
            g['screen'] = 'book'
            return ['interact: start: book bk_notetoamaya, reference %d, base; by auto, over the path grid' %
                    AMAYA_NOTE_REF] + a2_4('A2_4_MiloGone', 10, 'I found her note to Amaya.') + [
                'interact: done: book opened: bk_notetoamaya (reference %d); at %s; full gameplay; route straight' % (
                    AMAYA_NOTE_REF, self.place(AMAYA_NOTE_REF))]
        if text == 'dbg reader status':
            return [NOTE_OPEN if g['screen'] == 'book' else 'reader: closed']
        if text == 'dbg reader take':
            if g['screen'] != 'book':
                return ['reader: take: FAILED: no book or scroll is open']
            g['screen'] = 'game'
            return list(NOTE_TAKEN)
        if text == 'dbg goto ref %d auto path' % ALVELA_REF:
            kind, oid, mp, cell, region, local, glob = PLACES[ALVELA_REF]
            g['map'] = self.canton
            return ['goto: start: %s %s, reference %d, base, Exterior cell %s at global %s; by auto, over the path '
                    'grid' % (kind, oid, ALVELA_REF, cell, glob),
                    'goto: done: reached: %s faced, 40 from the eye (use reach 48); at %s; teleport-assisted; route '
                    'teleport fallback (no route on the path grid: the target\'s part of it is not joined to the '
                    'player\'s)' % (oid, self.place(ALVELA_REF))]
        return super().command(text, n)


FREED = 'quests/main/from_ministry_key_to_milo_freed'
FREED_STEPS = 197      # tools/macro_library.py expands it to that many steps (each until's body once); 193
                       # with the scrolls cast by dbg cast now
# the Ministry of Truth's rooms as the build ships them (tools/quest_ladder.py room_map), and its doors walked
# (Morrowind.esm): the door's object, the map it stands in, its place there, the map behind it and the arrival there
ROOMS['vpi000'] = 'Ministry of Truth, Hall of Processing'
ROOMS['vpi001'] = 'Ministry of Truth, Holding Cells'
ROOMS['vpi002'] = 'Ministry of Truth, Prison Keep'
MEHRA_REF, BACK_DOOR, KEEP_DOOR, CELL_DOOR = 294923, 117273, 383366, 383610
FREED_DOORS = {BACK_DOOR: ('ex_velothi_loaddoor_02', CANTON_MAP, '-564 -1854 908', 'vpi000', '4 -3480 89'),
               KEEP_DOOR: ('door_cavern_doors10', 'vpi000', '-62 -3232 608', 'vpi002', '-2 -68 90'),
               CELL_DOOR: ('ex_velothicave_door_03', 'vpi002', '-536 -2140 -366', 'vpi001', '-1157 -606 182')}
LOCKED = {KEEP_DOOR: 10, CELL_DOOR: 15}     # the inner doors' lock levels (their keys are never carried)
# Mehra Milo in her cell (Caius's orders moved her there, rung 27: PLACES keeps her first place, the Library of Vivec)
MEHRA_CELL = ('person', 'mehra milo', 'vpi001', None, None, '-680 -363 88', None)
SCROLLS = {'sc_ondusisunhinging': "Scroll of Ondusi's Unhinging",
           'sc_divineintervention': 'Scroll of Divine Intervention',
           'sc_mark': 'Scroll of Mark', 'sc_leaguestep': 'Scroll of Leaguestep'}
# the waypoint run from ministry_key: Mehra Milo's topic by its link (a scroll carried) and its Continue (Choice 1),
# goodbye
FREED_TALKS = (
    ('Divine Intervention scrolls', 1345913876324724030, []),
    ('Divine Intervention scrolls', 133612291843529903,
     ['Event: Item removed (id: sc_divineintervention, count 1, now 1)'] +
     a2_4('A2_4_MiloGone', 20, 'Mehra Milo took a Divine Intervention scroll for her escape.')),
    (None, -1, []),
)


class FreedRun(MinistryRun):
    """MinistryRun through the Ministry of Truth: a door walked to (dbg goto ... auto path) is reached with the focus on
    it; a locked one refuses its use (dbg interact) until an Open scroll was cast at it (aw_magic select, then dbg cast
    now: the game's notice, then the scroll's use line); an Invisibility potion drunk (aw_inventory use); the Divine
    Intervention scroll takes the player to Ebonheart (CANTON's map), after dbg mark spell said where. SHUT: the doors
    an Open scroll leaves locked (no notice); FLOWN the doors the walk reaches by the teleport fallback."""

    def __init__(self, shut=(), **kw):
        super().__init__(**kw)
        self.shut, self.focus, self.selected, self.unlocked = set(shut), None, None, set()

    def door_at(self, ref):
        oid, mp, at, behind, arrive = FREED_DOORS[ref]
        if mp == CANTON_MAP:
            return 'map %s, Exterior, cell 3,-13 (Ascadian Isles Region), local %s, facing W' % (self.canton, at)
        return 'map %s, Interior, cell "%s", local %s, facing S' % (mp, ROOMS[mp], at)

    def command(self, text, n):
        g = self.game
        m = re.match(r'^dbg (goto|interact) ref (\d+) auto path$', text)
        if m and int(m.group(2)) in FREED_DOORS:
            verb, ref = m.group(1), int(m.group(2))
            oid, mp, at, behind, arrive = FREED_DOORS[ref]
            start = '%s: start: door %s, reference %d, base; by auto, over the path grid' % (verb, oid, ref)
            if verb == 'goto':
                self.focus = ref
                return [start, 'goto: done: reached: %s faced, 40 from the eye (use reach 48); at %s; %s' % (
                    oid, self.door_at(ref), self.how(ref))]
            if ref in LOCKED and ref not in self.unlocked:
                return [start, 'interact: done: failed: refused: %s is locked (level %d) and stayed shut; at %s; full '
                        'gameplay; route straight' % (oid, LOCKED[ref], self.door_at(ref))]
            g['map'], self.focus = behind, None
            return [start, 'interact: done: door used: %s (reference %d); at map %s, Interior, cell "%s", local %s, '
                    'facing S; %s' % (oid, ref, behind, ROOMS[behind], arrive, self.how(ref))]
        m = re.match(r'^aw_inventory use "(p_invisibility_[es])"$', text)
        if m:   # engine/aga/src/aw_alchemy.c: the diagnostic use's line (the Exclusive or, since v0.0.75, the Standard)
            have = g['items'].get(m.group(1), 0)
            if have < 1:
                return ['Diagnostic use refused: not carried.']
            g['items'][m.group(1)] = have - 1
            return ['DIAGNOSTIC use %s: done.' % m.group(1),
                    'Event: Item removed (id: %s, count 1, now %d)' % (m.group(1), have - 1)]
        m = re.match(r'^aw_magic select (\S+)$', text)
        if m:   # engine/aga/src/aw_icons.c AW_MagicCommand
            if m.group(1) not in SCROLLS or g['items'].get(m.group(1), 0) < 1:
                return ['Cannot select that: not an owned Cast Once / Cast When Used item.']
            self.selected = m.group(1)
            return ['Selected magic item: %s.' % SCROLLS[self.selected]]
        if text == 'dbg cast now':   # engine/aga/src/aw_cast.c use_item: the effects land, then its line
            oid = self.selected
            if not oid or g['items'].get(oid, 0) < 1:
                return []
            g['items'][oid] -= 1
            out = []
            if oid == 'sc_ondusisunhinging' and self.focus in LOCKED and self.focus not in self.shut:
                self.unlocked.add(self.focus)
                out.append('Event: Message box notice (by the engine; no buttons, a timed notice; at %s; text: Your '
                           'spell has unlocked its target.)' % self.door_at(self.focus))
            if oid == 'sc_divineintervention':
                g['map'] = self.canton
            return out + ['Used %s (cast once): 1 effects, %d left.' % (SCROLLS[oid], g['items'][oid])]
        if text == 'dbg interact ref %d walk path' % MEHRA_REF:   # her cell, for this call only
            # engine/aga/src/aw_interact.c command: a person a script moved is sought where her change row puts her
            # (DBG-INTERACT-MOVED-ACTOR-HOME-PLACEMENT-75), after the start line that names her placement
            held, PLACES[MEHRA_REF] = PLACES[MEHRA_REF], MEHRA_CELL
            try:
                out = super().command(text, n)
            finally:
                PLACES[MEHRA_REF] = held
            return out[:1] + ['interact: mehra milo was moved by a script: sought where it stands now, in the scene in '
                              'play (vpi001) at local -680 -363 88; its placement is not used'] + out[1:]
        if text == 'dbg mark spell':   # engine/aga/src/aw_spellmark.c AW_SpellInterventionReport
            return ['The game\'s mark (the Mark spell): none.',
                    'Divine Intervention from INT 2077 ministry of truth, holding cells by the room\'s doors: to '
                    'Ebonheart (marker 270726, map global 8703.1 -100602.0 1383.6, facing 90.0).',
                    'Almsivi Intervention from INT 2077 ministry of truth, holding cells by the room\'s doors: to '
                    'Vivec, Temple (marker 270725, map global 32878.6 -99093.0 1167.6, facing 0.0).']
        return super().command(text, n)


HOLAMAYAN = 'quests/main/from_milo_freed_to_holamayan'
HOLAMAYAN_STEPS = 193     # tools/macro_library.py expands it to that many steps (each until's body once)
# Holamayan Monastery as the build ships it (tools/quest_ladder.py room_map), and the rung's places (Morrowind.esm):
# Blatta Hateria on the East Docks of Ebonheart, Vevrana Aryon on the island's dock, the portal's door behind its shield
ROOMS['ri2b39324e8f'] = 'Holamayan Monastery'
BLATTA_REF, VEVRANA_REF, PORTAL_REF = 294907, 295992, 185886
PLACES[BLATTA_REF] = ('person', 'blatta hateria', CANTON_MAP, '2,-13', 'Ascadian Isles Region', '-3049 -2289 22',
                      '20570 -101315 86')
PLACES[VEVRANA_REF] = ('person', 'vevrana aryon', 'vf2419', '19,-5', "Azura's Coast Region", '145 225 25',
                       '160324 -35966 99')
PLACES[PORTAL_REF] = ('door', 'ex_velothi_loaddoor_01', 'vf2420', '19,-4', "Azura's Coast Region", '-160 -407 519',
                      '159106 -30298 2077')
# the marks of the run up the island (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): the saltrice on the west shore (cell 19,-5),
# the stoneflower over the map border and the kreshweed at the plateau's edge (cell 19,-4), the shield beyond it
SHORE_REF, SLOPE_REF, HEAD_REF = 185922, 288336, 185901
PLACES[SHORE_REF] = ('container', 'flora_saltrice_01', 'vf2419', '19,-5', "Azura's Coast Region", '-764 459 7',
                     '156686 -35029 27')
PLACES[SLOPE_REF] = ('container', 'flora_stoneflower_01', 'vf2420', '19,-4', "Azura's Coast Region", '-426 -722 429',
                     '158038 -31561 1718')
PLACES[HEAD_REF] = ('container', 'flora_kreshweed_01', 'vf2420', '19,-4', "Azura's Coast Region", '-198 -740 519',
                    '158953 -31630 2078')
# the travel menu her Travel row opens (engine/aga/src/aw_scene.c travel_command), and its ride: the image's travel
# table's 38 gold before the barter, as she asks it (ride(); BOAT_FARE)
BOAT_FARE = ride('blatta hateria', 38)
BOAT_ROW = 'travel: row 1: "Azura\'s Coast Region" (map vf2419), %d gold, 9 hours' % BOAT_FARE
BOAT_RIDE = ('travel: ride: done: "Azura\'s Coast Region" (map vf2419), %d gold paid, 9 hours: the arrival loads'
             % BOAT_FARE)
# the waypoint run from milo_freed: Blatta Hateria's "know you" and "go fishing" (links), its Yes (Choice 1); her Travel
# row is a service step, not a topic; Vevrana Aryon's goodbye
HOLA_TALKS = (
    ('know you', 1729619450435728325, []),
    ('go fishing', 2403323401419630561, []),
    ('go fishing', 2819428756258831443, a2_4('A2_4_Milo_hola_go', 1, 'Blatta Hateria will take me to Holamayan.')),
    (None, -1, []),
)


class HolamayanRun(FreedRun):
    """FreedRun on the way to Holamayan: Blatta Hateria's Travel row (dbg autodialogue guided service:travel) is chosen
    and closes her conversation, or her Service Refusal refuses it while A2_4_Milo_hola_go is under 1; the travel menu it
    opens is listed and ridden by dbg travel (the fare off the gold, the clock on by the hours, the dock's map); the
    walk to her and the run up to the head of the path (three legs, the second over the map border) are the model's
    walk and run (MadeRun.walked, ran), never a teleport; Vevrana Aryon's greeting sets A2_4_MiloGone 22 as her
    window opens; dbg rest 1 is the window's own rest of an hour, and dbg time reads the clock; waitfor clock holds once
    the clock has run to the time (the game plays on 30 minutes of the clock a minute; HELD: the clock held, as dbg
    daynight off holds it); the portal's door takes the player into the monastery while its shield stands open (over 6
    and under 8, or over 18 and under 20), otherwise it is out of reach. CLOCK: the clock at the save, in minutes from
    the first day's midnight; DUE: the rest after which the level-up box opens (its coins and OK placed with the
    pointer, as the run's levelup handler places them)."""

    # the travel menu's owner, its row, its ride, the map, the fare
    BOAT = ('Blatta Hateria', BOAT_ROW, BOAT_RIDE, 'vf2419', BOAT_FARE)

    def __init__(self, clock=(2 * 24 + 14) * 60 + 20, due=None, held=False, **kw):
        super().__init__(**kw)
        self.clock, self.due, self.held, self.rests, self.level, self.pointer = clock, due, held, 0, 3, None

    def date(self):   # aw_questbook.c AW_DateText, the rest window's form
        day, minute = divmod(self.clock, 1440)
        hour = minute // 60
        return '%d Last Seed (Day %d) %d %s' % (15 + day, day + 1, hour % 12 or 12, 'p.m.' if hour >= 12 else 'a.m.')

    def open(self):   # HolamayanCover: BeOpen over 6 and under 8, or over 18 and under 20
        hour = self.clock % 1440 / 60.0
        return 6 < hour < 8 or 18 < hour < 20

    def command(self, text, n):
        g = self.game
        if text == 'dbg autodialogue guided service:travel':
            out = ['Autodialogue: guided, 1 step: service:travel',
                   'Autodialogue: conversation open (%s), generation 2' % g['speaker']]
            if g['journal'].get('A2_4_Milo_hola_go', 0) < 1:
                return out + ['Autodialogue: done: FAILED step 1/1 service:travel: WRONG OUTCOME: refused by the '
                              'speaker\'s Service Refusal, INFO entry 12930289901453217560']
            g['screen'] = 'menu'
            return out + ['Autodialogue step 1/1 service:travel: OK: service "Travel" chosen, the conversation closed, '
                          'generation 3', 'Autodialogue: done: OK (1 step, %s)' % g['speaker']]
        owner, row, done, arrive, fare = self.BOAT
        if text == 'dbg travel status':
            if g['screen'] != 'menu':
                return ['travel: closed']
            return ['travel: open: Travel: %s, 1 destination, gold %d, row 1 selected'
                    % (owner, g['items'].get('gold_001', 0)), row, 'travel: row 2: Cancel']
        if text == 'dbg travel ride 1':
            if g['screen'] != 'menu':
                return ['travel: ride: FAILED: the travel menu is not open']
            gold = g['items'].get('gold_001', 0)
            if gold < fare:
                return ['travel: ride: FAILED: "%s": You do not have enough gold.' % row.split('"')[1]]
            g['items']['gold_001'] = gold - fare
            g.update(screen='game', map=arrive)
            self.clock += 9 * 60
            return [done]
        if text == 'dbg interact ref %d auto path' % VEVRANA_REF:
            g.update(screen='dialogue', speaker='Vevrana Aryon')
            return ['interact: start: person vevrana aryon, reference %d, base, Exterior cell 19,-5 at global 160324 '
                    '-35966 99; by auto, over the path grid' % VEVRANA_REF] + \
                a2_4('A2_4_MiloGone', 22, 'The portal of Holamayan opens only at dusk and dawn.') + \
                ['interact: done: dialogue opened: vevrana aryon (Vevrana Aryon, disposition 50); at %s; full gameplay; '
                 'route straight' % self.place(VEVRANA_REF)]
        if text == 'dbg interact ref %d auto path' % PORTAL_REF:
            start = 'interact: start: door ex_velothi_loaddoor_01, reference %d, base; by auto, over the path grid' % \
                PORTAL_REF
            if not self.open():
                return [start, 'interact: done: failed: out of reach: ex_velothi_loaddoor_01 behind its shield; at %s; '
                               'full gameplay; route straight' % self.place(PORTAL_REF)]
            g['map'] = 'ri2b39324e8f'
            return [start, 'interact: done: door used: ex_velothi_loaddoor_01 (reference %d); at map ri2b39324e8f, '
                           'Interior, cell "Holamayan Monastery", local 21 -605 -423, facing N; %s' % (
                               PORTAL_REF, self.how(PORTAL_REF))]
        if text == 'dbg time':   # aw_wait.c report_time
            day, minute = divmod(self.clock, 1440)
            return ['Time %02d:%02d, %d Last Seed, 3E 427 (%02d/08/427, day/month/year)' % (
                minute // 60, minute % 60, 15 + day, 15 + day)]
        if text == 'dbg rest 1':   # aw_wait.c debug_start, rest_end_line, debug_report
            out = ['dbg rest 1: resting 1 hour from %s; before: health 80/80, magicka 40/40, fatigue 150/200'
                   % self.date()]
            self.clock += 60
            self.rests += 1
            due = self.due == self.rests
            if due:
                g['screen'] = 'levelup'
            return out + ['rest: ended: %s; at %s' % (
                'the level-up box after a full rest of 1 hour' if due else 'a full rest of 1 hour, no level-up box',
                self.place(PORTAL_REF)),
                'dbg rest: after: health 80/80, magicka 40/40, fatigue 160/200; 1 of 1 hours passed; now %s; 30 frames, '
                '30 of them asleep (GetPCSleep 1)%s' % (self.date(), '; the level-up box opened' if due else ''),
                'sleep scripts: WakeUpPC 0, placements 0 during the hours',
                'dbg rest: OK (kind: full gameplay: the rest window\'s own code, its clicks skipped)']
        m = re.match(r'^dbg pointer (to (\d+) (\d+)|down|up)$', text)
        if m and g['screen'] == 'levelup':   # aw_levelup.c: three coins, then the OK at 258 185
            if m.group(2):
                self.pointer = (int(m.group(2)), int(m.group(3)))
                return ['Pointer injected move 0 0', 'Pointer at %d %d (window open, key_dest 2)' % self.pointer]
            if m.group(1) == 'down' and self.pointer == (258, 185):
                self.level += 1
                g['screen'] = 'game'
                return ['Pointer injected press', 'Level up: level %d, health 65/65.' % self.level]
            return ['Pointer injected %s' % ('press' if m.group(1) == 'down' else 'release')]
        if text == 'dbg levelup':
            return ['Level %d, level progress %d/10' % (self.level, 6 if self.level == 3 else 0)]
        return super().command(text, n)

    def condition(self, cond, out):
        c = re.sub(r' timeout [0-9.]+$', '', cond)
        if c.startswith('clock '):   # aw_exec.c: the clock run to the time within the wait (2 s a minute)
            h, mi = map(int, c.split()[1].split(':'))
            wait = float(re.search(r' timeout ([0-9.]+)$', cond).group(1)) / 2
            ahead = (h * 60 + mi - self.clock) % 1440
            if not self.held and ahead <= wait:
                self.clock += ahead
                return True, 'the game\'s clock %02d:%02d' % (h, mi)
            if not self.held:
                self.clock += int(wait)
            return False, 'the game\'s clock %02d:%02d' % (self.clock % 1440 // 60, self.clock % 60)
        return super().condition(cond, out)


PROPHECIES = 'quests/main/from_holamayan_to_prophecies'
PROPHECIES_STEPS = 80     # tools/macro_library.py expands it to that many steps
GILVAS_REF = 472806
PLACES[GILVAS_REF] = ('person', 'gilvas barelo', 'ri2b39324e8f', None, None, '1099 397 -610', None)
COPIES = ['Event: Item added (id: bk_thelostprophecy, count 1, now 1)',
          'Event: Item added (id: bk_thesevencurses, count 1, now 1)',
          "Event: Item added (id: bk_kagrenac'stools, count 1, now 1)"]
# the waypoint run from holamayan: Gilvas Barelo's lost prophecies (a topic: his greeting names none) and its Continue
# (Choice 1: the entries 50 and 49, then the three copies, as its result script runs them), goodbye
PROPHECY_TALKS = (
    ('lost prophecies', 2503712409524725855, []),
    ('lost prophecies', 1989213207236428662,
     a2_4('A2_4_MiloGone', 50, 'Gilvas Barelo gave me the two prophecies.') +
     a2_4('A2_4_MiloGone', 49, 'Gilvas Barelo gave me a document on the tools.') + COPIES),
    (None, -1, []),
)


class ProphecyRun(HolamayanRun):
    """HolamayanRun inside the monastery, where the journal keeps its highest index: an entry below it is dated and
    noticed but never lowers the stage (engine/aga/src/aw_mwhost.c host_journal_set, aw_jhist.c)."""

    def events(self, out):
        for x in out:
            m = re.match(r'^Event: Journal updated \(id: (\S+), index (\d+)\)', x)
            if m:
                q = m.group(1)
                self.game['journal'][q] = max(int(m.group(2)), self.game['journal'].get(q, 0))
        super().events([x for x in out if not x.startswith('Event: Journal updated ')])


BACK = 'quests/main/from_prophecies_to_ebonheart_back'
BACK_STEPS = 178     # tools/macro_library.py expands it to that many steps (each until's body once)
EXIT_REF = 472810    # the monastery's door out, and where it sets the player down (Morrowind.esm DODT)
EXIT_AT = 'map vf2420, Exterior, cell 19,-4 (Azura\'s Coast Region), local 3452 2247 2073, global 159100 -30521 2073'
# Vevrana Aryon's travel menu (engine/aga/src/aw_scene.c travel_command), and its ride: the travel table's 38 gold
# before the barter, as she asks it (ride(); BACK_FARE)
BACK_FARE = ride('vevrana aryon', 38)
BACK_ROW = 'travel: row 1: "Ebonheart" (map vivec_city), %d gold, 9 hours' % BACK_FARE
BACK_RIDE = 'travel: ride: done: "Ebonheart" (map vivec_city), %d gold paid, 9 hours: the arrival loads' % BACK_FARE
# the waypoint run from prophecies: Vevrana Aryon's return to Vivec (a link of her greeting) and its Yes (Choice 1); her
# Travel row is a service step, not a topic
BACK_TALKS = (
    ('return to Vivec', 4809240791970322821, []),
    ('return to Vivec', 2799136892859529576, []),
)


class BackRun(ProphecyRun):
    """ProphecyRun on the way back: dbg wait 1 in the monastery is the window's own Wait (its cell forbids sleep, so dbg
    rest is refused there); the monastery's door sets the player down outside at the head of the path; the run down to
    Vevrana Aryon (four legs, the third over the map border) is the model's run (MadeRun.ran), never a teleport; her
    greeting sets no index; her travel menu holds Ebonheart. The clock
    at the save: the morning after the portal (CLOCK, in minutes from the first day's midnight)."""

    BOAT = ('Vevrana Aryon', BACK_ROW, BACK_RIDE, CANTON_MAP, BACK_FARE)

    def __init__(self, clock=(2 * 24 + 8) * 60 + 10, **kw):
        super().__init__(clock=clock, **kw)

    def command(self, text, n):
        g = self.game
        monastery = g['map'] == 'ri2b39324e8f'
        if text in ('dbg rest 1', 'dbg wait 1') and monastery:   # aw_wait.c debug_start, debug_report
            if text == 'dbg rest 1':
                return ['dbg rest: REFUSED: You are not allowed to sleep here. (the window offers only Wait here: dbg '
                        'wait waits)']
            out = ['dbg wait 1: waiting 1 hour from %s; before: health 80/80, magicka 40/40, fatigue 150/200'
                   % self.date()]
            self.clock += 60
            return out + ['rest: ended: a full wait of 1 hour; at map ri2b39324e8f, Interior, cell "Holamayan '
                          'Monastery", local 1099 397 -610, facing E',
                          'dbg wait: after: health 80/80, magicka 40/40, fatigue 160/200; 1 of 1 hours passed; now %s; '
                          '30 frames, 0 of them asleep (GetPCSleep 1)' % self.date(),
                          'sleep scripts: WakeUpPC 0, placements 0 during the hours',
                          'dbg wait: OK (kind: full gameplay: the rest window\'s own code, its clicks skipped)']
        if text == 'dbg interact ref %d auto path' % EXIT_REF:
            g['map'] = 'vf2420'
            return ['interact: start: door in_velothismall_ndoor_01, reference %d, base; by auto, over the path grid'
                    % EXIT_REF,
                    'interact: done: door used: in_velothismall_ndoor_01 (reference %d); at %s, facing S; %s' % (
                        EXIT_REF, EXIT_AT, self.how(EXIT_REF))]
        if text == 'dbg interact ref %d auto path' % VEVRANA_REF:
            g.update(screen='dialogue', speaker='Vevrana Aryon')
            return ['interact: start: person vevrana aryon, reference %d, base, Exterior cell 19,-5 at global 160324 '
                    '-35966 99; by auto, over the path grid' % VEVRANA_REF,
                    'interact: done: dialogue opened: vevrana aryon (Vevrana Aryon, disposition 50); at %s; full '
                    'gameplay; route straight' % self.place(VEVRANA_REF)]
        return super().command(text, n)


TOLD = 'quests/main/from_ebonheart_back_to_prophecies_told'
TOLD_STEPS = 322     # tools/macro_library.py expands it to that many steps (each until's body once)
# the rooms of the way north as the build ships them (tools/quest_ladder.py room_map), and its doors (Morrowind.esm;
# the image's door banks): the door's object, the map it stands in, its place there, the map behind it and the arrival
ROOMS['vqi008'] = 'Vivec, Foreign Quarter Plaza'
ROOMS['vqi013'] = 'Vivec, Guild of Mages'
ROOMS['ride87a1e2dc'] = 'Ald-ruhn, Guild of Mages'
CANTON_TOP, PLAZA_DOOR, GUILD_EXIT, YURT_DOOR = 466163, 466268, 183484, 129902
FLACASSIA_REF, NAVAM_REF = 214969, 8161
TOLD_DOORS = {
    CANTON_TOP: ('Ex_V_cantondoor_01', CANTON_MAP, '-1088 3104 863', 'vqi008',
                 'Interior, cell "Vivec, Foreign Quarter Plaza", local -1474 134 392'),
    PLAZA_DOOR: ('ex_velothi_loaddoor_01', 'vqi008', '-823 491 323', 'vqi013',
                 'Interior, cell "Vivec, Guild of Mages", local 1 157 -100'),
    GUILD_EXIT: ('in_redoran_hut_door_01', 'ride87a1e2dc', '-514 -175 16', 'vf0877',
                 'Exterior, cell -2,6 (Ashlands Region), local 1582 3950 2304, global -14802 53102 2304')}
for _ref, (_oid, _room, _at, _behind, _arrive) in TOLD_DOORS.items():
    PLACES[_ref] = ('door', _oid, _room, None, None, _at, None)
# the canton top's door stands in the open world (walked to since v0.0.75; local: the master less the map's centre,
# quartered)
PLACES[CANTON_TOP] = ('door', 'Ex_V_cantondoor_01', CANTON_MAP, '3,-10', 'Ascadian Isles Region', '-1088 3104 863',
                      '28416 -79744 3452')
PLACES[FLACASSIA_REF] = ('person', 'flacassia fauseius', 'vqi013', None, None, '97 1433 -479', None)
# the canton's road since v0.0.75 (Morrowind.esm): a run out of Ebonheart over its north bridge to the meadow, a run along
# the shore to the land end of the Foreign Quarter's bridge, where Vivec's path grid starts (local: the master less the
# map's centre, quartered)
MEADOW_REF, KANET_REF = 478311, 478266
PLACES[MEADOW_REF] = ('container', 'flora_willow_flower_01', CANTON_MAP, '2,-12', 'Ascadian Isles Region',
                      '-3369 -1001 125', '19291 -96164 500')
PLACES[KANET_REF] = ('container', 'flora_gold_kanet_02', CANTON_MAP, '2,-11', 'Ascadian Isles Region',
                     '-3774 1540 80', '17671 -86000 321')
PLACES[NAVAM_REF] = ('person', 'navam veran', 'vf0801', '-3,6', 'Ashlands Region', '706 381 694',
                     '-17655 54770 2775')
# the travel menus their Travel rows open (the image's travel table: destination, map, gold before the barter, hours;
# the menu shows each fare as the speaker asks it, ride())
RIDES = {'Flacassia Fauseius': (('Ald-ruhn, Guild of Mages', 'ride87a1e2dc', 10, 0),
                                ('Balmora, Guild of Mages', 'bmmages', 10, 0),
                                ("Sadrith Mora, Wolverine Hall: Mage's Guild", 'rib0a7ba650e', 10, 0),
                                ('Caldera, Guild of Mages', 'ri57c6758922', 10, 0)),
         'Navam Veran': (('Balmora', 'balmora', 18, 4), ('Khuul', 'vf0267', 23, 5), ('Maar Gan', 'vf0810', 11, 2),
                         ('Gnisis', 'vf0133', 19, 4))}
TOLD_RIDES = ['dbg autodialogue guided service:travel', 'dbg travel status', 'dbg travel ride ald-ruhn guild of mages',
              'waitfor map ride87a1e2dc timeout 300', 'dbg autodialogue guided service:travel', 'dbg travel status',
              'dbg travel ride khuul', 'waitfor map vf0267 timeout 300']
REPUTATION = 'Event: Reputation changed (now 1, was 0)'
# the waypoint run from ebonheart_back: Nibani Maesa's lost prophecies (a link of her greeting), goodbye; the guide's and
# the caravaner's Travel rows are service steps, not topics
TOLD_TALKS = (
    ('lost prophecies', 1756732638309928813, [REPUTATION] + a2_4(
        'A2_6_Incarnate', 1, 'I told Nibani Maesa of the lost prophecies, and what Gilvas Barelo said about them.')),
    (None, -1, []),
)


class ToldRun(BackRun):
    """BackRun on the way north: the canton's top door, the Plaza's door to the Mages Guild and the Ald-ruhn guild's door
    out (dbg interact ... auto path) load the map behind them; the guild guide's and the caravaner's travel menus list
    their rows and ride the one named (dbg travel ride WORDS: its letters and digits, as aw_travel_rules.c
    AW_TravelPick compares them); the caravaner and the yurt's door in the camp run to over the map borders (FLOWN:
    none by default since v0.0.75, up to v0.0.74 the canton's top and the yurt's door)."""

    def __init__(self, clock=(3 * 24 + 4) * 60 + 20, flown=(), **kw):
        super().__init__(clock=clock, flown=flown, **kw)

    def command(self, text, n):
        g = self.game
        m = re.match(r'^dbg interact ref (\d+) auto path$', text)
        if m and int(m.group(1)) in TOLD_DOORS:
            ref = int(m.group(1))
            oid, room, at, behind, arrive = TOLD_DOORS[ref]
            g['map'] = behind
            return ['interact: start: door %s, reference %d, base; by auto, over the path grid' % (oid, ref),
                    'interact: done: door used: %s (reference %d); at map %s, %s, facing S; %s' % (
                        oid, ref, behind, arrive, self.how(ref))]
        rows = RIDES.get(g.get('speaker'))
        if text == 'dbg travel status' and rows:   # aw_scene.c travel_command
            if g['screen'] != 'menu':
                return ['travel: closed']
            return ['travel: open: Travel: %s, %d destinations, gold %d, row 1 selected' % (
                g['speaker'], len(rows), g['items'].get('gold_001', 0))] + [
                'travel: row %d: "%s" (map %s), %d gold, %d hour%s' % (
                    i, label, mp, self.price(g['speaker'], price, True), hours, '' if hours == 1 else 's')
                for i, (label, mp, price, hours) in enumerate(rows, 1)] + ['travel: row %d: Cancel' % (len(rows) + 1)]
        m = re.match(r'^dbg travel ride (.+)$', text)
        if m and rows:
            if g['screen'] != 'menu':
                return ['travel: ride: FAILED: the travel menu is not open']
            want = re.sub(r'[^a-z0-9]', '', m.group(1).lower())
            pick = [r for r in rows if re.sub(r'[^a-z0-9]', '', r[0].lower()) == want]
            if not pick:
                return ['travel: ride: FAILED: no destination "%s" among the menu\'s %d (dbg travel status lists them)'
                        % (m.group(1), len(rows))]
            label, mp, price, hours = pick[0]
            price = self.price(g['speaker'], price, True)   # the menu's fare: the master's, as the speaker asks it
            gold = g['items'].get('gold_001', 0)
            if gold < price:
                return ['travel: ride: FAILED: "%s": You do not have enough gold.' % label]
            g['items']['gold_001'] = gold - price
            g.update(screen='game', map=mp)
            self.clock += hours * 60
            return ['travel: ride: done: "%s" (map %s), %d gold paid, %d hour%s: the arrival loads' % (
                label, mp, price, hours, '' if hours == 1 else 's')]
        return super().command(text, n)


KOGORUHN = 'quests/main/from_prophecies_told_to_kogoruhn_orders'
KOGORUHN_STEPS = 190   # tools/macro_library.py expands it to that many steps (each until's body once)
WISE_EXIT, ASHKHAN_DOOR = 130027, 124311
GETLOCAL_NIBANI = 'dbg mwscript call getlocal %d' % NIBANI_REF
# the waypoint run from prophecies_told: Nibani Maesa's judgement (a link of her greeting, two Choices), goodbye; Sul-Matuul's
# third trial (a link of his greeting, two Choices), goodbye
KOGORUHN_TALKS = (
    ('My judgement', 2300511018106117836, []),
    ('My judgement', 2528812312292411884, []),
    ('My judgement', 2252210634255823777, a2_4('A2_6_Incarnate', 5, 'Nibani Maesa judged that I have passed the second '
                                                                     'trial.')),
    (None, -1, []),
    ('Third trial', 6083324482612425094, []),
    ('Third trial', 24551220402436128428, []),
    ('Third trial', 3220269021649926963, a2_4('A2_6_Incarnate', 10, 'Sul-Matuul sent me to Kogoruhn for three '
                                                                    'tokens.')),
    (None, -1, []),
)


class KogoruhnRun(ToldRun):
    """ToldRun in the Urshilaku camp: dbg wait 24 in the Wise Woman's yurt is the window's own Wait (its cell forbids
    sleep), the clock on by a day; Nibani Maesa's script NibaniMaesa runs over the hours, so after each wait its local 0
    (currentDay) holds the new Day (the day of the month) and its count of days goes up by one; dbg mwscript call
    getlocal reads that local 0; her judgement's link is in her greeting only once the count is 2 or more (DAYS: the
    count at the save); the yurts' doors and the walk across the camp as CampRun has them, walked (FLOWN: none)."""

    def __init__(self, clock=(3 * 24 + 10) * 60 + 20, flown=(), days=1, **kw):
        super().__init__(clock=clock, flown=flown, **kw)
        self.current, self.days = 15 + self.clock // 1440, days

    def command(self, text, n):
        g = self.game
        if text == 'dbg wait 24' and g['map'] == 'rieaf921f000':   # aw_wait.c debug_start, rest_end_line, debug_report
            out = ['dbg wait 24: waiting 24 hours from %s; before: health 80/80, magicka 40/40, fatigue 150/200'
                   % self.date()]
            self.clock += 24 * 60
            if self.current != 15 + self.clock // 1440:   # NibaniMaesa: currentDay != Day
                self.current, self.days = 15 + self.clock // 1440, self.days + 1
            return out + ['rest: ended: a full wait of 24 hours; at map rieaf921f000, Interior, cell "Urshilaku Camp, '
                          'Wise Woman\'s Yurt", local 40 210 -150, facing E',
                          'dbg wait: after: health 80/80, magicka 40/40, fatigue 200/200; 24 of 24 hours passed; now %s; '
                          '720 frames, 0 of them asleep (GetPCSleep 1)' % self.date(),
                          'sleep scripts: WakeUpPC 0, placements 0 during the hours',
                          'dbg wait: OK (kind: full gameplay: the rest window\'s own code, its clicks skipped)']
        if text == GETLOCAL_NIBANI:   # aw_mwhost.c, call getlocal: local 0 of the reference's script
            return ['dbg mwscript call getlocal: ref %d script NibaniMaesa (row 412, 3 locals), local 0 = %d (%d)'
                    % (NIBANI_REF, self.current, self.current)]
        if text == 'dbg autodialogue guided link:my_judgement' and self.days < 2:
            # her greeting under 2 turns the player away (INFO 93897174226030559) and names no judgement
            return ['Autodialogue: guided, 1 step: link:my_judgement',
                    'Autodialogue: conversation open (Nibani Maesa), generation 1',
                    'Autodialogue: done: FAILED step 1/1 link:my_judgement: NOT FOUND: expected link:my_judgement, not in '
                    'the conversation\'s targets (lit: topic:background, button:goodbye) (generation 1, pointer -1 -1)']
        return super().command(text, n)


TOKENS = 'quests/main/from_kogoruhn_orders_to_kogoruhn_cup'
TOKENS_STEPS = 337   # tools/macro_library.py expands it to that many steps (each until's body once); 136 up to
                     # v0.0.74, its one teleported leg from the camp, 243 before the potions were bought in it
# the ruins of Kogoruhn (Morrowind.esm): the door of the Dome of Pollock's Eve in cell 0,14 (frame vf1050), Dagoth Girer
# inside and the two tokens beside him
POLLOCK = 'ri6560f30638'
ROOMS[POLLOCK] = "Kogoruhn, Dome of Pollock's Eve"
POLLOCK_DOOR, GIRER_REF, CUP_REF, WEEPINGS_REF = 129310, 381676, 381682, 381681
TOLD_DOORS[POLLOCK_DOOR] = ('in_strong_vaultdoor00', 'vf1050', '518 256 368', POLLOCK,
                            'Interior, cell "Kogoruhn, Dome of Pollock\'s Eve", local 4096 3648 17344')
PLACES[POLLOCK_DOOR] = ('door', 'in_strong_vaultdoor00', 'vf1050', '0,14', 'Ashlands Region', '518 256 368',
                        '6170 119806 1472')
# the road from the camp since v0.0.75 (Morrowind.esm): seven runs over the open world's map borders to plants and roots
# picked from the master's land (the camp's root over its path grid first), the eighth to the door over the ruins' path
# grid (local: the master quartered, less the map's origin, whose z is 0 on a CHIM frame map: MapOriginTests)
KOGORUHN_ROAD = (129977, 297142, 297031, 296791, 296836, 296823, 296718)
PLACES.update({
    129977: ('container', 'tramaroot_02', 'vf0747', '-4,18', 'Ashlands Region', '980 -790 307', '-24752 148393 1227'),
    297142: ('container', 'flora_rm_scathecraw_01', 'vf0822', '-3,18', 'Ashlands Region', '163 -847 240',
             '-19828 148166 961'),
    297031: ('container', 'tramaroot_01', 'vf0894', '-2,17', 'Ashlands Region', '432 456 205', '-10562 145182 820'),
    296791: ('container', 'flora_rm_scathecraw_01', 'vf0978', '-1,17', 'Ashlands Region', '47 -950 260',
             '-3907 139561 1040'),
    296836: ('container', 'tramaroot_05', 'vf0977', '-1,16', 'Ashlands Region', '697 428 261', '-1309 136882 1043'),
    296823: ('container', 'flora_rm_scathecraw_01', 'vf0977', '-1,16', 'Ashlands Region', '544 23 302',
             '-1922 135258 1208'),
    296718: ('container', 'flora_rm_scathecraw_02', 'vf1051', '0,15', 'Ashlands Region', '378 154 344',
             '5610 127590 1377')})
PLACES[GIRER_REF] = ('creature', 'dagoth girer', POLLOCK, None, None, '4318 4445 17257', None)
PLACES[CUP_REF] = ('item', 'misc_goblet_dagoth', POLLOCK, None, None, '3664 4009 17329', None)
PLACES[WEEPINGS_REF] = ('item', 'ingred_corprus_weepings_01', POLLOCK, None, None, '4069 4444 17255', None)
USES.update({CUP_REF: ['Event: Item added (id: misc_goblet_dagoth, count 1, now 1)'],
             WEEPINGS_REF: ['Event: Item added (id: ingred_corprus_weepings_01, count 1, now 1)']})


def died(oid, ref, killer='player'):
    """dbg events death's lines of a foe's death (engine/aga/src/aw_events.c on_death, then on_player_kill:
    QUEST-VERDICT-FIGHT-KILLER-UNREAD-76): its Death line, and when the player's own blow, shot or spell killed it
    (KILLER 'player') the line that says so; KILLER 'other': another hand (a guard, an ally, a fall), no such line."""
    return ['Event: Death (id: %s, reference %d)' % (oid, ref)] + (
        ['Event: Killed by the player (id: %s, reference %d)' % (oid, ref)] if killer == 'player' else [])


class TokensRun(KogoruhnRun):
    """KogoruhnRun on to Kogoruhn: the Ashkhan's yurt's door out and the camp's doors as CampRun has them (walked);
    Nibani Maesa's Barter page as MadeRun.barter has it (her Restore Health restocking); the door of the Dome of
    Pollock's Eve run to over the open world's map borders and used (FLOWN: none by default since v0.0.75, up to v0.0.74
    that door, by the teleport fallback); Dagoth Girer, who attacks on sight once walked to (or at once on arrival:
    EARLY); dbg fightallhostiles engages him (FOUGHT) and he is read dead after it (DIES), killed by KILLER (died); the
    cup and the weepings taken with the use key as any item."""

    def __init__(self, flown=(), fought=True, dies=True, early=False, killer='player', **kw):
        super().__init__(flown=flown, **kw)
        self.fought, self.dies, self.early, self.dead, self.killer = fought, dies, early, False, killer

    def command(self, text, n):
        g = self.game
        if text == 'dbg interact ref %d auto path' % POLLOCK_DOOR:   # the walk's own way (MadeRun.walked)
            out = super().command(text, n)
            g['hostile'] = self.early and g['map'] == POLLOCK
            return out
        if text.startswith('dbg goto ref %d ' % GIRER_REF):
            out = super().command(text, n)
            g['hostile'] = not self.dead     # the ash ghoul attacks on sight (Fight 90)
            return out
        if text.startswith('dbg fightallhostiles') and g['map'] == POLLOCK and g.get('hostile'):
            g['hostile'] = False
            self.dead = self.dies
            enemy = ['dbg fightallhostiles: enemy 1: Dagoth Girer (reference %d, creature), 120 units away' % GIRER_REF] \
                if self.fought else []
            return enemy + (died('dagoth girer', GIRER_REF, self.killer) if self.dies else []) + [
                'dbg fightallhostiles: OK: all enemies down after 48.0 s: 1 enemy, 1 killed, 0 failed: 33 swings, 24 '
                'hits, 9 misses, 240 health dealt, 70 taken, 1 blocked, 1 heals; once']
        if text == 'dbg pos':
            return ['dbg pos: map %s, Interior, local 4210 4400 17257, facing E 090 P:0' % POLLOCK]
        return super().command(text, n)

    def condition(self, cond, out):
        c = re.sub(r' timeout [0-9.]+$', '', cond)
        if c in ('dead "dagoth girer"', 'alive "dagoth girer"'):
            seen = 'dagoth girer: %s' % ('dead (dead count 1)' if self.dead else 'alive (dead count 0)')
            return self.dead == c.startswith('dead '), seen
        return super().condition(cond, out)


KEY = 'quests/main/from_kogoruhn_cup_to_kogoruhn_key'
KEY_STEPS = 227   # tools/macro_library.py expands it to that many steps (each until's body once); 194 with the
                  # potions given (up to v0.0.74)
# Kogoruhn's upper halls (Morrowind.esm): the Dome of Pollock's Eve's door out, the ruins' door of the Hall of Phisto
# (cell 0,14, frame vf1050), the Hall of Phisto's door down to the Hall of Maki and the Hall of Maki's door to the Vault
# of Aerode, where Dagoth Ulen carries the Lower Kogoruhn Key
PHISTO, MAKI, AERODE = 'rid1c6111857', 'riccdc47555b', 'ri601a4458a7'
ROOMS.update({PHISTO: 'Kogoruhn, Hall of Phisto', MAKI: 'Kogoruhn, Hall of Maki', AERODE: 'Kogoruhn, Vault of Aerode'})
POLLOCK_EXIT, PHISTO_DOOR, MAKI_DOOR, AERODE_DOOR, ULEN_REF = 381677, 129312, 381989, 381972, 382401
BONELORD_REF = 382402   # the bonelord beside him
TOLD_DOORS.update({
    POLLOCK_EXIT: ('in_strong_vaultdoor00', POLLOCK, '4151 3511 17320', 'vf1050',
                   'Exterior, cell 0,14 (Ashlands Region), local 6016 5184 1504, global 6016 119872 1504'),
    PHISTO_DOOR: ('in_strong_vaultdoor00', 'vf1050', '-162 304 368', PHISTO,
                  'Interior, cell "Kogoruhn, Hall of Phisto", local 1056 544 -192'),
    MAKI_DOOR: ('in_strong_vaultdoor00', PHISTO, '1085 -224 -543', MAKI,
                'Interior, cell "Kogoruhn, Hall of Maki", local -256 0 96'),
    AERODE_DOOR: ('in_strong_vaultdoor00', MAKI, '2431 1216 -320', AERODE,
                  'Interior, cell "Kogoruhn, Vault of Aerode", local 3447 2203 13776')})
for _ref in (POLLOCK_EXIT, MAKI_DOOR, AERODE_DOOR):
    _oid, _room, _at, _behind, _arrive = TOLD_DOORS[_ref]
    PLACES[_ref] = ('door', _oid, _room, None, None, _at, None)
PLACES[PHISTO_DOOR] = ('door', 'in_strong_vaultdoor00', 'vf1050', '0,14', 'Ashlands Region', '-162 304 368',
                       '3448 120000 1472')
PLACES[ULEN_REF] = ('creature', 'dagoth ulen', AERODE, None, None, '5046 3491 13699', None)


class KeyRun(KogoruhnRun):
    """KogoruhnRun on down through Kogoruhn: the silver war axe readied; the doors of the Dome of Pollock's Eve, the Hall
    of Phisto and the Hall of Maki walked to (dbg goto ... walk path) and used; the ruins' door of the Hall of Phisto
    walked to over the ruins' path grid and used (dbg interact ... walk path; FLOWN: the doors the walk does not
    reach); Dagoth Ulen, who attacks on sight once walked to (or
    at once on arrival: EARLY); dbg fightallhostiles engages him (FOUGHT) and he is read dead after it (DIES), killed by
    ULEN_KILLER (died); his body searched for the key (LOOTS). COVERED: the bonelord's body lies on his, and the use
    key's focus finds the upper one only, until it is disposed of; BONELORD_DEAD: it fell in the fight too."""

    def __init__(self, flown=(), fought=True, dies=True, early=False, loots=True, ulen_killer='player', covered=False,
                 bonelord_dead=True, **kw):
        super().__init__(flown=flown, **kw)
        self.fought, self.dies, self.early, self.loots, self.dead = fought, dies, early, loots, False
        self.ulen_killer = ulen_killer
        self.covered, self.bonelord_dead, self.bonelord_gone = covered, bonelord_dead, False

    def command(self, text, n):
        g = self.game
        if text == 'dbg ready weapon':
            return ['dbg ready: weapon: OK in 0.6 s (1 step): readied: weapon Silver War Axe (silver war axe)']
        if text == 'dbg interact ref %d auto path' % AERODE_DOOR:
            out = super().command(text, n)
            g['hostile'] = self.early and g['map'] == AERODE
            return out
        if text.startswith('dbg goto ref %d ' % ULEN_REF):
            out = super().command(text, n)
            g['hostile'] = not self.dead     # the ascended sleeper attacks on sight (Fight 90)
            return out
        if text.startswith('dbg fightallhostiles') and g['map'] == AERODE and g.get('hostile'):
            g['hostile'] = False
            self.dead = self.dies
            enemy = ['dbg fightallhostiles: enemy 1: Dagoth Ulen (reference %d, creature), 300 units away' % ULEN_REF] \
                if self.fought else []
            return enemy + (died('dagoth ulen', ULEN_REF, self.ulen_killer) if self.dies else []) + [
                'dbg fightallhostiles: OK: all enemies down after 96.0 s: 1 enemy, 1 killed, 0 failed: 61 swings, 40 '
                'hits, 21 misses, 420 health dealt, 120 taken, 2 blocked, 4 heals; once']
        if text == 'dbg pos':
            return ['dbg pos: map %s, Interior, local 4900 3400 13699, facing E 090 P:0' % AERODE]
        if text == 'dbg npcloot %d dispose' % BONELORD_REF:   # aw_fight.c: all that is on it, then the body gone
            if self.bonelord_gone:
                return ['dbg npcloot: REFUSED: reference %d is not here' % BONELORD_REF]
            first = 'dbg npcloot: Bonelord (reference %d, bonelord), 60 units away; the limit 60 s' % BONELORD_REF
            at = 'dbg npcloot: at map %s, Interior, cell "Kogoruhn, Vault of Aerode", local 4980 3460 13699, global ' \
                 'not known here, facing E 080 P:30' % AERODE
            if not self.bonelord_dead:
                return [first, 'dbg npcloot: FAILED: Bonelord (reference %d) here but not dead' % BONELORD_REF, at]
            self.bonelord_gone, self.covered = True, False
            return [first, 'dbg npcloot: Bonelord\'s body is open: 0 items (0 kinds)',
                    'dbg npcloot: Bonelord\'s body: Dispose of Corpse, 0 items on it',
                    'dbg npcloot: OK: Bonelord (reference %d) looted and its body disposed of after 4.4 s: 0 swings, 0 '
                    'hits, 0 misses, 0 health dealt, 0 taken, 0 blocked, 0 heals; looted 0 items (0 kinds); normal play'
                    % BONELORD_REF, at]
        if text == 'dbg npcloot %d key_kogoruhn_sewer' % ULEN_REF:
            first = 'dbg npcloot: Dagoth Ulen (reference %d, dagoth ulen), 40 units away; the limit 60 s' % ULEN_REF
            at = 'dbg npcloot: at map %s, Interior, cell "Kogoruhn, Vault of Aerode", local 4980 3460 13699, global ' \
                 'not known here, facing E 080 P:30; Dagoth Ulen at 5010 3470 13699' % AERODE
            if self.covered:
                return [first, 'dbg npcloot: FAILED: Dagoth Ulen (reference %d) the use key\'s focus never came onto its '
                        'body (the reason line above) after 13.1 s: 0 swings, 0 hits, 0 misses, 0 health dealt, 0 '
                        'taken, 0 blocked, 0 heals; normal play' % ULEN_REF, at]
            if not self.loots:
                return [first, 'dbg npcloot: FAILED: Dagoth Ulen (reference %d) its body did not open after 10.0 s: 0 '
                        'swings, 0 hits, 0 misses, 0 health dealt, 0 taken, 0 blocked, 0 heals; normal play' % ULEN_REF,
                        at]
            g['items']['key_kogoruhn_sewer'] = 1
            return [first, 'dbg npcloot: Dagoth Ulen\'s body is open: 2 items (2 kinds)',
                    'Event: Item added (id: key_kogoruhn_sewer, count 1, now 1)',
                    'dbg npcloot: Dagoth Ulen\'s body keeps 1 items',
                    'dbg npcloot: OK: Dagoth Ulen (reference %d) looted after 5.8 s: 0 swings, 0 hits, 0 misses, 0 '
                    'health dealt, 0 taken, 0 blocked, 0 heals; looted 1 item (1 kind); normal play' % ULEN_REF, at]
        return super().command(text, n)

    def condition(self, cond, out):
        c = re.sub(r' timeout [0-9.]+$', '', cond)
        if c in ('dead "dagoth ulen"', 'alive "dagoth ulen"'):
            seen = 'dagoth ulen: %s' % ('dead (dead count 1)' if self.dead else 'alive (dead count 0)')
            return self.dead == c.startswith('dead '), seen
        return super().condition(cond, out)


SHIELD = 'quests/main/from_kogoruhn_key_to_shadow_shield'
SHIELD_STEPS = 337   # tools/macro_library.py expands it to that many steps (each until's body once)
# Kogoruhn's lower halls (Morrowind.esm): the Vault of Aerode's hinged door 382405 and its door back up to the Hall of
# Maki, the Hall of Maki's hinged door 381726 and its locked door to Nabith Waterway, a light half way along the
# waterway's west sewer, its door to Charma's Breath, Charma's Breath's door to the Bleeding Heart, Dagoth Elam there and
# the Shadow Shield on the Tomb of Dagoth Morin
NABITH, CHARMA, BLEEDING = 'ri8c79b24263', 'ri400caaf3c5', 'ricb72f25a02'
ROOMS.update({NABITH: 'Kogoruhn, Nabith Waterway', CHARMA: "Kogoruhn, Charma's Breath",
              BLEEDING: 'Kogoruhn, Bleeding Heart'})
VAULT_HINGE, VAULT_EXIT, MAKI_HINGE, WATERWAY_DOOR = 382405, 382620, 381726, 381722
SEWER_LIGHT, CHARMA_DOOR, BLEEDING_DOOR, ELAM_REF, SHIELD_REF = 484045, 382229, 381467, 381218, 381233
TOLD_DOORS.update({
    VAULT_EXIT: ('in_strong_vaultdoor00', AERODE, '3519 2048 13760', MAKI,
                 'Interior, cell "Kogoruhn, Hall of Maki", local 2370 1090 -304'),
    WATERWAY_DOOR: ('in_strong_vaultdoor00', MAKI, '5856 -2367 -1087', NABITH,
                    'Interior, cell "Kogoruhn, Nabith Waterway", local 161 -549 499'),
    CHARMA_DOOR: ('door_cavern_doors10', NABITH, '-10112 1442 256', CHARMA,
                  'Interior, cell "Kogoruhn, Charma\'s Breath", local 6461 7898 12185'),
    BLEEDING_DOOR: ('door_cavern_doors10', CHARMA, '4357 7788 12187', BLEEDING,
                    'Interior, cell "Kogoruhn, Bleeding Heart", local -2057 871 -300')})
for _ref in (VAULT_EXIT, WATERWAY_DOOR, CHARMA_DOOR, BLEEDING_DOOR):
    _oid, _room, _at, _behind, _arrive = TOLD_DOORS[_ref]
    PLACES[_ref] = ('door', _oid, _room, None, None, _at, None)
# the two hinged doors each room's path grid needs, and the points the forward key walks to before and past each (map
# units, the master's divided by four)
SHIELD_HINGES = {VAULT_HINGE: (AERODE, '4096 2815 13760', (1062, 688), (960, 688)),
                 MAKI_HINGE: (MAKI, '2431 -1216 -320', (592, -250), (592, -384))}
for _ref, (_room, _at, _near, _far) in SHIELD_HINGES.items():
    PLACES[_ref] = ('door', 'in_strong_vaultdoor00', _room, None, None, _at, None)
PLACES[SEWER_LIGHT] = ('light', 'puke water ref 512', NABITH, None, None, '-5866 1488 96', None)
PLACES[ELAM_REF] = ('creature', 'dagoth elam', BLEEDING, None, None, '-6499 1278 -110', None)
PLACES[SHIELD_REF] = ('item', 'shadow_shield', BLEEDING, None, None, '-6771 2255 -75', None)
USES[SHIELD_REF] = ['Event: Item added (id: shadow_shield, count 1, now 1)']


class ShieldRun(KeyRun):
    """KeyRun on down from the Vault of Aerode: the hinged doors 382405 and 381726 walked to over the grid, opened with
    the use key (aw_interact_rules.c "door opened", or "door closed" for one already open: OPEN; SHUT: a door the use
    does not open), and walked through with the forward key (dbg view walk): a point past a door that is not open is
    never reached, and the doors beyond it (the Vault's way out, the Hall of Maki's locked door) are not reached by the
    walk either (the grid's far part); the doors of the rooms walked to (dbg goto ... walk path) and used (FLOWN: the
    doors the walk does not reach); Dagoth Elam, who attacks on sight once walked to (or at once on arrival in the
    Bleeding Heart: ELAM_EARLY); dbg fightallhostiles engages him (ELAM_FOUGHT) and he is read dead after it
    (ELAM_DIES), killed by ELAM_KILLER (died); the Shadow Shield taken with the use key as any item."""

    HINGES = SHIELD_HINGES
    NEEDS = {VAULT_EXIT: VAULT_HINGE, WATERWAY_DOOR: MAKI_HINGE}

    def __init__(self, open_doors=(), shut=(), elam_fought=True, elam_dies=True, elam_early=False,
                 elam_killer='player', **kw):
        super().__init__(**kw)
        self.open_doors, self.shut, self.crossed = set(open_doors), set(shut), set()
        self.elam_fought, self.elam_dies, self.elam_early, self.elam_dead = elam_fought, elam_dies, elam_early, False
        self.elam_killer = elam_killer

    def command(self, text, n):
        g = self.game
        m = re.match(r'^dbg interact ref (\d+) walk path$', text)
        if m and int(m.group(1)) in self.HINGES:
            ref = int(m.group(1))
            room, at, near, far = self.HINGES[ref]
            start = 'interact: start: door in_strong_vaultdoor00, reference %d, base; by walk over the path grid' % ref
            if ref in self.shut:
                return [start, 'interact: done: failed: blocked: the use key on it 3 times did not open it: hinged door '
                        'in_strong_vaultdoor00 (reference %d), shut; at map %s, Interior, cell "%s", local %s, facing W; '
                        'waypoint-assisted; route straight' % (ref, room, ROOMS[room], at)]
            was = ref in self.open_doors
            self.open_doors ^= {ref}
            return [start, 'interact: done: door %s: in_strong_vaultdoor00 (reference %d); at map %s, Interior, cell '
                    '"%s", local %s, facing W; waypoint-assisted; route straight (in reach where the player stands: no '
                    'walk)' % ('closed' if was else 'opened', ref, room, ROOMS[room], at)]
        m = re.match(r'^dbg view walk (-?\d+) (-?\d+)$', text)
        if m:   # aw_debug.c walkto_command, then walkto_move within 12 units of it; a point past a shut door never
            goal = (int(m.group(1)), int(m.group(2)))
            past = [r for r, (_, _, _, far) in self.HINGES.items() if far == goal]
            if past and past[0] not in self.open_doors:
                return ['Walk to: %s %s.' % m.groups()]
            self.crossed.update(past)
            return ['Walk to: %s %s.' % m.groups(), 'Walk to: reached.']
        m = re.match(r'^dbg (goto|interact) ref (\d+) walk path$', text)
        if m and self.NEEDS.get(int(m.group(2))) not in (None,) + tuple(self.crossed):
            # the walk from the grid's near part: its straight stretch into the wall beside the shut hinged door
            ref = int(m.group(2))
            kind, oid, mp, cell, region, local, glob = PLACES[ref]
            return ['%s: start: door %s, reference %d, base, map %s (Interior) at %s; by walk, over the path grid' % (
                m.group(1), oid, ref, mp, local),
                '%s: done: failed: blocked: no nearer for a second and a half, in the way: the map (a wall or a fixed '
                'shape); at map %s, Interior, cell "%s", facing S; waypoint-assisted; route grid, 4 of 4 points walked, '
                '0 seams, 2 side steps, 1 time round' % (m.group(1), mp, ROOMS[mp])]
        if text == 'dbg interact ref %d auto path' % BLEEDING_DOOR:
            out = super().command(text, n)
            g['hostile'] = self.elam_early and g['map'] == BLEEDING
            return out
        if text.startswith('dbg goto ref %d ' % ELAM_REF):
            out = super().command(text, n)
            g['hostile'] = not self.elam_dead     # the ash ghoul attacks on sight (Fight 90)
            return out
        if text.startswith('dbg fightallhostiles') and g['map'] == BLEEDING and g.get('hostile'):
            g['hostile'] = False
            self.elam_dead = self.elam_dies
            enemy = ['dbg fightallhostiles: enemy 1: Dagoth Elam (reference %d, creature), 210 units away' % ELAM_REF] \
                if self.elam_fought else []
            return enemy + (died('dagoth elam', ELAM_REF, self.elam_killer) if self.elam_dies else []) + [
                'dbg fightallhostiles: OK: all enemies down after 52.0 s: 1 enemy, 1 killed, 0 failed: 35 swings, 25 '
                'hits, 10 misses, 240 health dealt, 64 taken, 1 blocked, 1 heals; once']
        if text == 'dbg pos':
            return ['dbg pos: map %s, Interior, local -6560 1330 -110, facing W 270 P:0' % BLEEDING]
        return super().command(text, n)

    def condition(self, cond, out):
        c = re.sub(r' timeout [0-9.]+$', '', cond)
        if c in ('dead "dagoth elam"', 'alive "dagoth elam"'):
            seen = 'dagoth elam: %s' % ('dead (dead count 1)' if self.elam_dead else 'alive (dead count 0)')
            return self.elam_dead == c.startswith('dead '), seen
        return super().condition(cond, out)


RIDDLE = 'quests/main/from_kogoruhn_shield_to_cavern_orders'
RIDDLE_STEPS = 464   # tools/macro_library.py expands it to that many steps (each until's body once)
# Kogoruhn's halls back up (Morrowind.esm): the Bleeding Heart's door back to Charma's Breath, Charma's Breath's door
# back to Nabith Waterway (at its west end), a light at the east end of the waterway's sewer stretch with no points, its
# door up to the Hall of Maki, the Hall of Maki's hinged door from below, its door up to the Hall of Phisto and the Hall
# of Phisto's door out to the ruins (cell 0,14, frame vf1050)
HEART_EXIT, CHARMA_EXIT, SEWER_EAST, NABITH_EXIT, MAKI_EXIT, PHISTO_EXIT = 381222, 381461, 484046, 382193, 381721, 381988
TOLD_DOORS.update({
    HEART_EXIT: ('door_cavern_doors10', BLEEDING, '-2117 694 -295', CHARMA,
                 'Interior, cell "Kogoruhn, Charma\'s Breath", local 4424 7662 12181'),
    CHARMA_EXIT: ('door_cavern_doors10', CHARMA, '6525 8031 12192', NABITH,
                  'Interior, cell "Kogoruhn, Nabith Waterway", local -9985 1502 248'),
    NABITH_EXIT: ('in_strong_vaultdoor00', NABITH, '288 -480 480', MAKI,
                  'Interior, cell "Kogoruhn, Hall of Maki", local 6016 -2304 -1072'),
    MAKI_EXIT: ('in_strong_vaultdoor00', MAKI, '-384 -63 64', PHISTO,
                'Interior, cell "Kogoruhn, Hall of Phisto", local 1216 -160 -512'),
    PHISTO_EXIT: ('in_strong_vaultdoor00', PHISTO, '1120 684 -224', 'vf1050',
                  'Exterior, cell 0,14 (Ashlands Region), local 3584 5376 1504, global 3584 120064 1504')})
UP_DOORS = (HEART_EXIT, CHARMA_EXIT, NABITH_EXIT, MAKI_EXIT, PHISTO_EXIT)
for _ref in UP_DOORS:
    _oid, _room, _at, _behind, _arrive = TOLD_DOORS[_ref]
    PLACES[_ref] = ('door', _oid, _room, None, None, _at, None)
PLACES[SEWER_EAST] = ('light', 'puke water ref 512', NABITH, None, None, '-4799 1509 96', None)
# the Hall of Maki's hinged door from below: the crossing first, then the point past it where the room's upper grid
# part is nearest (rung 37's two points the other way round)
UP_HINGES = {MAKI_HINGE: (MAKI, '2431 -1216 -320', (592, -384), (592, -250))}
# the road back to the camp: rung 35's runs the other way round, then the Ashkhan's yurt's door
CAMP_ROAD = tuple(reversed(KOGORUHN_ROAD))
BELT = "Event: Item added (id: malipu_ataman's_belt, count 1, now 1)"
# the waypoint run from kogoruhn_shield: Sul-Matuul's Third trial with the three tokens (a link of his greeting, two
# Choices), goodbye
RIDDLE_TALKS = (
    ('Third trial', 31828326972765523739, []),
    ('Third trial', 145954890561910778, []),
    ('Third trial', 3079029978897331836, a2_4('A2_6_Incarnate', 15, 'I have passed Sul-Matuul\'s Warrior\'s Test. Now '
                                                                    'I must find the Cavern of the Incarnate.') +
     [BELT]),
    (None, -1, []),
)


class RiddleRun(ShieldRun):
    """ShieldRun on back up from the Bleeding Heart: the halls' doors walked to over the path grid and used (FLOWN: the
    doors the walk does not reach), the Hall of Maki's hinged door from below (UP_HINGES: opened with the use key,
    OPEN and SHUT as ShieldRun has them, then walked through with the forward key), and its door up to the Hall of Phisto
    beyond it reached by the walk only after the crossing (NEEDS); the Hall of Phisto's door out to the ruins; the runs
    to the camp over the open world's map borders (MadeRun.ran); the Ashkhan's yurt's door as CampRun has it;
    Sul-Matuul walked to and his conversation (TALKS)."""

    HINGES = UP_HINGES
    NEEDS = {MAKI_EXIT: MAKI_HINGE}


CAVERN = 'quests/main/from_cavern_orders_to_moon_and_star'
CAVERN_STEPS = 406   # tools/macro_library.py expands it to that many steps (each until's body once)
# the road east from the camp to the Needle at the end of the Valley of the Wind (Morrowind.esm): rung 35's runs to the
# scathecraw north of the ruins of Kogoruhn, then fifteen runs over the open world's map borders to plants and roots
# picked from the master's land (local: the master over 4 less the map's origin, its cell's middle), the last a
# bittergreen 923 units south of the Cavern of the Incarnate's door; inside, the Moon-and-Star above Azura's hand and
# Peakstar's ghost
NEEDLE_RUNS = (239338, 296624, 296445, 296398, 238278, 238092, 247612, 247048, 246407, 246458, 246442, 246502, 247372,
               247282, 247289)
NEEDLE_ROAD = KOGORUHN_ROAD + NEEDLE_RUNS
CAVERN_DOOR, RING_REF, PEAKSTAR_REF = 232610, 251179, 251173
CAVERN_MAP = 'rib0aae94793'
ROOMS[CAVERN_MAP] = 'Cavern of the Incarnate'
PLACES.update({
    239338: ('container', 'tramaroot_03', 'vf1051', '0,15', 'Ashlands Region', '627 740 305', '6603 129934 1219'),
    296624: ('container', 'tramaroot_02', 'vf1124', '1,16', 'Ashlands Region', '-213 -32 492', '11438 135039 1968'),
    296445: ('container', 'flora_rm_scathecraw_02', 'vf1206', '2,17', 'Sheogorad Region', '-730 -896 207',
             '17560 139777 827'),
    296398: ('container', 'flora_rm_scathecraw_01', 'vf1279', '3,16', 'Ashlands Region', '-865 307 253',
             '25214 136394 1013'),
    238278: ('container', 'contain_trama_shrub_05', 'vf1279', '3,16', 'Ashlands Region', '808 -523 366',
             '31903 133076 1463'),
    238092: ('container', 'tramaroot_06', 'vf1349', '4,15', 'Ashlands Region', '886 860 277', '40409 130415 1107'),
    247612: ('container', 'contain_trama_shrub_05', 'vf1411', '5,15', 'Ashlands Region', '1013 347 220',
             '49108 128364 881'),
    247048: ('container', 'flora_rm_scathecraw_01', 'vf1471', '6,15', 'Ashlands Region', '262 483 230',
             '54295 128908 918'),
    246407: ('container', 'tramaroot_03', 'vf1532', '7,15', 'Ashlands Region', '-661 575 174', '58796 129274 695'),
    246458: ('container', 'flora_rm_scathecraw_01', 'vf1531', '7,14', 'Ashlands Region', '-581 795 250',
             '59117 121964 998'),
    246442: ('container', 'flora_rm_scathecraw_01', 'vf1531', '7,14', 'Ashlands Region', '-355 -564 253',
             '60019 116526 1013'),
    246502: ('container', 'flora_rm_scathecraw_01', 'vf1530', '7,13', 'Ashlands Region', '-790 -581 669',
             '58279 108268 2674'),
    247372: ('container', 'flora_rm_scathecraw_01', 'vf1468', '6,12', 'Ashlands Region', '-68 870 1284',
             '52977 105879 5135'),
    247282: ('container', 'flora_rm_scathecraw_01', 'vf1469', '6,13', 'Ashlands Region', '-949 -886 1430',
             '49450 107046 5722'),
    247289: ('container', 'flora_bittergreen_05', 'vf1469', '6,13', 'Ashlands Region', '-296 -492 1506',
             '52063 108623 6025'),
    CAVERN_DOOR: ('door', 'in_ci_door_01', 'vf1469', '6,13', 'Ashlands Region', '-297 -261 1566', '52060 109546 6263'),
    RING_REF: ('item', 'moon_and_star', CAVERN_MAP, None, None, '5 402 -96', None),
    PEAKSTAR_REF: ('person', 'ghost_npc_peakstar', CAVERN_MAP, None, None, '-194 175 -164', None)})
# the ring's script MoonAndStar after its film: the ring taken (Activate), then Journal A2_6_Incarnate 50
USES[RING_REF] = ['Event: Item added (id: moon_and_star, count 1, now 1)'] + \
    a2_4('A2_6_Incarnate', 50, 'I have found the Moon-and-Star in the Cavern of the Incarnate.')
# the waypoint run from cavern_orders: Peakstar's Moon-and-Star (a link of his greeting), goodbye
CAVERN_TALKS = (
    ('Moon-and-Star', 1561421557898423058, a2_4('A2_6_Incarnate', 52, 'Peakstar warned me that the Temple will hate '
                                                                     'and fear the Nerevarine.')),
    (None, -1, []),
)


class CavernRun(RiddleRun):
    """RiddleRun on to the Needle: the yurt's door out as CampRun has it, the runs east over the open world's map
    borders (MadeRun.ran), the rests and the clock as HolamayanRun has them. The Cavern of the Incarnate's door (its
    script CavernIncarnateDoor) opens while A2_6_Incarnate is 15 or more and the clock is over 6 and under 8 or over 18
    and under 20: it holds the player 5 seconds before it loads the Cavern, longer than the use's watch of 4, so the
    use's done line says nothing happened and the Cavern's map comes after it (quest_ladder.door_by_scene); at any other
    hour nothing loads. LATE: minutes the clock runs on between the dawn and the door's first use (a walk held up).
    The Moon-and-Star is taken by its use (USES), or, FILM, after a film that outlasts the use's watch: its done line
    says nothing happened and the ring's Event lines come after it."""

    def __init__(self, late=0, film=False, **kw):
        super().__init__(**kw)
        self.late, self.film = late, film

    def command(self, text, n):
        g = self.game
        if text == 'dbg interact ref %d auto path' % CAVERN_DOOR:
            self.clock, self.late = self.clock + self.late, 0
            opens = self.open() and g['journal'].get('A2_6_Incarnate', 0) >= 15
            out = ['interact: start: door in_ci_door_01, reference %d, base, Exterior cell 6,13 at global 52060 109546 '
                   '6263; by auto, over the path grid' % CAVERN_DOOR,
                   'interact: done: failed: nothing happened: in_ci_door_01 no window, other scene, item, mover or door '
                   'changed in 4 s after the use; at %s; full gameplay; route grid, 3 of 3 points walked, 0 seams, 0 '
                   'side steps, 0 times round' % self.place(CAVERN_DOOR)]
            if opens:
                g['map'] = CAVERN_MAP
            return out
        if text == 'dbg interact ref %d auto path' % RING_REF and self.film:
            return ['interact: start: item moon_and_star, reference %d, base, map %s (Interior) at 5 402 -96; by auto, '
                    'over the path grid' % (RING_REF, CAVERN_MAP),
                    'interact: done: failed: nothing happened: moon_and_star no window, other scene, item, mover or '
                    'door changed in 4 s after the use; at %s; full gameplay; route straight' % self.place(RING_REF)] + \
                USES[RING_REF]
        return super().command(text, n)


TRIALS = 'quests/main/from_moon_and_star_to_trials_orders'
TRIALS_STEPS = 415   # tools/macro_library.py expands it to that many steps (each until's body once)
# the road back from the Needle to the Urshilaku camp (Morrowind.esm): out of the Cavern of the Incarnate by its door
# (DOOR in_ci_door_01_indoor, no script: it sets the player down at the foot of the Needle, global 52026 109388 6146),
# rung 39's runs the other way to the scathecraw north of the ruins of Kogoruhn, rung 35's road the other way to the
# camp's east edge, a run over the camp's path grid to the Wise Woman's yurt's door, and that door used
CAVERN_EXIT = 232721
PLACES[CAVERN_EXIT] = ('door', 'in_ci_door_01_indoor', CAVERN_MAP, None, None, '39 -1503 13', None)
HOMEWARD_RUNS = tuple(reversed(NEEDLE_RUNS[:-1])) + CAMP_ROAD + (129902,)
# Nibani Maesa's topic rows (her INFO entries in the image's dialogue table, the masters' own numbers): the Seven
# trials (its text names Hortator, which she answers now: learned), the Fourth trial and its addtopics, Hortator, the
# Fifth trial, Nerevarine and its addtopics, goodbye
TRIALS_TALKS = (
    ('Seven trials', 4901, ['Event: Topic added (id: Hortator)']),
    ('Fourth trial', 4902, a2_4('A2_6_Incarnate', 60, 'Nibani Maesa reminded me of the Fourth Trial of the Seven '
                                                      'Visions.') +
     ['Event: Topic added (id: %s)' % t for t in ('Telvanni Hortator', 'Redoran Hortator', 'Hlaalu Hortator',
                                                  'Redoran councilors', 'Hlaalu councilors', 'Telvanni councilors')]),
    ('Hortator', 4903, a2_4('A2_6_Incarnate', 62, 'Nibani Maesa says I must go to Redoran Council, Hlaalu Council, '
                                                  'and Telvanni Council.')),
    ('Fifth trial', 4904, a2_4('A2_6_Incarnate', 64, 'Nibani Maesa reminded me of the Fifth Trial of the Seven '
                                                     'Visions.')),
    ('Nerevarine', 4905, a2_4('A2_6_Incarnate', 66, 'Each ashkhan will declare me Nerevarine.') +
     ['Event: Topic added (id: %s Nerevarine)' % t for t in ('Urshilaku', 'Ahemmusa', 'Zainab', 'Erabenimsun')]),
    (None, -1, []),
)


class TrialsRun(CavernRun):
    """CavernRun on the way back: the Cavern of the Incarnate's door out (dbg interact ... auto path) sets the player
    down at the foot of the Needle, its arrival line naming the place; the runs west over the open world's map borders
    (MadeRun.ran) and the Wise Woman's yurt's door as CampRun has them. SHUT: the door out loads nothing (its use
    says nothing happened, the player still in the Cavern)."""

    def __init__(self, shut=False, **kw):
        super().__init__(**kw)
        self.shut = shut

    def command(self, text, n):
        if text == 'dbg interact ref %d auto path' % CAVERN_EXIT and self.shut:
            return ['interact: start: door in_ci_door_01_indoor, reference %d, base, map %s (Interior) at 39 -1503 13; '
                    'by auto, over the path grid' % (CAVERN_EXIT, CAVERN_MAP),
                    'interact: done: failed: nothing happened: in_ci_door_01_indoor no window, other scene, item, mover '
                    'or door changed in 4 s after the use; at map %s, Interior, cell "Cavern of the Incarnate", local '
                    '39 -1480 13, facing S; full gameplay; route grid, 3 of 3 points walked, 0 seams, 0 side steps, 0 '
                    'times round' % CAVERN_MAP]
        if text == 'dbg interact ref %d auto path' % CAVERN_EXIT:
            self.game['map'] = 'vf1469'
            return ['interact: start: door in_ci_door_01_indoor, reference %d, base, map %s (Interior) at 39 -1503 13; '
                    'by auto, over the path grid' % (CAVERN_EXIT, CAVERN_MAP),
                    'interact: done: door used: in_ci_door_01_indoor (reference %d); at map vf1469, Exterior, cell 6,13 '
                    '(Ashlands Region), local -306 -301 1537, global 52026 109388 6146, facing N 000 P:10; %s' % (
                        CAVERN_EXIT, self.how(CAVERN_EXIT))]
        return super().command(text, n)


SARETHI = 'quests/main/from_trials_orders_to_sarethi_orders'
SARETHI_STEPS = 221   # tools/macro_library.py expands it to that many steps (each until's body once)
# Ald-ruhn's Manor District and Sarethi Manor (Morrowind.esm): the door in the Skar's shell from the street (DOOR
# in_ar_door_01, cell -2,7, DODT to the Manor District -78 -2188 -356), the door of Sarethi Manor in the District (DODT
# 0 256 0), and Athyn Sarethi in his manor; the map ids of the image's own lists (the open world's frame of cell -2,7,
# the rooms' maps of config/room-batches.json)
MANOR_DOOR, SARETHI_DOOR, SARETHI_REF = 16266, 16306, 30435
PLACES[MANOR_DOOR] = ('door', 'in_ar_door_01', 'vf0881', '-2,7', 'Ashlands Region', '-20 -904 687', '-12366 57825 2750')
PLACES[SARETHI_DOOR] = ('door', 'in_ar_door_01', 'rie242a8d69e', None, None, '-1545 -313 84', None)
PLACES[SARETHI_REF] = ('person', 'athyn sarethi', 'ria304099872', None, None, '143 1986 -368', None)
ROOMS['rie242a8d69e'] = 'Ald-ruhn, Manor District'
ROOMS['ria304099872'] = 'Ald-ruhn, Sarethi Manor'
BEHIND[MANOR_DOOR] = ('rie242a8d69e', 'map rie242a8d69e, Interior, cell "Ald-ruhn, Manor District", local -78 -2188 '
                                      '-356, facing N')
BEHIND[SARETHI_DOOR] = ('ria304099872', 'map ria304099872, Interior, cell "Ald-ruhn, Sarethi Manor", local 0 256 0, '
                                        'facing N')
# Seldus Nerendus's travel menu in ToldRun's form: the silt strider's rows (STRIDER_ROWS, the master's order)
RIDES['Seldus Nerendus'] = tuple(STRIDER_ROWS['Seldus Nerendus'])
# Athyn Sarethi's topic row (his INFO entries in the image's dialogue table, the masters' own numbers): the Redoran
# Hortator and its two choices, the story told (choice 2: his son's rescue first, HR_RescueSarethi 10), goodbye
SARETHI_TALKS = (
    ('Redoran Hortator', 5101, []),
    ('Redoran Hortator', 5102, a2_4('HR_RescueSarethi', 10, 'Serjo Athyn Sarethi asked me to rescue his son, Varvur '
                                                            'Sarethi, from Venim Manor.')),
    (None, -1, []),
)


VENIM = 'quests/main/from_sarethi_orders_to_sarethi_vote'
VENIM_STEPS = 413   # tools/macro_library.py expands it to that many steps (each until's body once)
# Ald-ruhn's Venim Manor (Morrowind.esm): Sarethi Manor's door out (DODT to the Manor District), Venim Manor's door in
# the District, the Entrance's door to the Right Wing, the Right Wing's key on the bench (key_venimmanor, owner malsa
# ules, value 300), the door behind the tapestry (in_r_s_door_01, lock 50, its key key_venimmanor), Varvur Sarethi
# behind it, the Right Wing's door back to the Entrance and the Entrance's door out; the maps of config/room-batches.json.
# The rung's places are the rule's (the master's position over 4: tests/test_macro_library.py InteriorPlaceRuleTests)
SARETHI_EXIT, VENIM_DOOR, WING_DOOR, WING_BACK, VENIM_EXIT = 30431, 16305, 249792, 249928, 249790
VENIM_KEY, VAULT_DOOR, VARVUR_REF, BOLVYN_REF = 417638, 417626, 249799, 249942
VENIM_HALL, RIGHT_WING = 'ribbd004285a', 'ri8190d0e953'
PLACES[SARETHI_EXIT] = ('door', 'in_ar_door_01', 'ria304099872', None, None, '0 -4 4', None)
PLACES[VENIM_DOOR] = ('door', 'in_ar_door_01', 'rie242a8d69e', None, None, '154 -357 21', None)
PLACES[WING_DOOR] = ('door', 'in_r_s_door_01', VENIM_HALL, None, None, '192 528 -32', None)
PLACES[VENIM_KEY] = ('item', 'key_venimmanor', RIGHT_WING, None, None, '322 56 -85', None)
PLACES[VAULT_DOOR] = ('door', 'in_r_s_door_01', RIGHT_WING, None, None, '240 -192 -64', None)
PLACES[VARVUR_REF] = ('person', 'varvur sarethi', RIGHT_WING, None, None, '250 -270 -95', None)
PLACES[WING_BACK] = ('door', 'in_r_s_door_01', RIGHT_WING, None, None, '-64 144 32', None)
PLACES[VENIM_EXIT] = ('door', 'in_ar_door_01', VENIM_HALL, None, None, '0 -68 4', None)
ROOMS[VENIM_HALL] = 'Ald-ruhn, Venim Manor Entrance'
ROOMS[RIGHT_WING] = 'Ald-ruhn, Venim Manor Right Wing'
BEHIND[SARETHI_EXIT] = ('rie242a8d69e', 'map rie242a8d69e, Interior, cell "Ald-ruhn, Manor District", local -366 -24 4, '
                                        'facing S')
BEHIND[VENIM_DOOR] = (VENIM_HALL, 'map %s, Interior, cell "Ald-ruhn, Venim Manor Entrance", local 0 -13 -6, facing N'
                      % VENIM_HALL)
BEHIND[WING_DOOR] = (RIGHT_WING, 'map %s, Interior, cell "Ald-ruhn, Venim Manor Right Wing", local -20 124 28, facing E'
                     % RIGHT_WING)
BEHIND[WING_BACK] = (VENIM_HALL, 'map %s, Interior, cell "Ald-ruhn, Venim Manor Entrance", local 152 512 -40, facing S'
                     % VENIM_HALL)
BEHIND[VENIM_EXIT] = ('rie242a8d69e', 'map rie242a8d69e, Interior, cell "Ald-ruhn, Manor District", local 132 -323 7, '
                                      'facing W')
USES[VENIM_KEY] = ['Event: Item added (id: key_venimmanor, count 1, now 1)']
# Varvur Sarethi's topic row and its first choice (he follows, HR_RescueSarethi 50), goodbye; then his father's topic
# row with his son home (B5_SarethiHort 50, HR_RescueSarethi 100), goodbye; the masters' own INFO numbers
VENIM_TALKS = (
    ('travel together', 5201, []),
    ('travel together', 5202, a2_4('HR_RescueSarethi', 50, 'I found Varvur Sarethi and he agreed to follow me back to '
                                                            'Sarethi Manor.')),
    (None, -1, []),
    ('Redoran Hortator', 5203, a2_4('B5_SarethiHort', 50, 'Athyn Sarethi has agreed to name me Hortator of House '
                                                          'Redoran.') +
     a2_4('HR_RescueSarethi', 100, 'Serjo Athyn Sarethi thanked me for rescuing his son from Venim Manor.')),
    (None, -1, []),
)


class VenimRun(TrialsRun):
    """TrialsRun in Ald-ruhn's manors (Morrowind.esm): the key on the Right Wing's bench taken with the use key, a theft
    under the crime rules (engine/aga/src/aw_crime.c: aw_placed crime watch's witness test and aw_placed crime's report
    of the last crime; SEEN the people who see it, REPORTED whether one of them reports it: the bounty the key's value,
    300); the door behind the tapestry (aw_hinged_door.c lock_rule: opened by the key carried, used from in front of its
    leaf, dbg view walk to 256 -158; CLOTH the uses that meet the tapestry first and do nothing); Varvur's walk through
    the doorway only once it stands open; his choice 1 sets Venim's guards on the player (venimGuardScript); his script
    in Sarethi Manor (FOLLOWS: he came through its door) sets HR_RescueSarethi 70 once the walk reaches his father
    (varvurSarethiScript, GetDistance below 256)."""

    def __init__(self, seen=0, reported=False, cloth=0, follows=True, **kw):
        kw.setdefault('talks', VENIM_TALKS)
        super().__init__(**kw)
        self.saw, self.reported, self.cloth, self.follows = seen, reported, cloth, follows
        self.stolen, self.stand, self.vault_open, self.following, self.home = False, None, False, False, False

    def crime(self, watch):
        """aw_placed crime (aw_crime.c status): its head line, then the watch's or the last crime's line."""
        g = self.game
        out = ['Crime: settings loaded, crimes %d, seen %d, bounty now %d; arrests 0, fines 0, jailed 0, calmed 0' % (
            int(self.stolen), int(self.stolen and self.saw > 0), g.get('bounty', 0))]
        if watch:
            return out + ['Watch (no theft): from malsa ules here 3 NPCs in the alarm radius, %d would see it' % self.saw]
        if self.stolen:
            out.append('Last crime: theft, worth 300, against malsa ules; 3 NPCs in the alarm radius, %d saw it, %s '
                       '(bounty %+d: 0 -> %d), 0 attack, 0 guards alarmed, crime %d' % (
                           self.saw, ('reported' if self.reported else 'not reported (no one with Alarm 100)')
                           if self.saw else 'no crime', g.get('bounty', 0), g.get('bounty', 0),
                           1 if self.reported else -1))
        return out

    def command(self, text, n):
        g = self.game
        if text == 'aw_placed crime watch "malsa ules"':
            return self.crime(True)
        if text == 'aw_placed crime':
            return self.crime(False)
        m = re.match(r'^dbg view walk (-?\d+) (-?\d+)$', text)
        if m:   # aw_debug.c walkto_command, then walkto_move within 12 units of it
            self.stand = (int(m.group(1)), int(m.group(2)))
            return ['Walk to: %s %s.' % m.groups(), 'Walk to: reached.']
        if text == 'dbg goto ref %d walk path' % VAULT_DOOR or text == 'dbg goto ref %d walk path' % VARVUR_REF:
            self.stand = None
            if text.endswith('%d walk path' % VARVUR_REF) and not self.vault_open:
                return ['goto: start: person varvur sarethi, reference %d, base game, map %s (Interior) at 250 -270 -95; '
                        'by walk, over the path grid' % (VARVUR_REF, RIGHT_WING),
                        'goto: done: failed: blocked: a locked door in the way, 40 short of the walk\'s next point: '
                        'in_r_s_door_01 (reference %d); at map %s, Interior, cell "Ald-ruhn, Venim Manor Right Wing", '
                        'local 256 -150 -96, facing S; waypoint-assisted; route grid, 4 of 6 points walked, 0 seams, 0 '
                        'side steps, 0 times round' % (VAULT_DOOR, RIGHT_WING)]
        if text == 'dbg interact ref %d walk path' % VAULT_DOOR:
            start = 'interact: start: door in_r_s_door_01, reference %d, base game, map %s (Interior) at 240 -192 -64; ' \
                    'by walk over the path grid' % (VAULT_DOOR, RIGHT_WING)
            at = 'at map %s, Interior, cell "Ald-ruhn, Venim Manor Right Wing", local 256 -158 -96, facing S' % RIGHT_WING
            if self.cloth or self.stand != (256, -158) or not g['items'].get('key_venimmanor'):
                self.cloth = max(0, self.cloth - 1)
                return [start, 'interact: done: failed: nothing happened: in_r_s_door_01 no window, other scene, item, '
                        'mover or door changed in 4 s after the use; %s; full gameplay; route straight' % at]
            self.vault_open = True
            return [start, 'interact: done: door opened: in_r_s_door_01 (reference %d); %s; waypoint-assisted; route '
                    'straight (in reach where the player stands: no walk)' % (VAULT_DOOR, at)]
        if text == 'dbg interact ref %d walk path' % VENIM_KEY:
            out = super().command(text, n)
            if any(x.startswith('interact: done: item taken: ') for x in out):
                self.stolen = True
                if self.saw and self.reported:   # OpenMW commitCrime: the theft's bounty, its value x fCrimeStealing 1
                    g['bounty'] = g.get('bounty', 0) + 300
            return out
        if text == 'dbg autodialogue guided choice:1' and g.get('speaker', '').lower() == 'varvur sarethi':
            out = super().command(text, n)
            self.following = True
            g['hostile'] = True     # venimGuardScript: a guard that detects him starts combat with the player
            return out
        if text == 'dbg interact ref %d walk path' % SARETHI_DOOR and self.following:
            out = super().command(text, n)
            self.home = self.follows and g['map'] == 'ria304099872'
            return out
        if text == 'dbg goto ref %d walk path' % SARETHI_REF and self.home:
            out = super().command(text, n)
            if any(x.startswith('goto: done: reached: ') for x in out) and g['journal'].get('HR_RescueSarethi') == 50:
                g['hostile'] = False   # his script: every guard StopCombat
                out += a2_4('HR_RescueSarethi', 70, 'Varvur Sarethi made it to Sarethi Manor safely.')
            return out
        return super().command(text, n)


COUNCIL = 'quests/main/from_sarethi_vote_to_councilor_votes'
COUNCIL_STEPS = 573   # tools/macro_library.py expands it to that many steps (each until's body once)
# Ald-ruhn's manors (Morrowind.esm): Ramoran Manor's door in the Manor District, its door down to the Private Quarters,
# Hlaren Ramoran there, the Quarters' door back and the manor's door out; Llethri Manor's door in the District, its
# Entrance's door to the Private Quarters, Garisa Llethri there, the Quarters' door back and the Entrance's door out; the
# Redoran Council's door in the District, the Council Entrance's door to the Council Hall, the Hall's door down to Brara
# Morvayn's Quarters and Brara Morvayn there; the maps of config/room-batches.json. The places are the rule's (the
# master's position over 4: tests/test_macro_library.py InteriorPlaceRuleTests)
RAMORAN_DOOR, RAMORAN_IN, RAMORAN_REF, RAMORAN_BACK, RAMORAN_OUT = 16328, 79211, 80643, 80650, 30026
LLETHRI_DOOR, LLETHRI_IN, LLETHRI_REF, LLETHRI_BACK, LLETHRI_OUT = 16307, 79354, 80292, 80188, 79259
COUNCIL_DOOR, COUNCIL_HALL_DOOR, MORVAYN_DOOR, MORVAYN_REF = 16330, 79254, 131829, 132296
AROBAR_REF = 307992
RAMORAN_MANOR, RAMORAN_QUARTERS = 'ri101745eb6d', 'ri0ee8223f9f'
LLETHRI_HALL, LLETHRI_QUARTERS = 'ri7aa1c07a66', 'ric0c276c959'
COUNCIL_ENTRANCE, COUNCIL_HALL, MORVAYN_QUARTERS = 'riab3809a8af', 'ri77c209e3fc', 'rif01611dfde'
PLACES[RAMORAN_DOOR] = ('door', 'in_ar_door_01', 'rie242a8d69e', None, None, '-199 -356 22', None)
PLACES[RAMORAN_IN] = ('door', 'in_r_s_door_01', RAMORAN_MANOR, None, None, '16 -896 -128', None)
PLACES[RAMORAN_REF] = ('person', 'hlaren ramoran', RAMORAN_QUARTERS, None, None, '-51 357 32', None)
PLACES[RAMORAN_BACK] = ('door', 'in_r_s_door_01', RAMORAN_QUARTERS, None, None, '-16 512 64', None)
PLACES[RAMORAN_OUT] = ('door', 'in_ar_door_01', RAMORAN_MANOR, None, None, '0 388 4', None)
PLACES[LLETHRI_DOOR] = ('door', 'in_ar_door_01', 'rie242a8d69e', None, None, '-283 294 21', None)
PLACES[LLETHRI_IN] = ('door', 'in_r_s_door_01', LLETHRI_HALL, None, None, '432 -384 -96', None)
PLACES[LLETHRI_REF] = ('person', 'garisa llethri', LLETHRI_QUARTERS, None, None, '-78 17 -88', None)
PLACES[LLETHRI_BACK] = ('door', 'in_r_s_door_01', LLETHRI_QUARTERS, None, None, '16 -320 -64', None)
PLACES[LLETHRI_OUT] = ('door', 'in_ar_door_01', LLETHRI_HALL, None, None, '64 -900 36', None)
PLACES[COUNCIL_DOOR] = ('door', 'in_ar_door_01', 'rie242a8d69e', None, None, '4 371 21', None)
PLACES[COUNCIL_HALL_DOOR] = ('door', 'in_r_s_door_01', COUNCIL_ENTRANCE, None, None, '576 496 0', None)
PLACES[MORVAYN_DOOR] = ('door', 'in_r_s_door_01', COUNCIL_HALL, None, None, '-16 448 -64', None)
PLACES[MORVAYN_REF] = ('person', 'brara morvayn', MORVAYN_QUARTERS, None, None, '-60 123 -23', None)
ROOMS[RAMORAN_MANOR] = 'Ald-ruhn, Ramoran Manor'
ROOMS[RAMORAN_QUARTERS] = 'Ald-ruhn, Ramoran Private Quarters'
ROOMS[LLETHRI_HALL] = 'Ald-ruhn, Llethri Manor Entrance'
ROOMS[LLETHRI_QUARTERS] = 'Ald-ruhn, Llethri Private Quarters'
ROOMS[COUNCIL_ENTRANCE] = 'Ald-ruhn, Redoran Council Entrance'
ROOMS[COUNCIL_HALL] = 'Ald-ruhn, Redoran Council Hall'
ROOMS[MORVAYN_QUARTERS] = 'Ald-ruhn, Morvayn Quarters'
# each door's destination (its DODT, over 4) and the room behind it
for _ref, _map, _at, _facing in (
        (RAMORAN_DOOR, RAMORAN_MANOR, '-2 333 -8', 'S'), (RAMORAN_IN, RAMORAN_QUARTERS, '-2 474 56', 'S'),
        (RAMORAN_BACK, RAMORAN_MANOR, '0 -860 -136', 'N'), (RAMORAN_OUT, 'rie242a8d69e', '-186 -319 3', 'W'),
        (LLETHRI_DOOR, LLETHRI_HALL, '64 -864 32', 'N'), (LLETHRI_IN, LLETHRI_QUARTERS, '0 -284 -72', 'N'),
        (LLETHRI_BACK, LLETHRI_HALL, '448 -420 -104', 'S'), (LLETHRI_OUT, 'rie242a8d69e', '-240 272 7', 'E'),
        (COUNCIL_DOOR, COUNCIL_ENTRANCE, '24 20 -8', 'N'), (COUNCIL_HALL_DOOR, COUNCIL_HALL, '-156 -256 24', 'N'),
        (MORVAYN_DOOR, MORVAYN_QUARTERS, '0 -28 -12', 'N')):
    BEHIND[_ref] = (_map, 'map %s, Interior, cell "%s", local %s, facing %s' % (
        _map, ROOMS.get(_map, 'Ald-ruhn, Manor District'), _at, _facing))
# the three councilors' topic row after Athyn Sarethi's vote, each followed by goodbye; the masters' own INFO numbers
COUNCIL_TALKS = (
    ('Redoran Hortator', 5301, a2_4('B5_RamoranHort', 50, 'Thanks to Sarethi\'s influence, Hlaren Ramoran has agreed to '
                                                          'name me Hortator.')),
    (None, -1, []),
    ('Redoran Hortator', 5302, a2_4('B5_LlethriHort', 50, 'Garisa Llethri is making me his choice for Hortator of House '
                                                          'Redoran.')),
    (None, -1, []),
    ('Redoran Hortator', 5303, a2_4('B5_MorvaynHort', 50, 'After speaking with Athyn Sarethi, Councilor Morvayn has '
                                                          'agreed to name me Hortator of House Redoran.')),
    (None, -1, []),
)


CHALLENGE = 'quests/main/from_councilor_votes_to_venim_challenge'
CHALLENGE_STEPS = 649   # tools/macro_library.py expands it to that many steps (each until's body once)
# Ald-ruhn (Morrowind.esm): Brara Morvayn's Quarters' door to the Council Hall, the Hall's door up to the Council
# Entrance, the Entrance's door to the Manor District, Arobar Manor's door, its Entrance's door to the Guard Quarters,
# theirs to the Private Quarters, theirs to the Bedrooms, the Bedrooms' hinged door 79996 on the path grid's route to
# Miner Arobar, the Bedrooms' door back, the Private Quarters' door back, the Guard Quarters' door to the Entrance and
# its door out; Venim Manor's door, its Entrance's door to the Private Quarters and Bolvyn Venim there
MORVAYN_OUT, HALL_UP, ENTRANCE_OUT, AROBAR_DOOR, AROBAR_GUARDS = 132320, 131815, 79250, 16304, 79425
AROBAR_PRIVATE, AROBAR_BEDS, AROBAR_HINGE = 79443, 79752, 79996
BEDS_BACK, PRIVATE_BACK, GUARDS_BACK, AROBAR_OUT, VENIM_QUARTERS_DOOR = 79990, 79751, 79616, 79384, 249796
AROBAR_HALL, AROBAR_GUARD_Q, AROBAR_PRIVATE_Q, AROBAR_BEDROOMS = 'ri828d27dbca', 'ri6365dd1274', 'ri8b47ae4034', \
    'ri15d270e67b'
VENIM_QUARTERS = 'ri136c682ea5'
ROOMS[AROBAR_HALL] = 'Ald-ruhn, Arobar Manor Entrance'
ROOMS[AROBAR_GUARD_Q] = 'Ald-ruhn, Arobar Guard Quarters'
ROOMS[AROBAR_PRIVATE_Q] = 'Ald-ruhn, Arobar Private Quarters'
ROOMS[AROBAR_BEDROOMS] = 'Ald-ruhn, Arobar Manor Bedrooms'
ROOMS[VENIM_QUARTERS] = 'Ald-ruhn, Venim Manor Private Quarters'
# each door's place (the rule's: the master's over 4), its destination (its DODT over 4) and the room behind it
for _ref, _oid, _room, _place, _map, _at in (
        (MORVAYN_OUT, 'in_r_s_door_01', MORVAYN_QUARTERS, '-16 -64 0', COUNCIL_HALL, '0 412 -72'),
        (HALL_UP, 'in_r_s_door_01', COUNCIL_HALL, '-272 -192 32', COUNCIL_ENTRANCE, '512 540 -8'),
        (ENTRANCE_OUT, 'in_ar_door_01', COUNCIL_ENTRANCE, '128 -68 4', 'rie242a8d69e', '64 350 6'),
        (AROBAR_DOOR, 'in_ar_door_01', 'rie242a8d69e', '319 274 21', AROBAR_HALL, '0 -32 -104'),
        (AROBAR_GUARDS, 'in_r_s_door_01', AROBAR_HALL, '-16 448 -96', AROBAR_GUARD_Q, '-512 -28 -72'),
        (AROBAR_PRIVATE, 'in_r_s_door_01', AROBAR_GUARD_Q, '-528 64 -64', AROBAR_PRIVATE_Q, '0 -284 -72'),
        (AROBAR_BEDS, 'in_r_s_door_01', AROBAR_PRIVATE_Q, '192 -144 -64', AROBAR_BEDROOMS, '-156 0 -8'),
        (BEDS_BACK, 'in_r_s_door_01', AROBAR_BEDROOMS, '-192 16 0', AROBAR_PRIVATE_Q, '152 -128 -72'),
        (PRIVATE_BACK, 'in_r_s_door_01', AROBAR_PRIVATE_Q, '-16 -320 -64', AROBAR_GUARD_Q, '-515 32 -74'),
        (GUARDS_BACK, 'in_r_s_door_01', AROBAR_GUARD_Q, '-528 -64 -64', AROBAR_HALL, '0 412 -104'),
        (AROBAR_OUT, 'in_ar_door_01', AROBAR_HALL, '0 -68 -92', 'rie242a8d69e', '293 246 4'),
        (VENIM_QUARTERS_DOOR, 'in_r_s_door_01', VENIM_HALL, '-16 832 -32', VENIM_QUARTERS, '128 -536 24')):
    PLACES[_ref] = ('door', _oid, _room, None, None, _place, None)
    BEHIND[_ref] = (_map, 'map %s, Interior, cell "%s", local %s, facing N' % (
        _map, ROOMS.get(_map, 'Ald-ruhn, Manor District'), _at))
PLACES[AROBAR_HINGE] = ('door', 'in_r_s_door_01', AROBAR_BEDROOMS, None, None, '-16 64 0', None)
PLACES[AROBAR_REF] = ('person', 'miner arobar', AROBAR_BEDROOMS, None, None, '6 171 -26', None)
PLACES[BOLVYN_REF] = ('person', 'bolvyn venim', VENIM_QUARTERS, None, None, '-248 -125 0', None)
# Miner Arobar's vote, goodbye; Bolvyn Venim's challenge, goodbye; the masters' own INFO numbers
CHALLENGE_TALKS = (
    ('Redoran Hortator', 5401, a2_4('B5_ArobarHort', 50, 'Sarethi\'s influence has persuaded Miner Arobar. He has agreed '
                                                         'to confirm me as Hortator of House Redoran.')),
    (None, -1, []),
    ('Redoran Hortator', 5402, a2_4('B5_VenimHort', 30, 'Bolvyn Venim has challenged me to a duel at the Arena in '
                                                        'Vivec.')),
    (None, -1, []),
)


class ChallengeRun(TrialsRun):
    """TrialsRun through Ald-ruhn's manors to Miner Arobar and Bolvyn Venim (Morrowind.esm): Arobar Manor Bedrooms' hinged
    door 79996 stands on the path grid's route between its door and Miner Arobar. A use opens it, or closes it when it
    stands open (aw_interact_rules.c "door opened" / "door closed"; SHUT: it never opens); the forward key's walk to
    the point past it (dbg view walk) is reached only while it stands open, and moves the player to that side; a walk
    to Miner Arobar from the door's side of the room, or to the room's door from his side, meets the closed leaf (the
    walk's straight stretch from the grid's point nearest the target, in the way: the door)."""

    NEAR, FAR = (0, 4), (0, 100)

    def __init__(self, shut=False, open_at_start=False, **kw):
        kw.setdefault('talks', CHALLENGE_TALKS)
        super().__init__(**kw)
        self.shut, self.open, self.side = shut, open_at_start, 'near'

    def command(self, text, n):
        g = self.game
        if text == 'dbg interact ref %d walk path' % AROBAR_HINGE:
            start = 'interact: start: door in_r_s_door_01, reference %d, base game, map %s (Interior) at -16 64 0; by ' \
                    'walk over the path grid' % (AROBAR_HINGE, AROBAR_BEDROOMS)
            at = 'at map %s, Interior, cell "Ald-ruhn, Arobar Manor Bedrooms", local 0 %d -30, facing %s' % (
                AROBAR_BEDROOMS, 20 if self.side == 'near' else 104, 'N' if self.side == 'near' else 'S')
            if self.shut:
                return [start, 'interact: done: failed: nothing happened: in_r_s_door_01 no window, other scene, item, '
                        'mover or door changed in 4 s after the use; %s; full gameplay; route straight' % at]
            was, self.open = self.open, not self.open
            return [start, 'interact: done: door %s: in_r_s_door_01 (reference %d); %s; waypoint-assisted; route '
                    'straight (in reach where the player stands: no walk)' % (
                        'closed' if was else 'opened', AROBAR_HINGE, at)]
        m = re.match(r'^dbg view walk (-?\d+) (-?\d+)$', text)
        if m and g['map'] == AROBAR_BEDROOMS:
            goal = (int(m.group(1)), int(m.group(2)))
            side = 'near' if goal == self.NEAR else 'far' if goal == self.FAR else self.side
            if side != self.side and not self.open:
                return ['Walk to: %s %s.' % m.groups()]
            self.side = side
            return ['Walk to: %s %s.' % m.groups(), 'Walk to: reached.']
        m = re.match(r'^dbg (goto|interact) ref (\d+) walk path$', text)
        if m and g['map'] == AROBAR_BEDROOMS and not self.open and (
                (int(m.group(2)) == AROBAR_REF and self.side == 'near') or
                (int(m.group(2)) == BEDS_BACK and self.side == 'far')):
            verb, ref = m.group(1), int(m.group(2))
            kind, oid, mp, cell, region, local, glob = PLACES[ref]
            return ['%s: start: %s %s, reference %d, base game, map %s (Interior) at %s; by walk, over the path grid' % (
                verb, kind, oid, ref, mp, local),
                '%s: done: failed: blocked: no nearer for a second and a half, in the way: in_r_s_door_01 (reference '
                '%d); at map %s, Interior, cell "Ald-ruhn, Arobar Manor Bedrooms", local 0 %d -30, facing %s; '
                'waypoint-assisted; route grid, 3 of 4 points walked, 0 seams, 0 side steps, 0 times round' % (
                    verb, AROBAR_HINGE, AROBAR_BEDROOMS, 58 if self.side == 'near' else 70,
                    'N' if self.side == 'near' else 'S')]
        return super().command(text, n)


DUEL = 'quests/main/from_venim_challenge_to_venim_duel'
DUEL_STEPS = 339   # tools/macro_library.py expands it to that many steps (each until's body once)
# Selvil Sareloth's travel menu for the runs from ToldRun on (as Seldus Nerendus's for rung 41)
RIDES['Selvil Sareloth'] = tuple(STRIDER_ROWS['Selvil Sareloth'])
# Ald-ruhn and Vivec (Morrowind.esm): Venim Manor's Private Quarters' door to the Entrance, the Manor District's door
# out to the Skar's shell (cell -2,7), the Arena canton's north door (cell 4,-11) to the Arena Waistworks, the
# Waistworks' door down to the Arena Pit, and the ring under the Pit that carries vivecArenaScript
QUARTERS_OUT, DISTRICT_OUT, ARENA_DOOR, PIT_DOOR, ARENA_RING = 270603, 16316, 171689, 322155, 466194
WAISTWORKS, PIT = 'vci000', 'vai000'
ROOMS[WAISTWORKS] = 'Vivec, Arena Waistworks'
ROOMS[PIT] = 'Vivec, Arena Pit'
PLACES[QUARTERS_OUT] = ('door', 'in_r_s_door_01', VENIM_QUARTERS, None, None, '112 -576 32', None)
PLACES[DISTRICT_OUT] = ('door', 'in_ar_door_01', 'rie242a8d69e', None, None, '-18 -597 -65', None)
# the Arena's door: the vivec_city town map's local (the master's position less the map's centre 32768 -92160, over 4)
PLACES[ARENA_DOOR] = ('door', 'ex_velothi_loaddoor_01', 'vivec_city', '4,-11', 'Ascadian Isles Region', '944 1664 472',
                      '36545 -85503 1887')
# the Waistworks are moved toward the origin (tools/town_interiors.py room_offsets: 0 0 18432 in the master's units)
PLACES[PIT_DOOR] = ('door', 'in_velothismall_ndoor_01', WAISTWORKS, None, None, '944 1184 -32', None)
PLACES[ARENA_RING] = ('item', 'common_ring_01_arena', PIT, None, None, '9 -22 -120', None)
BEHIND[QUARTERS_OUT] = (VENIM_HALL, 'map %s, Interior, cell "Ald-ruhn, Venim Manor Entrance", local -8 789 -38, facing S'
                        % VENIM_HALL)
BEHIND[DISTRICT_OUT] = ('vf0881', 'map vf0881, Exterior, cell -2,7 (Ashlands Region), local -16 -959 670, global -12353 '
                                  '57603 2680, facing S')
BEHIND[ARENA_DOOR] = (WAISTWORKS, 'map %s, Interior, cell "Vivec, Arena Waistworks", local 963 1345 -11, facing S'
                      % WAISTWORKS)
BEHIND[PIT_DOOR] = (PIT, 'map %s, Interior, cell "Vivec, Arena Pit", local 4 190 -94, facing S' % PIT)
VENIM_DIES = ['Event: Death (id: bolvyn venim, reference %d)' % BOLVYN_REF] + a2_4(
    'B5_VenimHort', 50, 'I killed Bolvyn Venim in a duel. It is unfortunate, but there was no alternative. I should speak '
                        'with Athyn Sarethi again to be named Hortator.')


class DuelRun(TrialsRun):
    """TrialsRun on to Vivec's Arena Pit (Morrowind.esm): the player's arrival in the Pit by the Waistworks' door runs the
    ring's vivecArenaScript (MOVED: Bolvyn Venim moved there and fighting the player; else he stays in Ald-ruhn and
    the fight finds no one in this place); dbg npcattack on him (aw_fight.c: SLAIN killed, else stopped at the limit;
    KNOCKED fights given up first, the player knocked down) and his death's script (bolvynScript: B5_VenimHort 50)."""

    def __init__(self, moved=True, slain=True, knocked=0, death=None, **kw):
        kw.setdefault('talks', ())
        super().__init__(**kw)
        self.moved, self.slain, self.knocked = moved, slain, knocked
        self.death = VENIM_DIES if death is None else death
        self.here, self.dead = False, False

    def command(self, text, n):
        g = self.game
        if text == 'dbg interact ref %d walk path' % PIT_DOOR:
            out = super().command(text, n)
            if g['map'] == PIT and self.moved and not self.dead:
                self.here, g['hostile'] = True, True
            return out
        if text == 'dbg npcattack %d noloot limit 600' % BOLVYN_REF:
            first = 'dbg npcattack: Bolvyn Venim (reference %d, bolvyn venim), 300 units away; the limit 600 s' % BOLVYN_REF
            at = 'dbg npcattack: at map %s, Interior, cell "Vivec, Arena Pit", local 2 60 -115, facing S' % PIT
            if not self.here:
                return ['dbg npcattack: FAILED: Bolvyn Venim (reference %d) not in this place after 0.0 s: 0 swings, '
                        '0 hits, 0 misses, 0 health dealt, 0 taken, 0 blocked, 0 heals; normal play' % BOLVYN_REF]
            if self.knocked:
                self.knocked -= 1
                return [first, 'dbg npcattack: 40 presses of the attack button in 2.0 s and no swing: the player is '
                        'knocked down or paralysed',
                        'dbg npcattack: FAILED: Bolvyn Venim (reference %d) the attack button gave no swing (the reason '
                        'line above) after 7.0 s: 2 swings, 1 hits, 1 misses, 12 health dealt, 30 taken, 0 blocked, 0 '
                        'heals; normal play' % BOLVYN_REF, at]
            if not self.slain:
                return [first, 'dbg npcattack: FAILED: Bolvyn Venim (reference %d) stopped at the limit after 600.0 s: '
                        '310 swings, 160 hits, 150 misses, 170 health dealt, 140 taken, 20 blocked, 8 heals; normal '
                        'play' % BOLVYN_REF, at]
            self.dead, self.here, g['hostile'] = True, False, False
            return [first] + list(self.death) + [
                'dbg npcattack: OK: Bolvyn Venim (reference %d) killed after 140.0 s: 80 swings, 44 hits, 36 misses, '
                '181 health dealt, 120 taken, 9 blocked, 4 heals; normal play' % BOLVYN_REF, at]
        return super().command(text, n)

    def condition(self, cond, out):
        c = re.sub(r' (timeout|tries) [0-9.]+$', '', cond)
        if c in ('dead "bolvyn venim"', 'alive "bolvyn venim"'):
            ok = self.dead if c.startswith('dead') else not self.dead
            return ok, 'bolvyn venim: %s' % ('dead (dead count 1)' if self.dead else 'alive (dead count 0)')
        return super().condition(cond, out)


HORTATOR = 'quests/main/from_venim_duel_to_redoran_hortator'
HORTATOR_STEPS = 332   # tools/macro_library.py expands it to that many steps (each until's body once)
# Vivec (Morrowind.esm): the Arena Pit's north door up to the Arena Waistworks, the Waistworks' north door out to Vivec
PIT_UP, WAISTWORKS_OUT = 466190, 219153
PLACES[PIT_UP] = ('door', 'ex_velothi_loaddoor_01', PIT, None, None, '4 222 -91', None)
PLACES[WAISTWORKS_OUT] = ('door', 'in_velothismall_ndoor_01', WAISTWORKS, None, None, '944 1376 -32', None)
BEHIND[PIT_UP] = (WAISTWORKS, 'map %s, Interior, cell "Vivec, Arena Waistworks", local 960 1218 -11, facing N' % WAISTWORKS)
# the town map's local: the master's position less the map's centre 32768 -92160, over 4, z over 4
BEHIND[WAISTWORKS_OUT] = ('vivec_city', 'map vivec_city, Exterior, cell 4,-11 (Ascadian Isles Region), local 944 1711 '
                                        '474, global 36544 -85315 1895, facing N')
# Adondasi Sadalvel's travel menu for the runs from ToldRun on
RIDES['Adondasi Sadalvel'] = tuple(STRIDER_ROWS['Adondasi Sadalvel'])
# Athyn Sarethi: his topic (INFO 22202199222505414571, Choice "Continue" 3), its continuation (INFO 644392992292611115:
# the notice, B5_RedoranHort 70, the note, B8_MeetVivec 1, B5_RedoranHort 50 and 60, the ring, the reputation), goodbye;
# the masters' own INFO numbers
HORTATOR_GIFTS = (
    ['Event: Item added (id: bk_nerevarinenotice, count 1, now 1)'] +
    a2_4('B5_RedoranHort', 70, 'Athyn Sarethi showed me a public notice revealing that I am an Imperial agent. He did not '
                               'ask for an explanation. He said he was satisfied that I was sincere. But he said others '
                               'might not be so understanding.') +
    ['Event: Item added (id: bk_saryoni_note, count 1, now 1)'] +
    a2_4('B8_MeetVivec', 1, 'Athyn Sarethi gave me a sealed package containing a message sent on behalf of Archcanon '
                            'Saryoni, High Archcanon of Vivec.') +
    a2_4('B5_RedoranHort', 50, 'I have been named Hortator of House Redoran by Redoran\'s councilors.') +
    a2_4('B5_RedoranHort', 60, 'When Athyn Sarethi named me Redoran Hortator, he gave me an enchanted ring, a token of my '
                               'office called the "Ring of the Hortator."') +
    ['Event: Item added (id: hortatorring, count 1, now 1)', 'Event: Reputation changed (now 6, was 2)'])
HORTATOR_TALKS = (('Redoran Hortator', 5405, []), ('Redoran Hortator', 5406, list(HORTATOR_GIFTS)), (None, -1, []))
# finished at 70: the add-ons' entries (Tribunal.esm, Bloodmoon.esm) carry QSTF, merged in load order
FINISHED.add(('B5_RedoranHort', 70))


BERO = 'quests/main/from_redoran_hortator_to_bero_vote'
BERO_STEPS = 483   # tools/macro_library.py expands it to that many steps (each until's body once)
# Ald-ruhn and Vivec (Morrowind.esm): the Manor District's door to Llether Vari's shop and his shop's door back, Llether
# Vari, St. Olms' upper canton door (cell 4,-12; the vivec_city town map's local: the master's position less the map's
# centre 32768 -92160, over 4), St. Olms Plaza's door down to the Haunted Manor, the manor's inner door (lock 50, no key,
# no owner; DODT 8145 -265 -427: the back rooms of the same cell), the hinged door before Dram Bero, and Dram Bero; the
# rooms' places the rule's (the master's position over 4: tests/test_macro_library.py InteriorPlaceRuleTests)
LLETHER_DOOR, LLETHER_REF, LLETHER_OUT = 16302, 31900, 31767
OLMS_DOOR, MANOR_DOWN, BERO_DOOR, BERO_HINGE, BERO_REF = 466161, 467030, 182002, 215629, 241623
LLETHER_SHOP, OLMS_PLAZA, HAUNTED = 'ria7f3234fd5', 'voi011', 'voi010'
ROOMS[LLETHER_SHOP] = 'Ald-ruhn, Llether Vari: Enchanter'
ROOMS[OLMS_PLAZA] = 'Vivec, St. Olms Plaza'
ROOMS[HAUNTED] = 'Vivec, St. Olms Haunted Manor'
PLACES[LLETHER_DOOR] = ('door', 'in_ar_door_01', 'rie242a8d69e', None, None, '258 102 -168', None)
PLACES[LLETHER_REF] = ('person', 'llether vari', LLETHER_SHOP, None, None, '257 -12 -128', None)
PLACES[LLETHER_OUT] = ('door', 'in_ar_door_01', LLETHER_SHOP, None, None, '-68 256 -28', None)
PLACES[OLMS_DOOR] = ('door', 'ex_v_cantondoor_01', 'vivec_city', '4,-12', 'Ascadian Isles Region', '498 -288 559',
                     '34761 -93312 2236')
PLACES[MANOR_DOWN] = ('door', 'ex_velothi_loaddoor_01', OLMS_PLAZA, None, None, '382 -174 -449', None)
PLACES[BERO_DOOR] = ('door', 'in_velothismall_ndoor_01', HAUNTED, None, None, '208 -64 -128', None)
PLACES[BERO_HINGE] = ('door', 'in_velothismall_ndoor_01', HAUNTED, None, None, '1872 144 -128', None)
PLACES[BERO_REF] = ('person', 'dram bero', HAUNTED, None, None, '1782 150 -125', None)
BEHIND[LLETHER_DOOR] = (LLETHER_SHOP, 'map %s, Interior, cell "Ald-ruhn, Llether Vari: Enchanter", local -12 256 -42, '
                                      'facing S' % LLETHER_SHOP)
BEHIND[LLETHER_OUT] = ('rie242a8d69e', 'map rie242a8d69e, Interior, cell "Ald-ruhn, Manor District", local 294 78 -176, '
                                       'facing E')
BEHIND[OLMS_DOOR] = (OLMS_PLAZA, 'map %s, Interior, cell "Vivec, St. Olms Plaza", local -431 0 -452, facing E' % OLMS_PLAZA)
BEHIND[MANOR_DOWN] = (HAUNTED, 'map %s, Interior, cell "Vivec, St. Olms Haunted Manor", local 49 49 -43, facing N'
                      % HAUNTED)
# Dram Bero's topic row (his INFO entries in the image's dialogue table, the masters' own numbers): Hlaalu Hortator and
# its two Choice rows (INFO 1522865202890528796), the second (INFO 14934261861041514041: B6_BeroHort 50), goodbye
BERO_VOTE = a2_4('B6_BeroHort', 50, 'Dram Bero was impressed that I had found his home. He agreed to name me Hortator, and '
                                    'gave me some advice. Yngling Half-Troll can be bribed or killed, and Crassius Curio '
                                    'might be manipulated. But Velanda Omani and Nevena Ules will not support me as '
                                    'Hortator without Orvas Dren\'s approval.')
BERO_TALKS = (('Hlaalu Hortator', 5501, []), ('Hlaalu Hortator', 5502, list(BERO_VOTE)), (None, -1, []))
TITLES.setdefault('B6_BeroHort', 'Hlaalu Hortator')


class BeroRun(TrialsRun):
    """TrialsRun on to Dram Bero (Morrowind.esm). St. Olms Haunted Manor's inner door 182002 is locked (50, no key): its
    use is refused while it is; dbg door security reads the lock under the crosshair (the door, once the walk to it
    reached it faced; engine/aga/src/aw_security.c AW_SecurityCommand); an Open scroll cast at it (dbg magic select,
    then the attack key with the magic readied) opens it from the cast after FAILS failed ones (a magnitude under 50:
    no notice), with the game's notice before the scroll's use line. Unlocked, its use loads the same map again and
    sets the player down in the back rooms: the engine's watch reports the door used
    (INTERACT-SAME-MAP-DOOR-NOTHING-HAPPENED-75); SAME: the report before that fix, nothing happened, the player
    moved all the same. The hinged door 215629 between the arrival and Dram Bero as ChallengeRun's: a use opens it (or
    closes it when open; SHUT: it never opens), the forward key's walk to the point past it is reached only while it
    stands open, and a walk to Dram Bero from the arrival's side meets the closed leaf."""

    NEAR, FAR = (1909, 129), (1853, 128)

    def __init__(self, fails=1, same=False, shut=False, **kw):
        kw.setdefault('talks', BERO_TALKS)
        super().__init__(**kw)
        self.fails, self.same, self.shut = fails, same, shut
        self.focus, self.selected, self.locked, self.cast_count = None, None, True, 0
        self.open, self.side = False, 'near'

    @staticmethod
    def manor_at(local, facing):
        return 'map %s, Interior, cell "%s", local %s, facing %s' % (HAUNTED, ROOMS[HAUNTED], local, facing)

    def command(self, text, n):
        g = self.game
        m = re.match(r'^dbg goto ref (\d+) auto path$', text)
        if m:   # the walk to the inner door ends faced: the crosshair on it
            out = super().command(text, n)
            self.focus = BERO_DOOR if int(m.group(1)) == BERO_DOOR else None
            return out
        if text == 'dbg interact ref %d auto path' % BERO_DOOR:
            start = 'interact: start: door in_velothismall_ndoor_01, reference %d, base, map %s (Interior) at 208 -64 ' \
                    '-128; by auto, over the path grid' % (BERO_DOOR, HAUNTED)
            if self.locked:
                return [start, 'interact: done: failed: refused: in_velothismall_ndoor_01 is locked (level 50) and '
                        'stayed shut; nothing else changed in 4 s (the game\'s locked sound); at %s; full gameplay; '
                        'route straight' % self.manor_at('208 -54 -107', 'S')]
            self.focus, g['map'] = None, HAUNTED
            if self.same:
                return [start, 'interact: done: failed: nothing happened: in_velothismall_ndoor_01 no window, other '
                        'scene, item, mover or door changed in 4 s after the use; at %s; full gameplay; route straight'
                        % self.manor_at('2036 -66 -107', 'W')]
            return [start, 'interact: done: door used: in_velothismall_ndoor_01 (reference %d); at %s; waypoint-assisted; '
                    'route straight (in reach where the player stands: no walk)' % (
                        BERO_DOOR, self.manor_at('2036 -66 -107', 'W'))]
        if text == 'dbg interact ref %d walk path' % BERO_HINGE:
            start = 'interact: start: door in_velothismall_ndoor_01, reference %d, base, map %s (Interior) at 1872 144 ' \
                    '-128; by walk over the path grid' % (BERO_HINGE, HAUNTED)
            at = 'at ' + self.manor_at('%d 144 -125' % (1900 if self.side == 'near' else 1850),
                                       'W' if self.side == 'near' else 'E')
            if self.shut:
                return [start, 'interact: done: failed: nothing happened: in_velothismall_ndoor_01 no window, other '
                        'scene, item, mover or door changed in 4 s after the use; %s; full gameplay; route straight' % at]
            was, self.open = self.open, not self.open
            return [start, 'interact: done: door %s: in_velothismall_ndoor_01 (reference %d); %s; waypoint-assisted; '
                    'route straight (in reach where the player stands: no walk)' % (
                        'closed' if was else 'opened', BERO_HINGE, at)]
        m = re.match(r'^dbg view walk (-?\d+) (-?\d+)$', text)
        if m and g['map'] == HAUNTED:
            goal = (int(m.group(1)), int(m.group(2)))
            side = 'near' if goal == self.NEAR else 'far' if goal == self.FAR else self.side
            if side != self.side and not self.open:
                return ['Walk to: %s %s.' % m.groups()]
            self.side = side
            return ['Walk to: %s %s.' % m.groups(), 'Walk to: reached.']
        if text == 'dbg interact ref %d walk path' % BERO_REF and not self.open and self.side == 'near':
            return ['interact: start: person dram bero, reference %d, base, map %s (Interior) at 1782 150 -125; by walk '
                    'over the path grid' % (BERO_REF, HAUNTED),
                    'interact: done: failed: blocked: no nearer for a second and a half, in the way: '
                    'in_velothismall_ndoor_01 (reference %d); at %s; waypoint-assisted; route grid, 3 of 4 points '
                    'walked, 0 seams, 0 side steps, 0 times round' % (BERO_HINGE, self.manor_at('1890 140 -125', 'W'))]
        m = re.match(r'^aw_magic select (\S+)$', text)
        if m:   # engine/aga/src/aw_icons.c AW_MagicCommand
            if m.group(1) not in SCROLLS or g['items'].get(m.group(1), 0) < 1:
                return ['Cannot select that: not an owned Cast Once / Cast When Used item.']
            self.selected = m.group(1)
            return ['Selected magic item: %s.' % SCROLLS[self.selected]]
        if text == 'dbg cast now':   # engine/aga/src/aw_cast.c use_item: the effects land, then its line
            oid = self.selected
            if not oid or g['items'].get(oid, 0) < 1:
                return []
            g['items'][oid] -= 1
            self.cast_count += 1
            out = []
            if self.focus == BERO_DOOR and self.locked and self.cast_count > self.fails:
                self.locked = False
                out.append('Event: Message box notice (by the engine; no buttons, a timed notice; at %s; text: Your '
                           'spell has unlocked its target.)' % self.manor_at('208 -54 -107', 'S'))
            return out + ['Used %s (cast once): 1 effects, %d left.' % (SCROLLS[oid], g['items'][oid])]
        if text == 'dbg door security':   # aw_security.c AW_SecurityCommand: the lock under the crosshair
            if self.focus != BERO_DOOR:
                return ['Security: no door or container has the focus.']
            return ['Security: door %d "Door": lock %d (data 50)' % (BERO_DOOR, 50 if self.locked else 0),
                    'Security: its box says %s.' % ('Lock Level: 50' if self.locked else 'its name only')]
        return super().command(text, n)


NAMING = 'quests/main/from_bero_vote_to_urshilaku_nerevarine'
NAMING_STEPS = 429   # tools/macro_library.py expands it to that many steps (each until's body once)
# St. Olms (Morrowind.esm): the Haunted Manor's back-rooms door (a load door into the same room, to its front part at
# 702 -314 -424), its front door up to the Plaza (to 1523 -570 -1806), and the Plaza's west door out to the canton's
# top (to 34636 -93316 2134 in cell 4,-12); the rooms' places the rule's, the town map's local the master less the
# map's centre 32768 -92160, over 4
MANOR_BACK, MANOR_FRONT, PLAZA_WEST, ADONDASI_REF, SELVIL_REF = 182043, 182001, 467117, 363340, 270749
PLACES[MANOR_BACK] = ('door', 'in_velothismall_ndoor_01', HAUNTED, None, None, '2000 -48 -128', None)
PLACES[MANOR_FRONT] = ('door', 'in_velothismall_ndoor_01', HAUNTED, None, None, '32 80 -64', None)
PLACES[PLAZA_WEST] = ('door', 'ex_v_cantondoor_01', OLMS_PLAZA, None, None, '-466 0 -425', None)
BEHIND[MANOR_BACK] = (HAUNTED, BeroRun.manor_at('176 -79 -106', 'E'))
BEHIND[MANOR_FRONT] = (OLMS_PLAZA, 'map %s, Interior, cell "Vivec, St. Olms Plaza", local 381 -143 -452, facing E'
                      % OLMS_PLAZA)
BEHIND[PLAZA_WEST] = ('vivec_city', 'map vivec_city, Exterior, cell 4,-12 (Ascadian Isles Region), local 467 -289 534, '
                                    'global 34636 -93316 2134, facing W')
# Sul-Matuul's rows (his INFO entries in the image's dialogue table, the masters' own numbers): counsel of Sul-Matuul and
# its Continue (B1_UnifyUrshilaku 1); Urshilaku Nerevarine with 1 (no journal); need (5), curse of Dagoth Ur (10), False
# Gods (15), Moon-and-Star (20), duty (25); Urshilaku Nerevarine with 25 (50, the Teeth, the reputation); goodbye
NAMED_EVENTS = (a2_4('B1_UnifyUrshilaku', 50, 'Sul-Matuul has named me Nerevarine, War Leader of the Urshilaku, and '
                                                 'Protector of the People.') +
                   ['Event: Item added (id: teeth, count 1, now 1)', 'Event: Reputation changed (now 8, was 6)'])
NAMED_TALKS = (
    ('counsel of Sul-Matuul', 4801, []),
    ('counsel of Sul-Matuul', 4802, a2_4('B1_UnifyUrshilaku', 1, 'Sul-Matuul has warned me that people of the Great '
                                                                 'Houses and the Temple may be hostile.')),
    ('Urshilaku Nerevarine', 4803, []),
    ('need', 4804, a2_4('B1_UnifyUrshilaku', 5, 'Before Sul-Matuul will name me Nerevarine, he first wishes to recite '
                                                'the needs and duties of the Nerevarine.')),
    ('curse of Dagoth Ur', 4805, a2_4('B1_UnifyUrshilaku', 10, 'The first need and proof of the Nerevarine is the curse '
                                                              'of Dagoth Ur and the Sixth House.')),
    ('False Gods', 4806, a2_4('B1_UnifyUrshilaku', 15, 'The lies of the Tribunal are the second proof.')),
    ('Moon-and-Star', 4807, a2_4('B1_UnifyUrshilaku', 20, 'The third proof is Azura\'s sign: I bear the Moon-and-Star.')),
    ('duty', 4808, a2_4('B1_UnifyUrshilaku', 25, 'These are the duties of the Nerevarine, as described to me by '
                                                'Sul-Matuul.')),
    ('Urshilaku Nerevarine', 4809, list(NAMED_EVENTS)),
    (None, -1, []),
)
TITLES.setdefault('B1_UnifyUrshilaku', 'Urshilaku Nerevarine')
# finished at 50: the add-ons' entries (Tribunal.esm, Bloodmoon.esm) carry QSTF, merged in load order
FINISHED.add(('B1_UnifyUrshilaku', 50))


class NamingRun(BeroRun):
    """BeroRun on the way out of St. Olms' Haunted Manor: the player beside Dram Bero, past the hinged door 215629 that
    rung 47 left open (OPEN_AT_START: its state over the load, not read; the loop opens it either way); the back
    rooms' door 182043 a load door into the same room, its use reported as used (SAME: the report before
    INTERACT-SAME-MAP-DOOR-NOTHING-HAPPENED-75, nothing happened); the rest the ladder's walks, runs and rides."""

    def __init__(self, open_at_start=True, **kw):
        kw.setdefault('talks', NAMED_TALKS)
        super().__init__(**kw)
        self.locked, self.open, self.side = False, open_at_start, 'far'

    def command(self, text, n):
        if text == 'dbg interact ref %d auto path' % MANOR_BACK and self.same:
            return ['interact: start: door in_velothismall_ndoor_01, reference %d, base, map %s (Interior) at 2000 -48 '
                    '-128; by auto, over the path grid' % (MANOR_BACK, HAUNTED),
                    'interact: done: failed: nothing happened: in_velothismall_ndoor_01 no window, other scene, item, '
                    'mover or door changed in 4 s after the use; at %s; full gameplay; route straight'
                    % self.manor_at('176 -79 -106', 'E')]
        return super().command(text, n)


SINNAMMU = 'quests/main/from_urshilaku_nerevarine_to_sinnammu_asked'
SINNAMMU_STEPS = 519   # tools/macro_library.py expands it to that many steps (each until's body once)
# rung 49's places (Morrowind.esm): Dagon Fel's and Tel Mora's shipmasters, Heifnir's door in Dagon Fel (to -140 -66 -46
# in his shop) and his door out (to 60505.8 180714.6 663.2 in cell 7,22), Vos' signpost on the road north (cell 11,14),
# Dutadalk's yurt's door in the Ahemmusa camp (to -48 375 -173) and his door out (to 95389.5 135632.7 1033.6), the Wise
# Woman's yurt's door (to -19 370 -256); the open world's locals the global less the cell's centre, over 4, the yurts'
# and the shop's the master over 4 (no recentre)
HAEMA_REF, HEIFNIR_DOOR, HEIFNIR_REF, HEIFNIR_OUT, TONAS_REF = 262179, 196528, 213222, 213224, 408177
VOS_SIGN, DUTADALK_DOOR, DUTADALK_REF, DUTADALK_OUT, AHEMMUSA_WISE_DOOR, SINNAMMU_REF = (384449, 124013, 131213, 131177,
                                                                                        124019, 131035)
HEIFNIR_SHOP, DUTADALK_YURT, AHEMMUSA_WISE = 'ri079498a32e', 'ri362bcc8b89', 'rife80fd9764'
ROOMS[HEIFNIR_SHOP] = 'Dagon Fel, Heifnir: Trader'
ROOMS[DUTADALK_YURT] = "Ahemmusa Camp, Dutadalk's Yurt"
ROOMS[AHEMMUSA_WISE] = "Ahemmusa Camp, Wise Woman's Yurt"
AZURA, SHEOGORAD = "Azura's Coast Region", 'Sheogorad Region'
PLACES[HAEMA_REF] = ('person', 'haema farseer', 'vf1539', '7,22', SHEOGORAD, '223 -32 21', '62333 184190 86')
PLACES[HEIFNIR_DOOR] = ('door', 'ex_nord_door_01', 'vf1539', '7,22', SHEOGORAD, '-231 -931 171', '60515 180598 684')
PLACES[HEIFNIR_REF] = ('person', 'heifnir', HEIFNIR_SHOP, None, None, '29 -77 -29', None)
PLACES[HEIFNIR_OUT] = ('door', 'ex_nord_door_01', HEIFNIR_SHOP, None, None, '-54 -40 1', None)
PLACES[TONAS_REF] = ('person', 'tonas telvani', 'vf2141', '13,14', AZURA, '-881 -410 48', '107070 117142 192')
PLACES[VOS_SIGN] = ('activator', 'active_sign_vos_01', 'vf1982', '11,14', 'Grazelands Region', '-527 -419 444',
                    '92099 117108 1777')
PLACES[DUTADALK_DOOR] = ('door', 'ex_ashl_door_02', 'vf1990', '11,16', AZURA, '264 201 263', '95264 135973 1053')
PLACES[DUTADALK_REF] = ('person', 'dutadalk', DUTADALK_YURT, None, None, '-27 147 -63', None)
PLACES[DUTADALK_OUT] = ('door', 'in_ashl_door_02', DUTADALK_YURT, None, None, '6 117 -36', None)
PLACES[AHEMMUSA_WISE_DOOR] = ('door', 'ex_ashl_door_01', 'vf1990', '11,16', AZURA, '-62 25 249', '93959 135269 997')
PLACES[SINNAMMU_REF] = ('person', 'sinnammu mirpal', AHEMMUSA_WISE, None, None, '-32 195 -87', None)
BEHIND[HEIFNIR_DOOR] = (HEIFNIR_SHOP, 'map %s, Interior, cell "Dagon Fel, Heifnir: Trader", local -35 -16 -11, '
                                      'facing NE' % HEIFNIR_SHOP)
BEHIND[HEIFNIR_OUT] = ('vf1539', 'map vf1539, Exterior, cell 7,22 (%s), local -234 -901 166, global 60506 180715 663, '
                                 'facing N' % SHEOGORAD)
BEHIND[DUTADALK_DOOR] = (DUTADALK_YURT, 'map %s, Interior, cell "Ahemmusa Camp, Dutadalk\'s Yurt", local -12 94 -43, '
                                        'facing N' % DUTADALK_YURT)
BEHIND[DUTADALK_OUT] = ('vf1990', 'map vf1990, Exterior, cell 11,16 (%s), local 295 116 258, global 95390 135633 1034, '
                                  'facing S' % AZURA)
BEHIND[AHEMMUSA_WISE_DOOR] = (AHEMMUSA_WISE, 'map %s, Interior, cell "Ahemmusa Camp, Wise Woman\'s Yurt", local -5 93 '
                                             '-64, facing N' % AHEMMUSA_WISE)
# Dutadalk's Nerevarine (B2b_Dutadalk 1), goodbye; Sinnammu Mirpal's Nerevarine, its second choice, the safe place (1)
# and to make it safe (5), goodbye (the model's INFO numbers; the master's text of each journal index)
DUTADALK_TEXT = ('The gulakhan Dutadalk of the Ahemmusa told me to speak to the wise woman, Sinnammu Mirpal, and to tell '
                 'her I will find a safe place for the Ahemmusa.')
AHEMMUSA_1 = ('The wise woman of the Ahemmusa Ashlanders, Sinnammu Mirpal, has said that she will name me Ahemmusa '
              'Nerevarine, but first I must go to the Daedric shrine at Ald Daedroth and make it safe for the Ahemmusa.')
AHEMMUSA_5 = ('Sinnammu Mirpal has told me that first I must go to Ald Daedroth and make it safe.')
SINNAMMU_TALKS = (
    ('Nerevarine', 4901, a2_4('B2b_Dutadalk', 1, DUTADALK_TEXT)),
    (None, -1, []),
    ('Nerevarine', 4902, []),
    ('Nerevarine', 4903, []),
    ('safe place', 4904, a2_4('B2_AhemmusaSafe', 1, AHEMMUSA_1)),
    ('make it safe', 4905, a2_4('B2_AhemmusaSafe', 5, AHEMMUSA_5)),
    (None, -1, []),
)
TITLES.setdefault('B2_AhemmusaSafe', 'Ahemmusa Nerevarine')
TITLES.setdefault('B2b_Dutadalk', 'Ahemmusa Nerevarine')
# the three shipmasters' travel menus for the runs from SinnammuRun on
for _master in ('Talmeni Drethan', 'Haema Farseer', 'Tonas Telvani'):
    RIDES[_master] = tuple(STRIDER_ROWS[_master])


class SinnammuRun(NamingRun):
    """NamingRun from the Ashkhan's yurt: the yurt's door out, the run to Khuul's dock, three paid boats (Talmeni
    Drethan's, Haema Farseer's, Tonas Telvani's: STRIDER_ROWS), Heifnir's Barter page in Dagon Fel between the first two
    (his offers by the model's terms, from his 700 gold), the run north from Vos to the Ahemmusa camp, Dutadalk and
    Sinnammu Mirpal. Its image has the console's saves (dbg save status says "Console saves:"): the rung is kept as the
    named save file sinnammu_asked; CONSOLE_SAVES False plays an older image."""

    console_saves = True

    def __init__(self, **kw):
        kw.setdefault('talks', SINNAMMU_TALKS)
        self.console_saves = kw.pop('console_saves', True)
        super().__init__(**kw)


POTION = 'quests/main/from_sinnammu_asked_to_potion_bought'
POTION_STEPS = 313   # tools/macro_library.py expands it to that many steps (each until's body once)
# rung 50's places (Morrowind.esm): the Wise Woman's yurt's door out (to 94263.6 134918.2 951.4 in cell 11,16), Vos'
# shipmaster Sedyni Veran (cell 12,13), the Lower Tower's door in Tel Mora (to -298.4 -96.2 209.2 in the tower), the
# alchemist Daynali Dren and the tower's door out (to 108313.6 119655.4 627.0 in cell 13,14); the open world's locals
# the global less the cell's centre, over 4, the yurt's and the tower's the master over 4 (no recentre)
AHEMMUSA_WISE_OUT, SEDYNI_REF, TOWER_DOOR, DAYNALI_REF, TOWER_OUT = 130977, 262176, 162885, 361697, 361825
LOWER_TOWER = 'ri6a1acf7353'
ROOMS[LOWER_TOWER] = 'Tel Mora, Lower Tower'
PLACES[AHEMMUSA_WISE_OUT] = ('door', 'in_ashl_door_01', AHEMMUSA_WISE, None, None, '-5 146 -47', None)
PLACES[SEDYNI_REF] = ('person', 'sedyni veran', 'vf2052', '12,13', AZURA, '-407 900 34', '100771 114190 137')
PLACES[TOWER_DOOR] = ('door', 'ex_t_door_01', 'vf2141', '13,14', AZURA, '-575 170 185', '108292 119462 740')
PLACES[DAYNALI_REF] = ('person', 'daynali dren', LOWER_TOWER, None, None, '37 7 34', None)
PLACES[TOWER_OUT] = ('door', 'in_t_l_door_01', LOWER_TOWER, None, None, '-105 -5 19', None)
BEHIND[AHEMMUSA_WISE_OUT] = ('vf1990', 'map vf1990, Exterior, cell 11,16 (%s), local 14 -62 238, global 94264 134918 951, '
                                       'facing SE' % AZURA)
BEHIND[TOWER_DOOR] = (LOWER_TOWER, 'map %s, Interior, cell "Tel Mora, Lower Tower", local -75 -24 52, facing E'
                      % LOWER_TOWER)
BEHIND[TOWER_OUT] = ('vf2141', 'map vf2141, Exterior, cell 13,14 (%s), local -570 218 157, global 108314 119655 627, '
                               'facing N' % AZURA)
RIDES['Sedyni Veran'] = tuple(STRIDER_ROWS['Sedyni Veran'])


class PotionRun(SinnammuRun):
    """SinnammuRun from the Wise Woman's yurt: the yurt's door out, the run south to Vos' signpost and its dock, Sedyni
    Veran's boat to Tel Mora, the Lower Tower's door, Daynali Dren's Barter page twice (her offers for the four Restore
    Agility and the Corprus weepings, then her Standard Potion of Invisibility, by the model's terms: a Telvanni, from
    her 3999 gold), the door out and Tonas Telvani's boat back to Vos; kept as the named save file potion_bought."""

    def __init__(self, **kw):
        kw.setdefault('talks', ((None, -1, []),))
        super().__init__(**kw)


SAFE = 'quests/main/from_potion_bought_to_ald_daedroth_safe'
SAFE_STEPS = 444   # tools/macro_library.py expands it to that many steps (each until's body once)
# rung 51's places (Morrowind.esm): the kreshweed on the first island (cell 11,17) and on Ald Daedroth's island (cell
# 11,20), the shrine's door (to -172.3 379.0 368.9 in the Outer Shrine), the Outer Shrine's door to the Inner Shrine (to
# 4440 2512 48), the Inner Shrine's door to the Antechamber (to 32 0 96), Hlireni Indavel, the doors back (to 4448 5568
# 64 in the Inner Shrine, to 320 -4752 -176 in the Outer Shrine, out to 94329.0 167851.8 1277.2 in cell 11,20) and the
# Ordinator Drores Arvel; the open world's locals the global less the cell's centre, over 4, the shrine's rooms' the
# master over 4 (no recentre)
KRESH_ISLE, KRESH_SHRINE, SHRINE_DOOR, OUTER_DOOR, INNER_DOOR = 434551, 279033, 160479, 298740, 298977
HLIRENI_REF, ANTE_OUT, INNER_OUT, OUTER_OUT, DRORES_REF = 299042, 299046, 298976, 298738, 160497
OUTER, INNER, ANTE = 'ri5ec1615488', 'ria71ff976f3', 'ri7d107762a3'
ROOMS[OUTER] = 'Ald Daedroth, Outer Shrine'
ROOMS[INNER] = 'Ald Daedroth, Inner Shrine'
ROOMS[ANTE] = 'Ald Daedroth, Antechamber'
PLACES[KRESH_ISLE] = ('container', 'flora_kreshweed_02', 'vf1994', '11,17', AZURA, '-197 -338 48', '93421 142007 194')
PLACES[KRESH_SHRINE] = ('container', 'flora_kreshweed_01', 'vf1997', '11,20', AZURA, '-43 -738 218', '94038 164984 871')
PLACES[SHRINE_DOOR] = ('door', 'ex_dae_door_load_oval', 'vf1997', '11,20', AZURA, '86 -41 291', '94553 167771 1164')
PLACES[OUTER_DOOR] = ('door', 'ex_dae_door_load_oval', OUTER, None, None, '80 -1270 -64', None)
PLACES[INNER_DOOR] = ('door', 'ex_dae_door_load_oval', INNER, None, None, '1114 1470 -8', None)
PLACES[HLIRENI_REF] = ('person', 'hlireni indavel', ANTE, None, None, '-51 -534 248', None)
PLACES[ANTE_OUT] = ('door', 'ex_dae_door_load_oval', ANTE, None, None, '6 -78 -10', None)
PLACES[INNER_OUT] = ('door', 'ex_dae_door_load_oval', INNER, None, None, '1110 546 -10', None)
PLACES[OUTER_OUT] = ('door', 'ex_dae_door_load_oval', OUTER, None, None, '-46 166 64', None)
PLACES[DRORES_REF] = ('person', 'drores arvel', 'vf1997', '11,20', AZURA, '-15 104 282', '94146 168353 1127')
BEHIND[SHRINE_DOOR] = (OUTER, 'map %s, Interior, cell "Ald Daedroth, Outer Shrine", local -43 95 92, facing S' % OUTER)
BEHIND[OUTER_DOOR] = (INNER, 'map %s, Interior, cell "Ald Daedroth, Inner Shrine", local 1110 628 12, facing N' % INNER)
BEHIND[INNER_DOOR] = (ANTE, 'map %s, Interior, cell "Ald Daedroth, Antechamber", local 8 0 24, facing N' % ANTE)
BEHIND[ANTE_OUT] = (INNER, 'map %s, Interior, cell "Ald Daedroth, Inner Shrine", local 1112 1392 16, facing S' % INNER)
BEHIND[INNER_OUT] = (OUTER, 'map %s, Interior, cell "Ald Daedroth, Outer Shrine", local 80 -1188 -44, facing N' % OUTER)
BEHIND[OUTER_OUT] = ('vf1997', 'map vf1997, Exterior, cell 11,20 (%s), local 30 -21 319, global 94329 167852 1277, '
                               'facing W' % AZURA)
# Hlireni Indavel's Player of the Game and its first choice (20), goodbye; Drores Arvel's who are you by the greeting's
# link and its second choice (35), goodbye (the model's INFO numbers; the master's text of each journal index)
AHEMMUSA_20 = ('I told Hlireni Indavel the sad plight of the Ahemmusa Ashlanders, and how they would die if they didn\'t '
               'have a safe refuge from the blight.')
AHEMMUSA_35 = ('I spoke with an Ordinator at Ald Daedroth. The Ordinators are only worried about the Daedra worshippers '
               'here, and they say that if I leave them alone, they\'ll leave me alone.')
SAFE_TALKS = (
    ('Player of the Game', 5101, []),
    ('Player of the Game', 5102, a2_4('B2_AhemmusaSafe', 20, AHEMMUSA_20)),
    (None, -1, []),
    ('who are you', 5103, []),
    ('who are you', 5104, a2_4('B2_AhemmusaSafe', 35, AHEMMUSA_35)),
    (None, -1, []),
)
# a bribe's tries on the Persuasion window, in order: (success, the disposition it adds); from the model's opening
# disposition of 50, five successes of 8 in seven tries reach 90
BRIBES = ((True, 8), (False, 0), (True, 8), (True, 8), (False, 0), (True, 8), (True, 8))
PERSUADE_ROWS = {'bribe10': ('Bribe 10 Gold', 10), 'bribe100': ('Bribe 100 Gold', 100), 'admire': ('Admire', 0)}


class SafeRun(PotionRun):
    """PotionRun from Vos' dock: the run north and the swim to Ald Daedroth, the shrine's doors, the Standard Potion of
    Invisibility drunk, the Shadow Shield's casts (its charge: SHIELD_COST a use, the Magic list's report), Hlireni
    Indavel's Persuasion page (BRIBES: each try's outcome; PAID: the gold a try takes, the row's on success by default)
    and Drores Arvel's choice. FIXED: the selection of the shield puts the axe away, as the original's does
    (MAGIC-SELECT-ITEM-NOT-EQUIPPED-75 fixed): the equip after the cast is then done, else the window says the axe is
    already worn."""

    SHIELD_COST, SHIELD_FULL = 26, 125

    def persuade_start(self):
        """The disposition the Persuasion window opens at: the model's 50 (rung 60's Dratha: her own derived one)."""
        return 50

    def __init__(self, bribes=BRIBES, paid=None, charge=125.0, fixed=False, **kw):
        kw.setdefault('talks', SAFE_TALKS)
        super().__init__(**kw)
        self.bribes, self.paid, self.charge, self.fixed = bribes, paid, charge, fixed
        self.game['right'] = 'silver war axe'

    def persuade(self, word):
        """dbg autodialogue guided persuade:ACTION until N max M (engine/aga/src/aw_autodial_rules.c persuade_find,
        persuade_released, persuade_stop and persuade_done): the page opened, a try line each, the stop and the Back."""
        g = self.game
        m = re.match(r'^persuade:(\w+) until (\d+) max (\d+)$', word)
        kind, until, most = m.group(1), int(m.group(2)), int(m.group(3))
        label, cost = PERSUADE_ROWS[kind]
        sid = 'persuade:%s' % kind
        out = ['Autodialogue: guided, 1 step: %s' % sid,
               'Autodialogue: conversation open (%s), generation 1' % g['speaker'],
               'Autodialogue step 1/1 %s (persuade:entry): the persuasion page open, generation 2' % sid]
        start = disp = self.persuade_start()
        tries = 0
        for k, (won, rise) in enumerate(self.bribes):
            if disp >= until or tries >= most:
                break
            tries += 1
            gold = g['items'].get('gold_001', 0)
            took = (cost if won else 0) if self.paid is None else self.paid[k]
            g['items']['gold_001'] = gold - took
            out.append('Autodialogue step 1/1 %s: try %d/%d: %s: %s, disposition %d to %d%s' % (
                sid, tries, most, label, 'success' if won else 'failure', disp, disp + rise,
                ', gold %d to %d, theirs not known' % (gold, gold - took) if cost else ''))
            disp += rise
        if disp >= until:
            why = 'the goal reached (until %d)' % until
            out += ['Autodialogue step 1/1 %s: stopped after %d tr%s: %s, disposition %d to %d' % (
                        sid, tries, 'y' if tries == 1 else 'ies', why, start, disp),
                    'Autodialogue step 1/1 %s: OK: %s, disposition %d to %d in %d tr%s, the persuasion page closed by '
                    'its Back, generation 3' % (sid, why, start, disp, tries, 'y' if tries == 1 else 'ies'),
                    'Autodialogue: done: OK (1 step, %s)' % g['speaker']]
        else:
            why = 'the try limit (max %d)' % most
            out += ['Autodialogue step 1/1 %s: stopped after %d tr%s: %s, disposition %d to %d' % (
                        sid, tries, 'y' if tries == 1 else 'ies', why, start, disp),
                    'Autodialogue: done: FAILED step 1/1 %s: WRONG OUTCOME: the goal %d not reached: %s, disposition '
                    '%d to %d in %d tries, generation 2' % (sid, until, why, start, disp, tries)]
        return out

    def command(self, text, n):
        g = self.game
        if text.startswith('dbg autodialogue guided persuade:'):
            return self.persuade(text.split(' ', 3)[3])
        if text == 'aw_magic select shadow_shield':   # engine/aga/src/aw_icons.c AW_MagicCommand
            if g['items'].get('shadow_shield', 0) < 1:
                return ['Cannot select that: not an owned Cast Once / Cast When Used item.']
            self.selected = 'shadow_shield'
            if self.fixed:   # the original puts a Cast When Used item on when it is chosen: the axe put away
                g['right'] = None
            return ['Selected magic item: Shadow Shield.']
        if text == 'aw_magicfx spell list':   # engine/aga/src/aw_cast.c: the Magic list's report of the selected item
            return ['Selected item: Shadow Shield, charge %.1f of %d' % (self.charge, self.SHIELD_FULL)] \
                if self.selected == 'shadow_shield' else []
        if text == 'dbg cast now' and self.selected == 'shadow_shield':   # aw_cast.c use_item, the item's charge
            if self.charge < self.SHIELD_COST:
                return ['The item does not have enough charge.']
            self.charge -= self.SHIELD_COST
            g['invisible'] = True
            return ['Used Shadow Shield (when used): 2 effects, 1 left.']
        m = re.match(r'^dbg inventory equip "?([^"]+?)"?$', text)
        if m and m.group(1).lower() == g.get('right'):   # aw_winkeys_rules.c: a worn thing's action is Unequip
            oid = m.group(1).lower()
            return ['inventory: equip: REFUSED: already worn: %s ("%s") is worn (its action is Unequip); the inventory '
                    'window closed' % (oid, oid.title())]
        if text == 'dbg ready weapon':   # aw_fight.c stance_end: the axe in the right hand
            g['magic'] = False
            return ['dbg ready: weapon: OK in 0.6 s (1 step): readied: weapon Silver War Axe (silver war axe)']
        return super().command(text, n)


NEREVARINE = 'quests/main/from_ald_daedroth_safe_to_ahemmusa_nerevarine'
NEREVARINE_STEPS = 482   # tools/macro_library.py expands it to that many steps (each until's body once)
# rung 52's places (Morrowind.esm): the great statue of the Inner Shrine, active_dae_sheogorath_ad (4414 3537 50, the
# room's local the master over 4); Sinnammu Mirpal's walk, her naming (the model's INFO numbers; the master's text of
# each journal index, cut)
STATUE_REF = 470830
PLACES[STATUE_REF] = ('activator', 'active_dae_sheogorath_ad', INNER, None, None, '1104 884 13', None)
WALK_10 = ('Sinnammu Mirpal accompanies me to Ald Daedroth. If she can pass safely into the old sanctuary and see the '
           'great statue, she will name me Nerevarine.')
AHEMMUSA_40 = ('I have done as wise woman Sinnammu Mirpal has asked. I have brought her to the great statue beneath the '
               'ruins.')
AHEMMUSA_50 = ('Sinnammu Mirpal agrees that I have fulfilled my part of the bargain. Ald Daedroth is safe enough to be a '
               'refuge.')
ESCORT_TALKS = (
    ('accompany you', 5201, []),
    ('accompany you', 5202, a2_4('B2_AhemmusaWalk', 10, WALK_10)),
    ('name you Nerevarine', 5203, a2_4('B2_AhemmusaSafe', 50, AHEMMUSA_50) +
     ['Event: Item added (id: madstone, count 1, now 1)']),
    (None, -1, []),
)
SINNAMMU_GONE = 'Followers: sinnammu mirpal (ref %d), 260 units away: left behind, farther than 200' % SINNAMMU_REF


class EscortRun(SafeRun):
    """SafeRun outside Ald Daedroth with the shield's charge rung 51 leaves (CHARGE): the run and the swim back to the
    Ahemmusa camp, the yurt's Wait (dbg wait 8: the charge's return, 6 an hour), Sinnammu Mirpal's accompany you and its
    first answer (Goodbye: the window closes; she follows, mirpalFollow), and her escort: each door used and each map
    border walked over takes her along ("comes along"; LEFT: the crossing, counted from 1, where she is left behind and
    out of the scene after; DIES: the crossing where she dies; SILENT: no line at the crossings), the walks by walk path
    over the borders as the run does, her reads by the console (health 114, distance 40, package 3 while she follows,
    her height 0 on the water's surface); at the statue her script sets 40 and greets the player (GREETS False: it never
    runs), her naming ends her follow."""

    def __init__(self, charge=21.0, left=None, dies=None, silent=False, greets=True, **kw):
        kw.setdefault('talks', ESCORT_TALKS)
        super().__init__(charge=charge, **kw)
        self.left, self.dies, self.silent, self.greets = left, dies, silent, greets
        self.passed, self.depth = 0, 0

    def carried(self, out):
        """The follower's line after each door used and each map border walked over (aw_ambient.c
        AW_AmbientFollowersOf), while she follows."""
        g, res = self.game, []
        for x in out:
            res.append(x)
            if not g.get('follow') or not (x.startswith('interact: done: door used') or ql.BORDER.match(x)):
                continue
            self.passed += 1
            if self.passed == self.left:
                g['left'], g['follow'] = True, False
                res.append(SINNAMMU_GONE)
            elif self.passed == self.dies:
                g['sdead'], g['follow'] = True, False
                res += ['Event: Death (id: sinnammu mirpal, reference %d)' % SINNAMMU_REF,
                        'Event: Journal updated (id: B2_AhemmusaKill, index 1)',
                        'Followers: sinnammu mirpal (ref %d): not taken, dead' % SINNAMMU_REF]
            elif not self.silent:
                res.append('Followers: sinnammu mirpal (ref %d), 40 units away: comes along' % SINNAMMU_REF)
        return res

    def read(self, what):
        """The console's reads of her (aw_mwconsole.c, aw_mwhost.c)."""
        g = self.game
        fn = what.split()[0]
        if g.get('left'):
            return ['%s: no such %s here: sinnammu mirpal' % (fn, 'actor' if fn == 'gethealth' else 'reference')]
        if fn == 'gethealth':
            return ['gethealth -> %d' % (0 if g.get('sdead') else 114)]
        if fn == 'getdistance':
            return ['getdistance -> 160']
        if fn == 'getcurrentaipackage':
            return ['getcurrentaipackage -> %d' % (3 if g.get('follow') else 0)]
        return ['getpos Z -> 0']

    def command(self, text, n):
        self.depth += 1
        try:
            out = self.escorted(text, n)
        finally:
            self.depth -= 1
        return self.carried(out) if not self.depth else out

    def escorted(self, text, n):
        g = self.game
        m = re.match(r'^"sinnammu mirpal"->(gethealth|getdistance player|getcurrentaipackage|getpos z)$', text)
        if m:
            return self.read(m.group(1))
        if text == 'dbg wait 8' and g['map'] == AHEMMUSA_WISE:   # aw_wait.c debug_start, rest_end_line, debug_report
            self.charge = min(self.SHIELD_FULL, self.charge + 48)
            return ['dbg wait 8: waiting 8 hours from 20 Rain\'s Hand (Day 64) 2 p.m.; before: health 80/80, magicka '
                    '40/40, fatigue 150/200',
                    'rest: ended: a full wait of 8 hours; at map %s, Interior, cell "Ahemmusa Camp, Wise Woman\'s Yurt", '
                    'local -10 120 -60, facing N' % AHEMMUSA_WISE,
                    'dbg wait: after: health 80/80, magicka 40/40, fatigue 200/200; 8 of 8 hours passed; now 20 Rain\'s '
                    'Hand (Day 64) 10 p.m.; 240 frames, 0 of them asleep (GetPCSleep 1)',
                    'sleep scripts: WakeUpPC 0, placements 0 during the hours',
                    'dbg wait: OK (kind: full gameplay: the rest window\'s own code, its clicks skipped)']
        if text == 'dbg autodialogue guided choice:1' and g.get('speaker') == 'Sinnammu Mirpal':
            out = super().command(text, n)   # INFO 2682512249265228814: AiFollowCell, then Goodbye
            g['screen'], g['follow'] = 'game', True
            return out
        if text == 'dbg autodialogue guided link:name_you_nerevarine':
            g['follow'] = False   # INFO 212441521742418353: AiWander
            return super().command(text, n)
        if text == 'dbg goto ref %d walk path' % STATUE_REF:
            out = super().command(text, n)
            if g.get('follow') and self.greets:   # mirpalFollow near the statue: Journal 40, ForceGreeting, AiWander
                g['screen'], g['speaker'], g['follow'] = 'dialogue', 'Sinnammu Mirpal', False
                out += a2_4('B2_AhemmusaSafe', 40, AHEMMUSA_40)
            return out
        return super().command(text, n)

    def condition(self, cond, out):
        if cond.startswith('alive "sinnammu mirpal"'):
            ok = not self.game.get('left') and not self.game.get('sdead')
            return ok, 'sinnammu mirpal: %s' % ('alive (dead count 0)' if ok else 'not alive in this scene')
        return super().condition(cond, out)


# the Zainab and Erabenimsun rungs (53 to 57): their places, models and tests are in tests/test_quest_ladder_zainab.py
# (this module had reached the release's text limit, tools/release.py TEXT_LIMIT); the entries' names stay here for
# the lists of RoadNeedsTests, RungRecordTests and GoldLedgerTests, and Daynas Darys's travel rows (Morrowind.esm:
# Vos, Tel Mora, Dagon Fel) for the gold ledger's fare of rung 56's boat (stage_fare)
ZAINAB = 'quests/main/from_ahemmusa_nerevarine_to_zainab_task'
BRIDE = 'quests/main/from_zainab_task_to_zainab_bride_asked'
FALURA = 'quests/main/from_zainab_bride_asked_to_falura_presents'
ZAINAB_NEREVARINE = 'quests/main/from_falura_presents_to_zainab_nerevarine'
ERABENIMSUN_TASK = 'quests/main/from_zainab_nerevarine_to_erabenimsun_task'
WAR_LOVERS = 'quests/main/from_erabenimsun_task_to_war_lovers_dead'
ERABENIMSUN_NEREVARINE = 'quests/main/from_war_lovers_to_erabenimsun_nerevarine'
STRIDER_ROWS['Daynas Darys'] = [('Vos', 'vf2052', 19, 4), ('Tel Mora', 'vf2141', 19, 4), ('Dagon Fel', 'unread', 38, 9)]
# the Tribunal ladder's rung 2: Vivec's shipmaster on the Foreign Quarter's docks (Morrowind.esm, her travel records
# in the master's order; the v0.0.76-dev1 build's image/boot/id1/travel.txt gives the same rows, fares and hours)
STRIDER_ROWS['Ano Andaram'] = [('Hla Oad', 'vf0513', 22, 5), ('Ebonheart', 'vivec_city', 7, 1),
                               ('Molag Mar', 'vf2080', 19, 4), ('Tel Branora', 'vf2154', 21, 5)]


# the Telvanni Hortator's rungs (60 onward): their models and tests are in tests/test_quest_ladder_telvanni.py (this
# module had reached the release's text limit, tools/release.py TEXT_LIMIT); the entries' names stay here for the
# lists of RoadNeedsTests and RungRecordTests
DRATHA = 'quests/main/from_erabenimsun_nerevarine_to_dratha_vote'
# rung 59, the Erabenimsun Nerevarine's last (another worker's line): the entry whose named save rung 60 starts from;
# until it is in the library, the ladder's chain to rung 60 is refused by name (ladder_chain), and so is every test
# that reads the gold, the ranks or the fares through it
ERABENIMSUN = 'quests/main/from_war_lovers_to_erabenimsun_nerevarine'
ARYON = 'quests/main/from_dratha_vote_to_aryon_vote'
KIT = 'quests/main/from_aryon_vote_to_telvanni_kit'
GOTHREN = 'quests/main/from_telvanni_kit_to_gothren_dead'
NELOTH = 'quests/main/from_gothren_dead_to_neloth_vote'
THERANA = 'quests/main/from_neloth_vote_to_telvanni_named'
# rung 65's naming: B7_TelvanniHort's 50, 60 and 70 carry QSTF in Tribunal.esm and Bloodmoon.esm (not in Morrowind.esm),
# merged in load order: the quest reads finished from the naming on (Master Aryon's 70 still follows)
FINISHED.add(('B7_TelvanniHort', 50))
TELVANNI_HORT = 'quests/main/from_telvanni_named_to_telvanni_hortator'
# rung 66's robe: B7_TelvanniHort 70, QSTF the same way
FINISHED.add(('B7_TelvanniHort', 70))


class _ChartLib:
    """A library of the entries named, each with its last-pass row (None: none recorded)."""
    def __init__(self, entries):
        self.entries = {n: {'name': n, 'header': {'last-pass': lp} if lp else {'what': n}, 'errors': []}
                        for n, lp in entries.items()}

    def get(self, name):
        return self.entries.get(name)
