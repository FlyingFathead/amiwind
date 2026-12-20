"""The references of the macro library's interior place rows, read from the masters (tests/macros/place-refs.json).

An interior place row's `local X Y Z` is in the game's own units, as the HUD and the console print it: its
reference's position in the master, less its room's recentre (tools/town_interiors.py room_offsets), divided by 4
(town_interiors.SCALE; the converted room keeps the master's origin). The game's own line settles it: Arrille
(reference 331473, "Seyda Neen, Arrille's Tradehouse", placed at -257.1 -261.0 135.1 in Morrowind.esm) printed
"map tradehouse (Interior) at -64 -65 34" on the v0.0.75-dev4 image.

This tool reads, for every interior place row of tests/macros that names a ref and a local, that reference's position
from the master its row names (base: Morrowind.esm, tribunal: Tribunal.esm, bloodmoon: Bloodmoon.esm): where the
master places it, or, for a row in another room, the position a dialogue result or script moves it to with
PositionCell into that room. --write keeps them in tests/macros/place-refs.json, which tests/test_macro_library.py
holds every interior row against without the masters; --check prints every row off the rule and exits 1 on one.

    python3 tools/place_refs.py --data-files DIR [--write] [--check]
"""
import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from mwad.esm import records, subrecords  # noqa: E402
from macro_library import parse_place  # noqa: E402
from town_interiors import SCALE, room_offsets  # noqa: E402

OUT = ROOT / 'tests' / 'macros' / 'place-refs.json'
MASTERS = {'base': 'Morrowind.esm', 'tribunal': 'Tribunal.esm', 'bloodmoon': 'Bloodmoon.esm'}
ROW = re.compile(r'^#% place:\s*(.*)$')
MOVE = re.compile(r'"([^"]+)"\s*->\s*PositionCell\s*,?\s*(-?[\d.]+)\s*,?\s*(-?[\d.]+)\s*,?\s*(-?[\d.]+)\s*,?\s*'
                  r'(-?[\d.]+)\s*,?\s*"([^"]+)"', re.I)
TOLERANCE = 0.26     # a row keeps one decimal; the rule's value rounds within 0.05, a row written whole within 0.5


def interior_rows(root=ROOT):
    """[(path relative to root, line number, place)] of every interior place row with a ref and a local."""
    out = []
    for p in sorted((Path(root) / 'tests' / 'macros').rglob('*.awdbg')):
        for no, line in enumerate(p.read_text(encoding='utf-8').splitlines(), 1):
            m = ROW.match(line)
            if not m:
                continue
            pl = parse_place(m.group(1))
            if pl.get('type') == 'interior' and pl.get('ref') is not None and pl.get('local') is not None:
                out.append((p.relative_to(root).as_posix(), no, pl))
    return out


def child_ci(folder, name):
    for p in Path(folder).iterdir():
        if p.name.lower() == name.lower():
            return p
    raise SystemExit('%s: no %s' % (folder, name))


def read_master(path, refs):
    """({ref: (cell, position)} of the wanted references, {(object id, cell): position} of every PositionCell)."""
    placed, moved = {}, {}
    for tag, _, payload in records(path.read_bytes()):
        if tag == 'CELL':
            name, cur = '', None
            for t, d in subrecords(payload):
                if t == 'NAME' and cur is None:
                    name = d.rstrip(b'\0').decode('latin-1')
                elif t == 'FRMR' and len(d) == 4:
                    cur = struct.unpack('<I', d)[0]
                elif t == 'DATA' and len(d) == 24 and cur in refs and cur not in placed:
                    placed[cur] = (name, [round(v, 1) for v in struct.unpack('<6f', d)[:3]])
        elif tag in ('INFO', 'SCPT'):
            for t, d in subrecords(payload):
                if t in ('BNAM', 'SCTX'):
                    for m in MOVE.finditer(d.decode('latin-1')):
                        moved[(m.group(1).casefold(), m.group(6).casefold())] = [float(m.group(k)) for k in (2, 3, 4)]
    return placed, moved


def collect(data_files, root=ROOT):
    rows = interior_rows(root)
    games = sorted({pl.get('game', 'base') for _, _, pl in rows})
    entries, game_data, missing = {}, {}, []
    for game in games:
        path = child_ci(data_files, MASTERS[game])
        game_data[MASTERS[game]] = hashlib.sha256(path.read_bytes()).hexdigest()
        mine = [(f, no, pl) for f, no, pl in rows if pl.get('game', 'base') == game]
        placed, moved = read_master(path, {pl['ref'] for _, _, pl in mine})
        for f, no, pl in mine:
            ref, cell = pl['ref'], pl.get('cell', '')
            key = '%d %s' % (ref, cell)
            if ref in placed and placed[ref][0].casefold() == cell.casefold():
                entries[key] = {'ref': ref, 'cell': placed[ref][0], 'position': placed[ref][1], 'from': 'placed',
                                'master': MASTERS[game]}
            elif (str(pl.get('object', '')).casefold(), cell.casefold()) in moved:
                entries[key] = {'ref': ref, 'cell': cell, 'from': 'PositionCell', 'master': MASTERS[game],
                                'position': moved[(str(pl['object']).casefold(), cell.casefold())]}
            else:
                missing.append('%s:%d ref %d in "%s": the master places it in %s, and nothing moves it there' % (
                    f, no, ref, cell, '"%s"' % placed[ref][0] if ref in placed else 'no cell'))
    return rows, entries, game_data, missing


def expected(entry, offsets):
    o = offsets.get(entry['cell'].casefold(), [0, 0, 0])
    return [(entry['position'][k] - o[k]) * SCALE for k in range(3)]


def off_rule(rows, entries, offsets):
    out = []
    for f, no, pl in rows:
        e = entries.get('%d %s' % (pl['ref'], pl.get('cell', '')))
        if e is None:
            out.append('%s:%d ref %d: not in %s' % (f, no, pl['ref'], OUT.name))
            continue
        want = expected(e, offsets)
        if any(abs(pl['local'][k] - want[k]) > TOLERANCE for k in range(3)):
            out.append('%s:%d ref %d "%s": local %s, the rule %s' % (
                f, no, pl['ref'], e['cell'], ' '.join(str(v) for v in pl['local']),
                ' '.join('%.1f' % v for v in want)))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data-files', type=Path, required=True, help='the folder that holds the masters')
    ap.add_argument('--write', action='store_true', help='write %s' % OUT.relative_to(ROOT).as_posix())
    ap.add_argument('--check', action='store_true', help='print every row off the rule; exit 1 on one')
    args = ap.parse_args()
    rows, entries, game_data, missing = collect(args.data_files)
    for m in missing:
        print('NO PLACE', m)
    if args.write:
        doc = {'about': 'The reference of every interior place row of tests/macros that names a ref and a local, '
                        'read from the masters by tools/place_refs.py: its position where the master places it, or '
                        'where a PositionCell moves it into the row\'s room. An interior row\'s local is this '
                        'position less its room\'s recentre, divided by 4 (tests/test_macro_library.py).',
               'format': 'AmiWind place refs 1', 'game_data': game_data,
               'generator': 'tools/place_refs.py --data-files DIR --write',
               'refs': [entries[k] for k in sorted(entries, key=lambda k: (int(k.split()[0]), k))]}
        OUT.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
        print('wrote %s: %d references of %d rows' % (OUT.relative_to(ROOT).as_posix(), len(entries), len(rows)))
    bad = off_rule(rows, entries, room_offsets())
    for b in bad:
        print('OFF THE RULE', b)
    if args.check:
        print('%d interior rows: %d off the rule, %d without a place' % (len(rows), len(bad), len(missing)))
        return 1 if bad or missing else 0
    return 1 if missing else 0


if __name__ == '__main__':
    sys.exit(main())
