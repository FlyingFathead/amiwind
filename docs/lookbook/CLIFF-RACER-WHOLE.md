# Look book page CLIFF-RACER-WHOLE

_Generated from tests/lookbook/pages.json with AmiWind v0.0.79-dev3._

The cliff racer is drawn whole: wings joined to the body, no holes.

## What the maintainer confirmed

The cliff racer (and its blighted and diseased kinds, one mesh) is baked whole from its source: every source triangle on shared vertices, no open edge, the whole surface kept.

- 2026-11-18, on v0.0.67-dev2: the maintainer's report of the regression: the racer had been whole since the v0.0.58 fix (CREATURE-RACER-MESH-SPIKE-58)
- 2026-11-28, on v0.0.69: the maintainer accepted the plain, blighted and diseased racer of the v0.0.69 release image as whole, from a full turn of each
- 2026-12-05, on v0.0.72-dev4: the maintainer accepted the plain racer of the v0.0.72-dev4 image as whole, from a full turn of it; its model file is the same as on v0.0.69

## How it is checked

tools/whole_model_check.py on the actor library a build makes, as an early check of the builder (tools/build_preflight.py: phase stored, after:actor-library and after:actor-methods): every model file of r/cliffracer.nif in the library must have the page's 965 triangles on 667 vertices, no open edge and one piece once equal positions are welded, and 100 % of its source's surface within 0.5 units of the model and 100 % of the model's surface within 0.5 units of the source (exact distances, samples every 0.5 units), the source posed at its idle's first time; the three records must be drawn with that mesh. In the poses: the source's 244 joins (two of its vertices at one point, where its parts meet) must stay closed in every pose the engine draws, the model posed from its decoded file by its animation table at every whole frame of the table with the engine's own arithmetic, each join's two copies on the same point of the engine's grid, and on the same bones, weights and rest positions so that the blend between two frames cannot part them either. A model that fails stops the build. Run on v0.0.72-dev5 (2026_12_05_v0.0.72-dev5_full-v0.0.72-dev5_ea483f8, model progs/c_64031b3f740e_k.mdl, SHA-256 76c7bf10d890...): 965 triangles, 667 vertices, 0 open edges, 1 piece; 100 % of the source surface within 0.5 units (farthest 0.443) and 100 % of the model surface within 0.5 units of the source (farthest 0.484); 244 joins, none open in the 285 frames of its table. The same model file is in every build from v0.0.69-dev1 to v0.0.72-dev5, the two accepted images included. The margin to the 0.5 line is the precision of the model's 8-bit encoding (the stored rest frame's grid step on this model is 0.41, 0.88 and 0.44 units on the three axes), not an open seam. Not measured here: the shape of each part in the poses (its width and depth against the source posed the same way).

- 965 of 965 triangles, 667 vertices, 0 open edges, the whole surface within 0.5 units of its source
- one piece, as its source; the model's own surface within 0.5 units of the source (no spike, no stray face)
- the source's 244 joins closed in every pose the engine draws from the model's animation table (the decoded model posed as the engine poses it)
- every model file of the mesh in the library (the standing model and the mover, each scale, a test build's method copies); the plain, blighted and diseased records drawn with it

Status: checked on every development build.

## The code it lives in

- `tools/creature_library.py`: `bake` (the creature library's bake: a mesh whose gallery profile says whole takes the whole route, and the stage stops on a whole-profile model that is not whole)
- `tools/creature_whole.py`: `whole_meshes`, `whole_model`, `bake`, `unit` (the whole route: the profile read and every source triangle on its source vertices on the racer's own table)
- `tools/creature_tables.py` (the creature tables and their profiles)
- `tools/whole_model_check.py`: `verdict`, `check_library`, `stored`, `after` (the build's stop: the model the actor library stage wrote, measured against this page's numbers)

## The code it guards

A change to these lines must pass this page first (`tools/lookbook.py`, tests/lookbook/guards.json):

- `tools/creature_library.py`, the block marked `LOOKBOOK CLIFF-RACER-WHOLE` (confirmed 2026-12-05 on v0.0.72-dev4)
- `tools/creature_whole.py`, the block marked `LOOKBOOK CLIFF-RACER-WHOLE` (confirmed 2026-12-05 on v0.0.72-dev4)
- `tools/whole_model_check.py`, the block marked `LOOKBOOK CLIFF-RACER-WHOLE` (confirmed 2026-12-05 on v0.0.72-dev4)

## Feature pages

- [ACTOR_RECORDS.md](../ACTOR_RECORDS.md)

## Register entries

<!-- the register history below is rendered from docs/bugs/bugs.json when the page is rendered -->

### [CREATURE-RACER-MESH-SPIKE-58](../bugs/CREATURE-RACER-MESH-SPIKE-58.md)

The cliff racer's model is drawn broken: the wings do not join the body, the parts sit apart, and a long spike runs far below. State: fixed, fixed in v0.0.67-dev3; found in v0.0.57-dev4.

- 2026-11-18 Cause of the regression found by number: from v0.0.66-dev3 the creature library bakes every creature with the skeletal method (its own animation table), whose model is the resident bake; the gallery profile that keeps the cliff racer whole was not read there. The racer was baked to 474 of its 965 triangles, every triangle on three vertices of its own with its own baked texture tile (474 tiles against the 21 texture islands of the whole model), 62 open edges, two pieces; 66 per cent of the whole model's surface within half a unit of it. And its root bone is named root bone, not Bip01, so its ow
- 2026-11-18 Guarded by the look book page CLIFF-RACER-WHOLE (docs/lookbook/CLIFF-RACER-WHOLE.md): The cliff racer is drawn whole: wings joined to the body, no holes; a change to the code it lives in must pass that page before it is merged (docs/LOOKBOOK.md).
- 2026-11-18 fixed in source: a commit on the dev line, v0.0.67-dev3 line (cfcc4d9a) (tests/test_creature_whole.py and the whole route baked on the game data, measured against the v0.0.65 whole model)
- 2026-11-18 regressed on v0.0.67-dev2 (was fixed in v0.0.58): A regression on the v0.0.67-dev2 image (the maintainer's picture, 2026-11-18): a cliff racer in the Ashlands (`cliff racer`, reference 393760, model progs/c_64031b3f740e_k.mdl) is drawn as flat wing plates apart from a thin body, full of holes, as before the v0.0.58 fix. Whether the blighted cliff racer is whole too is to be checked; if it is, its model is the reference for the plain one.
- 2026-11-19 shipped: a development build, v0.0.67-dev3 (a375b13f) (the fix commit cfcc4d9a is an ancestor of the delivered dev3 head a375b13f (git merge-base --is-ancestor) and not of the dev2 head 0d6f7ab7)
- 2026-11-28 confirmed by the maintainer: the maintainer, v0.0.69 (d70955cf9, build 2026_11_28_v0.0.69_full-v0.0.69-release_494c872) (three 360-degree turntable videos of the cliff racer, the blighted and the diseased cliff racer (one mesh), recorded on the release image with its own engine at 32 MB Fast in the combat playground with the orbit camera, one variant per video)

### [LOOKBOOK-CLIFF-RACER-NOT-ENFORCED-72](../bugs/LOOKBOOK-CLIFF-RACER-NOT-ENFORCED-72.md)

The cliff racer's confirmed whole model is not protected by a running check, so a change to the creature bake can break it again unnoticed. State: fixed, fixed in v0.0.76; found in v0.0.72-dev5.

- 2026-12-07 confirmed by a build: the v0.0.72-dev7 build and a test build, v0.0.72-dev7 (6d65849f9; test build bcb4af54a) (build log: the whole-model check after the actor library stage)
- 2026-12-24 confirmed by a test: the stale review, v0.0.76-dev4 line (ea09ba170) (with src, tools and tests on the import path: python3 -B -m unittest -v tests.test_whole_model_check)
- 2027-01-01 shipped: a release build, v0.0.76 (5f696ee31, build 2026_12_25_v0.0.76_full-v0.0.76-release_5f696ee) (the commit the recorded check ran on, ea09ba170, is in the history of the release's source commit 5f696ee31)
