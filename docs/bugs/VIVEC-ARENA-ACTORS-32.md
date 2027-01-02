# VIVEC-ARENA-ACTORS-32: Five Vivec Arena residents fail the actor placement gate

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 2 January 2027, in v0.0.79 |
| Last checked | 24 December 2026, in v0.0.76-dev3, a build, the fault not seen (time not recorded) |
| Status reason | Not seen or checked since v0.0.76-dev3 (3 releases); the last look: a confirmation (confirmed by a build), 24 December 2026. |
| Filed | By a build check, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | Not closed |
| Where | Vivec Arena preview, five residents and canton collision |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.32-dev1 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.32-dev1, v0.0.36-dev3 (last seen) |
| Severity | high: Residents float or are buried and canton bodies are missing in view; the gate blocks the build. |
| Family | Collision shapes and climbing (stairs, ramps, walkways) (`stairs-collision`) |
| Feature | AmiWind's extras: the arena, DemoWind and the other additions of our own (`extras`) |
| Playtest version | v0.0.32-dev1 |
| From commit | source and engine 978475d |
| CHIM engine version | none: legacy engine |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| confirmed by a build | developer | v0.0.76-dev3 (the try3 build, source 31a9c924a3) | 2026-12-24 | All five references of the report stand on their surfaces in the v0.0.76-dev3 build (5e97310c65); the build's actor check passed with nothing unresolved. | Checked against the build's own outputs; it still has to be seen in play before it is closed. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.32-dev1
- 2026-10-08: Stairs follow Morrowind's rules, and a gate walks them: COLLISION-STAIR-SLOPE-32: the maintainer order, stairs follow the original rules in the next build.
- 2026-10-08: Vivec Arena arrival and the maintainer dev1 reports: VIVEC-ARENA-TP-ARRIVAL-32: cause found and fixed in source (branch v0.0.32-vivec-arrival).
- 2026-10-08: Vivec dev1 the maintainer evidence and CHIM terrain edges: The maintainer evidence from real play of dev1: a Vivec canton sewer outflow floats without its canton (the frame-by-origin bug, fixed in source by the footprint rule ...
- 2026-10-08: Vivec Arena residents: VIVEC-ARENA-ACTORS-32: cause found and fixed in source (branch v0.0.32-arena-actors).
- 2026-10-08: BUILD-WORLD-LAYOUT-DRIFT-32; dev1 actor waiver tracked: The from-scratch dev1 build stops at world-terrain: the world survey takes its geometry ceiling from the largest town region, which moved from 140,801 to 115,288 source triangles, so ...
- 2026-10-08: First from-scratch build with the repository builder: The public builder has not built the game from scratch since v0.0.28 (Seyda Neen full-town hull 2 over the clipnode limit) and its actor stage fails since v0.0.27; five Vivec Arena ...
- 2026-10-11: BUILD-ACTOR-GATE-CHIM-FRAMES-36, AW-RESULT-RECIPE-SAVED-36 and VIVEC-ARENA-ACTORS-32 on CHIM: The first Vivec stage A MiniWind failed in the image step: the actor gate read only BSP map actors (BUILD-ACTOR-GATE-CHIM-FRAMES-36); it now ...
- 2026-12-24: confirmed by a build: developer, v0.0.76-dev3 (the try3 build, source 31a9c924a3); All five references of the report stand on their surfaces in the v0.0.76-dev3 build (5e97310c65); the build's actor check passed with nothing unresolved.: Checked against the build's own outputs; it still has to be seen in play before it is closed.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.43-dev3 (18 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Status: 8 October 2026](#status-8-october-2026)
- [Symptom](#symptom)
- [Private-test waiver (tracked)](#private-test-waiver-tracked)
- [Maintainer reports in dev1 play (8 October 2026)](#maintainer-reports-in-dev1-play-8-october-2026)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 8 October 2026

Open: fixed in source on branch v0.0.32-arena-actors (not yet in a build that shipped). With the
fix the actor placement gate passes for the Arena without the private-test waiver. Found by the
first from-scratch build with the repository builder (v0.0.32-dev1 attempt). Present in the
private v0.0.32-dev1 test only (the Arena was not in any release).

## Symptom

Ordinators 241614 (region va004, unsupported), 241599 (va005, blocked), 241603 (va011, blocked),
259446 (va015, unsupported) and Aron Andaren 259450 (va007, unsupported) start outside support
tolerance; 2 of 7 residents are grounded.

## Private-test waiver (tracked)

Project decision, 8 October 2026: these five residents, and only these, are accepted for the
private v0.0.32-dev1 test so Vivec can be looked at. It is not a fix and not accepted for any
release.

- Mechanism: the builder's `--allow-known-actor-ground-findings` with the reviewed audit. Any
  other failing resident, or a changed audit, stops the build.
- The image is then named `-private-test` and `actor-ground-acceptance.json` records
  `production_gate_passed: false` and the approved audit's SHA-256.
- Builds that used it are listed below with that hash.
- A release candidate or final must pass the gate without the waiver.

| Build | Approved audit SHA-256 | Failing references |
|---|---|---|

Maintainer evidence from real play of the dev1 test (8 October 2026), the visible effect of cause 1
below: at global position 39859 -86712 706 (local 876 81 176) a canton sewer outflow hangs in the
air with no canton body around it, and at night the exterior looks empty. The maintainer reported it as
"the exterior isn't rendering at all". The frame-by-origin rule kept the small piece (its origin
inside the frame) and dropped its parent canton body (origin outside). Fixed in source by the
footprint rule (merged into the v0.0.32 development line, 9a2992b); an in-game check at that pose
is pending.

## Maintainer reports in dev1 play (8 October 2026)

The same two causes explain the maintainer's dev1 reports in the Arena frame. Each pose was compared
offline on the dev1-source maps and the fixed maps (a textured render of every BSP model, no
fog, plus standing-hull checks and a stepped walk with the engine's step height):

| Maintainer report (local pose) | dev1 maps | Fixed maps |
|---|---|---|
| Sewer outflow hanging in the air, no canton (876 81 176, E100) | Telvanni canton body (ref 466153) missing; outflow and banners float | Canton body present around the outflow |
| Exterior missing at night, same spot (E086) | Same: nothing but the outflow east of the Arena | Canton body present |
| Stairs cannot be climbed (600 -580 173, S181) | Standing hull inside the Arena canton fill (466157); walk blocked after 38 units by an overhang of the fill | Hull clear; walk climbs 49 units up the stairs (`ex_vivec_b_wb_01`, still convex: its fill is 5.6, under a step) |
| Stuck on the covered walkway by a guard (-87 -540 168, W258) | Standing hull inside the fill; no ground reachable | Hull clear; 200-unit walk along the walkway |
| Noclip off refused, "colliding" (-407 -561 201, SE129) | Standing hull inside the fill; no spot within the engine search | Hull clear: noclip off succeeds; the floor is 40 units below |
| Pieces hanging in the sky, slab seen from behind (-344 -756 192, S187, looking up) | Fragments of the south canton (466160) and bridge pieces without their body | Canton body present |
| St. Delyn: arches and outflow without walls (-1211 -962 87, E101) | South-west canton body (117156) missing | Present |

No mirrored transform is involved: no shape of the 68 Arena or 226 Balmora models has a negative
determinant in its node chain, Morrowind placement scales are positive, and tilted placements
keep their winding (`prepare_mesh_bsp._prepare_placement` orders faces by the source normal).
Proof sheets are kept with the private evidence. The neighbouring canton bodies now end at the
frame edge: [VIVEC-ARENA-FRAME-EDGE-32](VIVEC-ARENA-FRAME-EDGE-32.md).

## Where

`tools/import_town.py` (which placements belong to a town frame) and the collision proxies of
converted meshes (`tools/mesh_geometry.py`, chosen per mesh by `tools/town_regions.py`
`visual_profile`). Checked by `tools/check_actor_ground.py`. Seyda Neen, Balmora, the interiors
and the open world are unaffected (measured below).

## How it happened

Two independent causes. In every case the original game has a walkway under the resident: the
source mesh has one flat surface 5 to 66 original units below the authored position, and the
game drops the resident onto it.

1. **The frame kept residents by origin, and the floor they stand on by origin too.** The Arena
   frame keeps placements whose origin lies within +-1536 local units of the frame centre.
   Residents are points, so that is right for them; a Vivec canton is about 1,780 local units
   wide, and the Redoran (ref 466164, origin x -1808) and Telvanni (ref 466153, origin x 1776)
   cantons have their origins outside the frame while their walkways reach into it. Their
   residents were kept and their floors were not: 241614 (Redoran canton top, original z 1812),
   259446 (Telvanni canton top) and 259450 (Telvanni lower walkway) stood over nothing
   ("unsupported"), and would float over open water in view of the Arena canton. The sub-cell
   code already measured overlap from whole-object bounds; the frame filter did not.
2. **Convex collision buried the walkways.** Exterior architecture is collided as a union of
   convex hulls (`collision_parts`). On a canton the hull of a few large triangles closes the
   space above the lower walkway: at 241599 the column is solid from the walkway (local z 144)
   to above z 231, at 241603 a false ramp rises 9 to 28 units over it ("blocked": the feet start
   inside solid). The canton mesh (`ex_vivec_c_04`, 1,287 collision triangles) leaves 126 of 238
   hulls outside the 2-unit tolerance, the deepest closed space 34.7 units; groups of four or
   fewer triangles are never split further, whatever their error. The same proxy also loses
   surfaces (the 14-direction support samples), so with cause 1 fixed alone the Redoran canton
   top under 241614 was still missing and 259450 was buried by the Telvanni canton
   ([COLLISION-CONVEX-LOSS-32](COLLISION-CONVEX-LOSS-32.md)).

A/B/C/D on the maintainer's data (Arena import plus the actor stage on the dev1 actor-contact maps;
A reproduces dev1's maps and audit byte for byte):

| Variant | Frame by footprint | Architecture surfaces | Failing residents |
|---|---|---|---|
| A (dev1 source) | no | no | 241614, 241599, 241603, 259446, 259450 |
| C | yes | no | 241614, 241599, 241603, 259450 |
| D | no | yes | 241614, 259446, 259450 |
| B (fix) | yes | yes | none |

## Why it was not caught

The Arena is the first converted town whose frame is not its audited cells (Balmora's frame is
its 3x3 cells, so it has no frame filter) and the first with towers and walkways larger than a
region. The actor gate measures the converted collision, not the source surface, so a resident
standing on a convex fill above the real floor passes (Ordinator 259454 on the bridge
`ex_vivec_b_gap_t_01` was grounded 8.6 units above the authored bridge surface in dev1).

## Reproduction

Build with `--extra-town vivec_arena` on the dev1 source: the actor stage fails on the five
references above.

## Repair

Generic, for every converted town; no reference or model is named in the code.

- Frame selection by footprint (`import_town.py`): when a town has a frame filter, every visible
  placement of the audited cells is measured once in a scratch export, and a placement belongs to
  the frame when its origin is inside it (residents and markers are points) or its whole-object
  bounds reach into it. Region visuals and collision stay clipped to region coverage, as before.
  For the Arena: 420 placements instead of 392 (the Redoran, Telvanni and three other canton
  bodies, bridge pieces and their dressing), 29 door-bank rows instead of 26.
- Architecture keeps its authored collision surfaces when the convex proxy closes more than a
  step: exterior architecture (`meshes/x/`) not already on the hand-made surface list gets
  `surface_collision_beyond` = the engine's step height (8.5, `STEPSIZE` in `sv_move.c` and
  `sv_phys.c`); `mesh_geometry.collision_pieces`, now the one implementation used by the
  converter and the size estimates, then uses the same thin surface plates and exact standing
  bevels as the Balmora list when the deepest closed space of the convex proxy is deeper than
  that. Quake's own rule: anything up to a step the player walks up; deeper invented solid is a
  wall or ledge the original does not have. Arena models switched (closed depth): `ex_vivec_c_04`
  34.69, `ex_vivec_b_t_01` 28.18, `ex_vivec_c_02` 25.92, `ex_vivec_bt_01` 13.26,
  `ex_vivec_lp_01` 10.69, `ex_vivec_b_wb_gap_01` 10.41, `ex_vivec_b_gap_t_01` 10.12,
  `ex_vivec_b_gap_b_01` 10.06, `ex_vivec_b_tb_01` 9.13. No Balmora model reaches the limit
  (deepest convex architecture: `ex_hlaalu_striderport_01`, 5.71).

## Verification

Branch v0.0.32-arena-actors, maintainer's data, inside Docker, 8 October 2026:

- Actor audit (all packaged towns): passed, 165 grounded, 3 explicit exceptions, 0 errors. All
  7 Arena residents keep their authored X/Y and stand on the source surface (+0.45: plate top plus
  the usual 0.25 lift): z 144.45 on the lower walkways, 448.45 on the canton tops, 512.45 on the
  bridge. Every Seyda Neen, intro, Balmora and interior row is byte-identical to dev1's audit;
  only the 17 Arena map hashes change.
- Balmora regions rebuilt with the fix: every map byte-identical to dev1.
- Arena map heap estimate (raw region maps): all 16 pass; minimum clearance 2,950,876 B (dev1
  source: 3,336,028 B); largest region 2,807,208 B; at most 324 placements, 103 inline models and
  29,265 clipnodes per region (Balmora regions reach 53,119); 22 shell unions fall back to exact
  standing-box pieces after a qbsp non-convex face, the same fallback Balmora takes 10 times.
- Regression tests: `tests/test_mesh_geometry.py` (a walkway under a roof is buried by the convex
  proxy and kept by the surface rule; a closed space within a step keeps the convex proxy
  unchanged; the step height matches the engine) and `tests/test_town_import.py`
  `ArenaFootprint` (footprint selection, resume, architecture profile). All fail on the dev1
  source.
- Pending: a from-scratch build of the release candidate and an in-game look at the Arena,
  including the maintainer's pose above (no floating sewer outflow, canton bodies present).

## Prevention

The gate stays. A waived image cannot pass as a release:

- The image is named `-private-test`.
- Its `actor-ground-acceptance.json` says `production_gate_passed: false`.
- The builder refuses the waiver options (`--allow-known-actor-ground-findings`,
  `--map-budget-policy warning`) and any `-private-test` image unless VERSION is a `-devN`
  build: a release candidate or final image must pass every gate (`tools/project_version.py`
  `require_private_test_version`, checked by `tools/build.py` and the `image` step).

The frame rule and the collision rule are generic and covered by the regression tests above;
the remaining convex-proxy errors outside exterior architecture are tracked on
[COLLISION-CONVEX-LOSS-32](COLLISION-CONVEX-LOSS-32.md).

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
- [COLLISION-NC-FLAGS-32](COLLISION-NC-FLAGS-32.md): Morrowind no-collision and editor-marker flags (NC, NCC, MRK, AvoidNode) are ignored by the mesh converters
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
- [VIVEC-ARENA-TP-ARRIVAL-32](VIVEC-ARENA-TP-ARRIVAL-32.md): dbg tp vivec_arena leaves the player at the frame origin under the water
- [VIVEC-TEMPLE-STAIRS-33](VIVEC-TEMPLE-STAIRS-33.md): Palace steps and High Fane quarter flights fail the stair gate on the CHIM Vivec Temple frame
- [WALK-HELD-BY-ALMOST-FLAT-FLOOR-79](WALK-HELD-BY-ALMOST-FLAT-FLOOR-79.md): A character who walks slowly can be held in place by a floor that rises by a tenth of a degree
- [WALK-PLAN-DROPS-CELL-BEHIND-BORDER-79](WALK-PLAN-DROPS-CELL-BEHIND-BORDER-79.md): The automated walk loses the way down from a walkway when it has just crossed a cell border
- [WALK-PLAN-STEPS-INTO-HOLLOW-79](WALK-PLAN-STEPS-INTO-HOLLOW-79.md): The automated walk plans across a deep gap between level floor points and is stuck in it
- [WALK-TRACE-VISIT-GUARD-FOUNTAIN-68](WALK-TRACE-VISIT-GUARD-FOUNTAIN-68.md): The offline collision tracer gives up on traces through the fountain beside Mournhold's ladder down to Bamz-Amschend: its visit guard ends the trace
- [WOLVERINE-STAIRS-FOOT-SOLID-75](WOLVERINE-STAIRS-FOOT-SOLID-75.md): At the foot of Wolverine Hall's outer wall stairs, by its water door in Sadrith Mora, the built collision is solid up to about 230 units over a strip about 80 units wide where the original has open floor at 73
- [WORLD-SLOPE-STUCK-38](WORLD-SLOPE-STUCK-38.md): Player reports being stuck beside Ashlands terrain

Related bugs in other categories:

- [CONVERT-COLLISION-FALLBACK-32](CONVERT-COLLISION-FALLBACK-32.md): Five Balmora meshes fall back to a collision union in qbsp
- [VIVEC-ARENA-FRAME-EDGE-32](VIVEC-ARENA-FRAME-EDGE-32.md): Neighbouring canton bodies end at the Arena frame edge, in view

<!-- END GENERATED CATEGORY -->
