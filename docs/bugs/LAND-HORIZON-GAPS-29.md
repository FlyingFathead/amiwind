# LAND-HORIZON-GAPS-29: Sky visible through distant ground

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Closed, since 20 October 2026, in v0.0.46 |
| Last checked | 5 October 2026, in v0.0.29-dev2, a report (time not recorded) |
| Status reason | Not recorded when it was closed. |
| Filed | By the maintainer, on a date not recorded, in a version not recorded |
| Closed | By someone not recorded, on 20 October 2026, time not recorded, in v0.0.46; the maintainer's approval not recorded; explanation not recorded |
| Where | Bitter Coast, distant resident ground beyond the forward-distance gate |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 5 October 2026, in v0.0.29-dev2 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.29-dev2 (last seen) |
| Severity | medium: Sky shows through gaps in distant ground; opt-in pass restores it, default stays off. |
| Family | Distance drawing (horizon, fog, sky, far edges) (`distance-drawing`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-05: reported in v0.0.29-dev2
- 2026-10-05: LAND-HORIZON-GAPS-29: sky visible through distant resident ground (OPEN) (part 1 of 2): Reported: 5 October 2026, v0.0.29-dev2, Bitter Coast.
- 2026-10-05: LAND-HORIZON-GAPS-29: sky visible through distant resident ground (OPEN) (part 2 of 2): Checks: actual C raster output restores all the missing LAND pixels above, with zero false coverage and zero nearer-depth overrides in those samples.
- 2026-10-12: BUILD-LAVA-CORE-BOUNDS-38: LAND-HORIZON-GAPS-29 (2026-10-12): Maintainer supplies dev2 Grazelands horizon screenshots; retain as provisional related report pending current native diagnosis.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.45 (19 October 2026)._

## Symptom

Historical reports describe gaps in resident distant LAND. The maintainer supplies
two v0.0.38-dev2 screenshots showing an incomplete jagged mountain silhouette
and asks that distant/topographic terrain occlude the sky. This follow-up is
linked provisionally; the exact current cause is not independently reproduced.

## Where

Grazelands cell 12,6, displayed global 101239,52173,525. The screenshots show
the same displayed position with differing heading (165 versus 130) and clock
(17:08 versus 17:21); they are not a controlled single-variable comparison.

## How it happened

Historical source investigation implicated a forward-distance node gate that
omitted resident LAND. An opt-in aw_terrain_horizon pass was recorded with native
and cost gates pending. Do not assume this proves the current package cause.
Inspect AmiQuake BSP visibility, distance clipping and existing horizon machinery
before choosing a repair. Preserve global topomap alignment and current sky.

## Why it was not caught

Historical optional repair lacked completed native OFF/ON acceptance. Current
package has no attached matched-view reproduction for these supplied poses.

## Reproduction

Use the reported cell and position, sweep heading at a fixed clock and camera
mode, then move while retaining heading. Bind exact package, map format, renderer
settings and terrain coverage. Compare matched original/OpenMW views.

## Repair

Pending current diagnosis. Distant ground should provide continuous appropriate
occlusion without changing unrelated sky rendering. Measure baseline cost.

## Verification

Maintainer evidence preserved; no new repair or native acceptance established.

## Prevention

Keep matched horizon sweeps and boundary traversal controls for legacy and CHIM
terrain. Verify coverage and occlusion separately from optional cloud styling.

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
- [RENDER-FOG-PASS-COST-33](RENDER-FOG-PASS-COST-33.md): The per-pixel fog and day-night sky pass costs 150-210 ms per frame on a slow 68040
- [SEYDA-WALL-SHAPE-31](SEYDA-WALL-SHAPE-31.md): Dark shape pokes out of a stone wall by the Seyda Neen shore
- [SHELL-TEXTURE-VOTE-32](SHELL-TEXTURE-VOTE-32.md): Distant shells: door and grille textures win over large sealed areas
- [SKY-FOG-OFF-BACKGROUND-25](SKY-FOG-OFF-BACKGROUND-25.md): With fog off, far pixels outdoors that no surface covered showed a pale solid background instead of the sky
- [SKY-NIGHT-COVER-29](SKY-NIGHT-COVER-29.md): Dense night clouds rarely reveal moons/stars
- [SKY-STARS-28](SKY-STARS-28.md): Enlarged stars cover original night artwork
- [SKY-VISUAL-01](SKY-VISUAL-01.md): Sky-only day/night remap clashed with gray distance fog
- [TREE-PILLAR-28](TREE-PILLAR-28.md): Sprite-tree roots extend into unintended striped pillars
- [TREE-VIEW-FLOAT-38](TREE-VIEW-FLOAT-38.md): Sprite tree appears detached from terrain from particular viewing directions
- [WATER-UNDERWATER-SKY-44](WATER-UNDERWATER-SKY-44.md): Under water the distance shows the sky's clouds instead of blue water

<!-- END GENERATED CATEGORY -->
