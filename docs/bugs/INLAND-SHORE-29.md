# INLAND-SHORE-29: The water edge at shores and ponds runs in saw-tooth steps

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 2 times; something has to be done

- Reported with v0.0.29-dev1 at 2026-10-05 (time not recorded): First report: angular and jagged inland shoreline.
- Reported with v0.0.61 at 2026-11-07 (time not recorded): Seen again on the v0.0.61 release image: saw-tooth water edges in Suran (cell 6,-7) and at ponds across the map.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 11 November 2026, in v0.0.64 |
| Last checked | 7 November 2026, in v0.0.61, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.61 (18 releases); the last look: a return, 7 November 2026. Came back 1 time; last between a version not recorded and v0.0.61. |
| Filed | By the maintainer, on a date not recorded, in a version not recorded |
| Closed | Not closed |
| Reopened | &bull; 7 November 2026, time not recorded, version v0.0.61 |
| Where | Inland shoreline at global -39785,-30636,379 |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 5 October 2026, in v0.0.29-dev1 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.61 (last seen) |
| Severity | medium: Regressed in v0.0.61 (was low): Angular jagged shoreline in terrain and water; visual only, cause unconfirmed. |
| Family | Mesh converter geometry (`converter-geometry`) |
| Feature | Vvardenfell exteriors (`exterior-world`) |
| Deferred by the maintainer | 2027-01-01: moved to v0.0.80 at the v0.0.79 release, after a review of each entry (the maintainer can change it): needed: the shore of Suran (cell 6,-7) from one camera in the original and in the reduced land, with the water crossings judged apart from the compression |
| Regression guard | No guard recorded: no look book page and no REGRESSION marker names it |
| Regression window | Came back between a version not recorded (commit not recorded) and v0.0.61 (commit not recorded) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-05 | v0.0.29-dev1 | noticed | - | - | - | - | maintainer | - |
| 2026-10-05 | v0.0.29-dev1 | seen again | - | - | - | - | - | First report: angular and jagged inland shoreline. |
| 2026-11-07 | v0.0.61 | seen again | - | - | - | - | - | Seen again on the v0.0.61 release image: saw-tooth water edges in Suran (cell 6,-7) and at ponds across the map. |
| 2026-11-07 | v0.0.61 | came back | not recorded | - | - | - | someone not recorded | Came back between a version not recorded (commit not recorded) and v0.0.61 (commit not recorded). |
| unknown | unknown | filed | - | - | - | - | the maintainer | - |
| unknown | unknown | closed | - | - | - | - | someone not recorded | explanation not recorded; the maintainer's approval not recorded |

Reopened, oldest first (each return, with its regression window: the cause lies between the closing's commit and the commit it was seen at):

| n | When | Version | Window | Where | What |
| --- | --- | --- | --- | --- | --- |
| 1 | 7 November 2026, time not recorded | v0.0.61 | Came back between a version not recorded (commit not recorded) and v0.0.61 (commit not recorded) | not recorded | Seen on the v0.0.61 release image: the water edge at shores and ponds runs in saw-tooth steps, in Suran (cell 6,-7) and at ponds across the map (tracker COASTLINE-JAGGED-62). |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-05: reported in v0.0.29-dev1
- 2026-10-05: seen again in v0.0.29-dev1: First report: angular and jagged inland shoreline.
- 2026-10-05: INLAND-SHORE-29: angular inland shoreline reported (OPEN): Observed version: v0.0.29-dev1.
- 2026-11-07: seen again in v0.0.61: Seen again on the v0.0.61 release image: saw-tooth water edges in Suran (cell 6,-7) and at ponds across the map.
- 2026-11-07: came back in v0.0.61 (closed before): Seen on the v0.0.61 release image: the water edge at shores and ponds runs in saw-tooth steps, in Suran (cell 6,-7) and at ponds across the map (tracker COASTLINE-JAGGED-62).
- 2027-01-01: deferred by the maintainer: moved to v0.0.80 at the v0.0.79 release, after a review of each entry (the maintainer can change it): needed: the shore of Suran (cell 6,-7) from one camera in the original and in the reduced land, with the water crossings judged apart ...

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.62-dev1 (7 November 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 2 times; something has to be done](#persisting-reported-2-times-something-has-to-be-done)
- [Timeline](#timeline)
- [Status: 7 November 2026](#status-7-november-2026)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Possibly related](#possibly-related)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 7 November 2026

Open again, a regression. It was closed in an audit of 20 October 2026 as superseded, because the terrain had changed since v0.0.29-dev1 and the shoreline was not looked at again. Seen on the v0.0.61 release image in Suran (cell 6,-7) and, by the report, at ponds across the whole map. Related: WORLD-SHORE-OPEN-GEOMETRY-38 (open).

## Symptom

The water edge at shores and ponds runs in sharp saw-tooth steps instead of a smooth line. The first report, in v0.0.29-dev1, was an angular and jagged inland shoreline.

## Where

The shore line of the map: the reduction of the land mesh, the clip of the water plane and the join of the terrain to the frame are the places to look at.

## How it happened

Not known yet. A reduction of the land mesh at the water edge is the first suspect.

## Why it was not caught

The entry was closed without a new look; no check counts the saw-tooth steps of the water edges.

## Reproduction

Go to Suran, cell 6,-7, and look at the water edge; ponds elsewhere on the map show the same.

## Repair

None yet. The shore line is to be fixed for the whole map, with a count of saw-tooth water edges over the map, which must be zero beyond the original's own.

## Verification

Not verified yet. This spot and two ponds elsewhere are the proof.

## Prevention

A world-wide count of saw-tooth water edges in the build.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Possibly related

Entries that are probably the same fault seen another way, or that may share its cause; each keeps its own timeline. One listed here as fixed or closed may have come back: read its history and check its guard before calling this one new.

- Possibly related: [WOLVERINE-BANK-LAND-BAKE-75](WOLVERINE-BANK-LAND-BAKE-75.md) (open): West of Wolverine Hall's water door in Sadrith Mora, the built land of the bank differs from the original: faces of 54 to 60 degrees where the original is 42 to 50, and a band of 33 degrees, 10 to 35 units above the original, that a player can stand on up to the dock's corner. Why: the built land departs from the original at the water edge

## Bugs in the same category

Family: Mesh converter geometry (`converter-geometry`). Converted faces must be planar, wound to their plane, non-degenerate and within engine ranges; checked by the face validator. See [families](README.md#families).

- [ACTOR-BAKE-GATE-WARN-ONLY-72](ACTOR-BAKE-GATE-WARN-ONLY-72.md): A normal build only warns about actor models with openings, broken joins or thinned limbs, so they reach the game unchecked
- [ACTOR-BAKE-NO-SEAM-STOP-68](ACTOR-BAKE-NO-SEAM-STOP-68.md): The creature library's default bake route and the residents' bake run no seam check, so models with open seams and thinned limbs reach the image unjudged
- [ACTOR-BYTE-GRID-SMALL-PART-FLOOR-72](ACTOR-BYTE-GRID-SMALL-PART-FLOOR-72.md): Creature models: each drawn vertex is rounded to one step of the model's whole pose box (about 0.17 to 0.25 units on the black bear), so a part less than five steps across cannot keep four fifths of its width or depth in every pose, even unreduced
- [ACTOR-ENCODING-IDENTITY-FAILS-VERDICT-77](ACTOR-ENCODING-IDENTITY-FAILS-VERDICT-77.md): The unreduced guar, put through the 8-bit pose encoding alone, already fails the actor shape check on its hands, forearm and upper arm
- [ACTOR-HULL-CHECK-UNREAD-PASSES-72](ACTOR-HULL-CHECK-UNREAD-PASSES-72.md): The actor model check after a stage lets a model it cannot read through even in its strictest mode, and by default does not measure a model that has no recorded baseline
- [ACTOR-MODELS-WORSE-THAN-V067-72](ACTOR-MODELS-WORSE-THAN-V067-72.md): 60 reduced actor models measure worse in the outer-hull check than in v0.0.67: more open edges, more of their joins open, thinner limbs or a changed extent
- [ACTOR-VERDICT-END-OTHER-SURFACE-72](ACTOR-VERDICT-END-OTHER-SURFACE-72.md): The whole-model check can count another surface near a part as that part's end, and pass a shortened part in one pose
- [ACTOR-VERDICT-TEAR-UNMATCHED-JOINS-77](ACTOR-VERDICT-TEAR-UNMATCHED-JOINS-77.md): The actor verdict could pass a reduced model with a new opening at one join when a different join opens wider in the original
- [AKULAKHAN-PALE-PANELS-TEXTURE-75](AKULAKHAN-PALE-PANELS-TEXTURE-75.md): In Akulakhan's Chamber some faces of Akulakhan's frame show flat pale grey-pink panels instead of their texture
- [ASH-TREE-HOLES-62](ASH-TREE-HOLES-62.md): The reduced-polygon ash tree in the Ashlands shows holes in its surface
- [ASTIUS-STAIRS-VERTICAL-PLANE-69](ASTIUS-STAIRS-VERTICAL-PLANE-69.md): Astius Hanotepelus' House, Balmora: a dark vertical plane stands across the staircase where the steps should be
- [ATRONACH-FLAME-MESH-62](ATRONACH-FLAME-MESH-62.md): The flame atronach's reduced mesh is broken and it has no flames
- [AW-20260928-21](AW-20260928-21.md): Exterior Census door/wall overlap
- [AW25-02](AW25-02.md): Dry valleys and rises rendered as flooded after coarse terrain conversion
- [BAKE-TELARUHN-ARCH-FLOOR-ABOVE-RAMP-75](BAKE-TELARUHN-ARCH-FLOOR-ABOVE-RAMP-75.md): The collision built for Tel Aruhn's great arch stands about 55 units above the spiral ramp where the ramp passes through it, higher than a step
- [BALMORA-GROUND-DENTS-51](BALMORA-GROUND-DENTS-51.md): Sharp V-shaped dents in Balmora s ground beside the canal wall (cell -3,-2), reported by the maintainer as back
- [BALMORA-TEMPLE-GEOMETRY-29](BALMORA-TEMPLE-GEOMETRY-29.md): Balmora Temple lower rooms: missing walls and floors, collision holes
- [BSP-LIGHT-01](BSP-LIGHT-01.md): Vodunius face lightmap range exceeded its lighting lump
- [BUILD-INTERIOR-INDEX-ROUTED-33](BUILD-INTERIOR-INDEX-ROUTED-33.md): Full build stops in the interior stage: the prison ship collision index expects a convex-piece chain, but the converter now routes large standing hulls
- [BUILD-SEYDA-OCEAN-FLOOR-40](BUILD-SEYDA-OCEAN-FLOOR-40.md): Expanded Seyda ocean terrain collapses onto the fixed BSP seal
- [BUILD-SOLSTHEIM-LAND-FIT-GROUND-HOLE-76](BUILD-SOLSTHEIM-LAND-FIT-GROUND-HOLE-76.md): The terrain fit left one point of Solstheim's ground without a ground face, and the build stopped
- [CANDLESTICK-CANDLES-FLOAT-67](CANDLESTICK-CANDLES-FLOAT-67.md): The candles of the three-candle Silver Candlestick do not touch the holder and seem to float
- [CAVERN-SHRINE-WHITE-COLUMN-72](CAVERN-SHRINE-WHITE-COLUMN-72.md): In the Facility Cavern a solid white column is drawn above the Sixth House shrine, where a blue-green steam and a mist are placed
- [CENSUS-SHELF-PLATE-BAKED-67](CENSUS-SHELF-PLATE-BAKED-67.md): Census and Excise Office: a plate on the bookshelf is drawn as part of the room and cannot be taken, although in the original it is a separate item
- [CHIM-CAVE21-NONCONVEX-FACE-48](CHIM-CAVE21-NONCONVEX-FACE-48.md): The cave piece shared by in_moldcave_21, in_mudcave_21, in_pycave_21 and in_lavacave_21 has a non-convex face, so its collision falls back to the piece chain in every room that uses it
- [CHIM-COLLISION-ROOM-FILLED-54](CHIM-COLLISION-ROOM-FILLED-54.md): One convex collision piece fills the room above a floor of the same mesh: seven trapdoors and a Redoran hut door cannot be used
- [CHIM-DOCK-TERRAIN-SEAM-47](CHIM-DOCK-TERRAIN-SEAM-47.md): A pale sliver gap shows where a dock end meets the ground (Bitter Coast, cell -5,-6)
- [CHIM-DOOR-TERRAIN-COARSE-54](CHIM-DOOR-TERRAIN-COARSE-54.md): The 128-unit terrain tiles bridge the dip a door sits in: two Dwemer doors have ground 170 to 190 units above the threshold
- [CHIM-ROCKS-OPEN-SHELLS-43](CHIM-ROCKS-OPEN-SHELLS-43.md): Several rock meshes on CHIM do not close up: open faces where the rock should be solid
- [CHIM-ROOM-LAVA-TOP-ROUNDING-48](CHIM-ROOM-LAVA-TOP-ROUNDING-48.md): A lava room was kept as a room map: the pool top compared rounded (record -66.55, brush -66.56)
- [CHIM-STRIDER-SCALED-SEAMS-36](CHIM-STRIDER-SCALED-SEAMS-36.md): Seyda Neen's silt strider (scale 0.89 variant) still shows open seams; Balmora's (scale 1.0) is closed
- [CHIM-TERRAIN-DIAGONAL-40](CHIM-TERRAIN-DIAGONAL-40.md): Terrain triangle diagonals differ from the OpenMW 0.48 reference
- [CHIMNEY-CLEAR-TEXTURE-DRAWN-GREY-72](CHIMNEY-CLEAR-TEXTURE-DRAWN-GREY-72.md): Two Caldera chimneys draw grey steam puffs, although the original's particle texture for their smoke decodes as fully transparent, so the original may show no smoke there
- [CONVERT-COLLISION-FALLBACK-32](CONVERT-COLLISION-FALLBACK-32.md): Five Balmora meshes fall back to a collision union in qbsp
- [CONVERT-DEGENERATE-FACES-32](CONVERT-DEGENERATE-FACES-32.md): The converter writes degenerate faces (no area, slivers, repeated vertices)
- [CONVERT-FACE-PLANE-32](CONVERT-FACE-PLANE-32.md): Converter takes a merged face's plane from its first three vertices
- [CONVERT-FACE-WINDING-32](CONVERT-FACE-WINDING-32.md): Six prison faces are wound opposite to their plane side
- [CONVERT-MERGE-NONPLANAR-32](CONVERT-MERGE-NONPLANAR-32.md): Merged polygons can be slightly non-planar (up to about 0.05 units)
- [CONVERT-QHULL-FLAT-32](CONVERT-QHULL-FLAT-32.md): Collision building fails on a flat mesh (chitin shortbow)
- [CONVERT-TEXCOORD-RANGE-32](CONVERT-TEXCOORD-RANGE-32.md): Converter does not check the 16-bit texture-coordinate range
- [CRASH-BMODEL-NO-EDGES-CAVERN-72](CRASH-BMODEL-NO-EDGES-CAVERN-72.md): The game stops with "no edges in bmodel" when Dagoth Ur is struck down in the Facility Cavern
- [CREATURE-MESH-HOLES-62](CREATURE-MESH-HOLES-62.md): The Alit model has a hole in its upper torso, and the inspect line shows health 0.0 while it fights
- [EXPANSION-ROOMS-REFUSED-66](EXPANSION-ROOMS-REFUSED-66.md): Seven expansion rooms are not converted: the room stage refuses them
- [EXTENT-RATIO-ROUNDED-BEFORE-LIMIT-77](EXTENT-RATIO-ROUNDED-BEFORE-LIMIT-77.md): The outer measures check rounded the size ratios before comparing them with the limit
- [EXTENTS-RULE-OLD-INTERIORS-32](EXTENTS-RULE-OLD-INTERIORS-32.md): The v0.0.32 extent rule breaks the lightmaps of interiors converted before the grid fix
- [GEO-01](GEO-01.md): Giant mushroom cap gaps after material-wise mesh reduction
- [GEO-03](GEO-03.md): Canonical clipping stored reversed-winding fragments
- [GHOSTFENCE-NO-ANIMATION-46](GHOSTFENCE-NO-ANIMATION-46.md): The Ghostfence's shimmering curtain does not move: its texture scroll is dropped by the converter
- [HAIR-VERDICT-NO-END-MEASURE-72](HAIR-VERDICT-NO-END-MEASURE-72.md): The hair check of the model bake has no length measure, so a hair shortened by less than one unit passes it
- [HAMMOCK-CANVAS-NOT-DRAWN-70](HAMMOCK-CANVAS-NOT-DRAWN-70.md): In the Ulummusa mine the hammocks are drawn as their frame only: the cloth between is missing
- [HEAD-CULL-DROPS-PARTLY-SEEN-FACE-77](HEAD-CULL-DROPS-PARTLY-SEEN-FACE-77.md): A facial triangle with an exposed strip under the hair could be removed, leaving a hole the seam stop passed
- [HELD-BLADE-EDGE-ON-61](HELD-BLADE-EDGE-ON-61.md): A held weapon seen edge-on from behind in third person shows only its hilt: the thin blade draws no pixels
- [HORS-SUPER-SEAMS-OPEN-78](HORS-SUPER-SEAMS-OPEN-78.md): With the super test preset loaded, open seams show on the character
- [HULL-RATCHET-MISSES-SEAM-CLEARANCE-77](HULL-RATCHET-MISSES-SEAM-CLEARANCE-77.md): The actor hull comparison could pass a model whose seams opened wider or whose clearance shrank
- [INTERIOR-HULL-CHAIN-33](INTERIOR-HULL-CHAIN-33.md): The Arena Pit's main structure collides through one chain of 36,545 clipnodes; every trace in the room walks it
- [LAVA-POOL-NOT-LAVA-NAMED-66](LAVA-POOL-NOT-LAVA-NAMED-66.md): The hot-oil pools of two Sotha Sil rooms were refused as lava pools without upward lava faces, so both rooms were not converted
- [LIGHTMAP-GRID-31](LIGHTMAP-GRID-31.md): Some baked lightmaps sit one sample row or column off
- [LIGHTMAP-TAIL-31](LIGHTMAP-TAIL-31.md): Interior lightmap: the last face points past the end of the lighting lump
- [MESH-EBONHEART-DRAGON-PEDESTAL-42](MESH-EBONHEART-DRAGON-PEDESTAL-42.md): Ebonheart: the Imperial dragon statue floats; its converted model starts 236 units above its origin, nothing below
- [MESH-EXTENT-GRID-31](MESH-EXTENT-GRID-31.md): Grid-exact mesh faces exceed the 256-texel surface limit on the 68040
- [MESH-LOD-OPEN-SEAMS-33](MESH-LOD-OPEN-SEAMS-33.md): Static mesh reduction pulls open parts apart: the Silt Strider's hull shows the sky through its shell seams
- [MESH-LOD-TORN-MESHES-33](MESH-LOD-TORN-MESHES-33.md): Island-wide seam audit: 49 reduced meshes tear their seams (town flora, rocks, the arrival ship)
- [MESH-MUCKSPUNGE-SEAM-43](MESH-MUCKSPUNGE-SEAM-43.md): A muckspunge shows a black six-sided seam line across its top
- [MESH-REDUCTION-SEAMS-62](MESH-REDUCTION-SEAMS-62.md): Reduced actor models lose seams and thin their limbs, and nothing compared them with the original
- [MESH-VIVEC-CAP-GAP-38](MESH-VIVEC-CAP-GAP-38.md): Vivec giant mushroom cap has a visible opening
- [MESHOPT-SEAM-GATE-RETURNS-FAILING-77](MESHOPT-SEAM-GATE-RETURNS-FAILING-77.md): The mesh reducer's whole-model seam check can keep a reduced result with a new opening when the reduction removed the points where another part was attached
- [MIST-STATIC-WHITE-SCREEN-79](MIST-STATIC-WHITE-SCREEN-79.md): In a dark tomb the mist is drawn as upright screens of bright white dots
- [NPC-GALLERY-SPIKE-33](NPC-GALLERY-SPIKE-33.md): One gallery model has a vertex 12 units outside its source shape (simplifier spike)
- [NPC-HAIR-STRAND-BYTE-GRID-72](NPC-HAIR-STRAND-BYTE-GRID-72.md): Resident models: a hair strand thinner than one step of the model's vertex grid loses part of its outline after the encoding, even unreduced, because the rounding turns some of its triangles over
- [NPC-HEAD-FLOOR-DROPPED-SILENTLY-72](NPC-HEAD-FLOOR-DROPPED-SILENTLY-72.md): Character bake: when a head's minimum share does not fit beside a hair kept whole, the bake splits the budget again without the minimum and the head falls to a few dozen triangles, with no message
- [NPC-JOINT-GAPS-33](NPC-JOINT-GAPS-33.md): NPC bodies open at the joints: each body part is reduced on its own and pulls back from the part it meets
- [NPC-WAIST-GEOMETRY-69](NPC-WAIST-GEOMETRY-69.md): Sugar-Lips Habasi's hip and waist are drawn as a stiff flat many-sided plate instead of the body and clothing shape
- [OUTER-HULL-DEAD-POSE-AGAINST-STANDING-72](OUTER-HULL-DEAD-POSE-AGAINST-STANDING-72.md): The actor model check after a stage measures a body that starts dead, baked lying in its death pose, against the original standing, so every such body fails on the check's own fault
- [PRISON-SHIP-TABLE-DARK-TRIANGLE-67](PRISON-SHIP-TABLE-DARK-TRIANGLE-67.md): A large dark triangle lies across the table in the prison ship hold
- [REDUCE-FALLBACK-UNLOCKS-SEAMS-72](REDUCE-FALLBACK-UNLOCKS-SEAMS-72.md): When the protected seams of an actor model part exceed its face budget, some fallback paths of the reduction drop the seam locks and retry, and the later checks only warn, accept a recorded failure or allow an override
- [REDUCE-TWO-SIDED-SHEET-KEPT-WHOLE-72](REDUCE-TWO-SIDED-SHEET-KEPT-WHOLE-72.md): Coupled actor reduction: a part whose triangles are all repeated with the opposite winding is never reduced, so the black bear's head keeps its 2,568 faces and the body is cut from 970 faces to 104
- [ROCK-DRAWN-LOWER-THAN-ITS-SHAPE-79](ROCK-DRAWN-LOWER-THAN-ITS-SHAPE-79.md): Large rocks outdoors are drawn lower than the original's shape, so people and creatures on them stand in the air
- [ROOM-EFFECT-MODEL-NO-TRIANGLES-66](ROOM-EFFECT-MODEL-NO-TRIANGLES-66.md): A summoning effect model without drawn triangles refused the whole Dome of Sotha Sil room
- [ROUTED-HULL-NODE-ORDER-33](ROUTED-HULL-NODE-ORDER-33.md): A routed standing hull can start above nodes it reaches; the engine stops with "SV_RecursiveHullCheck: bad node number"
- [SEAM-AUDIT-IGNORES-RIM-TEARS-54](SEAM-AUDIT-IGNORES-RIM-TEARS-54.md): The seam audit reports meshes with torn rims as ok
- [SEAM-STOP-ACCEPTS-THINNED-LIMB-72](SEAM-STOP-ACCEPTS-THINNED-LIMB-72.md): The seam check of the actor model reduction passes a limb pinched to a tenth of its thickness, although another measurement of the same check reports the thinning
- [SEAM-STOP-ENTRY-BYPASSES-FAIL-72](SEAM-STOP-ENTRY-BYPASSES-FAIL-72.md): A model with an extra-faces entry passes the seam check whatever its geometry, even when the check is set to fail
- [SEYDA-GROUND-BRIDGES-PONDS-69](SEYDA-GROUND-BRIDGES-PONDS-69.md): The coarse terrain of the town map fills in small ponds and dips around the Bitter Coast town, so some lily pads and roots are hidden
- [SEYDA-HOUSE-WINDOWS-LOST-IN-REDUCTION-76](SEYDA-HOUSE-WINDOWS-LOST-IN-REDUCTION-76.md): Some houses and huts of Seyda Neen lack outside windows and other facade details after their models were reduced
- [SHIP-HULL-STRIPS-WRONG-PLANE-79](SHIP-HULL-STRIPS-WRONG-PLANE-79.md): Narrow plank edges of the prison ship's hull have a wrong stored plane, so they can show through the deck as thin lines
- [SKY-GROUND-28](SKY-GROUND-28.md): Rebuilt LAND faces invisible; clouds scroll too fast
- [SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72](SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72.md): Outdoor smoke and steam puffs are drawn as opaque blue-grey blobs of one sprite, without the see-through fade of the original and without each emitter's own colour
- [SOL-GLACIER-ICE-BROWN-SHEER-68](SOL-GLACIER-ICE-BROWN-SHEER-68.md): The Mortrag Glacier's ice draws brown instead of white and shows a sheer vertical drop where the original slopes
- [TEL-NAGA-LOWER-DOOR-SET-DOWN-ABOVE-GROUND-76](TEL-NAGA-LOWER-DOOR-SET-DOWN-ABOVE-GROUND-76.md): Tel Naga Great Hall's lower door sets the player down about 160 units above the ground, and no walk reaches the door
- [TOOL-ALIAS-FRAMES-33](TOOL-ALIAS-FRAMES-33.md): The alias model writer refuses more than 32 frames
- [TOOL-SIMPLIFY-MANIFOLD-32](TOOL-SIMPLIFY-MANIFOLD-32.md): Mesh reduction can return open or non-manifold meshes
- [TOWN-PAVEMENT-WEDGE-62](TOWN-PAVEMENT-WEDGE-62.md): A wedge of pavement sticks up from the street in Suran, the same kind of fault as once seen in Balmora
- [VERDICT-EMBEDDED-LIMB-BODY-RING-72](VERDICT-EMBEDDED-LIMB-BODY-RING-72.md): The actor verdict's width and depth at a cut measure the body's ring, not the limb's, where the limb's faces are a patch of one closed skin
- [VERDICT-END-LIMIT-ABSOLUTE-72](VERDICT-END-LIMIT-ABSOLUTE-72.md): Actor geometry verdict: a part's end may fall up to 1.0 unit short whatever the part's length, so a small claw can lose a fifth of its length and pass
- [VERDICT-END-ROW-PATCH-SLIVER-77](VERDICT-END-ROW-PATCH-SLIVER-77.md): The actor check can report a limb's end as too short when its own labelled faces end in a thin sliver inside a neighbouring part, though the surface there is intact
- [VERDICT-FLAT-LIMB-GIRTH-UNJUDGED-72](VERDICT-FLAT-LIMB-GIRTH-UNJUDGED-72.md): Actor geometry verdict: a limb part whose every cut reads flat on both cross axes has no width or depth judged, and the verdict still counts it as passing
- [VERDICT-IDENTITY-OWN-POSE-BOX-72](VERDICT-IDENTITY-OWN-POSE-BOX-72.md): Model checks: the identity calibration rounds the unreduced source on its own vertex grid, not on the model's, so a thin part can read thinned on the model and kept on the identity by rounding alone
- [VERDICT-INPUTS-UNREAD-MODELS-72](VERDICT-INPUTS-UNREAD-MODELS-72.md): Actor geometry verdict: 51 of a build's actor models cannot be read and stay unverified (33 creatures with an appended humanoid animation table, 13 corpse death poses, a creature without a keyframe file, three residents without a standard skeleton, a person whose hair has no geometry)
- [VERDICT-LIMITED-IGNORES-MAGNITUDE-72](VERDICT-LIMITED-IGNORES-MAGNITUDE-72.md): Whole-model check: a failure the identity calibration also fails at the same measure is called encoding-limited however far below the identity the model is, so a part that is gone reads as the encoding's limit
- [VERDICT-NEIGHBOUR-LOOP-IN-MODEL-RING-77](VERDICT-NEIGHBOUR-LOOP-IN-MODEL-RING-77.md): The actor geometry check counted a neighbouring part's surface into a part's ring, so a thinned torso could pass beside an attached arm
- [VERDICT-RATIO-ROUNDED-BEFORE-LINE-72](VERDICT-RATIO-ROUNDED-BEFORE-LINE-72.md): Actor geometry verdict: a part kept at 79.96 to 79.99 % of the original's width or depth passes the 80 % line, because the share is rounded to three decimals before the comparison
- [VERDICT-REFERENCE-ON-TABLE-SKELETON-77](VERDICT-REFERENCE-ON-TABLE-SKELETON-77.md): The actor check compares a reduced creature with its source posed on the reduced skeleton, so changes from the skeleton reduction are never judged
- [VERDICT-RING-SELECTION-DROPS-SMALL-PART-72](VERDICT-RING-SELECTION-DROPS-SMALL-PART-72.md): Actor geometry verdict: at a cut through a part under about two grid steps across, the drawn outline selection drops segments the encoder's rounding moved toward a neighbouring surface, so the unreduced model fails its own measure there
- [VERDICT-WHOLE-MODELS-NEVER-JUDGED-77](VERDICT-WHOLE-MODELS-NEVER-JUDGED-77.md): Creature models kept whole are never judged by the actor check at the end of the creature bake
- [VERDICT-WINDOW-PLANE-PICKED-BY-CANDIDATE-72](VERDICT-WINDOW-PLANE-PICKED-BY-CANDIDATE-72.md): Actor geometry verdict: each candidate's cut is compared with the original at whichever of nine nearby planes suits it best, so a thinned cut on a tapering part can pass
- [WEREWOLF-FP-CLAWS-CUT-BACK-74](WEREWOLF-FP-CLAWS-CUT-BACK-74.md): In werewolf form the first-person model has nine of its ten claws cut back to the fingertips, and the reduction check passes it
- [WEREWOLF-HEAD-NOT-REDUCED-68](WEREWOLF-HEAD-NOT-REDUCED-68.md): The outer-measures reduction leaves the werewolf's head whole at every target and reports that as a pass
- [WOLVERINE-BANK-LAND-BAKE-75](WOLVERINE-BANK-LAND-BAKE-75.md): West of Wolverine Hall's water door in Sadrith Mora, the built land of the bank differs from the original: faces of 54 to 60 degrees where the original is 42 to 50, and a band of 33 degrees, 10 to 35 units above the original, that a player can stand on up to the dock's corner

Related bugs in other categories:

- [WORLD-SHORE-OPEN-GEOMETRY-38](WORLD-SHORE-OPEN-GEOMETRY-38.md): Shoreline objects show large open sections and thin disconnected edges

<!-- END GENERATED CATEGORY -->
