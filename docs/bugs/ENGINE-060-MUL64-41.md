# ENGINE-060-MUL64-41: The 68040 engine has 151 64-bit MULS.L/MULU.L instructions (divisions by constants), which the 68060 traps to its support library

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 19 October 2026, in v0.0.44 |
| Last checked | 16 October 2026, in v0.0.41, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.41 (38 releases); the last look: first noticed, 16 October 2026. |
| Filed | By a build check, on 17 October 2026, time not recorded, in v0.0.42-dev1 |
| Closed | Not closed |
| Where | engine binary (GCC -m68040 code), 68 engine functions |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 16 October 2026, in v0.0.41 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.41 (last seen) |
| Severity | medium: each costs an integer-instruction trap on a 68060; per-frame count measured in the emulated 68060 run |
| Family | FPU and CPU behaviour (68040/68060) (`fpu-cpu`) |
| Feature | Emulators, real Amigas and the Raspberry Pi (`platform`) |
| CHIM | Performance ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | 2026_10_16_v0.0.41_release_ce7ace6 |
| From commit | source ce7ace6, engine ce7ace6, CHIM world ce7ace6 |
| CHIM engine version | CHIM 0.2.1, engine ce7ace6, world format 0.7 |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-16: reported in v0.0.41
- 2026-10-17: ENGINE-060-MUL64-41: ENGINE-060-MUL64-41: the 68040 engine holds 151 64-bit `MULS.L`/`MULU.L` in 68 engine functions (GCC's division by constants), which the 68060 traps; the first 68060 scan missed them.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.41 (17 October 2026)._

## Symptom

The engine built for the 68040 (`-m68040 -m68881`) holds 156 64-bit multiplies (`MULS.L`/`MULU.L` with a
`Dh:Dl` result), 151 of them in 68 engine functions. GCC uses them to divide an integer by a constant (multiply
by a magic number, keep the upper half), for example `x / 3`, `x / 10`, `x / 60`. The 68040 runs them in
hardware; the 68060 does not and traps each one to its support library (unimplemented integer instruction).

## Where

The engine binary of the 68040 build: `R_SetSkyFrame`, `R_SkyNearest`, `R_RotateBmodel`, `AW_BrushBound`, the
music, clock, movie and CHIM graft code among them (the full list is in the 68060 report of
`tools/check_fpu_unimplemented.py --cpu 68060`). The C library and libgcc add 5 more and eight 64-bit divides.

## How it happened

The engine is compiled for the 68040, where these multiplies are cheap. The first 68060 scan
([ENGINE-060-FSCC-41](ENGINE-060-FSCC-41.md)) reported none: this SDK's objdump prints the 64-bit form as
three operands (`mulsl #k,d1,d2`, against `mulsl #k,d1` for the 32-bit one), which that scan did not recognise.

## Why it was not caught

No check covered the 68060's integer traps until the 68060 mode of the FPU check (it now classifies the
three-operand form as `mul64`, with tests of the spelling).

## Reproduction

`tools/check_fpu_unimplemented.py --cpu 68060 --binary AmiWind --map AmiQuakeGCC.map --report r.json`:
kind `mul64`. Measured per frame on an emulated 68060 in [the 68060 page](../68060.md#trapped-instructions-per-frame).

## Repair

The 68060-targeted build (`--engine-cpu 68060`, [engine profiles](../ENGINE_PROFILES.md#the-68060-targeted-build))
has none in engine code: GCC's 68060 code divides by constants without them. Six remain in the C library and
libgcc, which the build takes from the 68040 set (`tools/fpu-unimplemented-allowlist-68060.json`).
The 68040 build is unchanged.

## Verification

Static: the 68060 check of the `--engine-cpu 68060` build finds no `mul64` in engine code. Emulated 68060:
see the trap counts per frame on the 68060 page.

## Prevention

The FPU check's 68060 mode runs in every build (the 68040 build records its 68060 traps in
`fpu-unimplemented-68060.json`; the gate builds the 68060 variant with its own check).

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: FPU and CPU behaviour (68040/68060) (`fpu-cpu`). Results must not depend on the FPU; unimplemented instructions trap on a real 68040 without a support library. See [families](README.md#families).

- [BUILD-OPENBLAS-HASWELL-SINGLE-THREAD-SEGFAULT-76](BUILD-OPENBLAS-HASWELL-SINGLE-THREAD-SEGFAULT-76.md): A float64 matrix product crashes with a segmentation fault when the OpenBLAS kernel is pinned to Haswell and its thread count is 1
- [COMBAT-PLAYGROUND-JIT-FREEZE-54](COMBAT-PLAYGROUND-JIT-FREEZE-54.md): The combat playground freezes about 4 s into the fight of a group of four with the JIT on
- [DAGOTH-CHAMBER-JIT-FAULT-53](DAGOTH-CHAMBER-JIT-FAULT-53.md): Loading Akulakhan's Chamber freezes with the JIT on and loads fine with the JIT off
- [ENGINE-060-FSCC-41](ENGINE-060-FSCC-41.md): The engine has 263 fscc instructions (float comparisons as true/false), which the 68060 traps to its support library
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

<!-- END GENERATED CATEGORY -->
