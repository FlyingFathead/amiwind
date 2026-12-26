# BSP-SHARED-SUBTREES-32: Converted maps share node subtrees between submodels; naive tree walks explode

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), in v0.0.35 (date not recorded) |
| Last checked | 8 October 2026, in v0.0.32-dev, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.32-dev (44 releases); the last look: first noticed, 8 October 2026. |
| Filed | By someone not recorded, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | Not closed |
| Where | Converter output (submodel node trees) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.32-dev |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.32-dev (last seen) |
| Severity | low: Shared node subtrees make naive tree walks explode; a tooling hazard, not a game fault. |
| Family | World storage and duplication (`world-storage`) |
| Feature | The builder, its caches and the gates (`builder`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.32-dev
- 2026-10-08: World streamer measurement findings: Model variants per mesh, textures copied into every map, shared node subtrees, placements stored differently per region, and a heap estimate that ignores sharing inside a map.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.41-dev1 (15 October 2026)._

## Status: 8 October 2026

Open. Found by the world streamer measurement (Balmora's 64 shipped maps,
extrapolated to the island).

## Symptom

The converter's submodel node trees share subtrees. A tool that walks them without tracking
visited nodes repeats work exponentially (a measurement script was killed for running out of
memory).

## Where

Converter output (submodel node trees); any tool walking them.

## How it happened

Subtree sharing saves space.

## Why it was not caught

Not documented.

## Reproduction

Walk every submodel tree of a converted map without a visited set.

## Repair

Document it; tools that walk node trees track visited nodes.

## Verification

Pending.

## Prevention

A test map with shared subtrees for tree-walking tools.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: World storage and duplication (`world-storage`). Every asset stored once and placed by reference (world streamer); map lumps carry only what the engine uses. See [families](README.md#families).

- [CHIM-DOOR-TRAVERSAL-CHECK-ZERO-DOORS-CACHED-ROOMS-76](CHIM-DOOR-TRAVERSAL-CHECK-ZERO-DOORS-CACHED-ROOMS-76.md): The door to room memory check of the image checked no doors when the rooms came from the conversion cache
- [CHIM-FRAME-DEPENDENCY-OWNERSHIP-40](CHIM-FRAME-DEPENDENCY-OWNERSHIP-40.md): Boundary scenery dependencies are treated as duplicate frame owners
- [CHIM-FRAME-STATIC-SEAM-40](CHIM-FRAME-STATIC-SEAM-40.md): Static scenery collision differs across the southern Seyda frame boundary
- [CHIM-SECTOR-STORES-GROWTH-016GIB-76](CHIM-SECTOR-STORES-GROWTH-016GIB-76.md): The outdoor world's sector stores grew by about 0.16 GiB in v0.0.76 with the same sectors, chunks and placements
- [CONVERT-VARIANTS-32](CONVERT-VARIANTS-32.md): Objects are converted once per mesh, scale and tilt: 4-7 times more models than meshes
- [INTERIOR-HULLS-HEAVY-32](INTERIOR-HULLS-HEAVY-32.md): Interior collision hulls are bigger than the interior geometry they belong to
- [MAP-TEXTURE-COPIES-32](MAP-TEXTURE-COPIES-32.md): Every map carries its own copy of every texture it uses
- [REGION-PLACEMENT-FORMS-32](REGION-PLACEMENT-FORMS-32.md): The same placement is stored in different forms from region to region
- [VF-VIS-LUMP-32](VF-VIS-LUMP-32.md): Open-world terrain maps spend about a fifth of their bytes on visibility data that culls little
- [WORLD-REGION-DUPLICATION-31](WORLD-REGION-DUPLICATION-31.md): Every exterior object is stored about ten times (overlapping region maps)

Related bugs in other categories:

- [HEAP-MODEL-SUM-32](HEAP-MODEL-SUM-32.md): Summing per-object costs overestimates a map's heap (11 % median, 39 % worst)

<!-- END GENERATED CATEGORY -->
