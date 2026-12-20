# SPDX-License-Identifier: GPL-3.0-only
"""The quest run's verdict (tools/quest_ladder.py; DBG-PLAYTHROUGH-73).

The logs here are made: the quest macro's own steps (tests/macros/quests/main/opening_seyda_to_caius.awdbg, read as
the game reads it: if, until with its tries, the handlers of on) are played against a small model of the game that
prints the lines the game prints (the step lines of the script executor, dbg goto and dbg interact, dbg autodialogue
and the Event lines of dbg events), in the forms of engine/aga/src/aw_exec.c, aw_interact.c, aw_autodial_rules.c and
aw_events.c. One run passes; the broken ones fail at each rung of the ladder, and the first rung without its evidence
is the one named. The same opening as a chain of segments (quests/main/opening_chain_to_hasphat, its calls expanded as
the executor expands them) is played the same way, with its next rung, Hasphat Antabolis's favor.
"""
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
CHAIN_STEPS = 218    # tools/macro_library.py expands it to that many steps
BOX = 'quests/main/chain_to_puzzle_box'
BOX_STEPS = 483      # tools/macro_library.py expands it to that many steps; 348 up to v0.0.74, with the console
                     # activate in reserve
INTERACT_WAITS = 5   # the box's use is the fifth 'waitfor line "interact: done" timeout 300' of the chain (the
                     # two shops' conversations before it since v0.0.75)
# what the other roads stand in for when a leg teleports (their stages' 'needs' in tools/quest_ladder.py)
ROAD_NEEDS = 'the walk across map borders'
# what the opening's preset character stands in for (its start stage's 'needs'): the opening's road is walked since
# v0.0.75, every leg (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75)
START_NEEDS = 'the ship, the docks and the census office played'
# rung 0's waypoint save seyda_released (quests/main/opening_restart_to_seyda), where rung 1 starts since v0.0.75: out of
# the census office in Seyda Neen with the orders and the package (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75)
SEYDA_RELEASED = {'map': 'seyda', 'journal': {'A1_1_FindSpymaster': 1},
                  'items': {'bk_a1_1_caiuspackage': 1, 'gold_001': 87}}
NOTES = 'quests/main/from_puzzle_box_to_hasphat_notes'
NOTES_STEPS = 150    # tools/macro_library.py expands it to that many steps
# what the waypoint save puzzle_box holds (the state at the end of the box chain's run, as its kept rung checks it)
# (the gold below is set from the ledger after it; rung 2's iron battle axe is carried from here to rung 15's sale)
PUZZLE_BOX = {'map': 'ri273ed45816', 'journal': {'A1_1_FindSpymaster': 18, 'A1_2_AntabolisInformant': 7},
              'items': {'misc_dwrv_ark_cube00': 1, 'gold_001': 287, 'bk_a1_1_caiuspackage': 0,
                        'iron battle axe': 1}}
SHARN = 'quests/main/from_hasphat_notes_to_sharn_orders'
SHARN_STEPS = 102    # tools/macro_library.py expands it to that many steps
# what the waypoint save hasphat_notes holds (as the notes rung's kept stage checks it)
HASPHAT_NOTES = {'map': 'bmfighters', 'journal': {'A1_1_FindSpymaster': 18, 'A1_2_AntabolisInformant': 15},
                 'items': {'misc_dwrv_ark_cube00': 0, 'bk_a1_2_antabolistocosades': 1, 'gold_001': 287,
                           'iron battle axe': 1}}
ERRAND = 'quests/main/from_sharn_orders_to_sharn_errand'
ERRAND_STEPS = 99    # tools/macro_library.py expands it to that many steps
# what the waypoint save sharn_orders holds (as the orders rung's kept stage checks it)
SHARN_ORDERS = {'map': 'bmcaius', 'journal': {'A1_1_FindSpymaster': 18, 'A1_2_AntabolisInformant': 20,
                                              'A1_4_MuzgobInformant': 1},
                'items': {'misc_dwrv_ark_cube00': 0, 'bk_a1_2_antabolistocosades': 0, 'gold_001': 287,
                          'iron battle axe': 1}}
SKULL = 'quests/main/from_sharn_errand_to_llevule_skull'
SKULL_STEPS = 67     # tools/macro_library.py expands it to that many steps
# what the waypoint save sharn_errand holds (as the errand rung's kept stage checks it)
SHARN_ERRAND = {'map': 'bmmages', 'journal': {'A1_1_FindSpymaster': 18, 'A1_2_AntabolisInformant': 20,
                                              'A1_4_MuzgobInformant': 12},
                'items': {'fireblade': 1, 'sc_taldamsscorcher': 2, 'sc_vitality': 2, 'gold_001': 287,
                          'iron battle axe': 1}}
CULT = 'quests/main/from_llevule_skull_to_sharn_notes'
CULT_STEPS = 199     # tools/macro_library.py expands it to that many steps (each until's body once)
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
    # this door yet, its local unknown), and the Hall of Centrifuge's upper door to the cells
    56717: ('door', 'in_hlaalu_door', 'bmfighters', None, None, '80 96 0', None),
    83130: ('door', 'door_dwrv_double00', 'vf1025', '0,-2', 'Molag Amur Region', 'unknown', '3360 -15807 3746'),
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
    # open world's map the v0.0.75-dev2 build gives cell 15,1, the Onyx Hall's door up to the Hall of Fyr
    67615: ('person', 'masalinie merian', 'bmmages', None, None, '-157 -270 -188', None),
    369092: ('door', 'in_impsmall_loaddoor_01', 'rib0a7ba650e', None, None, '113 14 48', None),
    361222: ('door', 'in_impsmall_loaddoor_01', 'ri1fde52a8fa', None, None, '608 1024 3440', None),
    102895: ('door', 'ex_t_door_01', 'vf2244', '15,1', "Azura's Coast Region", 'unknown', '124388 15689 492'),
    370835: ('door', 'ex_t_door_02', 'rie868f5df61', None, None, '-26 -217 74', None),
    # the way back from Tel Fyr (rung 27 since v0.0.75): the Onyx Hall's door out, Wolverine Hall's ground door on the
    # open world's map the v0.0.75-dev2 build gives cell 18,3, its Mages Guild's door and guide
    370824: ('door', 'ex_t_door_02', 'rie868f5df61', None, None, '24 60 10', None),
    47977: ('door', 'ex_imp_loaddoor_02', 'vf2380', '18,3', "Azura's Coast Region", 'unknown', '148992 27624 704'),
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
          361222: ('vf2380', 'map vf2380, Exterior, cell 18,3 (Azura\'s Coast Region), local unknown, global 148997 27500 '
                             '691, facing S'),
          102895: ('rie868f5df61', 'map rie868f5df61, Interior, cell "Tower of Tel Fyr, Onyx Hall", local 27 26 14, '
                                   'facing S'),
          370835: ('ri7f818982ea', 'map ri7f818982ea, Interior, cell "Tower of Tel Fyr, Hall of Fyr", local 999 980 '
                                   '3602, facing E'),
          370712: ('rie868f5df61', 'map rie868f5df61, Interior, cell "Tower of Tel Fyr, Onyx Hall", local -66 -218 78, '
                                   'facing S'),
          370824: ('vf2244', 'map vf2244, Exterior, cell 15,1 (Azura\'s Coast Region), local unknown, global 124384 '
                             '15858 492, facing N'),
          47977: ('ri1fde52a8fa', 'map ri1fde52a8fa, Interior, cell "Sadrith Mora, Wolverine Hall", local 640 1024 '
                                  '3432, facing N'),
          361234: ('rib0a7ba650e', 'map rib0a7ba650e, Interior, cell "Sadrith Mora, Wolverine Hall: Mage\'s Guild", '
                                   'local 112 48 40, facing W')}


def outdoors(mp):
    """1 when MP is a map of the open world among the places, or one of its frames (vfNNNN, the build's map of an open
    world cell; a run walks over the borders between these)."""
    return mp.startswith('vf') or any(p[2] == mp and p[3] for p in PLACES.values())


ROOMS = {'bmrazorhole': 'Balmora, The Razor Hole', 'ri17582fcd43': 'Pelagiad, Mebestien Ence: Trader',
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
         'rib0a7ba650e': "Sadrith Mora, Wolverine Hall: Mage's Guild", 'ri1fde52a8fa': 'Sadrith Mora, Wolverine Hall'}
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
APPRENTICE_STEPS = 100 # tools/macro_library.py expands it to that many steps (each until's body once)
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
         'ajira': {'p_restore_agility_s': ('Standard Restore Agility', 35, 1)},   # her chest
         'sharn gra-muzgob': {'p_restore_agility_s': ('Standard Restore Agility', 35, 3),   # her chest
                              'p_restore_health_s': ('Standard Restore Health Potion', 35, 5)},
         'thorek': {'iron battle axe': ('Iron Battle Axe', 50, 1)},   # his shelf
         'mebestian ence': {'silver war axe': ('Silver War Axe', 120, 1)},   # his chest
         'galbedir': {'sc_ondusisunhinging': ('Scroll of Ondusi\'s Unhinging', 73, 2),
                      'sc_divineintervention': ('Scroll of Divine Intervention', 63, 2)},
         'lloros sarano': {'p_restore_health_c': ('Cheap Restore Health', 15, 5),
                           'p_restore_health_b': ('Bargain Restore Health', 5, 5)},
         'llether vari': {'sc_ondusisunhinging': ('Scroll of Ondusi\'s Unhinging', 73, 2, RESTOCKS)}}   # his record: x-2
# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the trade terms of every merchant and guide of the main quest's ladder, read from
# their NPC_ records in Morrowind.esm (2026-12-19): (the record's disposition, its race, (Mercantile, Luck, Personality)).
# An autocalc record (a 12-byte NPDT, marked AUTO) has its stats worked out from its level, race and class by
# tools/prepare_combat.py autocalc, the rule engine/aga/src/aw_stats.c derive follows for the actor the engine prices
# with (aw_mwhost.c AW_MwscriptPersons reads its stats): Adondasi Sadalvel level 4, Blatta Hateria 13 (Pauper),
# Flacassia Fauseius 12 (Guild Guide), Navam Veran 0, Seldus Nerendus 3, Selvil Sareloth 1 (Caravaners), Talmeni Drethan
# 2 and Valveli Arelas 4 (Shipmasters)
AUTO = 'autocalc'
TRADERS = {'adondasi sadalvel': (50, 'Dark Elf', (33, 40, 37), AUTO), 'ajira': (50, 'Khajiit', (10, 50, 45)),
           'blatta hateria': (50, 'Imperial', (63, 50, 76), AUTO), 'codus callonus': (50, 'Imperial', (20, 40, 78)),
           'flacassia fauseius': (50, 'Imperial', (51, 40, 74), AUTO), 'folvys andalor': (50, 'Dark Elf', (10, 40, 66)),
           'galbedir': (50, 'Wood Elf', (10, 40, 45)), 'ilen faveran': (50, 'Dark Elf', (10, 40, 38)),
           'iniel': (50, 'High Elf', (6, 40, 57)), 'jobasha': (50, 'Khajiit', (30, 40, 79)),
           'llether vari': (50, 'Dark Elf', (10, 40, 44)),
           'lloros sarano': (50, 'Dark Elf', (10, 40, 55)), 'masalinie merian': (50, 'Breton', (41, 40, 64)),
           'mebestian ence': (50, 'Breton', (20, 40, 70)), 'nalcarya of white haven': (50, 'High Elf', (15, 50, 53)),
           'navam veran': (50, 'Dark Elf', (29, 40, 28), AUTO), 'nibani maesa': (50, 'Dark Elf', (10, 40, 79)),
           'seldus nerendus': (50, 'Dark Elf', (32, 40, 34), AUTO), 'selvil sareloth': (50, 'Dark Elf', (30, 40, 30), AUTO),
           'sharn gra-muzgob': (50, 'Orc', (10, 40, 45)), 'talmeni drethan': (50, 'Dark Elf', (36, 40, 52), AUTO),
           'thorek': (50, 'Nord', (25, 40, 35)), 'valveli arelas': (50, 'Dark Elf', (40, 40, 57), AUTO),
           'vevrana aryon': (50, 'Dark Elf', (7, 40, 51)), "ra'virr": (50, 'Khajiit', (20, 40, 59))}
# iBarterSuccessDisposition (Morrowind.esm GMST): what each accepted trade adds to the merchant's disposition for the
# rest of the conversation (engine/aga/src/aw_dialwin.c barter_disposition)
BARTER_SUCCESS = 1
# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the things the run sells, by record id: (the record's name, its value), Morrowind.esm
# (2026-12-19), the value the Sell page's offer is worked out from (aw_mwhost.c ware_of: the record's, the condition
# not counted); the thugs' gear of rung 10 (their NPC_ inventories: urven davor, ethys savil, favel gobor), the iron
# battle axe of rung 2, which the silver war axe of rung 7 replaced, and the two Scrolls of Taldam's Scorcher Sharn
# gra-Muzgob gives for her errand, which no rung reads
SOLD = {'sc_taldamsscorcher': ('Scroll of Taldam\'s Scorcher', 74),
'common_shoes_02': ('Common Shoes', 2), 'cloth bracer left': ('Cloth Left Bracer', 3),
        'cloth bracer right': ('Cloth Right Bracer', 3), 'common_pants_02': ('Common Pants', 4),
        'common_shirt_02_h': ('Common Shirt', 4), 'common_shirt_02_hh': ('Common Shirt', 4),
        'netch_leather_boots': ('Netch Leather Boots', 10), 'steel dagger': ('Steel Dagger', 20),
        'netch_leather_greaves': ('Netch Leather Greaves', 22), 'steel tanto': ('Steel Tanto', 28),
        'netch_leather_cuirass': ('Netch Leather Cuirass', 35),
        'netch_leather_boiled_cuirass': ('Boiled Netch Leather Cuirass', 37),
        'steel shortsword': ('Steel Shortsword', 40), 'iron battle axe': ('Iron Battle Axe', 50)}
# the merchants' own gold (NPC_ NPDT), which a sale takes from; the model's other merchants hold 1000
MERCHANT_GOLD = {"ra'virr": 600}
# the faction of each ladder speaker who has one (NPC_ ANAM), and the reactions the faction term reads (FACT ANAM/INTV:
# each speaker's faction toward the factions the player joins on the main quest, the Blades and the Ashlanders, and
# their own), from Morrowind.esm (2026-12-19)
SPEAKER_FACTION = {'ajira': 'mages guild', 'flacassia fauseius': 'mages guild', 'galbedir': 'mages guild',
                   'iniel': 'mages guild', 'masalinie merian': 'mages guild', 'sharn gra-muzgob': 'mages guild',
                   'nibani maesa': 'ashlanders', 'lloros sarano': 'redoran', 'folvys andalor': 'temple',
                   'ilen faveran': 'temple'}
FACTIONS = ('ashlanders', 'blades', 'mages guild', 'redoran', 'temple')
REACTIONS = {('ashlanders', 'ashlanders'): 3, ('ashlanders', 'blades'): -1, ('blades', 'blades'): 3,
             ('blades', 'ashlanders'): -1, ('mages guild', 'ashlanders'): -1, ('redoran', 'ashlanders'): -2,
             ('temple', 'blades'): -1, ('temple', 'ashlanders'): -1}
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
        st = lib.get(at)['header'].get('start') or {}
        at = st.get('from') if st.get('kind') == 'save' else None
    return chain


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


def prices(speaker, value, count=1, ranks=None, after=0, buying=True):
    """The gold of each of COUNT trades of a thing of VALUE on SPEAKER's page, one by one as dbg barter buy or sell
    makes them, AFTER trades accepted before in the same conversation (each trade raises the disposition the next is
    priced at: trade_terms)."""
    return [asked(speaker, value, buying=buying, ranks=ranks, trades=after + k) for k in range(count)]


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
    gold of each trade), each priced after the trades before it (the same rule as ladder_gold); none for a rung
    without that stage (the tests that need it then fail by name, not the module)."""
    found = [s for s in ql.QUESTS[quest]['stages'] if s['id'] == sid]
    if not found:
        return []
    spec = found[0]
    buying, rows, trades = spec['kind'] == 'buy', [], 0
    for item, count in spec.get('wares') or ((spec['item'], spec.get('count', 1)),):
        value = WARES[spec['speaker']][item][1] if buying else SOLD[item][1]
        rows.append((item, count, prices(spec['speaker'], value, count, ranks_at(quest), trades, buying)))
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
    page offers for it, from SOLD's record values) and its paid rides (the fare its master names, as the speaker's
    page asks it), each priced with the faction ranks the player holds at that stage (the joins and promotions of the
    stages before it); a buy or sell stage is one conversation, each of its trades one at a time, priced after the
    ones before it (prices). Read from tools/quest_ladder.py QUESTS, never typed."""
    chain = ladder_chain(last)
    out, ranks = [], {}
    for name in chain:
        changes = [('start', CENSUS_GOLD, 'the census office\'s gold')] if name == chain[0] else []
        for spec in ql.QUESTS[name]['stages']:
            for pat, _ in tuple(spec.get('effects') or ()) + tuple(spec.get('lines') or ()):
                m = GOLD.search(pat)
                if m:
                    n = int(m.group(1))
                    changes.append((spec['id'], -n if 'removed' in pat else n, 'reward or tribute'))
            if spec['kind'] in ('buy', 'sell'):   # one conversation: each trade raises the next one's disposition
                trades = 0
                for item, count in spec.get('wares') or ((spec['item'], spec.get('count', 1)),):
                    buying = spec['kind'] == 'buy'
                    value = WARES[spec['speaker']][item][1] if buying else SOLD[item][1]
                    each = prices(spec['speaker'], value, count, ranks, trades, buying)
                    trades += count
                    at = '%d' % each[0] if each[0] == each[-1] else '%d to %d' % (each[0], each[-1])
                    changes.append((spec['id'], -sum(each) if buying else sum(each),
                                    '%d %s %s %s' % (count, item, 'at' if buying else 'sold at', at)))
            if spec['kind'] == 'travel':
                m = FARE.search(spec.get('master', ''))
                if not m:   # an unread fare is never a free ride
                    raise ValueError('%s: travel stage %s names no fare in its master' % (name, spec['id']))
                fare = asked(spec['speaker'], int(m.group(1) or m.group(2)), fare=True, ranks=ranks)
                changes.append((spec['id'], -fare, 'the ride by %s' % spec['speaker']))
            ranks.update(rank_changes(spec))
        out.append((name, changes))
    return out


# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (the coordinator, 2026-12-19: the ledger never resets to zero; a shortfall is covered
# by a counted sale of loot or named as a gap with its size): the rungs where the gold at the asked prices runs short and
# no counted sale of loot picked up on the road covers it yet. Each is named here; its size is the ledger's own
# (ledger()), never typed. None since rung 15's sale (gearsale, the coordinator's decision of 2026-12-19: the two
# Exclusive Restore Health of rung 20 left on Folvys Andalor's page, the thugs' gear of rung 10 sold to Ra'Virr): up to
# then rung 16 (the healing for the wraith on Nibani Maesa's page) lacked 67 and rung 18 (the two rides back to Caius,
# paid before his 800) 49. The tomb's foes (quests/main/tomb_walk_to_llevule_skull) are fought only when they attack,
# so no body there is certain, and loot that may not be there is never counted.
GAPS = {}


def ledger(last):
    """The ladder's gold as the run carries it to the entry LAST: ladder_gold's changes in order with the purse after
    each, [(entry, [(stage id, change, what, purse after)])]. Where a change would take the purse below nothing in a
    rung GAPS names, a gap line before it covers exactly the shortfall ('gap: ...', named, its size the shortfall), so
    the rows after it hold what the run carries once that gold is earned; below nothing in a rung GAPS does not name is
    a ValueError. The purse is never set back to nothing."""
    out, purse = [], 0
    for name, changes in ladder_gold(last):
        rows = []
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
            own = [c for st, c, _, _ in mine if st == spec['id']]
            points[(name, spec['id'])] = purse + sum(c for c in own if c > 0)
            purse += sum(own)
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


class MadeRun:
    """The macro played against the model. CHANGE maps (step text, its occurrence from 1) to what differs there:
    out (the lines it prints instead), game (the model's state set after it), event (an event while it waits, whose
    handler stops the run). HOSTILE: the road legs (by reference) where someone fights the player on the first try.
    CUT: the log ends after that many step lines, with no done line. QUEST and TOTAL: the macro played (its calls
    expanded) and its step count. SAVED: the state a waypoint save holds, loaded before the script (map, journal,
    items); TALKS: the conversations of this run, in order."""

    def __init__(self, change=None, hostile=(), cut=None, quest=QUEST, total=155, saved=None, talks=None):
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
        self.ended = 0
        self.talk = 0
        self.prev = []
        self.handlers = {}
        self.failed = None
        self.bid, self.of, self.answers = 'q1', 64, 0   # the batch whose steps run (a handler's: ID.on-EVENT-R)

    # -- the log --
    def step_line(self, no, text, state, detail='', secs=0.1, tries=None):
        self.k += 1
        if self.cut is not None and self.k > self.cut and self.bid == 'q1':
            raise Stop()
        shown = 'try %d/%d: %s' % (tries[0], tries[1], text) if tries and tries[0] > 1 else text
        self.lines.append('batch %s step %d/%d %s in %.1f s: %s%s at %s:%d' % (
            self.bid, (self.k - 1) % self.of + 1, self.of, state, secs, shown, ' (%s)' % detail if detail else '',
            self.origin, no))

    def say(self, lines):
        self.lines += lines
        return lines

    # -- the model --
    def events(self, out):
        """The model's state after the Event lines printed."""
        for x in out:
            m = re.match(r'^Event: Journal updated \(id: (\S+), index (\d+)\)', x)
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

    def walked(self, auto, ref, n):
        """A walk (dbg goto or interact ... walk path): the model's auto way AUTO without its teleport. Its start line
        says walk; where the model's auto way takes the teleport, the walk fails instead, the player left where it
        began (engine/aga/src/aw_interact.c: a walk does not go through doors, and never teleports)."""
        at = self.game['map']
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
        """A run (dbg goto or interact ... run path) over the open world's map borders: the player's own run key along
        the grid and straight, the next map loaded by the game's own handoff at its border (engine/aga/src/aw_interact.c
        cross_frame), the plan made again there. A target of the open world on another map of it is reached that way,
        the borders walked over named on the done line; anything else is the walk's (walked above)."""
        at = self.game['map']
        mp, cell = PLACES[ref][2], PLACES[ref][3]
        if not cell or mp == at or not outdoors(at):
            return [x.replace('; by walk over', '; by run over') for x in self.walked(auto, ref, n)]
        out = [x.replace('; by auto, over the path grid', '; by run over the path grid') for x in self.command(auto, n)]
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
        who = (g.get('speaker') or '').lower()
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
        m = re.match(r'^dbg barter sell ("[^"]+"|\S+)(?: (\d+))?$', text)
        if m:
            return self.sell(m.group(1).strip('"').lower(), int(m.group(2) or 1))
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

    def sell(self, item, count):
        """dbg barter sell ITEM COUNT (aw_barter_rules.c AW_BarterSell): the page's Sell row, the thing's row, one trade
        a time at the offer then, the gold from the merchant's purse."""
        g = self.game
        who, ref = g['speaker'].lower(), g.get('speaker_ref', 0)
        trades, purse = g['trades'], g['merchant_gold']
        gold, have = g['items'].get('gold_001', 0), g['items'].get(item, 0)
        merchant = purse.get(who, MERCHANT_GOLD.get(who, 1000))
        name = SOLD[item][0] if item in SOLD else item
        if item not in SOLD or have < count:
            return ['barter: sell: REFUSED: not carried: %d %s "%s" asked, the player carries %d; the Barter page '
                    'closed' % (count, item, name, have)]
        out, each, now, left = [], [], gold, merchant
        for k in range(count):
            price = self.price(who, SOLD[item][1], buying=False)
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
        return out + ['barter: sell: done: %d %s ("%s") to %s (reference %d) for %d gold (%s), gold %d -> %d, carried '
                      '%d -> %d, the merchant\'s gold %d -> %d; the Barter page closed' % (
                          count, item, name, g['speaker'], ref, got, self.each(each), gold, gold + got, have,
                          have - count, merchant, merchant - got)]

    def command(self, text, n):
        g = self.game
        m = WALKED.match(text)
        if m:   # the model's own way to the target, as auto would take it, its teleport refused (walked above)
            return self.walked(m.group(1) + ' auto path', int(m.group(2)), n)
        m = RAN.match(text)
        if m:   # the same by the run key, over the map borders of the open world (ran above)
            return self.ran(m.group(1) + ' auto path', int(m.group(2)), n)
        if text.startswith('echo '):
            return [text[5:]]
        if text == 'dbg goto status':   # quests/main/seg_walked_door_leg's loop: the walk before it has ended
            return ['goto: nothing runs']
        if text == 'dbg aw hors':
            g.update(map='seyda', screen='game', alive=True)
            g['journal']['A1_1_FindSpymaster'] = 1
            g['items'].update({'bk_a1_1_caiuspackage': 1, 'gold_001': 87})
            return ['Event: Journal updated (id: A1_1_FindSpymaster, index 1)',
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
                return [start] + USES[ref] + [
                    'interact: done: item taken: %s (%s carried 1, was 0); at %s; full gameplay; route straight' % (
                        oid, oid, self.place(ref))]
            else:
                g['screen'], g['speaker'], g['speaker_ref'] = 'dialogue', oid.title(), ref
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
        if text == 'aw_quicksave':
            self.saved = {'journal': dict(g['journal']), 'items': dict(g['items'])}
            return ['Saved Quicksave (204800 bytes, generation 9).']
        if text == 'aw_quickload':
            g['journal'], g['items'] = dict(self.saved['journal']), dict(self.saved['items'])
            return ['Game restored: Hors.']
        if text.startswith('dbg fightallhostiles'):
            g['hostile'] = False
            return ['dbg fightallhostiles: enemy 1: cliff racer (reference 9001, creature), 300 units away',
                    'dbg fightallhostiles: OK: all enemies down after 12.0 s: 1 enemy, 1 killed, 0 failed: 9 swings, '
                    '6 hits, 3 misses, 40 health dealt, 8 taken, 1 blocked, 0 heals; once']
        m = re.match(r'^dbg quest (\S+)$', text)
        if m:   # aw_questdbg.c show(): its head line
            q, v = m.group(1), g['journal'].get(m.group(1), 0)
            return ['%s (%s): stage %d now, %s; 6 stages' % (TITLES.get(q, q), q, v,
                                                             'finished' if (q, v) in FINISHED else 'active')]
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
        if text == 'dbg ready weapon':   # aw_fight.c stance_end
            return ['dbg ready: weapon: OK in 0.6 s (1 step): iron battle axe']
        m = re.match(r'^"?([a-z0-9_]+)"?->activate$', text, re.I)
        if m:   # aw_mwhost.c console_special: the use passed to the object's own script, then its lines
            ref = next(r for r, p in PLACES.items() if p[1] == m.group(1).lower())
            return ['activate: used; its script\'s OnActivate takes it (reference %d).' % ref] + USES[ref]
        if text.startswith('dbg events'):
            return ['Events: %s' % text[11:]]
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
        if kind == 'health':
            return True, 'health 80 of 80'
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
        """EVENT while TEXT waits: its handler (the on line's macro) runs and stops the run."""
        name, words = self.handlers[event]
        self.lines.append('batch q1 event %s: handler %s' % (event, name))
        self.lines.append('batch q1.on-%s-1 accepted: 4 steps, the handler of %s for step %d/64 of q1, within 3000 s'
                          % (event, event, (self.k % 64) + 1))
        hsteps = script_lines(HANDLER)
        for i, (hno, ht) in enumerate(hsteps, 1):
            ht = ht.replace('$1', words)
            state, detail = 'completed', ''
            if ht.startswith('echo '):
                self.lines.append(ht[5:])
            elif ht == 'dbg screen':
                self.lines.append('aw-screen 1 {"r":"report","seq":8,"top":"%s"}' % event)
            elif ht.startswith('assert '):
                state, detail = 'failed', 'assert failed: map %s, screen %s' % (self.game['map'], event)
            self.lines.append('batch q1.on-%s-1 step %d/%d %s in 0.1 s: %s%s at %s:%d' % (
                event, i, len(hsteps), state, ht, ' (%s)' % detail if detail else '', HANDLER.name, hno))
        self.lines.append('batch q1.on-%s-1 done: failed (3 completed, 1 failed) in 1.3 s' % event)
        self.step_line(no, text, 'failed', 'handler %s step %d/%d failed: assert screen stopped-by-%s' % (
            name, len(hsteps), len(hsteps), words), secs=20.0)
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

    def mark(self):
        """Where a step of the batch starts in the lines (an until's end reads the last two: aw_exec.c, line_seen)."""
        self.marks = getattr(self, 'marks', [])
        self.marks.append(len(self.lines))

    def run_step(self, no, text, tries=None):
        self.mark()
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
            if text.startswith('assert '):   # a waitfor's lines came while it waited: the next step sees them too
                self.prev = []
            return
        out = self.gold_events(self.window_word(text, n))    # the model goes on as the game would, whatever this run
        out = ch.get('out', out)                              # prints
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
                self.mark()     # the if and its end are steps of their own (an until's end may read them)
                ok, seen = self.condition(text.split(' ', 1)[1], self.prev)
                self.step_line(no, text, 'completed', '%s: %s' % (
                    'true, then' if ok else 'false, else' if at is not None else 'false, to its end', seen))
                if ok:
                    self.play(then)
                    if at is not None:
                        self.mark()
                        self.step_line(body[at][1], 'else', 'completed', 'the then part ran: to its end')
                        for b in other:
                            self.step_line(b[1], b[2], 'skipped')
                else:
                    for b in then + ([body[at]] if at is not None else []):
                        self.step_line(b[1], b[2], 'skipped')
                    self.play(other)
                self.mark()
                self.step_line(end, 'end', 'completed')
            else:
                _, no, text, body, end = node
                tries = int(re.search(r' tries (\d+)$', text).group(1))
                self.step_line(no, text, 'completed')
                for t in range(1, tries + 1):
                    ref = re.search(r' ref (\d+) ', ' '.join(b[2] for b in body if b[0] == 'step'))
                    if ref:   # a loop of uses or walks of a reference: someone fights the player on its first try
                        self.game['hostile'] = bool(t == 1 and int(ref.group(1)) in self.hostile)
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
                    since = tail[-2] if len(tail) >= 2 else first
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
        return 'QUEST RESULT PASS: rungs 0 to 9 held; %s' % rest
    return ('QUEST RESULT INTERVENED (not a played pass): %s held only by a declared intervention; the other rungs 0 to 9 '
            'held; %s' % ('; '.join(by), rest))


def flown(stage, needs='no capability named'):
    """A stage whose goto or interact teleported: its rung 2 held by teleport, NEEDS the capability it stands in for."""
    return 'stage %s rung 2 by teleport (needs: %s)' % (stage, needs)


def bypass(stage, shortcut, rung=None, needs='no capability named'):
    """A stage that ran a declared bypass (tools/macro_library.py BYPASSES), at RUNG (0 in the start stage)."""
    return 'stage %s%s by %s (needs: %s)' % (stage, '' if rung is None else ' rung %d' % rung, shortcut, needs)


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


class LadderTests(unittest.TestCase):
    def assertFails(self, lines, rung, stage, *words):
        v, line = judge(lines)
        self.assertIsNotNone(v, 'no run read')
        prefix = 'QUEST RESULT FAIL rung %d %s (stage %s): ' % (rung, ql.RUNGS[rung], stage)
        self.assertTrue(line.startswith(prefix), '%s\nexpected: %s' % ('\n'.join(v.lines()), prefix))
        for w in words:
            self.assertIn(w, line)
        return v

    def test_the_macros_stages_are_the_verdicts(self):
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in script_lines(MACRO)
                 if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[QUEST]['stages']])
        legs = [t for _, t in script_lines(MACRO) if t.startswith('echo ladder road: leg ')]
        self.assertEqual(len(legs), ql.QUESTS[QUEST]['stages'][1]['legs'])

    def test_a_good_run_passes(self):
        lines = MadeRun().log()
        v, line = judge(lines)
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: every road leg walked, four of them over a map border, from rung 0's save
        # (up to v0.0.74 the character preset at the start held it as INTERVENED): a played pass
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 9 legs, 9 without a teleport',
                         '\n'.join(v.lines()))
        self.assertEqual([lg['outcome'] for lg in v.legs], ['reached'] * 8 + ['door used'])
        self.assertEqual([lg['kind'] for lg in v.legs], ['waypoint-assisted'] * 9)
        self.assertEqual([lg['route'].split(', 2 plans, ')[-1] for lg in v.legs if ' map border' in lg['route']], [
            '1 map border walked over (seyda to vf0930)', '1 map border walked over (vf0930 to vf0939)',
            '1 map border walked over (vf0939 to vf0940)', '1 map border walked over (vf0940 to balmora)'])
        self.assertEqual(len(v.infos), 6)
        self.assertIn('topic:report to caius cosades: topic "Report to Caius Cosades", INFO entry 4101',
                      v.infos[0]['picked'])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok]
        for stage, rung in (('start', 0), ('road', 2), ('report', 1), ('report', 8), ('orders', 6), ('hasphat', 7),
                            ('kept', 9)):
            self.assertIn((stage, rung), rungs)
        self.assertEqual(v.as_json()['result'], 'PASS')

    def test_the_run_starts_from_rung_0s_save(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: no preset character in rung 1 (the chains of segments keep it)
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(QUEST)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'seyda_released',
                                                'from': 'quests/main/opening_restart_to_seyda'})
        self.assertNotIn('character-preset', e['header']['shortcuts'])
        texts = [x for _, x in chain_lines(MACRO)]
        self.assertNotIn('dbg aw hors', texts)
        self.assertIn('dbg aw hors', [x for _, x in chain_lines(ROOT / 'tests/macros' / (CHAIN + '.awdbg'))])

    def test_the_command_line(self):
        with tempfile.TemporaryDirectory() as d:
            good, bad, none = Path(d) / 'good.log', Path(d) / 'bad.log', Path(d) / 'none.log'
            good.write_text('\n'.join(MadeRun().log()) + '\n', encoding='utf-8')
            bad.write_text('\n'.join(MadeRun(change={('aw_quickload', 1): {
                'game': {'journal': {'A1_2_AntabolisInformant': 0}}}}).log()) + '\n', encoding='utf-8')
            none.write_text('Created Hors: Nord, Barbarian, The Steed; walked out of the census office.\n',
                            encoding='utf-8')
            # the opening's run starts from rung 0's save since v0.0.75: a played pass, exit 0
            for path, code, word in ((good, 0, 'QUEST RESULT PASS'), (bad, 1, 'QUEST RESULT FAIL rung 9'),
                                     (none, 2, 'QUEST RESULT NONE')):
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(ql.main([str(path)]), code)
                self.assertIn(word, out.getvalue())
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(ql.main([str(bad), '--json']), 1)
            self.assertIn('"rung": 9', out.getvalue())

    def test_a_retried_leg_and_a_fight_still_pass(self):
        lines = MadeRun(hostile=[363600], change={
            ('dbg goto ref 341492 run path', 1): {'out': goto(341492, 'failed: blocked')}}).log()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT PASS'), '\n'.join(v.lines()))
        self.assertEqual([(lg['fights'], lg['tries']) for lg in v.legs[:4]], [(0, 1), (1, 1), (0, 2), (0, 1)])
        self.assertIn('leg 3: reached, waypoint-assisted', '\n'.join(v.lines()))

    def test_rung_0_the_start_state(self):
        # the save's state, read after its load (rung 1 starts from rung 0's save seyda_released since v0.0.75)
        self.assertFails(MadeRun(saved=dict(SEYDA_RELEASED, journal={'A1_1_FindSpymaster': 0})).log(),
                         0, 'start', 'assert journal A1_1_FindSpymaster = 1', 'stage 0')
        self.assertFails(MadeRun(saved=dict(SEYDA_RELEASED, map='bmcaius')).log(), 0, 'start', 'assert map seyda')
        # a log that ends before the state checks after the load fails rung 0 naming what was not checked
        # (DBGSCRIPT-WAITFOR-LINE-LOST-IN-LOAD-74)
        self.assertFails(MadeRun(cut=3).log(), 0, 'start', 'no completed check after the load of the journal '
                         'A1_1_FindSpymaster at 1, the package bk_a1_1_caiuspackage carried')
        self.assertFails(MadeRun(cut=5).log(), 0, 'start', 'no completed check after the load of the package '
                         'bk_a1_1_caiuspackage carried')

    def test_rung_1_the_npc_present_in_its_cell(self):
        self.assertFails(MadeRun(change={('dbg interact ref 32637 walk path', 1): {'game': {'alive': False}}}).log(),
                         1, 'report', 'waitfor alive "caius cosades"', 'dead')
        self.assertFails(MadeRun(change={('dbg interact ref 67647 walk path', 1): {'out': [
            'interact: done: failed: missing reference: caius cosades is not alive in its scene now (dead, disabled or '
            'not placed); at map bmcaius, Interior, cell "Balmora, Caius Cosades\' House", local 40 -57 64, facing E; '
            'full gameplay; route none']}}).log(), 1, 'report', 'failed: missing reference')

    def test_rung_2_the_approach(self):
        v = self.assertFails(MadeRun(change={('dbg goto ref 6130 run path', i): {'out': goto(6130, 'failed: no route')}
                                             for i in range(1, 5)}).log(),
                             2, 'road', 'leg 4 of 9', 'not true after 4 tries', 'goto: done: failed: no route')
        self.assertEqual(v.legs[3]['tries'], 4)
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the opening's road is walked from its first leg: a leg that came by
        # teleport fails the road, never held as an intervention
        self.assertFails(MadeRun(change={('dbg goto ref 6130 run path', 1): {
            'out': goto(6130, 'reached', 'teleport-assisted')}}).log(),
            2, 'road', 'leg 4 teleported where the walk is played (legs 1 to 9)')
        self.assertFails(MadeRun(change={('waitfor line "goto: done" timeout 900', 6): {'event': 'death'}}).log(),
                         2, 'road', 'leg 6 of 9', 'interrupted by death')
        self.assertFails(MadeRun(change={('dbg interact ref 67647 walk path', 1): {'out': [
            'interact: done: failed: not reached: caius cosades 120 units away after 30 s; at map bmcaius, Interior, '
            'cell "Balmora, Caius Cosades\' House", local 40 -57 64, facing E; waypoint-assisted; route grid, 2 of 5 '
            'points walked, 0 seams, 0 side steps, 2 times round']}}).log(), 2, 'report', 'failed: not reached')
        self.assertFails(MadeRun(cut=60).log(), 2, 'road', 'of 9 legs')

    def test_rung_3_the_dialogue_window(self):
        self.assertFails(MadeRun(change={('dbg interact ref 67647 walk path', 1): {'out': [
            'interact: done: nothing happened: caius cosades (reference 67647); at map bmcaius, Interior, cell '
            '"Balmora, Caius Cosades\' House", local 40 -57 64, facing E; full gameplay; route straight']}}).log(),
            3, 'report', 'interact: done: nothing happened')
        # the form the engine prints (aw_interact.c fail()): the use reached the speaker and opened no window, so
        # the approach held and the window is the rung that failed
        self.assertFails(MadeRun(change={('dbg interact ref 67647 walk path', 1): {'out': [
            'interact: done: failed: nothing happened: caius cosades no window, other scene, item, mover or door '
            'changed in 4 s after the use; at map bmcaius, Interior, cell "Balmora, Caius Cosades\' House", local '
            '40 -57 64, facing E; full gameplay; route straight']}}).log(),
            3, 'report', 'interact: done: failed: nothing happened')
        # a use that never got there is still the approach
        self.assertFails(MadeRun(change={('dbg interact ref 67647 walk path', 1): {'out': [
            'interact: done: failed: not reached: caius cosades (reference 67647); at map bmcaius, Interior, cell '
            '"Balmora, Caius Cosades\' House", local 40 -57 64, facing E; full gameplay; route straight']}}).log(),
            2, 'report', 'interact: done: failed: not reached')
        self.assertFails(MadeRun(change={('dbg autodialogue guided topic:orders', 1): {'out': [
            'Autodialogue: REFUSED: no conversation open (talk to someone first, or give id and the speaker)']}}).log(),
            3, 'orders', 'no conversation open')

    def test_rung_4_the_topic_offered(self):
        self.assertFails(MadeRun(change={('dbg autodialogue guided topic:report_to_caius_cosades', 1): {'out': [
            'Autodialogue: guided, 1 step: topic:report to caius cosades',
            'Autodialogue: conversation open (Caius Cosades), generation 1',
            'Autodialogue: done: FAILED step 1/1 topic:report to caius cosades: TARGET NOT FOUND: expected topic:report '
            'to caius cosades, not in the conversation\'s targets (lit: nothing) (generation 1, pointer 160 100)']}}
        ).log(), 4, 'report', 'TARGET NOT FOUND')

    def test_rung_5_the_info_picked(self):
        self.assertFails(MadeRun(change={('dbg autodialogue guided choice:1', 1): {'out': [
            'Autodialogue: guided, 1 step: choice:1',
            'Autodialogue: conversation open (Caius Cosades), generation 2',
            'Autodialogue: done: FAILED step 1/1 choice:1: HOVER FAILED: choice:1 not lit under the pointer at 210 '
            '120 (generation 2, pointer 210 120)']}}).log(), 5, 'report', 'HOVER FAILED')
        self.assertFails(MadeRun(change={('dbg autodialogue guided choice:1', 3): {'out': [
            'Autodialogue: guided, 1 step: choice:1',
            'Autodialogue: conversation open (Caius Cosades), generation 1',
            'Autodialogue: done: FAILED step 1/1 choice:1: TARGET NOT FOUND: expected choice:1, not in the '
            'conversation\'s targets (lit: nothing) (generation 1, pointer 160 100)']}}).log(), 5, 'hasphat',
            'TARGET NOT FOUND')

    def test_rung_6_its_script_run(self):
        talk = ['Autodialogue: guided, 1 step: choice:1', 'Autodialogue: conversation open (Caius Cosades), generation 2',
                'Autodialogue step 1/1 choice:1: OK: topic "Report to Caius Cosades", INFO entry 4102, generation 3',
                'Autodialogue: done: OK (1 step, Caius Cosades)']
        self.assertFails(MadeRun(change={('dbg autodialogue guided choice:1', 1): {'out': talk}}).log(),
                         6, 'report', 'waitfor item bk_a1_1_caiuspackage = 0')
        # the answer that sets the journal also joins the Blades: neither happened, so its script did not run
        talk2 = ['Autodialogue: guided, 1 step: choice:1', 'Autodialogue: conversation open (Caius Cosades), generation 3',
                 'Autodialogue step 1/1 choice:1: OK: topic "Report to Caius Cosades", INFO entry 4104, generation 4',
                 'Autodialogue: done: OK (1 step, Caius Cosades)']
        self.assertFails(MadeRun(change={('dbg autodialogue guided choice:1', 2): {'out': talk2}}).log(),
                         6, 'report', 'the Blades joined')

    def test_rung_7_the_journal_index(self):
        talk = [
            'Autodialogue: guided, 1 step: topic:orders', 'Autodialogue: conversation open (Caius Cosades), generation 1',
            'Autodialogue step 1/1 topic:orders: OK: topic "orders", INFO entry 4210, generation 2',
            'Autodialogue: done: OK (1 step, Caius Cosades)',
            'Event: Item added (id: gold_001, count 200, now 287)']
        self.assertFails(MadeRun(change={('dbg autodialogue guided topic:orders', 1): {'out': talk}}).log(),
                         7, 'orders', 'waitfor journal A1_1_FindSpymaster = 18', 'stage 14')

    def test_rung_8_the_notice(self):
        talk = [x for x in ['Autodialogue: guided, 1 step: topic:orders',
                            'Autodialogue: conversation open (Caius Cosades), generation 1',
                            'Autodialogue step 1/1 topic:orders: OK: topic "orders", INFO entry 4210, generation 2',
                            'Autodialogue: done: OK (1 step, Caius Cosades)'] + TALKS[3][2]
                if not x.startswith('Event: Journal notice')]
        lines = MadeRun(change={('dbg autodialogue guided topic:orders', 1): {
            'out': talk, 'game': {'journal': {'A1_1_FindSpymaster': 18}, 'items': {'gold_001': 287}}}}).log()
        self.assertIn('dbgscript %s done: completed' % ORIGIN, lines[-1])
        self.assertFails(lines, 8, 'orders', 'no Journal notice line with')

    def test_rung_8_the_notice_before_its_journal_line(self):
        """The engine's own order (aw_events.c): the notice, then the journal line and its entry; seen on the first run
        of the chain on the v0.0.74-dev4 image, where the notice before the journal line was judged missing."""
        events = [x for x in TALKS[3][2] if not x.startswith('Event: Journal notice')]
        events.insert(0, 'Event: Journal notice (text: Your journal has been updated., shown)')
        talk = ['Autodialogue: guided, 1 step: topic:orders',
                'Autodialogue: conversation open (Caius Cosades), generation 1',
                'Autodialogue step 1/1 topic:orders: OK: topic "orders", INFO entry 4210, generation 2',
                'Autodialogue: done: OK (1 step, Caius Cosades)'] + events
        lines = MadeRun(change={('dbg autodialogue guided topic:orders', 1): {
            'out': talk, 'game': {'journal': {'A1_1_FindSpymaster': 18}, 'items': {'gold_001': 287}}}}).log()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT PASS'), '\n'.join(v.lines()))
        rung8 = [why for s, r, ok, why in v.report if s == 'orders' and r == 8 and ok]
        self.assertEqual(rung8, ['Event: Journal notice (text: Your journal has been updated., shown)'])

    def test_rung_8_a_notice_of_an_earlier_update_does_not_count(self):
        """A notice before an EARLIER journal line belongs to that line, not to this one."""
        events = [x for x in TALKS[3][2] if not x.startswith('Event: Journal notice')]
        events = ['Event: Journal notice (text: Your journal has been updated., shown)',
                  'Event: Journal updated (id: A1_1_FindSpymaster, index 15)'] + events
        talk = ['Autodialogue: guided, 1 step: topic:orders',
                'Autodialogue: conversation open (Caius Cosades), generation 1',
                'Autodialogue step 1/1 topic:orders: OK: topic "orders", INFO entry 4210, generation 2',
                'Autodialogue: done: OK (1 step, Caius Cosades)'] + events
        lines = MadeRun(change={('dbg autodialogue guided topic:orders', 1): {
            'out': talk, 'game': {'journal': {'A1_1_FindSpymaster': 18}, 'items': {'gold_001': 287}}}}).log()
        self.assertFails(lines, 8, 'orders', 'no Journal notice line with')

    def test_rung_9_kept_over_a_save(self):
        self.assertFails(MadeRun(change={('aw_quickload', 1): {
            'game': {'journal': {'A1_2_AntabolisInformant': 0}}}}).log(),
            9, 'kept', 'assert journal A1_2_AntabolisInformant = 1')
        self.assertFails(MadeRun(change={('aw_quickload', 1): {'out': ['Load refused: no quicksave']}}).log(),
                         9, 'kept', 'Game restored')

    def test_no_run_and_another_run_after_it(self):
        self.assertIsNone(ql.verdict(['batch x step 1/1 completed in 0.1 s: echo ladder start: x']))
        lines = MadeRun(saved=dict(SEYDA_RELEASED, journal={'A1_1_FindSpymaster': 0})).log()
        v, line = judge(lines + MadeRun().log())
        # the last run in the log is judged
        self.assertTrue(line.startswith('QUEST RESULT PASS'), line)

    def test_the_chain_is_the_opening_cut_at_its_rungs(self):
        steps = chain_lines(ROOT / 'tests' / 'macros' / (CHAIN + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[CHAIN]['stages']])
        # the segments hold the opening's own lines in its order; the next rung goes in before the end
        texts, opening = [t for _, t in steps], [t for _, t in chain_lines(MACRO)]   # its save calls expanded
        # (from the road on: the chain starts from the preset character, quests/main/seg_start, the opening from rung
        # 0's save seyda_released since v0.0.75)
        ra = next(i for i, t in enumerate(texts) if t.startswith('echo ladder road:'))
        ro = next(i for i, t in enumerate(opening) if t.startswith('echo ladder road:'))
        self.assertIn('dbg aw hors', texts[:ra])
        self.assertNotIn('dbg aw hors', opening[:ro])
        a = next(i for i, t in enumerate(texts) if t.startswith('echo ladder guild:'))
        b = next(i for i, t in enumerate(texts) if t.startswith('echo ladder end:'))
        self.assertEqual(texts[ra:a], opening[ro:ro + a - ra])
        self.assertTrue(opening[ro + a - ra].startswith('echo ladder end:'))
        self.assertEqual(texts[b + 1:], opening[ro + a - ra + 1:])

    def test_the_chain_and_its_next_rung(self):
        v, line = judge(MadeRun(quest=CHAIN, total=CHAIN_STEPS).log())
        # the guild's road walked too (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): the door out of Caius's house, the guild's
        # door and Hasphat, none teleported
        self.assertEqual(line, held_by(OPENING_HELD,
                                       'the road 12 legs, 12 without a teleport'), '\n'.join(v.lines()))
        self.assertEqual([(lg['what'][:30], lg['outcome'], lg['kind']) for lg in v.legs[9:]], [
            ('leg 1 of 3, the door out of th', 'door used', 'waypoint-assisted'),
            ('leg 2 of 3, the door of the Ba', 'door used', 'waypoint-assisted'),
            ('leg 3 of 3, Hasphat Antabolis ', 'reached', 'waypoint-assisted')])
        self.assertEqual(v.run['name'], CHAIN)
        self.assertEqual(len(v.infos), 7)
        self.assertIn('topic:favor: topic "Favor", INFO entry 4301', v.infos[-1]['picked'])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok is not False]   # held: yes, or INTERVENED as named above
        for stage, rung in (('kept', 9), ('guild', 2), ('favor', 1), ('favor', 3), ('favor', 7), ('favor', 8)):
            self.assertIn((stage, rung), rungs)
        talk = ['Autodialogue: guided, 1 step: topic:favor',
                'Autodialogue: conversation open (Hasphat Antabolis), generation 1',
                'Autodialogue step 1/1 topic:favor: OK: topic "Favor", INFO entry 4301, generation 2',
                'Autodialogue: done: OK (1 step, Hasphat Antabolis)']
        self.assertFails(MadeRun(quest=CHAIN, total=CHAIN_STEPS, change={
            ('dbg autodialogue guided topic:favor', 1): {'out': talk}}).log(),
            7, 'favor', 'waitfor journal A1_2_AntabolisInformant = 5', 'stage 1')
        self.assertFails(MadeRun(quest=CHAIN, total=CHAIN_STEPS, change={
            ('dbg goto ref 67614 walk path', i): {'out': goto(67614, 'failed: no route')} for i in range(1, 5)}).log(),
            2, 'guild', 'leg 3 of 3', 'goto: done: failed: no route')
        self.assertFails(MadeRun(quest=CHAIN, total=CHAIN_STEPS, change={
            ('dbg goto ref 67614 walk path', 1): {'game': {'alive': False}}}).log(),
            1, 'favor', 'waitfor alive "hasphat antabolis"', 'dead')
        # a guild leg that came by teleport fails the road: the guild's road is walked from its first leg
        self.assertFails(MadeRun(quest=CHAIN, total=CHAIN_STEPS, change={
            ('dbg goto ref 67614 walk path', 1): {'out': goto(67614, 'reached', 'teleport-assisted')}}).log(),
            2, 'guild', 'leg 3 teleported where the walk is played (legs 1 to 3)')
        # the guild's door not reached: the walk ends there by name after its four tries, never a teleport
        self.assertFails(MadeRun(quest=CHAIN, total=CHAIN_STEPS, change={
            ('dbg interact ref 32809 walk path', i): {'out': [
                'interact: done: failed: blocked: hlaalu_loaddoor_ 02 (reference 32809) no nearer after going round; '
                'at map balmora, Exterior, cell -3,-2 (West Gash Region), local -200 -300 150, facing W; '
                'waypoint-assisted; route grid, 6 of 14 points walked, 0 seams, 2 side steps, 2 times round'],
                'game': {'map': 'balmora'}} for i in range(1, 5)}).log(),
            2, 'guild', 'leg 2 of 3')


class PuzzleBoxTests(unittest.TestCase):
    """The chain one rung further (quests/main/chain_to_puzzle_box): the road into Arkngthand, Cells of Hollow Hand, the
    puzzle box taken there (a take stage) and the journal kept over a quicksave, the waypoint save puzzle_box."""

    # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: what stands in for the player in the box's run as the model plays it
    HELD = [bypass('start', 'character-preset', 0, START_NEEDS)]   # the kit bought and put on since v0.0.75

    def run_box(self, **kw):
        return MadeRun(quest=BOX, total=BOX_STEPS, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_chain_is_the_hasphat_chain_and_the_box(self):
        steps = chain_lines(ROOT / 'tests' / 'macros' / (BOX + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[BOX]['stages']])
        texts = [t for _, t in steps]
        before = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (CHAIN + '.awdbg'))]
        a = next(i for i, t in enumerate(texts) if t.startswith('echo ladder shoproad:'))
        self.assertEqual(texts[:a], before[:a])          # the Hasphat chain's own lines, up to its end
        self.assertTrue(before[a].startswith('echo ladder end:'))
        self.assertEqual(texts[-3:], before[-3:])         # its end
        self.assertIn('aw_quicksave', texts[a:])          # the waypoint save, after the box
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): the axe and the potions bought with the gold carried, the
        # axe put on with the inventory window's own keys (DBG-WINDOW-KEYS-75); up to v0.0.74 given and put on by the
        # console, a declared debug intervention
        arm = texts[a:next(i for i, t in enumerate(texts) if t.startswith('echo ladder ark:'))]
        self.assertLess(arm.index('dbg barter buy "iron battle axe" 1'), arm.index('dbg barter buy p_restore_health_s 1'))
        self.assertLess(arm.index('dbg barter buy p_restore_health_s 1'), arm.index('dbg inventory equip "iron battle axe"'))
        self.assertLess(arm.index('dbg inventory equip "iron battle axe"'), arm.index('dbg ready weapon'))
        self.assertFalse([t for t in texts if '->additem' in t or '->equip' in t or t.startswith('aw_inventory ')])
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        self.assertFalse({'give-items', 'console-equip'} & set(ml.Library(ROOT).get(BOX)['header']['shortcuts']))

    def test_the_box_rung_passes(self):
        v, line = judge(self.run_box(hostile=[369136]))
        self.assertEqual(line, held_by(self.HELD, 'the road 21 legs, 21 without a teleport; %s; items used played: arm '
                                                  '(equip 1 iron battle axe)' % BOX_PURCHASES), '\n'.join(v.lines()))
        self.assertIn(('arm', None, True), [(s, r, ok) for s, r, ok, _ in v.report])
        self.assertEqual(v.legs[-1]['fights'], 1)
        # the ark road walked (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): out of the guild, the run to Arkngthand's door over
        # the map border, the door used, the Hall of Centrifuge crossed to the cells' door, the box
        self.assertEqual([(lg['what'][:11], lg['outcome'], lg['kind']) for lg in v.legs[-5:]], [
            ('leg 1 of 5,', 'door used', 'waypoint-assisted'), ('leg 2 of 5,', 'reached', 'waypoint-assisted'),
            ('leg 3 of 5,', 'door used', 'waypoint-assisted'), ('leg 4 of 5,', 'door used', 'waypoint-assisted'),
            ('leg 5 of 5,', 'reached', 'waypoint-assisted')])
        self.assertIn('1 map border walked over (balmora to vf1025)', v.legs[-4]['route'])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok is not False]   # held: yes, or INTERVENED as named above
        for stage, rung in (('favor', 8), ('ark', 2), ('box', 1), ('box', 2), ('box', 6), ('box', 7), ('box', 8),
                            ('boxkept', 9)):
            self.assertIn((stage, rung), rungs)
        self.assertNotIn(('box', 3), rungs)               # no conversation in a take stage
        kept = [why for s, r, ok, why in v.report if s == 'boxkept' and ok][0]
        self.assertIn('assert journal A1_2_AntabolisInformant = 7', kept)

    def test_the_arm_failing_fails_the_run_outside_the_ladder(self):
        v, line = judge(self.run_box(change={('dbg ready weapon', 1): {'out': [
            'dbg ready: weapon: FAILED: the game never had the keys (the console or a window stayed open)']}}))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage arm, outside the ladder): step failed: waitfor line '
                                        '"weapon: OK"'), '\n'.join(v.lines()))
        # the window's equip refused (the console had the keys): the arm stage fails by its wait, nothing put on
        v, line = judge(self.run_box(change={('dbg inventory equip "iron battle axe"', 1): {'out': [
            'inventory: equip: FAILED: the console has the keys (shut it first)']}}))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage arm, outside the ladder): step failed: waitfor line '
                                        '"inventory: equip: done: 1 iron battle axe "'), line)
        self.assertIn('inventory: equip: FAILED: the console has the keys', line)

    def test_the_shops_fail_by_name(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: too little gold on Thorek's page, or no axe there, fails the purchase there
        poor = {'out': ['barter: buy: REFUSED: not enough gold: iron battle axe "Iron Battle Axe" costs 59 gold, the '
                        'player has 40 (the page\'s own refusal); 0 of 1 bought for 0 gold, gold 40 -> 40, carried 0 -> '
                        '0; the Barter page closed']}
        v, line = judge(self.run_box(change={('dbg barter buy "iron battle axe" 1', 1): poor}))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage axebuy, outside the ladder): step failed: waitfor '
                                        'line "barter: buy: done: 1 iron battle axe "'), line)
        self.assertIn('not enough gold', line)
        # the potions' shop not reached: the walk into the Guild of Mages fails its road by name
        self.assertFails(self.run_box(change={('dbg interact ref 41147 walk path', k): {'out': [
            'interact: done: failed: not reached: hlaalu_loaddoor_ 02 no nearer after going round; at map balmora, '
            'Exterior, cell -3,-2 (West Gash Region), local -360 -400 160, facing S; waypoint-assisted; route grid']}
            for k in range(1, 5)}), 2, 'healroad', 'leg 2 ended failed: not reached')

    def test_box_rung_1_the_item_in_its_room(self):
        self.assertFails(self.run_box(change={('dbg goto ref 369136 walk path', 1): {'game': {'map': 'bmfighters'}}}),
                         1, 'box', 'assert map ri273ed45816')
        self.assertFails(self.run_box(change={('dbg interact ref 369136 walk path', 1): {'out': [
            'interact: done: failed: missing reference: misc_dwrv_ark_cube00 is not in its scene now (taken, disabled '
            'or not placed); at map ri273ed45816, Interior, cell "Arkngthand, Cells of Hollow Hand", local 120 -64 30, '
            'facing E; full gameplay; route none']}}), 1, 'box', 'failed: missing reference')

    def test_box_rung_2_the_approach_and_its_fight(self):
        self.assertFails(self.run_box(change={('dbg interact ref 369136 walk path', 1): {'out': [
            'interact: done: failed: not reached: misc_dwrv_ark_cube00 90 units away after 30 s; at map ri273ed45816, '
            'Interior, cell "Arkngthand, Cells of Hollow Hand", local 40 -64 30, facing E; waypoint-assisted; route '
            'grid, 2 of 5 points walked, 0 seams, 0 side steps, 2 times round']}}), 2, 'box', 'failed: not reached')
        # a death on the way in (the second goto wait of 600 s: the guild's last leg, then the ark's last, to the box;
        # the eight road legs and the run to Arkngthand wait 900 s)
        # and at the box, while the use waits (the bandits beside it), before any done line
        self.assertFails(self.run_box(change={('waitfor line "goto: done" timeout 600', 2): {'event': 'death'}}),
                         2, 'ark', 'leg 5 of 5', 'interrupted by death')
        # the run to Arkngthand's door that cannot go on: it ends there by name after its four tries, never a teleport
        v = self.assertFails(self.run_box(change={('dbg goto ref 83130 run path', i): {'out': [
            'goto: done: failed: blocked: door_dwrv_double00 no nearer after going round; at map vf1025, Exterior, '
            'cell -1,-2 (West Gash Region), local unknown, facing E; waypoint-assisted; route grid, 9 of 20 points '
            'walked, 0 seams, 3 side steps, 1 time round, 3 plans, 1 map border walked over (balmora to vf1025)'],
            'game': {'map': 'vf1025'}} for i in range(1, 5)}), 2, 'ark', 'leg 2 of 5', 'not true after 4 tries')
        self.assertEqual(v.as_json()['result'], 'FAIL')
        # a leg of the ark road that came by teleport fails the road: it is walked from its first leg
        self.assertFails(self.run_box(change={('dbg goto ref 369136 walk path', 1): {
            'out': [x.replace('; waypoint-assisted; route grid', '; teleport-assisted; route grid') for x in [
                'goto: done: reached: misc_dwrv_ark_cube00 faced, 40 from the eye (use reach 48); at map ri273ed45816, '
                'Interior, cell "Arkngthand, Cells of Hollow Hand", local 120 -64 30, facing E; waypoint-assisted; route '
                'grid, 3 of 3 points walked, 0 seams, 0 side steps, 0 times round']]}}),
            2, 'ark', 'leg 5 teleported where the walk is played (legs 1 to 5)')
        self.assertFails(self.run_box(change={
            ('dbg interact ref 369136 walk path', 1): {'out': [
                'interact: start: item misc_dwrv_ark_cube00, reference 369136, base, map ri273ed45816 (Interior) at '
                '120 -64 30; by auto, over the path grid']},
            ('waitfor line "interact: done" timeout 300', INTERACT_WAITS): {'event': 'death'}}),
            2, 'box', 'no interact done line', 'interrupted by death')

    def test_box_rung_6_the_box_not_taken(self):
        self.assertFails(self.run_box(change={('dbg interact ref 369136 walk path', 1): {'out': [
            'interact: done: failed: nothing happened: misc_dwrv_ark_cube00 no window, other scene, item, mover or door '
            'changed in 10 s after the use; at map ri273ed45816, Interior, cell "Arkngthand, Cells of Hollow Hand", '
            'local 120 -64 30, facing E; full gameplay; route straight']}}), 6, 'box', 'failed: nothing happened')
        # taken, but the Event line of the item never came
        out = [x for x in USES[369136] if not x.startswith('Event: Item added')] + [
            'interact: done: item taken: misc_dwrv_ark_cube00 (misc_dwrv_ark_cube00 carried 1, was 0); at map '
            'ri273ed45816, Interior, cell "Arkngthand, Cells of Hollow Hand", local 120 -64 30, facing E; full '
            'gameplay; route straight']
        self.assertFails(self.run_box(change={('dbg interact ref 369136 walk path', 1): {
            'out': out, 'game': {'items': {'misc_dwrv_ark_cube00': 1}}}}), 6, 'box', 'no Event line for the box carried')

    def test_box_rung_7_and_8_the_journal_and_its_notice(self):
        taken = ('interact: done: item taken: misc_dwrv_ark_cube00 (misc_dwrv_ark_cube00 carried 1, was 0); at map '
                 'ri273ed45816, Interior, cell "Arkngthand, Cells of Hollow Hand", local 120 -64 30, facing E; full '
                 'gameplay; route straight')
        self.assertFails(self.run_box(change={('dbg interact ref 369136 walk path', 1): {'out': [
            'Event: Item added (id: misc_dwrv_ark_cube00, count 1, now 1)', taken]}}),
            7, 'box', 'waitfor journal A1_2_AntabolisInformant = 7', 'stage 5')
        quiet = [x for x in USES[369136] if not x.startswith('Event: Journal notice')] + [taken]
        self.assertFails(self.run_box(change={('dbg interact ref 369136 walk path', 1): {'out': quiet}}),
                         8, 'box', 'no Journal notice line with')

    BLOCKED = ['interact: start: item misc_dwrv_ark_cube00, reference 369136, base, map ri273ed45816 (Interior) at '
               '120 -64 30; by auto, over the path grid',
               'interact: done: failed: blocked: misc_dwrv_ark_cube00 the line from the eye meets the map (a wall, a '
               'floor or a fixed shape) 11 short of it; the focus is nothing; 5 aim points over its box tried; at map '
               'ri273ed45816, Interior, cell "Arkngthand, Cells of Hollow Hand", local 850 682 3688, facing NE 067 '
               'P:36; waypoint-assisted; route grid, 3 of 3 points walked, 0 seams, 0 side steps, 0 times round']

    def test_the_box_blocked_fails_the_box_by_name(self):
        """ARK-PUZZLE-BOX-NO-FOCUS-74: where the use ends "failed: blocked" the box's stage fails there by name. Since
        v0.0.75 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75) no console activate stands in for the player's use (up to v0.0.74
        seg_ark_box's declared fallback took the box, its rungs 2 and 6 INTERVENED)."""
        lines = self.run_box(change={('dbg interact ref 369136 walk path', 1): {'out': self.BLOCKED}})
        self.assertFails(lines, 2, 'box', 'failed: blocked')
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (BOX + '.awdbg'))]
        self.assertFalse([x for x in texts if re.search(r'->activate\b|^activate\b|^dbg aim ', x)])
        self.assertFalse([x for x in lines if '->activate' in x])

    def test_any_other_end_of_the_use_fails_the_box(self):
        """Every end of the use but the take fails the box's stage, never a fallback."""
        lines = self.run_box(change={('dbg interact ref 369136 walk path', 1): {'out': [
            'interact: done: failed: out of reach: misc_dwrv_ark_cube00 is 70 from the eye, the use reach 48; the focus '
            'is nothing; at map ri273ed45816, Interior, cell "Arkngthand, Cells of Hollow Hand", local 120 -64 30, '
            'facing E; full gameplay; route straight']}})
        v = self.assertFails(lines, 2, 'box', 'failed: out of reach')
        self.assertEqual([(s, sc) for s, _, sc, _ in v.intervened], [])

    def test_box_rung_9_kept_over_the_waypoint_save(self):
        self.assertFails(self.run_box(change={('aw_quickload', 2): {
            'game': {'journal': {'A1_2_AntabolisInformant': 5}}}}),
            9, 'boxkept', 'assert journal A1_2_AntabolisInformant = 7')
        self.assertFails(self.run_box(change={('dbg quest A1_1_FindSpymaster', 1): {'out': [
            'Report to Caius Cosades (A1_1_FindSpymaster): stage 18 now, active; 6 stages']}}),
            9, 'boxkept', 'waitfor line "stage 18 now, finished"')
        self.assertFails(self.run_box(change={('aw_quickload', 2): {'game': {'items': {'misc_dwrv_ark_cube00': 0}}}}),
                         9, 'boxkept', 'assert item misc_dwrv_ark_cube00 = 1')


class WaypointTests(unittest.TestCase):
    """The next rung as a waypoint entry (quests/main/from_puzzle_box_to_hasphat_notes): it starts from the save
    puzzle_box that the box chain leaves (loaded before the script runs), gives the box to Hasphat Antabolis, takes his
    notes on the Sixth House and keeps the journal over the next waypoint save, hasphat_notes."""

    def run_notes(self, **kw):
        return MadeRun(quest=NOTES, total=NOTES_STEPS, saved=PUZZLE_BOX, talks=NOTES_TALKS, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_box_chain_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e, box = lib.get(NOTES), lib.get(BOX)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'puzzle_box', 'from': BOX})
        self.assertEqual(box['header']['saves'], ['puzzle_box'])
        self.assertEqual(e['header']['saves'], ['hasphat_notes'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (NOTES + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[NOTES]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), NOTES_STEPS)
        # the state the waypoint's start checks is the state the box chain's kept rung checks after its load
        box_kept = {t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (BOX + '.awdbg'))[-30:]
                    if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_puzzle_box.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(set(start) <= box_kept, set(start) - box_kept)

    def test_the_waypoint_rung_passes(self):
        v, line = judge(self.run_notes())
        # the road back walked, every leg (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): nothing stands in for the player, a pass
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 5 legs, 5 without a teleport',
                         '\n'.join(v.lines()))
        self.assertEqual([(lg['what'][:11], lg['outcome'], lg['kind']) for lg in v.legs], [
            ('leg 1 of 5,', 'door used', 'waypoint-assisted'), ('leg 2 of 5,', 'door used', 'waypoint-assisted'),
            ('leg 3 of 5,', 'reached', 'waypoint-assisted'), ('leg 4 of 5,', 'door used', 'waypoint-assisted'),
            ('leg 5 of 5,', 'reached', 'waypoint-assisted')])
        self.assertIn('1 map border walked over (vf1025 to balmora)', v.legs[2]['route'])
        self.assertEqual(v.run['name'], NOTES)
        self.assertEqual([i['picked'] for i in v.infos],
                         ['topic:favor: topic "Favor", INFO entry 4302',
                          'topic:sixth house: topic "Sixth House", INFO entry 4310'])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok is not False]   # held: yes, or INTERVENED as named above
        for stage, rung in (('start', 0), ('back', 2), ('boxgiven', 1), ('boxgiven', 3), ('boxgiven', 6),
                            ('boxgiven', 7), ('boxgiven', 8), ('notes', 4), ('notes', 6), ('notes', 7), ('notes', 8),
                            ('noteskept', 9)):
            self.assertIn((stage, rung), rungs)

    def test_rung_0_a_save_that_does_not_hold_the_box(self):
        saved = dict(PUZZLE_BOX, items={'misc_dwrv_ark_cube00': 0})
        lines = MadeRun(quest=NOTES, total=NOTES_STEPS, saved=saved, talks=NOTES_TALKS).log()
        self.assertFails(lines, 0, 'start', 'assert item misc_dwrv_ark_cube00 = 1')
        saved = dict(PUZZLE_BOX, map='bmfighters')
        lines = MadeRun(quest=NOTES, total=NOTES_STEPS, saved=saved, talks=NOTES_TALKS).log()
        self.assertFails(lines, 0, 'start', 'assert map ri273ed45816')

    def test_rungs_of_the_box_given(self):
        self.assertFails(self.run_notes(change={('dbg goto ref 67614 walk path', i): {
            'out': goto(67614, 'failed: no route')} for i in range(1, 5)}), 2, 'back', 'leg 5 of 5')
        self.assertFails(self.run_notes(change={('dbg goto ref 67614 walk path', 1): {'game': {'alive': False}}}),
                         1, 'boxgiven', 'waitfor alive "hasphat antabolis"')
        # the run to the guild's door that cannot go on: it ends there after its four tries, never a teleport
        self.assertFails(self.run_notes(change={('dbg goto ref 32809 run path', i): {'out': [
            'goto: done: failed: blocked: hlaalu_loaddoor_ 02 no nearer after going round; at map vf0940, Exterior, '
            'cell -1,-3 (West Gash Region), local unknown, facing W; waypoint-assisted; route grid, 9 of 20 points '
            'walked, 0 seams, 3 side steps, 1 time round, 3 plans, 1 map border walked over (vf1025 to vf0940)'],
            'game': {'map': 'vf0940'}} for i in range(1, 5)}), 2, 'back', 'leg 3 of 5', 'not true after 4 tries')
        # a leg that came by teleport fails the road: it is walked from its first leg
        self.assertFails(self.run_notes(change={('dbg goto ref 32809 run path', 1): {'out': [
            'goto: done: reached: hlaalu_loaddoor_ 02 faced, 40 from the eye (use reach 48); at map balmora, Exterior, '
            'cell -3,-2 (West Gash Region), local -351 -357 165, facing E; teleport-assisted; route teleport fallback '
            '(the target is in map balmora)'], 'game': {'map': 'balmora'}}}),
            2, 'back', 'leg 3 teleported where the walk is played (legs 1 to 5)')
        # the cells' door that does not open: leg 1 ends there by name
        self.assertFails(self.run_notes(change={('dbg interact ref 369138 walk path', i): {'out': [
            'interact: done: failed: blocked: door_dwrv_load00 no nearer after going round; at map ri273ed45816, '
            'Interior, cell "Arkngthand, Cells of Hollow Hand", local 700 700 3696, facing N; waypoint-assisted; route '
            'grid, 2 of 3 points walked, 0 seams, 2 side steps, 1 time round'], 'game': {'map': 'ri273ed45816'}}
            for i in range(1, 5)}), 2, 'back', 'leg 1 of 5')
        # the favor answer without the box (the entry before it): its script never ran, no RemoveItem, no index 10
        talks = (('Favor', 4303, []),) + NOTES_TALKS[1:]
        lines = MadeRun(quest=NOTES, total=NOTES_STEPS, saved=PUZZLE_BOX, talks=talks).log()
        self.assertFails(lines, 6, 'boxgiven', 'no Event line for the box taken')
        # the box taken, the index not set
        talks = (('Favor', 4302, NOTES_TALKS[0][2][3:]),) + NOTES_TALKS[1:]
        lines = MadeRun(quest=NOTES, total=NOTES_STEPS, saved=PUZZLE_BOX, talks=talks).log()
        self.assertFails(lines, 7, 'boxgiven', 'waitfor journal A1_2_AntabolisInformant = 10', 'stage 7')
        # the index set, the box kept (its RemoveItem line missing, the box still carried)
        talks = (('Favor', 4302, NOTES_TALKS[0][2][:3]),) + NOTES_TALKS[1:]
        lines = MadeRun(quest=NOTES, total=NOTES_STEPS, saved=PUZZLE_BOX, talks=talks).log()
        self.assertFails(lines, 6, 'boxgiven', 'waitfor item misc_dwrv_ark_cube00 = 0', '1 carried')

    def test_rungs_of_the_notes(self):
        miss = ['Autodialogue: guided, 1 step: topic:sixth house',
                'Autodialogue: conversation open (Hasphat Antabolis), generation 1',
                'Autodialogue: done: FAILED step 1/1 topic:sixth house: TARGET NOT FOUND: no row "sixth house" in the '
                'topic list']
        self.assertFails(self.run_notes(change={('dbg autodialogue guided topic:sixth_house', 1): {'out': miss}}),
                         4, 'notes', 'TARGET NOT FOUND')
        talks = NOTES_TALKS[:1] + (('Sixth House', 4310, [x for x in NOTES_TALKS[1][2]
                                                          if not x.startswith('Event: Journal notice')]),) + NOTES_TALKS[2:]
        lines = MadeRun(quest=NOTES, total=NOTES_STEPS, saved=PUZZLE_BOX, talks=talks).log()
        self.assertFails(lines, 8, 'notes', 'no Journal notice line with')

    def test_rung_9_the_notes_kept_over_the_waypoint_save(self):
        self.assertFails(self.run_notes(change={('aw_quickload', 1): {
            'game': {'items': {'bk_a1_2_antabolistocosades': 0}}}}),
            9, 'noteskept', 'assert item bk_a1_2_antabolistocosades = 1')
        self.assertFails(self.run_notes(change={('dbg quest A1_2_AntabolisInformant', 1): {'out': [
            'Antabolis Informant (A1_2_AntabolisInformant): stage 15 now, finished; 6 stages']}}),
            9, 'noteskept', 'waitfor line "stage 15 now, active"')


class SharnOrdersTests(unittest.TestCase):
    """The rung after the notes as a waypoint entry (quests/main/from_hasphat_notes_to_sharn_orders): from the save
    hasphat_notes, the notes given to Caius Cosades under orders, his orders to see Sharn gra-Muzgob, and the journal
    kept over the next waypoint save, sharn_orders."""

    def run_sharn(self, talks=SHARN_TALKS, saved=HASPHAT_NOTES, **kw):
        return MadeRun(quest=SHARN, total=SHARN_STEPS, saved=saved, talks=talks, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_notes_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(SHARN)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'hasphat_notes', 'from': NOTES})
        self.assertEqual(lib.get(NOTES)['header']['saves'], ['hasphat_notes'])
        self.assertEqual(e['header']['saves'], ['sharn_orders'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (SHARN + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[SHARN]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), SHARN_STEPS)
        notes_kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_notes.awdbg')
                      if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_hasphat_notes.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= notes_kept, set(start) - notes_kept)

    def test_the_rung_passes(self):
        v, line = judge(self.run_sharn())
        # the road to Caius walked, every leg (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): nothing stands in for the player
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 3 legs, 3 without a teleport',
                         '\n'.join(v.lines()))
        self.assertEqual([(lg['what'][:11], lg['outcome'], lg['kind']) for lg in v.legs], [
            ('leg 1 of 3,', 'door used', 'waypoint-assisted'), ('leg 2 of 3,', 'door used', 'waypoint-assisted'),
            ('leg 3 of 3,', 'reached', 'waypoint-assisted')])
        self.assertEqual([i['picked'] for i in v.infos],
                         ['topic:orders: topic "orders", INFO entry 4216',
                          'topic:orders: topic "orders", INFO entry 4214'])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok is not False]   # held: yes, or INTERVENED as named above
        for stage, rung in (('start', 0), ('caius', 2), ('notesgiven', 1), ('notesgiven', 6), ('notesgiven', 7),
                            ('sharn', 5), ('sharn', 7), ('sharn', 8), ('sharnkept', 9)):
            self.assertIn((stage, rung), rungs)

    def test_rung_2_the_road_to_caius_walked(self):
        # Caius's door that the walk cannot reach: leg 2 ends there after its four tries, never a teleport
        self.assertFails(self.run_sharn(change={('dbg interact ref 32637 walk path', i): {'out': [
            'interact: done: failed: blocked: hlaalu_loaddoor_ 02 no nearer after going round; at map balmora, '
            'Exterior, cell -3,-2 (West Gash Region), local -100 -300 150, facing E; waypoint-assisted; route grid, 6 '
            'of 14 points walked, 0 seams, 2 side steps, 2 times round'], 'game': {'map': 'balmora'}}
            for i in range(1, 5)}), 2, 'caius', 'leg 2 of 3', 'not true after 4 tries')
        # a leg that came by teleport fails the road: it is walked from its first leg
        self.assertFails(self.run_sharn(change={('dbg goto ref 67647 walk path', 1): {'out': [
            'goto: done: reached: caius cosades faced, 60 from the eye (talk reach 128); at map bmcaius, Interior, cell '
            '"Balmora, Caius Cosades\' House", local -8 -40 18, facing S; teleport-assisted; route teleport fallback '
            '(the target is in map bmcaius)']}}), 2, 'caius', 'leg 3 teleported where the walk is played (legs 1 to 3)')
        # Caius dead on the way: the conversation's stage fails at its first check
        self.assertFails(self.run_sharn(change={('dbg goto ref 67647 walk path', 1): {'game': {'alive': False}}}),
                         1, 'notesgiven', 'waitfor alive "caius cosades"')

    def test_rung_0_and_the_notes_given(self):
        self.assertFails(self.run_sharn(saved=dict(HASPHAT_NOTES, items={'bk_a1_2_antabolistocosades': 0})),
                         0, 'start', 'assert item bk_a1_2_antabolistocosades = 1')
        # the answer for notes not carried (no RemoveItem, no index 20)
        self.assertFails(self.run_sharn(talks=(('orders', 4217, []),) + SHARN_TALKS[1:]),
                         6, 'notesgiven', 'no Event line for the notes taken')

    def test_rungs_of_the_orders_and_the_kept_save(self):
        talks = SHARN_TALKS[:1] + (('orders', 4215, []),) + SHARN_TALKS[2:]
        self.assertFails(self.run_sharn(talks=talks), 7, 'sharn', 'waitfor journal A1_4_MuzgobInformant = 1')
        self.assertFails(self.run_sharn(change={('aw_quickload', 1): {
            'game': {'journal': {'A1_4_MuzgobInformant': 0}}}}),
            9, 'sharnkept', 'assert journal A1_4_MuzgobInformant = 1')
        self.assertFails(self.run_sharn(change={('dbg quest A1_2_AntabolisInformant', 1): {'out': [
            'Antabolis Informant (A1_2_AntabolisInformant): stage 20 now, active; 6 stages']}}),
            9, 'sharnkept', 'waitfor line "stage 20 now, finished"')


class SharnErrandTests(unittest.TestCase):
    """The rung after Caius's orders as a waypoint entry (quests/main/from_sharn_orders_to_sharn_errand): from the save
    sharn_orders, Sharn gra-Muzgob's errand and her directions to Andrano Ancestral Tomb with Fireblade, and the journal
    kept over the next waypoint save, sharn_errand."""

    def run_errand(self, talks=ERRAND_TALKS, saved=SHARN_ORDERS, **kw):
        return MadeRun(quest=ERRAND, total=ERRAND_STEPS, saved=saved, talks=talks, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_orders_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(ERRAND)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'sharn_orders', 'from': SHARN})
        self.assertEqual(lib.get(SHARN)['header']['saves'], ['sharn_orders'])
        self.assertEqual(e['header']['saves'], ['sharn_errand'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (ERRAND + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[ERRAND]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), ERRAND_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_sharn.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_sharn_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)

    def test_the_rung_passes(self):
        v, line = judge(self.run_errand())
        # the road to Sharn walked, every leg (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): nothing stands in for the player
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 3 legs, 3 without a teleport',
                         '\n'.join(v.lines()))
        self.assertEqual([(lg['what'][:11], lg['outcome'], lg['kind']) for lg in v.legs], [
            ('leg 1 of 3,', 'door used', 'waypoint-assisted'), ('leg 2 of 3,', 'door used', 'waypoint-assisted'),
            ('leg 3 of 3,', 'reached', 'waypoint-assisted')])
        self.assertEqual([i['picked'] for i in v.infos],
                         ['topic:errand: topic "Errand", INFO entry 4401',
                          'topic:andrano ancestral tomb: topic "Andrano Ancestral Tomb", INFO entry 4410'])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok is not False]   # held: yes, or INTERVENED as named above
        for stage, rung in (('start', 0), ('mages', 2), ('errand', 1), ('errand', 7), ('errand', 8), ('tomb', 4),
                            ('tomb', 6), ('tomb', 7), ('errandkept', 9)):
            self.assertIn((stage, rung), rungs)

    def test_rung_2_the_road_to_sharn_walked(self):
        # the guild's street door that the walk cannot reach: leg 2 ends there after its four tries, never a teleport
        self.assertFails(self.run_errand(change={('dbg interact ref 41147 walk path', i): {'out': [
            'interact: done: failed: blocked: hlaalu_loaddoor_ 02 no nearer after going round; at map balmora, '
            'Exterior, cell -2,-2 (West Gash Region), local 900 -200 150, facing W; waypoint-assisted; route grid, 6 '
            'of 14 points walked, 0 seams, 2 side steps, 2 times round'], 'game': {'map': 'balmora'}}
            for i in range(1, 5)}), 2, 'mages', 'leg 2 of 3', 'not true after 4 tries')
        # a leg that came by teleport fails the road: it is walked from its first leg
        self.assertFails(self.run_errand(change={('dbg goto ref 67617 walk path', 1): {'out': [
            'goto: done: reached: sharn gra-muzgob faced, 60 from the eye (talk reach 128); at map bmmages, Interior, '
            'cell "Balmora, Guild of Mages", local 81 -418 -173, facing E; teleport-assisted; route teleport fallback '
            '(the target is in map bmmages)']}}), 2, 'mages', 'leg 3 teleported where the walk is played (legs 1 to 3)')

    def test_rungs_of_the_errand_and_the_tomb(self):
        self.assertFails(self.run_errand(change={('dbg goto ref 67617 walk path', 1): {'game': {'alive': False}}}),
                         1, 'errand', 'waitfor alive "sharn gra-muzgob"')
        miss = ['Autodialogue: guided, 1 step: topic:andrano ancestral tomb',
                'Autodialogue: conversation open (Sharn Gra-Muzgob), generation 1',
                'Autodialogue: done: FAILED step 1/1 topic:andrano ancestral tomb: TARGET NOT FOUND: no row '
                '"andrano ancestral tomb" in the topic list']
        self.assertFails(self.run_errand(change={('dbg autodialogue guided topic:andrano_ancestral_tomb', 1): {
            'out': miss}}), 4, 'tomb', 'TARGET NOT FOUND')
        # her gifts never given (the entry for index 12 or more): no Fireblade, no index 12
        self.assertFails(self.run_errand(talks=ERRAND_TALKS[:1] + (('Andrano Ancestral Tomb', 4409, []),)
                                         + ERRAND_TALKS[2:]), 6, 'tomb', 'no Event line for Fireblade carried')

    def test_rung_9_the_errand_kept_over_the_waypoint_save(self):
        self.assertFails(self.run_errand(change={('aw_quickload', 1): {'game': {'items': {'fireblade': 0}}}}),
                         9, 'errandkept', 'assert item fireblade = 1')


class SkullTests(unittest.TestCase):
    """The tomb rung as a waypoint entry (quests/main/from_sharn_errand_to_llevule_skull): from the save sharn_errand,
    the road into Andrano Ancestral Tomb, the undead fought, the skull of Llevule Andrano taken (an item without a
    script: no journal index of its own), the state kept over the next waypoint save, llevule_skull."""

    def run_skull(self, saved=SHARN_ERRAND, **kw):
        return MadeRun(quest=SKULL, total=SKULL_STEPS, saved=saved, talks=((None, -1, []),), **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_errand_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(SKULL)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'sharn_errand', 'from': ERRAND})
        self.assertEqual(lib.get(ERRAND)['header']['saves'], ['sharn_errand'])
        self.assertEqual(e['header']['saves'], ['llevule_skull'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (SKULL + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[SKULL]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), SKULL_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_errand.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_sharn_errand.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)

    def test_the_rung_passes_with_the_undead_fought(self):
        v, line = judge(self.run_skull(hostile=[376620]))
        self.assertEqual(line, held_by([flown('tombroad')], 'the road 1 legs, 0 without a teleport'),
                         '\n'.join(v.lines()))
        rungs = [(s, r) for s, r, ok, _ in v.report if ok is not False]   # held: yes, or INTERVENED as named above
        for stage, rung in (('start', 0), ('tombroad', 2), ('skull', 1), ('skull', 2), ('skull', 6),
                            ('skullkept', 9)):
            self.assertIn((stage, rung), rungs)
        # no journal rungs in the stage of an item without a script
        self.assertFalse([r for s, r, _, _ in v.report if s == 'skull' and r in (7, 8)])

    def test_rungs_of_the_skull(self):
        self.assertFails(self.run_skull(change={('dbg interact ref 376620 auto path', 1): {'out': [
            'interact: done: failed: not found: no reference 376620 in map ri8c361151ce']}}),
            1, 'skull', 'not found')
        self.assertFails(self.run_skull(change={('dbg interact ref 376620 auto path', 1): {'out': [
            'interact: done: item taken: misc_skull_llevule (misc_skull_llevule carried 0, was 0)']}}),
            6, 'skull', 'waitfor item misc_skull_llevule = 1')

    def test_rung_9_the_skull_kept_over_the_waypoint_save(self):
        self.assertFails(self.run_skull(change={('aw_quickload', 1): {'game': {'items': {'misc_skull_llevule': 0}}}}),
                         9, 'skullkept', 'assert item misc_skull_llevule = 1')


class SharnNotesTests(unittest.TestCase):
    """The rung after the tomb as a waypoint entry (quests/main/from_llevule_skull_to_sharn_notes): from the save
    llevule_skull, the skull given to Sharn gra-Muzgob under errand, her notes on the Nerevarine cult, and the journal
    kept over the next waypoint save, sharn_notes."""

    def run_cult(self, talks=CULT_TALKS, saved=LLEVULE_SKULL, **kw):
        return MadeRun(quest=CULT, total=CULT_STEPS, saved=saved, talks=talks, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_tomb_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(CULT)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'llevule_skull', 'from': TOMB})   # the walked tomb since v0.0.75
        self.assertEqual(e['header']['saves'], ['sharn_notes'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (CULT + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[CULT]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), CULT_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_skull.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_llevule_skull.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)

    def test_the_rung_passes(self):
        v, line = judge(self.run_cult())
        # the road back walked and run, every leg (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): nothing stands in for the player
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 10 legs, 10 without a teleport',
                         '\n'.join(v.lines()))
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] + ['reached'] * 7 + ['door used', 'reached'])
        self.assertEqual({lg['kind'] for lg in v.legs}, {'waypoint-assisted'})
        self.assertEqual([lg['route'].split('map border walked over ')[-1] for lg in v.legs if 'map border' in lg['route']],
                         ['(seyda to vf0930)', '(vf0930 to vf0939)', '(vf0939 to vf0940)', '(vf0940 to balmora)'])
        self.assertEqual([i['picked'] for i in v.infos],
                         ['topic:errand: topic "Errand", INFO entry 4402',
                          'topic:nerevarine cult: topic "Nerevarine cult", INFO entry 4420'])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok is not False]   # held: yes, or INTERVENED as named above
        for stage, rung in (('start', 0), ('sharnback', 2), ('skullgiven', 6), ('skullgiven', 7), ('cult', 6),
                            ('cult', 7), ('cult', 8), ('cultkept', 9)):
            self.assertIn((stage, rung), rungs)

    def test_rung_2_the_road_back_played(self):
        # the tomb's way out that the walk cannot reach: leg 1 ends there after its four tries, never a teleport
        self.assertFails(self.run_cult(change={('dbg interact ref 322676 walk path', i): {'out': [
            'interact: done: failed: blocked: in_velothismall_ndoor_01 no nearer after going round; at map '
            'ri8c361151ce, Interior, cell "Andrano Ancestral Tomb", local 646 1244 3328, facing S; waypoint-assisted; '
            'route grid, 4 of 21 points walked, 0 seams, 1 side steps, 1 times round'], 'game': {'map': 'ri8c361151ce'}}
            for i in range(1, 5)}), 2, 'sharnback', 'leg 1 of 10', 'not true after 4 tries')
        # a signpost reached by a teleport fails the road: it is played from its first leg
        self.assertFails(self.run_cult(change={('dbg goto ref 363253 run path', 1): {'out': [
            'goto: done: reached: active_sign_balmora_01 faced, 40 from the eye (use reach 48); at map vf0940, Exterior, '
            'cell -1,-3 (West Gash Region), local -760 376 242, global -7137 -18972 971, facing N; teleport-assisted; '
            'route teleport fallback (the target is in map vf0940)'], 'game': {'map': 'vf0940'}}}),
            2, 'sharnback', 'leg 6 teleported where the walk is played (legs 1 to 10)')

    def test_rungs_of_the_skull_given_and_the_notes(self):
        # the answer for no skull carried (no RemoveItem, no index 15)
        self.assertFails(self.run_cult(talks=(('Errand', 4403, []),) + CULT_TALKS[1:]),
                         6, 'skullgiven', 'no Event line for the skull taken')
        talks = CULT_TALKS[:1] + (('Nerevarine cult', 4421, []),) + CULT_TALKS[2:]
        self.assertFails(self.run_cult(talks=talks), 6, 'cult', 'no Event line for her notes carried')
        self.assertFails(self.run_cult(change={('aw_quickload', 1): {'game': {'items': {'bk_a1_4_sharnsnotes': 0}}}}),
                         9, 'cultkept', 'assert item bk_a1_4_sharnsnotes = 1')


class ApprenticeTests(unittest.TestCase):
    """The rung after Sharn's notes as a waypoint entry (quests/main/from_sharn_notes_to_blades_apprentice): from the
    save sharn_notes, the notes given to Caius Cosades under orders (index 25 and the rank of Blades Apprentice), his
    scrolls under Blades Apprentice (55) and the journal kept over the next waypoint save, blades_apprentice."""

    SAVED = {'map': 'bmmages', 'journal': dict(LLEVULE_SKULL['journal'], A1_4_MuzgobInformant=20),
             'items': dict(LLEVULE_SKULL['items'], misc_skull_llevule=0, bk_a1_4_sharnsnotes=1)}

    def run_apprentice(self, talks=APPRENTICE_TALKS, **kw):
        return MadeRun(quest=APPRENTICE, total=APPRENTICE_STEPS, saved=self.SAVED, talks=talks, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_notes_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(APPRENTICE)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'sharn_notes', 'from': CULT})
        self.assertEqual(e['header']['saves'], ['blades_apprentice'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (APPRENTICE + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[APPRENTICE]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), APPRENTICE_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_cult.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_sharn_notes.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)

    def test_the_rung_passes(self):
        v, line = judge(self.run_apprentice())
        # the road to Caius walked, every leg (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): nothing stands in for the player
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 3 legs, 3 without a teleport',
                         '\n'.join(v.lines()))
        self.assertEqual([(lg['outcome'], lg['kind']) for lg in v.legs], [
            ('door used', 'waypoint-assisted'), ('door used', 'waypoint-assisted'), ('reached', 'waypoint-assisted')])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok is not False]   # held: yes, or INTERVENED as named above
        for stage, rung in (('start', 0), ('caiusagain', 2), ('promoted', 6), ('promoted', 7), ('apprentice', 6),
                            ('apprentice', 7), ('apprenticekept', 9)):
            self.assertIn((stage, rung), rungs)

    def test_rung_2_the_road_to_caius_walked(self):
        # the guild's door that the walk cannot reach: leg 1 ends there after its four tries, never a teleport
        self.assertFails(self.run_apprentice(change={('dbg interact ref 41910 walk path', i): {'out': [
            'interact: done: failed: blocked: in_hlaalu_loaddoor_01 no nearer after going round; at map bmmages, '
            'Interior, cell "Balmora, Guild of Mages", local 60 -300 -150, facing W; waypoint-assisted; route grid, 5 '
            'of 14 points walked, 0 seams, 1 side steps, 1 times round'], 'game': {'map': 'bmmages'}}
            for i in range(1, 5)}), 2, 'caiusagain', 'leg 1 of 3', 'not true after 4 tries')
        # Caius reached by a teleport fails the road
        self.assertFails(self.run_apprentice(change={('dbg goto ref 67647 walk path', 1): {'out': [
            'goto: done: reached: caius cosades faced, 60 from the eye (talk reach 128); at map bmcaius, Interior, cell '
            '"Balmora, Caius Cosades\' House", local -8 -48 18, facing E; teleport-assisted; route teleport fallback (the '
            'target is in map bmcaius)']}}), 2, 'caiusagain', 'leg 3 teleported where the walk is played (legs 1 to 3)')

    def test_rungs_of_the_promotion(self):
        # the notes taken without the rank (PCRaiseRank's Event line missing)
        talks = (('orders', 4230, APPRENTICE_TALKS[0][2][:4]),) + APPRENTICE_TALKS[1:]
        self.assertFails(self.run_apprentice(talks=talks), 6, 'promoted', 'no Event line for the rank of Blades')
        # at level 3 the master's other entry sets 30: the stage waits for 25 in vain
        talks = (('orders', 4231, [x.replace('index 25', 'index 30') for x in APPRENTICE_TALKS[0][2]]),) \
            + APPRENTICE_TALKS[1:]
        self.assertFails(self.run_apprentice(talks=talks), 7, 'promoted', 'waitfor journal A1_4_MuzgobInformant = 25')
        self.assertFails(self.run_apprentice(change={('dbg quest A1_4_MuzgobInformant', 1): {'out': [
            'Gra-Muzgob Informant (A1_4_MuzgobInformant): stage 55 now, active; 8 stages']}}),
            9, 'apprenticekept', 'waitfor line "stage 55 now, finished"')


INFORMANTS = 'quests/main/from_blades_apprentice_to_vivec_informants'
INFORMANTS_STEPS = 164  # tools/macro_library.py expands it to that many steps (each until's body once)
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
    no one), or a number of rests woken with both."""

    BUTTON = (136, 119, 48, 22)   # the dream's box (seven lines) as its screen report gave it on v0.0.74-dev5
    JUMPS = 40

    def __init__(self, gain=2, woken=(), **kw):
        super().__init__(**kw)
        woken = ['both'] * woken if isinstance(woken, int) else list(woken)
        self.gain, self.woken, self.box_g = gain, woken, box_geometry()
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
            out = ['dbg rest 8: resting 8 hours in the bed from 9 Last Seed 427, 10:00; before: health 80/80']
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
                bx, by, bw, bh = self.BUTTON
                if bx <= x < bx + bw and by <= y < by + bh:
                    g['screen'] = 'game'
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
            bx, by, bw, bh = self.BUTTON
            x, y = g['pointer']
            return ['aw-screen 1 {"r":"window","z":0,"name":"messagebox","gen":1,"modal":true,"rect":[10,49,300,102],'
                    '"title":null}',
                    'aw-screen 1 {"r":"target","win":"messagebox","kind":"button","id":"button:1","rect":[%d,%d,%d,%d],'
                    '"label":"Ok","rec":null,"on":true,"hover":%s,"sel":true,"key":"1"}' % (
                        bx, by, bw, bh, 'true' if bx <= x < bx + bw and by <= y < by + bh else 'false')]
        return super().command(text, n)


class InformantsTests(unittest.TestCase):
    """Rung 8 as a waypoint entry (quests/main/from_blades_apprentice_to_vivec_informants): from the save
    blades_apprentice at level 1, Acrobatics trained by the player's own jump key held in place in Caius's house
    until a level-up is due (since v0.0.75; up to v0.0.74 two declared gym visits trained Axe at the ring), each
    level-up played (a full rest in Caius's bed, the level-up box's coins and OK placed with the pointer), then Caius's
    orders at level 3 (A1_V_VivecInformants 1, 200 gold, his note) and the journal kept over vivec_informants."""

    SAVED = {'map': 'bmcaius', 'journal': dict(ApprenticeTests.SAVED['journal'], A1_4_MuzgobInformant=55),
             'items': dict(ApprenticeTests.SAVED['items'], bk_a1_4_sharnsnotes=0, sc_divineintervention=1,
                           sc_almsiviintervention=1)}
    # the model's training: five tries of held jumps a level (LevelRun: 2 points of level progress and 40 jumps a try),
    # each try 42.3 s of steps (the forty seconds held, the two to land, the key's and the read's steps)
    JUMPED = ('skills trained in play: jumptwo (Acrobatics 15 to 25, 200 jumps, level progress 10/10, 3.6 min), '
              'jumpthree (Acrobatics 25 to 35, 200 jumps, level progress 10/10, 3.6 min)')

    def run_informants(self, talks=INFORMANTS_TALKS, **kw):
        return LevelRun(quest=INFORMANTS, total=INFORMANTS_STEPS, saved=self.SAVED, talks=talks, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_box_clicks_hit_three_coins_and_ok(self):
        g = box_geometry()
        self.assertTrue(g['tests'], 'box_key\'s hit tests are no longer written as this model plays them')
        points = [tuple(int(v) for v in t.split()[3:5]) for _, t in
                  script_lines(ROOT / 'tests/macros/quests/main/seg_levelup_coins.awdbg')
                  if t.startswith('dbg pointer to ')]
        box = [box_hit(g, x, y) for x, y in points]
        self.assertEqual(box, [0, 5, 3, 'ok'])     # Strength, Endurance, Agility, then OK

    def test_the_message_box_scan_reaches_its_button_wherever_the_text_puts_it(self):
        # seg_box_ok, the chain's message box handler: the pointer down the middle column from its start, a step at a
        # time, the screen report read after each; every one-button box's button (48 x 22, under its text, the box
        # round the screen's middle) is met by a step: the one-line box of docs/DEBUG_SCREEN_REPORT.md and the dream's
        # seven lines on v0.0.74-dev5
        steps = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_box_ok.awdbg')]
        x, y = (int(v) for v in next(t for t in steps if t.startswith('dbg pointer to ')).split()[3:5])
        dy = int(next(t for t in steps if t.startswith('dbg pointer move ')).split()[4])
        tries = int(re.search(r'^until line "label":"Ok","rec":null,"on":true,"hover":true tries (\d+)$', next(
            t for t in steps if t.startswith('until line'))).group(1))
        met = [y + dy * k for k in range(1, tries + 1)]
        self.assertLess(dy, 22)
        for by in (96, 119, 160):   # one line, seven lines, the tallest box the screen holds
            self.assertTrue(any(by <= p < by + 22 for p in met), (by, met))
        self.assertEqual(x, 160)
        # played against the model: the dream box answered by the step that hovers its button, then rested again
        lines = self.run_informants(woken=['dream'])
        v, line = judge(lines)
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))
        self.assertIn('batch q1 event messagebox: handler quests/main/seg_box_ok.awdbg', lines)
        # the box's Ok once, then three coins and OK in each level-up box
        self.assertEqual(sum(1 for x in lines if x.startswith('Pointer injected press')), 1 + 4 * 2)

    def test_the_waypoint_starts_where_the_apprentice_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(INFORMANTS)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'blades_apprentice', 'from': APPRENTICE})
        self.assertEqual(e['header']['saves'], ['vivec_informants'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (INFORMANTS + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[INFORMANTS]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), INFORMANTS_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_apprentice.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_blades_apprentice.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # no handler for the level-up box (the expected screen here); a message box (a dream that woke a rest) is
        # answered by its Ok button, and the rest loop that needs it is in the chain
        self.assertEqual([t.split()[1:] for _, t in steps if t.startswith('on ')],
                         [['death', 'call', 'quests/main/stop_on_event', 'death'],
                          ['arrest', 'call', 'quests/main/stop_on_event', 'arrest'],
                          ['messagebox', 'call', 'quests/main/seg_box_ok']])
        self.assertEqual(sum(1 for _, t in steps if t.startswith('until line "8 of 8 hours passed" tries ')), 2)
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the bed and Caius walked to on the house's path grid, never the auto way
        texts = [t for _, t in steps]
        self.assertEqual(texts.count('dbg goto ref %d walk path' % BED), 2)
        self.assertIn('dbg interact ref 67647 walk path', texts)
        self.assertEqual([t for t in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', t)], [])

    def test_the_levels_are_earned_by_the_players_own_jumps(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: no step of the rung is a shortcut the checker counts but its walks
        # (waypoint, the kind's own), the stats gym is never entered, and each level's loop is the jump key held and
        # let go, ended by the game's own level progress (dbg levelup's "(level-up due: rest)"), never a typed count
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        steps = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (INFORMANTS + '.awdbg'))]
        used = set().union(*ml.line_shortcuts([t for t in steps if not t.startswith(('on ', 'echo ', 'waitfor ',
                                                                                       'assert ', 'until ', 'sleep ',
                                                                                       'end'))]))
        self.assertEqual(used, {'waypoint'})
        self.assertEqual(ml.Library(ROOT).get(INFORMANTS)['header']['shortcuts'], ['waypoint'])
        self.assertEqual(ml.Library(ROOT).get(INFORMANTS)['header']['kind'], 'waypoint-assisted')
        self.assertEqual([t for t in steps if re.match(r'^(dbg gym|dbg give|dbg spawn|dbg despawn|dbg levelup '
                                                       r'(use|raise|setlevel|max|restore|book|rest))\b', t)], [])
        self.assertEqual(steps.count('until line "(level-up due: rest)" tries 99'), 2)
        self.assertEqual(steps.count('+jump'), 2)
        self.assertEqual(steps.count('-jump'), 2)
        loop = [l.strip() for l in (ROOT / 'tests/macros/quests/main/seg_jump_level.awdbg').read_text(
            encoding='utf-8').split('until line "(level-up due: rest)" tries 99\n')[1].split('\nend\n')[0].split('\n')]
        self.assertEqual(loop, ['+jump', 'sleep 40', '-jump', 'sleep 2', 'dbg levelup'])

    def test_the_playthrough_never_calls_the_gym(self):
        # the gym's ring segment stays for the gym's own checks; no rung of the main quest's ladder, from rung 1 to
        # the last rung the ladder knows, calls it or enters the gym
        last = [q for q in ql.QUESTS if q.startswith('quests/main/')]
        for name in last:
            for path, line, t in chain_sources(ROOT / 'tests' / 'macros' / (name + '.awdbg')):
                self.assertFalse(t.startswith(('call quests/main/seg_gym_level', 'call gym/', 'dbg gym')) or
                                 'seg_gym_level' in str(path) or '/gym/' in str(path).replace('\\', '/'),
                                 '%s: %s line %d: %s' % (name, path, line, t))

    def test_the_rung_passes(self):
        v, line = judge(self.run_informants())
        self.assertEqual(line, held_by([], 'the road 0 legs, 0 without a teleport; %s; level-ups played: boxtwo (level '
                                           '2), boxthree (level 3)' % self.JUMPED), '\n'.join(v.lines()))
        self.assertEqual(v.as_json()['trained'], [
            {'stage': 'jumptwo', 'trained': 'Acrobatics 15 to 25, 200 jumps, level progress 10/10, 3.6 min'},
            {'stage': 'jumpthree', 'trained': 'Acrobatics 25 to 35, 200 jumps, level progress 10/10, 3.6 min'}])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok]
        for stage, rung in (('start', 0), ('informants', 1), ('informants', 2), ('informants', 6),
                            ('informants', 7), ('informantskept', 9)):
            self.assertIn((stage, rung), rungs)
        self.assertEqual(v.as_json()['levelups'], [{'stage': 'boxtwo', 'level': 2, 'woken': 0},
                                                   {'stage': 'boxthree', 'level': 3, 'woken': 0}])

    def test_a_woken_rest_is_answered_and_rested_again(self):
        v, line = judge(self.run_informants(woken=1))
        self.assertTrue(line.endswith('level-ups played: boxtwo (level 2, 1 woken first), boxthree (level 3)'),
                        '\n'.join(v.lines()))
        self.assertEqual(v.result(), 'PASS')

    def test_three_interruptions_in_a_row_are_answered_and_rested_again(self):
        # v0.0.74-dev5, boxtwo: an assassin, the first dream, an assassin, each waking the rest; up to then the segment
        # wrote out three rests, and the box never came. The loop fights, presses and rests until a full night passes.
        lines = self.run_informants(woken=['assassin', 'dream', 'assassin'])
        v, line = judge(lines)
        self.assertEqual(line, held_by([], 'the road 0 legs, 0 without a teleport; %s; level-ups played: boxtwo (level '
                                           '2, 3 woken first), boxthree (level 3)' % self.JUMPED), '\n'.join(v.lines()))
        rests = [x for x in lines if x.startswith('dbg rest: after: ')]
        self.assertEqual(len(rests), 5)   # four in boxtwo (the last a full night), one in boxthree
        # PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: what ended each rest, in the verdict's lines and its JSON, stage by stage
        ended = [(h['stage'], h['kind'], h['line'].split('; at ')[0]) for h in v.as_json()['happened']]
        self.assertEqual(ended, [
            ('boxtwo', 'rest', 'rest: ended: woken by a WakeUpPC from global script dbattackScript after 2 of 8 hours; '
                               'placed during the rest: ex_assassin (reference 9300) by PlaceAtPC from global script '
                               'dbattackScript'),
            ('boxtwo', 'rest', 'rest: ended: woken by a WakeUpPC from global script ex_dream after 2 of 8 hours'),
            ('boxtwo', 'rest', 'rest: ended: woken by a WakeUpPC from global script dbattackScript after 2 of 8 hours; '
                               'placed during the rest: ex_assassin (reference 9300) by PlaceAtPC from global script '
                               'dbattackScript'),
            ('boxtwo', 'rest', 'rest: ended: the level-up box after a full rest of 8 hours'),
            ('boxthree', 'rest', 'rest: ended: the level-up box after a full rest of 8 hours')])
        self.assertTrue(all(h['place'] == BED_PLACE for h in v.as_json()['happened']))
        self.assertIn('happened in stage boxtwo: rest: ended: the level-up box after a full rest of 8 hours; at %s'
                      % BED_PLACE, v.lines())
        self.assertEqual(sum(1 for x in lines if x.startswith('dbg fightallhostiles: OK: ')), 2)
        self.assertEqual(sum(1 for x in lines if x.startswith('batch q1 event messagebox: handler ')), 1)
        self.assertEqual(sum(1 for x in lines if x.startswith('batch q1 resume step ')), 1)
        # each fight comes before the next rest, and the box is pressed before the rest after it
        order = [x.split(':')[0] for x in lines if x.startswith(('dbg rest 8:', 'dbg fightallhostiles: OK',
                                                                 'Pointer injected press'))][:7]
        self.assertEqual(order, ['dbg rest 8', 'dbg fightallhostiles', 'dbg rest 8', 'Pointer injected press',
                                 'dbg rest 8', 'dbg fightallhostiles', 'dbg rest 8'])

    def test_the_rest_loop_stops_at_its_cap_and_says_why(self):
        # every rest woken (six dreams cannot come in the game: four, each once; the cap is the macro's): the until of
        # seg_rest_bed runs out, in the level-up stage, and the verdict names the cap and what woke each rest
        v, line = judge(self.run_informants(woken=['dream', 'assassin'] * 3))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage boxtwo, outside the ladder): step failed: end (until '
                                        'line "8 of 8 hours passed" tries 6: not true after 6 tries: '), line)
        self.assertTrue(line.endswith('; the rest loop\'s cap of 6 rests reached, none a full night; 6 rests in the '
                                      'bed, 6 woken by a script (3 by an assassin, 3 with a message box); ended by: 3 a '
                                      'WakeUpPC from global script ex_dream, 3 a WakeUpPC from global script '
                                      'dbattackScript'), line)
        # a box the handler cannot answer (no Ok under the pointer): the rest's wait fails, naming the handler
        v, line = judge(self.run_informants(woken=['dream'],
                                            change={('dbg pointer down', 1): {'game': {'screen': 'messagebox'}}}))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage boxtwo, outside the ladder): step failed: waitfor '
                                        'line "dbg rest: " timeout 300 (handler quests/main/seg_box_ok.awdbg step '), line)
        self.assertIn('interrupted by messagebox, whose handler quests/main/seg_box_ok.awdbg did not complete', line)

    def test_a_missed_coin_fails_outside_the_ladder(self):
        # the pointer lands below the box's rows: two coins, so OK does nothing and the level-up line never comes
        lines = self.run_informants(change={('dbg pointer to 100 179', 1): {'game': {'pointer': (100, 190)}}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage boxtwo, outside the ladder): step failed: '
                                        'waitfor line "Level up: level 2, health "'), '\n'.join(v.lines()))

    def test_a_level_up_never_due_or_never_boxed_fails_outside_the_ladder(self):
        # the jumps never make a level-up due: the loop ends after its 99 tries, in the training stage, which names what
        # the log shows of it (the jump count needs dbg jump after the loop, which a failed loop never reaches)
        v, line = judge(self.run_informants(gain=0))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage jumptwo, outside the ladder): step failed: end (until '
                                        'line "(level-up due: rest)" tries 99: not true after 99 tries: '), line)
        self.assertTrue(line.endswith('; trained so far: Acrobatics 15 to 15, level progress 0/10, 70.0 min'), line)
        # a stage whose loop ended without dbg levelup's level-up due line in the log (cut from it)
        lines = [x for x in self.run_informants() if not ql.LEVEL_DUE.match(x)]
        v, line = judge(lines)
        self.assertEqual(line, 'QUEST RESULT FAIL (stage jumptwo, outside the ladder): no line for the level-up due '
                               '(dbg levelup: "(level-up due: rest)")')
        # each of the four rests ends without the box (a cell where the box does not open, say)
        shut = {'game': {'screen': 'game', 'box': None}}
        v, line = judge(self.run_informants(change={('dbg rest 8 bed %d' % BED, k): shut for k in range(1, 5)}))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage boxtwo, outside the ladder): step failed: '), line)
        # the box's line missing from a stage that otherwise passed
        lines = self.run_informants()
        cut = [x for x in lines if not x.startswith('dbg rest: after: ') or 'level-up box' not in x]
        v, line = judge(cut)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage boxtwo, outside the ladder): no line for a full '
                                        'rest that opened the level-up box'), line)

    def test_rungs_of_the_orders(self):
        # below level 3 the master's other entry answers: no gold, no note, no journal
        talks = (('orders', 4251, []),) + INFORMANTS_TALKS[1:]
        self.assertFails(self.run_informants(talks=talks), 6, 'informants', 'no Event line for 200 gold')
        self.assertFails(self.run_informants(change={('dbg quest A1_V_VivecInformants', 1): {'out': [
            'Vivec Informants (A1_V_VivecInformants): stage 0 now, active; 6 stages']}}),
            9, 'informantskept', 'waitfor line "stage 1 now, active"')
        # the level read back after the load is not 3 (the last dbg levelup of the run)
        last = sum(1 for x in self.run_informants()
                   if re.search(r' completed in [0-9.]+ s: (?:try \d+/\d+: )?dbg levelup at ', x))
        self.assertFails(self.run_informants(change={('dbg levelup', last): {'out': [
            'Level 2, level progress 0/10']}}), 9, 'informantskept', 'waitfor line "Level 3, level progress "')


TOMB = 'quests/main/tomb_walk_to_llevule_skull'
TOMB_STEPS = 326     # tools/macro_library.py expands it to that many steps (each until's body once); 264 up to
                     # v0.0.74, with a console facing before each hinged door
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


class HappeningsTests(unittest.TestCase):
    """PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: the rest's end lines (engine/aga/src/aw_rest.h) and the box, dialogue and
    attack lines of dbg events (engine/aga/src/aw_events.h), read in the forms the engine prints them
    (tests/aga_wait_test.c, tests/aga_events_lines_test.c)."""

    LINES = [
        'rest: ended: woken by a WakeUpPC from global script dbattackScript after 4 of 8 hours; placed during the rest: '
        'db_assassin1b (reference 9301) by PlaceAtPC from global script dbattackScript; at ' + BED_PLACE,
        'rest: ended: the wilderness roll after 9 of 12 hours: sleep list ex_bittercoast_sleep, roll 1 of 0..11, a cut '
        'below 3; creature: ex_mudcrab (reference 77); at map seyda, Exterior, cell -2,-9 (Bitter Coast Region), local '
        '266 36 74, global -10198 -71534 232, facing NE 45 P:0',
        'rest: ended: the window closed by other code after 3 of 8 hours, not a WakeUpPC; at ' + BED_PLACE,
        'rest: ended: the level-up box after a full rest of 8 hours; at ' + BED_PLACE,
        'rest: ended: a full rest of 8 hours, no level-up box; at ' + BED_PLACE,
        'rest: ended: a full wait of 1 hour; at ' + BED_PLACE,
        'rest: ended: no clock after 2 of 8 hours; at ' + BED_PLACE,
        'rest: ended: the game ended or was left after 2 of 8 hours; at no game',
        'Event: Message box (by global script ex_dream; buttons 1: [Ok]; at %s; text: You had a disturbing dream. (and '
        'more); at the end)' % BED_PLACE,
        'Event: Message box notice (by the engine\'s rest interruption; no buttons, a timed notice; at %s; text: Your '
        'rest has been interrupted.)' % BED_PLACE,
        'Event: Message box button (by global script ex_dream; pressed 1 of 1: [Ok]; at %s)' % BED_PLACE,
        'Event: Dialogue opened (by a script\'s ForceGreeting from script ex_follower on reference 4410; speaker: '
        'caius cosades, reference 4410; greeting: INFO entry 12, topic greeting 1; at %s)' % BED_PLACE,
        'Event: Dialogue topic (speaker: caius cosades, reference 4410; topic: orders; answer: INFO entry 40; at %s)'
        % BED_PLACE,
        'Event: Dialogue choice (speaker: caius cosades, reference 4410; choice 1: Yes.; answer: none; at %s)' % BED_PLACE,
        'Event: Attack (attacker: db_assassin1b, reference 9301, at local 10 -20 34; cause: script dbattackScript\'s '
        'StartCombat (run on ref 0, the actor ref 9301); placed by PlaceAtPC from global script dbattackScript; at %s)'
        % BED_PLACE,
        'Event: Journal updated (id: A1_Dreams, index 1)',
        'dbg rest: after: health 55/55; woken after 4 of 8 hours (a script\'s WakeUpPC); now 7 p.m.',
    ]

    def test_each_line_its_kind_and_place(self):
        got = ql.happenings(list(enumerate(self.LINES)))
        self.assertEqual([k for _, k, _, _ in got], ['rest'] * 8 + ['box', 'notice', 'button', 'dialogue', 'topic',
                                                                  'choice', 'attack'])
        self.assertEqual([no for no, _, _, _ in got], list(range(15)))      # neither the journal nor dbg rest's line
        places = [p for _, _, _, p in got]
        self.assertEqual(places[1], 'map seyda, Exterior, cell -2,-9 (Bitter Coast Region), local 266 36 74, global '
                                    '-10198 -71534 232, facing NE 45 P:0')
        self.assertEqual(places[7], 'no game')
        self.assertTrue(all(p == BED_PLACE for i, p in enumerate(places) if i not in (1, 7)), places)

    def test_each_rest_its_one_cause(self):
        self.assertEqual([ql.rest_cause(t) for t in self.LINES[:8]], [
            'a WakeUpPC from global script dbattackScript', 'the wilderness roll', 'the window closed by other code',
            'the level-up box', 'a full rest', 'a full wait', 'no clock', 'the game left'])
        self.assertEqual(ql.rest_cause(self.LINES[-1]), '')
        self.assertEqual(ql.rest_cause('rest: ended: woken by a WakeUpPC from an unnamed caller after 2 of 8 hours; at '
                                       'no game'), 'a WakeUpPC from an unnamed caller')


def in_swing(ref, at):
    """True when the player's box at AT (map local X Y) meets the quarter circle REF's leaf sweeps as it opens."""
    hx, hy = TOMB_HINGES[ref]
    x0, x1 = at[0] - TOMB_PLAYER[0], min(at[0] + TOMB_PLAYER[0], hx)
    y0, y1 = max(at[1] - TOMB_PLAYER[1], hy), at[1] + TOMB_PLAYER[1]
    if x0 > x1 or y0 > y1:
        return False
    nx, ny = min(max(hx, x0), x1), min(max(hy, y0), y1)
    return (nx - hx) ** 2 + (ny - hy) ** 2 < TOMB_LEAF ** 2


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

    def facing_the_leaf(self, ref):
        """1 when the player stands in front of REF's leaf, on the route's side within the use's reach (the use turns
        the view to the leaf itself)."""
        if ref not in TOMB_LEAVES or self.stand is None:
            return False
        lo, hi, face = TOMB_LEAVES[ref]
        x, y = self.stand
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


class TombWalkTests(unittest.TestCase):
    """Rung 5 with the tomb walked (quests/main/tomb_walk_to_llevule_skull): from the save sharn_errand, the road
    from the Balmora Mages Guild run over the map borders to the crossroads east of Seyda Neen (stage tombway), the
    tomb's door outside run to, then on foot: through it, two hinged doors opened, the skull reached, the undead fought;
    the skull taken and kept over llevule_skull. MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: no leg teleports; the kit (given
    and equipped by the console) keeps the result INTERVENED."""

    SAVED = {'map': 'bmmages', 'journal': SHARN_ERRAND['journal'], 'items': SHARN_ERRAND['items']}
    FIGHTS = (332331, 332329, 376620)   # a fight on the first try of these legs

    def run_tomb(self, hostile=FIGHTS, **kw):
        return TombRun(quest=TOMB, total=TOMB_STEPS, saved=self.SAVED, talks=((None, -1, []),), hostile=hostile,
                       **kw).log()

    assertFails = LadderTests.assertFails

    def test_a_kit_that_leaves_the_normal_weapon_readied_fails_before_the_tomb(self):
        # the r3 run: the iron battle axe readied, which the ancestor ghost resists; the r4 run: Fireblade, a short blade
        # Hors has at 5, missed 398 swings at a chance of -10; the kit must ready the silver war axe (Axe, a major skill)
        # since v0.0.75 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): the axe bought in Pelagiad, put on with the inventory
        # window's own keys (DBG-WINDOW-KEYS-75), never given or put on by the console
        kit = script_lines(ROOT / 'tests/macros/quests/main/seg_tomb_kit.awdbg')
        texts = [t for _, t in kit]
        self.assertLess(texts.index('dbg inventory equip "silver war axe"'), texts.index('dbg ready weapon'))
        self.assertEqual(texts[texts.index('dbg inventory equip "silver war axe"') + 1],
                         'waitfor line "inventory: equip: done: 1 silver war axe " timeout 10')
        self.assertEqual(texts[texts.index('dbg ready weapon') + 1], 'waitfor line "(silver war axe)" timeout 30')
        self.assertFalse([t for t in texts if '->additem' in t or '->equip' in t])
        self.assertIn('assert item fireblade = 1', texts)   # Sharn's gift stays carried
        # the equip refused (the axe not bought, the hand keeps the iron axe or Fireblade): the kit fails there
        for kept, game in (('iron battle axe', {'right': 'iron battle axe'}), ('fireblade', {'right': 'fireblade'})):
            lines = self.run_tomb(change={('dbg inventory equip "silver war axe"', 1): {
                'out': ['inventory: equip: REFUSED: not carried: silver war axe; the inventory window closed'],
                'game': game}})
            v, line = judge(lines)
            self.assertTrue(line.startswith('QUEST RESULT FAIL (stage tombkit, outside the ladder): step failed: waitfor '
                                            'line "inventory: equip: done: 1 silver war axe "'), (kept, line))
        # too little gold on Mebestian Ence's page: the purchase fails there by name, before the kit
        poor = {'out': ['barter: buy: REFUSED: not enough gold: silver war axe "Silver War Axe" costs 141 gold, the '
                        'player has 90 (the page\'s own refusal); 0 of 1 bought for 0 gold, gold 90 -> 90, carried 0 -> '
                        '0; the Barter page closed']}
        v, line = judge(self.run_tomb(change={('dbg barter buy "silver war axe" 1', 1): poor}))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage axebuy, outside the ladder): step failed: waitfor '
                                        'line "barter: buy: done: 1 silver war axe "'), line)

    def test_the_walk_starts_from_the_errand_save_and_marks_its_stages(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(TOMB)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'sharn_errand', 'from': ERRAND})
        self.assertEqual(e['header']['saves'], ['llevule_skull'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (TOMB + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[TOMB]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), TOMB_STEPS)
        legs = [int(re.search(r'leg (\d+) of 5', t).group(1)) for _, t in steps if t.startswith('echo ladder tombroad:')]
        self.assertEqual(legs, [1, 2, 3, 4, 5])
        way = [int(re.search(r'leg (\d+) of 7', t).group(1)) for _, t in steps if t.startswith('echo ladder tombway:')]
        self.assertEqual(way, [1, 2, 3, 4, 5, 6, 7])
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): the silver war axe bought in Pelagiad on the way, between
        # the signpost west of Pelagiad and the crossroads: into the shop, the purchase, the equip, out to the crossroads
        self.assertEqual([s['id'] for s in ql.QUESTS[TOMB]['stages'][1:7]],
                         ['tombway', 'shoproad', 'axebuy', 'tombkit', 'crossroads', 'tombroad'])
        # the same skull, take and kept stages as the rung's other entry
        self.assertEqual(ql.QUESTS[TOMB]['stages'][7:],
                         ql.QUESTS['quests/main/from_sharn_errand_to_llevule_skull']['stages'][2:])
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the road runs the signposts of rung 1 the other way, from the guild's door
        # out; leg 1 of the tomb runs from the crossroads; leg 2 walks straight (its cell has no path grid); no goto or
        # interact takes the auto way or tp anywhere in the rung
        texts = [t for _, t in steps]
        runs = [int(re.match(r'^dbg goto ref (\d+) run path$', t).group(1)) for t in texts
                if re.match(r'^dbg goto ref \d+ run path$', t)]
        self.assertEqual(runs, [32637, 323901, 363253, 341563, 363568, 6130, 3376, 341492, 148757])
        self.assertIn('dbg interact ref 41910 walk path', texts)
        self.assertIn('dbg interact ref 3376 walk path', texts)       # the shop's street door in Pelagiad
        self.assertIn('dbg interact ref 368294 walk path', texts)     # its door out
        buy = texts.index('dbg barter buy "silver war axe" 1')
        self.assertLess(texts.index('dbg interact ref 3376 walk path'), buy)
        self.assertLess(buy, texts.index('dbg interact ref 368294 walk path'))
        self.assertFalse([t for t in texts if '->additem' in t or t.startswith(('dbg give', 'aw_inventory give'))])
        self.assertIn('dbg interact ref 148757 walk', texts)
        self.assertEqual([t for t in texts if re.match(r'^dbg (goto|interact) ref \d+ (auto|tp)\b', t)], [])
        # the walks inside fight back while they go: stopped, the attackers fought, walked on
        for ref in (332331, 332329, 376620):
            at = [i for i, (_, t) in enumerate(steps) if t == 'dbg goto ref %d walk path' % ref]
            # the skull's last steps walk too since v0.0.75 (seg_tomb_skull: never the auto way)
            self.assertEqual(len(at), 3 if ref == 376620 else 2, ref)
            self.assertEqual([t for _, t in steps[at[0] + 1:at[1] + 1]],
                             ['until line ": nothing runs" tries 90', 'sleep 2', 'if hostile', 'dbg goto stop',
                              'dbg fightallhostiles once', 'waitfor line "killed, " timeout 300',
                              'dbg goto ref %d walk path' % ref])

    def test_the_two_kits_fit_the_gold_carried(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): rungs 2 and 7 buy their kits with the gold the character
        # has until rung 8's orders, 87 from the census office and Caius's 200 (no other gold comes in rungs 3 to 6);
        # at the wares' record values (the model's prices) the two axes and one potion; the pages ask up to about 21 %
        # more for Hors (engine/aga/src/aw_dial.c AW_DialTradePrice at disposition 30), 252 at most: a margin of 35 kept,
        # which a second potion would take below nothing (the coordinator, 2026-12-19: a failed buy costs a whole run)
        spent = 0
        for quest in (BOX, TOMB):
            for st in ql.QUESTS[quest]['stages']:
                if st['kind'] == 'buy':
                    for item, count in st.get('wares') or ((st['item'], st.get('count', 1)),):
                        spent += WARES[st['speaker']][item][1] * count
        self.assertEqual(spent, 50 + 35 + 120)
        self.assertLessEqual(round(spent * 1.21) + 35, 87 + 200)
        self.assertGreater(round((spent + 35) * 1.21), 87 + 200)

    def test_the_walk_passes_with_the_undead_fought(self):
        v, line = judge(self.run_tomb())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 16 legs, 16 without a teleport; %s; '
                               'items used played: tombkit (equip 1 silver war axe)' % TOMB_PURCHASES,
                         '\n'.join(v.lines()))
        road = [d for s, r, ok, d in v.report if s == 'tombroad' and ok is not False]
        self.assertTrue(road and road[0].endswith('fought on the walk: Skeleton Archer (reference 441380), Bonewalker '
                                                  '(reference 331123), Skeleton (reference 452515)'), road)
        self.assertEqual([ok for s, r, ok, d in v.report if s in ('tombway', 'tombroad')], [True, True])
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] + ['reached'] * 6 + [
            'reached', 'door used', 'door used', 'reached'] + [
            'reached', 'door used', 'door opened', 'door opened', 'reached'])
        # the road over the map borders: balmora to vf0940, vf0939, vf0930, Pelagiad's vf1017 and seyda, every leg by
        # the player's keys
        self.assertEqual([lg['kind'] for lg in v.legs[:11]], ['waypoint-assisted'] * 11)
        self.assertEqual([lg['route'].split('map border walked over ')[-1] for lg in v.legs[3:11]
                          if 'map border' in lg['route']],
                         ['(balmora to vf0940)', '(vf0940 to vf0939)', '(vf0939 to vf0930)', '(vf0930 to vf1017)',
                          '(vf1017 to seyda)'])

    def test_a_door_found_open_is_opened_again(self):
        # the first use closes a door that stood open; the loop uses it again and the leg ends opened
        v, line = judge(self.run_tomb(open_doors=(332329,)))
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))   # nothing stands in for the player since v0.0.75
        self.assertEqual(v.legs[11 + 3]['tries'], 3)   # the walk, then two uses (dbg goto status and stop not counted)

    def test_a_walk_attacked_on_the_way_is_stopped_fought_and_walked_on(self):
        v, line = judge(self.run_tomb(hostile=(), attacked=(332331, 332329, 376620)))
        self.assertTrue(line.startswith('QUEST RESULT PASS: rungs 0 to 9 held; the road 16 legs, 16 without a '
                                        'teleport'), '\n'.join(v.lines()))
        self.assertEqual([lg['fights'] for lg in v.legs][11 + 2:], [1, 1, 1])
        self.assertEqual([lg['outcome'] for lg in v.legs][11:], ['reached', 'door used', 'door opened', 'door opened',
                                                                'reached'])
        lines = self.run_tomb(hostile=(), attacked=(332331, 332329, 376620))
        stops = [x for x in lines if x.startswith('goto: done: failed: interrupted: stopped by dbg goto stop')]
        self.assertEqual(len(stops), 3)
        # a walk that never ends (dbg goto status never says nothing runs): its loop's 90 tries run out in the leg (the
        # first dbg goto status is the road's, leg 1 of tombway: the guild's door; the second leg 1 of crossroads: the
        # shop's door out)
        busy = {'out': ['goto: walking, in_velothismall_ndoor_01 (door, reference 332331), 4 s since it started']}
        self.assertFails(self.run_tomb(change={('dbg goto status', k): busy for k in range(3, 93)}), 2, 'tombroad',
                         'leg 3 of 5', 'until line ": nothing runs" tries 90')

    def test_the_walk_fails_without_a_fight_or_with_a_teleport_inside(self):
        v = self.assertFails(self.run_tomb(hostile=()), 2, 'tombroad', 'none of the place\'s 8 foes fought')
        # an undead that is not the tomb's own (a creature of another place) does not count
        self.assertFails(self.run_tomb(foes=[(9001, 'Cliff Racer')] * 3), 2, 'tombroad', 'none of the place')
        # leg 4's door reached by a teleport: the walk is not played there
        made = TombRun(quest=TOMB, total=TOMB_STEPS, saved=self.SAVED, talks=((None, -1, []),), hostile=self.FIGHTS)
        made.room = 1   # past the first door
        made.command('dbg view walk 634 1236', 1)
        out = made.command('dbg interact ref 332329 walk path', 1)
        out = [x.replace('waypoint-assisted; route grid, 9 of 9 points walked, 0 seams, 0 side steps, 0 times round',
                         'teleport-assisted; route teleport fallback (not in the scene in play)') for x in out]
        self.assertFails(self.run_tomb(change={('dbg interact ref 332329 walk path', 1): {'out': out}}), 2,
                         'tombroad', 'leg 4 teleported where the walk is played (legs 1 to 5)')
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the tomb's door outside reached by a teleport (leg 1, a teleport up to
        # v0.0.74) and a signpost of the road teleported to: each fails its road
        made = TombRun(quest=TOMB, total=TOMB_STEPS, saved=self.SAVED, talks=((None, -1, []),), hostile=self.FIGHTS)
        made.game['map'] = 'balmora'
        flew = made.command('dbg goto ref 148757 auto path', 1)
        self.assertIn('; teleport-assisted; route teleport fallback (the target is in map seyda)', flew[-1])
        self.assertFails(self.run_tomb(change={('dbg goto ref 148757 run path', 1): {'out': flew}}), 2, 'tombroad',
                         'leg 1 teleported where the walk is played (legs 1 to 5)')
        made.game['map'] = 'balmora'
        flew = made.command('dbg goto ref 363253 auto path', 1)
        self.assertFails(self.run_tomb(change={('dbg goto ref 363253 run path', 1): {'out': flew}}), 2, 'tombway',
                         'leg 4 teleported where the walk is played (legs 1 to 7)')
        self.assertIsNotNone(v)

    def test_a_door_that_never_opens_fails_its_leg(self):
        # the door's use changes nothing (not a hinged door in this build): six tries, then the road's rung fails
        nothing = {'out': ['interact: done: failed: nothing happened: in_velothismall_ndoor_01 (reference 332331); '
                           'at map ri8c361151ce, Interior, cell "Andrano Ancestral Tomb", local 1088 5636 13760, '
                           'facing S; waypoint-assisted; route grid']}
        self.assertFails(self.run_tomb(change={('dbg interact ref 332331 walk path', k): nothing for k in range(1, 7)}),
                         2, 'tombroad', 'leg 3 of 5')

    def test_each_door_is_used_from_in_front_of_its_leaf_facing_it(self):
        # DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74: before each use the player walks to a point in front of the leaf; the
        # walk stops within 12 units of that point, so from the r5 spot beside leg 4's doorway (map local 678 1243) it
        # still ends in front of the leaf. MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): no console facing (dbg
        # aim, a forced target) before the use, which turns the view to the leaf itself
        steps = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (TOMB + '.awdbg'))]
        self.assertFalse([x for x in steps if x.startswith('dbg aim ')])
        for ref, came_from in ((332331, (253, 1417)), (332329, (678, 1243))):
            use = steps.index('dbg interact ref %d walk path' % ref)
            walk, reached = steps[use - 2:use]
            m = re.match(r'^dbg view walk (-?\d+) (-?\d+)$', walk)
            self.assertTrue(m, (ref, walk))
            self.assertEqual(reached, 'waitfor line "Walk to: reached." timeout 30')
            lo, hi, face = TOMB_LEAVES[ref]
            x, y = int(m.group(1)), int(m.group(2))
            self.assertTrue(lo < x < hi and 0 < y - face <= 40, (ref, x, y))
            dx, dy = came_from[0] - x, came_from[1] - y
            far = (dx * dx + dy * dy) ** 0.5
            stop = (x + 12 * dx / far, y + 12 * dy / far) if far > 12 else came_from
            self.assertTrue(lo < stop[0] < hi and 0 < stop[1] - face <= 40, (ref, stop))

    def test_a_use_from_beside_the_doorway_is_refused_and_fails_the_leg(self):
        # r5: the walk ended inside 332329's hinge square but beside its doorway; the use's aim points missed the leaf
        # six times, so leg 4 fails with the refusal, never a pass
        lines = self.run_tomb(walk_ends={(634, 1236): (678, 1243)})
        self.assertEqual(sum(1 for x in lines if x == TOMB_REFUSED), 6)
        self.assertFails(lines, 2, 'tombroad', 'leg 4 of 5', 'until line "interact: done: door opened" tries 6')

    def test_each_door_is_left_out_of_its_swing_before_the_route_goes_on(self):
        # r6: leg 3's use left the player in the swing of 332331's leaf (map local 247 1430); the leaf stopped across
        # the doorway and leg 4's walk on the grid stopped at it. After each use the player walks out of the swing, to
        # a point on the route's grid on the side it comes from, and waits while the leaf turns on (a second at most)
        route = {332331: ((201.2, 1440.2), (258.0, 1438.2)),   # the grid's link from point 49 to point 50
                 332329: ((482.2, 1252.2), (640.2, 1253.2))}   # and from point 34 to point 33 (Morrowind.esm / 4)
        used_from = {332331: ((256, 1426), (247, 1430), (253, 1417)),   # the stand, r6's and r5's place of the use
                     332329: ((634, 1236), (636, 1242), (678, 1243))}   # the stand, its stop from point 33, r5's
        self.assertTrue(in_swing(332331, (247, 1430)) and in_swing(332331, (253, 1417)))
        steps = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (TOMB + '.awdbg'))]
        for ref in TOMB_HINGES:
            use = steps.index('dbg interact ref %d walk path' % ref)
            end = steps.index('end', use)
            walk, reached, wait = steps[end + 1:end + 4]
            m = re.match(r'^dbg view walk (-?\d+) (-?\d+)$', walk)
            self.assertTrue(m, (ref, walk))
            self.assertEqual((reached, wait), ('waitfor line "Walk to: reached." timeout 30', 'sleep 2'))
            goal = (int(m.group(1)), int(m.group(2)))
            self.assertEqual(tomb_side(goal), list(TOMB_HINGES).index(ref))
            (ax, ay), (bx, by) = route[ref]
            t = max(0.0, min(1.0, ((goal[0] - ax) * (bx - ax) + (goal[1] - ay) * (by - ay)) /
                             ((bx - ax) ** 2 + (by - ay) ** 2)))
            self.assertLess(math.hypot(goal[0] - ax - t * (bx - ax), goal[1] - ay - t * (by - ay)), 2, (ref, goal))
            for start in used_from[ref]:   # the walk stops 12 short of its point, on the line from where it starts
                far = math.hypot(start[0] - goal[0], start[1] - goal[1])
                stop = (goal[0] + 12 * (start[0] - goal[0]) / far, goal[1] + 12 * (start[1] - goal[1]) / far)
                self.assertFalse(in_swing(ref, stop), (ref, start, stop))
                self.assertGreater(stop[1] - TOMB_PLAYER[1], TOMB_HINGES[ref][1], (ref, start, stop))

    def test_a_player_left_in_the_swing_holds_the_door_and_fails_the_next_leg(self):
        # r6: the walk out of the swing ending where leg 3's use stood (map local 247 1430): the leaf stays across the
        # doorway, leg 4's walk on the grid stops at it, and the walk to the next door's leaf never arrives
        lines = self.run_tomb(walk_ends={(201, 1440): (247, 1430)})
        self.assertIn(TOMB_BLOCKED[1], lines)
        self.assertFails(lines, 2, 'tombroad', 'leg 4 of 5', 'waitfor line "Walk to: reached." timeout 30')
        # the same at the second door: leg 5's walk on the grid is blocked, and its last steps walk again and fail by
        # name (since v0.0.75 never the auto way's teleport), never a pass
        lines = self.run_tomb(walk_ends={(560, 1253): (636, 1242)})
        self.assertFails(lines, 2, 'tombroad', 'leg 5 of 5', 'until line "goto: done: reached" tries 6')
        self.assertFalse([x for x in lines if 'teleport-assisted' in x])


MILO = 'quests/main/from_vivec_informants_to_mehra_milo'
MILO_STEPS = 184     # tools/macro_library.py expands it to that many steps (each until's body once); 113 up to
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
                                      ('Molag Mar', 'unread', 18, 4), ('Balmora', 'balmora', 19, 4)],
                'Navam Veran': [('Balmora', 'balmora', 18, 4), ('Khuul', 'vf0267', 23, 5), ('Maar Gan', 'unread', 11, 2),
                                ('Gnisis', 'unread', 19, 4)],
                'Seldus Nerendus': [('Maar Gan', 'unread', 14, 3), ('Ald-ruhn', 'vf0801', 23, 5),
                                    ('Gnisis', 'unread', 12, 3)],
                'Talmeni Drethan': [('Gnaar Mok', 'vf0322', 29, 7), ('Dagon Fel', 'unread', 34, 8)],
                'Valveli Arelas': [('Khuul', 'vf0271', 29, 7), ('Hla Oad', 'unread', 16, 4)],
                'Masalinie Merian': [('Ald-ruhn, Guild of Mages', 'ride87a1e2dc', 10, 0),
                                     ('Vivec, Guild of Mages', 'vqi013', 10, 0),
                                     ("Sadrith Mora, Wolverine Hall: Mage's Guild", 'rib0a7ba650e', 10, 0),
                                     ('Caldera, Guild of Mages', 'unread', 10, 0)],
                'Iniel': [('Ald-ruhn, Guild of Mages', 'ride87a1e2dc', 10, 0), ('Balmora, Guild of Mages', 'bmmages', 10, 0),
                          ('Vivec, Guild of Mages', 'vqi013', 10, 0), ('Caldera, Guild of Mages', 'unread', 10, 0)]}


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
        if text == 'aw_inventory use "p_levitation_q"':
            have = g['items'].get('p_levitation_q', 0)
            if have < 1:
                return ['Diagnostic use refused: not carried.']
            g['levitating'] = True
            return ['DIAGNOSTIC use p_levitation_q: done.',
                    'Event: Item removed (id: p_levitation_q, count 1, now %d)' % (have - 1)]
        if text == 'dbg levitate status':
            return ['dbg levitate: off']
        m = re.match(r'^dbg goto ref (\d+) fly$', text)
        if m:
            ref = int(m.group(1))
            kind, oid, mp, cell, region, local, glob = PLACES[ref]
            start = 'goto: start: %s %s, reference %d, base; by fly' % (kind, oid, ref)
            if not g.get('levitating') or mp != g['map']:
                return [start, 'goto: done: refused: the player is not levitating: no Levitate effect on him']
            # the flight takes its seconds: its done line comes after the still taken as it rises (seg_fly_to)
            self.flight = ['goto: done: reached: %s faced, 60 from the eye (use reach 72); at %s; full gameplay; '
                           'route fly, straight' % (oid, self.place(ref))]
            return [start, 'goto: fly: route straight, 620 units, 524 up']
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
MILO_PASS = ('QUEST RESULT PASS: rungs 0 to 9 held; the road 5 legs, 5 without a teleport; services used: strider '
             '(Travel to Vivec, %d gold)' % stage_fare(MILO, 'strider'))


class MiloTests(unittest.TestCase):
    """Rung 9 as a waypoint entry (quests/main/from_vivec_informants_to_mehra_milo): from the save vivec_informants,
    Mehra Milo in the Library of Vivec, her two greetings (greeting stages: no topic, the journal index set as the
    window opens), Progress of Truth and the Nerevarine cult, kept over mehra_milo."""

    SAVED = {'map': 'bmcaius', 'journal': dict(InformantsTests.SAVED['journal'], A1_V_VivecInformants=1),
             'items': dict(InformantsTests.SAVED['items'], bk_a1_v_vivecinformants=1, gold_001=saved_gold(MILO))}

    def run_milo(self, **kw):
        return MiloRun(quest=MILO, total=MILO_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_informants_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(MILO)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'vivec_informants', 'from': INFORMANTS})
        self.assertEqual(e['header']['saves'], ['mehra_milo'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (MILO + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[MILO]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), MILO_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_informants.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_vivec_informants.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        self.assertEqual([t.split()[1] for _, t in steps if t.startswith('on ')],
                         ['death', 'arrest', 'messagebox', 'levelup'])

    def test_the_rung_passes_with_both_greetings_read(self):
        v, line = judge(self.run_milo())
        self.assertEqual(line, MILO_PASS, '\n'.join(v.lines()))
        rungs = [(s, r) for s, r, ok, _ in v.report if ok]
        for stage in ('milo', 'backroom'):
            for rung in range(1, 9):
                self.assertIn((stage, rung), rungs)
        greet = [d for s, r, ok, d in v.report if (s, r) == ('backroom', 5)]
        self.assertTrue(greet[0].startswith('Event: Journal updated (id: A1_10_MehraMilo, index 20), set as the window '
                                            'opened'), greet)
        self.assertEqual([i['picked'] for i in v.infos], [
            'topic:progress of truth: topic "Progress of Truth", INFO entry 4601',
            'topic:nerevarine cult: topic "Nerevarine cult", INFO entry 4602'])
        self.assertEqual({leg['kind'] for leg in v.legs}, {'waypoint-assisted'})

    def test_the_way_to_the_library_is_played(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: out of Caius's house and to the caravaner walked, his Travel row, the ride
        # to Vivec by the menu with the gold read before and after, then the Hall of Wisdom's doors walked to her
        steps = chain_lines(ROOT / 'tests' / 'macros' / (MILO + '.awdbg'))
        texts = [x for _, x in steps]
        self.assertEqual([t for t in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', t) or
                          t.startswith(('tp ', 'dbg tp', 'dbg travel ride 1'))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                'player->getitemcount', 'dbg autodialogue guided service:'))]
        self.assertEqual(way[:15], [
            'dbg interact ref 57327 walk path', 'waitfor map balmora timeout 300',
            'dbg goto ref 270749 walk path', 'player->getitemcount gold_001', 'dbg interact ref 270749 walk path',
            'dbg autodialogue guided service:travel', 'dbg travel ride vivec', 'waitfor map vivec_city timeout 300',
            'player->getitemcount gold_001',
            'dbg interact ref 117172 walk path', 'waitfor map vpi008 timeout 300',
            'dbg interact ref 482637 walk path', 'waitfor map vpi011 timeout 300',
            'dbg goto ref %d walk path' % MILO_REF, 'dbg interact ref %d walk path' % MILO_REF])

    def test_the_ride_shows_the_fare_off_the_gold(self):
        v, line = judge(self.run_milo())
        fare, gold = ride('selvil sareloth', 18), self.SAVED['items']['gold_001']
        rows = [d for s, r, ok, d in v.report if s == 'strider']
        self.assertTrue(rows and 'the gold %d before the ride, %d after the arrival' % (gold, gold - fare) in rows[0],
                        rows)
        self.assertIn('travel: ride: done: "Vivec" (map vivec_city), %d gold paid, 4 hours: the arrival loads' % fare,
                      rows[0])

    def test_a_gold_read_that_did_not_drop_by_the_fare_fails_the_ride(self):
        gold = self.SAVED['items']['gold_001']
        lines = self.run_milo(change={('player->getitemcount gold_001', 2): {
            'out': ['getitemcount gold_001 -> %d' % gold]}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage strider, outside the ladder): the gold read %d '
                                        'before the ride and %d after the arrival: 0 less, not the %d gold paid'
                                        % (gold, gold, ride('selvil sareloth', 18))), line)

    def test_a_ride_without_the_gold_read_fails(self):
        lines = self.run_milo(change={('player->getitemcount gold_001', 1): {'out': []}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage strider, outside the ladder): no gold read before '
                                        'the ride (player->getitemcount gold_001)'), line)

    def test_a_door_the_walk_cannot_reach_fails_the_road_by_its_leg(self):
        # the walk never reached the Hall of Wisdom's door: four tries, then the run stops there and names the leg
        miss = ['interact: start: door ex_velothi_loaddoor_01, reference 117172, base, Exterior cell 4,-12 at global '
                '33855 -97711 670; by walk over the path grid',
                'interact: done: failed: not reached: reference 117172 past where the walk stopped; at map vivec_city, '
                'Exterior, cell 3,-10 (Ascadian Isles Region), local 0 0 0, global 32768 -92160 0, facing S; '
                'waypoint-assisted; route grid, 40 of 52 points walked']
        lines = self.run_milo(change={('dbg interact ref 117172 walk path', k): {'out': miss, 'game': {
            'map': 'vivec_city'}} for k in range(1, 5)})
        self.assertFails(lines, 2, 'library', 'leg 1 of 3: step failed: end (until map vpi008 tries 4: not true after '
                         '4 tries', 'not reached: reference 117172')
        self.assertTrue(lines[-1].startswith('dbgscript ') and ' done: failed ' in lines[-1], lines[-1])

    def test_her_walk_may_take_several_uses(self):
        lines = self.run_milo(walk=4)
        v, line = judge(lines)
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))
        self.assertEqual(sum(1 for x in lines if x == MILO_WALKED), 6)   # the first greeting, then 5 in the back room

    def test_a_walk_that_never_ends_fails_the_second_greeting(self):
        # her AiTravel never done (travelDone stays 0): the follow-me greeting every time, the loop ends after its tries
        v = self.assertFails(self.run_milo(walk=99), 5, 'backroom', 'no A1_10_MehraMilo index 20 set by the greeting')
        self.assertIn('until journal A1_10_MehraMilo >= 20 tries 12: not true after 12 tries', v.result_line())

    def test_a_journal_index_not_set_by_the_greeting_fails_rung_5(self):
        # the first use's window opens without the greeting's journal (another greeting picked)
        self.assertFails(self.run_milo(change={('dbg interact ref %d walk path' % MILO_REF, 1): {
            'out': [MILO_WALKED, MiloRun.DONE]}}), 5, 'milo', 'no A1_10_MehraMilo index 10 set by the greeting')
        # index 20 printed after the window opened (not the greeting's): the run goes on, rung 5 has no evidence
        late = [MILO_WALKED, MiloRun.DONE] + MiloRun.journal(20, 'late')
        self.assertFails(self.run_milo(walk=0, change={('dbg interact ref %d walk path' % MILO_REF, 2): {'out': late}}),
                         5, 'backroom', 'no A1_10_MehraMilo index 20 set by the greeting')

    def test_rungs_of_the_topics_and_the_save(self):
        lines = self.run_milo(change={('dbg autodialogue guided topic:nerevarine_cult', 1): {'out': [
            'Autodialogue: guided, 1 step: topic:nerevarine cult',
            'Autodialogue: conversation open (Mehra Milo), generation 1',
            'Autodialogue step 1/1 topic:nerevarine cult: OK: topic "Nerevarine cult", INFO entry 4603, generation 2',
            'Autodialogue: done: OK (1 step, Mehra Milo)']}})
        self.assertFails(lines, 7, 'milocult', 'waitfor journal A1_10_MehraMilo = 50')
        self.assertFails(self.run_milo(change={('dbg quest A1_10_MehraMilo', 1): {'out': [
            'Mehra Milo (A1_10_MehraMilo): stage 30 now, active; 5 stages']}}),
            9, 'milokept', 'waitfor line "stage 50 now, finished"')
        # the stage kept but not read finished (the expansions' mark missing from the image's journal): rung 9 too
        self.assertFails(self.run_milo(change={('dbg quest A1_10_MehraMilo', 1): {'out': [
            'Mehra Milo (A1_10_MehraMilo): stage 50 now, active; 5 stages']}}),
            9, 'milokept', 'waitfor line "stage 50 now, finished"')


HULEEYA = 'quests/main/from_mehra_milo_to_huleeya'
HULEEYA_STEPS = 230 # tools/macro_library.py expands it to that many steps (each until's body once); 188 walked
                    # door by door, and four seg_door_leg calls with the scene's sleep and load in each try; 199 since
                    # Jobasha's door waits on her journal (FOLLOWER-ARRIVES-IN-PLAYER-WAY-74, the 2026-12-17 fix5 run
                    # ended 199 of 199 steps); 211 before the thugs' bodies were looted (five dbg npcloot, each with
                    # its two waits, the still and the checks of what is carried)
HULEEYA_REF = 217856
CLUB_DOOR = 217865     # the Black Shalk Cornerclub's door to the Foreign Quarter Lower Waistworks
SHOP_DOOR = 216250     # the Lower Waistworks' door to Jobasha's Rare Books
THUGS = {217852: 'urven davor', 217853: 'ethys savil', 217854: 'favel gobor'}
# their bodies' things (their NPC_ inventories, Morrowind.esm; no gold), what dbg npcloot finds on them
THUG_GEAR = {217852: {'steel shortsword': 1, 'netch_leather_boiled_cuirass': 1, 'netch_leather_greaves': 1,
                      'netch_leather_boots': 1, 'cloth bracer left': 1, 'cloth bracer right': 1,
                      'steel throwing knife': 20},
             217853: {'steel tanto': 1, 'common_shirt_02_h': 1, 'common_shoes_02': 1, 'common_pants_02': 1,
                      'steel throwing star': 20},
             217854: {'steel dagger': 1, 'netch_leather_cuirass': 1, 'netch_leather_boots': 1,
                      'common_shirt_02_hh': 1, 'common_pants_02': 1}}
# what the rung's npcloot takes off them (all but the thrown weapons, whose count the fight leaves unknown), carried
# from the save huleeya to rung 15's sale (stage gearsale)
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
    DEAD: the ones read dead after it), the two doors, and at Jobasha's her script (FOLLOWS: she came through the door,
    so her script sets 20 there; GREETS: its ForceGreeting opens the window). WALK: the kind of the walks' goto runs.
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
                 flown=(), shut=(), **kw):
        super().__init__(**kw)
        self.follows, self.greets, self.fought, self.dead, self.walk = follows, greets, fought, set(), walk
        self.flown = set(flown)
        self.will_die = set(dead)
        self.shut = set(shut)    # bodies (references) whose container does not open for dbg npcloot
        self.bodies = {r: dict(gear) for r, gear in THUG_GEAR.items()}

    def loot(self, ref, items):
        """dbg npcloot REF ITEM... on a thug's body (engine/aga/src/aw_fight.c: its first line, the body opened, each
        named stack taken, what the body keeps, the result line, the last line at map): a body not dead or not opened
        fails; a named thing not on it ends with "an item is not on the body"."""
        name, g = THUGS[ref].title(), self.game
        first = 'dbg npcloot: %s (reference %d, %s), 40 units away; the limit 60 s' % (name, ref, THUGS[ref])
        at = 'dbg npcloot: at map vqi005, Interior, cell "Vivec, Black Shalk Cornerclub", local 120 -40 -12, facing E ' \
             '090 P:30; %s at 150 -40 -28' % name
        if ref not in self.dead:
            return [first, 'dbg npcloot: FAILED: %s (reference %d) here but not dead' % (name, ref), at]
        if ref in self.shut:
            return [first, 'dbg npcloot: FAILED: %s (reference %d) its body did not open after 10.0 s: 0 swings, 0 '
                    'hits, 0 misses, 0 health dealt, 0 taken, 0 blocked, 0 heals; normal play' % (name, ref), at]
        body = self.bodies[ref]
        out = [first, 'dbg npcloot: %s\'s body is open: %d items (%d kinds)' % (name, sum(body.values()), len(body))]
        taken, missing = [], 0
        for item in items:
            if item not in body:
                out.append('dbg npcloot: %s is not on %s\'s body' % (item, name))
                missing += 1
                continue
            n = body.pop(item)
            now = g['items'].get(item, 0) + n
            out.append('Event: Item added (id: %s, count %d, now %d)' % (item, n, now))
            taken.append(n)
        if body:
            out.append('dbg npcloot: %s\'s body keeps %d items' % (name, sum(body.values())))
        counts = '0 swings, 0 hits, 0 misses, 0 health dealt, 0 taken, 0 blocked, 0 heals; looted %d item%s (%d kind%s)' \
                 % (sum(taken), '' if sum(taken) == 1 else 's', len(taken), '' if len(taken) == 1 else 's')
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
            if ref == SHOP_DOOR and self.follows:     # HuleeyaFollow, run in the shop: Journal 20, ForceGreeting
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
            self.dead |= self.will_die
            out = ['dbg fightallhostiles: enemy %d: %s (reference %d, npc), 120 units away' % (i, THUGS[r], r)
                   for i, r in enumerate(self.fought, 1)]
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


class HuleeyaTests(unittest.TestCase):
    """Rung 10 as a waypoint entry (quests/main/from_mehra_milo_to_huleeya): from the save mehra_milo, Huleeya in the
    Black Shalk Cornerclub, her three topics, the thugs fought (a fight stage, outside the ladder, played), the walk to
    Jobasha's Rare Books with her following, her script's index 20 there (an arrive stage), the Nerevarine cult, kept
    over huleeya."""

    SAVED = {'map': 'vpi011', 'journal': dict(MiloTests.SAVED['journal'], A1_10_MehraMilo=50),
             'items': dict(MiloTests.SAVED['items'], gold_001=saved_gold(HULEEYA))}

    def run_huleeya(self, **kw):
        return HuleeyaRun(quest=HULEEYA, total=HULEEYA_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_milo_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(HULEEYA)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'mehra_milo', 'from': MILO})
        self.assertEqual(e['header']['saves'], ['huleeya'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (HULEEYA + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[HULEEYA]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), HULEEYA_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_mehra.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_mehra_milo.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        self.assertEqual([t.split()[1] for _, t in steps if t.startswith('on ')],
                         ['death', 'arrest', 'messagebox', 'levelup'])
        # the walk with the follower never takes the teleport: it would leave her behind
        walks = [t for _, t in steps if re.match(r'^dbg (goto|interact) ref (%d|%d) ' % (CLUB_DOOR, SHOP_DOOR), t)]
        self.assertTrue(walks and all(t.endswith(' walk path') for t in walks), walks)
        # the thugs of the fight stage are the master's references, each read dead by the macro
        self.assertEqual(ql.QUESTS[HULEEYA]['stages'][5]['foes'], THUGS)
        for name in THUGS.values():
            self.assertIn('waitfor dead "%s" timeout 30' % name, [t for _, t in steps])

    def test_the_rung_passes_with_the_thugs_fought_and_huleeya_followed(self):
        v, line = judge(self.run_huleeya())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 7 legs, 7 without a teleport; fights '
                               'played: thugs (3 of 3 foes fought)', '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in (1, 2, 3, 6, 7, 8):
            self.assertIn(('arrival', rung), rungs)
        for stage in ('huleeya', 'fools', 'travel', 'cult'):
            for rung in range(3, 9):
                self.assertIn((stage, rung), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            "link:friend's bookstore: topic \"friend's bookstore\", INFO entry 7101",
            'link:troublesome fools: topic "troublesome fools", INFO entry 7102',
            'link:travel together: topic "travel together", INFO entry 7103',
            'choice:1: topic "travel together", INFO entry 7104',
            'link:nerevarine cult: topic "Nerevarine cult", INFO entry 7105'])
        self.assertEqual([lg['kind'] for lg in v.legs], ['waypoint-assisted'] * 7)
        script = [d for s, r, ok, d in v.report if (s, r) == ('arrival', 6)][0]
        self.assertIn('Event: Journal updated (id: A1_7HuleeyaInformant, index 20), set after the door by huleeya\'s '
                      'script', script)
        self.assertEqual(v.as_json()['fights'], [{'stage': 'thugs', 'fought': 3, 'foes': 3}])

    def test_huleeya_left_behind_fails_her_script_rung(self):
        # she did not come through Jobasha's door: her script never runs in the shop, no index 20
        self.assertFails(self.run_huleeya(follows=False), 6, 'arrival', 'waitfor journal A1_7HuleeyaInformant = 20',
                         'did huleeya come through the door?')

    def test_no_window_from_her_greeting_fails_rung_3_after_the_journal(self):
        v = self.assertFails(self.run_huleeya(greets=False), 3, 'arrival', 'waitfor screen dialogue',
                             'no window from the follower\'s ForceGreeting')
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        self.assertTrue({('arrival', 6), ('arrival', 7), ('arrival', 8)} <= rungs, rungs)

    def test_a_fight_that_never_met_the_thugs_fails_the_fight_stage(self):
        v, line = judge(self.run_huleeya(fought=()))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage thugs, outside the ladder): none of the 3 foes '
                                        'fought (urven davor 217852, ethys savil 217853, favel gobor 217854)'),
                        '\n'.join(v.lines()))

    def test_a_thug_left_alive_fails_the_fight_stage(self):
        v, line = judge(self.run_huleeya(dead=(217852, 217854)))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage thugs, outside the ladder): step failed: waitfor '
                                        'dead "ethys savil" timeout 30'), '\n'.join(v.lines()))

    def test_the_thugs_bodies_are_looted_where_the_fight_left_them(self):
        # slice 4 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): after the three are read dead, dbg npcloot takes their named
        # gear off each body (at most four names a call, aw_fight.c AW_FIGHT_ITEMS), each call waiting for its OK, the
        # thrown weapons left (their count after the fight unknown); what is taken is what rung 15 sells (THUG_LOOT)
        texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (HULEEYA + '.awdbg'))]
        loots = [i for i, t in enumerate(texts) if t.startswith('dbg npcloot ')]
        self.assertEqual(len(loots), 5)
        last_dead = max(texts.index('waitfor dead "%s" timeout 30' % n) for n in THUGS.values())
        self.assertLess(last_dead, loots[0])
        taken = {}
        for i in loots:
            ref, *items = shlex.split(texts[i][len('dbg npcloot '):])
            self.assertIn(int(ref), THUGS)
            self.assertLessEqual(len(items), 4)
            for item in items:
                self.assertIn(item, THUG_GEAR[int(ref)])
                taken[item] = taken.get(item, 0) + THUG_GEAR[int(ref)][item]
            self.assertEqual(texts[i + 1:i + 3], ['waitfor line "dbg npcloot: at map" timeout 120',
                                                  'waitfor line "dbg npcloot: OK" timeout 1'])
        self.assertEqual(taken, THUG_LOOT)
        self.assertFalse([t for t in THUG_LOOT if t.startswith('steel throwing')])
        lines = self.run_huleeya()
        for item, n in THUG_LOOT.items():
            self.assertTrue([x for x in lines if x.startswith('Event: Item added (id: %s, count ' % item)], item)
        oks = [x for x in lines if x.startswith('dbg npcloot: OK: ')]
        self.assertEqual(len(oks), 5, oks)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT PASS'), line)

    def test_a_body_that_does_not_open_fails_the_fight_stage(self):
        v, line = judge(self.run_huleeya(shut=(217853,)))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage thugs, outside the ladder): step failed: waitfor '
                                        'line "dbg npcloot: OK" timeout 1'), '\n'.join(v.lines()))

    def test_a_named_thing_not_on_the_body_fails_the_fight_stage(self):
        # the thug's body already emptied of his boots (another hand took them): the loot is not counted as there
        run = HuleeyaRun(quest=HULEEYA, total=HULEEYA_STEPS, saved=self.SAVED)
        del run.bodies[217854]['netch_leather_boots']
        lines = run.log()
        self.assertTrue([x for x in lines if x == "dbg npcloot: netch_leather_boots is not on Favel Gobor's body"])
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage thugs, outside the ladder): step failed: waitfor '
                                        'line "dbg npcloot: OK" timeout 1'), '\n'.join(v.lines()))

    def test_the_cornerclub_road_is_walked_door_by_door(self):
        # the macro's legs from the Library: each door used from the map before it, the map behind it waited for
        steps = chain_lines(ROOT / 'tests' / 'macros' / (HULEEYA + '.awdbg'))
        texts = [x for _, x in steps]
        texts = texts[:[i for i, x in enumerate(texts) if x.startswith('echo ladder huleeya:')][0]]
        uses = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map '))]
        self.assertEqual(uses, [
            'dbg interact ref 216689 walk path', 'waitfor map vpi008 timeout 300',
            'dbg interact ref 482647 walk path', 'waitfor map vivec_city timeout 300',
            'dbg interact ref 186512 walk path', 'waitfor map vqi007 timeout 300',
            'dbg interact ref 216242 walk path', 'waitfor map vqi005 timeout 300',
            'dbg goto ref %d walk path' % HULEEYA_REF])
        self.assertEqual([ql.room_map(c) for c in ('Vivec, Foreign Quarter Lower Waistworks',
                                                   'Vivec, Black Shalk Cornerclub')], ['vqi007', 'vqi005'])

    def test_a_cornerclub_leg_the_walk_cannot_finish_fails_the_road(self):
        # the walk could not go on at the Lower Waistworks' door: since v0.0.75 no teleport takes over (walk path,
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75); four tries, then the run stops there and the road fails by the leg
        lines = self.run_huleeya(flown=(186512,))
        self.assertFails(lines, 2, 'cornerclub', 'leg 3 of 5: step failed: end (until map vqi007 tries 4: not true '
                         'after 4 tries', 'not reached: reference 186512')
        self.assertTrue(lines[-1].startswith('dbgscript ') and ' done: failed ' in lines[-1], lines[-1])

    def test_an_escort_walk_that_teleported_fails_the_road(self):
        self.assertFails(self.run_huleeya(walk='teleport-assisted'), 2, 'escort',
                         'legs 1, 2 teleported where the walk is played (legs 1 to 2)')

    @staticmethod
    def late_door(tries=1, through=True):
        """The club door's use whose watch ended before its load started (INTERACT-DOOR-WINDOW-LONG-FRAME-74: one
        frame of 4.3 s in the frame of the use, on a 64 MB replay): its done line says nothing happened, at the club;
        THROUGH: the door's load came after it all the same."""
        line = ('interact: done: failed: nothing happened: door no window, other scene, item, mover or door changed in '
                '4 s after the use (the game\'s time: 2 frames, each at most 0.1 s of it; 4.4 s by the clock); at map '
                'vqi005, Interior, cell "Vivec, Black Shalk Cornerclub", local unknown, facing E; waypoint-assisted; '
                'route grid, 9 of 9 points walked, 0 seams, 0 side steps, 0 times round')
        start = ('interact: start: door door, reference %d, base game, map vqi005 (Interior) at 0 0 0; by walk, over '
                 'the path grid' % CLUB_DOOR)
        return {('dbg interact ref %d walk path' % CLUB_DOOR, n): {
            'out': [start, line], 'game': {'map': 'vqi007' if through else 'vqi005'}} for n in range(1, tries + 1)}

    def test_a_door_whose_load_came_after_its_use_ends_the_leg_by_the_scene(self):
        # the leg ends at the Lower Waistworks: the door is used once, never again from the other side, and the road
        # counts it as used, seen by the scene; on the done line alone the macro tried the door four times more
        lines = self.run_huleeya(change=self.late_door())
        v, line = judge(lines)
        # the road walked door by door (five legs to the club, two of the escort; v0.0.74-questchart 945467db8)
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 7 legs, 7 without a teleport; fights '
                               'played: thugs (3 of 3 foes fought)', '\n'.join(v.lines()))
        self.assertEqual(sum(1 for x in lines if x.startswith('interact: start: door door, reference %d' % CLUB_DOOR)),
                         1)
        club = [lg for lg in v.legs if 'reference %d' % CLUB_DOOR in lg['what']]
        self.assertEqual([(lg['outcome'], lg['tries']) for lg in club], [('door used', 2)])   # its walk and its use
        self.assertTrue(club[0]['scene'].startswith('waitfor map vqi007 timeout 300'), club[0]['scene'])
        road = [d for s, r, ok, d in v.report if (s, r) == ('escort', 2) and ok][0]
        self.assertIn('leg 1: the door used, seen by the scene after its use said nothing happened (waitfor map '
                      'vqi007 timeout 300', road)
        # a door used on its done line is not marked
        v, line = judge(self.run_huleeya())
        self.assertEqual([lg['scene'] for lg in v.legs], [''] * 7)

    def test_a_door_that_truly_did_nothing_still_fails_the_road(self):
        # the scene never changed: four tries, then the until's end fails naming the map, and no leg is called used
        lines = self.run_huleeya(change=self.late_door(tries=4, through=False))
        v = self.assertFails(lines, 2, 'escort', 'until map vqi007 tries 4: not true after 4 tries: map vqi005')
        club = [lg for lg in v.legs if 'reference %d' % CLUB_DOOR in lg['what']]
        self.assertEqual([(lg['outcome'], lg['scene']) for lg in club], [('failed: nothing happened', '')])

    def test_jobashas_door_whose_load_came_after_its_use_is_judged_by_the_scene(self):
        # the arrival's single use: its done line says nothing happened in the Lower Waistworks, the shop loaded after
        # it and her script ran there; the arrival's rung 2 counts the door used, seen by the shop's map
        start = ('interact: start: door door, reference %d, base game, map vqi007 (Interior) at 0 0 0; by walk, over '
                 'the path grid' % SHOP_DOOR)
        late = ('interact: done: failed: nothing happened: door no window, other scene, item, mover or door changed in '
                '4 s after the use (the game\'s time: 2 frames, each at most 0.1 s of it; 4.4 s by the clock); at map '
                'vqi007, Interior, cell "Vivec, Foreign Quarter Lower Waistworks", local unknown, facing E; '
                'waypoint-assisted; route grid, 9 of 9 points walked, 0 seams, 0 side steps, 0 times round')
        key = ('dbg interact ref %d walk path' % SHOP_DOOR, 1)
        lines = self.run_huleeya(change={key: {
            'out': [start, late] + HuleeyaRun.journal(20, 'Huleeya has followed me to Jobasha\'s Rare Books.'),
            'game': {'map': 'vqi016', 'screen': 'dialogue', 'speaker': 'Huleeya'}}})
        v, line = judge(lines)
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 7 legs, 7 without a teleport; fights '
                               'played: thugs (3 of 3 foes fought)', '\n'.join(v.lines()))
        door = [d for s, r, ok, d in v.report if (s, r) == ('arrival', 2) and ok][0]
        # her greeting is open as the shop loads, so no map step completes there (the engine's map and loaded need the
        # game in play): the index her script sets only in the shop, after the use, is the room seen
        self.assertTrue(door.startswith(late + '; the door used, seen by the scene after its use said nothing happened '
                                        '(waitfor journal A1_7HuleeyaInformant = 20 timeout 300')
                        and door.endswith('(journal A1_7HuleeyaInformant: stage 20), set by huleeya\'s script only in '
                                          'that room)'), door)
        # the door truly did nothing: the shop never came and her script never ran, rung 2 names the use
        lines = self.run_huleeya(change={key: {'out': [start, late], 'game': {'map': 'vqi007'}}})
        self.assertFails(lines, 2, 'arrival', 'nothing happened', 'Lower Waistworks')
        # the engine's order (seen in play 2026-12-17, fix5): her script sets 20 and opens her greeting while the use is
        # watched, so the journal lines come before the door's done line, which names the dialogue opened
        seen = ('interact: done: door used: in_velothismall_ndoor_01 (807 of 954) (reference %d); also dialogue opened, '
                'notice: Your journal has been updated.; at map vqi016, Interior, cell "Vivec, Jobasha\'s Rare Books", '
                'local 16 -8 -23, facing W 270 P:0; full gameplay; route straight (the target nearer than the path '
                'grid)' % SHOP_DOOR)
        lines = self.run_huleeya(change={key: {
            'out': [start] + HuleeyaRun.journal(20, 'Huleeya has followed me to Jobasha\'s Rare Books.') + [seen],
            'game': {'map': 'vqi016', 'screen': 'dialogue', 'speaker': 'Huleeya'}}})
        v, line = judge(lines)
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 7 legs, 7 without a teleport; fights '
                               'played: thugs (3 of 3 foes fought)', '\n'.join(v.lines()))
        # the door used but she did not come through it: her script never ran in the shop, rung 6 says so
        used = ('interact: done: door used: door (reference %d); at map vqi016, Interior, cell "Vivec, Jobasha\'s Rare '
                'Books", local unknown, facing E; waypoint-assisted; route grid, 9 of 9 points walked, 0 seams, 0 side '
                'steps, 0 times round' % SHOP_DOOR)
        lines = self.run_huleeya(change={key: {'out': [start, used], 'game': {'map': 'vqi016'}}})
        self.assertFails(lines, 6, 'arrival', 'stage 18', 'did huleeya come through the door?')

    def test_the_thugs_fight_reads_the_players_place_after_each_fight(self):
        # the blow rule's first check on the next build: the place after each fight, the no-swing lines read
        steps = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_huleeya_thugs.awdbg')]
        fights = [i for i, t in enumerate(steps) if t == 'dbg fightallhostiles once']
        self.assertEqual(len(fights), 2)
        for i in fights:
            self.assertEqual(steps[i + 1:i + 3], ['waitfor line "killed, " timeout 600', 'dbg pos'])
        notes = (ROOT / 'tests/macros/quests/main/seg_huleeya_thugs.awdbg').read_text(encoding='utf-8')
        for words in ('THE FIRST CHECK ON THE NEXT BUILD', 'FIGHTALL-SWINGS-THROUGH-ALLY-74',
                      '"the blow\n# would find NAME (entity N) first"', 'a step aside'):
            self.assertIn(words, notes)

    def test_every_door_leg_of_the_quest_macros_ends_by_its_scene(self):
        # INTERACT-DOOR-WINDOW-LONG-FRAME-74: a door leg's until looks at the map, never at the use's done line alone;
        # each try waits a second of the game's clock and the load after the use's done line
        legs = 0
        for path in sorted((ROOT / 'tests' / 'macros' / 'quests').rglob('*.awdbg')):
            steps = [x for _, x in script_lines(path)]
            if path.name == 'seg_room_door_leg.awdbg':
                # INTERACT-SAME-MAP-DOOR-NOTHING-HAPPENED-75 (rung 47): a load door into its own room leaves the map as
                # it was, so no map can end its leg; its loop reads the use's own outcome, "door used" only where the
                # engine saw the load in the use's watch, then the load is waited for and the map asserted unchanged
                i = steps.index('until line "interact: done: door used" tries 4')
                self.assertEqual(steps[i + 5:i + 10], ['dbg interact ref $4 walk path',
                                                       'waitfor line "interact: done" timeout 600', 'end',
                                                       'waitfor loaded timeout 300', 'assert map $5'])
                self.assertEqual(steps[i - 1], 'assert map $5')
                continue
            self.assertNotIn('until line "interact: done: door used" tries 4', steps, path.name)
            self.assertNotIn('waitfor line "interact: done: door used" timeout 1', steps, path.name)
            for i, x in enumerate(steps):   # a single use of a load door: the same waits, then the room seen
                if x == 'dbg interact ref %d walk path' % SHOP_DOOR:
                    # FOLLOWER-ARRIVES-IN-PLAYER-WAY-74: Huleeya's ForceGreeting opens the window as the shop loads,
                    # so no loaded or map wait can hold there; the index her script sets only in the shop is the
                    # room seen (quest_ladder.arrived_by_script), the map waited for after the Goodbye
                    legs += 1
                    self.assertEqual(steps[i + 1:i + 5], ['waitfor line "interact: done" timeout 300', 'sleep 1',
                                                          'waitfor journal A1_7HuleeyaInformant = 20 timeout 300',
                                                          'waitfor screen dialogue timeout 30'])
                    self.assertIn('waitfor map vqi016 timeout 30', steps[i + 5:], path.name)
            for i, x in enumerate(steps):
                if not x.startswith('until map '):
                    continue
                depth, end = 0, i
                for end in range(i, len(steps)):     # the until's own end: an if inside it opens and ends its own
                    depth += steps[end].startswith(('if ', 'until ')) - (steps[end] == 'end')
                    if not depth:
                        break
                body = steps[i + 1:end]
                use = [k for k, y in enumerate(body) if y.startswith('dbg interact ref ')]
                if not use:
                    continue
                legs += 1
                # the Cavern of the Incarnate's door (rung 39) holds the player 5 seconds before it loads
                # (CavernIncarnateDoor: DisablePlayerControls, a timer over 5, then Activate), past the use's watch of
                # 4: three seconds there, so that no second use walks into its load
                held = 'dbg interact ref %d walk path' % CAVERN_DOOR in body
                self.assertEqual(body[use[-1] + 1:], ['waitfor line "interact: done" timeout 600',
                                                      'sleep 3' if held else 'sleep 1', 'waitfor loaded timeout 300'],
                                 path.name)
                self.assertEqual(steps[end + 1:end + 3], ['waitfor loaded timeout 300',
                                                          'waitfor map %s timeout 300' % x.split()[2]], path.name)
        self.assertEqual(legs, 34)  # thirty-three until legs (seg_door_leg's, Ilunibi's door, seg_walked_door_leg,
        #                             seg_spared_door_leg, seg_unseen_door_leg, seg_fought_door_leg, seg_door_out,
        #                             seg_urshilaku_door_out, seg_assisted_door_leg, rung 25's first tower leg,
        #                             seg_hasphat_favor's two guild doors, seg_ark_road's two, seg_hasphat_notes's
        #                             guild door, seg_caius_notes's two, seg_sharn_errand's two,
        #                             seg_caius_promotion's two, and the opening's four by reference,
        #                             OPENING-PLAYED-FROM-RESTART-75: seg_restart_pier's office door,
        #                             seg_restart_release's yard, captain's and release doors, written out, among
        #                             them; the Hall of Wisdom's other way round its held corridor,
        #                             LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: seg_wisdom_milo_door's south and north
        #                             canton doors, seg_wisdom_out_south's north door, rung 39's Cavern of the
        #                             Incarnate's door) and the shop door; the
        #                             opening's hatch (by its id) is the fifth

    def test_the_travel_answer_without_its_journal_fails_rung_7(self):
        # the answer picked, but not the one that sets 18 (the thugs talked round would give INFO 11390266152058014181)
        lines = self.run_huleeya(change={('dbg autodialogue guided choice:1', 1): {'out': [
            'Autodialogue: guided, 1 step: choice:1', 'Autodialogue: conversation open (Huleeya), generation 1',
            'Autodialogue step 1/1 choice:1: OK: topic "travel together", INFO entry 7106, generation 2',
            'Autodialogue: done: OK (1 step, Huleeya)']}})
        self.assertFails(lines, 7, 'travel', 'waitfor journal A1_7HuleeyaInformant = 18')


DREAM = 'quests/main/dream_three_from_mehra_milo'
DREAM_STEPS = 128        # tools/macro_library.py expands it to that many steps (each until's body once); five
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


class DreamTests(unittest.TestCase):
    """The dream rung as a waypoint entry (quests/main/dream_three_from_mehra_milo): from the save mehra_milo, one leg
    to the St. Olms Underworks, a rest there that the main quest's Sleepers script wakes with the third dream
    (A1_Dreams 1 to 10, its box answered by seg_box_ok), then a second rest there with no dream; the chart's dream3 and
    vivecin checks counted by it."""

    SAVED = {'map': 'vpi011', 'journal': dict(HuleeyaTests.SAVED['journal'], A1_Dreams=1),
             'items': dict(HuleeyaTests.SAVED['items'], gold_001=saved_gold(DREAM))}

    def run_dream(self, **kw):
        return DreamRun(quest=DREAM, total=DREAM_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    @staticmethod
    def evidence(v, stage, rung):
        return [d for s, r, ok, d in v.report if (s, r) == (stage, rung) and ok][0]

    def test_the_entry_starts_from_mehra_milo_and_rests_in_a_room_of_vivec(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(DREAM)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'mehra_milo', 'from': MILO})
        steps = chain_lines(ROOT / 'tests' / 'macros' / (DREAM + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', x).group(1) for _, x in steps if x.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[DREAM]['stages']])
        self.assertEqual(sum(1 for _, x in steps if not x.startswith('on ')), DREAM_STEPS)
        self.assertEqual([' '.join(x.split()[1:4]) for _, x in steps if x.startswith('on ')], [
            'death call quests/main/stop_on_event', 'arrest call quests/main/stop_on_event',
            'messagebox call quests/main/seg_box_ok', 'levelup call quests/main/stop_on_event'])
        # the rests where the window offers Rest, never in the Library of Vivec (no sleep there), the journal read
        # before and after each
        self.assertEqual(ql.MAPS['underworks'], 'voi016')
        self.assertEqual([x for _, x in steps if x.startswith(('dbg rest', 'assert map', 'assert journal A1_Dreams'))], [
            'assert map vpi011', 'assert journal A1_Dreams = 1', 'assert map voi016', 'dbg rest 8',
            'assert journal A1_Dreams = 10', 'assert journal A1_Dreams = 10', 'assert map voi016', 'dbg rest 8',
            'assert journal A1_Dreams = 10'])

    def test_the_third_dream_then_a_rest_without_one_pass(self):
        v, line = judge(self.run_dream())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 6 legs, 6 without a teleport',
                         '\n'.join(v.lines()))
        self.assertIn('6 legs: 6 waypoint-assisted', self.evidence(v, 'underworks', 2))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        self.assertLessEqual({('dream', r) for r in (0, 1, 2, 6, 7, 8)} | {('nodream', r) for r in (0, 1, 2, 6, 7)},
                             rungs)
        woke = self.evidence(v, 'dream', 6)
        for words in ("woken after 1 of 8 hours (a script's WakeUpPC, or the window closed); sleep scripts: WakeUpPC 1, "
                      'placements 0 during the hours', 'the message box answered by quests/main/seg_box_ok'):
            self.assertIn(words, woke)
        self.assertNotIn('assassin', woke)
        self.assertIn('Event: Journal updated (id: A1_Dreams, index 10)', self.evidence(v, 'dream', 7))
        quiet = self.evidence(v, 'nodream', 6)
        self.assertIn('8 of 8 hours passed; sleep scripts: WakeUpPC 0, placements 0 during the hours; 240 frames '
                      'asleep, no message box', quiet)
        self.assertIn('no journal line for A1_Dreams during the rest', self.evidence(v, 'nodream', 7))

    def test_the_road_is_walked_door_by_door(self):
        # the macro's legs: each door used from the map before it, the map behind it waited for, Addhiranirr last
        steps = chain_lines(ROOT / 'tests' / 'macros' / (DREAM + '.awdbg'))
        uses = [x for _, x in steps if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map '))]
        self.assertEqual(uses, [
            'dbg interact ref 216689 walk path', 'waitfor map vpi008 timeout 300',
            'dbg interact ref 482647 walk path', 'waitfor map vivec_city timeout 300',
            'dbg interact ref 137082 walk path', 'waitfor map voi024 timeout 300',
            'dbg interact ref 216482 walk path', 'waitfor map voi008 timeout 300',
            'dbg interact ref 424452 walk path', 'waitfor map voi016 timeout 300',
            'dbg goto ref %d walk path' % UNDERWORKS_REF])
        self.assertEqual([ql.room_map(c) for c in ('Vivec, Hall of Wisdom', 'Vivec, St. Olms Waistworks',
                                                   'Vivec, St. Olms Canalworks')], ['vpi008', 'voi024', 'voi008'])

    def test_a_leg_the_walk_cannot_finish_fails_the_road(self):
        # the walk could not go on at the Waistworks' door: since v0.0.75 no teleport takes over (walk path,
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75); four tries, then the run stops there, before the rests, and the road
        # fails by the leg (up to v0.0.74 auto took the teleport and the run went on to both rests)
        lines = self.run_dream(flown=(137082,))
        self.assertFails(lines, 2, 'underworks', 'leg 3 of 6: step failed: end (until map voi024 tries 4: not true '
                         'after 4 tries', 'not reached: reference 137082')
        self.assertEqual(sum(1 for x in lines if x.startswith('dbg rest: OK')), 0)
        self.assertTrue(lines[-1].startswith('dbgscript ') and ' done: failed ' in lines[-1], lines[-1])

    def test_a_rest_the_window_refuses_fails_rung_2(self):
        lines = self.run_dream(change={('dbg rest 8', 1): {'out': [
            'dbg rest: REFUSED: you may not rest here (the window offers only Wait here: dbg wait waits)']}})
        self.assertFails(lines, 2, 'dream', 'dbg rest: REFUSED: you may not rest here')

    def test_a_rest_the_script_did_not_wake_fails_rung_6(self):
        # every hour passed asleep, no box, A1_Dreams still 1
        self.assertFails(self.run_dream(sleepers=False), 6, 'dream',
                         'the rest was not woken by a script: 8 of 8 hours passed')

    def test_a_box_on_the_second_rest_fails_it(self):
        self.assertFails(self.run_dream(again=True), 6, 'nodream', 'a message box over the game during the rest')

    def test_tribunals_assassin_is_no_dream(self):
        # the second rest woken by the assassin alone, placed and fought: still no dream
        v, line = judge(self.run_dream(assassin=(2,)))
        self.assertTrue(line.startswith('QUEST RESULT PASS'), '\n'.join(v.lines()))
        self.assertIn("woken by Tribunal's assassin only: sleep scripts: dbAttackScript rolled 10 of 0..99",
                      self.evidence(v, 'nodream', 6))
        # the dream's rest with an assassin as well
        v, line = judge(self.run_dream(assassin=(1,)))
        self.assertTrue(line.startswith('QUEST RESULT PASS'), '\n'.join(v.lines()))
        self.assertIn("Tribunal's assassin as well: sleep scripts: dbAttackScript rolled 10 of 0..99",
                      self.evidence(v, 'dream', 6))
        # the assassin's WakeUpPC and another script's in the second rest: that one is no rest without a dream
        self.assertFails(self.run_dream(assassin=(2,), extra=1), 6, 'nodream',
                         "a script woke the rest, besides Tribunal's assassin: woken after 1 of 8 hours",
                         'WakeUpPC 2, placements 1')
        # a script's WakeUpPC with no assassin and no box
        self.assertFails(self.run_dream(extra=1), 6, 'nodream',
                         "a script woke the rest, not Tribunal's assassin")

    def test_the_charts_dream3_and_vivecin_checks_are_counted_by_it(self):
        row = [r for r in ql.CHART if r['id'] == 'sleepers'][0]
        checks = {c['id']: c for c in row['checks']}
        for cid in ('dream3', 'vivecin'):
            self.assertEqual(checks[cid]['rungs'], (DREAM,))
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        item = [it for it in ml.chart_rows(ml.Library(ROOT)) if it['row']['id'] == 'sleepers'][0]
        self.assertIn(DREAM, item['rungs'])     # its rest sets A1_Dreams 10, one of the row's journals
        self.assertIn(10, item['reached']['A1_Dreams'])
        # no longer MISSING: WRITTEN until a try passes it in play, then PASSED
        states = {c['check']['id']: c['state'] for c in item['checks']}
        for cid in ('dream3', 'vivecin'):
            self.assertIn(states[cid], ('WRITTEN', 'PASSED'), cid)


ADDHIRANIRR = 'quests/main/from_huleeya_to_addhiranirr'
ADDHIRANIRR_STEPS = 267 # tools/macro_library.py expands it to that many steps (each until's body once); nine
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


class AddhiranirrTests(unittest.TestCase):
    """Rung 11 as a waypoint entry (quests/main/from_huleeya_to_addhiranirr): from the save huleeya, Addhiranirr and
    her topic on Duvianus (12), the lie to Duvianus (15), her greeting's thanks (a greeting stage, 30), the Sixth House
    cult (45), kept over addhiranirr."""

    SAVED = {'map': 'vqi016', 'journal': dict(HuleeyaTests.SAVED['journal'], A1_7HuleeyaInformant=50),
             'items': dict(HuleeyaTests.SAVED['items'], gold_001=saved_gold(ADDHIRANIRR), bk_a1_7_huleeyainformant=1,
                           **THUG_LOOT)}

    def run_cat(self, **kw):
        return AddhiranirrRun(quest=ADDHIRANIRR, total=ADDHIRANIRR_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_huleeya_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(ADDHIRANIRR)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'huleeya', 'from': HULEEYA})
        self.assertEqual(e['header']['saves'], ['addhiranirr'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (ADDHIRANIRR + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[ADDHIRANIRR]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), ADDHIRANIRR_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_huleeya.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_huleeya.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # the lie is the first answer of his Choice: the third sends him to her (index 53, the bad path)
        self.assertIn('dbg autodialogue guided choice:1', [t for _, t in steps])
        self.assertNotIn('dbg autodialogue guided choice:3', [t for _, t in steps])

    def test_the_book_is_bought_on_jobashas_page(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): the copy of Progress of Truth that Caius asks for in rung 12
        # is bought where this rung starts, on Jobasha's own Barter page (a buy stage, played), never given
        steps = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (ADDHIRANIRR + '.awdbg'))]
        self.assertFalse([x for x in steps if '->additem' in x or x.startswith(('dbg give', 'aw_inventory give'))])
        buy = steps.index('dbg barter buy bk_progressoftruth 1')
        self.assertLess(steps.index('dbg interact ref 218138 walk path'), buy)
        self.assertLess(buy, steps.index('dbg interact ref 218155 walk path'))
        self.assertEqual(steps[buy + 1:buy + 3], ['waitfor line "barter: buy: done: 1 bk_progressoftruth " timeout 30',
                                                  'waitfor item bk_progressoftruth >= 1 timeout 10'])
        stage = [s for s in ql.QUESTS[ADDHIRANIRR]['stages'] if s['id'] == 'truthbook'][0]
        self.assertEqual((stage['kind'], stage['speaker'], stage['item'], stage['from_map']),
                         ('buy', 'jobasha', 'bk_progressoftruth', 'vqi016'))
        v, line = judge(self.run_cat())
        row = [d for s, r, ok, d in v.report if s == 'truthbook' and ok]
        price, gold = paid('jobasha', 'bk_progressoftruth'), self.SAVED['items']['gold_001']
        self.assertTrue(row and 'gold %d -> %d, carried 0 -> 1' % (gold, gold - price) in row[0], row)

    def test_too_little_gold_fails_the_purchase(self):
        poor = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=100))
        lines = AddhiranirrRun(quest=ADDHIRANIRR, total=ADDHIRANIRR_STEPS, saved=poor).log()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage truthbook, outside the ladder): step failed: waitfor '
                                        'line "barter: buy: done: 1 bk_progressoftruth "'), line)
        self.assertIn('barter: buy: REFUSED: not enough gold', line)

    def test_the_rung_passes_with_the_lie_and_her_thanks(self):
        v, line = judge(self.run_cat())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 12 legs, 12 without a teleport; '
                               'purchases played: truthbook (1 bk_progressoftruth from Jobasha for %d gold)'
                               % paid('jobasha', 'bk_progressoftruth'), '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage in ('addhiranirr', 'lie', 'thanks'):
            for rung in range(1, 9):
                self.assertIn((stage, rung), rungs)
        greet = [d for s, r, ok, d in v.report if (s, r) == ('thanks', 5)]
        self.assertTrue(greet[0].startswith('Event: Journal updated (id: A1_6_AddhiranirrInformant, index 30), set as '
                                            'the window opened'), greet)
        self.assertEqual([i['picked'] for i in v.infos], [
            'link:census and excise agent: topic "Census and Excise agent", INFO entry 6101',
            'topic:addhiranirr: topic "Addhiranirr", INFO entry 6102',
            'choice:1: topic "Addhiranirr", INFO entry 6103',
            'link:sixth house cult: topic "Sixth House cult", INFO entry 6104'])

    def test_the_roads_are_walked_door_by_door(self):
        # to her from Jobasha's, up to him, back down to her: each door used from the map before it
        steps = chain_lines(ROOT / 'tests' / 'macros' / (ADDHIRANIRR + '.awdbg'))
        texts = [x for _, x in steps]
        texts = texts[:[i for i, x in enumerate(texts) if x.startswith('echo ladder addhiranirrkept:')][0]]
        uses = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map '))]

        def doors(*legs):
            return [x for ref, m in legs
                    for x in ('dbg interact ref %d walk path' % ref, 'waitfor map %s timeout 300' % m)]

        # first, in the shop, the walk up to Jobasha for the book (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, since v0.0.75)
        self.assertEqual(uses, ['dbg interact ref 218138 walk path'] + doors((218155, 'vqi007'), (216218, 'vivec_city'), (137082, 'voi024'),
                                     (216482, 'voi008'), (424452, 'voi016')) +
                         ['dbg goto ref %d walk path' % CAT_REF, 'dbg interact ref %d walk path' % CAT_REF] +
                         doors((424780, 'voi008'), (203509, 'voi024')) +
                         ['dbg goto ref %d walk path' % DUVIANUS_REF, 'dbg interact ref %d walk path' % DUVIANUS_REF] +
                         doors((216482, 'voi008'), (424452, 'voi016')) +
                         ['dbg goto ref %d walk path' % CAT_REF, 'dbg interact ref %d walk path' % CAT_REF])

    def test_a_leg_up_the_walk_cannot_finish_fails_the_duvianus_road(self):
        # the walk could not reach the door overhead: since v0.0.75 no teleport takes over (walk path,
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75); four tries, then the run stops there and the road to him fails by the leg
        v = self.assertFails(self.run_cat(flown=(424780,)), 2, 'duvianus',
                             'leg 1 of 3: step failed: end (until map voi008 tries 4: not true after 4 tries',
                             'not reached: reference 424780')
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        self.assertIn(('underworks', 2), rungs)

    def test_a_greeting_without_her_thanks_fails_rung_5(self):
        self.assertFails(self.run_cat(thanks=False), 5, 'thanks',
                         'no A1_6_AddhiranirrInformant index 30 set by the greeting')

    def test_the_wrong_answer_to_duvianus_fails_rung_7(self):
        # the third answer (the underworks) sets 53: no 15
        lines = self.run_cat(change={('dbg autodialogue guided choice:1', 1): {'out': [
            'Autodialogue: guided, 1 step: choice:1', 'Autodialogue: conversation open (Duvianus Platorius), '
            'generation 1', 'Autodialogue step 1/1 choice:1: OK: topic "Addhiranirr", INFO entry 6105, generation 2',
            'Autodialogue: done: OK (1 step, Duvianus Platorius)'] + AddhiranirrRun.journal(53, 'I told him.')}})
        self.assertFails(lines, 7, 'lie', 'waitfor journal A1_6_AddhiranirrInformant = 15')


REPORT = 'quests/main/from_addhiranirr_to_caius_report'
REPORT_STEPS = 169 # tools/macro_library.py expands it to that many steps (each until's body once); 87 up to
                   # v0.0.74, its one teleported leg from Vivec; 172 with the book given here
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
REPORT_PASS = ('QUEST RESULT PASS: rungs 0 to 9 held; the road 6 legs, 6 without a teleport; services used: striderback '
               '(Travel to Balmora, %d gold)' % stage_fare(REPORT, 'striderback'))


class ReportTests(unittest.TestCase):
    """Rung 12 as a waypoint entry (quests/main/from_addhiranirr_to_caius_report): from the save addhiranirr, a copy
    of Progress of Truth given (a declared prep), the road to Caius, the report under orders (50, Blades Journeyman),
    kept over caius_report."""

    SAVED = {'map': 'voi016',
             'journal': dict(AddhiranirrTests.SAVED['journal'], A1_6_AddhiranirrInformant=45),
             'items': dict(AddhiranirrTests.SAVED['items'], gold_001=saved_gold(REPORT), bk_progressoftruth=1)}

    def run_report(self, **kw):
        kw.setdefault('talks', REPORT_TALKS)
        return ReportRun(quest=REPORT, total=REPORT_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_addhiranirr_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(REPORT)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'addhiranirr', 'from': ADDHIRANIRR})
        self.assertEqual(e['header']['saves'], ['caius_report'])
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (REPORT + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[REPORT]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), REPORT_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_addhiranirr.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_addhiranirr.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # the book is carried from the start (bought in rung 11, never given since v0.0.75), and the report checks it
        # is carried before orders is asked
        texts = [t for _, t in steps]
        self.assertFalse([x for x in texts if '->additem' in x])
        self.assertIn('assert item bk_progressoftruth = 1', start)
        ask = texts.index('dbg autodialogue guided link:orders')
        self.assertLess(texts.index('assert item bk_progressoftruth = 1'), ask)
        self.assertLess(texts.index('assert item bk_progressoftruth >= 1'), ask)

    def test_the_way_back_to_caius_is_played(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: up out of the Underworks and to the caravaner walked, his Travel row, the
        # ride to Balmora by the menu with the gold read before and after, then Caius's door and Caius walked to
        steps = chain_lines(ROOT / 'tests' / 'macros' / (REPORT + '.awdbg'))
        texts = [x for _, x in steps]
        self.assertEqual([t for t in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', t) or
                          t.startswith(('tp ', 'dbg tp', 'dbg travel ride 1'))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                'player->getitemcount', 'dbg autodialogue guided service:'))]
        self.assertEqual(way, [
            'dbg interact ref 424780 walk path', 'waitfor map voi008 timeout 300',
            'dbg interact ref 203509 walk path', 'waitfor map voi024 timeout 300',
            'dbg interact ref 216486 walk path', 'waitfor map vivec_city timeout 300',
            'dbg goto ref 363340 walk path', 'player->getitemcount gold_001', 'dbg interact ref 363340 walk path',
            'dbg autodialogue guided service:travel', 'dbg travel ride balmora', 'waitfor map balmora timeout 300',
            'player->getitemcount gold_001',
            'dbg interact ref 32637 walk path', 'waitfor map bmcaius timeout 300',
            'dbg goto ref 67647 walk path', 'dbg interact ref 67647 walk path'])

    def test_the_rung_passes_with_the_book_carried(self):
        v, line = judge(self.run_report())
        self.assertEqual(line, REPORT_PASS, '\n'.join(v.lines()))
        rows = [d for s, r, ok, d in v.report if s == 'striderback']
        gold = ledger_points(REPORT)[(REPORT, 'striderback')]
        self.assertTrue(rows and 'the gold %d before the ride, %d after the arrival' % (
            gold, gold - ride('adondasi sadalvel', 19)) in rows[0], rows)
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('report', rung), rungs)
        self.assertIn(('reportkept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], ['link:orders: topic "orders", INFO entry 4310'])

    def test_the_book_not_carried_fails_the_start(self):
        bare = dict(self.SAVED, items=dict(self.SAVED['items'], bk_progressoftruth=0))
        v, line = judge(ReportRun(quest=REPORT, total=REPORT_STEPS, saved=bare).log())
        self.assertTrue(line.startswith('QUEST RESULT FAIL rung 0 the start state (stage start): step failed: assert '
                                        'item bk_progressoftruth = 1'), line)

    def test_caius_sending_the_player_for_the_book_fails_rung_7(self):
        # INFO 1629619842882527404's answer: no journal change, no rank, no gold
        lines = self.run_report(talks=(('orders', 4309, []), (None, -1, [])))
        self.assertFails(lines, 6, 'report', 'no Event line for 200 gold')

    def test_no_promotion_fails_rung_6(self):
        talks = ((REPORT_TALKS[0][0], REPORT_TALKS[0][1], REPORT_TALKS[0][2][:-1]),) + REPORT_TALKS[1:]
        self.assertFails(self.run_report(talks=talks), 6, 'report', 'no Event line for the rank of Blades Journeyman')

    def test_the_report_not_read_finished_after_the_load_fails_rung_9(self):
        lines = self.run_report(change={('dbg quest A1_V_VivecInformants', 1): {'out': [
            'Vivec Informants (A1_V_VivecInformants): stage 50 now, active; 3 stages']}})
        self.assertFails(lines, 9, 'reportkept', 'waitfor line "stage 50 now, finished"')


ZAINSUBANI = 'quests/main/from_caius_report_to_zainsubani'
ZAINSUBANI_STEPS = 241 # tools/macro_library.py expands it to that many steps (each until's body once); 130 up to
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


class ZainsubaniTests(unittest.TestCase):
    """Rung 13 as a waypoint entry (quests/main/from_caius_report_to_zainsubani)."""

    SAVED = {'map': 'bmcaius', 'journal': dict(ReportTests.SAVED['journal'], A1_V_VivecInformants=50),
             'items': dict(ReportTests.SAVED['items'], gold_001=saved_gold(ZAINSUBANI), bk_progressoftruth=1)}

    def run_zain(self, **kw):
        kw.setdefault('talks', ZAINSUBANI_TALKS)
        return ZainsubaniRun(quest=ZAINSUBANI, total=ZAINSUBANI_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_report_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(ZAINSUBANI)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'caius_report', 'from': REPORT})
        self.assertEqual(e['header']['saves'], ['zainsubani'])
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (ZAINSUBANI + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[ZAINSUBANI]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), ZAINSUBANI_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_report.awdbg')
                if t.startswith(('assert map', 'assert journal'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_caius_report.awdbg')
                 if t.startswith(('assert map', 'assert journal')) and 'A1_11' not in t]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # the gift is the one book of the three he does not own (the master places the other two in his room), bought
        # on Codus Callonus's page on the way to the inn since v0.0.75, never given
        texts = [t for _, t in steps]
        self.assertFalse([x for x in texts if '->additem' in x])
        buy = texts.index('dbg barter buy bk_words_of_the_wind 1')
        self.assertLess(texts.index('dbg interact ref 13965 walk path'), buy)
        self.assertLess(buy, texts.index('dbg interact ref 8155 walk path'))
        self.assertLess(buy, texts.index('assert item bk_words_of_the_wind >= 1'))

    def test_the_way_to_aldruhn_is_played(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: out of Caius's house and to the caravaner walked, his Travel row, the ride
        # to Ald-ruhn by the menu with the gold read before and after, then over the map border into the town, the
        # inn's door and Hassour, walked; up to v0.0.74 one teleported leg
        steps = chain_lines(ROOT / 'tests' / 'macros' / (ZAINSUBANI + '.awdbg'))
        texts = [x for _, x in steps]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x) or
                          x.startswith(('tp ', 'dbg tp', 'dbg travel ride 1'))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                'player->getitemcount', 'dbg autodialogue guided service:'))]
        self.assertEqual(way[:21], [
            'dbg interact ref 67647 walk path',
            'dbg interact ref 57327 walk path', 'waitfor map balmora timeout 300',
            'dbg goto ref 270749 walk path', 'player->getitemcount gold_001', 'dbg interact ref 270749 walk path',
            'dbg autodialogue guided service:travel', 'dbg travel ride ald-ruhn', 'waitfor map vf0801 timeout 300',
            'player->getitemcount gold_001',
            'dbg goto ref 10072 run path', 'dbg interact ref 10072 walk path', 'waitfor map rie9133221ca timeout 300',
            'dbg interact ref 13965 walk path',
            'dbg interact ref 13964 walk path', 'waitfor map vf0877 timeout 300',
            'dbg goto ref 8155 run path', 'dbg interact ref 8155 walk path', 'waitfor map ri62eedf6bdd timeout 300',
            'dbg goto ref %d walk path' % HASSOUR_REF, 'dbg interact ref %d walk path' % HASSOUR_REF])

    def test_the_border_into_aldruhn_is_walked_over(self):
        # since v0.0.75 the border is walked over on the way to Codus Callonus's bookshop (stage bookshop)
        v, line = judge(self.run_zain())
        road = [d for s, r, ok, d in v.report if s == 'bookshop']
        lines = self.run_zain()
        self.assertTrue(any('map border: vf0801 to vf0877 by the engine\'s handoff' in x for x in lines), road)
        rows = [d for s, r, ok, d in v.report if s == 'strider']
        gold = ledger_points(ZAINSUBANI)[(ZAINSUBANI, 'strider')]
        self.assertTrue(rows and 'the gold %d before the ride, %d after the arrival' % (
            gold, gold - ride('selvil sareloth', 18)) in rows[0], rows)

    def test_the_rung_passes_with_the_gift_bought(self):
        v, line = judge(self.run_zain())
        fare, price = ride('selvil sareloth', 18), paid('codus callonus', 'bk_words_of_the_wind')
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 8 legs, 8 without a teleport; services '
                               'used: strider (Travel to Ald-ruhn, %d gold); purchases played: giftbook (1 '
                               'bk_words_of_the_wind from Codus Callonus for %d gold)' % (fare, price),
                         '\n'.join(v.lines()))
        row = [d for s, r, ok, d in v.report if s == 'giftbook' and ok]
        gold = ledger_points(ZAINSUBANI)[(ZAINSUBANI, 'giftbook')]
        self.assertTrue(row and 'gold %d -> %d, carried 0 -> 1' % (gold, gold - price) in row[0], row)
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage in ('zainsubani', 'customs', 'gift'):
            for rung in range(1, 9):
                self.assertIn((stage, rung), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'link:orders: topic "orders", INFO entry 4501',
            'topic:business: topic "business", INFO entry 4510',
            'choice:1: topic "business", INFO entry 4511',
            'link:thoughtful gift: topic "thoughtful gift", INFO entry 4512',
            'topic:business: topic "business", INFO entry 4520',
            'link:thoughtful gift: topic "thoughtful gift", INFO entry 4513',
            'topic:ashlanders: topic "Ashlanders", INFO entry 4514'])

    def test_caius_not_ready_yet_fails_rung_7(self):
        # INFO 2919124893811226563: localDaysPassed still 0, no journal change, no gold
        talks = (('orders', 4500, []),) + ZAINSUBANI_TALKS[1:]
        self.assertFails(self.run_zain(talks=talks), 6, 'zainsubani', 'no Event line for 100 gold')

    def test_a_gift_not_taken_fails_rung_6(self):
        talks = ZAINSUBANI_TALKS[:7] + (('thoughtful gift', 4515, []),) + ZAINSUBANI_TALKS[8:]
        self.assertFails(self.run_zain(talks=talks), 6, 'gift', 'no Event line for the gift taken')

    def test_the_excused_gift_fails_rung_7_of_customs(self):
        # INFO 2507732579268392392 (disposition 80 or more): Journal 34 instead of 20
        talks = ZAINSUBANI_TALKS[:4] + (('thoughtful gift', 4516, a1_11(34, 'He excused the gift.')),) + \
            ZAINSUBANI_TALKS[5:]
        self.assertFails(self.run_zain(talks=talks), 7, 'customs', 'waitfor journal A1_11_ZainsubaniInformant = 20')


class LinkStepTests(unittest.TestCase):
    """AUTODIAL-TOPIC-BELOW-LIST-NOT-FOUND-74: the topic list draws only its first rows, so a topic that sorts late is
    asked by its link in the text drawn just before it. Each pair: the segment and the link step it must use."""

    LINKS = (('seg_caius_informants', 'link:orders'), ('seg_caius_vivec_report', 'link:orders'),
             ('seg_caius_zainsubani', 'link:orders'), ('seg_caius_urshilaku', 'link:orders'),
             ('seg_huleeya_cornerclub', "link:friend's_bookstore"), ('seg_huleeya_cornerclub', 'link:troublesome_fools'),
             ('seg_huleeya_cornerclub', 'link:travel_together'), ('seg_huleeya_jobasha', 'link:nerevarine_cult'),
             ('seg_addhiranirr_duvianus', 'link:census_and_excise_agent'),
             ('seg_addhiranirr_thanks', 'link:sixth_house_cult'), ('seg_zainsubani_customs', 'link:thoughtful_gift'),
             ('seg_zainsubani_notes', 'link:thoughtful_gift'), ('seg_caius_cautious', 'link:orders'),
             ('seg_caius_sixth_house', 'link:orders'), ('seg_caius_sixth_house', 'link:sixth_house_base'))

    def test_late_topics_are_asked_by_their_links(self):
        for seg, step in self.LINKS:
            texts = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            self.assertIn('dbg autodialogue guided ' + step, texts, seg)
            self.assertNotIn('dbg autodialogue guided topic:' + step[5:], texts, seg)
            # the ladder's stage asks the same step
            self.assertTrue(any(sid == step for spec in ql.QUESTS.values() for st in spec['stages']
                                for sid, _ in st.get('steps', ())), step)


URSHILAKU = 'quests/main/from_zainsubani_to_urshilaku_orders'
URSHILAKU_STEPS = 143  # tools/macro_library.py expands it to that many steps (each until's body once); 84 up to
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


class UrshilakuTests(unittest.TestCase):
    """Rung 14 as a waypoint entry (quests/main/from_zainsubani_to_urshilaku_orders)."""

    SAVED = {'map': 'ri62eedf6bdd', 'journal': dict(ZainsubaniTests.SAVED['journal'], A1_11_ZainsubaniInformant=50),
             'items': dict(ZainsubaniTests.SAVED['items'], gold_001=saved_gold(URSHILAKU), bk_a1_11_zainsubaninotes=1)}

    def run_ursh(self, **kw):
        kw.setdefault('talks', URSHILAKU_TALKS)
        return ZainsubaniRun(quest=URSHILAKU, total=URSHILAKU_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_zainsubani_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(URSHILAKU)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'zainsubani', 'from': ZAINSUBANI})
        self.assertEqual(e['header']['saves'], ['urshilaku_orders'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (URSHILAKU + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[URSHILAKU]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), URSHILAKU_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_zainsubani.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_zainsubani.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item')) and 'A2_1' not in t]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)

    def test_the_way_back_to_caius_is_played(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: out of the inn, over the map border to Navam Veran, his Travel row and the
        # ride to Balmora with the gold read before and after, then Caius's door and Caius, walked
        steps = chain_lines(ROOT / 'tests' / 'macros' / (URSHILAKU + '.awdbg'))
        texts = [x for _, x in steps]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x) or
                          x.startswith(('tp ', 'dbg tp', 'dbg travel ride 1'))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                'player->getitemcount', 'dbg autodialogue guided service:'))]
        self.assertEqual(way, [
            'dbg interact ref 40383 walk path', 'waitfor map vf0877 timeout 300',
            'dbg goto ref 8161 run path', 'player->getitemcount gold_001', 'dbg interact ref 8161 walk path',
            'dbg autodialogue guided service:travel', 'dbg travel ride balmora', 'waitfor map balmora timeout 300',
            'player->getitemcount gold_001',
            'dbg interact ref 32637 walk path', 'waitfor map bmcaius timeout 300',
            'dbg goto ref 67647 walk path', 'dbg interact ref 67647 walk path'])

    def test_the_rung_passes(self):
        v, line = judge(self.run_ursh())
        fare = stage_fare(URSHILAKU, 'striderback')
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 4 legs, 4 without a teleport; services '
                               'used: striderback (Travel to Balmora, %d gold)' % fare, '\n'.join(v.lines()))
        rows = [d for s, r, ok, d in v.report if s == 'striderback']
        gold = ledger_points(URSHILAKU)[(URSHILAKU, 'striderback')]
        self.assertTrue(rows and 'the gold %d before the ride, %d after the arrival' % (gold, gold - fare) in rows[0],
                        rows)
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('urshilaku', rung), rungs)
        self.assertIn(('urshilakukept', 9), rungs)

    def test_a_choice_left_unanswered_fails_rung_7(self):
        # the third Continue not taken: no promotion, no journal
        talks = URSHILAKU_TALKS[:3] + (('orders', 4603, []),) + URSHILAKU_TALKS[4:]
        self.assertFails(self.run_ursh(talks=talks), 6, 'urshilaku', 'no Event line for 200 gold')


RITE = 'quests/main/from_urshilaku_orders_to_bonebiter_orders'
RITE_STEPS = 448       # tools/macro_library.py expands it to that many steps (each until's body once); 148 up to
                       # v0.0.74, its one teleported leg from Balmora; 350 before Ra'Virr's two legs and his sale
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
for _ref, (_oid, _at, _behind) in CAMP_DOORS.items():
    PLACES[_ref] = ('door', _oid, CAMP_MAP, '-4,18', 'Ashlands Region', _at, _at)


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
# since slice 4: the thugs' gear of rung 10, the iron battle axe and two scrolls sold to Ra'Virr on the way (stage
# gearsale, the two traderoad legs to his door and the two portroad legs back)
RITE_PASS = ('QUEST RESULT PASS: rungs 0 to 9 held; the road 13 legs, 13 without a teleport; services used: strider '
             '(Travel to Ald-ruhn, %d gold), striderkhuul (Travel to Khuul, %d gold); purchases played: ajirabuy (1 '
             'p_restore_agility_s from Ajira for %d gold), sharnbuy (3 p_restore_agility_s from Sharn Gra-Muzgob for %d '
             'gold); sales played: %s' % (
                 stage_fare(RITE, 'strider'), stage_fare(RITE, 'striderkhuul'),
                 paid('ajira', 'p_restore_agility_s', 1, RITE), paid('sharn gra-muzgob', 'p_restore_agility_s', 3, RITE),
                 ', '.join("gearsale (%d %s to Ra'Virr for %d gold)" % (n, item, sum(each))
                           for item, n, each in stage_sales(RITE, 'gearsale'))))


class RiteTests(unittest.TestCase):
    """Rung 15 as a waypoint entry (quests/main/from_urshilaku_orders_to_bonebiter_orders): from the save
    urshilaku_orders, Zabamund's tribute (35), Sul-Matuul's initiation rite (40) and the burial caverns (42), kept over
    bonebiter_orders."""

    SAVED = {'map': 'bmcaius', 'journal': dict(UrshilakuTests.SAVED['journal'], A2_1_MeetSulMatuul=1),
             'items': dict(UrshilakuTests.SAVED['items'], bk_a1_1_packagedecoded=1, gold_001=saved_gold(RITE))}

    def run_rite(self, **kw):
        kw.setdefault('talks', RITE_TALKS)
        return CampRun(quest=RITE, total=RITE_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_urshilaku_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(RITE)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'urshilaku_orders', 'from': URSHILAKU})
        self.assertEqual(e['header']['saves'], ['bonebiter_orders'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (RITE + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[RITE]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), RITE_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_urshilaku.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_urshilaku_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item')) and 'gold_001' not in t]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # the tribute's gold is checked before Zabamund is asked, and the fourth Choice row is the tribute
        texts = [t for _, t in steps]
        tribute = ledger_points(RITE)[(RITE, 'tribute')]   # the purse the ledger carries there, the 200 in it
        self.assertGreaterEqual(tribute, 200)
        self.assertLess(texts.index('assert item gold_001 >= %d' % tribute),
                        texts.index('dbg autodialogue guided topic:nerevarine_prophecies'))
        self.assertIn('dbg autodialogue guided choice:4', texts)

    def test_the_way_to_the_camp_is_played(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: Balmora's silt strider to Ald-ruhn, Navam Veran's to Khuul (each with the
        # gold read before and after), the run east from Khuul over the map borders to Zabamund's yurt door, the door
        # and Zabamund, walked; up to v0.0.74 one teleported leg from Balmora
        steps = chain_lines(ROOT / 'tests' / 'macros' / (RITE + '.awdbg'))
        texts = [x for _, x in steps]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x) or
                          x.startswith(('tp ', 'dbg tp', 'dbg travel ride 1'))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                'player->getitemcount', 'dbg autodialogue guided service:'))]
        # since v0.0.75 the Balmora Guild of Mages on the way: Ajira's and Sharn gra-Muzgob's Restore Agility bought
        # (seg_walked_door_leg: the walk, then again in its fight branch, then the use); since slice 4 Ra'Virr's shop
        # down the street, in by his lower door 41148 and out by his own door 131950, the gear sold to him (132059)
        self.assertEqual(way[:43], [
            'dbg goto ref 57327 walk path', 'dbg goto ref 57327 walk path', 'dbg interact ref 57327 walk path',
            'waitfor map balmora timeout 300',
            'dbg goto ref 41147 walk path', 'dbg goto ref 41147 walk path', 'dbg interact ref 41147 walk path',
            'waitfor map bmmages timeout 300',
            'dbg interact ref 67618 walk path', 'dbg interact ref 67617 walk path',
            'dbg goto ref 41910 walk path', 'dbg goto ref 41910 walk path', 'dbg interact ref 41910 walk path',
            'waitfor map balmora timeout 300',
            'dbg goto ref 41148 walk path', 'dbg goto ref 41148 walk path', 'dbg interact ref 41148 walk path',
            'waitfor map bmravirr timeout 300',
            'dbg interact ref 132059 walk path',
            'dbg goto ref 131950 walk path', 'dbg goto ref 131950 walk path', 'dbg interact ref 131950 walk path',
            'waitfor map balmora timeout 300',
            'dbg goto ref 270749 walk path', 'player->getitemcount gold_001', 'dbg interact ref 270749 walk path',
            'dbg autodialogue guided service:travel', 'dbg travel ride ald-ruhn', 'waitfor map vf0801 timeout 300',
            'player->getitemcount gold_001',
            'dbg goto ref 8161 walk path', 'player->getitemcount gold_001', 'dbg interact ref 8161 walk path',
            'dbg autodialogue guided service:travel', 'dbg travel ride khuul', 'waitfor map vf0267 timeout 300',
            'player->getitemcount gold_001',
            'dbg goto ref 124319 run path', 'dbg interact ref 124319 walk path', 'waitfor map ri46df5625c0 timeout 300',
            'dbg goto ref %d walk path' % ZABAMUND_REF, 'dbg interact ref %d walk path' % ZABAMUND_REF,
            'dbg interact ref 130229 walk path'])

    def test_the_rides_and_the_run_show_in_the_verdict(self):
        lines = self.run_rite()
        v, line = judge(lines)
        rides = {s: d for s, r, ok, d in v.report if s in ('strider', 'striderkhuul')}
        # the four Restore Agility potions bought before the first ride (since v0.0.75), at the asked prices, and
        # Ra'Virr's gold for the gear sold after them (slice 4)
        gold = self.SAVED['items']['gold_001'] - paid('ajira', 'p_restore_agility_s', 1, RITE) - paid(
            'sharn gra-muzgob', 'p_restore_agility_s', 3, RITE) + sum(
            sum(each) for _, _, each in stage_sales(RITE, 'gearsale'))
        self.assertEqual(gold, ledger_points(RITE)[(RITE, 'strider')])
        one, two = stage_fare(RITE, 'strider'), stage_fare(RITE, 'striderkhuul')
        self.assertIn('the gold %d before the ride, %d after the arrival' % (gold, gold - one), rides['strider'])
        self.assertIn('the gold %d before the ride, %d after the arrival' % (gold - one, gold - one - two),
                      rides['striderkhuul'])
        self.assertTrue(any(x.startswith('goto: map border: vf0267 to vf0747 by the engine\'s handoff') for x in lines))

    def test_the_gear_is_sold_to_ravirr_each_sale_on_its_done_line(self):
        # slice 4: down the street from the Guild of Mages in by Ra'Virr's lower door (41148, walked), his Barter page,
        # each thing sold on its own dbg barter sell and done line, the cheapest first, the purse the ledger carries
        # read after it, out by his own door (131950, walked) to the strider
        texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (RITE + '.awdbg'))]
        sells = [i for i, t in enumerate(texts) if t.startswith('dbg barter sell ')]
        wares = ql_stage(RITE, 'gearsale')['wares']
        self.assertEqual([shlex.split(texts[i])[3:] for i in sells], [[item, str(n)] for item, n in wares])
        for i, (item, n) in zip(sells, wares):
            self.assertEqual(texts[i + 1], 'waitfor line "barter: sell: done: %d %s " timeout 30' % (n, item))
        each = [sum(e) / n for _, n, e in stage_sales(RITE, 'gearsale')]
        self.assertEqual(each, sorted(each))
        self.assertLess(texts.index('dbg interact ref 41148 walk path'), texts.index('dbg interact ref 132059 walk path'))
        self.assertLess(sells[-1], texts.index('dbg interact ref 131950 walk path'))
        self.assertEqual(texts[sells[-1] + 2],
                         'waitfor item gold_001 >= %d timeout 10' % ledger_points(RITE)[(RITE, 'gearsale')])
        v, line = judge(self.run_rite())
        row = [d for s, r, ok, d in v.report if s == 'gearsale' and ok]
        gold = ledger_points(RITE)[(RITE, 'sharnbuy')] - paid('sharn gra-muzgob', 'p_restore_agility_s', 3, RITE)
        sale = sum(sum(e) for _, _, e in stage_sales(RITE, 'gearsale'))
        self.assertTrue(row and 'barter: sell: done: 1 common_shoes_02 ("Common Shoes") to Ra\'Virr (reference 132059) '
                                'for 1 gold (each 1), gold %d -> %d' % (gold, gold + 1) in row[0], row)
        last = sum(stage_sales(RITE, 'gearsale')[-1][2])     # the two scrolls, sold last
        self.assertIn('gold %d -> %d' % (gold + sale - last, gold + sale), row[0])
        self.assertIn("the merchant's gold %d -> %d" % (MERCHANT_GOLD["ra'virr"] - sale + last,
                                                        MERCHANT_GOLD["ra'virr"] - sale), row[0])
        legs = [d for s, r, ok, d in v.report if s in ('traderoad', 'portroad') and ok]
        self.assertEqual(legs, ['2 legs: 2 waypoint-assisted'] * 2)

    def test_a_thing_not_carried_fails_the_sale(self):
        # the axe of rung 2 not in the save: the page refuses its sale, the stage fails on its wait
        poor = dict(self.SAVED, items=dict(self.SAVED['items'], **{'iron battle axe': 0}))
        lines = CampRun(quest=RITE, total=RITE_STEPS, saved=poor, talks=RITE_TALKS).log()
        self.assertTrue([t for t in lines if t.startswith('barter: sell: REFUSED: not carried: 1 iron battle axe ')])
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage gearsale, outside the ladder): step failed: waitfor '
                                        'line "barter: sell: done: 1 iron battle axe " timeout 30'), line)

    def test_a_run_east_that_stops_short_fails_the_road_by_its_leg(self):
        # the ridge between Khuul and the camp not climbed: four tries, then the run stops there and names the leg
        short = ['goto: start: door ex_ashl_door_02, reference 124319, base, Exterior cell -4,18 at global -27740 149349 '
                 '796; by run over the path grid',
                 'goto: done: failed: blocked: in the way: the map (a wall or a fixed shape); at map vf0574, Exterior, '
                 'cell -6,17 (Ashlands Region), local 1500 3000 2400, global -47652 142264 2400, facing E; '
                 'waypoint-assisted; route straight']
        lines = self.run_rite(change={('dbg goto ref 124319 run path', k): {'out': short, 'game': {'map': 'vf0574'}}
                                      for k in range(1, 5)})
        self.assertFails(lines, 2, 'zabamund', 'leg 1 of 3: step failed: end (until line "goto: done: reached" tries '
                         '4: not true after 4 tries', 'failed: blocked')
        self.assertTrue(lines[-1].startswith('dbgscript ') and ' done: failed ' in lines[-1], lines[-1])

    def test_the_rung_passes(self):
        v, line = judge(self.run_rite())
        self.assertEqual(line, RITE_PASS, '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage in ('tribute', 'rite'):
            for rung in range(1, 9):
                self.assertIn((stage, rung), rungs)
        for rung in range(3, 9):
            self.assertIn(('caverns', rung), rungs)
        self.assertIn(('ritekept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'topic:nerevarine prophecies: topic "Nerevarine prophecies", INFO entry 4701',
            'choice:4: topic "Nerevarine prophecies", INFO entry 4702',
            'link:nerevarine prophecies: topic "Nerevarine prophecies", INFO entry 4710',
            'link:initiation rite: topic "initiation rite", INFO entry 4711',
            'link:urshilaku burial caverns: topic "Urshilaku burial caverns", INFO entry 4712'])

    def test_the_camp_walked_by_its_yurt_doors(self):
        steps = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (RITE + '.awdbg'))]
        legs = [re.match(r'^echo ladder ashkhan: leg (\d) of 3', t) for t in steps]
        self.assertEqual([int(m.group(1)) for m in legs if m], [1, 2, 3])
        for text in ('dbg interact ref 130229 walk path', 'dbg goto ref 124311 walk path',
                     'dbg interact ref 124311 walk path', 'dbg goto ref %d walk path' % SUL_MATUUL_REF,
                     'until map %s tries 4' % CAMP_MAP, 'waitfor map %s timeout 300' % CAMP_MAP):
            self.assertIn(text, steps)
        self.assertNotIn('dbg goto ref %d auto path' % SUL_MATUUL_REF, steps)

    def test_a_yurt_door_the_walk_does_not_reach_fails_the_road(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_rite(flown=(124311,)), 2, 'ashkhan',
                         'interact: done: failed: not reached: reference 124311')

    def test_the_tribute_refused_for_want_of_gold_fails_rung_6(self):
        # INFO 2691598611640011840 (less than 200 gold): no gold taken, no journal change
        talks = RITE_TALKS[:1] + (('Nerevarine prophecies', 4703, []),) + RITE_TALKS[2:]
        self.assertFails(self.run_rite(talks=talks), 6, 'tribute', 'no Event line for the tribute taken')

    def test_the_rite_not_given_fails_rung_7(self):
        # Sul-Matuul's answer to a stranger (INFO 2240222414862428342: Goodbye, no index)
        talks = RITE_TALKS[:4] + (('initiation rite', 4713, []),) + RITE_TALKS[5:]
        self.assertFails(self.run_rite(talks=talks), 7, 'rite', 'waitfor journal A2_1_MeetSulMatuul = 40')

    def test_the_rite_not_read_active_after_the_load_fails_rung_9(self):
        lines = self.run_rite(change={('dbg quest A2_1_MeetSulMatuul', 1): {'out': [
            'Meet Sul-Matuul (A2_1_MeetSulMatuul): stage 1 now, active; 16 stages']}})
        self.assertFails(lines, 9, 'ritekept', 'waitfor line "stage 42 now, active"')


BOW = 'quests/main/from_bonebiter_orders_to_bonebiter'
BOW_STEPS = 287        # tools/macro_library.py expands it to that many steps (each until's and if's body once); 109 up
                       # to v0.0.74, its one teleported leg into Juno Burial; 240 with the kit given
WRAITH_REF = 372238
PLACES[WRAITH_REF] = ('creature', 'wraith_sul_senipul', 'ri784f882d6d', None, None, '4351 7189 12492', None)
ROOMS['ri784f882d6d'] = 'Urshilaku, Juno Burial'


class BowRun(CampRun):
    """MadeRun from the Ashkhan's yurt into Juno Burial: the kit, the road, the wraith fought (FOUGHT: it is engaged by
    dbg fightallhostiles; DIES: read dead after it), its body searched (LOOTS: the bow taken)."""

    def __init__(self, fought=True, dies=True, loots=True, **kw):
        super().__init__(**kw)
        self.fought, self.dies, self.loots, self.dead = fought, dies, loots, False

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
            return enemy + ['dbg fightallhostiles: OK: all enemies down after 64.0 s: 1 enemy, 1 killed, 0 failed: '
                            '41 swings, 30 hits, 11 misses, 204 health dealt, 96 taken, 2 blocked, 2 heals; once']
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


class BowTests(unittest.TestCase):
    """Rung 16 as a waypoint entry (quests/main/from_bonebiter_orders_to_bonebiter): from the save bonebiter_orders,
    the kit (declared), the road into Juno Burial, the wraith of Sul-Senipul fought and its body searched for the
    Bonebiter Bow, kept over bonebiter."""

    SAVED = {'map': 'ridb50846d67', 'journal': dict(RiteTests.SAVED['journal'], A2_1_MeetSulMatuul=42),
             'items': dict(RiteTests.SAVED['items'], gold_001=saved_gold(BOW), p_restore_agility_s=4,
                           **dict({item: 0 for item, _, _ in stage_sales(RITE, 'gearsale')},
                                  **{'silver war axe': 1}))}   # rung 7's axe, rung 15's potions, its sale

    def run_bow(self, **kw):
        kw.setdefault('talks', ((None, -1, []),))
        return BowRun(quest=BOW, total=BOW_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_rite_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(BOW)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'bonebiter_orders', 'from': RITE})
        self.assertEqual(e['header']['saves'], ['bonebiter'])
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])   # the potions drunk by the window since v0.0.75
        self.assertNotIn('teleport', e['header']['shortcuts'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (BOW + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[BOW]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), BOW_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_rite.awdbg')
                if t.startswith(('assert map', 'assert journal A2_1', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_bonebiter_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item')) and 'bonebiter_bow' not in t]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # the axe the wraith does not resist (rung 7's, carried) is readied before the road, never equipped by the
        # console, and the bow is waited for after the search
        texts = [t for _, t in steps]
        self.assertFalse([x for x in texts if '->equip' in x or x.startswith(('dbg consume', 'aw_inventory equip'))])
        self.assertLess(texts.index('dbg ready weapon'), texts.index('dbg goto ref 372238 walk path'))
        self.assertEqual(texts[texts.index('dbg ready weapon') + 1], 'waitfor line "(silver war axe)" timeout 30')
        self.assertLess(texts.index('dbg npcloot 372238 bonebiter_bow_unique'),
                        texts.index('waitfor item bonebiter_bow_unique = 1 timeout 10'))

    def test_the_agility_the_bow_takes_is_restored_before_the_waypoint_save(self):
        # the v0.0.75-dev2 runs (2026-12-18): the wraith cast the bow's Damage Agility 20 (ENCH bonebiter_en) twice,
        # nothing restored it, and the character's Agility read 0 five rungs later, knocked down by half the blows
        texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (BOW + '.awdbg'))]
        drinks = [i for i, t in enumerate(texts) if t == 'dbg inventory use p_restore_agility_s']
        self.assertEqual(len(drinks), 4)   # the four bought in rung 15, 40 points for the two 20-point casts
        for i in drinks:
            self.assertEqual(texts[i + 1], 'waitfor line \"inventory: use: done: 1 p_restore_agility_s \" timeout 10')
        self.assertFalse([x for x in texts if '->additem' in x])
        self.assertLess(texts.index('assert item p_restore_agility_s >= 4'), drinks[0])
        self.assertLess(texts.index('waitfor dead "wraith_sul_senipul" timeout 30'), drinks[0])
        self.assertLess(drinks[-1], texts.index('aw_quicksave'))
        agility = [i for i, t in enumerate(texts) if t == 'player->GetAgility']
        self.assertEqual(len(agility), 2)
        self.assertTrue(agility[0] < drinks[0] and drinks[-1] < agility[1], (agility, drinks))

    def test_a_potion_the_window_refuses_fails_the_restore(self):
        lines = self.run_bow(change={('dbg inventory use p_restore_agility_s', 3): {'out': [
            'inventory: use: REFUSED: the window refused: p_restore_agility_s: \"You cannot drink that now\"; the inventory window closed']}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage restorekit, outside the ladder): step failed: waitfor '
                                        'line "inventory: use: done: 1 p_restore_agility_s "'), line)

    def test_the_healing_is_bought_from_nibani_maesa(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): out of the Ashkhan's yurt into the Wise Woman's, all the
        # Restore Health she has bought on her Barter page, then the Juno road from her yurt's door
        texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (BOW + '.awdbg'))]
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg barter buy '))][:6]
        self.assertEqual(way, ['dbg interact ref 130270 walk path', 'dbg interact ref 129902 walk path',
                               'dbg interact ref 130071 walk path', 'dbg barter buy p_restore_health_c 3',
                               'dbg barter buy p_restore_health_s 1', 'dbg interact ref 130027 walk path'])
        v, line = judge(self.run_bow())
        row = [d for s, r, ok, d in v.report if s == 'bowkit' and ok]
        cheap, standard = (paid('nibani maesa', 'p_restore_health_c', 3, BOW),
                           paid('nibani maesa', 'p_restore_health_s', 1, BOW))
        gold = self.SAVED['items']['gold_001'] - cheap
        self.assertTrue(row and 'barter: buy: done: 3 p_restore_health_c ("Cheap Restore Health") from Nibani Maesa '
                                '(reference 130071) for %d gold' % cheap in row[0]
                        and 'gold %d -> %d' % (gold, gold - standard) in row[0], row)

    def test_a_save_without_the_silver_axe_fails_the_kit(self):
        bare = dict(self.SAVED, items=dict(self.SAVED['items'], **{'silver war axe': 0}))
        v, line = judge(BowRun(quest=BOW, total=BOW_STEPS, saved=bare, talks=((None, -1, []),)).log())
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage bowkit, outside the ladder): step failed: assert item '
                                        '"silver war axe" >= 1'), line)

    def test_the_rung_passes_with_the_kit_named_and_the_fight_played(self):
        v, line = judge(self.run_bow())
        self.assertEqual(line, held_by(BOW_HELD, 'the road 9 legs, 9 without a teleport; fights played: wraith (1 of 1 '
                               'foes fought); purchases played: bowkit (3 p_restore_health_c from Nibani Maesa for %d '
                               'gold), bowkit (1 p_restore_health_s from Nibani Maesa for %d gold); items used played: '
                               'restorekit (use 4 p_restore_agility_s)' % (
                                   paid('nibani maesa', 'p_restore_health_c', 3, BOW),
                                   paid('nibani maesa', 'p_restore_health_s', 1, BOW))),
                         '\n'.join(v.lines()))
        fight = [d for s, r, ok, d in v.report if s == 'wraith' and ok]
        self.assertTrue(fight and 'the Bonebiter Bow taken' in fight[0], fight)
        self.assertIn(('bowkept', 9), {(s, r) for s, r, ok, _ in v.report if ok})

    def test_the_way_into_juno_burial_is_walked(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: out of the camp, a run over the map borders to the caverns' door, and
        # through Astral, Karma and Laterus Burial door by door to the wraith; up to v0.0.74 one teleported leg
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (BOW + '.awdbg'))]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x)], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map '))]
        self.assertEqual([x for x in way if not x.startswith('dbg goto ref') or 'run path' in x or '372238' in x], [
            'dbg interact ref 130270 walk path', 'waitfor map vf0747 timeout 300',
            'dbg interact ref 129902 walk path', 'waitfor map rieaf921f000 timeout 300',
            'dbg interact ref 130071 walk path',   # Nibani Maesa's Barter page, since v0.0.75
            'dbg interact ref 130027 walk path', 'waitfor map vf0747 timeout 300',
            'dbg goto ref 78500 run path', 'dbg interact ref 78500 walk path', 'waitfor map ri387da53679 timeout 300',
            'dbg interact ref 371495 walk path', 'waitfor map ria024431682 timeout 300',
            'dbg interact ref 372616 walk path', 'waitfor map ri5e46caef95 timeout 300',
            'dbg interact ref 470537 walk path', 'waitfor map ri784f882d6d timeout 300',
            'dbg goto ref 372238 walk path'])
        lines = self.run_bow()
        self.assertTrue(any(x.startswith('goto: map border: vf0747 to vf0814 by the engine\'s handoff') for x in lines))

    def test_the_wraith_not_fought_fails_the_fight(self):
        v, line = judge(self.run_bow(fought=False))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage wraith, outside the ladder): none of the 1 foes '
                                        'fought'), line)

    def test_the_body_not_searched_fails_the_fight(self):
        v, line = judge(self.run_bow(loots=False))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage wraith, outside the ladder): step failed: waitfor '
                                        'line "dbg npcloot: OK"'), line)

    def test_a_search_without_the_bow_fails_the_fight(self):
        # the window opened and searched, but no bow came out of it: the line the stage names is missing
        lines = self.run_bow(change={('dbg npcloot 372238 bonebiter_bow_unique', 1): {'out': [
            'dbg npcloot: OK: Wraith of Sul-Senipul (reference 372238) looted after 6.2 s: 0 swings, 0 hits, 0 misses, '
            '0 health dealt, 0 taken, 0 blocked, 0 heals; looted 1 item (1 kind); normal play',
            'dbg npcloot: at map ri784f882d6d, Interior, cell "Urshilaku, Juno Burial", local 1117 1791 3126, global '
            'not known here, facing W 282 P:37; Wraith of Sul-Senipul at 1087 1797 3109'],
            'game': {'items': {'bonebiter_bow_unique': 1}}}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage wraith, outside the ladder): after the fight, no '
                                        'line for the Bonebiter Bow taken'), line)


NIBANI = 'quests/main/from_bonebiter_to_nibani_test'
NIBANI_STEPS = 362     # tools/macro_library.py expands it to that many steps (each until's body once); 216 up to
                       # v0.0.74, its one teleported leg from Juno Burial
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


class NibaniTests(unittest.TestCase):
    """Rung 17 as a waypoint entry (quests/main/from_bonebiter_to_nibani_test): from the save bonebiter, the bow shown
    to Sul-Matuul (45, Clanfriend), Nibani Maesa's prophecies (51 to 56) and test (60), kept over nibani_test."""

    SAVED = {'map': 'ri784f882d6d', 'journal': dict(BowTests.SAVED['journal']),
             'items': dict(BowTests.SAVED['items'], gold_001=saved_gold(NIBANI), bonebiter_bow_unique=1)}

    def run_nibani(self, **kw):
        kw.setdefault('talks', NIBANI_TALKS)
        return CampRun(quest=NIBANI, total=NIBANI_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_bow_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(NIBANI)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'bonebiter', 'from': BOW})
        self.assertEqual(e['header']['saves'], ['nibani_test'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (NIBANI + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[NIBANI]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), NIBANI_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_bonebiter.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_bonebiter.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # the parts of the prophecies (51 to 56) are asked before the test (60): a lower index after it is another
        # question (JOURNAL-LOWER-INDEX-ENTRY-64)
        texts = [t for _, t in steps]
        test = texts.index('dbg autodialogue guided topic:pass_the_test')
        for n in (51, 52, 53, 54, 55, 56):
            self.assertLess(texts.index('waitfor journal A2_1_MeetSulMatuul = %d timeout 10' % n), test)

    def test_the_rung_passes(self):
        v, line = judge(self.run_nibani())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 10 legs, 10 without a teleport',
                         '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage in ('clanfriend', 'aspect'):
            for rung in range(1, 9):
                self.assertIn((stage, rung), rungs)
        for stage in ('moonstar', 'sleepers', 'stranger', 'visions', 'lost', 'test'):
            for rung in range(3, 9):
                self.assertIn((stage, rung), rungs)
        self.assertIn(('nibanikept', 9), rungs)

    def test_the_way_back_to_sul_matuul_is_walked(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: down through Laterus and Karma Burial, up through Astral Burial and out, a
        # run over the map borders to the camp and in by the Ashkhan's yurt's door; up to v0.0.74 one teleported leg
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (NIBANI + '.awdbg'))]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x)], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map '))]
        way = [x for x in way if not x.startswith('dbg goto ref') or 'run path' in x or '146607' in x]
        self.assertEqual(way[:12], [
            'dbg interact ref 372475 walk path', 'waitfor map ri5e46caef95 timeout 300',
            'dbg interact ref 470714 walk path', 'waitfor map ria024431682 timeout 300',
            'dbg interact ref 372595 walk path', 'waitfor map ri387da53679 timeout 300',
            'dbg interact ref 371506 walk path', 'waitfor map vf0814 timeout 300',
            'dbg goto ref 124311 run path', 'dbg interact ref 124311 walk path', 'waitfor map ridb50846d67 timeout 300',
            'dbg goto ref %d walk path' % SUL_MATUUL_REF])

    def test_the_camp_walked_by_its_yurt_doors(self):
        steps = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (NIBANI + '.awdbg'))]
        legs = [re.match(r'^echo ladder wisewoman: leg (\d) of 3', t) for t in steps]
        self.assertEqual([int(m.group(1)) for m in legs if m], [1, 2, 3])
        for text in ('dbg interact ref 130270 walk path', 'dbg goto ref 129902 walk path',
                     'dbg interact ref 129902 walk path', 'dbg goto ref %d walk path' % NIBANI_REF,
                     'until map %s tries 4' % CAMP_MAP, 'waitfor map %s timeout 300' % CAMP_MAP):
            self.assertIn(text, steps)
        self.assertNotIn('dbg goto ref %d auto path' % NIBANI_REF, steps)
        # the yurt's door out ends by its scene, never by its arrival line: an until's end reads a line over its body's
        # last two steps only (aw_exec.c line_seen; on v0.0.75-dev2 2026-12-18 the arrival line three steps back never
        # ended the loop)
        self.assertNotIn('until line "Exterior, cell -4,18 (" tries 4', steps)

    def test_the_camp_exit_spelled_otherwise_fails_its_leg(self):
        # the camp read under another map name: the leg's loop on the scene runs out its tries, naming both maps
        self.assertFails(self.run_nibani(camp='rcm4p18'), 2, 'wisewoman',
                         'until map %s tries 4: not true after 4 tries: map rcm4p18' % CAMP_MAP)

    def test_a_loop_on_the_arrival_line_never_ends_as_on_dev2(self):
        # the engine's rule in the model: the leg of v0.0.75-dev2 2026-12-18 (rung 17) as it was written, its until on
        # the door's arrival line, fails after four uses although each use printed the line
        old = [(1, 'until line "Exterior, cell -4,18 (" tries 4'), (2, 'dbg interact ref 130270 auto path'),
               (3, 'waitfor line "interact: done" timeout 600'), (4, 'sleep 1'), (5, 'waitfor loaded timeout 300'),
               (6, 'end')]
        run = CampRun(quest=NIBANI, total=NIBANI_STEPS, saved=self.SAVED, talks=NIBANI_TALKS)
        run.game['map'] = 'ridb50846d67'
        tree, _ = blocks(old)
        with self.assertRaises(Stop):
            run.play(tree)
        uses = [x for x in run.lines if x.startswith('interact: done: door used: ')]
        self.assertEqual(len(uses), 4)
        self.assertTrue(all('Exterior, cell -4,18 (' in x for x in uses))
        self.assertIn('until line "Exterior, cell -4,18 (" tries 4: not true after 4 tries', run.lines[-1])

    def test_a_yurt_door_the_walk_does_not_reach_fails_the_road(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_nibani(flown=(129902,)), 2, 'wisewoman',
                         'interact: done: failed: not reached: reference 129902')

    def test_the_bow_not_carried_fails_rung_6_of_the_rite(self):
        # INFO 9722245681613512088: "Until you bring me the Bonebiter Bow ...", no index, no faction
        talks = (('initiation rite', 4802, []),) + NIBANI_TALKS[1:]
        self.assertFails(self.run_nibani(talks=talks), 6, 'clanfriend', 'no Event line for Clanfriend')

    def test_a_recital_cut_short_fails_rung_7(self):
        # the fifth Continue of the Seven Visions not taken: the verses go on, no index
        talks = NIBANI_TALKS[:15] + (('the Seven Visions', 4824, []),) + NIBANI_TALKS[16:]
        self.assertFails(self.run_nibani(talks=talks), 7, 'visions', 'waitfor journal A2_1_MeetSulMatuul = 55')

    def test_the_test_without_her_books_fails_rung_6(self):
        talks = NIBANI_TALKS[:17] + (('pass the test', 4827, a2_1(60, 'I may become the Nerevarine.')),) + \
            NIBANI_TALKS[18:]
        self.assertFails(self.run_nibani(talks=talks), 6, 'test', 'waitfor item bk_a2_1_sevenvisions = 1')

    def test_the_quest_not_read_finished_after_the_load_fails_rung_9(self):
        lines = self.run_nibani(change={('dbg quest A2_1_MeetSulMatuul', 1): {'out': [
            'Meet Sul-Matuul (A2_1_MeetSulMatuul): stage 60 now, active; 16 stages']}})
        self.assertFails(lines, 9, 'nibanikept', 'waitfor line "stage 60 now, finished"')


SIXTH = 'quests/main/from_nibani_test_to_sixth_house_orders'
SIXTH_STEPS = 252      # tools/macro_library.py expands it to that many steps (each until's body once); 141 up to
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
SIXTH_PASS = ('QUEST RESULT PASS: rungs 0 to 9 held; the road 5 legs, 5 without a teleport; services used: striderald'
              ' (Travel to Ald-ruhn, %d gold), striderback (Travel to Balmora, %d gold)' % (
                  stage_fare(SIXTH, 'striderald'), stage_fare(SIXTH, 'striderback')))


class SixthOrdersTests(unittest.TestCase):
    """Rung 18 as a waypoint entry (quests/main/from_nibani_test_to_sixth_house_orders): from the save nibani_test,
    Caius's orders answered cautiously (1), again (2), then ready (5), the Sixth House base (7), kept over
    sixth_house_orders."""

    SAVED = {'map': 'rieaf921f000', 'journal': dict(NibaniTests.SAVED['journal'], A2_1_MeetSulMatuul=60),
             'items': dict(NibaniTests.SAVED['items'], bk_a2_1_sevenvisions=1, bk_a2_1_thestranger=1, gold_001=saved_gold(SIXTH))}

    def run_sixth(self, **kw):
        kw.setdefault('talks', SIXTH_TALKS)
        return CampRun(quest=SIXTH, total=SIXTH_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_nibani_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(SIXTH)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'nibani_test', 'from': NIBANI})
        self.assertEqual(e['header']['saves'], ['sixth_house_orders'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (SIXTH + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[SIXTH]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), SIXTH_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_nibani.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_nibani_test.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item')) and 'A2_2' not in t]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # the cautious answers (1, then 2) come before the ready one (5): each is its own conversation, orders asked
        # by its link in the greeting
        texts = [t for _, t in steps]
        at = [texts.index('waitfor journal A2_2_6thHouse = %d timeout 10' % n) for n in (1, 2, 5, 7)]
        self.assertEqual(at, sorted(at))
        self.assertEqual(texts.count('dbg autodialogue guided link:orders'), 3)
        self.assertEqual(texts.count('dbg interact ref 67647 walk path'), 3)

    def test_the_rung_passes(self):
        v, line = judge(self.run_sixth())
        self.assertEqual(line, SIXTH_PASS,
                         '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage in ('cautious', 'freelance', 'sixthhouse'):
            for rung in range(1, 9):
                self.assertIn((stage, rung), rungs)
        for rung in range(3, 9):
            self.assertIn(('basetold', rung), rungs)
        self.assertIn(('sixthkept', 9), rungs)

    def test_the_way_back_to_caius_is_played(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: out of the wise woman's yurt, a run west to Khuul's strider, the rides to
        # Ald-ruhn and Balmora with the gold read before and after, Caius's door and Caius; up to v0.0.74 one teleport
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (SIXTH + '.awdbg'))]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x) or
                          x.startswith(('tp ', 'dbg tp', 'dbg travel ride 1'))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                'player->getitemcount'))]
        # (a walked door leg's goto comes again in its fight branch: one per leg here)
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way[:18], [
            'dbg interact ref 130027 walk path', 'waitfor map vf0747 timeout 300',
            'dbg goto ref 470783 run path', 'player->getitemcount gold_001', 'dbg interact ref 470783 walk path',
            'dbg travel ride ald-ruhn', 'waitfor map vf0801 timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref 8161 walk path', 'player->getitemcount gold_001', 'dbg interact ref 8161 walk path',
            'dbg travel ride balmora', 'waitfor map balmora timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref 32637 walk path', 'dbg interact ref 32637 walk path', 'waitfor map bmcaius timeout 300',
            'dbg goto ref 67647 walk path'])

    def test_level_six_or_more_fails_rung_6_of_the_cautious_answer(self):
        # INFO 2259272482394510942 (PcLevel 6 or more): Choice "Continue" 3 instead, no index, no gold
        talks = SIXTH_TALKS[:1] + (('orders', 4909, []),) + SIXTH_TALKS[2:]
        self.assertFails(self.run_sixth(talks=talks), 6, 'cautious', 'no Event line for 400 gold')

    def test_freelance_without_its_index_fails_rung_7(self):
        # INFO 44223006522931235 (PcLevel 6 or more): Choice "Continue" 3 instead of Journal 2
        talks = SIXTH_TALKS[:4] + (('orders', 4910, []),) + SIXTH_TALKS[5:]
        self.assertFails(self.run_sixth(talks=talks), 7, 'freelance', 'waitfor journal A2_2_6thHouse = 2')

    def test_the_quest_not_read_active_after_the_load_fails_rung_9(self):
        lines = self.run_sixth(change={('dbg quest A2_2_6thHouse', 1): {'out': [
            'Sixth House Base (A2_2_6thHouse): stage 7 now, finished; 13 stages']}})
        self.assertFails(lines, 9, 'sixthkept', 'waitfor line "stage 7 now, active"')


RAESA = 'quests/main/from_sixth_house_orders_to_raesa_report'
RAESA_STEPS = 183      # tools/macro_library.py expands it to that many steps (each until's body once); 81 up to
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
RAESA_PASS = ('QUEST RESULT PASS: rungs 0 to 9 held; the road 5 legs, 5 without a teleport; services used: strider '
              '(Travel to Ald-ruhn, %d gold)' % stage_fare(RAESA, 'strider'))


class RaesaTests(unittest.TestCase):
    """Rung 19 as a waypoint entry (quests/main/from_sixth_house_orders_to_raesa_report): from the save
    sixth_house_orders, Raesa Pullia's report (10), kept over raesa_report."""

    SAVED = {'map': 'bmcaius', 'journal': dict(SixthOrdersTests.SAVED['journal'], A2_2_6thHouse=7),
             'items': dict(SixthOrdersTests.SAVED['items'], gold_001=saved_gold(RAESA))}

    def run_raesa(self, **kw):
        kw.setdefault('talks', RAESA_TALKS)
        return ZainsubaniRun(quest=RAESA, total=RAESA_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_orders_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(RAESA)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'sixth_house_orders', 'from': SIXTH})
        self.assertEqual(e['header']['saves'], ['raesa_report'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (RAESA + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[RAESA]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), RAESA_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_sixth_house.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_sixth_house_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)

    def test_the_rung_passes(self):
        v, line = judge(self.run_raesa())
        self.assertEqual(line, RAESA_PASS,
                         '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('raesa', rung), rungs)
        self.assertIn(('raesakept', 9), rungs)

    def test_the_way_to_buckmoth_is_played(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: Caius's door, Balmora's strider to Ald-ruhn with the gold read before and
        # after, a run over the map borders to the fort's gate, the gate and Raesa Pullia; up to v0.0.74 one teleport
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (RAESA + '.awdbg'))]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x) or
                          x.startswith(('tp ', 'dbg tp', 'dbg travel ride 1'))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                'player->getitemcount'))]
        # (a walked door leg's goto comes again in its fight branch: one per leg here)
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'dbg goto ref 57327 walk path', 'dbg interact ref 57327 walk path', 'waitfor map balmora timeout 300',
            'dbg goto ref 270749 walk path', 'player->getitemcount gold_001', 'dbg interact ref 270749 walk path',
            'dbg travel ride ald-ruhn', 'waitfor map vf0801 timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref 86260 run path', 'dbg goto ref 86260 walk path', 'dbg interact ref 86260 walk path',
            'waitfor map rib1fd0c30b5 timeout 300', 'dbg goto ref %d walk path' % RAESA_REF,
            'dbg interact ref %d walk path' % RAESA_REF])

    def test_the_continue_not_taken_fails_rung_7(self):
        # INFO 14693212602900226839 alone: the trooper's story, its Continue not taken, no index
        talks = RAESA_TALKS[:1] + (('Sixth House base', 5001, []),) + RAESA_TALKS[2:]
        self.assertFails(self.run_raesa(talks=talks), 7, 'raesa', 'waitfor journal A2_2_6thHouse = 10')


MOUTH = 'quests/main/from_raesa_report_to_ilunibi_mouth'
MOUTH_STEPS = 361      # tools/macro_library.py expands it to that many steps (each until's body once); 105 up to
                       # v0.0.74, its two teleported legs; 257 without the Ald-ruhn Temple's healers; 363 with her two
                       # Exclusive bought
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
MOUTH_PASS = ('QUEST RESULT PASS: rungs 0 to 9 held; the road 11 legs, 11 without a teleport; services used: '
              'striderkhuul (Travel to Khuul, %d gold), ship (Travel to Gnaar Mok, %d gold); purchases played: %s' % (
                  stage_fare(MOUTH, 'striderkhuul'), stage_fare(MOUTH, 'ship'), ', '.join(
                      '%s (%d %s from %s for %d gold)' % (sid, n, item, who, sum(each))
                      for sid, who in (('healbuy', 'Folvys Andalor'), ('priestbuy', 'Lloros Sarano'))
                      for item, n, each in stage_trades(MOUTH, sid))))


class MouthTests(unittest.TestCase):
    """Rung 20 as a waypoint entry (quests/main/from_raesa_report_to_ilunibi_mouth): from the save raesa_report, the
    scout of Gnaar Mok asked about Ilunibi (the journal holds at 10), the cave's door used, kept over ilunibi_mouth."""

    SAVED = {'map': 'rib1fd0c30b5', 'journal': dict(RaesaTests.SAVED['journal'], A2_2_6thHouse=10),
             'items': dict(RaesaTests.SAVED['items'], gold_001=saved_gold(MOUTH))}

    def run_mouth(self, **kw):
        kw.setdefault('talks', MOUTH_TALKS)
        return MouthRun(quest=MOUTH, total=MOUTH_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_raesa_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(MOUTH)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'raesa_report', 'from': RAESA})
        self.assertEqual(e['header']['saves'], ['ilunibi_mouth'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (MOUTH + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[MOUTH]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), MOUTH_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_raesa.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_raesa_report.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # the door is used as the player uses it, a straight walk from where the run leaves the player (no path)
        self.assertIn('dbg interact ref %d walk' % ILUNIBI_DOOR, [t for _, t in steps])

    def test_the_rung_passes(self):
        v, line = judge(self.run_mouth())
        self.assertEqual(line, MOUTH_PASS, '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 8):
            self.assertIn(('scout', rung), rungs)
        self.assertNotIn(('scout', 8), rungs)
        self.assertIn(('mouthkept', 9), rungs)

    def test_the_way_to_ilunibi_is_played(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: out of the fort, a run to Ald-ruhn's strider and the ride to Khuul, a run
        # to Khuul's dock and the ship to Gnaar Mok (each with the gold read before and after), the shack's door and
        # Balan, then out, a run over the shallows to the cave's door and the door used; up to v0.0.74 two teleports
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (MOUTH + '.awdbg'))]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x) or
                          x.startswith(('tp ', 'dbg tp', 'dbg travel ride 1'))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                'player->getitemcount'))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'dbg goto ref 352883 walk path', 'dbg interact ref 352883 walk path', 'waitfor map vf0876 timeout 300',
            # the Ald-ruhn Temple's healers, since v0.0.75: the Restore Health for the caves of Ilunibi bought
            'dbg goto ref 182778 run path', 'dbg goto ref 182778 walk path', 'dbg interact ref 182778 walk path',
            'waitfor map ri0459bdc228 timeout 300', 'dbg interact ref 259847 walk path', 'dbg interact ref 259849 walk path',
            'dbg goto ref 260016 walk path', 'dbg interact ref 260016 walk path', 'waitfor map vf0877 timeout 300',
            'dbg goto ref 8161 run path', 'player->getitemcount gold_001', 'dbg interact ref 8161 walk path',
            'dbg travel ride khuul', 'waitfor map vf0267 timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref 470782 run path', 'player->getitemcount gold_001', 'dbg interact ref 470782 walk path',
            'dbg travel ride gnaar mok', 'waitfor map vf0322 timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref 67931 walk path', 'dbg interact ref 67931 walk path', 'waitfor map ri1a7d76a4ea timeout 300',
            'dbg goto ref %d walk path' % BALAN_REF, 'dbg interact ref %d walk path' % BALAN_REF,
            'dbg goto ref 231834 walk path', 'dbg interact ref 231834 walk path', 'waitfor map vf0322 timeout 300',
            'dbg goto ref %d run path' % ILUNIBI_DOOR, 'dbg interact ref %d walk' % ILUNIBI_DOOR,
            'waitfor map rie27652d0e2 timeout 300'])

    def test_an_answer_that_moves_the_journal_fails_rung_7(self):
        talks = (('Ilunibi', 20013219441605812658, a2_2(20, 'A scout told me of the cave.')),) + MOUTH_TALKS[1:]
        self.assertFails(self.run_mouth(talks=talks), 7, 'scout', 'assert journal A2_2_6thHouse = 10')

    def test_the_refusal_answer_fails_rung_5(self):
        talks = (('Info Refusal', 4010, []),) + MOUTH_TALKS[1:]
        self.assertFails(self.run_mouth(talks=talks), 5, 'scout', 'Info Refusal')

    def test_a_door_that_never_opens_fails_the_road(self):
        self.assertFails(self.run_mouth(shut=True), 2, 'ilunibi', 'leg 3 of 3')


CAVES = 'quests/main/from_ilunibi_mouth_to_souls_rattle'
CAVES_STEPS = 131      # tools/macro_library.py expands it to that many steps (each until's and if's body once);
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
    line names the placed reference, a levelled point's own: engine/aga/src/aw_actors.c)."""

    FOES = [(409988, 'Ash Slave'), (409992, 'Corprus Stalker'), (409981, 'Scamp'), (380360, 'Dreamer')]

    def __init__(self, attacked=(), flown=(), shut_at=(), foes=None, **kw):
        super().__init__(**kw)
        self.attacked, self.flown, self.shut_at = set(attacked), set(flown), set(shut_at)
        self.foes = list(self.FOES if foes is None else foes)
        self.walking = None

    def command(self, text, n):
        g = self.game
        m = re.match(r'^dbg goto ref (\d+) walk path$', text)
        if m and int(m.group(1)) in self.attacked:   # aw_interact.c: the start line, the walk going on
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


class CavesTests(unittest.TestCase):
    """Rung 21 as a waypoint entry (quests/main/from_ilunibi_mouth_to_souls_rattle): from the save ilunibi_mouth, the
    caves of Ilunibi walked down through three load doors to Soul's Rattle, their own sleepers and creatures fought on
    the way (A2_2_6thHouse holds at 10), kept over souls_rattle."""

    SAVED = {'map': 'rie27652d0e2', 'journal': dict(MouthTests.SAVED['journal']),
             'items': dict(MouthTests.SAVED['items'], gold_001=saved_gold(CAVES))}
    ATTACKED = (380133, 380366)    # walks attacked on the way
    HOSTILE = (379836,)            # someone fights the player at the door, on the use's first try

    def run_caves(self, **kw):
        kw.setdefault('attacked', self.ATTACKED)
        kw.setdefault('hostile', self.HOSTILE)
        return CavesRun(quest=CAVES, total=CAVES_STEPS, saved=self.SAVED, talks=((None, -1, []),), **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_mouth_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(CAVES)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'ilunibi_mouth', 'from': MOUTH})
        self.assertEqual(e['header']['saves'], ['souls_rattle'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (CAVES + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[CAVES]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), CAVES_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_ilunibi_mouth.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_ilunibi_mouth.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        texts = [t for _, t in steps]
        legs = [int(re.search(r'leg (\d+) of 3', t).group(1)) for t in texts if t.startswith('echo ladder caves:')]
        self.assertEqual(legs, [1, 2, 3])
        # each leg walks on foot and fights back while it goes (stopped, the attackers fought, walked on), then uses
        # its door; the walk is never the auto way (which teleports where it cannot go on)
        for ref, (room, at, behind) in CAVE_DOORS.items():
            at = [i for i, t in enumerate(texts) if t == 'dbg goto ref %d walk path' % ref]
            self.assertEqual(len(at), 2, ref)
            self.assertEqual(texts[at[0] + 1:at[1] + 1],
                             ['until line ": nothing runs" tries 99', 'sleep 3', 'if hostile', 'dbg goto stop',
                              'dbg fightallhostiles once', 'waitfor line "killed, " timeout 300',
                              'dbg goto ref %d walk path' % ref])
            self.assertIn('until map %s tries 4' % behind, texts[at[1]:])
            self.assertNotIn('dbg goto ref %d auto path' % ref, texts)
        # the save is made with no one fighting the player
        kept_at = texts.index([t for t in texts if t.startswith('echo ladder rattlekept:')][0])
        self.assertLess(texts.index('if hostile', kept_at), texts.index('aw_quicksave'))

    def test_the_rung_passes_with_the_caves_walked_and_fought(self):
        v, line = judge(self.run_caves())
        # since v0.0.75 played: the Restore Health bought in rung 20 carried, no kit
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 3 legs, 3 without a teleport',
                         '\n'.join(v.lines()))
        road = [d for s, r, ok, d in v.report if s == 'caves' and ok]
        self.assertTrue(road and road[0].endswith('fought on the walk: Ash Slave (reference 409988), Corprus Stalker '
                                                  '(reference 409992), Scamp (reference 409981)'), road)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] * 3)
        self.assertEqual([lg['fights'] for lg in v.legs], [1, 1, 1])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        self.assertIn(('rattlekept', 9), rungs)

    def test_no_kit_before_the_first_door_and_the_start_reads_agility(self):
        # the v0.0.75-dev2 run (2026-12-18) died in Marowak's Spine: two sleepers and an ash slave together, 31 of 64
        # blows knocking the character down, the ten potions drunk. Since v0.0.75 rung 20 buys the Ald-ruhn Temple
        # healers' Restore Health, Folvys Andalor's chest with the rest (it is on her page), and nothing is given
        # before the first door (thirty Standard up to v0.0.74); the start prints the Agility the knockdown rule weighs
        # each blow against.
        texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (CAVES + '.awdbg'))]
        self.assertFalse([x for x in texts if '->additem' in x])
        # the old kit segment, called by no rung, gives nothing either since slice 5: it only reads what is carried
        kit = ROOT / 'tests/macros/quests/main/seg_ilunibi_kit.awdbg'
        head = kit.read_text(encoding='utf-8')
        self.assertIn('#% shortcuts: none\n', head)
        self.assertIn('#% kind: full-gameplay\n', head)
        steps = [t for _, t in script_lines(kit)]
        self.assertFalse([t for t in steps if re.search(r'additem|dbg give', t, re.I)], steps)
        self.assertEqual([t for t in steps if t.startswith('player->')],
                         ['player->getitemcount p_restore_health_%s' % k for k in 'cbsq'])
        self.assertNotIn('quests/main/seg_ilunibi_kit', [t[5:].split()[0] for t in
                                                         (x for _, x in script_lines(ROOT / 'tests' / 'macros' /
                                                                                     (CAVES + '.awdbg')))
                                                         if t.startswith('call ')])
        give = texts.index('dbg goto ref 380133 walk path')
        self.assertLess(texts.index('player->GetAgility'), give)
        self.assertLess(texts.index('player->GetFatigue'), give)
        self.assertLess(texts.index('dbg autoheal 50 any'), texts.index('dbg goto ref 380133 walk path'))

    def test_a_door_the_walk_does_not_reach_fails_the_walk(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_caves(flown=(380366,)), 2, 'caves',
                         'interact: done: failed: not reached: reference 380366')

    def test_the_road_fails_when_none_of_the_caves_own_foes_is_fought(self):
        self.assertFails(self.run_caves(attacked=(), hostile=()), 2, 'caves', 'none of the place\'s 15 foes fought')
        # a creature of another place does not count
        self.assertFails(self.run_caves(foes=[(9001, 'Cliff Racer')] * 3), 2, 'caves', 'none of the place')

    def test_a_walk_that_never_ends_fails_its_leg(self):
        busy = {'out': ['goto: walking the path grid route, door_cavern_doors10 (door, reference 380133), 4 s since it '
                        'started (walk, path)']}
        self.assertFails(self.run_caves(change={('dbg goto status', k): busy for k in range(1, 100)}), 2, 'caves',
                         'leg 1 of 3', 'until line ": nothing runs" tries 99')

    def test_a_door_that_never_opens_fails_its_leg(self):
        self.assertFails(self.run_caves(shut_at=(380366,)), 2, 'caves', 'leg 2 of 3')


GARES = 'quests/main/from_souls_rattle_to_dagoth_gares'
GARES_STEPS = 127     # tools/macro_library.py expands it to that many steps (each until's and if's body once)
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


class GaresTests(unittest.TestCase):
    """Rung 22 as a waypoint entry (quests/main/from_souls_rattle_to_dagoth_gares): from the save souls_rattle, the walk
    on foot to Dagoth Gares until his script greets the player (a foe of the room fought on the way), his answers (40
    to 49), his death fought (his script: corprus, its box, 50), kept over dagoth_gares."""

    SAVED = {'map': 'ria8bd10187b', 'journal': dict(CavesTests.SAVED['journal']),
             'items': dict(CavesTests.SAVED['items'], gold_001=saved_gold(GARES))}

    def run_gares(self, **kw):
        kw.setdefault('talks', GARES_TALKS)
        return GaresRun(quest=GARES, total=GARES_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_caves_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(GARES)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'souls_rattle', 'from': CAVES})
        self.assertEqual(e['header']['saves'], ['dagoth_gares'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (GARES + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[GARES]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), GARES_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_souls_rattle.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_souls_rattle.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        texts = [t for _, t in steps]
        # the walk is on foot, never the auto way (which teleports where it cannot go on); it fights back and is
        # taken up again only while the game is in play, and ends when his window opens
        walk = 'dbg goto ref %d walk path' % GARES_REF
        at = [i for i, t in enumerate(texts) if t == walk]
        self.assertEqual(len(at), 2)
        self.assertEqual(texts[at[0] + 1:at[1] + 4],
                         ['until screen dialogue tries 99', 'if hostile', 'dbg goto stop', 'dbg fightallhostiles once',
                          'waitfor line "killed, " timeout 300', 'if screen game', walk, 'end', 'end', 'sleep 2'])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact)\b.*\s(tp|auto)\b', t)])
        # his window is the run's next step, no handler's (a fight it opens over holds for the keys and ends with its
        # summary line, which the waiting step reads: a handler's lines are not its); his death's box is answered
        handlers = {t.split()[1]: t.split()[3] for _, t in steps if t.startswith('on ')}
        self.assertNotIn('dialogue', handlers)
        self.assertEqual(handlers['messagebox'], 'quests/main/seg_box_ok')
        # the topics in the order of their indexes, our enemy by its link in the answer before it
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['topic:dagoth_ur', 'topic:sixth_house', 'topic:sixth_house_servants',
                                 'link:our_enemy', 'topic:ilunibi_shrine', "topic:lord's_friendship", 'choice:1',
                                 'goodbye'])
        # the save is made with no one fighting the player
        kept_at = texts.index([t for t in texts if t.startswith('echo ladder garekept:')][0])
        self.assertLess(texts.index('if hostile', kept_at), texts.index('aw_quicksave'))

    def test_the_rung_passes_with_his_greeting_his_answers_and_his_death(self):
        v, line = judge(self.run_gares())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 0 legs, 0 without a teleport',
                         '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('gares', rung), rungs)
        for stage in ('house', 'servants', 'enemy', 'shrine', 'friendship'):
            for rung in range(3, 9):
                self.assertIn((stage, rung), rungs)
        for rung in (1, 2, 6, 7, 8):
            self.assertIn(('slay', rung), rungs)
        self.assertNotIn(('slay', 3), rungs)
        self.assertIn(('garekept', 9), rungs)
        said = {(s, r): d for s, r, ok, d in v.report if ok}
        self.assertIn('fought on the walk: Dreamer (reference 380664)', said[('gares', 2)])
        self.assertIn("ForceGreeting from script CorprusOnPC on reference 470765", said[('gares', 3)])
        self.assertIn('killed after 88.0 s', said[('slay', 2)])
        self.assertIn('corprus given', said[('slay', 6)])

    def test_a_walk_with_no_one_in_the_way_passes_too(self):
        v, line = judge(self.run_gares(ambush=None))
        self.assertTrue(line.startswith('QUEST RESULT PASS: '), line)
        self.assertIn('no one fought the player on the walk', {(s, r): d for s, r, ok, d in v.report if ok}[
            ('gares', 2)])

    def test_no_window_from_his_script_fails_rung_3(self):
        self.assertFails(self.run_gares(greets=False), 3, 'gares', 'until screen dialogue tries 99',
                         "no window from dagoth gares's script")

    def test_a_walk_that_ended_short_of_him_fails_rung_2(self):
        out = ['goto: start: creature dagoth gares, reference %d, base, map ria8bd10187b (Interior) at 4159 4787 '
               '12224; by walk over the path grid' % GARES_REF,
               'goto: done: failed: no route: dagoth gares no path grid route from here; at %s; waypoint-assisted; '
               'route none' % RATTLE_PLACE]
        lines = self.run_gares(greets=False, change={('dbg goto ref %d walk path' % GARES_REF, 2): {'out': out}})
        self.assertFails(lines, 2, 'gares', 'until screen dialogue tries 99', 'the last walk, short of him')

    def test_a_window_someone_else_opened_fails_rung_3(self):
        self.assertFails(self.run_gares(by="the player's activation"), 3, 'gares',
                         'no Event line "Dialogue opened (by a script\'s ForceGreeting from script CorprusOnPC')

    def test_a_walk_that_teleported_fails_rung_2(self):
        out = ['goto: start: creature dagoth gares, reference %d, base, map ria8bd10187b (Interior) at 4159 4787 '
               '12224; by walk over the path grid' % GARES_REF,
               'Event: Dialogue opened (by %s; speaker: Dagoth Gares, reference %d; greeting: INFO entry 5100, topic '
               'Greeting 1; at %s)' % (GARES_FORCED, GARES_REF, RATTLE_PLACE),
               'goto: done: reached: dagoth gares faced, 40 from the eye (use reach 48); at %s; teleport-assisted; '
               'route teleport fallback (the walk stopped 30 from it)' % RATTLE_PLACE]
        lines = self.run_gares(change={('dbg goto ref %d walk path' % GARES_REF, 2): {'out': out}})
        self.assertFails(lines, 2, 'gares', 'teleported where the walk is played')

    def test_an_answer_that_sets_nothing_fails_rung_7(self):
        talks = GARES_TALKS[:4] + (('Ilunibi shrine', 5105, []),) + GARES_TALKS[5:]
        self.assertFails(self.run_gares(talks=talks), 7, 'shrine', 'waitfor journal A2_2_6thHouse = 48')

    def test_a_fight_that_does_not_kill_him_fails_rung_2_of_the_slay(self):
        self.assertFails(self.run_gares(slain=False), 2, 'slay', 'stopped at the limit')

    def test_the_fight_is_played_in_turns_until_he_is_dead(self):
        # the v0.0.75-dev2 runs (2026-12-18): dbg npcattack gave him up 9 s in, the player knocked down; and once he
        # was killed, the command's end lines came while his death box's handler ran, so a wait for them ran out. The
        # fight is started again every 10 s while he lives, the loop's end reads his death (a state, not a line), and
        # the last result line decides the stage
        texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (GARES + '.awdbg'))]
        i = texts.index('dbg npcattack %d noloot limit 600' % GARES_REF)
        self.assertEqual(texts[i - 1:i + 3], ['until dead "dagoth gares" tries 60', texts[i], 'sleep 10', 'end'])
        self.assertFalse([t for t in texts if t.startswith('waitfor line "dbg npcattack')])
        lines = self.run_gares(knocked=2)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT PASS: '), '\n'.join(v.lines()))
        self.assertIn('killed after 88.0 s', {(s, r): d for s, r, ok, d in v.report if ok}[('slay', 2)])
        # the kill's end lines inside the handler's run, before the waiting sleep resumes
        ok = [k for k, x in enumerate(lines) if x.startswith('dbg npcattack: OK: ')]
        self.assertEqual(len(ok), 1)
        self.assertTrue(lines[ok[0] - 1].startswith('dbg npcattack: waiting for the game to have the keys'))
        handled = max(k for k, x in enumerate(lines[:ok[0]]) if 'event messagebox: handler' in x)
        self.assertTrue(lines[ok[0] + 2].startswith('batch q1.on-messagebox-') and ' done: ' in lines[ok[0] + 2])
        self.assertTrue(lines[ok[0] + 3].startswith('batch q1 resume step ') and 'sleep 10' in lines[ok[0] + 3])
        self.assertLess(handled, ok[0])
        # given up on every turn: the loop runs out, and the slay fails at its fight with the last result line
        self.assertFails(self.run_gares(knocked=60), 2, 'slay', 'the attack button gave no swing')

    def test_his_death_without_corprus_fails_rung_6(self):
        death = [t for t in GARES_DEATH if not t.startswith('Event: Spell added')]
        self.assertFails(self.run_gares(death=death), 6, 'slay', 'no Event line for corprus given')

    def test_the_quest_not_read_finished_after_the_load_fails_rung_9(self):
        lines = self.run_gares(change={('dbg quest A2_2_6thHouse', 1): {'out': [
            'Sixth House Base (A2_2_6thHouse): stage 50 now, active; 6 stages']}})
        self.assertFails(lines, 9, 'garekept', 'waitfor line "stage 50 now, finished"')


CURE = 'quests/main/from_dagoth_gares_to_corprus_orders'
CURE_STEPS = 337       # tools/macro_library.py expands it to that many steps (each until's body once); 95 up to
                       # v0.0.74, its one teleported leg from Soul's Rattle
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
CURE_PASS = ('QUEST RESULT PASS: rungs 0 to 9 held; the road 9 legs, 9 without a teleport; services used: shipkhuul '
             '(Travel to Khuul, %d gold), striderald (Travel to Ald-ruhn, %d gold), striderback (Travel to Balmora, '
             '%d gold)' % (stage_fare(CURE, 'shipkhuul'), stage_fare(CURE, 'striderald'), stage_fare(CURE, 'striderback')))


class CorprusOrdersTests(unittest.TestCase):
    """Rung 23 as a waypoint entry (quests/main/from_dagoth_gares_to_corprus_orders): from the save dagoth_gares, the
    road to Caius (declared), his orders and two Continues (1: the promotion, the artifact, the gold, the potions),
    Tel Fyr (5), kept over corprus_orders."""

    SAVED = {'map': 'ria8bd10187b', 'journal': dict(GaresTests.SAVED['journal'], A2_2_6thHouse=50),
             'items': dict(GaresTests.SAVED['items'], gold_001=saved_gold(CURE))}

    def run_cure(self, **kw):
        kw.setdefault('talks', CURE_TALKS)
        return ZainsubaniRun(quest=CURE, total=CURE_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_gares_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(CURE)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'dagoth_gares', 'from': GARES})
        self.assertEqual(e['header']['saves'], ['corprus_orders'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (CURE + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[CURE]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), CURE_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_dagoth_gares.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_dagoth_gares.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # orders by the link in his greeting and its two Continues (each the window's one button), then Tel Fyr by
        # its link in that answer, in the one conversation
        texts = [t for _, t in steps]
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        # (the three rides of the way back ask their Travel rows first, each in its caravaner's or shipmaster's window)
        self.assertEqual(asked, ['service:travel'] * 3 + ['link:orders', 'choice:1', 'choice:1', 'link:tel_fyr', 'goodbye'])
        self.assertEqual(texts.count('dbg interact ref 67647 walk path'), 1)

    def test_the_rung_passes(self):
        v, line = judge(self.run_cure())
        self.assertEqual(line, CURE_PASS,
                         '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('traveler', rung), rungs)
        for rung in range(3, 9):
            self.assertIn(('telfyr', rung), rungs)
        self.assertIn(('curekept', 9), rungs)
        said = {(s, r): d for s, r, ok, d in v.report if ok}
        self.assertIn('the promotion to Traveller', said[('traveler', 6)])

    def test_the_way_back_to_caius_is_played(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: up through the caves of Ilunibi and out, over the shallows to Gnaar Mok's
        # dock, the ship to Khuul, the striders to Ald-ruhn and Balmora (each with the gold read before and after),
        # Caius's door and Caius; up to v0.0.74 one teleported leg
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (CURE + '.awdbg'))]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x) or
                          x.startswith(('tp ', 'dbg tp', 'dbg travel ride 1'))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'waitfor map ', 'dbg travel ride'))]
        self.assertEqual(way[:20], [
            'dbg interact ref 380679 walk path', 'waitfor map rief86434024 timeout 300',
            'dbg interact ref 379828 walk path', 'waitfor map rif29f92c26d timeout 300',
            'dbg interact ref 380376 walk path', 'waitfor map rie27652d0e2 timeout 300',
            'dbg interact ref 380125 walk path', 'waitfor map vf0234 timeout 300',
            'dbg interact ref 270750 walk path', 'dbg travel ride khuul', 'waitfor map vf0271 timeout 300',
            'dbg interact ref 470783 walk path', 'dbg travel ride ald-ruhn', 'waitfor map vf0801 timeout 300',
            'dbg interact ref 8161 walk path', 'dbg travel ride balmora', 'waitfor map balmora timeout 300',
            'dbg interact ref 32637 walk path', 'waitfor map bmcaius timeout 300', 'dbg interact ref 67647 walk path'])
        self.assertIn('dbg goto ref 270750 run path', texts)

    def test_orders_without_the_artifact_fails_rung_6(self):
        talks = CURE_TALKS[:2] + (('orders', 5203, [t for t in CURE_TALKS[2][2] if 'misc_dwrv_artifact50' not in t]),) \
            + CURE_TALKS[3:]
        self.assertFails(self.run_cure(talks=talks), 6, 'traveler', 'no Event line for the Dwemer artifact')

    def test_tel_fyr_without_its_index_fails_rung_7(self):
        # INFO 684126774112120405 (A2_3_CorprusCure 5 or more): the directions again, ShowMap only
        talks = CURE_TALKS[:3] + (('Tel Fyr', 5205, []),) + CURE_TALKS[4:]
        self.assertFails(self.run_cure(talks=talks), 7, 'telfyr', 'waitfor journal A2_3_CorprusCure = 5')

    def test_the_quest_not_read_active_after_the_load_fails_rung_9(self):
        lines = self.run_cure(change={('dbg quest A2_3_CorprusCure', 1): {'out': [
            'Corprus Cure (A2_3_CorprusCure): stage 5 now, finished; 16 stages']}})
        self.assertFails(lines, 9, 'curekept', 'waitfor line "stage 5 now, active"')


FYR = 'quests/main/from_corprus_orders_to_divayth_fyr'
FYR_STEPS = 314        # tools/macro_library.py expands it to that many steps (each until's body once); 98 up to
                       # v0.0.74, its one teleported leg from Balmora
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
FYR_PASS = held_by([], 'the road 9 legs, 9 without a teleport; services used: guide '
            "(Travel to Sadrith Mora, Wolverine Hall: Mage's Guild, %d gold)" % stage_fare(FYR, 'guide'))


class DivaythFyrTests(unittest.TestCase):
    """Rung 24 as a waypoint entry (quests/main/from_corprus_orders_to_divayth_fyr): from the save corprus_orders, the
    road to the Hall of Fyr (declared), the artifact given (15), corprus disease (20), the potion offered (25), kept
    over divayth_fyr."""

    SAVED = {'map': 'bmcaius', 'journal': dict(CorprusOrdersTests.SAVED['journal'], A2_3_CorprusCure=5),
             'items': dict(CorprusOrdersTests.SAVED['items'], gold_001=saved_gold(FYR), misc_dwrv_artifact50=1,
                           p_levitation_q=3)}

    def run_fyr(self, **kw):
        kw.setdefault('talks', FYR_TALKS)
        return ZainsubaniRun(quest=FYR, total=FYR_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_orders_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(FYR)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'corprus_orders', 'from': CURE})
        self.assertEqual(e['header']['saves'], ['divayth_fyr'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (FYR + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[FYR]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), FYR_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_corprus_orders.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_corprus_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # the greeting's offer is answered first (no topic before it), then corprus disease from the list, then the
        # prophecies explained and its Continue; the Corprusarium's inmates are never fought here (no fight step
        # after the arrival)
        texts = [t for _, t in steps]
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['service:travel', 'choice:1', 'topic:corprus_disease', 'choice:1', 'choice:1',
                                 'goodbye'])
        # no fight in the Hall of Fyr once the flight is up at Divayth Fyr
        arrived = texts.index('dbg screenshot fly-divayth-arrived')
        self.assertFalse([t for t in texts[arrived:] if t.startswith('dbg fight')])

    def test_the_rung_passes(self):
        v, line = judge(self.run_fyr())
        self.assertEqual(line, FYR_PASS,
                         '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('gift', rung), rungs)
        for stage in ('corprus', 'offer'):
            for rung in range(3, 9):
                self.assertIn((stage, rung), rungs)
        self.assertIn(('fyrkept', 9), rungs)

    def test_the_way_to_tel_fyr_is_played(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: Caius's door, the Mages Guild and its guide to Sadrith Mora (the gold read
        # before and after), out of Wolverine Hall, the swim to Tel Fyr's door, the Onyx Hall's door, one of Caius's
        # Levitation potions drunk and the flight up to Divayth Fyr; up to v0.0.74 one teleported leg
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (FYR + '.awdbg'))]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x) or
                          x.startswith(('tp ', 'dbg tp', 'dbg travel ride 1'))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'waitfor map ', 'dbg travel ride', 'aw_inventory',
                                                'dbg goto ref 102895', 'dbg goto ref 370589'))]
        self.assertEqual(way[:16], [
            'dbg interact ref 57327 walk path', 'waitfor map balmora timeout 300',
            'dbg interact ref 41147 walk path', 'waitfor map bmmages timeout 300',
            'dbg interact ref 67615 walk path', 'dbg travel ride sadrith mora wolverine hall mages guild',
            'waitfor map rib0a7ba650e timeout 300',
            'dbg interact ref 369092 walk path', 'waitfor map ri1fde52a8fa timeout 300',
            'dbg interact ref 361222 walk path', 'waitfor map vf2380 timeout 300',
            'dbg goto ref 102895 run path', 'dbg goto ref 102895 walk path', 'dbg goto ref 102895 walk path',
            'dbg interact ref 102895 walk path', 'waitfor map rie868f5df61 timeout 300'])
        fly = texts.index('dbg goto ref %d fly' % FYR_REF)
        drink = texts.index('dbg inventory use p_levitation_q')
        self.assertEqual(texts[drink + 1], 'waitfor line \"inventory: use: done: 1 p_levitation_q \" timeout 10')
        self.assertLess(drink, fly)
        self.assertLess(texts.index('dbg interact ref 370835 walk path'), fly)

    def test_the_flight_is_played_by_the_potion(self):
        lines = self.run_fyr()
        v, line = judge(lines)
        road = [d for s, r, ok, d in v.report if s == 'fyrroad']
        self.assertTrue(road and '6 legs' in road[0], road)
        self.assertIn('Event: Item removed (id: p_levitation_q, count 1, now 2)', lines)
        # without a potion carried the flight is refused and the road fails by its leg, never a teleport
        lines = self.run_fyr(change={('dbg inventory use p_levitation_q', 1): {'out': [
            'Diagnostic use refused: not carried.']}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL'), line)

    def test_the_artifact_only_shown_fails_rung_6_of_the_gift(self):
        # Choice 2 answered by mistake: INFO 1713964751441821381 (Journal 10, the artifact kept)
        talks = (('Greeting 1', 5305, a2_3(10, 'I showed Divayth Fyr the artifact.')),) + FYR_TALKS[1:]
        self.assertFails(self.run_fyr(talks=talks), 6, 'gift', 'no Event line for the artifact given')

    def test_the_continue_not_answered_fails_rung_7_of_the_offer(self):
        talks = FYR_TALKS[:3] + (('corprus disease', 5304, []),) + FYR_TALKS[4:]
        self.assertFails(self.run_fyr(talks=talks), 7, 'offer', 'waitfor journal A2_3_CorprusCure = 25')

    def test_the_quest_not_read_active_after_the_load_fails_rung_9(self):
        lines = self.run_fyr(change={('dbg quest A2_3_CorprusCure', 1): {'out': [
            'Corprus Cure (A2_3_CorprusCure): stage 25 now, finished; 16 stages']}})
        self.assertFails(lines, 9, 'fyrkept', 'waitfor line "stage 25 now, active"')


YAGRUM = 'quests/main/from_divayth_fyr_to_yagrum_boots'
YAGRUM_STEPS = 143     # tools/macro_library.py expands it to that many steps (each until's body once); 128 up to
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


class YagrumTests(unittest.TestCase):
    """Rung 25 as a waypoint entry (quests/main/from_divayth_fyr_to_yagrum_boots): from the save divayth_fyr, down to
    the Corprusarium (the first door by the declared teleport), Vistha-Kai's warning (A2_3_Corprus_Vistha 1), the
    Bowels and Yagrum Bagarn's boots (40), no inmate fought, kept over yagrum_boots."""

    SAVED = {'map': 'ri7f818982ea', 'journal': dict(DivaythFyrTests.SAVED['journal'], A2_3_CorprusCure=25),
             'items': dict(DivaythFyrTests.SAVED['items'], gold_001=saved_gold(YAGRUM), misc_dwrv_artifact50=0, p_levitation_q=2)}

    def run_yagrum(self, **kw):
        kw.setdefault('talks', YAGRUM_TALKS)
        return YagrumRun(quest=YAGRUM, total=YAGRUM_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_divayth_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(YAGRUM)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'divayth_fyr', 'from': FYR})
        self.assertEqual(e['header']['saves'], ['yagrum_boots'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (YAGRUM + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[YAGRUM]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), YAGRUM_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_divayth_fyr.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_divayth_fyr.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # nothing is fought anywhere in the run (the inmates are spared), and the walk to Yagrum Bagarn never takes
        # the teleport
        texts = [t for _, t in steps]
        self.assertFalse([t for t in texts if t.startswith(('dbg fight', 'dbg npcattack', 'if hostile'))])
        self.assertIn('dbg goto ref %d walk path' % YAGRUM_REF, texts)
        self.assertNotIn('dbg goto ref %d auto path' % YAGRUM_REF, texts)
        legs = [re.match(r'^echo ladder (tower|bowels): leg (\d) of 2', t) for t in texts]
        self.assertEqual([(m.group(1), int(m.group(2))) for m in legs if m],
                         [('tower', 1), ('tower', 2), ('bowels', 1), ('bowels', 2)])

    def test_the_rung_passes_with_the_first_door_flown_down_to(self):
        lines = self.run_yagrum()
        v, line = judge(lines)
        self.assertEqual(line, YAGRUM_PASS, '\n'.join(v.lines()))
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the second of Caius's potions drunk, then the flight down to the door
        self.assertIn('Event: Item removed (id: p_levitation_q, count 1, now 1)', lines)
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (YAGRUM + '.awdbg'))]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x)], [])
        self.assertLess(texts.index('dbg goto ref 370712 fly'), texts.index('dbg interact ref 370712 walk path'))
        road = [d for s, r, ok, d in v.report if s in ('tower', 'bowels') and r == 2 and ok is not False]
        self.assertEqual(len(road), 2)
        for d in road:
            self.assertIn('no fight, none of the place\'s 10 spared actors dead', d)
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(3, 9):
            self.assertIn(('vistha', rung), rungs)
        for rung in range(1, 9):
            self.assertIn(('yagrum', rung), rungs)
        self.assertIn(('bootskept', 9), rungs)

    def test_an_inmate_dead_on_the_way_fails_the_road(self):
        died = {160501: ['Event: Death (id: corprus_stalker_fyr01, reference 386681)']}
        self.assertFails(self.run_yagrum(died_at=died), 2, 'bowels',
                         'killed on the road where they are spared: corprus_stalker_fyr01 (reference 386681)')

    def test_a_walked_door_the_walk_does_not_reach_fails_the_road(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_yagrum(flown=(370825,)), 2, 'tower',
                         'interact: done: failed: not reached: reference 370825')

    def test_the_boots_not_given_fails_rung_6(self):
        talks = YAGRUM_TALKS[:1] + (('Dwemer boots', 5401, a2_3(40, 'Yagrum Bagarn spoke of the boots.')),) + \
            YAGRUM_TALKS[2:]
        self.assertFails(self.run_yagrum(talks=talks), 6, 'yagrum', 'assert item dwemer_boots of flying = 1')


CURED = 'quests/main/from_yagrum_boots_to_corprus_cured'
CURED_STEPS = 130      # tools/macro_library.py expands it to that many steps (each until's body once); 121 up to
                       # v0.0.74, Divayth Fyr by the teleport fallback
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


class CorprusCuredTests(unittest.TestCase):
    """Rung 26 as a waypoint entry (quests/main/from_yagrum_boots_to_corprus_cured): from the save yagrum_boots, back
    up through the Corprusarium's three doors, walked, no inmate fought, Divayth Fyr reached on his upper floor by the
    declared teleport, the boots given and his potion taken (A2_3_CorprusCure 50), kept over corprus_cured."""

    SAVED = {'map': 'ri058151e676',
             'journal': dict(YagrumTests.SAVED['journal'], A2_3_CorprusCure=40, A2_3_Corprus_Vistha=1),
             'items': dict(YagrumTests.SAVED['items'], gold_001=saved_gold(CURED), p_levitation_q=1, **{'dwemer_boots of flying': 1})}

    def run_cured(self, **kw):
        kw.setdefault('talks', CURED_TALKS)
        return CuredRun(quest=CURED, total=CURED_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_yagrum_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(CURED)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'yagrum_boots', 'from': YAGRUM})
        self.assertEqual(e['header']['saves'], ['corprus_cured'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (CURED + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[CURED]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), CURED_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_yagrum_boots.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_yagrum_boots.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        texts = [t for _, t in steps]
        self.assertFalse([t for t in texts if t.startswith(('dbg fight', 'dbg npcattack', 'if hostile'))])
        legs = [re.match(r'^echo ladder (climb|upstairs): leg (\d) of (\d)', t) for t in texts]
        self.assertEqual([(m.group(1), int(m.group(2)), int(m.group(3))) for m in legs if m],
                         [('climb', 1, 3), ('climb', 2, 3), ('climb', 3, 3), ('upstairs', 1, 1)])
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['topic:potion', 'choice:1', 'choice:1', 'choice:1', 'goodbye'])

    def test_the_rung_passes_with_the_upper_floor_flown_up_to(self):
        lines = self.run_cured()
        v, line = judge(lines)
        self.assertEqual(line, CURED_PASS, '\n'.join(v.lines()))
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the last of Caius's potions drunk, then the flight up to Divayth Fyr
        self.assertIn('Event: Item removed (id: p_levitation_q, count 1, now 0)', lines)
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (CURED + '.awdbg'))]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x)], [])
        self.assertIn('dbg goto ref %d fly' % FYR_REF, texts)
        climb = [d for s, r, ok, d in v.report if s == 'climb' and r == 2 and ok]
        self.assertEqual(len(climb), 1)
        self.assertIn('no fight, none of the place\'s 10 spared actors dead', climb[0])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('potion', rung), rungs)
        self.assertIn(('curedkept', 9), rungs)

    def test_a_climb_door_the_walk_does_not_reach_fails_the_road(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_cured(flown=(103071,)), 2, 'climb',
                         'interact: done: failed: not reached: reference 103071')

    def test_an_inmate_dead_on_the_climb_fails_the_road(self):
        died = {234571: ['Event: Death (id: corprus_lame_fyr04, reference 386682)']}
        self.assertFails(self.run_cured(died_at=died), 2, 'climb',
                         'killed on the road where they are spared: corprus_lame_fyr04 (reference 386682)')

    def test_the_cure_without_its_spells_fails_rung_6(self):
        talks = CURED_TALKS[:3] + (('potion', 5504, a2_3(50, 'Divayth Fyr gave me the potion.')),) + CURED_TALKS[4:]
        self.assertFails(self.run_cured(talks=talks), 6, 'potion', 'corprus immunity')

    def test_the_quest_not_finished_after_the_load_fails_rung_9(self):
        lines = self.run_cured(change={('dbg quest A2_3_CorprusCure', 1): {'out': [
            'Corprus Cure (A2_3_CorprusCure): stage 50 now, active; 16 stages']}})
        self.assertFails(lines, 9, 'curedkept', 'waitfor line "stage 50 now, finished"')


RECALLED = 'quests/main/from_corprus_cured_to_caius_recalled'
RECALLED_STEPS = 301   # tools/macro_library.py expands it to that many steps (each until's body once); 90 up to
                       # v0.0.74, its one teleported leg from Tel Fyr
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
RECALLED_PASS = ('QUEST RESULT PASS: rungs 0 to 9 held; the road 9 legs, 9 without a teleport; services used: '
                 'guideback (Travel to Balmora, Guild of Mages, %d gold)' % stage_fare(RECALLED, 'guideback'))


class CaiusRecalledTests(unittest.TestCase):
    """Rung 27 as a waypoint entry (quests/main/from_corprus_cured_to_caius_recalled): from the save corprus_cured,
    back to Caius in Balmora (the declared teleport), the promotion to Operative and his gifts (A2_4_MiloCaiusGone 5),
    his last orders (A2_4_MiloGone 1, the rank raised), kept over caius_recalled."""

    SAVED = {'map': 'ri7f818982ea',
             'journal': dict(CorprusCuredTests.SAVED['journal'], A2_3_CorprusCure=50),
             'items': dict(CorprusCuredTests.SAVED['items'], p_levitation_q=0,
                           **{'dwemer_boots of flying': 0, 'gold_001': saved_gold(RECALLED)})}

    def run_recalled(self, **kw):
        kw.setdefault('talks', RECALLED_TALKS)
        return ZainsubaniRun(quest=RECALLED, total=RECALLED_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_cure_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(RECALLED)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'corprus_cured', 'from': CURED})
        self.assertEqual(e['header']['saves'], ['caius_recalled'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (RECALLED + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[RECALLED]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), RECALLED_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_corprus_cured.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_corprus_cured.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        asked = [t.split(' ', 3)[3] for _, t in steps if t.startswith('dbg autodialogue guided ')]
        # (the guild guide's Travel row first, in her own window)
        self.assertEqual(asked, ['service:travel', 'link:promoted_to_operative', 'topic:orders', 'goodbye'])

    def test_the_rung_passes(self):
        v, line = judge(self.run_recalled())
        self.assertEqual(line, RECALLED_PASS,
                         '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('operative', rung), rungs)
        for rung in range(3, 9):
            self.assertIn(('recalled', rung), rungs)
        self.assertIn(('recalledkept', 9), rungs)

    def test_the_way_back_to_caius_is_played(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the drop from Divayth Fyr's floor to the door, out of the tower, the swim to
        # Wolverine Hall, its guild guide to Balmora (the gold read before and after), out of the guild and to Caius;
        # up to v0.0.74 one teleported leg
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (RECALLED + '.awdbg'))]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto|fly)\b', x) or
                          x.startswith(('tp ', 'dbg tp', 'dbg travel ride 1', 'aw_inventory'))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'waitfor map ', 'dbg travel ride'))]
        self.assertEqual(way[:16], [
            'dbg interact ref 370712 walk path', 'waitfor map rie868f5df61 timeout 300',
            'dbg interact ref 370824 walk path', 'waitfor map vf2244 timeout 300',
            'dbg interact ref 47977 walk path', 'waitfor map ri1fde52a8fa timeout 300',
            'dbg interact ref 361234 walk path', 'waitfor map rib0a7ba650e timeout 300',
            'dbg interact ref 385404 walk path', 'dbg travel ride balmora guild of mages',
            'waitfor map bmmages timeout 300',
            'dbg interact ref 41910 walk path', 'waitfor map balmora timeout 300',
            'dbg interact ref 32637 walk path', 'waitfor map bmcaius timeout 300', 'dbg interact ref 67647 walk path'])
        self.assertIn('dbg goto ref 47977 run path', texts)

    def test_the_ring_not_given_fails_rung_6(self):
        gifts = [t for t in RECALLED_GIFTS if 'caius_ring' not in t]
        talks = (('promoted to Operative', 5601, gifts + a2_4('A2_4_MiloCaiusGone', 5, 'Caius gave me gold.')),) + \
            RECALLED_TALKS[1:]
        self.assertFails(self.run_recalled(talks=talks), 6, 'operative', 'assert item caius_ring = 1')

    def test_the_orders_without_the_promotion_fail_rung_6(self):
        talks = RECALLED_TALKS[:1] + (('Orders', 5602, a2_4('A2_4_MiloGone', 1, 'Caius was recalled.')),) + \
            RECALLED_TALKS[2:]
        self.assertFails(self.run_recalled(talks=talks), 6, 'recalled', 'no Event line for the promotion to Operative')

    def test_the_lost_prophecies_not_active_after_the_load_fail_rung_9(self):
        lines = self.run_recalled(change={('dbg quest A2_4_MiloGone', 1): {'out': [
            'Mehra Milo and the Lost Prophecies (A2_4_MiloGone): stage 1 now, finished; 14 stages']}})
        self.assertFails(lines, 9, 'recalledkept', 'waitfor line "stage 1 now, active"')


MINISTRY = 'quests/main/from_caius_recalled_to_ministry_key'
MINISTRY_STEPS = 543   # tools/macro_library.py expands it to that many steps (each until's body once); 203
                       # up to v0.0.74, its road from Balmora and its ascent by the teleport fallback, the scroll given;
                       # 500 before the Hall of Wisdom's other way round its held corridor (seg_wisdom_milo_door,
                       # seg_wisdom_out_south, LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75)
# Vivec's Hall of Wisdom and Mehra Milo's quarters as the build ships them (tools/quest_ladder.py room_map: Vivec's
# rooms keep the town list's map names), and the Temple canton's exterior, Vivec's own frame
ROOMS['vpi008'] = 'Vivec, Hall of Wisdom'
ROOMS['vpi012'] = "Vivec, Milo's Quarters"
CANTON_MAP = 'vivec_city'
AMAYA_NOTE_REF, ALVELA_REF = 470785, 295994
PLACES[AMAYA_NOTE_REF] = ('book', 'bk_notetoamaya', 'vpi012', None, None, '-14 258 -29', None)
PLACES[470814] = ('item', 'p_levitation_q', 'vpi012', None, None, '-40 262 -29', None)
PLACES[470815] = ('item', 'p_levitation_q', 'vpi012', None, None, '-28 262 -29', None)
PLACES[ALVELA_REF] = ('person', 'alvela saram', CANTON_MAP, '3,-13', 'Ascadian Isles Region', '7188 5147 3323',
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
# the Hall of Wisdom's door in the Temple canton (exterior cell 4,-13): rung 28's road from Balmora reaches it by the
# teleport fallback (the stage's needs: a silt strider ride), and it sets the player down inside the Hall
HALL_DOOR = 117196
PLACES[HALL_DOOR] = ('door', 'ex_velothi_loaddoor_01', CANTON_MAP, '4,-13', 'Ascadian Isles Region', '1106 3505 669',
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
    ground-floor corridor (LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75, as on the v0.0.75-dev3 image): a walk over it, from
    the south door up to her door or from the gallery down to the south door, ends blocked by her; the Hall's north door
    and the canton's walkway round the Hall are free."""

    def __init__(self, canton=CANTON_MAP, watchers=0, trespass=False, milo_shut=False, held=False, **kw):
        super().__init__(**kw)
        self.canton = canton
        # where in the Hall the player is: south (in by its canton door 117196), north (in by 117172) or gallery
        # (back from her quarters)
        self.held, self.hall = held, 'south'
        # her door: WATCHERS the witness tests that name someone before one names no one; TRESPASS a witness walks in
        # after the test (the cast's trespass seen, a bounty); MILO_SHUT the scroll leaves the lock as it was
        self.watchers, self.trespass, self.milo_shut = watchers, trespass, milo_shut
        self.watches, self.milo_focus, self.milo_selected, self.milo_open = 0, False, False, False

    def walked(self, auto, ref, n):
        """A walk (dbg goto or interact ... walk path): the model's auto way AUTO without its teleport. Its start line
        says walk; where the model's auto way takes the teleport, the walk fails instead, the player left where it
        began (engine/aga/src/aw_interact.c: a walk does not go through doors, and never teleports)."""
        at = self.game['map']
        out = [x.replace('; by auto, over the path grid', '; by walk over the path grid') for x in self.command(auto, n)]
        done = [i for i, x in enumerate(out) if re.match(r'^(goto|interact): done: ', x)]
        if done and '; teleport-assisted' in out[done[-1]]:
            self.game['map'] = at
            out = out[:done[-1]] + ['%s: done: failed: not reached: reference %d is in another scene or past where the '
                                    'walk stopped, the player in %s; a walk does not go through doors (tp or auto '
                                    'teleports); at map %s; waypoint-assisted; route none' % (
                                        out[done[-1]].split(':')[0], ref, at, at)]
        return out

    def command(self, text, n):
        g = self.game
        m = WALK_STEP.match(text)
        if m:
            return self.walked(m.group(1) + ' auto path', int(m.group(2)), n)
        m = re.match(r'^dbg (goto|interact) ref (\d+) auto path$', text)
        if m and self.held and g['map'] == 'vpi008':
            verb, ref = m.group(1), int(m.group(2))
            if (verb, ref, self.hall == 'south') in (('goto', MILO_DOOR, True), ('interact', CANTON_DOOR, False)):
                # aw_interact.c plan_route: the link left out after going round her, no other way to the grid point
                # nearest the target (AW_RouteDetourBlocked); the player left where the walk stopped
                oid = 'door_milo_quarters' if ref == MILO_DOOR else 'ex_vivec_door'
                link = (3, 4) if ref == MILO_DOOR else (4, 3)
                return ['%s: start: door %s, reference %d, base; by auto, over the path grid' % (verb, oid, ref),
                        '%s: done: failed: blocked: %s the link from the room\'s point %d to the room\'s point %d is '
                        'blocked, in the way: delmene helas (reference 482631); no other way over the path grid: the '
                        'grid point nearest the target is reached only through it; at map vpi008, Interior, cell '
                        '"Vivec, Hall of Wisdom", local 1324 747 3184, facing N 357 P:0; waypoint-assisted; route grid, '
                        '4 of 19 points walked, 0 seams, 36 side steps, 1 time round' % ((verb, oid) + link)]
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


class MinistryKeyTests(unittest.TestCase):
    """Rung 28 as a waypoint entry (quests/main/from_caius_recalled_to_ministry_key): from the save caius_recalled, one
    Open scroll given (declared: her door's key is disabled for the whole game), to Mehra Milo's door in the Hall of
    Wisdom (the declared teleport), the scroll read at its lock once no one would see it, her door used,
    her note read where it lies (A2_4_MiloGone 10) and taken with the reader's Take, her potions, out to the Temple
    canton (walked), up to the Ministry of Truth (a potion drunk, the declared teleport), Alvela Saram's key (15), kept
    over ministry_key."""

    SAVED = {'map': 'bmcaius',
             'journal': dict(CaiusRecalledTests.SAVED['journal'], A2_4_MiloCaiusGone=5, A2_4_MiloGone=1),
             'items': dict(CaiusRecalledTests.SAVED['items'], gold_001=saved_gold(MINISTRY), caius_pants=1, caius_shirt=1, caius_ring=1,
                           sc_divineintervention=1)}

    def run_ministry(self, **kw):
        kw.setdefault('talks', MINISTRY_TALKS)
        return MinistryRun(quest=MINISTRY, total=MINISTRY_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def assertFailsOutside(self, lines, stage, *words):
        v, line = judge(lines)
        prefix = 'QUEST RESULT FAIL (stage %s, outside the ladder): ' % stage
        self.assertTrue(line.startswith(prefix), '%s\nexpected: %s' % ('\n'.join(v.lines()), prefix))
        for w in words:
            self.assertIn(w, line)

    def test_the_waypoint_starts_where_the_recalled_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(MINISTRY)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'caius_recalled', 'from': RECALLED})
        self.assertEqual(e['header']['saves'], ['ministry_key'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (MINISTRY + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[MINISTRY]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), MINISTRY_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_caius_recalled.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_caius_recalled.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        texts = [t for _, t in steps]
        # nothing is fought anywhere in the run (the Temple's Ordinators and the Hall's people are never harmed) but by
        # the walked door legs' own guard on the way (seg_walked_door_leg: one who attacks first on its way)
        walked = {no for no, t in script_lines(ROOT / 'tests' / 'macros' / (MINISTRY + '.awdbg'))
                  if t.startswith(('call quests/main/seg_walked_door_leg ', 'call quests/main/seg_logged_walk_leg '))}
        self.assertEqual(len(walked), 9)
        self.assertFalse([t for no, t in steps if no not in walked
                          and t.startswith(('dbg fight', 'dbg npcattack', 'if hostile'))])
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): out of Caius's house and across Balmora to the strider,
        # walked (portroad), the ride to Vivec by his menu (strider), then over the canal walkways to the Hall's door in
        # the canton and through the Hall to her door, walked (wisdomroad); up to v0.0.74 the teleport fallback from
        # Balmora to the Hall's door (its need: a silt strider ride)
        self.assertFalse([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x)])
        legs = [re.match(r'^echo ladder (templeroad|guildroad|alchemistroad|portroad|wisdomroad|ascent): leg (\d) of '
                         r'(\d)', t) for t in texts]
        self.assertEqual([(m.group(1), int(m.group(2)), int(m.group(3))) for m in legs if m],
                         [(r, k, 2) for r in ('templeroad', 'guildroad', 'alchemistroad', 'portroad') for k in (1, 2)] +
                         [('wisdomroad', 1, 2), ('wisdomroad', 2, 2), ('ascent', 1, 1)])
        # every scroll and potion the Ministry needs bought in Balmora on the way: the third Open scroll from Ilen
        # Faveran, the Invisibility from Nalcarya of White Haven's shelf and chest (since v0.0.75)
        buys = [x for x in texts if x.startswith('dbg barter buy ')]
        self.assertEqual(buys, ['dbg barter buy sc_ondusisunhinging 1', 'dbg barter buy sc_ondusisunhinging 2',
                                'dbg barter buy sc_divineintervention 1', 'dbg barter buy p_invisibility_e 1',
                                'dbg barter buy p_invisibility_s 1'])
        # the scrolls bought on Galbedir's page in the Balmora Guild of Mages before the strider, never given; the Open
        # scroll cast by the player's own attack key with the magic readied, never dbg cast now
        self.assertFalse([x for x in texts if '->additem' in x or x.startswith('dbg cast ')])
        buy = texts.index('dbg barter buy sc_ondusisunhinging 2')
        self.assertLess(texts.index('dbg interact ref 67621 walk path'), buy)
        self.assertLess(buy, texts.index('dbg travel ride vivec'))
        self.assertLess(texts.index('dbg ready magic'), texts.index('+attack'))
        self.assertLess(texts.index('+attack'), texts.index('-attack'))
        ride = texts.index('dbg travel ride vivec')
        self.assertLess(texts.index('dbg interact ref 270749 walk path'), ride)
        self.assertLess(ride, texts.index('dbg interact ref %d walk path' % HALL_DOOR))
        self.assertLess(texts.index('dbg interact ref %d walk path' % HALL_DOOR), road_step(texts, 'goto', MILO_DOOR))
        spec = {s['id']: s for s in ql.QUESTS[MINISTRY]['stages']}
        for stage in ('portroad', 'wisdomroad', 'ascent'):
            self.assertEqual((spec[stage].get('needs'), spec[stage]['walk_from']), (None, 1), stage)
        # the ascent: a potion drunk by the inventory's Use and the player's own flight to Alvela Saram
        drink = texts.index('dbg inventory use p_levitation_q')
        self.assertEqual(texts[drink + 1], 'waitfor line \"inventory: use: done: 1 p_levitation_q \" timeout 10')
        self.assertLess(drink, texts.index('dbg goto ref 295994 fly'))
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        # Galbedir's window closed after the purchase, then the strider's Travel row, then Alvela Saram's topics
        self.assertEqual(asked, ['goodbye'] * 3 + ['service:travel', 'link:visit_anyone', 'choice:1', 'goodbye'])
        # the walked legs: her door, back through it, and out of the Hall by its south door
        legs = [re.match(r'^echo ladder (quarters|hallout): leg (\d) of (\d)', t) for t in texts]
        self.assertEqual([(m.group(1), int(m.group(2)), int(m.group(3))) for m in legs if m],
                         [('quarters', 1, 1), ('hallout', 1, 2), ('hallout', 2, 2)])
        for ref in list(MILO_DOORS) + [CANTON_DOOR]:
            road_step(texts, 'interact', ref)
        self.assertIn('dbg interact ref %d walk path' % CANTON_DOOR, texts)
        # her door: walked to, the witness test asked until it names no one, one Open scroll cast, then used; the
        # bounty read before the test and after the cast; the key is never looked for
        walk, use = road_step(texts, 'goto', MILO_DOOR), road_step(texts, 'interact', MILO_DOOR)
        watch, cast = texts.index('aw_placed crime watch "ordinator wander"'), texts.index('+attack')
        self.assertTrue(walk < watch < cast < use)
        self.assertEqual(texts[watch - 2:watch], ['until line ", 0 would see it" tries 40', 'sleep 3'])
        # the witness test is the loop's last step: it prints its line in its own command step, and the loop's end
        # reads the step before it only (aw_exec.c LINE CONDITIONS; this model's end reads two steps back, so the
        # order is held here). On the v0.0.75-dev2 image a wait for the line stood between them, and the loop never
        # ended though the test named no one from its fifth try on.
        self.assertEqual(texts[watch + 1], 'end')
        # one wait after the cast (quests/main/seg_open_scroll): dbg cast now prints the notice and the use line in
        # its own step, so a second line condition after the first would never see them
        self.assertEqual(texts[cast + 1], 'waitfor line "text: Your spell has unlocked its target.)" timeout 30')
        self.assertIsNone(re.match(r'(?:waitfor|assert) line ', texts[cast + 2]), texts[cast + 2])
        self.assertEqual([t for t in texts[walk:use] if t.startswith('dbg magic select ')],
                         ['dbg magic select sc_ondusisunhinging'])
        bounty = [i for i, t in enumerate(texts) if t == 'assert bounty = 0']
        self.assertTrue(len(bounty) == 2 and bounty[0] < watch and cast < bounty[1] < use, bounty)
        self.assertFalse([t for t in texts if 'key_private quarters' in t or '482632' in t])
        # the note: read where it lies, then the reader's own Take, before its index is waited for; the potion drunk
        # before the flight up to the Ministry
        self.assertLess(texts.index('dbg interact ref %d walk path' % AMAYA_NOTE_REF), texts.index('dbg reader take'))
        self.assertLess(texts.index('dbg reader take'), texts.index('waitfor journal A2_4_MiloGone = 10 timeout 10'))
        self.assertLess(texts.index('dbg inventory use p_levitation_q'),
                        texts.index('dbg goto ref %d fly' % ALVELA_REF))
        # the way out into the canton ends by its scene: the south door used once, then, while the player is still in
        # the Hall (someone holds its corridor), the north door in a loop that ends by the canton's map and the walk
        # round the Hall to the south canton door (LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75)
        out = [i for i, t in enumerate(texts) if t == 'dbg interact ref %d walk path' % CANTON_DOOR]
        self.assertEqual(len(out), 2)   # the way in round a held corridor, and the way out
        i = out[1]
        self.assertEqual(texts[i + 1:i + 5], ['waitfor line "interact: done" timeout 600', 'sleep 1',
                                              'waitfor loaded timeout 300', 'if map vpi008'])
        j = texts.index('until map %s tries 3' % CANTON_MAP, i)
        self.assertEqual(texts[j + 1], 'dbg interact ref 482647 walk path')
        self.assertEqual(texts[texts.index('until line "goto: done: reached" tries 4', j) + 1],
                         'dbg goto ref %d walk path' % HALL_DOOR)
        self.assertIn('waitfor map %s timeout 300' % CANTON_MAP, texts[j:])
        # the way to her door: the corridor tried once, then, unless the walk says reached, out by the south door,
        # in by the north canton door 117172, and her door walked to from the north end
        walk = texts.index('dbg goto ref %d walk path' % MILO_DOOR)
        self.assertEqual(texts[walk + 1:walk + 3], ['waitfor line "goto: done" timeout 600',
                                                    'if line "goto: done: reached"'])
        self.assertTrue(walk < out[0] < texts.index('dbg interact ref 117172 walk path') <
                        texts.index('dbg goto ref %d walk path' % MILO_DOOR, walk + 1) < out[1])
        self.assertLess(texts.index('chim actors ambient trace 482631 300'), walk)

    def test_the_rung_passes_with_the_hall_and_the_ministry_declared(self):
        # since v0.0.75 every leg is played (the strider ridden, the ascent flown): the scroll's gift and its cast
        # alone hold the rung
        v, line = judge(self.run_ministry())
        self.assertEqual(line, MINISTRY_PASS, '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage in ('note', 'potions'):
            for rung in (1, 2, 6):
                self.assertIn((stage, rung), rungs)
        for rung in (7, 8):
            self.assertIn(('note', rung), rungs)
        for rung in range(1, 9):
            self.assertIn(('alvela', rung), rungs)
        self.assertIn(('keykept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'link:visit anyone: topic "visit anyone", INFO entry 143728122798129799',
            'choice:1: topic "visit anyone", INFO entry 26889233861670824623'])

    def test_the_witness_test_waits_until_no_one_would_see_the_trespass(self):
        lines = self.run_ministry(watchers=3)
        v, line = judge(lines)
        self.assertEqual(line, MINISTRY_PASS, '\n'.join(v.lines()))
        self.assertEqual(sum(1 for t in lines if t.startswith('Watch (no theft): ')), 4)

    def test_a_witness_test_that_never_clears_fails_the_cast_stage(self):
        self.assertFailsOutside(self.run_ministry(watchers=99), 'quartersopen', 'step failed: ',
                                'until line ", 0 would see it" tries 40')

    def test_a_trespass_seen_after_the_test_fails_the_cast_stage(self):
        self.assertFailsOutside(self.run_ministry(trespass=True), 'quartersopen', 'step failed: ',
                                'assert bounty = 0')

    def test_a_scroll_that_opened_no_lock_fails_her_door(self):
        self.assertFailsOutside(self.run_ministry(milo_shut=True), 'quartersopen', 'step failed: ',
                                'unlocked its target.)')

    def test_the_note_not_taken_by_the_reader_fails_rung_6(self):
        lines = self.run_ministry(change={('dbg reader take', 1): {'out': [
            'reader: take: FAILED: "Note to Amaya" (bk_notetoamaya, reference 470785) was not taken']}})
        self.assertFails(lines, 6, 'note', 'was not taken')

    def test_the_note_used_as_an_item_fails_rung_6(self):
        # a use that took the note at once (no reader) is not how the master's script answers it
        taken = ['interact: start: book bk_notetoamaya, reference 470785, base; by walk over the path grid',
                 'interact: done: item taken: bk_notetoamaya (bk_notetoamaya carried 1, was 0); at map vpi012, '
                 'Interior, cell "Vivec, Milo\'s Quarters", local -14 258 -29, facing E; full gameplay; route straight']
        lines = self.run_ministry(change={('dbg interact ref %d walk path' % AMAYA_NOTE_REF, 1): {
            'out': taken, 'game': {'screen': 'game'}}})
        self.assertFails(lines, 6, 'note', 'waitfor line "interact: done: book opened"')

    def test_her_door_the_walk_does_not_reach_fails_the_road(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_ministry(flown=(482765,)), 2, 'quarters',
                         'interact: done: failed: not reached: reference 482765')

    def test_the_canton_spelled_otherwise_fails_its_leg(self):
        # the south door used, the player out of the Hall (so not the other way), the canton's map waited for
        self.assertFails(self.run_ministry(canton='vivec'), 2, 'hallout',
                         'waitfor map %s timeout 300 (not true after 300 s (timeout 300 s): map vivec' % CANTON_MAP)

    def test_a_held_corridor_is_gone_round_by_the_north_door_both_ways(self):
        # LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: on the v0.0.75-dev3 image Delmene Helas (reference 482631) stood in
        # the Hall of Wisdom's corridor between its points 3 and 4 (map vpi008, Interior, local 1324 747 3184, facing N
        # 357, P:0) and the walk to Mehra Milo's door ended blocked four times; a player goes round the Hall instead:
        # out by its south door, along the canton's walkway, in by its north canton door, and out the same way back
        lines = self.run_ministry(held=True)
        v, line = judge(lines)
        self.assertEqual(line, MINISTRY_PASS, '\n'.join(v.lines()))
        blocked = [t for t in lines if t.startswith(('goto: done: failed: blocked', 'interact: done: failed: blocked'))]
        self.assertEqual(len(blocked), 2)
        self.assertTrue(all('delmene helas (reference 482631)' in t for t in blocked))
        used = [int(m.group(1)) for m in (re.match(r'^interact: done: door used: .*\(reference (\d+)\)', t)
                                          for t in lines) if m]
        self.assertEqual([r for r in used if r in (HALL_DOOR, CANTON_DOOR, 117172, 482647)],
                         [HALL_DOOR, CANTON_DOOR, 117172, 482647])
        self.assertIn('ladder wisdomroad: the corridor north is held (the done line names who stands in it): out by '
                      'the south door, round the Hall over the canton\'s walkway, in by its north door', lines)
        legs = {(lg['leg'], lg['outcome']) for lg in v.legs}
        self.assertIn((2, 'reached'), legs)
        # no teleport anywhere on the way round
        self.assertFalse([t for t in lines if re.match(r'^(goto|interact): done: .*; teleport-assisted', t)
                          and 'reference %d' % ALVELA_REF not in t])

    def test_the_visit_without_its_key_fails_rung_6(self):
        talks = MINISTRY_TALKS[:1] + (('visit anyone', 26889233861670824623,
                                       a2_4('A2_4_MiloGone', 15, 'Alvela Saram spoke of the Ministry.')),) + \
            MINISTRY_TALKS[2:]
        self.assertFails(self.run_ministry(talks=talks), 6, 'alvela', 'assert item key_ministry_ext = 1')

    def test_the_lost_prophecies_not_at_15_after_the_load_fail_rung_9(self):
        lines = self.run_ministry(change={('dbg quest A2_4_MiloGone', 1): {'out': [
            'Mehra Milo and the Lost Prophecies (A2_4_MiloGone): stage 10 now, active; 14 stages']}})
        self.assertFails(lines, 9, 'keykept', 'waitfor line "stage 15 now, active"')


FREED = 'quests/main/from_ministry_key_to_milo_freed'
FREED_STEPS = 196      # tools/macro_library.py expands it to that many steps (each until's body once); 193
                       # with the scrolls cast by dbg cast now
# the Ministry of Truth's rooms as the build ships them (tools/quest_ladder.py room_map), and its doors walked
# (Morrowind.esm): the door's object, the map it stands in, its place there, the map behind it and the arrival there
ROOMS['vpi000'] = 'Ministry of Truth, Hall of Processing'
ROOMS['vpi001'] = 'Ministry of Truth, Holding Cells'
ROOMS['vpi002'] = 'Ministry of Truth, Prison Keep'
MEHRA_REF, BACK_DOOR, KEEP_DOOR, CELL_DOOR = 294923, 117273, 383366, 383610
FREED_DOORS = {BACK_DOOR: ('ex_velothi_loaddoor_02', CANTON_MAP, '5935 6918 3633', 'vpi000', '4 -3480 89'),
               KEEP_DOOR: ('door_cavern_doors10', 'vpi000', '-62 -3232 608', 'vpi002', '-2 -68 90'),
               CELL_DOOR: ('ex_velothicave_door_03', 'vpi002', '-536 -2140 -366', 'vpi001', '-1157 -606 182')}
LOCKED = {KEEP_DOOR: 10, CELL_DOOR: 15}     # the inner doors' lock levels (their keys are never carried)
# Mehra Milo in her cell (Caius's orders moved her there, rung 27: PLACES keeps her first place, the Library of Vivec)
MEHRA_CELL = ('person', 'mehra milo', 'vpi001', None, None, '-680 -363 88', None)
SCROLLS = {'sc_ondusisunhinging': "Scroll of Ondusi's Unhinging",
           'sc_divineintervention': 'Scroll of Divine Intervention'}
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


class MiloFreedTests(unittest.TestCase):
    """Rung 29 as a waypoint entry (quests/main/from_ministry_key_to_milo_freed): from the save ministry_key, the
    scrolls and potions given (declared), the Ministry of Truth's upper back door walked to and used unseen, the Hall of
    Processing walked to the Prison Keep's door, its lock opened by a scroll and the door used unseen, the Prison Keep
    walked to Mehra Milo's cell door, its lock opened by the second scroll and the door used, her scroll given
    (A2_4_MiloGone 20), out by Divine Intervention to Ebonheart, kept over milo_freed."""

    SAVED = {'map': CANTON_MAP,
             'journal': dict(MinistryKeyTests.SAVED['journal'], A2_4_MiloGone=15),
             'items': dict(MinistryKeyTests.SAVED['items'], gold_001=saved_gold(FREED), bk_notetoamaya=1, p_levitation_q=1, key_ministry_ext=1,
                           sc_ondusisunhinging=2, sc_divineintervention=2, p_invisibility_e=1,
                           p_invisibility_s=1)}   # rung 28's purchases

    def run_freed(self, **kw):
        kw.setdefault('talks', FREED_TALKS)
        return FreedRun(quest=FREED, total=FREED_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def assertFailsOutside(self, lines, stage, *words):
        v, line = judge(lines)
        prefix = 'QUEST RESULT FAIL (stage %s, outside the ladder): ' % stage
        self.assertTrue(line.startswith(prefix), '%s\nexpected: %s' % ('\n'.join(v.lines()), prefix))
        for w in words:
            self.assertIn(w, line)

    def test_the_waypoint_starts_where_the_key_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(FREED)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'ministry_key', 'from': MINISTRY})
        self.assertEqual(e['header']['saves'], ['milo_freed'])
        # no kit since v0.0.75: the scrolls and potions are bought in rung 28; the drinks are the consume shortcut
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (FREED + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[FREED]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), FREED_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_ministry_key.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_ministry_key.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        texts = [t for _, t in steps]
        # nothing is fought anywhere in the run (the Ministry's guards and Mehra Milo are never harmed)
        self.assertFalse([t for t in texts if t.startswith(('dbg fight', 'dbg npcattack', 'if hostile'))])
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['link:divine_intervention_scrolls', 'choice:1', 'goodbye'])
        legs = [re.match(r'^echo ladder (backdoor|hall|keepdoor|keep|cells): leg (\d) of (\d)', t) for t in texts]
        self.assertEqual([(m.group(1), int(m.group(2)), int(m.group(3))) for m in legs if m],
                         [('backdoor', 1, 2), ('backdoor', 2, 2), ('hall', 1, 1), ('keepdoor', 1, 1), ('keep', 1, 1),
                          ('cells', 1, 1)])
        # each locked door: walked to, then one Open scroll selected and cast at it, then used
        for ref in (KEEP_DOOR, CELL_DOOR):
            walk, use = road_step(texts, 'goto', ref), road_step(texts, 'interact', ref)
            casts = [i for i, t in enumerate(texts) if t == '+attack' and walk < i < use]
            self.assertEqual(len(casts), 1, ref)
            chosen = [t for t in texts[walk:casts[0]] if t.startswith('dbg magic select ')]
            self.assertEqual(chosen, ['dbg magic select sc_ondusisunhinging'], ref)
        # a potion drunk behind the back door once it is used and behind the Prison Keep's door once it is used, before
        # the next walk: a door's use ends an Invisibility as the original's does (INVISIBILITY-NEVER-BROKEN-75,
        # aw_scene.c AW_SceneUse), so a potion drunk at the door no longer carries the player through it
        # the Exclusive (60 s) from Nalcarya of White Haven's shelf at the back door, the Standard (30 s) from her
        # chest at the Prison Keep, both bought in rung 28
        drinks = [i for i, t in enumerate(texts) if t.startswith('dbg inventory use p_invisibility_')]
        self.assertEqual([texts[i] for i in drinks], ['dbg inventory use p_invisibility_e',
                                                      'dbg inventory use p_invisibility_s'])
        self.assertFalse([x for x in texts if '->additem' in x])
        self.assertTrue(road_step(texts, 'interact', BACK_DOOR) < drinks[0] < road_step(texts, 'goto', KEEP_DOOR))
        hall_cast = [i for i, t in enumerate(texts) if t == '+attack'][0]
        self.assertTrue(drinks[0] < hall_cast < road_step(texts, 'interact', KEEP_DOOR) < drinks[1] <
                        road_step(texts, 'goto', CELL_DOOR))
        # the unseen doors are walked to and used, never by the teleport
        for ref in (BACK_DOOR, KEEP_DOOR):
            self.assertIn('dbg interact ref %d walk path' % ref, texts)
        # her, walked to in her cell over its path grid, never by the teleport (her one placement is in the Library of
        # Vivec; the interact seeks her where Caius's orders moved her: DBG-INTERACT-MOVED-ACTOR-HOME-PLACEMENT-75)
        self.assertIn('dbg interact ref %d walk path' % MEHRA_REF, texts)
        self.assertFalse([t for t in texts if re.match(r'^(dbg (goto|interact) ref %d (?!walk path$)|dbg tp )' % MEHRA_REF,
                                                       t)])
        # out by her rescue's scroll only after her journal, where it leads read first
        self.assertLess(texts.index('waitfor journal A2_4_MiloGone = 20 timeout 10'), texts.index('dbg mark spell'))
        self.assertLess(texts.index('dbg mark spell'), texts.index('dbg magic select sc_divineintervention'))

    def test_the_rung_passes_unseen_and_out_by_divine_intervention(self):
        v, line = judge(self.run_freed())
        self.assertEqual(line, held_by(FREED_HELD, 'the road 6 legs, 6 without a teleport; magic items cast: hallopen (sc_ondusisunhinging), keepopen '
                               '(sc_ondusisunhinging), divine (sc_divineintervention)'), '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('mehra', rung), rungs)
        for stage in ('backdoor', 'hall', 'keepdoor', 'keep', 'cells'):
            self.assertIn((stage, 2), rungs)
        self.assertIn(('freedkept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'link:divine intervention scrolls: topic "Divine Intervention scrolls", INFO entry 1345913876324724030',
            'choice:1: topic "Divine Intervention scrolls", INFO entry 133612291843529903'])

    def test_a_scroll_that_opened_no_lock_fails_its_cast_stage(self):
        self.assertFailsOutside(self.run_freed(shut=(KEEP_DOOR,)), 'hallopen', 'step failed: ',
                                'unlocked its target.)')

    def test_her_cell_door_the_walk_does_not_reach_fails_the_road(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_freed(flown=(CELL_DOOR,)), 2, 'keep',
                         'goto: done: failed: not reached: reference %d' % CELL_DOOR)

    def test_a_guard_killed_on_the_way_fails_the_road(self):
        oid = FREED_DOORS[CELL_DOOR][0]
        walk = ['goto: start: door %s, reference %d, base; by walk over the path grid' % (oid, CELL_DOOR),
                'Event: Death (id: favas nilem, reference 383602)',
                'goto: done: reached: %s faced, 40 from the eye (use reach 48); at map vpi002, Interior, cell "Ministry '
                'of Truth, Prison Keep", local -536 -2140 -366, facing S; full gameplay; route grid, 3 of 3 points '
                'walked, 0 seams, 0 side steps, 0 times round' % oid]
        lines = self.run_freed(change={('dbg goto ref %d walk path' % CELL_DOOR, 1): {'out': walk}})
        self.assertFails(lines, 2, 'keep', 'killed on the road where they are spared: favas nilem (reference 383602)')

    def test_her_walk_that_does_not_find_her_in_the_cell_fails_her_stage(self):
        # the interact sought her where the script did not put her (or the save lost the move): it ends, no teleport
        out = ['interact: start: person mehra milo, reference %d, base game, map vpi011 (Interior) at -1 122 -24; by '
               'walk over the path grid' % MEHRA_REF,
               'interact: done: failed: not reached: mehra milo was moved by a script to room 2311, not the scene in play '
               '(vpi001); its placement is not used and nothing teleports; at map vpi001, Interior, cell "Ministry of '
               'Truth, Holding Cells", local -273 -151 42, facing NE 059 P:0; full gameplay; route none']
        lines = self.run_freed(change={('dbg interact ref %d walk path' % MEHRA_REF, 1): {'out': out}})
        self.assertFails(lines, 2, 'mehra', 'interact: done: failed: not reached: mehra milo was moved by a script')

    def test_her_answer_without_her_scroll_fails_rung_6(self):
        talks = FREED_TALKS[:1] + (('Divine Intervention scrolls', 133612291843529903,
                                    a2_4('A2_4_MiloGone', 20, 'Mehra Milo spoke of her plan.')),) + FREED_TALKS[2:]
        self.assertFails(self.run_freed(talks=talks), 6, 'mehra',
                         'no Event line for a Divine Intervention scroll given to her')

    def test_an_intervention_that_left_the_player_in_the_cells_fails_its_stage(self):
        lines = self.run_freed(change={('+attack', 3): {
            'out': ['Used Scroll of Divine Intervention (cast once): 1 effects, 0 left.'], 'game': {'map': 'vpi001'}}})
        self.assertFailsOutside(lines, 'divine', 'step failed: ', 'waitfor map vivec_city')

    def test_the_lost_prophecies_not_at_20_after_the_load_fail_rung_9(self):
        lines = self.run_freed(change={('dbg quest A2_4_MiloGone', 1): {'out': [
            'Mehra Milo and the Lost Prophecies (A2_4_MiloGone): stage 15 now, active; 14 stages']}})
        self.assertFails(lines, 9, 'freedkept', 'waitfor line "stage 20 now, active"')


HOLAMAYAN = 'quests/main/from_milo_freed_to_holamayan'
HOLAMAYAN_STEPS = 190     # tools/macro_library.py expands it to that many steps (each until's body once)
# Holamayan Monastery as the build ships it (tools/quest_ladder.py room_map), and the rung's places (Morrowind.esm):
# Blatta Hateria on the East Docks of Ebonheart, Vevrana Aryon on the island's dock, the portal's door behind its shield
ROOMS['ri2b39324e8f'] = 'Holamayan Monastery'
BLATTA_REF, VEVRANA_REF, PORTAL_REF = 294907, 295992, 185886
PLACES[BLATTA_REF] = ('person', 'blatta hateria', CANTON_MAP, '2,-13', 'Ascadian Isles Region', '4186 5181 86',
                      '20570 -101315 86')
PLACES[VEVRANA_REF] = ('person', 'vevrana aryon', 'vf2419', '19,-5', "Azura's Coast Region", '4676 4995 99',
                       '160324 -35966 99')
PLACES[PORTAL_REF] = ('door', 'ex_velothi_loaddoor_01', 'vf2420', '19,-4', "Azura's Coast Region", '3458 2470 2077',
                      '159106 -30298 2077')
# the marks of the run up the island (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): the saltrice on the west shore (cell 19,-5),
# the stoneflower over the map border and the kreshweed at the plateau's edge (cell 19,-4), the shield beyond it
SHORE_REF, SLOPE_REF, HEAD_REF = 185922, 288336, 185901
PLACES[SHORE_REF] = ('container', 'flora_saltrice_01', 'vf2419', '19,-5', "Azura's Coast Region", '1038 5931 27',
                     '156686 -35029 27')
PLACES[SLOPE_REF] = ('container', 'flora_stoneflower_01', 'vf2420', '19,-4', "Azura's Coast Region", '2390 1207 1718',
                     '158038 -31561 1718')
PLACES[HEAD_REF] = ('container', 'flora_kreshweed_01', 'vf2420', '19,-4', "Azura's Coast Region", '3305 1138 2078',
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


class HolamayanTests(unittest.TestCase):
    """Rung 30 as a waypoint entry (quests/main/from_milo_freed_to_holamayan): from the save milo_freed, to Blatta
    Hateria on the East Docks (walked), her words with the player who wants to go fishing
    (A2_4_Milo_hola_go 1), her boat by her Travel service (the menu's own row, fare and arrival), Vevrana Aryon's
    greeting at the dock (A2_4_MiloGone 22), up to the head of the path (run, over the map border), the rests until the
    hour before dawn and the clock to dawn, the portal's door used while its shield stands open, kept over holamayan."""

    SAVED = {'map': CANTON_MAP,
             'journal': dict(MiloFreedTests.SAVED['journal'], A2_4_MiloGone=20),
             'items': dict(MiloFreedTests.SAVED['items'], gold_001=saved_gold(HOLAMAYAN), sc_ondusisunhinging=0, p_invisibility_e=0,
                           p_invisibility_s=0)}

    def run_hola(self, **kw):
        kw.setdefault('talks', HOLA_TALKS)
        return HolamayanRun(quest=HOLAMAYAN, total=HOLAMAYAN_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails
    assertFailsOutside = MiloFreedTests.assertFailsOutside

    def test_the_waypoint_starts_where_the_freed_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(HOLAMAYAN)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'milo_freed', 'from': FREED})
        self.assertEqual(e['header']['saves'], ['holamayan'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (HOLAMAYAN + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[HOLAMAYAN]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), HOLAMAYAN_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_milo_freed.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_milo_freed.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        texts = [t for _, t in steps]
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['link:know_you', 'link:go_fishing', 'choice:1', 'service:travel', 'goodbye'])
        # the ride: her Travel row, the menu listed, its row ridden, the arrival's map; never a teleport to the island
        ride = [t for t in texts if t.startswith(('dbg autodialogue guided service:', 'dbg travel', 'waitfor map vf'))]
        self.assertEqual(ride, ['dbg autodialogue guided service:travel', 'dbg travel status', 'dbg travel ride 1',
                                'waitfor map vf2419 timeout 300'])
        self.assertFalse([t for t in texts if t.startswith(('dbg tp', 'dbg time ', 'dbg wait', 'coc ', 'coe '))])
        # the rests: an hour each by the rest window, until the hour before dawn; then the clock to dawn, before the
        # portal's door is used; a level-up the rests open is played, not stopped on
        self.assertIn('on levelup call quests/main/seg_levelup_due', texts)
        rest = texts.index('dbg rest 1')
        self.assertTrue(texts[rest - 6].startswith('until line ") 6 a.m.; " tries '))
        self.assertLess(rest, texts.index('waitfor clock 07:00 timeout 150'))
        self.assertLess(texts.index('waitfor clock 07:00 timeout 150'), road_step(texts, 'interact', PORTAL_REF))
        # Blatta Hateria and Vevrana Aryon walked to with the use key once the player stands in their scene
        for ref in (294907, VEVRANA_REF):
            self.assertIn('dbg interact ref %d walk path' % ref, texts)
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: no teleport left; the docks walked, the path run in three legs (the shore,
        # the slope over the map border, the plateau's edge), before the rests; the Levitation potion kept
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \d+ (auto|tp)', t)])
        self.assertIn('dbg goto ref 294907 walk path', texts)
        runs = [int(re.match(r'^dbg goto ref (\d+) run path$', t).group(1)) for t in texts
                if re.match(r'^dbg goto ref \d+ run path$', t)]
        self.assertEqual(runs, [SHORE_REF, SLOPE_REF, HEAD_REF])
        self.assertLess(texts.index('dbg goto ref %d run path' % HEAD_REF), rest)
        self.assertFalse([t for t in texts if 'p_levitation' in t])
        e = ml.Library(ROOT).get(HOLAMAYAN)
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')

    def test_the_rung_passes_by_boat_and_at_dawn(self):
        v, line = judge(self.run_hola())
        self.assertEqual(line, held_by([], 'the road 5 legs, 5 without a teleport; services '
                               'used: boat (Travel to Azura\'s Coast Region, %d gold); hours passed by rests: twilight '
                               '(7 rests to 6 a.m., the clock to 07:00)' % BOAT_FARE), '\n'.join(v.lines()))
        # the run's second leg crosses from the dock's map to the portal's by the engine's handoff
        self.assertTrue(any('map border: vf2419 to vf2420' in x for x in self.run_hola()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('blatta', rung), rungs)
            self.assertIn(('vevrana', rung), rungs)
        self.assertIn(('holakept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'link:know you: topic "know you", INFO entry 1729619450435728325',
            'link:go fishing: topic "go fishing", INFO entry 2403323401419630561',
            'choice:1: topic "go fishing", INFO entry 2819428756258831443'])
        js = v.as_json()
        self.assertEqual(js['rides'], [{'stage': 'boat', 'destination': 'Azura\'s Coast Region', 'paid': BOAT_FARE}])
        self.assertEqual(js['hours'], [{'stage': 'twilight', 'by': 'rest', 'count': 7, 'until': '6 a.m.',
                                        'clock': '07:00'}])

    def test_a_level_up_the_rests_open_is_played(self):
        v, line = judge(self.run_hola(due=3))
        self.assertIn('level-ups played: twilight (level 4)', line, '\n'.join(v.lines()))
        self.assertTrue(line.startswith(held_by([], '')), line)
        self.assertIn('event levelup in stage twilight: handler quests/main/seg_levelup_due.awdbg', v.lines())

    def test_a_slope_the_run_cannot_climb_fails_the_path(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a run never takes the teleport; where it stops four times, the path fails
        lines = self.run_hola(change={('dbg goto ref %d run path' % SLOPE_REF, i): {
            'out': goto(SLOPE_REF, 'failed: blocked')} for i in range(1, 5)})
        self.assertFails(lines, 2, 'path', 'goto: done: failed: blocked')

    def test_the_docks_walk_that_stops_fails_the_docks(self):
        lines = self.run_hola(change={('dbg goto ref 294907 walk path', i): {
            'out': goto(294907, 'failed: no route')} for i in range(1, 5)})
        self.assertFails(lines, 2, 'docks', 'goto: done: failed: no route')

    def test_her_travel_refused_fails_the_boat(self):
        refused = ['Autodialogue: guided, 1 step: service:travel',
                   'Autodialogue: conversation open (Blatta Hateria), generation 2',
                   'Autodialogue: done: FAILED step 1/1 service:travel: WRONG OUTCOME: refused by the speaker\'s '
                   'Service Refusal, INFO entry 12930289901453217560']
        lines = self.run_hola(change={('dbg autodialogue guided service:travel', 1): {'out': refused}})
        self.assertFailsOutside(lines, 'boat', 'step failed: waitfor line "Autodialogue: done: OK"',
                                'WRONG OUTCOME: refused by the speaker\'s Service Refusal')

    def test_a_ride_without_its_fare_fails_the_boat(self):
        free = [BOAT_RIDE.replace('%d gold paid' % BOAT_FARE, '0 gold paid')]
        lines = self.run_hola(change={('dbg travel ride 1', 1): {'out': free}})
        self.assertFailsOutside(lines, 'boat', 'the fare paid is not the row\'s price (%d gold)' % BOAT_FARE)

    # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a ride is played only with its fare paid from the player's gold
    TOWN_OPEN = 'travel: open: Silt Strider: Blatta Hateria, 1 destination, gold 300, row 1 selected'
    TOWN_ROW = 'travel: row 1: "Azura\'s Coast Region" (silt strider)'
    TOWN_RIDE = 'travel: ride: done: "Azura\'s Coast Region" (silt strider): the arrival loads'

    def test_a_row_priced_at_nothing_is_a_teleport(self):
        free_row = BOAT_ROW.replace('%d gold' % BOAT_FARE, '0 gold')
        status = ['travel: open: Travel: Blatta Hateria, 1 destination, gold 300, row 1 selected', free_row,
                  'travel: row 2: Cancel']
        free = BOAT_RIDE.replace('%d gold paid' % BOAT_FARE, '0 gold paid')
        lines = self.run_hola(change={('dbg travel status', 1): {'out': status}, ('dbg travel ride 1', 1): {'out': [free]}})
        self.assertIn(free_row, lines)
        v, line = judge(lines)
        self.assertEqual(line, held_by([bypass('boat', 'teleport', None, 'a ride with its fare')],
                                       'the road 5 legs, 5 without a teleport; hours passed by rests: twilight (7 rests '
                                       'to 6 a.m., the clock to 07:00)'), '\n'.join(v.lines()))
        self.assertEqual(v.as_json()['rides'], [])
        self.assertEqual(v.result(), 'INTERVENED')

    def test_the_town_table_ride_is_a_teleport(self):
        # BALMORA-STRIDER-TOWN-TABLE-ONLY-75: the old fixed list takes no fare and loads the town; until the speaker's own
        # rows are there, its ride is not a played ride
        lines = self.run_hola(change={('dbg travel status', 1): {'out': [self.TOWN_OPEN, self.TOWN_ROW,
                                                                         'travel: row 2: Cancel']},
                                      ('dbg travel ride 1', 1): {'out': [self.TOWN_RIDE]}})
        v, line = judge(lines)
        self.assertEqual(line, held_by([bypass('boat', 'teleport', None, 'blatta hateria\'s own travel rows')],
                                       'the road 5 legs, 5 without a teleport; hours passed by rests: twilight (7 rests '
                                       'to 6 a.m., the clock to 07:00)'), '\n'.join(v.lines()))
        self.assertEqual(v.result(), 'INTERVENED')
        # the town table's ride still has to be the stage's row, and to arrive
        other = self.TOWN_RIDE.replace('Azura\'s Coast Region', 'Seyda Neen')
        lines = self.run_hola(change={('dbg travel status', 1): {'out': [self.TOWN_OPEN, self.TOWN_ROW,
                                                                         'travel: row 2: Cancel']},
                                      ('dbg travel ride 1', 1): {'out': [other]}})
        self.assertFailsOutside(lines, 'boat', 'the ride was not the row "Azura\'s Coast Region"')

    def test_her_greeting_without_its_index_fails_rung_5(self):
        said = ['interact: start: person vevrana aryon, reference %d, base, Exterior cell 19,-5 at global 160324 '
                '-35966 99; by auto, over the path grid' % VEVRANA_REF,
                'interact: done: dialogue opened: vevrana aryon (Vevrana Aryon, disposition 50); at map vf2419, '
                'Exterior, cell 19,-5 (Azura\'s Coast Region), local 4676 4995 99, global 160324 -35966 99, facing N; '
                'full gameplay; route straight']
        lines = self.run_hola(change={('dbg interact ref %d walk path' % VEVRANA_REF, 1): {
            'out': said, 'game': {'journal': {'A2_4_MiloGone': 20}}}})
        self.assertFails(lines, 5, 'vevrana', 'no A2_4_MiloGone index 22 set by the greeting')

    def test_a_rest_the_window_refuses_fails_the_hours(self):
        # the head of the path where the window would offer only Wait (aw_wait.c debug_start): the script goes on,
        # the verdict does not
        refused = ['dbg rest: REFUSED: you may not rest here (the window offers only Wait here: dbg wait waits)']
        lines = self.run_hola(change={('dbg rest 1', 3): {'out': refused}})
        self.assertFailsOutside(lines, 'twilight', 'a rest refused: dbg rest: REFUSED: you may not rest here')

    def test_rests_that_never_reach_the_hour_fail_the_hours(self):
        stuck = ['dbg rest: after: health 80/80, magicka 40/40, fatigue 160/200; stopped after 0 of 1 hours; now 18 '
                 'Last Seed (Day 4) 3 a.m.; 1 frame, 0 of them asleep (GetPCSleep 1)',
                 'dbg rest: OK (kind: full gameplay: the rest window\'s own code, its clicks skipped)']
        lines = self.run_hola(change={('dbg rest 1', k): {'out': stuck} for k in range(1, 25)})
        self.assertFailsOutside(lines, 'twilight', 'step failed: end', 'tries 24: not true after 24 tries',
                                '24 rests, the last ending 18 Last Seed (Day 4) 3 a.m.')

    def test_a_clock_that_never_reaches_dawn_fails_the_hours(self):
        self.assertFailsOutside(self.run_hola(held=True), 'twilight', 'step failed: waitfor clock 07:00 timeout 150',
                                '7 rests, the last ending')

    def test_the_portal_the_walk_does_not_reach_fails_its_leg(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_hola(flown=(PORTAL_REF,)), 2, 'portal',
                         'interact: done: failed: not reached: reference %d' % PORTAL_REF)

    def test_the_lost_prophecies_not_at_22_after_the_load_fail_rung_9(self):
        lines = self.run_hola(change={('dbg quest A2_4_MiloGone', 1): {'out': [
            'Mehra Milo and the Lost Prophecies (A2_4_MiloGone): stage 20 now, active; 14 stages']}})
        self.assertFails(lines, 9, 'holakept', 'waitfor line "stage 22 now, active"')


PROPHECIES = 'quests/main/from_holamayan_to_prophecies'
PROPHECIES_STEPS = 78     # tools/macro_library.py expands it to that many steps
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


class ProphecyTests(unittest.TestCase):
    """Rung 31 as a waypoint entry (quests/main/from_holamayan_to_prophecies): from the save holamayan inside the
    monastery, Gilvas Barelo walked to and asked about the lost prophecies, its Continue (A2_4_MiloGone 50, then the
    entry 49, and the three copies), kept over prophecies."""

    SAVED = {'map': 'ri2b39324e8f',
             'journal': dict(HolamayanTests.SAVED['journal'], A2_4_MiloGone=22, A2_4_Milo_hola_go=1),
             'items': dict(HolamayanTests.SAVED['items'], gold_001=saved_gold(PROPHECIES))}

    def run_prophecies(self, **kw):
        kw.setdefault('talks', PROPHECY_TALKS)
        return ProphecyRun(quest=PROPHECIES, total=PROPHECIES_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_holamayan_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(PROPHECIES)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'holamayan', 'from': HOLAMAYAN})
        self.assertEqual(e['header']['saves'], ['prophecies'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (PROPHECIES + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[PROPHECIES]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), PROPHECIES_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_holamayan.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_holamayan.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # everything the holamayan save kept is kept again, with the stage moved to 50 and the copies carried
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_prophecies.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again - kept, {'assert journal A2_4_MiloGone = 50', 'assert item bk_thelostprophecy = 1',
                                        'assert item bk_thesevencurses = 1', "assert item bk_kagrenac'stools = 1"})
        self.assertEqual(kept - again, {'assert journal A2_4_MiloGone = 22'})
        texts = [t for _, t in steps]
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['topic:lost_prophecies', 'choice:1', 'goodbye'])
        self.assertFalse([t for t in texts if t.startswith(('dbg tp', 'dbg fight', 'coc ', 'coe ', 'journal ',
                                                            'player->additem', 'dbg quest A2_4_MiloGone '))])

    def test_the_rung_passes_with_the_copies_given(self):
        v, line = judge(self.run_prophecies())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 0 legs, 0 without a teleport',
                         '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('gilvas', rung), rungs)
        self.assertIn(('prophkept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'topic:lost prophecies: topic "lost prophecies", INFO entry 2503712409524725855',
            'choice:1: topic "lost prophecies", INFO entry 1989213207236428662'])

    def test_his_answer_without_a_copy_fails_rung_6(self):
        talks = PROPHECY_TALKS[:1] + (('lost prophecies', 1989213207236428662,
                                       a2_4('A2_4_MiloGone', 50, 'Gilvas Barelo spoke.') + COPIES[:2]),) + \
            PROPHECY_TALKS[2:]
        # the segment's own count of the copy stops the run there: the script's step, on the answer's rung
        self.assertFails(self.run_prophecies(talks=talks), 6, 'gilvas',
                         "step failed: assert item bk_kagrenac'stools = 1 (assert failed: bk_kagrenac'stools: 0 carried)")

    def test_his_answer_without_the_stage_fails_rung_7(self):
        talks = PROPHECY_TALKS[:1] + (('lost prophecies', 1989213207236428662,
                                       a2_4('A2_4_MiloGone', 49, 'Gilvas Barelo gave me a document.') + COPIES),) + \
            PROPHECY_TALKS[2:]
        self.assertFails(self.run_prophecies(talks=talks), 7, 'gilvas',
                         'step failed: waitfor journal A2_4_MiloGone = 50 timeout 10')

    def test_the_stage_lowered_to_49_after_the_load_fails_rung_9(self):
        lines = self.run_prophecies(change={('dbg quest A2_4_MiloGone', 1): {'out': [
            'Mehra Milo and the Lost Prophecies (A2_4_MiloGone): stage 49 now, active; 14 stages']}})
        self.assertFails(lines, 9, 'prophkept', 'waitfor line "stage 50 now, active"')


BACK = 'quests/main/from_prophecies_to_ebonheart_back'
BACK_STEPS = 174     # tools/macro_library.py expands it to that many steps (each until's body once)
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


class BackTests(unittest.TestCase):
    """Rung 32 as a waypoint entry (quests/main/from_prophecies_to_ebonheart_back): from the save prophecies, the
    waits in the monastery until dusk, out by its door, down to Vevrana Aryon (run, over the map border), her return to
    Vivec answered Yes, her boat to Ebonheart by her Travel service, kept over ebonheart_back."""

    SAVED = {'map': 'ri2b39324e8f',
             'journal': dict(ProphecyTests.SAVED['journal'], A2_4_MiloGone=50),
             'items': dict(ProphecyTests.SAVED['items'], gold_001=saved_gold(BACK), bk_thelostprophecy=1, bk_thesevencurses=1,
                           **{"bk_kagrenac'stools": 1})}

    def run_back(self, **kw):
        kw.setdefault('talks', BACK_TALKS)
        return BackRun(quest=BACK, total=BACK_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails
    assertFailsOutside = MiloFreedTests.assertFailsOutside

    def test_the_waypoint_starts_where_the_prophecies_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(BACK)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'prophecies', 'from': PROPHECIES})
        self.assertEqual(e['header']['saves'], ['ebonheart_back'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (BACK + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[BACK]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), BACK_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_prophecies.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_prophecies.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item')) and 'gold_001' not in t]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_ebonheart_back.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept, {'assert map vivec_city', 'assert map ri2b39324e8f'})
        texts = [t for _, t in steps]
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['link:return_to_vivec', 'choice:1', 'service:travel'])
        # the hours by the window's own Wait (the monastery forbids sleep), out only after the clock reached dusk; the
        # ride by the menu's own row; never a teleport to Ebonheart
        self.assertFalse([t for t in texts if t.startswith(('dbg rest', 'dbg tp', 'dbg time ', 'coc ', 'coe '))])
        self.assertLess(texts.index('waitfor clock 19:00 timeout 150'), road_step(texts, 'interact', EXIT_REF))
        self.assertIn('dbg interact ref %d walk path' % VEVRANA_REF, texts)
        ride = [t for t in texts if t.startswith(('dbg autodialogue guided service:', 'dbg travel', 'waitfor map viv'))]
        self.assertEqual(ride, ['dbg autodialogue guided service:travel', 'dbg travel status', 'dbg travel ride 1',
                                'waitfor map vivec_city timeout 300'])
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: no teleport left; the dock run in four legs, rung 30's way up run back (the
        # plateau's edge, the slope, the west shore over the map border, Vevrana Aryon), after the door out
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \d+ (auto|tp)', t)])
        runs = [int(re.match(r'^dbg goto ref (\d+) run path$', t).group(1)) for t in texts
                if re.match(r'^dbg goto ref \d+ run path$', t)]
        self.assertEqual(runs, [HEAD_REF, SLOPE_REF, SHORE_REF, VEVRANA_REF])
        self.assertLess(road_step(texts, 'interact', EXIT_REF), texts.index('dbg goto ref %d run path' % HEAD_REF))
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')

    def test_the_rung_passes_out_at_dusk_and_by_boat(self):
        lines = self.run_back()
        v, line = judge(lines)
        self.assertEqual(line, held_by([], 'the road 5 legs, 5 without a teleport; services '
                               'used: boat (Travel to Ebonheart, %d gold); hours passed by waits: dusk (10 waits to 6 '
                               'p.m., the clock to 19:00)' % BACK_FARE), '\n'.join(v.lines()))
        # the run's third leg crosses from the portal's map to the dock's by the engine's handoff
        self.assertTrue(any('map border: vf2420 to vf2419' in x for x in lines))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 8):
            self.assertIn(('vevrana', rung), rungs)
        self.assertIn(('backkept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'link:return to vivec: topic "return to Vivec", INFO entry 4809240791970322821',
            'choice:1: topic "return to Vivec", INFO entry 2799136892859529576'])
        js = v.as_json()
        self.assertEqual(js['rides'], [{'stage': 'boat', 'destination': 'Ebonheart', 'paid': BACK_FARE}])
        self.assertEqual(js['hours'], [{'stage': 'dusk', 'by': 'wait', 'count': 10, 'until': '6 p.m.',
                                        'clock': '19:00'}])

    def test_a_rest_in_the_monastery_fails_the_hours(self):
        rested = ['dbg rest 1: resting 1 hour from 17 Last Seed (Day 3) 8 a.m.; before: health 80/80, magicka 40/40, '
                  'fatigue 150/200',
                  'dbg rest: after: health 80/80, magicka 40/40, fatigue 160/200; 1 of 1 hours passed; now 17 Last '
                  'Seed (Day 3) 9 a.m.; 30 frames, 30 of them asleep (GetPCSleep 1)',
                  'dbg rest: OK (kind: full gameplay: the rest window\'s own code, its clicks skipped)',
                  # (the wait's own lines after it, so the loop goes on to the hour)
                  'dbg wait: after: health 80/80, magicka 40/40, fatigue 160/200; 1 of 1 hours passed; now 17 Last '
                  'Seed (Day 3) 9 a.m.; 30 frames, 0 of them asleep (GetPCSleep 1)',
                  'dbg wait: OK (kind: full gameplay: the rest window\'s own code, its clicks skipped)']
        lines = self.run_back(change={('dbg wait 1', 1): {'out': rested}})
        self.assertFailsOutside(lines, 'dusk', 'a dbg rest in a stage whose hours pass by dbg wait')

    def test_a_wait_the_window_refuses_fails_the_hours(self):
        refused = ['dbg wait: REFUSED: You cannot rest with enemies nearby.']
        lines = self.run_back(change={('dbg wait 1', 2): {'out': refused}})
        self.assertFailsOutside(lines, 'dusk', 'a wait refused: dbg wait: REFUSED: You cannot rest with enemies')

    def test_a_clock_that_never_reaches_dusk_fails_the_hours(self):
        self.assertFailsOutside(self.run_back(held=True), 'dusk', 'step failed: waitfor clock 19:00 timeout 150',
                                '10 waits, the last ending')

    def test_the_door_out_the_walk_does_not_reach_fails_its_leg(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_back(flown=(EXIT_REF,)), 2, 'exit',
                         'interact: done: failed: not reached: reference %d' % EXIT_REF)

    def test_a_slope_the_run_cannot_go_down_fails_the_dock(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a run never takes the teleport; where it stops four times, the dock fails
        lines = self.run_back(change={('dbg goto ref %d run path' % SHORE_REF, i): {
            'out': goto(SHORE_REF, 'failed: blocked')} for i in range(1, 5)})
        self.assertFails(lines, 2, 'dock', 'goto: done: failed: blocked')

    def test_a_ride_to_somewhere_else_fails_the_boat(self):
        lines = self.run_back(change={('dbg travel ride 1', 1): {'out': [BOAT_RIDE]}})
        self.assertFailsOutside(lines, 'boat', 'the ride was not the row "Ebonheart"')

    def test_the_lost_prophecies_not_at_50_after_the_load_fail_rung_9(self):
        lines = self.run_back(change={('dbg quest A2_4_MiloGone', 1): {'out': [
            'Mehra Milo and the Lost Prophecies (A2_4_MiloGone): stage 22 now, active; 14 stages']}})
        self.assertFails(lines, 9, 'backkept', 'waitfor line "stage 50 now, active"')


TOLD = 'quests/main/from_ebonheart_back_to_prophecies_told'
TOLD_STEPS = 281     # tools/macro_library.py expands it to that many steps (each until's body once)
# the rooms of the way north as the build ships them (tools/quest_ladder.py room_map), and its doors (Morrowind.esm;
# the image's door banks): the door's object, the map it stands in, its place there, the map behind it and the arrival
ROOMS['vqi008'] = 'Vivec, Foreign Quarter Plaza'
ROOMS['vqi013'] = 'Vivec, Guild of Mages'
ROOMS['ride87a1e2dc'] = 'Ald-ruhn, Guild of Mages'
CANTON_TOP, PLAZA_DOOR, GUILD_EXIT, YURT_DOOR = 466163, 466268, 183484, 129902
FLACASSIA_REF, NAVAM_REF = 214969, 8161
TOLD_DOORS = {
    CANTON_TOP: ('Ex_V_cantondoor_01', CANTON_MAP, '3840 2176 3452', 'vqi008',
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
PLACES[NAVAM_REF] = ('person', 'navam veran', 'vf0801', '-3,6', 'Ashlands Region', '6921 5618 2775',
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


class ToldTests(unittest.TestCase):
    """Rung 33 as a waypoint entry (quests/main/from_ebonheart_back_to_prophecies_told): from the save ebonheart_back, up
    to the Foreign Quarter's Plaza (two runs to the start of Vivec's path grid and the walk up, since v0.0.75), across it
    to the Mages Guild (walked), the guild guide's Travel service to Ald-ruhn (her own row, fare and arrival), out of
    that guild (walked), a run over the map border to the caravaner, his silt strider to Khuul, a run from Khuul over the
    map borders to the Wise Woman's yurt's door and the door (since v0.0.75; up to v0.0.74 three declared teleports),
    Nibani Maesa told of the lost prophecies (A2_6_Incarnate 1), kept over prophecies_told."""

    SAVED = {'map': CANTON_MAP, 'journal': dict(BackTests.SAVED['journal']), 'items': dict(BackTests.SAVED['items'], gold_001=saved_gold(TOLD))}

    def run_told(self, **kw):
        kw.setdefault('talks', TOLD_TALKS)
        return ToldRun(quest=TOLD, total=TOLD_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails
    assertFailsOutside = MiloFreedTests.assertFailsOutside

    def test_the_waypoint_starts_where_the_back_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(TOLD)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'ebonheart_back', 'from': BACK})
        self.assertEqual(e['header']['saves'], ['prophecies_told'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (TOLD + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[TOLD]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), TOLD_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_ebonheart_back.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_ebonheart_back.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item')) and 'gold_001' not in t]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_prophecies_told.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept, {'assert map vivec_city', 'assert map rieaf921f000',
                                        'assert journal A2_6_Incarnate = 1'})
        texts = [t for _, t in steps]
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['service:travel', 'service:travel', 'link:lost_prophecies', 'goodbye'])
        # the two rides by the menus' own rows, named by their destinations; never a teleport to a town, a rest or a
        # wait on the way
        ride = [t for t in texts if t.startswith(('dbg autodialogue guided service:', 'dbg travel', 'waitfor map ride',
                                                  'waitfor map vf0267'))]
        self.assertEqual(ride, TOLD_RIDES)
        self.assertFalse([t for t in texts if t.startswith(('dbg tp', 'dbg time ', 'dbg rest', 'dbg wait', 'coc ',
                                                            'coe '))])
        # the guide and the caravaner are each walked up to and used in their own stage, before their Travel row
        travel = [i for i, t in enumerate(texts) if t == 'dbg autodialogue guided service:travel']
        self.assertLess(texts.index('dbg interact ref %d walk path' % FLACASSIA_REF), travel[0])
        self.assertLess(travel[0], texts.index('dbg interact ref %d walk path' % NAVAM_REF))
        self.assertLess(texts.index('dbg interact ref %d walk path' % NAVAM_REF), travel[1])
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): no leg teleports; the canton's road is two runs to the start
        # of Vivec's path grid and the walk up to the canton top's door, the caravaner and the yurt's door are run to
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        runs = [int(t.split()[3]) for t in texts if re.match(r'^dbg (goto|interact) ref \d+ run path$', t)]
        self.assertEqual(runs, [MEADOW_REF, KANET_REF, NAVAM_REF, YURT_DOOR])
        self.assertLess(texts.index('dbg goto ref %d run path' % KANET_REF),
                        texts.index('dbg interact ref %d walk path' % CANTON_TOP))
        self.assertLess(texts.index('dbg goto ref %d run path' % YURT_DOOR),
                        texts.index('dbg interact ref %d walk path' % YURT_DOOR))
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')

    def test_the_rung_passes_by_the_guide_and_the_strider(self):
        v, line = judge(self.run_told())
        guide, strider = ride('flacassia fauseius', 10, TOLD), ride('navam veran', 23, TOLD)
        self.assertEqual(line, held_by([], 'the road 8 legs, 8 without a teleport; services '
                               'used: guide (Travel to Ald-ruhn, Guild of Mages, %d gold), strider (Travel to Khuul, %d '
                               'gold)' % (guide, strider)), '\n'.join(v.lines()))
        lines = self.run_told()
        self.assertTrue(any('map border: vf0877 to vf0801 by the engine\'s handoff' in x for x in lines))
        self.assertTrue(any('map border: vf0267 to vf0747 by the engine\'s handoff' in x for x in lines))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('nibani', rung), rungs)
        self.assertIn(('toldkept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'link:lost prophecies: topic "lost prophecies", INFO entry 1756732638309928813'])
        js = v.as_json()
        self.assertEqual(js['rides'], [{'stage': 'guide', 'destination': 'Ald-ruhn, Guild of Mages', 'paid': guide},
                                       {'stage': 'strider', 'destination': 'Khuul', 'paid': strider}])
        said = [t for s, r, ok, t in v.report if s == 'strider' and ok]
        self.assertTrue(said and 'waitfor alive "navam veran"' in said[0] and 'dialogue opened: navam veran' in said[0],
                        said)

    def test_the_guide_refused_fails_the_guide(self):
        refused = ['Autodialogue: guided, 1 step: service:travel',
                   'Autodialogue: conversation open (Flacassia Fauseius), generation 2',
                   'Autodialogue: done: FAILED step 1/1 service:travel: WRONG OUTCOME: refused by the speaker\'s '
                   'Service Refusal, INFO entry 2890220726556429297']
        lines = self.run_told(change={('dbg autodialogue guided service:travel', 1): {'out': refused}})
        self.assertFailsOutside(lines, 'guide', 'step failed: waitfor line "Autodialogue: done: OK"',
                                'WRONG OUTCOME: refused by the speaker\'s Service Refusal')

    def test_a_ride_to_another_hall_fails_the_guide(self):
        other = ['travel: ride: done: "Balmora, Guild of Mages" (map bmmages), 10 gold paid, 0 hours: the arrival loads']
        lines = self.run_told(change={('dbg travel ride ald-ruhn guild of mages', 1): {'out': other}})
        self.assertFailsOutside(lines, 'guide', 'the ride was not the row "Ald-ruhn, Guild of Mages"')

    def test_a_ride_whose_speaker_no_use_opened_fails_the_strider(self):
        # the caravaner's window not opened by the stage's own use (its done line gone): the walk up to him is the
        # travel stage's own, so the stage fails though the menu was ridden
        lines = [t for t in self.run_told() if not t.startswith('interact: done: dialogue opened: navam veran')]
        self.assertFailsOutside(lines, 'strider', 'the use did not open navam veran\'s window: no interact done line')

    def test_the_plaza_door_the_walk_does_not_reach_fails_its_leg(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_told(flown=(PLAZA_DOOR,)), 2, 'plaza',
                         'interact: done: failed: not reached: reference %d' % PLAZA_DOOR)

    def test_the_guild_door_out_the_walk_does_not_reach_fails_its_leg(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_told(flown=(GUILD_EXIT,)), 2, 'guildexit',
                         'interact: done: failed: not reached: reference %d' % GUILD_EXIT)

    def test_the_canton_top_the_walk_does_not_reach_fails_the_canton(self):
        # since v0.0.75 the canton's top is walked to from the start of Vivec's path grid, never the teleport
        self.assertFails(self.run_told(flown=(CANTON_TOP,)), 2, 'canton',
                         'interact: done: failed: not reached: reference %d' % CANTON_TOP)

    def test_a_boulder_the_run_cannot_pass_fails_the_canton(self):
        lines = self.run_told(change={('dbg goto ref %d run path' % MEADOW_REF, i): {
            'out': goto(MEADOW_REF, 'failed: blocked')} for i in range(1, 5)})
        self.assertFails(lines, 2, 'canton', 'goto: done: failed: blocked')

    def test_the_run_to_the_camp_that_stops_fails_the_camp(self):
        lines = self.run_told(change={('dbg goto ref %d run path' % YURT_DOOR, i): {
            'out': goto(YURT_DOOR, 'failed: blocked')} for i in range(1, 5)})
        self.assertFails(lines, 2, 'camp', 'goto: done: failed: blocked')

    def test_the_prophecies_told_without_the_reputation_fail_rung_6(self):
        talks = (('lost prophecies', 1756732638309928813, TOLD_TALKS[0][2][1:]),) + TOLD_TALKS[1:]
        self.assertFails(self.run_told(talks=talks), 6, 'nibani', 'no Event line for the reputation raised')

    def test_the_incarnate_not_at_1_after_the_load_fails_rung_9(self):
        lines = self.run_told(change={('dbg quest A2_6_Incarnate', 1): {'out': [
            'The Path of the Incarnate (A2_6_Incarnate): stage 0 now, active; 24 stages']}})
        self.assertFails(lines, 9, 'toldkept', 'waitfor line "stage 1 now, active"')


KOGORUHN = 'quests/main/from_prophecies_told_to_kogoruhn_orders'
KOGORUHN_STEPS = 180   # tools/macro_library.py expands it to that many steps (each until's body once)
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


class KogoruhnTests(unittest.TestCase):
    """Rung 34 as a waypoint entry (quests/main/from_prophecies_told_to_kogoruhn_orders): from the save
    prophecies_told, two days waited out in the Wise Woman's yurt by the rest window's own Wait, Nibani Maesa's script
    reading each new day, her judgement (A2_6_Incarnate 5), out of her yurt and across the camp to Sul-Matuul (every leg
    walked), his third trial (A2_6_Incarnate 10), kept over kogoruhn_orders."""

    SAVED = {'map': 'rieaf921f000', 'journal': dict(ToldTests.SAVED['journal'], A2_6_Incarnate=1),
             'items': dict(ToldTests.SAVED['items'], gold_001=saved_gold(KOGORUHN))}

    def run_kog(self, **kw):
        kw.setdefault('talks', KOGORUHN_TALKS)
        return KogoruhnRun(quest=KOGORUHN, total=KOGORUHN_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails
    assertFailsOutside = MiloFreedTests.assertFailsOutside

    def test_the_waypoint_starts_where_the_told_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(KOGORUHN)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'prophecies_told', 'from': TOLD})
        self.assertEqual(e['header']['saves'], ['kogoruhn_orders'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (KOGORUHN + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[KOGORUHN]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), KOGORUHN_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_prophecies_told.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_prophecies_told.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_kogoruhn_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept, {'assert map rieaf921f000', 'assert map ridb50846d67',
                                        'assert journal A2_6_Incarnate = 1', 'assert journal A2_6_Incarnate = 10'})
        texts = [t for _, t in steps]
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['link:my_judgement', 'choice:1', 'choice:1', 'goodbye',
                                 'link:third_trial', 'choice:1', 'choice:1', 'goodbye'])
        # the days pass by two waits of a day each, the window's own, her script read before and after each; never a
        # rest (the yurt forbids sleep), a clock set, a teleport or a journal set
        self.assertEqual([t for t in texts if t.startswith(('dbg wait', 'dbg rest'))], ['dbg wait 24', 'dbg wait 24'])
        self.assertEqual(texts.count(GETLOCAL_NIBANI), 3)
        waits = [i for i, t in enumerate(texts) if t == 'dbg wait 24']
        reads = [i for i, t in enumerate(texts) if t == GETLOCAL_NIBANI]
        self.assertTrue(reads[0] < waits[0] < reads[1] < waits[1] < reads[2], (reads, waits))
        self.assertFalse([t for t in texts if t.startswith(('dbg tp', 'dbg time ', 'coc ', 'coe ', 'journal ',
                                                            'setjournalindex '))])
        # the judgement after the days, in the stage after them; every leg across the camp walked
        self.assertLess(reads[2], texts.index('dbg autodialogue guided link:my_judgement'))
        self.assertIn('dbg goto ref %d walk path' % ASHKHAN_DOOR, texts)
        self.assertIn('dbg goto ref %d walk path' % SUL_MATUUL_REF, texts)
        self.assertNotIn('dbg goto ref %d auto path' % SUL_MATUUL_REF, texts)

    def test_the_rung_passes_by_the_days_the_judgement_and_the_trial(self):
        v, line = judge(self.run_kog())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 3 legs, 3 without a teleport; hours '
                               'passed by waits: moons (2 waits over 2 day changes)', '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('judgement', rung), rungs)
            self.assertIn(('trial', rung), rungs)
        self.assertIn(('trialkept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'link:my judgement: topic "My judgement", INFO entry 2300511018106117836',
            'choice:1: topic "My judgement", INFO entry 2528812312292411884',
            'choice:1: topic "My judgement", INFO entry 2252210634255823777',
            'link:third trial: topic "Third trial", INFO entry 6083324482612425094',
            'choice:1: topic "Third trial", INFO entry 24551220402436128428',
            'choice:1: topic "Third trial", INFO entry 3220269021649926963'])
        said = [t for s, r, ok, t in v.report if s == 'moons' and ok]
        self.assertTrue(said and '2 waits by the rest window\'s own code' in said[0] and
                        'NibaniMaesa on reference 130071 saw each day: local 0 18 -> 19 -> 20' in said[0], said)

    def test_a_wait_that_crosses_no_midnight_fails_the_moons(self):
        same = ['dbg wait 24: waiting 24 hours from 19 Last Seed (Day 5) 10 a.m.; before: health 80/80, magicka 40/40, '
                'fatigue 150/200',
                'rest: ended: a full wait of 24 hours; at map rieaf921f000, Interior, cell "Urshilaku Camp, Wise '
                'Woman\'s Yurt", local 40 210 -150, facing E',
                'dbg wait: after: health 80/80, magicka 40/40, fatigue 200/200; 24 of 24 hours passed; now 19 Last Seed '
                '(Day 5) 11 a.m.; 720 frames, 0 of them asleep (GetPCSleep 1)',
                'sleep scripts: WakeUpPC 0, placements 0 during the hours',
                'dbg wait: OK (kind: full gameplay: the rest window\'s own code, its clicks skipped)']
        lines = self.run_kog(change={('dbg wait 24', 2): {'out': same}})
        self.assertFailsOutside(lines, 'moons', 'the waits passed 1 day change, not 2')

    def test_her_script_not_seeing_the_day_fails_the_moons(self):
        stale = ['dbg mwscript call getlocal: ref %d script NibaniMaesa (row 412, 3 locals), local 0 = 19 (19)'
                 % NIBANI_REF]
        lines = self.run_kog(change={(GETLOCAL_NIBANI, 3): {'out': stale}})
        self.assertFailsOutside(lines, 'moons', 'NibaniMaesa\'s day did not change over wait 2 of 2: local 0 = 19 '
                                                'before and after')

    def test_her_script_not_read_fails_the_moons(self):
        lines = self.run_kog(change={(GETLOCAL_NIBANI, 2): {'out': [
            'dbg mwscript call getlocal: no script local on reference %d' % NIBANI_REF]}})
        self.assertFailsOutside(lines, 'moons', 'the script\'s day was not read: dbg mwscript call getlocal: no script '
                                                'local on reference 130071')

    def test_a_wait_the_window_refuses_fails_the_moons(self):
        refused = ['dbg wait: REFUSED: You cannot rest with enemies nearby.']
        lines = self.run_kog(change={('dbg wait 24', 1): {'out': refused}})
        self.assertFailsOutside(lines, 'moons', 'a wait refused: dbg wait: REFUSED: You cannot rest with enemies')

    def test_her_judgement_before_the_days_fails_rung_4(self):
        # no day passed in her sight (the waits' lines kept): her greeting turns the player away, no judgement to follow
        lines = self.run_kog(days=-5)
        self.assertFails(lines, 4, 'judgement', 'no OK line for link:my judgement')
        self.assertTrue([t for t in lines if t.startswith('Autodialogue: done: FAILED step 1/1 link:my_judgement: NOT '
                                                          'FOUND')])

    def test_the_trial_without_its_journal_fails_rung_7(self):
        talks = KOGORUHN_TALKS[:6] + (('Third trial', 3220269021649926963, []),) + KOGORUHN_TALKS[7:]
        self.assertFails(self.run_kog(talks=talks), 7, 'trial', 'step failed: waitfor journal A2_6_Incarnate = 10')

    def test_the_ashkhan_door_the_walk_does_not_reach_fails_its_leg(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_kog(flown=(ASHKHAN_DOOR,)), 2, 'ashkhan',
                         'interact: done: failed: not reached: reference %d' % ASHKHAN_DOOR)

    def test_the_incarnate_not_at_10_after_the_load_fails_rung_9(self):
        lines = self.run_kog(change={('dbg quest A2_6_Incarnate', 1): {'out': [
            'The Path of the Incarnate (A2_6_Incarnate): stage 5 now, active; 24 stages']}})
        self.assertFails(lines, 9, 'trialkept', 'waitfor line "stage 10 now, active"')


TOKENS = 'quests/main/from_kogoruhn_orders_to_kogoruhn_cup'
TOKENS_STEPS = 317   # tools/macro_library.py expands it to that many steps (each until's body once); 136 up to
                     # v0.0.74, its one teleported leg from the camp, 243 before the potions were bought in it
# the ruins of Kogoruhn (Morrowind.esm): the door of the Dome of Pollock's Eve in cell 0,14 (frame vf1050), Dagoth Girer
# inside and the two tokens beside him
POLLOCK = 'ri6560f30638'
ROOMS[POLLOCK] = "Kogoruhn, Dome of Pollock's Eve"
POLLOCK_DOOR, GIRER_REF, CUP_REF, WEEPINGS_REF = 129310, 381676, 381682, 381681
TOLD_DOORS[POLLOCK_DOOR] = ('in_strong_vaultdoor00', 'vf1050', '6170 5118 1472', POLLOCK,
                            'Interior, cell "Kogoruhn, Dome of Pollock\'s Eve", local 4096 3648 17344')
PLACES[POLLOCK_DOOR] = ('door', 'in_strong_vaultdoor00', 'vf1050', '0,14', 'Ashlands Region', '518 256 -144',
                        '6170 119806 1472')
# the road from the camp since v0.0.75 (Morrowind.esm): seven runs over the open world's map borders to plants and roots
# picked from the master's land (the camp's root over its path grid first), the eighth to the door over the ruins' path
# grid (local: the master less the map's centre, quartered)
KOGORUHN_ROAD = (129977, 297142, 297031, 296791, 296836, 296823, 296718)
PLACES.update({
    129977: ('container', 'tramaroot_02', 'vf0747', '-4,18', 'Ashlands Region', '980 -790 179', '-24752 148393 1227'),
    297142: ('container', 'flora_rm_scathecraw_01', 'vf0822', '-3,18', 'Ashlands Region', '163 -847 112',
             '-19828 148166 961'),
    297031: ('container', 'tramaroot_01', 'vf0894', '-2,17', 'Ashlands Region', '432 456 -179', '-10562 145182 820'),
    296791: ('container', 'flora_rm_scathecraw_01', 'vf0978', '-1,17', 'Ashlands Region', '47 -950 -124',
             '-3907 139561 1040'),
    296836: ('container', 'tramaroot_05', 'vf0977', '-1,16', 'Ashlands Region', '697 428 -123', '-1309 136882 1043'),
    296823: ('container', 'flora_rm_scathecraw_01', 'vf0977', '-1,16', 'Ashlands Region', '544 23 -82',
             '-1922 135258 1208'),
    296718: ('container', 'flora_rm_scathecraw_02', 'vf1051', '0,15', 'Ashlands Region', '378 154 -40',
             '5610 127590 1377')})
PLACES[GIRER_REF] = ('creature', 'dagoth girer', POLLOCK, None, None, '4318 4445 17257', None)
PLACES[CUP_REF] = ('item', 'misc_goblet_dagoth', POLLOCK, None, None, '3664 4009 17329', None)
PLACES[WEEPINGS_REF] = ('item', 'ingred_corprus_weepings_01', POLLOCK, None, None, '4069 4444 17255', None)
USES.update({CUP_REF: ['Event: Item added (id: misc_goblet_dagoth, count 1, now 1)'],
             WEEPINGS_REF: ['Event: Item added (id: ingred_corprus_weepings_01, count 1, now 1)']})


class TokensRun(KogoruhnRun):
    """KogoruhnRun on to Kogoruhn: the Ashkhan's yurt's door out and the camp's doors as CampRun has them (walked);
    Nibani Maesa's Barter page as MadeRun.barter has it (her Restore Health restocking); the door of the Dome of
    Pollock's Eve run to over the open world's map borders and used (FLOWN: none by default since v0.0.75, up to v0.0.74
    that door, by the teleport fallback); Dagoth Girer, who attacks on sight once walked to (or at once on arrival:
    EARLY); dbg fightallhostiles engages him (FOUGHT) and he is read dead after it (DIES); the cup and the weepings taken
    with the use key as any item."""

    def __init__(self, flown=(), fought=True, dies=True, early=False, **kw):
        super().__init__(flown=flown, **kw)
        self.fought, self.dies, self.early, self.dead = fought, dies, early, False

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
            return enemy + ['dbg fightallhostiles: OK: all enemies down after 48.0 s: 1 enemy, 1 killed, 0 failed: 33 '
                            'swings, 24 hits, 9 misses, 240 health dealt, 70 taken, 1 blocked, 1 heals; once']
        if text == 'dbg pos':
            return ['dbg pos: map %s, Interior, local 4210 4400 17257, facing E 090 P:0' % POLLOCK]
        return super().command(text, n)

    def condition(self, cond, out):
        c = re.sub(r' timeout [0-9.]+$', '', cond)
        if c in ('dead "dagoth girer"', 'alive "dagoth girer"'):
            seen = 'dagoth girer: %s' % ('dead (dead count 1)' if self.dead else 'alive (dead count 0)')
            return self.dead == c.startswith('dead '), seen
        return super().condition(cond, out)


class TokensTests(unittest.TestCase):
    """Rung 35 as a waypoint entry (quests/main/from_kogoruhn_orders_to_kogoruhn_cup): from the save kogoruhn_orders,
    out of the Ashkhan's yurt and across the camp to the Wise Woman's (walked), ten Standard Restore Health potions
    bought one by one from Nibani Maesa (since v0.0.75; up to v0.0.74 rung 36 gave them), out of her yurt and to
    Kogoruhn's Dome of Pollock's Eve (since v0.0.75 eight runs over the open world's map borders and the door used; up
    to v0.0.74 the declared teleport) and to Dagoth Girer inside, the ash ghoul fought to his death, the House Dagoth
    cup and the corprus weepings taken, kept over kogoruhn_cup."""

    # the eighth run's done line as a teleport would end it (the teleport fallback of an auto leg)
    TELEPORTED = ['goto: start: door in_strong_vaultdoor00, reference %d, base, Exterior cell 0,14 at global 6170 119806 '
                  '1472; by run over the path grid' % POLLOCK_DOOR,
                  'goto: done: reached: in_strong_vaultdoor00 faced, 40 from the eye (use reach 48); at map vf1050, '
                  'Exterior, cell 0,14 (Ashlands Region), local 518 256 -144, global 6170 119806 1472, facing N; '
                  'teleport-assisted; route teleport fallback (the target is in map vf1050)']

    SAVED = {'map': 'ridb50846d67', 'journal': dict(KogoruhnTests.SAVED['journal'], A2_6_Incarnate=10),
             'items': dict(KogoruhnTests.SAVED['items'], gold_001=saved_gold(TOKENS))}

    def run_tokens(self, **kw):
        kw.setdefault('talks', ((None, -1, []),))
        return TokensRun(quest=TOKENS, total=TOKENS_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails
    assertFailsOutside = MiloFreedTests.assertFailsOutside

    def test_the_waypoint_starts_where_the_trial_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(TOKENS)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'kogoruhn_orders', 'from': KOGORUHN})
        self.assertEqual(e['header']['saves'], ['kogoruhn_cup'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (TOKENS + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[TOKENS]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), TOKENS_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_kogoruhn_orders.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_kogoruhn_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_kogoruhn_cup.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept, {'assert map ridb50846d67', 'assert map %s' % POLLOCK,
                                        'assert item misc_goblet_dagoth = 1',
                                        'assert item ingred_corprus_weepings_01 = 1',
                                        'assert item p_restore_health_s >= 1'})
        texts = [t for _, t in steps]
        # no conversation but Nibani Maesa's goodbye, no item given or journal set: the potions bought on her page, the
        # tokens taken where they lie, after Dagoth Girer is read dead, each with the use key
        self.assertEqual([t for t in texts if t.startswith('dbg autodialogue')], ['dbg autodialogue guided goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ',
                                                                               'dbg give', 'aw_inventory give'))])
        dead = texts.index('waitfor dead "dagoth girer" timeout 30')
        self.assertLess(texts.index('dbg goto ref %d walk path' % GIRER_REF), dead)
        self.assertLess(dead, texts.index('dbg interact ref %d walk path' % CUP_REF))
        self.assertLess(texts.index('dbg interact ref %d walk path' % CUP_REF),
                        texts.index('dbg interact ref %d walk path' % WEEPINGS_REF))
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): no leg teleports; the road to Kogoruhn is eight runs, the
        # last to the door, which is then used on foot
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        runs = [int(t.split()[3]) for t in texts if re.match(r'^dbg (goto|interact) ref \d+ run path$', t)]
        self.assertEqual(runs, list(KOGORUHN_ROAD) + [POLLOCK_DOOR])
        self.assertLess(texts.index('dbg goto ref %d run path' % POLLOCK_DOOR),
                        texts.index('dbg interact ref %d walk path' % POLLOCK_DOOR))
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        # each waypoint a place row of the header, on the map its place gives
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in KOGORUHN_ROAD + (POLLOCK_DOOR,):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)

    # the gold the run paid, as the verdict sums it from the done lines; the model's page charges paid()'s price
    PASS = held_by([], 'the road 12 legs, 12 without a teleport; fights played: girer (1 of 1 foes fought); purchases '
                       'played: ulenbuy (10 p_restore_health_s from Nibani Maesa for %d gold)'
                   % paid('nibani maesa', 'p_restore_health_s', 10, TOKENS))

    def test_the_rung_passes_by_the_road_the_fight_and_the_two_tokens(self):
        lines = self.run_tokens()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual({lg['kind'] for lg in v.legs} - {'full gameplay', 'waypoint-assisted'}, set())
        # each run onto another map of the open world crosses its border by the engine's handoff
        borders = [re.search(r'map border: (\S+) to (\S+) by', x).groups() for x in lines
                   if re.match(r'^goto: map border: ', x)]
        self.assertEqual(borders, [('vf0747', 'vf0822'), ('vf0822', 'vf0894'), ('vf0894', 'vf0978'),
                                   ('vf0978', 'vf0977'), ('vf0977', 'vf1051'), ('vf1051', 'vf1050')])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage in ('cup', 'weepings'):
            for rung in (1, 2, 6):
                self.assertIn((stage, rung), rungs)
        self.assertIn(('cupkept', 9), rungs)
        said = [t for s, r, ok, t in v.report if s == 'girer' and ok]
        self.assertTrue(said and 'fought dagoth girer (reference 381676); all 1 read dead' in said[0], said)

    def test_a_teleported_leg_fails_the_played_road(self):
        # since v0.0.75 every leg of the road is played (walk_from 1): a leg that teleported fails it, never held
        lines = self.run_tokens(change={('dbg goto ref %d run path' % POLLOCK_DOOR, 1): {
            'out': self.TELEPORTED, 'game': {'map': 'vf1050'}}})
        self.assertFails(lines, 2, 'kogoruhn', 'leg 9 teleported where the walk is played (legs 1 to 10)')

    def test_a_teleported_leg_is_intervened_where_the_stage_names_its_need(self):
        """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (tests/macros/README.md, "Evidence levels and shortcuts"): a road stage
        without walk_from, whose leg reached its target by the teleport fallback, holds its rung 2 only as an
        intervention, named by the capability the stage gives in 'needs' (or "no capability named"): the run is
        INTERVENED (exit 3), never PASS. Up to v0.0.74 this rung's road was such a stage."""
        spec = next(s for s in ql.QUESTS[TOKENS]['stages'] if s['id'] == 'kogoruhn')
        teleported = {('dbg goto ref %d run path' % POLLOCK_DOOR, 1): {'out': self.TELEPORTED,
                                                                       'game': {'map': 'vf1050'}}}
        with mock.patch.dict(spec, {'needs': 'a walk off the path grid'}):
            spec.pop('walk_from')
            lines = self.run_tokens(change=teleported)
            v, line = judge(lines)
            with tempfile.TemporaryDirectory() as d:
                log = Path(d) / 'console.log'
                log.write_text('\n'.join(lines) + '\n', encoding='utf-8')
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(ql.main([str(log)]), 3)
        self.assertEqual(v.result(), 'INTERVENED')
        self.assertTrue(line.startswith(held_by([flown('kogoruhn', 'a walk off the path grid')], '')), line)
        rows = {(s, r): (ok, d) for s, r, ok, d in v.report}
        self.assertIsNone(rows[('kogoruhn', 2)][0])
        self.assertIn('INTERVENTION teleport (needs: a walk off the path grid): leg 9 teleported',
                      rows[('kogoruhn', 2)][1])
        self.assertIn(('kogoruhn', 2, 'teleport', 'needs: a walk off the path grid'), v.intervened)
        self.assertEqual(v.as_json()['result'], 'INTERVENED')
        # without a 'needs' the line says no capability is named
        with mock.patch.dict(spec):
            spec.pop('walk_from')
            self.assertIn(flown('kogoruhn'), judge(self.run_tokens(change=teleported))[1])
        self.assertEqual(spec.get('walk_from'), 1)
        self.assertNotIn('needs', spec)

    def test_a_rock_the_run_cannot_pass_fails_the_road(self):
        # each run leg tries four times from where it stopped; a stretch it cannot pass fails the road there by name
        lines = self.run_tokens(change={('dbg goto ref %d run path' % 296718, i): {
            'out': goto(296718, 'failed: blocked')} for i in range(1, 5)})
        self.assertFails(lines, 2, 'kogoruhn', 'goto: done: failed: blocked')

    def test_the_pollock_door_the_walk_does_not_reach_fails_the_road(self):
        # the door is used on foot from where the eighth run ends, never by the teleport
        self.assertFails(self.run_tokens(flown=(POLLOCK_DOOR,)), 2, 'kogoruhn',
                         'interact: done: failed: not reached: reference %d' % POLLOCK_DOOR)

    def test_dagoth_girer_fighting_on_arrival_is_fought_in_his_own_stage(self):
        # he may see the player at the door, 830 units off: the fight then starts at once, still in the girer stage, and
        # no walk to him follows
        lines = self.run_tokens(early=True)
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if 'completed' in x and 'dbg goto ref %d ' % GIRER_REF in x])

    def test_dagoth_girer_not_fought_fails_the_fight(self):
        self.assertFailsOutside(self.run_tokens(fought=False), 'girer',
                                'none of the 1 foes fought (dagoth girer 381676)')

    def test_dagoth_girer_alive_after_the_fight_fails_it(self):
        self.assertFailsOutside(self.run_tokens(dies=False), 'girer', 'step failed: waitfor dead "dagoth girer"')

    def test_the_cup_not_carried_fails_rung_6(self):
        lines = self.run_tokens(change={('dbg interact ref %d walk path' % CUP_REF, 1): {'out': [
            'interact: start: item misc_goblet_dagoth, reference %d, base, map %s (Interior) at 3664 4009 17329; by '
            'auto, over the path grid' % (CUP_REF, POLLOCK),
            'interact: done: item taken: misc_goblet_dagoth (misc_goblet_dagoth carried 1, was 0); at map %s, '
            'Interior, cell "Kogoruhn, Dome of Pollock\'s Eve", local 3664 4009 17329, facing E; full gameplay; route '
            'straight' % POLLOCK]}})
        self.assertFails(lines, 6, 'cup', 'step failed: waitfor item misc_goblet_dagoth = 1')

    def test_the_yurt_door_the_walk_does_not_reach_fails_its_leg(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_tokens(flown=(130270,)), 2, 'campout',
                         'interact: done: failed: not reached: reference 130270')
        self.assertFails(self.run_tokens(flown=(YURT_DOOR,)), 2, 'campout',
                         'interact: done: failed: not reached: reference %d' % YURT_DOOR)
        self.assertFails(self.run_tokens(flown=(WISE_EXIT,)), 2, 'kogoruhn',
                         'interact: done: failed: not reached: reference %d' % WISE_EXIT)

    def test_the_potions_are_bought_from_nibani_maesa_one_by_one(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75; up to v0.0.74 rung 36 gave them by the console): out of the
        # Ashkhan's yurt into the Wise Woman's, ten Standard Restore Health potions bought on her Barter page, one at a
        # time (her record's entry restocks, one on the page), each buy waiting for its own done line, then the road
        # from her yurt's door
        texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (TOKENS + '.awdbg'))]
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg barter buy '))][:14]
        self.assertEqual(way, ['dbg interact ref 130270 walk path', 'dbg interact ref %d walk path' % YURT_DOOR,
                               'dbg interact ref %d walk path' % NIBANI_REF] +
                         ['dbg barter buy p_restore_health_s 1'] * 10 + ['dbg interact ref %d walk path' % WISE_EXIT])
        buys = [i for i, t in enumerate(texts) if t.startswith('dbg barter buy ')]
        for i in buys:
            self.assertEqual(texts[i + 1], 'waitfor line "barter: buy: done: 1 p_restore_health_s " timeout 30')
        self.assertLess(buys[-1], texts.index('waitfor item p_restore_health_s >= 10 timeout 10'))
        self.assertLess(texts.index('dbg autodialogue guided goodbye'),
                        texts.index('dbg interact ref %d walk path' % WISE_EXIT))
        self.assertLess(texts.index('dbg interact ref %d walk path' % WISE_EXIT),
                        texts.index('dbg goto ref %d run path' % KOGORUHN_ROAD[0]))
        v, line = judge(self.run_tokens())
        row = [d for s, r, ok, d in v.report if s == 'ulenbuy' and ok]
        # each buy priced after the ones before it in her one conversation (prices)
        each = prices('nibani maesa', WARES['nibani maesa']['p_restore_health_s'][1], 10, ranks_at(TOKENS))
        gold = self.SAVED['items']['gold_001']
        self.assertTrue(row and 'barter: buy: done: 1 p_restore_health_s ("Standard Restore Health Potion") from '
                                'Nibani Maesa (reference 130071) for %d gold' % each[0] in row[0]
                        and 'gold %d -> %d' % (gold, gold - each[0]) in row[0]
                        and 'for %d gold (each %d), gold %d -> %d' % (each[-1], each[-1], gold - sum(each[:9]),
                                                                        gold - sum(each)) in row[0], row)

    def test_the_pass_line_states_the_gold_the_done_lines_paid(self):
        # the coordinator, 2026-12-19: the purchase's gold in the pass line is the gold the run paid, summed from its
        # done lines (each line's own sums held: the purse before less after), never a figure of the model; the model's
        # page asks what Nibani Maesa's terms ask (asked), and the two agree
        lines = self.run_tokens()
        done = [m for m in (ql.BUY_DONE.match(t) for t in lines) if m and m.group('id') == 'p_restore_health_s']
        self.assertEqual(len(done), 10)
        spent = sum(int(m.group('paid')) for m in done)
        self.assertEqual(spent, sum(int(m.group('g0')) - int(m.group('g1')) for m in done))
        self.assertEqual(spent, sum(prices('nibani maesa', WARES['nibani maesa']['p_restore_health_s'][1], 10,
                                           ranks_at(TOKENS))))
        v, line = judge(lines)
        self.assertEqual(v.purchases, [('ulenbuy', '10 p_restore_health_s', 'Nibani Maesa', spent)])
        self.assertIn('ulenbuy (10 p_restore_health_s from Nibani Maesa for %d gold)' % spent, line)
        # the lines decide it: a page that takes another price shows that price in the pass line
        cheaper = ('Standard Restore Health Potion', 20, 1, RESTOCKS)
        with mock.patch.dict(WARES['nibani maesa'], {'p_restore_health_s': cheaper}):
            v, line = judge(self.run_tokens())
        self.assertIn('ulenbuy (10 p_restore_health_s from Nibani Maesa for %d gold)' % (
            sum(prices('nibani maesa', 20, 10, ranks_at(TOKENS)))), line)
        self.assertNotIn('for %d gold)' % spent, line)
        # a done line whose gold paid is not the gold taken from the purse fails the purchase
        bad = [t.replace('for %s gold (each' % done[0].group('paid'), 'for 1 gold (each', 1)
               if t == done[0].group(0) else t for t in lines]
        self.assertFailsOutside(bad, 'ulenbuy', 'the purchase\'s sums do not hold')

    def test_a_ware_that_runs_out_fails_the_purchase(self):
        # her page as one without the restock: the second buy is refused, and the stage fails on its wait
        with mock.patch.dict(WARES['nibani maesa'], {'p_restore_health_s': ('Standard Restore Health Potion', 35, 1)}):
            lines = self.run_tokens()
        self.assertFailsOutside(lines, 'ulenbuy', 'step failed: waitfor line "barter: buy: done: 1 p_restore_health_s "')
        self.assertTrue([t for t in lines if t.startswith('barter: buy: REFUSED: p_restore_health_s: not on Nibani '
                                                          'Maesa\'s page, or fewer than 1 there')])

    def test_too_little_gold_fails_the_purchase(self):
        poor = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=100))
        lines = TokensRun(quest=TOKENS, total=TOKENS_STEPS, saved=poor, talks=((None, -1, []),)).log()
        self.assertFailsOutside(lines, 'ulenbuy', 'step failed: waitfor line "barter: buy: done: 1 p_restore_health_s "')
        self.assertTrue([t for t in lines if t.startswith('barter: buy: REFUSED: not enough gold: p_restore_health_s')])

    def test_the_ten_potions_fit_the_gold_the_ladder_carries(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (the coordinator, 2026-12-19): the ten at the price Nibani Maesa's page asks
        # (aw_dial.c AW_DialTradePrice with the derived disposition: her record's terms and, the character a clanfriend
        # of the Ashlanders since rung 21, her faction's own reaction, +9: 37 for the first, 39 without it; each trade
        # after it in her one conversation at one more disposition, 35 for the last) against the purse the ledger
        # carries into rung 35 at the asked prices; the ledger never starts again from nothing: a shortfall before is a
        # named gap (GAPS) whose gold is counted in
        self.assertEqual(ranks_at(TOKENS), {'blades': 5, 'ashlanders': 0})
        self.assertEqual((asked('nibani maesa', 35), asked('nibani maesa', 35, ranks=ranks_at(TOKENS))), (39, 37))
        each = prices('nibani maesa', 35, 10, ranks_at(TOKENS))
        self.assertEqual((each[0], each[-1]), (37, 35))
        rungs = ladder_gold(TOKENS)
        self.assertEqual(rungs[-1][0], TOKENS)
        ten = [c for st, c, _ in rungs[-1][1] if st == 'ulenbuy']
        self.assertEqual(ten, [-sum(each)])
        rows = ledger(TOKENS)[-1][1]
        before = [purse - c for st, c, what, purse in rows if st == 'ulenbuy']
        self.assertTrue(before and not [r for r in rows if r[0] == 'ulenbuy' and r[2].startswith('gap: ')], rows)
        self.assertGreaterEqual(before[0] + ten[0], 0, rows)

    def test_the_incarnate_not_at_10_after_the_load_fails_rung_9(self):
        lines = self.run_tokens(change={('dbg quest A2_6_Incarnate', 1): {'out': [
            'The Path of the Incarnate (A2_6_Incarnate): stage 5 now, active; 24 stages']}})
        self.assertFails(lines, 9, 'cupkept', 'waitfor line "stage 10 now, active"')


KEY = 'quests/main/from_kogoruhn_cup_to_kogoruhn_key'
KEY_STEPS = 192   # tools/macro_library.py expands it to that many steps (each until's body once); 194 with the
                  # potions given (up to v0.0.74)
# Kogoruhn's upper halls (Morrowind.esm): the Dome of Pollock's Eve's door out, the ruins' door of the Hall of Phisto
# (cell 0,14, frame vf1050), the Hall of Phisto's door down to the Hall of Maki and the Hall of Maki's door to the Vault
# of Aerode, where Dagoth Ulen carries the Lower Kogoruhn Key
PHISTO, MAKI, AERODE = 'rid1c6111857', 'riccdc47555b', 'ri601a4458a7'
ROOMS.update({PHISTO: 'Kogoruhn, Hall of Phisto', MAKI: 'Kogoruhn, Hall of Maki', AERODE: 'Kogoruhn, Vault of Aerode'})
POLLOCK_EXIT, PHISTO_DOOR, MAKI_DOOR, AERODE_DOOR, ULEN_REF = 381677, 129312, 381989, 381972, 382401
TOLD_DOORS.update({
    POLLOCK_EXIT: ('in_strong_vaultdoor00', POLLOCK, '4151 3511 17320', 'vf1050',
                   'Exterior, cell 0,14 (Ashlands Region), local 6016 5184 1504, global 6016 119872 1504'),
    PHISTO_DOOR: ('in_strong_vaultdoor00', 'vf1050', '3448 5312 1472', PHISTO,
                  'Interior, cell "Kogoruhn, Hall of Phisto", local 1056 544 -192'),
    MAKI_DOOR: ('in_strong_vaultdoor00', PHISTO, '1085 -224 -543', MAKI,
                'Interior, cell "Kogoruhn, Hall of Maki", local -256 0 96'),
    AERODE_DOOR: ('in_strong_vaultdoor00', MAKI, '2431 1216 -320', AERODE,
                  'Interior, cell "Kogoruhn, Vault of Aerode", local 3447 2203 13776')})
for _ref in (POLLOCK_EXIT, MAKI_DOOR, AERODE_DOOR):
    _oid, _room, _at, _behind, _arrive = TOLD_DOORS[_ref]
    PLACES[_ref] = ('door', _oid, _room, None, None, _at, None)
PLACES[PHISTO_DOOR] = ('door', 'in_strong_vaultdoor00', 'vf1050', '0,14', 'Ashlands Region', '3448 5312 1472',
                       '3448 120000 1472')
PLACES[ULEN_REF] = ('creature', 'dagoth ulen', AERODE, None, None, '5046 3491 13699', None)


class KeyRun(KogoruhnRun):
    """KogoruhnRun on down through Kogoruhn: the silver war axe readied; the doors of the Dome of Pollock's Eve, the Hall
    of Phisto and the Hall of Maki walked to (dbg goto ... walk path) and used; the ruins' door of the Hall of Phisto
    walked to over the ruins' path grid and used (dbg interact ... walk path; FLOWN: the doors the walk does not
    reach); Dagoth Ulen, who attacks on sight once walked to (or
    at once on arrival: EARLY); dbg fightallhostiles engages him (FOUGHT) and he is read dead after it (DIES); his body
    searched for the key (LOOTS)."""

    def __init__(self, flown=(), fought=True, dies=True, early=False, loots=True, **kw):
        super().__init__(flown=flown, **kw)
        self.fought, self.dies, self.early, self.loots, self.dead = fought, dies, early, loots, False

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
            return enemy + ['dbg fightallhostiles: OK: all enemies down after 96.0 s: 1 enemy, 1 killed, 0 failed: 61 '
                            'swings, 40 hits, 21 misses, 420 health dealt, 120 taken, 2 blocked, 4 heals; once']
        if text == 'dbg pos':
            return ['dbg pos: map %s, Interior, local 4900 3400 13699, facing E 090 P:0' % AERODE]
        if text == 'dbg npcloot %d key_kogoruhn_sewer' % ULEN_REF:
            first = 'dbg npcloot: Dagoth Ulen (reference %d, dagoth ulen), 40 units away; the limit 60 s' % ULEN_REF
            at = 'dbg npcloot: at map %s, Interior, cell "Kogoruhn, Vault of Aerode", local 4980 3460 13699, global ' \
                 'not known here, facing E 080 P:30; Dagoth Ulen at 5010 3470 13699' % AERODE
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


class KeyTests(unittest.TestCase):
    """Rung 36 as a waypoint entry (quests/main/from_kogoruhn_cup_to_kogoruhn_key): from the save kogoruhn_cup, the axe
    readied and the Restore Health potions bought in rung 35 read as carried (up to v0.0.74 ten given here, declared),
    out of the Dome of Pollock's Eve and across the ruins to the Hall of Phisto (both walked, never a teleport), through
    the Halls of Phisto and Maki to the Vault of Aerode (walked), Dagoth Ulen fought to his death and the Lower Kogoruhn
    Key taken from his body, kept over kogoruhn_key."""

    SAVED = {'map': POLLOCK, 'journal': dict(TokensTests.SAVED['journal']),
             'items': dict(TokensTests.SAVED['items'], gold_001=saved_gold(KEY), misc_goblet_dagoth=1, ingred_corprus_weepings_01=1,
                           p_restore_health_s=10)}   # the ten bought in rung 35
    SAVED['items']['silver war axe'] = 1

    def run_key(self, **kw):
        kw.setdefault('talks', ((None, -1, []),))
        return KeyRun(quest=KEY, total=KEY_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails
    assertFailsOutside = MiloFreedTests.assertFailsOutside
    # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): no kit given, the road walked: a played pass (up to v0.0.74
    # the potions given made it INTERVENED)
    PASS = held_by([], 'the road 4 legs, 4 without a teleport; fights played: ulen (1 of 1 foes fought)')

    def test_the_waypoint_starts_where_the_cup_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(KEY)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'kogoruhn_cup', 'from': TOKENS})
        self.assertEqual(e['header']['saves'], ['kogoruhn_key'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (KEY + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[KEY]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), KEY_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_kogoruhn_cup.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_kogoruhn_cup.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item')) and 'kogoruhn_sewer' not in t]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_kogoruhn_key.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the potions are not read back over kogoruhn_key: Dagoth Ulen's fight may drink them all
        self.assertEqual(again ^ kept, {'assert map %s' % POLLOCK, 'assert map %s' % AERODE,
                                        'assert item key_kogoruhn_sewer = 1', 'assert item p_restore_health_s >= 1'})
        # the potions bought in rung 35 read as carried in the start, after the load, as the kept save read them back
        check = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_ulen_kit.awdbg')
                 if t.startswith('assert item')]
        self.assertEqual(check, ['assert item p_restore_health_s >= 1'])
        self.assertTrue(set(check) <= kept, set(check) - kept)
        texts = [t for _, t in steps]
        self.assertLess(texts.index('waitfor loaded timeout 300'), texts.index(check[0]))
        self.assertLess(texts.index(check[0]), texts.index('echo ladder ruins: leg 1 of 2, the Dome of Pollock\'s '
                                                           'Eve\'s door out to the ruins of Kogoruhn, reference 381677'))
        # no item given (since v0.0.75), no conversation, journal set or teleport by the console; the key is searched
        # for after Dagoth Ulen is read dead
        self.assertFalse([t for t in texts if '->additem' in t or t.startswith(('player->', 'dbg give',
                                                                                'aw_inventory give'))])
        self.assertFalse([t for t in texts if t.startswith(('dbg autodialogue', 'journal ', 'dbg tp', 'coc ', 'coe '))])
        dead = texts.index('waitfor dead "dagoth ulen" timeout 30')
        self.assertLess(texts.index('dbg goto ref %d walk path' % ULEN_REF), dead)
        self.assertLess(dead, texts.index('dbg npcloot %d key_kogoruhn_sewer' % ULEN_REF))
        # the halls are walked: both doors walked to over the path grid before their use
        for ref in (POLLOCK_EXIT, MAKI_DOOR, AERODE_DOOR):
            self.assertLess(texts.index('dbg goto ref %d walk path' % ref), road_step(texts, 'interact', ref))
        # the ruins' door of the Hall of Phisto: walked to and used, fighting back on the way, never a teleport
        self.assertIn('dbg interact ref %d walk path' % PHISTO_DOOR, texts)
        self.assertEqual(ql.QUESTS[KEY]['stages'][2]['walk_from'], 1)

    def test_the_rung_passes_by_the_halls_the_fight_and_the_key(self):
        v, line = judge(self.run_key())
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        start = [d for s, r, ok, d in v.report if s == 'start' and ok]
        self.assertTrue(start and 'assert item p_restore_health_s >= 1' in start[0], start)
        said = [t for s, r, ok, t in v.report if s == 'ulen' and ok]
        self.assertTrue(said and 'fought dagoth ulen (reference 382401); all 1 read dead' in said[0], said)

    def test_a_save_without_the_potions_fails_the_start(self):
        bare = dict(self.SAVED, items=dict(self.SAVED['items'], p_restore_health_s=0))
        lines = KeyRun(quest=KEY, total=KEY_STEPS, saved=bare, talks=((None, -1, []),)).log()
        self.assertFails(lines, 0, 'start', 'step failed: assert item p_restore_health_s >= 1')

    def test_dagoth_ulen_fighting_on_arrival_is_fought_in_his_own_stage(self):
        lines = self.run_key(early=True)
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if 'completed' in x and 'dbg goto ref %d ' % ULEN_REF in x])

    def test_dagoth_ulen_not_fought_fails_the_fight(self):
        self.assertFailsOutside(self.run_key(fought=False), 'ulen', 'none of the 1 foes fought (dagoth ulen 382401)')

    def test_dagoth_ulen_alive_after_the_fight_fails_it(self):
        self.assertFailsOutside(self.run_key(dies=False), 'ulen', 'step failed: waitfor dead "dagoth ulen"')

    def test_his_body_not_opened_fails_the_fight(self):
        self.assertFailsOutside(self.run_key(loots=False), 'ulen', 'step failed: waitfor line "dbg npcloot: OK"')

    def test_the_vault_door_the_walk_does_not_reach_fails_the_halls(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_key(flown=(AERODE_DOOR,)), 2, 'halls',
                         'interact: done: failed: not reached: reference %d' % AERODE_DOOR)

    def test_the_ruins_door_the_walk_does_not_reach_fails_the_ruins(self):
        # a walk never takes the teleport: where it stops, the leg fails there (its until tried four times)
        self.assertFails(self.run_key(flown=(PHISTO_DOOR,)), 2, 'ruins',
                         'interact: done: failed: not reached: reference %d' % PHISTO_DOOR)


SHIELD = 'quests/main/from_kogoruhn_key_to_shadow_shield'
SHIELD_STEPS = 300   # tools/macro_library.py expands it to that many steps (each until's body once)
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
    (ELAM_DIES); the Shadow Shield taken with the use key as any item."""

    HINGES = SHIELD_HINGES
    NEEDS = {VAULT_EXIT: VAULT_HINGE, WATERWAY_DOOR: MAKI_HINGE}

    def __init__(self, open_doors=(), shut=(), elam_fought=True, elam_dies=True, elam_early=False, **kw):
        super().__init__(**kw)
        self.open_doors, self.shut, self.crossed = set(open_doors), set(shut), set()
        self.elam_fought, self.elam_dies, self.elam_early, self.elam_dead = elam_fought, elam_dies, elam_early, False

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
            return enemy + ['dbg fightallhostiles: OK: all enemies down after 52.0 s: 1 enemy, 1 killed, 0 failed: 35 '
                            'swings, 25 hits, 10 misses, 240 health dealt, 64 taken, 1 blocked, 1 heals; once']
        if text == 'dbg pos':
            return ['dbg pos: map %s, Interior, local -6560 1330 -110, facing W 270 P:0' % BLEEDING]
        return super().command(text, n)

    def condition(self, cond, out):
        c = re.sub(r' timeout [0-9.]+$', '', cond)
        if c in ('dead "dagoth elam"', 'alive "dagoth elam"'):
            seen = 'dagoth elam: %s' % ('dead (dead count 1)' if self.elam_dead else 'alive (dead count 0)')
            return self.elam_dead == c.startswith('dead '), seen
        return super().condition(cond, out)


class ShieldTests(unittest.TestCase):
    """Rung 37 as a waypoint entry (quests/main/from_kogoruhn_key_to_shadow_shield): from the save kogoruhn_key, the
    axe readied and the key read as carried, down through the Vault of Aerode's hinged door and its way out, the Hall of
    Maki's hinged door and its locked door, Nabith Waterway, Charma's Breath and on to the Bleeding Heart (every leg on
    foot, never a teleport), Dagoth Elam fought to his death and the Shadow Shield taken, kept over kogoruhn_shield."""

    SAVED = {'map': AERODE, 'journal': dict(KeyTests.SAVED['journal']),
             'items': dict(KeyTests.SAVED['items'], gold_001=saved_gold(SHIELD), key_kogoruhn_sewer=1)}

    def run_shield(self, **kw):
        kw.setdefault('talks', ((None, -1, []),))
        return ShieldRun(quest=SHIELD, total=SHIELD_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails
    assertFailsOutside = MiloFreedTests.assertFailsOutside
    PASS = held_by([], 'the road 7 legs, 7 without a teleport; fights played: elam (1 of 1 foes fought)')

    def test_the_waypoint_starts_where_the_key_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(SHIELD)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'kogoruhn_key', 'from': KEY})
        self.assertEqual(e['header']['saves'], ['kogoruhn_shield'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (SHIELD + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[SHIELD]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), SHIELD_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_kogoruhn_key.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_kogoruhn_key.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item')) and 'shadow_shield' not in t]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_kogoruhn_shield.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept, {'assert map %s' % AERODE, 'assert map %s' % BLEEDING,
                                        'assert item shadow_shield = 1'})
        # no item given, no conversation, journal set or teleport by the console; the shield is taken after Dagoth
        # Elam is read dead, with the use key
        texts = [t for _, t in steps]
        self.assertFalse([t for t in texts if '->additem' in t or t.startswith(('player->', 'dbg give',
                                                                                'aw_inventory give'))])
        self.assertFalse([t for t in texts if t.startswith(('dbg autodialogue', 'journal ', 'dbg tp', 'coc ', 'coe '))])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        dead = texts.index('waitfor dead "dagoth elam" timeout 30')
        self.assertLess(texts.index('dbg goto ref %d walk path' % ELAM_REF), dead)
        self.assertLess(dead, texts.index('dbg interact ref %d walk path' % SHIELD_REF))
        # the doors walked to over the path grid before their use; each hinged door walked to, opened and walked
        # through, its near point before its far one, the far one where the room's far grid part is nearest
        for ref in (VAULT_EXIT, WATERWAY_DOOR, CHARMA_DOOR, BLEEDING_DOOR):
            self.assertLess(texts.index('dbg goto ref %d walk path' % ref), road_step(texts, 'interact', ref))
        for ref, (room, at, near, far) in SHIELD_HINGES.items():
            i = texts.index('dbg interact ref %d walk path' % ref)
            self.assertLess(texts.index('dbg goto ref %d walk path' % ref), i)
            self.assertLess(i, texts.index('dbg view walk %d %d' % near), ref)
            self.assertLess(texts.index('dbg view walk %d %d' % near), texts.index('dbg view walk %d %d' % far), ref)
            self.assertLess(texts.index('dbg view walk %d %d' % far), texts.index(
                'dbg goto ref %d walk path' % [d for d, h in ShieldRun.NEEDS.items() if h == ref][0]), ref)
        self.assertEqual(ql.QUESTS[SHIELD]['stages'][1]['walk_from'], 1)

    def test_the_crossing_points_are_in_map_units_of_rooms_not_moved(self):
        # map units are the master's divided by four in a room not moved toward the origin (tools/town_interiors.py
        # room_offsets, every position of a listed room moved by its offset): neither room is listed
        sys.path.insert(0, str(ROOT / 'tools'))
        from town_interiors import room_offsets
        offsets = room_offsets()
        self.assertNotIn('kogoruhn, vault of aerode', offsets)
        self.assertNotIn('kogoruhn, hall of maki', offsets)

    def test_the_rung_passes_by_the_halls_the_fight_and_the_shield(self):
        v, line = judge(self.run_shield())
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door opened', 'door used', 'door opened', 'door used',
                                                            'reached', 'door used', 'door used'])
        said = [t for s, r, ok, t in v.report if s == 'elam' and ok]
        self.assertTrue(said and 'fought dagoth elam (reference 381218); all 1 read dead' in said[0], said)
        took = [t for s, r, ok, t in v.report if s == 'shield' and ok]
        self.assertTrue(took and any('the Shadow Shield carried' in t for t in took), took)

    def test_a_hinged_door_already_open_is_used_again(self):
        # the use closes an open door; the loop asks for "door opened" and uses it again then
        v, line = judge(self.run_shield(open_doors=(VAULT_HINGE, MAKI_HINGE)))
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))

    def test_a_save_without_the_key_fails_the_start(self):
        bare = dict(self.SAVED, items=dict(self.SAVED['items'], key_kogoruhn_sewer=0))
        lines = ShieldRun(quest=SHIELD, total=SHIELD_STEPS, saved=bare, talks=((None, -1, []),)).log()
        self.assertFails(lines, 0, 'start', 'step failed: assert item key_kogoruhn_sewer = 1')

    def test_a_hinged_door_that_does_not_open_fails_its_leg_there(self):
        # the walk past it is never reached, and the doors beyond are not walked to: the leg fails by name, never a
        # teleport
        self.assertFails(self.run_shield(shut=(VAULT_HINGE,)), 2, 'down', 'leg 1 of 7',
                         'until line "interact: done: door opened" tries 4')
        self.assertFails(self.run_shield(shut=(MAKI_HINGE,)), 2, 'down', 'leg 3 of 7',
                         'until line "interact: done: door opened" tries 4')

    def test_the_waterway_door_the_walk_does_not_reach_fails_the_road(self):
        self.assertFails(self.run_shield(flown=(CHARMA_DOOR,)), 2, 'down', 'leg 6 of 7',
                         'interact: done: failed: not reached: reference %d' % CHARMA_DOOR)

    def test_dagoth_elam_fighting_on_arrival_is_fought_in_his_own_stage(self):
        lines = self.run_shield(elam_early=True)
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if 'completed' in x and 'dbg goto ref %d ' % ELAM_REF in x])

    def test_dagoth_elam_not_fought_fails_the_fight(self):
        self.assertFailsOutside(self.run_shield(elam_fought=False), 'elam',
                                'none of the 1 foes fought (dagoth elam 381218)')

    def test_dagoth_elam_alive_after_the_fight_fails_it(self):
        self.assertFailsOutside(self.run_shield(elam_dies=False), 'elam', 'step failed: waitfor dead "dagoth elam"')

    def test_the_shield_not_taken_fails_its_stage(self):
        lines = self.run_shield(change={('dbg interact ref %d walk path' % SHIELD_REF, 1): {'out': [
            'interact: start: item shadow_shield, reference %d, base; by walk over the path grid' % SHIELD_REF,
            'interact: done: failed: not found: reference %d is not in the scene; at map %s; waypoint-assisted; route '
            'none' % (SHIELD_REF, BLEEDING)]}})
        # a reference not in the scene is the item's presence (rung 1), named by the use's own done line
        self.assertFails(lines, 1, 'shield', 'step failed: waitfor line "interact: done: item taken"',
                         'reference %d is not in the scene' % SHIELD_REF)


RIDDLE = 'quests/main/from_kogoruhn_shield_to_cavern_orders'
RIDDLE_STEPS = 409   # tools/macro_library.py expands it to that many steps (each until's body once)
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


class RiddleTests(unittest.TestCase):
    """Rung 38 as a waypoint entry (quests/main/from_kogoruhn_shield_to_cavern_orders): from the save kogoruhn_shield,
    the axe readied and the three tokens read as carried, back up through Kogoruhn's halls (the Bleeding Heart, Charma's
    Breath, Nabith Waterway, the Hall of Maki's hinged door from below, the Hall of Phisto) and out to the ruins, rung
    35's road to the camp the other way round (seven runs over the open world's map borders), the Ashkhan's yurt and
    Sul-Matuul (every leg on foot, never a teleport), his Third trial with the tokens (A2_6_Incarnate 15,
    Malipu-Ataman's Belt), kept over cavern_orders."""

    SAVED = {'map': BLEEDING, 'journal': dict(ShieldTests.SAVED['journal']),
             'items': dict(ShieldTests.SAVED['items'], gold_001=saved_gold(RIDDLE), shadow_shield=1)}

    def run_riddle(self, **kw):
        kw.setdefault('talks', RIDDLE_TALKS)
        return RiddleRun(quest=RIDDLE, total=RIDDLE_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails
    assertFailsOutside = MiloFreedTests.assertFailsOutside
    PASS = held_by([], 'the road 16 legs, 16 without a teleport')

    def test_the_waypoint_starts_where_the_shield_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(RIDDLE)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'kogoruhn_shield', 'from': SHIELD})
        self.assertEqual(e['header']['saves'], ['cavern_orders'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (RIDDLE + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[RIDDLE]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), RIDDLE_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_kogoruhn_shield.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_kogoruhn_shield.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_cavern_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept, {'assert map %s' % BLEEDING, 'assert map ridb50846d67',
                                        'assert journal A2_6_Incarnate = 10', 'assert journal A2_6_Incarnate = 15',
                                        "assert item malipu_ataman's_belt = 1"})
        texts = [t for _, t in steps]
        # the belt comes from his conversation alone: no item given, journal set or teleport by the console
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['link:third_trial', 'choice:1', 'choice:1', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or t.startswith(('player->', 'dbg give',
                                                                                'aw_inventory give'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg quest A2_6_Incarnate stage'))])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # the halls' doors walked to over the path grid before their use; the hinged door walked to, opened and walked
        # through from below, its crossing before the point past it, both before the walk to the door beyond it
        for ref in UP_DOORS + (ASHKHAN_DOOR,):
            self.assertLess(texts.index('dbg goto ref %d walk path' % ref), road_step(texts, 'interact', ref))
        room, at, near, far = UP_HINGES[MAKI_HINGE]
        i = texts.index('dbg interact ref %d walk path' % MAKI_HINGE)
        self.assertLess(texts.index('dbg goto ref %d walk path' % MAKI_HINGE), i)
        self.assertLess(texts.index('dbg goto ref %d walk path' % NABITH_EXIT), i)
        self.assertLess(i, texts.index('dbg view walk %d %d' % near))
        self.assertLess(texts.index('dbg view walk %d %d' % near), texts.index('dbg view walk %d %d' % far))
        self.assertLess(texts.index('dbg view walk %d %d' % far), texts.index('dbg goto ref %d walk path' % MAKI_EXIT))
        self.assertEqual((near, far), SHIELD_HINGES[MAKI_HINGE][3:1:-1])
        # the road to the camp: rung 35's runs the other way round, each to its place row's map; then the yurt's door
        # and Sul-Matuul walked to, the conversation after the walk
        runs = [int(t.split()[3]) for t in texts if re.match(r'^dbg (goto|interact) ref \d+ run path$', t)]
        self.assertEqual(runs, list(CAMP_ROAD))
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in CAMP_ROAD + (ASHKHAN_DOOR,):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        self.assertLess(texts.index('dbg goto ref %d walk path' % SUL_MATUUL_REF),
                        texts.index('dbg autodialogue guided link:third_trial'))
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[RIDDLE]['stages'] if s['kind'] == 'road'], [1, 1])

    def test_the_rung_passes_by_the_halls_the_road_and_the_tokens(self):
        lines = self.run_riddle()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used', 'door used', 'reached', 'door used',
                                                            'door opened', 'door used', 'door used'] +
                         ['reached'] * 7 + ['door used', 'reached'])
        # each run onto another map of the open world crosses its border by the engine's handoff
        borders = [re.search(r'map border: (\S+) to (\S+) by', x).groups() for x in lines
                   if re.match(r'^goto: map border: ', x)]
        self.assertEqual(borders, [('vf1050', 'vf1051'), ('vf1051', 'vf0977'), ('vf0977', 'vf0978'),
                                   ('vf0978', 'vf0894'), ('vf0894', 'vf0822'), ('vf0822', 'vf0747')])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('tokens', rung), rungs)
        self.assertIn(('tokenskept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'link:third trial: topic "Third trial", INFO entry 31828326972765523739',
            'choice:1: topic "Third trial", INFO entry 145954890561910778',
            'choice:1: topic "Third trial", INFO entry 3079029978897331836'])
        said = [t for s, r, ok, t in v.report if s == 'tokens' and ok]
        self.assertTrue(any('Malipu-Ataman\'s Belt carried' in t for t in said), said)

    def test_the_hinged_door_already_open_is_used_again(self):
        v, line = judge(self.run_riddle(open_doors=(MAKI_HINGE,)))
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))

    def test_the_hinged_door_that_does_not_open_fails_its_leg_there(self):
        # the walk past it is never reached, and the door up to the Hall of Phisto is not walked to: the leg fails by
        # name, never a teleport
        self.assertFails(self.run_riddle(shut=(MAKI_HINGE,)), 2, 'up', 'leg 5 of 7',
                         'until line "interact: done: door opened" tries 4')

    def test_the_phisto_door_the_walk_does_not_reach_fails_the_road(self):
        self.assertFails(self.run_riddle(flown=(PHISTO_EXIT,)), 2, 'up', 'leg 7 of 7',
                         'interact: done: failed: not reached: reference %d' % PHISTO_EXIT)

    def test_a_run_the_player_cannot_finish_fails_its_leg(self):
        stopped = ['goto: start: container tramaroot_01, reference 297031, base, Exterior cell -2,17 at global -10562 '
                   '145182 820; by run over the path grid',
                   'goto: done: failed: blocked: no nearer for a second and a half, in the way: the land (a slope '
                   'over 46 degrees); at map vf0978, Exterior, cell -1,17 (Ashlands Region); waypoint-assisted; route '
                   'straight']
        change = {('dbg goto ref 297031 run path', k): {'out': stopped} for k in range(1, 5)}
        self.assertFails(self.run_riddle(change=change), 2, 'back', 'leg 5 of 9',
                         'until line "goto: done: reached" tries 4')

    def test_a_save_without_the_shield_fails_the_start(self):
        bare = dict(self.SAVED, items=dict(self.SAVED['items'], shadow_shield=0))
        lines = RiddleRun(quest=RIDDLE, total=RIDDLE_STEPS, saved=bare, talks=RIDDLE_TALKS).log()
        self.assertFails(lines, 0, 'start', 'step failed: assert item shadow_shield = 1')

    def test_the_trial_without_its_journal_fails_rung_7(self):
        talks = RIDDLE_TALKS[:2] + (('Third trial', 3079029978897331836, [BELT]),) + RIDDLE_TALKS[3:]
        self.assertFails(self.run_riddle(talks=talks), 7, 'tokens', 'step failed: waitfor journal A2_6_Incarnate = 15')

    def test_the_belt_not_given_fails_the_tokens(self):
        talks = RIDDLE_TALKS[:2] + (('Third trial', 3079029978897331836,
                                     a2_4('A2_6_Incarnate', 15, 'I have passed Sul-Matuul\'s Warrior\'s Test.')),) + \
            RIDDLE_TALKS[3:]
        self.assertFails(self.run_riddle(talks=talks), 6, 'tokens',
                         "step failed: waitfor item malipu_ataman's_belt = 1")

    def test_the_incarnate_not_at_15_after_the_load_fails_rung_9(self):
        lines = self.run_riddle(change={('dbg quest A2_6_Incarnate', 1): {'out': [
            'The Path of the Incarnate (A2_6_Incarnate): stage 10 now, active; 24 stages']}})
        self.assertFails(lines, 9, 'tokenskept', 'waitfor line "stage 15 now, active"')


CAVERN = 'quests/main/from_cavern_orders_to_moon_and_star'
CAVERN_STEPS = 405   # tools/macro_library.py expands it to that many steps (each until's body once)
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


class CavernTests(unittest.TestCase):
    """Rung 39 as a waypoint entry (quests/main/from_cavern_orders_to_moon_and_star): from the save cavern_orders, the
    axe readied and the belt read as carried, out of the Ashkhan's yurt and east over the Ashlands on foot to the
    Needle (23 legs, every one walked, never a teleport), the rests to the hour before dawn and the clock to dawn, the
    Cavern of the Incarnate's door used while it opens, the Moon-and-Star taken (A2_6_Incarnate 50), Peakstar's
    warning (52), kept over moon_and_star."""

    SAVED = {'map': 'ridb50846d67', 'journal': dict(RiddleTests.SAVED['journal'], A2_6_Incarnate=15),
             'items': dict(RiddleTests.SAVED['items'], gold_001=saved_gold(CAVERN), **{"malipu_ataman's_belt": 1})}
    HOURS = 'hours passed by rests: dawn (20 rests to 6 a.m., the clock to 07:00)'
    PASS = held_by([], 'the road 24 legs, 24 without a teleport; ' + HOURS)

    def run_cavern(self, **kw):
        kw.setdefault('talks', CAVERN_TALKS)
        return CavernRun(quest=CAVERN, total=CAVERN_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails
    assertFailsOutside = MiloFreedTests.assertFailsOutside

    def test_the_waypoint_starts_where_the_riddle_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(CAVERN)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'cavern_orders', 'from': RIDDLE})
        self.assertEqual(e['header']['saves'], ['moon_and_star'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (CAVERN + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[CAVERN]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), CAVERN_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_cavern_orders.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_cavern_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_moon_and_star.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept, {'assert map ridb50846d67', 'assert map %s' % CAVERN_MAP,
                                        'assert journal A2_6_Incarnate = 15', 'assert journal A2_6_Incarnate = 52',
                                        'assert item moon_and_star = 1'})
        texts = [t for _, t in steps]
        # the ring comes from its own script, the journal from it and Peakstar: no item given, journal set, clock set
        # or teleport by the console
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['link:moon-and-star', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or t.startswith(('player->', 'dbg give',
                                                                                'aw_inventory give'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'set gamehour', 'dbg quest A2_6_Incarnate stage'))])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # on foot all the way: the yurt's door out, then the runs east, each to its place row's map; no potion, ride
        # or flight
        runs = [int(t.split()[3]) for t in texts if re.match(r'^dbg (goto|interact) ref \d+ run path$', t)]
        self.assertEqual(runs, list(NEEDLE_ROAD))
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in NEEDLE_ROAD + (CAVERN_DOOR,):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith(('dbg travel', 'dbg fly'))
                          or t.endswith(' fly')])
        self.assertLess(texts.index('dbg interact ref 130270 walk path'), texts.index('dbg goto ref 129977 run path'))
        # the rests below the Needle after the last run, an hour each by the rest window until the hour before dawn;
        # the clock to dawn; then the door, inside an until on the Cavern's map
        rest = texts.index('dbg rest 1')
        self.assertLess(texts.index('dbg goto ref 247289 run path'), rest)
        self.assertTrue(texts[rest - 6].startswith('until line ") 6 a.m.; " tries '))
        self.assertLess(rest, texts.index('waitfor clock 07:00 timeout 150'))
        door = texts.index('dbg interact ref %d walk path' % CAVERN_DOOR)
        self.assertLess(texts.index('waitfor clock 07:00 timeout 150'), door)
        self.assertEqual(texts[door - 5], 'until map %s tries 4' % CAVERN_MAP)
        # the ring before Peakstar, each walked to with the use key once the player stands in the Cavern
        self.assertLess(door, texts.index('dbg interact ref %d walk path' % RING_REF))
        self.assertLess(texts.index('dbg interact ref %d walk path' % RING_REF),
                        texts.index('dbg interact ref %d walk path' % PEAKSTAR_REF))
        self.assertLess(texts.index('dbg interact ref %d walk path' % PEAKSTAR_REF),
                        texts.index('dbg autodialogue guided link:moon-and-star'))
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[CAVERN]['stages'] if s['kind'] == 'road'], [1, 1])

    def test_the_rung_passes_on_foot_at_dawn(self):
        lines = self.run_cavern()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        # the door's use said nothing happened, and the Cavern loaded after it: the door used, seen by the scene
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] + ['reached'] * 22 + ['door used'])
        self.assertTrue(v.legs[-1]['scene'].startswith('waitfor map %s' % CAVERN_MAP), v.legs[-1])
        borders = [re.search(r'map border: (\S+) to (\S+) by', x).groups() for x in lines
                   if re.match(r'^goto: map border: ', x)]
        self.assertEqual(borders, [('vf0747', 'vf0822'), ('vf0822', 'vf0894'), ('vf0894', 'vf0978'),
                                   ('vf0978', 'vf0977'), ('vf0977', 'vf1051'), ('vf1051', 'vf1124'),
                                   ('vf1124', 'vf1206'), ('vf1206', 'vf1279'), ('vf1279', 'vf1349'),
                                   ('vf1349', 'vf1411'), ('vf1411', 'vf1471'), ('vf1471', 'vf1532'),
                                   ('vf1532', 'vf1531'), ('vf1531', 'vf1530'), ('vf1530', 'vf1468'),
                                   ('vf1468', 'vf1469')])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in (1, 2, 6, 7, 8):
            self.assertIn(('ring', rung), rungs)
        for rung in range(1, 9):
            self.assertIn(('peakstar', rung), rungs)
        self.assertIn(('ringkept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'link:moon-and-star: topic "Moon-and-Star", INFO entry 1561421557898423058'])
        self.assertEqual(v.as_json()['hours'], [{'stage': 'dawn', 'by': 'rest', 'count': 20, 'until': '6 a.m.',
                                                 'clock': '07:00'}])

    def test_the_ring_taken_after_a_film_that_outlasts_the_use_passes(self):
        v, line = judge(self.run_cavern(film=True))
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        said = [t for s, r, ok, t in v.report if s == 'ring' and r == 6 and ok]
        self.assertTrue(said and said[0].startswith('failed: nothing happened; the Moon-and-Star carried'), said)

    def test_the_door_used_at_another_hour_stays_shut_and_fails_its_leg(self):
        # the walk to the door held up until after 8: the door says it is locked, nothing loads, four uses
        self.assertFails(self.run_cavern(late=70), 2, 'cavern', 'leg 1 of 1',
                         'until map %s tries 4' % CAVERN_MAP)

    def test_a_rest_the_window_refuses_fails_the_dawn(self):
        refused = ['dbg rest: REFUSED: You can\'t rest here enemies are nearby.']
        lines = self.run_cavern(change={('dbg rest 1', 3): {'out': refused}})
        self.assertFailsOutside(lines, 'dawn', 'a rest refused: dbg rest: REFUSED: You can\'t rest here enemies')

    def test_a_climb_the_run_cannot_make_fails_its_leg(self):
        # the valley's long slope up to the plateau: where the run stops four times, the leg fails by name, never a
        # teleport or a flight
        stopped = goto(247372, 'failed: blocked')
        change = {('dbg goto ref 247372 run path', k): {'out': stopped} for k in range(1, 5)}
        self.assertFails(self.run_cavern(change=change), 2, 'needle', 'leg 21 of 23',
                         'until line "goto: done: reached" tries 4')

    def test_a_save_without_the_belt_fails_the_start(self):
        bare = dict(self.SAVED, items=dict(self.SAVED['items'], **{"malipu_ataman's_belt": 0}))
        lines = CavernRun(quest=CAVERN, total=CAVERN_STEPS, saved=bare, talks=CAVERN_TALKS).log()
        self.assertFails(lines, 0, 'start', "step failed: assert item malipu_ataman's_belt = 1")

    def test_the_ring_not_taken_fails_rung_6(self):
        nothing = ['interact: start: item moon_and_star, reference %d, base, map %s (Interior) at 5 402 -96; by walk '
                   'over the path grid' % (RING_REF, CAVERN_MAP),
                   'interact: done: failed: nothing happened: moon_and_star no window, other scene, item, mover or door '
                   'changed in 4 s after the use; at map %s, Interior, cell "Cavern of the Incarnate", local 5 402 -96, '
                   'facing E; full gameplay; route straight' % CAVERN_MAP]
        lines = self.run_cavern(change={('dbg interact ref %d walk path' % RING_REF, 1): {'out': nothing}})
        self.assertFails(lines, 6, 'ring', 'step failed: waitfor item moon_and_star = 1')

    def test_a_use_that_ends_otherwise_fails_rung_6_by_its_outcomes(self):
        # the take's outcomes are the two the ring's script gives: taken in the watch, or after the film; a refusal is
        # neither, even with the ring's lines after it
        refused = ['interact: start: item moon_and_star, reference %d, base, map %s (Interior) at 5 402 -96; by walk '
                   'over the path grid' % (RING_REF, CAVERN_MAP),
                   'interact: done: failed: refused: moon_and_star; at map %s, Interior, cell "Cavern of the '
                   'Incarnate", local 5 402 -96, facing E; full gameplay; route straight' % CAVERN_MAP] + USES[RING_REF]
        lines = self.run_cavern(change={('dbg interact ref %d walk path' % RING_REF, 1): {'out': refused}})
        self.assertFails(lines, 6, 'ring', 'expected: item taken or failed: nothing happened, moon_and_star')

    def test_the_ring_without_its_journal_fails_rung_7(self):
        taken = ['interact: start: item moon_and_star, reference %d, base, map %s (Interior) at 5 402 -96; by walk '
                 'over the path grid' % (RING_REF, CAVERN_MAP), USES[RING_REF][0],
                 'interact: done: item taken: moon_and_star (moon_and_star carried 1, was 0); at map %s, Interior, '
                 'cell "Cavern of the Incarnate", local 5 402 -96, facing E; full gameplay; route straight' % CAVERN_MAP]
        lines = self.run_cavern(change={('dbg interact ref %d walk path' % RING_REF, 1): {'out': taken}})
        self.assertFails(lines, 7, 'ring', 'step failed: waitfor journal A2_6_Incarnate = 50')

    def test_peakstar_without_his_journal_fails_rung_7(self):
        talks = (('Moon-and-Star', 1561421557898423058, []),) + CAVERN_TALKS[1:]
        self.assertFails(self.run_cavern(talks=talks), 7, 'peakstar',
                         'step failed: waitfor journal A2_6_Incarnate = 52')

    def test_the_incarnate_not_at_52_after_the_load_fails_rung_9(self):
        lines = self.run_cavern(change={('dbg quest A2_6_Incarnate', 1): {'out': [
            'The Path of the Incarnate (A2_6_Incarnate): stage 50 now, active; 24 stages']}})
        self.assertFails(lines, 9, 'ringkept', 'waitfor line "stage 52 now, active"')


TRIALS = 'quests/main/from_moon_and_star_to_trials_orders'
TRIALS_STEPS = 405   # tools/macro_library.py expands it to that many steps (each until's body once)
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


class TrialsTests(unittest.TestCase):
    """Rung 40 as a waypoint entry (quests/main/from_moon_and_star_to_trials_orders): from the save moon_and_star, the
    axe readied and the ring read as carried, out of the Cavern of the Incarnate and back over the Ashlands on foot to
    the Urshilaku camp (24 legs, every one walked, never a teleport), the Wise Woman's yurt's door used, and Nibani
    Maesa asked of the Seven trials and the Fourth trial (A2_6_Incarnate 60), Hortator (62), the Fifth trial (64) and
    Nerevarine (66), kept over trials_orders."""

    SAVED = {'map': CAVERN_MAP, 'journal': dict(CavernTests.SAVED['journal'], A2_6_Incarnate=52),
             'items': dict(CavernTests.SAVED['items'], gold_001=saved_gold(TRIALS), moon_and_star=1)}
    PASS = held_by([], 'the road 24 legs, 24 without a teleport')

    def run_trials(self, **kw):
        kw.setdefault('talks', TRIALS_TALKS)
        return TrialsRun(quest=TRIALS, total=TRIALS_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_cavern_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(TRIALS)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'moon_and_star', 'from': CAVERN})
        self.assertEqual(e['header']['saves'], ['trials_orders'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (TRIALS + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[TRIALS]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), TRIALS_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_moon_and_star.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_moon_and_star.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_trials_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept, {'assert map %s' % CAVERN_MAP, 'assert map rieaf921f000',
                                        'assert journal A2_6_Incarnate = 52', 'assert journal A2_6_Incarnate = 66'})
        texts = [t for _, t in steps]
        # the journal from Nibani's own answers, asked by her topic rows: no item given, journal set or teleport by
        # the console
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['topic:seven_trials', 'topic:fourth_trial', 'topic:hortator', 'topic:fifth_trial',
                                 'topic:nerevarine', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or t.startswith(('player->', 'dbg give',
                                                                                'aw_inventory give'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'set gamehour', 'dbg quest A2_6_Incarnate stage',
                                                            'addtopic', 'dbg topic'))])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # on foot all the way: the Cavern's door out, then the runs west, each to its place row's map; no potion,
        # ride or flight
        runs = [int(t.split()[3]) for t in texts if re.match(r'^dbg (goto|interact) ref \d+ run path$', t)]
        self.assertEqual(runs, list(HOMEWARD_RUNS))
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in HOMEWARD_RUNS:
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        self.assertEqual(rows[CAVERN_EXIT]['map'], CAVERN_MAP)
        self.assertEqual(rows[NIBANI_REF]['map'], 'rieaf921f000')
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith(('dbg travel', 'dbg fly'))
                          or t.endswith(' fly')])
        door = texts.index('dbg interact ref %d walk path' % CAVERN_EXIT)
        self.assertEqual(texts[door - 1], 'until map vf1469 tries 4')
        self.assertLess(door, texts.index('dbg goto ref 247282 run path'))
        # the yurt's door reached by the last run, walked to and used; Nibani walked to in her yurt, then her topics
        yurt = texts.index('dbg interact ref 129902 walk path')
        self.assertLess(texts.index('dbg goto ref 129902 run path'), yurt)
        self.assertLess(yurt, texts.index('dbg interact ref %d walk path' % NIBANI_REF))
        self.assertLess(texts.index('dbg interact ref %d walk path' % NIBANI_REF),
                        texts.index('dbg autodialogue guided topic:seven_trials'))
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[TRIALS]['stages'] if s['kind'] == 'road'], [1])

    def test_the_rung_passes_on_foot(self):
        lines = self.run_trials()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] + ['reached'] * 22 + ['door used'])
        borders = [re.search(r'map border: (\S+) to (\S+) by', x).groups() for x in lines
                   if re.match(r'^goto: map border: ', x)]
        self.assertEqual(borders, [('vf1469', 'vf1468'), ('vf1468', 'vf1530'), ('vf1530', 'vf1531'),
                                   ('vf1531', 'vf1532'), ('vf1532', 'vf1471'), ('vf1471', 'vf1411'),
                                   ('vf1411', 'vf1349'), ('vf1349', 'vf1279'), ('vf1279', 'vf1206'),
                                   ('vf1206', 'vf1124'), ('vf1124', 'vf1051'), ('vf1051', 'vf0977'),
                                   ('vf0977', 'vf0978'), ('vf0978', 'vf0894'), ('vf0894', 'vf0822'),
                                   ('vf0822', 'vf0747')])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('fourth', rung), rungs)
        for stage in ('hortator', 'fifth', 'nerevarine'):
            for rung in range(4, 9):
                self.assertIn((stage, rung), rungs)
        self.assertIn(('trialskept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'topic:seven trials: topic "Seven trials", INFO entry 4901',
            'topic:fourth trial: topic "Fourth trial", INFO entry 4902',
            'topic:hortator: topic "Hortator", INFO entry 4903',
            'topic:fifth trial: topic "Fifth trial", INFO entry 4904',
            'topic:nerevarine: topic "Nerevarine", INFO entry 4905'])

    def test_a_save_without_the_ring_fails_the_start(self):
        bare = dict(self.SAVED, items=dict(self.SAVED['items'], moon_and_star=0))
        lines = TrialsRun(quest=TRIALS, total=TRIALS_STEPS, saved=bare, talks=TRIALS_TALKS).log()
        self.assertFails(lines, 0, 'start', 'step failed: assert item moon_and_star = 1')

    def test_the_cavern_door_that_does_not_open_fails_its_leg(self):
        # four uses, nothing loaded: the leg fails by name, never a teleport out of the Cavern
        self.assertFails(self.run_trials(shut=True), 2, 'homeward', 'leg 1 of 24', 'until map vf1469 tries 4')

    def test_a_run_the_walk_cannot_make_fails_its_leg(self):
        # the valley's floor north of the long slope: where the run stops four times, the leg fails by name, never a
        # teleport or a flight
        stopped = goto(246442, 'failed: blocked')
        change = {('dbg goto ref 246442 run path', k): {'out': stopped} for k in range(1, 5)}
        self.assertFails(self.run_trials(change=change), 2, 'homeward', 'leg 5 of 24',
                         'until line "goto: done: reached" tries 4')

    def test_the_fourth_trial_without_its_journal_fails_rung_7(self):
        talks = TRIALS_TALKS[:1] + (('Fourth trial', 4902, TRIALS_TALKS[1][2][3:]),) + TRIALS_TALKS[2:]
        self.assertFails(self.run_trials(talks=talks), 7, 'fourth', 'step failed: waitfor journal A2_6_Incarnate = 60')

    def test_the_fourth_trial_without_the_hortator_topics_fails_rung_6(self):
        # the journal moved, but the answer's addtopics printed nothing: its result did not run as the master has it
        talks = TRIALS_TALKS[:1] + (('Fourth trial', 4902, TRIALS_TALKS[1][2][:3]),) + TRIALS_TALKS[2:]
        self.assertFails(self.run_trials(talks=talks), 6, 'fourth', 'no Event line for addtopic "Telvanni Hortator"')

    def test_another_answer_for_the_hortator_fails_rung_5(self):
        talks = TRIALS_TALKS[:2] + (('Hlaalu Hortator', 4910, []),) + TRIALS_TALKS[3:]
        self.assertFails(self.run_trials(talks=talks), 5, 'hortator', 'expected topic:hortator, topic "hortator"')

    def test_the_nerevarine_without_the_tribes_topics_fails_rung_6(self):
        talks = TRIALS_TALKS[:4] + (('Nerevarine', 4905, TRIALS_TALKS[4][2][:3]),) + TRIALS_TALKS[5:]
        self.assertFails(self.run_trials(talks=talks), 6, 'nerevarine',
                         'no Event line for addtopic "Urshilaku Nerevarine"')

    def test_the_incarnate_not_at_66_after_the_load_fails_rung_9(self):
        lines = self.run_trials(change={('dbg quest A2_6_Incarnate', 1): {'out': [
            'The Path of the Incarnate (A2_6_Incarnate): stage 64 now, active; 24 stages']}})
        self.assertFails(lines, 9, 'trialskept', 'waitfor line "stage 66 now, active"')


SARETHI = 'quests/main/from_trials_orders_to_sarethi_orders'
SARETHI_STEPS = 200   # tools/macro_library.py expands it to that many steps (each until's body once)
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


class SarethiTests(unittest.TestCase):
    """Rung 41 as a waypoint entry (quests/main/from_trials_orders_to_sarethi_orders): from the save trials_orders,
    out of the Wise Woman's yurt and west over the map borders to Khuul, Seldus Nerendus's strider to Ald-ruhn with the
    gold read before and after, a run over the town's streets to the Manor District's door, that door and Sarethi
    Manor's used, and Athyn Sarethi asked of the Redoran Hortator, the story told (HR_RescueSarethi 10), kept over
    sarethi_orders."""

    SAVED = {'map': 'rieaf921f000', 'journal': dict(TrialsTests.SAVED['journal'], A2_6_Incarnate=66),
             'items': dict(TrialsTests.SAVED['items'], gold_001=saved_gold(SARETHI))}
    PASS = held_by([], 'the road 5 legs, 5 without a teleport; services used: striderald (Travel to Ald-ruhn, %d gold)'
                   % stage_fare(SARETHI, 'striderald'))

    def run_sarethi(self, **kw):
        kw.setdefault('talks', SARETHI_TALKS)
        return TrialsRun(quest=SARETHI, total=SARETHI_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_trials_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(SARETHI)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'trials_orders', 'from': TRIALS})
        self.assertEqual(e['header']['saves'], ['sarethi_orders'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (SARETHI + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[SARETHI]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), SARETHI_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_trials_orders.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_trials_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_sarethi_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept, {'assert map rieaf921f000', 'assert map ria304099872',
                                        'assert journal HR_RescueSarethi = 10'})
        texts = [t for _, t in steps]
        # the journal from Sarethi's own answer, asked by his topic row and his choice: no item given, journal set or
        # teleport by the console
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['service:travel', 'topic:redoran_hortator', 'choice:2', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or t.startswith(('dbg give', 'aw_inventory give'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'set gamehour', 'dbg quest HR_RescueSarethi ',
                                                            'addtopic', 'dbg topic', 'dbg unlock'))])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # on foot but for the one paid ride: the yurt's door, the run west to Khuul, the strider with the gold read
        # before and after, the run to the Skar's door, the two doors; no potion, other ride or flight
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount'))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'dbg interact ref 130027 walk path', 'waitfor map vf0747 timeout 300',
            'dbg goto ref 470783 run path', 'player->getitemcount gold_001', 'dbg interact ref 470783 walk path',
            'dbg travel ride ald-ruhn', 'waitfor map vf0801 timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref 16266 run path', 'dbg goto ref 16266 walk path', 'dbg interact ref 16266 walk path',
            'waitfor map rie242a8d69e timeout 300', 'dbg goto ref 16306 walk path', 'dbg interact ref 16306 walk path',
            'waitfor map ria304099872 timeout 300', 'dbg interact ref 30435 walk path'])
        self.assertEqual([t for t in texts if t.startswith('dbg travel ride')], ['dbg travel ride ald-ruhn'])
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith('dbg fly') or t.endswith(' fly')])
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (470783, MANOR_DOOR):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (SARETHI_DOOR, SARETHI_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[SARETHI]['stages'] if s['kind'] == 'road'], [1, 1])

    def test_the_rung_passes_with_one_paid_ride(self):
        lines = self.run_sarethi()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used', 'reached', 'reached', 'door used',
                                                            'door used'])
        borders = [re.search(r'map border: (\S+) to (\S+) by', x).groups() for x in lines
                   if re.match(r'^goto: map border: ', x)]
        self.assertEqual(borders, [('vf0747', 'vf0267'), ('vf0801', 'vf0881')])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('sarethiorders', rung), rungs)
        self.assertIn(('sarethikept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos][-2:], [
            'topic:redoran hortator: topic "Redoran Hortator", INFO entry 5101',
            'choice:2: topic "Redoran Hortator", INFO entry 5102'])

    def test_a_save_without_the_ring_fails_the_start(self):
        bare = dict(self.SAVED, items=dict(self.SAVED['items'], moon_and_star=0))
        lines = TrialsRun(quest=SARETHI, total=SARETHI_STEPS, saved=bare, talks=SARETHI_TALKS).log()
        self.assertFails(lines, 0, 'start', 'step failed: assert item moon_and_star = 1')

    def test_a_run_to_the_skar_that_the_walk_cannot_make_fails_its_leg(self):
        # where the run over Ald-ruhn's streets stops four times, the leg fails by name, never a teleport
        stopped = goto(MANOR_DOOR, 'failed: blocked')
        change = {('dbg goto ref %d run path' % MANOR_DOOR, k): {'out': stopped} for k in range(1, 5)}
        self.assertFails(self.run_sarethi(change=change), 2, 'manorroad', 'leg 1 of 3',
                         'until line "goto: done: reached" tries 4')

    def test_the_question_asked_without_the_story_fails_rung_7(self):
        # choice 1 (how a Hortator is chosen): INFO 303225232287294982, no result, the journal not moved
        talks = SARETHI_TALKS[:1] + (('Redoran Hortator', 5103, []),) + SARETHI_TALKS[2:]
        self.assertFails(self.run_sarethi(talks=talks), 7, 'sarethiorders',
                         'step failed: waitfor journal HR_RescueSarethi = 10')

    def test_another_answer_for_the_redoran_hortator_fails_rung_5(self):
        talks = (('Hortator', 5110, []),) + SARETHI_TALKS[1:]
        self.assertFails(self.run_sarethi(talks=talks), 5, 'sarethiorders',
                         'expected topic:redoran hortator, topic "redoran hortator"')

    def test_the_rescue_not_at_10_after_the_load_fails_rung_9(self):
        lines = self.run_sarethi(change={('dbg quest HR_RescueSarethi', 1): {'out': [
            'HR_RescueSarethi (HR_RescueSarethi): not started; 4 stages']}})
        self.assertFails(lines, 9, 'sarethikept', 'waitfor line "stage 10 now, active"')


VENIM = 'quests/main/from_sarethi_orders_to_sarethi_vote'
VENIM_STEPS = 363   # tools/macro_library.py expands it to that many steps (each until's body once)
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


class VenimTests(unittest.TestCase):
    """Rung 42 as a waypoint entry (quests/main/from_sarethi_orders_to_sarethi_vote): from the save sarethi_orders, on
    foot out of Sarethi Manor, over the Manor District to Venim Manor and through its Entrance to the Right Wing; the
    key on the bench taken with the use key under the crime rules (the witness test before, the theft's report after,
    the bounty 0 both times); the door behind the tapestry opened with it from in front of its leaf; Varvur Sarethi
    asked to travel together (he follows, HR_RescueSarethi 50); the walk back with him past Venim's guards, through two
    doors and over the District; Sarethi Manor's door used with him following and the walk to his father (his script:
    HR_RescueSarethi 70, an arrive stage with no window); Athyn Sarethi asked of the Redoran Hortator (B5_SarethiHort 50,
    HR_RescueSarethi 100), kept over sarethi_vote."""

    SAVED = {'map': 'ria304099872', 'journal': dict(SarethiTests.SAVED['journal'], HR_RescueSarethi=10),
             'items': dict(SarethiTests.SAVED['items'], gold_001=saved_gold(VENIM))}
    PASS = held_by([], 'the road 8 legs, 8 without a teleport')

    def run_venim(self, **kw):
        return VenimRun(quest=VENIM, total=VENIM_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_sarethi_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(VENIM)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'sarethi_orders', 'from': SARETHI})
        self.assertEqual(e['header']['saves'], ['sarethi_vote'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (VENIM + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[VENIM]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), VENIM_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_sarethi_orders.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_sarethi_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item')) and t != 'assert item key_venimmanor = 0']
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_sarethi_vote.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept, {'assert journal HR_RescueSarethi = 10', 'assert journal HR_RescueSarethi = 100',
                                        'assert journal B5_SarethiHort = 50', 'assert item key_venimmanor = 1'})
        texts = [t for _, t in steps]
        # the journal from the people's own answers and Varvur's own script: no item given, journal set, lock opened or
        # teleport by the console; the key taken where it lies, by the use key
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['topic:travel_together', 'choice:1', 'goodbye', 'topic:redoran_hortator', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or t.startswith((
            'player->', 'dbg give', 'aw_inventory give'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'set gamehour', 'dbg quest HR_RescueSarethi ',
                                                            'addtopic', 'dbg topic', 'dbg unlock', 'dbg doorlocks',
                                                            'dbg god', 'dbg vanish', 'aw_placed aim', 'dbg aim'))])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        self.assertFalse([t for t in texts if str(BOLVYN_REF) in t or 'bolvyn' in t.lower()])
        # on foot all the way: the three doors in, the key, the door behind the tapestry, Varvur, the two doors out,
        # the District to Sarethi Manor's door, that door with him following, and his father
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map '))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'dbg goto ref %d walk path' % SARETHI_EXIT, 'dbg interact ref %d walk path' % SARETHI_EXIT,
            'waitfor map rie242a8d69e timeout 300',
            'dbg goto ref %d walk path' % VENIM_DOOR, 'dbg interact ref %d walk path' % VENIM_DOOR,
            'waitfor map %s timeout 300' % VENIM_HALL,
            'dbg goto ref %d walk path' % WING_DOOR, 'dbg interact ref %d walk path' % WING_DOOR,
            'waitfor map %s timeout 300' % RIGHT_WING,
            'dbg goto ref %d walk path' % VENIM_KEY, 'dbg interact ref %d walk path' % VENIM_KEY,
            'dbg goto ref %d walk path' % VAULT_DOOR, 'dbg interact ref %d walk path' % VAULT_DOOR,
            'dbg goto ref %d walk path' % VARVUR_REF, 'dbg interact ref %d walk path' % VARVUR_REF,
            'dbg goto ref %d walk path' % WING_BACK, 'dbg interact ref %d walk path' % WING_BACK,
            'waitfor map %s timeout 300' % VENIM_HALL,
            'dbg goto ref %d walk path' % VENIM_EXIT, 'dbg interact ref %d walk path' % VENIM_EXIT,
            'waitfor map rie242a8d69e timeout 300',
            'dbg goto ref %d walk path' % SARETHI_DOOR, 'dbg interact ref %d walk path' % SARETHI_DOOR,
            'waitfor map ria304099872 timeout 300',
            'dbg goto ref %d walk path' % SARETHI_REF, 'dbg interact ref %d walk path' % SARETHI_REF])
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith(('dbg travel', 'dbg fly'))
                          or t.endswith(' fly')])
        # the theft under the crime rules: the bounty read 0, the witness test asked, the key taken, the report read,
        # the bounty read 0 again; the door used only with the key carried
        take = texts.index('dbg interact ref %d walk path' % VENIM_KEY)
        watch = texts.index('aw_placed crime watch "malsa ules"')
        report = texts.index('aw_placed crime')
        self.assertLess(max(i for i, t in enumerate(texts[:watch]) if t == 'assert bounty = 0'), watch)
        self.assertLess(watch, take)
        self.assertLess(take, texts.index('waitfor item key_venimmanor = 1 timeout 10'))
        self.assertLess(texts.index('waitfor item key_venimmanor = 1 timeout 10'), report)
        self.assertEqual(texts[report + 3:report + 4], ['assert bounty = 0'])
        self.assertLess(report, texts.index('dbg interact ref %d walk path' % VAULT_DOOR))
        door = texts.index('dbg interact ref %d walk path' % VAULT_DOOR)
        self.assertEqual(texts[door - 2:door], ['dbg view walk 256 -158', 'waitfor line "Walk to: reached." timeout 30'])
        # Athyn's topic Varvur Sarethi raises the player's rank at 70: never asked
        self.assertNotIn('dbg autodialogue guided topic:varvur_sarethi', texts)
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (SARETHI_EXIT, VENIM_DOOR, WING_DOOR, VENIM_KEY, VAULT_DOOR, VARVUR_REF, WING_BACK, VENIM_EXIT,
                    SARETHI_DOOR, SARETHI_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[VENIM]['stages'] if s['kind'] == 'road'], [1, 1, 1])

    def test_the_rung_passes_with_the_key_taken_and_varvur_brought_home(self):
        lines = self.run_venim()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] * 3 + ['door opened', 'reached'] +
                         ['door used'] * 2 + ['reached'])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in (1, 2, 6):
            self.assertIn(('keytake', rung), rungs)
        for stage in ('varvur', 'sarethivote'):
            for rung in range(1, 9):
                self.assertIn((stage, rung), rungs)
        # his script opens no window: the arrival's rungs without rung 3
        self.assertEqual({r for s, r, ok, _ in v.report if s == 'home'}, {1, 2, 6, 7, 8})
        self.assertIn(('sarethivotekept', 9), rungs)
        script = [d for s, r, ok, d in v.report if (s, r) == ('home', 6)][0]
        self.assertIn('Event: Journal updated (id: HR_RescueSarethi, index 70), set after the door by varvur sarethi\'s '
                      'script', script)
        taken = [d for s, r, ok, d in v.report if (s, r) == ('keytake', 6)][0]
        self.assertIn('the theft\'s own report', taken)
        self.assertEqual([i['picked'] for i in v.infos], [
            'topic:travel together: topic "travel together", INFO entry 5201',
            'choice:1: topic "travel together", INFO entry 5202',
            'topic:redoran hortator: topic "Redoran Hortator", INFO entry 5203'])
        self.assertEqual([x for x in lines if x.startswith('Last crime: ')], [
            'Last crime: theft, worth 300, against malsa ules; 3 NPCs in the alarm radius, 0 saw it, no crime (bounty '
            '+0: 0 -> 0), 0 attack, 0 guards alarmed, crime -1'])

    def test_a_theft_seen_and_reported_fails_on_the_bounty(self):
        # a witness with Alarm 100 in the room (none there in the master): the bounty is the key's value, and the take
        # stage fails on the bounty read after it, never passed by a fine or a console
        lines = self.run_venim(seen=1, reported=True)
        self.assertTrue([x for x in lines if x.startswith('Last crime: theft, worth 300, against malsa ules; 3 NPCs in '
                                                          'the alarm radius, 1 saw it, reported (bounty +300')])
        v = self.assertFails(lines, 6, 'keytake', 'step failed: assert bounty = 0 (assert failed: bounty 300)',
                             'Last crime: theft, worth 300, against malsa ules; 3 NPCs in the alarm radius, 1 saw it, '
                             'reported (bounty +300: 0 -> 300)')
        self.assertFalse([r for s, r, ok, _ in v.report if s == 'keytake' and r == 6 and ok])

    def test_a_bounty_before_the_take_fails_the_take_at_its_start(self):
        # a bounty carried into the stage is not the take's: the stage's start state (rung 0)
        lines = self.run_venim(change={('dbg logtofile r42-keytake', 1): {'game': {'bounty': 40}}})
        self.assertFails(lines, 0, 'keytake', 'step failed: assert bounty = 0 (assert failed: bounty 40)')

    def test_a_theft_seen_but_not_reported_still_passes(self):
        # OpenMW: only a witness with Alarm 100 reports; Malsa Ules and Tidras Deltis have 0: seen, no bounty
        v, line = judge(self.run_venim(seen=2, reported=False))
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))

    def test_the_tapestry_met_once_is_used_again(self):
        v, line = judge(self.run_venim(cloth=1))
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        leg = [lg for lg in v.legs if lg['outcome'] == 'door opened'][0]
        self.assertEqual(leg['tries'], 3)    # the goto, then the use twice inside the loop (dbg view walk not counted)

    def test_a_door_that_never_opens_fails_its_leg_and_no_lock_is_forced(self):
        # the cloth in the way every time: the leg fails by name after six uses; never a console unlock or a pick
        self.assertFails(self.run_venim(cloth=6), 2, 'vaultroad', 'leg 1 of 2',
                         'until line "interact: done: door opened" tries 6')

    def test_a_use_that_does_not_take_the_key_fails_the_take(self):
        # the use reached the bench and its focus missed the key: the approach held, the key not carried (rung 6);
        # the run stops there, before the locked door
        change = {('dbg interact ref %d walk path' % VENIM_KEY, 1): {'out': [
            'interact: start: item key_venimmanor, reference %d, base game, map %s (Interior) at 322 56 -85; by walk '
            'over the path grid' % (VENIM_KEY, RIGHT_WING),
            'interact: done: failed: refused: key_venimmanor the use key\'s focus is nothing, not it; at map %s, '
            'Interior, cell "Ald-ruhn, Venim Manor Right Wing", local 300 60 -96, facing E; full gameplay; route '
            'straight' % RIGHT_WING]}}
        self.assertFails(self.run_venim(change=change), 6, 'keytake', 'step failed: waitfor item key_venimmanor = 1')

    def test_the_door_is_not_tried_without_the_key(self):
        # the key taken but not carried at the door (dropped, say): the leg stops at its first step, the door never
        # used and no console unlock or pick standing in
        change = {('dbg logtofile r42-vaultroad-leg1', 1): {'game': {'items': dict(
            self.SAVED['items'], key_venimmanor=0)}}}
        lines = self.run_venim(change=change)
        self.assertFails(lines, 2, 'vaultroad', 'leg 1 of 2', 'step failed: assert item key_venimmanor = 1')
        self.assertFalse([x for x in lines if x.startswith('interact: start: door in_r_s_door_01, reference %d'
                                                           % VAULT_DOOR)])

    def test_the_lock_holds_against_a_use_without_the_key(self):
        # the door itself: carried or not is what opens it (aw_hinged_door.c lock_rule), never the walk
        run = VenimRun(quest=VENIM, total=VENIM_STEPS, saved=self.SAVED)
        run.game['map'] = RIGHT_WING
        run.command('dbg view walk 256 -158', 1)
        shut = run.command('dbg interact ref %d walk path' % VAULT_DOOR, 1)
        self.assertTrue(shut[-1].startswith('interact: done: failed: nothing happened: '), shut)
        run.game['items']['key_venimmanor'] = 1
        opened = run.command('dbg interact ref %d walk path' % VAULT_DOOR, 2)
        self.assertTrue(opened[-1].startswith('interact: done: door opened: in_r_s_door_01 (reference %d)'
                                              % VAULT_DOOR), opened)

    def test_varvur_left_behind_fails_his_script_rung(self):
        # he did not come through Sarethi Manor's door: his script never runs there, no index 70
        self.assertFails(self.run_venim(follows=False), 6, 'home', 'waitfor journal HR_RescueSarethi = 70',
                         'did varvur sarethi come through the door?')

    def test_the_walk_to_his_father_that_stops_fails_the_script_rung(self):
        stopped = goto(SARETHI_REF, 'failed: blocked')
        change = {('dbg goto ref %d walk path' % SARETHI_REF, 1): {'out': stopped}}
        self.assertFails(self.run_venim(change=change), 6, 'home', 'waitfor journal HR_RescueSarethi = 70')

    def test_an_answer_that_moves_neither_journal_fails_rung_6(self):
        # another INFO of his topic row (the son not home): HR_RescueSarethi 100, set by the same answer, is missing
        # before the vote's own index is judged
        talks = VENIM_TALKS[:3] + (('Redoran Hortator', 5204, []),) + VENIM_TALKS[4:]
        self.assertFails(self.run_venim(talks=talks), 6, 'sarethivote',
                         'no Event line for HR_RescueSarethi 100, set by the same answer')

    def test_the_vote_without_its_own_index_fails_rung_7(self):
        talks = VENIM_TALKS[:3] + (('Redoran Hortator', 5204, a2_4('HR_RescueSarethi', 100, 'Serjo Athyn Sarethi '
                                                                   'thanked me.')),) + VENIM_TALKS[4:]
        self.assertFails(self.run_venim(talks=talks), 7, 'sarethivote',
                         'step failed: waitfor journal B5_SarethiHort = 50')

    def test_the_vote_not_at_50_after_the_load_fails_rung_9(self):
        lines = self.run_venim(change={('dbg quest B5_SarethiHort', 1): {'out': [
            'B5_SarethiHort (B5_SarethiHort): not started; 3 stages']}})
        self.assertFails(lines, 9, 'sarethivotekept', 'waitfor line "stage 50 now, active"')


COUNCIL = 'quests/main/from_sarethi_vote_to_councilor_votes'
COUNCIL_STEPS = 461   # tools/macro_library.py expands it to that many steps (each until's body once)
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


class CouncilTests(unittest.TestCase):
    """Rung 43 as a waypoint entry (quests/main/from_sarethi_vote_to_councilor_votes): from the save sarethi_vote, on
    foot out of Sarethi Manor and over Ald-ruhn's Manor District to three Redoran councilors in their manors' private
    rooms, every door used by the walk: Hlaren Ramoran, Garisa Llethri and Brara Morvayn, each asked by the topic row
    Redoran Hortator alone after Athyn Sarethi's vote (B5_RamoranHort, B5_LlethriHort, B5_MorvaynHort 50), kept over
    councilor_votes."""

    SAVED = {'map': 'ria304099872',
             'journal': dict(VenimTests.SAVED['journal'], HR_RescueSarethi=100, B5_SarethiHort=50),
             'items': dict(VenimTests.SAVED['items'], key_venimmanor=1, gold_001=saved_gold(COUNCIL))}
    PASS = held_by([], 'the road 12 legs, 12 without a teleport')
    VOTES = (('ramoranvote', 'B5_RamoranHort'), ('llethrivote', 'B5_LlethriHort'), ('morvaynvote', 'B5_MorvaynHort'))

    def run_council(self, **kw):
        kw.setdefault('talks', COUNCIL_TALKS)
        return TrialsRun(quest=COUNCIL, total=COUNCIL_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_venim_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(COUNCIL)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'sarethi_vote', 'from': VENIM})
        self.assertEqual(e['header']['saves'], ['councilor_votes'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (COUNCIL + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[COUNCIL]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), COUNCIL_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_sarethi_vote.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        unasked = {'assert journal %s = 0' % q for _, q in self.VOTES}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_sarethi_vote.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item')) and t not in unasked]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        self.assertTrue(unasked <= {t for _, t in script_lines(
            ROOT / 'tests/macros/quests/main/seg_from_sarethi_vote.awdbg')})
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_councilor_votes.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept, {'assert map ria304099872', 'assert map %s' % MORVAYN_QUARTERS} |
                         {'assert journal %s = 50' % q for _, q in self.VOTES})
        texts = [t for _, t in steps]
        # each journal from the councilor's own answer to the topic row: no choice row, no persuasion, no item given,
        # journal set or teleport by the console
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['topic:redoran_hortator', 'goodbye'] * 3)
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or t.startswith((
            'player->', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition'))])
        # (dbg quest QUEST alone reads a journal back after the load; with a value it would set one)
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'set gamehour', 'addtopic', 'dbg topic',
                                                            'dbg unlock', 'dbg doorlocks', 'dbg god', 'dbg vanish',
                                                            'aw_placed aim', 'dbg aim'))
                          or re.match(r'^dbg quest \S+ \S', t)])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # Miner Arobar and Bolvyn Venim are the next rung's
        self.assertFalse([t for t in texts if re.search(r'\b(%d|%d)\b' % (AROBAR_REF, BOLVYN_REF), t) or
                          re.search(r'miner arobar|bolvyn venim', t, re.I)])
        # on foot all the way: twelve doors, the three councilors in their rooms
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map '))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        expect = []
        for ref, mp in ((SARETHI_EXIT, 'rie242a8d69e'), (RAMORAN_DOOR, RAMORAN_MANOR), (RAMORAN_IN, RAMORAN_QUARTERS),
                        (RAMORAN_REF, None), (RAMORAN_BACK, RAMORAN_MANOR), (RAMORAN_OUT, 'rie242a8d69e'),
                        (LLETHRI_DOOR, LLETHRI_HALL), (LLETHRI_IN, LLETHRI_QUARTERS), (LLETHRI_REF, None),
                        (LLETHRI_BACK, LLETHRI_HALL), (LLETHRI_OUT, 'rie242a8d69e'), (COUNCIL_DOOR, COUNCIL_ENTRANCE),
                        (COUNCIL_HALL_DOOR, COUNCIL_HALL), (MORVAYN_DOOR, MORVAYN_QUARTERS), (MORVAYN_REF, None)):
            if mp:
                expect += ['dbg goto ref %d walk path' % ref, 'dbg interact ref %d walk path' % ref,
                           'waitfor map %s timeout 300' % mp]
            else:
                expect += ['dbg interact ref %d walk path' % ref]
        self.assertEqual(way, expect)
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith(('dbg travel', 'dbg fly'))
                          or t.endswith(' fly')])
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (SARETHI_EXIT, RAMORAN_DOOR, RAMORAN_IN, RAMORAN_REF, RAMORAN_BACK, RAMORAN_OUT, LLETHRI_DOOR,
                    LLETHRI_IN, LLETHRI_REF, LLETHRI_BACK, LLETHRI_OUT, COUNCIL_DOOR, COUNCIL_HALL_DOOR, MORVAYN_DOOR,
                    MORVAYN_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[COUNCIL]['stages'] if s['kind'] == 'road'], [1, 1, 1])

    def test_the_rung_passes_with_three_votes(self):
        lines = self.run_council()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] * 12)
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage, _ in self.VOTES:
            for rung in range(1, 9):
                self.assertIn((stage, rung), rungs)
        self.assertIn(('councilkept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'topic:redoran hortator: topic "Redoran Hortator", INFO entry %d' % n for n in (5301, 5302, 5303)])

    def test_a_save_before_sarethis_vote_fails_the_start(self):
        # the councilors answer the topic row with the vote only once B5_SarethiHort stands at 50
        early = dict(self.SAVED, journal=dict(self.SAVED['journal'], B5_SarethiHort=0))
        lines = TrialsRun(quest=COUNCIL, total=COUNCIL_STEPS, saved=early, talks=COUNCIL_TALKS).log()
        self.assertFails(lines, 0, 'start', 'step failed: assert journal B5_SarethiHort = 50')

    def test_a_councilor_asked_already_fails_the_start(self):
        asked = dict(self.SAVED, journal=dict(self.SAVED['journal'], B5_LlethriHort=50))
        lines = TrialsRun(quest=COUNCIL, total=COUNCIL_STEPS, saved=asked, talks=COUNCIL_TALKS).log()
        self.assertFails(lines, 0, 'start', 'step failed: assert journal B5_LlethriHort = 0')

    def test_a_councilor_who_is_not_there_fails_rung_1(self):
        change = {('dbg logtofile r43-llethrivote', 1): {'game': {'alive': False}}}
        self.assertFails(self.run_council(change=change), 1, 'llethrivote', 'waitfor alive "garisa llethri"')

    def test_an_answer_without_the_vote_fails_rung_7(self):
        # another INFO of his topic row (the generic one, Choice rows: INFO 3060716412796732004): no journal moved
        talks = COUNCIL_TALKS[:2] + (('Redoran Hortator', 5304, []),) + COUNCIL_TALKS[3:]
        self.assertFails(self.run_council(talks=talks), 7, 'llethrivote',
                         'step failed: waitfor journal B5_LlethriHort = 50')

    def test_a_door_the_walk_does_not_use_fails_its_leg(self):
        # the door down to Brara Morvayn's Quarters used four times and the map never changing: leg 5 of 5 fails by
        # name, never a teleport
        shut = ['interact: start: door in_r_s_door_01, reference %d, base game, map %s (Interior) at -16 448 -64; by '
                'walk over the path grid' % (MORVAYN_DOOR, COUNCIL_HALL),
                'interact: done: failed: nothing happened: in_r_s_door_01 no window, other scene, item, mover or door '
                'changed in 4 s after the use; at map %s, Interior, cell "Ald-ruhn, Redoran Council Hall", local -16 '
                '430 -96, facing N; full gameplay; route straight' % COUNCIL_HALL]
        change = {('dbg interact ref %d walk path' % MORVAYN_DOOR, k): {'out': shut, 'game': {'map': COUNCIL_HALL}}
                  for k in range(1, 5)}
        self.assertFails(self.run_council(change=change), 2, 'morvaynroad', 'leg 5 of 5',
                         'until map %s tries 4' % MORVAYN_QUARTERS)

    def test_a_vote_not_kept_over_the_load_fails_rung_9(self):
        lines = self.run_council(change={('dbg quest B5_LlethriHort', 1): {'out': [
            'B5_LlethriHort (B5_LlethriHort): not started; 5 stages']}})
        self.assertFails(lines, 9, 'councilkept', 'waitfor line "(B5_LlethriHort): stage 50 now, active"')


CHALLENGE = 'quests/main/from_councilor_votes_to_venim_challenge'
CHALLENGE_STEPS = 530   # tools/macro_library.py expands it to that many steps (each until's body once)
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


class ChallengeTests(unittest.TestCase):
    """Rung 44 as a waypoint entry (quests/main/from_councilor_votes_to_venim_challenge): from the save councilor_votes,
    on foot out of Brara Morvayn's Quarters, up the Council Hall and over the Manor District to Arobar Manor and through
    it to its Bedrooms, the hinged door on the way to Miner Arobar opened and walked through; his vote after Athyn
    Sarethi's (B5_ArobarHort 50); back through it and out, over the District to Venim Manor and its Private Quarters;
    Bolvyn Venim asked with the five others at 50: his challenge (B5_VenimHort 30), kept over venim_challenge."""

    SAVED = {'map': MORVAYN_QUARTERS,
             'journal': dict(CouncilTests.SAVED['journal'], B5_RamoranHort=50, B5_LlethriHort=50, B5_MorvaynHort=50),
             'items': dict(CouncilTests.SAVED['items'], gold_001=saved_gold(CHALLENGE))}
    PASS = held_by([], 'the road 15 legs, 15 without a teleport')

    def run_challenge(self, **kw):
        return ChallengeRun(quest=CHALLENGE, total=CHALLENGE_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_council_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(CHALLENGE)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'councilor_votes', 'from': COUNCIL})
        self.assertEqual(e['header']['saves'], ['venim_challenge'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (CHALLENGE + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[CHALLENGE]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), CHALLENGE_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_councilor_votes.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        unasked = {'assert journal B5_ArobarHort = 0', 'assert journal B5_VenimHort = 0'}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_councilor_votes.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item')) and t not in unasked]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_venim_challenge.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept, {'assert map %s' % MORVAYN_QUARTERS, 'assert map %s' % VENIM_QUARTERS,
                                        'assert journal B5_ArobarHort = 50', 'assert journal B5_VenimHort = 30'})
        texts = [t for _, t in steps]
        # each journal from the speaker's own answer to the topic row: no choice row, no persuasion, no item given,
        # journal set, lock opened or teleport by the console; the hinged door opened with the use key
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['topic:redoran_hortator', 'goodbye'] * 2)
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or t.startswith((
            'player->', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'set gamehour', 'addtopic', 'dbg topic',
                                                            'dbg unlock', 'dbg doorlocks', 'dbg god', 'dbg vanish',
                                                            'aw_placed aim', 'dbg aim'))
                          or re.match(r'^dbg quest \S+ \S', t)])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # on foot all the way: fifteen legs, the hinged door both ways along the doorway's middle line
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg view walk '))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        expect = []
        for ref, mp in ((MORVAYN_OUT, COUNCIL_HALL), (HALL_UP, COUNCIL_ENTRANCE), (ENTRANCE_OUT, 'rie242a8d69e'),
                        (AROBAR_DOOR, AROBAR_HALL), (AROBAR_GUARDS, AROBAR_GUARD_Q), (AROBAR_PRIVATE, AROBAR_PRIVATE_Q),
                        (AROBAR_BEDS, AROBAR_BEDROOMS), (AROBAR_HINGE, ChallengeRun.FAR), (AROBAR_REF, None),
                        (AROBAR_HINGE, ChallengeRun.NEAR), (BEDS_BACK, AROBAR_PRIVATE_Q),
                        (PRIVATE_BACK, AROBAR_GUARD_Q), (GUARDS_BACK, AROBAR_HALL), (AROBAR_OUT, 'rie242a8d69e'),
                        (VENIM_DOOR, VENIM_HALL), (VENIM_QUARTERS_DOOR, VENIM_QUARTERS), (BOLVYN_REF, None)):
            if isinstance(mp, tuple):
                before = ChallengeRun.NEAR if mp == ChallengeRun.FAR else ChallengeRun.FAR
                expect += ['dbg goto ref %d walk path' % ref, 'dbg interact ref %d walk path' % ref,
                           'dbg view walk %d %d' % before, 'dbg view walk %d %d' % mp]
            elif mp:
                expect += ['dbg goto ref %d walk path' % ref, 'dbg interact ref %d walk path' % ref,
                           'waitfor map %s timeout 300' % mp]
            else:
                expect += ['dbg interact ref %d walk path' % ref]
        self.assertEqual(way, expect)
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith(('dbg travel', 'dbg fly'))
                          or t.endswith(' fly')])
        # the challenge asked with the five others' votes read first
        talk = texts.index('echo ladder venimchallenge: Bolvyn Venim asked about the Redoran Hortator with the other '
                           'councilors\' votes: his challenge')
        use = texts.index('dbg interact ref %d walk path' % BOLVYN_REF)
        self.assertEqual({t for t in texts[talk:use] if t.startswith('assert journal B5_') and t.endswith('= 50')},
                         {'assert journal B5_%sHort = 50' % h for h in ('Arobar', 'Llethri', 'Morvayn', 'Ramoran',
                                                                        'Sarethi')})
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (MORVAYN_OUT, HALL_UP, ENTRANCE_OUT, AROBAR_DOOR, AROBAR_GUARDS, AROBAR_PRIVATE, AROBAR_BEDS,
                    AROBAR_HINGE, AROBAR_REF, BEDS_BACK, PRIVATE_BACK, GUARDS_BACK, AROBAR_OUT, VENIM_DOOR,
                    VENIM_QUARTERS_DOOR, BOLVYN_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[CHALLENGE]['stages'] if s['kind'] == 'road'], [1, 1])

    def test_the_rung_passes_with_arobars_vote_and_venims_challenge(self):
        lines = self.run_challenge()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] * 7 + ['door opened'] * 2 +
                         ['door used'] * 6)
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage in ('arobarvote', 'venimchallenge'):
            for rung in range(1, 9):
                self.assertIn((stage, rung), rungs)
        self.assertIn(('venimkept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'topic:redoran hortator: topic "Redoran Hortator", INFO entry %d' % n for n in (5401, 5402)])

    def test_the_hinged_door_found_open_is_used_again(self):
        # left open: the first use closes it, the second opens it; the crossing goes on
        v, line = judge(self.run_challenge(open_at_start=True))
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))

    def test_a_hinged_door_that_never_opens_fails_its_leg(self):
        # the use never opens it: leg 8 of 8 fails by name after four uses, never a console unlock or a teleport past
        lines = self.run_challenge(shut=True)
        self.assertFails(lines, 2, 'arobarroad', 'leg 8 of 8', 'until line "interact: done: door opened" tries 4')
        self.assertFalse([x for x in lines if x.startswith('interact: start: person miner arobar')])

    def test_a_save_with_a_vote_missing_fails_the_start(self):
        short = dict(self.SAVED, journal=dict(self.SAVED['journal'], B5_MorvaynHort=0))
        lines = ChallengeRun(quest=CHALLENGE, total=CHALLENGE_STEPS, saved=short).log()
        self.assertFails(lines, 0, 'start', 'step failed: assert journal B5_MorvaynHort = 50')

    def test_an_answer_without_arobars_vote_fails_rung_7(self):
        # another INFO of his topic row (the generic one, Choice rows: INFO 1464211512273844402): no journal moved, and
        # Bolvyn Venim is never asked
        talks = (('Redoran Hortator', 5403, []),) + CHALLENGE_TALKS[1:]
        lines = self.run_challenge(talks=talks)
        self.assertFails(lines, 7, 'arobarvote', 'step failed: waitfor journal B5_ArobarHort = 50')
        self.assertFalse([x for x in lines if x.startswith('interact: start: person bolvyn venim')])

    def test_venim_not_there_fails_rung_1(self):
        change = {('dbg logtofile r44-venimchallenge', 1): {'game': {'alive': False}}}
        self.assertFails(self.run_challenge(change=change), 1, 'venimchallenge', 'waitfor alive "bolvyn venim"')

    def test_an_answer_without_the_challenge_fails_rung_7(self):
        talks = CHALLENGE_TALKS[:2] + (('Redoran Hortator', 5404, []),) + CHALLENGE_TALKS[3:]
        self.assertFails(self.run_challenge(talks=talks), 7, 'venimchallenge',
                         'step failed: waitfor journal B5_VenimHort = 30')

    def test_the_challenge_not_kept_over_the_load_fails_rung_9(self):
        lines = self.run_challenge(change={('dbg quest B5_VenimHort', 1): {'out': [
            'B5_VenimHort (B5_VenimHort): not started; 4 stages']}})
        self.assertFails(lines, 9, 'venimkept', 'waitfor line "(B5_VenimHort): stage 30 now, active"')


DUEL = 'quests/main/from_venim_challenge_to_venim_duel'
DUEL_STEPS = 292   # tools/macro_library.py expands it to that many steps (each until's body once)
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


class DuelTests(unittest.TestCase):
    """Rung 45 as a waypoint entry (quests/main/from_venim_challenge_to_venim_duel): from the save venim_challenge, on
    foot out of Venim Manor and the Manor District and a run over Ald-ruhn to its silt strider, two paid rides (Navam
    Veran's to Balmora, Selvil Sareloth's to Vivec) with the gold read before and after, on foot over Vivec to the
    Arena and down to the Arena Pit; Bolvyn Venim, moved there by the ring's script, fought to his death with the
    player's keys (B5_VenimHort 50), kept over venim_duel."""

    SAVED = {'map': VENIM_QUARTERS,
             'journal': dict(ChallengeTests.SAVED['journal'], B5_ArobarHort=50, B5_VenimHort=30),
             'items': dict(ChallengeTests.SAVED['items'], gold_001=saved_gold(DUEL))}
    PASS = held_by([], 'the road 6 legs, 6 without a teleport; services used: striderback (Travel to Balmora, %d '
                       'gold), stridervivec (Travel to Vivec, %d gold)' % (stage_fare(DUEL, 'striderback'),
                                                                          stage_fare(DUEL, 'stridervivec')))

    def run_duel(self, **kw):
        return DuelRun(quest=DUEL, total=DUEL_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_challenge_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(DUEL)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'venim_challenge', 'from': CHALLENGE})
        self.assertEqual(e['header']['saves'], ['venim_duel'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (DUEL + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[DUEL]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), DUEL_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_venim_challenge.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_venim_challenge.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_venim_duel.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept, {'assert map %s' % VENIM_QUARTERS, 'assert map %s' % PIT,
                                        'assert journal B5_VenimHort = 30', 'assert journal B5_VenimHort = 50'})
        texts = [t for _, t in steps]
        # the two rides by the caravaners' Travel rows; no conversation else, no item given, journal set, lock opened,
        # kill or teleport by the console
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['service:travel'] * 2)
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith('waitfor line "killed, ') or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'set gamehour', 'addtopic', 'dbg topic',
                                                            'dbg unlock', 'dbg doorlocks', 'dbg god', 'dbg vanish',
                                                            'aw_placed aim', 'dbg aim', 'positioncell', 'startcombat'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->positioncell' in t.lower()
                          or '->setfight' in t.lower() or '->startcombat' in t.lower()])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # on foot but for the two paid rides, the gold read before and after each
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount', 'dbg npcattack '))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'dbg goto ref %d walk path' % QUARTERS_OUT, 'dbg interact ref %d walk path' % QUARTERS_OUT,
            'waitfor map %s timeout 300' % VENIM_HALL,
            'dbg goto ref %d walk path' % VENIM_EXIT, 'dbg interact ref %d walk path' % VENIM_EXIT,
            'waitfor map rie242a8d69e timeout 300',
            'dbg goto ref %d walk path' % DISTRICT_OUT, 'dbg interact ref %d walk path' % DISTRICT_OUT,
            'waitfor map vf0881 timeout 300',
            'dbg goto ref %d run path' % NAVAM_REF,
            'player->getitemcount gold_001', 'dbg interact ref %d walk path' % NAVAM_REF, 'dbg travel ride balmora',
            'waitfor map balmora timeout 300', 'player->getitemcount gold_001',   # after the ride and before the next
            'dbg interact ref 270749 walk path', 'dbg travel ride vivec',
            'waitfor map vivec_city timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref %d walk path' % ARENA_DOOR, 'dbg interact ref %d walk path' % ARENA_DOOR,
            'waitfor map %s timeout 300' % WAISTWORKS,
            'dbg goto ref %d walk path' % PIT_DOOR, 'dbg interact ref %d walk path' % PIT_DOOR,
            'waitfor map %s timeout 300' % PIT,
            'dbg npcattack %d noloot limit 600' % BOLVYN_REF])
        self.assertEqual([t for t in texts if t.startswith('dbg travel ride')], ['dbg travel ride balmora',
                                                                               'dbg travel ride vivec'])
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith(('dbg fly', 'dbg travel walk'))
                          or t.endswith(' fly')])
        # the fight in turns while he lives, waited for by his death, never by a line of the command
        i = texts.index('dbg npcattack %d noloot limit 600' % BOLVYN_REF)
        self.assertEqual(texts[i - 1:i + 3], ['until dead "bolvyn venim" tries 60', texts[i], 'sleep 10', 'end'])
        self.assertFalse([t for t in texts if t.startswith('waitfor line "dbg npcattack')])
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (NAVAM_REF, 270749, ARENA_DOOR):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (QUARTERS_OUT, VENIM_EXIT, DISTRICT_OUT, PIT_DOOR, ARENA_RING):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        # the town map's row: the place its centre gives (tools/world_doors.py town_holders), z over four too
        self.assertEqual([round(v) for v in rows[ARENA_DOOR]['local']] if not isinstance(rows[ARENA_DOOR]['local'], str)
                         else [round(float(v)) for v in rows[ARENA_DOOR]['local'].split()], [944, 1664, 472])
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[DUEL]['stages'] if s['kind'] == 'road'], [1, 1])

    def test_the_rung_passes_with_two_paid_rides_and_the_duel_won(self):
        lines = self.run_duel()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] * 3 + ['reached'] + ['door used'] * 2)
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in (1, 2, 6, 7, 8):
            self.assertIn(('duel', rung), rungs)
        self.assertIn(('duelkept', 9), rungs)
        # the gold read before and after each ride, lower by each fare
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse, back, on = self.SAVED['items']['gold_001'], stage_fare(DUEL, 'striderback'), stage_fare(DUEL, 'stridervivec')
        self.assertEqual(gold, [purse, purse - back, purse - back, purse - back - on])

    def test_the_fight_given_up_while_knocked_down_is_taken_up_again(self):
        v, line = judge(self.run_duel(knocked=2))
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))

    def test_venim_not_moved_to_the_pit_fails_the_fight(self):
        # the ring's script never ran: he lives in Ald-ruhn, and the fight finds no one in this place (rung 2)
        lines = self.run_duel(moved=False)
        v = self.assertFails(lines, 2, 'duel')
        self.assertFalse([x for x in lines if x.startswith('Event: Death (id: bolvyn venim')])

    def test_a_duel_not_won_fails_rung_2(self):
        self.assertFails(self.run_duel(slain=False), 2, 'duel', 'stopped at the limit')

    def test_a_death_without_the_journal_fails_rung_7(self):
        death = ['Event: Death (id: bolvyn venim, reference %d)' % BOLVYN_REF]
        self.assertFails(self.run_duel(death=death), 7, 'duel', 'step failed: waitfor journal B5_VenimHort = 50')

    def test_a_save_without_the_challenge_fails_the_start(self):
        early = dict(self.SAVED, journal=dict(self.SAVED['journal'], B5_VenimHort=0))
        lines = DuelRun(quest=DUEL, total=DUEL_STEPS, saved=early).log()
        self.assertFails(lines, 0, 'start', 'step failed: assert journal B5_VenimHort = 30')

    def test_the_duel_not_kept_over_the_load_fails_rung_9(self):
        lines = self.run_duel(change={('dbg quest B5_VenimHort', 1): {'out': [
            'B5_VenimHort (B5_VenimHort): not started; 5 stages']}})
        self.assertFails(lines, 9, 'duelkept', 'waitfor line "(B5_VenimHort): stage 50 now, active"')


HORTATOR = 'quests/main/from_venim_duel_to_redoran_hortator'
HORTATOR_STEPS = 293   # tools/macro_library.py expands it to that many steps (each until's body once)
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


class HortatorTests(unittest.TestCase):
    """Rung 46 as a waypoint entry (quests/main/from_venim_duel_to_redoran_hortator): from the save venim_duel, on foot
    up out of the Arena Pit and the Waistworks and a run over Vivec to its silt strider, two paid rides (Adondasi
    Sadalvel's to Balmora, Selvil Sareloth's to Ald-ruhn) with the gold read before and after, rung 41's road to Sarethi
    Manor; Athyn Sarethi asked by his topic row and its one choice: the Ring of the Hortator, B5_RedoranHort 70, kept
    over redoran_hortator."""

    SAVED = {'map': PIT,
             'journal': dict(DuelTests.SAVED['journal'], B5_VenimHort=50),
             'items': dict(DuelTests.SAVED['items'], gold_001=saved_gold(HORTATOR))}
    PASS = held_by([], 'the road 6 legs, 6 without a teleport; services used: striderback (Travel to Balmora, %d '
                       'gold), strider (Travel to Ald-ruhn, %d gold)' % (stage_fare(HORTATOR, 'striderback'),
                                                                        stage_fare(HORTATOR, 'strider')))

    def run_hortator(self, talks=HORTATOR_TALKS, **kw):
        return TrialsRun(quest=HORTATOR, total=HORTATOR_STEPS, saved=kw.pop('saved', self.SAVED), talks=talks,
                         **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_duel_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(HORTATOR)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'venim_duel', 'from': DUEL})
        self.assertEqual(e['header']['saves'], ['redoran_hortator'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (HORTATOR + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[HORTATOR]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), HORTATOR_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_venim_duel.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_venim_duel.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the start reads the duel's kept state, and the Hortator not yet named
        self.assertEqual(start - kept, {'assert journal B5_RedoranHort = 0'})
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_redoran_hortator.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept, {'assert map %s' % PIT, 'assert map ria304099872',
                                        'assert journal B5_RedoranHort = 70', 'assert journal B8_MeetVivec = 1',
                                        'assert item hortatorring = 1', 'assert item bk_saryoni_note = 1',
                                        'assert item bk_nerevarinenotice = 1'})
        texts = [t for _, t in steps]
        # the two rides by the caravaners' Travel rows and Athyn Sarethi's topic row and its one choice; no item given,
        # journal set, lock opened, kill or teleport by the console
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['service:travel', 'service:travel', 'topic:redoran_hortator', 'choice:1', 'goodbye'])
        # (a road leg's own fight with a hostile met on the way, dbg fightallhostiles: the player's attack path)
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith('waitfor line "killed, ') or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'set gamehour', 'addtopic', 'dbg topic',
                                                            'dbg unlock', 'dbg doorlocks', 'dbg god', 'dbg vanish',
                                                            'aw_placed aim', 'dbg aim', 'positioncell'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # on foot but for the two paid rides, the gold read before and after each
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount'))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'dbg goto ref %d walk path' % PIT_UP, 'dbg interact ref %d walk path' % PIT_UP,
            'waitfor map %s timeout 300' % WAISTWORKS,
            'dbg goto ref %d walk path' % WAISTWORKS_OUT, 'dbg interact ref %d walk path' % WAISTWORKS_OUT,
            'waitfor map vivec_city timeout 300',
            'dbg goto ref 363340 run path',
            'player->getitemcount gold_001', 'dbg interact ref 363340 walk path', 'dbg travel ride balmora',
            'waitfor map balmora timeout 300', 'player->getitemcount gold_001',   # after the ride and before the next
            'dbg interact ref 270749 walk path', 'dbg travel ride ald-ruhn',
            'waitfor map vf0801 timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref %d run path' % MANOR_DOOR,
            'dbg goto ref %d walk path' % MANOR_DOOR, 'dbg interact ref %d walk path' % MANOR_DOOR,
            'waitfor map rie242a8d69e timeout 300',
            'dbg goto ref %d walk path' % SARETHI_DOOR, 'dbg interact ref %d walk path' % SARETHI_DOOR,
            'waitfor map ria304099872 timeout 300',
            'dbg interact ref %d walk path' % SARETHI_REF])
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith(('dbg fly', 'dbg travel walk'))
                          or t.endswith(' fly')])
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (363340, 270749, MANOR_DOOR):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (PIT_UP, WAISTWORKS_OUT, SARETHI_DOOR, SARETHI_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[HORTATOR]['stages'] if s['kind'] == 'road'], [1, 1])

    def test_the_rung_passes_with_two_paid_rides_and_the_ring_given(self):
        lines = self.run_hortator()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] * 2 + ['reached'] * 2 + ['door used'] * 2)
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        self.assertIn(('hortator', 7), rungs)
        self.assertIn(('hortatorkept', 9), rungs)
        # the gold read before and after each ride, lower by each fare
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse, back, on = (self.SAVED['items']['gold_001'], stage_fare(HORTATOR, 'striderback'),
                           stage_fare(HORTATOR, 'strider'))
        self.assertEqual(gold, [purse, purse - back, purse - back, purse - back - on])
        # the kept stage only rises: 70, 50 and 60 set in that order leave it at 70
        ups = [x for x in lines if x.startswith('Event: Journal updated (id: B5_RedoranHort')]
        self.assertEqual(ups, ['Event: Journal updated (id: B5_RedoranHort, index %d)' % i for i in (70, 50, 60)])

    def test_an_answer_without_the_ring_fails_rung_6(self):
        gifts = [x for x in HORTATOR_GIFTS if 'hortatorring' not in x]
        talks = HORTATOR_TALKS[:1] + (('Redoran Hortator', 5406, gifts),) + HORTATOR_TALKS[2:]
        self.assertFails(self.run_hortator(talks=talks), 6, 'hortator', 'step failed: assert item hortatorring = 1')

    def test_the_council_not_agreed_fails_the_start(self):
        early = dict(self.SAVED, journal=dict(self.SAVED['journal'], B5_VenimHort=30))
        lines = self.run_hortator(saved=early)
        self.assertFails(lines, 0, 'start', 'step failed: assert journal B5_VenimHort = 50')

    def test_an_answer_without_stage_70_fails_rung_7(self):
        # the gifts and the lower entries without the notice's 70: the stage stays at 60
        gifts = [x for x in HORTATOR_GIFTS if 'B5_RedoranHort, index 70' not in x]
        talks = HORTATOR_TALKS[:1] + (('Redoran Hortator', 5406, gifts),) + HORTATOR_TALKS[2:]
        self.assertFails(self.run_hortator(talks=talks), 7, 'hortator',
                         'step failed: waitfor journal B5_RedoranHort = 70')

    def test_the_hortator_not_kept_over_the_load_fails_rung_9(self):
        lines = self.run_hortator(change={('dbg quest B5_RedoranHort', 1): {'out': [
            'B5_RedoranHort (B5_RedoranHort): not started; 4 stages']}})
        self.assertFails(lines, 9, 'hortatorkept', 'waitfor line "(B5_RedoranHort): stage 70 now, finished"')

    def test_the_hortator_read_back_active_fails_rung_9(self):
        # the add-ons' finished mark lost from the build's journal table
        lines = self.run_hortator(change={('dbg quest B5_RedoranHort', 1): {'out': [
            'Redoran Hortator (B5_RedoranHort): stage 70 now, active; 4 stages']}})
        self.assertFails(lines, 9, 'hortatorkept', 'waitfor line "(B5_RedoranHort): stage 70 now, finished"')


BERO = 'quests/main/from_redoran_hortator_to_bero_vote'
BERO_STEPS = 427   # tools/macro_library.py expands it to that many steps (each until's body once)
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


class BeroTests(unittest.TestCase):
    """Rung 47 as a waypoint entry (quests/main/from_redoran_hortator_to_bero_vote): from the save redoran_hortator, on
    foot out of Sarethi Manor to Llether Vari's shop in the Manor District, six Open scrolls bought on his Barter page,
    out of the District and a run over Ald-ruhn to its silt strider, two paid rides (Navam Veran's to Balmora, Selvil
    Sareloth's to Vivec) with the gold read before and after, on foot over Vivec to St. Olms and down into the Haunted
    Manor; its inner door's lock opened by the scrolls cast until it reads 0, the door used (into its own room), the
    hinged door crossed; Dram Bero asked by his topic row and its second choice: his vote, B6_BeroHort 50, kept over
    bero_vote."""

    SAVED = {'map': 'ria304099872',
             'journal': dict(HortatorTests.SAVED['journal'], B5_RedoranHort=70, B8_MeetVivec=1),
             # rung 29 cast the last Open scroll (quests/main/seg_kept_milo_freed: sc_ondusisunhinging 0)
             'items': dict(HortatorTests.SAVED['items'], gold_001=saved_gold(BERO), hortatorring=1, bk_saryoni_note=1,
                           bk_nerevarinenotice=1, sc_ondusisunhinging=0)}
    PASS = held_by([], 'the road 10 legs, 10 without a teleport; magic items cast: beroopen (sc_ondusisunhinging); '
                       'services used: striderback (Travel to Balmora, %d gold), stridervivec (Travel to Vivec, %d '
                       'gold); purchases played: scrollbuy (6 sc_ondusisunhinging from Llether Vari for %d gold)' % (
                           stage_fare(BERO, 'striderback'), stage_fare(BERO, 'stridervivec'),
                           paid('llether vari', 'sc_ondusisunhinging', 6, BERO)))

    def run_bero(self, **kw):
        return BeroRun(quest=BERO, total=BERO_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    assertFails = LadderTests.assertFails
    assertFailsOutside = MiloFreedTests.assertFailsOutside

    def test_the_waypoint_starts_where_the_hortator_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(BERO)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'redoran_hortator', 'from': HORTATOR})
        self.assertEqual(e['header']['saves'], ['bero_vote'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (BERO + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[BERO]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), BERO_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_redoran_hortator.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_redoran_hortator.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the start reads the Hortator's kept state, Dram Bero not yet asked and no Open scroll left from rung 29
        self.assertEqual(start - kept, {'assert journal B6_BeroHort = 0', 'assert item sc_ondusisunhinging = 0'})
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_bero_vote.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept, {'assert map ria304099872', 'assert map %s' % HAUNTED,
                                        'assert journal B6_BeroHort = 50'})
        texts = [t for _, t in steps]
        # the Barter page's goodbye, the two rides by the caravaners' Travel rows and Dram Bero's topic row and its
        # second choice; no item given, journal set, lock opened, kill or teleport by the console
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['goodbye', 'service:travel', 'service:travel', 'topic:hlaalu_hortator', 'choice:2',
                                 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith('waitfor line "killed, ') or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack', 'dbg cast', 'aw_magic'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'set gamehour', 'addtopic', 'dbg topic',
                                                            'dbg unlock', 'dbg doorlocks', 'dbg god', 'dbg vanish',
                                                            'aw_placed aim', 'dbg aim', 'positioncell'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # the door's lock only read (the lock under the crosshair, as its focus box shows it), never set by the console
        self.assertEqual({t for t in texts if t.startswith('dbg door ')}, {'dbg door security'})
        # on foot but for the two paid rides, the gold read before and after each
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount', 'dbg view walk '))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'dbg goto ref %d walk path' % SARETHI_EXIT, 'dbg interact ref %d walk path' % SARETHI_EXIT,
            'waitfor map rie242a8d69e timeout 300',
            'dbg goto ref %d walk path' % LLETHER_DOOR, 'dbg interact ref %d walk path' % LLETHER_DOOR,
            'waitfor map %s timeout 300' % LLETHER_SHOP,
            'dbg interact ref %d walk path' % LLETHER_REF,
            'dbg goto ref %d walk path' % LLETHER_OUT, 'dbg interact ref %d walk path' % LLETHER_OUT,
            'waitfor map rie242a8d69e timeout 300',
            'dbg goto ref %d walk path' % DISTRICT_OUT, 'dbg interact ref %d walk path' % DISTRICT_OUT,
            'waitfor map vf0881 timeout 300',
            'dbg goto ref %d run path' % NAVAM_REF,
            'player->getitemcount gold_001', 'dbg interact ref %d walk path' % NAVAM_REF, 'dbg travel ride balmora',
            'waitfor map balmora timeout 300', 'player->getitemcount gold_001',   # after the ride and before the next
            'dbg interact ref 270749 walk path', 'dbg travel ride vivec',
            'waitfor map vivec_city timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref %d walk path' % OLMS_DOOR, 'dbg interact ref %d walk path' % OLMS_DOOR,
            'waitfor map %s timeout 300' % OLMS_PLAZA,
            'dbg goto ref %d walk path' % MANOR_DOWN, 'dbg interact ref %d walk path' % MANOR_DOWN,
            'waitfor map %s timeout 300' % HAUNTED,
            'dbg goto ref %d walk path' % BERO_DOOR, 'dbg interact ref %d walk path' % BERO_DOOR,
            'dbg goto ref %d walk path' % BERO_HINGE, 'dbg interact ref %d walk path' % BERO_HINGE,
            'dbg view walk %d %d' % BeroRun.NEAR, 'dbg view walk %d %d' % BeroRun.FAR,
            'dbg interact ref %d walk path' % BERO_REF])
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith(('dbg fly', 'dbg travel walk'))
                          or t.endswith(' fly')])
        # the scrolls cast in turns, each read back by the lock (a command step of its own, so the loop's end sees its
        # line), six at most, one per scroll bought
        i = texts.index('until line "lock 0 (data 50)" tries 6')
        self.assertEqual(texts[i + 1:i + 7], ['-attack', 'sleep 1', '+attack', 'waitfor line "(cast once): " timeout 30',
                                              'dbg door security', 'end'])
        self.assertEqual(sum(c for item, c in ql_stage(BERO, 'scrollbuy')['wares'] if item == 'sc_ondusisunhinging'), 6)
        # the inner door's leg ends on the use's own outcome, never on the map (the same one before and after)
        leg = texts[texts.index('echo ladder berodoor: leg 1 of 2, the Haunted Manor\'s inner door used, a load door into '
                                'the same room, reference %d' % BERO_DOOR):
                    texts.index('echo ladder berodoor: leg 2 of 2, through the hinged door on the way, reference %d'
                                % BERO_HINGE)]
        i = leg.index('until line "interact: done: door used" tries 4')
        self.assertIn('dbg interact ref %d walk path' % BERO_DOOR, leg[i:i + 8])
        self.assertFalse([t for t in leg if t.startswith(('until map ', 'waitfor map '))])
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (NAVAM_REF, 270749, OLMS_DOOR):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (SARETHI_EXIT, LLETHER_DOOR, LLETHER_REF, LLETHER_OUT, DISTRICT_OUT, MANOR_DOWN, BERO_DOOR, BERO_HINGE,
                    BERO_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[BERO]['stages'] if s['kind'] == 'road'], [1, 1, 1, 1])

    def test_the_rung_passes_with_the_door_opened_and_bero_asked(self):
        lines = self.run_bero()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] * 4 + ['reached'] + ['door used'] * 2 +
                         ['reached', 'door used', 'door opened'])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        self.assertIn(('bero', 7), rungs)
        self.assertIn(('berokept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'topic:hlaalu hortator: topic "Hlaalu Hortator", INFO entry 5501',
            'choice:2: topic "Hlaalu Hortator", INFO entry 5502'])
        # the gold read before and after each ride, lower by each fare, after the six scrolls
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse = self.SAVED['items']['gold_001'] - paid('llether vari', 'sc_ondusisunhinging', 6, BERO)
        back, on = stage_fare(BERO, 'striderback'), stage_fare(BERO, 'stridervivec')
        self.assertEqual(gold, [purse, purse - back, purse - back, purse - back - on])
        # one scroll failed (the ladder's first cast), the second opened the lock: four left
        self.assertEqual([x for x in lines if x.startswith('Used Scroll')], [
            "Used Scroll of Ondusi's Unhinging (cast once): 1 effects, 5 left.",
            "Used Scroll of Ondusi's Unhinging (cast once): 1 effects, 4 left."])

    def test_the_lock_opened_by_the_first_or_the_last_scroll_passes(self):
        for fails in (0, 5):
            with self.subTest(fails=fails):
                lines = self.run_bero(fails=fails)
                v, line = judge(lines)
                self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
                self.assertEqual(len([x for x in lines if x.startswith('Used Scroll')]), fails + 1)

    def test_six_scrolls_that_never_open_the_lock_fail_the_cast_stage(self):
        lines = self.run_bero(fails=6)
        self.assertFailsOutside(lines, 'beroopen', 'step failed: ', 'until line "lock 0 (data 50)" tries 6')
        self.assertFalse([x for x in lines if x.startswith('interact: start: door in_velothismall_ndoor_01, reference '
                                                           '%d' % BERO_DOOR)])

    def test_the_old_report_of_the_door_into_its_own_room_fails_its_leg(self):
        # before INTERACT-SAME-MAP-DOOR-NOTHING-HAPPENED-75 the watch said nothing happened (the map the same before and
        # after): four uses, the leg fails by name and Dram Bero is never asked
        lines = self.run_bero(same=True)
        self.assertFails(lines, 2, 'berodoor', 'leg 1 of 2', 'until line "interact: done: door used" tries 4')
        self.assertFalse([x for x in lines if x.startswith('interact: start: person dram bero')])

    def test_a_hinged_door_that_never_opens_fails_its_leg(self):
        lines = self.run_bero(shut=True)
        self.assertFails(lines, 2, 'berodoor', 'leg 2 of 2', 'until line "interact: done: door opened" tries 4')

    def test_too_little_gold_for_the_scrolls_fails_the_buy(self):
        poor = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=100))
        lines = self.run_bero(saved=poor)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage scrollbuy, outside the ladder): '),
                        '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: person navam veran')])

    def test_a_save_with_scrolls_left_fails_the_start(self):
        left = dict(self.SAVED, items=dict(self.SAVED['items'], sc_ondusisunhinging=2))
        self.assertFails(self.run_bero(saved=left), 0, 'start', 'step failed: assert item sc_ondusisunhinging = 0')

    def test_an_answer_without_the_vote_fails_rung_7(self):
        talks = BERO_TALKS[:1] + (('Hlaalu Hortator', 5503, []),) + BERO_TALKS[2:]
        self.assertFails(self.run_bero(talks=talks), 7, 'bero', 'step failed: waitfor journal B6_BeroHort = 50')

    def test_the_vote_not_kept_over_the_load_fails_rung_9(self):
        lines = self.run_bero(change={('dbg quest B6_BeroHort', 1): {'out': [
            'Hlaalu Hortator (B6_BeroHort): not started; 3 stages']}})
        self.assertFails(lines, 9, 'berokept', 'waitfor line "(B6_BeroHort): stage 50 now, active"')


NAMING = 'quests/main/from_bero_vote_to_urshilaku_nerevarine'
NAMING_STEPS = 397   # tools/macro_library.py expands it to that many steps (each until's body once)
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


class NamingTests(unittest.TestCase):
    """Rung 48 as a waypoint entry (quests/main/from_bero_vote_to_urshilaku_nerevarine): from the save bero_vote, out of
    St. Olms' Haunted Manor on foot (the hinged door, the back rooms' door into the same room, the front door, the
    Plaza's west door), a run to Vivec's silt strider, three paid rides (Adondasi Sadalvel's to Balmora, Selvil
    Sareloth's to Ald-ruhn, Navam Veran's to Khuul) with the gold read before and after, the run east to the Urshilaku
    camp and into the Ashkhan's yurt; Sul-Matuul asked for his counsel (B1_UnifyUrshilaku 1), the need, the curse of
    Dagoth Ur, the False Gods, the Moon-and-Star and the duty (5 to 25), then to name the player (50, the Teeth), kept
    over urshilaku_nerevarine."""

    SAVED = {'map': HAUNTED,
             'journal': dict(BeroTests.SAVED['journal'], B6_BeroHort=50),
             # the Open scrolls bero_vote holds are the rolls' (one to six cast): the ladder's run cast two
             'items': dict(BeroTests.SAVED['items'], gold_001=saved_gold(NAMING), sc_ondusisunhinging=4)}
    PASS = held_by([], 'the road 9 legs, 9 without a teleport; services used: striderback (Travel to Balmora, %d gold), '
                       'strider (Travel to Ald-ruhn, %d gold), striderkhuul (Travel to Khuul, %d gold)' % (
                           stage_fare(NAMING, 'striderback'), stage_fare(NAMING, 'strider'),
                           stage_fare(NAMING, 'striderkhuul')))

    def run_naming(self, **kw):
        return NamingRun(quest=NAMING, total=NAMING_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    assertFails = LadderTests.assertFails
    assertFailsOutside = MiloFreedTests.assertFailsOutside

    def test_the_waypoint_starts_where_the_bero_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(NAMING)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'bero_vote', 'from': BERO})
        self.assertEqual(e['header']['saves'], ['urshilaku_nerevarine'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (NAMING + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[NAMING]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), NAMING_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_bero_vote.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_bero_vote.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the start reads Dram Bero's kept state, and Sul-Matuul's naming not begun
        self.assertEqual(start - kept, {'assert journal B1_UnifyUrshilaku = 0'})
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_urshilaku_nerevarine.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept, {'assert map %s' % HAUNTED, 'assert map ridb50846d67',
                                        'assert journal B1_UnifyUrshilaku = 50', 'assert item teeth = 1'})
        texts = [t for _, t in steps]
        # the three rides by the caravaners' Travel rows and Sul-Matuul's rows in the order his answers name them; no
        # item given, journal set, lock opened, kill or teleport by the console
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['service:travel'] * 3 + [
            'topic:counsel_of_sul-matuul', 'choice:1', 'topic:urshilaku_nerevarine', 'topic:need',
            'topic:curse_of_dagoth_ur', 'topic:false_gods', 'topic:moon-and-star', 'topic:duty',
            'topic:urshilaku_nerevarine', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith('waitfor line "killed, ') or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack', 'dbg cast', 'aw_magic', 'dbg door '))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'set gamehour', 'addtopic', 'dbg topic',
                                                            'dbg unlock', 'dbg doorlocks', 'dbg god', 'dbg vanish',
                                                            'aw_placed aim', 'dbg aim', 'positioncell'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith(('dbg fly', 'dbg travel walk'))
                          or t.endswith(' fly')])
        # on foot but for the three paid rides, the gold read before and after each
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount', 'dbg view walk '))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'dbg goto ref %d walk path' % BERO_HINGE, 'dbg interact ref %d walk path' % BERO_HINGE,
            'dbg view walk %d %d' % BeroRun.FAR, 'dbg view walk %d %d' % BeroRun.NEAR,
            'dbg goto ref %d walk path' % MANOR_BACK, 'dbg interact ref %d walk path' % MANOR_BACK,
            'dbg goto ref %d walk path' % MANOR_FRONT, 'dbg interact ref %d walk path' % MANOR_FRONT,
            'waitfor map %s timeout 300' % OLMS_PLAZA,
            'dbg goto ref %d walk path' % PLAZA_WEST, 'dbg interact ref %d walk path' % PLAZA_WEST,
            'waitfor map vivec_city timeout 300',
            'dbg goto ref %d run path' % ADONDASI_REF,
            'player->getitemcount gold_001', 'dbg interact ref %d walk path' % ADONDASI_REF, 'dbg travel ride balmora',
            'waitfor map balmora timeout 300', 'player->getitemcount gold_001',
            'dbg interact ref %d walk path' % SELVIL_REF, 'dbg travel ride ald-ruhn',
            'waitfor map vf0801 timeout 300', 'player->getitemcount gold_001',
            'dbg interact ref %d walk path' % NAVAM_REF, 'dbg travel ride khuul',
            'waitfor map vf0267 timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref %d run path' % ASHKHAN_DOOR,
            'dbg goto ref %d walk path' % ASHKHAN_DOOR, 'dbg interact ref %d walk path' % ASHKHAN_DOOR,
            'waitfor map ridb50846d67 timeout 300',
            'dbg goto ref %d walk path' % SUL_MATUUL_REF, 'dbg interact ref %d walk path' % SUL_MATUUL_REF])
        # the back rooms' door into the same room ends its leg on the use's own outcome, never on a map
        leg = texts[texts.index('echo ladder manorout: leg 3 of 4, the back rooms\' door used, a load door into the '
                                'same room, reference %d' % MANOR_BACK):
                    texts.index('echo ladder manorout: leg 4 of 4, through the front of the Haunted Manor to its door up '
                                'to St. Olms Plaza, reference %d' % MANOR_FRONT)]
        self.assertIn('until line "interact: done: door used" tries 4', leg)
        self.assertFalse([t for t in leg if t.startswith(('until map ', 'waitfor map '))])
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (ADONDASI_REF, SELVIL_REF, NAVAM_REF, ASHKHAN_DOOR):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (BERO_HINGE, MANOR_BACK, MANOR_FRONT, PLAZA_WEST, SUL_MATUUL_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[NAMING]['stages'] if s['kind'] == 'road'], [1, 1, 1])

    def test_the_rung_passes_with_three_paid_rides_and_the_naming(self):
        lines = self.run_naming()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], [
            'door opened', 'reached', 'door used', 'door used', 'door used', 'reached', 'reached', 'door used',
            'reached'])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        self.assertIn(('urshilakukept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'topic:counsel of sul-matuul: topic "counsel of Sul-Matuul", INFO entry 4801',
            'choice:1: topic "counsel of Sul-Matuul", INFO entry 4802',
            'topic:urshilaku nerevarine: topic "Urshilaku Nerevarine", INFO entry 4803',
            'topic:need: topic "need", INFO entry 4804',
            'topic:curse of dagoth ur: topic "curse of Dagoth Ur", INFO entry 4805',
            'topic:false gods: topic "False Gods", INFO entry 4806',
            'topic:moon-and-star: topic "Moon-and-Star", INFO entry 4807',
            'topic:duty: topic "duty", INFO entry 4808',
            'topic:urshilaku nerevarine: topic "Urshilaku Nerevarine", INFO entry 4809'])
        # the gold read before and after each ride, lower by each fare
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse = self.SAVED['items']['gold_001']
        a, s, k = (stage_fare(NAMING, 'striderback'), stage_fare(NAMING, 'strider'),
                   stage_fare(NAMING, 'striderkhuul'))
        self.assertEqual(gold, [purse, purse - a, purse - a, purse - a - s, purse - a - s, purse - a - s - k])
        # each index rises from the one before: 1, 5, 10, 15, 20, 25, 50
        ups = [int(x.split()[-1].rstrip(')')) for x in lines
               if x.startswith('Event: Journal updated (id: B1_UnifyUrshilaku')]
        self.assertEqual(ups, [1, 5, 10, 15, 20, 25, 50])

    def test_the_leaf_shut_after_the_load_passes(self):
        v, line = judge(self.run_naming(open_at_start=False))
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))

    def test_a_hinged_door_that_never_opens_fails_its_leg(self):
        lines = self.run_naming(shut=True)
        self.assertFails(lines, 2, 'manorout', 'leg 1 of 4', 'until line "interact: done: door opened" tries 4')

    def test_the_old_report_of_the_back_rooms_door_fails_its_leg(self):
        lines = self.run_naming(same=True)
        self.assertFails(lines, 2, 'manorout', 'leg 3 of 4', 'until line "interact: done: door used" tries 4')
        self.assertFalse([x for x in lines if x.startswith('interact: start: person adondasi sadalvel')])

    def test_a_save_with_the_naming_begun_fails_the_start(self):
        begun = dict(self.SAVED, journal=dict(self.SAVED['journal'], B1_UnifyUrshilaku=1))
        self.assertFails(self.run_naming(saved=begun), 0, 'start',
                         'step failed: assert journal B1_UnifyUrshilaku = 0')

    def test_an_answer_without_the_teeth_fails_the_naming(self):
        named = [x for x in NAMED_EVENTS if 'teeth' not in x]
        talks = NAMED_TALKS[:8] + (('Urshilaku Nerevarine', 4809, named),) + NAMED_TALKS[9:]
        lines = self.run_naming(talks=talks)
        v, line = judge(lines)
        self.assertIn('(stage named', line, '\n'.join(v.lines()))
        self.assertIn('assert item teeth = 1', line)

    def test_an_answer_without_stage_50_fails_rung_7(self):
        named = [x for x in NAMED_EVENTS if 'B1_UnifyUrshilaku, index 50' not in x]
        talks = NAMED_TALKS[:8] + (('Urshilaku Nerevarine', 4809, named),) + NAMED_TALKS[9:]
        self.assertFails(self.run_naming(talks=talks), 7, 'named',
                         'step failed: waitfor journal B1_UnifyUrshilaku = 50')

    def test_the_curse_answered_without_its_index_fails_rung_7(self):
        talks = NAMED_TALKS[:4] + (('curse of Dagoth Ur', 4805, []),) + NAMED_TALKS[5:]
        lines = self.run_naming(talks=talks)
        self.assertFails(lines, 7, 'curse', 'step failed: waitfor journal B1_UnifyUrshilaku = 10')
        # the run stops there: the False Gods never asked
        self.assertFalse([x for x in lines if x.startswith('Event: Journal updated (id: B1_UnifyUrshilaku, index 15)')])
        self.assertTrue([x for x in lines if x.startswith('Event: Journal updated (id: B1_UnifyUrshilaku, index 5)')])

    def test_the_naming_read_back_active_fails_rung_9(self):
        lines = self.run_naming(change={('dbg quest B1_UnifyUrshilaku', 1): {'out': [
            'Urshilaku Nerevarine (B1_UnifyUrshilaku): stage 50 now, active; 7 stages']}})
        self.assertFails(lines, 9, 'urshilakukept', 'waitfor line "(B1_UnifyUrshilaku): stage 50 now, finished"')


class RoadNeedsTests(unittest.TestCase):
    """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rungs 28 to 36: a goto or interact step that keeps the teleport fallback (auto)
    stands only in a road stage that names the capability it needs (its needs, one of NEEDS), or in a road segment
    shared with the earlier rungs whose switch to the walk is that segment's owner's (SHARED); every other one walks
    (walk path)."""

    ENTRIES = (MINISTRY, FREED, HOLAMAYAN, PROPHECIES, BACK, TOLD, KOGORUHN, TOKENS, KEY, SHIELD, RIDDLE, CAVERN, TRIALS,
               SARETHI, VENIM, COUNCIL, CHALLENGE, DUEL, HORTATOR, BERO, NAMING)
    NEEDS =('the walk across map borders', 'a silt strider ride', 'a boat ride', 'a guild guide', 'Levitate',
             'a walk off the path grid')
    SHARED = ('seg_spared_door_leg', 'seg_walked_door_leg', 'seg_urshilaku_door_out', 'seg_walk_to_door')

    def test_every_kept_teleport_names_its_need(self):
        kept = set()
        for entry in self.ENTRIES:
            path = ROOT / 'tests' / 'macros' / (entry + '.awdbg')
            calls = {no: t.split()[1].split('/')[-1] for no, t in script_lines(path) if t.startswith('call ')}
            spec = {s['id']: s for s in ql.QUESTS[entry]['stages']}
            stage = None
            for no, t in chain_lines(path):
                m = re.match(r'^echo ladder ([a-z0-9]+):', t)
                if m:
                    stage = m.group(1)
                if not re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)( path)?$', t):
                    continue
                with self.subTest(entry=entry, stage=stage, step=t, segment=calls.get(no)):
                    if calls.get(no) in self.SHARED:
                        continue
                    kept.add((entry, stage))
                    self.assertEqual(spec[stage]['kind'], 'road')
                    self.assertIn(spec[stage].get('needs'), self.NEEDS)
        # none since v0.0.75: rung 28's flight and road from Balmora, rung 30's docks and path, rung 32's dock and rung
        # 33's canton, port and camp (msqtail75: the walk off the grid to Blatta Hateria, the run up Holamayan's island
        # and back down, the runs from Ebonheart to Vivec's grid, over Ald-ruhn's map border and from Khuul to the camp),
        # and rung 35's road to Kogoruhn (msqkogo75: eight runs over the open world's map borders) are played
        self.assertFalse(kept)
        self.assertNotIn('needs', {s['id']: s for s in ql.QUESTS[TOKENS]['stages']}['kogoruhn'])
        spec = {s['id']: s for s in ql.QUESTS[HOLAMAYAN]['stages']}
        self.assertNotIn('needs', spec['docks'])
        self.assertNotIn('needs', spec['path'])
        self.assertNotIn('needs', {s['id']: s for s in ql.QUESTS[BACK]['stages']}['dock'])
        spec = {s['id']: s for s in ql.QUESTS[TOLD]['stages']}
        self.assertFalse([s for s in ('canton', 'port', 'camp') if 'needs' in spec[s]])

    def test_the_kept_teleports_are_the_assisted_legs_only(self):
        # the assisted door leg: each call for a stage that names its need; none in these rungs since v0.0.75 (rung 33's
        # canton and camp and rung 35's road to Kogoruhn run and walked)
        callers = []
        for entry in self.ENTRIES:
            for no, t in script_lines(ROOT / 'tests' / 'macros' / (entry + '.awdbg')):
                if t.startswith('call quests/main/seg_assisted_door_leg '):
                    stage = t.split()[2]
                    callers.append((entry, stage))
                    spec = {s['id']: s for s in ql.QUESTS[entry]['stages']}
                    self.assertIn(spec[stage].get('needs'), self.NEEDS)
        self.assertEqual(callers, [])   # since v0.0.75
        walked = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_fought_door_leg.awdbg')
                  if t.startswith('dbg interact ')]
        self.assertEqual(walked, ['dbg interact ref $4 walk path'])


class RungRecordTests(unittest.TestCase):
    """The rungs from 16 on keep their own record in the game folder (docs/FS-UAE-DEVELOPMENT.md, "Shots and console
    logs"): a console log a segment (dbg logtofile rNN-STAGE at each road leg, start, kit, fight, conversation and kept
    stage) and a named still at each look point (dbg screenshot after the arrival, the window opened, each journal
    index waited for and the reload). A name the engine refuses (other than letters, digits, - and _, or over 26) would
    lose the record without failing the run, so the names are held here."""

    ENTRIES = {16: BOW, 17: NIBANI, 18: SIXTH, 19: RAESA, 20: MOUTH, 21: CAVES, 22: GARES, 23: CURE, 24: FYR, 25: YAGRUM, 26: CURED, 27: RECALLED,
               28: MINISTRY, 29: FREED, 30: HOLAMAYAN, 31: PROPHECIES, 32: BACK, 33: TOLD, 34: KOGORUHN, 35: TOKENS, 36: KEY,
               37: SHIELD, 38: RIDDLE, 39: CAVERN, 40: TRIALS, 41: SARETHI, 42: VENIM, 43: COUNCIL,
               44: CHALLENGE, 45: DUEL, 46: HORTATOR, 47: BERO, 48: NAMING}
    NAME = re.compile(r'^[A-Za-z0-9_-]{1,26}$')

    def steps(self, entry):
        return [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (entry + '.awdbg'))]

    def test_every_log_and_still_name_is_one_the_engine_takes(self):
        for rung, entry in self.ENTRIES.items():
            for t in self.steps(entry):
                if t.startswith(('dbg logtofile ', 'dbg screenshot ')):
                    name = t.split()[2]
                    self.assertRegex(name, self.NAME, '%s: %s' % (entry, t))
                    if t.startswith('dbg logtofile '):
                        self.assertTrue(name.startswith('r%d-' % rung), '%s: %s' % (entry, t))

    def test_each_leg_and_conversation_has_its_log_and_each_look_point_its_still(self):
        for rung, entry in self.ENTRIES.items():
            steps = self.steps(entry)
            logs = [t for t in steps if t.startswith('dbg logtofile ')]
            self.assertEqual(len(logs), len(set(logs)), entry)
            for i, t in enumerate(steps):
                if re.match(r'^echo ladder [a-z]+: leg \d+ of \d+', t) or t.startswith('echo ladder start:'):
                    self.assertTrue(steps[i + 1].startswith('dbg logtofile r%d-' % rung), '%s: %s' % (entry, t))
                if t.startswith(('waitfor line "interact: done: dialogue opened"', 'waitfor journal ')) or \
                        t.startswith('waitfor line "Game restored"'):
                    j = i
                    if t.startswith('waitfor line "Game restored"'):
                        # the load is mechanics/saves/console_quickload (DBG-SAVE-LOAD-CONSOLE-75): its two branches
                        # each wait for the line; the step after its end, then the still
                        j = steps.index('end', i) if steps[i + 1] in ('else', 'end') else i
                        j += 1
                    nxt = steps[j + 1]
                    self.assertTrue(nxt.startswith('dbg screenshot '), '%s: %s' % (entry, t))

    def test_a_fight_or_a_search_is_waited_for_by_its_last_line(self):
        # dbg npcattack and dbg npcloot print a first line of their own as the step runs (engine/aga/src/aw_fight.c:
        # "dbg WORD: NAME (reference R, ID), N units away; the limit S s"), and a wait sees the step before's lines:
        # a wait for the bare prefix ends at once (rung 16 on v0.0.74, 2026-12-18: 'waitfor line "dbg npcloot: "'
        # ended before the body opened, and the OK line came 2.4 s after its one second). The wait is for the last
        # line, at map, and the result line is read in the step after it.
        first = ('dbg npcloot: Wraith of Sul-Senipul (reference 372238, wraith_sul_senipul), 33 units away; the '
                 'limit 60 s')
        for rung, entry in self.ENTRIES.items():
            steps = self.steps(entry)
            for i, t in enumerate(steps):
                m = re.match(r'^dbg (npcattack|npcloot) ', t)
                if not m:
                    continue
                if steps[i - 1].startswith('until dead '):
                    # a fight played in turns while the foe lives (rung 22 since v0.0.75-dev2): the loop's end reads
                    # his death, a state (the command's end lines can come while a box's handler runs, unseen by the
                    # step it interrupted), and the verdict reads the last result line
                    self.assertRegex(steps[i + 1], r'^sleep [0-9.]+$', entry)
                    self.assertEqual(steps[i + 2], 'end', entry)
                    continue
                wait = re.match(r'^waitfor line "([^"]*)" timeout [0-9.]+$', steps[i + 1])
                self.assertTrue(wait, '%s: %s' % (entry, steps[i + 1]))
                self.assertEqual(wait.group(1), 'dbg %s: at map' % m.group(1), '%s: %s' % (entry, steps[i + 1]))
                self.assertNotIn(wait.group(1), first.replace('npcloot', m.group(1)))
                self.assertRegex(steps[i + 2], r'^waitfor line "dbg %s: OK" timeout 1$' % m.group(1), entry)


class _ChartLib:
    """A library of the entries named, each with its last-pass row (None: none recorded)."""
    def __init__(self, entries):
        self.entries = {n: {'name': n, 'header': {'last-pass': lp} if lp else {'what': n}, 'errors': []}
                        for n, lp in entries.items()}

    def get(self, name):
        return self.entries.get(name)


class ChartTests(unittest.TestCase):
    """The chart (tools/quest_ladder.py CHART): every quest of the main quest a row, every row a status."""
    KEYS = {'id', 'part', 'title', 'reference', 'order', 'journals', 'rungs', 'checks', 'condition', 'master', 'other',
            'route'}

    @staticmethod
    def ml():
        import macro_library as ml
        return ml

    def test_every_journal_of_the_main_quest_is_in_one_row(self):
        ids = [j.lower() for r in ql.CHART for j, _ in r['journals']]
        # the master's main quest: 104 journals with 366 indexes (Morrowind.esm, read on v0.0.74-dev7)
        self.assertEqual(len(ids), 104)
        self.assertEqual(len(set(ids)), 104)
        self.assertEqual(sum(len(s) for r in ql.CHART for _, s in r['journals']), 366)
        for r in ql.CHART:
            for j, s in r['journals']:
                self.assertEqual(list(s), sorted(set(s)), j)
            for j, s in r.get('other', ()):
                self.assertNotIn(j.lower(), ids)
                self.assertIn('master', r)
            # a route's journals belong to other quests (a house's own): never a main quest journal, never counted
            # among the 104, each in one row's route only, its indexes the master's in order
            for j, s in r.get('route', ()):
                self.assertNotIn(j.lower(), ids)
                self.assertEqual(list(s), sorted(set(s)), j)
        route = [j.lower() for r in ql.CHART for j, _ in r.get('route', ())]
        self.assertEqual(len(route), len(set(route)))

    def test_the_redoran_route_holds_the_rescue_of_sarethis_son(self):
        # Morrowind.esm: HR_RescueSarethi's journal indexes 10, 50, 70 and 100; rung 41 sets 10, rung 42 the rest
        row = [r for r in ql.CHART if r['id'] == 'redoran'][0]
        self.assertEqual(row['route'], (('HR_RescueSarethi', (10, 50, 70, 100)),))
        sys.path.insert(0, str(ROOT / 'tools'))
        ml = self.ml()
        it = [x for x in ml.chart_rows(ml.Library(ROOT), rows=[]) if x['row']['id'] == 'redoran'][0]
        self.assertIn(SARETHI, it['rungs'])
        self.assertIn(VENIM, it['rungs'])
        self.assertIn(COUNCIL, it['rungs'])
        self.assertIn(CHALLENGE, it['rungs'])
        self.assertIn(DUEL, it['rungs'])
        self.assertIn(HORTATOR, it['rungs'])
        self.assertEqual(it['route'], {'HR_RescueSarethi': [10, 50, 70, 100]})
        self.assertEqual(it['state'], 'WRITTEN')

    def test_every_index_a_rung_sets_is_one_the_master_has(self):
        rows = {j.lower(): s for r in ql.CHART for j, s in tuple(r['journals']) + tuple(r.get('route', ()))}
        for name, spec in ql.QUESTS.items():
            for st in spec['stages']:
                # the stage's journal, and a second index its own step sets (an effect row of also_sets)
                also = [(m.group('quest'), int(m.group('index'))) for rx, _ in st.get('effects', ())
                        for m in (ql.ALSO.match(rx),) if m]
                for j, ix in ([st['journal']] if st.get('journal') else []) + also:
                    self.assertIn(j.lower(), rows, '%s %s' % (name, st['id']))
                    self.assertIn(ix, rows[j.lower()], '%s %s: %s %d' % (name, st['id'], j, ix))

    def test_a_second_index_an_answer_sets_is_read_back_from_its_effect_row(self):
        # Athyn Sarethi's vote sets B5_SarethiHort 50 (its journal) and HR_RescueSarethi 100 (an effect row): the chart
        # counts both; a row that only looks like one (another line, another form) is not read as an index
        rx, what = ql.also_sets('HR_RescueSarethi', 100)
        self.assertEqual(ql.ALSO.match(rx).group('quest', 'index'), ('HR_RescueSarethi', '100'))
        self.assertTrue(re.match(rx, 'Event: Journal updated (id: HR_RescueSarethi, index 100)'))
        self.assertFalse(re.match(rx, 'Event: Journal updated (id: HR_RescueSarethi, index 10)'))
        self.assertIsNone(ql.ALSO.match(r'^Event: Item added \(id: key_venimmanor, count 1\b'))
        self.assertIsNone(ql.ALSO.match(r'^Event: Journal updated \(id: HR_RescueSarethi, index \d+\)'))
        ml = self.ml()
        self.assertIn(('hr_rescuesarethi', 100), ml.chart_cover(ql)[VENIM])
        self.assertIn(('b5_sarethihort', 50), ml.chart_cover(ql)[VENIM])

    def test_every_rung_covers_a_row_and_every_named_rung_is_one(self):
        ids = {j.lower() for r in ql.CHART for j, _ in tuple(r['journals']) + tuple(r.get('route', ()))}
        named = {n for r in ql.CHART for n in r['rungs']} | {
            n for r in ql.CHART for c in r.get('checks', ()) for n in c['rungs']}
        self.assertLessEqual(named, set(ql.QUESTS))
        for name, spec in ql.QUESTS.items():
            sets = {s['journal'][0].lower() for s in spec['stages'] if s.get('journal')}
            self.assertTrue(sets & ids or name in named, '%s covers no row of the chart' % name)

    def test_what_the_master_does_is_read_not_left_open(self):
        # every condition and check says what the masters' rows and scripts do; none is left to be read
        texts = [r.get('condition', '') for r in ql.CHART] + [
            c['what'] for r in ql.CHART for c in r.get('checks', ())]
        self.assertEqual([x for x in texts if 'to be read' in x], [])
        # the bypass: six greetings, each setting one back-door journal the chart holds, at the master's level 20
        bypass = [r for r in ql.CHART if r['id'] == 'bypass'][0]['condition']
        journals = {j for r in ql.CHART for j, _ in r['journals']}
        doors = ['B8_BackDoor%d' % i for i in range(1, 7)]
        self.assertEqual([d for d in doors if d not in bypass or d not in journals], [])
        self.assertIn('level 20 or more', bypass)
        # Sleepers Awake: 7 set by nothing, 50 by Tribunal's AzuraEnd beside the end of the main quest
        finish = {c['id']: c['what'] for r in ql.CHART for c in r.get('checks', ())}['finish']
        self.assertIn('A1_SleepersAwake 7 set by no script and no dialogue row', finish)
        self.assertIn("A1_SleepersAwake 50 set by Tribunal's AzuraEnd", finish)

    def test_rows_are_data_and_cite_their_reference_by_title_and_revision(self):
        parts = [p for p, _ in ql.CHART_PARTS]
        self.assertEqual(len(parts), len(set(parts)))
        self.assertEqual(len({r['id'] for r in ql.CHART}), len(ql.CHART))
        for ref in [ql.CHART_REFERENCE] + [r['reference'] for r in ql.CHART if r['reference']]:
            self.assertIsInstance(ref, tuple)
            self.assertEqual(len(ref), 2)
            self.assertTrue(ref[0].startswith('Morrowind:'), ref)
            self.assertIsInstance(ref[1], int)
            self.assertGreater(ref[1], 0)
        for r in ql.CHART:
            self.assertLessEqual(set(r), self.KEYS, r['id'])
            self.assertIn(r['part'], parts)
            self.assertTrue(r['title'] and r['order'], r['id'])
            checks = r.get('checks', ())
            self.assertEqual(len({c['id'] for c in checks}), len(checks), r['id'])
            for c in checks:
                self.assertEqual(set(c), {'id', 'rungs', 'what'}, c)
        # the chart's own shape: the Caius quests in order, the four tribes with the Urshilaku first, the bypass a
        # branch of its own, Sleepers Awake and the alternate ending beside the main quest
        self.assertEqual([r['order'] for r in ql.CHART if r['part'] == 'caius'], ['%d of 9' % i for i in range(1, 10)])
        tribes = [r for r in ql.CHART if r['part'] == 'nerevarines']
        self.assertEqual((len(tribes), tribes[0]['id'], tribes[0]['order']), (4, 'urshilaku', 'first of the four tribes'))
        self.assertEqual(len([r for r in ql.CHART if r['part'] == 'hortators']), 3)
        self.assertEqual([r['id'] for r in ql.CHART if r['part'] == 'skip'], ['bypass'])
        self.assertLessEqual({'sleepers', 'assassins', 'wraithguard'}, {r['id'] for r in ql.CHART if r['part'] ==
                                                                        'optional'})

    def test_every_row_and_check_of_the_library_has_a_status(self):
        ml = self.ml()
        items = ml.chart_rows(ml.Library(ROOT))
        self.assertEqual([it['row']['id'] for it in items], [r['id'] for r in ql.CHART])
        for it in items + [c for it in items for c in it['checks']]:
            self.assertIn(it['state'], ml.CHART_STATES)
            self.assertEqual(it['state'] == 'MISSING', not it['rungs'])
            self.assertEqual(len(it['rung_states']), len(it['rungs']))
        report = next(it for it in items if it['row']['id'] == 'report')
        self.assertIn('quests/main/opening_seyda_to_caius', report['rungs'])
        self.assertIn(14, report['reached']['A1_1_FindSpymaster'])

    def test_the_status_follows_the_rungs(self):
        ml = self.ml()
        lib = _ChartLib({'quests/main/a': None, 'quests/main/b': {'version': 'v0.0.74-dev4', 'commit': '7b698c2c0',
                                                                  'date': '2026-12-14', 'run': 'b_run'},
                         'quests/main/c': None})
        best = {'quests/main/a': ({'version': 'v0.0.74-dev7', 'build': '2026_12_16_v0.0.74-dev7_full-x_3d5e861',
                                   'run': 'a_r1', 'date': '2026-12-16', 'ladder': 'QUEST RESULT PASS'}, 0),
                'quests/main/c': ({'version': 'v0.0.74-dev7', 'build': '', 'run': 'c_r1', 'date': '2026-12-16',
                                   'ladder': 'QUEST RESULT INTERVENED (stage box): box'}, 1)}
        self.assertEqual(ml.chart_state(lib, best, []), ('MISSING', []))
        state, states = ml.chart_state(lib, best, ['quests/main/a', 'quests/main/b'])
        self.assertEqual(state, 'PASSED')
        self.assertIn('build 2026_12_16_v0.0.74-dev7_full-x_3d5e861, run a_r1', states[0][1])
        self.assertIn('recorded before the tries ledger', states[1][1])
        self.assertEqual(ml.chart_state(lib, best, ['quests/main/a', 'quests/main/c'])[0], 'WRITTEN')
        self.assertEqual(ml.chart_state(lib, {}, ['quests/main/a'])[1], [('written', '`quests/main/a` written, no pass '
                                                                                     'yet')])
        self.assertEqual(ml.chart_state(lib, best, ['quests/main/a', 'quests/main/gone'])[0], 'WRITTEN')
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a rung's kind shows whether it is played or assisted
        lib.entries['quests/main/a']['header']['kind'] = 'waypoint-assisted'
        lib.entries['quests/main/c']['header']['kind'] = 'teleport-assisted'
        self.assertEqual(ml.chart_state(lib, {}, ['quests/main/a'])[1], [(
            'written', '`quests/main/a` (played, waypoint-assisted) written, no pass yet')])
        self.assertIn('`quests/main/c` (assisted, teleport-assisted) passed only through a declared intervention',
                      ml.chart_state(lib, best, ['quests/main/c'])[1][0][1])

    def test_the_main_quest_page_shows_every_row_with_its_status(self):
        ml = self.ml()
        lib = ml.Library(ROOT)
        page = ml.render_pages(lib)['docs/macros/quest-main.md']
        chart = page.split('## The chart', 1)[1].split('## Entries', 1)[0]
        lines = chart.splitlines()
        for it in ml.chart_rows(lib):
            row = [x for x in lines if x.startswith('| %s' % it['row']['title'].replace('|', '\\|'))]
            self.assertEqual(len(row), 1, it['row']['title'])
            self.assertIn('**%s**' % it['state'], row[0])
            for c in it['checks']:
                self.assertTrue(any(x.startswith('| `%s` |' % c['check']['id']) and '**%s**' % c['state'] in x
                                    for x in lines), c['check']['id'])
        self.assertIn('%s, revision %d' % ql.CHART_REFERENCE, chart)


class RoadLevelNoticeTests(unittest.TestCase):
    """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a skill raised on the open road, and the level-up it makes due, are told by a
    held notice line (the game's "Your ... skill increased to N." and "You should rest and meditate on what you've
    learned."), which the player reads and walks on from: no box, nothing to close, no harness event, so a walked rung
    goes on through it. The runs' on levelup handler answers only the level-up box, which opens after a full rest
    asleep, by a script's EnableLevelupMenu or by dbg levelup, and no step of a walked rung does any of these; the
    level-up itself is played after the jumps of quests/main/from_blades_apprentice_to_vivec_informants (since v0.0.75;
    up to v0.0.74 after its declared gym visits).
    These read the engine and the macros as they stand: a notice made into a box, another way to open the box, or a
    rest in a walked rung fails here."""

    WALKED = ('routes/walk_seyda_to_balmora', QUEST, CHAIN, BOX, NOTES, SHARN, ERRAND, TOMB, CULT, APPRENTICE)

    @staticmethod
    def src(name):
        return (ROOT / 'engine' / 'aga' / 'src' / name).read_text(encoding='latin-1')

    @staticmethod
    def body(text, head):
        i = text.index(head)
        return text[i:text.index('\n}\n', i) + 3]

    def test_the_road_notice_is_a_held_line_not_a_box(self):
        raised = self.body(self.src('aw_levelup.c'), 'static void raised_message(')
        self.assertIn('"sLevelUpMsg"', raised)
        self.assertIn('AW_UIHeldNotice(line,due?6:4,3);', raised)
        for box in ('AW_MsgBox', 'box_open(', 'AW_WorldUIOpenPanel', 'AW_LevelupRested(', 'Con_Printf'):
            self.assertNotIn(box, raised)
        held = self.body(self.src('aw_ui.c'), 'void AW_UIHeldNotice(')
        for box in ('AW_MsgBox', 'AW_WorldUIOpenPanel'):
            self.assertNotIn(box, held)

    def test_the_two_events_come_from_their_boxes_only(self):
        remote = self.src('aw_remote.c')
        self.assertIn('if(AW_MsgBoxActive())return "messagebox";', remote)
        self.assertIn('if(AW_LevelupBoxActive())return "levelup";', remote)
        self.assertEqual(remote.count('return "levelup";'), 1)
        values = self.src('aw_exec_values.c')
        self.assertIn('if(!strcmp(screen,"messagebox"))bits|=1u<<AW_EXEC_EV_MESSAGEBOX;', values)
        self.assertIn('if(!strcmp(screen,"levelup"))bits|=1u<<AW_EXEC_EV_LEVELUP;', values)

    def test_the_level_up_box_opens_after_a_rest_a_script_or_dbg_levelup_only(self):
        callers = sorted('%s: %s' % (p.name, t.strip()) for p in (ROOT / 'engine' / 'aga' / 'src').glob('*.c')
                         for t in p.read_text(encoding='latin-1').splitlines()
                         if 'AW_LevelupRested(' in t and 'int AW_LevelupRested(void)' not in t)
        self.assertEqual(callers, [
            'aw_mwhost.c: AW_LevelupRested();uncalled_calls++;return 1;',     # EnableLevelupMenu
            'aw_wait.c: if(rest_sleeping && full){int up=AW_LevelupRested();if(debug_rest)debug_level_up=up;'
            'if(up)rest_end.kind=END_LEVELUP;}'])                             # a full rest asleep
        uses = [t.strip() for t in self.src('aw_levelup.c').splitlines() if 'box_open(' in t]
        self.assertEqual(uses[:3], ['static int box_open(void)', 'int AW_LevelupRested(void){return box_open();}',
                                    'if(box_open())return;'])                # dbg levelup check
        self.assertEqual(len(uses), 4)
        self.assertTrue(uses[3].startswith('if(!box_open())Con_Printf("No level-up yet: '), uses[3])   # dbg levelup rest

    def test_no_step_of_a_walked_rung_opens_the_box(self):
        for entry in self.WALKED:
            steps = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (entry + '.awdbg'))]
            for t in steps:
                with self.subTest(entry=entry, step=t):
                    self.assertIsNone(re.match(r'^(dbg (rest|wait|levelup)|aw_rest|aw_wait|aw_levelup)\b', t.lower()))
                    self.assertNotIn('enablelevelupmenu', t.lower())
            # the handler stays the stop: a box none of these steps opens is something to look at, never a level-up
            self.assertIn('on levelup call quests/main/stop_on_event levelup', steps, entry)


class GoldLedgerTests(unittest.TestCase):
    """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (the coordinator, 2026-12-19): the main quest's gold over the whole ladder at
    the prices the pages and travel menus ask the preset character (asked: aw_dial.c AW_DialTradePrice and
    AW_DialBarterOffer with each speaker's record terms), from the census office's 87 to the last rung: every purchase
    and ride paid from the gold the run carries, every shortfall a named gap with the ledger's own size (GAPS), never a
    purse set back to nothing; and every gold check in the main quest's macros is the ledger's purse at its stage."""

    LAST = NAMING
    # the ladder's two roads from the census office: the segments to the last rung, and the opening's own entry (from
    # the save seyda_released, the census office's 87 given in opening_restart_to_seyda's duties)
    ENDS = (NAMING, 'quests/main/opening_seyda_to_caius')

    def test_every_purchase_and_ride_is_paid_from_the_purse_or_a_named_gap(self):
        rows = ledger(self.LAST)
        names = [n for n, _ in rows]
        self.assertEqual(names[0], 'quests/main/chain_to_puzzle_box')
        self.assertEqual(names[-1], self.LAST)
        gaps = {}
        for name, mine in rows:
            for st, c, what, purse in mine:
                self.assertGreaterEqual(purse, 0, (name, st, what))
                if what.startswith('gap: '):
                    gaps[name] = gaps.get(name, 0) + c
        # every gap named is a real shortfall of its rung, and every shortfall is named
        self.assertEqual(set(gaps), set(GAPS), gaps)
        self.assertTrue(all(n > 0 for n in gaps.values()), gaps)
        # the gaps add up to the deepest the plain sum of the ladder's gold goes below nothing
        total, deepest = 0, 0
        for _, changes in ladder_gold(self.LAST):
            for _, c, _ in changes:
                total += c
                deepest = min(deepest, total)
        self.assertEqual(sum(gaps.values()), -deepest)

    def test_a_shortfall_in_a_rung_no_gap_names_is_refused(self):
        # rung 15's sale is what carries rungs 16 and 18 (slice 4): with Ra'Virr's offers at nothing, rung 16's healing
        # takes the purse below nothing, and no gap is named there; named, the gap is exactly the shortfall
        worthless = {item: (name, 0) for item, (name, _) in SOLD.items()}
        with mock.patch.dict(SOLD, worthless):
            with self.assertRaisesRegex(ValueError, r'from_bonebiter_orders_to_bonebiter: stage bowkit: .* no gap is '
                                                    r'named there'):
                ledger(self.LAST)
            with mock.patch.dict(GAPS, {BOW: 'the sale offered nothing', SIXTH: 'the sale offered nothing'}):
                rows = dict(ledger(self.LAST))
        gaps = [(st, c) for name in (BOW, SIXTH) for st, c, what, _ in rows[name] if what.startswith('gap: ')]
        # (bowkit's two wares, Cheap and Standard, each short; then both rides of rung 18 before Caius's 800)
        self.assertEqual([st for st, _ in gaps], ['bowkit', 'bowkit', 'striderald', 'striderback'], gaps)
        self.assertTrue(all(c > 0 for _, c in gaps), gaps)

    def test_a_dearer_page_moves_the_purse_and_the_checks(self):
        # the ledger follows the asked prices: Nibani Maesa's potions dearer by one gold each take the ten trades'
        # difference from rung 35 on, each trade priced after the ones before it in her one conversation
        points = ledger_points(self.LAST)
        dear = ('Standard Restore Health Potion', 36, 1, RESTOCKS)
        with mock.patch.dict(WARES['nibani maesa'], {'p_restore_health_s': dear}):
            moved = ledger_points(self.LAST)
        def spent():   # every Standard bought on her page over the ladder (rung 16's one and rung 35's ten)
            return sum(sum(each) for q in ladder_chain(self.LAST) for s in ql.QUESTS[q]['stages']
                       if s['kind'] == 'buy' and s['speaker'] == 'nibani maesa'
                       for item, _, each in stage_trades(q, s['id']) if item == 'p_restore_health_s')
        before = spent()
        with mock.patch.dict(WARES['nibani maesa'], {'p_restore_health_s': dear}):
            rise = spent() - before
        self.assertGreater(rise, 0)
        self.assertEqual(moved[(KEY, 'start')], points[(KEY, 'start')] - rise)

    def test_a_conversations_trades_each_raise_the_next_price_and_goodbye_ends_it(self):
        # aw_dialwin.c barter_disposition: each accepted trade adds iBarterSuccessDisposition (1) to the disposition the
        # page prices the next one at; goodbye writes the conversation's start back. So ten potions from one page cost
        # what ten single trades at rising dispositions cost, and a second conversation starts from the first price.
        each = prices('nibani maesa', 35, 10, ranks_at(TOKENS))
        self.assertEqual(each, [asked('nibani maesa', 35, ranks=ranks_at(TOKENS), trades=k) for k in range(10)])
        self.assertGreater(each[0], each[-1])
        self.assertEqual(sorted(each, reverse=True), each)
        self.assertEqual(prices('nibani maesa', 35, 1, ranks_at(TOKENS)), each[:1])
        # a sale is offered more as the disposition rises (the same terms as buying)
        sold = prices("ra'virr", 74, 2, ranks_at(RITE), buying=False)
        self.assertLessEqual(sold[0], sold[1])

    def test_rung_20_leaves_the_exclusive_on_her_page(self):
        # slice 4 (the coordinator's decision of 2026-12-19): the two Exclusive Restore Health of Folvys Andalor's chest
        # are not bought; the caves' healing is the rest of her page and Lloros Sarano's, and the kit's
        spec = [s for s in ql.QUESTS[MOUTH]['stages'] if s['id'] == 'healbuy'][0]
        self.assertNotIn('p_restore_health_e', [item for item, _ in spec['wares']])
        steps = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (MOUTH + '.awdbg'))]
        self.assertFalse([t for t in steps if 'p_restore_health_e' in t and t.startswith(('dbg barter', 'waitfor'))])

    def test_the_sale_is_what_the_run_carries_and_counts_at_the_offered_price(self):
        # rung 15's gearsale sells only what the ladder's runs carry there: the npcloot of rung 10 (THUG_LOOT), rung
        # 2's iron battle axe and the two Taldam's Scorcher scrolls of rung 4's errand, none of them used after it
        spec = [s for s in ql.QUESTS[RITE]['stages'] if s['id'] == 'gearsale']
        self.assertEqual(len(spec), 1)
        wares = dict(spec[0]['wares'])
        carried = dict(RiteTests.SAVED['items'])
        for item, n in wares.items():
            self.assertEqual(carried.get(item, 0), n, item)
        self.assertEqual(set(wares) - set(THUG_LOOT), {'iron battle axe', 'sc_taldamsscorcher'})
        loot = ql.QUESTS[HULEEYA]['stages']
        fight = [s for s in loot if any('npcloot' in p for p, _ in s.get('lines') or ())]
        self.assertEqual(len(fight), 1)
        rows = dict(ledger(self.LAST))[RITE]
        got_rows = [c for st, c, _, _ in rows if st == 'gearsale']
        self.assertEqual(sum(got_rows), sum(sum(each) for _, _, each in stage_sales(RITE, 'gearsale')))
        self.assertEqual(sum(got_rows), 162)
        # the merchant's gold covers it (his record's 600), and the stage's check is the ledger's purse after it
        self.assertLess(sum(got_rows), MERCHANT_GOLD["ra'virr"])
        sale = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_sell_ravirr_gear.awdbg')]
        self.assertIn('waitfor item gold_001 >= %d timeout 10' % ledger_points(RITE)[(RITE, 'gearsale')], sale)

    def test_the_lowest_purse_of_the_ladder(self):
        # the purse never goes below nothing; its lowest is after rung 12's ride back to Caius, before his 200, and
        # from rung 15's sale on after rung 18's two rides back to him, before his 800 (the margins the README names)
        rows = ledger(self.LAST)
        low = min((purse, name, st) for name, mine in rows for st, c, what, purse in mine)
        self.assertEqual(low[1:], (REPORT, 'striderback'))
        self.assertGreaterEqual(low[0], 0)
        chain = [n for n, _ in rows]
        later = min((purse, name, st) for name, mine in rows[chain.index(RITE):] for st, c, what, purse in mine)
        self.assertEqual(later[1:], (SIXTH, 'striderback'))
        self.assertGreater(later[0], low[0])

    def test_the_verdicts_gold_rows_are_the_ledgers_purse(self):
        # the start states and kept stages of tools/quest_ladder.py that name a gold check name the ledger's purse there
        points = ledger_points(self.LAST)
        rows = []
        for name in ladder_chain(self.LAST):
            for spec in ql.QUESTS[name]['stages']:
                for pat, what in spec.get('state') or ():
                    m = re.search(r'gold_001 >= (\d+)', pat)
                    if m:
                        rows.append((name.split('/')[-1], spec['id'], int(m.group(1)), points[(name, spec['id'])]))
                        self.assertIn(m.group(1), what)
        self.assertEqual(len(rows), 3, rows)
        self.assertEqual([r for r in rows if r[2] != r[3]], [], rows)

    def test_the_readme_states_the_ledgers_gaps(self):
        # tests/macros/README.md says what the ledger says: no gap (GAPS empty, none in the rows), the sale's gold of
        # rung 15 and the lowest purse with its place, and rung 2's prices
        text = ' '.join((ROOT / 'tests' / 'macros' / 'README.md').read_text(encoding='utf-8').split())
        rows = ledger(self.LAST)
        self.assertEqual(GAPS, {})
        self.assertFalse([w for _, mine in rows for _, _, w, _ in mine if w.startswith('gap: ')])
        para = text[text.index('The main quest\'s gold is one ledger'):]
        para = para[:para.index('## ')]
        self.assertIn('There is no gap at the asked prices', para)
        sale = sum(c for st, c, _, _ in dict(rows)[RITE] if st == 'gearsale')
        self.assertIn("to Ra'Virr for %d gold" % sale, para)
        low = min(purse for _, mine in rows for _, _, _, purse in mine)
        self.assertIn("rung 12's ride back to Caius, at %d, before his 200" % low, para)
        chain = [n for n, _ in rows]
        later = min(purse for _, mine in rows[chain.index(RITE):] for _, _, _, purse in mine)
        self.assertIn("rung 18's two rides back to Caius, at %d, before his orders' 800" % later, para)
        self.assertIn("rung 20 leaves Folvys Andalor's two Exclusive Restore Health on her page", para)
        prices = (paid('thorek', 'iron battle axe', 1, BOX), paid('sharn gra-muzgob', 'p_restore_health_s', 1, BOX),
                  paid('mebestian ence', 'silver war axe', 1, TOMB))
        left = ledger_points(TOMB)[(TOMB, 'axebuy')] - prices[2]
        self.assertIn('(%d for the axe, %d for the potion, %d for rung 7\'s axe, from the gold ledger above) leave %d of '
                      'the 287 gold, with a second potion %d' % (prices + (left, left - prices[1])), text)

    def test_the_census_offices_gold_is_the_masters(self):
        # the ledger's first 87: Sellus Gravius' answer in the census office adds it (Morrowind.esm INFO
        # 1729913769476329813, its result: Additem, "Gold_001", 87), as rung 1's duties stage names it
        duties = next(s for s in ql.QUESTS['quests/main/opening_restart_to_seyda']['stages'] if s['id'] == 'duties')
        self.assertIn('%d gold' % CENSUS_GOLD, duties['master'])
        self.assertEqual(CENSUS_GOLD, 87)

    def test_the_faction_term_prices_by_the_ranks_of_the_rung(self):
        # the derived disposition's faction term (aw_dial.c AW_DialDisposition, fDispFactionMod 3, rank base 1, rank
        # mult 0.5): the speaker's faction's lowest reaction toward a faction the player is in, or its own reaction for a
        # member; the joins and promotions are the ladder's own (rank_changes), the ranks as each rung starts
        self.assertEqual(ranks_at(BOX), {})
        self.assertEqual(ranks_at(BOW), {'blades': 3})
        self.assertEqual(ranks_at(MOUTH), {'blades': 3, 'ashlanders': 0})
        self.assertEqual(ranks_at(TOKENS), {'blades': 5, 'ashlanders': 0})
        _, plain = trade_terms('folvys andalor')
        _, blades3 = trade_terms('folvys andalor', ranks_at(BOW))        # the Temple toward the Blades -1, rank 3
        _, member = trade_terms('nibani maesa', ranks_at(TOKENS))         # a clanfriend: the Ashlanders' own +3
        _, outsider = trade_terms('nibani maesa', ranks_at(BOW))          # the Ashlanders toward the Blades -1, rank 3
        _, none = trade_terms('thorek', ranks_at(TOKENS))                 # no faction, no term (a Nord: +5)
        self.assertEqual((plain, blades3, member, outsider, none), (40, 32, 49, 32, 45))

    def test_every_price_of_a_rung_holds_with_the_ranks_it_starts_with(self):
        # the model's pages and menus price with the ranks a rung starts with (ranks_at); the ledger with the ranks at
        # each stage: no join or promotion inside a rung moves a price after it, so the two agree
        for end in self.ENDS:
            for name in ladder_chain(end):
                start, ranks = ranks_at(name), ranks_at(name)
                for spec in ql.QUESTS[name]['stages']:
                    if spec['kind'] in ('buy', 'sell'):
                        who, buying = spec['speaker'], spec['kind'] == 'buy'
                        for item, _ in spec.get('wares') or ((spec['item'], 1),):
                            value = WARES[who][item][1] if buying else SOLD[item][1]
                            self.assertEqual(asked(who, value, buying=buying, ranks=start),
                                             asked(who, value, buying=buying, ranks=ranks), (name, spec['id'], item))
                    if spec['kind'] == 'travel':
                        m = FARE.search(spec.get('master', ''))
                        fare = int(m.group(1) or m.group(2))
                        self.assertEqual(asked(spec['speaker'], fare, True, ranks=start),
                                         asked(spec['speaker'], fare, True, ranks=ranks), (name, spec['id']))
                    ranks.update(rank_changes(spec))

    def gold_checks(self):
        """Every gold check the ladder's rungs reach: {(file, line): (N, [the ledger's purse at each place it runs])}."""
        found = {}
        for end in self.ENDS:
            self.collect(end, found)
        return found

    def collect(self, end, found):
        points = ledger_points(end)
        for name, _ in ledger(end):
            stages = [s['id'] for s in ql.QUESTS[name]['stages']]
            stage = stages[0]
            for path, no, t in chain_sources(ROOT / 'tests' / 'macros' / (name + '.awdbg')):
                m = STAGE_MARK.match(t)
                if m and m.group(1) in stages:
                    stage = m.group(1)
                m = GOLD_CHECK.match(t)
                if m:
                    key = (Path(path).relative_to(ROOT).as_posix(), no)
                    found.setdefault(key, (int(m.group(1)), []))[1].append((name.split('/')[-1], stage,
                                                                             points[(name, stage)]))

    def test_every_gold_check_is_the_ledgers_purse(self):
        # a gold check reads what the ledger says the run carries at its stage (the least of its places, for a
        # segment more than one rung calls), never a typed figure
        wrong = ['%s:%d: >= %d, the ledger %d (%s)' % (f, no, n, min(p for _, _, p in at), at)
                 for (f, no), (n, at) in sorted(self.gold_checks().items()) if n != min(p for _, _, p in at)]
        self.assertEqual(wrong, [])

    def test_every_rung_headers_gold_expect_is_the_ledgers_purse_at_its_end(self):
        # an entry's `#% expect: ... item gold_001 >= N` is read when its run ends: the purse the ledger carries out of
        # that rung (up to slice 4 two were typed: 800 and 1800, the second more than the run carries)
        found = []
        for name in ladder_chain(self.LAST):
            path = ROOT / 'tests' / 'macros' / (name + '.awdbg')
            for t in path.read_text(encoding='utf-8').split('\n'):
                m = re.match(r'^#% expect: .*\bitem gold_001 >= (\d+)', t)
                if m:
                    end = [purse for _, _, _, purse in dict(ledger(name))[name]]
                    found.append((name.split('/')[-1], int(m.group(1)), end[-1] if end else None))
        self.assertTrue(found)
        self.assertEqual([f for f in found if f[1] != f[2]], [], found)

    def test_every_gold_check_of_the_main_quest_is_reached_by_the_ladder(self):
        reached = set(self.gold_checks())
        typed = set()
        for path in sorted((ROOT / 'tests' / 'macros' / 'quests' / 'main').glob('*.awdbg')):
            for no, t in script_lines(path):
                if GOLD_CHECK.match(t):
                    typed.add((path.relative_to(ROOT).as_posix(), no))
        self.assertEqual(sorted(typed - reached), [])


if __name__ == '__main__':
    unittest.main()
