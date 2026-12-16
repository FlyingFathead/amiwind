#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The quest run's verdict (DBG-PLAYTHROUGH-73; tests/macros/README.md, "Quest runs"): reads the console log of a
quest macro's run and names the first rung of the quest failure ladder that failed, or passes the run.

  python3 tools/quest_ladder.py RUN/logs/console.log [--quest NAME] [--json]

The ladder, in order; the first rung without its evidence is the failure's kind:

  0  the start state (the character, and the journal and the items a stage begins with, each checked after the load)
  1  NPC or item present, enabled, in the expected cell
  2  approach possible (the road and the last steps to the speaker)
  3  dialogue window open
  4  topic offered
  5  INFO picked (the topic asked and its answer's INFO entry)
  6  its script run (the answer's effects: items, factions)
  7  journal index changed
  8  Journal Updated notice shown
  9  state kept over a save and its load

A quest macro marks its stages with steps `echo ladder STAGE: what it does`; QUESTS below holds, per macro, what
each stage must show, read from the master (Morrowind.esm) and named there. The log is the game's console log
(tools/engine_smoke.py copies it to RUN/logs/console.log): the script's step lines, the lines of dbg goto, dbg
interact and dbg autodialogue, and the `Event:` lines of dbg events. The verdict looks at the last run of the macro
in the log: a stage the run went through must show the evidence of every rung it has; in the stage where the run
stopped, the failing step decides the rung (an interruption by an event the macro has no answer for, a death or an
arrest, counts as a failure of the step it interrupted), unless a rung before it already lacks its evidence. It
also writes each road leg's way (full gameplay, waypoint-assisted or teleport-assisted), place and time, the INFO
entries picked and each stage's step time. A take stage (an item whose script moves the quest when it is used, such
as the Dwemer puzzle box) has the rungs of a place, an approach, a script, a journal index and a notice; the
conversation's rungs 3 to 5 have no place in it. A prep stage (a declared debug intervention or a gym segment that
gives the character what the next rung needs) is outside the ladder: a failing step of it fails the run as it stands,
and a pass names it ("debug interventions: ..."). A levelup stage (a level-up played: a full rest by the rest window's
own rules and the level-up box's coins and OK placed with the pointer) is outside the ladder too, but played, never an
intervention: its evidence is the box's own "Level up: level N" line after a rest that opened it, and a pass names it
("level-ups played: ..."), with the rests a script woke. A fight stage (the foes a conversation's answer sets on the
player, fought) is outside the ladder too, and played: its evidence is a foe of the stage engaged by dbg
fightallhostiles, by reference, and every foe read dead after it; a pass names it ("fights played: ..."). An arrive
stage (a follower's script moves the quest when the player comes through a door with it) has the rungs of a place
(the door's map), an approach (the door used), a script (the journal index set after the door, in the room it leads
to: the script runs on the follower's entity, which is there only when it came along), a journal index and a notice,
and last a window (the one the script's ForceGreeting opens). A talk stage may be a greeting's (spec 'greeting': the game
picks the greeting as the window opens and runs its result, no topic is asked): its rung 3 is the window the use
opened, rung 4 has no topic, and rung 5 is the journal index the greeting set while that window opened. A take stage
may also declare a fallback (a declared intervention inside the ladder, such as the puzzle box used by a console
activate when the use key cannot focus it): only after the use ends as the fallback names and its step completed, the
rungs it stands in for (the approach and the use) are INTERVENED, never yes, and a run without a failure ends QUEST
RESULT INTERVENED, never PASS.

Exit 0: PASS; 1: FAIL (the rung named); 2: no run of a known quest macro in the log; 3: INTERVENED (every rung has
its evidence, some only through a declared intervention: not a played pass).
"""
import argparse
import json
import re
import sys
from pathlib import Path

RUNGS = {
    0: 'the start state',
    1: 'NPC or item present, enabled, in the expected cell',
    2: 'approach possible',
    3: 'dialogue window open',
    4: 'topic offered',
    5: 'INFO picked',
    6: 'its script run',
    7: 'journal index changed',
    8: 'Journal Updated notice shown',
    9: 'state kept over a save and its load',
}
# a rung's state in the report: its evidence (yes), none (NO), or evidence only through a declared intervention
STATE = {True: 'yes', False: 'NO', None: 'INTERVENED'}

# THE ROOMS the ladder names, by their cell IDs in the master, and the map each ships as. The map is the builder's own
# name for the room (tools/mwscript/rooms.py room_table, after tools/room_batches.py build_map: a room a town or scene
# list holds keeps that list's map name, as Vivec's rooms do, vpi011 and so on; every other room has its batch name),
# the name the build stages the room under and writes into the image's cell-numbers.json. Never the "map" field of
# config/room-batches.json read alone: a room a town lists is never built under it (QUEST-LADDER-MAP-IDS-NOT-SHIPPED-74;
# tests/test_quest_macro_maps.py holds the quest macros' own map names to the same rule).
ROOMS = {
    'caius': "Balmora, Caius Cosades' House",
    'fighters': 'Balmora, Guild of Fighters',
    'mages': 'Balmora, Guild of Mages',
    'hollow hand': 'Arkngthand, Cells of Hollow Hand',
    'andrano': 'Andrano Ancestral Tomb',
    'library': 'Vivec, Library of Vivec',
    'cornerclub': 'Vivec, Black Shalk Cornerclub',
    'lower waistworks': 'Vivec, Foreign Quarter Lower Waistworks',
    'jobasha': "Vivec, Jobasha's Rare Books",
    'underworks': 'Vivec, St. Olms Underworks',
    'olms waistworks': 'Vivec, St. Olms Waistworks',
    'ald skar': 'Ald-ruhn, Ald Skar Inn',
}
_ROOM_TABLES = {}


def room_map(cell, root=None):
    """The map a build ships the room CELL as (the builder's rule above); KeyError when the repo's room lists give it
    no map (then the verdict cannot name the room's place, and says so instead of asserting a map no image holds)."""
    key = str(root)
    if key not in _ROOM_TABLES:
        tools = str(Path(__file__).resolve().parent)
        if tools not in sys.path:
            sys.path.insert(0, tools)
        from mwscript.rooms import room_table
        _ROOM_TABLES[key] = room_table(root)
    row = _ROOM_TABLES[key].get(cell.casefold())
    if not row or not row.get('map'):
        raise KeyError('no shipped map for the room %r in the builder\'s room table (tools/mwscript/rooms.py)' % cell)
    return row['map']


MAPS = {k: room_map(v) for k, v in ROOMS.items()}

# THE QUESTS: per macro, its stages in order. A talk stage's steps are the autodialogue steps with the topic the
# window must report for each; effects are Event lines its answers' scripts print; journal the index they set.
QUESTS = {
    'quests/main/opening_seyda_to_caius': {
        'title': 'the main quest\'s opening: Report to Caius Cosades (A1_1_FindSpymaster), up to the orders to see '
                 'Hasphat Antabolis (A1_2_AntabolisInformant)',
        'stages': (
            {'id': 'start', 'kind': 'start',
             'lines': ((r'^Created Hors: ', 'the preset character out of the census office (dbg aw hors)'),),
             'state': ((r'^(?:assert|waitfor) journal A1_1_FindSpymaster = 1(?: timeout [0-9.]+)?$',
                        'the journal A1_1_FindSpymaster at 1'),
                       (r'^(?:assert|waitfor) item bk_a1_1_caiuspackage = 1(?: timeout [0-9.]+)?$',
                        'the package bk_a1_1_caiuspackage carried')),
             'master':'A1_1_FindSpymaster 1 (the orders and the package from Sellus Gravius), '
                       'bk_a1_1_caiuspackage carried'},
            {'id': 'road', 'kind': 'road', 'legs': 9},
            {'id': 'report', 'kind': 'talk', 'speaker': 'caius cosades', 'map': MAPS['caius'], 'approach': True,
             'steps': (('topic:report_to_caius_cosades', 'report to caius cosades'),
                       ('choice:1', 'report to caius cosades'),
                       ('choice:1', 'report to caius cosades')),
             'effects': ((r'^Event: Item removed \(id: bk_a1_1_caiuspackage, count 1\b',
                          'the package taken: RemoveItem "bk_A1_1_CaiusPackage" 1'),
                         (r'^Event: Faction rank changed \(id: blades, rank 0\b', 'the Blades joined: PCJoinFaction')),
             'journal': ('A1_1_FindSpymaster', 14),
             'master': 'DIAL "Report to Caius Cosades", speaker caius cosades: INFO 26751152351377319357 (Choice '
                       'Yes 1, No 2), INFO 43741759216181215 (Choice 1: RemoveItem "bk_A1_1_CaiusPackage" 1; Choice '
                       'Yes 3, No 4), INFO 1987530856903725209 (Choice 3: Journal A1_1_FindSpymaster 14, '
                       'PCJoinFaction Blades)'},
            {'id': 'orders', 'kind': 'talk', 'speaker': 'caius cosades',
             'steps': (('topic:orders', 'orders'),),
             'effects': ((r'^Event: Item added \(id: gold_001, count 200\b', '200 gold: player->additem gold_001 200'),),
             'journal': ('A1_1_FindSpymaster', 18),
             'master': 'DIAL "orders", speaker caius cosades, A1_1_FindSpymaster 14, PCLevel below 4: INFO '
                       '2090431221919117613 (Journal A1_1_FindSpymaster 18, player->additem gold_001 200); from '
                       'level 4 INFO 2064717508185713751 gives index 22'},
            {'id': 'hasphat', 'kind': 'talk', 'speaker': 'caius cosades',
             'steps': (('topic:orders', 'orders'), ('choice:1', 'orders')),
             'effects': (),
             'journal': ('A1_2_AntabolisInformant', 1),
             'master': 'DIAL "orders", speaker caius cosades, A1_1_FindSpymaster 18: INFO 16539151961972116834 '
                       '(Choice "Continue" 1), INFO 14520215453172227671 (Choice 1: Journal A1_2_AntabolisInformant '
                       '1, StartScript Sleepers, which prints no event)'},
            {'id': 'kept', 'kind': 'kept',
             'lines': ((r'^Saved Quicksave ', 'the quicksave written'), (r'^Game restored: ', 'the quicksave loaded'))},
            {'id': 'end', 'kind': 'end'},
        ),
    },
}
# The same opening as a chain of segments (MACRO-LIBRARY-73): its stages, then the next rung before the end: the way
# from Caius's house to Hasphat Antabolis in the Balmora Fighters Guild (a road of one leg) and his favor.
_OPENING = QUESTS['quests/main/opening_seyda_to_caius']['stages']
QUESTS['quests/main/opening_chain_to_hasphat'] = {
    'title': 'the main quest\'s opening as segments: Report to Caius Cosades (A1_1_FindSpymaster), the orders to see '
             'Hasphat Antabolis and his favor (A1_2_AntabolisInformant)',
    'stages': _OPENING[:-1] + (
        {'id': 'guild', 'kind': 'road', 'legs': 1},
        {'id': 'favor', 'kind': 'talk', 'speaker': 'hasphat antabolis', 'map': MAPS['fighters'], 'approach': True,
         'steps': (('topic:favor', 'favor'),),
         'effects': (),
         'journal': ('A1_2_AntabolisInformant', 5),
         'master': 'DIAL "Favor", speaker hasphat antabolis, A1_2_AntabolisInformant 1 or more (the entries before '
                   'it need index 10, the puzzle box carried or an index above 1): INFO 266351095457551500 (Journal '
                   'A1_2_AntabolisInformant 5)'},
        _OPENING[-1]),
}
# The chain one rung further (DBG-PLAYTHROUGH-73): the road into Arkngthand, Cells of Hollow Hand (a road of one leg),
# the puzzle box taken there (a take stage: an item whose script moves the quest when it is used) and the journal kept
# over a quicksave, whose save is the waypoint puzzle_box.
_HASPHAT = QUESTS['quests/main/opening_chain_to_hasphat']['stages']
QUESTS['quests/main/chain_to_puzzle_box'] = {
    'title': 'the main quest as segments from the census office to the Dwemer puzzle box: the opening, Hasphat '
             'Antabolis\'s favor and the box taken in Arkngthand (A1_2_AntabolisInformant 7)',
    'stages': _HASPHAT[:-1] + (
        {'id': 'arm', 'kind': 'prep',
         'what': 'an iron battle axe and four Restore Health potions given (give-items), the axe equipped (console-equip) '
                 'and readied: the character Hors needs for the bandits beside the box (the first run died '
                 'bare-handed there)'},
        {'id': 'ark', 'kind': 'road', 'legs': 1},
        {'id': 'box', 'kind': 'take', 'item': 'misc_dwrv_ark_cube00', 'map': MAPS['hollow hand'],
         'effects': ((r'^Event: Item added \(id: misc_dwrv_ark_cube00, count 1\b',
                      'the box carried: the script\'s Activate'),),
         'journal': ('A1_2_AntabolisInformant', 7),
         'master': 'MISC misc_dwrv_ark_cube00 (reference 369136, Arkngthand, Cells of Hollow Hand), script Dwemer_box: '
                   'OnActivate with A1_2_AntabolisInformant 1 or more: Journal A1_2_AntabolisInformant 7, Activate',
         # seg_ark_box's declared intervention: only after the use ends "failed: blocked" (the box cannot be focused
         # from where the player stands, ARK-PUZZLE-BOX-NO-FOCUS-74), a console activate of the box runs its script
         'fallback': {'when': 'failed: blocked', 'step': r'^misc_dwrv_ark_cube00->activate$', 'shortcut': 'force-target',
                      'fault': 'ARK-PUZZLE-BOX-NO-FOCUS-74',
                      'what': 'the box used by a console activate of its reference, its own script run; the player\'s '
                              'reach and focus not tested'}},
        {'id': 'boxkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save puzzle_box)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A1_1_FindSpymaster\): stage 18 now, finished;', 'A1_1_FindSpymaster read back finished'),
                   (r'(?i)\(A1_2_AntabolisInformant\): stage 7 now, active;', 'A1_2_AntabolisInformant read back '
                                                                              'active at 7'))},
        _HASPHAT[-1]),
}
# The next rung as a waypoint entry (DBG-PLAYTHROUGH-73): a run that starts from the save puzzle_box (its start stage
# checks after the load what the save holds; the load itself comes before the script, so it has no line of its own
# here), takes the box back to Hasphat Antabolis and asks him about the Sixth House, and keeps the journal over the
# waypoint save hasphat_notes.
QUESTS['quests/main/from_puzzle_box_to_hasphat_notes'] = {
    'title': 'the main quest from the waypoint save puzzle_box: the box given to Hasphat Antabolis and his notes on '
             'the Sixth House for Caius Cosades (A1_2_AntabolisInformant 10 and 15)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['hollow hand']), 'the save\'s place, Arkngthand, Cells of Hollow Hand'),
                   (r'^assert journal A1_1_FindSpymaster = 18$', 'the journal A1_1_FindSpymaster at 18'),
                   (r'^assert journal A1_2_AntabolisInformant = 7$', 'the journal A1_2_AntabolisInformant at 7'),
                   (r'^assert item misc_dwrv_ark_cube00 = 1$', 'the puzzle box misc_dwrv_ark_cube00 carried')),
         'master': 'the waypoint save puzzle_box of quests/main/chain_to_puzzle_box: A1_1_FindSpymaster 18, '
                   'A1_2_AntabolisInformant 7, misc_dwrv_ark_cube00 carried'},
        {'id': 'back', 'kind': 'road', 'legs': 1},
        {'id': 'boxgiven', 'kind': 'talk', 'speaker': 'hasphat antabolis', 'map': MAPS['fighters'], 'approach': True,
         'steps': (('topic:favor', 'favor'),),
         'effects': ((r'^Event: Item removed \(id: misc_dwrv_ark_cube00, count 1\b',
                      'the box taken: Player->RemoveItem "misc_dwrv_Ark_cube00" 1'),),
         'journal': ('A1_2_AntabolisInformant', 10),
         'master': 'DIAL "Favor", speaker hasphat antabolis: INFO 17006234403263719357 (the box carried: '
                   'Player->RemoveItem "misc_dwrv_Ark_cube00" 1, Journal A1_2_AntabolisInformant 10, moddisposition '
                   '10; the entry before it needs index 10)'},
        {'id': 'notes', 'kind': 'talk', 'speaker': 'hasphat antabolis',
         'steps': (('topic:sixth_house', 'sixth house'),),
         'effects': ((r'^Event: Item added \(id: bk_a1_2_antabolistocosades, count 1\b',
                      'the notes carried: Player->AddItem "bk_A1_2_AntabolisToCosades" 1'),),
         'journal': ('A1_2_AntabolisInformant', 15),
         'master': 'DIAL "Sixth House", speaker hasphat antabolis, A1_2_AntabolisInformant 10 or more (the entry '
                   'before it needs 15): INFO 24786265931023614933 (Player->AddItem "bk_A1_2_AntabolisToCosades" 1, '
                   'Journal A1_2_AntabolisInformant 15)'},
        {'id': 'noteskept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save hasphat_notes)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A1_1_FindSpymaster\): stage 18 now, finished;', 'A1_1_FindSpymaster read back finished'),
                   (r'(?i)\(A1_2_AntabolisInformant\): stage 15 now, active;', 'A1_2_AntabolisInformant read back '
                                                                               'active at 15'))},
        _HASPHAT[-1]),
}
# The rung after it as a waypoint entry: from the save hasphat_notes, the notes taken to Caius Cosades (orders), his
# next orders (Sharn gra-Muzgob at the Balmora Mages Guild) and the journal kept over the waypoint save sharn_orders.
QUESTS['quests/main/from_hasphat_notes_to_sharn_orders'] = {
    'title': 'the main quest from the waypoint save hasphat_notes: Hasphat\'s notes given to Caius Cosades '
             '(A1_2_AntabolisInformant 20) and his orders to see Sharn gra-Muzgob (A1_4_MuzgobInformant 1)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['fighters']), 'the save\'s place, the Balmora Fighters Guild'),
                   (r'^assert journal A1_1_FindSpymaster = 18$', 'the journal A1_1_FindSpymaster at 18'),
                   (r'^assert journal A1_2_AntabolisInformant = 15$', 'the journal A1_2_AntabolisInformant at 15'),
                   (r'^assert item bk_a1_2_antabolistocosades = 1$', 'the notes bk_a1_2_antabolistocosades carried')),
         'master': 'the waypoint save hasphat_notes of quests/main/from_puzzle_box_to_hasphat_notes: '
                   'A1_1_FindSpymaster 18, A1_2_AntabolisInformant 15, bk_a1_2_antabolistocosades carried'},
        {'id': 'caius', 'kind': 'road', 'legs': 1},
        {'id': 'notesgiven', 'kind': 'talk', 'speaker': 'caius cosades', 'map': MAPS['caius'], 'approach': True,
         'steps': (('topic:orders', 'orders'),),
         'effects': ((r'^Event: Item removed \(id: bk_a1_2_antabolistocosades, count 1\b',
                      'the notes taken: Player->RemoveItem "bk_A1_2_AntabolisToCosades" 1'),),
         'journal': ('A1_2_AntabolisInformant', 20),
         'master': 'DIAL "orders", speaker caius cosades: INFO 2012622432489029727 (the notes carried, '
                   'A1_2_AntabolisInformant 15 or more: Player->RemoveItem "bk_A1_2_AntabolisToCosades" 1, Journal '
                   'A1_2_AntabolisInformant 20, moddisposition 10; the entries before it need a later stage)'},
        {'id': 'sharn', 'kind': 'talk', 'speaker': 'caius cosades',
         'steps': (('topic:orders', 'orders'),),
         'effects': (),
         'journal': ('A1_4_MuzgobInformant', 1),
         'master': 'DIAL "orders", speaker caius cosades, A1_2_AntabolisInformant 20 or more: INFO '
                   '23588256493054024115 (Journal A1_4_MuzgobInformant 1)'},
        {'id': 'sharnkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save sharn_orders)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A1_1_FindSpymaster\): stage 18 now, finished;', 'A1_1_FindSpymaster read back finished'),
                   (r'(?i)\(A1_2_AntabolisInformant\): stage 20 now, finished;', 'A1_2_AntabolisInformant read back '
                                                                                 'finished at 20'),
                   (r'(?i)\(A1_4_MuzgobInformant\): stage 1 now, active;', 'A1_4_MuzgobInformant read back active '
                                                                          'at 1'))},
        _HASPHAT[-1]),
}
# The rung after it: from the save sharn_orders, to Sharn gra-Muzgob in the Balmora Mages Guild, her errand and her
# directions to Andrano Ancestral Tomb (with Fireblade), the journal kept over the waypoint save sharn_errand.
QUESTS['quests/main/from_sharn_orders_to_sharn_errand'] = {
    'title': 'the main quest from the waypoint save sharn_orders: Sharn gra-Muzgob\'s errand and her directions to '
             'Andrano Ancestral Tomb (A1_4_MuzgobInformant 10 and 12)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['caius']), 'the save\'s place, the house of Caius Cosades'),
                   (r'^assert journal A1_2_AntabolisInformant = 20$', 'the journal A1_2_AntabolisInformant at 20'),
                   (r'^assert journal A1_4_MuzgobInformant = 1$', 'the journal A1_4_MuzgobInformant at 1')),
         'master': 'the waypoint save sharn_orders of quests/main/from_hasphat_notes_to_sharn_orders: '
                   'A1_1_FindSpymaster 18, A1_2_AntabolisInformant 20, A1_4_MuzgobInformant 1'},
        {'id': 'mages', 'kind': 'road', 'legs': 1},
        {'id': 'errand', 'kind': 'talk', 'speaker': 'sharn gra-muzgob', 'map': MAPS['mages'], 'approach': True,
         'steps': (('topic:errand', 'errand'),),
         'effects': (),
         'journal': ('A1_4_MuzgobInformant', 10),
         'master': 'DIAL "Errand", speaker sharn gra-muzgob, A1_4_MuzgobInformant 1 or more (the entries before it '
                   'need index 10 or 15): INFO 288918185757411443 (Journal A1_4_MuzgobInformant 10, addtopic '
                   'necromancers)'},
        {'id': 'tomb', 'kind': 'talk', 'speaker': 'sharn gra-muzgob',
         'steps': (('topic:andrano_ancestral_tomb', 'andrano ancestral tomb'),),
         'effects': ((r'^Event: Item added \(id: fireblade, count 1\b', 'Fireblade carried: player->additem '
                                                                         '"fireblade" 1'),),
         'journal': ('A1_4_MuzgobInformant', 12),
         'master': 'DIAL "Andrano Ancestral Tomb", speaker sharn gra-muzgob (the entry before it needs 12): INFO '
                   '1091431135261045346 (player->additem "fireblade" 1, sc_taldamsscorcher 2, sc_vitality 2, Journal '
                   'A1_4_MuzgobInformant 12)'},
        {'id': 'errandkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save sharn_errand)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A1_2_AntabolisInformant\): stage 20 now, finished;', 'A1_2_AntabolisInformant read back '
                                                                                 'finished at 20'),
                   (r'(?i)\(A1_4_MuzgobInformant\): stage 12 now, active;', 'A1_4_MuzgobInformant read back active '
                                                                           'at 12'))},
        _HASPHAT[-1]),
}
# The rung after it: from the save sharn_errand, the road into Andrano Ancestral Tomb, its undead fought, the skull of
# Llevule Andrano taken (an item without a script: no journal index of its own), the state kept over the waypoint save
# llevule_skull.
QUESTS['quests/main/from_sharn_errand_to_llevule_skull'] = {
    'title': 'the main quest from the waypoint save sharn_errand: the skull of Llevule Andrano taken in Andrano '
             'Ancestral Tomb (A1_4_MuzgobInformant stays at 12)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['mages']), 'the save\'s place, the Balmora Mages Guild'),
                   (r'^assert journal A1_4_MuzgobInformant = 12$', 'the journal A1_4_MuzgobInformant at 12'),
                   (r'^assert item fireblade = 1$', 'Fireblade carried')),
         'master': 'the waypoint save sharn_errand of quests/main/from_sharn_orders_to_sharn_errand: '
                   'A1_2_AntabolisInformant 20, A1_4_MuzgobInformant 12, Fireblade carried'},
        {'id': 'tombroad', 'kind': 'road', 'legs': 1},
        {'id': 'skull', 'kind': 'take', 'item': 'misc_skull_llevule', 'map': MAPS['andrano'],
         'effects': ((r'^Event: Item added \(id: misc_skull_llevule, count 1\b', 'the skull carried'),),
         'journal': None,
         'master': 'MISC misc_Skull_Llevule "Skull of Llevule Andrano" (reference 376620, Andrano Ancestral Tomb), no '
                   'script: taken as any item; DIAL "Errand" takes it from index 10 (INFO 2369241622602432340)'},
        {'id': 'skullkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save llevule_skull)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A1_4_MuzgobInformant\): stage 12 now, active;', 'A1_4_MuzgobInformant read back active '
                                                                           'at 12'))},
        _HASPHAT[-1]),
}
# The same rung with the tomb walked (its road above reached the skull by the teleport fallback, the tomb's undead not
# fought): the tomb's door outside (leg 1, a teleport from Balmora, declared), then on foot: its door used (leg 2) and,
# inside, the two hinged doors on the path grid's route to the skull opened (legs 3 and 4) and the skull reached (leg
# 5), the undead that come at the player fought on the way. The route is the tomb's PGRD (Morrowind.esm): from the
# arrival (1376 7552 14624 in the master's units) down to the skull's room, past doors 332331 and 332329, the
# bonewalker 331123 by the skull. The tomb's undead (its CELL references): bonewalker 331123, bonewalker_weak 331124, skeleton archers 441376 and
# 441380, ancestor_ghost 441377, skeleton 441378, skeleton_weak 452515 and 452516.
TOMB_FOES = {331123: 'bonewalker', 331124: 'bonewalker_weak', 441376: 'skeleton archer', 441377: 'ancestor_ghost',
             441378: 'skeleton', 441380: 'skeleton archer', 452515: 'skeleton_weak', 452516: 'skeleton_weak'}
_SKULL_RUNG = QUESTS['quests/main/from_sharn_errand_to_llevule_skull']['stages']
QUESTS['quests/main/tomb_walk_to_llevule_skull'] = {
    'title': 'the main quest from the waypoint save sharn_errand: Andrano Ancestral Tomb walked, its undead fought, and '
             'the skull of Llevule Andrano taken (A1_4_MuzgobInformant stays at 12)',
    'stages': (_SKULL_RUNG[0],
               {'id': 'tombkit', 'kind': 'prep',
                'what': 'six Restore Health potions and a silver war axe given (give-items) for the tomb\'s undead at '
                        'level 1, the axe equipped (console-equip) and readied: the ancestor ghost resists normal '
                        'weapons, which a silver axe is not, and Axe is a major skill of the Barbarian, while Short '
                        'Blade (Fireblade) is at 5: a hit chance of -10 against the ghost'},
               {'id': 'tombroad', 'kind': 'road', 'legs': 5, 'walk_from': 2, 'foes': TOMB_FOES},
               ) + _SKULL_RUNG[2:],
}
# The rung after it: from the save llevule_skull, the skull back to Sharn gra-Muzgob (errand), her notes on the
# Nerevarine cult, the journal kept over the waypoint save sharn_notes.
QUESTS['quests/main/from_llevule_skull_to_sharn_notes'] = {
    'title': 'the main quest from the waypoint save llevule_skull: the skull given to Sharn gra-Muzgob and her notes '
             'on the Nerevarine cult for Caius Cosades (A1_4_MuzgobInformant 15 and 20)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['andrano']), 'the save\'s place, Andrano Ancestral Tomb'),
                   (r'^assert journal A1_4_MuzgobInformant = 12$', 'the journal A1_4_MuzgobInformant at 12'),
                   (r'^assert item misc_skull_llevule = 1$', 'the skull misc_skull_llevule carried')),
         'master': 'the waypoint save llevule_skull of quests/main/from_sharn_errand_to_llevule_skull: '
                   'A1_4_MuzgobInformant 12, misc_skull_llevule carried'},
        {'id': 'sharnback', 'kind': 'road', 'legs': 1},
        {'id': 'skullgiven', 'kind': 'talk', 'speaker': 'sharn gra-muzgob', 'map': MAPS['mages'], 'approach': True,
         'steps': (('topic:errand', 'errand'),),
         'effects': ((r'^Event: Item removed \(id: misc_skull_llevule, count 1\b',
                      'the skull taken: Player->RemoveItem "misc_skull_llevule" 1'),),
         'journal': ('A1_4_MuzgobInformant', 15),
         'master': 'DIAL "Errand", speaker sharn gra-muzgob: INFO 2369241622602432340 (index 10 or more, the skull '
                   'carried: Player->RemoveItem "misc_skull_llevule" 1, Journal A1_4_MuzgobInformant 15, '
                   'ModReputation 1, moddisposition 10; the entry before it needs 15)'},
        {'id': 'cult', 'kind': 'talk', 'speaker': 'sharn gra-muzgob',
         'steps': (('topic:nerevarine_cult', 'nerevarine cult'),),
         'effects': ((r'^Event: Item added \(id: bk_a1_4_sharnsnotes, count 1\b',
                      'her notes carried: Player->AddItem "bk_A1_4_SharnsNotes" 1'),),
         'journal': ('A1_4_MuzgobInformant', 20),
         'master': 'DIAL "Nerevarine cult", speaker sharn gra-muzgob, A1_4_MuzgobInformant 15 or more (the entries '
                   'before it need 20 or C3_DestroyDagoth 50): INFO 2436419953283993854 (Player->AddItem '
                   '"bk_A1_4_SharnsNotes" 1, Journal A1_4_MuzgobInformant 20)'},
        {'id': 'cultkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save sharn_notes)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A1_4_MuzgobInformant\): stage 20 now, active;', 'A1_4_MuzgobInformant read back active '
                                                                           'at 20'))},
        _HASPHAT[-1]),
}
# The rung after it: from the save sharn_notes, Sharn's notes to Caius Cosades (orders: index 25 below level 3, the
# rank of Blades Apprentice), his scrolls under Blades Apprentice (55), the journal kept over the save blades_apprentice.
QUESTS['quests/main/from_sharn_notes_to_blades_apprentice'] = {
    'title': 'the main quest from the waypoint save sharn_notes: Sharn\'s notes given to Caius Cosades, the promotion '
             'to Blades Apprentice and his scrolls (A1_4_MuzgobInformant 25 and 55)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['mages']), 'the save\'s place, the Balmora Mages Guild'),
                   (r'^assert journal A1_4_MuzgobInformant = 20$', 'the journal A1_4_MuzgobInformant at 20'),
                   (r'^assert item bk_a1_4_sharnsnotes = 1$', 'the notes bk_a1_4_sharnsnotes carried')),
         'master': 'the waypoint save sharn_notes of quests/main/from_llevule_skull_to_sharn_notes: '
                   'A1_4_MuzgobInformant 20, bk_a1_4_sharnsnotes carried'},
        {'id': 'caiusagain', 'kind': 'road', 'legs': 1},
        {'id': 'promoted', 'kind': 'talk', 'speaker': 'caius cosades', 'map': MAPS['caius'], 'approach': True,
         'steps': (('topic:orders', 'orders'),),
         'effects': ((r'^Event: Item removed \(id: bk_a1_4_sharnsnotes, count 1\b',
                      'the notes taken: Player->RemoveItem "bk_A1_4_SharnsNotes" 1'),
                     (r'^Event: Faction rank changed \(id: blades, rank 1\b', 'the rank of Blades Apprentice: '
                                                                              'PCRaiseRank')),
         'journal': ('A1_4_MuzgobInformant', 25),
         'master': 'DIAL "orders", speaker caius cosades: INFO 2581185871472231536 (PCLevel below 3, the notes carried, '
                   'A1_4_MuzgobInformant 20 or more: Player->RemoveItem "bk_A1_4_SharnsNotes" 1, ModDisposition 10, '
                   'Journal A1_4_MuzgobInformant 25, PCRaiseRank; from level 3 INFO 297749082693230546 sets 30)'},
        {'id': 'apprentice', 'kind': 'talk', 'speaker': 'caius cosades',
         'steps': (('topic:blades_apprentice', 'blades apprentice'),),
         'effects': ((r'^Event: Item added \(id: sc_divineintervention, count 1\b',
                      'the scroll of Divine Intervention: Player->AddItem "sc_divineintervention" 1'),),
         'journal': ('A1_4_MuzgobInformant', 55),
         'master': 'DIAL "Blades Apprentice", speaker caius cosades (the entries before it need 55 or '
                   'A2_1_MeetSulMatuul): INFO 1010328727326818700 (Player->AddItem "sc_divineintervention" 1, '
                   '"sc_almsiviintervention" 1, Journal A1_4_MuzgobInformant 55)'},
        {'id': 'apprenticekept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save blades_apprentice)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A1_4_MuzgobInformant\): stage 55 now, finished;', 'A1_4_MuzgobInformant read back '
                                                                             'finished at 55'))},
        _HASPHAT[-1]),
}
# Rung 8: Caius's next orders need level 3 (orders, INFO 140525241648531121: PCLevel 3 or more; below it INFO
# 7418104811174331576 sends the player away). From the save blades_apprentice (level 1, no rest in the chain so far):
# two declared gym visits (prep stages: Axe trained by blows struck in the ring until a level-up is due), each followed
# by the level-up played (levelup stages: a full night in Caius's bed, reference 57329, which has no owner, and the
# level-up box's coins and OK placed with the pointer); then the orders (A1_V_VivecInformants 1, 200 gold, his note
# bk_A1_V_VivecInformants) and the journal kept over the waypoint save vivec_informants.
_GYM = ('the stats gym visited (teleport) for a level-up due at level %d: the gym\'s axe kit (give-items, fresh each '
        'try) and a mudcrab at the ring (gym-workout); Axe trained by blows struck as the player strikes them, then back '
        'with the gains')


def _levelup(level):
    """The evidence of a level-up played to LEVEL (engine/aga/src/aw_wait.c debug_report, aw_levelup.c box_ok)."""
    return ((r'^dbg rest: after: .*; the level-up box opened$', 'a full rest that opened the level-up box'),
            (r'^dbg rest: OK \(kind: full gameplay\b', 'the rest by the rest window\'s own code'),
            (r'^Pointer at 258 185 \(window open\b', 'the pointer on the box\'s OK'),
            (r'^Level up: level %d, health \d+/\d+\.$' % level, 'the box\'s OK taken: level %d' % level))


QUESTS['quests/main/from_blades_apprentice_to_vivec_informants'] = {
    'title': 'the main quest from the waypoint save blades_apprentice: level 3 reached (two declared gym visits, each '
             'level-up played), then Caius Cosades\'s orders for the Vivec informants (A1_V_VivecInformants 1)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['caius']), 'the save\'s place, Caius\'s house'),
                   (r'^assert journal A1_4_MuzgobInformant = 55$', 'the journal A1_4_MuzgobInformant at 55'),
                   (r'^waitfor line "Level 1, level progress " timeout [0-9.]+$', 'the character at level 1')),
         'master': 'the waypoint save blades_apprentice of quests/main/from_sharn_notes_to_blades_apprentice: '
                   'A1_4_MuzgobInformant 55, level 1'},
        {'id': 'gymtwo', 'kind': 'prep', 'what': _GYM % 2},
        {'id': 'boxtwo', 'kind': 'levelup', 'level': 2, 'lines': _levelup(2)},
        {'id': 'gymthree', 'kind': 'prep', 'what': _GYM % 3},
        {'id': 'boxthree', 'kind': 'levelup', 'level': 3, 'lines': _levelup(3)},
        {'id': 'informants', 'kind': 'talk', 'speaker': 'caius cosades', 'map': MAPS['caius'], 'approach': True,
         'steps': (('link:orders', 'orders'),),
         'effects': ((r'^Event: Item added \(id: gold_001, count 200\b', '200 gold: Player->AddItem "Gold_001" 200'),
                     (r'^Event: Item added \(id: bk_a1_v_vivecinformants, count 1\b',
                      'his note: Player->AddItem "bk_A1_V_VivecInformants" 1')),
         'journal': ('A1_V_VivecInformants', 1),
         'master': 'DIAL "orders", speaker caius cosades: INFO 140525241648531121 (A1_4_MuzgobInformant 25 or more, '
                   'PCLevel 3 or more: Player->AddItem "Gold_001" 200, Player->AddItem "bk_A1_V_VivecInformants" 1, '
                   'Journal A1_V_VivecInformants 1; below level 3 INFO 7418104811174331576, not ready yet)'},
        {'id': 'informantskept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save vivec_informants)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A1_V_VivecInformants\): stage 1 now, active;', 'A1_V_VivecInformants read back active '
                                                                          'at 1'),
                   (r'^Level 3, level progress \d+/\d+', 'the level read back: 3'))},
        _HASPHAT[-1]),
}
# Rung 9, the first of the three Vivec informants (A1_10_MehraMilo): from the save vivec_informants, the road to Mehra
# Milo in the Library of Vivec (one leg, the teleport fallback: the silt strider's menu cannot be chosen from a script
# yet, DBG-TRAVEL-RIDE-SCRIPTED-74), her two greetings (greeting stages: the game picks a greeting as the window opens,
# no topic is asked; the journal index its result sets is the evidence), Progress of Truth and the Nerevarine cult, and
# the journal kept over the waypoint save mehra_milo. Her script MehraMiloScript sets travelDone when her AiTravel to the
# back of the library is done; the second greeting needs it.
QUESTS['quests/main/from_vivec_informants_to_mehra_milo'] = {
    'title': 'the main quest from the waypoint save vivec_informants: Mehra Milo met in the Library of Vivec, followed to '
             'the back of the library and asked about Progress of Truth and the Nerevarine cult (A1_10_MehraMilo 10, 20, '
             '30 and 50)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['caius']), 'the save\'s place, Caius\'s house'),
                   (r'^assert journal A1_V_VivecInformants = 1$', 'the journal A1_V_VivecInformants at 1'),
                   (r'^assert item bk_a1_v_vivecinformants = 1$', 'Caius\'s note bk_a1_v_vivecinformants carried'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save vivec_informants of quests/main/from_blades_apprentice_to_vivec_informants: '
                   'A1_4_MuzgobInformant 55, A1_V_VivecInformants 1, bk_A1_V_VivecInformants carried, level 3'},
        {'id': 'library', 'kind': 'road', 'legs': 1},
        {'id': 'milo', 'kind': 'talk', 'speaker': 'mehra milo', 'map': MAPS['library'], 'approach': True,
         'greeting': True, 'steps': (), 'effects': (),
         'journal': ('A1_10_MehraMilo', 10),
         'master': 'DIAL "Greeting 5", speaker mehra milo, A1_V_VivecInformants 1 or more (the entries before it need '
                   'A1_10_MehraMilo 10 or 50, or travelDone 1): INFO 252108991767214832 (AiTravel -6 1734 -114, Journal '
                   'A1_10_MehraMilo 10, Goodbye)'},
        {'id': 'backroom', 'kind': 'talk', 'speaker': 'mehra milo', 'map': MAPS['library'], 'approach': True,
         'greeting': True, 'steps': (), 'effects': (),
         'journal': ('A1_10_MehraMilo', 20),
         'master': 'MehraMiloScript: travelDone 1 when her AiTravel is done (or past Y 1730); DIAL "Greeting 5", speaker '
                   'mehra milo: INFO 21168250872981731791 (travelDone 1, A1_V_VivecInformants 1 or more: Journal '
                   'A1_10_MehraMilo 20, addtopic "Progress of Truth"); travelDone 0: INFO 4429145741529722521, no change'},
        {'id': 'truth', 'kind': 'talk', 'speaker': 'mehra milo',
         'steps': (('topic:progress_of_truth', 'progress of truth'),),
         'effects': (),
         'journal': ('A1_10_MehraMilo', 30),
         'master': 'DIAL "Progress of Truth", speaker mehra milo, A1_V_VivecInformants 1 or more, A2_4_MiloGone below 1: '
                   'INFO 674262862325718452 (Journal A1_10_MehraMilo 30)'},
        {'id': 'milocult', 'kind': 'talk', 'speaker': 'mehra milo',
         'steps': (('topic:nerevarine_cult', 'nerevarine cult'),),
         'effects': (),
         'journal': ('A1_10_MehraMilo', 50),
         'master': 'DIAL "Nerevarine cult", speaker mehra milo (the entries before it need A1_10_MehraMilo 50 or '
                   'C3_DestroyDagoth 50): INFO 5662240352721728034 (Journal A1_10_MehraMilo 50, modDisposition 10)'},
        {'id': 'milokept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save mehra_milo)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A1_10_MehraMilo\): stage 50 now, finished;', 'A1_10_MehraMilo read back finished at 50'),
                   (r'(?i)\(A1_V_VivecInformants\): stage 1 now, active;', 'A1_V_VivecInformants read back active '
                                                                          'at 1'))},
        _HASPHAT[-1]),
}
# Rung 10, the second of the three Vivec informants (A1_7HuleeyaInformant): from the save mehra_milo, the road to
# Huleeya in the Black Shalk Cornerclub (one leg, the teleport fallback, DBG-TRAVEL-RIDE-SCRIPTED-74), her three topics,
# the thugs' attack her answer starts (the fight path: a fight stage, declared, outside the ladder, played), the walk
# to Jobasha's Rare Books with her following (two legs on foot), the arrival (her script HuleeyaFollow sets 20 when
# the player is in the shop while her follow runs, and greets him), the Nerevarine cult, and the journal kept over
# the waypoint save huleeya.
_THUGS = {217852: 'urven davor', 217853: 'ethys savil', 217854: 'favel gobor'}
QUESTS['quests/main/from_mehra_milo_to_huleeya'] = {
    'title': 'the main quest from the waypoint save mehra_milo: Huleeya met in the Black Shalk Cornerclub, the thugs '
             'who attack fought, Huleeya followed to Jobasha\'s Rare Books and asked about the Nerevarine cult '
             '(A1_7HuleeyaInformant 1, 2, 18, 20 and 50)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['library']), 'the save\'s place, the Library of Vivec'),
                   (r'^assert journal A1_10_MehraMilo = 50$', 'the journal A1_10_MehraMilo at 50'),
                   (r'^assert item bk_a1_v_vivecinformants = 1$', 'Caius\'s note bk_a1_v_vivecinformants carried'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save mehra_milo of quests/main/from_vivec_informants_to_mehra_milo: '
                   'A1_V_VivecInformants 1, A1_10_MehraMilo 50, bk_A1_V_VivecInformants carried, level 3'},
        {'id': 'cornerclub', 'kind': 'road', 'legs': 1},
        {'id': 'huleeya', 'kind': 'talk', 'speaker': 'huleeya', 'map': MAPS['cornerclub'], 'approach': True,
         'steps': (("link:friend's_bookstore", "friend's bookstore"),),
         'effects': (),
         'journal': ('A1_7HuleeyaInformant', 1),
         'master': 'DIAL "Greeting 5", speaker huleeya, TalkedToPC 0, A1_V_VivecInformants 1 or more: INFO '
                   '2507632029393927903 (no change); DIAL "friend\'s bookstore", speaker huleeya, in the Black Shalk '
                   'Cornerclub: INFO 2061188022966727680 (Journal A1_7HuleeyaInformant 1)'},
        {'id': 'fools', 'kind': 'talk', 'speaker': 'huleeya',
         'steps': (('link:troublesome_fools', 'troublesome fools'),),
         'effects': (),
         'journal': ('A1_7HuleeyaInformant', 2),
         'master': 'DIAL "troublesome fools", speaker huleeya, in the Black Shalk Cornerclub, the thugs alive: INFO '
                   '6972632857616578 (Journal A1_7HuleeyaInformant 2)'},
        {'id': 'travel', 'kind': 'talk', 'speaker': 'huleeya', 'map': MAPS['cornerclub'], 'approach': True,
         'steps': (('link:travel_together', 'travel together'), ('choice:1', 'travel together')),
         'effects': (),
         'journal': ('A1_7HuleeyaInformant', 18),
         'master': 'DIAL "travel together", speaker huleeya: INFO 178631673225958934 (Choice 1 or 2); Choice 1 with '
                   'A1_7HuleeyaInformant below 15: INFO 23461218033190417363 (AiFollowCell Player "Vivec, Jobasha\'s '
                   'Rare Books", Journal A1_7HuleeyaInformant 18, ModFight 40 and StartCombat Player on Favel Gobor, '
                   'Urven Davor and Ethys Savil, Goodbye); at 15 (the thugs talked round) INFO 11390266152058014181, '
                   'no attack'},
        {'id': 'thugs', 'kind': 'fight', 'foes': _THUGS,
         'what': 'the three thugs Huleeya\'s answer sets on the player (the fight path: talking them round needs their '
                 'disposition at 60, their "filthy lizard" answer, and the persuasion window has no dbg '
                 'autodialogue step yet)',
         'master': 'INFO 23461218033190417363: "Favel Gobor"->ModFight 40, "Urven Davor"->ModFight 40, "Ethys '
                   'Savil"->ModFight 40, then StartCombat Player on each'},
        {'id': 'escort', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'arrival', 'kind': 'arrive', 'from_map': MAPS['lower waistworks'], 'map': MAPS['jobasha'], 'follower': 'huleeya',
         'journal': ('A1_7HuleeyaInformant', 20),
         'master': 'HuleeyaFollow: while her follow runs (GetCurrentAiPackage 3), GetPCCell "Vivec, Jobasha\'s Rare '
                   'Books" (or the follow done): Journal A1_7HuleeyaInformant 20, Player->ModReputation 1, '
                   'ModDisposition 30, ForceGreeting; her greeting then INFO 2446243852524230618 (index 20 or more)'},
        {'id': 'cult', 'kind': 'talk', 'speaker': 'huleeya',
         'steps': (('link:nerevarine_cult', 'nerevarine cult'),),
         'effects': ((r'^Event: Item added \(id: bk_a1_7_huleeyainformant, count 1\b',
                      'her notes given: Player->AddItem "bk_A1_7_HuleeyaInformant" 1'),),
         'journal': ('A1_7HuleeyaInformant', 50),
         'master': 'DIAL "Nerevarine cult", speaker huleeya, A1_7HuleeyaInformant 20 or more: INFO 678171652181916488 '
                   '(Player->AddItem "bk_A1_7_HuleeyaInformant" 1, Journal A1_7HuleeyaInformant 50)'},
        {'id': 'huleeyakept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save huleeya)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A1_7HuleeyaInformant\): stage 50 now, finished;', 'A1_7HuleeyaInformant read back finished '
                                                                           'at 50'),
                   (r'(?i)\(A1_V_VivecInformants\): stage 1 now, active;', 'A1_V_VivecInformants read back active '
                                                                          'at 1'))},
        _HASPHAT[-1]),
}
# Rung 11, the third of the three Vivec informants (A1_6_AddhiranirrInformant): from the save huleeya, Addhiranirr in
# the St. Olms Underworks and her topic Census and Excise agent (12), Duvianus Platorius in the St. Olms Waistworks
# told she left by gondola (15), her greeting's thanks (30), the Sixth House cult (45, the index Caius's report checks
# for exactly), and the journal kept over the waypoint save addhiranirr. Each walk to another map is the teleport
# fallback, declared.
QUESTS['quests/main/from_huleeya_to_addhiranirr'] = {
    'title': 'the main quest from the waypoint save huleeya: Addhiranirr met in the St. Olms Underworks, Duvianus '
             'Platorius told she took a gondola to the mainland, her thanks and the Sixth House cult '
             '(A1_6_AddhiranirrInformant 12, 15, 30 and 45)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['jobasha']), 'the save\'s place, Jobasha\'s Rare Books'),
                   (r'^assert journal A1_7HuleeyaInformant = 50$', 'the journal A1_7HuleeyaInformant at 50'),
                   (r'^assert item bk_a1_7_huleeyainformant = 1$', 'Huleeya\'s notes bk_a1_7_huleeyainformant carried'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save huleeya of quests/main/from_mehra_milo_to_huleeya: A1_V_VivecInformants 1, '
                   'A1_10_MehraMilo 50, A1_7HuleeyaInformant 50, bk_A1_7_HuleeyaInformant carried, level 3'},
        {'id': 'underworks', 'kind': 'road', 'legs': 1},
        {'id': 'addhiranirr', 'kind': 'talk', 'speaker': 'addhiranirr', 'map': MAPS['underworks'], 'approach': True,
         'steps': (('link:census_and_excise_agent', 'census and excise agent'),),
         'effects': (),
         'journal': ('A1_6_AddhiranirrInformant', 12),
         'master': 'DIAL "Greeting 5", speaker addhiranirr, A1_V_VivecInformants 1 or more, TalkedToPC 0: INFO '
                   '2711927743097530568 (no change); DIAL "Census and Excise agent", speaker addhiranirr: INFO '
                   '10835105092190023105 (Journal A1_6_AddhiranirrInformant 12)'},
        {'id': 'duvianus', 'kind': 'road', 'legs': 1},
        {'id': 'lie', 'kind': 'talk', 'speaker': 'duvianus platorius', 'map': MAPS['olms waistworks'], 'approach': True,
         'steps': (('topic:addhiranirr', 'addhiranirr'), ('choice:1', 'addhiranirr')),
         'effects': (),
         'journal': ('A1_6_AddhiranirrInformant', 15),
         'master': 'DIAL "Addhiranirr", speaker duvianus platorius, A1_6_AddhiranirrInformant 12 or more: INFO '
                   '18068278061564118475 (Choice: 1 the lie, a gondola to the mainland; 2 no; 3 the underworks); '
                   'Choice 1: INFO 92883195733039123 (Journal A1_6_AddhiranirrInformant 15); Choice 3: INFO '
                   '309721447752941233 (Journal 53, the bad path)'},
        {'id': 'back', 'kind': 'road', 'legs': 1},
        {'id': 'thanks', 'kind': 'talk', 'speaker': 'addhiranirr', 'map': MAPS['underworks'], 'approach': True,
         'greeting': True, 'steps': (), 'effects': (),
         'journal': ('A1_6_AddhiranirrInformant', 30),
         'master': 'DIAL "Greeting 5", speaker addhiranirr, A1_6_AddhiranirrInformant 15 or more (the entries before '
                   'it need 30 or more, or Duvianus Platorius dead): INFO 231077081982824335 (Journal '
                   'A1_6_AddhiranirrInformant 30, modDisposition 20, "Duvianus Platorius"->disable)'},
        {'id': 'sixth', 'kind': 'talk', 'speaker': 'addhiranirr',
         'steps': (('link:sixth_house_cult', 'sixth house cult'),),
         'effects': (),
         'journal': ('A1_6_AddhiranirrInformant', 45),
         'master': 'DIAL "Sixth House cult", speaker addhiranirr, A1_6_AddhiranirrInformant 30: INFO '
                   '1011126011849311346 (Journal A1_6_AddhiranirrInformant 45)'},
        {'id': 'addhiranirrkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save addhiranirr)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A1_6_AddhiranirrInformant\): stage 45 now, finished;',
                    'A1_6_AddhiranirrInformant read back finished at 45'),
                   (r'(?i)\(A1_V_VivecInformants\): stage 1 now, active;', 'A1_V_VivecInformants read back active '
                                                                          'at 1'))},
        _HASPHAT[-1]),
}
# Rung 12, the report on the three Vivec informants (A1_V_VivecInformants 50): from the save addhiranirr, a copy of
# Progress of Truth given (a declared prep: Caius's answer that sends the player for one comes before the report in the
# file's order), the road to Caius in Balmora (the teleport fallback, declared), the report under orders (50, the rank
# of Blades Journeyman, 200 gold), and the journal kept over the waypoint save caius_report.
QUESTS['quests/main/from_addhiranirr_to_caius_report'] = {
    'title': 'the main quest from the waypoint save addhiranirr: a copy of Progress of Truth given (declared), the report '
             'on the three Vivec informants to Caius Cosades and the rank of Blades Journeyman (A1_V_VivecInformants 50)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['underworks']), 'the save\'s place, the St. Olms Underworks'),
                   (r'^assert journal A1_6_AddhiranirrInformant = 45$', 'the journal A1_6_AddhiranirrInformant at 45'),
                   (r'^assert item bk_a1_7_huleeyainformant = 1$', 'Huleeya\'s notes bk_a1_7_huleeyainformant carried'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save addhiranirr of quests/main/from_huleeya_to_addhiranirr: A1_V_VivecInformants 1, '
                   'A1_10_MehraMilo 50, A1_7HuleeyaInformant 50, A1_6_AddhiranirrInformant 45, '
                   'bk_A1_7_HuleeyaInformant carried, level 3'},
        {'id': 'truthbook', 'kind': 'prep',
         'what': 'a copy of Progress of Truth given (give-items): Caius\'s answer to orders without one (INFO '
                 '1629619842882527404, no journal change) comes before the report in the file\'s order; buying it is '
                 'the played path once a barter has a console word'},
        {'id': 'caiusreport', 'kind': 'road', 'legs': 1},
        {'id': 'report', 'kind': 'talk', 'speaker': 'caius cosades', 'map': MAPS['caius'], 'approach': True,
         'steps': (('link:orders', 'orders'),),
         'effects': ((r'^Event: Item added \(id: gold_001, count 200\b', '200 gold: player->additem gold_001 200'),
                     (r'^Event: Faction rank changed \(id: blades, rank 2\b', 'the rank of Blades Journeyman: '
                                                                              'PCRaiseRank')),
         'journal': ('A1_V_VivecInformants', 50),
         'master': 'DIAL "Orders", speaker caius cosades: INFO 13405161733617114 (A1_6_AddhiranirrInformant 45, '
                   'A1_7HuleeyaInformant 50 or more, A1_10_MehraMilo 50 or more: Journal A1_V_VivecInformants 50, '
                   'moddisposition 10, PCRaiseRank, player->additem gold_001 200); before it INFO 1629619842882527404 '
                   '(no bk_progressoftruth carried) and INFO 275376449799317721 (no bk_A1_7_HuleeyaInformant carried)'},
        {'id': 'reportkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save caius_report)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A1_V_VivecInformants\): stage 50 now, finished;', 'A1_V_VivecInformants read back '
                                                                             'finished at 50'),
                   (r'(?i)\(A1_6_AddhiranirrInformant\): stage 45 now, finished;',
                    'A1_6_AddhiranirrInformant read back finished at 45'))},
        _HASPHAT[-1]),
}
# Rung 13, the Ashlander informant (A1_11_ZainsubaniInformant): from the save caius_report, Caius's orders (1, 100 gold),
# the road to Hassour Zainsubani in the Ald Skar Inn (the teleport fallback, declared), his gift customs (20), a book of
# Ashlander poetry he does not own given (a declared prep), the gift taken (32) and his notes (50), and the journal kept
# over the waypoint save zainsubani.
QUESTS['quests/main/from_caius_report_to_zainsubani'] = {
    'title': 'the main quest from the waypoint save caius_report: Caius\'s orders for Hassour Zainsubani, his gift customs '
             'in the Ald Skar Inn, a book of poetry given (declared) and his notes (A1_11_ZainsubaniInformant 1, 20, 32 '
             'and 50)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['caius']), 'the save\'s place, Caius\'s house'),
                   (r'^assert journal A1_V_VivecInformants = 50$', 'the journal A1_V_VivecInformants at 50'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save caius_report of quests/main/from_addhiranirr_to_caius_report: '
                   'A1_V_VivecInformants 50, the rank of Blades Journeyman, level 3'},
        {'id': 'zainsubani', 'kind': 'talk', 'speaker': 'caius cosades', 'map': MAPS['caius'], 'approach': True,
         'steps': (('link:orders', 'orders'),),
         'effects': ((r'^Event: Item added \(id: gold_001, count 100\b', '100 gold: player->additem gold_001 100'),),
         'journal': ('A1_11_ZainsubaniInformant', 1),
         'master': 'DIAL "Orders", speaker caius cosades: INFO 443826593117014513 (SpyMasterScript localDaysPassed 1 or '
                   'more, A1_V_VivecInformants 50 or more: Journal A1_11_ZainsubaniInformant 1, player->additem '
                   'gold_001 100); localDaysPassed below 1: INFO 2919124893811226563, not ready yet'},
        {'id': 'aldskar', 'kind': 'road', 'legs': 1},
        {'id': 'customs', 'kind': 'talk', 'speaker': 'hassour zainsubani', 'map': MAPS['ald skar'], 'approach': True,
         'steps': (('topic:business', 'business'), ('choice:1', 'business'),
                   ('link:thoughtful_gift', 'thoughtful gift')),
         'effects': (),
         'journal': ('A1_11_ZainsubaniInformant', 20),
         'master': 'DIAL "business", speaker hassour zainsubani, A1_11_ZainsubaniInformant 1 or more: INFO '
                   '3224919880373231894 (Choice 1 the gift customs), INFO 18391127743166232332 (Choice 1); DIAL '
                   '"thoughtful gift": INFO 3002928192381218202 (Journal 20, Goodbye; the entry before it, INFO '
                   '2507732579268392392, Journal 34, needs disposition 80)'},
        {'id': 'giftbook', 'kind': 'prep',
         'what': 'a copy of Words of the Wind given (give-items), the book of Ashlander poetry Hassour Zainsubani does '
                 'not own; buying it from Codus Callonus in Ald\'ruhn is the played path once a barter has a console '
                 'word'},
        {'id': 'gift', 'kind': 'talk', 'speaker': 'hassour zainsubani', 'map': MAPS['ald skar'], 'approach': True,
         'steps': (('topic:business', 'business'), ('link:thoughtful_gift', 'thoughtful gift')),
         'effects': ((r'^Event: Item removed \(id: bk_words_of_the_wind, count 1\b',
                      'the gift taken: player->removeitem "bk_words_of_the_wind" 1'),),
         'journal': ('A1_11_ZainsubaniInformant', 32),
         'master': 'DIAL "thoughtful gift", speaker hassour zainsubani, bk_words_of_the_wind carried, '
                   'A1_11_ZainsubaniInformant 1 or more: INFO 5620221702201717473 (Journal 32, SetDisposition 70, '
                   'player->removeitem "bk_words_of_the_wind" 1)'},
        {'id': 'hassournotes', 'kind': 'talk', 'speaker': 'hassour zainsubani',
         'steps': (('topic:ashlanders', 'ashlanders'),),
         'effects': ((r'^Event: Item added \(id: bk_a1_11_zainsubaninotes, count 1\b',
                      'his notes: Player->AddItem "bk_A1_11_ZainsubaniNotes" 1'),),
         'journal': ('A1_11_ZainsubaniInformant', 50),
         'master': 'DIAL "Ashlanders", speaker hassour zainsubani, A1_11_ZainsubaniInformant 31 or more: INFO '
                   '169562763275484215 (Player->AddItem "bk_A1_11_ZainsubaniNotes" 1, Journal 50)'},
        {'id': 'zainsubanikept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save zainsubani)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A1_11_ZainsubaniInformant\): stage 50 now, finished;',
                    'A1_11_ZainsubaniInformant read back finished at 50'))},
        _HASPHAT[-1]),
}
# Rung 14, the notes to Caius and the Urshilaku orders (A2_1_MeetSulMatuul 1): from the save zainsubani, the road to
# Caius in Balmora (the teleport fallback, declared), orders and its three Continue choices (a promotion, 200 gold, the
# decoded package), and the journal kept over the waypoint save urshilaku_orders.
QUESTS['quests/main/from_zainsubani_to_urshilaku_orders'] = {
    'title': 'the main quest from the waypoint save zainsubani: Hassour Zainsubani\'s notes reported to Caius Cosades, '
             'the Emperor\'s plan told, a promotion and the orders for the Urshilaku camp (A2_1_MeetSulMatuul 1)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['ald skar']), 'the save\'s place, the Ald Skar Inn'),
                   (r'^assert journal A1_11_ZainsubaniInformant = 50$', 'the journal A1_11_ZainsubaniInformant at 50'),
                   (r'^assert item bk_a1_11_zainsubaninotes = 1$', 'Hassour\'s notes carried'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save zainsubani of quests/main/from_caius_report_to_zainsubani: '
                   'A1_11_ZainsubaniInformant 50, bk_A1_11_ZainsubaniNotes carried, level 3'},
        {'id': 'caiusurshilaku', 'kind': 'road', 'legs': 1},
        {'id': 'urshilaku', 'kind': 'talk', 'speaker': 'caius cosades', 'map': MAPS['caius'], 'approach': True,
         'steps': (('link:orders', 'orders'), ('choice:1', 'orders'), ('choice:1', 'orders'), ('choice:1', 'orders')),
         'effects': ((r'^Event: Item added \(id: gold_001, count 200\b', '200 gold: player->additem gold_001 200'),
                     (r'^Event: Item added \(id: bk_a1_1_packagedecoded, count 1\b',
                      'the decoded package: player->additem bk_A1_1_PackageDecoded 1'),
                     (r'^Event: Faction rank changed \(id: blades, rank 3\b', 'a promotion: PCRaiseRank')),
         'journal': ('A2_1_MeetSulMatuul', 1),
         'master': 'DIAL "Orders", speaker caius cosades, A1_11_ZainsubaniInformant 50 or more: INFO 328115204363039 '
                   '(Choice "Continue" 1), INFO 202712574298283049 (Choice "Continue" 2), INFO 331214954264130237 '
                   '(Choice "Continue" 3), INFO 25246150001870514559 (PCRaiseRank, Journal A2_1_MeetSulMatuul 1, '
                   'player->additem gold_001 200, player->additem bk_A1_1_PackageDecoded 1)'},
        {'id': 'urshilakukept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save urshilaku_orders)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_1_MeetSulMatuul\): stage 1 now, active;', 'A2_1_MeetSulMatuul read back active at 1'),
                   (r'(?i)\(A1_11_ZainsubaniInformant\): stage 50 now, finished;',
                    'A1_11_ZainsubaniInformant read back finished at 50'))},
        _HASPHAT[-1]),
}

FAIL_STATES =('failed', 'timed-out', 'hang', 'cancelled', 'refused')
# an interact run that reached its target and pressed use, without the change wanted (aw_interact.c fail()): the
# approach held, the use did not take
USED = ('failed: nothing happened', 'failed: refused')
KINDS = ('full gameplay', 'waypoint-assisted', 'teleport-assisted')
STEP = re.compile(r'^batch (?P<batch>\S+) step (?P<k>\d+)/(?P<n>\d+) (?P<state>[a-z-]+)(?: in (?P<secs>[0-9.]+) s)?: '
                  r'(?P<rest>.*)$')
TAIL = re.compile(r'^(?P<body>.*?)(?: at (?P<origin>\S+):(?P<line>\d+))?(?P<again>, again)?$')
START = re.compile(r'^dbgscript (?P<name>\S+) started: (?P<steps>\d+) steps from ')
DONE = re.compile(r'^dbgscript (?P<name>\S+) done: (?P<state>[a-z-]+) (?P<rest>.*)$')
REFUSED = re.compile(r'^dbgscript (?P<name>\S+) refused: (?P<why>.*)$')
HANDLER = re.compile(r'^batch (?P<batch>\S+) event (?P<event>[a-z]+): handler (?P<handler>\S+)')
MARK = re.compile(r'^(?:try \d+/\d+: )?echo ladder (?P<stage>[a-z]+):\s*(?P<what>.*)$')
LEG = re.compile(r'\bleg (?P<n>\d+) of (?P<of>\d+)\b')
IX_DONE = re.compile(r'^(?P<verb>goto|interact): done: (?P<outcome>failed: (?:not found|missing reference|not reached|'
                     r'no route|blocked|out of reach|refused|interrupted|nothing happened)|[a-z ]+?): (?P<rest>.*)$')
AD_OPEN = re.compile(r'^Autodialogue: conversation open \((?P<who>.*)\), generation \d+$')
# a step's id as the run prints it: the screen report's id, in lower case, with spaces where the macro wrote '_'
AD_OK = re.compile(r'^Autodialogue step \d+/\d+ (?P<step>.+?): OK: (?:topic "(?P<topic>[^"]*)", INFO entry '
                   r'(?P<entry>-?\d+)|the conversation closed)')
AD_DONE = re.compile(r'^Autodialogue: done: (?P<result>OK|FAILED|STOPPED)\b(?P<rest>.*)$')
AD_RESULTS = r'(?P<kind>TARGET NOT FOUND|HOVER FAILED|WRONG SELECTION|WRONG OUTCOME|NOT OPENED|STOPPED)'
AD_FAIL_STEP = re.compile(r'^Autodialogue: done: FAILED step \d+/\d+ (?P<step>.+?): ' + AD_RESULTS + ': ')
AD_FAIL = re.compile(r'^Autodialogue: done: FAILED: ' + AD_RESULTS + ': ')
AD_REFUSED = re.compile(r'^Autodialogue: REFUSED: (?P<why>.*)$')
JOURNAL = re.compile(r'^Event: Journal (?:updated|index set) \(id: (?P<quest>[^,]+), index (?P<index>-?\d+)')
NOTICE = re.compile(r'^Event: Journal notice \(text: (?P<text>.*), (?P<shown>shown|not shown yet[^)]*)\)$')
# an enemy dbg fightallhostiles takes on (engine/aga/src/aw_fight.c): its name, reference and kind
ENEMY = re.compile(r'^dbg fightallhostiles: enemy \d+: (?P<name>.+?) \(reference (?P<ref>\d+), (?P<kind>[^)]*)\), ')
# a dbg rest a script woke (engine/aga/src/aw_wait.c rest_finish, debug_report): no level-up from it
WOKEN = re.compile(r'^dbg rest: after: .*; woken after \d+ of \d+ hours ')
# Tribunal's dbattackScript placed its assassin during a dbg rest (engine/aga/src/aw_mwhost.c, the sleep scripts' lines)
ASSASSIN = re.compile(r'^sleep scripts: dbAttackScript rolled .*: the assassin comes$')


def step_id(word):
    """An autodialogue step as the run prints it (topic:report_to_caius_cosades -> topic:report to caius cosades)."""
    return word.casefold().replace('_', ' ')


def split_detail(body):
    """A step line's body: its text and the detail in brackets at its end (the executor's form TEXT (DETAIL))."""
    if not body.endswith(')'):
        return body, ''
    depth = 0
    for i in range(len(body) - 1, -1, -1):
        if body[i] == ')':
            depth += 1
        elif body[i] == '(':
            depth -= 1
            if depth == 0:
                if i > 0 and body[i - 1] == ' ':
                    return body[:i - 1], body[i + 1:-1]
                return body, ''
    return body, ''


def ix_parts(rest):
    """A goto or interact done line after its outcome: detail, place, the run's kind, route."""
    detail, place, kind, route = rest, '', '', ''
    i = rest.find('; at ')
    if i >= 0:
        detail, tail = rest[:i], rest[i + 5:]
        j = tail.rfind('; route ')
        if j >= 0:
            tail, route = tail[:j], tail[j + 8:]
        for k in KINDS:
            if tail.endswith('; ' + k):
                tail, kind = tail[:-len(k) - 2], k
                break
        place = tail
    return detail, place, kind, route


class Step:
    def __init__(self, no, m):
        rest = TAIL.match(m.group('rest'))
        self.no = no
        self.batch = m.group('batch')
        self.state = m.group('state')
        self.secs = float(m.group('secs') or 0)
        self.again = bool(rest.group('again'))
        text, self.detail = split_detail(rest.group('body'))
        self.text = re.sub(r'^try \d+/\d+: ', '', text)
        self.handler = '.on-' in self.batch

    def failed(self):
        return self.state in FAIL_STATES and not self.again

    def shown(self):
        return '%s%s' % (self.text, ' (%s)' % self.detail if self.detail else '')


class Stage:
    def __init__(self, sid, what, no):
        self.id, self.what, self.first = sid, what, no
        self.lines = []       # (line number, text) of every line in the stage, step lines included
        self.steps = []       # its main steps
        self.legs = []        # road: [n, marker, lines, steps]

    def secs(self):
        return sum(s.secs for s in self.steps)


def read_run(lines, quest=None):
    """The last run of a known quest macro in LINES: (name, stages in order, the first failure, the handler events,
    the done line, the refusal), or None."""
    start = None
    for no, line in enumerate(lines):
        m = START.match(line)
        if m:
            name = m.group('name')[:-6] if m.group('name').endswith('.awdbg') else m.group('name')
            if (quest and name == quest) or (not quest and name in QUESTS):
                start = (no, name)
        m = REFUSED.match(line)
        if m:
            name = m.group('name')[:-6] if m.group('name').endswith('.awdbg') else m.group('name')
            if (quest and name == quest) or (not quest and name in QUESTS):
                start = (no, name)
    if start is None:
        return None
    first, name = start
    run = {'name': name, 'stages': [], 'failure': None, 'events': [], 'done': None, 'refused': None}
    roads = {s['id'] for s in QUESTS[name]['stages'] if s['kind'] == 'road'} if name in QUESTS else {'road'}
    stage = None
    for no in range(first, len(lines)):
        line = lines[no]
        m = REFUSED.match(line)
        if m and no == first:
            run['refused'] = m.group('why')
            break
        if START.match(line) and no != first:
            break
        m = DONE.match(line)
        if m:
            run['done'] = (m.group('state'), m.group('rest'))
            break
        m = HANDLER.match(line)
        if m:
            run['events'].append((no, m.group('event'), m.group('handler'), stage.id if stage else 'start'))
        s = None
        m = STEP.match(line)
        if m:
            s = Step(no, m)
            mk = MARK.match(s.text) if s.state == 'completed' and not s.handler else None
            if mk:
                if not stage or stage.id != mk.group('stage'):
                    stage = Stage(mk.group('stage'), mk.group('what'), no)
                    run['stages'].append(stage)
                elif not stage.what:
                    stage.what = mk.group('what')
                lg = LEG.search(mk.group('what'))
                if stage.id in roads and lg:
                    stage.legs.append([int(lg.group('n')), mk.group('what'), [], []])
        if stage is None:   # the steps before the first marker (the handlers' "on" lines) belong to the start
            stage = Stage('start', '', no)
            run['stages'].append(stage)
        stage.lines.append((no, line))
        if stage.legs:
            stage.legs[-1][2].append((no, line))
        if s and not s.handler:
            stage.steps.append(s)
            if stage.legs:
                stage.legs[-1][3].append(s)
            if s.failed() and run['failure'] is None:
                run['failure'] = (stage.id, s)
    return run


def texts(stage):
    return [t for _, t in stage.lines]


def ix_lines(lines, verb=None):
    out = []
    for t in lines:
        m = IX_DONE.match(t)
        if m and (verb is None or m.group('verb') == verb):
            out.append((m.group('verb'), m.group('outcome'),) + ix_parts(m.group('rest')) + (t,))
    return out


def completed(stage, prefix):
    return [s for s in stage.steps if s.text.startswith(prefix) and s.state == 'completed']


class Verdict:
    def __init__(self, quest, run):
        self.quest, self.run = quest, run
        self.report = []       # (stage, rung or None, yes/no, evidence)
        self.fail = None       # (rung, stage, detail)
        self.legs = []
        self.infos = []
        self.preps = []        # the debug interventions the run went through (prep stages)
        self.levelups = []     # (stage, level, rests woken first): the level-ups played (levelup stages)
        self.fights = []       # (stage, foes fought, foes): the fights played (fight stages)
        self.intervened = []   # (stage, rung, shortcut, fault): rungs held only by a declared intervention

    def no(self, rung, stage, detail):
        if self.fail is None:
            self.fail = (rung, stage, detail)
        self.report.append((stage, rung, False, detail))

    def yes(self, rung, stage, detail):
        self.report.append((stage, rung, True, detail))

    def by_intervention(self, rung, stage, fallback, detail):
        """A rung whose evidence exists only because a declared intervention stood in for the player (ok None in the
        report): never a yes, and the run's result is INTERVENED, not PASS."""
        self.intervened.append((stage, rung, fallback['shortcut'], fallback['fault']))
        self.report.append((stage, rung, None, '%s; INTERVENTION %s (%s): %s' % (
            detail, fallback['shortcut'], fallback['fault'], fallback['what'])))

    def judge(self):
        if self.run['refused'] is not None:
            self.no(0, 'start', 'the script was refused: %s' % self.run['refused'])
            return self
        stages = {s.id: s for s in self.run['stages']}
        failure = self.run['failure']
        for spec in self.quest['stages']:
            st = stages.get(spec['id'])
            if st is None:     # a stage the run never reached: the stage where it stopped (judged) says why
                if failure is None and self.run['done'] is not None:
                    self.no(None, spec['id'], 'the stage never started (no completed "echo ladder %s:" step)'
                            % spec['id'])
                break
            stopped = failure is not None and failure[0] == spec['id']
            # a stage the run went through, or the last one of a log that ends without its done line: every rung
            # it has must show its evidence; the stage where a step failed: that step decides, after the rungs before
            getattr(self, 'stage_' + spec['kind'])(spec, st, failure[1] if stopped else None)
            if self.fail or stopped:
                break
        if self.fail is None and failure is not None:
            self.no(None, failure[0], 'step failed: %s' % failure[1].shown())
        if self.fail is None and self.run['done'] is None:
            self.no(None, self.run['stages'][-1].id if self.run['stages'] else 'start',
                    'the run did not end (no "dbgscript ... done" line)')
        if self.fail is None and self.run['done'][0] != 'completed':
            self.no(None, self.run['stages'][-1].id if self.run['stages'] else 'start',
                    'dbgscript done: %s %s' % self.run['done'])
        return self

    def interrupted(self, step):
        """The event whose handler stopped STEP, if one did."""
        if not step.detail.startswith('handler '):
            return ''
        events = [(event, handler) for no, event, handler, sid in self.run['events'] if no < step.no]
        if events and 'stop_on_event' not in events[-1][1]:   # an answer the run has, which did not complete
            return ': interrupted by %s, whose handler %s did not complete' % events[-1]
        return ': interrupted by %s, which the run has no answer for' % (events[-1][0] if events else 'an event')

    # ---- the stages ----
    def stage_start(self, spec, st, failed):
        if failed is not None:
            return self.no(0, st.id, 'step failed: %s%s' % (failed.shown(), self.interrupted(failed)))
        missing = [what for rx, what in spec.get('lines', ()) if not any(re.search(rx, t) for t in texts(st))]
        if missing:
            return self.no(0, st.id, 'no line for %s' % ', '.join(missing))
        # the game's state as well as the line: each state check a completed step after the load (a log that ends
        # between the line and them shows the line alone)
        loaded = completed(st, 'waitfor loaded')
        after = [s for s in st.steps if loaded and s.no > loaded[0].no and s.state == 'completed']
        missing = [what for rx, what in spec.get('state', ()) if not any(re.search(rx, s.text) for s in after)]
        if missing:
            return self.no(0, st.id, 'no completed check after the load of %s' % ', '.join(missing))
        got = [t for t in texts(st) if any(re.search(rx, t) for rx, _ in spec.get('lines', ()))]
        self.yes(0, st.id, '; '.join(got[:1] + [s.shown() for s in st.steps if s.text.startswith('assert ')]) +
                 ' (the master: %s)' % spec['master'])

    def stage_road(self, spec, st, failed):
        first = len(self.legs)     # this stage's legs (a run may have more than one road stage)
        for n, what, lines, steps in st.legs:
            dones = ix_lines([t for _, t in lines])
            last = dones[-1] if dones else None
            self.legs.append({'leg': n, 'what': what, 'outcome': last[1] if last else 'no done line',
                              'kind': last[4] if last else '', 'place': last[3] if last else '',
                              'route': last[5] if last else '', 'seconds': round(sum(s.secs for s in steps), 1),
                              'tries': sum(1 for s in steps if s.text.startswith(('dbg goto ', 'dbg interact '))
                                           and s.text.split()[2] not in ('status', 'stop') and s.state != 'skipped'),
                              'fights': sum(1 for s in steps if s.text.startswith('dbg fightallhostiles')
                                            and s.state != 'skipped')})
        if failed is not None:
            leg = st.legs[-1] if st.legs else None
            dones = ix_lines([t for _, t in leg[2]]) if leg else []
            return self.no(2, st.id, '%sstep failed: %s%s; the last done line: %s' % (
                'leg %d of %d: ' % (leg[0], spec['legs']) if leg else '', failed.shown(), self.interrupted(failed),
                dones[-1][6] if dones else 'none'))
        # a leg ends at its target reached, through a load door used, or at a hinged door opened on the way
        mine = self.legs[first:]
        bad = [lg for lg in mine if lg['outcome'] not in ('reached', 'door used', 'door opened')]
        if len(st.legs) != spec['legs'] or bad:
            return self.no(2, st.id, '%d of %d legs%s' % (len(st.legs), spec['legs'], ''.join(
                '; leg %d ended %s' % (lg['leg'], lg['outcome']) for lg in bad)))
        # a played walk (walk_from: the first leg that must be walked, never teleported): every leg from it on
        walk = spec.get('walk_from')
        flown = [lg['leg'] for lg in mine if walk and lg['leg'] >= walk and lg['kind'] == 'teleport-assisted']
        if flown:
            return self.no(2, st.id, 'leg%s %s teleported where the walk is played (legs %d to %d)' % (
                's' if len(flown) > 1 else '', ', '.join(map(str, flown)), walk, spec['legs']))
        # the foes the walk must fight (foes: reference -> id, the place's own creatures from the master): the ones
        # dbg fightallhostiles engaged on the walked legs, by reference
        met = []
        for n, what, lines, steps in st.legs:
            for _, t in lines:
                m = ENEMY.match(t)
                if m and spec.get('foes') and int(m.group('ref')) in spec['foes'] and (not walk or n >= walk) and \
                        (m.group('ref'), m.group('name')) not in met:
                    met.append((m.group('ref'), m.group('name')))
        if spec.get('foes') and not met:
            return self.no(2, st.id, 'none of the place\'s %d foes fought on the walked legs (%s)' % (
                len(spec['foes']), ', '.join('%s %d' % (i, r) for r, i in sorted(spec['foes'].items()))))
        kinds = {}
        for lg in mine:
            kinds[lg['kind']] = kinds.get(lg['kind'], 0) + 1
        self.yes(2, st.id, '%d legs: %s%s' % (len(mine), ', '.join(
            '%d %s' % (v, k) for k, v in sorted(kinds.items())), '; fought on the walk: %s' % ', '.join(
            '%s (reference %s)' % (nm, r) for r, nm in met) if met else ''))

    def stage_talk(self, spec, st, failed):
        """A conversation's stage: rungs 1 to 3 (when the stage walks up to the speaker) and 4 to 8. Where a step
        failed, it decides the rung, after the rungs before it; a stage the run went through shows them all."""
        lines = texts(st)
        rung, why = self.classify(spec, st, failed) if failed is not None else (None, '')
        if spec.get('approach'):
            if rung is None or rung > 1:
                alive = completed(st, 'waitfor alive')
                where = completed(st, 'assert map ' + spec['map'])
                if not alive or not where:
                    return self.no(1, st.id, 'no completed %s' % ' and '.join(
                        w for w, ok in (('waitfor alive "%s"' % spec['speaker'], alive),
                                        ('assert map %s' % spec['map'], where)) if not ok))
                self.yes(1, st.id, '%s; %s' % (alive[-1].shown(), where[-1].shown()))
            done = ix_lines(lines, 'interact')
            if rung is None or rung > 2:
                if not done or done[-1][1].startswith('failed'):
                    return self.no(2, st.id, done[-1][6] if done else 'no interact done line')
                self.yes(2, st.id, done[-1][6])
            if rung is None or rung > 3:
                if done[-1][1] != 'dialogue opened':
                    return self.no(3, st.id, done[-1][6])
            if spec.get('greeting'):
                return self.greeting_rungs(spec, st, rung, why, done[-1][6] if done else '')
        oks =[m for m in (AD_OK.match(t) for t in lines) if m and m.group('topic') is not None]
        opened = [t for t in lines if AD_OPEN.match(t)]
        if rung is None or rung > 3:
            if not opened:
                return self.no(3, st.id, 'no "Autodialogue: conversation open" line')
            self.yes(3, st.id, opened[0])
        steps = [(step_id(sid), topic) for sid, topic in spec['steps']]
        if rung is None or rung > 4:
            topics = [(i, sid) for i, (sid, _) in enumerate(steps) if not sid.startswith('choice:')]
            for i, sid in topics:
                if i >= len(oks) or oks[i].group('step') != sid:
                    return self.no(4, st.id, 'no OK line for %s' % sid)
            self.yes(4, st.id, ', '.join(sid for _, sid in topics))
        if rung is None or rung > 5:
            for i, (sid, topic) in enumerate(steps):
                if i >= len(oks):
                    if rung is None:
                        return self.no(5, st.id, 'no OK line for step %d, %s' % (i + 1, sid))
                    break
                m = oks[i]
                if m.group('step') != sid or m.group('topic').casefold() != topic or int(m.group('entry')) < 0:
                    return self.no(5, st.id, '%s (expected %s, topic "%s")' % (m.group(0), sid, topic))
            picked = ['%s: topic "%s", INFO entry %s' % (m.group('step'), m.group('topic'), m.group('entry'))
                      for m in oks[:len(steps)]]
            self.infos += [{'stage': st.id, 'picked': p} for p in picked]
            self.yes(5, st.id, '; '.join(picked) + ' (entries of the dialogue table; the master: %s)' % spec['master'])
        if rung is None or rung > 6:
            for rx, what in spec['effects']:
                if not any(re.search(rx, t, re.I) for t in lines):
                    return self.no(6, st.id, 'no Event line for %s' % what)
            self.yes(6, st.id, '; '.join(what for _, what in spec['effects']) or
                     'no effect beyond the journal that prints an Event line')
        if self.journal_rungs(spec, st, rung):
            return
        if rung is not None:
            self.no(rung, st.id, why)

    def greeting_rungs(self, spec, st, rung, why, opened):
        """Rungs 3 to 8 of a greeting's stage (spec 'greeting': the journal index is set by the greeting the game picks
        as the window opens, no topic asked): 3 the window the use opened (OPENED, its interact done line); 4 no topic;
        5 the greeting's answer, shown by its journal index set while that window opened (the greeting's result runs
        before the use's done line: between the last use's start line and its "dialogue opened" line); 6 its effects;
        7 and 8 as any talk. Where a step failed, it decides the rung, after the rungs before it."""
        quest, index = spec['journal']
        if rung is None or rung > 3:
            self.yes(3, st.id, '%s (the window the use opened; the game picks the greeting as it opens)' % opened)
        if rung is None or rung > 4:
            self.yes(4, st.id, 'no topic: a greeting is not asked for')
        if rung is None or rung >= 5:
            starts = [no for no, t in st.lines if t.startswith('interact: start: ')]
            opens = [no for no, t in st.lines if t.startswith('interact: done: dialogue opened')
                     and starts and no > starts[-1]]
            hit = []
            for no, t in st.lines:
                m = JOURNAL.match(t)
                if m and opens and starts[-1] < no < opens[0] and m.group('quest').casefold() == quest.casefold() \
                        and int(m.group('index')) == index:
                    hit.append(t)
            if not hit:   # with the failing step's own words when a step failed here (a loop of uses that ran out)
                return self.no(5, st.id, 'no %s index %d set by the greeting (no such journal line between the last '
                                         'use\'s start line and its "dialogue opened" line)%s' % (
                                             quest, index, '; ' + why if rung is not None else ''))
            if rung == 5:
                return self.no(5, st.id, why)
            self.yes(5, st.id, '%s, set as the window opened (the greeting; the master: %s)' % (hit[0], spec['master']))
        if rung is None or rung > 6:
            for rx, what in spec['effects']:
                if not any(re.search(rx, t, re.I) for t in texts(st)):
                    return self.no(6, st.id, 'no Event line for %s' % what)
            self.yes(6, st.id, '; '.join(what for _, what in spec['effects']) or
                     'no effect beyond the journal that prints an Event line')
        if self.journal_rungs(spec, st, rung):
            return
        if rung is not None:
            self.no(rung, st.id, why)

    def journal_rungs(self, spec, st, rung):
        """Rungs 7 and 8 of a stage that sets the journal (a talk or a take): the Event line of its index, then the
        notice that goes with it; up to the rung where a step failed (RUNG, or None). True when one lacks its
        evidence (recorded)."""
        lines = texts(st)
        quest, index = spec['journal']
        jline = None
        for no, t in st.lines:
            m = JOURNAL.match(t)
            if m and m.group('quest').casefold() == quest.casefold() and int(m.group('index')) == index:
                jline = (no, t)
                break
        if rung is None or rung > 7:
            if jline is None:
                seen = [t for t in lines if JOURNAL.match(t)]
                self.no(7, st.id, 'no Event line for %s index %d%s' % (
                    quest, index, '; seen: %s' % seen[-1] if seen else ''))
                return True
            self.yes(7, st.id, jline[1])
        if rung is None or rung > 8:
            # The engine prints the notice FIRST, then the journal line and its entry (engine/aga/src/aw_events.c: the
            # notice as it is put on the screen, then "Journal updated"): the notice of this update is the one right
            # before its journal line (no other journal line between them), or one after it.
            notice = []
            for no, t in reversed([(no, t) for no, t in st.lines if no < jline[0]]):
                if NOTICE.match(t):
                    notice.append(t)
                    break
                if JOURNAL.match(t):
                    break
            notice += [t for no, t in st.lines if no > jline[0] and NOTICE.match(t)]
            if not notice:
                self.no(8, st.id, 'no Journal notice line with: %s' % jline[1])
                return True
            self.yes(8, st.id, notice[0])
        return False

    def stage_take(self, spec, st, failed):
        """An item's stage (an item whose script moves the quest when it is used, taken with the use key): rung 1 its
        place (the stage's map, the reference found), 2 the approach (the interact done line), 6 its script run (the
        item taken, the Event lines of its effects), 7 the journal index and 8 its notice. The conversation's rungs 3
        to 5 have no place in it, and rungs 7 and 8 none in the stage of an item without a script (journal None: the
        quest asks for it, a later conversation takes it). Where a step failed, it decides the rung, after the rungs
        before it. A declared fallback (spec 'fallback') counts only after the use ended as it names ('when') and its
        step completed after that done line: rungs 2 and 6 are then INTERVENED (the use's effects still checked)."""
        lines = texts(st)
        rung, why = self.classify_take(st, failed) if failed is not None else (None, '')
        done = ix_lines(lines, 'interact')
        # the stage's declared intervention, when its use ended as the fallback names and its step completed after it
        fb = spec.get('fallback')
        used, since = None, None
        if fb and done and done[-1][1] == fb['when']:
            since = [no for no, t in st.lines if t == done[-1][6]][-1]
            used = next((s for s in st.steps if re.match(fb['step'], s.text, re.I) and s.state == 'completed'
                         and s.no > since), None)
        if rung is None or rung > 1:
            where = completed(st, 'assert map ' + spec['map'])
            if not where:
                return self.no(1, st.id, 'no completed assert map %s' % spec['map'])
            if done and done[-1][1] in ('failed: not found', 'failed: missing reference'):
                return self.no(1, st.id, done[-1][6])
            self.yes(1, st.id, where[-1].shown())
        if rung is None or rung > 2:
            if used:
                self.by_intervention(2, st.id, fb, '%s; then %s' % (done[-1][6], used.shown()))
            elif not done or (done[-1][1].startswith('failed') and done[-1][1] not in USED):
                return self.no(2, st.id, done[-1][6] if done else 'no interact done line')
            else:
                self.yes(2, st.id, done[-1][6])
        if rung is None or rung > 6:
            if not used and done[-1][1] != 'item taken':
                return self.no(6, st.id, '%s (expected: item taken, %s)' % (done[-1][6], spec['item']))
            for rx, what in spec['effects']:
                if not any(re.search(rx, t, re.I) for t in lines):
                    return self.no(6, st.id, 'no Event line for %s' % what)
            if used:
                # its console answer (aw_mwhost.c console_special), printed before the step's own line
                answer = [t for no, t in st.lines if since < no < used.no and t.startswith('activate: ')]
                self.by_intervention(6, st.id, fb, '%s; %s (the master: %s)' % (
                    answer[0] if answer else 'no activate answer line', '; '.join(what for _, what in spec['effects']),
                    spec['master']))
            else:
                self.yes(6, st.id, '%s; %s (the master: %s)' % (
                    done[-1][1], '; '.join(what for _, what in spec['effects']), spec['master']))
        # an item without a script (the quest asks for it, taking it moves no index): no rungs 7 and 8 in its stage
        if spec.get('journal') and self.journal_rungs(spec, st, rung):
            return
        if rung is not None:
            self.no(rung, st.id, why)

    def classify_take(self, st, failed):
        """The rung of a take stage's failing step, and why."""
        why = 'step failed: %s%s' % (failed.shown(), self.interrupted(failed))
        t = failed.text
        before = [x for no, x in st.lines if no <= failed.no]
        if t.startswith('assert map'):
            return 1, why
        if t.startswith(('assert journal', 'assert item', 'assert health')) and not ix_lines(before, 'interact'):
            return 0, why     # the state the stage begins with
        if t.startswith(('waitfor line "interact: done', 'dbg interact')):
            done = ix_lines(before, 'interact')
            if not done:
                return 2, why + '; no interact done line'
            if done[-1][1] in ('failed: not found', 'failed: missing reference'):
                return 1, why + '; ' + done[-1][6]
            return (2 if done[-1][1].startswith('failed') and done[-1][1] not in USED else 6), why + '; ' + done[-1][6]
        if t.startswith(('waitfor item', 'assert item')):
            return 6, why
        if t.startswith(('waitfor journal', 'assert journal')):
            seen = [x for x in before if JOURNAL.match(x)]
            return 7, why + ('; the last journal line: %s' % seen[-1] if seen else '; no journal line')
        return 2, why     # a fight on the way to the item (dbg fightallhostiles), an event while it waited

    def classify(self, spec, st, failed):
        """The rung of a talk stage's failing step, and why: its own kind and the lines it waited for."""
        why = 'step failed: %s%s' % (failed.shown(), self.interrupted(failed))
        t = failed.text
        before = [x for no, x in st.lines if no <= failed.no]
        if t.startswith(('waitfor alive', 'assert map')):
            return 1, why
        if t.startswith(('assert journal', 'assert item', 'assert health')) and not ix_lines(before, 'interact'):
            return 0, why     # the state the stage begins with
        if t.startswith(('waitfor line "interact: done', 'dbg interact')):
            done = ix_lines(before, 'interact')
            if not done:
                return 2, why + '; no interact done line'
            if done[-1][1] in ('failed: not found', 'failed: missing reference'):
                return 1, why + '; ' + done[-1][6]
            return (2 if done[-1][1].startswith('failed') else 3), why + '; ' + done[-1][6]
        if t.startswith(('waitfor line "Autodialogue: done', 'dbg autodialogue')):
            done = [x for x in before if AD_DONE.match(x) or AD_REFUSED.match(x)]
            last = done[-1] if done else ''
            m = AD_FAIL_STEP.match(last) or AD_FAIL.match(last)
            if AD_REFUSED.match(last) or (m and m.group('kind') == 'NOT OPENED'):
                return 3, why + '; ' + last
            if m and m.group('kind') == 'TARGET NOT FOUND' and m.re is AD_FAIL_STEP \
                    and m.group('step').startswith(('topic:', 'link:')):
                return 4, why + '; ' + last
            return 5, why + '; ' + (last or 'no Autodialogue done line')
        if t.startswith(('waitfor item', 'assert item')):
            return 6, why
        if t.startswith(('waitfor journal', 'assert journal')):
            seen = [x for x in before if JOURNAL.match(x)]
            return 7, why + ('; the last journal line: %s' % seen[-1] if seen else '; no journal line')
        if t.startswith('waitfor screen'):
            return 3, why + '; the window did not close'
        return 5, why

    def stage_kept(self, spec, st, failed):
        if failed is not None:
            return self.no(9, st.id, 'step failed: %s%s' % (failed.shown(), self.interrupted(failed)))
        missing = [what for rx, what in spec['lines'] if not any(re.search(rx, t) for t in texts(st))]
        if missing:
            return self.no(9, st.id, 'no line for %s' % ', '.join(missing))
        checks = [s for s in st.steps if s.text.startswith(('assert ', 'waitfor alive'))]
        self.yes(9, st.id, '; '.join(s.shown() for s in checks))

    def stage_end(self, spec, st, failed):
        if failed is not None:
            self.no(None, st.id, 'step failed: %s' % failed.shown())

    def stage_prep(self, spec, st, failed):
        """A declared debug intervention or a gym segment between the rungs (what the character needs for the next
        one): outside the ladder; named in the verdict, and its failing step fails the run as it stands."""
        if failed is not None:
            return self.no(None, st.id, 'step failed: %s%s' % (failed.shown(), self.interrupted(failed)))
        self.preps.append(st.id)
        self.yes(None, st.id, 'a debug intervention, outside the ladder: %s' % spec['what'])

    def stage_levelup(self, spec, st, failed):
        """A level-up played between the rungs (a full rest by the rest window's own rules, then the level-up box's
        coins and OK placed with the pointer): outside the ladder like a prep stage, but played, never an
        intervention. Its evidence is the box's own line after a rest that opened it; the rests a script woke (no
        level-up) are counted. A failure names the rests and what woke them, and the rest loop's cap when its until ran
        out (quests/main/seg_rest_bed)."""
        if failed is not None:
            return self.no(None, st.id, 'step failed: %s%s%s' % (failed.shown(), self.interrupted(failed),
                                                                 self.rests(st, failed)))
        said = texts(st)
        missing = [what for rx, what in spec['lines'] if not any(re.search(rx, t) for t in said)]
        if missing:
            return self.no(None, st.id, 'no line for %s' % ', '.join(missing))
        woken = sum(1 for t in said if WOKEN.match(t))
        self.levelups.append((st.id, spec['level'], woken))
        box = [t for t in said if t.startswith('Level up: level ')]
        self.yes(None, st.id, 'a level-up played, outside the ladder: %s%s' % (
            box[-1].rstrip('.'), '; %d rest%s woken by a script first' % (woken, '' if woken == 1 else 's') if woken else ''))

    def rests(self, st, failed):
        """The rests of a levelup stage that failed: how many, how many a script woke and by what (an assassin placed
        by dbattackScript, a message box answered by its handler), and the cap when the rest loop's until ran out."""
        said = texts(st)
        rests = [t for t in said if t.startswith('dbg rest: after: ')]
        if not rests:
            return ''
        woken = sum(1 for t in rests if WOKEN.match(t))
        killers = sum(1 for t in said if ASSASSIN.match(t))
        boxes = sum(1 for no, event, handler, sid in self.run['events'] if sid == st.id and event == 'messagebox')
        # the until's end fails naming it (engine/aga/src/aw_exec.c: "UNTIL: not true after N tries: ...")
        cap = re.match(r'^until line "8 of 8 hours passed" tries (\d+): not true after ', failed.detail)
        return '%s; %d rest%s in the bed, %d woken by a script (%d by an assassin, %d with a message box)' % (
            '; the rest loop\'s cap of %s rests reached, none a full night' % cap.group(1) if cap else '',
            len(rests), '' if len(rests) == 1 else 's', woken, killers, boxes)

    def stage_fight(self, spec, st, failed):
        """A fight played between the rungs (a declared stage: the foes a conversation's answer set on the player,
        fought by dbg fightallhostiles): outside the ladder like a levelup stage, played, never an intervention. Its
        evidence: at least one of the foes (spec 'foes', reference -> id, from the master) engaged by the fight, by
        reference, and every foe read dead after it (a completed waitfor dead step each)."""
        if failed is not None:
            return self.no(None, st.id, 'step failed: %s%s' % (failed.shown(), self.interrupted(failed)))
        met = []
        for t in texts(st):
            m = ENEMY.match(t)
            if m and int(m.group('ref')) in spec['foes'] and int(m.group('ref')) not in met:
                met.append(int(m.group('ref')))
        if not met:
            return self.no(None, st.id, 'none of the %d foes fought (%s)' % (len(spec['foes']), ', '.join(
                '%s %d' % (i, r) for r, i in sorted(spec['foes'].items()))))
        alive = [r for r, i in sorted(spec['foes'].items()) if not completed(st, 'waitfor dead "%s"' % i)]
        if alive:
            return self.no(None, st.id, 'not read dead after the fight: %s' % ', '.join(
                '%s %d' % (spec['foes'][r], r) for r in alive))
        self.fights.append((st.id, len(met), len(spec['foes'])))
        self.yes(None, st.id, 'a fight played, outside the ladder: fought %s; all %d read dead (the master: %s)' % (
            ', '.join('%s (reference %d)' % (spec['foes'][r], r) for r in met), len(spec['foes']), spec['master']))

    def stage_arrive(self, spec, st, failed):
        """An arrival's stage (a follower's script moves the quest when the player arrives with it through a door):
        rung 1 the door's place (spec 'from_map' asserted), 2 the approach and the use (the interact done line: door
        used), 6 the follower's script run (the arrival's map asserted after the use, and the journal index set after
        the door's done line: the script runs on the follower's entity, which is in the room only when it came through
        the door with the player), 7 and 8 the journal and its notice, then 3 the window the script's ForceGreeting
        opened (a completed waitfor screen dialogue after the journal line; last, as the game opens it last). Where a
        step failed, it decides the rung, after the rungs before it in that order."""
        lines = texts(st)
        rung, why = self.classify_arrive(spec, st, failed) if failed is not None else (None, '')
        late = rung is None or rung == 3          # the window comes last: rungs 6 to 8 are judged before it
        done = ix_lines(lines, 'interact')
        if rung is None or rung > 1:
            where = completed(st, 'assert map ' + spec['from_map'])
            if not where:
                return self.no(1, st.id, 'no completed assert map %s (the door\'s place)' % spec['from_map'])
            self.yes(1, st.id, where[-1].shown())
        if rung is None or rung > 2:
            if not done or done[-1][1] != 'door used':
                return self.no(2, st.id, done[-1][6] if done else 'no interact done line')
            self.yes(2, st.id, done[-1][6])
        if not late and rung <= 6:
            return self.no(rung, st.id, why)
        quest, index = spec['journal']
        since = max(no for no, t in st.lines if t == done[-1][6])
        there = [s for s in completed(st, 'assert map ' + spec['map']) if s.no > since]
        hit = [(no, t) for no, t in st.lines if no > since and JOURNAL.match(t)
               and JOURNAL.match(t).group('quest').casefold() == quest.casefold()
               and int(JOURNAL.match(t).group('index')) == index]
        if not there or not hit:
            return self.no(6, st.id, 'no %s after the door: %s' % (' and '.join(w for w, ok in (
                ('completed assert map %s' % spec['map'], there),
                ('%s index %d set (the follower\'s script did not run in that room: did %s come through the door?)'
                 % (quest, index, spec['follower']), hit)) if not ok), done[-1][6]))
        self.yes(6, st.id, '%s; %s, set after the door by %s\'s script, run in that room (the master: %s)' % (
            there[-1].shown(), hit[0][1], spec['follower'], spec['master']))
        if self.journal_rungs(spec, st, None):
            return
        if rung == 3:
            return self.no(3, st.id, why)
        window = [s for s in completed(st, 'waitfor screen dialogue') if s.no > hit[0][0]]
        if not window:
            return self.no(3, st.id, 'no completed waitfor screen dialogue after %s' % hit[0][1])
        self.yes(3, st.id, '%s (the window %s\'s ForceGreeting opened; the game picks the greeting)' % (
            window[-1].shown(), spec['follower']))

    def classify_arrive(self, spec, st, failed):
        """The rung of an arrival stage's failing step, and why."""
        why = 'step failed: %s%s' % (failed.shown(), self.interrupted(failed))
        t = failed.text
        before = [x for no, x in st.lines if no <= failed.no]
        if t.startswith('assert map ' + spec['from_map']):
            return 1, why
        if t.startswith(('waitfor line "interact: done', 'dbg interact', 'waitfor loaded', 'assert map',
                         'waitfor map')):
            done = ix_lines(before, 'interact')
            if not done:
                return 2, why + '; no interact done line'
            if done[-1][1] in ('failed: not found', 'failed: missing reference'):
                return 1, why + '; ' + done[-1][6]
            return 2, why + '; ' + done[-1][6]
        if t.startswith(('waitfor journal', 'assert journal')):
            seen = [x for x in before if JOURNAL.match(x)]
            return 6, why + '; the follower\'s script did not set it in that room (did %s come through the door?)%s' \
                % (spec['follower'], '; the last journal line: %s' % seen[-1] if seen else '; no journal line')
        if t.startswith('waitfor screen'):
            return 3, why + '; no window from the follower\'s ForceGreeting'
        return 2, why     # a wait before the door (sleep), an event while it waited

    # ---- the result ----
    def result_line(self):
        if self.fail:
            rung, stage, detail = self.fail
            if rung is None:
                return 'QUEST RESULT FAIL (stage %s, outside the ladder): %s' % (stage, detail)
            return 'QUEST RESULT FAIL rung %d %s (stage %s): %s' % (rung, RUNGS[rung], stage, detail)
        walked = sum(1 for lg in self.legs if lg['kind'] != 'teleport-assisted')
        road = 'the road %d legs, %d without a teleport%s%s%s' % (
            len(self.legs), walked, '; debug interventions: %s' % ', '.join(self.preps) if self.preps else '',
            '; level-ups played: %s' % ', '.join('%s (level %d%s)' % (
                stage, level, ', %d woken first' % woken if woken else '') for stage, level, woken in self.levelups)
            if self.levelups else '',
            '; fights played: %s' % ', '.join('%s (%d of %d foes fought)' % f for f in self.fights)
            if self.fights else '')
        if self.intervened:
            held = {}
            for stage, rung, shortcut, fault in self.intervened:
                held.setdefault((stage, shortcut, fault), []).append(str(rung))
            return 'QUEST RESULT INTERVENED (not a played pass): %s held only by a declared intervention; the other ' \
                   'rungs 0 to 9 held; %s' % ('; '.join('stage %s rung%s %s by %s (%s)' % (
                       stage, 's' if len(rungs) > 1 else '', ' and '.join(rungs), shortcut, fault)
                       for (stage, shortcut, fault), rungs in held.items()), road)
        return 'QUEST RESULT PASS: rungs 0 to 9 held; %s' % road

    def result(self):
        return 'FAIL' if self.fail else 'INTERVENED' if self.intervened else 'PASS'

    def lines(self):
        out = ['QUEST %s: %s' % (self.run['name'], self.quest['title'])]
        for st in self.run['stages']:
            what = '%d legs' % len(st.legs) if st.legs else st.what or 'before the first marker'
            out.append('stage %s: %s (%.1f s of steps)' % (st.id, what, st.secs()))
        for lg in self.legs:
            out.append('  leg %d: %s, %s, %.1f s, %d tr%s%s; at %s; route %s' % (
                lg['leg'], lg['outcome'], lg['kind'] or 'no kind', lg['seconds'], lg['tries'],
                'y' if lg['tries'] == 1 else 'ies', ', %d fight%s' % (lg['fights'], '' if lg['fights'] == 1 else 's')
                if lg['fights'] else '', lg['place'] or 'unknown', lg['route'] or 'unknown'))
        for no, event, handler, sid in self.run['events']:
            out.append('event %s in stage %s: handler %s' % (event, sid, handler))
        for stage, rung, ok, detail in self.report:
            out.append('%s rung %s%s: %s: %s' % (stage, rung if rung is not None else '-',
                                                ' ' + RUNGS[rung] if rung is not None else '', STATE[ok], detail))
        out.append(self.result_line())
        return out

    def as_json(self):
        rung, stage, detail = self.fail if self.fail else (None, None, None)
        return {'quest': self.run['name'], 'result': self.result(), 'rung': rung,
                'rung_name': RUNGS.get(rung) if rung is not None else None, 'stage': stage, 'detail': detail,
                'stages': [{'stage': s.id, 'what': '%d legs' % len(s.legs) if s.legs else s.what,
                            'step_seconds': round(s.secs(), 1)}
                           for s in self.run['stages']],
                'legs': self.legs, 'infos': self.infos,
                'events': [{'event': e, 'handler': h, 'stage': s} for _, e, h, s in self.run['events']],
                'ladder': [{'stage': s, 'rung': r, 'ok': ok is True, 'state': STATE[ok].lower(), 'evidence': d}
                           for s, r, ok, d in self.report],
                'interventions': [{'stage': s, 'rung': r, 'shortcut': sc, 'fault': f}
                                  for s, r, sc, f in self.intervened],
                'levelups': [{'stage': s, 'level': lv, 'woken': w} for s, lv, w in self.levelups],
                'fights': [{'stage': s, 'fought': n, 'foes': of} for s, n, of in self.fights]}


def verdict(lines, quest=None):
    """The verdict of the last quest run in LINES (a list of console lines), or None when there is none."""
    run = read_run(lines, quest)
    if run is None:
        return None
    return Verdict(QUESTS[run['name']], run).judge()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    p.add_argument('log', type=Path, help='the run\'s console log (RUN/logs/console.log)')
    p.add_argument('--quest', choices=sorted(QUESTS), help='the quest macro (default: the last one the log ran)')
    p.add_argument('--json', action='store_true', help='the verdict as JSON')
    a = p.parse_args(argv)
    try:
        lines = a.log.read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError as e:
        print('QUEST RESULT NONE: %s' % e)
        return 2
    v = verdict(lines, a.quest)
    if v is None:
        print('QUEST RESULT NONE: no run of %s in %s' % (a.quest or 'a known quest macro (%s)' % ', '.join(sorted(QUESTS)),
                                                       a.log))
        return 2
    print(json.dumps(v.as_json(), indent=1) if a.json else '\n'.join(v.lines()))
    return {'FAIL': 1, 'INTERVENED': 3}.get(v.result(), 0)


if __name__ == '__main__':
    sys.exit(main())
