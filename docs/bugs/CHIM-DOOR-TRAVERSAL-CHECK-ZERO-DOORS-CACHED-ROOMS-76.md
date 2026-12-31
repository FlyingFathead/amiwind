# CHIM-DOOR-TRAVERSAL-CHECK-ZERO-DOORS-CACHED-ROOMS-76: The door to room memory check of the image checked no doors when the rooms came from the conversion cache

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 31 December 2026, in v0.0.78 |
| Last checked | 25 December 2026, in v0.0.75, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.75 (3 releases); the last look: first noticed, 25 December 2026. Its last fix step: shipped, v0.0.77-dev1 (67909ecac, build 2026_12_26_v0.0.77-dev1_full-v0.0.77-dev1_67909ec), 26 December 2026. |
| Filed | By a worker, on 25 December 2026 at 15:27 UTC, in v0.0.76 |
| Closed | Not closed |
| Where | Builder: the door to room traversal memory check (tools/chim/traversal_heap.py) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 25 December 2026, in v0.0.75 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.75 (last seen) |
| Severity | medium: a memory check that passed without checking anything in builds that reused the room conversions; the same check on fresh conversions of the same rooms passed |
| Family | World storage and duplication (`world-storage`) |
| Feature | The builder, its caches and the gates (`builder`) |
| CHIM | Builder ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | 2026_12_25_v0.0.76_full-v0.0.76-release_42f582c |
| From commit | source 42f582c, engine 42f582c, CHIM world 42f582c |
| CHIM engine version | CHIM unknown, engine 42f582c, world format unknown |
| Unknown because | filed from the worker's read of the check records, not the image/build.json |
| Platform or emulator | not in game (found by reading the build's check records) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.77 (85eda79df8, merged as 962236be79) | 2026-12-25 | gate 18277 on the merge 962236be79; tests/test_sea_crossing.py TheDoorsAreChecked (957 doors from the unit cache: 0 checked before, 957 after); the fixed check run on the final build stages | Cause: the check took only rooms converted in that run, so a build with every room from the cache checked none. Fix: every converted room is taken, a door is left out only for a recorded reason, and any other unmatched door fails. On the v0.0.76 final stages: 801 of 957 doors checked, none over budget, the tightest room 805,104 bytes, 156 left out by named reasons. |
| shipped | the v0.0.77-dev1 snapshot build | v0.0.77-dev1 (67909ecac, build 2026_12_26_v0.0.77-dev1_full-v0.0.77-dev1_67909ec) | 2026-12-26 06:20 +0200 | the delivered build's commit 67909ecac holds the fix commits 85eda79df, 962236be7 (in its git history); it is the first delivered build that does | a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-12-25: reported in v0.0.75
- 2026-12-25: fixed in source: a gated commit, v0.0.77 (85eda79df8, merged as 962236be79); gate 18277 on the merge 962236be79; tests/test_sea_crossing.py TheDoorsAreChecked (957 doors from the unit cache: 0 checked before, 957 after); the fixed check run on the final build stages: Cause: the check took only rooms converted in that run, so a build with every room from the cache checked none.
- 2026-12-26 06:20 +0200: shipped: the v0.0.77-dev1 snapshot build, v0.0.77-dev1 (67909ecac, build 2026_12_26_v0.0.77-dev1_full-v0.0.77-dev1_67909ec); the delivered build's commit 67909ecac holds the fix commits 85eda79df, 962236be7 (in its git history); it is the first delivered build that does: a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it

<!-- END GENERATED TIMELINE -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: World storage and duplication (`world-storage`). Every asset stored once and placed by reference (world streamer); map lumps carry only what the engine uses. See [families](README.md#families).

- [BSP-SHARED-SUBTREES-32](BSP-SHARED-SUBTREES-32.md): Converted maps share node subtrees between submodels; naive tree walks explode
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

- [CHIM-ROOM-BATCHES-CACHED-EXTRA-FILES-76](CHIM-ROOM-BATCHES-CACHED-EXTRA-FILES-76.md): The interior stage is rebuilt when the room conversions come from the unit cache, because the cached conversion leaves more files than a fresh one

<!-- END GENERATED CATEGORY -->
