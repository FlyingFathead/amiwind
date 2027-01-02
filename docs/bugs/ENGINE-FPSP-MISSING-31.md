# ENGINE-FPSP-MISSING-31: Boot disk loads no 68040 FPU support library; emulator hides it

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), in v0.0.34 (date not recorded) |
| Last checked | 8 October 2026, in v0.0.31, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.31 (48 releases); the last look: first noticed, 8 October 2026. |
| Filed | By someone not recorded, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | Not closed |
| Where | boot disk startup sequence (tools/build_aga.py), 68040 FPU |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.31 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.31, v0.0.32-dev (last seen) |
| Severity | critical: Without a support library the engine stops on unimplemented FPU instructions on a real 68040. |
| Family | FPU and CPU behaviour (68040/68060) (`fpu-cpu`) |
| Feature | Emulators, real Amigas and the Raspberry Pi (`platform`) |
| Playtest version | v0.0.31 |
| From commit | source and engine unknown |
| CHIM engine version | none: legacy engine |
| Unknown because | the build receipt records no source commit (builds before v0.0.32-dev1 were assembled from earlier images, not by the repository builder) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.31
- 2026-10-08: ENGINE-FPU-UNIMPL-31, NPC-TARGET-REDUNDANT-31, ENGINE-BUILD-REPRO-31, ENGINE-FPSP-MISSING-31, REMOTE-STATE-WIDTH-31: FPU fixes measured: Per-frame counters (`dbg fpucount`) on the v0.0.31 image: 3,547 `cexp` calls per frame at Balmora ...
- 2026-10-08: Independent review of the open-world plan: All performance figures were taken with the emulator at host speed; flat directories are slow on real FFS; brush models may fragment down the terrain BSP; the loader stages lumps before decoding.
- 2026-10-08: ENGINE-FPU-UNIMPL-31, ENGINE-FPSP-MISSING-31, NPC-TARGET-REDUNDANT-31, CI-ERICW-SKIP-31, CI-SKIPS-UNGUARDED-31: FPU audit and gate skips: The engine's sin+cos pairs become `cexp` calls that execute 68040-unimplemented instructions every ...

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.41 (17 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Status: 8 October 2026](#status-8-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 8 October 2026

Open. Measured in the emulator's strict FPU mode: the v0.0.31 engine stops
during start-up; the repaired engine (FPU fixes, not yet released) runs
through start-up and the remote console but still stops at the first scene
load. Real-hardware behaviour not yet verified.

## Symptom

The startup sequence runs only the boot check and the engine (no SetPatch, no 68040.library),
so a real 68040 has no handler for the unimplemented FPU instructions the engine reaches
([ENGINE-FPU-UNIMPL-31](ENGINE-FPU-UNIMPL-31.md)). In the emulator's strict mode the
first such instruction takes the F-line exception (vector 11), which without a support
library ends the program.

## Where

The boot disk startup sequence written by `tools/build_aga.py`; `AmiWindCheck`
(Kickstart 3.1 sets the 68040 FPU flag in AttnFlags without any support library,
so the check passes); every engine path into C library code that contains
`FINTRZ`/`FMOVECR`.

## How it happened

All testing has been in an emulator that executes these instructions itself.

## Why it was not caught

No test runs with the emulator's unimplemented-instruction trapping enabled, and
that mode only works with the JIT off ([TEST-FPU-STRICT-JIT-31](TEST-FPU-STRICT-JIT-31.md)).

## Reproduction

FS-UAE 3.1.66, A1200, 68040 with FPU, `jit_compiler = 0`,
`uae_fpu_no_unimplemented = true`; a small trap reporter installed before the engine
records the first F-line trap (vector, stacked PC, 32 longs of the user stack) instead
of the usual guru, and the PC is mapped with the engine's linker map.

| Engine | First trap | Where |
| --- | --- | --- |
| v0.0.31 release | during start-up, before the console is up | `_dtoa_r` (`FINTRZ`): the `%4.1f megabyte heap` start-up line |
| FPU fixes, before the state-file change | as soon as the remote console starts | `_dtoa_r`: the remote state file's `%.2f`/`%.1f` fields |
| FPU fixes (final) | starting the first scene | `__fixunsdfdi` (`FINTRZ`) called from `__fixdfdi` from `_strtod_l`: text-to-float parsing (`atof`, `sscanf %f`) of scene data |

Review note (8 October 2026): the 68040 also traps on denormalized and unnormalized operands,
whatever the instruction, and Quake math produces denormals; without the support library
that is a crash too. Loading the support library on the boot disk is needed even after the
unimplemented instructions are removed; the strict test should force denormals.

## Repair

In source, not yet released (8 October 2026), both ways:

- Optional FPU support library from the user's own installation
  ([FPU support library](../FPU_SUPPORT_LIBRARY.md)). The builder option
  `--amiga-libs DIR` copies the user's `68040.library`/`68060.library` (found in
  `DIR` or `DIR/LIBS`, any case; `mmu.library` too when beside it) into `LIBS:`
  on the boot disk and records name, size and SHA-256 in the image receipt and
  build summary; without one the build continues and reports "no FPU support
  library". A small loader of our own, `AmiWindFPU` (`engine/aga/boot/fpulib.asm`),
  runs before the boot check and does the one part of `SetPatch` that matters
  here: it opens the library that matches the CPU (68060.library on a 68060,
  found through `AFF_68060` or the 68060-only PCR register, since Kickstart 3.1
  reports a 68060 as a 68040) and keeps it open. Opening is what installs the
  handlers: ramlib loads the library from `LIBS:` and its initialisation installs
  the trap handlers and sets the 68881/68882 emulation flags. The boot check
  names the CPU and shows `FPU support: <library> <version> active [x] OK` or
  `none - see docs (optional) [~] WARN` (never fatal); the engine prints the same
  status at start-up and on `dbg fpu`. AmiWind ships no vendor library.
- Removing the reachable unimplemented instructions continues separately: the
  scene-load parsing (`atof`/`strtod`/`sscanf %f`; Quake's own answer is `Q_atof`)
  and any float formatting still used during play. The builder check
  (`tools/check_fpu_unimplemented.py`) lists every remaining library path and why
  it is allowed.

The bug stays open until a release ships the repair and it is verified with a
real support library (strict emulator mode or real hardware).

## Verification

Strict-mode runs above (8 October 2026). Pending: a strict-mode run that reaches
gameplay, and real hardware.

Loader and boot check, 8 October 2026: FS-UAE 3.1.66, Kickstart 3.1, JIT off,
asset-free dry-run images built by the repository builder with a synthetic test
library of our own (`tests/fpu_test_library.asm`, does nothing but open):

| CPU | Strict mode | Libraries on disk | AmiWindFPU | Boot check |
| --- | --- | --- | --- | --- |
| 68040 | on | 68040 | `68040.library 1.0 open (68040)` | `68040.library 1.0 active [x] OK`, continues |
| 68040 | off | 68040 | same | same |
| 68040 | on | none | not run | `none - see docs (optional) [~] WARN`, continues |
| 68040 | on | 68060 only | `68040.library not opened (68040)` | WARN, continues |
| 68060 | on | 68040 + 68060 | `68060.library 1.0 open (68060)` | CPU `68060`, `68060.library 1.0 active [x] OK` |
| 68060 | on | 68040 only | `68060.library not opened (68060)` | WARN |

No crash in any run. On the 68060 the existing `FPU:` line fails without a real
68060.library (Kickstart 3.1 reports no FPU), so that boot stops as before.
Not covered: a real support library and its trap handling.

## Prevention

A strict-mode run (JIT off, starting with the probe program that proves the mode
traps) in the benchmark sweep; the builder check for reachable instructions.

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
