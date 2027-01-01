#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The quest run's verdict (DBG-PLAYTHROUGH-73; tests/macros/README.md, "Quest runs"): reads the console log of a
quest macro's run and names the first evidence step of the quest failure ladder that failed, or passes the run. (An
evidence step is one of the ten below inside one entry; a rung is the main quest's chain's unit, one entry from one
kept save to the next: tools/main_chain.py.)

  python3 tools/quest_ladder.py RUN/logs/console.log [--quest NAME] [--json]

The ladder, in order; the first evidence step without its evidence is the failure's kind:

  0  the start state (the character, and the journal and the items a stage begins with, each checked after the load;
     with spec 'sheet', the character's sheet read by dbg levelup as the first step after the load, each major and
     minor skill of the class in its place, and a pass names it: "character sheet read: ...")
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
in the log: a stage the run went through must show the evidence of every evidence step it has; in the stage where the run
stopped, the failing step decides the evidence step (an interruption by an event the macro has no answer for, a death or an
arrest, counts as a failure of the step it interrupted), unless an evidence step before it already lacks its evidence. It
also writes each road leg's way (full gameplay, waypoint-assisted or teleport-assisted), place and time, the INFO
entries picked and each stage's step time. A take stage (an item whose script moves the quest when it is used, such
as the Dwemer puzzle box) has the evidence steps of a place, an approach, a script, a journal index and a notice; the
conversation's evidence steps 3 to 5 have no place in it. A prep stage (a declared debug intervention or a gym segment that
gives the character what the next evidence step needs) is outside the ladder: a failing step of it fails the run as it stands,
and a pass names it ("debug interventions: ..."). A train stage (a skill trained in play by the player's own key, a
try at a time, until dbg levelup reads a level-up due) is outside the ladder too, but played, never an intervention:
its evidence is dbg levelup's own line with the level-up due, and a pass names it ("skills trained in play: ...") with
the skill's value before and after, the jumps the game's rules made and the stage's minutes when the log has them. A
levelup stage (a level-up played: a full rest by the rest window's
own rules and the level-up box's coins and OK placed with the pointer) is outside the ladder too, but played, never an
intervention: its evidence is the box's own "Level up: level N" line after a rest that opened it, and a pass names it
("level-ups played: ..."), with the rests a script woke. A fight stage (the foes a conversation's answer sets on the
player, fought) is outside the ladder too, and played: its evidence is a foe of the stage engaged by dbg
fightallhostiles, by reference, and every foe read dead after it, each killed by the player's own blow, shot or spell
(the engine's line of it, dbg events death; spec 'by_design' names a foe whose death the master gives another hand); a
pass names it ("fights played: ..."). An arrive
stage (a follower's script moves the quest when the player comes through a door with it) has the evidence steps of a place
(the door's map), an approach (the door used), a script (the journal index set after the door, in the room it leads
to: the script runs on the follower's entity, which is there only when it came along), a journal index and a notice,
and last a window (the one the script's ForceGreeting opens; spec 'window' False: a follower whose script opens none,
whose index may wait for a walk in that room). A talk stage may be a greeting's (spec 'greeting': the game
picks the greeting as the window opens and runs its result, no topic is asked): its evidence step 3 is the window the use
opened, evidence step 4 has no topic, and evidence step 5 is the journal index the greeting set while that window opened. A talk stage
may also be one the speaker opens itself (spec 'approach' 'greeted': its script's ForceGreeting when the player comes
near): evidence step 2 is the walk to it on foot (never a teleport), evidence step 3 the window its script opened, by the "Dialogue
opened (by a script's ForceGreeting from ...)" line of dbg events dialogue. A slay stage (a foe whose death's script
moves the quest, fought to its death with the player's keys by dbg npcattack) has the evidence steps of a place, an approach
(the fight that killed it), a script (its death read and the script's Event lines), a journal index and a notice. A
take stage may also declare a fallback (a declared intervention inside the ladder, such as the puzzle box used by a console
activate when the use key cannot focus it): only after the use ends as the fallback names and its step completed, the
evidence steps it stands in for (the approach and the use) are INTERVENED, never yes, and a run without a failure ends QUEST
RESULT INTERVENED, never PASS. A travel stage (a ride by a speaker's Travel service: the conversation's Travel row,
then the travel menu's own row, fare, hours and arrival) is outside the ladder like a cast stage, and played, never
an intervention or a teleport: its evidence is the service chosen and not refused, the menu's row, the ride's done
line with its fare paid, and the arrival's map after it; a pass names it ("services used: ..."). A ride that took no
fare (a row priced at nothing, or the town table's menu, a silt strider's old fixed list,
BALMORA-STRIDER-TOWN-TABLE-ONLY-75) takes the player there as a teleport would: its stage is held only as an
intervention, "stage S by teleport (needs: ...)", and the result is INTERVENED. A buy stage (a purchase on a
merchant's Barter page, DBG-BARTER-BUY-BY-SCRIPT-75: dbg barter buy chooses the conversation's Barter row and the
ware's row with the window's own keys, and the page's own trade takes the gold at its price) is outside the ladder like
a travel stage, and played, never an intervention: its evidence is the word's done line for each ware the stage names,
its count bought, the gold it paid taken from the player's (the gold before less the gold after) and the count carried
up by the count bought, from the speaker it names; a pass names it ("purchases played: ..."). A ware given instead
(give-items) stays an intervention, in a buy stage as anywhere. A sell stage (a sale on the same page's Sell side,
DBG-BARTER-SELL-BY-SCRIPT-75: dbg barter sell chooses the Barter row, the Buy page's Sell row and the row of the
player's thing with the window's own keys, and the page's own trade pays the price it offers out of the merchant's gold)
is outside the ladder and played the same way: its evidence is the word's done line for each thing the stage names, its
count sold, the gold it received added to the player's (the gold after less the gold before), the merchant's gold down
by as much and the count carried down by the count sold, to the speaker it names; a pass names it ("sales played:
..."); with spec 'purse' the player's purse is read by getitemcount before the first sale and after the last, apart
from the page's lines, and it rose by the sum the done lines paid. A bodies stage (bodies fought and emptied on a
played levelling rung: each walked to over the path grid, fought with the player's keys by dbg npcattack while alive,
or only searched by dbg npcloot when dead already, both emptied by the window's Take All) is outside the ladder too,
and played: its evidence is, for each reference the stage names, an OK line of either word naming it with its body
looted, the Item added lines of the things the stage names adding up to their counts, and the bounty read at nothing
after each body. A paidtrain stage (paid training on a played levelling rung: a trainer's Training row and then a
skill's row of his page picked by the row's name, dbg autodialogue guided service:training row:NAME, a lesson a
conversation) is outside the ladder and played: its evidence is, for each lesson, the guided run's trained OK line for
the stage's skill, the row's price paid, the skill raised by one from where the lesson before left it, the price the
original's (spec 'rate' times the base skill), the conversation ended, and the purse and the clock read before and
after it: the gold down by the price, the hours on by the stage's count; a pass names it ("paid training played:
..."). A use stage (a potion drunk, an ingredient eaten or a
thing put on with the inventory window's own keys, DBG-WINDOW-KEYS-75: dbg inventory use and dbg inventory equip open
the window with its key and press its use key, the window's own action doing the rest) is outside the ladder too, and
played: its evidence is the word's done line for each use the stage names, the count carried down by the count used
or the thing worn; a pass names it ("items used played: ..."). dbg consume and aw_inventory use (the consume
shortcut) and aw_inventory equip stay interventions. A buy or use stage may be one the macro plays only on a need it
reads first (spec 'when': a disease read after a fight, its cure bought and drunk only then): a run that never reads
the need passes the stage over and a pass names it ("not needed: ..."); a need read and the stage not played fails
there. An hours stage (time
passed by the rest window's own rules to the hour a quest waits for, such as Holamayan's portal at dawn) is outside
the ladder too, and played: its evidence is every rest the window's own (or every wait, where the window offers only
Wait), the last ending at the hour named, the clock reaching the time after it and read there, and the journal
unmoved; a pass names it ("hours passed by rests: ..." or "by waits"), with a level-up the rests opened, played by the
run's handler, among the level-ups. A chargen stage (the opening's character windows: the name entry and the guard's
hint, the race, the class, the birthsign and the review, worked with their own keys by dbg charactermenu) is outside
the ladder too, and played, never an intervention: its evidence is each step's done line in the order the stage names
(the word the run asked for: the name, the race, the class, the birthsign), the lines the stage names (the greeting
that opens a window), and no FAILED line; a pass names the choices ("character windows played: ...").

A PASS is a played pass only (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75; tests/macros/README.md, "Evidence levels and
shortcuts"): a goto or interact run that teleported (its done line's kind teleport-assisted: tp, or auto where the walk
did not go on) holds its stage's evidence step 2 only as an intervention, "stage S evidence step 2 by teleport (needs: CAPABILITY)", the
capability the stage's optional key 'needs' names (the walk across map borders, a silt strider ride, a boat ride, a
guild guide, Levitate; "no capability named" without it); and every other step the run went through that stands in
for the player (a bypass of tools/macro_library.py BYPASSES, found by the macro checker's own rules: a character
preset, given items, set stats, a debug teleport, a forced cast, a gym workout ...) is named the same way by its stage
("stage S by give-items (needs: ...)", evidence step 0 for the start stage's). Any of them makes the result INTERVENED, never
PASS. The route chosen by the script and walked by the player's keys (waypoint-assisted) and the use key on the game's
own focus are the player's play. Where the walk is played (a road's legs from 'walk_from' on, the walk to a speaker
who greets the player) a teleported leg fails the rung, but in the assisted lane (MSQ-ASSISTED-LANE-75: dbg lane
assisted, the quick pass beside the honest one, its done lines ending "in the assisted lane (dbg lane: the teleport
where the walk or flight stops)"): there it is held the same way, "stage S rung 2 by teleport (leg N teleport-assisted
in the assisted lane (dbg lane assisted) where the walk is played (legs A to B); needs: ...)", and the run is
INTERVENED.

Exit 0: PASS; 1: FAIL (the evidence step named); 2: no run of a known quest macro in the log; 3: INTERVENED (every
evidence step has its evidence, some only through a declared intervention: not a played pass).
"""
import argparse
import json
import re
import sys
from pathlib import Path

# The word clash (MSQ-RUNG-MAP-PAGE-75): a RUNG is a leg of the main quest's chain, one macro entry from one kept save to
# the next (tools/main_chain.py, tests/macros/main-chain.json); the steps of evidence 0 to 9 inside one entry are
# EVIDENCE STEPS. The JSON keys 'rung' and 'rung_name' of the verdict and of a try's failure record keep their early
# names (a ledger field, tests/macros/tries.schema.json); they hold an evidence step's number and name.
EVIDENCE_STEPS = {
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
RUNGS = EVIDENCE_STEPS    # the early name of the table, kept for the tests that read it; new code says EVIDENCE_STEPS
# an evidence step's state in the report: its evidence (yes), none (NO), or evidence only through a declared intervention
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
    'abernanit': 'Abernanit',
    'eightplates': 'Balmora, Eight Plates',
    'halfway': 'Pelagiad, Halfway Tavern',
    'abassel': "Aidanat Camp, Abassel's Yurt",
    'velothi outpost': 'Ald Velothi, Outpost',
    'muriel': "Sadrith Mora, Dirty Muriel's Cornerclub",
    'telnagahall': 'Sadrith Mora, Tel Naga Great Hall',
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
    'plaza': 'Vivec, Foreign Quarter Plaza',
    'vivec mages': 'Vivec, Guild of Mages',
    'aldruhn mages': 'Ald-ruhn, Guild of Mages',
    'pollock': "Kogoruhn, Dome of Pollock's Eve",
    'phisto': 'Kogoruhn, Hall of Phisto',
    'maki': 'Kogoruhn, Hall of Maki',
    'aerode': 'Kogoruhn, Vault of Aerode',
    'nabith': 'Kogoruhn, Nabith Waterway',
    'charma': "Kogoruhn, Charma's Breath",
    'bleeding': 'Kogoruhn, Bleeding Heart',
    'cavern': 'Cavern of the Incarnate',
    'manor district': 'Ald-ruhn, Manor District',
    'sarethi manor': 'Ald-ruhn, Sarethi Manor',
    'venim entrance': 'Ald-ruhn, Venim Manor Entrance',
    'venim right wing': 'Ald-ruhn, Venim Manor Right Wing',
    'ramoran quarters': 'Ald-ruhn, Ramoran Private Quarters',
    'llethri quarters': 'Ald-ruhn, Llethri Private Quarters',
    'morvayn quarters': 'Ald-ruhn, Morvayn Quarters',
    'arobar bedrooms': 'Ald-ruhn, Arobar Manor Bedrooms',
    'venim quarters': 'Ald-ruhn, Venim Manor Private Quarters',
    'arena waistworks': 'Vivec, Arena Waistworks',
    'arena pit': 'Vivec, Arena Pit',
    'llether vari': 'Ald-ruhn, Llether Vari: Enchanter',
    'olms plaza': 'Vivec, St. Olms Plaza',
    'haunted manor': 'Vivec, St. Olms Haunted Manor',
    'heifnir': 'Dagon Fel, Heifnir: Trader',
    'dutadalk': "Ahemmusa Camp, Dutadalk's Yurt",
    'sinnammu': "Ahemmusa Camp, Wise Woman's Yurt",
    'daynali': 'Tel Mora, Lower Tower',
    'outer shrine': 'Ald Daedroth, Outer Shrine',
    'inner shrine': 'Ald Daedroth, Inner Shrine',
    'antechamber': 'Ald Daedroth, Antechamber',
    'berwen': 'Tel Mora, Berwen: Trader',
    'elegnan': 'Tel Mora, Elegnan: Clothier',
    'kaushad': "Zainab Camp, Ashkhan's Yurt",
    'sonummu': "Zainab Camp, Wise Woman's Yurt",
    'nerano': 'Nerano Ancestral Tomb',
    'aruhn underground': 'Tel Aruhn, Underground',
    'maren': 'Tel Aruhn, Maren Uvaren: Enchanter',
    'bildren': 'Tel Aruhn, Bildren Areleth: Apothecary',
    'manirai': "Erabenimsun Camp, Wise Woman's Yurt",
    'dratha': 'Tel Mora, Upper Tower',
    'vasesius': 'Molag Mar, Vasesius Viciulus: Trader',
    'hakar': 'Molag Mar, Redoran Stronghold',
    'aryon': "Tel Vos, Aryon's Chambers",
    'council': 'Sadrith Mora, Telvanni Council House',
    'anis': 'Sadrith Mora, Anis Seloth: Alchemist',
    'caldera mages': 'Caldera, Guild of Mages',
    'verick': 'Caldera, Verick Gemain: Trader',
    'vivec fighters': 'Vivec, Guild of Fighters',
    'yngling': 'Vivec, St. Olms Yngling Manor',
    'dren': "Dren Plantation, Dren's Villa",
    'ules': 'Ules Manor',
    'omani': 'Omani Manor',
    'curio': 'Vivec, Curio Manor',
    'hlaalu plaza': 'Vivec, Hlaalu Plaza',
    'fq lower': 'Vivec, Foreign Quarter Lower Waistworks',
    'miun-gei': 'Vivec, Miun-Gei: Enchanter',
    'high fane': 'Vivec, High Fane',
    'palace': 'Vivec, Palace of Vivec',
    'telvanni waistworks': 'Vivec, Telvanni Waistworks',
    'telvanni enchanter': 'Vivec, Telvanni Enchanter',
    'tower of dawn': 'Ghostgate, Tower of Dawn',
    # rung 75: the rest of Ghostgate (the pillars stand in its Temple; Faras Thirano below the Tower of Dawn,
    # Dronos Llervu and the Buoyant Armiger Enar Dralor below the Tower of Dusk)
    'ghostgate temple': 'Ghostgate, Temple',
    'dawn lower': 'Ghostgate, Tower of Dawn Lower Level',
    'tower of dusk': 'Ghostgate, Tower of Dusk',
    'dusk lower': 'Ghostgate, Tower of Dusk Lower Level',
    # rung 77: Citadel Vemynal (its door in cell 0,10 opens on the Outer Fortress; the Hall of Torque below holds Dagoth
    # Vemyn and Sunder)
    'vemynal outer': 'Vemynal, Outer Fortress',
    'vemynal torque': 'Vemynal, Hall of Torque',
    # rung 78: Citadel Odrosal (its door in cell 3,7 opens on the Dwemer Training Academy; Keening lies in the Tower
    # behind the Academy's locked inner door)
    'odrosal academy': 'Odrosal, Dwemer Training Academy',
    'odrosal tower': 'Odrosal, Tower',
    # rung 80: Dagoth Ur's citadel (its door in cell 2,8 opens on the Outer Facility, where the named save facility is
    # kept)
    'facility outer': 'Dagoth Ur, Outer Facility',
    # rung 81: the Outer Facility's door down to the Inner Facility, its door down to the Lower Facility, its door into
    # the Facility Cavern, where Dagoth Ur's first body stands
    'facility inner': 'Dagoth Ur, Inner Facility',
    'facility lower': 'Dagoth Ur, Lower Facility',
    'facility cavern': 'Dagoth Ur, Facility Cavern',
    # rung 82: the Facility Cavern's door behind the stone doors (door_dwrv_double00 258101) opens on Akulakhan's
    # Chamber, where the Heart of Lorkhan beats
    'akulakhan chamber': "Akulakhan's Chamber",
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

# A stage whose own step sets a second journal index beside its spec 'journal' (an answer that sets two: Athyn
# Sarethi's vote, B5_SarethiHort 50 and HR_RescueSarethi 100): the second one's Event line is an effect row of the
# stage (also_sets), judged with the effects at rung 6, and the chart (tools/macro_library.py chart_cover) counts it
# among the indexes the rung sets, read back from the row by ALSO.
ALSO = re.compile(r'^\^Event: Journal updated \\\(id: (?P<quest>[A-Za-z0-9_-]+), index (?P<index>\d+)\\\)$')


def also_sets(quest, index):
    """The effect row of a second journal index the stage's own step sets: its Event line, and what it is."""
    return (r'^Event: Journal updated \(id: %s, index %d\)' % (quest, index),
            '%s %d, set by the same answer' % (quest, index))

# The start of the chains of segments (quests/main/seg_start): the preset character (dbg aw hors, a declared
# character-preset): the ship, the docks and the census office are not played by them
# (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75; rung 1 itself starts from rung 0's save since v0.0.75)
_PRESET_START = {'id': 'start', 'kind': 'start', 'needs': 'the ship, the docks and the census office played',
                 'lines': ((r'^Created Hors: ', 'the preset character out of the census office (dbg aw hors)'),),
                 'state': ((r'^(?:assert|waitfor) journal A1_1_FindSpymaster = 1(?: timeout [0-9.]+)?$',
                            'the journal A1_1_FindSpymaster at 1'),
                           (r'^(?:assert|waitfor) item bk_a1_1_caiuspackage = 1(?: timeout [0-9.]+)?$',
                            'the package bk_a1_1_caiuspackage carried')),
                 'master': 'A1_1_FindSpymaster 1 (the orders and the package from Sellus Gravius), '
                           'bk_a1_1_caiuspackage carried'}
# QUEST-VERDICT-CAST-EFFECT-UNREAD-76: what a cast stage's item lands on the player, read after its use (spec 'active',
# QuestLadder.cast_effects): (effect number, least and most magnitude, seconds, its name), from the master's records.
# ENCH shadow_shield_en (Cast When Used): Invisibility 20 s on self (no magnitude: the engine lands 1, aw_mwhost.c) and
# Restore Fatigue 5 for 20 s on self
SHIELD_ACTIVE = ((39, 1, 1, 20, 'Invisibility'), (77, 5, 5, 20, 'Restore Fatigue'))
# BOOK sc_summongoldensaint (cast once): Summon Golden Saint for 60 s on self (no magnitude); the creature is the game
# setting sMagicGoldenSaintID's, golden saint_summon (tools/chim/actors.py, maps/chim-summons.txt)
SAINT_ACTIVE = ((113, 1, 1, 60, 'Summon Golden Saint'),)
# OURS, NOT THE ORIGINAL'S: the farthest a summoned creature is read from the player after the cast, in the original's
# units (getdistance). The engine places it 120 game units in front of the player (aw_mwhost.c SUMMON_DISTANCE, the
# original's safePlaceObject 120), then it follows; 512 leaves it that walk's room while the weapon is taken up again
SUMMON_NEAR = 512
# BOOK sc_warriorsblessing (cast once): Restore Health and Restore Fatigue 20 to 80 for 2 s, Fortify Attack 10 to 30 for
# 60 s, all on self; the lasting one is read (the two restores' 2 s may run out before the read)
BLESSING_ACTIVE = ((117, 10, 30, 60, 'Fortify Attack'),)
# THE QUESTS: per macro, its stages in order. A talk stage's steps are the autodialogue steps with the topic the
# window must report for each; effects are Event lines its answers' scripts print; journal the index they set.
QUESTS = {
    'quests/main/opening_seyda_to_caius': {
        'title': 'the main quest\'s opening: Report to Caius Cosades (A1_1_FindSpymaster), up to the orders to see '
                 'Hasphat Antabolis (A1_2_AntabolisInformant)',
        'stages': (
            # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): from rung 0's waypoint save seyda_released, the ship, the
            # docks and the census office played there (quests/main/opening_restart_to_seyda); up to v0.0.74 the preset
            # character, which the chains below still start from (_PRESET_START)
            {'id': 'start', 'kind': 'start', 'lines': (),
             'state': ((r'^(?:assert|waitfor) journal A1_1_FindSpymaster = 1(?: timeout [0-9.]+)?$',
                        'the journal A1_1_FindSpymaster at 1'),
                       (r'^(?:assert|waitfor) item bk_a1_1_caiuspackage = 1(?: timeout [0-9.]+)?$',
                        'the package bk_a1_1_caiuspackage carried')),
             'master': 'the waypoint save seyda_released of quests/main/opening_restart_to_seyda: A1_1_FindSpymaster 1 '
                       '(the orders and the package from Sellus Gravius), bk_a1_1_caiuspackage carried'},
            # DBG-FIGHT-FISTS-WEAPON-CARRIED-76 (since v0.0.76): the census office's dagger put on with the inventory
            # window's own keys before the road (quests/main/seg_arm_dagger): the game leaves it carried, not worn, and
            # on v0.0.76-dev3 a Rat (reference 374310) on leg 6 (map vf0930, cell -1,-6, local -402 2727 102) was
            # fought bare-handed, 0 health dealt in 300 s; the chains of segments below take it with the opening's
            # stages
            {'id': 'armdagger', 'kind': 'use', 'how': 'equip', 'item': 'chargen dagger',
             'master': 'WEAP "chargen dagger" (reference 119577, the census office\'s back room, taken in rung 0\'s '
                       'stage dagger), script CharGenDagger: its box asks the player to equip it and nothing puts it '
                       'on; put on with the inventory window\'s own keys and readied'},
            # every leg walked, none teleported (walk_from 1): the signposts by the run key over the open world's map
            # borders, the door and Caius by the walk (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75; the same road as
            # tests/macros/routes/walk_seyda_to_balmora)
            {'id': 'road', 'kind': 'road', 'legs': 9, 'walk_from': 1},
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
# OPENING-PLAYED-FROM-RESTART-75: rung 0 of the main quest, from a new game's very start (dbg completegamerestart:
# every reset New Game makes, then the prison ship) through the ship, the pier, the character windows (chargen stages,
# dbg charactermenu with the windows' own keys), the census office and its door, kept over a quicksave that is the
# waypoint save seyda_released. Its words (the name, race, class and birthsign) are the run's: the chargen stages read
# them from the done lines. The opening's maps are its own (prison, seyda, census), not the room table's; the
# courtyard is a door arrival in Seyda Neen's map (seyda), drawn with its own frame model (maps/sncourt).
QUESTS['quests/main/opening_restart_to_seyda'] = {
    'title': 'the main quest\'s rung 0: a new game from its very start through the opening to Sellus Gravius\'s '
             'orders (A1_1_FindSpymaster 1) and out of the census office',
    'stages': (
        {'id': 'start', 'kind': 'start',
         'lines': ((r'^dbg completegamerestart: new game started \(', 'the new game from its very start '
                                                                       '(dbg completegamerestart)'),
                   (r'^Ship intro started: ', 'the prison ship\'s opening started')),
         'state': ((r'^assert map prison$', 'the prison ship\'s map'),
                   (r'^assert journal A1_1_FindSpymaster = 0$', 'the journal A1_1_FindSpymaster not begun')),
         'master': 'a new game: the prison ship, the opening\'s CharGen scripts at their start'},
        {'id': 'name', 'kind': 'chargen', 'windows': ('name', 'ok'),
         'lines': ((r'^Intro speech: chargenwalk1\b', 'the ship guard\'s line before his movement hint'),)},
        {'id': 'hatch', 'kind': 'road', 'legs': 1},
        {'id': 'race', 'kind': 'chargen', 'windows': ('race',),
         'lines': ((r'^Intro speech: chargendock1\b', 'the dock guard\'s greeting'),)},
        {'id': 'office', 'kind': 'road', 'legs': 1},
        {'id': 'register', 'kind': 'chargen', 'windows': ('class', 'sign', 'review')},
        # QUEST-VERDICT-RING-STAGE-MESSAGE-BOX-76: the three things the opening takes are judged by what their own
        # scripts do in the master (read from Morrowind.esm, SCPT CharGenStatsSheet, CharGenDagger, CharGenFatigueBarrel
        # and CharGen_ring_keley), each effect after the use itself (spec 'after_use'); up to v0.0.76-dev3 the papers
        # and the dagger had no effects (the dagger's master line said it had no script) and the ring wanted the use's
        # outcome "item taken" alone, while the barrel's use is the opening's own rule (engine/aga/src/aw_opening.c
        # AW_OpeningUse, AW_CourtyardTakeRing: the ring taken at the use, no strip of the barrel's things), whose outcome
        # is the ring's own script's message box (the v0.0.76-dev2 run: "interact: done: message box: chargen barrel
        # fatigue (reference 172851)" after "Event: Item added (id: ring_keley, count 1, now 1)" and CharGen_ring_keley's
        # box; map seyda, Exterior, cell -2,-9, local 112 -70 56, facing N 017, tilt 46)
        {'id': 'papers', 'kind': 'take', 'item': 'chargen statssheet', 'map': 'census', 'outcome': 'book opened',
         'after_use': True,
         'effects': ((r'^reader: take: done: "[^"]*" \(chargen statssheet, reference 172859\) taken$',
                      'the papers taken with the reader\'s Take (dbg reader take)'),
                     (r'^Event: Item added \(id: chargen statssheet, count 1\b', 'the papers carried'),
                     (r'^Event: Message box \(by (?:global )?script CharGenStatsSheet\b',
                      'CharGenStatsSheet\'s box once they are carried (OnPCAdd: the inventory menu\'s MessageBox)')),
         'journal': None,
         'master': 'BOOK "chargen statssheet" (reference 172859, the release papers on the census office\'s table), '
                   'script CharGenStatsSheet: OnActivate: Activate (the papers open where they lie) and '
                   'EnableInventoryMenu; OnPCAdd (taken with the reader\'s Take): MessageBox "You now have an Inventory '
                   'Menu ...", EnablePlayerFighting, EnablePlayerMagic, then one box more'},
        {'id': 'hall', 'kind': 'road', 'legs': 1},
        {'id': 'dagger', 'kind': 'take', 'item': 'chargen dagger', 'map': 'census', 'after_use': True,
         'effects': ((r'^Event: Message box \(by (?:global )?script CharGenDagger\b',
                      'CharGenDagger\'s box at the use (OnActivate: its MessageBox, then Activate)'),
                     (r'^Event: Item added \(id: chargen dagger, count 1\b', 'the dagger carried: the script\'s Activate')),
         'journal': None,
         'master': 'WEAP "chargen dagger" (reference 119577, the back room\'s table), script CharGenDagger: OnActivate '
                   'while CharGenState is not -1: MessageBox "Equip the dagger ..." once, then Activate (the dagger '
                   'taken); OnPCEquip: the box about readying it'},
        {'id': 'yard', 'kind': 'road', 'legs': 1},
        {'id': 'ring', 'kind': 'take', 'item': 'ring_keley', 'map': 'seyda', 'outcome': ('item taken', 'message box'),
         'after_use': True,
         'effects': ((r'^Event: Item added \(id: ring_keley, count 1\b', 'the ring carried'),
                     (r'^Event: Message box \(by (?:global )?script CharGen_ring_keley\b',
                      'CharGen_ring_keley\'s box once it is carried (OnPCAdd: EnableMagicMenu, its MessageBox)')),
         'journal': None,
         'master': 'CONT "chargen barrel fatigue" (reference 172851, the courtyard barrel), script CharGenFatigueBarrel '
                   '(within 400 of the player: EnableMapMenu, its MessageBox, EnablePlayerJumping, EnablePlayerFighting, '
                   'EnablePlayerMagic; no OnActivate block), holding CLOT ring_keley (the Engraved Ring of Healing, '
                   'Fargoth\'s) and 2 random_pos; the ring\'s script CharGen_ring_keley: OnPCAdd: EnableMagicMenu and '
                   'its MessageBox "You now have a Magic Menu ...", then two boxes more'},
        {'id': 'captain', 'kind': 'road', 'legs': 1},
        {'id': 'duties', 'kind': 'talk', 'speaker': 'chargen captain', 'map': 'census', 'approach': True,
         'steps': (('topic:morrowind', 'morrowind'), ('topic:duties', 'duties')),
         'effects': ((r'^Event: Item added \(id: bk_a1_1_caiuspackage, count 1\b', 'the package for Caius Cosades '
                                                                              'given'),),
         'journal': ('A1_1_FindSpymaster', 1),
         'master': 'DIAL "duties", speaker chargen captain (Sellus Gravius), the papers carried: Journal '
                   'A1_1_FindSpymaster 1, the package bk_A1_1_CaiusPackage and the directions given, 87 gold'},
        {'id': 'release', 'kind': 'road', 'legs': 1},
        {'id': 'kept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save seyda_released)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A1_1_FindSpymaster\): stage 1 now, active;', 'A1_1_FindSpymaster read back active at 1'))},
        {'id': 'end', 'kind': 'end'},
    ),
}
_OPENING = QUESTS['quests/main/opening_seyda_to_caius']['stages']
# WALK-WEDGED-BALMORA-CAIUS-77 (since v0.0.77): rung 1 played again from a stop on its road (its resumes,
# tests/macros/main-chain.json): from the named save the rung kept there over its load, the road's legs after the stop,
# then the rung's own stages from Caius on. The start reads what the rung read after that load: the journal at 1 and
# the package carried (the stop's own place: map vf0930, cell -1,-7, reference 363568 after leg 5; map vf0940, cell
# -1,-3, reference 363253 after leg 7)
for _name, _save, _legs, _where in (
        ('from_road_pelagiad_to_caius', 'road_pelagiad', 4,
         'the Balmora signpost north-west of Pelagiad (reference 363568) after leg 5'),
        ('from_road_moonmoth_to_caius', 'road_moonmoth', 2,
         'the Balmora signpost of Fort Moonmoth (reference 363253) after leg 7')):
    QUESTS['quests/main/' + _name] = {
        'title': 'the main quest\'s opening from its stop at %s: Report to Caius Cosades (A1_1_FindSpymaster), up to the '
                 'orders to see Hasphat Antabolis (A1_2_AntabolisInformant)' % _where.split(' (')[0],
        'stages': (dict(_OPENING[0], master='the named save %s of quests/main/opening_seyda_to_caius, kept at %s: '
                                            'A1_1_FindSpymaster 1, bk_a1_1_caiuspackage carried' % (_save, _where)),
                   dict(_OPENING[2], legs=_legs)) + _OPENING[3:]}
# The same opening as a chain of segments (MACRO-LIBRARY-73): its stages, then the next rung before the end: the way
# from Caius's house to Hasphat Antabolis in the Balmora Fighters Guild and his favor. The way is walked, every leg
# (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): the door out of Caius's house, the guild's door, Hasphat.
QUESTS['quests/main/opening_chain_to_hasphat'] = {
    'title': 'the main quest\'s opening as segments: Report to Caius Cosades (A1_1_FindSpymaster), the orders to see '
             'Hasphat Antabolis and his favor (A1_2_AntabolisInformant)',
    'stages': (_PRESET_START,) + _OPENING[1:-1] + (
        {'id': 'guild', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'favor', 'kind': 'talk', 'speaker': 'hasphat antabolis', 'map': MAPS['fighters'], 'approach': True,
         'steps': (('topic:favor', 'favor'),),
         'effects': (),
         'journal': ('A1_2_AntabolisInformant', 5),
         'master': 'DIAL "Favor", speaker hasphat antabolis, A1_2_AntabolisInformant 1 or more (the entries before '
                   'it need index 10, the puzzle box carried or an index above 1): INFO 266351095457551500 (Journal '
                   'A1_2_AntabolisInformant 5)'},
        _OPENING[-1]),
}
# The chain one rung further (DBG-PLAYTHROUGH-73): the road into Arkngthand, Cells of Hollow Hand, the puzzle box taken
# there (a take stage: an item whose script moves the quest when it is used) and the journal kept over a quicksave,
# whose save is the waypoint puzzle_box. The road is walked, every leg (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75,
# quests/main/seg_ark_road and seg_ark_hall): out of the Guild of Mages (where the potions are bought), over the map
# borders to the crank of Arkngthand's gate by the waypoint library's route guild_to_arkngthand, the gate opened with it
# and the door behind it used, through the Hall of Centrifuge to the cells (its bandits fought back), the box.
_HASPHAT = QUESTS['quests/main/opening_chain_to_hasphat']['stages']
QUESTS['quests/main/chain_to_puzzle_box'] = {
    'title': 'the main quest as segments from the census office to the Dwemer puzzle box: the opening, Hasphat '
             'Antabolis\'s favor and the box taken in Arkngthand (A1_2_AntabolisInformant 7)',
    'stages': _HASPHAT[:-1] + (
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): the axe and the potions bought with the gold carried (87
        # and Caius's 200), on the way out of Balmora; up to v0.0.74 both given in stage arm
        {'id': 'shoproad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'axebuy', 'kind': 'buy', 'speaker': 'thorek', 'item': 'iron battle axe', 'from_map': 'bmrazorhole',
         'master': 'NPC thorek (reference 67598, Balmora, The Razor Hole), trade services weapons; WEAP iron battle axe '
                   '(reference 56466) on his shelf, owned by him (value 50); no axe lies free on the way'},
        {'id': 'healroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'healbuy', 'kind': 'buy', 'speaker': 'sharn gra-muzgob', 'item': 'p_restore_health_s',
         'from_map': 'bmmages',
         'master': 'NPC sharn gra-muzgob (reference 67617, Balmora, Guild of Mages), trade services potions; her chest '
                   'chest_01_v_potion_h_03 (reference 332054): p_restore_health_s x-5 (value 35, Restore Health 10 for '
                   '5 s)'},
        {'id': 'arm', 'kind': 'use', 'how': 'equip', 'item': 'iron battle axe',
         'master': 'WEAP iron battle axe (two-handed, Axe, value 50), bought in stage axebuy: the weapon the '
                   'character Hors needs for the bandits beside the box (the first run died bare-handed there), put on '
                   'with the inventory window\'s own keys (up to v0.0.74 by the console, console-equip)'},
        {'id': 'ark', 'kind': 'road', 'legs': 5, 'walk_from': 1},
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
        # walked, every leg (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): out of the cells, out of Arkngthand
        # (quests/main/seg_ark_out), the run to the guild's door, the door used, Hasphat
        {'id': 'back', 'kind': 'road', 'legs': 5, 'walk_from': 1},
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
        # walked, every leg (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): the guild's door out, Caius's house door, Caius
        {'id': 'caius', 'kind': 'road', 'legs': 3, 'walk_from': 1},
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
        # walked, every leg (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): Caius's door out, the Mages Guild's street door, Sharn
        {'id': 'mages', 'kind': 'road', 'legs': 3, 'walk_from': 1},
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
# fought). MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): the road to the tomb played (stage tombway, every leg
# walked or run, walk_from 1): the Mages Guild's street door (leg 1), Caius Cosades' house door across Balmora (leg 2),
# then rung 1's signposts the other way over the map borders to the one west of Pelagiad (legs 3 to 7); into Mebestien
# Ence's shop in Pelagiad (stage shoproad), the silver war axe bought (stage axebuy) and equipped (stage tombkit), out
# of the shop and the run to the crossroads east of Seyda Neen (stage crossroads). Then the tomb (stage tombroad, every leg on foot, walk_from 1; up to v0.0.74 its leg 1 was a teleport from Balmora): the
# tomb's door outside run to from the crossroads (leg 1), its door used (leg 2) and, inside, the two hinged doors on
# the path grid's route to the skull opened (legs 3 and 4) and the skull reached (leg 5), the undead that come at the
# player fought on the way. The route is the tomb's PGRD (Morrowind.esm): from the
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
               {'id': 'tombway', 'kind': 'road', 'legs': 7, 'walk_from': 1},
               # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): the silver war axe bought in Pelagiad on the road,
               # with the gold carried; up to v0.0.74 it and six Restore Health potions were given in stage tombkit
               {'id': 'shoproad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
               {'id': 'axebuy', 'kind': 'buy', 'speaker': 'mebestian ence', 'item': 'silver war axe',
                'from_map': 'ri17582fcd43',
                'master': 'NPC mebestian ence (reference 368078, Pelagiad, Mebestien Ence: Trader), trade services every '
                          'kind of ware; his chest com_chest_02_v_trader03 (reference 368276): silver war axe x1 (value '
                          '120); no merchant carries one in its own record on the way, and no silver weapon lies free '
                          'there'},
               {'id': 'tombkit', 'kind': 'use', 'how': 'equip', 'item': 'silver war axe',
                'master': 'WEAP silver war axe (one-handed, silver, Axe, value 120), bought in stage axebuy: the '
                          'ancestor ghost resists normal weapons, which a silver axe is not, and Axe is a major skill '
                          'of the Barbarian, while Short Blade (Fireblade) is at 5: a hit chance of -10 against the '
                          'ghost; put on with the inventory window\'s own keys (up to v0.0.74 given and put on by the '
                          'console)'},
               {'id': 'crossroads', 'kind': 'road', 'legs': 2, 'walk_from': 1},
               {'id': 'tombroad', 'kind': 'road', 'legs': 5, 'walk_from': 1, 'foes': TOMB_FOES},
               ) + _SKULL_RUNG[2:],
}
# The rung after it: from the save llevule_skull, the skull back to Sharn gra-Muzgob (errand), her notes on the
# Nerevarine cult, the journal kept over the waypoint save sharn_notes. MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since
# v0.0.75): the road back played, ten legs, every one walked or run (walk_from 1): the tomb's way out (322676), rung 1's
# signposts over the map borders to Balmora, the door of Caius's house, the guild's street door (41147), Sharn.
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
        {'id': 'sharnback', 'kind': 'road', 'legs': 10, 'walk_from': 1},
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
# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): the road to Caius walked, three legs (walk_from 1): the guild's
# street door (41910), the door of his house (32637), Caius.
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
        {'id': 'caiusagain', 'kind': 'road', 'legs': 3, 'walk_from': 1},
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
# Acrobatics trained by the player's own jump key held in place in Caius's house until a level-up is due (train stages,
# quests/main/seg_jump_level; MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, since v0.0.75: up to v0.0.74 two declared visits to the
# stats gym trained Axe at its ring, a teleport, a given axe kit and a spawned mudcrab), each followed by the level-up
# played (levelup stages: a full night in Caius's bed, reference 57329, which has no owner, and the level-up box's coins
# and OK placed with the pointer); then the orders (A1_V_VivecInformants 1, 200 gold, his note bk_A1_V_VivecInformants)
# and the journal kept over the waypoint save vivec_informants.
_JUMPS = ('Acrobatics trained by the player\'s own jump key held in place in Caius\'s house, a try at a time, until dbg '
          'levelup reads the level-up to level %d due')


def _levelup(level):
    """The evidence of a level-up played to LEVEL (engine/aga/src/aw_wait.c debug_report, aw_levelup.c box_ok)."""
    return ((r'^dbg rest: after: .*; the level-up box opened$', 'a full rest that opened the level-up box'),
            (r'^dbg rest: OK \(kind: full gameplay\b', 'the rest by the rest window\'s own code'),
            (r'^Pointer at 258 185 \(window open\b', 'the pointer on the box\'s OK'),
            (r'^Level up: level %d, health \d+/\d+\.$' % level, 'the box\'s OK taken: level %d' % level))


QUESTS['quests/main/from_blades_apprentice_to_vivec_informants'] = {
    'title': 'the main quest from the waypoint save blades_apprentice: level 3 reached (Acrobatics trained by the '
             'player\'s own jumps, each level-up played), then Caius Cosades\'s orders for the Vivec informants '
             '(A1_V_VivecInformants 1)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['caius']), 'the save\'s place, Caius\'s house'),
                   (r'^assert journal A1_4_MuzgobInformant = 55$', 'the journal A1_4_MuzgobInformant at 55'),
                   (r'^waitfor line "Level 1, level progress " timeout [0-9.]+$', 'the character at level 1')),
         'master': 'the waypoint save blades_apprentice of quests/main/from_sharn_notes_to_blades_apprentice: '
                   'A1_4_MuzgobInformant 55, level 1'},
        {'id': 'jumptwo', 'kind': 'train', 'skill': 'Acrobatics', 'what': _JUMPS % 2},
        {'id': 'boxtwo', 'kind': 'levelup', 'level': 2, 'lines': _levelup(2)},
        {'id': 'jumpthree', 'kind': 'train', 'skill': 'Acrobatics', 'what': _JUMPS % 3},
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
# Rung 9, the first of the three Vivec informants (A1_10_MehraMilo): from the save vivec_informants, the way to Mehra
# Milo in the Library of Vivec played (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, since v0.0.75; up to v0.0.74 one teleported
# leg): out of Caius's house and across Balmora to the silt strider (walked), his Travel row and the ride to Vivec with
# its fare paid and the gold read before and after, then from the strider port through the Hall of Wisdom to her
# (walked), her two greetings (greeting stages: the game picks a greeting as the window opens,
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
        {'id': 'portroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'strider', 'kind': 'travel', 'speaker': 'selvil sareloth', 'from_map': 'balmora', 'row': 'Vivec',
         'map': 'vivec_city', 'hours': 4, 'gold': True,
         'master': 'NPC selvil sareloth (reference 270749, cell -3,-3), class Caravaner, AI travel record DODT 32206.9 '
                   '-72222.4 1004.6: Vivec, cell 3,-9, held by the Vivec town map (tools/world_doors.py holder); the '
                   'image\'s travel table: map vivec_city, 18 gold before the barter, 4 hours'},
        {'id': 'library', 'kind': 'road', 'legs': 3, 'walk_from': 1},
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
        {'id': 'thugs', 'kind': 'fight', 'foes': _THUGS, 'by_player': True,
         # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): their gear searched on their bodies, for the sale in
         # Balmora on rung 15 (gearsale of quests/main/from_urshilaku_orders_to_bonebiter_orders)
         'lines': ((r'^dbg npcloot: OK: .*\(reference 217852\) looted ', 'Urven Davor\'s body searched (dbg npcloot)'),
                   (r'^dbg npcloot: OK: .*\(reference 217853\) looted ', 'Ethys Savil\'s body searched (dbg npcloot)'),
                   (r'^dbg npcloot: OK: .*\(reference 217854\) looted ', 'Favel Gobor\'s body searched (dbg npcloot)')),
         'what': 'the three thugs Huleeya\'s answer sets on the player (the fight path: talking them round needs their '
                 'disposition at 60, their "filthy lizard" answer, and the persuasion window has no dbg '
                 'autodialogue step yet), then their gear taken from their bodies',
         'master': 'INFO 23461218033190417363: "Favel Gobor"->ModFight 40, "Urven Davor"->ModFight 40, "Ethys '
                   'Savil"->ModFight 40, then StartCombat Player on each; their NPC_ inventories (no gold): urven davor '
                   'steel shortsword, netch_leather_boiled_cuirass, netch_leather_greaves, netch_leather_boots, cloth '
                   'bracer left and right (and 20 steel throwing knives); ethys savil steel tanto, common_shirt_02_h, '
                   'common_shoes_02, common_pants_02 (and 20 steel throwing stars); favel gobor steel dagger, '
                   'netch_leather_cuirass, netch_leather_boots, common_shirt_02_hh, common_pants_02'},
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
    'title': 'the main quest from the waypoint save huleeya: a copy of Progress of Truth bought from Jobasha, '
             'Addhiranirr met in the St. Olms Underworks, Duvianus '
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
        {'id': 'truthbook', 'kind': 'buy', 'speaker': 'jobasha', 'item': 'bk_progressoftruth', 'from_map': MAPS['jobasha'],
         'master': 'NPC jobasha (reference 218138, Vivec, Jobasha\'s Rare Books), a bookseller (trade services: books); '
                   'BOOK bk_progressoftruth (value 150) on his shelf, reference 218312, owned by him (ANAM jobasha), '
                   'no merchant carrying it in its record or a container; a Barter page offers the things its merchant '
                   'owns in the cell (OpenMW mwgui/tradewindow.cpp getItemsOwnedBy); Caius: buy a copy (INFO '
                   '1629619842882527404)'},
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
# file's order), the way back to Caius in Balmora played (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, since v0.0.75; up to
# v0.0.74 one teleported leg): up out of the St. Olms Underworks and over the canal walkways to Vivec's silt strider
# (walked), his Travel row and the ride to Balmora with its fare paid and the gold read before and after, then across
# Balmora to Caius (walked); the report under orders (50, the rank of Blades Journeyman, 200 gold), and the journal kept
# over the waypoint save caius_report.
QUESTS['quests/main/from_addhiranirr_to_caius_report'] = {
    'title': 'the main quest from the waypoint save addhiranirr: the copy of Progress of Truth carried, the report '
             'on the three Vivec informants to Caius Cosades and the rank of Blades Journeyman (A1_V_VivecInformants 50)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['underworks']), 'the save\'s place, the St. Olms Underworks'),
                   (r'^assert journal A1_6_AddhiranirrInformant = 45$', 'the journal A1_6_AddhiranirrInformant at 45'),
                   (r'^assert item bk_a1_7_huleeyainformant = 1$', 'Huleeya\'s notes bk_a1_7_huleeyainformant carried'),
                   (r'^assert item bk_progressoftruth = 1$', 'the copy of Progress of Truth bought in rung 11 carried'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save addhiranirr of quests/main/from_huleeya_to_addhiranirr: A1_V_VivecInformants 1, '
                   'A1_10_MehraMilo 50, A1_7HuleeyaInformant 50, A1_6_AddhiranirrInformant 45, '
                   'bk_A1_7_HuleeyaInformant and bk_progressoftruth carried, level 3'},
        {'id': 'portway', 'kind': 'road', 'legs': 4, 'walk_from': 1},
        {'id': 'striderback', 'kind': 'travel', 'speaker': 'adondasi sadalvel', 'from_map': 'vivec_city',
         'row': 'Balmora', 'map': 'balmora', 'hours': 4, 'gold': True,
         'master': 'NPC adondasi sadalvel (reference 363340, cell 3,-9), class Caravaner, AI travel record DODT '
                   '-21318.5 -18232.8 1180.8: Balmora, cell -3,-3, held by the Balmora town map (tools/world_doors.py '
                   'holder); the image\'s travel table: map balmora, 19 gold before the barter, 4 hours'},
        {'id': 'caiusreport', 'kind': 'road', 'legs': 2, 'walk_from': 1},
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
# the way to Hassour Zainsubani in the Ald Skar Inn played (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, since v0.0.75; up to
# v0.0.74 one teleported leg): out of Caius's house and across Balmora to the silt strider (walked), his Travel row and
# the ride to Ald-ruhn with its fare paid and the gold read before and after, then over the map border into the town,
# the inn's door and Hassour (walked), his gift customs (20), a book of
# Ashlander poetry he does not own given (a declared prep), the gift taken (32) and his notes (50), and the journal kept
# over the waypoint save zainsubani.
QUESTS['quests/main/from_caius_report_to_zainsubani'] = {
    'title': 'the main quest from the waypoint save caius_report: Caius\'s orders for Hassour Zainsubani, his gift customs '
             'in the Ald Skar Inn, a book of poetry bought from Codus Callonus and given, and his notes (A1_11_ZainsubaniInformant 1, 20, 32 '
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
        {'id': 'portroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'strider', 'kind': 'travel', 'speaker': 'selvil sareloth', 'from_map': 'balmora', 'row': 'Ald-ruhn',
         'map': 'vf0801', 'hours': 4, 'gold': True,
         'master': 'NPC selvil sareloth (reference 270749, cell -3,-3), class Caravaner, AI travel record DODT -17642.6 '
                   '54699.1 2865.9: Ald-ruhn, cell -3,6, on the open world\'s map vf0801 (the v0.0.75-dev2 build\'s '
                   'frame for that cell); 18 gold before the barter, 4 hours'},
        {'id': 'bookshop', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'giftbook', 'kind': 'buy', 'speaker': 'codus callonus', 'item': 'bk_words_of_the_wind',
         'from_map': 'rie9133221ca',
         'master': 'NPC codus callonus (reference 13965, Ald-ruhn, Codus Callonus: Bookseller), a bookseller (trade '
                   'services: books); BOOK bk_words_of_the_wind (value 45) on his shelf, reference 294914, owned by him '
                   '(ANAM codus callonus), no merchant carrying it in its record or a container; a Barter page offers '
                   'the things its merchant owns in the cell (OpenMW mwgui/tradewindow.cpp getItemsOwnedBy)'},
        {'id': 'bookout', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'aldskar', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'customs', 'kind': 'talk', 'speaker': 'hassour zainsubani', 'map': MAPS['ald skar'], 'approach': True,
         'steps': (('topic:business', 'business'), ('choice:1', 'business'),
                   ('link:thoughtful_gift', 'thoughtful gift')),
         'effects': (),
         'journal': ('A1_11_ZainsubaniInformant', 20),
         'master': 'DIAL "business", speaker hassour zainsubani, A1_11_ZainsubaniInformant 1 or more: INFO '
                   '3224919880373231894 (Choice 1 the gift customs), INFO 18391127743166232332 (Choice 1); DIAL '
                   '"thoughtful gift": INFO 3002928192381218202 (Journal 20, Goodbye; the entry before it, INFO '
                   '2507732579268392392, Journal 34, needs disposition 80)'},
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
# Rung 14, the notes to Caius and the Urshilaku orders (A2_1_MeetSulMatuul 1): from the save zainsubani, the way back to
# Caius in Balmora played (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, since v0.0.75; up to v0.0.74 one teleported leg): out of
# the inn and over the map border to Ald-ruhn's silt strider (walked), Navam Veran's Travel row and the ride to Balmora
# with its fare paid and the gold read before and after, then across Balmora to Caius (walked), orders and its three
# Continue choices (a promotion, 200 gold, the decoded package), and the journal kept over the waypoint save
# urshilaku_orders.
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
        {'id': 'portway', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'striderback', 'kind': 'travel', 'speaker': 'navam veran', 'from_map': 'vf0801', 'row': 'Balmora',
         'map': 'balmora', 'hours': 4, 'gold': True,
         'master': 'NPC navam veran (reference 8161, cell -3,6), class Caravaner, AI travel record DODT -21320.7 '
                   '-18233.1 1179.0: Balmora, cell -3,-3, held by the Balmora town map (tools/world_doors.py holder); '
                   '18 gold before the barter, 4 hours'},
        {'id': 'caiusurshilaku', 'kind': 'road', 'legs': 2, 'walk_from': 1},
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
# way to Zabamund played (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, since v0.0.75; up to v0.0.74 one teleported leg): out of
# Caius's house and across Balmora to the silt strider (walked), the ride to Ald-ruhn, Navam Veran walked to and the
# ride to Khuul (each with its fare paid and the gold read before and after), the run east from Khuul over the map
# borders to the camp, Zabamund's yurt door and him (walked), the tribute of 200 gold for his permission (35), the road
# to Sul-Matuul walked through the camp's yurt doors (out of Zabamund's yurt, across the camp's exterior, into the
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
                   # the gold checks hold the purse the main quest's gold ledger carries there at the asked prices
                   # (tests/test_quest_ladder_hortator.py GoldLedgerTests, since v0.0.75): the tribute's 200 and the rides in it
                   (r'^assert item gold_001 >= 425$', 'the 425 gold the ladder carries, the tribute\'s 200 in it'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save urshilaku_orders of quests/main/from_zainsubani_to_urshilaku_orders: '
                   'A2_1_MeetSulMatuul 1, bk_A1_1_PackageDecoded carried, level 3'},
        {'id': 'guildroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'ajirabuy', 'kind': 'buy', 'speaker': 'ajira', 'item': 'p_restore_agility_s', 'from_map': 'bmmages',
         'master': 'NPC ajira (reference 67618, Balmora, Guild of Mages), trade services potions; her chest '
                   'chest_01_v_potion_al_02 (reference 332053): p_restore_agility_s x1 (value 35, Restore Agility 10)'},
        {'id': 'sharnbuy', 'kind': 'buy', 'speaker': 'sharn gra-muzgob', 'item': 'p_restore_agility_s', 'count': 3,
         'from_map': 'bmmages',
         'master': 'NPC sharn gra-muzgob (reference 67617, Balmora, Guild of Mages), trade services potions; her chest '
                   'chest_01_v_potion_h_03 (reference 332054): p_restore_agility_s x-3; no merchant carries Restore '
                   'Agility in its own record'},
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): the gold the rides and the healing of rungs 16 and 18 need,
        # earned on the way to the strider: the thugs' gear of rung 10 and the things no later rung uses, sold to
        # Ra'Virr, whose lower door is on the street between the Guild of Mages and the strider; the cheapest first,
        # since each accepted trade raises his disposition for the rest of the conversation
        {'id': 'traderoad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'gearsale', 'kind': 'sell', 'speaker': 'ra\'virr', 'from_map': 'bmravirr',
         'wares': (('common_shoes_02', 1), ('cloth bracer left', 1), ('cloth bracer right', 1),
                   ('common_pants_02', 2), ('common_shirt_02_h', 1), ('common_shirt_02_hh', 1),
                   ('netch_leather_boots', 2), ('steel dagger', 1), ('netch_leather_greaves', 1), ('steel tanto', 1),
                   ('netch_leather_cuirass', 1), ('netch_leather_boiled_cuirass', 1), ('steel shortsword', 1),
                   ('iron battle axe', 1), ('sc_taldamsscorcher', 2)),
         'master': 'NPC ra\'virr (reference 132059, Balmora, Ra\'Virr: Trader), class Trader Service, trade services '
                   'weapons, armour, clothing, books, magic items and more, 600 gold; sold: the thugs\' gear searched in '
                   'rung 10 (their NPC_ inventories, values 2 to 40), the iron battle axe of rung 2 (value 50; the '
                   'silver war axe of rung 7 replaced it) and the two Scrolls of Taldam\'s Scorcher Sharn gra-Muzgob '
                   'gives for her errand (BOOK sc_taldamsscorcher, value 74), which no rung reads'},
        {'id': 'portroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'strider', 'kind': 'travel', 'speaker': 'selvil sareloth', 'from_map': 'balmora', 'row': 'Ald-ruhn',
         'map': 'vf0801', 'hours': 4, 'gold': True,
         'master': 'NPC selvil sareloth (reference 270749, cell -3,-3), class Caravaner, AI travel record DODT -17642.6 '
                   '54699.1 2865.9: Ald-ruhn, cell -3,6, on the open world\'s map vf0801 (the v0.0.75-dev2 build\'s '
                   'frame for that cell); 18 gold before the barter, 4 hours'},
        {'id': 'navamroad', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'striderkhuul', 'kind': 'travel', 'speaker': 'navam veran', 'from_map': 'vf0801', 'row': 'Khuul',
         'map': 'vf0267', 'hours': 5, 'gold': True,
         'master': 'NPC navam veran (reference 8161, cell -3,6), class Caravaner, AI travel record DODT -65872.7 '
                   '135522.3 1102.0: Khuul, cell -9,16, on the open world\'s map vf0267 (the v0.0.75-dev2 build\'s '
                   'frame for that cell); 23 gold before the barter, 5 hours'},
        {'id': 'zabamund', 'kind': 'road', 'legs': 3, 'walk_from': 1},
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
# a silver war axe and ten Restore Health potions given (declared: the wraith resists normal weapons), the way into
# Urshilaku, Juno Burial walked (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, since v0.0.75; up to v0.0.74 one teleported leg):
# out of the camp, a run over the map borders to the caverns' door, and through Astral, Karma and Laterus Burial with
# their undead fought on the way, the wraith of Sul-Senipul fought and its body searched for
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
        {'id': 'healroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'bowkit', 'kind': 'buy', 'speaker': 'nibani maesa', 'from_map': 'rieaf921f000',
         'wares': (('p_restore_health_c', 3), ('p_restore_health_s', 1)),
         'master': 'NPC nibani maesa (reference 130071, Urshilaku Camp, Wise Woman\'s Yurt), class Wise Woman Service '
                   '(trade services: potions), her record p_restore_health_c x-3 and p_restore_health_s x-1 (values 15 and '
                   '35); the silver war axe the wraith does not resist is carried and equipped from rung 7\'s kit'},
        {'id': 'juno', 'kind': 'road', 'legs': 7, 'walk_from': 1},
        {'id': 'wraith', 'kind': 'fight', 'foes': _WRAITH, 'by_player': True,
         'lines': ((r'^dbg npcloot: OK: .*\(reference 372238\) looted ', 'its body searched (dbg npcloot)'),
                   (r'^Event: Item added \(id: bonebiter_bow_unique, count 1\b', 'the Bonebiter Bow taken')),
         'what': 'the wraith of Sul-Senipul, which carries the bow and attacks on sight',
         'master': 'CREA wraith_sul_senipul (level 10, 200 health, Fight 90; its inventory: bonebiter_bow_unique 1), '
                   'placed in Urshilaku, Juno Burial, reference 372238; WEAP bonebiter_bow_unique is placed nowhere '
                   'else'},
        {'id': 'restorekit', 'kind': 'use', 'item': 'p_restore_agility_s', 'count': 4,
         'master': 'ALCH p_restore_agility_s (Restore Agility 10), the four bought in rung 15, drunk with the inventory '
                   'window\'s own use (DBG-WINDOW-KEYS-75; up to then aw_inventory use, the consume shortcut): the '
                   'wraith casts the bow\'s enchantment, ENCH bonebiter_en, Damage Agility 20 on target, and a '
                   'damaged attribute stays down until it is restored'},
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


# Rung 17, the end of Meet Sul-Matuul (A2_1_MeetSulMatuul 45 to 60): from the save bonebiter, the way back to
# Sul-Matuul walked (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, since v0.0.75; up to v0.0.74 one teleported leg): down through
# Laterus and Karma Burial, up through Astral Burial and out, a run over the map borders to the camp and in by the
# Ashkhan's yurt's door, the bow shown under initiation rite (45, Clanfriend of the Ashlanders), the road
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
        {'id': 'ashkhanback', 'kind': 'road', 'legs': 7, 'walk_from': 1},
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


# Rung 18, the start of the Sixth House Base (A2_2_6thHouse 1, 2, 5 and 7): from the save nibani_test, the way back to
# Caius in Balmora played (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, since v0.0.75; up to v0.0.74 one teleported leg): out of
# the wise woman's yurt, a run west over the map borders to Khuul's silt strider, the rides to Ald-ruhn and on to
# Balmora (each with its fare paid and the gold read before and after), Caius's door and Caius (walked), his very tough
# assignment answered willing but cautious (1, 400 gold), asked again and still cautious (2), asked a third time and
# ready for anything (5, 400 gold), the Sixth House base asked (7), and the journal kept over the waypoint save
# sixth_house_orders.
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
        {'id': 'campout', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'striderald', 'kind': 'travel', 'speaker': 'seldus nerendus', 'from_map': 'vf0267', 'row': 'Ald-ruhn',
         'map': 'vf0801', 'hours': 5, 'gold': True,
         'master': 'NPC seldus nerendus (reference 470783, cell -9,16), class Caravaner, AI travel record DODT -17640.6 '
                   '54698.8 2866.9: Ald-ruhn, cell -3,6, on the open world\'s map vf0801 (the v0.0.75-dev2 build\'s '
                   'frame for that cell); 23 gold before the barter, 5 hours'},
        {'id': 'navamroad', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'striderback', 'kind': 'travel', 'speaker': 'navam veran', 'from_map': 'vf0801', 'row': 'Balmora',
         'map': 'balmora', 'hours': 4, 'gold': True,
         'master': 'NPC navam veran (reference 8161, cell -3,6), class Caravaner, AI travel record DODT -21320.7 '
                   '-18233.1 1179.0: Balmora, cell -3,-3, held by the Balmora town map (tools/world_doors.py holder); '
                   '18 gold before the barter, 4 hours'},
        {'id': 'caiussixth', 'kind': 'road', 'legs': 2, 'walk_from': 1},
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
# Rung 19, Raesa Pullia's report (A2_2_6thHouse 10): from the save sixth_house_orders, the way to Buckmoth Legion Fort
# played (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, since v0.0.75; up to v0.0.74 one teleported leg): Caius's door and across
# Balmora to the silt strider (walked), the ride to Ald-ruhn with its fare paid and the gold read before and after, a
# run over the map borders to the fort's gate, the gate and Raesa Pullia (walked), the Sixth House base asked by the
# link in her first greeting and its Continue, and the journal kept over the waypoint save raesa_report.
QUESTS['quests/main/from_sixth_house_orders_to_raesa_report'] = {
    'title': 'the main quest from the waypoint save sixth_house_orders: Raesa Pullia at Fort Buckmoth on the patrol\'s '
             'one survivor, the cave the locals call Ilunibi near Gnaar Mok and Dagoth Gares (A2_2_6thHouse 10)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['caius']), 'the save\'s place, Caius\'s house'),
                   (r'^assert journal A2_2_6thHouse = 7$', 'the journal A2_2_6thHouse at 7'),
                   (r'^assert item gold_001 >= 846$', 'the 846 gold the ladder carries, the orders\' 800 in it'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save sixth_house_orders of quests/main/from_nibani_test_to_sixth_house_orders: '
                   'A2_2_6thHouse 7, level 3'},
        {'id': 'portroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'strider', 'kind': 'travel', 'speaker': 'selvil sareloth', 'from_map': 'balmora', 'row': 'Ald-ruhn',
         'map': 'vf0801', 'hours': 4, 'gold': True,
         'master': 'NPC selvil sareloth (reference 270749, cell -3,-3), class Caravaner, AI travel record DODT -17642.6 '
                   '54699.1 2865.9: Ald-ruhn, cell -3,6, on the open world\'s map vf0801 (the v0.0.75-dev2 build\'s '
                   'frame for that cell); 18 gold before the barter, 4 hours'},
        {'id': 'buckmoth', 'kind': 'road', 'legs': 3, 'walk_from': 1},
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
# Rung 20, the way to Ilunibi (A2_2_6thHouse holds at 10): from the save raesa_report, the way to the scout Balan in
# Gnaar Mok played (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, since v0.0.75; up to v0.0.74 two teleported legs): out of the
# fort and a run over the map borders to Ald-ruhn's silt strider, the ride to Khuul, a run to Khuul's dock and the ship
# to Gnaar Mok (each with its fare paid and the gold read before and after), the shack's door and Balan (walked), the
# topic Ilunibi (an answer that only marks Khartag Point on the map: index 20 of the quest is set by no entry or script
# of the three masters), out of the shack and a run over the shallows to the cave's door on Khartag Point, and through
# it, and the journal kept over the waypoint save ilunibi_mouth.
QUESTS['quests/main/from_raesa_report_to_ilunibi_mouth'] = {
    'title': 'the main quest from the waypoint save raesa_report: the scout of Gnaar Mok asked about Ilunibi and the '
             'cave entered on Khartag Point (A2_2_6thHouse holds at 10)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['buckmoth']), 'the save\'s place, Buckmoth Legion Fort'),
                   (r'^assert journal A2_2_6thHouse = 10$', 'the journal A2_2_6thHouse at 10'),
                   (r'^assert item gold_001 >= 825$', 'the 825 gold the ladder carries, the orders\' 800 in it, the '
                                                       'strider\'s fare paid'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save raesa_report of quests/main/from_sixth_house_orders_to_raesa_report: '
                   'A2_2_6thHouse 10, level 3'},
        {'id': 'fortout', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'templeroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'healbuy', 'kind': 'buy', 'speaker': 'folvys andalor', 'from_map': 'ri0459bdc228',
         'wares': (('p_restore_health_c', 5), ('p_restore_health_s', 5), ('p_restore_health_q', 2)),
         'master': 'NPC folvys andalor (reference 259847, Ald-ruhn, Temple), class Healer Service (trade services: '
                   'potions), her record p_restore_health_c x5 (value 15: Restore Health 2 points for 5 s) and her chest '
                   'chest_01_v_potion_h_04 (reference 335088): p_restore_health_s x-5, p_restore_health_q x-2 (values '
                   '35 and 80); its p_restore_health_e x-2 (value 175) is left on the page since v0.0.75: the gold of the '
                   'ladder does not reach it'},
        {'id': 'priestbuy', 'kind': 'buy', 'speaker': 'lloros sarano', 'from_map': 'ri0459bdc228',
         'wares': (('p_restore_health_c', 5), ('p_restore_health_b', 5)),
         'master': 'NPC lloros sarano (reference 259849, Ald-ruhn, Temple), class Priest Service (trade services: '
                   'potions), his record p_restore_health_c x-5 and p_restore_health_b x-5 (values 15 and 5)'},
        {'id': 'templeout', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'striderkhuul', 'kind': 'travel', 'speaker': 'navam veran', 'from_map': 'vf0801', 'row': 'Khuul',
         'map': 'vf0267', 'hours': 5, 'gold': True,
         'master': 'NPC navam veran (reference 8161, cell -3,6), class Caravaner, AI travel record DODT -65872.7 '
                   '135522.3 1102.0: Khuul, cell -9,16, on the open world\'s map vf0267 (the v0.0.75-dev2 build\'s '
                   'frame for that cell); 23 gold before the barter, 5 hours'},
        {'id': 'khuulport', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'ship', 'kind': 'travel', 'speaker': 'talmeni drethan', 'from_map': 'vf0271', 'row': 'Gnaar Mok',
         'map': 'vf0322', 'hours': 7, 'gold': True,
         'master': 'NPC talmeni drethan (reference 470782, cell -9,17), class Shipmaster, AI travel record DODT '
                   '-58679.2 26485.9 190.1: Gnaar Mok, cell -8,3, on the open world\'s map vf0322 (the v0.0.75-dev2 '
                   'build\'s frame for that cell); 29 gold before the barter, 7 hours'},
        {'id': 'gnaarmok', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'scout', 'kind': 'talk', 'speaker': 'balan', 'map': MAPS['druegh'], 'approach': True,
         'steps': (('topic:ilunibi', 'ilunibi'),),
         'effects': (),
         'journal': None, 'holds': ('A2_2_6thHouse', 10),
         'master': 'DIAL "Ilunibi" in a Gnaar Mok cell: INFO 224505250272879331 (PcSneak 30 or more, disposition 30), '
                   'INFO 54083088479877367 (disposition 50), INFO 20013219441605812658 (class Scout, disposition '
                   '30); each ShowMap "Khartag Point", no Journal (index 20 has no setter in the three masters)'},
        {'id': 'ilunibi', 'kind': 'road', 'legs': 3, 'walk_from': 1},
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
# Rung 23, the corprus cure orders (A2_3_CorprusCure 1 and 5): from the save dagoth_gares, the way back to Caius in
# Balmora played (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, since v0.0.75; up to v0.0.74 one teleported leg): up through the
# caves of Ilunibi door by door and out, over the shallows to Gnaar Mok's dock, the ship to Khuul, the striders to
# Ald-ruhn and on to Balmora (each with its fare paid and the gold read before and after), Caius's door and Caius
# (walked), his orders with A2_2_6thHouse at 50 (two Continues: the promotion to Traveller,
# the Dwemer artifact, 1000 gold and three Levitation potions, 1), Tel Fyr asked by its link (5), and the journal kept
# over the waypoint save corprus_orders.
QUESTS['quests/main/from_dagoth_gares_to_corprus_orders'] = {
    'title': 'the main quest from the waypoint save dagoth_gares: Caius Cosades\'s report on Dagoth Gares, the promotion '
             'to Traveller and the corprus cure orders, Tel Fyr marked (A2_3_CorprusCure 1 and 5)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['rattle']), 'the save\'s place, Ilunibi, Soul\'s Rattle'),
                   (r'^assert journal A2_2_6thHouse = 50$', 'the journal A2_2_6thHouse at 50'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save dagoth_gares of quests/main/from_souls_rattle_to_dagoth_gares: A2_2_6thHouse 50, '
                   'corprus given, level 3'},
        {'id': 'caveout', 'kind': 'road', 'legs': 5, 'walk_from': 1},
        {'id': 'shipkhuul', 'kind': 'travel', 'speaker': 'valveli arelas', 'from_map': 'vf0322', 'row': 'Khuul',
         'map': 'vf0271', 'hours': 7, 'gold': True,
         'master': 'NPC valveli arelas (reference 270750, cell -8,3), class Shipmaster, AI travel record DODT -69428.8 '
                   '142115.7 195.1: Khuul, cell -9,17, on the open world\'s map vf0271 (the v0.0.75-dev2 build\'s '
                   'frame for that cell); 29 gold before the barter, 7 hours'},
        {'id': 'khuulport', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'striderald', 'kind': 'travel', 'speaker': 'seldus nerendus', 'from_map': 'vf0267', 'row': 'Ald-ruhn',
         'map': 'vf0801', 'hours': 5, 'gold': True,
         'master': 'NPC seldus nerendus (reference 470783, cell -9,16), class Caravaner, AI travel record DODT -17640.6 '
                   '54698.8 2866.9: Ald-ruhn, cell -3,6, on the open world\'s map vf0801 (the v0.0.75-dev2 build\'s '
                   'frame for that cell); 23 gold before the barter, 5 hours'},
        {'id': 'navamroad', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'striderback', 'kind': 'travel', 'speaker': 'navam veran', 'from_map': 'vf0801', 'row': 'Balmora',
         'map': 'balmora', 'hours': 4, 'gold': True,
         'master': 'NPC navam veran (reference 8161, cell -3,6), class Caravaner, AI travel record DODT -21320.7 '
                   '-18233.1 1179.0: Balmora, cell -3,-3, held by the Balmora town map (tools/world_doors.py holder); '
                   '18 gold before the barter, 4 hours'},
        {'id': 'caiuscure', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        # QUEST-VERDICT-POTIONS-ASSUME-EMPTY-75: Caius's three Quality Levitation potions are given here; the played
        # route drinks one at each of rungs 24, 25 and 26 (seg_divayth_fyr 3 -> 2, from_divayth_fyr_to_yagrum_boots
        # 2 -> 1, seg_divayth_potion 1 -> 0), so the count at rung 28's start (the save caius_recalled) is exactly 0. A
        # chain that teleports past any of those three keeps a potion: the v0.0.75-dev2 chain did, and rung 28 on the
        # v0.0.75-dev11 image started with 3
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
# Rung 24, Divayth Fyr (A2_3_CorprusCure 15, 20 and 25): from the save corprus_orders, the way to the Hall of Fyr at Tel
# Fyr played (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, since v0.0.75; up to v0.0.74 one teleported leg): Caius's door, the
# Mages Guild's door and its guide (walked), her Travel row to Sadrith Mora with its fare paid and the gold read before
# and after, out of Wolverine Hall, a swim over Zafirbel Bay to Tel Fyr's door, the Onyx Hall's door, then one of
# Caius's Levitation potions drunk and the flight up to Divayth Fyr's floor, the Dwemer artifact given when his greeting
# asks about it (15), corprus disease asked (20), the Nerevarine prophecies explained and its Continue (25: the potion
# offered for Yagrum Bagarn's boots), and the journal kept over the waypoint save divayth_fyr.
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
        {'id': 'guildroad', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'guide', 'kind': 'travel', 'speaker': 'masalinie merian', 'from_map': 'bmmages',
         'row': 'Sadrith Mora, Wolverine Hall: Mage\'s Guild', 'map': 'rib0a7ba650e', 'hours': 0, 'gold': True,
         'master': 'NPC masalinie merian (reference 67615, Balmora, Guild of Mages), class Guild Guide, AI travel '
                   'record DODT -30.3 212.1 158.2 in Sadrith Mora, Wolverine Hall: Mage\'s Guild; 10 gold before the '
                   'barter, 0 hours'},
        # 7 legs since v0.0.75-dev13: out of Wolverine Hall by its Imperial Shrine's two doors and the land, not by the
        # dock a swimmer cannot climb (GOTO-POINT-COUNTED-WHILE-BLOCKED-75; the macro's comment at its leg 2)
        {'id': 'fyrroad', 'kind': 'road', 'legs': 7, 'walk_from': 1},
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
# Rung 25, Yagrum Bagarn's boots (A2_3_CorprusCure 40, A2_3_Corprus_Vistha 1): from the save divayth_fyr, down from the
# Hall of Fyr through the Onyx Hall to the Corprusarium (the first door reached by a flight from Divayth Fyr's upper
# floor, which the path grid does not join to the floor  the door: the second of Caius's Levitation potions drunk; the
# second walked), Vistha-Kai's warning (her greeting), the Corprusarium walked down to its Bowels and to Yagrum Bagarn,
# his boots asked for by the link in his greeting, the journal kept over the waypoint save yagrum_boots. No inmate is
# fought (spared: Divayth Fyr's greetings for a dead inmate lower his disposition below what his potion needs).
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
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: leg 1, from Divayth Fyr's floor down to the Onyx Hall's door, is a flight by
        # the player's own Levitate (one of Caius's potions drunk): the Hall of Fyr's two floors are joined only by
        # levitation (since v0.0.75; up to v0.0.74 the teleport fallback)
        {'id': 'tower', 'kind': 'road', 'legs': 2, 'walk_from': 1, 'spared': CORPRUSARIUM_SPARED},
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
# Corprusarium's three doors, walked, no inmate fought (spared), Divayth Fyr reached on his upper floor by a flight (the
# last of Caius's Levitation potions drunk), the boots given and his potion taken there, two Continues, the journal kept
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
        {'id': 'upstairs', 'kind': 'road', 'legs': 1, 'walk_from': 1},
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
# Rung 27, Caius Cosades recalled (A2_4_MiloCaiusGone 5, A2_4_MiloGone 1): from the save corprus_cured, the way back to
# Caius in Balmora played (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, since v0.0.75; up to v0.0.74 one teleported leg): a drop
# from Divayth Fyr's floor to the door, out of the tower, a swim over Zafirbel Bay to Wolverine Hall, its Mages Guild's
# guide to Balmora with her fare paid and the gold read before and after, out of the guild and to Caius (walked), the
# promotion to Operative asked by its link in his greeting (his gold, clothes and ring), his last orders (Mehra Milo and
# the lost prophecies, the rank raised), and the journal kept over the waypoint save caius_recalled.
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
        {'id': 'towerout', 'kind': 'road', 'legs': 6, 'walk_from': 1},
        {'id': 'guideroad', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'guideback', 'kind': 'travel', 'speaker': 'iniel', 'from_map': 'rib0a7ba650e',
         'row': 'Balmora, Guild of Mages', 'map': 'bmmages', 'hours': 0, 'gold': True,
         'master': 'NPC iniel (reference 385404, Sadrith Mora, Wolverine Hall: Mage\'s Guild), class Guild Guide, its '
                   'travel record DODT -755.9 -1002.7 -644.6 in Balmora, Guild of Mages; 10 gold before the barter, '
                   '0 hours'},
        {'id': 'caiusback', 'kind': 'road', 'legs': 3, 'walk_from': 1},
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
# MSQ-ALT-ROUTE-DIVINE-INTERVENTION-75: rung 27's way back by Divine Intervention, a variant of the rung over the same
# saves (tests/macros/main-chain.json): Caius's Scroll of Divine Intervention cast on Divayth Fyr's floor, read first
# by where it leads (from the Hall of Fyr the nearest DivineMarker is Wolverine Hall's, reference 270723, cell 18,3:
# tools/intervention_markers.py) and by the scripts' leave to teleport; from the marker the rung's own last three legs
# to the hall's Mages Guild; the guild guide as in the rung; the scroll bought again from Galbedir in the Balmora Guild
# of Mages (rung 29 counts on the one the save carries), the gold read before and after; then Caius as in the rung.
# Spec 'variant_of' names the rung: the chart counts the rung's journals by the rung alone and shows the variant as a
# check of its row (tools/macro_library.py chart_cover).
_RECALLED_STAGES = QUESTS['quests/main/from_corprus_cured_to_caius_recalled']['stages']
QUESTS['quests/main/from_corprus_cured_to_caius_recalled_divine'] = {
    'title': 'the main quest from the waypoint save corprus_cured, rung 27 by Divine Intervention: out of Tel Fyr by '
             'Caius\'s scroll to Wolverine Hall, the scroll bought again in Balmora, then Caius recalled as in the '
             'rung (A2_4_MiloCaiusGone 5, A2_4_MiloGone 1)',
    'variant_of': 'quests/main/from_corprus_cured_to_caius_recalled',
    'stages': (
        _RECALLED_STAGES[0],
        {'id': 'divine', 'kind': 'cast', 'item': 'sc_divineintervention', 'name': 'Scroll of Divine Intervention',
         'map': MAPS['telfyr'], 'to': 'vf2380',
         'lines': ((r'^Teleporting allowed by the scripts\. ', 'the scripts allow teleporting (dbg mark spell)'),
                   (r'^Divine Intervention from .*\(marker 270723, ', 'Divine Intervention leads to Wolverine Hall\'s '
                                                                       'DivineMarker 270723 (dbg mark spell)')),
         'master': 'BOOK sc_divineintervention (Scroll of Divine Intervention, Cast Once, Self Divine Intervention, '
                   'value 63), Caius\'s gift at the promotion to Blades apprentice; from Tower of Tel Fyr, Hall of Fyr '
                   'the door search (OpenMW worldimp.cpp 3176-3230) leads through the Onyx Hall outdoors to grid cell '
                   '15,1, and the nearest ring of exterior DivineMarkers (3232-3300) holds Wolverine Hall\'s, '
                   'reference 270723, cell 18,3, at 148881.7 28453.8 1495.2: ring 6, the next Ebonheart\'s on ring 28 '
                   '(tools/intervention_markers.py show, Morrowind.esm, Tribunal.esm and Bloodmoon.esm)'},
        {'id': 'shrineroad', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        _RECALLED_STAGES[2],
        _RECALLED_STAGES[3],
        {'id': 'scrollbuy', 'kind': 'buy', 'speaker': 'galbedir', 'from_map': 'bmmages',
         'wares': (('sc_divineintervention', 1),), 'merchant_gold': 900,
         'master': 'NPC galbedir (reference 67621, Balmora, Guild of Mages), class Enchanter Service, gold 900, his '
                   'record sc_divineintervention x-2 (restocking; value 63): rung 29 needs two Scrolls of Divine '
                   'Intervention, rung 28 buys the second, so the one cast at Tel Fyr is bought again'},
    ) + tuple(_RECALLED_STAGES[4:]),
}
# an Open spell's notice on a lock it opened (GMST sMagicOpenSuccess; rungs 28 and 29)
_UNLOCKED = (r'^Event: Message box notice \(by [^;]*; no buttons, a timed notice; at .*; text: Your spell has unlocked '
             r'its target\.\)$')
# Rung 28, Mehra Milo's note and the Ministry's key (A2_4_MiloGone 10 and 15): from the save caius_recalled, one Open
# scroll given (declared: her door's key is disabled for the whole game), the road to her door in Vivec's Hall of
# Wisdom (from Balmora to the Hall's door in the Temple canton the teleport fallback, declared: it needs a silt strider
# ride; then through the Hall, walked), the scroll read at its lock once no one would see the trespass, her
# quarters by that door (walked), her note to Amaya read where it lies (10) and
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
                   (r'^assert item p_levitation_q = 0$', 'none of Caius\'s three Levitation potions left: one drunk at '
                    'each of rungs 24, 25 and 26 (QUEST-VERDICT-POTIONS-ASSUME-EMPTY-75)'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save caius_recalled of quests/main/from_corprus_cured_to_caius_recalled: '
                   'A2_4_MiloGone 1, A2_4_MiloCaiusGone 5, no p_levitation_q, level 3'},
        {'id': 'templeroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'templescroll', 'kind': 'buy', 'speaker': 'ilen faveran', 'item': 'sc_ondusisunhinging',
         'from_map': 'bmtemple',
         'master': 'NPC ilen faveran (reference 259837, Balmora, Temple), class Enchanter Service, her record '
                   'sc_ondusisunhinging x-1 (value 73): the third Open scroll the Ministry needs'},
        {'id': 'guildroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'scrollbuy', 'kind': 'buy', 'speaker': 'galbedir', 'from_map': 'bmmages',
         'wares': (('sc_ondusisunhinging', 2), ('sc_divineintervention', 1)),
         'master': 'NPC galbedir (reference 67621, Balmora, Guild of Mages), class Enchanter Service, his record '
                   'sc_ondusisunhinging x-2 (Scroll of Ondusi\'s Unhinging, Touch Open 40 to 60, value 73) and '
                   'sc_divineintervention x-2 (value 63): Mehra Milo\'s door is locked (20) and its key, key_Private '
                   'Quarters (reference 482632), is disabled for the whole game'},
        {'id': 'alchemistroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'invisbuy', 'kind': 'buy', 'speaker': 'nalcarya of white haven', 'from_map': 'bmnalcarya',
         'wares': (('p_invisibility_e', 1), ('p_invisibility_s', 1)),
         'master': 'NPC nalcarya of white haven (reference 132148, Balmora, Nalcarya of White Haven: Fine Alchemist), '
                   'trade services potions; ALCH p_invisibility_e (value 175, Invisibility 60 s) on her shelf, reference '
                   '290534, and p_invisibility_s (value 35, 30 s) in her chest chest_01_v_potion_al_04, reference '
                   '332063, both hers; no merchant carries Invisibility in its own record'},
        {'id': 'portroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'strider', 'kind': 'travel', 'speaker': 'selvil sareloth', 'from_map': 'balmora', 'row': 'Vivec',
         'map': 'vivec_city', 'hours': 4, 'gold': True,
         'master': 'NPC selvil sareloth (reference 270749, cell -3,-3), class Caravaner, AI travel record DODT: Vivec, '
                   'cell 3,-9, 18 gold, 4 hours'},
        {'id': 'wisdomroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'quartersopen', 'kind': 'cast', 'item': 'sc_ondusisunhinging', 'name': 'Scroll of Ondusi\'s Unhinging',
         'map': MAPS['wisdom'],
         'lines': ((_UNLOCKED, 'Mehra Milo\'s door unlocked, the game\'s notice (GMST sMagicOpenSuccess)'),
                   (r'^Watch \(no theft\): from ordinator wander here \d+ NPCs in the alarm radius, 0 would see it$',
                    'the witness test of a crime against the lock\'s owner named no one first')),
         'master': 'DOOR in_velothismall_ndoor_01 (reference 482765, Vivec, Hall of Wisdom, to Milo\'s Quarters), lock 20, '
                   'owner ordinator wander (an owned lock opened where someone sees it is a trespass), key '
                   'key_Private Quarters (disabled by Startup); BOOK sc_ondusisunhinging, Cast Once, Touch Open 40 to 60'},
        {'id': 'quarters', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'note', 'kind': 'take', 'item': 'bk_notetoamaya', 'map': MAPS['miloquarters'], 'outcome': 'book opened',
         'effects': ((r'^reader: take: done: "[^"]*" \(bk_notetoamaya, reference 470785\) taken$',
                      'the note taken with the reader\'s Take (dbg reader take)'),
                     (r'^Event: Item added \(id: bk_notetoamaya, count 1\b', 'the note carried')),
         'journal': ('A2_4_MiloGone', 10),
         'master': 'BOOK bk_NoteToAmaya (reference 470785, Vivec, Milo\'s Quarters, on the dresser), no owner, script '
                   'AmayaJournal: OnActivate: Journal A2_4_MiloGone 10, Activate (the note opens in the reader); '
                   'Caius\'s orders enabled it (rung 27)'},
        # QUEST-VERDICT-POTIONS-ASSUME-EMPTY-75: the potions judged by the counts the run reads, before the first take and
        # after the second (spec 'counted', Verdict.counted_takes), never by a count the save is assumed to hold. Up to
        # v0.0.75-dev11 the stage looked for the Event line "count 1, now 2", which assumed none was carried: that
        # image's run loaded a save carrying 3 (see the start's exact 0), took both potions (now 4, now 5), and the
        # verdict failed this stage, hiding the real stop at the ascent's flight (no route); a save carrying 1 with only
        # one potion taken would have passed it. The ascent's drink is one fewer than the takes left (spec 'drink',
        # Verdict.drink_read)
        {'id': 'potions', 'kind': 'take', 'item': 'p_levitation_q', 'map': MAPS['miloquarters'],
         'effects': ((r'^Event: Item added \(id: p_levitation_q, count 1, now \d+\)', 'a potion carried'),),
         'counted': (470814, 470815),
         'journal': None,
         'master': 'ALCH P_Levitation_Q (references 470814 and 470815, Vivec, Milo\'s Quarters, beside the note), no '
                   'owner, no script: taken as any item; the Ministry of Truth is reached by levitation'},
        {'id': 'hallout', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'ascent', 'kind': 'road', 'legs': 1, 'walk_from': 1, 'drink': 'p_levitation_q'},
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
# (A2_4_MiloGone 22), the way up to the head of the path (three legs by the run key since v0.0.75, along the water to
# the island's west shore, up the slope over the map border from cell 19,-5 into 19,-4, to the plateau's edge; the
# island has no path grid; up to v0.0.74 one leg of the teleport fallback), the rests
# by the rest window's own rules until the hour before dawn and the clock to dawn, when the portal's shield turns open
# (HolamayanCover), and the portal's door used while it stands open. The walk to Blatta Hateria leaves Ebonheart's path
# grid where it is not joined to the docks' (the last stretch straight; up to v0.0.74 the teleport fallback).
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
        {'id': 'docks', 'kind': 'road', 'legs': 1, 'walk_from': 1},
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
         'row': 'Azura\'s Coast Region', 'map': 'vf2419', 'hours': 9, 'gold': True,
         'master': 'NPC Blatta Hateria (reference 294907, cell 2,-13), AI travel record DODT 160255 -36135 168: the dock '
                   'of Holamayan\'s island, cell 19,-5 of Azura\'s Coast Region; the image\'s travel table: map vf2419, '
                   '38 gold before the barter, 9 hours'},
        {'id': 'vevrana', 'kind': 'talk', 'speaker': 'vevrana aryon', 'map': 'vf2419', 'approach': True,
         'greeting': True, 'steps': (), 'effects': (),
         'journal': ('A2_4_MiloGone', 22),
         'master': 'DIAL "Greeting 5", speaker vevrana aryon, A2_4_MiloGone 20 or more (the entries before it need 25): '
                   'INFO 21850285342544813140 (the stone pathway north from the docks, the portal that opens at dusk and '
                   'dawn only; Journal A2_4_MiloGone 22)'},
        {'id': 'path', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'twilight', 'kind': 'hours', 'map': 'vf2420', 'until': '6 a.m.', 'clock': '07:00',
         'holds': ('A2_4_MiloGone', 22),
         'place': 'the head of the path below the portal\'s shield, cell 19,-4 \'Holamayan\'',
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
# the rest window's own Wait), down to Vevrana Aryon on the dock (four legs by the run key since v0.0.75, rung 30's way
# up run back: the plateau's edge, the slope, over the map border to the west shore, along the water; no path grid on
# the island; up to v0.0.74 the teleport fallback), her return to Vivec answered Yes, and her boat to Ebonheart by her
# Travel service.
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
        {'id': 'dock', 'kind': 'road', 'legs': 4, 'walk_from': 1},
        {'id': 'vevrana', 'kind': 'talk', 'speaker': 'vevrana aryon', 'map': 'vf2419', 'approach': True,
         'steps': (('link:return_to_vivec', 'return to vivec'), ('choice:1', 'return to vivec')),
         'effects': (), 'holds': ('A2_4_MiloGone', 50),
         'master': 'Greeting 5, speaker vevrana aryon, A2_4_MiloGone 25 or more: INFO 59291551081310749 (names "return '
                   'to Vivec"); DIAL "return to Vivec", A2_4_MiloGone 20 or more: INFO 4809240791970322821 (Choice "Yes" '
                   '1 "Not Yet" 2), then Choice 1: INFO 2799136892859529576 (no journal index)'},
        {'id': 'boat', 'kind': 'travel', 'speaker': 'vevrana aryon', 'row': 'Ebonheart', 'map': 'vivec_city',
         'hours': 9, 'gold': True,
         'master': 'NPC vevrana aryon (reference 295992, cell 19,-5), AI travel record DODT 20426 -101409 163: Ebonheart, '
                   'cell 2,-13 of the Ascadian Isles Region; the image\'s travel table: map vivec_city, 38 gold before '
                   'the barter, 9 hours'},
        {'id': 'backkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save ebonheart_back)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_4_MiloGone\): stage 50 now, active;', 'A2_4_MiloGone read back active at 50'))},
        _HASPHAT[-1]),
}
# Rung 33 (Morrowind.esm): from Ebonheart up to the Foreign Quarter of Vivec (since v0.0.75 two runs to the start of
# Vivec's path grid and the walk up to the canton's top, never a teleport; up to v0.0.74 the teleport fallback, as
# Vivec's path grid joins neither Ebonheart nor the docks to the canton's top), across its Plaza to the Mages Guild
# (walked), the guild guide's Travel service to the Mages Guild of Ald-ruhn, out of that hall (walked), a run to the
# caravaner over the map border into the next cell's frame (since v0.0.75), his silt strider to Khuul by his Travel
# service, a run from Khuul over the open world's map borders to the Wise Woman's yurt of the Urshilaku camp and its
# door (since v0.0.75), and
# the lost prophecies told to Nibani Maesa by the link in her greeting: A2_6_Incarnate 1, The Path of the Incarnate.
QUESTS['quests/main/from_ebonheart_back_to_prophecies_told'] = {
    'title': 'the main quest from the waypoint save ebonheart_back: the guild guide of Vivec to Ald-ruhn and the silt '
             'strider to Khuul by their Travel services, the Urshilaku camp, and Nibani Maesa told of the lost '
             'prophecies (A2_6_Incarnate 1)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map vivec_city$', 'the save\'s place, at Ebonheart by the docks'),
                   (r'^assert journal A2_4_MiloGone = 50$', 'the journal A2_4_MiloGone at 50'),
                   (r'^assert item bk_thelostprophecy = 1$', 'The Lost Prophecy carried'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the waypoint save ebonheart_back of quests/main/from_prophecies_to_ebonheart_back: A2_4_MiloGone '
                   '50, the three copies Gilvas Barelo gave carried, at Ebonheart'},
        {'id': 'canton', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'plaza', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'guide', 'kind': 'travel', 'speaker': 'flacassia fauseius', 'from_map': MAPS['vivec mages'],
         'row': 'Ald-ruhn, Guild of Mages', 'map': MAPS['aldruhn mages'], 'hours': 0, 'gold': True,
         'master': 'NPC flacassia fauseius (reference 214969, Vivec, Guild of Mages), class Guild Guide, AI travel '
                   'record DODT 2597 -509 -264 in Ald-ruhn, Guild of Mages; Greeting 7: INFO 785113791011226478 (no '
                   'topic, no result); the image\'s travel table: map ride87a1e2dc, 10 gold before the barter, 0 hours'},
        {'id': 'guildexit', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'port', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'strider', 'kind': 'travel', 'speaker': 'navam veran', 'from_map': 'vf0801', 'row': 'Khuul',
         'map': 'vf0267', 'hours': 5, 'gold': True,
         'master': 'NPC navam veran (reference 8161, cell -3,6), class Caravaner, AI travel record DODT -65873 135522 '
                   '1102: Khuul, cell -9,16; Greeting 9: INFO 556564682548813776 (no result); the image\'s travel '
                   'table: map vf0267, 23 gold before the barter, 5 hours'},
        {'id': 'camp', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'nibani', 'kind': 'talk', 'speaker': 'nibani maesa', 'map': MAPS['wise woman'], 'approach': True,
         'steps': (('link:lost_prophecies', 'lost prophecies'),),
         'effects': ((r'^Event: Reputation changed \(now \d+, was \d+\)',
                      'the reputation raised: player->modReputation 1'),),
         'journal': ('A2_6_Incarnate', 1),
         'master': 'Greeting 5, speaker nibani maesa, A2_1_MeetSulMatuul 60: INFO 8685108082063114644 (names the lost '
                   'prophecies); DIAL "lost prophecies", speaker nibani maesa, A2_4_MiloGone 50 or more (the entry '
                   'before it needs A2_6_Incarnate 1 or more): INFO 1756732638309928813 (modDisposition 10, '
                   'player->modReputation 1, Journal A2_6_Incarnate 1)'},
        {'id': 'toldkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save prophecies_told)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_6_Incarnate\): stage 1 now, active;', 'A2_6_Incarnate read back active at 1'))},
        _HASPHAT[-1]),
}
# Rung 34 (Morrowind.esm, The Path of the Incarnate): two days waited out in the Wise Woman's yurt (its cell forbids
# sleep, so the rest window offers only Wait), Nibani Maesa's own script seeing each new day (her judgement waits for
# its count of days, localdaysPassed, to reach 2); her judgement by the link in her greeting, the corprus cure told in
# its Choice (A2_6_Incarnate 5); out of her yurt and across the camp to the Ashkhan's yurt, every leg walked; Sul-Matuul's
# third trial by the link in his greeting: his own Warrior's Test, the three tokens of Kogoruhn (A2_6_Incarnate 10).
QUESTS['quests/main/from_prophecies_told_to_kogoruhn_orders'] = {
    'title': 'the main quest from the waypoint save prophecies_told: two days waited out by Nibani Maesa, her judgement '
             '(A2_6_Incarnate 5), and Sul-Matuul\'s third trial, the three tokens of Kogoruhn (A2_6_Incarnate 10)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['wise woman']), 'the save\'s place, the Wise Woman\'s yurt'),
                   (r'^assert journal A2_6_Incarnate = 1$', 'the journal A2_6_Incarnate at 1'),
                   (r'^assert item bk_thelostprophecy = 1$', 'The Lost Prophecy carried'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the waypoint save prophecies_told of quests/main/from_ebonheart_back_to_prophecies_told: '
                   'A2_6_Incarnate 1, the copies from Holamayan carried, beside Nibani Maesa'},
        {'id': 'moons', 'kind': 'hours', 'by': 'wait', 'days': 2, 'map': MAPS['wise woman'],
         'script': (130071, 'NibaniMaesa'), 'holds': ('A2_6_Incarnate', 1),
         'place': 'the Wise Woman\'s yurt of the Urshilaku camp, whose cell forbids sleep (CELL DATA flags 0x5): the '
                  'window offers only Wait',
         'master': 'SCPT NibaniMaesa (on nibani maesa, reference 130071): currentDay set to Day and localdaysPassed '
                   'raised by one each time Day changes; Greeting 5, speaker nibani maesa, A2_6_Incarnate 1 or more, '
                   'Local localdaysPassed 2 or more: INFO 25219207011684929080 (names her judgement); under 2: INFO '
                   '93897174226030559 (turns the player away); the global NibaniWaitOneDay (index 3) started by nothing'},
        {'id': 'judgement', 'kind': 'talk', 'speaker': 'nibani maesa', 'map': MAPS['wise woman'], 'approach': True,
         'steps': (('link:my_judgement', 'my judgement'), ('choice:1', 'my judgement'), ('choice:1', 'my judgement')),
         'effects': (),
         'journal': ('A2_6_Incarnate', 5),
         'master': 'Greeting 5, speaker nibani maesa: INFO 25219207011684929080 (names her judgement); DIAL "My '
                   'judgement", A2_6_Incarnate 1 or more, Local localdaysPassed 2 or more: INFO 2300511018106117836 '
                   '(Choice "Continue" 1); Choice 1: INFO 2528812312292411884 (Choice "Tell how I got corprus disease '
                   'and was cured" 2); Choice 2: INFO 2252210634255823777 (Journal A2_6_Incarnate 5); under 2: INFO '
                   '23594156583276514905, no journal change'},
        {'id': 'ashkhan', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'trial', 'kind': 'talk', 'speaker': 'sul-matuul', 'map': MAPS['ashkhan'], 'approach': True,
         'steps': (('link:third_trial', 'third trial'), ('choice:1', 'third trial'), ('choice:1', 'third trial')),
         'effects': (),
         'journal': ('A2_6_Incarnate', 10),
         'master': 'Greeting 5, speaker sul-matuul, A2_6_Incarnate 5 or more: INFO 590390582980813436 (names the third '
                   'trial); DIAL "Third trial", 5 or more: INFO 6083324482612425094 (his own test, Choice "Continue" 1); '
                   'Choice 1: INFO 24551220402436128428 (Kogoruhn, Choice "Continue" 2); Choice 2: INFO '
                   '3220269021649926963 (the three tokens, Journal A2_6_Incarnate 10)'},
        {'id': 'trialkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save kogoruhn_orders)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_6_Incarnate\): stage 10 now, active;', 'A2_6_Incarnate read back active at 10'))},
        _HASPHAT[-1]),
}
# Rung 35 (Morrowind.esm, The Path of the Incarnate: Sul-Matuul's Warrior's Test, two of its three tokens): out of the
# Ashkhan's yurt and across the camp to the Wise Woman's (walked); ten Standard Restore Health potions bought from Nibani
# Maesa for the next rung's Dagoth Ulen (since v0.0.75, one by one on her Barter page; up to v0.0.74 rung 36 gave them
# by the console); out of her yurt and from the camp to the ruins of Kogoruhn, cell 0,14, and in by the door of the Dome
# of Pollock's Eve (since v0.0.75 eight runs over the open world's map borders, by plants and roots picked from the master's land,
# the last over the ruins' path grid to the door, and the door used: never a teleport; up to v0.0.74 the teleport
# fallback, declared, as it needed the walk across map borders); the ash ghoul Dagoth Girer inside walked to
# and fought to his death, the whole fight in its own stage; the House Dagoth cup and the corprus weepings beside him taken with the use key (neither moves
# an index: Sul-Matuul's Third trial asks for them with the Shadow Shield).
_GIRER = {381676: 'dagoth girer'}
QUESTS['quests/main/from_kogoruhn_orders_to_kogoruhn_cup'] = {
    'title': 'the main quest from the waypoint save kogoruhn_orders: the ruins of Kogoruhn, Dagoth Girer fought in the '
             'Dome of Pollock\'s Eve, and two of Sul-Matuul\'s three tokens taken there (the House Dagoth cup, corprus '
             'weepings)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['ashkhan']), 'the save\'s place, the Ashkhan\'s yurt'),
                   (r'^assert journal A2_6_Incarnate = 10$', 'the journal A2_6_Incarnate at 10'),
                   (r'^assert item bk_thelostprophecy = 1$', 'The Lost Prophecy carried'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the waypoint save kogoruhn_orders of quests/main/from_prophecies_told_to_kogoruhn_orders: '
                   'A2_6_Incarnate 10, beside Sul-Matuul'},
        {'id': 'campout', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'ulenbuy', 'kind': 'buy', 'speaker': 'nibani maesa', 'from_map': 'rieaf921f000',
         'wares': (('p_restore_health_s', 10),),
         'master': 'NPC nibani maesa (reference 130071, Urshilaku Camp, Wise Woman\'s Yurt), class Wise Woman Service '
                   '(trade services: potions), her record p_restore_health_s x-1 (restocking: never used up, one on the '
                   'page at a time; value 35); ten for Dagoth Ulen in the next rung, an ascended sleeper of level 20'},
        {'id': 'kogoruhn', 'kind': 'road', 'legs': 10, 'walk_from': 1},
        {'id': 'girer', 'kind': 'fight', 'foes': _GIRER, 'by_player': True,
         'what': 'Dagoth Girer, the ash ghoul beside the corprus weepings in the Dome of Pollock\'s Eve, who attacks on '
                 'sight, walked to and fought in this stage',
         'master': 'CREA dagoth girer (an ash ghoul, level 16, Fight 90; its inventory: amulet of 6th house 1), placed '
                   'in Kogoruhn, Dome of Pollock\'s Eve, reference 381676; no script, his death moves no index'},
        {'id': 'cup', 'kind': 'take', 'item': 'misc_goblet_dagoth', 'map': MAPS['pollock'],
         'effects': ((r'^Event: Item added \(id: misc_goblet_dagoth, count 1\b', 'the cup carried'),),
         'journal': None,
         'master': 'MISC misc_goblet_dagoth "House Dagoth cup" (reference 381682, Kogoruhn, Dome of Pollock\'s Eve), no '
                   'owner, no script: taken as any item; DIAL "Third trial", speaker sul-matuul, A2_6_Incarnate 10 or '
                   'more: INFO 31828326972765523739 asks for it with the Shadow Shield and corprus weepings'},
        {'id': 'weepings', 'kind': 'take', 'item': 'ingred_corprus_weepings_01', 'map': MAPS['pollock'],
         'effects': ((r'^Event: Item added \(id: ingred_corprus_weepings_01, count 1\b', 'the corprus weepings carried'),),
         'journal': None,
         'master': 'INGR ingred_corprus_weepings_01 "Corprus weepings" (reference 381681, Kogoruhn, Dome of Pollock\'s '
                   'Eve, beside Dagoth Girer), no owner, no script: taken as any item; the same INFO asks for it'},
        {'id': 'cupkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save kogoruhn_cup)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_6_Incarnate\): stage 10 now, active;', 'A2_6_Incarnate read back active at 10'))},
        _HASPHAT[-1]),
}
# Rung 36 (Morrowind.esm, The Path of the Incarnate: the way to the third token): the Standard Restore Health potions
# bought in rung 35 read as carried in the start (since v0.0.75; up to v0.0.74 ten given here, declared, stage ulenkit);
# out of the Dome of Pollock's Eve and across the ruins, cell 0,14, to the Hall of Phisto (both walked, never a
# teleport: walk_from 1); through the Hall of Phisto and the Hall of Maki to the Vault of Aerode, both walked
# over the rooms' path grids, fighting back; Dagoth Ulen fought to his death and the Lower Kogoruhn Key taken from his
# body (it opens the Hall of Maki's locked door to Nabith Waterway, the way to the Shadow Shield; no index moves).
_ULEN = {382401: 'dagoth ulen'}
QUESTS['quests/main/from_kogoruhn_cup_to_kogoruhn_key'] = {
    'title': 'the main quest from the waypoint save kogoruhn_cup: through Kogoruhn\'s Halls of Phisto and Maki to the '
             'Vault of Aerode, Dagoth Ulen fought and the Lower Kogoruhn Key taken from his body',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['pollock']), 'the save\'s place, the Dome of Pollock\'s Eve'),
                   (r'^assert journal A2_6_Incarnate = 10$', 'the journal A2_6_Incarnate at 10'),
                   (r'^assert item misc_goblet_dagoth = 1$', 'the House Dagoth cup carried'),
                   (r'^assert item ingred_corprus_weepings_01 = 1$', 'the corprus weepings carried'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read'),
                   (r'^assert item p_restore_health_s >= 1$', 'the Restore Health potions bought from Nibani Maesa in '
                                                              'rung 35 carried')),
         'master': 'the waypoint save kogoruhn_cup of quests/main/from_kogoruhn_orders_to_kogoruhn_cup: '
                   'A2_6_Incarnate 10, the cup, the weepings and the Restore Health potions bought there carried'},
        {'id': 'ruins', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'halls', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'ulen', 'kind': 'fight', 'foes': _ULEN, 'by_player': True,
         'lines': ((r'^dbg npcloot: OK: .*\(reference 382401\) looted ', 'his body searched (dbg npcloot)'),
                   (r'^Event: Item added \(id: key_kogoruhn_sewer, count 1\b', 'the Lower Kogoruhn Key taken')),
         'what': 'Dagoth Ulen, the ascended sleeper in the Vault of Aerode who carries the Lower Kogoruhn Key and '
                 'attacks on sight, walked to and fought in this stage',
         'master': 'CREA dagoth ulen (an ascended sleeper, level 20, Fight 90; its inventory: amulet of 6th house 1, '
                   'key_kogoruhn_sewer 1), placed in Kogoruhn, Vault of Aerode, reference 382401; MISC '
                   'key_kogoruhn_sewer (Lower Kogoruhn Key) is placed nowhere, and the Hall of Maki\'s door to Nabith '
                   'Waterway (reference 381722, lock 20) names it as its key'},
        {'id': 'keykept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save kogoruhn_key)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_6_Incarnate\): stage 10 now, active;', 'A2_6_Incarnate read back active at 10'))},
        _HASPHAT[-1]),
}
# Rung 37 (Morrowind.esm, The Path of the Incarnate: the Warrior's Test, its third token): from the Vault of Aerode down
# through Kogoruhn's lower halls, every leg on foot, never a teleport (walk_from 1): the Vault's hinged door 382405 and
# the Hall of Maki's 381726 (each room's grid two parts that the door alone joins) walked to, opened with the use key
# and walked through with the forward key; the Vault's door back to the Hall of Maki; its locked door to Nabith
# Waterway, opened with the Lower Kogoruhn Key; along the waterway's west sewer, where its grid has no points, to a light
# half way along it, then to its door to Charma's Breath, and through Charma's Breath to the Bleeding Heart; Dagoth
# Elam walked to and fought to his death, and the Shadow Shield taken from the Tomb of Dagoth Morin with the use key (no
# index moves: Sul-Matuul's Third trial asks for the three tokens).
_ELAM = {381218: 'dagoth elam'}
QUESTS['quests/main/from_kogoruhn_key_to_shadow_shield'] = {
    'title': 'the main quest from the waypoint save kogoruhn_key: down through the Hall of Maki\'s locked door, Nabith '
             'Waterway and Charma\'s Breath to the Bleeding Heart, Dagoth Elam fought and the Shadow Shield taken',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['aerode']), 'the save\'s place, the Vault of Aerode'),
                   (r'^assert journal A2_6_Incarnate = 10$', 'the journal A2_6_Incarnate at 10'),
                   (r'^assert item key_kogoruhn_sewer = 1$', 'the Lower Kogoruhn Key carried'),
                   (r'^assert item misc_goblet_dagoth = 1$', 'the House Dagoth cup carried'),
                   (r'^assert item ingred_corprus_weepings_01 = 1$', 'the corprus weepings carried'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the waypoint save kogoruhn_key of quests/main/from_kogoruhn_cup_to_kogoruhn_key: '
                   'A2_6_Incarnate 10, the cup, the weepings and the Lower Kogoruhn Key carried'},
        {'id': 'down', 'kind': 'road', 'legs': 7, 'walk_from': 1},
        {'id': 'elam', 'kind': 'fight', 'foes': _ELAM, 'by_player': True,
         'what': 'Dagoth Elam, the ash ghoul in the Bleeding Heart beside the Tomb of Dagoth Morin, who attacks on '
                 'sight, walked to fighting back and fought in this stage',
         'master': 'CREA dagoth elam (an ash ghoul, level 16, health 240, Fight 90; its inventory: amulet of 6th house '
                   '1), placed in Kogoruhn, Bleeding Heart, reference 381218; no script, his death moves no index'},
        {'id': 'shield', 'kind': 'take', 'item': 'shadow_shield', 'map': MAPS['bleeding'],
         'effects': ((r'^Event: Item added \(id: shadow_shield, count 1\b', 'the Shadow Shield carried'),),
         'journal': None,
         'master': 'ARMO shadow_shield "Shadow Shield" (reference 381233, Kogoruhn, Bleeding Heart, on the Tomb of '
                   'Dagoth Morin), no owner, no script: taken as any item; DIAL "Third trial", speaker sul-matuul, '
                   'A2_6_Incarnate 10 or more: INFO 31828326972765523739 asks for it with the cup and the weepings'},
        {'id': 'shieldkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save kogoruhn_shield)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_6_Incarnate\): stage 10 now, active;', 'A2_6_Incarnate read back active at 10'))},
        _HASPHAT[-1]),
}
# Rung 38 (Morrowind.esm, The Path of the Incarnate: the Warrior's Test passed, the Third Trial's riddle): from the
# Bleeding Heart back up through Kogoruhn's halls the way rung 37 came down, every leg on foot, never a teleport
# (walk_from 1): the Bleeding Heart's door, Charma's Breath's door to Nabith Waterway, the waterway's sewer back east to
# a light at the east end of its stretch with no points, its door up to the Hall of Maki, the Hall of Maki's hinged door
# 381726 from below, its door up to the Hall of Phisto and the Hall of Phisto's door out to the ruins; then rung 35's
# road the other way round, run over the open world's map borders to the same plants and roots, the Ashkhan's yurt's
# door and Sul-Matuul walked to; the three tokens shown by the Third trial's link (they are kept), A2_6_Incarnate 15 and
# Malipu-Ataman's Belt.
QUESTS['quests/main/from_kogoruhn_shield_to_cavern_orders'] = {
    'title': 'the main quest from the waypoint save kogoruhn_shield: back up through Kogoruhn\'s halls and across the '
             'Ashlands to the Urshilaku camp, the three tokens shown to Sul-Matuul and the Third Trial\'s riddle given '
             '(A2_6_Incarnate 15)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['bleeding']), 'the save\'s place, the Bleeding Heart'),
                   (r'^assert journal A2_6_Incarnate = 10$', 'the journal A2_6_Incarnate at 10'),
                   (r'^assert item misc_goblet_dagoth = 1$', 'the House Dagoth cup carried'),
                   (r'^assert item ingred_corprus_weepings_01 = 1$', 'the corprus weepings carried'),
                   (r'^assert item shadow_shield = 1$', 'the Shadow Shield carried'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the waypoint save kogoruhn_shield of quests/main/from_kogoruhn_key_to_shadow_shield: '
                   'A2_6_Incarnate 10, the three tokens carried, in the Bleeding Heart'},
        {'id': 'up', 'kind': 'road', 'legs': 7, 'walk_from': 1},
        {'id': 'back', 'kind': 'road', 'legs': 9, 'walk_from': 1},
        {'id': 'tokens', 'kind': 'talk', 'speaker': 'sul-matuul', 'map': MAPS['ashkhan'], 'approach': True,
         'steps': (('link:third_trial', 'third trial'), ('choice:1', 'third trial'), ('choice:1', 'third trial')),
         'effects': ((r"^Event: Item added \(id: malipu_ataman's_belt, count 1\b",
                      'Malipu-Ataman\'s Belt carried: Player->AddItem "Malipu_Ataman\'s_Belt" 1'),),
         'journal': ('A2_6_Incarnate', 15),
         'master': 'Greeting 5, speaker sul-matuul, A2_6_Incarnate 10 or more: INFO 32050317982749732684 (names the '
                   'Third Trial); DIAL "Third trial", 10 or more and the three tokens carried (misc_goblet_dagoth, '
                   'shadow_shield, ingred_corprus_weepings_01): INFO 31828326972765523739 (the tokens kept, Choice '
                   '"Continue" 1); Choice 1: INFO 145954890561910778 (the riddle, Choice "Continue" 2); Choice 2: INFO '
                   '3079029978897331836 (Journal A2_6_Incarnate 15, Malipu-Ataman\'s Belt); without the tokens INFO '
                   '2300780741585217376, no Choice'},
        {'id': 'tokenskept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save cavern_orders)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_6_Incarnate\): stage 15 now, active;', 'A2_6_Incarnate read back active at 15'))},
        _HASPHAT[-1]),
}
# Rung 39 (Morrowind.esm, The Path of the Incarnate: Wisdom's Test, the Third Trial): from the Ashkhan's yurt across
# the Ashlands to the Needle at the end of the Valley of the Wind, every leg on foot, never a teleport (walk_from 1):
# the yurt's door out, rung 35's road to the scathecraw north of the ruins of Kogoruhn, then fifteen runs east and up
# the valley over the open world's map borders to plants and roots picked from the master's land (no ride lands
# within 48000 units of the Cavern's door); the rests to the hour before dawn below the Needle and the clock to 07:00,
# when the door's script opens it; the door used, the Moon-and-Star taken (its film; A2_6_Incarnate 50) and Peakstar's
# ghost asked by the link Moon-and-Star (52).
QUESTS['quests/main/from_cavern_orders_to_moon_and_star'] = {
    'title': 'the main quest from the waypoint save cavern_orders: across the Ashlands on foot to the Needle in the '
             'Valley of the Wind, the rests to dawn, the Cavern of the Incarnate\'s door, the Moon-and-Star '
             '(A2_6_Incarnate 50) and Peakstar\'s warning (52)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['ashkhan']), 'the save\'s place, the Ashkhan\'s yurt'),
                   (r'^assert journal A2_6_Incarnate = 15$', 'the journal A2_6_Incarnate at 15'),
                   (r"^assert item malipu_ataman's_belt = 1$", 'Malipu-Ataman\'s Belt carried'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the waypoint save cavern_orders of quests/main/from_kogoruhn_shield_to_cavern_orders: '
                   'A2_6_Incarnate 15, the three tokens and Malipu-Ataman\'s Belt carried, beside Sul-Matuul'},
        {'id': 'needle', 'kind': 'road', 'legs': 23, 'walk_from': 1},
        {'id': 'dawn', 'kind': 'hours', 'map': 'vf1469', 'until': '6 a.m.', 'clock': '07:00',
         'holds': ('A2_6_Incarnate', 15),
         'place': 'below the Needle, 923 units south of the Cavern of the Incarnate\'s door, cell 6,13',
         'master': 'DOOR in_ci_door_01 (reference 232610, cell 6,13), script CavernIncarnateDoor: used while '
                   'A2_6_Incarnate is 15 or more and GameHour over 6 and under 8 or over 18 and under 20, it says "In '
                   'the dawn hour under Azura\'s Star, the door is opened.", DisablePlayerControls for 5 seconds, '
                   'then Activate; at any other hour "The door is locked, and will not open. The star is the key."'},
        {'id': 'cavern', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'ring', 'kind': 'take', 'item': 'moon_and_star', 'map': MAPS['cavern'],
         'outcome': ('item taken', 'failed: nothing happened'),
         'effects': ((r'^Event: Item added \(id: moon_and_star, count 1\b', 'the Moon-and-Star carried'),),
         'journal': ('A2_6_Incarnate', 50),
         'master': 'CLOT moon_and_star "Moon-and-Star" (reference 251179, Cavern of the Incarnate, above Azura\'s '
                   'hand), script MoonAndStar: OnActivate plays mw_cavern.bik (PlayBink, skippable), then out of the '
                   'menus "Azura Ring Light"->Disable, Activate (taken), Journal A2_6_Incarnate 50, '
                   'player->modReputation 5, PCJoinFaction Nerevarine, the six ghosts enabled; the film can outlast '
                   'the use\'s watch, whose done line then says nothing happened'},
        {'id': 'peakstar', 'kind': 'talk', 'speaker': 'ghost_npc_peakstar', 'map': MAPS['cavern'], 'approach': True,
         'steps': (('link:moon-and-star', 'moon-and-star'),),
         'effects': (),
         'journal': ('A2_6_Incarnate', 52),
         'master': 'Greeting 1, speaker ghost_npc_peakstar, A2_6_Incarnate 50 or more and TalkedToPc 0: INFO '
                   '23424308811920922786 (names Moon-and-Star); DIAL "Moon-and-Star", A2_6_Incarnate 50 or more: INFO '
                   '1561421557898423058 (Journal A2_6_Incarnate 52); DIAL "Hortator and Nerevarine" (54) needs a topic '
                   'no text before it names'},
        {'id': 'ringkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save moon_and_star)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_6_Incarnate\): stage 52 now, active;', 'A2_6_Incarnate read back active at 52'))},
        _HASPHAT[-1]),
}
# Rung 40 (Morrowind.esm, The Path of the Incarnate: the Fourth and Fifth Trials named): out of the Cavern of the
# Incarnate by its door and back over the Ashlands to the Urshilaku camp, every leg on foot, never a teleport (walk_from
# 1): rung 39's runs over the open world's map borders and rung 35's road the other way, a run over the camp's path grid
# to the Wise Woman's yurt's door and that door used; Nibani Maesa asked by her topic rows: the Seven trials, then the
# Fourth trial (A2_6_Incarnate 60), Hortator (62), the Fifth trial (64) and Nerevarine (66).
QUESTS['quests/main/from_moon_and_star_to_trials_orders'] = {
    'title': 'the main quest from the waypoint save moon_and_star: back over the Ashlands on foot to the Urshilaku '
             'camp, and Nibani Maesa\'s Fourth Trial (A2_6_Incarnate 60), Hortator (62), Fifth Trial (64) and '
             'Nerevarine (66)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['cavern']), 'the save\'s place, the Cavern of the Incarnate'),
                   (r'^assert journal A2_6_Incarnate = 52$', 'the journal A2_6_Incarnate at 52'),
                   (r'^assert item moon_and_star = 1$', 'the Moon-and-Star carried'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the waypoint save moon_and_star of quests/main/from_cavern_orders_to_moon_and_star: '
                   'A2_6_Incarnate 52, the Moon-and-Star and the three tokens carried, beside Peakstar\'s ghost'},
        {'id': 'homeward', 'kind': 'road', 'legs': 24, 'walk_from': 1},
        {'id': 'fourth', 'kind': 'talk', 'speaker': 'nibani maesa', 'map': MAPS['wise woman'], 'approach': True,
         'steps': (('topic:seven_trials', 'seven trials'), ('topic:fourth_trial', 'fourth trial')),
         'effects': ((r'^Event: Topic added \(id: Telvanni Hortator\)', 'addtopic "Telvanni Hortator"'),
                     (r'^Event: Topic added \(id: Redoran Hortator\)', 'addtopic "Redoran Hortator"'),
                     (r'^Event: Topic added \(id: Hlaalu Hortator\)', 'addtopic "Hlaalu Hortator"')),
         'journal': ('A2_6_Incarnate', 60),
         'master': 'DIAL "Seven trials", speaker nibani maesa, A2_6_Incarnate 50 or more and C3_DestroyDagoth under '
                   '50: INFO 1049218872541013736 (no result; its text names the Fourth Trial, the Fifth Trial, '
                   'Nerevarine and Hortator); DIAL "Fourth trial", 50 or more: INFO 28758149961788717676 (Journal '
                   'A2_6_Incarnate 60, addtopic Telvanni, Redoran and Hlaalu Hortator and Redoran, Hlaalu and '
                   'Telvanni councilors); the INFO before it needs B5_RedoranHort, B6_HlaaluHort and B7_TelvanniHort '
                   'at 50'},
        {'id': 'hortator', 'kind': 'talk', 'speaker': 'nibani maesa',
         'steps': (('topic:hortator', 'hortator'),), 'effects': (),
         'journal': ('A2_6_Incarnate', 62),
         'master': 'DIAL "Hortator", speaker nibani maesa, A2_6_Incarnate 50 or more, B5_RedoranHort, B6_HlaaluHort '
                   'and B7_TelvanniHort under 50: INFO 14275283801331826815 (Journal A2_6_Incarnate 62)'},
        {'id': 'fifth', 'kind': 'talk', 'speaker': 'nibani maesa',
         'steps': (('topic:fifth_trial', 'fifth trial'),), 'effects': (),
         'journal': ('A2_6_Incarnate', 64),
         'master': 'DIAL "Fifth trial", speaker nibani maesa, A2_6_Incarnate 50 or more: INFO 28489239331556417029 '
                   '(Journal A2_6_Incarnate 64); the INFO before it needs B1_UnifyUrshilaku, B2_AhemmusaSafe, '
                   'B3_ZainabBride and B4_KillWarLovers at 50'},
        {'id': 'nerevarine', 'kind': 'talk', 'speaker': 'nibani maesa',
         'steps': (('topic:nerevarine', 'nerevarine'),),
         'effects': ((r'^Event: Topic added \(id: Urshilaku Nerevarine\)', 'addtopic "Urshilaku Nerevarine"'),
                     (r'^Event: Topic added \(id: Ahemmusa Nerevarine\)', 'addtopic "Ahemmusa Nerevarine"'),
                     (r'^Event: Topic added \(id: Zainab Nerevarine\)', 'addtopic "Zainab Nerevarine"'),
                     (r'^Event: Topic added \(id: Erabenimsun Nerevarine\)', 'addtopic "Erabenimsun Nerevarine"')),
         'journal': ('A2_6_Incarnate', 66),
         'master': 'DIAL "Nerevarine", speaker nibani maesa, A2_6_Incarnate 50 or more: INFO 188218893783614073 '
                   '(Journal A2_6_Incarnate 66, addtopic Urshilaku, Ahemmusa, Zainab and Erabenimsun Nerevarine); '
                   'the INFOs before it for her need C3_DestroyDagoth or B8_MeetVivec at 50, B1_UnifyUrshilaku at '
                   '50, another faction, class or cell, or the local NoLore she has'},
        {'id': 'trialskept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save trials_orders)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(A2_6_Incarnate\): stage 66 now, active;', 'A2_6_Incarnate read back active at 66'))},
        _HASPHAT[-1]),
}

QUESTS['quests/main/from_trials_orders_to_sarethi_orders'] = {
    'title': 'the main quest from the waypoint save trials_orders: west from the Urshilaku camp to Khuul, the strider '
             'to Ald-ruhn, and Athyn Sarethi\'s terms for the Redoran Hortator, his son\'s rescue first '
             '(HR_RescueSarethi 10)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['wise woman']), 'the save\'s place, the Wise Woman\'s yurt'),
                   (r'^assert journal A2_6_Incarnate = 66$', 'the journal A2_6_Incarnate at 66'),
                   (r'^assert item moon_and_star = 1$', 'the Moon-and-Star carried'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the waypoint save trials_orders of quests/main/from_moon_and_star_to_trials_orders: '
                   'A2_6_Incarnate 66, the Moon-and-Star and the three tokens carried, in the Wise Woman\'s yurt'},
        {'id': 'campout', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'striderald', 'kind': 'travel', 'speaker': 'seldus nerendus', 'from_map': 'vf0267', 'row': 'Ald-ruhn',
         'map': 'vf0801', 'hours': 5, 'gold': True,
         'master': 'NPC seldus nerendus (reference 470783, cell -9,16), class Caravaner, AI travel record DODT -17640.6 '
                   '54698.8 2866.9: Ald-ruhn, cell -3,6, on the open world\'s map vf0801 (the v0.0.75-dev2 build\'s '
                   'frame for that cell); 23 gold before the barter, 5 hours'},
        {'id': 'manorroad', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'sarethiorders', 'kind': 'talk', 'speaker': 'athyn sarethi', 'map': MAPS['sarethi manor'],
         'approach': True,
         'steps': (('topic:redoran_hortator', 'redoran hortator'), ('choice:2', 'redoran hortator')),
         'effects': (),
         'journal': ('HR_RescueSarethi', 10),
         'master': 'DIAL "Redoran Hortator", speaker athyn sarethi, A2_6_Incarnate 50 or more: INFO 671619443762427879 '
                   '(Choice "Ask how a Hortator is chosen." 1, "Tell your story and ask to be confirmed as Hortator." '
                   '2); the INFOs before it need B5_RedoranHort at 50 or 70, RedoranMurdered at 1 or 2, a choice, House '
                   'Redoran at Archmaster, the councilors\' journals at 50, B5_SarethiHort at 50 or HR_RescueSarethi at '
                   '70. Choice 2: INFO 1981528871510324346 (Journal HR_RescueSarethi 10); the ones before it need House '
                   'Redoran (12781408915510135) or HR_RescueSarethi at 70 (410511855111512100, 2011844183008930558)'},
        {'id': 'sarethikept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save sarethi_orders)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(HR_RescueSarethi\): stage 10 now, active;', 'HR_RescueSarethi read back active at 10'))},
        _HASPHAT[-1]),
}

QUESTS['quests/main/from_sarethi_orders_to_sarethi_vote'] = {
    'title': 'the main quest from the waypoint save sarethi_orders: Venim Manor on foot, the key to Varvur Sarethi\'s '
             'room taken under the crime rules, his door opened with it, Varvur brought home past Venim\'s guards '
             '(HR_RescueSarethi 70), and Athyn Sarethi\'s vote for the Redoran Hortator (B5_SarethiHort 50)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['sarethi manor']), 'the save\'s place, Sarethi Manor'),
                   (r'^assert journal A2_6_Incarnate = 66$', 'the journal A2_6_Incarnate at 66'),
                   (r'^assert journal HR_RescueSarethi = 10$', 'the journal HR_RescueSarethi at 10'),
                   (r'^assert item moon_and_star = 1$', 'the Moon-and-Star carried'),
                   (r'^assert item key_venimmanor = 0$', 'no key to Venim Manor carried yet'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the waypoint save sarethi_orders of quests/main/from_trials_orders_to_sarethi_orders: '
                   'HR_RescueSarethi 10, A2_6_Incarnate 66, the Moon-and-Star and the three tokens carried, in Sarethi '
                   'Manor'},
        {'id': 'venimroad', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'keytake', 'kind': 'take', 'item': 'key_venimmanor', 'map': MAPS['venim right wing'],
         'effects': ((r'^Watch \(no theft\): from malsa ules here \d+ NPCs in the alarm radius, \d+ would see it$',
                      'the game\'s witness test for a theft from Malsa Ules asked where the player stands, nothing '
                      'taken'),
                     (r'^Event: Item added \(id: key_venimmanor, count 1\b', 'the key carried'),
                     (r'^Last crime: theft, worth \d+, against malsa ules; ', 'the theft\'s own report: who saw it, '
                      'reported or not, the bounty before and after')),
         'journal': None,
         'master': 'KEY key_venimmanor (reference 417638, Ald-ruhn, Venim Manor Right Wing, on the bench, owner malsa '
                   'ules, beside her note bk_notetomalsa, reference 417639), no script: taken as any item; the door '
                   'behind the tapestry (reference 417626, in_r_s_door_01, lock 50, key key_venimmanor, owner malsa '
                   'ules) opens to it. An owned item taken is a theft (OpenMW itemTaken, engine/aga/src/aw_crime.c); '
                   'Malsa Ules and Tidras Deltis have Alarm 0 and Varvur Sarethi Alarm 20, so no one in the room '
                   'reports it'},
        {'id': 'vaultroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'varvur', 'kind': 'talk', 'speaker': 'varvur sarethi', 'map': MAPS['venim right wing'],
         'approach': True,
         'steps': (('topic:travel_together', 'travel together'), ('choice:1', 'travel together')),
         'effects': (),
         'journal': ('HR_RescueSarethi', 50),
         'master': 'DIAL "travel together", speaker varvur sarethi: INFO 31126280372782626968 (Choice "Follow me" 1, '
                   '"Wait here" 2); Choice 1: INFO 2042024395235434948 (AiFollow Player, Journal HR_RescueSarethi 50). '
                   'From 50 venimGuardScript (Malsa Ules, Tidras Deltis, Velsa Orethi, Vevul Alver) starts combat with '
                   'the player when the guard detects Varvur, until 70'},
        {'id': 'escort', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'home', 'kind': 'arrive', 'from_map': MAPS['manor district'], 'map': MAPS['sarethi manor'],
         'follower': 'varvur sarethi', 'window': False,
         'journal': ('HR_RescueSarethi', 70),
         'master': 'varvurSarethiScript: while his follow runs and HR_RescueSarethi is 50 to 69, GetDistance "Athyn '
                   'Sarethi" below 256: Journal HR_RescueSarethi 70, AiWander, every Venim guard StopCombat and SetFight '
                   '30; no ForceGreeting (no window)'},
        {'id': 'sarethivote', 'kind': 'talk', 'speaker': 'athyn sarethi', 'map': MAPS['sarethi manor'],
         'approach': True,
         'steps': (('topic:redoran_hortator', 'redoran hortator'),),
         'effects': (also_sets('HR_RescueSarethi', 100),),
         'journal': ('B5_SarethiHort', 50),
         'master': 'DIAL "Redoran Hortator", speaker athyn sarethi, HR_RescueSarethi 70 or more and A2_6_Incarnate 50 '
                   'or more: INFO 16231210523020915328 for a member of House Redoran, else INFO 1423530265133302510 '
                   '(Journal B5_SarethiHort 50, Journal HR_RescueSarethi 100, ModFactionReaction Redoran Nerevarine 4); '
                   'his topic Varvur Sarethi at 70 raises the player\'s rank in House Redoran (INFO '
                   '10344307872774730541) and is not asked'},
        {'id': 'sarethivotekept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save sarethi_vote)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(B5_SarethiHort\): stage 50 now, active;', 'B5_SarethiHort read back active at 50'))},
        _HASPHAT[-1]),
}


def councilor_vote(sid, speaker, room, quest, info, before):
    """A Redoran councilor's vote after Athyn Sarethi's (Morrowind.esm DIAL "Redoran Hortator"): the speaker asked by
    the topic row alone in his or her room, the INFO filtered on B5_SarethiHort 50 or more (INFO, its result Journal
    QUEST 50); BEFORE: the speaker's INFOs ahead of it and why none of them answers here."""
    return {'id': sid, 'kind': 'talk', 'speaker': speaker, 'map': MAPS[room], 'approach': True,
            'steps': (('topic:redoran_hortator', 'redoran hortator'),),
            'effects': (),
            'journal': (quest, 50),
            'master': 'DIAL "Redoran Hortator", speaker %s, B5_SarethiHort 50 or more: INFO %s (Journal %s 50); %s' % (
                speaker, info, quest, before)}


# Rung 43 (DBG-PLAYTHROUGH-73, MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): three of the four Redoran councilors after Athyn
# Sarethi's vote, each in the private rooms of his or her manor in Ald-ruhn, every door on foot (walk_from 1): Hlaren
# Ramoran (Ramoran Manor, its door 16328 in the Manor District, its Private Quarters by 79211), Garisa Llethri (Llethri
# Manor Entrance by 16307, its Private Quarters by 79354), Brara Morvayn (the Redoran Council Entrance by 16330, its
# Council Hall by 79254, her Quarters by 131829 below it). Each is asked by the topic row alone: with B5_SarethiHort at
# 50 the councilor's INFO filtered on it names the player his or her choice (no choice row, no persuasion). Miner Arobar
# and Bolvyn Venim are the next rung's: Venim challenges the player once all five others stand at 50.
QUESTS['quests/main/from_sarethi_vote_to_councilor_votes'] = {
    'title': 'the main quest from the waypoint save sarethi_vote: on foot through Ald-ruhn\'s Manor District to three '
             'Redoran councilors, Hlaren Ramoran, Garisa Llethri and Brara Morvayn, each naming the player Hortator '
             'after Athyn Sarethi\'s vote (B5_RamoranHort, B5_LlethriHort, B5_MorvaynHort 50)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['sarethi manor']), 'the save\'s place, Sarethi Manor'),
                   (r'^assert journal A2_6_Incarnate = 66$', 'the journal A2_6_Incarnate at 66'),
                   (r'^assert journal B5_SarethiHort = 50$', 'Athyn Sarethi\'s vote, B5_SarethiHort at 50'),
                   (r'^assert journal B5_RamoranHort = 0$', 'Hlaren Ramoran not asked yet'),
                   (r'^assert journal B5_LlethriHort = 0$', 'Garisa Llethri not asked yet'),
                   (r'^assert journal B5_MorvaynHort = 0$', 'Brara Morvayn not asked yet'),
                   (r'^assert item moon_and_star = 1$', 'the Moon-and-Star carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the waypoint save sarethi_vote of quests/main/from_sarethi_orders_to_sarethi_vote: B5_SarethiHort '
                   '50, HR_RescueSarethi 100, A2_6_Incarnate 66, the Moon-and-Star and the three tokens carried, in '
                   'Sarethi Manor'},
        {'id': 'ramoranroad', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        councilor_vote('ramoranvote', 'hlaren ramoran', 'ramoran quarters', 'B5_RamoranHort', '192226591163371184',
                       'the INFOs ahead of it need B5_RedoranHort 50, RedoranMurdered 1 or 2, every councilor\'s journal '
                       'at 50 or his own B5_RamoranHort at 50 (64423561424831876, 2394692293780509, 680230401106012546, '
                       '245121936814117121, 72029239275517321)'),
        {'id': 'llethriroad', 'kind': 'road', 'legs': 4, 'walk_from': 1},
        councilor_vote('llethrivote', 'garisa llethri', 'llethri quarters', 'B5_LlethriHort', '31483178572323413094',
                       'the INFOs ahead of it need B5_RedoranHort 50, RedoranMurdered above 0 with Brara Morvayn dead, '
                       'RedoranMurdered 1 or 2, every councilor\'s journal at 50 or his own B5_LlethriHort at 50 '
                       '(11663236652320923447, 3325284562977032589, 1775623094153987557, 138298492254217571, '
                       '25033171472581523126, 3134019987294163174)'),
        {'id': 'morvaynroad', 'kind': 'road', 'legs': 5, 'walk_from': 1},
        councilor_vote('morvaynvote', 'brara morvayn', 'morvayn quarters', 'B5_MorvaynHort', '305041683888531658',
                       'the INFOs ahead of it need B5_RedoranHort 50, RedoranMurdered 1 or 2, every councilor\'s journal '
                       'at 50 or her own B5_MorvaynHort at 50 (1409812002382132661, 394132344105811307, '
                       '246725811117666985, 867022523907327759, 1029823206619927311, 25346251511004930750)'),
        {'id': 'councilkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save councilor_votes)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(B5_RamoranHort\): stage 50 now, active;', 'B5_RamoranHort read back active at 50'),
                   (r'(?i)\(B5_LlethriHort\): stage 50 now, active;', 'B5_LlethriHort read back active at 50'),
                   (r'(?i)\(B5_MorvaynHort\): stage 50 now, active;', 'B5_MorvaynHort read back active at 50'))},
        _HASPHAT[-1]),
}

# Rung 44 (DBG-PLAYTHROUGH-73, MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): the fourth councilor and Bolvyn Venim's challenge,
# every leg on foot (walk_from 1). From Brara Morvayn's Quarters back up the Council Hall and out to the Manor District,
# to Arobar Manor and through its Entrance, Guard Quarters and Private Quarters to its Bedrooms; there the path grid's
# route to Miner Arobar runs through the hinged door 79996 (in_r_s_door_01, its leaf from the hinge at -64 256 to 64
# 256 in the master's units, across the link from point 3 to point 4 of PGRD "Ald-ruhn, Arobar Manor Bedrooms"),
# crossed as a player crosses it (seg_hinged_crossing), and back.
# Miner Arobar votes after Athyn Sarethi; then Venim Manor's Entrance to its Private Quarters, where Bolvyn Venim, with
# the five others at 50, challenges the player to a duel in Vivec's Arena (B5_VenimHort 30). The duel is the next rung's
# (vivecArenaScript, on the ring under the Arena Pit, moves him there on the player's next arrival in the Pit while the
# journal stands at 30).
QUESTS['quests/main/from_councilor_votes_to_venim_challenge'] = {
    'title': 'the main quest from the waypoint save councilor_votes: on foot to Miner Arobar in his manor\'s bedrooms, '
             'through its hinged door both ways, his vote after Athyn Sarethi\'s (B5_ArobarHort 50), and on to Bolvyn '
             'Venim in Venim Manor, who challenges the player to a duel at the Arena in Vivec (B5_VenimHort 30)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['morvayn quarters']), 'the save\'s place, Morvayn Quarters'),
                   (r'^assert journal A2_6_Incarnate = 66$', 'the journal A2_6_Incarnate at 66'),
                   (r'^assert journal HR_RescueSarethi = 100$', 'Varvur Sarethi home, HR_RescueSarethi at 100'),
                   (r'^assert journal B5_SarethiHort = 50$', 'Athyn Sarethi\'s vote, B5_SarethiHort at 50'),
                   (r'^assert journal B5_RamoranHort = 50$', 'Hlaren Ramoran\'s vote at 50'),
                   (r'^assert journal B5_LlethriHort = 50$', 'Garisa Llethri\'s vote at 50'),
                   (r'^assert journal B5_MorvaynHort = 50$', 'Brara Morvayn\'s vote at 50'),
                   (r'^assert journal B5_ArobarHort = 0$', 'Miner Arobar not asked yet'),
                   (r'^assert journal B5_VenimHort = 0$', 'Bolvyn Venim not asked yet'),
                   (r'^assert item moon_and_star = 1$', 'the Moon-and-Star carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the waypoint save councilor_votes of quests/main/from_sarethi_vote_to_councilor_votes: '
                   'B5_SarethiHort, B5_RamoranHort, B5_LlethriHort and B5_MorvaynHort 50, A2_6_Incarnate 66, the '
                   'Moon-and-Star and the three tokens carried, in Brara Morvayn\'s Quarters'},
        {'id': 'arobarroad', 'kind': 'road', 'legs': 8, 'walk_from': 1},
        councilor_vote('arobarvote', 'miner arobar', 'arobar bedrooms', 'B5_ArobarHort', '1416302811026009',
                       'the INFOs ahead of it need B5_RedoranHort 50, RedoranMurdered 1 or 2, every councilor\'s journal '
                       'at 50 or his own B5_ArobarHort at 50 (39905515957010653, 433412842268101273, '
                       '27300183702503214922, 11600154272357614299, 1828612091392631172)'),
        {'id': 'venimroad', 'kind': 'road', 'legs': 7, 'walk_from': 1},
        {'id': 'venimchallenge', 'kind': 'talk', 'speaker': 'bolvyn venim', 'map': MAPS['venim quarters'],
         'approach': True,
         'steps': (('topic:redoran_hortator', 'redoran hortator'),),
         'effects': (),
         'journal': ('B5_VenimHort', 30),
         'master': 'DIAL "Redoran Hortator", speaker bolvyn venim, with B5_ArobarHort, B5_LlethriHort, B5_MorvaynHort, '
                   'B5_RamoranHort and B5_SarethiHort at 50 or more: INFO 1463222556837720941 (Journal B5_VenimHort '
                   '30); the one ahead of it needs a choice (2544011216521116564). His greeting with the same five '
                   '(206172848414691294) opens the conversation; from B5_VenimHort 30 his greeting 2277819214256732031 '
                   'ends it (Goodbye). vivecArenaScript (the ring common_ring_01_arena, reference 466194, under the '
                   'Arena Pit): on the player\'s arrival in the Pit with B5_VenimHort at 30 and Venim alive, '
                   'PositionCell to the Arena Pit, SetFight 100, StartCombat Player'},
        {'id': 'venimkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save venim_challenge)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(B5_ArobarHort\): stage 50 now, active;', 'B5_ArobarHort read back active at 50'),
                   (r'(?i)\(B5_VenimHort\): stage 30 now, active;', 'B5_VenimHort read back active at 30'))},
        _HASPHAT[-1]),
}

# Rung 45 (DBG-PLAYTHROUGH-73, MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): Bolvyn Venim's duel in Vivec's Arena. From his
# Private Quarters on foot out of Venim Manor and the Manor District (its door 16316 to the Skar's shell, cell -2,7),
# a run over Ald-ruhn's streets to Navam Veran's silt strider (the way rung 41 ran it, backwards), his ride to Balmora
# and Selvil Sareloth's to Vivec, each with the gold read before and after; over Vivec's canal walkways to the Arena
# canton's north door (171689) and through the Arena Waistworks to its door down to the Arena Pit (322155). The ring
# under the Pit (common_ring_01_arena, reference 466194) carries vivecArenaScript: on the player's arrival in the Pit
# (CellChanged) with B5_VenimHort at 30 and Venim alive, it moves him to the Pit (PositionCell 1 1 -325 270), SetFight
# 100, StartCombat Player. He is fought to his death with the player's own keys (dbg npcattack, as rung 22 fights
# Dagoth Gares); his script (bolvynScript, in the Pit: no RedoranMurdered) sets B5_VenimHort 50.
QUESTS['quests/main/from_venim_challenge_to_venim_duel'] = {
    'title': 'the main quest from the waypoint save venim_challenge: on foot and by two paid silt striders from Venim '
             'Manor in Ald-ruhn to the Arena in Vivec, down to the Arena Pit where Bolvyn Venim meets the player, and '
             'the duel fought to his death with the player\'s own keys (B5_VenimHort 50)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['venim quarters']), 'the save\'s place, Venim Manor\'s Private '
                                                                           'Quarters'),
                   (r'^assert journal A2_6_Incarnate = 66$', 'the journal A2_6_Incarnate at 66'),
                   (r'^assert journal B5_ArobarHort = 50$', 'Miner Arobar\'s vote at 50'),
                   (r'^assert journal B5_VenimHort = 30$', 'Bolvyn Venim\'s challenge, B5_VenimHort at 30'),
                   (r'^assert item moon_and_star = 1$', 'the Moon-and-Star carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the waypoint save venim_challenge of quests/main/from_councilor_votes_to_venim_challenge: the five '
                   'councilors\' votes at 50, B5_VenimHort 30, A2_6_Incarnate 66, the Moon-and-Star carried, in Venim '
                   'Manor\'s Private Quarters'},
        {'id': 'portroad', 'kind': 'road', 'legs': 4, 'walk_from': 1},
        {'id': 'striderback', 'kind': 'travel', 'speaker': 'navam veran', 'from_map': 'vf0801', 'row': 'Balmora',
         'map': 'balmora', 'hours': 4, 'gold': True,
         'master': 'NPC navam veran (reference 8161, cell -3,6), class Caravaner, AI travel record DODT -21320.7 '
                   '-18233.1 1179.0: Balmora, cell -3,-3, held by the Balmora town map (tools/world_doors.py holder); '
                   '18 gold before the barter, 4 hours'},
        {'id': 'stridervivec', 'kind': 'travel', 'speaker': 'selvil sareloth', 'from_map': 'balmora', 'row': 'Vivec',
         'map': 'vivec_city', 'hours': 4, 'gold': True,
         'master': 'NPC selvil sareloth (reference 270749, cell -3,-3), class Caravaner, AI travel record DODT 32206.9 '
                   '-72222.4 1004.6: Vivec, cell 3,-9, held by the Vivec town map (tools/world_doors.py holder); 18 '
                   'gold before the barter, 4 hours'},
        {'id': 'arenaroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'duel', 'kind': 'slay', 'foe': (249942, 'bolvyn venim'), 'map': MAPS['arena pit'],
         'effects': ((r'^Event: Death \(id: bolvyn venim, reference 249942\)', 'his death in the Arena Pit'),),
         'journal': ('B5_VenimHort', 50),
         'master': 'CLOT common_ring_01_arena (reference 466194, Vivec, Arena Pit), script vivecArenaScript: on '
                   'CellChanged, B5_VenimHort 30 and Venim alive: "bolvyn venim"->PositionCell 1 1 -325 270 "Vivec, '
                   'Arena Pit", SetFight 100, StartCombat Player; NPC bolvyn venim (level 20, 181 health, a daedric '
                   'dai-katana, ebony armour), script bolvynScript: in the Pit (GetPCCell "Vivec, Arena Pit"), OnDeath: '
                   'Journal B5_VenimHort 50 (no RedoranMurdered: that is his death outside the Pit)'},
        {'id': 'duelkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save venim_duel)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(B5_VenimHort\): stage 50 now, active;', 'B5_VenimHort read back active at 50'))},
        _HASPHAT[-1]),
}

# Rung 46 (DBG-PLAYTHROUGH-73, MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): the Redoran Hortator named. From the Arena Pit on foot
# up to the Arena Waistworks (the Pit's north door 466190) and out by its north door (219153), a run over Vivec's canal
# walkways to the silt strider's caravaner Adondasi Sadalvel (363340: rung 45's walk, backwards), his ride to Balmora
# and Selvil Sareloth's to Ald-ruhn, each with the gold read before and after; the run over Ald-ruhn's streets to the
# Manor District's door in the Skar's shell and through the District to Sarethi Manor (rung 41's road). Athyn Sarethi
# asked by his topic row: with the six councilors' journals at 50 his INFO names the player Hortator (Choice
# "Continue" 3); its continuation gives the Ring of the Hortator, the public notice and the Archcanon's sealed note and
# sets B5_RedoranHort 70, 50 and 60 in that order (the kept stage only rises: aw_mwhost.c host_journal_set; the lower
# two entries are dated with their notice, aw_jhist.c) and B8_MeetVivec 1.
QUESTS['quests/main/from_venim_duel_to_redoran_hortator'] = {
    'title': 'the main quest from the waypoint save venim_duel: on foot out of Vivec\'s Arena, by two paid silt striders '
             'to Ald-ruhn and on foot to Sarethi Manor, where Athyn Sarethi names the player Hortator of House Redoran '
             'and gives the Ring of the Hortator (B5_RedoranHort 70)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['arena pit']), 'the save\'s place, the Arena Pit'),
                   (r'^assert journal A2_6_Incarnate = 66$', 'the journal A2_6_Incarnate at 66'),
                   (r'^assert journal B5_VenimHort = 50$', 'Bolvyn Venim\'s duel won, B5_VenimHort at 50'),
                   (r'^assert journal B5_RedoranHort = 0$', 'the Hortator not yet named'),
                   (r'^assert item moon_and_star = 1$', 'the Moon-and-Star carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the waypoint save venim_duel of quests/main/from_venim_challenge_to_venim_duel: the six councilors\' '
                   'journals at 50 (B5_VenimHort by the duel), A2_6_Incarnate 66, the Moon-and-Star carried, in the '
                   'Arena Pit'},
        {'id': 'arenaout', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'striderback', 'kind': 'travel', 'speaker': 'adondasi sadalvel', 'from_map': 'vivec_city',
         'row': 'Balmora', 'map': 'balmora', 'hours': 4, 'gold': True,
         'master': 'NPC adondasi sadalvel (reference 363340, cell 3,-9), class Caravaner, AI travel record DODT '
                   '-21318.5 -18232.8 1180.8: Balmora, cell -3,-3, held by the Balmora town map (tools/world_doors.py '
                   'holder); the image\'s travel table: map balmora, 19 gold before the barter, 4 hours'},
        {'id': 'strider', 'kind': 'travel', 'speaker': 'selvil sareloth', 'from_map': 'balmora', 'row': 'Ald-ruhn',
         'map': 'vf0801', 'hours': 4, 'gold': True,
         'master': 'NPC selvil sareloth (reference 270749, cell -3,-3), class Caravaner, AI travel record DODT -17642.6 '
                   '54699.1 2865.9: Ald-ruhn, cell -3,6, on the open world\'s map vf0801 (the v0.0.75-dev2 build\'s '
                   'frame for that cell); 18 gold before the barter, 4 hours'},
        {'id': 'manorroad', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'hortator', 'kind': 'talk', 'speaker': 'athyn sarethi', 'map': MAPS['sarethi manor'],
         'approach': True,
         'steps': (('topic:redoran_hortator', 'redoran hortator'), ('choice:1', 'redoran hortator')),
         'effects': ((r'^Event: Item added \(id: hortatorring, count 1\b',
                      'the Ring of the Hortator: player->additem hortatorring 1'),
                     (r'^Event: Item added \(id: bk_nerevarinenotice, count 1\b',
                      'the public notice: player->additem bk_NerevarineNotice 1'),
                     (r'^Event: Item added \(id: bk_saryoni_note, count 1\b',
                      'the note from the Archcanon: player->additem bk_saryoni_note 1'),
                     (r'^Event: Reputation changed \(now \d+, was \d+\)', 'the reputation raised: player->modReputation 4'),
                     also_sets('B5_RedoranHort', 50), also_sets('B5_RedoranHort', 60), also_sets('B8_MeetVivec', 1)),
         'journal': ('B5_RedoranHort', 70),
         'master': 'DIAL "Redoran Hortator", speaker athyn sarethi, in the master\'s order: the INFOs before need '
                   'C3_DestroyDagoth 50, B5_RedoranHort 70, RedoranMurdered 1 or 2, a choice, or the player in House '
                   'Redoran at Archmaster (INFO 200032101391514425); with B5_MorvaynHort, B5_LlethriHort, '
                   'B5_RamoranHort, B5_VenimHort and B5_SarethiHort at 50 or more INFO 22202199222505414571 answers '
                   '(Choice "Continue" 3); Choice 3: INFO 644392992292611115 (player->additem bk_NerevarineNotice, '
                   'Journal B5_RedoranHort 70, player->additem bk_saryoni_note, Journal B8_MeetVivec 1, Journal '
                   'B5_RedoranHort 50, Journal B5_RedoranHort 60, player->additem hortatorring, player->modReputation 4)'},
        {'id': 'hortatorkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save redoran_hortator)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(B5_RedoranHort\): stage 70 now, finished;', 'B5_RedoranHort read back finished at 70 '
                                                                         '(QSTF in Tribunal.esm and Bloodmoon.esm)'))},
        _HASPHAT[-1]),
}

# Rung 47 (DBG-PLAYTHROUGH-73, MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): the Hlaalu Hortator, Dram Bero's vote. From Sarethi
# Manor on foot to Llether Vari's shop in Ald-ruhn's Manor District (his record: sc_ondusisunhinging x-2, restocking),
# six Scrolls of Ondusi's Unhinging bought two at a time; out of the District to Navam Veran (rung 45's way), his ride
# to Balmora and Selvil Sareloth's to Vivec, each with the gold read before and after; over Vivec's canal walkways to
# St. Olms' upper canton door (466161, cell 4,-12), through St. Olms Plaza to its door down to the Haunted Manor
# (467030) and on foot to the manor's inner door 182002 (lock 50, no key, no owner): Dram Bero's home lies behind it,
# reached as the original has it, by opening a lock nobody holds a key to. The scrolls are cast at it until its lock
# reads 0 (Touch Open 40 to 60: a magnitude of 50 or more opens it, 11 of 21; aw_security_rules.c AW_SecurityOpen); a
# failed cast plays the spell's fail sound and prints no notice; all six failing about 1 run in 86, the cast stage then
# fails. The door is a load door into its own room (to 8145 -265 -427,
# the back part of the path grid), used as a door: the engine's watch counts the load it saw
# (INTERACT-SAME-MAP-DOOR-NOTHING-HAPPENED-75). The hinged door 215629 on the way to Dram Bero is crossed as a player
# crosses it (quests/main/seg_hinged_crossing). Dram Bero asked by his topic row Hlaalu Hortator: with A2_6_Incarnate at
# 50 or more and no Hlaalu councilor dead INFO 1522865202890528796 answers with two Choice rows; the second ("Tell your
# story and ask to be confirmed as Hortator.", Choice 2) is INFO 14934261861041514041: Journal B6_BeroHort 50.
QUESTS['quests/main/from_redoran_hortator_to_bero_vote'] = {
    'title': 'the main quest from the waypoint save redoran_hortator: Open scrolls bought from Llether Vari in Ald-ruhn, '
             'two paid silt striders to Vivec, on foot to St. Olms\' Haunted Manor, its locked inner door opened by the '
             'scrolls, and Dram Bero votes for the player as Hortator of House Hlaalu (B6_BeroHort 50)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['sarethi manor']), 'the save\'s place, Sarethi Manor'),
                   (r'^assert journal A2_6_Incarnate = 66$', 'the journal A2_6_Incarnate at 66'),
                   (r'^assert journal B5_RedoranHort = 70$', 'the Redoran Hortator named, B5_RedoranHort at 70'),
                   (r'^assert journal B6_BeroHort = 0$', 'Dram Bero not yet asked'),
                   (r'^assert item hortatorring = 1$', 'the Ring of the Hortator carried'),
                   (r'^assert item moon_and_star = 1$', 'the Moon-and-Star carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the waypoint save redoran_hortator of quests/main/from_venim_duel_to_redoran_hortator: '
                   'B5_RedoranHort 70, B8_MeetVivec 1, A2_6_Incarnate 66, the Ring of the Hortator and the '
                   'Moon-and-Star carried, in Sarethi Manor'},
        {'id': 'enchroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'scrollbuy', 'kind': 'buy', 'speaker': 'llether vari', 'from_map': MAPS['llether vari'],
         'wares': (('sc_ondusisunhinging', 6),),
         'master': 'NPC llether vari (reference 31900, Ald-ruhn, Llether Vari: Enchanter), class Enchanter Service, his '
                   'record sc_ondusisunhinging x-2 (restocking: two on the page after each trade; Scroll of Ondusi\'s '
                   'Unhinging, Touch Open 40 to 60, value 73): Dram Bero\'s door is locked (50) and no key to it exists'},
        {'id': 'portroad', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'striderback', 'kind': 'travel', 'speaker': 'navam veran', 'from_map': 'vf0801', 'row': 'Balmora',
         'map': 'balmora', 'hours': 4, 'gold': True,
         'master': 'NPC navam veran (reference 8161, cell -3,6), class Caravaner, AI travel record DODT -21320.7 '
                   '-18233.1 1179.0: Balmora, cell -3,-3, held by the Balmora town map (tools/world_doors.py holder); '
                   '18 gold before the barter, 4 hours'},
        {'id': 'stridervivec', 'kind': 'travel', 'speaker': 'selvil sareloth', 'from_map': 'balmora', 'row': 'Vivec',
         'map': 'vivec_city', 'hours': 4, 'gold': True,
         'master': 'NPC selvil sareloth (reference 270749, cell -3,-3), class Caravaner, AI travel record DODT 32206.9 '
                   '-72222.4 1004.6: Vivec, cell 3,-9, held by the Vivec town map (tools/world_doors.py holder); 18 '
                   'gold before the barter, 4 hours'},
        {'id': 'olmsroad', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'beroopen', 'kind': 'cast', 'item': 'sc_ondusisunhinging', 'name': 'Scroll of Ondusi\'s Unhinging',
         'map': MAPS['haunted manor'],
         'lines': ((_UNLOCKED, 'the Haunted Manor\'s inner door unlocked, the game\'s notice (GMST sMagicOpenSuccess)'),),
         'master': 'DOOR in_velothismall_ndoor_01 (reference 182002, Vivec, St. Olms Haunted Manor, to the same room at '
                   '8145 -265 -427), lock 50, no key, no owner (no trespass: aw_security.c trespass needs an owner); '
                   'BOOK sc_ondusisunhinging, Cast Once, Touch Open 40 to 60: a cast opens it when its magnitude '
                   'reaches the lock\'s 50 (aw_security_rules.c AW_SecurityOpen), 11 of the 21 magnitudes'},
        {'id': 'berodoor', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'bero', 'kind': 'talk', 'speaker': 'dram bero', 'map': MAPS['haunted manor'], 'approach': True,
         'steps': (('topic:hlaalu_hortator', 'hlaalu hortator'), ('choice:2', 'hlaalu hortator')),
         'effects': (),
         'journal': ('B6_BeroHort', 50),
         'master': 'DIAL "Hlaalu Hortator", speaker dram bero, in the master\'s order: the INFOs before need a Hlaalu '
                   'councilor dead (Crassius Curio, Nevena Ules, Velanda Omani: B6_BeroHort 5), the whole council at '
                   '50, B6_BeroHort 50 or a choice; with A2_6_Incarnate at 50 or more INFO 1522865202890528796 answers '
                   '(Choice "Ask how a Hortator is chosen." 1, "Tell your story and ask to be confirmed as Hortator." '
                   '2); Choice 2: INFO 14934261861041514041 (Journal B6_BeroHort 50)'},
        {'id': 'berokept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save bero_vote)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(B6_BeroHort\): stage 50 now, active;', 'B6_BeroHort read back active at 50 (no QSTF in '
                                                                   'any master)'))},
        _HASPHAT[-1]),
}

# DBG-PLAYTHROUGH-73, rung 48 (Morrowind.esm): the Urshilaku Nerevarine, the first of the four tribes (the chart's
# order: the Urshilaku first, the others in any order). The Hlaalu and Telvanni Hortators' votes after Dram Bero's wait
# for a persuasion step in automatic dialogue (decided 2026-12-19), so the ladder goes on from the save bero_vote:
# out of St. Olms' Haunted Manor on foot, three paid silt striders from Vivec to Khuul, the run east to the Urshilaku
# camp, and Sul-Matuul's naming in his yurt, row by row as his answers name the next.
QUESTS['quests/main/from_bero_vote_to_urshilaku_nerevarine'] = {
    'title': 'the main quest from the waypoint save bero_vote: out of St. Olms\' Haunted Manor on foot, three paid silt '
             'striders from Vivec to Khuul, a run to the Urshilaku camp, and Sul-Matuul names the player Urshilaku '
             'Nerevarine (B1_UnifyUrshilaku 50, the Teeth)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['haunted manor']), 'the save\'s place, St. Olms\' Haunted Manor'),
                   (r'^assert journal A2_6_Incarnate = 66$', 'the journal A2_6_Incarnate at 66'),
                   (r'^assert journal B6_BeroHort = 50$', 'Dram Bero\'s vote, B6_BeroHort at 50'),
                   (r'^assert journal B1_UnifyUrshilaku = 0$', 'Sul-Matuul\'s naming not begun'),
                   (r'^assert item moon_and_star = 1$', 'the Moon-and-Star carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the waypoint save bero_vote of quests/main/from_redoran_hortator_to_bero_vote: B6_BeroHort 50, '
                   'B5_RedoranHort 70, A2_6_Incarnate 66, the Moon-and-Star and the Ring of the Hortator carried, '
                   'beside Dram Bero in St. Olms\' Haunted Manor'},
        {'id': 'manorout', 'kind': 'road', 'legs': 4, 'walk_from': 1},
        {'id': 'olmsout', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'striderback', 'kind': 'travel', 'speaker': 'adondasi sadalvel', 'from_map': 'vivec_city',
         'row': 'Balmora', 'map': 'balmora', 'hours': 4, 'gold': True,
         'master': 'NPC adondasi sadalvel (reference 363340, cell 3,-9), class Caravaner, AI travel record DODT '
                   '-21318.5 -18232.8 1180.8: Balmora, cell -3,-3, held by the Balmora town map (tools/world_doors.py '
                   'holder); 19 gold before the barter, 4 hours'},
        {'id': 'strider', 'kind': 'travel', 'speaker': 'selvil sareloth', 'from_map': 'balmora', 'row': 'Ald-ruhn',
         'map': 'vf0801', 'hours': 4, 'gold': True,
         'master': 'NPC selvil sareloth (reference 270749, cell -3,-3), class Caravaner, AI travel record DODT -17642.6 '
                   '54699.1 2865.9: Ald-ruhn, cell -3,6, on the open world\'s map vf0801; 18 gold before the barter, '
                   '4 hours'},
        {'id': 'striderkhuul', 'kind': 'travel', 'speaker': 'navam veran', 'from_map': 'vf0801', 'row': 'Khuul',
         'map': 'vf0267', 'hours': 5, 'gold': True,
         'master': 'NPC navam veran (reference 8161, cell -3,6), class Caravaner, AI travel record: Khuul, on the open '
                   'world\'s map vf0267 (rung 33\'s ride); 23 gold before the barter, 5 hours'},
        {'id': 'camp', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'counsel', 'kind': 'talk', 'speaker': 'sul-matuul', 'map': MAPS['ashkhan'], 'approach': True,
         'steps': (('topic:counsel_of_sul-matuul', 'counsel of sul-matuul'), ('choice:1', 'counsel of sul-matuul')),
         'effects': (),
         'journal': ('B1_UnifyUrshilaku', 1),
         'master': 'DIAL "counsel of Sul-Matuul", speaker sul-matuul, A2_6_Incarnate 50 or more: INFO 63316775338521185 '
                   '(Choice "Continue" 1), then INFO 40578834989622568 (Choice 1: Journal B1_UnifyUrshilaku 1); his '
                   'greeting with A2_6_Incarnate at 50 or more names the topic'},
        {'id': 'need', 'kind': 'talk', 'speaker': 'sul-matuul',
         'steps': (('topic:urshilaku_nerevarine', 'urshilaku nerevarine'), ('topic:need', 'need')),
         'effects': (),
         'journal': ('B1_UnifyUrshilaku', 5),
         'master': 'DIAL "Urshilaku Nerevarine", speaker sul-matuul, B1_UnifyUrshilaku 1 or more: INFO '
                   '1973532583132638276 (no result; its text names need and duty; the INFOs before it need 25 or 50); '
                   'DIAL "need": INFO 16141241131273120260 (Journal B1_UnifyUrshilaku 5; its text names the curse of '
                   'Dagoth Ur, the False Gods and the Moon-and-Star)'},
        {'id': 'curse', 'kind': 'talk', 'speaker': 'sul-matuul',
         'steps': (('topic:curse_of_dagoth_ur', 'curse of dagoth ur'),), 'effects': (),
         'journal': ('B1_UnifyUrshilaku', 10),
         'master': 'DIAL "curse of Dagoth Ur", speaker sul-matuul: INFO 28951235932104245 (Journal B1_UnifyUrshilaku '
                   '10)'},
        {'id': 'gods', 'kind': 'talk', 'speaker': 'sul-matuul',
         'steps': (('topic:false_gods', 'false gods'),), 'effects': (),
         'journal': ('B1_UnifyUrshilaku', 15),
         'master': 'DIAL "False Gods", speaker sul-matuul: INFO 411894133082222078 (Journal B1_UnifyUrshilaku 15)'},
        {'id': 'sign', 'kind': 'talk', 'speaker': 'sul-matuul',
         'steps': (('topic:moon-and-star', 'moon-and-star'),), 'effects': (),
         'journal': ('B1_UnifyUrshilaku', 20),
         'master': 'DIAL "Moon-and-Star", speaker sul-matuul: INFO 15768297661664816899 (Journal B1_UnifyUrshilaku '
                   '20); the INFO before it is for the Telvanni'},
        {'id': 'duty', 'kind': 'talk', 'speaker': 'sul-matuul',
         'steps': (('topic:duty', 'duty'),), 'effects': (),
         'journal': ('B1_UnifyUrshilaku', 25),
         'master': 'DIAL "duty", speaker sul-matuul: INFO 2154429080250047345 (Journal B1_UnifyUrshilaku 25)'},
        {'id': 'named', 'kind': 'talk', 'speaker': 'sul-matuul',
         'steps': (('topic:urshilaku_nerevarine', 'urshilaku nerevarine'),),
         'effects': ((r'^Event: Item added \(id: teeth, count 1\b', 'the Teeth carried: player->additem "Teeth" 1'),
                     (r'^Event: Reputation changed \(now \d+, was \d+\)', 'the reputation raised: '
                                                                         'player->modReputation 2')),
         'journal': ('B1_UnifyUrshilaku', 50),
         'master': 'DIAL "Urshilaku Nerevarine", speaker sul-matuul, B1_UnifyUrshilaku 25 or more: INFO '
                   '31000125462503519757 (Journal B1_UnifyUrshilaku 50, ModDisposition 10, Player->ModReputation 2, '
                   'Player->AddItem "Teeth" 1); the INFO before it needs 50'},
        {'id': 'urshilakukept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save urshilaku_nerevarine)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(B1_UnifyUrshilaku\): stage 50 now, finished;', 'B1_UnifyUrshilaku read back finished at '
                                                                          '50 (the add-ons\' QSTF)'))},
        _HASPHAT[-1]),
}

# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 49: the Ahemmusa Nerevarine begun. No silt strider goes to the Ahemmusa camp on
# Azura's Coast; the player's way is the ships along the north coast (Khuul to Dagon Fel, Dagon Fel to Tel Mora), the boat
# over the strait to Vos and a run north (the coordinator's choice of 2026-12-19). The two spare things are sold in Dagon
# Fel, before the second ship (the coordinator's decision of the same day: the fares go through the haggle, so the purse
# the first ship leaves is no margin for the second). The boats' arrival maps are the frames the build's world manifest
# gives those cells (not yet seen in a run).
QUESTS['quests/main/from_urshilaku_nerevarine_to_sinnammu_asked'] = {
    'title': 'the main quest from the waypoint save urshilaku_nerevarine: a run to Khuul\'s dock, paid boats to Dagon Fel, '
             'Tel Mora and Vos with two spare things sold in Dagon Fel, a run to the Ahemmusa camp, a gulakhan\'s '
             'courtesy (B2b_Dutadalk 1), and Sinnammu Mirpal\'s price for the Ahemmusa Nerevarine (B2_AhemmusaSafe 5)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['ashkhan']), 'the save\'s place, the Ashkhan\'s yurt'),
                   (r'^assert journal A2_6_Incarnate = 66$', 'the journal A2_6_Incarnate at 66'),
                   (r'^assert journal B1_UnifyUrshilaku = 50$', 'Sul-Matuul\'s naming, B1_UnifyUrshilaku at 50'),
                   (r'^assert journal B2_AhemmusaSafe = 0$', 'the Ahemmusa not yet asked'),
                   (r'^assert journal B2b_Dutadalk = 0$', 'no gulakhan\'s courtesy shown yet'),
                   (r'^assert item moon_and_star = 1$', 'the Moon-and-Star carried'),
                   (r'^assert item bonebiter_bow_unique = 1$', 'the Bonebiter Bow carried, to be sold'),
                   (r'^assert item sc_vitality = 2$', 'the two Scrolls of Vitality carried, to be sold'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the waypoint save urshilaku_nerevarine of quests/main/from_bero_vote_to_urshilaku_nerevarine: '
                   'B1_UnifyUrshilaku 50, A2_6_Incarnate 66, the Teeth and the Moon-and-Star carried, beside Sul-Matuul '
                   'in the Ashkhan\'s yurt'},
        {'id': 'yurtout', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'shipdagon', 'kind': 'travel', 'speaker': 'talmeni drethan', 'from_map': 'vf0271', 'row': 'Dagon Fel',
         'map': 'vf1539', 'hours': 8, 'gold': True,
         'master': 'NPC talmeni drethan (reference 470782, cell -9,17), class Shipmaster, AI travel record DODT 62679.2 '
                   '184288.9 185.8: Dagon Fel, cell 7,22, on the open world\'s map vf1539 (the frame the build\'s world '
                   'manifest gives that cell); 34 gold before the barter, 8 hours'},
        {'id': 'shop', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'sale', 'kind': 'sell', 'speaker': 'heifnir', 'from_map': MAPS['heifnir'],
         'wares': (('bonebiter_bow_unique', 1), ('sc_vitality', 2)),
         'master': 'NPC heifnir (reference 213222, Dagon Fel, Heifnir: Trader), a Nord, class Trader Service, Barter '
                   'flags 0x369f (weapons, armour, clothing, books, ingredients, lights, repair items, miscellaneous, '
                   'magic items, potions), 700 gold; sold: the Bonebiter Bow of Sul-Senipul (WEAP bonebiter_bow_unique, '
                   'value 105; only Sul-Matuul\'s initiation rite reads it, at A2_1_MeetSulMatuul 40) and the two '
                   'Scrolls of Vitality (BOOK sc_vitality, value 112; no filter or script of the three masters names '
                   'them); no later rung reads either. The House Dagoth cup is kept (Sul-Matuul\'s third trial names it)'},
        {'id': 'shopout', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'shipmora', 'kind': 'travel', 'speaker': 'haema farseer', 'from_map': 'vf1539', 'row': 'Tel Mora',
         'map': 'vf2141', 'hours': 5, 'gold': True,
         'master': 'NPC haema farseer (reference 262179, cell 7,22), class Shipmaster, AI travel record DODT 106921.4 '
                   '117169.1 263.4: Tel Mora, cell 13,14, on the open world\'s map vf2141 (the frame the build\'s world '
                   'manifest gives that cell); 20 gold before the barter, 5 hours'},
        {'id': 'boatvos', 'kind': 'travel', 'speaker': 'tonas telvani', 'from_map': 'vf2141', 'row': 'Vos',
         'map': 'vf2052', 'hours': 0, 'gold': True,
         'master': 'NPC tonas telvani (reference 408177, cell 13,14), class Shipmaster, AI travel record DODT 100663.6 '
                   '114037.3 255.5: Vos, cell 12,13, on the open world\'s map vf2052 (the frame the build\'s world '
                   'manifest gives that cell); 1 gold before the barter, 0 hours'},
        {'id': 'camp', 'kind': 'road', 'legs': 4, 'walk_from': 1},
        {'id': 'courtesy', 'kind': 'talk', 'speaker': 'dutadalk', 'map': MAPS['dutadalk'], 'approach': True,
         'steps': (('topic:nerevarine', 'nerevarine'),),
         'effects': (),
         'journal': ('B2b_Dutadalk', 1),
         'master': 'DIAL "Nerevarine", speaker dutadalk, A2_6_Incarnate 50 or more: INFO 2535824416190717409 (Journal '
                   'B2b_Dutadalk 1; its text names the safe place); Sinnammu Mirpal\'s greeting and Nerevarine INFO '
                   '2903516999280220553 and 1667186542506425804 refuse while B2a_Kausi, B2b_Dutadalk and B2c_Yenammu '
                   'are all below 1'},
        {'id': 'wisewoman', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'safeplace', 'kind': 'talk', 'speaker': 'sinnammu mirpal', 'map': MAPS['sinnammu'], 'approach': True,
         'steps': (('topic:nerevarine', 'nerevarine'), ('choice:2', 'nerevarine'), ('topic:safe_place', 'safe place')),
         'effects': (),
         'journal': ('B2_AhemmusaSafe', 1),
         'master': 'DIAL "Nerevarine", speaker sinnammu mirpal, A2_6_Incarnate 50 or more: INFO 2942412401152945332 '
                   '(Choice "Who is the ashkhan of the Ahemmusa?" 1, "I want the Ahemmusa to name me Nerevarine." 2); '
                   'the INFO before it needs no gulakhan\'s courtesy. Choice 2: INFO 183689411791916645 (no journal; its '
                   'text names the safe place). DIAL "safe place": INFO 2506946612893128418 (Journal B2_AhemmusaSafe 1); '
                   'the INFO before it needs 40'},
        {'id': 'makesafe', 'kind': 'talk', 'speaker': 'sinnammu mirpal',
         'steps': (('topic:make_it_safe', 'make it safe'),), 'effects': (),
         'journal': ('B2_AhemmusaSafe', 5),
         'master': 'DIAL "make it safe", speaker sinnammu mirpal, A2_6_Incarnate 50 or more: INFO 361921234262745713 '
                   '(Journal B2_AhemmusaSafe 5); the INFOs before it need 5 or 40'},
        # the first rung kept as a named save file (mechanics/saves/console_named_save; engine/aga/src/aw_savecmd.c
        # save_file and load_file, their lines by aw_savecmd_rules.c AW_SaveCmdLine): the file the next rung's session
        # loads by its name; an image without the console's saves writes none, and the stage fails for its line
        {'id': 'sinnammukept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/sinnammu_asked\.aws;',
                    'the named save file written (the waypoint save sinnammu_asked)'),
                   (r'^dbg loadgame: loading file saves/files/sinnammu_asked\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B2_AhemmusaSafe\): stage 5 now, active;', 'B2_AhemmusaSafe read back active at 5'))},
        _HASPHAT[-1]),
}

# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 50: the margin for Ald Daedroth bought (the coordinator's decisions of
# 2026-12-19: Hlireni, the witch who calls off the shrine's worshippers, is talked to first; the Shadow Shield's four
# uses of Invisibility take the player past the shrine's foes to her, and a Standard Potion of Invisibility is the margin
# for the uses the shield's charge does not cover; the purse is kept at the bribes' odds by a sale of loot the ladder
# carries, at the same alchemist). Tel Mora's alchemist Daynali Dren is a boat ride across the strait from Vos, the town
# nearest the Ahemmusa camp: the four Standard Restore Agility of rung 15 (no filter or script of the masters names
# them) and the Corprus weepings of rung 23 (only Sul-Matuul's third trial reads them, at A2_6_Incarnate 10, long
# past) are sold on her page, the potion bought on it in a second conversation, and the boats both ways are paid. The
# rung leaves Vos with more gold than it came with (the bribes' odds, tests/test_quest_ladder_hortator.py PotionTests). The
# boats' arrival maps are the frames the build's world manifest gives those cells (not yet seen in a run).
QUESTS['quests/main/from_sinnammu_asked_to_potion_bought'] = {
    'title': 'the main quest from the named save sinnammu_asked: a run from the Ahemmusa camp to Vos, Sedyni Veran\'s '
             'boat to Tel Mora, the Restore Agility potions and the Corprus weepings sold to Daynali Dren and a Standard '
             'Potion of Invisibility bought from her, Tonas Telvani\'s boat back to Vos',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['sinnammu']), 'the save\'s place, the Wise Woman\'s yurt'),
                   (r'^assert journal B2_AhemmusaSafe = 5$', 'Sinnammu Mirpal\'s price asked, B2_AhemmusaSafe at 5'),
                   (r'^assert journal B2b_Dutadalk = 1$', 'the gulakhan\'s courtesy, B2b_Dutadalk at 1'),
                   (r'^assert item p_restore_agility_s = 4$', 'the four Restore Agility potions carried, to be sold'),
                   (r'^assert item ingred_corprus_weepings_01 = 1$', 'the Corprus weepings carried, to be sold'),
                   (r'^assert item p_invisibility_s = 0$', 'no Standard Potion of Invisibility carried yet'),
                   (r'^assert item shadow_shield = 1$', 'the Shadow Shield carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the named save file sinnammu_asked of quests/main/from_urshilaku_nerevarine_to_sinnammu_asked: '
                   'B2_AhemmusaSafe 5, B2b_Dutadalk 1, beside Sinnammu Mirpal in the Wise Woman\'s yurt'},
        {'id': 'dock', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'boatmora', 'kind': 'travel', 'speaker': 'sedyni veran', 'from_map': 'vf2052', 'row': 'Tel Mora',
         'map': 'vf2141', 'hours': 0, 'gold': True,
         'master': 'NPC sedyni veran (reference 262176, cell 12,13), class Shipmaster, AI travel record DODT 106924.6 '
                   '117169.3 263.7: Tel Mora, cell 13,14, on the open world\'s map vf2141 (the frame the build\'s world '
                   'manifest gives that cell); 1 gold before the barter, 0 hours'},
        {'id': 'tower', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'sale', 'kind': 'sell', 'speaker': 'daynali dren', 'from_map': MAPS['daynali'],
         'wares': (('p_restore_agility_s', 4), ('ingred_corprus_weepings_01', 1)),
         'master': 'NPC daynali dren (reference 361697, Tel Mora, Lower Tower), a Dark Elf of House Telvanni, class '
                   'Alchemist Service, Barter flags 0x2110 (potions, apparatus, ingredients), 3999 gold; sold: the four '
                   'Standard Restore Agility (ALCH p_restore_agility_s, value 35; no filter or script of the masters '
                   'names them) and the Corprus weepings (INGR ingred_corprus_weepings_01, value 50; only INFO '
                   '"Third trial" of Sul-Matuul reads it, at A2_6_Incarnate 10); no later rung reads either'},
        {'id': 'potionbuy', 'kind': 'buy', 'speaker': 'daynali dren', 'from_map': MAPS['daynali'],
         'wares': (('p_invisibility_s', 1),),
         'master': 'NPC daynali dren (reference 361697, Tel Mora, Lower Tower), trade services potions; ALCH '
                   'p_invisibility_s (value 35, Invisibility 30 s) in her chest chest_01_v_daynali, reference 361829, '
                   'hers'},
        {'id': 'towerout', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'boatvos', 'kind': 'travel', 'speaker': 'tonas telvani', 'from_map': 'vf2141', 'row': 'Vos',
         'map': 'vf2052', 'hours': 0, 'gold': True,
         'master': 'NPC tonas telvani (reference 408177, cell 13,14), class Shipmaster, AI travel record DODT 100663.6 '
                   '114037.3 255.5: Vos, cell 12,13, on the open world\'s map vf2052 (the frame the build\'s world '
                   'manifest gives that cell); 1 gold before the barter, 0 hours'},
        # kept as the named save file potion_bought (mechanics/saves/console_named_save), which rung 51's session loads
        {'id': 'potionkept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/potion_bought\.aws;',
                    'the named save file written (the waypoint save potion_bought)'),
                   (r'^dbg loadgame: loading file saves/files/potion_bought\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B2_AhemmusaSafe\): stage 5 now, active;', 'B2_AhemmusaSafe read back active at 5'))},
        _HASPHAT[-1]),
}

# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 51: Ald Daedroth made safe (the coordinator's decisions of 2026-12-19). From
# Vos north past the Ahemmusa camp and over the water to Ald Daedroth's island on foot and swimming (the levelled
# slaughterfish fought as every leg fights), into the Daedric shrine unseen: the Standard Potion of Invisibility for the
# Outer Shrine's long hall (its arrival is beyond every foe's reach), the Shadow Shield's four uses for the Inner Shrine,
# the Antechamber and the way back (every door used ends Invisibility, so each arrival with a foe in reach casts again;
# the axe is put back in hand after each cast, MAGIC-SELECT-ITEM-NOT-EQUIPPED-75). Hlireni Indavel is bribed on the
# Persuasion window up to disposition 90 and pleads the Ahemmusa's case (her choice 1: B2_AhemmusaSafe 20, her
# followers told to stand down, fightStopWitches), and outside the door the Ordinator Drores Arvel is told the player
# is there to loot the shrine (his choice 2: 35, fightStopOrdinators). No rest: the macro language cannot gate one on
# the actors' distances, so it waits for REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75 (the rest window's own refusal).
QUESTS['quests/main/from_potion_bought_to_ald_daedroth_safe'] = {
    'title': 'the main quest from the named save potion_bought: on foot and swimming from Vos to Ald Daedroth, the '
             'Daedric shrine passed unseen by a potion and the Shadow Shield, Hlireni Indavel bribed and persuaded to '
             'call off her worshippers, and the Ordinator Drores Arvel told to leave the player alone',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map vf2052$', 'the save\'s place, Vos\' dock'),
                   (r'^assert journal B2_AhemmusaSafe = 5$', 'Sinnammu Mirpal\'s price asked, B2_AhemmusaSafe at 5'),
                   (r'^assert item p_invisibility_s = 1$', 'the Standard Potion of Invisibility carried'),
                   (r'^assert item shadow_shield = 1$', 'the Shadow Shield carried'),
                   (r'^waitfor line "Selected item: Shadow Shield, charge 125\.0 of 125" timeout [0-9.]+$',
                    'the Shadow Shield\'s charge read full'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the named save file potion_bought of quests/main/from_sinnammu_asked_to_potion_bought: '
                   'B2_AhemmusaSafe 5, the Standard Potion of Invisibility bought, on Vos\' dock; ARMO shadow_shield, '
                   'ENCH shadow_shield_en: Cast When Used, Invisibility 20 s and Restore Fatigue 5, cost 25, charge 125'},
        {'id': 'north', 'kind': 'road', 'legs': 5, 'walk_from': 1},
        {'id': 'potion', 'kind': 'use', 'item': 'p_invisibility_s',
         'master': 'ALCH p_invisibility_s, Invisibility 30 s; drunk at the Outer Shrine\'s arrival (local -43 95 92), '
                   'where Oisig (3075 units) and Sloomalah (3487) are beyond their reach of 2400 (Fight 90, the '
                   'disposition term of their 40 toward the player)'},
        {'id': 'outer', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'innercast', 'kind': 'cast', 'item': 'shadow_shield', 'name': 'Shadow Shield', 'map': MAPS['inner shrine'],
         'rearm': 'silver war axe', 'active': SHIELD_ACTIVE,
         'master': 'the Inner Shrine\'s arrival (local 1110 628 12): Eigma 625 units off (Fight 90, reach 2200), the golden '
                   'saint 298973 1874 (Fight 90, reach 2000); ENCH shadow_shield_en, cost 26 at Enchant 5 '
                   '(aw_cast_rules.c AW_CastItemCost)'},
        {'id': 'inner', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'antecast', 'kind': 'cast', 'item': 'shadow_shield', 'name': 'Shadow Shield', 'map': MAPS['antechamber'],
         'rearm': 'silver war axe', 'active': SHIELD_ACTIVE,
         'master': 'the Antechamber\'s arrival (local 8 0 24): the golden saint 299040 759 units off, Je Tee 1633, Kar '
                   'Alber 1640, Kardryn 1824, Brelda Quintella 2192 (all Fight 90)'},
        {'id': 'hlireni', 'kind': 'talk', 'speaker': 'hlireni indavel', 'map': MAPS['antechamber'], 'approach': True,
         'steps': (('persuade:bribe10', (90, 99)), ('topic:player_of_the_game', 'player of the game'),
                   ('choice:1', 'player of the game')),
         'effects': (), 'journal': ('B2_AhemmusaSafe', 20),
         'master': 'DIAL "Player of the Game", speaker hlireni indavel (reference 299042), B2_AhemmusaSafe 1 or more: '
                   'INFO 5931163601306119252 (Choice "Plead the pitiful case of the Ahemmusa." 1, "Offer to spare her '
                   'life ..." 2, "Challenge her to a duel." 3); choice 1 at disposition 90: INFO 4866123242387511643 '
                   '(Journal B2_AhemmusaSafe 20, SetFight 10, startScript fightStopWitches); below 90 and Speechcraft '
                   'under 50: INFO 27337209731899230408 (no journal)'},
        {'id': 'anteoutcast', 'kind': 'cast', 'item': 'shadow_shield', 'name': 'Shadow Shield',
         'map': MAPS['antechamber'], 'rearm': 'silver war axe', 'active': SHIELD_ACTIVE,
         'master': 'after the talk: the golden saint 299040 1880 units from Hlireni Indavel (reach 2000); the witches '
                   'calmed by fightStopWitches'},
        {'id': 'anteout', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'innerbackcast', 'kind': 'cast', 'item': 'shadow_shield', 'name': 'Shadow Shield',
         'map': MAPS['inner shrine'], 'rearm': 'silver war axe', 'active': SHIELD_ACTIVE,
         'master': 'the Inner Shrine from the Antechamber (local 1112 1392 16): the golden saint 298973 1185 units off'},
        {'id': 'innerback', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'outerback', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'drores', 'kind': 'talk', 'speaker': 'drores arvel', 'map': 'vf1997', 'approach': True,
         'steps': (('link:who_are_you', 'who are you'), ('choice:2', 'who are you')),
         'effects': (), 'journal': ('B2_AhemmusaSafe', 35),
         'master': 'NPC drores arvel (reference 160497, cell 11,20, Fight 30), Greeting 1 INFO 25981793133192201 ("Who '
                   'are you, outlander? ..."); DIAL "who are you", A2_6_Incarnate 50 or more: INFO 835328303897027160 '
                   '(Choice "Yes, I\'m here to worship." 1, "No, I\'m here to loot this shrine." 2, "I am the '
                   'Nerevarine ..." 3); choice 2: INFO 510148053121427911 (SetDisposition 50, SetFight 50, Journal '
                   'B2_AhemmusaSafe 35, startScript fightStopOrdinators)'},
        # kept as the named save file ald_daedroth_safe, which rung 52's session loads by its name
        {'id': 'safekept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/ald_daedroth_safe\.aws;',
                    'the named save file written (the waypoint save ald_daedroth_safe)'),
                   (r'^dbg loadgame: loading file saves/files/ald_daedroth_safe\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B2_AhemmusaSafe\): stage 35 now, active;', 'B2_AhemmusaSafe read back active at 35'))},
        _HASPHAT[-1]),
}

# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 52: the Ahemmusa Nerevarine (the coordinator's decisions of 2026-12-19: the
# game's way as it is, W1, and the shield's charge by the game's own Wait in her yurt, G1). From the named save
# ald_daedroth_safe back over the water to the Ahemmusa camp, eight hours waited in the Wise Woman's yurt (the yurt
# forbids sleep) for the Shadow Shield's charge to come back to the two uses the Inner Shrine needs, Sinnammu Mirpal asked
# to accompany the player (her first answer: B2_AhemmusaWalk 10, her AiFollowCell to the Inner Shrine), the walk with her
# out of the yurt, over the water (she water-walks by her record's ability) and through the shrine's doors, the shield
# cast at the Inner Shrine's arrival (the golden saint in reach), the walk to the great statue where her script sets 40
# and greets the player, her naming (50, the Madstone), the shield again and the way out. The escort is judged leg by
# leg (Verdict.escort): left behind, out of the scene, dead or under water fails it with the fault named, never a rerun.
# Not seen in play: whether the engine applies her Water Walking (ACTOR-WATER-WALKING-NOT-APPLIED-75 says it does not:
# the run then fails on the first water leg by that name).
SINNAMMU_FOLLOWER = {'id': 'sinnammu mirpal', 'ref': 131035, 'dies': ('B2_AhemmusaKill', 'B8_Failed_Nerevarine')}
QUESTS['quests/main/from_ald_daedroth_safe_to_ahemmusa_nerevarine'] = {
    'title': 'the main quest from the named save ald_daedroth_safe: back over the water to the Ahemmusa camp, the '
             'Shadow Shield\'s charge waited back in the Wise Woman\'s yurt, Sinnammu Mirpal escorted on foot and over the '
             'water to the great statue in Ald Daedroth\'s Inner Shrine, where she names the player Nerevarine of the '
             'Ahemmusa',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map vf1997$', 'the save\'s place, outside Ald Daedroth by Drores Arvel'),
                   (r'^assert journal B2_AhemmusaSafe = 35$', 'Ald Daedroth made safe, B2_AhemmusaSafe at 35'),
                   (r'^assert item shadow_shield = 1$', 'the Shadow Shield carried'),
                   (r'^waitfor line "Selected item: Shadow Shield, charge " timeout [0-9.]+$',
                    'the Shadow Shield\'s charge read (21 of 125 after rung 51\'s four uses)'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the named save file ald_daedroth_safe of quests/main/from_potion_bought_to_ald_daedroth_safe: '
                   'B2_AhemmusaSafe 35, outside Ald Daedroth; ENCH shadow_shield_en: charge 125, cost 26 a use at the '
                   'player\'s Enchant'},
        {'id': 'south', 'kind': 'road', 'legs': 4, 'walk_from': 1},
        {'id': 'yurtwait', 'kind': 'hours', 'by': 'wait', 'hours': 8, 'charge': ('Shadow Shield', 52),
         'map': MAPS['sinnammu'], 'holds': ('B2_AhemmusaSafe', 35),
         'place': 'Ahemmusa Camp, Wise Woman\'s Yurt: its cell forbids sleep (DATA flags 0x05), the window offers Wait',
         'master': 'GMST fMagicItemRechargePerSecond 0.05; a wait hour is 3600 over the timescale 30 game seconds, 6 '
                   'charge (engine/aga/src/aw_wait.c); two uses of 26 need 52, eight hours give 48 over the 21 left'},
        {'id': 'sinnammu', 'kind': 'talk', 'speaker': 'sinnammu mirpal', 'map': MAPS['sinnammu'], 'approach': True,
         'steps': (('topic:accompany_you', 'accompany you'), ('choice:1', 'accompany you')),
         'effects': (), 'journal': ('B2_AhemmusaWalk', 10),
         'master': 'DIAL "accompany you", speaker sinnammu mirpal, B2_AhemmusaSafe 35 or more: INFO 22911232913039718394 '
                   '(Choice 1 and 2); choice 1: INFO 2682512249265228814 (Journal B2_AhemmusaWalk 10, AiFollowCell '
                   'Player "Ald Daedroth, Inner Shrine" 0 4471 3620 -22, Goodbye); her topic "cross the water" '
                   '(B2_AhemmusaSafe 15) is not asked'},
        {'id': 'out', 'kind': 'road', 'legs': 1, 'walk_from': 1, 'follower': SINNAMMU_FOLLOWER},
        {'id': 'north', 'kind': 'road', 'legs': 3, 'walk_from': 1, 'follower': dict(SINNAMMU_FOLLOWER, water=(1, 2))},
        {'id': 'outer', 'kind': 'road', 'legs': 1, 'walk_from': 1, 'follower': SINNAMMU_FOLLOWER},
        {'id': 'innercast', 'kind': 'cast', 'item': 'shadow_shield', 'name': 'Shadow Shield', 'map': MAPS['inner shrine'],
         'rearm': 'silver war axe', 'active': SHIELD_ACTIVE,
         'master': 'the Inner Shrine\'s arrival (local 1110 628 12): the golden saint 298973 1874 units off (Fight 90, '
                   'reach 2000); Eigma calmed by fightStopWitches'},
        {'id': 'statue', 'kind': 'escorted', 'map': MAPS['inner shrine'], 'follower': SINNAMMU_FOLLOWER,
         'target': 470830, 'journal': ('B2_AhemmusaSafe', 40),
         'place': 'the great statue active_dae_sheogorath_ad (reference 470830, 4414 3537 50)',
         'master': 'mirpalFollow: while her follow runs (GetCurrentAIPackage 3), at its end (GetAIPackageDone) or with '
                   'the player in the Inner Shrine and her within 400 of active_dae_sheogorath_ad: Journal '
                   'B2_AhemmusaSafe 40, ModReputation 1, Say "Thank you.", ForceGreeting, AiWander; her greeting then '
                   'INFO 15251280073006721077 (40 or more, in Ald Daedroth)'},
        {'id': 'named', 'kind': 'talk', 'speaker': 'sinnammu mirpal',
         'steps': (('link:name_you_nerevarine', 'name you nerevarine'),),
         'effects': ((r'^Event: Item added \(id: madstone, count 1\b', 'the Madstone given: AddItem "Madstone" 1'),),
         'journal': ('B2_AhemmusaSafe', 50),
         'master': 'DIAL "name you Nerevarine", speaker sinnammu mirpal, B2_AhemmusaSafe 40 or more: INFO '
                   '212441521742418353 (Journal B2_AhemmusaSafe 50, AiWander, AddItem "Madstone" 1, ModReputation 1, '
                   'ModDisposition 10, StartScript MoveSinnammu)'},
        {'id': 'innerbackcast', 'kind': 'cast', 'item': 'shadow_shield', 'name': 'Shadow Shield',
         'map': MAPS['inner shrine'], 'rearm': 'silver war axe', 'active': SHIELD_ACTIVE,
         'master': 'after the naming, by the statue: the golden saint 298973 about 850 units off (reach 2000)'},
        {'id': 'innerback', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'outerback', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        # kept as the named save file ahemmusa_nerevarine, which the next rung's session loads by its name
        {'id': 'nerevarinekept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/ahemmusa_nerevarine\.aws;',
                    'the named save file written (the waypoint save ahemmusa_nerevarine)'),
                   (r'^dbg loadgame: loading file saves/files/ahemmusa_nerevarine\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B2_AhemmusaSafe\): stage 50 now, ', 'B2_AhemmusaSafe read back at 50'))},
        _HASPHAT[-1]),
}

# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 53: the Zainab Nerevarine begun (Morrowind.esm B3_ZainabBride; the coordinator's
# decisions of 2026-12-20). The masters hold one way for it: Ashkhan Kaushad names the player only for a high-born
# Telvanni bride, bought as a slave in Tel Aruhn; killing him or his wise woman fails the Nerevarine (kaushadNoLore,
# sonummuNoLore: B3_ZainabKill 1, B8_Failed_Nerevarine 1), and his greetings for indexes 10, 14 and 15 belong to a
# ritual challenge no INFO or script sets (cut). His topic "Nerevarine" asks disposition 70 (INFO 67666712799429931);
# below it he scoffs (INFO 1402518176807520906, B3_ZainabBride 1), his wise woman Sonummu Zabamat's counsel names his
# weakness (INFO 287577552860613661, 3, the topic "exquisite shoes"), and the shoes given (INFO 8014268033164926233, 4)
# raise his disposition by 40 with no roll: the original's own hint, the coordinator's pick (K2a). Then his task (5:
# the vampire Calvario). The whole quest costs about 1830 gold at the asked prices (the shoes, the bride's shirt, skirt
# and shoes, the Telvanni Bug Musk, the slave's 1200 and the boats); the ledger carries 105 here. So rung 53 sells, in
# Tel Mora, what no INFO condition or script of the three masters reads after Sul-Matuul's third trial (the reading
# of 2026-12-20 over the INFO conditions, results and scripts of Morrowind.esm, Tribunal.esm and
# Bloodmoon.esm): the House Dagoth cup, the Ring of the Hortator, the four Scrolls of Ondusi's Unhinging left from rung
# 47 and Progress of Truth (its one condition, Caius's orders, needs it absent, long past) to the trader Berwen, and the
# Madstone of the Ahemmusa to the clothier Elegnan once her own gold covers it (the Barter page refuses an offer the
# merchant cannot pay: engine/aga/src/aw_barter_rules.c AW_BarterSell, and dbg barter sell has no lower offer); the
# Teeth of the Urshilaku wait for rung 55 (Maren Uvaren in Tel Aruhn, the page's own maximum sale). Elegnan's wares are
# bought in two conversations around that sale (three first, so her gold covers the Madstone, then the second shoes),
# and the plan holds for any total rung 51's bribes took (the ledger counts the model's 50; the game's rolls decide).
# Kaushad's first pair of shoes is given here; the shirt, the skirt and the second pair are the bride's (rung 55).
QUESTS['quests/main/from_ahemmusa_nerevarine_to_zainab_task'] = {
    'title': 'the main quest from the named save ahemmusa_nerevarine: back over the water to Vos, the boat to Tel Mora, '
             'the tokens no later quest reads sold and the bride\'s clothes bought, the boat back, a run to the Zainab '
             'camp, Ashkhan Kaushad\'s scoff, his wise woman\'s counsel, the exquisite shoes given and his task asked '
             '(B3_ZainabBride 5)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map vf1997$', 'the save\'s place, outside Ald Daedroth'),
                   (r'^assert journal B2_AhemmusaSafe = 50$', 'the Ahemmusa Nerevarine, B2_AhemmusaSafe at 50'),
                   (r'^assert journal B3_ZainabBride = 0$', 'the Zainab not yet asked'),
                   (r'^assert item madstone = 1$', 'the Madstone carried, to be sold'),
                   (r'^assert item teeth = 1$', 'the Teeth carried (sold in rung 55)'),
                   (r'^assert item misc_goblet_dagoth = 1$', 'the House Dagoth cup carried, to be sold'),
                   (r'^assert item hortatorring = 1$', 'the Ring of the Hortator carried, to be sold'),
                   (r'^assert item sc_ondusisunhinging = 4$', 'the four Scrolls of Ondusi\'s Unhinging carried, to be '
                                                              'sold'),
                   (r'^assert item bk_progressoftruth = 1$', 'Progress of Truth carried, to be sold'),
                   (r'^assert item exquisite_shoes_01 = 0$', 'no exquisite shoes carried yet'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the game\'s own gold, beside '
                                                        'the ledger\'s figure)'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the named save file ahemmusa_nerevarine of quests/main/from_ald_daedroth_safe_to_ahemmusa_nerevarine: '
                   'B2_AhemmusaSafe 50, the Madstone given, outside Ald Daedroth'},
        {'id': 'dock', 'kind': 'road', 'legs': 5, 'walk_from': 1},
        {'id': 'boatmora', 'kind': 'travel', 'speaker': 'sedyni veran', 'from_map': 'vf2052', 'row': 'Tel Mora',
         'map': 'vf2141', 'hours': 0, 'gold': True,
         'master': 'NPC sedyni veran (reference 262176, cell 12,13), class Shipmaster, AI travel record DODT 106924.6 '
                   '117169.3 263.7: Tel Mora, cell 13,14, on the open world\'s map vf2141 (the frame the build\'s world '
                   'manifest gives that cell); 1 gold before the barter, 0 hours'},
        {'id': 'shop', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'sale', 'kind': 'sell', 'speaker': 'berwen', 'from_map': MAPS['berwen'],
         'wares': (('sc_ondusisunhinging', 4), ('bk_progressoftruth', 1), ('misc_goblet_dagoth', 1),
                   ('hortatorring', 1)),
         'master': 'NPC berwen (reference 361240, Tel Mora, Berwen: Trader), a Wood Elf of no faction, class Trader '
                   'Service, Barter flags for every kind but spells, 600 gold; sold, the cheaper first: the four Scrolls '
                   'of Ondusi\'s Unhinging (BOOK sc_ondusisunhinging, value 73; no INFO condition or script of the '
                   'masters reads it), Progress of Truth (BOOK bk_progressoftruth, value 150; INFO 1629619842882527404, '
                   'Caius\'s orders, needs it absent), the House Dagoth cup (MISC misc_goblet_dagoth, value 500; INFO '
                   '31828326972765523739, Sul-Matuul\'s third trial, A2_6_Incarnate 10, long past) and the Ring of the '
                   'Hortator (CLOT hortatorring, value 658; only INFO 644392992292611115\'s AddItem names it)'},
        {'id': 'clothier', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'wardrobe', 'kind': 'buy', 'speaker': 'elegnan', 'from_map': MAPS['elegnan'],
         'wares': (('exquisite_shirt_01', 1), ('exquisite_skirt_01', 1), ('exquisite_shoes_01', 1)),
         'master': 'NPC elegnan (reference 361387, Tel Mora, Elegnan: Clothier), a Wood Elf, class Clothier, Barter flags '
                   '0x4 (clothing), 300 gold; her record carries one exquisite_shirt_01 (value 120), exquisite_skirt_01 '
                   '(120) and exquisite_shoes_01 (80), and her closet de_p_closet_02_elegnan (reference 361417, hers) one '
                   'of each more; Savile Imayn\'s INFO 2835389051537227090 asks for the three, and Sonummu Zabamat\'s '
                   'counsel for a pair of shoes'},
        {'id': 'madstone', 'kind': 'sell', 'speaker': 'elegnan', 'from_map': MAPS['elegnan'],
         'wares': (('madstone', 1),),
         'master': 'NPC elegnan (reference 361387): CLOT madstone (Madstone of the Ahemmusa, value 2000; only INFO '
                   '212441521742418353\'s AddItem names it), sold once her gold, 300 and the three wares\' price, covers '
                   'her offer'},
        {'id': 'shoesbuy', 'kind': 'buy', 'speaker': 'elegnan', 'from_map': MAPS['elegnan'],
         'wares': (('exquisite_shoes_01', 1),),
         'master': 'NPC elegnan (reference 361387): the second pair of exquisite_shoes_01 (value 80), from her closet, '
                   'for the bride'},
        {'id': 'clothierout', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'boatvos', 'kind': 'travel', 'speaker': 'tonas telvani', 'from_map': 'vf2141', 'row': 'Vos',
         'map': 'vf2052', 'hours': 0, 'gold': True,
         'master': 'NPC tonas telvani (reference 408177, cell 13,14), class Shipmaster, AI travel record DODT 100663.6 '
                   '114037.3 255.5: Vos, cell 12,13, on the open world\'s map vf2052 (the frame the build\'s world '
                   'manifest gives that cell); 1 gold before the barter, 0 hours'},
        {'id': 'camp', 'kind': 'road', 'legs': 5, 'walk_from': 1},
        {'id': 'scoff', 'kind': 'talk', 'speaker': 'kaushad', 'map': MAPS['kaushad'], 'approach': True,
         'steps': (('topic:nerevarine', 'nerevarine'),),
         'effects': (),
         'journal': ('B3_ZainabBride', 1),
         'master': 'DIAL "Nerevarine", speaker kaushad, A2_6_Incarnate 50 or more, below disposition 70: INFO '
                   '1402518176807520906 (Journal B3_ZainabBride 1); INFO 67666712799429931 before it needs disposition '
                   '70 (his record\'s 50: 49 toward the preset character, test_quest_ladder trade_terms)'},
        {'id': 'wisewoman', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'counsel', 'kind': 'talk', 'speaker': 'sonummu zabamat', 'map': MAPS['sonummu'], 'approach': True,
         'steps': (('topic:counsel', 'counsel'),),
         'effects': ((r'^Event: Topic added \(id: exquisite shoes\)', 'the topic "exquisite shoes" added: addtopic '
                                                                      '"exquisite shoes"'),),
         'journal': ('B3_ZainabBride', 3),
         'master': 'DIAL "Counsel", speaker sonummu zabamat, B3_ZainabBride 1 to 4: INFO 287577552860613661 (addtopic '
                   '"exquisite shoes", Journal B3_ZainabBride 3); the INFOs before it need 22 or 50'},
        {'id': 'ashkhan', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'shoes', 'kind': 'talk', 'speaker': 'kaushad', 'map': MAPS['kaushad'], 'approach': True,
         'steps': (('topic:exquisite_shoes', 'exquisite shoes'),),
         'effects': ((r'^Event: Item removed \(id: exquisite_shoes_01, count 1\b', 'the exquisite shoes given: '
                                                                                   'player->removeitem exquisite_shoes_01 '
                                                                                   '1'),),
         'journal': ('B3_ZainabBride', 4),
         'master': 'DIAL "exquisite shoes", speaker kaushad, A2_6_Incarnate 50 or more, exquisite_shoes_01 carried: INFO '
                   '8014268033164926233 (player->removeitem exquisite_shoes_01 1, Journal B3_ZainabBride 4, '
                   'ModDisposition 40); the INFO before it needs 4'},
        {'id': 'task', 'kind': 'talk', 'speaker': 'kaushad',
         'steps': (('topic:nerevarine', 'nerevarine'), ('choice:2', 'nerevarine'), ('choice:1', 'nerevarine')),
         'effects': (),
         'journal': ('B3_ZainabBride', 5),
         'master': 'DIAL "Nerevarine", speaker kaushad, disposition 70 or more: INFO 67666712799429931 (Choice "Politely '
                   'steer the conversation away from the topic" 1, "Tell your story, show your proofs, and ask to be '
                   'named Nerevarine." 2); choice 2: INFO 196463234774831796 (Choice "Ask Kaushad to set you a task." 5, '
                   '"Persuade Kaushad that you are the one." 6), its first row; choice 5: INFO 92132424381704403 '
                   '(Journal B3_ZainabBride 5: the vampire Calvario in Nerano Ancestral Tomb)'},
        # kept as the named save file zainab_task, which rung 54's session loads by its name
        {'id': 'taskkept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/zainab_task\.aws;',
                    'the named save file written (the waypoint save zainab_task)'),
                   (r'^dbg loadgame: loading file saves/files/zainab_task\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B3_ZainabBride\): stage 5 now, active;', 'B3_ZainabBride read back active at 5'))},
        _HASPHAT[-1]),
}

# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 54: Kaushad's task done (Morrowind.esm B3_ZainabBride; the coordinator's
# decisions of 2026-12-20: Calvario by the automatic fight with autoheal and the ladder's own potions, a fight that
# fails by name). A run north over the Grazelands to Nerano Ancestral Tomb, its path grid's route down through three
# hinged doors (in_velothismall_ndoor_01, closed as placed), each crossed as a player crosses it with the undead
# behind it fought (seg_fought_crossing); the vampire Calvario fought to his death in his own stage, which begins at
# the third door (once it opens the corridor runs straight to his platform, so he may come at the player while it is
# crossed); back through the open doors, the run south, Kaushad's Nerevarine with Calvario dead: the gift he names,
# a high-born Telvanni bride (B3_ZainabBride 22, and in the same answer the lower 20, whose entry is dated while the
# kept index stays 22: aw_mwhost.c host_journal_set), Falura Llervu enabled in Tel Aruhn; then Sonummu Zabamat's
# counsel at 22: the slave market in Tel Aruhn (25). No gold moves: the smugglers' bodies by the route are not
# searched (the ledger needs no more).
_CALVARIO = {408181: 'calvario'}
# the console's read of the player's common diseases (aw_mwhost.c console_function getcommondisease: 1 with any)
ZAINAB_DISEASE = (r'^getcommondisease -> [1-9]', 'a common disease read after Calvario\'s fight')
QUESTS['quests/main/from_zainab_task_to_zainab_bride_asked'] = {
    'title': 'the main quest from the named save zainab_task: a run to Nerano Ancestral Tomb, its hinged doors and '
             'undead fought through, the vampire Calvario killed, Kaushad told and the bride he names asked '
             '(B3_ZainabBride 22), his wise woman\'s counsel: the slave market in Tel Aruhn (25)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['kaushad']), 'the save\'s place, Kaushad\'s yurt'),
                   (r'^assert journal B3_ZainabBride = 5$', 'Kaushad\'s task, B3_ZainabBride at 5'),
                   (r'^assert item exquisite_shirt_01 = 1$', 'the bride\'s exquisite shirt carried'),
                   (r'^assert item exquisite_skirt_01 = 1$', 'the bride\'s exquisite skirt carried'),
                   (r'^assert item exquisite_shoes_01 = 1$', 'the bride\'s exquisite shoes carried'),
                   (r'^assert item teeth = 1$', 'the Teeth carried (sold in rung 55)'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the game\'s own gold, beside '
                                                        'the ledger\'s figure)'),
                   (r'^player->getitemcount p_restore_health_s$', 'the Restore Health potions read from the console '
                                                                  '(what the fights since rung 35 left)'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read'),
                   (r'^player->gethealth$', 'the player\'s health read')),
         'master': 'the named save file zainab_task of quests/main/from_ahemmusa_nerevarine_to_zainab_task: '
                   'B3_ZainabBride 5, the bride\'s clothes carried, in Kaushad\'s yurt'},
        {'id': 'tomb', 'kind': 'road', 'legs': 6, 'walk_from': 1},
        {'id': 'calvario', 'kind': 'fight', 'foes': _CALVARIO, 'by_player': True,
         # QUEST-VERDICT-FIGHT-KILLER-UNREAD-76: his OnDeath read on his body (the console's GetItemCount on him reads
         # his record's things, dead or alive: aw_mwhost.c host_item, AW_ActorItemCount): his record carries no dust
         'lines': ((r'^getitemcount ingred_vampire_dust_01 -> 1$', 'his script Vampire_Berne\'s OnDeath read on his '
                                                                   'body: AddItem "ingred_vampire_dust_01" 1, one '
                                                                   'Vampire Dust there (calvario->GetItemCount)'),),
         'what': 'the vampire Calvario in Nerano Ancestral Tomb, past its third hinged door, who attacks on sight, '
                 'walked to fighting back and fought in this stage',
         'master': 'NPC calvario (reference 408181, Nerano Ancestral Tomb, -1216 1196 -682), an Imperial Acrobat of Clan '
                   'Berne, level 14, health 142, Fight 90, no weapon, armour or spells in his record; script '
                   'Vampire_Berne (the vampire\'s abilities added on its first run, AddItem ingred_vampire_dust_01 on '
                   'his death); his death moves no index: Kaushad\'s INFO 22466138011353127518 reads it (Dead calvario '
                   '1)'},
        {'id': 'back', 'kind': 'road', 'legs': 5, 'walk_from': 1},
        {'id': 'bride', 'kind': 'talk', 'speaker': 'kaushad', 'map': MAPS['kaushad'], 'approach': True,
         'steps': (('topic:nerevarine', 'nerevarine'), ('choice:1', 'nerevarine')),
         'effects': (also_sets('B3_ZainabBride', 20),),
         'journal': ('B3_ZainabBride', 22),
         'master': 'DIAL "Nerevarine", speaker kaushad, B3_ZainabBride 5 or more and Dead calvario 1: INFO '
                   '22466138011353127518 (Choice "Continue" 3), its row; choice 3: INFO 3117512738144743548 (Journal '
                   'B3_ZainabBride 22, Journal B3_ZainabBride 20, "falura llervu"->enable); 20 below the kept 22: its '
                   'entry dated and its notice shown, the index kept at 22 (engine/aga/src/aw_mwhost.c '
                   'host_journal_set)'},
        {'id': 'wisewoman', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'telaruhn', 'kind': 'talk', 'speaker': 'sonummu zabamat', 'map': MAPS['sonummu'], 'approach': True,
         'steps': (('topic:counsel', 'counsel'),),
         'effects': (),
         'journal': ('B3_ZainabBride', 25),
         'master': 'DIAL "Counsel", speaker sonummu zabamat, B3_ZainabBride 22 or more: INFO 1821411532332019224 (Journal '
                   'B3_ZainabBride 25, ShowMap "tel aruhn"); the INFO before it needs 50'},
        # only with a common disease read after Calvario's fight (the coordinator, 2026-12-20): his Berne blood
        # ("Porphyric Hemophilia", a common disease) passes on his blows; cured before it turns into vampirism
        {'id': 'curebuy', 'kind': 'buy', 'speaker': 'sonummu zabamat', 'from_map': MAPS['sonummu'],
         'wares': (('p_cure_common_s', 1),), 'when': ZAINAB_DISEASE,
         'master': 'NPC sonummu zabamat (reference 192882), class Wise Woman Service, Barter flags for potions, 200 gold; '
                   'her record carries p_cure_common_s x-1 (restocking; value 20); SPEL vampire blood berne "Porphyric '
                   'Hemophilia", type 3 (a common disease), which Calvario\'s script Vampire_Berne gives him'},
        {'id': 'cure', 'kind': 'use', 'item': 'p_cure_common_s', 'when': ZAINAB_DISEASE,
         'master': 'ALCH p_cure_common_s (Potion of Cure Common Disease, value 20): Cure Common Disease, which removes '
                   'every type 3 spell the player has, Porphyric Hemophilia among them, before it turns into vampirism'},
        # kept as the named save file zainab_bride_asked, which rung 55's session loads by its name
        {'id': 'bridekept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/zainab_bride_asked\.aws;',
                    'the named save file written (the waypoint save zainab_bride_asked)'),
                   (r'^dbg loadgame: loading file saves/files/zainab_bride_asked\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B3_ZainabBride\): stage 25 now, active;', 'B3_ZainabBride read back active at 25'))},
        _HASPHAT[-1]),
}

QUESTS['quests/main/from_zainab_bride_asked_to_falura_presents'] = {
    'title': 'the main quest from the named save zainab_bride_asked: the run back to Vos, the boat to Tel Aruhn, up '
             'through its Underground to the slave market, Savile Imayn asked (B3_ZainabBride 30, 35), the Teeth sold '
             'and the Telvanni Bug Musk bought, Falura Llervu bought for 1200 (40), her cage opened with the key and '
             'her presents given (45)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['sonummu']), 'the save\'s place, the Wise Woman\'s yurt'),
                   (r'^assert journal B3_ZainabBride = 25$', 'Sonummu Zabamat\'s counsel, B3_ZainabBride at 25'),
                   (r'^assert item exquisite_shirt_01 = 1$', 'the bride\'s exquisite shirt carried'),
                   (r'^assert item exquisite_skirt_01 = 1$', 'the bride\'s exquisite skirt carried'),
                   (r'^assert item exquisite_shoes_01 = 1$', 'the bride\'s exquisite shoes carried'),
                   (r'^assert item teeth = 1$', 'the Teeth carried (sold here)'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the game\'s own gold, beside '
                                                        'the ledger\'s figure)'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read'),
                   (r'^player->gethealth$', 'the player\'s health read')),
         'master': 'the named save file zainab_bride_asked of quests/main/from_zainab_task_to_zainab_bride_asked: '
                   'B3_ZainabBride 25, the bride\'s clothes and the Teeth carried, in the Wise Woman\'s yurt'},
        {'id': 'dock', 'kind': 'road', 'legs': 4, 'walk_from': 1},
        {'id': 'boataruhn', 'kind': 'travel', 'speaker': 'sedyni veran', 'from_map': 'vf2052', 'row': 'Tel Aruhn',
         'map': 'vf2251', 'hours': 4, 'gold': True,
         'master': 'NPC sedyni veran (reference 262176, cell 12,13), class Shipmaster, AI travel record DODT 123303.9 '
                   '41163.9 180.4: Tel Aruhn, cell 15,5, on the open world\'s map vf2251 (the frame the build\'s world '
                   'manifest gives that cell); 19 gold before the barter (the 3D way from her dock, about 76,400 '
                   'units, over fTravelMult 4000), 4 hours (the flat way over fTravelTimeMult 16000)'},
        # the dock's path grid (PGRD "Tel Aruhn", 23 points, up to 736) is not joined to the village's (60 points,
        # from 622), and the land between them climbs at up to 61 degrees: the village's own way up is its Underground,
        # from the stone door above the dock's path (reference 162634) through to its door out (176994), which sets the
        # player down beside the slave market, at the outer door 175650
        {'id': 'under', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'clothes', 'kind': 'talk', 'speaker': 'savile imayn', 'map': 'vf2251', 'approach': True,
         'steps': (('topic:something_special', 'something special'),),
         'effects': (),
         'journal': ('B3_ZainabBride', 30),
         'master': 'DIAL "something special" (her greeting, INFO 899813931117748491, names it), speaker savile imayn '
                   '(reference 175647, outdoors in Tel Aruhn, cell 15,5), B3_ZainabBride 25 or more: INFO '
                   '17711726492724879 (Journal B3_ZainabBride 30: the exquisite shirt, skirt and shoes asked)'},
        {'id': 'coached', 'kind': 'talk', 'speaker': 'savile imayn', 'map': 'vf2251', 'approach': True,
         'steps': (('topic:something_special', 'something special'),),
         'effects': (),
         'journal': ('B3_ZainabBride', 35),
         'master': 'DIAL "something special", speaker savile imayn, B3_ZainabBride 30 or more and the exquisite shirt, '
                   'skirt and shoes carried: INFO 2835389051537227090 (Journal B3_ZainabBride 35: the Telvanni Bug Musk '
                   'asked, from Bildren Areleth in Tel Aruhn)'},
        {'id': 'maren', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        # the original's Max Sale (the coordinator's decision of 2026-12-20): the offer set to the merchant's gold
        {'id': 'teeth', 'kind': 'sell', 'speaker': 'maren uvaren', 'from_map': MAPS['maren'], 'max': True,
         'wares': (('teeth', 1),), 'merchant_gold': 750,
         'master': 'NPC maren uvaren (reference 176759, Tel Aruhn, Maren Uvaren: Enchanter), a Dark Elf of no faction, '
                   'class Enchanter Service, Barter flags 0x1140f (clothing among them), 750 gold; CLOT teeth (Teeth of '
                   'the Urshilaku, value 2400; only INFO 31000125462503519757\'s AddItem names it: the reading of '
                   '2026-12-20), sold by Max Sale at her 750 (dbg barter sell ITEM 1 max)'},
        {'id': 'bildren', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'musk', 'kind': 'buy', 'speaker': 'bildren areleth', 'from_map': MAPS['bildren'],
         'wares': (('potion_t_bug_musk_01', 1),),
         'master': 'NPC bildren areleth (reference 176700, Tel Aruhn, Bildren Areleth: Apothecary), a Dark Elf of no '
                   'faction, class Apothecary Service, Barter flags 0x2110 (potions among them), 325 gold; her record '
                   'carries Potion_T_Bug_musk_01 x-1 (restocking; ALCH, Telvanni Bug Musk, value 100), the perfume '
                   'Savile Imayn names'},
        {'id': 'savile', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'bought', 'kind': 'talk', 'speaker': 'savile imayn', 'map': 'vf2251', 'approach': True,
         'steps': (('topic:something_special', 'something special'), ('choice:1', 'something special')),
         'effects': ((r'^Event: Item added \(id: key_savilecagekey, count 1\b',
                      'the cage\'s key given: player->AddItem "Key_SavileCageKey" 1'),
                     (r'^Event: Item removed \(id: gold_001, count 1200\b',
                      'her price paid: player->removeitem "gold_001" 1200')),
         'journal': ('B3_ZainabBride', 40),
         'master': 'DIAL "something special", speaker savile imayn, B3_ZainabBride 35 or more, the musk and 1200 gold '
                   'carried: INFO 2820723446314879775 (or 726713543322634580 at her disposition 60 or more; Choice "I\'ll '
                   'buy her for 1200 drakes." 2 first in both), its first row; choice 2: INFO 3109297432254624828 '
                   '(player->AddItem "Key_SavileCageKey" 1, AddTopic "Falura Llervu", player->removeitem "gold_001" '
                   '1200, Journal B3_ZainabBride 40)'},
        {'id': 'cage', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'presents', 'kind': 'talk', 'speaker': 'falura llervu', 'map': 'vf2251', 'approach': True,
         'steps': (('topic:falura_llervu', 'falura llervu'), ('choice:1', 'falura llervu'),
                   ('topic:some_presents', 'some presents')),
         'effects': ((r'^Event: Item removed \(id: exquisite_shirt_01, count 1\b', 'the exquisite shirt given'),
                     (r'^Event: Item removed \(id: exquisite_skirt_01, count 1\b', 'the exquisite skirt given'),
                     (r'^Event: Item removed \(id: exquisite_shoes_01, count 1\b', 'the exquisite shoes given'),
                     (r'^Event: Item removed \(id: potion_t_bug_musk_01, count 1\b', 'the Telvanni Bug Musk given')),
         'journal': ('B3_ZainabBride', 45),
         'master': 'DIAL "Falura Llervu" (added by Savile Imayn\'s answer), speaker falura llervu (reference 192881, '
                   'in the slave pod behind door 404059, outdoors in Tel Aruhn), B3_ZainabBride 40 to 44: INFO '
                   '1035178293192931630 (Choice "Continue" 1), its row; choice 1: INFO 9703141368216906 (names "some '
                   'presents"); DIAL "some presents", 40 to 44 with the musk and the three clothes carried: INFO '
                   '605882651780015993 (the four removed, Journal B3_ZainabBride 45)'},
        # kept as the named save file falura_presents, which rung 56's session loads by its name
        {'id': 'faluragift', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/falura_presents\.aws;',
                    'the named save file written (the waypoint save falura_presents)'),
                   (r'^dbg loadgame: loading file saves/files/falura_presents\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B3_ZainabBride\): stage 45 now, active;', 'B3_ZainabBride read back active at 45'))},
        _HASPHAT[-1]),
}

# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 56 (the coordinator's brief of 2026-12-20): Falura Llervu escorted from Tel
# Aruhn to the Zainab camp and presented to Ashkhan Kaushad. From the named save falura_presents beside her opened slave
# pod: her "travel together" and its first row (her AiFollowCell to the Ashkhan's yurt), the walk with her down through
# the Underground (its outer door by the slave market, 175650, and its door out above the dock's path, 176977) to the
# shipmaster Daynas Darys, his boat to Vos (she rides with the player: the first follower pays no fare,
# engine/aga/src/aw_travel_rules.c AW_TravelFare), the walk over the Grazelands to the Ashkhan's yurt by rung 53's
# waypoints, her script's arrival there (47 and her greeting), Kaushad's Telvanni bride (50: the Zainab Thong, the
# naming), her bridegroom (55) and his wedding gift (60). The escort is judged leg by leg and at the ride
# (Verdict.escort): left behind, out of the scene or dead fails it with the fault named, never a rerun. The trapped
# large chest in his yurt (reference 410209) is left alone.
FALURA_FOLLOWER = {'id': 'falura llervu', 'ref': 192881, 'dies': ()}
QUESTS['quests/main/from_falura_presents_to_zainab_nerevarine'] = {
    'title': 'the main quest from the named save falura_presents: Falura Llervu escorted from Tel Aruhn by its '
             'Underground and Daynas Darys\' boat to Vos, then on foot to the Zainab camp, where her script greets the '
             'player in the Ashkhan\'s yurt (B3_ZainabBride 47), Kaushad names the player Zainab Nerevarine with the '
             'Zainab Thong (50), her bridegroom asked (55) and his wedding gift given (60)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map vf2251$', 'the save\'s place, beside the slave pod in Tel Aruhn'),
                   (r'^assert journal B3_ZainabBride = 45$', 'her presents given, B3_ZainabBride at 45'),
                   (r'^assert item key_savilecagekey = 1$', 'the cage\'s key carried (kept, never sold)'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the game\'s own gold, beside '
                                                        'the ledger\'s figure)'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read'),
                   (r'^player->gethealth$', 'the player\'s health read'),
                   (r'^waitfor alive "falura llervu" timeout [0-9.]+$', 'Falura Llervu alive in the scene')),
         'master': 'the named save file falura_presents of quests/main/from_zainab_bride_asked_to_falura_presents: '
                   'B3_ZainabBride 45, her pod opened, beside her in Tel Aruhn'},
        {'id': 'falura', 'kind': 'talk', 'speaker': 'falura llervu', 'map': 'vf2251', 'approach': True,
         'steps': (('topic:travel_together', 'travel together'), ('choice:1', 'travel together')),
         'effects': (), 'journal': None, 'holds': ('B3_ZainabBride', 45),
         'master': 'DIAL "travel together", speaker falura llervu, B3_ZainabBride 45 to 46 and her local followNow 0: '
                   'INFO 13254119051640113484 (Choice "Yes, please accompany me to Zainab camp." 5, "No, you should '
                   'wait here for now." 6), its first row; choice 5: INFO 1985028150171727364 (AiFollowCell Player '
                   '"Zainab Camp, Ashkhan\'s Yurt" 0 -33 366 -252 0, Goodbye), no journal index'},
        # down through the Underground the way rung 55 came up (the dock's path grid is not joined to the village's),
        # then the dock's path to the shipmaster; she follows on every leg
        {'id': 'down', 'kind': 'road', 'legs': 3, 'walk_from': 1, 'follower': FALURA_FOLLOWER},
        {'id': 'boatvos', 'kind': 'travel', 'speaker': 'daynas darys', 'from_map': 'vf2251', 'row': 'Vos',
         'map': 'vf2052', 'hours': 4, 'gold': True, 'follower': FALURA_FOLLOWER,
         'master': 'NPC Daynas Darys (reference 404164, cell 15,4), class Shipmaster, AI travel record DODT 100663.2 '
                   '114038.5 254.1: Vos, cell 12,13, on the open world\'s map vf2052 (the frame the build\'s world '
                   'manifest gives that cell); 19 gold before the barter (the 3D way from his dock, about 76,600 units, '
                   'over fTravelMult 4000), 4 hours (the flat way over fTravelTimeMult 16000); one follower along, who '
                   'rides free as in the original (aw_travel_rules.c AW_TravelFare)'},
        {'id': 'camp', 'kind': 'road', 'legs': 3, 'walk_from': 1, 'follower': FALURA_FOLLOWER},
        {'id': 'arrival', 'kind': 'arrive', 'from_map': 'vf1738', 'map': MAPS['kaushad'], 'follower': 'falura llervu',
         'journal': ('B3_ZainabBride', 47),
         'master': 'FaluraScript: while her follow runs (GetCurrentAiPackage 3), at its end (GetAIPackageDone) or with '
                   'the player in "Zainab Camp, Ashkhan\'s Yurt" (GetPCCell): AiWander 128, Journal B3_ZainabBride 47, '
                   'Say "Thank you.", ForceGreeting; her greeting then INFO 316948654723513950 (Greeting 1, '
                   'B3_ZainabBride 47: names "my bridegroom")'},
        {'id': 'thong', 'kind': 'talk', 'speaker': 'kaushad', 'map': MAPS['kaushad'], 'approach': True,
         'steps': (('topic:telvanni_bride', 'telvanni bride'),),
         'effects': ((r'^Event: Item added \(id: thong, count 1\b', 'the Zainab Thong given: Player->additem "Thong" 1'),),
         'journal': ('B3_ZainabBride', 50),
         'master': 'DIAL "Telvanni bride", speaker kaushad (reference 146608), B3_ZainabBride 47 or more: INFO '
                   '1772430844181427661 (Journal B3_ZainabBride 50, ModDisposition 20, Player->ModReputation 1, '
                   'Player->additem "Thong" 1: named Zainab Nerevarine)'},
        {'id': 'bridegroom', 'kind': 'talk', 'speaker': 'falura llervu', 'map': MAPS['kaushad'], 'approach': True,
         'steps': (('topic:my_bridegroom', 'my bridegroom'),),
         'effects': (),
         'journal': ('B3_ZainabBride', 55),
         'master': 'DIAL "my bridegroom" (named by her greeting at 47), speaker falura llervu, B3_ZainabBride 50 or '
                   'more: INFO 2348257701119331466 (Journal B3_ZainabBride 55)'},
        {'id': 'gift', 'kind': 'talk', 'speaker': 'kaushad', 'map': MAPS['kaushad'], 'approach': True,
         'steps': (('topic:telvanni_bride', 'telvanni bride'),),
         'effects': ((r'^Event: Item added \(id: exquisite_shirt_01_wedding, count 1\b',
                      'his wedding gift given: player->additem "Exquisite_Shirt_01_Wedding" 1'),),
         'journal': ('B3_ZainabBride', 60),
         'master': 'DIAL "Telvanni bride", speaker kaushad, B3_ZainabBride 55 or more: INFO 23585283422667725 '
                   '(Journal B3_ZainabBride 60, player->additem "Exquisite_Shirt_01_Wedding" 1); the INFO before it '
                   'needs 60'},
        # kept as the named save file zainab_nerevarine, which rung 57's session loads by its name
        {'id': 'nerevarinekept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/zainab_nerevarine\.aws;',
                    'the named save file written (the waypoint save zainab_nerevarine)'),
                   (r'^dbg loadgame: loading file saves/files/zainab_nerevarine\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B3_ZainabBride\): stage 60 now, active;', 'B3_ZainabBride read back active at 60'))},
        _HASPHAT[-1]),
}

# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 57 (the coordinator's brief of 2026-12-20, the first of the Erabenimsun's three
# rungs): from the named save zainab_nerevarine in Kaushad's yurt to Manirai, the Erabenimsun's wise woman, by paid
# travel. The run back to Vos (rung 55's legs, from the Ashkhan's yurt), Sedyni Veran's boat to Sadrith Mora, the walk
# from its dock up through the town to Wolverine Hall over the land, never over the strait (the coordinator's route of
# 2026-12-20, read on the path grids by the Telvanni worker: the town's grid and the fort's grounds joined over two map
# borders by short steps off the grid), in by the Imperial Shrine's outer door and its door into the hall, up to
# its Mages Guild and the guide Iniel to the Guild of Mages of Vivec (10 gold, against about 46 for Gals Arethi's boat to
# Ebonheart), out by the Foreign Quarter Plaza and the canton's west door, down the canton's outer ramps over the path
# grid to Adondasi Sadalvel, his silt strider to Molag Mar, then north over the Molag Mar region to the Erabenimsun camp
# by the waypoints of the Telvanni worker's road from the camp to Molag Mar, reversed (no water under any of its legs;
# no lava statics within 750 units of one; the region's leveled creature lists beside them hold blighted kagouti,
# shalk, cliff racers and others up to the player's level, and a skeleton stands at a tomb's entrance by the fifth),
# Manirai's "Nerevarine prophecies" and its Continue (B4_KillWarLovers 5). Kept as the named save erabenimsun_task in
# her yurt, which rung 58's session loads by its name.
QUESTS['quests/main/from_zainab_nerevarine_to_erabenimsun_task'] = {
    'title': 'the main quest from the named save zainab_nerevarine: by paid travel to the Erabenimsun camp (Sedyni '
             'Veran\'s boat to Sadrith Mora, the guild guide Iniel to the Guild of Mages of Vivec, Adondasi Sadalvel\'s '
             'silt strider to Molag Mar, on foot north to the camp) and Manirai\'s answer to the Nerevarine prophecies: '
             'the war-loving Erabenimsun to be killed first (B4_KillWarLovers 5)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['kaushad']), 'the save\'s place, the Ashkhan\'s yurt of the Zainab'),
                   (r'^assert journal B3_ZainabBride = 60$', 'the Zainab Nerevarine, B3_ZainabBride at 60'),
                   (r'^assert item thong = 1$', 'the Zainab Thong carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the game\'s own gold, beside '
                                                        'the ledger\'s figure)'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read'),
                   (r'^player->gethealth$', 'the player\'s health read')),
         'master': 'the named save file zainab_nerevarine of quests/main/from_falura_presents_to_zainab_nerevarine: '
                   'B3_ZainabBride 60, the Zainab Thong carried, in the Ashkhan\'s yurt of the Zainab'},
        {'id': 'dock', 'kind': 'road', 'legs': 4, 'walk_from': 1},
        {'id': 'boatsadrith', 'kind': 'travel', 'speaker': 'sedyni veran', 'from_map': 'vf2052', 'row': 'Sadrith Mora',
         'map': 'vf2332', 'hours': 5, 'gold': True,
         'master': 'NPC sedyni veran (reference 262176, cell 12,13), class Shipmaster, AI travel record DODT 141877.0 '
                   '38613.1 325.0: Sadrith Mora, cell 17,4, on the open world\'s map vf2332 (the frame the build\'s world '
                   'manifest gives that cell); 21 gold before the barter (the 3D way from her dock, about 86,000 units, '
                   'over fTravelMult 4000), 5 hours (the flat way over fTravelTimeMult 16000)'},
        # the walk over the land to Wolverine Hall (the coordinator's route of 2026-12-20): the town's grid part 1 (the
        # dock) to Hleras Gidren's House's door (13359, cell 18,4, a waypoint), on into the fort's grounds (cell 18,3)
        # to the Imperial Shrine's outer door (47976), its door into the hall (479599) and up to the Mages Guild's door
        # (361234); never the swim over the strait (about 3,300 units of water, a slaughterfish beside its line)
        {'id': 'hall', 'kind': 'road', 'legs': 5, 'walk_from': 1},
        {'id': 'guideroad', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'guidevivec', 'kind': 'travel', 'speaker': 'iniel', 'from_map': 'rib0a7ba650e',
         'row': 'Vivec, Guild of Mages', 'map': MAPS['vivec mages'], 'hours': 0, 'gold': True,
         'master': 'NPC iniel (reference 385404, Sadrith Mora, Wolverine Hall: Mage\'s Guild), class Guild Guide, its '
                   'travel record DODT 3.5 1391.3 -385.9 in Vivec, Guild of Mages; 10 gold before the barter, 0 hours'},
        {'id': 'port', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'stridermolag', 'kind': 'travel', 'speaker': 'adondasi sadalvel', 'from_map': 'vivec_city',
         'row': 'Molag Mar', 'map': 'vf2010', 'hours': 4, 'gold': True,
         'master': 'NPC adondasi sadalvel (reference 363340, cell 3,-9), class Caravaner, AI travel record DODT 103448.5 '
                   '-58400.9 1547.9: Molag Mar, cell 12,-8, on the open world\'s map vf2010 (the frame the build\'s world '
                   'manifest gives that cell); 18 gold before the barter (the 3D way from his place, about 72,400 units, '
                   'over fTravelMult 4000), 4 hours (the flat way over fTravelTimeMult 16000)'},
        {'id': 'camp', 'kind': 'road', 'legs': 9, 'walk_from': 1},
        {'id': 'task', 'kind': 'talk', 'speaker': 'manirai', 'map': MAPS['manirai'], 'approach': True,
         'steps': (('topic:nerevarine_prophecies', 'nerevarine prophecies'), ('choice:1', 'nerevarine prophecies')),
         'effects': (),
         'journal': ('B4_KillWarLovers', 5),
         'master': 'DIAL "Nerevarine prophecies", speaker manirai (reference 130640, Erabenimsun Camp, Wise Woman\'s '
                   'Yurt), A2_6_Incarnate 50 or more: INFO 1995418581643631720 (Choice "Continue" 1), its row; choice 1: '
                   'INFO 7363218522289716027 (Journal B4_KillWarLovers 5: Ulath-Pal and his gulakhans Ahaz, Ranabi and '
                   'Ashu-Ahhe to be killed first)'},
        # kept as the named save file erabenimsun_task, which rung 58's session loads by its name
        {'id': 'taskkept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/erabenimsun_task\.aws;',
                    'the named save file written (the waypoint save erabenimsun_task)'),
                   (r'^dbg loadgame: loading file saves/files/erabenimsun_task\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B4_KillWarLovers\): stage 5 now, active;', 'B4_KillWarLovers read back active at 5'))},
        _HASPHAT[-1]),
}

# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 58: Manirai's task done (Morrowind.esm B4_KillWarLovers; the coordinator's
# decisions of 2026-12-20). The four war-loving Erabenimsun killed in their yurts of the camp: Ranabi and Ashu-Ahhe
# taunted on the Persuasion window until each attacks (a taunt stage: the Taunt row's tries by the game's rules, the
# attack its conversation causes), Ulath-Pal by his own answer to the Nerevarine prophecies (SetFight 100, SetDisposition
# 0: he attacks as the talk ends), Ahaz with him or, alive after, taunted; each fought by the automatic fight; their
# gear taken from their bodies, the bonemold pieces the Barbarian uses worn, what rung 60 sells carried unworn. No gold
# moves. Kept as the named save war_lovers_dead in the Ashkhan's yurt, which rung 59's session loads by its name.
# an attack its conversation causes (aw_events.c on_attack; the cause aw_combat.c AW_CombatAggro gives the aggression
# AW_MwscriptSpeakerAggro reads after a persuasion's try or as a talk ends): the speaker by record id and reference
TAUNT_ATTACK = r'^Event: Attack \(attacker: %s, reference %d, .*; cause: its conversation \(Fight '
ERABENIMSUN_YURTS = {'ranabi': 'ri782c68d910', 'ashu-ahhe': 'rie8ae506883', 'ashkhan': 'ri82372b4643',
                     'han-ammu': 'ri17b3b4b439'}
# a war leader's death runs his script WarLoverKill (OnDeath: Journal B4_WarLoverKill 1); Ahaz's need: alive after
# Ulath-Pal's fight (the executor's if on his dead count, its step line)
WAR_LOVER_KILL = (r'^Event: Journal updated \(id: B4_WarLoverKill, index 1\)', 'his script WarLoverKill: B4_WarLoverKill 1')
AHAZ_ALIVE = (r' completed in [0-9.]+ s: if alive "ahaz" \(true, then', 'Ahaz alive after Ulath-Pal\'s fight')
# what rung 60 sells or keeps (msqtelvanni75's start, the coordinator's list of 2026-12-20): carried, never put on in
# the run, since the Sell page lists no thing of which a copy is worn (BARTER-SELL-PAGE-HIDES-WORN-KIND-75)
WAR_LOVERS_UNWORN = ('chitin war axe', 'fireblade', 'bonemold_boots', 'exquisite_shirt_01_wedding', 'bonedancer gauntlet',
                     'boneweave gauntlet', 'bonemold_shield', 'bonemold_towershield', 'racerbeak', 'wind of ahaz',
                     'mountain spirit')
# the unsold pieces carried from the war leaders' bodies, heaviest first (record id, weight; Morrowind.esm), named when
# the load is over Strength x 5
WAR_LOVERS_LOAD = (('mountain spirit', 24), ('bonemold_boots', 16), ('war_axe_airan_ammu', 14.4),
                   ('bonemold_towershield', 13), ('chitin war axe', 12), ('wind of ahaz', 12), ('bonemold_shield', 10),
                   ('racerbeak', 4), ('robe_of_erur_dan', 3), ('heart_of_fire', 1))


def war_lover_taunt(sid, who, ref, room, title):
    """The taunt stage of a war leader (rung 58)."""
    return {'id': sid, 'kind': 'taunt', 'speaker': who, 'ref': ref, 'map': room,
            'master': 'NPC %s (reference %d, %s), Fight %d, disposition 50; the Taunt row of the Persuasion window '
                      '(aw_dial.c AW_DialPersuade: a success lowers the disposition and raises the Fight by at least '
                      '10), AW_MwscriptSpeakerAggro after each try: the attack at 100' % (
                          who, ref, title, 50 if who == 'ahaz' else 30)}


def war_lover_fight(sid, who, ref, loot, what, master):
    """The fight stage of a war leader (rung 58): LOOT the lines of his body searched; killed by the player's own blow,
    shot or spell (QUEST-VERDICT-FIGHT-KILLER-UNREAD-76)."""
    return {'id': sid, 'kind': 'fight', 'foes': {ref: who}, 'what': what, 'master': master, 'by_player': True,
            'lines': ((r'^dbg npcloot: OK: .*\(reference %d\) looted ' % ref, '%s\'s body searched (dbg npcloot)' % who),)
            + tuple((r'^Event: Item added \(id: %s, count \d+\b' % re.escape(i), '%s taken' % i) for i in loot)}


QUESTS['quests/main/from_erabenimsun_task_to_war_lovers_dead'] = {
    'title': 'the main quest from the named save erabenimsun_task: the four war-loving Erabenimsun killed in their yurts '
             '(Ranabi, Ashu-Ahhe and Ahaz taunted on the Persuasion window until they attack, Ulath-Pal by his own '
             'answer), their gear taken (B4_WarLoverKill 1)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['manirai']), 'the save\'s place, Manirai\'s yurt'),
                   (r'^assert journal B4_KillWarLovers = 5$', 'Manirai\'s task, B4_KillWarLovers at 5'),
                   (r'^assert item shadow_shield = 1$', 'the Shadow Shield carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the game\'s own gold, beside '
                                                        'the ledger\'s figure)'),
                   (r'^player->getitemcount p_restore_health_s$', 'the Restore Health potions read from the console'),
                   (r'^dbg inventory kinds$', 'the load carried read (dbg inventory kinds)'),
                   (r'^player->getstrength$', 'the Strength read (the capacity Strength x 5)'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read'),
                   (r'^player->gethealth$', 'the player\'s health read')),
         'master': 'the named save file erabenimsun_task of quests/main/from_zainab_nerevarine_to_erabenimsun_task: '
                   'B4_KillWarLovers 5, in Manirai\'s yurt'},
        {'id': 'ranabiroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        war_lover_taunt('ranabi', 'ranabi', 130678, ERABENIMSUN_YURTS['ranabi'], 'Erabenimsun Camp, Ranabi\'s Yurt'),
        war_lover_fight('ranabifight', 'ranabi', 130678, ('robe_of_erur_dan', 'bonedancer gauntlet', 'boneweave gauntlet',
                                                          'racerbeak'),
                        'the gulakhan Ranabi, who attacks after his taunt, fought in his yurt, his body searched',
                        'NPC ranabi (reference 130678, Erabenimsun Camp, Ranabi\'s Yurt), a Dark Elf Hunter, level 10, '
                        'health 94, Fight 30, flee 30, Summon Skeletal Minion; script WarLoverKill (OnDeath: Journal '
                        'B4_WarLoverKill 1); his inventory: robe_of_erur_dan, bonedancer gauntlet, boneweave gauntlet, '
                        'racerbeak, p_restore_health_c x2 and others, no gold'),
        {'id': 'ashuroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        war_lover_taunt('ashuahhe', 'ashu-ahhe', 130717, ERABENIMSUN_YURTS['ashu-ahhe'],
                        'Erabenimsun Camp, Ashu-Ahhe\'s Yurt'),
        war_lover_fight('ashufight', 'ashu-ahhe', 130717, ('mountain spirit', 'bonemold_greaves', 'bonemold_boots',
                                                           'bonemold_towershield', 'bonemold_gah-julan_pauldron_r',
                                                           'bonemold_gah-julan_pauldron_l', 'chitin war axe'),
                        'the gulakhan Ashu-Ahhe, who attacks after his taunt, fought in his yurt, his body searched',
                        'NPC ashu-ahhe (reference 130717, Erabenimsun Camp, Ashu-Ahhe\'s Yurt), a Dark Elf Champion, '
                        'level 15, health 153, Fight 30, flee 30; script WarLoverKill; his inventory: Mountain Spirit, '
                        'bonemold_greaves, bonemold_boots, bonemold_towershield, the Gah-Julan pauldrons, chitin war axe, '
                        'p_restore_health_c x2 and clothes, no gold'),
        {'id': 'gear', 'kind': 'use',
         'uses': (('equip', 'bonemold_greaves', 1), ('equip', 'bonemold_gah-julan_pauldron_l', 1),
                  ('equip', 'bonemold_gah-julan_pauldron_r', 1)),
         'master': 'ARMO bonemold_greaves (medium, armour 15), bonemold_gah-julan_pauldron_l and _r (medium, armour 17)'},
        {'id': 'ashkhanroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'ulathpal', 'kind': 'talk', 'speaker': 'ulath-pal', 'map': ERABENIMSUN_YURTS['ashkhan'], 'approach': True,
         'steps': (('topic:nerevarine_prophecies', 'nerevarine prophecies'),),
         'effects': ((TAUNT_ATTACK % ('ulath-pal', 130778), 'Ulath-Pal attacks as the talk ends (his answer\'s SetFight '
                                                            '100)'),),
         'journal': None, 'holds': ('B4_KillWarLovers', 5),
         'master': 'DIAL "Nerevarine prophecies", speaker ulath-pal (reference 130778, Erabenimsun Camp, Ashkhan\'s Yurt), '
                   'B4_KillWarLovers 1 or more: INFO 21398285731128014568 (SetFight 100, SetDisposition 0), no journal '
                   'index; the Fight takes effect as the talk ends (aw_dialwin.c closed)'},
        # QUEST-VERDICT-FIGHT-KILLER-UNREAD-76: Ahaz (AI follow ulath-pal) may join this fight; when he dies in it, the
        # player's kill of him is read here (spec 'joins'), else in his own stage ahazfight
        dict(war_lover_fight('warlovers', 'ulath-pal', 130778, ('war_axe_airan_ammu', 'bonemold_cuirass',
                                                                'bonemold_shield', 'bonemold_bracer_right',
                                                                'bonemold_bracer_left'),
                             'Ashkhan Ulath-Pal, who attacks after his answer, fought in his yurt with Ahaz if he joins, '
                             'his body searched',
                             'NPC ulath-pal (reference 130778, Erabenimsun Camp, Ashkhan\'s Yurt), a Dark Elf Champion, '
                             'level 15, health 139, Fight 50, flee 0, Heavy Burden on touch and resistances; script '
                             'WarLoverKill; his inventory: war_axe_airan_ammu, bonemold_cuirass, bonemold_shield, '
                             'bonemold_boots, the bonemold bracers and clothes, no gold; AI follow ahaz'),
             joins={130780: 'ahaz'}),
        dict(war_lover_taunt('ahaz', 'ahaz', 130780, ERABENIMSUN_YURTS['ashkhan'], 'Erabenimsun Camp, Ashkhan\'s Yurt'),
             when=AHAZ_ALIVE),
        {'id': 'ahazfight', 'kind': 'fight', 'foes': {130780: 'ahaz'}, 'when': AHAZ_ALIVE, 'by_player': True,
         'what': 'the gulakhan Ahaz, alive after Ulath-Pal\'s fight, taunted and fought in the Ashkhan\'s yurt',
         'master': 'NPC ahaz (reference 130780, Erabenimsun Camp, Ashkhan\'s Yurt), a Dark Elf Champion, level 12, health '
                   '119, Fight 50, flee 0, healing, shock shield and calming spells; script WarLoverKill (OnDeath: '
                   'Journal B4_WarLoverKill 1, which Ranabi\'s death already set: the same index again dates no entry '
                   'and prints no line, aw_mwhost.c host_journal_set, so his OnDeath leaves nothing to read; the kept '
                   'stage reads the index at 1); AI follow ulath-pal'},
        {'id': 'armour', 'kind': 'use',
         'uses': (('equip', 'bonemold_cuirass', 1), ('equip', 'bonemold_bracer_left', 1),
                  ('equip', 'bonemold_bracer_right', 1)),
         'master': 'ARMO bonemold_cuirass (medium, armour 16), bonemold_bracer_left and _right (medium, armour 15)'},
        # kept as the named save file war_lovers_dead, which rung 59's session loads by its name
        {'id': 'warkept', 'kind': 'kept', 'load': WAR_LOVERS_LOAD, 'unworn': WAR_LOVERS_UNWORN,
         'lines': ((r'^dbg npcloot: OK: .*\(reference 130780\) looted ', 'Ahaz\'s body searched (dbg npcloot)'),
                   (r'^Event: Item added \(id: heart_of_fire, count 1\b', 'the Heart of Fire taken'),
                   (r'^dbg savegame: saved file saves/files/war_lovers_dead\.aws;',
                    'the named save file written (the waypoint save war_lovers_dead)'),
                   (r'^dbg loadgame: loading file saves/files/war_lovers_dead\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B4_KillWarLovers\): stage 5 now, active;', 'B4_KillWarLovers read back active at 5'))},
        _HASPHAT[-1]),
}

# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 59: the Erabenimsun Nerevarine (Morrowind.esm B4_KillWarLovers 10 to 55; the
# coordinator's decisions of 2026-12-20). Manirai told the war leaders are dead (10); Han-Ammu, with the weapon put
# away, bribed on the Persuasion window to disposition 90, then given the robe and the amulet and shown the axe as his
# dialogue asks (the axe's choice at 90 gives it back: B4_WarAxe 5, 43), made ashkhan and asked to name the Nerevarine
# (50, ModReputation 1); Manirai's Seizing of the Erabenimsun (55). The purse pays the bribes: a run whose purse empties
# before 90 fails by name, never retried behind the run's back (the ladder plays the rung again from its save, as a
# player reloads). Kept as the named save erabenimsun_nerevarine in Manirai's yurt, which rung 60 loads by its name.
# the unsold pieces carried at the save, heaviest first: rung 58's, less the robe and the amulet given to Han-Ammu
NEREVARINE_LOAD = tuple(p for p in WAR_LOVERS_LOAD if p[0] not in ('robe_of_erur_dan', 'heart_of_fire'))
QUESTS['quests/main/from_war_lovers_to_erabenimsun_nerevarine'] = {
    'title': 'the main quest from the named save war_lovers_dead: Manirai told, Han-Ammu bribed to disposition 90 and '
             'given the tokens, made ashkhan and the Nerevarine named, the Seizing of the Erabenimsun given '
             '(B4_KillWarLovers 55)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(ERABENIMSUN_YURTS['ashkhan']), 'the save\'s place, the Ashkhan\'s yurt'),
                   (r'^assert journal B4_KillWarLovers = 5$', 'Manirai\'s task, B4_KillWarLovers at 5'),
                   (r'^assert journal B4_WarLoverKill = 1$', 'a war leader killed, B4_WarLoverKill 1'),
                   (r'^waitfor dead "ulath-pal" timeout [0-9.]+$', 'Ulath-Pal dead'),
                   (r'^assert item robe_of_erur_dan = 1$', 'the Robe of Erur-Dan carried'),
                   (r'^assert item heart_of_fire = 1$', 'Sanit-Kil\'s Heart of Fire carried'),
                   (r'^assert item war_axe_airan_ammu = 1$', 'the War Axe of Airan-Ammu carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the game\'s own gold, beside '
                                                        'the ledger\'s figure; it pays Han-Ammu\'s bribes)'),
                   (r'^player->getitemcount p_restore_health_s$', 'the Restore Health potions read from the console'),
                   (r'^dbg inventory kinds$', 'the load carried read (dbg inventory kinds)'),
                   (r'^player->getstrength$', 'the Strength read (the capacity Strength x 5)'),
                   (r'^waitfor line "\(silver war axe\)" timeout [0-9.]+$', 'the silver war axe readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read'),
                   (r'^player->gethealth$', 'the player\'s health read')),
         'master': 'the named save file war_lovers_dead of quests/main/from_erabenimsun_task_to_war_lovers_dead: '
                   'B4_KillWarLovers 5, the four war leaders dead, in the Ashkhan\'s yurt'},
        {'id': 'maniroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'manirai', 'kind': 'talk', 'speaker': 'manirai', 'map': MAPS['manirai'], 'approach': True,
         'steps': (('topic:nerevarine_prophecies', 'nerevarine prophecies'),),
         'effects': (),
         'journal': ('B4_KillWarLovers', 10),
         'master': 'DIAL "Nerevarine prophecies", speaker manirai (reference 130640, Erabenimsun Camp, Wise Woman\'s '
                   'Yurt), B4_KillWarLovers 5 or more and Ulath-Pal, Ashu-Ahhe, Ahaz and Ranabi dead: INFO '
                   '2183088992902716713 (Journal B4_KillWarLovers 10: Han-Ammu to be persuaded to become ashkhan)'},
        {'id': 'hanroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'hanammu', 'kind': 'talk', 'speaker': 'han-ammu', 'map': ERABENIMSUN_YURTS['han-ammu'], 'approach': True,
         'steps': (('persuade:bribe10', (90, 99)), ('topic:nerevarine_prophecies', 'nerevarine prophecies'),
                   ('topic:want_to_be_ashkhan', 'want to be ashkhan'), ('choice:1', 'want to be ashkhan'),
                   ('topic:want_to_be_ashkhan', 'want to be ashkhan'), ('choice:1', 'want to be ashkhan'),
                   ('topic:want_to_be_ashkhan', 'want to be ashkhan'), ('choice:1', 'want to be ashkhan'),
                   ('topic:name_you_nerevarine', 'name you nerevarine')),
         'effects': ((r'^Event: Item removed \(id: robe_of_erur_dan, count 1\b', 'the Robe of Erur-Dan given'),
                     (r'^Event: Journal updated \(id: B4_Robe, index 1\)', 'B4_Robe 1 (the robe given)'),
                     (r'^Event: Item removed \(id: heart_of_fire, count 1\b', 'Sanit-Kil\'s Heart of Fire given'),
                     (r'^Event: Journal updated \(id: B4_HeartFire, index 1\)', 'B4_HeartFire 1 (the amulet given)'),
                     (r'^Event: Journal updated \(id: B4_WarAxe, index 5\)', 'B4_WarAxe 5 (the axe kept, at 90)'),
                     (r'^Event: Journal updated \(id: B4_KillWarLovers, index 43\)', 'B4_KillWarLovers 43 (ashkhan)')),
         'journal': ('B4_KillWarLovers', 50),
         'master': 'NPC han-ammu (reference 130822, Erabenimsun Camp, Han-Ammu\'s Yurt), a Dark Elf Herder of level 11, '
                   'disposition 50 (49 derived toward the preset character, 44 with a weapon drawn); DIAL "Nerevarine '
                   'prophecies", the four dead: INFO 305152001295328041 (its text names "want to be ashkhan"); DIAL "want '
                   'to be ashkhan": the robe INFO 1279427268303017224 (Choice "Give ..." 1, "Show ..." 2), choice 1: INFO '
                   '4632179002099111463 (removeitem Robe_of_Erur_Dan, Journal B4_Robe 1); the amulet INFO '
                   '2537823050999732108, choice 1: INFO 1212214332573233 (removeitem Heart_of_Fire, B4_HeartFire 1); the '
                   'axe INFO 150123392780630940, choice 1 at disposition 90 with B4_Robe and B4_HeartFire 1: INFO '
                   '285243702299527239 (Journal B4_WarAxe 5, B4_KillWarLovers 43, modDisposition 10; the axe kept); '
                   'DIAL "name you Nerevarine", B4_KillWarLovers 35 or more: INFO 2540886782558121314 (Journal '
                   'B4_KillWarLovers 50, Player->ModReputation 1)'},
        {'id': 'backroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'seizing', 'kind': 'talk', 'speaker': 'manirai', 'map': MAPS['manirai'], 'approach': True,
         'steps': (('topic:seizing_of_the_erabenimsun', 'seizing of the erabenimsun'),),
         'effects': ((r'^Event: Item added \(id: seizing, count 1\b', 'the Seizing of the Erabenimsun given'),),
         'journal': ('B4_KillWarLovers', 55),
         'master': 'DIAL "Seizing of the Erabenimsun", speaker manirai (reference 130640), B4_KillWarLovers 50 or more: '
                   'INFO 2090914198831011425 (Journal B4_KillWarLovers 55, player->additem "Seizing" 1, modDisposition '
                   '10); CLOT Seizing, "The Seizing of the Erabenimsun", value 1000, weight 1'},
        # kept as the named save file erabenimsun_nerevarine, which rung 60's session loads by its name
        {'id': 'nerevarinekept', 'kind': 'kept', 'load': NEREVARINE_LOAD, 'unworn': WAR_LOVERS_UNWORN,
         'lines': ((r'^dbg savegame: saved file saves/files/erabenimsun_nerevarine\.aws;',
                    'the named save file written (the waypoint save erabenimsun_nerevarine)'),
                   (r'^dbg loadgame: loading file saves/files/erabenimsun_nerevarine\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B4_KillWarLovers\): stage 55 now, finished;', 'B4_KillWarLovers read back finished at 55 '
                                                                          '(the add-ons\' QSTF)'))},
        _HASPHAT[-1]),
}

# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 60, the first of the Telvanni Hortator's seven (the coordinator's decisions of
# 2026-12-20): from the named save rung 59 leaves in the Erabenimsun camp, the road to Molag Mar, the war lovers' loot
# that no later rung keeps sold there (the coordinator's decision of 2026-12-20: the Telvanni rungs cost more than the
# purse rung 59 leaves), three boats to Tel Mora, the Levitation bought, the flight up the Lower Tower, Mistress Dratha
# bribed and her vote, the way down
QUESTS['quests/main/from_erabenimsun_nerevarine_to_dratha_vote'] = {
    'title': 'the main quest from the named save erabenimsun_nerevarine: the road south over the Molag Amur to Molag Mar, '
             'the war lovers\' spare weapons, gauntlets, shield and boots and the unused scrolls and gift sold to '
             'Vasesius Viciulus and the Mountain Spirit to Hakar the Candle, the boats to Tel Branora, Sadrith Mora and Tel Mora, two Rising Force Potions bought '
             'from Daynali Dren, the flight up the Lower Tower, Mistress Dratha bribed to 80 and her vote '
             '(B7_DrathaHort 60) with the Golden Saint scroll, the drop and the way down to Tel Mora\'s dock',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map rifc8a9ce4a6$', 'the save\'s place, the Wise Woman\'s yurt of the Erabenimsun camp'),
                   (r'^assert journal B4_KillWarLovers = 55$', 'the Erabenimsun Nerevarine, B4_KillWarLovers at 55'),
                   (r'^assert journal B7_DrathaHort = 0$', 'Mistress Dratha not yet asked'),
                   (r'^assert item war_axe_airan_ammu = 1$', 'the War Axe of Airan-Ammu carried'),
                   (r'^assert item "mountain spirit" = 1$', 'Ashu-Ahhe\'s Mountain Spirit carried (sold at Molag Mar)'),
                   (r'^assert item "bonedancer gauntlet" = 1$', 'Ranabi\'s Bonedancer Gauntlet carried (sold)'),
                   (r'^assert item "boneweave gauntlet" = 1$', 'Ranabi\'s Boneweave Gauntlet carried (sold)'),
                   (r'^assert item bonemold_shield = 1$', 'Ulath-Pal\'s Bonemold Shield carried (sold)'),
                   (r'^assert item bonemold_towershield = 1$', 'Ashu-Ahhe\'s Bonemold Tower Shield carried (kept)'),
                   (r'^assert item bonemold_boots = 2$', 'both pairs of Bonemold Boots carried (the spare sold)'),
                   (r'^assert item "chitin war axe" = 1$', 'Ashu-Ahhe\'s Chitin War Axe carried (sold)'),
                   (r'^assert item racerbeak = 1$', 'Ranabi\'s Racerbeak carried (sold)'),
                   (r'^assert item "wind of ahaz" = 1$', 'Ahaz\'s Wind of Ahaz carried (sold)'),
                   (r'^assert item fireblade = 1$', 'Sharn gra-Muzgob\'s Fireblade carried (sold)'),
                   (r'^assert item exquisite_shirt_01_wedding = 1$', 'Ashkhan Kaushad\'s Wedding Gift carried (sold)'),
                   (r'^assert item sc_almsiviintervention = 1$', 'the Scroll of Almsivi Intervention carried (sold)'),
                   (r'^assert item sc_divineintervention = 2$', 'the two Scrolls of Divine Intervention carried '
                                                                 '(sold)'),
                   (r'^assert item p_levitation_q = 1$', 'the Quality Levitation of rung 28 still carried'),
                   (r'^assert item sc_summongoldensaint = 0$', 'no Golden Saint scroll yet'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the game\'s own gold, beside '
                                                        'the ledger\'s figure)'),
                   (r'^waitfor line "dbg ready: weapon: OK" timeout [0-9.]+$', 'a weapon readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the named save file erabenimsun_nerevarine of '
                   'quests/main/from_war_lovers_to_erabenimsun_nerevarine: B4_KillWarLovers 55, in the Wise Woman\'s '
                   'yurt of the Erabenimsun camp beside Manirai'},
        {'id': 'port', 'kind': 'road', 'legs': 10, 'walk_from': 1},
        {'id': 'shop', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'spares', 'kind': 'sell', 'speaker': 'vasesius viciulus', 'from_map': MAPS['vasesius'],
         'wares': (('chitin war axe', 1), ('fireblade', 1), ('sc_almsiviintervention', 1), ('sc_divineintervention', 2),
                   ('bonemold_boots', 1), ('exquisite_shirt_01_wedding', 1), ('bonedancer gauntlet', 1),
                   ('boneweave gauntlet', 1), ('bonemold_shield', 1), ('racerbeak', 1), ('wind of ahaz', 1)),
         'master': 'NPC vasesius viciulus (reference 248440, Molag Mar, Vasesius Viciulus: Trader), an Imperial of no '
                   'faction, class Trader Service, Barter flags for weapons, armour, clothing, books, miscellaneous and '
                   'magic items, 1000 gold; sold, the cheapest first: Ashu-Ahhe\'s WEAP "chitin war axe" (value 19), '
                   'WEAP fireblade '
                   '(value 25, only Sharn gra-Muzgob\'s AddItem names it), BOOK sc_almsiviintervention and '
                   'sc_divineintervention (value 63 each; the run uses no Intervention), the Bonemold Boots (ARMO '
                   'bonemold_boots, value 100) of Ulath-Pal, the other pair kept, CLOT exquisite_shirt_01_wedding '
                   '(Ashkhan\'s Wedding Gift, value 120, only Ashkhan Kaushad\'s AddItem names it), Ranabi\'s Bonedancer '
                   'Gauntlet and Boneweave Gauntlet (ARMO, value 130 each), Ulath-Pal\'s Bonemold Shield (ARMO '
                   'bonemold_shield, value 170), Ranabi\'s Racerbeak (WEAP, value 260) and Ahaz\'s Wind of Ahaz (WEAP, '
                   'value 380); the Bonemold Cuirass and Tower Shield kept; no INFO condition and no script of the three '
                   'masters reads any of them'},
        {'id': 'smithy', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'cuirass', 'kind': 'sell', 'speaker': 'hakar the candle', 'from_map': MAPS['hakar'],
         'wares': (('mountain spirit', 1),),
         'master': 'NPC hakar the candle (reference 248395, Molag Mar, Redoran Stronghold), a Nord of no faction, class '
                   'Smith, Barter flags for weapons, armour and repair items, 1300 gold; sold: Ashu-Ahhe\'s Mountain '
                   'Spirit (ARMO "mountain spirit", a cuirass, value 3600, enchanted protector_en), which no INFO '
                   'condition or result and no script of the three masters names'},
        {'id': 'dock', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'boatbranora', 'kind': 'travel', 'speaker': 'rindral dralor', 'from_map': 'vf2080', 'row': 'Tel Branora',
         'map': 'vf2154', 'hours': 2, 'gold': True,
         'master': 'NPC rindral dralor (reference 273856, cell 13,-8), a Dark Elf Rogue with the Travel service, AI travel '
                   'record DODT 119153.2 -102118.3 155.0: Tel Branora, cell 14,-13, on the open world\'s map vf2154 (the '
                   'frame the build\'s world manifest gives that cell); 10 gold before the barter, 2 hours'},
        {'id': 'boatsadrith', 'kind': 'travel', 'speaker': 'nireli farys', 'from_map': 'vf2154', 'row': 'Sadrith Mora',
         'map': 'vf2332', 'hours': 8, 'gold': True,
         'master': 'NPC nireli farys (reference 470780, cell 14,-13), class Shipmaster, AI travel record DODT 141880.2 '
                   '38646.4 315.3: Sadrith Mora, cell 17,4, on the open world\'s map vf2332; 35 gold before the barter, '
                   '8 hours'},
        {'id': 'boatmora', 'kind': 'travel', 'speaker': 'gals arethi', 'from_map': 'vf2332', 'row': 'Tel Mora',
         'map': 'vf2141', 'hours': 5, 'gold': True,
         'master': 'NPC gals arethi (reference 262172, cell 17,4), class Shipmaster, AI travel record DODT 106927.9 '
                   '117172.4 262.8: Tel Mora, cell 13,14, on the open world\'s map vf2141; 21 gold before the barter, '
                   '5 hours'},
        {'id': 'tower', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'levbuy', 'kind': 'buy', 'speaker': 'daynali dren', 'from_map': MAPS['daynali'],
         'wares': (('p_levitation_s', 1), ('p_levitation_e', 1)),
         'master': 'NPC daynali dren (reference 361697, Tel Mora, Lower Tower), trade services potions; her chest '
                   'chest_01_v_daynali (reference 361829, hers) holds one ALCH p_levitation_s (Standard Rising Force '
                   'Potion, value 35, Levitate 10 for 30 s) and her crate crate_01_tmtower (reference 361738, hers) one '
                   'ALCH p_levitation_e (Exclusive Rising Force Potion, value 175, Levitate 20 for 60 s); the original\'s '
                   'trade window offers a merchant\'s owned containers (BARTER-STOCK-OWNED-CONTAINERS-MISSING-75)'},
        {'id': 'ascent', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'upper', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'dratha', 'kind': 'talk', 'speaker': 'dratha', 'map': MAPS['dratha'], 'approach': True,
         'steps': (('persuade:bribe100', (80, 25)), ('topic:telvanni_hortator', 'telvanni hortator'),
                   ('choice:1', 'telvanni hortator'), ('choice:1', 'telvanni hortator')),
         'effects': (also_sets('B7_DrathaHort', 30),
                     (r'^Event: Item added \(id: sc_summongoldensaint, count 1\b', 'the Golden Saint scroll given: '
                                                                                   'Player->AddItem '
                                                                                   '"sc_summongoldensaint" 1')),
         'journal': ('B7_DrathaHort', 60),
         'master': 'DIAL "Telvanni Hortator", speaker dratha (reference 362289, Tel Mora, Upper Tower), A2_6_Incarnate 50 '
                   'or more, the player not of her sex, disposition 80: INFO 3612301291764127765 (Choice "Hurl yourself '
                   'at her feet and plead for a hearing." 1, "Strike a manly pose and wink invitingly." 2, "Leave before '
                   'something terrible happens." 3); choice 1: INFO 15647131411600330980 (Journal B7_DrathaHort 30, '
                   'Choice "Continue with your story." 4); choice 4: INFO 220831367616332370 (Journal B7_DrathaHort 60, '
                   'Player->AddItem "sc_summongoldensaint" 1); below 80 INFO 2021531528475916507 or '
                   '2479317830234164674 (Journal B7_DrathaHort 30, Goodbye)'},
        {'id': 'down', 'kind': 'road', 'legs': 6, 'walk_from': 1},
        # kept as the named save file dratha_vote, which rung 61's session loads by its name
        {'id': 'votekept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/dratha_vote\.aws;',
                    'the named save file written (the waypoint save dratha_vote)'),
                   (r'^dbg loadgame: loading file saves/files/dratha_vote\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B7_DrathaHort\): stage 60 now, active;', 'B7_DrathaHort read back active at 60'))},
        _HASPHAT[-1]),
}
QUESTS['quests/main/from_dratha_vote_to_aryon_vote'] = {
    'title': 'the main quest from the named save dratha_vote: Tonas Telvani\'s boat to Vos, the road into Tel Vos and '
             'up its Southern Tower, the flight up to Master Aryon\'s pod, his vote (B7_AryonHort 55), the Brown Book of '
             'House Telvanni and his advice on Archmagister Gothren (40), the flight down and the way to Vos\' dock',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map vf2141$', 'the save\'s place, Tel Mora\'s dock beside the shipmaster Tonas Telvani'),
                   (r'^assert journal B7_DrathaHort = 60$', 'Mistress Dratha\'s vote, B7_DrathaHort at 60'),
                   (r'^assert journal B7_AryonHort = 0$', 'Master Aryon not yet asked'),
                   (r'^assert item sc_summongoldensaint = 1$', 'Dratha\'s Golden Saint scroll carried'),
                   (r'^assert item p_levitation_q = 1$', 'the Quality Levitation of rung 28 still carried'),
                   (r'^assert item p_levitation_e = 1$', 'the Exclusive Levitation of rung 60 carried'),
                   (r'^assert item bk_brownbook426 = 0$', 'no Brown Book yet'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the game\'s own gold, beside '
                                                        'the ledger\'s figure)'),
                   (r'^waitfor line "dbg ready: weapon: OK" timeout [0-9.]+$', 'a weapon readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the named save file dratha_vote of quests/main/from_erabenimsun_nerevarine_to_dratha_vote: '
                   'B7_DrathaHort 60, on Tel Mora\'s dock beside the shipmaster Tonas Telvani'},
        {'id': 'boatvos', 'kind': 'travel', 'speaker': 'tonas telvani', 'from_map': 'vf2141', 'row': 'Vos',
         'map': 'vf2052', 'hours': 0, 'gold': True,
         'master': 'NPC tonas telvani (reference 408177, cell 13,14), class Shipmaster, AI travel record DODT 100663.6 '
                   '114037.3 255.5: Vos, cell 12,13, on the open world\'s map vf2052 (the frame the build\'s world '
                   'manifest gives that cell); 1 gold before the barter, 0 hours'},
        {'id': 'telvos', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'ascent', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'aryon', 'kind': 'talk', 'speaker': 'aryon', 'map': MAPS['aryon'], 'approach': True,
         'steps': (('topic:telvanni_hortator', 'telvanni hortator'), ('choice:2', 'telvanni hortator'),
                   ('topic:telvanni_councilors', 'telvanni councilors'),
                   ('topic:archmagister_gothren', 'archmagister gothren')),
         'effects': ((r'^Event: Item added \(id: bk_brownbook426, count 1\b', 'the Brown Book of House Telvanni given: '
                                                                              'Player->AddItem "bk_BrownBook426" 1'),
                     also_sets('B7_TelvanniBook', 1), also_sets('B7_AryonHort', 40)),
         'journal': ('B7_AryonHort', 55),
         'master': 'DIAL "Telvanni Hortator", speaker aryon (reference 281344, Tel Vos, Aryon\'s Chambers), '
                   'A2_6_Incarnate 50 or more: INFO 1912932156604710196 (StartScript CountTelvanniHortator; Choice "Ask '
                   'how a Hortator is chosen." 1, "Tell your story and ask to be confirmed as Hortator." 2); choice 2, '
                   'the player of his sex: INFO 2555103552142726969 (Journal B7_AryonHort 55); DIAL "Telvanni '
                   'councilors", speaker aryon: INFO 2531875621888917458 (Player->AddItem "bk_BrownBook426" 1, Journal '
                   'B7_TelvanniBook 1, ShowMap "Tel Aruhn", "Tel Vos", "Tel Mora", "Tel Branora"); DIAL "Archmagister '
                   'Gothren", speaker aryon, Dead gothren 0, B7_AryonHort 50 or more: INFO 10018164562358527356 '
                   '(Journal B7_AryonHort 40: the entry dated, the journal kept at 55)'},
        {'id': 'down', 'kind': 'road', 'legs': 5, 'walk_from': 1},
        # kept as the named save file aryon_vote, which rung 62's session loads by its name
        {'id': 'aryonkept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/aryon_vote\.aws;',
                    'the named save file written (the waypoint save aryon_vote)'),
                   (r'^dbg loadgame: loading file saves/files/aryon_vote\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B7_AryonHort\): stage 55 now, active;', 'B7_AryonHort read back active at 55'),
                   (r'(?i)\(B7_TelvanniBook\): stage 1 now, active;', 'B7_TelvanniBook read back active at 1'))},
        _HASPHAT[-1]),
}

# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 62, the third of the Telvanni Hortator's seven (the coordinator's decisions of
# 2026-12-20, C: the Mouths and the guide trip): Sedyni Veran's boat to Sadrith Mora, the three Mouths of the councilors
# whose votes are still to win asked in the Council House (Gothren's, Neloth's and Therana's; Dratha's and Aryon's
# votes are had, so their Mouths are not asked), the Standard Levitation bought from Anis Seloth, then the Mages Guild's
# guides round Caldera (Folms Mirel's three Scrolls of Nerusi's Lockjaw and a second Golden Saint scroll, Ernand
# Thierry's Levitation), Ald-ruhn (Anarenen's) and Balmora (Ajira's) and back to Wolverine Hall, every fare and price
# from the purse; kept as the named save telvanni_kit in the guild hall of Wolverine Hall
QUESTS['quests/main/from_aryon_vote_to_telvanni_kit'] = {
    'title': 'the main quest from the named save aryon_vote: Sedyni Veran\'s boat to Sadrith Mora, the Mouths of '
             'Archmagister Gothren, Master Neloth and Mistress Therana in the Telvanni Council House (B7_GothrenHort, '
             'B7_NelothHort and B7_TheranaHort 5), a Standard Rising Force Potion from Anis Seloth, the guild guides to '
             'Caldera (the Shadow Shield sold to Verick Gemain, three Scrolls of Nerusi\'s Lockjaw and a Golden Saint '
             'scroll from Folms Mirel, a Levitation from Ernand Thierry), Ald-ruhn (Anarenen\'s Levitation), Balmora '
             '(Ajira\'s) and back to Wolverine Hall',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map vf2052$', 'the save\'s place, Vos\' dock beside the shipmaster Sedyni Veran'),
                   (r'^assert journal B7_AryonHort = 55$', 'Master Aryon\'s vote, B7_AryonHort at 55'),
                   (r'^assert journal B7_GothrenHort = 0$', 'Archmagister Gothren\'s Mouth not yet asked'),
                   (r'^assert journal B7_NelothHort = 0$', 'Master Neloth\'s Mouth not yet asked'),
                   (r'^assert journal B7_TheranaHort = 0$', 'Mistress Therana\'s Mouth not yet asked'),
                   (r'^assert item bk_brownbook426 = 1$', 'the Brown Book of House Telvanni carried'),
                   (r'^assert item sc_summongoldensaint = 1$', 'Dratha\'s Golden Saint scroll carried'),
                   (r'^assert item shadow_shield = 1$', 'the Shadow Shield carried (sold in Caldera)'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the game\'s own gold, beside '
                                                        'the ledger\'s figure)'),
                   (r'^waitfor item gold_001 >= \d+ timeout [0-9.]+$', 'the purse holds what the rung\'s fares and '
                                                                       'purchases take up to its income, the Shadow '
                                                                       'Shield\'s sale (its floor)'),
                   (r'^waitfor line "dbg ready: weapon: OK" timeout [0-9.]+$', 'a weapon readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the named save file aryon_vote of quests/main/from_dratha_vote_to_aryon_vote: B7_AryonHort 55, '
                   'B7_TelvanniBook 1, on Vos\' dock beside the shipmaster Sedyni Veran'},
        {'id': 'boatsadrith', 'kind': 'travel', 'speaker': 'sedyni veran', 'from_map': 'vf2052', 'row': 'Sadrith Mora',
         'map': 'vf2332', 'hours': 5, 'gold': True,
         'master': 'NPC sedyni veran (reference 262176, cell 12,13), class Shipmaster, AI travel record DODT 141877.0 '
                   '38613.1 325.0: Sadrith Mora, cell 17,4, on the open world\'s map vf2332 (the frame the build\'s world '
                   'manifest gives that cell); 21 gold before the barter, 5 hours'},
        # the run from the dock up through the town over the map border to the Council House's door (8894, cell 17,5),
        # the door into its Entry and the Entry's door into the council hall (262131)
        {'id': 'council', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'ryon', 'kind': 'talk', 'speaker': 'mallam ryon', 'map': MAPS['council'], 'approach': True,
         'steps': (('topic:telvanni_hortator', 'telvanni hortator'), ('choice:2', 'telvanni hortator')),
         'effects': (),
         'journal': ('B7_GothrenHort', 5),
         'master': 'DIAL "Telvanni Hortator", speaker mallam ryon (reference 428191, Sadrith Mora, Telvanni Council '
                   'House), A2_6_Incarnate 50 or more: INFO 1074817505277035869 (Choice "Ask how a Hortator is chosen." '
                   '1, "Tell your story and ask to be confirmed as Hortator." 2); choice 2: INFO 743926520324527445 '
                   '(Journal B7_GothrenHort 5: to speak to Gothren in Tel Aruhn)'},
        {'id': 'uvulas', 'kind': 'talk', 'speaker': 'arara uvulas', 'map': MAPS['council'], 'approach': True,
         'steps': (('topic:telvanni_hortator', 'telvanni hortator'), ('choice:2', 'telvanni hortator')),
         'effects': (),
         'journal': ('B7_NelothHort', 5),
         'master': 'DIAL "Telvanni Hortator", speaker arara uvulas (reference 428192, Sadrith Mora, Telvanni Council '
                   'House), A2_6_Incarnate 50 or more: INFO 135263543293503920 (the same two choices); choice 2: INFO '
                   '21394151721965716727 (Journal B7_NelothHort 5: to speak to Neloth in Tel Naga)'},
        {'id': 'ulessen', 'kind': 'talk', 'speaker': 'felisa ulessen', 'map': MAPS['council'], 'approach': True,
         'steps': (('topic:telvanni_hortator', 'telvanni hortator'), ('choice:2', 'telvanni hortator')),
         'effects': (),
         'journal': ('B7_TheranaHort', 5),
         'master': 'DIAL "Telvanni Hortator", speaker felisa ulessen (reference 428194, Sadrith Mora, Telvanni Council '
                   'House), A2_6_Incarnate 50 or more: INFO 28168268663275422540 (the same two choices); choice 2: INFO '
                   '15053129331103027548 (Journal B7_TheranaHort 5: to speak to Therana in Tel Branora)'},
        # the hall's door out (189384) and the Entry's (248897), the run over the map border to Anis Seloth's door
        # (8827, cell 18,4) and the door into her shop
        {'id': 'anisroad', 'kind': 'road', 'legs': 4, 'walk_from': 1},
        {'id': 'anisbuy', 'kind': 'buy', 'speaker': 'anis seloth', 'from_map': MAPS['anis'],
         'wares': (('p_levitation_s', 1),),
         'master': 'NPC anis seloth (reference 77710, Sadrith Mora, Anis Seloth: Alchemist), a Dark Elf of House '
                   'Telvanni, class Alchemist Service, trade services potions, 800 gold; her chest chest_01_v_potion_al_04 '
                   '(reference 338683, hers, lock 75) holds one ALCH p_levitation_s (Standard Rising Force Potion, value '
                   '35, Levitate 10 for 30 s); the original\'s trade window offers a merchant\'s owned containers '
                   '(BARTER-STOCK-OWNED-CONTAINERS-MISSING-75)'},
        # her door out (77657), the town's grid to Hleras Gidren's House's door (13359), on into Wolverine Hall's
        # grounds (cell 18,3) to the Imperial Shrine's outer door (47976), its door into the hall (479599) and up to the
        # Mages Guild's door (361234): rung 57's way from Hleras Gidren's door
        {'id': 'hall', 'kind': 'road', 'legs': 6, 'walk_from': 1},
        {'id': 'guideroad', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'guidecaldera', 'kind': 'travel', 'speaker': 'iniel', 'from_map': 'rib0a7ba650e',
         'row': 'Caldera, Guild of Mages', 'map': MAPS['caldera mages'], 'hours': 0, 'gold': True,
         'master': 'NPC iniel (reference 385404, Sadrith Mora, Wolverine Hall: Mage\'s Guild), class Guild Guide, its '
                   'travel record DODT 525.7 334.8 490.1 in Caldera, Guild of Mages; 10 gold before the barter, 0 hours'},
        # the guild hall's door out to Caldera (150680), the run east through the town to Verick Gemain's door (132723,
        # cell -2,2) and that door into his shop
        {'id': 'shieldroad', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'shieldsale', 'kind': 'sell', 'speaker': 'verick gemain', 'from_map': MAPS['verick'],
         'wares': (('shadow_shield', 1),),
         'master': 'NPC verick gemain (reference 278269, Caldera, Verick Gemain: Trader), a Breton of no faction, class '
                   'Trader Service, Barter flags for weapons, armour, clothing, books, ingredients, lights, repair items, '
                   'miscellaneous and magic items and potions, 1100 gold; sold: the Shadow Shield of rung 37 (ARMO '
                   'shadow_shield, a shield, value 2400, enchanted shadow_shield_en, its Invisibility cast when used), '
                   'which only Sul-Matuul\'s third trial reads (INFO 31828326972765523739, A2_6_Incarnate 10, behind '
                   'his answer at 50) and no script of the three masters names; the nearest armour buyer to the guild '
                   'whose gold covers his offer (Irgola\'s 500 does not); its Invisibility is not available after rung '
                   '62'},
        # his door out (150842), the run back west to the Guild of Mages' door (140783) and that door into its hall
        {'id': 'guildroad', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'folmsbuy', 'kind': 'buy', 'speaker': 'folms mirel', 'from_map': MAPS['caldera mages'],
         'wares': (('sc_nerusislockjaw', 3), ('sc_summongoldensaint', 1)),
         'master': 'NPC folms mirel (reference 175839, Caldera, Guild of Mages), a Dark Elf of the Mages Guild, class '
                   'Enchanter Service, Barter flags with books, 1050 gold; his record carries BOOK sc_nerusislockjaw '
                   '(Scroll of Nerusi\'s Lockjaw, value 112) x-5 and sc_summongoldensaint (Scroll of Summon Golden Saint, '
                   'value 520) x-1, restocking entries'},
        {'id': 'ernandbuy', 'kind': 'buy', 'speaker': 'ernand thierry', 'from_map': MAPS['caldera mages'],
         'wares': (('p_levitation_s', 1),),
         'master': 'NPC ernand thierry (reference 175836, Caldera, Guild of Mages), a Breton of the Mages Guild, class '
                   'Alchemist Service, trade services potions, 300 gold; his chest chest_01_v_potion_al_03 (reference '
                   '333452, his) holds one ALCH p_levitation_s (value 35); the original\'s trade window offers a '
                   'merchant\'s owned containers (BARTER-STOCK-OWNED-CONTAINERS-MISSING-75)'},
        {'id': 'guidealdruhn', 'kind': 'travel', 'speaker': 'emelia duronia', 'from_map': MAPS['caldera mages'],
         'row': 'Ald-ruhn, Guild of Mages', 'map': MAPS['aldruhn mages'], 'hours': 0, 'gold': True,
         'master': 'NPC emelia duronia (reference 470784, Caldera, Guild of Mages), class Guild Guide, her travel record '
                   'DODT 2594.2 -509.7 -267.6 in Ald-ruhn, Guild of Mages; 10 gold before the barter, 0 hours'},
        {'id': 'anarenenbuy', 'kind': 'buy', 'speaker': 'anarenen', 'from_map': MAPS['aldruhn mages'],
         'wares': (('p_levitation_s', 1),),
         'master': 'NPC anarenen (reference 8207, Ald-ruhn, Guild of Mages), a High Elf of the Mages Guild, class '
                   'Alchemist Service, trade services potions, 400 gold; his chest chest_01_v_potion_al_02 (reference '
                   '333442, his) holds one ALCH p_levitation_s (value 35); the original\'s trade window offers a '
                   'merchant\'s owned containers (BARTER-STOCK-OWNED-CONTAINERS-MISSING-75)'},
        {'id': 'guidebalmora', 'kind': 'travel', 'speaker': 'erranil', 'from_map': MAPS['aldruhn mages'],
         'row': 'Balmora, Guild of Mages', 'map': MAPS['mages'], 'hours': 0, 'gold': True,
         'master': 'NPC erranil (reference 8206, Ald-ruhn, Guild of Mages), class Guild Guide, her travel record DODT '
                   '-755.9 -1002.7 -644.6 in Balmora, Guild of Mages; 10 gold before the barter, 0 hours'},
        {'id': 'ajirabuy', 'kind': 'buy', 'speaker': 'ajira', 'from_map': MAPS['mages'],
         'wares': (('p_levitation_s', 1),),
         'master': 'NPC ajira (reference 67618, Balmora, Guild of Mages), a Khajiit of the Mages Guild, class Alchemist '
                   'Service, trade services potions, 800 gold; her chest chest_01_v_potion_al_02 (reference 332053, '
                   'hers) holds one ALCH p_levitation_s (value 35); the original\'s trade window offers a merchant\'s '
                   'owned containers (BARTER-STOCK-OWNED-CONTAINERS-MISSING-75)'},
        {'id': 'guide', 'kind': 'travel', 'speaker': 'masalinie merian', 'from_map': MAPS['mages'],
         'row': "Sadrith Mora, Wolverine Hall: Mage's Guild", 'map': 'rib0a7ba650e', 'hours': 0, 'gold': True,
         'master': 'NPC masalinie merian (reference 67615, Balmora, Guild of Mages), class Guild Guide, her travel record '
                   'DODT -30.3 212.1 158.2 in Sadrith Mora, Wolverine Hall: Mage\'s Guild; 10 gold before the barter, 0 '
                   'hours'},
        # kept as the named save file telvanni_kit, which rung 63's session loads by its name
        {'id': 'kitkept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/telvanni_kit\.aws;',
                    'the named save file written (the waypoint save telvanni_kit)'),
                   (r'^dbg loadgame: loading file saves/files/telvanni_kit\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B7_GothrenHort\): stage 5 now, active;', 'B7_GothrenHort read back active at 5'),
                   (r'(?i)\(B7_NelothHort\): stage 5 now, active;', 'B7_NelothHort read back active at 5'),
                   (r'(?i)\(B7_TheranaHort\): stage 5 now, active;', 'B7_TheranaHort read back active at 5'))},
        _HASPHAT[-1]),
}

# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 63, the fourth of the Telvanni Hortator's seven (the coordinator's decisions of
# 2026-12-20: D-A the ramp walked on the cell's own path grid, D-B the fight, the dagger's sale): from the guild hall of
# Wolverine Hall down to Sadrith Mora's dock, Gals Arethi's boat to Tel Mora and Tonas Telvani's to Tel Aruhn, the road
# to the Tower Entry, a Standard Levitation bought from Brarayni Sarys, the climb (the spiral ramp, the Living
# Quarters, the flight to its balcony door, the balcony's walk to the Upper Tower), Archmagister Gothren asked (his
# delay, B7_GothrenHort 30), the Golden Saints and Woad, the first blow on his guard so all three fight, Gothren killed
# (his script counts the dead councilors; no journal) and his dagger taken, down by the gallery's drop to Barusi Venim,
# the dagger sold by Max Sale, and back to the dock; kept as the named save gothren_dead beside Daynas Darys
GOTHREN_LINES = (
    (r'^dbg npcattack: (?:OK|FAILED): .*\(reference 482893\) .+ after [0-9.]+ s: [1-9]\d* swings',
     'his guard dremora_gothren_guard1 struck first with the player\'s keys (reference 482893, a creature: no crime)'),
    (r'^Event: Attack \(attacker: dremora_gothren_guard1, reference 482893, ', 'the guard fights the player'),
    (r'^Event: Attack \(attacker: gothren, reference 315154, ', 'Gothren attacks the player first (no murder)'),
    (r'^Used Scroll of Nerusi\'s Lockjaw \(cast once\): ', 'a Scroll of Nerusi\'s Lockjaw read at him'),
    (r'^dbg npcloot: OK: .*\(reference 315154\) looted ', 'his body searched (dbg npcloot)'),
    (r'^Event: Item added \(id: daedric dagger, count \d+\b', 'his Daedric Dagger taken'))
QUESTS['quests/main/from_telvanni_kit_to_gothren_dead'] = {
    'title': 'the main quest from the named save telvanni_kit: Gals Arethi\'s and Tonas Telvani\'s boats to Tel Aruhn, a '
             'Standard Rising Force Potion from Brarayni Sarys, the climb to the Upper Tower, Archmagister Gothren asked '
             '(B7_GothrenHort 30) and killed once he attacks, his Daedric Dagger sold to Barusi Venim, back to the dock',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map rib0a7ba650e$', 'the save\'s place, the guild hall of Wolverine Hall'),
                   (r'^assert journal B7_GothrenHort = 5$', 'Archmagister Gothren\'s Mouth asked, B7_GothrenHort at 5'),
                   (r'^assert journal B7_AryonHort = 55$', 'Master Aryon\'s vote, B7_AryonHort at 55'),
                   (r'^assert journal B7_DrathaHort = 60$', 'Mistress Dratha\'s vote, B7_DrathaHort at 60'),
                   (r'^assert item war_axe_airan_ammu = 1$', 'the War Axe of Airan-Ammu carried'),
                   (r'^assert item bonemold_towershield = 1$', 'the Bonemold Tower Shield carried'),
                   (r'^assert item p_levitation_s = 4$', 'four Standard Rising Force Potions carried'),
                   (r'^assert item sc_nerusislockjaw = 3$', 'three Scrolls of Nerusi\'s Lockjaw carried'),
                   (r'^assert item sc_summongoldensaint = 2$', 'two Scrolls of Summon Golden Saint carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the game\'s own gold, beside '
                                                        'the ledger\'s figure)'),
                   (r'^waitfor item gold_001 >= \d+ timeout [0-9.]+$', 'the purse holds what the rung\'s boats and '
                                                                       'Levitation take up to its income, the '
                                                                       'dagger\'s sale (its floor)'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the named save file telvanni_kit of quests/main/from_aryon_vote_to_telvanni_kit: B7_GothrenHort, '
                   'B7_NelothHort and B7_TheranaHort 5, in the guild hall of Wolverine Hall'},
        {'id': 'armour', 'kind': 'use',
         'uses': (('equip', 'bonemold_boots', 1), ('equip', 'bonemold_towershield', 1),
                  ('equip', 'war_axe_airan_ammu', 1)),
         'master': 'ARMO bonemold_boots (Bonemold Boots, rating 15), bonemold_towershield (Bonemold Tower Shield, rating '
                   '17); WEAP war_axe_airan_ammu (War Axe of Airan Ammu, one-handed, chop 1 to 33, condition 640)'},
        # the guild's door out (369092), the door to the Imperial Shrine (361236), the shrine's outer door (479561),
        # the run north over the map border to Hleras Gidren's door (13359) and west to Gals Arethi on the dock
        {'id': 'wharf', 'kind': 'road', 'legs': 5, 'walk_from': 1},
        {'id': 'boatmora', 'kind': 'travel', 'speaker': 'gals arethi', 'from_map': 'vf2332', 'row': 'Tel Mora',
         'map': 'vf2141', 'hours': 5, 'gold': True,
         'master': 'NPC gals arethi (reference 262172, cell 17,4), class Shipmaster, AI travel record DODT 106927.9 '
                   '117172.4 262.8: Tel Mora, cell 13,14, on the open world\'s map vf2141; 21 gold before the barter, '
                   '5 hours'},
        {'id': 'boataruhn', 'kind': 'travel', 'speaker': 'tonas telvani', 'from_map': 'vf2141', 'row': 'Tel Aruhn',
         'map': 'vf2251', 'hours': 4, 'gold': True,
         'master': 'NPC tonas telvani (reference 408177, cell 13,14), class Shipmaster, AI travel record DODT 123304.7 '
                   '41165.2 178.4: Tel Aruhn, cell 15,5, on the open world\'s map vf2251; 19 gold before the barter, 4 '
                   'hours'},
        # the road's 25 points from the dock round the towers' foot to the Tower Entry's low door (315091), and that door
        {'id': 'towerroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'braraynibuy', 'kind': 'buy', 'speaker': 'brarayni sarys', 'from_map': 'rif574b0a4d5',
         'wares': (('p_levitation_s', 1),),
         'master': 'NPC brarayni sarys (reference 315228, Tel Aruhn, Tower Entry), a Dark Elf of House Telvanni, class '
                   'Alchemist Service, trade services ingredients, apparatus and potions, 450 gold; her chest '
                   'de_r_chest_01_potion_al (reference 346764, hers, lock 75) holds one ALCH p_levitation_s (Standard '
                   'Rising Force Potion, value 35), her other chest (reference 346763) none; the original\'s trade '
                   'window offers a merchant\'s owned containers (BARTER-STOCK-OWNED-CONTAINERS-MISSING-75)'},
        # the low door out (315342), up the spiral ramp to its middle door (162590), the upper floor to the Living
        # Quarters (315292), the flight to its balcony door (315459), the balcony's walk to the Upper Tower (162606)
        {'id': 'climb', 'kind': 'road', 'legs': 5, 'walk_from': 1},
        {'id': 'gothrentalk', 'kind': 'talk', 'speaker': 'gothren', 'map': 'rifd12d81921', 'approach': True,
         'steps': (('topic:telvanni_hortator', 'telvanni hortator'), ('choice:2', 'telvanni hortator')),
         'effects': (),
         'journal': ('B7_GothrenHort', 30),
         'master': 'DIAL "Telvanni Hortator", speaker gothren (reference 315154, Tel Aruhn, Upper Tower), '
                   'B7_GothrenHort 5: INFO 95727808806623928 (Choice "Ask how a Hortator is chosen." 1, "Tell your '
                   'story and ask to be confirmed as Hortator." 2); choice 2: INFO 266064420668311246 (Journal '
                   'B7_GothrenHort 30: he will reflect and confer; Goodbye)'},
        {'id': 'saintone', 'kind': 'cast', 'item': 'sc_summongoldensaint', 'name': 'Scroll of Summon Golden Saint',
         'map': 'rifd12d81921', 'rearm': 'war_axe_airan_ammu', 'active': SAINT_ACTIVE,
         'summon': {'id': 'golden saint_summon', 'effect': 113, 'arrives': True, 'within': SUMMON_NEAR},
         'master': 'BOOK sc_summongoldensaint (Scroll of Summon Golden Saint, value 520, cast once: Summon Golden Saint, '
                   'on self, 60 s), Mistress Dratha\'s of rung 60'},
        # the second scroll renews the first one's effect (the item's own source: aw_cast.c item_cast,
        # aw_effects.c AW_EffectsRecast; OpenMW addToSpells), so the same saint stays for a fresh 60 s
        {'id': 'sainttwo', 'kind': 'cast', 'item': 'sc_summongoldensaint', 'name': 'Scroll of Summon Golden Saint',
         'map': 'rifd12d81921', 'rearm': 'war_axe_airan_ammu', 'active': SAINT_ACTIVE, 'renews': 113,
         'summon': {'id': 'golden saint_summon', 'effect': 113, 'arrives': False, 'within': SUMMON_NEAR},
         'master': 'BOOK sc_summongoldensaint (Scroll of Summon Golden Saint, value 520, cast once: Summon Golden Saint, '
                   'on self, 60 s), Folms Mirel\'s of rung 62'},
        {'id': 'woad', 'kind': 'cast', 'item': 'woad', 'name': 'Woad', 'map': 'rifd12d81921', 'power': True,
         # LADDER-CONSOLE-ANSWER-CASE-75: the console answers with its command table's own name, "geteffect sEffectShield
         # -> 1" (engine/aga/src/aw_mwconsole.c, aw_mwhost.c console_spells), whatever case was typed: read case-blind
         'lines': ((r'(?i)^GetEffect sEffectShield -> 1$', 'its Shield read on the player (GetEffect sEffectShield 1)'),),
         'master': 'SPEL woad (a power, type 5, the Nord race\'s: Shield 30 points on self for 60 s, once a day)'},
        {'id': 'gothren', 'kind': 'slay', 'foe': (315154, 'gothren'), 'map': 'rifd12d81921',
         'effects': ((r'^Event: Death \(id: gothren, reference 315154\)', 'Gothren\'s death'),),
         'lines': GOTHREN_LINES,
         'master': 'NPC gothren (reference 315154, Tel Aruhn, Upper Tower), a Dark Elf Sorcerer of House Telvanni, level '
                   '26, health 272, magicka 200, no gold; his inventory: the Daedric Dagger (value 10000), clothes, '
                   'sc_hellfire and potions; script TelvanniCouncilor (OnDeath: TelvanniDead + 1), no journal; his guards '
                   'dremora_gothren_guard1 and 2 (references 482893 and 482894), creatures: a blow on either makes all '
                   'three attack'},
        # the Upper Tower's door out (315159), down the balcony's walk to the Living Quarters' balcony door (273853),
        # off the gallery's edge over the open shaft (the drop of about 512) and on to Barusi Venim
        {'id': 'down', 'kind': 'road', 'legs': 4, 'walk_from': 1},
        {'id': 'daggersale', 'kind': 'sell', 'speaker': 'barusi venim', 'from_map': 'ried9eb954bf', 'max': True,
         'wares': (('daedric dagger', 1),), 'merchant_gold': 1200,
         'master': 'NPC barusi venim (reference 315344, Tel Aruhn, Tower Living Quarters), a Dark Elf of House Telvanni, '
                   'class Enchanter Service, Barter flags for weapons, armour, clothing, books, miscellaneous and magic '
                   'items, 1200 gold; sold: Gothren\'s WEAP "daedric dagger" (Daedric Dagger, value 10000) by Max Sale '
                   '(his offer is over his gold: the page sets it to his 1200); the guards\' levelled weapons stay on '
                   'them (the coordinator\'s decision of 2026-12-20)'},
        # the Living Quarters' door back (315454), the Tower Entry's middle door out (315230), down the spiral ramp and
        # the road's points backwards to the shipmaster Daynas Darys (404164)
        {'id': 'back', 'kind': 'road', 'legs': 4, 'walk_from': 1},
        # kept as the named save file gothren_dead, which rung 64's session loads by its name
        {'id': 'deadkept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/gothren_dead\.aws;',
                    'the named save file written (the waypoint save gothren_dead)'),
                   (r'^dbg loadgame: loading file saves/files/gothren_dead\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B7_GothrenHort\): stage 30 now, active;', 'B7_GothrenHort read back active at 30'),
                   (r'(?i)\(B7_NelothHort\): stage 5 now, active;', 'B7_NelothHort read back active at 5'),
                   (r'(?i)\(B7_TheranaHort\): stage 5 now, active;', 'B7_TheranaHort read back active at 5'))},
        _HASPHAT[-1]),
}

# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 64, the fifth of the Telvanni Hortator's seven (the coordinator's decisions of
# 2026-12-20: the councilors bribed on their Persuasion window; D3 a second Levitation for the way down, a drop only where
# it costs under a tenth of the health): from Tel Aruhn's dock, Daynas Darys' boat to Vos and Sedyni Veran's to Sadrith
# Mora, a Standard Levitation bought from Arangaer, the road to the ground below Tel Naga, the flights up to the Upper
# Tower's door and over its hall to Master Neloth, Neloth bribed to 70 and his vote (B7_NelothHort 50), the flights back
# to the door and down to the root bridge, the road down through the town; kept as the named save neloth_vote beside
# Gals Arethi
QUESTS['quests/main/from_gothren_dead_to_neloth_vote'] = {
    'title': 'the main quest from the named save gothren_dead: Daynas Darys\' and Sedyni Veran\'s boats to Sadrith Mora, a '
             'Standard Rising Force Potion from Arangaer, the flight up to Tel Naga\'s Upper Tower, Master Neloth bribed '
             'to 70 and his vote (B7_NelothHort 50), the flight down to the root bridge and the road to the dock',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map vf2251$', 'the save\'s place, Tel Aruhn\'s dock beside the shipmaster Daynas Darys'),
                   (r'^assert journal B7_GothrenHort = 30$', 'Archmagister Gothren\'s delay, B7_GothrenHort at 30'),
                   (r'^assert journal B7_NelothHort = 5$', 'Master Neloth\'s Mouth asked, B7_NelothHort at 5'),
                   (r'^assert journal B7_AryonHort = 55$', 'Master Aryon\'s vote, B7_AryonHort at 55'),
                   (r'^assert journal B7_DrathaHort = 60$', 'Mistress Dratha\'s vote, B7_DrathaHort at 60'),
                   (r'^assert dead "gothren"$', 'Archmagister Gothren dead'),
                   (r'^assert item p_levitation_s = 4$', 'four Standard Rising Force Potions carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the game\'s own gold, beside '
                                                        'the ledger\'s figure)'),
                   (r'^waitfor item gold_001 >= \d+ timeout [0-9.]+$', 'the purse holds what the rung\'s boats, '
                                                                       'Levitation and bribes take (its floor: the '
                                                                       'rung has no income)'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the named save file gothren_dead of quests/main/from_telvanni_kit_to_gothren_dead: B7_GothrenHort 30, '
                   'Gothren dead, B7_NelothHort and B7_TheranaHort 5, on Tel Aruhn\'s dock beside the shipmaster Daynas '
                   'Darys'},
        {'id': 'boatvos', 'kind': 'travel', 'speaker': 'daynas darys', 'from_map': 'vf2251', 'row': 'Vos',
         'map': 'vf2052', 'hours': 4, 'gold': True,
         'master': 'NPC Daynas Darys (reference 404164, cell 15,4), class Shipmaster, AI travel record DODT 100663.2 '
                   '114038.5 254.1: Vos, cell 12,13, on the open world\'s map vf2052; 19 gold before the barter, 4 hours'},
        {'id': 'boatsadrith', 'kind': 'travel', 'speaker': 'sedyni veran', 'from_map': 'vf2052', 'row': 'Sadrith Mora',
         'map': 'vf2332', 'hours': 5, 'gold': True,
         'master': 'NPC sedyni veran (reference 262176, cell 12,13), class Shipmaster, AI travel record DODT 141877.0 '
                   '38613.1 325.0: Sadrith Mora, cell 17,4, on the open world\'s map vf2332; 21 gold before the barter, '
                   '5 hours'},
        # the run from the dock up through the town to the alchemist Arangaer, who stands outside (437378, cell 17,4)
        {'id': 'arangaerroad', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'arangaerbuy', 'kind': 'buy', 'speaker': 'arangaer', 'from_map': 'vf2332',
         'wares': (('p_levitation_s', 1),),
         'master': 'NPC arangaer (reference 437378, cell 17,4, outside in Sadrith Mora), a Wood Elf of no faction, class '
                   'Alchemist Service, trade services potions, 500 gold; his chest chest_01_v_potion_al_02 (reference '
                   '437401, his, lock 75) holds one ALCH p_levitation_s (Standard Rising Force Potion, value 35, Levitate '
                   '10 for 30 s); the original\'s trade window offers a merchant\'s owned containers '
                   '(BARTER-STOCK-OWNED-CONTAINERS-MISSING-75)'},
        # the road's six points to the ground below Tel Naga; a potion and the flight up to the street lamp (48797); the
        # flight on to the Upper Tower's door (15979) and the door; a second potion and the flight to Neloth (273867)
        {'id': 'ascent', 'kind': 'road', 'legs': 4, 'walk_from': 1},
        {'id': 'neloth', 'kind': 'talk', 'speaker': 'neloth', 'map': 'ri3c078b99a5', 'approach': True,
         'steps': (('persuade:bribe100', (70, 25)), ('topic:telvanni_hortator', 'telvanni hortator')),
         'effects': (),
         'journal': ('B7_NelothHort', 50),
         'master': 'DIAL "Telvanni Hortator", speaker neloth (reference 273867, Sadrith Mora, Tel Naga Upper Tower), his '
                   'record\'s disposition 30: disposition 70: INFO 99232018159223730 (Journal B7_NelothHort 50, his vote '
                   'given carelessly; no Goodbye); disposition 40: INFO 2910731691890924831 and below it INFO '
                   '309326522465923765 (Journal B7_NelothHort 30, Goodbye)'},
        # the flight back to the Upper Tower's door (262414) and the door; a third potion and the flight down to the menhir
        # on the root bridge (9313), the fall onto its deck; off its north side to the ground; the road's 34 points to the
        # shipmaster Gals Arethi (262172)
        {'id': 'down', 'kind': 'road', 'legs': 4, 'walk_from': 1},
        # kept as the named save file neloth_vote, which rung 65's session loads by its name
        {'id': 'nelothkept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/neloth_vote\.aws;',
                    'the named save file written (the waypoint save neloth_vote)'),
                   (r'^dbg loadgame: loading file saves/files/neloth_vote\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B7_NelothHort\): stage 50 now, active;', 'B7_NelothHort read back active at 50'),
                   (r'(?i)\(B7_TheranaHort\): stage 5 now, active;', 'B7_TheranaHort read back active at 5'))},
        _HASPHAT[-1]),
}

# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 65, the sixth of the Telvanni Hortator's seven (the coordinator's decisions of
# 2026-12-20: the councilors bribed on their Persuasion window; D3 Levitation bought on the way, a drop only where it
# costs under a tenth of the health): from Sadrith Mora's dock, Gals Arethi's boat to Tel Branora, the road up round the
# tower to the Upper Tower and down into Therana's Chamber, the climb up its south shaft to Gils Drelas and a Standard
# Levitation from him, the flight along the upper hall to Mistress Therana, Therana bribed to 80 and her vote
# (B7_TheranaHort 50), asked again and named Hortator of House Telvanni (B7_TelvanniHort 50), the drop down the shaft
# and the road down to the dock; kept as the named save telvanni_named beside Nireli Farys
QUESTS['quests/main/from_neloth_vote_to_telvanni_named'] = {
    'title': 'the main quest from the named save neloth_vote: Gals Arethi\'s boat to Tel Branora, the climb up Therana\'s '
             'Chamber\'s shaft to Gils Drelas\'s Standard Rising Force Potion, Mistress Therana bribed to 80 and her vote '
             '(B7_TheranaHort 50), named Hortator of House Telvanni (B7_TelvanniHort 50), the drop down the shaft and the '
             'road to the dock',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map vf2332$', 'the save\'s place, Sadrith Mora\'s dock beside the shipmaster Gals Arethi'),
                   (r'^assert journal B7_GothrenHort = 30$', 'Archmagister Gothren\'s delay, B7_GothrenHort at 30'),
                   (r'^assert journal B7_NelothHort = 50$', 'Master Neloth\'s vote, B7_NelothHort at 50'),
                   (r'^assert journal B7_TheranaHort = 5$', 'Mistress Therana\'s Mouth asked, B7_TheranaHort at 5'),
                   (r'^assert journal B7_AryonHort = 55$', 'Master Aryon\'s vote, B7_AryonHort at 55'),
                   (r'^assert journal B7_DrathaHort = 60$', 'Mistress Dratha\'s vote, B7_DrathaHort at 60'),
                   (r'^assert dead "gothren"$', 'Archmagister Gothren dead'),
                   (r'^assert item p_levitation_s = 2$', 'two Standard Rising Force Potions carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the game\'s own gold, beside '
                                                        'the ledger\'s figure)'),
                   (r'^waitfor item gold_001 >= \d+ timeout [0-9.]+$', 'the purse holds what the rung\'s boat, '
                                                                       'Levitation and bribes take (its floor: the '
                                                                       'rung has no income)'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the named save file neloth_vote of quests/main/from_gothren_dead_to_neloth_vote: B7_NelothHort 50, '
                   'B7_GothrenHort 30, Gothren dead, B7_TheranaHort 5, on Sadrith Mora\'s dock beside the shipmaster '
                   'Gals Arethi'},
        {'id': 'boatbranora', 'kind': 'travel', 'speaker': 'gals arethi', 'from_map': 'vf2332', 'row': 'Tel Branora',
         'map': 'vf2154', 'hours': 8, 'gold': True,
         'master': 'NPC gals arethi (reference 262172, cell 17,4), class Shipmaster, AI travel record DODT 119153.4 '
                   '-102116.2 159.8: Tel Branora, cell 14,-13, on the open world\'s map vf2154; 35 gold before the '
                   'barter, 8 hours'},
        # the road's 59 points from the dock over the map border round the tower to the Upper Tower's door (162747) and
        # the door; its door down into Therana's Chamber (357792); the walk to the south shaft's foot, a potion and the
        # climb up the shaft to Gils Drelas (357798)
        {'id': 'ascent', 'kind': 'road', 'legs': 4, 'walk_from': 1},
        {'id': 'gilsbuy', 'kind': 'buy', 'speaker': 'gils drelas', 'from_map': 'rie9116b8e34',
         'wares': (('p_levitation_s', 1),),
         'master': 'NPC gils drelas (reference 357798, Tel Branora, Upper Tower: Therana\'s Chamber), a Dark Elf of House '
                   'Telvanni, class Alchemist Service, trade services potions, apparatus and ingredients, 600 gold; his '
                   'chest chest_01_v_potion_al_03 (reference 357905, his, lock 75) holds one ALCH p_levitation_s '
                   '(Standard Rising Force Potion, value 35, Levitate 10 for 30 s); the original\'s trade window offers a '
                   'merchant\'s owned containers (BARTER-STOCK-OWNED-CONTAINERS-MISSING-75)'},
        # the flight north along the upper hall to its crossing (the hall piece 357886) and on east to Therana (357797)
        {'id': 'hall', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'therana', 'kind': 'talk', 'speaker': 'therana', 'map': 'rie9116b8e34', 'approach': True,
         'steps': (('persuade:bribe100', (80, 25)), ('topic:telvanni_hortator', 'telvanni hortator'),
                   ('choice:2', 'telvanni hortator')),
         'effects': (),
         'journal': ('B7_TheranaHort', 50),
         'master': 'DIAL "Telvanni Hortator", speaker therana (reference 357797, Tel Branora, Upper Tower: Therana\'s '
                   'Chamber), her record\'s disposition 50, B7_TheranaHort 5: INFO 15347288203167413734 (Choice 1 and 2); '
                   'choice 2 at disposition 80: INFO 2343410077202749237 (Journal B7_TheranaHort 50, her vote given '
                   'absent-mindedly; no Goodbye); at 40: INFO 8267252821810227535 and below it INFO 15617228362348817837 '
                   '(Journal B7_TheranaHort 30)'},
        {'id': 'named', 'kind': 'talk', 'speaker': 'therana', 'map': 'rie9116b8e34', 'approach': True,
         'steps': (('topic:telvanni_hortator', 'telvanni hortator'),),
         'effects': (),
         'journal': ('B7_TelvanniHort', 50),
         'master': 'DIAL Greeting 1, speaker therana, B7_TheranaHort 50 and B7_TelvanniHort under 50: INFO '
                   '16025235152663195 (StartScript CountTelvanniHortator: Aryon 55, Dratha 60, Gothren dead, Neloth 50, '
                   'Therana 50 and Baladas\'s, HT_BaladasAlly under 100: six); DIAL "Telvanni Hortator", hortatorvotes '
                   'over 5: INFO 7095151171620528009 (Journal B7_TelvanniHort 50, Hortator of House Telvanni; Goodbye)'},
        # the wait until the Levitate has run out and the walk to the upper hall's south end; the drop down the south
        # shaft to its foot; the chamber's door up into the Upper Tower (357918); its door out onto the top (357790); the
        # road's 59 points down to the shipmaster Nireli Farys (470780)
        {'id': 'down', 'kind': 'road', 'legs': 5, 'walk_from': 1},
        # kept as the named save file telvanni_named, which rung 66's session loads by its name
        {'id': 'namedkept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/telvanni_named\.aws;',
                    'the named save file written (the waypoint save telvanni_named)'),
                   (r'^dbg loadgame: loading file saves/files/telvanni_named\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B7_TelvanniHort\): stage 50 now, finished;', 'B7_TelvanniHort read back finished at 50 '
                                                                         '(the add-ons\' QSTF)'),
                   (r'(?i)\(B7_TheranaHort\): stage 50 now, active;', 'B7_TheranaHort read back active at 50 (no '
                                                                        'QSTF in any master)'))},
        _HASPHAT[-1]),
}

# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 66, the last of the Telvanni Hortator's seven (the coordinator's decisions of
# 2026-12-20): Master Aryon's Robe of the Hortator. From Tel Branora's dock the original's boats, as the player takes
# them: Nireli Farys's to Sadrith Mora, Gals Arethi's to Tel Mora, Tonas Telvani's to Vos (no boat runs from Sadrith Mora
# or Tel Branora to Vos: their travel records); then rung 61's way into Tel Vos and up its Southern Tower, a Standard
# Rising Force Potion for the flight up to Aryon's pod and the second for the flight down (D3), his answer, and the way
# to Vos' dock. His "Telvanni Hortator" in the master's order: INFO 1853812003275328193 and 1713686032761529928 need
# B7_TelvanniHort 70; INFO 1322299981438926449 the player's rank 9 in House Telvanni (Archmagister; the preset character
# is of no Telvanni rank); INFO 97061008048819821 B7_AryonHort under 50 (it is 55); INFO 3143321756286653938,
# B7_TelvanniHort 50 or more, is his: Journal "B7_TelvanniHort" 70 and Player->AddItem hortatorrobe 1, no choice, no
# goodbye.
QUESTS['quests/main/from_telvanni_named_to_telvanni_hortator'] = {
    'title': 'the main quest from the named save telvanni_named: the boats to Sadrith Mora, Tel Mora and Vos, the road '
             'into Tel Vos and up its Southern Tower, the flight up to Master Aryon\'s pod by a Standard Rising Force '
             'Potion, his Robe of the Hortator (B7_TelvanniHort 70), the flight down by the second and the way to Vos\' '
             'dock',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map vf2154$', 'the save\'s place, Tel Branora\'s dock beside the shipmaster Nireli Farys'),
                   (r'^assert journal B7_TelvanniHort = 50$', 'named Hortator of House Telvanni, B7_TelvanniHort at 50'),
                   (r'^assert journal B7_TheranaHort = 50$', 'Mistress Therana\'s vote, B7_TheranaHort at 50'),
                   (r'^assert journal B7_NelothHort = 50$', 'Master Neloth\'s vote, B7_NelothHort at 50'),
                   (r'^assert journal B7_AryonHort = 55$', 'Master Aryon\'s vote, B7_AryonHort at 55'),
                   (r'^assert journal B7_DrathaHort = 60$', 'Mistress Dratha\'s vote, B7_DrathaHort at 60'),
                   (r'^assert dead "gothren"$', 'Archmagister Gothren dead'),
                   (r'^assert item p_levitation_s = 2$', 'two Standard Rising Force Potions carried'),
                   (r'^assert item hortatorrobe = 0$', 'no Robe of the Hortator yet'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the game\'s own gold, beside '
                                                        'the ledger\'s figure)'),
                   (r'^waitfor item gold_001 >= \d+ timeout [0-9.]+$', 'the purse holds what the rung\'s three boats '
                                                                       'take (its floor: the rung has no income)'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the named save file telvanni_named of quests/main/from_neloth_vote_to_telvanni_named: '
                   'B7_TelvanniHort 50, B7_TheranaHort 50, on Tel Branora\'s dock beside the shipmaster Nireli Farys'},
        {'id': 'boatsadrith', 'kind': 'travel', 'speaker': 'nireli farys', 'from_map': 'vf2154', 'row': 'Sadrith Mora',
         'map': 'vf2332', 'hours': 8, 'gold': True,
         'master': 'NPC nireli farys (reference 470780, cell 14,-13), class Shipmaster, AI travel record DODT 141880.2 '
                   '38646.4 315.3: Sadrith Mora, cell 17,4, on the open world\'s map vf2332; 35 gold before the barter, '
                   '8 hours'},
        {'id': 'boatmora', 'kind': 'travel', 'speaker': 'gals arethi', 'from_map': 'vf2332', 'row': 'Tel Mora',
         'map': 'vf2141', 'hours': 5, 'gold': True,
         'master': 'NPC gals arethi (reference 262172, cell 17,4), class Shipmaster, AI travel record DODT 106927.9 '
                   '117172.4 262.8: Tel Mora, cell 13,14, on the open world\'s map vf2141, 145 units from Tonas Telvani; '
                   '21 gold before the barter, 5 hours'},
        {'id': 'boatvos', 'kind': 'travel', 'speaker': 'tonas telvani', 'from_map': 'vf2141', 'row': 'Vos',
         'map': 'vf2052', 'hours': 0, 'gold': True,
         'master': 'NPC tonas telvani (reference 408177, cell 13,14), class Shipmaster, AI travel record DODT 100663.6 '
                   '114037.3 255.5: Vos, cell 12,13, on the open world\'s map vf2052; 1 gold before the barter, 0 hours'},
        # rung 61's road: Vos' signpost (384449), over the map border into Tel Vos and to the Southern Tower's ground door
        # (196423); up the tower to its upper door onto the bridge (312390), a potion and the flight up to the door of
        # Aryon's pod (177500) and the door, the walk to him once the Levitate has run out
        {'id': 'telvos', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'ascent', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'robe', 'kind': 'talk', 'speaker': 'aryon', 'map': MAPS['aryon'], 'approach': True,
         'steps': (('topic:telvanni_hortator', 'telvanni hortator'),),
         'effects': ((r'^Event: Item added \(id: hortatorrobe, count 1\b', 'the Robe of the Hortator given: '
                                                                           'Player->AddItem hortatorrobe 1'),),
         'journal': ('B7_TelvanniHort', 70),
         'master': 'DIAL "Telvanni Hortator", speaker aryon (reference 281344, Tel Vos, Aryon\'s Chambers), '
                   'B7_TelvanniHort 50 or more: INFO 3143321756286653938 (Journal "B7_TelvanniHort" 70, Player->AddItem '
                   'hortatorrobe 1: the Robe of the Hortator, CLOT hortatorrobe, enchantment hortatorrobe_uniq); the '
                   'INFO before it (1322299981438926449) needs the player\'s rank 9 in House Telvanni'},
        # rung 61's way down: his door out onto the ledge (281441), the second potion and the flight down to the
        # Southern Tower's upper door (177472) and the door, down the tower and out (312392), the run to Vos' signpost
        # and on to the shipmaster Sedyni Veran (262176)
        {'id': 'down', 'kind': 'road', 'legs': 5, 'walk_from': 1},
        # kept as the named save file telvanni_hortator, which the next rung's session loads by its name
        {'id': 'hortatorkept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/telvanni_hortator\.aws;',
                    'the named save file written (the waypoint save telvanni_hortator)'),
                   (r'^dbg loadgame: loading file saves/files/telvanni_hortator\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B7_TelvanniHort\): stage 70 now, finished;', 'B7_TelvanniHort read back finished at 70 '
                                                                         '(the add-ons\' QSTF)'))},
        _HASPHAT[-1]),
}

# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, MSQ-HLAALU-HORTATOR-NOT-ON-LADDER-75, rung 67, the first of the Hlaalu Hortator's
# four (the coordinator's decisions of 2026-12-20: every vote through its own row, no fight; the gold from the War Axe
# of Airan-Ammu, sold on arrival in Vivec). From rung 66's named save telvanni_hortator on Vos' dock (written first on
# a stated start while the Telvanni rungs 63 to 66 were written; its start row that save since they were merged,
# 2026-12-20). Sedyni Veran's boat to Sadrith Mora, rung 57's
# walk to Wolverine Hall, the guild guide Iniel to the Guild of Mages of Vivec, across the Foreign Quarter Plaza to the
# Guild of Fighters, the silver war axe put on, the War Axe of Airan-Ammu sold to the smith Lorbumol gro-Aglakh by Max
# Sale, out by the Plaza's west door, down the canton's outer ramps to the strider port (rung 57's leg), over the canal
# walkways to St. Olms (rung 47's leg) and its Plaza to Yngling Half-Troll's manor, his Hlaalu Hortator rows and his 2000
# drakes paid (B6_YnglingHort 50); kept as the named save yngling_vote in his manor
QUESTS['quests/main/from_telvanni_hortator_to_yngling_vote'] = {
    'title': 'the main quest from the named save telvanni_hortator on Vos\' dock: Sedyni Veran\'s boat to Sadrith '
             'Mora, the guild guide Iniel to the Guild of Mages of Vivec, the War Axe of Airan-Ammu sold to Lorbumol '
             'gro-Aglakh in the Guild of Fighters, on foot to St. Olms and Yngling Half-Troll\'s vote for 2000 drakes '
             '(B6_YnglingHort 50)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map vf2052$', 'the save\'s place, Vos\' dock beside the shipmaster Sedyni Veran'),
                   (r'^assert journal B7_TelvanniHort = 70$', 'the Telvanni Hortator of rung 66, B7_TelvanniHort '
                                                              'finished at 70'),
                   (r'^assert journal B6_BeroHort = 50$', 'Dram Bero\'s vote of rung 47, B6_BeroHort at 50'),
                   (r'^assert journal B6_YnglingHort = 0$', 'Yngling Half-Troll not yet asked'),
                   (r'^assert journal B6_DrenHortator = 0$', 'Orvas Dren not yet asked'),
                   (r'^assert journal B6_UlesHort = 0$', 'Nevena Ules not yet asked'),
                   (r'^assert journal B6_OmaniHort = 0$', 'Velanda Omani not yet asked'),
                   (r'^assert journal B6_CurioHort = 0$', 'Crassius Curio not yet asked'),
                   (r'^assert journal B6_HlaaluHort = 0$', 'no Hlaalu Hortator yet'),
                   (r'^assert item war_axe_airan_ammu = 1$', 'the War Axe of Airan-Ammu carried (sold in Vivec)'),
                   (r'^assert item "silver war axe" >= 1$', 'the silver war axe of rung 7 carried (put on before the '
                                                             'sale)'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the game\'s own gold, beside '
                                                        'the ledger\'s figure)'),
                   (r'^waitfor item gold_001 >= \d+ timeout [0-9.]+$', 'the purse holds what the rung\'s two rides take '
                                                                       'up to its income, the axe\'s sale (its floor)'),
                   (r'^waitfor line "dbg ready: weapon: OK" timeout [0-9.]+$', 'a weapon readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the named save file telvanni_hortator of quests/main/from_telvanni_named_to_telvanni_hortator: '
                   'B7_TelvanniHort 70, B6_BeroHort 50, the other Hlaalu votes not yet asked, the War Axe of Airan-Ammu '
                   'and the silver war axe carried, on Vos\' dock beside the shipmaster Sedyni Veran'},
        {'id': 'boatsadrith', 'kind': 'travel', 'speaker': 'sedyni veran', 'from_map': 'vf2052', 'row': 'Sadrith Mora',
         'map': 'vf2332', 'hours': 5, 'gold': True,
         'master': 'NPC sedyni veran (reference 262176, cell 12,13), class Shipmaster, AI travel record DODT 141877.0 '
                   '38613.1 325.0: Sadrith Mora, cell 17,4, on the open world\'s map vf2332 (the frame the build\'s world '
                   'manifest gives that cell); 21 gold before the barter, 5 hours'},
        # rung 57's walk to Wolverine Hall over the land: Hleras Gidren's House's door (13359, a waypoint), the Imperial
        # Shrine's outer door (47976), its door into the hall (479599) and the Mages Guild's door (361234)
        {'id': 'hall', 'kind': 'road', 'legs': 5, 'walk_from': 1},
        {'id': 'guideroad', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'guidevivec', 'kind': 'travel', 'speaker': 'iniel', 'from_map': 'rib0a7ba650e',
         'row': 'Vivec, Guild of Mages', 'map': MAPS['vivec mages'], 'hours': 0, 'gold': True,
         'master': 'NPC iniel (reference 385404, Sadrith Mora, Wolverine Hall: Mage\'s Guild), class Guild Guide, its '
                   'travel record DODT 3.5 1391.3 -385.9 in Vivec, Guild of Mages; 10 gold before the barter, 0 hours'},
        # the Guild of Mages' door to the Foreign Quarter Plaza (215079) and the Plaza's door into the Guild of Fighters
        # (466310)
        {'id': 'fighters', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'rearm', 'kind': 'use', 'how': 'equip', 'item': 'silver war axe',
         'master': 'WEAP silver war axe (one-handed, silver, Axe, value 120), bought in rung 7: put on with the inventory '
                   'window\'s own keys before the sale, so the War Axe of Airan-Ammu (WEAP war_axe_airan_ammu, '
                   'one-handed, the same weapon slot) comes off; the Sell page hides a kind of which a copy is worn'},
        # the original's Max Sale (the coordinator's decision of 2026-12-20): the offer set to the merchant's gold
        {'id': 'axesale', 'kind': 'sell', 'speaker': 'lorbumol gro-aglakh', 'from_map': MAPS['vivec fighters'],
         'max': True, 'wares': (('war_axe_airan_ammu', 1),), 'merchant_gold': 4000,
         'master': 'NPC lorbumol gro-aglakh (reference 215280, Vivec, Guild of Fighters), an Orc of the Fighters Guild '
                   '(rank 8), class Smith, autocalc level 19, services 0x20203 (weapons, armour, repair items, '
                   'repairs), 4000 gold, his script lorbumolScript (an attack only at FG_KillCronies 10 or more); sold: '
                   'WEAP war_axe_airan_ammu (War Axe of Airan-Ammu, value 14500), the Erabenimsun Ashkhan\'s axe of rung '
                   '59, which no INFO condition or script of the three masters names after Han-Ammu\'s naming, by Max '
                   'Sale at his 4000 (dbg barter sell ITEM 1 max)'},
        # the Guild of Fighters' door out to the Plaza (215515), the Plaza's west door out to the canton's top (466322),
        # the run down its outer ramps to the strider port (rung 57's leg to Adondasi Sadalvel, 363340), the walk over
        # the canal walkways to St. Olms' upper canton door (466161, rung 47's leg) and through the Plaza to the door of
        # Yngling Manor (467113)
        {'id': 'olmsroad', 'kind': 'road', 'legs': 5, 'walk_from': 1},
        {'id': 'yngling', 'kind': 'talk', 'speaker': 'yngling half-troll', 'map': MAPS['yngling'], 'approach': True,
         'steps': (('topic:hlaalu_hortator', 'hlaalu hortator'), ('choice:2', 'hlaalu hortator'),
                   ('choice:1', 'hlaalu hortator')),
         'effects': (also_sets('B6_YnglingHort', 20),
                     (r'^Event: Item removed \(id: gold_001, count 2000\b',
                      'his 2000 drakes paid: Player->RemoveItem Gold_001 2000')),
         'paid': 2000, 'journal': ('B6_YnglingHort', 50),
         'master': 'DIAL "Hlaalu Hortator", speaker yngling half-troll (reference 359949, Vivec, St. Olms Yngling '
                   'Manor), A2_6_Incarnate 50 or more: INFO 1012715110102487156 (Choice "Ask how a Hortator is chosen." '
                   '3, "Tell your story and ask to be confirmed as Hortator." 4: the page\'s rows 1 and 2); row 2, the '
                   'player not of House Hlaalu and 2000 gold or more carried: INFO 15453111042561911734 (Journal '
                   'B6_YnglingHort 20; Choice "Give Yngling 2000 drakes." 1, "Stall for time." 2); row 1: INFO '
                   '5302263431359230587 (Player->RemoveItem Gold_001 2000, Journal B6_YnglingHort 50)'},
        # kept as the named save file yngling_vote, which rung 68's session loads by its name
        {'id': 'ynglingkept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/yngling_vote\.aws;',
                    'the named save file written (the waypoint save yngling_vote)'),
                   (r'^dbg loadgame: loading file saves/files/yngling_vote\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B6_YnglingHort\): stage 50 now, active;', 'B6_YnglingHort read back active at 50'))},
        _HASPHAT[-1]),
}

# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, MSQ-HLAALU-HORTATOR-NOT-ON-LADDER-75, rung 68, the second of the Hlaalu Hortator's
# four (the coordinator's decisions of 2026-12-20: every vote through its own row, no fight; walkways, not the gondola;
# one swim with the load read before it; the bribes read exact in the purse). From the named save yngling_vote in Yngling
# Manor: out to St. Olms Plaza and by its west door to the canton's top, over the canal walkways to the strider port
# (rung 48's legs), north on tools/walk_route.py's points over the Ascadian Isles to the water's edge in cell 2,-8, the
# load read, the swim over the bay (1940 units, no creature placed within 2048 of it) and up the north shore to Dren's
# Villa's front door; Orvas Dren bribed on the Persuasion window to 70 and his row against the Empire (B6_DrenHortator
# 50); kept as the named save dren_vote in the villa. The pieces the rung carries unsold (DREN_LOAD, Morrowind.esm ARMO
# AODT weights): the Bonemold Boots and the Bonemold Tower Shield of rung 58
DREN_LOAD = (('bonemold_boots', 16), ('bonemold_towershield', 13))
QUESTS['quests/main/from_yngling_vote_to_dren_vote'] = {
    'title': 'the main quest from the named save yngling_vote: on foot over Vivec\'s walkways and the Ascadian Isles and '
             'by one swim to Dren Plantation, Orvas Dren bribed to disposition 70 and his vote by his row against the '
             'Empire (B6_DrenHortator 50)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map voi025$', 'the save\'s place, Yngling Manor beside Yngling Half-Troll'),
                   (r'^assert journal B6_YnglingHort = 50$', 'Yngling Half-Troll\'s vote of rung 67, B6_YnglingHort at '
                                                             '50'),
                   (r'^assert journal B6_BeroHort = 50$', 'Dram Bero\'s vote of rung 47, B6_BeroHort at 50'),
                   (r'^assert journal B6_DrenHortator = 0$', 'Orvas Dren not yet asked'),
                   (r'^assert journal B6_UlesHort = 0$', 'Nevena Ules not yet asked'),
                   (r'^assert journal B6_OmaniHort = 0$', 'Velanda Omani not yet asked'),
                   (r'^assert journal B6_CurioHort = 0$', 'Crassius Curio not yet asked'),
                   (r'^assert journal B6_HlaaluHort = 0$', 'no Hlaalu Hortator yet'),
                   (r'^assert item war_axe_airan_ammu = 0$', 'the War Axe of Airan-Ammu sold in rung 67'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the game\'s own gold, beside '
                                                        'the ledger\'s figure)'),
                   (r'^waitfor item gold_001 >= \d+ timeout [0-9.]+$', 'the purse holds the worst case of Orvas Dren\'s '
                                                                       'bribes allowed for (its floor)'),
                   (r'^waitfor line "dbg ready: weapon: OK" timeout [0-9.]+$', 'a weapon readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the named save file yngling_vote of quests/main/from_telvanni_hortator_to_yngling_vote: '
                   'B6_YnglingHort 50, in Yngling Manor beside Yngling Half-Troll'},
        # Yngling Manor's door to St. Olms Plaza (215518), the Plaza's west door out to the canton's top (467117), the
        # run to the strider port by Adondasi Sadalvel (363340) and the road's points north to the water's edge
        {'id': 'drenroad', 'kind': 'road', 'legs': 4, 'walk_from': 1},
        # the load read, the swim over the bay of cell 2,-8, the north shore's points and Dren's Villa's door (178904)
        {'id': 'drenswim', 'kind': 'road', 'legs': 3, 'walk_from': 1, 'load': DREN_LOAD},
        {'id': 'dren', 'kind': 'talk', 'speaker': 'orvas dren druglord', 'map': MAPS['dren'], 'approach': True,
         'steps': (('persuade:bribe100', (70, 20)), ('topic:hlaalu_hortator', 'hlaalu hortator'),
                   ('choice:3', 'hlaalu hortator')),
         'effects': (), 'paid': 'bribes', 'journal': ('B6_DrenHortator', 50),
         'master': 'DIAL "Hlaalu Hortator", speaker orvas dren druglord (reference 179570, Dren Plantation, Dren\'s '
                   'Villa; a level 18 Dark Elf of the Camonna Tong, disposition 30), disposition 70: INFO '
                   '13995396844620528 (Choice "Tell your story and ask to be confirmed as Hortator." 1, "To defeat Dagoth '
                   'Ur and bring peace to Morrowind." 3, "To defeat Dagoth Ur and protect Morrowind from the Empire." 2, '
                   '"Nevermind." 5: the page\'s rows 1 to 4); row 3, Choice 2: INFO 1418519662163017603 (Journal '
                   'B6_DrenHortator 50); below 70 INFO 2537347112881121228 (Choices 1, 3 and 5 only); bribed by Bribe 100 '
                   'on the Persuasion window from his derived 0 to 70'},
        # kept as the named save file dren_vote, which rung 69's session loads by its name
        {'id': 'drenkept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/dren_vote\.aws;',
                    'the named save file written (the waypoint save dren_vote)'),
                   (r'^dbg loadgame: loading file saves/files/dren_vote\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B6_DrenHortator\): stage 50 now, active;', 'B6_DrenHortator read back active at 50'))},
        _HASPHAT[-1]),
}

# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, MSQ-HLAALU-HORTATOR-NOT-ON-LADDER-75, rung 69, the third of the Hlaalu Hortator's
# four (the coordinator's decisions of 2026-12-20: every vote through its own row, no fight started; Nevena Ules
# reached dry, Velanda Omani by the way over the hills east of Vivec with two swims, each with the combat answer: the
# weapon readied, the automatic healing on and every fight logged; the load read before each swim). From the named save
# dren_vote in Dren's Villa: out by its front door, on tools/walk_route.py's dry way north round the river heads and east
# to Ules Manor's door (36397 units); Nevena Ules's Hlaalu Hortator row once Orvas Dren has agreed (B6_UlesHort 50); out
# again, south to the water's edge in cell 5,-7, the swim over the river (2139 units; a slaughterfish's list placed
# within 2048 of it) and up its south shore; over the hills east of Vivec; down to the water in cell 6,-11, the swim
# over the inlet (1521 units; a levelled creature's list of the Ascadian Isles placed within 2048 of it) and up to Omani
# Manor's lower door; Velanda Omani's row (B6_OmaniHort 50); kept as the named save omani_vote in the manor. No gold:
# both rows take none, read exact in the purse. The creatures placed in reach of each swim (Morrowind.esm CELL 5,-7 and
# 6,-11, LEVC placements): logged when one attacks, never required.
ULES_WATER = {391214: 'h2o_slaughterfish'}
OMANI_WATER = {391190: 'ex_ascadianisles_lev+2'}
QUESTS['quests/main/from_dren_vote_to_omani_vote'] = {
    'title': 'the main quest from the named save dren_vote: on foot to Ules Manor and Nevena Ules\'s vote '
             '(B6_UlesHort 50), then by two swims to Omani Manor and Velanda Omani\'s vote (B6_OmaniHort 50)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map %s$' % MAPS['dren'], 'the save\'s place, Dren\'s Villa beside Orvas Dren'),
                   (r'^assert journal B6_DrenHortator = 50$', 'Orvas Dren\'s vote of rung 68, B6_DrenHortator at 50'),
                   (r'^assert journal B6_YnglingHort = 50$', 'Yngling Half-Troll\'s vote of rung 67, B6_YnglingHort at '
                                                             '50'),
                   (r'^assert journal B6_BeroHort = 50$', 'Dram Bero\'s vote of rung 47, B6_BeroHort at 50'),
                   (r'^assert journal B6_UlesHort = 0$', 'Nevena Ules not yet asked'),
                   (r'^assert journal B6_OmaniHort = 0$', 'Velanda Omani not yet asked'),
                   (r'^assert journal B6_CurioHort = 0$', 'Crassius Curio not yet asked'),
                   (r'^assert journal B6_HlaaluHort = 0$', 'no Hlaalu Hortator yet'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the game\'s own gold, beside '
                                                        'the ledger\'s figure)'),
                   (r'^waitfor line "dbg ready: weapon: OK" timeout [0-9.]+$', 'a weapon readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the named save file dren_vote of quests/main/from_yngling_vote_to_dren_vote: B6_DrenHortator 50, '
                   'in Dren\'s Villa beside Orvas Dren'},
        # the villa's front door out (179480), the dry way's points to Ules Manor and its door (75808)
        {'id': 'ulesroad', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'ules', 'kind': 'talk', 'speaker': 'nevena ules', 'map': MAPS['ules'], 'approach': True,
         'steps': (('topic:hlaalu_hortator', 'hlaalu hortator'),), 'effects': (), 'paid': 0,
         'journal': ('B6_UlesHort', 50),
         'master': 'DIAL "Hlaalu Hortator", speaker nevena ules (reference 366334, Ules Manor; a level 21 Noble of '
                   'House Hlaalu): INFO 625821736798814632 (the player male, Journal B6_DrenHortator >= 50: Journal '
                   'B6_UlesHort 50; INFO 13695191082559529787 the same for a female player)'},
        # the load read, the weapon readied and the healing on, the manor's door out (194117), the points down to the
        # water's edge, the swim over the river and the south shore's points
        {'id': 'ulesswim', 'kind': 'road', 'legs': 4, 'walk_from': 1, 'load': DREN_LOAD, 'water': ULES_WATER},
        # the load read, the weapon readied and the healing on, the points over the hills east of Vivec, down to the
        # water's edge, the swim over the inlet, up to Omani Manor and its lower door (275011)
        {'id': 'omaniswim', 'kind': 'road', 'legs': 5, 'walk_from': 1, 'load': DREN_LOAD, 'water': OMANI_WATER},
        {'id': 'omani', 'kind': 'talk', 'speaker': 'velanda omani', 'map': MAPS['omani'], 'approach': True,
         'steps': (('topic:hlaalu_hortator', 'hlaalu hortator'),), 'effects': (), 'paid': 0,
         'journal': ('B6_OmaniHort', 50),
         'master': 'DIAL "Hlaalu Hortator", speaker velanda omani (reference 275216, Omani Manor; a level 23 Noble of '
                   'House Hlaalu): INFO 26174304701773029154 (Journal B6_DrenHortator >= 50: Journal B6_OmaniHort 50)'},
        # kept as the named save file omani_vote, which rung 70's session loads by its name
        {'id': 'omanikept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/omani_vote\.aws;',
                    'the named save file written (the waypoint save omani_vote)'),
                   (r'^dbg loadgame: loading file saves/files/omani_vote\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B6_UlesHort\): stage 50 now, active;', 'B6_UlesHort read back active at 50'),
                   (r'(?i)\(B6_OmaniHort\): stage 50 now, active;', 'B6_OmaniHort read back active at 50'))},
        _HASPHAT[-1]),
}

# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, MSQ-HLAALU-HORTATOR-NOT-ON-LADDER-75, rung 70, the last of the Hlaalu Hortator's
# four (the coordinator's decisions of 2026-12-20: every vote through its own row, no fight started; back over the
# inlet's swim and the dry legs, then Crassius Curio's 1000 for the Belt of the Hortator). From the named save
# omani_vote in Omani Manor: out by its lower door, down to the inlet, the swim back over it (1521 units; the combat
# answer before it as in rung 69) and up its west shore; the dry legs north over the hills east of Vivec, west to the
# point P3 and south to the strider port (rung 69's planned ways and the strider's to P3, walked in reverse: the
# planner's links hold both ways); over Vivec's canal walkways to the Hlaalu canton's north door, the Hlaalu Plaza and
# Curio Manor's door. Crassius Curio's Hlaalu Hortator row, the story's row and his 1000 drakes' row once the four other
# votes are in (B6_CurioHort 65, B6_HlaaluHort 50, the Belt of the Hortator given); kept as the named save
# hlaalu_hortator in the manor.
QUESTS['quests/main/from_omani_vote_to_hlaalu_hortator'] = {
    'title': 'the main quest from the named save omani_vote: back over the inlet and the dry legs to Vivec\'s Hlaalu '
             'canton, Crassius Curio\'s 1000 drakes for his vote and the Belt of the Hortator (B6_HlaaluHort 50)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map %s$' % MAPS['omani'], 'the save\'s place, Omani Manor beside Velanda Omani'),
                   (r'^assert journal B6_UlesHort = 50$', 'Nevena Ules\'s vote of rung 69, B6_UlesHort at 50'),
                   (r'^assert journal B6_OmaniHort = 50$', 'Velanda Omani\'s vote of rung 69, B6_OmaniHort at 50'),
                   (r'^assert journal B6_DrenHortator = 50$', 'Orvas Dren\'s vote of rung 68, B6_DrenHortator at 50'),
                   (r'^assert journal B6_YnglingHort = 50$', 'Yngling Half-Troll\'s vote of rung 67, B6_YnglingHort at '
                                                             '50'),
                   (r'^assert journal B6_BeroHort = 50$', 'Dram Bero\'s vote of rung 47, B6_BeroHort at 50'),
                   (r'^assert journal B6_CurioHort = 0$', 'Crassius Curio not yet asked'),
                   (r'^assert journal B6_HlaaluHort = 0$', 'no Hlaalu Hortator yet'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the game\'s own gold, beside '
                                                        'the ledger\'s figure)'),
                   (r'^waitfor item gold_001 >= \d+ timeout [0-9.]+$', 'the purse holds Crassius Curio\'s 1000 (its '
                                                                       'floor)'),
                   (r'^waitfor line "dbg ready: weapon: OK" timeout [0-9.]+$', 'a weapon readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the named save file omani_vote of quests/main/from_dren_vote_to_omani_vote: B6_UlesHort and '
                   'B6_OmaniHort 50, in Omani Manor beside Velanda Omani'},
        # the load read, the weapon readied and the healing on, the manor's lower door out (275221), the points down to
        # the inlet's east edge, the swim back over it and up its west shore to the point P5
        {'id': 'inletswim', 'kind': 'road', 'legs': 4, 'walk_from': 1, 'load': DREN_LOAD, 'water': OMANI_WATER},
        # the dry legs: P5 north to P4, west to P3, south to the strider port; the run over the canal walkways to the
        # Hlaalu canton's north door (466171), the Hlaalu Plaza and Curio Manor's door (466480)
        {'id': 'drylegs', 'kind': 'road', 'legs': 6, 'walk_from': 1},
        {'id': 'curio', 'kind': 'talk', 'speaker': 'crassius curio', 'map': MAPS['curio'], 'approach': True,
         'steps': (('topic:hlaalu_hortator', 'hlaalu hortator'), ('choice:2', 'hlaalu hortator'),
                   ('choice:1', 'hlaalu hortator')),
         'effects': (also_sets('B6_CurioHort', 65),
                     (r'^Event: Item removed \(id: gold_001, count 1000\b',
                      'his 1000 drakes paid: Player->RemoveItem Gold_001 1000'),
                     (r'^Event: Item added \(id: hortatorbelt, count 1\b',
                      'the Belt of the Hortator given: Player->AddItem hortatorbelt 1')),
         'paid': 1000, 'journal': ('B6_HlaaluHort', 50),
         'master': 'DIAL "Hlaalu Hortator", speaker crassius curio (reference 201055, Vivec, Curio Manor; a level 21 '
                   'Noble of House Hlaalu), A2_6_Incarnate 50 or more: INFO 2089622807173174404 (Choice "Ask how a '
                   'Hortator is chosen." 6, "Tell your story and ask to be confirmed as Hortator." 8: the page\'s rows '
                   '1 and 2); row 2, the player not of House Hlaalu and his disposition under 70: INFO '
                   '225594024133316094 (Choice "Give Curio 1000 drakes." 1, "Stall for time." 5); row 1, 1000 gold or '
                   'more carried and B6_BeroHort, B6_OmaniHort, B6_UlesHort and B6_YnglingHort at 50 or more: INFO '
                   '974621737323148380 (Journal B6_CurioHort 65, Player->RemoveItem Gold_001 1000, Journal '
                   'B6_HlaaluHort 50, Player->AddItem hortatorbelt 1, Player->ModReputation 4)'},
        # kept as the named save file hlaalu_hortator
        {'id': 'curiokept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/hlaalu_hortator\.aws;',
                    'the named save file written (the waypoint save hlaalu_hortator)'),
                   (r'^dbg loadgame: loading file saves/files/hlaalu_hortator\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B6_CurioHort\): stage 65 now, active;', 'B6_CurioHort read back active at 65'),
                   (r'(?i)\(B6_HlaaluHort\): stage 50 now, active;', 'B6_HlaaluHort read back active at 50'))},
        _HASPHAT[-1]),
}

# Rung 71 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, the coordinator's decisions of 2026-12-20): Hortator and Nerevarine, the
# way to Archcanon Saryoni (Morrowind.esm). With the three Hortators and the four Nerevarines named, the two global
# scripts MoonAndStar starts (rung 39) set B8_All_Hortator 50 (All_Hortator: B5_RedoranHort, B6_HlaaluHort and
# B7_TelvanniHort at 50 or more) and B8_All_Nerevarine 50 (All_Nerevarine: B1 to B4 at 50 or more); without them Danso
# Indules's greeting sends the player away (INFO 1788966312321918569, Goodbye). From Curio Manor up through the Hlaalu
# Plaza and out of its north canton door, the run over the canal walkways to the Foreign Quarter's lower waistworks and
# Miun-Gei's shop (his record: sc_ondusisunhinging x-1, restocking), six Scrolls of Ondusi's Unhinging bought one at a
# time on his Barter page; out again and the run to the Temple canton (cell 4,-13), Danso Indules asked about meeting
# the archcanon (5: the High Fane's Ordinators told), one of them asked about the player's plan (20); round the Hall of
# Wisdom to its north door (the ground floor's corridor from its south door is held by Delmene Helas, rung 28's
# finding), through the Hall and up to the gallery's locked door 482716 (lock 50, owned by the Hall's Ordinators, its
# key the archcanon's): the scrolls cast at it once the game's witness test names no one, until its lock reads 0 (Touch
# Open 40 to 60: 11 of 21 magnitudes open 50; all six failing about 1 run in 86, then the stage fails by name), the door used
# into the Archcanon's quarters in the High Fane, and Tholer Saryoni's Temple's doctrine: Continue, then "Yes, I will
# meet with Vivec": key_Archcanon_private and Key_Vivec_secret, B8_MeetVivec 30. The bounty read 0 after the casts and
# after the crossing (an owned lock opened where someone sees it is a trespass).
QUESTS['quests/main/from_hlaalu_hortator_to_saryoni_keys'] = {
    'title': 'the main quest from the named save hlaalu_hortator: Open scrolls bought from Miun-Gei in Vivec\'s Foreign '
             'Quarter, Danso Indules and the High Fane\'s Ordinator told of the meeting, the Hall of Wisdom\'s locked '
             'back door opened unseen, and Archcanon Saryoni\'s two keys (B8_MeetVivec 30)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map %s$' % MAPS['curio'], 'the save\'s place, Curio Manor beside Crassius Curio'),
                   (r'^assert journal B5_RedoranHort >= 50$', 'the Redoran Hortator of rung 46'),
                   (r'^assert journal B6_HlaaluHort = 50$', 'the Hlaalu Hortator of rung 70, B6_HlaaluHort at 50'),
                   (r'^assert journal B7_TelvanniHort >= 50$', 'the Telvanni Hortator of rung 66'),
                   (r'^assert journal B1_UnifyUrshilaku >= 50$', 'the Urshilaku Nerevarine of rung 48'),
                   (r'^assert journal B2_AhemmusaSafe >= 50$', 'the Ahemmusa Nerevarine of rung 52'),
                   (r'^assert journal B3_ZainabBride >= 50$', 'the Zainab Nerevarine of rung 56'),
                   (r'^assert journal B4_KillWarLovers >= 50$', 'the fourth Nerevarine of rung 59'),
                   (r'^assert journal B8_All_Hortator >= 50$', 'B8_All_Hortator at 50 (the global script All_Hortator)'),
                   (r'^assert journal B8_All_Nerevarine >= 50$', 'B8_All_Nerevarine at 50 (the global script '
                                                                 'All_Nerevarine)'),
                   (r'^assert journal B8_MeetVivec = 1$', 'Saryoni\'s note of rung 46, B8_MeetVivec at 1'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the game\'s own gold, beside '
                                                        'the ledger\'s figure)'),
                   (r'^waitfor item gold_001 >= \d+ timeout [0-9.]+$', 'the purse holds the six scrolls\' price (its '
                                                                       'floor)'),
                   (r'^waitfor line "dbg ready: weapon: OK" timeout [0-9.]+$', 'a weapon readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the named save file hlaalu_hortator of quests/main/from_omani_vote_to_hlaalu_hortator: B6_HlaaluHort '
                   '50 and the Belt of the Hortator, in Curio Manor beside Crassius Curio; SCPT All_Hortator and '
                   'All_Nerevarine (Morrowind.esm, started by MoonAndStar): Journal B8_All_Hortator 50 and Journal '
                   'B8_All_Nerevarine 50, each once its houses\' or tribes\' journals are at 50 or more'},
        # up to the Hlaalu Plaza (201196), out of its north canton door (466526), the run over the canal walkways to the
        # Foreign Quarter's lower waistworks door (171876, cell 3,-10), in, and through to Miun-Gei's door (281812)
        {'id': 'fqroad', 'kind': 'road', 'legs': 5, 'walk_from': 1},
        {'id': 'scrollbuy', 'kind': 'buy', 'speaker': 'miun_gei', 'from_map': MAPS['miun-gei'],
         'wares': (('sc_ondusisunhinging', 6),), 'merchant_gold': 1500,
         'master': 'NPC miun_gei (reference 218883, Vivec, Miun-Gei: Enchanter), class Enchanter Service, autocalc level '
                   '19, gold 1500, his record sc_ondusisunhinging x-1 (restocking: one on the page after each trade; '
                   'Scroll of Ondusi\'s Unhinging, Touch Open 40 to 60, value 73): the Hall of Wisdom\'s back door to '
                   'the archcanon\'s quarters is locked (50), its key the archcanon\'s'},
        # out of his shop (218895), through the Lower Waistworks and out of its door 216218 to cell 3,-10, the run to
        # Danso Indules by the High Fane (cell 4,-13)
        {'id': 'templeroad', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'danso', 'kind': 'talk', 'speaker': 'danso indules', 'map': 'vivec_city', 'approach': True,
         'steps': (('topic:meet_the_archcanon', 'meet the archcanon'),),
         'effects': (),
         'journal': ('B8_MeetVivec', 5),
         'master': 'DIAL "meet the archcanon", speaker danso indules (reference 270565, cell 4,-13, by the High Fane; a '
                   'level 13 Healer Service), in the master\'s order: B8_Failed_Nerevarine, B8_MeetVivec at 50 or 30 '
                   'first; with B8_All_Hortator and B8_All_Nerevarine at 50 or more INFO 10480127003029027954 '
                   '(Journal B8_MeetVivec 5, "ordinator_high fane"->SetFight 30, ->SetDisposition 50); her greeting '
                   'with them INFO 2664023040146732706, without them INFO 1788966312321918569 (Goodbye)'},
        {'id': 'plan', 'kind': 'talk', 'speaker': 'ordinator_high fane', 'map': 'vivec_city', 'approach': True,
         'steps': (('topic:your_plan', 'your plan'),),
         'effects': (),
         'journal': ('B8_MeetVivec', 20),
         'master': 'DIAL "your plan", speaker ordinator_high fane (reference 287787, cell 4,-13, before the High Fane; a '
                   'level 23 Guard), B8_MeetVivec at 5 or more: INFO 2246248841493426053 (Journal B8_MeetVivec 20); '
                   'the greeting INFO 11991227312267724885'},
        # the run round the Hall of Wisdom to its north door (117172, cell 4,-12), in, and up to the gallery's locked
        # door 482716
        {'id': 'wisdomroad', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'backopen', 'kind': 'cast', 'item': 'sc_ondusisunhinging', 'name': 'Scroll of Ondusi\'s Unhinging',
         'map': MAPS['wisdom'], 'tries': 6,
         'lines': ((_UNLOCKED, 'the back door unlocked, the game\'s notice (GMST sMagicOpenSuccess)'),
                   (r'^Watch \(no theft\): from ordinator wander here \d+ NPCs in the alarm radius, 0 would see it$',
                    'the witness test of a crime against the lock\'s owner named no one first')),
         'master': 'DOOR in_velothismall_ndoor_01 (reference 482716, Vivec, Hall of Wisdom, to the High Fane at -1392 '
                   '740 -538), lock 50, owner ordinator wander (an owned lock opened where someone sees it is a '
                   'trespass), key key_archcanon_private (the archcanon\'s); BOOK sc_ondusisunhinging, Cast Once, Touch '
                   'Open 40 to 60: a cast opens it when its magnitude reaches the lock\'s 50 (aw_security_rules.c '
                   'AW_SecurityOpen), 11 of the 21 magnitudes'},
        {'id': 'quarters', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'saryoni', 'kind': 'talk', 'speaker': 'tholer saryoni', 'map': MAPS['high fane'], 'approach': True,
         'steps': (('topic:temple\'s_doctrine', 'temple\'s doctrine'), ('choice:1', 'temple\'s doctrine'),
                   ('choice:1', 'temple\'s doctrine')),
         'effects': ((r'^Event: Item added \(id: key_archcanon_private, count 1\b',
                      'the key to his quarters given: player->additem key_Archcanon_private 1'),
                     (r'^Event: Item added \(id: key_vivec_secret, count 1\b',
                      'the key to the palace given: player->additem Key_Vivec_secret 1')),
         'journal': ('B8_MeetVivec', 30),
         'master': 'DIAL "Temple\'s doctrine", speaker tholer saryoni (reference 215785, Vivec, High Fane, in his '
                   'quarters; a level 26 Priest), in the master\'s order: C3_DestroyDagoth 50, B8_MeetVivec 50 or 30, '
                   'Choice 2 and 1, an Ordinator of the High Fane dead first; with B8_All_Hortator and B8_All_Nerevarine '
                   'at 50 or more INFO 31552175137823012 (Choice "Continue" 3: the page\'s row 1), INFO '
                   '246461430041054536 (Choice "Yes, I will meet with Vivec" 4, "No, I don\'t trust you" 5: rows 1 and '
                   '2), Choice 4: INFO 14850115581371211982 (player->additem key_Archcanon_private 1, player->additem '
                   'Key_Vivec_secret 1, removeitem Key_Vivec_secret 1 (his own, no player->), Journal B8_MeetVivec 30)'},
        # kept as the named save file saryoni_keys
        {'id': 'saryonikept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/saryoni_keys\.aws;',
                    'the named save file written (the waypoint save saryoni_keys)'),
                   (r'^dbg loadgame: loading file saves/files/saryoni_keys\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B8_MeetVivec\): stage 30 now, active;', 'B8_MeetVivec read back active at 30'))},
        _HASPHAT[-1]),
}
# Rung 72 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): Lord Vivec (Morrowind.esm). From the archcanon's quarters in the High Fane,
# his own door to the Fane's hall (196972, lock 45, owned by Tholer Saryoni) opened with key_archcanon_private, the Fane's
# door out to the Temple canton (186909, cell 4,-13), the run south to the Palace of Vivec's door (137153, cell 4,-14;
# lock 100, its key Key_Vivec_secret, trapped with trap_shock00): the trap read armed, the player's health read on both
# sides of the use (a key that opens a lock disarms its trap). In the palace, Lord Vivec's business: Continue, "Yes, I
# accept Wraithguard", "Yes, I so swear", Continue: Wraithguard and B8_MeetVivec 50; then how to defeat Dagoth Ur:
# Continue, his plan (bk_Vivecs_Plan) and 55; kept over the named save vivec_plan. The walk grid's reach from the canton to
# the palace door is not checked before the image run (the coordinator, 2026-12-20).
QUESTS['quests/main/from_saryoni_keys_to_vivec_plan'] = {
    'title': 'the main quest from the named save saryoni_keys: out of the High Fane by the archcanon\'s door and key, the '
             'Palace of Vivec\'s trapped door opened with its key, Lord Vivec\'s Wraithguard (B8_MeetVivec 50) and his '
             'plan to defeat Dagoth Ur (55)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map %s$' % MAPS['high fane'], 'the save\'s place, the archcanon\'s quarters in the High Fane'),
                   (r'^assert journal B8_MeetVivec = 30$', 'Saryoni\'s two keys of rung 71, B8_MeetVivec at 30'),
                   (r'^assert journal B8_All_Hortator >= 50$', 'B8_All_Hortator at 50'),
                   (r'^assert journal B8_All_Nerevarine >= 50$', 'B8_All_Nerevarine at 50'),
                   (r'^assert item key_archcanon_private = 1$', 'the archcanon\'s key carried'),
                   (r'^assert item key_vivec_secret = 1$', 'the palace key carried'),
                   (r'^assert item wraithguard = 0$', 'no Wraithguard yet'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the game\'s own gold, beside '
                                                        'the ledger\'s figure; nothing on the rung costs gold)'),
                   (r'^waitfor line "dbg ready: weapon: OK" timeout [0-9.]+$', 'a weapon readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the named save file saryoni_keys of quests/main/from_hlaalu_hortator_to_saryoni_keys: B8_MeetVivec 30, '
                   'key_Archcanon_private and Key_Vivec_secret, in the archcanon\'s quarters beside Tholer Saryoni'},
        # his door to the Fane's hall opened with his key, the Fane's door out to the canton, the run to the palace door
        {'id': 'faneroad', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'palacedoor', 'kind': 'road', 'legs': 1, 'walk_from': 1,
         'trap': {'ref': 137153, 'spell': 'trap_shock00', 'key': 'key_vivec_secret'},
         'master': 'DOOR ex_velothi_loaddoor_01 (reference 137153, exterior cell 4,-14, to the Palace of Vivec at 11.8 '
                   '-485.2 -304.2), lock 100, key key_vivec_secret (Secret Palace Entrance Key), trap trap_shock00 (Shock '
                   'Trap), no owner: the key carried opens it for good and disarms its trap'},
        {'id': 'vivec', 'kind': 'talk', 'speaker': 'vivec_god', 'map': MAPS['palace'], 'approach': True,
         'steps': (('topic:business', 'business'), ('choice:1', 'business'), ('choice:1', 'business'),
                   ('choice:1', 'business'), ('choice:1', 'business')),
         'effects': ((r'^Event: Item added \(id: wraithguard, count 1\b', 'Wraithguard given: player->additem '
                                                                          'Wraithguard 1'),),
         'journal': ('B8_MeetVivec', 50),
         'master': 'DIAL "business", speaker vivec_god (reference 405515, Vivec, Palace of Vivec; a creature, level 100), '
                   'his greeting at B8_MeetVivec 30 or more INFO 245803040437511662 (TalkedToPc 0); with no Choice the '
                   'first row that holds is INFO 9654141542779126358 (Choice "Continue" 1: the page\'s row 1), INFO '
                   '781611952132852829 ("Yes, I accept Wraithguard" 2: row 1), INFO 323618749958311718 ("Yes, I so swear" '
                   '5: row 1), INFO 13783146652734014349 (Choice "Continue" 8: row 1); Choice 8: INFO '
                   '1389871372227023138 for a player outside the Temple without misc_wraithguard_no_equip (INFO '
                   '22053304572540420424 for a Temple member), each Journal B8_MeetVivec 50, player->additem Wraithguard 1, '
                   'the faction reactions, wulf->enable, player->modReputation 5'},
        {'id': 'vivecplan', 'kind': 'talk', 'speaker': 'vivec_god',
         'steps': (('topic:defeat_dagoth_ur', 'defeat dagoth ur'), ('choice:1', 'defeat dagoth ur')),
         'effects': ((r'^Event: Item added \(id: bk_vivecs_plan, count 1\b', 'his plan given: player->additem '
                                                                             'bk_Vivecs_Plan 1'),),
         'journal': ('B8_MeetVivec', 55),
         'master': 'DIAL "defeat Dagoth Ur", speaker vivec_god: at B8_MeetVivec 50 INFO 6739307621390017830 (Choice '
                   '"Continue" 1), Choice 1: INFO 1953121723209921247 (player->additem bk_Vivecs_Plan 1, Journal '
                   'B8_MeetVivec 55, ShowMap Vemynal, Odrosal and Dagoth Ur)'},
        # kept as the named save file vivec_plan
        {'id': 'vivecplankept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/vivec_plan\.aws;',
                    'the named save file written (the waypoint save vivec_plan)'),
                   (r'^dbg loadgame: loading file saves/files/vivec_plan\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B8_MeetVivec\): stage 55 now, active;', 'B8_MeetVivec read back active at 55'))},
        _HASPHAT[-1]),
}
# Rung 73 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75; the coordinator's decisions of 2026-12-20, A, B and C): the kit of the last
# rungs, bought in Vivec, Caldera and Balmora where the original sells it, the gold from the purse and two sales. First
# the character's sheet read (dbg levelup: the level, the 10-point counter and each major and minor skill of the preset
# Barbarian, measured, not modelled); out of the Palace of Vivec by its door (197202) and the run north to the High
# Fane's door (117166, cell 4,-13; the palace's own two grid points join no other and its stair and bridge have none,
# so the palace's centre stair and its bridge are two road points before the run);
# Dileno Lloran's two Standard Rising Force Potions (his record's x-2, restocking) and six healing potions of his
# chest; out by the Fane's door (186909), the run north-east to the Telvanni canton's west waistworks door (171585,
# cell 5,-11), through the Waistworks to the Telvanni Enchanter (203746); the Belt of the Hortator sold to Audenian
# Valius, his Scroll of Ondusi's Unhinging (his record's x-2, restocking: the Keening's reserve) and a Petty Soul Gem
# from his owned chest chest_small_01_soulgem (204345: the Ghostgate shrine's donation, one gem of one kind); out by
# the Waistworks' west door (203672) and the run north-west to the Foreign Quarter's canton top (466163, cell 3,-10,
# rung 33's door), the Plaza's door to the Mages Guild (466268); Janand Maulinie's Scroll of Ondusi's Unhinging (his
# record's x-1, restocking: the Keening's door) and Craetia Jullalian's two Quality Restore Health; Flacassia
# Fauseius's ride to the Guild of Mages of Caldera, the Thong of Zainab sold to Folms Mirel, his Scrolls of Mark and
# Leaguestep (Recall) and Ernand Thierry's two Quality; Emelia Duronia's ride to the Guild of Mages of Balmora and
# Sharn gra-Muzgob's four Standard and two Quality; kept over the named save ghostgate_kit. Why the Mark and the
# Leaguestep (the coordinator's decision of 2026-12-21): from Odrosal the walk home to Ghostgate is 34,054 units over
# 83 road points, and the two scrolls cost 190 gold. Why the healing here: a chest's wares run out for good in this
# build (MERCHANT-RESTOCK-WARES-RUN-OUT-75), Ghostgate's hold seven Standard and two Quality, and Dagoth Vemyn alone
# takes six; Dagoth Ur's two fights take twenty Standard or their worth by the damage model of v0.0.75-dev12, not seen
# in play yet. Why the two sales: they pay for it, and no script, INFO condition or INFO result of the three masters
# names the Belt or the Thong but those that hand them out. Vivec's grid (the master's PGRD of cells 2,-11 to 5,-10,
# joined at their borders by the engine's seam rule) joins the High Fane's door, the canton's west door and the canton
# top in one part of 924 points; each room's grid joins its door to its merchant and its way out.
BARBARIAN = {'class': 'Barbarian', 'major': ('Axe', 'Medium Armor', 'Blunt Weapon', 'Athletics', 'Block'),
             'minor': ('Acrobatics', 'Light Armor', 'Armorer', 'Marksman', 'Unarmored')}
QUESTS['quests/main/from_vivec_plan_to_ghostgate_kit'] = {
    'title': 'the main quest from the named save vivec_plan: the character\'s sheet read, the kit of the last rungs bought '
             'in Vivec (two Standard Rising Force Potions and six healing potions from Dileno Lloran in the High '
             'Fane, a Scroll of Ondusi\'s Unhinging and a Petty Soul Gem from Audenian Valius in the Telvanni canton, '
             'a second scroll from Janand Maulinie in the Mages Guild), the Belt of the Hortator and the Thong of '
             'Zainab sold, the Scrolls of Mark and of Leaguestep bought in Caldera, more healing potions in the three '
             'guild halls, and the guild guides\' rides from Vivec to Caldera and on to Balmora',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (), 'sheet': BARBARIAN,
         'state': ((r'^assert map %s$' % MAPS['palace'], 'the save\'s place, the Palace of Vivec beside Lord Vivec'),
                   (r'^assert journal B8_MeetVivec = 55$', 'Lord Vivec\'s plan of rung 72, B8_MeetVivec at 55'),
                   (r'^assert item wraithguard = 1$', 'Wraithguard carried'),
                   (r'^assert item bk_vivecs_plan = 1$', 'his plan carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the game\'s own gold, beside '
                                                        'the ledger\'s figure)'),
                   (r'^waitfor item gold_001 >= \d+ timeout [0-9.]+$', 'the purse holds what the rung buys before its '
                                                                       'first sale (its floor)'),
                   (r'^assert item hortatorbelt = 1$', 'the Belt of the Hortator carried, sold in this rung'),
                   (r'^assert item thong = 1$', 'the Thong of Zainab carried, sold in this rung'),
                   (r'^waitfor line "dbg ready: weapon: OK" timeout [0-9.]+$', 'a weapon readied'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the named save file vivec_plan of quests/main/from_saryoni_keys_to_vivec_plan: B8_MeetVivec 55, '
                   'Wraithguard and bk_Vivecs_Plan, in the Palace of Vivec beside Lord Vivec; CLAS Barbarian (Morrowind.esm: '
                   'major Axe, Medium Armor, Blunt Weapon, Athletics, Block; minor Acrobatics, Light Armor, Armorer, '
                   'Marksman, Unarmored)'},
        # the palace's door out (197202), the run north to the High Fane's door (117166, cell 4,-13), that door
        {'id': 'faneroad', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'dilenobuy', 'kind': 'buy', 'speaker': 'dileno lloran', 'from_map': MAPS['high fane'],
         'wares': (('p_levitation_s', 2), ('p_restore_health_s', 5), ('p_restore_health_q', 1)), 'merchant_gold': 500,
         'master': 'NPC dileno lloran (reference 215787, Vivec, High Fane), a Dark Elf of the Temple, class Priest '
                   'Service, level 20, services 0xa818 (books, ingredients, spells, potions, spellmaking), 500 gold; '
                   'his record carries '
                   'ALCH p_levitation_s '
                   '(Standard Rising Force Potion, value 35, Levitate 10 for 30 s) x-2, a restocking entry; his chest '
                   'chest_01_v_potion_p_03 (reference 409134, his) holds ALCH p_restore_health_s x-5 (value 35, '
                   'Restore Health 10 for 5 s) and p_restore_health_q x-2 (value 80, Restore Health 20 for 5 s)'},
        # the Fane's door out (186909), the run to the Telvanni canton's west waistworks door (171585, cell 5,-11), that
        # door into the Waistworks, the Telvanni Enchanter's door (203746)
        {'id': 'telvanniroad', 'kind': 'road', 'legs': 4, 'walk_from': 1},
        # the Belt first: its gold pays for everything after Dileno Lloran's potions, so the start needs only those
        {'id': 'beltsale', 'kind': 'sell', 'speaker': 'audenian valius', 'from_map': MAPS['telvanni enchanter'],
         'wares': (('hortatorbelt', 1),),
         'master': 'NPC audenian valius (reference 204308), whose services take clothing, 850 gold; sold: CLOT '
                   'hortatorbelt (Belt of the Hortator, value 1460), Crassius Curio\'s gift at his vote, which outside '
                   'the four INFO results of "Hlaalu Hortator" that hand it out no script, INFO condition or INFO '
                   'result of the three masters names'},
        {'id': 'audenianbuy', 'kind': 'buy', 'speaker': 'audenian valius', 'from_map': MAPS['telvanni enchanter'],
         'wares': (('sc_ondusisunhinging', 1), ('misc_soulgem_petty', 1)),
         'master': 'NPC audenian valius (reference 204308, Vivec, Telvanni Enchanter), an Imperial of House Telvanni, '
                   'class Enchanter Service, autocalc level 10, services 0x1140f (weapons, armour, clothing, books, '
                   'miscellaneous and magic items, enchanting), 850 gold; his record carries BOOK sc_ondusisunhinging '
                   '(Scroll of Ondusi\'s Unhinging, '
                   'value 73, Open 40 to 60 on touch) x-2, a restocking entry; his chest chest_small_01_soulgem '
                   '(reference 204345, lock 10, his) holds three MISC Misc_SoulGem_Petty (Petty Soul Gem, value 10); the '
                   'original\'s trade window offers a merchant\'s owned containers (BARTER-STOCK-OWNED-CONTAINERS-'
                   'MISSING-75)'},
        # the Enchanter's door out (204333), the Waistworks' west door out (203672), the run to the Foreign Quarter's
        # canton top (466163, cell 3,-10), that door into the Plaza, the Plaza's door to the Mages Guild (466268)
        {'id': 'guildroad', 'kind': 'road', 'legs': 5, 'walk_from': 1},
        {'id': 'janandbuy', 'kind': 'buy', 'speaker': 'janand maulinie', 'from_map': MAPS['vivec mages'],
         'wares': (('sc_ondusisunhinging', 1),), 'merchant_gold': 650,
         'master': 'NPC janand maulinie (reference 214973, Vivec, Guild of Mages), a Breton of the Mages Guild, class '
                   'Enchanter Service, level 7, services 0x1140f (weapons, armour, clothing, books, miscellaneous and magic '
                   'items, enchanting), 650 gold; his record carries BOOK sc_ondusisunhinging (value 73) x-1, a restocking '
                   'entry'},
        {'id': 'craeitabuy', 'kind': 'buy', 'speaker': 'craeita jullalian', 'from_map': MAPS['vivec mages'],
         'wares': (('p_restore_health_q', 2),), 'merchant_gold': 400,
         'master': 'NPC craeita jullalian (reference 214970, Vivec, Guild of Mages; her name reads Craetia Jullalian), '
                   'an Imperial of the Mages Guild, class Alchemist Service, level 10, services 0x2110 with potions, '
                   '400 gold; her chest chest_01_v_potion_al_03 (reference 338696, hers) holds two ALCH '
                   'p_restore_health_q (Quality Restore Health, value 80, Restore Health 20 for 5 s)'},
        {'id': 'guideroad', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'guidecaldera', 'kind': 'travel', 'speaker': 'flacassia fauseius', 'from_map': MAPS['vivec mages'],
         'row': 'Caldera, Guild of Mages', 'map': MAPS['caldera mages'], 'hours': 0, 'gold': True,
         'master': 'NPC flacassia fauseius (reference 214969, Vivec, Guild of Mages), class Guild Guide, her travel '
                   'record DODT 523.2 335.7 487.9 in Caldera, Guild of Mages; 10 gold before the barter, 0 hours'},
        {'id': 'thongsale', 'kind': 'sell', 'speaker': 'folms mirel', 'from_map': MAPS['caldera mages'],
         'wares': (('thong', 1),),
         'master': 'NPC folms mirel (reference 175839, Caldera, Guild of Mages), a Dark Elf of the Mages Guild, class '
                   'Enchanter Service, whose services take clothing, 1050 gold; sold: CLOT thong (Thong of Zainab, '
                   'value 2400), Ashkhan Kaushad\'s gift, which outside the INFO result of "Telvanni bride" that hands '
                   'it out no script, INFO condition or INFO result of the three masters names'},
        {'id': 'folmsbuy', 'kind': 'buy', 'speaker': 'folms mirel', 'from_map': MAPS['caldera mages'],
         'wares': (('sc_mark', 1), ('sc_leaguestep', 1)),
         'master': 'NPC folms mirel (reference 175839): his record carries BOOK sc_mark (Scroll of Mark, value 85, '
                   'Mark, cast once) x-5 and sc_leaguestep (Scroll of Leaguestep, value 85, Recall, cast once) x-5, '
                   'restocking entries'},
        {'id': 'ernandbuy', 'kind': 'buy', 'speaker': 'ernand thierry', 'from_map': MAPS['caldera mages'],
         'wares': (('p_restore_health_q', 2),),
         'master': 'NPC ernand thierry (reference 175836, Caldera, Guild of Mages), a Breton of the Mages Guild, class '
                   'Alchemist Service, trade services potions, 300 gold; his chest chest_01_v_potion_al_03 (reference '
                   '333452, his) holds two ALCH p_restore_health_q (value 80)'},
        {'id': 'guidebalmora', 'kind': 'travel', 'speaker': 'emelia duronia', 'from_map': MAPS['caldera mages'],
         'row': 'Balmora, Guild of Mages', 'map': MAPS['mages'], 'hours': 0, 'gold': True,
         'master': 'NPC emelia duronia (reference 470784, Caldera, Guild of Mages), class Guild Guide, her travel '
                   'record DODT -754.7 -1006.2 -640.2 in Balmora, Guild of Mages; 10 gold before the barter, 0 hours'},
        {'id': 'sharnbuy', 'kind': 'buy', 'speaker': 'sharn gra-muzgob', 'from_map': MAPS['mages'],
         'wares': (('p_restore_health_s', 4), ('p_restore_health_q', 2)),
         'master': 'NPC sharn gra-muzgob (reference 67617, Balmora, Guild of Mages), trade services potions, 200 gold; '
                   'her chest chest_01_v_potion_h_03 (reference 332054, hers) holds ALCH p_restore_health_s x-5 (value '
                   '35) and p_restore_health_q x-2 (value 80); rung 2 bought one of the five, and a chest\'s wares run '
                   'out in this build (MERCHANT-RESTOCK-WARES-RUN-OUT-75): four are left'},
        # kept as the named save file ghostgate_kit, which rung 74's session loads by its name
        {'id': 'gatekitkept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/ghostgate_kit\.aws;',
                    'the named save file written (the waypoint save ghostgate_kit)'),
                   (r'^dbg loadgame: loading file saves/files/ghostgate_kit\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B8_MeetVivec\): stage 55 now, active;', 'B8_MeetVivec read back active at 55'))},
        _HASPHAT[-1]),
}

# Rung 74 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): from the named save ghostgate_kit in the Guild of Mages of Balmora, the
# road to Ghostgate walked and run by the player's own keys, no ride and no teleport: out by the guild's door to the
# street (41910), north through Balmora along the Odai, north-east over the West Gash's hills and ridges and the Ashlands
# to the south side of Ghostgate, in by the Tower of Dawn's door (265533, cell 2,4); kept over the named save ghostgate.
# The cells between have almost no path grid (Morrowind.esm PGRD), so legs 2 to 8 are rows of road points
# (quests/main/seg_road_point) planned offline by tools/walk_route.py on a build's standing hull. The rung buys nothing:
# the purse is read, not checked against a floor.
QUESTS['quests/main/from_ghostgate_kit_to_ghostgate'] = {
    'title': 'the main quest from the named save ghostgate_kit: the road from the Guild of Mages of Balmora to Ghostgate '
             'walked and run, into the Tower of Dawn',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map %s$' % MAPS['mages'], 'the save\'s place, the guild hall of Balmora where Flacassia '
                                                        'Fauseius\'s ride arrives'),
                   (r'^assert journal B8_MeetVivec = 55$', 'Lord Vivec\'s plan of rung 72, B8_MeetVivec at 55'),
                   (r'^assert item wraithguard = 1$', 'Wraithguard carried'),
                   (r'^assert item bk_vivecs_plan = 1$', 'Lord Vivec\'s plan carried'),
                   (r'^assert item key_vivec_secret = 1$', 'the palace\'s secret door key carried'),
                   (r'^assert item p_levitation_s >= 2$', 'rung 73\'s Rising Force potions carried'),
                   (r'^assert item sc_ondusisunhinging >= 2$', 'rung 73\'s Open scrolls carried'),
                   (r'^assert item misc_soulgem_petty >= 1$', 'rung 73\'s Petty Soul Gem carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the rung buys nothing)'),
                   (r'^waitfor line "dbg ready: weapon: OK" timeout [0-9.]+$', 'a weapon readied for the road'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the named save file ghostgate_kit of quests/main/from_vivec_plan_to_ghostgate_kit: B8_MeetVivec 55, '
                   'Wraithguard, the plan and the kit of the last rungs, in the Guild of Mages of Balmora'},
        # the guild's door out (41910), seven legs of road points (Balmora's north end, cells -2,0, -1,0, 0,1, 1,2, 1,3
        # and the Tower of Dawn door's arrival place in cell 2,4), that door (265533)
        {'id': 'gateroad', 'kind': 'road', 'legs': 9, 'walk_from': 1},
        # kept as the named save file ghostgate, which rung 75's session loads by its name
        {'id': 'gatekept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/ghostgate\.aws;',
                    'the named save file written (the waypoint save ghostgate)'),
                   (r'^dbg loadgame: loading file saves/files/ghostgate\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(B8_MeetVivec\): stage 55 now, active;', 'B8_MeetVivec read back active at 55'))},
        _HASPHAT[-1]),
}

# THE PILLARS of Ghostgate's Temple (Morrowind.esm, cell "Ghostgate, Temple"; MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): each
# activator's script (shrineAralor and the eleven like it) asks a donation (35 for one who is not of the Temple, 5 below
# its rank 2, nothing from rank 2), then offers Cure Disease, Cure Blight, Cure Poison and the saint's blessing, its
# fourth button, which casts the saint's spell on the player for 2880 seconds and takes the donation. (stage, the
# pillar's reference, the spell's record id, its name, the label of its button, its effect); the last four are the ones
# the citadels' fights use (FIGHT_PILLARS), and the only ones a rung buys. Rung 75 bought all twelve up to commit
# f8086643d (v0.0.75), 420 gold, and no Restore Health, without which rung 77's fight is lost by the damage model (0 to
# 4 of 100 won): the other eight give nothing the fights use, so their 280 gold pays seven potions since.
PILLARS = (
    ('delyn', 271115, 'shield of st. delyn', 'Shield of St. Delyn', 'Resist Blight Disease 10'),
    ('felms', 271116, 'felms\' glory', 'Felms\' Glory', 'Fortify Restoration 5'),
    ('llothis', 271117, 'the rock of llothis', 'The Rock of Llothis', 'Fortify Willpower 5'),
    ('meris', 271118, 'meris\' warding', 'Meris\' Warding', 'Resist Corprus Disease 20'),
    ('olms', 271120, 'olms\' benediction', 'Olms\' Benediction', 'Resist Common Disease 20'),
    ('aralor', 271114, 'aralor\'s intervention', 'Aralor\'s Intervention', 'Fortify Personality 5'),
    ('seryn', 271123, 'seryn\'s shield', 'Seryn\'s Shield', 'Resist Poison 20'),
    ('veloth', 271124, 'veloth\'s indwelling', 'Veloth\'s Indwelling', 'Fortify Magicka 10'),
    ('vivec', 271156, 'vivec\'s fury', 'Vivec\'s Fury', 'Fortify Attack 5'),
    ('nerevar', 271119, 'spirit of nerevar', 'Spirit of Nerevar', 'Fortify Fatigue 20'),
    ('rilm', 271121, 'rilm\'s grace', 'Rilm\'s Grace', 'Fortify Endurance 5'),
    ('roris', 271122, 'roris\' bloom', 'Roris\' Bloom', 'Fortify Health 5'),
)
FIGHT_PILLARS = ('vivec', 'nerevar', 'rilm', 'roris')


def pillar_stages(which=None, donation=35):
    """The bless stages of the pillars WHICH (stage names; all twelve when None), in PILLARS' order, each paying the
    donation DONATION (the script's: 35 for one who is not of the Temple): the stages of quests/main/seg_pillar_blessing,
    called by quests/main/seg_temple_blessings_north, _south and _fight, in any rung that blesses
    in the Temple."""
    return tuple({'id': sid, 'kind': 'bless', 'ref': ref, 'spell': spell, 'label': label, 'donation': donation,
                  'map': MAPS['ghostgate temple'],
                  'lines': ((r'^Event: Item removed \(id: gold_001, count %d\b' % donation,
                             'the donation taken (the pillar\'s script: Player->RemoveItem Gold_001 %d)' % donation),),
                  'master': 'ACTI reference %d in Ghostgate, Temple, its script\'s second box\'s fourth button "%s": '
                            'Cast "%s" Player (%s for 2880 s), Player->RemoveItem Gold_001 %d' % (
                                ref, label, label, effect, donation)}
                 for sid, ref, spell, label, effect in PILLARS if which is None or sid in which)


# Rung 75 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75; the maintainer's decisions: Ghostgate's blessings played, each pillar its own
# checked step, the player's own gear repaired with tools bought at the exact price; the coordinator's of 2026-12-20 and
# 2026-12-21: the blessing segments callable again, Audenian Valius's 85 kept in reserve, no Intervention scroll bought):
# from the named save ghostgate in the Tower of Dawn, two Standard Restore Health from Rilvase Avani there; into the
# Temple and across it to the Tower of Dusk and its Lower
# Level; Repair Prongs on Dronos Llervu's page and the gear repaired with them; the Buoyant Armiger Enar Dralor asked
# about inside the Ghostfence (his map of the citadels, C0_Act_C_Expo 1); back to the Temple, five Standard Restore
# Health from Nilvyn Drothan and the four fight pillars;
# kept over the named save ghostgate_blessed, the blessings and the potions read back after its load.
# WHY SEVEN POTIONS FROM TWO MERCHANTS: rung 77's start asks for six (Dagoth Vemyn, 99 of 100 won by the damage model
# worked out in v0.0.75-dev12, none 0 to 4; not played yet), one more is for the way. Each merchant's chest is asked
# only for what it holds once, since a chest's restocking wares run out in this build
# (MERCHANT-RESTOCK-WARES-RUN-OUT-75).
QUESTS['quests/main/from_ghostgate_to_ghostgate_blessed'] = {
    'title': 'the main quest from the named save ghostgate: seven Restore Health potions bought from Rilvase Avani and '
             'Nilvyn Drothan, Repair Prongs from Dronos Llervu and the gear repaired with them, the Buoyant Armigers\' '
             'map of the citadels, and the four pillars of Ghostgate\'s Temple the citadels\' fights use, each '
             'blessing bought with its donation',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map %s$' % MAPS['tower of dawn'], 'the save\'s place, the Tower of Dawn entered by its south '
                                                                'door'),
                   (r'^assert journal B8_MeetVivec = 55$', 'Lord Vivec\'s plan of rung 72, B8_MeetVivec at 55'),
                   (r'^assert item wraithguard = 1$', 'Wraithguard carried'),
                   (r'^assert item bk_vivecs_plan = 1$', 'Lord Vivec\'s plan carried'),
                   (r'^assert item key_vivec_secret = 1$', 'the palace\'s secret door key carried'),
                   (r'^assert item p_levitation_s >= 2$', 'rung 73\'s Rising Force potions carried'),
                   (r'^assert item sc_ondusisunhinging >= 2$', 'rung 73\'s Open scrolls carried'),
                   (r'^assert item misc_soulgem_petty >= 1$', 'rung 73\'s Petty Soul Gem carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the game\'s own gold, beside '
                                                        'the ledger\'s figure)'),
                   (r'^waitfor item gold_001 >= \d+ timeout [0-9.]+$', 'the purse holds what the rung\'s potions, tool '
                                                                       'and donations take (its floor; the rung has no '
                                                                       'income)'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read'),
                   (r'^waitfor line "dbg autoheal: on: " timeout [0-9.]+$', 'the healing reflex set (a save does '
                                                                             'not keep it)')),
         'master': 'the named save file ghostgate of quests/main/from_ghostgate_kit_to_ghostgate: B8_MeetVivec 55, '
                   'Wraithguard, the plan and the kit of the last rungs, in Ghostgate\'s Tower of Dawn'},
        {'id': 'rilvasebuy', 'kind': 'buy', 'speaker': 'rilvase avani', 'from_map': MAPS['tower of dawn'],
         'wares': (('p_restore_health_s', 2),), 'merchant_gold': 350,
         'master': 'NPC rilvase avani (reference 270753, Ghostgate, Tower of Dawn), a Dark Elf Healer Service of the '
                   'Temple, level 9, 350 gold (trade services: potions); her chest chest_01_v_potion_h_02 (reference '
                   '341076) holds p_restore_health_s (Standard Restore Health Potion, value 35) x-2'},
        # the Tower of Dawn's door into the Temple (270854), the Temple's door into the Tower of Dusk (271125), its
        # stair door down to the Lower Level (271078)
        {'id': 'duskroad', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'dronosbuy', 'kind': 'buy', 'speaker': 'dronos llervu', 'from_map': MAPS['dusk lower'],
         'wares': (('repair_prongs', 1),), 'merchant_gold': 1050,
         'master': 'NPC dronos llervu (reference 271451, Ghostgate, Tower of Dusk Lower Level), a Dark Elf of House '
                   'Redoran, class Smith, level 14, 1050 gold; his record carries REPA repair_prongs (Repair Prongs, '
                   'value 6) x-10, repair_journeyman_01 (value 20) x-10 and repair_master_01 (value 50) x4'},
        {'id': 'repair', 'kind': 'repair', 'tool': 'repair_prongs',
         'master': 'REPA repair_prongs (Repair Prongs): the inventory\'s use of a repair tool opens its repair list '
                   '(the original\'s repair menu), each try\'s chance from Armorer, Strength and Luck and the tool\'s '
                   'quality, one use a try'},
        {'id': 'armiger', 'kind': 'talk', 'speaker': 'enar dralor', 'map': MAPS['dusk lower'], 'approach': True,
         'steps': (('topic:inside_the_ghostfence', 'inside the ghostfence'),),
         'effects': ((r'^Event: Item added \(id: bk_red_mountain_map, count 1\b', 'the map of the citadels given: '
                                                                                 'player->additem bk_red_mountain_map 1'),),
         'journal': ('C0_Act_C_Expo', 1),
         'master': 'DIAL "inside the Ghostfence" (added by Lord Vivec\'s plan, B8_MeetVivec 50): INFO '
                   '19737113301854929492 for the class Buoyant Armiger in the cell Ghostgate at B8_MeetVivec 50 or more, '
                   'player->additem bk_red_mountain_map 1, Journal C0_Act_C_Expo 1; NPC enar dralor (reference 271456, '
                   'Ghostgate, Tower of Dusk Lower Level), a Buoyant Armiger, level 19'},
        # the Lower Level's stair door up (271503), the Tower of Dusk's door into the Temple (271109)
        {'id': 'templeroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'nilvynbuy', 'kind': 'buy', 'speaker': 'nilvyn drothan', 'from_map': MAPS['ghostgate temple'],
         'wares': (('p_restore_health_s', 5),), 'merchant_gold': 150,
         'master': 'NPC nilvyn drothan (reference 271112, Ghostgate, Temple), a Dark Elf Priest Service of the Temple, '
                   'level 12, 150 gold (trade services: potions); the chest chest_01_v_potion_p_03 (reference 409115) '
                   'of the same owner holds p_restore_health_s x-5 (value 35) and p_restore_health_q x-2 (value 80)'},
    ) + pillar_stages(FIGHT_PILLARS) + (
        # kept as the named save file ghostgate_blessed, which rung 76's session loads by its name
        {'id': 'blessedkept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/ghostgate_blessed\.aws;',
                    'the named save file written (the waypoint save ghostgate_blessed)'),
                   (r'^dbg loadgame: loading file saves/files/ghostgate_blessed\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(C0_Act_C_Expo\): stage 1 now', 'C0_Act_C_Expo read back at 1'),
                   (r'(?i)^getspelleffects vivec\'s fury -> 1$', 'Vivec\'s Fury read active after the load'),
                   (r'(?i)^getspelleffects spirit of nerevar -> 1$', 'Spirit of Nerevar read active after the load'),
                   (r'(?i)^getspelleffects rilm\'s grace -> 1$', 'Rilm\'s Grace read active after the load'),
                   (r'(?i)^getspelleffects roris\' bloom -> 1$', 'Roris\' Bloom read active after the load'))},
        _HASPHAT[-1]),
}

# THE GHOSTGATE SHRINE (Morrowind.esm, ACTI furn_shrine_vivec_cure_03, reference 295108 in cell 2,5 of the Red Mountain
# Region, inside the Ghostfence): its script shrineGhostgate asks "Would you like to donate a Soul Gem and ask for a
# blessing?" (Yes, No) of one who carries a soul gem; Yes takes a Petty Soul Gem (Player->RemoveItem Misc_soulgem_petty
# 1), says "The Grace of Pride: ..." in a box without buttons, casts shrine_ghostgate_sp on the player (Fortify Magicka 50
# and Shield 25, 2880 s each, SPEL) and sets Journal TT_Ghostgate 100. The script has no else: the same Yes takes one of
# every other kind carried too (lesser, common, greater, grand), each with its own box and cast, so the rung carries
# none of them (its segment asserts it).
SHRINE_GHOSTGATE = 295108
# Rung 76 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75; the coordinator's decision of 2026-12-21: the original's way through, both
# switches used and each raised portcullis run through, no Levitation over the Ghostfence): from the named save
# ghostgate_blessed in Ghostgate's Temple, by the Tower of Dawn out under the gate (cell 2,4); the south switch
# (ex_gg_gateswitch_01, reference 296005, GG_OpenGate1) raises the first portcullis (248226), the passage run to the
# inner switch (ex_gg_gateswitch_02, reference 437731, GG_OpenGate2), which raises the second (248225), and the passage
# run out north of it (cell 2,5); road points up the mountain to the Ghostgate Shrine and its blessing for a Petty Soul
# Gem; kept over the named save ghostfence. The way through the gate building (ex_gg_01, reference 248212) is closed in
# the build's collision while its original is open (GHOSTGATE-PASSAGE-SEALED-HULL-75): until the builder's fix, this
# rung stops at gatepass's leg 2 and is that fault's check in play.
QUESTS['quests/main/from_ghostgate_blessed_to_ghostfence'] = {
    'title': 'the main quest from the named save ghostgate_blessed: out under Ghostgate by the Tower of Dawn, both '
             'switches of the gate used and the passage run through each raised portcullis, and the Ghostgate Shrine\'s '
             'blessing for a Petty Soul Gem inside the Ghostfence',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map %s$' % MAPS['ghostgate temple'], 'the save\'s place, Ghostgate\'s Temple beside its '
                                                                     'last pillar'),
                   (r'^assert journal B8_MeetVivec = 55$', 'Lord Vivec\'s plan of rung 72, B8_MeetVivec at 55'),
                   (r'^assert journal C0_Act_C_Expo = 1$', 'the Armigers\' map of rung 75, C0_Act_C_Expo at 1'),
                   (r'^assert item wraithguard = 1$', 'Wraithguard carried'),
                   (r'^assert item bk_red_mountain_map = 1$', 'the map of the citadels carried'),
                   (r'^assert item misc_soulgem_petty >= 1$', 'rung 73\'s Petty Soul Gem carried, the shrine\'s gift'),
                   (r'^assert item p_restore_health_s >= 7$', 'rung 75\'s seven Standard Restore Health carried, for '
                                                              'Dagoth Vemyn'),
                   (r'^assert item p_levitation_s >= 2$', 'rung 73\'s Rising Force potions carried'),
                   (r'^assert item sc_ondusisunhinging >= 2$', 'rung 73\'s Open scrolls carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the rung pays no gold)'),
                   (r'^waitfor line "vivec\'s fury -> 1" timeout [0-9.]+$', 'Vivec\'s Fury read active from the save'),
                   (r'^waitfor line "roris\' bloom -> 1" timeout [0-9.]+$', 'Roris\' Bloom read active from the save'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read'),
                   (r'^waitfor line "dbg autoheal: on: " timeout [0-9.]+$', 'the healing reflex set (a save does '
                                                                             'not keep it)')),
         'master': 'the named save file ghostgate_blessed of quests/main/from_ghostgate_to_ghostgate_blessed: '
                   'B8_MeetVivec 55, C0_Act_C_Expo 1, Wraithguard, the map of the citadels and the kit of the last '
                   'rungs, the four fight pillars\' blessings running, in Ghostgate\'s Temple'},
        # the Temple's door into the Tower of Dawn (271126), the Tower of Dawn's door out below the gate (270858)
        {'id': 'towerroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        # the Mark for rung 79's Leaguestep: the scroll's use line and the mark the game then keeps
        {'id': 'mark', 'kind': 'cast', 'item': 'sc_mark', 'name': 'Scroll of Mark', 'map': 'vf1184',
         'lines': ((r'^The game\'s mark \(the Mark spell\): map vf1184 outdoors, original ',
                    'the mark kept at Ghostgate, read back (dbg mark spell)'),),
         'master': 'BOOK sc_mark "Scroll of Mark", Cast Once, Self Mark; bought in rung 73'},
        # the south switch used (leg 1), the passage run through the first portcullis to the inner switches (leg 2), the
        # inner switch of the second portcullis used (leg 3), the passage run out north of it (leg 4)
        {'id': 'gatepass', 'kind': 'road', 'legs': 4, 'walk_from': 1, 'levers': {1: 296005, 3: 437731}},
        # road points up the mountain to the shrine (tools/walk_route.py on the dev11 hull, from the north switch)
        {'id': 'shrineroad', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'shrine', 'kind': 'bless', 'ref': SHRINE_GHOSTGATE, 'spell': 'shrine_ghostgate_sp',
         'label': 'The Grace of Pride', 'choice': None, 'gift': ('misc_soulgem_petty', 1), 'map': 'vf1185',
         'lines': ((r'^Event: Message box notice \(by [^;]*reference %d; .*text: The Grace of Pride: ' % SHRINE_GHOSTGATE,
                    'the shrine\'s blessing told, its box without buttons ("The Grace of Pride: ...")'),
                   (r'^Event: Journal updated \(id: TT_Ghostgate, index 100\)',
                    'TT_Ghostgate 100 (the shrine\'s script: Journal TT_Ghostgate 100)')),
         'master': 'ACTI furn_shrine_vivec_cure_03, reference %d in cell 2,5 (Red Mountain Region), its script '
                   'shrineGhostgate: with a Petty Soul Gem carried, "Would you like to donate a Soul Gem and ask for a '
                   'blessing?" (Yes, No); Yes: Player->RemoveItem Misc_soulgem_petty 1, the box "The Grace of Pride: '
                   '...", Cast shrine_ghostgate_sp Player (Fortify Magicka 50, Shield 25, 2880 s), Journal TT_Ghostgate '
                   '100' % SHRINE_GHOSTGATE},
        # kept as the named save file ghostfence, which rung 77's session loads by its name
        {'id': 'fencekept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/ghostfence\.aws;',
                    'the named save file written (the waypoint save ghostfence)'),
                   (r'^dbg loadgame: loading file saves/files/ghostfence\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(TT_Ghostgate\): stage 100 now', 'TT_Ghostgate read back at 100'),
                   (r'(?i)^getspelleffects shrine_ghostgate_sp -> 1$', 'the shrine\'s blessing read active after the '
                                                                       'load'),
                   (r'(?i)^getspelleffects vivec\'s fury -> 1$', 'Vivec\'s Fury read active after the load'),
                   (r'(?i)^getspelleffects roris\' bloom -> 1$', 'Roris\' Bloom read active after the load'))},
        _HASPHAT[-1]),
}

# Rung 76's fallback without the Mark: Mark and Recall are not seen in play yet (MARK-RECALL-73), and a fault in them
# must not stop the main quest. The same stages over the same save; rung 79 then walks home.
QUESTS['quests/main/from_ghostgate_blessed_to_ghostfence_unmarked'] = {
    'title': 'rung 76 without the Mark, the fallback: from the named save ghostgate_blessed through Ghostgate by its '
             'two switches to the Ghostgate Shrine\'s blessing',
    'stages': tuple(s for s in QUESTS['quests/main/from_ghostgate_blessed_to_ghostfence']['stages']
                    if s['id'] != 'mark'),
}

# Rung 77 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, Morrowind.esm, The Citadels of the Sixth House: Sunder): from the named
# save ghostfence beside the Ghostgate Shrine, north-west over Red Mountain's west flank inside the Ghostfence to
# Citadel Vemynal, every leg walked and run (no Levitation, no teleport: walk_from 1); the citadel's door in cell 0,10
# (door_dwrv_load00, reference 248708) into the Outer Fortress; the fortress walked over its path grid to its door down
# to the Hall of Torque (258178), its creatures fought on the way (Dagoth Garel, Dagoth Nilor, a greater bonewalker, an
# ash zombie); Dagoth Vemyn fought to his death and Sunder taken from his body, its own script writing C0_Act_C 15; back
# up by the hall's door (383967) and out by the fortress's (258177) to cell 0,10; kept over the named save sunder.
# The road's points are tools/walk_route.py's on the dev11 hull, in 34 stretches: one plan over the whole road (47,621
# units straight) gave no answer in 22 minutes (WALK-ROUTE-LONG-PLAN-NO-ANSWER-75). On that hull the valley west of the
# crater meets the valley that leads to the citadel only over a band of ground too steep to stand on (about -3000
# 74700, cell -1,9): no walk goes up it, so the road goes down it one way (walk_route --descend 300: slides of 282 and
# 218 units, under the game's fall damage line of 400), each slide named in the macro; leg 8 is that band alone, so a
# walk the engine does not take down it fails there by name.
SUNDER_VEMYN = 383960
# the heavy things carried away from Vemynal (Morrowind.esm WEAP and ARMO weights), named when the load is over
SUNDER_LOAD = (('sunder', 40), ('silver war axe', 19.2), ('bonemold_boots', 16), ('wraithguard', 15),
               ('bonemold_towershield', 13))
_VEMYN = {SUNDER_VEMYN: 'dagoth vemyn'}
VEMYNAL_ROAD_LEGS = 13   # twelve legs of road points (189 points, about 68,700 units walked), then the citadel's door
QUESTS['quests/main/from_ghostfence_to_sunder'] = {
    'title': 'the main quest from the named save ghostfence: over Red Mountain\'s west flank inside the Ghostfence to '
             'Citadel Vemynal, through its Outer Fortress to the Hall of Torque, Dagoth Vemyn fought and Sunder taken '
             'from his body, and out again',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map vf1185$', 'the save\'s place, beside the Ghostgate Shrine (cell 2,5)'),
                   (r'^assert journal B8_MeetVivec = 55$', 'Lord Vivec\'s plan of rung 72, B8_MeetVivec at 55'),
                   (r'^assert journal C0_Act_C_Expo = 1$', 'the Armigers\' map of rung 75, C0_Act_C_Expo at 1'),
                   (r'^assert journal TT_Ghostgate = 100$', 'the Ghostgate Shrine\'s blessing of rung 76, TT_Ghostgate at '
                                                            '100'),
                   (r'^assert item wraithguard = 1$', 'Wraithguard carried'),
                   (r'^assert item bk_red_mountain_map = 1$', 'the map of the citadels carried'),
                   (r'^assert item sunder = 0$', 'no Sunder yet'),
                   (r'^assert item p_restore_health_s >= 6$', 'six Standard Restore Health carried for Dagoth Vemyn '
                                                              '(rung 75 buys seven)'),
                   (r'^assert item p_levitation_s >= 2$', 'rung 73\'s Rising Force potions carried'),
                   (r'^assert item sc_ondusisunhinging >= 2$', 'rung 73\'s Open scrolls carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the rung pays no gold)'),
                   (r'^waitfor line "shrine_ghostgate_sp -> 1" timeout [0-9.]+$', 'the Ghostgate Shrine\'s blessing read '
                                                                                 'active from the save'),
                   (r'^waitfor line "vivec\'s fury -> 1" timeout [0-9.]+$', 'Vivec\'s Fury read active from the save'),
                   (r'^waitfor line "roris\' bloom -> 1" timeout [0-9.]+$', 'Roris\' Bloom read active from the save'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read'),
                   (r'^waitfor line "dbg autoheal: on: " timeout [0-9.]+$', 'the healing reflex set (a save does '
                                                                             'not keep it)')),
         'master': 'the named save file ghostfence of quests/main/from_ghostgate_blessed_to_ghostfence: B8_MeetVivec 55, '
                   'C0_Act_C_Expo 1, TT_Ghostgate 100, Wraithguard, the map of the citadels and the kit of the last '
                   'rungs, beside the Ghostgate Shrine'},
        # the road's legs of points (tools/walk_route.py on the dev11 hull), then the citadel's door 248708
        {'id': 'citadelroad', 'kind': 'road', 'legs': VEMYNAL_ROAD_LEGS, 'walk_from': 1},
        # the Outer Fortress walked over its path grid to its door down to the Hall of Torque (258178)
        {'id': 'torqueroad', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'vemyn', 'kind': 'fight', 'foes': _VEMYN, 'journal': ('C0_Act_C', 15), 'by_player': True,
         'lines': ((r'^dbg npcloot: OK: .*\(reference %d\) looted ' % SUNDER_VEMYN, 'his body searched (dbg npcloot)'),
                   (r'^Event: Item added \(id: sunder, count 1\b', 'Sunder taken'),
                   (r'(?i)^Event: Item added \(id: amulet of 6th house, count 1\b', 'his Sixth House Amulet taken'),
                   (r'(?i)^Event: Item added \(id: artifact_amulet of heartheal, count 1\b',
                    'his Amulet of Heartheal taken')),
         'what': 'Dagoth Vemyn, the ash vampire in the Hall of Torque who carries Sunder and attacks on sight, walked '
                 'to and fought in this stage',
         'master': 'CREA dagoth vemyn (an ash vampire, level 30, Fight 90; its inventory: sunder 1, artifact_amulet of '
                   'heartheal 1, amulet of 6th house 1, ingred_ash_salts_01 1), placed in Vemynal, Hall of Torque, '
                   'reference %d; WEAP sunder is placed nowhere, its script ouch_sunder writes Journal C0_Act_C 15 the '
                   'first frame the player carries it (and hurts only while it is equipped without Wraithguard); no '
                   'script or dialogue result sets C0_Act_C below 10, so his death writes none' % SUNDER_VEMYN},
        # back up by the Hall of Torque's door (383967) and out by the Outer Fortress's (258177) to cell 0,10
        {'id': 'fortressout', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        # kept as the named save file sunder, which rung 78's session loads by its name
        {'id': 'sunderkept', 'kind': 'kept', 'load': SUNDER_LOAD,
         'lines': ((r'^dbg savegame: saved file saves/files/sunder\.aws;', 'the named save file written (the waypoint '
                                                                           'save sunder)'),
                   (r'^dbg loadgame: loading file saves/files/sunder\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(C0_Act_C\): stage 15 now', 'C0_Act_C read back at 15'))},
        _HASPHAT[-1]),
}

# Rung 78 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, Morrowind.esm, The Citadels of the Sixth House: Keening): from the named
# save sunder outside Citadel Vemynal, every leg walked and run (walk_from 1, no Levitation, no ride, no teleport), to
# Citadel Odrosal's door (door_dwrv_load00, reference 243962, cell 3,7) into its Dwemer Training Academy; the Academy's
# locked inner door (door_dwrv_inner00, reference 258032, lock 20, its key key_odros on Dagoth Odros, who is not fought)
# opened with one of rung 73's Scrolls of Ondusi's Unhinging and crossed as a hinged door; the Academy's door up into the
# Tower (258078); Keening taken where it lies (reference 261876), its own script writing the entry at C0_Act_C 10; back
# down; the Dwemer Cuirass on a table by the way (258067, owned by no one) taken for rung 79's sale; back through the
# inner door left open, out by the Academy's door (257997) to cell 3,7; on foot to the Ghostgate
# Shrine and down to Ghostgate's north switch, through the gate by its two switches from the north (296004 raises the
# second portcullis, 296007 between them the first), kept over the named save keening in Ghostgate's courtyard.
# The roads' points are tools/walk_route.py's on the dev11 hull, in stretches. On that hull the walk off Vemynal's
# ledge to the south-west (the way round the crater's west side) finds no way, and the land route back over the steep
# band rung 77 slid down is not walked up (TERRAIN-COLLISION-ABOVE-LAND-STEEP-BAND-75), so the road goes the other way
# round: east along the crater's north rim (one slide of 284 units down a step in cell 2,9, leg 5 alone), north-east
# down into the ashlands, south along them and south-west up to Odrosal (219 points, about 108,000 units, 69 stretches).
# A flood of the same hull from Vemynal's front with drops of up to 300 units found that way, and the Ghostgate
# Shrine only through Odrosal; so no potion is drunk for the way. Odrosal to the shrine is 71 points (12 stretches, no
# slide). The way through the gate needs its passage open in the build's collision, as rung 76's does
# (GHOSTGATE-PASSAGE-SEALED-HULL-75).
KEENING_REF, ODROS_DOOR, CUIRASS_REF = 261876, 258032, 258067
ODROSAL_ROAD_LEGS = 17   # fifteen legs of road points, Odrosal's door, the walk to the Academy's inner door
# the heavy things carried away from Odrosal, named when the load is over (Morrowind.esm record weights)
KEENING_LOAD = SUNDER_LOAD + (('dwemer_cuirass', 30), ('keening', 9))
QUESTS['quests/main/from_sunder_to_keening'] = {
    'title': 'the main quest from the named save sunder: on foot from Citadel Vemynal round the crater\'s north rim to '
             'Citadel Odrosal, its inner door opened with an Open scroll, Keening taken in its Tower; kept in its '
             'Academy',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map vf1043$', 'the save\'s place, outside Citadel Vemynal (cell 0,10)'),
                   (r'^assert journal B8_MeetVivec = 55$', 'Lord Vivec\'s plan of rung 72, B8_MeetVivec at 55'),
                   (r'^assert journal C0_Act_C_Expo = 1$', 'the Armigers\' map of rung 75, C0_Act_C_Expo at 1'),
                   (r'^assert journal TT_Ghostgate = 100$', 'the Ghostgate Shrine\'s blessing of rung 76, TT_Ghostgate at '
                                                            '100'),
                   (r'^assert journal C0_Act_C = 15$', 'Sunder\'s entry of rung 77, C0_Act_C at 15'),
                   (r'^assert item sunder = 1$', 'Sunder carried'),
                   (r'^assert item wraithguard = 1$', 'Wraithguard carried'),
                   (r'^assert item bk_red_mountain_map = 1$', 'the map of the citadels carried'),
                   (r'^assert item keening = 0$', 'no Keening yet'),
                   (r'^assert item p_levitation_s >= 2$', 'rung 73\'s Rising Force potions carried'),
                   (r'^assert item sc_ondusisunhinging >= 2$', 'rung 73\'s Open scrolls carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console (the rung pays no gold)'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read'),
                   (r'^waitfor line "dbg autoheal: on: " timeout [0-9.]+$', 'the healing reflex set (a save does '
                                                                             'not keep it)')),
         'master': 'the named save file sunder of quests/main/from_ghostfence_to_sunder: B8_MeetVivec 55, C0_Act_C_Expo '
                   '1, TT_Ghostgate 100, C0_Act_C 15, Sunder, Wraithguard, the map of the citadels and the kit of the '
                   'last rungs, outside Citadel Vemynal'},
        # the road's legs of points (tools/walk_route.py on the dev11 hull), Odrosal's door 243962, the walk to the
        # Academy's locked inner door 258032
        {'id': 'odrosalroad', 'kind': 'road', 'legs': ODROSAL_ROAD_LEGS, 'walk_from': 1},
        {'id': 'odrosopen', 'kind': 'cast', 'item': 'sc_ondusisunhinging', 'name': 'Scroll of Ondusi\'s Unhinging',
         'map': MAPS['odrosal academy'],
         'lines': ((_UNLOCKED, 'the Academy\'s inner door unlocked, the game\'s notice (GMST sMagicOpenSuccess)'),),
         'master': 'DOOR door_dwrv_inner00 (reference %d, Odrosal, Dwemer Training Academy, a hinged door, not a load '
                   'door), lock 20, key key_odros (carried by Dagoth Odros, not fought), no owner (no trespass: '
                   'aw_security.c trespass needs an owner); BOOK sc_ondusisunhinging, Cast Once, Touch Open 40 to 60: '
                   'every magnitude reaches the lock\'s 20 (aw_security_rules.c AW_SecurityOpen)' % ODROS_DOOR},
        # through the opened inner door as a hinged door (258032), the Academy's door up into the Tower (258078)
        {'id': 'towerroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'keening', 'kind': 'take', 'item': 'keening', 'map': MAPS['odrosal tower'],
         'effects': ((r'^Event: Item added \(id: keening, count 1\b', 'Keening carried'),),
         'journal': ('C0_Act_C', 10),
         'master': 'WEAP keening "Keening" (reference %d, Odrosal, Tower), no owner, no lock; its script ouch_keening '
                   'writes Journal C0_Act_C 10 the first frame the player carries it (Player->GetItemCount "keening", '
                   'doOnce) and hurts only while it is equipped without Wraithguard; C0_Act_C is at 15 (Sunder), so the '
                   'entry at 10 is added and the kept index stays 15 (engine/aga/src/aw_mwhost.c host_journal_set, '
                   'JOURNAL-LOWER-INDEX-ENTRY-64)' % KEENING_REF},
        # the Tower's door back down (261874)
        {'id': 'towerdown', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        # the one thing taken for its gold, which pays trainers before Dagoth Ur (why, and what the last fights
        # really need: the comment of rung 79)
        {'id': 'cuirass', 'kind': 'take', 'item': 'dwemer_cuirass', 'map': MAPS['odrosal academy'], 'journal': None,
         'effects': ((r'^Event: Item added \(id: dwemer_cuirass, count 1\b', 'the Dwemer Cuirass carried'),),
         'master': 'ARMO dwemer_cuirass "Dwemer Cuirass" (reference %d, Odrosal, Dwemer Training Academy), value 1050, 30 '
                   'pounds; the reference has no owner (ANAM), no owning faction (CNAM) or rank (INDX) and no global '
                   'variable (BNAM), no lock and no trap: taking it is no theft; no INFO condition or result and no '
                   'script of the three masters names it' % CUIRASS_REF},
        # kept as the named save file keening, which rung 79's session loads by its name
        {'id': 'keeningkept', 'kind': 'kept', 'load': KEENING_LOAD,
         'lines': ((r'^dbg savegame: saved file saves/files/keening\.aws;', 'the named save file written (the waypoint '
                                                                            'save keening)'),
                   (r'^dbg loadgame: loading file saves/files/keening\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(C0_Act_C\): stage 15 now', 'C0_Act_C read back at 15'))},
        _HASPHAT[-1]),
}

# Rung 79 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75), a declared side rung: from the named save keening in Odrosal's Academy
# home by the Scroll of Leaguestep to the Mark of rung 76, then Ghostgate's two towers and its Temple walked once for
# what the last fights take: Dagoth Vemyn's 6th House Amulet (724 by the page's rule) and the Dwemer Cuirass (376) sold,
# a Scroll of Warrior's Blessing and one of Purity of Body, two Quality Restore Health and two sujamma bought (554
# together); kept over keening_sold. The preparations for Dagoth Ur are the four fight pillars renewed (FIGHT_PILLARS,
# 35 each) and Repair Prongs (6), 146 of the 902 it leaves. This comment first called all twelve pillars needed (commit
# 63132bca2 for v0.0.75), then the gold training money (f8086643d); neither is needed: by the damage model of
# v0.0.75-dev12 potions win that fight at the level the run has. The fallback (from_keening_to_keening_sold_on_foot)
# walks home instead: Mark and Recall are not seen in play yet (MARK-RECALL-73). Neither entry sets a journal, so the
# chart's row names them by its checks.
QUESTS['quests/main/from_keening_to_keening_sold'] = {
    'title': 'the main quest from the named save keening: by the Scroll of Leaguestep from Odrosal to the Mark below '
             'Ghostgate, the 6th House Amulet and the Dwemer Cuirass sold, and the scrolls, potions and sujamma of the '
             'last fights bought',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map %s$' % MAPS['odrosal academy'], 'the save\'s place, Odrosal\'s Dwemer Training '
                                                                    'Academy'),
                   (r'^assert journal B8_MeetVivec = 55$', 'Lord Vivec\'s plan of rung 72, B8_MeetVivec at 55'),
                   (r'^assert journal TT_Ghostgate = 100$', 'the Ghostgate Shrine\'s blessing of rung 76, TT_Ghostgate at '
                                                            '100'),
                   (r'^assert journal C0_Act_C = 15$', 'Sunder\'s entry of rung 77, C0_Act_C at 15'),
                   (r'^assert item keening = 1$', 'Keening carried'),
                   (r'^assert item sunder = 1$', 'Sunder carried'),
                   (r'^assert item wraithguard = 1$', 'Wraithguard carried'),
                   (r'^assert item dwemer_cuirass = 1$', 'the Dwemer Cuirass of Odrosal\'s Academy carried'),
                   (r'^assert item "amulet of 6th house" = 1$', 'Dagoth Vemyn\'s 6th House Amulet carried'),
                   (r'^assert item "artifact_amulet of heartheal" = 1$', 'his Amulet of Heartheal carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read'),
                   (r'^waitfor line "dbg autoheal: on: " timeout [0-9.]+$', 'the healing reflex set (a save does '
                                                                             'not keep it)')),
         'master': 'the named save file keening of quests/main/from_sunder_to_keening: C0_Act_C 15, Keening, Sunder, '
                   'Wraithguard, the Dwemer Cuirass and the kit of the last rungs, in Odrosal\'s Academy'},
        # the Leaguestep: the mark still kept and teleporting allowed, both read before the scroll is spent, its use
        # line and the map it lands on
        {'id': 'recall', 'kind': 'cast', 'item': 'sc_leaguestep', 'name': 'Scroll of Leaguestep',
         'map': MAPS['odrosal academy'], 'to': 'vf1184',
         'lines': ((r'^The game\'s mark \(the Mark spell\): map vf1184 outdoors, original ',
                    'the Mark of rung 76 still kept'),
                   (r'^Teleporting allowed by the scripts', 'teleporting allowed by the scripts')),
         'master': 'BOOK sc_leaguestep "Scroll of Leaguestep", Cast Once, Self Recall; bought in rung 73. No script '
                   'turns teleporting off before Akulakhan\'s Chamber (DagothUrCreature2)'},
        # the front of the Tower of Dawn, its outer door (265533), its stair door down to the Lower Level (270856)
        {'id': 'dawnroad', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        # no 'merchant_gold': on a sell stage that figure claims a Max Sale of his whole purse; this one is at the offer
        {'id': 'amuletsale', 'kind': 'sell', 'speaker': 'faras thirano', 'from_map': MAPS['dawn lower'],
         'wares': (('amulet of 6th house', 1),),
         'master': 'NPC faras thirano (reference 271159, Ghostgate, Tower of Dawn Lower Level), a Dark Elf of the '
                   'Temple, class Enchanter Service, whose services take clothing, 1400 gold; sold: CLOT amulet of '
                   '6th house (6th House Amulet, value 2000), from Dagoth Vemyn\'s body in rung 77, which no script, '
                   'INFO condition, INFO result or text of the three masters names'},
        {'id': 'scrollbuy', 'kind': 'buy', 'speaker': 'faras thirano', 'from_map': MAPS['dawn lower'],
         'wares': (('sc_warriorsblessing', 1), ('sc_purityofbody', 1)),
         'master': 'NPC faras thirano (reference 271159): his record carries BOOK sc_warriorsblessing (value 152, '
                   'Fortify Attack 10 to 30 for 60 s, cast once) x-2 and sc_purityofbody (value 119, Restore Health '
                   '200 and Restore Fatigue 200, cast once) x-1, restocking entries'},
        # back up (271223) and by the Tower of Dawn's door into the Temple (270854)
        {'id': 'templeroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'qualitybuy', 'kind': 'buy', 'speaker': 'nilvyn drothan', 'from_map': MAPS['ghostgate temple'],
         'wares': (('p_restore_health_q', 2),),
         'master': 'NPC nilvyn drothan (reference 271112): his chest chest_01_v_potion_p_03 (reference 409115) holds '
                   'two p_restore_health_q (value 80) beside the five Standard rung 75 bought'},
        # the Temple's door into the Tower of Dusk (271125)
        {'id': 'duskroad', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'sujammabuy', 'kind': 'buy', 'speaker': 'galore salvi', 'from_map': MAPS['tower of dusk'],
         'wares': (('potion_local_liquor_01', 2),), 'merchant_gold': 650,
         'master': 'NPC galore salvi (reference 270864, Ghostgate, Tower of Dusk), a Dark Elf Publican of House '
                   'Redoran, 650 gold: her record carries ALCH potion_local_liquor_01 (Sujamma, value 30, Fortify '
                   'Strength 50 for 60 s) x-5, a restocking entry'},
        # the Tower of Dusk's stair door down to its Lower Level (271078)
        {'id': 'stairroad', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'armoursale', 'kind': 'sell', 'speaker': 'dronos llervu', 'from_map': MAPS['dusk lower'],
         'wares': (('dwemer_cuirass', 1),),
         'master': 'NPC dronos llervu (reference 271451, Ghostgate, Tower of Dusk Lower Level), a Dark Elf of House '
                   'Redoran, class Smith, level 14, 1050 gold, his Barter flags with armour; sold: ARMO dwemer_cuirass '
                   '(Dwemer Cuirass, value 1050), taken in rung 78 from Odrosal\'s Dwemer Training Academy, owned by no '
                   'one there'},
        # kept as the named save file keening_sold, which rung 80's session loads by its name
        {'id': 'soldkept', 'kind': 'kept',
         'lines': ((r'^dbg savegame: saved file saves/files/keening_sold\.aws;',
                    'the named save file written (the waypoint save keening_sold)'),
                   (r'^dbg loadgame: loading file saves/files/keening_sold\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(C0_Act_C\): stage 15 now', 'C0_Act_C read back at 15'))},
        _HASPHAT[-1]),
}
_SOLD = QUESTS['quests/main/from_keening_to_keening_sold']['stages']
QUESTS['quests/main/from_keening_to_keening_sold_on_foot'] = {
    'title': 'rung 79 without the Leaguestep, the fallback: from the named save keening on foot from Odrosal through '
             'both portcullises to Ghostgate, the same sales and purchases',
    'stages': _SOLD[:1] + (
        # back through the inner door left open (258032), the Academy's door out (257997) to cell 3,7
        {'id': 'academyout', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        # Odrosal's front down the south-west flank to the Ghostgate Shrine (four legs of points), then rung 76's shrine
        # road the other way round, down to the gate's north switch
        {'id': 'gateroad', 'kind': 'road', 'legs': 5, 'walk_from': 1},
        # the north switch used (leg 1: ex_gg_gateswitch_02, GG_OpenGate2, the second portcullis), the passage run
        # through it to the switches between the portcullises (leg 2), the switch of the first portcullis used (leg 3:
        # ex_gg_gateswitch_01, GG_OpenGate1), the passage run out south of it (leg 4)
        {'id': 'gatepass', 'kind': 'road', 'legs': 4, 'walk_from': 1, 'levers': {1: 296004, 3: 296007}},
    ) + _SOLD[2:],
}

# Rung 80 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, Morrowind.esm, The Citadels of the Sixth House: into Dagoth Ur's citadel):
# from the named save keening_sold beside Dronos Llervu below the Tower of Dusk, Repair Prongs bought on his page and
# the gear repaired with them; up into the Temple and the four fight pillars renewed (35 each), for rung 81's fights;
# out by the Tower of Dawn under the gate by its two switches and up to the Ghostgate Shrine (rung 76's legs); rung 77's
# road to Citadel Vemynal's front (its twelve legs of points) and rung 78's first five legs up the crater's north-west
# flank and east along its north rim; six legs of points south into the crater and down the path grid of cell 2,8 to
# the crank of Dagoth Ur's citadel (ex_dwrv_crank_dagoth, reference 210945). Its script Dagoth_doors turns the two gates
# (dagoth_door00 and dagoth_door01, statics at 19157 70382) open over its first 6 s, holds them until 12 s and shuts
# them by 18 s, so the run to them (two points) and the use of the citadel's door behind them (door_dwrv_load00,
# reference 210892) follow at once; into the Outer Facility; kept over the named save facility. Every leg is walked and
# run (walk_from 1): no Levitation, no teleport. The crater's points are tools/walk_route.py's on the v0.0.75 release
# hull (330a72a), in 26 stretches. On that hull the crater is walked into only from its north rim: floods from the
# Ghostgate Shrine to the south and east and from rung 77's road over the west flank, with drops of up to 350 units,
# reach no ground inside it; and the original's path grid from the crater's floor down to the crank runs over a band of
# ground too steep to stand on, about 100 units above the land (TERRAIN-COLLISION-ABOVE-LAND-STEEP-BAND-75, seen there
# on the release hull), which the walk goes down one way by two slides and a drop (343, 145 and 213 units, under the
# game's fall damage line of 400): craterroad's leg 5 alone, so a walk the engine does not take down it fails there.
CRANK_DAGOTH, CITADEL_DOOR = 210945, 210892
CRATER_ROAD_LEGS = 6     # six legs of road points (95 points) from the north rim to the crank
# the heavy things carried into the citadel (Morrowind.esm record weights), named when the load is over: rung 78's
# less the Dwemer Cuirass sold in rung 79
FACILITY_LOAD = SUNDER_LOAD + (('keening', 9),)
_BLESSED_STAGES = {s['id']: s for s in QUESTS['quests/main/from_ghostgate_to_ghostgate_blessed']['stages']}
_FENCE_STAGES = {s['id']: s for s in QUESTS['quests/main/from_ghostgate_blessed_to_ghostfence']['stages']}
QUESTS['quests/main/from_keening_sold_to_facility'] = {
    'title': 'the main quest from the named save keening_sold: the gear repaired and the four fight blessings renewed '
             'at Ghostgate, out through the gate and on foot past Citadel Vemynal round the crater\'s north rim and '
             'down into it, the crank of Dagoth Ur\'s citadel turned and its door run through while its gates stand '
             'open, into the Outer Facility',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map %s$' % MAPS['dusk lower'], 'the save\'s place, beside Dronos Llervu below the Tower '
                                                              'of Dusk'),
                   (r'^assert journal B8_MeetVivec = 55$', 'Lord Vivec\'s plan of rung 72, B8_MeetVivec at 55'),
                   (r'^assert journal TT_Ghostgate = 100$', 'the Ghostgate Shrine\'s blessing of rung 76, TT_Ghostgate '
                                                            'at 100'),
                   (r'^assert journal C0_Act_C = 15$', 'Sunder\'s entry of rung 77, C0_Act_C at 15'),
                   (r'^assert item keening = 1$', 'Keening carried'),
                   (r'^assert item sunder = 1$', 'Sunder carried'),
                   (r'^assert item wraithguard = 1$', 'Wraithguard carried'),
                   (r'^assert item dwemer_cuirass = 0$', 'the Dwemer Cuirass sold in rung 79'),
                   (r'^assert item "artifact_amulet of heartheal" = 1$', 'the Amulet of Heartheal carried'),
                   (r'^assert item sc_warriorsblessing >= 1$', 'Faras Thirano\'s Scroll of Warrior\'s Blessing carried'),
                   (r'^assert item potion_local_liquor_01 >= 2$', 'the two sujamma carried'),
                   (r'^assert item p_restore_health_q >= 2$', 'the two Quality Restore Health carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console'),
                   (r'^waitfor item gold_001 >= \d+ timeout [0-9.]+$', 'the purse holds what the prongs and the four '
                                                                       'donations take (its floor; the rung has no '
                                                                       'income)'),
                   (r'^dbg inventory kinds$', 'the load read before the road'),
                   (r'^player->getstrength$', 'the Strength read before the road'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read'),
                   (r'^waitfor line "dbg autoheal: on: " timeout [0-9.]+$', 'the healing reflex set (a save does '
                                                                             'not keep it)')),
         'master': 'the named save file keening_sold of quests/main/from_keening_to_keening_sold: C0_Act_C 15, Keening, '
                   'Sunder, Wraithguard and the last fights\' kit, below Ghostgate\'s Tower of Dusk'},
        # rung 75's purchase from Dronos Llervu, but no 'merchant_gold': he paid for rung 79's Dwemer Cuirass from his
        # purse just before, and OpenMW 0.51 restores a merchant's gold only 24 game hours after his last barter
        # (mwgui/dialogue.cpp, fBarterGoldResetDelay), so his gold here is not his record's 1050; the trade's own sums
        # are held as in every purchase
        {k: v for k, v in _BLESSED_STAGES['dronosbuy'].items() if k != 'merchant_gold'},
        _BLESSED_STAGES['repair'],
        # the Lower Level's stair door up (271503), the Tower of Dusk's door into the Temple (271109)
        _BLESSED_STAGES['templeroad'],
    ) + pillar_stages(FIGHT_PILLARS) + (
        # the Temple's door into the Tower of Dawn (271126), the Tower of Dawn's door out below the gate (270858)
        _FENCE_STAGES['towerroad'],
        # rung 76's way through the gate: the south switch (leg 1), the passage (leg 2), the inner switch (leg 3), out
        # north of it (leg 4)
        _FENCE_STAGES['gatepass'],
        # rung 76's road points up the mountain to the Ghostgate Shrine
        _FENCE_STAGES['shrineroad'],
        # rung 77's twelve legs of points to Citadel Vemynal's front (its slides named in the macro)
        {'id': 'citadelroad', 'kind': 'road', 'legs': VEMYNAL_ROAD_LEGS - 1, 'walk_from': 1},
        # rung 78's first five legs: up the crater's north-west flank and east along its north rim (its one slide)
        {'id': 'rimroad', 'kind': 'road', 'legs': 5, 'walk_from': 1},
        # south into the crater and down the path grid of cell 2,8 to the crank (leg 5: the steep band alone)
        {'id': 'craterroad', 'kind': 'road', 'legs': CRATER_ROAD_LEGS, 'walk_from': 1},
        # the crank used (leg 1: its script turns the gates open), the run to them (leg 2), the citadel's door behind
        # them into the Outer Facility (leg 3)
        {'id': 'citadelgate', 'kind': 'road', 'legs': 3, 'walk_from': 1, 'levers': {1: CRANK_DAGOTH}},
        # kept as the named save file facility, which rung 81's session loads by its name
        {'id': 'facilitykept', 'kind': 'kept', 'load': FACILITY_LOAD,
         'lines': ((r'^dbg savegame: saved file saves/files/facility\.aws;', 'the named save file written (the waypoint '
                                                                             'save facility)'),
                   (r'^dbg loadgame: loading file saves/files/facility\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(C0_Act_C\): stage 15 now', 'C0_Act_C read back at 15'),
                   (r'(?i)^getspelleffects vivec\'s fury -> 1$', 'Vivec\'s Fury read active after the load'),
                   (r'(?i)^getspelleffects spirit of nerevar -> 1$', 'Spirit of Nerevar read active after the load'),
                   (r'(?i)^getspelleffects rilm\'s grace -> 1$', 'Rilm\'s Grace read active after the load'),
                   (r'(?i)^getspelleffects roris\' bloom -> 1$', 'Roris\' Bloom read active after the load'))},
        _HASPHAT[-1]),
}

# Rung 81 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, Morrowind.esm, The Citadels of the Sixth House: Dagoth Ur's first body):
# from the named save facility just inside the Outer Facility, Wraithguard put on first and Sunder taken in hand after
# it with the inventory window's own keys (Sunder's script ouch_sunder takes 50 to 125 health a second from a player who
# holds it while the global wraithguardEquipped, which Wraithguard's own script wraithguardScript sets while it is worn,
# is 0: so the global is read at 1 before Sunder is taken up). Then down through the citadel on foot by its three doors
# (door_dwrv_load00 211139 to the Inner Facility, door_dwrv_load00 211213 to the Lower Facility, door_cavern_doors10
# 257763 into the Facility Cavern, none locked), each room's Sixth House creatures, who attack on sight (Fight 90 and
# 100: Dagoth Vaner and Dagoth Ienas in the Outer Facility, Dagoth Drals, Dagoth Rather and a Greater Bonewalker in the
# Inner, Dagoth Muthes, a Bonelord and the ash vampire Dagoth Gilvoth in the Lower), fought back where they come. In the
# Facility Cavern Dagoth Ur's first body (dagoth_ur_1, reference 258093, a creature of level 35 with 300 health and
# Fight 40) is spoken with to the end of his questions, where the last answer ("End the dialog and prepare to attack.")
# sets his Fight to 90 and C3_DestroyDagoth to 5; the Scroll of Warrior's Blessing is read and both sujamma drunk, and
# he is fought to his death with the player's own keys: the fight in slices of the engine's least limit (5 s), so the
# health is read between them and the Scroll of Purity of Body is read once it is under 25, the healing potions drunk
# by the reflex the rung sets at its start (dbg autoheal 50 any, which a save does not keep). His death writes no
# journal (C3_DestroyDagoth 10 is written by no script or result of the three masters); his script DagothUrCreature1
# disables his body half a second after it and turns the two stone doors toward Akulakhan's Chamber (270745, 270746)
# 45 degrees over 4.5 s, so the body read disabled is the death's own evidence. Kept over the named save
# dagoth_ur_defeated in the Facility Cavern, where rung 82 goes on through the doors to the Heart.
FACILITY_DOORS = (211139, 211213, 257763)
DAGOTH_UR_FIRST = 258093
_UR_TALK_MASTER = (
    'DIAL "parting words" and "final questions", speaker dagoth_ur_1 (reference 258093, Dagoth Ur, Facility Cavern; a '
    'creature, level 35, health 300, Fight 40): his greeting with Wraithguard, Sunder and Keening carried INFO '
    '22112111712176419568 (TalkedToPc 0); "parting words" with the three INFO 872112015739415948 (Choice "Continue" 1), '
    'Choice 1: INFO 2038308431655529886 ("Continue" 2), Choice 2: INFO 1242484951770522450; "final questions", no '
    'Choice: INFO 22753549287659774 (his first question, Choices 4 to 7: the page\'s row 1, 4), Choice 4: INFO '
    '309361049185221584 ("Continue" 2), Choice 2: INFO 52072529196855721 (his second question, Choices 8 to 11: row 1, '
    '8), Choice 8: INFO 161812158673301622 ("Continue" 3), Choice 3: INFO 1908263561298011864 (his last question, Choices '
    '12 to 15: row 1, 12), Choice 12: INFO 3183226707231774121 ("Ask questions." 16, "End the dialog and prepare to '
    'attack." 17: row 2), Choice 17: INFO 2571748642982115907 (setfight 90, Journal C3_DestroyDagoth 5)')
QUESTS['quests/main/from_facility_to_dagoth_ur'] = {
    'title': 'the main quest from the named save facility: Wraithguard put on and Sunder taken up, down through Dagoth '
             'Ur\'s Outer, Inner and Lower Facility to the Facility Cavern, Dagoth Ur spoken with to the end of his '
             'questions and fought to the death of his first body',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map %s$' % MAPS['facility outer'], 'the save\'s place, just inside the Outer Facility'),
                   (r'^assert journal B8_MeetVivec = 55$', 'Lord Vivec\'s plan of rung 72, B8_MeetVivec at 55'),
                   (r'^assert journal TT_Ghostgate = 100$', 'the Ghostgate Shrine\'s blessing of rung 76, TT_Ghostgate '
                                                            'at 100'),
                   (r'^assert journal C0_Act_C = 15$', 'Sunder\'s entry of rung 77, C0_Act_C at 15'),
                   (r'^assert journal C3_DestroyDagoth = 0$', 'Dagoth Ur not met yet, C3_DestroyDagoth at 0'),
                   (r'^assert item keening = 1$', 'Keening carried'),
                   (r'^assert item sunder = 1$', 'Sunder carried'),
                   (r'^assert item wraithguard = 1$', 'Wraithguard carried'),
                   (r'^assert item sc_warriorsblessing >= 1$', 'the Scroll of Warrior\'s Blessing carried'),
                   (r'^assert item sc_purityofbody >= 1$', 'the Scroll of Purity of Body carried'),
                   (r'^assert item potion_local_liquor_01 >= 2$', 'the two sujamma carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console'),
                   (r'^player->getitemcount p_restore_health_s$', 'the Standard Restore Health potions counted'),
                   (r'^dbg inventory kinds$', 'the load read before the Facility'),
                   (r'^player->getstrength$', 'the Strength read before the Facility'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read'),
                   (r'^waitfor line "dbg autoheal: on: " timeout [0-9.]+$', 'the healing reflex set (a save does not '
                                                                             'keep it)')),
         'master': 'the named save file facility of quests/main/from_keening_sold_to_facility: C0_Act_C 15, Keening, '
                   'Sunder, Wraithguard, the four fight blessings and the last fights\' kit, just inside Dagoth Ur\'s '
                   'Outer Facility'},
        {'id': 'arm', 'kind': 'use', 'uses': (('equip', 'wraithguard', 1), ('equip', 'sunder', 1)),
         'master': 'ARMO wraithguard (Wraithguard, a right gauntlet, script wraithguardScript: wraithguardEquipped 1 while '
                   'it is worn, else 0) and WEAP sunder (Sunder, a Blunt Weapon, script ouch_sunder: while it is '
                   'equipped and wraithguardEquipped is 0, ModCurrentHealth -50 to -125 each second and the box "Sunder '
                   'has dealt you a mortal wound."): Wraithguard first, its global read at 1, then Sunder'},
        # the Outer Facility's door down to the Inner (211139), the Inner's to the Lower (211213), the Lower's into the
        # Facility Cavern (257763), the rooms' creatures fought back on the way
        {'id': 'facilityroad', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'dagothur', 'kind': 'talk', 'speaker': 'dagoth_ur_1', 'map': MAPS['facility cavern'], 'approach': True,
         'steps': (('topic:parting_words', 'parting words'), ('choice:1', 'parting words'),
                   ('choice:1', 'parting words'), ('topic:final_questions', 'final questions'),
                   ('choice:1', 'final questions'), ('choice:1', 'final questions'), ('choice:1', 'final questions'),
                   ('choice:1', 'final questions'), ('choice:1', 'final questions'), ('choice:2', 'final questions')),
         'effects': (),
         'journal': ('C3_DestroyDagoth', 5),
         'master': _UR_TALK_MASTER},
        {'id': 'blessing', 'kind': 'cast', 'item': 'sc_warriorsblessing', 'name': 'Scroll of Warrior\'s Blessing',
         'map': MAPS['facility cavern'], 'rearm': 'sunder', 'active': BLESSING_ACTIVE,
         'master': 'BOOK sc_warriorsblessing (Scroll of Warrior\'s Blessing, value 152, cast once: Restore Health and '
                   'Restore Fatigue 20 to 80 for 2 s, Fortify Attack 10 to 30 for 60 s, on self), Faras Thirano\'s of '
                   'rung 79'},
        {'id': 'sujamma', 'kind': 'use', 'uses': (('use', 'potion_local_liquor_01', 2),),
         'master': 'ALCH potion_local_liquor_01 (Sujamma, value 30, Fortify Strength 50 for 60 s), Galore Salvi\'s two of '
                   'rung 79'},
        {'id': 'firstbody', 'kind': 'slay', 'foe': (DAGOTH_UR_FIRST, 'dagoth_ur_1'), 'map': MAPS['facility cavern'],
         'effects': ((r'^Event: Death \(id: dagoth_ur_1, reference %d\)' % DAGOTH_UR_FIRST, 'Dagoth Ur\'s death'),),
         'lines': ((r'(?i)^getdisabled -> 1$', 'his body disabled by his death script (GetDisabled 1)'),),
         'master': 'CREA dagoth_ur_1 (Dagoth Ur, reference %d in Dagoth Ur, Facility Cavern at 3865.8 3951.7 14167.6), '
                   'level 35, health 300 (the ash vampires\' deaths take none of it while he is not loaded, '
                   'DAGOTH-UR-HEALTH-RULE-TEST-75), Fight 40 until his talk sets 90; script DagothUrCreature1, '
                   'OnDeath: "dagoth ur death sparkles" (262018) enabled, the stone doors "akula door a" and "akula '
                   'door b" (270745, 270746) turned 45 degrees over 4.5 s, his body disabled after 0.5 s; no journal; '
                   'his second body dagoth_ur_2 (262014) waits in Akulakhan\'s Chamber' % DAGOTH_UR_FIRST},
        # kept as the named save file dagoth_ur_defeated, which rung 82's session loads by its name
        {'id': 'urkept', 'kind': 'kept', 'load': FACILITY_LOAD,
         'lines': ((r'^dbg savegame: saved file saves/files/dagoth_ur_defeated\.aws;', 'the named save file written (the '
                                                                                      'waypoint save '
                                                                                      'dagoth_ur_defeated)'),
                   (r'^dbg loadgame: loading file saves/files/dagoth_ur_defeated\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(C3_DestroyDagoth\): stage 5 now', 'C3_DestroyDagoth read back at 5'),
                   (r'(?i)^getdisabled -> 1$', 'his body read disabled after the load'))},
        _HASPHAT[-1]),
}

# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 82 (Morrowind.esm, The Citadels of the Sixth House: the Heart of Lorkhan): from
# the named save dagoth_ur_defeated in the Facility Cavern, through the door behind the stone doors (door_dwrv_double00
# 258101) into Akulakhan's Chamber and over its path grid down to the Heart (heart_akulakhan 197602), Dagoth Ur's second
# body (dagoth_ur_2 262014) never fought: his script DagothUrCreature2 puts his health back to 1000 each frame while the
# global HeartDestroyed is 0. The Heart's script LorkhanHeart counts no blow until one of Sunder's (its local 0,
# sunderHit), then each of Keening's; past the fourth it plays its death and sets HeartDestroyed to 1. The walk back off
# the bridge to the ledge within 1200 of the detector there (dagoth destroy detector 262017, script DagothDoorDetector)
# starts EndGame: C3_DestroyDagoth 20, DestroyBlight -1, the health of Dagoth Ur's second body set to 0. Kept over the
# named save heart_struck in the chamber, where rung 83 goes on out of it to Azura.
CHAMBER_DOOR = 258101
HEART = 197602
DAGOTH_UR_SECOND = 262014
HEART_DETECTOR = 262017
QUESTS['quests/main/from_dagoth_ur_to_heart'] = {
    'title': 'the main quest from the named save dagoth_ur_defeated: into Akulakhan\'s Chamber and down to the Heart of '
             'Lorkhan past Dagoth Ur\'s second body, the Heart struck with Sunder and then with Keening until it '
             'falls, and the end begun off the bridge (C3_DestroyDagoth 20)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map %s$' % MAPS['facility cavern'], 'the save\'s place, the Facility Cavern'),
                   (r'^assert journal B8_MeetVivec = 55$', 'Lord Vivec\'s plan of rung 72, B8_MeetVivec at 55'),
                   (r'^assert journal TT_Ghostgate = 100$', 'the Ghostgate Shrine\'s blessing of rung 76, TT_Ghostgate '
                                                            'at 100'),
                   (r'^assert journal C0_Act_C = 15$', 'Sunder\'s entry of rung 77, C0_Act_C at 15'),
                   (r'^assert journal C3_DestroyDagoth = 5$', 'Dagoth Ur\'s talk of rung 81, C3_DestroyDagoth at 5'),
                   (r'^assert item keening = 1$', 'Keening carried'),
                   (r'^assert item sunder = 1$', 'Sunder carried'),
                   (r'^assert item wraithguard = 1$', 'Wraithguard carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^waitfor dead "dagoth_ur_1" timeout [0-9.]+$', 'Dagoth Ur\'s first body read dead from the save'),
                   (r'^aw_mwscript_status call getglobal wraithguardEquipped$', 'Wraithguard\'s global read (Sunder '
                                                                              'and Keening hurt without it)'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console'),
                   (r'^player->getitemcount p_restore_health_q$', 'the Quality Restore Health potions counted'),
                   (r'^dbg inventory kinds$', 'the load read before the chamber'),
                   (r'^player->getstrength$', 'the Strength read before the chamber'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read'),
                   (r'^waitfor line "dbg autoheal: on: " timeout [0-9.]+$', 'the healing reflex set (a save does not '
                                                                             'keep it)')),
         'master': 'the named save file dagoth_ur_defeated of quests/main/from_facility_to_dagoth_ur: C3_DestroyDagoth '
                   '5, Dagoth Ur\'s first body dead, Keening, Sunder in hand and Wraithguard worn, in the Facility '
                   'Cavern'},
        # the Facility Cavern's door into the chamber (258101), then the chamber's path grid to the Heart, a Dreamer
        # Worker in the way fought, Dagoth Ur never
        {'id': 'chamberroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'heart', 'kind': 'heart', 'heart': (HEART, 'heart_akulakhan'), 'map': MAPS['akulakhan chamber'],
         'first': 'sunder', 'then': 'keening', 'global': 'HeartDestroyed',
         'master': 'CREA heart_akulakhan (reference %d in Akulakhan\'s Chamber at -11.6 3870.4 -269.7, level 1, Fight 0), '
                   'script LorkhanHeart: SetHealth 5000 each frame; within 500 of the player, dagoth_ur_2 put at -40 '
                   '2590 -180 and his fight started; sunderHit (local 0) = HitOnMe Sunder until it is 1; after it, each '
                   'frame of HitOnMe Keening counts a hit (the first: dagoth_ur_2 SetFight 100, StartCombat), and past '
                   'the fourth PlayGroup Death1 and the global HeartDestroyed set to 1' % HEART},
        {'id': 'endgame', 'kind': 'endgame', 'map': MAPS['akulakhan chamber'], 'detector': HEART_DETECTOR,
         'global': ('DestroyBlight', -1), 'dead': ('dagoth_ur_2', DAGOTH_UR_SECOND),
         'journal': ('C3_DestroyDagoth', 20),
         'master': 'ACTI "dagoth destroy detector" (reference %d at -225.0 246.0 -10.9 in Akulakhan\'s Chamber), script '
                   'DagothDoorDetector: HeartDestroyed 1, GetDistance Player < 1200 and DestroyBlight 0 start the '
                   'global script EndGame: Journal C3_DestroyDagoth 20, in_akulakhan00 and in_dagoth_bridge00 '
                   'PlayGroup Death1, "blight cloud" disabled, the weather changed, SetHealth 0 on Dagoth_Ur_2 '
                   '(reference %d) and the ash vampires, EnableTeleporting, DestroyBlight -1, ModReputation 10'
                   % (HEART_DETECTOR, DAGOTH_UR_SECOND)},
        # kept as the named save file heart_struck, which rung 83's session loads by its name
        {'id': 'heartkept', 'kind': 'kept', 'load': FACILITY_LOAD,
         'lines': ((r'^dbg savegame: saved file saves/files/heart_struck\.aws;', 'the named save file written (the '
                                                                                'waypoint save heart_struck)'),
                   (r'^dbg loadgame: loading file saves/files/heart_struck\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(C3_DestroyDagoth\): stage 20 now', 'C3_DestroyDagoth read back at 20'),
                   (r'^dbg mwscript call getglobal: HeartDestroyed = 1 \(data start ', 'HeartDestroyed read back at 1'),
                   (r'^dbg mwscript call getglobal: DestroyBlight = -1 \(data start ', 'DestroyBlight read back at -1 '
                                                                                     '(EndGame run)'))},
        _HASPHAT[-1]),
}

# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 83 (Morrowind.esm and Tribunal.esm, the end of the main quest): from the named
# save heart_struck on the ledge off the bridge in Akulakhan's Chamber, back up the chamber's path grid to the door the
# player came in by (door_dwrv_double00 197772) into the Facility Cavern, and on to Azura's spirit (azura spirit
# 425529, script AzuraEnd; Tribunal.esm's copy adds A1_SleepersAwake 50): enabled once C3_DestroyDagoth is 20, within
# 250 of the player it takes his controls, plays the ending film, enables the Ring of Azura (ring of azura 481184, its
# own script ringAzuraScript), writes C3_DestroyDagoth 50 and A1_SleepersAwake 50 and gives the controls back. The
# ring is read where it was placed, by its reference and its place, never from the inventory. Kept over the named save
# mainquest_end with the ring in the world (the save loaded and every state read again), then the ring taken with the
# use key and kept again over azura_ring.
CHAMBER_DOOR_OUT = 197772
AZURA_SPIRIT = 425529
AZURA_RING = 481184
QUESTS['quests/main/from_heart_to_the_end'] = {
    'title': 'the main quest from the named save heart_struck: out of Akulakhan\'s Chamber to Azura\'s spirit in the '
             'Facility Cavern, whose script plays the ending film, places the Ring of Azura and ends the main quest '
             '(C3_DestroyDagoth 50, with Tribunal A1_SleepersAwake 50); kept as mainquest_end with the ring in the '
             'world, then the ring taken and kept as azura_ring',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': ((r'^assert map %s$' % MAPS['akulakhan chamber'], 'the save\'s place, Akulakhan\'s Chamber'),
                   (r'^assert journal B8_MeetVivec = 55$', 'Lord Vivec\'s plan of rung 72, B8_MeetVivec at 55'),
                   (r'^assert journal TT_Ghostgate = 100$', 'the Ghostgate Shrine\'s blessing of rung 76, TT_Ghostgate '
                                                            'at 100'),
                   (r'^assert journal C0_Act_C = 15$', 'Sunder\'s entry of rung 77, C0_Act_C at 15'),
                   (r'^assert journal C3_DestroyDagoth = 20$', 'EndGame of rung 82, C3_DestroyDagoth at 20'),
                   (r'^assert item keening = 1$', 'Keening carried'),
                   (r'^assert item sunder = 1$', 'Sunder carried'),
                   (r'^assert item wraithguard = 1$', 'Wraithguard carried'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^waitfor line "HeartDestroyed = 1 \(data start " timeout [0-9.]+$', 'the Heart read fallen from '
                                                                                         'the save, HeartDestroyed 1'),
                   (r'^waitfor line "DestroyBlight = -1 \(data start " timeout [0-9.]+$', 'EndGame read run from the '
                                                                                         'save, DestroyBlight -1'),
                   (r'^waitfor dead "dagoth_ur_2" timeout [0-9.]+$', 'Dagoth Ur\'s second body read dead from the '
                                                                     'save'),
                   (r'^aw_mwscript_status call getglobal wraithguardEquipped$', 'Wraithguard\'s global read'),
                   (r'^player->getitemcount gold_001$', 'the purse read from the console'),
                   (r'^dbg inventory kinds$', 'the load read before the way out'),
                   (r'^player->getstrength$', 'the Strength read before the way out'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read'),
                   (r'^waitfor line "dbg autoheal: on: " timeout [0-9.]+$', 'the healing reflex set (a save does not '
                                                                             'keep it)')),
         'master': 'the named save file heart_struck of quests/main/from_dagoth_ur_to_heart: C3_DestroyDagoth 20, the '
                   'Heart fallen (HeartDestroyed 1), EndGame run (DestroyBlight -1), Dagoth Ur\'s second body dead, '
                   'Keening in hand and Wraithguard worn, on the ledge off the bridge in Akulakhan\'s Chamber'},
        # back up the chamber's path grid to the door the player came in by, a Dreamer Worker in the way fought
        {'id': 'outroad', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'azura', 'kind': 'azura', 'map': MAPS['facility cavern'],
         'spirit': (AZURA_SPIRIT, 'azura spirit', (4037.4, 5301.5, 14208.0)),
         'ring': (AZURA_RING, 'ring of azura', (4039.3, 5281.6, 14279.2)),
         'near': 250, 'within': 16,
         'journal': ('C3_DestroyDagoth', 50),
         'effects': ((r'^Event: Journal updated \(id: A1_SleepersAwake, index 50\)', 'A1_SleepersAwake 50, set by the '
                                                                                   'same script (Tribunal\'s copy)'),),
         'master': 'ACTI "azura spirit" (reference %d in the Facility Cavern at 4037.4 5301.5 14208.0), script '
                   'AzuraEnd, Tribunal.esm\'s copy over Morrowind.esm\'s: disabled while C3_DestroyDagoth is under 20, '
                   'enabled at 20; within 800 of the player PlayGroup Idle2; within 250 DisablePlayerControls and 3 s '
                   'later PlayBink "mw_end.bik" (skippable); then "ring of azura"->Enable (CLOT, reference %d at '
                   '4039.3 5281.6 14279.2, its own script ringAzuraScript), Journal C3_DestroyDagoth 50, Journal '
                   'A1_SleepersAwake 50 and EnablePlayerControls' % (AZURA_SPIRIT, AZURA_RING)},
        # kept as the named save file mainquest_end with the ring still in the world, loaded back, every state read
        {'id': 'endkept', 'kind': 'kept', 'load': FACILITY_LOAD,
         'lines': ((r'^dbg savegame: saved file saves/files/mainquest_end\.aws;', 'the named save file written (the '
                                                                                 'waypoint save mainquest_end)'),
                   (r'^dbg loadgame: loading file saves/files/mainquest_end\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(C3_DestroyDagoth\): stage 50 now', 'C3_DestroyDagoth read back at 50'),
                   (r'(?i)\(A1_SleepersAwake\): stage 50 now', 'A1_SleepersAwake read back at 50'),
                   (r'^dbg mwscript call getglobal: HeartDestroyed = 1 \(data start ', 'HeartDestroyed read back at 1'),
                   (r'^getdisabled -> 0$', 'the Ring of Azura read enabled where it was placed, after the load'),
                   (r'^dbg mwscript call getplayercontrolsdisabled: done, reads 0 \(on\); ', 'the player\'s controls '
                                                                                            'read on after the load')),
         # a step that fails as a known open fault describes it: the verdict names the fault beside the failure
         'known': ((r'^waitfor line "getdisabled -> 0"', 'the Ring of Azura read disabled after the load: as '
                                                         'MWSCRIPT-CELLCHANGED-ON-LOAD-75 (open) describes, its script '
                                                         'ringAzuraScript reads CellChanged as 1 on its first run after '
                                                         'a load and disables it, where the original raises '
                                                         'CellChanged on no load'),)},
        {'id': 'ring', 'kind': 'take', 'item': 'ring of azura', 'map': MAPS['facility cavern'],
         'outcome': ('item taken', 'failed: nothing happened'),
         'effects': ((r'(?i)^Event: Item added \(id: ring of azura, count 1\b', 'the Ring of Azura carried'),),
         'journal': None,
         'master': 'CLOT "ring of azura" "Ring of Azura" (reference %d in the Facility Cavern at 4039.3 5281.6 '
                   '14279.2), script ringAzuraScript: until it is used it turns (Rotate Z 30) and disables itself on '
                   'CellChanged; used, it casts "hand of azura" on the player, sets doOnce and Activates, which takes '
                   'it; its take can come after the use\'s watch, whose done line then says nothing happened'
                   % AZURA_RING},
        # kept as the named save file azura_ring with the ring carried, loaded back, every state read
        {'id': 'ringkept', 'kind': 'kept', 'load': FACILITY_LOAD,
         'lines': ((r'^dbg savegame: saved file saves/files/azura_ring\.aws;', 'the named save file written (the '
                                                                              'waypoint save azura_ring)'),
                   (r'^dbg loadgame: loading file saves/files/azura_ring\.aws;', 'the named save file loaded'),
                   (r'^Game restored: ', 'the save restored'),
                   (r'(?i)\(C3_DestroyDagoth\): stage 50 now', 'C3_DestroyDagoth read back at 50'),
                   (r'(?i)\(A1_SleepersAwake\): stage 50 now', 'A1_SleepersAwake read back at 50'),
                   (r'(?i)^getitemcount ring of azura -> 1$', 'the Ring of Azura read carried after the load'),
                   (r'^dbg mwscript call getplayercontrolsdisabled: done, reads 0 \(on\); ', 'the player\'s controls '
                                                                                            'read on after the load'))},
        _HASPHAT[-1]),
}

# THE TRIBUNAL MAIN QUEST (STORYLINE-SMOKE-STACK-73, feature row quest-tribunal-main): its rungs under
# tests/macros/quests/tribunal/, each from the save the rung before keeps, the first from a save of the base game's
# ladder. Rung 0, the Dark Brotherhood's first attack (TR_DBAttack, Tribunal.esm): from the save blades_apprentice
# (quests/main/from_sharn_notes_to_blades_apprentice: Caius's house, level 1, TR_DBAttack 0, no rest taken in the
# ladder before it), Caius's bed rested in until dbattackScript's roll places its assassin (below level 4 a chance of
# 20 a sleep, less 10 for each earlier attack), the assassin fought and read dead (his OnDeath: TR_DBAttack 10), his
# body searched for his dart (carried, it writes TR_DBAttack 20; thrown in the fight, the index stays 10), his gear
# taken, and the journal kept over the waypoint save db_attacked. A later rung of the base game's ladder rests in the
# same bed (rung 8's level-ups), so the attack can come there too: its save vivec_informants leaves TR_DBAttack open,
# which is why this rung starts before it.
TR_ASSASSIN = 'db_assassin1b'
TR_DART = 'ebony dart_db_unique'
# a step that moves the player or uses something: never in a stage whose move is a script's (Verdict.stage_moved)
MOVER = re.compile(r'^(dbg (goto|interact|tp|recall|coc|travel ride|jump)\b|coc |\+(forward|back|moveleft|moveright|'
                   r'jump|activate)\b)', re.I)
QUESTS['quests/tribunal/from_blades_apprentice_to_db_attacked'] = {
    'title': 'Tribunal\'s main quest from the waypoint save blades_apprentice: Caius\'s bed rested in until the Dark '
             'Brotherhood\'s assassin comes, the assassin fought (TR_DBAttack 10), his body searched for his dart '
             '(TR_DBAttack 20 when it is there) and his gear taken',
    'stages': (
        QUESTS['quests/main/from_blades_apprentice_to_vivec_informants']['stages'][0],
        {'id': 'ambush', 'kind': 'ambush', 'before': ('TR_DBAttack', 0), 'map': MAPS['caius'], 'most': 30,
         'place': 'Balmora, Caius Cosades\' House: Caius\'s bed, reference 57329 (no owner), outside the Census and '
                  'Excise Office the script spares',
         'script': 'dbattackScript', 'placed': TR_ASSASSIN,
         'master': 'Tribunal.esm dbattackScript, a global script: with TR_dbAttack below 50, outside "Seyda Neen, '
                   'Census and Excise Office", once a sleep (GetPCSleep, sleepOnce): Random 100 at or under 20 less '
                   '10 x the attacks before (level band 1, below level 4): WakeUpPC, MessageBox, PlaceAtPC '
                   '"db_assassin1b" 1 128 1, set DBAttack to 1'},
        {'id': 'assassin', 'kind': 'fight', 'placed': {TR_ASSASSIN: 'the Dark Brotherhood assassin'}, 'by_player': True,
         'journal': ('TR_DBAttack', 10),
         'what': 'the assassin dbattackScript placed beside the sleeper, who attacks at once (db_assassinScript: '
                 'within 256 units SetFight 100 and StartCombat Player)',
         'master': 'NPC_ db_assassin1b (Tribunal.esm): Assassin, a Dark Elf of level 1, faction Dark Brotherhood, '
                   'script db_assassinScript (OnDeath at TR_DBAttack 0: Journal TR_DBAttack 10); he carries '
                   'ebony dart_db_unique, a silver dagger and the Dark Brotherhood armour'},
        {'id': 'dart', 'kind': 'search', 'body': TR_ASSASSIN, 'item': TR_DART,
         'journal': ('TR_DBAttack', 20), 'without': ('TR_DBAttack', 10),
         'master': 'db_assassinScript at TR_DBAttack 10 with "ebony dart_db_unique" carried, and the dart\'s own '
                   'dbdartScript at 10 while carried: Journal TR_DBAttack 20 (the guards\' greeting writes 30 either '
                   'way: INFO 7817111001232614388 with the dart, 16043312532573123088 without it)'},
        {'id': 'attackkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save db_attacked)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(TR_DBAttack\): stage (10|20) now, active;', 'TR_DBAttack read back active at 10 or 20'))},
        _HASPHAT[-1]),
}

# Rung 1 of the Tribunal ladder (Tribunal.esm, TR_DBAttack 30): from the waypoint save db_attacked, out of Caius's
# house and across Balmora into The Razor Hole, whose guard's first greeting after the attack (any guard's: DIAL
# Greeting 0, speaker class Guard, Global dbattack 1) names the Dark Brotherhood and sends the player to Ebonheart; kept
# over the waypoint save db_guard_word. Both legs walked over the path grids (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75).
QUESTS['quests/tribunal/from_db_attacked_to_guard_word'] = {
    'title': 'Tribunal\'s main quest from the waypoint save db_attacked: across Balmora to The Razor Hole, whose guard '
             'greets the player with the news of the attackers (TR_DBAttack 30)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['caius']), 'the save\'s place, Caius\'s house'),
                   (r'^assert journal TR_DBAttack >= 10$', 'the journal TR_DBAttack at 10 or more'),
                   (r'^assert journal A1_4_MuzgobInformant = 55$', 'the journal A1_4_MuzgobInformant at 55'),
                   (r'^waitfor line "Level 1, level progress " timeout [0-9.]+$', 'the character at level 1')),
         'master': 'the waypoint save db_attacked of quests/tribunal/from_blades_apprentice_to_db_attacked: the '
                   'assassin dead, TR_DBAttack 10 or 20, A1_4_MuzgobInformant 55, level 1'},
        {'id': 'guardroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'guard', 'kind': 'talk', 'speaker': 'hlaalu guard', 'map': 'bmrazorhole', 'approach': True,
         'greeting': True, 'steps': (), 'effects': (),
         'journal': ('TR_DBAttack', 30),
         'master': 'DIAL "Greeting 0" (Tribunal.esm), speaker class Guard, not apelles matius, Global dbattack 1, '
                   'TR_DBAttack below 30: INFO 7817111001232614388 (the dart carried) or 16043312532573123088 (without '
                   'it), Journal TR_DBAttack 30; the guard: NPC hlaalu guard (Morrowind.esm reference 440509, Balmora, '
                   'The Razor Hole, class Guard, no wander)'},
        {'id': 'guardkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save db_guard_word)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(TR_DBAttack\): stage 30 now, active;', 'TR_DBAttack read back active at 30'))},
        _HASPHAT[-1]),
}

# Rung 2 of the Tribunal ladder (Tribunal.esm, TR_DBAttack 50, 60 and 100): from the waypoint save db_guard_word, out of
# The Razor Hole and across Balmora to Selvil Sareloth, his silt strider to Vivec, the walk from Vivec's strider port
# down the shore to the Foreign Quarter's docks and Ano Andaram's boat to Ebonheart, the walk up to Apelles Matius (both
# walks planned offline by tools/walk_route.py on a build's CHIM world: road points, no teleport; no way over land from
# Vivec to Ebonheart within its lattice), Apelles Matius on the Dark Brotherhood, the mainland and Asciene Rane (50),
# the Grand Council Chambers by their door over the town's path grid, Asciene Rane's transport to Mournhold (60: her
# answer starts MHTransportScript, whose PositionCell moves the player to the Royal Palace's Reception Area), a Royal
# Guard there persuaded to 40 and asked about the Dark Brotherhood (100, the quest finished); kept over the waypoint
# save mournhold_arrived.
TR_RECEPTION = 'rid3587e40b7'      # "Mournhold, Royal Palace: Reception Area" (room_map)
TR_CHAMBERS = 'ri39916f0eea'       # "Ebonheart, Grand Council Chambers" (room_map)
QUESTS['quests/tribunal/from_db_guard_word_to_mournhold'] = {
    'title': 'Tribunal\'s main quest from the waypoint save db_guard_word: the strider to Vivec, the boat to Ebonheart, '
             'Apelles Matius and Asciene Rane (TR_DBAttack 50 and 60), her transport to Mournhold, a Royal Guard on '
             'the Dark Brotherhood (TR_DBAttack 100)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map bmrazorhole$', 'the save\'s place, The Razor Hole'),
                   (r'^assert journal TR_DBAttack = 30$', 'the journal TR_DBAttack at 30'),
                   (r'^waitfor line "Level 1, level progress " timeout [0-9.]+$', 'the character at level 1')),
         'master': 'the waypoint save db_guard_word of quests/tribunal/from_db_attacked_to_guard_word: TR_DBAttack 30, '
                   'level 1'},
        {'id': 'portroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'strider', 'kind': 'travel', 'speaker': 'selvil sareloth', 'from_map': 'balmora', 'row': 'Vivec',
         'map': 'vivec_city', 'hours': 4, 'gold': True,
         'master': 'NPC selvil sareloth (reference 270749, cell -3,-3), class Caravaner, travel record DODT 32206.9 '
                   '-72222.4 1004.6: Vivec, cell 3,-9, held by the Vivec town map; 18 gold before the barter, 4 hours'},
        {'id': 'dockroad', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'boat', 'kind': 'travel', 'speaker': 'ano andaram', 'from_map': 'vivec_city', 'row': 'Ebonheart',
         'map': 'vivec_city', 'hours': 1, 'gold': True,
         'master': 'NPC ano andaram (reference 470781, cell 4,-10, the Foreign Quarter\'s docks), class Shipmaster, '
                   'travel record DODT 20377.7 -102406.2 187.5: Ebonheart, cell 2,-13, held by the Vivec town map; 7 '
                   'gold before the barter, 1 hour (the build\'s travel table)'},
        {'id': 'ebonroad', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'apelles', 'kind': 'talk', 'speaker': 'apelles matius', 'map': 'vivec_city', 'approach': True,
         'steps': (('link:dark_brotherhood', 'dark brotherhood'), ('link:the_mainland', 'the mainland'),
                   ('link:asciene_rane', 'asciene rane')),
         'effects': (), 'journal': ('TR_DBAttack', 50),
         'master': 'NPC apelles matius (Tribunal.esm reference 7294, Ebonheart, cell 1,-13): Greeting 1 at TR_DBAttack '
                   '10 to 39 (INFO 412032117100752489) names the Dark Brotherhood; "Dark Brotherhood" (INFO '
                   '14927322571589216857) names the mainland; "the mainland" (INFO 2738313961397317087) names Asciene '
                   'Rane; "Asciene Rane" (INFO 1392327964637821771): Journal TR_DBAttack 50'},
        {'id': 'chambers', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'asciene', 'kind': 'talk', 'speaker': 'asciene rane', 'map': TR_CHAMBERS, 'approach': True,
         'steps': (('topic:transport_to_mournhold', 'transport to mournhold'),
                   ('choice:1', 'transport to mournhold')),
         'effects': (), 'journal': ('TR_DBAttack', 60),
         'master': 'NPC asciene rane (Tribunal.esm reference 7404, Ebonheart, Grand Council Chambers): "transport to '
                   'Mournhold" (INFO 2399717232665011086: Choice 1 or 2); Choice 1 (INFO 25282287292091227193): '
                   'Journal TR_DBAttack 60, StartScript MHTransportScript, Goodbye'},
        {'id': 'transport', 'kind': 'moved', 'after': ('TR_DBAttack', 60), 'map': TR_RECEPTION,
         'script': 'MHTransportScript',
         'master': 'Tribunal.esm SCPT MHTransportScript: while no menu is open, PlaySound "conjuration hit", '
                   'Player->PositionCell 2.730 959.274 -105.817 180 "Mournhold, Royal Palace: Reception Area", '
                   'StopScript'},
        {'id': 'royalguard', 'kind': 'talk', 'speaker': 'guard_helseth', 'map': TR_RECEPTION, 'approach': True,
         'steps': (('persuade:bribe10', (40, 10)), ('topic:dark_brotherhood', 'dark brotherhood')),
         'effects': (), 'paid': 'bribes', 'journal': ('TR_DBAttack', 100),
         'master': 'DIAL "Dark Brotherhood" (Tribunal.esm), speaker class Guard in a cell of Mournhold, disposition '
                   '40: INFO 1969313694195622814 (Journal TR_DBAttack 100); the guard: NPC guard_helseth (reference '
                   '25593, the Reception Area, faction Royal Guard, disposition 40; toward the character 39 by the '
                   'records, 34 with a weapon drawn, so the weapon put away and one Bribe 10 first)'},
        {'id': 'mhkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save mournhold_arrived)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(TR_DBAttack\): stage 100 now', 'TR_DBAttack read back at 100'))},
        _HASPHAT[-1]),
}

# Rung 3 of the Tribunal ladder (Tribunal.esm, TR_DBHunt 1): from the waypoint save mournhold_arrived, down from the
# Royal Palace's Reception Area by its door to the Basement, the Basement's trapdoor into Old Mournhold's Palace Sewers,
# on through the Bazaar Sewers to the Manor District (four doors, each walked to over its room's path grid: every room's
# grid joins the arrival to the next door), and there the walk to the first of the three hideout markers
# (active_dbhideout, reference 24794) until its script finds the player within 512 units and writes TR_DBHunt 1; kept
# over the waypoint save db_hideout. What comes after it in the master (the hideout's assassins and Dandras Vules, level
# 55, whose script holds him at 50 health or less for his deathbed greeting, TR_DBHunt 100, and the contract on his
# body, 110) is the next rung's.
TR_BASEMENT = 'rifc0774a4d2'       # "Mournhold, Royal Palace: Basement" (room_map)
TR_PALACE_SEWERS = 'ri1b6c02d188'  # "Old Mournhold: Palace Sewers" (room_map)
TR_BAZAAR_SEWERS = 'riee63a7a381'  # "Old Mournhold: Bazaar Sewers" (room_map)
TR_MANOR = 'ri4dd2560bad'          # "Old Mournhold: Manor District" (room_map)
# a step that writes a journal itself (a console Journal or SetJournalIndex, dbg quest with an index): never in a
# stage whose index a script of the game sets (Verdict.stage_near)
WRITES_JOURNAL = re.compile(r'^((\S+->)?(journal|setjournalindex)\s|dbg quests? \S+ -?\d+\b)', re.I)
QUESTS['quests/tribunal/from_mournhold_arrived_to_db_hideout'] = {
    'title': 'Tribunal\'s main quest from the waypoint save mournhold_arrived: down from the Royal Palace through Old '
             'Mournhold\'s sewers to the Manor District, where the Dark Brotherhood\'s hideout is found (TR_DBHunt 1)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(TR_RECEPTION), 'the save\'s place, the Royal Palace\'s Reception '
                                                                  'Area'),
                   (r'^assert journal TR_DBAttack = 100$', 'the journal TR_DBAttack at 100'),
                   (r'^assert journal TR_DBHunt = 0$', 'the hunt not begun'),
                   (r'^waitfor line "Level 1, level progress " timeout [0-9.]+$', 'the character at level 1')),
         'master': 'the waypoint save mournhold_arrived of quests/tribunal/from_db_guard_word_to_mournhold: TR_DBAttack '
                   '100, level 1'},
        {'id': 'sewerroad', 'kind': 'road', 'legs': 4, 'walk_from': 1},
        {'id': 'hideout', 'kind': 'near', 'object': 'active_dbhideout', 'ref': 24794, 'reach': 512,
         'script': 'dbHideoutScript', 'map': TR_MANOR, 'journal': ('TR_DBHunt', 1),
         'master': 'ACTI active_dbhideout (Tribunal.esm references 24793, 24794 and 24795, Old Mournhold: Manor '
                   'District), script dbHideoutScript: once, with TR_DBHunt below 1 and TR_DBAttack at 100 or more, '
                   'GetDistance Player at most 512: Journal TR_DBHunt 1'},
        {'id': 'dbhkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save db_hideout)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(TR_DBHunt\): stage 1 now', 'TR_DBHunt read back at 1'))},
        _HASPHAT[-1]),
}

# Rung 4 of the Tribunal ladder (Tribunal.esm, TR_DBHunt 100 and 110) as a GYM-ASSISTED SIDE RUN (tools/macro_library.py
# ASSISTED_KINDS; the coordinator's decision of 2026-12-23 on the maintainer's rule: the played ladder levels by real
# means only, the gym measures, and a gym-levelled side run reaches the later rungs early to find their faults; it is
# reported apart and never counted as played). From the waypoint save db_hideout: the character levelled in the stats
# gym to the level-30 sheet of a Nord Barbarian (the original's autocalculation), then on foot over the Manor
# District's grid to Moril Manor's North Building (door 10316), over its grid's first part to the hall's hinged door
# (10779), opened with the use key, the straight walk through it to the grid's second part (no grid joins the two),
# and on to Dandras Vules (level 55, health 402, Fight 90), fought until dandrasScript holds him at 50 health or less
# and greets the player: the greeting sets his health to 0 and writes TR_DBHunt 100; his body emptied, the contract
# (bk_dbcontract) among it writing 110 by dbcontractScript; kept over the waypoint save db_contract_gym. The played
# rung 4 starts from the end of the played ladder's levelling block (its own entry).
TR_NORTH = 'rie2b2d725e9'          # "Old Mournhold: Moril Manor, North Building" (room_map)
DANDRAS = 4212354                  # Dandras Vules, Tribunal.esm reference 18050 (the game's: 4194304 plus its own)
GYM_CONTRACT = 'quests/tribunal/gym_from_db_hideout_to_db_contract'
# the gym's sheet (quests/tribunal/seg_gym_levels): the level and the skills it raises, each read at its value by its
# last raise line; why level 30: the rung's report (a duel model on aw_combat_rules.c, not a game run)
TR_GYM_SHEET = {'level': 30, 'skills': (('Axe', 88), ('Block', 78), ('Athletics', 78), ('Unarmored', 44))}
QUESTS[GYM_CONTRACT] = {
    'title': 'Tribunal\'s main quest from the waypoint save db_hideout as a gym-assisted side run: the character levelled '
             'in the stats gym, then into Moril Manor\'s North Building, Dandras Vules fought to his deathbed greeting '
             '(TR_DBHunt 100) and the contract taken from his body (110)',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(TR_MANOR), 'the save\'s place, Old Mournhold\'s Manor District'),
                   (r'^assert journal TR_DBHunt = 1$', 'the journal TR_DBHunt at 1'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^waitfor line "Level 1, level progress " timeout [0-9.]+$', 'the character at level 1')),
         'master': 'the waypoint save db_hideout of quests/tribunal/from_mournhold_arrived_to_db_hideout: TR_DBHunt 1, '
                   'level 1'},
        dict({'id': 'gym', 'kind': 'gym',
              'what': 'the level-30 sheet of a Nord Barbarian by the original\'s autocalculation',
              'needs': 'level 30, the duel model\'s lowest level winning nine fights in ten against Dandras Vules with '
                       'the iron battle axe and no armour worn; the played ladder levels by real means'},
             **TR_GYM_SHEET),
        {'id': 'manorroad', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'dandras', 'kind': 'fight', 'foes': {DANDRAS: 'dandras vules'}, 'journal': ('TR_DBHunt', 100),
         'lines': ((r'^Autodialogue: done: OK', 'his deathbed greeting closed by its Goodbye'),),
         # QUEST-VERDICT-FIGHT-KILLER-UNREAD-76: no player's kill line by design: the player's blows take him to his
         # deathbed (dandrasScript: GetHealth 50 or less), and his deathbed greeting's own result kills him
         # ("dandras vules"->SetHealth 0, INFO 2736297202775214789), so the stage reads that greeting and its TR_DBHunt
         # 100 instead
         'by_design': 'his deathbed greeting\'s result kills him (INFO 2736297202775214789: "dandras vules"->SetHealth '
                      '0), after the player\'s blows bring him to it (dandrasScript, GetHealth 50 or less)',
         'master': 'NPC dandras vules (Tribunal.esm reference 18050, level 55, health 402, Fight 90), script '
                   'dandrasScript: at GetHealth 50 or less (below 1: Resurrect, ModHealth 100) set deathbed to 1, and '
                   'ForceGreeting while it is 1; Greeting 1, Local deathbed 1: INFO 2736297202775214789 ("dandras '
                   'vules"->SetHealth 0, Journal TR_DBHunt 100, set deathbed to -1, Goodbye)'},
        {'id': 'contract', 'kind': 'search', 'body': 'dandras vules', 'item': 'bk_dbcontract',
         'journal': ('TR_DBHunt', 110),
         'master': 'BOOK bk_dbcontract on the body of dandras vules (his NPC_ inventory), script dbcontractScript: '
                   'once it is carried, Journal TR_DBHunt 110'},
        {'id': 'dbckept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save db_contract_gym)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(TR_DBHunt\): stage 110 now', 'TR_DBHunt read back at 110'))},
        _HASPHAT[-1]),
}

# the measuring spars of the levelling target (STORYLINE-SMOKE-STACK-73, v0.0.76, the coordinator's decision: the
# gym is for measuring only): one entry a foe of the duel model's table, each from the save db_hideout with the
# character's own weapon and the Dark Brotherhood armour worn, the sheet of the model's line set in the stats gym, ten
# rounds at the ring (quests/tribunal/seg_spar: the bounty read before and after). A spar is never a fight of the
# ladder (its partner's script is off; a round ends at a third of the health): no verdict, no stage, no row's rung.
# The entry, the record id, the sheet's level, the weapon.
TR_SPARS = (('quests/tribunal/spar_dandras', 'dandras vules', 25, 'iron battle axe'),
            ('quests/tribunal/spar_warchief', 'goblin_warchief1', 35, 'silver war axe'),
            ('quests/tribunal/spar_armion', 'armion', 30, 'iron battle axe'),
            ('quests/tribunal/spar_yarnar', 'yarnar', 30, 'iron battle axe'))
# the weapon of the goblins row (TR_KillGoblins): the warchiefs resist normal weapons, so iron and steel never hit
# them. The played ladder's character already carries one that does: the silver war axe it bought in Pelagiad in the
# base ladder's played rung 5 (quests/main/tomb_walk_to_llevule_skull, stage axebuy). Put on with the inventory
# window's own keys by quests/tribunal/seg_tr_gear before the warchiefs' fight.
TR_GOBLIN_WEAPON = {'item': 'silver war axe', 'bought': ('quests/main/tomb_walk_to_llevule_skull', 'axebuy'),
                    'equip': 'quests/tribunal/seg_tr_gear',
                    'master': 'WEAP silver war axe (Morrowind.esm: one-handed axe, value 120, chop 1-20, ignores '
                              'normal weapon resistance; Bloodmoon.esm: silver as well), from the chest '
                              'com_chest_02_v_trader03 of Mebestian Ence (Morrowind.esm reference 368276, "Pelagiad, '
                              'Mebestien Ence: Trader"); the dwarven battle axe the model wins with at level 30 lies '
                              'free only past the goblins (Bamz-Amschend, King\'s Walk, Tribunal.esm reference 23467) '
                              'or off the way (Zebabi, Odrosal), and the one merchant with a dwarven war axe '
                              '(Thanelen Velas, Balmora, Council Club, Morrowind.esm reference 366330, value 450) '
                              'gives the same line, level 35'}

# THE PLAYED LEVELLING BLOCK (STORYLINE-SMOKE-STACK-73, v0.0.76, the coordinator's decision on rung 4: the played
# ladder levels by real means only: real fights, paid training with gold earned in play, the jump loop; never the gym).
# It stands between rung 3 (the save db_hideout, level 1) and the played rung 4, whose target is the spars' and the
# duel model's line (TR_SPARS). Its first rung: Acrobatics by the player's own jumps at the Manor District's arrival
# (sleeping is legal there: the CELL's flags 0x3), the district's levelled assassins fought as they come, each level-up
# rested on the spot and its box played: levels 2 to 9, the waypoint save hideout_jumps. The rungs after it (paid
# training, the fights by the Khuul boat) start from that save.
TR_JUMPS = 'quests/tribunal/from_db_hideout_to_hideout_jumps'
_TR_JUMPS = ('Acrobatics trained by the player\'s own jump key held in place at the Manor District\'s arrival, its '
             'attackers fought as they come, until dbg levelup reads the level-up to level %d due')
_TR_LEVELS = ('two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine')
QUESTS[TR_JUMPS] = {
    'title': 'Tribunal\'s played levelling block from the waypoint save db_hideout: levels 2 to 9 by the player\'s own '
             'jumps at the Manor District\'s arrival, its attackers fought, each level-up rested there',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(TR_MANOR), 'the save\'s place, Old Mournhold\'s Manor District'),
                   (r'^assert journal TR_DBHunt = 1$', 'the journal TR_DBHunt at 1'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^waitfor line "Level 1, level progress " timeout [0-9.]+$', 'the character at level 1')),
         'master': 'the waypoint save db_hideout of quests/tribunal/from_mournhold_arrived_to_db_hideout: TR_DBHunt 1, '
                   'level 1'},
        *[stage for level, word in enumerate(_TR_LEVELS, 2) for stage in (
            {'id': 'jump' + word, 'kind': 'train', 'skill': 'Acrobatics', 'what': _TR_JUMPS % level},
            {'id': 'box' + word, 'kind': 'levelup', 'level': level, 'lines': _levelup(level)})],
        {'id': 'jumpskept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save hideout_jumps)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'^Level 9, level progress ', 'level 9 read back'))},
        _HASPHAT[-1]),
}

# The played levelling block's second rung (STORYLINE-SMOKE-STACK-73, v0.0.76, the coordinator's order: the district
# assassins' Dark Brotherhood gear sold to a trader for real, the gold read before and after): the gold its paid
# training needs, earned in play. From the save hideout_jumps: three of the Manor District's assassins (the leveled
# list db_assassins, Fight 100) fought and their bodies emptied, on foot by the Bazaar Sewers, the Great Bazaar and
# Plaza Brindisi Dorom to Godsreach's Craftsmen's Hall, where their armour is sold to the smith Bols Indalen (8000
# gold), the purse read before and after; kept over the waypoint save db_gear_sold.
TR_GEAR_SOLD = 'quests/tribunal/from_hideout_jumps_to_db_gear_sold'
TR_CRAFTSMEN = 'rie222d11124'      # "Mournhold, Craftsmen's Hall" (room_map)
# the three assassins of the stage bodies by the game's references (4194304 plus the master's 24561, 24562, 24792)
TR_DB_BODIES = {4218865: 'db_assassins placement 24561, the terrace by the grid\'s point 27',
                4218866: 'db_assassins placement 24562, beside it',
                4219096: 'db_assassins placement 24792, below, by the grid\'s point 7'}
# the eight pieces every entry of db_assassins wears (Tribunal.esm NPC_ db_assassin1c to db_assassin4a), three of each,
# the cheapest first as the stage sells them (each accepted trade raises his disposition by one for the next)
TR_DB_GEAR = ('darkbrotherhood greaves', 'darkbrotherhood helm', 'darkbrotherhood gauntlet_l',
              'darkbrotherhood gauntlet_r', 'darkbrotherhood boots', 'darkbrotherhood pauldron_l',
              'darkbrotherhood pauldron_r', 'darkbrotherhood cuirass')
QUESTS[TR_GEAR_SOLD] = {
    'title': 'Tribunal\'s played levelling block from the waypoint save hideout_jumps: three of the Manor District\'s '
             'Dark Brotherhood assassins fought and their bodies emptied, on foot to Godsreach\'s Craftsmen\'s Hall, '
             'their armour sold to the smith Bols Indalen, the purse read before and after',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(TR_MANOR), 'the save\'s place, Old Mournhold\'s Manor District'),
                   (r'^assert journal TR_DBHunt = 1$', 'the journal TR_DBHunt at 1'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^waitfor line "Level 9, level progress " timeout [0-9.]+$', 'the character at level 9')),
         'master': 'the waypoint save hideout_jumps of %s: TR_DBHunt 1, level 9' % TR_JUMPS},
        {'id': 'bodies', 'kind': 'bodies', 'bodies': TR_DB_BODIES, 'take': tuple((i, 3) for i in TR_DB_GEAR),
         'master': 'LEVC db_assassins (Tribunal.esm, Old Mournhold: Manor District, eleven placements; flags 1, its '
                   'entries db_assassin1c at level 1, 1a at 5, 2a at 10, 3a at 20 and 4a at 30, each of Fight 100 and '
                   'wearing the same eight pieces of the Dark Brotherhood\'s armour)'},
        {'id': 'bazaarroad', 'kind': 'road', 'legs': 5, 'walk_from': 1},
        {'id': 'gearsale', 'kind': 'sell', 'speaker': 'bols indalen', 'from_map': TR_CRAFTSMEN,
         'wares': tuple((i, 3) for i in TR_DB_GEAR), 'purse': True,
         'master': 'NPC bols indalen (Tribunal.esm reference 25691, Mournhold, Craftsmen\'s Hall; a Dark Elf of no '
                   'faction, Mercantile 6, Personality 38, disposition 50, gold 8000; he buys weapons, armour and '
                   'repair tools, and mends them)'},
        {'id': 'gearkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save db_gear_sold)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(TR_DBHunt\): stage 1 now', 'TR_DBHunt read back at 1'),
                   (r'^getitemcount gold_001 -> \d+$', 'the purse read back'))},
        _HASPHAT[-1]),
}

# The played levelling block's third rung (STORYLINE-SMOKE-STACK-73, v0.0.76, the coordinator's order: a paid-training
# rung on the route, the Training page's row picked by its name, AUTODIAL-NO-SERVICE-ROW-STEP-76): from the save
# db_gear_sold, on foot from the Craftsmen's Hall by Godsreach to The Winged Guar, five lessons of Light Armor paid to
# Bakh gro-Sham, the purse and the clock read around each; kept over the waypoint save light_armor_trained.
TR_TRAINED = 'quests/tribunal/from_db_gear_sold_to_light_armor_trained'
TR_WINGED_GUAR = 'ria425e8ab52'      # "Mournhold, The Winged Guar" (room_map)
# the gold a lesson of Light Armor costs on Bakh gro-Sham's page, a point of the player's base skill: iTrainingMod 10
# times the base through his barter offer (OpenMW trainingwindow.cpp, getBarterOffer) toward the preset character's
# terms at full fatigue (Mercantile 5, Luck 40, Personality 30; his autocalculated Mercantile 71, Luck 40 and
# Personality 100, his disposition 50 derived to 40): 1.5 times 10 (tests/test_quest_ladder_tribunal.py works it out)
TR_TRAIN_RATE = 15
QUESTS[TR_TRAINED] = {
    'title': 'Tribunal\'s played levelling block from the waypoint save db_gear_sold: on foot from Godsreach\'s '
             'Craftsmen\'s Hall to The Winged Guar, five lessons of Light Armor paid to Bakh gro-Sham, the purse and the '
             'clock read around each',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(TR_CRAFTSMEN), 'the save\'s place, Godsreach\'s Craftsmen\'s Hall'),
                   (r'^assert journal TR_DBHunt = 1$', 'the journal TR_DBHunt at 1'),
                   (r'^assert bounty = 0$', 'no bounty'),
                   (r'^waitfor line "Level 9, level progress " timeout [0-9.]+$', 'the character at level 9')),
         'master': 'the waypoint save db_gear_sold of %s: TR_DBHunt 1, level 9, the armour\'s gold' % TR_GEAR_SOLD},
        {'id': 'guarroad', 'kind': 'road', 'legs': 4, 'walk_from': 1},
        {'id': 'lessons', 'kind': 'paidtrain', 'speaker': 'bakh gro-sham', 'from_map': TR_WINGED_GUAR,
         'skill': 'Light Armor', 'lessons': 5, 'hours': 2, 'rate': TR_TRAIN_RATE,
         'master': 'NPC bakh gro-sham (Tribunal.esm reference 18048, Mournhold, The Winged Guar; an Orc "agent" of no '
                   'faction, autocalculated at level 35: Sneak, Acrobatics and Light Armor 86, the three his Training '
                   'page offers, Mercantile 71, Personality 100, disposition 50; AIDT Training only); GMST '
                   'iTrainingMod 10'},
        {'id': 'trainkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written (the waypoint save light_armor_trained)'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(TR_DBHunt\): stage 1 now', 'TR_DBHunt read back at 1'),
                   (r'^getitemcount gold_001 -> \d+$', 'the purse read back'),
                   (r'^Level 9, level progress ', 'the level\'s progress read back'))},
        _HASPHAT[-1]),
}

# THE TRIBUNAL CHART (STORYLINE-SMOKE-STACK-73):the Tribunal main quest's journals with every index the master
# writes (read from Tribunal.esm's DIAL and INFO records on v0.0.76-dev2's base 78d7c9a4e, the indexes of each journal
# topic, F the finished ones), in the reference's order, and the rungs that play them. The reference by page title and
# its time only (its revision was not read). The setters of each index (the INFO with its speaker and conditions, the
# script, the item, the death) are in the stage table of STORYLINE-SMOKE-STACK-73's report. Same form as CHART, and a
# row's 'side' names the gym-assisted side runs over it (tools/macro_library.py ASSISTED_KINDS), which are never its
# rungs: the played ladder's entries alone play a row.
TRIBUNAL_REFERENCE = ('Tribunal:Main Quest', '2021-08-27 03:26')
TRIBUNAL_CHART = (
    {'id': 'dbattack', 'title': 'Dark Brotherhood Attacks', 'order': '1 of 11',
     'journals': (('TR_DBAttack', (10, 20, 30, 40, 50, 60, 100)),),
     'rungs': ('quests/tribunal/from_blades_apprentice_to_db_attacked',
               'quests/tribunal/from_db_attacked_to_guard_word', 'quests/tribunal/from_db_guard_word_to_mournhold'),
     'master': 'Tribunal.esm: 10 the assassin\'s death (db_assassinScript), 20 his dart carried (db_assassinScript, '
               'dbdartScript), 30 a guard\'s greeting after the attack (Greeting 0, class Guard), 50 Apelles Matius in '
               'Ebonheart on Asciene Rane, 60 Asciene Rane\'s transport to Mournhold (Choice 1, MHTransportScript), 100 '
               'a Royal Guard or a guard in Mournhold on the Dark Brotherhood; no record writes 40'},
    {'id': 'dbhunt', 'title': 'Hunt the Dark Brotherhood', 'order': '2 of 11',
     'journals': (('TR_DBHunt', (1, 100, 110)),), 'rungs': ('quests/tribunal/from_mournhold_arrived_to_db_hideout',),
     # the gym-assisted side runs over the row (GYM_CONTRACT): reported apart, never the rungs that play it
     'side': (GYM_CONTRACT,),
     # the played levelling block before its next rung (TR_JUMPS, TR_GEAR_SOLD, TR_TRAINED): played, it writes no
     # index of the row
     'levelling': (TR_JUMPS, TR_GEAR_SOLD, TR_TRAINED),
     'master': 'Tribunal.esm: 1 the hideout\'s script (dbHideoutScript), 100 Dandras Vules\'s deathbed greeting '
               '(Greeting 1, his Local deathbed 1: dandrasScript holds him at 50 health or less), 110 the contract '
               '(dbcontractScript, bk_dbcontract carried)'},
    {'id': 'goblins', 'title': 'The Goblin Army', 'order': '3 of 11',
     'journals': (('TR_KillGoblins', (10, 20, 30, 40, 50, 57, 58, 100)),), 'rungs': (),
     # the weapon its warchiefs need, carried since the base ladder (TR_GOBLIN_WEAPON)
     'weapon': TR_GOBLIN_WEAPON,
     'master': 'Tribunal.esm: 50 the goblin chief\'s scripts, 57 armionScript, 58 yarnarScript'},
    {'id': 'shrine', 'title': 'The Shrine of the Dead', 'order': '4 of 11',
     'journals': (('TR_ShrineDead', (10, 20, 30, 40, 50, 60, 70, 100, 110, 115, 116, 200)),), 'rungs': (),
     'master': 'Tribunal.esm: 50 profaneScript, 60 dulniScript'},
    {'id': 'mazedband', 'title': 'Barilzar\'s Mazed Band', 'order': '5 of 11',
     'journals': (('TR_MazedBand', (10, 20, 30, 40, 50, 53, 55, 60, 70, 80, 90, 100)),), 'rungs': (),
     'master': 'Tribunal.esm: 70 mazedbandScript'},
    {'id': 'mhattack', 'title': 'An Attack on Mournhold', 'order': '6 of 11',
     'journals': (('TR_MHAttack', (10, 20, 25, 30, 100, 105, 110, 115)),), 'rungs': (),
     'master': 'Tribunal.esm: 10, 20 and 25 the fabricants\' attack scripts, 30 TribFabAttackCheck'},
    {'id': 'bamz', 'title': 'Investigate Bamz-Amschend', 'order': '7 of 11',
     'journals': (('TR_Bamz', (10, 12, 15, 17, 50, 100, 105)),), 'rungs': (),
     'master': 'Tribunal.esm: 50 fab_cent_fight_watch'},
    {'id': 'showpower', 'title': 'A Show of Power', 'order': '8 of 11',
     'journals': (('TR_ShowPower', (10, 20, 30, 40, 50, 55, 60, 70, 80, 90, 95, 100)),), 'rungs': (),
     'master': 'Tribunal.esm: 90 powerboxScript, 95 tr_weathmachine'},
    {'id': 'missinghand', 'title': 'The Missing Hand', 'order': '9 of 11',
     'journals': (('TR_MissingHand_01', (1, 10, 90)), ('TR_MissingHand_02', (1, 10, 90, 100, 110))), 'rungs': (),
     'master': 'Tribunal.esm: 90 of both SalasDead'},
    {'id': 'blade', 'title': 'The Blade of Nerevar', 'order': '10 of 11',
     'journals': (('TR_Blade', (10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 77, 80, 100)),), 'rungs': (),
     'master': 'Tribunal.esm: its INFO answers'},
    {'id': 'sothasil', 'title': 'The Mad God', 'order': '11 of 11',
     'journals': (('TR_SothaSil', (10, 20, 50, 70, 100, 110)),), 'rungs': (),
     'master': 'Tribunal.esm: 20 SothaSilTeleport, 50 Sotha_SothaSil, 70 and 100 Sotha_Alma, 110 TribEnd'},
)

# ESCORT-FOLLOW-QUESTS-IN-PLAY-74 (the coordinator's brief of 2026-12-23): the side, guild and Bloodmoon escort and
# follow rows of config/escort-table.json played with real travel and walking, no debug shortcut on the way. Each entry
# starts from a waypoint save of the main quest near its follower and is judged as the main quest's escorts are: the
# follower on each leg of the escort (escort: alive, following, in the scene), the arrival where its own script moves
# the quest (an arrive stage). IL_Damsel (Morrowind.esm, the Imperial Legion's Rescue Dandsa, escort row
# info:31929212771069814158:1): from the save ilunibi_mouth out of Ilunibi, on foot past Gnaar Mok to Abernanit, Dandsa
# asked and walked out with her. Its exterior, cell -7,2, is the open world's map vf0427: the first of that cell's four
# rows in the image's world directory (world/regions.awr), the one the engine loads.
DANDSA_FOLLOWER = {'id': 'dandsa', 'ref': 268765, 'dies': ()}
QUESTS['quests/guilds/dandsa_out_of_abernanit'] = {
    'title': 'the Imperial Legion\'s Rescue Dandsa from the waypoint save ilunibi_mouth: out of Ilunibi and on foot past '
             'Gnaar Mok to Abernanit, Dandsa asked to travel together (IL_Damsel 50) and walked out with her, her '
             'script setting IL_Damsel 70 outside the cave and greeting the player',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['carcass']), 'the save\'s place, Ilunibi, Carcass of the Saint'),
                   (r'^assert journal A2_2_6thHouse = 10$', 'the main quest\'s A2_2_6thHouse at 10'),
                   (r'^assert journal IL_Damsel = 0$', 'IL_Damsel not begun'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the waypoint save ilunibi_mouth of quests/main/from_raesa_report_to_ilunibi_mouth: A2_2_6thHouse '
                   '10, by the way out of Ilunibi, Carcass of the Saint; IL_Damsel not begun (Radd Hard-Heart\'s entry '
                   'for it needs IL_ScrapMetal at 100; Dandsa\'s own answers carry no journal condition)'},
        {'id': 'caveout', 'kind': 'road', 'legs': 4, 'walk_from': 1},
        {'id': 'shrine', 'kind': 'road', 'legs': 1, 'walk_from': 1},
        {'id': 'dandsa', 'kind': 'talk', 'speaker': 'dandsa', 'map': MAPS['abernanit'], 'approach': True,
         'steps': (('topic:travel_together', 'travel together'), ('choice:1', 'travel together')),
         'effects': (),
         'journal': ('IL_Damsel', 50),
         'master': 'DIAL "travel together", speaker dandsa (reference 268765, in Abernanit; her greeting INFO '
                   '1170411486772018115, TalkedToPC 0, names the topic): INFO 20630731799031343 (no condition: the '
                   'Choice); Choice 1: INFO 31929212771069814158 (AIFollow Player 0 -52384 23184 16, Journal IL_Damsel '
                   '50, no Goodbye); Choice 2: INFO 18867793580671089 (AIWander, she stays)'},
        {'id': 'escort', 'kind': 'road', 'legs': 1, 'walk_from': 1, 'follower': DANDSA_FOLLOWER},
        {'id': 'outside', 'kind': 'arrive', 'from_map': MAPS['abernanit'], 'map': 'vf0427', 'follower': 'dandsa',
         'journal': ('IL_Damsel', 70),
         'master': 'dandsaScript: while her follow runs (GetCurrentAiPackage 3) and IL_Damsel is 50 to 69, at its end '
                   '(GetAIPackageDone) or with the player out of Abernanit (GetPCCell "Abernanit" 0): Journal IL_Damsel '
                   '70, AiWander 256, Say, ForceGreeting, SetHello 30; outside the cave\'s door 287976, cell -7,2 on the '
                   'open world\'s map vf0427'},
        {'id': 'damselkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(IL_Damsel\): stage 70 now, active;', 'IL_Damsel read back active at 70'))},
        _HASPHAT[-1]),
}

# IL_RescuePilgrim (Morrowind.esm, the Imperial Legion's Rescue Madura Seran, escort rows info:478057122101314892:1 and
# info:91475302620620366:1): from the save zainsubani out of the Ald Skar Inn to Ald-ruhn's silt strider, its ride to
# Gnisis, on foot north to Aidanat Camp (cell -11,14, the open world's map vf0146), Madura Seran asked in Abassel's yurt,
# her three captors fought (her answer sets them on the player), and walked with her to Ald Velothi (cell -11,15, the
# map vf0147), where her script sets 70 in the outpost and greets the player.
MADURA_FOLLOWER = {'id': 'madura seran', 'ref': 276697, 'dies': ()}
QUESTS['quests/guilds/pilgrim_to_ald_velothi'] = {
    'title': 'the Imperial Legion\'s Rescue Madura Seran from the waypoint save zainsubani: Ald-ruhn\'s silt strider to '
             'Gnisis, on foot north to Aidanat Camp, Madura Seran asked to travel together (IL_RescuePilgrim 50) in '
             'Abassel\'s yurt, her captors fought, and walked with her to Ald Velothi, her script setting '
             'IL_RescuePilgrim 70 in the outpost',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['ald skar']), 'the save\'s place, the Ald Skar Inn'),
                   (r'^assert journal A1_11_ZainsubaniInformant = 50$', 'the journal A1_11_ZainsubaniInformant at 50'),
                   (r'^assert journal IL_RescuePilgrim = 0$', 'IL_RescuePilgrim not begun'),
                   (r'^waitfor line "Level 3, level progress " timeout [0-9.]+$', 'the character at level 3')),
         'master': 'the waypoint save zainsubani of quests/main/from_caius_report_to_zainsubani: '
                   'A1_11_ZainsubaniInformant 50, bk_A1_11_ZainsubaniNotes carried, level 3; IL_RescuePilgrim not '
                   'begun (Madura Seran\'s own answers carry no journal condition below 40)'},
        {'id': 'portway', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'stridergnisis', 'kind': 'travel', 'speaker': 'navam veran', 'from_map': 'vf0801', 'row': 'Gnisis',
         'map': 'vf0133', 'hours': 4, 'gold': True,
         'master': 'NPC navam veran (reference 8161, cell -3,6), class Caravaner, travel record DODT -86782.4 '
                   '89454.4 1124.3: Gnisis, cell -11,10, on the open world\'s map vf0133 (the first of that cell\'s four '
                   'rows in the v0.0.76-dev2 image\'s world directory); 19 gold before the barter, 4 hours'},
        {'id': 'yurtroad', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'madura', 'kind': 'talk', 'speaker': 'madura seran', 'map': MAPS['abassel'], 'approach': True,
         'steps': (('topic:travel_together', 'travel together'), ('choice:1', 'travel together')),
         'effects': (),
         'journal': ('IL_RescuePilgrim', 50),
         'master': 'DIAL "travel together", speaker madura seran (reference 276697, in Aidanat Camp, Abassel\'s Yurt; '
                   'her greeting INFO 2902315991963727127, no condition, names the topic): INFO 18759323652624525743 '
                   '(no condition: the Choice); Choice 1 with the journal below 40: INFO 478057122101314892 (Journal '
                   'IL_RescuePilgrim 50, AiFollowCell Player "Ald Velothi, Outpost" 0 775 -539 -99 0, SetFight 100 and '
                   'StartCombat Player on abassel asserbassalit, rawia ashirbibi and kund assarnibani; no Goodbye); '
                   'Choice 2: INFO 31048145453256523695 (AiWander, she stays)'},
        {'id': 'abassel', 'kind': 'fight', 'foes': {276698: 'abassel asserbassalit'}, 'by_player': True,
         'what': 'the captor in the yurt her answer sets on the player (the fight path: her answer starts the fight)',
         'master': 'INFO 478057122101314892: "abassel asserbassalit"->SetFight 100, then StartCombat Player; NPC '
                   'abassel asserbassalit (reference 276698, in Aidanat Camp, Abassel\'s Yurt)'},
        {'id': 'yurtout', 'kind': 'road', 'legs': 1, 'walk_from': 1, 'follower': MADURA_FOLLOWER},
        {'id': 'captors', 'kind': 'fight', 'foes': {268210: 'rawia ashirbibi', 268211: 'kund assarnibani'},
         'by_player': True,
         'what': 'the two captors outside the yurt her answer sets on the player',
         'master': 'INFO 478057122101314892: "rawia ashirbibi"->SetFight 100 and "kund assarnibani"->SetFight 100, '
                   'then StartCombat Player on each; NPC rawia ashirbibi (reference 268210) and kund assarnibani '
                   '(reference 268211), both in cell -11,14 by the yurt'},
        {'id': 'escort', 'kind': 'road', 'legs': 1, 'walk_from': 1, 'follower': MADURA_FOLLOWER},
        {'id': 'outpost', 'kind': 'arrive', 'from_map': 'vf0147', 'map': MAPS['velothi outpost'],
         'follower': 'madura seran', 'journal': ('IL_RescuePilgrim', 70),
         'master': 'MaduraFollow: while her follow runs (GetCurrentAiPackage 3), with the player in "Ald Velothi, '
                   'Outpost" (GetPCCell): MaduraRescued 1, AiWander, Journal IL_RescuePilgrim 70, ModReputation, '
                   'ModPCFacRep, ModDisposition 30, Say, ForceGreeting; the outpost\'s door 59955, cell -11,15 on the '
                   'open world\'s map vf0147'},
        {'id': 'pilgrimkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(IL_RescuePilgrim\): stage 70 now, active;', 'IL_RescuePilgrim read back active at 70'))},
        _HASPHAT[-1]),
}

# MG_EscortScholar1 (Morrowind.esm, the Mages Guild's Escort Tenyeminwe, escort row info:74518841203442282:1): from
# the named save neloth_vote on Sadrith Mora's dock beside the shipmaster Gals Arethi, east over the town's map borders
# to Dirty Muriel's Cornerclub, Tenyeminwe asked (her first answer sets MG_EscortScholar1 30, a stage the journal has no
# row for: the index alone, no notice, JOURNAL-NO-ROW-NOTICE-76), and walked with her back over the borders to Gals
# Arethi, her script setting 70 at her follow's end or near him.
TENYEMINWE_FOLLOWER = {'id': 'tenyeminwe', 'ref': 377941, 'dies': ()}
QUESTS['quests/guilds/tenyeminwe_to_sadrith_dock'] = {
    'title': 'the Mages Guild\'s Escort Tenyeminwe from the waypoint save neloth_vote: from Sadrith Mora\'s dock to '
             'Dirty Muriel\'s Cornerclub, Tenyeminwe asked to travel together (MG_EscortScholar1 30, set alone with no '
             'journal notice), and walked with her back to the shipmaster Gals Arethi, her script setting '
             'MG_EscortScholar1 70 there',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map vf2332$', 'the save\'s place, Sadrith Mora\'s dock'),
                   (r'^assert journal B7_NelothHort = 50$', 'the journal B7_NelothHort at 50'),
                   (r'^assert journal MG_EscortScholar1 = 0$', 'MG_EscortScholar1 not begun')),
         'master': 'the named save neloth_vote of quests/main/from_gothren_dead_to_neloth_vote: B7_NelothHort 50, on '
                   'the dock beside Gals Arethi (cell 17,4, the open world\'s map vf2332); MG_EscortScholar1 not begun '
                   '(Tenyeminwe\'s own answers carry no journal condition below 70)'},
        {'id': 'scholarroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'tenyeminwe', 'kind': 'talk', 'speaker': 'tenyeminwe', 'map': MAPS['muriel'], 'approach': True,
         'steps': (('topic:travel_together', 'travel together'), ('choice:1', 'travel together')),
         # the topic first: known before it is asked (dbg savecheck list, the interpreter's own known topics)
         'effects': ((r'^sc\|globals\|topic:travel together\|known=1$',
                      'the topic travel together known before it is asked (dbg savecheck list: her greeting names it)'),),
         'journal': ('MG_EscortScholar1', 30), 'journal_row': False,
         'master': 'DIAL "travel together", speaker tenyeminwe (reference 377941, in Sadrith Mora, Dirty Muriel\'s '
                   'Cornerclub; her greeting "Greeting 5" INFO 19464161002082015326, no condition, names the topic): '
                   'INFO 1651129701143646435 (no condition: the Choice); Choice 1: INFO 74518841203442282 (AiFollow '
                   'Player 0 142145 37470 205, Journal MG_EscortScholar1 30, no Goodbye); Choice 2: INFO '
                   '25012416194811829 (AiWander, she stays); the journal\'s rows 0, 10, 50, 70, 80 and 100: none for 30'},
        {'id': 'escort', 'kind': 'road', 'legs': 2, 'walk_from': 1, 'follower': TENYEMINWE_FOLLOWER},
        {'id': 'docks', 'kind': 'escorted', 'map': 'vf2332', 'follower': TENYEMINWE_FOLLOWER, 'target': 262172,
         'journal': ('MG_EscortScholar1', 70), 'window': False,
         'place': 'the shipmaster Gals Arethi (reference 262172, on Sadrith Mora\'s dock at 142120.3 39365.6 278.5)',
         'master': 'tenyeminweFollow: while MG_EscortScholar1 is 10 to 69 and her follow runs (GetCurrentAIPackage '
                   '3), at its end (GetAIPackageDone, near its point 142145 37470 205 on the dock\'s road) or, every '
                   'two seconds, within 600 of Gals Arethi (GetDistance): AiWander, Journal MG_EscortScholar1 70, Say, '
                   'SetHello 30; no ForceGreeting (no window opens)'},
        {'id': 'scholarkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(MG_EscortScholar1\): stage 70 now, active;', 'MG_EscortScholar1 read back active at 70'))},
        _HASPHAT[-1]),
}

# HR_ArobarKidnap (Morrowind.esm, House Redoran's Miner Arobar's Support, escort row info:7564184892099431787:1): from
# the named save neloth_vote on Sadrith Mora's dock beside the shipmaster Gals Arethi, east up through the town over its
# map border and the root bridge to Tel Naga's Great Hall by its upper door, Nartise Arobar asked (her first answer sets
# HR_ArobarKidnap 50, with its journal row), and walked with her back out of the hall and over the border to Gals
# Arethi, her script setting 70 at her follow's end or near him.
NARTISE_FOLLOWER = {'id': 'nartise arobar', 'ref': 470833, 'dies': ()}
QUESTS['quests/guilds/nartise_to_sadrith_dock'] = {
    'title': 'House Redoran\'s Miner Arobar\'s Support from the waypoint save neloth_vote: from Sadrith Mora\'s dock up '
             'to Tel Naga\'s Great Hall, Nartise Arobar asked to travel together (HR_ArobarKidnap 50), and walked with '
             'her back to the shipmaster Gals Arethi, her script setting HR_ArobarKidnap 70 there',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map vf2332$', 'the save\'s place, Sadrith Mora\'s dock'),
                   (r'^assert journal B7_NelothHort = 50$', 'the journal B7_NelothHort at 50'),
                   (r'^assert journal HR_ArobarKidnap = 0$', 'HR_ArobarKidnap not begun')),
         'master': 'the named save neloth_vote of quests/main/from_gothren_dead_to_neloth_vote: B7_NelothHort 50, on '
                   'the dock beside Gals Arethi (cell 17,4, the open world\'s map vf2332); HR_ArobarKidnap not begun '
                   '(Nartise Arobar\'s own answers carry no journal condition below 70)'},
        {'id': 'telnagaroad', 'kind': 'road', 'legs': 2, 'walk_from': 1},
        {'id': 'nartise', 'kind': 'talk', 'speaker': 'nartise arobar', 'map': MAPS['telnagahall'], 'approach': True,
         'steps': (('topic:travel_together', 'travel together'), ('choice:1', 'travel together')),
         # the topic read known before it is asked (dbg savecheck list, the interpreter's own known topics)
         'effects': ((r'^sc\|globals\|topic:travel together\|known=1$',
                      'the topic travel together known before it is asked (dbg savecheck list: her greeting names it)'),),
         'journal': ('HR_ArobarKidnap', 50),
         'master': 'DIAL "travel together", speaker nartise arobar (reference 470833, in Sadrith Mora, Tel Naga Great '
                   'Hall; her greeting "Greeting 5" INFO 19128797848968483, no condition, names the topic): INFO '
                   '23359297413114422156 (no condition: the Choice); Choice 1: INFO 7564184892099431787 (AiFollow Player '
                   '0 142145 37470 205, Journal HR_ArobarKidnap 50, no Goodbye); Choice 2: INFO 16721250622073629515 '
                   '(AiWander, she stays); the journal\'s rows 0, 10, 20, 45, 50, 70 and 100'},
        {'id': 'escort', 'kind': 'road', 'legs': 2, 'walk_from': 1, 'follower': NARTISE_FOLLOWER},
        {'id': 'docks', 'kind': 'escorted', 'map': 'vf2332', 'follower': NARTISE_FOLLOWER, 'target': 262172,
         'journal': ('HR_ArobarKidnap', 70), 'window': False,
         'place': 'the shipmaster Gals Arethi (reference 262172, on Sadrith Mora\'s dock at 142120.3 39365.6 278.5)',
         'master': 'nartiseArobarScript: while HR_ArobarKidnap is 50 to 69, she lives and her follow runs '
                   '(GetCurrentAiPackage 3), at its end (GetAIPackageDone, near its point 142145 37470 205 on the dock\'s '
                   'road) or, every two seconds, within 600 of Gals Arethi (GetDistance): Journal HR_ArobarKidnap 70, '
                   'AiWander 256, Say, SetHello 30; no ForceGreeting (no window opens)'},
        {'id': 'arobarkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(HR_ArobarKidnap\): stage 70 now, active;', 'HR_ArobarKidnap read back active at 70'))},
        _HASPHAT[-1]),
}

# HH_EscortMerchant (Morrowind.esm, House Hlaalu's Escort Tarvyn Faren, escort row info:2686832383110910524:1, which
# the House's hh_odirniran and hh_theexterminator wait on): from the named save addhiranirr in Vivec's St. Olms
# Underworks up through the canton and over the canal walkways (the main quest's seg_vivec_portway, its legs 1 to 3) to
# the trader Tarvyn Faren by Vivec's silt strider port (cell 3,-9, the Vivec map), asked (his first answer sets
# HH_EscortMerchant 50, with its journal row), and walked with him north-west over the Ascadian Isles to the bay of
# cell 2,-8 (the open world's map vf1160), the main quest's swim over it to Dren's Villa (vf1164), and west over the
# land (vf1089) to Pelagiad (vf1017), into the Halfway Tavern, where his script sets 70 (no ForceGreeting: no window).
TARVYN_FOLLOWER = {'id': 'tarvyn faren', 'ref': 399159, 'dies': ()}
QUESTS['quests/guilds/tarvyn_to_pelagiad'] = {
    'title': 'House Hlaalu\'s Escort Tarvyn Faren from the waypoint save addhiranirr: out of St. Olms to Tarvyn Faren '
             'by Vivec\'s silt strider port, asked to travel together (HH_EscortMerchant 50), and walked with him over '
             'the Ascadian Isles to Pelagiad, his script setting HH_EscortMerchant 70 in the Halfway Tavern',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map voi016$', 'the save\'s place, the St. Olms Underworks'),
                   (r'^assert journal A1_V_VivecInformants = 1$', 'the main quest\'s A1_V_VivecInformants at 1'),
                   (r'^assert journal HH_EscortMerchant = 0$', 'HH_EscortMerchant not begun')),
         'master': 'the waypoint save addhiranirr of quests/main/from_huleeya_to_addhiranirr: A1_V_VivecInformants 1, in '
                   'Vivec, St. Olms Underworks; HH_EscortMerchant not begun (Tarvyn Faren\'s own travel together carries '
                   'no journal condition below 70)'},
        {'id': 'portway', 'kind': 'road', 'legs': 4, 'walk_from': 1},
        {'id': 'tarvyn', 'kind': 'talk', 'speaker': 'tarvyn faren', 'map': 'vivec_city', 'approach': True,
         'steps': (('topic:travel_together', 'travel together'), ('choice:1', 'travel together')),
         # the topic read known before it is asked (dbg savecheck list, the interpreter's own known topics)
         'effects': ((r'^sc\|globals\|topic:travel together\|known=1$',
                      'the topic travel together known before it is asked (dbg savecheck list: the main quest\'s '
                      'Huleeya is asked it before the save, quests/main/seg_huleeya_cornerclub)'),),
         'journal': ('HH_EscortMerchant', 50),
         'master': 'DIAL "travel together", speaker tarvyn faren (reference 399159, cell 3,-9 at 29671.9 -73238.2 465.2, '
                   'the Vivec map; his greetings "Greeting 5" INFO 728629519153927551 and 21800791734686798 name the '
                   'topic only from HH_EscortMerchant 10, which Edryno Arethi\'s topic "Tarvyn Faren" sets after '
                   'HH_BuriedTreasure 100): INFO 9012220871253825033 (no condition: the Choice); Choice 1: INFO '
                   '2686832383110910524 (AiFollow Player, duration 0 and no point: it runs until another package or a '
                   'script ends it; Journal HH_EscortMerchant 50, no Goodbye); Choice 2: INFO '
                   '2643027222215926988 (AiWander, he stays); the journal\'s rows 0, 10, 50, 70 and 100'},
        {'id': 'escort', 'kind': 'road', 'legs': 6, 'walk_from': 1, 'follower': TARVYN_FOLLOWER},
        {'id': 'tavern', 'kind': 'arrive', 'from_map': 'vf1017', 'map': MAPS['halfway'], 'follower': 'tarvyn faren',
         'journal': ('HH_EscortMerchant', 70), 'window': False,
         'master': 'tarvynFollow (config/escort-table.json, its actor script\'s rows): while his follow runs '
                   '(GetCurrentAiPackage), Journal HH_EscortMerchant 70 at the follow\'s end (GetAIPackageDone) or '
                   'with the player in "Pelagiad, Halfway Tavern" (GetPCCell); its functions hold AiWander and no '
                   'ForceGreeting (no window opens); the tavern\'s door 3374, cell 0,-7 on the open world\'s map '
                   'vf1017'},
        {'id': 'tarvynkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(HH_EscortMerchant\): stage 70 now, active;', 'HH_EscortMerchant read back active at 70'))},
        _HASPHAT[-1]),
}

# MG_EscortScholar2 (Morrowind.esm, the Mages Guild's Escort Itermerel, escort row info:12984269792024714940:1, which
# the Guild's mg_killnecro2 waits on): from the save caius_orders out of Caius's house over the Odai to the Eight Plates
# (Balmora's own map), Itermerel asked and walked with her at the walking pace over the road of the walk from Seyda Neen
# to Balmora the other way round (its signposts on the open world's maps vf0940, vf0939 and vf0930) into Pelagiad (cell
# 0,-7, the map vf1017) to the Halfway Tavern, where her script sets 70 (no ForceGreeting: no window).
ITERMEREL_FOLLOWER = {'id': 'itermerel', 'ref': 377937, 'dies': ()}
QUESTS['quests/guilds/itermerel_to_pelagiad'] = {
    'title': 'the Mages Guild\'s Escort Itermerel from the waypoint save caius_orders: out of Caius\'s house over the '
             'Odai to the Eight Plates, Itermerel asked to travel together (MG_EscortScholar2 50) and walked with her '
             'over the road south to Pelagiad, her script setting MG_EscortScholar2 70 in the Halfway Tavern',
    'stages': (
        {'id': 'start', 'kind': 'start', 'lines': (),
         'state': (('^assert map %s$' % re.escape(MAPS['caius']), 'the save\'s place, the house of Caius Cosades'),
                   (r'^assert journal A1_1_FindSpymaster = 18$', 'the main quest\'s A1_1_FindSpymaster at 18'),
                   (r'^assert journal MG_EscortScholar2 = 0$', 'MG_EscortScholar2 not begun'),
                   (r'^waitfor line ", level progress " timeout [0-9.]+$', 'the character\'s level read')),
         'master': 'the waypoint save caius_orders of quests/main/opening_seyda_to_caius: A1_1_FindSpymaster 18, in the '
                   'house of Caius Cosades; MG_EscortScholar2 not begun (Itermerel\'s own answers carry no journal '
                   'condition below 70)'},
        {'id': 'platesroad', 'kind': 'road', 'legs': 3, 'walk_from': 1},
        {'id': 'itermerel', 'kind': 'talk', 'speaker': 'itermerel', 'map': MAPS['eightplates'], 'approach': True,
         'steps': (('topic:travel_together', 'travel together'), ('choice:1', 'travel together')),
         'effects': (),
         'journal': ('MG_EscortScholar2', 50),
         'master': 'DIAL "travel together", speaker itermerel (reference 377937, in Balmora, Eight Plates; her greeting '
                   'INFO 19831170822323217427, TalkedToPC 0, names the topic): INFO 3064612252858131527 (no condition: '
                   'the Choice); Choice 1: INFO 12984269792024714940 (AiFollowCell Player "Pelagiad, Halfway Tavern" 0 '
                   '240 -250 0, Journal MG_EscortScholar2 50, no Goodbye); Choice 2: INFO 3148917781602626876 '
                   '(AiWander, she stays)'},
        {'id': 'escort', 'kind': 'road', 'legs': 7, 'walk_from': 1, 'follower': ITERMEREL_FOLLOWER},
        {'id': 'tavern', 'kind': 'arrive', 'from_map': 'vf1017', 'map': MAPS['halfway'], 'follower': 'itermerel',
         'journal': ('MG_EscortScholar2', 70), 'window': False,
         'master': 'itermerelScript: while MG_EscortScholar2 is 50 to 69 and her follow runs (GetCurrentAiPackage 3), '
                   'at its end (GetAIPackageDone) or, every two seconds, with the player in "Pelagiad, Halfway Tavern" '
                   '(GetPCCell 1): Journal MG_EscortScholar2 70, AiWander 256, Say, SetHello 30, no ForceGreeting; '
                   'the tavern\'s door 3374, cell 0,-7 on the open world\'s map vf1017'},
        {'id': 'scholarkept', 'kind': 'kept',
         'lines': ((r'^Saved Quicksave ', 'the quicksave written'),
                   (r'^Game restored: ', 'the quicksave loaded'),
                   (r'(?i)\(MG_EscortScholar2\): stage 70 now, active;', 'MG_EscortScholar2 read back active at 70'))},
        _HASPHAT[-1]),
}

# THE CHART (DBG-PLAYTHROUGH-73, SLEEPERS-AWAKE-IN-PLAY-74): every quest of the main quest's chart as a row, so
# that what the ladder covers is measured, never remembered. A row holds the journals the master writes for that
# quest with their indexes (read from Morrowind.esm on v0.0.74-dev7, 3d5e8615b: 104 journals, 366 indexes; Tribunal
# and Bloodmoon repeat them unchanged), its place in the chart's order, and its reference by page title and
# revision only. A row's route holds the journals of other quests (a house's own quest) that its way through the
# game writes, with the master's indexes; they are not counted among the main quest's. The rungs that cover a row
# are the QUESTS entries with a stage that sets one of its journals or its route's, and the rungs the row names
# itself (a rung that sets no journal). A check is a part of a row that a journal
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
     # MSQ-ALT-ROUTE-DIVINE-INTERVENTION-75: rung 27's variant (spec 'variant_of'), the way back from Tel Fyr played
     # without the swim
     'checks': (
         {'id': 'divine', 'rungs': ('quests/main/from_corprus_cured_to_caius_recalled_divine',),
          'what': 'the way back from Tel Fyr by Divine Intervention, the option where the swim over Zafirbel Bay '
                  'fails: Caius\'s scroll cast on Divayth Fyr\'s floor to the Imperial cult\'s marker at Wolverine '
                  'Hall, through its shrine to the guild guide, the scroll bought again from Galbedir in Balmora'},
     ),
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
     'rungs': ('quests/main/from_kogoruhn_orders_to_kogoruhn_cup', 'quests/main/from_kogoruhn_cup_to_kogoruhn_key',
               'quests/main/from_kogoruhn_key_to_shadow_shield'),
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
     # the route's journal of another quest (Morrowind.esm): Athyn Sarethi's vote for a player outside House Redoran
     # waits on his son's rescue (DIAL "Redoran Hortator", Choice 2: INFO 1981528871510324346, Journal
     # HR_RescueSarethi 10; HR_RescueSarethi at 70 or more: INFO 1423530265133302510, B5_SarethiHort 50)
     'route': (('HR_RescueSarethi', (10, 50, 70, 100)),),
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
     # rung 50 sets no journal: the margin for Ald Daedroth bought on the way; rung 51 sets 20 and 35, rung 52 the walk's
     # 10, then 40 and 50
     'rungs': ('quests/main/from_sinnammu_asked_to_potion_bought',
               'quests/main/from_potion_bought_to_ald_daedroth_safe',
               'quests/main/from_ald_daedroth_safe_to_ahemmusa_nerevarine'),
     },
    {'id': 'zainab', 'part': 'nerevarines', 'title': 'Zainab Nerevarine',
     'reference': ('Morrowind:Zainab Nerevarine', 3475222), 'order': 'after the Urshilaku, any order',
     'journals': (
         ('B3_ZainabBride', (1, 3, 4, 5, 20, 22, 25, 30, 35, 40, 45, 47, 50, 55, 60)),
         ('B3_ZainabKill', (1,)),
     ),
     # rung 53 sets 1, 3, 4 and 5 (the scoff, the counsel, the shoes, the task); rung 54 22, 20 and 25 (Calvario
     # killed, the bride named, the slave market); rung 55 30, 35, 40 and 45 (Savile Imayn's asks, Falura bought,
     # her presents); rung 56 47, 50, 55 and 60 (her escort's arrival, the naming, her bridegroom, the gift)
     'rungs': ('quests/main/from_ahemmusa_nerevarine_to_zainab_task',
               'quests/main/from_zainab_task_to_zainab_bride_asked',
               'quests/main/from_zainab_bride_asked_to_falura_presents',
               'quests/main/from_falura_presents_to_zainab_nerevarine'),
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
     # rung 57 sets 5 (Manirai's task); rung 58 B4_WarLoverKill 1 (the war leaders' script WarLoverKill on death);
     # rung 59 10 to 55 (Han-Ammu made ashkhan, the Seizing given)
     'rungs': ('quests/main/from_zainab_nerevarine_to_erabenimsun_task',
               'quests/main/from_erabenimsun_task_to_war_lovers_dead',
               'quests/main/from_war_lovers_to_erabenimsun_nerevarine'),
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
     # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: C3_DestroyDagoth 10 (he was fought and defeated) has a text, but no script and
     # no dialogue result of Morrowind.esm, Tribunal.esm or Bloodmoon.esm writes it (read 2026-12-21, as
     # docs/SCRIPTED_ACTORS.md says; the plan of the last rungs had expected it at his first body's death). His talk
     # writes 5, EndGame 20, AzuraEnd 50. So no rung waits for 10: the first body's death shows in the two stone doors
     # his script turns (270745, 270746). The index stays here: a row lists every one of the master's.
     'journals': (
         ('C3_DestroyDagoth', (5, 10, 20, 50)),
         ('C0_Act_C', (1, 2, 3, 4, 5, 6, 7, 10, 15, 20)),
         ('C0_Act_C_Expo', (1,)),
         ('C2_Sunder', (1,)),
     ),
     'rungs': (),
     # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the rungs on the way to the citadels that set no journal of their own
     'checks': (
         {'id': 'kit', 'rungs': ('quests/main/from_vivec_plan_to_ghostgate_kit',),
          'what': 'the kit of the last rungs bought on the merchants\' Barter pages in Vivec, Caldera and Balmora, '
                  'every price from the purse and the sale of two gifts no quest asks for again: two Standard '
                  'Rising Force Potions, two Scrolls of Ondusi\'s Unhinging, a Petty Soul Gem, a Scroll of Mark, a '
                  'Scroll of Leaguestep and sixteen Restore Health potions; the character\'s sheet read first, the '
                  'guild guides ridden from Vivec to Caldera and on to Balmora'},
         {'id': 'road', 'rungs': ('quests/main/from_ghostgate_kit_to_ghostgate',),
          'what': 'the road from the Guild of Mages of Balmora to Ghostgate walked and run by the player\'s own keys, '
                  'north through Balmora and north-east over the West Gash and the Ashlands, into the Tower of Dawn'},
         {'id': 'blessings', 'rungs': ('quests/main/from_ghostgate_to_ghostgate_blessed',),
          'what': 'Ghostgate played: seven Restore Health potions from Rilvase Avani and Nilvyn Drothan, repair prongs '
                  'on Dronos Llervu\'s Barter page and the worn gear repaired with them, the Buoyant Armigers\' map of '
                  'the citadels, and the four pillars of the Temple the fights use, each blessing bought with its '
                  'donation'},
         {'id': 'gate', 'rungs': ('quests/main/from_ghostgate_blessed_to_ghostfence',),
          'what': 'through Ghostgate as the original opens it: out under the gate by the Tower of Dawn, the south '
                  'switch and the inner one used and the passage run through each raised portcullis, then up the '
                  'mountain inside the Ghostfence to the Ghostgate Shrine, its blessing for a Petty Soul Gem'},
         {'id': 'mark', 'rungs': ('quests/main/from_ghostgate_blessed_to_ghostfence',
                                  'quests/main/from_keening_to_keening_sold'),
          'what': 'the Scroll of Mark cast below Ghostgate, and the Scroll of Leaguestep back to it from Odrosal once '
                  'Keening is taken'},
         # needed only where Mark or Recall fails in play (MARK-RECALL-73)
         {'id': 'onfoot', 'rungs': ('quests/main/from_ghostgate_blessed_to_ghostfence_unmarked',
                                    'quests/main/from_keening_to_keening_sold_on_foot'),
          'what': 'the fallback without Mark and Recall, played only when one of them fails: through Ghostgate '
                  'unmarked, and home from Odrosal on foot and through the gate from the north'},
         {'id': 'sale', 'rungs': ('quests/main/from_keening_to_keening_sold',),
          'what': 'before the last fights: Dagoth Vemyn\'s 6th House Amulet and the Dwemer Cuirass of Odrosal\'s '
                  'Academy sold at Ghostgate, a Scroll of Warrior\'s Blessing, a Scroll of Purity of Body, two '
                  'Quality Restore Health potions and two sujamma bought'},
         {'id': 'citadel', 'rungs': ('quests/main/from_keening_sold_to_facility',),
          'what': 'to Dagoth Ur\'s citadel: the gear repaired and the four fight blessings renewed at Ghostgate, '
                  'out through the gate and on foot past Citadel Vemynal, round the crater\'s north rim and down '
                  'into it to the citadel\'s crank, the crank turned and the citadel\'s door run through while '
                  'its gates stand open, into the Outer Facility'},
         {'id': 'firstbody', 'rungs': ('quests/main/from_facility_to_dagoth_ur',),
          'what': 'Dagoth Ur\'s first body: down through the Outer, Inner and Lower Facility, its creatures fought '
                  'back, to the Facility Cavern, Dagoth Ur spoken with to the end of his questions and fought to his '
                  'death with Wraithguard worn and Sunder in hand, his body gone'},
         {'id': 'heart', 'rungs': ('quests/main/from_dagoth_ur_to_heart',),
          'what': 'the Heart of Lorkhan: into Akulakhan\'s Chamber and down to the Heart past Dagoth Ur\'s second '
                  'body, who cannot die while it beats, the Heart struck with Sunder and then with Keening until it '
                  'falls, and the end begun off the bridge'},
         {'id': 'azura', 'rungs': ('quests/main/from_heart_to_the_end',),
          'what': 'the end: out of Akulakhan\'s Chamber to Azura\'s spirit in the Facility Cavern, whose script '
                  'takes the controls, plays the ending film, places the Ring of Azura and gives the controls '
                  'back; the ring read where it was placed, kept over a save and its load with the ring in the '
                  'world, then taken with the use key'},
     ),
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
         {'id': 'talkersbefore', 'rungs': ('quests/main/dreamer_talkers_absent_before_gares',),
          'what': 'the twelve Dreamer_Talker01 to Dreamer_Talker12 absent at their placements before A2_2_6thHouse '
                  '50'},
         {'id': 'talkersafter', 'rungs': ('quests/main/dreamer_talkers_present_after_gares',),
          'what': 'the twelve present at their placements once A2_2_6thHouse is at 50 (dreamer_talkerEnable enables '
                  'each when its cell is loaded)'},
         {'id': 'greet', 'rungs': ('quests/main/sleeper_greets_at_night_after_corprus_orders',),
          'what': 'each of the 14 sleepers that carry sleeperScript greets the player by itself at night (game hour '
                  '18 to 6) within 150 units, once per approach (again after 3000 units), from '
                  'A1_2_AntabolisInformant 10 until C3_DestroyDagoth 50, while its cultist lives and before it has '
                  'talked to the player: A1_SleepersAwake 1'},
         {'id': 'drarayne', 'rungs': (), 'what': 'Drarayne Girith (Tel Aruhn, reference 176968) carries no script in '
                                                 'the master, so she never greets by herself and her sleeper '
                                                 'greeting (INFO 97182097114567898, which needs the local sleeperOn '
                                                 "at 1) never comes: the original's own data, which the original and "
                                                 'OpenMW read alike (a local condition fails on an actor without a '
                                                 'script); her Sixth House rows (INFO 174945220564429347 once Dagoth '
                                                 'Fovon is dead, 1620433712379331887 after the endgame) need no '
                                                 'local, so her freed line comes'},
         {'id': 'greetday', 'rungs': ('quests/main/sleeper_greets_at_night_after_corprus_orders',),
          'what': 'no such greeting by day (game hour 6 to 18)'},
         {'id': 'greetdisposition', 'rungs': (),
          'what': "the sleepers' Fight rising and disposition falling as they speak, by the master's rows: asked "
                  'about Sixth House from A1_2_AntabolisInformant 10 by a player not of their race (SameRace 0), '
                  'Fight 10 up and disposition 10 down each time; from A2_3_CorprusCure 50, their greeting (its '
                  'cultist alive, the local sleeperOn 1) Fight 20 up and disposition 20 down, and n\'wah must die '
                  '(SameRace 0, its cultist alive) Fight 10 up and disposition 10 down; when that ends in an attack '
                  "is the engine's Fight rule"},
         {'id': 'attackin', 'rungs': ('quests/main/sleep_attack_balmora_after_corprus_orders',),
          'what': 'the sleep attack indoors: after A2_2_6thHouse 50 and before C3_DestroyDagoth 50, a rest in a room '
                  "of Balmora, Ald-ruhn or Vivec while that town's cultist lives wakes the player with an ash zombie "
                  'beside them: A1_SleepersAwake 3 and the topic attacked while sleeping'},
         {'id': 'attackout', 'rungs': ('quests/main/sleep_attack_balmora_after_corprus_orders',),
          'what': 'the sleep attack outdoors, as indoors'},
         {'id': 'attackonce', 'rungs': ('quests/main/sleep_attack_balmora_after_corprus_orders',),
          'what': 'one attack until a rest outside the three towns'},
         {'id': 'attackreported', 'rungs': ('quests/main/sleep_attack_balmora_after_corprus_orders',),
          'what': 'Caius Cosades told on attacked while sleeping: A1_SleepersAwake 5'},
         {'id': 'cultists', 'rungs': (), 'what': 'the four cultists killed (Dagoth Fovon in Balmora, Hanarai '
                                                 'Assutlanipal in Ald-ruhn, Dagoth_Hlevul in Vivec, Dagoth Draven): '
                                                 'each of their sleepers asked about Sixth House then gives '
                                                 'reputation 1 and sets its A1_Sleepers_ journal at 1, 15 in all'},
         {'id': 'gindrala', 'rungs': ('quests/main/gindrala_strange_man_after_gares',),
          'what': 'Gindrala Hleran asked about strange man after A2_2_6thHouse 50: A1_SleeperDreamer02 1 and the key '
                  'key_gindrala; with Dreamer_Talker02 dead: A1_SleeperDreamer02 50 and reputation 1'},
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
# MSQ-ASSISTED-LANE-75: the words the engine puts at the end of a goto or interact start and done line while its run is
# in the assisted lane (dbg lane assisted; engine/aga/src/aw_interact.c lane_words, after the route). In that lane a
# walk, a road point's walk, a flight or a STUCK walk that stops takes the teleport (the words LANE_FALLBACK) and the
# done line says teleport-assisted, so the lane is a second, quick pass beside the honest one: such a leg holds its
# rung only as an intervention (INTERVENED), where the honest lane fails it (Verdict.lane_held). A tp the macro asked
# for (": tp is the teleport") and a room's point (no fallback) are the lane's too but no fallback, and fail as in the
# honest lane. Read from each done line itself, never from a dbg lane step, so a leg's lane is the one its own run
# printed.
ASSISTED_LANE = re.compile(r', in the assisted lane \(dbg lane(?:: (?P<why>[^()]*))?\)$')
LANE_FALLBACK = 'the teleport where the walk or flight stops'


def lane_of(line):
    """MSQ-ASSISTED-LANE-75: the lane a goto or interact line was printed in: 'assisted' (the lane's fallback teleport),
    'assisted, no fallback' (the lane's other words) or 'honest' (none)."""
    m = ASSISTED_LANE.search(line)
    return 'honest' if not m else 'assisted' if m.group('why') == LANE_FALLBACK else 'assisted, no fallback'
STEP = re.compile(r'^batch (?P<batch>\S+) step (?P<k>\d+)/(?P<n>\d+) (?P<state>[a-z-]+)(?: in (?P<secs>[0-9.]+) s)?: '
                  r'(?P<rest>.*)$')
TAIL = re.compile(r'^(?P<body>.*?)(?: at (?P<origin>\S+):(?P<line>\d+))?(?P<again>, again)?$')
START = re.compile(r'^dbgscript (?P<name>\S+) started: (?P<steps>\d+) steps from ')
DONE = re.compile(r'^dbgscript (?P<name>\S+) done: (?P<state>[a-z-]+) (?P<rest>.*)$')
REFUSED = re.compile(r'^dbgscript (?P<name>\S+) refused: (?P<why>.*)$')
HANDLER = re.compile(r'^batch (?P<batch>\S+) event (?P<event>[a-z]+): handler (?P<handler>\S+)')
MARK = re.compile(r'^(?:try \d+/\d+: )?echo ladder (?P<stage>[a-z]+):\s*(?P<what>.*)$')
LEG = re.compile(r'\bleg (?P<n>\d+) of (?P<of>\d+)\b')


def road_leg(stage):
    """(n, of) of the leg a road of the library (quests/main/seg_waypoint) opens in STAGE, or None: the leg before it is
    over (the map behind its door waited for or asserted) and is not the stage's last. Since v0.0.79 the callers of a
    segment walk its road before the segment says its leg (ROUTE-PIECES-NETWORK-77)."""
    if not stage.legs:
        return None
    n, what, _, steps = stage.legs[-1]
    m = LEG.search(what)
    if not m or n >= int(m.group('of')) or not any(
            s.state == 'completed' and s.text.startswith(('waitfor map ', 'assert map ')) for s in steps):
        return None
    return n + 1, int(m.group('of'))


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
# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a persuasion step of automatic dialogue on the game's own Persuasion window
# (dbg autodialogue guided persuade:ACTION until N max M; engine/aga/src/aw_autodial_rules.c persuade_done and
# persuade_released): the step's OK line when its tries end (the disposition from and to, the tries), and each try's line
# (the row clicked, success or failure, the disposition before and after, a bribe's gold before and after, whether the
# speaker attacks)
AD_PERSUADED = re.compile(r'^Autodialogue step \d+/\d+ (?P<step>persuade:\S+): OK: (?P<why>.+?), disposition (?P<frm>-?\d+) '
                          r'to (?P<to>-?\d+) in (?P<tries>\d+) tr(?:y|ies), (?P<after>.+), generation \d+$')
# QUEST-VERDICT-POTIONS-ASSUME-EMPTY-75: a take stage's counted takes (spec 'counted') and a road's drink (spec
# 'drink'): the count of an item read from the console (aw_mwconsole.c "%s -> %g": "getitemcount ID -> N"), an
# interact's start line and its reference, the take's done line with the count after it and before it
# (engine/aga/src/aw_interact.c: "interact: done: item taken: LABEL (ID carried N, was W); ..."), and the inventory
# window's drink (aw_inventory.c: "inventory: use: done: 1 ID ("NAME") with ..., carried W -> N; ...")
COUNT_READ = re.compile(r'^getitemcount (?P<id>\S+) -> (?P<n>-?\d+)$')
TAKE_START = re.compile(r'^interact: start: .*?, reference (?P<ref>\d+),')
# QUEST-VERDICT-RING-STAGE-MESSAGE-BOX-76: the use itself (engine/aga/src/aw_interact.c: "interact: use on LABEL: the
# focus is it (...), N from the eye...; the use key's command"), the line a take stage's effects follow (spec 'after_use')
USE_ON = re.compile(r'^interact: use on .+?: the focus is it\b')
TAKEN = re.compile(r'^interact: done: item taken: .*\((?P<id>[^()\s]+) carried (?P<now>\d+), was (?P<was>\d+)\)')
DRUNK = re.compile(r'^inventory: use: done: 1 (?P<id>\S+) .*?, carried (?P<was>\d+) -> (?P<now>\d+);')
# the load carried (aw_inventory.c, dbg inventory kinds) and the player's Strength (aw_mwconsole.c "%s -> %g")
LOAD_READ = re.compile(r'^DIAGNOSTIC item table: \d+ kinds carried, .*; load (?P<load>-?[0-9.]+)$')
STRENGTH_READ = re.compile(r'^getstrength -> (?P<n>[0-9.]+)$')
# a swim's combat answer (spec 'water', rung 69): the weapon readied (engine/aga/src/aw_fight.c stance_end) and the
# automatic healing on (aw_fight.c heal_command: its line on being set)
READY_WEAPON = re.compile(r'^dbg ready: weapon: OK\b')
AUTOHEAL_ON = re.compile(r'^dbg autoheal: on: at or below (?P<pct>\d+) % of the maximum health')
AD_NO_GOLD = re.compile(r'^Autodialogue step \d+/\d+ (?P<step>persuade:\S+): stopped after (?P<tries>\d+) tr(?:y|ies): no '
                        r'gold for another bribe of (?P<cost>\d+) \(the player has (?P<gold>-?\d+)\), disposition '
                        r'(?P<frm>-?\d+) to (?P<to>-?\d+)$')
AD_TRY =re.compile(r'^Autodialogue step \d+/\d+ (?P<step>persuade:\S+): try (?P<k>\d+)/(?P<most>\d+): (?P<row>.+?): '
                    r'(?P<result>success|failure), disposition (?P<before>-?\d+) to (?P<after>-?\d+)(?:, gold (?P<g0>-?\d+) to '
                    r'(?P<g1>-?\d+), theirs (?:-?\d+ to -?\d+|not known))?(?P<attacks>, the speaker attacks)?$')
# the gold a bribe row pays when it succeeds (aw_dialwin.c bribe_gold: the window takes it only on success)
BRIBE = {'persuade:bribe10': 10, 'persuade:bribe100': 100, 'persuade:bribe1000': 1000}
# the inventory window's equip of a thing already worn (engine/aga/src/aw_winkeys_rules.c: its action is Unequip, so
# the key is not pressed): the thing is in hand already
ALREADY_WORN = re.compile(r'^inventory: equip: REFUSED: already worn: (?P<id>.+?) \("(?P<name>[^"]*)"\) is worn \(its '
                          r'action is Unequip\); the inventory window closed$')
# a step of dbg charactermenu ended (engine/aga/src/aw_charmenu_rules.c AW_CmLine): "charactermenu: STEP [WORD]: done
# (...)" or "...: FAILED: why"
CM_LINE = re.compile(r'^charactermenu: (?P<step>name|ok|race|class|sign|review)(?: (?P<word>[^:]+))?: '
                     r'(?P<state>done|FAILED)\b(?P<rest>.*)$')
JOURNAL = re.compile(r'^Event: Journal (?:updated|index set) \(id: (?P<quest>[^,]+), index (?P<index>-?\d+)')
NOTICE = re.compile(r'^Event: Journal notice \(text: (?P<text>.*), (?P<shown>shown|not shown yet[^)]*)\)$')
# an enemy dbg fightallhostiles takes on (engine/aga/src/aw_fight.c): its name, reference and kind
ENEMY = re.compile(r'^dbg fightallhostiles: enemy \d+: (?P<name>.+?) \(reference (?P<ref>\d+), (?P<kind>[^)]*)\), ')
# dbg events death (aw_events.c on_death): an actor's death, by its record id and placed reference
DIED = re.compile(r'^Event: Death \(id: (?P<id>.+?), reference (?P<ref>\d+)\)')
# dbg events death (aw_events.c on_player_kill, QUEST-VERDICT-FIGHT-KILLER-UNREAD-76): the player's own blow, shot or
# harmful spell killed the actor (aw_combat.c's three player-kill places, through aw_mwhost.c were_kill_hook), by its
# record id and placed reference; printed after its Death line
PLAYER_KILL = re.compile(r'^Event: Killed by the player \(id: (?P<id>.+?), reference (?P<ref>\d+)\)$')
# an escort's follower (rung 52 on, the follower spec of a road or escorted stage): what the engine says of it at each
# door and map border (engine/aga/src/aw_ambient.c AW_AmbientFollowersOf: comes along, left behind farther than 200
# units, 800 of the original's, not taken; its distance in the engine's units), and what the console reads of it
# (engine/aga/src/aw_mwconsole.c and aw_mwhost.c: "gethealth -> N", "getdistance -> N" in the original's units,
# "getcurrentaipackage -> N", "getpos Z -> N" in the original's units, the sea's surface at 0 outdoors; a reference not
# in the player's scene: "NAME: no such reference here: WHO", an actor: "no such actor here")
FOLLOWER = re.compile(r'^Followers: (?P<id>.+?) \(ref (?P<ref>\d+)\)(?:, (?P<dist>[0-9.]+) units away)?: (?P<what>.+)$')
CON_READ = re.compile(r'^(?P<fn>gethealth|getdistance|getcurrentaipackage|getpos Z) -> (?P<v>-?[0-9.]+(?:e[-+]?\d+)?)$')
CON_GONE = re.compile(r'^(?P<fn>[a-z]+): no such (?:reference|actor) here(?:: (?P<who>.+?))?\.?$')
BORDER = re.compile(r'^(?:goto|interact): map border: (?P<a>\S+) to (?P<b>\S+) by the engine\'s handoff')
# a follower under water: its feet (an actor's origin, the person box 0 .. 33.25) more than a step under the sea's
# surface, 0 outdoors: an actor's step is 8.75 of the engine's units, 35 of the original's (engine/aga/src/aw_walk.c
# AW_ActorStep); one that water-walks stands on the surface
WATER_STEP = 35
# the Magic list's report of the selected magic item (engine/aga/src/aw_cast.c spell_command): its charge
CHARGE = re.compile(r'^Selected item: (?P<name>.+), charge (?P<c>[0-9.]+) of (?P<m>\d+)$')
# a rest's or wait's after line: the hours it passed of those asked (engine/aga/src/aw_wait.c debug_report)
HOURS_GOT = re.compile(r'; (?P<got>\d+) of (?P<asked>\d+) hours? passed; ')
# the end of the player's own fight with one (engine/aga/src/aw_fight_rules.c AW_FightResultLine): OK or FAILED, who,
# its reference and how it ended (killed, looted, stopped at the limit, ...)
SLAIN = re.compile(r'^dbg npcattack: (?P<ok>OK|FAILED): (?P<name>.*?) \(reference (?P<ref>\d+)\) (?P<end>.+?) after '
                   r'[0-9.]+ s: ')
# a magic item the player used (engine/aga/src/aw_cast.c use_item): its name, Cast Once or When Used, its effects and
# the copies left (a scroll read with aw_magic select and dbg cast now)
CAST_USE = re.compile(r'^Used (?P<name>.+) \((?P<kind>cast once|when used)\): (?P<n>\d+) effects, (?P<left>-?\d+) '
                      r'left\.$')
# QUEST-VERDICT-CAST-EFFECT-UNREAD-76: the player's active effects as the Magic list's report prints them (engine/aga/
# src/aw_cast.c spell_command, dbg cast spell list or aw_magicfx spell list, the read-out: it casts nothing): a timed
# one's number, its attribute or skill (-1 none), magnitude and seconds left, " (an item's)" for a used or striking
# item's (its source AW_EFFECT_SOURCE_ITEM and up); worn and debug entries print no seconds and are not read here
EFFECT_ON = re.compile(r'^ effect (?P<effect>\d+) arg (?P<arg>-?\d+) magnitude (?P<mag>-?\d+) (?P<left>-?\d+) s '
                       r'left(?P<item> \(an item\'s\))?$')
SPELL_LIST = ('aw_magicfx spell list', 'dbg cast spell list')
# a summon's arrival (engine/aga/src/aw_mwhost.c summon_spawn, the creature the game setting sMagic...ID names for its
# effect): 'Summon: ID (effect N, reference R) by you.'; a renewal of the same effect calls up none (summons_tick: one
# slot per effect and summoner)
SUMMON_ARRIVAL = re.compile(r'^Summon: (?P<id>.+) \(effect (?P<effect>\d+), reference (?P<ref>\d+)\) by you\.$')
# a dbg rest a script woke (engine/aga/src/aw_wait.c rest_finish, debug_report): no level-up from it
WOKEN =re.compile(r'^dbg rest: after: .*; woken after \d+ of \d+ hours ')
# Tribunal's dbattackScript placed its assassin during a dbg rest (engine/aga/src/aw_mwhost.c, the sleep scripts' lines)
ASSASSIN = re.compile(r'^sleep scripts: dbAttackScript rolled .*: the assassin comes$')
# STORYLINE-SMOKE-STACK-73: a rest's end line when a script woke it and placed an actor during it (engine/aga/src/
# aw_wait.c rest_end_line: "rest: ended: woken by a WakeUpPC from WHO after D of W hours[; the planned wilderness
# interruption came with it: ...]; placed during the rest: ID (reference N) by VERB from WHO[, ...][ and more]; at
# PLACE"); PLACED_ONE takes each placement of its list (aw_wait.c AW_RestPlaced, aw_mwhost.c placed_tell)
PLACED_REST = re.compile(r'^rest: ended: woken by a WakeUpPC from (?P<waker>.+?) after (?P<done>\d+) of (?P<of>\d+) '
                         r'hours?(?:; the planned wilderness interruption came with it: .*?; creature: [^;]*)?; placed '
                         r'during the rest: (?P<placed>.+?)(?: and more)?; at (?P<place>.*)$')
PLACED_ONE = re.compile(r'(?P<id>[^,]+?) \(reference (?P<ref>\d+)\) by (?P<verb>PlaceAtPC|PlaceAtMe) from '
                        r'(?P<who>[^,]+)')
# dbg npcloot's lines (engine/aga/src/aw_fight.c): its first line names the body by name, reference and record id; an
# item named that is not on the body; its OK line
LOOT_BODY = re.compile(r'^dbg npcloot: (?P<name>.+?) \(reference (?P<ref>\d+), (?P<id>[^)]+)\), \d+ units away')
LOOT_OK = re.compile(r'^dbg npcloot: OK: (?P<name>.+?) \(reference (?P<ref>\d+)\) looted after ')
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
# dbg rest's or dbg wait's start line (engine/aga/src/aw_wait.c debug_start): the hours and the date they start from
HOURS_START = re.compile(r'^dbg (?P<verb>rest|wait) \d+: (?:resting|waiting) \d+ hours?(?: in the bed)? from '
                         r'(?P<date>[^;]*?\((?:Day|day) (?P<day>\d+)\) \d+ [ap]\.m\.); before: ')
# the days a date of the rest window's form counts ("18 Last Seed (Day 3) 6 a.m.")
DAY_COUNT = re.compile(r'\((?:Day|day) (\d+)\)')
# dbg mwscript call getglobal NAME (engine/aga/src/aw_mwhost.c, as aw_mwscript_status call getglobal): a global's value
GETGLOBAL = re.compile(r'^dbg mwscript call getglobal: (?P<name>\S+) = (?P<value>-?[0-9.]+(?:e[-+]?\d+)?) \(data start ')
# a fight's sums on its result line (engine/aga/src/aw_fight_rules.c AW_FightResultLine): the swings and the hits
FIGHT_SUMS = re.compile(r' after [0-9.]+ s: (?P<swings>\d+) swings, (?P<hits>\d+) hits, (?P<misses>\d+) misses, '
                        r'(?P<dealt>-?[0-9.]+) health dealt, (?P<taken>-?[0-9.]+) taken, ')
# the console's reads of a reference (engine/aga/src/aw_mwhost.c console_command): GetDisabled ("getdisabled -> N") and
# GetPos ("getpos X -> N", the master's units), and dbg mwscript call getplayercontrolsdisabled's line (its read)
DISABLED = re.compile(r'^getdisabled -> (?P<v>-?\d+)$')
GETPOS = re.compile(r'^getpos (?P<axis>[XYZ]) -> (?P<v>-?[0-9.]+(?:e[-+]?\d+)?)$')
CONTROLS = re.compile(r'^dbg mwscript call getplayercontrolsdisabled: done, reads (?P<v>[01]) \((?:on|off)\); ')
# dbg mwscript call getlocal REF (engine/aga/src/aw_mwhost.c): local 0 of the script on a reference
GETLOCAL = re.compile(r'^dbg mwscript call getlocal: ref (?P<ref>\d+) script (?P<script>\S+) \(row -?\d+, \d+ locals\), '
                      r'local 0 = (?P<value>-?\d+) ')
# the level-up box's OK taken (engine/aga/src/aw_levelup.c box_ok)
LEVEL_UP = re.compile(r'^Level up: level (?P<level>\d+), health ')
# dbg levelup's status (engine/aga/src/aw_levelup.c status): the level line, with the level-up due when it is, and a
# row a skill: its name padded to 13, its value, its progress in percent of the next point's need, major/minor/misc;
# since v0.0.76 the value is the skill's base and, while an active effect moves it, its modified value follows
LEVEL_ROW = re.compile(r'^Level \d+, level progress (\d+/\d+)')
LEVEL_DUE = re.compile(r'^Level \d+, level progress \d+/\d+ \(level-up due: rest\)$')
SKILL_ROW = re.compile(r'^(?P<skill>[A-Z][A-Za-z -]*?) +(?P<value>\d+) +(?P<progress>\d+)% of \d+\.\d (major|minor|misc)'
                       r'(?: \(modified -?\d+\))?$')
# dbg jump (engine/aga/src/aw_move.c jump_status_command): the jumps the game's jump rules made since the game began
JUMPS_MADE = re.compile(r'^Jump rules: .*; jumps made by them (\d+)$')
# a speaker's service chosen by dbg autodialogue guided service:NAME (engine/aga/src/aw_autodial_rules.c): the row's
# name as the window draws it, and the conversation after it (Travel ends it)
SERVICE_OK = re.compile(r'^Autodialogue step \d+/\d+ (?P<step>service:\S+): OK: service "(?P<service>[^"]*)" chosen, '
                        r'the conversation (?P<after>closed|still open), generation \d+$')
# a lesson on a Training page by dbg autodialogue guided row:NAME (engine/aga/src/aw_autodial_rules.c, the pick's
# outcome, AUTODIAL-NO-SERVICE-ROW-STEP-76): the row as the page draws it (the skill and its price), the skill's base
# before and after, the gold before, after and paid, the game's hours passed, and the conversation after it
TRAINED = re.compile(r'^Autodialogue step \d+/\d+ (?P<step>row:.+?): OK: trained "(?P<label>(?P<skill>.+?) - '
                     r'(?P<price>\d+)gp)": skill (?P<s0>\d+) to (?P<s1>\d+), gold (?P<g0>-?\d+) to (?P<g1>-?\d+) '
                     r'\((?P<paid>-?\d+) paid\), (?P<hours>[0-9.]+) hours passed, the conversation '
                     r'(?P<after>closed|still open), generation \d+$')
# dbg travel (engine/aga/src/aw_scene.c travel_command): the open menu, a row of it, the ride's end, a refusal
TRAVEL_OPEN = re.compile(r'^travel: open: (?P<kind>Travel|Silt Strider): (?P<who>.*), (?P<n>\d+) destinations?, gold '
                         r'(?P<gold>-?\d+), row (?P<row>\d+) selected')
TRAVEL_ROW = re.compile(r'^travel: row (?P<row>\d+): "(?P<label>[^"]*)" \(map (?P<map>[^)]*)\), (?P<price>\d+) gold, '
                        r'(?P<hours>\d+) hours?$')
TRAVEL_DONE = re.compile(r'^travel: ride: done: "(?P<label>[^"]*)" \(map (?P<map>[^)]*)\), (?P<paid>\d+) gold paid, '
                         r'(?P<hours>\d+) hours?: the arrival loads$')
TRAVEL_FAILED = re.compile(r'^travel: \S+: FAILED: ')
# the travel menu's open (engine/aga/src/aw_scene.c travel_use): the followers who come along and the first row's fare
# for them all (aw_travel_rules.c AW_TravelFare: the first follower rides free, each after it pays the price again)
TRAVEL_ALONG = re.compile(r'^Travel: (?P<n>\d+) follower\(s\) along; fare of row 1: (?P<fare>\d+) gold\.$')
# the player's gold read by the console (player->getitemcount gold_001, engine/aga/src/aw_mwhost.c console_item)
GOLD_READ = re.compile(r'^getitemcount gold_001 -> (?P<gold>-?\d+)$', re.I)


def talk_paid(want, lines, what='its row takes'):
    """A talk's payment read in the player's own purse (spec 'paid': the gold a row of the conversation takes, e.g.
    Yngling Half-Troll's 2000, or 'bribes': the gold the stage's own Persuasion tries took, e.g. Orvas Dren's; the
    coordinator's decision of 2026-12-20: the trade's sums are the release criterion of v0.0.75, so a payment is checked
    exact, never against a floor): the purse read by getitemcount before the conversation's first answer (an
    Autodialogue OK line with its topic and INFO entry, or a Persuasion try line, which comes before the topics it opens)
    and after its last answer (Goodbye's OK line, which names no topic, may come after the read) fell by exactly WANT
    (WHAT: what takes it), apart from the Event line. (problem, words): problem None when it holds, words the purse's
    figures for the pass."""
    at = [i for i, t in enumerate(lines) if AD_OK.match(t) and AD_OK.match(t).group('topic') is not None]
    tried = [i for i, t in enumerate(lines) if AD_TRY.match(t)]
    first = min(at[:1] + tried[:1]) if at else None
    reads = [(i, int(r.group('gold'))) for i, r in ((i, GOLD_READ.match(t)) for i, t in enumerate(lines)) if r]
    before = [g for i, g in reads if at and i < first]
    after = [g for i, g in reads if at and i > at[-1]]
    if not before or not after:
        return ('the player\'s purse is not read before and after the conversation (player->getitemcount gold_001), so '
                'the %d gold %s is not checked apart from the Event line' % (want, what)), ''
    if before[-1] - after[0] != want:
        return ('the player\'s purse fell by %d gold (getitemcount %d -> %d), not by the %d %s' % (
            before[-1] - after[0], before[-1], after[0], want, what)), ''
    return None, '; the purse %d -> %d, exactly the %d paid' % (before[-1], after[0], want)


# the town table's menu (a silt strider's old fixed list, BALMORA-STRIDER-TOWN-TABLE-ONLY-75): its rows and its ride, no
# fare and no hours (engine/aga/src/aw_scene.c travel_command)
TRAVEL_TOWN_ROW = re.compile(r'^travel: row (?P<row>\d+): "(?P<label>[^"]*)" \(silt strider\)$')
TRAVEL_TOWN_DONE = re.compile(r'^travel: ride: done: "(?P<label>[^"]*)" \(silt strider\): the arrival loads$')
# dbg barter (engine/aga/src/aw_barter_rules.c AW_BarterBuy, DBG-BARTER-BUY-BY-SCRIPT-75): a purchase's end, the ware's
# record id in lower case, the count bought, the speaker, the gold paid, the purses and the count carried before and
# after; and every refusal or failure of the word
BUY_DONE = re.compile(r'^barter: buy: done: (?P<n>\d+) (?P<id>.+?) \("(?P<name>[^"]*)"\) from (?P<who>.*) \(reference '
                      r'(?P<ref>\d+)\) for (?P<paid>\d+) gold \((?P<each>[^)]*)\), gold (?P<g0>-?\d+) -> (?P<g1>-?\d+), '
                      r'carried (?P<c0>-?\d+) -> (?P<c1>-?\d+), the merchant\'s gold (?P<m0>-?\d+) -> (?P<m1>-?\d+); the '
                      r'Barter page closed$')
BUY_FAILED = re.compile(r'^barter: (?:(?:buy|close): )?(?:REFUSED|FAILED): ')
# The Barter page's lines print the merchant's shown name (the record's FNAM), while a stage's 'speaker' is the record
# id that waitfor alive and the merchant tables take. QUEST-VERDICT-MERCHANT-ID-AS-NAME-75: the buy and sell stages
# compared the two as one word, so rung 71's purchase from miun_gei, whom the page names Miun-Gei, would have failed
# its verdict after a good trade; found in the source of v0.0.75-dev12 beside Morrowind.esm, before any run, and
# hidden from the tests because their model built the name from the id. Here every merchant of the ladder whose shown
# name is not his id (all of the ladder's speakers were compared with the three masters on 2026-12-21); a new one
# belongs here too.
SHOWN_NAMES = {'miun_gei': 'Miun-Gei', 'craeita jullalian': 'Craetia Jullalian'}


def shown_name(speaker):
    """The name the game shows for the record id SPEAKER: SHOWN_NAMES' row, else the id itself."""
    return SHOWN_NAMES.get(speaker.casefold(), speaker)


# dbg door security's line for the lock under the crosshair (engine/aga/src/aw_security.c AW_SecurityCommand: its kind
# "hinged door" or "load door", the reference, the name, the lock in force and the master's, then what holds it: a key
# alone, the opening's story, a trap, an owner or a faction)
SECURITY_LOCK = re.compile(r'^Security: (?:hinged |load )?door (\d+) "[^"]*": lock (\d+) \(data (\d+)\)(?:, .*)?$')
# its trap (", trapped: SPELL", the spell's record id, before an owner or a faction)
SECURITY_TRAP = re.compile(r', trapped: (?P<spell>[^,\s]+)')
# aw_placed crime's status (engine/aga/src/aw_crime.c status): the last crime, the player's place then, and each
# witness's name, place, distance, sight and awareness roll
CRIME_LAST = re.compile(r'^Last crime: ')
CRIME_ROW = re.compile(r'^(?:the player at -?\d+ -?\d+ -?\d+|.+ at -?\d+ -?\d+ -?\d+: \d+ units, sight (?:yes|no), .*)$')


def crime_lines(said):
    """The last crime's lines among SAID (aw_placed crime's status): its 'Last crime:' line and the rows after it (the
    player's place, each witness), stripped; none when no crime was read."""
    said = [t.strip() for t in said]
    last = [i for i, t in enumerate(said) if CRIME_LAST.match(t)]
    if not last:
        return []
    out = [said[last[-1]]]
    for t in said[last[-1] + 1:]:
        if not CRIME_ROW.match(t):
            break
        out.append(t)
    return out
# dbg barter sell (aw_barter_rules.c AW_BarterSell, DBG-BARTER-SELL-BY-SCRIPT-75): a sale's end, the thing's record id in
# lower case (spaces kept: "iron dagger"), the count sold, the speaker, the gold received, the purses and the count
# carried before and after; and every refusal or failure of the word
SELL_DONE = re.compile(r'^barter: sell: done: (?P<n>\d+) (?P<id>.+?) \("(?P<name>[^"]*)"\) to (?P<who>.*) \(reference '
                       r'(?P<ref>\d+)\) for (?P<paid>\d+) gold \((?P<each>[^)]*)\), gold (?P<g0>-?\d+) -> (?P<g1>-?\d+), '
                       r'carried (?P<c0>-?\d+) -> (?P<c1>-?\d+), the merchant\'s gold (?P<m0>-?\d+) -> (?P<m1>-?\d+); the '
                       r'Barter page closed$')
SELL_FAILED = re.compile(r'^barter: (?:(?:sell|close): )?(?:REFUSED|FAILED): ')
# dbg inventory use / equip and dbg magic select (engine/aga/src/aw_winkeys_rules.c, DBG-WINDOW-KEYS-75): the end of a
# use or an equip by the inventory window's own keys (the count, the record id in lower case, its name, its row, the
# count carried or worn before and after, the window's own line), of a selection by the Magic window's; and every
# refusal or failure of the words
USE_DONE = re.compile(r'^inventory: (?P<how>use|equip): done: (?P<n>\d+) (?P<id>.+?) \("(?P<name>[^"]*)"\) with the '
                      r'inventory window\'s own keys \(row (?P<row>\d+) of (?P<rows>\d+), All; (?P<key>[^)]*)\), '
                      r'(?P<what>carried|worn) (?P<c0>-?\d+) -> (?P<c1>-?\d+); (?:the window said "(?P<said>[^"]*)"|the '
                      r'scroll was cast); the inventory window closed$')
SELECT_DONE = re.compile(r'^magic: select: done: (?P<id>\S+) \("(?P<name>[^"]*)"\), (?P<kind>a magic item|a spell|a '
                         r'power), with the Magic window\'s own keys \(row (?P<row>\d+) of (?P<rows>\d+); Enter\); the '
                         r'window says "(?P<said>.*)"; the Magic window closed$')
WINDOW_FAILED = re.compile(r'^(?:inventory: (?:use|equip)|magic: select|winkeys): (?:REFUSED|FAILED): ')
# rung 75 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): a spell's effects on the player read from the console (engine/aga/src/
# aw_mwhost.c console_spells, the original's GetSpellEffects: 1 while an effect of the spell is active), a script's
# message box and the button pressed in it (dbg events on box, aw_events.c), and dbg inventory repair's own lines
# (aw_repairall_rules.c: its start, each try, its end)
SPELL_READ = re.compile(r'^GetSpellEffects (?P<spell>.+) -> (?P<n>-?\d+)$', re.I)
BOX_SHOWN = re.compile(r'^Event: Message box \(by (?P<by>[^;]*); buttons (?P<n>\d+): (?P<labels>.*?); at ')
BOX_PRESSED = re.compile(r'^Event: Message box button \(by (?P<by>[^;]*); pressed (?P<k>\d+) of (?P<n>\d+): '
                         r'\[(?P<label>[^\]]*)\]; at ')
REPAIR_START = re.compile(r'^inventory: repair: start: (?P<damaged>\d+) damaged \((?P<where>[^)]*)\); tools (?P<tools>.*); '
                          r'Armorer (?P<armorer>\d+\+[0-9.]+)$')
REPAIR_DONE = re.compile(r'^inventory: repair: done: (?P<how>all full|out of tools): (?P<rest>.*)$')
REPAIR_FAILED = re.compile(r'^inventory: repair: (?:REFUSED|FAILED): ')
CONDITION_READ = re.compile(r'^Condition: (?P<slot>\S+) (?P<id>.+) (?P<now>\d+)/(?P<full>\d+)$')
# rung 76 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): a switch's use that set scripted movers going (engine/aga/src/aw_interact.c,
# AW_IX_LEVER: the movers away from their start after the use and before it)
LEVER_MOVED = re.compile(r'^interact: done: lever moved: (?P<id>\S+) \(scripted movers away from their start: (?P<now>\d+), '
                         r'were (?P<was>\d+)\)')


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
        self.opened = False   # the last leg was opened by its road (road_leg), its own words not said yet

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
                    if stage.opened and stage.legs[-1][0] == int(lg.group('n')):
                        stage.legs[-1][1] = mk.group('what')     # the leg its road opened
                    else:
                        stage.legs.append([int(lg.group('n')), mk.group('what'), [], []])
                    stage.opened = False
            elif stage and s.state == 'completed' and not s.handler and s.text.startswith('dbg goto waypoint ') \
                    and not stage.opened:
                nxt = road_leg(stage)
                if nxt:       # with the lines the walk printed before its step's line, after the last leg's last step
                    before = stage.legs[-1]
                    over = before[3][-1].no
                    own = [x for x in before[2] if x[0] > over]
                    before[2] = [x for x in before[2] if x[0] <= over]
                    stage.legs.append([nxt[0], 'leg %d of %d, the road %s of the library' % (
                        nxt + (s.text.split()[3],)), own, []])
                    stage.opened = True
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


def step_output(stage, commands):
    """[(index, lines)]: each completed main step of STAGE whose text is one of COMMANDS, with the lines printed between
    the step line before it and its own (a command prints, then its step line says it completed)."""
    out, since = [], []
    for no, t in stage.lines:
        m = STEP.match(t)
        if not m:
            since.append(t)
            continue
        s = Step(no, m)
        if s.state == 'completed' and not s.handler and s.text in commands:
            out.append((no, since))
        since = []
    return out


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


def step_answers(stage, text, rx):
    """[(step, match)] for each completed step of STAGE whose text is TEXT: MATCH the last line matching RX that the step
    printed (a command prints its lines before its own step line, so they lie between the step before it and it), None
    when it printed none."""
    rx = re.compile(rx) if isinstance(rx, str) else rx
    nos = sorted(s.no for s in stage.steps)
    out = []
    for s in stage.steps:
        if s.text != text or s.state != 'completed':
            continue
        before = max([n for n in nos if n < s.no], default=stage.first)
        hit = [m for no, t in stage.lines if before < no < s.no for m in (rx.match(t),) if m]
        out.append((s, hit[-1] if hit else None))
    return out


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
        self.trained = []      # (stage, the skill trained and how far): the skills trained in play (train stages)
        self.gyms = []         # (stage, what the gym set): the character levelled in the stats gym (gym stages)
        self.levelups = []     # (stage, level, rests woken first): the level-ups played (levelup stages)
        self.fights = []       # (stage, foes fought, foes): the fights played (fight stages)
        self.casts = []        # (stage, item): the magic items the player used (cast stages)
        self.rides = []        # (stage, destination, gold paid): the rides by a speaker's Travel service (travel stages)
        self.purchases = []    # (stage, what was bought, speaker, gold paid): the purchases on a Barter page (buy stages)
        self.sales = []        # (stage, what was sold, speaker, gold received): the sales on a Barter page (sell stages)
        self.lessons = []      # (stage, lessons, skill, from, to, trainer, gold paid): paid training (paidtrain stages)
        self.persuasions = []  # (stage, step, disposition from, to, tries, bribe gold): the Persuasion window's tries
        self.taunts = []       # (stage, speaker, conversations, tries, successes, disposition from, to): taunt stages
        self.loads = []        # (stage, load, Strength): the load read against Strength x 5 (kept stages, spec 'load')
        self.swims = []        # (stage, healing %, in reach, fought): a road stage's swim (spec 'water')
        self.traps = []        # (stage, spell, door, key, lock read, health before, after): a road's trap (spec 'trap')
        self.rearmed = []      # (stage, the weapon): the weapon put back in hand after a magic item's cast (cast stages)
        self.uses = []         # (stage, what was used or put on): by the inventory window's own keys (use stages)
        self.unneeded = []     # (stage, the need it waits for): stages played only on a need the run never read
        self.hours = []        # (stage, rests or waits, rest or wait, the hour the last ended at, the clock reached)
        self.escorts = []      # (stage, follower, legs, crossings, lowest health, farthest at a leg's end, deepest, a ride)
        self.intervened = []   # (stage, rung, shortcut, fault): rungs held only by a declared intervention
        self.windows = []      # (stage, the choices): the character windows played (chargen stages)
        self.sheets = []       # (stage, the sheet's words): the character's sheet read (start stages, spec 'sheet')
        self.blessings = []    # (stage, the blessing, what was paid: "35 gold", "1 misc_soulgem_petty") (bless stages)
        self.repairs = []      # (stage, the repair's outcome): the gear repaired with the tools carried (repair stages)
        self.counts = {}       # item -> the count a take stage's counted takes left (spec 'counted'; a road's 'drink')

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

    @staticmethod
    def needs(spec):
        """The capability a stage's bypass stands in for (its optional key 'needs'), as the result line shows it."""
        return 'needs: %s' % (spec.get('needs') or 'no capability named')

    @staticmethod
    def lane_held(what, where):
        """MSQ-ASSISTED-LANE-75: the words of an intervention the assisted lane made where the walk is played (WHAT the
        legs or runs it teleported, WHERE the walk they belong to), shown in the stage's line and the result line."""
        return '%s teleport-assisted in the assisted lane (dbg lane assisted) where the walk is played (%s)' % (
            what, where)

    def approach(self, spec, st, done, detail):
        """Rung 2 of a stage reached by the goto or interact run whose done line DONE (an ix_lines row) DETAIL shows:
        yes when the run walked, INTERVENED by teleport when it teleported (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75)."""
        if done and done[4] == 'teleport-assisted':
            return self.by_intervention(2, st.id, {'shortcut': 'teleport', 'fault': self.needs(spec),
                                                   'what': 'the approach teleported, route %s' % done[5]}, detail)
        self.yes(2, st.id, detail)

    def bypasses(self):
        """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: after the rungs, everything the run went through that stood in for the
        player and no rung has named yet, by stage: a goto or interact run that teleported (rung 2), and each completed
        step that ran a bypass of tools/macro_library.py BYPASSES (by the macro checker's own SHORTCUT_RULES; the
        teleport of goto, interact and autodialogue id by their done lines instead, a walk that got there is no
        teleport; rung 0 in the start stage, else outside a rung). Each makes the result INTERVENED."""
        import macro_library   # the checker's own rules (imported here: macro_library reads this module)
        specs = {s['id']: s for s in self.quest['stages']}
        held = {(stage, shortcut) for stage, _, shortcut, _ in self.intervened}
        steps = sorted(((s, st) for st in self.run['stages'] for s in st.steps if s.state == 'completed'),
                       key=lambda x: x[0].no)
        found = macro_library.line_shortcuts([s.text for s, _ in steps])
        for st in self.run['stages']:
            spec = specs.get(st.id, {})
            flown = [d for d in ix_lines(texts(st)) if d[4] == 'teleport-assisted']
            if flown and (st.id, 'teleport') not in held:
                held.add((st.id, 'teleport'))
                self.by_intervention(2, st.id, {'shortcut': 'teleport', 'fault': self.needs(spec),
                                                'what': '%d goto or interact run%s teleported' % (
                                                    len(flown), '' if len(flown) == 1 else 's')}, flown[-1][6])
        walker = re.compile(r'^(dbg (goto|interact)|aw_goto(_use)?|(dbg |aw_)autodialogue id)\b', re.I)
        for (s, st), shortcuts in zip(steps, found):
            if specs.get(st.id, {}).get('kind') == 'gym':
                continue        # the gym's visit and its levels: the gym stage names them (Verdict.stage_gym)
            for sc in sorted(shortcuts):
                if sc not in macro_library.BYPASSES or (sc == 'teleport' and walker.match(s.text)) or \
                        (st.id, sc) in held:
                    continue
                held.add((st.id, sc))
                spec = specs.get(st.id, {})
                self.by_intervention(0 if spec.get('kind') == 'start' else None, st.id,
                                     {'shortcut': sc, 'fault': self.needs(spec), 'what': s.shown()},
                                     'a step that stands in for the player')

    def judge(self):
        if self.run['refused'] is not None:
            self.no(0, 'start', 'the script was refused: %s' % self.run['refused'])
            return self
        stages = {s.id: s for s in self.run['stages']}
        failure = self.run['failure']
        for spec in self.quest['stages']:
            st = stages.get(spec['id'])
            if st is None and spec.get('when') and self.unneeded_here(spec):
                continue       # a stage played only on a need its run never read (spec 'when'): passed over, named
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
            self.no(None, failure[0], 'step failed: %s%s' % (failure[1].shown(), self.interrupted(failure[1], True)))
        if self.fail is None and self.run['done'] is None:
            self.no(None, self.run['stages'][-1].id if self.run['stages'] else 'start',
                    'the run did not end (no "dbgscript ... done" line)')
        if self.fail is None and self.run['done'][0] != 'completed':
            self.no(None, self.run['stages'][-1].id if self.run['stages'] else 'start',
                    'dbgscript done: %s %s' % self.run['done'])
        if self.fail is None:
            self.bypasses()
        return self

    def unneeded_here(self, spec):
        """A stage outside the ladder that the macro plays only on a need it reads first (spec 'when': (a pattern of
        the line that shows the need, its words), such as a disease read after a fight, its cure bought and drunk only
        then): True, and the stage named among those not needed, when the run never started it, no line of the run
        shows the need, and the run went on past it (a later stage started); a need read and the stage not started
        stays a failure (the caller's 'the stage never started')."""
        rx, words = spec['when']
        if any(re.search(rx, t) for s in self.run['stages'] for t in texts(s)):
            return False
        order = [s['id'] for s in self.quest['stages']]
        later = order[order.index(spec['id']) + 1:]
        if not any(s.id in later for s in self.run['stages']):
            return False
        self.unneeded.append((spec['id'], words))
        return True

    def interrupted(self, step, deaths_only=False):
        """The event whose handler stopped STEP, if one did. MACRO-DEATH-CHECK-BEFORE-BOX-76 (since v0.0.76): for a
        death the run has no answer for, what the handler's own step lines after its event line read of the death box
        (quests/main/stop_on_event waits for it, at most 30 s: the game draws it once the death animation has run,
        engine/aga/src/aw_view.c death_seconds): "died, the death box up" (its buttons from the screen report), "died,
        the death box did not appear within N s" (the wait timed out; the screen it read: "menu" with no save to load)
        or "died, the screen read with no wait for the death box" (as on v0.0.76-dev3, whose handler asserted 1.2 s
        after the death and read "screen game, in play" while the box came later). DEATHS_ONLY (the judge's own line
        for a failed step no stage decided): nothing unless a death's handler stopped STEP, so every other such line
        stays as it was."""
        if not step.detail.startswith('handler '):
            return ''
        events = [(no, event, handler) for no, event, handler, sid in self.run['events'] if no < step.no]
        if deaths_only and not (events and events[-1][1] == 'death' and 'stop_on_event' in events[-1][2]):
            return ''
        if events and 'stop_on_event' not in events[-1][2]:   # an answer the run has, which did not complete
            return ': interrupted by %s, whose handler %s did not complete' % events[-1][1:]
        why = ': interrupted by %s, which the run has no answer for' % (events[-1][1] if events else 'an event')
        if not events or events[-1][1] != 'death':
            return why
        ended, waited, buttons = None, False, []
        for t in [t for st in self.run['stages'] for no, t in st.lines if events[-1][0] < no < step.no]:
            m = STEP.match(t)
            if m and '.on-death-' in m.group('batch'):
                s = Step(0, m)
                waited = waited or s.text.startswith('waitfor screen death')
                if s.failed():
                    ended = s     # the handler stops at its first step that does not complete (aw_exec.c)
            b = re.match(r'^aw-screen \d+ \{"r":"target","win":"death","kind":"button","id":"button:([^"]+)"', t)
            if b:
                buttons.append(b.group(1))
        if ended is None:
            return why
        seen = re.search(r'\bscreen ([^\s,)]+)', ended.detail)
        screen = seen.group(1) if seen else 'not read'
        if ended.text.startswith('waitfor screen death'):
            wait = re.search(r' timeout ([0-9.]+)$', ended.text)
            return why + ': died, the death box did not appear within %s s (screen %s)' % (
                wait.group(1) if wait else '60', screen)
        if screen == 'death':
            return why + ': died, the death box up%s' % (' (buttons %s)' % ', '.join(buttons) if buttons else '')
        if waited:
            return why + ': died, the death box came and was gone at the report (screen %s)' % screen
        return why + ': died, the screen read with no wait for the death box (screen %s)' % screen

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
        sheet = ''
        if spec.get('sheet'):
            problem, sheet = self.sheet_read(spec['sheet'], st, loaded[0].no if loaded else None,
                                             [s for s in st.steps if loaded and s.no > loaded[0].no])
            if problem:
                return self.no(0, st.id, problem)
            self.sheets.append((st.id, sheet))
            sheet = '; the sheet read first: ' + sheet
        got = [t for t in texts(st) if any(re.search(rx, t) for rx, _ in spec.get('lines', ()))]
        self.yes(0, st.id, '; '.join(got[:1] + [s.shown() for s in st.steps if s.text.startswith('assert ')]) + sheet +
                 ' (the master: %s)' % spec['master'])

    @staticmethod
    def sheet_read(sheet, st, since, rest):
        """Spec 'sheet' of a start stage (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 73, the coordinator's decision of
        2026-12-20: the real character measured, not modelled): dbg levelup is the first step after the load (REST: the
        stage's steps after the load's step line SINCE), completed, and its own lines (those between the load's step
        line and its own) hold the level line (the level and the 10-point counter, engine/aga/src/aw_levelup.c status)
        and a row for each of the class's major skills read as major and each minor one as minor (the class record's,
        spec 'major' and 'minor'). (the words of the first that does not hold or None, the sheet's words: the level
        line, then each skill's value)."""
        if not rest or rest[0].text != 'dbg levelup' or rest[0].state != 'completed':
            return ('the character\'s sheet is not the first read after the load (dbg levelup first, completed; the '
                    'first step after the load: %s)' % (rest[0].shown() if rest else 'none'), '')
        said = [t for no, t in st.lines if since < no < rest[0].no]
        level = [t for t in said if LEVEL_ROW.match(t)]
        if not level:
            return 'no level line in the sheet read (dbg levelup: "Level N, level progress P/10")', ''
        rows = {}
        for m in (SKILL_ROW.match(t) for t in said):
            if m and m.group('skill') not in rows:   # the first read: the sheet as the rung found it
                rows[m.group('skill')] = (int(m.group('value')), m.group(4))
        words = []
        for place in ('major', 'minor'):
            for skill in sheet[place]:
                if skill not in rows:
                    return 'no row for the %s skill %s in the sheet read (dbg levelup)' % (place, skill), ''
                if rows[skill][1] != place:
                    return 'the sheet reads %s as %s, not the %s class\'s %s skill it is' % (
                        skill, rows[skill][1], sheet['class'], place), ''
            words.append('%s %s' % (place, ', '.join('%s %d' % (s, rows[s][0]) for s in sheet[place])))
        return None, '%s; %s' % (level[0].split(' (')[0], '; '.join(words))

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
                              'lane': lane_of(last[6]) if last else 'honest',
                              'route': last[5] if last else '', 'seconds': round(sum(s.secs for s in steps), 1),
                              'tries': sum(1 for s in steps if s.text.startswith(('dbg goto ', 'dbg interact '))
                                           and s.text.split()[2] not in ('status', 'stop') and s.state != 'skipped'),
                              'fights': sum(1 for s in steps if s.text.startswith('dbg fightallhostiles')
                                            and s.state != 'skipped')})
        # spec 'load' (rung 68's swim): the load read before the stage's first leg (its lines) against Strength x 5; a
        # load over it is named first, also where a leg then failed on it, and a road with no read fails by name
        if spec.get('load'):
            problem, read = self.load_read(spec, st)
            if problem and (failed is None or read):
                return self.no(2, st.id, problem)
            if read:
                self.loads.append((st.id,) + read)
        # spec 'water' (rung 69's swims, the coordinator's combat answer of 2026-12-20): before the stage's first leg, in
        # its own lines, the weapon readied and the automatic healing on; a missing one is named first, as the load is
        if spec.get('water'):
            answer = [w for rx, w in (
                (READY_WEAPON, 'the weapon readied (dbg ready weapon: "dbg ready: weapon: OK")'),
                (AUTOHEAL_ON, 'the automatic healing on (dbg autoheal: "dbg autoheal: on: at or below N %")'))
                if not any(rx.match(t) for t in texts(st))]
            if answer:
                return self.no(2, st.id, 'no line before the swim for %s' % ' and '.join(answer))
        # spec 'drink' (the Ministry of Truth's ascent, QUEST-VERDICT-POTIONS-ASSUME-EMPTY-75): the potion drunk one fewer
        # than the take stage before left (drink_read); a drink that went wrong is named first, also where a later step
        # failed; with no drink line, a failed step before it says why
        drunk = ''
        if spec.get('drink'):
            problem, drunk = self.drink_read(spec['drink'], st)
            if problem and (failed is None or drunk):
                return self.no(2, st.id, problem)
            drunk = '; ' + drunk if not problem else ''
        if failed is not None:
            # an escort's follower dead, left behind or out of the scene: the escort fails there, named first
            for n, what, lines, steps in st.legs if spec.get('follower') else ():
                fault = self.escort_faults(spec['follower'], n, [t for _, t in lines])
                if fault:
                    return self.no(2, st.id, 'leg %d of %d: step failed: %s%s; %s' % (
                        n, spec['legs'], failed.shown(), self.interrupted(failed), fault))
            leg = st.legs[-1] if st.legs else None
            dones = ix_lines([t for _, t in leg[2]]) if leg else []
            return self.no(2, st.id, '%sstep failed: %s%s; the last done line: %s' % (
                'leg %d of %d: ' % (leg[0], spec['legs']) if leg else '', failed.shown(), self.interrupted(failed),
                dones[-1][6] if dones else 'none'))
        # a leg ends at its target reached, through a load door used, or at a hinged door opened on the way; a leg of
        # spec 'levers' (leg -> the switch's reference) at its switch used (lever_legs)
        mine = self.legs[first:]
        levers = spec.get('levers') or {}
        bad = [lg for lg in mine if lg['outcome'] not in ('reached', 'door used', 'door opened') and not (
            lg['leg'] in levers and lg['outcome'] == 'lever moved')]
        if len(st.legs) != spec['legs'] or bad:
            return self.no(2, st.id, '%d of %d legs%s' % (len(st.legs), spec['legs'], ''.join(
                '; leg %d ended %s' % (lg['leg'], lg['outcome']) for lg in bad)))
        problem, pulled = self.lever_legs(levers, st, spec['legs'])
        if problem:
            return self.no(2, st.id, problem)
        # a played walk (walk_from: the first leg that must be walked, never teleported): every leg from it on.
        # MSQ-ASSISTED-LANE-75: a teleported leg whose own done line says the assisted lane (dbg lane assisted: the
        # walk or flight stopped and the lane took the teleport) holds the road below only as an intervention that names
        # it, so the quick pass goes on to the rungs after it; in the honest lane (and a tp the macro asked for) it
        # still fails here. Up to the lane's first runs on v0.0.75-dev12 every such leg failed, whatever the lane,
        # and a stopped Ministry ascent read FAIL in the very pass meant to reach the rungs after it.
        walk = spec.get('walk_from')
        flown = [lg['leg'] for lg in mine if walk and lg['leg'] >= walk and lg['kind'] == 'teleport-assisted'
                 and lg['lane'] != 'assisted']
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
        # an escort (spec 'follower'): the follower judged on every leg (escort)
        if spec.get('follower'):
            fault = self.escort(spec, st.id, [
                (n, [t for _, t in lines], (lg['outcome'] == 'door used') + sum(1 for _, t in lines if BORDER.match(t)))
                for (n, what, lines, steps), lg in zip(st.legs, mine)])
            if fault:
                return self.no(2, st.id, fault)
        # spec 'water': the creatures placed in reach of the swim (tools/walk_route.py's SWIM lines, reference -> id) and
        # every fight on the stage's legs (dbg fightallhostiles' enemy lines), logged in the stage's line and the result
        # line; a fight is never required (the lists may give nothing, or nothing that attacks)
        swum = ''
        if spec.get('water'):
            fought = []
            for n, what, lines, steps in st.legs:
                for _, t in lines:
                    m = ENEMY.match(t)
                    if m and (m.group('name'), m.group('ref'), n) not in fought:
                        fought.append((m.group('name'), m.group('ref'), n))
            heal = [m for m in (AUTOHEAL_ON.match(t) for t in texts(st)) if m][-1].group('pct')
            reach = ', '.join('%s %d' % (i, r) for r, i in sorted(spec['water'].items()))
            fights = ', '.join('%s (reference %s, leg %d)' % f for f in fought) if fought else 'none attacked'
            self.swims.append((st.id, heal, reach, fights))
            swum = '; the swim: the weapon readied, the healing on at %s %%, in reach %s; fought: %s' % (
                heal, reach, fights)
        # spec 'trap' (rung 72's palace door, the coordinator's watch point of 2026-12-20): the trap read armed before the
        # door's use and the player's health read on both sides of it, no lower after (trap_met)
        if spec.get('trap'):
            problem, trap = self.trap_met(spec['trap'], st)
            if problem:
                return self.no(2, st.id, problem)
            self.traps.append(trap)
            swum += '; the trap %s on door %d read armed (lock %d), the health %g before the use and %g after: ' \
                    'disarmed by %s' % (trap[1], trap[2], trap[4], trap[5], trap[6], trap[3])
        kinds = {}
        for lg in mine:
            kinds[lg['kind']] = kinds.get(lg['kind'], 0) + 1
        seen = [lg for lg in mine if lg['scene']]
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a teleported leg (before walk_from: after it the leg fails above, but in
        # the assisted lane) holds the road only as an intervention, by the capability the stage names; the assisted
        # lane's legs where the walk is played are named in it (lane_held, MSQ-ASSISTED-LANE-75)
        played = [lg['leg'] for lg in mine if lg['kind'] == 'teleport-assisted' and walk and lg['leg'] >= walk]
        teleported = [lg['leg'] for lg in mine if lg['kind'] == 'teleport-assisted' and lg['leg'] not in played]
        lane = self.lane_held('leg%s %s' % ('s' if len(played) > 1 else '', ', '.join(map(str, played))),
                              'legs %d to %d' % (walk, spec['legs'])) if played else ''
        held = self.yes if not (teleported or played) else lambda rung, stage, detail: self.by_intervention(
            rung, stage, {'shortcut': 'teleport', 'fault': '; '.join(w for w in (lane, self.needs(spec)) if w),
                          'what': '; '.join(w for w in ('leg%s %s teleported' % (
                              's' if len(teleported) > 1 else '', ', '.join(map(str, teleported)))
                              if teleported else '', lane) if w)}, detail)
        held(2, st.id, '%d legs: %s%s%s%s%s' % (len(mine), ', '.join(
            '%d %s' % (v, k) for k, v in sorted(kinds.items())), '; fought on the walk: %s' % ', '.join(
            '%s (reference %s)' % (nm, r) for r, nm in met) if met else '',
            '; no fight, none of the place\'s %d spared actors dead' % len(spared) if spared else '', ''.join(
            '; leg %d: the door used, seen by the scene after its use said nothing happened (%s)' % (
                lg['leg'], lg['scene']) for lg in seen), swum + pulled + drunk))

    @staticmethod
    def lever_legs(levers, st, of):
        """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 76's gate: the legs of spec 'levers' (leg -> the switch's reference)
        use a switch whose script moves something (Ghostgate's ex_gg_gateswitch_01 and _02, their scripts GG_OpenGate1
        and GG_OpenGate2: the portcullis rises 70 units a second for 3 s, stays up, and is down again 21 s after the
        press): the leg's interact start line names the switch's reference, and its done line says the use set
        scripted movers going (interact: done: lever moved: ID (scripted movers away from their start: N, were M), N
        above M; aw_interact.c, AW_IX_LEVER). The way through what it opened is the next leg's, reached or not.
        (problem, words for the stage's line): problem '' when every one holds."""
        said, rows = {n: [t for _, t in lines] for n, _, lines, _ in st.legs}, []
        for n, ref in sorted(levers.items()):
            lines = said.get(n, [])
            start = [t for t in lines if t.startswith('interact: start: ') and ', reference %d,' % ref in t]
            moved = [m for m in (LEVER_MOVED.match(t) for t in lines) if m]
            if not start:
                return 'leg %d of %d: no use of the switch %d (no interact start line naming it)' % (n, of, ref), ''
            if not moved or int(moved[-1].group('now')) <= int(moved[-1].group('was')):
                return 'leg %d of %d: the switch %d used, but nothing its script moves left its start (%s)' % (
                    n, of, ref, moved[-1].group(0) if moved else 'no lever moved line'), ''
            rows.append('leg %d the switch %d used: %s' % (n, ref, moved[-1].group(0)))
        return '', ''.join('; %s' % r for r in rows)

    @staticmethod
    def trap_met(trap, st):
        """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 72: a trapped door opened with its key (spec 'trap': 'ref' the door,
        'spell' its trap, 'key' the key carried). A key that opens a lock disarms its trap (engine/aga/src/aw_hinged_door.c
        lock_rule; OpenMW door.cpp: using a key disarms the trap), so the use costs no health. Judged on the stage's lines:
        dbg door security's line for the door before its first use (interact: start), its trap SPELL (read armed: a
        trap gone before the use proves nothing); the player's health read by the console (player->gethealth: "gethealth
        -> N") before the first use and after the last; the first read after no lower than the last before. (problem,
        (stage, spell, door, key, lock read, health before, after)): problem None when it holds; unmeasured is
        unverified, never a pass."""
        lines, ref = texts(st), trap['ref']
        uses = [i for i, t in enumerate(lines) if t.startswith('interact: start: ') and ', reference %d,' % ref in t]
        if not uses:
            return 'no use of door %d (no interact start line for it)' % ref, None
        read = None
        for t in lines[:uses[0]]:
            m = SECURITY_LOCK.match(t)
            if m and int(m.group(1)) == ref:
                read = (int(m.group(2)), SECURITY_TRAP.search(t), t)
        if read is None:
            return 'no read of door %d\'s trap before its use (dbg door security with the door in focus; unmeasured ' \
                   'is unverified)' % ref, None
        if not read[1] or read[1].group('spell').casefold() != trap['spell'].casefold():
            return 'door %d read %s before its use, not with its trap %s, so the use proves nothing about it: %s' % (
                ref, 'with the trap %s' % read[1].group('spell') if read[1] else 'without a trap', trap['spell'],
                read[2]), None
        health = [[float(m.group('v')) for m in (CON_READ.match(t) for t in part) if m and m.group('fn') == 'gethealth']
                  for part in (lines[:uses[0]], lines[uses[-1]:])]
        if not health[0] or not health[1]:
            return 'no player->gethealth read %s door %d\'s use (unmeasured is unverified)' % (
                'before' if not health[0] else 'after', ref), None
        before, after = health[0][-1], health[1][0]
        if after < before:
            return 'the trap %s went off on door %d\'s use: health %g before, %g after (%s carried; a key that opens a ' \
                   'lock disarms its trap)' % (trap['spell'], ref, before, after, trap['key']), None
        return None, (st.id, trap['spell'], ref, trap['key'], read[0], before, after)

    @staticmethod
    def escort_faults(f, n, lines):
        """What ends an escort as the run stands, on leg N's LINES (spec 'follower' F: its record id 'id', reference
        'ref', 'dies' the journals its death sets): its death (dbg events death of its reference, or such a journal),
        left behind or not taken at a door or a map border, out of the player's scene (the console's "no such reference
        here" for it); '' when none. Never a rerun: the coordinator's rule of 2026-12-19."""
        who, dies = f['id'].casefold(), {q.casefold() for q in f.get('dies', ())}
        for t in lines:
            m = DIED.match(t)
            if m and int(m.group('ref')) == f['ref']:
                return '%s died on leg %d: %s; the escort fails as the run stands, never a rerun' % (f['id'], n, t)
            m = JOURNAL.match(t)
            if m and m.group('quest').casefold() in dies:
                return '%s died on leg %d (the journal its death sets): %s; the escort fails as the run stands, never ' \
                       'a rerun' % (f['id'], n, t)
            m = FOLLOWER.match(t)
            if m and int(m.group('ref')) == f['ref'] and m.group('what').startswith(('left behind', 'not taken')):
                return '%s did not come along on leg %d: %s' % (f['id'], n, t)
            m = CON_GONE.match(t)
            if m and (m.group('who') or '').casefold() == who:
                return '%s not in the player\'s scene on leg %d (left behind): %s' % (f['id'], n, t)
        return ''

    def escort(self, spec, sid, legs, ride=False):
        """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 52 (the coordinator's decision of 2026-12-19: the game's way as it
        is, the escort failed with the fault named if the follower arrives under water or is left behind): the
        follower spec 'follower' judged on each of LEGS ([(n, lines, doors and map borders crossed)]): no fault of
        escort_faults; a "comes along" line for each door used and each map border walked over; its reads at the leg's
        end (the last of each in the leg): health above 0, its AI package a follow (3), its distance from the player;
        on a leg that crosses open water (spec 'water': the leg numbers) its height read on the way, never more than
        WATER_STEP under the sea's surface (under water it walks the sea bed: ACTOR-WATER-WALKING-NOT-APPLIED-75, its
        Water Walking, an ability of its record, not applied to an actor). '' when it held (recorded among the
        escorts; RIDE: a travel stage's ride, rung 56), else why the escort failed."""
        f = spec['follower']
        far, low, deep, crossed = 0.0, None, None, 0
        for n, lines, crossings in legs:
            fault = self.escort_faults(f, n, lines)
            if fault:
                return fault
            came = sum(1 for m in (FOLLOWER.match(t) for t in lines)
                       if m and int(m.group('ref')) == f['ref'] and m.group('what').startswith('comes along'))
            if came < crossings:
                return 'leg %d: %d door%s or map border%s crossed, %s came along %d time%s' % (
                    n, crossings, '' if crossings == 1 else 's', '' if crossings == 1 else 's', f['id'], came,
                    '' if came == 1 else 's')
            reads = {}
            for m in (CON_READ.match(t) for t in lines):
                if m:
                    reads.setdefault(m.group('fn'), []).append(float(m.group('v')))
            missing = [fn for fn in ('gethealth', 'getcurrentaipackage', 'getdistance') if fn not in reads]
            if missing:
                return 'leg %d: no read of %s at its end (%s)' % (n, f['id'], ', '.join(missing))
            health, package, dist = reads['gethealth'][-1], reads['getcurrentaipackage'][-1], reads['getdistance'][-1]
            if health <= 0:
                return '%s died on leg %d: gethealth -> %g; the escort fails as the run stands, never a rerun' % (
                    f['id'], n, health)
            if package != 3:
                return 'leg %d: %s no longer follows the player: getcurrentaipackage -> %g (3 is a follow)' % (
                    n, f['id'], package)
            if n in f.get('water', ()):
                zs = reads.get('getpos Z')
                if not zs:
                    return 'leg %d crosses open water: no getpos Z read of %s on the way (unmeasured is unverified)' % (
                        n, f['id'])
                if min(zs) < -WATER_STEP:
                    return 'leg %d: %s under water, its feet at %g, more than a step (%d) under the sea\'s surface (0): ' \
                           'ACTOR-WATER-WALKING-NOT-APPLIED-75 (its Water Walking, an ability of its record, not applied ' \
                           'to an actor: it walks the sea bed)' % (n, f['id'], min(zs), WATER_STEP)
                deep = min(zs) if deep is None else min(deep, min(zs))
            far, crossed = max(far, dist), crossed + crossings
            low = health if low is None else min(low, health)
        self.escorts.append((sid, f['id'], len(legs), crossed, low, far, deep, ride))
        return ''

    def stage_escorted(self, spec, st, failed):
        """An escort's end (rung 52: Sinnammu Mirpal brought to the great statue in Ald Daedroth's Inner Shrine): in the
        room the escort came to, the walk toward a place there with the follower (spec 'target', a reference), where the
        follower's own script ends the escort, sets the journal and opens its window by ForceGreeting. Rung 1 the room
        (spec 'map' asserted); 2 the follower read before the walk (escort: alive, following, in the scene; no fault of
        escort_faults in the whole stage) and the walk begun on foot (a goto start line; a done line that teleported is
        an INTERVENTION; the window may open before the walk's done line); 6 the follower's script run: the journal
        index spec 'journal' set after the walk began (its script sets it only in that room near that place, or at its
        follow's end, so the follower walked there with the player); 7 and 8 the journal and its notice; 3 the window its
        ForceGreeting opened (a completed waitfor screen dialogue after the journal line; none with spec 'window'
        False). Where a step failed, it decides the rung, after the rungs before it in that order."""
        f = spec['follower']
        rung, why = self.classify_escorted(spec, st, failed) if failed is not None else (None, '')
        if rung == 1:
            return self.no(1, st.id, why)
        where = completed(st, 'assert map ' + spec['map'])
        if not where:
            return self.no(1, st.id, 'no completed assert map %s (the room the escort ends in)' % spec['map'])
        self.yes(1, st.id, where[-1].shown())
        fault = self.escort_faults(f, 1, texts(st))
        if fault:
            return self.no(2, st.id, '%s%s' % (why + '; ' if why else '', fault))
        began = [(no, t) for no, t in st.lines if t.startswith('goto: start: ')]
        if rung == 2 or not began:
            return self.no(2, st.id, why or 'no goto start line (the walk toward reference %d)' % spec['target'])
        held = self.escort(spec, st.id, [(1, [t for no, t in st.lines if no < began[0][0]], 0)])
        if held:
            return self.no(2, st.id, held)
        walked = ix_lines([t for no, t in st.lines if no > began[0][0]], 'goto')
        self.approach(spec, st, walked[-1] if walked else None, '%s read before the walk: %s; %s; %s' % (
            f['id'], ', '.join(t for t in texts(st) if CON_READ.match(t)), began[0][1],
            walked[-1][6] if walked else 'no goto done line before the window'))
        if rung == 6:
            return self.no(6, st.id, why)
        quest, index = spec['journal']
        hit = [(no, t) for no, t in st.lines if no > began[0][0] and JOURNAL.match(t)
               and JOURNAL.match(t).group('quest').casefold() == quest.casefold()
               and int(JOURNAL.match(t).group('index')) == index]
        if not hit:
            return self.no(6, st.id, 'no %s index %d after the walk began (%s\'s script sets it only near %s, or at '
                                     'its follow\'s end)' % (quest, index, f['id'], spec['place']))
        self.yes(6, st.id, '%s, set after the walk began by %s\'s script (the master: %s)' % (
            hit[0][1], f['id'], spec['master']))
        if self.journal_rungs(spec, st, rung if rung in (7, 8) else None):
            return
        if spec.get('window') is False:
            return
        if rung == 3:
            return self.no(3, st.id, why)
        window = [s for s in completed(st, 'waitfor screen dialogue') if s.no > hit[0][0]]
        if not window:
            return self.no(3, st.id, 'no completed waitfor screen dialogue after %s' % hit[0][1])
        self.yes(3, st.id, '%s (the window %s\'s ForceGreeting opened; the game picks the greeting)' % (
            window[-1].shown(), f['id']))

    def classify_escorted(self, spec, st, failed):
        """The rung of an escort's end stage's failing step, and why."""
        why = 'step failed: %s%s' % (failed.shown(), self.interrupted(failed))
        t = failed.text
        before = [x for no, x in st.lines if no <= failed.no]
        if t.startswith('assert map'):
            return 1, why
        if t.startswith(('waitfor journal', 'assert journal')):
            walked = ix_lines(before, 'goto')
            return 6, why + '; %s\'s script did not set it (did %s come near %s with the player?)%s' % (
                spec['follower']['id'], spec['follower']['id'], spec['place'],
                '; the walk: %s' % walked[-1][6] if walked else '; no goto done line')
        if t.startswith('waitfor screen'):
            return 3, why + '; no window from the follower\'s ForceGreeting'
        return 2, why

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
                self.approach(spec, st, done[-1], done[-1][6])
            if rung is None or rung > 3:
                if done[-1][1] != 'dialogue opened':
                    return self.no(3, st.id, done[-1][6])
            if spec.get('greeting'):
                return self.greeting_rungs(spec, st, rung, why, done[-1][6] if done else '')
        oks =[m for m in (AD_OK.match(t) for t in lines) if m and m.group('topic') is not None]
        opened = [t for t in lines if AD_OPEN.match(t)]
        if (rung is None or rung > 3) and not greeted:     # a greeted window's rung 3 is its script's (greeted_rungs)
            if not opened:
                # a step that failed before the first autodialogue step (the topic read known first) is named with it
                return self.no(3, st.id, 'no "Autodialogue: conversation open" line%s' % ('; ' + why if why else ''))
            self.yes(3, st.id, opened[0])
        # a persuasion step (persuade:ACTION, its row (until, most)) prints no topic's OK line: judged apart, at rung 4
        persuade = [(step_id(sid), goal) for sid, goal in spec['steps'] if sid.startswith('persuade:')]
        steps = [(step_id(sid), topic) for sid, topic in spec['steps'] if not sid.startswith('persuade:')]
        if rung is None or rung > 4:
            # the persuasion first: its steps come before the topics they open (Hlireni Indavel's answer needs 90)
            problem, persuaded = self.persuaded(st, persuade)
            if problem:
                return self.no(4, st.id, problem)
            topics = [(i, sid) for i, (sid, _) in enumerate(steps) if not sid.startswith('choice:')]
            # the steps that ran: an OK line each, or a FAILED line (a persuasion's apart); where a later rung's step
            # failed, a topic after it never ran, and its rung is that step's (rung 59's axe given away below 90 fails
            # on its journal, never on the naming after it)
            ran = len(oks) + sum(1 for t in lines if t.startswith('Autodialogue: done: FAILED')
                                 and not re.match(r'^Autodialogue: done: FAILED step \d+/\d+ persuade:', t))
            offered = []
            for i, sid in topics:
                if i >= len(oks) and rung is not None and i >= ran:
                    break
                if i >= len(oks) or oks[i].group('step') != sid:
                    return self.no(4, st.id, 'no OK line for %s' % sid)
                offered.append(sid)
            self.yes(4, st.id, ', '.join(offered) + ('; %s' % persuaded if persuaded else ''))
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
            paid = ''
            if spec.get('paid') == 'bribes':
                # the bribes the stage's own try lines took (persuaded, rung 4): the purse falls by exactly those
                bribes = sum(p[5] for p in self.persuasions if p[0] == st.id)
                problem, paid = talk_paid(bribes, lines, 'the stage\'s bribes took on their try lines')
                if problem:
                    return self.no(6, st.id, problem)
            elif spec.get('paid') is not None:
                problem, paid = talk_paid(spec['paid'], lines)
                if problem:
                    return self.no(6, st.id, problem)
            self.yes(6, st.id, ('; '.join(what for _, what in spec['effects']) or
                                ('no effect beyond the journal that prints an Event line' if spec.get('journal') else
                                 'no effect that prints an Event line')) + paid)
        if spec.get('journal'):
            if self.journal_rungs(spec, st, rung):
                return
        elif spec.get('holds') and self.holds_rung(spec, st, rung):
            return
        if rung is not None:
            self.no(rung, st.id, why)

    def persuaded(self, st, persuade):
        """The persuasion steps of a talk (spec 'steps' rows ('persuade:ACTION', (until, most))), played on the game's
        own Persuasion window (dbg autodialogue guided persuade:ACTION until N max M; MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75):
        each step's OK line with its goal reached (the disposition at or above until), as many try lines as it counts and
        no more than most, none that made the speaker attack, and a bribe's gold held: each success took the row's gold
        from the player's own and each failure none (aw_dialwin.c persuade pays only on success). (problem, words):
        problem None when they hold, each step then recorded (self.persuasions: stage, step, disposition from and to,
        tries, the gold the bribes took)."""
        lines = texts(st)
        words = []
        for sid, (until, most) in persuade:
            oks = [m for m in (AD_PERSUADED.match(t) for t in lines) if m and m.group('step') == sid]
            # the purse emptied before the goal (the window greys the bribe row; the coordinator, 2026-12-20: named, never
            # retried behind the run's back: the ladder plays the rung again from its save, as a player reloads)
            empty = [m for m in (AD_NO_GOLD.match(t) for t in lines) if m and m.group('step') == sid]
            if not oks and empty and sid in BRIBE:
                tries = [m for m in (AD_TRY.match(t) for t in lines) if m and m.group('step') == sid]
                won = sum(1 for m in tries if m.group('result') == 'success')
                m = empty[-1]
                return '%s: purse empty at disposition %s after %d bribes (%d tries, the goal %d not reached; the ' \
                       'player has %s gold, a bribe takes %s): %s' % (sid, m.group('to'), won, len(tries), until,
                                                                     m.group('gold'), m.group('cost'), m.group(0)), ''
            if not oks:
                failed = [t for t in lines if AD_FAIL_STEP.match(t) and AD_FAIL_STEP.match(t).group('step') == sid]
                return 'no OK line for %s (its tries on the Persuasion window)%s' % (
                    sid, ': %s' % failed[-1] if failed else ''), ''
            ok = oks[-1]
            if not ok.group('why').startswith('the goal reached') or int(ok.group('to')) < until:
                return '%s: the goal %d not reached: %s' % (sid, until, ok.group(0)), ''
            tries = [m for m in (AD_TRY.match(t) for t in lines) if m and m.group('step') == sid]
            if len(tries) != int(ok.group('tries')) or len(tries) > most:
                return '%s: %d try lines for the %s tries its OK line counts (most %d)' % (
                    sid, len(tries), ok.group('tries'), most), ''
            attacked = [m for m in tries if m.group('attacks')]
            if attacked:
                return '%s: the speaker attacks: %s' % (sid, attacked[0].group(0)), ''
            paid = 0
            for m in tries:
                if sid not in BRIBE:
                    continue
                if m.group('g0') is None:
                    return '%s: a bribe\'s try without its gold: %s' % (sid, m.group(0)), ''
                took = int(m.group('g0')) - int(m.group('g1'))
                if took != (BRIBE[sid] if m.group('result') == 'success' else 0):
                    return '%s: the bribe\'s gold does not hold (%d taken on a %s): %s' % (
                        sid, took, m.group('result'), m.group(0)), ''
                paid += took
            won = sum(1 for m in tries if m.group('result') == 'success')
            self.persuasions.append((st.id, sid, int(ok.group('frm')), int(ok.group('to')), len(tries), paid))
            words.append('%s: disposition %s to %s in %d tries, %d succeeded%s (the Persuasion window, the goal %d)' % (
                sid, ok.group('frm'), ok.group('to'), len(tries), won,
                ', %d gold of bribes paid' % paid if sid in BRIBE else '', until))
        return None, '; '.join(words)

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
        # MSQ-ASSISTED-LANE-75: a run teleported in the assisted lane (its own done line says so) holds the walk only
        # as an intervention naming it; one in the honest lane, or a tp or auto asked for, still fails here
        honest = [d for d in flown if lane_of(d[6]) != 'assisted']
        if honest:
            self.no(2, st.id, 'a goto run teleported where the walk is played: %s' % honest[0][6])
            return True
        held = self.yes if not flown else lambda rung, stage, detail: self.by_intervention(rung, stage, {
            'shortcut': 'teleport', 'fault': '%s; %s' % (self.lane_held(
                '%d goto run%s' % (len(flown), '' if len(flown) == 1 else 's'), 'the walk to %s' % spec['speaker']),
                self.needs(spec)), 'what': flown[-1][6]}, detail)
        fought = []
        for t in lines:
            m = ENEMY.match(t)
            if m and (m.group('name'), int(m.group('ref'))) not in fought:
                fought.append((m.group('name'), int(m.group('ref'))))
        held(2, st.id, '%s%s' % (done[-1][6] if done else started[-1], '; fought on the walk: %s' % ', '.join(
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
            # JOURNAL-NO-ROW-NOTICE-76: an index the journal table has no row for (spec 'journal_row' False, read from
            # the masters' journal rows: MG_EscortScholar1 30, Tenyeminwe's travel together) is set alone, as OpenMW's
            # OpJournal sets it (the row's id not found, the index set in its catch; read, not copied): the engine's
            # "Journal index set" line and no notice; a notice or an updated line there fails the rung
            if spec.get('journal_row') is False:
                if notice:
                    self.no(8, st.id, 'a Journal notice line for %s %d, which has no journal row (the original sets the '
                                      'index alone): %s' % (quest, index, notice[0]))
                    return True
                if not jline[1].startswith('Event: Journal index set'):
                    self.no(8, st.id, 'not the index set alone for %s %d, which has no journal row: %s' % (
                        quest, index, jline[1]))
                    return True
                self.yes(8, st.id, 'no Journal notice: %s %d has no journal row, the index set alone (%s)' % (
                    quest, index, jline[1]))
                return False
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
        opened'), then taken with the reader's own Take (dbg reader take, an effect of its own); the courtyard barrel's
        ring, taken by the opening's own rule at the use, its script's box the use's outcome ('message box'). Spec
        'after_use' (QUEST-VERDICT-RING-STAGE-MESSAGE-BOX-76): each effect's line comes after the use itself, the
        stage's last "interact: use on" line before the use's done line (aw_interact.c), never one printed before it."""
        lines = texts(st)
        # spec 'outcome' may name more than one: an item whose script takes it after a film the use's watch does not
        # outlast (the Moon-and-Star) ends its use with nothing happened, the item's Event line after it
        outcome = spec.get('outcome', 'item taken')
        outcomes = (outcome,) if isinstance(outcome, str) else tuple(outcome)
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
                self.approach(spec, st, done[-1], done[-1][6])
        if rung is None or rung > 6:
            if not used and done[-1][1] not in outcomes:
                return self.no(6, st.id, '%s (expected: %s, %s)' % (done[-1][6], ' or '.join(outcomes), spec['item']))
            # spec 'after_use': the effects counted only after the use's own line (a box of the same script before
            # the use, such as one it shows as the player comes near, is not the use's)
            after = None
            if spec.get('after_use') and not used:
                said = max(no for no, t in st.lines if t == done[-1][6])
                uses = [no for no, t in st.lines if no < said and USE_ON.match(t)]
                if not uses:
                    return self.no(6, st.id, 'no use line before its done line ("interact: use on ..."): %s' % (
                        done[-1][6]))
                after = uses[-1]
            for rx, what in spec['effects']:
                if not any((after is None or no > after) and re.search(rx, t, re.I) for no, t in st.lines):
                    return self.no(6, st.id, 'no Event line for %s%s' % (what, '' if after is None else
                                                                          ' after the use'))
            # spec 'counted' (QUEST-VERDICT-POTIONS-ASSUME-EMPTY-75): each named reference taken, the count up by one at
            # each take and by their number over the stage, against the counts the run read before and after
            counted = ''
            if spec.get('counted'):
                problem, counted = self.counted_takes(spec, st)
                if problem:
                    return self.no(6, st.id, problem)
                counted = '; ' + counted
            if used:
                # its console answer (aw_mwhost.c console_special), printed before the step's own line
                answer = [t for no, t in st.lines if since < no < used.no and t.startswith('activate: ')]
                self.by_intervention(6, st.id, fb, '%s; %s%s (the master: %s)' % (
                    answer[0] if answer else 'no activate answer line', '; '.join(what for _, what in spec['effects']),
                    counted, spec['master']))
            else:
                self.yes(6, st.id, '%s; %s%s%s (the master: %s)' % (
                    done[-1][1], '; '.join(what for _, what in spec['effects']),
                    '' if after is None else ', each after the use', counted, spec['master']))
        # an item without a script (the quest asks for it, taking it moves no index): no rungs 7 and 8 in its stage
        if spec.get('journal') and self.journal_rungs(spec, st, rung):
            return
        if rung is not None:
            self.no(rung, st.id, why)

    def counted_takes(self, spec, st):
        """Spec 'counted' of a take stage (QUEST-VERDICT-POTIONS-ASSUME-EMPTY-75): the references it names, each taken
        by the player's use (its interact start line naming it, the next done line after it "item taken" of the stage's
        item), the count up by one at each take (the done line's "carried N, was W": W the count before it), and the
        stage's own console reads of the count (player->getitemcount ITEM: "getitemcount ITEM -> N"), the last one
        before the first take and the first one after the last, apart by the number of references; each take's own
        Event line ("Item added (id: ITEM, count 1, now N)") between its start and its done line. Nothing is assumed
        of the count the save starts with. A run whose stage never asked for the count (a log of the macro before the
        reads, v0.0.75-dev11 and earlier) is judged by the takes' own counts, the first take's "was" the count before
        them, and its words say so. (the words of the first that does not hold or None, the takes' words); the count
        after is kept for a later drink (self.counts)."""
        item = spec['item'].lower()
        reads = [(no, int(m.group('n'))) for no, t in st.lines for m in (COUNT_READ.match(t),)
                 if m and m.group('id').lower() == item]
        asked = [s for s in st.steps if s.text.lower() == 'player->getitemcount %s' % item]
        takes, first = [], None
        for ref in spec['counted']:
            starts = [no for no, t in st.lines for m in (TAKE_START.match(t),) if m and int(m.group('ref')) == ref]
            if not starts:
                return 'reference %d (%s) never used: no interact start line names it' % (ref, item), ''
            first = starts[0] if first is None else min(first, starts[0])
            done = next(((no, t) for no, t in st.lines if no > starts[-1] and t.startswith('interact: done: ')), None)
            m = TAKEN.match(done[1]) if done else None
            if not m:
                return 'reference %d (%s) not taken: %s' % (ref, item, done[1] if done else 'no done line after its '
                                                                                            'use'), ''
            if m.group('id').lower() != item:
                return 'reference %d took %s, not %s: %s' % (ref, m.group('id'), item, done[1]), ''
            was, now = int(m.group('was')), int(m.group('now'))
            added = r'^Event: Item added \(id: %s, count 1, now %d\)' % (re.escape(item), now)
            if not any(starts[-1] < no < done[0] and re.match(added, t, re.I) for no, t in st.lines):
                return 'reference %d: no Event line "Item added (id: %s, count 1, now %d)" for its take' % (
                    ref, item, now), ''
            takes.append((done[0], ref, was, now))
        takes.sort()
        before = [n for no, n in reads if no < first]
        after = [n for no, n in reads if no > takes[-1][0]]
        if asked and (not before or not after):
            return 'no count of %s read %s the takes (player->getitemcount %s: "getitemcount %s -> N")' % (
                item, 'before' if not before else 'after', item, item), ''
        start = count = before[-1] if asked else takes[0][2]
        for no, ref, was, now in takes:
            if was != count or now != was + 1:
                return 'reference %d: %s carried %d, was %d, where %d was carried before it (one more at each take)' % (
                    ref, item, now, was, count), ''
            count = now
        if asked and after[0] != before[-1] + len(takes):
            return '%s read %d before the takes and %d after them, not %d more (the references %s)' % (
                item, before[-1], after[0], len(takes), ' and '.join(str(r) for r in spec['counted'])), ''
        self.counts[item] = count
        words = ', '.join('reference %d %d -> %d' % (ref, was, now) for _, ref, was, now in takes)
        if not asked:
            return None, '%s %d before the takes by the first take\'s own line (no count read in the stage) and %d ' \
                         'after: %s' % (item, start, count, words)
        return None, '%s read %d before the takes and %d after: %s' % (item, start, count, words)

    def drink_read(self, item, st):
        """Spec 'drink' of a road (QUEST-VERDICT-POTIONS-ASSUME-EMPTY-75): ITEM drunk by the inventory window's Use in
        the stage's lines (DRUNK: "carried W -> N"), N one fewer than W, its Event line ("Item removed (id: ITEM, count
        1, now N)"), and W what the take stage before it left (self.counts) when one counted it. (the words of the first
        that does not hold or None, the drink's words or '' when no drink line is there)."""
        item = item.lower()
        m = next((m for m in (DRUNK.match(t) for t in texts(st)) if m and m.group('id').lower() == item), None)
        if not m:
            return 'no drink of %s in the stage (an "inventory: use: done: 1 %s" line)' % (item, item), ''
        was, now = int(m.group('was')), int(m.group('now'))
        if now != was - 1:
            return 'the drink of %s: carried %d -> %d, not one fewer' % (item, was, now), 'drunk'
        if not any(re.match(r'^Event: Item removed \(id: %s, count 1, now %d\)' % (re.escape(item), now), t, re.I)
                   for t in texts(st)):
            return 'the drink of %s: no Event line "Item removed (id: %s, count 1, now %d)"' % (item, item, now), 'drunk'
        left = self.counts.get(item)
        if left is not None and was != left:
            return 'the drink of %s: %d carried before it, where the takes left %d' % (item, was, left), 'drunk'
        self.counts[item] = now
        return None, '%s drunk, carried %d -> %d%s' % (item, was, now, '' if left is None else ' (the takes left %d)'
                                                       % left)

    def classify_take(self, st, failed):
        """The rung of a take stage's failing step, and why."""
        why = 'step failed: %s%s' % (failed.shown(), self.interrupted(failed))
        t = failed.text
        before = [x for no, x in st.lines if no <= failed.no]
        if t.startswith('assert map'):
            return 1, why
        if t.startswith(('assert journal', 'assert item', 'assert health', 'assert bounty')) and \
                not ix_lines(before, 'interact'):
            return 0, why     # the state the stage begins with
        if t.startswith(('assert bounty', 'aw_placed crime', 'waitfor line "Watch (no theft)', 'waitfor line "Crime: ')):
            # an owned item taken under the crime rules (engine/aga/src/aw_crime.c): the game's witness test before the
            # take, its report of the theft after it and the bounty read then are the take's effects (rung 6)
            said = [x for x in before if x.startswith('Last crime: ')]
            return 6, why + ('; ' + said[-1] if said else '')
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
        step failed, it decides the rung, after the rungs before it. A foe whose death moves no journal (MSQ-FULL-
        GAMEPLAY-NO-SHORTCUTS-75, rung 63: Archmagister Gothren, whose script only counts the dead councilors) has no
        spec 'journal' and ends at rung 6; spec 'lines' (patterns and their words) are what the fight must show besides
        the kill (a scroll read on the foe), each a line of the stage, judged with rung 2."""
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
            missing = [what for rx, what in spec.get('lines', ()) if not any(re.search(rx, t) for t in lines)]
            if missing:
                return self.no(2, st.id, 'in the fight, no line for %s' % ', '.join(missing))
            self.yes(2, st.id, ends[-1].group(0) + ''.join('; %s' % what for _, what in spec.get('lines', ())))
        if rung is None or rung > 6:
            dead = completed(st, 'waitfor dead "%s"' % ident)
            if not dead:
                return self.no(6, st.id, 'no completed waitfor dead "%s"' % ident)
            for rx, what in spec['effects']:
                if not any(re.search(rx, t, re.I) for t in lines):
                    return self.no(6, st.id, 'no Event line for %s' % what)
            self.yes(6, st.id, '%s; %s (the master: %s)' % (
                dead[-1].shown(), '; '.join(what for _, what in spec['effects']), spec['master']))
        if spec.get('journal') and self.journal_rungs(spec, st, rung):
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
        if t.startswith(('dbg npcattack', 'waitfor line "dbg npcattack', 'until dead', 'sleep')) or t == 'end':
            # the fight, or its loop (until dead, taken up again while the foe lives) that ran out of tries
            ends = [x for x in before if SLAIN.match(x)]
            return 2, why + ('; ' + ends[-1] if ends else '; no dbg npcattack result line')
        if t.startswith('waitfor dead'):
            return 6, why
        if t.startswith(('waitfor journal', 'assert journal')):
            seen = [x for x in before if JOURNAL.match(x)]
            return 7, why + ('; the last journal line: %s' % seen[-1] if seen else '; no journal line')
        return 2, why     # a fight with another after it, an event while it waited

    def stage_heart(self, spec, st, failed):
        """The Heart of Lorkhan struck (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 82). Its script (LorkhanHeart) counts no
        blow until one of spec 'first' (Sunder: its local 0, sunderHit, set by HitOnMe and never reset), then each blow
        of spec 'then' (Keening), and past the fourth sets the global spec 'global' (HeartDestroyed) to 1; the Heart
        never dies (its health set to 5000 each frame), so its fight's slices (dbg npcattack ... limit 5) end at their
        limit and the script's own reads decide. Rung 1 the Heart there (a completed waitfor alive and assert map), 2
        the first weapon's blow read by the script (a slice's result line for the Heart before the second weapon is put
        on, then the getlocal line of the Heart's reference at local 0 = 1), 6 the second weapon's blows read (its equip
        done line, a slice after it, then the getglobal line at 1). Where a step failed, it decides the rung, after the
        rungs before it."""
        rung, why = self.classify_heart(spec, st, failed) if failed is not None else (None, '')
        ref, ident = spec['heart']
        if rung is None or rung > 1:
            alive = completed(st, 'waitfor alive "%s"' % ident)
            where = completed(st, 'assert map ' + spec['map'])
            if not alive or not where:
                return self.no(1, st.id, 'no completed %s' % ' and '.join(
                    w for w, ok in (('waitfor alive "%s"' % ident, alive), ('assert map %s' % spec['map'], where))
                    if not ok))
            self.yes(1, st.id, '%s; %s' % (alive[-1].shown(), where[-1].shown()))
        swap = [no for no, t in st.lines if t.startswith('inventory: equip: done: 1 %s ' % spec['then'])]
        cut = swap[0] if swap else None
        slices = [(no, t) for no, t in st.lines if SLAIN.match(t) and int(SLAIN.match(t).group('ref')) == ref]

        def hits(rows):
            return sum(int(m.group('hits')) for m in (FIGHT_SUMS.search(t) for _, t in rows) if m)

        if rung is None or rung > 2:
            first = [(no, t) for no, t in slices if cut is None or no < cut]
            read = [(no, m) for no, m in ((no, GETLOCAL.match(t)) for no, t in st.lines)
                    if m and int(m.group('ref')) == ref and (cut is None or no < cut)]
            struck = [(no, m) for no, m in read if int(m.group('value')) == 1]
            if not first:
                return self.no(2, st.id, 'no dbg npcattack result line for reference %d with %s in hand' % (
                    ref, spec['first']))
            if not struck:
                return self.no(2, st.id, 'its script never read a blow of %s (local 0 of reference %d: %s) after %d '
                                         'slices, %d hits' % (spec['first'], ref, read[-1][1].group('value') if read
                                                             else 'not read', len(first), hits(first)))
            self.yes(2, st.id, '%s read by its script (%s, local 0 = 1) after %d slices, %d hits; the last: %s' % (
                spec['first'], struck[0][1].group('script'), len(first), hits(first), first[-1][1]))
        if rung is None or rung > 6:
            if cut is None:
                return self.no(6, st.id, 'no inventory: equip: done line for %s' % spec['then'])
            then = [(no, t) for no, t in slices if no > cut]
            fell = [(no, m) for no, m in ((no, GETGLOBAL.match(t)) for no, t in st.lines)
                    if m and no > cut and m.group('name') == spec['global'] and float(m.group('value')) == 1]
            if not then:
                return self.no(6, st.id, 'no dbg npcattack result line for reference %d with %s in hand' % (
                    ref, spec['then']))
            if not fell:
                return self.no(6, st.id, 'the global %s never read 1 after %d slices with %s, %d hits; the last: %s' % (
                    spec['global'], len(then), spec['then'], hits(then), then[-1][1]))
            self.yes(6, st.id, '%s = 1 after %d slices with %s, %d hits (the master: %s)' % (
                spec['global'], len(then), spec['then'], hits(then), spec['master']))
        if rung is not None:
            self.no(rung, st.id, why)

    def classify_heart(self, spec, st, failed):
        """The rung of a heart stage's failing step, and why."""
        why = 'step failed: %s%s' % (failed.shown(), self.interrupted(failed))
        t = failed.text
        before = [x for no, x in st.lines if no <= failed.no]
        if t.startswith(('waitfor alive', 'assert map', 'assert journal', 'assert item')):
            return 1, why
        ends = [x for x in before if SLAIN.match(x)]
        last = '; ' + ends[-1] if ends else '; no dbg npcattack result line'
        if t.startswith(('dbg inventory equip', 'waitfor line "inventory: equip')) or any(
                x.startswith('inventory: equip: done: 1 %s ' % spec['then']) for x in before):
            return 6, why + last
        return 2, why + last

    def stage_endgame(self, spec, st, failed):
        """The end begun (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 82): with the Heart fallen, the player walks back off
        the bridge to where the detector's script (spec 'detector', DagothDoorDetector) finds him within 1200 and
        starts the global script EndGame, which writes the journal index spec 'journal', sets the global spec 'global'
        and the health of spec 'dead' to 0, among the rest. Rung 2 the walk back (its goto done line: reached), 6 the
        script's effects (the getglobal line of spec 'global' and a completed waitfor dead of spec 'dead'), 7 and 8 the
        journal index and its notice. Where a step failed, it decides the rung, after the rungs before it; the journal
        is awaited first (EndGame writes it first), so where its wait failed, rung 7 says so and the effects, never
        read, are not judged."""
        lines = texts(st)
        rung, why = self.classify_endgame(spec, st, failed) if failed is not None else (None, '')
        if rung is None or rung > 2:
            walk = ix_lines(lines, 'goto')
            if not walk or walk[-1][1] != 'reached':
                return self.no(2, st.id, walk[-1][6] if walk else 'no goto done line')
            self.yes(2, st.id, walk[-1][6])
        if rung == 7:
            return self.no(7, st.id, why)
        if rung is None or rung > 6:
            name, value = spec['global']
            ident, ref = spec['dead']
            read = [t for t in lines if GETGLOBAL.match(t) and GETGLOBAL.match(t).group('name') == name
                    and float(GETGLOBAL.match(t).group('value')) == value]
            dead = completed(st, 'waitfor dead "%s"' % ident)
            if not read or not dead:
                return self.no(6, st.id, 'no %s (EndGame did not run: the detector %d never found the player within '
                                         'its reach with the Heart fallen?)' % (' and '.join(w for w, ok in (
                                             ('getglobal line %s = %g' % (name, value), read),
                                             ('completed waitfor dead "%s"' % ident, dead)) if not ok),
                                                                                spec['detector']))
            self.yes(6, st.id, '%s; %s (%s, reference %d) (the master: %s)' % (
                read[-1], dead[-1].shown(), ident, ref, spec['master']))
        if spec.get('journal') and self.journal_rungs(spec, st, rung):
            return
        if rung is not None:
            self.no(rung, st.id, why)

    def classify_endgame(self, spec, st, failed):
        """The rung of an endgame stage's failing step, and why."""
        why = 'step failed: %s%s' % (failed.shown(), self.interrupted(failed))
        t = failed.text
        before = [x for no, x in st.lines if no <= failed.no]
        if t.startswith(('waitfor journal', 'assert journal')):
            seen = [x for x in before if JOURNAL.match(x)]
            return 7, why + ('; the last journal line: %s' % seen[-1] if seen else '; no journal line: EndGame did not '
                             'run (the detector %d never found the player within its reach?)' % spec['detector'])
        if t.startswith(('aw_mwscript_status', 'waitfor dead', 'waitfor line "%s' % spec['global'][0])):
            return 6, why
        walk = ix_lines(before, 'goto')
        return 2, why + ('; ' + walk[-1][6] if walk else '; no goto done line')

    @staticmethod
    def pos_read(st, who):
        """(X, Y, Z) of the last reads of WHO's place in the stage ST (WHO->getpos x, y and z: "getpos X -> N", the
        master's units), None when one is missing."""
        got = []
        for axis in 'xyz':
            a = [m for _, m in step_answers(st, '%s->getpos %s' % (who, axis), GETPOS) if m]
            if not a:
                return None
            got.append(float(a[-1].group('v')))
        return tuple(got)

    def stage_azura(self, spec, st, failed):
        """The end of the main quest (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 83): Azura's spirit (spec 'spirit': its
        reference, id and the master's place), whose script AzuraEnd takes the player's controls within spec 'near' of
        her, plays the ending film, enables the Ring of Azura (spec 'ring': its reference, id and the master's place),
        writes the journal index spec 'journal' and those of spec 'effects', and gives the controls back. Rung 1 her
        place (a completed assert map of spec 'map' and her spirit read enabled, getdisabled 0), 2 the walk to her (its
        start line, its done line, never a teleport, and the player's place read after it within spec 'near' of hers on
        the level), 6 her script's effects (after the journal's Event line: the ring read enabled and its place read
        within spec 'within' of the master's on each axis, the controls read on, the Event lines of spec 'effects'), 7
        and 8 the journal index and its notice. Where a step failed, it decides the rung, after the rungs before it.
        The ring is read where it was placed, by its reference and its place, never from the inventory."""
        lines = texts(st)
        rung, why = self.classify_azura(spec, st, failed) if failed is not None else (None, '')
        sref, sid, sat = spec['spirit']
        rref, rid, rat = spec['ring']
        quest, index = spec['journal']
        reads = {k: step_answers(st, '"%s"->getdisabled' % k, DISABLED) for k in (sid, rid)}
        if rung is None or rung > 1:
            where = completed(st, 'assert map ' + spec['map'])
            if not where:
                return self.no(1, st.id, 'no completed assert map %s' % spec['map'])
            on = [m for _, m in reads[sid] if m and m.group('v') == '0']
            if not on:
                return self.no(1, st.id, 'her spirit (%s, reference %d) never read enabled (getdisabled -> 0): her '
                                         'script enables it at %s 20' % (sid, sref, quest))
            first = [m.group(0) for _, m in reads[rid][:1] if m]
            self.yes(1, st.id, '%s; %s (reference %d) %s; the ring before her: %s' % (
                where[-1].shown(), sid, sref, on[0].group(0), first[0] if first else 'not read'))
        if rung is None or rung > 2:
            began = [no for no, t in st.lines if t.startswith('goto: start: ')]
            if not began:
                return self.no(2, st.id, 'no goto start line (the walk to her)')
            walked = ix_lines([t for no, t in st.lines if no > began[0]], 'goto')
            if not walked:
                return self.no(2, st.id, 'no goto done line (the walk to her never ended)')
            at = self.pos_read(st, 'player')
            if at is None:
                return self.no(2, st.id, 'no read of the player\'s place after the walk (player->getpos x, y and z)')
            flat = ((at[0] - sat[0]) ** 2 + (at[1] - sat[1]) ** 2) ** 0.5
            if flat >= spec['near']:
                return self.no(2, st.id, 'the player stood %.0f from her on the level after the walk, not within %d '
                                         '(her script takes the controls only there): %s' % (
                                             flat, spec['near'], walked[-1][6]))
            self.approach(spec, st, walked[-1], '%s; the player at %.1f %.1f %.1f, %.0f from her on the level (her '
                                                'script acts within %d)' % (walked[-1][6], at[0], at[1], at[2], flat,
                                                                            spec['near']))
        if rung is None or rung > 6:
            jno = [no for no, t in st.lines if JOURNAL.match(t) and JOURNAL.match(t).group('quest').casefold() ==
                   quest.casefold() and int(JOURNAL.match(t).group('index')) == index]
            if not jno:
                return self.no(6, st.id, 'no Event line for %s index %d: her script never ended the quest' % (
                    quest, index))
            ring = [m for s, m in reads[rid] if s.no > jno[0] and m]
            if not ring or ring[-1].group('v') != '0':
                return self.no(6, st.id, 'the Ring of Azura (%s, reference %d) not read enabled after %s %d: %s' % (
                    rid, rref, quest, index, ring[-1].group(0) if ring else 'no getdisabled read'))
            placed = self.pos_read(st, '"%s"' % rid)
            if placed is None:
                return self.no(6, st.id, 'no read of the ring\'s place ("%s"->getpos x, y and z)' % rid)
            off = max(abs(a - b) for a, b in zip(placed, rat))
            if off > spec['within']:
                return self.no(6, st.id, 'the Ring of Azura read at %.1f %.1f %.1f, %.1f from the master\'s %.1f %.1f '
                                         '%.1f on an axis (within %d)' % (placed + (off,) + tuple(rat) +
                                                                          (spec['within'],)))
            controls = [CONTROLS.match(t) for no, t in st.lines if no > jno[0] and CONTROLS.match(t)]
            if not controls or controls[-1].group('v') != '0':
                return self.no(6, st.id, 'the player\'s controls not read on after %s %d: %s' % (
                    quest, index, controls[-1].group(0) if controls else 'no getplayercontrolsdisabled read'))
            for rx, what in spec['effects']:
                if not any(re.search(rx, t) for t in lines):
                    return self.no(6, st.id, 'no Event line for %s' % what)
            self.yes(6, st.id, 'the Ring of Azura (%s, reference %d) read enabled after %s %d, %s, at %.1f %.1f %.1f '
                               '(the master\'s %.1f %.1f %.1f); the controls read on (%s); %s (the master: %s)' % (
                                   rid, rref, quest, index, ring[-1].group(0), placed[0], placed[1], placed[2],
                                   rat[0], rat[1], rat[2], controls[-1].group(0).rstrip('; '),
                                   '; '.join(what for _, what in spec['effects']), spec['master']))
        if spec.get('journal') and self.journal_rungs(spec, st, rung):
            return
        if rung is not None:
            self.no(rung, st.id, why)

    def classify_azura(self, spec, st, failed):
        """The rung of an azura stage's failing step, and why: before the walk her place (1), the walk and its fights
        (2), the wait for the journal by where the player stood (6 within her reach: her script never ended the quest;
        else 2), and every read after the journal (6)."""
        why = 'step failed: %s%s' % (failed.shown(), self.interrupted(failed))
        t = failed.text
        before = [x for no, x in st.lines if no <= failed.no]
        walked = any(x.startswith('goto: start: ') for x in before)
        quest, index = spec['journal']
        if not walked and (t.startswith(('assert map', 'assert journal', '"')) or
                           (t == 'end' and 'getdisabled' in failed.detail)):
            return 1, why
        if t.startswith('waitfor journal %s = %d' % (quest, index)):
            at, sat = self.pos_read(st, 'player'), spec['spirit'][2]
            if at is not None:
                flat = ((at[0] - sat[0]) ** 2 + (at[1] - sat[1]) ** 2) ** 0.5
                if flat < spec['near']:
                    return 6, why + '; her script never ended the quest (no film, no ring, no %s %d) though the ' \
                                    'player stood %.0f from her' % (quest, index, flat)
                return 2, why + '; the player stood %.0f from her, not within %d' % (flat, spec['near'])
            return 2, why + '; no read of the player\'s place after the walk'
        done = any(JOURNAL.match(x) and JOURNAL.match(x).group('quest').casefold() == quest.casefold() and
                   int(JOURNAL.match(x).group('index')) == index for x in before)
        if not done:
            walk = ix_lines(before, 'goto')
            return 2, why + ('; ' + walk[-1][6] if walk else '; no goto done line')
        return 6, why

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
            # spec 'known': a failing step that a known open fault describes (its step text, the fault's words)
            known = [what for rx, what in spec.get('known', ()) if re.match(rx, failed.text)]
            return self.no(9, st.id, 'step failed: %s%s%s' % (failed.shown(), self.interrupted(failed),
                                                              '; ' + known[0] if known else ''))
        missing = [what for rx, what in spec['lines'] if not any(re.search(rx, t) for t in texts(st))]
        if missing:
            return self.no(9, st.id, 'no line for %s' % ', '.join(missing))
        if spec.get('load') and not self.load_held(spec, st):
            return
        # spec 'unworn': what a later rung sells, never put on in the run (the Sell page lists no thing of which a copy
        # is worn): an equip done line naming one fails the save
        unworn = {i.casefold() for i in spec.get('unworn', ())}
        worn = [m.group(0) for s in self.run['stages'] for m in (USE_DONE.match(t) for t in texts(s))
                if m and m.group('how') == 'equip' and m.group('id').casefold() in unworn]
        if worn:
            return self.no(9, st.id, 'put on in the run, though a later rung sells it unworn: %s' % worn[0])
        checks = [s for s in st.steps if s.text.startswith(('assert ', 'waitfor alive'))]
        self.yes(9, st.id, '; '.join(s.shown() for s in checks))

    @staticmethod
    def load_read(spec, st):
        """(problem, (load, Strength)) of the stage ST: the last load line of dbg inventory kinds (aw_inventory.c: the
        items' weights, AW_ItemsBurden) and the last read of the player's Strength (player->getstrength) in its lines,
        against the original's capacity, Strength x 5 (fEncumbranceStrMult 5). Spec 'load': the unsold pieces the rung
        carries, (record id, weight), heaviest first, named when the load is over. Problem '' when it holds; the read
        None when a line is missing."""
        loads = [m for m in (LOAD_READ.match(t) for t in texts(st)) if m]
        strengths = [m for m in (STRENGTH_READ.match(t) for t in texts(st)) if m]
        if not loads or not strengths:
            return 'no line for %s' % ' and '.join(w for w, ok in (
                ('the load read (dbg inventory kinds: "DIAGNOSTIC item table: ...; load N")', loads),
                ('the Strength read (player->getstrength: "getstrength -> N")', strengths)) if not ok), None
        load, strength = float(loads[-1].group('load')), int(float(strengths[-1].group('n')))
        if load > 5 * strength:
            return 'the load %.2f over the capacity %d (Strength %d x 5); the heaviest unsold pieces carried: %s' % (
                load, 5 * strength, strength, ', '.join('%s (%g)' % p for p in spec['load'])), (load, strength)
        return '', (load, strength)

    def load_held(self, spec, st, rung=9):
        """The load carried at the save (rung 9 of a kept stage) or before a swim (rung 2 of a road stage) against the
        original's capacity (load_read; the coordinator's decisions of 2026-12-20: the loot kept within it, and the load
        read before a swim; a load over it fails by name). True when it holds (recorded), else the failure."""
        problem, read = self.load_read(spec, st)
        if problem:
            self.no(rung, st.id, problem)
            return False
        self.loads.append((st.id,) + read)
        return True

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

    def stage_train(self, spec, st, failed):
        """A skill trained in play between the rungs (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 8 since v0.0.75:
        Acrobatics by the player's own jump key held in place, a try at a time, quests/main/seg_jump_level): outside the
        ladder like a levelup stage, played, never an intervention. Its evidence: dbg levelup's own line with the
        level-up due in the stage (engine/aga/src/aw_levelup.c status). A pass, and a failure too, names what the log
        shows of the training (trained_text)."""
        if failed is not None:
            done = self.trained_text(spec, st)
            return self.no(None, st.id, 'step failed: %s%s%s' % (failed.shown(), self.interrupted(failed),
                                                                 '; trained so far: %s' % done if done else ''))
        if not any(LEVEL_DUE.match(t) for t in texts(st)):
            return self.no(None, st.id, 'no line for the level-up due (dbg levelup: "(level-up due: rest)")')
        done = self.trained_text(spec, st)
        self.trained.append((st.id, done))
        self.yes(None, st.id, 'a skill trained in play, outside the ladder: %s; %s' % (spec['what'], done))

    def stage_gym(self, spec, st, failed):
        """STORYLINE-SMOKE-STACK-73 (v0.0.76): the character levelled in the stats gym, the start of a gym-assisted side
        run (tools/macro_library.py ASSISTED_KINDS; tests/macros/quests/tribunal/seg_gym_levels): outside the ladder,
        never played. Its evidence: the gym entered (\"Gym: in the stats gym\") and left (\"Gym: back in\"), dbg setlvl's
        sheet after it at the spec's level, the skills the spec names (spec 'skills', each name and the value) read at
        that value by their last raise line, and dbg levelup's own row at that level after the gym. It holds the run's
        result at INTERVENED by gym-levelled (the verdict's word, which tools/macro_library.py run_kind reads as
        gym-assisted), with what was set; the visit's own shortcuts (the teleport there and back, the levels set) are
        named by it, not as other bypasses. A run that fails here fails as it stands."""
        if failed is not None:
            return self.no(None, st.id, 'step failed: %s%s' % (failed.shown(), self.interrupted(failed)))
        lines, level = texts(st), spec['level']
        missing = [what for rx, what in (
            (r'^Gym: in the stats gym', 'the gym entered (Gym: in the stats gym)'),
            (r'^After: level %d, ' % level, 'dbg setlvl\'s sheet after it at level %d' % level),
            (r'^Gym: back in', 'the gym left (Gym: back in)'),
            (r'^Level %d, level progress ' % level, 'dbg levelup\'s row at level %d after the gym' % level))
            if not any(re.match(rx, t) for t in lines)]
        for skill, value in spec.get('skills', ()):
            if not any(t.startswith('%s: %d, progress ' % (skill, value)) for t in lines):
                missing.append('%s read at %d (its raise line)' % (skill, value))
        if missing:
            return self.no(None, st.id, 'in the gym, no line for %s' % ', '.join(missing))
        sheet = next(t for t in lines if re.match(r'^After: level %d, ' % level, t))
        done = 'level %d%s; %s' % (level, ''.join(', %s %d' % s for s in spec.get('skills', ())),
                                   sheet[len('After: '):])
        self.gyms.append((st.id, done))
        self.by_intervention(None, st.id, {'shortcut': 'gym-levelled', 'fault': 'needs: %s' % spec['needs'],
                                           'what': done}, 'the character levelled in the stats gym (%s)' % spec['what'])

    @staticmethod
    def trained_text(spec, st):
        """What the stage's log shows of the training: the skill's value before and after (its first and last dbg
        levelup status rows), the jumps the game's rules made in it (dbg jump's count, its first and last), the level
        progress last read and the stage's minutes of steps (the watch points of rung 8's jumps)."""
        said = texts(st)
        skill = [m for m in (SKILL_ROW.match(t) for t in said) if m and m.group('skill') == spec['skill']]
        jumps = [int(m.group(1)) for m in (JUMPS_MADE.match(t) for t in said) if m]
        level = [m.group(1) for m in (LEVEL_ROW.match(t) for t in said) if m]
        parts = [spec['skill'] + (' %s to %s' % (skill[0].group('value'), skill[-1].group('value')) if skill else
                                  ' not read')]
        if len(jumps) >= 2:
            parts.append('%d jumps' % (jumps[-1] - jumps[0]))
        if level:
            parts.append('level progress %s' % level[-1])
        parts.append('%.1f min' % (st.secs() / 60.0))
        return ', '.join(parts)

    def stage_chargen(self, spec, st, failed):
        """The opening's character windows worked by a script with their own keys (dbg charactermenu): outside the
        ladder, and played, never an intervention. Its evidence: each step's done line in the order the spec names
        (WINDOWS: name, ok, race, class, sign, review; the word the run asked for is the run's own), the lines the spec
        names (the greeting before a window) and no FAILED line; a pass names the choices."""
        lines = texts(st)
        said = [m for m in (CM_LINE.match(t) for t in lines) if m]
        bad = [m.group(0) for m in said if m.group('state') == 'FAILED']
        if failed is not None:
            return self.no(None, st.id, 'step failed: %s%s%s' % (failed.shown(), self.interrupted(failed),
                                                                 '; ' + bad[-1] if bad else ''))
        if bad:
            return self.no(None, st.id, bad[0])
        missing = [what for rx, what in spec.get('lines', ()) if not any(re.search(rx, t) for t in lines)]
        if missing:
            return self.no(None, st.id, 'no line for %s' % ', '.join(missing))
        order = [m.group('step') for m in said]
        if order != list(spec['windows']):
            return self.no(None, st.id, 'the windows\' done lines are %s, not %s' % (
                ', '.join(order) or 'none', ', '.join(spec['windows'])))
        chosen = ', '.join('%s %s' % (m.group('step'), m.group('word')) if m.group('word') else m.group('step')
                           for m in said)
        self.windows.append((st.id, chosen))
        self.yes(None, st.id, 'played with the windows\' own keys: %s' % '; '.join(m.group(0) for m in said))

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
        (a foe's body searched and what it carried taken, such as the Bonebiter Bow of the wraith of Sul-Senipul).
        QUEST-VERDICT-FIGHT-KILLER-UNREAD-76 (spec 'by_player'): every foe killed by the player's own blow, shot or
        harmful spell, read from the engine's own line of it (dbg events death: "Event: Killed by the player (id: ID,
        reference R)", PLAYER_KILL), by reference: a foe dead by another hand (a guard, an ally, a fall, a script) is no
        fight of the player's; and spec 'joins' (reference -> id): an actor who may join the fight (Ahaz beside
        Ulath-Pal), whose death in the stage (its Death line) needs the player's kill line too."""
        if failed is not None:
            return self.no(None, st.id, 'step failed: %s%s' % (failed.shown(), self.interrupted(failed)))
        if spec.get('placed'):
            return self.fight_placed(spec, st)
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
        killed = ''
        if spec.get('by_player') or spec.get('joins'):
            unkilled, joined = self.not_killed_by_player(spec, st)
            if unkilled:
                return self.no(None, st.id, 'dead, but not by the player\'s own blow, shot or spell: no "Event: Killed by '
                                            'the player" line (dbg events death) for %s' % ', '.join(unkilled))
            killed = '%s%s' % (', each killed by the player\'s own blow, shot or spell (Event: Killed by the player)'
                               if spec.get('by_player') else '',
                               '; %s joined the fight and was killed by the player' % ', '.join(joined) if joined else '')
        # what the fight must leave besides the dead (spec 'lines', each a pattern and its words: a body searched, the
        # item it carried taken), each a line of the stage
        missing = [what for rx, what in spec.get('lines', ()) if not any(re.search(rx, t) for t in texts(st))]
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (rung 77, since v0.0.75-dev13): a fight whose loot writes a journal by the
        # item's own script (spec 'journal', the quest and its index: Sunder's ouch_sunder writes C0_Act_C 15 the
        # first frame it is carried; Dagoth Vemyn's death writes none) holds that index's Event line too, so the index
        # the chart counts for the rung (tools/macro_library.py chart_cover reads each stage's 'journal') is one this
        # verdict saw written, never one only declared
        if spec.get('journal'):
            quest, index = spec['journal']
            if not any(re.match(r'^Event: Journal updated \(id: %s, index %d\)' % (re.escape(quest), index), t)
                       for t in texts(st)):
                missing.append('%s %d (Event: Journal updated)' % (quest, index))
        if missing:
            return self.no(None, st.id, 'after the fight, no line for %s' % ', '.join(missing))
        self.fights.append((st.id, len(met), len(spec['foes'])))
        self.yes(None, st.id, 'a fight played, outside the ladder: fought %s; all %d read dead%s%s%s (the master: %s)' % (
            ', '.join('%s (reference %d)' % (spec['foes'][r], r) for r in met), len(spec['foes']), killed,
            ''.join('; %s' % what for _, what in spec.get('lines', ())),
            '; %s %d written' % tuple(spec['journal']) if spec.get('journal') else '', spec['master']))

    @staticmethod
    def not_killed_by_player(spec, st):
        """QUEST-VERDICT-FIGHT-KILLER-UNREAD-76: the foes of fight stage ST (spec 'foes', reference -> id) with no line
        of the player's kill of them in the stage, as 'ID REFERENCE' words, and the actors of spec 'joins' who died in
        the stage (their Death line) and were killed by the player (an actor of 'joins' who died by another hand is
        among the first). The line's reference decides; its id is only read back."""
        said = texts(st)
        kills = {int(m.group('ref')) for m in (PLAYER_KILL.match(t) for t in said) if m}
        deaths = {int(m.group('ref')) for m in (DIED.match(t) for t in said) if m}
        unkilled = ['%s %d' % (i, r) for r, i in sorted(spec['foes'].items()) if r not in kills] \
            if spec.get('by_player') else []
        joined = []
        for r, i in sorted(spec.get('joins', {}).items()):
            if r in deaths and r not in spec['foes']:
                (joined if r in kills else unkilled).append('%s %d' % (i, r))
        return unkilled, joined

    def fight_placed(self, spec, st):
        """A fight stage whose foes a script placed during the run (spec 'placed': record id -> words, in place of
        'foes': no master reference is theirs; STORYLINE-SMOKE-STACK-73, Tribunal's assassin that dbattackScript places
        beside the sleeper): each foe engaged by the fight under its record id (the enemy line's last field,
        engine/aga/src/aw_fight.c enemy_take, id_of), read dead after it by that id (a completed waitfor dead step), and
        the stage's 'lines' and 'journal' as for the foes of the master."""
        placed = {i.casefold(): w for i, w in spec['placed'].items()}
        met = {}
        for t in texts(st):
            m = ENEMY.match(t)
            if m and m.group('kind').casefold() in placed:
                met.setdefault(m.group('kind').casefold(), int(m.group('ref')))
        if not met:
            return self.no(None, st.id, 'none of the %d placed foes fought (%s)' % (len(placed), ', '.join(
                sorted(spec['placed']))))
        alive = [i for i in sorted(spec['placed']) if not completed(st, 'waitfor dead "%s"' % i)]
        if alive:
            return self.no(None, st.id, 'not read dead after the fight: %s' % ', '.join(alive))
        missing = [what for rx, what in spec.get('lines', ()) if not any(re.search(rx, t) for t in texts(st))]
        if spec.get('journal'):
            quest, index = spec['journal']
            if not any(re.match(r'^Event: Journal updated \(id: %s, index %d\)' % (re.escape(quest), index), t, re.I)
                       for t in texts(st)):
                missing.append('%s %d (Event: Journal updated)' % (quest, index))
        if missing:
            return self.no(None, st.id, 'after the fight, no line for %s' % ', '.join(missing))
        killed = ''
        if spec.get('by_player'):
            # QUEST-VERDICT-FIGHT-KILLER-UNREAD-76: the player's kill of each placed foe, by the reference the fight
            # engaged it under (a placed foe never engaged: by its record id)
            kills = [m for m in (PLAYER_KILL.match(t) for t in texts(st)) if m]
            unkilled = [i for i in sorted(spec['placed'])
                        if not any((int(m.group('ref')) == met[i.casefold()]) if i.casefold() in met
                                   else m.group('id').casefold() == i.casefold() for m in kills)]
            if unkilled:
                return self.no(None, st.id, 'dead, but not by the player\'s own blow, shot or spell: no "Event: Killed '
                                            'by the player" line (dbg events death) for %s' % ', '.join(
                                                '%s%s' % (i, ' %d' % met[i.casefold()] if i.casefold() in met else '')
                                                for i in unkilled))
            killed = ', each killed by the player\'s own blow, shot or spell (Event: Killed by the player)'
        self.fights.append((st.id, len(met), len(placed)))
        self.yes(None, st.id, 'a fight played, outside the ladder: fought %s; all %d read dead%s%s%s (the master: %s)' % (
            ', '.join('%s (%s, reference %d, placed in the run)' % (spec['placed'][i], i, met[i.casefold()])
                      for i in sorted(spec['placed']) if i.casefold() in met), len(placed), killed,
            ''.join('; %s' % what for _, what in spec.get('lines', ())),
            '; %s %d written' % tuple(spec['journal']) if spec.get('journal') else '', spec['master']))

    def stage_ambush(self, spec, st, failed):
        """A rest that a global script ends by placing an attacker beside the sleeper (STORYLINE-SMOKE-STACK-73:
        Tribunal's dbattackScript, the Dark Brotherhood's first attack): the bed rested in by the rest window's own
        rules, the rest taken again after every one the attacker does not end (a full night, a dream's box answered
        by the run's handler), at most spec 'most' rests. Rung 0 the journal before the first rest (spec 'before', a
        completed assert), 1 the place (spec 'map' asserted), 2 every rest by the rest window's own code (dbg rest's
        report and its OK line each, never its refusal, no more of them than spec 'most'), 6 the script's attack on
        the stage's last rest: its roll line (the assassin comes), the rest's end line naming the WakeUpPC of spec
        'script' and the placement of spec 'placed' by it, and the sleep scripts' line with a wake and a placement.
        Where a step failed, it decides the rung, after the rungs before it."""
        rung, why = self.classify_rest(spec, st, failed) if failed is not None else (None, '')
        quest, index = spec['before']
        lines = texts(st)
        after = [(no, t) for no, t in st.lines if REST_AFTER.match(t)]
        rested = after[0][0] if after else None
        if rung is None or rung > 0:
            before = [s for s in completed(st, 'assert journal %s = %d' % (quest, index))
                      if rested is None or s.no < rested]
            if not before:
                return self.no(0, st.id, 'no completed assert journal %s = %d before the first rest' % (quest, index))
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
        ends = [m for m in (REST_END.match(t) for t in lines) if m]
        causes = [m.group('cause') for m in (REST_ENDED.match(t) for t in lines) if m]
        if rung is None or rung > 2:
            refused = [m.group(0) for m in ends if m.group('result') == 'REFUSED']
            ran = [m for m in ends if m.group('result') == 'OK']
            if refused or not after or len(ran) < len(after):
                return self.no(2, st.id, refused[-1] if refused else 'no dbg rest report (its after and OK lines) '
                               'for each rest: %d after lines, %d OK lines' % (len(after), len(ran)))
            if len(after) > spec['most']:
                return self.no(2, st.id, '%d rests, more than the %d the stage allows' % (len(after), spec['most']))
            self.yes(2, st.id, '%d rest%s by the rest window\'s own code; the last: %s' % (
                len(after), '' if len(after) == 1 else 's', after[-1][1]))
        if rung == 2:
            return self.no(2, st.id, why)
        rolls = [t for t in lines if ASSASSIN.match(t)]
        script, who = spec['script'].casefold(), spec['placed'].casefold()
        attacks = [(m, p) for m in (PLACED_REST.match(t) for t in lines) if m and script in m.group('waker').casefold()
                   for p in PLACED_ONE.finditer(m.group('placed'))
                   if p.group('id').strip().casefold() == who and script in p.group('who').casefold()]
        wakes = [m for m in (SLEEP_WAKES.match(t) for t in lines) if m]
        if rung is None or rung > 6:
            earlier = '; the %d rest%s before it ended: %s' % (
                len(causes) - 1, '' if len(causes) == 2 else 's', ' | '.join(causes[:-1])) if len(causes) > 1 else ''
            if not rolls:
                return self.no(6, st.id, 'no roll of %s that brought the attacker in %d rest%s%s' % (
                    spec['script'], len(after), '' if len(after) == 1 else 's', earlier))
            if not attacks:
                return self.no(6, st.id, 'the roll said the attacker comes, but no rest end line names %s placed by '
                               '%s: %s' % (spec['placed'], spec['script'], causes[-1] if causes else 'no end line'))
            if not wakes or int(wakes[-1].group('wakes')) < 1 or int(wakes[-1].group('places')) < 1:
                return self.no(6, st.id, 'no sleep scripts line with a WakeUpPC and a placement on the last rest: %s'
                               % (wakes[-1].group(0) if wakes else 'none'))
            m, p = attacks[-1]
            self.yes(6, st.id, '%s; %s (reference %s) placed by %s from %s after %s of %s hours%s (the master: %s)' % (
                rolls[-1], p.group('id').strip(), p.group('ref'), p.group('verb'), p.group('who'), m.group('done'),
                m.group('of'), earlier, spec['master']))
        if rung is not None:
            self.no(rung, st.id, why)

    def stage_search(self, spec, st, failed):
        """A body searched for an item whose script moves a journal once the player carries it, outside the ladder
        like a fight stage (STORYLINE-SMOKE-STACK-73: the assassin's ebony dart, which db_assassinScript and the dart's
        own dbdartScript turn into TR_DBAttack 20 while TR_DBAttack is 10). The body (spec 'body', its record id) is
        opened and emptied by dbg npcloot's Take All (its first line names the body, its OK line says it was looted).
        The record leaves two outcomes, both played: the item was on the body, its Item added line, the journal's
        Event line (spec 'journal') and the index read after it; or it was not (thrown in the fight: the Take All took
        everything else), no journal line for that quest, and the index the stage before left read (spec
        'without')."""
        if failed is not None:
            return self.no(None, st.id, 'step failed: %s%s' % (failed.shown(), self.interrupted(failed)))
        lines, body, item = texts(st), spec['body'].casefold(), spec['item'].casefold()
        opened = [m for m in (LOOT_BODY.match(t) for t in lines) if m and m.group('id').casefold() == body]
        if not opened:
            return self.no(None, st.id, 'no dbg npcloot line names the body of %s' % spec['body'])
        looted = [t for t in lines if LOOT_OK.match(t) and LOOT_OK.match(t).group('ref') == opened[0].group('ref')]
        if not looted:
            return self.no(None, st.id, 'no dbg npcloot OK line for the body of %s (reference %s): %s' % (
                spec['body'], opened[0].group('ref'), next((t for t in lines if t.startswith('dbg npcloot: FAILED')),
                                                          'no FAILED line either')))
        quest, index = spec['journal']
        taken = [t for t in lines if re.match(r'^Event: Item added \(id: %s, count \d+' % re.escape(item), t, re.I)]
        moved = [t for t in lines if JOURNAL.match(t) and JOURNAL.match(t).group('quest').casefold() == quest.casefold()]
        if taken:
            if not any(int(JOURNAL.match(t).group('index')) == index for t in moved):
                return self.no(None, st.id, '%s taken (%s), but no Event line for %s %d' % (spec['item'], taken[0],
                                                                                          quest, index))
            read = completed(st, 'waitfor journal %s = %d' % (quest, index))
            if not read:
                return self.no(None, st.id, 'no completed waitfor journal %s = %d after the item was taken' % (
                    quest, index))
            outcome = '%s on the body, taken: %s; %s; %s' % (spec['item'], taken[0], moved[-1], read[-1].shown())
        else:
            if not spec.get('without'):     # the item is always on the body (it is no thrown weapon): never a pass
                return self.no(None, st.id, '%s not on the body of %s (no Item added line for it)' % (
                    spec['item'], spec['body']))
            q, i = spec['without']
            if moved:
                return self.no(None, st.id, '%s not on the body, yet the journal moved: %s' % (spec['item'], moved[0]))
            read = completed(st, 'assert journal %s = %d' % (q, i))
            if not read:
                return self.no(None, st.id, 'no completed assert journal %s = %d with %s not on the body' % (
                    q, i, spec['item']))
            outcome = '%s not on the body (the Take All took the rest); %s' % (spec['item'], read[-1].shown())
        self.yes(None, st.id, 'a body searched, outside the ladder: %s (reference %s) emptied: %s; %s (the master: %s)'
                 % (spec['body'], opened[0].group('ref'), looted[-1], outcome, spec['master']))

    def stage_bodies(self, spec, st, failed):
        """Bodies fought and emptied on a played levelling rung, outside the ladder like a fight stage, played, never an
        intervention (STORYLINE-SMOKE-STACK-73: the Manor District's Dark Brotherhood assassins, whose armour the next
        stage sells for the gold of paid training). Spec 'bodies' {the game's reference: what the master places there};
        spec 'take' ((record id, count), ...): what the bodies give together. Its evidence: for each reference an OK line
        naming it, of dbg npcattack (fought with the player's keys, his body emptied by Take All: its end "looted") or of
        dbg npcloot (one dead already, fought on the way or before the rung, emptied by Take All); for each thing of spec
        'take' the stage's Item added lines (dbg events item) adding up to at least its count; and the bounty read at 0
        after each body (a completed assert bounty = 0 a body: no one was struck before he attacked)."""
        if failed is not None:
            return self.no(None, st.id, 'step failed: %s%s' % (failed.shown(), self.interrupted(failed)))
        lines, emptied = texts(st), {}
        for t in lines:
            m = SLAIN.match(t)
            if m and m.group('ok') == 'OK' and m.group('end') == 'looted':
                emptied.setdefault(int(m.group('ref')), 'fought and emptied: ' + t)
                continue
            m = LOOT_OK.match(t)
            if m:
                emptied.setdefault(int(m.group('ref')), 'found dead and emptied: ' + t)
        missing = [r for r in sorted(spec['bodies']) if r not in emptied]
        if missing:
            return self.no(None, st.id, 'no OK line of dbg npcattack (its body looted) or dbg npcloot names %s' % (
                ', '.join('reference %d, %s' % (r, spec['bodies'][r]) for r in missing)))
        added = {}
        for t in lines:
            m = re.match(r'^Event: Item added \(id: (?P<id>[^,]+), count (?P<n>\d+)', t)
            if m:
                added[m.group('id').casefold()] = added.get(m.group('id').casefold(), 0) + int(m.group('n'))
        short = [(i, n) for i, n in spec['take'] if added.get(i.casefold(), 0) < n]
        if short:
            return self.no(None, st.id, 'the bodies gave too few: %s (Event: Item added lines)' % ', '.join(
                '%s %d of %d' % (i, added.get(i.casefold(), 0), n) for i, n in short))
        clean = completed(st, 'assert bounty = 0')
        if len(clean) < len(spec['bodies']):
            return self.no(None, st.id, 'the bounty read at 0 after %d of the %d bodies (a completed assert bounty = 0 '
                                        'after each)' % (len(clean), len(spec['bodies'])))
        self.fights.append((st.id, len(emptied), len(spec['bodies'])))
        self.yes(None, st.id, 'bodies fought and emptied, outside the ladder: %s; taken: %s; the bounty 0 after each '
                              '(the master: %s)' % (
                                  '; '.join('reference %d (%s), %s' % (r, spec['bodies'][r], emptied[r])
                                            for r in sorted(spec['bodies'])),
                                  ', '.join('%s %d' % (i, added[i.casefold()]) for i, _ in spec['take']),
                                  spec['master']))

    def stage_moved(self, spec, st, failed):
        """The player moved by a script, no door and no move of the run's own (STORYLINE-SMOKE-STACK-73: Asciene Rane's
        transport to Mournhold, MHTransportScript's Player->PositionCell into the Royal Palace's Reception Area, started
        by her answer): rung 6, the script's move. The stage's steps only wait and read: none moves the player or uses
        anything (MOVER: dbg goto, dbg interact, dbg tp, dbg recall, coc, the movement keys), and no door's use line is
        in its lines; the index that started the script read first (spec 'after', a completed assert journal), then the
        room the script puts the player in waited for (spec 'map', a completed waitfor map after it) and its load. Where
        a step failed, the move did not come or its room did not load: rung 6 with the step's words."""
        quest, index = spec['after']
        if failed is not None:
            return self.no(6, st.id, 'step failed: %s%s (the master: %s)' % (failed.shown(), self.interrupted(failed),
                                                                            spec['master']))
        moves = [s for s in st.steps if s.state != 'skipped' and MOVER.match(s.text)]
        if moves:
            return self.no(6, st.id, 'a step of the run moves the player in a script\'s move: %s' % moves[0].shown())
        doors = [t for t in texts(st) if t.startswith('interact: done: door used')]
        if doors:
            return self.no(6, st.id, 'a door was used in a script\'s move: %s' % doors[0])
        before = completed(st, 'assert journal %s = %d' % (quest, index))
        if not before:
            return self.no(6, st.id, 'no completed assert journal %s = %d before the move' % (quest, index))
        there = [s for s in completed(st, 'waitfor map ' + spec['map']) if s.no > before[0].no]
        if not there:
            return self.no(6, st.id, 'no completed waitfor map %s after %s' % (spec['map'], before[0].shown()))
        loaded = [s for s in completed(st, 'waitfor loaded') if s.no > there[0].no]
        if not loaded:
            return self.no(6, st.id, 'no completed waitfor loaded after %s' % there[0].shown())
        self.yes(6, st.id, 'moved by %s, no step of the run\'s own and no door: %s; %s; %s (the master: %s)' % (
            spec['script'], before[0].shown(), there[0].shown(), loaded[0].shown(), spec['master']))

    def stage_near(self, spec, st, failed):
        """A journal index a script of the game sets once the player is near an object (STORYLINE-SMOKE-STACK-73: Old
        Mournhold's hideout markers, active_dbhideout, whose dbHideoutScript writes TR_DBHunt 1 within 512 units): rung
        1 the object's room (spec 'map', a completed assert map), 2 the player's own walk there (the stage's last goto
        done line reached, walked or run, never taken over by a teleport), 6 the script's run (the journal's Event line
        of the index in the stage, no step of the run's writing a journal itself, WRITES_JOURNAL, and a completed
        waitfor journal of the index), 7 and 8 the journal line and its notice. Where a step failed, it decides the rung:
        the room's assert 1, the walk and a fight on the way 2, any other (the wait for the index) 6."""
        quest, index = spec['journal']
        if failed is not None:
            t = failed.text
            rung = 1 if t.startswith('assert map') else 2 if t.startswith((
                'dbg goto', 'waitfor line "goto: done', 'dbg fightallhostiles', 'waitfor line "killed')) else 6
            return self.no(rung, st.id, 'step failed: %s%s (the master: %s)' % (failed.shown(), self.interrupted(failed),
                                                                               spec['master']))
        where = completed(st, 'assert map ' + spec['map'])
        if not where:
            return self.no(1, st.id, 'no completed assert map %s (the room of %s)' % (spec['map'], spec['object']))
        self.yes(1, st.id, where[-1].shown())
        walks = [t for t in texts(st) if t.startswith('goto: done: ')]
        if not walks or not walks[-1].startswith('goto: done: reached: '):
            return self.no(2, st.id, walks[-1] if walks else 'no goto done line: the player\'s walk to %s' %
                           spec['object'])
        if 'teleport-assisted' in walks[-1]:
            return self.no(2, st.id, 'the walk was taken over by a teleport: %s' % walks[-1])
        self.yes(2, st.id, walks[-1])
        own = [s for s in st.steps if s.state != 'skipped' and WRITES_JOURNAL.match(s.text)]
        if own:
            return self.no(6, st.id, 'a step of the run writes the journal itself: %s' % own[0].shown())
        hit = [t for t in texts(st) if JOURNAL.match(t) and JOURNAL.match(t).group('quest').casefold() ==
               quest.casefold() and int(JOURNAL.match(t).group('index')) == index]
        read = completed(st, 'waitfor journal %s = %d' % (quest, index))
        if not hit or not read:
            return self.no(6, st.id, 'no %s: %s did not find the player near %s (reference %d, within %d units)' % (
                ' and '.join(w for w, ok in (('Event line for %s index %d' % (quest, index), hit),
                                             ('completed waitfor journal %s = %d' % (quest, index), read)) if not ok),
                spec['script'], spec['object'], spec['ref'], spec['reach']))
        self.yes(6, st.id, 'set by %s on %s (reference %d) with the player within %d units, no step of the run\'s '
                           'writing it: %s; %s (the master: %s)' % (spec['script'], spec['object'], spec['ref'],
                                                                    spec['reach'], hit[0], read[-1].shown(),
                                                                    spec['master']))
        self.journal_rungs(spec, st, None)

    def stage_taunt(self, spec, st, failed):
        """A speaker taunted into a fight on the game's own Persuasion window (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung
        58: the war-loving Erabenimsun, the coordinator's decision of 2026-12-20: the Taunt row, never a debug Fight or
        attack): outside the ladder like a fight stage, played. dbg autodialogue guided persuade:taunt max M, in up to
        as many conversations as the macro's loop allows (aw_dialwin.c persuade: each try's outcome by the game's rules,
        then the speaker's Fight with the disposition read by AW_MwscriptSpeakerAggro, which makes it attack at 100).
        Its evidence (spec 'speaker' the record id, 'ref' its reference, 'map' the room): the place (a completed assert
        map), the taunt's try lines (none past the most a conversation allows), each conversation's OK line, the
        speaker's attack with its conversation as the cause (aw_events.c on_attack) after a try, and a completed waitfor
        hostile. A speaker that never attacks fails the stage by name with the numbers: the conversations, the tries,
        how many succeeded and the disposition from the first try to the last."""
        lines = texts(st)
        sid, who = 'persuade:taunt', spec['speaker']
        tries = [(no, m) for no, m in ((no, AD_TRY.match(t)) for no, t in st.lines) if m and m.group('step') == sid]
        talks = completed(st, 'dbg autodialogue guided ' + sid)
        won = sum(1 for _, m in tries if m.group('result') == 'success')
        numbers = '%d conversation%s, %d tries, %d succeeded%s' % (
            len(talks), '' if len(talks) == 1 else 's', len(tries), won,
            ', disposition %s to %s' % (tries[0][1].group('before'), tries[-1][1].group('after')) if tries else '')
        # the attack after the taunt began (the game prints it as the try's click is taken, before the try's line, or
        # as the talk ends): an attack line after the stage's first guided start of the step
        attack = re.compile(TAUNT_ATTACK % (re.escape(who), spec['ref']), re.I)
        began = [no for no, t in st.lines if t.startswith('Autodialogue: guided, ') and sid in t.split(': ', 2)[-1].split()]
        attacked = [no for no, t in st.lines if attack.search(t) and began and no > began[0]]
        if failed is not None:
            return self.no(None, st.id, '%s never attacked: %s; step failed: %s%s' % (
                who, numbers, failed.shown(), self.interrupted(failed)) if not attacked else
                'step failed: %s%s (%s attacked after %s)' % (failed.shown(), self.interrupted(failed), who, numbers))
        if not completed(st, 'assert map ' + spec['map']):
            return self.no(None, st.id, 'no completed assert map %s (the room of the taunt)' % spec['map'])
        if not tries:
            return self.no(None, st.id, 'no try line of %s on the Persuasion window' % sid)
        over = [m for _, m in tries if int(m.group('k')) > int(m.group('most'))]
        if over:
            return self.no(None, st.id, 'a try past the most a conversation allows: %s' % over[0].group(0))
        oks = [m for m in (AD_PERSUADED.match(t) for t in lines) if m and m.group('step') == sid]
        if len(oks) < len(talks):
            return self.no(None, st.id, '%d OK lines of %s for its %d conversations' % (len(oks), sid, len(talks)))
        if not attacked:
            return self.no(None, st.id, '%s never attacked: %s' % (who, numbers))
        if not completed(st, 'waitfor hostile'):
            return self.no(None, st.id, 'no completed waitfor hostile after %s\'s attack' % who)
        self.taunts.append((st.id, who, len(talks), len(tries), won, int(tries[0][1].group('before')),
                            int(tries[-1][1].group('after'))))
        self.yes(None, st.id, 'a taunt played on the Persuasion window, outside the ladder: %s; %s attacks: %s (the '
                              'master: %s)' % (numbers, who, dict(st.lines)[attacked[0]], spec['master']))

    def stage_cast(self, spec, st, failed):
        """A magic item the player uses between the rungs (a scroll read as the original reads it: selected as the
        Magic window's Magic Items select it, aw_magic select, then cast as the cast button casts it with magic ready,
        dbg cast now, the console's press of it, declared as the force-cast shortcut; the spell's own effect, never a
        debug one): outside the ladder like a fight stage (the item itself may come from a declared prep stage), named
        in the result line. Its evidence: the place it was cast in (a completed assert map spec
        'map'), the item's own use line (engine/aga/src/aw_cast.c use_item: 'Used NAME (cast once): N effects, K
        left.', NAME spec 'name'), the lines spec 'lines' names (what the spell did: a lock opened and the game's
        notice; where it leads), with spec 'active' each effect it lands read on the player after the use line, with
        its magnitude and seconds left, and with spec 'summon' the creature it calls up read beside the player
        (cast_effects; QUEST-VERDICT-CAST-EFFECT-UNREAD-76), and with spec 'to' the map it took the player to (a
        completed waitfor map after the use line: Divine Intervention). A failing step fails the run as it stands. A power (spec 'power', MSQ-FULL-
        GAMEPLAY-NO-SHORTCUTS-75, rung 63: the Nord's Woad) is no item and prints no use line (aw_cast.c cast_release
        says its cast only to the developer console): its evidence is its selection on the Magic window as a power (the
        window's done line, "a power") and the lines spec 'lines' names after it (its effect read on the player: GetEffect
        of the effect's game setting id). Spec 'tries' (rung 71, the coordinator's decision of 2026-12-20): the casts
        repeated until the lock reads 0, that many at most; when every one failed, the stage fails by name as the Open
        rolls' failure, with the casts counted and the lock read after each, never as an engine fault."""
        if failed is not None:
            # the loop's end fails, its until named in its detail (aw_exec.c: "not true after N tries")
            if spec.get('tries') and 'until line "lock 0 (' in failed.shown():
                said = texts(st)
                used = [t for t in said if CAST_USE.match(t) and CAST_USE.match(t).group('name') == spec['name']]
                reads = [m.group(2) for m in (SECURITY_LOCK.match(t) for t in said) if m]
                return self.no(None, st.id, 'the Open rolls failed: %d casts of %s (at most %d), the lock read %s; no '
                                            'line prints a cast\'s magnitude (engine/aga/src/aw_security.c lock_effects '
                                            'rolls it), so the rolls are read by the lock alone: the game\'s roll, not '
                                            'an engine fault; %s' % (len(used), spec['name'], spec['tries'],
                                                                     ', '.join(reads) or 'nowhere', failed.shown()))
            # a bounty after the casts (rung 71, the coordinator's decision of 2026-12-20: reported with who saw it and
            # where, never hidden): the last crime's lines the stage read (aw_placed crime: the crime, the player's
            # place, each witness by name and place) named with the failed step
            crime = crime_lines(texts(st)) if failed.text.startswith('assert bounty ') else []
            return self.no(None, st.id, 'step failed: %s%s%s' % (failed.shown(), self.interrupted(failed), (
                '; the crime read after the casts (aw_placed crime): %s' % '; '.join(crime)) if crime else ''))
        where = completed(st, 'assert map ' + spec['map'])
        if not where:
            return self.no(None, st.id, 'no completed assert map %s (the place of the cast)' % spec['map'])
        if spec.get('power'):
            picked = [(no, m) for no, m in ((no, SELECT_DONE.match(t)) for no, t in st.lines)
                      if m and m.group('id') == spec['item'].lower() and m.group('kind') == 'a power']
            if not picked:
                return self.no(None, st.id, 'no Magic window selection of %s as a power ("magic: select: done: %s ..., '
                                            'a power, ...")' % (spec['item'], spec['item'].lower()))
            after = [t for no, t in st.lines if no > picked[-1][0]]
            missing = [what for rx, what in spec.get('lines', ()) if not any(re.search(rx, t) for t in after)]
            if missing:
                return self.no(None, st.id, 'after the power\'s selection, no line for %s' % ', '.join(missing))
            self.casts.append((st.id, spec['item']))
            return self.yes(None, st.id, 'a power cast, outside the ladder: %s; %s%s (the master: %s)' % (
                picked[-1][1].group(0), where[-1].shown(), ''.join('; %s' % what for _, what in spec.get('lines', ())),
                spec['master']))
        used = [(no, m) for no, m in ((no, CAST_USE.match(t)) for no, t in st.lines)
                if m and m.group('name') == spec['name']]
        if not used:
            return self.no(None, st.id, 'no use line for %s ("Used %s (cast once): ...")' % (spec['item'], spec['name']))
        said = texts(st)
        missing = [what for rx, what in spec.get('lines', ()) if not any(re.search(rx, t) for t in said)]
        if missing:
            return self.no(None, st.id, 'after the cast, no line for %s' % ', '.join(missing))
        fault, read = self.cast_effects(spec, st, used[-1])
        if fault:
            return self.no(None, st.id, fault)
        there = ''
        if spec.get('to'):
            arrived = [s for s in completed(st, 'waitfor map ' + spec['to']) if s.no > used[-1][0]]
            if not arrived:
                return self.no(None, st.id, 'no completed waitfor map %s after "%s"' % (spec['to'],
                                                                                      used[-1][1].group(0)))
            there = '; %s' % arrived[-1].shown()
        # DBG-WINDOW-KEYS-75: selected with the Magic window's own keys (dbg magic select), named with the cast; the
        # console's selection (aw_magic select) leaves no such line
        chosen = [m for m in (SELECT_DONE.match(t) for t in said) if m and m.group('id') == spec['item'].lower()]
        # MAGIC-SELECT-ITEM-NOT-EQUIPPED-75: with spec 'rearm' (a weapon's record id) the weapon is put back in hand
        # after the cast with the inventory window's equip key: its done line (worn 0 -> 1: the item's selection had put
        # it away, as the original's does) or the window's own "already worn" (the selection left it in hand), after
        # the use line, so the stage holds the same way before and after that fault is fixed
        if spec.get('rearm'):
            weapon = spec['rearm'].casefold()
            back = [t for no, t in st.lines if no > used[-1][0] and (
                (USE_DONE.match(t) and USE_DONE.match(t).group('how') == 'equip' and
                 USE_DONE.match(t).group('id').casefold() == weapon and USE_DONE.match(t).group('c1') == '1') or
                (ALREADY_WORN.match(t) and ALREADY_WORN.match(t).group('id').casefold() == weapon))]
            if not back:
                return self.no(None, st.id, 'after the cast, no equip line for %s (its done line or "already worn")'
                               % spec['rearm'])
            self.rearmed.append((st.id, spec['rearm']))
            there += '; %s' % back[0]
        self.casts.append((st.id, spec['item']))
        self.yes(None, st.id, 'a magic item cast, outside the ladder: %s%s; %s%s%s%s (the master: %s)' % (
            '%s; ' % chosen[-1].group(0) if chosen else '', used[-1][1].group(0), where[-1].shown(),
            ''.join('; %s' % what for _, what in spec.get('lines', ())), read, there, spec['master']))

    @staticmethod
    def cast_effects(spec, st, use):
        """QUEST-VERDICT-CAST-EFFECT-UNREAD-76: what a magic item's use did on the player, read after its use line USE
        ((index, match)): ('', what was read) when it held, else (why it failed, ''). Spec 'active': each effect the
        master's record gives it, (number, least and most magnitude, seconds, its name), on the player's list of active
        effects (EFFECT_ON, the first read of SPELL_LIST after the use): an item's, with that magnitude and between 1 and
        its seconds left; an effect the list held before the use (the last read before it) reads more seconds left after
        it, so the use renewed it and the earlier one still running never counts. Spec 'renews' (an effect number): the
        list before the use held it (a second scroll renews the first one's, aw_effects.c AW_EffectsRecast; no second
        creature arrives). Spec 'summon' (dict: id, effect, arrives, within): with arrives, the creature's own arrival
        line after the use (SUMMON_ARRIVAL, by you); then its distance from the player read after it (the step
        '"ID"->getdistance player', "getdistance -> D", the original's units) at most within (SUMMON_NEAR, ours)."""
        if not spec.get('active'):
            return '', ''
        reads = step_output(st, SPELL_LIST)
        before = [lines for no, lines in reads if no < use[0]]
        after = [lines for no, lines in reads if no > use[0]]
        if not after:
            return ('after "%s", no read of the player\'s active effects (dbg cast spell list)' % use[1].group(0)), ''
        was = {}
        for m in (EFFECT_ON.match(t) for t in (before[-1] if before else ())):
            if m and m.group('item'):
                k = int(m.group('effect'))
                was[k] = max(was.get(k, -1), int(m.group('left')))
        now = [m for m in (EFFECT_ON.match(t) for t in after[0]) if m]
        if spec.get('renews') is not None and spec['renews'] not in was:
            held = [t.strip() for t in before[-1] if EFFECT_ON.match(t)] if before else None
            return ('before the use, the player\'s active effects held no effect %d of an item (%s): nothing for this '
                    'copy to renew' % (spec['renews'], ('; '.join(held) or 'no timed effect read') if held is not None
                                       else 'no read before the use')), ''
        got = []
        for number, low, high, secs, name in spec['active']:
            on = [m for m in now if int(m.group('effect')) == number and m.group('item') and
                  low <= int(m.group('mag')) <= high and 1 <= int(m.group('left')) <= secs and
                  int(m.group('left')) > was.get(number, -1)]
            if not on:
                seen = [m.group(0).strip() for m in now if int(m.group('effect')) == number]
                return ('after the use, no %s (effect %d) of the item on the player at magnitude %s with 1 to %d s left%s'
                        ': read %s' % (name, number, low if low == high else '%d to %d' % (low, high), secs,
                                       ', more than the %d s left before the use' % was[number] if number in was else '',
                                       '; '.join(seen) or 'none of it')), ''
            got.append('%s (effect %d) magnitude %s, %s s left%s' % (
                name, number, on[0].group('mag'), on[0].group('left'),
                ', renewed from %d s left' % was[number] if number in was else ''))
        read = '; on the player after the use (dbg cast spell list): %s' % ', '.join(got)
        sm = spec.get('summon')
        if sm:
            start = use[0]
            if sm['arrives']:
                came = [(no, m) for no, m in ((no, SUMMON_ARRIVAL.match(t)) for no, t in st.lines)
                        if m and no > use[0] and m.group('id') == sm['id'] and int(m.group('effect')) == sm['effect']]
                if not came:
                    return ('after the use, no arrival of %s ("Summon: %s (effect %d, reference R) by you.")' % (
                        sm['id'], sm['id'], sm['effect'])), ''
                start = came[0][0]
                read += '; %s' % came[0][1].group(0)
            asked = '"%s"->getdistance player' % sm['id']
            dist = [float(m.group('v')) for no, lines in step_output(st, (asked,)) if no > start
                    for m in (CON_READ.match(t) for t in lines) if m and m.group('fn') == 'getdistance']
            if not dist:
                return ('after the %s, no read of %s beside the player (%s: "getdistance -> D")' % (
                    'arrival' if sm['arrives'] else 'use', sm['id'], asked)), ''
            if dist[-1] > sm['within']:
                return ('%s read %g from the player after the %s (getdistance), farther than %d (ours, not the '
                        'original\'s: placed 120 in front, then it follows)' % (
                            sm['id'], dist[-1], 'arrival' if sm['arrives'] else 'use', sm['within'])), ''
            read += '; %s %g from the player (getdistance, at most %d)' % (sm['id'], dist[-1], sm['within'])
        return '', read

    def stage_bless(self, spec, st, failed):
        """A pillar's blessing bought as the player buys it (rung 75, MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: each pillar its
        own checked step): the pillar used (its script's first box, "Would you like to make a donation ...", Yes
        pressed; its second, "What blessing do you ask for?", the saint's blessing pressed, its fourth button), both
        boxes' buttons found under the pointer by the screen report and pressed (quests/main/seg_box_blessing, the run's
        message box handler). Its evidence: the place (a completed assert map spec 'map'), both boxes by the pillar's
        script on reference spec 'ref' (dbg events on box: "Message box (by ...; buttons N: ...)" and "Message box
        button (by ...; pressed K of N: [LABEL]; ...)"), the purse read before the first box and after the second
        fallen by the donation spec 'donation' (the script's Player->RemoveItem Gold_001: 35 for one who is no member of
        the Temple), the spell spec 'spell' read on the player after the press (GetSpellEffects 1; before it, read and
        named: 0, or 1 when the pillar blesses again before the last one ran out), and the lines spec 'lines' names.
        Outside the ladder like a purchase; a failing step fails the run as it stands.
        A shrine whose one box is the whole choice (rung 76's Ghostgate Shrine, its script shrineGhostgate: "Would you
        like to donate a Soul Gem and ask for a blessing?", Yes and No): spec 'choice' None, the Yes is the blessing; it
        takes spec 'gift' (ITEM, N) in place of gold (its Event: Item removed line after the Yes), and the purse is not
        judged."""
        if failed is not None:
            return self.no(None, st.id, 'step failed: %s%s' % (failed.shown(), self.interrupted(failed)))
        where = completed(st, 'assert map ' + spec['map'])
        if not where:
            return self.no(None, st.id, 'no completed assert map %s (%s)' % (
                spec['map'], 'the Temple of the pillars' if 'gift' not in spec else 'the shrine\'s place'))
        mine = 'reference %d' % spec['ref']
        boxes = [(no, m) for no, m in ((no, BOX_SHOWN.match(t)) for no, t in st.lines) if m and mine in m.group('by')]
        pressed = [(no, m) for no, m in ((no, BOX_PRESSED.match(t)) for no, t in st.lines)
                   if m and mine in m.group('by')]
        yes = [(no, m) for no, m in pressed if (m.group('k'), m.group('n'), m.group('label')) == ('1', '2', 'Yes')]
        if not boxes or not yes:
            return self.no(None, st.id, 'no box of the %s\'s script on %s answered Yes ("Message box (by ...%s; '
                                        'buttons 2: [Yes] [No]; ..." and "Message box button (by ...; pressed 1 of 2: '
                                        '[Yes]; ...")' % ('pillar' if 'gift' not in spec else 'shrine', mine, mine))
        if spec.get('choice', 4) is None:
            chose = yes
        else:
            chose = [(no, m) for no, m in pressed if no > yes[0][0] and m.group('k') == '4' and m.group('label') ==
                     spec['label']]
        if not chose:
            return self.no(None, st.id, 'after the Yes, no press of the saint\'s blessing on the pillar\'s second box '
                                        '("Message box button (by ...%s; pressed 4 of N: [%s]; ...")' % (
                                            mine, spec['label']))
        golds = [(no, int(m.group('gold'))) for no, m in ((no, GOLD_READ.match(t)) for no, t in st.lines) if m]
        before = [g for no, g in golds if no < boxes[0][0]]
        after = [g for no, g in golds if no > chose[-1][0]]
        if 'gift' in spec:
            item, count = spec['gift']
            given = [t for no, t in st.lines if no > chose[-1][0] and re.match(
                r'^Event: Item removed \(id: %s, count %d\b' % (re.escape(item), count), t, re.I)]
            if not given:
                return self.no(None, st.id, 'after the Yes, no %d %s taken (Event: Item removed (id: %s, count %d, ...))'
                                            % (count, item, item, count))
            paid = '%d %s' % (count, item)
        else:
            if not before or not after:
                return self.no(None, st.id, 'no purse read %s the boxes (player->getitemcount gold_001: "getitemcount '
                                            'gold_001 -> N")' % ('before' if not before else 'after'))
            if before[-1] - after[-1] != spec['donation']:
                return self.no(None, st.id, 'the purse fell from %d to %d, not by the donation %d (the pillar\'s '
                                            'script: Player->RemoveItem Gold_001 %d)' % (
                                                before[-1], after[-1], spec['donation'], spec['donation']))
            paid = '%d gold' % (before[-1] - after[-1])
        reads = [(no, int(m.group('n'))) for no, m in ((no, SPELL_READ.match(t)) for no, t in st.lines)
                 if m and m.group('spell').casefold() == spec['spell'].casefold()]
        first = [n for no, n in reads if no < boxes[0][0]]
        last = [n for no, n in reads if no > chose[-1][0]]
        if not last or last[-1] != 1:
            return self.no(None, st.id, 'after the blessing, %s on the player (GetSpellEffects %s: %s)' % (
                'no read of %s' % spec['spell'] if not last else 'not active', spec['spell'],
                'not read' if not last else last[-1]))
        said = texts(st)
        missing = [what for rx, what in spec.get('lines', ()) if not any(re.search(rx, t) for t in said)]
        if missing:
            return self.no(None, st.id, 'no line for %s' % ', '.join(missing))
        self.blessings.append((st.id, spec['label'], paid))
        self.yes(None, st.id, 'a %s\'s blessing, outside the ladder: %s; %s; %s; %s; GetSpellEffects %s %s -> 1%s (the '
                              'master: %s)' % (
                                  'pillar' if 'gift' not in spec else 'shrine', where[-1].shown(), yes[0][1].group(0),
                                  chose[-1][1].group(0), 'the purse %d -> %d' % (before[-1], after[-1])
                                  if 'gift' not in spec else 'given: %s' % paid,
                                  spec['spell'], 'not read' if not first else first[-1],
                                  ''.join('; %s' % what for _, what in spec.get('lines', ())), spec['master']))

    def stage_repair(self, spec, st, failed):
        """The player's own gear repaired with the repair tools carried, as the player repairs it (rung 75: dbg
        inventory repair, REPAIR-ALL-WORD-75: each tool used from the inventory window with its own keys, its repair
        list worked with Home, Down and Enter, one try at a time): its start line (the damaged pieces, the tools and
        Armorer), its done line (all full, or out of tools with what is still damaged: both the game's outcome, named),
        the worn pieces' condition read before the start and after the end (dbg condition: "Condition: SLOT ID N/FULL"),
        and the tool spec 'tool' among the start's tools. A refusal or a failure of the word fails the stage."""
        if failed is not None:
            return self.no(None, st.id, 'step failed: %s%s' % (failed.shown(), self.interrupted(failed)))
        said = texts(st)
        bad = [t for t in said if REPAIR_FAILED.match(t)]
        if bad:
            return self.no(None, st.id, 'the repair word stopped: %s' % bad[0])
        start = [(no, m) for no, m in ((no, REPAIR_START.match(t)) for no, t in st.lines) if m]
        done = [(no, m) for no, m in ((no, REPAIR_DONE.match(t)) for no, t in st.lines) if m]
        if not start or not done:
            return self.no(None, st.id, 'no %s line of dbg inventory repair ("inventory: repair: %s: ...")' % (
                ('start', 'start') if not start else ('done', 'done')))
        if spec['tool'].casefold() not in start[0][1].group('tools').casefold():
            return self.no(None, st.id, 'the repair started without %s among its tools: %s' % (
                spec['tool'], start[0][1].group(0)))
        before = [t for no, t in st.lines if no < start[0][0] and CONDITION_READ.match(t)]
        after = [t for no, t in st.lines if no > done[-1][0] and CONDITION_READ.match(t)]
        if not before or not after:
            return self.no(None, st.id, 'no condition read %s the repair (dbg condition: "Condition: SLOT ID N/FULL")'
                           % ('before' if not before else 'after'))
        self.repairs.append((st.id, '%s: %s' % (done[-1][1].group('how'), done[-1][1].group('rest'))))
        self.yes(None, st.id, 'the gear repaired, outside the ladder: %s; %s; condition before: %s; after: %s' % (
            start[0][1].group(0), done[-1][1].group(0), '; '.join(before), '; '.join(after)))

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
        spec 'map' after it. Spec 'from_map': a speaker with nothing to say before the ride (a guild guide, a caravaner),
        walked up to in the stage itself, so the stage holds what a talk stage's first rungs hold: the speaker alive and
        the place (a completed waitfor alive of spec 'speaker' and assert map spec 'from_map'), and the window the use
        opened (the last interact done line: dialogue opened). Spec 'gold' (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): the
        player's gold read before the ride and after the arrival (player->getitemcount gold_001), lower by exactly the
        fare paid. Spec 'follower' (rung 56, an escort's ride): no fault of escort_faults in the stage, the menu's open
        counting the follower along (TRAVEL_ALONG: one or more), and the escort judged as one crossing of two "comes
        along" lines (the menu's and the ride's load), the follower read after the arrival; recorded among the
        escorts."""
        lines = texts(st)
        if failed is not None:
            if spec.get('follower'):
                fault = self.escort_faults(spec['follower'], 1, lines)
                if fault:
                    return self.no(None, st.id, 'step failed: %s%s; %s' % (failed.shown(), self.interrupted(failed),
                                                                        fault))
            seen = [t for t in lines if TRAVEL_FAILED.match(t) or AD_FAIL_STEP.match(t) or AD_FAIL.match(t)]
            return self.no(None, st.id, 'step failed: %s%s%s' % (failed.shown(), self.interrupted(failed),
                                                                 '; %s' % seen[-1] if seen else ''))
        approach = ''
        if spec.get('from_map'):
            alive = completed(st, 'waitfor alive "%s"' % spec['speaker'])
            here = completed(st, 'assert map ' + spec['from_map'])
            if not alive or not here:
                return self.no(None, st.id, 'no completed %s' % ' and '.join(
                    w for w, ok in (('waitfor alive "%s"' % spec['speaker'], alive),
                                    ('assert map %s' % spec['from_map'], here)) if not ok))
            used = ix_lines(lines, 'interact')
            if not used or used[-1][1] != 'dialogue opened':
                return self.no(None, st.id, 'the use did not open %s\'s window: %s' % (
                    spec['speaker'], used[-1][6] if used else 'no interact done line'))
            approach = '%s; %s; %s; ' % (alive[-1].shown(), here[-1].shown(), used[-1][6])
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
        town = [m for m in (TRAVEL_OPEN.match(t) for t in lines) if m and m.group('kind') == 'Silt Strider']
        if not opened and town:
            return self.town_ride(spec, st, approach + where[-1].shown() + '; ' + chosen[-1].group(0))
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
        gold = ''
        if spec.get('gold'):
            # the purse as the player sees it: read before the ride and after the arrival, lower by the fare paid
            reads = [(n, int(g.group('gold'))) for n, g in ((n, GOLD_READ.match(t)) for n, t in st.lines) if g]
            before = [g for n, g in reads if n < no]
            after = [g for n, g in reads if n > arrived[-1].no]
            if not before or not after:
                return self.no(None, st.id, 'no gold read %s (player->getitemcount gold_001)' % (
                    'before the ride' if not before else 'after the arrival'))
            if before[-1] - after[0] != int(m.group('paid')):
                return self.no(None, st.id, 'the gold read %d before the ride and %d after the arrival: %d less, not '
                                            'the %s gold paid' % (before[-1], after[0], before[-1] - after[0],
                                                                  m.group('paid')))
            gold = '; the gold %d before the ride, %d after the arrival' % (before[-1], after[0])
        along = ''
        if spec.get('follower'):
            # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 56: an escort's ride. The menu's open counts the followers who come
            # along (aw_scene.c travel_use: AW_AmbientFollowersOf's "comes along" and the "Travel: N follower(s) along"
            # line), the ride's load takes them as a door does (its own "comes along"), and the follower is read after
            # the arrival (escort: alive, following, its distance; the reads before it not counted). Left behind, out
            # of the scene or dead fails the ride by the fault, never a rerun.
            f = spec['follower']
            fault = self.escort_faults(f, 1, lines)
            if fault:
                return self.no(None, st.id, fault)
            counted = [a for a in (TRAVEL_ALONG.match(t) for t in lines) if a]
            if not counted or int(counted[-1].group('n')) < 1:
                return self.no(None, st.id, 'the travel menu opened with no follower along (%s): %s did not come' % (
                    counted[-1].group(0) if counted else 'no "Travel: N follower(s) along" line', f['id']))
            fault = self.escort(spec, st.id, [(1, [t for n, t in st.lines if n <= arrived[-1].no and not CON_READ.match(t)]
                                               + [t for n, t in st.lines if n > arrived[-1].no], 2)], ride=True)
            if fault:
                return self.no(None, st.id, fault)
            along = '; %s along: %s' % (f['id'], counted[-1].group(0))
        detail = 'a ride by %s\'s Travel service, outside the ladder: %s%s; %s; %s; %s; %s%s%s (the master: %s)' % (
            spec['speaker'], approach, where[-1].shown(), chosen[-1].group(0), row[-1].group(0), m.group(0),
            arrived[-1].shown(), gold, along, spec['master'])
        if not int(m.group('paid')):
            # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a ride is played with its fare paid from the player's gold; a row with no
            # fare takes the player there for nothing, as a teleport does
            return self.by_intervention(None, st.id, {'shortcut': 'teleport', 'fault': self.needs(
                spec) if spec.get('needs') else 'needs: a ride with its fare', 'what': 'the ride took no fare: %s' %
                m.group(0)}, detail)
        self.rides.append((st.id, spec['row'], int(m.group('paid'))))
        self.yes(None, st.id, detail)

    def town_ride(self, spec, st, before):
        """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the travel stage's menu was the town table (a silt strider's old fixed list,
        "travel: open: Silt Strider: ..."; BALMORA-STRIDER-TOWN-TABLE-ONLY-75): no fare, no hours, only a scene load to
        the row's town. Until the speaker offers his own rows there, its ride holds the stage only as an intervention, a
        teleport (needs: the stage's 'needs'), never a played ride; the row named and the arrival are still required."""
        lines = texts(st)
        rows = [m for m in (TRAVEL_TOWN_ROW.match(t) for t in lines) if m]
        rode = [(no, m) for no, m in ((no, TRAVEL_TOWN_DONE.match(t)) for no, t in st.lines) if m]
        if not rode:
            refused = [t for t in lines if TRAVEL_FAILED.match(t)]
            return self.no(None, st.id, 'no ride done line of the town table ("travel: ride: done: ... (silt '
                                        'strider)")%s' % ('; ' + refused[-1] if refused else ''))
        no, m = rode[-1]
        if m.group('label') != spec['row']:
            return self.no(None, st.id, 'the ride was not the row "%s": %s%s' % (spec['row'], m.group(0), (
                '; its rows: %s' % ', '.join('"%s"' % r.group('label') for r in rows)) if rows else ''))
        arrived = [s for s in completed(st, 'waitfor map ' + spec['map']) if s.no > no]
        if not arrived:
            return self.no(None, st.id, 'no completed waitfor map %s after "%s"' % (spec['map'], m.group(0)))
        self.by_intervention(None, st.id, {'shortcut': 'teleport', 'fault': self.needs(spec) if spec.get('needs') else
                                           'needs: %s\'s own travel rows' % spec['speaker'],
                                           'what': 'the town table\'s ride, no fare taken: %s' % m.group(0)},
                             'a ride by %s\'s town table, outside the ladder: %s; %s; %s (the master: %s)' % (
                                 spec['speaker'], before, m.group(0), arrived[-1].shown(), spec['master']))

    def stage_buy(self, spec, st, failed):
        """A purchase on a merchant's Barter page between the rungs (DBG-BARTER-BUY-BY-SCRIPT-75): dbg barter buy chooses
        the conversation's Barter row (the speaker's Service Refusal answers it) and the ware's row with the window's
        own keys, and the page's own trade takes the gold at its price (engine/aga/src/aw_dialwin.c trade, the haggle
        at the page's offer). Outside the ladder like a travel stage, played, never an intervention: a ware given
        (give-items) in the stage stays one (bypasses). Its evidence, for each ware spec 'wares' names ((record id,
        count), ...; or spec 'item' and 'count', 1 by default): the word's done lines for it in the stage, from spec
        'speaker', at least the count bought, and each line's own sums kept: the gold paid is the player's gold before
        less after, and the count carried went up by the count bought. Spec 'from_map': a merchant walked up to in the
        stage itself, so the stage holds the speaker alive, the place and the window its use opened, as a travel
        stage's does."""
        lines = texts(st)
        if failed is not None:
            seen = [t for t in lines if BUY_FAILED.match(t)]
            return self.no(None, st.id, 'step failed: %s%s%s' % (failed.shown(), self.interrupted(failed),
                                                                 '; %s' % seen[-1] if seen else ''))
        approach = self.merchant_approach(spec, st, lines)
        if approach is None:
            return None
        wares = spec.get('wares') or ((spec['item'], spec.get('count', 1)),)
        done = [m for m in (BUY_DONE.match(t) for t in lines) if m]
        for m in done:
            # the line's own sums: the gold paid is what left the player's purse, the count bought what came into it
            if int(m.group('g0')) - int(m.group('g1')) != int(m.group('paid')) or \
                    int(m.group('c1')) - int(m.group('c0')) != int(m.group('n')):
                return self.no(None, st.id, 'the purchase\'s sums do not hold (the gold paid is not the gold taken, or '
                                            'the count carried did not rise by the count bought): %s' % m.group(0))
            if spec.get('speaker') and m.group('who').casefold() != shown_name(spec['speaker']).casefold():
                return self.no(None, st.id, 'bought from %s, not %s: %s' % (m.group('who'), shown_name(spec['speaker']),
                                                                         m.group(0)))
        if spec.get('merchant_gold') is not None and done:
            problem = self.merchant_purse(spec['merchant_gold'], done, lines)
            if problem:
                return self.no(None, st.id, problem)
        bought, said = [], []
        for item, count in wares:
            mine = [m for m in done if m.group('id').casefold() == item.casefold()]
            got = sum(int(m.group('n')) for m in mine)
            if got < count:
                refused = [t for t in lines if BUY_FAILED.match(t)]
                return self.no(None, st.id, '%s bought %d of %d on the Barter page (no "barter: buy: done:" line for the '
                                            'rest)%s' % (item, got, count, '; ' + refused[-1] if refused else ''))
            bought.append((st.id, '%d %s' % (got, item), mine[-1].group('who'),
                           sum(int(m.group('paid')) for m in mine)))
            said += [m.group(0) for m in mine]
        self.purchases += bought
        self.yes(None, st.id, 'a purchase played on the Barter page, outside the ladder: %s%s (the master: %s)' % (
            approach, '; '.join(said), spec['master']))

    @staticmethod
    def merchant_purse(want, done, lines):
        """Spec 'merchant_gold' of a buy stage (rung 71, the coordinator's decision of 2026-12-20: a purchase is the
        release criterion's own path): the merchant's gold before the first trade is the master's figure WANT, each
        trade's gold went into his purse (his gold after it is his gold before it and the price) and the next trade
        starts from it, and the player's purse read by getitemcount before the trades and after them (GOLD_READ) fell
        by exactly what the page's lines took. The words of the first that does not hold, or None."""
        if int(done[0].group('m0')) != want:
            return 'the merchant\'s gold before the first trade is %s, not the master\'s %d: %s' % (
                done[0].group('m0'), want, done[0].group(0))
        for k, m in enumerate(done):
            if int(m.group('m1')) - int(m.group('m0')) != int(m.group('paid')) or \
                    (k and int(m.group('m0')) != int(done[k - 1].group('m1'))):
                return 'the merchant\'s gold did not take the trade\'s price, or the trade did not start from his ' \
                       'gold after the one before: %s' % m.group(0)
        at = [i for i, t in enumerate(lines) if BUY_DONE.match(t)]
        reads = [(i, int(r.group('gold'))) for i, r in ((i, GOLD_READ.match(t)) for i, t in enumerate(lines)) if r]
        before = [g for i, g in reads if i < at[0]]
        after = [g for i, g in reads if i > at[-1]]
        if not before or not after:
            return 'the player\'s purse is not read before and after the trades (player->getitemcount gold_001), so the ' \
                   'gold paid is not checked apart from the page\'s lines'
        paid = sum(int(m.group('paid')) for m in done)
        if before[-1] - after[0] != paid:
            return 'the player\'s purse fell by %d gold (getitemcount %d -> %d), not by the %d the page\'s lines took' % (
                before[-1] - after[0], before[-1], after[0], paid)
        return None

    def merchant_approach(self, spec, st, lines):
        """Spec 'from_map' of a buy or sell stage: a merchant walked up to in the stage itself, so the stage holds the
        speaker alive, the place and the window its use opened, as a travel stage's does. The evidence's words ('' with
        no 'from_map'), or None once the stage is judged failed."""
        if not spec.get('from_map'):
            return ''
        alive = completed(st, 'waitfor alive "%s"' % spec['speaker'])
        here = completed(st, 'assert map ' + spec['from_map'])
        if not alive or not here:
            self.no(None, st.id, 'no completed %s' % ' and '.join(
                w for w, ok in (('waitfor alive "%s"' % spec['speaker'], alive),
                                ('assert map %s' % spec['from_map'], here)) if not ok))
            return None
        used = ix_lines(lines, 'interact')
        if not used or used[-1][1] != 'dialogue opened':
            self.no(None, st.id, 'the use did not open %s\'s window: %s' % (
                spec['speaker'], used[-1][6] if used else 'no interact done line'))
            return None
        return '%s; %s; %s; ' % (alive[-1].shown(), here[-1].shown(), used[-1][6])

    def stage_sell(self, spec, st, failed):
        """A sale on a merchant's Barter page between the rungs (DBG-BARTER-SELL-BY-SCRIPT-75): dbg barter sell chooses
        the conversation's Barter row (the speaker's Service Refusal answers it), the Buy page's Sell row and the row of
        the player's thing with the window's own keys, and the page's own trade pays the price it offers (engine/aga/
        src/aw_dialwin.c trade, page 5: the merchant's gold asked, a thing stolen from it taken back, the haggle at the
        page's offer). Outside the ladder like a buy stage, played, never an intervention. Its evidence, for each thing
        spec 'wares' names ((record id, count), ...; or spec 'item' and 'count', 1 by default): the word's done lines
        for it in the stage, to spec 'speaker', at least the count sold, and each line's own sums kept: the gold
        received is the player's gold after less before and the merchant's gold before less after, and the count
        carried went down by the count sold. Spec 'merchant_gold' (a Max Sale over the merchant's purse): his gold before
        the sale is that figure, the sale paid all of it and left him 0, and the player's purse read by getitemcount
        before and after the sale (GOLD_READ) rose by exactly that. Spec 'purse' (sales of several things,
        STORYLINE-SMOKE-STACK-73: the gold of paid training earned in play): the player's purse, read by getitemcount
        before the first sale and after the last, rose by the sum the done lines paid. Spec 'from_map' as a buy
        stage's."""
        lines = texts(st)
        if failed is not None:
            seen = [t for t in lines if SELL_FAILED.match(t)]
            return self.no(None, st.id, 'step failed: %s%s%s' % (failed.shown(), self.interrupted(failed),
                                                                 '; %s' % seen[-1] if seen else ''))
        approach = self.merchant_approach(spec, st, lines)
        if approach is None:
            return None
        wares = spec.get('wares') or ((spec['item'], spec.get('count', 1)),)
        done = [m for m in (SELL_DONE.match(t) for t in lines) if m]
        for m in done:
            # the line's own sums: the gold received is what came into the player's purse and left the merchant's, the
            # count sold what left the player's things
            got = int(m.group('paid'))
            if int(m.group('g1')) - int(m.group('g0')) != got or int(m.group('m0')) - int(m.group('m1')) != got or \
                    int(m.group('c0')) - int(m.group('c1')) != int(m.group('n')):
                return self.no(None, st.id, 'the sale\'s sums do not hold (the gold received is not the gold added to '
                                            'the player\'s and taken from the merchant\'s, or the count carried did '
                                            'not fall by the count sold): %s' % m.group(0))
            if spec.get('speaker') and m.group('who').casefold() != shown_name(spec['speaker']).casefold():
                return self.no(None, st.id, 'sold to %s, not %s: %s' % (m.group('who'), shown_name(spec['speaker']),
                                                                         m.group(0)))
        if spec.get('merchant_gold') is not None and done:
            # a sale for the merchant's whole purse (Max Sale over his gold; the trade's sums are the release criterion of
            # v0.0.75): his gold before it is the master's figure, the sale took all of it (his gold after it 0), and the
            # player's own purse, read by getitemcount before and after the sale apart from the page's line, rose by
            # exactly what he had
            want = spec['merchant_gold']
            m = done[0]
            if int(m.group('m0')) != want or int(m.group('paid')) != want or int(m.group('m1')) != 0:
                return self.no(None, st.id, 'the sale did not take the merchant\'s whole purse of %d gold (the master\'s '
                                            'figure): his gold %s -> %s, paid %s: %s' % (
                                                want, m.group('m0'), m.group('m1'), m.group('paid'), m.group(0)))
            at = [i for i, t in enumerate(lines) if SELL_DONE.match(t)]
            reads = [(i, int(r.group('gold'))) for i, r in ((i, GOLD_READ.match(t)) for i, t in enumerate(lines)) if r]
            before = [g for i, g in reads if i < at[0]]
            after = [g for i, g in reads if i > at[-1]]
            if not before or not after:
                return self.no(None, st.id, 'the player\'s purse is not read before and after the sale (player->'
                                            'getitemcount gold_001), so the gold received is not checked apart from '
                                            'the page\'s line')
            if after[0] - before[-1] != want:
                return self.no(None, st.id, 'the player\'s purse rose by %d gold (getitemcount %d -> %d), not by the '
                                            'merchant\'s %d the sale paid' % (after[0] - before[-1], before[-1],
                                                                              after[0], want))
        purse = ''
        if spec.get('purse') and done:
            # the player's own purse, read by getitemcount apart from the page's lines, before the first sale and
            # after the last: it rose by what the sales paid together
            at = [i for i, t in enumerate(lines) if SELL_DONE.match(t)]
            reads = [(i, int(r.group('gold'))) for i, r in ((i, GOLD_READ.match(t)) for i, t in enumerate(lines)) if r]
            before = [g for i, g in reads if i < at[0]]
            after = [g for i, g in reads if i > at[-1]]
            paid = sum(int(m.group('paid')) for m in done)
            if not before or not after:
                return self.no(None, st.id, 'the player\'s purse is not read before the first sale and after the last '
                                            '(player->getitemcount gold_001), so the gold received is not checked '
                                            'apart from the page\'s lines')
            if after[0] - before[-1] != paid:
                return self.no(None, st.id, 'the player\'s purse rose by %d gold (getitemcount %d -> %d), not by the %d '
                                            'the sales paid' % (after[0] - before[-1], before[-1], after[0], paid))
            purse = 'the purse read %d before the first sale and %d after the last, %d gold more, the sales\' sum; ' % (
                before[-1], after[0], paid)
        sold, said = [], []
        for item, count in wares:
            mine = [m for m in done if m.group('id').casefold() == item.casefold()]
            got = sum(int(m.group('n')) for m in mine)
            if got < count:
                refused = [t for t in lines if SELL_FAILED.match(t)]
                return self.no(None, st.id, '%s sold %d of %d on the Barter page (no "barter: sell: done:" line for the '
                                            'rest)%s' % (item, got, count, '; ' + refused[-1] if refused else ''))
            sold.append((st.id, '%d %s' % (got, item), mine[-1].group('who'), sum(int(m.group('paid')) for m in mine)))
            said += [m.group(0) for m in mine]
        self.sales += sold
        self.yes(None, st.id, 'a sale played on the Barter page, outside the ladder: %s%s%s (the master: %s)' % (
            approach, purse, '; '.join(said), spec['master']))

    def stage_paidtrain(self, spec, st, failed):
        """Paid training on a played levelling rung (STORYLINE-SMOKE-STACK-73, AUTODIAL-NO-SERVICE-ROW-STEP-76): each
        lesson the trainer's conversation opened by the use key, his Training row and then the skill's row of the page
        picked by the row's name (dbg autodialogue guided service:training row:NAME: the window's own hover names the
        row before the press), the lesson the window's own (engine/aga/src/aw_dialwin.c: the price, the gold, the skill
        and the hours, as OpenMW trainingwindow.cpp). Outside the ladder like a buy stage, played, never an
        intervention. Spec 'speaker' and 'from_map' as a buy stage's (the trainer walked up to in the stage); spec
        'skill' the row's skill as the page draws it, spec 'lessons' how many, spec 'hours' the hours a lesson passes,
        spec 'rate' the gold a point of the player's base skill costs on this trainer's page (the original's
        iTrainingMod times the base, through his barter offer toward the player: the model's terms,
        tests/quest_ladder_data.py). Its evidence, for each lesson: the guided run's trained OK line for the skill, the
        gold paid the row's price and the gold the line took, the skill up by one from where the lesson before left
        it, the price the rate times the base, the spec's hours passed and the conversation ended (the original's
        lesson ends it); the purse read by getitemcount before and after it, down by the price; and the clock read by
        dbg time before and after it, on by the hours (and by less than an hour more: the window's steps)."""
        lines = texts(st)
        if failed is not None:
            seen = [t for t in lines if AD_FAIL_STEP.match(t) or AD_FAIL.match(t) or AD_REFUSED.match(t)]
            return self.no(None, st.id, 'step failed: %s%s%s' % (failed.shown(), self.interrupted(failed),
                                                                 '; %s' % seen[-1] if seen else ''))
        approach = self.merchant_approach(spec, st, lines)
        if approach is None:
            return None
        lessons = [(no, m) for no, m in ((no, TRAINED.match(t)) for no, t in st.lines) if m]
        if len(lessons) < spec['lessons']:
            seen = [t for t in lines if AD_FAIL_STEP.match(t) or AD_FAIL.match(t)]
            return self.no(None, st.id, '%d of the %d lessons of %s on %s\'s Training page (no trained OK line for '
                                        'the rest)%s' % (len(lessons), spec['lessons'], spec['skill'], spec['speaker'],
                                                         '; ' + seen[-1] if seen else ''))
        golds = [(no, int(m.group('gold'))) for no, m in ((no, GOLD_READ.match(t)) for no, t in st.lines) if m]
        clocks = [(no, int(m.group('h')) * 60 + int(m.group('m')))
                  for no, m in ((no, TIME_READ.match(t)) for no, t in st.lines) if m]
        said, paid, last = [], 0, None
        for k, (no, m) in enumerate(lessons):
            what = 'lesson %d of %d' % (k + 1, len(lessons))
            s0, s1, price = int(m.group('s0')), int(m.group('s1')), int(m.group('paid'))
            if m.group('skill').casefold() != spec['skill'].casefold():
                return self.no(None, st.id, '%s trained %s, not %s: %s' % (what, m.group('skill'), spec['skill'],
                                                                            m.group(0)))
            if int(m.group('price')) != price or int(m.group('g0')) - int(m.group('g1')) != price:
                return self.no(None, st.id, '%s: the gold paid is not the row\'s price or not the gold the line took: %s'
                               % (what, m.group(0)))
            if s1 != s0 + 1 or (last is not None and s0 != last):
                return self.no(None, st.id, '%s: the skill did not rise by one from where the lesson before left it (%s): '
                                            '%s' % (what, last if last is not None else 'the first', m.group(0)))
            if price != spec['rate'] * s0:
                return self.no(None, st.id, '%s: %d gold for base %d, not the original\'s %d (iTrainingMod 10 times the '
                                            'base through %s\'s barter offer: %d a point): %s' % (
                                                what, price, s0, spec['rate'] * s0, spec['speaker'], spec['rate'],
                                                m.group(0)))
            if float(m.group('hours')) != spec['hours'] or m.group('after') != 'closed':
                return self.no(None, st.id, '%s: %s hours passed and the conversation %s, not the original\'s %d hours '
                                            'with the conversation ended: %s' % (
                                                what, m.group('hours'), m.group('after'), spec['hours'], m.group(0)))
            before = lessons[k - 1][0] if k else -1
            after = lessons[k + 1][0] if k + 1 < len(lessons) else float('inf')
            g0 = [g for n, g in golds if before < n < no]
            g1 = [g for n, g in golds if no < n < after]
            if not g0 or not g1:
                return self.no(None, st.id, '%s: the purse is not read before and after it (player->getitemcount '
                                            'gold_001), so the price is not checked against the gold' % what)
            if g0[-1] - g1[0] != price:
                return self.no(None, st.id, '%s: the purse read %d before it and %d after: %d gold less, not the %d it '
                                            'cost' % (what, g0[-1], g1[0], g0[-1] - g1[0], price))
            c0 = [c for n, c in clocks if before < n < no]
            c1 = [c for n, c in clocks if no < n < after]
            if not c0 or not c1:
                return self.no(None, st.id, '%s: the clock is not read before and after it (dbg time), so the hours are '
                                            'not checked apart from the window\'s line' % what)
            gone = (c1[0] - c0[-1]) % 1440
            if not spec['hours'] * 60 <= gone < spec['hours'] * 60 + 60:
                return self.no(None, st.id, '%s: the clock read %02d:%02d before it and %02d:%02d after: %d minutes, not '
                                            'the %d hours a lesson passes' % (
                                                what, c0[-1] // 60, c0[-1] % 60, c1[0] // 60, c1[0] % 60, gone,
                                                spec['hours']))
            said.append('%s: %s; the purse %d to %d, the clock %02d:%02d to %02d:%02d' % (
                what, m.group(0), g0[-1], g1[0], c0[-1] // 60, c0[-1] % 60, c1[0] // 60, c1[0] % 60))
            paid, last = paid + price, s1
        first = int(lessons[0][1].group('s0'))
        self.lessons.append((st.id, len(lessons), spec['skill'], first, last, spec['speaker'], paid))
        self.yes(None, st.id, 'paid training played on the Training page, outside the ladder: %s%d lessons of %s from %d '
                              'to %d, %d gold in all (each %d a point of the base, the original\'s price), the purse and '
                              'the clock read around each; %s (the master: %s)' % (
                                  approach, len(lessons), spec['skill'], first, last, paid, spec['rate'],
                                  '; '.join(said), spec['master']))

    def stage_use(self, spec, st, failed):
        """A carried thing used or put on between the rungs, played (DBG-WINDOW-KEYS-75): dbg inventory use opens the
        inventory window with its own key and drinks a potion, eats an ingredient or casts a scroll with its use key, dbg
        inventory equip puts a thing on the same way, so the window does it with its own code (engine/aga/src/
        aw_worldui.c inventory_action) after the opening's own checks (AW_InventoryOpen). dbg consume and aw_inventory
        use (the consume shortcut) and aw_inventory equip (console-equip) stand in for that window and stay
        interventions wherever they run (bypasses). Outside the ladder like a buy stage, played, never an
        intervention. Its evidence, for each use spec 'uses' names ((use or equip, record id, count), ...; or spec
        'how' (use by default), 'item' and 'count', 1 by default): the word's done lines for it in the stage, at least
        the count, each line's own sums kept: a use took one from the count carried for each (carried before less after
        is the count used), an equip left it worn (worn 0 -> 1). A pass names it ("items used played: ...")."""
        lines = texts(st)
        if failed is not None:
            seen = [t for t in lines if WINDOW_FAILED.match(t)]
            return self.no(None, st.id, 'step failed: %s%s%s' % (failed.shown(), self.interrupted(failed),
                                                                 '; %s' % seen[-1] if seen else ''))
        uses = spec.get('uses') or ((spec.get('how', 'use'), spec['item'], spec.get('count', 1)),)
        done = [m for m in (USE_DONE.match(t) for t in lines) if m]
        for m in done:
            # the line's own sums: a use took one carried for each, an equip left the thing worn
            if m.group('how') == 'use' and (m.group('what') != 'carried' or
                                             int(m.group('c0')) - int(m.group('c1')) != int(m.group('n'))):
                return self.no(None, st.id, 'the use\'s sums do not hold (the count carried did not fall by the count '
                                            'used): %s' % m.group(0))
            if m.group('how') == 'equip' and (m.group('what') != 'worn' or m.group('c1') != '1'):
                return self.no(None, st.id, 'the equip did not leave it worn: %s' % m.group(0))
        played, said = [], []
        for how, item, count in uses:
            mine = [m for m in done if m.group('how') == how and m.group('id').casefold() == item.casefold()]
            got = sum(int(m.group('n')) for m in mine)
            if got < count:
                refused = [t for t in lines if WINDOW_FAILED.match(t)]
                return self.no(None, st.id, '%s %s: %d of %d with the inventory window\'s own keys (no "inventory: %s: '
                                            'done:" line for the rest)%s' % (how, item, got, count, how,
                                                                           '; ' + refused[-1] if refused else ''))
            played.append((st.id, '%s %d %s' % (how, got, item)))
            said += [m.group(0) for m in mine]
        self.uses += played
        self.yes(None, st.id, 'used with the inventory window\'s own keys, outside the ladder: %s (the master: %s)' % (
            '; '.join(said), spec['master']))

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
        window's own, full gameplay; a dbg rest or a dbg wait other than the stage's kind fails it. Spec 'days' in place
        of 'until' and 'clock': days a script counts, not an hour (hours_days)."""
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
        if spec.get('days'):
            return self.hours_days(spec, st, afters, verb)
        if spec.get('charge'):
            return self.hours_charge(spec, st, afters, verb)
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

    def hours_days(self, spec, st, afters, verb):
        """An hours stage of spec 'days' N: the days a speaker's own script counts (Nibani Maesa's NibaniMaesa adds one
        to localdaysPassed each time it finds Day changed, and her judgement needs two), passed in its cell by the rest
        window's own code. Its evidence, after stage_hours' (the place, every rest or wait the window's own): the dates
        from the first start line ("from DATE") to the last after line ("now DATE") N days apart or more, by the
        "(Day D)" count the dates carry; the script seen running over the days, spec 'script' (REF, NAME): a dbg mwscript
        call getlocal of REF before the first hours and one after each, its script NAME, local 0 (the day the script
        last saw: currentDay) changed after each (the hours pass over frames, so the script runs in them); and the
        journal held (spec 'holds', after the last). Recorded as the stage's hours, over N day changes."""
        lines = texts(st)
        starts = [(no, m) for no, m in ((no, HOURS_START.match(t)) for no, t in st.lines) if m]
        now = REST_NOW.search(afters[-1][1])
        if not starts or not now:
            return self.no(None, st.id, 'no dated %s: %s' % (verb, afters[-1][1] if not now else 'no start line'))
        first, last = int(starts[0][1].group('day')), int(DAY_COUNT.search(now.group('date')).group(1))
        if last - first < spec['days']:
            return self.no(None, st.id, 'the %ss passed %d day change%s, not %d: from %s to %s' % (
                verb, last - first, '' if last - first == 1 else 's', spec['days'], starts[0][1].group('date'),
                now.group('date')))
        ref, script = spec['script']
        reads = [(no, m) for no, m in ((no, GETLOCAL.match(t)) for no, t in st.lines) if m]
        none = [t for t in lines if t.startswith('dbg mwscript call getlocal: no script local')]
        if none:
            return self.no(None, st.id, 'the script\'s day was not read: %s' % none[0])
        mine = [(no, m) for no, m in reads if int(m.group('ref')) == ref and m.group('script').casefold() ==
                script.casefold()]
        before = [(no, m) for no, m in mine if no < starts[0][0]]
        if not before:
            return self.no(None, st.id, 'no dbg mwscript call getlocal %d (script %s) before the %ss' % (ref, script, verb))
        seen = [before[-1]]
        for i, (no, _) in enumerate(afters):
            end = afters[i + 1][0] if i + 1 < len(afters) else None
            read = [(n, m) for n, m in mine if n > no and (end is None or n < end)]
            if not read:
                return self.no(None, st.id, 'no dbg mwscript call getlocal %d after %s %d of %d' % (
                    ref, verb, i + 1, len(afters)))
            if read[0][1].group('value') == seen[-1][1].group('value'):
                return self.no(None, st.id, '%s\'s day did not change over %s %d of %d: local 0 = %s before and after '
                                            '(its script did not run in the hours)' % (
                                                script, verb, i + 1, len(afters), read[0][1].group('value')))
            seen.append(read[0])
        quest, index = spec['holds']
        moved = [t for t in lines if JOURNAL.match(t) and JOURNAL.match(t).group('quest').casefold() == quest.casefold()]
        if moved:
            return self.no(None, st.id, 'the hours moved the journal: %s' % moved[0])
        held = [s for s in completed(st, 'assert journal %s = %d' % (quest, index)) if s.no > afters[-1][0]]
        if not held:
            return self.no(None, st.id, 'no completed assert journal %s = %d after the last %s' % (quest, index, verb))
        self.hours.append((st.id, len(afters), verb, '%d day changes' % (last - first), None))
        self.yes(None, st.id, 'days passed by %ss, outside the ladder: %d %s%s by the rest window\'s own code, from %s to '
                              '%s (%d day changes); %s on reference %d saw each day: local 0 %s; %s (%s; the master: %s)'
                 % (verb, len(afters), verb, '' if len(afters) == 1 else 's', starts[0][1].group('date'),
                    now.group('date'), last - first, script, ref, ' -> '.join(m.group('value') for _, m in seen),
                    held[-1].shown(), spec['place'], spec['master']))

    def hours_charge(self, spec, st, afters, verb):
        """An hours stage of spec 'hours' N and spec 'charge' (NAME, LEAST): hours passed for a magic item's charge to
        come back (the game's own return over game time, fMagicItemRechargePerSecond 0.05, engine/aga/src/aw_wait.c),
        no clock and no script waited for. Its evidence, after stage_hours' (the place, every wait the window's own):
        the hours the after lines say passed ("H of A hours passed") summing to N or more; the item's charge read after
        the last (the Magic list's report, "Selected item: NAME, charge C of M") at LEAST or more, what the rung's casts
        after it need (read before the room that needs them); the journal held (spec 'holds', after the last)."""
        got = sum(int(m.group('got')) for m in (HOURS_GOT.search(t) for _, t in afters) if m)
        if got < spec['hours']:
            return self.no(None, st.id, 'the %ss passed %d hour%s, not %d' % (verb, got, '' if got == 1 else 's',
                                                                            spec['hours']))
        name, least = spec['charge']
        read = [(no, m) for no, m in ((no, CHARGE.match(t)) for no, t in st.lines)
                if m and no > afters[-1][0] and m.group('name') == name]
        if not read:
            return self.no(None, st.id, 'no charge read of %s after the last %s (the Magic list\'s "Selected item: %s, '
                                        'charge ...")' % (name, verb, name))
        charge = float(read[-1][1].group('c'))
        if charge < least:
            return self.no(None, st.id, 'the charge of %s read %s after the %ss, under the %d the rung\'s casts need: %s'
                           % (name, read[-1][1].group('c'), verb, least, read[-1][1].group(0)))
        quest, index = spec['holds']
        moved = [t for t in texts(st) if JOURNAL.match(t) and JOURNAL.match(t).group('quest').casefold() ==
                 quest.casefold()]
        if moved:
            return self.no(None, st.id, 'the hours moved the journal: %s' % moved[0])
        held = [s for s in completed(st, 'assert journal %s = %d' % (quest, index)) if s.no > afters[-1][0]]
        if not held:
            return self.no(None, st.id, 'no completed assert journal %s = %d after the last %s' % (quest, index, verb))
        self.hours.append((st.id, len(afters), verb, '%d hours' % got, None))
        self.yes(None, st.id, 'hours passed by %ss, outside the ladder: %d %s%s by the rest window\'s own code, %d hours; '
                              '%s, the %d the rung\'s casts need; %s (%s; the master: %s)' % (
                                  verb, len(afters), verb, '' if len(afters) == 1 else 's', got, read[-1][1].group(0),
                                  least, held[-1].shown(), spec['place'], spec['master']))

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
        opened (a completed waitfor screen dialogue after the journal line; last, as the game opens it last). Spec
        'window' False: a follower whose script opens no window (varvurSarethiScript: the index set when he is near his
        father, no ForceGreeting), so no rung 3; the index may then wait for a walk in that room after the use, whose
        failure is the script's rung 6. Where a step failed, it decides the rung, after the rungs before it in that
        order."""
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
            self.approach(spec, st, done[-1], done[-1][6] + ('; the door used, seen by the scene after its use said '
                                                             'nothing happened (%s)' % scene if scene else ''))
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
        if spec.get('window') is False:   # no window to judge: the follower's script opens none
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
        if spec.get('window') is False and t.startswith(('dbg goto', 'waitfor line "goto: done')) and \
                ix_lines(before, 'interact'):
            # the walk in the arrival's room to where the follower's script sets the index (near someone)
            walked = ix_lines(before, 'goto')
            return 6, why + '; the walk after the door to where %s\'s script sets the index did not end there%s' % (
                spec['follower'], '; ' + walked[-1][6] if walked else '')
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
            return 'QUEST RESULT FAIL evidence step %d %s (stage %s): %s' % (rung, EVIDENCE_STEPS[rung], stage, detail)
        walked = sum(1 for lg in self.legs if lg['kind'] != 'teleport-assisted')
        road = 'the road %d legs, %d without a teleport%s%s%s%s%s%s%s' % (
            len(self.legs), walked, '; character sheet read: %s' % ', '.join('%s (%s)' % s for s in self.sheets)
            if self.sheets else '', '; debug interventions: %s' % ', '.join(self.preps) if self.preps else '',
            '; skills trained in play: %s' % ', '.join('%s (%s)' % t for t in self.trained) if self.trained else '',
            '; gym levelling: %s' % ', '.join('%s (%s)' % g for g in self.gyms) if self.gyms else '',
            '; level-ups played: %s' % ', '.join('%s (level %d%s)' % (
                stage, level, ', %d woken first' % woken if woken else '') for stage, level, woken in self.levelups)
            if self.levelups else '',
            '; fights played: %s' % ', '.join('%s (%d of %d foes fought)' % f for f in self.fights)
            if self.fights else '',
            '; magic items cast: %s' % ', '.join('%s (%s)' % c for c in self.casts) if self.casts else '') + (
            '; character windows played: %s' % ', '.join('%s (%s)' % w for w in self.windows)
            if self.windows else '') + (
            '; services used: %s' % ', '.join('%s (Travel to %s, %d gold)' % r for r in self.rides)
            if self.rides else '') + (
            '; persuasions played: %s' % ', '.join('%s (%s: disposition %d to %d in %d tries, %d gold)' % p
                                                    for p in self.persuasions) if self.persuasions else '') + (
            '; taunts played: %s' % ', '.join(
                '%s (%s: %d conversation%s, %d tries, %d succeeded, disposition %d to %d, then attacked)' % (
                    s, who, n, '' if n == 1 else 's', tries, won, a, b) for s, who, n, tries, won, a, b in self.taunts)
            if self.taunts else '') + (
            '; load carried: %s' % ', '.join('%s (%.2f of %d, Strength %d x 5)' % (s, load, 5 * strength, strength)
                                             for s, load, strength in self.loads) if self.loads else '') + (
            '; swims played: %s' % ', '.join('%s (the weapon readied, the healing on at %s %%; in reach %s; fought: %s)'
                                             % s for s in self.swims) if self.swims else '') + (
            '; traps met: %s' % ', '.join('%s (%s on door %d, disarmed by %s: the lock read %d, health %g before the '
                                          'use and %g after)' % t for t in self.traps) if self.traps else '') + (
            '; purchases played: %s' % ', '.join('%s (%s from %s for %d gold)' % p for p in self.purchases)
            if self.purchases else '') + (
            '; sales played: %s' % ', '.join('%s (%s to %s for %d gold)' % p for p in self.sales)
            if self.sales else '') + (
            '; paid training played: %s' % ', '.join('%s (%d lessons of %s from %d to %d by %s for %d gold)' % t
                                                     for t in self.lessons) if self.lessons else '') + (
            '; items used played: %s' % ', '.join('%s (%s)' % u for u in self.uses) if self.uses else '') + (
            '; blessings played: %s' % ', '.join('%s (%s, %s)' % b for b in self.blessings)
            if self.blessings else '') + (
            '; repairs played: %s' % ', '.join('%s (%s)' % r for r in self.repairs) if self.repairs else '') + (
            '; hours passed by %s: %s' % (' and '.join(sorted({v + 's' for _, _, v, _, _ in self.hours}, reverse=True)),
                                          ', '.join('%s (%d %ss to %s, the clock to %s)' % h if h[4] else
                                                    '%s (%d %ss over %s)' % h[:4] for h in self.hours))
            if self.hours else '') + (
            '; escorts played: %s' % ', '.join(
                '%s (%s: the ride, came along at the travel menu and its load, health %g, %g units off after the '
                'arrival)' % (s, who, low, far) if ride else
                '%s (%s: %d leg%s, came along at %d door%s and map border%s, health at least %g, at most %g units off '
                'at a leg\'s end%s)' % (s, who, n, '' if n == 1 else 's', c, '' if c == 1 else 's', '' if c == 1 else 's',
                                        low, far, '' if deep is None else ', its feet never under %g on the water' % deep)
                for s, who, n, c, low, far, deep, ride in self.escorts) if self.escorts else '') + (
            '; not needed: %s' % ', '.join('%s (only on %s, not read)' % u for u in self.unneeded)
            if self.unneeded else '')
        if self.intervened:
            held = {}
            for stage, rung, shortcut, fault in self.intervened:
                rungs = held.setdefault((stage, shortcut, fault), [])
                if rung is not None and str(rung) not in rungs:
                    rungs.append(str(rung))
            # in the order of the quest's stages (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the rungs name them first, the
            # bypasses after the run)
            order = [s['id'] for s in self.quest['stages']]
            keys = sorted(held, key=lambda k: (order.index(k[0]) if k[0] in order else len(order), list(held).index(k)))
            return 'QUEST RESULT INTERVENED (not a played pass): %s held only by a declared intervention; the other ' \
                   'evidence steps 0 to 9 held; %s' % ('; '.join('stage %s%s by %s (%s)' % (
                       stage, ' evidence step%s %s' % ('s' if len(held[(stage, shortcut, fault)]) > 1 else '',
                                              ' and '.join(held[(stage, shortcut, fault)]))
                       if held[(stage, shortcut, fault)] else '', shortcut, fault)
                       for stage, shortcut, fault in keys), road)
        return 'QUEST RESULT PASS: evidence steps 0 to 9 held; %s' % road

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
            out.append('%s evidence step %s%s: %s: %s' % (stage, rung if rung is not None else '-',
                                                          ' ' + EVIDENCE_STEPS[rung] if rung is not None else '',
                                                          STATE[ok], detail))
        out.append(self.result_line())
        return out

    def as_json(self):
        rung, stage, detail = self.fail if self.fail else (None, None, None)
        return {'quest': self.run['name'], 'result': self.result(), 'rung': rung,
                'rung_name': EVIDENCE_STEPS.get(rung) if rung is not None else None, 'stage': stage, 'detail': detail,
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
                'trained': [{'stage': s, 'trained': t} for s, t in self.trained],
                'gyms': [{'stage': s, 'set': t} for s, t in self.gyms],
                'levelups': [{'stage': s, 'level': lv, 'woken': w} for s, lv, w in self.levelups],
                'fights': [{'stage': s, 'fought': n, 'foes': of} for s, n, of in self.fights],
                'casts': [{'stage': s, 'item': i} for s, i in self.casts],
                'windows': [{'stage': s, 'chosen': c} for s, c in self.windows],
                'sheets': [{'stage': s, 'sheet': w} for s, w in self.sheets],
                'rides': [{'stage': s, 'destination': d, 'paid': p} for s, d, p in self.rides],
                'purchases': [{'stage': s, 'bought': b, 'from': w, 'paid': p} for s, b, w, p in self.purchases],
                'sales': [{'stage': s, 'sold': b, 'to': w, 'received': p} for s, b, w, p in self.sales],
                'lessons': [{'stage': s, 'lessons': n, 'skill': k, 'from': a, 'to': b, 'trainer': w, 'paid': p}
                            for s, n, k, a, b, w, p in self.lessons],
                'persuasions': [{'stage': s, 'step': k, 'from': a, 'to': b, 'tries': n, 'paid': p}
                                for s, k, a, b, n, p in self.persuasions],
                'taunts': [{'stage': s, 'speaker': who, 'conversations': n, 'tries': t, 'succeeded': w, 'from': a,
                            'to': b} for s, who, n, t, w, a, b in self.taunts],
                'loads': [{'stage': s, 'load': load, 'strength': strength, 'capacity': 5 * strength}
                          for s, load, strength in self.loads],
                'swims': [{'stage': s, 'healing': int(h), 'in_reach': r, 'fought': f} for s, h, r, f in self.swims],
                'rearmed': [{'stage': s, 'weapon': w} for s, w in self.rearmed],
                'uses': [{'stage': s, 'used': u} for s, u in self.uses],
                'hours': [{'stage': s, 'by': v, 'count': n, 'until': u, 'clock': c} for s, n, v, u, c in self.hours],
                'escorts': [dict({'stage': s, 'follower': who, 'legs': n, 'crossings': c, 'lowest_health': low,
                                  'farthest': far, 'deepest': deep}, **({'ride': True} if ride else {}))
                            for s, who, n, c, low, far, deep, ride in self.escorts]}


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
