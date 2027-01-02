# CHIM-TERRAIN-ROCK-EXEMPT-38: Terrain-named placed rocks bypass experimental buried-surface clipping

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), in v0.0.41 (date not recorded) |
| Last checked | 12 October 2026, in v0.0.38, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.38 (41 releases); the last look: first noticed, 12 October 2026. |
| Filed | By the maintainer, on 13 October 2026, time not recorded, in v0.0.38 |
| Closed | Not closed |
| Where | Experimental CHIM terrain clipping |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 12 October 2026, in v0.0.38 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.38 (last seen) |
| Severity | medium: Buried render geometry remains and expected memory savings are absent. |
| Family | Object placement and in-game geometry (`placement-geometry`) |
| Feature | Vvardenfell exteriors (`exterior-world`) |
| CHIM | Builder ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | unknown |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM unknown, engine unknown, world format unknown |
| Unknown because | Observed in an unshipped experimental build and mutable inspector; no single release commit identifies both. |
| Platform or emulator | not in game (Observed in inspector and experimental compiler output.) |

<!-- END GENERATED FACTS -->

_Last updated with AmiWind v0.0.45 (19 October 2026)._

## Symptom

Buried placed geometry remains visible from beneath the terrain despite enabling the clipping workflow.

## Where

Experimental CHIM terrain clipping; exterior cell (10,1).

## How it happened

The experimental compiler excluded every placed mesh with a terrain_ filename prefix, conflating rock props with authoritative LAND.

## Why it was not caught

Earlier coverage did not combine collision-only sprite diagnostics and terrain-named placed rocks with this scene.

## Reproduction

Load a converted scene with these cases, enable terrain preview and compare buried object counts. Compile the same cell with experimental clipping enabled.

## Repair

Apply terrain clipping to placed props, retain the separate LAND receiver and unchanged collision; include terrain and placement context in cache fingerprints. Shared removals require burial at every placement.

## Verification

Isolated cell (10,1) compile passed; 59 collision models match baseline. Active peak saves 34,112 bytes and load peak saves 32,864 bytes. Native terrain-contact and matched original comparison remain pending.

The converter now has an opt-in `clip_to_terrain` frame setting. It uses the
authoritative ground triangles, preserves the original collision pieces and
occluder inputs, and includes terrain and every placement pose in the variant
cache key. It rejects simultaneous model cutting. Default builds remain
unchanged pending wider validation. Synthetic regression coverage checks a
terrain-named prop, shared exposed placement retention, empty-placement
rejection and collision classification before and after clipping.

## Prevention

Use explicit geometry roles, preserve shared asset identity, and record compiled face counts, collision equality and resident-byte changes independently.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Object placement and in-game geometry (`placement-geometry`). Placed objects match the original (OpenMW A/B at the same pose). See [families](README.md#families).

- [ARK-PUZZLE-BOX-NO-FOCUS-74](ARK-PUZZLE-BOX-NO-FOCUS-74.md): The Dwemer puzzle box on a Dwemer bookshelf in Arkngthand cannot be focused: the line to it meets the shelf before it, although the box shows on the shelf's open lower board
- [AW-20260928-03](AW-20260928-03.md): Silt Strider landing geometry
- [AW-20260928-04](AW-20260928-04.md): Invisible barriers across plank
- [AW-20260928-06](AW-20260928-06.md): Player can leave pier and become stranded
- [AW-20260928-11](AW-20260928-11.md): Census missing floor and wall / falling into void
- [AW-20260928-20](AW-20260928-20.md): Census clipped outside room near captain wing
- [BALMORA-FLAMES-IN-SKY-51](BALMORA-FLAMES-IN-SKY-51.md): Four fire sprites in Balmora with no fire under them: two float in the air, two stand on the ground
- [BC-TREE-74609-FLOATING-67](BC-TREE-74609-FLOATING-67.md): A Bitter Coast tree near cell -2,-8 is drawn above the ground while its collision reaches the ground
- [CENSUS-BACK-TABLE-NOT-DRAWN-58](CENSUS-BACK-TABLE-NOT-DRAWN-58.md): The back-room table of the Census and Excise Office is not drawn
- [CENSUS-ENTITIES-30](CENSUS-ENTITIES-30.md): Census Office objects misplaced (upright rug, ceiling hole, tapestry)
- [CHIM-AZURA-DWEMER-RUIN-SHAPES-43](CHIM-AZURA-DWEMER-RUIN-SHAPES-43.md): A Dwemer ruin at Azura's Coast is drawn in the wrong shape
- [CHIM-AZURA-FLOATING-FLORA-43](CHIM-AZURA-FLOATING-FLORA-43.md): Plant or tree pieces hang in the air at Azura's Coast (cell 16,7)
- [CHIM-BC-TREE-PYRAMID-BOX-47](CHIM-BC-TREE-PYRAMID-BOX-47.md): Bitter Coast trees (flora_bc_tree family) look like a pyramid trunk with a flat box floating above it
- [CHIM-DAGOTH-UR-RUIN-CYLINDER-44](CHIM-DAGOTH-UR-RUIN-CYLINDER-44.md): Graphics translation glitch at Dagoth Ur: the blight cloud whirlwind (nested translucent cylinders) is drawn solid and still
- [CONVERTER-ROOT-ROTATION-30](CONVERTER-ROOT-ROTATION-30.md): Converter applied NIF root-node rotation to placed meshes
- [COURTYARD-ARRIVAL-STUCK-66](COURTYARD-ARRIVAL-STUCK-66.md): Arriving in the census courtyard from the back room, the player was once stuck in solid: twenty "player is stuck" lines and two moves out
- [CREATURE-FLOATING-62](CREATURE-FLOATING-62.md): A scrib in the wilderness floats above the terrain
- [DOOR-ARRIVAL-INSIDE-ACTOR-66](DOOR-ARRIVAL-INSIDE-ACTOR-66.md): Coming back out of the census office onto the Seyda Neen street after a kill, the player arrives inside the guard who has walked to the door and stays stuck
- [OIL-POOL-SURFACE-STATIC-72](OIL-POOL-SURFACE-STATIC-72.md): Sotha Sil's hot oil pools are drawn as one still baked texture with a ripple, without the original's two drifting layers
- [PIER-CENSUS-DOOR-PLAYER-STUCK-69](PIER-CENSUS-DOOR-PLAYER-STUCK-69.md): On the Seyda Neen pier the player can end up standing in a solid by the census office door: for a few seconds in some opening journeys, for good in one play session
- [PORT-ROCK-ROTATION-23](PORT-ROCK-ROTATION-23.md): A rock by the Seyda Neen port was converted with the wrong rotation
- [PRISON-SHIP-FLOOR-STUCK-67](PRISON-SHIP-FLOOR-STUCK-67.md): On the prison ship the player gets stuck on a floor tile that stands out of the hold floor
- [ROCK-FLORA-SURFACE-29](ROCK-FLORA-SURFACE-29.md): Angular rock-like surfaces newly appearing in Bitter Coast
- [ROOM-EMPTY-PERSON-STANDS-HIGH-67](ROOM-EMPTY-PERSON-STANDS-HIGH-67.md): A person in a room without scenery stays at his placed height, about 80 units above the floor
- [ROOM-GROUND-STEEP-ICE-66](ROOM-GROUND-STEEP-ICE-66.md): With Bloodmoon selected, the image stage stopped on one Hound of Hircine in the Mortrag Glacier Inner Ring: its feet stand on a steep part of the converted ice floor
- [ROOM-SHIFT-ACTOR-ANCHOR-72](ROOM-SHIFT-ACTOR-ANCHOR-72.md): In 267 rooms the placed items, the item aim and script positions are offset by the height a scripted actor or effect was moved to, and in Vivec, Redoran Temple Shrine by 4096 units
- [SHACK-VISIBILITY-29](SHACK-VISIBILITY-29.md): Indrele Rathryon shack front walls missing
- [SOL-SEA-INVISIBLE-BLOCKER-68](SOL-SEA-INVISIBLE-BLOCKER-68.md): An object in Solstheim's eastern waters is not drawn but still stops a player walking on the water
- [VIVEC-CITY-FRAME-EDGE-WALLS-69](VIVEC-CITY-FRAME-EDGE-WALLS-69.md): The Vivec city map is closed by invisible walls at its edge, so a player who arrives in Vivec or Ebonheart by travel cannot leave the city on foot, swimming or levitating
- [VODUNIUS-HOUSE-HOLES-23](VODUNIUS-HOUSE-HOLES-23.md): Visibility holes in Vodunius Nuccius' house in Seyda Neen
- [WEDGE-TRAP-24](WEDGE-TRAP-24.md): wedge1: the player is trapped at -225,348,131
- [WORLD-SHORE-OPEN-GEOMETRY-38](WORLD-SHORE-OPEN-GEOMETRY-38.md): Shoreline objects show large open sections and thin disconnected edges

<!-- END GENERATED CATEGORY -->
