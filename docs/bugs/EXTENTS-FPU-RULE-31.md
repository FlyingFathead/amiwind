# EXTENTS-FPU-RULE-31: surface extents and lightmap sizes depended on the FPU's arithmetic

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), in v0.0.35 (date not recorded) |
| Last checked | 8 October 2026, in v0.0.32-dev, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.32-dev (47 releases); the last look: first noticed, 8 October 2026. |
| Filed | By the developer, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | Not closed |
| Where | surface extents (model.c) and converter lightmap sizing |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.32-dev |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.32-dev (last seen) |
| Severity | high: Lightmap sizes depended on FPU rounding, shifting light or stopping with Bad surface extents. |
| Family | FPU and CPU behaviour (68040/68060) (`fpu-cpu`) |
| Feature | Emulators, real Amigas and the Raspberry Pi (`platform`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.32-dev
- 2026-10-08: Vivec limits repaired in source; ERICW-TEXINFO-SIGNED-31, EXTENTS-FPU-RULE-31, VIVEC-HEAP-31 found: VIVEC-TEXINFO-31 and MODEL-MARKSURF-SIGNED-31: the engine reads face texinfo indices, marksurface entries and leaf mark ranges unsigned ...

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.41 (17 October 2026)._

## Status: 8 October 2026

Open. Repaired in source on the v0.0.32 Vivec fixes branch; not shipped.

## Symptom

A face whose texture coordinates end on, or within a few millionths of a
texel of, a 16-texel grid line can get a different surface extent, and so a
different lightmap size, depending on how the arithmetic is rounded. The
engine then reads the wrong number of lightmap bytes (light shifted by a row
or column, or read from the neighbouring face), or stops with "Bad surface
extents".

## Where

`engine/aga/src/model.c`, `CalcSurfaceExtents`, against the light compiler
(ericw light) and the map converter (`tools/interior_lighting.py`,
`tools/check_geometry_render_inputs.py`, `tools/deduplicate_bsp.py`).

## How it happened

`CalcSurfaceExtents` computed `x*s0 + y*s1 + z*s2 + s3` in `float`. GCC with
`-m68040` compiles that to `fsmul`/`fsadd`, which round every step to single
precision on a real 68040 (checked in the compiler output). Emulators may
compute the same instructions wider: the 272-texel stop reported for
MESH-EXTENT-GRID-31 matches wide arithmetic, while single precision gives 256.
ericw light computes the coordinates in double precision. The converter baked
from unrounded double values and its checks hedged between "single after
every step" and "wide, rounded on store". Four different rules for one
number.

## Why it was not caught

The rule was never written down; the gate's oracle modelled two plausible
rules instead of pinning one.

## Reproduction

`720 * float(1/3)` is 240.0000072 in double precision and 240.0 in single
precision: extent 256 by the double rule, 240 by the single rule
(`tests/aga_face_texinfo_test.c`, `tests/test_surface_grid.py`). The Vivec
dry run found 3,379 of 29,874 converted faces of St. Delyn Storage with a
lightmap shorter than the engine needs (LIGHTMAP-TAIL-31, LIGHTMAP-GRID-31).

Scope (face validator): 500,980 faces in 2,243 shipped maps have texture minima or extents that
differ between the FPU rules; see EXTENTS-RULE-OLD-INTERIORS-32 for the interiors this breaks.

## Repair

The Quake way (QuakeSpasm's `CalcSurfaceExtents`, ericw light): one rule,
double precision after every product and sum, in source order. The engine
computes it with a volatile double store after each step, so real 68040 code
and emulators agree; float*float products are exact in double. The converter
(`tools/surface_grid.py`) computes the same values from the stored
single-precision vertices and mappings and sizes every lightmap with it;
the render-input oracle and light deduplication use it as the strict rule.

## Verification

Native fixture `aga_face_texinfo_test.c` (extent 256 for the case above);
`tests/test_surface_grid.py`; the full Linux suite and the warning-free
68040 engine build. On target hardware: pending.

## Prevention

`tools/surface_grid.py` is the single definition; the converter checks every
converted face's extents under the engine, single-precision and 68040
extended rules.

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
- [FIGHT-ASIN-FPU-UNIMPL-75](FIGHT-ASIN-FPU-UNIMPL-75.md): The automatic fight's ally turn used the library arcsine, which reaches instructions the 68040 does not implement
- [FPU-CHECK-MISALIGNED-DECODE-73](FPU-CHECK-MISALIGNED-DECODE-73.md): The engine build's instruction check reads the first instructions of about one function in five out of step, after text or a table stored before it, and cannot see a trapping instruction there
- [FPU-CHECK-SPLIT-ROW-FOLLOWED-78](FPU-CHECK-SPLIT-ROW-FOLLOWED-78.md): The 68060 instruction check follows a branch that is half text and half function
- [FPU-CHECK-STRING-AS-DIV64-73](FPU-CHECK-STRING-AS-DIV64-73.md): The 68060 build's instruction check counts the bytes of a text string stored after a function as an instruction the 68060 does not have
- [FPU-CHECK-TABLE-OVERREAD-75](FPU-CHECK-TABLE-OVERREAD-75.md): The 68060 instruction check reads code after a switch's jump table as table entries and then counts text elsewhere as an instruction the 68060 lacks
- [FPU-SUPPORT-MMULIB-SETPATCH-41](FPU-SUPPORT-MMULIB-SETPATCH-41.md): The MMULib 68060.library stops the boot with an alert on the AmiWind boot disk, which runs no SetPatch
- [REPAIR-AMOUNT-EXTENDED-PRECISION-75](REPAIR-AMOUNT-EXTENDED-PRECISION-75.md): A successful repair can restore one condition point less than the original when the tool's quality times the roll falls just below a whole number
- [TEST-FPU-STRICT-JIT-31](TEST-FPU-STRICT-JIT-31.md): Emulator strict FPU mode is silently ignored while JIT is on

Related bugs in other categories:

- [EXTENTS-RULE-OLD-INTERIORS-32](EXTENTS-RULE-OLD-INTERIORS-32.md): The v0.0.32 extent rule breaks the lightmaps of interiors converted before the grid fix
- [LIGHTMAP-GRID-31](LIGHTMAP-GRID-31.md): Some baked lightmaps sit one sample row or column off
- [LIGHTMAP-TAIL-31](LIGHTMAP-TAIL-31.md): Interior lightmap: the last face points past the end of the lighting lump
- [MESH-EXTENT-GRID-31](MESH-EXTENT-GRID-31.md): Grid-exact mesh faces exceed the 256-texel surface limit on the 68040

<!-- END GENERATED CATEGORY -->
