#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The macro library (MACRO-LIBRARY-73; tests/macros/README.md, the generated index docs/MACROS.md).

One organized library of every automated play test: the game's own scripts (.awdbg, run by the step executor:
engine/aga/src/aw_script.c), the test harness's sessions (.session, tools/engine_smoke.py; a pointer to an existing
session file is the file itself, never a copy) and stacks of entries run one after another (.stack). The folder is
the type (gym, mechanics, sweep, quests, routes, regression, smoke); every file starts with a typed header ("#%"
lines, tests/macros/macro.schema.json). An entry is run by its name (its path under tests/macros/ without the suffix)
the same way from the console (dbg script run NAME), from the harness (tools/engine_smoke.py --macro NAME, or the
session file "session" writes for any harness that takes --script) and from a test farm ("plan").

  macro_library.py check                   every file against the schema and the rules below; one line per refusal,
                                           exit 1 on any (the gate runs it: tests/test_macro_library.py)
  macro_library.py list [--type T] [--feature F] [--register ID] [--json]
  macro_library.py show NAME               the entry as the schema sees it: header and steps as typed records (JSON)
  macro_library.py index write|check       docs/MACROS.md, the index by type, feature, quest, register entry, last try and
                                           last pass, and the quest pages docs/macros/ (each quest's tries and outcome
                                           tree, from the tries ledger), and the checks of each feature row
                                           (docs/macros/features.md, counted in docs/macros/README.md: from the sweep
                                           list, the entries' features, the claims list and the ledger)
  macro_library.py session NAME [--out F]  the harness session that runs NAME (an .awdbg entry carries its files into
                                           the remote folder's awdbg/ and runs "script NAME"; a pointer is its file);
                                           [--saves DIR] for an entry that starts from a save: the saves a run of the
                                           entry it names kept (RUN/saves), its character's quicksave loaded first
  macro_library.py plan NAME               the runs of NAME (JSON): runner, file, start, budget, the commands in order
  macro_library.py batch NAME [NAME ...] | batch --untried [--lanes N] [--json]
                                           the batch that tries the entries named (a stack: its entries), or every
                                           entry with no try in the tries ledger: chains of runs, each by the runner
                                           its plan names (session, journey, lookbook), an entry that starts from a
                                           save after the entry that keeps it (that one put in for its saves); the
                                           entries not run alone with why (a stack, a macro with arguments, an entry
                                           called in play by others); the batch's time from the run times the ledger
                                           recorded, the budget where it has none (said so). A runner reads a try only
                                           from a run that ran: the runs after a rung that failed are not run
  macro_library.py catalogue [write DIR]   the game's script browser catalogue (awdbg/menu.idx: every entry with a
                                           title, the whole main quest and its chain in one session) on the output;
                                           write DIR: it and every library file its entries run, at their names under
                                           DIR (the image's id1/awdbg; tools/build_aga.py); DBG-SCRIPT-MENU-PLAYTHROUGH-76
  macro_library.py verdict NAME JUDGE_OUT  a journey entry run for some of its steps: PASS or FAIL from the journey
                                           judge's lines of those steps (exit 0 / 1)
  macro_library.py sweep list              the seen-in-play sweep (tests/macros/sweep.json): each row, its entry, its
                                           place and what proves it, then the rows left for a later pass and why
  macro_library.py sweep verdict NAME RUN  a sweep entry's run folder read: its place lines, each proof step SEEN or
                                           NOT SEEN, its stills and clip; SWEEP RESULT SEEN or NOT SEEN (exit 0 / 1)
  macro_library.py try NAME RUN_FOLDER --version V --commit SHA [--date YYYY-MM-DD]
                                           after every run, PASS or FAILED: the try read from the run folder and appended
                                           to the tries ledger (tests/macros/tries.json; its schema tries.schema.json):
                                           the entry and its quest, the conversation path the run took and the Choice
                                           rows it listed, for a FAILED try its kind and the step or rung it stopped
                                           at with its console line, the place, the stills and clip by their names in
                                           the run, the version, commit and date; a PASS also moves the entry's
                                           last-pass row (the one route that writes it); then the index and the quest
                                           pages are written again. A journey's or a look book page's run folder (the
                                           plan's OUT: scripts/ and each part's folder, or scripts/ and run/, or a
                                           book's sN/ and runN/) is judged again from its own sessions
  macro_library.py review NAME RUN --by ROLE --saw "..." --read FILE [FILE ...] [--try SEAL]
                                           a reviewer's confirmation of a recorded PASS try of NAME (RUN: the try's run
                                           folder name; --try the start of the try's seal when that name is more than
                                           one try): the role (worker, coordinator, developer or tester, never a name),
                                           what was seen in one plain line, and the stills, clips and log lines read
                                           (FILE: a still or clip by its name in the run, a log of the run, a log with
                                           :LINE or :FIRST-LAST), appended to the proof records tests/macros/reviews.json
                                           with the time it was written; then the index and the pages written again
  macro_library.py approve NAME RUN --date YYYY-MM-DD --version V --what "..." [--try SEAL]
                                           the maintainer's approval of what a reviewer confirmed on that try: the date,
                                           the version and one plain line (never a quote), appended to the proof records
  macro_library.py level NAME|claim:ID [--json]
                                           the proof level of an entry or a claim of the claims list, computed from the
                                           records: 0 not seen in play, 1 seen in play by an automated run, 2 confirmed
                                           by a reviewer, 3 approved by the maintainer; with its version, run and records
  macro_library.py untried QUEST|NAME [--json]
                                           the Choice rows the runs listed that no try took (a quest row such as
                                           quest-main, or an entry), each with the guided steps that take it
  macro_library.py import FILE [--type T] [--name NAME] [--feature F] [--replace]
                                           a macro the game's recorder wrote (dbg recorder macro NAME: a game folder's
                                           awdbg/NAME.awdbg and its recording NAME.awr) into the library, renamed when
                                           asked, its feature, shortcuts and level set, checked, both files listed in
                                           tools/release-files.json and the index written again (GAME-RECORDER-61)

The rules the schema cannot say (each refusal names the file, the line or the field):
  - the folder: a type folder; mechanics/<feature>/ names the header's feature; quests/<main|tribunal|bloodmoon|
    guilds|side>/; regression/<register id> names an entry of the register, with its feature
  - the header: first line "#% macro 1", one "#% key: value" a line, "#% end"; feature a row of docs/complete-game.json;
    register ids in docs/bugs/bugs.json; the evidence level against the kind, the start and the shortcuts (a shortcut
    on the mechanic under test cannot reach B or C; C only from the title menu, or from a save: "C from that save")
  - the steps: an .awdbg file by the executor's own rules (a Python port of aw_exec_rules.c AW_ExecAddStep and of
    aw_script.c's file rules: parts of 64 steps, blocks, call macros, on handlers), every console line a command,
    a dbg word or a Morrowind console function this tree has; "$1".."$9" only in a macro with its args row
  - the references: a call, a stack's run and a save start name an entry that exists (a save start: an entry whose
    saves row has that save); a load names a save made before it; a pointer's file exists; a look book page exists
  - the shortcuts the steps use (teleport, god, noclip, give-items, checkpoint, ...) are declared in the header
  - no duplicates: one name (and one short name) an entry; a session file or look book page is pointed at whole by
    one entry; two entries with the same steps and register ids are the same test under two names
  - coverage: every tests/sessions/*.txt and every look book session page has its entry
  - a recorded macro (kind recorded): its recording NAME.awr beside it, named by its recording row, whole (its text
    form: the line "AWR2 BYTES", then base64) and of the sizes its head says; its place rows as the game wrote them,
    the same place as the recording's; its steps the recorder's begin, its stretches over every frame in order, each
    with its wait, and its end; no recording without its macro
  - the seen-in-play sweep (SEEN-IN-PLAY-SWEEP-73, tests/macros/sweep.json, its schema sweep.schema.json): each row a
    feature row of docs/complete-game.json below seen in play (a row moved to seen or plays leaves the list), named
    once (in rows or in left); a row's entry exists, passes, tests that feature and has the row's place as one of its
    place rows (the type, the game, the cell, a point, the reference and the object); each proof a waitfor or assert
    step of that entry; every row not checked in play is on the list, as a row or left with the reason
  - the tries ledger (QUEST-TRIES-LEDGER-74, tests/macros/tries.json): each try a row of the schema in the form the
    tool writes (one a line, then the end line), sealed with the SHA-256 of its fields (a typed or edited row is
    refused), one try a run (the same console log twice is refused); an entry's last-pass row is its last PASS try of
    the ledger (by version, date and order), and an entry with no PASS try keeps only a row written before the ledger
    began (TRIES_SINCE)
  - the proof levels (PROOF-LEVELS-AUTO-TRIES-75; config/schemas/amiwind-proof-levels-1.json): a claim that something
    was seen in play is never typed: its level is computed from the records, 1 from a PASS try of the ledger (or a
    last-pass row written before the ledger began), 2 from a review record on that try, 3 from the maintainer's
    approval of that review; the records file tests/macros/reviews.json is in the form the tools write (its head, one
    sealed record a line, its end line), and a record whose seal, try or review does not hold is refused and raises no
    level
Standard library only. Nothing of it is resident in the engine: the game reads a script file when it is run.
"""
import argparse
import base64
import datetime
import hashlib
import json
import re
import shlex
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = 'tests/macros'
SCHEMA = LIBRARY + '/macro.schema.json'
INDEX = 'docs/MACROS.md'
SUFFIXES = {'.awdbg': 'awdbg', '.session': 'session', '.stack': 'stack'}
TYPES = ('gym', 'mechanics', 'sweep', 'quests', 'routes', 'regression', 'smoke')
QUEST_GROUPS = ('main', 'tribunal', 'bloodmoon', 'guilds', 'side')
SWEEP = LIBRARY + '/sweep.json'
SWEEP_SCHEMA = LIBRARY + '/sweep.schema.json'
TRIES = LIBRARY + '/tries.json'
# DBG-READMAP-ROUTE-77: the waypoint files (tests/macros/waypoints/FROM-to-TO.awpoint and its README), read and checked
# by tools/waypoint_presets.py and tools/awpoint.py (the engine's reader's twin), never as entries; a session carries
# the ones its macros name (awpoint waypoints/NAME N); their README's index is a generated page (render_pages)
WAYPOINTS = 'waypoints'
WAYPOINT_EXT = '.awpoint'
WAYPOINT_WORD = re.compile(r'(?<![A-Za-z0-9_/.-])([A-Za-z0-9_-]{1,39})(?:\.awpoint)?(?![A-Za-z0-9_/.-])')
# the image ships every one of them, and the route index beside them (awdbg/waypoints/, docs/WAYPOINT_PATHS.md): a
# file's name at most the game disk's 30 characters with its .awpoint, of the engine's waypoint name characters
WAYPOINT_INDEX = 'index.txt'
WAYPOINT_FILE_MAX = 30
WAYPOINT_FILE = re.compile(r'^[A-Za-z0-9_-]{1,22}\.awpoint$')
TRIES_SCHEMA = LIBRARY + '/tries.schema.json'
CLAIMS = LIBRARY + '/claims.json'
CLAIMS_SCHEMA = LIBRARY + '/claims.schema.json'
LIBRARY_DOCS = ('README.md', 'macro.schema.json', 'sweep.json', 'sweep.schema.json', 'tries.json', 'tries.schema.json',
                'claims.json', 'claims.schema.json', 'reviews.json', 'place-refs.json', 'main-chain.json',
                'save-equivalence.json')
# save-equivalence.json: the named allowances of the save and load equivalence check, each with its reason
# (tools/save_equivalence.py; tests/macros/README.md "Save and load equivalence")
# main-chain.json: the main quest's chain of rungs in order, each rung's number kept once (tools/main_chain.py)
# place-refs.json: the masters' position of each interior place row's reference (tools/place_refs.py); an interior
# row's local is that position less its room's recentre, divided by 4 (tests/test_macro_library.py)
# the claims list (claims.json): each change a release's notes call made and tested and not seen in play, with the
# feature row it belongs to and the entry that shows it in play (macro, or null with why)
CLAIM_KEYS = ('id', 'source', 'what', 'row', 'register', 'todo', 'macro', 'proof')
CLAIM_OPTIONAL = ('why',)
SWEEP_ROW_KEYS = ('row', 'macro', 'place', 'proof')
SWEEP_LEFT_KEYS = ('row', 'why')
SEEN_STAGES = ('seen', 'plays')   # tools/complete_game.py MOVE_STAGES from seen in play on
SWEEP_PLACE_NEEDS = ('type', 'game', 'cell', 'ref', 'object')
SWEEP_PLACE_LINES = ('dbg tp id: at ', 'dbg tp id: facing ', 'dbg tp id: use on ', 'dbg tp id: used ',
                     'interact: done', 'Autodialogue: done')
NAME_MAX = 57                    # NAME.awdbg under the executor's 64 characters (aw_script.c SCRIPT_NAME)
# SAVE AND LOAD EQUIVALENCE (SAVE-LOAD-EQUIVALENCE-REGRESSION-76; tests/macros/README.md "Save and load equivalence"): a
# rung marks a stage boundary with call mechanics/saves/equiv_point LABEL (and its end with call
# mechanics/saves/equiv_final LABEL); in a run of the library each prints one echo line and nothing else. A session
# written with --equiv straight or --equiv reload runs the same entry with those files' bodies replaced by their
# variants' (EQUIV_SWAPS): the state listed entry by entry (dbg savecheck list) at the point, once the place has
# settled and ten seconds later, straight or around a save and its load, and at the end. tools/save_equivalence.py
# compares the two runs' console logs. LABEL is 1 to 17 of a-z 0-9 - _: it names the save file equiv-LABEL and the
# lists LABEL-before, LABEL-at, LABEL-later and LABEL-final (24 characters at most, the engine's own limits).
EQUIV_MODES = ('straight', 'reload')
EQUIV_POINT = 'mechanics/saves/equiv_point'
EQUIV_FINAL = 'mechanics/saves/equiv_final'
EQUIV_SWAPS = {EQUIV_POINT: {'straight': 'mechanics/saves/equiv_point_straight',
                             'reload': 'mechanics/saves/equiv_point_reload'},
               EQUIV_FINAL: {'straight': 'mechanics/saves/equiv_final_list',
                             'reload': 'mechanics/saves/equiv_final_list'}}
EQUIV_LABEL = re.compile(r'^[a-z0-9_-]{1,17}$')
EQUIV_EXTRA = 900                # seconds an --equiv session adds to the entry's budget: the lists, the save, the load
HEADER_START = '#% macro 1'
HEADER_END = '#% end'
HEADER_LINE = re.compile(r'^#% ([a-z-]+): (\S.*)$')
LIST_FIELDS = ('register', 'todo', 'shortcuts', 'args', 'saves')
SINGLE_FIELDS = ('what', 'title', 'menu', 'feature', 'register', 'todo', 'kind', 'level', 'shortcuts', 'start',
                 'expect', 'budget', 'last-pass', 'file', 'page', 'args', 'saves', 'status', 'recording', 'notify')
# DBG-SCRIPT-MENU-PLAYTHROUGH-76: '#% title: TEXT' is the entry's name in the game's script browser (dbg scriptmenu), a
# short plain line taken from its what row; '#% menu: no' leaves a runnable entry out of the browser (a helper the
# others call). Every runnable .awdbg entry (no args row, not a seg_ part) the browser lists has a title; the browser
# draws a row in 34 characters of the console font, the rung number before it, so a title is at most 30.
TITLE_MAX = 30
TITLE_TEXT = re.compile(r'[ -{}~]+')   # printable ASCII but '|', the catalogue's separator (menu.idx)
MENU_WORDS = ('yes', 'no')
# MACRO-SHOT-AND-DONE-NOTIFY-74: '#% notify: done, stuck' asks the session harness for an end notice (done: always;
# stuck: only when a step timed out or hung); the harness reads the line from the session script, which carries the
# macro's own text
NOTIFY_WORDS = ('done', 'stuck')
LEVELS = ('A', 'B', 'C')

# A RECORDED MACRO (GAME-RECORDER-61; docs/GAME_RECORDER.md "Macros: record, save, repeat"): the game's recorder writes
# NAME.awdbg (kind recorded) and its recording NAME.awr beside it, the bytes of engine/aga/src/aw_macro_rules.h in a
# text form: the line "AWR2 BYTES", then base64 lines of 57 bytes. The recording is no entry of its own.
RECORDING = '.awr'
AWR_HEAD = 64                    # AW_MACRO_HEAD_BYTES: "AWR2", the version, seed, save profile and sequence, then the
AWR_PLACE = 256                  # frames, checkpoints, save and stream sizes; AW_MACRO_PLACE_BYTES: the start place
AWR_CHECK = 136                  # AW_MACRO_CHECK2_BYTES: one checkpoint
AWR_LINE = 76                    # base64 characters a line (57 bytes)
RECORDING_MAX = 1048576          # a source text file's limit (tools/release.py TEXT_LIMIT): a recording ships as source
RECORDER_STEP = re.compile(r'^dbg recorder (begin|frames|end) (\S+)(?: ([0-9]+) ([0-9]+))?$')
# a long recording's part (docs/GAME_RECORDER.md "A long recording in parts"): its last step, after its end, names the
# part the run goes on with (engine/aga/src/aw_macro_rules.c AW_MacroWrite)
RECORDER_NEXT = re.compile(r'^dbg recorder next (\S+) (\S+)$')
# the most parts of one recording (aw_macro_rules.h AW_MACRO_PARTS_MAX) and the most files one script run goes through
# (aw_script.h AW_SCRIPT_FILES_MAX, the same number): a run that would go through more is refused where it would
PARTS_MAX = 999

# the step executor's limits (engine/aga/src/aw_exec_rules.h, aw_script.c)
STEP_TEXT = 255
MAX_STEPS = 64
POOL = 4096
DEPTH = 8
TRIES_MAX = 99
TRIES_DEFAULT = 10
WAIT_MAX = 3600.0
FILE_MAX = 65536
MACRO_DEPTH = 4
MACRO_WORDS = 9
EVENTS = ('messagebox', 'levelup', 'dialogue', 'death', 'arrest')
OPS = ('<', '<=', '=', '!=', '>=', '>')
NUMBER_CONDS = ('health', 'magicka', 'fatigue', 'bounty', 'item', 'journal', 'skill', 'attribute')
BAR_CONDS = ('health', 'magicka', 'fatigue')     # the player's own bars: N% is N percent of their maximum
NAMED_CONDS = ('item', 'journal', 'skill', 'attribute')   # an id (a skill's or attribute's name) before OP N
WORD_CONDS = ('map', 'screen', 'line', 'dead', 'alive', 'target')

# THE SHORTCUTS: what each debug shortcut bypasses (docs/complete-game.json row keys; "quest-" = every quest row) and
# how the checker finds it in a console line (lower case). A shortcut on the feature an entry tests caps its evidence
# at level A (the maintainer's evidence levels, 11 December 2026).
SHORTCUTS = {
    'teleport': ('doors-travel', 'travel', 'movement', 'load-doors'),
    'god': ('melee-ranged', 'death-corpses', 'stats-skills', 'spell-effects'),
    'noclip': ('movement', 'doors-travel', 'load-doors', 'hinged-doors', 'locked-doors'),
    'vanish': ('stealth', 'crime', 'npc-ai'),
    'give-items': ('inventory', 'barter', 'containers', 'loose-items', 'carry-weight'),
    'set-stats': ('stats-skills', 'levelling', 'chargen', 'spell-effects'),
    'character-preset': ('chargen', 'stats-skills', 'levelling'),
    'consume': ('alchemy', 'inventory', 'spell-effects'),
    'mark-recall': ('travel', 'spell-effects', 'doors-travel'),
    'kill-hostiles': ('melee-ranged', 'death-corpses'),
    'kill': ('melee-ranged', 'death-corpses'),
    'checkpoint': ('saves',),
    'journal-set': ('journal-quests', 'quest-'),
    'force-target': ('dialogue', 'npc-ai', 'usable-objects'),
    'waypoint': ('movement', 'npc-ai'),
    'time-set': ('day-night', 'rest-wait', 'weather'),
    'fault-inject': (),
    'calm': ('melee-ranged', 'npc-ai'),
    'force-cast': ('casting', 'spell-effects'),
    'gym-workout': ('stats-skills', 'levelling'),
    'console-equip': ('inventory',),
    'unlock': ('locked-doors', 'locked-containers', 'stealth'),
    # MACRO-SHORTCUT-RULE-MISSES-DBG-KILL-76: the world's or the player's state set as no play sets it (a person or
    # creature placed, a follower ordered, a piece's condition, a faction's rank, a result script run without its
    # conversation, the burden or the world's edge taken out of the rules, a weather forced, the werewolf form)
    'state-set': ('spawning', 'creatures', 'followers', 'npc-ai', 'factions', 'dialogue-scripts', 'mwscript-functions',
                  'repair', 'carry-weight', 'movement', 'weather', 'player-body', 'rest-wait', 'quest-'),
}
SHORTCUT_RULES = [(re.compile(p), s) for p, s in (
    (r'^(dbg (tp|unstuck|scene)|aw_teleport|coc|coe|centeroncell|centeronexterior|map|changelevel)\b'
     r'|->(position|positioncell|setpos)\b|^(position|positioncell)\b|^dbg gym( leave)?\s*$', 'teleport'),
    # MACRO-SHORTCUT-RULE-MISSES-DBG-KILL-76: every row of the dbg catalogue (config/debug-commands.txt) that stands in
    # for the player is found in both forms the console takes, the dbg words and the command its route runs
    # (engine/aga/src/aw_console.c route_format); tests/test_macro_shortcut_catalogue.py walks the catalogue and holds
    # every row to its class. The other moves: dbg tp id, map and menu as typed straight (aw_tp_id, aw_teleport_map,
    # aw_scene_menu), dbg map tp, dbg scene (aw_scene), dbg unstuck (aw_unstuck), dbg gym alone and leave (aw_gym), dbg
    # door roulette, dbg tpscene (a fresh test scene), dbg recover and dbg reset location (the scene's start, or Seyda
    # Neen), dbg cam recall (a camera mark's place, as dbg tp), dbg facetrack (from anywhere to the face and back), dbg
    # shroompicker N (to a mushroom spot by the map's teleport) and the test scenes a map load takes him to (the arena
    # and its playground, the galleries, the torch room, the light test corridor and the item tester's)
    (r'^(dbg (map tp|door roulette|recover|reset location)|aw_tp_id|aw_teleport_map|aw_scene_menu|aw_scene'
     r'|aw_unstuck|aw_recover|amiwind_debug_reset_location)\b|^aw_gym( leave)?\s*$|^(dbg |aw_)tpscene\s+(?!list\s*$)\S'
     r'|^(dbg cam|aw_cam) recall\b|^(dbg facetrack|aw_facetrack)\b(?!\s+(status|off)\s*$)'
     r'|^(dbg (arena|arenapit|battlearena|arenatest|combattest|playground|lighttest|torchtest|torchgallery|gallery'
     r'|npcgallery|modelgallery|aw charplane)|aw_(arenapit|combattest|lighttest|torchtest|charplane))\b'
     r'(?!\s+(status|list)\s*$)|^(dbg |aw_)cycleitems\b(?!\s+(here|status|stop)\b)'
     r'|^(dbg |aw_)shroompicker\b(?!\s+list\s*$)', 'teleport'),
    # dbg tp id ID [N] [god|vanish|photo|use] turns god mode or vanish on at the arrival (engine/aga/src/aw_tpplaces.c,
    # AW_TPID_GOD and AW_TPID_VANISH: aw_godmode on, aw_godmode vanish on); dbg godmode is dbg god, both aw_godmode
    (r'^(dbg god|dbg godmode|aw_godmode)(\s+(on|1|true))?\s*$|^(god|tgm|togglegodmode)\b'
     r'|^(dbg tp|aw_tp_id)\b.*\sgod(\s|$)', 'god'),
    # dbg noclip use only draws the use line while in noclip (aw_noclip_use): it moves nothing; dbg view X Y Z YAW PITCH
    # (aw_view, engine/aga/src/aw_debug.c view) puts him there and runs in noclip only, its flight put at a point
    (r'^(dbg noclip(?!\s+use\b)|noclip|tcl|togglecollision)\b|^(dbg view|aw_view)\s+[-+.0-9]', 'noclip'),
    # dbg facetrack makes him a ghost while the camera is at the face (vanish); dbg vanish photo is vanish with photo
    # mode (DBG-VANISH-PHOTO-MODE-72)
    (r'^(dbg vanish|aw_godmode vanish)(\s+photo)?(\s+(on|1|true))?\s*$|^(dbg tp|aw_tp_id)\b.*\svanish(\s|$)'
     r'|^(dbg facetrack|aw_facetrack)\b(?!\s+(status|off)\s*$)', 'vanish'),
    # dbg additem (dbg give), dbg torch, dbgtorch and debugtorch (a debug torch), dbg gear and dbg weapon (a list box
    # whose Enter gives one), dbg inventory grant, and dbg soulgem NAME (a gem given, filled or empty): the inventory
    # command's give, box, grant and soulgem give words
    (r'->additem\b|^(additem|dbg give|dbg gym give|aw_inventory (give|additem))\b'
     r'|^(dbg (additem|inventory grant)|aw_inventory (grant|box|soulgem give))\b'
     r'|^dbg (torch|dbgtorch|debugtorch|gear|weapon)\s*$|^dbg soulgem\s+(?!list\s*$)\S', 'give-items'),
    # the stats commands by each of their names (dbg maxstat, setattribute, settattr, restore stats, stats restore) and
    # as the levelling command runs them (aw_levelup max, restore, setlevel; aw_setattr); dbg levelup (dbg skill progress)
    # use, raise and book: skill uses counted, raises and a skill book's first read with none of it done; dbg superspeed
    # (on, alone a switch): Speed, Athletics and Acrobatics read as 100; a script function that sets or changes a value
    # as dbg mwscript call runs it (the player's crime level and faction reputation: ->setpccrimelevel and the others)
    (r'->(set|mod|force)(?!angle|pos|scale|delete)[a-z]+\b|->(addspell|removespell)\b|^(addspell|removespell)\b'
     r'|^(dbg (maxstats|maxstat|setlvl|setlevel|restorestats|restore stats|stats restore|setattr|setattribute|settattr'
     r'|setskill)|setattr|setskill|aw_setattr)\b|^aw_levelup (max|restore|setlevel|use|raise|book)\b'
     r'|^dbg (levelup|skill progress) (use|raise|book)\b|^(dbg )?superspeed\b(?!\s+(off|0|false)\s*$)'
     r'|^(dbg mwscript|aw_mwscript_status) call (set|mod)[a-z]+\b', 'set-stats'),
    # the character made by the debug screens: dbg quickchar and characterchange (the quick character screen), dbg
    # race N and dbg set race / set playerrace ID (the race swapped in place); alone or list they only show
    (r'^(dbg aw (hors|nerevarine)|aw_debug_hors|aw_debug_nerevarine)\b|^(dbg (quickchar|characterchange)|aw_quickchar)\b'
     r'|^(dbg (race|set race|set playerrace)|aw_race|aw_quickchar_set playerrace)\s+(?!list\s*$)\S', 'character-preset'),
    # dbg consume and aw_inventory use (CONSUME-SHORTCUT-INCONSISTENT-75): both call the hook the inventory window's Use
    # calls (engine/aga/src/aw_alchemy.c use_item, as aw_worldui_use and aw_inventory_use) without the window, so
    # neither asks what opening it asks (the Inventory window allowed, the werewolf form: aw_worldui.c): both stand in
    # for the player, the same shortcut. The played way (DBG-WINDOW-KEYS-75) is the window worked with its own keys:
    # dbg inventory use / equip and dbg magic select (engine/aga/src/aw_winkeys.c), no shortcut
    (r'^dbg (consume|drink|eat)\b|^aw_inventory use\b|^aw_consume\b', 'consume'),
    # dbg mark sets a debug mark and dbg recall goes back to one; dbg mark spell and dbg mark list only read
    # (engine/aga/src/aw_dbgmark.c), so they bypass nothing; dbg recall alone only lists the marks
    (r'^(dbg mark|aw_dbgmark)\b(?!\s+(spell|list)\s*$)|^(dbg recall|aw_dbgrecall)\s+\S', 'mark-recall'),
    # dbg smite on [RADIUS] (aw_smite, ROUTE-WALK-DEBUG-ASSIST-77): every actor fighting the player within the radius
    # dies at once (engine/aga/src/aw_smite.c); off and status only end or read it, and alone it reads
    (r'killallhostiles|^(dbg smite|aw_smite)\s+on\b', 'kill-hostiles'),
    # dbg kill [REF or crime] (DBG-KILL-60): chim actors kill REF, or the pick mode chim actors killpick [crime], whose
    # left click kills; dbg despawn alone is the same pick, its click taking the actor out of the game
    # (MACRO-SHORTCUT-RULE-MISSES-DBG-KILL-76: up to v0.0.76-dev1 only the original's kill was found)
    (r'->kill\b|^kill\b|^dbg kill\b|^chim actors kill(pick)?\b|^(dbg despawn|chim actors despawnpick)\s*$', 'kill'),
    # dbg quest ID N [quiet] (dbg quests): the quest set to stage N, as Journal (quiet: SetJournalIndex) does
    (r'^(journal|setjournalindex)\b|->(journal|setjournalindex)\b'
     r'|^(dbg mwscript|aw_mwscript_status) call (journal|setjournalindex)\b'
     r'|^(dbg quests?|aw_mwscript_status quest)\b(?!\s+list\b).*\s-?\d+(\s+quiet)?\s*$', 'journal-set'),
    (r'^aw_placed\b.*\baim\b|^(aw_aim|dbg aim|dbg npcs talk|aw_npcs talk)\b', 'force-target'),
    # a reference used by the console (ID->Activate, or Activate on the console target): its use with no reach or focus
    (r'->activate\b|^activate\b', 'force-target'),
    (r'^(aw_view|dbg view) walk\b', 'waypoint'),
    # dbg goto and dbg interact (aw_goto, aw_goto_use) and dbg autodialogue id: a scripted walk to a placed target (the
    # route chosen by the script, walked by the player's own keys); tp and auto teleport (auto where the walk cannot go
    # on). MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: interact's use is the player's own use key, pressed only when the game's
    # own focus (the frame's focus from the view, the one the key itself takes: engine/aga/src/aw_interact.c face_frame)
    # is the target, and refused otherwise, so it forces no target; dbg autodialogue id opens the conversation without
    # that focus (force-target), as aw_aim, dbg npcs talk and a console activate do. dbg goto waypoint list [WORD ...]
    # [N] only reads the route index, a page at a time (WAYPOINT-LIST-CONSOLE-OVERFLOW-77)
    (r'^(dbg (goto|interact)|aw_goto(_use)?)\s+(?!(stop|status)\s*$|waypoint\s+list(\s|$)|roads(\s|$))\S'
     r'|^(dbg |aw_)autodialogue id\b', 'waypoint'),
    (r'^(dbg (goto|interact)|aw_goto(_use)?|(dbg |aw_)autodialogue id)\b.*\s(tp|auto)\b', 'teleport'),
    # dbg route play NAME [run] [path] (aw_route play): a recorded way walked again leg by leg by the player's own keys,
    # as dbg goto walks to its target (engine/aga/src/aw_route.c); it never teleports. record, stop, list and status only
    # keep or read a way (DBG-INTERACT-ROUTES-73)
    (r'^(dbg route|aw_route) play\s+\S', 'waypoint'),
    (r'^(dbg |aw_)autodialogue id\b', 'force-target'),
    # the clock set (dbg time, set time, settime, timeofday: aw_set_time, aw_timeofday; dbg date only reads it), stepped
    # through the day (dbg 24hrcycle, daytimecycle) or held (dbg daynight off: held at midday; dbg daynightcycle off:
    # stopped; alone each is a switch) (engine/aga/src/aw_wait.c); dbg levelup rest [HOURS] moves the clock with no bed,
    # no rest window and none of its rules but the enemies nearby (aw_levelup.c: AW_ClockAdvance; v0.0.76-dev1)
    (r'^(dbg time \S|set gamehour|aw_time set)|^(dbg (set time|settime|timeofday)|aw_timeofday)\s+\S'
     r'|^aw_set_time\s+(?!date\s*$)\S|^(dbg (24hrcycle|daytimecycle)|aw_24hrcycle)\b(?!\s+off\s*$)'
     r'|^(dbg daynight|aw_daynight_set|dbg daynightcycle|aw_daynightcycle)(\s+(off|0|false))?\s*$'
     r'|^(dbg levelup|aw_levelup) rest\b', 'time-set'),
    (r'^(dbg (loadfail|hosterror|mempurge test)|aw_load_fail|aw_host_error|aw_mempurge test)\b', 'fault-inject'),
    # dbg combat calm ends every fight once; dbg combat off (0, false) keeps every fight from starting until it is
    # on again (engine/aga/src/aw_combat.c, the one engage): both keep the actors from fighting the player; dbg
    # creatures off (alone a switch; chim actors creatures) takes the outdoor creatures out alive and spawns none
    (r'^(dbg combat|aw_combat_cmd) (calm|off|0|false)\s*$|^(dbg creatures|chim actors creatures)(\s+(off|0|false))?\s*$',
     'calm'),
    # aw_mwscript_status summon EFFECT SECONDS (dbg mwscript summon): a summoning effect landed on the player as a cast's
    # Self effect lands, with no cast (engine/aga/src/aw_mwhost.c status, SUMMONED-CREATURES-62); dbg levitate (on,
    # MAGNITUDE, alone a switch): the player's own Levitate effect with no cast (engine/aga/src/aw_move.c); dbg cast
    # spell alone or list only lists the spells known, and dbg cast start reports the starting spells (aw_cast.c
    # AW_MwscriptStartSpellsReport)
    (r'^(dbg cast|aw_magicfx) (now|spell(?!(\s+list)?\s*$)|strike)\b|^(aw_mwscript_status|dbg mwscript) summon\b'
     r'|^(dbg levitate|aw_levitate)\b(?!\s+(off|0|false|status)\s*$)', 'force-cast'),
    (r'^(dbg gym|aw_gym) (?!log\b|seed\b|state\b|kits?\b|give\b|ditch\b|report\b|leave\b|help\b|status\b)\S',
     'gym-workout'),
    (r'->equip\b|^aw_inventory equip\b', 'console-equip'),
    # dbg doorlocks off (alone a switch): every lock ignored; dbg door alone opens or closes the hinged door aimed at,
    # its lock ignored (engine/aga/src/aw_hinged_door.c); its other words only read, and pick is the attack's try
    (r'->unlock\b|^(unlock|dbg unlock)\b|^(dbg doorlocks|aw_hinged_door locks)(\s+(off|0|false))?\s*$'
     r'|^(dbg door|aw_hinged_door)\s*$', 'unlock'),
    # dbg cycleitems (here too) gives each item the hands can hold that the player lacks, as a test grant, and equips
    # it without the inventory window (engine/aga/src/aw_cycleitems.c hold: AW_ItemAdd, AW_InventoryEquip); status and
    # stop only read or end it
    (r'^(dbg |aw_)cycleitems\b(?!\s+(status|stop)\b)', 'give-items'),
    (r'^(dbg |aw_)cycleitems\b(?!\s+(status|stop)\b)', 'console-equip'),
    # state-set (MACRO-SHORTCUT-RULE-MISSES-DBG-KILL-76): dbg spawn (chim actors spawn, alone a list box whose Enter
    # spawns); the follower test (dbg companion pick, choose, test, off; pickcompanion and choosecompanion; companiontest
    # on or off; distance and mimic are settings, alone the status); dbg condition PIECE PERCENT (alone or with a piece
    # it only reads); dbg dbattack (the assassin's roll made sure); dbg mwscript result (a dialogue answer's result
    # script without the conversation) and dbg mwscript call with a function that is no read, no Set or Mod
    # (set-stats, a global's and a local's too) and no journal (journal-set): a rank, a faction, a topic, a follower, a
    # script started or stopped, a global script's local (pcexpelled and scriptrunning only read); dbg
    # noburden, noweight, unburdened (on, alone a switch); dbg weather NAME or off (a weather held; on, auto, reset
    # give it back, skyonly, look, sounds and flash only change what is drawn or heard, alone it reads); dbg werewolf on
    # or off (the form without what brings it; alone it reads); dbg worldbounds off (alone a switch: on by default),
    # or its setting aw_world_bounds set off straight
    (r'^(dbg spawn|chim actors spawn)\b|^(dbg companion|aw_companion) (pick|choose|test|off)\b'
     r'|^(dbg (pickcompanion|choosecompanion)|aw_pickcompanion)\b'
     r'|^(dbg companiontest|aw_companiontest)\s+(on|off|1|0|true|false)\s*$'
     r'|^(dbg |aw_inventory )condition\s+("[^"]*"|\S+)\s+\d+\s*$|^(dbg dbattack|aw_dbattack)\b'
     r'|^(dbg mwscript|aw_mwscript_status) (result\s+\S'
     r'|call ((?!get|set|mod|journal\b|scriptrunning\b|globallocal\b|pcexpelled\b)[a-z]+\b|globallocal\s+\S+\s+\S))'
     r'|^(dbg (noburden|unburdened|noweight)|aw_inventory noburden)(\s+(on|1|true))?\s*$'
     r'|^(dbg weather|aw_weather_set)\s+(?!(on|1|true|auto|reset|skyonly|look|sounds|flash)\b)\S'
     r'|^(dbg werewolf|aw_mwscript_status werewolf)\s+(on|off|1|0|true|false)\s*$'
     r'|^(dbg worldbounds|aw_worldbounds)(\s+(off|0|false))?\s*$|^aw_world_bounds\s+(off|0|false)\s*$', 'state-set'),
)]
# the harness's own words that steer the player (tools/engine_smoke.py WALKER-STEPS)
HOST_SHORTCUTS = {'walkto': 'waypoint', 'face': 'force-target', 'aimed': 'force-target', 'lookat': 'force-target'}
KIND_NEEDS = {'teleport-assisted': 'teleport', 'waypoint-assisted': 'waypoint', 'forced-target': 'force-target'}
# MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (tests/macros/README.md, "Evidence levels and shortcuts"): the kinds of a played
# entry (the player's own keys and windows; with waypoint-assisted the route chosen by the script) apart from the
# assisted ones (a teleport, a forced target or another debug shortcut stood in for the player)
PLAYED_KINDS = ('full-gameplay', 'waypoint-assisted', 'recorded')
# STORYLINE-SMOKE-STACK-73 (v0.0.76): gym-assisted, a run whose character was levelled in the stats gym (its level,
# attributes and skills set there: tests/macros/quests/tribunal/seg_gym_levels) or which starts from a save such a run
# keeps. It is a side run beside the played ladder, reported apart and never counted as played: it reaches the later
# rungs early, to find their faults before the played ladder's levelling gets there. Last of the assisted kinds, so a
# run that also took another shortcut is named by that one (run_kind takes the first).
ASSISTED_KINDS = ('teleport-assisted', 'forced-target', 'debug-intervention', 'gym-assisted')
# the shortcuts that stand in for the player: a step that ran one makes a quest run's verdict INTERVENED, never PASS
# (tools/quest_ladder.py Verdict.bypasses); waypoint and force-target are counted by the entry's kind, fault-inject
# tests the game's own failure paths
BYPASSES = ('teleport', 'give-items', 'set-stats', 'journal-set', 'god', 'noclip', 'kill', 'kill-hostiles', 'force-cast',
            'console-equip', 'unlock', 'consume', 'checkpoint', 'character-preset', 'mark-recall', 'time-set', 'calm',
            'vanish', 'gym-workout', 'state-set')


def overdeclared_line(path, over):
    """The refusal of a shortcuts row that declares OVER, which no step of the entry at PATH runs."""
    return ('%s: its shortcuts row declares %s, which no step of its runs by the checker\'s rules (a shortcut is '
            'declared for a step that runs it; the kind follows the row)' % (path, ', '.join(sorted(over))))


def kind_class(kind):
    """'played' or 'assisted': the chart's split of an entry's kind (PLAYED_KINDS, ASSISTED_KINDS)."""
    return 'played' if kind in PLAYED_KINDS else 'assisted'


# QUEST-CHART-TELEPORT-RUNS-SHOWN-PASSED-75: a stored try is judged by today's rule, never by the rule of the day it
# ran. Up to v0.0.75-dev2 (tools/quest_ladder.py at e1f5daf21, 18 December 2026) the quest ladder refused a teleport
# only on a road leg at or after its stage's walk_from and wrote PASS for the rest, and a run through a declared debug
# intervention (a prep stage: a kit given, a gym workout) passed as well; since 36208633b every teleport and every step
# that stands in for the player makes the verdict INTERVENED. The ledger keeps those old PASS rows: 25 of them carry
# teleported road legs, v0.0.75-dev2's rungs 23, 24, 26 and 27 among them (each "the road 1 legs, 0 without a
# teleport": the way to Tel Fyr or back to Balmora in one teleport), and the chart showed them as passed in play,
# labelled with the kind each entry's header holds today. A try's own ladder line is its evidence: a PASS whose road
# counts show a leg teleported, which names debug interventions or which is INTERVENED, is a pass only through a
# declared intervention. The ledger keeps no kind of the macro that ran, so the kind is read from those same words.
ROAD_COUNTS = re.compile(r'\bthe road (\d+) legs?, (\d+) without a teleport\b')
DEBUG_PREPS = re.compile(r'; debug interventions: ([^;]+)')
INTERVENED_BY = re.compile(r'\bby ([a-z][a-z-]*) \(')
# 'gym-levelled' is the quest ladder's own word for a gym stage's levelling (tools/quest_ladder.py Verdict.stage_gym,
# "stage S by gym-levelled (...)"): no step's shortcut, the verdict's name of the gym-assisted run
SHORTCUT_KINDS = {'teleport': 'teleport-assisted', 'force-target': 'forced-target', 'gym-levelled': 'gym-assisted'}
# the gym visit a gym-assisted entry makes (or the entry whose save it starts from made)
GYM_ENTER = 'gym/gym_enter'


def gym_kind_problems(lib, p, e):
    """The refusals of the kind of the entry E (PATH P) against the gym (STORYLINE-SMOKE-STACK-73): a gym-assisted
    entry visits the stats gym in its run (gym/gym_enter among the macros it calls) or starts from the save of a
    gym-assisted entry; an entry that starts from such a save is gym-assisted itself, never played (the save holds the
    gym's levels)."""
    h, out = e['header'], []
    st = h.get('start') if isinstance(h.get('start'), dict) else {}
    keeper = lib.get(st['from']) if st.get('kind') == 'save' and st.get('from') else None
    from_gym = bool(keeper and keeper['header'] and keeper['header'].get('kind') == 'gym-assisted')
    if h.get('kind') == 'gym-assisted' and not from_gym and e['format'] == 'awdbg' and \
            not any(m['name'].lower() == GYM_ENTER for m in lib.closure(e)):
        out.append('%s: kind gym-assisted without a visit to the stats gym (%s among the macros its run calls) or a '
                   'start save a gym-assisted entry keeps' % (p, GYM_ENTER))
    if from_gym and h.get('kind') in PLAYED_KINDS:
        out.append('%s: kind %s from the save %s of %s, which is gym-assisted: the save holds the gym\'s levels, so the '
                   'entry is gym-assisted too' % (p, h['kind'], st.get('save'), keeper['name']))
    return out


def run_kind(row):
    """(class, kind, evidence) of the run of the try ROW, read from its own ladder line, never from its entry's header
    (QUEST-CHART-TELEPORT-RUNS-SHOWN-PASSED-75): 'assisted' with teleport-assisted when a road leg teleported or the
    verdict names a teleport, forced-target when it names a forced target, debug-intervention when it names debug
    interventions or is INTERVENED by any other step; else 'played' with no kind (the line does not say whether the
    route was the script's). EVIDENCE: the words read (the road counts, the interventions named). A try without a
    ladder line (no quest the ladder knows) has nothing else to judge it by and is played."""
    line = row.get('ladder') or ''
    road, preps = ROAD_COUNTS.search(line), DEBUG_PREPS.search(line)
    kinds, said = [], []
    if 'INTERVENED' in line:
        named = [s for s in INTERVENED_BY.findall(line[:road.start()] if road else line)
                 if s in BYPASSES or s in SHORTCUT_KINDS]
        kinds += [SHORTCUT_KINDS.get(s, 'debug-intervention') for s in named] or ['debug-intervention']
        said.append('its verdict INTERVENED%s' % (' by %s' % ', '.join(dict.fromkeys(named)) if named else ''))
    if road:
        if int(road.group(2)) < int(road.group(1)):
            kinds.append('teleport-assisted')
        said.append(road.group(0))
    if preps:
        kinds.append('debug-intervention')
        said.append('debug interventions: %s' % preps.group(1).strip())
    if kinds:
        return 'assisted', min(kinds, key=ASSISTED_KINDS.index), '; '.join(said)
    return 'played', None, '; '.join(said)


def line_shortcuts(lines, saved=None):
    """[set of shortcuts] of each console line of LINES (and harness word), in order: SHORTCUT_RULES and the harness's
    words, and checkpoint for a load of a save the lines before it did not make (SAVED: the saves made before them)."""
    out, saved = [], set(saved or ())
    for line in lines:
        found = set()
        low = line.strip().lower()
        word = low.split(' ', 1)[0]
        if word in HOST_SHORTCUTS:
            out.append({HOST_SHORTCUTS[word]})
            continue
        for rx, s in SHORTCUT_RULES:
            if rx.search(low):
                found.add(s)
        m = re.match(r'^(save|load) +"?([^"]+)"?\s*$', low)
        if m and m.group(1) == 'save':
            saved.add(m.group(2).strip())
        elif m and m.group(2).strip() not in saved:
            found.add('checkpoint')
        # the dbg words and the commands their routes run (MACRO-SHORTCUT-RULE-MISSES-DBG-KILL-76): dbg quicksave and
        # quickload are aw_dbg_quicksave and aw_dbg_quickload, dbg savegame and loadgame aw_savegame and aw_loadgame
        sv = re.match(r'^(?:dbg |aw_)savegame\b(.*)$', low)
        if re.match(r'^(aw_quicksave|quicksave|dbg quicksave|aw_dbg_quicksave)\b', low):
            saved.add('quick')
        elif sv:
            # DBG-SAVE-LOAD-CONSOLE-75: none (the first free manual slot) or a manual slot: 'manual'; file NAME: that
            # file; any other slot is refused by the game and writes nothing
            words = sv.group(1)
            kind = 'manual' if not words.strip() else console_save_kind(words)
            if kind == 'manual' or kind.startswith('file:'):
                saved.add(kind)
        elif re.match(r'^(aw_quickload|quickload)\b', low) and 'quick' not in saved:
            found.add('checkpoint')
        else:
            # DBG-SAVE-LOAD-CONSOLE-75: dbg quickload [SLOT] and dbg loadgame SLOT (or file NAME) load a save this
            # entry wrote when it wrote one of that kind first (the quicksave by a quick save, a manual slot by dbg
            # savegame, a file by dbg savegame file NAME); an autosave, or a save it never wrote, is a save it did not
            # make. dbg loadgame alone only lists the saves.
            m = re.match(r'^(?:dbg |aw_dbg_(?=quickload)|aw_(?=loadgame))(quickload|loadgame)\b *(.*)$', low)
            if m and (m.group(1) == 'quickload' or m.group(2)):
                if console_save_kind(m.group(2)) not in saved:
                    found.add('checkpoint')
        out.append(found)
    return out


# THE AIM (GYM-RING-AIM-CENTRE-MASS-74; the maintainer's rule: aim for the centre of mass by default, pan and tilt, a
# person's chest so the head stays in view, a small creature below the view looked down at): a step that strikes (the
# attack pressed by the console) comes after one that puts the view on the target: aw_aim / dbg aim follow or actor
# (turned and tilted every frame to the one aim point of the automated aims, engine/aga/src/aw_aimpoint.h: a person at
# three quarters of its drawn height, a creature at its drawn body's middle), the automated fight (dbg fight, dbg
# fightallhostiles, aw_fight: the same point), the gym's ring (it keeps the view on its partner itself) or the
# harness's aimed /
# lookat words and its face X Y Z (yaw and pitch from the eye to that point: the target's own point, tools/engine_smoke.py).
STRIKE_LINE = re.compile(r'^(?:\+attack|aw_press\s+attack)\b', re.I)
AIM_LINE = re.compile(r'^(?:(?:aw_aim|dbg\s+aim)\s+(?:follow|actor)\b(?!\s+off\b)|dbg\s+(?:fight|fightallhostiles)\b|'
                      r'aw_fight\b|(?:dbg\s+gym|aw_gym)\s+ring\b|aimed\b|lookat\b|'
                      r'face\s+-?[\d.]+\s+-?[\d.]+\s+-?[\d.]+\s*$)', re.I)


# the hands readied (dbg ready / aw_ready, engine/aga/src/aw_fight.c stance words): with magic ready the attack key
# casts the selected spell or magic item (engine/aga/src/aw_cast.c, the button's cast_now) instead of striking
READY_LINE = re.compile(r'^(?:dbg\s+ready|aw_ready|dbg\s+readymagic|dbg\s+readycombat)\s+(?P<what>\S+)', re.I)


def strikes_without_aim(lines):
    """The console lines among LINES that strike before any line has aimed (in order). The attack key pressed while
    the magic is readied (dbg ready magic, until another stance is readied) is a cast of the selected spell or item,
    not a strike at a creature (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a scroll read as the player reads it): a Self cast
    has no target and a Touch cast takes what the view faces, so the centre-of-mass aim does not apply to it."""
    out, aimed, magic = [], False, False
    for line in lines:
        text = line.strip()
        ready = READY_LINE.match(text)
        if ready:
            word = ready.group('what').lower()
            magic = (word == 'magic') or (text.lower().startswith('dbg readymagic') and word == 'on')
        if AIM_LINE.match(text):
            aimed = True
        elif STRIKE_LINE.match(text) and not aimed and not magic:
            out.append(text)
    return out


class MacroError(Exception):
    pass


# ---------------------------------------------------------------------------------------------------------------------
# THE STEP RULES: a port of engine/aga/src/aw_exec_rules.c AW_ExecAddStep and its conditions. Context free here
# (parse_step); the blocks, the nesting and the parts are walked in Walk below, as the executor's staging batch does.

class StepError(Exception):
    pass


def number(word):
    """AW_ExecNumber: digits with at most one point, at most 9 digits, no sign; None when it is not one."""
    if not word or not re.fullmatch(r'[0-9.]+', word) or word.count('.') > 1:
        return None
    digits = sum(c.isdigit() for c in word)
    if not digits or digits > 9:
        return None
    return float(word)


def spans(text):
    """The words of TEXT split at spaces only (the executor's split), as (start, end) offsets."""
    return [(m.start(), m.end()) for m in re.finditer(r'[^ ]+', text)]


def clock_word(w):
    return bool(re.fullmatch(r'[0-2][0-9]:[0-5][0-9]', w)) and int(w[:2]) <= 23


def condition(text, verb, kind):
    """The condition of a waitfor / assert / if / until line TEXT (its first word VERB): (record, timeout, arg)."""
    sp = spans(text)
    if len(sp) > 16:
        raise StepError('%s: too many words' % verb)
    words = [text[a:b] for a, b in sp]
    n = len(words)
    timeout = 60.0
    if n >= 4 and words[n - 2] == 'timeout':
        if kind != 'waitfor':
            raise StepError('%s takes no timeout' % verb + (': it looks at its end once a try (tries N)' if kind == 'until'
                                                            else ': it looks once (waitfor waits)'))
        t = number(words[n - 1])
        if t is None or t <= 0 or t > WAIT_MAX:
            raise StepError('%s: timeout takes a number of seconds, more than 0 and at most 3600' % verb)
        timeout, n = t, n - 2
    if n < 2:
        raise StepError('%s needs a condition: loaded, map NAME, screen NAME, line TEXT, clock HH:MM, health OP N, '
                        'item ID OP N, journal QUEST OP N, skill NAME OP N, dead ID, hostile, target NAME, ...' % verb)
    c = words[1]
    if c == 'loaded' or c == 'hostile':
        if n != 2:
            raise StepError('%s %s takes no word after it' % (verb, c))
        return {'cond': c}, timeout, None
    if c == 'clock':
        if n != 3 or not clock_word(words[2]):
            raise StepError('%s clock takes the game\'s time as HH:MM' % verb)
        return {'cond': c, 'clock': words[2]}, timeout, None
    rec = {'cond': c}
    last = n - 1
    if c in NUMBER_CONDS:
        named = c in NAMED_CONDS
        op, num = words[n - 2] if n >= 2 else '', words[n - 1]
        share = c in BAR_CONDS and len(num) > 1 and num.endswith('%')     # N%: of the player's own maximum
        num = num[:-1] if share else num
        if n < (5 if named else 4) or (not named and n != 4) or (op not in OPS and op != '==') or number(num) is None:
            raise StepError('%s %s' % (verb, ' item and journal take an id (skill and attribute a name), then <, <=, =, '
                                       '!=, >= or >, then a number'
                                       if named else ' health, magicka, fatigue and bounty take <, <=, =, !=, >= or >, '
                                       'then a number (the bars also N%, of their own maximum)'))
        rec.update(op=op, number=number(num))
        if share:
            rec['arg'] = '%'
        if not named:
            return rec, timeout, rec.get('arg')
        last = n - 3
    elif c not in WORD_CONDS:
        raise StepError('%s: not a condition (loaded, map, screen, line, clock, health, magicka, fatigue, bounty, item, '
                        'journal, skill, attribute, dead, alive, hostile, target)' % verb)
    if n < 3:
        raise StepError('%s map, screen, line, dead, alive and target need the word or text to look for' % verb)
    if c in ('map', 'screen') and n != 3:
        raise StepError('%s map and screen take one word' % verb)
    a, b = sp[2][0], sp[last][1]
    if b - a >= 2 and text[a] == '"' and text[b - 1] == '"':
        a, b = a + 1, b - 1
    if b <= a:
        raise StepError('%s line: an empty text' % verb)
    rec['arg'] = text[a:b]
    return rec, timeout, rec['arg']


def parse_step(line):
    """One step line as the executor reads it: its typed record (kind, text, ...) with "need", the bytes it takes of a
    batch's text pool. StepError names what is wrong, in the executor's words."""
    text = line.strip(' ').rstrip('\r\n ')
    if not text:
        raise StepError('an empty step')
    if len(text) > STEP_TEXT:
        raise StepError('a step longer than 255 characters')
    quotes = False
    for i, ch in enumerate(text):
        o = ord(ch)
        if o < 32 or o == 127:
            raise StepError('a tab or another control character in a step')
        if ch == '"':
            quotes = not quotes
        elif ch == '|':
            raise StepError("'|' in a step: it is the one-line step separator (reserved)")
        elif ch == '>' and text[i + 1:i + 2] == '>':
            raise StepError("'>>' in a step: the one-line step separator's other form (reserved)")
        elif ch == ';' and not quotes:
            raise StepError("';' in a step: one step is one command")
    words = text.split()
    w0 = words[0]
    if w0 == 'cmd':
        raise StepError("a step is the console line itself, without 'cmd'")
    if w0 == 'awbatch':
        raise StepError("'awbatch' inside a batch")
    if w0.lower() == 'dbgscript' or (len(words) > 1 and w0.lower() == 'dbg' and words[1].lower() == 'script'):
        raise StepError('a script inside a script (no nesting)')
    if w0 == 'call':
        raise StepError('call puts a macro in its place in a script file (dbgscript loadfile)')
    if w0 == 'on':
        raise StepError('on EVENT call NAME is a script file\'s line (dbgscript loadfile), not a step')
    if w0 == 'retry':
        rest = text[5:].lstrip(' ')
        num = rest.split(' ', 1)[0][:15]
        t = number(num)
        if t is None or t < 2 or t > TRIES_MAX or t != int(t):
            raise StepError('retry takes a whole number of tries from 2 to 99, then the step')
        inner = rest[len(num):].lstrip(' ')
        if not inner:
            raise StepError('retry needs the step after its number')
        if inner.split(' ', 1)[0][:7] in ('retry', 'until', 'if', 'else', 'end', 'endif'):
            raise StepError('retry takes one step (not retry, until, if, else or end)')
        rec = parse_step(inner)
        rec['retry'] = int(t)
        return rec
    rec = {'kind': 'command', 'text': text}
    arg = None
    if w0 == 'sleep':
        t = number(words[1]) if len(words) == 2 else None
        if t is None or t <= 0 or t > WAIT_MAX:
            raise StepError('sleep takes one number of seconds, more than 0 and at most 3600')
        rec = {'kind': 'sleep', 'text': text, 'seconds': t}
    elif w0 in ('waitfor', 'assert', 'if'):
        cond, timeout, arg = condition(text, w0, w0)
        rec = {'kind': w0, 'text': text, 'condition': cond}
        if w0 == 'waitfor':
            rec['timeout'] = timeout
    elif w0 == 'until':
        cut, tries = text, TRIES_DEFAULT
        at = text.rfind(' tries ')
        if at >= 0:
            t = number(text[at + 7:])
            if t is None or t < 1 or t > TRIES_MAX or t != int(t):
                raise StepError("until's tries takes a whole number from 1 to 99, at the end")
            cut, tries = text[:at], int(t)
        cond, _, arg = condition(cut, 'until', 'until')
        rec = {'kind': 'until', 'text': text, 'condition': cond, 'tries': tries}
    elif w0 in ('else', 'end', 'endif'):
        if len(words) != 1:
            raise StepError('%s takes no word after it' % w0)
        rec = {'kind': 'else' if w0 == 'else' else 'end', 'text': text}
    rec['need'] = len(text) + 1 + (len(arg) + 1 if arg else 0)
    return rec


class Walk:
    """The staging batch's block state over a script's steps in order (one pass: the cut of a part always falls before
    its outermost open block, where the depth is 0, so every step meets the same open blocks as in the game)."""

    def __init__(self):
        self.open = []          # kinds of the open blocks, outermost first

    def add(self, rec):
        k = rec['kind']
        if rec.get('retry') and 'until' in self.open:
            raise StepError('a retry inside an until (one repeat at a time)')
        if k == 'if' and len(self.open) >= DEPTH:
            raise StepError('blocks nested deeper than 8')
        if k == 'until':
            if 'until' in self.open:
                raise StepError('an until inside an until (one repeat at a time)')
            if len(self.open) >= DEPTH:
                raise StepError('blocks nested deeper than 8')
        if k == 'else':
            if not self.open or self.open[-1] not in ('if',):
                raise StepError('else without an open if')
            self.open[-1] = 'else'
        elif k == 'end':
            if not self.open:
                raise StepError('%s without an open if' % rec['text'])
            self.open.pop()
        elif k in ('if', 'until'):
            self.open.append(k)


def call_words(line):
    """The words of a call line after "call" (aw_script.c expand: spaces between, a word in quotes keeps its spaces)."""
    w, out, i = line[4:], [], 0
    while i < len(w):
        while i < len(w) and w[i] == ' ':
            i += 1
        if i >= len(w):
            break
        if len(out) > MACRO_WORDS:
            raise StepError('call takes a name and at most 9 words')
        if w[i] == '"':
            j = w.find('"', i + 1)
            j = len(w) if j < 0 else j
            out.append(w[i + 1:j])
            i = j + 1
        else:
            j = w.find(' ', i)
            j = len(w) if j < 0 else j
            out.append(w[i:j])
            i = j
    if not out:
        raise StepError('call needs a script name')
    return out


def substitute(text, words):
    def one(m):
        d = int(m.group(1))
        if d > len(words):
            raise StepError('it uses $%d and the call gives %d word%s' % (d, len(words), '' if len(words) == 1 else 's'))
        return words[d - 1]
    out = re.sub(r'\$([1-9])', one, text)
    if len(out) > STEP_TEXT:
        raise StepError('longer than 255 characters with the call\'s words')
    return out


# ---------------------------------------------------------------------------------------------------------------------
# THE SCHEMA: a small validator for the parts of JSON Schema macro.schema.json uses.

def validate(value, schema, defs, path='entry'):
    """The schema errors of VALUE (a list of 'PATH: why')."""
    if '$ref' in schema:
        return validate(value, defs[schema['$ref'].split('/')[-1]], defs, path)
    if 'oneOf' in schema:
        fits = [s for s in schema['oneOf'] if not validate(value, s, defs, path)]
        if len(fits) == 1:
            return []
        errs = [e for s in schema['oneOf'] for e in validate(value, s, defs, path)]
        return ['%s: matches %s of its forms (%s)' % (path, len(fits) or 'none', '; '.join(errs[:3]))]
    errs = []
    if 'const' in schema and value != schema['const']:
        return ['%s: must be %r' % (path, schema['const'])]
    if 'enum' in schema and value not in schema['enum']:
        return ['%s: %r is not one of %s' % (path, value, ', '.join(map(str, schema['enum'])))]
    t = schema.get('type')
    types = {'object': dict, 'array': list, 'string': str, 'boolean': bool}
    if t == 'integer':
        if not isinstance(value, int) or isinstance(value, bool):
            return ['%s: must be a whole number' % path]
    elif t == 'number':
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return ['%s: must be a number' % path]
    elif t and not isinstance(value, types[t]):
        return ['%s: must be a %s' % (path, t)]
    if isinstance(value, str):
        if 'pattern' in schema and not re.search(schema['pattern'], value):
            errs.append('%s: %r is not of the form %s' % (path, value, schema['pattern']))
        if len(value) < schema.get('minLength', 0) or len(value) > schema.get('maxLength', 10 ** 9):
            errs.append('%s: %d characters (from %s to %s)' % (path, len(value), schema.get('minLength', 0),
                                                               schema.get('maxLength', '-')))
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if 'minimum' in schema and value < schema['minimum']:
            errs.append('%s: %s is below %s' % (path, value, schema['minimum']))
        if 'maximum' in schema and value > schema['maximum']:
            errs.append('%s: %s is above %s' % (path, value, schema['maximum']))
        if 'exclusiveMinimum' in schema and value <= schema['exclusiveMinimum']:
            errs.append('%s: %s must be more than %s' % (path, value, schema['exclusiveMinimum']))
    if isinstance(value, list):
        if len(value) < schema.get('minItems', 0) or len(value) > schema.get('maxItems', 10 ** 9):
            errs.append('%s: %d items (from %s to %s)' % (path, len(value), schema.get('minItems', 0),
                                                          schema.get('maxItems', '-')))
        if schema.get('uniqueItems') and len(set(json.dumps(v, sort_keys=True) for v in value)) != len(value):
            errs.append('%s: an item twice' % path)
        if 'items' in schema:
            for i, v in enumerate(value):
                errs += validate(v, schema['items'], defs, '%s[%d]' % (path, i))
    if isinstance(value, dict):
        props = schema.get('properties', {})
        for k in schema.get('required', ()):
            if k not in value:
                errs.append('%s: %s is missing' % (path, k))
        if len(value) < schema.get('minProperties', 0):
            errs.append('%s: empty' % path)
        for k, v in value.items():
            if k in props:
                errs += validate(v, props[k], defs, '%s.%s' % (path, k))
            elif schema.get('additionalProperties') is False:
                errs.append('%s: %s is not a field of the schema' % (path, k))
    return errs


# ---------------------------------------------------------------------------------------------------------------------
# THE HEADER

def parse_list(value):
    return [] if value.strip() == 'none' else [w for w in re.split(r'[\s,]+', value.strip()) if w]


# A named save file (dbg savegame file NAME, dbg loadgame file NAME): saves/files/NAME.aws of the game folder, its name
# 1 to 24 of a-z 0-9 - _ (engine/aga/src/aw_saveslot.h AW_SAVE_FILE_FOLDER and AW_SAVE_FILE_NAME_MAX; aw_savecmd.c
# file_names refuses any other)
SAVE_FILE_NAME = re.compile(r'[a-z0-9_-]{1,24}')
SAVEGAME_FILE_LINE = re.compile(r'^dbg savegame +file +([^\s"]+)\s*$', re.I)


def named_save_files(lines):
    """The names (lower case) of the named save files console LINES write (dbg savegame file NAME)."""
    return {m.group(1).lower() for m in (SAVEGAME_FILE_LINE.match(line.strip()) for line in lines) if m}


def parse_start(value):
    """A start row: map ID; save NAME from ENTRY (ENTRY's run leaves its character's quicksave, which the session loads);
    save file NAME from ENTRY (ENTRY's run leaves the named file saves/files/NAME.aws, which the session loads by that
    name: the form decides, never a file that happens to be there); title; in-play."""
    w = value.split()
    if len(w) == 2 and w[0] == 'map':
        return {'kind': 'map', 'map': w[1]}
    if len(w) == 4 and w[0] == 'save' and w[2] == 'from':
        return {'kind': 'save', 'save': w[1], 'from': w[3]}
    if len(w) == 5 and w[:2] == ['save', 'file'] and w[3] == 'from':
        if not SAVE_FILE_NAME.fullmatch(w[2]):
            raise MacroError('start: save file %s: a save file\'s name is 1 to 24 of a-z 0-9 - _ (engine/aga/src/'
                             'aw_saveslot.h AW_SAVE_FILE_NAME_MAX)' % w[2])
        return {'kind': 'save', 'save': w[2], 'from': w[4], 'file': True}
    if w in (['title'], ['in-play']):
        return {'kind': w[0]}
    raise MacroError('start: "map ID", "save NAME from ENTRY", "save file NAME from ENTRY", "title" or "in-play", not '
                     '%r' % value)


def parse_place(value):
    if value.strip() == 'anywhere':
        return {'anywhere': True}
    try:
        w = shlex.split(value)
    except ValueError as e:
        raise MacroError('place: %s' % e)
    out, i = {}, 0
    counts = {'map': 1, 'cell': 1, 'region': 1, 'object': 1, 'local': 3, 'global': 3, 'facing': 1, 'tilt': 1, 'ref': 1}
    while i < len(w):
        k = w[i]
        if k in ('interior', 'exterior'):
            out['type'] = k
            i += 1
            continue
        if k in ('base', 'tribunal', 'bloodmoon'):
            out['game'] = k
            i += 1
            continue
        if k not in counts:
            raise MacroError('place: %r is not a place word (map ID, cell "NAME", region "NAME", interior/exterior, '
                             'base/tribunal/bloodmoon, local X Y Z, global X Y Z, facing DEG, tilt DEG, ref N, object '
                             'ID)' % k)
        if k in out:
            raise MacroError('place: %s given twice on one line' % k)
        vals = w[i + 1:i + 1 + counts[k]]
        if len(vals) != counts[k] or any(v in counts for v in vals):
            raise MacroError('place: %s takes %d value%s' % (k, counts[k], 's' if counts[k] > 1 else ''))
        try:
            if k in ('local', 'global'):
                out[k] = [float(v) if '.' in v else int(v) for v in vals]
            elif k in ('facing', 'tilt', 'ref'):
                out[k] = int(vals[0])
            else:
                out[k] = vals[0]
        except ValueError:
            raise MacroError('place: %s takes numbers, not %s' % (k, ' '.join(vals)))
        i += 1 + counts[k]
    return out


def parse_expect(value):
    if value.strip() in ('target', 'in-play'):
        return value.strip()
    out = []
    for part in value.split(';'):
        part = part.strip()
        try:
            cond, _, _ = condition('assert ' + part, 'expect', 'assert')
        except StepError as e:
            raise MacroError('expect: %r: %s' % (part, e))
        out.append(cond)
    return out


def parse_last_pass(value):
    if value.strip() == 'unrecorded':
        return 'unrecorded'
    w = value.split()
    if len(w) != 4:
        raise MacroError('last-pass: "unrecorded" or "VERSION COMMIT DATE RUN" (written by macro_library.py try after '
                         'a PASS)')
    return {'version': w[0], 'commit': w[1], 'date': w[2], 'run': w[3]}


def parse_notify(value):
    """'#% notify: done, stuck' -> ['done', 'stuck'] (each once, in that order); MacroError for another word."""
    words = [w for w in re.split(r'[,\s]+', value.strip()) if w]
    bad = [w for w in words if w not in NOTIFY_WORDS]
    if not words or bad:
        raise MacroError('notify: done and/or stuck, comma separated, not %s' % (', '.join(bad) or 'nothing'))
    return [w for w in NOTIFY_WORDS if w in words]


def parse_title(value):
    """'#% title: TEXT' -> TEXT: 3 to 30 characters of printable ASCII, no '|' (DBG-SCRIPT-MENU-PLAYTHROUGH-76)."""
    text = value.strip()
    if not 3 <= len(text) <= TITLE_MAX or not TITLE_TEXT.fullmatch(text):
        raise MacroError('title: 3 to %d characters of plain ASCII without "|" (the script browser\'s row), not %r'
                         % (TITLE_MAX, text))
    return text


def parse_menu(value):
    """'#% menu: yes|no' -> the word (DBG-SCRIPT-MENU-PLAYTHROUGH-76)."""
    word = value.strip()
    if word not in MENU_WORDS:
        raise MacroError('menu: yes or no, not %r' % word)
    return word


def menu_listed(e):
    """True when the script browser lists the entry E (DBG-SCRIPT-MENU-PLAYTHROUGH-76): an .awdbg entry that runs
    alone (no args row), not a part of one (a seg_ name), not a draft, not left out (menu: no)."""
    h = e.get('header') or {}
    return (e.get('format') == 'awdbg' and not h.get('args') and not e['name'].split('/')[-1].startswith('seg_')
            and h.get('status') != 'draft' and h.get('menu', 'yes') == 'yes')


PARSERS = {
    'what': str.strip, 'feature': str.strip, 'kind': str.strip, 'level': str.strip, 'file': str.strip,
    'page': str.strip, 'status': str.strip, 'recording': str.strip, 'start': parse_start, 'expect': parse_expect,
    'last-pass': parse_last_pass, 'place': parse_place, 'notify': parse_notify, 'title': parse_title,
    'menu': parse_menu,
}


def parse_header(lines, where):
    """(header dict, the line number after the header). MacroError names what is wrong."""
    if not lines or lines[0].rstrip('\r') != HEADER_START:
        raise MacroError('%s: line 1 must be "%s" (the header; tests/macros/README.md)' % (where, HEADER_START))
    header, places = {}, []
    for no in range(1, len(lines)):
        line = lines[no].rstrip('\r')
        if line == HEADER_END:
            if places:
                header['place'] = places
            return header, no + 1
        m = HEADER_LINE.match(line)
        if not m:
            raise MacroError('%s line %d: a header line is "#%% key: value" (or "%s"), not %r'
                             % (where, no + 1, HEADER_END, line))
        key, value = m.group(1), m.group(2).strip()
        if key == 'place':
            try:
                places.append(parse_place(value))
            except MacroError as e:
                raise MacroError('%s line %d: %s' % (where, no + 1, e))
            continue
        if key not in SINGLE_FIELDS:
            raise MacroError('%s line %d: %s is not a header field (%s, place)' % (where, no + 1, key,
                                                                                ', '.join(SINGLE_FIELDS)))
        if key in header and key not in LIST_FIELDS:
            raise MacroError('%s line %d: %s twice' % (where, no + 1, key))
        try:
            if key in LIST_FIELDS:    # a long list goes on as many lines as it needs (each within 255 characters)
                more = parse_list(value)
                if key in header and (not more or not header[key]):
                    raise MacroError('%s: "none" is a list of its own, never one of its lines' % key)
                header[key] = header.get(key, []) + more
            elif key == 'budget':
                if not re.fullmatch(r'[0-9]+', value):
                    raise MacroError('budget: a whole number of seconds')
                header[key] = int(value)
            else:
                header[key] = PARSERS[key](value)
        except MacroError as e:
            raise MacroError('%s line %d: %s' % (where, no + 1, e))
    raise MacroError('%s: the header has no "%s" line' % (where, HEADER_END))


# ---------------------------------------------------------------------------------------------------------------------
# A RECORDED MACRO'S RECORDING (engine/aga/src/aw_macro_rules.h; the game reads it with AW_MacroTextRead)

def recording_bytes(raw):
    """The bytes of a recording in its text form: the line "AWR2 BYTES", then base64 lines of whole groups, at most 76
    characters, the padding only at the end. MacroError says what is wrong."""
    try:
        text = raw.decode('ascii')
    except UnicodeDecodeError:
        raise MacroError('not text (a recording is the line "AWR2 BYTES", then base64)')
    lines = text.split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    m = re.fullmatch(r'AWR2 ([0-9]{1,9})', lines[0] if lines else '')
    if not m:
        raise MacroError('not a macro\'s recording (its first line is "AWR2 BYTES")')
    body = lines[1:]
    for no, line in enumerate(body, 2):
        if len(line) > AWR_LINE or len(line) % 4 or not re.fullmatch(r'[A-Za-z0-9+/]*={0,2}', line) or \
                ('=' in line and no != len(body) + 1):
            raise MacroError('damaged at line %d (base64 of whole groups, at most %d characters, the padding only at '
                             'the end)' % (no, AWR_LINE))
    data = base64.b64decode(''.join(body), validate=True)
    if len(data) != int(m.group(1)):
        raise MacroError('damaged: %d bytes, its first line says %s' % (len(data), m.group(1)))
    return data


def stream_records(data):
    """(frames, console lines) of a recording's frame stream (a port of aw_macro_rules.c AW_MacroRecordRead)."""
    at, frames, lines = 0, 0, []
    while at < len(data):
        left, flags = len(data) - at, data[at]
        bad = MacroError('its frames are damaged at byte %d of the stream' % at)
        if left < 3:
            raise bad
        if flags & 8:     # a console command kept as a step
            n = data[at + 1] | data[at + 2] << 8
            if n < 1 or n > STEP_TEXT or left < 3 + n or 0 in data[at + 3:at + 3 + n]:
                raise bad
            lines.append(data[at + 3:at + 3 + n].decode('latin-1'))
            at += 3 + n
            continue
        need, keys = 3 + (12 if flags & 1 else 0), 0
        if flags & 2:
            if left < need + 1 or data[at + need] > 32:
                raise bad
            keys = data[at + need]
            need += 1 + 2 * keys
        if flags & 16:    # the mouse's moves, each after the key events it came after, in their order
            n = data[at + need] if left > need else 0
            if not 1 <= n <= 32 or left < need + 1 + 5 * n:
                raise bad
            before = [data[at + need + 1 + 5 * i] for i in range(n)]
            if before != sorted(before) or before[-1] > keys:
                raise bad
            need += 1 + 5 * n
        if flags & 4:
            if left < need + 2:
                raise bad
            n = data[at + need] | data[at + need + 1] << 8
            if n > 1024:
                raise bad
            need += 2 + n
        if left < need:
            raise bad
        frames += 1
        at += need
    return frames, lines


def recording_place(data):
    """The start place a recording holds, as a place row reads it (the HUD's whole units)."""
    p = data[AWR_HEAD:AWR_HEAD + AWR_PLACE]

    def text(at, size):
        raw = p[at:at + size]
        if 0 not in raw:
            raise MacroError('its start place is damaged (a name without its end)')
        return raw[:raw.index(0)].decode('latin-1').replace('"', '')
    try:
        out = {'map': text(0, 16), 'local': [int(v) for v in struct.unpack_from('<3f', p, 16)]}
        if p[63]:
            out['global'] = [int(v) for v in struct.unpack_from('<3f', p, 48)]
    except (ValueError, OverflowError):
        raise MacroError('its start place is damaged (a position that is no number)')
    if p[60] in (1, 2):
        out['type'] = ('exterior', 'interior')[p[60] - 1]
    if 1 <= p[61] <= 3:
        out['game'] = ('base', 'tribunal', 'bloodmoon')[p[61] - 1]
    if p[60] > 2 or p[61] > 3:
        raise MacroError('its start place is damaged (its kind or game)')
    out['facing'], out['tilt'] = struct.unpack_from('<2h', p, 64)
    for key, at, size in (('cell', 68, 96), ('region', 164, 64)):
        value = text(at, size)
        if value:
            out[key] = value
    return out


def recording_head(data):
    """{version, frames, checks, save, stream} of a recording, its sizes added up; MacroError when they do not."""
    if len(data) < AWR_HEAD + AWR_PLACE or data[:4] != b'AWR2':
        raise MacroError('not a macro\'s recording ("AWR2")')
    frames, checks, save, stream = struct.unpack_from('<4I', data, 48)
    if AWR_HEAD + AWR_PLACE + save + stream + checks * AWR_CHECK != len(data):
        raise MacroError('damaged: its sizes do not add up (%d bytes; head and place %d, save %d, frames %d, %d '
                         'checkpoints of %d)' % (len(data), AWR_HEAD + AWR_PLACE, save, stream, checks, AWR_CHECK))
    version = data[4:36].split(b'\0', 1)[0].decode('latin-1')
    return {'version': version, 'frames': frames, 'checks': checks, 'save': save, 'stream': stream,
            'stream_at': AWR_HEAD + AWR_PLACE + save}


# ---------------------------------------------------------------------------------------------------------------------
# THE ENTRIES

def shown(path, root):
    """PATH as a refusal names it: relative to the tree when it is in it."""
    try:
        return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return Path(path).as_posix()


def read_entry(path, base, root):
    """One file of the library folder BASE: {name, type, format, header, steps, path, abs, errors}. Errors are the
    file's own (header, schema, step grammar); the library's rules come in Library.check()."""
    path = Path(path)
    rel = path.relative_to(base).as_posix()
    name = rel[:-len(path.suffix)]
    fmt = SUFFIXES[path.suffix]
    where = shown(path, root)
    e = {'name': name, 'type': name.split('/')[0], 'format': fmt, 'header': {}, 'steps': [], 'path': where,
         'abs': str(path), 'errors': []}
    data = path.read_bytes()
    if len(data) > FILE_MAX:
        e['errors'].append('%s: %d bytes, over the executor\'s 65536' % (where, len(data)))
    text = data.decode('utf-8', errors='replace')
    if '\r' in text:
        e['errors'].append('%s: carriage returns (the library is LF only)' % where)
    lines = text.split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    for no, raw in enumerate(lines, 1):   # the executor refuses the whole file for one long line, a comment's too
        if len(raw) > STEP_TEXT:
            e['errors'].append('%s line %d is longer than 255 characters' % (where, no))
    try:
        e['header'], first = parse_header(lines, where)
    except MacroError as err:
        e['errors'].append(str(err))
        return e
    template = bool(e['header'].get('args'))
    for no in range(first + 1, len(lines) + 1):
        line = lines[no - 1].strip(' \t')
        if not line or line.startswith('#') or line.startswith('//'):
            continue
        try:
            e['steps'].append(dict(body_record(fmt, line, template), line=no))
        except StepError as err:
            e['errors'].append('%s line %d: %s' % (where, no, err))
    schema = json.loads((Path(root) / SCHEMA).read_text(encoding='utf-8'))
    record = {k: e[k] for k in ('name', 'type', 'format', 'header')}
    record['steps'] = [{k: v for k, v in s.items() if k not in ('need', 'raw')} for s in e['steps']]
    e['errors'] += ['%s: %s' % (where, x) for x in validate(record, schema, schema['$defs'])]
    return e


STEP_WORDS = {'sleep': 'sleep', 'waitfor': 'waitfor', 'assert': 'assert', 'if': 'if', 'until': 'until', 'else': 'else',
              'end': 'end', 'endif': 'end'}


def body_record(fmt, line, template=False):
    if fmt == 'awdbg':
        if line == 'call' or line.startswith('call '):
            words = call_words(line)
            return {'kind': 'call', 'name': words[0], 'words': words[1:], 'raw': line}
        if line == 'on' or line.startswith('on '):
            m = re.fullmatch(r'on +(\S+) +(call( .*)?)', line)
            if not m or m.group(1) not in EVENTS:
                raise StepError('on: not an event (messagebox, levelup, dialogue, death, arrest), or not '
                                '"on EVENT call NAME [WORD ...]"')
            words = call_words(m.group(2))
            return {'kind': 'on', 'event': m.group(1), 'name': words[0], 'words': words[1:], 'raw': m.group(2)}
        if template and re.search(r'\$[1-9]', line):   # a macro's line with its words: read when it is called
            return {'kind': STEP_WORDS.get(line.split()[0], 'command'), 'text': line, 'raw': line, 'template': True}
        rec = parse_step(line)
        rec['raw'] = line
        return rec
    if fmt == 'stack':
        m = re.fullmatch(r'run (\S+)(?: steps((?: [0-9]+)+))?', line)
        if not m:
            raise StepError('a stack line is "run NAME" or "run NAME steps N [N ...]"')
        rec = {'kind': 'run', 'name': m.group(1)}
        if m.group(2):
            rec['selection'] = [int(x) for x in m.group(2).split()]
        return rec
    if len(line) > STEP_TEXT:
        raise StepError('a session line longer than 255 characters')
    return {'kind': 'session', 'text': line}


def read_library(base, root):
    """(errors, {lower-case name: entry}, {name: recording path}) of the library folder BASE in the tree ROOT: every
    file read once (read_entry), a file that is no library file and a name twice refused."""
    errors, entries, recordings = [], {}, {}
    for p in sorted(x for x in Path(base).rglob('*') if x.is_file()):
        rel = p.relative_to(base).as_posix()
        if rel in LIBRARY_DOCS or '__pycache__' in rel:
            continue
        if rel.startswith(WAYPOINTS + '/') and (rel in (WAYPOINTS + '/README.md', WAYPOINTS + '/' + WAYPOINT_INDEX) or
                                                p.suffix == WAYPOINT_EXT):
            continue   # a waypoint file, its README or the route index: tools/waypoint_presets.py reads them
        if p.suffix == RECORDING:   # a recorded macro's recording: checked with its macro (Library.recorded)
            recordings[rel[:-len(RECORDING)]] = p
            continue
        if p.suffix not in SUFFIXES:
            errors.append('%s: not a library file (%s, a recorded macro\'s %s, or the README, the schemas, the sweep '
                          'list, the claims list, the tries ledger, the proof records, the place references and the '
                          'save equivalence allowances)' % (shown(p, root), ', '.join(SUFFIXES), RECORDING))
            continue
        e = read_entry(p, base, root)
        key = e['name'].lower()
        if key in entries:
            errors.append('%s: the name %s twice (%s)' % (e['path'], e['name'], entries[key]['path']))
            continue
        entries[key] = e
    return errors, entries, recordings


def entry_closure(lib, e):
    """The .awdbg entries an entry's run needs: itself and every macro it calls (its handlers' too), by lib.get."""
    out, todo = [], [e]
    while todo:
        m = todo.pop(0)
        if m['name'] in [x['name'] for x in out]:
            continue
        out.append(m)
        for s in m['steps']:
            if s['kind'] in ('call', 'on'):
                c = lib.get(s['name'])
                if c:
                    todo.append(c)
    return out


def closure_waypoints(lib, e):
    """[(NAME, its path)] of the library's waypoint files (waypoints/NAME.awpoint, DBG-READMAP-ROUTE-77) the run of E
    names: a word of a line of its closure's files (not a comment) that is a file's name, with or without .awpoint, as
    dbg goto waypoint takes it or as an argument of a call (call quests/main/seg_waypoint NAME), in the order first
    named. A session carries them (awpoint lines), the image ships them with the entries the browser lists."""
    folder = lib.base / WAYPOINTS
    have = {p.stem.lower(): p for p in folder.glob('*' + WAYPOINT_EXT)} if folder.is_dir() else {}
    out, seen = [], set()
    if not have:
        return out
    for m in lib.closure(e):
        for line in Path(m['abs']).read_text(encoding='utf-8').split('\n'):
            if line.lstrip().startswith('#'):
                continue
            for w in WAYPOINT_WORD.findall(line):
                p = have.get(w.lower())
                if p is not None and p.stem not in seen:
                    seen.add(p.stem)
                    out.append((p.stem, p))
    return out


class CatalogueLibrary:
    """The library as the script browser's catalogue reads it (the image step, tools/build_aga.py
    stage_script_catalogue; catalogue_problems, catalogue, write_catalogue): every entry read as Library reads it
    (read_library), get() and closure(), and none of the tree's tables (the register, the feature rows, the console
    tables, the sessions). The rules that read those are Library.check's, run by the gate's library check, so a
    tracker or docs edit never re-keys or stops the engine and image stage (BUILD-AGA-KEY-UNCERTAIN-SCRIPT-CATALOGUE-76:
    the image step built a Library, which reaches every rule of the check and every table it reads). Literal defaults
    only: a class of its own in the stage keys (tools/build_cache.py split_classes)."""

    def __init__(self, root=None, library=None, titles=None):
        self.root = Path(ROOT if root is None else root)
        self.base = Path(library) if library else self.root / LIBRARY
        # the browser's titles: as Library (the tree's own library holds every runnable entry to one)
        self.titles = (library is None) if titles is None else bool(titles)
        self.errors, self.entries, self.recordings = read_library(self.base, self.root)

    def get(self, name):
        return self.entries.get(str(name).lower())

    def closure(self, e):
        return entry_closure(self, e)


class Library:
    """Every entry of the library and the tree's tables the rules read (read once). ROOT is the tree (its register,
    feature rows, sessions, console tables and schema); LIBRARY another folder of entries in place of ROOT's
    tests/macros (a test's own), which is then not held to the coverage of ROOT's session files. Literal defaults
    only (ROOT when ROOT is None): a class of its own in the stage keys (tools/build_cache.py split_classes), so a
    module that imports this one without naming Library does not reach its rules (CatalogueLibrary)."""

    def __init__(self, root=None, library=None, titles=None, partial=False):
        self.root = Path(ROOT if root is None else root)
        self.base = Path(library) if library else self.root / LIBRARY
        self.coverage = library is None
        # PARTIAL: a library that may lack a long recording's next part (an import's own folder holds the one part it
        # imports); any other library holds every part its parts name (Library.next_parts)
        self.partial = bool(partial)
        # the script browser's titles (DBG-SCRIPT-MENU-PLAYTHROUGH-76): the tree's own library lists every runnable
        # entry, so each has one; a test's own library is held to it only when it asks (TITLES True)
        self.titles = self.coverage if titles is None else bool(titles)
        self.errors, self.entries, self.recordings = read_library(self.base, self.root)
        self._features = self._register = self._pages = self._names = self._stages = self._parents = None
        self._routes = self._extras = None

    def get(self, name):
        return self.entries.get(str(name).lower())

    def sweep(self):
        """The seen-in-play sweep list (sweep.json of the library folder): its JSON, {'_error': why} when it does not
        read, None when the library has none."""
        p = self.base / 'sweep.json'
        if not p.is_file():
            return None
        try:
            return json.loads(p.read_text(encoding='utf-8'))
        except (OSError, ValueError) as err:
            return {'_error': str(err)}

    def claims(self):
        """The claims list (claims.json of the library folder): its JSON, {'_error': why} when it does not read, None
        when the library has none."""
        p = self.base / 'claims.json'
        if not p.is_file():
            return None
        try:
            return json.loads(p.read_text(encoding='utf-8'))
        except (OSError, ValueError) as err:
            return {'_error': str(err)}

    def row_stages(self):
        """{row key: (stage, state)} of every feature and part of docs/complete-game.json, the stage as
        tools/complete_game.py stages() reads it with docs/feature-moves.json (a part's state None); {} unread."""
        if self._stages is None:
            sys.path.insert(0, str(self.root / 'tools'))
            try:
                import complete_game
                doc = complete_game.load(self.root / 'docs/complete-game.json')
                moves = complete_game.load_moves(self.root / 'docs/feature-moves.json')
                states = {f['key']: f.get('state') for f in doc['features']}
                self._stages = {k: (v[0], states.get(k)) for k, v in complete_game.stages(doc, moves).items()}
            except (ImportError, OSError, ValueError, KeyError, TypeError):
                self._stages = {}
            finally:
                sys.path.pop(0)
        return self._stages

    def entry_lines(self, e):
        """The lines of entry E as it runs (a pointer's file too), each stripped and its spaces folded."""
        text = Path(e['abs']).read_text(encoding='utf-8')
        if e['header'].get('file'):
            text += '\n' + (self.target_text(e) or '')
        return {fold(x) for x in text.splitlines() if x.strip() and not x.startswith('#')}

    # the tables, read when first asked
    def features(self):
        if self._features is None:
            try:
                doc = json.loads((self.root / 'docs/complete-game.json').read_text(encoding='utf-8'))
                self._features = {r['key']: r.get('name') or r['key'] for g in ('features', 'children', 'outside')
                                  for r in doc.get(g) or []}
            except (OSError, ValueError, KeyError, TypeError):
                self._features = {}
        return self._features

    def parents(self):
        """{row key: its parent row} of the parts of docs/complete-game.json (its children rows)."""
        if self._parents is None:
            try:
                doc = json.loads((self.root / 'docs/complete-game.json').read_text(encoding='utf-8'))
                self._parents = {r['key']: r['parent'] for r in doc.get('children') or [] if r.get('parent')}
            except (OSError, ValueError, KeyError, TypeError):
                self._parents = {}
        return self._parents

    def register(self):
        if self._register is None:
            # bugs.json and its frozen archives: a fixed or closed entry rotates into an archive and stays a register
            # entry (tools/bug_register.py load reads the same files); an unread bugs.json is still no register.
            try:
                reg = {b['id']: b for b in json.loads((self.root / 'docs/bugs/bugs.json').read_text(encoding='utf-8'))}
                for path in sorted((self.root / 'docs/bugs/archive').glob('*.json')):
                    for b in json.loads(path.read_text(encoding='utf-8')):
                        reg.setdefault(b['id'], b)
                self._register = reg
            except (OSError, ValueError, KeyError, TypeError):
                self._register = {}
        return self._register

    def pages(self):
        if self._pages is None:
            try:
                self._pages = {p['id']: p for p in json.loads((self.root / 'tests/lookbook/pages.json')
                                                              .read_text(encoding='utf-8'))['pages']}
            except (OSError, ValueError, KeyError, TypeError):
                self._pages = {}
        return self._pages

    def console_names(self):
        """(engine commands and cvars, dbg word rows, Morrowind console functions) of this tree, lower case."""
        if self._names is None:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            try:
                import console_commands_doc
                engine = {n.lower() for n in console_commands_doc.registered_names(self.root / 'engine/aga/src')}
                rows = [tuple(w.lower().split()) for _, w, _, _ in console_commands_doc.entries(
                    (self.root / 'config/debug-commands.txt').read_text(encoding='utf-8'))]
                mw = set()
                for c in json.loads((self.root / 'config/mwscript-console.json')
                                    .read_text(encoding='utf-8'))['commands']:
                    if c.get('state') in ('vm', 'alias', 'collision'):
                        mw.add(c['name'].lower())
                        if c.get('short'):
                            mw.add(c['short'].lower())
            except (OSError, ValueError, KeyError, TypeError):
                engine, rows, mw = set(), [], set()     # nothing is known: every console line is refused, never passed
            finally:
                sys.path.pop(0)
            self._names = (engine, rows, mw)
        return self._names

    def console_tables_read(self):
        engine, rows, mw = self.console_names()
        return bool(engine and rows and mw)

    def route_rows(self):
        """[(words, handler)] of this tree's dbg catalogue (config/debug-commands.txt), words lower case."""
        if self._routes is None:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            try:
                import console_commands_doc
                self._routes = [(tuple(w.lower().split()), h) for _, w, h, _ in console_commands_doc.entries(
                    (self.root / 'config/debug-commands.txt').read_text(encoding='utf-8'))]
            except (OSError, ValueError, KeyError, TypeError):
                self._routes = []      # no row is known: the console tables' own refusal says so
            finally:
                sys.path.pop(0)
        return self._routes

    def route_extras(self):
        """route_extra_chars of this tree (None when its source cannot be read: the console tables' refusal says so)."""
        if self._extras is None:
            self._extras = (route_extra_chars(self.root),)
        return self._extras[0]

    def command_known(self, text):
        engine, rows, mw = self.console_names()
        words = text.split()
        first = words[0].lower()
        if first == 'dbg':
            rest = tuple(w.lower() for w in words[1:])
            return not rest or any(r and r[0] == rest[0] for r in rows)
        # "ID"->Function or ID->Function, spaces round the arrow allowed: the console's own parse
        # (engine/aga/src/aw_mwconsole.c token, AW_MwConsoleParse: a quoted token, or a bare one up to a space,
        # a comma or the arrow); a quoted id holds spaces ("mehra milo"->getpos y)
        m = re.match(r'\s*(?:"[^"]*"|[^\s,"]+?)\s*->\s*([^\s,]+)', text)
        if m:
            return m.group(1).lower() in mw
        return first in engine or first in mw

    # -----------------------------------------------------------------------------------------------------------------
    def target_text(self, e):
        f = e['header'].get('file')
        p = self.root / f if f else None
        return p.read_text(encoding='utf-8') if p and p.is_file() else None

    def runner(self, e):
        """smoke (one harness session), journey (its parts), lookbook (the look book's session), dbgscript, stack."""
        if e['format'] == 'awdbg':
            return 'dbgscript'
        if e['format'] == 'stack':
            return 'stack'
        if e['header'].get('page'):
            return 'lookbook'
        text = self.target_text(e) if e['header'].get('file') else '\n'.join(s['text'] for s in e['steps'])
        return 'journey' if text and re.search(r'^(part|step|expect) ', text, re.M) else 'smoke'

    def journey_steps(self, e):
        text = self.target_text(e) if e['header'].get('file') else '\n'.join(s['text'] for s in e['steps'])
        return [int(x) for x in re.findall(r'^step ([0-9]+) ', text or '', re.M)]

    def expand(self, e, errors, called=None, handled=None):
        """The steps an .awdbg entry runs, its calls put in place: ([(record, unit number)], walk errors), and its
        handlers' macros checked. ERRORS gets every refusal. CALLED, when given (a dict), gets for each macro with an
        args row that the steps call the console lines it runs as called here (its own calls in place), under its name;
        HANDLED, when given (a list), the console lines of the handlers' macros."""
        out, walk, unit, saved = [], Walk(), 0, set()
        start = e['header'].get('start') or {}
        if start.get('kind') == 'save':
            saved.add(start.get('save'))
        handlers = {}

        def add(rec, no, where):
            try:
                walk.add(rec)
            except StepError as err:
                errors.append('%s line %d: %s%s' % (e['path'], no, where, err))
                return
            if rec['kind'] == 'command':
                if not self.command_known(rec['text']):
                    errors.append('%s line %d: %s%r is no console command, dbg word or Morrowind console function of '
                                  'this tree (tools/console_commands_doc.py registered_names, config/debug-commands.txt, '
                                  'config/mwscript-console.json)' % (e['path'], no, where, rec['text'].split()[0]))
                m = re.match(r'(?i)^(save|load) +("?)([^"]+)\2\s*$', rec['text'])
                if m and m.group(1).lower() == 'save':
                    saved.add(m.group(3).strip())
                elif m and m.group(3).strip() not in saved:
                    errors.append('%s line %d: %sload %s: no save %s before it in this entry and no start "save %s '
                                  'from ENTRY" (a broken save reference)' % (e['path'], no, where, m.group(3),
                                                                             m.group(3), m.group(3)))
            out.append((rec, unit))

        def collected(into, sink):
            """INTO, with each console line it takes also put in SINK (a macro's lines as one call runs them)"""
            def step(rec, no, where):
                if rec['kind'] == 'command':
                    sink.append(rec['text'])
                into(rec, no, where)
            return step

        def macro(name, words, no, chain, depth, into):
            """the call NAME WORDS (line NO of the entry) through CHAIN; into(rec, no, where) takes each step"""
            if depth >= MACRO_DEPTH:
                errors.append('%s line %d: macros nested deeper than 4' % (e['path'], no))
                return False
            m = self.get(name)
            if '.' in name or not m or m['format'] != 'awdbg':
                errors.append('%s line %d: no macro %s in the library (a call names an .awdbg entry)' % (e['path'], no,
                                                                                                       name))
                return False
            if m['name'] in chain:
                errors.append('%s line %d: macro %s %s' % (e['path'], no, m['name'], 'is the script itself'
                                                         if m['name'] == chain[0] else 'calls itself (through %s)'
                                                         % chain[1]))
                return False
            args = m['header'].get('args') or []
            if len(words) != len(args):
                errors.append('%s line %d: call %s gives %d word%s; its args row names %d (%s)'
                              % (e['path'], no, m['name'], len(words), '' if len(words) == 1 else 's', len(args),
                                 ' '.join(args) or 'none'))
                return False
            if called is not None and args:
                into = collected(into, called.setdefault(m['name'], []))
            depth0 = len(walk.open)
            for s in m['steps']:
                if s['kind'] == 'on':
                    errors.append('%s line %d: macro %s line %d: an on line belongs to the script, not a macro'
                                  % (e['path'], no, m['name'], s['line']))
                    continue
                raw = s['raw']
                try:
                    text = substitute(raw, words)
                except StepError as err:
                    errors.append('%s line %d: macro %s line %d: %s' % (e['path'], no, m['name'], s['line'], err))
                    continue
                if s['kind'] == 'call':
                    try:
                        cw = [substitute(w, words) for w in call_words(text)]
                    except StepError as err:
                        errors.append('%s line %d: macro %s line %d: %s' % (e['path'], no, m['name'], s['line'], err))
                        continue
                    macro(cw[0], cw[1:], no, chain + [m['name']], depth + 1, into)
                    continue
                try:
                    rec = parse_step(text)
                except StepError as err:
                    errors.append('%s line %d: macro %s line %d: %s' % (e['path'], no, m['name'], s['line'], err))
                    continue
                if rec['kind'] in ('else', 'end') and len(walk.open) == depth0:
                    errors.append('%s line %d: macro %s line %d: %s outside the macro\'s own blocks'
                                  % (e['path'], no, m['name'], s['line'], rec['text']))
                    continue
                into(rec, no, 'macro %s line %d: ' % (m['name'], s['line']))
            if len(walk.open) != depth0:
                errors.append('%s line %d: macro %s leaves a block open (or closes its caller\'s)' % (e['path'], no,
                                                                                                    m['name']))
                del walk.open[depth0:]
            return True

        for s in e['steps']:
            if s['kind'] == 'on':
                if s['event'] in handlers:
                    errors.append('%s line %d: a second handler for %s (line %d has one)' % (e['path'], s['line'],
                                                                                            s['event'],
                                                                                            handlers[s['event']]))
                    continue
                handlers[s['event']] = s['line']
                hout, keep = [], walk.open
                walk.open = []

                def handler_step(r, no, where):
                    try:
                        walk.add(r)
                    except StepError as err:
                        errors.append('%s line %d: %s%s' % (e['path'], no, where, err))
                    hout.append(r)
                macro(s['name'], s['words'], s['line'], [e['name']], 0, handler_step)
                walk.open = keep
                if handled is not None:
                    handled += [r['text'] for r in hout if r['kind'] == 'command']
                if len(hout) > MAX_STEPS or 1 + sum(r['need'] for r in hout) > POOL:
                    errors.append('%s line %d: the handler of %s has more steps than one batch of 64'
                                  % (e['path'], s['line'], s['event']))
                continue
            unit += 1
            if s['kind'] == 'call':
                macro(s['name'], s['words'], s['line'], [e['name']], 0, lambda r, no, w: add(r, no, w))
            else:
                add(s, s['line'], '')
        if walk.open:
            errors.append('%s: an %s without its end' % (e['path'], walk.open[0] if walk.open[0] != 'else' else 'if'))
        if not out:
            errors.append('%s: it has no steps' % e['path'])
        return out

    def parts(self, e, steps, errors, cut=None):
        """The parts the executor cuts the steps into (aw_script.c fill_part): their count; ERRORS gets a block or a
        call longer than one part; CUT, when given, gets each part's step texts. As fill_part cuts them: a part full
        inside a block ends before its outermost if; a part full at a waitfor line of the entry's own, right after a
        command line of its own, ends before that command, so the next part starts with the two (A WAIT STAYS WITH THE
        COMMAND BEFORE IT, DBGSCRIPT-PART-CUTS-COMMAND-FROM-WAIT-77: the wait reads the lines its step before printed);
        a macro call's steps are never such a line, as in the game."""
        units = []
        for rec, u in steps:
            if units and units[-1][0] == u:
                units[-1][1].append(rec)
            else:
                units.append((u, [rec]))
        own = {id(s) for s in e['steps']}   # the entry's own lines (expand passes them on; a call's steps are new)

        def plain(k):
            """unit K is one line of the entry's own (fill_part's last_plain), not a macro call's steps"""
            return len(units[k][1]) == 1 and id(units[k][1][0]) in own

        def waits(k):
            """unit K's line is a waitfor as the file has it (fill_part is_wait: a retry of one is not)"""
            r = units[k][1][0]
            return (r.get('raw') or r['text']).lstrip(' \t').startswith('waitfor ')

        i, n = 0, 0
        while i < len(units):
            start, count, used, depth, outer = i, 0, 1, 0, None
            while i < len(units):
                recs = units[i][1]
                if count + len(recs) <= MAX_STEPS and used + sum(r['need'] for r in recs) <= POOL:
                    for r in recs:
                        if r['kind'] in ('if', 'until'):
                            if depth == 0:
                                outer = i
                            depth += 1
                        elif r['kind'] == 'end':
                            depth -= 1
                    count += len(recs)
                    used += sum(r['need'] for r in recs)
                    i += 1
                    continue
                if i == start:
                    errors.append('%s: a macro call longer than one part of 64 steps' % e['path'])
                    return n
                if depth:
                    if outer == start:
                        errors.append('%s: a block (if ... end) longer than one part of 64 steps' % e['path'])
                        return n
                    i = outer
                elif (count > 1 and plain(i) and waits(i) and plain(i - 1) and
                      units[i - 1][1][0]['kind'] == 'command'):
                    i -= 1   # the wait stays with its command: both open the next part
                break
            n += 1
            if cut is not None:
                cut.append([r['text'] for _, recs in units[start:i] for r in recs])
        return n

    def shortcuts_in(self, lines, saved=None):
        """The shortcuts a list of console lines (and harness words) uses."""
        return set().union(*line_shortcuts(lines, saved))

    def session_lines(self, text):
        """The console lines and harness words of a session text: cmd lines, batch steps, journey probes."""
        out, batch, depth = [], False, 0
        for raw in text.splitlines():
            line = raw.strip()
            if not line or line.startswith('#'):
                continue
            w = line.split(' ', 1)
            rest = w[1].strip() if len(w) > 1 else ''
            if batch:
                if line == 'end' and depth == 0:
                    batch = False
                    continue
                if w[0] in ('if', 'until'):
                    depth += 1
                elif w[0] in ('end', 'endif'):
                    depth -= 1
                elif w[0] == 'retry':
                    out.append(rest.split(' ', 1)[1] if ' ' in rest else rest)
                elif w[0] not in ('sleep', 'waitfor', 'assert', 'else'):
                    out.append(line)
                continue
            if w[0] == 'batch':
                batch, depth = True, 0
            elif w[0] == 'cmd':
                out.append(rest)
            elif w[0] == 'probe' and ' ' in rest and not rest.split(' ', 1)[1].startswith('state '):
                out.append(rest.split(' ', 1)[1])
            elif w[0] in HOST_SHORTCUTS:
                out.append(line)
        return out

    def console_lines(self, e, steps=None):
        """The entry's console lines and harness words in their order (a stack's parts are checked as entries of their
        own: none here; an awdbg entry without its expanded STEPS: none)."""
        r = self.runner(e)
        if r == 'dbgscript':
            return [rec['text'] for rec, _ in steps or [] if rec['kind'] == 'command']
        if r == 'stack':
            return []
        text = self.target_text(e) if e['header'].get('file') else '\n'.join(s['text'] for s in e['steps'])
        if r == 'lookbook':
            prelude = self.root / 'tests/lookbook/prelude.txt'
            text = (prelude.read_text(encoding='utf-8') if prelude.is_file() else '') + '\n' + (text or '')
        return self.session_lines(text or '')

    def files_written(self, e):
        """The named save files (lower case) a run of the entry E writes: dbg savegame file NAME among its console lines,
        its calls in place."""
        cache = self.__dict__.setdefault('_files_written', {})
        if e['path'] not in cache:
            steps = self.expand(e, []) if self.runner(e) == 'dbgscript' and not e['header'].get('args') else None
            cache[e['path']] = named_save_files(self.console_lines(e, steps))
        return cache[e['path']]

    def used_shortcuts(self, e, steps=None):
        r = self.runner(e)
        if r == 'dbgscript':
            start = e['header'].get('start') or {}
            return self.shortcuts_in([rec['text'] for rec, _ in steps or [] if rec['kind'] == 'command'],
                                     [start.get('save')] if start.get('kind') == 'save' else ())
        if r == 'stack':
            found = set()
            for s in e['steps']:
                c = self.get(s['name'])
                if c:
                    found |= set(c['header'].get('shortcuts') or ())
            return found
        text = self.target_text(e) if e['header'].get('file') else '\n'.join(s['text'] for s in e['steps'])
        if r == 'lookbook':
            prelude = self.root / 'tests/lookbook/prelude.txt'
            text = (prelude.read_text(encoding='utf-8') if prelude.is_file() else '') + '\n' + (text or '')
        return self.shortcuts_in(self.session_lines(text or ''))

    def macro_shortcuts(self, e, called=()):
        """The shortcuts a macro with an args row can run (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): its own console lines with
        each word $1..$9 standing for a plain word, the shortcuts declared by the macros it calls, and its lines as the
        library's calls run them (CALLED: the console lines of every call of it, from Library.expand)."""
        own, calls = [], set()
        for s in e['steps']:
            if s['kind'] == 'call':
                c = self.get(s.get('name') or '')
                if c and c['header']:
                    calls |= set(c['header'].get('shortcuts') or ())
            elif s['kind'] == 'command':
                own.append(re.sub(r'\$[1-9]', 'x', s.get('raw') or s.get('text') or ''))
        return self.shortcuts_in(own) | calls | self.shortcuts_in(list(called))

    # -----------------------------------------------------------------------------------------------------------------
    def check(self):
        """Every refusal of the library (a list of lines; empty = the library passes)."""
        errors = list(self.errors)
        features, register, pages = self.features(), self.register(), self.pages()
        if not features:
            errors.append('docs/complete-game.json cannot be read: no feature row can be checked (an unread table is '
                          'never a pass)')
        if not register:
            errors.append('docs/bugs/bugs.json cannot be read: no register id can be checked')
        if not self.console_tables_read():
            errors.append('the console tables (engine/aga/src, config/debug-commands.txt, config/mwscript-console.json) '
                          'cannot be read: no console line can be checked')
        stems, targets, pagesseen, bodies, claimed, titles = {}, {}, {}, {}, set(), {}
        called = {}     # each macro with an args row: the console lines its calls run (Library.expand)
        for e in self.entries.values():
            errors += e['errors']
            h, p, name = e['header'], e['path'], e['name']
            row = h.get('recording') or ''
            if row.endswith(RECORDING):   # the recording it names is its own, also when the entry is refused
                claimed.add('/'.join(name.split('/')[:-1] + [row[:-len(RECORDING)]]))
            if e['errors'] or not h:
                if h.get('file'):     # counted as run, so the coverage refusal does not repeat the file's own
                    targets.setdefault(h['file'], p)
                if h.get('page'):
                    pagesseen.setdefault(h['page'], p)
                continue
            segs = name.split('/')
            if len(name) > NAME_MAX or '.' in name:
                errors.append('%s: the name %s is over %d characters or has a dot (the executor\'s names)'
                              % (p, name, NAME_MAX))
            stem = segs[-1].lower()
            if stem in stems:
                errors.append('%s: the short name %s twice (%s): one name runs one entry' % (p, segs[-1], stems[stem]))
            stems[stem] = p
            # the folder
            if segs[0] == 'mechanics' and (len(segs) < 3 or segs[1] != h['feature']):
                errors.append('%s: an entry of mechanics/ lives in mechanics/<its feature>/ (feature %s)'
                              % (p, h['feature']))
            if segs[0] == 'quests' and (len(segs) < 3 or segs[1] not in QUEST_GROUPS):
                errors.append('%s: an entry of quests/ lives in quests/<%s>/' % (p, '|'.join(QUEST_GROUPS)))
            if segs[0] == 'regression':
                rid = segs[-1]
                if rid not in h['register']:
                    errors.append('%s: a regression entry is named by its register id and lists it in its register '
                                  'row' % p)
                if register and rid not in register:
                    errors.append('%s: %s is not in the register (docs/bugs/bugs.json)' % (p, rid))
                elif register and register[rid].get('feature') and register[rid]['feature'] != h['feature']:
                    errors.append('%s: feature %s, but the register entry %s belongs to %s' % (
                        p, h['feature'], rid, register[rid]['feature']))
            # the tables
            if features and h['feature'] not in features:
                errors.append('%s: feature %s names no row of docs/complete-game.json' % (p, h['feature']))
            for rid in h['register']:
                if register and rid not in register:
                    errors.append('%s: register id %s is not in docs/bugs/bugs.json' % (p, rid))
            # the start
            st = h['start']
            if st['kind'] == 'save':
                src = self.get(st['from'])
                if not src or st['save'] not in (src['header'].get('saves') or ()):
                    errors.append('%s: start save %s from %s: no entry %s leaves that save (its saves row): a broken '
                                  'save reference' % (p, st['save'], st['from'], st['from']))
                elif st.get('file') and st['save'].lower() not in self.files_written(src):
                    errors.append('%s: start save file %s from %s: %s names it in its saves row but writes no named '
                                  'file of it (dbg savegame file %s, e.g. by call mechanics/saves/console_named_save '
                                  '%s): its run would leave nothing to load' % (p, st['save'], st['from'], st['from'],
                                                                              st['save'], st['save']))
            # the script browser (dbg scriptmenu, DBG-SCRIPT-MENU-PLAYTHROUGH-76): every entry it lists has a title of its
            # own; a menu row only where it can list one
            if menu_listed(e):
                if not h.get('title') and self.titles:
                    errors.append('%s: the script browser lists it (it runs alone): a title row (#%% title: a short '
                                  'line from its what row), or menu: no for a helper the others call' % p)
                elif not h.get('title'):
                    pass
                elif h['title'].lower() in titles:
                    errors.append('%s: the title %r twice (%s): the browser shows one name for one entry'
                                  % (p, h['title'], titles[h['title'].lower()]))
                else:
                    titles[h['title'].lower()] = p
            elif h.get('menu') == 'yes' or (h.get('menu') and e['format'] != 'awdbg'):
                errors.append('%s: a menu row, but the browser lists only an .awdbg entry that runs alone (no args '
                              'row, no seg_ name, not a draft)' % p)
            # the format's own rules
            r = self.runner(e)
            uses, expanded, handled = set(), None, []
            if e['format'] in ('awdbg', 'session'):   # no bare noclip toggle, in its own lines or the file it runs
                errors += noclip_toggle_problems(p, Path(e['abs']).read_text(encoding='utf-8'))
                pointed = self.target_text(e) if h.get('file') else None
                if pointed is not None:
                    errors += noclip_toggle_problems(h['file'], pointed)
            if e['format'] == 'awdbg':
                uses_args = any(re.search(r'\$[1-9]', s.get('raw') or s.get('text') or '') for s in e['steps'])
                if uses_args and not h.get('args'):
                    errors.append('%s: it uses $1..$9: a macro, with its args row' % p)
                if h.get('args') and not uses_args:
                    errors.append('%s: an args row but no $1..$9 in its steps' % p)
                # a door leg that ends on the run's done line alone (OPENING-PLAYED-FROM-RESTART-75)
                errors += done_line_leg_problems(p, [s.get('raw') or s.get('text') or '' for s in e['steps']])
                if not h.get('args'):
                    steps = self.expand(e, errors, called, handled)
                    cut = []
                    self.parts(e, steps, errors, cut)
                    errors += part_start_line_waits(p, cut)
                    errors += self.equiv_problems(e)
                    uses = self.used_shortcuts(e, steps)
                    expanded = steps
                    key = ('awdbg', tuple(r_['text'] for r_, _ in steps), tuple(sorted(h['register'])))
                    if key in bodies:
                        errors.append('%s: the same steps and register ids as %s (the same test under two names)'
                                      % (p, bodies[key]))
                    bodies.setdefault(key, p)
                else:
                    uses = self.shortcuts_in([s['text'] for s in e['steps'] if s.get('text') and '$' not in s['text']])
                    for s in e['steps']:   # a macro's own words are read when it is called; its other lines now
                        if s['kind'] == 'command' and not s.get('template') and not self.command_known(s['text']):
                            errors.append('%s line %d: %r is no console command, dbg word or Morrowind console '
                                          'function of this tree' % (p, s['line'], s['text'].split()[0]))
                errors += echo_token_problems(p, e['steps'])
                errors += npcattack_limit_problems(p, e['steps'], npcattack_limit_range(self.root))
                errors += shot_name_problems(p, e['steps'], shot_name_limit(self.root))
                errors += report_wait_problems(p, e['steps'])
                if h.get('file') or h.get('page'):
                    errors.append('%s: file and page rows belong to a session pointer' % p)
                if h['expect'] == 'target':
                    errors.append('%s: expect target is a pointer\'s or a stack\'s (an .awdbg entry lists its '
                                  'conditions, or in-play)' % p)
                if h['kind'] == 'recorded':
                    errors += self.recorded(e)
                elif h.get('recording'):
                    errors.append('%s: a recording row belongs to a recorded macro (kind recorded)' % p)
            elif e['format'] == 'session':
                if h.get('args'):
                    errors.append('%s: an args row belongs to an .awdbg macro' % p)
                if h['kind'] == 'recorded' or h.get('recording'):
                    errors.append('%s: a recorded macro is an .awdbg file the game wrote (kind recorded, its recording '
                                  'row)' % p)
                if h.get('file'):
                    if e['steps']:
                        errors.append('%s: a pointer runs its file as it stands: no session lines of its own (line %d)'
                                      % (p, e['steps'][0]['line']))
                    if self.target_text(e) is None:
                        errors.append('%s: file %s does not exist (a broken reference)' % (p, h['file']))
                    elif h['file'] in targets:
                        errors.append('%s: %s is already run whole by %s (one entry a file)' % (p, h['file'],
                                                                                              targets[h['file']]))
                    targets.setdefault(h['file'], p)
                    if h['file'].startswith('tests/lookbook/') and not h.get('page'):
                        errors.append('%s: a look book file runs through its page (page row)' % p)
                elif e['steps']:
                    if self.runner(e) == 'journey':
                        errors.append('%s: a journey (part, step, expect lines) is a session file of tests/sessions/ '
                                      'with its pointer entry (tools/journey_smoke.py runs it by its file)' % p)
                    bodies_key = ('session', tuple(s['text'] for s in e['steps']), tuple(sorted(h['register'])))
                    if bodies_key in bodies:
                        errors.append('%s: the same session and register ids as %s (the same test under two names)'
                                      % (p, bodies[bodies_key]))
                    bodies.setdefault(bodies_key, p)
                    for s in e['steps']:
                        if 'awdbg' == s['text'].split()[0]:
                            errors.append('%s line %d: awdbg lines are written by macro_library.py session, never by '
                                          'hand' % (p, s['line']))
                else:
                    errors.append('%s: a session entry is a pointer (file row) or has session lines' % p)
                if h.get('page'):
                    pg = pages.get(h['page'])
                    if not pg or pg.get('kind') != 'session' or 'tests/lookbook/%s' % pg.get('steps') != h.get('file'):
                        errors.append('%s: page %s is no look book session page whose steps are %s' % (
                            p, h['page'], h.get('file')))
                    elif h['page'] in pagesseen:
                        errors.append('%s: page %s is already run by %s' % (p, h['page'], pagesseen[h['page']]))
                    pagesseen.setdefault(h['page'], p)
                if h['expect'] not in ('target', 'in-play'):
                    errors.append('%s: a session\'s checks are its own lines (expect target or in-play)' % p)
                if h['expect'] == 'target' and not h.get('file'):
                    errors.append('%s: expect target is a pointer\'s' % p)
                uses = self.used_shortcuts(e)
            else:   # stack
                if h['expect'] != 'target':
                    errors.append('%s: a stack passes when every entry it runs passes (expect target)' % p)
                if h['kind'] == 'recorded' or h.get('recording'):
                    errors.append('%s: a recorded macro is an .awdbg file the game wrote (kind recorded, its recording '
                                  'row)' % p)
                runs = []
                for s in e['steps']:
                    c = self.get(s['name'])
                    if not c:
                        errors.append('%s line %d: run %s: no such entry (a broken route reference)' % (p, s['line'],
                                                                                                      s['name']))
                        continue
                    if c['name'] == name:
                        errors.append('%s line %d: a stack runs itself' % (p, s['line']))
                        continue
                    if c['header'].get('args'):
                        errors.append('%s line %d: %s is a macro (called with its words), not run alone' % (
                            p, s['line'], c['name']))
                    if c['header'].get('status') == 'draft':
                        errors.append('%s line %d: %s is a draft' % (p, s['line'], c['name']))
                    if s.get('selection'):
                        if self.runner(c) != 'journey':
                            errors.append('%s line %d: steps select the steps of a journey; %s is none' % (
                                p, s['line'], c['name']))
                        else:
                            have = self.journey_steps(c)
                            for k in s['selection']:
                                if k not in have:
                                    errors.append('%s line %d: %s has no step %d' % (p, s['line'], c['name'], k))
                    if c['header'].get('level') and LEVELS.index(c['header']['level']) < LEVELS.index(h['level']):
                        errors.append('%s line %d: the stack claims level %s; %s reaches %s at most' % (
                            p, s['line'], h['level'], c['name'], c['header']['level']))
                    runs.append((c['name'], tuple(s.get('selection') or ())))
                key = ('stack', tuple(runs), tuple(sorted(h['register'])))
                if key in bodies:
                    errors.append('%s: the same runs and register ids as %s (the same test under two names)'
                                  % (p, bodies[key]))
                bodies.setdefault(key, p)
                uses = self.used_shortcuts(e)
                if self.stack_cycle(e):
                    errors.append('%s: its stacks run each other in a circle' % p)
            # the aim: a strike only at a target the view is on (GYM-RING-AIM-CENTRE-MASS-74)
            if not (e['format'] == 'awdbg' and h.get('args')):
                lines = self.console_lines(e, expanded)
                for line in strikes_without_aim(lines):
                    errors.append('%s: it strikes (%s) with no aim at the target first: aim for the centre of mass by '
                                  'default, pan and tilt (dbg aim follow NAME or aw_aim follow NAME before it, or the '
                                  'automated fight: dbg fight, dbg fightallhostiles)' % (p, line))
                # a dbg word its route refuses; god mode turned on before a New Game that turns it off
                errors += dbg_route_problems(p, lines, self.route_rows(), self.route_extras())
                errors += god_reset_problems(p, lines)
                # a quick save with no character (the debug start has none)
                errors += quicksave_character_problems(p, lines, h.get('start'))
                # the named save files it writes are its saves row, one to one (a start "save file NAME from ENTRY"
                # loads the file by the row's name); an entry that writes none keeps its row as the quicksave's name
                files = named_save_files(lines)
                row = {s.lower() for s in h.get('saves') or ()}
                if files and files != row:
                    errors.append('%s: its saves row (%s) is not the named save files its steps write (dbg savegame '
                                  'file %s): each named file is a save of the row and each save of the row its file'
                                  % (p, ', '.join(sorted(row)) or 'none', ', '.join(sorted(files))))
            # the shortcuts, the kind and the level
            declared = set(h['shortcuts'])
            if uses - declared:
                errors.append('%s: its steps use %s, not declared in its shortcuts row' % (
                    p, ', '.join(sorted(uses - declared))))
            # and none declared that no step runs (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): the row and the kind say what
            # stood in for the player, so a shortcut no step runs makes a played entry read as assisted. Where the
            # checker reads every step: an .awdbg script (its calls in place, its handlers' macros too) and a stack
            # (its parts' rows); a macro with an args row after every call is read (below). A session's harness words
            # are read only in part (the look book's spot, the probes), so its row is not refused here.
            if r == 'stack' or (e['format'] == 'awdbg' and not h.get('args')):
                over = declared - uses - self.shortcuts_in(handled)
                if over:
                    errors.append(overdeclared_line(p, over))
            if h['kind'] == 'full-gameplay' and declared:
                errors.append('%s: kind full-gameplay with shortcuts (%s)' % (p, ', '.join(sorted(declared))))
            if h['kind'] in KIND_NEEDS and KIND_NEEDS[h['kind']] not in declared:
                errors.append('%s: kind %s without the %s shortcut' % (p, h['kind'], KIND_NEEDS[h['kind']]))
            errors += gym_kind_problems(self, p, e)
            if h['level'] in ('B', 'C'):
                on = sorted(s for s in declared if any(h['feature'] == f or (f.endswith('-') and h['feature']
                                                                                .startswith(f)) for f in SHORTCUTS[s]))
                if on:
                    errors.append('%s: level %s with a shortcut on the mechanic under test (%s on %s): it reaches A '
                                  'at most' % (p, h['level'], ', '.join(on), h['feature']))
            if h['level'] == 'C' and (h['kind'] != 'full-gameplay' or st['kind'] not in ('title', 'save')):
                errors.append('%s: level C is an end-to-end playthrough: full gameplay from the title menu (or from '
                              'a save: C from that save)' % p)
        # a macro with an args row: its own lines (each word standing for a plain one), the rows of the macros it
        # calls, and its lines as every call in the library runs them (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75)
        for e in self.entries.values():
            h = e['header']
            if e['errors'] or not h or e['format'] != 'awdbg' or not h.get('args'):
                continue
            over = set(h['shortcuts']) - self.macro_shortcuts(e, called.get(e['name'], ()))
            if over:
                errors.append(overdeclared_line(e['path'], over))
        for stem, path in sorted(self.recordings.items()):
            if stem not in claimed:
                errors.append('%s: a recording without its macro (a recorded macro %s.awdbg beside it whose recording '
                              'row names it)' % (shown(path, self.root), stem.split('/')[-1]))
        # a long recording's parts: each next part there, and the parts ending at a last part
        errors += self.next_parts()
        # the seen-in-play sweep list (the real library's is required, a test library's checked when it has one)
        sweep = self.sweep()
        if sweep is not None or self.coverage:
            errors += sweep_problems(self, sweep, self.row_stages(), self.coverage)
        # the claims list of the changes not yet seen in play (the real library's is required)
        claims = self.claims()
        if claims is not None or self.coverage:
            errors += claims_problems(self, claims)
        # the main quest's chain of rungs (tests/macros/main-chain.json; the real library's is required)
        if self.coverage:
            errors += _chain().problems(self)
        # the tries ledger (the real library's is required) and the last-pass rows it writes
        tries, bad = ledger(self)
        errors += bad + last_pass_problems(self, tries)
        # the proof records (review, approve: the real library's is required): a record that does not hold is refused
        errors += proof_records(self, tries)[2]
        # DBG-READMAP-ROUTE-77: the waypoint files, read as the game reads them, named FROM-to-TO, their head comments
        if self.base == self.root / LIBRARY:
            errors += _waypoints().problems(self.root)
        # coverage: every session file and look book session page has its entry
        if not self.coverage:
            return errors
        for f in sorted((self.root / 'tests/sessions').glob('*.txt')):
            rel = f.relative_to(self.root).as_posix()
            if rel not in targets:
                errors.append('%s has no library entry (every session runs by name: a pointer entry in %s/)'
                              % (rel, LIBRARY))
        for pid, pg in sorted(pages.items()):
            if pg.get('kind') == 'session' and pid not in pagesseen:
                errors.append('look book page %s (tests/lookbook/%s) has no library entry' % (pid, pg.get('steps')))
        return errors

    def recorded(self, e):
        """The refusals of a recorded macro (kind recorded, written by the game's recorder: engine/aga/src/aw_recorder.c
        macro_write): its recording beside it, named by its recording row, whole, of the sizes its head says, under the
        source's text limit; its place rows as the game wrote them, the recording's own start place; its steps the
        recorder's begin, its stretches from frame 0 to the recording's last frame in order, each with its wait, and
        its end."""
        h, p, name = e['header'], e['path'], e['name']
        stem, out = name.split('/')[-1], []
        if h.get('recording') != stem + RECORDING:
            return ['%s: a recorded macro names its recording in its recording row: %s%s (the game reads awdbg/%s%s '
                    'beside the script), not %s' % (p, stem, RECORDING, name, RECORDING, h.get('recording') or 'none')]
        places = h.get('place') or []
        need = ('map', 'local', 'facing', 'tilt')
        if not places or any(pl.get('anywhere') or not all(k in pl for k in need) for pl in places):
            out.append('%s: a recorded macro carries its start place as the game wrote it (map, local X Y Z, facing, '
                       'tilt): no place row, or one without them' % p)
        awr = Path(e['abs']).with_name(h['recording'])
        if not awr.is_file():
            return out + ['%s: its recording %s is missing beside it (a recorded macro runs only with it)'
                          % (p, h['recording'])]
        where = shown(awr, self.root)
        raw = awr.read_bytes()
        if len(raw) > RECORDING_MAX:
            out.append('%s: %d bytes, over the %d of a source text file (tools/release.py): record a shorter play'
                       % (where, len(raw), RECORDING_MAX))
        try:
            data = recording_bytes(raw)
            head = recording_head(data)
            place = recording_place(data)
            frames, _ = stream_records(data[head['stream_at']:head['stream_at'] + head['stream']])
        except MacroError as err:
            return out + ['%s: %s' % (where, err)]
        if frames != head['frames']:
            out.append('%s: its head says %d frames, its stream holds %d' % (where, head['frames'], frames))
        if places and not out:
            row = places[0]
            for key in ('map', 'type', 'game', 'local', 'global', 'facing', 'tilt', 'cell', 'region'):
                if (key in row or key not in ('cell', 'region')) and row.get(key) != place.get(key):
                    out.append('%s: its place row and its recording\'s start place differ (%s %s, recorded %s): the '
                               'place rows are the game\'s, never typed' % (p, key, row.get(key, 'none'),
                                                                           place.get(key, 'none')))
                    break
        # the steps: begin, the stretches in order over every frame, end, each followed by its wait
        begun = ended = False
        done, wait, after, text_word, nexted = 0, None, None, '', None
        for i, s in enumerate(e['steps']):
            text = s.get('text') or s.get('raw') or ''
            if wait:
                c = s.get('condition') or {}
                if s['kind'] == 'waitfor' and c.get('cond') == 'line' and c.get('arg') == wait:
                    wait = None
                    continue
                out.append('%s line %d: its %s step is followed by its wait (waitfor line %s timeout SECONDS)'
                           % (p, after, text_word, wait))
                wait = None
            if nexted is not None:
                out.append('%s line %d: a step after its next step (line %d: a part\'s last step names the next part)'
                           % (p, s['line'], nexted))
                nexted = None
            n = RECORDER_NEXT.match(text)
            if n:
                who, then = n.groups()
                if who != name:
                    out.append('%s line %d: dbg recorder next %s names another macro (this one is %s)'
                               % (p, s['line'], who, name))
                elif not ended:
                    out.append('%s line %d: a next step before its end step (a part names its next part after its '
                               'end)' % (p, s['line']))
                elif then == name or not re.fullmatch(r'[a-z]+(/[A-Za-z0-9_-]+)+', then) or len(then) > NAME_MAX:
                    out.append('%s line %d: dbg recorder next %s %s: the next part is another macro\'s name (a type '
                               'folder, then folders and the name)' % (p, s['line'], who, then))
                nexted = s['line']
                continue
            m = RECORDER_STEP.match(text)
            if not m:
                if i == 0:
                    out.append('%s line %d: its first step is the recorder\'s begin (dbg recorder begin %s)'
                               % (p, s['line'], name))
                continue
            text_word, who, a, b = m.groups()
            after = s['line']
            if who != name:
                out.append('%s line %d: dbg recorder %s %s names another macro (this one is %s)'
                           % (p, s['line'], text_word, who, name))
                continue
            if (text_word == 'frames') != (a is not None):
                out.append('%s line %d: dbg recorder begin and end take the name, frames the name and two frame '
                           'numbers' % (p, s['line']))
                continue
            if text_word == 'begin':
                if begun:
                    out.append('%s line %d: a second begin step' % (p, s['line']))
                begun, wait = True, 'Recorder: %s begins' % name
            elif text_word == 'frames':
                a, b = int(a), int(b)
                if not begun or ended:
                    out.append('%s line %d: a stretch outside its begin and end steps' % (p, s['line']))
                elif a != done or b <= a:
                    out.append('%s line %d: frames %d %d: the stretches follow each other from frame 0 (this one '
                               'starts at frame %d)' % (p, s['line'], a, b, done))
                done, wait = max(done, b), 'Recorder: %s frames %d-%d done' % (name, a, b)
            else:
                if ended or not begun:
                    out.append('%s line %d: an end step %s' % (p, s['line'], 'twice' if ended else 'before its begin'))
                ended, wait = True, 'Recorder: %s end: match' % name
        if wait:
            out.append('%s line %d: its %s step is followed by its wait (waitfor line %s timeout SECONDS)'
                       % (p, after, text_word, wait))
        if not begun or not ended:
            out.append('%s: a recorded macro has the recorder\'s begin and end steps (dbg recorder begin %s ... dbg '
                       'recorder end %s)' % (p, name, name))
        if done != head['frames']:
            out.append('%s: its stretches play frames 0-%d of the %d its recording holds' % (p, done, head['frames']))
        return out

    def next_parts(self):
        """The refusals of the library's long recordings as one run follows their parts (RECORDER-150-COMMAND-PARTS-77;
        aw_script.c AW_ScriptGoOn, which goes on with the next part a part names once its file ends): every next part
        a part names is a recorded macro of the library (a partial library, Library(partial=True), may lack it); and
        from any part the links end at a last part, within PARTS_MAX parts, never at a part met before. Parts that name
        each other would run for ever: the game refuses the revisit at its run too, and stops there."""
        links, out = {}, []
        for e in self.entries.values():
            then = recorded_next(e)
            if then is not None:
                links[e['name'].lower()] = (then, e)
        for key, (then, e) in sorted(links.items()):
            t = self.get(then)
            if not t:
                if not self.partial:
                    out.append('%s: its next part %s is not in the library (%s/%s.awdbg): a long recording\'s parts '
                               'are imported together, its run stops where a part is missing' % (e['path'], then,
                                                                                                LIBRARY, then))
            elif t['format'] != 'awdbg' or (t['header'] or {}).get('kind') != 'recorded':
                out.append('%s: its next part %s is not a recorded macro (%s): a part goes on with the next part of its '
                           'recording' % (e['path'], then, t['path']))
        rounds = set()
        named = {then.lower() for then, _ in links.values()}
        for key in sorted(links):
            seen, path, at = set(), [], key
            while at in links and at not in seen:
                seen.add(at)
                path.append(at)
                at = links[at][0].lower()
            if at in seen:
                ring = path[path.index(at):]
                first = min(ring)
                ring = ring[ring.index(first):] + ring[:ring.index(first)]
                if tuple(ring) not in rounds:
                    rounds.add(tuple(ring))
                    names = [links[k][1]['name'] for k in ring]
                    out.append('%s: its parts go round: %s -> %s (a part names a part the run went through before; '
                               'the run refuses it and stops there, a recording\'s last part names none)'
                               % (links[first][1]['path'], ' -> '.join(names), names[0]))
            elif key not in named and len(path) + (1 if self.get(at) else 0) > PARTS_MAX:
                out.append('%s: its parts run through %d files, over the %d one run goes through (aw_script.h '
                           'AW_SCRIPT_FILES_MAX)' % (links[key][1]['path'], len(path) + (1 if self.get(at) else 0),
                                                     PARTS_MAX))
        return out

    def stack_cycle(self, e, seen=()):
        if e['name'] in seen:
            return True
        for s in e['steps']:
            c = self.get(s.get('name', ''))
            if c and c['format'] == 'stack' and self.stack_cycle(c, seen + (e['name'],)):
                return True
        return False

    # -----------------------------------------------------------------------------------------------------------------
    # THE RUN PATH

    def closure(self, e):
        """The .awdbg entries an entry's run needs: itself and every macro it calls (its handlers' too)."""
        return entry_closure(self, e)

    def equiv_points(self, e):
        """The equivalence calls of the .awdbg entry E's own steps: [(macro name as EQUIV_SWAPS names it, LABEL, line)],
        and the refusals of their words and order ([], [] when it calls none)."""
        found, errors = [], []
        for s in e['steps']:
            if s.get('kind') != 'call':
                continue
            name = next((n for n in EQUIV_SWAPS if n.lower() == str(s.get('name', '')).lower()), None)
            if not name:
                continue
            words = s.get('words') or []
            if len(words) != 1 or not EQUIV_LABEL.match(words[0]):
                errors.append('%s line %d: call %s takes one LABEL, 1 to 17 of a-z 0-9 - _ (it names the save file '
                              'equiv-LABEL and the lists LABEL-before to LABEL-final)' % (e['path'], s['line'], name))
                continue
            found.append((name, words[0], s['line']))
        points = [x for x in found if x[0] == EQUIV_POINT]
        finals = [x for x in found if x[0] == EQUIV_FINAL]
        if found and len(points) != 1:
            errors.append('%s: %d calls of %s: an entry has one equivalence point (a second is a second run)'
                          % (e['path'], len(points), EQUIV_POINT))
        if len(finals) > 1:
            errors.append('%s: %d calls of %s: one end a point' % (e['path'], len(finals), EQUIV_FINAL))
        for name, label, line in finals:
            if not points or label != points[0][1] or line < points[0][2]:
                errors.append('%s line %d: call %s %s ends no point: it comes after call %s with the same LABEL'
                              % (e['path'], line, EQUIV_FINAL, label, EQUIV_POINT))
        if self.get(e['name']) is e and e['format'] == 'awdbg' and not e['header'].get('args'):
            called = [m['name'] for m in self.closure(e)[1:] if any(
                (s.get('kind') == 'call' and str(s.get('name', '')).lower() in [n.lower() for n in EQUIV_SWAPS])
                for s in m['steps'])]
            for m in called:
                errors.append('%s: its macro %s calls an equivalence point: call it from the entry itself, where the '
                              'library checks it with its variants' % (e['path'], m))
        return found, errors

    def equiv_problems(self, e, modes=None):
        """The refusals of the .awdbg entry E's equivalence point: its calls' words and order, and, for each of MODES
        (EQUIV_MODES when None), its steps with the variants' bodies in place of the point's macros (EQUIV_SWAPS), cut
        into the executor's parts and their line waits judged as check judges the entry's own (aw_script.c fill_part).
        [] for an entry without one."""
        modes = EQUIV_MODES if modes is None else modes
        found, errors = self.equiv_points(e)
        if not found or errors:
            return errors
        for mode in modes:
            swaps, missing = {}, []
            for name in sorted(set(x[0] for x in found)):
                v = self.get(EQUIV_SWAPS[name][mode])
                if not v or v['format'] != 'awdbg' or not v['header'].get('args'):
                    missing.append(EQUIV_SWAPS[name][mode])
                    continue
                swaps[name.lower()] = v
            if missing:
                errors.append('%s: --equiv %s needs the macro %s in the library' % (e['path'], mode,
                                                                                    ', '.join(missing)))
                continue
            keep = {k: self.entries[k] for k in swaps}
            found_errors = []
            try:
                for k, v in swaps.items():
                    self.entries[k] = dict(v, name=keep[k]['name'])
                steps = self.expand(e, found_errors)
                cut = []
                self.parts(e, steps, found_errors, cut)
                found_errors += part_start_line_waits(e['path'], cut)
            finally:
                self.entries.update(keep)
            errors += ['%s (with --equiv %s, the variants in place of the point)' % (x, mode) for x in found_errors]
        return errors

    def session_text(self, name, saves=None, equiv=None):
        """(the harness session that runs NAME, its start map or None). MacroError when NAME is not one session. An
        entry that starts from a save (start: save NAME from ENTRY, or save file NAME from ENTRY) needs SAVES, the
        saves folder a run of ENTRY kept (tools/engine_smoke.py --saves-out writes it as RUN/saves; the same folder
        goes into the run with --saves-in): the session loads its character's quicksave, or for the file form the named
        file saves/files/NAME.aws by its name, before the script runs. EQUIV (straight or reload): the entry's
        equivalence point and end run their variants' bodies (EQUIV_SWAPS, tests/macros/README.md "Save and load
        equivalence"), and its budget is EQUIV_EXTRA seconds longer."""
        e = self.get(name)
        if not e:
            raise MacroError('no library entry %s (macro_library.py list)' % name)
        errs = [x for x in self.check() if x.startswith(e['path'])]
        if errs:
            raise MacroError('%s does not pass the library check: %s' % (e['name'], errs[0]))
        swaps = {}
        if equiv is not None:
            if equiv not in EQUIV_MODES:
                raise MacroError('--equiv takes %s, not %s' % (' or '.join(EQUIV_MODES), equiv))
            if e['format'] != 'awdbg' or e['header'].get('args'):
                raise MacroError('%s: --equiv runs an .awdbg entry with an equivalence point (call %s LABEL)'
                                 % (e['name'], EQUIV_POINT))
            found, errs = self.equiv_points(e)
            if not any(x[0] == EQUIV_POINT for x in found):
                raise MacroError('%s calls no equivalence point: --equiv needs call %s LABEL in its steps (tests/'
                                 'macros/README.md, "Save and load equivalence")' % (e['name'], EQUIV_POINT))
            errs += self.equiv_problems(e, (equiv,))
            if errs:
                raise MacroError(errs[0])
            swaps = {n.lower(): self.get(EQUIV_SWAPS[n][equiv]) for n in set(x[0] for x in found)}
        h, r = e['header'], self.runner(e)
        start = h['start'].get('map')
        if h.get('args'):
            raise MacroError('%s is a macro: it is called (call %s %s), never run alone' % (
                e['name'], e['name'], ' '.join(h['args'])))
        load = []
        if h['start'].get('kind') == 'save':
            if saves is None:
                raise MacroError('%s starts from the save %s that %s leaves: name the saves folder of a run of %s '
                                 '(--saves DIR; the harness keeps a run\'s saves with --saves-out, as RUN/saves)'
                                 % (e['name'], h['start']['save'], h['start']['from'], h['start']['from']))
            if h['start'].get('file'):
                # the named file the start row names, and only that one (a file of another name, or the quicksave,
                # is never taken in its place)
                name = h['start']['save']
                if not (Path(saves) / 'files' / (name + '.aws')).is_file():
                    raise MacroError('%s starts from the save file %s that %s leaves (dbg savegame file %s), and %s '
                                     'holds no files/%s.aws: the run of %s never wrote it, or its saves were not kept '
                                     '(--saves-out)' % (e['name'], name, h['start']['from'], name, saves, name,
                                                        h['start']['from']))
                load = ['# the save %s, left by a run of %s: the named file saves/files/%s.aws (dbg savegame file '
                        '%s), loaded by its name (dbg loadgame file %s)' % (name, h['start']['from'], name, name,
                                                                            name),
                        'mark', 'cmd dbg loadgame file %s' % name, 'saw 300 Game restored', 'until loaded 300']
            else:
                who = save_character(saves)
                load = ['# the save %s, left by a run of %s: the quicksave (slot 0) of its character %s, loaded as '
                        'the quick load key loads it' % (h['start']['save'], h['start']['from'], who),
                        'mark', 'cmd aw_quickload %s 0' % who, 'saw 300 Game restored', 'until loaded 300']
        elif saves is not None:
            raise MacroError('%s starts from %s, not from a save: no saves folder goes with it' % (
                e['name'], h['start'].get('kind')))
        if load and r != 'dbgscript':
            raise MacroError('%s starts from a save but runs as %s: only an .awdbg entry is run from a save yet'
                             % (e['name'], r))
        head = ['# tests/macros/%s%s run by name (generated by tools/macro_library.py session; do not edit: '
                'regenerate)' % (e['name'], Path(e['path']).suffix)]
        if swaps:
            head.append('# --equiv %s: %s (save and load equivalence, tools/save_equivalence.py)' % (
                equiv, ', '.join('%s runs as %s' % (n, swaps[n.lower()]['name']) for n in sorted(EQUIV_SWAPS)
                                 if n.lower() in swaps)))
        if r == 'smoke':
            if h.get('file'):
                return '\n'.join(head) + '\n' + self.target_text(e), start
            return '\n'.join(head + [s['text'] for s in e['steps']]) + '\n', start
        if r != 'dbgscript':
            raise MacroError('%s runs as %s (more than one session or another runner): macro_library.py plan %s'
                             % (e['name'], r, e['name']))
        out = head + ['# its files into the remote folder\'s awdbg/, then the run as the console runs it']
        for name, path in self.waypoints_named(e):   # DBG-READMAP-ROUTE-77: the waypoint files its macros name
            body = Path(path).read_text(encoding='ascii').split('\n')
            if body and body[-1] == '':
                body.pop()
            out.append('awpoint %s/%s %d' % (WAYPOINTS, name, len(body)))
            out += body
        for m in self.closure(e):
            src = swaps.get(m['name'].lower(), m)   # --equiv: the variant's body under the point's own name
            body = Path(src['abs']).read_text(encoding='utf-8').split('\n')
            if body and body[-1] == '':
                body.pop()
            out.append('awdbg %s %d' % (m['name'], len(body)))
            out += body
            if m['header'].get('kind') == 'recorded':   # its recording beside it, in its text form as it stands
                rec = Path(m['abs']).with_name(m['header']['recording']).read_text(encoding='ascii').split('\n')
                if rec and rec[-1] == '':
                    rec.pop()
                out.append('awrec %s %d' % (m['name'], len(rec)))
                out += rec
        if h.get('kind') == 'recorded' and not load and not self.recording_saved(e):
            # RECORDED-SAMPLE-RUN-BY-ITS-STEPS-74: a recording without a save (the format sample) is refused by its own
            # begin step run alone (aw_recorder.c run_begin: it runs only with a repeat here), so it runs as the
            # recorder's repeat from where the player stands, one pass, judged by the repeat's result line
            out += ['until loaded 180', 'mark', 'cmd dbg recorder repeat %s here' % e['name'],
                    'saw %d RECORDER RESULT repeat %s: 1 of 1 passes match' % (h['budget'], e['name'])]
        else:
            # DBG-WRITEMAP-ROUTE-77: the run's trail on by default (dbg writemap: logs/writemap/NAME.csv in the game
            # folder and its wmap: lines in the console log, tools/run_trail.py), off after the script
            out += ['until loaded 180'] + load + ['cmd dbg writemap on %s' % trail_name(e['name']),
                                                  'script %s timeout %d' % (e['name'], h['budget'] +
                                                                            (EQUIV_EXTRA if swaps else 0)),
                                                  'cmd dbg writemap off']
        if isinstance(h['expect'], list):
            out.append('batch macroexpect timeout 60')
            out += ['assert ' + cond_text(c) for c in h['expect']]
            out.append('end')
        return '\n'.join(out) + '\n', start

    def waypoints_named(self, e):
        """The waypoint files the run of E names (closure_waypoints)."""
        return closure_waypoints(self, e)

    def recording_saved(self, e):
        """True when the recorded macro E's recording holds a save (its head's save bytes), so its begin step loads it;
        False for one without (the format sample) or one that cannot be read (its check says why)."""
        try:
            raw = Path(e['abs']).with_name(e['header']['recording']).read_bytes()
            return recording_head(recording_bytes(raw))['save'] > 0
        except (OSError, KeyError, MacroError):
            return False

    def plan(self, name):
        """The runs of NAME: a list of {entry, runner, start, budget, file, page, steps, commands}, in order. Each
        command is {"argv": [...], "stdout": FILE or null} run in the tree, with {out} (the run's own folder) and
        {harness} (the emulator arguments: --engine, --volume, --image-dir, --scratch, --roms ...) filled in by the
        caller, and {saves} for an entry that starts from a save (the saves folder a run of the entry its start row
        names kept: that run's {out}/saves); a run passes when every command exits 0. An entry with a saves row keeps
        its run's saves (--saves-out)."""
        e = self.get(name)
        if not e:
            raise MacroError('no library entry %s' % name)
        return self._plan(e, None)

    def _plan(self, e, selection):
        h, r = e['header'], self.runner(e)
        if r == 'stack':
            runs = []
            for s in e['steps']:
                c = self.get(s['name'])
                if c:
                    runs += self._plan(c, s.get('selection'))
            merged = []
            for run in runs:   # the look book's pages in one session, as tools/lookbook.py composes them
                if merged and run['runner'] == 'lookbook' and merged[-1]['runner'] == 'lookbook':
                    merged[-1]['page'] += ',' + run['page']
                    merged[-1]['entry'] += ',' + run['entry']
                    merged[-1]['budget'] += run['budget']
                    merged[-1]['commands'] = lookbook_commands(merged[-1]['page'])
                else:
                    merged.append(run)
            return merged
        run = {'entry': e['name'], 'runner': r, 'start': h['start'], 'budget': h['budget'], 'file': h.get('file'),
               'page': h.get('page'), 'steps': selection or []}
        start = ['--map', h['start']['map']] if h['start'].get('map') else []
        if h['start'].get('kind') == 'save':
            start += ['--saves-in', '{saves}']
        if h.get('saves'):
            start += ['--saves-out']
        if r in ('dbgscript', 'smoke'):
            run['commands'] = [cmd(['tools/engine_smoke.py', '--macro', e['name']] + start + ['--out', '{out}',
                                                                                             '{harness}'])]
            if any(isinstance(x, dict) and str(x.get('macro', '')).lower() == e['name'].lower()
                   for x in (self.sweep() or {}).get('rows') or []):   # a sweep row: seen or not, from its run
                run['commands'].append(cmd(['tools/macro_library.py', 'sweep', 'verdict', e['name'], '{out}']))
        elif r == 'journey':
            parts = re.findall(r'^part ([A-Z])', self.target_text(e) or '', re.M)
            parts = ['A'] + [x for x in parts if x != 'A']
            cmds = [cmd(['tools/journey_smoke.py', 'scripts', h['file'], '{out}/scripts'])]
            cmds += [cmd(['tools/engine_smoke.py', '--script', '{out}/scripts/part-%s.txt' % x] + start +
                         ['--out', '{out}/%s' % x, '{harness}']) for x in parts]
            judge = cmd(['tools/journey_smoke.py', 'judge', '{out}/scripts/journey.json'] + ['{out}/%s' % x
                                                                                              for x in parts],
                        '{out}/judge.txt')
            if selection:   # the journey's other steps are not this entry's verdict
                judge['decides'] = False
                cmds += [judge, cmd(['tools/macro_library.py', 'verdict', e['name'], '{out}/judge.txt', '--steps',
                                     ','.join(map(str, selection))])]
            else:
                cmds.append(judge)
            run['commands'] = cmds
        elif r == 'lookbook':
            run['commands'] = lookbook_commands(h['page'])
        return [run]


def cmd(argv, stdout=None):
    return {'argv': ['python3'] + argv, 'stdout': stdout}


# A run's saves (tools/engine_smoke.py --saves-out: the game's id1/saves as the run left it): a folder per character,
# p and eight hex digits (engine/aga/src/aw_save.c make_profile), its quicksave slot 0 in m00a.aws or m00b.aws (the two
# generations, aw_save.c path)
CHARACTER = re.compile(r'p[0-9a-f]{8}')
QUICKSAVE = ('m00a.aws', 'm00b.aws')


def save_character(folder):
    """The character whose quicksave a run from FOLDER (a run's saves) loads: the folder p and eight hex digits with
    the highest number, as the game's Load game menu picks one when no character is active
    (engine/aga/src/aw_savemenu.c AW_SaveMenuOpen). MacroError when there is none or it holds no quicksave."""
    folder = Path(folder)
    names = sorted((p.name for p in folder.iterdir() if p.is_dir() and CHARACTER.fullmatch(p.name)),
                   key=lambda n: int(n[1:], 16)) if folder.is_dir() else []
    if not names:
        raise MacroError('no saved character in %s (a folder p and eight hex digits, as a run kept it with '
                         '--saves-out)' % folder)
    if not any((folder / names[-1] / q).is_file() for q in QUICKSAVE):
        raise MacroError('the character %s in %s has no quicksave (%s): the run that should leave the save never '
                         'wrote it' % (names[-1], folder, ' or '.join(QUICKSAVE)))
    return names[-1]


def lookbook_commands(pages):
    return [cmd(['tools/lookbook.py', 'compose', '{out}/scripts', '--pages', pages]),
            cmd(['tools/engine_smoke.py', '--script', '{out}/scripts/lookbook-session.txt', '--map', 'seyda', '--out',
                 '{out}/run', '{harness}']),
            cmd(['tools/lookbook.py', 'judge', '{out}/report', '{out}/scripts:{out}/run'])]


def cond_text(c):
    if 'clock' in c:
        return 'clock ' + c['clock']
    if 'op' in c:
        n = ('%d' % c['number']) if c['number'] == int(c['number']) else ('%g' % c['number'])
        return ' '.join(x for x in (c['cond'], c.get('arg'), c['op'], n) if x)
    return ' '.join(x for x in (c['cond'], c.get('arg')) if x)


def verdict(selection, judge_text):
    """(passed, lines): the journey judge's check lines of the steps in SELECTION; no line for a step = FAIL."""
    keep, seen = [], set()
    for line in judge_text.splitlines():
        m = re.match(r'^(PASS|FAIL|KNOWN) step ([0-9]+) \(', line)
        if m and int(m.group(2)) in selection:
            keep.append(line)
            seen.add(int(m.group(2)))
    missing = [k for k in selection if k not in seen]
    passed = bool(keep) and not missing and not any(l.startswith('FAIL') for l in keep)
    tail = 'MACRO RESULT %s steps %s: %d check lines%s' % ('PASS' if passed else 'FAIL', ','.join(map(str, selection)),
                                                          len(keep), '; no line for step %s' % ','.join(
                                                              map(str, missing)) if missing else '')
    return passed, keep + [tail]


# ---------------------------------------------------------------------------------------------------------------------
# THE SEEN-IN-PLAY SWEEP (SEEN-IN-PLAY-SWEEP-73; tests/macros/sweep.json, tests/macros/README.md)

def fold(text):
    """TEXT stripped, its runs of spaces one space (a step as the list and the run's trace write it)."""
    return ' '.join(str(text).split())


def batch_lines(text):
    """The steps of the batches of a harness session TEXT ("batch ID ...", the steps, "end"), "#" lines left out."""
    out, batch, depth = [], False, 0
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        w = line.split(' ', 1)[0]
        if not batch:
            batch, depth = w == 'batch', 0
            continue
        if line == 'end' and depth == 0:
            batch = False
            continue
        if w in ('if', 'until'):
            depth += 1
        elif w in ('end', 'endif'):
            depth -= 1
        out.append(line)
    return out


# the console's parser (engine/aga/src/common.c COM_Parse, as Quake's) takes each of these as a token of its own, and the
# echo command prints its tokens joined by spaces: 'echo a: b' prints 'a : b'
ECHO_SPLIT = '{}()\':'


def echo_token_problems(path, steps):
    """The refusals of an .awdbg entry PATH that waits for (or asserts) a line of its own echo whose text holds a
    character the console's parser takes as a token of its own ({ } ( ) ' :): the echo prints it with spaces around it,
    so the wait as written never matches (MACRO-SMOKE-IN-PLAY-COLON-SPLIT-74: the smoke macro waited for 'macro smoke: in
    play' and the console printed 'macro smoke : in play'). An echo nobody waits for (a label in the log) passes."""
    echoes, out = [], []
    for s in steps:
        text = (s.get('text') or '').strip()
        if s.get('kind') == 'command' and re.match(r'^echo\s', text):
            echoes.append(text[4:].strip())
            continue
        c = s.get('condition') or {}
        arg = (c.get('arg') or '').strip().strip('"')
        if c.get('cond') != 'line' or not arg:
            continue
        bad = sorted(set(ch for ch in arg if ch in ECHO_SPLIT))
        if bad and any(arg in e for e in echoes):
            out.append('%s line %d: it waits for its own echo text %r, which holds %s: the console prints that as a '
                       'token of its own (with spaces around it), so the wait never matches; write the echo and its wait '
                       'without it' % (path, s.get('line', 0), arg, ' '.join(repr(ch) for ch in bad)))
    return out


def npcattack_limit_range(root):
    """(lowest, highest) seconds the engine's dbg npcattack takes for its limit, read from ROOT's
    engine/aga/src/aw_fight_rules.c (its refusal 'limit takes A to B seconds'); None when the tree has no such line."""
    try:
        text = (Path(root) / 'engine/aga/src/aw_fight_rules.c').read_text(encoding='utf-8', errors='replace')
    except OSError:
        return None
    m = re.search(r'limit takes (\d+) to (\d+) seconds', text)
    return (int(m.group(1)), int(m.group(2))) if m else None


SHOT_NAME_DEFAULT = 26
SHOT_COMMAND = re.compile(r'^(dbg screenshot|aw_screenshot|dbg logtofile|aw_logtofile)\s+(\S+)\s*$', re.I)


def shot_name_limit(root):
    """The longest name dbg screenshot and dbg logtofile take: AW_SHOTLOG_NAME in engine/aga/src/aw_shotlog.h (a tree
    without the file: 26, the v0.0.74 value)."""
    try:
        text = (Path(root) / 'engine/aga/src/aw_shotlog.h').read_text(encoding='utf-8', errors='replace')
    except OSError:
        return SHOT_NAME_DEFAULT
    m = re.search(r'#define\s+AW_SHOTLOG_NAME\s+(\d+)', text)
    return int(m.group(1)) if m else SHOT_NAME_DEFAULT


def shot_name_problems(path, steps, limit):
    """The refusals of an .awdbg entry PATH whose dbg screenshot NAME or dbg logtofile NAME asks for a name the engine
    refuses (aw_shotlog.c AW_ShotNameOk: A-Z a-z 0-9 - and _, up to LIMIT characters): the engine prints its refusal
    and writes no still and no log, so the entry's named picture is missing from its run (SEEN-IN-PLAY-SWEEP-73: a
    35-character still name passed the check and would have been refused in play). A name with $1..$9 is read when
    the macro is called; logtofile's own word off passes."""
    out = []
    for s in steps:
        text = (s.get('text') or '').strip()
        m = SHOT_COMMAND.match(text) if s.get('kind') == 'command' else None
        if not m or '$' in m.group(2) or (m.group(1).lower().endswith('logtofile') and m.group(2).lower() == 'off'):
            continue
        name = m.group(2)
        if not re.match(r'^[A-Za-z0-9_-]{1,%d}$' % limit, name):
            out.append('%s line %d: %s %s: the engine takes a name of A-Z a-z 0-9 - and _, up to %d characters '
                       '(engine/aga/src/aw_shotlog.c), refuses this one and writes nothing'
                       % (path, s.get('line', 0), m.group(1), name, limit))
    return out


def noclip_toggle_problems(path, text):
    """The refusals of a script or session file PATH (its TEXT) for each noclip toggle, noclip or dbg noclip with no word
    after it, tcl or togglecollision (tools/journey_smoke.py noclip_toggles): it turns noclip the other way whatever it
    was, so what it does hangs on every line before it; the line says the state it wants, noclip on or noclip off
    (ENDGAME-HEART-SESSION-66: in the v0.0.75-dev11 run of tests/sessions/endgame_whole.txt a dbg unstuck left noclip
    on, the next bare toggle turned it off and every aw_view placement after it was refused)."""
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import journey_smoke
    return ['%s line %d: %s' % (path, no, journey_smoke.noclip_toggle_reason(line))
            for no, line in journey_smoke.noclip_toggles(text)]


REPORT_COMMAND = re.compile(r'^(dbg combat|dbg werewolf|dbg mark spell|dbg gym report|chim actors ambient)\s*$'
                            r'|->get[a-z]+\b|^get[a-z]+\b', re.I)


def report_wait_problems(path, steps):
    """The refusals of an .awdbg entry PATH that waits twice in a row for lines of one report: a report command
    (REPORT_COMMAND: dbg combat, dbg werewolf, dbg mark spell, dbg gym report, chim actors ambient, a Get function)
    prints all its lines while it runs, and a waitfor line sees only the lines printed while the step before it and
    itself ran, so the first wait after the report sees them and the second never does (SEEN-IN-PLAY-SWEEP-73: two
    fighter entries waited for the combat report's "Potions:" or "Magic items:" line and then its "Actions:" line,
    and timed out on the second in the v0.0.74 release runs). Ask the report again before the second wait."""
    out, report, waits = [], None, 0
    for s in steps:
        kind, text = s.get('kind'), (s.get('text') or '').strip()
        if kind == 'command':
            report, waits = (text if REPORT_COMMAND.search(text) else None), 0
            continue
        if kind != 'waitfor' or (s.get('condition') or {}).get('cond') != 'line':
            report, waits = None, 0
            continue
        waits += 1
        if report and waits == 2:
            out.append('%s line %d: the second wait in a row for a line of the report %r: the report printed its lines '
                       'before the first wait, so this wait never sees them; ask the report again before it'
                       % (path, s.get('line', 0), report))
    return out


def npcattack_limit_problems(path, steps, limits):
    """The refusals of an .awdbg entry PATH whose dbg npcattack (or aw_npcattack) asks for a limit outside LIMITS, the
    engine's own range (npcattack_limit_range): the engine refuses the command, prints its usage and never writes the
    'dbg npcattack: at map' line its wait looks for (MACRO-NPCATTACK-LIMIT-BELOW-FLOOR-74: four entries asked for 2 to
    4 seconds against the engine's 5, and each timed out on its wait in the v0.0.74-dev8 wave)."""
    out = []
    if not limits:
        return out
    for s in steps:
        text = (s.get('text') or '').strip().lower()
        if s.get('kind') != 'command' or not re.match(r'^(dbg npcattack|aw_npcattack)\b', text):
            continue
        m = re.search(r'\blimit\s+(\S+)', text)
        if not m:
            continue
        value = m.group(1)
        if not value.isdigit() or not limits[0] <= int(value) <= limits[1]:
            out.append('%s line %d: dbg npcattack limit %s: the engine takes %d to %d seconds (engine/aga/src/'
                       'aw_fight_rules.c), refuses the command and never prints its "at map" line'
                       % (path, s.get('line', 0), value, limits[0], limits[1]))
    return out


def blind_line_waits(text):
    """The "waitfor line" steps of a harness session TEXT that can never see what they wait for: in a batch that comes
    right after the harness's own key press ("key", "xdo"), a waitfor line before the batch's first console command.
    The key acts in the game between two batches, so a line it brings (a box's text, an event) is printed before the
    batch starts, and a waitfor line sees only the lines printed while the step before it and itself ran. After a key a
    batch reads what holds now: the screen (a dbg screen report, waitfor screen) or the game's state (an item count, the
    journal). Found on the shrine's second box (SEEN-IN-PLAY-SWEEP-73)."""
    out, batch, depth, keyed, command = [], False, 0, False, False
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        w = line.split(' ', 1)[0]
        if not batch:
            if w == 'batch':
                batch, depth, command = True, 0, False
            else:
                keyed = w in ('key', 'xdo')
            continue
        if line == 'end' and depth == 0:
            batch, keyed = False, False
            continue
        if w in ('if', 'until'):
            depth += 1
        elif w in ('end', 'endif'):
            depth -= 1
        elif keyed and not command and re.match(r'^waitfor +line ', line):
            out.append(line)
        elif w not in ('sleep', 'waitfor', 'assert', 'else', 'retry'):
            command = True
    return out


# the characters the engine's dbg route passes in a word (engine/aga/src/aw_console.c route_format): letters, digits,
# - + . _, and in a command's word a space, an apostrophe, a comma and a colon; a route may take one character more of
# its own (its flag "NAME=!strcmp(r->command,"HANDLER");" and "(NAME && token[k]=='C')"), read from the tree
ROUTE_WORD = frozenset('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-+._' " ',:")


def route_extra_chars(root):
    """{handler: the characters its dbg route takes beyond ROUTE_WORD}, read from ROOT's engine/aga/src/aw_console.c
    route_format; None when the tree has no such file (nothing is judged from it)."""
    try:
        text = (Path(root) / 'engine/aga/src/aw_console.c').read_text(encoding='utf-8', errors='replace')
    except OSError:
        return None
    flags = dict(re.findall(r'\b(\w+)=!strcmp\(r->command,"([^"]+)"\);', text))
    out = {}
    for flag, ch in re.findall(r"\((\w+) && token\[k\]=='(.)'\)", text):
        if flag in flags:
            out.setdefault(flags[flag], set()).add(ch)
    return out


def console_words(text):
    """TEXT's words as the console's parser takes them: a double-quoted run is one word, its quotes left off."""
    return [a if q else b for q, a, b in re.findall(r'(")([^"]*)"|(?:)(\S+)', text)]


def dbg_route_problems(path, lines, rows, extras):
    """The refusals of an entry PATH whose console LINES hold a dbg line with a word its route refuses: a character
    outside ROUTE_WORD and outside what that row's route takes (EXTRAS, route_extra_chars). The engine answers such a
    line "Unknown debug command" and runs nothing, though its first word is a row of the catalogue, so the check of
    the first word alone (Library.command_known) passed it (RECORDER-MACRO-NAME-SLASH-REFUSED-74: the recorder's own
    steps name a macro TYPE/NAME, and the '/' failed mechanics/tooling/recorded_sample at its first step in the
    v0.0.74-dev8 wave). ROWS: [(words, handler)] of config/debug-commands.txt. dbg script goes to the script command as
    typed, never through a route."""
    out = []
    if extras is None:
        return out
    for line in lines:
        words = console_words(line)
        if len(words) < 2 or words[0].lower() not in ('dbg', 'debug') or words[1].lower() == 'script':
            continue
        low = tuple(w.lower() for w in words[1:])
        best, handler = 0, None
        for ws, h in rows:
            if len(ws) > best and low[:len(ws)] == ws:
                best, handler = len(ws), h
        if handler is None:
            continue
        allowed = ROUTE_WORD | extras.get(handler, set())
        for w in words[1 + best:]:
            bad = sorted(set(c for c in w if c not in allowed))
            if bad:
                out.append('%s: %s: the word %r holds %s, which the dbg route of %s refuses (engine/aga/src/aw_console.c '
                           'route_format): the console answers "Unknown debug command" and runs nothing'
                           % (path, line, w, ' '.join(repr(c) for c in bad), handler))
                break
    return out


# god mode on and off as the console takes it (dbg god / godmode, aw_godmode, Quake's god, the Morrowind console's
# tgm), and the commands that start a New Game (engine/aga/src/aw_scene.c hors_command and nerevarine_command:
# aw_game_reset(1); engine/aga/src/aw_loadfail.c complete_restart_command, dbg completegamerestart (dbg newgame,
# DBG-NEWGAME-MAINMENU-ALIASES-77): every reset New
# Game makes, then the new game from the prison ship, OPENING-PLAYED-FROM-RESTART-75)
GOD_ON = re.compile(r'^(?:(?:dbg|debug)\s+god(?:mode)?(?:\s+(?:on|1|true|yes))?|aw_godmode(?:\s+(?:on|1|true|yes))?|'
                    r'god|tgm|togglegodmode)\s*$', re.I)
GOD_OFF = re.compile(r'^(?:(?:dbg|debug)\s+god(?:mode)?|aw_godmode)\s+(?:off|0|false|no)\s*$', re.I)
NEW_GAME = re.compile(r'^(?:(?:dbg|debug)\s+aw\s+(?:hors|nerevarine)|aw_debug_(?:hors|nerevarine)|'
                      r'(?:dbg|debug)\s+(?:completegamerestart|newgame))\b', re.I)   # dbg newgame: its other name


def god_reset_problems(path, lines):
    """The refusals of an entry PATH whose console LINES turn god mode on before a New Game (dbg aw hors, dbg aw
    nerevarine) and never again after it: the New Game reset turns god mode off (engine/aga/src/aw_debug.c
    godmode_reset, a state of the reset; OpenMW's World::startNewGame sets its god mode off the same way,
    apps/openmw/mwworld/worldimp.cpp), so every step after it runs without god mode. In the v0.0.74-dev8 wave
    mechanics/containers/container_strip_both_opens turned it on first, took from an owned basket in view, and the
    player died to the five residents the theft set on him."""
    out, on, lost = [], None, None
    for line in lines:
        t = line.strip()
        if GOD_ON.match(t):
            on, lost = t, None
        elif GOD_OFF.match(t):
            on = None
        elif NEW_GAME.match(t):
            if on:
                lost = (on, t)
            on = None
    if lost:
        out.append('%s: god mode is turned on (%s) before %s, whose New Game reset turns it off again '
                   '(engine/aga/src/aw_debug.c godmode_reset), and never after it: turn it on after the reset'
                   % (path, lost[0], lost[1]))
    return out


# a quick save and a quick load as the console takes them (engine/aga/src/aw_save.c AW_SaveInit: aw_quicksave,
# aw_quickload [PROFILE [SLOT]]; since v0.0.75 also engine/aga/src/aw_savecmd.c: dbg quicksave, dbg savegame [SLOT or
# file NAME], dbg quickload [SLOT], dbg loadgame [SLOT or file NAME]; dbg loadgame alone only lists the saves), and
# the menu's New Game as the console takes it (aw_new_game: the opening played)
QUICKSAVE_LINE = re.compile(r'^(?:aw_quicksave|dbg quicksave)\s*$|^dbg savegame\b', re.I)
QUICKLOAD_LINE = re.compile(r'^(?:aw_quickload|dbg quickload)\b|^dbg loadgame\s+\S', re.I)


def console_save_kind(words):
    """The kind of save a dbg quickload or dbg loadgame SLOT (WORDS, lower case) loads: 'quick' (none, 0 or
    Quicksave), 'manual' (1 to 4 or Manual N; the four slots are one kind here), 'auto' (an autosave), 'file:NAME'
    (file NAME) or 'other' (words that name no slot; the game refuses them), as engine/aga/src/aw_savecmd_rules.c
    AW_SaveCmdSlot and AW_SaveCmdFileWord read them."""
    parts = words.lower().split()
    if len(parts) == 2 and parts[0] == 'file':
        return 'file:' + parts[1]
    text = re.sub(r'[\s"]', '', words.lower())
    if text in ('', '0', 'quicksave'):
        return 'quick'
    m = re.fullmatch(r'(manual|autosave)?(\d{1,2})', text)
    if not m:
        return 'other'
    n = int(m.group(2))
    if m.group(1) == 'manual':
        return 'manual' if 1 <= n <= 4 else 'other'
    if m.group(1) == 'autosave':
        return 'auto' if 1 <= n <= 16 else 'other'
    return 'manual' if 1 <= n <= 4 else 'auto' if 5 <= n <= 20 else 'quick' if n == 0 else 'other'


MENU_NEW_GAME = re.compile(r'^aw_new_game\b', re.I)


def quicksave_character_problems(path, lines, start):
    """The refusals of an entry PATH that starts from the debug start (START {'kind': 'map'}) and quick saves (its
    console LINES) before a New Game (dbg aw hors, dbg aw nerevarine, dbg completegamerestart, aw_new_game) or a load
    gave it a character. The
    debug start has none, and the game writes no save without one: aw_quicksave answers "Choose a character in Load
    game first: no save without one." (engine/aga/src/aw_save.c quicksave), and an entry waiting for "Saved Quicksave"
    waits in vain
    (the v0.0.74-dev9 wave: mechanics/death-corpses/actor_health_kill and mechanics/melee-ranged/actor_health_part1).
    A New Game makes the character (its first autosave makes the save folder). A start from a save, from the title
    (the New Game is played) or in play (a segment of a chain that has its character) is not judged."""
    if (start or {}).get('kind') != 'map':
        return []
    for line in lines:
        t = line.strip()
        if NEW_GAME.match(t) or MENU_NEW_GAME.match(t) or QUICKLOAD_LINE.match(t):
            return []
        if QUICKSAVE_LINE.match(t):
            return ['%s: a quick save (%s) from the debug start before any New Game or load: the debug start has no '
                    'character, and the game writes no save without one (aw_save.c quicksave: "Choose a character in '
                    'Load game first"); start a New Game first (call smoke/hors_new_game) or start from a save' %
                    (path, t)]
    return []


def done_line_leg_problems(path, steps):
    """The refusals of an .awdbg entry PATH (STEPS: its step texts in order) with a leg through a load door that ends on
    the run's done line alone: `waitfor line "interact: done"` (or goto's) right before a map wait, outside an `until
    map` loop. The done line comes on a failure too (`interact: done: failed: REASON: ...`), so the wait goes on to the
    map wait, which runs out far from the reason (OPENING-PLAYED-FROM-RESTART-75: on the v0.0.75-dev3 image the
    opening's hatch walk, map prison, Interior, "Imperial Prison Ship", local 32 54 43, facing S 164, P:0, ended
    "interrupted" by the tutorial box; its done line ended the wait and `waitfor map seyda` ran out 120 s later). Such a
    leg ends by its scene: `until map MAP tries N` around the use, its done line, a second and the load, as
    quests/main/seg_door_leg's does."""
    out, loops = [], []
    steps = [s.strip() for s in steps if s.strip() and not s.strip().startswith('#')]
    for i, s in enumerate(steps):
        word = s.split(' ', 1)[0]
        if word == 'until':
            loops.append(s)
        elif word == 'end' and loops:
            loops.pop()
        if not re.fullmatch(r'waitfor\s+line\s+"(interact|goto): done"(\s+timeout\s+\S+)?', s):
            continue
        after = steps[i + 1] if i + 1 < len(steps) else ''
        if re.match(r'^waitfor\s+map\b', after) and not any(re.match(r'^until\s+map\b', u) for u in loops):
            out.append('%s: %s, then %s: a failed run\'s done line ends the wait too, and the map wait runs out far '
                       'from the reason; end the leg by its scene: until map MAP tries N around the use, its done '
                       'line, a second and the load (quests/main/seg_door_leg)' % (path, s, after))
    return out


def recorded_next(e):
    """The next part a recorded macro E names (its step dbg recorder next E's-NAME NEXT; the last one when it has
    several, as the run takes the last), or None: not a recorded .awdbg entry, or no next step of its own name."""
    if not e or e.get('format') != 'awdbg' or (e.get('header') or {}).get('kind') != 'recorded':
        return None
    then = None
    for s in e.get('steps') or ():
        n = RECORDER_NEXT.match(s.get('text') or s.get('raw') or '')
        if n and n.group(1) == e['name']:
            then = n.group(2)
    return then


def part_start_line_waits(path, cut):
    """The refusals of an .awdbg entry PATH a line wait of which is the first step of a part after the first, right
    after a console command or a line wait in the part before (CUT: each part's step texts, Library.parts). The
    executor cuts a script into parts of 64 steps (aw_script.c fill_part) and runs each as a batch of its own; a line
    condition sees the lines printed while the step before it and itself ran, in its own batch (aw_exec.c lines_watch),
    so a line the step before it printed in the part before is never seen. The ladder's pair (a waitfor line on a
    command's done line, then one with timeout 1 on the outcome) fails so when the cut falls between them
    (quests/main/opening_seyda_to_caius in the v0.0.74-dev8 wave: its "Autodialogue: done: OK" wait opened part 3
    after the line had printed in part 2). A part's own first wait after a sleep or a state wait is not judged. CUT is
    the game's own cut (fill_part keeps a waitfor line of the file with a command line of the file right before it,
    Library.parts as well), so what is refused here is a split the game makes too: a wait after a wait, or after a
    macro call's last command."""
    out = []
    for prev, part in zip(cut, cut[1:]):
        if not prev or not part:
            continue
        first, before = part[0].strip(), prev[-1].strip()
        m = re.match(r'^(waitfor|assert)\s+line\b', first)
        if not m:
            continue
        b = before.split(' ', 1)[0]
        if re.match(r'^(waitfor|assert)\s+line\b', before) or b not in ('sleep', 'waitfor', 'assert', 'if', 'until',
                                                                         'else', 'end', 'retry'):
            out.append('%s: %s opens a part of its own (the executor\'s parts of 64 steps, aw_script.c fill_part) after '
                       '%s in the part before: it never sees a line printed there; keep the two in one part (wait '
                       'once, on the outcome, or move the cut)' % (path, first, before))
    return out


def sweep_problems(lib, sweep, stages, coverage=True):
    """The refusals of the seen-in-play sweep list SWEEP (Library.sweep) against the library LIB and the rows' STAGES
    ({row key: (stage, state)}, Library.row_stages). COVERAGE: every feature row not checked in play must be on it."""
    if sweep is None:
        return ['%s is missing: the seen-in-play sweep list (every row not checked in play: its entry, place and proof, '
                'or the reason it waits)' % SWEEP]
    if '_error' in sweep:
        return ['%s does not read as JSON: %s' % (SWEEP, sweep['_error'])]
    errs = []
    if sweep.get('schema') != 'sweep 1':
        errs.append('%s: schema is "sweep 1" (%s)' % (SWEEP, SWEEP_SCHEMA))
    extra = sorted(set(sweep) - {'schema', 'about', 'rows', 'left'})
    if extra:
        errs.append('%s: keys %s are not the list\'s (schema, about, rows, left)' % (SWEEP, ', '.join(extra)))
    rows, left = sweep.get('rows'), sweep.get('left')
    if not isinstance(rows, list) or not isinstance(left, list):
        return errs + ['%s: rows and left are lists' % SWEEP]
    if not stages:
        return errs + ['docs/complete-game.json cannot be read: no sweep row can be checked (an unread table is never '
                       'a pass)']
    named = {}

    def row_ok(at, key):
        if not isinstance(key, str) or key not in stages:
            errs.append('%s: row %s names no row of docs/complete-game.json' % (at, key))
            return False
        if key in named:
            errs.append('%s: row %s is on the list twice (%s)' % (at, key, named[key]))
            return False
        named[key] = at
        if stages[key][0] in SEEN_STAGES:
            errs.append('%s: row %s has moved to %s: it leaves the sweep list' % (at, key, stages[key][0]))
            return False
        return True
    for i, r in enumerate(rows):
        at = '%s rows[%d]' % (SWEEP, i)
        if not isinstance(r, dict) or sorted(r) != sorted(SWEEP_ROW_KEYS):
            errs.append('%s: a row has exactly the keys %s' % (at, ', '.join(SWEEP_ROW_KEYS)))
            continue
        if not row_ok(at, r['row']):
            continue
        e = lib.get(r['macro'])
        if not e:
            errs.append('%s: entry %s is not in the library' % (at, r['macro']))
            continue
        h = e['header']
        if e['errors'] or not h:
            errs.append('%s: entry %s does not pass the library check' % (at, r['macro']))
            continue
        if h['feature'] != r['row']:
            errs.append('%s: entry %s tests %s, not the row %s' % (at, e['name'], h['feature'], r['row']))
        try:
            place = parse_place(r['place']) if isinstance(r['place'], str) else None
        except MacroError as err:
            place = None
            errs.append('%s: %s' % (at, err))
        if place is not None:
            lacks = [k for k in SWEEP_PLACE_NEEDS if k not in place]
            if 'local' not in place and 'global' not in place:
                lacks.append('local or global X Y Z')
            if lacks:
                errs.append('%s: its place has no %s (the place rows: from the game\'s data, never guessed)'
                            % (at, ', '.join(lacks)))
            if place not in (h.get('place') or []):
                errs.append('%s: its place is not one of entry %s\'s place rows (the list copies the header\'s row)'
                            % (at, e['name']))
        proof = r['proof']
        if not isinstance(proof, list) or not proof or not all(isinstance(p, str) and p.strip() for p in proof):
            errs.append('%s: proof is a list of the entry\'s steps that show the row works' % at)
            continue
        lines = lib.entry_lines(e)
        for p in proof:
            if not re.match(r'^(waitfor|assert) ', p.strip()):
                errs.append('%s: proof %r is not a waitfor or assert step' % (at, p))
            elif fold(p) not in lines:
                errs.append('%s: proof %r is not a step of entry %s' % (at, p, e['name']))
        # a session's batch steps by the executor's own rules, every console line a command of this tree
        if e['format'] == 'session':
            text = lib.target_text(e) if h.get('file') else Path(e['abs']).read_text(encoding='utf-8')
            for step in batch_lines(text or ''):
                try:
                    rec = parse_step(step)
                except StepError as err:
                    errs.append('%s: entry %s: batch step %r: %s' % (at, e['name'], step, err))
                    continue
                if rec['kind'] == 'command' and not lib.command_known(rec['text']):
                    errs.append('%s: entry %s: batch step %r is no console command, dbg word or console function '
                                'of this tree' % (at, e['name'], step))
            for step in blind_line_waits(text or ''):
                errs.append('%s: entry %s: batch step %r comes after a key with no command before it: the key\'s '
                            'lines are printed before the batch starts, so it never sees them (read the screen with '
                            'dbg screen, or the state)' % (at, e['name'], step))
    for i, r in enumerate(left):
        at = '%s left[%d]' % (SWEEP, i)
        if not isinstance(r, dict) or sorted(r) != sorted(SWEEP_LEFT_KEYS):
            errs.append('%s: a left row has exactly the keys %s' % (at, ', '.join(SWEEP_LEFT_KEYS)))
            continue
        if row_ok(at, r['row']) and not (isinstance(r['why'], str) and len(r['why'].split()) >= 4):
            errs.append('%s: row %s needs its reason (why: a sentence)' % (at, r['row']))
    if coverage:
        for key, (stage, state) in sorted(stages.items()):
            if state == 'not-checked' and stage not in SEEN_STAGES and key not in named:
                errs.append('%s: row %s is not checked in play and not on the list (a row with its entry, or left '
                            'with why)' % (SWEEP, key))
    return errs


def claims_problems(lib, claims):
    """The refusals of the claims list CLAIMS (Library.claims) against the library LIB: each claim has its id, the
    file of the tree that makes it, what must be seen, its feature row of docs/complete-game.json (null only for a
    change that is not in the game, with why), its register entries (each in docs/bugs/bugs.json), its TODO items, and
    the entry that shows it in play with the steps of that entry that prove it (or macro null and why: no entry yet)."""
    if claims is None:
        return ['%s is missing: the claims list (every change a release calls made and tested and not seen in play: '
                'its row, its entry and its proof, or why it has none)' % CLAIMS]
    if '_error' in claims:
        return ['%s does not read as JSON: %s' % (CLAIMS, claims['_error'])]
    errs = []
    if claims.get('schema') != 'claims 1':
        errs.append('%s: schema is "claims 1" (%s)' % (CLAIMS, CLAIMS_SCHEMA))
    extra = sorted(set(claims) - {'schema', 'about', 'claims'})
    if extra:
        errs.append('%s: keys %s are not the list\'s (schema, about, claims)' % (CLAIMS, ', '.join(extra)))
    items = claims.get('claims')
    if not isinstance(items, list):
        return errs + ['%s: claims is a list' % CLAIMS]
    feats, reg, seen = lib.features(), lib.register(), {}
    if not feats:
        return errs + ['docs/complete-game.json cannot be read: no claim\'s row can be checked (an unread table is '
                       'never a pass)']
    for i, c in enumerate(items):
        at = '%s claims[%d]' % (CLAIMS, i)
        if not isinstance(c, dict) or not set(CLAIM_KEYS) <= set(c) or set(c) - set(CLAIM_KEYS + CLAIM_OPTIONAL):
            errs.append('%s: a claim has the keys %s, and why when it has no entry' % (at, ', '.join(CLAIM_KEYS)))
            continue
        cid = c['id']
        if not isinstance(cid, str) or not re.match(r'^[a-z0-9]+(-[a-z0-9]+)*$', cid):
            errs.append('%s: id %r is a lower-case name with hyphens' % (at, cid))
        elif cid in seen:
            errs.append('%s: id %s twice (claims[%d])' % (at, cid, seen[cid]))
        else:
            seen[cid] = i
        at = '%s claim %s' % (CLAIMS, cid)
        src = c['source']
        if not isinstance(src, str) or not src.split('#')[0] or not (lib.root / src.split('#')[0]).is_file():
            errs.append('%s: source %r is no file of the tree' % (at, src))
        if not isinstance(c['what'], str) or len(c['what'].split()) < 4:
            errs.append('%s: what is a sentence (what must be seen in play)' % at)
        why = c.get('why')
        has_why = isinstance(why, str) and len(why.split()) >= 4
        if c['row'] is None:
            if not has_why:
                errs.append('%s: a claim with no row is not in the game: why says so' % at)
        elif c['row'] not in feats:
            errs.append('%s: row %s names no row of docs/complete-game.json' % (at, c['row']))
        for key in ('register', 'todo'):
            if not isinstance(c[key], list) or not all(isinstance(x, str) and re.match(r'^[A-Z0-9]+(-[A-Z0-9]+)*$', x)
                                                       for x in c[key]):
                errs.append('%s: %s is a list of ids' % (at, key))
        for rid in c['register'] if isinstance(c['register'], list) else ():
            if isinstance(rid, str) and reg and rid not in reg:
                errs.append('%s: register %s is no entry of docs/bugs/bugs.json' % (at, rid))
        proof = c['proof']
        if c['macro'] is None:
            if not has_why:
                errs.append('%s: macro null needs why (a sentence: why no entry shows it yet)' % at)
            if proof != []:
                errs.append('%s: macro null has no proof steps' % at)
            continue
        e = lib.get(c['macro']) if isinstance(c['macro'], str) else None
        if not e:
            errs.append('%s: entry %s is not in the library' % (at, c['macro']))
            continue
        if e['errors'] or not e['header']:
            errs.append('%s: entry %s does not pass the library check' % (at, c['macro']))
            continue
        if not isinstance(proof, list) or not proof or not all(isinstance(p, str) and p.strip() for p in proof):
            errs.append('%s: proof is a list of the entry\'s steps that show the change in play' % at)
            continue
        lines = called_lines(lib, e)
        for p in proof:
            if not re.match(r'^(waitfor|assert|shot) ', p.strip()):
                errs.append('%s: proof %r is not a waitfor, assert or shot step' % (at, p))
            elif fold(p) not in lines:
                errs.append('%s: proof %r is not a step of entry %s or of an entry it calls' % (at, p, e['name']))
    return errs


def called_lines(lib, e, seen=None):
    """The lines of entry E as it runs (Library.entry_lines) and of every entry it calls, by its call steps."""
    seen = set() if seen is None else seen
    if e['name'].lower() in seen:
        return set()
    seen.add(e['name'].lower())
    lines = set(lib.entry_lines(e))
    for line in list(lines):
        words = line.split()
        if len(words) >= 2 and words[0] == 'call':
            sub = lib.get(words[1])
            if sub and sub['header'] and not sub['errors']:
                lines |= called_lines(lib, sub, seen)
    return lines


def sweep_media(lib, e):
    """[(word, name)] of the stills (shot NAME) and clips (rec NAME) entry E's session takes."""
    text = Path(e['abs']).read_text(encoding='utf-8') + '\n' + (lib.target_text(e) or '')
    return [(m.group(1), m.group(2)) for m in re.finditer(r'^(shot|rec) +([A-Za-z0-9_.-]+)\s*$', text, re.M)]


def sweep_verdict(lib, name, run):
    """(seen, lines) of sweep entry NAME's run folder RUN (tools/engine_smoke.py --out): the listed place and the
    run's own place lines (console log), each proof step's end in the batch traces (a waitfor line also needs its
    text in the console log), the stills and clip the entry takes; seen when every proof completed and every picture
    is there."""
    sweep = lib.sweep() or {}
    row = next((r for r in sweep.get('rows') or [] if isinstance(r, dict) and str(r.get('macro', '')).lower()
                == str(name).lower()), None)
    e = lib.get(name)
    if not row or not e:
        raise MacroError('%s is no entry of the sweep list (%s)' % (name, SWEEP))
    run = Path(run)
    if not run.is_dir():
        raise MacroError('%s is not a run folder' % run)
    console = '\n'.join(p.read_text(encoding='utf-8', errors='replace') for p in sorted(run.rglob('console.log')))
    ends = {}
    for p in sorted(run.rglob('batch-*.trace')):
        for line in p.read_text(encoding='utf-8', errors='replace').splitlines():
            parts = line.split(' | ')
            head = parts[0].split()
            if len(head) < 4 or head[0] != 'awx1' or len(parts) < 2:
                continue
            if head[3] in ('running', 'screen', 'event') or head[2].split('/')[0] in ('0', ''):
                continue
            ends[fold(parts[1])] = head[3]
    out = ['SWEEP row %s, entry %s' % (row['row'], e['name']), 'PLACE listed: %s' % row['place']]
    places = [x.strip() for x in console.splitlines() if x.strip().startswith(SWEEP_PLACE_LINES)]
    out += ['PLACE run: %s' % x for x in places] or ['PLACE run: no place line in the console log']
    missing = []
    for p in row['proof']:
        end = ends.get(fold(p))
        m = re.match(r'^waitfor line "(.*)"', p.strip())
        found = bool(m) and m.group(1) in console
        ok = end == 'completed' and (not m or found)
        out.append('%s %s (step %s%s)' % ('SEEN' if ok else 'NOT SEEN', p, end or 'not run',
                                          '' if not m else ', its line %s in the console log' %
                                          ('found' if found else 'not')))
        if not ok:
            missing.append(p)
    for word, stem in sweep_media(lib, e):   # the harness's shots/NAME.png (shot) and shots/NAME.mp4 (rec)
        hit = sorted(x for x in run.rglob(stem + ('.png' if word == 'shot' else '.mp4')) if x.is_file())
        out.append('%s %s: %s' % ('STILL' if word == 'shot' else 'CLIP', stem,
                                  ', '.join(x.relative_to(run).as_posix() for x in hit) or 'missing'))
        if not hit:
            missing.append('%s %s' % (word, stem))
    seen = not missing and bool(places)
    if not places:
        missing.append('the place lines')
    out.append('SWEEP RESULT %s row %s entry %s%s' % ('SEEN' if seen else 'NOT SEEN', row['row'], e['name'],
                                                     '' if seen else ': missing ' + '; '.join(missing)))
    return seen, out


# ---------------------------------------------------------------------------------------------------------------------
# THE TRIES LEDGER (QUEST-TRIES-LEDGER-74; tests/macros/README.md "Tries and outcomes", tests/macros/tries.schema.json)
#
# Every run of an entry is a try, PASS or FAILED. "try" reads it from the run folder (tools/engine_smoke.py --out:
# logs/console.log, logs/steps.log, script.txt, SESSION-REPORT.json, shots/) and appends it to tests/macros/tries.json:
# one sealed row a line, never typed, edited or removed. A PASS also moves the entry's last-pass row (the one route
# that writes it). The run's own lines decide everything: the result as tools/playthrough_report.py reads it (and, for
# a quest it knows, the quest ladder's verdict, tools/quest_ladder.py), the conversation from the autodialogue's lines
# (engine/aga/src/aw_autodial_rules.c), the journal from the Event lines, the place from the place lines, what
# happened (each rest's end line, the box, dialogue and attack Event lines: tools/quest_ladder.py happenings; a try
# written before 16 December 2026 has no such field: PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74). The tries
# are rendered per quest row of docs/complete-game.json (docs/macros/QUEST.md, the quest's outcome tree), and
# "untried" lists the Choice rows a run listed that no try took.

TRIES_END = ('the end of the list: tools/macro_library.py try writes each try above this line, one a line; a try is '
             'never typed, edited or removed')
TRIES_ABOUT = ('Every try of a library entry, PASS or FAILED, as tools/macro_library.py try read it from its run '
               'folder, each row sealed with the SHA-256 of its fields (tests/macros/tries.schema.json). The quest '
               'pages docs/macros/ and the last try and last pass of docs/MACROS.md are generated from it.')
TRIES_SINCE = '2026-12-15'   # the day the ledger began: a last-pass row of that day or before may stand without a try
PAGES = 'docs/macros'
PAGES_INDEX = PAGES + '/README.md'
RUN_STILLS = ('.png', '.jpg', '.jpeg', '.webp')
RUN_CLIPS = ('.mp4', '.webm', '.mkv')
VERSION_NAME = re.compile(r'^v(\d+)\.(\d+)\.(\d+)(?:-([a-z]+)(\d+))?$')
KIND_RANK = {'dev': 0, 'rc': 1}    # a release's candidates come before it; the release itself ranks after them
BUILD_RUN = re.compile(r'^\d{4}_\d\d_\d\d_(?P<version>v\d+\.\d+\.\d+(?:-[a-z]+\d+)?)_.*_(?P<commit>[0-9a-f]{7,40})$')
RUN_STAMP = re.compile(r'(?P<date>\d{4}-\d\d-\d\d) (?P<time>\d\d:\d\d) UTC$')
GENERATED_HEAD = re.compile(r'^_Generated from `[^`\n]+` with AmiWind v', re.M)
# the autodialogue's lines beyond those the quest ladder reads (engine/aga/src/aw_autodial_rules.c)
AD_LABEL = re.compile(r'^Autodialogue step \d+/\d+ (?P<step>.+?): "(?P<label>.*)" at -?\d+ -?\d+ \d+ \d+, '
                      r'generation \d+: ')
AD_LISTED = re.compile(r'^Autodialogue (?:choice|branch): (?P<choice>choice:\d+) "(?P<label>.*)" at -?\d+ -?\d+ \d+ '
                       r'\d+$')
AD_REPORT = re.compile(r'^Autodialogue report\b')
AD_ACTIVE = re.compile(r'^Autodialogue(?: step |: guided|: explore|: branch|: conversation open)')
AD_WAITS = ('waitfor line "Autodialogue', 'assert line "Autodialogue', 'dbg autodialogue')
IX_OPENED = re.compile(r'^interact: done: dialogue opened: (?P<id>.+?) \(with (?P<name>.+?), reference (?P<ref>\d+)')


def _chain():
    """tools/main_chain.py (the main quest's chain of rungs), imported when it is read."""
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import main_chain
    return main_chain


def _waypoints():
    """tools/waypoint_presets.py (the waypoint files and their status from the tries), imported when it is read."""
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import waypoint_presets
    return waypoint_presets


def trail_name(name):
    """The trail's name of entry NAME for dbg writemap on (aw_shotlog.c AW_ShotNameOk: 1 to 26 of A-Z a-z 0-9 - _):
    its last part, cut to 26."""
    leaf = re.sub(r'[^A-Za-z0-9_-]', '_', name.split('/')[-1])[:26]
    return leaf or 'trail'


def _readers():
    """tools/playthrough_report.py and tools/quest_ladder.py, imported when a try is read."""
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import playthrough_report
    import quest_ladder
    return playthrough_report, quest_ladder


class _NoPlaces:
    """The header place rows tools/playthrough_report.py adds to a row: a try keeps the run's own place lines."""

    def places(self, name, origin_line=0):
        return ''


def version_key(version):
    """The order of AmiWind versions: v0.0.74-dev3 < v0.0.74-dev10 < v0.0.74-rc1 < v0.0.74 < v0.0.75-dev1."""
    m = VERSION_NAME.match(str(version))
    if not m:
        return (-1, -1, -1, -1, -1)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)),
            KIND_RANK.get(m.group(4), 0) if m.group(4) else 9, int(m.group(5) or 0))


def try_order(row, at):
    """The order of the tries: by version, then date and time, then their place in the ledger (AT)."""
    return (version_key(row.get('version')), str(row.get('date')), str(row.get('time')), at)


def seal_of(row):
    """The SHA-256 of a try's fields (its seal left out), in a fixed form."""
    body = {k: v for k, v in row.items() if k != 'seal'}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
                          .encode('utf-8')).hexdigest()


def ledger_line(row):
    return '  %s,' % json.dumps(row, ensure_ascii=False)


def ledger_text(rows, about=TRIES_ABOUT):
    """The ledger file as the tool writes it: its head, one try a line in the order written, its end line."""
    return '\n'.join(['{', ' "schema": "tries 1",', ' "about": %s,' % json.dumps(about, ensure_ascii=False),
                      ' "tries": ['] + [ledger_line(r) for r in rows] +
                     ['  %s' % json.dumps(TRIES_END), ' ]', '}']) + '\n'


def tries_schema(lib):
    return json.loads((lib.root / TRIES_SCHEMA).read_text(encoding='utf-8'))


def row_problems(row, defs, at):
    """The refusals of one try ROW (AT names it): the schema, its seal, a PASS without a failure."""
    bad = validate(row, defs['row'], defs, at)
    if bad:
        return bad
    if row['seal'] != seal_of(row):
        return ['%s: its seal is not the SHA-256 of its fields: a try is written by tools/macro_library.py try from '
                'its run folder, never typed or edited' % at]
    if (row['result'] == 'PASS') != (row['failure'] is None):
        return ['%s: a PASS try has no failure and a FAILED try has its failure' % at]
    return []


def ledger(lib):
    """(the tries of LIB's ledger that pass, in the ledger's order; the ledger's refusals). A library without the
    file has no tries; the real library must have it."""
    p = lib.base / 'tries.json'
    if not p.is_file():
        return [], (['%s is missing: the tries ledger (tools/macro_library.py try writes it; an empty one holds its '
                     'head and its end line)' % TRIES] if lib.coverage else [])
    try:
        text = p.read_text(encoding='utf-8')
        doc = json.loads(text)
    except (OSError, ValueError) as err:
        return [], ['%s does not read as JSON: %s' % (TRIES, err)]
    if not isinstance(doc, dict) or sorted(doc) != ['about', 'schema', 'tries'] or doc['schema'] != 'tries 1' or \
            not isinstance(doc['tries'], list) or not isinstance(doc['about'], str):
        return [], ['%s: an object of schema "tries 1", about and tries (%s)' % (TRIES, TRIES_SCHEMA)]
    items = doc['tries']
    if not items or items[-1] != TRIES_END or items.count(TRIES_END) != 1:
        return [], ['%s: its list ends with its end line, once: %s' % (TRIES, json.dumps(TRIES_END))]
    try:
        defs = tries_schema(lib)['$defs']
    except (OSError, ValueError, KeyError) as err:
        return [], ['%s cannot be read: no try can be checked (%s)' % (TRIES_SCHEMA, err)]
    rows, errs, seen = [], [], {}
    for i, r in enumerate(items[:-1]):
        at = '%s try %d' % (TRIES, i + 1)
        bad = row_problems(r, defs, at)
        if not bad:
            key = (r['entry'].lower(), r['console'])
            if key in seen:
                bad = ['%s: the same run of %s as try %d (the same console log): one try a run' % (
                    at, r['entry'], seen[key])]
            else:
                seen[key] = i + 1
        errs += bad
        if not bad:
            rows.append(r)
    if all(isinstance(r, dict) for r in items[:-1]) and text != ledger_text(items[:-1], doc['about']):
        errs.append('%s is not in the form tools/macro_library.py try writes it: its head, one try a line in the '
                    'order written, its end line' % TRIES)
    return rows, errs


def last_pass_value(row):
    """The last-pass row a PASS try writes: its version, commit, date and run (the build run of the session's image
    when the run names it, else the run folder's name)."""
    return {'version': row['version'], 'commit': row['commit'], 'date': row['date'], 'run': row['build'] or row['run']}


def last_pass_line(v):
    return '%s %s %s %s' % (v['version'], v['commit'], v['date'], v['run'])


def last_of(rows, passed=False):
    """{entry, lower case: (its last try, or its last PASS try, its index in ROWS)}."""
    best = {}
    for at, r in enumerate(rows):
        if passed and r['result'] != 'PASS':
            continue
        k = r['entry'].lower()
        if k not in best or try_order(r, at) > try_order(*best[k]):
            best[k] = (r, at)
    return best


def last_pass_problems(lib, rows):
    """The last-pass rows the ledger does not write: one that is not the entry's last PASS try; one with no PASS try
    dated after the ledger began."""
    errs, best = [], last_of(rows, passed=True)
    for e in sorted(lib.entries.values(), key=lambda e: e['name']):
        h = e['header']
        if e['errors'] or not h:
            continue
        lp, b = h.get('last-pass'), best.get(e['name'].lower())
        if b:
            want = last_pass_value(b[0])
            if lp != want:
                errs.append('%s: its last-pass row is not its last PASS try of %s (%s): tools/macro_library.py try '
                            'writes it' % (e['path'], TRIES, last_pass_line(want)))
        elif isinstance(lp, dict) and str(lp.get('date')) > TRIES_SINCE:
            errs.append('%s: its last-pass row names no PASS try of %s: tools/macro_library.py try writes it from the '
                        'run folder, never by hand' % (e['path'], TRIES))
    return errs


def quest_of(lib, feature):
    """The quest row of docs/complete-game.json a feature row belongs to: the row itself, or the quest row above a
    part of it (quest-main-ending-heart: quest-main); '' outside the quest rows."""
    parents, key, seen = lib.parents(), str(feature or ''), set()
    while key in parents and key not in seen:
        seen.add(key)
        key = parents[key]
    return key if key.startswith('quest-') else ''


# ---- reading a run folder ----

def run_console(run):
    """(the run's console log logs/console.log, its lines): the log tools/playthrough_report.py reads as well."""
    p = run / 'logs' / 'console.log'
    if p.is_file():
        return p, p.read_text(encoding='utf-8', errors='replace').splitlines()
    return None, []


def run_report(run):
    """The run's SESSION-REPORT.json ({} when it has none)."""
    try:
        doc = json.loads((run / 'SESSION-REPORT.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return doc if isinstance(doc, dict) else {}


def took_value(reports):
    """The host seconds the sessions of REPORTS (their SESSION-REPORT.json) took, summed, to a tenth: a try's run
    time (its took field); None when one of them does not say it (host_s_whole)."""
    times = [r.get('host_s_whole') for r in reports]
    if not times or not all(isinstance(t, (int, float)) and not isinstance(t, bool) and t > 0 for t in times):
        return None
    return round(float(sum(times)), 1)


def run_build(report):
    """The build run the session's image came from (the folder before the image's own), '' when it is not named."""
    parts = [x for x in str(report.get('image') or '').replace('\\', '/').split('/') if x]
    return parts[-2] if len(parts) >= 2 and parts[-1] == 'image' else ''


def run_entry(pr, run):
    """The entry the harness ran by name (script.txt's head line, tools/macro_library.py session), or None."""
    for line in pr.read_lines(run / 'script.txt')[:3]:
        m = pr.SESSION_HEAD.match(line)
        if m:
            return m.group('name')
    return None


def norm_step(word):
    """An autodialogue step as the run prints it: lower case, '_' a space, its expected INFO entry (=N) left off, a
    bare topic as topic:NAME, goodbye as the button's."""
    w = re.sub(r'=-?\d+$', '', str(word).strip()).casefold().replace('_', ' ')
    if w in ('goodbye', 'button:goodbye'):
        return 'button:goodbye'
    return w if ':' in w else 'topic:' + w


def guided_steps(text):
    """The steps of a step TEXT "dbg autodialogue [id ...] guided S1 S2 ...", as the run prints them ([] else)."""
    words = text.split()
    low = [w.lower() for w in words]
    return [norm_step(w) for w in words[low.index('guided') + 1:]] if 'guided' in low else []


def entry_segment(ql, lines, name):
    """[(index, line)] of the entry's own run in a console log: an .awdbg entry's last run, from its start (or its
    refusal) to its done line; for any other entry the whole log."""
    def same(m):
        return m and re.sub(r'\.awdbg$', '', m.group('name')).lower() == name.lower()
    first = None
    for no, line in enumerate(lines):
        if same(ql.START.match(line)) or same(ql.REFUSED.match(line)):
            first = no
    if first is None:
        return list(enumerate(lines))
    out = []
    for no in range(first, len(lines)):
        out.append((no, lines[no]))
        if no > first and same(ql.DONE.match(lines[no])):
            break
    return out


def conversation(ql, seg):
    """The conversation the lines SEG ([(index, line)]) show: (path, listed, journal).

    PATH: every autodialogue step that ended, in order: the speaker (its name as the window shows it, lower case) and
    its reference when dbg interact opened it, the topic and the Choice rows taken in that topic before the step, the
    step, the label it pointed at, the answer's INFO entry, and OK or the autodialogue's word for its failure (REFUSED,
    TARGET NOT FOUND, WRONG OUTCOME, ...). A choice step belongs to the topic its OK line names. LISTED: the Choice
    rows an explore or branch run listed at the point the conversation was at. JOURNAL: the journal indexes the Event
    lines set, in order. A report's lines repeat the last run and are not read again."""
    path, listed, journal = [], [], []
    speaker, ref, topic, after = '', '', '', ()
    labels, report, refused = {}, False, False

    def add(sid, t, aft, label, entry, result):
        path.append({'speaker': speaker, 'ref': ref, 'topic': t, 'after': list(aft), 'step': sid, 'label': label,
                     'entry': entry, 'result': result})

    def failed(sid, kind):
        if sid.startswith(('topic:', 'link:')):
            add(sid, sid.split(':', 1)[1], (), '', None, kind)
        elif sid.startswith('choice:'):
            add(sid, topic, after, labels.pop(sid, ''), None, kind)
        else:
            add(sid, topic, after, '', None, kind)

    for no, line in seg:
        if AD_REPORT.match(line):
            report = True
            continue
        if AD_ACTIVE.match(line):
            report = False
        m = ql.AD_DONE.match(line)
        if m:
            if report:      # the report's copy of the done line
                report = False
                continue
            f = ql.AD_FAIL_STEP.match(line)
            if f:
                failed(norm_step(f.group('step')), f.group('kind'))
            continue
        m = IX_OPENED.match(line)
        if m:
            speaker, ref, topic, after = m.group('name').casefold(), m.group('ref'), '', ()
            continue
        m = ql.AD_OPEN.match(line)
        if m:
            refused = False
            if m.group('who').casefold() != speaker:
                speaker, ref, topic, after = m.group('who').casefold(), '', '', ()
            continue
        m = AD_LABEL.match(line)
        if m:
            labels[norm_step(m.group('step'))] = m.group('label')
            continue
        m = AD_LISTED.match(line)
        if m:
            row = {'speaker': speaker, 'ref': ref, 'topic': topic, 'after': list(after), 'choice': m.group('choice'),
                   'label': m.group('label')}
            if row not in listed:
                listed.append(row)
            continue
        m = ql.AD_OK.match(line)
        if m:
            sid = norm_step(m.group('step'))
            if m.group('topic') is None:      # the conversation closed (goodbye), at the point it was at
                add(sid, topic, after, labels.pop(sid, ''), None, 'OK')
                topic, after = '', ()
            elif sid.startswith('choice:'):
                t = m.group('topic').casefold()
                if t != topic:
                    topic, after = t, ()
                add(sid, t, after, labels.pop(sid, ''), int(m.group('entry')), 'OK')
                after = after + (sid,)
            else:
                labels.pop(sid, None)
                topic, after = m.group('topic').casefold(), ()
                add(sid, topic, (), '', int(m.group('entry')), 'OK')
            continue
        if ql.AD_REFUSED.match(line):   # refused before it ran: printed before the step line of its call
            refused = True
            continue
        m = ql.STEP.match(line)
        if m:
            s = ql.Step(no, m)
            if refused and s.text.startswith('dbg autodialogue'):
                refused = False
                steps = guided_steps(s.text)
                if steps:
                    failed(steps[0], 'REFUSED')
            continue
        m = ql.JOURNAL.match(line)
        if m:
            j = {'quest': m.group('quest'), 'index': int(m.group('index'))}
            if j not in journal:
                journal.append(j)
    return path, listed, journal


def first_failure(ql, seg):
    """(its position in SEG, the step, its match) of the first own step of SEG that failed, or None."""
    for i, (no, line) in enumerate(seg):
        m = ql.STEP.match(line)
        if m:
            s = ql.Step(no, m)
            if s.failed() and not s.handler:
                return i, s, m
    return None


def origin_of(ql, m):
    t = ql.TAIL.match(m.group('rest'))
    return '%s:%s' % (t.group('origin'), t.group('line')) if t and t.group('origin') else ''


def ad_cause(ql, seg, at):
    """(the dbg autodialogue call before position AT of SEG, with its origin; the autodialogue line that ended it
    without an OK: its refusal, printed before the call's step line, or its done line FAILED or STOPPED)."""
    c = None
    for i in range(at - 1, -1, -1):
        m = ql.STEP.match(seg[i][1])
        if m and ql.Step(seg[i][0], m).text.startswith('dbg autodialogue'):
            c = i
            break
    if c is None:
        return '', ''
    m = ql.STEP.match(seg[c][1])
    origin = origin_of(ql, m)
    call = ql.Step(seg[c][0], m).text + (' (%s)' % origin if origin else '')
    lo = c - 1
    while lo >= 0 and not ql.STEP.match(seg[lo][1]):
        lo -= 1
    line = ''
    for _, text in seg[lo + 1:at]:
        d = ql.AD_DONE.match(text)
        if ql.AD_REFUSED.match(text) or (d and d.group('result') != 'OK'):
            line = text.strip()
    return call, line


def in_run(run, path):
    """PATH by its name in the run folder RUN ('' when it is not in it): never a path of the machine."""
    if not path:
        return ''
    try:
        return Path(path).resolve().relative_to(Path(run).resolve()).as_posix()
    except ValueError:
        return ''


def failure_of(pr, ql, run, row, result, seg, verdict):
    """A try's failure as the ledger writes it, or None for a PASS. ROW: tools/playthrough_report.py's row of the
    entry; RESULT: the harness's smoke RESULT; VERDICT: the quest ladder's (None for a quest it does not know). A PASS
    needs all three; otherwise the kind: the first failing step's state (refused, failed, timed-out, hang,
    cancelled), stuck (dbg stucktest's STUCK), no end, station, harness or ladder; the step, its text and origin; for
    a wait on the autodialogue, the call before it and the autodialogue's own line; the rung and stage of the quest ladder; its console line;
    the still of the failure."""
    harness_ok = result is not None and result[0] == 'PASS'
    if row['verdict'] == 'PASSED' and harness_ok and (verdict is None or not verdict.fail):
        return None
    f = dict.fromkeys(('kind', 'step', 'text', 'origin', 'call', 'line', 'stage', 'rung', 'rung_name', 'still'), '')
    f['rung'] = None
    bad = first_failure(ql, seg)
    if bad is not None:
        i, s, m = bad
        f.update(kind=s.state, step='%s/%s' % (m.group('k'), m.group('n')), text=s.text, origin=origin_of(ql, m),
                 line=seg[i][1].strip())
        if s.text.startswith(AD_WAITS):
            f['call'], line = ad_cause(ql, seg, i)
            f['line'] = line or f['line']
    elif str(row.get('problems') or '').startswith('refused: '):
        f.update(kind='refused', line=next((x.strip() for _, x in seg if ql.REFUSED.match(x)), row['problems']))
    elif row['verdict'] == 'STALLED':
        f.update(kind='no end', line=row.get('problems') or 'no done line')
    elif row['verdict'] == 'FAILED':
        f.update(kind='station' if row.get('step_text') and not row.get('step') else 'failed',
                 line=row.get('step_text') or row.get('problems') or row.get('run_result') or '')
    elif not harness_ok:
        f.update(kind='no end' if result is None else 'harness',
                 line=('smoke RESULT %s %s' % (result[0], result[1])).strip() if result else
                 'no smoke RESULT line: the harness never ended')
    else:
        f.update(kind='ladder', line=verdict.result_line())
    # DBG-STUCK-TEST-75: the stuck test's failure (engine/aga/src/aw_exec.c AW_ExecStuck: the failed step's detail
    # "STUCK: ...", or between steps the batch's "stuck" event) is a kind of its own, with the test's own STUCK line
    # (the place, the view, the body, each try's gain); never a pass, never counted as an intervention
    stuck = next((x.strip() for _, x in seg if x.lstrip().startswith('STUCK: ')), '')
    if stuck and (bad is None or '(STUCK: ' in f['line']):
        f.update(kind='stuck', line=stuck)
    if verdict is not None and verdict.fail:
        rung, stage, _ = verdict.fail
        f.update(rung=rung, rung_name=ql.RUNGS.get(rung, '') if rung is not None else '', stage=stage or '')
    f['still'] = in_run(run, row.get('still'))
    return f


def read_try(lib, name, run, version, commit, date=None):
    """The try of entry NAME that the run folder RUN holds, as a sealed ledger row. MacroError refuses: an entry
    not in the library, a folder that holds no run of it (its script.txt names another entry, or nothing says it ran
    this one), no console log, a version, commit or date that is not one or that the run's own record (the image's
    build run, SESSION-REPORT.json) contradicts. A journey's or a look book page's run (more than one session) is
    read by parts_try."""
    pr, ql = _readers()
    e = lib.get(name)
    if not e or not e['header'] or e['errors']:
        raise MacroError('%s is no entry of the library that passes its check' % name)
    name, h = e['name'], e['header']
    run = Path(run).resolve()
    if not run.is_dir():
        raise MacroError('%s is not a run folder' % run)
    runner = lib.runner(e)
    if runner in ('journey', 'lookbook'):   # PROOF-LEVELS-AUTO-TRIES-75: the runs of more than one session
        return parts_try(lib, e, run, version, commit, date, runner)
    console, lines = run_console(run)
    if console is None:
        raise MacroError('%s has no console log (logs/console.log): a try is read from the run\'s own lines' % run.name)
    ran = run_entry(pr, run)
    if ran is not None and ran.lower() != name.lower():
        raise MacroError('the run %s ran %s, not %s (its script.txt)' % (run.name, ran, name))
    seg = entry_segment(ql, lines, name)
    if ran is None and len(seg) == len(lines) and not any(
            re.sub(r'\.awdbg$', '', m.group('name')).lower() == name.lower()
            for m in (ql.START.match(x) or ql.REFUSED.match(x) for x in lines) if m):
        raise MacroError('the run %s does not say it ran %s (no "# tests/macros/%s... run by name" head in its '
                         'script.txt, no dbgscript line of it in its console log)' % (run.name, name, name))
    report = run_report(run)
    build = run_build(report)
    b = BUILD_RUN.match(build)
    if b and (b.group('version') != version or not (commit.startswith(b.group('commit')) or
                                                     b.group('commit').startswith(commit))):
        raise MacroError('the run %s played the image of build %s (version %s, commit %s): --version %s --commit %s '
                         'do not agree' % (run.name, build, b.group('version'), b.group('commit'), version, commit))
    stamp = RUN_STAMP.search(str(report.get('stamp_end') or report.get('stamp_start') or ''))
    if stamp and date and date != stamp.group('date'):
        raise MacroError('the run %s ended on %s (its SESSION-REPORT.json): --date %s does not agree' % (
            run.name, stamp.group('date'), date))
    rows, result = pr.read_run(run, _NoPlaces())
    row = next((r for r in rows if r['macro'].lower() == name.lower()), None)
    if row is None and ran is not None:
        row = pr.harness_row(run, lines, result, _NoPlaces(), [])
    if row is None:
        raise MacroError('the run %s holds no run of %s' % (run.name, name))
    verdict = ql.verdict(lines, name) if name in ql.QUESTS else None
    failure = failure_of(pr, ql, run, row, result, seg, verdict)
    path, listed, journal = conversation(ql, seg)
    place = str(row.get('place') or '').split(' (the last in the console log', 1)[0] if failure else ''
    if not place:
        upto = None
        if failure:
            bad = first_failure(ql, seg)
            upto = seg[bad[0]][0] if bad else None
        place = pr.last_place(dict(seg), upto)
    shots = run / 'shots'
    files = sorted(p for p in shots.rglob('*') if p.is_file()) if shots.is_dir() else []
    out = {'entry': name, 'quest': quest_of(lib, h['feature']), 'feature': h['feature'], 'run': run.name,
           'build': build, 'version': version, 'commit': commit,
           'date': stamp.group('date') if stamp else (date or datetime.datetime.now(datetime.timezone.utc)
                                                       .strftime('%Y-%m-%d')),
           'time': stamp.group('time') if stamp else '',
           'result': 'FAILED' if failure else 'PASS', 'ladder': verdict.result_line() if verdict else '',
           'failure': failure, 'path': path, 'listed': listed, 'journal': journal,
           'happened': [{'kind': k, 'line': t} for _, k, t, _ in ql.happenings(seg)], 'place': place,
           'stills': [p.relative_to(run).as_posix() for p in files if p.suffix.lower() in RUN_STILLS],
           'clips': [p.relative_to(run).as_posix() for p in files if p.suffix.lower() in RUN_CLIPS],
           'console': hashlib.sha256(console.read_bytes()).hexdigest()}
    walked = _waypoints().run_walks([x for _, x in seg], run, lib.root)   # DBG-READMAP-ROUTE-77
    if walked:
        out['waypoints'] = walked
    t = took_value([report])
    if t is not None:
        out['took'] = t
    out['seal'] = seal_of(out)
    bad = row_problems(out, tries_schema(lib)['$defs'], 'the try')
    if bad:
        raise MacroError('the try does not fit %s, nothing written: %s' % (TRIES_SCHEMA, '; '.join(bad)))
    return out


# ---- reading a journey's or the look book's run folder (PROOF-LEVELS-AUTO-TRIES-75) ----

JOURNEY_SOURCE = re.compile(r'^# generated by tools/journey_smoke\.py from (?P<file>.+?), part (?P<part>\S+); ')
JOURNEY_MARK = re.compile(r'^JOURNEY STEP (?P<step>[0-9]+)\s*$')
JOURNEY_STOP = re.compile(r'^STOP part (?P<part>\S+) (?:in step (?P<step>[0-9]+)|before step 1): (?P<why>.*)$')
JOURNEY_FAIL = re.compile(r'^FAIL step (?P<step>[0-9]+) \(')
FAIL_STILL = re.compile(r'fail|missing', re.I)


def _judges():
    """tools/journey_smoke.py and tools/lookbook.py, imported when a journey's or the look book's try is read."""
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import journey_smoke
    import lookbook
    return journey_smoke, lookbook


def session_dirs(run, folders):
    """The session folders of FOLDERS that hold a console log, in order: [(folder, its console log, its lines)]."""
    out = []
    for f in folders:
        if f is None:
            continue
        console, lines = run_console(f)
        if console is not None:
            out.append((f, console, lines))
    return out


def sessions_build(sessions, run, version, commit, date):
    """(build run, the last session's end stamp match or None) of the sessions' SESSION-REPORT.json files, refused
    when one session's image or the last one's end day disagrees with --version, --commit or --date."""
    build, stamp = '', None
    for folder, _, _ in sessions:
        report = run_report(folder)
        b_run = run_build(report)
        b = BUILD_RUN.match(b_run)
        if b and (b.group('version') != version or not (commit.startswith(b.group('commit')) or
                                                         b.group('commit').startswith(commit))):
            raise MacroError('the run %s played the image of build %s in %s (version %s, commit %s): --version %s '
                             '--commit %s do not agree' % (run.name, b_run, folder.name, b.group('version'),
                                                           b.group('commit'), version, commit))
        build = build or b_run
        stamp = RUN_STAMP.search(str(report.get('stamp_end') or report.get('stamp_start') or '')) or stamp
    if stamp and date and date != stamp.group('date'):
        raise MacroError('the run %s ended on %s (its SESSION-REPORT.json): --date %s does not agree' % (
            run.name, stamp.group('date'), date))
    return build, stamp


def step_end(lines, step):
    """The index of the last line of journey step STEP in LINES (a session's console lines, its JOURNEY STEP
    markers), None when no marker of it is there."""
    start = next((no for no, line in enumerate(lines) if JOURNEY_MARK.match(line) and
                  int(JOURNEY_MARK.match(line).group('step')) == step), None)
    if start is None:
        return None
    for no in range(start + 1, len(lines)):
        if JOURNEY_MARK.match(lines[no]):
            return no - 1
    return len(lines) - 1


def fail_still(run, folder):
    """The still that shows a session's failure: a shot named for it (fail, missing), else its final shot, else ''."""
    shots = folder / 'shots'
    files = sorted(p for p in shots.rglob('*') if p.is_file() and p.suffix.lower() in RUN_STILLS) \
        if shots.is_dir() else []
    pick = next((p for p in files if FAIL_STILL.search(p.name)), None) or \
        next((p for p in files if p.name == 'final.png'), None)
    return pick.relative_to(run).as_posix() if pick else ''


def journey_origin(lib, e, step):
    """FILE:LINE of the line "step STEP ..." in the entry's journey file (the file alone when it has none)."""
    f = e['header'].get('file') or e['path']
    for no, line in enumerate((lib.target_text(e) or '').splitlines(), 1):
        if re.match(r'^step %d ' % step, line):
            return '%s:%d' % (f, no)
    return f


def journey_try(lib, e, run):
    """(the judge's lines, failure or None, [session folders in part order], the segment to read, UPTO) of a journey's
    run folder as the library's plan leaves it (OUT/scripts from tools/journey_smoke.py scripts, each part's session
    in OUT/PART). The journey is judged again from the folder: tools/journey_smoke.py judge on its own journey.json."""
    js, _ = _judges()
    scripts = run / 'scripts'
    try:
        journey = json.loads((scripts / 'journey.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        raise MacroError('the run %s holds no journey (scripts/journey.json, written by tools/journey_smoke.py '
                         'scripts)' % run.name)
    want = Path(e['header'].get('file') or '').name
    names = set()
    for p in sorted(scripts.glob('part-*.txt')):
        m = JOURNEY_SOURCE.match(p.read_text(encoding='utf-8', errors='replace').split('\n', 1)[0])
        names.add(m.group('file') if m else '?')
    if names != {want}:
        raise MacroError('the run %s ran the journey %s, not %s of %s (its scripts/part-*.txt heads)' % (
            run.name, ', '.join(sorted(names)) or 'of no file', want, e['name']))
    folders = [run / p['name'] if (run / p['name']).is_dir() else None for p in journey['parts']]
    sessions = session_dirs(run, folders)
    if not sessions:
        raise MacroError('the run %s has no console log in any part (PART/logs/console.log): a try is read from the '
                         'run\'s own lines' % run.name)
    passed, lines = js.judge(journey, [js.read_run(f) if f is not None else None for f in folders])
    total = len(journey.get('steps') or [])
    stop = next((JOURNEY_STOP.match(x) for x in lines if JOURNEY_STOP.match(x)), None)
    fail = next((JOURNEY_FAIL.match(x) for x in lines if JOURNEY_FAIL.match(x)), None)
    result = next((x for x in reversed(lines) if x.startswith('JOURNEY RESULT')), 'no JOURNEY RESULT line')
    # the segment: every part's console lines in part order; a failure's place is read up to the end of its step
    seg, upto, offset = [], None, 0
    step = int(stop.group('step') or 0) if stop else int(fail.group('step')) if fail else 0
    part = stop.group('part') if stop else next((s['part'] for s in journey.get('steps') or []
                                                  if int(s['step']) == step), '')
    for folder, _, plines in sessions:
        if step and folder.name == part:
            end = step_end(plines, step)
            upto = offset + (end if end is not None else len(plines) - 1)
        seg += [(offset + no, line) for no, line in enumerate(plines)]
        offset += len(plines)
    if passed:
        return lines, None, sessions, seg, None, None
    still_in = next((f for f, _, _ in sessions if f.name == part), sessions[-1][0])
    if stop:
        kind, text = 'failed', 'part %s stopped %s: %s' % (
            stop.group('part'), 'in step %s' % stop.group('step') if stop.group('step') else 'before step 1',
            stop.group('why'))
    elif fail:
        kind, text = 'harness', fail.string[len('FAIL '):]
    else:
        kind, text = 'no end', result
    failure = {'kind': kind, 'step': '%d/%d' % (step, total) if step and total else '', 'text': text,
               'origin': journey_origin(lib, e, step) if step else (e['header'].get('file') or e['path']),
               'call': '', 'line': result, 'stage': '', 'rung': None, 'rung_name': '',
               'still': fail_still(run, still_in)}
    return lines, failure, sessions, seg, upto, None


def lookbook_try(lib, e, run):
    """(the page's lines, failure or None, [its session folder], the segment to read, UPTO) of a look book run folder:
    the plan's OUT/scripts and OUT/run, or OUT/sN and OUT/runN of a book run in several sessions; the sessions whose
    composed book holds the entry's page, judged again with tools/lookbook.py judge (a later session's result wins)."""
    _, lb = _judges()
    page = e['header'].get('page') or ''
    pairs = [(run / 'scripts', run / 'run')] + [(run / ('s%d' % n), run / ('run%d' % n)) for n in range(1, 100)]
    sessions, metas = [], {}
    for scripts, folder in pairs:
        try:
            meta = json.loads((scripts / 'lookbook.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if page in (meta.get('pages') or {}).values() and folder.is_dir():
            sessions.append((str(scripts), str(folder)))
            metas[str(folder)] = meta
    if not sessions:
        raise MacroError('the run %s holds no session of the look book page %s of %s (scripts/lookbook.json and '
                         'run/, or sN/lookbook.json and runN/)' % (run.name, page, e['name']))
    try:
        book = lb.load_book(lib.root)
    except Exception as err:   # the book's own refusal (tools/lookbook.py BookError)
        raise MacroError('the look book %s cannot be read: %s' % (lb.BOOK, err))
    # judged in a build scratch folder (the repo's ignored build/.scratch, or the build's scratch root), never /tmp
    from build_scratch import scratch_dir
    with scratch_dir(prefix='macro-try-', near=lib.root / 'build', keep_on_failure=False) as scratch:
        tmp = str(scratch)
        lb.judge(book, sessions, tmp, root=lib.root)
        report = json.loads((Path(tmp) / 'LOOKBOOK-REPORT.json').read_text(encoding='utf-8'))
    r = next((x for x in report['pages'] if x['page'] == page), None)
    if r is None:
        raise MacroError('the run %s holds no result of the look book page %s' % (run.name, page))
    folder = Path(r['session'])
    console, plines = run_console(folder)
    if console is None:
        raise MacroError('the run %s has no console log in %s (logs/console.log): a try is read from the run\'s own '
                         'lines' % (run.name, folder.name))
    sessions = [(folder, console, plines)]
    lines = ['%s %s: %s' % (r['state'], page, r['title'])] + list(r['checks']) + \
        ['%s %s' % (s['state'], s['line']) for s in r['stills']] + (['STOP ' + r['stop']] if r['stop'] else [])
    seg = list(enumerate(plines))
    steps = {v: int(k) for k, v in (metas.get(str(folder), {}).get('pages') or {}).items()}
    step, total = steps.get(page, 0), len(steps)
    end = step_end(plines, step) if step else None
    if step and end is not None:
        first = next(no for no, x in enumerate(plines) if JOURNEY_MARK.match(x) and
                     int(JOURNEY_MARK.match(x).group('step')) == step)
        seg = seg[first:end + 1]
    own = {s['shot'] for s in r['stills'] if s.get('shot')}
    if r['state'] == 'PASS':
        return lines, None, sessions, seg, None, own
    bad_check = next((c for c in r['checks'] if c.startswith('FAIL ')), None)
    bad_still = next((s for s in r['stills'] if s['state'] in ('FAIL', 'MISSING')), None)
    if r['stop']:
        kind, text = 'failed', 'page %s: %s' % (page, r['stop'])
    elif r['state'] == 'NOT RUN':
        kind, text = 'no end', 'page %s was not reached in its session' % page
    elif r['state'] == 'KNOWN':
        kind, text = 'harness', 'page %s is a known gap (%s): its checks still fail' % (page, r['known'])
    elif bad_check:
        kind, text = 'harness', bad_check[len('FAIL '):]
    elif bad_still:
        kind, text = 'harness', bad_still['line']
    else:
        kind, text = 'harness', '%s %s' % (r['state'], page)
    shot = folder / 'shots' / bad_still['shot'] if bad_still and bad_still.get('shot') else None
    failure = {'kind': kind, 'step': '%d/%d' % (step, total) if step and total else '', 'text': text,
               'origin': e['header'].get('file') or e['path'], 'call': '', 'line': lines[0], 'stage': '',
               'rung': None, 'rung_name': '',
               'still': shot.relative_to(run).as_posix() if shot is not None and shot.is_file() else
               fail_still(run, folder)}
    return lines, failure, sessions, seg, end if step else None, own


def parts_try(lib, e, run, version, commit, date, runner):
    """The try of a journey or look book entry E from its run folder RUN, as a sealed ledger row: the verdict is the
    journey's or the page's, judged again from the folder's own sessions; the build, version and date from their
    SESSION-REPORT.json files; the stills and clips from their shots, by their names in the folder; the console the
    SHA-256 of the sessions' console logs one after the other, in order (one session: its own log's)."""
    pr, ql = _readers()
    name, h = e['name'], e['header']
    lines, failure, sessions, seg, upto, own = (journey_try if runner == 'journey' else lookbook_try)(lib, e, run)
    build, stamp = sessions_build(sessions, run, version, commit, date)
    digest = hashlib.sha256()
    for _, console, _ in sessions:
        digest.update(console.read_bytes())
    path, listed, journal = conversation(ql, seg)
    files = []
    for folder, _, _ in sessions:
        shots = folder / 'shots'
        files += sorted(p for p in shots.rglob('*') if p.is_file()) if shots.is_dir() else []
    stills = [p for p in files if p.suffix.lower() in RUN_STILLS]
    if own is not None:   # a look book page: its own stills (a clip of its session shows every page of it)
        stills = [p for p in stills if p.name in own] or stills
    out = {'entry': name, 'quest': quest_of(lib, h['feature']), 'feature': h['feature'], 'run': run.name,
           'build': build, 'version': version, 'commit': commit,
           'date': stamp.group('date') if stamp else (date or datetime.datetime.now(datetime.timezone.utc)
                                                       .strftime('%Y-%m-%d')),
           'time': stamp.group('time') if stamp else '',
           'result': 'FAILED' if failure else 'PASS', 'ladder': '',
           'failure': failure, 'path': path, 'listed': listed, 'journal': journal,
           'happened': [{'kind': k, 'line': t} for _, k, t, _ in ql.happenings(seg)],
           'place': pr.last_place(dict(seg), upto),
           'stills': [p.relative_to(run).as_posix() for p in stills],
           'clips': [p.relative_to(run).as_posix() for p in files if p.suffix.lower() in RUN_CLIPS],
           'console': digest.hexdigest()}
    walked = _waypoints().run_walks([x for _, x in seg], run, lib.root)   # DBG-READMAP-ROUTE-77
    if walked:
        out['waypoints'] = walked
    t = took_value([run_report(folder) for folder, _, _ in sessions])
    if t is not None:
        out['took'] = t
    out['seal'] = seal_of(out)
    bad = row_problems(out, tries_schema(lib)['$defs'], 'the try')
    if bad:
        raise MacroError('the try does not fit %s, nothing written: %s' % (TRIES_SCHEMA, '; '.join(bad)))
    return out


def append_try(path, row):
    """ROW written into the ledger file PATH above its end line (a new file whole), under a lock on the file so two
    tries at once both land."""
    if not path.is_file():
        path.write_text(ledger_text([row]), encoding='utf-8', newline='\n')
        return
    with open(path, 'r+', encoding='utf-8', newline='\n') as fh:
        try:
            import fcntl
            fcntl.flock(fh, fcntl.LOCK_EX)
        except (ImportError, OSError):
            pass
        text = fh.read()
        end = '  %s\n' % json.dumps(TRIES_END)
        at = text.rfind(end)
        if at < 0:
            raise MacroError('%s has no end line: it is not in the form the tool writes' % TRIES)
        fh.seek(0)
        fh.write(text[:at] + ledger_line(row) + '\n' + text[at:])
        fh.truncate()


def record_try(lib, name, run, version, commit, date=None):
    """The try of NAME read from the run folder RUN and appended to the ledger; after a PASS the entry's last-pass row
    moved to its last PASS try; in the real library the index and the quest pages written again. Returns the lines it
    reports; MacroError refuses (nothing written)."""
    row = read_try(lib, name, run, version, commit, date)
    rows, bad = ledger(lib)
    if bad:
        raise MacroError('%s is refused, nothing written:\n  %s' % (TRIES, '\n  '.join(bad)))
    for i, r in enumerate(rows):
        if r['entry'].lower() == row['entry'].lower() and r['console'] == row['console']:
            raise MacroError('this run of %s is try %d of %s already (the same console log)' % (
                row['entry'], i + 1, TRIES))
    append_try(lib.base / 'tries.json', row)
    rows.append(row)
    out = ['TRY %d: %s %s in %s (%s, run %s)%s' % (len(rows), row['entry'], row['result'], row['version'],
                                                    row['date'], row['run'],
                                                    ': ' + where_text(row) if row['failure'] else '')]
    out += ['  path: %s' % ', '.join('%s%s' % (s['step'], '' if s['result'] == 'OK' else ' ' + s['result'])
                                     for s in row['path']) if row['path'] else '  path: no conversation']
    out += ['  listed: %s' % ', '.join('%s at topic "%s"' % (x['choice'], x['topic']) for x in row['listed'])
            if row['listed'] else '  listed: no Choice row']
    out.append('  place: %s' % (row['place'] or 'no place line in the run'))
    out += ['  happened: %s' % h['line'] for h in row['happened']]
    if row['result'] == 'PASS':
        want = last_pass_value(last_of(rows, passed=True)[row['entry'].lower()][0])
        if lib.get(row['entry'])['header'].get('last-pass') != want:
            record(lib, row['entry'], want['version'], want['commit'], want['run'], want['date'])
            out.append('  last-pass: %s' % last_pass_line(want))
        else:
            out.append('  last-pass: %s (its last PASS try, as it stood)' % last_pass_line(want))
    if lib.base == lib.root / LIBRARY:
        out += write_pages(Library(lib.root))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# THE PROOF LEVELS (PROOF-LEVELS-AUTO-TRIES-75; tests/macros/README.md "Proof levels", the schema
# config/schemas/amiwind-proof-levels-1.json)
#
# Every claim that something was seen in play carries a level, computed from typed records and never typed by hand:
#   0 not seen in play: no record
#   1 seen in play by an automated run: a PASS try of the tries ledger (its entry, run, version, build and commit, the
#     stills and clips the run named); a last-pass row written before the ledger began counts too (it has no try, so
#     no review can rest on it)
#   2 confirmed by a reviewer: a review record on that PASS try (a role, never a name; when; what was seen, in one
#     plain line; the stills, clips and log lines read)
#   3 approved by the maintainer: an approval record of that review (the date, the version, one plain line)
# The review and approval records are kept in tests/macros/reviews.json beside the ledger, in the ledger's form (its
# head, one sealed record a line in the order written, its end line): the ledger has its one writer (try, for every
# finished run) and the records theirs (review, approve), so neither writes the other's file. A record whose seal,
# try or review does not hold is refused by the check and raises no level. An entry's level is the highest its PASS
# tries reach (the newest of equals), with the version and run of that try, and a FAILED try after it is shown with
# it; a claim's level is the level of the entry that shows it.

REVIEWS = LIBRARY + '/reviews.json'
PROOF_SCHEMA = 'config/schemas/amiwind-proof-levels-1.json'
PROOF_FORMAT = 'amiwind-proof-levels'
PROOF_LEVELS = ('not seen in play', 'seen in play by an automated run', 'confirmed by a reviewer',
                'approved by the maintainer')
REVIEW_ROLES = ('worker', 'coordinator', 'developer', 'tester')
APPROVER = 'maintainer'
RUN_LOGS = ('logs/console.log', 'logs/steps.log', 'script.txt', 'SESSION-REPORT.json')
LOG_LINES = re.compile(r'^(?P<file>[^:]+)(?::(?P<a>[1-9][0-9]*)(?:-(?P<b>[1-9][0-9]*))?)?$')
QUOTE_MARKS = '"“”„«»'
REVIEWS_END = ('the end of the list: tools/macro_library.py review and approve write each record above this line, one '
               'a line; a record is never typed, edited or removed')
REVIEWS_ABOUT = ('The review and approval records of the tries of the macro library (tests/macros/tries.json), as '
                 'tools/macro_library.py review and approve wrote them, each sealed with the SHA-256 of its fields '
                 '(config/schemas/amiwind-proof-levels-1.json). The proof level of every entry and claim is computed '
                 'from them and the ledger: 1 a PASS try, 2 a review of it, 3 the maintainer\'s approval of that '
                 'review.')
CLAIMS_PAGE = PAGES + '/claims.md'


def proof_schema(lib):
    return json.loads((lib.root / PROOF_SCHEMA).read_text(encoding='utf-8'))


def played_pass(row):
    """Whether the try ROW is a played pass: PASS, and played by its own ladder line as the ladder judges today
    (run_kind): not INTERVENED, no road leg teleported, no debug intervention named (every rung has its evidence, some
    only through a declared intervention: the quest chart counts it written, not passed). QUEST-CHART-TELEPORT-RUNS-
    SHOWN-PASSED-75: the word INTERVENED alone let the PASS rows of the days before every teleport was refused count as
    played (v0.0.75-dev2's rung 24, "the road 1 legs, 0 without a teleport")."""
    return row['result'] == 'PASS' and run_kind(row)[0] == 'played'


def reviews_text(recs, about=REVIEWS_ABOUT):
    """The records file as the tools write it: its head, one record a line in the order written, its end line."""
    return '\n'.join(['{', ' "format": %s,' % json.dumps(PROOF_FORMAT), ' "schema": 1,',
                      ' "about": %s,' % json.dumps(about, ensure_ascii=False), ' "records": ['] +
                     [ledger_line(r) for r in recs] + ['  %s' % json.dumps(REVIEWS_END), ' ]', '}']) + '\n'


def read_item_ok(row, item):
    """Whether ITEM (one file a review read) is the try ROW's own: one of its stills or clips by its name in the run
    folder, or one of the run's logs (RUN_LOGS), a log with :LINE or :FIRST-LAST for the lines read."""
    if item in row['stills'] or item in row['clips']:
        return True
    m = LOG_LINES.match(item)
    if not m or m.group('file') not in RUN_LOGS:
        return False
    return not m.group('b') or int(m.group('b')) >= int(m.group('a'))


def review_problems(row, rec, at):
    """The refusals of the review REC (AT names it) against the try ROW it names (None: no PASS try of the ledger)."""
    if row is None:
        return ['%s: it names no PASS try of %s (try %s): a review confirms a recorded PASS try' % (
            at, TRIES, rec['try'][:12])]
    if (row['entry'], row['run']) != (rec['entry'], rec['run']):
        return ['%s: its entry and run (%s, %s) are not those of the try it names (%s, %s)' % (
            at, rec['entry'], rec['run'], row['entry'], row['run'])]
    bad = [x for x in rec['read'] if not read_item_ok(row, x)]
    if bad:
        return ['%s: read %s: no still or clip of the run %s and none of its logs (%s, a log with :LINE or '
                ':FIRST-LAST)' % (at, ', '.join(bad), row['run'], ', '.join(RUN_LOGS))]
    media = row['stills'] + row['clips']
    if media and not any(x in media for x in rec['read']):
        return ['%s: read names none of the %d stills and clips of the run %s: a reviewer looks at the pictures' % (
            at, len(media), row['run'])]
    return []


def proof_records(lib, rows=None):
    """(the reviews that hold, the approvals that hold, each in the file's order; the refusals of the records file).
    A review holds when it fits the schema, its seal is the SHA-256 of its fields, and it names a PASS try of the
    ledger (by the try's seal) with that try's entry and run, a role, what was seen, and the stills, clips and logs of
    that run it read (a still or clip among them when the run has one). An approval holds when it fits and its seal
    holds, and it names a review that holds above it, of the same try, dated on or before it; one approval a review.
    A record that does not hold is refused and counts for nothing. A library without the file has no records; the real
    library must have it. ROWS: the ledger's tries that pass its check (ledger)."""
    if rows is None:
        rows, _ = ledger(lib)
    p = lib.base / 'reviews.json'
    if not p.is_file():
        return [], [], (['%s is missing: the proof records (tools/macro_library.py review and approve write them; an '
                         'empty one holds its head and its end line)' % REVIEWS] if lib.coverage else [])
    try:
        text = p.read_text(encoding='utf-8')
        doc = json.loads(text)
    except (OSError, ValueError) as err:
        return [], [], ['%s does not read as JSON: %s' % (REVIEWS, err)]
    if not isinstance(doc, dict) or sorted(doc) != ['about', 'format', 'records', 'schema'] or \
            doc['format'] != PROOF_FORMAT or doc['schema'] != 1 or not isinstance(doc['records'], list) or \
            not isinstance(doc['about'], str):
        return [], [], ['%s: an object of format "%s", schema 1, about and records (%s)' % (REVIEWS, PROOF_FORMAT,
                                                                                         PROOF_SCHEMA)]
    items = doc['records']
    if not items or items[-1] != REVIEWS_END or items.count(REVIEWS_END) != 1:
        return [], [], ['%s: its list ends with its end line, once: %s' % (REVIEWS, json.dumps(REVIEWS_END))]
    try:
        defs = proof_schema(lib)['$defs']
    except (OSError, ValueError, KeyError) as err:
        return [], [], ['%s cannot be read: no record can be checked (%s)' % (PROOF_SCHEMA, err)]
    tries = {r['seal']: r for r in rows if played_pass(r)}
    reviews, approvals, errs, seals, approved = [], [], [], {}, {}
    for i, rec in enumerate(items[:-1]):
        at = '%s record %d' % (REVIEWS, i + 1)
        kind = rec.get('kind') if isinstance(rec, dict) else None
        if kind not in ('review', 'approval'):
            errs.append('%s: a record is a review or an approval (its kind)' % at)
            continue
        bad = validate(rec, defs[kind], defs, at)
        if not bad and rec['seal'] != seal_of(rec):
            bad = ['%s: its seal is not the SHA-256 of its fields: a record is written by tools/macro_library.py %s, '
                   'never typed or edited' % (at, 'review' if kind == 'review' else 'approve')]
        if not bad and rec['seal'] in seals:
            bad = ['%s: the same record as record %d' % (at, seals[rec['seal']])]
        if not bad and kind == 'review':
            bad = review_problems(tries.get(rec['try']), rec, at)
        if not bad and kind == 'approval':
            rv = next((r for r in reviews if r['seal'] == rec['review']), None)
            if rv is None:
                bad = ['%s: it names no review above it that holds (review %s): the maintainer approves what a '
                       'reviewer confirmed' % (at, rec['review'][:12])]
            elif (rv['entry'], rv['run'], rv['try']) != (rec['entry'], rec['run'], rec['try']):
                bad = ['%s: its entry, run and try are not those of the review it approves' % at]
            elif rec['date'] < rv['date']:
                bad = ['%s: dated %s, before the review it approves (%s)' % (at, rec['date'], rv['date'])]
            elif rec['review'] in approved:
                bad = ['%s: that review is approved already (record %d)' % (at, approved[rec['review']])]
        errs += bad
        if bad:
            continue
        seals[rec['seal']] = i + 1
        if kind == 'review':
            reviews.append(rec)
        else:
            approved[rec['review']] = i + 1
            approvals.append(rec)
    if all(isinstance(r, dict) for r in items[:-1]) and text != reviews_text(items[:-1], doc['about']):
        errs.append('%s is not in the form tools/macro_library.py review and approve write it: its head, one record a '
                    'line in the order written, its end line' % REVIEWS)
    return reviews, approvals, errs


def no_level(entry):
    """Level 0 of ENTRY (a name, or None for a claim with no entry): no record shows it in play."""
    return {'level': 0, 'name': PROOF_LEVELS[0], 'entry': entry, 'source': '', 'version': '', 'run': '', 'date': '',
            'commit': '', 'build': '', 'try': '', 'review': None, 'approval': None, 'failed_since': None}


def proof_levels(lib, rows=None, recs=None):
    """{entry, lower case: its level (proof_level's dict)} of every entry with a PASS try in ROWS (the ledger's tries)
    or a last-pass row written before the ledger began; RECS: (reviews, approvals) that hold (proof_records). An entry
    missing from it is at level 0."""
    if rows is None:
        rows, _ = ledger(lib)
    if recs is None:
        recs = proof_records(lib, rows)[:2]
    reviews, approvals = recs
    of_try = {}
    for rv in reviews:
        of_try.setdefault(rv['try'], ([], []))[0].append(rv)
    for ap in approvals:
        of_try.setdefault(ap['try'], ([], []))[1].append(ap)
    best = {}
    for at, r in enumerate(rows):
        if not played_pass(r):
            continue
        rvs, aps = of_try.get(r['seal'], ([], []))
        key = (3 if aps else 2 if rvs else 1, try_order(r, at))
        k = r['entry'].lower()
        if k not in best or key > best[k][0]:
            best[k] = (key, r, rvs, aps)
    last, out = last_of(rows), {}

    def failed_since(k, after):
        lt = last.get(k)
        if lt and lt[0]['result'] != 'PASS' and (after is None or try_order(*lt) > after):
            return {'version': lt[0]['version'], 'date': lt[0]['date'], 'run': lt[0]['run']}
        return None
    for k, (key, r, rvs, aps) in best.items():
        lv = dict(no_level(r['entry']), level=key[0], name=PROOF_LEVELS[key[0]], source='tries', version=r['version'],
                  run=r['run'], date=r['date'], commit=r['commit'], build=r['build'], **{'try': r['seal']})
        if aps:
            ap = aps[-1]
            rv = next(x for x in rvs if x['seal'] == ap['review'])
            lv['approval'] = {'date': ap['date'], 'version': ap['version'], 'what': ap['what']}
        else:
            rv = rvs[-1] if rvs else None
        if rv:
            lv['review'] = {'by': rv['by'], 'date': rv['date'], 'time': rv['time'], 'saw': rv['saw'],
                            'read': list(rv['read'])}
        lv['failed_since'] = failed_since(k, key[1])
        out[k] = lv
    # an entry with no PASS try at all: a last-pass row from before the ledger stands (last_pass_problems)
    tried = {r['entry'].lower() for r in rows if r['result'] == 'PASS'}
    for e in lib.entries.values():
        k = e['name'].lower()
        lp = e['header'].get('last-pass') if e['header'] else None
        if k in out or k in tried or e['errors'] or not isinstance(lp, dict) or str(lp.get('date')) > TRIES_SINCE:
            continue
        out[k] = dict(no_level(e['name']), level=1, name=PROOF_LEVELS[1], source='last-pass', version=lp['version'],
                      run=lp['run'], date=lp['date'], commit=lp['commit'], failed_since=failed_since(k, None))
    return out


def proof_level(lib, what, rows=None, recs=None, levels=None):
    """The proof level of WHAT, the reader other renderers call: an entry's name, or a claim of the claims list
    ('claim:ID', or the claim's own dict). A dict: level (0 to 3) and its name (PROOF_LEVELS), entry, source ('tries',
    'last-pass' or ''), the version, run, date, commit and build of the try that reached it, the try's seal, the review
    and the approval it rests on (or None), failed_since (a FAILED try after it: its version, date and run, or None);
    a claim's also claim (its id) and why (a claim with no entry). Computed from the ledger and the records, never
    typed; MacroError for a name that is no entry or claim."""
    if levels is None:
        levels = proof_levels(lib, rows, recs)
    claim = what if isinstance(what, dict) else None
    if claim is None and str(what).startswith('claim:'):
        cid = str(what)[len('claim:'):]
        claims = lib.claims() or {}
        claim = next((c for c in claims.get('claims') or [] if isinstance(c, dict) and c.get('id') == cid), None)
        if claim is None:
            raise MacroError('%s is no claim of %s' % (cid, CLAIMS))
    if claim is not None:
        macro = claim.get('macro')
        if not isinstance(macro, str):
            return dict(no_level(None), claim=claim.get('id'), why=claim.get('why') or 'no entry yet')
        e = lib.get(macro)
        lv = levels.get(macro.lower()) or no_level(e['name'] if e else macro)
        return dict(lv, claim=claim.get('id'), why=None)
    e = lib.get(what)
    if not e:
        raise MacroError('%s is no entry of the library' % what)
    return dict(levels.get(e['name'].lower()) or no_level(e['name']))


def proof_text(lv):
    """The level as the pages write it: 'N, its name' and, from level 1 on, the try that reached it (version, date,
    run), the reviewer's role and date, the maintainer's approval, and a FAILED try after it."""
    out = '%d, %s' % (lv['level'], lv['name'])
    if lv['level'] == 0:
        return out
    if lv.get('approval'):
        out += ' (%s, %s)' % (lv['approval']['version'], lv['approval']['date'])
    elif lv.get('review'):
        out += ' (a %s, %s)' % (lv['review']['by'], lv['review']['date'])
    out += ': %s (%s, run %s%s)' % (lv['version'], lv['date'], lv['run'],
                                    '; recorded before the tries ledger' if lv['source'] == 'last-pass' else '')
    f = lv.get('failed_since')
    if f:
        out += '; FAILED since in %s (%s, run %s)' % (f['version'], f['date'], f['run'])
    return out


def level_counts(levels):
    """{level: how many} of the level dicts LEVELS, every level named."""
    return {n: sum(1 for lv in levels if lv['level'] == n) for n in range(len(PROOF_LEVELS))}


def level_counts_text(counts):
    """'A approved by the maintainer, R confirmed by a reviewer, S seen in play by an automated run, N not seen in
    play' (the highest first)."""
    return ', '.join('%d %s' % (counts[n], PROOF_LEVELS[n]) for n in range(len(PROOF_LEVELS) - 1, -1, -1))


def find_try(lib, rows, name, run, seal=None):
    """The PASS try of entry NAME whose run folder is RUN (a folder's path or its name), among the ledger's ROWS; SEAL,
    the start of the try's seal, picks one when RUN is the name of more than one. MacroError refuses: no entry, no
    PASS try of that run (a FAILED one said so), more than one and no SEAL."""
    e = lib.get(name)
    if not e or not e['header'] or e['errors']:
        raise MacroError('%s is no entry of the library that passes its check' % name)
    run = Path(str(run)).name
    mine = [r for r in rows if r['entry'].lower() == e['name'].lower() and r['run'] == run]
    if seal:
        mine = [r for r in mine if r['seal'].startswith(seal)]
    passed = [r for r in mine if played_pass(r)]
    if not passed:
        why = ''
        if any(r['result'] == 'PASS' for r in mine):
            why = ' (a pass only through a declared intervention: not a played pass)'
        elif mine:
            why = ' (it is a FAILED try)'
        raise MacroError('the run %s is no recorded PASS try of %s in %s%s: only a PASS try is reviewed or approved '
                         '(tools/macro_library.py try records a run)' % (run, e['name'], TRIES, why))
    if len(passed) > 1:
        raise MacroError('the run %s is %d PASS tries of %s: --try names one by the start of its seal (%s)' % (
            run, len(passed), e['name'], ', '.join('%s %s %s' % (r['seal'][:12], r['version'], r['date'])
                                                   for r in passed)))
    return passed[0]


def append_record(path, rec):
    """REC written into the records file PATH above its end line (a new file whole), under a lock on the file."""
    if not path.is_file():
        path.write_text(reviews_text([rec]), encoding='utf-8', newline='\n')
        return
    with open(path, 'r+', encoding='utf-8', newline='\n') as fh:
        try:
            import fcntl
            fcntl.flock(fh, fcntl.LOCK_EX)
        except (ImportError, OSError):
            pass
        text = fh.read()
        end = '  %s\n' % json.dumps(REVIEWS_END)
        at = text.rfind(end)
        if at < 0:
            raise MacroError('%s has no end line: it is not in the form the tools write' % REVIEWS)
        fh.seek(0)
        fh.write(text[:at] + ledger_line(rec) + '\n' + text[at:])
        fh.truncate()


def plain_line(text, what, quotes=False):
    """TEXT as one plain line (spaces folded), or MacroError: empty, fewer than three words, a line break, a quote
    mark when QUOTES refuses them."""
    line = ' '.join(str(text or '').split())
    if '\n' in str(text or '') or '\r' in str(text or ''):
        raise MacroError('%s is one line' % what)
    if len(line.split()) < 3:
        raise MacroError('%s is one plain line of at least three words, not %r' % (what, line))
    if quotes and any(q in line for q in QUOTE_MARKS):
        raise MacroError('%s is a plain line in its own words, never a quote (no quote marks)' % what)
    return line


def _written(lib, rec, kind):
    """REC checked as the check would read it (schema, seal, its try or review), appended, the pages written again in
    the real library; returns its level line. MacroError: nothing written."""
    rec['seal'] = seal_of(rec)
    rows, bad = ledger(lib)
    if bad:
        raise MacroError('%s is refused, nothing written:\n  %s' % (TRIES, '\n  '.join(bad)))
    reviews, approvals, bad = proof_records(lib, rows)
    if bad:
        raise MacroError('%s is refused, nothing written:\n  %s' % (REVIEWS, '\n  '.join(bad)))
    defs = proof_schema(lib)['$defs']
    bad = validate(rec, defs[kind], defs, 'the %s' % kind)
    if not bad and kind == 'review':
        bad = review_problems({r['seal']: r for r in rows if played_pass(r)}.get(rec['try']), rec, 'the review')
    if bad:
        raise MacroError('the %s does not fit %s, nothing written: %s' % (kind, PROOF_SCHEMA, '; '.join(bad)))
    append_record(lib.base / 'reviews.json', rec)
    fresh = Library(lib.root, library=None if lib.base == lib.root / LIBRARY else lib.base)
    lv = proof_level(fresh, rec['entry'], rows)
    out = ['  level: %s' % proof_text(lv)]
    if lib.base == lib.root / LIBRARY:
        out += write_pages(fresh)
    return out


def record_review(lib, name, run, by, saw, read, seal=None, now=None):
    """A reviewer's confirmation of the PASS try of NAME in the run folder RUN, written to the records file: the role
    BY, what was SAW (one plain line), the files READ (the run's stills, clips and logs, a log with its lines), the
    date and time it is written (NOW, UTC; never typed). Returns the lines it reports; MacroError refuses (nothing
    written): a run that is no recorded PASS try of NAME, a role outside REVIEW_ROLES, an empty or broken SAW, no READ,
    a file that is not the run's, no still or clip read of a run that has one."""
    if by not in REVIEW_ROLES:
        raise MacroError('--by is a role, never a name: %s (not %r)' % (', '.join(REVIEW_ROLES), by))
    saw = plain_line(saw, '--saw')
    read = [str(x).strip() for x in read or () if str(x).strip()]
    if not read:
        raise MacroError('--read names the stills, clips and log lines the review read (by their names in the run)')
    rows, bad = ledger(lib)
    if bad:
        raise MacroError('%s is refused, nothing written:\n  %s' % (TRIES, '\n  '.join(bad)))
    row = find_try(lib, rows, name, run, seal)
    now = now or datetime.datetime.now(datetime.timezone.utc)
    rec = {'kind': 'review', 'entry': row['entry'], 'run': row['run'], 'try': row['seal'], 'by': by,
           'date': now.strftime('%Y-%m-%d'), 'time': now.strftime('%H:%M'), 'saw': saw, 'read': read}
    bad = review_problems(row, rec, 'the review')
    if bad:
        raise MacroError('; '.join(bad) + ' (nothing written)')
    out = _written(lib, rec, 'review')
    return ['REVIEW: %s run %s (%s, %s) confirmed by a %s: %s' % (row['entry'], row['run'], row['version'], row['date'],
                                                                  by, saw)] + out


def record_approval(lib, name, run, date, version, what, seal=None):
    """The maintainer's approval of the review of the PASS try of NAME in RUN, written to the records file: DATE
    (YYYY-MM-DD), VERSION and WHAT (one plain line in its own words, never a quote). It rests on the try's last review
    that holds. Returns the lines it reports; MacroError refuses (nothing written): no review of that try, a review
    approved already, a date before the review's, a date or version not of its form, an empty WHAT or one with quote
    marks."""
    what = plain_line(what, '--what', quotes=True)
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', str(date or '')):
        raise MacroError('--date is the day of the approval, YYYY-MM-DD (not %r)' % date)
    try:
        datetime.date.fromisoformat(date)
    except ValueError:
        raise MacroError('--date %s is no day of the calendar' % date)
    if not VERSION_NAME.match(str(version or '')):
        raise MacroError('--version is the version the approval was given in, such as v0.0.75 or v0.0.75-dev2 '
                         '(not %r)' % version)
    rows, bad = ledger(lib)
    if bad:
        raise MacroError('%s is refused, nothing written:\n  %s' % (TRIES, '\n  '.join(bad)))
    row = find_try(lib, rows, name, run, seal)
    reviews, approvals, _ = proof_records(lib, rows)
    mine = [r for r in reviews if r['try'] == row['seal']]
    if not mine:
        raise MacroError('the run %s of %s has no review record: the maintainer approves what a reviewer confirmed '
                         '(tools/macro_library.py review %s %s ... first)' % (row['run'], row['entry'], row['entry'],
                                                                             row['run']))
    rv = mine[-1]
    if any(a['review'] == rv['seal'] for a in approvals):
        raise MacroError('the review of the run %s of %s (%s, a %s) is approved already' % (row['run'], row['entry'],
                                                                                          rv['date'], rv['by']))
    if date < rv['date']:
        raise MacroError('--date %s is before the review it approves (%s)' % (date, rv['date']))
    rec = {'kind': 'approval', 'entry': row['entry'], 'run': row['run'], 'try': row['seal'], 'review': rv['seal'],
           'by': APPROVER, 'date': date, 'version': version, 'what': what}
    out = _written(lib, rec, 'approval')
    return ['APPROVAL: %s run %s (%s, %s), its review by a %s (%s), approved by the maintainer in %s (%s): %s' % (
        row['entry'], row['run'], row['version'], row['date'], rv['by'], rv['date'], version, date, what)] + out


# ---- the outcome tree ----

def points_of(rows):
    """{(speaker, topic, the Choice rows taken in it before): point} of every conversation point the tries reached:
    a speaker's topics at (speaker, '', ()), the Choice rows of an answer at (speaker, topic, before). A point's
    branches {step: label, taken [(try, the step's result)], listed [try]} in the tries' order."""
    points = {}

    def point(key, ref, i):
        pt = points.setdefault(key, {'ref': '', 'branches': {}, 'rows': set()})
        pt['ref'] = ref or pt['ref']
        pt['rows'].add(i)
        return pt
    for i in sorted(range(len(rows)), key=lambda i: try_order(rows[i], i)):
        r = rows[i]
        for s in r['path']:
            if s['step'].startswith(('topic:', 'link:')):
                key = (s['speaker'], '', ())
            elif s['step'].startswith('choice:'):
                key = (s['speaker'], s['topic'], tuple(s['after']))
            else:
                continue
            b = point(key, s['ref'], i)['branches'].setdefault(s['step'], {'label': '', 'taken': [], 'listed': []})
            b['label'] = s['label'] or b['label']
            b['taken'].append((i, s['result']))
        for x in r['listed']:
            b = point((x['speaker'], x['topic'], tuple(x['after'])), x['ref'], i)['branches'].setdefault(
                x['choice'], {'label': '', 'taken': [], 'listed': []})
            b['label'] = b['label'] or x['label']
            if i not in b['listed']:
                b['listed'].append(i)
    return points


def try_name(r):
    return '%s (%s, %s, run %s)' % (r['version'], r['date'], r['entry'], r['run'])


def where_text(r, code=False):
    """Where a FAILED try stopped and why: the quest ladder's evidence step and stage, the kind and the step with its origin,
    the autodialogue call before it, its console line."""
    f = r.get('failure')
    if not f:
        return ''
    q = (lambda x: '`%s`' % x.replace('`', "'")) if code else (lambda x: x)
    out = []
    if f['rung'] is not None:
        out.append('evidence step %d %s (stage %s)' % (f['rung'], f['rung_name'], f['stage']))
    elif f['stage']:
        out.append('stage %s' % f['stage'])
    out.append(f['kind'] + (' at step %s' % f['step'] if f['step'] else '') +
               (' (%s)' % f['origin'] if f['origin'] else '') + (': ' + q(f['text']) if f['text'] else ''))
    if f['call']:
        out.append('after ' + q(f['call']))
    if f['line'] and f['line'] != f['text']:
        out.append(q(f['line']))
    return '; '.join(out)


def branch_state(rows, b, code=False):
    """('passed' | 'failed' | 'untried', its words): the latest try that took the branch decides (the step OK and
    the try a PASS: passed); a branch no try took and a run listed: not tried."""
    if b['taken']:
        i, res = b['taken'][-1]
        r = rows[i]
        if res == 'OK' and r['result'] == 'PASS':
            return 'passed', 'TRIED AND PASSED in ' + try_name(r)
        why = '%s; %s' % (res, where_text(r, code)) if res != 'OK' else 'taken, then the try stopped: ' + \
            where_text(r, code)
        before = [rows[j] for j, x in b['taken'][:-1] if x == 'OK' and rows[j]['result'] == 'PASS']
        return 'failed', 'TRIED AND FAILED in %s: %s%s' % (try_name(r), why, '; passed before in %s' % try_name(
            before[-1]) if before else '')
    return 'untried', 'NOT TRIED (listed by %s)' % try_name(rows[b['listed'][-1]])


def choice_no(cid):
    m = re.match(r'^choice:(\d+)$', cid)
    return (int(m.group(1)) if m else 10 ** 6, cid)


def untried(lib, rows, key):
    """The branches of the quest row or entry KEY that a run listed and no try took: a dict each, with the guided
    steps that take it from the start of the conversation and the try that listed it."""
    k = str(key).lower()
    keep = {i for i, r in enumerate(rows) if r['quest'] == key or r['entry'].lower() == k}
    out = []
    for (speaker, topic, after), pt in points_of(rows).items():
        if not pt['rows'] & keep:
            continue
        for cid in sorted(pt['branches'], key=choice_no):
            b = pt['branches'][cid]
            if b['taken'] or not b['listed']:
                continue
            steps = (['topic:' + topic.replace(' ', '_')] if topic else []) + list(after) + [cid]
            r = rows[b['listed'][-1]]
            out.append({'quest': r['quest'], 'speaker': speaker, 'ref': pt['ref'], 'topic': topic,
                        'after': list(after), 'choice': cid, 'label': b['label'], 'steps': steps,
                        'command': 'dbg autodialogue %sguided %s' % ('id ref %s ' % pt['ref'] if pt['ref'] else '',
                                                                     ' '.join(steps)),
                        'listed_by': {'entry': r['entry'], 'run': r['run'], 'version': r['version'],
                                      'date': r['date']}})
    return out


# ---- a batch of runs (PROOF-LEVELS-AUTO-TRIES-75, TRIES-QUEUE-HOLDS-RUNS-NEVER-RUN-76) ----
#
# One batch tries every entry that has no try yet and runs alone, each by the runner its plan names: an .awdbg entry
# or a plain session as one harness session, a journey through its parts, a look book page through the book's session.
# An entry that starts from a save goes into the chain of the entry that keeps that save, after it (an entry already
# tried is put in for its saves); the chains are independent of each other and run side by side. A run of the chain
# after a rung that failed or did not run is not run, and no try is read for it: a try is read only from a run that ran.

BATCH_FORMAT = 'macro-batch 1'
BATCH_RUNNERS = {'dbgscript': 'session', 'smoke': 'session', 'journey': 'journey', 'lookbook': 'lookbook'}
BATCH_LANES = 4
CALL_LINE = re.compile(r'^(?:on +\S+ +)?call +(\S+)')


def callers_of(lib):
    """{entry, lower case: [the entries that call it (a call step or an on handler's call, in the entry or the file
    its file row points at), or a stack that runs it]}, each list in name order."""
    out = {}
    for e in lib.entries.values():
        if not e['header'] or e['errors']:
            continue
        names = {str(s['name']).lower() for s in e['steps'] if s.get('kind') in ('call', 'on', 'run') and s.get('name')}
        if e['header'].get('file'):
            names |= {m.group(1).lower() for m in (CALL_LINE.match(x.strip())
                                                   for x in (lib.target_text(e) or '').splitlines()) if m}
        for n in names - {e['name'].lower()}:
            out.setdefault(n, []).append(e['name'])
    return {k: sorted(v) for k, v in out.items()}


LEFT_KINDS = (('called', 'called in play by other entries: each runs inside the entries that call it'),
              ('macro', 'macros with arguments: each runs when an entry calls it'),
              ('stack', 'stacks: each runs as its entries, tried by their own names'),
              ('save', 'a start save that comes from no run of this batch'),
              ('runner', 'not startable by its runner as it stands'),
              ('check', 'not passing the library check'),
              ('unknown', 'no library entry of that name'))


def alone_problem(lib, e, callers):
    """(kind, why) when entry E is not run alone in a batch, else None. A stack is run as its entries; a macro with
    an args row, and an entry that starts in play and is called by others, run inside the entries that call them."""
    h = e['header']
    if not h or e['errors']:
        return 'check', 'it does not pass the library check'
    runner = lib.runner(e)
    if runner == 'stack':
        return 'stack', ('a stack: its entries are run one by one, each tried by its own name (a stack has no try of '
                         'its own); name it to run its entries')
    if h.get('args'):
        return 'macro', 'a macro with arguments (%s): it runs when an entry calls it, never alone' % ' '.join(h['args'])
    who = callers.get(e['name'].lower()) or []
    if h['start'].get('kind') == 'in-play' and who:
        return 'called', ('called by %d entr%s (%s%s): it runs inside them from where they stand, so it is not run '
                          'alone' % (len(who), 'y' if len(who) == 1 else 'ies', ', '.join(who[:3]),
                                     ', ...' if len(who) > 3 else ''))
    if runner == 'journey' and not h.get('file'):
        return 'runner', 'a journey without its file row'
    if runner == 'lookbook' and not h.get('page'):
        return 'runner', 'a look book entry without its page row'
    if h['start'].get('kind') == 'save' and runner != 'dbgscript':
        return 'runner', 'it starts from a save but runs as %s: only an .awdbg entry is run from a save yet' % runner
    return None


def took_of(rows):
    """{entry, lower case: the host seconds its tries took (the median of the tries that say it)}."""
    times = {}
    for r in rows:
        t = r.get('took')
        if isinstance(t, (int, float)) and not isinstance(t, bool) and t > 0:
            times.setdefault(r['entry'].lower(), []).append(float(t))
    out = {}
    for k, v in times.items():
        v = sorted(v)
        out[k] = v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2
    return out


def batch_item(lib, e, tried, took, for_saves=False):
    """One run of a batch: the entry, its runner (session, journey, lookbook), its start (a map, or the save it
    loads and the entry that keeps it), whether it keeps its saves, its journey file or look book page, its budget,
    its register ids, whether it has a try already, what it is in the batch for and its measured run time."""
    h, st = e['header'], e['header']['start']
    return {'name': e['name'], 'runner': BATCH_RUNNERS[lib.runner(e)], 'start': st.get('kind'),
            'map': st.get('map'), 'saves_in_from': st.get('from') if st.get('kind') == 'save' else None,
            'save': st.get('save') if st.get('kind') == 'save' else None, 'save_file': bool(st.get('file')),
            'saves_out': bool(h.get('saves')), 'file': h.get('file'), 'page': h.get('page'), 'budget': h['budget'],
            'why': [x for x in h['register'] if x != 'none'], 'tried': e['name'].lower() in tried,
            'for': 'its saves' if for_saves else 'its own try', 'measured': took.get(e['name'].lower())}


def batch(lib, names=None, untried_only=False, rows=None, lanes=BATCH_LANES):
    """The batch that tries NAMES (a stack: its entries), or with UNTRIED_ONLY every entry of the library with no try
    in the ledger: {format, entries, untried, chains, left, runs, estimate}. Each chain a list of runs in order (a
    run that starts from a save after the run that keeps it; its saves_in_from names it), the chains longest first;
    LEFT the entries not run alone, each with its kind (LEFT_KINDS) and why; the estimate from the ledger's recorded
    run times (took), the budget for an entry with none (its timeout: an upper bound, the session's start not
    counted), the chains given to LANES lanes longest first."""
    if rows is None:
        rows, bad = ledger(lib)
        if bad:
            raise MacroError('%s is refused:\n  %s' % (TRIES, '\n  '.join(bad)))
    tried, took = last_of(rows), took_of(rows)
    entries = sorted((e for e in lib.entries.values() if e['header'] and not e['errors']), key=lambda e: e['name'])
    callers = callers_of(lib)
    left, picked = [], []
    if names:
        for n in names:
            e = lib.get(n)
            if not e:
                left.append({'name': n, 'kind': 'unknown', 'why': 'no library entry of that name'})
            elif e['header'] and not e['errors'] and lib.runner(e) == 'stack':
                for s in e['steps']:
                    c = lib.get(s.get('name', ''))
                    if c and c not in picked:
                        picked.append(c)
            elif e not in picked:
                picked.append(e)
    elif untried_only:
        picked = [e for e in entries if e['name'].lower() not in tried]
    else:
        raise MacroError('batch NAME [NAME ...] | batch --untried')
    runs, for_saves = [], set()
    for e in picked:
        why = alone_problem(lib, e, {} if names else callers)
        if why:
            left.append({'name': e['name'], 'kind': why[0], 'why': why[1]})
        else:
            runs.append(e)
    # the entries the save starts come from, each before the runs that start from it
    parent, chosen = {}, {e['name'].lower(): e for e in runs}
    for e in list(runs):
        path, cur, why = [], e, None
        while cur['header']['start'].get('kind') == 'save':
            st = cur['header']['start']
            src = lib.get(st['from'])
            if src is None or (alone_problem(lib, src, {}) if src['name'].lower() not in chosen else None):
                why = 'its start save %s comes from %s, which is no entry that runs alone' % (st['save'], st['from'])
                break
            if src['name'].lower() in [p['name'].lower() for p in path] + [e['name'].lower()]:
                why = 'its start saves go round in a circle (%s)' % src['name']
                break
            parent[cur['name'].lower()] = src['name'].lower()
            path.append(src)
            cur = src
        if why:
            left.append({'name': e['name'], 'kind': 'save', 'why': why})
            chosen.pop(e['name'].lower(), None)
            continue
        for src in path:
            if src['name'].lower() not in chosen:
                chosen[src['name'].lower()] = src
                for_saves.add(src['name'].lower())
    # a run whose source left the batch leaves it too (its saves would come from nowhere)
    changed = True
    while changed:
        changed = False
        for k in list(chosen):
            p = parent.get(k)
            if p and p not in chosen:
                left.append({'name': chosen[k]['name'], 'kind': 'save',
                             'why': 'its start save comes from %s, which is not run in this batch' % lib.get(p)['name']})
                chosen.pop(k)
                changed = True
    # an entry put in for its saves runs by its name, so it gets a try of its own: it is no longer left
    left = [x for x in left if x['name'].lower() not in chosen]
    children = {}
    for k in chosen:
        if parent.get(k):
            children.setdefault(parent[k], []).append(k)
    chains = []
    for root in sorted(k for k in chosen if not parent.get(k)):
        chain, todo = [], [root]
        while todo:
            k = todo.pop(0)
            e = chosen[k]
            item = batch_item(lib, e, tried, took, k in for_saves)
            item['saves_out'] = item['saves_out'] or bool(children.get(k))
            chain.append(item)
            todo[0:0] = sorted(children.get(k, []))
        chains.append(chain)

    def weight(chain):
        return sum(x['measured'] if x['measured'] is not None else x['budget'] for x in chain)
    chains.sort(key=lambda c: (-weight(c), c[0]['name']))
    loads = [0.0] * max(1, int(lanes))
    for c in chains:   # the chains to the lanes, longest first, each to the lane that is free first
        loads[loads.index(min(loads))] += weight(c)
    items = [x for c in chains for x in c]
    measured = [x for x in items if x['measured'] is not None]
    estimate = {'lanes': len(loads), 'runs': len(items), 'measured': len(measured),
                'measured_s': round(sum(x['measured'] for x in measured), 1),
                'budget_only': len(items) - len(measured),
                'budget_s': sum(x['budget'] for x in items if x['measured'] is None),
                'wall_s': round(max(loads), 1) if items else 0.0}
    left.sort(key=lambda x: x['name'])
    return {'format': BATCH_FORMAT, 'entries': len(entries),
            'untried': sum(1 for e in entries if e['name'].lower() not in tried), 'chains': chains, 'left': left,
            'runs': len(items), 'estimate': estimate}


def estimate_text(est):
    """The batch's time in words: what the ledger measured and what is only a budget."""
    if not est['runs']:
        return 'no run in the batch'
    head = '%d run%s on %d lane%s' % (est['runs'], '' if est['runs'] == 1 else 's', est['lanes'],
                                       '' if est['lanes'] == 1 else 's')
    if not est['budget_only']:
        return '%s: about %s, from the run times the tries ledger recorded for every run (%s in all)' % (
            head, duration_text(est['wall_s']), duration_text(est['measured_s']))
    return ('%s: at most %s. %s; %d not measured (the ledger holds no run time for them), counted at their budget, '
            'the timeout of the run, %s in all, the session\'s start not counted: an upper bound, not a measured time'
            % (head, duration_text(est['wall_s']),
               'the run times the ledger recorded: %d run%s, %s' % (est['measured'], '' if est['measured'] == 1 else 's',
                                                                   duration_text(est['measured_s']))
               if est['measured'] else 'no run time in the ledger for any of them',
               est['budget_only'], duration_text(est['budget_s'])))


def duration_text(s):
    s = int(round(s))
    return '%d h %02d min' % (s // 3600, s % 3600 // 60) if s >= 3600 else '%d min %02d s' % (s // 60, s % 60)


def batch_text(b):
    out = ['BATCH %d run%s in %d chain%s; the library: %d entries, %d with no try in %s' % (
        b['runs'], '' if b['runs'] == 1 else 's', len(b['chains']), '' if len(b['chains']) == 1 else 's',
        b['entries'], b['untried'], TRIES)]
    for n, c in enumerate(b['chains'], 1):
        out.append('CHAIN %d (%d run%s)' % (n, len(c), '' if len(c) == 1 else 's'))
        for i, x in enumerate(c, 1):
            out.append('  %d. %s, %s%s%s, budget %d s%s' % (
                i, x['name'], x['runner'], ', from the save %s of %s' % (x['save'], x['saves_in_from'])
                if x['saves_in_from'] else ', start %s' % (x['map'] or x['start']),
                ', keeps its saves' if x['saves_out'] else '', x['budget'],
                '' if x['for'] == 'its own try' else ' (put in for %s%s)' % (x['for'], ', tried before' if x['tried']
                                                                             else '')))
    for kind, text in LEFT_KINDS:
        group = [x for x in b['left'] if x['kind'] == kind]
        if group:
            out.append('LEFT %d, %s' % (len(group), text))
            out += ['  %s: %s' % (x['name'], x['why']) for x in group]
    out.append('TIME %s' % estimate_text(b['estimate']))
    return out


# ---- the quest pages (docs/macros/) ----

def _generated_line(root, source, version):
    sys.path.insert(0, str(root / 'tools'))
    try:
        from doc_toc import generated_line
    finally:
        sys.path.pop(0)
    return generated_line(source, version)


def quests_shown(lib, rows):
    """The quest rows with a page: every quest row with an entry of the library or a try, in the table's order."""
    keys = {quest_of(lib, e['header']['feature']) for e in lib.entries.values() if e['header'] and not e['errors']}
    keys |= {r['quest'] for r in rows}
    keys.discard('')
    order = list(lib.features())
    return sorted(keys, key=lambda q: (order.index(q) if q in order else len(order), q))


def try_count(rows):
    passed = sum(1 for r in rows if r['result'] == 'PASS')
    return '%d (%d passed, %d failed)' % (len(rows), passed, len(rows) - passed) if rows else 'none'


def last_try_text(r, code=False):
    if r is None:
        return '-'
    # QUEST-CHART-TELEPORT-RUNS-SHOWN-PASSED-75: the Last try cells (the chain at a glance, the branches, the entries
    # tables) said PASS for a try whose own ladder line shows a teleported leg, debug interventions or INTERVENED, while
    # the chart above them said it passed only through a declared intervention; the cell reads the run's kind too
    result = r['result']
    if result == 'PASS':
        cls, kind, said = run_kind(r)
        if cls == 'assisted':
            result = 'INTERVENED (%s%s)' % (kind, ': ' + esc(said) if said else '')
    return '%s in %s (%s, run %s)%s' % (result, r['version'], r['date'], esc(r['run']),
                                       ': ' + esc(where_text(r, code)) if r['failure'] else '')


# ---- the chart (tools/quest_ladder.py CHART) ----

CHART_QUEST = 'quest-main'          # the quest row whose page shows the chart
CHART_STATES = ('PASSED', 'WRITTEN', 'MISSING')


def chart_cover(ql):
    """{rung: {(journal id in lower case, index)}}: the journal indexes each entry of the quest ladder's QUESTS sets,
    in the ladder's order: each stage's journal, and a second index its own step sets (an effect row of
    quest_ladder.also_sets, read back by quest_ladder.ALSO). An entry with spec 'variant_of' (another way through a
    rung, over its saves: MSQ-ALT-ROUTE-DIVINE-INTERVENTION-75) covers nothing of its own: the rung covers its journals,
    and the row shows the variant as a check."""
    out = {}
    for name, spec in ql.QUESTS.items():
        if spec.get('variant_of'):
            continue
        out[name] = {(s['journal'][0].lower(), s['journal'][1]) for s in spec['stages'] if s.get('journal')}
        out[name] |= {(m.group('quest').lower(), int(m.group('index'))) for s in spec['stages']
                      for rx, _ in s.get('effects', ()) for m in (ql.ALSO.match(rx),) if m}
    return out


def rung_state(lib, best, name):
    """(state, text) of one rung: passed (its last PASS try in the ledger, with its version, build and run; else its
    last-pass row, written before the ledger began), intervened (that pass came only through a declared
    intervention), written (in the library, no pass yet) or missing (no entry of that name)."""
    e = lib.get(name)
    if not e or not e['header'] or e['errors']:
        return 'missing', '`%s` is no entry of the library' % name
    # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: played (full gameplay, waypoint-assisted) apart from assisted. A rung with no
    # pass yet shows the kind its entry is written as; a pass shows the kind of the run that made it, read from that
    # run's own ladder line by today's rule (run_kind), never from the header: QUEST-CHART-TELEPORT-RUNS-SHOWN-PASSED-75,
    # where v0.0.75-dev2's rungs 23, 24, 26 and 27 teleported their road and the chart called them "(played,
    # waypoint-assisted) passed in play" because their headers say so today
    kind = e['header'].get('kind')
    how = ' (%s, %s)' % (kind_class(kind), kind) if kind else ''
    b = best.get(e['name'].lower())
    if b:
        r = b[0]
        where = '%s, build %s, run %s, %s' % (r['version'], r['build'] or '-', r['run'], r['date'])
        cls, rkind, said = run_kind(r)
        ran = ' (%s%s%s)' % (cls, ', %s' % rkind if rkind else '', ': %s' % said if said else '')
        if cls == 'assisted':
            return 'intervened', '`%s`%s passed only through a declared intervention (%s)' % (name, ran, where)
        return 'passed', '`%s`%s passed in play (%s)' % (name, ran, where)
    lp = e['header'].get('last-pass')
    if isinstance(lp, dict):
        return 'passed', '`%s` passed in play (%s, run %s, %s; recorded before the tries ledger, its run\'s kind not ' \
                         'recorded)' % (name, lp['version'], lp['run'], lp['date'])
    return 'written', '`%s`%s written, no pass yet' % (name, how)


def chart_state(lib, best, rungs):
    """(PASSED, WRITTEN or MISSING, [(state, text) of each rung]): PASSED when every rung passed in play, MISSING when
    nothing covers it."""
    states = [rung_state(lib, best, r) for r in rungs]
    if not states:
        return 'MISSING', states
    return ('PASSED' if all(s == 'passed' for s, _ in states) else 'WRITTEN'), states


def chart_rows(lib, rows=None):
    """Each row of the quest ladder's CHART with the rungs that cover it (the QUESTS entries that set one of its
    journals or its route's, then the rungs it names), the indexes they set of each of its journals and of its route's
    (journals of other quests on its way, counted apart), and its status; each of its checks with its rungs and status
    the same way."""
    if rows is None:
        rows, _ = ledger(lib)
    _, ql = _readers()
    cover, best, out = chart_cover(ql), last_of(rows, passed=True), []
    for spec in ql.CHART:
        ids = {j.lower() for j, _ in tuple(spec['journals']) + tuple(spec.get('route', ()))}
        rungs = [n for n, s in cover.items() if any(j in ids for j, _ in s)]
        rungs += [r for r in spec['rungs'] if r not in rungs]
        reached = {j: sorted({ix for n in rungs for (k, ix) in cover.get(n, ()) if k == j.lower()})
                   for j, _ in spec['journals']}
        route = {j: sorted({ix for n in rungs for (k, ix) in cover.get(n, ()) if k == j.lower()})
                 for j, _ in spec.get('route', ())}
        state, states = chart_state(lib, best, rungs)
        checks = []
        for c in spec.get('checks', ()):
            cs, cstates = chart_state(lib, best, list(c['rungs']))
            checks.append({'check': c, 'rungs': list(c['rungs']), 'state': cs, 'rung_states': cstates})
        out.append({'row': spec, 'rungs': rungs, 'reached': reached, 'route': route, 'state': state,
                    'rung_states': states, 'checks': checks})
    return out


def chart_status_text(item):
    if item['state'] == 'MISSING':
        return '**MISSING**: no rung covers it'
    return '**%s**: %s' % (item['state'], '; '.join(t for _, t in item['rung_states']))


def render_chart(lib, rows):
    """The chart section of the main quest page: every row of the quest ladder's CHART by its part, with its order,
    reference (page title and revision), journals (the indexes its rungs set, of the master's), rungs and status, and
    the checks of the rows that have them."""
    _, ql = _readers()
    items = chart_rows(lib, rows)
    checks = [c for it in items for c in it['checks']]
    total = sum(len(s) for it in items for _, s in it['row']['journals'])
    set_ = sum(len(v) for it in items for v in it['reached'].values())
    count = lambda xs, st: sum(1 for x in xs if x['state'] == st)
    # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the rungs by their kind, played apart from assisted
    names = []
    for it in items:
        names += [n for n in it['rungs'] if n not in names]
    kinds = [((lib.get(n) or {}).get('header') or {}).get('kind') for n in names]
    played = [k for k in kinds if k and kind_class(k) == 'played']
    assisted = [k for k in kinds if k and kind_class(k) == 'assisted']
    out = ['## The chart', '',
           'Every quest of the main quest\'s chart (reference: %s, revision %d) as the quest ladder holds it '
           '(`CHART` in [tools/quest_ladder.py](../../tools/quest_ladder.py)): the journals the master writes for each '
           'quest with the indexes the ladder\'s rungs set of them, the rungs that cover it, and its status, generated '
           'from the library and the tries ledger: PASSED (every rung passed in play, with its version, build and '
           'run), WRITTEN (a rung is written and not every rung has passed yet), MISSING (no rung covers it). Every '
           'stored run is judged by today\'s rule, whatever the rule of its day: a pass whose own verdict shows a '
           'road leg teleported, names a debug intervention or is INTERVENED passed only through a declared '
           'intervention, and a pass is labelled with the kind its run shows, never with the kind its entry is '
           'written as today. A reference is cited by its page title and revision only.' % ql.CHART_REFERENCE, '',
           '%d quests: %d PASSED, %d WRITTEN, %d MISSING. Journal indexes set by a rung: %d of the master\'s %d. '
           'Checks: %d, %d PASSED, %d WRITTEN, %d MISSING.' % (
               len(items), count(items, 'PASSED'), count(items, 'WRITTEN'), count(items, 'MISSING'), set_, total,
               len(checks), count(checks, 'PASSED'), count(checks, 'WRITTEN'), count(checks, 'MISSING')), '',
           'Entries by their kind: %d (the chain\'s rungs, their variants and the branches beside it, each once; the '
           'rungs are numbered in [the chain, rung by rung](#the-chain-rung-by-rung)), %d played (%d full gameplay, %d '
           'waypoint-assisted: the player\'s own keys and windows, the route chosen by the script), %d assisted (%d '
           'teleport-assisted, %d forced-target, %d debug-intervention, %d gym-assisted: a teleport, a forced target, '
           'another debug shortcut or the stats gym\'s levels stand in for the player). An entry\'s run whose verdict '
           'is INTERVENED is never a played pass (tests/macros/README.md, "Evidence levels and shortcuts").' % (
               len(played) + len(assisted), len(played), played.count('full-gameplay'),
               played.count('waypoint-assisted'), len(assisted), assisted.count('teleport-assisted'),
               assisted.count('forced-target'), assisted.count('debug-intervention'),
               assisted.count('gym-assisted')), '']
    for part, title in ql.CHART_PARTS:
        mine = [it for it in items if it['row']['part'] == part]
        if not mine:
            continue
        out += ['### %s' % title, '', '| Quest | Order | Reference | Journals: indexes set by a rung, of the '
                'master\'s | Status |', '| --- | --- | --- | --- | --- |']
        for it in mine:
            r = it['row']
            js = ['`%s` %s of %s' % (j, ', '.join(str(x) for x in it['reached'][j]) or 'none', ', '.join(
                str(x) for x in st)) for j, st in r['journals']]
            js += ['`%s` %s of %s (on the route, another quest\'s journal)' % (
                j, ', '.join(str(x) for x in it['route'][j]) or 'none', ', '.join(str(x) for x in st))
                for j, st in r.get('route', ())]
            js += ['`%s` (%s; its indexes not read)' % (j, r.get('master', '')) for j, _ in r.get('other', ())]
            name = esc(r['title']) + (' (condition: %s)' % esc(r['condition']) if r.get('condition') else '')
            ref = '%s, revision %d' % (esc(r['reference'][0]), r['reference'][1]) if r['reference'] else 'none read'
            out.append('| %s | %s | %s | %s | %s |' % (name, esc(r['order']), ref, '<br>'.join(js) or '-',
                                                     esc(chart_status_text(it))))
        out.append('')
        for it in mine:
            if not it['checks']:
                continue
            out += ['#### %s: its checks' % it['row']['title'], '', '| Check | What it shows | Status |',
                    '| --- | --- | --- |']
            for c in it['checks']:
                out.append('| `%s` | %s | %s |' % (c['check']['id'], esc(c['check']['what']),
                                                   esc(chart_status_text(c))))
            out.append('')
    return out


def render_quest_page(lib, quest, rows, version=None):
    """docs/macros/QUEST.md: the quest's entries with their last try and last pass, its outcome tree (each
    conversation the tries reached, its topics and Choice rows: tried and passed, tried and failed with where and why,
    not tried yet), the journal indexes the tries reached, the branches not tried with the guided steps that take
    them, and every try."""
    feats = lib.features()
    title = feats.get(quest, quest)
    mine = {i for i, r in enumerate(rows) if r['quest'] == quest}
    entries = sorted((e for e in lib.entries.values() if e['header'] and not e['errors'] and
                      quest_of(lib, e['header']['feature']) == quest), key=lambda e: e['name'])
    names = {e['name'].lower() for e in entries}
    gone = sorted({rows[i]['entry'] for i in mine if rows[i]['entry'].lower() not in names})
    points = {k: pt for k, pt in points_of(rows).items() if pt['rows'] & mine}
    states = [branch_state(rows, b)[0] for pt in points.values() for b in pt['branches'].values()]
    last = last_of([r for r in rows if r['quest'] == quest])
    out = ['# %s: tries and outcomes' % title, '', _generated_line(lib.root, TRIES, version), '',
           'Every try of the macro library\'s entries for this quest (`%s` in docs/complete-game.json), PASS or '
           'FAILED, as `tools/macro_library.py try` read it from the run folder into the tries ledger '
           '[tests/macros/tries.json](../../tests/macros/tries.json), and the quest\'s outcome tree: each conversation '
           'the tries reached, with its topics and Choice rows tried and passed, tried and failed (where and why) or '
           'not tried yet (a run listed the row and no try took it). How a try is recorded and read: '
           '[tests/macros/README.md](../../tests/macros/README.md#tries-and-outcomes). All quests: '
           '[README.md](README.md). This page is generated by `tools/macro_library.py index write`; do not edit it '
           'by hand.' % quest, '',
           '%d tries of %d entries: %d passed, %d failed. Branches: %d tried and passed, %d tried and failed, %d not '
           'tried.' % (len(mine), len(entries), sum(1 for i in mine if rows[i]['result'] == 'PASS'),
                       sum(1 for i in mine if rows[i]['result'] != 'PASS'), states.count('passed'),
                       states.count('failed'), states.count('untried')), '']
    levels = proof_levels(lib, rows)
    rung_of = {}
    if quest == CHART_QUEST:
        out += render_chart(lib, rows)
        out += _chain().render(lib, rows, levels, last, sys.modules[__name__])
        rung_of = _chain().rung_numbers(lib)
    # the main quest's page names each entry's rung beside it (MSQ-RUNG-MAP-PAGE-75): the number links to the rung's block
    rung_col = bool(rung_of)
    out += ['## Entries', '', 'Each entry\'s proof in play is its level, computed from the tries and the review and '
            'approval records ([tests/macros/README.md](../../tests/macros/README.md#proof-levels)): 0 not seen in play, '
            '1 seen in play by an automated run, 2 confirmed by a reviewer, 3 approved by the maintainer.' +
            (' The rung column is the entry\'s place in [the chain, rung by rung](#the-chain-rung-by-rung).'
             if rung_col else ''), '',
            '| Entry | %sWhat it tests | Tries | Last try | Proof in play |' % ('Rung | ' if rung_col else ''),
            '| --- | %s--- | --- | --- | --- |' % ('--- | ' if rung_col else '')]
    for e in entries:
        mine_e = [rows[i] for i in sorted(mine) if rows[i]['entry'].lower() == e['name'].lower()]
        lt = last.get(e['name'].lower())
        out.append('| [%s](../../%s) | %s%s | %s | %s | %s |' % (
            e['name'], e['path'], (rung_of.get(e['name'].lower(), '-') + ' | ') if rung_col else '',
            esc(e['header']['what']), try_count(mine_e), last_try_text(lt[0] if lt else None, True),
            esc(proof_text(levels.get(e['name'].lower()) or no_level(e['name'])))))
    for name in gone:
        mine_e = [rows[i] for i in sorted(mine) if rows[i]['entry'] == name]
        lt = last.get(name.lower())
        out.append('| `%s` | %sno longer in the library | %s | %s | - |' % (name, '- | ' if rung_col else '',
                                                                           try_count(mine_e),
                                                                           last_try_text(lt[0] if lt else None, True)))
    if not entries and not gone:
        out.append('| none | | | | |')
    out += ['', '## The outcome tree', '']
    if not points:
        out += ['No conversation reached yet: a try whose run talks through the autodialogue (`dbg autodialogue`) '
                'adds its speaker, topics and Choice rows here.', '']
    speakers = []
    for (speaker, _, _) in points:
        if speaker not in speakers:
            speakers.append(speaker)
    for speaker in speakers:
        refs = sorted({pt['ref'] for (s, _, _), pt in points.items() if s == speaker and pt['ref']})
        out += ['### %s%s' % (speaker or 'a speaker the run did not name', ' (reference %s)' % ', '.join(refs)
                               if refs else ''), '']
        root = points.get((speaker, '', ()), {'branches': {}})
        topics = []
        for sid in root['branches']:
            t = sid.split(':', 1)[1]
            if t not in topics:
                topics.append(t)
        for (s, t, aft) in points:
            if s == speaker and t and not aft and t not in topics:
                topics.append(t)

        def choices(t, aft, depth):
            pt = points.get((speaker, t, aft))
            lines = []
            for cid in sorted(pt['branches'], key=choice_no) if pt else ():
                b = pt['branches'][cid]
                lines.append('%s- `%s`%s: %s' % ('  ' * depth, cid, ' "%s"' % esc(b['label']) if b['label'] else '',
                                                 esc(branch_state(rows, b, True)[1])))
                lines += choices(t, aft + (cid,), depth + 1)
            return lines
        for t in topics:
            b = root['branches'].get('topic:' + t) or root['branches'].get('link:' + t)
            out.append('- topic "%s": %s' % (esc(t), esc(branch_state(rows, b, True)[1]) if b else
                                             'asked before the lines these tries read'))
            out += choices(t, (), 1)
        out.append('')
    out += ['## Journal indexes reached', '',
            'The journal indexes the tries\' runs set (their Event lines), each with the latest try that reached it. '
            'An ending no try reached is not listed: the endings are in the game\'s data, which this page does not '
            'read.', '']
    journal = {}
    for i in sorted(mine, key=lambda i: try_order(rows[i], i)):
        for j in rows[i]['journal']:
            journal.setdefault(j['quest'], {})[j['index']] = i
    for q in sorted(journal, key=str.lower):
        out.append('- `%s`: %s' % (q, ', '.join('index %d (%s %s)' % (ix, rows[i]['result'], try_name(rows[i]))
                                              for ix, i in sorted(journal[q].items()))))
    if not journal:
        out.append('None yet.')
    out += ['', '## Not tried yet', '']
    todo = untried(lib, rows, quest)
    if todo:
        out += ['The Choice rows a run listed and no try took, each with the guided steps that take it from the start '
                'of the conversation (one run each, from a save at that point: `tools/macro_library.py untried %s`).'
                % quest, '', '| Speaker | Topic | After | Branch | Guided steps | Listed by |',
                '| --- | --- | --- | --- | --- | --- |']
        for u in todo:
            out.append('| %s%s | %s | %s | `%s`%s | `%s` | %s |' % (
                esc(u['speaker']), ' (reference %s)' % u['ref'] if u['ref'] else '', esc(u['topic']),
                ', '.join('`%s`' % x for x in u['after']) or '-', u['choice'],
                ' "%s"' % esc(u['label']) if u['label'] else '', esc(u['command']),
                esc(try_name(dict(u['listed_by'])))))
    else:
        listed = any(b['listed'] for pt in points.values() for b in pt['branches'].values())
        out.append('None: every Choice row a run listed was taken by a try.' if listed else
                   'None listed yet: a run that lists a conversation\'s Choice rows (`dbg autodialogue explore` or '
                   '`branch`) adds them here until a try takes each.')
    out += ['', '## Every try', '', 'Newest first. The stills and clips are named as they are in the run folder.', '']
    if mine:
        out += ['| Date | Version | Commit | Entry | Run | Result | Where it stopped | Place | Stills and clips |',
                '| --- | --- | --- | --- | --- | --- | --- | --- | --- |']
        for i in sorted(mine, key=lambda i: try_order(rows[i], i), reverse=True):
            r = rows[i]
            media = ([r['failure']['still']] if r['failure'] and r['failure']['still'] else []) + r['clips'] + [
                x for x in r['stills'] if not r['failure'] or x != r['failure']['still']]
            out.append('| %s%s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
                r['date'], ' ' + r['time'] if r['time'] else '', r['version'], r['commit'][:9], esc(r['entry']),
                esc(r['run']), r['result'], esc(where_text(r, True)) or '-', esc(r['place']) or '-',
                ', '.join('`%s`' % esc(x) for x in media) or '-'))
    else:
        out.append('No try recorded yet.')
    out.append('')
    return '\n'.join(out)


# ---- the checks of each feature row (docs/macros/features.md and the summary of docs/macros/README.md) ----

FEATURES_PAGE = PAGES + '/features.md'


def row_checks(lib, rows=None):
    """Each row of docs/complete-game.json that has a check, in the table's order: {'row', 'name', 'checks', 'counts'}.
    Its checks are the entries that name it: its sweep row's entry, every entry whose feature it is, and each claim of
    the claims list on it (a claim with no entry is a check of its own, by its id). Each check's state, as the quest
    chart's rungs (rung_state): PASSED (its last PASS try in the tries ledger, with its version, build and run, or its
    last-pass row written before the ledger began), WRITTEN (in the library, no pass yet; a pass only through a declared
    intervention too) or MISSING (no entry: the name is no entry of the library, or a claim has none yet). Generated
    from the library, the lists and the ledger, never typed."""
    if rows is None:
        rows, _ = ledger(lib)
    best, feats = last_of(rows, passed=True), lib.features()
    found = {k: {} for k in feats}

    def add(row, name, source, why=None):
        if not isinstance(row, str) or row not in found or not isinstance(name, str):
            return
        c = found[row].setdefault(name.lower(), {'name': name, 'from': [], 'why': why})
        if source not in c['from']:
            c['from'].append(source)
    sweep = lib.sweep() or {}
    for r in sweep.get('rows') if isinstance(sweep.get('rows'), list) else ():
        if isinstance(r, dict):
            add(r.get('row'), r.get('macro'), 'the sweep list')
    for e in sorted(lib.entries.values(), key=lambda e: e['name']):
        if e['header'] and not e['errors']:
            add(e['header'].get('feature'), e['name'], 'its feature')
    claims = lib.claims() or {}
    for c in claims.get('claims') if isinstance(claims.get('claims'), list) else ():
        if not isinstance(c, dict) or not isinstance(c.get('id'), str):
            continue
        if isinstance(c.get('macro'), str):
            add(c.get('row'), c['macro'], 'claim ' + c['id'])
        else:
            add(c.get('row'), 'claim ' + c['id'], 'claim ' + c['id'], c.get('why') or 'no entry yet')
    out, levels = [], proof_levels(lib, rows)
    for key, checks in found.items():
        if not checks:
            continue
        items = []
        for c in checks.values():
            if c['why'] is not None:
                state, text = 'MISSING', 'no entry yet: %s' % c['why']
                level = no_level(None)
            else:
                s, text = rung_state(lib, best, c['name'])
                state = 'PASSED' if s == 'passed' else 'MISSING' if s == 'missing' else 'WRITTEN'
                level = levels.get(c['name'].lower()) or no_level(c['name'])
            items.append({'name': c['name'], 'from': c['from'], 'state': state, 'text': text, 'level': level})
        items.sort(key=lambda i: (CHART_STATES.index(i['state']), i['name']))
        counts = {s: sum(1 for i in items if i['state'] == s) for s in CHART_STATES}
        out.append({'row': key, 'name': feats[key], 'checks': items, 'counts': counts})
    return out


def counts_text(n, counts):
    """The total line of a row's checks: 'N checks: P passed in play, W written, M missing'."""
    return '%d check%s: %d passed in play, %d written, %d missing' % (
        n, '' if n == 1 else 's', counts['PASSED'], counts['WRITTEN'], counts['MISSING'])


def row_checks_total(items):
    counts = {s: sum(it['counts'][s] for it in items) for s in CHART_STATES}
    return sum(len(it['checks']) for it in items), counts


def render_features_page(lib, rows, version=None):
    """docs/macros/features.md: every feature row with a check, its checks and each one's state."""
    items = row_checks(lib, rows)
    n, counts = row_checks_total(items)
    out = ['# Checks per feature row', '', _generated_line(lib.root, TRIES, version), '',
           'Every row of [docs/complete-game.json](../complete-game.json) that has a check of the macro library: the '
           'entry on its row of the sweep list ([tests/macros/sweep.json](../../tests/macros/sweep.json)), every entry '
           'whose feature it is, and each claim on it of the claims list '
           '([tests/macros/claims.json](../../tests/macros/claims.json): the changes a release calls made and tested '
           'and not seen in play). Each check is PASSED (its last pass in play, with its version, build and run, from '
           'the tries ledger [tests/macros/tries.json](../../tests/macros/tries.json) or a pass recorded before it), '
           'WRITTEN (in the library, no pass yet) or MISSING (no entry yet), and has its proof in play, the level '
           'computed from the tries and the review and approval records '
           '([tests/macros/README.md](../../tests/macros/README.md#proof-levels)): 0 not seen in play, 1 seen in play '
           'by an automated run, 2 confirmed by a reviewer, 3 approved by the maintainer. This page is generated by '
           '`tools/macro_library.py index write`; do not edit it by hand. The summary of all rows is in '
           '[README.md](README.md#checks-per-feature-row).', '',
           'All rows: %s.' % counts_text(n, counts),
           '', 'Proof in play of these checks: %s.' % level_counts_text(level_counts(
               [c['level'] for it in items for c in it['checks']])), '']
    for it in items:
        out += ['## %s (`%s`)' % (esc(it['name']), it['row']), '', counts_text(len(it['checks']), it['counts']) + '.',
                '', '| Check | Named by | Status | Proof in play |', '| --- | --- | --- | --- |']
        for c in it['checks']:
            out.append('| `%s` | %s | **%s**: %s | %s |' % (c['name'], esc(', '.join(c['from'])), c['state'],
                                                            esc(c['text']), esc(proof_text(c['level']))))
        out.append('')
    if not items:
        out += ['No row has a check yet.', '']
    return '\n'.join(out)


def render_row_summary(lib, rows):
    """The summary table of docs/macros/README.md: each feature row with a check, its counts, and the total line."""
    items = row_checks(lib, rows)
    n, counts = row_checks_total(items)
    out = ['## Checks per feature row', '',
           'Each row of docs/complete-game.json that has a check (its sweep row\'s entry, an entry whose feature it '
           'is, or a claim of [tests/macros/claims.json](../../tests/macros/claims.json)) with the count of its checks '
           'passed in play, written and missing; each check with its state on [features.md](features.md).', '',
           '| Row | Checks | Passed in play | Written | Missing |', '| --- | --- | --- | --- | --- |']
    for it in items:
        c = it['counts']
        out.append('| %s (`%s`) | %d | %d | %d | %d |' % (esc(it['name']), it['row'], len(it['checks']), c['PASSED'],
                                                        c['WRITTEN'], c['MISSING']))
    if not items:
        out.append('| none | | | | |')
    out += ['', '**All rows: %s.**' % counts_text(n, counts), '',
            'Proof in play of these checks: %s (each check\'s level on [features.md](features.md), each claim\'s on '
            '[claims.md](claims.md)).' % level_counts_text(level_counts([c['level'] for it in items
                                                                          for c in it['checks']])), '']
    return out


def render_pages_index(lib, rows, quests, version=None):
    """docs/macros/README.md: the quest pages, each with its entries, tries and branches; the checks of every feature
    row counted."""
    feats = lib.features()
    points = points_of(rows)
    out = ['# Quest tries and outcomes', '', _generated_line(lib.root, TRIES, version), '',
           'One page per quest row of docs/complete-game.json that has an entry of the macro library or a try: its '
           'entries with their last try and their proof in play, and its outcome tree, read from the tries ledger '
           '[tests/macros/tries.json](../../tests/macros/tries.json) (`tools/macro_library.py try` writes each try '
           'from its run folder; how: [tests/macros/README.md](../../tests/macros/README.md#tries-and-outcomes)). The '
           'whole library: [MACROS.md](../MACROS.md). These pages are generated by `tools/macro_library.py index '
           'write`; do not edit them by hand.', '',
           '| Quest | Entries | Tries | Branches tried and passed | Tried and failed | Not tried |',
           '| --- | --- | --- | --- | --- | --- |']
    for q in quests:
        mine = {i for i, r in enumerate(rows) if r['quest'] == q}
        n = sum(1 for e in lib.entries.values() if e['header'] and not e['errors'] and
                quest_of(lib, e['header']['feature']) == q)
        states = [branch_state(rows, b)[0] for pt in points.values() if pt['rows'] & mine
                  for b in pt['branches'].values()]
        out.append('| [%s](%s.md) (`%s`) | %d | %s | %d | %d | %d |' % (
            esc(feats.get(q, q)), q, q, n, try_count([rows[i] for i in mine]), states.count('passed'),
            states.count('failed'), states.count('untried')))
    if not quests:
        out.append('| none | | | | | |')
    other = [r for r in rows if not r['quest']]
    out += ['', '%d tries of entries outside the quest rows: their last try is in [MACROS.md](../MACROS.md), and '
            '`tools/macro_library.py untried NAME` lists the Choice rows their runs listed and no try took.'
            % len(other), '']
    out += render_row_summary(lib, rows)
    return '\n'.join(out)


def render_claims_page(lib, rows, version=None):
    """docs/macros/claims.md: every claim of the claims list with its row, what must be seen, its entry and its proof
    in play (the level of that entry, computed from the tries and the records; a claim with no entry: 0, with why)."""
    claims = lib.claims() or {}
    items = [c for c in claims.get('claims') or [] if isinstance(c, dict) and isinstance(c.get('id'), str)]
    levels, feats = proof_levels(lib, rows), lib.features()
    shown_ = [(c, proof_level(lib, c, levels=levels)) for c in items]
    counts = level_counts([lv for _, lv in shown_])
    out = ['# Claims and their proof in play', '', _generated_line(lib.root, TRIES, version), '',
           'Every claim of the claims list [tests/macros/claims.json](../../tests/macros/claims.json) (each change a '
           'release calls made and tested and not yet seen in play, and each register entry fixed in source and not '
           'yet confirmed in play) with its proof in play: the level of the entry that shows it, computed from the '
           'tries ledger [tests/macros/tries.json](../../tests/macros/tries.json) and the review and approval records '
           '[tests/macros/reviews.json](../../tests/macros/reviews.json), never typed: 0 not seen in play, 1 seen in '
           'play by an automated run (a PASS try, with its version and run), 2 confirmed by a reviewer (a review of '
           'that try: the role, what was seen, the stills, clips and log lines read), 3 approved by the maintainer '
           '(an approval of that review). How the records are written: '
           '[tests/macros/README.md](../../tests/macros/README.md#proof-levels). This page is generated by '
           '`tools/macro_library.py index write`; do not edit it by hand.', '',
           '%d claims: %s; %d of them with no entry yet.' % (len(items), level_counts_text(counts),
                                                              sum(1 for c in items if not isinstance(c.get('macro'),
                                                                                                     str))), '']
    if not items:
        return '\n'.join(out + ['No claim yet.', ''])
    out += ['| Claim | Row | What must be seen | Entry | Proof in play |', '| --- | --- | --- | --- | --- |']
    for c, lv in shown_:
        row = c.get('row')
        e = lib.get(c['macro']) if isinstance(c.get('macro'), str) else None
        entry = ('[%s](../../%s)' % (e['name'], e['path']) if e else '`%s`' % esc(c['macro'])) if c.get('macro') \
            else 'none yet: %s' % esc(c.get('why') or '')
        out.append('| `%s` | %s | %s | %s | %s |' % (
            c['id'], '%s (`%s`)' % (esc(feats.get(row, row)), row) if row else 'none', esc(c.get('what') or ''),
            entry, esc(proof_text(lv))))
    out.append('')
    return '\n'.join(out)


def render_pages(lib, version=None):
    """{path: text} of every generated page: docs/MACROS.md, docs/macros/README.md, docs/macros/features.md,
    docs/macros/claims.md and each quest page."""
    rows, _ = ledger(lib)
    quests = quests_shown(lib, rows)
    out = {INDEX: render_index(lib, version, rows), PAGES_INDEX: render_pages_index(lib, rows, quests, version),
           FEATURES_PAGE: render_features_page(lib, rows, version), CLAIMS_PAGE: render_claims_page(lib, rows, version)}
    for q in quests:
        out['%s/%s.md' % (PAGES, q)] = render_quest_page(lib, q, rows, version)
    wp = _waypoints()   # DBG-READMAP-ROUTE-77: the routes and their status from the tries (the repo's library only)
    if lib.base == lib.root / LIBRARY and (lib.root / wp.FOLDER).is_dir():
        out[wp.README] = wp.render_readme(lib.root, rows, _generated_line(lib.root, wp.FOLDER, version))
    return out


def pages_problems(lib):
    """The generated pages that are missing or stale, and a page of docs/macros/ that is no page now."""
    pages, out = render_pages(lib), []
    for rel, text in pages.items():
        p = lib.root / rel
        cur = p.read_text(encoding='utf-8') if p.is_file() else None
        if cur is None:
            out.append('%s is missing: run tools/macro_library.py index write' % rel)
        elif index_body(cur) != index_body(text) or not GENERATED_HEAD.search(cur):
            out.append('%s is stale: run tools/macro_library.py index write' % rel)
    folder = lib.root / PAGES
    for p in sorted(folder.glob('*.md')) if folder.is_dir() else ():
        rel = p.relative_to(lib.root).as_posix()
        if rel not in pages:
            out.append('%s is no page now (no entry and no try of that quest): move it out of %s/' % (rel, PAGES))
    return out


def write_pages(lib):
    """Every generated page written that is missing or stale (a page whose only change is its version line is left
    as it is); a new page listed in tools/release-files.json. Returns the lines it reports."""
    pages, wrote = render_pages(lib), []
    for rel, text in pages.items():
        p = lib.root / rel
        cur = p.read_text(encoding='utf-8') if p.is_file() else None
        if cur is None or index_body(cur) != index_body(text) or not GENERATED_HEAD.search(cur):
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding='utf-8', newline='\n')
            wrote.append(rel)
    out = ['wrote ' + ', '.join(wrote)] if wrote else ['the index and the quest pages are current']
    added = list_release_files(lib.root, [rel for rel in pages if rel.startswith(PAGES + '/')], PAGES + '/')
    if added:
        out.append('listed in tools/release-files.json: ' + ', '.join(added))
    out += pages_problems(lib)
    return out


# ---------------------------------------------------------------------------------------------------------------------
# THE INDEX (docs/MACROS.md)

def esc(text):
    return str(text).replace('|', '\\|').replace('\n', ' ')


def last_pass_text(h):
    lp = h.get('last-pass')
    if not isinstance(lp, dict):
        return 'not recorded'
    return '%s (%s, %s)' % (lp['version'], lp['commit'][:9], lp['date'])


def level_text(h):
    lv = h.get('level', '?')
    if lv == 'C' and h.get('start', {}).get('kind') == 'save':
        return 'C from save %s' % h['start']['save']
    return lv


def render_index(lib, version=None, rows=None):
    if rows is None:
        rows, _ = ledger(lib)
    entries = sorted((e for e in lib.entries.values() if e['header'] and not e['errors']), key=lambda e: e['name'])
    feats = lib.features()
    last = last_of(rows)
    levels = proof_levels(lib, rows)

    def link(e):
        return '[%s](../%s)' % (e['name'], e['path'])

    def last_try(e):
        r = last.get(e['name'].lower())
        return '%s %s (%s)' % (r[0]['result'], r[0]['version'], r[0]['date']) if r else '-'

    def proof(e):
        return levels.get(e['name'].lower()) or no_level(e['name'])

    out = ['# The macro library', '', _generated_line(lib.root, LIBRARY + '/', version), '',
           'Every entry of the macro library: the automated play tests of the game, each run by its name the same way '
           'from the console, the test harness and a test farm. How an entry is written, run and checked: '
           '[tests/macros/README.md](../tests/macros/README.md); the header\'s schema: '
           '[tests/macros/macro.schema.json](../tests/macros/macro.schema.json). Every run is a try, PASS or FAILED, '
           'written from its run folder into the tries ledger [tests/macros/tries.json](../tests/macros/tries.json) '
           '(`tools/macro_library.py try`): the last try below comes from it, and each quest\'s tries and outcome tree '
           'are on its page in [macros/](macros/README.md). This page is generated by `tools/macro_library.py index '
           'write` from the library itself; do not edit it by hand.', '',
           'The evidence levels: A, the game\'s internal state verified; B, actual gameplay verified; C, an '
           'end-to-end playthrough verified. A debug shortcut on the mechanic under test caps an entry at A.', '',
           'The proof in play of each entry is computed from the records, never typed '
           '([tests/macros/README.md](../tests/macros/README.md#proof-levels)): 0, not seen in play; 1, seen in play by '
           'an automated run (a PASS try of the ledger, with its version, date and run); 2, confirmed by a reviewer (a '
           'review of that try in [tests/macros/reviews.json](../tests/macros/reviews.json): the role, what was seen, '
           'the stills, clips and log lines read); 3, approved by the maintainer (an approval of that review). A '
           'FAILED try after it is named with it. Each claim\'s proof in play: [macros/claims.md](macros/claims.md).',
           '', '%d entries.' % len(entries), '']
    out += ['## By type', '']
    for t in TYPES:
        group = [e for e in entries if e['type'] == t]
        out += ['### %s' % t, '']
        if not group:
            out += ['No entries yet.', '']
            continue
        out += ['| Entry | Format | What it tests | Kind | Level | Shortcuts | Budget | Proof in play | Last try |',
                '| --- | --- | --- | --- | --- | --- | --- | --- | --- |']
        for e in group:
            h = e['header']
            out.append('| %s | %s | %s | %s | %s | %s | %d s | %s | %s |' % (
                link(e), e['format'] + ('' if lib.runner(e) in ('dbgscript', 'stack') else ' (%s)' % lib.runner(e)),
                esc(h['what']) + (' (draft)' if h.get('status') == 'draft' else ''), h['kind'], level_text(h),
                ', '.join(h['shortcuts']) or 'none', h['budget'], esc(proof_text(proof(e))), last_try(e)))
        out.append('')
    out += render_sweep(lib, link)
    out += ['## By feature', '']
    for key in [k for k in feats if any(e['header']['feature'] == k for e in entries)]:
        out.append('- **%s** (`%s`): %s' % (esc(feats[key]), key, ', '.join(link(e) for e in entries
                                                                          if e['header']['feature'] == key)))
    out += ['', '## By quest', '']
    pages = quests_shown(lib, rows)
    if pages:
        out += ['Each quest\'s tries and its outcome tree (tried and passed, tried and failed, not tried yet) are on '
                'its page:', '']
        out += ['- [%s](macros/%s.md) (`%s`)' % (esc(feats.get(q, q)), q, q) for q in pages] + ['']
    quests = [e for e in entries if e['type'] == 'quests' or e['header']['feature'].startswith('quest-')]
    if not quests:
        out.append('No entries yet.')
    for g in QUEST_GROUPS:
        group = [e for e in quests if e['name'].split('/')[1:2] == [g]]
        if group:
            out.append('- **%s**: %s' % (g, ', '.join(link(e) for e in group)))
    out += ['', '## By register entry', '']
    ids = sorted({r for e in entries for r in e['header']['register']})
    for rid in ids:
        out.append('- [%s](bugs/%s.md): %s' % (rid, rid, ', '.join(link(e) for e in entries
                                                                    if rid in e['header']['register']))
                   if (lib.root / ('docs/bugs/%s.md' % rid)).is_file() else
                   '- %s: %s' % (rid, ', '.join(link(e) for e in entries if rid in e['header']['register'])))
    if not ids:
        out.append('No entries yet.')
    out += ['', '## By proof in play', '']
    counts = level_counts([proof(e) for e in entries])
    out += ['%d entries: %s.' % (len(entries), level_counts_text(counts)), '']
    for n in range(len(PROOF_LEVELS) - 1, 0, -1):
        group = sorted((e for e in entries if proof(e)['level'] == n),
                       key=lambda e: (proof(e)['date'], e['name']), reverse=True)
        if not group:
            continue
        out += ['### %d, %s' % (n, PROOF_LEVELS[n]), '']
        out += ['- %s: %s' % (link(e), esc(proof_text(proof(e)))) for e in group] + ['']
    out += ['### 0, %s' % PROOF_LEVELS[0], '',
            '%d entries: no PASS try in the tries ledger and no pass recorded before it.' % counts[0], '']
    return '\n'.join(out)


def render_sweep(lib, link):
    """The index's section of the seen-in-play sweep (tests/macros/sweep.json): its rows, then the rows left."""
    sweep = lib.sweep() or {}
    rows = [r for r in sweep.get('rows') or [] if isinstance(r, dict)]
    left = [r for r in sweep.get('left') or [] if isinstance(r, dict)]
    feats = lib.features()
    out = ['## The seen-in-play sweep', '',
           'The rows of the complete game\'s table not yet seen in play, from [tests/macros/sweep.json]'
           '(../tests/macros/sweep.json): for each, the entry that goes to a real place of it from the game\'s data, '
           'turns the view to the thing, does it and waits for what proves it, with a still and a clip. How to run '
           'them and read a run: [tests/macros/README.md](../tests/macros/README.md#the-seen-in-play-sweep). A row '
           'leaves the list once it has moved to seen in play.', '',
           '%d rows with an entry, %d left for a later pass.' % (len(rows), len(left)), '']
    if rows:
        out += ['| Row | Entry | Place | What proves it |', '| --- | --- | --- | --- |']
        for r in rows:
            e = lib.get(r.get('macro', ''))
            out.append('| %s (`%s`) | %s | `%s` | %s |' % (
                esc(feats.get(r.get('row'), r.get('row'))), r.get('row'), link(e) if e else esc(r.get('macro')),
                esc(r.get('place')), '<br>'.join('`%s`' % esc(p) for p in r.get('proof') or [])))
        out.append('')
    if left:
        out += ['Left for a later pass:', '']
        for r in left:
            out.append('- **%s** (`%s`): %s' % (esc(feats.get(r.get('row'), r.get('row'))), r.get('row'),
                                               esc(r.get('why'))))
        out.append('')
    return out


def index_body(text):
    return re.sub(r'^_Generated from `[^`\n]+` with AmiWind v[^ ]+\._$', '', text, count=1, flags=re.M)


# ---------------------------------------------------------------------------------------------------------------------

def record(lib, name, version, commit, run, date):
    """The entry's last-pass row written: VERSION COMMIT DATE RUN, checked against the schema. Called by record_try
    after a PASS (the one route: the command line has no other); MacroError refuses."""
    e = lib.get(name)
    if not e:
        raise MacroError('no library entry %s' % name)
    value = '%s %s %s %s' % (version, commit, date, run)
    defs = json.loads((lib.root / SCHEMA).read_text(encoding='utf-8'))['$defs']
    bad = validate(parse_last_pass(value), defs['last_pass'], defs, 'last-pass')
    if bad:
        raise MacroError('; '.join(bad))
    path = Path(e['abs'])
    lines = path.read_text(encoding='utf-8').split('\n')
    for i, line in enumerate(lines):
        if line.startswith('#% last-pass: '):
            lines[i] = '#% last-pass: ' + value
            break
        if line == HEADER_END:
            raise MacroError('%s has no last-pass row' % e['path'])
    path.write_text('\n'.join(lines), encoding='utf-8', newline='\n')
    return value


def list_release_files(root, paths, prefix=LIBRARY + '/'):
    """PATHS listed in tools/release-files.json (the gate stages only that list), each in its sorted place in the run of
    the lines that start with PREFIX (the library's; the whole list when none does yet), in the file's own indent and
    line end, the list written whole or not at all. Returns the paths added."""
    listing = Path(root) / 'tools/release-files.json'
    text = listing.read_bytes().decode('utf-8')
    files = json.loads(text)
    have, added = set(files), []
    for path in sorted(paths):
        if path in have:
            continue
        run = [i for i, f in enumerate(files) if f.startswith(prefix)] or list(range(len(files)))
        at = next((i for i in run if files[i] > path), None)
        if at is None:
            at = run[-1] + 1 if run else len(files)
        files.insert(at, path)
        have.add(path)
        added.append(path)
    if added:
        m = re.search(r'\n( +)"', text)
        newline = '\r\n' if '\r\n' in text else '\n'
        body = json.dumps(files, indent=len(m.group(1)) if m else 1, ensure_ascii=False)
        # a temporary file of this writer's own beside it first (never one there already), then moved over it in one
        # step: a disk that fills up leaves the list as it was and no temporary file
        import waypoint_index
        waypoint_index.replace_file(listing, (body.replace('\n', newline) + newline).encode('utf-8'))
    return added


def import_recorded(lib, source, kind_type=None, name=None, feature=None, replace=False):
    """A macro the game's recorder wrote (a game folder's awdbg/NAME.awdbg, kind recorded, and its recording NAME.awr
    beside it) into the library: renamed (NAME: a whole name TYPE/.../NAME or a new last part; TYPE: its first folder;
    mechanics/<feature>/ for a mechanic), its feature row set (FEATURE, or the one it was recorded with), its shortcuts
    row from the console commands it keeps, its level A when one of them is on the feature under test; checked as the
    library checks it; written into the library with its recording (REPLACE: over an entry of that name); both listed in
    tools/release-files.json; the index written again. Returns the lines it reports; MacroError refuses."""
    src = Path(source)
    if src.suffix != '.awdbg' or not src.is_file():
        raise MacroError('import takes a recorded macro, a game folder\'s awdbg/NAME.awdbg (not %s)' % source)
    lines = src.read_text(encoding='utf-8').split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    header, first = parse_header(lines, src.as_posix())
    if header.get('kind') != 'recorded' or not header.get('recording'):
        raise MacroError('%s is not a recorded macro (kind recorded, its recording row): the game\'s recorder writes '
                         'one (dbg recorder macro NAME)' % src)
    awr = src.with_name(header['recording'])
    if not awr.is_file():
        raise MacroError('its recording %s is not beside it (%s)' % (header['recording'], awr))
    begin = [m.group(2) for m in (RECORDER_STEP.match(x.strip()) for x in lines[first:]) if m and m.group(1) == 'begin']
    if len(begin) != 1:
        raise MacroError('%s has %d begin steps (dbg recorder begin NAME), not one' % (src, len(begin)))
    old = begin[0]
    feat = feature or header.get('feature')
    if not feat:
        raise MacroError('the feature it tests: --feature KEY (a row of docs/complete-game.json); it was recorded '
                         'without one (dbg recorder macro NAME feature KEY sets it in the game)')
    segs = old.split('/')
    if name:
        segs = name.split('/') if '/' in name else segs[:-1] + [name]
    if kind_type:
        segs[0] = kind_type
    if segs[0] == 'mechanics' and (len(segs) < 3 or segs[1] != feat):
        segs = ['mechanics', feat, segs[-1]]
    new = '/'.join(segs)
    if segs[0] not in TYPES or not re.fullmatch(r'[a-z]+(/[A-Za-z0-9_-]+)+', new) or len(new) > NAME_MAX:
        raise MacroError('%s is not a library name (a type folder of %s, then folders and the name of A-Z a-z 0-9 _ -, '
                         'at most %d characters)' % (new, ', '.join(TYPES), NAME_MAX))
    stem = segs[-1]
    # the macro under its new name: its steps, its waits, its recording row and its comment
    word = re.escape(old)
    # a long recording's parts (NAME, NAME-002, ...; docs/GAME_RECORDER.md "A long recording in parts"), each imported
    # on its own: the next part a part names is renamed as its parts are, NAME-003 of the new NAME
    part = re.fullmatch(r'(.+?)(-[0-9]{3})?', old)
    old_base = part.group(1)
    new_base = new[:-4] if part.group(2) and re.search(r'-[0-9]{3}$', new) else new
    body = []
    for line in lines[first:]:
        line = re.sub(r'^(\s*dbg recorder (?:begin|frames|end|next) )%s(?=( |$))' % word, lambda m: m.group(1) + new,
                      line)
        line = re.sub(r'^(\s*dbg recorder next \S+ )%s(-[0-9]{3})$' % re.escape(old_base),
                      lambda m: m.group(1) + new_base + m.group(2), line)
        line = re.sub(r'^(# Part [0-9]+ of the recording )%s([;,] )' % re.escape(old_base),
                      lambda m: m.group(1) + new_base + m.group(2), line)
        line = re.sub(r'^(# Part [0-9]+ of the recording \S+; it goes on in )%s(-[0-9]{3}\.)$' % re.escape(old_base),
                      lambda m: m.group(1) + new_base + m.group(2), line)
        line = re.sub(r'^(\s*waitfor line Recorder: )%s(?= )' % word, lambda m: m.group(1) + new, line)
        line = re.sub(r'^(# )%s(%s beside it)' % (re.escape(old.split('/')[-1]), re.escape(RECORDING)),
                      lambda m: m.group(1) + stem + m.group(2), line)
        body.append(line)
    commands = []
    for line in body:
        t = line.strip(' \t')
        if t and not t.startswith('#') and not t.startswith('//'):
            try:
                rec = parse_step(t)
            except StepError:
                continue
            if rec['kind'] == 'command':
                commands.append(rec['text'])
    shortcuts = sorted(lib.shortcuts_in(commands))
    level = header.get('level') or 'B'
    if any(feat == f or (f.endswith('-') and feat.startswith(f)) for s in shortcuts for f in SHORTCUTS[s]):
        level = 'A'
    head_out, wrote = [], set()
    for line in lines[:first]:
        m = HEADER_LINE.match(line)
        key = m.group(1) if m else None
        if key == 'feature':
            continue
        if key == 'recording':
            line = '#% recording: ' + stem + RECORDING
        elif key == 'shortcuts':
            if 'shortcuts' in wrote:
                continue
            line = '#% shortcuts: ' + (' '.join(shortcuts) or 'none')
        elif key == 'level':
            line = '#% level: ' + level
        head_out.append(line)
        if key:
            wrote.add(key)
        if key == 'what':
            head_out.append('#% feature: ' + feat)
    text = '\n'.join(head_out + body) + '\n'
    # no other entry of that name or short name
    have = lib.get(new)
    if have and not replace:
        raise MacroError('%s is in the library already (%s): --replace writes it again' % (new, have['path']))
    for e in lib.entries.values():
        if e['name'].split('/')[-1].lower() == stem.lower() and e['name'].lower() != new.lower():
            raise MacroError('the short name %s is %s\'s already (one name runs one entry): --name another' % (
                stem, e['name']))
    # checked as the library checks it, alone in a folder of its own, before anything is written; the folder is a
    # build scratch folder (the repo's ignored build/.scratch, or the build's scratch root), never /tmp
    from build_scratch import scratch_dir
    with scratch_dir(prefix='macro-import-', near=lib.root / 'build', keep_on_failure=False) as scratch:
        tmp = str(scratch)
        t = Path(tmp) / (new + '.awdbg')
        t.parent.mkdir(parents=True)
        t.write_text(text, encoding='utf-8', newline='\n')
        t.with_name(stem + RECORDING).write_bytes(awr.read_bytes())
        # alone, its next part is not beside it: the parts come in one at a time (the library's check, run on the
        # whole library, refuses a part whose next part never came)
        alone = Library(lib.root, library=tmp, partial=True)
        errors = alone.check()
        entry = alone.get(new)
    if not errors:
        # its parts as the library will hold them: never back to itself (Library.next_parts, the run's refusal)
        seen, at, path = {new.lower()}, recorded_next(entry), [new]
        while at is not None:
            path.append(at)
            if at.lower() in seen:
                errors = ['%s: its parts would go round: %s (a part names a part the run went through before)'
                          % (new, ' -> '.join(path))]
                break
            seen.add(at.lower())
            at = recorded_next(lib.get(at))
    if errors:
        raise MacroError('%s refused (nothing written):\n  %s' % (new, '\n  '.join(x.replace(tmp, LIBRARY)
                                                                                   for x in errors)))
    dest = lib.base / (new + '.awdbg')
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text, encoding='utf-8', newline='\n')
    dest.with_name(stem + RECORDING).write_bytes(awr.read_bytes())
    report = ['imported %s: %s and %s (feature %s, shortcuts %s, level %s)' % (
        new, shown(dest, lib.root), shown(dest.with_name(stem + RECORDING), lib.root), feat,
        ' '.join(shortcuts) or 'none', level)]
    if lib.base == lib.root / LIBRARY:
        added = list_release_files(lib.root, [LIBRARY + '/' + new + '.awdbg', LIBRARY + '/' + new + RECORDING])
        if added:
            report.append('listed in tools/release-files.json: ' + ', '.join(added))
        report += [x for x in write_pages(Library(lib.root)) if x.startswith(('wrote ', 'listed '))]
    return report


# ---------------------------------------------------------------------------------------------------------------------
# THE SCRIPT BROWSER'S CATALOGUE (dbg scriptmenu, engine/aga/src/aw_scriptmenu.c; DBG-SCRIPT-MENU-PLAYTHROUGH-76)
#
# The image ships it as id1/awdbg/menu.idx (tools/build_aga.py stage_script_catalogue), beside every library file its
# entries run (each listed entry, the macros it and its handlers call, a recorded macro's recording) at its name under
# awdbg/, so any copy of the game runs them by name, with no host. Text, LF, one row a line, the fields between '|':
#   AWSM1
#   # a comment
#   e|NAME|TITLE|CATEGORY|RUNG|START|LEAVES|KIND   an entry the browser lists
#   m|TITLE|FROM|TO                                 the whole main quest: the chain's rows from rung FROM to TO
#   c|RUNG|NAME|ROLE                                the chain in one session, in order: ROLE r the rung's entry, v a
#                                                   variant played in its place (the rung's entry takes a shortcut the
#                                                   variant does not), b a bridge played after the rung (main-chain.json)
# CATEGORY 1 the main quest, 2 the other quests, 3 the tests (mechanics, smoke, routes, sweep, regression), 4 the gym;
# RUNG the main chain's number, or -; START m:MAP, s:SAVE (its character's quicksave), f:SAVE (the named save file),
# t (the title menu), p (in play); LEAVES the saves row (a comma list) or -; KIND one letter of KIND_LETTERS (t, x and
# d are the assisted kinds: a chain step of one is INTERVENED, never a pass). The game reads it whole when the browser
# opens and frees it when it closes: it stays within CATALOGUE_LIMIT, each row within CATALOGUE_ROW.
CATALOGUE = 'menu.idx'
CATALOGUE_MAGIC = 'AWSM1'
CATALOGUE_LIMIT = 65536           # aw_scriptmenu.c MENU_FILE_MAX
CATALOGUE_ROW = 255               # a row within the executor's line limit
# a gym-assisted entry is d in the browser: its letters are t, x and d for the assisted kinds (engine/aga/src/
# aw_scriptmenu.h AW_SmAssisted), and a chain step of it is INTERVENED there the same way
KIND_LETTERS = {'full-gameplay': 'f', 'waypoint-assisted': 'w', 'recorded': 'r', 'teleport-assisted': 't',
                'forced-target': 'x', 'debug-intervention': 'd', 'gym-assisted': 'd'}
WHOLE_MAIN_QUEST = 'The whole main quest'
# THE IMAGE'S FILE NAMES (IMAGE-SCRIPT-NAMES-OVER-30-76). The image's filesystem holds 30 bytes per name
# (tools/amiga_fs.py check_payload_names), the library up to NAME_MAX, and the image step's palette overlay stops on an
# extension it does not declare (tools/sky_palette_overlay.py OPAQUE; that module is in the CHIM ocean units' key,
# tools/chim/units.py, so it is not edited for this: BUILD-CHIM-KEY-SKY-OVERLAY-TABLE-59). So the image stores each
# shipped file in its own folder under an extension the overlay declares: .awr for a recording, .txt for the rest
# (the scripts and menu.idx); and a name still over 30 bytes as h + the FNV-1a 32 hash of the whole name under awdbg/
# (lower case), 8 hex digits, + that extension. The game looks there when the name itself is not found
# (engine/aga/src/aw_script.c image_name: the same rule). The catalogue's rows keep the library's names.
IMAGE_NAME_MAX = 30


def fnv1a32(data):
    """The FNV-1a 32-bit hash of the bytes DATA."""
    h = 0x811c9dc5
    for b in data:
        h = ((h ^ b) * 0x01000193) & 0xffffffff
    return h


def image_name(rel):
    """REL (a file's name under awdbg/, as the game asks for it) as the image stores it (IMAGE_NAME_MAX)."""
    folder, _, leaf = rel.rpartition('/')
    ext = leaf[leaf.rfind('.'):] if '.' in leaf else ''
    stem = leaf[:len(leaf) - len(ext)]
    kept = '.awr' if ext.lower() == '.awr' else '.txt'
    short = stem + kept
    if len(short.encode('latin-1')) > IMAGE_NAME_MAX:
        short = 'h%08x%s' % (fnv1a32(rel.lower().encode('latin-1')), kept)
    return folder + '/' + short if folder else short


def catalogue_category(name):
    """The browser's category of the entry NAME: 1 main quest, 2 other quests, 3 tests, 4 the gym."""
    segs = name.split('/')
    if segs[0] == 'quests':
        return 1 if len(segs) > 2 and segs[1] == 'main' else 2
    return 4 if segs[0] == 'gym' else 3


def catalogue_start(st):
    """A start row as the catalogue writes it (m:MAP, s:SAVE, f:SAVE, t, p)."""
    k = (st or {}).get('kind')
    if k == 'map':
        return 'm:' + st['map']
    if k == 'save':
        return ('f:' if st.get('file') else 's:') + st['save']
    return 't' if k == 'title' else 'p'


def readable_name(name):
    """The name the browser shows for an entry without a title: its file name made readable (seg_box_ok -> Seg box
    ok), as the game shows a script of its own folder (aw_scriptmenu.c readable)."""
    text = name.split('/')[-1].replace('_', ' ').replace('-', ' ').strip() or name
    return (text[:1].upper() + text[1:])[:TITLE_MAX]


def chain_steps(lib, data=None):
    """The main quest in one session (dbg scripts chain FROM TO; the browser's whole main quest): [(rung, name, role)]
    in the chain's order. Each rung plays its entry, or, when the entry takes a shortcut (its kind is not one of
    PLAYED_KINDS), the first variant of it that is played and starts from the same place (role v); then the rung's
    bridge when main-chain.json gives it one (role b: the part one session plays on to the save the next rung starts
    from, where another entry keeps the rung's save). The list ends before the first rung whose entry does not read."""
    import main_chain
    data = main_chain.load(lib.root) if data is None else data
    out = []
    if not data or '_error' in data or not isinstance(data.get('rungs'), list):
        return out
    raw = {r.get('rung'): r for r in data['rungs'] if isinstance(r, dict)}
    for r in main_chain.resolve(lib, data):
        if not r['e']:
            break
        pick, role = r['entry'], 'r'
        if r['e']['header'].get('kind') not in PLAYED_KINDS:
            for v in r['variants']:
                if v['e'] and v['e']['header'].get('kind') in PLAYED_KINDS and \
                        v['e']['header'].get('start') == r['e']['header'].get('start'):
                    pick, role = v['entry'], 'v'
                    break
        out.append((r['rung'], pick, role))
        bridge = (raw.get(r['rung']) or {}).get('bridge')
        if isinstance(bridge, dict) and bridge.get('entry'):
            out.append((r['rung'], bridge['entry'], 'b'))
    return out


def catalogue_problems(lib):
    """The refusals of what the script browser's catalogue ships, the image step's own check before write_catalogue
    (a list of lines; empty = it ships): the library's files (no library file, a name twice), every entry's own
    errors (its header, schema and steps), the executor's names, the browser's titles and menu rows, and every call
    or handler in the run of an entry it lists naming an .awdbg entry of the library (the files it ships). Each line
    is the line Library.check() gives for the same fault. The rules that read the tree's tables (the register, the
    feature rows, the console tables, the sessions) are Library.check's alone, run by the gate's library check
    (BUILD-AGA-KEY-UNCERTAIN-SCRIPT-CATALOGUE-76). LIB: a CatalogueLibrary or a Library."""
    errors = list(lib.errors)
    stems, titles = {}, {}
    for e in lib.entries.values():
        errors += e['errors']
        h, p, name = e['header'], e['path'], e['name']
        if e['errors'] or not h:
            continue
        if len(name) > NAME_MAX or '.' in name:
            errors.append('%s: the name %s is over %d characters or has a dot (the executor\'s names)'
                          % (p, name, NAME_MAX))
        stem = name.split('/')[-1].lower()
        if stem in stems:
            errors.append('%s: the short name %s twice (%s): one name runs one entry' % (p, name.split('/')[-1],
                                                                                       stems[stem]))
        stems[stem] = p
        if not menu_listed(e):
            if h.get('menu') == 'yes' or (h.get('menu') and e['format'] != 'awdbg'):
                errors.append('%s: a menu row, but the browser lists only an .awdbg entry that runs alone (no args '
                              'row, no seg_ name, not a draft)' % p)
            continue
        if not h.get('title') and lib.titles:
            errors.append('%s: the script browser lists it (it runs alone): a title row (#%% title: a short line from '
                          'its what row), or menu: no for a helper the others call' % p)
        elif h.get('title') and h['title'].lower() in titles:
            errors.append('%s: the title %r twice (%s): the browser shows one name for one entry'
                          % (p, h['title'], titles[h['title'].lower()]))
        elif h.get('title'):
            titles[h['title'].lower()] = p
        for m in entry_closure(lib, e):
            for s in m['steps']:
                if s['kind'] not in ('call', 'on') or '$' in str(s.get('name', '')):
                    continue
                c = lib.get(s['name'])
                if '.' in s['name'] or not c or c['format'] != 'awdbg':
                    errors.append('%s line %d: no macro %s in the library (a call names an .awdbg entry)'
                                  % (m['path'], s['line'], s['name']))
    errors += waypoint_problems(lib)   # DBG-READMAP-ROUTE-77: the waypoint files it ships
    return list(dict.fromkeys(errors))


def library_waypoints(lib):
    """[(its path under awdbg/, the file)] of the library's waypoint folder as the image ships it: every NAME.awpoint
    and the route index (index.txt), sorted by name; [] without the folder."""
    folder = Path(lib.base) / WAYPOINTS
    if not folder.is_dir():
        return []
    out = [('%s/%s' % (WAYPOINTS, p.name), p) for p in sorted(folder.glob('*' + WAYPOINT_EXT)) if p.is_file()]
    if (folder / WAYPOINT_INDEX).is_file():
        out.append(('%s/%s' % (WAYPOINTS, WAYPOINT_INDEX), folder / WAYPOINT_INDEX))
    return out


def waypoint_problems(lib):
    """The refusals of the waypoint files the image ships (catalogue_problems): each read as the game reads it
    (tools/awpoint.py, the engine's reader's twin), its name at most the game disk's WAYPOINT_FILE_MAX characters
    with .awpoint, of A-Z a-z 0-9 - _, and no two of one name in any case, and the route index beside them
    (tools/waypoint_index.py check: every file its line). The README and the head comments are the library check's
    (tools/waypoint_presets.py)."""
    import awpoint
    errors, names = [], {}
    for rel, p in library_waypoints(lib):
        if p.name == WAYPOINT_INDEX:
            continue
        shown_at = shown(p, lib.root)
        if not WAYPOINT_FILE.match(p.name):
            errors.append('%s: a waypoint file is named by 1 to %d of A-Z a-z 0-9 - _ and .awpoint, at most %d '
                          'characters in all (the game disk\'s names)' % (shown_at, WAYPOINT_FILE_MAX - len(WAYPOINT_EXT),
                                                                         WAYPOINT_FILE_MAX))
        if p.name.lower() in names:
            errors.append('%s: the name of %s in another case: the game disk holds one' % (shown_at,
                                                                                         names[p.name.lower()]))
        names[p.name.lower()] = shown_at
        try:
            awpoint.read(p.read_bytes())
        except awpoint.AwpointError as err:
            errors.append('%s: %s (dbg goto waypoint refuses it whole)' % (shown_at, err))
        except OSError as err:
            errors.append('%s: unreadable (%s)' % (shown_at, err))
    folder = Path(lib.base) / WAYPOINTS
    if any(p.name != WAYPOINT_INDEX for _, p in library_waypoints(lib)):
        import waypoint_index   # the route index the image ships beside them: every file its line
        errors += ['%s: %s' % (shown(folder, lib.root), e) for e in waypoint_index.check(folder)]
    return errors


def catalogue(lib, data=None):
    """(the text of awdbg/menu.idx, [(its path under awdbg/, the source file)] of every library file it ships): the
    rows of THE SCRIPT BROWSER'S CATALOGUE above, every entry the browser lists (menu_listed, read without errors) in
    the browser's order (by category; the main quest's rungs by number, then the rest by title). MacroError when it
    cannot be written: a field holding '|', a row or the file over its limit, a chain entry the browser does not list."""
    import main_chain
    data = main_chain.load(lib.root) if data is None else data
    good = data if data and '_error' not in data and isinstance(data.get('rungs'), list) else {'rungs': []}
    rung_of = {}
    for r in good['rungs']:
        if not isinstance(r, dict):
            continue
        bridge = r.get('bridge') if isinstance(r.get('bridge'), dict) else {}
        for n in [r.get('entry')] + [v.get('entry') for v in r.get('variants', ()) if isinstance(v, dict)] + \
                [bridge.get('entry')]:
            if n:
                rung_of.setdefault(n.lower(), r['rung'])
    listed = [e for e in lib.entries.values() if menu_listed(e) and e['header'] and not e['errors']]

    def order(e):
        rung = rung_of.get(e['name'].lower())
        return (catalogue_category(e['name']), rung if rung is not None else 1 << 30,
                (e['header'].get('title') or readable_name(e['name'])).lower(), e['name'])
    lines = [CATALOGUE_MAGIC, '# the script browser (dbg scriptmenu): written by tools/macro_library.py catalogue from '
                              'tests/macros and tests/macros/main-chain.json; do not edit']
    steps = chain_steps(lib, data)
    if steps:
        lines.append('m|%s|%d|%d' % (WHOLE_MAIN_QUEST, steps[0][0], steps[-1][0]))
    names = set()
    for e in sorted(listed, key=order):
        h = e['header']
        rung = rung_of.get(e['name'].lower())
        fields = [e['name'], h.get('title') or readable_name(e['name']), str(catalogue_category(e['name'])),
                  '-' if rung is None else str(rung), catalogue_start(h.get('start')),
                  ','.join(h.get('saves') or ()) or '-', KIND_LETTERS.get(h.get('kind'), 'd')]
        bad = [f for f in fields if '|' in f or '\n' in f or not f]
        if bad:
            raise MacroError('%s: the catalogue row cannot hold %r' % (e['path'], bad[0]))
        lines.append('e|' + '|'.join(fields))
        names.add(e['name'].lower())
    for rung, name, role in steps:
        if name.lower() not in names:
            raise MacroError('rung %d plays %s, which the script browser does not list (no title, menu: no, or it '
                             'does not read)' % (rung, name))
        lines.append('c|%d|%s|%s' % (rung, name, role))
    for line in lines:
        if len(line) > CATALOGUE_ROW:
            raise MacroError('a catalogue row of %d characters, over %d: %s' % (len(line), CATALOGUE_ROW, line[:60]))
    text = '\n'.join(lines) + '\n'
    if len(text.encode('ascii')) > CATALOGUE_LIMIT:
        raise MacroError('the catalogue is %d bytes, over the game\'s %d' % (len(text.encode('ascii')),
                                                                            CATALOGUE_LIMIT))
    files = {}
    for e in sorted(listed, key=lambda x: x['name']):
        for m in lib.closure(e):
            files[m['name'] + '.awdbg'] = m['abs']
            rec = m['header'].get('recording')
            if m['header'].get('kind') == 'recorded' and rec:
                files['/'.join(m['name'].split('/')[:-1] + [rec])] = str(Path(m['abs']).with_name(rec))
    # DBG-READMAP-ROUTE-77: every waypoint file of the library and its route index, whether or not an entry names it
    # (dbg goto waypoint walks any of them by its id, its name or its title); catalogue_problems checks each first
    for rel, p in library_waypoints(lib):
        files[rel] = str(p)
    return text, sorted(files.items())


def write_catalogue(lib, dest, data=None):
    """The catalogue and its files into DEST (the image's id1/awdbg), each under its image_name: {rows, chain, files,
    bytes, catalogue_bytes, hashed} (hashed: the files whose name the image holds only as h + the hash). Two files
    that would take one stored name are refused."""
    text, files = catalogue(lib, data)
    dest = Path(dest)
    total = 0
    stored = {image_name(CATALOGUE).lower(): CATALOGUE}
    hashed = 0
    for rel, src in files:
        raw = Path(src).read_bytes()
        if rel.endswith('.awr'):
            raw = recording_bytes(raw)          # the library keeps its text form; the game reads the recorder's bytes
        name = image_name(rel)
        if name.lower() in stored:
            raise MacroError('two library files take the image name %s: %s and %s' % (name, stored[name.lower()], rel))
        stored[name.lower()] = rel
        hashed += name.rpartition('/')[2].split('.')[0] != rel.rpartition('/')[2].split('.')[0]
        out = dest / name
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(raw)
        total += len(raw)
    dest.mkdir(parents=True, exist_ok=True)
    (dest / image_name(CATALOGUE)).write_bytes(text.encode('ascii'))
    rows = text.split('\n')
    return {'rows': sum(1 for r in rows if r.startswith('e|')), 'chain': sum(1 for r in rows if r.startswith('c|')),
            'files': len(files), 'bytes': total, 'catalogue_bytes': len(text.encode('ascii')), 'hashed': hashed}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('command', choices=('check', 'list', 'show', 'index', 'session', 'plan', 'batch', 'verdict', 'try',
                                        'untried', 'record', 'import', 'sweep', 'review', 'approve', 'level',
                                        'catalogue'))
    ap.add_argument('args', nargs='*')
    ap.add_argument('--root', type=Path, default=ROOT)
    ap.add_argument('--type')
    ap.add_argument('--name')
    ap.add_argument('--replace', action='store_true')
    ap.add_argument('--feature')
    ap.add_argument('--register')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--out', type=Path)
    ap.add_argument('--saves', type=Path, help='session: the saves folder of a run the entry starts from (its start: '
                                               'save NAME from ENTRY, or save file NAME from ENTRY; a run of ENTRY '
                                               'kept it as RUN/saves)')
    ap.add_argument('--equiv', choices=EQUIV_MODES,
                    help='session: the entry\'s save and load equivalence point run straight or around a save and its '
                         'load (tests/macros/README.md "Save and load equivalence"; tools/save_equivalence.py)')
    ap.add_argument('--steps', default='')
    ap.add_argument('--untried', action='store_true', help='batch: every entry with no try in the tries ledger')
    ap.add_argument('--lanes', type=int, default=BATCH_LANES, help='batch: the runs side by side, for its time')
    ap.add_argument('--version')
    ap.add_argument('--commit')
    ap.add_argument('--date', help='the try\'s date (YYYY-MM-DD) when the run does not say it; default today (UTC); '
                                   'approve: the day of the approval')
    ap.add_argument('--by', help='review: the reviewer\'s role (%s), never a name' % ', '.join(REVIEW_ROLES))
    ap.add_argument('--saw', help='review: what was seen, one plain line')
    ap.add_argument('--read', nargs='+', default=[], help='review: the stills, clips and logs read, by their names in '
                                                          'the run (a log with :LINE or :FIRST-LAST)')
    ap.add_argument('--what', help='approve: what the maintainer approved, one plain line in its own words')
    ap.add_argument('--try', dest='seal', help='review, approve: the start of the try\'s seal when the run\'s name is '
                                               'more than one try')
    a = ap.parse_args(argv)
    lib = Library(a.root)
    try:
        if a.command == 'check':
            errors = lib.check()
            for line in errors:
                print('REFUSED ' + line)
            print('macro library: %d entries, %s' % (len(lib.entries), '%d refusals' % len(errors) if errors else 'ok'))
            return 1 if errors else 0
        if a.command == 'list':
            rows = []
            for e in sorted(lib.entries.values(), key=lambda e: e['name']):
                h = e['header']
                if not h or (a.type and e['type'] != a.type) or (a.feature and h.get('feature') != a.feature) or \
                        (a.register and a.register not in h.get('register', ())):
                    continue
                rows.append({'name': e['name'], 'format': e['format'], 'runner': lib.runner(e), 'kind': h.get('kind'),
                             'level': h.get('level'), 'feature': h.get('feature'), 'register': h.get('register'),
                             'last-pass': h.get('last-pass'), 'what': h.get('what')})
            if a.json:
                print(json.dumps(rows, indent=1))
            else:
                for r in rows:
                    print('%-48s %-8s %-9s %-18s %s %-20s %s' % (r['name'], r['format'], r['runner'], r['kind'],
                                                               r['level'], r['feature'], ' '.join(r['register'])))
            return 0
        if a.command == 'show':
            e = lib.get(a.args[0] if a.args else '')
            if not e:
                raise MacroError('no library entry %s' % (a.args[0] if a.args else '(none named)'))
            print(json.dumps({k: e[k] for k in ('name', 'type', 'format', 'header', 'steps', 'errors')}, indent=1))
            return 0
        if a.command == 'catalogue':
            if len(a.args) == 2 and a.args[0] == 'write':
                rec = write_catalogue(lib, a.args[1])
            elif not a.args:
                text, files = catalogue(lib)
                sys.stdout.write(text)
                rows = text.split('\n')
                rec = {'rows': sum(1 for r in rows if r.startswith('e|')),
                       'chain': sum(1 for r in rows if r.startswith('c|')), 'files': len(files),
                       'bytes': sum(Path(s).stat().st_size for _, s in files), 'catalogue_bytes': len(text)}
            else:
                raise MacroError('catalogue [write DIR]')
            print('script catalogue: %(rows)d entries, %(chain)d chain steps, menu.idx %(catalogue_bytes)d bytes; '
                  '%(files)d library files of %(bytes)d bytes' % rec, file=sys.stderr if not a.args else sys.stdout)
            return 0
        if a.command == 'index':
            if a.args not in (['write'], ['check']):
                raise MacroError('index write|check')
            if a.args == ['check']:
                bad = pages_problems(lib)
                for line in bad:
                    print(line)
                if bad:
                    return 1
                print('macro index ok: %s and %s/ (%d quest pages)' % (
                    INDEX, PAGES, len(render_pages(lib)) - 4))
                return 0
            lines = write_pages(lib)
            print('\n'.join(lines))
            return 1 if pages_problems(lib) else 0
        if a.command == 'session':
            text, start = lib.session_text(a.args[0] if a.args else '', saves=a.saves, equiv=a.equiv)
            if a.out:
                a.out.write_text(text, encoding='utf-8', newline='\n')
                print('wrote %s%s' % (a.out, ' (start: --map %s)' % start if start else ''))
            else:
                sys.stdout.write(text)
            return 0
        if a.command == 'plan':
            print(json.dumps(lib.plan(a.args[0] if a.args else ''), indent=1))
            return 0
        if a.command == 'batch':
            if bool(a.args) == a.untried or a.lanes < 1:
                raise MacroError('batch NAME [NAME ...] | batch --untried, [--lanes N] [--json]')
            b = batch(lib, a.args, a.untried, lanes=a.lanes)
            print(json.dumps(b, indent=1, ensure_ascii=False) if a.json else '\n'.join(batch_text(b)))
            return 0
        if a.command == 'verdict':
            if len(a.args) != 2 or not re.fullmatch(r'[0-9]+(,[0-9]+)*', a.steps or ''):
                raise MacroError('verdict NAME JUDGE_OUTPUT --steps N[,N]')
            ok, lines = verdict([int(x) for x in a.steps.split(',')], Path(a.args[1]).read_text(encoding='utf-8'))
            print('\n'.join(lines))
            return 0 if ok else 1
        if a.command == 'sweep':
            if a.args[:1] == ['list'] and len(a.args) == 1:
                sweep = lib.sweep() or {}
                bad = sweep_problems(lib, lib.sweep(), lib.row_stages(), lib.coverage)
                for r in sweep.get('rows') or []:
                    print('ROW %-22s %s\n    place %s\n    proof %s' % (r.get('row'), r.get('macro'), r.get('place'),
                                                                     '\n          '.join(r.get('proof') or [])))
                for r in sweep.get('left') or []:
                    print('LEFT %-21s %s' % (r.get('row'), r.get('why')))
                for line in bad:
                    print('REFUSED ' + line)
                print('sweep: %d rows, %d left, %s' % (len(sweep.get('rows') or []), len(sweep.get('left') or []),
                                                       '%d refusals' % len(bad) if bad else 'ok'))
                return 1 if bad else 0
            if a.args[:1] == ['verdict'] and len(a.args) == 3:
                seen, lines = sweep_verdict(lib, a.args[1], a.args[2])
                print('\n'.join(lines))
                return 0 if seen else 1
            raise MacroError('sweep list | sweep verdict NAME RUN_FOLDER')
        if a.command == 'try':
            if len(a.args) != 2 or not (a.version and a.commit):
                raise MacroError('try NAME RUN_FOLDER --version V --commit SHA [--date YYYY-MM-DD]')
            print('\n'.join(record_try(lib, a.args[0], a.args[1], a.version, a.commit, a.date)))
            return 0
        if a.command == 'untried':
            if len(a.args) != 1:
                raise MacroError('untried QUEST|NAME [--json] (QUEST: a quest row such as quest-main; NAME: an entry)')
            rows, bad = ledger(lib)
            if bad:
                raise MacroError('%s is refused:\n  %s' % (TRIES, '\n  '.join(bad)))
            todo = untried(lib, rows, a.args[0])
            if a.json:
                print(json.dumps(todo, indent=1, ensure_ascii=False))
                return 0
            for u in todo:
                print('UNTRIED %s%s, topic "%s"%s: %s%s\n    guided: %s\n    run:    %s\n    listed by %s' % (
                    u['speaker'], ' (reference %s)' % u['ref'] if u['ref'] else '', u['topic'],
                    ', after ' + ' '.join(u['after']) if u['after'] else '', u['choice'],
                    ' "%s"' % u['label'] if u['label'] else '', ' '.join(u['steps']), u['command'],
                    try_name(u['listed_by'])))
            print('untried %s: %d branches a run listed and no try took' % (a.args[0], len(todo)))
            return 0
        if a.command == 'review':
            if len(a.args) != 2 or not (a.by and a.saw is not None and a.read):
                raise MacroError('review NAME RUN --by ROLE --saw "what was seen" --read FILE [FILE ...] [--try SEAL]')
            print('\n'.join(record_review(lib, a.args[0], a.args[1], a.by, a.saw, a.read, a.seal)))
            return 0
        if a.command == 'approve':
            if len(a.args) != 2 or not (a.date and a.version and a.what is not None):
                raise MacroError('approve NAME RUN --date YYYY-MM-DD --version V --what "what was approved" '
                                 '[--try SEAL]')
            print('\n'.join(record_approval(lib, a.args[0], a.args[1], a.date, a.version, a.what, a.seal)))
            return 0
        if a.command == 'level':
            if len(a.args) != 1:
                raise MacroError('level NAME|claim:ID [--json]')
            rows, bad = ledger(lib)
            reviews, approvals, bad2 = proof_records(lib, rows)
            for line in bad + bad2:
                print('REFUSED ' + line)
            lv = proof_level(lib, a.args[0], rows, (reviews, approvals))
            if a.json:
                print(json.dumps(lv, indent=1, ensure_ascii=False))
            else:
                print('LEVEL %s%s: %s' % (a.args[0], ' (entry %s)' % lv['entry'] if lv.get('claim') and lv['entry']
                                          else '', proof_text(lv)))
                if lv.get('review'):
                    print('  review: a %s, %s %s UTC: %s (read %s)' % (
                        lv['review']['by'], lv['review']['date'], lv['review']['time'], lv['review']['saw'],
                        ', '.join(lv['review']['read'])))
                if lv.get('approval'):
                    print('  approval: the maintainer, %s in %s: %s' % (lv['approval']['date'],
                                                                         lv['approval']['version'],
                                                                         lv['approval']['what']))
                if lv.get('why'):
                    print('  no entry yet: %s' % lv['why'])
            return 0
        if a.command == 'record':
            raise MacroError('the last-pass row is written by try after a PASS, read from the run folder (one route): '
                             'try NAME RUN_FOLDER --version V --commit SHA')
        if a.command == 'import':
            if len(a.args) != 1:
                raise MacroError('import FILE [--type T] [--name NAME] [--feature F] [--replace] (FILE: a game folder\'s '
                                 'awdbg/NAME.awdbg the recorder wrote, its NAME.awr beside it)')
            print('\n'.join(import_recorded(lib, a.args[0], a.type, a.name, a.feature, a.replace)))
            return 0
    except MacroError as err:
        print('macro library: %s' % err)
        return 2
    return 2


if __name__ == '__main__':
    sys.exit(main())
