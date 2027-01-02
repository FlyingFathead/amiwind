#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Generate docs/AMIWIND_CONSOLE_COMMANDS.md from config/debug-commands.txt.

The catalogue is the file the engine itself reads (format AWDC1: one command per
line, GROUP|debug words|handler|help). Entries in a group that share a handler
are one command with aliases. Never edit the page by hand.

Usage:
  console_commands_doc.py render   rewrite docs/AMIWIND_CONSOLE_COMMANDS.md
  console_commands_doc.py check    fail if the page is out of date
  console_commands_doc.py sort     sort the catalogue: each group once, entries alphabetical
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOGUE = ROOT / 'config' / 'debug-commands.txt'
PAGE = ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md'
LINE_MAX = 382      # engine/aga/src/aw_console.c DEBUG_LINE 384, less the line end and its NUL


def entries(text):
    lines = text.splitlines()
    if not lines or lines[0] != 'AWDC1':
        raise ValueError('debug-commands.txt must start with AWDC1')
    out = []
    for n, line in enumerate(lines[1:], 2):
        if not line or line.startswith('#'):
            continue
        if len(line.encode('utf-8')) > LINE_MAX:
            # the engine reads a line into DEBUG_LINE bytes (aw_console.c): a longer one breaks every dbg command
            raise ValueError('line %d: %d bytes, the engine reads at most %d' % (n, len(line.encode('utf-8')), LINE_MAX))
        parts = line.split('|')
        if len(parts) != 4 or not all(p.strip() for p in parts[:3]):
            raise ValueError('line %d: expected GROUP|words|handler|help' % n)
        out.append(tuple(p.strip() for p in parts))
    return out


def sorted_text(text):
    """Canonical catalogue: header and comment lines first, then each group once
    (in order of first appearance), entries alphabetical by their words."""
    lines = text.splitlines()
    head = [lines[0]] + [l for l in lines[1:] if not l or l.startswith('#')]
    rows = [l for l in lines[1:] if l and not l.startswith('#')]
    order = []
    for l in rows:
        g = l.split('|', 1)[0].strip()
        if g not in order: order.append(g)
    rows.sort(key=lambda l: (order.index(l.split('|', 1)[0].strip()), l.split('|')[1].strip().lower()))
    return '\n'.join([h for h in head if h] + rows) + '\n'


def registered_names(source_dir):
    """Command and setting names the engine registers (Cmd_AddCommand, cvars)."""
    import re
    names = set()
    # chim/ too: "chim" is registered in chim/chim_world.c; headers too: the serial link's settings are defined in
    # aw_serial_amiga.h, included by aw_remote.c
    for f in sorted(list(Path(source_dir).rglob('*.c')) + list(Path(source_dir).rglob('*.h'))):
        t = f.read_text(encoding='latin-1')
        names.update(re.findall(r'Cmd_AddCommand\s*\(\s*"([^"]+)"', t))
        names.update(re.findall(r'cvar_t\s+\w+\s*=\s*\{\s*"([^"]+)"', t))
        names.update(re.findall(r',\s*\w+\s*=\s*\{\s*"([^"]+)"', t))
    return names


def esc(text):
    return text.replace('|', '\\|')


def page_stamp(page):
    """The page's generator-written line ("_Generated from `...` with AmiWind vX._"), or None."""
    from doc_toc import GENERATED_LINE
    match = GENERATED_LINE.search(page or '')
    return match.group(0) if match else None


def new_stamp(version=None):
    """The line a generated page carries under its title (documentation policy, 19 October 2026): its source and the
    AmiWind version of the source tree that generated it, no date (doc_toc.generated_line). It replaces the
    "Last updated" stamp this page carried until v0.0.45."""
    from doc_toc import generated_line
    return generated_line('config/debug-commands.txt', version)


# Routes that share a handler but are commands of their own: the translator (aw_console.c route_format) turns
# them into a different value of that handler (switch bits of aw_cull; the teleport command's roulette), so they are
# no aliases of it.
OWN_ROUTES = {('aw_cull', 'fog rule'), ('aw_cull', 'cut groups'), ('aw_teleport', 'door roulette'),
              # the casting words of aw_magicfx and the player-body words of aw_camera: each is a command of its own
              ('aw_magicfx', 'cast casting'), ('aw_magicfx', 'cast now'), ('aw_magicfx', 'cast ready'),
              ('aw_magicfx', 'cast spell'), ('aw_magicfx', 'cast start'), ('aw_magicfx', 'cast strike'),
              ('aw_camera', 'camera fpview'), ('aw_camera', 'camera hands'), ('aw_camera', 'camera parts'),
              # the look book's grip readout (CONFIRMED-LOOKBOOK-67): a read-only command of its own
              ('aw_camera', 'camera held'),
              # the swing's line (ATTACK-TYPE-ANIMS-62): a command of its own
              ('aw_camera', 'camera swings')}
# the inventory command's give words (DBG-GIVE-MONEY-62): commands of their own, with their aliases on their row
OWN_ROUTES |= {('aw_inventory', 'give'), ('aw_inventory', 'give money')}
ROUTE_ALIASES = {('aw_inventory', 'additem'): 'give', ('aw_inventory', 'give coin'): 'give money',
                 ('aw_inventory', 'give rich'): 'give money'}
# the levelling command's stat words (DBG-STATS-COMMANDS-62): commands of their own, their aliases on their row
OWN_ROUTES |= {('aw_levelup', 'setlvl'), ('aw_levelup', 'restorestats'), ('aw_levelup', 'maxstats')}
ROUTE_ALIASES.update({('aw_levelup', 'setlevel'): 'setlvl', ('aw_levelup', 'restore stats'): 'restorestats',
                      ('aw_levelup', 'stats restore'): 'restorestats', ('aw_levelup', 'maxstat'): 'maxstats'})
# the camera shots of the camera marks command (DBG-CAM-PAN-TRACK-68): commands of their own; dbg pan cam on the pan's row
OWN_ROUTES |= {('aw_cam', 'cam pan'), ('aw_cam', 'cam track')}
# and the fight camera (DBG-COMBAT-CAMERA-73): a command of its own beside them
OWN_ROUTES.add(('aw_cam', 'cam fight'))
ROUTE_ALIASES[('aw_cam', 'pan cam')] = 'cam pan'
# the quest debugger (DBG-QUEST-STAGES-69): the compiled scripts' command's quest words, a command of its own beside
# dbg werewolf in the same group; dbg quests on its row
OWN_ROUTES.add(('aw_mwscript_status', 'quest'))
ROUTE_ALIASES[('aw_mwscript_status', 'quests')] = 'quest'
# the test blow of the combat command (PLAYER-READY-MOVEMENT-39): aw_combat_cmd hit, a command of its own
OWN_ROUTES.add(('aw_combat_cmd', 'combat hit'))
# and its hit mode (PLAYER-MELEE-MISSES-LOW-CREATURE-73): aw_combat_cmd melee exact/cone, a command of its own
OWN_ROUTES.add(('aw_combat_cmd', 'combat melee'))
# and the fighters' ways over a room's path grid (ARCHER-WAITS-UNDER-PLAYER-79): aw_combat_cmd ways on/off
OWN_ROUTES.add(('aw_combat_cmd', 'combat ways'))
# the god command's vanish word (DBG-VANISH-72): aw_godmode vanish, a command of its own beside dbg god
OWN_ROUTES.add(('aw_godmode', 'vanish'))
# and its photo word (DBG-VANISH-PHOTO-MODE-72): aw_godmode vanish photo, vanish with photo mode, a command of its own
OWN_ROUTES.add(('aw_godmode', 'vanish photo'))
# the console stream (DEBUG-TEXT-STREAM-SWITCH-73): dbg consolestream leads its row, its other names beside it
# (dbg quietconsole is dbg consolestream silent)
OWN_ROUTES.add(('aw_consolestream_set', 'consolestream'))
ROUTE_ALIASES.update({('aw_consolestream_set', w): 'consolestream'
                      for w in ('verbose', 'consoleout', 'consolelog', 'quietconsole')})
# the help command's words (DBG-HELP-WINDOW-73): aw_console_help here / type / win, commands of their own beside dbg
# help; dbg help window on the win row
OWN_ROUTES |= {('aw_console_help', 'help here'), ('aw_console_help', 'help type'), ('aw_console_help', 'help win')}
ROUTE_ALIASES[('aw_console_help', 'help window')] = 'help win'
# the saves' outdoor places (OUTDOOR-CREATURES-REGRESSION-66): chim actors oldplaces, a command of its own beside dbg
# creatures
OWN_ROUTES.add(('chim', 'oldplaces'))
# the help window's find and topic index (HELPWIN-SEARCH-TOPICS-73): aw_console_help find / index, commands of their own
OWN_ROUTES |= {('aw_console_help', 'help find'), ('aw_console_help', 'help index')}
# the inventory command's repair and condition words (GEAR-DURABILITY-REPAIR-PLAY-73): commands of their own (before,
# dbg repair showed as an alias of dbg torch)
OWN_ROUTES |= {('aw_inventory', 'repair'), ('aw_inventory', 'condition')}
# the inventory command's soul gem words (ENCHANTING-61): dbg soulgem, a command of its own
OWN_ROUTES.add(('aw_inventory', 'soulgem'))
# the window words (DBG-WINDOW-KEYS-75): aw_winkeys use / equip / select, each a command of its own
OWN_ROUTES |= {('aw_winkeys', 'inventory use'), ('aw_winkeys', 'inventory equip'), ('aw_winkeys', 'magic select')}
# the repair word (REPAIR-ALL-WORD-75): aw_winkeys repair, every damaged piece with the carried tools, a command of
# its own
OWN_ROUTES.add(('aw_winkeys', 'inventory repair'))
# the menu's words (DBG-NEWGAME-MAINMENU-ALIASES-77): aw_winkeys exitmenu / pick / menurows, each a command of its own
OWN_ROUTES |= {('aw_winkeys', 'exitmenu'), ('aw_winkeys', 'menu pick'), ('aw_winkeys', 'menurows'),
               ('aw_winkeys', 'sendkey'), ('aw_winkeys', 'sendkeys'), ('aw_winkeys', 'sendkeycombo'),
               ('aw_winkeys', 'sendmouse')}
# and the reset commands' other names: dbg completegamerestart leads dbg newgame's row, dbg restartgame leads dbg
# backtomainmenu's and dbg mainmenu's
OWN_ROUTES |= {('aw_complete_game_restart', 'completegamerestart'), ('aw_restart_game', 'restartgame')}
ROUTE_ALIASES.update({('aw_complete_game_restart', 'newgame'): 'completegamerestart',
                      ('aw_restart_game', 'backtomainmenu'): 'restartgame',
                      ('aw_restart_game', 'mainmenu'): 'restartgame'})
# a blocked travel's end rule (NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74, v0.0.76): chim actors ambient travelend, a
# command of its own beside the other chim words
OWN_ROUTES.add(('chim', 'travelend'))
# the spawn word (SPAWNED-ACTORS-STACK-ON-ONE-SPOT-77, v0.0.77): dbg spawn places a creature or person of its own on a
# free spot in front of the player, a command of its own beside dbg creatures, with its own help on its row
OWN_ROUTES.add(('chim', 'spawn'))
# the inventory command's lists, kits and grants (DBG-GIVE-SPELL-67): dbg give spell, dbg gear, dbg weapon, dbg give
# weapons and dbg inventory grant are commands of their own (before, all five showed as aliases of dbg dbgtorch, with
# the debug torch's help); dbg torch leads the debug torch's row, its other names beside it
OWN_ROUTES |= {('aw_inventory', w) for w in ('give spell', 'gear', 'weapon', 'give weapons', 'inventory grant', 'torch')}
ROUTE_ALIASES.update({('aw_inventory', w): 'torch' for w in ('dbgtorch', 'debugtorch', 'give dbgtorch', 'give debugtorch')})


def debug_use_section():
    """The commands that set the save's debug-use mark, one row a kind (SAVE-ANCESTRY-75), from tools/save_ancestry.py
    DEBUG_USE_BITS, the host's copy of the engine's own table (engine/aga/src/aw_debuguse.c; tests/test_save_ancestry.py
    keeps the two the same)."""
    from save_ancestry import DEBUG_USE_BITS
    out = ['## The debug-use mark', '',
           'A debug command that stands in for play sets its kind in the debug-use mark, which every later save carries',
           '(how it is kept: [the debug-use mark](SAVEGAME_PLAN.md#the-debug-use-mark-v0076)). `dbg save status` shows',
           'the mark the next save carries, and `tools/save_ancestry.py inspect SAVE.aws` reads a save file\'s own. A',
           'command that only reads or shows sets nothing; New Game starts clean, and nothing in the game clears a kind.',
           'Each kind is set where its command takes effect:', '',
           '| Kind | Bit | Set by |', '| --- | --- | --- |']
    out += ['| %s | %d | %s |' % (esc(name), bit, esc(family)) for bit, (name, family) in enumerate(DEBUG_USE_BITS)]
    return out + ['']


def render(text, stamp=None):
    """The page; STAMP: its generated line (default new_stamp(): this tree's VERSION)."""
    stamp = new_stamp() if stamp is None else stamp
    groups = {}
    for group, words, handler, help_text in entries(text):
        cmds = groups.setdefault(group, {})
        main = ROUTE_ALIASES.get((handler, words), words)
        key = (handler, main) if (handler, main) in OWN_ROUTES else handler
        cmd = cmds.setdefault(key, {'words': [], 'help': help_text})
        if main != words or (handler, main) not in OWN_ROUTES:
            cmd['words'].append(words)
        else:   # an own route's main words lead its row with its own help, whatever alias came first
            cmd['words'].insert(0, words)
            cmd['help'] = help_text
    out = ['# AmiWind console commands', ''] + ([stamp, ''] if stamp else []) + [
           'Open the console with F10 or the backquote key and type',
           'a command, for example `dbg headlamp on`. This page is generated from',
           '`config/debug-commands.txt`, the catalogue the game itself reads, by',
           '`tools/console_commands_doc.py`; do not edit it by hand.', '',
           'At start-up, on every map load and with the `version` command the console shows the',
           'game and CHIM versions, the AmiQuake version and where help is (on a map load the',
           'AmiQuake line ends with `SERVER (<game code CRC>)`):', '',
           '```text', 'AmiWind v<version> / CHIM v<CHIM version>', 'AmiQuake: VERSION 1.09',
           'Type: "dbg help" for help.', '```', '',
           '`dbg` and `dbg help` open the help window: every command below in its group, the command in one',
           'colour and what it does in another; the arrow keys, the mouse wheel and Page Up / Page Down (Shift and',
           'an arrow key) scroll it, Home and End jump to its ends, in either console editing mode;',
           'the grey line under the list says what the keys do. F opens a find line at the top of the list: what you',
           'type narrows it to the commands whose words or text hold it (letters and digits, any case, as the place',
           'search of `dbg tp`), Backspace widens it again, Enter or a click on a row keeps it, and Esc clears it (the',
           'whole list again, at the row you clicked); with no find, Esc closes the window and the console is there',
           'again. I shows the topic index, the groups as a list: the arrow keys, the wheel or the mouse pick one, and',
           'Enter or a click opens the whole list at that group (Esc goes back to the list). A click plays the menus\'',
           'click sound. `dbg help find <words>` opens the window with the find filled, `dbg help index` at the index.',
           '`dbg help <word>` shows the commands that start with',
           'the word, or the whole list at the group it names (`dbg help audio`). `dbg help type 1` lists the',
           'commands in the console instead (`dbg help type 2`, the default, brings the window back; the choice',
           'is saved); `dbg help here` lists them in the console once and `dbg help win` opens the window once.',
           'Scripts and the remote console get the list in the console, unless they ask for the window.', '',
           'Long listings in the console are shown one console screen at a time, with the',
           'line `---------- [ more: ENTER | stop: q ] ----------` between the pages: Enter shows the next page, q',
           'stops the listing; Shift, Ctrl or Alt alone leave it waiting, and any other key ends it and works as',
           'usual. A group\'s title never ends a page.', '',
           'The original game\'s console commands (tgm, coc, SetStrength and the rest) also work, typed as in the',
           'original: [the table of them](CONSOLE_COMMANDS_MORROWIND.md).', '',
           'Waypoint routes (`dbg goto waypoint`, `dbg goto waypoint list [WORD ...] [N]`, `dbg writemap`): the file',
           'format line by line, following the ground, the route index and its list a page at a time, and what a walk',
           'prints are on [Waypoint paths](WAYPOINT_PATHS.md).', '',
           'The console stream has three levels (`dbg consolestream on|off|silent|status`, also `dbg verbose`,',
           '`dbg consoleout` and `dbg consolelog`; saved as `aw_consolestream` 2, 1 or 0; on by default; also',
           'Options > Prefs > Console stream):', '',
           '- on: every console line, as before.',
           '- off: the running feed of lines nobody asked for is not printed, logged or drawn over the view. The replies',
           '  to what you type, replies a script asks for, the game\'s own messages and errors to act on still show.',
           '- silent (also `dbg quietconsole`): the replies are not shown either; only errors to act on (and the switch\'s',
           '  own replies) reach the screen. A reply a script or the remote console asked for still goes to its result',
           '  file and to the remote log while that is on.', '',
           'For a bug report, turn it on (`dbg consolestream on`) before reproducing: off or silent, the other lines are',
           'not in DEBUG.TXT or the remote log either. `dbg all on` restores it, and `dbg all off` turns every debug',
           'display off at once, the console stream to off (`dbg status` lists what is on). Results printed later with',
           'the console closed (`dbg bench`) are in their files, not on screen. In a build without the switch,',
           '`con_notifytime 0` in id1/autoexec.cfg keeps the lines off the view (they still go to the console and the',
           'logs).', ''] + debug_use_section()
    for group, cmds in groups.items():
        out += ['## ' + group.title(), '', '| Command | Also | Arguments and notes |', '| --- | --- | --- |']
        for cmd in cmds.values():
            first, *aliases = cmd['words']
            out.append('| `dbg %s` | %s | %s |' % (esc(first), ', '.join('`dbg %s`' % esc(a) for a in aliases) or '-',
                                                   esc(cmd['help']) or '-'))
        out.append('')
    return '\n'.join(out)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv not in (['render'], ['check'], ['sort']):
        print(__doc__, file=sys.stderr)
        return 2
    if argv == ['sort']:
        text = CATALOGUE.read_text(encoding='utf-8')
        CATALOGUE.write_bytes(sorted_text(text).encode('utf-8'))
        print('sorted', CATALOGUE.relative_to(ROOT))
        return 0
    catalogue = CATALOGUE.read_text(encoding='utf-8')
    current = PAGE.read_text(encoding='utf-8') if PAGE.is_file() else ''
    page = render(catalogue)
    if argv == ['check']:
        if current != page:
            print('docs/AMIWIND_CONSOLE_COMMANDS.md is stale (commands or its "Generated from" line): run '
                  'tools/console_commands_doc.py render', file=sys.stderr)
            return 1
        print('console command page ok')
        return 0
    PAGE.write_text(page, encoding='utf-8', newline='\n')
    print('wrote', PAGE.relative_to(ROOT))
    return 0


if __name__ == '__main__':
    sys.exit(main())
