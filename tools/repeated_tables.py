#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""A table the engine holds more than once: a run of 512 or more equal bytes in the code and data of two compiled units,
and the check that refuses it (ENGINE-STATIC-BUFFER-AUDIT-75).

A table written in a header, or inside an inline function of one, is compiled into every unit that uses it, with every
text in it, and the Amiga linker merges neither. The maps' names and titles and the towns' rows lay in the engine up to
eleven times that way, 246,760 bytes of the program, and the program stays in memory while the game runs. They are in one
unit now (engine/aga/src/aw_maps.c); aw_maps.h says how a header offers such a table to the engine and to a native test.

A table's numbers and the texts it points to are equal byte by byte wherever a unit holds them; two units' code differs in
its own addresses. A header's function long enough to be refused is the same waste (the longest there is, 462 bytes, was
under the limit when it was set; the skill names two units spell out are 271). Runs of a few repeated values (cleared or
filled data) are not counted.

Usage (OBJDIR: engine/aga/obj after the build; --sdk DIR or --objcopy FILE when m68k-amigaos-objcopy is not on PATH):
  repeated_tables.py OBJDIR [--limit BYTES] [--report OUT.json]
Exit: 0 passed, 1 refused, 2 the objects could not be read (never a pass).
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from build_scratch import scratch_dir

LIMIT = 512
BLOCK = 64          # the looked-up piece: a run of LIMIT bytes holds whole blocks of the first unit wherever it starts
VARIETY = 8         # a block of fewer different bytes is filling, not a table
TEXT = re.compile(rb'[\x20-\x7e]{3,}(?=\x00)')


def read_objects(objdir, objcopy='m68k-amigaos-objcopy', src=None):
    """[(unit, its code and constants, its data)] of every object under OBJDIR. Raises when there is none, objcopy
    fails or most of them read as empty: an unread build is never a passing one."""
    from static_memory import unit_of
    objdir = Path(objdir)
    src = Path(src) if src else objdir.parent / 'src'
    objects = sorted(objdir.rglob('*.o'))
    if not objects:
        raise ValueError(f'no object files under {objdir}')
    found = []
    with scratch_dir(prefix='repeated-tables-', keep_on_failure=False) as tmp:
        for obj in objects:
            parts = []
            for section in ('.text', '.data'):
                piece = tmp / 'section'
                piece.write_bytes(b'')
                result = subprocess.run([str(objcopy), '-O', 'binary', '-j', section, str(obj), str(piece)],
                                        capture_output=True, text=True)
                if result.returncode:
                    raise ValueError(f'{objcopy} failed on {obj.name} ({result.returncode}): {result.stderr.strip()[:300]}')
                parts.append(piece.read_bytes() if piece.is_file() else b'')
            found.append((unit_of(obj, objdir, src), *parts))
    if sum(1 for _unit, text, data in found if text or data) * 2 < len(objects):
        raise ValueError(f'most of the {len(objects)} objects under {objdir} read as empty')
    return found


def runs(units, limit=LIMIT):
    """Every run of LIMIT or more equal bytes a unit shares with an earlier one: {'first', 'unit', 'bytes', 'texts'}, the
    texts in it at most three. UNITS as read_objects gives them."""
    index, sections, out = {}, [], []
    for unit, *parts in units:
        for data in parts:
            at, end = 0, len(data) - BLOCK
            while at <= end:
                piece = data[at:at + BLOCK]
                hit = index.get(piece)
                if hit is None:
                    at += 1
                    continue
                other_unit, other = sections[hit[0]]
                a, b = hit[1], at
                while a and b and other[a - 1] == data[b - 1]:
                    a, b = a - 1, b - 1
                size = 0
                while a + size < len(other) and b + size < len(data) and other[a + size] == data[b + size]:
                    size += 1
                if size >= limit:
                    out.append({'first': other_unit, 'unit': unit, 'bytes': size,
                                'texts': [t.decode('ascii') for t in TEXT.findall(data[b:b + size])[:3]]})
                at = max(at + 1, b + size - BLOCK + 1)
        for data in parts:
            sections.append((unit, data))
            for at in range(0, len(data) - BLOCK + 1, BLOCK):
                piece = data[at:at + BLOCK]
                if len(set(piece)) >= VARIETY:
                    index.setdefault(piece, (len(sections) - 1, at))
    return out


def check(units, limit=LIMIT):
    """{'passed', 'limit', 'repeated': bytes held too often, 'runs', 'messages'} for the units of one build."""
    found = runs(units, limit)
    by_first = {}
    for run in found:
        by_first.setdefault(run['first'], []).append(run)
    messages = []
    for first, group in sorted(by_first.items()):
        others = sorted({r['unit'] for r in group})
        longest = max(group, key=lambda r: r['bytes'])
        named = ', '.join('"%s"' % t for t in longest['texts'])
        messages.append(
            f"REPEATED {sum(r['bytes'] for r in group):,} bytes: {', '.join(others)} hold{'s' if len(others) == 1 else ''} "
            f"the same table as {first} (up to {longest['bytes']:,} bytes in one piece{': ' + named if named else ''}). A "
            f"table in a header is compiled into every unit that uses it: keep it in one unit and declare it in the "
            f"header (engine/aga/src/aw_maps.h shows how)")
    return {'passed': not found, 'limit': limit, 'repeated': sum(r['bytes'] for r in found), 'runs': found,
            'messages': messages}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('objdir', type=Path)
    parser.add_argument('--objcopy', help='the m68k objcopy (default: m68k-amigaos-objcopy under --sdk, else on PATH)')
    parser.add_argument('--sdk', type=Path, help='the cross SDK folder (its bin/m68k-amigaos-objcopy)')
    parser.add_argument('--src', type=Path)
    parser.add_argument('--limit', type=int, default=LIMIT)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args(argv)
    if args.limit < 2 * BLOCK:
        parser.error(f'--limit is at least {2 * BLOCK}: a shorter run can lie between the pieces looked up')
    objcopy = args.objcopy or (str(args.sdk / 'bin/m68k-amigaos-objcopy') if args.sdk else 'm68k-amigaos-objcopy')
    try:
        result = check(read_objects(args.objdir, objcopy, args.src), args.limit)
    except (OSError, ValueError) as error:
        print(f'repeated tables: could not be read: {error}', file=sys.stderr)
        return 2
    if args.report:
        args.report.write_text(json.dumps(result, indent=1) + '\n', encoding='utf-8', newline='\n')
    for line in result['messages']:
        print(line)
    print('repeated tables: ' + ('PASS' if result['passed'] else f"REFUSED, {result['repeated']:,} bytes too many"))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
