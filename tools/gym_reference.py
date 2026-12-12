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
                 (a save and a load in the world: dbg gym state TAG); dbg gym reset gives the entry state back
  gym = world    the same rules hold for the tries in the gym and at a real lock (mode world)

The game's values come from the masters (--masters, the later file wins) or a values file (--values JSON: {"gmst": {name:
value}, "skills": {"18": {"specialization": 2, "use": [4 values]}}}); the log's own header names the class and its skills.
plan: the tries a measurement needs, n = z^2 p (1 - p) / h^2 for a success rate p to +-h at |z| = 3.29."""
import argparse
import json
import math
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

FORMAT = 'AWGYM1'
SECURITY = 18
Z_LIMIT = 3.29
GMSTS = ('fPickLockMult', 'fTrapCostMult', 'fFatigueBase', 'fFatigueMult', 'fMajorSkillBonus', 'fMinorSkillBonus',
         'fMiscSkillBonus', 'fSpecialSkillBonus')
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
    """The GMSTS and the skills' specialization and use values from TES3 masters (the later file wins)."""
    from mwad.esm import records, subrecords, string
    values = {'gmst': {}, 'skills': {}}
    wanted = {name.casefold(): name for name in GMSTS}
    for path in paths:
        for tag, flags, body in records(Path(path).read_bytes()):
            if tag not in ('GMST', 'SKIL') or flags & 0x20:
                continue
            fields = dict(subrecords(body))
            if 'DELE' in fields:
                continue
            if tag == 'GMST':
                name = wanted.get(string(fields.get('NAME', b'')).casefold())
                if name and len(fields.get('FLTV', b'')) == 4:
                    values['gmst'][name] = struct.unpack('<f', fields['FLTV'])[0]
            elif len(fields.get('INDX', b'')) == 4 and len(fields.get('SKDT', b'')) == 24:
                index = struct.unpack('<i', fields['INDX'])[0]
                _, special, *use = struct.unpack('<ii4f', fields['SKDT'])
                values['skills'][str(index)] = {'specialization': special, 'use': use}
    return values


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


def persistence(log):
    """leave = back; back = every state row after it until the next try, skill use or gym visit (dbg gym state TAG,
    after a save and a load in the world); enter = reset-after."""
    rows = log['rows']
    checks, verdict = [], 'unverified'

    def same(a, b, what):
        differ = [f for f in STATE_FIELDS if a[f] != b[f]]
        checks.append({'check': what, 'lines': [a['line'], b['line']], 'equal': not differ, 'differ': differ})
        return not differ
    ok = True
    for at, row in enumerate(rows):
        if row['kind'] != 'state':
            continue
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
    args = parser.parse_args(argv)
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
