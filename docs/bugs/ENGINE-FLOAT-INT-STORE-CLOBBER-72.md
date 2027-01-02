# ENGINE-FLOAT-INT-STORE-CLOBBER-72: The engine stored some numbers converted from decimals in the wrong place: every magic look read effect 0, so a spell showed the first look of its school

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 2 times; something has to be done

- Reported with v0.0.72-dev7 at 2026-12-08 01:10 +0200: The engine check found a third place in the -O2 engine build: the debug level labels over actors stored their screen height through the conversion's own register. The place is now returned by a small function; every engine file passes the check at both optimisation levels.
- Reported with v0.0.74-dev9 at 2026-12-16 22:25 +0200: A new instance came with a script travel's record merged for v0.0.74-dev9: the actor's reference, kept as a decimal, was converted straight into the record table. The engine build's check refused it before any image was built; the reference is now converted in a function of its own and the check passes.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 29 December 2026, in v0.0.77 |
| Last checked | 16 December 2026 20:25 UTC, in v0.0.74-dev9, a report |
| Status reason | Not seen or checked since v0.0.74-dev9 (5 releases); the last look: a return, 16 December 2026. Came back 1 time; last between v0.0.72-dev8 and v0.0.74-dev9. |
| Filed | By a worker, on 7 December 2026 at 22:37 UTC, in v0.0.72-dev7 |
| Closed | Not closed |
| Reopened | &bull; 16 December 2026, 20:25 UTC, version v0.0.74-dev9 |
| Where | the engine as compiled for the 68040: the magic look table (gfx/magic.awm) as loaded, and the SetAtStart script function's kept places; seen with Spark in Seyda Neen |
| Map | `seyda` (exterior, the base game) |
| Coordinates | global -11222 -71524 240; local 10 38 60; facing NW 315, tilt P:0; cell -2,-9 Seyda Neen; Bitter Coast Region; from a picture's debug HUD |
| First noticed | 7 December 2026, in v0.0.72-dev7 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.74-dev9 (last seen) |
| Severity | critical: Regressed in v0.0.74-dev9 (was high): every spell whose effect has a look of its own shows and sounds like another one of its school (Spark as Fire), and Set... |
| Family | FPU and CPU behaviour (68040/68060) (`fpu-cpu`) |
| Feature | Emulators, real Amigas and the Raspberry Pi (`platform`) |
| Regression guard | No guard recorded: no look book page and no REGRESSION marker names it |
| Regression window | Came back between v0.0.72-dev8 (6f3bab8) and v0.0.74-dev9 (de65b0f) |
| Playtest version | v0.0.72-dev7 |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM 0.2.2, engine unknown, world format 0.11 |
| Unknown because | the build receipt does not record source commit, engine commit, world commit |
| Platform or emulator | FS-UAE, JIT, A1200 68040, 2 MB Chip, 32 MB Fast (the test session runner); the engine code itself, any 68040 machine |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-07 | v0.0.72-dev7 | noticed | v0.0.72-dev7 | `seyda` (exterior, the base game) | global -11222 -71524 240; local 10 38 60; facing NW 315, tilt P:0; cell -2,-9 Seyda Neen; Bitter Coast Region; from a picture's debug HUD | - | test | - |
| 2026-12-07T22:37Z | v0.0.72-dev7 | filed | - | - | - | - | a worker | - |
| 2026-12-08 01:10 +0200 | v0.0.72-dev7 | seen again | gate 17006 engine step | - | - | - | gate | The engine check found a third place in the -O2 engine build: the debug level labels over actors stored their screen height through the conversion's own register. |
| 2026-12-16 22:25 +0200 | v0.0.74-dev9 | seen again | - | - | - | - | - | A new instance came with a script travel's record merged for v0.0.74-dev9: the actor's reference, kept as a decimal, was converted straight into the record table. |
| 2026-12-16T20:25Z | v0.0.74-dev9 | came back | de65b0fd3 | - | - | - | a build check | Came back between v0.0.72-dev8 (6f3bab8) and v0.0.74-dev9 (de65b0f). |

Reopened, oldest first (each return, with its regression window: the cause lies between the closing's commit and the commit it was seen at):

| n | When | Version | Window | Where | What |
| --- | --- | --- | --- | --- | --- |
| 1 | 16 December 2026, 20:25 UTC | v0.0.74-dev9 | Came back between v0.0.72-dev8 (6f3bab8) and v0.0.74-dev9 (de65b0f) | not recorded | A new instance came with a script travel's record merged for v0.0.74-dev9: the actor's reference, kept as a decimal, was converted straight into the record table. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-12-07: reported in v0.0.72-dev7
- 2026-12-08: Before the regression: fixed in source, v0.0.72-dev8 (6f3bab8f6 and 2e9b54957) (a gated commit; tools/check_fpcr_store_clobber.py in the engine build (tools/build_aga.py check_engine_fpu) passed in gate 17007's engine step ...
- 2026-12-08 01:10 +0200: seen again in v0.0.72-dev7: The engine check found a third place in the -O2 engine build: the debug level labels over actors stored their screen height through the conversion's own register.
- 2026-12-08 05:39 +0200: Before the regression: shipped, v0.0.72-dev8 (8a34799a8, build 2026_12_08_v0.0.72-dev8_full-v0.0.72-dev8_8a34799) (the v0.0.72-dev8 snapshot build; the delivered build's commit 8a34799a8 holds the fix commits 6f3bab8f6, 2e9b54957 (in its ...
- 2026-12-16 22:25 +0200: seen again in v0.0.74-dev9: A new instance came with a script travel's record merged for v0.0.74-dev9: the actor's reference, kept as a decimal, was converted straight into the record table.
- 2026-12-16 22:25 +0200: v0.0.74-dev9: Came back in v0.0.74-dev9 after its fix (v0.0.72-dev8, closed internally) did not hold: A new instance came with a script travel's record merged for v0.0.74-dev9: the actor's reference, kept as a decimal, was converted straight into the ...
- 2026-12-16T20:25Z: came back in v0.0.74-dev9 (closed internally in v0.0.72-dev8 before): A new instance came with a script travel's record merged for v0.0.74-dev9: the actor's reference, kept as a decimal, was converted straight into the record table.

<!-- END GENERATED TIMELINE -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: FPU and CPU behaviour (68040/68060) (`fpu-cpu`). Results must not depend on the FPU; unimplemented instructions trap on a real 68040 without a support library. See [families](README.md#families).

- [BUILD-OPENBLAS-HASWELL-SINGLE-THREAD-SEGFAULT-76](BUILD-OPENBLAS-HASWELL-SINGLE-THREAD-SEGFAULT-76.md): A float64 matrix product crashes with a segmentation fault when the OpenBLAS kernel is pinned to Haswell and its thread count is 1
- [COMBAT-PLAYGROUND-JIT-FREEZE-54](COMBAT-PLAYGROUND-JIT-FREEZE-54.md): The combat playground freezes about 4 s into the fight of a group of four with the JIT on
- [DAGOTH-CHAMBER-JIT-FAULT-53](DAGOTH-CHAMBER-JIT-FAULT-53.md): Loading Akulakhan's Chamber freezes with the JIT on and loads fine with the JIT off
- [ENGINE-060-FSCC-41](ENGINE-060-FSCC-41.md): The engine has 263 fscc instructions (float comparisons as true/false), which the 68060 traps to its support library
- [ENGINE-060-MUL64-41](ENGINE-060-MUL64-41.md): The 68040 engine has 151 64-bit MULS.L/MULU.L instructions (divisions by constants), which the 68060 traps to its support library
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

- [SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72](SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72.md): Casting Spark plays the Destruction school's cast, bolt and explosion sounds instead of the shock effect's own sounds

<!-- END GENERATED CATEGORY -->
