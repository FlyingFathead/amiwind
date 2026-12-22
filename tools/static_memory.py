#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The engine's static memory: every .bss and .data reservation of 4 KiB or more in the compiled objects, and the check
that refuses a new or grown one the baseline does not give a reason for (ENGINE-STATIC-BUFFER-AUDIT-75).

Static memory is held for the whole game and taken before the game heap is sized: the heap and the model cache are
sized from the Fast RAM left after it (docs/REAL_HARDWARE.md), so every static byte is a byte they never get. A buffer
needed only while a feature, a screen or a command runs is taken then (AW_TryMalloc, with its refusal handled) and
given back after; a table every frame reads stays static, with its reason in the baseline.

The list is read from the compiled engine objects (m68k-amigaos-nm -S on every .o of the build's object folder): the
unit (its source under engine/aga/), the symbol (a function's static, which GCC names name.N, is listed by its name),
the section and the bytes as the object holds them (the assembler's padding included).

The baseline (config/engine-static-memory.json) lists every such reservation of the default engine build (the c
profile for the 68040, 3D hands, the debug brightness menu on, no experiments) with its bytes and a one-line reason.
The check on that build fails when the objects hold a reservation of 4 KiB or more the baseline does not list, one
larger than its row, or a row without a reason. A reservation smaller than its row, or one that went, passes with a
note to lower or take out its row (write-baseline does it): until then a growth back up to the row's old size is not
seen. Any other build writes the same report without a verdict: the baseline describes the default build only.

The objects: `make fpu` of the default profile in engine/aga (tools/build_aga.py compile_engine, the c profile, which
leaves ENGINE_ASM empty and ENGINE_OPT o1) writes them under engine/aga/obj/; the engine build runs this check on that
folder after the FPU check.

Usage (OBJDIR: engine/aga/obj after the build; --sdk DIR or --nm FILE when m68k-amigaos-nm is not on PATH):
  static_memory.py report OBJDIR [--json OUT]
  static_memory.py check OBJDIR [--baseline FILE] [--report OUT.json]
  static_memory.py write-baseline OBJDIR --out FILE [--from FILE] [--commit SHA]
      (rows from the objects; each row keeps its reason from --from; a new row gets an empty reason, which the check
      refuses until one is written)
Exit: 0 passed (or a report), 1 refused, 2 the list could not be read (never a pass).
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / 'config/engine-static-memory.json'
THRESHOLD = 4096
SECTIONS = {'b': '.bss', 'B': '.bss', 'C': '.bss', 'd': '.data', 'D': '.data'}
LOCAL_SUFFIX = re.compile(r'\.\d+$')
NM_LINE = re.compile(r'^(?P<obj>.+?\.o):\s*(?P<value>[0-9]+)\s+(?P<size>[0-9]+)\s+(?P<kind>\S)\s+(?P<sym>\S+)\s*$')


def c_name(symbol):
    """The C name of an object symbol: the Amiga ABI's leading underscore off, a function static's .N off."""
    name = symbol[1:] if symbol.startswith('_') else symbol
    return LOCAL_SUFFIX.sub('', name)


def unit_of(obj, objdir, src):
    """The source an object was made from, as 'src/<path>' under engine/aga/ (.c, else .s); else the object's path."""
    rel = Path(obj).resolve().relative_to(Path(objdir).resolve()).with_suffix('')
    for ext in ('.c', '.s'):
        if (Path(src) / (rel.as_posix() + ext)).is_file():
            return 'src/' + rel.as_posix() + ext
    return 'obj/' + rel.as_posix() + '.o'


def parse_nm(text):
    """(object, symbol, kind, bytes) of every sized symbol in nm -A -S --size-sort -t d output. An Amiga hunk object
    carries no symbol sizes: nm gives each symbol the distance to the next one in its section (to the section's end
    for the last), so a size holds the padding after it."""
    rows = []
    for line in text.splitlines():
        m = NM_LINE.match(line)
        if m:
            rows.append((m['obj'], m['sym'], m['kind'], int(m['size'], 10)))
    return rows


def read_objects(objdir, nm='m68k-amigaos-nm', src=None):
    """Every data and bss symbol of the objects under OBJDIR: (unit, name, section, bytes). Raises when the folder
    holds no object or nm fails: an unread build is never a passing one."""
    objdir = Path(objdir)
    src = Path(src) if src else objdir.parent / 'src'
    objects = sorted(objdir.rglob('*.o'))
    if not objects:
        raise ValueError(f'no object files under {objdir}')
    found = []
    for start in range(0, len(objects), 200):
        chunk = objects[start:start + 200]
        result = subprocess.run([str(nm), '-A', '-S', '--size-sort', '-t', 'd', *map(str, chunk)],
                                capture_output=True, text=True)
        if result.returncode:
            raise ValueError(f'{nm} failed ({result.returncode}): {result.stderr.strip()[:400]}')
        found.extend(parse_nm(result.stdout))
    read = {obj for obj, _sym, _kind, _size in found}
    if len(read) * 2 < len(objects):
        raise ValueError(f'nm listed sized symbols for {len(read)} of {len(objects)} objects under {objdir}')
    return [(unit_of(obj, objdir, src), c_name(sym), SECTIONS[kind], size)
            for obj, sym, kind, size in found if kind in SECTIONS]


def reservations(symbols, threshold=THRESHOLD):
    """The rows of THRESHOLD bytes or more, in a stable order, and the section totals of all symbols."""
    rows = [{'unit': u, 'symbol': s, 'section': sec, 'bytes': n} for u, s, sec, n in symbols if n >= threshold]
    rows.sort(key=lambda r: (r['unit'], r['symbol'], r['section'], -r['bytes']))
    totals = {'.bss': 0, '.data': 0}
    for _u, _s, sec, n in symbols:
        totals[sec] += n
    return rows, totals


def _groups(rows):
    out = {}
    for row in rows:
        out.setdefault((row['unit'], row['symbol'], row['section']), []).append(row)
    for key in out:
        out[key].sort(key=lambda r: -r['bytes'])
    return out


def compare(rows, baseline_rows):
    """The problems of ROWS (from the objects) against the baseline's rows: new, grown, smaller, gone, no reason.
    Rows with the same unit, name and section (two function statics of one name) are paired largest first."""
    problems = []
    built, kept = _groups(rows), _groups(baseline_rows)
    for key in sorted(set(built) | set(kept)):
        now, was = built.get(key, []), kept.get(key, [])
        for i in range(max(len(now), len(was))):
            row = now[i] if i < len(now) else None
            base = was[i] if i < len(was) else None
            unit, symbol, section = key
            if base is None:
                problems.append({'kind': 'new', 'unit': unit, 'symbol': symbol, 'section': section,
                                 'bytes': row['bytes'], 'baseline': None})
                continue
            if not str(base.get('reason') or '').strip():
                problems.append({'kind': 'no reason', 'unit': unit, 'symbol': symbol, 'section': section,
                                 'bytes': row['bytes'] if row else None, 'baseline': base['bytes']})
            if row is None:
                problems.append({'kind': 'gone', 'unit': unit, 'symbol': symbol, 'section': section,
                                 'bytes': None, 'baseline': base['bytes']})
            elif row['bytes'] > base['bytes']:
                problems.append({'kind': 'grown', 'unit': unit, 'symbol': symbol, 'section': section,
                                 'bytes': row['bytes'], 'baseline': base['bytes']})
            elif row['bytes'] < base['bytes']:
                problems.append({'kind': 'smaller', 'unit': unit, 'symbol': symbol, 'section': section,
                                 'bytes': row['bytes'], 'baseline': base['bytes']})
    return problems


def describe(problem, threshold=THRESHOLD):
    p = problem
    where = f"{p['unit']} {p['symbol']} ({p['section']})"
    if p['kind'] == 'new':
        return (f"NEW {where}: {p['bytes']:,} bytes of static memory the baseline does not list. Take it when it is "
                f"needed (AW_TryMalloc, its refusal handled) and give it back after, or add its row with a one-line "
                f"reason to config/engine-static-memory.json")
    if p['kind'] == 'grown':
        return (f"GROWN {where}: {p['bytes']:,} bytes, the baseline holds {p['baseline']:,}. Keep it at its size, or "
                f"write the new size and the reason for the growth into its row")
    if p['kind'] == 'smaller':
        return (f"SMALLER {where}: {p['bytes']:,} bytes, the baseline holds {p['baseline']:,}: passes; write "
                f"{p['bytes']} into its row")
    if p['kind'] == 'gone':
        return (f"GONE {where}: the baseline holds {p['baseline']:,} bytes, the objects hold none of "
                f"{threshold:,} or more: passes; take its row out")
    return f"NO REASON {where}: its baseline row ({p['baseline']:,} bytes) has no reason"


def load_baseline(path):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if data.get('schema') != 1 or not isinstance(data.get('rows'), list):
        raise ValueError(f'{path}: not a schema 1 static memory baseline')
    for row in data['rows']:
        if set(row) != {'unit', 'symbol', 'section', 'bytes', 'reason'}:
            raise ValueError(f'{path}: a row needs exactly unit, symbol, section, bytes, reason: {row}')
    return data


PASSING = ('smaller', 'gone')    # less static memory than the row holds: never refused, the row is lowered after


def check(rows, baseline, judged=True):
    """The verdict on ROWS against BASELINE (its loaded dict): {'passed', 'judged', 'problems', 'notes', 'messages'}.
    Problems (new, grown, no reason) refuse; notes (smaller, gone) pass. Not JUDGED (a build the baseline does not
    describe): both are listed and passed is None."""
    threshold = int(baseline.get('threshold', THRESHOLD))
    found = compare([r for r in rows if r['bytes'] >= threshold], baseline['rows'])
    problems = [p for p in found if p['kind'] not in PASSING]
    notes = [p for p in found if p['kind'] in PASSING]
    return {'passed': (not problems) if judged else None, 'judged': bool(judged), 'threshold': threshold,
            'problems': problems, 'notes': notes,
            'messages': [describe(p, threshold) for p in problems + notes]}


def write_baseline(rows, out, previous=None, commit=None, threshold=THRESHOLD):
    reasons = {}
    if previous:
        for key, group in _groups(previous['rows']).items():
            reasons[key] = [r['reason'] for r in group]
    data = {
        'schema': 1,
        'about': ('Every .bss and .data reservation of the default engine build (the c profile for the 68040) of '
                  f'{threshold} bytes or more, read from its objects with m68k-amigaos-nm -S by tools/static_memory.py, '
                  'each with a one-line reason. The engine build refuses a new one, a grown one and a row without a '
                  'reason; a shrunk or gone one passes, and write-baseline lowers or takes out its row '
                  '(ENGINE-STATIC-BUFFER-AUDIT-75).'),
        'threshold': threshold,
        'measured_at': commit or '',
        'rows': [],
    }
    for key, group in _groups(rows).items():
        kept = reasons.get(key, [])
        for i, row in enumerate(group):
            data['rows'].append(dict(row, reason=kept[i] if i < len(kept) else ''))
    data['rows'].sort(key=lambda r: (r['unit'], r['symbol'], r['section'], -r['bytes']))
    Path(out).write_text(json.dumps(data, indent=1) + '\n', encoding='utf-8', newline='\n')
    return data


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('action', choices=('report', 'check', 'write-baseline'))
    parser.add_argument('objdir', type=Path)
    parser.add_argument('--nm', help='the m68k nm (default: m68k-amigaos-nm under --sdk, else on PATH)')
    parser.add_argument('--sdk', type=Path, help='the cross SDK folder (its bin/m68k-amigaos-nm)')
    parser.add_argument('--src', type=Path)
    parser.add_argument('--baseline', type=Path, default=BASELINE)
    parser.add_argument('--json', '--report', dest='report', type=Path)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--from', dest='previous', type=Path)
    parser.add_argument('--commit')
    args = parser.parse_args(argv)
    if not args.nm:
        args.nm = str(args.sdk / 'bin/m68k-amigaos-nm') if args.sdk else 'm68k-amigaos-nm'
    try:
        rows, totals = reservations(read_objects(args.objdir, args.nm, args.src))
        if args.action == 'write-baseline':
            if not args.out:
                parser.error('write-baseline needs --out')
            data = write_baseline(rows, args.out, load_baseline(args.previous) if args.previous else None, args.commit)
            empty = sum(1 for r in data['rows'] if not r['reason'])
            print(f"{args.out}: {len(data['rows'])} rows, {empty} without a reason")
            return 0
        result = {'rows': rows, 'totals': totals}
        if args.action == 'check':
            result.update(check(rows, load_baseline(args.baseline)))
    except (OSError, ValueError) as error:
        print(f'static memory: could not be read: {error}', file=sys.stderr)
        return 2
    if args.report:
        args.report.write_text(json.dumps(result, indent=1) + '\n', encoding='utf-8', newline='\n')
    print(f"static memory: .bss {totals['.bss']:,} bytes, .data {totals['.data']:,} bytes; "
          f"{len(rows)} reservations of {THRESHOLD:,} bytes or more")
    if args.action == 'report':
        for r in sorted(rows, key=lambda r: -r['bytes']):
            print(f"{r['bytes']:>9,} {r['section']:<6} {r['unit']} {r['symbol']}")
        return 0
    for line in result['messages']:
        print(line)
    print('static memory: ' + ('PASS' if result['passed'] else 'REFUSED, %d problem(s)' % len(result['problems'])) +
          (', %d row(s) to lower or take out' % len(result['notes']) if result['notes'] else ''))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
