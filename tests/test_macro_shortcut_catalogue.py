# SPDX-License-Identifier: GPL-3.0-only
"""The macro checker's shortcut rules against the dbg catalogue (MACRO-SHORTCUT-RULE-MISSES-DBG-KILL-76).

tools/macro_library.py SHORTCUT_RULES finds, in a console line, the debug shortcuts that stand in for the player; a quest
run that ran one is INTERVENED, never a played pass (tools/quest_ladder.py), and an entry must declare each one it runs.
Up to v0.0.76-dev1 the kill rule knew only the original's kill (->kill, kill), so a step `dbg kill 297846` was no
shortcut at all. This walks config/debug-commands.txt: every row is listed below with its class, either a shortcut kind
of macro_library.SHORTCUTS, which the rules must find in both forms the console takes (the dbg words, and the command
the row's route runs as typed straight: engine/aga/src/aw_console.c route_format), or one word why it is none, in which
case the rules must find nothing in its bare forms. A new catalogue row fails here until it is classed."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

import console_commands_doc  # noqa: E402
import macro_library as ml  # noqa: E402

# the words a row judged none is classed by: one word each, and what it means
REASONS = {
    'read': 'reports or lists only; nothing in the game changes',
    'display': 'what is drawn or shown: the view, the camera, the look, the interface, a preview, a show where he stands',
    'audio': 'what is heard',
    'setting': 'an option of the game or of the debug tools; it stands in for nothing the player does',
    'played': "the player's own keys and windows, or a walk, an aim or a fight by them (dbg repair: the repair "
              "window of a tool carried, each try spending one of its uses as the window's own Enter does)",
    'rules': "the game's own rules run without their window, its refusals kept (a rest, a wait)",
    'record': 'a log, a picture, a measurement, a recording or the trace of the game written out',
    'script': 'runs other lines, each classed by itself',
    'save': 'a save made (the load of one the entry did not make is checkpoint)',
    'newgame': "the game's own New Game reset",
    'test': 'a test aid that stands in for nothing the player does',
    'unkinded': 'read-only by a reason its line in UNCLASSED shows; nothing that stands in for the player is '
                'unkinded (the default is a shortcut, state-set where no other kind fits)',
}

# every row of config/debug-commands.txt by its words: its shortcut kind, or the reason it is none
ROWS = {
    # PLAYTESTING
    'additem': 'give-items', 'animkit': 'display', 'arena': 'teleport', 'arenapit': 'teleport',
    'arenatest': 'teleport', 'autodialogue': 'force-target', 'autoheal': 'played', 'autorest': 'rules',
    'aw charplane': 'teleport',
    'aw hors': 'character-preset', 'aw nerevarine': 'character-preset', 'barter': 'played', 'batch': 'script',
    'battlearena': 'teleport', 'bench': 'record', 'cast': 'display', 'cast casting': 'setting', 'cast now': 'force-cast',
    'cast ready': 'played', 'cast spell': 'force-cast', 'cast start': 'read', 'cast strike': 'force-cast',
    'census legacy': 'setting', 'census type': 'setting', 'characterchange': 'character-preset',
    'choosecompanion': 'state-set', 'combat': 'calm', 'combat hit': 'test', 'combat melee': 'setting',
    'combat ways': 'setting',
    'combattest': 'teleport', 'companion': 'state-set', 'companiontest': 'state-set', 'completegamerestart': 'newgame',
    'condition': 'state-set', 'consume': 'consume', 'creatures': 'calm', 'cycleitems': 'teleport',
    'daycycle gallery': 'display', 'dbattack': 'state-set', 'dbgtorch': 'give-items', 'debugtorch': 'give-items',
    'demowind': 'display', 'despawn': 'kill', 'difficulty': 'setting', 'duel': 'played', 'fightallhostiles': 'played', 'focus': 'read',
    'gallery': 'teleport', 'gear': 'give-items', 'give': 'give-items', 'give coin': 'give-items',
    'give dbgtorch': 'give-items', 'give debugtorch': 'give-items', 'give money': 'give-items',
    'give rich': 'give-items', 'give spell': 'give-items', 'give weapons': 'give-items', 'goto': 'waypoint',
    'goto roads': 'setting', 'goto waypoint': 'waypoint', 'writemap': 'record',
    'gym': 'teleport', 'gym cast': 'gym-workout', 'gym fall': 'gym-workout', 'gym jump': 'gym-workout',
    'gym menu': 'gym-workout', 'gym ring': 'gym-workout', 'gym run': 'gym-workout', 'gym shoot': 'gym-workout',
    'gym spar': 'gym-workout', 'gym spawn': 'gym-workout', 'gym stop': 'gym-workout', 'halloween': 'display',
    'halloweenbench': 'record', 'halloweentest': 'display', 'hosterror': 'fault-inject', 'interact': 'waypoint',
    'inventory equip': 'played', 'inventory grant': 'give-items', 'inventory keys': 'read', 'inventory repair': 'played',
    'inventory use': 'played', 'kill': 'kill', 'landing': 'read', 'lane': 'setting', 'levelup': 'set-stats',
    'lightgallery': 'display', 'lighttest': 'teleport', 'loadfail': 'fault-inject', 'loadgame': 'checkpoint',
    'loadtrace': 'record', 'magic select': 'played', 'maxstat': 'set-stats', 'maxstats': 'set-stats',
    'memcensus': 'read', 'mempurge': 'fault-inject', 'modelgallery': 'teleport', 'netstat': 'read',
    'nightgallery': 'display', 'npcaim': 'setting', 'npcattack': 'played', 'npcgallery': 'teleport',
    'npcloot': 'played', 'oldplaces': 'setting', 'opening dock': 'setting', 'pickcompanion': 'state-set', 'plantpick': 'setting',
    'printinventory': 'read', 'printstats': 'read',
    'playground': 'teleport', 'quest': 'journal-set', 'quests': 'journal-set', 'quickchar': 'character-preset',
    'quickload': 'checkpoint', 'quicksave': 'save', 'race': 'character-preset', 'reader': 'played',
    'ready': 'played', 'readycombat': 'played', 'readymagic': 'played', 'recorder': 'record', 'route': 'waypoint', 'repair': 'played',
    'rest': 'rules', 'restartgame': 'newgame', 'restore stats': 'set-stats', 'restorestats': 'set-stats',
    'newgame': 'newgame', 'backtomainmenu': 'newgame', 'mainmenu': 'newgame',
    'savecheck': 'read', 'savegame': 'save', 'script': 'script', 'scriptmenu': 'script', 'scripts': 'script',
    'set playerrace': 'character-preset',
    'set race': 'character-preset', 'setattr': 'set-stats', 'setattribute': 'set-stats', 'setlevel': 'set-stats',
    'setlvl': 'set-stats', 'settattr': 'set-stats', 'shroompicker': 'teleport', 'shroomtracker': 'read',
    'skill progress': 'set-stats', 'smite': 'kill-hostiles', 'soulgem': 'give-items', 'spawn': 'state-set',
    'stats restore': 'set-stats',
    'stucktest': 'test', 'torch': 'give-items', 'torchgallery': 'teleport', 'torchtest': 'teleport',
    'tpscene': 'teleport', 'travel': 'played', 'travelend': 'setting', 'ver': 'read', 'version': 'read',
    'wait': 'rules',
    'weapon': 'give-items', 'werewolf': 'state-set',
    # AUDIO
    'areasounds': 'audio', 'clicksound': 'audio', 'door sounds': 'audio', 'footsteps': 'audio', 'music': 'audio',
    'music custom': 'audio', 'mwscript': 'force-cast', 'mwscript global': 'read', 'mwscript result': 'state-set',
    'mwscript stats': 'read', 'mwscript status': 'read', 'ost play': 'audio', 'prompteffects': 'audio', 'sound': 'audio',
    'soundlog': 'record',
    # VIDEO
    'ashfall': 'display', 'atmos': 'display', 'atmos status': 'read', 'blizzardlook': 'display',
    'cache peek': 'display', 'cam': 'teleport', 'cam fight': 'display', 'cam pan': 'display', 'cam track': 'display',
    'camera': 'display', 'camera fpview': 'display', 'camera hands': 'display', 'camera held': 'read',
    'camera parts': 'display', 'camera swings': 'record', 'campfires': 'display', 'crosshair': 'display',
    'crosshairs': 'display',
    'cull': 'display', 'cursortype': 'display', 'curtain': 'display', 'cut groups': 'display',
    'draw distance': 'display', 'drawdistance': 'display', 'edge hint': 'display', 'facetrack': 'teleport',
    'flame pixels': 'display', 'fog': 'display', 'fog auto': 'display', 'fog distance': 'display',
    'fog indoors': 'display', 'fog large rooms': 'display', 'fog location': 'display', 'fog region trial': 'display',
    'fog room density': 'display', 'fog room floor': 'display', 'fog rows': 'display', 'fog rule': 'display',
    'foglocation': 'display', 'ghostfence': 'display', 'glow': 'display', 'glow draw': 'display',
    'glow range': 'display', 'killhud': 'display', 'land fill': 'display', 'land method': 'display',
    'landfill': 'display', 'magicfx': 'display', 'noclipbob': 'display', 'noclipwobble': 'display', 'oil': 'display',
    'pan cam': 'display', 'photomode': 'display', 'photomode ui': 'display', 'playvid': 'display',
    'playvideo': 'display', 'pov': 'display', 'puff width': 'display', 'rainlook': 'display', 'render order': 'display',
    'seethrough': 'display', 'seethroughplaced': 'display', 'setpov': 'display', 'span skip': 'display',
    'stormsprites': 'display', 'stormsprites count': 'display', 'thirdperson': 'display', 'treecrowns': 'display',
    'vanitycam': 'display', 'vanitycamera': 'display', 'videoplay': 'display', 'vidplay': 'display',
    'view reject': 'display',
    # WORLD / TRAVEL
    'aim': 'force-target', 'breath': 'read', 'dbgmap': 'display', 'door': 'unlock', 'door roulette': 'teleport',
    'doorlocks': 'unlock', 'god': 'god', 'godmode': 'god', 'jump': 'played', 'levitate': 'force-cast',
    'map compass': 'display', 'map format': 'display', 'map lava': 'display', 'map marker': 'display',
    'map markers max': 'display', 'map picture': 'display', 'map tp': 'teleport', 'maptype': 'display',
    'mark': 'mark-recall', 'noburden': 'state-set', 'noclip': 'noclip', 'noclip use': 'display',
    'noweight': 'state-set', 'recall': 'mark-recall', 'recover': 'teleport', 'reset location': 'teleport',
    'scene': 'teleport', 'scene change': 'teleport', 'superspeed': 'set-stats', 'tp': 'teleport', 'tp id': 'teleport',
    'tp map': 'teleport', 'tp menu': 'teleport', 'unburdened': 'state-set', 'unstuck': 'teleport', 'vanish': 'vanish',
    'vanish photo': 'vanish', 'view': 'noclip', 'worldbounds': 'state-set',
    # SKY / LIGHTING
    '24hrcycle': 'time-set', 'cloudcontrol': 'display', 'clouds': 'display', 'cloudtype': 'display', 'date': 'read',
    'dayclouds': 'display', 'daynight': 'time-set', 'daynightcycle': 'time-set', 'daytimecycle': 'time-set',
    'emissive': 'display', 'exterior luma': 'display', 'guardtorch': 'display', 'headlamp': 'display',
    'hlamp': 'display', 'horizon veil': 'display', 'indoor luma': 'display', 'interior luma': 'display',
    'interiorluma': 'display', 'lamp lights': 'display', 'lamps': 'read', 'light hue': 'display', 'luma': 'read',
    'luma exterior': 'display', 'luma indoor': 'display', 'luma interior': 'display', 'luma outdoor': 'display',
    'night light': 'display', 'night tint': 'display', 'night windows': 'display', 'nightclouds': 'display',
    'nightsky': 'display', 'nightskymode': 'display', 'outdoorlantern': 'display', 'palette set': 'read',
    'palette sets': 'display', 'red tint floor': 'display', 'set time': 'time-set', 'settime': 'time-set',
    'sky': 'display', 'skyhaze': 'display', 'skyline fill': 'display', 'skylinefill': 'display', 'skyspeed': 'display',
    'skytype': 'display', 'starsky': 'display', 'startwinkle': 'display', 'sun': 'display', 'time': 'time-set',
    'timeofday': 'time-set', 'torch flame': 'display', 'torch radius': 'display', 'torch strength': 'display',
    'warm light': 'display', 'weather': 'state-set',
    # UI / CONSOLE
    'console bg color': 'display', 'console font': 'display', 'effects': 'read', 'effects bound': 'setting',
    'font': 'display', 'help': 'read', 'help find': 'read', 'help here': 'read', 'help index': 'read',
    'help type': 'setting', 'help win': 'read', 'help window': 'read', 'hudeffects': 'display',
    'journal': 'played',   # the journal book as its key opens it; topic NAME reads a page only
    'mw help': 'read',
    'mw target': 'setting', 'ui dialogue': 'display', 'ui font': 'display', 'ui ink': 'display',
    'ui invstyle': 'display', 'ui journalbuttons': 'display', 'ui labels': 'display', 'ui layout': 'display', 'ui loadingbar': 'display',
    'ui namelabels': 'display', 'ui palette': 'read', 'ui paused': 'display', 'ui preview': 'display',
    'ui readingfont': 'display', 'ui targetnames': 'display', 'ui targetplace': 'display', 'ui textbox': 'display', 'ui titlemenu': 'display',
    'ui topiccolours': 'display',
    # INPUT
    'charactermenu': 'played', 'dialrows': 'read', 'input trace': 'record', 'inputtrace': 'record', 'invrows': 'read',
    'menudelay': 'setting', 'pointer': 'played', 'screen': 'read', 'sensitivity': 'setting', 'watchpace': 'setting',
    'exitmenu': 'played', 'menu pick': 'played', 'menurows': 'read',
    'sendkey': 'played', 'sendkeycombo': 'played', 'sendkeys': 'played', 'sendmouse': 'played',
    # DIAGNOSTICS
    'actorclip': 'setting', 'actorstate': 'read', 'all': 'display', 'blockers': 'read', 'cell': 'read',
    'compass': 'display', 'consolelog': 'setting', 'consoleout': 'setting', 'consolestream': 'setting',
    'coords': 'display', 'creaturebox': 'setting', 'dimensions': 'read', 'drawlist': 'record', 'edicts': 'read', 'ent': 'read',
    'events': 'record', 'eyeheight': 'display', 'fps': 'display', 'fpu': 'read', 'fpucount': 'read', 'gold': 'read',
    'hands': 'read', 'heap': 'read', 'hud': 'display', 'hud type': 'display', 'logs live': 'record',
    'logtofile': 'record', 'npcfloors': 'read', 'npclod': 'display', 'npcs': 'force-target', 'overlay': 'display',
    'playstate': 'read',
    'pos': 'read', 'pose16': 'display', 'probe': 'read', 'quietconsole': 'setting', 'rcount': 'read',
    'rigidhead': 'display', 'save status': 'read', 'savelogs': 'record', 'screenshot': 'record', 'sealevel': 'display',
    'serial': 'setting', 'serial poll': 'setting',
    'show fps': 'display', 'showram': 'display', 'speech': 'read', 'status': 'read', 'sweep': 'read',
    'transactionlog': 'record', 'verbose': 'setting',
}

T, G, N, V, W = {'teleport'}, {'god'}, {'noclip'}, {'vanish'}, {'waypoint'}
GI, SS, CP, FC, FT = {'give-items'}, {'set-stats'}, {'character-preset'}, {'force-cast'}, {'force-target'}
K, MR, TS, CK, FI, U = {'kill'}, {'mark-recall'}, {'time-set'}, {'checkpoint'}, {'fault-inject'}, {'unlock'}
SET, CE, KH = {'state-set'}, {'console-equip'}, {'kill-hostiles'}
NONE = set()

# each classed row's lines: (console line, the shortcuts the rules must find in it), its dbg words and the command its
# route runs as typed straight (engine/aga/src/aw_console.c route_format adds the row's words where it names them),
# and the words of the row that stand in for nothing
LINES = {
    'additem': [('dbg additem gold_001 5', GI), ('aw_inventory give gold_001 5', GI)],
    'arena': [('dbg arena', T), ('aw_arenapit', T), ('dbg arena list', NONE)],
    'arenapit': [('dbg arenapit next', T), ('aw_arenapit next', T)],
    'arenatest': [('dbg arenatest', T), ('aw_arenapit', T)],
    'autodialogue': [('dbg autodialogue id fargoth', W | FT), ('aw_autodialogue id fargoth', W | FT),
                     ('dbg autodialogue id fargoth tp', W | FT | T),
                     ('dbg autodialogue guided topic:background', NONE)],
    'aw charplane': [('dbg aw charplane 3', T), ('aw_charplane 3', T)],
    'aw hors': [('dbg aw hors', CP), ('aw_debug_hors', CP)],
    'aw nerevarine': [('dbg aw nerevarine', CP), ('aw_debug_nerevarine', CP)],
    'battlearena': [('dbg battlearena', T), ('aw_arenapit', T)],
    'cast now': [('dbg cast now', FC), ('aw_magicfx now', FC)],
    'cast spell': [('dbg cast spell 2', FC), ('aw_magicfx spell 2', FC), ('dbg cast spell list', NONE),
                   ('dbg cast spell', NONE), ('aw_magicfx spell list', NONE)],
    'cast strike': [('dbg cast strike', FC), ('aw_magicfx strike', FC)],
    'characterchange': [('dbg characterchange', CP), ('aw_quickchar appearance', CP)],
    'combat': [('dbg combat calm', {'calm'}), ('dbg combat off', {'calm'}), ('aw_combat_cmd off', {'calm'}),
               ('aw_combat_cmd calm', {'calm'}), ('dbg combat readout', NONE), ('dbg combat on', NONE)],
    'combattest': [('dbg combattest', T), ('aw_combattest gallery', T)],
    'consume': [('dbg consume p_restore_health_s', {'consume'}), ('aw_consume p_restore_health_s', {'consume'})],
    'creatures': [('dbg creatures off', {'calm'}), ('dbg creatures', {'calm'}),
                  ('chim actors creatures off', {'calm'}), ('dbg creatures on', NONE), ('dbg creatures near', NONE),
                  ('chim actors creatures near 2048', NONE)],
    # each item the hands can hold that he lacks given as a test grant and equipped without the inventory window
    # (aw_cycleitems.c hold), here where he stands, else in the light test corridor
    'cycleitems': [('dbg cycleitems', T | GI | CE), ('dbg cycleitems start 3', T | GI | CE),
                   ('aw_cycleitems kind weapon', T | GI | CE), ('dbg cycleitems here', GI | CE),
                   ('aw_cycleitems here', GI | CE), ('dbg cycleitems status', NONE), ('dbg cycleitems stop', NONE)],
    'choosecompanion': [('dbg choosecompanion', SET), ('aw_pickcompanion', SET)],
    'companion': [('dbg companion pick', SET), ('dbg companion test', SET), ('dbg companion choose', SET),
                  ('dbg companion off', SET), ('aw_companion test', SET), ('dbg companion', NONE),
                  ('dbg companion distance 128', NONE), ('dbg companion mimic speed off', NONE)],
    'companiontest': [('dbg companiontest on', SET), ('dbg companiontest off', SET), ('aw_companiontest on', SET),
                      ('dbg companiontest', NONE)],
    'condition': [('dbg condition weapon 50', SET), ('dbg condition "iron_cuirass" 40', SET),
                  ('aw_inventory condition weapon 50', SET), ('dbg condition weapon', NONE), ('dbg condition', NONE)],
    'dbattack': [('dbg dbattack', SET), ('aw_dbattack', SET)],
    'pickcompanion': [('dbg pickcompanion', SET), ('aw_pickcompanion', SET)],
    'spawn': [('dbg spawn mudcrab', SET), ('dbg spawn', SET), ('chim actors spawn mudcrab', SET)],
    'werewolf': [('dbg werewolf on', SET), ('dbg werewolf off', SET), ('aw_mwscript_status werewolf on', SET),
                 ('dbg werewolf', NONE)],
    'mwscript result': [('dbg mwscript result "background" fargoth', SET),
                        ('aw_mwscript_status result "background" fargoth 2', SET)],
    'noburden': [('dbg noburden on', SET), ('dbg noburden', SET), ('aw_inventory noburden', SET),
                 ('dbg noburden off', NONE)],
    'noweight': [('dbg noweight', SET), ('aw_inventory noburden on', SET)],
    'unburdened': [('dbg unburdened', SET), ('dbg unburdened 1', SET), ('aw_inventory noburden true', SET)],
    'worldbounds': [('dbg worldbounds off', SET), ('dbg worldbounds', SET), ('aw_worldbounds off', SET),
                    ('dbg worldbounds on', NONE)],
    'weather': [('dbg weather rain', SET), ('dbg weather off', SET), ('aw_weather_set blizzard', SET),
                ('dbg weather', NONE), ('dbg weather auto', NONE), ('dbg weather reset', NONE),
                ('dbg weather look off', NONE), ('dbg weather sounds on', NONE), ('dbg weather skyonly', NONE)],
    'dbgtorch': [('dbg dbgtorch', GI), ('aw_inventory give debugtorch', GI)],
    'debugtorch': [('dbg debugtorch', GI), ('aw_inventory give debugtorch', GI)],
    'despawn': [('dbg despawn', K), ('chim actors despawnpick', K), ('dbg despawn all', NONE),
                ('chim actors despawn all', NONE)],
    'gallery': [('dbg gallery fargoth', T), ('aw_charplane fargoth', T)],
    'gear': [('dbg gear', GI), ('aw_inventory box gear', GI)],
    'give': [('dbg give gold_001 100', GI), ('aw_inventory give gold_001 100', GI)],
    'give coin': [('dbg give coin 50', GI), ('aw_inventory give money 50', GI)],
    'give dbgtorch': [('dbg give dbgtorch', GI), ('aw_inventory give debugtorch', GI)],
    'give debugtorch': [('dbg give debugtorch', GI), ('aw_inventory give debugtorch', GI)],
    'give money': [('dbg give money 1000', GI), ('aw_inventory give money 1000', GI)],
    'give rich': [('dbg give rich', GI), ('aw_inventory give money', GI)],
    'give spell': [('dbg give spell fireball', GI), ('aw_inventory give spell fireball', GI)],
    'give weapons': [('dbg give weapons', GI), ('aw_inventory give weapons', GI)],
    'goto': [('dbg goto fargoth', W), ('aw_goto fargoth', W), ('dbg goto ref 2098595 tp', W | T),
             ('aw_goto ref 2098595 tp', W | T), ('dbg goto status', NONE), ('dbg goto stop', NONE)],
    'goto waypoint': [('dbg goto waypoint a_to_b run path', W), ('aw_goto waypoint a_to_b', W),
                      ('dbg goto waypoint r001 from 3 resume', W), ('dbg goto waypoint list', NONE),
                      ('aw_goto waypoint list', NONE),
                      # WAYPOINT-LIST-CONSOLE-OVERFLOW-77: a page and the words to look for still only read
                      ('dbg goto waypoint list 2', NONE), ('dbg goto waypoint list balmora', NONE),
                      ('dbg goto waypoint list seyda neen 2', NONE), ('aw_goto waypoint list ashlands 3', NONE),
                      ('dbg goto waypoint lister', W)],
    'gym': [('dbg gym', T), ('dbg gym leave', T), ('aw_gym', T), ('aw_gym leave', T), ('dbg gym report', NONE),
            ('aw_gym status', NONE)],
    'gym cast': [('dbg gym cast 5', {'gym-workout'}), ('aw_gym cast 5', {'gym-workout'})],
    'gym fall': [('dbg gym fall 3', {'gym-workout'}), ('aw_gym fall 3', {'gym-workout'})],
    'gym jump': [('dbg gym jump 10', {'gym-workout'}), ('aw_gym jump 10', {'gym-workout'})],
    'gym menu': [('dbg gym menu', {'gym-workout'}), ('aw_gym menu', {'gym-workout'})],
    'gym ring': [('dbg gym ring strike 5', {'gym-workout'}), ('aw_gym ring strike 5', {'gym-workout'})],
    'gym run': [('dbg gym run 2', {'gym-workout'}), ('aw_gym run 2', {'gym-workout'})],
    'gym shoot': [('dbg gym shoot 5 bow', {'gym-workout'}), ('aw_gym shoot 5 bow', {'gym-workout'})],
    'gym spar': [('dbg gym spar mudcrab 30', {'gym-workout'}), ('aw_gym spar mudcrab 30', {'gym-workout'})],
    'gym spawn': [('dbg gym spawn mudcrab', {'gym-workout'}), ('aw_gym spawn mudcrab', {'gym-workout'})],
    'gym stop': [('dbg gym stop', {'gym-workout'}), ('aw_gym stop', {'gym-workout'})],
    'hosterror': [('dbg hosterror script', FI), ('aw_host_error script', FI)],
    'route': [('dbg route play gymlane', W), ('aw_route play gymlane', W), ('dbg route play gymlane run path', W),
              ('dbg route record gymlane', NONE), ('dbg route stop', NONE), ('dbg route list', NONE),
              ('dbg route status', NONE)],
    'interact': [('dbg interact fargoth', W), ('aw_goto_use fargoth', W), ('dbg interact ref 2098595 tp', W | T),
                 ('dbg interact status', NONE)],
    'inventory grant': [('dbg inventory grant "gold_001" 5', GI), ('aw_inventory grant "gold_001" 5', GI)],
    'kill': [('dbg kill 297846', K), ('dbg kill', K), ('dbg kill crime', K), ('chim actors kill 297846', K),
             ('chim actors killpick', K), ('chim actors killpick crime', K)],
    'levelup': [('dbg levelup use longblade 10', SS), ('dbg levelup raise acrobatics 2', SS),
                ('dbg levelup book bookskill_acrobatics1', SS), ('aw_levelup raise acrobatics 2', SS),
                ('dbg levelup rest 8', TS), ('aw_levelup rest 8', TS), ('dbg levelup', NONE),
                ('dbg levelup check', NONE), ('dbg levelup bed 57329', NONE), ('dbg levelup read 128960', NONE)],
    'lighttest': [('dbg lighttest', T), ('aw_lighttest 1', T)],
    'loadfail': [('dbg loadfail 1', FI), ('aw_load_fail 1', FI)],
    'loadgame': [('dbg loadgame 2', CK), ('aw_loadgame 2', CK), ('dbg loadgame file run1', CK),
                 ('dbg loadgame', NONE)],
    'maxstat': [('dbg maxstat', SS), ('aw_levelup max', SS)],
    'maxstats': [('dbg maxstats', SS), ('aw_levelup max', SS)],
    'mempurge': [('dbg mempurge test', FI), ('aw_mempurge test', FI), ('dbg mempurge on', NONE)],
    'modelgallery': [('dbg modelgallery 5', T), ('aw_charplane 5', T)],
    'npcgallery': [('dbg npcgallery fargoth', T), ('aw_charplane fargoth', T)],
    'playground': [('dbg playground duel', T), ('aw_arenapit duel', T)],
    'quest': [('dbg quest a1_1_findspymaster 10', {'journal-set'}),
              ('dbg quest a1_1_findspymaster 10 quiet', {'journal-set'}),
              ('aw_mwscript_status quest a1_1_findspymaster 10', {'journal-set'}),
              ('dbg quest a2_6_incarnate', NONE), ('dbg quest list', NONE), ('dbg quest list all', NONE),
              ('dbg quest', NONE)],
    'quests': [('dbg quests ms_fargothring 100', {'journal-set'}),
               ('aw_mwscript_status quest ms_fargothring 100', {'journal-set'})],
    'quickchar': [('dbg quickchar', CP), ('aw_quickchar all', CP)],
    'quickload': [('dbg quickload', CK), ('dbg quickload 2', CK), ('aw_dbg_quickload', CK)],
    'race': [('dbg race 3 f', CP), ('aw_race 3 f', CP), ('dbg race', NONE)],
    'restore stats': [('dbg restore stats', SS), ('aw_levelup restore', SS)],
    'restorestats': [('dbg restorestats', SS), ('aw_levelup restore', SS)],
    'set playerrace': [('dbg set playerrace 2', CP), ('aw_quickchar_set playerrace 2', CP),
                       ('dbg set playerrace list', NONE)],
    'set race': [('dbg set race 2', CP), ('aw_quickchar_set playerrace 2', CP), ('dbg set race', NONE)],
    'setattr': [('dbg setattr strength 100', SS), ('aw_setattr strength 100', SS)],
    'setattribute': [('dbg setattribute strength 100', SS), ('aw_setattr strength 100', SS)],
    'setlevel': [('dbg setlevel 20', SS), ('aw_levelup setlevel 20', SS)],
    'setlvl': [('dbg setlvl 20', SS), ('aw_levelup setlevel 20', SS)],
    'settattr': [('dbg settattr strength 100', SS), ('aw_setattr strength 100', SS)],
    'shroompicker': [('dbg shroompicker 3', T), ('dbg shroompicker', T), ('aw_shroompicker 3', T),
                     ('dbg shroompicker list', NONE)],
    'skill progress': [('dbg skill progress raise acrobatics', SS), ('aw_levelup raise acrobatics', SS),
                       ('dbg skill progress', NONE)],
    # ROUTE-WALK-DEBUG-ASSIST-77: on kills every actor fighting the player in its radius; off, status and alone read
    'smite': [('dbg smite on', KH), ('dbg smite on 1024', KH), ('aw_smite on', KH), ('aw_smite on 512', KH),
              ('dbg smite', NONE), ('dbg smite off', NONE), ('dbg smite status', NONE), ('aw_smite off', NONE)],
    'soulgem': [('dbg soulgem grand "golden saint"', GI), ('aw_inventory soulgem give grand "golden saint"', GI),
                ('dbg soulgem list', NONE), ('dbg soulgem', NONE)],
    'stats restore': [('dbg stats restore', SS), ('aw_levelup restore', SS)],
    'torch': [('dbg torch', GI), ('aw_inventory give debugtorch', GI)],
    'torchgallery': [('dbg torchgallery', T), ('aw_torchtest npc fargoth', T)],
    'torchtest': [('dbg torchtest', T), ('aw_torchtest', T)],
    'tpscene': [('dbg tpscene dock', T), ('aw_tpscene dock', T), ('dbg tpscene', NONE), ('dbg tpscene list', NONE)],
    'weapon': [('dbg weapon', GI), ('aw_inventory box weapon', GI)],
    'mwscript': [('dbg mwscript summon 102 30', FC), ('aw_mwscript_status summon 102 30', FC),
                 ('dbg mwscript call setpccrimelevel 0', SS),
                 ('aw_mwscript_status call modpcfacrep 5 "fighters guild"', SS),
                 ('dbg mwscript call pcraiserank "fighters guild"', SET),
                 ('dbg mwscript call pcjoinfaction "fighters guild"', SET),
                 ('aw_mwscript_status call pcjoinfaction "fighters guild"', SET),
                 ('dbg mwscript call addtopic "latest rumors"', SET), ('dbg mwscript call aifollow', SET),
                 ('dbg mwscript call startscript 4', SET), ('dbg mwscript call globallocal 4 1', SET),
                 ('dbg mwscript call setglobal heartdestroyed 1', SS),
                 ('dbg mwscript call journal a1_1_findspymaster 10', {'journal-set'}),
                 ('dbg mwscript call getpcrank "fighters guild"', NONE),
                 ('dbg mwscript call pcexpelled "fighters guild"', NONE),
                 ('dbg mwscript call scriptrunning 4', NONE), ('dbg mwscript call globallocal 4', NONE),
                 ('dbg mwscript', NONE)],
    'cam': [('dbg cam recall bm1', T), ('aw_cam recall bm1', T), ('dbg cam mark here1', NONE),
            ('dbg cam orbit', NONE), ('dbg cam list', NONE)],
    'facetrack': [('dbg facetrack fargoth', T | V), ('aw_facetrack fargoth', T | V), ('dbg facetrack', T | V),
                  ('dbg facetrack off', NONE), ('dbg facetrack status', NONE)],
    'aim': [('dbg aim actor fargoth', FT), ('aw_aim actor fargoth', FT)],
    'door': [('dbg door', U), ('aw_hinged_door', U), ('dbg door status', NONE), ('dbg door security', NONE),
             ('dbg door pick', NONE)],
    'door roulette': [('dbg door roulette 7', T), ('aw_teleport roulette 7', T)],
    'doorlocks': [('dbg doorlocks off', U), ('dbg doorlocks', U), ('aw_hinged_door locks off', U),
                  ('dbg doorlocks on', NONE)],
    'god': [('dbg god', G), ('dbg god on', G), ('dbg god 1', G), ('aw_godmode', G), ('aw_godmode on', G), ('tgm', G),
            ('dbg god off', NONE), ('aw_godmode off', NONE)],
    'godmode': [('dbg godmode', G), ('dbg godmode on', G), ('aw_godmode on', G), ('dbg godmode off', NONE)],
    'levitate': [('dbg levitate', FC), ('dbg levitate on 20', FC), ('dbg levitate 50', FC), ('aw_levitate on', FC),
                 ('dbg levitate off', NONE), ('dbg levitate status', NONE)],
    'map tp': [('dbg map tp', T), ('aw_teleport_map', T)],
    'mark': [('dbg mark door1', MR), ('dbg mark', MR), ('aw_dbgmark door1', MR), ('dbg mark list', NONE),
             ('dbg mark spell', NONE)],
    'noclip': [('dbg noclip', N), ('dbg noclip on', N), ('noclip', N), ('tcl', N)],
    'recall': [('dbg recall 1', MR), ('dbg recall door1', MR), ('aw_dbgrecall 1', MR), ('dbg recall', NONE)],
    'recover': [('dbg recover', T), ('aw_recover', T)],
    'reset location': [('dbg reset location 0', T), ('amiwind_debug_reset_location 0', T)],
    'scene': [('dbg scene balmora', T), ('aw_scene balmora', T)],
    'scene change': [('dbg scene change', T), ('aw_scene_menu', T)],
    'superspeed': [('dbg superspeed', SS), ('dbg superspeed on', SS), ('superspeed on', SS),
                   ('dbg superspeed off', NONE), ('superspeed 0', NONE)],
    'tp': [('dbg tp balmora', T), ('aw_teleport balmora', T)],
    'tp id': [('dbg tp id fargoth', T), ('aw_tp_id fargoth', T), ('dbg tp id fargoth god', T | G),
              ('aw_tp_id fargoth vanish', T | V), ('dbg tp id ref 2098595', T)],
    'tp map': [('dbg tp map', T), ('aw_teleport_map', T)],
    'tp menu': [('dbg tp menu', T), ('aw_scene_menu', T)],
    'unstuck': [('dbg unstuck', T), ('aw_unstuck', T)],
    'vanish': [('dbg vanish', V), ('dbg vanish on', V), ('aw_godmode vanish', V), ('aw_godmode vanish on', V),
               ('dbg vanish off', NONE)],
    'vanish photo': [('dbg vanish photo', V), ('dbg vanish photo on', V), ('aw_godmode vanish photo', V),
                     ('aw_godmode vanish photo on', V), ('dbg vanish photo off', NONE)],
    'view': [('dbg view 100 200 64 90 0', N), ('aw_view 100 200 64 90 0', N), ('dbg view walk 256 -158', W),
             ('aw_view walk 256 -158', W)],
    '24hrcycle': [('dbg 24hrcycle', TS), ('dbg 24hrcycle 2', TS), ('aw_24hrcycle 2', TS), ('dbg 24hrcycle off', NONE)],
    'daynight': [('dbg daynight off', TS), ('dbg daynight', TS), ('aw_daynight_set off', TS),
                 ('dbg daynight on', NONE)],
    'daynightcycle': [('dbg daynightcycle off', TS), ('aw_daynightcycle 0', TS), ('dbg daynightcycle on', NONE)],
    'daytimecycle': [('dbg daytimecycle 1', TS), ('aw_24hrcycle 1', TS)],
    'set time': [('dbg set time 1200', TS), ('aw_set_time 1200', TS), ('dbg set time', NONE)],
    'settime': [('dbg settime night', TS), ('aw_set_time night', TS)],
    'time': [('dbg time 0600', TS), ('aw_set_time 0600', TS), ('dbg time', NONE)],
    'timeofday': [('dbg timeofday 13.5', TS), ('aw_timeofday 13.5', TS), ('dbg timeofday', NONE)],
    'npcs': [('dbg npcs talk', FT), ('dbg npcs talk fargoth', FT), ('aw_npcs talk fargoth', FT), ('dbg npcs', NONE)],
}

# lines the rules leave unclassed: only one shown read-only by its reason ("read-only: ..."); a line that stands in
# for the player is a shortcut, state-set where no other kind fits (the ruling of v0.0.76-dev1)
UNCLASSED = {}

# lines that use a placed thing by its reference and are no shortcut: each asks the use key's own reach first
# (engine/aga/src/aw_interact.c AW_InteractUseRange: the activate distance, with Telekinesis, from the eye to the
# thing's box) and is refused past it, naming the distance; the walk there is the macro's (MSQ-FULL-GAMEPLAY-NO-
# SHORTCUTS-75, v0.0.76-dev1). Their rows' help says so.
REACHED = {
    'dbg rest 8 bed 57329': 'a bed rested in from within the use reach',
    'dbg levelup bed 57329': "a bed's rest window opened from within the use reach",
    'dbg levelup read 128960': 'a placed book read from within the use reach',
}


def catalogue():
    """[(group, words, handler, help)] of the tree's config/debug-commands.txt"""
    return console_commands_doc.entries((ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8'))


def found(line):
    return ml.line_shortcuts([line])[0]


def row_of(line, words):
    """The longest catalogue row whose words begin LINE's words after dbg (None: no row)"""
    rest = line.lower().split()[1:]
    best = None
    for w in words:
        part = w.split()
        if rest[:len(part)] == part and (best is None or len(part) > len(best.split())):
            best = w
    return best


class ShortcutCatalogueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {w.lower(): h for _, w, h, _ in catalogue()}

    def test_every_catalogue_row_is_classed_here(self):
        new = sorted(set(self.rows) - set(ROWS))
        gone = sorted(set(ROWS) - set(self.rows))
        self.assertEqual(new, [], 'catalogue rows not classed in ROWS: give each a shortcut kind of '
                                  'tools/macro_library.py SHORTCUTS (and its lines in LINES) or a word of REASONS')
        self.assertEqual(gone, [], 'ROWS names rows the catalogue no longer has')

    def test_every_class_is_a_shortcut_kind_or_a_reason(self):
        for words, cls in sorted(ROWS.items()):
            self.assertTrue(cls in ml.SHORTCUTS or cls in REASONS, '%s: %s' % (words, cls))
        for kind in ml.BYPASSES:
            self.assertIn(kind, ml.SHORTCUTS)

    def test_a_classed_row_is_found_in_both_forms(self):
        """the dbg words and the command its route runs, as typed straight, each found as the row's kind"""
        for words, cls in sorted(ROWS.items()):
            if cls not in ml.SHORTCUTS:
                self.assertNotIn(words, LINES, '%s is classed %s: it has no lines to find' % (words, cls))
                continue
            lines = LINES.get(words)
            self.assertTrue(lines, '%s (%s): no lines' % (words, cls))
            handler = self.rows[words].lower()
            dbg = [l for l, want in lines if cls in want and re.match(r'dbg %s(\s|$)' % re.escape(words), l)]
            bare = [l for l, want in lines if cls in want and l.lower().split()[0] == handler]
            self.assertTrue(dbg, '%s: no dbg form found as %s' % (words, cls))
            self.assertTrue(bare, '%s: no form of its command %s found as %s' % (words, handler, cls))

    def test_each_line_is_found_as_listed(self):
        for words, lines in sorted(LINES.items()):
            for line, want in lines:
                self.assertEqual(found(line), want, '%s: %r' % (words, line))

    def test_each_dbg_line_is_filed_under_its_own_row(self):
        for words, lines in sorted(LINES.items()):
            for line, _ in lines:
                if line.startswith('dbg '):
                    self.assertEqual(row_of(line, self.rows), words, line)

    def test_a_line_typed_straight_is_a_command_of_this_tree(self):
        """the forms of LINES not typed through dbg: an engine command or setting of this tree, or a Morrowind console
        function (an ID->function form too), as the macro checker's own console tables read them"""
        engine = {n.lower() for n in console_commands_doc.registered_names(ROOT / 'engine/aga/src')}
        mw = set()
        for c in json.loads((ROOT / 'config/mwscript-console.json').read_text(encoding='utf-8'))['commands']:
            if c.get('state') in ('vm', 'alias', 'collision'):
                mw.add(c['name'].lower())
                if c.get('short'):
                    mw.add(c['short'].lower())
        for words, lines in sorted(LINES.items()):
            for line, _ in lines:
                if line.startswith('dbg '):
                    continue
                arrow = re.match(r'\s*(?:"[^"]*"|[^\s,"]+?)\s*->\s*([^\s,]+)', line)
                if arrow:
                    self.assertIn(arrow.group(1).lower(), mw, line)
                else:
                    self.assertIn(line.split()[0].lower(), engine | mw, line)

    def test_a_row_judged_none_is_not_found(self):
        """a row with a reason word: neither its dbg words alone nor its command alone is a shortcut"""
        for words, cls in sorted(ROWS.items()):
            if cls in ml.SHORTCUTS:
                continue
            self.assertEqual(found('dbg ' + words), NONE, words)
            self.assertEqual(found(self.rows[words]), NONE, '%s: %s' % (words, self.rows[words]))

    def test_the_unclassed_lines_are_listed_and_still_unclassed(self):
        for line, why in sorted(UNCLASSED.items()):
            self.assertTrue(why.startswith('read-only: ') and why[11:].strip(), line)
            words = row_of(line, self.rows)
            self.assertIsNotNone(words, line)
            self.assertIn(words, ROWS, line)
            self.assertEqual(found(line), NONE, '%s is classed now: move it into LINES' % line)
        for words, cls in sorted(ROWS.items()):
            if cls == 'unkinded':
                self.assertTrue(any(row_of(l, self.rows) == words for l in UNCLASSED), words)

    def test_a_reference_used_from_the_use_reach_is_no_shortcut(self):
        """dbg rest N bed REF, dbg levelup bed REF and read REF: no shortcut, as each is refused past the use key's
        reach (tests/test_goto_interact.py UsedFromTheUseReach holds the engine to it); their rows say so"""
        self.assertEqual(UNCLASSED, {})
        for line, why in sorted(REACHED.items()):
            self.assertTrue(why.strip(), line)
            words = row_of(line, self.rows)
            self.assertIn(words, ('rest', 'levelup'), line)
            self.assertEqual(found(line), NONE, line)
            helps = {w.lower(): h for _, w, _, h in catalogue()}
            self.assertIn('within the use reach', helps[words], words)

    def test_state_set_is_a_bypass(self):
        """the world's or the player's state set as no play sets it makes a run INTERVENED, and each of the
        ruling's lines is a shortcut; dbg repair spends the carried tool's uses in its window and is none"""
        self.assertIn('state-set', ml.BYPASSES)
        for line in ('dbg spawn mudcrab', 'dbg companion test', 'dbg companion pick', 'dbg pickcompanion',
                     'dbg choosecompanion', 'dbg companiontest on', 'dbg condition weapon 50', 'dbg dbattack',
                     'dbg mwscript result "background" fargoth', 'dbg mwscript call pcraiserank "fighters guild"',
                     'dbg mwscript call pcjoinfaction "fighters guild"', 'dbg noburden on', 'dbg noweight',
                     'dbg unburdened', 'dbg weather rain', 'dbg werewolf on', 'dbg worldbounds off',
                     'aw_world_bounds 0'):
            self.assertEqual(found(line), SET, line)
        self.assertEqual(found('dbg cycleitems here'), GI | CE)
        self.assertEqual(found('dbg repair "repair_prongs"'), NONE)
        self.assertEqual(found('aw_world_bounds 1'), NONE)

    def test_dbg_kill_is_the_kill_shortcut(self):
        """MACRO-SHORTCUT-RULE-MISSES-DBG-KILL-76: dbg kill REF, the pick mode and the crime word are kill, as the
        command they run (chim actors kill, killpick); dbg killhud is photo mode, no kill"""
        self.assertEqual(ml.line_shortcuts(['dbg kill 297846']), [K])
        self.assertEqual(ml.line_shortcuts(['dbg kill', 'dbg kill crime', 'chim actors kill 297846',
                                            'chim actors killpick', 'dbg killhud', 'dbg killhud off']),
                         [K, K, K, K, NONE, NONE])
        # the forms the rule knew before stay kill
        self.assertEqual(ml.line_shortcuts(['kill', '"fargoth"->kill']), [K, K])
        self.assertIn('kill', ml.BYPASSES)

    def test_a_load_typed_straight_is_a_checkpoint_as_its_dbg_words(self):
        """aw_dbg_quickload and aw_loadgame load as dbg quickload and dbg loadgame do; aw_dbg_quicksave and
        aw_savegame make the save a later load reads back"""
        self.assertEqual(ml.line_shortcuts(['aw_dbg_quicksave', 'aw_dbg_quickload']), [NONE, NONE])
        self.assertEqual(ml.line_shortcuts(['aw_savegame 2', 'aw_loadgame 2', 'aw_loadgame autosave1']),
                         [NONE, NONE, CK])
        self.assertEqual(ml.line_shortcuts(['aw_savegame file run1', 'dbg loadgame file run1']), [NONE, NONE])


if __name__ == '__main__':
    unittest.main()
