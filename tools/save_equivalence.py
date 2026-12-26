#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Save and load equivalence: two runs of one macro entry, straight and with a save and its load at its equivalence
point, compared part by part and entry by entry (SAVE-LOAD-EQUIVALENCE-REGRESSION-76).

A rung marks a stage boundary with `call mechanics/saves/equiv_point LABEL` and its end with `call
mechanics/saves/equiv_final LABEL`. Its two sessions (tools/macro_library.py session NAME --equiv straight|reload,
tools/engine_smoke.py --macro NAME --equiv ...) list the game's state with `dbg savecheck list` (engine/aga/src/
aw_savecmd.c check_list; one `sc|PART|KEY|FIELDS` line an entry between a begin and an end line that counts them):

    LABEL-before  at the point; in the reloaded run right after the save is written
    LABEL-at      once the place has settled; in the reloaded run after the save's load
    LABEL-later   ten seconds of play later
    LABEL-final   at the rung's end (when it has one)

The judgement, entry by entry and field by field:

    load   the reloaded run's LABEL-before against its LABEL-at: what the load gave back against what was saved
    at, later, final
           the straight run against the reloaded run at the same list; a field that already differed between the two
           runs' LABEL-before (each run's own pace, a random roll before the point) is not judged and is named so,
           since the save and its load cannot have caused it

A difference fails with its part, its entry (the quest, the item, the actor's reference, the script and its variable's
slot) and the field. The differences that time and chance make by themselves are allowed only by name, per part, entry
form and field, each with its reason, in ONE file: tests/macros/save-equivalence.json (`check` reads its rules; an
allowance that would take a whole part or a whole entry is refused).

    save_equivalence.py compare STRAIGHT RELOADED --point LABEL [--allow FILE] [--json OUT]
    save_equivalence.py snapshots LOG
    save_equivalence.py check [FILE]

STRAIGHT and RELOADED are console logs, or run folders holding logs/console.log (tools/engine_smoke.py --out). compare
ends with "SAVE EQUIVALENCE RESULT PASS|FAIL point LABEL: ..." and exits 0 on PASS, 1 on FAIL; a snapshot that is
missing or cut (its end line's count not met) is a FAIL, never a pass. Standard library only.
"""
import argparse
import fnmatch
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOWANCES = 'tests/macros/save-equivalence.json'
SCHEMA = 'save-equivalence 1'
# the parts in the engine's order (aw_savecmd_rules.c AW_SaveCheckListPartName): dbg savecheck's fourteen, then locals
PARTS = ('place', 'bars', 'character', 'inventory', 'journal', 'globals', 'objects', 'actors', 'levelled', 'packages',
         'spells', 'effects', 'standing', 'clock', 'locals')
STAGES = ('load', 'at', 'later', 'final')
LISTS = ('before', 'at', 'later', 'final')
LABEL = re.compile(r'^[A-Za-z0-9_-]{1,17}$')
BEGIN = re.compile(r'^dbg savecheck list ([A-Za-z0-9_-]{1,24}): begin\s*$')
END = re.compile(r'^dbg savecheck list ([A-Za-z0-9_-]{1,24}): end, (\d+) entries\s*$')
VERDICT = re.compile(r'^dbg savecheck: (all 14 parts equal .*|\d+ of 14 parts differ .*)$')
# Each part's entry forms (the key up to its first ':') and their fields, as check_list prints them. A locals entry of
# an object's script starts with its reference ('reference' here: REFERENCE:SCRIPT:SLOT).
FORMS = {
    'place': {'player': ('map', 'x', 'y', 'z', 'yaw')},
    'bars': {'health': ('cur', 'max'), 'magicka': ('cur', 'max'), 'fatigue': ('cur', 'max')},
    'character': {'body': ('race', 'female', 'head', 'hair', 'class', 'birth'), 'level': ('v', 'progress'),
                  'attribute': ('v', 'mod', 'damage', 'raises'), 'skill': ('v', 'progress'), 'special': ('v',),
                  'books': ('fnv',)},
    'inventory': {'item': ('count', 'flags', 'cond', 'charge'), 'inst': ('item', 'count', 'flags', 'cond', 'charge'),
                  'slot': ('item', 'serial'), 'selected': ('item', 'serial')},
    'journal': {'stage': ('v',), 'entry': ('quest', 'stage', 'days', 'ms'), 'dated': ('days', 'ms'), 'index': ('v',)},
    'globals': {'state': ('v',), 'global': ('v', 'f'), 'topic': ('known',), 'fact': ('v',), 'disposition': ('v',),
                'rank': ('v',)},
    'objects': {'ref': ('fields', 'at', 'lock', 'last', 'where', 'x', 'y', 'z', 'yaw', 'cond', 'count', 'item'),
                'stolen': ('count',), 'content': ('count',), 'pose': ('pitch', 'roll', 'scale'),
                'cstate': ('count', 'flags', 'cond', 'charge'),
                'harvest': ('slots', 'fnv')},
    'actors': {'row': ('dead', 'moved', 'fight', 'follow', 'pick', 'cleared', 'room', 'x', 'y', 'z', 'health', 'died'),
               'saved': ('fields', 'x', 'y', 'z', 'yaw', 'health', 'hello', 'manual', 'done'),
               'here': ('x', 'y', 'z', 'yaw', 'health', 'dead', 'fight', 'follow'),
               'record': ('flags', 'level', 'health', 'magicka', 'fatigue', 'ai', 'disposition', 'fight', 'stats'),
               'recitem': ('change',), 'recspell': ('change',)},
    'levelled': {'point': ('record',), 'unread': ('why',)},
    'packages': {'package': ('other',), 'unread': ('why',)},
    'spells': {'spell': ('have',), 'changes': ('bytes', 'fnv'), 'unread': ('why',)},
    'effects': {'fx': ('mag', 'left', 'kind')},
    'standing': {'bounty': ('v',), 'reputation': ('v',), 'faction': ('rank', 'expelled', 'reputation'),
                 'crime': ('last',)},
    'clock': {'now': ('minutes',)},
    'locals': {'running': ('v',), 'global': ('b', 'var'), 'reference': ('b', 'var')},
}
ATTRIBUTES = ('Strength', 'Intelligence', 'Willpower', 'Agility', 'Speed', 'Endurance', 'Personality', 'Luck')
SKILLS = ('Block', 'Armorer', 'Medium armor', 'Heavy armor', 'Blunt weapon', 'Long blade', 'Axe', 'Spear', 'Athletics',
          'Enchant', 'Destruction', 'Alteration', 'Illusion', 'Conjuration', 'Mysticism', 'Restoration', 'Alchemy',
          'Unarmored', 'Security', 'Sneak', 'Acrobatics', 'Light armor', 'Short blade', 'Marksman', 'Mercantile',
          'Speechcraft', 'Hand to hand')   # engine/aga/src/aw_character.c skills[], the record's order
RULE_KINDS = ('any', 'within', 'float_within')
# The entry forms that are many of one kind (the actors of a place, the active effects): an allowance may name them by a
# pattern. Every other entry is named by its own key (a quest, a global, an item, a faction), and a locals pattern by its
# script (*:SCRIPT:*, REFERENCE:SCRIPT:* or global:SCRIPT:*). A pattern never takes "any".
PATTERN_FORMS = {('actors', 'here'), ('actors', 'saved'), ('actors', 'row'), ('actors', 'record'), ('effects', 'fx')}


class EquivError(Exception):
    pass


# ---------------------------------------------------------------------------------------------------------------------
# THE LOGS

def log_text(path):
    """The console log at PATH, or a run folder's: RUN/logs/console.log (tools/engine_smoke.py copies it there at the
    run's end), else RUN/awctl/console.log (the game's own, of a run stopped before that copy)."""
    p = Path(path)
    if p.is_dir():
        p = next((c for c in (p / 'logs' / 'console.log', p / 'awctl' / 'console.log') if c.is_file()),
                 p / 'logs' / 'console.log')
    try:
        return p.read_text(encoding='latin-1')
    except OSError as err:
        raise EquivError('%s: no console log there (%s)' % (path, err.strerror or err))


def parse_fields(text):
    """'a=1 b=x' -> {'a': '1', 'b': 'x'} (an id's blanks are '_' in the line: one word a value)."""
    out = {}
    for word in text.split():
        name, eq, value = word.partition('=')
        if eq and name:
            out[name] = value
    return out


def snapshots(text):
    """{label: snapshot} of every complete list in the console log TEXT, a snapshot being {'entries': {(part, key):
    {field: value}}, 'count': N}; a list whose lines fall short of its end line's count, or without an end line, is
    {'cut': why}. A label listed twice: the last."""
    out, label, entries, lines = {}, None, None, 0
    for raw in text.splitlines():
        line = raw.rstrip('\r\n')
        m = BEGIN.match(line)
        if m:
            if label is not None:
                out[label] = {'cut': 'a new list began before its end line'}
            label, entries, lines = m.group(1), {}, 0
            continue
        if label is None:
            continue
        m = END.match(line)
        if m and m.group(1) == label:
            if lines != int(m.group(2)):
                out[label] = {'cut': '%d entry lines read, its end line counts %s' % (lines, m.group(2))}
            else:
                out[label] = {'entries': entries, 'count': lines}
            label = None
            continue
        if line.startswith('sc|'):
            parts = line.split('|', 3)
            if len(parts) == 4:
                lines += 1
                entries[(parts[1], parts[2])] = parse_fields(parts[3])
    if label is not None:
        out[label] = {'cut': 'no end line: the log ends inside the list'}
    return out


def verdicts(text):
    """dbg savecheck's verdict lines in the log TEXT."""
    return [m.group(0) for m in (VERDICT.match(x.rstrip('\r\n')) for x in text.splitlines()) if m]


# ---------------------------------------------------------------------------------------------------------------------
# THE ENTRIES

def form_of(part, key):
    """The entry form of KEY in PART (FORMS)."""
    head = key.split(':', 1)[0]
    if part == 'locals' and head not in ('running', 'global'):
        return 'reference'
    return head


def entry_name(part, key):
    """KEY with what it names, where the key is a number (an attribute's or skill's index)."""
    m = re.match(r'^(attribute|skill):(\d+)$', key)
    if part == 'character' and m:
        names = ATTRIBUTES if m.group(1) == 'attribute' else SKILLS
        i = int(m.group(2))
        if i < len(names):
            return '%s (%s)' % (key, names[i])
    if part == 'locals' and form_of(part, key) != 'running':
        bits = key.split(':')
        if len(bits) == 3:
            return '%s (script %s, local variable %s in its declared order)' % (key, bits[1], bits[2])
    return key


def numbers(value):
    """The numbers of a field's value ('210/300', '50,30,0,0', '12'); None when it holds anything else."""
    try:
        return [float(x) for x in re.split(r'[/,]', value)]
    except ValueError:
        return None


def float_bits(value):
    """A local's bits (eight hex digits) as the float they hold; None when they are not eight hex digits."""
    if not re.fullmatch(r'[0-9a-fA-F]{8}', value or ''):
        return None
    return struct.unpack('>f', bytes.fromhex(value))[0]


# ---------------------------------------------------------------------------------------------------------------------
# THE ALLOWANCES

def load_allowances(path=None):
    """(the allowances of the file at PATH, default ROOT's tests/macros/save-equivalence.json, refusals)."""
    p = Path(path) if path else ROOT / ALLOWANCES
    try:
        data = json.loads(p.read_text(encoding='utf-8'))
    except (OSError, ValueError) as err:
        return [], ['%s does not read: %s' % (p, err)]
    errs = allowance_problems(data)
    return (data.get('allow') or [] if isinstance(data, dict) else []), errs


def allowance_problems(data):
    """The refusals of the allowances file's JSON DATA. Each allowance names one part, a key pattern that starts with
    one of the part's entry forms (a locals pattern names its script), the fields it allows by name (never every field
    of the form with a wildcard key or with any: that is the whole entry), the stages it holds in and its reason."""
    if not isinstance(data, dict):
        return ['the file holds no object']
    errs = []
    if data.get('schema') != SCHEMA:
        errs.append('schema is "%s"' % SCHEMA)
    extra = sorted(set(data) - {'schema', 'about', 'allow'})
    if extra:
        errs.append('keys %s are not the file\'s (schema, about, allow)' % ', '.join(extra))
    if not isinstance(data.get('about'), str) or len(data.get('about') or '') < 40:
        errs.append('about: what the file is, in a sentence or more')
    allow = data.get('allow')
    if not isinstance(allow, list):
        return errs + ['allow is a list']
    seen = set()
    for i, a in enumerate(allow):
        where = 'allow[%d]' % i
        if not isinstance(a, dict):
            errs.append('%s is no object' % where)
            continue
        where = 'allow %s' % a.get('id', '[%d]' % i)
        extra = sorted(set(a) - {'id', 'part', 'key', 'fields', 'presence', 'stages', 'reason'})
        if extra:
            errs.append('%s: keys %s are not an allowance\'s' % (where, ', '.join(extra)))
        aid = a.get('id')
        if not isinstance(aid, str) or not re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', aid):
            errs.append('%s: id is a-z, 0-9 and single dashes' % where)
        elif aid in seen:
            errs.append('%s: the id twice' % where)
        seen.add(aid)
        part, key = a.get('part'), a.get('key')
        if part not in PARTS:
            errs.append('%s: part is one of %s (never all of them)' % (where, ', '.join(PARTS)))
            continue
        if not isinstance(key, str) or not key or key.strip('*?') == '':
            errs.append('%s: key is the entries\' key or a pattern that starts with their form (never * alone)'
                        % where)
            continue
        form = key_form(part, key)
        if form is None:
            errs.append('%s: key %s starts with none of the %s part\'s entry forms (%s)%s' % (
                where, key, part, ', '.join(FORMS[part]),
                '; a locals pattern of an object\'s script names the script: *:SCRIPT:*' if part == 'locals' else ''))
            continue
        wild = any(c in key for c in '*?[')
        if wild and part != 'locals' and (part, form) not in PATTERN_FORMS:
            errs.append('%s: key %s is a pattern: a %s %s entry is named by its own key (patterns: %s; locals by its '
                        'script)' % (where, key, part, form, ', '.join('%s %s' % x for x in sorted(PATTERN_FORMS))))
        fields = a.get('fields')
        if not isinstance(fields, dict) or not fields:
            errs.append('%s: fields names each field it allows, with its rule' % where)
            fields = {}
        anys = False
        for name, rule in fields.items():
            if name not in FORMS[part][form]:
                errs.append('%s: %s is no field of %s %s (%s)' % (where, name, part, form, ', '.join(FORMS[part][form])))
            if not isinstance(rule, dict) or len(rule) != 1 or next(iter(rule)) not in RULE_KINDS:
                errs.append('%s: field %s takes one rule: {"any": true}, {"within": N} or {"float_within": X}'
                            % (where, name))
                continue
            kind, value = next(iter(rule.items()))
            if kind == 'any':
                anys = True
                if value is not True:
                    errs.append('%s: field %s: any is true' % (where, name))
                if wild:
                    errs.append('%s: field %s: any with a pattern key: a pattern takes a tolerance (within), any '
                                'only an entry named by its key' % (where, name))
            elif not isinstance(value, (int, float)) or isinstance(value, bool) or value <= 0:
                errs.append('%s: field %s: %s is a number above 0' % (where, name, kind))
            if kind == 'float_within' and part != 'locals':
                errs.append('%s: field %s: float_within reads a local\'s bits (the locals part)' % (where, name))
        if fields and set(fields) >= set(FORMS[part][form]) and (wild or anys):
            errs.append('%s: it allows every field of %s %s%s: that is the whole entry, never allowed' % (
                where, part, form, ' with a pattern' if wild else ' with any'))
        presence = a.get('presence')
        if presence is not None:
            if not isinstance(presence, dict) or set(presence) != {'field', 'at_most'} \
                    or presence.get('field') not in FORMS[part][form] \
                    or not isinstance(presence.get('at_most'), (int, float)) or isinstance(presence.get('at_most'), bool):
                errs.append('%s: presence is {"field": F, "at_most": N}: an entry on one side only is allowed when '
                            'its F there is at most N' % where)
        stages = a.get('stages')
        if not isinstance(stages, list) or not stages or any(s not in STAGES for s in stages) \
                or len(set(stages)) != len(stages):
            errs.append('%s: stages lists where it holds, of %s' % (where, ', '.join(STAGES)))
        reason = a.get('reason')
        if not isinstance(reason, str) or len(reason.split()) < 8:
            errs.append('%s: reason says why the game makes that difference by itself, in a sentence' % where)
    return errs


def key_form(part, key):
    """The entry form an allowance's KEY pattern names in PART, or None (a pattern must start with a form; an object
    script's locals pattern names its script, *:SCRIPT:* or REFERENCE:SCRIPT:*)."""
    head = key.split(':', 1)[0]
    if part == 'locals' and head != 'running':
        bits = key.split(':')
        if len(bits) != 3 or not bits[1] or any(c in bits[1] for c in '*?['):
            return None
        if head == 'global':
            return 'global'
        if not (re.fullmatch(r'\d+', bits[0]) or bits[0] == '*'):
            return None
        return 'reference'
    if any(c in head for c in '*?['):
        return None
    if head in FORMS[part]:
        return head
    return None


def allowance_for(allow, stage, part, key, field):
    """The allowances that hold for FIELD of entry KEY of PART at STAGE (case-blind key patterns)."""
    out = []
    for a in allow:
        if a.get('part') != part or stage not in (a.get('stages') or ()):
            continue
        if not fnmatch.fnmatchcase(key.lower(), str(a.get('key', '')).lower()):
            continue
        if field is None or field in (a.get('fields') or {}):
            out.append(a)
    return out


def rule_holds(rule, a, b):
    kind, value = next(iter(rule.items()))
    if kind == 'any':
        return True
    if kind == 'float_within':
        x, y = float_bits(a), float_bits(b)
        return x is not None and y is not None and abs(x - y) <= value
    x, y = numbers(a or ''), numbers(b or '')
    return x is not None and y is not None and len(x) == len(y) and all(abs(p - q) <= value for p, q in zip(x, y))


# ---------------------------------------------------------------------------------------------------------------------
# THE COMPARISON

def compare_lists(first, second, stage, allow, skip=None):
    """The findings of the entries FIRST against SECOND ({(part, key): fields}) at STAGE: a list of dicts {stage, part,
    key, field, a, b, verdict (diff, allowed), allowance}. SKIP: {(part, key): set of fields, or None for the whole
    entry} not judged."""
    found = []
    skip = skip or {}
    for pk in sorted(set(first) | set(second), key=lambda x: (PARTS.index(x[0]) if x[0] in PARTS else 99, x[1])):
        part, key = pk
        gone = skip.get(pk, set())
        if gone is None:
            continue
        a, b = first.get(pk), second.get(pk)
        if a is None or b is None:   # on one side only
            have = a if a is not None else b
            presence = [al for al in allowance_for(allow, stage, part, key, None) if al.get('presence')]
            if gone and any(al['presence']['field'] in gone for al in presence):
                continue   # its time left already differed before the save: when it ends is the runs' own pace
            ok = None
            for al in presence:
                pr = al.get('presence')
                if pr and numbers(have.get(pr['field'], '') or '') and \
                        max(numbers(have.get(pr['field'], ''))) <= pr['at_most']:
                    ok = al
                    break
            found.append({'stage': stage, 'part': part, 'key': key, 'field': None,
                          'a': None if a is None else fields_text(a), 'b': None if b is None else fields_text(b),
                          'verdict': 'allowed' if ok else 'diff', 'allowance': ok and ok['id']})
            continue
        for field in sorted(set(a) | set(b)):
            if field in gone or a.get(field) == b.get(field):
                continue
            ok = None
            for al in allowance_for(allow, stage, part, key, field):
                if a.get(field) is not None and b.get(field) is not None and \
                        rule_holds(al['fields'][field], a.get(field), b.get(field)):
                    ok = al
                    break
            found.append({'stage': stage, 'part': part, 'key': key, 'field': field, 'a': a.get(field),
                          'b': b.get(field), 'verdict': 'allowed' if ok else 'diff', 'allowance': ok and ok['id']})
    return found


def fields_text(fields):
    return ' '.join('%s=%s' % kv for kv in sorted(fields.items()))


def drift(straight, reloaded):
    """{(part, key): fields that differ, or None for an entry on one side only} between the two runs' LABEL-before:
    what the runs' own pace made different before the save, never judged across the runs."""
    out = {}
    for pk in set(straight) | set(reloaded):
        a, b = straight.get(pk), reloaded.get(pk)
        if a is None or b is None:
            out[pk] = None
            continue
        diff = set(f for f in set(a) | set(b) if a.get(f) != b.get(f))
        if diff:
            out[pk] = diff
    return out


def compare(straight_text, reloaded_text, point, allow, final=False):
    """The comparison of the two runs' logs at POINT: (passed, report lines, findings). FINAL: the rung has an end
    (call mechanics/saves/equiv_final), so POINT-final must be in both runs."""
    if not LABEL.match(point or ''):
        raise EquivError('--point is the LABEL of call mechanics/saves/equiv_point LABEL (1 to 17 of a-z 0-9 - _)')
    runs = {'straight': snapshots(straight_text), 'reloaded': snapshots(reloaded_text)}
    lines, problems, lists = [], [], {}
    for run, snaps in runs.items():
        for name in LISTS:
            label = '%s-%s' % (point, name)
            s = snaps.get(label)
            if s is None:
                if name != 'final' or final:
                    problems.append('the %s run has no list %s: not reached (the run stopped before it, or the image '
                                    'has no dbg savecheck list)' % (run, label))
            elif 'cut' in s:
                problems.append('the %s run\'s list %s is cut: %s' % (run, label, s['cut']))
            else:
                lists[(run, name)] = s['entries']
    finals = [r for r in runs if (r, 'final') in lists]
    if len(finals) == 1:
        other = 'reloaded' if finals == ['straight'] else 'straight'
        if not any(p.startswith(('the %s run\'s list %s-final' % (other, point),
                                 'the %s run has no list %s-final' % (other, point))) for p in problems):
            problems.append('the %s run has no list %s-final and the %s run has: the %s run stopped before the end'
                            % (other, point, finals[0], other))
    for run, name in sorted(lists):
        lines.append('LIST %s %s-%s: %d entries' % (run, point, name, len(lists[(run, name)])))
    if not finals and not final:
        lines.append('NOTE no %s-final in either run: the end is not compared (--final when the rung calls '
                     'mechanics/saves/equiv_final)' % point)
    for v in verdicts(reloaded_text):
        lines.append('NOTE reloaded run, dbg savecheck after the load: %s' % v)
    # what changes by itself in the same moments, with no save: the straight run's own before and at (never judged;
    # the reading for an allowance's reason)
    if ('straight', 'before') in lists and ('straight', 'at') in lists:
        for x in compare_lists(lists[('straight', 'before')], lists[('straight', 'at')], 'at', []):
            what = ('%s: %s to %s' % (x['field'], x['a'], x['b']) if x['field'] else
                    'only %s (%s)' % ('before' if x['a'] is not None else 'at', x['a'] or x['b']))
            lines.append('CONTROL straight run, before to at with no save: %s %s %s' % (
                x['part'], entry_name(x['part'], x['key']), what))
    found = []
    if ('reloaded', 'before') in lists and ('reloaded', 'at') in lists:
        found += compare_lists(lists[('reloaded', 'before')], lists[('reloaded', 'at')], 'load', allow)
    skip = {}
    if ('straight', 'before') in lists and ('reloaded', 'before') in lists:
        skip = drift(lists[('straight', 'before')], lists[('reloaded', 'before')])
    for stage in ('at', 'later', 'final'):
        if ('straight', stage) in lists and ('reloaded', stage) in lists:
            found += compare_lists(lists[('straight', stage)], lists[('reloaded', stage)], stage, allow, skip)
    judged_out = 0
    for (part, key), fs in sorted(skip.items(), key=lambda x: (PARTS.index(x[0][0]) if x[0][0] in PARTS else 99,
                                                               x[0][1])):
        a = lists.get(('straight', 'before'), {}).get((part, key))
        b = lists.get(('reloaded', 'before'), {}).get((part, key))
        if fs is None:
            judged_out += 1
            lines.append('NOT JUDGED %s %s: in the %s run only before the save' % (
                part, entry_name(part, key), 'straight' if a is not None else 'reloaded'))
            continue
        for f in sorted(fs):
            judged_out += 1
            lines.append('NOT JUDGED %s %s %s: the runs differed before the save (straight %s, reloaded %s)' % (
                part, entry_name(part, key), f, a.get(f), b.get(f)))
    for x in found:
        lines.append(finding_line(x))
    diffs = [x for x in found if x['verdict'] == 'diff']
    allowed = [x for x in found if x['verdict'] == 'allowed']
    for p in problems:
        lines.append('MISSING %s' % p)
    passed = not diffs and not problems
    by_stage = ', '.join('%s %d' % (s, sum(1 for x in diffs if x['stage'] == s)) for s in STAGES
                         if any(x['stage'] == s for x in diffs))
    lines.append('SAVE EQUIVALENCE RESULT %s point %s: %d difference%s%s; %d allowed; %d not judged (the runs '
                 'differed before the save)%s' % (
                     'PASS' if passed else 'FAIL', point, len(diffs), '' if len(diffs) == 1 else 's',
                     ' (%s)' % by_stage if by_stage else '', len(allowed), judged_out,
                     '; %d list%s missing or cut' % (len(problems), '' if len(problems) == 1 else 's')
                     if problems else ''))
    return passed, lines, found


def finding_line(x):
    """One finding as a line: the stage, the part, the entry and the field, both sides."""
    where = {'load': ('before the save', 'after the load'), 'at': ('straight', 'reloaded'),
             'later': ('straight', 'reloaded'), 'final': ('straight', 'reloaded')}[x['stage']]
    head = '%s %-5s %s %s' % ('DIFF   ' if x['verdict'] == 'diff' else 'ALLOWED', x['stage'], x['part'],
                              entry_name(x['part'], x['key']))
    if x['field'] is None:
        side = where[0] if x['a'] is not None else where[1]
        text = '%s: only %s (%s)' % (head, side, x['a'] if x['a'] is not None else x['b'])
    else:
        text = '%s %s: %s %s, %s %s' % (head, x['field'], x['a'], where[0], x['b'], where[1])
    if x['verdict'] == 'allowed':
        text += ' [allowed: %s]' % x['allowance']
    return text


# ---------------------------------------------------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('command', choices=('compare', 'snapshots', 'check'))
    ap.add_argument('paths', nargs='*')
    ap.add_argument('--point', help='compare: the LABEL of the rung\'s call mechanics/saves/equiv_point LABEL')
    ap.add_argument('--allow', help='the allowances file (default %s)' % ALLOWANCES)
    ap.add_argument('--final', action='store_true',
                    help='compare: the rung has an end (call mechanics/saves/equiv_final LABEL): LABEL-final must be '
                         'in both runs')
    ap.add_argument('--json', type=Path, help='compare: the findings as JSON into this file too')
    a = ap.parse_args(argv)
    try:
        if a.command == 'check':
            _, errs = load_allowances(a.paths[0] if a.paths else a.allow)
            for e in errs:
                print('REFUSED %s' % e)
            print('save equivalence allowances: %s' % ('%d refusals' % len(errs) if errs else 'ok'))
            return 1 if errs else 0
        if a.command == 'snapshots':
            if len(a.paths) != 1:
                raise EquivError('snapshots LOG')
            text = log_text(a.paths[0])
            for label, s in snapshots(text).items():
                print('%s: %s' % (label, 'cut: %s' % s['cut'] if 'cut' in s else '%d entries' % s['count']))
            for v in verdicts(text):
                print('verdict: %s' % v)
            return 0
        if len(a.paths) != 2 or not a.point:
            raise EquivError('compare STRAIGHT RELOADED --point LABEL')
        allow, errs = load_allowances(a.allow)
        if errs:
            raise EquivError('the allowances do not pass their check (save_equivalence.py check): %s' % errs[0])
        passed, lines, found = compare(log_text(a.paths[0]), log_text(a.paths[1]), a.point, allow, a.final)
        print('save equivalence: point %s; straight %s; reloaded %s' % (a.point, a.paths[0], a.paths[1]))
        print('\n'.join(lines))
        if a.json:
            a.json.write_text(json.dumps({'point': a.point, 'passed': passed, 'findings': found}, indent=1) + '\n',
                              encoding='utf-8', newline='\n')
        return 0 if passed else 1
    except EquivError as err:
        print('save equivalence: %s' % err)
        if a.command == 'compare':
            print('SAVE EQUIVALENCE RESULT FAIL point %s: %s' % (a.point or '?', err))
            return 1
        return 2


if __name__ == '__main__':
    sys.exit(main())
