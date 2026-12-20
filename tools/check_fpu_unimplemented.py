#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Fail when engine code can reach a 68040-unimplemented FPU instruction.

The 68040 executes only part of the 68881/68882 instruction set; the rest
(FSIN, FCOS, FSINCOS, FINT, FINTRZ, FMOVECR, FETOX, ... and every packed
decimal operand) take an F-line trap into an FPU support library, or crash a
machine without one (ENGINE-FPU-UNIMPL-31, ENGINE-FPSP-MISSING-31). The C
library the engine links contains such instructions, and the compiler can
route ordinary calls into them (a sin+cos pair becomes cexp).

Input: the linked engine and its linker map (the build writes
build/AmiQuakeGCC.map). The disassembly gives every instruction and every
reference to a function: a call, or the function address loaded into a
register for a later "jsr (aN)" (GCC does that for repeated calls), i.e. any
PC-relative operand, or absolute operand relocated against .text (objdump
-r; data and bss addresses overlap code addresses), equal to a function start; the map gives function start addresses
and the input object of each (static functions count as part of the
preceding global in the same object). A function is "bad" if it contains an
unimplemented instruction or references a bad function. Edges listed in the allowlist
(tools/fpu-unimplemented-allowlist.json: library function, the callers
allowed to use it, and why) are cut. The check fails if any engine function
(an input object outside the libraries) is bad, and names one call path.

--cpu 68060 checks the 68060's set instead (docs/68060.md; ENGINE-060-FSCC-41): the 68060
implements FINT and FINTRZ, but traps, besides the rest of the 68040's list and packed decimal
operands, FScc, FDBcc and FTRAPcc, FMOVEM.X with a dynamic register list, FMOVEM.L of several
control registers from an immediate, extended or packed immediate operands ("unimplemented
effective address"), and the integer instructions 64-bit MULS.L/MULU.L (Dh:Dl result), 64-bit
DIVS.L/DIVU.L (Dr:Dq dividend), MOVEP, CHK2, CMP2 and CAS2 (MC68060 User's Manual, sections
"Unimplemented Integer Instructions" and "Unimplemented Floating-Point Instructions"; the
68060 software package in the CPU library emulates them). Each trap site gets a kind (fpu,
fscc, fdbcc, ftrapcc, fmovem-dynamic, fmovem-control-immediate, fpu-immediate, mul64, div64,
movep, chk2, cmp2, cas2), counted per function in the report. MOVEP, CHK2, CMP2 and CAS2 are
counted but never fail the check: GCC does not emit them from C, so in compiled code they are
strings or tables that objdump decodes as instructions (a CR LF pair reads as MOVEP).

Data inside .text. This target keeps string literals and constant tables in .text, between the
functions, and objdump decodes every byte there as an instruction: the end of the text "FAILED",
"LED" and its NUL (4c45 4400), reads as a 64-bit DIVU.L (FPU-CHECK-STRING-AS-DIV64-73). Three
kinds of decoded bytes are data and never counted as an instruction:
- a switch's jump table: the words after "jmp %pc@(T,dN:w)", to the table's real end
  (FPU-CHECK-TABLE-OVERREAD-75). When the switch has its own bound check right before the jmp (GCC
  compares the index with N, branches to the default above it, then loads the table word: the forms
  table_length() reads), the table is exactly N + 1 words. Without one it runs, as before, up to its
  first case. Either way a word whose target cannot be a case ends the table and is never a case: a
  target outside the function that holds the jmp (its start to the next function start of the map), at
  an odd address, or into the table itself. Such a word is the code after the table; read as offsets,
  those words once pointed at text in another object, and the walk from that false case reached the
  text and counted it as code. A table whose words all point to cases inside its function is read as
  before, its cases walked;
- a relocated longword: a pointer in a constant table (ENGINE-FPU-DATA-DECODE-33);
- text that no code reaches. Both conditions must hold:
  (1) UNREACHED: no walk reaches the decoded instruction. A walk starts at every function start of
      the map, every case of a jump table and every target of a branch or call of reached code
      (bcc, bra, bsr, dbcc, fbcc, fdbcc, and jsr/jmp to a PC-relative address or to an absolute one
      relocated against .text), and follows the fall-through until rts, rtd, rte, rtr, jmp or an
      unconditional bra. An instruction that a start or target falls inside (objdump decoded
      across it) counts as reached, and so does everything after it.
  (2) TEXT: every byte of it is printable text closed by a NUL (bytes 0x20-0x7e, tab, line feed,
      carriage return, then 0x00) or a zero byte (empty strings, alignment), the NUL inside the run
      of unreached instructions it belongs to or the first byte of a run of zero bytes that objdump
      left out ("...") right after that run.
  Why both: reachability alone would also drop code that only a pointer outside .text reaches (a
  static function in a table in .data, whose relocation the .text disassembly does not show);
  text alone would drop reached code whose bytes are printable (DIVU.L d5,d0:d4 is "LED" and a
  NUL). With both, a real trap is dropped only if no branch, call or case reaches it AND its bytes
  are text: an F-line instruction (FScc, FDBcc, FTRAPcc, FMOVEM, FSIN, ...: first byte 0xf0-0xff)
  never is, and a 64-bit MULS.L/MULU.L/DIVS.L/DIVU.L only when d0 is its high register (that
  register's byte is then the NUL), every other byte of it is printable, and any operand bytes
  after that NUL are text closed by a NUL of their own.
The call graph is read from every decoded instruction as before (data included: a function
pointer in a constant table is a reference). The result lists every trap site dropped as text
(text_sites_dropped: function, site, kind and the text it is part of), counts the function
starts that objdump decoded across (function_starts_decoded_across: the instructions at such a
start were read misaligned until objdump fell back into step), and counts the jump tables read
(jump_tables: read, bounded by their bound check, ended by a word that cannot be a case).

Usage:
  check_fpu_unimplemented.py --binary B --map M [--cpu 68040|68060] [--objdump PATH] [--allowlist J] [--report OUT.json]
  check_fpu_unimplemented.py --disassembly D --map M ...   (pre-made objdump -d -r output)
"""
import argparse
import json
import re
import subprocess
import sys
from bisect import bisect_left, bisect_right
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOWLIST = ROOT / 'tools' / 'fpu-unimplemented-allowlist.json'
ALLOWLIST_68060 = ROOT / 'tools' / 'fpu-unimplemented-allowlist-68060.json'
# 68040 User's Manual, "Unimplemented floating-point instructions": emulated
# by the FPSP. Plus packed decimal operands (size .p) on any instruction.
UNIMPLEMENTED = frozenset('''facos fasin fatan fatanh fcos fcosh fetox fetoxm1 fgetexp fgetman
    fint fintrz flog10 flog2 flogn flognp1 fmod frem fscale fsin fsincos fsinh ftan ftanh
    ftentox ftwotox fmovecr'''.split())
IMPLEMENTED = frozenset('''fabs fadd fsadd fdadd fbeq fbne fbgt fbge fblt fble fbgl fbgle fbngle fbngl
    fbnle fbnlt fbnge fbngt fbsf fbst fbseq fbsne fbogt fboge fbolt fbole fbogl fbor fbun fbueq
    fbugt fbuge fbult fbule fbf fbt fcmp fdbcc fdiv fsdiv fddiv fmove fsmove fdmove fmovem fmul
    fsmul fdmul fneg fsneg fdneg fnop frestore fsave fscc fsgldiv fsglmul fsqrt fssqrt fdsqrt fsub
    fssub fdsub ftrapcc ftst fabs fsabs fdabs'''.split())
# The 68060 runs FINT and FINTRZ in hardware; the rest of the 68040's list traps on it too.
UNIMPLEMENTED_060 = UNIMPLEMENTED - {'fint', 'fintrz'}
CONDITIONS = frozenset(('f eq ogt oge olt ole ogl or un ueq ugt uge ult ule ne t sf seq gt ge lt le gl gle '
                        'ngle ngl nle nlt nge ngt sne st').split())
FP_SIZES = 'bwlsdxp'
# Trap kinds GCC never emits from C: in compiled objects they are decoded data.
DECODE_ONLY = frozenset(('movep', 'chk2', 'cmp2', 'cas2'))
CPUS = ('68040', '68060')
DATA_REGISTER = re.compile(r'^%?d[0-7]$')
INSTRUCTION = re.compile(r'^\s*([0-9a-f]+):\s+(?:[0-9a-f]{4} )+\s*(\S+)\s*(.*)$')
ABSOLUTE = re.compile(r'(?<![#\w@(])0x([0-9a-f]+)|(?:^|\s)([0-9a-f]{3,8})(?= <)')
PCREL = re.compile(r'%pc@\(0x([0-9a-f]+)\)')
RELOC = re.compile(r'^\s*([0-9a-f]+):\s+RELOC\S*\s+(\S+)')
RAW_WORDS = re.compile(r'^\s*([0-9a-f]+):\s+((?:[0-9a-f]{4} ?)+)\s')
JUMP_TABLE = re.compile(r'%pc@\([^)]*,%?[ad][0-7]:[wl]\)')   # jmp %pc@(0x...,d0:w): a switch's table follows
# A switch's own bound check, read back from its jmp (operands without %): the table load "movew %pc@(T,rI:l:2),rZ"
# right before "jmp %pc@(T,rZ:w)", and before it the unsigned branch to the default and its compare.
JUMP_INDEX = re.compile(r'^pc@\((?:0x)?([0-9a-f]+)[^,)]*,([ad][0-7]):w\)$')
TABLE_LOAD = re.compile(r'^pc@\((?:0x)?([0-9a-f]+)[^,)]*,([ad][0-7]):l:2\),([ad][0-7])$')
COMPARE = re.compile(r'^cmp[ia]?[bwl]$')
BRANCH_HIGHER = re.compile(r'^bhi[swl]?$')      # cmp #N,index; bhi default: index > N (unsigned)
BRANCH_CARRY = re.compile(r'^bcs[swl]?$')       # moveq #N,dX; cmp index,dX; bcs default: index > N (unsigned)
CONDITIONAL = re.compile(r'^b(?:hi|ls|cc|cs|ne|eq|vc|vs|pl|mi|ge|lt|gt|le)[swl]?$')   # leaves the flags as they are
MAP_SYMBOL = re.compile(r'^\s+0x([0-9a-f]+)\s+([A-Za-z_.$][\w.$]*)\s*$')
MAP_SECTION = re.compile(r'^ \.text\s+0x([0-9a-f]+)\s+0x([0-9a-f]+)\s+(\S+)')
# The bytes objdump printed on a line: an instruction ("ADDR:\tWORDS\tMNEMONIC ..."), a table word, or the
# continuation of a long instruction ("ADDR:\tWORDS", no mnemonic). "\t..." stands for a run of zero bytes.
WORDS = re.compile(r'^\s*([0-9a-f]+):\t((?:[0-9a-f]{4} ?)+)(\s*\t)?')
ZERO_RUN = re.compile(r'^\s*\.\.\.\s*$')
# Control flow, for the reachability walk (objdump's MIT spelling with the size suffix it prints)
BRANCH = re.compile(r'^(?:b(?:ra|sr|hi|ls|cc|cs|ne|eq|vc|vs|pl|mi|ge|lt|gt|le)[swl]?|j(?:ra|bra|bsr|cc)'
                    r'|db(?:t|f|ra|hi|ls|cc|cs|ne|eq|vc|vs|pl|mi|ge|lt|gt|le)|fdb[a-z]+|fb[a-z]+)$')
ENDS_FLOW = frozenset(('rts', 'rtd', 'rte', 'rtr', 'jmp', 'bra', 'bras', 'braw', 'bral', 'jra', 'jbra'))
TARGET = re.compile(r'^(?:0x)?([0-9a-f]+)(?:\s*<[^>]*>)?$')            # "0x1cb" (linked), "f74 <_f+0x5e>" (object)
PC_TARGET = re.compile(r'^%pc@\((?:0x)?([0-9a-f]+)(?:\s*<[^>]*>)?\)$')  # jsr %pc@(0x10c): no index register
# Text: printable ASCII, tab, line feed, carriage return (closed by a NUL to count, see the docstring)
TEXT_BYTES = bytes(1 if 0x20 <= b < 0x7f or b in (0x09, 0x0a, 0x0d) else 0 for b in range(256))


def unimplemented(mnemonic):
    """True for a 68040-unimplemented FPU mnemonic (objdump spelling, size suffix optional)."""
    m = mnemonic.lower()
    if not m.startswith('f'):
        return False
    if m in UNIMPLEMENTED:
        return True
    base, size = m[:-1], m[-1:]
    if size in 'bwlsdxp' and (base in UNIMPLEMENTED or base in IMPLEMENTED):
        return base in UNIMPLEMENTED or size == 'p'
    return False


def allowlist_path(cpu='68040'):
    """The allowlist of CPU: the 68040's, or the 68060-targeted build's."""
    return ALLOWLIST_68060 if cpu == '68060' else ALLOWLIST


def operands_of(text):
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


def trap_kind(mnemonic, operands='', cpu='68040'):
    """The kind of trap this instruction takes on CPU, or None (it runs in hardware)."""
    m = mnemonic.lower()
    if cpu == '68040':
        return 'fpu' if unimplemented(m) else None
    if cpu != '68060':
        raise ValueError('cpu must be one of %s' % (CPUS,))
    if m.startswith('f'):
        if m.startswith('fmovem'):
            ops = operands_of(operands)
            if any(DATA_REGISTER.match(op) for op in ops):
                return 'fmovem-dynamic'
            if any(op.startswith('#') for op in ops) and any('/' in op and 'fp' in op for op in ops):
                return 'fmovem-control-immediate'
            return None
        for prefix, kind in (('fdb', 'fdbcc'), ('ftrap', 'ftrapcc'), ('fs', 'fscc')):
            if m.startswith(prefix):
                rest = m[len(prefix):]
                if rest in CONDITIONS or (kind == 'ftrapcc' and rest[:-1] in CONDITIONS and rest[-1:] in 'wl'):
                    return kind
        base, size = (m[:-1], m[-1:]) if m[-1:] in FP_SIZES else (m, '')
        known = base in IMPLEMENTED or base in UNIMPLEMENTED
        if m in UNIMPLEMENTED_060 or base in UNIMPLEMENTED_060 or (size == 'p' and known):
            return 'fpu'
        if size == 'x' and known and any(op.startswith('#') for op in operands_of(operands)):
            return 'fpu-immediate'
        return None
    if m in ('mulsl', 'mulul') and len(operands_of(operands)) == 3:
        return 'mul64'      # objdump: "mulsl <ea>,dh,dl" is the 64-bit product; "mulsl <ea>,dl" 32-bit
    if m in ('divsl', 'divul') and len(operands_of(operands)) == 3:
        return 'div64'      # "divsl <ea>,dr,dq": 64-bit dividend; divsll/divull are 32-bit
    for kind in ('movep', 'chk2', 'cmp2', 'cas2'):
        if m.startswith(kind) and m[len(kind):] in ('', 'b', 'w', 'l'):
            return kind
    return None


def read_map(text):
    """[(start, name, object)] for every .text section and global in it, sorted."""
    sections, symbols = [], []
    current = None
    for line in text.splitlines():
        m = MAP_SECTION.match(line)
        if m:
            start, size = int(m.group(1), 16), int(m.group(2), 16)
            current = (start, start + size, m.group(3))
            if size:
                sections.append(current)
            continue
        if line.startswith(' .') or line.startswith('.'):
            current = None
            continue
        m = MAP_SYMBOL.match(line)
        if m and current and current[0] <= int(m.group(1), 16) < current[1]:
            symbols.append((int(m.group(1), 16), m.group(2), current[2]))
    functions = []
    for start, end, obj in sections:
        inside = sorted(s for s in symbols if start <= s[0] < end)
        if not inside or inside[0][0] != start:
            inside.insert(0, (start, '%s@%x' % (Path(obj).name, start), obj))
        functions.extend(inside)
    functions.sort()
    return functions


def is_library(obj):
    return '.a(' in obj or obj.endswith('.a') or '/lib/' in obj or obj.endswith('crt0.o')


def text_of(data):
    """A piece of text for a report: printable as it is, other bytes escaped, cut at 60 characters."""
    out = ''.join(chr(b) if 0x20 <= b < 0x7f else {0: '\\0', 9: '\\t', 10: '\\n', 13: '\\r'}.get(b, '\\x%02x' % b)
                  for b in data)
    return out if len(out) <= 60 else out[:57] + '...'


def reachable(rows, entries, text_targets):
    """(reached, across): reached is a bytearray, 1 for every row (address, size, mnemonic, operands, ...) that a
    walk from ENTRIES reaches along fall-through and the targets of branches and calls (the module docstring);
    across is the set of entries that fall inside a row (objdump decoded across them). TEXT_TARGETS: row index ->
    absolute operands relocated against .text (a jsr/jmp to an absolute address)."""
    n = len(rows)
    addresses = [row[0] for row in rows]
    reached = bytearray(n)
    flow = {}           # mnemonic -> (call: jsr/jmp, branch, ends the flow)
    across = set()
    stack = list(entries)
    while stack:
        entry = stack.pop()
        i = bisect_left(addresses, entry)
        if (i == n or addresses[i] != entry) and i > 0 and addresses[i - 1] + rows[i - 1][1] > entry:
            i -= 1      # inside the instruction objdump decoded across it: that one counts as reached too
            across.add(entry)
        while i < n and not reached[i]:
            reached[i] = 1
            mnemonic, operands = rows[i][2], rows[i][3]
            kind = flow.get(mnemonic)
            if kind is None:
                call = mnemonic in ('jsr', 'jmp')
                kind = flow[mnemonic] = (call, not call and bool(BRANCH.match(mnemonic)), mnemonic in ENDS_FLOW)
            if kind[0]:
                target = PC_TARGET.match(operands.strip())
                if target:
                    stack.append(int(target.group(1), 16))
                stack.extend(text_targets.get(i, ()))
            elif kind[1]:
                target = TARGET.match(operands.rsplit(',', 1)[-1].strip())     # "bnes 0x86", "dbf d0,0x1c4"
                if target:
                    stack.append(int(target.group(1), 16))
            if kind[2]:
                break
            i += 1
    return reached, across


def table_length(rows):
    """The number of words in the jump table after the jmp in ROWS[-1], from the switch's own bound check, or None
    when the rows before the jmp are not one of the forms GCC emits for it. Read backwards from the jmp:
      movew %pc@(T,rI:l:2),rZ      the table load (or moveaw), with the jmp's own T, into the jmp's index register;
      andil #255|#65535,rI         optional: the index zero-extended after a byte or word compare;
      clrl rI; moveb|movew X,rI    optional: the index reloaded from X (then X is what was compared);
      movel X,rI                   optional: the same, a long;
      bhi default  after  cmp #N,rI       (cmpi, cmpa: rI above N, unsigned, goes to the default), or
      bcs default  after  cmp rI,dX  after  moveq #N,dX  (N below rI, unsigned, goes to the default);
      other conditional branches may stand between the compare and the load: they leave its flags as they are.
    Either way the index runs from 0 to N: N + 1 words. Every row read must follow the one before it directly."""
    def adjacent(i):
        return i - 1 if i > 0 and rows[i - 1][0] + rows[i - 1][1] == rows[i][0] else None

    def ops(i):
        return operands_of(rows[i][3].replace('%', ''))

    def number(text):
        try:
            return int(text[1:], 0) if text.startswith('#') else None
        except ValueError:
            return None

    if len(rows) < 4:
        return None
    jump = JUMP_INDEX.match(rows[-1][3].replace('%', '').strip())
    i = adjacent(len(rows) - 1)
    if not jump or i is None or rows[i][2] not in ('movew', 'moveaw'):
        return None
    load = TABLE_LOAD.match(rows[i][3].replace('%', '').strip())
    if not load or load.group(1) != jump.group(1) or load.group(3) != jump.group(2):
        return None
    index = load.group(2)
    i = adjacent(i)
    while i is not None:
        mnemonic, o = rows[i][2], ops(i)
        if mnemonic == 'andil' and o in (['#255', index], ['#65535', index]):
            i = adjacent(i)
        elif mnemonic in ('moveb', 'movew') and len(o) == 2 and o[1] == index:
            j = adjacent(i)
            if j is None or rows[j][2] != 'clrl' or ops(j) != [index]:
                return None
            index, i = o[0], adjacent(j)
        elif mnemonic == 'movel' and len(o) == 2 and o[1] == index:
            index, i = o[0], adjacent(i)
        else:
            break
    branches = []
    while i is not None and CONDITIONAL.match(rows[i][2]):
        branches.append(rows[i][2])
        i = adjacent(i)
    compare = i
    if not branches or compare is None or not COMPARE.match(rows[compare][2]) or len(ops(compare)) != 2:
        return None
    left, right = ops(compare)
    bound = None
    if any(BRANCH_HIGHER.match(b) for b in branches) and right == index:
        bound = number(left)
    elif any(BRANCH_CARRY.match(b) for b in branches) and left == index and DATA_REGISTER.match(right):
        q = adjacent(compare)
        if q is not None and rows[q][2] == 'moveq' and len(ops(q)) == 2 and ops(q)[1] == right:
            bound = number(ops(q)[0])
    if bound is None or not 0 <= bound < 0x8000:
        return None
    return bound + 1


def analyse(disassembly, functions, cpu='68040', tables=None):
    """(sites, calls, notes): the trap sites of every function, without the data in .text (the module
    docstring); the references between functions; notes on that data rule (text_sites_dropped,
    function_starts_decoded_across, jump_tables). TABLES, a dict when given, gets every jump table read:
    its start -> dict(end, cases: each case past the table once, in table order, bound: the words its bound
    check allows or None, outside: the address of the word that ended it because it cannot be a case, or None)."""
    starts = [f[0] for f in functions]
    by_start = {f[0]: f[1] for f in functions}

    def owner(address):
        """The function whose start is the last one at or below ADDRESS."""
        if not starts or address < starts[0]:
            return None
        return functions[bisect_right(starts, address) - 1][1]

    sites, calls = {}, {}
    relocated = set()   # addresses of relocated longwords (pointers): data, never an opcode
    tabled = set()      # addresses inside a switch's jump table: data
    pending = None      # (function, absolute operands) waiting for their RELOC lines
    rows = []           # [address, size, mnemonic, operands, hex words]: every decoded instruction, in address order
    text_targets = {}   # row index -> absolute operands relocated against .text (a jsr/jmp to an absolute address)
    cases = set()       # the cases of every jump table
    zeros = {}          # start -> end of every run of zero bytes objdump left out ("\t...")
    last = None         # (row index, absolute operands) of the last instruction, for its RELOC lines
    open_row = False    # a continuation line belongs to the last row
    printed_end, zero_from = 0, None

    def refer(function, address):
        target = by_start.get(address)
        if target and target != function:
            calls.setdefault(function, set()).add(target)

    # A switch's jump table follows its "jmp %pc@(2,%dN:w)": 16-bit offsets from the table's start, which objdump
    # decodes as instructions (0xf210 0x159e reads as fgetexp). Its words are data, never code
    # (MW-CONSOLE-COMMANDS-62: host_call's table, v0.0.63), up to its real end (FPU-CHECK-TABLE-OVERREAD-75): the
    # N + 1 words its bound check allows (table_length), never past its first case, and never a word whose target
    # cannot be a case (outside the function that holds the jmp, odd, or into the table): that word is the code
    # after the table, and ends it.
    table = None        # [start, end, function's first address, next function's first address] of the table being read
    if tables is None:
        tables = {}

    def read_table(address, hexwords):
        """Read the table words of one line at ADDRESS; the number of words that were table words."""
        start, row = table[0], tables[table[0]]
        taken = 0
        for word in hexwords.split():
            at = address + 2 * taken
            if at >= table[1]:
                break
            value = int(word, 16)
            target = start + (value - 0x10000 if value & 0x8000 else value)
            if not table[2] <= target < table[3] or target & 1 or start <= target <= at:
                # never a case: outside the function, not an instruction address, or into the table itself
                table[1] = row['outside'] = at
                break
            if target > start:
                table[1] = min(table[1], target)
                cases.add(target)
                if target not in row['cases']:
                    row['cases'].append(target)
            taken += 1
        row['end'] = table[1]
        return taken

    for line in disassembly.splitlines():
        words = WORDS.match(line)
        if words:
            address, hexwords = int(words.group(1), 16), words.group(2)
            size = (len(hexwords) - hexwords.count(' ')) // 2
            if zero_from is not None and zero_from < address:
                zeros[zero_from] = address
            zero_from = None
            printed_end = address + size
        elif ZERO_RUN.match(line):
            zero_from = printed_end
            open_row = False
            continue
        raw = RAW_WORDS.match(line) if table is not None else None
        if raw:
            address = int(raw.group(1), 16)
            if address >= table[1] or not read_table(address, raw.group(2)):
                table = None    # the first word past the table: an instruction again
            else:
                tabled.add(address)
                open_row = False
                continue
        r = RELOC.match(line) if words is None else None
        if r:
            relocated.add(int(r.group(1), 16))
            # objdump -r: an absolute operand is a code address only when it
            # is relocated against .text (data and bss addresses overlap).
            if pending and r.group(2) == '.text':
                for address in pending[1]:
                    refer(pending[0], address)
                pending = None
            if last and r.group(2) == '.text':
                text_targets.setdefault(last[0], []).extend(last[1])
                last = None
            continue
        if words and words.group(3) is None:
            # The continuation of a long instruction: its bytes, never an instruction of its own.
            if open_row and rows and address == rows[-1][0] + rows[-1][1]:
                rows[-1][1] += size
                rows[-1][4] += ' ' + hexwords
            if INSTRUCTION.match(line):
                pending = None      # as before: a continuation line of two or more words ended the wait
            continue
        if words:       # objdump's layout: "ADDR:\tWORDS\tMNEMONIC OPERANDS"
            parts = line[words.end():].split(None, 1)
            if not parts:
                continue
            mnemonic, operands = parts[0], parts[1] if len(parts) > 1 else ''
            rows.append([address, size, mnemonic, operands, hexwords])
        else:           # any other layout: no bytes here, so its row never counts as text
            m = INSTRUCTION.match(line)
            if not m:
                continue
            address, mnemonic, operands = int(m.group(1), 16), m.group(2), m.group(3)
            rows.append([address, 2, mnemonic, operands, None])
        pending = None
        last = None
        open_row = bool(words)
        function = owner(address)
        if function is None:
            continue
        if mnemonic == 'jmp' and JUMP_TABLE.search(operands):
            following = bisect_right(starts, address)      # the next function start after the jmp's function
            length = table_length(rows)
            table_start = address + 4
            table = [table_start, table_start + 2 * length if length else table_start + 0x10000,
                     starts[following - 1], starts[following] if following < len(starts) else float('inf')]
            tables[table_start] = dict(end=table[1], cases=[], bound=length, outside=None)
        kind = trap_kind(mnemonic, operands, cpu)
        if kind:
            sites.setdefault(function, []).append((address, '%x %s %s' % (address, mnemonic, operands.strip()), kind))
        for value in PCREL.findall(operands):
            refer(function, int(value, 16))
        absolute = [int(a or b, 16) for a, b in ABSOLUTE.findall(PCREL.sub('', operands))]
        if absolute:
            pending = (function, absolute)
            if mnemonic in ('jsr', 'jmp'):
                last = (len(rows) - 1, absolute)
    # Constant tables sit in .text on this target; objdump decodes them as
    # instructions. A decoded opcode inside a relocated longword is a pointer
    # in such a table (e.g. 0x0003f2xx reads as fintrz), never code: real
    # instructions carry relocations only in their operands
    # (ENGINE-FPU-DATA-DECODE-33).
    data = lambda address: address in tabled or any(address - k in relocated for k in range(4))
    # Text that no code reaches (FPU-CHECK-STRING-AS-DIV64-73; the module docstring says why both conditions).
    reached, across = reachable(rows, starts + sorted(cases), text_targets)
    addresses = [row[0] for row in rows]
    regions = {}        # row index -> (first address, bytes, textual) of its run of unreached rows

    def joined(j, k):
        """Rows j and k (= j + 1) are one run of bytes: adjacent, or apart by a run of zero bytes."""
        end = rows[j][0] + rows[j][1]
        return rows[k][0] == end or zeros.get(end) == rows[k][0]

    def region(i):
        if i not in regions:
            lo = hi = i
            while lo > 0 and not reached[lo - 1] and joined(lo - 1, lo):
                lo -= 1
            while hi + 1 < len(rows) and not reached[hi + 1] and joined(hi, hi + 1):
                hi += 1
            parts = []
            for j in range(lo, hi + 1):
                if j > lo:
                    parts.append(bytes(rows[j][0] - rows[j - 1][0] - rows[j - 1][1]))     # a left-out zero run
                hexwords = rows[j][4]
                parts.append(bytes.fromhex(hexwords.replace(' ', '')) if hexwords else b'\xff' * rows[j][1])
            end = rows[hi][0] + rows[hi][1]
            if end in zeros:
                parts.append(bytes(zeros[end] - end))       # a left-out zero run right after: its first byte closes
            data = b''.join(parts)
            textual, closed = bytearray(len(data)), False
            for x in range(len(data) - 1, -1, -1):      # text closed by a NUL inside the run, and zero bytes
                b = data[x]
                if b == 0:
                    textual[x], closed = 1, True
                elif closed and TEXT_BYTES[b]:
                    textual[x] = 1
                else:
                    closed = False
            record = (rows[lo][0], data, textual)
            for j in range(lo, hi + 1):
                regions[j] = record
        return regions[i]

    def text(address):
        """The text this decoded instruction is part of, or None when it is code (reached, or not all text)."""
        i = bisect_left(addresses, address)
        if i == len(rows) or addresses[i] != address or reached[i]:
            return None
        start, data, textual = region(i)
        first, stop = address - start, address - start + rows[i][1]
        if not all(textual[first:stop]):
            return None
        while first > 0 and textual[first - 1] and data[first - 1]:
            first -= 1
        while stop < len(data) and data[stop - 1]:
            stop += 1
        return text_of(data[first:stop])

    kept, dropped = {}, []
    for f, rows_of_f in sites.items():
        for address, site, kind in rows_of_f:
            if data(address):
                continue
            string = text(address)
            if string is None:
                kept.setdefault(f, []).append((site, kind))
            else:
                dropped.append(dict(function=f, site=site, kind=kind, text=string))
    notes = dict(text_sites_dropped=dropped, function_starts_decoded_across=len(across & set(starts)),
                 jump_tables=dict(read=len(tables), bounded=sum(1 for t in tables.values() if t['bound']),
                                  ended_at_a_non_case_word=sum(1 for t in tables.values() if t['outside'] is not None)))
    return kept, calls, notes


def check(disassembly, map_text, allowlist, cpu='68040'):
    functions = read_map(map_text)
    objects = {name: obj for _, name, obj in functions}
    every, calls, notes = analyse(disassembly, functions, cpu)
    # Decoded data kinds are reported, never followed (DECODE_ONLY).
    sites = {f: [text for text, kind in rows if kind not in DECODE_ONLY] for f, rows in every.items()}
    sites = {f: rows for f, rows in sites.items() if rows}
    allowed = {}
    for row in allowlist.get('allowed', []):
        allowed[row['function']] = set(row['callers']) if row['callers'] != '*' else '*'
    cut = lambda caller, callee: callee in allowed and (allowed[callee] == '*' or caller in allowed[callee])
    callers = {}
    for caller, targets in calls.items():
        for callee in targets:
            if not cut(caller, callee):
                callers.setdefault(callee, set()).add(caller)
    # Reverse breadth-first search from every function with an unimplemented
    # instruction; next[] remembers one step of a path towards it.
    nxt, queue = {}, deque()
    for function in sites:
        nxt[function] = None
        queue.append(function)
    while queue:
        callee = queue.popleft()
        for caller in callers.get(callee, ()):
            if caller not in nxt:
                nxt[caller] = callee
                queue.append(caller)

    def path(function):
        out = [function]
        while nxt[out[-1]] is not None:
            out.append(nxt[out[-1]])
        return out

    failures = [dict(function=f, object=objects.get(f, '?'), path=path(f),
                     instructions=sites.get(path(f)[-1], [])[:3])
                for f in sorted(nxt) if not is_library(objects.get(f, ''))]
    used = {callee for caller, targets in calls.items() for callee in targets if cut(caller, callee)}
    unused = sorted(set(allowed) - used)
    total = sum(len(v) for v in sites.values())
    result = dict(passed=not failures, unimplemented_instructions=total,
                  functions_with_unimplemented={f: dict(object=objects.get(f, '?'), count=len(v))
                                                for f, v in sorted(sites.items())},
                  engine_failures=failures, allowlist_unused=unused, **notes)
    if cpu != '68040':
        kinds = {}
        for rows in every.values():
            for _, kind in rows:
                kinds[kind] = kinds.get(kind, 0) + 1
        result.update(cpu=cpu, trap_kinds=dict(sorted(kinds.items())), decoded_data_kinds=sorted(DECODE_ONLY),
                      functions_by_kind={
                          f: dict(object=objects.get(f, '?'), engine=not is_library(objects.get(f, '')),
                                  kinds={k: sum(1 for _, kk in rows if kk == k) for k in sorted({kk for _, kk in rows})},
                                  first=[text for text, _ in rows[:3]])
                          for f, rows in sorted(every.items())})
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument('--binary', type=Path)
    src.add_argument('--disassembly', type=Path)
    p.add_argument('--map', type=Path, required=True)
    p.add_argument('--cpu', choices=CPUS, default='68040',
                   help="whose unimplemented set to check: 68040 (default) or 68060 (docs/68060.md)")
    p.add_argument('--objdump', default='m68k-amigaos-objdump')
    p.add_argument('--allowlist', type=Path, default=None,
                   help='default: tools/fpu-unimplemented-allowlist.json, with --cpu 68060 tools/fpu-unimplemented-allowlist-68060.json')
    p.add_argument('--report', type=Path)
    args = p.parse_args(argv)
    if args.binary:
        disassembly = subprocess.run([args.objdump, '-d', '-r', '-m', 'm68k:68040', str(args.binary)],
                                     check=True, capture_output=True, text=True).stdout
    else:
        disassembly = args.disassembly.read_text(encoding='utf-8', errors='replace')
    allowlist = json.loads((args.allowlist or allowlist_path(args.cpu)).read_text(encoding='utf-8'))
    result = check(disassembly, args.map.read_text(encoding='utf-8', errors='replace'), allowlist, args.cpu)
    if args.report:
        args.report.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8', newline='\n')
    label = '68040-unimplemented FPU' if args.cpu == '68040' else '68060-trapping'
    print('%s instructions in the binary: %d in %d functions'
          % (label, result['unimplemented_instructions'], len(result['functions_with_unimplemented'])))
    if args.cpu != '68040':
        print('  by kind: ' + (', '.join('%s %d' % kv for kv in result['trap_kinds'].items()) or 'none')
              + ' (%s: decoded data, not counted)' % '/'.join(result['decoded_data_kinds']))
    for name, row in result['functions_with_unimplemented'].items():
        print('  %-28s %3d  %s' % (name, row['count'], Path(row['object']).name))
    if result['text_sites_dropped']:
        print('text in .text that no code reaches, not counted: %d decoded instruction(s), e.g. %s'
              % (len(result['text_sites_dropped']), '; '.join('%s in %s ("%s")' % (row['site'], row['function'], row['text'])
                                                              for row in result['text_sites_dropped'][:3])))
    for name in result['allowlist_unused']:
        print('allowlist entry not used by this build: ' + name)
    for row in result['engine_failures']:
        print('FAIL engine function %s (%s) reaches %s: %s'
              % (row['function'], Path(row['object']).name, ' -> '.join(row['path']), '; '.join(row['instructions'])))
    if not result['passed']:
        print('Engine code reaches %s instructions (see %s).'
              % (label, 'ENGINE-FPU-UNIMPL-31' if args.cpu == '68040' else 'ENGINE-060-FSCC-41'))
        return 1
    print('No engine function reaches a %s instruction outside the allowlist.' % label)
    return 0


if __name__ == '__main__':
    sys.exit(main())
