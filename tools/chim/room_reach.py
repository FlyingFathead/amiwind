# SPDX-License-Identifier: GPL-3.0-only
"""CHIM rooms: the collision a placement carries past the box its room record stores (ROOM-COLLISION-OUTSIDE-RECORD-BOX-76).

The engine traces a move in a CHIM room only against the placements whose record box the move meets (the collision
broadphase: engine/aga/src/chim/chim_room.c ChimRoom_Clip, and the sight's SightClip, which picking traces through).
A placement whose collision pieces (the piece table in lump 4 of its store model, chim.placed.piece_table) reach past
that box is not traced there: the player walks through it, or falls through a floor it carries. The record box was the
drawn box alone (and, since HEART-CHAMBER-FLOOR-FALL-THROUGH-75, the collision of the object movers' parts); since
ROOM-COLLISION-OUTSIDE-RECORD-BOX-76 every placement's box holds its collision (chim.interior.record_reach).

This reads a built interior store (read only: OUT/chimi of the chim-interiors stage, or an image's id1/chimi) and
lists, room record by room record, every placement whose collision reaches past its stored box, and every row of the
end-pose table (<store>/poses.txt, whose box replaces the placement's while the pose is shown) that does the same. It
also says what the rule changes: a record's stored box made again from its model's own drawn box and collision
(chim.interior.record_reach) is compared with the stored one, so the records (rooms) whose bytes the rule changes are
counted before any build.

    python3 tools/chim/room_reach.py STORE [--over UNITS] [--top N] [--json OUT] [--jobs N]

STORE: the store folder (holding world.cwi, the packs and rooms/*.crm). Prints the counts and the worst rows; --json
writes the whole report.
"""
import argparse
import json
import struct
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / 'tools', ROOT / 'src'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

OVER = 2.0             # units past the stored box that count as outside (the line the first measure used)
STEPS = (0.0, 1.0, 2.0, 8.0, 32.0)


def model_boxes(image):
    """(drawn, reach) of a store model image in the model frame: drawn = its own bounds (the first dmodel's mins and
    maxs, the drawn box chim.models.model_image_lumps writes), reach = its collision pieces' box
    (chim.interior.collision_reach) or None for a model without collision."""
    from chim import format as F
    from chim.interior import collision_reach
    lumps = F.read_brush_image(image)
    d = struct.unpack_from('<9f7i', lumps[14])
    return (tuple(d[0:3]), tuple(d[3:6])), collision_reach(lumps)


def past(box, reach):
    """(units, side) the placed box REACH runs past the stored BOX ((mins), (maxs)) on its worst side; (0.0, '') when
    it lies inside."""
    worst, side = 0.0, ''
    for k, axis in enumerate('xyz'):
        for units, name in ((float(box[0][k]) - reach[0][k], '-' + axis), (reach[1][k] - float(box[1][k]), '+' + axis)):
            if units > worst:
                worst, side = units, name
    return worst, side


def union(a, b):
    """The box holding the boxes A and B (each (mins, maxs)); A when B is None."""
    if b is None:
        return a
    return (tuple(min(float(x), float(y)) for x, y in zip(a[0], b[0])),
            tuple(max(float(x), float(y)) for x, y in zip(a[1], b[1])))


def _angles(p):
    return tuple(p.get('angles') or (0.0, p['yaw'], 0.0))


def placement_row(room, p, drawn, reach, names=None):
    """One placement measured: its collision placed by the record (origin, three angles), how far it runs past the
    stored box, and the stored box the rule makes (chim.interior.record_reach's union, placed and stored as
    Store.add_room stores it). None for a placement whose model has no collision."""
    from chim import placed as P
    from chim.cut import source_ref
    from chim.world import stored_box
    if reach is None:
        return None
    angles = _angles(p)
    box = (tuple(int(v) for v in p['box'][0]), tuple(int(v) for v in p['box'][1]))
    placed = P.placed_box(p['origin'], angles, *reach)
    units, side = past(box, placed)
    made = stored_box(*P.placed_box(p['origin'], angles, *union(drawn, reach)))
    drawn_box = stored_box(*P.placed_box(p['origin'], angles, *drawn))
    # the rule's box differs from the drawn box's (both made here from the record's single-precision origin and
    # angles; the stage places with its own double-precision ones, so a box at a rounding boundary can come out one
    # unit apart from the stored one: 'other' below, never counted as a change unless the union widens it)
    widens = made != drawn_box
    return {'room': room, 'pid': p['pid'], 'ref': '0x%x' % p['ref'], 'source_ref': source_ref(p['ref']),
            'model': p['model'], 'name': (names or {}).get(p['model']), 'past': round(units, 3), 'side': side,
            'box': [list(box[0]), list(box[1])], 'collision': [[round(v, 3) for v in placed[0]],
                                                               [round(v, 3) for v in placed[1]]],
            'origin': [round(float(v), 3) for v in p['origin']], 'angles': [round(float(v), 3) for v in angles],
            'made': [list(made[0]), list(made[1])], 'widens': widens, 'changes': widens and made != box,
            # the stored box is the drawn box (before the rule) or the union (after it, and a mover part's before)
            'stored_as': 'union' if box == made else 'drawn' if box == drawn_box else 'other'}


_INDEX = {}


def _index(store):
    from chim import format as F
    key = str(store)
    if key not in _INDEX:
        _INDEX.clear()
        _INDEX[key] = F.read_index((Path(store) / 'world.cwi').read_bytes())
    return _INDEX[key]


def room_rows(task):
    """Pool worker: one room record of STORE measured. TASK: (store folder, record name, over). Returns {'room',
    'placements', 'solid', 'rows' (every placement with collision: placement_row), 'boxes' {model: (drawn, reach)}}."""
    from chim.room_records import read_room_record, store_model_ranges
    store, name = Path(task[0]), task[1]
    index = _index(store)
    record = read_room_record((store / 'rooms' / (name + '.crm')).read_bytes())
    images = store_model_ranges(store.parent, store.name, [p['model'] for p in record['placements']], index)
    boxes = {m: model_boxes(image) for m, image in images.items()}
    names = {m: index[2][m]['name'] for m in boxes}
    rows = [placement_row(name, p, *boxes[p['model']], names) for p in record['placements']]
    rows = [r for r in rows if r is not None]
    return {'room': name, 'placements': len(record['placements']), 'solid': len(rows), 'rows': rows,
            'boxes': {m: b for m, b in boxes.items()}, 'records': {r['source_ref']: r for r in rows}}


def pose_rows(store, rooms):
    """The end-pose table's rows (<store>/poses.txt, chim.anim_poses) measured: a row of kind M (a model of the group's
    end pose) placed at its placement's origin and angles, against the row's box; rows of kinds B and H keep the
    placement's own box (Store.add_room's, which the rule makes). ROOMS: room_rows' results by record name."""
    from chim.anim_poses import POSE_TABLE, read_pose_table
    path = Path(store) / POSE_TABLE
    if not path.is_file():
        return {'table': None, 'rows': 0, 'measured': [], 'changes': 0}
    from chim.room_records import store_model_ranges
    table = read_pose_table(path)
    wanted = sorted({row[4] for row in table if row[3] == 'M' and row[4] >= 0})
    images = store_model_ranges(Path(store).parent, Path(store).name, wanted, _index(store)) if wanted else {}
    out, changes = [], 0
    for room, ref, group, kind, mid, _seconds, _loop, box, *_fade in table:
        base = (rooms.get(room) or {}).get('records', {}).get(ref)
        if base is None or mid < 0:
            continue
        if kind == 'M':
            drawn, reach = model_boxes(images[mid])
            p = {'pid': base['pid'], 'ref': int(base['ref'], 16), 'model': mid, 'origin': base['origin'],
                 'angles': base['angles'], 'box': box}
            row = placement_row(room, p, drawn, reach)
            if row is None:
                continue
        else:
            # the placement's own box as the record stores it, and as the rule makes it
            row = dict(base, box=[list(box[0]), list(box[1])],
                       changes=base['widens'] and tuple(map(tuple, base['made'])) != tuple(box))
        row.update(group=group, kind=kind)
        changes += bool(row['changes'])
        out.append(row)
    return {'table': POSE_TABLE, 'rows': len(table), 'measured': out, 'changes': changes}


def measure(store, over=OVER, jobs=1, rooms=None, log=print):
    """The report of STORE (see the module text): every room record (ROOMS: their names; None: all) measured, one per
    worker, largest record first."""
    from build_parallel import ordered_map
    store = Path(store)
    names = sorted(p.stem for p in (store / 'rooms').glob('*.crm') if rooms is None or p.stem in rooms)
    log('=== PHASE 1/3: %d room records of %s, %d workers ===' % (len(names), store, max(1, int(jobs or 1))))
    started, last, done, results = time.time(), time.time(), 0, {}
    tasks = [(str(store), n, over) for n in names]
    for result in ordered_map(room_rows, tasks, max(1, int(jobs or 1)),
                              cost=lambda t: (Path(t[0]) / 'rooms' / (t[1] + '.crm')).stat().st_size):
        results[result['room']] = result
        done += 1
        if time.time() - last >= 5 or done == len(tasks):
            last = time.time()
            rate = done / max(1e-6, last - started)
            log('[room reach] %d/%d records, %.1f/s, about %.0f s left' % (done, len(tasks), rate,
                                                                          (len(tasks) - done) / max(rate, 1e-6)))
    log('=== PHASE 2/3: the end-pose table ===')
    poses = pose_rows(store, results)
    log('=== PHASE 3/3: the counts ===')
    rows = [r for res in results.values() for r in res['rows']]
    outside = [r for r in rows if r['past'] > over]
    changed = sorted(n for n, res in results.items() if any(r['changes'] for r in res['rows']))
    by_room = {}
    for r in outside:
        by_room.setdefault(r['room'], []).append(r)
    report = {
        'format': 'aw-room-reach-1', 'store': str(store), 'over': over,
        'rule': 'a placement whose collision pieces (its store model\'s piece table) reach past its stored record box '
                'is not traced by the room collision broadphase (chim_room.c ChimRoom_Clip, SightClip)',
        'rooms': len(results), 'placements': sum(r['placements'] for r in results.values()),
        'placements_with_collision': len(rows),
        'past': {'over %g' % s: sum(1 for r in rows if r['past'] > s) for s in STEPS},
        'rooms_past': {'over %g' % s: len({r['room'] for r in rows if r['past'] > s}) for s in STEPS},
        'placements_outside': len(outside), 'rooms_outside': len(by_room),
        'stored_as': {k: sum(1 for r in rows if r['stored_as'] == k) for k in ('drawn', 'union', 'other')},
        'stored_other_first': [r for r in rows if r['stored_as'] == 'other'][:20],
        'records_changed': changed, 'placements_changed': sum(1 for r in rows if r['changes']),
        # the narrower rule (the union only where the collision runs past the stored box), counted for comparison
        'past_only': {'placements': sum(1 for r in rows if r['changes'] and r['past'] > 0),
                      'records': len({r['room'] for r in rows if r['changes'] and r['past'] > 0})},
        'record_bytes_changed': sum(
            (Path(store) / 'rooms' / (n + '.crm')).stat().st_size for n in changed),
        'poses': {'table': poses['table'], 'rows': poses['rows'], 'measured': len(poses['measured']),
                  'outside': [r for r in poses['measured'] if r['past'] > over], 'changes': poses['changes']},
        'worst': sorted(outside, key=lambda r: -r['past']),
        'by_room': {n: {'outside': len(v), 'worst': max(r['past'] for r in v),
                        'placements': results[n]['placements']} for n, v in sorted(by_room.items())},
    }
    return report


def summary(report, top=25):
    """The report's counts and its TOP worst rows as lines."""
    lines = ['room reach of %s: %d room records, %d placements (%d with collision)' % (
        report['store'], report['rooms'], report['placements'], report['placements_with_collision'])]
    lines.append('placements whose collision reaches past the stored box: %s' % ', '.join(
        '%s units: %d in %d rooms' % (k, v, report['rooms_past'][k]) for k, v in report['past'].items()))
    lines.append('stored boxes: %s' % ', '.join('%s %d' % kv for kv in report['stored_as'].items()))
    lines.append('the rule changes %d placements in %d room records (%d record bytes); the end-pose table: %d of %d '
                 'rows measured change, %d reach past their box by over %g' % (
                     report['placements_changed'], len(report['records_changed']), report['record_bytes_changed'],
                     report['poses']['changes'], report['poses']['rows'], len(report['poses']['outside']),
                     report['over']))
    lines.append('(the union only where the collision runs past the stored box would change %d placements in %d '
                 'records)' % (report['past_only']['placements'], report['past_only']['records']))
    for r in report['worst'][:top]:
        lines.append('  %s pid %d ref %s (source %d) model %d %s: %.1f units past (%s), box %s, collision %s, '
                     'origin %s' % (r['room'], r['pid'], r['ref'], r['source_ref'], r['model'], r['name'], r['past'],
                                    r['side'], r['box'], r['collision'], r['origin']))
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('store', help='the interior store folder (world.cwi, packs, rooms/*.crm)')
    ap.add_argument('--over', type=float, default=OVER, help='units past the stored box that count (default %g)' % OVER)
    ap.add_argument('--top', type=int, default=25, help='worst rows printed')
    ap.add_argument('--room', action='append', help='only this room record (repeatable)')
    ap.add_argument('--json', help='write the whole report here')
    ap.add_argument('--jobs', type=int, default=1)
    args = ap.parse_args(argv)
    report = measure(args.store, args.over, args.jobs, args.room, log=lambda m: print(m, flush=True))
    for line in summary(report, args.top):
        print(line, flush=True)
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
