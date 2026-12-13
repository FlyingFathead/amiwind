#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The stats gym's reference model (STATS-GYM-73; docs/STATS_GYM.md): reads a gym log (saves/gym-NNN.csv, AWGYM1) and
works out, from the game's own records and settings and never through the engine's code, what every logged try and
skill use should have been, then gives the verdicts. No log, no verdict: an unreadable or cut log is UNVERIFIED, never a
pass.

  integrity      the header (AWGYM1), every row of its kind and width, the end line's row count and checksum
  mechanical     exact, row by row: each try's fatigue term and chance worked out again from its logged inputs (the
                 rules of OpenMW 0.53 mwmechanics/security.cpp, read, not copied: a pick's (0.2 Agility + 0.1 Luck +
                 Security) x quality x fatigue term + fPickLockMult x lock level; a probe's (0.2 Agility + 0.1 Luck +
                 Security + fTrapCostMult x trap cost) x quality x fatigue term; the fatigue term fFatigueBase -
                 fFatigueMult x (1 - fatigue / maximum)); its result from its roll (at most 0: impossible; roll <= chance:
                 success); one use spent per try; one skill use per success and none otherwise (OpenMW raises Security on
                 a success only: use 1 a pick, use 0 a probe); each skill use's progress gain, use value x scale / ((skill
                 + 1) x the class's major, minor or misc factor x the specialization factor when the skill's
                 specialization is the class's) and the raise at 1 (npcstats.cpp getSkillProgressRequirement)
  statistical    the successes of the tries with a chance between 0 and 100 against their expectation (each try's
                 probability (floor(chance) + 1) / 100 of a roll 0..99, a Poisson binomial), |z| at most 3.29 (two-sided
                 0.1 %), per mode (gym and world) and per tool kind
  persistence    the state the player left the gym with equals the state he came back with, and the state rows after it
                 (a save and a load in the world: dbg gym state TAG); dbg gym reset gives the entry state back; the
                 arrival in the gym has the entry state and the health the player entered with
  gym = world    the same rules hold for the tries in the gym and at a real lock (mode world)

The game's values come from the masters (--masters, the later file wins) or a values file (--values JSON: {"gmst": {name:
value}, "skills": {"18": {"specialization": 2, "use": [4 values]}}}); the log's own header names the class and its skills.
plan: the tries a measurement needs, n = z^2 p (1 - p) / h^2 for a success rate p to +-h at |z| = 3.29.

formula: the actions a skill point and a level take for Acrobatics, Athletics and Security (the formula check,
formula_table), worked out in exact fractions from the masters' values and the rules of OpenMW 0.53, read, not copied:
files/data-mw/scripts/omw/playerskillhandlers.lua getSkillProgressRequirement (20-38: (base + 1) x fMajorSkillBonus,
fMinorSkillBonus or fMiscSkillBonus, x fSpecialSkillBonus when the skill's specialization is the class's),
getSkillLevelUpOptions (40-68: the level progress iLevelUpMajorMult / iLevelUpMinorMult, none for a miscellaneous skill;
the governing attribute's count iLevelUpMajorMultAttribute / MinorMultAttribute / iLevelupMiscMultAttriubte; the
specialization's iLevelupSpecialization), skillUsedHandler (154-171: nothing at 100; progress += gain / requirement; a
raise at 1) and skillLevelUpHandler (70-117: the progress back to 0 after a raise by use, 115);
files/data/scripts/omw/skillhandlers.lua skillUsed (59-71: the gain is the skill record's use value x the scale);
components/esm3/loadskil.hpp 65-77 (the use types: Acrobatics_Jump 0, Acrobatics_Fall 1, Security_DisarmTrap 0,
Security_PickLock 1, Athletics_RunOneSecond 0, Athletics_SwimOneSecond 1); where they are used:
mwphysics/physicssystem.cpp 66 (a jump), mwmechanics/character.cpp 2144 and 2153 (a second of swimming, of running)
and 2276 (a fall), mwmechanics/security.cpp 68 and 119 (a picked lock, a disarmed trap: successes only).

kits: the armour set each class kit of the gym gives (DBG-GYM-KITS-73, engine/aga/src/aw_gym_kits.c), worked out again
from the masters' armour records: the class by weight (OpenMW 0.53 mwclass/armor.cpp getEquipmentSkill 114-184: a piece
is light up to floor(its type's iHelmWeight, iCuirassWeight, ... setting) x fLightMaxMod + 0.0005, medium up to x
fMedMaxMod + 0.0005, else heavy), the plain pieces (no enchantment, no script, a condition), the set's word (the name's
first word that is not Left, Right, L or R), the cheapest piece for each of the nine slots (the lower id on a tie; a
bracer in its gauntlet's slot), and the set of most slots, then of the lowest value together, then of the first word."""
import argparse
import json
import math
import struct
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

FORMAT = 'AWGYM1'
SECURITY = 18
Z_LIMIT = 3.29
GMSTS = ('fPickLockMult', 'fTrapCostMult', 'fFatigueBase', 'fFatigueMult', 'fMajorSkillBonus', 'fMinorSkillBonus',
         'fMiscSkillBonus', 'fSpecialSkillBonus')
# the levelling settings the formula check needs (integer game settings)
LEVEL_GMSTS = ('iLevelupTotal', 'iLevelupMajorMult', 'iLevelupMinorMult', 'iLevelupMajorMultAttribute',
               'iLevelupMinorMultAttribute', 'iLevelupMiscMultAttriubte', 'iLevelupSpecialization')
# the skills of the formula check and their use types (components/esm3/loadskil.hpp 65-77)
FORMULA_SKILLS = {20: ('Acrobatics', ('jump', 'fall')), 8: ('Athletics', ('run one second', 'swim one second')),
                  18: ('Security', ('disarm a trap', 'pick a lock'))}
PLACES = ('major', 'minor', 'misc')
COLUMNS = {'try': ('seq', 'hours', 'mode', 'tool_kind', 'tool', 'quality', 'uses_before', 'uses', 'reference', 'level',
                   'trap', 'cost', 'agility', 'luck', 'security', 'fatigue_term', 'fatigue', 'fatigue_max', 'chance', 'roll',
                   'result'),
           'skilluse': ('seq', 'hours', 'mode', 'skill', 'use', 'scale', 'skill_before', 'progress_before', 'skill_after',
                        'progress_after', 'result', 'level'),
           'event': ('seq', 'hours', 'mode', 'what', 'detail'),
           'state': ('seq', 'hours', 'mode', 'tag', 'level', 'level_progress', 'checksum', 'attributes', 'skills',
                     'progress_security', 'health', 'magicka', 'fatigue')}
NUMBERS = {'seq', 'hours', 'quality', 'uses_before', 'uses', 'reference', 'level', 'cost', 'agility', 'luck', 'security',
           'fatigue_term', 'fatigue', 'fatigue_max', 'chance', 'roll', 'skill', 'use', 'scale', 'skill_before',
           'progress_before', 'skill_after', 'progress_after', 'level_progress', 'progress_security', 'health',
           'magicka'}
CHANCE_TOLERANCE = 0.01       # the log keeps the inputs to 3 decimals and the chance to 5
TERM_TOLERANCE = 0.001
PROGRESS_TOLERANCE = 1e-5     # the log keeps 6 decimals; the engine adds in single precision
FIRST_FAULTS = 12


class LogError(ValueError):
    pass


def number(text):
    value = float(text)
    return int(value) if value.is_integer() and 'e' not in text.lower() and '.' not in text else value


def read_log(path):
    """{'header': {key: [values]}, 'rows': [dict], 'lines': n}; LogError on a malformed log."""
    text = Path(path).read_text(encoding='utf-8', errors='strict')
    lines = text.split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    if not lines or not lines[0].startswith('# ' + FORMAT + ','):
        raise LogError('not a gym log (no %s header)' % FORMAT)
    header, rows = {}, []
    for at, line in enumerate(lines, 1):
        if line.startswith('# '):
            key, _, rest = line[2:].partition(',')
            header.setdefault(key, []).append(rest)
            continue
        kind, _, rest = line.partition(',')
        if kind not in COLUMNS:
            raise LogError('line %d: unknown row kind %r' % (at, kind))
        names = COLUMNS[kind]
        values = rest.split(',', len(names) - 1)
        if len(values) != len(names):
            raise LogError('line %d: %s row has %d fields, %d expected' % (at, kind, len(values), len(names)))
        row = {'kind': kind, 'line': at}
        for name, value in zip(names, values):
            if name in NUMBERS:
                try:
                    row[name] = number(value)
                except ValueError:
                    raise LogError('line %d: %s is not a number: %r' % (at, name, value)) from None
            else:
                row[name] = value
        rows.append(row)
    return {'header': header, 'rows': rows, 'lines': len(lines)}


def read_masters(paths):
    """The GMSTS (floats), the LEVEL_GMSTS (integers) and the skills' governing attribute, specialization and use values
    from TES3 masters (the later file wins)."""
    from mwad.esm import records, subrecords, string
    values = {'gmst': {}, 'skills': {}}
    wanted = {name.casefold(): name for name in GMSTS}
    integers = {name.casefold(): name for name in LEVEL_GMSTS}
    for path in paths:
        for tag, flags, body in records(Path(path).read_bytes()):
            if tag not in ('GMST', 'SKIL') or flags & 0x20:
                continue
            fields = dict(subrecords(body))
            if 'DELE' in fields:
                continue
            if tag == 'GMST':
                key = string(fields.get('NAME', b'')).casefold()
                name = wanted.get(key)
                if name and len(fields.get('FLTV', b'')) == 4:
                    values['gmst'][name] = struct.unpack('<f', fields['FLTV'])[0]
                elif integers.get(key) and len(fields.get('INTV', b'')) == 4:
                    values['gmst'][integers[key]] = struct.unpack('<i', fields['INTV'])[0]
            elif len(fields.get('INDX', b'')) == 4 and len(fields.get('SKDT', b'')) == 24:
                index = struct.unpack('<i', fields['INDX'])[0]
                attribute, special, *use = struct.unpack('<ii4f', fields['SKDT'])
                values['skills'][str(index)] = {'attribute': attribute, 'specialization': special, 'use': use}
    return values


ARMOUR_WEIGHTS = ('iHelmWeight', 'iCuirassWeight', 'iPauldronWeight', 'iPauldronWeight', 'iGreavesWeight',
                  'iBootsWeight', 'iGauntletWeight', 'iGauntletWeight', 'iShieldWeight', 'iGauntletWeight',
                  'iGauntletWeight')       # by the original's armour type 0..10 (components/esm3/loadarmo.hpp 80-90)
ARMOUR_CLASS_GMSTS = ARMOUR_WEIGHTS + ('fLightMaxMod', 'fMedMaxMod')
SET_SLOT = (0, 1, 2, 3, 4, 5, 6, 7, 8, 6, 7)
SET_SLOTS = ('helmet', 'cuirass', 'left pauldron', 'right pauldron', 'greaves', 'boots', 'left hand', 'right hand',
             'shield')
SIDE_WORDS = {'left', 'right', 'l', 'r'}
SETS_MAX = 48                     # aw_gym_kits.h AW_GYM_SETS
SET_KEY_MAX = 23                  # AW_GYM_SET_KEY less its end


def read_armour(paths):
    """The masters' armour records (the later file wins; a deleted one goes) as {id: {name, type, weight, value, health,
    plain}} and the settings the class rule reads."""
    from mwad.esm import records, subrecords, string
    rows, settings = {}, {}
    wanted = {name.casefold(): name for name in ARMOUR_CLASS_GMSTS}
    for path in paths:
        for tag, flags, body in records(Path(path).read_bytes()):
            if tag not in ('ARMO', 'GMST'):
                continue
            fields = list(subrecords(body))
            first = dict(reversed(fields))
            if tag == 'GMST':
                name = wanted.get(string(first.get('NAME', b'')).casefold())
                if name and len(first.get('INTV', b'')) == 4:
                    settings[name] = struct.unpack('<i', first['INTV'])[0]
                elif name and len(first.get('FLTV', b'')) == 4:
                    settings[name] = struct.unpack('<f', first['FLTV'])[0]
                continue
            rid = string(first.get('NAME', b'')).casefold()
            if flags & 0x20 or 'DELE' in first:
                rows.pop(rid, None)
                continue
            if len(first.get('AODT', b'')) != 24:
                continue
            kind, weight, value, health, _, _ = struct.unpack('<ifiiii', first['AODT'])
            rows[rid] = {'name': string(first.get('FNAM', b''), errors='replace'), 'type': kind, 'weight': weight,
                         'value': value, 'health': health, 'plain': not first.get('ENAM') and not first.get('SCRI')}
    return rows, settings


def armour_class(kind, weight, settings):
    """0 light, 1 medium, 2 heavy (OpenMW 0.53 mwclass/armor.cpp getEquipmentSkill 114-184, in single precision as
    there); None for a type outside the table."""
    if not 0 <= kind < len(ARMOUR_WEIGHTS):
        return None
    f32 = lambda v: struct.unpack('<f', struct.pack('<f', v))[0]  # noqa: E731
    limit = math.floor(settings[ARMOUR_WEIGHTS[kind]])
    if f32(weight) <= f32(f32(limit * f32(settings['fLightMaxMod'])) + f32(0.0005)):
        return 0
    return 1 if f32(weight) <= f32(f32(limit * f32(settings['fMedMaxMod'])) + f32(0.0005)) else 2


def set_word(name):
    """The set's word of an item name: its first word that is not Left, Right, L or R, ASCII letters in lower case."""
    for word in name.split(' '):
        low = ''.join(chr(ord(c) + 32) if 'A' <= c <= 'Z' else c for c in word)
        if low and low not in SIDE_WORDS:
            return low
    return None


KIT_MUTANTS = ('the value before the slots', 'the dearest piece a slot', 'the dearest set')


def kit_sets(rows, settings, mutant=None):
    """{class: {'word', 'pieces' (nine ids, None for a slot the set lacks), 'total', 'sets'}} for the classes 0..2;
    MUTANT (KIT_MUTANTS) a deliberately wrong rule the check must tell apart."""
    if mutant not in (None,) + KIT_MUTANTS:
        raise ValueError('no such rule: %s' % mutant)
    out = {}
    for wanted in (0, 1, 2):
        sets = {}
        for rid in sorted(rows):
            row = rows[rid]
            word = set_word(row['name'])
            if (not row['plain'] or row['health'] <= 0 or armour_class(row['type'], row['weight'], settings) != wanted
                    or not word or len(word) > SET_KEY_MAX or len(rid) >= 64):
                continue
            pieces = sets.setdefault(word, {})
            slot = SET_SLOT[row['type']]
            mine, held = (row['value'], rid), (pieces[slot][1], pieces[slot][0]) if slot in pieces else None
            if held is None or (mine > held if mutant == 'the dearest piece a slot' else mine < held):
                pieces[slot] = (rid, row['value'])
        if not sets:
            out[wanted] = None
            continue

        def order(w):
            slots, total = len(sets[w]), sum(v for _, v in sets[w].values())
            if mutant == 'the value before the slots':
                return total, -slots, w
            return -slots, -total if mutant == 'the dearest set' else total, w
        word = min(sets, key=order)
        out[wanted] = {'word': word, 'pieces': [sets[word].get(k, (None,))[0] for k in range(len(SET_SLOTS))],
                       'total': sum(v for _, v in sets[word].values()), 'sets': len(sets)}
    return out


def kit_lines(rows, settings, mutant=None):
    """The rows file and the expected lines of tests/aga_gym_kits_test.c (ROWS EXPECT), by MUTANT's rule when given."""
    table = ''.join('%s|%s|%d|%d|%d|%d|%d\n' % (rid, r['name'], r['type'],
                                               armour_class(r['type'], r['weight'], settings), r['value'], r['health'],
                                               1 if r['plain'] else 0)
                    for rid, r in sorted(rows.items()) if armour_class(r['type'], r['weight'], settings) is not None)
    sets = kit_sets(rows, settings, mutant)
    expect = ''.join('class %d %s %s\n' % (c, s['word'] if s else '-',
                                            ' '.join(p or '-' for p in (s['pieces'] if s else [None] * 9)))
                     for c, s in sorted(sets.items()))
    return table, expect


def header_class(header):
    """(id, specialization, [10 skill indices]) from the log's class line, or None."""
    for value in header.get('class', []):
        parts = value.split(',')
        if len(parts) == 3 and parts[0] != 'none':
            try:
                return parts[0], int(parts[1]), [int(v) for v in parts[2].split()]
            except ValueError:
                return None
    return None


def fatigue_term(values, fatigue, maximum):
    """OpenMW 0.53 CreatureStats::getFatigueTerm: a maximum under 1 counts as full."""
    normalised = 1.0 if math.floor(maximum) == 0 else max(0.0, fatigue / maximum)
    return values['fFatigueBase'] - values['fFatigueMult'] * (1.0 - normalised)


def chance_of(values, row, term):
    base = 0.2 * row['agility'] + 0.1 * row['luck'] + row['security']
    if row['tool_kind'] == 'probe':
        return (base + values['fTrapCostMult'] * row['cost']) * row['quality'] * term
    return base * row['quality'] * term + values['fPickLockMult'] * row['level']


def expected_result(chance, roll):
    if chance <= 0:
        return 'impossible'
    return 'success' if roll <= chance else 'fail'


def requirement(values, klass, skill, base):
    factor = values['gmst']['fMiscSkillBonus']
    if klass and skill in klass[2]:
        factor = values['gmst']['fMajorSkillBonus' if klass[2].index(skill) % 2 else 'fMinorSkillBonus']
    spec = values['skills'].get(str(skill), {}).get('specialization')
    if klass and spec is not None and spec == klass[1]:
        factor *= values['gmst']['fSpecialSkillBonus']
    return (base + 1) * factor


FORMULA_BASES = (5, 15, 30, 50, 75, 99)
SINGLE_ULP = Fraction(1, 1 << 24)
MUTANTS = ('major and minor swapped', 'no specialization bonus', 'use types swapped', 'misc skills count for the level')


def place_factor(values, place, matched):
    """fMajorSkillBonus, fMinorSkillBonus or fMiscSkillBonus, x fSpecialSkillBonus when the skill's specialization is
    the class's (playerskillhandlers.lua 26-35), exact."""
    g = values['gmst']
    factor = Fraction(g[{'major': 'fMajorSkillBonus', 'minor': 'fMinorSkillBonus', 'misc': 'fMiscSkillBonus'}[place]])
    return factor * Fraction(g['fSpecialSkillBonus']) if matched else factor


def actions_per_point(values, skill, use, place, matched, base):
    """The exact actions (a Fraction) one point takes at BASE: the requirement (base + 1) x factor over the gain of one
    action, the skill record's use value (scale 1). The game counts the first whole action at which the progress
    reaches 1: ceil of it."""
    return (base + 1) * place_factor(values, place, matched) / Fraction(values['skills'][str(skill)]['use'][use])


def count_bounds(q):
    """The counts an engine adding in single precision may show for the exact count Q: after n actions the progress is
    n x gain / requirement to within n x 2^-25 (one rounding of each sum below 1) plus 3 x 2^-24 of itself (the
    requirement and the quotient rounded); with twice that margin the count lies in [ceil(q - s), ceil(q + s)],
    s = q^2 x 2^-24 + q x 2^-22. Away from a whole number that is ceil(q) alone; next to one, the two around it."""
    s = q * q * SINGLE_ULP + 4 * q * SINGLE_ULP
    return math.ceil(q - s), math.ceil(q + s)


def level_options(values, place):
    """(the level progress, the governing attribute's count, the specialization's count) one raise by use adds
    (playerskillhandlers.lua 40-68)."""
    g = values['gmst']
    progress = {'major': g['iLevelupMajorMult'], 'minor': g['iLevelupMinorMult'], 'misc': 0}[place]
    attribute = g[{'major': 'iLevelupMajorMultAttribute', 'minor': 'iLevelupMinorMultAttribute',
                   'misc': 'iLevelupMiscMultAttriubte'}[place]]
    return progress, attribute, g['iLevelupSpecialization']


def points_to_level(values, place):
    """The raises of one skill that make a level (iLevelupTotal), None for a skill that adds no level progress."""
    progress = level_options(values, place)[0]
    return -(-values['gmst']['iLevelupTotal'] // progress) if progress > 0 else None


def formula_values(values, mutant=None):
    """The values with a deliberately wrong rule (MUTANTS) for the check that the check decides; None: unchanged."""
    out = json.loads(json.dumps(values))
    if mutant == 'major and minor swapped':
        g = out['gmst']
        g['fMajorSkillBonus'], g['fMinorSkillBonus'] = g['fMinorSkillBonus'], g['fMajorSkillBonus']
    elif mutant == 'no specialization bonus':
        out['gmst']['fSpecialSkillBonus'] = 1.0
    elif mutant == 'use types swapped':
        for skill in FORMULA_SKILLS:
            use = out['skills'][str(skill)]['use']
            use[0], use[1] = use[1], use[0]
    elif mutant not in (None, 'misc skills count for the level'):
        raise ValueError('no such mutant: %s' % mutant)
    return out


def formula_table(values, bases=FORMULA_BASES, mutant=None):
    """Every case of the formula check: for Acrobatics, Athletics and Security, each use type, a major, minor and
    miscellaneous place in a class of the skill's own specialization and of another, at each base: the exact actions a
    point takes and the counts an engine may show (count_bounds), the level progress and counts one raise adds, and
    from the bases a level is reached from, the actions the whole level takes (the sum over its points)."""
    rule = formula_values(values, mutant)
    rows = []
    for skill, (name, uses) in FORMULA_SKILLS.items():
        spec = values['skills'][str(skill)]['specialization']
        for use, action in enumerate(uses):
            for place in PLACES:
                for matched in (True, False):
                    for base in bases:
                        q = actions_per_point(rule, skill, use, place, matched, base)
                        progress, attribute, special = level_options(values, place)
                        if mutant == 'misc skills count for the level' and place == 'misc':
                            progress = values['gmst']['iLevelupMinorMult']
                        row = {'skill': skill, 'name': name, 'use': use, 'action': action, 'place': place,
                               'matched': matched, 'class_specialization': spec if matched else (spec + 1) % 3,
                               'base': base, 'exact': q, 'bounds': count_bounds(q), 'level_progress': progress,
                               'attribute_count': attribute, 'specialization_count': special, 'level': None}
                        points = points_to_level(values, place)
                        if points is not None and base + points <= 100:
                            counts = [count_bounds(actions_per_point(rule, skill, use, place, matched, base + i))
                                      for i in range(points)]
                            row['level'] = (points, sum(c[0] for c in counts), sum(c[1] for c in counts))
                        rows.append(row)
    return rows


FORMULA_SETTINGS = ('fMajorSkillBonus', 'fMinorSkillBonus', 'fMiscSkillBonus', 'fSpecialSkillBonus') + LEVEL_GMSTS
ENGINE_PLACE = {'major': 2, 'minor': 1, 'misc': 0}       # AW_LevelupSkillClass


def formula_lines(values, rows):
    """The formula check's input for the engine's own functions (tests/aga_gym_formula_test.c): the masters' settings
    and skill rows as they are (never a mutant's), then one line a case with the counts the reference allows."""
    lines = ['set %s %r' % (name, float(values['gmst'][name])) for name in FORMULA_SETTINGS]
    for skill in sorted(FORMULA_SKILLS):
        s = values['skills'][str(skill)]
        lines.append('skill %d %d %d %s' % (skill, s['attribute'], s['specialization'],
                                            ' '.join(repr(float(u)) for u in s['use'])))
    for r in rows:
        lines.append('point %d %d %d %d %d %d %d %d %d %d' % (
            r['skill'], r['use'], r['class_specialization'], ENGINE_PLACE[r['place']], r['base'], r['bounds'][0],
            r['bounds'][1], r['level_progress'], r['attribute_count'], r['specialization_count']))
        if r['level']:
            lines.append('level %d %d %d %d %d %d %d %d' % (
                r['skill'], r['use'], r['class_specialization'], ENGINE_PLACE[r['place']], r['base'], r['level'][0],
                r['level'][1], r['level'][2]))
    for skill, (name, uses) in sorted(FORMULA_SKILLS.items()):
        for use in range(len(uses)):
            lines.append('cap %d %d' % (skill, use))
        lines.append('nolevel %d %d' % (skill, values['skills'][str(skill)]['specialization']))
    return '\n'.join(lines) + '\n'


def disjoint(rows, other):
    """The cases whose allowed counts (a point's, a whole level's) or level progress share nothing between two tables
    of the same cases: each is a case the engine must fail against one of them."""
    n = 0
    for a, b in zip(rows, other):
        if a['bounds'][1] < b['bounds'][0] or b['bounds'][1] < a['bounds'][0] or a['level_progress'] != b['level_progress']:
            n += 1
        elif a['level'] and b['level'] and (a['level'][2] < b['level'][1] or b['level'][2] < a['level'][1]):
            n += 1
    return n


def success_probability(chance):
    if chance <= 0:
        return 0.0
    return min(1.0, (math.floor(chance) + 1) / 100.0)


def mechanical(log, values):
    gmst = values['gmst']
    klass = header_class(log['header'])
    faults, counts = [], {'tries': 0, 'skilluses': 0, 'successes': 0, 'raises': 0}
    rows = log['rows']
    last_uses, last_tool = {}, None
    for index, row in enumerate(rows):
        if row['kind'] == 'try':
            counts['tries'] += 1
            term = fatigue_term(gmst, row['fatigue'], row['fatigue_max'])
            if abs(term - row['fatigue_term']) > TERM_TOLERANCE:
                faults.append('line %d: fatigue term %.4f, the rule gives %.4f' % (row['line'], row['fatigue_term'], term))
            chance = chance_of(gmst, row, row['fatigue_term'])
            if abs(chance - row['chance']) > CHANCE_TOLERANCE:
                faults.append('line %d: chance %.4f, the rule gives %.4f' % (row['line'], row['chance'], chance))
            want = expected_result(row['chance'], row['roll'])
            near = row['chance'] > 0 and abs(row['roll'] - row['chance']) < CHANCE_TOLERANCE
            if row['result'] != want and not near:
                faults.append('line %d: roll %d against chance %.4f is %s, logged %s' % (
                    row['line'], row['roll'], row['chance'], want, row['result']))
            # one use spent a try: the same copy one use less; a new copy (all its uses) only after the last one was
            # used up or after another tool was in the hand (the gym's pick and probe take turns)
            previous = last_uses.get(row['tool'])
            fresh = row['uses_before'] == row['uses'] and (previous is not None and previous <= 1 or last_tool != row['tool'])
            if previous is not None and row['uses_before'] != previous - 1 and not fresh:
                faults.append('line %d: %s had %d uses before, then %d: not one use spent' % (
                    row['line'], row['tool'], previous, row['uses_before']))
            last_uses[row['tool']], last_tool = row['uses_before'], row['tool']
            following = next((r for r in rows[index + 1:] if r['kind'] in ('try', 'skilluse')), None)
            used = following is not None and following['kind'] == 'skilluse'
            if row['result'] == 'success':
                counts['successes'] += 1
                if not used:
                    faults.append('line %d: a success without its skill use' % row['line'])
                elif (following['skill'], following['use']) != (SECURITY, 0 if row['tool_kind'] == 'probe' else 1):
                    faults.append('line %d: the skill use is skill %d use %d, Security use %d expected' % (
                        following['line'], following['skill'], following['use'], 0 if row['tool_kind'] == 'probe' else 1))
            elif used:
                faults.append('line %d: a %s raised a skill use (only a success does)' % (row['line'], row['result']))
        elif row['kind'] == 'skilluse':
            counts['skilluses'] += 1
            skill, base = row['skill'], row['skill_before']
            if base >= 100:
                if row['skill_after'] != base:
                    faults.append('line %d: a skill at 100 changed' % row['line'])
                continue
            use = values['skills'].get(str(skill), {}).get('use')
            if not use or klass is None:
                faults.append('line %d: no use value or class to check it against' % row['line'])
                continue
            gain = use[row['use']] * row['scale'] / requirement(values, klass, skill, base)
            after = row['progress_before'] + gain
            if after >= 1 - PROGRESS_TOLERANCE and after < 1 + PROGRESS_TOLERANCE and row['skill_after'] in (base, base + 1):
                counts['raises'] += row['skill_after'] == base + 1
                continue                                                     # at the raise point: either side
            if after >= 1:
                counts['raises'] += 1
                if row['skill_after'] != base + 1 or abs(row['progress_after']) > PROGRESS_TOLERANCE:
                    faults.append('line %d: progress reached %.6f: a raise to %d expected, logged %d at %.6f' % (
                        row['line'], after, base + 1, row['skill_after'], row['progress_after']))
            elif row['skill_after'] != base or abs(row['progress_after'] - after) > PROGRESS_TOLERANCE:
                faults.append('line %d: progress %.6f + %.6f = %.6f, logged %d at %.6f' % (
                    row['line'], row['progress_before'], gain, after, row['skill_after'], row['progress_after']))
    return {'verdict': 'unverified' if not counts['tries'] else 'pass' if not faults else 'fail',
            'faults': len(faults), 'first_faults': faults[:FIRST_FAULTS], **counts}


def statistical(log):
    groups = {}
    for row in log['rows']:
        if row['kind'] != 'try' or not 0 < row['chance'] < 99:
            continue
        p = success_probability(row['chance'])
        group = groups.setdefault('%s %s' % (row['mode'], row['tool_kind']),
                                  {'tries': 0, 'successes': 0, 'mean': 0.0, 'var': 0.0})
        group['tries'] += 1
        group['successes'] += row['result'] == 'success'
        group['mean'] += p
        group['var'] += p * (1 - p)
    verdict = 'unverified' if not groups else 'pass'
    for group in groups.values():
        group['z'] = round((group['successes'] - group['mean']) / math.sqrt(group['var']), 3) if group['var'] > 0 else 0.0
        group['mean'] = round(group['mean'], 3)
        group['sd'] = round(math.sqrt(group['var']), 3)
        del group['var']
        group['verdict'] = 'pass' if abs(group['z']) <= Z_LIMIT else 'fail'
        if group['verdict'] == 'fail':
            verdict = 'fail'
    return {'verdict': verdict, 'z_limit': Z_LIMIT, 'groups': groups}


STATE_FIELDS = ('level', 'level_progress', 'checksum', 'attributes', 'skills', 'progress_security')


HEALTH_TOLERANCE = 0.05      # the log keeps the health to 1 decimal


def persistence(log):
    """leave = back; back = every state row after it until the next try, skill use or gym visit (dbg gym state TAG,
    after a save and a load in the world); enter = reset-after; enter = arrive, the health too (the player arrives in
    the gym with the health he entered with)."""
    rows = log['rows']
    checks, verdict = [], 'unverified'

    def same(a, b, what, health=False):
        differ = [f for f in STATE_FIELDS if a[f] != b[f]]
        if health and abs(float(a['health']) - float(b['health'])) > HEALTH_TOLERANCE:
            differ.append('health')
        checks.append({'check': what, 'lines': [a['line'], b['line']], 'equal': not differ, 'differ': differ})
        return not differ
    ok = True
    for at, row in enumerate(rows):
        if row['kind'] != 'state':
            continue
        if row['tag'] == 'arrive':
            enter = next((r for r in reversed(rows[:at]) if r['kind'] == 'state' and r['tag'] == 'enter'), None)
            if enter:
                ok &= same(enter, row, 'enter = arrive', health=True)
        if row['tag'] == 'leave':
            back = next((i for i in range(at + 1, len(rows)) if rows[i]['kind'] == 'state' and rows[i]['tag'] == 'back'), None)
            if back is not None:
                ok &= same(row, rows[back], 'leave = back')
                for later in rows[back + 1:]:
                    if later['kind'] in ('try', 'skilluse') or (later['kind'] == 'state' and later['tag'] in (
                            'enter', 'leave', 'workout-start')):
                        break
                    if later['kind'] == 'state':
                        ok &= same(rows[back], later, 'back = %s' % later['tag'])
        if row['tag'] == 'reset-after':
            enter = next((r for r in reversed(rows[:at]) if r['kind'] == 'state' and r['tag'] == 'enter'), None)
            if enter:
                ok &= same(enter, row, 'enter = reset-after')
    if checks:
        verdict = 'pass' if ok else 'fail'
    return {'verdict': verdict, 'checks': checks}


def integrity(log):
    faults = []
    ends = log['header'].get('end', [])
    states = [r for r in log['rows'] if r['kind'] == 'state']
    if not ends:
        faults.append('no end line (the log was not closed with dbg gym log off)')
    else:
        checksum, _, count = ends[-1].partition(',')
        if count.strip() != str(log['lines']):
            faults.append('the end line counts %s lines, the file has %d' % (count, log['lines']))
        if not states or states[-1]['checksum'] != checksum:
            faults.append('the end checksum %s is not the last state row\'s' % checksum)
    seqs = [r['seq'] for r in log['rows']]
    if seqs != sorted(seqs) or len(set(seqs)) != len(seqs):
        faults.append('row numbers out of order or repeated')
    return {'verdict': 'pass' if not faults else 'fail', 'faults': faults, 'lines': log['lines'],
            'rows': len(log['rows'])}


def gym_world(log, mech):
    modes = {r['mode'] for r in log['rows'] if r['kind'] == 'try'}
    if not {'gym', 'world'} <= modes:
        return {'verdict': 'unverified', 'modes': sorted(modes), 'note': 'both modes needed (a try at a real lock)'}
    return {'verdict': mech['verdict'], 'modes': sorted(modes), 'note': 'one rule check over both modes'}


def missing_values(values):
    lack = [name for name in GMSTS if name not in values.get('gmst', {})]
    if str(SECURITY) not in values.get('skills', {}):
        lack.append('skill %d' % SECURITY)
    return lack


def judge(log_path, values):
    try:
        log = read_log(log_path)
    except (OSError, UnicodeDecodeError, LogError) as error:
        return {'verdict': 'unverified', 'error': str(error)}
    lack = missing_values(values)
    if lack:
        return {'verdict': 'unverified', 'error': 'game values missing: ' + ', '.join(lack)}
    header = {key: value[0] if len(value) == 1 else value for key, value in log['header'].items()}
    mech = mechanical(log, values)
    report = {'log': str(log_path), 'header': header, 'integrity': integrity(log), 'mechanical': mech,
              'statistical': statistical(log), 'persistence': persistence(log), 'gym_world': gym_world(log, mech)}
    core = [report[k]['verdict'] for k in ('integrity', 'mechanical', 'statistical')]
    report['verdict'] = 'fail' if 'fail' in core or 'fail' in (report['persistence']['verdict'],
                                                                report['gym_world']['verdict']) else \
        'unverified' if 'unverified' in core else 'pass'
    return report


def plan(p, half_width):
    """Tries for a success rate P to +-HALF_WIDTH at |z| = Z_LIMIT (the worst case p = 0.5 when P is unknown)."""
    p = 0.5 if p is None else p
    return math.ceil(Z_LIMIT ** 2 * p * (1 - p) / half_width ** 2)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    check = sub.add_parser('check', help='the verdicts of a gym log')
    check.add_argument('log', type=Path)
    check.add_argument('--masters', type=Path, nargs='*', default=[])
    check.add_argument('--values', type=Path)
    check.add_argument('--json', type=Path, help='write the report here too')
    tries = sub.add_parser('plan', help='the tries a measurement needs')
    tries.add_argument('--rate', type=float, help='the expected success rate (0..1); 0.5 when unknown')
    tries.add_argument('--within', type=float, default=0.05, help='the half width wanted (default 0.05)')
    table = sub.add_parser('formula', help='the actions a point and a level take (Acrobatics, Athletics, Security)')
    table.add_argument('--masters', type=Path, nargs='+', required=True)
    sets = sub.add_parser('kits', help='the armour set each class kit of the gym gives')
    sets.add_argument('--masters', type=Path, nargs='+', required=True)
    args = parser.parse_args(argv)
    if args.command == 'kits':
        rows, settings = read_armour(args.masters)
        for c, s in sorted(kit_sets(rows, settings).items()):
            name = ('light', 'medium', 'heavy')[c]
            if not s:
                print('%s armour: no plain set' % name)
                continue
            print('%s armour: the "%s" set of %d (value %d together):' % (name, s['word'], s['sets'], s['total']))
            for slot, rid in zip(SET_SLOTS, s['pieces']):
                print('  %-14s %s' % (slot, '%s  %s' % (rid, rows[rid]['name']) if rid else '(none)'))
        return 0
    if args.command == 'formula':
        for r in formula_table(read_masters(args.masters)):
            level = ', a level from here %d points, %d to %d actions' % r['level'] if r['level'] else ''
            print('%s, %s, %s skill, %s specialization, base %d: %.4f actions a point (%d to %d)%s' % (
                r['name'], r['action'], r['place'], 'its own' if r['matched'] else 'another', r['base'],
                float(r['exact']), r['bounds'][0], r['bounds'][1], level))
        return 0
    if args.command == 'plan':
        n = plan(args.rate, args.within)
        print('plan: %d tries for a success rate %s to +-%.3f at |z| %.2f' % (
            n, 'unknown (0.5)' if args.rate is None else '%.3f' % args.rate, args.within, Z_LIMIT))
        return 0
    values = {'gmst': {}, 'skills': {}}
    if args.masters:
        values = read_masters(args.masters)
    if args.values:
        extra = json.loads(args.values.read_text(encoding='utf-8'))
        values['gmst'].update(extra.get('gmst', {}))
        values['skills'].update(extra.get('skills', {}))
    report = judge(args.log, values)
    text = json.dumps(report, indent=2)
    if args.json:
        args.json.write_text(text + '\n', encoding='utf-8', newline='\n')
    print(text)
    print('GYM VERDICT %s' % report['verdict'].upper())
    return {'pass': 0, 'fail': 1}.get(report['verdict'], 2)


if __name__ == '__main__':
    sys.exit(main())
