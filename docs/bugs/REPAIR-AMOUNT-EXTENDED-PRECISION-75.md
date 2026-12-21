# REPAIR-AMOUNT-EXTENDED-PRECISION-75: A successful repair can restore one condition point less than the original when the tool's quality times the roll falls just below a whole number

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Open, since 20 December 2026, in v0.0.75-dev10 |
| Last checked | 20 December 2026, in v0.0.75-dev10, a report (time not recorded) |
| Status reason | Seen within the last 3 releases: last seen 20 December 2026, in v0.0.75-dev10. |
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

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: FPU and CPU behaviour (68040/68060) (`fpu-cpu`). Results must not depend on the FPU; unimplemented instructions trap on a real 68040 without a support library. See [families](README.md#families).

- COMBAT-PLAYGROUND-JIT-FREEZE-54 (no report page): The combat playground freezes about 4 s into the fight of a group of four with the JIT on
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
- [FPU-CHECK-STRING-AS-DIV64-73](FPU-CHECK-STRING-AS-DIV64-73.md): The 68060 build's instruction check counts the bytes of a text string stored after a function as an instruction the 68060 does not have
- [FPU-CHECK-TABLE-OVERREAD-75](FPU-CHECK-TABLE-OVERREAD-75.md): The 68060 instruction check reads code after a switch's jump table as table entries and then counts text elsewhere as an instruction the 68060 lacks
- [FPU-SUPPORT-MMULIB-SETPATCH-41](FPU-SUPPORT-MMULIB-SETPATCH-41.md): The MMULib 68060.library stops the boot with an alert on the AmiWind boot disk, which runs no SetPatch
- [TEST-FPU-STRICT-JIT-31](TEST-FPU-STRICT-JIT-31.md): Emulator strict FPU mode is silently ignored while JIT is on

Related bugs in other categories:

- [GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74](GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74.md): The stats gym's combined lock and trap workout logs a pick try with no chance as a failure instead of impossible, except on a fresh pick

<!-- END GENERATED CATEGORY -->
