# Morrowind collision meshes: where they are and how AmiWind uses them

_Last updated with AmiWind v0.0.76-dev3 (23 December 2026)._

<!-- contents start -->
## Contents

- [Collision against the drawing across the game (11 November 2026)](#collision-against-the-drawing-across-the-game-11-november-2026)
  - [Measured on sample models: the real cause (11 November 2026)](#measured-on-sample-models-the-real-cause-11-november-2026)
  - [What collision is in AmiWind](#what-collision-is-in-amiwind)
  - [The census of v0.0.64-dev3](#the-census-of-v0064-dev3)
  - [The split by kind of model](#the-split-by-kind-of-model)
  - [Example: the Heart Chamber bridge](#example-the-heart-chamber-bridge)
  - [Why the byte warning missed it](#why-the-byte-warning-missed-it)
  - [The Toolkit's collision views](#the-toolkits-collision-views)
  - [Why it grew](#why-it-grew)
  - [The methods and their switches](#the-methods-and-their-switches)
  - [The plan and the checks](#the-plan-and-the-checks)
- [Short answer](#short-answer)
- [The rules (OpenMW 0.51 as reference)](#the-rules-openmw-051-as-reference)
- [What the data contains](#what-the-data-contains)
  - [Morrowind.bsa by folder](#morrowindbsa-by-folder)
  - [The models AmiWind converts](#the-models-amiwind-converts)
- [Stairs and ramps](#stairs-and-ramps)
- [How the AmiWind converter uses collision today](#how-the-amiwind-converter-uses-collision-today)
- [Stair collision method 1 (the default)](#stair-collision-method-1-the-default)
- [Cost of using the authored collision](#cost-of-using-the-authored-collision)
- [Recommendations](#recommendations)
- [How the numbers were measured](#how-the-numbers-were-measured)
- [References](#references)

<!-- contents end -->

Status: 8 October 2026 (v0.0.32 development). Measured on the maintainer's own GOG Game of the Year
data with the repository's NIF reader (PyFFI, `tools/prepare_scenery.py`) and the OpenMW 0.51.0
source. Only names, counts and numbers are reported here; no game data is included.

Related: [COLLISION-RCN-SCOPE-32](bugs/COLLISION-RCN-SCOPE-32.md),
[COLLISION-NC-FLAGS-32](bugs/COLLISION-NC-FLAGS-32.md),
[COLLISION-CONVEX-LOSS-32](bugs/COLLISION-CONVEX-LOSS-32.md),
[INTERIOR-HULLS-HEAVY-32](bugs/INTERIOR-HULLS-HEAVY-32.md),
[Mesh tips and tricks](MESH_TIPS_AND_TRICKS.md).

## Collision against the drawing across the game (11 November 2026)

Newest part of this page. The sections after it are the October 2026 findings on where the original's collision is
and how the converter first used it; they are kept as written.

### Measured on sample models: the real cause (11 November 2026)

Ten models from the census top list were built the way the builder builds them (v0.0.63 release scenery exports,
one copy at scale 1) with the three tree forms of `--model-hull`, and each was measured. Each cell gives chain /
auto / routed.

| Model | Collision from | Clipnodes | Deepest chain | Collision bytes |
| --- | --- | --- | --- | --- |
| `in_dagoth_bridge00` | drawn triangles | 35,072 / 35,339 / 43,998 | over 32,768 / 5,509 / 3,231 | 971,476 / 976,412 / 1,045,984 |
| `in_mudcave_21` | `RootCollisionNode` | 27,950 / 28,315 / 56,738 | 27,950 / 5,603 / 1,603 | 782,080 / 788,520 / 1,018,444 |
| `in_ar_shellbottom_01` | `RootCollisionNode` | 48,780 / 49,525 / 61,937 | over 32,768 / 7,076 / 4,096 | 1,360,880 / 1,374,640 / 1,475,796 |
| `in_v_arena_01` | `RootCollisionNode` | 36,545 / 37,130 / 46,559 | over 32,768 / 6,682 / 4,136 | 874,320 / 883,940 / 961,452 |
| `ex_holamayan_01` | drawn triangles | 3,214 / 3,295 / 6,617 | 3,214 / 1,345 / 1,289 | 78,572 / 79,800 / 107,016 |
| `ex_dae_ruin_03` | `RootCollisionNode` | 2,608 / 2,698 / 5,374 | 2,608 / 1,229 / 740 | 67,004 / 68,644 / 90,532 |
| `ex_ar_01` | `RootCollisionNode` | 2,643 / 2,784 / 5,546 | 2,643 / 654 / 537 | 65,464 / 68,072 / 90,508 |
| three large terrain rocks | drawn triangles | 22 to 24, one piece each, the same in every form | the same | about 650 bytes |

The bridge here is built with exact bevels everywhere. The v0.0.64-dev3 store holds it with its room type setting
(22,865 clipnodes, 811 deep), so it is shown here as the exact-bevel case. For the cave and the arena shell the
figures match the store exactly.

**Standing-box sweep.** For every model and every form, the standing hull was tested at points on both sides of
every collision plate (17 to 48 units out) and on a grid over every walkable plate. Each was compared with the chain:
0 points pushed through and 0 blocked early. The routed trees hold exactly the same solid space.

**The corrected cause.**

- The extra cost is not extra triangles. Collision pieces are already fewer than drawn triangles (the bridge: 1,412
  pieces for 1,863 triangles), and coplanar plates are already merged into one.
- 6 of the 10 samples use the original's authored `RootCollisionNode`, so their collision does not come from the drawn
  mesh at all. The 4 that collide with their drawn triangles draw them unreduced.
- What costs is the standing bevels: about 20 to 25 clipnodes per piece once the player's box is added. Then the chain
  makes a trace walk all of them.
- The census counter stopped at 32,768: it read the tree's child links as signed numbers. Every "32,768" in the census
  above is a lower bound; the real chains are longer. The counter now reads them unsigned.

**What was decided.**

- `auto` becomes the default tree form (`--model-hull`) in the planned rebuild. The worst trace becomes 5 to 6 times
  shorter for 0.3 to 1.1 % more collision bytes. `routed` gives 8 to 17 times shorter traces but 7 to 30 % more bytes.
  Neither is a fully balanced tree yet: in the large rooms the worst trace is still 1,600 to 7,000 clipnodes.
- A better router, aiming at a depth near that of a balanced tree with its byte cost stated, is its own task.
- Type 2 (approximate) standing bevels are the lever for bytes and memory.
- Collision from the reduced drawn mesh stays a switch, off by default (`AMIWIND_COLLISION_MESH`: `original`,
  `reduced`, `reduced-all`). It is aimed at models whose drawing really is reduced. The census now records each
  model's collision source and whether its drawing is reduced, so it can be counted where it could pay. It is dropped
  if it pays nowhere.
- The census also warns on shape: a deepest chain over 64 or more than 4 clipnodes and pieces per drawn face.

### What collision is in AmiWind

A model has two shapes: the drawn mesh the player sees and the collision the game moves and traces through. The
engine is Quake's and does not collide with triangles. It collides with hulls: solid space cut by planes into a tree
of clipnodes, tested with a box of the player's size.

- **Clipnode**: one plane of the tree. A movement or line-of-sight trace visits clipnodes down the tree and every
  visit costs time on a 68040. The longest path from the top is the tree's depth, or chain length.
- **Collision piece (plate)**: one convex solid of the model's collision; each source triangle becomes one.
- **Standing box and bevels**: growing a piece by the player's box needs extra bevel planes on slanted edges. Exact
  bevels keep every slope as authored and need many planes; approximate standing bevels use fewer planes and a
  slightly different edge.
- **Chain and balanced tree**: pieces tested one after another form a chain as long as the number of pieces. The same
  pieces cut by a splitting plane at each step form a balanced ("routed") tree, which a trace walks in a few steps.

Collision differs from the drawing on purpose: the drawing may lose triangles to reduction ([mesh
methods](chim/MESH_METHODS.md)) while the collision has to keep every step, wall and floor the player touches.

**Where a model's collision comes from** (tools/collision_source.py, the rule from OpenMW, described below in
[the rules](#the-rules-openmw-051-as-reference)): when the original model has a `RootCollisionNode`, that authored,
simplified collision is used (source `rcn`); otherwise the model's drawn triangles at full detail are used (source
`visual`). The image draws the reduced mesh of the same model. So for `visual` models the collision holds more
triangles than what is drawn, each triangle becomes a plate with its own bevel planes, and the tree over the plates
is built as a chain.

### The census of v0.0.64-dev3

The collision census (tools/collision_census.py) reads every model of the CHIM stores of one build and counts faces,
clipnodes, collision pieces, the deepest chain and the bytes of drawing and collision. All numbers below are counted
from the v0.0.64-dev3 build (source bf2743f), 37,706 models:

- Drawing 853.0 MB, collision 201.2 MB (0.236 by bytes; median model 0.044, 99th percentile 1.379, largest 2.982).
- The deepest chain is over 64 clipnodes in 8,202 models, over 200 in 2,009 and over 500 in 517.
- Collision is larger than the drawing by count (clipnodes against drawn faces, ratio over 4) in 2,106 models.
- 2,983 flagged models hold 123.8 MB of collision beside 145.8 MB of drawing. A model is flagged when its tree is
  deeper than 200 or it has more than 8 collision pieces per drawn face.
- The worst chains reach the counter's cap of 32,768 (the Vivec Arena shell parts and the arena, Akulakhan's tiles,
  the Ghostfence citadel) or are one straight chain as long as the whole tree: `in_mudcave_21`, `in_moldcave_21`,
  `in_pycave_21` and `in_lavacave_21` have 27,950 clipnodes for 1,077 faces, deepest chain 27,950.

How many of the 2,983 flagged models are `visual` and how many `rcn` is not counted yet: the census records no source
per model. For orientation, the base game's own files (counted below, Morrowind.bsa): 259 of 1,583 interior NIFs and
159 of 865 exterior-architecture NIFs have no `RootCollisionNode`, and where authored collision exists it holds about a
fifth of the visible triangles. The census will record the source of each model so the split can be counted.

### The split by kind of model

Same census (v0.0.64-dev3, source bf2743f). "Deeper than 500" counts trees.

| Kind | Models | Collision | Drawing | Flagged models | Collision / drawing in the flagged | Trees deeper than 500 |
| --- | --- | --- | --- | --- | --- | --- |
| Interior architecture | 2,404 | 111.0 MB | 131.6 MB | 595 | 77.5 / 57.8 MB | 137 |
| Exterior architecture | 9,854 | 41.6 MB | 220.8 MB | 783 | 26.3 / 54.4 MB | 199 |
| Rocks, flora and landscape | 19,646 | 37.7 MB | 359.0 MB | 1,590 | 19.9 / 32.3 MB | 179 |
| Objects | 5,038 | 1.0 MB | not counted | none | none | none |

Interior architecture is where collision outweighs the drawing as a whole (111.0 against 131.6 MB, and 77.5 against
57.8 MB in its flagged models). In the exterior and natural kinds the flagged models are a small share of the models
and still hold tens of megabytes. Objects are not a concern.

### Example: the Heart Chamber bridge

The bridge in Akulakhan's Chamber (v0.0.64-dev3): 1,745 drawn faces, 22,865 clipnodes, 1,412 collision pieces,
deepest chain 811, collision 712,976 bytes beside 548,900 bytes of drawing. A trace inside the Chamber can walk
hundreds of nodes for one step, and the collision takes memory beside the drawing in a room that has to fit 32 MB of
Fast RAM.

### Why the byte warning missed it

The census warned only on bytes (collision above 2.0 times the drawing, at least 65,536 bytes of collision), and no
model reached that in this census. The bridge is 1.30 by bytes but 13.91 by counts, with a chain 811 deep: many small
convex pieces are cheap in bytes and expensive to walk. The warning has to look at chain depth and the count ratio.

### The Toolkit's collision views

The Toolkit shows the disparity per model and per placement: the Polycount inspector's collision heat view colours
placements by the cost of their collision and lists per-placement collision-to-visual ratios. The census is the
whole-game view, the Toolkit the view of one place.

### Why it grew

- **Collision is built from the authored or drawn triangles at full detail.** The drawn meshes received reduction
  recipes; the collision did not, so a reduced drawing sits on a full-size collision.
- **Collision used to be proven by walking.** Whether it could be walked was checked by stair walks of the whole
  island (about 1.5 million steps a release cycle), so a heavy collision cost build time but its size never failed
  anything. The walks have been off since v0.0.46; the cheap proof that replaced them, the geometric check of [stair
  collision method 1](#stair-collision-method-1-the-default), says nothing about size.
- **Balanced trees exist but are not the default.** Routed hulls have been selectable since v0.0.33, but the shipped
  default of `--model-hull` stayed `chain`; the first version cost flora memory and had a node-order fault, both since
  fixed ([CHIMport](chim/CHIMPORT.md)).

### The methods and their switches

| Method | What it does | Switch | State |
| --- | --- | --- | --- |
| Standing bevels, type 0 | The room whole, exact bevels: the original shape | room type 0 ([interior store](chim/INTERIOR_STORE.md)) | Heart Chamber (build ref `ifa4ef181ed`): needs 18,130 KiB at 32 MB Fast RAM, does not load |
| Standing bevels, type 1 | Tiles, exact bevels | room type 1 | needs 15,242 KiB, does not load |
| Standing bevels, type 2 | Approximate standing bevels | room type 2; `--chim-hollow-bevels 0/1/2`; `hollow_bevels` in `config/chim-rooms.json` | default for hollow models in every room from v0.0.64-dev5; needs 13,796 KiB for the Heart Chamber, loads |
| Room type 3 | A room built to the drawn mesh's budget (type 2 plus a reduced detail budget) | room type 3 | the Vivec Arena Pit; the Heart Chamber's default from v0.0.64-dev5 |
| Room map shell bevels | The rooms' bevel rule for the shell of a classic room map (the prison ship's hold): exact on the walkable plates, approximate on the walls | `--chim-hollow-bevels` (the hold's own value 1) | default from v0.0.66-dev1: the hold's clipnodes 29,182 to 18,054 ([ship interior](SHIP_INTERIOR.md#the-weight-of-the-hold)) |
| Stair collision method 1 | One stairway collision mesh per flight, proven by a geometric check | stair collision method | default since v0.0.48-dev2; 11 meshes keep method 0 ([CHIM-STAIR-METHOD1-UNFIXED-48](bugs/CHIM-STAIR-METHOD1-UNFIXED-48.md)) |
| Routed hulls | Balanced tree of the same solid set instead of a chain | `--model-hull` (`auto`, `chain`, `routed`, `balanced`) | default `auto` from v0.0.64-dev5 (was `chain`) |
| Collision from the reduced drawn mesh | Collision of `visual` models from the reduced drawing, the original walkable faces kept | `AMIWIND_COLLISION_MESH` (`original`, `reduced`, `reduced-all`) | off; measured to save nothing on the samples, aimed at models with a reduced drawing |
| Floor room | A convex piece more than a step over a walkable face of its mesh is split; hole checks fail a split or plates that open the surface; a changed mesh takes exact bevels | `AMIWIND_COLLISION_FLOOR_ROOM` (`table`, `off`, `all`); `config/collision-floor-room.json` | default `table` from v0.0.75: the table holds Tel Aruhn's great arch and Ghostgate's gate building; `off` and `all` for development builds only ([BAKE-TELARUHN-ARCH-FLOOR-ABOVE-RAMP-75](bugs/BAKE-TELARUHN-ARCH-FLOOR-ABOVE-RAMP-75.md)) |
| Openings | A convex piece that fills room the authored collision leaves open to the standing box more than 8 units deep is split, with the floor room's hole checks | `config/collision-open-room.json` (each a row of the floor room table too); off with `AMIWIND_COLLISION_FLOOR_ROOM=off` | default from v0.0.75: Ghostgate's gate building (GHOSTGATE-PASSAGE-SEALED-HULL-75) |

Each method sits beside the older one behind a switch so it is measured before it becomes the default.

### The plan and the checks

Tracked as the worldwide collision reduction, with the register entry
[COLLISION-DISPARITY-WORLDWIDE-64](bugs/COLLISION-DISPARITY-WORLDWIDE-64.md). Planned for v0.0.64-dev5:

1. For `visual` models, collision from the reduced drawn mesh (it keeps every closed edge, so it has no holes),
   coplanar neighbours merged into one plate, type 2 bevels and routed trees. Models with a `RootCollisionNode` keep
   their authored collision.
2. Type 2 as the build default for hollow models; balanced trees as the default `--model-hull`.
3. Walkable surfaces proven by the standing-box sweep over every hollow model and by the stair check.
4. Census warnings on chain depth and count ratio, not only bytes, and the source of each model recorded.
5. One planned rebuild, reported per model with the numbers before and after, and the frame time measured on the
   Raspberry Pi 4B, the yardstick for speed.

The sample measurements above changed points 1 and 2: the reduced-mesh switch stays off, and `auto` (not a fully
balanced tree) is the default from the rebuild.

**State in v0.0.64-dev5 (11 November 2026).** Points 2 and 3 are in for rooms: type 2 is the default for hollow models in
every room (the exterior frames keep exact bevels for their authored walkways and underpasses until their own sweep), and
`--model-hull` defaults to `auto`. The world sweep (`tools/hollow_bevel_sweep.py`) covered 934 rooms: no sample was
pushed through a wall; early stops were 1.87 % of the samples (limit 2 %), the worst about 4 % (Ald Daedroth Antechamber,
Ald Sotha Lower Level and the dome huts). The collision of the rooms goes from 667,788,436 to 307,535,200 bytes (46.1 %)
by the builder's estimate; Akulakhan's Chamber from 9,078,636 to 3,945,312 bytes. These are estimates: the dev5 build
measures the image's real numbers, and the frame time on the Raspberry Pi 4B follows. Wiring the sweep into the build as a
check is still to do. This section is updated with the build's results.

## Short answer

Morrowind has no separate collision files. The collision of a model is stored inside the model's
own NIF (`Morrowind.bsa`, `Tribunal.bsa`, `Bloodmoon.bsa`, or a loose file under
`Data Files/Meshes/` that overrides the archive copy):

- a `RootCollisionNode` that is a direct child of the NIF's root node holds the authored
  collision triangles (the "collision mesh"); everything under it is invisible in game;
- without one, the engine builds the collision from all of the model's triangles
  ("autogenerated");
- a string marker on the root node (`NiStringExtraData`) can switch collision off (`NC...`),
  restrict it to the camera (`NCC`) or hide editor-only shapes (`MRK`);
- `AvoidNode` subtrees are an NPC pathfinding "avoid" shape, not player collision.

In the base game 2,680 of 5,798 NIFs (46 %) carry a `RootCollisionNode`; for the exterior
architecture and interior kit pieces it is the rule (79 % of `x/`, 84 % of `i/`). The authored
collision of every stair model measured is a ramp of at most 45 degrees, not the visible steps.

## The rules (OpenMW 0.51 as reference)

OpenMW reimplements Morrowind's physics on Bullet. Its loader,
`components/nifbullet/bulletnifloader.cpp` (class `NifBullet::BulletNifLoader`), states the
rules exactly. For a Morrowind NIF (version 4.0.0.2, older than 10.0.1.0):

| Rule | Where in `bulletnifloader.cpp` |
| --- | --- |
| The first `RootCollisionNode` among the **direct children of a root node** makes the mesh "authored": only geometry under `RootCollisionNode`s collides. | `handleRoot` (`colNode`), `handleNode` (`mIsCollisionNode`) |
| No `RootCollisionNode` at the root: `mAutogenerated`, every `NiTriShape`/`NiTriStrips` of the file collides. There is no hidden-flag test, so hidden shapes collide too. | `handleRoot`, `handleNode` |
| A `RootCollisionNode` deeper in an autogenerated mesh is treated as a plain `NiNode` (its triangles are added; a log line says so). | `handleNode` |
| An **empty** `RootCollisionNode` at the root: autogenerated, camera-only collision (as `NCC`). | `handleRoot` |
| Root `NiStringExtraData` `"MRK"`: shapes whose name starts with `Tri EditorMarker` are skipped. | `handleRoot` (`mHasTriMarkers`), `handleGeometry` |
| Root `NiStringExtraData` starting with `NC` (case-insensitive): `VisualCollisionType::Default`, i.e. no actor collision (`CollisionType_VisualOnly`). If the third letter is an upper-case `C` (`NCC`): `VisualCollisionType::Camera`, camera-only collision. | `handleRoot`; applied in `apps/openmw/mwphysics/physicssystem.cpp` `PhysicsSystem::addObject` |
| Geometry under an `AvoidNode` goes to `mAvoidCollisionShape` (NPC path avoidance), never to the actor collision. | `handleNode`, `handleGeometry` |
| `NiCollisionSwitch` with collision inactive: subtree skipped. `NiSwitchNode`: first child only. | `handleNode` |
| A node named `Bounding Box` gives the actor collision box of creatures and NPCs. | `findBoundingBox` |
| Files whose name starts with `x` and nodes with keyframe/path/roll controllers have animated collision. | `load` (`pathFileNameStartsWithX`), `handleNode` |
| `BSXFlags` (bit 2 collision, bit 32 editor markers) exist only for NIF >= 10.0.1.0 (later games), not for Morrowind. | `handleRoot` |

Shapes are triangle meshes (`Nif::NiTriShape::getCollisionShape` in `components/nif/node.cpp`
builds a `btTriangleMesh`; `Resource::TriangleMeshShape`), not convex hulls. Movement
(`components/misc/constants.hpp`, `apps/openmw/mwphysics/constants.hpp`,
`apps/openmw/mwphysics/stepper.cpp`, `movementsolver.hpp`):

| Constant | Value | Meaning |
| --- | --- | --- |
| `sStepSizeUp` | 34 | highest step the stepper climbs |
| `sMaxSlope` | 46 degrees | steepest standable slope (`normal.z > cos 46`) |
| `sStepSizeDown` | 62 | stick-to-ground distance going down |
| `sMinStep`, `sMinStep2` | 10, 20 | extra stepping tries "to work around bad morrowind assets" |

AmiWind's engine works at 0.25 scale: `STEPSIZE` 8.5 (= 34 x 0.25) and `AW_WALKABLE_Z` 0.69
(46.4 degrees) in `engine/aga/src`, mirrored in `tools/player_hull.py`.

## What the data contains

All NIFs of the three archives were read (0 parse errors). "Autogenerated" counts files whose
collision OpenMW builds from the visible triangles.

| Archive | NIFs | RootCollisionNode at root | autogenerated | NC (`NCO`) | NCC | MRK | AvoidNode | hidden shapes in autogenerated files |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Morrowind.bsa | 5,798 | 2,680 | 2,697 (43 without triangles) | 373 | 48 | 6 | 6 | 186 |
| Tribunal.bsa | 621 | 370 | 230 | 21 | 0 | 3 | 1 | 30 |
| Bloodmoon.bsa | 901 | 347 | 523 | 29 | 2 | 0 | 0 | 56 |

Also measured in `Morrowind.bsa`: empty `RootCollisionNode` 0; `RootCollisionNode` not at the
root 2 (`in_dagoth_bridge00`, `xin_dagoth_bridge00`, which carry a root string `RCN` instead);
`BSXFlags`/`NiIntegerExtraData` 0; `NiTriStrips` 0; `Bounding Box` nodes 128 (creatures and
bodies); every NC string is literally `NCO`. The six `MRK` files are the editor markers and
three particle/mist effects. The six `AvoidNode` files are the `in_lava_*` pools. Hidden shapes in
autogenerated files are in bodies, armour, lights and effects, none in `x/`, `i/`, `f/`, `o/` or
`d/`.

The maintainer's `Data Files/Meshes` holds 7,343 loose NIFs, 7,319 of them at the same path as an
archive entry; for all 765 models that the converted towns and rooms place, the loose copy is
byte-identical to the `Morrowind.bsa` copy.

### Morrowind.bsa by folder

`RCN tris` is the triangle count under `RootCollisionNode`s; `visual tris` the visible
triangles of the same files.

| Folder | Contents | NIFs | RootCollisionNode | NC | NCC | autogenerated | RCN tris | visual tris |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `i/` | interior kits, caves | 1,583 | 1,322 | 2 | 0 | 259 | 193,062 | 966,174 |
| `x/` | exterior architecture | 865 | 682 | 24 | 0 | 159 | 99,195 | 477,852 |
| `f/` | furniture, flora | 834 | 452 | 186 | 48 | 148 | 16,842 | 163,573 |
| `c/` | clothing | 523 | 8 | 0 | 0 | 515 | 96 | 1,184 |
| `b/` | body parts | 519 | 0 | 0 | 0 | 519 | 0 | 0 |
| `a/` | armour | 328 | 5 | 0 | 0 | 323 | 58 | 1,631 |
| `m/` | misc items | 271 | 29 | 19 | 0 | 223 | 580 | 6,067 |
| `w/` | weapons | 181 | 0 | 0 | 0 | 181 | 0 | 0 |
| `o/` | containers, organic | 146 | 75 | 44 | 0 | 27 | 1,057 | 40,882 |
| `l/` | lights | 135 | 29 | 98 | 0 | 8 | 410 | 9,412 |
| `r/` | creatures | 105 | 2 | 0 | 0 | 103 | 772 | 11,200 |
| root | base animation, effects | 93 | 4 | 0 | 0 | 89 | 48 | 48 |
| `n/` | NPC heads/hair | 84 | 0 | 0 | 0 | 84 | 0 | 0 |
| `d/` | doors | 76 | 72 | 0 | 0 | 4 | 1,320 | 21,357 |
| `e/` | magic effects | 55 | 0 | 0 | 0 | 55 | 0 | 0 |

Authored collision is about a fifth of the visible triangles of the same models
(`i/` 20 %, `x/` 21 %, `f/` 10 %, `d/` 6 %). NC is mostly flora (grass, ferns, kelp, lily pads,
mushrooms), banners, hooks and candles; NCC is tapestries, rugs (`furn_rug_big_*`) and the
`furn_c_t_*` sign plaques. In `x/` the NC models are the Vivec banners (`ex_v_ban_*`), oars,
ropes and the Vivec waterfalls.

### The models AmiWind converts

Placements of the shipped areas (exterior references inside each town frame; interior geometry
references of the converted rooms: 43 Balmora rooms including Tharys Ancestral Tomb, and 15
Seyda Neen rooms: 13 in town, Addamasartus and the prison ship). Distinct models: 765.

| Area | Placements | RootCollisionNode | autogenerated | NC | NCC |
| --- | --- | --- | --- | --- | --- |
| Balmora exterior | 1,519 | 782 | 517 | 220 | 0 |
| Seyda Neen exterior | 635 | 378 | 43 | 214 | 0 |
| Vivec Arena exterior | 433 | 180 | 144 | 109 | 0 |
| Balmora interiors | 3,408 | 1,916 | 315 | 510 | 667 |
| Seyda Neen interiors | 1,004 | 579 | 148 | 175 | 102 |

In Morrowind about a third of the room placements (NC plus NCC) do not block the player.

## Stairs and ramps

Stairs were measured on both meshes of each model (Morrowind units). "Visual" is the drawn
staircase: risers between tread levels and the pitch of the nosing line. "RCN" is the authored
collision: the slopes of its upward faces.

| Model | Used in | Visual steps | Visual pitch | RCN | RCN upward faces |
| --- | --- | --- | --- | --- | --- |
| `in_hlaalu_hall_stairsl` / `r` | Balmora rooms (25 + 13) | 8 risers of 32.0 | 59 deg | 28 tris | ramps 38 and 45 deg |
| `in_hlaalu_room_stairsl` / `r` | Balmora rooms (9 + 1) | 8 risers of 32.0 | 68 deg | 22 tris | ramps 39 and 45 deg |
| `in_hlaalu_hallway_stairs`, `_ramp` | Balmora rooms (1 + 4) | (ramp) | - | 8 tris | 27 deg |
| `in_velothi_s_stairsl_01` | Balmora, Tharys Tomb (3) | 19 risers of 12.8 | 27 deg | 14 tris | 27 deg, 2 faces 51 deg |
| `in_velothi_s_ramplong_02` | Balmora (1) | (ramp) | - | 8 tris | 27 deg |
| `in_c_stair_plain_tall_01` / `_02` | Seyda rooms (1 + 1) | 17 risers of 3.2-17.2 | 64 deg | 16 / 22 tris | 44-45 deg |
| `in_c_plain_stair_short` | Seyda rooms (1) | 7 risers of 16.0 | 27 deg | 8 tris | 27 deg |
| `in_v_l_int_stairs_03` | Tharys Tomb (1) | 22 risers of 2.0-26.4 | 38 deg | 102 tris | real steps (risers 2.1-25.5) and 32-38 deg |
| `ex_hlaalu_steps_03` ... `_07` | Balmora (14) | 8-24 risers of 7-17 | 24-26 deg | 54-84 tris | 26-27 deg (side faces 34-43; `_07` 2 faces 57) |
| `ex_hlaalu_dsteps_01` | Balmora (1) | 8 risers of 10-31 | 40 deg | 88 tris | 35-45 deg, 4 faces 46 deg, 4 faces 48 deg |
| `ex_hlaalu_dsteps_03` | Balmora (41) | 1 riser of 27.1 | 30 deg | 16 tris | 45 deg, 4 faces 55 deg |
| `ex_de_docks_steps`, `_01`, `ex_de_shack_steps` | Arena, Seyda, Addamasartus | 1-2 risers up to 27.8 | 19-43 deg | 12 tris | 45 deg |
| `ex_vivec_b_wb_01` | Vivec Arena (6) | 7 risers of 2.4-20.5 | 27 deg | 112 tris | steps (risers 3.4-19.0), 16-30 deg |
| `ex_vivec_c_04` | Vivec Arena | mixed | - | 1,287 tris | mixed, many faces over 46 deg |

Findings:

- Morrowind's artists clip stairs with ramps. The collision of a staircase is a ramp at or
  under 45 degrees, just inside `sMaxSlope` 46, even where the visible stair is far steeper
  (Hlaalu interior stairs: 32-unit risers, 59-68 degrees). In Morrowind the player walks up the
  ramp, not the steps.
- The visible risers are all under the 34-unit step (32.0 is the largest regular riser). The
  visible stairs could be climbed step by step, but only on exact step surfaces. A convex hull
  over them becomes a 59-68 degree ramp that cannot be climbed.
- AmiWind's 0.69 limit (46.4 degrees) leaves about 1.4 degrees of margin over the 45-degree
  ramps. Quake's 0.7 (45.6 degrees) would also pass them, but nothing steeper.
- The exceptions are the 46-48 and 55-degree faces of `ex_hlaalu_dsteps_01` and `_03`
  (also not standable in OpenMW) and the two models whose RCN has real steps
  (`ex_vivec_b_wb_01`, `in_v_l_int_stairs_03`).

## How the AmiWind converter uses collision today

Since v0.0.48-dev2 (decided for the project, 22 October 2026) one collision-source rule applies in
every mesh converter: towns, Seyda Neen, rooms, census, prison ship, world scenery, CHIM exteriors
and CHIM rooms. It is `tools/collision_source.py`, written from OpenMW's rules (above):

- the model's `RootCollisionNode` when it is a direct child of a root node: only the triangles
  under `RootCollisionNode`s collide (source `rcn`);
- otherwise the drawn triangles (source `visual`); a `RootCollisionNode` deeper in the tree does
  not count (in the base game only `in_dagoth_bridge00` and `xin_dagoth_bridge00`);
- a root string starting with `NC` (any case) or `NCC`: nonsolid for the player (source `none`;
  AmiWind has no camera collision); an empty root `RootCollisionNode` too;
- `MRK`: the `Tri EditorMarker*` shapes never collide (`mwad.markers`, in `model_geometry`);
- `AvoidNode` subtrees never collide.

`export_refs` applies it to every model: a converter profile no longer opts in, and the
`meshes/i/`-only limit of the room converters (`interior_visual_profile`, `prepare_census`) no
longer limits the source. A profile may still require the authored collision
(`collision_source` `root_node`: the census and prison ship kit pieces,
`ex_imp_wall_stairs_01`/`_02`); a model without a root `RootCollisionNode` is then an export error.
Each export's `scenery-report.json` lists the source of every model (`collision_sources`: `rcn`,
`visual` or `none`, with the markers that decided it). `--collision-source profile` (on
`tools/build.py` and `tools/chim_build.py`, `AMIWIND_COLLISION_SOURCE`) keeps the rule before for
A/B: the profile opts in, only the exact strings `NC` and `NCO` make a model nonsolid.

Measured on the base game's 5,798 `Morrowind.bsa` NIFs (no game data written): the rule gives
2,680 `rcn`, 2,697 `visual` and 421 `none` (373 `NCO`, 48 `NCC`). Against the rule before, the
48 `NCC` models (tapestries, `furn_rug_big_*`, the `furn_c_t_*` sign plaques) become nonsolid and
the two Dagoth bridges collide with their drawn triangles; no root `RootCollisionNode` is empty;
the six `AvoidNode` shapes (one hidden shape in each `in_lava_*` pool, models with a
`RootCollisionNode`) never collide. Before the rule, the mesh converters already made `NCO` models nonsolid
(`source_collision`); `NCC` was solid.

The rest of the path:

- `tools/prepare_scenery.py` `model_geometry(..., collision=True)` reads every `NiTriShape`
  under any `RootCollisionNode` (or a node named `RootCollisionNode`) anywhere in the tree,
  hidden or not; `collision_source.model_collision` calls it only for a model with a root
  `RootCollisionNode`. The visual export (`collision=False`) skips hidden shapes and everything
  under a `RootCollisionNode`.
- `tools/prepare_mesh_bsp.py` `_prepare_model` passes that mesh to
  `tools/mesh_geometry.py` `collision_pieces`, shared by every converter and the estimators:
  - convex parts (`collision_parts`, at most 14 support points per hull,
    [COLLISION-CONVEX-LOSS-32](bugs/COLLISION-CONVEX-LOSS-32.md)). Those 14 points can leave the
    source surface outside the hull: a walkway deck that runs level and then slopes was cut as a chord
    up to 19.4 units under its planks, and the player sank into it
    ([CHIM-VIVEC-DOCK-WALKWAY-43](bugs/CHIM-VIVEC-DOCK-WALKWAY-43.md)). CHIM models of the 484 meshes
    measured in `config/collision-hull-surface.json` hold their walkable surface: a piece whose reduced hull
    leaves a point of its walkable faces more than 0.5 units deep gets points of those faces added until
    none is (`mesh_geometry.surface_hull`, since v0.0.46); walkable faces the stair rules then leave more than
    a step deep become authored plates. Keeping every point of such a piece, as first shipped, grew the
    memory of 1,196 of 1,351 frames and put six over the CHIM zone
    ([CHIM-HULL-SURFACE-HEAP-46](bugs/CHIM-HULL-SURFACE-HEAP-46.md)). `AMIWIND_COLLISION_HULL_POINTS`:
    `table`, the default; `all`, every mesh; `extremes`, the method before; `table-whole`, every point of
    such a piece (as first shipped). The collision surface gate of the CHIM model builder fails a mesh whose
    walkable collision lies more than a step over its pieces;
  - thin plates per authored surface for `hollow_collision`;
  - CHIM rooms (since v0.0.72-dev7): the meshes of the measured table `config/collision-room-plates.json` collide in
    a room with the authored plates of their own collision triangles (`chim.interior.room_plates`, with the room's
    hollow bevels), as the room's own `i/` meshes do. A convex piece is split only where a source triangle's centre
    lies inside its hull, so the hull of a shell (a passage, a socket, an arch) can fill the space its triangles leave
    open: the Dwemer entrance `ex_dwrv_enter00` round the Heart's sphere and round Akulakhan's Chamber's revolving
    drum closed both ways out of the end of the main quest (FIRST-KILL-SPHERES-STILL-BLOCK-72). Each row records what was
    measured; the room roof rule, the standing-room and underside rules and finer split tolerances were measured on it
    and still closed the passage. The Dwemer bridge `ex_dwrv_bridge10` was listed here first in v0.0.76: the hull of
    its deck and the raised curbs on either side filled the channel between them up to 29.5 units over the deck, so
    the ramp up onto the bridge in Arkngthand's Hall of Centrifuge met a wall instead of the deck and the walk to the
    door beyond it found no way; it is now on the room roof table instead (below), whose rule finds the same way with a
    third of the room model. Also since v0.0.76, from the room roof survey
    (ROOM-X-MESH-ROOF-SURVEY-48), the Dwemer ruin `ex_dwrv_ruin00`, whose pieces left most of its floor without a
    piece under it, so the standing box fell through it (at 480, 1,054 and 897 floor points 4 units apart in
    Arkngthand's Hall of Centrifuge and Deep Ore Passage and in Mudan Grotto), and the rope bridge `ex_ropebridge_01`,
    whose pieces covered its deck, so the box met a wall on about two thirds of it in Zainsipilu and Sargon. And the
    Dwemer wall section `ex_dwrv_wall40`, placed turned as the ramp up onto the Dwemer bridge in the Hall of
    Centrifuge (ROOM-WALL40-CONVEX-SINKS-RAMP-TOP-76): its four pieces held the standing box 1.2 to 2.3 units under its
    authored top where the ramp meets the bridge, 6.5 to 8.5 under it further east, and 3.5 to 3.8 over it lower down,
    so the step onto the deck was 8.52 to 10.89 units, past the step move's 8.5, and none of the twelve walks of
    `tests/test_local_route_walk.py` (six places on the ramp's top, at a walk and a run) reached the deck; with its
    plates the box stands 0.4 to 0.9 units over the authored top, the step is 7.6 to 8.35 at x -256 to -248 local
    (further east it is 9.0 to 10.7 on the authored top as well, so the way onto the deck is at the ramp's west side),
    and all twelve reach the door beyond the bridge. Its room model is 136,004 bytes against 27,028; it is placed in that room only. Changing
    the convex conversion for every mesh so that no walkable top sinks under its authored triangles would change every
    converted model whose top sinks and every room that places one, so it was not taken. Applied
    in the CHIM rooms stage, keyed per
    mesh: only a listed mesh's model and the rooms that place it change;
  - CHIM rooms, the room roof rule (since v0.0.48, for the meshes of `config/collision-room-roof.json`;
    [ROOM-PYLON-ROOF-48](bugs/ROOM-PYLON-ROOF-48.md)): a listed exterior mesh placed in a room has each convex piece
    that stands more than a step over a walkable face of its own triangles made the authored plates of those
    triangles, with exact standing bevels (`mesh_geometry.roof_plates`). Since v0.0.76 each piece is judged against
    every walkable face of its mesh as well (`tools/room_roof.py`): a piece also becomes plates when it takes the
    standing room the authored triangles leave over a floor of the mesh, from a step over the floor up to the standing
    box's height, more than 2 units (8 original units, the converter's split tolerance) deep. The rule judged by a
    piece's own faces misses a piece made of other faces: measured on the Dwemer bridge `ex_dwrv_bridge10` with the
    rule's profile, two pieces of its underside, a side and a curb's end face, with no walkable face of their own,
    stood 14.9 and 24.4 units over the deck at the bridge's end, and in Arkngthand's Hall of Centrifuge the standing
    box coming up the ramp stood 16 units over the deck on them. Judged against the whole mesh, 7 of its 22 pieces
    become plates instead of 5, the box stands on the deck within 0.21 units of where the authored plates hold it, and
    the walk from the ramp to the door beyond the bridge is found as with the plates; its room model is 58,552 bytes
    against 55,764 with the rule before and 187,584 as plates, so the bridge is on this table since v0.0.76 and off
    the room plates table. The rule runs in its own unit
    kind (`mesh-roof`), so only the listed meshes' units and the rooms that place them are built again. The `rule`
    text of `config/collision-room-roof.json` describes the own-face test only; the test against the mesh's floors
    lives in `tools/room_roof.py`. Since v0.0.76 the table lists nine more meshes of the room roof survey
    (ROOM-X-MESH-ROOF-SURVEY-48), measured in the rooms as the engine traces them: the stronghold ruin
    `ex_strongruin_fort05`, the Dwemer bridge `ex_dwrv_bridge00`, the Daedric statues `ex_dae_molagbal`,
    `ex_dae_mehrunesdagon` and `ex_dae_azura`, the Daedric pillar `ex_dae_pillar_03`, the tomb wall `ex_redwall_b_01`,
    the volcano `terrain_volcano` and the Vivec canton part `ex_vivec_h_15`. Over their 61 placements in 36 rooms the
    rule takes the floor points where the standing box could not stand at all from 18,169 to 439 (the plates: none),
    and their 45 room models (one per mesh and scale in a room) grow by 2,924,776 bytes in all; two rooms then need
    more than the 16 MB zone (Norenen-dur, Basilica of Divine Whispers and Berandas, Underground), none comes within
    11 MB of the 32 MB limit. Each mesh's numbers are its row of the table (`listed_v0_0_76`). A change of the table's
    meshes re-keys every room of the rooms stage (the rooms' shell holds the table whole); only the rooms that place
    a listed mesh change;
  - plates when the convex fill closes more than a step (`surface_collision_beyond`,
    exterior `x/` models of converted towns);
  - CHIM models (since v0.0.54, DOOR-USE-COLLISION-FILLED-53): a convex piece may not fill the room a player stands
    in over a walkable face of the same mesh, from a step over it up to the standing height
    (`mesh_geometry.collision_parts` `standing_room`): such a piece is split, and a piece that cannot be split becomes
    the authored plates of its triangles. The Redoran guard tower's top room over its trapdoor was solid before.
    The rule applies to the meshes of the measured table `config/collision-standing-room.json`;
    `AMIWIND_COLLISION_STANDING_ROOM=all` (every mesh) or `off` (the method before) for development builds only;
  - CHIM models, the floor room (since v0.0.75, for the meshes of its measured table;
    [BAKE-TELARUHN-ARCH-FLOOR-ABOVE-RAMP-75](bugs/BAKE-TELARUHN-ARCH-FLOOR-ABOVE-RAMP-75.md)): a convex piece may not
    stand more than a step (`player_hull.STEP_HEIGHT`, 34 original units, the engine's step) over a walkable face of
    the same mesh where the mesh leaves the standing box room and does not seal the face in. The split test above
    measures a triangle centre's depth to the nearest hull plane, so a walkable strip at the foot of a leg passes it
    while the hull's top stands far over it: Tel Aruhn's great arch put its threshold strip in one piece with a leg,
    its hull 30 to 43 units over the strip, and the player met a step of up to 55 units where the original has a
    slope. The floor rule (`tools/floor_room.py`) judges each piece by its hull's top over the mesh's walkable faces
    (points 16 units apart) minus their height; a piece over a step splits at its median whatever its triangle count,
    each part holding every point of its own triangles. The finished pieces (the stair rules rebuild some) are judged
    once more, and one over a step is made again from its own triangles; a plate the stair rules built without
    triangles of its own stays and is counted. Two hole checks fail a candidate: a split that leaves a point
    of the piece's triangles open becomes the authored plates of those triangles instead, and over the whole mesh,
    against the pieces of the method before, a triangle the old pieces held and the new ones do not is added as its
    authored plate; plates that still leave it open stop the build. A mesh the rule changes takes exact standing
    bevels (the approximate bevels of a sloped part reach over the floor beside it again). Measured on the arch: 18 to
    21 pieces, the floor stood over more than a step 22 samples to 0, the box's rest on the baked pieces more than a
    step over the original's 20 of 20 standable samples to 0, clipnodes 254 (chain) to 559 (exact union).
    The rule applies to the meshes of the measured table `config/collision-floor-room.json` (Tel Aruhn's great arch;
    a mesh joins it with its measured numbers and cost); `AMIWIND_COLLISION_FLOOR_ROOM=off` (the method before) or
    `all` (every mesh) for development builds only, refused for a release. It runs in its own unit kinds
    (`mesh-floor`, `mesh-stair-floor`), so every other mesh keeps its unit key: only the listed meshes' units, their
    model variants and the world units that place them are built again. Measured on the class count's worst ten
    models with `all` (not in the table): together 407 to 643 pieces and 5,358 to 14,395 clipnodes, their floor
    samples stood over 37,036 to 17. The Seyda Neen frame's legacy scenery, the town flora, the rooms and the posed
    models keep the method before;
  - CHIM models, the openings (since v0.0.75, for the meshes of `config/collision-open-room.json`, each a row of the floor
    room table too;
    GHOSTGATE-PASSAGE-SEALED-HULL-75): a convex piece may not fill room
    the authored collision leaves open to the standing box. Ghostgate's gate building sealed its own passage: the
    tube's 14 triangles (two walls and a vault, no floor, the land being the floor) all lie on their hull's boundary
    facing into it, so the split test never fires and the tube is one convex piece, the passage itself; the floor rule
    alone does not open it (the passage's floor is not the mesh's). The opening rule measures the open room on a grid
    2 units apart: a standing-box position where the box meets no authored triangle (a separating-axis test),
    reachable from outside the mesh's bounds through such positions, never from under its lowest point (a model
    standing on the ground is not entered from below). A piece whose exact standing hull holds an open position more
    than 8 original units deep (`floor_room.OPEN_ROOM_DEPTH`, the split test's own tolerance) splits like a piece over
    a floor, with the same hole checks and plates. Measured on Ghostgate's building: 51 to 176 pieces (7 floor and 90
    opening splits, no plates, 16 triangles made plates by the hole check), the standing box on the land along the
    passage blocked where the original leaves it free at 13,288 of 21,000 positions before and 499 after (469 of them
    against the west wall, which stands 0.8 units further in), the walk north through the passage clear at 0 of 35
    lines 8 units apart before and 19 after (the original's triangles as plates: 21), the lintels, walls and vault
    within 1 to 3 units of the original's, no surface point lost, standing clipnodes 710 to 4,480, the bake 38 seconds.
    Over every mesh the build indexes, a piece holds open room more than a step deep in 208 exterior models (6,728
    placements) by this yardstick, which does not tell whether the player reaches that room in play (behind a door,
    under water, over a roof); none of them joins without its own measurement;
  - CHIM models (since v0.0.54): a model whose pieces asked for exact standing bevels (stair plates, steep toes, deep
    walkable faces, authored ramps) takes exact bevels for the whole model (`chim.build.model_exact_bevels`); before,
    only a request for the whole mesh counted and those plates got approximate axial bevels, whose standing hull grew
    over the treads beside them (the Daedric shrine entry steps). `AMIWIND_COLLISION_PLATE_BEVELS=drop` keeps the method
    before;
  - CHIM models: authored collision kept under a slab a walkway runs under for a list of mesh names
    (`ex_velothi_temple_01`, `_02`; `--collision-underside names`, the default). General rules for every mesh
    are experimental (`rule`, `split`, `whole`, see [EXPERIMENTAL_FLAGS.md](EXPERIMENTAL_FLAGS.md) and
    [CHIM-VOS-TEMPLE-WALKWAY-41](bugs/CHIM-VOS-TEMPLE-WALKWAY-41.md)).
- Editor markers (`MRK`, since v0.0.43-dev4): the shared NIF reader `model_geometry` drops the
  `Tri EditorMarker*` shapes of a root-`MRK` model from drawing and collision, and
  `tools/editor_markers.py` takes every marker placement (hidden markers, MRK models with nothing
  else to draw) out of the drawn scenery at the input, keeping it as an invisible sound, effect
  or collision object in the build's emitter table (`emitters.json`). The rules are in
  `src/mwad/markers.py`; [COLLISION-NC-FLAGS-32](bugs/COLLISION-NC-FLAGS-32.md).
  Since v0.0.68 every collision marker of the game masters is solid, as in the original. The opening's 23 boxes keep
  their own tables (`tools/prepare_character.py`). The others are written by the image step into
  `id1/world-barriers.txt` (`tools/world_barriers.py collision_boxes`): the model's collision box, turned and scaled
  by the placement. For the three game files these are the five lids over Mournhold's districts, the wall at exterior
  cell 15,5 and the falling mage's platform. A box in a district the build presents as exterior cells is at its moved
  place. A box in a room the image does not hold (a district a MiniWind does not present, a room not among the image's
  maps) is left out and counted by game file and room in the image step's `world-barriers.json`; a box in a room the
  image holds stops the image step, since these boxes are placed outdoors only (MINIWIND-SOLID-BOX-ROOM-REFUSED-70,
  v0.0.70). The engine (`aw_barrier.c`) keeps the player out of these boxes, walking or levitating. A box goes once a
  script disables its reference (the world change list's row; the opening's boxes also keep their story condition),
  and `GetCollidingPC` reads the box the player last met. A plane with no thickness collides as a slab one unit thick.
- No converter reads `Bounding Box` nodes (the actor boxes come from the creature and NPC
  converters). The flora sprite path (`tools/prepare_tree_sprites.py` `collision_metadata`) keeps
  its own ground-vegetation rule. AmiWind has no camera collision.
- Collision is static; animated (`x`-prefixed) collision is not modelled.

| Converter | Scene | Collision source (since v0.0.48-dev2) | Before |
| --- | --- | --- | --- |
| `import_town.py` (`town_regions.visual_profile`), CHIM model builder (`chim/build.py`) | CHIM towns and regions | the rule, every model. Plates for the hand-made Hlaalu list (`ex_hlaalu_b_`, `_bal_`, `_bridge_`, `_dsteps_`, `_steps_`, `_wall_gate_`, `ex_velothi_temple_01`, `ex_velothi_temple_02`). Other `x/` models get plates when the convex fill closes more than a step. | RCN or visual for every model; `NCC` solid |
| `world_scenery.py` / `prepare_world_scenery.py` | open-world scenery | the rule | RCN or visual; `NCC` solid |
| `prepare_scenery.py` main, `prepare_mesh_bsp.py` main | Seyda Neen scenery | the rule | RCN only for `ex_de_ship` and `siltstrider`; every other model visual |
| `prepare_area.py` `build_room` (`interior_visual_profile`) | Seyda Neen rooms, Balmora interiors (`prepare_balmora_interiors.py`), town interiors and CHIM rooms (`town_interiors.py`, `chim_rooms.py`) | the rule; plates (exact bevels in Balmora) for `meshes/i/`; rocks and boulders convex | RCN only for `meshes/i/`; furniture, doors, lights, containers and `x/` pieces visual |
| `prepare_census.py` | Census and Excise Office | the rule; `meshes/i/` RCN required, plates | other models visual |
| `prepare_interior.py` | Imperial prison ship | the rule; `in_prison_ship` RCN required, plates | other models visual |
| `prepare_original_door_overlay.py`, `prepare_tree_sprites.py`, estimators | doors, flora, world estimate | the rule (estimators: `collision_source.uses_authored`) | RCN or visual |

All interior converters use the shared `collision_pieces`; they differ only in the profile they
pass. The two bug reports this closes in source:

- [COLLISION-RCN-SCOPE-32](bugs/COLLISION-RCN-SCOPE-32.md): models whose authored collision was
  ignored (Seyda Neen scenery, every non-`i/` model in rooms). Measured on the v0.0.47 release
  build's rooms and Seyda Neen scenery (below): Balmora rooms 1,805 of 3,408 placements change,
  Seyda rooms 378 of 770, Vivec rooms 6,220 of 13,271, Seyda Neen scenery 1,568 of 2,789.
- [COLLISION-NC-FLAGS-32](bugs/COLLISION-NC-FLAGS-32.md): `NCC` models were solid (the 667
  tapestry, rug and plaque placements of the Balmora rooms, 74 in the Seyda rooms); `AvoidNode`
  and empty `RootCollisionNode`s were not handled.

## Stair collision method 1 (the default)

Stair collision method 1 (`--stair-collision-method 1`, CHIM-STAIR-COLLISION-MESH-47) is the default since
v0.0.48-dev2 (decided for the project, 22 October 2026); `--stair-collision-method 0` keeps the method before (the
convex pieces with the stair rules) for A/B. It builds a flight's collision from the movement rules instead of
repairing convex pieces after the fact, and proves it by arithmetic instead of a walk (`tools/stair_mesh.py`):

- flights are found from the drawn level faces: treads that meet in plan within 2.5 units (a bevelled nosing between
  them) at a rise of 1 unit to a step (8.5 units: Morrowind's 34), three or more levels in a chain; a mesh with a
  RootCollisionNode takes a drawn face as a tread only where that node holds something under it (the original
  collides with it alone: a tree's roots are no flight; CHIM-STAIR-METHOD1-UNFIXED-48);
- the flights, their stairway mesh and the check come from the mesh as drawn, before a visual recipe or detail
  budget reduces it (the build's stair check reads it so); method 0's visible-tread rule keeps the reduced mesh;
- a flight whose collision (its RootCollisionNode, else the drawn mesh, as the convex pieces make it) already passes
  the check keeps it;
- otherwise it gets one ramp (the hull of its tread corners, the top through the nosings), or one solid block per
  tread where that ramp would stand more than a step over a tread, be steeper than walkable, or cut through other
  drawn geometry; the drawn steps are unchanged; the rest of the mesh is converted as before;
- the check: over every drawn tread with standing room, the surface the standing box rests on lies within a step
  of the tread, is walkable (normal z at least 0.69), leaves the box's height free, and neighbouring points whose
  drawn treads are within a step stand within a step. A mesh whose flights do not all pass keeps today's collision.

The check places the standing box's footprint over each tread point: the box rests on the highest support in
reach; a place where it does not fit or rests on a surface too steep to stand on is not a fault there, a tread with
no place to stand is. It was calibrated against the stair walks the v0.0.46 release build recorded, without walking
(`tools/stair_mesh_calibrate.py`): on the 2,896 tread points those walks covered (8.6 % of all), it agrees on 2,846
(98.3 %). Flights are climbed by one ramp per run of steps between landings where a ramp holds, by one block per
tread elsewhere (`stair_ramps` 'flight' keeps one ramp per whole flight selectable).

Walkways (rope bridges, docks, boards: rises of at most 2.5 units) are not stairs: they take in the level boards
they continue into and get sloped plates along their boards. The check also follows the standing box across every
seam between treads (from a ramp onto a landing or block, or the other way) and fails a lip over a step, a gap or a
blocked way.

Measured on the v0.0.46 release build's 1,380 exterior meshes (no build, no walk): 97 have flights (132); today's
collision fails the check on 34 of them; the check agrees with the recorded walks on 97.9 % of the 3,098 tread
points they covered. Method 1 changes 14 meshes (all their flights then pass; 13 failed before) at +11 % collision
bytes on those meshes (+3 % without one rope bridge and one curved stair), keeps 72 as they are, and cannot yet fix
11 (the ships, the shipwreck, the silt strider, an ashlander tent, Daedric ruins among them). Not tried in game yet.
`tools/stair_mesh_survey.py RUN --out DIR` repeats the measurement. Repeated on the v0.0.47 release build for the
default switch (22 October 2026, read only): the same 1,380 meshes, 97 with 132 flights, and the same result (14
changed, 72 kept, 11 not fixed). The new collision-source rule changes nothing there: CHIM models already read their
RootCollisionNode, and none of the 48 `NCC` models has a flight.

How a default build applies it:

- **Per mesh.** The CHIM model builder counts each distinct mesh's flights as drawn (`stair_mesh.flight_unit`,
  unit kind `stair-flights`, cached by content). Only the meshes with a flight are converted by method 1's own
  worker and unit kind (`mesh-stair`). Every other mesh keeps the default worker, profile and unit key (method 1 is
  method 0 exactly on a mesh without a flight), so the switch rebuilds the flight meshes only.
- **The check.** The check of every flight mesh goes into `chim-world/chim-stair-check.json` and the build summary.
  The build fails on a mesh that fails it under the collision it ships with, unless the mesh is on
  `config/stair-check-known.json`: the 11 meshes method 1 cannot fix yet (the ship, the shipwreck, the silt
  strider, an ashlander tent, two skewed Daedric ruins and a ruin entry, a shack, a tall house, a Hlaalu balcony and
  `ex_hlaalu_dsteps_01`), one class, CHIM-STAIR-METHOD1-UNFIXED-48. They are reported (status `known`), never
  dropped.
- **The authored stair ramp stays a ramp** (`tools/authored_ramps.py`, `stair_mesh.keep_stair_ramps`). A ramp of
  the collision mesh is a walkable face (normal z at least 0.69) more than 10 degrees from level. It belongs to a
  staircase when its centre lies over a drawn flight. The check (plane arithmetic): just over every such ramp, the
  collision must not be a face steeper than walkable, nor stand more than a step over it, where the authored
  surfaces themselves are not. A convex piece that does either becomes the authored plates of its own triangles
  (exact standing bevels), as the stair-plate rules do for a piece that invents a steep face. The plates are kept
  only when the stair check is not worse with them. Measured on the v0.0.47 build: 74 CHIM meshes have stair ramps
  in their RootCollisionNode, method 0 covers or steepens them on 14, and the guard repairs 12 (`ex_de_ship` is on
  the known list; `ex_v_palace_steps_01` keeps its pieces because the plates failed its stair check). In the rooms
  and the Seyda Neen scenery, 33 models with a RootCollisionNode have stair ramps (the Hlaalu, Velothi, common and
  Vivec stair pieces among them). After the new source rule, none of the room stair pieces has a ramp covered or
  steepened. The three that do are exterior meshes in the Seyda Neen scenery, all on the known list or repaired on
  CHIM (`ex_de_ship`, `ex_de_shipwreck`, `ex_common_house_tall_02`). The room converters do not run method 1.
  Applied to every walkable slope rather than to stair ramps only, the same repair would grow those meshes'
  collision by 58 % (a rock by x120) for no staircase, so it stays on stair ramps.

## Cost of using the authored collision

Clip-node cost is estimated with the converter's own estimator (`collision_pieces` plus
`prepare_mesh_bsp.standing_planes`, as in `tools/world_estimate_data.py` `mesh_costs`), summed
over placements. The compiled clip hull shares and splits planes, so these are relative numbers.
The compiled collision budget per map is 65,520 nodes (`prepare_mesh_bsp`).

| Change | Area | Clip nodes before | after |
| --- | --- | --- | --- |
| RCN as the source instead of the visual mesh (same proxy rules) | Seyda Neen exterior (86 models) | 63,576 | 13,247 (-79 %) |
| | Balmora rooms (all 166 models that have an RCN) | 241,216 | 111,108 (-54 %) |
| | Seyda rooms (all 120 models that have an RCN) | 132,555 | 98,707 (-26 %) |
| Exact plates (hollow + exact bevels) for every model instead of the current proxies | Balmora exterior | 288,146 | 2,213,931 (x7.7) |
| | Seyda Neen exterior | 35,781 | 933,771 (x26) |
| | Vivec Arena exterior | 142,511 | 532,853 (x3.7) |
| | Balmora rooms | 569,887 | 3,909,530 (x6.9) |
| | Seyda rooms | 169,059 | 1,345,814 (x8.0) |

With plates everywhere, single rooms reach 160,000-530,000 estimated nodes (Addamasartus 529,119;
Fighters Guild 196,200). That is far over the per-map budget, so "exact plates for everything" is
not affordable on the legacy engine. Using the RCN as the source is cheaper than today everywhere
it applies.

Measured again for the default switch (v0.0.48-dev2), on the v0.0.47 release build's own exports,
before (the rule before: profile opt-in, `NCC` solid) and after (the collision-source rule), same
proxy rules and profiles as each converter passes, summed over placements:

| Area | Placements | Changed | Clip nodes before | after |
| --- | ---: | ---: | ---: | ---: |
| Balmora rooms (43) | 3,408 | 1,805 | 507,527 | 285,836 (-44 %) |
| Seyda Neen rooms (13 and Addamasartus) | 770 | 378 | 149,774 | 114,304 (-24 %) |
| Vivec rooms | 13,271 | 6,220 | 4,302,819 | 3,569,324 (-17 %) |
| Seyda Neen scenery | 2,789 | 1,568 | 344,060 | 93,495 (-73 %) |

These differ from the 8 October table above because the baseline differs: there every model with
an RCN was compared against its visual mesh; here today's converters (rooms already used the RCN
for `meshes/i/`, and `NCO` was already nonsolid) against the rule. On the changed placements only:
Balmora rooms 234,412 to 12,721 (-95 %), Seyda Neen scenery 329,641 to 79,076 (-76 %), in line with
the earlier -54 % and -79 %. The CHIM exteriors do not change (they already read every RCN).

## Recommendations

Status 22 October 2026: 1, 2 (for CHIM stairs, through stair collision method 1 and the
authored-ramp rule) and 5 are in source for v0.0.48-dev2; 3 and 4 stand.

1. **One collision-source rule for every converter.** Every mesh converter (towns, Seyda Neen,
   rooms, census, prison ship, world scenery, CHIM) should follow Morrowind:
   - Use the root `RootCollisionNode` when present, otherwise the visual triangles. Make this
     the default of `export_refs`, not a per-profile opt-in, and remove the `meshes/i/`-only
     condition in `interior_visual_profile` and `prepare_census`.
   - `NC*` means nonsolid (`collision_none`). `NCC` also means nonsolid for the player, because
     there is no camera collision.
   - `MRK` drops `Tri EditorMarker*` shapes; `AvoidNode` subtrees are excluded.
   - An empty root `RootCollisionNode` means nonsolid (none exist in the base game).

   Put this in one shared function next to `model_geometry` with a unit test on synthetic NIFs.
   This repairs COLLISION-RCN-SCOPE-32 and COLLISION-NC-FLAGS-32 and lowers clip nodes where it
   changes anything.
2. **Stairs: collide with the authored collision first.** With the RCN as the source, the
   convex proxy of a stair's ramp RCN is the ramp itself (26-45 degrees), so it is walkable
   without a stair heuristic. The stair rule (exact plates where a convex piece over a staircase
   is steeper than walkable, clip ramp as fallback) is still needed for:
   - models without an RCN;
   - RCNs with real steps (`ex_vivec_b_wb_01`, `in_v_l_int_stairs_03`);
   - convex pieces that merge a ramp with neighbouring surfaces.

   Run it on the RCN, not the visual mesh.
3. **Keep the walkable limit at or above 0.69**, and never round authored 45-degree ramp normals
   down: the margin is about 1.4 degrees.
4. **No plates for everything** on the legacy engine (estimate x3.7-x26 clip nodes, rooms over
   the budget). Plates stay limited to the hand-made list, stair pieces and closed-space
   exceptions. CHIM's per-chunk collision can revisit this with real triangle collision.
5. **Gate it.** A converter report should list, per model, the collision source (RCN, visual,
   none) and the NC/NCC/MRK markers. A test should fail when a model with a root
   `RootCollisionNode` is converted from its visual mesh, or when an NC model is solid.

## How the numbers were measured

Read-only, in the builder container (`amiwind-builder`, `--network none`, `--pull never`), with
the Data Files mounted read-only. Steps:

1. Every NIF in the three archives and the loose `Meshes` folder was parsed with the repository's
   PyFFI adapter (`prepare_scenery.nif_reader`), then walked with OpenMW's rules (above) and
   with AmiWind's (`model_geometry`).
2. Town placements are the base-master exterior references inside each town frame
   (`config/balmora.json`, `seyda_area.json`, `vivec_arena.json`; 256-unit margin). Room
   placements are `mwad.interior.select_geometry` of each converted cell.
3. Stair figures come from the triangles that `model_geometry` exports. Treads have a normal
   within 10 degrees of vertical; levels are clustered at 1 unit, steps are consecutive levels
   2-34 apart, and pitch is rise over the horizontal distance between the first and last tread
   centroids.
4. "Steepest face over a tread" is the lowest proxy face above a tread centroid among the
   proxies that start at the tread.

## References

- OpenMW 0.51.0:
  - `components/nifbullet/bulletnifloader.cpp` (`load`, `findBoundingBox`, `handleRoot`,
    `handleNode`, `handleGeometry`);
  - `components/nif/node.cpp` (`NiTriShape::getCollisionShape`), `components/nif/niffile.cpp`
    (record types `RootCollisionNode`, `AvoidNode`, `NiCollisionSwitch`, `NiStringExtraData`,
    `BSXFlags`);
  - `components/resource/bulletshape.hpp` (`VisualCollisionType`);
  - `apps/openmw/mwphysics/physicssystem.cpp`, `constants.hpp`, `stepper.cpp`,
    `movementsolver.hpp`; `components/misc/constants.hpp`;
  - tests in `apps/components_tests/nifloader/testbulletnifloader.cpp`.
- NIF records (NetImmerse 4.0.0.2): `NiNode`, `RootCollisionNode`, `AvoidNode`, `NiTriShape`,
  `NiTriShapeData`, `NiStringExtraData`.
- AmiWind:
  - `tools/prepare_scenery.py` (`model_geometry`, `export_refs`);
  - `tools/prepare_mesh_bsp.py` (`_prepare_model`, `standing_planes`);
  - `tools/mesh_geometry.py` (`collision_pieces`, `collision_parts`, `shell_collision_parts`);
  - `tools/town_regions.py` (`visual_profile`), `tools/prepare_area.py`
    (`interior_visual_profile`);
  - `tools/prepare_census.py`, `tools/prepare_interior.py`, `tools/prepare_tree_sprites.py`
    (`collision_metadata`), `tools/player_hull.py`.
