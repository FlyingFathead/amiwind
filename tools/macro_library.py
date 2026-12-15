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
  macro_library.py index write|check       docs/MACROS.md, the index by type, feature, quest, register entry and last pass
  macro_library.py session NAME [--out F]  the harness session that runs NAME (an .awdbg entry carries its files into
                                           the remote folder's awdbg/ and runs "script NAME"; a pointer is its file)
  macro_library.py plan NAME               the runs of NAME (JSON): runner, file, start, budget, the commands in order
  macro_library.py verdict NAME JUDGE_OUT  a journey entry run for some of its steps: PASS or FAIL from the journey
                                           judge's lines of those steps (exit 0 / 1)
  macro_library.py sweep list              the seen-in-play sweep (tests/macros/sweep.json): each row, its entry, its
                                           place and what proves it, then the rows left for a later pass and why
  macro_library.py sweep verdict NAME RUN  a sweep entry's run folder read: its place lines, each proof step SEEN or
                                           NOT SEEN, its stills and clip; SWEEP RESULT SEEN or NOT SEEN (exit 0 / 1)
  macro_library.py record NAME --version V --commit SHA --run RUN [--date YYYY-MM-DD]
                                           after a PASS: the entry's last-pass row, written here, never typed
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
Standard library only. Nothing of it is resident in the engine: the game reads a script file when it is run.
"""
import argparse
import base64
import datetime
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
LIBRARY_DOCS = ('README.md', 'macro.schema.json', 'sweep.json', 'sweep.schema.json')
SWEEP_ROW_KEYS = ('row', 'macro', 'place', 'proof')
SWEEP_LEFT_KEYS = ('row', 'why')
SEEN_STAGES = ('seen', 'plays')   # tools/complete_game.py MOVE_STAGES from seen in play on
SWEEP_PLACE_NEEDS = ('type', 'game', 'cell', 'ref', 'object')
SWEEP_PLACE_LINES = ('dbg tp id: at ', 'dbg tp id: facing ', 'dbg tp id: use on ', 'dbg tp id: used ',
                     'interact: done', 'Autodialogue: done')
NAME_MAX = 57                    # NAME.awdbg under the executor's 64 characters (aw_script.c SCRIPT_NAME)
HEADER_START = '#% macro 1'
HEADER_END = '#% end'
HEADER_LINE = re.compile(r'^#% ([a-z-]+): (\S.*)$')
LIST_FIELDS = ('register', 'todo', 'shortcuts', 'args', 'saves')
SINGLE_FIELDS = ('what', 'feature', 'register', 'todo', 'kind', 'level', 'shortcuts', 'start', 'expect', 'budget',
                 'last-pass', 'file', 'page', 'args', 'saves', 'status', 'recording')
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
}
SHORTCUT_RULES = [(re.compile(p), s) for p, s in (
    (r'^(dbg (tp|unstuck|scene)|aw_teleport|coc|coe|centeroncell|centeronexterior|map|changelevel)\b'
     r'|->(position|positioncell|setpos)\b|^(position|positioncell)\b|^dbg gym( leave)?\s*$', 'teleport'),
    (r'^dbg god(\s+on)?\s*$|^(god|tgm|togglegodmode)\b', 'god'),
    (r'^(dbg noclip|noclip|tcl|togglecollision)\b', 'noclip'),
    (r'^dbg vanish(\s+on)?\s*$', 'vanish'),
    (r'->additem\b|^(additem|dbg give|dbg gym give|aw_inventory (give|additem))\b', 'give-items'),
    (r'->(set|mod|force)(?!angle|pos|scale|delete)[a-z]+\b|->(addspell|removespell)\b|^(addspell|removespell)\b'
     r'|^(dbg (maxstats|setlvl|setlevel|restorestats|setattr|setskill)|setattr|setskill)\b', 'set-stats'),
    (r'^(dbg aw (hors|nerevarine)|aw_debug_hors)\b', 'character-preset'),
    (r'^dbg (consume|drink|eat)\b', 'consume'),
    (r'^dbg (mark|recall)\b', 'mark-recall'),
    (r'killallhostiles', 'kill-hostiles'),
    (r'->kill\b|^kill\b', 'kill'),
    (r'^(journal|setjournalindex)\b|->(journal|setjournalindex)\b|^aw_mwscript_status call (journal|setjournalindex)\b',
     'journal-set'),
    (r'^aw_placed\b.*\baim\b|^(aw_aim|dbg aim|dbg npcs talk)\b', 'force-target'),
    (r'^aw_view walk\b', 'waypoint'),
    # dbg goto and dbg interact (aw_goto, aw_goto_use) and dbg autodialogue id: a scripted walk to a placed target,
    # interact also turning to it and pressing use; tp and auto teleport (auto where the walk cannot go on)
    (r'^(dbg (goto|interact)|aw_goto(_use)?)\s+(?!(stop|status)\s*$)\S|^(dbg |aw_)autodialogue id\b', 'waypoint'),
    (r'^(dbg (goto|interact)|aw_goto(_use)?|(dbg |aw_)autodialogue id)\b.*\s(tp|auto)\b', 'teleport'),
    (r'^(dbg interact|aw_goto_use)\s+(?!(stop|status)\s*$)\S|^(dbg |aw_)autodialogue id\b', 'force-target'),
    (r'^(dbg time \S|set gamehour|aw_time set)', 'time-set'),
    (r'^(dbg (loadfail|hosterror|mempurge test)|aw_load_fail|aw_host_error)\b', 'fault-inject'),
    (r'^dbg combat calm\b', 'calm'),
    (r'^dbg cast (now|spell|start|strike)\b', 'force-cast'),
    (r'^dbg gym (?!log\b|seed\b|state\b|kits?\b|give\b|ditch\b|report\b|leave\b|help\b|status\b)\S', 'gym-workout'),
    (r'->equip\b|^aw_inventory equip\b', 'console-equip'),
    (r'->unlock\b|^(unlock|dbg unlock)\b', 'unlock'),
)]
# the harness's own words that steer the player (tools/engine_smoke.py WALKER-STEPS)
HOST_SHORTCUTS = {'walkto': 'waypoint', 'face': 'force-target', 'aimed': 'force-target', 'lookat': 'force-target'}
KIND_NEEDS = {'teleport-assisted': 'teleport', 'waypoint-assisted': 'waypoint', 'forced-target': 'force-target'}


# THE AIM (GYM-RING-AIM-CENTRE-MASS-74; the maintainer's rule: aim for the centre of mass by default, pan and tilt, a
# person's chest so the head stays in view, a small creature below the view looked down at): a step that strikes (the
# attack pressed by the console) comes after one that puts the view on the target: aw_aim / dbg aim follow or actor
# (the chest or body middle, turned and tilted every frame), the automated fight (dbg fight, dbg fightallhostiles,
# aw_fight: its own aim point), the gym's ring (it keeps the view on its partner itself) or the harness's aimed /
# lookat words and its face X Y Z (yaw and pitch from the eye to that point: the target's own point, tools/engine_smoke.py).
STRIKE_LINE = re.compile(r'^(?:\+attack|aw_press\s+attack)\b', re.I)
AIM_LINE = re.compile(r'^(?:(?:aw_aim|dbg\s+aim)\s+(?:follow|actor)\b(?!\s+off\b)|dbg\s+(?:fight|fightallhostiles)\b|'
                      r'aw_fight\b|(?:dbg\s+gym|aw_gym)\s+ring\b|aimed\b|lookat\b|'
                      r'face\s+-?[\d.]+\s+-?[\d.]+\s+-?[\d.]+\s*$)', re.I)


def strikes_without_aim(lines):
    """The console lines among LINES that strike before any line has aimed (in order)."""
    out, aimed = [], False
    for line in lines:
        text = line.strip()
        if AIM_LINE.match(text):
            aimed = True
        elif STRIKE_LINE.match(text) and not aimed:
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
        op = words[n - 2] if n >= 2 else ''
        if n < (5 if named else 4) or (not named and n != 4) or (op not in OPS and op != '==') \
                or number(words[n - 1]) is None:
            raise StepError('%s %s' % (verb, ' item and journal take an id (skill and attribute a name), then <, <=, =, '
                                       '!=, >= or >, then a number'
                                       if named else ' health, magicka, fatigue and bounty take <, <=, =, !=, >= or >, '
                                       'then a number'))
        rec.update(op=op, number=number(words[n - 1]))
        if not named:
            return rec, timeout, None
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


def parse_start(value):
    w = value.split()
    if len(w) == 2 and w[0] == 'map':
        return {'kind': 'map', 'map': w[1]}
    if len(w) == 4 and w[0] == 'save' and w[2] == 'from':
        return {'kind': 'save', 'save': w[1], 'from': w[3]}
    if w in (['title'], ['in-play']):
        return {'kind': w[0]}
    raise MacroError('start: "map ID", "save NAME from ENTRY", "title" or "in-play", not %r' % value)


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
        raise MacroError('last-pass: "unrecorded" or "VERSION COMMIT DATE RUN" (written by macro_library.py record)')
    return {'version': w[0], 'commit': w[1], 'date': w[2], 'run': w[3]}


PARSERS = {
    'what': str.strip, 'feature': str.strip, 'kind': str.strip, 'level': str.strip, 'file': str.strip,
    'page': str.strip, 'status': str.strip, 'recording': str.strip, 'start': parse_start, 'expect': parse_expect,
    'last-pass': parse_last_pass, 'place': parse_place,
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
        need = 3 + (12 if flags & 1 else 0)
        if flags & 2:
            if left < need + 1 or data[at + need] > 32:
                raise bad
            need += 1 + 2 * data[at + need]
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


class Library:
    """Every entry of the library and the tree's tables the rules read (read once). ROOT is the tree (its register,
    feature rows, sessions, console tables and schema); LIBRARY another folder of entries in place of ROOT's
    tests/macros (a test's own), which is then not held to the coverage of ROOT's session files."""

    def __init__(self, root=ROOT, library=None):
        self.root = Path(root)
        self.base = Path(library) if library else self.root / LIBRARY
        self.coverage = library is None
        self.errors, self.entries, self.recordings = [], {}, {}
        for p in sorted(x for x in self.base.rglob('*') if x.is_file()):
            rel = p.relative_to(self.base).as_posix()
            if rel in LIBRARY_DOCS or '__pycache__' in rel:
                continue
            if p.suffix == RECORDING:   # a recorded macro's recording: checked with its macro (Library.recorded)
                self.recordings[rel[:-len(RECORDING)]] = p
                continue
            if p.suffix not in SUFFIXES:
                self.errors.append('%s: not a library file (%s, a recorded macro\'s %s, or the README, the schemas '
                                   'and the sweep list)' % (shown(p, self.root), ', '.join(SUFFIXES), RECORDING))
                continue
            e = read_entry(p, self.base, self.root)
            key = e['name'].lower()
            if key in self.entries:
                self.errors.append('%s: the name %s twice (%s)' % (e['path'], e['name'], self.entries[key]['path']))
                continue
            self.entries[key] = e
        self._features = self._register = self._pages = self._names = self._stages = None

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

    def register(self):
        if self._register is None:
            try:
                self._register = {b['id']: b for b in json.loads((self.root / 'docs/bugs/bugs.json')
                                                                 .read_text(encoding='utf-8'))}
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

    def command_known(self, text):
        engine, rows, mw = self.console_names()
        words = text.split()
        first = words[0].lower()
        if first == 'dbg':
            rest = tuple(w.lower() for w in words[1:])
            return not rest or any(r and r[0] == rest[0] for r in rows)
        if '->' in first:
            return first.split('->', 1)[1] in mw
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

    def expand(self, e, errors):
        """The steps an .awdbg entry runs, its calls put in place: ([(record, unit number)], walk errors), and its
        handlers' macros checked. ERRORS gets every refusal."""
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
        call longer than one part; CUT, when given, gets each part's step texts."""
        units = []
        for rec, u in steps:
            if units and units[-1][0] == u:
                units[-1][1].append(rec)
            else:
                units.append((u, [rec]))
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
                break
            n += 1
            if cut is not None:
                cut.append([r['text'] for _, recs in units[start:i] for r in recs])
        return n

    def shortcuts_in(self, lines, saved=None):
        """The shortcuts a list of console lines (and harness words) uses."""
        found, saved = set(), set(saved or ())
        for line in lines:
            low = line.strip().lower()
            word = low.split(' ', 1)[0]
            if word in HOST_SHORTCUTS:
                found.add(HOST_SHORTCUTS[word])
                continue
            for rx, s in SHORTCUT_RULES:
                if rx.search(low):
                    found.add(s)
            m = re.match(r'^(save|load) +"?([^"]+)"?\s*$', low)
            if m and m.group(1) == 'save':
                saved.add(m.group(2).strip())
            elif m and m.group(2).strip() not in saved:
                found.add('checkpoint')
            if re.match(r'^(aw_quicksave|quicksave)\b', low):
                saved.add('quick')
            elif re.match(r'^(aw_quickload|quickload)\b', low) and 'quick' not in saved:
                found.add('checkpoint')
        return found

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
        stems, targets, pagesseen, bodies, claimed = {}, {}, {}, {}, set()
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
            # the format's own rules
            r = self.runner(e)
            uses, expanded = set(), None
            if e['format'] == 'awdbg':
                uses_args = any(re.search(r'\$[1-9]', s.get('raw') or s.get('text') or '') for s in e['steps'])
                if uses_args and not h.get('args'):
                    errors.append('%s: it uses $1..$9: a macro, with its args row' % p)
                if h.get('args') and not uses_args:
                    errors.append('%s: an args row but no $1..$9 in its steps' % p)
                if not h.get('args'):
                    steps = self.expand(e, errors)
                    self.parts(e, steps, errors)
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
                for line in strikes_without_aim(self.console_lines(e, expanded)):
                    errors.append('%s: it strikes (%s) with no aim at the target first: aim for the centre of mass by '
                                  'default, pan and tilt (dbg aim follow NAME or aw_aim follow NAME before it, or the '
                                  'automated fight: dbg fight, dbg fightallhostiles)' % (p, line))
            # the shortcuts, the kind and the level
            declared = set(h['shortcuts'])
            if uses - declared:
                errors.append('%s: its steps use %s, not declared in its shortcuts row' % (
                    p, ', '.join(sorted(uses - declared))))
            if h['kind'] == 'full-gameplay' and declared:
                errors.append('%s: kind full-gameplay with shortcuts (%s)' % (p, ', '.join(sorted(declared))))
            if h['kind'] in KIND_NEEDS and KIND_NEEDS[h['kind']] not in declared:
                errors.append('%s: kind %s without the %s shortcut' % (p, h['kind'], KIND_NEEDS[h['kind']]))
            if h['level'] in ('B', 'C'):
                on = sorted(s for s in declared if any(h['feature'] == f or (f.endswith('-') and h['feature']
                                                                                .startswith(f)) for f in SHORTCUTS[s]))
                if on:
                    errors.append('%s: level %s with a shortcut on the mechanic under test (%s on %s): it reaches A '
                                  'at most' % (p, h['level'], ', '.join(on), h['feature']))
            if h['level'] == 'C' and (h['kind'] != 'full-gameplay' or st['kind'] not in ('title', 'save')):
                errors.append('%s: level C is an end-to-end playthrough: full gameplay from the title menu (or from '
                              'a save: C from that save)' % p)
        for stem, path in sorted(self.recordings.items()):
            if stem not in claimed:
                errors.append('%s: a recording without its macro (a recorded macro %s.awdbg beside it whose recording '
                              'row names it)' % (shown(path, self.root), stem.split('/')[-1]))
        # the seen-in-play sweep list (the real library's is required, a test library's checked when it has one)
        sweep = self.sweep()
        if sweep is not None or self.coverage:
            errors += sweep_problems(self, sweep, self.row_stages(), self.coverage)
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
        done, wait, after, text_word = 0, None, None, ''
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
        out, todo = [], [e]
        while todo:
            m = todo.pop(0)
            if m['name'] in [x['name'] for x in out]:
                continue
            out.append(m)
            for s in m['steps']:
                if s['kind'] in ('call', 'on'):
                    c = self.get(s['name'])
                    if c:
                        todo.append(c)
        return out

    def session_text(self, name):
        """(the harness session that runs NAME, its start map or None). MacroError when NAME is not one session."""
        e = self.get(name)
        if not e:
            raise MacroError('no library entry %s (macro_library.py list)' % name)
        errs = [x for x in self.check() if x.startswith(e['path'])]
        if errs:
            raise MacroError('%s does not pass the library check: %s' % (e['name'], errs[0]))
        h, r = e['header'], self.runner(e)
        start = h['start'].get('map')
        if h.get('args'):
            raise MacroError('%s is a macro: it is called (call %s %s), never run alone' % (
                e['name'], e['name'], ' '.join(h['args'])))
        head = ['# tests/macros/%s%s run by name (generated by tools/macro_library.py session; do not edit: '
                'regenerate)' % (e['name'], Path(e['path']).suffix)]
        if r == 'smoke':
            if h.get('file'):
                return '\n'.join(head) + '\n' + self.target_text(e), start
            return '\n'.join(head + [s['text'] for s in e['steps']]) + '\n', start
        if r != 'dbgscript':
            raise MacroError('%s runs as %s (more than one session or another runner): macro_library.py plan %s'
                             % (e['name'], r, e['name']))
        out = head + ['# its files into the remote folder\'s awdbg/, then the run as the console runs it']
        for m in self.closure(e):
            body = Path(m['abs']).read_text(encoding='utf-8').split('\n')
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
        out += ['until loaded 180', 'script %s timeout %d' % (e['name'], h['budget'])]
        if isinstance(h['expect'], list):
            out.append('batch macroexpect timeout 60')
            out += ['assert ' + cond_text(c) for c in h['expect']]
            out.append('end')
        return '\n'.join(out) + '\n', start

    def plan(self, name):
        """The runs of NAME: a list of {entry, runner, start, budget, file, page, steps, commands}, in order. Each
        command is {"argv": [...], "stdout": FILE or null} run in the tree, with {out} (the run's own folder) and
        {harness} (the emulator arguments: --engine, --volume, --image-dir, --scratch, --roms ...) filled in by the
        caller; a run passes when every command exits 0."""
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


def render_index(lib, version=None):
    sys.path.insert(0, str(lib.root / 'tools'))
    try:
        from doc_toc import generated_line
    finally:
        sys.path.pop(0)
    entries = sorted((e for e in lib.entries.values() if e['header'] and not e['errors']), key=lambda e: e['name'])
    feats = lib.features()

    def link(e):
        return '[%s](../%s)' % (e['name'], e['path'])

    out = ['# The macro library', '', generated_line(LIBRARY + '/', version), '',
           'Every entry of the macro library: the automated play tests of the game, each run by its name the same way '
           'from the console, the test harness and a test farm. How an entry is written, run and checked: '
           '[tests/macros/README.md](../tests/macros/README.md); the header\'s schema: '
           '[tests/macros/macro.schema.json](../tests/macros/macro.schema.json). This page is generated by '
           '`tools/macro_library.py index write` from the library itself; do not edit it by hand.', '',
           'The evidence levels: A, the game\'s internal state verified; B, actual gameplay verified; C, an '
           'end-to-end playthrough verified. A debug shortcut on the mechanic under test caps an entry at A.', '',
           '%d entries.' % len(entries), '']
    out += ['## By type', '']
    for t in TYPES:
        group = [e for e in entries if e['type'] == t]
        out += ['### %s' % t, '']
        if not group:
            out += ['No entries yet.', '']
            continue
        out += ['| Entry | Format | What it tests | Kind | Level | Shortcuts | Budget | Last pass |',
                '| --- | --- | --- | --- | --- | --- | --- | --- |']
        for e in group:
            h = e['header']
            out.append('| %s | %s | %s | %s | %s | %s | %d s | %s |' % (
                link(e), e['format'] + ('' if lib.runner(e) in ('dbgscript', 'stack') else ' (%s)' % lib.runner(e)),
                esc(h['what']) + (' (draft)' if h.get('status') == 'draft' else ''), h['kind'], level_text(h),
                ', '.join(h['shortcuts']) or 'none', h['budget'], last_pass_text(h)))
        out.append('')
    out += render_sweep(lib, link)
    out += ['## By feature', '']
    for key in [k for k in feats if any(e['header']['feature'] == k for e in entries)]:
        out.append('- **%s** (`%s`): %s' % (esc(feats[key]), key, ', '.join(link(e) for e in entries
                                                                          if e['header']['feature'] == key)))
    out += ['', '## By quest', '']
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
    out += ['', '## By last pass', '']
    passed = sorted((e for e in entries if isinstance(e['header'].get('last-pass'), dict)),
                    key=lambda e: e['header']['last-pass']['date'], reverse=True)
    for e in passed:
        out.append('- %s: %s, run %s' % (link(e), last_pass_text(e['header']), e['header']['last-pass']['run']))
    out.append('- not recorded yet: %d entries' % (len(entries) - len(passed)))
    out.append('')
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


def list_release_files(root, paths):
    """PATHS listed in tools/release-files.json (the gate stages only that list), each in its sorted place in the run of
    the library's lines, in the file's own indent and line end. Returns the paths added."""
    listing = Path(root) / 'tools/release-files.json'
    text = listing.read_bytes().decode('utf-8')
    files = json.loads(text)
    have, added = set(files), []
    for path in sorted(paths):
        if path in have:
            continue
        run = [i for i, f in enumerate(files) if f.startswith(LIBRARY + '/')]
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
        listing.write_bytes((body.replace('\n', newline) + newline).encode('utf-8'))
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
    body = []
    for line in lines[first:]:
        line = re.sub(r'^(\s*dbg recorder (?:begin|frames|end) )%s(?=( |$))' % word, lambda m: m.group(1) + new, line)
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
        errors = Library(lib.root, library=tmp).check()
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
        fresh = Library(lib.root)
        page = lib.root / INDEX
        current = page.read_text(encoding='utf-8') if page.is_file() else ''
        new_index = render_index(fresh)
        if index_body(current) != index_body(new_index):
            page.write_text(new_index, encoding='utf-8', newline='\n')
            report.append('wrote ' + INDEX)
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('command', choices=('check', 'list', 'show', 'index', 'session', 'plan', 'verdict', 'record',
                                        'import', 'sweep'))
    ap.add_argument('args', nargs='*')
    ap.add_argument('--root', type=Path, default=ROOT)
    ap.add_argument('--type')
    ap.add_argument('--name')
    ap.add_argument('--replace', action='store_true')
    ap.add_argument('--feature')
    ap.add_argument('--register')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--out', type=Path)
    ap.add_argument('--steps', default='')
    ap.add_argument('--version')
    ap.add_argument('--commit')
    ap.add_argument('--run')
    ap.add_argument('--date', default=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d'))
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
        if a.command == 'index':
            if a.args not in (['write'], ['check']):
                raise MacroError('index write|check')
            page = lib.root / INDEX
            current = page.read_text(encoding='utf-8') if page.is_file() else ''
            new = render_index(lib)
            if a.args == ['check']:
                if index_body(current) != index_body(new) or not re.search(r'^_Generated from `%s/` with AmiWind v'
                                                                          % LIBRARY, current, re.M):
                    print('%s is stale: run tools/macro_library.py index write' % INDEX)
                    return 1
                print('macro index ok')
                return 0
            if index_body(current) != index_body(new):
                page.write_text(new, encoding='utf-8', newline='\n')
                print('wrote', INDEX)
            else:
                print('%s is current' % INDEX)
            return 0
        if a.command == 'session':
            text, start = lib.session_text(a.args[0] if a.args else '')
            if a.out:
                a.out.write_text(text, encoding='utf-8', newline='\n')
                print('wrote %s%s' % (a.out, ' (start: --map %s)' % start if start else ''))
            else:
                sys.stdout.write(text)
            return 0
        if a.command == 'plan':
            print(json.dumps(lib.plan(a.args[0] if a.args else ''), indent=1))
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
        if a.command == 'record':
            if not (a.args and a.version and a.commit and a.run):
                raise MacroError('record NAME --version V --commit SHA --run RUN')
            print('%s: last-pass %s' % (a.args[0], record(lib, a.args[0], a.version, a.commit, a.run, a.date)))
            return 0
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
