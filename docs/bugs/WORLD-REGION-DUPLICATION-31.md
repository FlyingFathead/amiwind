# WORLD-REGION-DUPLICATION-31: every exterior object is stored about ten times on disk

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Closed, since 20 October 2026, in v0.0.46 |
| Last checked | 7 October 2026, in v0.0.31, a report (time not recorded) |
| Status reason | Not recorded when it was closed. |
| Filed | By someone not recorded, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | By someone not recorded, on 20 October 2026, time not recorded, in v0.0.46; the maintainer's approval not recorded; explanation not recorded |
| Where | exterior region maps (tools/town_regions.py) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 7 October 2026, in v0.0.31 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.31 (last seen) |
| Severity | high: Each exterior object is stored about 9.8 times; the island would need about 20 GB. |
| Family | World storage and duplication (`world-storage`) |
| Playtest version | v0.0.31 |
| From commit | source and engine unknown |
| CHIM engine version | none: legacy engine |
| Unknown because | the build receipt records no source commit (builds before v0.0.32-dev1 were assembled from earlier images, not by the repository builder) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-07: reported in v0.0.31
- 2026-10-08: WORLD-REGION-DUPLICATION-31: exterior objects stored about ten times: Overlapping self-contained region maps store each exterior object about 9.8 times; most of the 4.8 GB of game files and the ~20 GB whole-island estimate is repeated ...

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.41-dev1 (15 October 2026)._

## Status: 8 October 2026

Open. Intended to be mitigated after initial tests are done. Measured by the whole-world estimate;
disk use of the shipped towns follows the same pattern. The world streamer (CHIM) stores every object once;
on the first converted town it needs about an eighth of the region maps' disk space.

## Symptom

The v0.0.31 disks hold 4.79 GB of game files for two towns, their interiors and
the terrain; the whole island would need about 20 GB of maps. Across all exterior
regions, the objects placed add up to 1,403,340 against 143,147 exterior objects
in the game: each object is stored about 9.8 times, with its faces, collision and
lightmaps. Textures (about 1 GB) and lightmaps (about 1 GB) are a small part of
the 18 GB of exterior maps; the rest is repeated geometry.

Already measured per face on 7 October 2026 by the sub-cell redundancy tool
([SUBCELL_REDUNDANCY.md](../SUBCELL_REDUNDANCY.md)): Seyda Neen's 64 maps store each
face 24.1 times on average, Balmora's 7.3 times. The whole-world estimate shows the
same pattern for every exterior region (9.8 times per object).

## Where

`tools/town_regions.py`: each region is a 768-unit core plus an overlap of at
least `sqrt(2) x draw distance + hysteresis + 32` (896 units) on every side, so
a region map covers about 2,560 units across, about eleven times its core area.

## How it happened

Every region is a self-contained Quake map, so everything visible from its core,
out to the draw distance, has to be inside it in full detail.

## Why it was not caught

It was measured for Seyda Neen and Balmora on 7 October 2026 but recorded only as
a diagnosis, not as a bug, so it never reached the register or the plan.

## Reproduction

Sum the placed objects over all regions in the world estimate and divide by the
game's exterior object count.

## Repair

Not yet. Candidates, to be measured: full detail only in the core and a short
margin, with the overlap band carrying distant shells (see the distant shell
prototype) instead of full geometry and collision; larger cores once the
overlap is cheap; textures shared between maps instead of stored in each map.

## Verification

Pending.

## Prevention

Every build reports the duplication factor (objects placed over objects in the
game) and total bytes per covered cell.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: World storage and duplication (`world-storage`). Every asset stored once and placed by reference (world streamer); map lumps carry only what the engine uses. See [families](README.md#families).

- [BSP-SHARED-SUBTREES-32](BSP-SHARED-SUBTREES-32.md): Converted maps share node subtrees between submodels; naive tree walks explode
- [CHIM-DOOR-TRAVERSAL-CHECK-ZERO-DOORS-CACHED-ROOMS-76](CHIM-DOOR-TRAVERSAL-CHECK-ZERO-DOORS-CACHED-ROOMS-76.md): The door to room memory check of the image checked no doors when the rooms came from the conversion cache
- [CHIM-FRAME-DEPENDENCY-OWNERSHIP-40](CHIM-FRAME-DEPENDENCY-OWNERSHIP-40.md): Boundary scenery dependencies are treated as duplicate frame owners
- [CHIM-FRAME-STATIC-SEAM-40](CHIM-FRAME-STATIC-SEAM-40.md): Static scenery collision differs across the southern Seyda frame boundary
- [CHIM-SECTOR-STORES-GROWTH-016GIB-76](CHIM-SECTOR-STORES-GROWTH-016GIB-76.md): The outdoor world's sector stores grew by about 0.16 GiB in v0.0.76 with the same sectors, chunks and placements
- [CONVERT-VARIANTS-32](CONVERT-VARIANTS-32.md): Objects are converted once per mesh, scale and tilt: 4-7 times more models than meshes
- [INTERIOR-HULLS-HEAVY-32](INTERIOR-HULLS-HEAVY-32.md): Interior collision hulls are bigger than the interior geometry they belong to
- [MAP-TEXTURE-COPIES-32](MAP-TEXTURE-COPIES-32.md): Every map carries its own copy of every texture it uses
- [REGION-PLACEMENT-FORMS-32](REGION-PLACEMENT-FORMS-32.md): The same placement is stored in different forms from region to region
- [VF-VIS-LUMP-32](VF-VIS-LUMP-32.md): Open-world terrain maps spend about a fifth of their bytes on visibility data that culls little

Related bugs in other categories:

- [NPC-BAKED-WHOLE-DUPLICATION-33](NPC-BAKED-WHOLE-DUPLICATION-33.md): Every NPC appearance is baked whole: shared body parts are converted again for each actor, and equipment cannot change

<!-- END GENERATED CATEGORY -->
