#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Every magic effect of the game, one row each (docs/MAGIC_EFFECTS.md "Every effect").

docs/magic-parity.json is the table's data; the "Every effect" block of docs/MAGIC_EFFECTS.md is rendered from it. Each
row joins four kinds of fact, and its state is computed from them, never written by hand:

  masters    the effect's record in the three masters (MGEF: its school, base cost, whether spellmaking and enchanting
             may use it, the masters that hold it) and how often the game data gives it, by source: spells, powers,
             abilities, diseases, blights, curses, scrolls (Cast Once), enchantments used or on strike, constant
             effects, potions, ingredients. Read with --data-files (the game's own data, never stored in the repository:
             only these numbers and the effect names are kept).
  reference  where OpenMW names the effect (its apps/openmw sources: the file and the function), read with --openmw.
  engine     what the engine does with it, read from engine/aga/src each time: the stat it moves (AW_EffectKind), a
             summon (AW_EffectSummon), the resistance it gives or meets (AW_CastResistEffects), the disease kind it
             resists or weakens when a blow passes one on (AW_CastDiseaseEffects), by a small native probe of those
             pure functions, and every function that names it, in a read of its magnitude or a comparison;
             also the builder's own uses (tools/prepare_*.py: a race's or birthsign's bonus set when the character is
             made, the level-up's Stunted Magicka), which act without the engine reading the effect.
  evidence   config/magic-parity-evidence.json: the tests that prove it (each must exist and carry the named test), the
             sightings in play typed before the casting tracker (the version and the date; kept, marked "hand"), and
             the parts known missing, each tied to an open register entry or to the OpenMW place (one of the row's
             reference places) the engine has no counterpart of.
  casts      the casting tracker's sealed tries (tools/magic_casting.py, tests/magic/casts.json): an effect that
             passed in the last try of a spell, power or scroll is a sighting in play ("from": "casts"); one that
             failed is a part known missing. A sighting dated after HAND_UNTIL comes only from there.

The state of a row:
  missing      the engine does nothing with it: it may land on an actor, but nothing moves or reads it;
  partial      the engine acts on it, but a part is missing: an open register entry the evidence names, or the game data
               gives it through always-active spells (abilities, diseases, blights, curses) while the engine reads
               only the active effects for it;
  engine       in the engine, not checked in play: it acts and nothing is known missing, but no sighting is recorded;
  works        it acts, nothing is known missing, and a sighting in play is recorded.

Usage (inside the project containers; --data-files and --openmw only for the parts they read):
  magic_parity.py write [--data-files DIR] [--openmw DIR]   the JSON (the masters and the reference parts are kept
                                                            from the file when not given), then the page block
  magic_parity.py render       the page block from the JSON
  magic_parity.py check        fail when the engine part differs from the code, the evidence does not hold, or the
                               states, the counts or the page block are stale
  magic_parity.py show KEY     one row (its number, its OpenMW name or its game name)
"""
import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(1, str(ROOT / 'tools'))
import build_scratch  # noqa: E402

DATA = ROOT / 'docs' / 'magic-parity.json'
EVIDENCE = ROOT / 'config' / 'magic-parity-evidence.json'
PAGE = ROOT / 'docs' / 'MAGIC_EFFECTS.md'
BUGS = ROOT / 'docs' / 'bugs' / 'bugs.json'
SRC = ROOT / 'engine' / 'aga' / 'src'
FORMAT = 'aw-magic-parity-1'
# MAGIC-CAST-TRACKER-74: from this date a sighting in play comes from the casting tracker's sealed tries
# (tools/magic_casting.py, tests/magic/casts.json), never typed into the evidence file; the ones typed before stay,
# marked "hand"
HAND_UNTIL = '2026-12-15'
EFFECTS = 143                     # the game's magic effect numbers 0..142 (aw_effects.h AW_EFFECT_COUNT)
MASTERS = ('Morrowind.esm', 'Tribunal.esm', 'Bloodmoon.esm')
SCHOOLS = ('Alteration', 'Conjuration', 'Destruction', 'Illusion', 'Mysticism', 'Restoration')
STATES = ('works', 'engine', 'partial', 'missing')
STATE_LABEL = {'works': 'works', 'engine': 'in the engine, not checked in play', 'partial': 'partial',
               'missing': 'missing'}
BLOCK_START = '<!-- every effect start -->'
BLOCK_END = '<!-- every effect end -->'
# the sources, in the order the page lists them: the SPEL types (0 spell, 1 ability, 2 blight, 3 disease, 4 curse,
# 5 power), the ENCH types (0 Cast Once: the scrolls, 1 on strike, 2 when used, 3 constant), ALCH, INGR
SOURCES = ('spell', 'power', 'scroll', 'used', 'strike', 'constant', 'potion', 'ingredient',
           'ability', 'disease', 'blight', 'curse')
SPELL_TYPES = {0: 'spell', 1: 'ability', 2: 'blight', 3: 'disease', 4: 'curse', 5: 'power'}
ENCH_TYPES = {0: 'scroll', 1: 'strike', 2: 'used', 3: 'constant'}
ALWAYS_ACTIVE = ('ability', 'disease', 'blight', 'curse')
# the stat groups and kinds of AW_EffectKind (aw_effects.h)
GROUPS = ('an attribute', 'health', 'magicka', 'fatigue', 'a skill')
KINDS = ('Drain', 'Damage', 'Restore', 'Fortify')

# ---- the engine ----
# The calls that name an effect by its number: the index of the effect argument, and whether the read also counts the
# always-active spells of the actor's list (the combat layer's effect hook, aw_mwhost.c effect_magnitude_of, adds
# AW_ActorPassiveMagnitude to the active effects; AW_EffectsMagnitude reads the active effects alone).
CALLS = {'AW_EffectsMagnitude': (1, False), 'AW_EffectsHasOn': (1, False), 'AW_EffectsHas': (0, False),
         'AW_EffectsEnd': (2, False), 'aw_combat_effect_magnitude': (1, True), 'effect_magnitude_of': (1, True),
         'effect_rounded': (1, True), 'player_effect': (1, True), 'AW_ActorPassiveMagnitude': (1, True),
         'passive_of': (2, True)}
# The functions that only describe an effect (its class, its look, its display, how a fighter rates it): a name there
# is not something the engine does with the effect. The classes come from the probe instead.
DESCRIBE = frozenset({'AW_EffectKind', 'AW_EffectPerSecond', 'AW_EffectHarmful', 'AW_EffectSummon',
                      'AW_CastResistEffects', 'AW_CastDiseaseEffects',
                      'AW_CastUnreflectable',      # the fixed flag that keeps an effect from a Reflect (SPELL-EFFECTS-57)
                      'AW_SpellMagnitudeKind',     # the magic window's magnitude unit (points, feet, percent, levels)
                      'stats_readout'})            # the console's readout of an actor's stats
# Sources whose "effect" is not a magic effect (the demo camera's own effect numbers).
NOT_MAGIC = frozenset({'aw_demowind.c'})
PROBE_C = r'''
#include <stdio.h>
#include "aw_effects.h"
#include "aw_cast.h"
int main(void){
    int i;
    for(i=0;i<AW_EFFECT_COUNT;i++){
        int group=-1,kind=AW_EffectKind(i,&group),r=-1,w=-1,s=-1;
        AW_CastResistEffects(i,&r,&w,&s);
        printf("%d %d %d %d %d %d %d %d %d\n",i,kind,group,AW_EffectPerSecond(i),AW_EffectHarmful(i),AW_EffectSummon(i),
               r,w,s);
    }
    {   /* the resistance and the weakness a blow's disease meets, by its kind: a common disease (spell type 3), a blight
         * (type 2), a spell with the Corprus effect */
        static const int kinds[3][2]={{3,0},{2,0},{0,1}};
        for(i=0;i<3;i++){
            int r=-1,w=-1;
            AW_CastDiseaseEffects(kinds[i][0],kinds[i][1],&r,&w);
            printf("disease %d %d %d\n",i,r,w);
        }
    }
    printf("count %d\n",AW_EFFECT_COUNT);
    return 0;
}
'''
DISEASE_KINDS = ('Common Disease', 'Blight Disease', 'Corprus Disease')   # the probe's "disease" lines, in order


def strip_c(text):
    """TEXT with its comments and string literals blanked (newlines kept, so positions keep their lines)."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if text.startswith('/*', i):
            j = text.find('*/', i + 2)
            j = n if j < 0 else j + 2
            out.append(re.sub(r'[^\n]', ' ', text[i:j]))
            i = j
        elif text.startswith('//', i):
            j = text.find('\n', i)
            j = n if j < 0 else j
            out.append(' ' * (j - i))
            i = j
        elif c in '"\'':
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == '\\' else 1
            j = min(j + 1, n)
            out.append(c + re.sub(r'[^\n]', ' ', text[i + 1:j - 1]) + (c if j - 1 > i else ''))
            i = j
        else:
            out.append(c)
            i += 1
    return ''.join(out)


FUNC_RE = re.compile(r'^(?!(?:if|for|while|switch|return|else|do|case|typedef|struct|enum|union|extern)\b)'
                     r'[A-Za-z_][\w \t\*]*?\b([A-Za-z_]\w*)[ \t]*\(')


def functions_by_line(text):
    """The enclosing function's name for each line of TEXT (already stripped): the last definition that starts at the
    first column (our engine's style; a one-line body counts, a prototype ending in ';' does not), '' before the
    first."""
    names, current = [], ''
    for line in text.split('\n'):
        if line and not line[0].isspace() and not line.startswith('#'):
            m = FUNC_RE.match(line)
            body = line.rstrip()
            if m and '=' not in line.split('(')[0] and ('{' in body or not body.endswith(';')):
                current = m.group(1)
        names.append(current)
    return names


def constants():
    """The engine's names for effect numbers: AW_EFFECT_* and EFFECT_* defines and enum members whose value is an
    effect number, from every header and source of engine/aga/src."""
    found = {}
    for path in sorted(SRC.glob('aw_*.[ch]')):
        text = strip_c(path.read_text(encoding='utf-8', errors='replace'))
        for m in re.finditer(r'#define[ \t]+((?:AW_)?EFFECT_[A-Z0-9_]+)[ \t]+(\d+)\b', text):
            found[m.group(1)] = int(m.group(2))
        for m in re.finditer(r'\b(AW_EFFECT_[A-Z0-9_]+)\s*=\s*(\d+)\b', text):
            found[m.group(1)] = int(m.group(2))
    return {name: value for name, value in found.items() if 0 <= value < EFFECTS}


def split_args(text, start):
    """The top-level arguments of the call whose '(' is at START, and the position after its ')'."""
    depth, args, cur, i = 0, [], [], start
    while i < len(text):
        c = text[i]
        if c in '([{':
            depth += 1
            if depth > 1:
                cur.append(c)
        elif c in ')]}':
            depth -= 1
            if depth == 0:
                args.append(''.join(cur).strip())
                return args, i + 1
            cur.append(c)
        elif c == ',' and depth == 1:
            args.append(''.join(cur).strip())
            cur = []
        else:
            cur.append(c)
        i += 1
    return args, i


def effects_in(arg, names):
    """The effect numbers an argument names: every engine constant in it, or the argument itself as a number."""
    arg = arg.strip()
    if re.fullmatch(r'\d+', arg):
        value = int(arg)
        return [value] if value < EFFECTS else []
    return sorted({names[t] for t in re.findall(r'\b[A-Z_][A-Z0-9_]*\b', arg) if t in names})


def value_of(token, names):
    if token.isdigit():
        return int(token)
    return names.get(token)


def scan(src=SRC):
    """Every function of the engine that names an effect: {effect: {(file, function): {'read', 'always', 'compare'}}}."""
    names = constants()
    uses = {}

    def add(effect, where, how):
        if effect is None or not 0 <= effect < EFFECTS:
            return
        uses.setdefault(effect, {}).setdefault(where, set()).add(how)

    call_re = re.compile(r'\b(' + '|'.join(sorted(CALLS)) + r')\s*\(')
    lhs = r'[\w\]\[\.>-]*?\beffect'
    value = r'(AW_EFFECT_[A-Z0-9_]+|EFFECT_[A-Z0-9_]+|\d+)'
    compare_re = re.compile(lhs + r'\s*[!=]=\s*' + value + r'\b')
    range_re = re.compile(lhs + r'\s*>=\s*' + value + r'\s*&&\s*' + lhs + r'\s*<=\s*' + value + r'\b')
    for path in sorted(src.glob('aw_*.c')):
        if path.name in NOT_MAGIC:
            continue
        text = strip_c(path.read_text(encoding='utf-8', errors='replace'))
        owner = functions_by_line(text)
        starts = [0] + [m.end() for m in re.finditer('\n', text)]

        def function_at(pos):
            lo, hi = 0, len(starts) - 1
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if starts[mid] <= pos:
                    lo = mid
                else:
                    hi = mid - 1
            return owner[lo]

        for m in call_re.finditer(text):
            function = function_at(m.start())
            if function == m.group(1) or function in DESCRIBE:
                continue                                  # the reader's own definition
            index, always = CALLS[m.group(1)]
            args, _ = split_args(text, m.end() - 1)
            if index < len(args):
                for effect in effects_in(args[index], names):
                    add(effect, (path.name, function), 'always' if always else 'read')
        for m in compare_re.finditer(text):
            function = function_at(m.start())
            if function not in DESCRIBE:
                add(value_of(m.group(1), names), (path.name, function), 'compare')
        for m in range_re.finditer(text):
            function = function_at(m.start())
            lo, hi = value_of(m.group(1), names), value_of(m.group(2), names)
            if function not in DESCRIBE and lo is not None and hi is not None:
                for effect in range(lo, hi + 1):
                    add(effect, (path.name, function), 'compare')
    for where, effect in builder_uses():
        add(effect, where, 'builder')
    return uses


def builder_uses(tools=ROOT / 'tools'):
    """The image step's own uses of an effect number (tools/prepare_*.py): a comparison of an effect id with a number
    (effect_id == 84, effect_id in (79, 84)), or a module constant whose comment calls it a magic effect, where it is
    used. These are the parts the builder does for the engine from the game data (the character's starting magicka,
    the birthsigns that stunt magicka). A list of ((file, function), effect)."""
    out = []
    for path in sorted(tools.glob('prepare_*.py')):
        lines = path.read_text(encoding='utf-8', errors='replace').split('\n')
        consts = {}
        for line in lines:
            m = re.match(r'^([A-Z_][A-Z0-9_]*)\s*=\s*(\d+)\s*#.*\bmagic effect\b', line)
            if m and int(m.group(2)) < EFFECTS:
                consts[m.group(1)] = int(m.group(2))
        function = ''
        for line in lines:
            d = re.match(r'^\s*def (\w+)\(', line)
            if d:
                function = d.group(1)
            code = line.split('#')[0]
            found = [int(v) for v in re.findall(r'\beffect\w*\s*==\s*(\d+)\b', code)]
            for group in re.findall(r'\beffect\w*\s+in\s+\(([\d,\s]+)\)', code):
                found += [int(v) for v in re.findall(r'\d+', group)]
            if function and not re.match(r'^[A-Z_][A-Z0-9_]*\s*=', line):
                found += [v for k, v in consts.items() if re.search(r'\b' + k + r'\b', code)]
            for effect in found:
                if effect < EFFECTS:
                    out.append((('tools/' + path.name, function), effect))
    return out


def probe(src=SRC):
    """The pure classes of every effect, by compiling and running the probe against aw_effects.c and aw_cast_rules.c:
    a list of dicts by effect number. RuntimeError when no C compiler is there."""
    cc = shutil.which('cc') or shutil.which('gcc')
    if not cc:
        raise RuntimeError('a C compiler is needed for the engine probe (run inside the project containers)')
    # the project's scratch folder, never the system's temporary folder (tests/test_build_scratch.py)
    with build_scratch.scratch_dir(prefix='aw-magic-parity-', keep_on_failure=False) as tmp:
        (tmp / 'probe.c').write_text(PROBE_C, encoding='utf-8', newline='\n')
        built = subprocess.run([cc, '-std=gnu89', '-Wall', '-Werror', '-I' + str(src), str(tmp / 'probe.c'),
                                str(src / 'aw_effects.c'), str(src / 'aw_cast_rules.c'), '-lm', '-o', str(tmp / 'p')],
                               capture_output=True, text=True)
        if built.returncode:
            raise RuntimeError('the engine probe did not build:\n' + built.stdout + built.stderr)
        run = subprocess.run([str(tmp / 'p')], capture_output=True, text=True, check=True)
    rows, count, diseases = [], None, {}
    for line in run.stdout.split('\n'):
        parts = line.split()
        if parts[:1] == ['count']:
            count = int(parts[1])
        elif parts[:1] == ['disease'] and len(parts) == 4:
            k, r, w = map(int, parts[1:])
            for effect in (r, w):
                if 0 <= effect < EFFECTS:
                    diseases.setdefault(effect, []).append(DISEASE_KINDS[k])
        elif len(parts) == 9:
            i, kind, group, per_second, harmful, summon, r, w, s = map(int, parts)
            rows.append({'effect': i, 'kind': kind, 'group': group, 'per_second': per_second, 'harmful': harmful,
                         'summon': summon, 'resist': r, 'weakness': w, 'shield': s})
    if count != EFFECTS or len(rows) != EFFECTS:
        raise RuntimeError(f'the engine counts {count} effects, the table {EFFECTS}')
    for row in rows:   # COMBAT-BLOW-PASSES-NO-DISEASE-69: the disease kinds the effect resists or weakens against
        row['disease'] = sorted(diseases.get(row['effect'], []))
    return rows


def engine_part(src=SRC):
    """What the engine does with each effect: one dict per effect number (stable: function names, no line numbers)."""
    classes, uses = probe(src), scan(src)
    resisted_by = {}
    for row in classes:
        for field in ('resist', 'weakness', 'shield'):
            if row[field] >= 0:
                resisted_by.setdefault(row[field], []).append(row['effect'])
    out = []
    for row in classes:
        i = row['effect']
        named = [{'file': f, 'function': fn, 'how': sorted(how)} for (f, fn), how in sorted(uses.get(i, {}).items())]
        entry = {'effect': i, 'stat': None, 'summon': bool(row['summon']), 'per_second': bool(row['per_second']),
                 'harmful': bool(row['harmful']), 'resists': sorted(resisted_by.get(i, [])),
                 'resisted_by': [x for x in (row['resist'], row['weakness'], row['shield']) if x >= 0],
                 'diseases': row['disease'], 'named': named}
        if row['kind'] >= 0:
            entry['stat'] = {'kind': KINDS[row['kind']], 'group': GROUPS[row['group']]}
        out.append(entry)
    return out


def acts(engine):
    """1 when the engine does something with the effect: it moves a stat, summons, counts as a resistance (to an
    effect, or to a disease a blow passes on), or a function names it beyond the classes."""
    return bool(engine['stat'] or engine['summon'] or engine['resists'] or engine.get('diseases') or engine['named'])


def always_read(engine):
    """1 when the engine acts on the effect also as part of an always-active spell: a stat effect (aw_spellstore.c acts
    them), a resistance (AW_MwscriptLand adds AW_ActorPassiveMagnitude; a disease's, aw_mwhost.c disease_contact, reads
    effect_magnitude_of), or a read that counts the actor's list."""
    if engine['stat'] or engine['resists'] or engine.get('diseases'):
        return True
    return any('always' in n['how'] or 'builder' in n['how'] or n['file'] == 'aw_spellstore.c'
               for n in engine['named'])


# ---- the masters ----
def read_masters(data_files):
    """The masters part: per effect its record and its sources in the game data (later masters win, as the game
    loads them)."""
    from mwad.esm import records, subrecords, is_deleted
    from mwad.paths import child_ci

    def z(raw):
        return raw.split(b'\0')[0].decode('cp1252', 'replace')

    mgef, gmst, kinds = {}, {}, {'SPEL': {}, 'ENCH': {}, 'ALCH': {}, 'INGR': {}}
    for number, name in enumerate(MASTERS, 1):
        path = child_ci(Path(data_files), name, required=True)
        print(f'=== PHASE 1.{number}/{len(MASTERS)}: {name} ===', flush=True)
        seen = 0
        for kind, flags, payload in records(path.read_bytes()):
            if kind not in ('MGEF', 'GMST', 'SPEL', 'ENCH', 'ALCH', 'INGR'):
                continue
            fields = list(subrecords(payload))
            deleted = is_deleted(flags, fields)
            seen += 1
            if kind == 'MGEF':
                row = {}
                for tag, value in fields:
                    if tag == 'INDX':
                        row['index'] = struct.unpack('<i', value)[0]
                    elif tag == 'MEDT':
                        school, cost, mflags = struct.unpack_from('<ifi', value)
                        row.update(school=school, cost=cost, flags=mflags)
                if 'index' in row and 'school' in row and not deleted:
                    old = mgef.get(row['index'], {})
                    row['masters'] = old.get('masters', []) + [name]
                    mgef[row['index']] = row
                continue
            ident = next((z(v) for t, v in fields if t == 'NAME'), '')
            if not ident:
                continue
            if kind == 'GMST':
                text = next((z(v) for t, v in fields if t == 'STRV'), None)
                if text is not None and not deleted:
                    gmst[ident.casefold()] = text
                continue
            table = kinds[kind]
            if deleted:
                table.pop(ident.casefold(), None)
                continue
            if kind == 'INGR':
                data = next((v for t, v in fields if t == 'IRDT'), b'')
                effects = [e for e in struct.unpack_from('<4i', data, 8) if e >= 0] if len(data) >= 24 else []
                table[ident.casefold()] = ('ingredient', effects)
                continue
            effects = [struct.unpack_from('<h', v)[0] for t, v in fields if t == 'ENAM' and len(v) >= 24]
            if kind == 'SPEL':
                data = next((v for t, v in fields if t == 'SPDT'), b'')
                source = SPELL_TYPES.get(struct.unpack_from('<i', data)[0]) if len(data) >= 4 else None
            elif kind == 'ENCH':
                data = next((v for t, v in fields if t == 'ENDT'), b'')
                source = ENCH_TYPES.get(struct.unpack_from('<i', data)[0]) if len(data) >= 4 else None
            else:
                source = 'potion'
            if source:
                table[ident.casefold()] = (source, effects)
        print(f'  {seen} records read', flush=True)
    counts = {i: dict.fromkeys(SOURCES, 0) for i in range(EFFECTS)}
    for table in kinds.values():
        for source, effects in table.values():
            for effect in set(effects):
                if 0 <= effect < EFFECTS:
                    counts[effect][source] += 1
    from mwscript.codegen import EFFECT_NAMES
    out = []
    for i in range(EFFECTS):
        row = mgef.get(i)
        gmst_id = 'sEffect' + EFFECT_NAMES[i]
        entry = {'effect': i, 'gmst': gmst_id, 'name': gmst.get(gmst_id.casefold(), ''),
                 'masters': row['masters'] if row else [], 'sources': counts[i]}
        if row:
            entry.update(school=SCHOOLS[row['school']] if 0 <= row['school'] < len(SCHOOLS) else str(row['school']),
                         cost=round(row['cost'], 2), spellmaking=bool(row['flags'] & 0x200),
                         enchanting=bool(row['flags'] & 0x400))
        out.append(entry)
    return out


# ---- the reference ----
# A C++ function definition in OpenMW's style: a return type, the name (maybe qualified), its parameters, and the body's
# brace on the line after the parameters (or ending them); a call or a variable never has a type word before its name
# and a brace after it.
CPP_HEAD_RE = re.compile(r'^\s*(?:(?:static|inline|virtual|constexpr|explicit|friend)\s+)*'
                         r'(?!(?:return|else|new|delete|throw|case|goto|co_return|using|typedef|namespace)\b)'
                         r'[A-Za-z_][\w:<>,\*&]*(?:<[^()]*>)?[\*&]*\s+[\*&]*'
                         r'((?:[A-Za-z_]\w*::)*~?[A-Za-z_]\w*)\s*\(')
CPP_KEYWORDS = frozenset({'if', 'for', 'while', 'switch', 'catch', 'return', 'sizeof', 'decltype', 'static_assert'})


def cpp_functions_by_line(lines):
    """The enclosing function's name (unqualified) for each of LINES (already stripped of comments and strings)."""
    names, current, i = [], '', 0
    heads = {}
    for i, line in enumerate(lines):
        m = CPP_HEAD_RE.match(line)
        if not m or '=' in line[:m.start(1)] or m.group(1).split('::')[-1] in CPP_KEYWORDS:
            continue
        depth, j = 0, i
        while j < len(lines) and j < i + 8:
            depth += lines[j].count('(') - lines[j].count(')')
            if depth <= 0:
                break
            j += 1
        if depth > 0 or j >= len(lines):
            continue
        tail = lines[j][lines[j].rfind(')') + 1:].strip()
        after = next((lines[k].strip() for k in range(j + 1, min(j + 3, len(lines))) if lines[k].strip()), '')
        if tail.endswith('{') or (re.fullmatch(r'(const|override|final|noexcept|\s|->[\w:<>&\* ]+)*', tail) and
                                  after.startswith('{')):
            heads[i] = m.group(1).split('::')[-1]
    for i in range(len(lines)):
        current = heads.get(i, current)
        names.append(current)
    return names


def read_reference(openmw):
    """The reference part: per effect the places in OpenMW's game code (apps/openmw) that name it, as (file, function),
    and its OpenMW name (components/esm3/loadmgef.hpp, in the order of the effect numbers)."""
    openmw = Path(openmw)
    header = (openmw / 'components' / 'esm3' / 'loadmgef.hpp').read_text(encoding='utf-8')
    order = re.findall(r'static const StringRefId (\w+);', header)
    if len(order) != EFFECTS:
        raise RuntimeError(f'OpenMW names {len(order)} effects, the table {EFFECTS}')
    by_name = {name: i for i, name in enumerate(order)}
    places = {i: set() for i in range(EFFECTS)}
    files = sorted((openmw / 'apps' / 'openmw').rglob('*.cpp'))
    print(f'=== PHASE 2/2: {len(files)} OpenMW sources ===', flush=True)
    use_re = re.compile(r'MagicEffect::(' + '|'.join(sorted(order, key=len, reverse=True)) + r')\b')
    for path in files:
        raw = path.read_text(encoding='utf-8', errors='replace')
        if 'MagicEffect::' not in raw:
            continue
        lines = strip_c(raw).split('\n')
        owner = cpp_functions_by_line(lines)
        for line, current in zip(lines, owner):
            for u in use_re.finditer(line):
                places[by_name[u.group(1)]].add((path.relative_to(openmw).as_posix(), current or '(file scope)'))
    return [{'effect': i, 'openmw': order[i],
             'places': [{'file': f, 'function': fn} for f, fn in sorted(places[i])]} for i in range(EFFECTS)]


# ---- the evidence and the state ----
def load_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def register_states(path=BUGS):
    return {b['id']: b.get('state', '') for b in load_json(path)}


def check_evidence(evidence, rows, bugs=None):
    """Problems with the evidence file: an unknown effect, a test that is not there, a sighting without its version or
    date, a gap whose register entry is missing or no longer open. A list of lines."""
    bugs = register_states() if bugs is None else bugs
    problems = []
    known = {r['openmw']: r for r in rows}
    for key, ev in sorted(evidence.get('effects', {}).items()):
        if key not in known:
            problems.append(f'{key}: not an effect (the OpenMW names of docs/magic-parity.json)')
            continue
        for t in ev.get('tests', []):
            path = ROOT / t.get('file', '')
            if not t.get('file') or not path.is_file():
                problems.append(f'{key}: the test file {t.get("file")!r} is not there')
            elif t.get('test') and t['test'] not in path.read_text(encoding='utf-8', errors='replace'):
                problems.append(f'{key}: {t["file"]} has no {t["test"]!r}')
        for p in ev.get('play', []):
            if not re.fullmatch(r'v\d+\.\d+\.\d+(-dev\d+|-rc\d+)?', p.get('version', '')) or \
                    not re.fullmatch(r'\d{4}-\d{2}-\d{2}', p.get('date', '')) or not p.get('seen'):
                problems.append(f'{key}: a sighting needs version, date and what was seen: {p}')
            elif p['date'] > HAND_UNTIL:
                problems.append(f'{key}: a sighting after {HAND_UNTIL} is a sealed try of the casting tracker '
                                f'(tools/magic_casting.py try RUN), never typed here: {p}')
        places = {f"{p['file']} {p['function']}" for p in known[key]['reference']}
        for g in ev.get('gaps', []):
            if bool(g.get('register')) == bool(g.get('openmw')):
                problems.append(f'{key}: a gap names either an open register entry or the OpenMW place it lacks: {g}')
            elif g.get('register'):
                state = bugs.get(g['register'])
                if state is None:
                    problems.append(f'{key}: the gap names {g["register"]!r}, which is not in the register')
                elif state != 'open':
                    problems.append(f'{key}: the gap\'s register entry {g["register"]} is {state}: take the gap out of '
                                    f'{EVIDENCE.relative_to(ROOT).as_posix()} or name the open entry that holds it')
            elif g['openmw'] not in places:
                problems.append(f'{key}: the gap names {g["openmw"]!r}, which is not one of its OpenMW places')
            if not g.get('missing'):
                problems.append(f'{key}: a gap needs the line of what is missing')
    return problems


def cast_facts():
    """({effect number: {'play': [sighting], 'missing': [line]}}, problems) from the casting tracker's ledger
    (tools/magic_casting.py parity_facts: the passes and failures of the last try of each spell, power and scroll)."""
    import magic_casting
    rows, bad = magic_casting.ledger()
    if bad:
        return {}, ['the casting ledger is refused (tools/magic_casting.py check): ' + b for b in bad]
    return magic_casting.parity_facts(rows), []


def state_of(row, ev):
    """(state, what is missing) of one row from its facts: EV is the evidence file's entry, with the casting
    tracker's sightings and failures joined (play, cast_missing) when build() reads them."""
    engine, masters = row['engine'], row['masters']
    if not acts(engine):
        return 'missing', []
    missing = [g['missing'] for g in ev.get('gaps', [])] + list(ev.get('cast_missing', []))
    given_always = [s for s in ALWAYS_ACTIVE if masters['sources'].get(s)]
    if given_always and not always_read(engine):
        missing.append('the game data gives it through always-active spells (' + ', '.join(given_always) +
                       '), and the engine reads only the cast effects for it')
    if missing:
        return 'partial', missing
    if ev.get('play'):
        return 'works', []
    return 'engine', []


def build(masters, reference, engine, evidence, casts=None):
    """The table. CASTS: the casting tracker's facts by effect number (cast_facts); a sighting typed in the evidence
    file is kept, marked "hand": true; the tracker's carry "from": "casts"."""
    casts = casts or {}
    rows = []
    for i in range(EFFECTS):
        row = {'effect': i, 'openmw': reference[i]['openmw'], 'masters': masters[i], 'reference': reference[i]['places'],
               'engine': engine[i]}
        ev = evidence.get('effects', {}).get(row['openmw'], {})
        tracked = casts.get(i, {})
        row['tests'] = ev.get('tests', [])
        row['play'] = [dict(p, hand=True) for p in ev.get('play', [])] + list(tracked.get('play', []))
        joined = dict(ev, play=row['play'], cast_missing=tracked.get('missing', []))
        row['state'], row['missing'] = state_of(row, joined)
        rows.append(row)
    counts = {s: sum(r['state'] == s for r in rows) for s in STATES}
    return {'format': FORMAT, 'effects': EFFECTS, 'counts': counts, 'rows': rows}


# ---- the page ----
def code_places(engine):
    """The engine column: what it does, by function."""
    parts = []
    if engine['stat']:
        parts.append(f"{engine['stat']['kind']} of {engine['stat']['group']} (aw_effects.c `act`)")
    if engine['summon']:
        parts.append('summons its creature (aw_mwhost.c)')
    if engine['resists']:
        parts.append('a resistance (aw_cast_rules.c `AW_CastResistEffects`)')
    if engine.get('diseases'):
        parts.append('the chance a blow passes on a ' + ' or '.join(engine['diseases']) + ' (aw_cast_rules.c '
                     '`AW_CastDiseaseEffects`)')
    by_file = {}
    for n in engine['named']:
        by_file.setdefault(n['file'], []).append(n['function'])
    for f, fns in sorted(by_file.items()):
        parts.append(f + ' ' + ', '.join(f'`{fn}`' for fn in sorted(set(fns))))
    return '; '.join(parts) if parts else 'not in the engine'


def reference_places(places, most=3):
    if not places:
        return 'not named in its code'
    shown = [f"{p['file'].split('/')[-1]} `{p['function']}`" for p in places[:most]]
    more = len(places) - most
    return '; '.join(shown) + (f'; {more} more' if more > 0 else '')


def sources_text(sources):
    words = [f'{s} {sources[s]}' for s in SOURCES if sources.get(s)]
    return ', '.join(words) if words else 'none'


def render_block(data):
    c = data['counts']
    total = data['effects']
    lines = [BLOCK_START, '',
             f"**Works: {c['works']} of {total}.** In the engine, not checked in play: {c['engine']}. Partial: "
             f"{c['partial']}. Missing: {c['missing']}.", '',
             '| # | Effect | School, cost | What the engine does | OpenMW | In the game data | Tests | Seen in play '
             '| State |',
             '|---|---|---|---|---|---|---|---|---|']
    for r in data['rows']:
        m = r['masters']
        name = m.get('name') or r['openmw']
        school = f"{m.get('school', '-')}, {m['cost']:g}" if 'cost' in m else 'not in the masters'
        tests = ', '.join(sorted({t['file'].split('/')[-1] for t in r['tests']})) or 'none'
        play = '; '.join(f"{p['version']} ({p['date']}{', by hand' if p.get('hand') else ''}): {p['seen']}"
                         for p in r['play']) or 'no'
        state = STATE_LABEL[r['state']]
        if r['missing']:
            state += ': ' + '; '.join(r['missing'])
        lines.append(f"| {r['effect']} | {name} (`{r['openmw']}`) | {school} | {code_places(r['engine'])} | "
                     f"{reference_places(r['reference'])} | {sources_text(m['sources'])} | {tests} | {play} | "
                     f"{state} |")
    lines += ['', BLOCK_END]
    return '\n'.join(lines)


def write_page(data, page=PAGE):
    text = page.read_text(encoding='utf-8')
    if BLOCK_START not in text or BLOCK_END not in text:
        raise RuntimeError(f'{page.name} has no "Every effect" block ({BLOCK_START} ... {BLOCK_END})')
    head, rest = text.split(BLOCK_START, 1)
    _, tail = rest.split(BLOCK_END, 1)
    new = head + render_block(data) + tail
    if new != text:
        page.write_text(new, encoding='utf-8', newline='\n')
        return True
    return False


def dump(data):
    return json.dumps(data, indent=1, ensure_ascii=False) + '\n'


# ---- the commands ----
def cmd_write(args):
    old = load_json(DATA) if DATA.is_file() else None
    masters = read_masters(args.data_files) if args.data_files else (old and [r['masters'] for r in old['rows']])
    if not masters:
        raise SystemExit('magic_parity: no masters part yet: give --data-files')
    reference = read_reference(args.openmw) if args.openmw else \
        (old and [{'openmw': r['openmw'], 'places': r['reference']} for r in old['rows']])
    if not reference:
        raise SystemExit('magic_parity: no reference part yet: give --openmw')
    print('=== the engine: the probe and the scan ===', flush=True)
    engine = engine_part()
    evidence = load_json(EVIDENCE)
    casts, problems = cast_facts()
    data = build(masters, reference, engine, evidence, casts)
    problems += check_evidence(evidence, data['rows'])
    if problems:
        raise SystemExit('magic_parity: the evidence does not hold:\n  ' + '\n  '.join(problems))
    DATA.write_text(dump(data), encoding='utf-8', newline='\n')
    changed = write_page(data)
    c = data['counts']
    print(f"magic_parity: {DATA.relative_to(ROOT).as_posix()} written; page {'changed' if changed else 'unchanged'}; "
          f"works {c['works']}, in the engine {c['engine']}, partial {c['partial']}, missing {c['missing']} of "
          f"{data['effects']}")
    return 0


def cmd_render(args):
    data = load_json(DATA)
    print('magic_parity: page ' + ('changed' if write_page(data) else 'unchanged'))
    return 0


def check(data=None, page=PAGE):
    """Problems: the engine part against the code now, the evidence, the states and counts, the page block."""
    data = load_json(DATA) if data is None else data
    problems = []
    if data.get('format') != FORMAT or len(data.get('rows', [])) != EFFECTS:
        return [f'docs/magic-parity.json is not a {FORMAT} table of {EFFECTS} rows']
    from mwscript.codegen import EFFECT_NAMES
    if len(EFFECT_NAMES) != EFFECTS:
        problems.append(f'tools/mwscript/codegen.py names {len(EFFECT_NAMES)} effects, the table {EFFECTS}')
    try:
        engine = engine_part()
    except RuntimeError as error:
        engine = None
        problems.append(str(error))
    if engine is not None:
        for row, now in zip(data['rows'], engine):
            if row['engine'] != now:
                problems.append(f"effect {row['effect']} ({row['openmw']}): the engine part differs from the code; "
                                f"run tools/magic_parity.py write")
    evidence = load_json(EVIDENCE)
    problems += check_evidence(evidence, data['rows'])
    casts, bad = cast_facts()
    problems += bad
    rebuilt = build([r['masters'] for r in data['rows']],
                    [{'openmw': r['openmw'], 'places': r['reference']} for r in data['rows']],
                    engine if engine is not None else [r['engine'] for r in data['rows']], evidence, casts)
    if rebuilt != data:
        problems.append('docs/magic-parity.json is stale (states, counts or evidence): run tools/magic_parity.py write')
    text = page.read_text(encoding='utf-8')
    if render_block(data) not in text:
        problems.append(f'{page.name}: the "Every effect" block is stale: run tools/magic_parity.py render')
    return problems


def cmd_check(args):
    problems = check()
    for p in problems:
        print('magic_parity: ' + p)
    if problems:
        return 1
    c = load_json(DATA)['counts']
    print(f"magic_parity: ok: works {c['works']}, in the engine {c['engine']}, partial {c['partial']}, missing "
          f"{c['missing']} of {EFFECTS}")
    return 0


def cmd_show(args):
    data = load_json(DATA)
    key = args.key.casefold()
    for r in data['rows']:
        if key in (str(r['effect']), r['openmw'].casefold(), r['masters'].get('name', '').casefold()):
            print(json.dumps(r, indent=1, ensure_ascii=False))
            return 0
    print(f'magic_parity: no effect {args.key!r}')
    return 1


def cmd_scan(args):
    for effect, places in sorted(scan().items()):
        print(effect, '; '.join(f'{f} {fn} {sorted(how)}' for (f, fn), how in sorted(places.items())))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = parser.add_subparsers(dest='command', required=True)
    w = sub.add_parser('write')
    w.add_argument('--data-files')
    w.add_argument('--openmw')
    sub.add_parser('render')
    sub.add_parser('check')
    sub.add_parser('scan')
    s = sub.add_parser('show')
    s.add_argument('key')
    args = parser.parse_args(argv)
    return {'write': cmd_write, 'render': cmd_render, 'check': cmd_check, 'scan': cmd_scan,
            'show': cmd_show}[args.command](args)


if __name__ == '__main__':
    sys.exit(main())
