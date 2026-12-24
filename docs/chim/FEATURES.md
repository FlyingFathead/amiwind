# CHIM feature tracker

_Generated from `docs/chim/features.json` with AmiWind v0.0.76-dev3._

<!-- Generated whole by tools/chim_features.py render from docs/chim/features.json; do not edit by hand. -->

What the [CHIM engine](README.md) has done for AmiWind, feature by feature: what each feature does, where it stands, the gain that was measured (what was compared, how and when) and how Quake's visibility culling still works with it. Generated from [`features.json`](features.json); a test fails when this page is stale. Bugs are on the [CHIM bug tracker](../bugs/CHIM_TRACKER.md); ideas and held-back work are collected in [CHIM ideas](IDEAS.md). How far the open world has been converted, cell by cell, is on the [CHIM cell tracker](CELL_TRACKER.md).

CHIM version: 0.2.2. 48 features: 21 shipped, 1 in this release, 21 in progress, 4 planned, 1 ideas. Updated 23 October 2026.

## What CHIM has done so far

The headline measured gains. Each links to its feature, which says what was compared. Emulator figures are relative until a frame has been measured on a real accelerated Amiga.

- **Every asset stored once:** Balmora exterior: 162.1 MB of legacy region maps to 21.3 MB of CHIM world (7.62 times smaller). *builder output, 9 October 2026.* [Details](#every-asset-stored-once)
- **Every asset stored once:** Seyda Neen with the intro docks and the courtyard: 190.4 MB to 7.83 MB (24.3 times smaller). *builder output, 9 October 2026.* [Details](#every-asset-stored-once)
- **Streaming with no region stop:** Bytes read on the Balmora door walk: 73.5 MB to 40.7 MB. *builder output, 8 October 2026.* [Details](#streaming-with-no-region-stop)
- **Crossings without a level change (type 1):** Not like for like: the type 1 prototype creates no entities in joined frames, so its worst frame after a light-area crossing (42 ms at 128 MB, 66 ms at 16 MB, against type 0's 83 and 373 ms) does not show how much faster a complete crossing would be. *emulator, relative, quiet machine, 20 October 2026.* [Details](#crossings-without-a-level-change-type-1)
- **Incremental frame world:** At most 16 KB copied per update instead of 405 KB; 85 chunk copies instead of 4,504. *emulator, relative, loaded machine, 9 October 2026.* [Details](#incremental-frame-world)
- **Chunk pinning: no holes in the town:** Steps with a chunk missing its ground inside the collision margin on the maintainer's Balmora route: 860 to 0. *host simulation, 9 October 2026.* [Details](#chunk-pinning-no-holes-in-the-town)
- **No disk writes during play:** Time spent "not validated" during play: 3.7 % to 0 %; write bursts during play: 6 in 410 s to 0 in 1,355 s. *emulator, relative, loaded machine, 9 October 2026.* [Details](#no-disk-writes-during-play)
- **Quake's visibility culling kept effective:** Brush models sent to the renderer: 512-654 to 46-114; BSP nodes walked per clipped face: 27-52 to 8.6-9.9. *exact counts, 8 October 2026.* [Details](#quakes-visibility-culling-kept-effective)
- **Faster frames in town:** Slow preset (cycle-exact 68040 at about 50 MHz): median frame 2.0-4.1 s to 1.1-1.6 s, 1.6-2.6 times faster. *emulator, relative, loaded machine, 9 October 2026.* [Details](#faster-frames-in-town)
- **Far terrain: the distant view:** Far layer in the low Hunk: 13.2 KB for Balmora; drawing it costs 30.6-43.7 ms per frame on the slow preset at the bridge and east-bank poses. *emulator, relative, loaded machine, 9 October 2026.* [Details](#far-terrain-the-distant-view)
- **Build cache and prerendered store:** Image step on MiniWind maps, warm: BSP optimizer 388 s to 5.7 s, hidden-surface cull 48 s to 6.6 s, byte-identical outputs. *builder output, loaded machine, 9 October 2026.* [Details](#build-cache-and-prerendered-store)
- **Statics and flora sprites streamed with their chunks:** Seyda Neen: largest free Hunk gap after the first load 1,099,200 B to more than 2,097,200 B. *emulator, relative, loaded machine, 9 October 2026.* [Details](#statics-and-flora-sprites-streamed-with-their-chunks)
- **Ground stored once:** Seven CHIM region cells (coast and sea floor): 9.0 MB of frames to 1.9 MB with references and the compiled terrain hull, 0.91 times the 2.1 MB of open-world maps they replace. *builder output, 10 October 2026.* [Details](#ground-stored-once)
- **Fewer faces per mesh (planar merge, meshoptimizer for large shells):** Every mesh of the v0.0.36-dev3 world's CHIM areas: 101,153 to 99,052 faces with planar merge; the arrival ship 4,046 to 3,690 faces with closed seams (torn seam 2.2 % to 0) and about a seventh of the shape error. *exact counts, 11 October 2026.* [Details](#fewer-faces-per-mesh-planar-merge-meshoptimizer-for-large-shells)
- **Extra Fast RAM as CHIM cache, automatic:** 128 MiB against 16 MiB Fast RAM, two sessions each: failed zone loads 625-655 (Seyda Neen) and 288-312 (Ebonheart plaza) to 0, evictions on a 58 s flight 487-550 to 0; frame time unchanged within drift. *emulator, relative, quiet machine, 17 October 2026.* [Details](#extra-fast-ram-as-chim-cache-automatic)
- **Cells ahead read into spare Fast RAM:** Open-world cell crossings: median 452 ms to 209-223 ms, worst 724 ms to 477-498 ms; seconds with a frame of 300 ms or more 11 to 2-3 of 178; a four-cell corner 426 ms to 146-239 ms; one heavy crossing (cells 10,0 to 11,0) 598 ms to 245 ms. *emulator, relative, loaded machine, 18 October 2026.* [Details](#cells-ahead-read-into-spare-fast-ram)

Several features also have a cost, listed under their caveats: CHIM leaves less of the Hunk free at the load peak, spends more time outside the 3D view and draws slightly more spans. Each shipped feature names the CHIM version it came with; the features marked "in this release" are in the development line of CHIM 0.2.2, not yet published.

## Features by status

| Status | Meaning | Features |
| --- | --- | --- |
| Shipped | in a published release | 21 |
| In this release (CHIM 0.2.2) | in the line that becomes the next release; not yet published | 1 |
| In progress | being built or measured; not finished | 21 |
| Planned | decided; no finished design or code | 4 |
| Idea | written down, not decided | 1 |

### Shipped

| Feature | Area | What it does | Measured gain |
| --- | --- | --- | --- |
| [Every asset stored once](#every-asset-stored-once) | World format and disk | Every mesh, collision hull and texture of an exterior is stored once and placed by reference, instead of being copied into every region map that can see it. | 7.62 times smaller for Balmora, 24.3 times for Seyda Neen |
| [Pure CHIM towns: no legacy maps shipped](#pure-chim-towns-no-legacy-maps-shipped) | World format and disk | Balmora and Seyda Neen (with the intro docks and the courtyard) are drawn only by CHIM; the legacy region maps of a CHIM town are neither built nor shipped. Seyda Neen is regenerated from your data, so the temporary heap bypass for three recorded maps ends. | not measured |
| [Streaming with no region stop](#streaming-with-no-region-stop) | Streaming and memory | The land is cut into chunks of 256 units. A ring of chunks around the player is resident and chunks join and leave a little at a time, within a per-frame budget, so crossing a region border no longer loads a whole map. | 40.7 MB read instead of 73.5 MB on the door walk |
| [Incremental frame world](#incremental-frame-world) | Streaming and memory | When a chunk joins or leaves the ring, only the leaves it touches are relinked, instead of rebuilding the whole frame world on every crossing. The full rebuild is kept as a selectable method (chim_graft_mode 0). | 16 KB copied per update instead of 405 KB |
| [Chunk pinning: no holes in the town](#chunk-pinning-no-holes-in-the-town) | Streaming and memory | Chunks are pinned only while they load, farther chunks give way first, small blocks come from the high end of the memory zone and the ground never waits for a building. A chunk shows as soon as its ground is in. | holes on the maintainer's route 860 to 0 |
| [Zone walk gate](#zone-walk-gate) | Builder and tools | The builder runs the engine's own zone code over a walk through every frame and fails the build when a step leaves the player without ground. | not measured |
| [Strict heap gate and a fixed chunk zone](#strict-heap-gate-and-a-fixed-chunk-zone) | Streaming and memory | CHIM reserves one chunk zone of fixed size in the Hunk when a town loads. The builder checks every CHIM area against the engine's own numbers (active ring, load ring, largest block) before the game ever runs. | Seyda Neen passes the strict heap gate with room to spare |
| [No disk writes during play](#no-disk-writes-during-play) | Engine | Diagnostic logs stay in memory during play and are written on request or when the game is left, so a closed emulator or a power cut no longer lands in the middle of a write and leaves the volume "not validated". | time "not validated" in play 3.7 % to 0 % |
| [Quake's visibility culling kept effective](#quakes-visibility-culling-kept-effective) | Rendering and visibility | Placements are linked to the leaves they touch, terrain is world geometry with shallow per-chunk trees, and each chunk carries a row of the placements a view from it may see. Nothing is a func_wall that vis ignores. | 46-114 brush models sent instead of 512-654 |
| [Terrain as world geometry](#terrain-as-world-geometry) | Rendering and visibility | Each chunk's ground is a small BSP subtree grafted under the frame's world, so Quake's visibility, collision and water work on it as on any map, and the terrain occludes what lies behind it. | not measured |
| [Faster frames in town](#faster-frames-in-town) | Rendering and visibility | The shallow per-chunk trees and the far smaller number of models sent to the renderer cut the time a frame takes at the Balmora cameras. | 1.6-2.6 times faster on the slow preset |
| [Far terrain: the distant view](#far-terrain-the-distant-view) | Rendering and visibility | A resident low-detail layer of the land for the frame and beyond its edge (maps/<frame map>.far, written once per frame by the builder), drawn past the fog plane in the fog colour like the v0.0.32 horizon, so valleys and far land are not empty fog. | 13.2 KB, 31-44 ms per frame on the slow preset |
| [Texture effects (.chimfx)](#texture-effects-chimfx) | World format and disk | An optional effect file can add specks of chosen colours to chosen textures, identical in every build and off unless selected. It began as a bug: the first CHIM worlds showed bright specks because their textures skipped the palette guard. | not measured |
| [Island-wide audits as build gates](#island-wide-audits-as-build-gates) | Builder and tools | Each geometry or collision finding names its mechanism, sweeps every mesh that goes through the same converter path, is fixed once in the shared converter and stays as a gate: seam tears, the stair walk of every flight, terrain hull bevels, sky-bank texels and the memory fit. | not measured |
| [The CHIM builder](#the-chim-builder) | Builder and tools | tools/build.py --builder chim builds the CHIM world from your own Morrowind data with the same stages, --jobs, profiler and receipts as before; receipts record builder, chim_version and world_format. The legacy builder stays in the code and selectable. | Balmora exterior stage 5.2 minutes against 8.5 (different hosts) |
| [Build cache and prerendered store](#build-cache-and-prerendered-store) | Builder and tools | Stage fingerprints let a development build reuse the finished stages of an earlier run, a per-file asset pool reuses converted sounds and movies, a per-map pass cache reuses the image step's optimizer, cull and stair-walk passes, and the prerendered store (--prerendered DIR) keeps finished stage outputs (CHIM worlds, interiors, region maps) across runs and workspaces. Releases write the store but never read it. | image passes 388 s to 6 s when warm |
| [MiniWind quick test build](#miniwind-quick-test-build) | Builder and tools | A builder type for quick playtests: Balmora on CHIM with its interiors and what the engine needs, booting straight into Balmora. Development versions only; marked as a partial-area test. | not measured |
| [dbg tp, doors and saves on CHIM towns](#dbg-tp-doors-and-saves-on-chim-towns) | Engine | Every check that a scene exists (dbg tp arrivals, quick start, doors, saves and loads, the scene picker) goes through one function that finds the scene's map or the town's CHIM frame map, so a pure CHIM image works with the same commands as a legacy one. A save made in CHIM Balmora loads in either kind of image. | not measured |
| [Legacy and CHIM side by side](#legacy-and-chim-side-by-side) | Engine | chim_towns 0 brings back the legacy region maps for an A/B in one session; the console states which mode every town runs in, and start-up prints how many towns are on CHIM. No working method is deleted. | not measured |
| [Statics and flora sprites streamed with their chunks](#statics-and-flora-sprites-streamed-with-their-chunks) | Streaming and memory | The frame map tags its static models and flora sprites with their chunk; the engine loads and links them when the chunk joins the ring and frees them when it leaves, instead of holding all of them in the map's fixed cost in the Hunk. | Seyda Neen Hunk gap 1.1 MB to 2.1 MB |
| [--heap-mb builder option](#--heap-mb-builder-option) | Builder and tools | A builder option like --jobs: the map heap in MiB, exact, default 11; beyond the safe profile it prints one loud warning and runs anyway, and every gate uses the build's own value. | not measured |

### In this release (CHIM 0.2.2)

| Feature | Area | What it does | Measured gain |
| --- | --- | --- | --- |
| [Extra Fast RAM as CHIM cache, automatic](#extra-fast-ram-as-chim-cache-automatic) | Streaming and memory | At start-up the free Fast RAM beyond a margin (2 MiB plus an eighth of all Fast RAM) becomes CHIM zone banks that survive map changes, one per memory region, each under 2 GiB, no other upper limit; the look-ahead grows with it. 16 MiB takes nothing. A startup notice (M skips), Options > Video > Extra RAM and -chimcache override it. | zone failures and evictions to 0 at 128 MiB |

### In progress

| Feature | Area | What it does | Measured gain |
| --- | --- | --- | --- |
| [Crossings without a level change (type 1)](#crossings-without-a-level-change-type-1) | Streaming and memory | The region frames around the player run as one window in one frame world, so walking from one cell into the next streams instead of restarting the level. The builder's default since v0.0.47 (decided for the project, 2026-10-21): chim crossing 1 in the game's start-up settings; chim crossing 0 gives type 0 back. Towns, doors and saves keep the level change. | not like for like: type 1 creates no entities yet |
| [Modular NPCs](#modular-npcs) | Characters | Humanoid NPCs are assembled from shared body parts converted once, with one small recipe per actor, instead of one complete baked model per actor. Equipment changes and looting can then change how an actor looks. The baked whole-actor method stays selectable. | about 0.4 million triangles in parts against 12.3 million baked |
| [People and creatures in the region frames](#people-and-creatures-in-the-region-frames) | Characters | Every CHIM region frame map places the NPCs and creatures of its cells as a town frame places its residents. Actors start where the game puts them: each at its authored position and rotation, ground contact within 32 units of the ground, and one authored higher kept where it is and listed with its height and script. Levelled creature lists are deferred: the game rolls them at the player's level. Experimental, off by default. | 781 actors in 336 region frames, none before |
| [NPC pathfinding and companions](#npc-pathfinding-and-companions) | Characters | A ladder that starts with plain Quake chase movement and stair climbing, and escalates only when stuck: a local ping, then A* on a small walkable graph stored with the chunks. dbg companion is a prototype follower that tests the first steps. | not measured |
| [Routed standing hulls for many-piece models](#routed-standing-hulls-for-many-piece-models) | Builder and tools | Models with more than 16 collision pieces get one routed standing hull (same solid set, nested routing) instead of a long chain of pieces, in CHIM and in the legacy converter alike; tools/hull_chain_audit.py sweeps every map for deep hull chains. --model-hull (auto, chain, routed or balanced) keeps every method selectable. | not measured |
| [Stairway collision mesh (stair collision method 1)](#stairway-collision-mesh-stair-collision-method-1) | Builder and tools | A flight of stairs whose collision fails a geometric check gets one ramp per run of steps, or one solid block per tread, as its collision; the drawn steps are unchanged. The check is plane arithmetic on the collision, no walk. The default since v0.0.48-dev2 (decided for the project, 22 October 2026), per mesh: only meshes with a flight use it; an authored stair ramp a convex piece makes steeper becomes plates. --stair-collision-method 0 keeps the method before. | not measured |
| [CHIMport: the whole island, cell by cell](#chimport-the-whole-island-cell-by-cell) | Builder and tools | An autobuilder that converts every exterior cell with everything placed in it to CHIM, from the sea at the edge of the map inwards ring by ring, runs every builder audit on each cell, records its figures and feeds the CHIM Progress Tracker. | not measured |
| [Memory estimator](#memory-estimator) | Builder and tools | A predictor of how many bytes the chunk zone must hold at any position on the island, before anything is built, from the distinct models in the ring, terrain, catalogue entries and textures. | about 20 % to 40 % accuracy |
| [Vivec on CHIM (milestone M3)](#vivec-on-chim-milestone-m3) | Roadmap | Stage A moves the Vivec Arena canton onto CHIM with the v0.0.32 parity gates; stage B puts all of Vivec on CHIM (one city frame does not fit the engine's coordinate range: the frame layout is an open decision). | not measured |
| [CHIM cells inside the legacy open world](#chim-cells-inside-the-legacy-open-world) | World format and disk | Finished CHIMport cells (the seabed, the coast, a region or a cell list) replace their legacy open-world maps one cell at a time, in place and under the same map names, so the island moves to CHIM area by area. | not measured |
| [Run-time scale and tilt of shared models](#run-time-scale-and-tilt-of-shared-models) | World format and disk | One stored model per mesh instead of one per scale and tilt: the placement carries the full rotation (and later a uniform scale); the mesh's convex pieces are stored once and expanded by the world-aligned player box when a trace meets them. Decided for the project, 20 October 2026. Tilt: world format 0.8 (--chim-placement-format 0.8, experimental, off). | models 735.8 MB to about 272 MB in format 0.8 (tilt), estimated, not built yet |
| [Shared interior props with per-placement lighting](#shared-interior-props-with-per-placement-lighting) | World format and disk | Store interior props once and light each placement separately, which would remove the per-map model limit indoors. | not measured |
| [Fires burn on CHIM frames](#fires-burn-on-chim-frames) | Rendering and visibility | Every campfire, brazier, fire pit, torch and flame lamp placed in a CHIM town, region frame or batch room gets the engine's flame animation, the fire the census office hearth has had since the earlier versions: the frame map carries one flame entry per fire emitter of the frame's models, and the engine animates only the nearest ones on screen. Each fire also lights the placed models around it (on by default; dbg campfires on/off). | not measured |
| [Light sources light the placed models (experimental)](#light-sources-light-the-placed-models-experimental) | Rendering and visibility | Every exterior light source that adds light, the lights without a mesh among them, gives the placed models it reaches one light level, stored in their placement records (world format 0.12). Outdoors the level fills the model back up towards the day light at night and shows nothing by day, as the original clamps light at full. Off by default (--chim-placement-light sources). | not measured |
| [Lighting audit in the cell tracker](#lighting-audit-in-the-cell-tracker) | Builder and tools | Every exterior cell is checked for light like the original: its original lights by class, with and without a mesh, how each reaches the frame (baked, night lamps only, not at all) and the share of lit surfaces. Lit is required for both completion levels; cells that wait only for light are shown as awaiting lighting. | not measured |
| [Lit like the original](#lit-like-the-original) | Rendering and visibility | The hybrid lighting type (builder default, --chim-lighting-type): Morrowind lights as Quake light entities baked into CHIM terrain lightmaps with lightstyles for flicker and pulse, one light level per placed model, the nearest sources of every class as dynamic lights, and per-plant glow generated at build time. | not measured |
| [Ground stored once](#ground-stored-once) | World format and disk | Terrain references (world format 0.7, --chim-terrain-refs, on by default since v0.0.36): every chunk's terrain is stored once per content in chunk-local units and placed at an offset by every chunk with it; the engine moves its copy when it grafts the chunk. Neighbouring CHIM region frames share their terrain margins, and repeated sea floor is one record. | 9.0 MB to 1.9 MB for seven region cells |
| [Fewer faces per mesh (planar merge, meshoptimizer for large shells)](#fewer-faces-per-mesh-planar-merge-meshoptimizer-for-large-shells) | Builder and tools | Every CHIM mesh's coplanar triangles with one texture mapping become one convex Quake face (planar merge, lossless, never more faces); large hard-surface shells that a profile reduces use meshoptimizer's simplifier with locked borders instead of the profile's reducer (the arrival ship). A method table chooses per mesh by a measured rule; the earlier method stays selectable. | -2.1 % faces island-wide; the ship -9 %, shape error /7 |
| [Cells ahead read into spare Fast RAM](#cells-ahead-read-into-spare-fast-ram) | Streaming and memory | Outdoors a cell border is a map change. With extra Fast RAM the files of the cells ahead are read in 32 KiB slices, in frames where nothing else is read, into the CHIM banks; later reads of them are copied from RAM. The 2x2 block at the nearest corner first (the cell walked towards leading), then the 3x3 ring; the block moves only past a margin. The world index stays in RAM across maps. 16 MiB: unchanged. | crossings 452 ms to about 220 ms (median) at 128 MiB |
| [One model's replacement wherever it is placed](#one-models-replacement-wherever-it-is-placed) | Builder and tools | A model's replacement or reduction is used wherever that model is placed: every outdoor frame and, since v0.0.67, every CHIM room. Method 2, a hand-made low-polygon mesh of one model (the travel lantern first), is drawn wherever a model has one; method 1, today's conversion, stays selectable per model and for the whole build. | rooms: about 29 % fewer faces for the everywhere models; the lantern 203 to 58 faces |
| [The surface route: big or much repeated faces without the cut into pieces](#the-surface-route-big-or-much-repeated-faces-without-the-cut-into-pieces) | Builder and tools | Models whose large or much repeated faces the 256-texel cut turns into many pieces are converted by their own row: a coarser texel density along the axis that needs it, the texture averaged along an axis repeated more than 16 times, optionally a larger engine surface extent limit (tested values only). Off by default: only a build with --surface-route own changes the listed models. | Akulakhan's Chamber: 37 % fewer triangles on the routed models, 81 % fewer cache bytes |

### Planned

| Feature | Area | What it does | Measured gain |
| --- | --- | --- | --- |
| [Mold shells for distant landmarks](#mold-shells-for-distant-landmarks) | Rendering and visibility | Closed low-poly shells for landmarks such as Vivec's cantons, so they stand on the horizon without paying for their full detail. | not measured |
| [Trees with depth by distance (tree type 2)](#trees-with-depth-by-distance-tree-type-2) | Rendering and visibility | A tree's form chosen by its distance from the player, on top of the flora sprites already streamed with their chunks: the tree mesh close up, the maintainer's eight-plane star in the middle (four fixed-in-world sprites at 45 degrees through the trunk) or eight-direction sprites, the billboard far. Tree type 1, today's billboard, stays selectable. Asked by the maintainer, 2026-10-29. | not measured |
| [The open world on CHIM (milestone M4)](#the-open-world-on-chim-milestone-m4) | Roadmap | A fixed grid of frames of 3 x 3 cells covers the whole island; the engine keeps up to four frames resident and shifts the origin when you cross a frame edge, with no map load. | not measured |
| [The whole game on one legacy-safe hard file](#the-whole-game-on-one-legacy-safe-hard-file) | Roadmap | With every asset stored once, the world itself should come to about 1 GB, so the whole game fits one hard file that a classic Amiga can use, where today's pipeline would need about 24 GB. | about 1 GB against about 24 GB |

### Idea

| Feature | Area | What it does | Measured gain |
| --- | --- | --- | --- |
| [Terrain generated from a heightfield at load](#terrain-generated-from-a-heightfield-at-load) | World format and disk | Generate the ground from height samples when a chunk loads instead of storing its faces, once the 68040 cost of doing so is measured. | not measured |

## Features

### World format and disk

#### Every asset stored once

**Status:** Shipped in CHIM 0.1.0. **ID:** `stored-once`.

Every mesh, collision hull and texture of an exterior is stored once and placed by reference, instead of being copied into every region map that can see it.

**Measured gain:**

- Balmora exterior: 162.1 MB of legacy region maps to 21.3 MB of CHIM world (7.62 times smaller). Compared: the 64 legacy region maps of a v0.0.32 development image against the CHIM world (index, frame and chunk sections) plus its frame map, world format 0.5; interiors are the same in both and left out. *builder output, 9 October 2026.*
- Seyda Neen with the intro docks and the courtyard: 190.4 MB to 7.83 MB (24.3 times smaller). Compared: the 66 recorded legacy maps v0.0.32 ships against the CHIM world (51 files and 3 frame maps), world format 0.5. *builder output, 9 October 2026.*
- Legacy layout: each exterior object is stored about 9.8 times (about 1.4 million copies of 143,147 placements over the island, about 20 GB of maps); CHIM stores each placement once. Compared: the whole-world estimate behind WORLD-REGION-DUPLICATION-31; the island-wide CHIM figure is not measured yet, although every exterior cell of Vvardenfell has been on CHIM since v0.0.43. *estimate, 8 October 2026.*
- World format 0.9 (experimental, off): a reach copy becomes a 4-byte reference to its owner record in the same frame; estimated on the v0.0.46 world, placement records 60.9 MB to 28.8 MB against format 0.8 (619,074 reach copies), 52.2 MB in today's format 0.7. Compared: the v0.0.46 release run's 308,754 chunk records read in place (owned records and reach copies counted per chunk, each copy's owner record located); host tests (tests/test_chim_reach_index.py, tests/test_chim_engine_native.py): the same placements built as a 0.8 and a 0.9 world give the same records, the same engine catalogue and the same placed collision. *estimate, 21 October 2026.*

**Visibility:** Each placement is linked to the visibility leaves its box touches (Quake's efrags) and is drawn once, from its owner chunk, so the PVS still culls it. Sharing a model never turns it into a brush entity; placements over 16 leaves are counted by the validator.

**Caveats:**

- The island-wide CHIM size is not measured yet; the measured figures are for Balmora and Seyda Neen, although every exterior cell of Vvardenfell is built as a CHIM world since v0.0.43.
- Format 0.9 stores a placement once per frame, not once for the island: an object in the overlapping margins of neighbouring region frames is still stored in each (about 3.5 frames per object, CHIM-PLACEMENT-MARGIN-COPIES-46). When the owner chunk is not in the zone, reading a chunk's catalogue takes more reads than with copies (estimated 985,500 against 517,059 for every chunk once); not built yet.

**Read more:** [World streamer design](../WORLD_STREAMER.md); [CHIM world format](WORLD_FORMAT.md); [Draft v0.0.33 release notes, disk](../releases/notes/RELEASE-v0.0.33.md#disk-each-asset-once); [Measurements behind the release charts](../performance/CHIM-v0.0.33-MEASUREMENTS.json); [World format: reach index (0.9, experimental)](WORLD_FORMAT.md#reach-index-09-experimental).

**Bugs:** [WORLD-REGION-DUPLICATION-31](../bugs/WORLD-REGION-DUPLICATION-31.md), [CHIM-PLACEMENT-MARGIN-COPIES-46](../bugs/CHIM-PLACEMENT-MARGIN-COPIES-46.md).

#### Pure CHIM towns: no legacy maps shipped

**Status:** Shipped in CHIM 0.1.0. **ID:** `pure-chim-towns`.

Balmora and Seyda Neen (with the intro docks and the courtyard) are drawn only by CHIM; the legacy region maps of a CHIM town are neither built nor shipped. Seyda Neen is regenerated from your data, so the temporary heap bypass for three recorded maps ends.

**Measured gain:** Not measured. The gain is the disk figure of the entry above; the effect on build time of the legacy exterior chain is not measured yet.

**Visibility:** A town runs as one frame map: terrain is world geometry, so Quake's visibility and collision work on it as on any map.

**Caveats:**

- CHIM builds still run part of the legacy exterior chain (the open world, the Vivec Arena and Balmora's region maps) and record which stages and who reads them; moving the frame maps and town flora off that chain is still to do (CHIM-LEGACY-CHAIN-33).
- The countryside between the towns shipped as legacy region maps, marked "not yet CHIM", until v0.0.43; since then every exterior cell of Vvardenfell is a CHIM frame.

**Read more:** [CHIM engine: towns](ENGINE.md#towns); [Builder types](build_guide/BUILDER_TYPES.md); [Draft v0.0.33 release notes](../releases/notes/RELEASE-v0.0.33.md).

**Bugs:** [CHIM-LEGACY-CHAIN-33](../bugs/CHIM-LEGACY-CHAIN-33.md), [BUILD-SEYDA-REGEN-30](../bugs/BUILD-SEYDA-REGEN-30.md), [HEAP-SEYDA-OVERLAP-32](../bugs/HEAP-SEYDA-OVERLAP-32.md).

#### Texture effects (.chimfx)

**Status:** Shipped in CHIM 0.1.0. **ID:** `texture-effects`.

An optional effect file can add specks of chosen colours to chosen textures, identical in every build and off unless selected. It began as a bug: the first CHIM worlds showed bright specks because their textures skipped the palette guard.

**Measured gain:** Not measured. A feature, not a speed or size gain. The bug itself is repaired: the CHIM world now goes through the same palette guard as the legacy maps, and the validator refuses sky-bank texels.

**Visibility:** Not applicable: effects change texels, not geometry.

**Read more:** [CHIM texture effects](TEXTURE_EFFECTS.md).

**Bugs:** [CHIM-TEXTURE-SPECKS-33](../bugs/CHIM-TEXTURE-SPECKS-33.md).

**Commits:** `8caf66e`.

#### CHIM cells inside the legacy open world

**Status:** In progress. **ID:** `chim-regions`.

Finished CHIMport cells (the seabed, the coast, a region or a cell list) replace their legacy open-world maps one cell at a time, in place and under the same map names, so the island moves to CHIM area by area.

**Measured gain:** Not measured. Built and gated on a scratch world of three cells; not yet in a playtest image. Each cell frame carries a terrain margin, so storage grows for now (CHIM-REGION-MARGIN-STORAGE-36).

**Visibility:** Each cell is a CHIM frame (placements linked to the leaves they touch, a visibility row per chunk); across a hand-over only one map is loaded, as between legacy maps.

**Caveats:**

- Harvest catalogues of replaced cells are not carried over yet.
- A divided cell (2 x 2 or 4 x 4 legacy maps) is one frame: the first map's directory row owns the cell, the others are aliases (CHIM-REGION-DIVIDED-CELLS-36).
- Open sea without LAND waits for the engine to read the shared ocean chunk.

**Read more:** [CHIM regions](CHIM_REGIONS.md).

**Bugs:** [CHIM-REGION-MARGIN-STORAGE-36](../bugs/CHIM-REGION-MARGIN-STORAGE-36.md), [CHIM-REGION-DIVIDED-CELLS-36](../bugs/CHIM-REGION-DIVIDED-CELLS-36.md).

#### Run-time scale and tilt of shared models

**Status:** In progress. **ID:** `runtime-scale-tilt`.

One stored model per mesh instead of one per scale and tilt: the placement carries the full rotation (and later a uniform scale); the mesh's convex pieces are stored once and expanded by the world-aligned player box when a trace meets them. Decided for the project, 20 October 2026. Tilt: world format 0.8 (--chim-placement-format 0.8, experimental, off).

**Measured gain:**

- Shared exterior models: 735.8 MB in 32,714 stored models from 1,400 meshes; one model per mesh and scale would be 216.8 MB, one per mesh 63.2 MB (tilted copies alone 571.8 MB). Compared: the v0.0.46 release image's CHIM model records, by model name (mesh, scale, tilt), the largest copy of each mesh kept. *exact counts, 20 October 2026.*
- Placed collision of one stored shape (rotation and scale at run time) ends every trace where the hull baked by the builder at that rotation and scale ends: 14,400 of 14,400 traces within 0.02 units, the same surface on all 3,932 hits; plane tests per trace 17.4 against 22.7 node visits. Compared: host unit test on synthetic shapes (slab, ramp, rock, two-piece post) at 12 rotations and scales: the experiment against the engine's own trace on the builder's exact box-expanded piece chain. *host simulation, 20 October 2026.*
- World format 0.8 on synthetic placements through the real builder units: every placement draws the same vertices as in 0.7 (within 0.02 units); the placed collision equals the exact expansion of the turned pieces on 2,700 of 2,700 traces (largest difference 0.004 units); a default build writes the same bytes as before. Compared: host unit test (tests/test_chim_placed_format.py): the same nine box placements (yawed, tilted, scaled) built as a 0.7 and a 0.8 world, traced by world.c on the 0.7 hulls and by the engine's placed collision on the 0.8 piece tables. *host simulation, 21 October 2026.*
- Estimated for the v0.0.46 world in format 0.8: 32,714 stored models to 8,105 (one per mesh and scale), model records 735.8 MB to about 229.3 MB plus about 42.9 MB of piece tables, placement records 52.2 MB to 60.9 MB: about 455 MB less. Compared: the v0.0.46 release run's model directory and point hulls read in place (one model per mesh and scale kept, its untilted copy where it has one); piece tables from the hulls' planes with the corner and edge counts measured on the heaviest meshes. *estimate, 21 October 2026.*

Model bytes are exact counts of today's records; the 0.8 figures are estimates until a build writes such a world. Collision is checked on synthetic shapes on the host, not in game; no 68040/68060 timing.

**Visibility:** Unchanged: placements keep their drawn box in the record, linked to the leaves it touches; counters to be compared with dbg rcount when the format step lands.

**Caveats:**

- Scale is not drawn by the renderer yet (it already turns models fully): until it is, scale stays baked and the saving is the tilt part.
- Variants that are not one rigid transform of their mesh keep their own models; models clipped to the terrain keep their tilt baked.
- Every trace that meets a placement expands the pieces its swept box meets (about 1,200 to 9,000 float operations per piece on the test shapes); nothing is kept between traces yet (a prepared-piece cache is the next step).
- The Python collision mirror (the stair walk's code, unchanged so stored walks keep their keys) reads only the yaw of a 0.8 record.

**Read more:** [CHIM ideas: also held back](IDEAS.md#also-held-back); [World format: placed models (0.8, experimental)](WORLD_FORMAT.md#placed-models-08-experimental).

**Bugs:** [CHIM-TILT-VARIANTS-SPLIT-33](../bugs/CHIM-TILT-VARIANTS-SPLIT-33.md), [CHIM-YAW-PLAYER-BOX-TURNS-46](../bugs/CHIM-YAW-PLAYER-BOX-TURNS-46.md).

#### Terrain generated from a heightfield at load

**Status:** Idea. **ID:** `heightfield-terrain`.

Generate the ground from height samples when a chunk loads instead of storing its faces, once the 68040 cost of doing so is measured.

**Measured gain:** Not measured.

**Visibility:** Terrain must stay world geometry, so that it occludes and is culled like stored terrain.

**Read more:** [CHIM ideas: also held back](IDEAS.md#also-held-back).

#### Shared interior props with per-placement lighting

**Status:** In progress. **ID:** `shared-interior-props`.

Store interior props once and light each placement separately, which would remove the per-map model limit indoors.

**Measured gain:** Not measured. Size measured on 22 October 2026: 55 test rooms on a store of 20.7 MB plus 0.59 MB of room maps, against 79.3 MB of today's room maps (about 3.7 times smaller). Speed and memory in game are not measured yet.

**Visibility:** Interiors keep Quake's vis today; shared props would have to keep it, checked with the renderer counters.

**Caveats:**

- CHIM rooms shipped in v0.0.48: 1,132 of the 1,134 base-game interiors are CHIM rooms. The prison ship and the census office (where the opening sequence runs) stay classic room maps on purpose until rooms have object state.
- First version: one light level per placement; rooms with water or lava stay room maps for now.

**Read more:** [Interiors on CHIM: the store, the measurements and the bar](INTERIOR_STORE.md); [World streamer](../WORLD_STREAMER.md); [CHIM ideas: also held back](IDEAS.md#also-held-back).

#### Ground stored once

**Status:** In progress. **ID:** `terrain-stored-once`.

Terrain references (world format 0.7, --chim-terrain-refs, on by default since v0.0.36): every chunk's terrain is stored once per content in chunk-local units and placed at an offset by every chunk with it; the engine moves its copy when it grafts the chunk. Neighbouring CHIM region frames share their terrain margins, and repeated sea floor is one record.

**Measured gain:**

- Seven CHIM region cells (coast and sea floor): 9.0 MB of frames to 1.9 MB with references and the compiled terrain hull, 0.91 times the 2.1 MB of open-world maps they replace. Compared: scratch CHIM worlds of the same cells (chim_build --chim-regions-cells, one frame per cell, 896-unit margin) with copies and the routed hull, against the same cells with --terrain-hull compiled --terrain-refs on; the open-world maps of the same build. *builder output, 10 October 2026.*
- World format 0.10 (selectable; with generated terrain the default stores every record it does not generate this way): compact terrain records, a lossless repack the engine expands to the same bytes; measured on the v0.0.46 world, terrain records 489.4 MB to 450.8 MB, every record expanding back byte for byte. Compared: all 97,369 terrain records of the v0.0.46 release run packed by tools/chim/terc.py and expanded again (9,359 of them through the engine's expander); host tests on the builder's own world written plain and compact (same records, same validator chunks, same seam walk in the engine). *host simulation, 21 October 2026.*
- World format 0.11 (the default since v0.0.47, decided for the project, 2026-10-21): terrain generated by the engine from its heights, regular-path records from their corner heights and the converter's own triangles from their 32-unit samples (planes and the standing hull stored); measured on the v0.0.46 world, 95,818 of 97,369 terrain records generated byte for byte, terrain records 489.4 MB to 247.6 MB with the rest compact. Compared: all 97,369 terrain records of the v0.0.46 release run tried with tools/chim/thgt.py (each generated record equal to the stored one by construction), every tenth generated one of each record version (8,333 and 1,270) through the engine's generator natively; host tests on the builder's own world written plain and generated (same records, same validator chunks, same seam walk in the engine). *host simulation, 21 October 2026.*

Six coastal land cells: 10.0 MB to 2.6 MB (0.93 times their open-world maps). Memory unchanged (each chunk keeps its own decoded copy); every CHIM gate passed on both worlds.

**Visibility:** No change: the grafted world holds the same nodes, leaves and faces at the same place; chunk and placement visibility rows are unchanged.

**Caveats:**

- Generated terrain records (format 0.11) are the builder's default since v0.0.47; --chim-terrain-pack bsp29 keeps the BSP29 brush images of before.
- A record homed in another frame's sector file costs one more file seek when it loads.
- v0.0.47-dev2 is the first image with generated (0.11) and compact (0.10) terrain records; 3,860 large records stay BSP29 images.
- Generated terrain (format 0.11) covers the tile rule and the converter's own triangles: lava records, records too large for the engine's loading buffer and 100 with differing texture mappings are stored; the standing hull is stored too (qbsp's compiled union); no 68040/68060 timing of the generation yet.

**Read more:** [Terrain references](WORLD_FORMAT.md); [CHIM regions](CHIM_REGIONS.md); [World format: compact terrain records (0.10, experimental)](WORLD_FORMAT.md#compact-terrain-records-010-experimental); [World format: generated terrain records (0.11, experimental)](WORLD_FORMAT.md#generated-terrain-records-011-experimental).

**Bugs:** [CHIM-REGION-MARGIN-STORAGE-36](../bugs/CHIM-REGION-MARGIN-STORAGE-36.md).

### Streaming and memory

#### Streaming with no region stop

**Status:** Shipped in CHIM 0.1.0. **ID:** `chunk-streaming`.

The land is cut into chunks of 256 units. A ring of chunks around the player is resident and chunks join and leave a little at a time, within a per-frame budget, so crossing a region border no longer loads a whole map.

**Measured gain:**

- Bytes read on the Balmora door walk: 73.5 MB to 40.7 MB. Compared: the same walk through all 70 load doors (16,007 units): 18 legacy region map loads against 83 chunk crossings, from the builder's walk report, world format 0.2. *builder output, 8 October 2026.*
- Median read time per area change: 94 ms to 21 ms; longest read stall 112 ms to 71 ms. Compared: file reads of that walk replayed in FS-UAE (cycle-approximate 68040), loaded machine, one session with a drift-control rerun. *emulator, relative, loaded machine, 8 October 2026.*

**Visibility:** Chunks are linked into the frame world's leaves; the visibility rows of the chunk the camera is in decide which leaves are visited. Streaming never changes how the PVS culls what is already resident.

**Caveats:**

- The total read time over the walk is the same, 1.64 s legacy against 1.65 s CHIM: CHIM spreads it thinner, it does not remove it.
- To be repeated with the release world (format 0.5) on a quiet machine.

**Read more:** [CHIM engine: loading](ENGINE.md#loading); [Draft v0.0.33 release notes, loading](../releases/notes/RELEASE-v0.0.33.md#loading-smaller-steps-no-region-stop); [Measurements behind the release charts](../performance/CHIM-v0.0.33-MEASUREMENTS.json).

**Bugs:** [CHIM-READ-RUNS-33](../bugs/CHIM-READ-RUNS-33.md), [CHIM-READ-BUDGET-33](../bugs/CHIM-READ-BUDGET-33.md), [BENCH-JIT-PROFILE-32](../bugs/BENCH-JIT-PROFILE-32.md).

#### Crossings without a level change (type 1)

**Status:** In progress. **ID:** `type1-crossings`.

The region frames around the player run as one window in one frame world, so walking from one cell into the next streams instead of restarting the level. The builder's default since v0.0.47 (decided for the project, 2026-10-21): chim crossing 1 in the game's start-up settings; chim crossing 0 gives type 0 back. Towns, doors and saves keep the level change.

**Measured gain:**

- Not like for like: the type 1 prototype creates no entities in joined frames, so its worst frame after a light-area crossing (42 ms at 128 MB, 66 ms at 16 MB, against type 0's 83 and 373 ms) does not show how much faster a complete crossing would be. Compared: the crossing route's legs ai-c1, ai-l1 and ai-e1 (18 crossings per session) on the v0.0.45 release image with the same engine, chim crossing 0 against 1, FS-UAE JIT 68040, a type 0 session repeated as drift control; type 1 skips the entity work type 0 does, so the two do not do equal work. *emulator, relative, quiet machine, 20 October 2026.*

**Visibility:** Each chunk keeps its own frame's visibility row; a chunk of another frame outside that row's area is treated as visible, so distance and the view frustum decide there.

**Caveats:**

- With 16 MB the work moved before the border: the approach's worst frame rose from 66 to 80 ms median.
- The zone's locked peak is 7 % higher at 16 MB; the memory gate does not model the window yet.
- The default since v0.0.47 (decided for the project, 2026-10-21; v0.0.47-dev2 was the first image built with it, with the actor table). Limits recorded before that image: towns never join a window; people and creatures of a joined frame are not created (the actor table, on by default since v0.0.47, gives a joining frame its actors); doors and plants work only in the starting frame; followers and escorts do not cross with it.
- Next, in order: one world-state change list keyed by reference ID, entity windowing, followers and escorts crossing frame borders, NPC traversal, then comparisons that are like for like.

**Read more:** [Cell crossings: the type 1 prototype](CELL_CROSSINGS.md#the-type-1-prototype-measured-20-october-2026).

**Bugs:** [CHIM-CROSSING-SLUGGISH-43](../bugs/CHIM-CROSSING-SLUGGISH-43.md).

#### Incremental frame world

**Status:** Shipped in CHIM 0.1.0. **ID:** `incremental-frame-world`.

When a chunk joins or leaves the ring, only the leaves it touches are relinked, instead of rebuilding the whole frame world on every crossing. The full rebuild is kept as a selectable method (chim_graft_mode 0).

**Measured gain:**

- At most 16 KB copied per update instead of 405 KB; 85 chunk copies instead of 4,504. Compared: the same walk (1,536 units east and back) on Balmora's frame map, full rebuild against the incremental method with its defaults. *emulator, relative, loaded machine, 9 October 2026.*
- Median update time 0.42 ms against 0.9 ms (1.7 ms in the drift-control rerun). Compared: the same session, FS-UAE with the JIT. *emulator, relative, loaded machine, 9 October 2026.*

**Visibility:** On the five benchmark cameras both methods give identical renderer counters (entities sent, BSP nodes per clipped face), so visibility culling is unchanged.

**Caveats:**

- Relative emulator numbers; the cycle-exact run is pending.

**Read more:** [CHIM engine: the frame world](ENGINE.md#the-frame-world); [Renderer counters](../performance/RENDERER-COUNTERS.md).

**Bugs:** [CHIM-REBUILD-COST-33](../bugs/CHIM-REBUILD-COST-33.md), [CHIM-TERRAIN-GRAFT-33](../bugs/CHIM-TERRAIN-GRAFT-33.md).

**Commits:** `839b36e`.

#### Chunk pinning: no holes in the town

**Status:** Shipped in CHIM 0.1.0. **ID:** `chunk-pinning`.

Chunks are pinned only while they load, farther chunks give way first, small blocks come from the high end of the memory zone and the ground never waits for a building. A chunk shows as soon as its ground is in.

**Measured gain:**

- Steps with a chunk missing its ground inside the collision margin on the maintainer's Balmora route: 860 to 0. Compared: the engine's own zone allocator run over the route twice (1,192 steps), first methods against all methods with defaults; Seyda Neen sweep of the frame with rows 128 units apart: 107 to 0. *host simulation, 9 October 2026.*
- In the emulator on the same route: nearest chunk without ground 69 units to 438 units away, failed chunk loads 180 to 95, bytes read 24.8 MB to 16.7 MB. Compared: CHIM preview engine against the repaired engine with its defaults, JIT preset, seven poses with a short walk at each, twice. *exact counts, 9 October 2026.*

**Visibility:** Pinning decides which chunks are resident, not how they are culled; placements stay linked to the leaves they touch.

**Caveats:**

- Some loads still fail for lack of room (far buildings); a larger zone budget would halve the remaining gaps and waits for the memory measurements (CHIM-ZONE-BUDGET-33).
- The repaired engine awaits the maintainer's playtest.

**Read more:** [Draft v0.0.33 release notes, Balmora's holes](../releases/notes/RELEASE-v0.0.33.md#lets-fix-those-bugs); [CHIM engine: memory](ENGINE.md#memory).

**Bugs:** [CHIM-CHUNK-LOAD-FAIL-33](../bugs/CHIM-CHUNK-LOAD-FAIL-33.md), [CHIM-ZONE-BUDGET-33](../bugs/CHIM-ZONE-BUDGET-33.md), [CHIM-ZONE-RING-THRASH-33](../bugs/CHIM-ZONE-RING-THRASH-33.md).

#### Strict heap gate and a fixed chunk zone

**Status:** Shipped in CHIM 0.1.0. **ID:** `heap-gate-and-zone`.

CHIM reserves one chunk zone of fixed size in the Hunk when a town loads. The builder checks every CHIM area against the engine's own numbers (active ring, load ring, largest block) before the game ever runs.

**Measured gain:**

- Seyda Neen passes the strict heap gate with 558 KB to spare inside the zone, where the legacy map sn019 was 238 KB over its budget and shipped through a temporary bypass. Compared: builder heap gate, legacy v0.0.32 recorded maps against the CHIM world. *builder output, 9 October 2026.*

**Visibility:** Not applicable: memory accounting only.

**Caveats:**

- The zone is taken from the Hunk, so less Hunk is left at the load peak: Balmora 2.32 MB (legacy 3.53 MB), Seyda Neen 1.10 MB (legacy 4.42 MB), which is under the 2 MiB rule (CHIM-SEYDA-HUNK-GAP-33, open).
- The zone is the engine's chim_zone_kib (6,864 KiB) less the frame-world pool (2 x 384 KiB): 6,242,304 bytes of chunk room, read by the builder from the engine source; a zone the world states itself is still proposed (CHIM-ZONE-BUDGET-33).

**Read more:** [CHIM engine: memory](ENGINE.md#memory); [Draft v0.0.33 release notes, memory](../releases/notes/RELEASE-v0.0.33.md#memory); [CHIM ideas: memory](IDEAS.md#memory).

**Bugs:** [CHIM-SEYDA-HUNK-GAP-33](../bugs/CHIM-SEYDA-HUNK-GAP-33.md), [CHIM-ZONE-BUDGET-33](../bugs/CHIM-ZONE-BUDGET-33.md), [CHIM-HEAP-CHECK-33](../bugs/CHIM-HEAP-CHECK-33.md), [HEAP-SEYDA-OVERLAP-32](../bugs/HEAP-SEYDA-OVERLAP-32.md).

#### Statics and flora sprites streamed with their chunks

**Status:** Shipped in CHIM 0.1.0. **ID:** `sprite-statics-streamed`.

The frame map tags its static models and flora sprites with their chunk; the engine loads and links them when the chunk joins the ring and frees them when it leaves, instead of holding all of them in the map's fixed cost in the Hunk.

**Measured gain:**

- Seyda Neen: largest free Hunk gap after the first load 1,099,200 B to more than 2,097,200 B. Compared: the same Seyda Neen position with the frame map's statics resident against streamed with their chunks (FS-UAE A/B). *emulator, relative, loaded machine, 9 October 2026.*

**Visibility:** Not a drawing change: the sprites stay ordinary static entities, only their loading moves with the chunks.

**Caveats:**

- The frame map and the engine must match: a frame map with tagged statics needs this engine (both ship together).

**Read more:** [CHIM ideas: memory](IDEAS.md#memory).

**Bugs:** [CHIM-SEYDA-HUNK-GAP-33](../bugs/CHIM-SEYDA-HUNK-GAP-33.md).

#### Extra Fast RAM as CHIM cache, automatic

**Status:** In this release (CHIM 0.2.2). **ID:** `auto-fast-ram`.

At start-up the free Fast RAM beyond a margin (2 MiB plus an eighth of all Fast RAM) becomes CHIM zone banks that survive map changes, one per memory region, each under 2 GiB, no other upper limit; the look-ahead grows with it. 16 MiB takes nothing. A startup notice (M skips), Options > Video > Extra RAM and -chimcache override it.

**Measured gain:**

- 128 MiB against 16 MiB Fast RAM, two sessions each: failed zone loads 625-655 (Seyda Neen) and 288-312 (Ebonheart plaza) to 0, evictions on a 58 s flight 487-550 to 0; frame time unchanged within drift. Compared: the same engine and v0.0.42-dev1 image in FS-UAE (68040 JIT), same poses and flight, 16 MiB and 128 MiB Zorro III. *emulator, relative, quiet machine, 17 October 2026.*

Counts are exact; times are emulator-relative. First-time ground still reads in the frame (non-blocking reads are separate work).

**Visibility:** No change: the same chunks and placements, kept in memory longer.

**Caveats:**

- Not measured on real hardware yet.
- From v0.0.43 the game heap grows too, to 24 MiB at most, before the CHIM banks are taken (ENGINE-HEAP-FIXED-SIZE-43).

**Read more:** [Memory guide](build_guide/MEMORY.md#more-fast-ram-the-automatic-chim-cache); [Real hardware](../REAL_HARDWARE.md#extra-ram-is-used-automatically).

#### Cells ahead read into spare Fast RAM

**Status:** In progress. **ID:** `prefetch-spare-ram`.

Outdoors a cell border is a map change. With extra Fast RAM the files of the cells ahead are read in 32 KiB slices, in frames where nothing else is read, into the CHIM banks; later reads of them are copied from RAM. The 2x2 block at the nearest corner first (the cell walked towards leading), then the 3x3 ring; the block moves only past a margin. The world index stays in RAM across maps. 16 MiB: unchanged.

**Measured gain:**

- Open-world cell crossings: median 452 ms to 209-223 ms, worst 724 ms to 477-498 ms; seconds with a frame of 300 ms or more 11 to 2-3 of 178; a four-cell corner 426 ms to 146-239 ms; one heavy crossing (cells 10,0 to 11,0) 598 ms to 245 ms. Compared: the v0.0.43-dev2 image in FS-UAE (68040 JIT, 128 MiB): as built against this engine with the prefetch on, the same scripted route (Seyda Neen heading 30 degrees for 180 s, 12-13 crossings), corner square and crossings; "Scene ready" per map load. *emulator, relative, loaded machine, 18 October 2026.*

Emulator-relative times, two FS-UAE sessions in parallel on a loaded machine; the counts (reads served from RAM, read-ahead bytes) are exact. The legacy maps still in the route (dev2) are not helped.

**Visibility:** No change: the same bytes are read, from RAM instead of the disk; the same chunks and placements.

**Caveats:**

- Not measured on real hardware yet: a 32 KiB slice is a synchronous read in a frame where nothing else is read (about 1 ms on average in FS-UAE JIT, 25 ms at worst; on the cycle-exact slow preset 8 ms on average, 43 ms at worst, frames of about 820 ms unchanged).
- The ring prime still decodes the arriving cell's chunks in one frame (60-480 ms in JIT); the bytes come from RAM.

**Read more:** [Real hardware: extra RAM](../REAL_HARDWARE.md#extra-ram-is-used-automatically).

**Bugs:** [CHIM-CROSSING-SYNC-LOAD-43](../bugs/CHIM-CROSSING-SYNC-LOAD-43.md), [CHIM-READ-RUNS-33](../bugs/CHIM-READ-RUNS-33.md), [ENGINE-HEAP-FIXED-SIZE-43](../bugs/ENGINE-HEAP-FIXED-SIZE-43.md).

### Rendering and visibility

#### Quake's visibility culling kept effective

**Status:** Shipped in CHIM 0.1.0. **ID:** `vis-kept`.

Placements are linked to the leaves they touch, terrain is world geometry with shallow per-chunk trees, and each chunk carries a row of the placements a view from it may see. Nothing is a func_wall that vis ignores.

**Measured gain:**

- Brush models sent to the renderer: 512-654 to 46-114; BSP nodes walked per clipped face: 27-52 to 8.6-9.9. Compared: the five fixed Balmora benchmark cameras, legacy region maps against CHIM (dbg rcount; the legacy figure is its brush-model passes). *exact counts, 8 October 2026.*
- Faces clipped 5-25 % fewer; spans drawn 1-6 % more. Compared: the same cameras; surface cache builds are 0 on both. *exact counts, 8 October 2026.*

**Visibility:** This is the vis story itself: every CHIM change is checked with the renderer counters (entities sent, faces clipped, BSP nodes per face) on fixed cameras, and they may not get worse.

**Caveats:**

- CHIM draws slightly more spans than the legacy maps at every camera.
- Per-placement lists block 11.5 % of the visibility tests in Balmora (CHIM-PVS-HOLLOW-33): hollow house shells let rows see through buildings.
- A few models dominate every view; distance detail is the maintainer (CHIM-VIEW-FACES-33).

**Read more:** [CHIM engine: vis and culling](ENGINE.md#vis-and-culling); [World streamer: visibility requirement](../WORLD_STREAMER.md#visibility-and-culling-requirement); [Town visibility](../performance/TOWN-VISIBILITY.md); [Renderer counters](../performance/RENDERER-COUNTERS.md).

**Bugs:** [CHIM-PVS-HOLLOW-33](../bugs/CHIM-PVS-HOLLOW-33.md), [CHIM-VIEW-FACES-33](../bugs/CHIM-VIEW-FACES-33.md), [TOWN-VIS-OCCLUSION-31](../bugs/TOWN-VIS-OCCLUSION-31.md).

#### Terrain as world geometry

**Status:** Shipped in CHIM 0.1.0. **ID:** `terrain-world-geometry`.

Each chunk's ground is a small BSP subtree grafted under the frame's world, so Quake's visibility, collision and water work on it as on any map, and the terrain occludes what lies behind it.

**Measured gain:** Not measured on its own; its effect is part of the renderer counters under "Quake's visibility culling kept effective".

**Visibility:** The grafted terrain is part of the world tree, so it occludes and is culled by the PVS; a brush-entity terrain would not.

**Read more:** [CHIM overview](README.md#what-chim-is); [CHIM engine: the frame world](ENGINE.md#the-frame-world).

**Bugs:** [CHIM-TERRAIN-GRAFT-33](../bugs/CHIM-TERRAIN-GRAFT-33.md).

#### Faster frames in town

**Status:** Shipped in CHIM 0.1.0. **ID:** `frame-time`.

The shallow per-chunk trees and the far smaller number of models sent to the renderer cut the time a frame takes at the Balmora cameras.

**Measured gain:**

- Slow preset (cycle-exact 68040 at about 50 MHz): median frame 2.0-4.1 s to 1.1-1.6 s, 1.6-2.6 times faster. Compared: the five Balmora cameras, legacy v0.0.32 disks against CHIM with the preview engine (0d8bf4f, world format 0.4); a legacy rerun in the same session agrees within 0.3-5 %. *emulator, relative, loaded machine, 9 October 2026.*
- Standard (JIT) preset: median frame 40-87 ms to 15-20 ms, 2.6-4.4 times faster. Compared: the same cameras, one session, world format 0.4. *emulator, relative, loaded machine, 8 October 2026.*

**Visibility:** The gain comes from the counters of the previous entry: fewer brush models sent and shallower trees, with the same potentially visible set.

**Caveats:**

- Emulator numbers are relative until a frame has been measured on a real accelerated Amiga.
- CHIM spends 17-28 % more time outside the 3D view (streaming and the frame world), measured at two of the cameras.
- The JIT figures have no drift-control rerun and vary about 2 times between loaded-machine sessions; a quiet-machine session is still to be measured.

**Read more:** [Draft v0.0.33 release notes, frame time](../releases/notes/RELEASE-v0.0.33.md#frame-time-and-renderer-counters); [Measurements behind the release charts](../performance/CHIM-v0.0.33-MEASUREMENTS.json); [CHIM ideas: the slow-accelerator reality](IDEAS.md#the-slow-accelerator-reality).

**Bugs:** [BENCH-JIT-PROFILE-32](../bugs/BENCH-JIT-PROFILE-32.md), [CHIM-VIEW-FACES-33](../bugs/CHIM-VIEW-FACES-33.md).

#### Far terrain: the distant view

**Status:** Shipped in CHIM 0.1.0. **ID:** `far-terrain`.

A resident low-detail layer of the land for the frame and beyond its edge (maps/<frame map>.far, written once per frame by the builder), drawn past the fog plane in the fog colour like the v0.0.32 horizon, so valleys and far land are not empty fog.

**Measured gain:**

- Far layer in the low Hunk: 13.2 KB for Balmora; drawing it costs 30.6-43.7 ms per frame on the slow preset at the bridge and east-bank poses. Compared: the far layer on and off at the maintainer's bridge pose and the east-bank pose (docs/chim/FAR_TERRAIN.md, Cost). *emulator, relative, loaded machine, 9 October 2026.*

**Visibility:** The far layer is drawn beyond the ring the way the approved horizon draws land at the fog plane, from the same height samples as the chunk terrain; it is checked with the renderer counters against the v0.0.32 horizon before it counts.

**Caveats:**

- Distant buildings are not drawn yet: the far layer carries the land only (chim_far_objects 0). The v0.0.32 house silhouettes on the horizon are a known issue of v0.0.33 (CHIM-FAR-OBJECTS-33).
- Emulator numbers are relative until a frame has been measured on a real accelerated Amiga.

**Read more:** [Far terrain: design and measurements](FAR_TERRAIN.md); [CHIM ideas: the distant view](IDEAS.md#the-distant-view-far-terrain-and-mold-shells); [Distant terrain](../DISTANT_TERRAIN.md).

**Bugs:** [CHIM-FAR-TERRAIN-33](../bugs/CHIM-FAR-TERRAIN-33.md), [CHIM-FAR-OBJECTS-33](../bugs/CHIM-FAR-OBJECTS-33.md).

#### Mold shells for distant landmarks

**Status:** Planned. **ID:** `mold-shells`.

Closed low-poly shells for landmarks such as Vivec's cantons, so they stand on the horizon without paying for their full detail.

**Measured gain:** Not measured. The shell tool exists and was measured on a Balmora map; the engine switch is designed but not built, so there is no in-game gain yet.

**Visibility:** Shells are closed low-poly bodies drawn in place of the full distant model; the renderer counters decide whether they are kept.

**Read more:** [Distant shells](../DISTANT_SHELLS.md); [CHIM ideas: the distant view](IDEAS.md#the-distant-view-far-terrain-and-mold-shells).

#### Trees with depth by distance (tree type 2)

**Status:** Planned. **ID:** `tree-forms-by-distance`.

A tree's form chosen by its distance from the player, on top of the flora sprites already streamed with their chunks: the tree mesh close up, the maintainer's eight-plane star in the middle (four fixed-in-world sprites at 45 degrees through the trunk) or eight-direction sprites, the billboard far. Tree type 1, today's billboard, stays selectable. Asked by the maintainer, 2026-10-29.

**Measured gain:** Not measured. Decided, not designed or built: no in-game figure yet. The radii come from the measured cost of the Balmora mesh trees at 32 MB Fast.

**Visibility:** The forms are ordinary static entities and sprites linked to the same leaves; a form change near the player swaps which one is linked, with a margin so trees do not flicker at the boundary.

**Caveats:**

- The star needs no new format: Quake's SPR_ORIENTED sprites keep their angle in the world and the engine already draws them (r_sprite.c). Eight-direction sprites (five baked views, three mirrored) need an engine change: Quake's sprite format has no frame choice by view angle.
- A camera-facing sprite, directional or not, still stands between the eye and a plant at its foot: the harvest pick trace must skip sprite panels whichever form is drawn.

**Read more:** [Tree study: cheap trees with some depth](../WORLD_TREE_SPRITES.md#study-cheap-trees-with-some-depth-29-october-2026).

**Bugs:** [HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47](../bugs/HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47.md).

#### Fires burn on CHIM frames

**Status:** In progress. **ID:** `frame-flames`.

Every campfire, brazier, fire pit, torch and flame lamp placed in a CHIM town, region frame or batch room gets the engine's flame animation, the fire the census office hearth has had since the earlier versions: the frame map carries one flame entry per fire emitter of the frame's models, and the engine animates only the nearest ones on screen. Each fire also lights the placed models around it (on by default; dbg campfires on/off).

**Measured gain:** Not measured in game yet. Counted on the v0.0.47 world: 719 fires in 299 of 1,351 frames (none before), at most 49 in one frame against the engine's 128; 106,859 bytes of entity text over the island with the fires' light, at most 7,350 in one map; the fires' light reaches 6,320 placements, 144 in the busiest fire frame (23 October 2026).

**Visibility:** No new entity is drawn: the flames are particles; the engine draws at most 12 on screen within 640 units each frame, as in the rooms.

**Caveats:**

- A flame of a neighbouring frame shows only once that frame's map is loaded.
- Emitters of blight and mist clouds, steam and lava vents, lava sparks and the ash mire get no flame.

**Read more:** [CHIM lighting: fires](LIGHTING.md#fires-on-chim-frames).

**Bugs:** [CHIM-EXTERIOR-FLAMES-MISSING-48](../bugs/CHIM-EXTERIOR-FLAMES-MISSING-48.md).

#### Light sources light the placed models (experimental)

**Status:** In progress. **ID:** `placement-light`.

Every exterior light source that adds light, the lights without a mesh among them, gives the placed models it reaches one light level, stored in their placement records (world format 0.12). Outdoors the level fills the model back up towards the day light at night and shows nothing by day, as the original clamps light at full. Off by default (--chim-placement-light sources).

**Measured gain:** Not measured in game yet. On the v0.0.47 world it would light 155,246 of 469,266 placements in 1,000 frames; frame cost to measure first (two placements of one model at different levels rebuild its cached surface in turn).

**Visibility:** No new entity or brush: the level is a byte of the existing placement record.

**Caveats:**

- Experimental: off by default until its frame cost is measured on the slow preset.
- Terrain gets no stored light yet (terrain lightmaps, planned); darkeners give none.

**Read more:** [CHIM lighting](LIGHTING.md#placement-light-levels-experimental).

**Bugs:** [CHIM-MESHLESS-LIGHTS-33](../bugs/CHIM-MESHLESS-LIGHTS-33.md).

#### Lit like the original

**Status:** In progress. **ID:** `lit-like-the-original`.

The hybrid lighting type (builder default, --chim-lighting-type): Morrowind lights as Quake light entities baked into CHIM terrain lightmaps with lightstyles for flicker and pulse, one light level per placed model, the nearest sources of every class as dynamic lights, and per-plant glow generated at build time.

**Measured gain:** Not measured. In source: light sources in styles 32-36 with generated flicker and pulse strings, and the night lamp table widened from 694 to 2,962 exterior sources. Measured in memory and bake time (docs/chim/LIGHTING.md): terrain lightmaps add 17 KB to the Balmora ring and 27 KB to Seyda Neen. The look is not measured yet.

**Visibility:** Adds no entity or brush: light entities exist only at bake time and the per-placement level rides in the placement record; renderer counters are compared before and after.

**Caveats:**

- Balmora has 2,528 bytes of active-ring headroom: any stored light needs room made there first.

**Read more:** [CHIM lighting](LIGHTING.md); [CHIM lights roadmap](LIGHTING_ROADMAP.md).

**Bugs:** [CHIM-BALMORA-LIGHT-ROOM-33](../bugs/CHIM-BALMORA-LIGHT-ROOM-33.md), [CHIM-LIGHT-CONTENTS-33](../bugs/CHIM-LIGHT-CONTENTS-33.md), [LIGHT-ENTITIES-UNWIRED-33](../bugs/LIGHT-ENTITIES-UNWIRED-33.md), [LIGHT-STYLES-UNDEFINED-33](../bugs/LIGHT-STYLES-UNDEFINED-33.md).

### Characters

#### Modular NPCs

**Status:** In progress. **ID:** `modular-npcs`.

Humanoid NPCs are assembled from shared body parts converted once, with one small recipe per actor, instead of one complete baked model per actor. Equipment changes and looting can then change how an actor looks. The baked whole-actor method stays selectable.

**Measured gain:**

- The 2,675 humanoid NPC records resolve to about 3,500 appearances made of only 1,726 distinct body parts (942 mesh files), each used about 39 times; baking whole models processes 12.3 million source triangles, the distinct parts hold about 0.4 million. Compared: a census of the game's own data. *census of the game data, 9 October 2026.*

A census, not a CHIM run. The expected drop of the NPC gallery stage from about half an hour to a few minutes is an expectation, not a measurement.

**Visibility:** The engine composes one ordinary Quake alias model per appearance when it loads, so the renderer and its culling are unchanged.

**Caveats:**

- The host prototype and its tests exist; the engine side (load-time composition) is not built yet.
- Measured and dropped: attaching parts as follower entities costs about 19 entity setups per actor per frame, too much for the slow 68040 target.

**Read more:** [Modular NPCs](../MODULAR_NPCS.md); [NPC model cache](../NPC_MODEL_CACHE.md); [Character equipment roadmap](../CHARACTER_EQUIPMENT_ROADMAP.md).

**Bugs:** [NPC-BAKED-WHOLE-DUPLICATION-33](../bugs/NPC-BAKED-WHOLE-DUPLICATION-33.md).

#### People and creatures in the region frames

**Status:** In progress. **ID:** `region-frame-actors`.

Every CHIM region frame map places the NPCs and creatures of its cells as a town frame places its residents. Actors start where the game puts them: each at its authored position and rotation, ground contact within 32 units of the ground, and one authored higher kept where it is and listed with its height and script. Levelled creature lists are deferred: the game rolls them at the player's level. Experimental, off by default.

**Measured gain:**

- 781 actors placed in 336 region frames (468 NPCs, 313 creatures); 101 start more than 32 units off the ground and keep their authored spot (9 with a script); 4,853 levelled creature references deferred; actor models per frame: median 624 KB, at most 4.1 MB, 14 frames past the 2.1 MB Cache room of the 16 MB baseline and none past the 15.7 MB room of the larger heap. Compared: the v0.0.47 release run's CHIM world, actor library and frame reports, read only; the region frames' actor units run without a build. *exact counts, 22 October 2026.*

Placed on the builder side only: not built into an image and not looked at in game yet.

**Visibility:** Actors are ordinary Quake entities of the frame map, linked and culled as before; nothing in the CHIM chunks changes.

**Caveats:**

- Levelled creature lists are not placed in the frame maps; the actor table rolls them when a cell joins the type 1 window.
- Actor models live in Quake's Cache: a frame whose actors pass the Cache room is reported, and the engine evicts least recently used models there (slower, not fatal).

**Read more:** [Actors start where the game puts them](../NPC_GROUND_CONTACT.md); [Experimental flags](../EXPERIMENTAL_FLAGS.md).

**Bugs:** [CHIM-EXTERIOR-ACTORS-MISSING-46](../bugs/CHIM-EXTERIOR-ACTORS-MISSING-46.md).

#### NPC pathfinding and companions

**Status:** In progress. **ID:** `npc-pathfinding`.

A ladder that starts with plain Quake chase movement and stair climbing, and escalates only when stuck: a local ping, then A* on a small walkable graph stored with the chunks. dbg companion is a prototype follower that tests the first steps.

**Measured gain:** Not measured yet. Budgets are fixed up front: at most two traces per think and 48 bytes of state per follower.

**Visibility:** Pathfinding reads the walkable graph and collision, not the render tree; it does not change what is drawn.

**Caveats:**

- dbg companion is a test bed (not saved). Followers through doors and the A* patch are designed, not built.
- A scripted actor step could move the chunk ring to the actor; fixed in source (CHIM-ACTOR-RING-33).

**Read more:** [CHIM NPC pathfinding](CHIM_NPC_PATHFINDING.md); [NPC pathfinding](../NPC_PATHFINDING.md); [Console commands: dbg companion](../AMIWIND_CONSOLE_COMMANDS.md).

**Bugs:** [CHIM-ACTOR-RING-33](../bugs/CHIM-ACTOR-RING-33.md).

### Engine

#### No disk writes during play

**Status:** Shipped in CHIM 0.1.0. **ID:** `logs-in-memory`.

Diagnostic logs stay in memory during play and are written on request or when the game is left, so a closed emulator or a power cut no longer lands in the middle of a write and leaves the volume "not validated".

**Measured gain:**

- Time spent "not validated" during play: 3.7 % to 0 %; write bursts during play: 6 in 410 s to 0 in 1,355 s. Compared: previous engine against logs in memory, slow setting (cycle-exact 68040, CPU multiplier 14), three sessions of 510, 311 and 534 s. *emulator, relative, loaded machine, 9 October 2026.*

**Visibility:** Not applicable.

**Caveats:**

- Autosaves are not covered by these runs.

**Read more:** [Draft v0.0.33 release notes](../releases/notes/RELEASE-v0.0.33.md).

**Bugs:** [BOOT-VOLUME-NOT-VALIDATED-33](../bugs/BOOT-VOLUME-NOT-VALIDATED-33.md).

**Commits:** `12a3931`.

#### dbg tp, doors and saves on CHIM towns

**Status:** Shipped in CHIM 0.1.0. **ID:** `tp-and-scene-lookup`.

Every check that a scene exists (dbg tp arrivals, quick start, doors, saves and loads, the scene picker) goes through one function that finds the scene's map or the town's CHIM frame map, so a pure CHIM image works with the same commands as a legacy one. A save made in CHIM Balmora loads in either kind of image.

**Measured gain:** Not measured. Not a performance feature.

**Visibility:** Not applicable.

**Read more:** [CHIM engine: towns](ENGINE.md#towns); [Console commands](../AMIWIND_CONSOLE_COMMANDS.md).

#### Legacy and CHIM side by side

**Status:** Shipped in CHIM 0.1.0. **ID:** `legacy-side-by-side`.

chim_towns 0 brings back the legacy region maps for an A/B in one session; the console states which mode every town runs in, and start-up prints how many towns are on CHIM. No working method is deleted.

**Measured gain:** Not measured. A tool for measuring; every CHIM against legacy figure on this page was made this way.

**Visibility:** Not applicable.

**Read more:** [CHIM engine: towns](ENGINE.md#towns); [CHIM overview: design rules](README.md#design-rules).

### Builder and tools

#### Zone walk gate

**Status:** Shipped in CHIM 0.1.0. **ID:** `zone-walk-gate`.

The builder runs the engine's own zone code over a walk through every frame and fails the build when a step leaves the player without ground.

**Measured gain:** Not measured. A build gate, not a speed or size gain. It is how the chunk-loading fix above is kept from regressing.

**Visibility:** Not applicable: the gate checks memory behaviour, not drawing.

**Read more:** [Island-wide audits](IDEAS.md#island-wide-audits-mechanism-classes); [CHIM world format: the heap gate](WORLD_FORMAT.md).

**Bugs:** [CHIM-CHUNK-LOAD-FAIL-33](../bugs/CHIM-CHUNK-LOAD-FAIL-33.md), [CHIM-ZONE-TMP-NOEXEC-33](../bugs/CHIM-ZONE-TMP-NOEXEC-33.md).

#### Island-wide audits as build gates

**Status:** Shipped in CHIM 0.1.0. **ID:** `island-wide-audits`.

Each geometry or collision finding names its mechanism, sweeps every mesh that goes through the same converter path, is fixed once in the shared converter and stays as a gate: seam tears, the stair walk of every flight, terrain hull bevels, sky-bank texels and the memory fit.

**Measured gain:** Not measured. Quality gates. For example, the silt strider's open hull (sky showing through its shell) was fixed once, and every caravan town places the same repaired model.

**Visibility:** Not applicable: the audits are about geometry and collision correctness.

**Caveats:**

- Hidden faces (placed-model faces buried under the terrain) are an open audit (CHIM-HIDDEN-FACES-33).

**Read more:** [CHIM ideas: island-wide audits](IDEAS.md#island-wide-audits-mechanism-classes); [Stair rules](../STAIR_RULES.md).

**Bugs:** [CHIM-TERRAIN-HULL-BEVELS-33](../bugs/CHIM-TERRAIN-HULL-BEVELS-33.md), [CHIM-HIDDEN-FACES-33](../bugs/CHIM-HIDDEN-FACES-33.md), [COLLISION-STAIR-SLOPE-32](../bugs/COLLISION-STAIR-SLOPE-32.md).

#### Routed standing hulls for many-piece models

**Status:** In progress. **ID:** `routed-hulls`.

Models with more than 16 collision pieces get one routed standing hull (same solid set, nested routing) instead of a long chain of pieces, in CHIM and in the legacy converter alike; tools/hull_chain_audit.py sweeps every map for deep hull chains. --model-hull (auto, chain, routed or balanced) keeps every method selectable.

**Measured gain:** Not measured as a frame-time gain yet. The audit found 183 models of 63 meshes with hull chains 512 or more deep on the v0.0.33-dev1 full build (COLLISION-HULL-CHAINS-33).

**Visibility:** Not a drawing change: collision only.

**Caveats:**

- v0.0.33 shipped --model-hull chain: routed hulls pushed an open-world map past its flora collision reserve (BUILD-ROUTED-FLORA-RESERVE-33). After v0.0.33 auto is the default again: that map falls back to chains, CHIM routes every chain deeper than 256 clipnodes (routed_hull.CHAIN_DEPTH_LIMIT, the same rule the hull audits read), and a ring over the zone keeps its smallest routed meshes as chains (chim_build hull fallback). Measured on the emulator (relative numbers): a trace near a Balmora house costs 12-33 ms as a chain and 2.8-3.6 ms routed on the slow preset (COLLISION-TRACE-COST-33). chain, routed and balanced stay selectable.

**Read more:** [Collision hull chains](../bugs/COLLISION-HULL-CHAINS-33.md); [CHIMport: hull policy pending](CHIMPORT.md#hull-policy-pending).

**Bugs:** [BUILD-ROUTED-FLORA-RESERVE-33](../bugs/BUILD-ROUTED-FLORA-RESERVE-33.md), [CHIM-HULL-CHAIN-COST-33](../bugs/CHIM-HULL-CHAIN-COST-33.md), [COLLISION-HULL-CHAINS-33](../bugs/COLLISION-HULL-CHAINS-33.md), [ROUTED-HULL-NODE-ORDER-33](../bugs/ROUTED-HULL-NODE-ORDER-33.md).

#### Stairway collision mesh (stair collision method 1)

**Status:** In progress. **ID:** `stair-collision-mesh`.

A flight of stairs whose collision fails a geometric check gets one ramp per run of steps, or one solid block per tread, as its collision; the drawn steps are unchanged. The check is plane arithmetic on the collision, no walk. The default since v0.0.48-dev2 (decided for the project, 22 October 2026), per mesh: only meshes with a flight use it; an authored stair ramp a convex piece makes steeper becomes plates. --stair-collision-method 0 keeps the method before.

**Measured gain:** Not measured in game. On the v0.0.46 and v0.0.47 release builds' meshes (read only): the check agrees with the recorded stair walks on 97.9 % of the 3,098 tread points they covered; method 1 changes 14 of 97 meshes with flights (all their flights then pass) at +11 % collision bytes on them; 11 meshes it cannot make pass keep method 0's collision and are listed (config/stair-check-known.json, CHIM-STAIR-METHOD1-UNFIXED-48). Meshes without a flight keep their mesh units and code keys.

**Visibility:** Not a drawing change: collision only.

**Caveats:**

- The default since v0.0.48-dev2, not yet built into an image or checked in game; 11 meshes still fail the check (listed, never dropped).

**Read more:** [Stair collision method 1](../bugs/CHIM-STAIR-COLLISION-MESH-47.md).

**Bugs:** [BUILD-STAIR-WALK-BRUTE-FORCE-46](../bugs/BUILD-STAIR-WALK-BRUTE-FORCE-46.md), [CHIM-STAIR-COLLISION-MESH-47](../bugs/CHIM-STAIR-COLLISION-MESH-47.md).

#### The CHIM builder

**Status:** Shipped in CHIM 0.1.0. **ID:** `chim-builder`.

tools/build.py --builder chim builds the CHIM world from your own Morrowind data with the same stages, --jobs, profiler and receipts as before; receipts record builder, chim_version and world_format. The legacy builder stays in the code and selectable.

**Measured gain:**

- Balmora exterior stage: 5.2 minutes wall and 5.1 CPU minutes on CHIM against 8.5 minutes wall and 24.1 CPU minutes for the 64 legacy region maps. Compared: two different builds: CHIM on a 6-thread build with the host about 98 % busy, legacy on a 24-thread build on a quiet machine. *builder output, mixed machine load, 9 October 2026.*

**Visibility:** The builder links every placement to its leaves and writes the visibility rows; a build that makes the counters worse fails its gate.

**Caveats:**

- Different builds and host loads, so wall times are not a matched pair; a matched from-scratch pair on a quiet machine is still to be run.

**Read more:** [Builder types](build_guide/BUILDER_TYPES.md); [CHIM build statistics](STATS.md); [Draft v0.0.33 release notes, build time](../releases/notes/RELEASE-v0.0.33.md#build-time).

**Bugs:** [CHIM-LEGACY-CHAIN-33](../bugs/CHIM-LEGACY-CHAIN-33.md), [CHIM-RECEIPT-COMMIT-33](../bugs/CHIM-RECEIPT-COMMIT-33.md).

#### CHIMport: the whole island, cell by cell

**Status:** In progress. **ID:** `chimport`.

An autobuilder that converts every exterior cell with everything placed in it to CHIM, from the sea at the edge of the map inwards ring by ring, runs every builder audit on each cell, records its figures and feeds the CHIM Progress Tracker.

**Measured gain:** Not measured. First island-wide run (9 October 2026): 1,292 cells, 716 done (613 passed, 103 empty sea), 546 hull policy pending, 26 failed, 4 not converted; 1,436 distinct meshes converted about once each with content-keyed units.

**Visibility:** Each cell frame keeps its own visibility rows, checked by the validator in every cell; the vis figures are recorded per cell.

**Caveats:**

- Cells are one-cell frames for now; the open world joins them into 3 x 3 cell frames.
- Actors and creatures are deferred to the actor pipeline and counted per cell.
- Open sea without LAND (10 October 2026): one shared ocean chunk of 10,528 bytes, stored once and referenced by 867 cells (chimport.py ocean); the engine places it once the open-world frames read it.

**Read more:** [CHIMport](CHIMPORT.md); [Hull policy pending](CHIMPORT.md#hull-policy-pending); [Open sea: one shared ocean chunk](CHIMPORT.md#open-sea-one-shared-ocean-chunk).

**Bugs:** [CHIM-UNIT-FP-SOURCE-LAYOUT-33](../bugs/CHIM-UNIT-FP-SOURCE-LAYOUT-33.md), [CHIM-WORLD-AUDIT-SCALING-33](../bugs/CHIM-WORLD-AUDIT-SCALING-33.md), [CHIM-MEASURE-EMPTY-FRAME-33](../bugs/CHIM-MEASURE-EMPTY-FRAME-33.md), [CHIM-WINDOW-MOUNT-CROSS-CELL-33](../bugs/CHIM-WINDOW-MOUNT-CROSS-CELL-33.md).

#### Build cache and prerendered store

**Status:** Shipped in CHIM 0.1.0. **ID:** `build-cache`.

Stage fingerprints let a development build reuse the finished stages of an earlier run, a per-file asset pool reuses converted sounds and movies, a per-map pass cache reuses the image step's optimizer, cull and stair-walk passes, and the prerendered store (--prerendered DIR) keeps finished stage outputs (CHIM worlds, interiors, region maps) across runs and workspaces. Releases write the store but never read it.

**Measured gain:**

- Image step on MiniWind maps, warm: BSP optimizer 388 s to 5.7 s, hidden-surface cull 48 s to 6.6 s, byte-identical outputs. Compared: the same MiniWind maps with and without the per-map pass cache (BUILD-IMAGE-NOT-INCREMENTAL-33). *builder output, loaded machine, 9 October 2026.*

**Visibility:** Not applicable.

**Caveats:**

- Release candidates and finals are always built from scratch and refuse every shortcut.

**Read more:** [CHIM ideas: build speed](IDEAS.md#build-speed); [Build profile](../BUILD_PROFILE.md).

**Bugs:** [BUILD-CACHE-CHIM-UNITS-33](../bugs/BUILD-CACHE-CHIM-UNITS-33.md), [BUILD-CACHE-CLOSURE-WIDE-33](../bugs/BUILD-CACHE-CLOSURE-WIDE-33.md), [BUILD-CACHE-OVERBROAD-33](../bugs/BUILD-CACHE-OVERBROAD-33.md), [BUILD-IMAGE-NOT-INCREMENTAL-33](../bugs/BUILD-IMAGE-NOT-INCREMENTAL-33.md), [BUILD-PRERENDERED-PRUNE-ORDER-33](../bugs/BUILD-PRERENDERED-PRUNE-ORDER-33.md).

#### MiniWind quick test build

**Status:** Shipped in CHIM 0.1.0. **ID:** `miniwind`.

A builder type for quick playtests: Balmora on CHIM with its interiors and what the engine needs, booting straight into Balmora. Development versions only; marked as a partial-area test.

**Measured gain:** Not measured in the public record yet; it is described as building in a fraction of the time of a full build.

**Visibility:** Not applicable: the same engine and world as a full build.

**Caveats:**

- Never a release: areas the build does not hold say "Area unavailable".

**Read more:** [MiniWind playtester build](../MINIWIND_PLAYTESTER.md).

**Bugs:** [CHIM-HARVEST-REMOVED-MAPS-33](../bugs/CHIM-HARVEST-REMOVED-MAPS-33.md).

#### Memory estimator

**Status:** In progress. **ID:** `memory-estimator`.

A predictor of how many bytes the chunk zone must hold at any position on the island, before anything is built, from the distinct models in the ring, terrain, catalogue entries and textures.

**Measured gain:**

- Accuracy about plus or minus 20 % at the load radius on towns like the ones it was fitted on, about 40 % on a town type it has not seen. Compared: coefficients fitted on built worlds, checked by leaving one town out. *host simulation, 9 October 2026.*

**Visibility:** Not applicable.

**Caveats:**

- A draft. It flags a handful of dense town cells over budget at the load radius; the heap gate on a built world always has the final word.

**Read more:** [CHIM ideas: the memory estimator](IDEAS.md#the-memory-estimator); [World estimate](../WORLD_ESTIMATE.md).

#### --heap-mb builder option

**Status:** Shipped in CHIM 0.1.0. **ID:** `heap-mb-option`.

A builder option like --jobs: the map heap in MiB, exact, default 11; beyond the safe profile it prints one loud warning and runs anyway, and every gate uses the build's own value.

**Measured gain:** Not measured. Not a speed feature: it makes the map heap size an explicit, recorded build choice.

**Visibility:** Not applicable.

**Read more:** [CHIM ideas: memory](IDEAS.md#memory).

#### Lighting audit in the cell tracker

**Status:** In progress. **ID:** `light-tracker`.

Every exterior cell is checked for light like the original: its original lights by class, with and without a mesh, how each reaches the frame (baked, night lamps only, not at all) and the share of lit surfaces. Lit is required for both completion levels; cells that wait only for light are shown as awaiting lighting.

**Measured gain:** Not measured. A measurement, not a speed or size gain: island-wide 0 lit, 133 partial and 1,052 unlit converted cells, 2,284 lights without a mesh and 690 with one (9 October 2026).

**Visibility:** No effect on drawing: the audit reads the census and the build figures only.

**Read more:** [CHIM cell tracker](CELL_TRACKER.md); [CHIM lighting](LIGHTING.md).

**Bugs:** [LIGHT-ENTITIES-UNWIRED-33](../bugs/LIGHT-ENTITIES-UNWIRED-33.md).

#### Fewer faces per mesh (planar merge, meshoptimizer for large shells)

**Status:** In progress. **ID:** `mesh-methods`.

Every CHIM mesh's coplanar triangles with one texture mapping become one convex Quake face (planar merge, lossless, never more faces); large hard-surface shells that a profile reduces use meshoptimizer's simplifier with locked borders instead of the profile's reducer (the arrival ship). A method table chooses per mesh by a measured rule; the earlier method stays selectable.

**Measured gain:**

- Every mesh of the v0.0.36-dev3 world's CHIM areas: 101,153 to 99,052 faces with planar merge; the arrival ship 4,046 to 3,690 faces with closed seams (torn seam 2.2 % to 0) and about a seventh of the shape error. Compared: the converter against the mesh methods on the same meshes and profiles (prepare_mesh_bsp._prepare_model), maintainer's data. *exact counts, 11 October 2026.*

Lossless for every mesh except the meshopt+merge rows, each chosen by measurement (config/mesh-methods.json).

**Visibility:** No change: the same surfaces in fewer faces; placements and leaves unchanged.

**Caveats:**

- Not yet in a played build: MiniWind look of the ship and a strider pending.

**Read more:** [Mesh methods](MESH_METHODS.md).

#### One model's replacement wherever it is placed

**Status:** In progress. **ID:** `one-model-replacement-everywhere`.

A model's replacement or reduction is used wherever that model is placed: every outdoor frame and, since v0.0.67, every CHIM room. Method 2, a hand-made low-polygon mesh of one model (the travel lantern first), is drawn wherever a model has one; method 1, today's conversion, stays selectable per model and for the whole build.

**Measured gain:**

- Rooms: 3,079 placements of the everywhere rows' models in 570 of 1,317 rooms draw 667,976 faces; at the faces the same models draw outdoors about 471,658 (about 29 % fewer). The travel lantern: 203 faces a placement to 58 (56 room placements in 34 rooms, 11,368 faces to about 3,248). Compared: the v0.0.67-dev1 run's room store (faces each placement draws) against the faces the same models draw in its outdoor frames; the lantern through the converter as the rooms convert it. *exact counts, 17 November 2026.*

Counts from the build's own tables and the converter, not a CHIM run with the change yet; frame time not measured.

**Visibility:** No change: the same placements and the same collision; only the drawn mesh of the named model types changes.

**Caveats:**

- The prison ship and the census office are classic compiled maps and do not take the replacements yet.
- The lantern's panels are baked from the textures the builder exported (at most 128 texels), so they are softer than a bake from the full-size originals.

**Read more:** [Mesh methods: the everywhere rows in the rooms, method 2](MESH_METHODS.md#method-2-hand-made-meshes).

**Bugs:** [VISUAL-EVERYWHERE-ROOMS-67](../bugs/VISUAL-EVERYWHERE-ROOMS-67.md).

#### The surface route: big or much repeated faces without the cut into pieces

**Status:** In progress. **ID:** `surface-route`.

Models whose large or much repeated faces the 256-texel cut turns into many pieces are converted by their own row: a coarser texel density along the axis that needs it, the texture averaged along an axis repeated more than 16 times, optionally a larger engine surface extent limit (tested values only). Off by default: only a build with --surface-route own changes the listed models.

**Measured gain:**

- Akulakhan's Chamber, the six models routed: 38,086 placed triangles to 24,026, the cache bytes of their faces 95.4 MB to 17.9 MB, the largest cache block 56 KB to 18 KB; the Dagoth scaffold 1,599 faces a placement to 237 (360 triangles in the game's files); every routed model at or under its source's triangles. Compared: the v0.0.66 release build's rooms converted by the room conversion itself, method 1 (equal to that build's room store) against the route. *exact counts, 17 November 2026.*

Counts from the build's own room conversion; frame time and surface-cache rebuilds not measured in game yet.

**Visibility:** No change: the same placements and the same collision; only the drawn faces and textures of the listed model types change.

**Caveats:**

- Off by default: a default build converts every model as before, with the same unit keys; the route is taken with --surface-route own, and such a build also lists the models whose triangles repeat their texture more than 16 times.
- The open world keeps method 1 for now; the route applies in the CHIM rooms.
- A routed face is less sharp up close where its density is coarser; the averaged axis of a repeat bake shows the texture's average colour along it.

**Read more:** [Mesh methods: the surface route](MESH_METHODS.md#the-surface-route).

**Bugs:** [CONVERT-HEAVIER-THAN-ORIGINAL-67](../bugs/CONVERT-HEAVIER-THAN-ORIGINAL-67.md).

### Roadmap

#### Vivec on CHIM (milestone M3)

**Status:** In progress. **ID:** `vivec-m3`.

Stage A moves the Vivec Arena canton onto CHIM with the v0.0.32 parity gates; stage B puts all of Vivec on CHIM (one city frame does not fit the engine's coordinate range: the frame layout is an open decision).

**Measured gain:** Not measured yet.

**Visibility:** Canton bodies and the Temple are the first big closed masses CHIM meets: real occluders. Visibility rows and placements per view are measured and may not get worse than the legacy preview.

**Caveats:**

- In this release the Vivec Arena exterior is left out and says "Area unavailable" until M3 is done.
- Preflight of 10 October 2026, measured without a build: with the large-model cut, five district frames fit the chunk room and the Temple, St. Delyn and St. Olms frames are 1.5-2.0 MB over at one hotspot (the north end of the Temple plaza); every Vivec memory figure is from the builds of 9 October and is measured again on the current builder first.

**Read more:** [CHIM ideas: M3](IDEAS.md#m3-vivec-on-chim); [CHIM overview: milestones](README.md#milestones); [CHIM ideas: M3 preflight](IDEAS.md#m3-preflight-10-october-2026).

**Bugs:** [VIVEC-ARENA-FRAME-EDGE-32](../bugs/VIVEC-ARENA-FRAME-EDGE-32.md), [VIVEC-ARENA-ACTORS-32](../bugs/VIVEC-ARENA-ACTORS-32.md), [CHIM-ARENA-MEMORY-33](../bugs/CHIM-ARENA-MEMORY-33.md), [CHIM-FRAME-COORD-RANGE-33](../bugs/CHIM-FRAME-COORD-RANGE-33.md), [VIVEC-TEMPLE-STAIRS-33](../bugs/VIVEC-TEMPLE-STAIRS-33.md), [CHIM-PREDICT-VIVEC-LOW-36](../bugs/CHIM-PREDICT-VIVEC-LOW-36.md), [CHIM-DETAIL-BUDGET-SEAM-UNAUDITED-36](../bugs/CHIM-DETAIL-BUDGET-SEAM-UNAUDITED-36.md), [DOCS-VIVEC-FRAME-PLAN-36](../bugs/DOCS-VIVEC-FRAME-PLAN-36.md).

#### The open world on CHIM (milestone M4)

**Status:** Planned. **ID:** `open-world-m4`.

A fixed grid of frames of 3 x 3 cells covers the whole island; the engine keeps up to four frames resident and shifts the origin when you cross a frame edge, with no map load.

**Measured gain:** Not measured. The first slice is Balmora with the grid frames east and west of it.

**Visibility:** The ring is centred on the player, so the memory peak does not depend on where frame edges are; dense places fit only by simpler distant models, a stated view budget or a larger zone.

**Caveats:**

- Every exterior cell of Vvardenfell is on CHIM since v0.0.43, but not in this grid design: region frames own one cell each and a crossing between them is a map load (CHIM regions); the pauses at crossings are CHIM-CROSSING-SLUGGISH-43.

**Read more:** [CHIM ideas: M4](IDEAS.md#m4-the-open-world); [CHIM engine: frame re-centring plan](ENGINE.md#frame-re-centring-plan-not-implemented); [CHIMport: the whole island converted cell by cell](CHIMPORT.md).

#### The whole game on one legacy-safe hard file

**Status:** Planned. **ID:** `one-disk-image`.

With every asset stored once, the world itself should come to about 1 GB, so the whole game fits one hard file that a classic Amiga can use, where today's pipeline would need about 24 GB.

**Measured gain:**

- About 1 GB for the world against about 24 GB with the legacy pipeline. Compared: estimated from the game's own data; CHIM 1.0 is the release in which the whole island runs on CHIM. *estimate, 8 October 2026.*

**Visibility:** Not applicable.

**Caveats:**

- An estimate, not a measurement. Every partition must stay under 2 GiB and start below 2 GiB on its drive.

**Read more:** [World streamer: disk budget](../WORLD_STREAMER.md#disk-budget); [Asset census](../ASSET_CENSUS.md).

**Bugs:** [WORLD-REGION-DUPLICATION-31](../bugs/WORLD-REGION-DUPLICATION-31.md).
