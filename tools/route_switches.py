#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The switches a route uses on its way (ROUTE-SWITCH-PRESS-77): which placed switch moves which placed gate outdoors,
and the legs of a route that pass such a gate without a USE line of its switch.

  python3 tools/route_switches.py make --data-files DIR [--masters LIST] [--out config/route-switches.json]
  python3 tools/route_switches.py check FILE.awpoint [--table config/route-switches.json]

THE TABLE (config/route-switches.json, written by make, never by hand) is read from the masters' records merged as
the game merges them (src/mwad/masters.py, so each reference number is the one the engine and `dbg interact ref`
use; the base game's unchanged): every activator whose script reads OnActivate and moves or turns another object it
names (tools/world_mechanisms.py calls), placed outdoors, paired with that object when the object's id is placed
outdoors exactly once. An id placed outdoors more than once is listed under "unpaired" with its count, never paired
by a guess. One row per moved object: {ref, id, verb, at [x, y, z], switches [{ref, id, at}]}; beside them "doors",
the load doors placed within DOOR_NEAR of a gate ({ref, id, at}: a route's FIND door may lie behind one). Only ids,
references and positions are written; nothing of the scripts.

THE CHECK (passes, look_texts; tools/route_checks.py lists them as "to look at"): a leg of an exterior route passes a
gate of the table when the gate's place lies along the leg (after its start, up to its end) within NEAR units across
the ground of it and, at that spot, the leg's height is within LEVEL units of the gate's; a route that stops in front
of a gate does not pass it. A gate passed with no USE line naming one of its switches before
the leg's end point (USE ref N, or USE activator ID of the switch's id) is listed with the switch on the side the leg
comes from: "leg 1 ex_gg_portcullis_01 (ref 248226) (its switch not used: USE ref 296005 before point 2)". A route
ending by a FIND door of the table's doors has one leg more, from its last point to that door, whose switch is used
before the last point: "the end (FIND door ref 210892) dagoth_door00 (ref 210893) (its switch not used: USE ref
210945 before point 54)". The check reads the file only; the walk in the game is what presses a switch
(docs/WAYPOINT_PATHS.md "Switches on the way").

Exit 0 when written or nothing is listed, 1 when the check lists something, 2 on an error."""
import argparse
import json
import math
import os
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import map_paths  # noqa: E402

TABLE = ROOT / 'config' / 'route-switches.json'
SCHEMA = 'route-switches 1'
NEAR = 256                # a leg this close across the ground to a gate's place passes it
LEVEL = 512               # ... when its height there is this close to the gate's
DOOR_NEAR = 1024          # the load doors this close to a gate are in the table: a route's FIND door may lie behind it
VERBS = ('moves', 'turns')
MASTERS = ('Morrowind.esm', 'Tribunal.esm', 'Bloodmoon.esm')


def _at(data):
    return [round(v, 1) for v in struct.unpack('<3f', data[:12])]


def table_rows(raw):
    """The table of one merged master RAW (bytes; mwad.masters.master_bytes): {'gates': [...], 'unpaired': [...]}."""
    sys.path.insert(0, str(ROOT / 'src'))
    from mwad.esm import records, subrecords, string  # noqa: E402
    import world_mechanisms as wm  # noqa: E402

    def text(data):
        return string(data, errors='replace')

    actis, scripts, placed, load_doors = {}, {}, {}, []
    for tag, flags, payload in records(raw):
        if tag == 'ACTI':
            s = dict(subrecords(payload))
            actis[text(s.get('NAME', b'')).casefold()] = (text(s.get('NAME', b'')), text(s.get('SCRI', b'')).casefold())
        elif tag == 'SCPT':
            s = dict(subrecords(payload))
            scripts[text(s.get('SCHD', b'')[:32]).casefold()] = (s.get('SCTX') or b'').decode('cp1252', 'replace')
        elif tag == 'CELL':
            head, refs = {}, []
            for t, data in subrecords(payload):
                if t == 'FRMR':
                    refs.append({'ref': struct.unpack('<I', data)[0], 'id': '', 'at': None, 'load': False})
                elif not refs:
                    head.setdefault(t, data)
                elif t == 'NAME':
                    refs[-1]['id'] = text(data).casefold()
                elif t == 'DODT':
                    refs[-1]['load'] = True
                elif t == 'DATA' and len(data) >= 12 and refs[-1]['at'] is None:
                    refs[-1]['at'] = _at(data)
            if len(head.get('DATA', b'')) < 4 or struct.unpack('<I', head['DATA'][:4])[0] & 1:
                continue                                        # an interior: the table is outdoors only
            for r in refs:
                if r['at'] is None:
                    continue
                placed.setdefault(r['id'], []).append((r['ref'], r['at']))
                if r['load']:
                    load_doors.append({'ref': r['ref'], 'id': r['id'], 'at': r['at']})
    gates, unpaired = {}, []
    for key in sorted(actis):
        ident, script = actis[key]
        body = scripts.get(script)
        if not body or not wm._ONACTIVATE.search(body) or not placed.get(key):
            continue
        for verb, target in wm.calls(body):
            if verb not in VERBS or target == key or not placed.get(target):
                continue
            if len(placed[target]) != 1:
                unpaired.append({'switch': ident, 'moves': target, 'placed': len(placed[target])})
                continue
            ref, at = placed[target][0]
            row = gates.setdefault(ref, {'ref': ref, 'id': target, 'verb': verb, 'at': at, 'switches': []})
            for s_ref, s_at in placed[key]:
                if all(s['ref'] != s_ref for s in row['switches']):
                    row['switches'].append({'ref': s_ref, 'id': key, 'at': s_at})
    for row in gates.values():
        row['switches'].sort(key=lambda s: s['ref'])
    doors = sorted((d for d in load_doors
                    if any(math.hypot(d['at'][0] - g['at'][0], d['at'][1] - g['at'][1]) <= DOOR_NEAR
                           for g in gates.values())), key=lambda d: d['ref'])
    return {'gates': [gates[k] for k in sorted(gates)], 'doors': doors, 'unpaired': unpaired}


def make(data_files, masters=MASTERS):
    """The table (SCHEMA) of the masters in DATA_FILES, in load order."""
    sys.path.insert(0, str(ROOT / 'src'))
    from mwad.masters import master_bytes  # noqa: E402
    have = [m for m in masters if any(p.name.casefold() == m.casefold() for p in Path(data_files).iterdir())]
    got = table_rows(master_bytes(data_files, have))
    return dict({'schema': SCHEMA, 'masters': have, 'near': NEAR, 'level': LEVEL, 'door_near': DOOR_NEAR}, **got)


EMPTY = {'gates': [], 'doors': []}


def load(path=TABLE):
    """The table of PATH ({'gates', 'doors'}; empty when there is no table); a ValueError for a file that is not
    one."""
    path = Path(path)
    if not path.is_file():
        return dict(EMPTY)
    value = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(value, dict) or value.get('schema') != SCHEMA or not isinstance(value.get('gates'), list) \
            or not isinstance(value.get('doors'), list):
        raise ValueError('%s is not a %s table' % (path, SCHEMA))
    return value


def _used(uses, gate):
    refs = {s['ref'] for s in gate['switches']}
    ids = {s['id'].casefold() for s in gate['switches']}
    return any(u.get('ref') in refs or (u.get('record') or '').casefold() in ids for u in uses or [])


def _leg(a, b, k, before, gates, near, level, end=None):
    (ax, ay, az), (bx, by, bz) = a[:3], b[:3]
    dx, dy = bx - ax, by - ay
    run = dx * dx + dy * dy
    found = []
    for g in gates:
        gx, gy, gz = g['at']
        if run == 0:
            continue
        t = ((gx - ax) * dx + (gy - ay) * dy) / run
        if not 0 < t <= 1:            # the gate lies before the leg's start or beyond its end: another leg's, if any
            continue
        px, py, pz = ax + t * dx, ay + t * dy, az + t * (bz - az)
        if math.hypot(gx - px, gy - py) > near or abs(pz - gz) > level:
            continue
        side = sorted(g['switches'], key=lambda s: (
            (s['at'][0] - gx) * dx + (s['at'][1] - gy) * dy >= 0,      # a switch on the side the leg comes from first
            math.hypot(s['at'][0] - gx, s['at'][1] - gy), s['ref']))
        found.append({'leg': k, 'gate': g['ref'], 'id': g['id'], 'along': round(t, 3), 'end': end,
                      'used': _used(before, g), 'switch': side[0]['ref'] if side else None})
    return sorted(found, key=lambda p: (p['along'], p['gate']))


def passes(points, uses, table, find=None, near=NEAR, level=LEVEL):
    """The gates of TABLE (load) each leg of POINTS ([[x, y, z], ...], global units) passes, in the route's order:
    [{'leg' (0 the first), 'gate', 'id', 'along' (0..1), 'end', 'used' (a USE before the leg's end point names one of
    its switches), 'switch' (the switch on the side the leg comes from: the ref to use)}]. USES: one list per point
    (map_paths.parse_awpoint 'uses'), or None. FIND (the route's FIND end, map_paths.parse_find) a door of the table's
    doors: the way from the last point to that door is a leg too ('end' its reference), whose switch is used before
    the last point (a USE line comes before a point, never after the last one)."""
    out = []
    for k in range(len(points) - 1):
        out += _leg(points[k], points[k + 1], k, uses[k + 1] if uses else None, table['gates'], near, level)
    door = next((d for d in table.get('doors', []) if find and find.get('kind') == 'door' and find.get('ref') == d['ref']),
                None)
    if door and points:
        out += _leg(points[-1], door['at'], len(points) - 1, uses[-1] if uses else None, table['gates'], near, level,
                    end=door['ref'])
    return out


def look_texts(found, points):
    """The passes (passes) with no USE of their switch as "to look at" items; POINTS how many points the route has."""
    out = []
    for p in found:
        if p['used']:
            continue
        where = 'the end (FIND door ref %d)' % p['end'] if p['end'] else 'leg %d' % (p['leg'] + 1)
        out.append('%s %s (ref %d) (its switch not used: USE ref %s before point %d)'
                   % (where, p['id'], p['gate'], p['switch'] if p['switch'] is not None else '?',
                      points if p['end'] else p['leg'] + 2))
    return out


def propose_uses(points, uses, table, find=None):
    """USES (one list per point, or None) with a USE of the side switch added before the end point of each leg that
    passes a gate without one (the route's end: before its last point), in the order the route meets the gates; a
    switch once per point, at most map_paths.MAX_USES before a point."""
    out = [list(u) for u in (uses or [[] for _ in points])]
    for p in passes(points, out, table, find):
        at = len(points) - 1 if p['end'] else p['leg'] + 1
        use = {'ref': p['switch']}
        if not p['used'] and p['switch'] is not None and use not in out[at] and len(out[at]) < map_paths.MAX_USES:
            out[at].append(use)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    m = sub.add_parser('make', help='write the table from the masters')
    m.add_argument('--data-files', required=True, help='the folder of the game files (Morrowind.esm, ...)')
    m.add_argument('--masters', default=','.join(MASTERS), help='the masters in load order (comma list)')
    m.add_argument('--out', default=str(TABLE))
    c = sub.add_parser('check', help='the legs of a route that pass a gate without using its switch')
    c.add_argument('file')
    c.add_argument('--table', default=str(TABLE))
    a = ap.parse_args(argv)
    try:
        if a.cmd == 'make':
            value = make(a.data_files, tuple(n.strip() for n in a.masters.split(',') if n.strip()))
            out = Path(a.out)
            tmp = out.with_name('.%s.%d.tmp' % (out.name, os.getpid()))
            tmp.write_text(json.dumps(value, indent=1) + '\n', encoding='utf-8', newline='\n')
            os.replace(tmp, out)
            print('%s: %d gate(s) with their switches, %d unpaired' % (out, len(value['gates']), len(value['unpaired'])))
            return 0
        got = map_paths.parse_awpoint(Path(a.file).read_text(encoding='utf-8'))
        if got['place'] != 'EXTERIOR':
            print('%s: an interior route; the table is outdoors only' % a.file)
            return 0
        found = passes(got['points'], got['uses'], load(a.table), got['find'])
        for p in found:
            print('%s passes %s (ref %d): %s' % ('the end' if p['end'] else 'leg %d' % (p['leg'] + 1), p['id'],
                                                 p['gate'], 'its switch used' if p['used'] else 'its switch NOT used'))
        texts = look_texts(found, len(got['points']))
        for t in texts:
            print('to look at: ' + t)
        return 1 if texts else 0
    except (OSError, ValueError) as error:
        print('route switches: %s' % error, file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
