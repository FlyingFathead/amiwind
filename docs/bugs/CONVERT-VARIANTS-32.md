# CONVERT-VARIANTS-32: Objects are converted once per mesh, scale and tilt: 4-7 times more models than meshes

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Closed, since 21 October 2026, in v0.0.47-dev3 |
| Last checked | 8 October 2026, in v0.0.32-dev, a report (time not recorded) |
| Status reason | Closed: a duplicate of [CHIM-TILT-VARIANTS-SPLIT-33](CHIM-TILT-VARIANTS-SPLIT-33.md). |
| Filed | By someone not recorded, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | By someone not recorded, on 21 October 2026, time not recorded, in v0.0.47-dev3; the maintainer's approval not recorded; a duplicate of [CHIM-TILT-VARIANTS-SPLIT-33](CHIM-TILT-VARIANTS-SPLIT-33.md) |
| Where | Scenery converters (one model per mesh, scale and tilt) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.32-dev |
| Reproduction | always |
| Duplicate of | [CHIM-TILT-VARIANTS-SPLIT-33](CHIM-TILT-VARIANTS-SPLIT-33.md) |
| Persists in | v0.0.32-dev (last seen) |
| Severity | medium: 4 to 7 times more models than meshes; storage and load cost. |
| Family | World storage and duplication (`world-storage`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.32-dev
- 2026-10-08: Independent review of the open-world plan: All performance figures were taken with the emulator at host speed; flat directories are slow on real FFS; brush models may fragment down the terrain BSP; the loader stages lumps before decoding.
- 2026-10-08: World streamer measurement findings: Model variants per mesh, textures copied into every map, shared node subtrees, placements stored differently per region, and a heap estimate that ignores sharing inside a map.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.41-dev1 (15 October 2026)._

## Status: 8 October 2026

Open. Found by the world streamer measurement (Balmora's 64 shipped maps,
extrapolated to the island).

## Symptom

The converter makes a separate model for every (mesh, scale, tilt) combination: 9,586
exterior variants of 1,402 meshes and 9,315 interior variants of 2,957 meshes.

## Where

The scenery converters (variant keys).

## How it happened

Quake collision hulls cannot scale or tilt, so each combination was baked.

## Why it was not caught

Counted per map, never across the island.

## Reproduction

Count distinct variant keys in the whole-world estimate.

Review note (8 October 2026): Morrowind placements have continuous scale (0.5-2.0), so baked
scale defeats sharing for rocks and flora; histogram the scales per mesh first, then quantize
or scale at run time (collision planes stored unexpanded and expanded per scale at load).

Census (8 October 2026, whole island): tilt, not scale, causes the explosion. Vvardenfell
exteriors have 33,076 variants (the 9,586 above was extrapolated from Balmora). Scale is
already in 0.01 steps (151 values) and quantizing it gains at most 1.17x; tilt at run time
gives 3.9x, scale and tilt at run time 23.5x (1,405 meshes). About 811 placements tilted by
less than one degree still count as tilted variants.

CHIM Balmora build (8 October 2026): 531 variants of 226 meshes (2.35 per mesh), 87 % of CHIM bytes.
Also: model bytes depend on the first placement's yaw for untilted variants (yaw float noise), so
otherwise identical variants do not deduplicate; the legacy builder behaves the same.

## Repair

Not yet: scale and tilt at run time for drawing (one geometry per mesh); keep baked hulls only where
collision needs them.

## Verification

Pending.

## Prevention

The builder reports variants per mesh.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: World storage and duplication (`world-storage`). Every asset stored once and placed by reference (world streamer); map lumps carry only what the engine uses. See [families](README.md#families).

- [BSP-SHARED-SUBTREES-32](BSP-SHARED-SUBTREES-32.md): Converted maps share node subtrees between submodels; naive tree walks explode
- [CHIM-DOOR-TRAVERSAL-CHECK-ZERO-DOORS-CACHED-ROOMS-76](CHIM-DOOR-TRAVERSAL-CHECK-ZERO-DOORS-CACHED-ROOMS-76.md): The door to room memory check of the image checked no doors when the rooms came from the conversion cache
- [CHIM-FRAME-DEPENDENCY-OWNERSHIP-40](CHIM-FRAME-DEPENDENCY-OWNERSHIP-40.md): Boundary scenery dependencies are treated as duplicate frame owners
- [CHIM-FRAME-STATIC-SEAM-40](CHIM-FRAME-STATIC-SEAM-40.md): Static scenery collision differs across the southern Seyda frame boundary
- [CHIM-SECTOR-STORES-GROWTH-016GIB-76](CHIM-SECTOR-STORES-GROWTH-016GIB-76.md): The outdoor world's sector stores grew by about 0.16 GiB in v0.0.76 with the same sectors, chunks and placements
- [INTERIOR-HULLS-HEAVY-32](INTERIOR-HULLS-HEAVY-32.md): Interior collision hulls are bigger than the interior geometry they belong to
- [MAP-TEXTURE-COPIES-32](MAP-TEXTURE-COPIES-32.md): Every map carries its own copy of every texture it uses
- [REGION-PLACEMENT-FORMS-32](REGION-PLACEMENT-FORMS-32.md): The same placement is stored in different forms from region to region
- [VF-VIS-LUMP-32](VF-VIS-LUMP-32.md): Open-world terrain maps spend about a fifth of their bytes on visibility data that culls little
- [WORLD-REGION-DUPLICATION-31](WORLD-REGION-DUPLICATION-31.md): Every exterior object is stored about ten times (overlapping region maps)

<!-- END GENERATED CATEGORY -->
