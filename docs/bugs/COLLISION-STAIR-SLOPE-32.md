# COLLISION-STAIR-SLOPE-32: Convex collision proxies make stairs unclimbable

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 20 October 2026, in v0.0.46 |
| Last checked | 8 October 2026, in v0.0.24, a report (time not recorded) |
| Status reason | Fixed in v0.0.33; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By the maintainer, on 8 October 2026, time not recorded, in v0.0.32 |
| Closed | By someone not recorded, on 20 October 2026, time not recorded, in v0.0.46; the maintainer's approval not recorded; fixed |
| Where | converted stairs and slopes; staircases listed on the page |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.24 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.33 |
| Severity | medium: Blocked stairs. |
| Family | Collision shapes and climbing (stairs, ramps, walkways) (`stairs-collision`) |
| Playtest version | v0.0.24 |
| From commit | source and engine unknown |
| CHIM engine version | none: legacy engine |
| Unknown because | the build receipt records no source commit (builds before v0.0.32-dev1 were assembled from earlier images, not by the repository builder) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.24
- 2026-10-08: Stairs follow Morrowind's rules, and a gate walks them: COLLISION-STAIR-SLOPE-32: the maintainer order, stairs follow the original rules in the next build.
- 2026-10-08: v0.0.32-dev3: v0.0.32-dev3 the maintainer play reports: Stair walkability findings on the v0.0.32-dev2 maps, registered on a development branch whose gate is not in v0.0.32, brought into the v0.0.32 register because they describe the shipped maps ...
- 2026-10-14: INVENTORY-CATALOG-LOOKUP-40: native catalogue failure: COLLISION-STAIR-SLOPE-32 and CHIM-SEYDA-EXPANDED-STAIRS-40: 15 October 2026, v0.0.40-dev2: strict authored collision for the two measured Imperial wall stairs passes all 15 prior ...

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.43-dev3 (18 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Status: 8 October 2026](#status-8-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Two original Imperial stair models, 15 October 2026](#two-original-imperial-stair-models-15-october-2026)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 8 October 2026

Open: rule, switch and gate in source (not yet in a build). 9 October 2026: no staircase fails the
gate any more on the maps rebuilt with the rule (legacy) or on the CHIM Balmora and Seyda Neen
worlds; the last four were gate artefacts, fixed on branch v0.0.33-stairs-2 (see "Gate after the
last fixes" below). Was: five staircases still fail the gate and are tracked separately (below). Maintainer order 8 October 2026:
stairs follow Morrowind's own rules in the next build, and a build fails on any unclimbable
flight of stairs.

8 October 2026: the rule, the switch and the gate are merged on v0.0.33-dev. Until the five
STAIRS-*-32 flights are repaired, a legacy image build from v0.0.33-dev stops at the stair gate;
the source gate (tests, preflight, engine build) is not affected. Repairing those flights is the
next stair job.

In v0.0.32: the stair rule, the gate (`tools/stair_walk.py`) and the converter side of the `follow_original_stair_rules` setting are on a development branch and not in v0.0.32. v0.0.32 has the setting in the builder configuration (on by default) and the Vivec Arena stair repair from [VIVEC-ARENA-ACTORS-32](VIVEC-ARENA-ACTORS-32.md).

## Symptom

Stairs that cannot be walked up although every step is lower than the step height: the Vivec
Arena bridges and canton stairs in dev1 (maintainer reports, fixed by
[VIVEC-ARENA-ACTORS-32](VIVEC-ARENA-ACTORS-32.md)), Balmora stairs in v0.0.24 (maintainer:
"some too steep angle"), and the staircases listed below.

## Where

Collision proxies of converted meshes (`tools/mesh_geometry.py`, used by every converter through
`collision_pieces`) and the movement rules (`STEPSIZE` 8.5, `AW_WALKABLE_Z` 0.69).

## How it happened

Morrowind collides against the authored triangles (the NIF `RootCollisionNode`, otherwise every
triangle; OpenMW 0.51 `components/nifbullet/bulletnifloader.cpp`), steps up 34 units (8.5 here)
and stands on slopes up to 46 degrees (`components/misc/constants.hpp` lines 43-44). AmiWind
collides against convex proxies. A proxy that takes in a wall, a railing arc or a block beside a
flight closes the treads, or turns them into a slope steeper than walkable; a thin surface plate
with approximate (axial) standing bevels grows into a turned stairwell.

History. v0.0.24 (30 September 2026) fixed the Balmora reports in two ways, both kept:
the walkable-floor limit moved from 0.7 to `AW_WALKABLE_Z` 0.69 (an authored ramp of
`ex_hlaalu_b_11` measured 45.76 degrees; [stair ramp walkability](../STAIR_RAMP_WALKABILITY.md)),
and a hand-made list of Hlaalu models (`town_regions.visual_profile`) keeps their authored
surfaces with exact bevels. VIVEC-ARENA-ACTORS-32 added the exterior architecture rule (closed
space deeper than a step gets plates). None of these covered every mesh, and nothing measured
stairs after conversion.

## Why it was not caught

No check walked the stairs of a converted map; the hand list came from maintainer reports.

## Reproduction

`python3 tools/stair_walk.py <image>/id1 --out stair-walk.json --jobs 8` on the v0.0.32-dev2 image:
158 failing flight steps (140 in the dev1 Vivec Arena maps, 1 Balmora, 6 Seyda Neen, 15 in
interiors).

## Repair

- Stair rule in the shared layer (`mesh_geometry.stair_treads`, `mitigate_stairs`, used by
  `collision_pieces` for every converter): a convex piece that buries a stair tread (too steep, or
  more than a step over it) becomes the authored surface plates with exact bevels (a walkable clip
  ramp through the nosings past a plate budget, or in the `ramps` measurement mode). Surface-plate
  meshes with stairs get exact bevels on all their plates. Risers above 8.5 are not stairs.
- Switch: `follow_original_stair_rules` (true by default; `--no-follow-original-stair-rules` for
  debugging), exported to every worker (`tools/mesh_geometry_env.py`).
- Gate: `tools/stair_walk.py` in the image step (`stair-walk.json`): every flight step of every map
  must be walkable up and down by the standing box with the engine's step and slope rules.
- Old methods kept: the 0.69 limit, Balmora's hand list and the architecture step rule.
- Design note: [STAIR_RULES.md](../STAIR_RULES.md).

## Verification

Fresh full conversion at source a4a475b: 3,724 walked probes pass with zero
blocking failures and 532 advisory. Native traversal and package checks remain
pending. The original fifteen-failure result remains historical evidence.


Maintainer's data, inside Docker, 8 October 2026:

| Map family | Flight steps (dev2 image) | Failing before | Failing with this branch |
|---|---|---|---|
| Vivec Arena | 181 | 140 (dev1 maps) | 0 (maps of the VIVEC-ARENA-ACTORS-32 fix) |
| Balmora | 300 | 1 | 1 ([STAIRS-BALMORA-B01-32](STAIRS-BALMORA-B01-32.md)) |
| Seyda Neen exterior | 9 | 6 | 6, recorded stage, reported not gated ([STAIRS-SEYDA-LIGHTHOUSE-32](STAIRS-SEYDA-LIGHTHOUSE-32.md)) |
| Interiors | 442 | 15 | 4 ([STAIRS-SEYDA-WAREHOUSE-32](STAIRS-SEYDA-WAREHOUSE-32.md), [STAIRS-SEYDA-LIGHTHOUSE-32](STAIRS-SEYDA-LIGHTHOUSE-32.md), [STAIRS-ADDAMASARTUS-32](STAIRS-ADDAMASARTUS-32.md), [STAIRS-BALMORA-WESTSOUTH-32](STAIRS-BALMORA-WESTSOUTH-32.md)) |
| Open world (vf) | 0 flights | - | - |

- Where the rule changes collision: no Balmora (226), Vivec Arena (68), open-world (173) or
  convex interior (498) model. Seyda Neen exterior: `ex_common_lighthouse`,
  `ex_common_house_tall_02`, `ex_nord_win_02` (recorded stage in v0.0.32, so no shipped map
  changes until it is regenerated). Plate meshes with stairs (Seyda rooms, prison ship; Balmora
  rooms already exact): warehouse +12,191 clip nodes (+335 KB), lighthouse +3,799 (+104 KB),
  Addamasartus +10,009 (+279 KB), Eldafire +118, prison ship +14,935 (+414 KB). Every rebuilt map
  passes the modelled heap estimate (lowest clearance: Addamasartus 620,236 B, before 899,116 B;
  prison 1,334,300 B, before 1,748,092 B).
- Cost: collision proxies of all town and world models, rule on vs off: same CPU within 0.4 s; the
  13 Seyda rooms convert in 41.5 s instead of 22.4 s (8 workers); the gate takes 269 s for the
  497 maps of the dev2 image (8 workers). Engine-side hull visits per point test were not
  measured; only the maps above change.
- Tests: `tests/test_stair_rules_collision.py` (buried flight gets authored plates, clip ramp
  variant, walkable ramp unchanged, steps above 8.5 stay a wall, switch off, plate meshes with
  stairs, plumbing into build.py and the image step, no collision builder outside the shared
  function) and `tests/test_stair_walk.py` (synthetic BSP: open flight passes, filled flight
  fails with position and rise, `require` stops the image, recorded maps exempt, lone steps
  advisory, `check_polys` interface).
- Pending: a build with the switch on, an in-game check of the listed staircases.

### Gate after the last fixes (9 October 2026, branch v0.0.33-stairs-2)

The four flights still failing were gate artefacts, not collision faults (causes on their pages):
a cave floor read as a step ([STAIRS-ADDAMASARTUS-32](STAIRS-ADDAMASARTUS-32.md)), a start inside
an authored ramp under a low lintel ([STAIRS-BALMORA-B01-32](STAIRS-BALMORA-B01-32.md)), and
start boxes touching a wall or a closed door within the collision plates' 0.2 thickness
([STAIRS-SEYDA-WAREHOUSE-32](STAIRS-SEYDA-WAREHOUSE-32.md),
[STAIRS-BALMORA-WESTSOUTH-32](STAIRS-BALMORA-WESTSOUTH-32.md)); the gate rules are in
[STAIR_RULES.md](../STAIR_RULES.md). Previous gate vs this gate on the same maps (maintainer's data,
inside Docker, flight steps passed / failed / untestable):

| Maps | Previous gate | This gate | Gating failures |
|---|---|---|---|
| Legacy, rebuilt with the rule: 64 Balmora regions | 295 / 1 / 4 | 296 / 0 / 4 | 1 -> 0 |
| Legacy, rebuilt with the rule: 58 interiors (Seyda Neen rooms, prison ship, Census, Balmora rooms) | 419 / 6 / 15 | 420 / 0 / 18 | 4 -> 0 |
| v0.0.32 release maps (no rule): Vivec Arena | 197 / 0 / 0 | 197 / 0 / 0 | 0 -> 0 |
| v0.0.32 release maps (no rule): all 204 | | | 18 -> 13 (the rest: pre-rule warehouse 7 and lighthouse 1, recorded Seyda Neen lighthouse 5; the rebuilt maps clear them) |
| CHIM Balmora world | 294 / 1 / 4 | 295 / 0 / 4 | 1 -> 0 |
| CHIM Seyda Neen world (built with the slanted-riser cut) | 7 passed (1 covered, 1 advisory) | 7 passed | 0 -> 0 |

No flight step that passed before fails or becomes untestable. Rows that disappear are not steps
(two tilted cave-floor triangles in Addamasartus, a tilted dock plank at the intro docks): of all
step rows, 1,643 -> 1,565 on the rebuilt maps; ramp rows unchanged. Regression fixtures:
`tests/test_stair_walk_cases.py`.

## Prevention

The image-step gate on every build's final maps, on by default with the stair rules.

## Two original Imperial stair models, 15 October 2026

15 October 2026, v0.0.40-dev2: fresh complete Seyda conversion at a4a475b passes structure, active-heap/zone and stair checks: 18,024 candidates, 3,724 walked, zero blocking failures, 532 advisory. Two Imperial stairs use original authored collision; render geometry is unchanged. Sixteen original owned cells and twenty apron cells are tracked separately. The 29 zone chunk loads without room remain explicit. Matched native traversal, adjacent-cell visual/collision seams and package acceptance are pending; issue remains open.

The previous export ignored 76 authored collision triangles per model and built
collision from the 447 visible triangles. A generated steep support face
blocked the centre route. The narrow repair reuses the existing strict
RootCollisionNode extractor and ordinary collision producer. AmiQuake
SV_WalkMove stepping, player dimensions and the 0.69 walkable-normal threshold
are unchanged. Missing or malformed authored collision is an error, rather
than permission to recreate the failing visual proxy.

The first of the 15 centre probes still meets neighbouring reference 3329;
the existing lateral sample at -4 passes. This is the normal gate rule, not
a new exception. Full-town gates and original/native comparisons remain required.
See [expanded Seyda finding](CHIM-SEYDA-EXPANDED-STAIRS-40.md).

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

2026-10-20 audit: Stair gate on the v0.0.45 world: chim-stairs.json failures 0 over 1,351 frames; image stair walk 2,640 steps/ramps in 1,553 maps, 0 failed (B45 lines 4560-4564). 0ae8cf3 and the 0.0.43 stairfix (clear_visible_treads,...
<!-- END GENERATED ACCOUNT -->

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

Related bugs in other categories:

- [CHIM-STAIRGATE-SLOW-33](CHIM-STAIRGATE-SLOW-33.md): The CHIM stair gate takes over 10 minutes on the Balmora and Vivec Arena world

<!-- END GENERATED CATEGORY -->
