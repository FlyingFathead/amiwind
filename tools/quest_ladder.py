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
opened, rung 4 has no topic, and rung 5 is the journal index the greeting set while that window opened. A talk stage
may also be one the speaker opens itself (spec 'approach' 'greeted': its script's ForceGreeting when the player comes
near): rung 2 is the walk to it on foot (never a teleport), rung 3 the window its script opened, by the "Dialogue
opened (by a script's ForceGreeting from ...)" line of dbg events dialogue. A slay stage (a foe whose death's script
moves the quest, fought to its death with the player's keys by dbg npcattack) has the rungs of a place, an approach
(the fight that killed it), a script (its death read and the script's Event lines), a journal index and a notice. A
take stage may also declare a fallback (a declared intervention inside the ladder, such as the puzzle box used by a console
activate when the use key cannot focus it): only after the use ends as the fallback names and its step completed, the
rungs it stands in for (the approach and the use) are INTERVENED, never yes, and a run without a failure ends QUEST
RESULT INTERVENED, never PASS. A travel stage (a ride by a speaker's Travel service: the conversation's Travel row,
then the travel menu's own row, fare, hours and arrival) is outside the ladder like a cast stage, and played, never
an intervention or a teleport: its evidence is the service chosen and not refused, the menu's row, the ride's done
line with its fare paid, and the arrival's map after it; a pass names it ("services used: ..."). An hours stage (time
passed by the rest window's own rules to the hour a quest waits for, such as Holamayan's portal at dawn) is outside
the ladder too, and played: its evidence is every rest the window's own (or every wait, where the window offers only
Wait), the last ending at the hour named, the clock reaching the time after it and read there, and the journal
unmoved; a pass names it ("hours passed by rests: ..." or "by waits"), with a level-up the rests opened, played by the
run's handler, among the level-ups.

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
    'zabamund': "Urshilaku Camp, Zabamund's Yurt",
    'ashkhan': "Urshilaku Camp, Ashkhan's Yurt",
    'wise woman': "Urshilaku Camp, Wise Woman's Yurt",
    'juno': 'Urshilaku, Juno Burial',
    'buckmoth': 'Buckmoth Legion Fort, Interior',
    'druegh': "Gnaar Mok, Druegh-jigger's Rest",
    'carcass': 'Ilunibi, Carcass of the Saint',
    'spine': "Ilunibi, Marowak's Spine",
    'heart': 'Ilunibi, Blackened Heart',
    'rattle': "Ilunibi, Soul's Rattle",
    'telfyr': 'Tower of Tel Fyr, Hall of Fyr',
    'onyx': 'Tower of Tel Fyr, Onyx Hall',
    'corprusarium': 'Corprusarium',
    'bowels': 'Corprusarium Bowels',
    'wisdom': 'Vivec, Hall of Wisdom',
    'miloquarters': "Vivec, Milo's Quarters",
    'processing': 'Ministry of Truth, Hall of Processing',
    'prisonkeep': 'Ministry of Truth, Prison Keep',
    'holding': 'Ministry of Truth, Holding Cells',
    'holamayan': 'Holamayan Monastery',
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
# Huleeya in the Black Shalk Cornerclub (five legs, every one walked, DBG-PATHFIND-73), her three topics,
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
        {'id': 'cornerclub', 'kind': 'road', 'legs': 5, 'walk_from': 1},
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
# The main quest's third dream (Morrowind.esm, the global script Sleepers, SLEEPERS-AWAKE-IN-PLAY-74): from the save
# mehra_milo, the walk to the St. Olms Underworks (a room of Vivec whose rest window offers Rest; the Library of Vivec
# forbids sleep), a rest there that the script wakes with the third dream (A1_Dreams 1 to 10, its box answered), and a
# second rest there with no dream due. The road is walked, every leg (walk_from 1): the Library's door to the Hall of
# Wisdom, its north door to the canal walkway, the St. Olms Waistworks' north door from the waist walkway, its door to
# the Canalworks, the trapdoor to the Underworks, Addhiranirr (the macro's comment says why this way).
QUESTS['quests/main/dream_three_from_mehra_milo'] = {
    'title': 'the main quest\'s third dream from the waypoint save mehra_milo: a rest in a room of Vivec once '
             'A1_10_MehraMilo is at 50 wakes the sleeper with the dream (A1_Dreams 1 to 10), a second rest gives none',
    'stages': (
        QUESTS['quests/main/from_mehra_milo_to_huleeya']['stages'][0],
        {'id': 'underworks', 'kind': 'road', 'legs': 6, 'walk_from': 1},
        {'id': 'dream', 'kind': 'rest', 'before': 1, 'map': MAPS['underworks'],
         'place': 'Vivec, St. Olms Underworks: the cell name starts with Vivec, the town the script tests',
         'journal': ('A1_Dreams', 10),
         'master': 'Sleepers, run while the player sleeps (GetPCSleep): in a cell whose name starts with Vivec, '
                   'A1_10_MehraMilo 50 or more and A1_Dreams below 10: WakeUpPC, a box with one button (Ok), Journal '
                   'A1_Dreams 10'},
        {'id': 'nodream', 'kind': 'rest', 'before': 10, 'map': MAPS['underworks'],
         'place': 'Vivec, St. Olms Underworks, the same room',
         'holds': ('A1_Dreams', 10),
         'master': 'Sleepers with A1_Dreams at 10: the second dream needs A1_6_AddhiranirrInformant 45 and A1_Dreams '
                   'below 5, the fourth A1_11_ZainsubaniInformant 50, the attacks A2_2_6thHouse 50: none is due, no '
                   'WakeUpPC, no box'},
        _HASPHAT[-1]),
}
# Rung 11, the third of the three Vivec informants (A1_6_AddhiranirrInformant): from the save huleeya, Addhiranirr in
# the St. Olms Underworks and her topic Census and Excise agent (12), Duvianus Platorius in the St. Olms Waistworks
# told she left by gondola (15), her greeting's thanks (30), the Sixth House cult (45, the index Caius's report checks
# for exactly), and the journal kept over the waypoint save addhiranirr. Every road is walked door by door
# (DBG-PATHFIND-73): six legs from Jobasha's to her, three up to him, three back down.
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
        {'id': 'underworks', 'kind': 'road', 'legs': 6, 'walk_from': 1},
        {'id': 'addhiranirr', 'kind': 'talk', 'speaker': 'addhiranirr', 'map': MAPS['underworks'], 'approach': True,
         'steps': (('link:census_and_excise_agent', 'census and excise agent'),),
         'effects': (),
         'journal': ('A1_6_AddhiranirrInformant', 12),
         'master': 'DIAL "Greeting 5", speaker addhiranirr, A1_V_VivecInformants 1 or more, TalkedToPC 0: INFO '
                   '2711927743097530568 (no change); DIAL "Census and Excise agent", speaker addhiranirr: INFO '
                   '10835105092190023105 (Journal A1_6_AddhiranirrInformant 12)'},
        {'id': 'duvianus', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'lie', 'kind': 'talk', 'speaker': 'duvianus platorius', 'map': MAPS['olms waistworks'], 'approach': True,
         'steps': (('topic:addhiranirr', 'addhiranirr'), ('choice:1', 'addhiranirr')),
         'effects': (),
         'journal': ('A1_6_AddhiranirrInformant', 15),
         'master': 'DIAL "Addhiranirr", speaker duvianus platorius, A1_6_AddhiranirrInformant 12 or more: INFO '
                   '18068278061564118475 (Choice: 1 the lie, a gondola to the mainland; 2 no; 3 the underworks); '
                   'Choice 1: INFO 92883195733039123 (Journal A1_6_AddhiranirrInformant 15); Choice 3: INFO '
                   '309721447752941233 (Journal 53, the bad path)'},
        {'id': 'back', 'kind': 'road', 'legs': 3, 'walk_from': 1},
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
# Rung 15, Meet Sul-Matuul in the Urshilaku camp (A2_1_MeetSulMatuul 35, 40, 42): from the save urshilaku_orders, the
# road to Zabamund (the teleport fallback, declared), the tribute of 200 gold for his permission (35), the road to
# Sul-Matuul walked through the camp's yurt doors (out of Zabamund's yurt, across the camp's exterior, into the
# Ashkhan's yurt), the Nerevarine prophecies and his initiation rite (40), the way to the burial caverns (42), and the
# journal kept over the waypoint save bonebiter_orders.
QUESTS['quests/main/from_urshilaku_orders_to_bonebiter_orders'] = {
    'title': 'the main quest from the waypoint save urshilaku_orders: Zabamund\'s permission bought with a tribute, '
             'Sul-Matuul\'s initiation rite and the way to the Urshilaku Burial Caverns (A2_1_MeetSulMatuul 35, 40 '
             'and 42)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['caius']), 'the save\'s place, Caius\'s house'),
                   (r'^assert journal A2_1_MeetSulMatuul = 1$', 'the journal A2_1_MeetSulMatuul at 1'),
                   (r'^assert item bk_a1_1_packagedecoded = 1$', 'the decoded package carried'),
                   (r'^assert item gold_001 >= 200$', 'the 200 gold of the tribute carried'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save urshilaku_orders of quests/main/from_zainsubani_to_urshilaku_orders: '
                   'A2_1_MeetSulMatuul 1, bk_A1_1_PackageDecoded carried, level 3'},
        {'id': 'zabamund', 'kind': 'road', 'legs': 1},
        {'id': 'tribute', 'kind': 'talk', 'speaker': 'zabamund', 'map': MAPS['zabamund'], 'approach': True,
         'steps': (('topic:nerevarine_prophecies', 'nerevarine prophecies'), ('choice:4', 'nerevarine prophecies')),
         'effects': ((r'^Event: Item removed \(id: gold_001, count 200\b',
                      'the tribute taken: player->removeitem gold_001 200'),),
         'journal': ('A2_1_MeetSulMatuul', 35),
         'master': 'DIAL "Nerevarine prophecies", speaker zabamund, A2_1_MeetSulMatuul 1 or more: INFO '
                   '7361308292213827751 (Choice 1 a duel, 2 worthy deeds, 3 humble words, 4 the tribute of 200 gold), '
                   'INFO 7144368928378775 (Choice 4, Gold_001 200 or more: player->removeitem gold_001 200, Journal '
                   'A2_1_MeetSulMatuul 35, "sul-matuul"->setdisposition 50, setfight 30, stopcombat); with less gold '
                   'INFO 2691598611640011840, no journal change'},
        {'id': 'ashkhan', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'rite', 'kind': 'talk', 'speaker': 'sul-matuul', 'map': MAPS['ashkhan'], 'approach': True,
         'steps': (('link:nerevarine_prophecies', 'nerevarine prophecies'), ('link:initiation_rite', 'initiation rite')),
         'effects': (),
         'journal': ('A2_1_MeetSulMatuul', 40),
         'master': 'Greeting 5, speaker sul-matuul, A2_1_MeetSulMatuul 35 or more, TalkedToPc 0: INFO '
                   '320763559347430317 (names the Nerevarine prophecies); DIAL "Nerevarine prophecies", 30 or more: '
                   'INFO 26046267772728426298 (names the initiation rite, no journal change); DIAL "initiation rite", '
                   '30 or more: INFO 798277064645198 (Journal A2_1_MeetSulMatuul 40)'},
        {'id': 'caverns', 'kind': 'talk', 'speaker': 'sul-matuul',
         'steps': (('link:urshilaku_burial_caverns', 'urshilaku burial caverns'),),
         'effects': (),
         'journal': ('A2_1_MeetSulMatuul', 42),
         'master': 'DIAL "Urshilaku burial caverns", speaker sul-matuul: INFO 109157293168932349 (Journal '
                   'A2_1_MeetSulMatuul 42); from 45 INFO 197151752525826986, no journal change'},
        {'id': 'ritekept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save bonebiter_orders)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_1_MeetSulMatuul\): stage 42 now, active;', 'A2_1_MeetSulMatuul read back active at 42'),
                   (r'(?i)\(A1_11_ZainsubaniInformant\): stage 50 now, finished;',
                    'A1_11_ZainsubaniInformant read back finished at 50'))},
        _HASPHAT[-1]),
}
# Rung 16, the Bonebiter Bow (A2_1_MeetSulMatuul at 42; taking the bow sets no index): from the save bonebiter_orders,
# a silver war axe and ten Restore Health potions given (declared: the wraith resists normal weapons), the road into
# Urshilaku, Juno Burial (the teleport fallback, declared), the wraith of Sul-Senipul fought and its body searched for
# the bow, and the state kept over the waypoint save bonebiter.
_WRAITH = {372238: 'wraith_sul_senipul'}
QUESTS['quests/main/from_bonebiter_orders_to_bonebiter'] = {
    'title': 'the main quest from the waypoint save bonebiter_orders: the wraith of Sul-Senipul fought in the Urshilaku '
             'burial caverns and the Bonebiter Bow taken from its body (A2_1_MeetSulMatuul at 42)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['ashkhan']), 'the save\'s place, the Ashkhan\'s yurt'),
                   (r'^assert journal A2_1_MeetSulMatuul = 42$', 'the journal A2_1_MeetSulMatuul at 42'),
                   (r'^assert item bonebiter_bow_unique = 0$', 'the bow not yet carried'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save bonebiter_orders of quests/main/from_urshilaku_orders_to_bonebiter_orders: '
                   'A2_1_MeetSulMatuul 42, level 3'},
        {'id': 'bowkit', 'kind': 'prep',
         'what': 'a silver war axe and ten Restore Health potions given (give-items), the axe equipped (console-equip): '
                 'the wraith resists normal weapons (its spell immune to normal weapons) and the iron battle axe '
                 'carried is one; buying both is the played path once a barter has a console word'},
        {'id': 'juno', 'kind': 'road', 'legs': 1},
        {'id': 'wraith', 'kind': 'fight', 'foes': _WRAITH,
         'lines': ((r'^dbg npcloot: OK: .*\(reference 372238\) looted ', 'its body searched (dbg npcloot)'),
                   (r'^Event: Item added \(id: bonebiter_bow_unique, count 1\b', 'the Bonebiter Bow taken')),
         'what': 'the wraith of Sul-Senipul, which carries the bow and attacks on sight',
         'master': 'CREA wraith_sul_senipul (level 10, 200 health, Fight 90; its inventory: bonebiter_bow_unique 1), '
                   'placed in Urshilaku, Juno Burial, reference 372238; WEAP bonebiter_bow_unique is placed nowhere '
                   'else'},
        {'id': 'bowkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save bonebiter)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_1_MeetSulMatuul\): stage 42 now, active;', 'A2_1_MeetSulMatuul read back active at 42'))},
        _HASPHAT[-1]),
}


def _nibani(sid, steps, index, master):
    """A talk stage of Nibani Maesa's (no approach: the conversation goes on) setting A2_1_MeetSulMatuul INDEX."""
    return {'id': sid, 'kind': 'talk', 'speaker': 'nibani maesa', 'steps': steps, 'effects': (),
            'journal': ('A2_1_MeetSulMatuul', index), 'master': master}


# Rung 17, the end of Meet Sul-Matuul (A2_1_MeetSulMatuul 45 to 60): from the save bonebiter, the road to Sul-Matuul
# (the teleport fallback, declared), the bow shown under initiation rite (45, Clanfriend of the Ashlanders), the road
# to Nibani Maesa walked through the camp's yurt doors (out of the Ashkhan's yurt, across the camp's exterior, into the
# Wise Woman's yurt), her prophecies' parts asked one by one (51 to 56) before her test
# (60, her copies of the Stranger and the Seven Visions), and the journal kept over the waypoint save nibani_test.
QUESTS['quests/main/from_bonebiter_to_nibani_test'] = {
    'title': 'the main quest from the waypoint save bonebiter: the Bonebiter Bow brought to Sul-Matuul (Clanfriend of '
             'the Ashlanders) and Nibani Maesa\'s prophecies and test (A2_1_MeetSulMatuul 45, 51 to 56 and 60)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['juno']), 'the save\'s place, Juno Burial'),
                   (r'^assert journal A2_1_MeetSulMatuul = 42$', 'the journal A2_1_MeetSulMatuul at 42'),
                   (r'^assert item bonebiter_bow_unique = 1$', 'the Bonebiter Bow carried'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save bonebiter of quests/main/from_bonebiter_orders_to_bonebiter: A2_1_MeetSulMatuul '
                   '42, bonebiter_bow_unique carried, level 3'},
        {'id': 'ashkhanback', 'kind': 'road', 'legs': 1},
        {'id': 'clanfriend', 'kind': 'talk', 'speaker': 'sul-matuul', 'map': MAPS['ashkhan'], 'approach': True,
         'steps': (('link:initiation_rite', 'initiation rite'),),
         'effects': ((r'^Event: Faction rank changed \(id: ashlanders, rank 0\b',
                      'Clanfriend of the Ashlanders: PCJoinFaction Ashlanders'),),
         'journal': ('A2_1_MeetSulMatuul', 45),
         'master': 'Greeting 5, speaker sul-matuul, A2_1_MeetSulMatuul 40 or more: INFO 2849015945193005033 (names the '
                   'initiation rite); DIAL "initiation rite", 40 or more, bonebiter_bow_unique carried: INFO '
                   '326995002383219361 (Journal A2_1_MeetSulMatuul 45, PCJoinFaction Ashlanders, moddisposition 10); '
                   'without the bow INFO 9722245681613512088, no journal change'},
        {'id': 'wisewoman', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        dict(_nibani('aspect', (('link:nerevarine_prophecies', 'nerevarine prophecies'),
                                ('choice:1', 'nerevarine prophecies'),
                                ('topic:aspect_and_uncertain_parents', 'aspect and uncertain parents')), 51,
                     'Greeting 5, speaker nibani maesa, A2_1_MeetSulMatuul 45 or more, TalkedToPc 0: INFO '
                     '1365821533309003650 (names the Nerevarine prophecies); DIAL "Nerevarine prophecies", 45 or more: '
                     'INFO 308574348295993367 (the prophecies\' parts, Choice "Continue" 1), INFO 75526499859125128 '
                     '(Choice 1: names pass the test); DIAL "aspect and uncertain parents": INFO 1426926134384111555 '
                     '(Journal A2_1_MeetSulMatuul 51)'),
             map=MAPS['wise woman'], approach=True),
        _nibani('moonstar', (('topic:the_moon-and-star', 'the moon-and-star'),), 52,
                'DIAL "the moon-and-star", speaker nibani maesa, 45 or more: INFO 902225787121725962 (Journal 52)'),
        _nibani('sleepers', (('topic:sleepers', 'sleepers'),), 53,
                'DIAL "Sleepers", speaker nibani maesa, 45 or more: INFO 2043527440320024575 (Journal 53); INFO '
                '1800316828321866805 before it once A1_SleepersAwake is at 3, the same index'),
        _nibani('stranger', (('topic:the_stranger', 'the stranger'), ('choice:1', 'the stranger'),
                             ('choice:1', 'the stranger')), 54,
                'DIAL "the Stranger", speaker nibani maesa, 45 or more: INFO 495020993237137091 (Choice "Continue" '
                '1), INFO 28402318451627019758 (Choice 1: the verses, Choice "Continue" 2), INFO 1297126814324225932 '
                '(Choice 2: Journal 54)'),
        _nibani('visions', (('topic:the_seven_visions', 'the seven visions'),) +
                (('choice:1', 'the seven visions'),) * 5, 55,
                'DIAL "the Seven Visions", speaker nibani maesa, 45 or more: INFO 325139792593719098 (Choice '
                '"Continue" 1), INFO 9673301729418425, 11593132302554313065, 15906308612994716580 and '
                '1582122572274135496 (Choice 1 to 4: the trials\' verses, Continue 2 to 5), INFO 2296923122880928794 '
                '(Choice 5: Journal 55)'),
        _nibani('lost', (('topic:lost_prophecies', 'lost prophecies'),), 56,
                'DIAL "lost prophecies", speaker nibani maesa, 45 or more: INFO 2619330914230387314 (Journal 56); '
                'the entries before it need A2_6_Incarnate 1 or A2_4_MiloGone 50'),
        dict(_nibani('test', (('topic:pass_the_test', 'pass the test'),), 60,
                     'DIAL "pass the test", speaker nibani maesa, 45 or more: INFO 309174525291904929 (Journal 60, '
                     'Player->AddItem "bk_A2_1_SevenVisions" 1, Player->AddItem "bk_A2_1_TheStranger" 1, '
                     'moddisposition 10)'),
             effects=((r'^Event: Item added \(id: bk_a2_1_sevenvisions, count 1\b',
                       'her copy of the Seven Visions: Player->AddItem "bk_A2_1_SevenVisions" 1'),
                      (r'^Event: Item added \(id: bk_a2_1_thestranger, count 1\b',
                       'her copy of the Stranger: Player->AddItem "bk_A2_1_TheStranger" 1'))),
        {'id': 'nibanikept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save nibani_test)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_1_MeetSulMatuul\): stage 60 now, finished;',
                    'A2_1_MeetSulMatuul read back finished at 60'))},
        _HASPHAT[-1]),
}


def _caius_orders(sid, steps, index, master, effects=()):
    """A talk stage of Caius Cosades's that opens the conversation again (orders asked by its link in his greeting)
    and sets A2_2_6thHouse INDEX."""
    return {'id': sid, 'kind': 'talk', 'speaker': 'caius cosades', 'map': MAPS['caius'], 'approach': True,
            'steps': steps, 'effects': effects, 'journal': ('A2_2_6thHouse', index), 'master': master}


# Rung 18, the start of the Sixth House Base (A2_2_6thHouse 1, 2, 5 and 7): from the save nibani_test, the road to
# Caius in Balmora (the teleport fallback, declared), his very tough assignment answered willing but cautious (1, 400
# gold), asked again and still cautious (2), asked a third time and ready for anything (5, 400 gold), the Sixth House
# base asked (7), and the journal kept over the waypoint save sixth_house_orders.
QUESTS['quests/main/from_nibani_test_to_sixth_house_orders'] = {
    'title': 'the main quest from the waypoint save nibani_test: Caius Cosades\'s very tough assignment answered '
             'cautiously twice, then the Sixth House base near Gnaar Mok and what Fort Buckmoth reported of it '
             '(A2_2_6thHouse 1, 2, 5 and 7)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['wise woman']), 'the save\'s place, the wise woman\'s yurt'),
                   (r'^assert journal A2_1_MeetSulMatuul = 60$', 'the journal A2_1_MeetSulMatuul at 60'),
                   (r'^assert journal A2_2_6thHouse = 0$', 'A2_2_6thHouse not started'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$',
                    'the character at level 3 (the cautious answers need a level under 6)')),
         'master': 'the waypoint save nibani_test of quests/main/from_bonebiter_to_nibani_test: A2_1_MeetSulMatuul 60, '
                   'bk_A2_1_SevenVisions and bk_A2_1_TheStranger carried, level 3'},
        {'id': 'caiussixth', 'kind': 'road', 'legs': 1},
        _caius_orders('cautious', (('link:orders', 'orders'), ('choice:2', 'orders')), 1,
                      'Greeting 5, speaker caius cosades, A1_1_FindSpymaster 14 or more: INFO 2618730816270503334 '
                      '(names orders); DIAL "Orders", A2_1_MeetSulMatuul 60 or more: INFO 4770290302917730510 (Choice '
                      '1 ready for anything, 2 willing but cautious); Choice 2, PcLevel under 6: INFO '
                      '324762905050632661 (Journal A2_2_6thHouse 1, Player->AddItem Gold_001 400); level 6 or more: '
                      'INFO 2259272482394510942 (Choice "Continue" 3)',
                      effects=((r'^Event: Item added \(id: gold_001, count 400\b',
                                '400 gold: Player->AddItem Gold_001 400'),)),
        _caius_orders('freelance', (('link:orders', 'orders'), ('choice:2', 'orders')), 2,
                      'DIAL "Orders", speaker caius cosades, A2_2_6thHouse at 1: INFO 20963322832865117216 (Choice 4 '
                      'ready, 5 willing but cautious); Choice 5, PcLevel under 6: INFO 148482385536758819 (Journal '
                      'A2_2_6thHouse 2, no gold); level 6 or more: INFO 44223006522931235 (Choice "Continue" 3)'),
        _caius_orders('sixthhouse', (('link:orders', 'orders'), ('choice:1', 'orders'), ('choice:1', 'orders')), 5,
                      'DIAL "Orders", speaker caius cosades, A2_2_6thHouse at 2: INFO 4770290302917730510 again (the '
                      'entry for 1 needs exactly 1); Choice 1: INFO 5309111512283917301 (Choice "Continue" 3); Choice '
                      '3: INFO 1457411711895630236 (Journal A2_2_6thHouse 5, Player->AddItem Gold_001 400, "dagoth '
                      'gares"->enable)',
                      effects=((r'^Event: Item added \(id: gold_001, count 400\b',
                                '400 gold: Player->AddItem Gold_001 400'),)),
        {'id': 'basetold', 'kind': 'talk', 'speaker': 'caius cosades',
         'steps': (('link:sixth_house_base', 'sixth house base'),),
         'effects': (),
         'journal': ('A2_2_6thHouse', 7),
         'master': 'DIAL "Sixth House base", speaker caius cosades, A2_1_MeetSulMatuul 60 or more and A2_2_6thHouse '
                   'under 50: INFO 883622486114287813 (Journal A2_2_6thHouse 7)'},
        {'id': 'sixthkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save sixth_house_orders)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_2_6thHouse\): stage 7 now, active;', 'A2_2_6thHouse read back active at 7'),
                   (r'(?i)\(A2_1_MeetSulMatuul\): stage 60 now, finished;',
                    'A2_1_MeetSulMatuul read back finished at 60'))},
        _HASPHAT[-1]),
}
# Rung 19, Raesa Pullia's report (A2_2_6thHouse 10): from the save sixth_house_orders, the road to Buckmoth Legion Fort
# (the teleport fallback, declared), the Sixth House base asked by the link in her first greeting and its Continue, and
# the journal kept over the waypoint save raesa_report.
QUESTS['quests/main/from_sixth_house_orders_to_raesa_report'] = {
    'title': 'the main quest from the waypoint save sixth_house_orders: Raesa Pullia at Fort Buckmoth on the patrol\'s '
             'one survivor, the cave the locals call Ilunibi near Gnaar Mok and Dagoth Gares (A2_2_6thHouse 10)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['caius']), 'the save\'s place, Caius\'s house'),
                   (r'^assert journal A2_2_6thHouse = 7$', 'the journal A2_2_6thHouse at 7'),
                   (r'^assert item gold_001 >= 800$', 'the 800 gold of the orders carried'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save sixth_house_orders of quests/main/from_nibani_test_to_sixth_house_orders: '
                   'A2_2_6thHouse 7, level 3'},
        {'id': 'buckmoth', 'kind': 'road', 'legs': 1},
        {'id': 'raesa', 'kind': 'talk', 'speaker': 'raesa pullia', 'map': MAPS['buckmoth'], 'approach': True,
         'steps': (('link:sixth_house_base', 'sixth house base'), ('choice:1', 'sixth house base')),
         'effects': (),
         'journal': ('A2_2_6thHouse', 10),
         'master': 'Greeting 5, speaker raesa pullia, A2_2_6thHouse 5 or more, TalkedToPc 0: INFO 175341960303625714 '
                   '(names the Sixth House base); DIAL "Sixth House base", 5 or more: INFO 14693212602900226839 '
                   '(Choice "Continue" 1), INFO 9240151851750911432 (Choice 1: Journal A2_2_6thHouse 10)'},
        {'id': 'raesakept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save raesa_report)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_2_6thHouse\): stage 10 now, active;', 'A2_2_6thHouse read back active at 10'))},
        _HASPHAT[-1]),
}
# Rung 20, the way to Ilunibi (A2_2_6thHouse holds at 10): from the save raesa_report, the road to the scout Balan in
# Gnaar Mok (the teleport fallback, declared), the topic Ilunibi (an answer that only marks Khartag Point on the map:
# index 20 of the quest is set by no entry or script of the three masters), the cave's door on Khartag Point (a
# teleport, declared) and through it, and the journal kept over the waypoint save ilunibi_mouth.
QUESTS['quests/main/from_raesa_report_to_ilunibi_mouth'] = {
    'title': 'the main quest from the waypoint save raesa_report: the scout of Gnaar Mok asked about Ilunibi and the '
             'cave entered on Khartag Point (A2_2_6thHouse holds at 10)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['buckmoth']), 'the save\'s place, Buckmoth Legion Fort'),
                   (r'^assert journal A2_2_6thHouse = 10$', 'the journal A2_2_6thHouse at 10'),
                   (r'^assert item gold_001 >= 800$', 'the 800 gold of the orders carried'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save raesa_report of quests/main/from_sixth_house_orders_to_raesa_report: '
                   'A2_2_6thHouse 10, level 3'},
        {'id': 'gnaarmok', 'kind': 'road', 'legs': 1},
        {'id': 'scout', 'kind': 'talk', 'speaker': 'balan', 'map': MAPS['druegh'], 'approach': True,
         'steps': (('topic:ilunibi', 'ilunibi'),),
         'effects': (),
         'journal': None, 'holds': ('A2_2_6thHouse', 10),
         'master': 'DIAL "Ilunibi" in a Gnaar Mok cell: INFO 224505250272879331 (PcSneak 30 or more, disposition 30), '
                   'INFO 54083088479877367 (disposition 50), INFO 20013219441605812658 (class Scout, disposition '
                   '30); each ShowMap "Khartag Point", no Journal (index 20 has no setter in the three masters)'},
        {'id': 'ilunibi', 'kind': 'road', 'legs': 2},
        {'id': 'mouthkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save ilunibi_mouth)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_2_6thHouse\): stage 10 now, active;', 'A2_2_6thHouse read back active at 10'))},
        _HASPHAT[-1]),
}
# Rung 21, the caves of Ilunibi walked (A2_2_6thHouse holds at 10): from the save ilunibi_mouth, three load doors down
# (Carcass of the Saint to Marowak's Spine, reference 380133; to Blackened Heart, 380366; to Soul's Rattle, 379836),
# each walked over the room's path grid and fought on the way, never a teleport; the journal kept over the waypoint save
# souls_rattle. The foes are the rooms' own actors on the way (Morrowind.esm): the sleepers (dreamer, Sixth House,
# Fight 90) and the levelled points, whose creature keeps the list reference's id (engine/aga/src/aw_actors.c), so
# dbg fightallhostiles names the placed reference. At level 3 the lists give their lowest entries: ash_slave (the ash
# lists), corprus_stalker or ash_slave (the Sixth House lists), scamp (the Daedra lists), ancestor_ghost (the tomb
# lists).
ILUNIBI_FOES = {380121: 'dreamer', 409987: 'in_6th_ash_lev+2', 409988: 'in_6th_ash_lev+2',
                380360: 'dreamer', 380361: 'dreamer', 380362: 'dreamer', 409990: 'in_6th_all_lev+2',
                409991: 'in_dae_all_lev+2', 409992: 'in_6th_all_lev+2', 409993: 'in_tomb_all_lev+2',
                409981: 'in_dae_all_lev+2', 409982: 'in_tomb_all_lev+2', 409983: 'in_6th_all_lev+2',
                409984: 'in_6th_ash_lev+2', 409985: 'in_6th_ash_lev+2'}
QUESTS['quests/main/from_ilunibi_mouth_to_souls_rattle'] = {
    'title': 'the main quest from the waypoint save ilunibi_mouth: the caves of Ilunibi walked down to Soul\'s Rattle, '
             'their sleepers and creatures fought on the way (A2_2_6thHouse holds at 10)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['carcass']), 'the save\'s place, Ilunibi, Carcass of the '
                    'Saint'),
                   (r'^assert journal A2_2_6thHouse = 10$', 'the journal A2_2_6thHouse at 10'),
                   (r'^assert item gold_001 >= 800$', 'the 800 gold of the orders carried'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save ilunibi_mouth of quests/main/from_raesa_report_to_ilunibi_mouth: '
                   'A2_2_6thHouse 10, level 3'},
        {'id': 'caves', 'kind': 'road', 'legs': 3, 'walk_from': 1, 'foes': ILUNIBI_FOES},
        {'id': 'rattlekept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save souls_rattle)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_2_6thHouse\): stage 10 now, active;', 'A2_2_6thHouse read back active at 10'))},
        _HASPHAT[-1]),
}
# Rung 22, Dagoth Gares (A2_2_6thHouse 10 to 50, the quest's end): from the save souls_rattle, the walk on foot to him
# in Soul's Rattle until his script greets the player (CorprusOnPC: ForceGreeting within 1000 units), the room's own
# actors fought on the way; his answers under Dagoth Ur (40), Sixth House (42), Sixth House servants (44), our enemy
# (46), Ilunibi shrine (48) and Lord's friendship with its Continue (49); the player's fight to his death, whose script
# gives corprus, shows its box and sets 50; kept over the waypoint save dagoth_gares.
GARES_REF = 470765
RATTLE_FOES = {380664: 'dreamer', 380665: 'dreamer_05', 409996: 'in_dae_all_lev+2', 409997: 'in_6th_all_lev+2',
               409998: 'in_6th_ash_lev+2', GARES_REF: 'dagoth gares'}


def _gares(sid, steps, index, info):
    """A stage of Dagoth Gares's conversation after the first: the window his greeting opened, one answer (STEPS)
    that sets A2_2_6thHouse INDEX (the master's INFO)."""
    return {'id': sid, 'kind': 'talk', 'speaker': 'dagoth gares', 'steps': steps, 'effects': (),
            'journal': ('A2_2_6thHouse', index),
            'master': '%s, speaker dagoth gares, no other condition: Journal A2_2_6thHouse %d' % (info, index)}


QUESTS['quests/main/from_souls_rattle_to_dagoth_gares'] = {
    'title': 'the main quest from the waypoint save souls_rattle: Dagoth Gares walked to until his script greets the '
             'player, his answers heard and his death fought (A2_2_6thHouse 40 to 50)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['rattle']), 'the save\'s place, Ilunibi, Soul\'s Rattle'),
                   (r'^assert journal A2_2_6thHouse = 10$', 'the journal A2_2_6thHouse at 10'),
                   (r'^assert item gold_001 >= 800$', 'the 800 gold of the orders carried'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save souls_rattle of quests/main/from_ilunibi_mouth_to_souls_rattle: '
                   'A2_2_6thHouse 10, level 3'},
        {'id': 'gares', 'kind': 'talk', 'speaker': 'dagoth gares', 'map': MAPS['rattle'], 'approach': 'greeted',
         'ref': GARES_REF, 'script': 'CorprusOnPC', 'foes': RATTLE_FOES,
         'steps': (('topic:dagoth_ur', 'dagoth ur'),),
         'effects': (),
         'journal': ('A2_2_6thHouse', 40),
         'master': 'CREA dagoth gares (level 14, Fight 90), script CorprusOnPC: if GetDistance Player < 1000, '
                   'ForceGreeting once; Greeting 1, TalkedToPc 0: INFO 7515207672663932667; DIAL "Dagoth Ur": INFO '
                   '14148643117627102 (Journal A2_2_6thHouse 40)'},
        _gares('house', (('topic:sixth_house', 'sixth house'),), 42, 'DIAL "Sixth House": INFO 103431475510462377'),
        _gares('servants', (('topic:sixth_house_servants', 'sixth house servants'),), 44,
               'DIAL "Sixth House servants": INFO 1849614430326495910 (its text links our enemy)'),
        _gares('enemy', (('link:our_enemy', 'our enemy'),), 46, 'DIAL "our enemy": INFO 346031212707530374'),
        _gares('shrine', (('topic:ilunibi_shrine', 'ilunibi shrine'),), 48,
               'DIAL "Ilunibi shrine": INFO 2496610693542231715'),
        _gares('friendship', (('topic:lord\'s_friendship', 'lord\'s friendship'), ('choice:1', 'lord\'s friendship')),
               49, 'DIAL "Lord\'s friendship": INFO 22751258583106521732 (Choice "Continue" 1), INFO '
                   '108707789268526921 under Choice 1'),
        {'id': 'slay', 'kind': 'slay', 'foe': (GARES_REF, 'dagoth gares'), 'map': MAPS['rattle'],
         'effects': ((r'^Event: Spell added \(id: corprus, actor: player\)', 'corprus given: player->AddSpell Corprus'),
                     (r'^Event: Message box \(by script corprusonpc on reference %d; buttons 1: \[Ok\];' % GARES_REF,
                      'his dying words in a box with one button, Ok')),
         'journal': ('A2_2_6thHouse', 50),
         'master': 'CREA dagoth gares, script CorprusOnPC: if OnDeath, player->AddSpell "Corprus", MessageBox with '
                   'the button "Ok", Journal A2_2_6thHouse 50 (the finished flag in Tribunal.esm and Bloodmoon.esm)'},
        {'id': 'garekept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save dagoth_gares)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_2_6thHouse\): stage 50 now, finished;', 'A2_2_6thHouse read back finished at 50'))},
        _HASPHAT[-1]),
}
# Rung 23, the corprus cure orders (A2_3_CorprusCure 1 and 5): from the save dagoth_gares, the road to Caius in Balmora
# (the teleport fallback, declared), his orders with A2_2_6thHouse at 50 (two Continues: the promotion to Traveller,
# the Dwemer artifact, 1000 gold and three Levitation potions, 1), Tel Fyr asked by its link (5), and the journal kept
# over the waypoint save corprus_orders.
QUESTS['quests/main/from_dagoth_gares_to_corprus_orders'] = {
    'title': 'the main quest from the waypoint save dagoth_gares: Caius Cosades\'s report on Dagoth Gares, the promotion '
             'to Traveller and the corprus cure orders, Tel Fyr marked (A2_3_CorprusCure 1 and 5)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['rattle']), 'the save\'s place, Ilunibi, Soul\'s Rattle'),
                   (r'^assert journal A2_2_6thHouse = 50$', 'the journal A2_2_6thHouse at 50'),
                   (r'^assert item gold_001 >= 800$', 'the 800 gold of the orders carried'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save dagoth_gares of quests/main/from_souls_rattle_to_dagoth_gares: A2_2_6thHouse 50, '
                   'corprus given, level 3'},
        {'id': 'caiuscure', 'kind': 'road', 'legs': 1},
        {'id': 'traveler', 'kind': 'talk', 'speaker': 'caius cosades', 'map': MAPS['caius'], 'approach': True,
         'steps': (('link:orders', 'orders'), ('choice:1', 'orders'), ('choice:1', 'orders')),
         'effects': ((r'^Event: Item added \(id: misc_dwrv_artifact50, count 1\b',
                      'the Dwemer artifact: Player->AddItem misc_dwrv_artifact50 1'),
                     (r'^Event: Item added \(id: gold_001, count 1000\b', '1000 gold: Player->AddItem Gold_001 1000'),
                     (r'^Event: Item added \(id: p_levitation_q, count 3\b',
                      'three Levitation potions: Player->AddItem P_Levitation_Q 3'),
                     (r'^Event: Faction rank changed \(id: blades, rank 4\b', 'the promotion to Traveller: PCRaiseRank')),
         'journal': ('A2_3_CorprusCure', 1),
         'master': 'Greeting 5, speaker caius cosades, A1_1_FindSpymaster 14 or more: INFO 2618730816270503334 (names '
                   'orders); DIAL "Orders", A2_2_6thHouse 50 or more: INFO 2620214463062927750 (Choice "Continue" 1), '
                   'INFO 1302330988311795704 (Choice "Continue" 2), INFO 1774027995387524122 (Journal A2_3_CorprusCure '
                   '1, PCRaiseRank, Player->AddItem misc_dwrv_artifact50 1, Gold_001 1000, P_Levitation_Q 3)'},
        {'id': 'telfyr', 'kind': 'talk', 'speaker': 'caius cosades',
         'steps': (('link:tel_fyr', 'tel fyr'),),
         'effects': (),
         'journal': ('A2_3_CorprusCure', 5),
         'master': 'DIAL "Tel Fyr", speaker caius cosades, A2_2_6thHouse 50 or more and A2_3_CorprusCure under 50: INFO '
                   '21305261013183016692 (Journal A2_3_CorprusCure 5, ShowMap "Tel Fyr", ShowMap "Sadrith Mora")'},
        {'id': 'curekept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save corprus_orders)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_2_6thHouse\): stage 50 now, finished;', 'A2_2_6thHouse read back finished at 50'),
                   (r'(?i)\(A2_3_CorprusCure\): stage 5 now, active;', 'A2_3_CorprusCure read back active at 5'))},
        _HASPHAT[-1]),
}
# Rung 24, Divayth Fyr (A2_3_CorprusCure 15, 20 and 25): from the save corprus_orders, the road to the Hall of Fyr at
# Tel Fyr (the teleport fallback, declared), the Dwemer artifact given when his greeting asks about it (15), corprus
# disease asked (20), the Nerevarine prophecies explained and its Continue (25: the potion offered for Yagrum Bagarn's
# boots), and the journal kept over the waypoint save divayth_fyr.
QUESTS['quests/main/from_corprus_orders_to_divayth_fyr'] = {
    'title': 'the main quest from the waypoint save corprus_orders: Divayth Fyr at Tel Fyr given the Dwemer artifact, '
             'his talk of corprus and the Nerevarine, and the cure he offers for Yagrum Bagarn\'s boots '
             '(A2_3_CorprusCure 15, 20 and 25)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['caius']), 'the save\'s place, Caius\'s house'),
                   (r'^assert journal A2_3_CorprusCure = 5$', 'the journal A2_3_CorprusCure at 5'),
                   (r'^assert item misc_dwrv_artifact50 = 1$', 'the Dwemer artifact carried'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save corprus_orders of quests/main/from_dagoth_gares_to_corprus_orders: '
                   'A2_3_CorprusCure 5, misc_dwrv_artifact50 carried, level 3'},
        {'id': 'fyrroad', 'kind': 'road', 'legs': 1},
        {'id': 'gift', 'kind': 'talk', 'speaker': 'divayth fyr', 'map': MAPS['telfyr'], 'approach': True,
         'steps': (('choice:1', 'greeting 1'),),
         'effects': ((r'^Event: Item removed \(id: misc_dwrv_artifact50, count 1\b',
                      'the artifact given: Player->RemoveItem misc_dwrv_artifact50 1'),),
         'journal': ('A2_3_CorprusCure', 15),
         'master': 'Greeting 1, speaker divayth fyr, misc_dwrv_artifact50 carried: INFO 12986238521349227591 (Choice 1 '
                   'offer it as a gift, 2 show it); Choice 1: INFO 159141733123312338 of the same greeting '
                   '(Player->RemoveItem misc_dwrv_artifact50 1, Journal A2_3_CorprusCure 15, SetDisposition 80)'},
        {'id': 'corprus', 'kind': 'talk', 'speaker': 'divayth fyr',
         'steps': (('topic:corprus_disease', 'corprus disease'),),
         'effects': (),
         'journal': ('A2_3_CorprusCure', 20),
         'master': 'DIAL "corprus disease", speaker divayth fyr, disposition 50 or more, A2_2_6thHouse 50 or more: INFO '
                   '23639108742988324234 (Journal A2_3_CorprusCure 20, Choice 1 the prophecies explained, 2 not known)'},
        {'id': 'offer', 'kind': 'talk', 'speaker': 'divayth fyr',
         'steps': (('choice:1', 'corprus disease'), ('choice:1', 'corprus disease')),
         'effects': (),
         'journal': ('A2_3_CorprusCure', 25),
         'master': 'DIAL "corprus disease", speaker divayth fyr: Choice 1, INFO 22065221482166914792 (Choice "Continue" '
                   '3); Choice 3, INFO 2243271898244639 (Journal A2_3_CorprusCure 25)'},
        {'id': 'fyrkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save divayth_fyr)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_2_6thHouse\): stage 50 now, finished;', 'A2_2_6thHouse read back finished at 50'),
                   (r'(?i)\(A2_3_CorprusCure\): stage 25 now, active;', 'A2_3_CorprusCure read back active at 25'))},
        _HASPHAT[-1]),
}
# Rung 25, Yagrum Bagarn's boots (A2_3_CorprusCure 40, A2_3_Corprus_Vistha 1): from the save divayth_fyr, down from
# the Hall of Fyr through the Onyx Hall to the Corprusarium (the first door reached by the teleport fallback from Divayth
# Fyr's upper floor, which the path grid does not join to the floor of the door: levitation's place; the second walked),
# Vistha-Kai's warning (her greeting), the Corprusarium walked down to its Bowels and to Yagrum Bagarn, his boots asked
# for by the link in his greeting, the journal kept over the waypoint save yagrum_boots. No inmate is fought (spared:
# Divayth Fyr's greetings for a dead inmate lower his disposition below what his potion needs).
CORPRUSARIUM_SPARED = {386678: 'corprus_lame_fyr01', 386679: 'corprus_lame_fyr02', 386680: 'corprus_stalker_fyr02',
                       386681: 'corprus_stalker_fyr01', 103177: 'vistha_kai', 234433: 'corprus_lame_fyr03',
                       234436: 'corprus_stalker_fyr03', 386682: 'corprus_lame_fyr04', 234438: 'yagrum bagarn',
                       234439: 'uupse fyr'}
QUESTS['quests/main/from_divayth_fyr_to_yagrum_boots'] = {
    'title': 'the main quest from the waypoint save divayth_fyr: down to the Corprusarium, Vistha-Kai\'s warning, and '
             'Yagrum Bagarn\'s boots in its Bowels, no inmate harmed (A2_3_CorprusCure 40, A2_3_Corprus_Vistha 1)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['telfyr']), 'the save\'s place, the Hall of Fyr'),
                   (r'^assert journal A2_3_CorprusCure = 25$', 'the journal A2_3_CorprusCure at 25'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save divayth_fyr of quests/main/from_corprus_orders_to_divayth_fyr: '
                   'A2_3_CorprusCure 25, level 3'},
        {'id': 'tower', 'kind': 'road', 'legs': 2, 'walk_from': 2, 'spared': CORPRUSARIUM_SPARED},
        {'id': 'vistha', 'kind': 'talk', 'speaker': 'vistha_kai', 'map': MAPS['corprusarium'], 'approach': True,
         'greeting': True, 'steps': (), 'effects': (),
         'journal': ('A2_3_Corprus_Vistha', 1),
         'master': 'Greeting 1, speaker vistha_kai, TalkedToPc 0 and A2_3_CorprusCure 1 or more: INFO '
                   '838272682464818781 (Journal A2_3_Corprus_Vistha 1)'},
        {'id': 'bowels', 'kind': 'road', 'legs': 2, 'walk_from': 1, 'spared': CORPRUSARIUM_SPARED},
        {'id': 'yagrum', 'kind': 'talk', 'speaker': 'yagrum bagarn', 'map': MAPS['bowels'], 'approach': True,
         'steps': (('link:dwemer_boots', 'dwemer boots'),),
         'effects': ((r'^Event: Item added \(id: dwemer_boots of flying, count 1\b',
                      'the boots: Player->AddItem "Dwemer_Boots of Flying" 1'),),
         'journal': ('A2_3_CorprusCure', 40),
         'master': 'Greeting 1, speaker yagrum bagarn (a creature), TalkedToPc 0 and A2_3_CorprusCure 25 or more: INFO '
                   '1173513103130394974 (names the Dwemer boots); DIAL "Dwemer boots", A2_3_CorprusCure 25 or more: '
                   'INFO 11310263561489620560 (Player->AddItem "Dwemer_Boots of Flying" 1, Journal A2_3_CorprusCure '
                   '40)'},
        {'id': 'bootskept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save yagrum_boots)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_3_CorprusCure\): stage 40 now, active;', 'A2_3_CorprusCure read back active at 40'))},
        _HASPHAT[-1]),
}
# Rung 26, the corprus cured (A2_3_CorprusCure 50, the quest's end): from the save yagrum_boots, back up through the
# Corprusarium's three doors, walked, no inmate fought (spared), Divayth Fyr reached on his upper floor by the teleport
# fallback (levitation's place, declared), the boots given and his potion taken there, two Continues, the journal kept
# over the waypoint save corprus_cured where the quest reads finished.
QUESTS['quests/main/from_yagrum_boots_to_corprus_cured'] = {
    'title': 'the main quest from the waypoint save yagrum_boots: back up to Divayth Fyr, the boots given and his potion '
             'taken before his eyes, the corprus cured (A2_3_CorprusCure 50)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['bowels']), 'the save\'s place, the Corprusarium Bowels'),
                   (r'^assert journal A2_3_CorprusCure = 40$', 'the journal A2_3_CorprusCure at 40'),
                   (r'^assert item dwemer_boots of flying = 1$', 'the boots carried'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save yagrum_boots of quests/main/from_divayth_fyr_to_yagrum_boots: '
                   'A2_3_CorprusCure 40, the boots, level 3'},
        {'id': 'climb', 'kind': 'road', 'legs': 3, 'walk_from': 1, 'spared': CORPRUSARIUM_SPARED},
        {'id': 'upstairs', 'kind': 'road', 'legs': 1},
        {'id': 'potion', 'kind': 'talk', 'speaker': 'divayth fyr', 'map': MAPS['telfyr'], 'approach': True,
         'steps': (('topic:potion', 'potion'), ('choice:1', 'potion'), ('choice:1', 'potion'), ('choice:1', 'potion')),
         'effects': ((r'^Event: Item removed \(id: dwemer_boots of flying, count 1\b',
                      'the boots given: Player->RemoveItem "Dwemer_Boots of Flying" 1'),
                     (r'^Event: Spell added \(id: corprus immunity, actor: player\)',
                      'the immunity: player->addspell "corprus immunity"'),
                     (r'^Event: Spell removed \(id: corprus, actor: player\)',
                      'the disease\'s signs gone: player->removespell corprus')),
         'journal': ('A2_3_CorprusCure', 50),
         'master': 'DIAL "potion", speaker divayth fyr, disposition 50 or more, A2_3_CorprusCure 25 or more: INFO '
                   '15308224362369325059 (the boots carried: Player->RemoveItem, Choice 1/2/3); Choice 1: INFO '
                   '15529239743264811941 (Choice "Continue" 4); Choice 4: INFO 636330165231253963 (Choice "Continue" '
                   '5); Choice 5: INFO 15488233542752612417 (Journal A2_3_CorprusCure 50, the three immunities, the '
                   'cures cast, player->removespell corprus)'},
        {'id': 'curedkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save corprus_cured)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_3_CorprusCure\): stage 50 now, finished;', 'A2_3_CorprusCure read back finished at 50'))},
        _HASPHAT[-1]),
}
# Rung 27, Caius Cosades recalled (A2_4_MiloCaiusGone 5, A2_4_MiloGone 1): from the save corprus_cured, the road back to
# Caius in Balmora (the teleport fallback, declared), the promotion to Operative asked by its link in his greeting (his
# gold, clothes and ring), his last orders (Mehra Milo and the lost prophecies, the rank raised), and the journal kept
# over the waypoint save caius_recalled.
QUESTS['quests/main/from_corprus_cured_to_caius_recalled'] = {
    'title': 'the main quest from the waypoint save corprus_cured: Caius Cosades recalled to the Imperial City, the '
             'promotion to Operative with his gold, clothes and ring, and his last orders (A2_4_MiloCaiusGone 5, '
             'A2_4_MiloGone 1)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['telfyr']), 'the save\'s place, the Hall of Fyr'),
                   (r'^assert journal A2_3_CorprusCure = 50$', 'the journal A2_3_CorprusCure at 50'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save corprus_cured of quests/main/from_yagrum_boots_to_corprus_cured: '
                   'A2_3_CorprusCure 50, level 3'},
        {'id': 'caiusback', 'kind': 'road', 'legs': 1},
        {'id': 'operative', 'kind': 'talk', 'speaker': 'caius cosades', 'map': MAPS['caius'], 'approach': True,
         'steps': (('link:promoted_to_operative', 'promoted to operative'),),
         'effects': ((r'^Event: Item added \(id: gold_001, count 750\b', '750 gold: Player->AddItem Gold_001 750'),
                     (r'^Event: Item added \(id: caius_pants, count 1\b', 'his trousers: Player->AddItem Caius_pants 1'),
                     (r'^Event: Item added \(id: caius_shirt, count 1\b', 'his shirt: Player->AddItem caius_shirt 1'),
                     (r'^Event: Item added \(id: caius_ring, count 1\b', 'his ring: Player->AddItem caius_ring 1')),
         'journal': ('A2_4_MiloCaiusGone', 5),
         'master': 'Greeting 5, speaker caius cosades, A2_3_CorprusCure 50 or more: INFO 22194207702261424617 (names '
                   'the promotion to Operative); DIAL "promoted to Operative", A2_3_CorprusCure 50 or more: INFO '
                   '2114127706259639893 (Player->AddItem Gold_001 750, Caius_pants, caius_shirt, caius_ring, Journal '
                   'A2_4_MiloCaiusGone 5)'},
        {'id': 'recalled', 'kind': 'talk', 'speaker': 'caius cosades',
         'steps': (('topic:orders', 'orders'),),
         'effects': ((r'^Event: Faction rank changed \(id: blades, rank 5\b', 'the promotion to Operative: PCRaiseRank'),),
         'journal': ('A2_4_MiloGone', 1),
         'master': 'DIAL "Orders", speaker caius cosades, A2_3_CorprusCure 50 or more: INFO 256041812384511341 (Journal '
                   'A2_4_MiloGone 1, PCRaiseRank, "bk_notetoamaya"->enable, "Mehra Milo"->PositionCell to the Ministry '
                   'of Truth, Holding Cells)'},
        {'id': 'recalledkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save caius_recalled)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_3_CorprusCure\): stage 50 now, finished;', 'A2_3_CorprusCure read back finished at 50'),
                   (r'(?i)\(A2_4_MiloGone\): stage 1 now, active;', 'A2_4_MiloGone read back active at 1'))},
        _HASPHAT[-1]),
}
# Rung 28, Mehra Milo's note and the Ministry's key (A2_4_MiloGone 10 and 15): from the save caius_recalled, the road to
# Vivec's Hall of Wisdom (the teleport fallback, declared), the key to her quarters taken from behind the drape beside
# her door, her quarters by that door (walked, the key opens its lock), her note to Amaya read where it lies (10) and
# taken with the reader's own Take, her two Levitation potions, out of the Hall into the Temple canton (walked), up to
# the Ministry of Truth's top entrance (a potion drunk; the flight the teleport fallback, declared: the Ministry floats
# and no walk reaches it), Alvela Saram's key (15), and the journal kept over the waypoint save ministry_key.
QUESTS['quests/main/from_caius_recalled_to_ministry_key'] = {
    'title': 'the main quest from the waypoint save caius_recalled: Mehra Milo\'s note to Amaya in her quarters in the '
             'Hall of Wisdom (A2_4_MiloGone 10), her Levitation potions, and Alvela Saram\'s key to the Ministry of '
             'Truth (A2_4_MiloGone 15)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['caius']), 'the save\'s place, Caius Cosades\' house'),
                   (r'^assert journal A2_4_MiloGone = 1$', 'the journal A2_4_MiloGone at 1'),
                   (r'^assert item caius_ring = 1$', 'his ring carried'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save caius_recalled of quests/main/from_corprus_cured_to_caius_recalled: '
                   'A2_4_MiloGone 1, A2_4_MiloCaiusGone 5, level 3'},
        {'id': 'wisdomroad', 'kind': 'road', 'legs': 1},
        {'id': 'milokey', 'kind': 'take', 'item': 'key_private quarters', 'map': MAPS['wisdom'],
         'effects': ((r'^Event: Item added \(id: key_private quarters, count 1\b', 'the key carried'),),
         'journal': None,
         'master': 'KEY key_Private Quarters (reference 482632, Vivec, Hall of Wisdom, behind a drape beside the door '
                   'to Milo\'s Quarters), no script, no owner: taken as any item; that door (reference 482765, lock '
                   '20) names it as its key'},
        {'id': 'quarters', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'note', 'kind': 'take', 'item': 'bk_notetoamaya', 'map': MAPS['miloquarters'], 'outcome': 'book opened',
         'effects': ((r'^reader: take: done: "[^"]*" \(bk_notetoamaya, reference 470785\) taken$',
                      'the note taken with the reader\'s Take (dbg reader take)'),
                     (r'^Event: Item added \(id: bk_notetoamaya, count 1\b', 'the note carried')),
         'journal': ('A2_4_MiloGone', 10),
         'master': 'BOOK bk_NoteToAmaya (reference 470785, Vivec, Milo\'s Quarters, on the dresser), no owner, script '
                   'AmayaJournal: OnActivate: Journal A2_4_MiloGone 10, Activate (the note opens in the reader); '
                   'Caius\'s orders enabled it (rung 27)'},
        {'id': 'potions', 'kind': 'take', 'item': 'p_levitation_q', 'map': MAPS['miloquarters'],
         'effects': ((r'^Event: Item added \(id: p_levitation_q, count 1, now 2\)', 'both potions carried'),),
         'journal': None,
         'master': 'ALCH P_Levitation_Q (references 470814 and 470815, Vivec, Milo\'s Quarters, beside the note), no '
                   'owner, no script: taken as any item; the Ministry of Truth is reached by levitation'},
        {'id': 'hallout', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'ascent', 'kind': 'road', 'legs': 1},
        {'id': 'alvela', 'kind': 'talk', 'speaker': 'alvela saram', 'map': 'vivec_city', 'approach': True,
         'steps': (('link:visit_anyone', 'visit anyone'), ('choice:1', 'visit anyone')),
         'effects': ((r'^Event: Item added \(id: key_ministry_ext, count 1\b',
                      'the key to the Ministry\'s entrance: Player->AddItem Key_Ministry_Ext 1'),),
         'journal': ('A2_4_MiloGone', 15),
         'master': 'Greeting 5, speaker alvela saram, A2_4_MiloGone 10 or more: INFO 15415106972730116864 (names the '
                   'visit); DIAL "visit anyone", the player not of the Temple: INFO 143728122798129799 (Choice '
                   '"Continue" 1); Choice 1: INFO 26889233861670824623 (Player->RemoveItem and AddItem Key_Ministry_Ext '
                   '1, Journal A2_4_MiloGone 15); a Temple member: INFO 3009666792526426372 and 2435555341558612371, '
                   'the same key and index'},
        {'id': 'keykept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save ministry_key)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_4_MiloGone\): stage 15 now, active;', 'A2_4_MiloGone read back active at 15'))},
        _HASPHAT[-1]),
}
# Rung 29: the Ministry of Truth's people (Morrowind.esm, the rooms' CELL references), spared on every leg: the guards
# with fight 90 attack on sight (Miara Viake, Trevyn Fedos, Andalin Hardil in the Hall of Processing; Fadren Dalis,
# Ervas Aradil and Favas Nilem in the Prison Keep), and Alvela Saram's warning asks that no Ordinator's blood be shed
MINISTRY_HALL = {383359: 'grand inquisitor', 383360: 'brelo athelvis', 383361: 'andalin hardil', 383362: 'tamira vian',
                 383363: 'ilet tistar', 383364: 'miara viake', 383365: 'trevyn fedos'}
MINISTRY_KEEP = {383597: 'vobend dulfass', 383598: "hyna dorn'ke", 383599: 'daglin selarar', 383600: 'fadren dalis',
                 383601: 'duldrar saren', 383602: 'favas nilem', 383603: 'ervas aradil'}
_UNLOCKED = (r'^Event: Message box notice \(by [^;]*; no buttons, a timed notice; at .*; text: Your spell has unlocked '
             r'its target\.\)$')
QUESTS['quests/main/from_ministry_key_to_milo_freed'] = {
    'title': 'the main quest from the waypoint save ministry_key: into the Ministry of Truth by its upper back door, its '
             'two locks opened by scrolls with its guards passed unseen and never fought, Mehra Milo given a Divine '
             'Intervention scroll for her escape (A2_4_MiloGone 20), and out by another to Ebonheart',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map vivec_city$', 'the save\'s place, the Ministry of Truth\'s top entrance'),
                   (r'^assert journal A2_4_MiloGone = 15$', 'the journal A2_4_MiloGone at 15'),
                   (r'^assert item key_ministry_ext = 1$', 'Alvela Saram\'s key carried'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save ministry_key of quests/main/from_caius_recalled_to_ministry_key: A2_4_MiloGone '
                   '15, Key_Ministry_Ext carried, level 3'},
        {'id': 'kit', 'kind': 'prep',
         'what': 'two Scrolls of Ondusi\'s Unhinging (Touch Open 40 to 60), two Exclusive Invisibility potions and a '
                 'second Scroll of Divine Intervention given (give-items): the Prison Keep\'s door and Mehra Milo\'s '
                 'cell door are locked (10 and 15; the second door\'s key lies in a desk its guard owns), the guards '
                 'with fight 90 attack on sight, and she takes one Divine Intervention scroll for her escape'},
        {'id': 'backdoor', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'hall', 'kind': 'road', 'legs': 1, 'walk_from': 1, 'spared': MINISTRY_HALL},
        {'id': 'hallopen', 'kind': 'cast', 'item': 'sc_ondusisunhinging', 'name': 'Scroll of Ondusi\'s Unhinging',
         'map': MAPS['processing'],
         'lines': ((_UNLOCKED, 'the Prison Keep\'s door unlocked, the game\'s notice (GMST sMagicOpenSuccess)'),),
         'master': 'DOOR door_cavern_doors10 (reference 383366, Ministry of Truth, Hall of Processing, to the Prison '
                   'Keep), lock 10, key key_ministry_sectors (in the Grand Inquisitor\'s desk); BOOK '
                   'sc_ondusisunhinging, Cast Once, Touch Open 40 to 60'},
        {'id': 'keepdoor', 'kind': 'road', 'legs': 1, 'walk_from': 1, 'spared': MINISTRY_HALL},
        {'id': 'keep', 'kind': 'road', 'legs': 1, 'walk_from': 1, 'spared': MINISTRY_KEEP},
        {'id': 'keepopen', 'kind': 'cast', 'item': 'sc_ondusisunhinging', 'name': 'Scroll of Ondusi\'s Unhinging',
         'map': MAPS['prisonkeep'],
         'lines': ((_UNLOCKED, 'Mehra Milo\'s cell door unlocked, the game\'s notice (GMST sMagicOpenSuccess)'),),
         'master': 'DOOR ex_velothicave_door_03 (reference 383610, Ministry of Truth, Prison Keep, to the Holding '
                   'Cells\' first cave), lock 15, key key_ministry_cells (in Ervas Aradil\'s desk, his); BOOK '
                   'sc_ondusisunhinging, Cast Once, Touch Open 40 to 60'},
        {'id': 'cells', 'kind': 'road', 'legs': 1, 'walk_from': 1, 'spared': MINISTRY_KEEP},
        {'id': 'mehra', 'kind': 'talk', 'speaker': 'mehra milo', 'map': MAPS['holding'], 'approach': True,
         'steps': (('link:divine_intervention_scrolls', 'divine intervention scrolls'),
                   ('choice:1', 'divine intervention scrolls')),
         'effects': ((r'^Event: Item removed \(id: sc_divineintervention, count 1\b',
                      'a Divine Intervention scroll given to her: Player->RemoveItem sc_divineintervention 1'),),
         'journal': ('A2_4_MiloGone', 20),
         'master': 'Greeting 5, speaker mehra milo, A2_4_MiloGone 1 or more: INFO 22473318671543024450 (names the '
                   'scrolls); DIAL "Divine Intervention scrolls", a scroll carried: INFO 1345913876324724030 (Choice '
                   '"Continue" 1; without one INFO 15942158561727328187); Choice 1: INFO 133612291843529903 (Journal '
                   'A2_4_MiloGone 20, moddisposition 40, Player->RemoveItem sc_divineintervention 1, ShowMap '
                   'Holamayan, StartScript MoveMehra)'},
        {'id': 'divine', 'kind': 'cast', 'item': 'sc_divineintervention', 'name': 'Scroll of Divine Intervention',
         'map': MAPS['holding'], 'to': 'vivec_city',
         'lines': ((r'^Divine Intervention from .*\(marker 270726, ',
                    'where it leads from the cells, read before the cast (dbg mark spell): Ebonheart\'s marker, '
                    'reference 270726'),),
         'master': 'BOOK sc_divineintervention, Cast Once, Self Divine Intervention; from Ministry of Truth, Holding '
                   'Cells the nearest DivineMarker is Ebonheart\'s (reference 270726, cell 1,-13; '
                   'tools/intervention_markers.py show)'},
        {'id': 'freedkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save milo_freed)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_4_MiloGone\): stage 20 now, active;', 'A2_4_MiloGone read back active at 20'))},
        _HASPHAT[-1]),
}
# Rung 30 (Morrowind.esm): Blatta Hateria on the East Docks of Ebonheart, her words with Mehra Milo's friend who wants to
# go fishing (A2_4_Milo_hola_go 1, which lifts her Service Refusal), her boat to Holamayan by her Travel service (a
# service step: the menu's own row, fare, hours and arrival), Vevrana Aryon's greeting at the island's dock
# (A2_4_MiloGone 22), the way up to the portal (the teleport fallback, declared: no path grid on the island), the rests
# by the rest window's own rules until the hour before dawn and the clock to dawn, when the portal's shield turns open
# (HolamayanCover), and the portal's door used while it stands open.
QUESTS['quests/main/from_milo_freed_to_holamayan'] = {
    'title': 'the main quest from the waypoint save milo_freed: Blatta Hateria asked to go fishing (A2_4_Milo_hola_go '
             '1), her boat to Holamayan by her Travel service, Vevrana Aryon\'s greeting at its dock (A2_4_MiloGone 22), '
             'the rests until dawn at the head of the path, and into Holamayan Monastery as its portal opens',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map vivec_city$', 'the save\'s place, the Imperial cult\'s marker at Ebonheart'),
                   (r'^assert journal A2_4_MiloGone = 20$', 'the journal A2_4_MiloGone at 20'),
                   (r'^assert item key_ministry_ext = 1$', 'the key to the Ministry\'s outer doors carried'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save milo_freed of quests/main/from_ministry_key_to_milo_freed: A2_4_MiloGone 20, '
                   'Mehra Milo gone to Holamayan by her own scroll (StartScript MoveMehra), level 3'},
        {'id': 'docks', 'kind': 'road', 'legs': 1},
        {'id': 'blatta', 'kind': 'talk', 'speaker': 'blatta hateria', 'map': 'vivec_city', 'approach': True,
         'steps': (('link:know_you', 'know you'), ('link:go_fishing', 'go fishing'), ('choice:1', 'go fishing')),
         'effects': (),
         'journal': ('A2_4_Milo_hola_go', 1),
         'master': 'Greeting 5, speaker Blatta Hateria, A2_4_MiloGone 20 or more and never talked to: INFO '
                   '2389420942070422981 (names "know you"); DIAL "know you", A2_4_MiloGone 20 or more: INFO '
                   '1729619450435728325 (names "go fishing"); DIAL "go fishing": INFO 2403323401419630561 (Choice "Yes" 1 '
                   '"Not Yet" 2), then Choice 1 with A2_4_MiloGone 20 or more: INFO 2819428756258831443 (Journal '
                   'A2_4_Milo_hola_go 1); her Service Refusal INFO 12930289901453217560 holds while that index is under 1'},
        {'id': 'boat', 'kind': 'travel', 'speaker': 'blatta hateria',
         'row': 'Azura\'s Coast Region', 'map': 'vf2419', 'hours': 9,
         'master': 'NPC Blatta Hateria (reference 294907, cell 2,-13), AI travel record DODT 160255 -36135 168: the dock '
                   'of Holamayan\'s island, cell 19,-5 of Azura\'s Coast Region; the image\'s travel table: map vf2419, '
                   '38 gold before the barter, 9 hours'},
        {'id': 'vevrana', 'kind': 'talk', 'speaker': 'vevrana aryon', 'map': 'vf2419', 'approach': True,
         'greeting': True, 'steps': (), 'effects': (),
         'journal': ('A2_4_MiloGone', 22),
         'master': 'DIAL "Greeting 5", speaker vevrana aryon, A2_4_MiloGone 20 or more (the entries before it need 25): '
                   'INFO 21850285342544813140 (the stone pathway north from the docks, the portal that opens at dusk and '
                   'dawn only; Journal A2_4_MiloGone 22)'},
        {'id': 'path', 'kind': 'road', 'legs': 1},
        {'id': 'twilight', 'kind': 'hours', 'map': 'vf2420', 'until': '6 a.m.', 'clock': '07:00',
         'holds': ('A2_4_MiloGone', 22),
         'place': 'the head of the path at the portal, cell 19,-4 \'Holamayan\'',
         'master': 'ACTI ex_holamayan_cover_01 (reference 185885, cell 19,-4), script HolamayanCover: out of the menus, '
                   'GameHour over 6 and under 8 or over 18 and under 20 turns it open (PlaySound "Door Stone Open", '
                   'Rotate x 4 a second for 5 seconds), otherwise back; Vevrana Aryon\'s greeting: wait or rest at the '
                   'head of the path'},
        {'id': 'portal', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'holakept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save holamayan)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_4_MiloGone\): stage 22 now, active;', 'A2_4_MiloGone read back active at 22'))},
        _HASPHAT[-1]),
}
# Rung 31 (Morrowind.esm): Gilvas Barelo, the abbot of Holamayan, asked about the lost prophecies from the topic list
# (his greeting names no topic), and its Continue: A2_4_MiloGone 50, then 49 (an entry the journal dates without
# lowering the stage), and the three copies. The quest stays active at 50, where Nibani Maesa reads it.
_COPIES = (('bk_thelostprophecy', 'bk_TheLostProphecy', 'The Lost Prophecy'),
           ('bk_thesevencurses', 'bk_TheSevenCurses', 'The Seven Curses'),
           ("bk_kagrenac'stools", "bk_Kagrenac'sTools", 'Kagrenac\'s Tools'))
QUESTS['quests/main/from_holamayan_to_prophecies'] = {
    'title': 'the main quest from the waypoint save holamayan: Gilvas Barelo, the abbot of Holamayan, asked about the '
             'lost prophecies, and their copies given: The Lost Prophecy, The Seven Curses and Kagrenac\'s Tools '
             '(A2_4_MiloGone 50)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % MAPS['holamayan'], 'the save\'s place, inside Holamayan Monastery by its portal'),
                   (r'^assert journal A2_4_MiloGone = 22$', 'the journal A2_4_MiloGone at 22'),
                   (r'^assert journal A2_4_Milo_hola_go = 1$', 'Blatta Hateria\'s boat taken'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the waypoint save holamayan of quests/main/from_milo_freed_to_holamayan: A2_4_MiloGone 22, inside '
                   'the monastery by its portal'},
        {'id': 'gilvas', 'kind': 'talk', 'speaker': 'gilvas barelo', 'map': MAPS['holamayan'], 'approach': True,
         'steps': (('topic:lost_prophecies', 'lost prophecies'), ('choice:1', 'lost prophecies')),
         'effects': tuple((r'^Event: Item added \(id: %s, count 1\b' % re.escape(low),
                           '%s given: Player->AddItem %s 1' % (name, oid)) for low, oid, name in _COPIES),
         'journal': ('A2_4_MiloGone', 50),
         'master': 'Greeting 5, speaker gilvas barelo, A2_4_MiloGone 20 or more: INFO 604128052237064099 (names no '
                   'topic); DIAL "lost prophecies", A2_4_MiloGone 20 or more: INFO 2503712409524725855 (Choice '
                   '"Continue" 1); Choice 1: INFO 1989213207236428662 (Journal A2_4_MiloGone 50, Journal A2_4_MiloGone '
                   '49, Player->AddItem bk_TheLostProphecy 1, bk_TheSevenCurses 1, bk_Kagrenac\'sTools 1)'},
        {'id': 'prophkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save prophecies)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_4_MiloGone\): stage 50 now, active;', 'A2_4_MiloGone read back active at 50, not '
                                                                     'lowered by the entry 49'))},
        _HASPHAT[-1]),
}
# Rung 32 (Morrowind.esm): out of Holamayan at dusk (the monks' words; the monastery forbids sleep, so the hours pass by
# the rest window's own Wait), down to Vevrana Aryon on the dock (the teleport fallback, declared: no path grid on the
# island), her return to Vivec answered Yes, and her boat to Ebonheart by her Travel service.
QUESTS['quests/main/from_prophecies_to_ebonheart_back'] = {
    'title': 'the main quest from the waypoint save prophecies: waits in Holamayan Monastery until dusk, out by its '
             'door, Vevrana Aryon\'s return to Vivec answered Yes and her boat to Ebonheart by her Travel service, the '
             'copies of the lost prophecies carried (A2_4_MiloGone 50)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % MAPS['holamayan'], 'the save\'s place, in Holamayan Monastery by Gilvas Barelo'),
                   (r'^assert journal A2_4_MiloGone = 50$', 'the journal A2_4_MiloGone at 50'),
                   (r'^assert item bk_thelostprophecy = 1$', 'The Lost Prophecy carried'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the waypoint save prophecies of quests/main/from_holamayan_to_prophecies: A2_4_MiloGone 50, the '
                   'three copies Gilvas Barelo gave carried'},
        {'id': 'dusk', 'kind': 'hours', 'by': 'wait', 'map': MAPS['holamayan'], 'until': '6 p.m.', 'clock': '19:00',
         'holds': ('A2_4_MiloGone', 50),
         'place': 'Holamayan Monastery, whose cell forbids sleep (CELL DATA flags 0x5): the window offers only Wait',
         'master': 'INFO 202972562615025726 (any speaker in Holamayan Monastery): in or out only at dusk and dawn; ACTI '
                   'ex_holamayan_cover_01 (reference 185885, cell 19,-4), script HolamayanCover: GameHour over 18 and '
                   'under 20 turns it open'},
        {'id': 'exit', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'dock', 'kind': 'road', 'legs': 1},
        {'id': 'vevrana', 'kind': 'talk', 'speaker': 'vevrana aryon', 'map': 'vf2419', 'approach': True,
         'steps': (('link:return_to_vivec', 'return to vivec'), ('choice:1', 'return to vivec')),
         'effects': (), 'holds': ('A2_4_MiloGone', 50),
         'master': 'Greeting 5, speaker vevrana aryon, A2_4_MiloGone 25 or more: INFO 59291551081310749 (names "return '
                   'to Vivec"); DIAL "return to Vivec", A2_4_MiloGone 20 or more: INFO 4809240791970322821 (Choice "Yes" '
                   '1 "Not Yet" 2), then Choice 1: INFO 2799136892859529576 (no journal index)'},
        {'id': 'boat', 'kind': 'travel', 'speaker': 'vevrana aryon', 'row': 'Ebonheart', 'map': 'vivec_city',
         'hours': 9,
         'master': 'NPC vevrana aryon (reference 295992, cell 19,-5), AI travel record DODT 20426 -101409 163: Ebonheart, '
                   'cell 2,-13 of the Ascadian Isles Region; the image\'s travel table: map vivec_city, 38 gold before '
                   'the barter, 9 hours'},
        {'id': 'backkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save ebonheart_back)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_4_MiloGone\): stage 50 now, active;', 'A2_4_MiloGone read back active at 50'))},
        _HASPHAT[-1]),
}

# THE CHART (DBG-PLAYTHROUGH-73, SLEEPERS-AWAKE-IN-PLAY-74): every quest of the main quest's chart as a row, so
# that what the ladder covers is measured, never remembered. A row holds the journals the master writes for that
# quest with their indexes (read from Morrowind.esm on v0.0.74-dev7, 3d5e8615b: 104 journals, 366 indexes; Tribunal
# and Bloodmoon repeat them unchanged), its place in the chart's order, and its reference by page title and
# revision only. The rungs that cover a row are the QUESTS entries with a stage that sets one of its journals,
# and the rungs the row names itself (a rung that sets no journal). A check is a part of a row that a journal
# index alone does not show (a dream, a placement, an attack), with its own rungs. Each row and check has a
# status, generated from the macro library and its tries ledger (tools/macro_library.py chart_rows): PASSED
# (every rung passed in play, with its build and run), WRITTEN (a rung in the library without a pass yet) or
# MISSING (no rung). The main quest page docs/macros/quest-main.md shows it.
CHART_REFERENCE = ('Morrowind:Main Quest', 3267836)
CHART_PARTS = (
    ('caius', 'Caius Cosades\' quests, in this order'),
    ('trials', 'The third trial'),
    ('hortators', 'The fourth trial: Hortator of the three Great Houses (the fourth and fifth trials in either order)'),
    ('nerevarines', 'The fifth trial: Nerevarine of the four Ashlander tribes'),
    ('skip', 'A branch: the fourth and fifth trials bypassed'),
    ('endgame', 'The endgame'),
    ('optional', 'Beside the main quest'),
)
CHART = (
    {'id': 'report', 'part': 'caius', 'title': 'Report to Caius Cosades',
     'reference': ('Morrowind:Report to Caius Cosades', 3417020), 'order': '1 of 9',
     'journals': (
         ('A1_1_FindSpymaster', (1, 2, 5, 10, 11, 12, 14, 18, 20, 22)),
     ),
     'rungs': (),
     },
    {'id': 'antabolis', 'part': 'caius', 'title': 'Antabolis Informant',
     'reference': ('Morrowind:Antabolis Informant', 3502907), 'order': '2 of 9',
     'journals': (
         ('A1_2_AntabolisInformant', (1, 5, 7, 10, 15, 20, 25)),
     ),
     'rungs': (),
     },
    {'id': 'gramuzgob', 'part': 'caius', 'title': 'Gra-Muzgob Informant',
     'reference': ('Morrowind:Gra-Muzgob Informant', 3546331), 'order': '3 of 9',
     'journals': (
         ('A1_4_MuzgobInformant', (1, 10, 12, 15, 20, 25, 30, 55)),
     ),
     'rungs': ('quests/main/from_sharn_errand_to_llevule_skull', 'quests/main/tomb_walk_to_llevule_skull',),
     },
    {'id': 'vivecinformants', 'part': 'caius', 'title': 'Vivec Informants',
     'reference': ('Morrowind:Vivec Informants', 3556933), 'order': '4 of 9',
     'journals': (
         ('A1_V_VivecInformants', (1, 50, 55)),
         ('A1_10_MehraMilo', (10, 20, 30, 40, 50)),
         ('A1_7HuleeyaInformant', (1, 2, 15, 18, 20, 50)),
         ('A1_6_AddhiranirrInformant', (5, 10, 12, 15, 30, 45, 53, 56, 60)),
     ),
     'rungs': (),
     },
    {'id': 'zainsubani', 'part': 'caius', 'title': 'Zainsubani Informant',
     'reference': ('Morrowind:Zainsubani Informant', 3387452), 'order': '5 of 9',
     'journals': (
         ('A1_11_ZainsubaniInformant', (1, 10, 20, 31, 32, 33, 34, 35, 50)),
         ('A1_11_ZainsubaniGift', (1,)),
     ),
     'rungs': (),
     },
    {'id': 'sulmatuul', 'part': 'caius', 'title': 'Meet Sul-Matuul',
     'reference': ('Morrowind:Meet Sul-Matuul', 3342652), 'order': '6 of 9',
     'journals': (
         ('A2_1_MeetSulMatuul', (1, 5, 11, 13, 20, 35, 40, 42, 45, 51, 52, 53, 54, 55, 56, 60)),
         ('A2_1_Kurapli_Zallay', (1, 10, 50)),
         ('A2_1_Supplies', (5,)),
         ('A2_1_Supplies2', (5,)),
     ),
     'rungs': ('quests/main/from_bonebiter_orders_to_bonebiter',),
     },
    {'id': 'sixthhouse', 'part': 'caius', 'title': 'Sixth House Base',
     'reference': ('Morrowind:Sixth House Base', 3544915), 'order': '7 of 9',
     'journals': (
         ('A2_2_6thHouse', (1, 2, 5, 7, 10, 20, 40, 42, 44, 46, 48, 49, 50)),
     ),
     'rungs': ('quests/main/from_raesa_report_to_ilunibi_mouth', 'quests/main/from_ilunibi_mouth_to_souls_rattle',
               'quests/main/from_souls_rattle_to_dagoth_gares'),
     },
    {'id': 'corprus', 'part': 'caius', 'title': 'Corprus Cure',
     'reference': ('Morrowind:Corprus Cure', 3557160), 'order': '8 of 9',
     'journals': (
         ('A2_3_CorprusCure', (1, 5, 10, 12, 15, 20, 25, 28, 30, 32, 40, 46, 50)),
         ('A2_3_Corprus_Vistha', (1,)),
         ('A2_3_CorprusKiller', (10, 20, 30)),
         ('A2_3_CorprusSafe', (10, 100)),
     ),
     'rungs': (),
     },
    {'id': 'prophecies', 'part': 'caius', 'title': 'Mehra Milo and the Lost Prophecies',
     'reference': ('Morrowind:Mehra Milo and the Lost Prophecies', 3557136), 'order': '9 of 9',
     'journals': (
         ('A2_4_MiloGone', (1, 10, 15, 20, 22, 25, 30, 40, 42, 44, 46, 48, 49, 50)),
         ('A2_4_Milo_hola_go', (1,)),
         ('A2_4_MiloCaiusGone', (5,)),
         ('A2_4_MiloGone_books', (1,)),
         ('A2_4_MiloPrisonSafe', (100,)),
     ),
     'rungs': ('quests/main/from_prophecies_to_ebonheart_back',),
     },
    {'id': 'incarnate', 'part': 'trials', 'title': 'The Path of the Incarnate',
     'reference': ('Morrowind:The Path of the Incarnate', 3556843),
     'order': 'after Mehra Milo and the Lost Prophecies',
     'journals': (
         ('A2_6_Incarnate', (1, 3, 5, 10, 15, 20, 22, 24, 26, 28, 29, 50, 52, 54, 60, 62, 64, 66, 70, 72, 74, 76, 78, 80)),
         ('A2_6_Ane_Teria', (100,)),
         ('A2_6_Conoon', (100,)),
         ('A2_6_Erur-Dan', (100,)),
         ('A2_6_Hort-Ledd', (100,)),
         ('A2_6_Idrenie', (100,)),
         ('A2_6_Peakstar', (100,)),
     ),
     'rungs': (),
     },
    {'id': 'redoran', 'part': 'hortators', 'title': 'Redoran Hortator',
     'reference': ('Morrowind:Redoran Hortator', 3557161), 'order': 'any order',
     'journals': (
         ('B5_RedoranHort', (50, 60, 70)),
         ('B5_ArobarHort', (5, 10, 20, 50, 60)),
         ('B5_LlethriHort', (5, 10, 20, 50, 60)),
         ('B5_MorvaynHort', (5, 10, 20, 50, 60)),
         ('B5_RamoranHort', (5, 10, 20, 50, 60)),
         ('B5_RedoranBook', (1,)),
         ('B5_SarethiHort', (5, 10, 50)),
         ('B5_VenimHort', (10, 20, 30, 50)),
     ),
     'rungs': (),
     },
    {'id': 'hlaalu', 'part': 'hortators', 'title': 'Hlaalu Hortator',
     'reference': ('Morrowind:Hlaalu Hortator', 3582475), 'order': 'any order',
     'journals': (
         ('B6_HlaaluHort', (50,)),
         ('B6_BeroHort', (5, 50)),
         ('B6_CurioHort', (5, 50, 60, 65)),
         ('B6_DrenHortator', (50,)),
         ('B6_HlaaluBook', (1, 30)),
         ('B6_OmaniHort', (5, 20, 50)),
         ('B6_UlesHort', (5, 20, 50)),
         ('B6_YnglingHort', (5, 10, 20, 50, 70)),
     ),
     'rungs': (),
     },
    {'id': 'telvanni', 'part': 'hortators', 'title': 'Telvanni Hortator',
     'reference': ('Morrowind:Telvanni Hortator', 3411187), 'order': 'any order',
     'journals': (
         ('B7_TelvanniHort', (50, 60, 70)),
         ('B7_AryonHort', (5, 40, 50, 55)),
         ('B7_BaladasHort', (5, 30, 50)),
         ('B7_DrathaHort', (5, 10, 30, 50, 60)),
         ('B7_GothrenHort', (5, 30, 50, 60)),
         ('B7_NelothHort', (5, 30, 50)),
         ('B7_TelvanniBook', (1,)),
         ('B7_TheranaHort', (5, 30, 50)),
     ),
     'rungs': (),
     },
    {'id': 'urshilaku', 'part': 'nerevarines', 'title': 'Urshilaku Nerevarine',
     'reference': ('Morrowind:Urshilaku Nerevarine', 3342878), 'order': 'first of the four tribes',
     'journals': (
         ('B1_UnifyUrshilaku', (1, 5, 10, 15, 20, 25, 50)),
         ('B1_UrshilakuKill', (1,)),
     ),
     'rungs': (),
     },
    {'id': 'ahemmusa', 'part': 'nerevarines', 'title': 'Ahemmusa Nerevarine',
     'reference': ('Morrowind:Ahemmusa Nerevarine', 3540748), 'order': 'after the Urshilaku, any order',
     'journals': (
         ('B2_AhemmusaSafe', (1, 4, 5, 10, 15, 20, 25, 30, 35, 40, 50)),
         ('B2_AhemmusaKill', (1,)),
         ('B2_AhemmusaWalk', (10,)),
         ('B2a_Kausi', (1,)),
         ('B2b_Dutadalk', (1,)),
         ('B2c_Yenammu', (1,)),
     ),
     'rungs': (),
     },
    {'id': 'zainab', 'part': 'nerevarines', 'title': 'Zainab Nerevarine',
     'reference': ('Morrowind:Zainab Nerevarine', 3475222), 'order': 'after the Urshilaku, any order',
     'journals': (
         ('B3_ZainabBride', (1, 3, 4, 5, 20, 22, 25, 30, 35, 40, 45, 47, 50, 55, 60)),
         ('B3_ZainabKill', (1,)),
     ),
     'rungs': (),
     },
    {'id': 'erabenimsun', 'part': 'nerevarines', 'title': 'Erabenimsun Nerevarine',
     'reference': ('Morrowind:Erabenimsun Nerevarine', 3616561), 'order': 'after the Urshilaku, any order',
     'journals': (
         ('B4_KillWarLovers', (1, 5, 10, 35, 40, 41, 42, 43, 50, 55)),
         ('B4_ErabenimsunKill', (1,)),
         ('B4_HeartFire', (1, 5)),
         ('B4_Robe', (1, 5)),
         ('B4_WarAxe', (1, 5)),
         ('B4_WarLoverKill', (1,)),
     ),
     'rungs': (),
     },
    {'id': 'bypass', 'part': 'skip', 'title': 'The fourth and fifth trials bypassed',
     'reference': ('Morrowind:The Path of the Incarnate', 3556843), 'order': 'instead of the fourth and fifth trials',
     'journals': (),
     'condition': "the master's rows: from A2_6_Incarnate 50, with reputation 50 or more and level 20 or more "
                  '(PcReputation, PcLevel; the reference pages say 21 and 20), six greetings, each once: Athyn '
                  'Sarethi B8_BackDoor1, Crassius Curio B8_BackDoor2, Divayth Fyr B8_BackDoor3, Mehra Milo '
                  'B8_BackDoor4, Gilvas Barelo B8_BackDoor5, Nibani Maesa B8_BackDoor6, each setting its journal at 1',
     'rungs': (),
     },
    {'id': 'hortatornerevarine', 'part': 'endgame', 'title': 'Hortator and Nerevarine',
     'reference': ('Morrowind:Hortator and Nerevarine', 3636255),
     'order': 'after the fourth and fifth trials or their bypass',
     'journals': (
         ('B8_MeetVivec', (1, 5, 20, 25, 30, 34, 36, 38, 40, 50, 55)),
         ('B8_All_Hortator', (50,)),
         ('B8_All_Nerevarine', (50,)),
         ('B8_BackDoor1', (1,)),
         ('B8_BackDoor2', (1,)),
         ('B8_BackDoor3', (1,)),
         ('B8_BackDoor4', (1,)),
         ('B8_BackDoor5', (1,)),
         ('B8_BackDoor6', (1,)),
         ('B8_Failed_Nerevarine', (1,)),
         ('B8_Nibani_2_Vivec', (1,)),
     ),
     'rungs': (),
     },
    {'id': 'citadels', 'part': 'endgame', 'title': 'The Citadels of the Sixth House',
     'reference': ('Morrowind:The Citadels of the Sixth House', 3636252), 'order': 'last',
     'journals': (
         ('C3_DestroyDagoth', (5, 10, 20, 50)),
         ('C0_Act_C', (1, 2, 3, 4, 5, 6, 7, 10, 15, 20)),
         ('C0_Act_C_Expo', (1,)),
         ('C2_Sunder', (1,)),
     ),
     'rungs': (),
     },
    {'id': 'sleepers', 'part': 'optional', 'title': 'Sleepers Awake',
     'reference': ('Morrowind:Sleepers Awake', 3624334),
     'order': 'starts beside the informants, once Antabolis Informant is at 10',
     'journals': (
         ('A1_SleepersAwake', (1, 3, 5, 7, 50)),
         ('A1_Dreams', (1, 5, 10, 15)),
         ('A1_SleeperDreamer02', (1, 50)),
         ('A1_Sleepers_Alvura', (1,)),
         ('A1_Sleepers_Assi', (1,)),
         ('A1_Sleepers_Daynasa', (1,)),
         ('A1_Sleepers_Dralas', (1,)),
         ('A1_Sleepers_Drarayne', (1,)),
         ('A1_Sleepers_Dravasa', (1,)),
         ('A1_Sleepers_Endris', (1,)),
         ('A1_Sleepers_Eralane', (1,)),
         ('A1_Sleepers_Llandras', (1,)),
         ('A1_Sleepers_Neldris', (1,)),
         ('A1_Sleepers_Nelmil', (1,)),
         ('A1_Sleepers_Rararyn', (1,)),
         ('A1_Sleepers_Relur', (1,)),
         ('A1_Sleepers_Vireveri', (1,)),
         ('A1_Sleepers_Vivyne', (1,)),
     ),
     'rungs': (),
     'checks': (
         {'id': 'dream1', 'rungs': (), 'what': 'dream 1: a rest in Balmora, Ald-ruhn or Vivec once '
                                               'A1_2_AntabolisInformant is at 10 or more sets A1_Dreams 1 (the '
                                               'Sleepers script, started at A1_2_AntabolisInformant 1)'},
         {'id': 'dream2', 'rungs': (), 'what': 'dream 2: a rest in one of the three towns once '
                                               'A1_6_AddhiranirrInformant is at 45 or more, while A1_Dreams is below '
                                               '5, sets A1_Dreams 5'},
         {'id': 'dream3', 'rungs': ('quests/main/dream_three_from_mehra_milo',),
          'what': 'dream 3: a rest in one of the three towns once A1_10_MehraMilo is at 50 or more, while '
                  'A1_Dreams is below 10, sets A1_Dreams 10'},
         {'id': 'dream4', 'rungs': (), 'what': 'dream 4: a rest in one of the three towns once '
                                               'A1_11_ZainsubaniInformant is at 50 or more, while A1_Dreams is below '
                                               '15, sets A1_Dreams 15'},
         {'id': 'dreamorder', 'rungs': (), 'what': "the ladder's order (Mehra Milo before Addhiranirr): after dream "
                                                   '1, a town rest between A1_10_MehraMilo 50 and '
                                                   'A1_6_AddhiranirrInformant 45 gives dream 3, after which dream 2 '
                                                   'never comes (A1_Dreams is past 5); without that rest, dreams 2 '
                                                   'and 3 come on two rests in a row'},
         {'id': 'restelsewhere', 'rungs': (), 'what': 'a rest outside the three towns gives no dream and no attack'},
         {'id': 'balmorain', 'rungs': (), 'what': 'a rest indoors in Balmora (a room whose cell name starts with '
                                                  'Balmora) counts as Balmora'},
         {'id': 'balmoraout', 'rungs': (), 'what': 'a rest outdoors in Balmora counts as Balmora'},
         {'id': 'aldruhnin', 'rungs': (), 'what': 'a rest indoors in Ald-ruhn counts as Ald-ruhn'},
         {'id': 'aldruhnout', 'rungs': (), 'what': 'a rest outdoors in Ald-ruhn counts as Ald-ruhn'},
         {'id': 'vivecin', 'rungs': ('quests/main/dream_three_from_mehra_milo',),
          'what': 'a rest indoors in Vivec counts as Vivec'},
         {'id': 'vivecout', 'rungs': (), 'what': 'a rest outdoors in Vivec counts as Vivec'},
         {'id': 'talkersbefore', 'rungs': (), 'what': 'the twelve Dreamer_Talker01 to Dreamer_Talker12 absent at '
                                                      'their placements before A2_2_6thHouse 50'},
         {'id': 'talkersafter', 'rungs': (), 'what': 'the twelve present at their placements once A2_2_6thHouse is '
                                                     'at 50 (dreamer_talkerEnable enables each when its cell is '
                                                     'loaded)'},
         {'id': 'greet', 'rungs': (), 'what': 'each of the 14 sleepers that carry sleeperScript greets the player by '
                                              'itself at night (game hour 18 to 6) within 150 units, once per '
                                              'approach (again after 3000 units), from A1_2_AntabolisInformant 10 '
                                              'until C3_DestroyDagoth 50, while its cultist lives and before it has '
                                              'talked to the player: A1_SleepersAwake 1'},
         {'id': 'drarayne', 'rungs': (), 'what': 'Drarayne Girith (Tel Aruhn, reference 176968) carries no script in '
                                                 'the master, so she never greets by herself and her sleeper '
                                                 'greeting (INFO 97182097114567898, which needs the local sleeperOn '
                                                 "at 1) never comes: the original's own data, which the original and "
                                                 'OpenMW read alike (a local condition fails on an actor without a '
                                                 'script); her Sixth House rows (INFO 174945220564429347 once Dagoth '
                                                 'Fovon is dead, 1620433712379331887 after the endgame) need no '
                                                 'local, so her freed line comes'},
         {'id': 'greetday', 'rungs': (), 'what': 'no such greeting by day (game hour 6 to 18)'},
         {'id': 'greetdisposition', 'rungs': (),
          'what': "the sleepers' Fight rising and disposition falling as they speak, by the master's rows: asked "
                  'about Sixth House from A1_2_AntabolisInformant 10 by a player not of their race (SameRace 0), '
                  'Fight 10 up and disposition 10 down each time; from A2_3_CorprusCure 50, their greeting (its '
                  'cultist alive, the local sleeperOn 1) Fight 20 up and disposition 20 down, and n\'wah must die '
                  '(SameRace 0, its cultist alive) Fight 10 up and disposition 10 down; when that ends in an attack '
                  "is the engine's Fight rule"},
         {'id': 'attackin', 'rungs': (), 'what': 'the sleep attack indoors: after A2_2_6thHouse 50 and before '
                                                 'C3_DestroyDagoth 50, a rest in a room of Balmora, Ald-ruhn or '
                                                 "Vivec while that town's cultist lives wakes the player with an ash "
                                                 'zombie beside them: A1_SleepersAwake 3 and the topic attacked '
                                                 'while sleeping'},
         {'id': 'attackout', 'rungs': (), 'what': 'the sleep attack outdoors, as indoors'},
         {'id': 'attackonce', 'rungs': (), 'what': 'one attack until a rest outside the three towns'},
         {'id': 'attackreported', 'rungs': (), 'what': 'Caius Cosades told on attacked while sleeping: '
                                                       'A1_SleepersAwake 5'},
         {'id': 'cultists', 'rungs': (), 'what': 'the four cultists killed (Dagoth Fovon in Balmora, Hanarai '
                                                 'Assutlanipal in Ald-ruhn, Dagoth_Hlevul in Vivec, Dagoth Draven): '
                                                 'each of their sleepers asked about Sixth House then gives '
                                                 'reputation 1 and sets its A1_Sleepers_ journal at 1, 15 in all'},
         {'id': 'gindrala', 'rungs': (), 'what': 'Gindrala Hleran asked about strange man after A2_2_6thHouse 50: '
                                                 'A1_SleeperDreamer02 1 and the key key_gindrala; with '
                                                 'Dreamer_Talker02 dead: A1_SleeperDreamer02 50 and reputation 1'},
         {'id': 'finish', 'rungs': (), 'what': 'after Dagoth Ur (C3_DestroyDagoth 50): no more greetings and no '
                                               "sleep attacks; the sleepers' freed lines; A1_SleepersAwake 50 set "
                                               "by Tribunal's AzuraEnd in the same step as C3_DestroyDagoth 50 "
                                               '(Morrowind.esm alone sets it nowhere); A1_SleepersAwake 7 set by no '
                                               'script and no dialogue row of the three masters, so play never '
                                               'reaches it'},
     ),
     },
    {'id': 'assassins', 'part': 'optional', 'title': 'The Dark Brotherhood in the night (Tribunal)',
     'reference': None, 'order': 'any rest with Tribunal loaded, apart from the main quest',
     'journals': (),
     'master': 'Tribunal.esm', 'other': (('TR_DBAttack', None),),
     'rungs': (),
     'checks': (
         {'id': 'roll', 'rungs': (), 'what': "a rest outside the Census and Excise Office rolls dbattackScript's "
                                             'chance by level (20 below level 4, 40 below 10, 50 below 20, 70 below '
                                             '30, 90 from 30, less 10 for each earlier attack): woken, the assassin '
                                             'placed beside the player (db_assassin1b, db_assassin1, db_assassin2, '
                                             'db_assassin3, db_assassin4 by level; two from level 20 after the first '
                                             'attack)'},
         {'id': 'apart', 'rungs': (), 'what': 'its own roll, a script apart from the Sixth House sleep attack, on '
                                              'the same rests'},
         {'id': 'end', 'rungs': (), 'what': 'no attack once TR_DBAttack is at 50 or more'},
     ),
     },
    {'id': 'wraithguard', 'part': 'optional', 'title': 'Yagrum Bagarn and Wraithguard',
     'reference': ('Morrowind:Yagrum Bagarn and Wraithguard', 3423009),
     'order': 'the alternate ending: Wraithguard without Vivec',
     'journals': (
         ('CX_BackPath', (1, 5, 10, 25, 50, 55, 60, 65)),
     ),
     'rungs': (),
     },
)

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
# dbg events death (aw_events.c on_death): an actor's death, by its record id and placed reference
DIED = re.compile(r'^Event: Death \(id: (?P<id>.+?), reference (?P<ref>\d+)\)')
# the end of the player's own fight with one (engine/aga/src/aw_fight_rules.c AW_FightResultLine): OK or FAILED, who,
# its reference and how it ended (killed, looted, stopped at the limit, ...)
SLAIN = re.compile(r'^dbg npcattack: (?P<ok>OK|FAILED): (?P<name>.*?) \(reference (?P<ref>\d+)\) (?P<end>.+?) after '
                   r'[0-9.]+ s: ')
# a magic item the player used (engine/aga/src/aw_cast.c use_item): its name, Cast Once or When Used, its effects and
# the copies left (a scroll read with aw_magic select and dbg cast now)
CAST_USE = re.compile(r'^Used (?P<name>.+) \((?P<kind>cast once|when used)\): (?P<n>\d+) effects, (?P<left>-?\d+) '
                      r'left\.$')
# a dbg rest a script woke (engine/aga/src/aw_wait.c rest_finish, debug_report): no level-up from it
WOKEN =re.compile(r'^dbg rest: after: .*; woken after \d+ of \d+ hours ')
# Tribunal's dbattackScript placed its assassin during a dbg rest (engine/aga/src/aw_mwhost.c, the sleep scripts' lines)
ASSASSIN = re.compile(r'^sleep scripts: dbAttackScript rolled .*: the assassin comes$')
# PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: what happened on the way, in the game's own lines. Every rest's one end line
# (engine/aga/src/aw_rest.h: "rest: ended: CAUSE[; placed during the rest: ...]; at PLACE", printed for every rest) and
# the lines of dbg events box, dialogue and attack (engine/aga/src/aw_events.h: a message box or a notice, who raised it,
# its text and buttons, the button pressed; a dialogue window, its opener, speaker and greeting, each topic and choice
# taken; a fight started on the player and its cause), each with the place
REST_ENDED = re.compile(r'^rest: ended: (?P<cause>.*?)(?:; at (?P<place>[^;]*))?$')
HAPPENED = re.compile(r'^Event: (?P<what>Message box(?: notice| button)?|Dialogue (?:opened|topic|choice)|Attack) '
                      r'\((?P<body>.*)\)$')
HAPPENED_KIND = {'Message box': 'box', 'Message box notice': 'notice', 'Message box button': 'button',
                 'Dialogue opened': 'dialogue', 'Dialogue topic': 'topic', 'Dialogue choice': 'choice',
                 'Attack': 'attack'}
HAPPENED_AT = re.compile(r'; at ([^;]*?)(?:; text: |\)$)')
WOKEN_BY = re.compile(r'^woken by a WakeUpPC from (?P<who>.+?) after \d+ of \d+ hours?\b')
# a rest's cause in a few words: the start of its end line's cause
REST_CAUSES = (('the wilderness roll ', 'the wilderness roll'),
               ('the window closed by other code ', 'the window closed by other code'),
               ('the level-up box ', 'the level-up box'), ('a full rest ', 'a full rest'), ('a full wait ', 'a full wait'),
               ('no clock ', 'no clock'), ('the game ended or was left ', 'the game left'))
# a dbg rest's report (engine/aga/src/aw_wait.c debug_report): how its hours ended (all of them, woken by a script, cut
# by the wilderness roll, stopped), the frames of the hours and those the scripts saw the player asleep in
REST_AFTER = re.compile(r'^dbg rest: after: .*?; (?P<end>(?P<done>\d+) of (?P<of>\d+) hours passed|woken after [^;]*|'
                        r'interrupted after [^;]*|stopped after [^;]*); now [^;]*; (?P<frames>\d+) frames?, '
                        r'(?P<asleep>\d+) of them asleep \(GetPCSleep 1\)')
# the same report and last line of dbg wait (the window's Wait, where it offers only Wait: a no-sleep cell), or of either
HOURS_AFTER = re.compile(REST_AFTER.pattern.replace('^dbg rest: ', '^dbg (?P<verb>rest|wait): '))
# the scripts' WakeUpPC and placements during a dbg rest's hours (engine/aga/src/aw_mwhost.c sleep_report)
SLEEP_WAKES = re.compile(r'^sleep scripts: WakeUpPC (?P<wakes>\d+), placements (?P<places>\d+) during the hours$')
# dbg rest's last line: it ran, or the rest window's refusal (engine/aga/src/aw_wait.c debug_start, debug_report)
REST_END = re.compile(r'^dbg rest: (?P<result>OK|REFUSED)\b:? ?(?P<why>.*)$')
HOURS_END = re.compile(REST_END.pattern.replace('^dbg rest: ', '^dbg (?P<verb>rest|wait): '))
# the date a dbg rest's after line names (aw_questbook.c AW_DateText, the rest window's form: "18 Last Seed (Day 3) 6
# a.m.")
REST_NOW = re.compile(r'; now (?P<date>[^;]*?\((?:Day|day) \d+\) (?P<hour>\d+) (?P<half>[ap])\.m\.); \d+ frames?, ')
# dbg time (engine/aga/src/aw_wait.c report_time): the clock read
TIME_READ = re.compile(r'^Time (?P<h>\d\d):(?P<m>\d\d), ')
# the level-up box's OK taken (engine/aga/src/aw_levelup.c box_ok)
LEVEL_UP = re.compile(r'^Level up: level (?P<level>\d+), health ')
# a speaker's service chosen by dbg autodialogue guided service:NAME (engine/aga/src/aw_autodial_rules.c): the row's
# name as the window draws it, and the conversation after it (Travel ends it)
SERVICE_OK = re.compile(r'^Autodialogue step \d+/\d+ (?P<step>service:\S+): OK: service "(?P<service>[^"]*)" chosen, '
                        r'the conversation (?P<after>closed|still open), generation \d+$')
# dbg travel (engine/aga/src/aw_scene.c travel_command): the open menu, a row of it, the ride's end, a refusal
TRAVEL_OPEN = re.compile(r'^travel: open: (?P<kind>Travel|Silt Strider): (?P<who>.*), (?P<n>\d+) destinations?, gold '
                         r'(?P<gold>-?\d+), row (?P<row>\d+) selected')
TRAVEL_ROW = re.compile(r'^travel: row (?P<row>\d+): "(?P<label>[^"]*)" \(map (?P<map>[^)]*)\), (?P<price>\d+) gold, '
                        r'(?P<hours>\d+) hours?$')
TRAVEL_DONE = re.compile(r'^travel: ride: done: "(?P<label>[^"]*)" \(map (?P<map>[^)]*)\), (?P<paid>\d+) gold paid, '
                         r'(?P<hours>\d+) hours?: the arrival loads$')
TRAVEL_FAILED = re.compile(r'^travel: \S+: FAILED: ')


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


def happenings(lines):
    """[(index, kind, line, place)] of LINES ([(index, text)]), in order: each rest's end line (kind 'rest') and each
    line of dbg events box, dialogue and attack (kind box, notice, button, dialogue, topic, choice or attack); PLACE the
    place the line names ('' when it names none)."""
    out = []
    for no, t in lines:
        t = t.rstrip()
        m = REST_ENDED.match(t)
        if m:
            out.append((no, 'rest', t, (m.group('place') or '').strip()))
            continue
        m = HAPPENED.match(t)
        if m:
            at = HAPPENED_AT.search(t)
            out.append((no, HAPPENED_KIND[m.group('what')], t, at.group(1).strip() if at else ''))
    return out


def rest_cause(line):
    """The cause of a rest's end LINE in a few words ('a WakeUpPC from global script X', 'the wilderness roll', ...),
    '' for another line."""
    m = REST_ENDED.match(line.rstrip())
    if not m:
        return ''
    cause = m.group('cause')
    w = WOKEN_BY.match(cause)
    if w:
        return 'a WakeUpPC from %s' % w.group('who')
    return next((words for start, words in REST_CAUSES if cause.startswith(start)), cause)


def ix_lines(lines, verb=None):
    out = []
    for t in lines:
        m = IX_DONE.match(t)
        if m and (verb is None or m.group('verb') == verb):
            out.append((m.group('verb'), m.group('outcome'),) + ix_parts(m.group('rest')) + (t,))
    return out


def door_by_scene(last, lines, steps, maps=None):
    """INTERACT-DOOR-WINDOW-LONG-FRAME-74: a use whose watch ended before the door's load started says nothing
    happened while the door took the player through. LAST (an ix_lines row): such a done line; a completed waitfor
    map or assert map after it in STEPS, on another map than the one the use was made in (and one of MAPS when
    given), is the door used, seen by the scene: that step shown, else ''."""
    if not last or last[1] != 'failed: nothing happened':
        return ''
    at = re.match(r'^map (\S+?),', last[3])
    said = max(no for no, t in lines if t == last[6])
    for s in steps:
        if s.state != 'completed' or s.no <= said or not s.text.startswith(('waitfor map ', 'assert map ')):
            continue
        m = s.text.split()[2]
        if at and m != at.group(1) and (maps is None or m in maps):
            return s.shown()
    return ''


def completed(stage, prefix):
    return [s for s in stage.steps if s.text.startswith(prefix) and s.state == 'completed']


class Shown:
    """Evidence that is no step of its own (a judge's reading of other lines), shown as a step is."""
    def __init__(self, text):
        self.text = text

    def shown(self):
        return self.text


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
        self.casts = []        # (stage, item): the magic items the player used (cast stages)
        self.rides = []        # (stage, destination, gold paid): the rides by a speaker's Travel service (travel stages)
        self.hours = []        # (stage, rests or waits, rest or wait, the hour the last ended at, the clock reached)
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
            # a door leg ends by its scene (door_by_scene, INTERACT-DOOR-WINDOW-LONG-FRAME-74)
            scene = door_by_scene(last, lines, steps)
            outcome = 'door used' if scene else last[1] if last else 'no done line'
            self.legs.append({'leg': n, 'what': what, 'outcome': outcome, 'scene': scene,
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
        # the place's actors the road leaves unharmed (spared: reference -> id, from the master; the Corprusarium's
        # inmates, whose death lowers Divayth Fyr's disposition below what his cure needs): no fight started on the
        # stage's legs, and none of them dead in its lines (dbg events death)
        spared = spec.get('spared') or {}
        if spared:
            fought = [s for _, _, _, steps in st.legs for s in steps
                      if s.text.startswith(('dbg fightallhostiles', 'dbg npcattack')) and s.state != 'skipped']
            if fought:
                return self.no(2, st.id, 'a fight started where the place\'s %d actors are spared: %s' % (
                    len(spared), fought[0].shown()))
            killed = [m for _, _, lines, _ in st.legs for m in (DIED.match(t) for _, t in lines)
                      if m and int(m.group('ref')) in spared]
            if killed:
                return self.no(2, st.id, 'killed on the road where they are spared: %s' % ', '.join(
                    '%s (reference %s)' % (m.group('id'), m.group('ref')) for m in killed))
        kinds = {}
        for lg in mine:
            kinds[lg['kind']] = kinds.get(lg['kind'], 0) + 1
        seen = [lg for lg in mine if lg['scene']]
        self.yes(2, st.id, '%d legs: %s%s%s%s' % (len(mine), ', '.join(
            '%d %s' % (v, k) for k, v in sorted(kinds.items())), '; fought on the walk: %s' % ', '.join(
            '%s (reference %s)' % (nm, r) for r, nm in met) if met else '',
            '; no fight, none of the place\'s %d spared actors dead' % len(spared) if spared else '', ''.join(
            '; leg %d: the door used, seen by the scene after its use said nothing happened (%s)' % (
                lg['leg'], lg['scene']) for lg in seen)))

    def stage_talk(self, spec, st, failed):
        """A conversation's stage: rungs 1 to 3 (when the stage walks up to the speaker) and 4 to 8. Where a step
        failed, it decides the rung, after the rungs before it; a stage the run went through shows them all."""
        lines = texts(st)
        rung, why = self.classify(spec, st, failed) if failed is not None else (None, '')
        greeted = spec.get('approach') == 'greeted'
        if greeted:
            if self.greeted_rungs(spec, st, rung, why):
                return
        elif spec.get('approach'):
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
                # a use that reached the speaker and opened nothing (USED) held the approach: rung 3 fails
                if not done or (done[-1][1].startswith('failed') and done[-1][1] not in USED):
                    return self.no(2, st.id, done[-1][6] if done else 'no interact done line')
                self.yes(2, st.id, done[-1][6])
            if rung is None or rung > 3:
                if done[-1][1] != 'dialogue opened':
                    return self.no(3, st.id, done[-1][6])
            if spec.get('greeting'):
                return self.greeting_rungs(spec, st, rung, why, done[-1][6] if done else '')
        oks =[m for m in (AD_OK.match(t) for t in lines) if m and m.group('topic') is not None]
        opened = [t for t in lines if AD_OPEN.match(t)]
        if (rung is None or rung > 3) and not greeted:     # a greeted window's rung 3 is its script's (greeted_rungs)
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
                     ('no effect beyond the journal that prints an Event line' if spec.get('journal') else
                      'no effect that prints an Event line'))
        if spec.get('journal'):
            if self.journal_rungs(spec, st, rung):
                return
        elif spec.get('holds') and self.holds_rung(spec, st, rung):
            return
        if rung is not None:
            self.no(rung, st.id, why)

    def greeted_rungs(self, spec, st, rung, why):
        """Rungs 1 to 3 of a conversation the speaker opens by its own script's ForceGreeting when the player comes
        near (spec 'approach' 'greeted', its reference 'ref' and script 'script'): 1 the speaker alive in its room (a
        completed waitfor alive and assert map); 2 the walk to it on foot (a goto start line for its reference, none
        of the stage's goto runs teleport-assisted; who fought the player on the way is named by the ENEMY lines, the
        place's own foes in spec 'foes'); 3 the window its script opened: dbg events dialogue's line 'Dialogue opened
        (by a script's ForceGreeting from script SCRIPT on reference REF; speaker: ..., reference REF; ...)', and a
        completed waitfor screen dialogue after it. True when one lacks its evidence or the failing step's rung is
        among them (recorded)."""
        lines = texts(st)
        ref = spec['ref']
        if rung is not None and rung <= 1:
            self.no(rung, st.id, why)
            return True
        alive = completed(st, 'waitfor alive "%s"' % spec['speaker'])
        where = completed(st, 'assert map ' + spec['map'])
        if not alive or not where:
            self.no(1, st.id, 'no completed %s' % ' and '.join(
                w for w, ok in (('waitfor alive "%s"' % spec['speaker'], alive),
                                ('assert map %s' % spec['map'], where)) if not ok))
            return True
        self.yes(1, st.id, '%s; %s' % (alive[-1].shown(), where[-1].shown()))
        if rung == 2:
            self.no(2, st.id, why)
            return True
        started = [t for t in lines if t.startswith('goto: start: ') and ', reference %d, ' % ref in t]
        done = ix_lines(lines, 'goto')
        flown = [d for d in done if d[4] == 'teleport-assisted']
        if not started:
            self.no(2, st.id, 'no goto start line for reference %d (the walk to %s)' % (ref, spec['speaker']))
            return True
        if flown:
            self.no(2, st.id, 'a goto run teleported where the walk is played: %s' % flown[0][6])
            return True
        fought = []
        for t in lines:
            m = ENEMY.match(t)
            if m and (m.group('name'), int(m.group('ref'))) not in fought:
                fought.append((m.group('name'), int(m.group('ref'))))
        self.yes(2, st.id, '%s%s' % (done[-1][6] if done else started[-1], '; fought on the walk: %s' % ', '.join(
            '%s (reference %d%s)' % (n, r, '' if r in spec.get('foes', {}) else ', not one of the place\'s own')
            for n, r in fought) if fought else '; no one fought the player on the walk'))
        if rung == 3:
            self.no(3, st.id, why)
            return True
        greet = re.compile(r'^Event: Dialogue opened \(by a script\'s ForceGreeting from script %s on reference %d; '
                           r'speaker: [^;]*, reference %d; ' % (re.escape(spec['script']), ref, ref), re.I)
        said = [(no, t) for no, t in st.lines if greet.match(t)]
        if not said:
            other = [t for t in lines if t.startswith('Event: Dialogue opened ')]
            self.no(3, st.id, 'no Event line "Dialogue opened (by a script\'s ForceGreeting from script %s on '
                              'reference %d ..."%s' % (spec['script'], ref, '; seen: %s' % other[0] if other else
                                                         '; no window opened by anyone'))
            return True
        window = [s for s in completed(st, 'waitfor screen dialogue') if s.no > said[0][0]]
        if not window:
            self.no(3, st.id, 'no completed waitfor screen dialogue after %s' % said[0][1])
            return True
        self.yes(3, st.id, '%s; %s (the window %s\'s script opened; the game picks the greeting; the master: %s)' % (
            said[0][1], window[-1].shown(), spec['speaker'], spec['master']))
        return False

    def holds_rung(self, spec, st, rung):
        """Rung 7 of a talk whose answer sets no journal index (spec 'holds': the quest and the index it stays at, such
        as a local's directions that only mark a place on the map): no journal line of that quest in the stage, and a
        completed assert journal of the index after the last answer's OK line. True when it lacks its evidence
        (recorded); rung 8 (the notice) has no place in it."""
        if rung is not None and rung <= 7:
            return False
        quest, index = spec['holds']
        moved = [t for t in texts(st) if JOURNAL.match(t) and JOURNAL.match(t).group('quest').casefold() ==
                 quest.casefold()]
        if moved:
            self.no(7, st.id, 'the answer moved the journal: %s' % moved[0])
            return True
        answered = [no for no, t in st.lines if AD_OK.match(t)]
        read = [s for s in completed(st, 'assert journal %s = %d' % (quest, index))
                if answered and s.no > answered[-1]]
        if not read:
            self.no(7, st.id, 'no completed assert journal %s = %d after the answer' % (quest, index))
            return True
        self.yes(7, st.id, '%s: the answer sets no index, the journal holds (the master: %s)' % (
            read[-1].shown(), spec['master']))
        return False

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
        step completed after that done line: rungs 2 and 6 are then INTERVENED (the use's effects still checked).
        Spec 'outcome' is the use's done outcome where it is not 'item taken': a note read where it lies ('book
        opened'), then taken with the reader's own Take (dbg reader take, an effect of its own)."""
        lines = texts(st)
        outcome = spec.get('outcome', 'item taken')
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
            if not used and done[-1][1] != outcome:
                return self.no(6, st.id, '%s (expected: %s, %s)' % (done[-1][6], outcome, spec['item']))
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
        if t.startswith(('waitfor item', 'assert item', 'dbg reader', 'waitfor line "reader: ')):
            # the item carried, or the note read where it lies taken with the reader's Take (its line says why not)
            said = [x for x in before if x.startswith('reader: ')]
            return 6, why + ('; ' + said[-1] if said and t.startswith(('dbg reader', 'waitfor line "reader: ')) else '')
        if t.startswith(('waitfor journal', 'assert journal')):
            seen = [x for x in before if JOURNAL.match(x)]
            return 7, why + ('; the last journal line: %s' % seen[-1] if seen else '; no journal line')
        return 2, why     # a fight on the way to the item (dbg fightallhostiles), an event while it waited

    def stage_slay(self, spec, st, failed):
        """A foe whose death's script moves the quest (spec 'foe': its reference and id), fought to its death with the
        player's own keys (dbg npcattack): rung 1 the foe alive in its room (a completed waitfor alive and assert map),
        2 the fight that reached and killed it (its dbg npcattack result line, by reference: OK, killed), 6 its death's
        script run (a completed waitfor dead, and the Event lines spec 'effects' names, what the script does before the
        journal), 7 the journal index and 8 its notice. The conversation's rungs 3 to 5 have no place in it. Where a
        step failed, it decides the rung, after the rungs before it."""
        lines = texts(st)
        rung, why = self.classify_slay(spec, st, failed) if failed is not None else (None, '')
        ref, ident = spec['foe']
        if rung is None or rung > 1:
            alive = completed(st, 'waitfor alive "%s"' % ident)
            where = completed(st, 'assert map ' + spec['map'])
            if not alive or not where:
                return self.no(1, st.id, 'no completed %s' % ' and '.join(
                    w for w, ok in (('waitfor alive "%s"' % ident, alive), ('assert map %s' % spec['map'], where))
                    if not ok))
            self.yes(1, st.id, '%s; %s' % (alive[-1].shown(), where[-1].shown()))
        if rung is None or rung > 2:
            ends = [m for m in (SLAIN.match(t) for t in lines) if m and int(m.group('ref')) == ref]
            if not ends:
                return self.no(2, st.id, 'no dbg npcattack result line for reference %d' % ref)
            if ends[-1].group('ok') != 'OK' or ends[-1].group('end') != 'killed':
                return self.no(2, st.id, ends[-1].group(0))
            self.yes(2, st.id, ends[-1].group(0))
        if rung is None or rung > 6:
            dead = completed(st, 'waitfor dead "%s"' % ident)
            if not dead:
                return self.no(6, st.id, 'no completed waitfor dead "%s"' % ident)
            for rx, what in spec['effects']:
                if not any(re.search(rx, t, re.I) for t in lines):
                    return self.no(6, st.id, 'no Event line for %s' % what)
            self.yes(6, st.id, '%s; %s (the master: %s)' % (
                dead[-1].shown(), '; '.join(what for _, what in spec['effects']), spec['master']))
        if self.journal_rungs(spec, st, rung):
            return
        if rung is not None:
            self.no(rung, st.id, why)

    def classify_slay(self, spec, st, failed):
        """The rung of a slay stage's failing step, and why."""
        why = 'step failed: %s%s' % (failed.shown(), self.interrupted(failed))
        t = failed.text
        before = [x for no, x in st.lines if no <= failed.no]
        if t.startswith(('waitfor alive', 'assert map')):
            return 1, why
        if t.startswith(('dbg npcattack', 'waitfor line "dbg npcattack')):
            ends = [x for x in before if SLAIN.match(x)]
            return 2, why + ('; ' + ends[-1] if ends else '; no dbg npcattack result line')
        if t.startswith('waitfor dead'):
            return 6, why
        if t.startswith(('waitfor journal', 'assert journal')):
            seen = [x for x in before if JOURNAL.match(x)]
            return 7, why + ('; the last journal line: %s' % seen[-1] if seen else '; no journal line')
        return 2, why     # a fight with another after it, an event while it waited

    def classify(self, spec, st, failed):
        """The rung of a talk stage's failing step, and why: its own kind and the lines it waited for."""
        why = 'step failed: %s%s' % (failed.shown(), self.interrupted(failed))
        t = failed.text
        before = [x for no, x in st.lines if no <= failed.no]
        if t.startswith(('waitfor alive', 'assert map')):
            return 1, why
        if t.startswith(('assert journal', 'assert item', 'assert health')) and not ix_lines(before, 'interact') \
                and spec.get('approach') != 'greeted':
            return 0, why     # the state the stage begins with
        if spec.get('approach') == 'greeted' and not any(x.startswith('Event: Dialogue opened ') for x in before):
            # before the speaker's own window: the walk to it ran out without one (the loop until screen dialogue,
            # or the wait for the window after it), or the walk's fights failed
            walk = ix_lines(before, 'goto')
            short = walk and walk[-1][1].startswith('failed') and walk[-1][1] != 'failed: interrupted'
            if not short and ((t == 'end' and failed.detail.startswith('until screen dialogue')) or
                              t.startswith('waitfor screen')):
                return 3, why + '; no window from %s\'s script (its ForceGreeting)%s' % (
                    spec['speaker'], '; the last walk: %s' % walk[-1][6] if walk else '; no walk ended')
            return 2, why + ('; the last walk, short of him: %s' % walk[-1][6] if short else
                             '; the last walk: %s' % walk[-1][6] if walk else '')
        if t.startswith(('waitfor line "interact: done', 'dbg interact')):
            done = ix_lines(before, 'interact')
            if not done:
                return 2, why + '; no interact done line'
            if done[-1][1] in ('failed: not found', 'failed: missing reference'):
                return 1, why + '; ' + done[-1][6]
            return (2 if done[-1][1].startswith('failed') and done[-1][1] not in USED else 3), why + '; ' + done[-1][6]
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
        # PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: what ended each rest, counted by its one cause (its end line)
        counted = {}
        for t in said:
            c = rest_cause(t)
            if c:
                counted[c] = counted.get(c, 0) + 1
        return '%s; %d rest%s in the bed, %d woken by a script (%d by an assassin, %d with a message box)%s' % (
            '; the rest loop\'s cap of %s rests reached, none a full night' % cap.group(1) if cap else '',
            len(rests), '' if len(rests) == 1 else 's', woken, killers, boxes,
            '; ended by: %s' % ', '.join('%d %s' % (n, c) for c, n in counted.items()) if counted else '')

    def stage_fight(self, spec, st, failed):
        """A fight played between the rungs (a declared stage: the foes a conversation's answer set on the player,
        fought by dbg fightallhostiles): outside the ladder like a levelup stage, played, never an intervention. Its
        evidence: at least one of the foes (spec 'foes', reference -> id, from the master) engaged by the fight, by
        reference, every foe read dead after it (a completed waitfor dead step each), and the lines spec 'lines' names
        (a foe's body searched and what it carried taken, such as the Bonebiter Bow of the wraith of Sul-Senipul)."""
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
        # what the fight must leave besides the dead (spec 'lines', each a pattern and its words: a body searched, the
        # item it carried taken), each a line of the stage
        missing = [what for rx, what in spec.get('lines', ()) if not any(re.search(rx, t) for t in texts(st))]
        if missing:
            return self.no(None, st.id, 'after the fight, no line for %s' % ', '.join(missing))
        self.fights.append((st.id, len(met), len(spec['foes'])))
        self.yes(None, st.id, 'a fight played, outside the ladder: fought %s; all %d read dead%s (the master: %s)' % (
            ', '.join('%s (reference %d)' % (spec['foes'][r], r) for r in met), len(spec['foes']),
            ''.join('; %s' % what for _, what in spec.get('lines', ())), spec['master']))

    def stage_cast(self, spec, st, failed):
        """A magic item the player uses between the rungs (a scroll read as the original reads it: selected as the
        Magic window's Magic Items select it, aw_magic select, then cast as the cast button casts it with magic ready,
        dbg cast now, the console's press of it, declared as the force-cast shortcut; the spell's own effect, never a
        debug one): outside the ladder like a fight stage (the item itself may come from a declared prep stage), named
        in the result line. Its evidence: the place it was cast in (a completed assert map spec
        'map'), the item's own use line (engine/aga/src/aw_cast.c use_item: 'Used NAME (cast once): N effects, K
        left.', NAME spec 'name'), the lines spec 'lines' names (what the spell did: a lock opened and the game's
        notice; where it leads), and with spec 'to' the map it took the player to (a completed waitfor map after the
        use line: Divine Intervention). A failing step fails the run as it stands."""
        if failed is not None:
            return self.no(None, st.id, 'step failed: %s%s' % (failed.shown(), self.interrupted(failed)))
        where = completed(st, 'assert map ' + spec['map'])
        if not where:
            return self.no(None, st.id, 'no completed assert map %s (the place of the cast)' % spec['map'])
        used = [(no, m) for no, m in ((no, CAST_USE.match(t)) for no, t in st.lines)
                if m and m.group('name') == spec['name']]
        if not used:
            return self.no(None, st.id, 'no use line for %s ("Used %s (cast once): ...")' % (spec['item'], spec['name']))
        said = texts(st)
        missing = [what for rx, what in spec.get('lines', ()) if not any(re.search(rx, t) for t in said)]
        if missing:
            return self.no(None, st.id, 'after the cast, no line for %s' % ', '.join(missing))
        there = ''
        if spec.get('to'):
            arrived = [s for s in completed(st, 'waitfor map ' + spec['to']) if s.no > used[-1][0]]
            if not arrived:
                return self.no(None, st.id, 'no completed waitfor map %s after "%s"' % (spec['to'],
                                                                                      used[-1][1].group(0)))
            there = '; %s' % arrived[-1].shown()
        self.casts.append((st.id, spec['item']))
        self.yes(None, st.id, 'a magic item cast, outside the ladder: %s; %s%s%s (the master: %s)' % (
            used[-1][1].group(0), where[-1].shown(), ''.join('; %s' % what for _, what in spec.get('lines', ())),
            there, spec['master']))

    def stage_travel(self, spec, st, failed):
        """A ride by a speaker's Travel service between the rungs (DBG-TRAVEL-SERVICE-75): a service step, the game's own
        travel, never a teleport and never a debug intervention. The conversation's Travel row is clicked as the player
        clicks it (dbg autodialogue guided service:travel), then the travel menu's own Down arrow and Enter are pressed
        as the keyboard gives them (dbg travel ride); the fare, the clock, the fade and the arrival are the menu's own
        code (engine/aga/src/aw_scene.c). Outside the ladder like a cast stage, named in the result line. Its evidence:
        the speaker's window still open from the talk before it (a completed assert screen dialogue; the talk stage
        asserted the speaker's place, and an assert map needs the game in play), the Travel service chosen in the
        window of spec 'speaker' and the conversation closed by it (its OK line: chosen, not refused by the speaker's
        Service Refusal), the menu open with the row spec 'row' to map spec 'map' taking spec 'hours' (dbg travel
        status), the ride's done line for that row with the row's fare paid, and the arrival: a completed waitfor map
        spec 'map' after it."""
        lines = texts(st)
        if failed is not None:
            seen = [t for t in lines if TRAVEL_FAILED.match(t) or AD_FAIL_STEP.match(t) or AD_FAIL.match(t)]
            return self.no(None, st.id, 'step failed: %s%s%s' % (failed.shown(), self.interrupted(failed),
                                                                 '; %s' % seen[-1] if seen else ''))
        where = completed(st, 'assert screen dialogue')
        if not where:
            return self.no(None, st.id, 'no completed assert screen dialogue (%s\'s window, where the ride is asked '
                                        'for)' % spec['speaker'])
        chosen = [m for m in (SERVICE_OK.match(t) for t in lines) if m and m.group('service').casefold() == 'travel']
        if not chosen or chosen[-1].group('after') != 'closed':
            return self.no(None, st.id, 'no OK line for the Travel service chosen in %s\'s window, the conversation '
                                        'closed by it%s' % (spec['speaker'], '; seen: %s' % chosen[-1].group(0)
                                                             if chosen else ''))
        opened = [m for m in (TRAVEL_OPEN.match(t) for t in lines) if m and m.group('kind') == 'Travel']
        if not opened:
            return self.no(None, st.id, 'no dbg travel line of the open travel menu ("travel: open: Travel: ...")')
        rows = [m for m in (TRAVEL_ROW.match(t) for t in lines) if m]
        row = [m for m in rows if m.group('label') == spec['row'] and m.group('map') == spec['map']]
        if not row:
            return self.no(None, st.id, 'no row "%s" (map %s) in the travel menu%s' % (
                spec['row'], spec['map'], '; its rows: %s' % ', '.join(
                    '"%s" (map %s)' % (m.group('label'), m.group('map')) for m in rows) if rows else ''))
        if int(row[-1].group('hours')) != spec['hours']:
            return self.no(None, st.id, 'the row takes %s hours, not %d: %s' % (row[-1].group('hours'), spec['hours'],
                                                                                 row[-1].group(0)))
        rode = [(no, m) for no, m in ((no, TRAVEL_DONE.match(t)) for no, t in st.lines) if m]
        if not rode:
            refused = [t for t in lines if TRAVEL_FAILED.match(t)]
            return self.no(None, st.id, 'no ride done line ("travel: ride: done: ...")%s' % (
                '; ' + refused[-1] if refused else ''))
        no, m = rode[-1]
        if m.group('label') != spec['row'] or m.group('map') != spec['map'] or int(m.group('hours')) != spec['hours']:
            return self.no(None, st.id, 'the ride was not the row "%s" (map %s, %d hours): %s' % (
                spec['row'], spec['map'], spec['hours'], m.group(0)))
        if m.group('paid') != row[-1].group('price'):
            return self.no(None, st.id, 'the fare paid is not the row\'s price (%s gold): %s' % (
                row[-1].group('price'), m.group(0)))
        arrived = [s for s in completed(st, 'waitfor map ' + spec['map']) if s.no > no]
        if not arrived:
            return self.no(None, st.id, 'no completed waitfor map %s after "%s"' % (spec['map'], m.group(0)))
        self.rides.append((st.id, spec['row'], int(m.group('paid'))))
        self.yes(None, st.id, 'a ride by %s\'s Travel service, outside the ladder: %s; %s; %s; %s; %s (the master: %s)'
                 % (spec['speaker'], where[-1].shown(), chosen[-1].group(0), row[-1].group(0), m.group(0),
                    arrived[-1].shown(), spec['master']))

    def stage_hours(self, spec, st, failed):
        """Hours passed between the rungs by the rest window's own rules, to the hour a quest waits for (Holamayan's
        portal: its shield's script HolamayanCover turns it open while GameHour is over 6 and under 8, or over 18 and
        under 20). Outside the ladder like a cast stage, played, never an intervention: dbg rest where the window offers
        Rest is the window's own code with its clicks skipped, and a level-up a rest opened is played by the run's
        levelup handler (counted among the level-ups played). Its evidence: the place (a completed assert map spec
        'map'), every rest the window's own (an after line for each, every OK line full gameplay, no refusal), the last
        rest ending at the hour spec 'until' (its after line's date), the clock reaching spec 'clock' after it (a
        completed waitfor clock), dbg time read in that hour after it, and the journal held (spec 'holds': no line for
        the quest in the stage, a completed assert of its index after the clock). Spec 'by' 'wait' (default 'rest'):
        the hours passed by dbg wait where the window offers only Wait (a cell where sleeping is illegal), each wait the
        window's own, full gameplay; a dbg rest or a dbg wait other than the stage's kind fails it."""
        lines = texts(st)
        verb = spec.get('by', 'rest')
        afters = [(no, t) for no, t in st.lines if HOURS_AFTER.match(t)]
        if failed is not None:
            return self.no(None, st.id, 'step failed: %s%s%s' % (failed.shown(), self.interrupted(failed),
                                                                 self.hours_seen(st)))
        where = completed(st, 'assert map ' + spec['map'])
        if not where:
            return self.no(None, st.id, 'no completed assert map %s (the place of the %ss: %s)' % (
                spec['map'], verb, spec['place']))
        ends = [m for m in (HOURS_END.match(t) for t in lines) if m]
        refused = [m.group(0) for m in ends if m.group('result') == 'REFUSED']
        if refused:
            return self.no(None, st.id, 'a %s refused: %s' % (verb, refused[0]))
        stray = [m.group(0) for m in ends if m.group('verb') != verb]
        if stray:
            return self.no(None, st.id, 'a dbg %s in a stage whose hours pass by dbg %s: %s' % (
                'wait' if verb == 'rest' else 'rest', verb, stray[0]))
        if not afters or len(ends) < len(afters):
            return self.no(None, st.id, 'no dbg %s report (its after and OK lines)' % verb)
        other = [m.group(0) for m in ends if not m.group('why').startswith('(kind: full gameplay')]
        if other:
            return self.no(None, st.id, 'a %s not by the rest window\'s own code: %s' % (verb, other[0]))
        now = REST_NOW.search(afters[-1][1])
        if not now or '%s %s.m.' % (now.group('hour'), now.group('half')) != spec['until']:
            return self.no(None, st.id, 'the last %s did not end at %s: %s' % (verb, spec['until'], afters[-1][1]))
        reached = [s for s in completed(st, 'waitfor clock ' + spec['clock']) if s.no > afters[-1][0]]
        if not reached:
            return self.no(None, st.id, 'no completed waitfor clock %s after the last %s' % (spec['clock'], verb))
        read = [m for no, m in ((no, TIME_READ.match(t)) for no, t in st.lines) if m and no > reached[-1].no]
        if not read or read[-1].group('h') != spec['clock'].split(':')[0]:
            return self.no(None, st.id, 'no dbg time read in the hour of %s after the clock reached it%s' % (
                spec['clock'], '; read: %s' % read[-1].group(0) if read else ''))
        quest, index = spec['holds']
        moved = [t for t in lines if JOURNAL.match(t) and JOURNAL.match(t).group('quest').casefold() == quest.casefold()]
        if moved:
            return self.no(None, st.id, 'the hours moved the journal: %s' % moved[0])
        held = [s for s in completed(st, 'assert journal %s = %d' % (quest, index)) if s.no > reached[-1].no]
        if not held:
            return self.no(None, st.id, 'no completed assert journal %s = %d after the clock' % (quest, index))
        played = [int(m.group('level')) for m in (LEVEL_UP.match(t) for t in lines) if m]
        for level in played:
            self.levelups.append((st.id, level, 0))
        woken = sum(1 for _, t in afters if WOKEN.match(t))
        self.hours.append((st.id, len(afters), verb, spec['until'], spec['clock']))
        self.yes(None, st.id, 'hours passed by %ss, outside the ladder: %d %s%s by the rest window\'s own code%s%s, '
                              'the last ending %s; %s; %s; %s (%s; the master: %s)' % (
                                  verb, len(afters), verb, '' if len(afters) == 1 else 's',
                                  ', %d woken by a script' % woken if woken else '',
                                  '; the level-up box played: level %s' % ', '.join(map(str, played)) if played else '',
                                  now.group('date'), reached[-1].shown(), read[-1].group(0).rstrip(', '),
                                  held[-1].shown(), spec['place'], spec['master']))

    @staticmethod
    def hours_seen(st):
        """The rests of an hours stage that failed: how many, the date the last ended at, the last refusal."""
        lines = texts(st)
        afters = [t for t in lines if HOURS_AFTER.match(t)]
        refused = [t for t in lines if HOURS_END.match(t) and HOURS_END.match(t).group('result') == 'REFUSED']
        if not afters and not refused:
            return ''
        verb = HOURS_AFTER.match(afters[-1]).group('verb') if afters else HOURS_END.match(refused[-1]).group('verb')
        now = REST_NOW.search(afters[-1]) if afters else None
        return '; %d %s%s, the last ending %s%s' % (len(afters), verb, '' if len(afters) == 1 else 's',
                                                    now.group('date') if now else 'nowhere',
                                                    '; refused: %s' % refused[-1] if refused else '')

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
            # the door used, or seen used by the arrival's map after a use that said nothing happened (door_by_scene)
            scene = door_by_scene(done[-1] if done else None, st.lines, st.steps, (spec['map'],))
            if done and not scene and done[-1][1] == 'failed: nothing happened':
                scene = self.arrived_by_script(spec, st, done[-1])
            if not done or (done[-1][1] != 'door used' and not scene):
                return self.no(2, st.id, done[-1][6] if done else 'no interact done line')
            self.yes(2, st.id, done[-1][6] + ('; the door used, seen by the scene after its use said nothing '
                                              'happened (%s)' % scene if scene else ''))
        if not late and rung <= 6:
            return self.no(rung, st.id, why)
        quest, index = spec['journal']
        since = max(no for no, t in st.lines if t == done[-1][6])
        there = [s for s in completed(st, 'assert map ' + spec['map']) if s.no > since]
        # the use's own start: the engine sets the index while the use is watched, before its done line (seen in play
        # 2026-12-17, fix5: 'Journal updated' and her ForceGreeting, then 'interact: done: door used ... also dialogue
        # opened'); the use started in the door's place, where her script does not set it
        begun = ([no for no, t in st.lines if no < since and t.startswith('interact: start:')] or [since])[-1]
        hit = [(no, t) for no, t in st.lines if no > begun and JOURNAL.match(t)
               and JOURNAL.match(t).group('quest').casefold() == quest.casefold()
               and int(JOURNAL.match(t).group('index')) == index]
        if not there and hit and self.arrived_by_script(spec, st, done[-1]):
            # FOLLOWER-ARRIVES-IN-PLAYER-WAY-74 (seen in play 2026-12-17): the follower's ForceGreeting opens its window
            # the moment the room has loaded, and the engine's map and loaded conditions need the game in play
            # (aw_exec.c), so no map step can complete in this stage; the index her script sets only in that room,
            # after the use, is the room seen
            there = [Shown('%s (the room seen by %s\'s script, which sets it only there)' % (hit[0][1],
                                                                                         spec['follower']))]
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

    @staticmethod
    def arrived_by_script(spec, st, last):
        """FOLLOWER-ARRIVES-IN-PLAYER-WAY-74: the arrival's room seen without a map step: the journal index spec
        'journal' set after the use's done line LAST, by the follower's script, which sets it only in that room (its
        GetPCCell test) and runs only on the follower, there only when it came through the door with the player; a
        completed waitfor journal step of that index after the use names it. That step shown, else ''."""
        quest, index = spec['journal']
        said = max(no for no, t in st.lines if t == last[6])
        said = ([no for no, t in st.lines if no < said and t.startswith('interact: start:')] or [said])[-1]
        for s in completed(st, 'waitfor journal %s = %d' % (quest, index)):
            if s.no > said:
                return '%s, set by %s\'s script only in that room' % (s.shown(), spec['follower'])
        return ''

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

    def stage_rest(self, spec, st, failed):
        """A rest's stage (the main quest's dreams: a global script that wakes a sleeper in a town and moves the
        journal): rung 0 the journal before the rest (spec 'before', a completed assert), 1 the place (spec 'map'
        asserted: a room whose cell name the script reads as the town), 2 the rest taken by the rest window's own rules
        (dbg rest's report and its OK line, never its refusal), 6 the script run in the sleep: with spec 'journal' a
        rest the script woke (WakeUpPC) and the message box it raised, answered by the run's handler, then 7 and 8 the
        journal index and its notice, and the index read after the rest; with spec 'holds' a rest whose hours all
        passed with the player asleep, no WakeUpPC and no box (or one only Tribunal's assassin woke, its roll line
        said, no box), then 7 the index unchanged: no journal line for it, the index read after the rest. Where a step
        failed, it decides the rung, after the rungs before it."""
        rung, why = self.classify_rest(spec, st, failed) if failed is not None else (None, '')
        quest, index = spec.get('journal') or spec['holds']
        lines = texts(st)
        after = [(no, t) for no, t in st.lines if REST_AFTER.match(t)]
        rested = after[0][0] if after else None
        if rung is None or rung > 0:
            before = [s for s in completed(st, 'assert journal %s = %d' % (quest, spec['before']))
                      if rested is None or s.no < rested]
            if not before:
                return self.no(0, st.id, 'no completed assert journal %s = %d before the rest' % (
                    quest, spec['before']))
            self.yes(0, st.id, before[-1].shown())
        if rung == 0:
            return self.no(0, st.id, why)
        if rung is None or rung > 1:
            where = completed(st, 'assert map ' + spec['map'])
            if not where:
                return self.no(1, st.id, 'no completed assert map %s (the rest\'s place)' % spec['map'])
            self.yes(1, st.id, '%s (%s)' % (where[-1].shown(), spec['place']))
        if rung == 1:
            return self.no(1, st.id, why)
        if rung is None or rung > 2:
            refused = [t for t in lines if REST_END.match(t) and REST_END.match(t).group('result') == 'REFUSED']
            ran = [t for t in lines if REST_END.match(t) and REST_END.match(t).group('result') == 'OK']
            if refused or not after or not ran:
                return self.no(2, st.id, refused[-1] if refused else 'no dbg rest report (its after and OK lines)')
            self.yes(2, st.id, '%s; %s' % (after[0][1], ran[0]))
        if rung == 2:
            return self.no(2, st.id, why)
        m = REST_AFTER.match(after[0][1])
        wakes = [SLEEP_WAKES.match(t) for t in lines if SLEEP_WAKES.match(t)]
        boxes = [(no, handler) for no, event, handler, sid in self.run['events']
                 if sid == st.id and event == 'messagebox']
        killer = [t for t in lines if ASSASSIN.match(t)]
        if rung is None or rung > 6:
            if not wakes:
                return self.no(6, st.id, 'no sleep scripts line (WakeUpPC and placements during the hours)')
            woke, placed = int(wakes[0].group('wakes')), int(wakes[0].group('places'))
            said = '%s; %s' % (m.group('end'), wakes[0].group(0))
            if spec.get('journal'):
                if not m.group('end').startswith('woken after') or woke < 1:
                    return self.no(6, st.id, 'the rest was not woken by a script: %s' % said)
                if not boxes:
                    return self.no(6, st.id, 'woken, but no message box over the game: %s' % said)
                self.yes(6, st.id, '%s; the message box answered by %s%s (the master: %s)' % (
                    said, boxes[0][1], '; Tribunal\'s assassin as well: %s' % killer[0] if killer else '',
                    spec['master']))
            else:
                if boxes:
                    return self.no(6, st.id, 'a message box over the game during the rest (%s): %s' % (
                        boxes[0][1], said))
                if int(m.group('asleep')) < 1:
                    return self.no(6, st.id, 'no frame of the hours with the player asleep: %s' % said)
                if woke > (1 if killer and placed else 0):
                    return self.no(6, st.id, 'a script woke the rest, %s: %s' % (
                        'besides Tribunal\'s assassin' if killer and placed else 'not Tribunal\'s assassin', said))
                if not woke and not m.group('done'):
                    return self.no(6, st.id, 'the hours did not all pass: %s' % said)
                self.yes(6, st.id, '%s; %s frames asleep, no message box%s (the master: %s)' % (
                    said, m.group('asleep'), '; woken by Tribunal\'s assassin only: %s' % killer[0] if woke else '',
                    spec['master']))
        if rung == 6:
            return self.no(6, st.id, why)
        read = [s for s in completed(st, 'assert journal %s = %d' % (quest, index))
                if rested is not None and s.no > rested]
        if spec.get('journal'):
            if self.journal_rungs(spec, st, rung):
                return
            if not read:
                return self.no(7, st.id, 'no completed assert journal %s = %d after the rest' % (quest, index))
        else:
            moved = [t for t in lines
                     if JOURNAL.match(t) and JOURNAL.match(t).group('quest').casefold() == quest.casefold()]
            if moved:
                return self.no(7, st.id, 'the rest moved the journal: %s' % moved[0])
            if not read:
                return self.no(7, st.id, 'no completed assert journal %s = %d after the rest' % (quest, index))
            self.yes(7, st.id, '%s (no journal line for %s during the rest)' % (read[-1].shown(), quest))
        if rung is not None:
            self.no(rung, st.id, why)

    def classify_rest(self, spec, st, failed):
        """The rung of a rest stage's failing step, and why."""
        why = 'step failed: %s%s' % (failed.shown(), self.interrupted(failed))
        t = failed.text
        before = [x for no, x in st.lines if no <= failed.no]
        rested = any(REST_AFTER.match(x) for x in before)
        if t.startswith('assert journal') and not rested:
            return 0, why + '; the journal before the rest'
        if t.startswith(('assert map', 'waitfor map', 'waitfor loaded')):
            return 1, why
        if t.startswith(('dbg rest', 'waitfor line "dbg rest: ')) and not rested:
            refused = [x for x in before if x.startswith('dbg rest: REFUSED: ')]
            return 2, why + ('; ' + refused[-1] if refused else '')
        if t.startswith(('assert journal', 'waitfor journal')):
            seen = [x for x in before if JOURNAL.match(x)]
            return 7, why + ('; the last journal line: %s' % seen[-1] if seen else '; no journal line')
        return 6, why     # the waits after the rest: its box and its handler, a fight, the screen back to the game

    # ---- the result ----
    def happened(self):
        """[(stage, kind, line, place)]: what ended each rest and the box, dialogue and attack lines, stage by stage
        (happenings)."""
        return [(st.id,) + h[1:] for st in self.run['stages'] for h in happenings(st.lines)]

    def result_line(self):
        if self.fail:
            rung, stage, detail = self.fail
            if rung is None:
                return 'QUEST RESULT FAIL (stage %s, outside the ladder): %s' % (stage, detail)
            return 'QUEST RESULT FAIL rung %d %s (stage %s): %s' % (rung, RUNGS[rung], stage, detail)
        walked = sum(1 for lg in self.legs if lg['kind'] != 'teleport-assisted')
        road = 'the road %d legs, %d without a teleport%s%s%s%s' % (
            len(self.legs), walked, '; debug interventions: %s' % ', '.join(self.preps) if self.preps else '',
            '; level-ups played: %s' % ', '.join('%s (level %d%s)' % (
                stage, level, ', %d woken first' % woken if woken else '') for stage, level, woken in self.levelups)
            if self.levelups else '',
            '; fights played: %s' % ', '.join('%s (%d of %d foes fought)' % f for f in self.fights)
            if self.fights else '',
            '; magic items cast: %s' % ', '.join('%s (%s)' % c for c in self.casts) if self.casts else '') + (
            '; services used: %s' % ', '.join('%s (Travel to %s, %d gold)' % r for r in self.rides)
            if self.rides else '') + (
            '; hours passed by %s: %s' % (' and '.join(sorted({v + 's' for _, _, v, _, _ in self.hours}, reverse=True)),
                                          ', '.join('%s (%d %ss to %s, the clock to %s)' % h for h in self.hours))
            if self.hours else '')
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
        for sid, kind, text, place in self.happened():
            out.append('happened in stage %s: %s' % (sid, text))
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
                'happened': [{'stage': s, 'kind': k, 'line': t, 'place': p} for s, k, t, p in self.happened()],
                'ladder': [{'stage': s, 'rung': r, 'ok': ok is True, 'state': STATE[ok].lower(), 'evidence': d}
                           for s, r, ok, d in self.report],
                'interventions': [{'stage': s, 'rung': r, 'shortcut': sc, 'fault': f}
                                  for s, r, sc, f in self.intervened],
                'levelups': [{'stage': s, 'level': lv, 'woken': w} for s, lv, w in self.levelups],
                'fights': [{'stage': s, 'fought': n, 'foes': of} for s, n, of in self.fights],
                'casts': [{'stage': s, 'item': i} for s, i in self.casts],
                'rides': [{'stage': s, 'destination': d, 'paid': p} for s, d, p in self.rides],
                'hours': [{'stage': s, 'by': v, 'count': n, 'until': u, 'clock': c} for s, n, v, u, c in self.hours]}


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
