# TREE-VIEW-FLOAT-38: Direction-dependent floating sprite tree

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 2 times; something has to be done

- Reported with v0.0.75 at 2026-12-22 18:26 +0200: Seen again in v0.0.75 on the Bitter Coast: a tree trunk in the fog ends in a flat cut along the fogged ground in front of it, so it looks detached from the land. A tree sprite should reach the ground for as long as it is drawn.
- Reported with v0.0.76-dev2 at 2026-12-22 21:27 +0200: After the change that draws sprite trees down to the ground, small pale shapes can show at the foot of a tree, behind low plants next to it; the cause is being looked into

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 2 January 2027, in v0.0.79 |
| Last checked | 22 December 2026 19:27 UTC, in v0.0.76-dev2, a report |
| Status reason | Not seen or checked since v0.0.76-dev2 (3 releases); the last look: a sighting, 22 December 2026. Its last fix step: shipped, v0.0.76-dev3 (cad533837, build 2026_12_24_v0.0.76-dev3_full-v0.0.76-dev3-try4_cad5338), 24 December 2026. |
| Filed | By the maintainer, on 13 October 2026, time not recorded, in v0.0.38 |
| Closed | Not closed |
| Where | Grazelands cell 10,11; global 89029,96069,1369 |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 12 October 2026, in v0.0.38-dev2 |
| Reproduction | unknown |
| Duplicate of | no |
| Persists in | v0.0.38-dev2 (last seen) |
| Severity | medium: Visible tree placement or projection defect. |
| Family | Distance drawing (horizon, fog, sky, far edges) (`distance-drawing`) |
| Feature | Vvardenfell exteriors (`exterior-world`) |
| Playtest version | v0.0.38-dev2 (visible screenshot label) |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM unknown, engine unknown, world format unknown |
| Unknown because | Version visible; exact installed binary and map hashes not supplied. |
| Platform or emulator | unknown (Emulator not identified.) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a worker's commit on branch v0.0.76-treeholes | v0.0.76-dev2 line, branch v0.0.76-treeholes (49f6e360c, 4b492579d) | 2026-12-22 | tests/test_flora_ground_frame.py (the real renderer draws a marked tree card over a placed rock, a wall and a pebble) and tests/aga_chim_world_test.c floraground; both fail on 0ac8e7fa3 and pass on the branch; the engine precheck passes | The pale shapes at the tree's foot were two placed rocks standing behind the tree card inside its depth push: the land mask that lets the trunk's foot reach the ground covered only the world, so the rocks cut holes in the trunk that the fog drew paler. A placed rock or plant there now counts as ground; walls still cut the foot. |
| shipped | the v0.0.76-dev3 snapshot build | v0.0.76-dev3 (cad533837, build 2026_12_24_v0.0.76-dev3_full-v0.0.76-dev3-try4_cad5338) | 2026-12-24 12:06 +0200 | the delivered build's commit cad533837 holds the fix commits 49f6e360c, 4b492579d (in its git history); it is the first delivered build that does | a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-12 | v0.0.38-dev2 | noticed | v0.0.38-dev2 (visible screenshot label) | - | - | - | maintainer | - |
| 2026-10-13 | v0.0.38 | filed | - | - | - | - | the maintainer | - |
| 2026-12-22 18:26 +0200 | v0.0.75 | seen again | v0.0.75 release | - | global -2307 -70350 768; local 2239 332 192; facing NE 024, tilt P:-22; cell -1,-9; Bitter Coast Region; from a picture's debug HUD | `flora_bc_tree_03`, Bitter Coast tree, reference 251616; entity CHIM placement 76460 (collision pick); model `f/flora_bc_tree_03.nif#collision_only@s2 (model 7608)` | maintainer | Seen again in v0.0.75 on the Bitter Coast: a tree trunk in the fog ends in a flat cut along the fogged ground in front of it, so it looks detached from the land. |
| 2026-12-22 21:27 +0200 | v0.0.76-dev2 | seen again | - | `seyda` (exterior, the base game; map file `maps/seyda.chim`) | global -2346 -70452 725; local 2229 306 181; facing N 021, tilt P:0; cell -1,-9; Bitter Coast Region; from a session report | - | - | After the change that draws sprite trees down to the ground, small pale shapes can show at the foot of a tree, behind low plants next to it; the cause is being looked into |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-12: reported in v0.0.38-dev2
- 2026-10-13: STAIRS-MOLAG-ACCESS-38: TREE-VIEW-FLOAT-38: 13 October 2026: reconciled 2 maintainer screenshot(s) with evidence IDs and original hashes.
- 2026-12-22: fixed in source: a worker's commit on branch v0.0.76-treeholes, v0.0.76-dev2 line, branch v0.0.76-treeholes (49f6e360c, 4b492579d); tests/test_flora_ground_frame.py (the real renderer draws a marked tree card over a placed rock, a wall and a pebble) and tests/aga_chim_world_test.c floraground; both fail on 0ac8e7fa3 and pass on the branch; the engine precheck passes: The pale shapes at the tree's foot were two placed rocks standing behind the tree card inside its depth push: the land mask that lets the trunk's foot reach the ground covered only the world, so the rocks cut holes in the trunk that the ...
- 2026-12-22 18:26 +0200: seen again in v0.0.75: Seen again in v0.0.75 on the Bitter Coast: a tree trunk in the fog ends in a flat cut along the fogged ground in front of it, so it looks detached from the land.
- 2026-12-22 21:27 +0200: seen again in v0.0.76-dev2: After the change that draws sprite trees down to the ground, small pale shapes can show at the foot of a tree, behind low plants next to it; the cause is being looked into
- 2026-12-24 12:06 +0200: shipped: the v0.0.76-dev3 snapshot build, v0.0.76-dev3 (cad533837, build 2026_12_24_v0.0.76-dev3_full-v0.0.76-dev3-try4_cad5338); the delivered build's commit cad533837 holds the fix commits 49f6e360c, 4b492579d (in its git history); it is the first delivered build that does: a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.45 (19 October 2026)._

## Symptom
The maintainer reports a sprite tree floating above terrain in v0.0.38-dev2,
visible from one general direction. The first image shows the detached trunk.

## Where
Grazelands, cell (10,11), global (89029,96069,1369), heading 234,
pitch 29, game time 09:39. Exact installed map and engine hashes are unknown.

## How it happened
Unknown. Compare placement, sprite bounds/pivot, terrain height and projection.
Do not assume a shared cause with non-unit-scale sprite omissions.

## Why it was not caught
No exact-pose, multi-direction native check is recorded for this placement.

## Reproduction
Compare the two maintainer views from 12 October at 15:34:54 and 15:35:33
(Europe/Helsinki), then circle the same tree in the target engine and OpenMW.
Both screenshots have been visually checked; native reproduction remains pending.

## Repair
Pending diagnosis. Preserve the approved distant-tree silhouettes.

## Verification
Maintainer evidence is a reproduction report, not a repair acceptance result.

## Prevention
Check the same placement from multiple headings and heights before acceptance.


## Maintainer evidence reconciliation, 13 October 2026

The following maintainer screenshot evidence was visually reviewed. Original images
remain in the private evidence archive; identifiers bind this report to those
originals. This records reported symptoms and comparison controls, not a repair
or runtime acceptance. Missing build or pose information remains unknown.

- `OWNER-20261012-153454`: SHA-256 `2898758f4d2e52bc0f7d62a138522ce41835ede5b7ca0c52c18e724f8b410064`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-153533`: SHA-256 `e6f32e97ba682f09e244175a4ad2daabc4621618492a36009ec85f716bf8eb90`. Screenshot association checked; no repair or behavioral acceptance inferred.

Second pose: global (88614,96298,1231), cell (10,11), heading 207,
pitch -13, game time 10:02.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Distance drawing (horizon, fog, sky, far edges) (`distance-drawing`). Far-plane fog, the skyline fill, distant sprites and resident ground. See [families](README.md#families).

- [CHAMBER-FOG-HIDES-AKULAKHAN-72](CHAMBER-FOG-HIDES-AKULAKHAN-72.md): Akulakhan's Chamber: at the default indoor fog distance the giant and the rope bridge are not drawn from the entrance; only the red fog shows until within about 300 units
- [CHIM-BRIDGE-POP-PIECES-44](CHIM-BRIDGE-POP-PIECES-44.md): Bridges pop into view piece by piece as the player approaches (Balmora)
- [CHIM-STAR-TREES-POP-64](CHIM-STAR-TREES-POP-64.md): Star trees (crossed-plane crowns) pop in and out of view while the camera moves
- [CHIM-TERRAIN-TEXTURE-BLOCKY-43](CHIM-TERRAIN-TEXTURE-BLOCKY-43.md): Roads and paths on the ground look blocky: each texture square is drawn with hard edges instead of blending into its neighbours
- [CHUNK-DETAIL-CULLED-BEFORE-ITS-BUILDING-77](CHUNK-DETAIL-CULLED-BEFORE-ITS-BUILDING-77.md): Windows and other small details of a building disappear at mid distance while the building is still drawn
- [FOG-TOWN-HEAVY-32](FOG-TOWN-HEAVY-32.md): Heavy fog at the Vivec Arena and in Balmora in v0.0.32-dev1
- [GEO-02](GEO-02.md): Seyda Neen ground ends before the world terrain handoff
- [HEART-CHAMBER-FPS-NO-FOG-75](HEART-CHAMBER-FPS-NO-FOG-75.md): Akulakhan's Chamber runs at about 6 frames a second on a Raspberry Pi 4B since the room's fog distance was raised to 900 units
- [HORIZON-FLORA-SPRITES-32](HORIZON-FLORA-SPRITES-32.md): Horizon silhouetting: not yet perfect
- [HORIZON-HOLES-31](HORIZON-HOLES-31.md): Distant buildings break up against the sky
- [HORIZON-POP-29](HORIZON-POP-29.md): Ashlands horizon pops or breaks up while turning
- [LAND-HORIZON-GAPS-29](LAND-HORIZON-GAPS-29.md): Sky visible through gaps in distant resident ground
- [RENDER-FOG-PASS-COST-33](RENDER-FOG-PASS-COST-33.md): The per-pixel fog and day-night sky pass costs 150-210 ms per frame on a slow 68040
- [SEYDA-WALL-SHAPE-31](SEYDA-WALL-SHAPE-31.md): Dark shape pokes out of a stone wall by the Seyda Neen shore
- [SHELL-TEXTURE-VOTE-32](SHELL-TEXTURE-VOTE-32.md): Distant shells: door and grille textures win over large sealed areas
- [SKY-FOG-OFF-BACKGROUND-25](SKY-FOG-OFF-BACKGROUND-25.md): With fog off, far pixels outdoors that no surface covered showed a pale solid background instead of the sky
- [SKY-NIGHT-COVER-29](SKY-NIGHT-COVER-29.md): Dense night clouds rarely reveal moons/stars
- [SKY-STARS-28](SKY-STARS-28.md): Enlarged stars cover original night artwork
- [SKY-VISUAL-01](SKY-VISUAL-01.md): Sky-only day/night remap clashed with gray distance fog
- [TREE-PILLAR-28](TREE-PILLAR-28.md): Sprite-tree roots extend into unintended striped pillars
- [WATER-UNDERWATER-SKY-44](WATER-UNDERWATER-SKY-44.md): Under water the distance shows the sky's clouds instead of blue water

Related bugs in other categories:

- [BC-TREE-FLOATING-60](BC-TREE-FLOATING-60.md): A Bitter Coast tree near cell -2,-8 floats above the ground
- [CHIM-BC-TREE-PYRAMID-BOX-47](CHIM-BC-TREE-PYRAMID-BOX-47.md): Bitter Coast trees (flora_bc_tree family) look like a pyramid trunk with a flat box floating above it

<!-- END GENERATED CATEGORY -->
