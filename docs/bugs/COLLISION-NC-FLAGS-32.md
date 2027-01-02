# COLLISION-NC-FLAGS-32: Morrowind no-collision and editor-marker flags (NC, NCC, MRK, AvoidNode) are ignored by the mesh converters

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## Reported 5 times before the fix

- Reported with v0.0.43-dev2 at 2026-10-18 18:42 +0300: maintainer: four red editormarker meshes drawn under a bridge in the West Gash (cells -9,14 and -10,13; refs 481808, 481815; placements 263124, 256282)
- Reported with v0.0.43-dev2 at 2026-10-18 18:45 +0300: maintainer: editor markers in Khuul too; decided: ignored by default wherever placed, filtered out before any rendering
- Reported with v0.0.43-dev2 at 2026-10-18 19:20 +0300: Recorded 18 October 2026: the maintainer saw red editor-marker shapes under the West Gash bridges (cells -9,14, -10,13, -10,14) and in a Khuul longboat.
- Reported with v0.0.43-dev2 at 2026-10-18 20:27 +0300: maintainer: another red editor marker in Vivec Hlaalu canton by the dock (cell 2,-11, local -2255 1067 141); the pick hits the dock ex_v_dock_01
- Reported with v0.0.43-dev2 at 2026-10-18 20:51 +0300: maintainer: another editormarker under a pier/bridge, cell 2,-9 (CHIM placement 25089, ref 474259); fixed in the line (ee7be41), hidden from the next build

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 24 October 2026, in v0.0.48 |
| Last checked | 18 October 2026 17:51 UTC, in v0.0.43-dev2, a report |
| Status reason | Fixed in v0.0.48-dev2; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, in `docs/bugs/bugs.json`. |
| Filed | By someone not recorded, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | By someone not recorded, on 24 October 2026, time not recorded, in v0.0.48; the maintainer's approval not recorded; fixed |
| Where | Mesh converters (prepare_scenery.py collision flags) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.32-dev |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.48-dev2 |
| Severity | medium: Banners, rugs, hooks and waterfalls are solid where Morrowind lets the player pass. |
| Family | Collision shapes and climbing (stairs, ramps, walkways) (`stairs-collision`) |
| Feature | Player movement (`movement`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-08 | v0.0.32-dev1 | filed | - | - | - | - | someone not recorded | - |
| 2026-10-08 | v0.0.32-dev | noticed | - | - | - | - | audit | - |
| 2026-10-18 18:42 +0300 | v0.0.43-dev2 | seen again | - | - | - | - | - | maintainer: four red editormarker meshes drawn under a bridge in the West Gash (cells -9,14 and -10,13; refs 481808, 481815; placements 263124, 256282) |
| 2026-10-18 18:45 +0300 | v0.0.43-dev2 | seen again | - | - | - | - | - | maintainer: editor markers in Khuul too; decided: ignored by default wherever placed, filtered out before any rendering |
| 2026-10-18 19:20 +0300 | v0.0.43-dev2 | seen again | - | - | - | - | - | Recorded 18 October 2026: the maintainer saw red editor-marker shapes under the West Gash bridges (cells -9,14, -10,13, -10,14) and in a Khuul longboat. |
| 2026-10-18 20:27 +0300 | v0.0.43-dev2 | seen again | - | - | - | - | - | maintainer: another red editor marker in Vivec Hlaalu canton by the dock (cell 2,-11, local -2255 1067 141); the pick hits the dock ex_v_dock_01 |
| 2026-10-18 20:51 +0300 | v0.0.43-dev2 | seen again | - | - | - | - | - | maintainer: another editormarker under a pier/bridge, cell 2,-9 (CHIM placement 25089, ref 474259); fixed in the line (ee7be41), hidden from the next build |
| 2026-10-24 | v0.0.48 | fixed | - | - | - | - | someone not recorded | fixed; the maintainer's approval not recorded |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.32-dev
- 2026-10-08: Morrowind collision census: Where Morrowind keeps its collision and how the converter uses it: COLLISION_MESHES.md (docs/COLLISION_MESHES.md).
- 2026-10-18 18:42 +0300: seen again in v0.0.43-dev2: maintainer: four red editormarker meshes drawn under a bridge in the West Gash (cells -9,14 and -10,13; refs 481808, 481815; placements 263124, 256282)
- 2026-10-18 18:45 +0300: seen again in v0.0.43-dev2: maintainer: editor markers in Khuul too; decided: ignored by default wherever placed, filtered out before any rendering
- 2026-10-18 19:20 +0300: seen again in v0.0.43-dev2: Recorded 18 October 2026: the maintainer saw red editor-marker shapes under the West Gash bridges (cells -9,14, -10,13, -10,14) and in a Khuul longboat.
- 2026-10-18 20:27 +0300: seen again in v0.0.43-dev2: maintainer: another red editor marker in Vivec Hlaalu canton by the dock (cell 2,-11, local -2255 1067 141); the pick hits the dock ex_v_dock_01
- 2026-10-18 20:51 +0300: seen again in v0.0.43-dev2: maintainer: another editormarker under a pier/bridge, cell 2,-9 (CHIM placement 25089, ref 474259); fixed in the line (ee7be41), hidden from the next build

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.48-dev2 (22 October 2026)._

<!-- contents start -->
## Contents

- [Reported 5 times before the fix](#reported-5-times-before-the-fix)
- [Timeline](#timeline)
- [Status: 22 October 2026](#status-22-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

_Last updated with AmiWind v0.0.48-dev2 (22 October 2026)._

## Status: 22 October 2026

Fixed in source for v0.0.48-dev2 (branch v0.0.48-authored-collision). The editor-marker part
(MRK, hidden markers) has been repaired since v0.0.43-dev4. The no-collision part (NC*, NCC,
AvoidNode, empty RootCollisionNode) is now one shared rule (`tools/collision_source.py`). Not
built and not checked in game yet. Found by the collision census
([COLLISION_MESHES.md](../COLLISION_MESHES.md)); the maintainer saw the marker part in
v0.0.43-dev2.

Decided for the project, 18 October 2026: Morrowind's editor markers are ignored by default wherever
they are placed. They are filtered out at the builder input, before any rendering, across the whole
island. Marker objects that have a role (a sound or a particle effect) stay as invisible
objects; only the marker shape and its collision are dropped.

## Symptom

Morrowind NIFs mark models that do not block the player with a root `NiStringExtraData`:

- `NC...` (in the base game always `NCO`): no collision;
- `NCC`: camera collision only.

`MRK` hides `Tri EditorMarker` shapes, and `AvoidNode` subtrees are NPC pathfinding avoid
shapes. In the base game 373 NIFs carry `NCO`, 48 `NCC`, 9 `MRK` and 6 have an `AvoidNode`.

The mesh converters read none of them. The flagged models become solid:

- banners, tapestries, rugs (`furn_rug_big_*`), hooks and candles;
- ground flora placed in rooms;
- the Vivec banners (`ex_v_ban_*`) and waterfalls.

Placements that Morrowind does not collide with: Balmora exterior 220 of 1,519, Seyda Neen
exterior 214 of 635, Vivec Arena 109 of 433, Balmora rooms 1,177 of 3,408, Seyda Neen rooms 277
of 1,004.

Editor markers were drawn. In v0.0.43-dev2 the maintainer saw red marker shapes:

- under the West Gash bridges: cell -9,14 reference 481808 (CHIM placement 263124), cell -10,13
  reference 481815 (256282), cell -10,14 reference 481812 (256724), each a `Sound_Boat_Creak00`
  sound activator;
- in a Khuul longboat (cell -9,17): reference 465744 `Sound_Boat_Hull00`, a sound activator
  placed inside the boat `Ex_longboat02` (313081). The boat's own mesh has no marker shape; the
  boat's collision in front of the marker made a click pick the boat.

## Where

`tools/prepare_scenery.py` `model_geometry` and `export_refs`, and every converter that uses them
(towns, Seyda Neen, rooms, census, prison ship, world scenery). Only the flora sprite path
(`tools/prepare_tree_sprites.py` `collision_metadata`) honours `NC`/`NCO`; it does not know
`NCC`.

The editor markers reached the drawn scenery through `tools/import_town.py`
`split_references` (the source stage of every CHIM town and region frame). It left out only models
named `marker_*`, so `EditorMarker.nif` and the other MRK models went through.

## How it happened

The converter only distinguishes visual and `RootCollisionNode` triangles; the root string flags
were never read. The marker rule was a name test (`marker_*`), repeated with small differences
in each converter, never the rule the game uses.

## Why it was not caught

No comparison with Morrowind's collision rules (OpenMW
`components/nifbullet/bulletnifloader.cpp` `handleRoot`) existed until this census. No check
looked for marker shapes in a built world.

## Reproduction

List the root `NiStringExtraData` strings of each placed model. Every model with `NC*` is
converted with a solid collision proxy (`collision_pieces` without `collision_none`).

Editor markers: before the repair, a CHIM frame of any cell with a sound activator (for example
West Gash -9,14) placed `meshes/editormarker.nif` in its scenery index.

## Repair

Editor markers (v0.0.43-dev4). The rules are learned from OpenMW 0.51 and written as our own code
in one place, `src/mwad/markers.py`:

- rule from OpenMW `components/misc/resourcehelpers.cpp` (`isHiddenMarker`, used by
  `apps/openmw/mwworld/scene.cpp`): the placed objects `NorthMarker`, `PrisonMarker`,
  `DivineMarker` and `TempleMarker` have no model;
- rule from OpenMW `components/nifosg/nifloader.cpp`: a root `MRK` string hides the model's
  shapes named `Tri EditorMarker...` (any case);
- rule from OpenMW `components/nifbullet/bulletnifloader.cpp`: the same shapes leave the
  collision too; a `RootCollisionNode` stays (the invisible walls `EditorMarker_box_01/02`).

`TravelMarker` and `DoorMarker` are never placed in the masters; door and travel destinations live
in the doors' own records, which the builder already reads.

Where the rule is applied:

- `model_geometry` (the NIF reader of every converter) drops the marker shapes from the drawn and
  the collision geometry. A model left with nothing to draw stops with a named error;
- `tools/editor_markers.py` classifies each placement before any conversion. A marker placement
  leaves the drawn scenery and stays as a deferred record with its role: sound emitter, effect
  emitter, collision marker, script marker or hidden marker. Used by `import_town.split_references`
  (every CHIM town and region frame and the footprint probe) and the world survey; the room
  converter (`mwad.interior.omission_reason`) also refuses the hidden markers by id;
- the source stage writes `emitters.json`: one row per kept invisible marker (reference, cell,
  position, kind, object, script, sound and sound file, volume and ranges from the sound record,
  effect mesh). The engine does not use it yet; it is for the ambient sound and particle work.
  The table is built from the player's own game data and lives only in the build output;
- `export_refs` refuses a hidden marker, and after each scenery export the source stage checks that
  no placement is a marker and no model kept a marker shape (`require_none_drawn`). Either stops
  the stage and names the reference.

The invisible chargen walls keep working as before: `tools/prepare_character.py` reads them from
the master as collision boxes.

No-collision flags (v0.0.48-dev2, with COLLISION-RCN-SCOPE-32, in `tools/collision_source.py`;
rules from OpenMW 0.51 `bulletnifloader.cpp` `handleRoot`):

- a root string starting with `NC` (any case) is nonsolid; `NCC` (camera collision only in
  OpenMW) is nonsolid for the player, since AmiWind has no camera collision;
- an empty root `RootCollisionNode` is nonsolid;
- `AvoidNode` subtrees never collide.

A correction to the symptom above: since at least v0.0.38 the mesh converters already made `NCO`
models nonsolid (`prepare_scenery.source_collision_metadata`, read by
`prepare_mesh_bsp._prepare_model`). What stayed solid was `NCC`: 48 models (tapestries,
`furn_rug_big_*`, the `furn_c_t_*` sign plaques). Rooms lose these solids (Balmora rooms 667
placements, Seyda rooms 74), so the actor-ground gate of the next build covers them.
`--collision-source profile` keeps the rule before for A/B.

## Verification

Editor markers, island-wide census of the original data (`tools/editor_markers.py census`, all
three masters): 4,705 marker placements in 177 exterior and 1,313 interior cells:

| Kind | Placements | Exterior | Interior |
| --- | ---: | ---: | ---: |
| Sound emitter (a script plays a looped sound) | 2,565 | 200 | 2,365 |
| Effect emitter (mist, steam, Ghostgate particles, water spray) | 778 | 421 | 357 |
| Hidden marker (north, prison, divine, temple) | 1,318 | 19 | 1,299 |
| Collision marker (invisible wall) | 30 | 24 | 6 |
| Script marker (script only) | 14 | 6 | 8 |

Every sound emitter names its sound record. 9 NIFs carry `MRK`. In each one the only drawn shape is
the marker, so no ordinary mesh loses a shape. The four reported references are sound emitters in
the emitter table. Synthetic tests in `tests/test_editor_markers.py`. In-game check of the West
Gash bridges and Khuul on the next build: pending.

No-collision flags, census of the base game's 5,798 `Morrowind.bsa` NIFs with the new rule
(read only, 22 October 2026): 421 nonsolid (373 `NCO`, 48 `NCC`); against the rule before, only
the 48 `NCC` models change; no model loses its nonsolid mark; no root `RootCollisionNode` is
empty; the six `AvoidNode` shapes are in the `in_lava_*` pools. Unit tests on synthetic NIFs:
`tests/test_collision_source.py` (NC, NCO, nco, NCC, NCCamera, MRK, AvoidNode, empty
`RootCollisionNode`). In-game check pending (no build made).

## Prevention

- one rule (`src/mwad/markers.py`) and one classifier (`tools/editor_markers.py`) for every
  converter path, tested on synthetic NIFs;
- the source-stage check `require_none_drawn` and the run check `tools/editor_markers.py
  check-built RUN` fail when a built world would draw a marker;
- the emitter table has a schema (`validate_emitters`), checked when it is written.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Collision shapes and climbing (stairs, ramps, walkways) (`stairs-collision`). Convex collision proxies invent steep faces or bury authored surfaces; Morrowind collides with authored geometry (step up 34 units, slope up to 46 degrees). Rule: follow_original_stair_rules plus a walkability gate. See [families](README.md#families).

- [BUILD-ACTOR-GATE-CHIM-FRAMES-36](BUILD-ACTOR-GATE-CHIM-FRAMES-36.md): The actor placement gate ignores CHIM frame residents: a CHIM-only build fails with no actors, and a blocked frame resident passes silently
- [BUILD-FLORA-STAIR-PLATES-BUDGET-36](BUILD-FLORA-STAIR-PLATES-BUDGET-36.md): The stair-plate collision rules raised a legacy open-world map past the BSP clip-node limit: world-flora failed on vf0779 (33,172 aggregate clipnodes > 32,767)
- [BUILD-HULL-ROUTE-BUDGET-33](BUILD-HULL-ROUTE-BUDGET-33.md): Routed standing hulls with copies overflow a legacy map's shared clipnode budget
- [BUILD-ROUTED-FLORA-RESERVE-33](BUILD-ROUTED-FLORA-RESERVE-33.md): Routed standing hulls push a legacy open-world map past the flora collision reserve: the full build stops in world-flora (vf0779)
- [BUILD-STAIR-FLAG-INERT-32](BUILD-STAIR-FLAG-INERT-32.md): The stair rule build option does nothing in v0.0.32
- [BUILD-STAIR-WALK-BRUTE-FORCE-46](BUILD-STAIR-WALK-BRUTE-FORCE-46.md): The builder walks every step of the island to find out whether its own collision can be walked, an answer the game data already holds
- [CHIM-HULL-STAIR-EDGE-33](CHIM-HULL-STAIR-EDGE-33.md): With the qbsp-compiled terrain hull on Balmora's regular ground, one flight of stairs fails at a chunk edge
- [CHIM-HULL-SURFACE-RESURVEY-48](CHIM-HULL-SURFACE-RESURVEY-48.md): The v0.0.48-dev2 build stopped at the collision surface gate in Balmora: the gate measured treads stair method 1 removed, and the hull-surface table was measured under the old collision defaults
- [CHIM-ROOM-CLIP-DRAWN-BOX-48](CHIM-ROOM-CLIP-DRAWN-BOX-48.md): A CHIM room's runtime collision skips a placement by its drawn box, and a store model's hull can reach past that box
- [CHIM-SEYDA-EXPANDED-STAIRS-40](CHIM-SEYDA-EXPANDED-STAIRS-40.md): Expanded Seyda CHIM frame fails stair walks at two original references
- [CHIM-SOLSTHEIM-HULL-SURFACE-64](CHIM-SOLSTHEIM-HULL-SURFACE-64.md): The CHIM collision surface check refuses 25 Bloodmoon meshes that are not in its measured table
- [CHIM-SOLSTHEIM-STAIR-CHECK-64](CHIM-SOLSTHEIM-STAIR-CHECK-64.md): The geometric stair check fails on three Bloodmoon meshes
- [CHIM-STAIR-COLLISION-MESH-47](CHIM-STAIR-COLLISION-MESH-47.md): Stair collision method 1: a stairway collision mesh per flight, proven by a geometric check instead of a walk
- [CHIM-STAIR-GATE-POOL-BROKEN-42](CHIM-STAIR-GATE-POOL-BROKEN-42.md): The CHIM stair gate of a whole-Vivec MiniWind stopped the build: a walk worker was killed
- [CHIM-STAIR-METHOD1-UNFIXED-48](CHIM-STAIR-METHOD1-UNFIXED-48.md): Stair collision method 1 cannot yet make 11 meshes' flights pass the geometric stair check (ships, shipwreck, silt strider, tent, Daedric ruins and four buildings)
- [CHIM-VIVEC-DOCK-WALKWAY-43](CHIM-VIVEC-DOCK-WALKWAY-43.md): The player cannot climb the walkway at the Vivec Hlaalu canton dock and gets stuck
- [CHIM-VOS-TEMPLE-WALKWAY-41](CHIM-VOS-TEMPLE-WALKWAY-41.md): Vos walkway stair starts inside the Velothi temple's collision and fails the stair gate
- [COLLISION-CONVEX-LOSS-32](COLLISION-CONVEX-LOSS-32.md): Convex collision proxies lose and invent authored surfaces
- [COLLISION-DISPARITY-WORLDWIDE-64](COLLISION-DISPARITY-WORLDWIDE-64.md): Collision data is far larger and deeper than the drawn meshes across the game
- [COLLISION-HULL-CHAINS-33](COLLISION-HULL-CHAINS-33.md): 183 brush models across the island collide through standing-hull chains 512 to 31,659 clipnodes deep
- [COLLISION-ICEBERG-CLIPNODE-BUDGET-67](COLLISION-ICEBERG-CLIPNODE-BUDGET-67.md): The two icebergs of the Mortrag Glacier cannot be converted: their collision is over the clipnode budget
- [COLLISION-OPEN-ROOM-CLASS-75](COLLISION-OPEN-ROOM-CLASS-75.md): Other models may have open passages or rooms filled in by a single collision piece, as Ghostgate's passage was
- [COLLISION-RCN-SCOPE-32](COLLISION-RCN-SCOPE-32.md): Authored collision meshes (RootCollisionNode) are used by some converters only
- [COLLISION-ROUTE-NO-SPLIT-36](COLLISION-ROUTE-NO-SPLIT-36.md): Routed standing hulls of dense flora (kelp, kreshweed) stay one chain 277-305 clipnodes deep: the router finds no cut, so the cell stays hull-pending
- [COLLISION-SEYDA-PREVIEW-BYPASS-32](COLLISION-SEYDA-PREVIEW-BYPASS-32.md): The legacy Seyda Neen preview builds its own convex collision
- [COLLISION-STAIR-SLOPE-32](COLLISION-STAIR-SLOPE-32.md): Convex collision proxies make stairs unclimbable
- [COLLISION-TRACE-COST-33](COLLISION-TRACE-COST-33.md): Movement traces near large models walk long standing-hull chains: tens of ms per trace on a slow 68040 (emulator-relative)
- [COLLISION-TRACE-LIMIT-ROUTED-ROOM-36](COLLISION-TRACE-LIMIT-ROUTED-ROOM-36.md): The tool collision tracer stops on the Vivec Arena Pit's routed hull (visit limit), so its start spot cannot be traced
- [DOOR-ARRIVAL-CLOSED-CORNER-EIGHT-PLATES-79](DOOR-ARRIVAL-CLOSED-CORNER-EIGHT-PLATES-79.md): The lower door out of the Eight Plates in Balmora can set the player into a closed corner next to the street lamp
- [DOOR-USE-COLLISION-EXPANSIONS-68](DOOR-USE-COLLISION-EXPANSIONS-68.md): 13 exterior entrances of Solstheim and Mournhold cannot be reached in the converted collision: no standing spot at the threshold, or the door out of the use reach
- [GHOSTFENCE-PANEL-SEALS-GATE-PASSAGE-79](GHOSTFENCE-PANEL-SEALS-GATE-PASSAGE-79.md): The Ghostfence's panel inside Ghostgate is solid across the gate's passage, so the player cannot walk through the gate with both portcullises raised
- [GHOSTGATE-PASSAGE-SEALED-HULL-75](GHOSTGATE-PASSAGE-SEALED-HULL-75.md): The collision of Ghostgate's gate building closes the passage between its two gates, so the player cannot walk through it even with both gates raised
- [HEART-CHAMBER-FLOOR-FALL-THROUGH-75](HEART-CHAMBER-FLOOR-FALL-THROUGH-75.md): Akulakhan's Chamber: the player falls through the ground beside the Heart when crossing the rope bridge to it
- [HULL-SURFACE-TENT03-MISSING-57](HULL-SURFACE-TENT03-MISSING-57.md): The collision surface table left out one Ashlander yurt (ex_ashl_tent_03): its walkable collision lay 64 units under its convex pieces
- [OBJECT-SOLID-PAST-FIRST-LOOK-79](OBJECT-SOLID-PAST-FIRST-LOOK-79.md): Many objects are solid further out than the engine first looks, and a walker who gets into that edge is held fast
- [PELAGIAD-STAIRS-STUCK-67](PELAGIAD-STAIRS-STUCK-67.md): A stairway up in Pelagiad cannot be climbed: the player gets stuck on it
- [PENUMBRA-ICE-WALL-NO-PASSAGE-68](PENUMBRA-ICE-WALL-NO-PASSAGE-68.md): After the ice wall of the Halls of Penumbra breaks, the player cannot get past it into the chamber behind it
- [PLAYER-STUCK-BESIDE-NPC-SHACK-72](PLAYER-STUCK-BESIDE-NPC-SHACK-72.md): In a small Khuul shack the player stays stuck in one spot beside the person who lives there
- [RECIPE-ROW-MOVES-COLLISION-57](RECIPE-ROW-MOVES-COLLISION-57.md): A mesh reduction row changed the Imperial ship's collision: the dev4 build stopped at the collision surface gate in Vivec City (64 units)
- [RED-MOUNTAIN-SLOPE-TOO-STEEP-51](RED-MOUNTAIN-SLOPE-TOO-STEEP-51.md): Red Mountain (cell 2,7): a slope too steep to walk up, the player cannot go forward
- [ROOM-PYLON-ROOF-48](ROOM-PYLON-ROOF-48.md): Grand Inquisitor and Tamira Vian (Hall of Processing) stand inside collision: a convex piece of ex_stronghold_pylon01 slopes 14 units over the floor they stand on
- [ROOM-ROOF-RULE-MISSES-FOREIGN-DECK-76](ROOM-ROOF-RULE-MISSES-FOREIGN-DECK-76.md): The room collision's roof rule misses a convex piece standing over a deck that other triangles of the same mesh make
- [ROOM-TOOLS-TRACE-TURNED-HULL-76](ROOM-TOOLS-TRACE-TURNED-HULL-76.md): The room-actor bake and the start and arrival checks trace a turned room placement by its rotated stored hull, where the game traces the model's piece table
- [ROOM-X-MESH-ROOF-SURVEY-48](ROOM-X-MESH-ROOF-SURVEY-48.md): 57 more exterior meshes placed in rooms have a convex collision piece standing more than a step over their own floor
- [ROUTE-TRACE-HULL-SLIVER-DSTEPS-77](ROUTE-TRACE-HULL-SLIVER-DSTEPS-77.md): On the road from Balmora to Vivec, one set of stairs carries an extra narrow piece in its built collision that its own original collision shape lacks, so the route planner refuses the path there
- [ROUTE-WALK-GHOSTGATE-PORTCULLIS-77](ROUTE-WALK-GHOSTGATE-PORTCULLIS-77.md): A route walk through Ghostgate stops at the closed portcullis south of the gate switch
- [SEYDA-BLOCK-31](SEYDA-BLOCK-31.md): Invisible obstacle blocks the path on a Seyda Neen slope
- [SEYDA-CROSSROADS-PLAYER-STUCK-72](SEYDA-CROSSROADS-PLAYER-STUCK-72.md): The player stays stuck beside the crossroads signpost north of Seyda Neen after a debug teleport there
- [STAIR-DETECT-POSITION-41](STAIR-DETECT-POSITION-41.md): Stair step detection depends on where a frame puts the placement: a few borderline steps are found in one frame's copy and not in another's
- [STAIR-FLIGHT-CORE-SPLIT-41](STAIR-FLIGHT-CORE-SPLIT-41.md): The stair gate marks flights per 1024-unit core: a flight that crosses a core line loses its flight mark, so its failures do not stop a build
- [STAIR-ORIGIN-IN-TERRAIN-24](STAIR-ORIGIN-IN-TERRAIN-24.md): stairs10: the reported stuck position at -685,+619,141 lies inside the terrain
- [STAIRS-ADDAMASARTUS-32](STAIRS-ADDAMASARTUS-32.md): A low step in the Addamasartus cave is blocked
- [STAIRS-BALMORA-B01-32](STAIRS-BALMORA-B01-32.md): A Balmora Hlaalu house staircase cannot be approached from below
- [STAIRS-BALMORA-WESTSOUTH-32](STAIRS-BALMORA-WESTSOUTH-32.md): A Hlaalu hall staircase in a Balmora interior has no clear foot
- [STAIRS-EBONHEART-CHIM-36](STAIRS-EBONHEART-CHIM-36.md): Three Ebonheart flights fail the CHIM stair gate in the whole-city Vivec frame
- [STAIRS-MOLAG-ACCESS-38](STAIRS-MOLAG-ACCESS-38.md): Tel Uvirith walkway step and door stairs block normal walking
- [STAIRS-SEYDA-LIGHTHOUSE-32](STAIRS-SEYDA-LIGHTHOUSE-32.md): Seyda Neen lighthouse stairs are blocked (outside and inside)
- [STAIRS-SEYDA-WAREHOUSE-32](STAIRS-SEYDA-WAREHOUSE-32.md): A spiral stair in the Seyda Neen warehouse tower is blocked
- [STAIRS-VIVEC-ROOMS-JOINT-36](STAIRS-VIVEC-ROOMS-JOINT-36.md): Six flight steps in three Vivec rooms are blocked where one stair piece meets the next
- [STEP-MOVEMENT-OPENMW-RULES-48](STEP-MOVEMENT-OPENMW-RULES-48.md): The player steps by Quake's rules, not Morrowind's, so stairs are proven by walks instead of by rule
- [STEP-RISER-34-TO-35-NOT-CLIMBED-78](STEP-RISER-34-TO-35-NOT-CLIMBED-78.md): A step between 34 and 35 units high is not climbed from a standstill
- [TERRAIN-COLLISION-ABOVE-LAND-STEEP-BAND-75](TERRAIN-COLLISION-ABOVE-LAND-STEEP-BAND-75.md): West of Citadel Vemynal (cell -1,9) the converted ground stands up to 200 units above the original land and is too steep to walk up where the original slope is walkable
- [TERRAIN-TRAP-29](TERRAIN-TRAP-29.md): v0.0.29-dev1: Player reportedly stuck on rocks beside structures
- [TERRAIN-WALKABLE-BELOW-LAND-76](TERRAIN-WALKABLE-BELOW-LAND-76.md): The converted ground can sink more than a step below the original terrain under mounds, so a walkway placed at the original height starts above the player's reach
- [TREE-COLLISION-ON-PATHGRID-70](TREE-COLLISION-ON-PATHGRID-70.md): A large Bitter Coast tree's collision lies across path grid links the residents walk past it (Seyda Neen)
- [VIVEC-ARENA-ACTORS-32](VIVEC-ARENA-ACTORS-32.md): Five Vivec Arena residents fail the actor placement gate
- [VIVEC-ARENA-TP-ARRIVAL-32](VIVEC-ARENA-TP-ARRIVAL-32.md): dbg tp vivec_arena leaves the player at the frame origin under the water
- [VIVEC-TEMPLE-STAIRS-33](VIVEC-TEMPLE-STAIRS-33.md): Palace steps and High Fane quarter flights fail the stair gate on the CHIM Vivec Temple frame
- [WALK-HELD-BY-ALMOST-FLAT-FLOOR-79](WALK-HELD-BY-ALMOST-FLAT-FLOOR-79.md): A character who walks slowly can be held in place by a floor that rises by a tenth of a degree
- [WALK-PLAN-DROPS-CELL-BEHIND-BORDER-79](WALK-PLAN-DROPS-CELL-BEHIND-BORDER-79.md): The automated walk loses the way down from a walkway when it has just crossed a cell border
- [WALK-PLAN-STEPS-INTO-HOLLOW-79](WALK-PLAN-STEPS-INTO-HOLLOW-79.md): The automated walk plans across a deep gap between level floor points and is stuck in it
- [WALK-TRACE-VISIT-GUARD-FOUNTAIN-68](WALK-TRACE-VISIT-GUARD-FOUNTAIN-68.md): The offline collision tracer gives up on traces through the fountain beside Mournhold's ladder down to Bamz-Amschend: its visit guard ends the trace
- [WOLVERINE-STAIRS-FOOT-SOLID-75](WOLVERINE-STAIRS-FOOT-SOLID-75.md): At the foot of Wolverine Hall's outer wall stairs, by its water door in Sadrith Mora, the built collision is solid up to about 230 units over a strip about 80 units wide where the original has open floor at 73
- [WORLD-SLOPE-STUCK-38](WORLD-SLOPE-STUCK-38.md): Player reports being stuck beside Ashlands terrain

<!-- END GENERATED CATEGORY -->
