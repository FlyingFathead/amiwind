#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Room for play in the entity table of every shipped map (ENTITY-HEADROOM-TYPICAL-PLAYTHROUGH-77).

tools/map_engine_limits.py refuses a map whose load peak passes MAX_EDICTS (BUILD-BUDGET-ENGINE-LIMITS-35): the world,
the client, the entities whose spawn function keeps their edict, one reused slot and the runtime reserve
(runtime_edicts: the companion, the arena foe, four fighters' held weapon and shield, the dropped items, the carried
lights). Three things it leaves out, which this check adds:

- a room's levelled creatures: an "aw_levelled" entity has no QuakeC spawn function, so that count takes it as freed,
  but ED_LoadFromFile hands it to aw_actors.c LevelledEntity, which spawns one creature edict for it (or none) while
  the map loads;
- outdoors, the window's actors: the type 1 window holds the 2 x 2 block of cells nearest the player (chim_local.h
  CHIM_WINDOW_SLOTS) and each cell that joins spawns its NPC and creature records with a model and one creature for
  each levelled record of the actor table (maps/chim-actors.cca, tools/chim/actors.py), while the home map (a frame
  or town map: map_files.FRAME_KEY in its worldspawn) keeps its own edicts;
- the play reserve (PLAY_RESERVE): what play spawns beyond the runtime reserve, part by part with its bound.

The line: the engine refuses an actor's spawn that would leave fewer free slots than the runtime reserve
(aw_actors.c ActorRoom, ACTORS_EDICTS_KEPT; tests/test_aw_actors_native.py holds the two equal), counting the runtime
slots in use among the used ones. So the reserve's actors fit, with every runtime slot in use, only while
load peak + play reserve <= MAX_EDICTS - runtime reserve; a home map adds the table's largest 2 x 2 block (taken over
the whole table: a bound, since a home's window stays in its own world). A map over its line is refused, with its
numbers. The maps and the table are only read; map_engine_limits' own count is unchanged (the stages that import it
are keyed by it)."""
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import map_engine_limits as mel  # noqa: E402

# What play spawns beyond the runtime reserve, with the engine's bound of each (or none). A proposal measured from the
# code (the coordinator's macro tests/macros/mechanics/performance/entity_slots_vivec_fight.awdbg measures it in play).
PLAY_RESERVE = (
    ('summons alive at once', 8, 'aw_mwhost.c SUMMONS'),
    ('summons cast again within the half second a freed slot waits', 8, 'pr_edict.c ED_Alloc, its 0.5 s'),
    ('actors scripts place at once (PlaceAtPC, PlaceAtMe)', 16, 'no engine bound: chosen'),
    ('followers and visitors brought along', 8, 'no engine bound: the original escorts 1 to 3'),
    ('a creature that interrupts a rest', 1, 'aw_mwhost.c rest_creature'),
    ("the window's spawns while the released slots wait their half second", 16,
     'aw_actors.c SpawnQueued, chim actors budget 1 a tick'),
    ('not attributed', 7, 'the sum rounded up to 64'),
)


def play_reserve():
    return sum(slots for _, slots, _ in PLAY_RESERVE)


def actor_keep(source=None):
    """The free slots an actor's spawn leaves (aw_actors.c ACTORS_EDICTS_KEPT): the runtime reserve."""
    return mel.runtime_edicts(source)


def map_levelled(data):
    """(levelled creatures, frame key) of one map: its aw_levelled entities and its worldspawn's FRAME_KEY (None: not
    a home map)."""
    from map_files import FRAME_KEY
    rows = mel.entities(data)[0]
    levelled = sum(1 for row in rows if row.get('classname') == 'aw_levelled')
    frame = next((row.get(FRAME_KEY) for row in rows if row.get('classname') == 'worldspawn'), None)
    return levelled, frame


def _map_task(path):
    path = Path(path)
    try:
        levelled, frame = map_levelled(path.read_bytes())
    except (ValueError, struct.error) as exc:
        return path.stem, None, None, str(exc)
    return path.stem, levelled, frame, None


def table_block(data):
    """The actor table's largest 2 x 2 block of cells: (actors, (x, y) of its first cell, cells with actors). An actor
    is a record of an NPC or creature base with a model, or a levelled record (one creature at most)."""
    from chim import actors as A
    _, cells, records, bases, _ = A.read_table(data)
    levelled, people = A.KINDS['LEVC'], (A.KINDS['NPC_'], A.KINDS['CREA'])
    per = {}
    for (cx, cy), first, n in cells:
        k = 0
        for rec in records[first:first + n]:
            base = bases[rec['base']]
            if base['kind'] == levelled or (base['kind'] in people and base['text']):
                k += 1
        if k:
            per[(cx, cy)] = k
    best, at = 0, None
    for cx, cy in sorted(per):
        for x in (cx - 1, cx):
            for y in (cy - 1, cy):
                n = sum(per.get((x + dx, y + dy), 0) for dx in (0, 1) for dy in (0, 1))
                if n > best:
                    best, at = n, (x, y)
    return best, at, len(per)


def audit(maps_dir, limits_report, jobs=1):
    """Every map of LIMITS_REPORT (map_engine_limits.audit_maps over MAPS_DIR) with its levelled creatures, the
    window's block for a home map and the play reserve, against the actor line; refusals listed."""
    from map_files import map_files
    maps_dir = Path(maps_dir)
    per_map = limits_report['per_map']
    table = limits_report.get('limits') or mel.limits()
    keep, reserve = actor_keep(), play_reserve()
    line = table['max_edicts'] - keep
    paths = [str(path) for path in map_files(maps_dir) if path.stem in per_map]
    from build_parallel import stage_ceiling
    if mel.maps_pool_on() and stage_ceiling(jobs) > 1 and len(paths) > 1:
        from build_parallel import in_order_map
        sizes = {path: Path(path).stat().st_size for path in paths}
        found = list(in_order_map(_map_task, paths, min(stage_ceiling(jobs), len(paths)), cost=lambda p: sizes[p]))
    else:
        found = [_map_task(path) for path in paths]
    block = (0, None, 0)
    actors = maps_dir / 'chim-actors.cca'
    if actors.is_file():
        block = table_block(actors.read_bytes())
    rows, refused, unreadable = {}, [], {}
    for stem, levelled, frame, error in found:
        if error is not None:
            unreadable[stem] = error
            continue
        gate = per_map[stem]['edicts_peak']
        load = gate + levelled
        window = block[0] if frame is not None else 0
        need = load + window + reserve
        rows[stem] = {'gate_peak': gate, 'levelled': levelled, 'load_peak': load, 'home': frame is not None,
                      'window_block': window, 'with_play': need, 'room': line - need}
        if need > line:
            refused.append('%s: load peak %d (%d by the gate count + %d levelled creatures)%s + play reserve %d = %d, '
                           'over the %d an actor may fill (MAX_EDICTS %d less the %d kept for the runtime reserve)'
                           % (stem, load, gate, levelled, ' + window block %d' % window if window else '', reserve,
                              need, line, table['max_edicts'], keep))
    tightest = sorted(((r['room'], stem) for stem, r in rows.items()))[:10]
    return {'max_edicts': table['max_edicts'], 'actor_keep': keep, 'actor_line': line,
            'play_reserve': {'slots': reserve, 'parts': [{'what': w, 'slots': n, 'bound': b} for w, n, b in PLAY_RESERVE]},
            'window_block': {'actors': block[0], 'first_cell': list(block[1]) if block[1] else None,
                             'cells_with_actors': block[2]},
            'maps': len(rows), 'refused': refused, 'unreadable': unreadable,
            'tightest': [dict(rows[stem], map=stem) for _, stem in tightest], 'per_map': rows}


def check_maps(maps_dir, limits_report, report_path=None, jobs=1):
    """audit, its report written to REPORT_PATH; raises ValueError listing every map over its line."""
    report = audit(maps_dir, limits_report, jobs)
    if report_path is not None:
        Path(report_path).write_text(json.dumps(report, indent=1) + '\n', encoding='utf-8', newline='\n')
    refused = report['refused']
    if refused:
        raise ValueError('%d map(s) leave less room than play needs (ENTITY-HEADROOM-TYPICAL-PLAYTHROUGH-77):\n  '
                         % len(refused) + '\n  '.join(refused[:20]) +
                         ('\n  and %d more' % (len(refused) - 20) if len(refused) > 20 else ''))
    return report


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n', 1)[0])
    parser.add_argument('maps', help='a maps folder (id1/maps of an image)')
    parser.add_argument('--report', help='write the report here')
    parser.add_argument('--jobs', type=int, default=1)
    args = parser.parse_args(argv)
    report = audit(args.maps, mel.audit_maps(args.maps, jobs=args.jobs), args.jobs)
    if args.report:
        Path(args.report).write_text(json.dumps(report, indent=1) + '\n', encoding='utf-8', newline='\n')
    print('%d maps; the actor line %d of %d; play reserve %d; window block %d; refused %d' % (
        report['maps'], report['actor_line'], report['max_edicts'], report['play_reserve']['slots'],
        report['window_block']['actors'], len(report['refused'])))
    for row in report['tightest'][:5]:
        print('  %s: %d with play, %d room' % (row['map'], row['with_play'], row['room']))
    for line in report['refused']:
        print('REFUSED ' + line)
    return 1 if report['refused'] else 0


if __name__ == '__main__':
    sys.exit(main())
