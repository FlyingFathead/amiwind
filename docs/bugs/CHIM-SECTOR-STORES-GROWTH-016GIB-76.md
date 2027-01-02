# CHIM-SECTOR-STORES-GROWTH-016GIB-76: The outdoor world's sector stores grew by about 0.16 GiB in v0.0.76 with the same sectors, chunks and placements

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 2 January 2027, in v0.0.79 |
| Last checked | 25 December 2026, in v0.0.76-dev3, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.76-dev3 (3 releases); the last look: first noticed, 25 December 2026. |
| Filed | By a build check, on 25 December 2026 at 10:57 UTC, in v0.0.76 |
| Closed | Not closed |
| Where | Builder: the chim-world stage, the sector stores under chim/frames |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 25 December 2026, in v0.0.76-dev3 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.76-dev3 (last seen) |
| Severity | medium: a larger download and image, and the cause is unknown: wanted content or a copy that should be shared |
| Family | World storage and duplication (`world-storage`) |
| Feature | The builder, its caches and the gates (`builder`) |
| CHIM | Builder ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | 2026_12_25_v0.0.76_full-v0.0.76-release_42f582c |
| From commit | source 42f582c, engine 42f582c, CHIM world 42f582c |
| CHIM engine version | CHIM unknown, engine 42f582c, world format unknown |
| Unknown because | filed from the size guard's report and the chim receipts, not the image/build.json |
| Platform or emulator | not in game (found by the build's size guard) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: World storage and duplication (`world-storage`). Every asset stored once and placed by reference (world streamer); map lumps carry only what the engine uses. See [families](README.md#families).

- [BSP-SHARED-SUBTREES-32](BSP-SHARED-SUBTREES-32.md): Converted maps share node subtrees between submodels; naive tree walks explode
- [CHIM-DOOR-TRAVERSAL-CHECK-ZERO-DOORS-CACHED-ROOMS-76](CHIM-DOOR-TRAVERSAL-CHECK-ZERO-DOORS-CACHED-ROOMS-76.md): The door to room memory check of the image checked no doors when the rooms came from the conversion cache
- [CHIM-FRAME-DEPENDENCY-OWNERSHIP-40](CHIM-FRAME-DEPENDENCY-OWNERSHIP-40.md): Boundary scenery dependencies are treated as duplicate frame owners
- [CHIM-FRAME-STATIC-SEAM-40](CHIM-FRAME-STATIC-SEAM-40.md): Static scenery collision differs across the southern Seyda frame boundary
- [CONVERT-VARIANTS-32](CONVERT-VARIANTS-32.md): Objects are converted once per mesh, scale and tilt: 4-7 times more models than meshes
- [INTERIOR-HULLS-HEAVY-32](INTERIOR-HULLS-HEAVY-32.md): Interior collision hulls are bigger than the interior geometry they belong to
- [MAP-TEXTURE-COPIES-32](MAP-TEXTURE-COPIES-32.md): Every map carries its own copy of every texture it uses
- [REGION-PLACEMENT-FORMS-32](REGION-PLACEMENT-FORMS-32.md): The same placement is stored in different forms from region to region
- [VF-VIS-LUMP-32](VF-VIS-LUMP-32.md): Open-world terrain maps spend about a fifth of their bytes on visibility data that culls little
- [WORLD-REGION-DUPLICATION-31](WORLD-REGION-DUPLICATION-31.md): Every exterior object is stored about ten times (overlapping region maps)

<!-- END GENERATED CATEGORY -->
