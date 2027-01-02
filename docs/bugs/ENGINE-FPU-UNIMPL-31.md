# ENGINE-FPU-UNIMPL-31: Every-frame math traps on a real 68040 (sin+cos become cexp)

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 19 October 2026, in v0.0.43 |
| Last checked | 14 October 2026, in v0.0.40-dev1, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.40-dev1 (39 releases); the last look: a sighting, 14 October 2026. Its last fix step: shipped, v0.0.74 (e927c9b5bc), 17 December 2026. |
| Filed | By someone not recorded, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | Not closed |
| Where | engine maths (rotation, AngleVectors, libm trig) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.31 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.31, v0.0.40-dev1 (last seen) |
| Severity | high: Thousands of 68040-unimplemented FPU instructions per frame would trap on real hardware, severe slowness. |
| Family | FPU and CPU behaviour (68040/68060) (`fpu-cpu`) |
| Feature | Emulators, real Amigas and the Raspberry Pi (`platform`) |
| Playtest version | v0.0.40-dev1 |
| From commit | source 7a783e0, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM 0.2.0, engine unknown, world format unknown |
| Unknown because | Exact native diagnostic source and engine are hash-bound privately; separate engine/world commits are unknown. Later catalogue/layout repairs need a new target/native gate. |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a commit | v0.0.74 (795e4fb2fc) | 2026-12-17 | commit 795e4fb2fc of 2026-12-17, in the history of the development line at a52ca365c6; the first pushed snapshot that holds it is v0.0.74 | the commit that carries the fix of this entry (named by the stale review as its evidence) |
| shipped | the v0.0.74 release | v0.0.74 (e927c9b5bc) | 2026-12-17 | the pushed v0.0.74 release is the tree of e927c9b5bc, which holds the fix commit 795e4fb2fc (git merge-base --is-ancestor) | A pushed release holds the fix; it stays open until a check in play confirms it. |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-08 | v0.0.32-dev1 | filed | - | - | - | - | someone not recorded | - |
| 2026-10-08 | v0.0.31 | noticed | v0.0.40-dev1 | - | - | - | audit | - |
| 2026-10-14 | v0.0.40-dev1 | seen again | - | - | - | - | - | Target FPU gate recurrence in block orientation; safe-math repair and focused pose checks pass, linked target/native gates pending. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.31
- 2026-10-08: ENGINE-FPU-UNIMPL-31, ENGINE-FPSP-MISSING-31, NPC-TARGET-REDUNDANT-31, CI-ERICW-SKIP-31, CI-SKIPS-UNGUARDED-31: FPU audit and gate skips: The engine's sin+cos pairs become `cexp` calls that execute 68040-unimplemented instructions every ...
- 2026-10-14: seen again in v0.0.40-dev1: Target FPU gate recurrence in block orientation; safe-math repair and focused pose checks pass, linked target/native gates pending.
- 2026-10-14: ENGINE-FPU-UNIMPL-31: target pass and native inventory limits: ENGINE-FPU-UNIMPL-31: subsequent dev1 Amiga target and linked68040 gate pass without allowlist expansion.
- 2026-10-14: ENGINE-FPU-UNIMPL-31: blocking recurrence: ENGINE-FPU-UNIMPL-31/COMBAT-BLOCKING-36: initial dev1 linked target fails68040 reachability via block library trig.
- 2026-12-17: fixed in source: a commit, v0.0.74 (795e4fb2fc); commit 795e4fb2fc of 2026-12-17, in the history of the development line at a52ca365c6; the first pushed snapshot that holds it is v0.0.74: the commit that carries the fix of this entry (named by the stale review as its evidence)
- 2026-12-17: shipped: the v0.0.74 release, v0.0.74 (e927c9b5bc); the pushed v0.0.74 release is the tree of e927c9b5bc, which holds the fix commit 795e4fb2fc (git merge-base --is-ancestor): A pushed release holds the fix; it stays open until a check in play confirms it.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.42-dev1 (17 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Historical source note, 8 October 2026](#historical-source-note-8-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Blocking orientation recurrence, 14 October 2026](#blocking-orientation-recurrence-14-october-2026)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Historical source note, 8 October 2026

Open; repaired in source on the FPU fixes branch (not yet released). Per-frame
counts measured before and after; the C library's trigonometry is no longer
linked, and the engine build now fails if engine code can reach a
68040-unimplemented FPU instruction outside a justified allowlist. Still open:
text/float conversion paths that run at scene load (see
[ENGINE-FPSP-MISSING-31](ENGINE-FPSP-MISSING-31.md)).

## Symptom

The engine links the 68881 build of the C maths library. At -O1 the compiler turns each
`sin(a)`+`cos(a)` pair into `cexp(i*a)`, and each call executes 3-5 instructions the 68040 does
not implement in hardware (`fmovecr`, `fintrz`), which trap to a software handler (or end
the program without one). Measured per frame on the v0.0.31 image (counters below):
3,547 `cexp` calls at Balmora and 4,084 at Seyda Neen, about 10,000-20,000 traps per frame.

## Where

`engine/aga/src/r_bsp.c` (R_RotateBmodel, called once per submodel surface by the edge
drawer), `mathlib.c` (AngleVectors), NPC targeting in `aw_scene.c`, static flames in
`aw_guard_torch.c`, view bob/idle, particles, sky, sprites, QuakeC builtins; the linked
newlib `libm881` (`exp`, `__kernel_cos`, `__kernel_sin`, `__ieee754_rem_pio2`, `cexp`,
`atan`, `__kernel_tan`).

## How it happened

The SDK's only hard-float maths library is the 68020+68881 build; the engine code itself
uses only 68040 instructions, but the library has 84 unimplemented ones, and the
compiler's sin+cos merge routes hot calls through them.

## Why it was not caught

The emulator executes these instructions directly instead of trapping (its strict mode
works only with the JIT off: [TEST-FPU-STRICT-JIT-31](TEST-FPU-STRICT-JIT-31.md)), so frame
rates measured in FS-UAE never include the cost, and no build step looked for them.

## Reproduction

`dbg fpucount 1` prints per-frame counts once a second; or disassemble the linked engine
and follow calls from R_RotateBmodel and AngleVectors into `cexp`
(`tools/check_fpu_unimplemented.py` does both).

Engine number conversion (8 October 2026, counters branch, not yet merged): the engine's own
text/number conversion replaces the C library's; 68040-unimplemented instructions in the binary
fell from 40 to 16 (left: `pow`, `fmod`, `sqrt`, `sqrtf`). With the JIT off and strict FPU mode,
the game boots, loads and renders all ten benchmark cameras with zero traps. Not covered: saves,
menus, combat, intro, and denormal operands.

## Repair

Each step reuses a Quake mechanism:

1. R_RotateBmodel: identity for all-zero angles (rotating the view vectors by it is
   skipped), a yaw-only basis when pitch and roll are zero, and a 64-entry cache of the
   basis keyed by entity and angles (GLQuake's R_DrawBrushModel rotates only non-zero
   angles; id's own TODOs in the function asked for a table and a per-entity cache).
2. Table sine/cosine: a quarter-wave table (1,025 floats) filled on first use from a
   Taylor series, read with linear interpolation plus the second-order term; exact at
   multiples of 90 degrees; error below 1.5e-7 (Quake's `sintable` and 16-bit angle
   quantisation). Used by every engine caller, including AngleVectors and the QuakeC
   `sin`/`cos` builtins.
3. NPC targeting once per frame with a distance precheck
   ([NPC-TARGET-REDUNDANT-31](NPC-TARGET-REDUNDANT-31.md)).
4. Static flames: the six constant emitter offsets precomputed (as `anorms.h` holds
   precomputed normals).
5. `-fno-builtin-sin -fno-builtin-cos` (and the float forms): no sin+cos merge; own
   `atan2` (odd series after two range reductions, error below 3e-16) and `tan`.
   No `sin`, `cos`, `cexp`, `atan`, `tan` or `exp` code is linked any more.
6. Float formatting removed from the start-up heap line and the remote state file.
7. Builder check: `tools/check_fpu_unimplemented.py` disassembles the linked engine with
   relocations, builds the call/reference graph from the linker map and fails the engine
   build if an engine function reaches any 68040-unimplemented FPU instruction (the
   full list: FACOS, FASIN, FATAN, FATANH, FCOS, FCOSH, FETOX, FETOXM1, FGETEXP, FGETMAN,
   FINT, FINTRZ, FLOG10, FLOG2, FLOGN, FLOGNP1, FMOD, FMOVECR, FREM, FSCALE, FSIN,
   FSINCOS, FSINH, FTAN, FTANH, FTENTOX, FTWOTOX, and packed-decimal operands) except
   through `tools/fpu-unimplemented-allowlist.json`, which names each library function,
   its allowed callers and why.

## Verification

Same v0.0.31 image (engine overlaid on a fresh copy), same route and pose, emulator with
JIT, warp off, per frame (median of the one-second averages). K = counters only; D1-D5 =
each step added in turn; D8 = all steps.

| Build | Balmora: rotations / from trig | cexp | direction vectors | NPC searches / tested | Seyda Neen: rotations from trig / cexp |
| --- | --- | --- | --- | --- | --- |
| K (counters only) | 1089 / 1089 | 3547 | 93 | 5 / 70 | 1193 / 4084 |
| D1 rotation paths | 1089 / 59 | 339 | 93 | 5 / 70 | 37 / 542 |
| D2 table trig | 1089 / 52 | 0 | 93 | 5 / 70 | 37 / 0 |
| D3 NPC once per frame | 1089 / 59 | 0 | 19 | 1 / 0 | 37 / 0 |
| D4 flame constants | 1089 / 53 | 0 | 19 | 1 / 0 | 37 / 0 |
| D5 no library trig | 1089 / 52 | not linked | 19 | 1 / 0 | 37 / not linked |
| D8 all | 1089 / 59 | not linked | 19 | 1 / 0 | 37 / not linked |

Library code with unimplemented instructions in the binary: 84 instructions in 20
functions before, 40 in 11 after (float formatting and parsing, `pow`, and the
domain-error branches of `fmod`/`sqrt`/`sqrtf`). Emulator frame rates moved only within
the drift of the reference reruns (the emulator never pays for a trap). Strict-mode runs
(JIT off): see ENGINE-FPSP-MISSING-31. Host tests: `aga_rotate_bmodel_test.c`,
`aga_sintable_test.c`, `aga_static_flame_offsets_test.c`, `aga_npc_contact_test.c`,
`tests/test_check_fpu_unimplemented.py`. Pending: release build, real 68040 hardware.

## Prevention

The builder check above runs in every 68040 engine build (result in
`fpu-unimplemented.json` and `engine-build.json`); `dbg fpucount` for per-frame counts.

## Blocking orientation recurrence, 14 October 2026

The first v0.0.40-dev1 target linked, but the mandatory 68040 reachability gate rejected
the first-person block composition path: R_DrawViewModel reaches
AW_HandBlockItemApply and AW_BlockCompose, then the C library asin. The full
report also reaches library sine/cosine range reduction; displaying only its
first paths did not enumerate every unsafe call. The source also called library
atan2 instead of the engine routine. This is a confirmed development regression
caught before native testing, not an observed fault on real hardware.

The [blocking candidate](COMBAT-BLOCKING-36.md) now reuses AmiQuake mathlib.c:
Q_SinCosDeg for rotation bases and Q_atan2 for Euler extraction. Pitch uses
atan2(vertical, horizontal forward length), retaining near-pole information
that a float sine can round to one. The square root receives a nonnegative
sum of squares. Near poles, roll is recovered from the stable right row;
the exact-pole equivalent uses the existing zero-roll convention. No FPU
allowlist is widened and no animation frames or assets are rebuilt.

An executable independent matrix oracle fails against the preceding source and
passes 1,925 translation/orientation cases with the repair, including positive
and negative poles, near poles, composed cancellation and broad rotations.
The actual block catalogue decodes, 21 focused block/hand/math/FPU checks pass,
and one changed 68040 object compiles with safe engine trig references and no
library asin/sin/cos/atan/atan2 references. Its isolated compile also reports the
existing unused header helper under extra unused warnings; production already
suppresses that category.

The subsequent exact candidate passed the complete Amiga target build and
mandatory linked 68040 instruction gate using the safe engine math, without
widening the allowlist. Its full suite ran 4,072 checks: 4,066 passed, zero
unexpected failures or errors, three Windows skips and three separately
tracked expected failures. These are automated results, not real-hardware
or maintainer acceptance. The native diagnostic exposed separate inventory
catalogue and layout failures; refused actual shield grants mean it does not
verify equipped-shield alignment. Repaired native blocking remains pending.

Host orientation tests alone did not expose the target instruction trap path:
they link the host maths library. Keep both the executable orientation oracle
and a fast hot-path source guard, plus the mandatory final linked instruction
gate. Do not describe the rejected executable as a playable accepted build.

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

- [COMBAT-BLOCKING-36](COMBAT-BLOCKING-36.md): Requested: blocking in combat - NPCs block by their Block skill with a block animation, the player blocks with the right mouse button
- [NPC-TARGET-REDUNDANT-31](NPC-TARGET-REDUNDANT-31.md): NPC targeting runs 2-4 times per frame and checks every NPC
- [REMOTE-STATE-WIDTH-31](REMOTE-STATE-WIDTH-31.md): Remote state file printed 51.*ld for fractional fields

<!-- END GENERATED CATEGORY -->
