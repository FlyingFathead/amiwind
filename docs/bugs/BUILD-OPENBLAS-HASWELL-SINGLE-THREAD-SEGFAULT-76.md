# BUILD-OPENBLAS-HASWELL-SINGLE-THREAD-SEGFAULT-76: A float64 matrix product crashes with a segmentation fault when the OpenBLAS kernel is pinned to Haswell and its thread count is 1

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 2 times; something has to be done

- Reported with v0.0.76-dev1 at 2026-12-22 16:52 +0200: Seen again in the build image itself with no memory limit: a double-precision matrix product of 24 or more rows by 320 or more columns crashes under the builder's single-thread Haswell BLAS settings.
- Reported with v0.0.76-dev1 at 2026-12-22 17:17 +0200: The crash does not need the one-thread limit: the pinned Haswell kernel crashes on its own for float64 matrix products with 24 or more rows and an inner length of about 320 or more on an AVX-512 processor, and in least squares and symmetric eigenvalue calls of a similar size. Near that size it depends on memory alignment. The processor's own kernel family does not crash but rounds differently, so the pin stays.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 2 January 2027, in v0.0.79 |
| Last checked | 22 December 2026 15:17 UTC, in v0.0.76-dev1, a report |
| Status reason | Not seen or checked since v0.0.76-dev1 (3 releases); the last look: a sighting, 22 December 2026. |
| Filed | By a worker, on 22 December 2026 at 14:44 UTC, in v0.0.76-dev1 |
| Closed | Not closed |
| Where | builder: every build stage's process environment (the pinned OpenBLAS kernel with one thread per worker) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 22 December 2026, in v0.0.76-dev1 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.76-dev1 (last seen) |
| Severity | high: a build stage that multiplies float64 matrices of that size in a worker would end with a segmentation fault; seen in a capped container, not yet in the reference build image |
| Family | FPU and CPU behaviour (68040/68060) (`fpu-cpu`) |
| Feature | The builder, its caches and the gates (`builder`) |
| Playtest version | unknown |
| From commit | source fbaa852, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM unknown, engine unknown, world format unknown |
| Unknown because | seen in a probe with the builder's environment variables, not in a build run |
| Platform or emulator | not in game (a builder process in a Linux container on an x86-64 processor with AVX-512) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-22 | v0.0.76-dev1 | noticed | unknown | - | - | - | developer | - |
| 2026-12-22T14:44Z | v0.0.76-dev1 | filed | - | - | - | - | a worker | - |
| 2026-12-22 16:52 +0200 | v0.0.76-dev1 | seen again | - | - | - | - | - | Seen again in the build image itself with no memory limit: a double-precision matrix product of 24 or more rows by 320 or more columns crashes under the builder's single-thread Haswell BLAS settings. |
| 2026-12-22 17:17 +0200 | v0.0.76-dev1 | seen again | - | - | - | - | - | The crash does not need the one-thread limit: the pinned Haswell kernel crashes on its own for float64 matrix products with 24 or more rows and an inner length of about 320 or more on an AVX-512 processor, and in least squares and ... |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-12-22: reported in v0.0.76-dev1
- 2026-12-22 16:52 +0200: seen again in v0.0.76-dev1: Seen again in the build image itself with no memory limit: a double-precision matrix product of 24 or more rows by 320 or more columns crashes under the builder's single-thread Haswell BLAS settings.
- 2026-12-22 17:17 +0200: seen again in v0.0.76-dev1: The crash does not need the one-thread limit: the pinned Haswell kernel crashes on its own for float64 matrix products with 24 or more rows and an inner length of about 320 or more on an AVX-512 processor, and in least squares and ...

<!-- END GENERATED TIMELINE -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: FPU and CPU behaviour (68040/68060) (`fpu-cpu`). Results must not depend on the FPU; unimplemented instructions trap on a real 68040 without a support library. See [families](README.md#families).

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
- [REPAIR-AMOUNT-EXTENDED-PRECISION-75](REPAIR-AMOUNT-EXTENDED-PRECISION-75.md): A successful repair can restore one condition point less than the original when the tool's quality times the roll falls just below a whole number
- [TEST-FPU-STRICT-JIT-31](TEST-FPU-STRICT-JIT-31.md): Emulator strict FPU mode is silently ignored while JIT is on

Related bugs in other categories:

- [BUILD-PALETTE-RAMP-PILLOW-VERSION-75](BUILD-PALETTE-RAMP-PILLOW-VERSION-75.md): A full build with a newer Pillow stops in the image stage after many hours: the scene palette lacks the ice ramp
- [TOOLCHAIN-PARITY-NOT-CHECKED-AT-START-76](TOOLCHAIN-PARITY-NOT-CHECKED-AT-START-76.md): The builder does not check its tools and libraries against the reference versions when it starts

<!-- END GENERATED CATEGORY -->
