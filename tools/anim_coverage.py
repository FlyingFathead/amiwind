#!/usr/bin/env python3
"""Humanoid animation coverage (ANIM-GROUPS-NOT-HOOKED-54, docs/ANIMKIT.md "Every group hooked up").

For every group of the humanoid animation tables a build writes (progs/humanoid.awsk, progs/humanoid_kna.awsk, the
female and own-file views inside them): is it in the table, and what in the game plays it. The "what" is the engine's
own catalogue (engine/aga/src/aw_animpick_catalogue.inc aw_pick_catalogue), whose "pick:" rows the gate proves reachable
through the engine's group choice (tests/aga_animpick_test.c); this tool reads both and reports, per group:

  group, the tables that hold it, hooked yes/no, by what, and the callers still to come (an entry point the engine
  has whose game-side caller lands with another work item).

A group in a table but not in the catalogue is never played: a finding (exit 1 with --check). A catalogue row no
table holds is listed as absent (a table built from other data, or a stale row).

  python3 tools/anim_coverage.py TABLE.awsk [TABLE.awsk ...] [--json OUT] [--markdown OUT] [--check]
  python3 tools/anim_coverage.py --catalogue        # the engine catalogue alone

Read only; no game data is written anywhere (the tables come from the user's own build)."""
import argparse
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOGUE = ROOT / 'engine/aga/src/aw_animpick_catalogue.inc'
HEADER = struct.Struct('>4sHHIffHH')        # engine aw_skel.h: "AWSK", version, bones, frames, rate, scale, groups, keys
GROUP = struct.Struct('>24sII')
KEY = struct.Struct('>32sHHI')
# engine aw_skel.h: a version 3 table (CREATURE-APPENDED-TABLE-54) names its base table after the header and plays the
# base's groups after its own; a version 4 table carries its scale section there (AW_SKEL_SCALED_EXT + its bytes)
VERSION_APPENDED, VERSION_SCALED = 3, 4
TABLE_NAME = 32                             # AW_SKEL_TABLE_NAME
SCALED_EXT = 8                              # AW_SKEL_SCALED_EXT


def table_head(data):
    """(the bytes before the bone lists, the base table's path or None) of an AWSK table, as the engine's parse
    (aw_skel.c) reads it. ACTOR-AUDIT-APPENDED-TABLES-66: every table was read as version 1, so an appended creature
    table (the skeletons, goblins, dremora, liches and the rest on the humanoid skeleton) showed none of the groups the
    engine plays from its base, and its own were read from the wrong place."""
    version = HEADER.unpack_from(data, 0)[1]
    if version == VERSION_APPENDED:
        return HEADER.size + TABLE_NAME, data[HEADER.size:HEADER.size + TABLE_NAME].split(b'\0', 1)[0].decode('latin-1') or None
    if version == VERSION_SCALED:
        return HEADER.size + SCALED_EXT + struct.unpack_from('>I', data, HEADER.size + 4)[0], None
    return HEADER.size, None
# Entry points the engine has whose game-side caller comes with another item (the coverage says so, never "done").
# ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: the wander idles idle2 to idle9 are not here: a resident's Wander package plays
# them by its record's chances (engine/aga/src/aw_ambient.c choose and play_idle; OpenMW aiwander.cpp getRandomIdle
# and playIdle), a woman's and a dancer's own variants first, and since v0.0.76 a turned NPC the werewolf's own
# (aw_animkit.c AW_AnimPickWereIdle). AW_AnimPickIdleChances is the console's way to try chances on any actor.
# PLAYER-CASTING-59 (v0.0.66): the player plays idlespell and spellcast (raise, lower, the cast by range) on the parts
# body and on the first-person arms (aw_view.c, aw_hand_models.c). ACTOR-ANIM-GROUPS-NEVER-PLAYED-76 (v0.0.76): an NPC
# whose fight takes a spell or a magic item as its action readies the spell (spellcast equip, after its weapon's
# put-away), stands in idlespell, turns with spellturnleft and spellturnright, casts by the first effect's range
# (aw_combat.c start_cast and item_try: AW_AnimKitCast) and lowers it for the weapon (aw_animkit.c drive).
PENDING = {
    # PICKPROBE-HELD-MODEL-70 (v0.0.73): the player plays it (third person and the first-person arms)
    'pickprobe': 'the player only (OpenMW: no NPC uses a lockpick or probe); the player plays it (v0.0.73)',
    'inventoryhandtohand': 'the player only (the inventory picture, characterpreview.cpp); the preview does not pose yet',
    'inventoryweapononehand': 'the player only (the inventory picture); the preview does not pose yet',
    'inventoryweapontwohand': 'the player only (the inventory picture); the preview does not pose yet',
    'inventoryweapontwowide': 'the player only (the inventory picture); the preview does not pose yet',
}


# The player's body (PLAYER-CASTING-59, v0.0.66 audit; register PLAYER-ANIM-GROUPS-NOT-PLAYED-66): the groups of the
# original's player files (base_anim.nif, base_anim_female.nif, base_animkna.nif and the .1st files) the player does
# not play yet, by what is missing. The player body plays the drawn stance through AW_PickPlayerState (aw_view.c
# body_stance_frame: idle, walk, run and jump of the stance, equip, unequip, the attack, the spell stance and the cast),
# the bare-hand layout, the block, death and swimming of its own layout (aw_view.c), the torch layer (aw_items.c).
# Since v0.0.66 also through AW_PickPlayerBody: the sneak idle and gaits, turning on the spot (turnleft/right, the
# stance's own and spellturn*), the hit recovery hit1..hitN (swimhit in water), knockdown and knockout.
# Since v0.0.73 (PICKPROBE-HELD-MODEL-70) also pickprobe: a readied lockpick or probe drawn, used and put away.
PLAYER_NOT_YET = (
    (r'^inventory', 'the inventory picture (the preview does not pose yet)'),
    (r'^idle[2-9]$', 'the wander idles (an NPC package; the original player stands with idle)'),
)


def player_not_yet(name):
    """What the player body still lacks for an original player group, '' when it plays it."""
    for pattern, why in PLAYER_NOT_YET:
        if re.search(pattern, name):
            return why
    return ''


def player_report(original):
    """original: {file: [group names]} of the original's player animation files (read from the game data). Every group
    must be in the engine catalogue (missing = a finding); per file the groups the player body does not play yet."""
    hooks = dict(catalogue())
    out = {'files': {}, 'missing_from_catalogue': [], 'not_yet': {}}
    for path, groups in sorted(original.items()):
        names = sorted({g for g in groups if g and g not in ('sound', 'soundgen')})
        missing = [g for g in names if g not in hooks]
        later = {g: player_not_yet(g) for g in names if player_not_yet(g)}
        out['files'][path] = {'groups': len(names), 'missing': missing, 'not_yet': sorted(later)}
        out['missing_from_catalogue'] += [g for g in missing if g not in out['missing_from_catalogue']]
        out['not_yet'].update(later)
    return out


def pending_for(name):
    """The caller still to come for a group, '' when the game already reaches it."""
    if name in PENDING:
        return PENDING[name]
    # ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: the sneak gaits and idlesneak are an NPC's while a script's ForceSneak holds it
    # (aw_animkit.c drive reads AW_MwscriptForcedSneak), as in the original, where nothing else makes an NPC sneak
    # ACTOR-ANIM-GROUPS-NEVER-PLAYED-76 (v0.0.76, read in the OpenMW 0.53 tree): no actor of the original jumps by its
    # behaviour. At an obstacle the walk side-steps or opens a door (obstacle.cpp takeEvasiveAction, aipackage.cpp
    # evadeObstacles), the fight only ever clears the jump (aicombat.cpp), and an NPC jumps only while a script's
    # ForceJump or ForceMoveJump holds it (character.cpp, controlextensions.cpp), which no script of the three masters
    # uses (their SCPT texts read in v0.0.76). The script host holds the two for the player only.
    if name.startswith('jump'):
        return ('an NPC jumps only under a script\'s ForceJump or ForceMoveJump, which no script of the masters uses '
                '(the original\'s walk side-steps at an obstacle, its fight never jumps); the host keeps both for the '
                'player only; the player body plays jump, jumphh')
    return ''


def catalogue(path=CATALOGUE):
    """[(group, hook)] from the engine source, in its order."""
    text = path.read_text(encoding='utf-8')
    body = text[text.index('aw_pick_catalogue[]={'):]
    body = body[:body.index('};')]
    rows = []
    for m in re.finditer(r'PICK\("([^"]+)","([^"]+)"\)|MOVE\("([^"]+)"\)|TURN\("([^"]+)"\)|\{"([^"]+)","([^"]+)"\}', body):
        if m.group(1):
            rows.append((m.group(1), 'pick: ' + m.group(2)))
        elif m.group(3):
            rows.append((m.group(3), 'pick: moving (refreshMovementAnims)'))
        elif m.group(4):
            rows.append((m.group(4), 'pick: turning on the spot (refreshMovementAnims)'))
        else:
            rows.append((m.group(5), m.group(6)))
    return rows


def table_groups(data):
    """The group names of an AWSK table (engine aw_skel.h), in order, and {group: [text keys]}: the table's OWN groups
    (an appended table's base is table_head's second value; its groups follow these in the engine)."""
    magic, _version, bones, _frames, _rate, _scale, groups, keys = HEADER.unpack_from(data, 0)
    if magic != b'AWSK':
        raise ValueError('not an AWSK table')
    off = table_head(data)[0] + ((bones * 2 + 3) & ~3) + ((bones + 3) & ~3)
    names = []
    for _ in range(groups):
        name, _first, _last = GROUP.unpack_from(data, off)
        off += GROUP.size
        names.append(name.rstrip(b'\0').decode('latin-1'))
    texts = {}
    for _ in range(keys):
        text, group, _zero, _frame = KEY.unpack_from(data, off)
        off += KEY.size
        if group != 0xFFFF and group < len(names):
            texts.setdefault(names[group], []).append(text.rstrip(b'\0').decode('latin-1'))
    return names, texts


def report(tables):
    """tables: {label: AWSK bytes}. Returns the report dict."""
    rows = catalogue()
    hooks = dict(rows)
    holders = {}
    for label, data in tables.items():
        for name in table_groups(data)[0]:
            holders.setdefault(name, []).append(label)
    groups = []
    for name in list(dict.fromkeys([*holders, *hooks])):
        hook = hooks.get(name)
        groups.append({'group': name, 'tables': holders.get(name, []), 'hooked': bool(hook),
                       'by': hook or '', 'pending_caller': pending_for(name)})
    never = [g['group'] for g in groups if g['tables'] and not g['hooked']]
    absent = [g['group'] for g in groups if not g['tables']]
    return {'groups': groups, 'tables': sorted(tables), 'never_played': never, 'absent_from_tables': absent,
            'pending_callers': sorted(g['group'] for g in groups if g['pending_caller'] and g['tables']),
            'counts': {'groups': len(groups), 'in_tables': sum(1 for g in groups if g['tables']),
                       'hooked': sum(1 for g in groups if g['hooked'] and g['tables']), 'never_played': len(never)}}


def markdown(rep):
    lines = ['| Group | In table | Hooked by | Caller still to come |', '| --- | --- | --- | --- |']
    for g in rep['groups']:
        lines.append('| %s | %s | %s | %s |' % (g['group'], ', '.join(g['tables']) or 'no',
                                                g['by'] or '**NEVER PLAYED**', g['pending_caller'] or ''))
    c = rep['counts']
    lines.append('')
    lines.append('%d groups, %d in the tables, %d hooked, %d never played.' % (c['groups'], c['in_tables'], c['hooked'],
                                                                             c['never_played']))
    return '\n'.join(lines) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('tables', nargs='*', type=Path, help='AWSK tables (progs/humanoid.awsk ...) of a build')
    ap.add_argument('--json', type=Path)
    ap.add_argument('--markdown', type=Path)
    ap.add_argument('--catalogue', action='store_true', help='print the engine catalogue and stop')
    ap.add_argument('--player', type=Path, help='JSON {player animation file: [groups]} read from the game data: '
                    'the player audit (every group catalogued; what the player body does not play yet)')
    ap.add_argument('--check', action='store_true', help='exit 1 when a table holds a group nothing plays')
    args = ap.parse_args(argv)
    if args.catalogue:
        for name, hook in catalogue():
            print('%-24s %s' % (name, hook))
        return 0
    if args.player:
        rep = player_report({k: list(v) for k, v in json.loads(args.player.read_text(encoding='utf-8-sig')).items()
                             if isinstance(v, (dict, list))})
        for path, row in rep['files'].items():
            print('anim_coverage player: %s: %d groups, %d not catalogued%s, %d not played by the player yet'
                  % (path, row['groups'], len(row['missing']), (': ' + ' '.join(row['missing'])) if row['missing'] else '',
                     len(row['not_yet'])))
        for why in sorted(set(rep['not_yet'].values())):
            print('  not yet (%s): %s' % (why, ' '.join(g for g, w in sorted(rep['not_yet'].items()) if w == why)))
        if args.json:
            args.json.write_text(json.dumps(rep, indent=1) + '\n', encoding='utf-8', newline='\n')
        return 1 if args.check and rep['missing_from_catalogue'] else 0
    if not args.tables:
        ap.error('give at least one table (or --catalogue)')
    print('anim_coverage: reading %d table(s)' % len(args.tables), flush=True)
    rep = report({str(p): p.read_bytes() for p in args.tables})
    if args.json:
        args.json.write_text(json.dumps(rep, indent=1) + '\n', encoding='utf-8', newline='\n')
    if args.markdown:
        args.markdown.write_text(markdown(rep), encoding='utf-8', newline='\n')
    c = rep['counts']
    print('anim_coverage: %d groups in the tables, %d hooked, %d never played%s; %d with a caller still to come'
          % (c['in_tables'], c['hooked'], c['never_played'],
             (': ' + ' '.join(rep['never_played'])) if rep['never_played'] else '', len(rep['pending_callers'])))
    if rep['absent_from_tables']:
        print('anim_coverage: catalogue rows no table holds: %s' % ' '.join(rep['absent_from_tables']))
    return 1 if args.check and rep['never_played'] else 0


if __name__ == '__main__':
    sys.exit(main())
