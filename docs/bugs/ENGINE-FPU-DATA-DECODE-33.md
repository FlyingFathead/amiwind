# ENGINE-FPU-DATA-DECODE-33: The 68040 FPU check reads a pointer table in the engine code section as fintrz instructions

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 17 October 2026, in v0.0.42-dev1 |
| Last checked | 8 October 2026, in v0.0.33-dev, a report (time not recorded) |
| Status reason | Fixed in v0.0.33; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By a build check, on 9 October 2026, time not recorded, in v0.0.33 |
| Closed | By someone not recorded, on 17 October 2026, time not recorded, in v0.0.42-dev1; the maintainer's approval not recorded; fixed |
| Where | tools/check_fpu_unimplemented.py (objdump linear sweep over .text with constant tables) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.33-dev |
| Reproduction | sometimes |
| Duplicate of | no |
| Persists in | fixed in v0.0.33 |
| Severity | medium: A layout change fails the engine build on instructions that are data and never execute. |
| Family | FPU and CPU behaviour (68040/68060) (`fpu-cpu`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.33-dev
- 2026-10-08: ENGINE-FPU-DATA-DECODE-33: ENGINE-FPU-DATA-DECODE-33: after the CHIM engine merge the engine stage stopped on three `fintrz` instructions reported in `AW_ModelVisible`.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.41 (17 October 2026)._

## Status: 8 October 2026

Fixed in source on v0.0.33-dev1-build, not shipped at the time of writing.

## Symptom

The engine stage of the v0.0.33-dev1 build stopped: "Engine code reaches 68040-unimplemented FPU
instructions: AW_ModelVisible". The two merged branches each passed the same check on their own.

## Where

`tools/check_fpu_unimplemented.py`, on the linked engine. The reported addresses lie after the last
function of `aw_fog.o`, in a constant table: on this target, constant data goes into `.text`.

## How it happened

objdump disassembles `.text` linearly, data included. The table holds pointers to strings in
`.text` (0x0003f202, 0x0003f210, ...). Read at a two-byte offset, the words `f202 0003` decode as
`fintrz %fp0,%fp0`. The check counts code after the last global of an object as part of that
global, so the table was reported as `AW_ModelVisible`. Whether it happens depends on where the
linker puts the strings: the merge moved them into the 0x3f2xx range.

## Why it was not caught

The check's tests had no data in their synthetic disassembly.

## Reproduction

Link the engine of commit a01cdab (v0.0.33-dev1-build) and run the check: three `fintrzx` sites at
0x3f49c-0x3f4a4, each inside a longword with a `RELOC32 .text` entry.

## Repair

The check records every relocated longword (objdump -r) and ignores a decoded opcode that lies
inside one: real instructions carry relocations only in their operands, never at their opcode word.

## Verification

Regression test `test_pointer_table_in_text_is_not_an_instruction` (a pointer table passes, a real
`fintrz` right after a relocated operand still fails). The merged engine builds and passes the check;
the remaining unimplemented instructions are the allowlisted ones in libm.

## Prevention

Checks that read a disassembly treat relocation data as ground truth for what is code and what is
data.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Fixed in v0.0.33 (b0b2549): FPU check ignores opcodes inside relocated longwords; test_pointer_table_in_text_is_not_an_instruction.
<!-- END GENERATED ACCOUNT -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: FPU and CPU behaviour (68040/68060) (`fpu-cpu`). Results must not depend on the FPU; unimplemented instructions trap on a real 68040 without a support library. See [families](README.md#families).

- [BUILD-OPENBLAS-HASWELL-SINGLE-THREAD-SEGFAULT-76](BUILD-OPENBLAS-HASWELL-SINGLE-THREAD-SEGFAULT-76.md): A float64 matrix product crashes with a segmentation fault when the OpenBLAS kernel is pinned to Haswell and its thread count is 1
- [COMBAT-PLAYGROUND-JIT-FREEZE-54](COMBAT-PLAYGROUND-JIT-FREEZE-54.md): The combat playground freezes about 4 s into the fight of a group of four with the JIT on
- [DAGOTH-CHAMBER-JIT-FAULT-53](DAGOTH-CHAMBER-JIT-FAULT-53.md): Loading Akulakhan's Chamber freezes with the JIT on and loads fine with the JIT off
- [ENGINE-060-FSCC-41](ENGINE-060-FSCC-41.md): The engine has 263 fscc instructions (float comparisons as true/false), which the 68060 traps to its support library
- [ENGINE-060-MUL64-41](ENGINE-060-MUL64-41.md): The 68040 engine has 151 64-bit MULS.L/MULU.L instructions (divisions by constants), which the 68060 traps to its support library
- [ENGINE-FLOAT-INT-STORE-CLOBBER-72](ENGINE-FLOAT-INT-STORE-CLOBBER-72.md): The engine stored some numbers converted from decimals in the wrong place: every magic look read effect 0, so a spell showed the first look of its school
- [ENGINE-FLOAT-SHORT-STORE-33](ENGINE-FLOAT-SHORT-STORE-33.md): 68040 engine build stored float-to-short conversions of the animation layout parser into the wrong group
- [ENGINE-FPSP-MISSING-31](ENGINE-FPSP-MISSING-31.md): Boot disk loads no 68040 FPU support library; emulator hides it
- [ENGINE-FPU-JUMP-TABLE-DECODE-63](ENGINE-FPU-JUMP-TABLE-DECODE-63.md): The engine build's FPU check reads a switch's jump table as FPU instructions
- [ENGINE-FPU-UNIMPL-31](ENGINE-FPU-UNIMPL-31.md): Every-frame math traps on a real 68040 (sin+cos become cexp)
- [ENGINE-FRAME-TIME-FLOAT-35](ENGINE-FRAME-TIME-FLOAT-35.md): The main loop held the seconds since start in floats: frame times quantise after hours of play
- [ENGINE-GAMMA-POW-35](ENGINE-GAMMA-POW-35.md): The gamma table called the C library pow, which executes FPU instructions a 68040 does not implement
- [EXTENTS-FPU-RULE-31](EXTENTS-FPU-RULE-31.md): Surface extents and lightmap sizes depended on the FPU's arithmetic
- [FIGHT-ASIN-FPU-UNIMPL-75](FIGHT-ASIN-FPU-UNIMPL-75.md): The automatic fight's ally turn used the library arcsine, which reaches instructions the 68040 does not implement
- [FPU-CHECK-MISALIGNED-DECODE-73](FPU-CHECK-MISALIGNED-DECODE-73.md): The engine build's instruction check reads the first instructions of about one function in five out of step, after text or a table stored before it, and cannot see a trapping instruction there
- [FPU-CHECK-SPLIT-ROW-FOLLOWED-78](FPU-CHECK-SPLIT-ROW-FOLLOWED-78.md): The 68060 instruction check follows a branch that is half text and half function
- [FPU-CHECK-STRING-AS-DIV64-73](FPU-CHECK-STRING-AS-DIV64-73.md): The 68060 build's instruction check counts the bytes of a text string stored after a function as an instruction the 68060 does not have
- [FPU-CHECK-TABLE-OVERREAD-75](FPU-CHECK-TABLE-OVERREAD-75.md): The 68060 instruction check reads code after a switch's jump table as table entries and then counts text elsewhere as an instruction the 68060 lacks
- [FPU-SUPPORT-MMULIB-SETPATCH-41](FPU-SUPPORT-MMULIB-SETPATCH-41.md): The MMULib 68060.library stops the boot with an alert on the AmiWind boot disk, which runs no SetPatch
- [REPAIR-AMOUNT-EXTENDED-PRECISION-75](REPAIR-AMOUNT-EXTENDED-PRECISION-75.md): A successful repair can restore one condition point less than the original when the tool's quality times the roll falls just below a whole number
- [TEST-FPU-STRICT-JIT-31](TEST-FPU-STRICT-JIT-31.md): Emulator strict FPU mode is silently ignored while JIT is on

<!-- END GENERATED CATEGORY -->
