# FPU-CHECK-TABLE-OVERREAD-75: The 68060 instruction check reads code after a switch's jump table as table entries and then counts text elsewhere as an instruction the 68060 lacks

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 31 December 2026, in v0.0.79-dev1 |
| Last checked | 1 January 2027, in v0.0.79-dev1, a test, the fault not seen (time not recorded) |
| Status reason | The fix is confirmed: confirmed by a test, v0.0.79-dev1 (e0a672bc98), 1 January 2027. |
| Filed | By the developer, on 19 December 2026 at 16:58 UTC, in v0.0.75-dev5 |
| Closed | By the developer, on 31 December 2026 at 22:39 UTC, in v0.0.79-dev1; the maintainer was not asked; fixed (e0a672b) |
| Where | the builder's engine check for the 68060 (tools/check_fpu_unimplemented.py, --cpu 68060) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 19 December 2026, in v0.0.75-dev6 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.75-dev6 |
| Severity | medium: A correct engine fails its build check, which stops the snapshot until the check is fixed; the game itself is not affected. |
| Family | FPU and CPU behaviour (68040/68060) (`fpu-cpu`) |
| Feature | The builder, its caches and the gates (`builder`) |
| Playtest version | the engine build of gate 18131 (68060 profile) |
| From commit | source 6d53066, engine 6d53066, CHIM world unknown |
| CHIM engine version | CHIM unknown, engine 6d53066, world format unknown |
| Unknown because | the gate builds the engine alone, with no world or package, so the world commit and the package version and format do not apply |
| Platform or emulator | not in game (a fault of the builder's check on the linked engine, found at the gate; no play session) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.75-dev6 (d02ec1eb) | 2026-12-19 | gate 18132 | The engine instruction check reads each jump table only to its real end, so code after a table is no longer taken for cases; the v0.0.75-dev6 engine passes the 68060 and 68040 checks in its gate. |
| shipped | the v0.0.75-dev6 snapshot build | v0.0.75-dev6 (d02ec1eb5, build 2026_12_19_v0.0.75-dev6_full-v0.0.75-dev6_d02ec1e) | 2026-12-19 22:56 +0200 | the delivered build's commit d02ec1eb5 holds the fix commit d02ec1eb (in its git history); it is the first delivered build that does | a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it |
| confirmed by a test | a test module | v0.0.79-dev1 (e0a672bc98) | 2027-01-01 | 1 run of tests/test_check_fpu_unimplemented.py GraphTests.test_a_switch_jump_table_is_data on the current development line in an isolated container: passed. The case checks that the jump table of a switch is read as data, so that the code after it is still read as code. It is a tool check on the build instruction checker. | the test module names this entry and checks this fault; no report is newer than the shipped build |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-12-19: reported in v0.0.75-dev6
- 2026-12-19: fixed in source: a gated commit, v0.0.75-dev6 (d02ec1eb); gate 18132: The engine instruction check reads each jump table only to its real end, so code after a table is no longer taken for cases; the v0.0.75-dev6 engine passes the 68060 and 68040 checks in its gate.
- 2026-12-19 22:56 +0200: shipped: the v0.0.75-dev6 snapshot build, v0.0.75-dev6 (d02ec1eb5, build 2026_12_19_v0.0.75-dev6_full-v0.0.75-dev6_d02ec1e); the delivered build's commit d02ec1eb5 holds the fix commit d02ec1eb (in its git history); it is the first delivered build that does: a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it
- 2027-01-01: confirmed by a test: a test module, v0.0.79-dev1 (e0a672bc98); 1 run of tests/test_check_fpu_unimplemented.py GraphTests.test_a_switch_jump_table_is_data on the current development line in an isolated container: passed. The case checks that the jump table of a switch is read as data, so that the code after it is still read as code. It is a tool check on the build instruction checker.: the test module names this entry and checks this fault; no report is newer than the shipped build

<!-- END GENERATED TIMELINE -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Possibly related

Entries that are probably the same fault seen another way, or that may share its cause; each keeps its own timeline. One listed here as fixed or closed may have come back: read its history and check its guard before calling this one new.

- Possibly related: [ENGINE-FPU-JUMP-TABLE-DECODE-63](ENGINE-FPU-JUMP-TABLE-DECODE-63.md) (fixed in v0.0.63-dev2): The engine build's FPU check reads a switch's jump table as FPU instructions. Why: the table rule of that fix (words up to the first case) over-reads here
- Possibly related: [FPU-CHECK-STRING-AS-DIV64-73](FPU-CHECK-STRING-AS-DIV64-73.md) (fixed in v0.0.73-dev9): The 68060 build's instruction check counts the bytes of a text string stored after a function as an instruction the 68060 does not have. Why: the text that rule drops is reached here through a false case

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
- [FPU-SUPPORT-MMULIB-SETPATCH-41](FPU-SUPPORT-MMULIB-SETPATCH-41.md): The MMULib 68060.library stops the boot with an alert on the AmiWind boot disk, which runs no SetPatch
- [REPAIR-AMOUNT-EXTENDED-PRECISION-75](REPAIR-AMOUNT-EXTENDED-PRECISION-75.md): A successful repair can restore one condition point less than the original when the tool's quality times the roll falls just below a whole number
- [TEST-FPU-STRICT-JIT-31](TEST-FPU-STRICT-JIT-31.md): Emulator strict FPU mode is silently ignored while JIT is on

<!-- END GENERATED CATEGORY -->
