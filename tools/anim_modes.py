#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Every animation mode a character has in the original, and the shipped tables against it (ANIM-ALL-CHARACTERS-57).

The mode list is config/anim-modes.json: every group of the original's humanoid file (base_anim.nif) with each
attack, cast, draw and put-away inside it apart (165 modes), the states the original plays a creature in (61 modes),
which of them the first-person file has and the first-person hands' pose for each, and for every mode the state that
plays it. It is the engine's own list (engine/aga/src/aw_animpick_rules.inc AW_PickModes, the one `dbg animkit modes`
checks in play), written out by tests/aga_animmodes_test.c; tests/test_anim_modes.py keeps the two equal. The groups of
the original's files are read from the game data (names only).

  anim_modes.py write --engine FILE [--data DIR]   write the list from the engine's lines (and the original's files)
  anim_modes.py original --data DIR                check the list's source groups against the game data (exit 1: differ)
  anim_modes.py report RUN [--data DIR] [--markdown OUT] [--json OUT] [--check]
                                                   the tables of a build's run folder against the list, per kind of
                                                   character: in the original, in our table, played by the game; the
                                                   gap list (--check: exit 1 when a mode the original has is missing
                                                   from its table)

The build-side companion of tools/anim_coverage.py (every table group hooked up, ANIMKIT-COVERAGE-35): that tool asks
whether each group of our tables is reached; this one asks whether each mode of the original is in our tables.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import anim_coverage  # noqa: E402

MODES = ROOT / 'config' / 'anim-modes.json'
FORMAT = 'AmiWind animation modes 1'
# The original's humanoid animation files (the groups each one has are the list's "groups"); the werewolf's and a
# creature's are per model (the creature report reads them from the game data).
SOURCES = {
    '3p': 'meshes/base_anim.nif',
    '3p_beast': 'meshes/base_animkna.nif',
    '3p_female': 'meshes/base_anim_female.nif',
    '1p': 'meshes/base_anim.1st.nif',
    '1p_beast': 'meshes/base_animkna.1st.nif',
    '1p_female': 'meshes/base_anim_female.1st.nif',
    'own': 'meshes/anim_dancinggirl.nif',
    # the werewolf's (Bloodmoon; OpenMW files/settings-default.cfg [Models] wolfskin, wolfskin1st)
    'werewolf_3p': 'meshes/wolf/skin.nif',
    'werewolf_1p': 'meshes/wolf/skin.1st.nif',
}
# What in the original chooses each family's group (OpenMW 0.53 apps/openmw, read, not copied)
FAMILIES = {
    'idle': 'mwmechanics/character.cpp refreshIdleAnims (the stance\'s idle, the storm), aiwander.cpp getRandomIdle (idle2..9)',
    'move': 'character.cpp refreshMovementAnims (walk and run each way, by the stance\'s short group)',
    'sneak': 'character.cpp refreshMovementAnims and refreshIdleAnims while sneaking',
    'turn': 'character.cpp refreshMovementAnims (turning on the spot; the spell stance\'s own turns)',
    'swim': 'character.cpp refreshMovementAnims and refreshIdleAnims in water',
    'jump': 'character.cpp refreshJumpAnims',
    'draw': 'character.cpp updateWeaponState (equip start .. stop, unequip start .. stop of the weapon\'s group)',
    'attack': 'character.cpp updateWeaponState (chop, slash, thrust; shoot), chooseRandomAttackAnimation (a creature\'s attackN)',
    'cast': 'character.cpp updateWeaponState (spellcast: self, touch, target by the first effect\'s range)',
    'hit': 'character.cpp refreshHitRecoilAnims (a random hitN; swimhitN in water)',
    'knock': 'character.cpp refreshHitRecoilAnims (knockdown, knockout, in water too)',
    'death': 'character.cpp playRandomDeath (a random deathN, after a knockdown or knockout, in water)',
    'block': 'character.cpp refreshHitRecoilAnims (shield: block start .. stop)',
    'use': 'character.cpp updateWeaponState (a lockpick or probe used: pickprobe)',
    'inventory': 'mwrender/characterpreview.cpp (the inventory picture)',
    'carry': 'mwrender/animation.cpp (the held light\'s torch group on the left arm)',
}
# Each kind of character: its table in a build's progs/, the mode list it is checked with, the original's file
KINDS = {
    'npc': {'table': 'progs/humanoid.awsk', 'modes': 'humanoid', 'original': '3p',
            'what': 'an NPC (and a two-legged creature on the humanoid skeleton)'},
    'npc_beast': {'table': 'progs/humanoid_kna.awsk', 'modes': 'humanoid', 'original': '3p_beast',
                  'what': 'an Argonian or Khajiit NPC'},
    'npc_female': {'table': 'progs/humanoid.awsk', 'view': 'f:', 'modes': 'humanoid', 'original': '3p_female',
                   'what': 'a woman\'s own groups over the common ones'},
    'npc_own': {'table': 'progs/humanoid.awsk', 'view': 'd:', 'modes': 'humanoid', 'original': 'own',
                'what': 'an NPC with an animation file of its own (the dancers)'},
    'player_3p': {'table': 'progs/humanoid.awsk', 'modes': 'humanoid', 'original': '3p', 'player': True,
                  'what': 'the player in third person'},
    'player_1p': {'table': 'progs/humanoid_1st.awsk', 'modes': 'humanoid', 'original': '1p', 'hands': True,
                  'what': 'the player in first person (the hands\' stance poses)'},
    'werewolf_3p': {'table': 'progs/werewolf.awsk', 'modes': 'humanoid', 'original': 'werewolf_3p',
                    'what': 'a werewolf (the player\'s or an NPC\'s), third person'},
    'werewolf_1p': {'table': 'progs/werewolf_1st.awsk', 'modes': 'humanoid', 'original': 'werewolf_1p', 'hands': True,
                    'what': 'the werewolf in first person'},
}
CREATURE_PREFIX = 'progs/k_'
FIELDS = ('kind', 'family', 'group', 'variant', 'first_person', 'named', 'hands_stance', 'hands_part')
PARTS = ('idle', 'draw', 'lower', 'swing')


def load(path=MODES):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def parse_engine(text):
    """The modes from the lines tests/aga_animmodes_test.c writes (tab-separated, FIELDS)."""
    out = []
    for line in text.splitlines():
        if not line.strip():
            continue
        kind, family, group, variant, fp, named, stance, part = line.split('\t')
        row = {'kind': kind, 'family': family, 'group': group, 'variant': variant, 'first_person': fp == '1',
               'named': named == '1'}
        if stance:
            row['hands'] = '%s %s' % (stance, PARTS[int(part)])
        out.append(row)
    return out


def original_groups(data):
    """{source key: [groups]} of the original's humanoid files in DATA (names only; group order as in the file)."""
    from mwad.audit import BSA
    from mwad.paths import child_ci
    from npc_geometry import Assets, Skeleton
    import skeletal_actor
    out = {}
    for key, path in SOURCES.items():
        for bsa in ('Morrowind.bsa', 'Bloodmoon.bsa'):
            try:
                out[key] = skeletal_actor.all_groups(Skeleton(Assets(Path(data), BSA(child_ci(Path(data), bsa))), path).keys)
                break
            except (OSError, KeyError, ValueError):
                continue
    return out


def build(engine_modes, groups):
    """The list as written to config/anim-modes.json."""
    modes = []
    for m in engine_modes:
        row = dict(m)
        if m['kind'] == 'humanoid':
            row['from'] = [k for k in SOURCES if m['group'] in groups.get(k, ())]
        modes.append(row)
    return {'format': FORMAT,
            'note': 'Every animation mode a character has in the original, one row each: written by tools/anim_modes.py '
                    'write from the engine\'s list (aw_animpick_rules.inc AW_PickModes, the one dbg animkit modes checks '
                    'in play) and the groups of the original\'s files (names only). "from": the original files that '
                    'have the group; "hands": the first-person hands\' stance and pose for it. Do not edit by hand.',
            'sources': SOURCES, 'groups': groups, 'families': FAMILIES, 'kinds': KINDS, 'modes': modes}


def write(engine_text, data=None, path=MODES):
    old = load(path) if Path(path).exists() else {}
    groups = original_groups(data) if data else old.get('groups', {})
    doc = build(parse_engine(engine_text), groups)
    Path(path).write_text(json.dumps(doc, indent=1, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    return doc


def check_original(data, doc=None):
    """The differences between the list's source groups and DATA's files: {source: {'only_list', 'only_data'}}."""
    doc = doc or load()
    now = original_groups(data)
    out = {}
    for key in SOURCES:
        a, b = set(doc['groups'].get(key, ())), set(now.get(key, ()))
        if a != b:
            out[key] = {'only_list': sorted(a - b), 'only_data': sorted(b - a)}
    return out


# ------------------------------------------------------------------------------------------------ a build's tables
def find_tables(run):
    """{progs/NAME.awsk: path} of a build's run folder (the first of each name, scratch folders left out)."""
    out = {}
    for p in sorted(Path(run).glob('**/progs/*.awsk')):
        if 'scratch' in p.parts:
            continue
        out.setdefault('progs/' + p.name, p)
    return out


def table(tables, name, cache, own=False):
    """(groups, {group: [keys]}) of table NAME, an appended table with its base's groups (OWN: its own groups only, as
    the engine looks up a creature that is not two-legged, aw_animkit.c own_groups_only), or None."""
    if (name, own) in cache:
        return cache[(name, own)]
    p = tables.get(name)
    if p is None:
        cache[(name, own)] = None
        return None
    data = p.read_bytes()
    groups, keys = anim_coverage.table_groups(data)
    groups, keys = list(groups), dict(keys)
    base = anim_coverage.table_head(data)[1]
    if base and not own:
        b = table(tables, base, cache)
        if b:
            groups += [g for g in b[0] if g not in groups]
            for g, k in b[1].items():
                keys.setdefault(g, k)
    cache[(name, own)] = (groups, keys)
    return cache[(name, own)]


def holds(tab, group, variant, view=''):
    """'present', 'no key' (the group without the section's '<variant> start', in the group or its later places:
    spellcast_2, as the engine's key_frame looks) or 'missing'."""
    groups, keys = tab
    name = view + group
    if name not in groups:
        return 'missing'
    places = [name] + [g for g in groups if g.startswith(name + '_') and g[len(name) + 1:].isdigit()]
    if variant and not any(k == variant + ' start' for g in places for k in keys.get(g, ())):
        return 'no key'
    return 'present'


def driven(kind, group):
    """Why the game does not play GROUP for KIND yet ('' when it does): the coverage tool's callers still to come."""
    if KINDS.get(kind, {}).get('player'):
        return anim_coverage.player_not_yet(group)
    if kind.startswith('npc') or kind.startswith('werewolf_3p'):
        return anim_coverage.pending_for(group)
    return ''


def humanoid_kind(kind, doc, tab):
    """One row per mode the kind's original has: its state in the table and whether the game plays it."""
    spec = doc['kinds'][kind]
    rows = []
    source = spec.get('original')
    for m in doc['modes']:
        if m['kind'] != 'humanoid':
            continue
        if spec.get('hands') and not m['first_person']:
            continue
        if source and source not in m.get('from', ()):
            continue
        row = {'group': m['group'], 'variant': m['variant'], 'family': m['family']}
        if spec.get('hands'):
            pose = m.get('hands')
            row['hands'] = pose or ''
            row['table'] = 'present' if pose and pose.split()[0] in tab[0] else 'no first-person pose'
        else:
            row['table'] = holds(tab, m['group'], m['variant'], spec.get('view', ''))
            why = driven(kind, m['group']) if row['table'] == 'present' else ''
            if why:
                row['not_played'] = why
        rows.append(row)
    return rows


def creature_originals(data):
    """{mesh: {'ids', 'biped', 'groups' (of its original files) or 'error'}} of every creature model of the masters."""
    import creature_pose
    import creature_tables
    import skeletal_actor
    from mwad.audit import BSA
    from mwad.paths import child_ci
    from npc_geometry import Assets
    from prepare_scenery import nif_reader
    masters, sets = [], []
    for name in creature_tables.MASTERS:          # the three masters as the game loads them
        try:
            masters.append((name, child_ci(Path(data), name).read_bytes()))
        except OSError:
            continue
    for name in ('Morrowind.bsa', 'Tribunal.bsa', 'Bloodmoon.bsa'):
        try:
            sets.append(Assets(Path(data), BSA(child_ci(Path(data), name))))
        except (OSError, ValueError):
            continue

    def read(path):
        last = None
        for a in sets:
            try:
                return a.read(path)
            except Exception as exc:  # noqa: BLE001 (not in this archive: the next one)
                last = exc
        raise last or FileNotFoundError(path)
    meshes = creature_tables.meshes(creature_tables.records(masters))
    N = nif_reader()
    out = {}
    for mesh, info in sorted(meshes.items()):
        row = {'ids': info['ids'], 'biped': info['biped']}
        try:
            model, own = creature_pose.actor_files(read, mesh)
            files = ([creature_pose.XBASE_KF] if info['biped'] else []) + ([own] if own else [])
            groups, keys = [], {}
            for f in files:
                found = creature_pose.load_kf(N, read(f), f)['keys']
                for g in skeletal_actor.all_groups(found):
                    if g not in groups:
                        groups.append(g)
                for _, text in found:          # 'group: key' lines, several to a key at times
                    for line in text.lower().splitlines():
                        if ':' in line:
                            g, k = line.split(':', 1)
                            keys.setdefault(g.strip(), []).append(k.strip())
            row['files'] = files
            row['groups'] = groups
            row['keys'] = keys
        except Exception as exc:  # noqa: BLE001 (a model the tool cannot read: unmeasured, reported as such)
            row['error'] = str(exc)[:200]
        out[mesh] = row
    return out


def creature_rows(doc, tab, original, keys=None):
    """Per creature mode: in the original's files (its group, and a section's start key when KEYS are known), in the
    table."""
    rows = []
    for m in doc['modes']:
        if m['kind'] != 'creature':
            continue
        row = {'group': m['group'], 'variant': m['variant'], 'family': m['family'],
               'table': holds(tab, m['group'], m['variant']) if tab else 'no table'}
        if original is not None:
            row['original'] = (m['group'] in original if keys is None
                               else holds((original, keys), m['group'], m['variant']) == 'present')
        rows.append(row)
    return rows


def report(run, data=None):
    doc = load()
    tables = find_tables(run)
    cache = {}
    out = {'format': 'AmiWind animation mode coverage 1', 'run': str(run), 'kinds': {}, 'creatures': {}, 'gaps': []}
    for kind, spec in doc['kinds'].items():
        tab = table(tables, spec['table'], cache)
        if tab is None:
            out['kinds'][kind] = {'table': spec['table'], 'error': 'not in this run'}
            continue
        rows = humanoid_kind(kind, doc, tab)
        out['kinds'][kind] = {'table': spec['table'], 'what': spec['what'], 'groups_in_table': len(tab[0]),
                              'original': SOURCES.get(spec.get('original')) or 'not read by this tool', 'modes': rows}
        for r in rows:
            if r['table'] != 'present':
                out['gaps'].append({'kind': kind, 'group': r['group'], 'variant': r['variant'], 'family': r['family'],
                                    'gap': r['table']})
    ktables = {n for n in tables if n.startswith(CREATURE_PREFIX)}
    originals = creature_originals(data) if data else {}
    import creature_tables
    by_table = {creature_tables.table_path(mesh): mesh for mesh in originals}
    models = {p.name for p in Path(run).glob('**/progs/c_*.mdl') if 'scratch' not in p.parts}
    for name in sorted(ktables | set(by_table)):
        mesh = by_table.get(name)
        info = originals.get(mesh, {}) if mesh else {}
        # a creature that is not two-legged: its own groups only, as the engine looks them up
        tab = table(tables, name, cache, own=info.get('biped') is False)
        orig = info.get('groups')
        entry = {'table': name, 'mesh': mesh, 'ids': info.get('ids', []), 'biped': info.get('biped'),
                 'groups_in_table': len(tab[0]) if tab else 0}
        if tab is None:
            hexname = name[len(CREATURE_PREFIX):-len('.awsk')]
            baked = sorted(m for m in models if m.startswith('c_' + hexname))
            entry['no_table'] = ('no skeletal table: a baked model (%s), the kit\'s few groups' % ', '.join(baked)
                                 if baked else 'no table and no model in this run')
        if 'error' in info:
            entry['error'] = info['error']
        if orig is not None:
            names = set(tab[0]) if tab else set()
            entry['original_groups'] = len(orig)
            entry['missing_from_table'] = [g for g in orig if g not in names]
            entry['not_a_mode'] = sorted(set(orig) - {m['group'] for m in doc['modes']})
            if tab is None:
                out['gaps'].append({'kind': 'creature', 'table': name, 'mesh': mesh, 'group': '(all %d)' % len(orig),
                                    'gap': entry['no_table']})
            else:
                for g in entry['missing_from_table']:
                    out['gaps'].append({'kind': 'creature', 'table': name, 'mesh': mesh, 'group': g, 'gap': 'missing'})
        if not info.get('biped'):
            entry['modes'] = creature_rows(doc, tab, orig, info.get('keys'))
            entry['modes_in_table'] = sum(r['table'] == 'present' for r in entry['modes'])
            entry['modes_of_the_original'] = sum(bool(r.get('original')) for r in entry['modes'])
            if tab is not None:      # a section the original has and the table lacks (a missing group is above)
                for r in entry['modes']:
                    if r.get('original') and r['table'] == 'no key':
                        out['gaps'].append({'kind': 'creature', 'table': name, 'mesh': mesh, 'group': r['group'],
                                            'variant': r['variant'], 'gap': 'no key'})
        out['creatures'][name] = entry
    counts = {}
    for g in out['gaps']:
        counts[g['kind']] = counts.get(g['kind'], 0) + 1
    out['counts'] = counts
    return out


def markdown(rep):
    doc = load()
    lines = ['# Animation modes against the shipped tables', '',
             'Every mode a character has in the original (config/anim-modes.json: %d humanoid, %d creature modes) '
             'against the tables of `%s`. A mode is a group, or a section inside it (an attack, a cast, a draw); '
             '"present" means our table holds it, "not played" that the game does not ask for it yet '
             '(tools/anim_coverage.py, the callers still to come), "no key" that the group is there without the '
             'section. Generated by tools/anim_modes.py report.' % (
                 sum(m['kind'] == 'humanoid' for m in doc['modes']), sum(m['kind'] == 'creature' for m in doc['modes']),
                 Path(rep['run']).name), '',
             '## By kind of character', '',
             '| Kind | Table | Original | Modes of the original | Present | Not played yet | Missing / no pose |',
             '|---|---|---|---|---|---|---|']
    for kind, k in rep['kinds'].items():
        if 'error' in k:
            lines.append('| %s | `%s` | | | %s | | |' % (kind, k['table'], k['error']))
            continue
        rows = k['modes']
        present = [r for r in rows if r['table'] == 'present']
        lines.append('| %s (%s) | `%s` (%d groups) | %s | %d | %d | %d | %d |' % (
            kind, k['what'], k['table'], k['groups_in_table'], k['original'], len(rows), len(present),
            sum(1 for r in present if r.get('not_played')), len(rows) - len(present)))
    lines += ['', '## The gap list', '']
    for kind, k in rep['kinds'].items():
        if 'error' in k:
            continue
        missing = [r for r in k['modes'] if r['table'] != 'present']
        later = {}
        for r in k['modes']:
            if r.get('not_played'):
                later.setdefault(r['not_played'], []).append(r['group'] + (' ' + r['variant'] if r['variant'] else ''))
        if not missing and not later:
            continue
        lines += ['### %s' % kind, '']
        by_gap = {}
        for r in missing:
            by_gap.setdefault(r['table'], []).append(r['group'] + (' ' + r['variant'] if r['variant'] else ''))
        for gap, names in sorted(by_gap.items()):
            lines.append('- %s (%d): %s' % (gap, len(names), ', '.join(names)))
        for why, names in sorted(later.items()):
            lines.append('- in the table, not played yet (%d), %s: %s' % (len(names), why, ', '.join(sorted(set(names)))))
        lines.append('')
    lines += ['## Creatures', '',
              'Each creature model of the masters: its table, the groups of its original files (a two-legged creature '
              'takes the shared meshes/xbase_anim.kf first), the groups the table lacks and the sections its files have '
              'that the table lacks (no key), and the groups of its files no state of the original plays (not a '
              'mode).', '',
              '| Table | Model | Ids | Two-legged | Groups (original / table) | Missing from the table | Creature modes (original / table) | Not a mode |',
              '|---|---|---|---|---|---|---|---|']
    for name, c in rep['creatures'].items():
        ids = c['ids'][:3] + (['%d more' % (len(c['ids']) - 3)] if len(c['ids']) > 3 else [])
        orig = c.get('original_groups')
        lacks = c.get('missing_from_table', []) + ['%s %s (no key)' % (r['group'], r['variant'])
                                                   for r in c.get('modes', ()) if r.get('original') and r['table'] == 'no key']
        lines.append('| `%s` | %s | %s | %s | %s / %d | %s | %s | %s |' % (
            name, c.get('mesh') or '?', ', '.join(ids), 'yes' if c.get('biped') else 'no' if c.get('biped') is False else '?',
            orig if orig is not None else c.get('error', 'not read'), c['groups_in_table'],
            c.get('no_table') or ', '.join(lacks) or ('none' if orig is not None else '-'),
            '%d / %d' % (c.get('modes_of_the_original', 0), c.get('modes_in_table', 0)) if 'modes' in c else 'humanoid modes',
            ', '.join(c.get('not_a_mode', [])) or '-'))
    lines += ['', '## Counts', '']
    for kind, n in sorted(rep['counts'].items()):
        lines.append('- %s: %d gaps' % (kind, n))
    return '\n'.join(lines) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    w = sub.add_parser('write', help='write config/anim-modes.json from the engine\'s lines')
    w.add_argument('--engine', type=Path, required=True)
    w.add_argument('--data', type=Path)
    o = sub.add_parser('original', help='check the list\'s source groups against the game data')
    o.add_argument('--data', type=Path, required=True)
    r = sub.add_parser('report', help='a build\'s tables against the list')
    r.add_argument('run', type=Path)
    r.add_argument('--data', type=Path, help='the game data: the creature models\' original files')
    r.add_argument('--markdown', type=Path)
    r.add_argument('--json', type=Path)
    r.add_argument('--check', action='store_true')
    args = ap.parse_args(argv)
    if args.cmd == 'write':
        doc = write(args.engine.read_text(encoding='utf-8'), args.data)
        print('anim_modes: %d modes written to %s' % (len(doc['modes']), MODES.relative_to(ROOT)))
        return 0
    if args.cmd == 'original':
        diff = check_original(args.data)
        for key, d in diff.items():
            print('anim_modes: %s (%s) differs: only in the list %s; only in the data %s'
                  % (key, SOURCES[key], ' '.join(d['only_list']) or '-', ' '.join(d['only_data']) or '-'))
        print('anim_modes: the list\'s source groups %s the game data' % ('differ from' if diff else 'match'))
        return 1 if diff else 0
    rep = report(args.run, args.data)
    if args.json:
        args.json.write_text(json.dumps(rep, indent=1) + '\n', encoding='utf-8', newline='\n')
    if args.markdown:
        args.markdown.write_text(markdown(rep), encoding='utf-8', newline='\n')
    for kind, n in sorted(rep['counts'].items()):
        print('anim_modes: %s: %d gaps' % (kind, n))
    print('anim_modes: %d gaps in all' % len(rep['gaps']))
    # --check: a mode the original has missing from a table the run holds (its group, or its section's key)
    return 1 if args.check and any(g['gap'] in ('missing', 'no key') for g in rep['gaps']) else 0


if __name__ == '__main__':
    sys.exit(main())
