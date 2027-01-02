# ENGINE-FLOAT-SHORT-STORE-33: 68040 engine build stored float-to-short conversions of the animation layout parser into the wrong group

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), in v0.0.36 (date not recorded) |
| Last checked | 9 October 2026, in v0.0.33-dev, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.33-dev (46 releases); the last look: first noticed, 9 October 2026. |
| Filed | By a build check, on 10 October 2026, time not recorded, in v0.0.35 |
| Closed | Not closed |
| Where | engine/aga/src/aw_anim.c AW_AnimParse (gcc m68k -O1, FPU) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 9 October 2026, in v0.0.33-dev |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.33-dev (last seen) |
| Severity | medium: Every group's first frame landed in group 0 on the Amiga while host builds were right; host tests cannot see it |
| Family | FPU and CPU behaviour (68040/68060) (`fpu-cpu`) |
| Feature | The builder, its caches and the gates (`builder`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-09: reported in v0.0.33-dev
- 2026-10-09: NPC-VOICE-BARKS-33, ENGINE-FLOAT-SHORT-STORE-33, NPC-GREETING-PICK-33: mover models and voices: NPC-VOICE-BARKS-33: only greetings were voiced; the original voice topics now play at their moments with OpenMW's odds (repair in source).

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.41 (17 October 2026)._

## Status: 9 October 2026

Worked around in source on v0.0.33-anim-kit, not yet in a build. An island-wide audit of the same pattern
(a float converted straight into a short member of an indexed struct array) is pending.

## Symptom

On the Amiga build every animation group's first frame was stored into group 0: the layout
"idle:0:8 hit:8:3 death:11:6" read back as idle 11, hit 0, death 0, so the frame check refused the
layout and the actor fell back to its idle frames (seen as a test companion that never wore its mover).

## Where

`engine/aga/src/aw_anim.c` `AW_AnimParse`: `t.g[g].base=(short)v[0];` (gcc m68k, -O1, 68040 FPU).

## How it happened

The 68040 build's code for the float-to-short store into an array element indexed by a loop variable
wrote to element 0. The same source compiled for the host (the tests) was right.

## Why it was not caught

The parser's tests run on the host; only an FS-UAE run with a printed layout showed it.

## Reproduction

Engine before the workaround, MiniWind with a react+full resident: `dbg companion test` prints the
mover as missing; the diagnostic dump showed idle 11 8, hit 0 3, death 0 6.

## Repair

Integers first, then one store per field through a pointer to the group.

## Verification

FS-UAE, same sandbox: the companion wears its mover model and walks.

## Prevention

A source test keeps float values out of direct short stores in the parser; the audit over the engine
for the same pattern follows.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: FPU and CPU behaviour (68040/68060) (`fpu-cpu`). Results must not depend on the FPU; unimplemented instructions trap on a real 68040 without a support library. See [families](README.md#families).

- [BUILD-OPENBLAS-HASWELL-SINGLE-THREAD-SEGFAULT-76](BUILD-OPENBLAS-HASWELL-SINGLE-THREAD-SEGFAULT-76.md): A float64 matrix product crashes with a segmentation fault when the OpenBLAS kernel is pinned to Haswell and its thread count is 1
- [COMBAT-PLAYGROUND-JIT-FREEZE-54](COMBAT-PLAYGROUND-JIT-FREEZE-54.md): The combat playground freezes about 4 s into the fight of a group of four with the JIT on
- [DAGOTH-CHAMBER-JIT-FAULT-53](DAGOTH-CHAMBER-JIT-FAULT-53.md): Loading Akulakhan's Chamber freezes with the JIT on and loads fine with the JIT off
- [ENGINE-060-FSCC-41](ENGINE-060-FSCC-41.md): The engine has 263 fscc instructions (float comparisons as true/false), which the 68060 traps to its support library
- [ENGINE-060-MUL64-41](ENGINE-060-MUL64-41.md): The 68040 engine has 151 64-bit MULS.L/MULU.L instructions (divisions by constants), which the 68060 traps to its support library
- [ENGINE-FLOAT-INT-STORE-CLOBBER-72](ENGINE-FLOAT-INT-STORE-CLOBBER-72.md): The engine stored some numbers converted from decimals in the wrong place: every magic look read effect 0, so a spell showed the first look of its school
- [ENGINE-FPSP-MISSING-31](ENGINE-FPSP-MISSING-31.md): Boot disk loads no 68040 FPU support library; emulator hides it
- [ENGINE-FPU-DATA-DECODE-33](ENGINE-FPU-DATA-DECODE-33.md): The 68040 FPU check reads a pointer table in the engine code section as fintrz instructions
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
