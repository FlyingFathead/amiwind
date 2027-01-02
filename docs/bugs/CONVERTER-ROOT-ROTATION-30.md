# CONVERTER-ROOT-ROTATION-30: NIF root-node rotation applied to placed meshes

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Closed, since 23 December 2026, in v0.0.76-dev3 |
| Last checked | 7 October 2026, in v0.0.30-dev, a report (time not recorded) |
| Status reason | Closed: outdated, what it was about was replaced or removed. |
| Filed | By the developer, on a date not recorded, in a version not recorded |
| Closed | By the maintainer, on 23 December 2026 at 23:30 UTC, in v0.0.76-dev3; outdated, what it was about was replaced or removed |
| Where | Scenery converter (tools/prepare_scenery.py), placed meshes |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 7 October 2026, in v0.0.30-dev |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.30-dev3 (last seen) |
| Severity | high: Walls turned or missing and see-through holes in interiors; one exterior placement still wrong. |
| Family | Object placement and in-game geometry (`placement-geometry`) |
| Feature | The builder, its caches and the gates (`builder`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-06: Current RC1 regression checkpoint: Delivered playtest remains v0.0.29-rc1.
- 2026-10-07: reported in v0.0.30-dev
- 2026-10-07: CONVERTER-ROOT-ROTATION-30: same cause in more maps: The root-rotation converter bug behind the Temple also turned Velothi kit walls in Tharys Ancestral Tomb (see-through holes) and `in_nord_fireplace_01` in five Seyda Neen interiors ...

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.45 (19 October 2026)._

## Status: 7 October 2026

Interiors fixed in v0.0.30-dev3 (Balmora Temple, Tharys Ancestral Tomb, five
fireplace interiors). Still open: one Balmora exterior placement
(`furn_pathspear_03`) in the exterior pipeline, so the bug stays open.

Cause identified and repaired in the converter (`tools/prepare_scenery.py`,
`model_geometry`). Rebuilt maps first shipped in v0.0.30-dev3 (see the status
above).

## What was wrong

Morrowind ignores the rotation stored on a mesh's NIF root node, while keeping
its translation and scale. The converter applied the root rotation on top of
each placement, so any mesh with a rotated root was turned around its own
origin. Most meshes have an identity root and were unaffected.

## Affected converted maps

| Map | Meshes with a root rotation | Effect | Status |
| --- | --- | --- | --- |
| Balmora Temple (`bmtemple`) | Velothi kit `in_v_s_int_wall_01`, `in_v_s_int_entrance_01`, `in_velothismall_room_05`, `in_velothilarge_corner_01` (90 degrees), `in_velothilarge_cap_01` (180 degrees) | Missing and edge-on walls, see-through holes, objects appearing to float | Rebuilt; matches OpenMW at the reported views in FS-UAE. See [BALMORA-TEMPLE-GEOMETRY-29](BALMORA-TEMPLE-GEOMETRY-29.md). |
| Tharys Ancestral Tomb (`tharystomb`) | `in_v_s_int_wall_01`, `in_v_s_int_entrance_01` (90), `in_velothilarge_cap_01` (180) | See-through holes where walls should be | Rebuilt; before/after FS-UAE views show solid walls; maintainer rated the screenshots 5/5. |
| Arrille's Tradehouse (`tradehouse`), Eldafire's House (`eldafire`), Draren Thiralas' House (`draren`), Terurise Girvayne's House (`terurise`), Census and Excise Office (`census`) | `in_nord_fireplace_01` (180) | Fireplace turned to face away from the room; a few nearby objects were dropped as buried inside the misplaced fireplace | Rebuilt; only the fireplaces changed among existing placements. Recovered objects: a lantern hook and two ferns (Tradehouse), two grass tufts (Terurise), one object (Census). |
| Balmora exterior | `furn_pathspear_03` (90), one placement | Turned a quarter turn | Pending: separate exterior pipeline. |

Root translations (for example `contain_crate_01`, z -32) were already applied
correctly; crates rest on the floor only with that offset, so it is kept.

## Verification per rebuilt map

- The release finishing chain applied to the cached conversion reproduces the
  sealed map byte for byte (lumps 1 to 14) before any change is made.
- After the fix, every model without a root rotation is byte-identical (or
  differs by float rounding only); textures are identical; only the listed
  meshes change. Existing placements keep their order; objects the converter
  previously culled as buried may be admitted again. The sealed worldspawn
  metadata and actors are carried over unchanged.
- Regression test: `tests/test_scenery_root_transform.py`.
- Base-game scope: 487 meshes in the original archives have a root transform,
  369 of them with a rotation; future conversions of other areas use the
  repaired converter.

## Still to verify

Ordinary walking and collision through the rebuilt interiors, the Balmora
exterior placement, and maintainer playtest of the fireplace interiors.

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
- [CHIM-TERRAIN-ROCK-EXEMPT-38](CHIM-TERRAIN-ROCK-EXEMPT-38.md): Terrain-named placed rocks bypass experimental buried-surface clipping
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

Related bugs in other categories:

- [BALMORA-TEMPLE-GEOMETRY-29](BALMORA-TEMPLE-GEOMETRY-29.md): Balmora Temple lower rooms: missing walls and floors, collision holes

<!-- END GENERATED CATEGORY -->
