# CENSUS-ENTITIES-30: misplaced objects in the Census and Excise Office

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed (date and version not recorded) |
| Last checked | 7 October 2026, in v0.0.30-dev5, a report (time not recorded) |
| Status reason | The fix is confirmed: accepted by the maintainer in v0.0.30-rc1. |
| Filed | By the maintainer, on a date not recorded, in a version not recorded |
| Closed | By someone not recorded, on a date not recorded, in a version not recorded; approved by the maintainer; fixed |
| Where | Census and Excise Office interior map |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 7 October 2026, in v0.0.30-dev5 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.30-rc1 |
| Severity | high: Player fell through the upper floor; objects drawn as the wrong models (67 of 140). |
| Family | Object placement and in-game geometry (`placement-geometry`) |
| Playtest version | v0.0.30-dev5 |
| From commit | source and engine unknown |
| CHIM engine version | none: legacy engine |
| Unknown because | the build receipt records no source commit (builds before v0.0.32-dev1 were assembled from earlier images, not by the repository builder) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| shipped | a release candidate | v0.0.30-rc1 | 2026-10-06 | the bug journal entry of 2026-10-06: Current RC1 regression checkpoint | Fixed in v0.0.30-rc1 (dev4 object list plus dev5 flames). |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-06: Current RC1 regression checkpoint: Delivered playtest remains v0.0.29-rc1.
- 2026-10-06: shipped: a release candidate, v0.0.30-rc1; the bug journal entry of 2026-10-06: Current RC1 regression checkpoint: Fixed in v0.0.30-rc1 (dev4 object list plus dev5 flames).
- 2026-10-07: reported in v0.0.30-dev5
- 2026-10-07: v0.0.30-rc1: v0.0.30-rc1 the maintainer playtest summary: WinUAE playtest by the maintainer: Census office interiors work (CENSUS-ENTITIES-30 accepted), mushroom picking on the road to Balmora works, Balmora works and torches work.
- 2026-10-07: CENSUS-ENTITIES-30: misplaced objects in the Census and Excise Office: Introduced in v0.0.30-dev5; dev4 was correct.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.45 (19 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Status: 7 October 2026](#status-7-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Related](#related)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 7 October 2026

Fixed in v0.0.30-rc1 and maintainer-accepted (WinUAE playtest, 7 October 2026:
"Census office interiors now work"). Present only in v0.0.30-dev5;
v0.0.30-dev4 was correct.

## Symptom

Reported in a v0.0.30-dev5 playtest of the Census and Excise Office:

- The player fell through the upper floor into the room below, and from there
  saw a black hole in the ceiling (HUD position -26 30 2, looking up).
- A rug stood upright on the upper floor (positions -3 -8 72 and 11 13 84).
- A tapestry poked out of a bookshelf (16 -82 77).

The fireplace and its new flames were correct.

## Where

Only the Census map (`id1/maps/census.bsp`). The engine was not involved: the
same symptoms appear with the dev4 engine on the dev5 map. The rebuilt Balmora
Temple from the same build step was checked and is correct.

## How it happened

A converted interior map stores two things that must agree:

- the geometry of every placed object as a numbered brush model (`*1`,
  `*2`, ...), and
- the object list (the map's entity lump): each entry names its model number
  together with the object's position and rotation.

1. The v0.0.30-dev3 rebuild (root-rotation converter fix) admitted one object
   that the old, misplaced fireplace had hidden as buried: a lantern hook. It
   became model `*71`, and every later model moved up by one number. dev3 and
   dev4 wrote a matching object list, so they were correct.
2. The dev5 lighting step added flame entities to the Census map. It rebuilt
   the geometry from the dev3 conversion but kept the object list of v0.0.29,
   which still had the old numbering.
3. In dev5, 67 of the 140 placed objects therefore pointed at their
   neighbour's model. Each was drawn and collided as a different object at its
   own position and rotation: a floor piece became something else (the hole and
   the fall), a rug took a shape meant to stand upright, a tapestry took the
   bookshelf's place.

## Why it was not caught

The dev5 gates compared the map's geometry with dev4 (identical apart from
the expected changes) and checked the flames in place. Nothing compared the
object list with the geometry it was packed with, and the in-game checks did
not cover the affected rooms.

## Reproduction

- Data: the dev4 and dev5 maps have identical geometry lumps; only the
  entity lump differs. Mapping each object reference to its model number:
  rug `321415` is `*87` in dev4 and `*86` in dev5; 67 of 140 differ.
- In game: the dev5 engine on fresh disk copies, teleport to the Census office
  (`dbg tp census`), `noclip`, `aw_view` to the four reported positions. The
  dev5 map shows the reported faults.

## Repair

The repaired map keeps dev5's geometry and flames and uses dev4's object list
with the 51 flame entities appended. Gates on the result: geometry lumps
identical to dev4 and dev5; all 140 object-to-model pairs identical to dev4;
flames identical to dev5.

## Verification

Same engine, same disks, only the map exchanged, at the four reported
positions: the repaired map shows the floor/ceiling intact with its
chandeliers, flat rugs, tapestries on the walls and the bookshelf in place.
The exact v0.0.30-rc1 disks were checked at the same positions afterwards.
The maintainer playtest of v0.0.30-rc1 confirmed the interiors work.

## Prevention

The lighting rebuild now keeps the object list of the map it replaces and
stops unless every object's model number matches the rebuilt geometry. Any
step that combines an object list with geometry from another build must
check that pairing before packaging.

## Related

AW-20260928-11 (Census missing floor and wall, falling into the void, fixed
in v0.0.21-dev3) had the same symptom from a different cause: a missing room
piece in an early conversion.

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
- [CHIM-AZURA-DWEMER-RUIN-SHAPES-43](CHIM-AZURA-DWEMER-RUIN-SHAPES-43.md): A Dwemer ruin at Azura's Coast is drawn in the wrong shape
- [CHIM-AZURA-FLOATING-FLORA-43](CHIM-AZURA-FLOATING-FLORA-43.md): Plant or tree pieces hang in the air at Azura's Coast (cell 16,7)
- [CHIM-BC-TREE-PYRAMID-BOX-47](CHIM-BC-TREE-PYRAMID-BOX-47.md): Bitter Coast trees (flora_bc_tree family) look like a pyramid trunk with a flat box floating above it
- [CHIM-DAGOTH-UR-RUIN-CYLINDER-44](CHIM-DAGOTH-UR-RUIN-CYLINDER-44.md): Graphics translation glitch at Dagoth Ur: the blight cloud whirlwind (nested translucent cylinders) is drawn solid and still
- [CHIM-TERRAIN-ROCK-EXEMPT-38](CHIM-TERRAIN-ROCK-EXEMPT-38.md): Terrain-named placed rocks bypass experimental buried-surface clipping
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
