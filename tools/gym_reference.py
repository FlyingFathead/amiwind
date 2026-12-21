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
                 Security + fTrapCostMult x trap cost) x (quality x fatigue term); the fatigue term fFatigueBase -
                 fFatigueMult x (1 - fatigue / maximum)), in single precision as the game works it out, each step
                 rounded to a float; its result from its roll (at most 0: impossible; roll <= chance: success), and where
                 the logged chance is too near 0 to show its side of it, from the rule's chance (try_class); one use
                 spent per try, each copy of a pick or probe followed by its own uses (a copy put
                 away keeps them and may come back after other copies and tools: security.cpp 74-76 and 125-127,
                 containerstore.cpp 397-400; by the copy's name, by its uses in a log of v0.0.74-dev3 or older;
                 tool_copies); one skill use per success and none otherwise (OpenMW raises Security on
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
  stations       a verdict per station (a GYM STATION line each): security (its tries, as above); run (between a
                 run's start and end events: only Athletics run uses, each lap followed at once by its recall to the
                 start, a recall only after a lap, so the way back trains nothing; at least one use a run of laps); jump
                 (only Acrobatics jump uses, as many as the jumps counted); cast (each cast row: its result from its roll,
                 a failure at a roll 0..99 at or over the chance cut to a whole number unless the chance is 100 or more,
                 as OpenMW 0.53 spellcasting.cpp CastSpell::cast; a success of a spell followed by its school's
                 Spellcast_Success use 0, a failure by none; the successes against their expectation, floor(chance) / 100
                 a cast, |z| at most 3.29); ring (between a ring start and its end: each blow row's outcome from its
                 rolls, a roll 0..99 at or over the hit chance a miss, past it a block roll under the block chance a
                 block; the skill uses right after each blow exactly the original's, use 0 each: the player's blow past
                 the hit chance its weapon's skill or Hand-to-hand, blocked or not (OpenMW 0.53 npc.cpp hit 636-641), a
                 blow on the player that his shield blocks Block (combat.cpp 173), one that lands with health damage an
                 armour skill or Unarmored (combat/local.lua applyArmor), a fist's fatigue blow none; no use without its
                 blow; the hits and the blocks against their expectation, chance / 100 a blow, |z| at most 3.29); fall
                 (every fall row of the log, a landing the game judged: its health lost and knockdown worked out again
                 from its logged height, Acrobatics, Jump and fatigue by OpenMW 0.53 character.cpp getFallDamage
                 282-311 (nothing under fFallDamageDistanceMin; else (fFallDistanceBase + fFallDistanceMult x max(0,
                 height - fFallDamageDistanceMin - 1.5 Acrobatics - Jump)) x (fFallAcroBase + fFallAcroMult x (100 -
                 Acrobatics))) and the landing 2243-2277 (the health lost that x (1 - 0.25 x the fatigue term), a
                 knockdown when it is over Acrobatics x the fatigue term), the health after it the health before less
                 that, and right after it the Acrobatics_Fall use (skill 20, use 1) exactly when the landing costs health
                 and does not knock down, never otherwise; no fall use without its landing; between a fall start and its
                 end each drop landed from its own height (within 4 units: the shaft's recall up is a teleport, never a
                 climb), no other skill trained, and the end's counts the window's); shoot (every rolled shot row: its
                 outcome from its roll, a roll 0..99 at or over the hit chance a miss, never blocked, a bow's, crossbow's
                 or thrown weapon's shot of Marksman; right after it its skill's use 0 exactly when it hit, of no effect
                 too, none after a miss (OpenMW 0.53 combat.cpp projectileHit 244-251 returns before the use, 275-276)
                 and none after a shot stopped without a roll; no Marksman use without its shot, inside the shooting line
                 no use at all without one; between the line's start and end each shot loosed ended or was logged lost
                 before the next, the end's counts the window's; the hits against their expectation, |z| at most 3.29);
                 spar (GYM-MENU-SPAR-PICKER-75, between a spar start and its end, a free fight: each blow row's outcome
                 from its rolls and the uses right after it the original's, by the ring's rules, other uses free (the
                 player runs, jumps, casts as in play); each round row numbered in turn, its blows each way the window's
                 since the last round, the side it names as fallen the one its own health numbers put under a third of
                 its maximum (at a death only, to the death); the end's rounds and blows the window's, its reason the
                 length asked: the rounds when as many rounds were logged, the time when as many seconds had gone);
                 each station's skill uses checked by the mechanical rule above. A station with no rows is unverified; a
                 failing station fails the log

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
import re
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
# the fall's settings (OpenMW 0.53 character.cpp getFallDamage 282-311): the fall station is unverified without them
FALL_GMSTS = ('fFallDamageDistanceMin', 'fFallDistanceBase', 'fFallDistanceMult', 'fFallAcroBase', 'fFallAcroMult')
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
                     'progress_security', 'health', 'magicka', 'fatigue'),
           'cast': ('seq', 'hours', 'mode', 'school', 'skill', 'spell', 'cost', 'chance', 'roll', 'result', 'magicka'),
           'blow': ('seq', 'hours', 'mode', 'attacker', 'victim', 'attack', 'skill', 'strength', 'chance', 'roll',
                    'block_chance', 'blocked_roll', 'outcome', 'damage', 'critical', 'knockdown', 'no_effect', 'shield',
                    'health', 'fatigue'),
           'fall': ('seq', 'hours', 'mode', 'height', 'acrobatics', 'jump', 'fatigue', 'fatigue_max', 'loss', 'knockdown',
                    'health_before', 'health_after'),
           'shot': ('seq', 'hours', 'mode', 'event', 'weapon', 'skill', 'strength', 'target', 'chance', 'roll', 'outcome',
                    'damage', 'critical', 'no_effect', 'health', 'fatigue')}
# the layouts a row kind may have, the log's own '# columns' line naming which (GYM-PICK-COPY-SWITCH-UNCHECKED-74: a try
# row ends with the copy in the hand, its instance's serial, 0 for the kind's only copy; a log of v0.0.74-dev3 or older
# has no copy column, and one with no columns line for its try rows has that older layout)
LAYOUTS = {'try': (COLUMNS['try'], COLUMNS['try'] + ('copy',))}
# a gym copy's id (docs/STATS_GYM.md "Kits"): every one is taken out when the player leaves or ditches it
GYM_COPY = 'aw_gym_'
NUMBERS = {'seq', 'hours', 'quality', 'uses_before', 'uses', 'reference', 'level', 'cost', 'agility', 'luck', 'security',
           'fatigue_term', 'fatigue', 'fatigue_max', 'chance', 'roll', 'skill', 'use', 'scale', 'skill_before',
           'progress_before', 'skill_after', 'progress_after', 'level_progress', 'progress_security', 'health',
           'magicka', 'school', 'attack', 'strength', 'block_chance', 'blocked_roll', 'damage', 'critical', 'knockdown',
           'no_effect', 'shield', 'height', 'acrobatics', 'jump', 'loss', 'health_before', 'health_after', 'weapon',
           'copy'}
BLOCK = 0                     # the skill ids (components/esm3/loadskil.hpp): Block
ARMOUR_SKILLS = (2, 3, 21, 17)  # Medium Armor, Heavy Armor, Light Armor, Unarmored (an empty slot)
# the stations of the gym and the skill uses each may make (skill: its use types; components/esm3/loadskil.hpp)
STATION_USES = {'run': {8: (0,)}, 'jump': {20: (0,)}, 'cast': {skill: (0,) for skill in range(10, 16)}}
CHANCE_TOLERANCE = 0.01       # the log keeps the inputs to 3 decimals and the chance to 9 (older logs to 5)
TERM_TOLERANCE = 0.001
# GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74: a chance within this of 0 (the logged one or the rule's) is classed by the
# rule's single precision arithmetic, never by the logged number: 5 decimals showed a step above 0 (0.0000019 at a level
# 20 lock, a roll) as 0, and an arithmetic off by its last bits (an emulator's JIT FPU: 0.000000186 where the rule gives
# exactly 0) puts it on the wrong side. Far above those bits (a float's step at a chance of 190 is 0.000015) and far below
# the chance's own tolerance (CHANCE_TOLERANCE).
ZERO_BAND = 1e-3
PROGRESS_TOLERANCE = 1e-5     # the log keeps 6 decimals; the engine adds in single precision
FIRST_FAULTS = 12


class LogError(ValueError):
    pass


def number(text):
    value = float(text)
    return int(value) if value.is_integer() and 'e' not in text.lower() and '.' not in text else value


def decimals(text):
    """The digits a logged number keeps after its point ('1.250000': 6); None in exponent form."""
    return None if 'e' in text.lower() else len(text.partition('.')[2])


def read_log(path):
    """{'header': {key: [values]}, 'rows': [dict], 'lines': n}; LogError on a malformed log."""
    text = Path(path).read_text(encoding='utf-8', errors='strict')
    lines = text.split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    if not lines or not lines[0].startswith('# ' + FORMAT + ','):
        raise LogError('not a gym log (no %s header)' % FORMAT)
    header, rows, layout = {}, [], dict(COLUMNS)
    for at, line in enumerate(lines, 1):
        if line.startswith('# '):
            key, _, rest = line[2:].partition(',')
            header.setdefault(key, []).append(rest)
            kind, _, names = rest.partition(',')
            if key == 'columns' and kind in LAYOUTS:
                if tuple(names.split(',')) not in LAYOUTS[kind]:
                    raise LogError('line %d: the %s columns are not a known layout: %s' % (at, kind, names))
                layout[kind] = tuple(names.split(','))
            continue
        kind, _, rest = line.partition(',')
        if kind not in COLUMNS:
            raise LogError('line %d: unknown row kind %r' % (at, kind))
        names = layout[kind]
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
        if kind == 'try':                 # the fatigue term's printed decimals: 9, 6 in older logs (try_class)
            row['term_decimals'] = decimals(dict(zip(names, values))['fatigue_term'])
        rows.append(row)
    return {'header': header, 'rows': rows, 'lines': len(lines)}


def read_masters(paths):
    """The GMSTS and FALL_GMSTS (floats), the LEVEL_GMSTS (integers) and the skills' governing attribute,
    specialization and use values from TES3 masters (the later file wins)."""
    from mwad.esm import records, subrecords, string
    values = {'gmst': {}, 'skills': {}}
    wanted = {name.casefold(): name for name in GMSTS + FALL_GMSTS}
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


def single(value):
    """VALUE rounded to a single precision float, as each step of the game's arithmetic is rounded (the product of two
    floats is exact in a Python float, and so are the sums of the security rules, so this one rounding is the game's)."""
    return struct.unpack('<f', struct.pack('<f', value))[0]


def chance_of(values, row, term):
    """security.cpp pickLock 51-53 and probeTrap 101-103 (OpenMW 0.53, read, not copied) in single precision, each step
    rounded to a float as the game rounds it (GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74): near 0 the rounding decides
    the class. Rested (fatigue term 1.25), quality 1: Agility 30, Luck 40, Security 6 at a level 20 lock give exactly 0,
    too complex; Agility 20, Luck 84, Security 6 at a level 23 lock 0.0000019, a roll (roll 0 succeeds), where the same
    sums unrounded in double precision give 0."""
    agility, luck, security, quality = (single(row[k]) for k in ('agility', 'luck', 'security', 'quality'))
    x = single(single(single(single(0.2) * agility) + single(single(0.1) * luck)) + security)
    scale = single(quality * single(term))                          # x *= quality x fatigue term
    if row['tool_kind'] == 'probe':
        return single(single(x + single(single(values['fTrapCostMult']) * row['cost'])) * scale)
    return single(single(x * scale) + single(single(values['fPickLockMult']) * row['level']))


def expected_result(chance, roll):
    if chance <= 0:
        return 'impossible'
    return 'success' if roll <= chance else 'fail'


def try_class(values, row):
    """(the result a try's roll should have had, whether the rule's chance decided it) for a try row
    (GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74). From the logged chance; when it or the rule's is within ZERO_BAND of 0,
    from the rule's chance (chance_of) on the logged inputs, at both ends of the fatigue terms the logged digits allow, up
    to the rested term fFatigueBase (9 decimals: the float itself; 6 in older logs: 0.0000005 either side; the chance only
    grows with the term). None when the two ends give two classes: that log cannot tell, either result
    stands. The inputs are taken as logged (3 decimals: the gym's attributes and skill are whole)."""
    if min(abs(row['chance']), abs(chance_of(values, row, row['fatigue_term']))) >= ZERO_BAND:
        return expected_result(row['chance'], row['roll']), False
    places, term = row.get('term_decimals'), row['fatigue_term']
    step = 0.0 if places is None else 0.5 * 10.0 ** -places
    ends = {expected_result(chance_of(values, row, t), row['roll'])
            for t in (term - step, min(term + step, values['fFatigueBase']))}
    return (ends.pop() if len(ends) == 1 else None), True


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


def tool_copies(rows):
    """The pick's and probe's uses followed copy by copy (GYM-PICK-COPY-SWITCH-UNCHECKED-74), by the original's rules
    (OpenMW 0.53, read, not copied): a try spends one use of the copy in the hand and the copy goes with its last
    (mwmechanics/security.cpp 74-76 and 125-127); the copy taken in hand is one copy of its stack (mwworld/
    inventorystore.cpp 183-188) and a partly used copy never stacks again (containerstore.cpp 397-400), so a copy put
    away keeps its uses and may be taken back later, after other copies and tools. A loaded game (event load) starts
    the account again. Returns ({line: [faults]}, method).

    By name, when the try rows name the copy (the copy column; none in a log of v0.0.74-dev3 or older): a copy tried
    again has exactly one use less than at its last try, whatever was in the hand between; a copy used up is never
    tried again (after the last use of the kind's only copy, copy 0, the next copy 0 is a new copy, with all its uses);
    a copy first in the hand has all its uses, taken from the stack, except at the first try of its tool in the log
    (its earlier state is not in the log).

    By uses, for an older log without the column: the copy in the hand goes on with one use less while the same tool
    stays in the hand; after another tool or the last use of the copy, the next copy has all its uses or is one put away
    earlier with exactly the uses it had then (each such copy taken back once); a leave or ditch event takes every gym
    copy out. Each rule fails a try that spends no use or two."""
    faults = {}

    def fault(row, text):
        faults.setdefault(row['line'], []).append('line %d: %s' % (row['line'], text))
    named = any('copy' in r for r in rows if r['kind'] == 'try')
    names, seen, held, kept = {}, set(), None, {}
    for row in rows:
        if row['kind'] == 'event' and row['what'] == 'load':
            names, seen, held, kept = {}, set(), None, {}
            continue
        if row['kind'] == 'event' and row['what'] in ('leave', 'ditch'):
            kept = {tool: uses for tool, uses in kept.items() if not tool.startswith(GYM_COPY)}
            if held is not None and held[0].startswith(GYM_COPY):
                held = None
            continue
        if row['kind'] != 'try':
            continue
        tool, before, full = row['tool'], row['uses_before'], row['uses']
        if named:
            name = (tool, row.get('copy', 0))
            if name in names:
                left, at = names[name]
                if left <= 0 and name[1]:
                    fault(row, '%s copy %d was used up at line %d and is tried again' % (tool, name[1], at))
                elif left <= 0 and before != full:
                    fault(row, '%s, the kind\'s only copy, after the last one was used up at line %d: %d of %d uses, a '
                               'new copy has them all' % (tool, at, before, full))
                elif left > 0 and before != left:
                    fault(row, '%s copy %d had %d uses left after line %d, then %d before this try: one use a try' % (
                        tool, name[1], left, at, before))
            elif tool in seen and before != full:
                fault(row, '%s copy %d, first in the hand, has %d of its %d uses: a copy taken from the stack has them '
                           'all' % (tool, name[1], before, full))
            names[name] = (before - 1, row['line'])
        else:
            if held is not None and held[0] != tool:       # another tool taken: the copy in the hand was put away
                if held[1] > 0:
                    kept.setdefault(held[0], []).append(held[1])
                held = None
            if held is not None and held[1] > 0:
                if before != held[1]:
                    fault(row, '%s had %d uses left after line %d, then %d before this try: one use a try' % (
                        tool, held[1], held[2], before))
            elif tool in seen and before != full:
                if before in kept.get(tool, []):
                    kept[tool].remove(before)                # a copy put away earlier, taken back
                else:
                    fault(row, '%s with %d of its %d uses: neither a new copy nor one put away earlier (%s)' % (
                        tool, before, full, ', '.join(map(str, sorted(kept.get(tool, [])))) or 'none'))
            held = (tool, before - 1, row['line'])
        seen.add(tool)
    return faults, 'by name' if named else 'by uses (a log without the copy column)'


def mechanical(log, values):
    gmst = values['gmst']
    klass = header_class(log['header'])
    faults, counts = [], {'tries': 0, 'skilluses': 0, 'successes': 0, 'raises': 0, 'undecided': 0}
    rows = log['rows']
    copy_faults, copies = tool_copies(rows)
    for index, row in enumerate(rows):
        if row['kind'] == 'try':
            counts['tries'] += 1
            term = fatigue_term(gmst, row['fatigue'], row['fatigue_max'])
            if abs(term - row['fatigue_term']) > TERM_TOLERANCE:
                faults.append('line %d: fatigue term %.4f, the rule gives %.4f' % (row['line'], row['fatigue_term'], term))
            chance = chance_of(gmst, row, row['fatigue_term'])
            if abs(chance - row['chance']) > CHANCE_TOLERANCE:
                faults.append('line %d: chance %.4f, the rule gives %.4f' % (row['line'], row['chance'], chance))
            # near 0 the class is the rule's single precision chance's (try_class); elsewhere a roll within a hair of the
            # logged chance may go either way
            want, by_rule = try_class(gmst, row)
            near = not by_rule and row['chance'] > 0 and abs(row['roll'] - row['chance']) < CHANCE_TOLERANCE
            if want is None:
                counts['undecided'] += 1
            elif row['result'] != want and not near:
                faults.append('line %d: roll %d against chance %s is %s, logged %s' % (
                    row['line'], row['roll'], '%.9g (the rule\'s, near 0)' % chance if by_rule else '%.4f' % row['chance'],
                    want, row['result']))
            # one use spent a try, each copy followed by its own uses (tool_copies)
            faults.extend(copy_faults.get(row['line'], ()))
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
            'faults': len(faults), 'first_faults': faults[:FIRST_FAULTS], **counts, 'copies': copies,
            'fault_lines': sorted({int(f.split()[1].rstrip(':')) for f in faults})}


def windows(rows, kind_word):
    """[(rows of the window, its end event or None)]: the rows between a 'move start' or 'cast start' event whose detail
    starts with KIND_WORD and the next end event of that station. 'ring': every role of the ring but the shooting line;
    'shoot': the shooting line (the ring's start whose detail starts with shoot). The spar has its own (spar_windows)."""
    start_what, end_what = {'cast': ('cast start', 'cast end'), 'ring': ('ring start', 'ring end'),
                            'shoot': ('ring start', 'ring end'),
                            'fall': ('fall start', 'fall end')}.get(kind_word, ('move start', 'move end'))
    skip = 'shoot' if kind_word == 'ring' else None                          # the shooting line is judged apart
    if kind_word in ('ring', 'fall'):
        kind_word = ''                                                       # every role of the ring, every fall
    out, inside = [], None
    for row in rows:
        if row['kind'] == 'event' and row['what'] == start_what and row['detail'].startswith(kind_word) and \
                not (skip and row['detail'].startswith(skip)):
            inside = []
        elif inside is not None and row['kind'] == 'event' and row['what'] == end_what:
            out.append((inside, row))
            inside = None
        elif inside is not None:
            inside.append(row)
    if inside is not None:
        out.append((inside, None))
    return out


def cast_succeeds(chance, roll):
    """aw_cast.c cast_release, as OpenMW 0.53 spellcasting.cpp CastSpell::cast: a roll 0..99 at or over the chance cut to
    a whole number fails, unless the chance is 100 or more."""
    return not (roll >= math.floor(chance) and chance < 100)


def station_verdict(faults, judged):
    return 'unverified' if not judged else 'fail' if faults else 'pass'


def blow_outcome(row):
    """What the rules make of a melee blow from its own rolls (OpenMW 0.53 mwmechanics/combat.cpp getHitChance and
    blockMeleeAttack 71-180, mwclass/npc.cpp hit 584-677; read, not copied): a roll 0..99 at or over the hit chance
    misses; past it, a block roll 0..99 under the block chance blocks (rolled only when a shield faced the blow: -1
    otherwise); else the blow lands. None when there is nothing to check (the dice off, -2; a dead victim, -1)."""
    if row['roll'] < 0:
        return None
    if row['roll'] >= row['chance']:
        return 'miss'
    if 0 <= row['blocked_roll'] < row['block_chance']:
        return 'blocked'
    return 'landed'


def blow_uses(row):
    """The skill uses a blow of the player or on the player makes in the original, all use type 0: the player's blow past
    the hit chance trains its weapon's skill (Hand-to-hand without one) before the block and the damage are weighed, so a
    blocked or a resisted blow trains it too (npc.cpp hit 636-641, Weapon_SuccessfulHit); a blow on the player that his
    shield blocks trains Block (combat.cpp blockMeleeAttack 173, Block_Success); one that lands with health damage
    trains the armour skill of the piece struck, Unarmored for an empty slot (files/data-mw/scripts/omw/combat/local.lua
    applyArmor 20-30, Armor_HitByOpponent: only when the health damage is above 0, so a fist's fatigue blow trains
    none). The armour piece is the game's random pick: any one of the four armour skills is that use."""
    out = []
    if row['outcome'] == 'miss':
        return out
    if row['attacker'] == 'you' and row['skill'] >= 0:
        out.append(('weapon', row['skill']))
    if row['victim'] == 'you':
        if row['outcome'] == 'blocked':
            out.append(('block', BLOCK))
        elif row['outcome'] == 'health' and row['damage'] > 0:
            out.append(('armour', None))
    return out


def ring_station(rows, bad):
    """The ring's verdict: between a ring start and its end, each blow row's outcome from its rolls (blow_outcome), the
    skill uses right after it (up to the next blow) exactly the ones the original makes (blow_uses), each by the
    mechanical rule; no skill use without its blow; the hits past the hit chance and the blocks under the block chance
    against their expectation (chance / 100 a blow, |z| at most 3.29 each)."""
    faults, counts = [], {'stations': 0, 'blows': 0, 'hits': 0, 'blocks': 0, 'skilluses': 0}
    hit = [0, 0.0, 0.0]
    block = [0, 0.0, 0.0]
    for inside, _ in windows(rows, 'ring'):
        counts['stations'] += 1
        blow = None
        expected = []
        for row in inside + [None]:
            if row is None or row['kind'] == 'blow':
                if blow is not None and expected:
                    faults.append('line %d: the blow made no %s use (skill %s)' % (
                        blow['line'], expected[0][0], 'of the armour' if expected[0][1] is None else expected[0][1]))
                if row is None:
                    break
                blow, expected = row, blow_uses(row)
                counts['blows'] += 1
                want = blow_outcome(row)
                got = 'landed' if row['outcome'] in ('fatigue', 'health') else row['outcome']
                if want is not None and want != got:
                    faults.append('line %d: roll %d against chance %d, block roll %d against %d: %s, logged %s' % (
                        row['line'], row['roll'], row['chance'], row['blocked_roll'], row['block_chance'], want,
                        row['outcome']))
                if want is not None and 0 < row['chance'] < 100:
                    p = row['chance'] / 100.0
                    hit[0] += row['roll'] < row['chance']
                    hit[1], hit[2] = hit[1] + p, hit[2] + p * (1 - p)
                    counts['hits'] += row['roll'] < row['chance']
                if want is not None and row['blocked_roll'] >= 0 and 0 < row['block_chance'] < 100:
                    p = row['block_chance'] / 100.0
                    block[0] += row['blocked_roll'] < row['block_chance']
                    block[1], block[2] = block[1] + p, block[2] + p * (1 - p)
                    counts['blocks'] += row['blocked_roll'] < row['block_chance']
            elif row['kind'] == 'skilluse':
                counts['skilluses'] += 1
                if row['line'] in bad:
                    faults.append('line %d: its progress does not follow the rule (mechanical)' % row['line'])
                match = next((k for k, (what, skill) in enumerate(expected) if row['use'] == 0 and (
                    row['skill'] == skill if skill is not None else row['skill'] in ARMOUR_SKILLS)), None)
                if blow is None or match is None:
                    faults.append('line %d: skill %d use %d without a blow that makes it' % (
                        row['line'], row['skill'], row['use']))
                else:
                    expected.pop(match)
    report = dict(counts)
    for name, (n, mean, var) in (('hit', hit), ('block', block)):
        z = round((n - mean) / math.sqrt(var), 3) if var > 0 else 0.0
        report['%s_expected' % name], report['%s_z' % name] = round(mean, 3), z
        if abs(z) > Z_LIMIT:
            faults.append('the %ss %d against an expectation of %.2f: z %.2f' % (name, n, mean, z))
    report.update({'z_limit': Z_LIMIT, 'faults': faults[:FIRST_FAULTS],
                   'verdict': station_verdict(faults, counts['blows'])})
    return report


MARKSMAN = 23                  # components/esm3/loadskil.hpp: Marksman; the bow's, the crossbow's and a thrown weapon's
RANGED = (10, 11, 12)          # the engine's weapon codes (1 + the original's type): bow, crossbow, thrown
# the shooting line's end: its Marksman uses apart from its other skill uses (GYM-SHOOT-PARTNER-RESET-SHOTS-STOP-SHORT-74);
# up to v0.0.74-dev4 one count of every skill use (every)
SHOT_END = re.compile(r'shoot, (\d+) of \d+ shots, (\d+) hits, (\d+) missed, (\d+) stopped short, (\d+) lost, '
                      r'(?:(?P<marksman>\d+) Marksman uses, (?P<other>\d+) other skill uses|(?P<every>\d+) skill uses)')


def shot_outcome(row):
    """What the rules make of a shot's roll (OpenMW 0.53 combat.cpp projectileHit 242-251, getHitChance; read, not
    copied): a roll 0..99 at or over the hit chance misses, else it hits; a shot is never blocked. None when there is
    nothing to check (the dice off, -2; a dead target, -1)."""
    if row['roll'] < 0:
        return None
    return 'miss' if row['roll'] >= row['chance'] else 'hit'


def shoot_station(rows, bad):
    """The shooting line's verdict (GYM-MARKSMAN-STATION-74): every rolled shot of the log, its outcome from its roll
    (shot_outcome), never blocked, the shot of a bow, crossbow or thrown weapon on the shooter's sheet (another is rolled
    as the fists, GYM-SHOOT-RANGED-WEAPON-UNSEEN-74) and of Marksman; right after it (up to the next
    shot or blow) its skill's use 0 exactly when it got past the hit chance, one of no effect too, and none after a miss
    (projectileHit returns before the use, 244-251) or after a shot that stopped without a roll (no actor struck: 230,
    268-276); between the shooting line's start and end every loosed shot ended (rolled or stopped) or logged lost before
    the next, no skill use but a shot's (or a blow's there, by the ring's rule: a blow of the partner's under way when the
    line began), the end's counts the window's, its Marksman uses apart from the others; the hits against their
    expectation (chance / 100 a shot, |z| at most 3.29)."""
    faults, made = [], set()
    counts = {'stations': 0, 'loosed': 0, 'rolled': 0, 'stopped': 0, 'hits': 0, 'misses': 0, 'skilluses': 0}
    hit = [0, 0.0, 0.0]
    for index, row in enumerate(rows):
        if row['kind'] != 'shot':
            continue
        if row['event'] in counts:
            counts[row['event']] += 1
        if row['event'] not in ('rolled', 'stopped'):
            continue
        following = next((r for r in rows[index + 1:] if r['kind'] in ('shot', 'skilluse', 'blow')), None)
        use = following if following is not None and following['kind'] == 'skilluse' else None
        if row['event'] == 'stopped':
            if use is not None and (use['skill'], use['use']) == (MARKSMAN, 0):
                faults.append('line %d: a shot that struck no actor made a Marksman use' % use['line'])
                made.add(use['line'])
            continue
        got = 'miss' if row['outcome'] == 'miss' else 'blocked' if row['outcome'] == 'blocked' else 'hit'
        want = shot_outcome(row)
        if got == 'blocked':
            faults.append('line %d: a shot logged blocked (a shot is never blocked)' % row['line'])
        elif want is not None and want != got:
            faults.append('line %d: roll %d against chance %d: %s, logged %s' % (
                row['line'], row['roll'], row['chance'], want, row['outcome']))
        if row['weapon'] not in RANGED:
            # GYM-SHOOT-RANGED-WEAPON-UNSEEN-74: the shooter's sheet without the bow, crossbow or thrown weapon in hand
            # rolls the shot with Hand-to-hand and the fists' damage (projectileHit 232-266 takes the weapon's)
            faults.append('line %d: a shot rolled with weapon %d on the shooter\'s sheet, not a bow, crossbow or thrown '
                          'weapon (rolled as the fists)' % (row['line'], row['weapon']))
        elif row['skill'] != MARKSMAN:
            faults.append('line %d: a shot of weapon %d trains skill %d, the original Marksman' % (
                row['line'], row['weapon'], row['skill']))
        if want is not None and 0 < row['chance'] < 100:
            p = row['chance'] / 100.0
            hit[0] += row['roll'] < row['chance']
            hit[1], hit[2] = hit[1] + p, hit[2] + p * (1 - p)
        counts['hits'] += got == 'hit'
        counts['misses'] += got == 'miss'
        own = use is not None and (use['skill'], use['use']) == (row['skill'], 0)
        if got != 'miss' and not own:
            faults.append('line %d: a shot past the hit chance made no use of skill %d' % (row['line'], row['skill']))
        elif own and got == 'miss':
            faults.append('line %d: a missed shot made a skill %d use (a miss trains none)' % (use['line'], row['skill']))
        if own:
            made.add(use['line'])
            counts['skilluses'] += 1
            if use['line'] in bad:
                faults.append('line %d: its progress does not follow the rule (mechanical)' % use['line'])
    # inside the shooting line, the uses a blow there makes (a blow of the partner's already under way when the line began,
    # on the player: its armour or Unarmored, by the ring's rule, blow_uses) are the blow's, right after it
    blown = set()
    for inside, _ in windows(rows, 'shoot'):
        expected = []
        for row in inside:
            if row['kind'] == 'shot':
                expected = []
            elif row['kind'] == 'blow':
                expected = blow_uses(row)
            elif row['kind'] == 'skilluse' and row['line'] not in made:
                match = next((k for k, (_, skill) in enumerate(expected) if row['use'] == 0 and (
                    row['skill'] == skill if skill is not None else row['skill'] in ARMOUR_SKILLS)), None)
                if match is not None:
                    expected.pop(match)
                    blown.add(row['line'])
    # a Marksman use with no shot before it: inside the shooting line, any use but a blow's; elsewhere a Marksman use (the
    # melee ring's windows are the ring's to judge, so a fault there is told apart)
    ringed = {r['line'] for inside, _ in windows(rows, 'ring') for r in inside}
    shooting = {r['line'] for inside, _ in windows(rows, 'shoot') for r in inside}
    for row in rows:
        if row['kind'] == 'skilluse' and row['line'] not in made and row['line'] not in blown and (
                row['line'] in shooting or ((row['skill'], row['use']) == (MARKSMAN, 0) and row['line'] not in ringed)):
            faults.append('line %d: skill %d use %d without a shot that makes it' % (row['line'], row['skill'], row['use']))
    for inside, end in windows(rows, 'shoot'):
        counts['stations'] += 1
        flying, rolled, hits, misses, stopped, lost, marksman, other = None, 0, 0, 0, 0, 0, 0, 0
        for row in inside:
            if row['kind'] == 'skilluse':
                if (row['skill'], row['use']) == (MARKSMAN, 0):
                    marksman += 1
                else:
                    other += 1
            elif row['kind'] == 'event' and row['what'] == 'ring stall' and 'never ended' in row['detail']:
                lost += 1
                flying = None
            elif row['kind'] == 'shot' and row['event'] == 'loosed':
                if flying is not None:
                    faults.append('line %d: a shot loosed while the one of line %d had not ended' % (
                        row['line'], flying['line']))
                flying = row
            elif row['kind'] == 'shot':
                if flying is None:                                           # loosed before the start: not the line's
                    continue
                flying = None
                if row['event'] == 'rolled':
                    rolled += 1
                    hits += row['outcome'] != 'miss'
                    misses += row['outcome'] == 'miss'
                else:
                    stopped += 1
        told = SHOT_END.match(end['detail']) if end is not None else None
        if told:
            said = tuple(int(n) for n in told.groups()[:5])
            window = (rolled, hits, misses, stopped, lost)
            if told['marksman'] is not None:
                said += (int(told['marksman']), int(told['other']))
                window += (marksman, other)
                names = '%s Marksman uses, %s other uses'
            else:
                said += (int(told['every']),)
                window += (marksman + other,)
                names = '%s uses'
            if said != window:
                faults.append(('line %d: the end counts %s shots, %s hits, %s missed, %s stopped, %s lost, ' + names +
                               '; the window ' + ', '.join(['%d'] * len(window))) % ((end['line'],) + said + window))
    report = dict(counts)
    z = round((hit[0] - hit[1]) / math.sqrt(hit[2]), 3) if hit[2] > 0 else 0.0
    report.update({'hit_expected': round(hit[1], 3), 'hit_z': z, 'z_limit': Z_LIMIT})
    if abs(z) > Z_LIMIT:
        faults.append('the hits %d against an expectation of %.2f: z %.2f' % (hit[0], hit[1], z))
    report.update({'faults': faults[:FIRST_FAULTS], 'verdict': station_verdict(faults, counts['rolled'])})
    return report


# the spar (GYM-MENU-SPAR-PICKER-75; engine/aga/src/aw_gym.c spar_start, spar_round_end, spar_end): its length as
# aw_gym_rules.c AW_GymSparLength says it, its round and end rows, and the line a side falls under (AW_GYM_SPAR_LINE:
# a third of its maximum health; whole numbers in the log, so a side within one point of the line may be either)
SPAR_LENGTH = re.compile(r'^(?:(?P<seconds>\d+) s)?(?: or )?(?:(?P<rounds>\d+) rounds?)?(?P<death> to the death)?$')
SPAR_SIDES = r'blows (?P<by_you>\d+) by you, (?P<by_it>\d+) by it; you (?P<you>-?\d+) of (?P<you_max>-?\d+); ' \
             r'it (?P<it>-?\d+) of (?P<it_max>-?\d+); (?P<why>.+)$'
SPAR_ROUND = re.compile(r'^(?P<round>\d+); (?P<time>\d+\.\d) s; ' + SPAR_SIDES)
SPAR_END = re.compile(r'^(?P<rounds>\d+) rounds; (?P<time>\d+\.\d) s; ' + SPAR_SIDES)
SPAR_LINE = 3
SPAR_FELL = {'you fell': ('you',), 'it fell': ('it',), 'both fell': ('you', 'it'), 'you died': ('you',),
             'it died': ('it',)}
# the skills only a melee blow trains (use 0): Block and the melee weapons' and Hand-to-hand (Blunt Weapon, Long Blade,
# Axe, Spear, Short Blade; components/esm3/loadskil.hpp); in a spar a use of one without its blow is a fault, every other
# skill the player trains as in play (an armour skill too: a partner's arrow lands without a blow row)
SPAR_BLOW_SKILLS = (BLOCK, 4, 5, 6, 7, 22, 26)


def spar_down(health, maximum, death):
    """aw_gym_rules.c AW_GymSparDown for one side from the log's whole numbers (each rounded half away from 0, so within
    half a point of the engine's): (surely down, surely up). At a death only when the spar is to the death; else under a
    third of the maximum; a side whose numbers allow either side of the line is neither."""
    if death:
        return health <= 0, health > 0
    return (health + 0.5) * SPAR_LINE <= maximum - 0.5, (health - 0.5) * SPAR_LINE >= maximum + 0.5


def spar_windows(rows):
    """[(the spar start row, the rows after it, its end row or None)]: a start with no end (a cut log, or a start after
    it) is judged as far as it goes."""
    out, start, inside = [], None, []
    for row in rows:
        if row['kind'] == 'event' and row['what'] == 'spar start':
            if start is not None:
                out.append((start, inside, None))
            start, inside = row, []
        elif start is not None and row['kind'] == 'event' and row['what'] == 'spar end':
            out.append((start, inside, row))
            start = None
        elif start is not None:
            inside.append(row)
    if start is not None:
        out.append((start, inside, None))
    return out


def spar_station(rows, bad):
    """The spar's verdict (GYM-MENU-SPAR-PICKER-75): a free fight, so no blow count is asked; between its start and end
    each blow row's outcome from its rolls and the skill uses right after it the original's (blow_outcome, blow_uses, the
    ring's rules), a use only a blow makes (SPAR_BLOW_SKILLS) never without its blow, the other skills free (the player
    moves and casts as in play), each by the mechanical rule; each round row numbered in turn, its blows each way the
    blow rows since the round began (the start or the last "spar restore": the partner of the round before is gone
    between them), the side it names as fallen under the line by its own health numbers and the other not (or dead, at
    a death); the end's rounds and blows the window's, its reason the length asked at the start: "the rounds" only when
    as many rounds were logged as asked, "the time" only when the seconds asked had gone."""
    faults, counts = [], {'stations': 0, 'rounds': 0, 'blows': 0, 'by_you': 0, 'by_it': 0, 'skilluses': 0}
    for start, inside, end in spar_windows(rows):
        counts['stations'] += 1
        told = start['detail'].split('; ')
        length = SPAR_LENGTH.match(told[2]) if len(told) > 2 else None
        if length is None or not (length['seconds'] or length['rounds']):
            faults.append('line %d: the spar\'s length is not one aw_gym_rules.c says: %s' % (start['line'], start['detail']))
            continue
        seconds, rounds, death = int(length['seconds'] or 0), int(length['rounds'] or 0), bool(length['death'])
        blow, expected, counting = None, [], True
        mine = theirs = all_mine = all_theirs = rounds_seen = 0
        for row in inside + [None]:
            if row is None or row['kind'] == 'blow':
                if blow is not None and expected:
                    faults.append('line %d: the blow made no %s use (skill %s)' % (
                        blow['line'], expected[0][0], 'of the armour' if expected[0][1] is None else expected[0][1]))
                if row is None:
                    break
                blow, expected = row, blow_uses(row)
                counts['blows'] += 1
                want = blow_outcome(row)
                got = 'landed' if row['outcome'] in ('fatigue', 'health') else row['outcome']
                if want is not None and want != got:
                    faults.append('line %d: roll %d against chance %d, block roll %d against %d: %s, logged %s' % (
                        row['line'], row['roll'], row['chance'], row['blocked_roll'], row['block_chance'], want,
                        row['outcome']))
                if counting and row['attacker'] == 'you' and row['victim'] != 'you':
                    mine += 1
                elif counting and row['victim'] == 'you' and row['attacker'] != 'you':
                    theirs += 1
            elif row['kind'] == 'skilluse':
                if row['line'] in bad:
                    faults.append('line %d: its progress does not follow the rule (mechanical)' % row['line'])
                match = next((k for k, (_, skill) in enumerate(expected) if row['use'] == 0 and (
                    row['skill'] == skill if skill is not None else row['skill'] in ARMOUR_SKILLS)), None)
                if match is not None:
                    expected.pop(match)
                    counts['skilluses'] += 1
                elif row['skill'] in SPAR_BLOW_SKILLS:
                    faults.append('line %d: skill %d use %d without a blow that makes it' % (
                        row['line'], row['skill'], row['use']))
            elif row['kind'] == 'event' and row['what'] == 'spar restore':
                counting, mine, theirs = True, 0, 0
            elif row['kind'] == 'event' and row['what'] == 'round':
                rounds_seen += 1
                got = SPAR_ROUND.match(row['detail'])
                if got is None:
                    faults.append('line %d: a round row not as the engine writes it: %s' % (row['line'], row['detail']))
                    continue
                if int(got['round']) != rounds_seen:
                    faults.append('line %d: round %s, the %d. of the spar' % (row['line'], got['round'], rounds_seen))
                if (int(got['by_you']), int(got['by_it'])) != (mine, theirs):
                    faults.append('line %d: the round counts blows %s by you, %s by it; its window %d and %d' % (
                        row['line'], got['by_you'], got['by_it'], mine, theirs))
                fell = SPAR_FELL.get(got['why'])
                if fell is None:
                    faults.append('line %d: a round that ends with nobody down (%s)' % (row['line'], got['why']))
                else:
                    died = got['why'].endswith('died')
                    for side in ('you', 'it'):
                        health, maximum = int(got[side]), int(got[side + '_max'])
                        if died and side == 'it':
                            continue                                     # its death is the game's (AW_ActorIsDead)
                        down, up = (health <= 0, health > 0) if died else spar_down(health, maximum, death)
                        if side in fell and up:
                            faults.append('line %d: %s, at %d of %d: over the line' % (
                                row['line'], got['why'], health, maximum))
                        elif side not in fell and down and not died:
                            faults.append('line %d: %s, while %s at %d of %d is under it too' % (
                                row['line'], got['why'], side, health, maximum))
                all_mine, all_theirs = all_mine + mine, all_theirs + theirs
                counting, mine, theirs = False, 0, 0
        counts['rounds'] += rounds_seen
        counts['by_you'] += all_mine + (mine if counting else 0)
        counts['by_it'] += all_theirs + (theirs if counting else 0)
        told = SPAR_END.match(end['detail']) if end is not None else None
        if end is not None and told is None:
            faults.append('line %d: a spar end not as the engine writes it: %s' % (end['line'], end['detail']))
        if told is None:
            continue
        total = (all_mine + (mine if counting else 0), all_theirs + (theirs if counting else 0))
        if int(told['rounds']) != rounds_seen:
            faults.append('line %d: the end counts %s rounds, the window %d' % (end['line'], told['rounds'], rounds_seen))
        if (int(told['by_you']), int(told['by_it'])) != total:
            faults.append('line %d: the end counts blows %s by you, %s by it; the window %d and %d' % (
                (end['line'], told['by_you'], told['by_it']) + total))
        if told['why'] == 'the rounds' and (not rounds or rounds_seen != rounds):
            faults.append('line %d: ended on the rounds after %d of %d' % (end['line'], rounds_seen, rounds))
        if told['why'] == 'the time' and (not seconds or float(told['time']) < seconds):
            faults.append('line %d: ended on the time at %s s of %d' % (end['line'], told['time'], seconds))
        if rounds and rounds_seen > rounds:
            faults.append('line %d: %d rounds fought of %d asked' % (end['line'], rounds_seen, rounds))
    report = dict(counts)
    report.update({'faults': faults[:FIRST_FAULTS], 'verdict': station_verdict(faults, counts['stations'])})
    return report


ACROBATICS = 20
FALL_USE = 1                  # Acrobatics_Fall (components/esm3/loadskil.hpp 65-77)
LOSS_TOLERANCE = 0.002        # the log keeps the health lost to 5 decimals and its inputs to 3; the engine adds in
HEALTH_STEP_TOLERANCE = 0.002  # single precision
DROP_TOLERANCE = 4.0          # original units between a drop's height and the height its landing fell


def fall_damage(gmst, height, acrobatics, jump):
    """OpenMW 0.53 character.cpp getFallDamage 282-311 (read, not copied): nothing under fFallDamageDistanceMin; else
    (fFallDistanceBase + fFallDistanceMult x max(0, height - fFallDamageDistanceMin - (1.5 x Acrobatics + Jump))) x
    (fFallAcroBase + fFallAcroMult x (100 - Acrobatics))."""
    if height < gmst['fFallDamageDistanceMin']:
        return 0.0
    x = max(0.0, height - gmst['fFallDamageDistanceMin'] - (1.5 * acrobatics + jump))
    return (gmst['fFallDistanceBase'] + gmst['fFallDistanceMult'] * x) * (
        gmst['fFallAcroBase'] + gmst['fFallAcroMult'] * (100 - acrobatics))


def fall_outcome(gmst, row):
    """What the original makes of a landing (character.cpp 2243-2277): (the damage, the health lost, the knockdown, the
    Acrobatics_Fall use, near: the knockdown within a hair of its line, either side allowed). The health lost is the damage
    x (1 - 0.25 x the fatigue term); a knockdown when the damage is over Acrobatics x the fatigue term; the use (the
    player's) when the damage is over 0 and there is no knockdown."""
    damage = fall_damage(gmst, row['height'], row['acrobatics'], row['jump'])
    term = fatigue_term(gmst, row['fatigue'], row['fatigue_max'])
    line = row['acrobatics'] * term
    knockdown = damage > 0 and damage > line
    near = damage > 0 and abs(damage - line) <= max(1e-3, 1e-5 * line)
    return damage, damage * (1 - 0.25 * term) if damage > 0 else 0.0, knockdown, damage > 0 and not knockdown, near


def fall_station(rows, values, bad):
    """The fall's verdict (fall_outcome per fall row; the use right after it; the drops of the fall shaft): unverified
    without the fall's settings or without a fall row."""
    gmst = values.get('gmst', {})
    lack = [name for name in FALL_GMSTS if name not in gmst]
    falls = [(i, r) for i, r in enumerate(rows) if r['kind'] == 'fall']
    counts = {'falls': len(falls), 'hurt': 0, 'knockdowns': 0, 'skilluses': 0, 'stations': 0, 'drops': 0, 'landed': 0,
              'stalls': 0}
    if lack or not falls:
        return {**counts, 'faults': [], 'verdict': 'unverified',
                'note': 'the fall settings missing: ' + ', '.join(lack) if lack else 'no fall rows'}
    faults = []
    after = {}                                                           # a fall use's line: its landing
    # the run lane's and the jump spot's windows: their uses are the movement station's to judge (only their own skill
    # and use type), so a wrong use there is told apart from a fall's; the landings in them are still judged here
    moving = {r['line'] for inside, _ in windows(rows, '') for r in inside}
    for index, row in falls:
        damage, loss, knockdown, use, near = fall_outcome(gmst, row)
        if abs(row['loss'] - loss) > max(LOSS_TOLERANCE, 1e-4 * loss):
            faults.append('line %d: a fall of %.3f at Acrobatics %g lost %.5f health, the rule gives %.5f' % (
                row['line'], row['height'], row['acrobatics'], row['loss'], loss))
        if bool(row['knockdown']) != knockdown and not near:
            faults.append('line %d: knockdown %d, the rule gives %d (damage %.4f against %.4f)' % (
                row['line'], row['knockdown'], knockdown, damage, row['acrobatics'] * fatigue_term(
                    gmst, row['fatigue'], row['fatigue_max'])))
        if abs(row['health_after'] - max(0.0, row['health_before'] - row['loss'])) > HEALTH_STEP_TOLERANCE:
            faults.append('line %d: health %.3f before, %.3f after: not the %.5f lost' % (
                row['line'], row['health_before'], row['health_after'], row['loss']))
        counts['hurt'] += loss > 0
        counts['knockdowns'] += knockdown
        if row['line'] in moving:
            continue
        following = next((r for r in rows[index + 1:] if r['kind'] in ('fall', 'skilluse')), None)
        used = following is not None and following['kind'] == 'skilluse' and \
            (following['skill'], following['use']) == (ACROBATICS, FALL_USE)
        want = (not row['knockdown'] and loss > 0) if near else use       # at the line: the logged side's rule
        if want and not used:
            faults.append('line %d: a landing that cost health without a knockdown, and no Acrobatics fall use' %
                          row['line'])
        elif used and not want:
            faults.append('line %d: a %s made an Acrobatics fall use' % (
                following['line'], 'knockdown' if loss > 0 else 'landing that cost no health'))
        if used:
            after[following['line']] = row
    for row in rows:
        if row['kind'] == 'skilluse' and (row['skill'], row['use']) == (ACROBATICS, FALL_USE) and \
                row['line'] not in moving:
            counts['skilluses'] += 1
            if row['line'] not in after:
                faults.append('line %d: an Acrobatics fall use without its landing' % row['line'])
            if row['line'] in bad:
                faults.append('line %d: its progress does not follow the rule (mechanical)' % row['line'])
    for inside, end in windows(rows, 'fall'):
        counts['stations'] += 1
        drops = landed = uses = 0
        for at, row in enumerate(inside):
            if row['kind'] == 'skilluse':
                if (row['skill'], row['use']) != (ACROBATICS, FALL_USE):
                    faults.append('line %d: the fall shaft trained skill %d use %d' % (row['line'], row['skill'],
                                                                                       row['use']))
                else:
                    uses += 1
            elif row['kind'] == 'event' and row['what'] == 'drop':
                drops += 1
                asked = re.search(r': (-?\d+) original units', row['detail'])
                nxt = next((r for r in inside[at + 1:] if r['kind'] == 'fall' or (
                    r['kind'] == 'event' and r['what'] in ('drop', 'fall stall'))), None)
                if nxt is not None and nxt['kind'] == 'event' and nxt['what'] == 'fall stall':
                    counts['stalls'] += 1
                elif nxt is None or nxt['kind'] != 'fall':
                    faults.append('line %d: a drop without its landing' % row['line'])
                else:
                    landed += 1
                    if asked and abs(nxt['height'] - int(asked[1])) > DROP_TOLERANCE:
                        faults.append('line %d: the landing fell %.3f, its drop was %s (not the recall up)' % (
                            nxt['line'], nxt['height'], asked[1]))
        counts['drops'] += drops
        counts['landed'] += landed
        told = re.match(r'fall, (\d+) of \d+ falls, \d+ hurt, \d+ knocked down, (\d+) skill uses', end['detail']) \
            if end is not None else None
        if told and (int(told[1]), int(told[2])) != (landed, uses):
            faults.append('line %d: the end counts %s falls and %s uses, the window %d and %d' % (
                end['line'], told[1], told[2], landed, uses))
    return {**counts, 'faults': faults[:FIRST_FAULTS], 'verdict': station_verdict(faults, falls)}


def stations(log, mech, stat, values=None):
    """The verdict per station: what each station's own rows prove, the skill-use arithmetic of its rows taken from the
    mechanical check (its faults by line)."""
    rows, bad = log['rows'], set(mech.get('fault_lines', ()))
    out = {}
    tries = [r for r in rows if r['kind'] == 'try']
    out['security'] = {'tries': len(tries), 'verdict': 'unverified' if not tries else
                       'fail' if any(r['line'] in bad for r in tries) or stat['verdict'] == 'fail' else 'pass'}
    for name in ('run', 'jump'):
        uses = STATION_USES[name]
        faults, counts = [], {'stations': 0, 'laps': 0, 'returns': 0, 'skilluses': 0}
        for inside, end in windows(rows, 'run' if name == 'run' else 'jumps'):
            counts['stations'] += 1
            own = 0
            for at, row in enumerate(inside):
                if row['kind'] == 'skilluse':
                    counts['skilluses'] += 1
                    if row['use'] not in uses.get(row['skill'], ()):
                        faults.append('line %d: the %s trained skill %d use %d' % (row['line'], name, row['skill'], row['use']))
                    else:
                        own += 1
                    if row['line'] in bad:
                        faults.append('line %d: its progress does not follow the rule (mechanical)' % row['line'])
                elif row['kind'] == 'event' and row['what'] == 'lap':
                    counts['laps'] += 1
                    after = inside[at + 1] if at + 1 < len(inside) else None
                    if after is not None and not (after['kind'] == 'event' and after['what'] == 'return'):
                        faults.append('line %d: a lap without its recall to the start right after it' % row['line'])
                elif row['kind'] == 'event' and row['what'] == 'return':
                    counts['returns'] += 1
                    before = inside[at - 1] if at else None
                    if before is None or not (before['kind'] == 'event' and before['what'] == 'lap'):
                        faults.append('line %d: a recall that does not follow a lap (the way back must train nothing)'
                                      % row['line'])
            if name == 'run' and counts['laps'] and not own:
                faults.append('a run of %d laps without an Athletics use' % counts['laps'])
            if name == 'jump' and end is not None:
                done = end['detail'].split(',')[1].split()[0] if ',' in end['detail'] else ''
                if done.isdigit() and int(done) != own:
                    faults.append('line %d: %s jumps counted, %d Acrobatics jump uses logged' % (end['line'], done, own))
        out[name] = {**counts, 'faults': faults[:FIRST_FAULTS], 'verdict': station_verdict(faults, counts['stations'])}
    casts = [(i, r) for i, r in enumerate(rows) if r['kind'] == 'cast']
    faults, mean, var, ok = [], 0.0, 0.0, 0
    for index, row in casts:
        want = cast_succeeds(row['chance'], row['roll'])
        if (row['result'] == 'success') != want:
            faults.append('line %d: roll %d against chance %.4f %s, logged %s' % (
                row['line'], row['roll'], row['chance'], 'succeeds' if want else 'fails', row['result']))
        following = next((r for r in rows[index + 1:] if r['kind'] in ('cast', 'skilluse', 'try')), None)
        used = following is not None and following['kind'] == 'skilluse' and following['skill'] == row['skill']
        if row['result'] == 'success' and row['skill'] >= 0:
            ok += 1
            if not used or following['use'] != 0:
                faults.append('line %d: a successful cast without its Spellcast_Success use of skill %d' % (
                    row['line'], row['skill']))
            elif following['line'] in bad:
                faults.append('line %d: its progress does not follow the rule (mechanical)' % following['line'])
        elif used:
            faults.append('line %d: a failed cast raised a skill use (only a success does)' % row['line'])
        if 0 < row['chance'] < 100:
            p = math.floor(row['chance']) / 100.0
            mean, var = mean + p, var + p * (1 - p)
    z = round((ok - mean) / math.sqrt(var), 3) if var > 0 else 0.0
    if abs(z) > Z_LIMIT:
        faults.append('the successes %d against an expectation of %.2f: z %.2f' % (ok, mean, z))
    out['cast'] = {'casts': len(casts), 'successes': ok, 'expected': round(mean, 3), 'z': z, 'z_limit': Z_LIMIT,
                   'faults': faults[:FIRST_FAULTS], 'verdict': station_verdict(faults, casts)}
    out['ring'] = ring_station(rows, bad)
    out['fall'] = fall_station(rows, values or {}, bad)
    out['shoot'] = shoot_station(rows, bad)
    out['spar'] = spar_station(rows, bad)
    return out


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
    stat = statistical(log)
    report = {'log': str(log_path), 'header': header, 'integrity': integrity(log), 'mechanical': mech,
              'statistical': stat, 'persistence': persistence(log), 'gym_world': gym_world(log, mech),
              'stations': stations(log, mech, stat, values)}
    core = [report[k]['verdict'] for k in ('integrity', 'mechanical', 'statistical')]
    station_fail = any(s['verdict'] == 'fail' for s in report['stations'].values())
    report['verdict'] = 'fail' if 'fail' in core or station_fail or 'fail' in (report['persistence']['verdict'],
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
    for name, station in sorted(report.get('stations', {}).items()):
        print('GYM STATION %s %s' % (name, station['verdict'].upper()))
    print('GYM VERDICT %s' % report['verdict'].upper())
    return {'pass': 0, 'fail': 1}.get(report['verdict'], 2)


if __name__ == '__main__':
    sys.exit(main())
