#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Fail when the compiled engine stores a float-to-integer conversion through a register the conversion overwrote.

The 68040 build converts a float to an integer (C's (int)x, (unsigned)x, (short)x, (char)x) by switching the FPU to
round toward zero around one FMOVE: it saves the FPCR in one data register, builds the new mode in a second one, moves
the value out and restores the FPCR:

    fmovel fpcr,dA ; moveq #16,dB ; orl dA,dB ; andiw #-33,dB ; fmovel dB,fpcr ; fmovel fp0,<dest> ; fmovel dA,fpcr

The compiler declares the two registers as scratch outputs without an early clobber, so when <dest> is memory it may
give one of them to the destination's own address (its base or index register). At the store that register holds the
FPCR value, and the converted value is written somewhere else; the field keeps its old value
(ENGINE-FLOAT-INT-STORE-CLOBBER-72: the magic look table's effect numbers all read 0 on the Amiga, and SetAtStart's
kept references all went to its first slot). The native test build cannot show it: x86 has no such sequence.

The check reads the disassembly of the linked engine (objdump -d) and reports every store of an FPU register to memory,
inside such a switch (after "fmovel fpcr,dA" and before "fmovel dA,fpcr"), whose address names a register written
since the FPCR was saved. Every hit fails the build: the code is rewritten so the conversion lands in a register (a
whole-number parse, or a small function returning the converted value) and the check passes.

Usage:
  check_fpcr_store_clobber.py --binary B [--objdump PATH] [--report OUT.json]
  check_fpcr_store_clobber.py --disassembly D ...      (pre-made objdump -d output)
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

INSTRUCTION = re.compile(r'^\s*([0-9a-f]+):\s+(?:[0-9a-f]{4} ?)+\s+(\S+)\s*(.*)$')
FUNCTION = re.compile(r'^([0-9a-f]+) <([^>]+)>:\s*$')
REGISTER = re.compile(r'%?\b([ad][0-7])\b')
WINDOW = 12            # the switch is seven instructions; a longer run is not the conversion
READ_ONLY = ('cmp', 'tst', 'btst', 'pea', 'jsr', 'jmp', 'bra', 'bsr', 'ftst', 'fcmp')


def operands(text):
    """Top-level operands of an objdump operand field (commas inside parentheses stay)."""
    out, depth, current = [], 0, ''
    for char in text.strip():
        if char == '(':
            depth += 1
        elif char == ')':
            depth -= 1
        if char == ',' and depth == 0:
            out.append(current.strip())
            current = ''
        else:
            current += char
    if current.strip():
        out.append(current.strip())
    return out


def plain(op):
    """'d1' for a plain register operand ('d1' or '%d1'), else None."""
    op = op.lstrip('%')
    return op if re.fullmatch(r'[ad][0-7]', op) else None


def written(mnemonic, ops):
    """The register an instruction writes: its last operand when that is a plain register (compare, test, branch and
    call instructions write none)."""
    if not ops or mnemonic.startswith(READ_ONLY) or mnemonic.startswith('fb'):
        return None
    return plain(ops[-1])


def check(disassembly):
    """{'passed', 'hits': [{function, address, registers, instructions}], 'switches'}: every FPU store to memory inside an
    FPCR switch whose address names a register written in that switch."""
    hits, switches, function, window = [], 0, '?', None
    for line in disassembly.splitlines():
        m = FUNCTION.match(line)
        if m:
            function, window = m.group(2), None
            continue
        m = INSTRUCTION.match(line)
        if not m:
            continue
        address, mnemonic, text = m.group(1), m.group(2).lower(), m.group(3)
        ops = operands(text)
        if mnemonic == 'fmovel' and len(ops) == 2 and ops[0].lstrip('%') == 'fpcr' and plain(ops[1]):
            window = {'saved': plain(ops[1]), 'written': {plain(ops[1])}, 'lines': [line.strip()]}
            switches += 1
            continue
        if window is None:
            continue
        window['lines'].append(line.strip())
        if mnemonic == 'fmovel' and len(ops) == 2 and ops[1].lstrip('%') == 'fpcr' and plain(ops[0]) == window['saved']:
            window = None                      # the FPCR restored: the switch is over
            continue
        if mnemonic.startswith('fmove') and len(ops) == 2 and ops[0].lstrip('%').startswith('fp') and \
                ops[0].lstrip('%') not in ('fpcr', 'fpsr', 'fpiar') and '@' in ops[1]:
            used = set(REGISTER.findall(ops[1])) & window['written']
            if used:
                hits.append({'function': function, 'address': address, 'registers': sorted(used),
                             'instructions': list(window['lines'])})
            continue
        reg = written(mnemonic, ops)
        if reg:
            window['written'].add(reg)
        if len(window['lines']) > WINDOW:
            window = None
    return {'passed': not hits, 'hits': hits, 'switches': switches}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument('--binary', type=Path)
    src.add_argument('--disassembly', type=Path)
    p.add_argument('--objdump', default='m68k-amigaos-objdump')
    p.add_argument('--report', type=Path)
    args = p.parse_args(argv)
    if args.binary:
        disassembly = subprocess.run([args.objdump, '-d', '-m', 'm68k:68040', str(args.binary)],
                                     check=True, capture_output=True, text=True).stdout
    else:
        disassembly = args.disassembly.read_text(encoding='utf-8', errors='replace')
    result = check(disassembly)
    if args.report:
        args.report.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8', newline='\n')
    print('FPCR switches (float-to-integer conversions) in the code: %d; stores through a clobbered register: %d'
          % (result['switches'], len(result['hits'])))
    for hit in result['hits']:
        print('FAIL %s at %s: the store names %s, overwritten by the conversion' % (hit['function'], hit['address'],
                                                                                    ','.join(hit['registers'])))
        for text in hit['instructions']:
            print('    ' + text)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
