# REPAIR-AMOUNT-EXTENDED-PRECISION-75: A successful repair can restore one condition point less than the original when the tool's quality times the roll falls just below a whole number

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 31 December 2026, in v0.0.78 |
| Last checked | 20 December 2026, in v0.0.75-dev10, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.75-dev10 (4 releases); the last look: first noticed, 20 December 2026. Its last fix step: shipped, v0.0.75-dev12 (193c24b3d, build 2026_12_21_v0.0.75-dev12_full-v0.0.75-dev12_193c24b), 21 December 2026. |
| Filed | By a worker, on 20 December 2026 at 16:19 UTC, in v0.0.75-dev10 |
| Closed | Not closed |
| Where | the repair window of a repair tool: the points a successful repair restores |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 20 December 2026, in v0.0.75-dev10 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.75-dev10 (last seen) |
| Severity | low: one condition point less on some successful repairs with an Apprentice's, Master's or Grandmaster's Hammer, where the FPU keeps the steps in extended precision; nothing else changes |
| Family | FPU and CPU behaviour (68040/68060) (`fpu-cpu`) |
| Feature | Repair (`repair`) |
| Playtest version | none: found in source (development branch, tests or gates), not in a playtest build |
| From commit | source and engine df0e3eb |
| CHIM engine version | none: legacy engine |
| Platform or emulator | not in game (found by reading the engine's repair source against the original's rule as OpenMW has it; no play session yet, so no place or HUD) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.75-dev12 (5ac036c4) | 2026-12-21 | gate 18146 | A repair's amount is worked out in single precision, as the original does (commit 85de2507f). |
| shipped | the v0.0.75-dev12 snapshot build | v0.0.75-dev12 (193c24b3d, build 2026_12_21_v0.0.75-dev12_full-v0.0.75-dev12_193c24b) | 2026-12-21 15:53 +0200 | the delivered build's commit 193c24b3d holds the fix commit 5ac036c4 (in its git history); it is the first delivered build that does | a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-12-20: reported in v0.0.75-dev10
- 2026-12-21: fixed in source: a gated commit, v0.0.75-dev12 (5ac036c4); gate 18146: A repair's amount is worked out in single precision, as the original does (commit 85de2507f).
- 2026-12-21 15:53 +0200: shipped: the v0.0.75-dev12 snapshot build, v0.0.75-dev12 (193c24b3d, build 2026_12_21_v0.0.75-dev12_full-v0.0.75-dev12_193c24b); the delivered build's commit 193c24b3d holds the fix commit 5ac036c4 (in its git history); it is the first delivered build that does: a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it

<!-- END GENERATED TIMELINE -->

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
- [TEST-FPU-STRICT-JIT-31](TEST-FPU-STRICT-JIT-31.md): Emulator strict FPU mode is silently ignored while JIT is on

Related bugs in other categories:

- [GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74](GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74.md): The stats gym's combined lock and trap workout logs a pick try with no chance as a failure instead of impossible, except on a fresh pick

<!-- END GENERATED CATEGORY -->
