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
    for f in sorted(Path(source_dir).rglob('*.c')):     # chim/ too: "chim" is registered in chim/chim_world.c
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
              ('aw_camera', 'camera held')}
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
ROUTE_ALIASES[('aw_cam', 'pan cam')] = 'cam pan'
# the quest debugger (DBG-QUEST-STAGES-69): the compiled scripts' command's quest words, a command of its own beside
# dbg werewolf in the same group; dbg quests on its row
OWN_ROUTES.add(('aw_mwscript_status', 'quest'))
ROUTE_ALIASES[('aw_mwscript_status', 'quests')] = 'quest'
# the test blow of the combat command (PLAYER-READY-MOVEMENT-39): aw_combat_cmd hit, a command of its own
OWN_ROUTES.add(('aw_combat_cmd', 'combat hit'))
# the god command's vanish word (DBG-VANISH-72): aw_godmode vanish, a command of its own beside dbg god
OWN_ROUTES.add(('aw_godmode', 'vanish'))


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
           'Long listings (`dbg`, `dbg help`, `dbg help <word>`) are shown one console screen at a time, with the',
           'line `---------- [ more: ENTER | stop: q ] ----------` between the pages: Enter shows the next page, q',
           'stops the listing; any other key ends it and works as usual.', '',
           'The original game\'s console commands (tgm, coc, SetStrength and the rest) also work, typed as in the',
           'original: [the table of them](CONSOLE_COMMANDS_MORROWIND.md).', '']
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
