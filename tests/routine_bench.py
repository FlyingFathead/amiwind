# SPDX-License-Identifier: GPL-3.0-only
"""The scripted-routine bench (NPC-SCRIPTED-ROUTINES-SWEEP-74): any script of the game, run natively through the real
engine on an actor shaped as the engine makes it, and the level its routine reaches.

The game's scripts are compiled at run time from the player's own masters (AMIWIND_DATA_FILES, or /owned in the build
containers) by the builder's own compiler and writer (tools/mwscript), with the island-wide ambient table
(tools/ambient_lut.py), into a scratch folder; nothing of the game is written into the repository. The bench program
(tests/aga_routine_bench.c) links the real script interpreter, script host and ambient actor AI with the actor record,
the companion's follow think, the paths, the move rules, the clock and the state; every other engine function it reaches is a
generated stub that returns 0 and is counted (stubs_c below), so a report names the paths the bench does not model.

For one script the driver writes a scenario: the map of its object's placement (a room by its number and cell id, or the
exterior on the quarter scale), its actor as the engine makes it (an aw_npc or aw_creature edict with its reference and
record id, no health of its own), the actors it names on the same map, the player beside it, and the declared
preconditions its routine needs: the locals, journal indexes and globals its condition chain asks for (as the earlier
steps of the game would have left them), a dialogue answer's result script that starts its package (run by its text, as
the dialogue window runs it), a StartScript for a global script. The routine's levels, from the bench's lines:
  2 runs        its instance ran;
  3 started     a package of the routine was started on its actor (which, and the target);
  4 moved       that actor moved;
  5 arrived     a travel or escort ended (its done flag), a follower came up to its target;
  6 saw end     the script's own ending branch ran: the locals it sets there, or the package it starts there.
Each level is measured on the engine as it is and, for the comparison, on the death test before
NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74 (OLD_PREDICATE: an edict's health of 0 read as death), put back in a scratch copy.

The follow matrix (FOLLOW-DONE-READS-AS-TRAVEL-74, FOLLOW_MATRIX below): the fourteen scripts whose ending asks
GetAIPackageDone inside GetCurrentAIPackage == 3, each with the follow ending by itself, with the script's fallback, and
with neither; and (case W, AIWANDER-CENTRE-AT-SPAWN-NOT-HERE-74) the Wander the ending gives once the player has led the
follower away from its spawn.

  python3 tests/routine_bench.py --sweep [--out FILE.json] [--only ID ...]
  python3 tests/routine_bench.py --matrix [--cases ABCW] [--out FILE.json] [--only ID ...]
"""
import argparse
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'
# src before tools (TEST-WORKER-SYSPATH-32): tools/mwad.py would otherwise shadow the src/mwad package
for _p in (str(ROOT / 'tests'), str(ROOT / 'tools'), str(ROOT / 'src')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

FIXTURE = ROOT / 'tests/aga_routine_bench.c'
# the engine modules linked whole (everything else they call is a counted stub)
MODULES = ('aw_mwvm', 'aw_mwhost', 'aw_ambient', 'aw_actorstate', 'aw_companion', 'aw_npcpath', 'aw_move_rules',
           'aw_clock', 'aw_state', 'aw_jhist', 'aw_ledger', 'aw_mwconsole', 'aw_format', 'aw_stats', 'mathlib')
AI_FUNCTIONS = ('aiwander', 'aitravel', 'aifollow', 'aiescort', 'getaipackagedone', 'getcurrentaipackage')
# The death test before NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74 (the edict's health alone): (file, today's text, then)
OLD_PREDICATE = (
    ('aw_mwhost.c', '    if(actor_dead(a,e))return -1;\n    return current;',
     '    if((a && (a->flags&AWL_DEAD)) || e->v.health<=0)return -1;\n    return current;'),
    ('aw_mwhost.c', '|| AW_MwscriptEdictDead((edict_t *)x))return 0;', '|| x->v.health<=0)return 0;'),
    ('aw_ambient.c', 'e==sv_player || AW_MwscriptEdictDead(e))continue;', 'e==sv_player || e->v.health<=0)continue;'),
)
FRAME = 0.1            # seconds a frame (the ambient module thinks every 0.1 s)
FRAMES = 3000          # 300 s of play a script at most
NEAR = 160.0           # the player's distance from the routine's actor at the start (game units)
PROCESSING = 1792      # aw_ambient.c ACTOR_RANGE: no actor farther from the player is processed (map units)
CELL = 8192.0          # an exterior cell (game units)


def data_folder():
    """The folder with the player's masters, None when there is none (the tests skip)."""
    for value in (os.environ.get('AMIWIND_DATA_FILES'), '/owned'):
        if value and Path(value).is_dir() and any(p.name.casefold() == 'morrowind.esm' for p in Path(value).iterdir()):
            return Path(value)
    return None


# ---------------------------------------------------------------------------------------------- the bench program
def _cc(args):
    r = subprocess.run(['cc', *args], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError('cc %s:\n%s' % (' '.join(args[-3:]), r.stderr[-4000:]))


def _undefined(objects, flags):
    r = subprocess.run(['cc', *flags, *map(str, objects), '-lm', '-o', os.devnull], capture_output=True, text=True)
    return sorted(set(re.findall(r"undefined reference to `([^']+)'", r.stderr)))


def stubs_c(names, objects):
    """C source of a counted stub for every name: a function returns 0 (integer, pointer and floating registers
    cleared), data is a zeroed block. A name is a function when it is called anywhere (a PLT relocation) or declared
    as one in the engine's headers or the linked modules (an address taken: a hook set to it)."""
    relocs = subprocess.run(['objdump', '-r', *map(str, objects)], capture_output=True, text=True).stdout
    calls = set(re.findall(r'R_X86_64_PLT32\s+(\w+)', relocs))
    text = '\n'.join(p.read_text(encoding='utf-8', errors='replace') for p in sorted(SRC.glob('*.h')))
    text += '\n'.join((SRC / (m + '.c')).read_text(encoding='utf-8', errors='replace') for m in MODULES)
    text = re.sub(r'//[^\n]*', ' ', re.sub(r'/\*.*?\*/', ' ', text, flags=re.S))
    funcs, data = [], []
    for name in names:
        proto = (r'(?:^|[;{}])\s*(?:extern\s+|static\s+)?(?:const\s+)?(?:unsigned\s+|signed\s+|struct\s+|enum\s+)?'
                 r'(?!return\b|else\b)\w+[\s*]+%s\s*\(' % re.escape(name))
        (funcs if name in calls or re.search(proto, text, flags=re.M) else data).append(name)
    out = ['/* generated by tests/routine_bench.py: the engine functions and data the bench does not link */',
           'const int bench_stub_count=%d;' % len(funcs),
           'const char *const bench_stub_names[%d]={%s};' % (max(1, len(funcs)),
                                                          ','.join('"%s"' % f for f in funcs) or '0'),
           'unsigned long bench_stub_hits[%d];' % max(1, len(funcs))]
    for k, f in enumerate(funcs):
        out.append('__asm__(".text\\n.weak %s\\n.type %s,@function\\n%s:\\n\\tincq bench_stub_hits+%d(%%rip)\\n'
                   '\\txorl %%eax,%%eax\\n\\txorl %%edx,%%edx\\n\\tpxor %%xmm0,%%xmm0\\n\\tpxor %%xmm1,%%xmm1\\n'
                   '\\tret\\n");' % (f, f, f, 8 * k))
    out += ['__attribute__((weak,aligned(64))) char %s[262144];' % d for d in data]
    return '\n'.join(out) + '\n', funcs, data


def build_bench(work, old=False, sanitize=False):
    """The bench program in WORK (OLD: the death test before NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74); its path."""
    from test_aga_native_source import tree_project_version
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    tree_project_version().generate_native(ROOT / 'VERSION', work)
    sources = {m: SRC / (m + '.c') for m in MODULES}
    if old:
        patched = {}
        for name, now, then in OLD_PREDICATE:
            text = patched.get(name) or (SRC / name).read_text(encoding='utf-8', errors='replace')
            if text.count(now) != 1:
                raise RuntimeError('the old death test cannot be put back: %r is not once in %s' % (now, name))
            patched[name] = text.replace(now, then)
        for name, text in patched.items():
            (work / ('old_' + name)).write_text(text, encoding='utf-8')
            sources[name[:-2]] = work / ('old_' + name)
    san = ['-fsanitize=address,undefined', '-fno-omit-frame-pointer'] if sanitize else []
    flags = ['-std=gnu89', '-g', '-O1', '-w', *san, '-include', str(ROOT / 'tests/aga_test_files.h'),
             '-I' + str(work), '-I' + str(SRC)]
    objects = [work / (m + '.o') for m in MODULES] + [work / 'bench.o']
    jobs = [[*flags, '-c', str(sources[m]), '-o', str(work / (m + '.o'))] for m in MODULES]
    jobs.append([*flags, '-c', str(FIXTURE), '-o', str(work / 'bench.o')])
    with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 1)) as pool:
        list(pool.map(_cc, jobs))
    (work / 'stubs.c').write_text('const int bench_stub_count=0;\nconst char *const bench_stub_names[1];\n'
                                  'unsigned long bench_stub_hits[1];\n', encoding='utf-8')
    _cc([*flags, '-c', str(work / 'stubs.c'), '-o', str(work / 'stubs.o')])
    missing = _undefined(objects + [work / 'stubs.o'], san)
    text, funcs, data = stubs_c(missing, objects)
    (work / 'stubs.c').write_text(text, encoding='utf-8')
    _cc([*flags, '-c', str(work / 'stubs.c'), '-o', str(work / 'stubs.o')])
    exe = work / 'bench'
    _cc([*san, *map(str, objects), str(work / 'stubs.o'), '-lm', '-o', str(exe)])
    (work / 'stubs.json').write_text(json.dumps({'functions': funcs, 'data': data}, indent=1), encoding='utf-8')
    return exe


# ---------------------------------------------------------------------------------------------- the game's tables
class Game:
    """The game's scripts compiled from DATA (the masters) into OUT (mwscript.awm, npc-ambient.lut), and the lookups
    the scenarios need. Built once per sweep (about half a minute)."""

    def __init__(self, data_dir, out):
        from mwscript.gamedata import GameData
        from mwscript.compiler import compile_program, bindings
        from mwscript import awms
        from mwscript.plan import plan as table_plan
        from mwscript.rooms import room_table
        import ambient_lut
        from mwad.masters import master_path
        self.out = Path(out)
        self.out.mkdir(parents=True, exist_ok=True)
        self.data = GameData().load(Path(data_dir))
        self.prog, self.comp = compile_program(self.data, None)
        self.binds = bindings(self.prog, self.comp, addons=('Tribunal.esm', 'Bloodmoon.esm'))
        config = json.loads((ROOT / 'config/mwscript.json').read_text(encoding='utf-8'))
        conf = {'range_units': int(config['activation']['range_units']),
                'ops_per_frame': int(config['budget']['ops_per_frame']),
                'ops_per_run': int(config['budget']['ops_per_run'])}
        sizes = table_plan(self.prog, self.comp, self.binds, self.data)
        conf.update({k: sizes[k] for k in ('instances', 'cells', 'parked', 'park_cells')})
        raw, _ = awms.write(self.prog, self.comp, self.binds, conf)
        (self.out / 'mwscript.awm').write_bytes(raw)
        if not (self.out / 'npc-ambient.lut').is_file():     # a reused work folder keeps its table (12 s)
            lut, _ = ambient_lut.build_master(master_path(Path(data_dir)))
            (self.out / 'npc-ambient.lut').write_bytes(lut)
        self.rooms = room_table()
        self.bind_of = {b['reference']: b for b in self.binds}
        self.placed = {}
        for row in list(self.data._placed_mw) + list(self.data._placed_addon):
            self.placed.setdefault(row['id'].casefold(), []).append(row)
        self.features = {r['id'].casefold(): r for r in
                         json.loads((ROOT / 'docs/mwscript-features.json').read_text(encoding='utf-8'))['scripts']}

    def ai_scripts(self):
        """The ids of the scripts that name an AI package function (docs/mwscript-features.json), in its order."""
        rows = json.loads((ROOT / 'docs/mwscript-features.json').read_text(encoding='utf-8'))['scripts']
        return [r['id'] for r in rows if set(r['functions']) & set(AI_FUNCTIONS)]

    def kind(self, ident):
        return (self.data.bases.get(ident.casefold()) or (None, None))[0]

    def owners(self, sid):
        key = sid.casefold()
        return [r for r in list(self.data.references) + list(self.data.addon_references) if r['script'] == key]

    def placement(self, ident):
        rows = self.placed.get(ident.casefold()) or []
        return rows[0] if len(rows) == 1 else (rows[0] if rows else None), len(rows)

    def results_for(self, speaker):
        """The dialogue answers' result texts that SPEAKER says or that name SPEAKER as a target."""
        key = speaker.casefold()
        out = []
        for (who, text), _ in self.data.results.items():
            if who.casefold() == key or re.search(r'"?%s"?\s*->' % re.escape(key), text, flags=re.I):
                out.append((who, text))
        return out


# ---------------------------------------------------------------------------------------------- the script's shape
OPS = ('==', '!=', '>=', '<=', '>', '<', '=')
AI_CALL = re.compile(r'^(?:(?P<q>"?)(?P<who>[^">]+?)(?P=q)\s*->\s*)?(?P<kind>ai(?:travel|followcell|follow|escortcell|escort'
                     r'|wander))\b(?P<args>.*)$', re.I)
SET = re.compile(r'^set\s+(?P<var>[\w".]+(?:\s*\.\s*\w+)?)\s+to\s+(?P<value>-?[\d.]+)\s*$', re.I)


def _strip(line):
    out, quoted = [], False
    for ch in line:
        if ch == '"':
            quoted = not quoted
        if ch == ';' and not quoted:
            break
        out.append(ch)
    return ''.join(out).strip()


def _words(text):
    """TEXT's words: quoted strings whole, commas and '->' as spaces."""
    words = []
    for k, part in enumerate(text.split('"')):    # '->' outside the quotes only
        if k % 2:
            words.append(part)
        else:
            words += re.findall(r'[^\s,()"]+', part.replace('->', ' '))
    return words


def atom(cond):
    """(lhs words, op, rhs) of a condition, None when it is not a simple comparison."""
    text = cond.strip()
    if text.startswith('(') and text.count('(') > text.count(')'):
        text = text + ')'
    text = text.strip()
    while text.startswith('(') and text.endswith(')'):
        text = text[1:-1].strip()
    text = text.lstrip('(').rstrip(')')
    for op in OPS:
        parts = re.split(r'(?<![=!<>])%s(?![=])' % re.escape(op), text, maxsplit=1)
        if len(parts) == 2 and not ('"' in parts[1] and parts[1].count('"') % 2):
            lhs, rhs = parts
            rhs = rhs.strip().rstrip(')').strip()
            try:
                value = float(rhs)
            except ValueError:
                value = rhs
            return _words(lhs), ('==' if op == '=' else op), value
    return None


def parse(text):
    """The script's statements, each with its condition chain [(condition text, True or False)]. An if block without
    an else whose every branch returns (a guard: 'if ( MenuMode == 1 ) return endif', 'if A return elseif B return
    endif') adds its conditions, false, to the chain of every statement after it in the same block."""
    stack = [[]]          # per open if: the chain to its branch
    siblings = [[]]       # per open if: the conditions of its earlier branches
    returned = [False]    # per open if: its current branch returned at its own level
    allret = [True]       # per open if: every branch so far returned
    has_else = [False]
    out = []
    for raw in text.splitlines():
        line = _strip(raw)
        if not line:
            continue
        low = line.casefold()
        m = re.match(r'^(if|elseif)\b\s*(.*)$', low)
        if m:
            cond = line[len(m.group(1)):].strip()
            if m.group(1) == 'if':
                base = stack[-1]
                stack.append(base + [(cond, True)])
                siblings.append([cond])
                returned.append(False)
                allret.append(True)
                has_else.append(False)
            else:
                base = stack[-2] if len(stack) > 1 else []
                stack[-1] = base + [(c, False) for c in siblings[-1]] + [(cond, True)]
                siblings[-1].append(cond)
                allret[-1] = allret[-1] and returned[-1]
                returned[-1] = False
            continue
        if re.match(r'^else\b', low):
            base = stack[-2] if len(stack) > 1 else []
            stack[-1] = base + [(c, False) for c in siblings[-1]]
            allret[-1] = allret[-1] and returned[-1]
            returned[-1] = False
            has_else[-1] = True
            continue
        if re.match(r'^endif\b', low):
            if len(stack) > 1:
                guard = allret[-1] and returned[-1] and not has_else[-1]
                conds = siblings[-1]
                for k in (stack, siblings, returned, allret, has_else):
                    k.pop()
                if guard:
                    stack[-1] = stack[-1] + [(c, False) for c in conds]
            continue
        if re.match(r'^(begin|end)\b', low) and not re.match(r'^end\w', low):
            continue
        if re.match(r'^return\b', low):
            returned[-1] = True
        out.append({'line': line, 'chain': list(stack[-1])})
    return out


def _is(cond, *names):
    a = atom(cond)
    return bool(a) and bool(a[0]) and a[0][-1].casefold() in names


def ai_calls(statements):
    calls = []
    for k, s in enumerate(statements):
        m = AI_CALL.match(s['line'])
        if m:
            kind = m.group('kind').casefold()
            calls.append(dict(s, index=k, kind=kind, who=(m.group('who') or '').strip(), args=_words(m.group('args'))))
    return calls


def ending(statements):
    """The script's ending branch: the statements that run once its package's end is read (GetAIPackageDone 1), else
    the package calls under a GetCurrentAIPackage test; [] when the script reads no end of a package."""
    def under(s, names, value):
        return any(pos and _is(c, *names) and atom(c)[1] == '==' and atom(c)[2] == value for c, pos in s['chain'])
    done = [s for s in statements if under(s, ('getaipackagedone',), 1.0)]
    if done:
        return done
    out = []
    for value in (1.0, 2.0, 3.0):
        out += [s for s in statements if under(s, ('getcurrentaipackage',), value) and AI_CALL.match(s['line'])]
    return out


# ---------------------------------------------------------------------------------------------- one scenario
def _bits(letter, value):
    if letter == 'f':
        return struct.unpack('<I', struct.pack('<f', float(value)))[0]
    return int(value) & 0xFFFFFFFF


def _satisfy(op, value, now):
    """A value that makes (x OP VALUE) true, NOW when it already does."""
    tests = {'==': lambda x: x == value, '!=': lambda x: x != value, '>=': lambda x: x >= value,
             '<=': lambda x: x <= value, '>': lambda x: x > value, '<': lambda x: x < value}
    if tests[op](now):
        return now
    return {'==': value, '!=': value + 1, '>=': value, '<=': value, '>': value + 1, '<': value - 1}[op]


def _falsify(op, value, now):
    neg = {'==': '!=', '!=': '==', '>=': '<', '<=': '>', '>': '<=', '<': '>='}[op]
    return _satisfy(neg, value, now)


class Case:
    """The scenario of script SID and what its routine is."""

    def __init__(self, game, sid):
        self.game, self.sid = game, sid
        self.key = sid.casefold()
        self.script = game.prog.scripts.index[self.key]
        self.text = game.data.scripts[self.key].text
        self.locals = game.prog.script_locals.get(self.key, {})
        self.statements = parse(self.text)
        self.calls = ai_calls(self.statements)
        self.end = ending(self.statements)
        self.notes, self.needs, self.pre = [], [], []
        self.near = []            # the GetDistance tests on other objects the start asks (they stand where placed)
        self.player_at = None     # the player's place at the end, map units (an exterior's)
        self.outside = None       # why the package cannot end in this map (a follow's final point elsewhere)
        self.lines = []
        self.actors = {}          # folded id -> (ref, kind, position, id)
        self.cell = self.owner = self.home = self.start = self.result = self.mover = None
        self.area = ''
        self.plan()

    # -- who and where
    def actor(self, ident, required=False):
        key = ident.casefold()
        if key in ('player', ''):
            return None
        if key in self.actors:
            return self.actors[key]
        kind = self.game.kind(key)
        if kind not in ('NPC_', 'CREA'):
            return None
        row, count = self.game.placement(key)
        if not row:
            self.needs.append('%s is not placed in the game data' % ident)
            return None
        if count > 1:
            self.notes.append('%s is placed %d times: the first one' % (ident, count))
        same = (row['interior'] and self.cell and self.cell[0] == 'room' and row['cell'].casefold() == self.cell[2]) or \
               (not row['interior'] and self.cell and self.cell[0] == 'ext' and
                max(abs(row['cell'][0] - self.cell[1][0]), abs(row['cell'][1] - self.cell[1][1])) <= 2)
        if not same:
            self.needs.append('%s is in another cell (%s)' % (ident, row['cell'] if row['interior'] else 'exterior %d,%d'
                                                               % tuple(row['cell'])))
            return None
        self.actors[key] = (row['reference'], 'creature' if kind == 'CREA' else 'npc', row['position'], row['id'])
        return self.actors[key]

    def set_cell(self, row):
        if row['interior']:
            number = self.game.data.interior_numbers.get(row['cell'].casefold())
            bind = self.game.bind_of.get(row['reference'])
            if number is None and bind and isinstance(bind.get('cell'), int):
                number = bind['cell']
            offset = (self.game.rooms.get(row['cell'].casefold()) or {}).get('offset')
            self.cell = ('room', number, row['cell'].casefold(), row['cell'], offset)
        else:
            self.cell = ('ext', tuple(row['cell']))

    # -- the plan
    def plan(self):
        game = self.game
        feature = game.features.get(self.key, {})
        self.area = feature.get('area', '')
        owners = game.owners(self.sid)
        self.owner = owners[0] if owners else None
        if len(owners) > 1:
            self.notes.append('%d placements carry it: the first one' % len(owners))
        starts = [c for c in self.calls if c['kind'] in ('aitravel', 'aifollow', 'aiescort', 'aifollowcell', 'aiescortcell')
                  and not any(pos and (_is(cond, 'getaipackagedone', 'getcurrentaipackage')) for cond, pos in c['chain'])]
        wanders = [c for c in self.calls if c['kind'] == 'aiwander']
        self.start = starts[0] if starts else None
        # where: the object's placement, else the first actor the script names
        if self.owner:
            self.set_cell(self.owner)
            self.home = self.owner
        else:
            self.home = None
            for c in self.calls + [{'who': w} for w in self.named()]:
                row, _ = game.placement(c['who']) if c['who'] else (None, 0)
                if row and game.kind(c['who']) in ('NPC_', 'CREA'):
                    self.set_cell(row)
                    self.home = row
                    break
        if not self.home:
            self.needs.append('no placed object or actor to run it at (%s)' % (self.area or 'not placed'))
            return
        if self.owner and self.owner['type'] in ('NPC_', 'CREA'):
            self.actors[self.owner['id'].casefold()] = (self.owner['reference'],
                                                         'creature' if self.owner['type'] == 'CREA' else 'npc',
                                                         self.owner['position'], self.owner['id'])
        for name in self.named():
            self.actor(name)
        # the routine: its own first package start, else the dialogue answer that starts it on its actor
        self.result = None
        if self.start is None and self.owner and self.owner['type'] in ('NPC_', 'CREA') and \
                any(_is(c, 'getcurrentaipackage', 'getaipackagedone') for s in self.statements for c, _ in s['chain']):
            self.result = self.pick_result(self.owner['id'])
        if self.start is None and self.result is None:
            self.start = wanders[0] if wanders else None
        # the script's own Disable of its object (a quest stage it is not there for) made false; the ending branch's own
        # values the routine does not set itself (a local an earlier quest step set) made true where the start leaves
        # them free
        chain = (self.start or {}).get('chain') or []
        own = {m.group(1).casefold() for s in self.statements if s['chain'] == chain
               for m in [re.match(r'^set\s+(\w+)\s+to\b', s['line'], flags=re.I)] if m}
        # a statement before the start that sets a value the start needs to another (an earlier quest step's own
        # reset, 'set KarrodFightStart to 2') made false too
        before = self.statements[:self.start['index']] if self.start and 'index' in self.start else []
        resets = [(m.group(1), float(m.group(2)), s['chain']) for s in before
                  for m in [re.match(r'^set\s+(\w+)\s+to\s+(-?\d+(?:\.\d+)?)\s*$', s['line'], flags=re.I)] if m]
        self.conditions(chain,
                        [s['chain'] for s in self.statements if re.match(r'^disable\b', s['line'], flags=re.I)],
                        (self.end or [{}])[0].get('chain') or [], own, resets)
        self.mover = self.package_actor()

    def named(self):
        names = []
        for word in re.findall(r'"([^"]+)"|\b([\w\-\']+)\s*->', self.text):
            name = (word[0] or word[1]).strip()
            if name and name.casefold() not in [n.casefold() for n in names] and \
                    self.game.kind(name) in ('NPC_', 'CREA'):
                names.append(name)
        for c in self.calls:
            if c['kind'] in ('aifollow', 'aiescort', 'aifollowcell', 'aiescortcell') and c['args']:
                name = c['args'][0]
                if self.game.kind(name) in ('NPC_', 'CREA') and name.casefold() not in [n.casefold() for n in names]:
                    names.append(name)
        for line in self.text.splitlines():
            for name in re.findall(r'getdistance[\s,]+"?([^"\s,)]+(?: [^"\s,)]+)*)"?', line, flags=re.I):
                if self.game.kind(name) in ('NPC_', 'CREA') and name.casefold() not in [n.casefold() for n in names]:
                    names.append(name)
        return names

    def pick_result(self, speaker):
        want = {'getcurrentaipackage': None}
        for s in self.statements:
            for c, pos in s['chain']:
                a = atom(c) if pos else None
                if a and a[0] and a[0][-1].casefold() == 'getcurrentaipackage' and a[1] == '==':
                    want['getcurrentaipackage'] = int(a[2]) if isinstance(a[2], float) else None
        kinds = {1: ('aitravel',), 2: ('aiescort', 'aiescortcell'), 3: ('aifollow', 'aifollowcell')}.get(
            want['getcurrentaipackage'], ('aitravel', 'aifollow', 'aiescort', 'aifollowcell', 'aiescortcell'))
        best = None
        for who, text in self.game.results_for(speaker):
            for raw in text.splitlines():
                m = AI_CALL.match(_strip(raw))
                if not m or m.group('kind').casefold() not in kinds:
                    continue
                target = (m.group('who') or '').strip()
                if target and target.casefold() != speaker.casefold():
                    continue
                if who.casefold() != speaker.casefold():
                    continue
                score = (0 if 'journal' in text.casefold() else 1, len(text))
                if best is None or score < best[0]:
                    best = (score, who, text, m.group('kind').casefold(), _words(m.group('args')))
        if best is None:
            self.needs.append('its package is started from outside the script, and no dialogue answer of %s starts one'
                              % speaker)
            return None
        return {'speaker': best[1], 'text': best[2], 'kind': best[3], 'args': best[4]}

    def key_of(self, words):
        """The bench's handle on the value WORDS reads: a local, a journal, a global, the clock, another's local."""
        head = words[0].casefold()
        if len(words) == 1 and head in self.locals:
            return ('local', head)
        if head == 'getjournalindex' and len(words) == 2:
            return ('journal', words[1])
        if len(words) == 1 and head in self.game.data.globals and head != 'gamehour':
            return ('global', head)
        if len(words) == 1 and head == 'gamehour':
            return ('clock', 'gamehour')
        if len(words) == 1 and '.' in words[0]:
            return ('member', words[0])
        return None

    def avoid(self, chains, state, fixed=()):
        """Each of CHAINS (the script's own Disable of its actor) made false with one more precondition, unless it
        already is: a chain that waits on an event (OnDeath, OnActivate, ...) never runs in the bench. A value of FIXED
        (the start's own) is never changed for it."""
        tests = {'==': lambda x, v: x == v, '!=': lambda x, v: x != v, '>=': lambda x, v: x >= v,
                 '<=': lambda x, v: x <= v, '>': lambda x, v: x > v, '<': lambda x, v: x < v}
        for chain in chains:
            false, first = False, None
            for cond, positive in chain:
                a = atom(cond)
                if not a or not a[0] or isinstance(a[2], str):
                    continue
                words, op, value = a
                if words[0].casefold().startswith('on') and len(words) == 1:
                    false = positive and not tests[op](0, value)
                    if false:
                        break
                    continue
                key = self.key_of(words)
                if key is None:
                    continue
                if tests[op](state.get(key, self.initial(key)), value) != positive:
                    false = True
                    break
                if first is None and key not in fixed:
                    first = (key, op, value, positive)
            if false or first is None:
                continue
            key, op, value, positive = first
            now = state.get(key, self.initial(key))
            state[key] = _falsify(op, value, now) if positive else _satisfy(op, value, now)

    def conditions(self, chain, avoid=(), also=(), own=(), resets=()):
        """The declared preconditions that make CHAIN true, as far as the bench can set them, each chain of AVOID
        false, the conditions of ALSO true on the values CHAIN leaves free (never a local of OWN, which the
        routine sets itself), and each chain of RESETS (name, value, chain: a statement that sets a value CHAIN fixed
        to another) false."""
        state = {}
        self.chain_values(chain, state)
        fixed = set(state)
        avoid = list(avoid) + [c for name, value, c in resets
                               if self.key_of([name]) in fixed and state[self.key_of([name])] != value]
        free = [(cond, pos) for cond, pos in also
                if (lambda a: a and a[0] and not isinstance(a[2], str) and self.key_of(a[0]) is not None and
                    self.key_of(a[0]) not in state and
                    not (self.key_of(a[0])[0] == 'local' and self.key_of(a[0])[1] in own))(atom(cond))]
        self.chain_values(free, state, quiet=True)
        self.avoid(avoid, state, fixed)
        for key, value in state.items():
            if value != self.initial(key):
                self.pre.append((key, value))

    def chain_values(self, chain, state, quiet=False):
        """The values that make CHAIN true, into STATE; what the bench cannot set goes to the needs (not when QUIET)."""
        needs = [] if quiet else self.needs
        for cond, positive in chain:
            a = atom(cond)
            if not a or not a[0] or isinstance(a[2], str):
                needs.append('%s%s' % ('' if positive else 'not ', cond))
                continue
            words, op, value = a
            head = words[0].casefold()
            name = words[-1].casefold()
            key = self.key_of(words)
            if key is not None:
                if not quiet and key[0] == 'local' and re.search(r'^\s*set\s+%s\s+to\s+\(?\s*getpos' % re.escape(key[1]),
                                                                 self.text, flags=re.I | re.M):
                    self.near.append('it where its position test asks (%s; its script reads GetPos into it)'
                                     % re.sub(r'\s+', ' ', cond.strip()))
            elif head == 'getpccell' and len(words) == 2:
                inside = self.cell and self.cell[0] == 'room' and words[1].casefold() == self.cell[2]
                if (inside and _satisfy(op, value, 1) == 1 and positive) or \
                        (not inside and ((positive and _satisfy(op, value, 0) == 0) or
                                         (not positive and _falsify(op, value, 0) == 0))):
                    continue
                needs.append('the player in or out of cell %s' % words[1])
                continue
            elif head == 'getdeadcount' and len(words) == 2:
                if (positive and _satisfy(op, value, 0) == 0) or (not positive and _falsify(op, value, 0) == 0):
                    continue
                needs.append('%s dead' % words[1])
                continue
            elif name in ('getdistance', 'menumode', 'getsecondspassed', 'gethealth', 'getdisabled', 'getpos',
                          'getangle', 'getsoundplaying', 'sayDone'.casefold(), 'getlineofsight', 'getlos') or \
                    head in ('getdistance', 'getpos', 'getangle') or \
                    (len(words) >= 2 and words[-2].casefold() == 'getdistance'):
                # the player and the named actors stand at their places; MenuMode reads 0
                k = [w.casefold() for w in words].index('getdistance') if 'getdistance' in \
                    [w.casefold() for w in words] else -1
                if not quiet and positive and op in ('<', '<=') and 0 <= k < len(words) - 1 and \
                        words[k + 1].casefold() != 'player':
                    self.near.append('%s within %g of %s (both stand at their placements)'
                                     % ('it' if k == 0 else words[0], value, words[k + 1]))
                continue
            elif head in ('getaipackagedone', 'getcurrentaipackage') or name in ('getaipackagedone', 'getcurrentaipackage'):
                continue        # the routine's own
            else:
                needs.append('%s%s' % ('' if positive else 'not ', cond.strip()))
                continue
            now = state.get(key, self.initial(key))
            state[key] = _satisfy(op, value, now) if positive else _falsify(op, value, now)

    def initial(self, key):
        if key[0] == 'global':
            g = self.game.data.globals.get(key[1])
            return float(g[1]) if g else 0.0
        if key[0] == 'clock':
            return 12.0
        return 0.0

    def package_actor(self):
        if self.result is not None:
            return self.actors.get(self.owner['id'].casefold())
        if not self.start:
            return None
        who = self.start['who']
        if who:
            return self.actor(who)
        if self.owner and self.owner['type'] in ('NPC_', 'CREA'):
            return self.actors.get(self.owner['id'].casefold())
        return None

    # -- the scenario text
    def local(self, game_units):
        return [float(v) for v in game_units]

    def scenario(self, data):
        """The bench's scenario lines."""
        if not self.home:
            return None
        L = ['data %s' % data]
        if self.cell[0] == 'room':
            L.append('map room %d %s' % (self.cell[1], self.cell[3].replace(' ', '|')))
            if self.cell[4]:
                L.append('shift %g %g %g' % tuple(-v * 0.25 for v in self.cell[4]))
        else:
            # an exterior area map holds a part of the island: the 5 by 5 cells around the routine's place
            L.append('map ext %g %g %g' % (self.home['position'][0], self.home['position'][1], 2.5 * CELL))
        hour = 12
        for (kind, name), value in self.pre:
            if kind == 'clock':
                hour = int(value) % 24
        L.append('clock %d 0' % hour)
        # the player beside the script's object (its GetDistance Player tests), else beside the package's actor
        at = self.owner['position'] if self.owner else self.mover[2] if self.mover else self.home['position']
        L.append('player %g %g %g' % (at[0], at[1] - NEAR, at[2]))
        for key, (ref, kind, pos, ident) in self.actors.items():
            L.append('actor %d %s %s %g %g %g' % (ref, ident.replace(' ', '|'), kind, *pos))
        if self.owner and self.owner['type'] not in ('NPC_', 'CREA'):
            # an activator, door or container: the map keeps it as an edict with its reference (BIND_EDICT)
            L.append('object %d %s %g %g %g' % (self.owner['reference'], self.owner['id'].replace(' ', '|'),
                                                *self.owner['position']))
        for ref, ident, pos in self.things():
            L.append('object %d %s %g %g %g' % (ref, ident.replace(' ', '|'), *pos))
        L.append('watch %d %d' % (self.script, self.owner['reference'] if self.owner else 0))
        L.append('tick')                 # the scripts loaded and the map's attached: the preconditions go in now
        if self.owner:
            L.append('trace %d' % self.owner['reference'])
        else:
            L.append('start %d' % self.script)
        for key, (ref, kind, pos, ident) in self.actors.items():
            L.append('enable %d' % ref)  # one the new game starts disabled is enabled (a declared precondition)
        for (kind, name), value in self.pre:
            if kind == 'local':
                letter, slot = self.locals[name]
                L.append('local %d %d %d %d' % (self.owner['reference'] if self.owner else 0, self.script, slot,
                                                _bits(letter, value)))
            elif kind == 'journal':
                L.append('journal %s %d' % (name.replace(' ', '|'), int(value)))
            elif kind == 'global':
                letter = self.game.data.globals[name][0]
                L.append('global %d %d' % (self.game.prog.globals.index[name], _bits(letter, value)))
            elif kind == 'member':
                self.needs.append('%s set (another object\'s local)' % name)
        if self.result:
            L.append('result %d %s' % (self.owner['reference'], self.result['text'].encode('cp1252', 'replace').hex()))
        L.append('frames 20 %g' % FRAME)
        follow = self.result['kind'] if self.result else (self.start['kind'] if self.start else '')
        if follow in ('aifollow', 'aiescort', 'aifollowcell', 'aiescortcell') and self.mover:
            to = self.walk_to()
            if to:
                L.append('moveplayer %g %g %g %g' % (*to, max(10.0, ((to[0] - at[0]) ** 2 + (to[1] - at[1]) ** 2) ** .5 / 120)))
                at = (to[0], to[1] + NEAR, to[2])
        if self.cell and self.cell[0] == 'ext':
            self.player_at = (at[0] * 0.25, (at[1] - NEAR) * 0.25)
        L.append('frames %d %g' % (FRAMES - 21, FRAME))
        return '\n'.join(L) + '\n'

    def things(self):
        """The objects (not actors) the start's or the ending's GetDistance tests name, placed in this map: the bench
        keeps them as edicts with their references, so the distance reads them. [(reference, id, position)]"""
        out, seen = [], set()
        chains = [(self.start or {}).get('chain') or []] + [s['chain'] for s in self.end]
        for chain in chains:
            for cond, pos in chain:
                a = atom(cond)
                if not (a and a[0]):
                    continue
                low = [w.casefold() for w in a[0]]
                if 'getdistance' not in low or low.index('getdistance') + 1 >= len(low):
                    continue
                name = a[0][low.index('getdistance') + 1].strip('"')
                key = name.casefold()
                if key in seen or key == 'player' or self.game.kind(key) in ('NPC_', 'CREA'):
                    continue
                seen.add(key)
                row, count = self.game.placement(key)
                if not row or not self.inside(row):
                    continue
                out.append((row['reference'], row['id'], row['position']))
        return out

    def inside(self, row):
        """Whether placement ROW is in this map."""
        if row['interior']:
            return bool(self.cell and self.cell[0] == 'room' and row['cell'].casefold() == self.cell[2])
        return bool(self.cell and self.cell[0] == 'ext' and
                    max(abs(row['cell'][0] - self.cell[1][0]), abs(row['cell'][1] - self.cell[1][1])) <= 2)

    def final_point(self):
        """A follow's final point (AIFollow TARGET DURATION X Y Z, AIFollowCell TARGET CELL DURATION X Y Z), None
        when it has none."""
        args = (self.result or self.start or {}).get('args', [])
        kind = (self.result or self.start or {}).get('kind', '')
        first = {'aifollow': 2, 'aifollowcell': 3}.get(kind)
        if first is None or len(args) < first + 3:
            return None
        try:
            nums = [float(a) for a in args[first:first + 3]]
        except ValueError:
            return None
        return nums if any(nums) else None

    def walk_to(self):
        """Where the player walks once a follow or an escort has started: to the actor or the place the ending
        branch waits for (GetDistance), to an escort's destination or a follow's final point in this map, else 1024
        units on."""
        for s in self.end:
            for cond, pos in s['chain']:
                a = atom(cond)
                if pos and a and a[0] and len(a[0]) >= 2 and a[0][0].casefold() == 'getdistance':
                    target = self.actor(a[0][1])
                    if target:
                        return target[2]
        args = (self.result or self.start or {}).get('args', [])
        kind = (self.result or self.start or {}).get('kind', '')
        if kind in ('aiescort', 'aiescortcell') and len(args) >= 5:
            try:
                nums = [float(a) for a in args[-4:-1]] if kind == 'aiescort' else [float(a) for a in args[-4:-1]]
                return nums
            except ValueError:
                pass
        final = self.final_point()
        if not final and kind in ('aifollow', 'aifollowcell'):
            try:
                hours = float(args[{'aifollow': 1, 'aifollowcell': 2}[kind]])
            except (IndexError, ValueError):
                hours = 0.0
            if hours <= 0:
                self.outside = 'its follow has no duration and its final point is 0 0 0, so it never ends by itself ' \
                               '(OpenMW aifollow.cpp: done only near the final point or when the duration runs out)'
        if final:
            home = self.home['position']
            cell = args[1].strip('"').casefold() if kind == 'aifollowcell' and len(args) > 1 else None
            if cell is None and self.cell[0] == 'ext' and \
                    max(abs(final[0] - home[0]), abs(final[1] - home[1])) <= 2.5 * CELL:
                return final
            if self.cell[0] == 'room' and (cell is None or cell == self.cell[2]) and math.dist(final[:2], home[:2]) <= 4096:
                return final
            self.outside = 'its follow ends at %g %g %g%s, outside this map (a cell change)' % (
                *final, ' in %s' % args[1].strip('"') if cell else '')
        at = self.mover[2]
        return [at[0], at[1] + 1024, at[2]]


# ---------------------------------------------------------------------------------------------- the levels
LEVELS = ('runs', 'started', 'moved', 'arrived', 'saw end')
NA = 'n/a'


def levels(case, out):
    """{level: frame or None} from the bench's OUT lines for CASE, with the stop reason."""
    lines = out.splitlines()
    ref = case.mover[0] if case.mover else None
    owner = case.owner['reference'] if case.owner else 0
    got = {}
    runs = [l for l in lines if l.startswith('run ') and int(l.split()[2]) == case.script and
            (int(l.split()[3]) == owner or not owner)]
    got['runs'] = int(runs[0].split()[1]) if runs else None
    calls = [l.split() for l in lines if l.startswith('call ')]
    kinds = ('travel', 'follow', 'package')
    if case.start and case.start['kind'] == 'aiwander' and not case.result:
        kinds = ('wander',)
    started = [c for c in calls if c[2] in kinds and c[-1] == '1' and (ref is None or c[3] == str(ref))]
    got['started'] = int(started[0][1]) if started else None
    got['package'] = ' '.join(started[0][2:]) if started else None
    moved = [l.split() for l in lines if l.startswith('moved ') and (ref is None or l.split()[2] == str(ref))]
    got['moved'] = next((int(m[1]) for m in moved if got['started'] is not None and int(m[1]) >= got['started']), None)
    if got['moved'] is None and started and started[0][2] == 'wander' and started[0][5] == '0':
        got['moved'] = NA            # AIWander with distance 0: it stands and idles where it is
    if got['moved'] is None and started and started[0][2] == 'travel' and \
            math.dist([float(v) for v in started[0][5:8]], [float(v) for v in started[0][9:12]]) < 8:
        got['moved'] = NA            # AITravel to where it already stands (the script placed it there): done at once
    beside = False
    if got['moved'] is None and started and started[0][2] == 'follow' and started[0][5] != 'player':
        at = {l.split()[1]: [float(v) for v in l.split()[3:5]] for l in lines if l.startswith('actor ')}
        if ref is not None and str(ref) in at and started[0][5] in at and \
                math.dist(at[str(ref)], at[started[0][5]]) < 48:
            got['moved'] = NA        # it follows an actor that stands, already within its follow distance
            beside = True
    arrived = None
    first = got['started'] or 0
    pkgs = [l.split() for l in lines if l.startswith('pkg ') and l.split()[2] == str(ref) and int(l.split()[1]) >= first]
    if started and started[0][2] in ('travel', 'package', 'follow'):
        # a travel or an escort: its done flag; a follow: its done flag (one with a destination or hours) or the
        # follower up at its target
        done = [p for p in pkgs if p[6] == '1' and p[4] in ('1', '2', '3')]
        near = [l.split() for l in lines if l.startswith('near ') and l.split()[2] == str(ref)]
        frames = [int(done[0][1])] if done else []
        if started[0][2] == 'follow' or started[0][5:6] == ['3']:
            frames += [int(near[0][1])] if near else []
        arrived = min(frames) if frames else (NA if beside else None)
    elif started and started[0][2] == 'wander':
        done = [p for p in pkgs if p[6] == '1' and p[4] == '0']
        arrived = int(done[0][1]) if done else NA      # a wander without a duration never ends
    got['arrived'] = arrived
    got['saw end'] = saw_end(case, lines, got) if case.end else (NA if got['started'] is not None else None)
    stubs = sorted(((l.split()[1], int(l.split()[2])) for l in lines if l.startswith('stub ')), key=lambda s: -s[1])
    got['stubs'] = stubs
    # what the script itself read of the package (its trace): GetCurrentAIPackage's values once the package started,
    # and the first frame it read the started package's kind
    want = {'travel': 1, 'follow': 3, 'wander': 0}.get((got['package'] or 'none').split()[0])
    if got['package'] and got['package'].split()[0] == 'package':
        want = int(got['package'].split()[3])
    reads, seen = set(), None
    for l in lines:
        if l.startswith('trace ') and got['started'] is not None and int(l.split()[1]) >= got['started']:
            for v in re.findall(r'\bpackage=(-?\d+)', l):
                reads.add(int(v))
                if int(v) == want and seen is None:
                    seen = int(l.split()[1])
    got['reads'] = sorted(reads)
    got['sees package'] = seen
    got['reads after'] = sorted({int(v) for l in lines if l.startswith('trace ') and isinstance(got['arrived'], int) and
                                 int(l.split()[1]) > got['arrived'] for v in re.findall(r'\bpackage=(-?\d+)', l)})
    got['enabled'] = [int(l.split()[3]) for l in lines if l.startswith('set ') and l.split()[2] == 'enable' and
                      l.split()[5] == '1']
    got['errors'] = [l for l in lines if l.startswith('error ') or l.startswith('bench:')]
    # for the stop reason: the mover disabled at the end; another package started on it before it arrived; how far
    # it stands from the player (map units) at the end
    off = [l.split() for l in lines if l.startswith('disabled ') and l.split()[2] == str(ref)]
    got['disabled'] = bool(off) and off[-1][3] == '1'
    later = [c for c in calls if ref is not None and c[3] == str(ref) and got['started'] is not None and
             int(c[1]) > got['started'] and (got['arrived'] in (None, NA) or int(c[1]) < got['arrived'])]
    got['replaced'] = '%s at frame %s' % (later[0][2], later[0][1]) if later else None
    at = [l.split() for l in lines if l.startswith('actor ') and l.split()[1] == str(ref)]
    got['away'] = None
    if at and case.player_at:
        got['away'] = round(math.dist([float(v) for v in at[-1][3:5]], case.player_at[:2]))
    return got


def saw_end(case, lines, got):
    if not case.end or got['started'] is None:
        return None
    after = got['arrived'] if isinstance(got['arrived'], int) else got['started']
    ends = [s['chain'] for s in case.end]

    def effects(statements):
        out = []
        for s in statements:
            m = SET.match(s['line'])
            if m and m.group('var').casefold() in case.locals:
                letter, slot = case.locals[m.group('var').casefold()]
                out.append(('local', slot, _bits(letter, float(m.group('value')))))
            j = re.match(r'^journal\s*,?\s*"?([\w\' ]+?)"?\s*,?\s+(\d+)\s*$', s['line'], flags=re.I)
            if j:
                out.append(('journal', j.group(1).strip().casefold(), int(j.group(2))))
            c = AI_CALL.match(s['line'])
            if c:
                who = (c.group('who') or '').strip()
                actor = case.actor(who) if who else case.mover
                out.append(('call', {'aiwander': 'wander', 'aitravel': 'travel', 'aifollow': 'follow'}.get(
                    c.group('kind').casefold(), 'package'), actor[0] if actor else None))
        return out
    # the ending's own effects: a journal entry, a value or a call no other branch of the script makes (the same
    # 'set followNow to 0' in another branch proves nothing); when none is its own, its journal entries and calls,
    # and only then its values
    mine = effects(case.end)
    others = set(effects([s for s in case.statements if s['chain'] not in ends]))
    want = [x for x in mine if x not in others] or [x for x in mine if x[0] != 'local'] or mine
    before = {}
    for l in lines:
        w = l.split()
        if not w or len(w) < 2 or not w[1].lstrip('-').isdigit():
            continue
        if w[0] == 'local' and int(w[2]) == case.script:
            cells = [int(v) for v in w[6:]]
            if int(w[1]) >= after:
                for kind, slot, bits in (x for x in want if x[0] == 'local'):
                    if slot < len(cells) and cells[slot] == bits and before.get(slot) != bits:
                        return int(w[1])
            before = dict(enumerate(cells))
            continue
        if int(w[1]) < after:
            continue
        if w[0] == 'journal' and len(w) >= 4:
            for kind, quest, index in (x for x in want if x[0] == 'journal'):
                if w[2].casefold() == quest and w[3] == str(index):
                    return int(w[1])
        if w[0] == 'call' and w[-1] == '1':
            for kind, what, actor in (x for x in want if x[0] == 'call'):
                if w[2] == what and (actor is None or w[3] == str(actor)) and int(w[1]) > got['started']:
                    return int(w[1])
    return None


ROUTINE_TESTS = ('getaipackagedone', 'getcurrentaipackage', 'menumode', 'getsecondspassed', 'gethealth')


def end_conditions(case):
    """The conditions of the ending branch beyond the routine's own tests and the guards every run of the routine
    passes (a cell change, a distance, a journal index)."""
    start = {c for c, _ in (case.start or {}).get('chain', [])}
    ends = [s['chain'] for s in case.end]
    for s in case.statements:        # the guards in front of the routine's running test (GetCurrentAIPackage)
        chain = s['chain']
        if chain in ends:
            continue
        k = next((i for i, (c, _) in enumerate(chain) if _is(c, 'getcurrentaipackage')), None)
        if k is not None:
            start |= {c for c, _ in chain[:k]}
            break
    out = []
    for s in case.end:
        for cond, pos in s['chain']:
            a = atom(cond)
            if (a and a[0] and a[0][-1].casefold() in ROUTINE_TESTS) or cond in start:
                continue
            text = ('' if pos else 'not ') + re.sub(r'\s+', ' ', cond.strip())
            if text not in out:
                out.append(text)
    return out


def in_play(case):
    """What only play can show for this routine: dialogue, combat, a cell change, a save and a load."""
    text = case.text.casefold()
    kinds = []
    if case.result or re.search(r'\b(forcegreeting|choice|addtopic)\b', text):
        kinds.append('dialogue')
    if re.search(r'\b(startcombat|ondeath|getdeadcount|onknockout|onmurder|stopcombat)\b', text):
        kinds.append('combat')
    if re.search(r'\b(getpccell|aifollowcell|aiescortcell|positioncell|getinterior)\b', text):
        kinds.append('cell change')
    kind = (case.result or case.start or {}).get('kind', '')
    if kind.startswith(('aifollow', 'aiescort')) or (case.end and kind == 'aitravel'):
        kinds.append('save/load')
    return kinds


def reason(case, got):
    if case.needs and got.get('runs') is None:
        return '; '.join(case.needs)
    if got.get('runs') is None:
        return 'its instance never ran'
    if got.get('started') is None:
        more = case.needs + case.near
        return 'no package started' + (': needs ' + '; '.join(more) if more else '')
    if got.get('disabled'):
        return 'its actor was disabled again by a script at the declared stage (an earlier step of the quest ' \
               'enables it)'
    if got.get('moved') is None and got.get('away') is not None and got['away'] > PROCESSING:
        return 'its actor stands %d map units from the player, beyond the processing range (%d): a script moved it ' \
               'there' % (got['away'], PROCESSING)
    if got.get('moved') is None:
        return 'its actor did not move'
    if got.get('arrived') is None:
        if got.get('replaced'):
            return 'its script started another package on it (%s) before it arrived (a pause its script decides)' \
                % got['replaced']
        return 'its actor did not arrive in %d s' % (FRAMES * FRAME)
    if got.get('saw end') is None:
        more = end_conditions(case)
        reads_done = any(_is(c, 'getaipackagedone') for s in case.end for c, _ in s['chain'])
        asks = sorted({int(atom(c)[2]) for s in case.end for c, pos in s['chain']
                       if pos and _is(c, 'getcurrentaipackage') and atom(c)[1] == '=='})
        after = got.get('reads after') or []
        if asks and after and not set(asks) & set(after):
            return 'its ending branch never ran: once the package ended its script read GetCurrentAIPackage %s, ' \
                   'where its ending asks %s' % ('/'.join(map(str, after)), '/'.join(map(str, asks)))
        return 'its ending branch never ran' + (': ' + case.outside if case.outside and reads_done else '') + \
            (' (it also asks: ' + '; '.join(more) + ')' if more else '') + \
            (' (needs ' + '; '.join(case.needs) + ')' if case.needs else '')
    return ''


def level_of(got):
    """The highest level reached in order (a level that does not apply, NA, counts as passed), and whether every
    level that applies was reached."""
    n = 1
    for k, name in enumerate(LEVELS):
        if got.get(name) is None:
            break
        n = k + 2
    return n


def level_text(got):
    n = got['level']
    na = [str(k + 2) for k, name in enumerate(LEVELS) if got.get(name) == NA]
    return '%d%s' % (n, (' (%s n/a)' % ','.join(na)) if na else '')


def run_case(exe, case, data, work):
    text = case.scenario(data)
    if text is None:
        return {'level': 1, 'text': '1', 'reason': '; '.join(case.needs), 'lines': ''}
    path = Path(work) / ('%s.txt' % re.sub(r'\W', '_', case.sid))
    path.write_text(text, encoding='utf-8')
    r = subprocess.run([str(exe), str(path)], capture_output=True, text=True, timeout=600)
    out = r.stdout + r.stderr
    got = levels(case, out)
    got['rc'] = r.returncode
    got['level'] = level_of(got)
    got['text'] = level_text(got)
    got['reason'] = reason(case, got) if got['level'] < 6 else ''
    if r.returncode:
        got['reason'] = ('the bench stopped (%d): ' % r.returncode) + got['reason']
    got['lines'] = out
    return got


def sweep(work, only=None, keep=False, jobs=4):
    data = data_folder()
    if data is None:
        raise SystemExit('routine bench: no masters (AMIWIND_DATA_FILES)')
    work = Path(work)
    t0 = time.time()
    game = Game(data, work / 'data')
    exe = {'line': build_bench(work / 'line'), 'old': build_bench(work / 'old', old=True)}
    print('routine bench: tables and programs in %.0f s' % (time.time() - t0), flush=True)
    cases = [Case(game, sid) for sid in only or game.ai_scripts()]
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        return list(pool.map(lambda case: one(case, exe, work, keep), cases))


def one(case, exe, work, keep):
    sid = case.sid
    if True:
        row = {'id': sid, 'actor': case.mover[3] if case.mover else (case.owner['id'] if case.owner else ''),
               'cell': case.cell[3] if case.cell and case.cell[0] == 'room' else
               ('exterior %d,%d' % case.cell[1] if case.cell else ''),
               'routine': (case.result['kind'] + ' (dialogue answer)') if case.result else
               (case.start['kind'] if case.start else ''),
               'preconditions': ['%s %s = %g' % (k[0], k[1], v) for k, v in case.pre] +
               (['the dialogue answer of %s that starts it' % case.result['speaker']] if case.result else []),
               'needs': case.needs, 'notes': case.notes, 'in_play': in_play(case),
               'end_asks': end_conditions(case)}
        for variant in ('line', 'old'):
            got = run_case(exe[variant], case, work / 'data', work / variant)
            row[variant] = {k: got.get(k) for k in ('level', 'text', 'reason', 'package', 'runs', 'started', 'moved',
                                                     'arrived', 'saw end', 'rc', 'errors', 'reads', 'sees package',
                                                     'reads after', 'enabled')}
            row[variant]['stubs'] = (got.get('stubs') or [])[:8]
            if keep:
                (work / variant / ('%s.out' % re.sub(r'\W', '_', sid))).write_text(got.get('lines', ''), encoding='utf-8')
        print('%-28s line %-10s old %-10s %s' % (sid, row['line']['text'], row['old']['text'],
                                                 row['line']['reason'] or row['old']['reason']), flush=True)
    return row


# ---------------------------------------------------------------------------------------------- the follow matrix
# FOLLOW-DONE-READS-AS-TRAVEL-74: the fourteen scripts of the base game whose ending asks GetAIPackageDone inside
# GetCurrentAIPackage == 3, each in three cases on fresh state:
#   A  the follow ends by itself (Current 3, Done 1) with the script's other way to its end (its fallback) false;
#   B  the follow still runs (3 / 0) with the fallback true;
#   C  the follow still runs (3 / 0) with the fallback false: no ending.
# The follow is started on the actor as a dialogue's AIFollow Player starts it, without its final point (so it never
# arrives by itself in B and C); in A it is given again with a duration of 0.02 game hours once the script has read it
# running, and ends by that duration (OpenMW aifollow.cpp: the duration ran out), on whatever map the case needs.
# Places: 'home' the actor's own placement; ('room', CELL) the room CELL (the actor at X Y in it, default 0 0); ('ext',
# X, Y) an exterior with the actor at X Y (game units). A distance target stands D game units from the actor along +X.
# assabaScript's fallback asks xPos > 84700 and, inside it, xPos < 83700: no X passes both, in the original's source and
# its compiled code alike (and xPos is a short). That is the original's, kept as it is: its B case expects no ending.
BALMORA = ('ext', -20000.0, -12000.0)          # exterior cell -3,-2 (Balmora)
# The distance cases stand near the world's origin (small map coordinates), their scripts ask no cell. The distance
# target stands still (placed as a plain reference, no package of its own), so the distance is the case's input.
# The engine's GetDistance reads up to about 0.17 % short (mathlib Length: the fast inverse square root, one Newton
# round; 300 reads 299.76, 400 reads 399.34, 600 reads 599.52), so a case that must stay OUTSIDE a "< D" line stands
# at D + 1 (OpenMW measures exactly: there D itself is outside). Inside a line, and outside a "<= 600", the plain
# values hold: 299, 399, 599, 600 inside; 601 outside 600.
NEAR_ORIGIN = ('ext', 1024.0, 1024.0)
FOLLOW_MATRIX = (
    # script, actor, quest, seed, goal, {local: value}, places (A, B, C), distance target (id, A, B, C), B completes
    ('assabaScript', 'assaba-bentus', 'IL_RescueHermit', 25, 30, {},
     (('ext', 84200.0, -3600.0), ('ext', 85000.0, -3600.0), ('ext', 84200.0, -3600.0)), None, False),
    ('dandsaScript', 'Dandsa', 'IL_Damsel', 50, 70, {}, (('room', 'Abernanit'), BALMORA, ('room', 'Abernanit')), None, True),
    ('FaluraScript', 'falura llervu', 'B3_ZainabBride', 45, 47, {},
     (BALMORA, ('room', "Zainab Camp, Ashkhan's Yurt"), BALMORA), None, True),
    ('hidesFootScript', 'hides_his_foot', 'HH_TwinLamps3', 50, 70, {},
     (('ext', 35000.0, 0.0), ('room', "Sterdecan's Farmhouse", 0.0, -39000.0), ('ext', 35000.0, 0.0)), None, True),
    ('HuleeyaFollow', 'huleeya', 'A1_7HuleeyaInformant', 18, 20, {},
     (('room', 'Vivec, Foreign Quarter Lower Waistworks'), ('room', "Vivec, Jobasha's Rare Books"),
      ('room', 'Vivec, Foreign Quarter Lower Waistworks')), None, True),
    ('itermerelScript', 'itermerel', 'MG_EscortScholar2', 50, 70, {},
     (BALMORA, ('room', 'Pelagiad, Halfway Tavern'), BALMORA), None, True),
    ('jsaddhaScript', 'j_saddha', 'HH_TwinLamps1', 50, 70, {}, (NEAR_ORIGIN,) * 3,
     ('galyn arvel', 301.0, 299.0, 301.0), True),
    ('mirpalFollow', 'sinnammu mirpal', 'B2_AhemmusaSafe', 10, 40, {},
     (('room', 'Ald Daedroth, Inner Shrine'),) * 3, ('active_dae_sheogorath_ad', 401.0, 399.0, 401.0), True),
    ('nartiseArobarScript', 'nartise arobar', 'HR_ArobarKidnap', 50, 70, {}, (NEAR_ORIGIN,) * 3,
     ('Gals Arethi', 601.0, 600.0, 601.0), True),
    ('ragashScript', 'ragash gra-shuzgub', 'IL_RescueRagash', 50, 70, {'state': 20},
     (('room', 'Gnisis, Arvs-Drelen'), BALMORA, ('room', 'Gnisis, Arvs-Drelen')), None, True),
    ('sapriusScript', 'saprius entius', 'IL_ProtectEntius', 50, 70, {},
     (BALMORA, ('room', 'Ebonheart, Hawkmoth Legion Garrison'), BALMORA), None, True),
    ('sondaaleFollow', 'sondaale of shimmerene', 'FG_Telasero', 50, 70, {},
     (('room', 'Telasero, Lower Level'), BALMORA, ('room', 'Telasero, Lower Level')), None, True),
    ('tarvynFollow', 'tarvyn faren', 'HH_EscortMerchant', 50, 70, {},
     (BALMORA, ('room', 'Pelagiad, Halfway Tavern'), BALMORA), None, True),
    ('tenyeminweFollow', 'tenyeminwe', 'MG_EscortScholar1', 30, 70, {}, (NEAR_ORIGIN,) * 3,
     ('Gals Arethi', 601.0, 599.0, 601.0), True),
)
# J'Saddha's script sets these three actors' followNow (1 while he follows, 0 at his ending)
LINKED = {'jsaddhascript': ('anes hlaren', 'garyn girith', 'sadal doren')}
MATRIX_SPACING = 100.0  # the player's distance from the follower (game units): it stands, facing the player
# AIWANDER-CENTRE-AT-SPAWN-NOT-HERE-74, case W: case A, but once the follow runs the player walks WANDER_AWAY game
# units south (away from the distance target and the linked actors) with the follower in tow; its follow ends there by
# its duration, and the Wander its script gives at the ending must stay around that spot (OpenMW aiwander.cpp: the
# centre is where the actor stands when the package starts), not walk back toward the spawn. The farthest it may go
# from there: the Wander's distance, the arrival tolerance (64) and a step's slack (48).
WANDER_AWAY = 1200.0
WANDER_SLACK = 64.0 + 48.0


def script_of(game, ident):
    """The script the record IDENT carries (folded), None without one."""
    key = ident.casefold()
    for r in list(game.data.references) + list(game.data.addon_references):
        if r['id'].casefold() == key and r.get('script'):
            return r['script']
    return None


def matrix_scenario(game, spec, case, data):
    """The bench's scenario of one case ('A', 'B', 'C', or 'W' the wander after A's ending) of a FOLLOW_MATRIX row, and
    its facts."""
    sid, ident, quest, seed, goal, seeds, places, target, _ = spec
    k = 'ABC'.index('A' if case == 'W' else case)
    place = places[k]
    row, _ = game.placement(ident)
    if not row:
        raise RuntimeError('%s is not placed' % ident)
    ref = row['reference']
    L = ['data %s' % data]
    if place == 'home':
        place = ('room', row['cell'], *row['position'][:2]) if row['interior'] else ('ext', *row['position'][:2])
    if place[0] == 'room':
        name = place[1]
        number = game.data.interior_numbers.get(name.casefold())
        if number is None:
            raise RuntimeError('no room %s' % name)
        L.append('map room %d %s' % (number, name.replace(' ', '|')))
        offset = (game.rooms.get(name.casefold()) or {}).get('offset')
        if offset:
            L.append('shift %g %g %g' % tuple(-v * 0.25 for v in offset))
        at = [place[2], place[3], 0.0] if len(place) > 3 else \
            [float(offset[0]), float(offset[1]), 0.0] if offset else [0.0, 0.0, 0.0]
    else:
        at = [place[1], place[2], 0.0]
        L.append('map ext %g %g %g' % (at[0], at[1], 2.5 * CELL))
    L.append('clock 12 0')
    L.append('player %g %g %g' % (at[0], at[1] - MATRIX_SPACING, at[2]))
    L.append('actor %d %s npc %g %g %g' % (ref, ident.replace(' ', '|'), *at))
    others = [ref]
    if target:
        tid, dist = target[0], target[1 + k]
        trow, _ = game.placement(tid)
        if not trow:
            raise RuntimeError('%s is not placed' % tid)
        # a still reference: its distance is the case's input (an actor would walk its own package)
        L.append('object %d %s %g %g %g' % (trow['reference'], tid.replace(' ', '|'), at[0] + dist, at[1], at[2]))
    linked = []
    # present for the script's member writes only (their followNow is a dialogue flag J'Saddha's script sets), 2000
    # units off: their own script starts a fight with him inside 1024
    for n, lid in enumerate(LINKED.get(sid.casefold(), ())):
        lrow, _ = game.placement(lid)
        if lrow:
            L.append('actor %d %s npc %g %g %g' % (lrow['reference'], lid.replace(' ', '|'), at[0] - 2000.0,
                                                   at[1] + 200.0 * n, at[2]))
            linked.append((lid, lrow['reference'], script_of(game, lid)))
            others.append(lrow['reference'])
    script = game.prog.scripts.index[sid.casefold()]
    L.append('watch %d %d' % (script, ref))
    for lid, lref, lsid in linked:
        if lsid and lsid in game.prog.scripts.index:
            L.append('watch %d %d' % (game.prog.scripts.index[lsid], lref))
    L.append('tick')
    L.append('trace %d' % ref)
    L += ['enable %d' % r for r in others]
    L.append('journal %s %d' % (quest.replace(' ', '|'), seed))
    local = game.prog.script_locals.get(sid.casefold(), {})
    for name, value in seeds.items():
        letter, slot = local[name.casefold()]
        L.append('local %d %d %d %d' % (ref, script, slot, _bits(letter, value)))
    L.append('follow %d 0' % ref)
    if case == 'W':
        # the follow runs; the player walks away with the follower (20 s, then 20 s to catch up); the follow ends there
        # by its duration, and its ending runs
        L += ['frames 40 %g' % FRAME,
              'moveplayer %g %g %g 20' % (at[0], at[1] - MATRIX_SPACING - WANDER_AWAY, at[2]),
              'frames 400 %g' % FRAME, 'follow %d 0 0.02' % ref, 'span %d' % ref, 'frames 1500 %g' % FRAME,
              'spanout %d' % ref]
    else:
        L.append('frames 40 %g' % FRAME)
        if case == 'A':
            L.append('follow %d 0 0.02' % ref)
        L.append('frames 160 %g' % FRAME)
    return '\n'.join(L) + '\n', {'ref': ref, 'script': script, 'locals': local, 'linked': linked, 'place': place,
                                 'at': at}


def matrix_result(game, spec, case, out, facts):
    """What one case did: the journal written, the package and done the script read at that tick, its followNow."""
    sid, ident, quest, seed, goal, seeds, places, target, b_completes = spec
    lines = out.splitlines()
    ref, script, local = facts['ref'], facts['script'], facts['locals']
    wrote = [l.split() for l in lines if l.startswith('journal ') and l.split()[2].casefold() == quest.casefold()]
    done_at = next((int(w[1]) for w in wrote if int(w[3]) == goal), None)
    traces = {int(l.split()[1]): l for l in lines if l.startswith('trace ')}
    at = traces.get(done_at) if done_at is not None else (traces[max(traces)] if traces else '')
    reads = dict(re.findall(r'\b(package|packagedone)=(-?\d+)', at or ''))
    cells = [l.split() for l in lines if l.startswith('local ') and l.split()[2] == str(script) and
             l.split()[3] == str(ref)]

    def value(name):
        if name.casefold() not in local or not cells:
            return None
        letter, slot = local[name.casefold()]
        bits = int(cells[-1][6 + slot])
        return round(struct.unpack('<f', struct.pack('<I', bits & 0xffffffff))[0], 2) if letter == 'f' else \
            (bits - (1 << 32) if bits >= 1 << 31 else bits)
    pkgs = [(int(w[1]), int(w[4]), int(w[6])) for w in (l.split() for l in lines) if w[0] == 'pkg' and w[2] == str(ref)]
    first = next((w for w in (l.split() for l in lines) if w[0] == 'pkg' and w[2] == str(ref)), None)
    last = next((w for w in (l.split() for l in lines) if w[0] == 'actor' and w[1] == str(ref) and w[2] == 'at'), None)
    drift = round(4 * math.hypot(float(last[3]) - float(first[8]), float(last[4]) - float(first[9])), 1) \
        if first and last else None
    calls = [' '.join(l.split()[2:5]) for l in lines if l.startswith('call ') and l.split()[3] == str(ref) and
             (done_at is None or int(l.split()[1]) >= done_at)]
    if case == 'W':
        # the ending ran, and the Wander it gave (if any) stayed around where the follow ended
        wanders = [l.split() for l in lines if l.startswith('call ') and l.split()[2] == 'wander' and
                   l.split()[3] == str(ref) and (done_at is None or int(l.split()[1]) >= done_at)]
        span = next((l.split() for l in reversed(lines) if l.startswith('spanout ')), None)
        far, now, home = (float(span[4]), float(span[6]), float(span[8])) if span else (None, None, None)
        distance = int(wanders[-1][5]) if wanders else None
        got = done_at is not None
        ok = got and far is not None and far <= (distance or 0) + WANDER_SLACK
        return {'case': case, 'expect': 'stays', 'got': ('stays' if ok else 'drifts') if got else 'no ending',
                'pass': ok, 'frame': done_at, 'wander': distance, 'farthest': far, 'now': now, 'from spawn': home,
                'package': pkgs[-1][1:] if pkgs else None}
    # A ends through the package's own end (the tick reads 3 / 1); B through the fallback (3 / 0); C not at all, still
    # following at the end
    route = {'A': ('3', '1'), 'B': ('3', '0')}.get(case)
    expect = {'A': True, 'B': b_completes, 'C': False}[case]
    got = done_at is not None
    via = (reads.get('package'), reads.get('packagedone'))
    ok = got == expect and (not got or via == route) and (case != 'C' or bool(pkgs) and pkgs[-1][1:] == (3, 0))
    row = {'case': case, 'expect': 'ending' if expect else 'no ending', 'got': 'ending' if got else 'no ending',
           'pass': ok, 'frame': done_at, 'reads': '%s/%s' % (reads.get('package', '-'),
                                                             reads.get('packagedone', '-')),
           'journal': '%d -> %s' % (seed, wrote[-1][3] if wrote else seed),
           'followNow': value('followNow'), 'followDone': value('followDone'), 'timer': value('timer'),
           'xPos': value('xPos'), 'yPos': value('yPos'),
           'package': pkgs[-1][1:] if pkgs else None, 'calls': calls[-2:], 'moved': drift}
    if facts['linked']:
        row['linked followNow'] = []
        for lid, lref, lsid in facts['linked']:
            lloc = game.prog.script_locals.get(lsid or '', {})
            lscript = game.prog.scripts.index.get(lsid) if lsid else None
            rows = [l.split() for l in lines if l.startswith('local ') and l.split()[2] == str(lscript) and
                    l.split()[3] == str(lref)]
            slot = (lloc.get('follownow') or (None, None))[1]
            row['linked followNow'].append(int(rows[-1][6 + slot]) if rows and slot is not None else None)
    return row


def follow_matrix(work, jobs=4, only=None, game=None, exe=None, cases='ABC'):
    """Every case (of CASES) of FOLLOW_MATRIX on the engine tree SRC (or the bench EXE); rows of matrix_result."""
    data = data_folder()
    if data is None:
        raise SystemExit('routine bench: no masters (AMIWIND_DATA_FILES)')
    work = Path(work)
    game = game or Game(data, work / 'data')
    (work / 'matrix').mkdir(parents=True, exist_ok=True)
    exe = exe or build_bench(work / 'matrix')
    jobs_list = [(spec, case) for spec in FOLLOW_MATRIX if not only or spec[0] in only for case in cases]

    def run(item):
        spec, case = item
        try:
            text, facts = matrix_scenario(game, spec, case, game.out)
        except (RuntimeError, KeyError) as e:
            return {'script': spec[0], 'case': case, 'pass': False, 'got': 'not run: %s' % e}
        path = work / 'matrix' / ('%s_%s.txt' % (spec[0], case))
        path.write_text(text, encoding='utf-8')
        r = subprocess.run([str(exe), str(path)], capture_output=True, text=True, timeout=600)
        (work / 'matrix' / ('%s_%s.out' % (spec[0], case))).write_text(r.stdout + r.stderr, encoding='utf-8')
        row = matrix_result(game, spec, case, r.stdout, facts)
        row.update({'script': spec[0], 'rc': r.returncode})
        return row
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        return list(pool.map(run, jobs_list))


def main(argv=None):
    p = argparse.ArgumentParser(description='the scripted-routine bench')
    p.add_argument('--sweep', action='store_true')
    p.add_argument('--matrix', action='store_true', help='the follow-completion matrix (FOLLOW_MATRIX)')
    p.add_argument('--cases', default='ABC', help="the matrix's cases (A B C; W: the Wander after A's ending)")
    p.add_argument('--only', nargs='*')
    p.add_argument('--work', type=Path)
    p.add_argument('--out', type=Path)
    p.add_argument('--jobs', type=int, default=4)
    a = p.parse_args(argv)
    work = a.work or Path(tempfile.mkdtemp(prefix='aw-routine-bench-'))
    if a.matrix:
        rows = follow_matrix(work, a.jobs, a.only, cases=a.cases)
        for r in rows:
            print('%-20s %s %-9s %-9s %-4s %s' % (r['script'], r['case'], r.get('expect', ''), r['got'],
                                                 'PASS' if r['pass'] else 'FAIL',
                                                 {k: v for k, v in r.items() if k not in ('script', 'case', 'expect',
                                                                                          'got', 'pass')}))
        if a.out:
            a.out.write_text(json.dumps(rows, indent=1), encoding='utf-8')
        return 0
    rows = sweep(work, a.only, keep=True, jobs=a.jobs)
    if a.out:
        a.out.write_text(json.dumps(rows, indent=1), encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main())
