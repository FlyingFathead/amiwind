# Interiors on CHIM: CHIM rooms on a shared store

_Last updated with AmiWind v0.0.76 (22 December 2026)._

<!-- contents start -->
## Contents

- [Why](#why)
  - [Why not cut today's rooms into a store](#why-not-cut-todays-rooms-into-a-store)
- [Measured so far (22 October 2026)](#measured-so-far-22-october-2026)
- [What it must keep](#what-it-must-keep)
- [The design](#the-design)
- [Formats](#formats)
  - [Placement light level (world format 0.12)](#placement-light-level-world-format-012)
  - [The interior store](#the-interior-store)
  - [The room record](#the-room-record)
  - [The room map's keys](#the-room-maps-keys)
  - [End poses of the scripts' animation groups (v0.0.68)](#end-poses-of-the-scripts-animation-groups-v0068)
  - [Animated objects: mover parts and the room's track file (v0.0.72)](#animated-objects-mover-parts-and-the-rooms-track-file-v0072)
  - [The rooms' fine dressing (v0.0.72)](#the-rooms-fine-dressing-v0072)
  - [The rooms' effects (v0.0.72)](#the-rooms-effects-v0072)
- [Engine changes](#engine-changes)
- [Builder changes](#builder-changes)
- [The A/B](#the-ab)
- [Rooms set aside, and how they come back](#rooms-set-aside-and-how-they-come-back)
  - [Water and lava in CHIM rooms](#water-and-lava-in-chim-rooms)
- [When a room is hard: the method](#when-a-room-is-hard-the-method)

<!-- contents end -->

Status: being built on the v0.0.48 line (branch v0.0.48-interior-store). Decided for the project on 22 October 2026
(the maintainer): interiors move to CHIM, as an option that becomes the default once a Balmora MiniWind A/B shows it
builds, boots and works. Today's per-room Quake maps stay selectable (DON'T DELETE ANY METHOD). Converting every room
starts with the door graph and the batch plan: [DOOR_GRAPH.md](DOOR_GRAPH.md). The builder converts rooms by batch
with `--room-batches` ([rooms by batch](DOOR_GRAPH.md#rooms-by-batch-in-the-builder)).

## Why

Today every interior is its own Quake map that carries its own copy of every mesh and texture it uses. Measured on
22 October 2026 over the 1,324 interiors of Morrowind, Tribunal and Bloodmoon (the asset census functions, unit scale;
private numbers in the maintainer's records):

| storage | bytes |
| --- | ---: |
| a copy per placement | 8.95 GB |
| one map per room, each mesh once per room | 3.46 GB |
| one store for every room, each mesh and texture once | 386 MB |

A room's own set (what it must load) is 2.1 MB for the median room, 6.0 MB for the largest 5 % and 14.75 MB at
most. A mesh is used in 6 rooms at the median; 766 of 3,765 meshes are used in one room only.

### Why not cut today's rooms into a store

The first try (`tools/interior_store.py measure`) cut each placement's model out of the v0.0.47 rooms and stored equal
ones once: 16,950 placements gave 7,313 distinct models (2.2 per model), 244 MB plus 48 MB of per-placement light, no
saving. Today's rooms bake a tilted placement's rotation into its model and split a lit placement's faces on its own
light grid, so equal meshes come out different. Sharing needs one model per mesh with the tilt applied at run time.

## Measured so far (22 October 2026)

**Census** over the 1,324 interiors of Morrowind, Tribunal and Bloodmoon: a copy per placement 8.95 GB; one map per
room (each mesh once per room) 3.46 GB; one store for every room 386 MB. A room's own set is 2.1 MB for the median
room, 6.0 MB for the largest 5 % and 14.75 MB at most (Akulakhan's Chamber); 251 rooms are over 4 MB. A mesh is used
in 6 rooms at the median; 766 of 3,765 meshes are used in one room only. Takeable things per room: 15 at the median,
114 for the busiest 5 %, 588 at most; 39,578 in all, plus 19,364 containers.

**First try, cutting today's rooms** (199 rooms of the v0.0.47 release image, 303 MB): 16,950 placements gave 7,313
distinct models (2.2 per model), 244 MB plus 48 MB of per-placement light: no saving. Measured cause: tilted
placements carry their rotation in their model (two copies of the same mesh differ by up to 0.27 units and in texture
mapping), and lit placements split their faces on their own light grid.

**CHIM rooms** (one model per mesh, turn applied at run time, one light level per placement), built from the 56 rooms
of the interior scene of the v0.0.47 release run: 55 rooms on a store of 20.7 MB plus 0.59 MB of room maps, against
79.3 MB of today's room maps for the same rooms (about 3.7 times smaller). One room with water stayed a room map
then; rooms with water and lava now come over too ("Water and lava in CHIM rooms", below). Every placed mesh of the test rooms sits at the same origin as in today's room map (checked by the builder).

**The builder stage:** 56 rooms in 19 seconds on 20 workers (about 18 cores busy). It took about 5 minutes with the
rooms done one after another. The image step makes the 55 room maps in 2 seconds.

**Not measured yet:** frame time and memory in game, door load time, and the 16, 32, 64 and 128 MB runs. The Balmora
MiniWind A/B (below) is next.

**Known limits of the first version:**

- One light level per placement: flatter than baked lightmaps. Per-object lightmaps come next.
- Water and lava are in the room map's world (below); swimming, lava damage and flooded rooms are not checked in the
  game yet. A pool whose bed reaches under the water level is carved into the water (lava inside its prism, water
  around it; CHIM-ROOM-LAVA-UNDER-WATER-48). A room the stage cannot make (a model over the clipnode budget, say) is
  named in the receipt (`failed_rooms`) and left out instead of failing the stage; a batch room's shell map leaves the
  image with it, so its doors stay inert (CHIM-ROOM-FAIL-STAGE-48).
- Water leaves carry no ambient water sound yet (today's room maps get it from their visibility pass).
- A room has no visibility data and no far cut: its shell world culls nothing, and the engine leaves out only what
  lies outside the view, placement by placement. A model that spans the whole room is therefore drawn whole from
  anywhere in it: the Vivec Arena Pit's bowl (`in_v_arena_01`, 15,760 of the room's 21,898 faces) sent about
  9,400 front faces through the clip path every frame for about 2,350 in view (PERF-ARENA-PIT-SLOW-48). Since
  v0.0.54 a room model wider than `cut_models_over` (config/chim-rooms.json, 512 local units) is stored as tiles of
  the room grain, the exterior's large-model cut ([cut.py](../../tools/chim/cut.py) tile mode), so each tile is
  culled on its own; 0 keeps every model whole (the earlier method). Only the rooms the file's `rooms` list names
  get the cut and the detail budget, the rooms they were measured for (today the Arena Pit); every other room is
  built as before (decided for the project on 28 October 2026). The same file can name a detail budget for room
  meshes (config/chim-detail-budgets.json: fewer visual triangles, the same collision). A room can also be built in
  several types (`room_types` in the same file; decided for the project on 28 October 2026 for the Vivec Arena Pit):
  the default type's record is `rooms/<room>.crm`, every other type's `rooms/<room>t<N>.crm` on the same store, the
  room map names the types (`"_chim_room_types"`, `"_chim_room_type_default"`), and the saved setting
  `aw_vivec_arena_pit_type` (-1 = the room's default; 0 the bowl whole, the original; 1 tiles; 2 tiles and the detail budget, the default,
  decided by the maintainer on 28 October 2026 after the in-game A/B: frame time on the Pit's floor and upper ring
  17.4 / 27.5 ms for type 0, 14.5 / 23.2 for type 1, 13.9 / 18.0 for type 2; a lossless planar merge of the bowl
  measured equal to type 1 and is not built)
  picks the record the door loads, so only that type's models take memory. Akulakhan's Chamber (the Heart Chamber,
  room `rifa4ef181ed`) is built in three types picked by the same setting, for the standing bevels of its hollow collision
  plates (the room setting `hollow_bevels`): 0 exact on every plate (the earlier method, too large for 32 MB Fast),
  1 exact on the near-horizontal plates and approximate on the walls, 2 approximate everywhere, as every solid model.
- Switching between the exterior store and the interior store drops the kept models. A per-store cache for machines
  with 64 to 128 MB is a follow-up.

## What it must keep

The bar for CHIM rooms, in this order:

1. **No performance lost inside rooms.** Frame time, memory and the renderer counters at the same poses, today's rooms
   against CHIM rooms, at 16 MB and at 128 MB. If CHIM rooms are slower anywhere, that is fixed before they become the
   default, however much disk they save.
2. **No pre-baking that costs disk.** Each mesh and each texture is stored once; a room is a list of placements.
   Per-object lightmaps, later, must be a small light block per placement, never a baked copy of a model.
3. **Door load time.** About 2 seconds when entering or leaving a room is fine, as in Morrowind and OpenMW, with the
   door's sound playing over it.

Memory targets: smooth on 32, 64 and 128 MB expansions. 16 MB must work and may load more often.

## The design

An interior is not part of the outdoors. As in the original game, a load door unloads the outside and loads the room
on its own, behind a loading screen. So a room is its own thing, with its own floors, walls and limits, and nothing
of the exterior world's layout (frames, terrain, chunk grid, streaming) applies to it. What rooms share with the
outdoors is only the engine code that draws, collides with and lights a CHIM model.

- **The interior store** (`chimi/`): every mesh model of every room once (one model per mesh and scale, its tilt
  applied at run time), with its collision pieces, and every texture once. The same model and texture records as
  the exterior world (docs/chim/WORLD_FORMAT.md "Model record", "Placed models (0.8)"), in an index and pack files of
  the same layout, with no frames.
- **A room record** per room (`chimi/rooms/<room>.crm`): the models the room uses (store ids), and its placements:
  model, position, three angles, light level, box. Any size, any coordinates (the engine's wide coordinates), any
  shape: a house, a cave, a ship's hold, a district.
- **The room map** (`maps/<room>.chim`): the room's entities as today (its start, residents, sounds, flames, plant
  sprites, lava) and a small shell world: empty space closed by clip walls at the room's bounds, where today's room
  has its void box. A room with water or lava has them in that world, as a CHIM exterior chunk has them (below,
  "Water and lava in CHIM rooms"). Its worldspawn names the store and the room record. Doors are the room's door banks, unchanged:
  the engine loads `maps/<room>.chim` instead of `maps/<room>.bsp` when it exists (`AW_MapPath`).
- **Loading:** at the door, under the loading plaque, the room loads whole: its models and textures from the store,
  then its placements as drawn entities linked into the shell world, with their collision and light. Nothing streams
  while the player is inside; leaving frees all of it.
- **Floors and walls are the room's own:** its meshes with their collision. Nothing is added under or around them
  except the closed edge.
- **Light, first version: one light level per placement.** The builder computes each placement's level from the
  room's own lights with the light function of today's rooms (`interior_lighting.point_light`), sampled at the
  placement; the engine draws its faces at that level instead of the ambient, plus dynamic lights and self-lit
  textures. Flatter than today's baked lightmaps; per-placement lightmaps on the shared models are the next step.

## Formats

### Placement light level (world format 0.12)

In a placed record (format 0.8 and later) the high byte of the 16-bit flags is the placement's light level: 0 = none
(the placement is lit as before: ambient, dynamic lights, self-lit textures), 1 to 255 = the level its faces are drawn
at, in the units of `r_refdef.ambientlight` (0 to 255). Bits 0 and 1 keep their meaning; bits 2 to 7 stay 0. A file
with a light level is written as 0.12; engines before 0.12 refuse it with the usual message.

World format 0.13 adds the light's colour in bits 2 to 4: 0 = none (the plain colour table), 1 = warm (the torch and
lamp hue, `aw_light_hue`), 2 = red, 3 = orange, 4 = yellow, 5 = green, 6 = cool blue-white, 7 = purple. The engine
draws the placement's faces through that tint's colour table (16 KB, made from the palette the first time a map
draws the tint) and keeps a surface cache per tint as it does per level; `aw_warm_light 0` turns every tint off.
Bits 5 to 7 stay 0. Engines before 0.13 refuse a 0.13 file with the usual message.

A tint's table leans each row toward its hue by a weight that falls with the light: full at the brightest rows,
none from row 38 on, where the rows are the plain colour map's. For the red tint that left a dim red-lit surface
the colour map's brown (most of Akulakhan's Chamber's placements are drawn at rows 33 to 35, where the weight was
0.07 to 0.12). The red tint keeps at least
`aw_red_tint_floor` percent of its hue on every row (default 70, saved; 0 is the plain table), and the scene palette
carries a dark red ramp for it to reach (`config/scene-palette-red-ramp.json`, 16 entries written after the ice
ramp; the interface's colour picks skip them). Measured against the original's lit colour (each texture under its
placement's own light, mixed toward the room's fog) in the 207 measured rooms with red-tinted placements, at fog
levels 0, 4, 8, 12 and 15, with and without a torch: a mean error of 13.83 before, 12.65 with the ramp alone,
11.16 with the ramp and the floor at 70; the floor is worse than the ramp alone in 54 of the rooms, by at most 1.62
(Vivec, Arena Storage, three red placements of 183). In the chamber the fog colour (47, 1, 2) now draws the ramp's
(47, 3, 3) where it drew (32, 20, 12).

Since v0.0.72 the floor applies only in the rooms listed in `config/red-tint-floor-rooms.json`, by their cell names
(RED-TINT-FLOOR-ALL-ROOMS-72), and in the area of a palette set whose flag asks for it
([palettes per area](../PALETTE_PER_AREA.md), `config/palette-sets.json` `red_tint_floor`). Akulakhan's Chamber,
the one room with the floor, has light tables of its own (set 2) and keeps the floor through that set's flag, so the
room list is empty; the list and its flag stay for a room without a set of its own. The world UI step sets flag 1
and the set index in the rooms' rows of `id1/world/interior-fog.awf` (format AWF2, bytes 20 and 21). The engine reads
both with the room's fog row, once per room, and never names a room itself. In every other room, and outdoors, the
red tint uses the plain table. Entering or leaving such a room rebuilds the red table once; `aw_red_tint_floor`
stays the strength there, and 0 turns the floor off there too. Measured the same way on the v0.0.72-dev6 build's own tables, over its 207 room records with
red-tinted placements (204 rooms; the chamber has one record per room type):

| | Floor in every room (v0.0.72-dev6) | Floor in the listed rooms | Ramp alone |
| --- | --- | --- | --- |
| Akulakhan's Chamber, mean error | 9.21 | 9.21 | 10.10 |
| Records worse than with the ramp alone | 54 | 0 | - |
| Mean error over the 207 records | 11.16 | 12.63 | 12.65 |

The other rooms lose the floor's gain as well as its losses; a room is added to the list when it is measured to
draw better with the floor.

### The interior store

`chimi/world.cwi` and its pack files: the exterior world's index layout (header, settings, file table, model
directory, id table, texture directory) with no frame rows; models and textures in pack files as MODL and TEXR
records. Written by the same writer functions as the exterior world.

A pack is closed at a room's start once it holds 8 MiB (`PACK_BYTES` in `tools/chim/interior.py`), so a room's models
and textures lie in one pack, or in the pack before and the next. A seek on the Fast File System walks the file's
extension blocks, one for every 36 KiB, forward from where the handle stands or from the file's start when it goes
back: in the 64 MiB packs built up to v0.0.72-dev10 (66 to 71 MB each) one seek of a room load walked up to about
1,970 blocks, in 8 MiB packs at most about 230 plus one room's own bytes (the v0.0.72-dev9 store re-cut so has 55 packs
instead of 10). The engine keeps at most 64 pack paths for a store index (`CHIM_PATH_KEPT` in
`engine/aga/src/chim/chim_local.h`) and refuses an index with more; the store refuses to write more packs than that.

### The room record

`chimi/rooms/<room>.crm`, big-endian as every CHIM structure:

| part | bytes | content |
| --- | ---: | --- |
| header | 32 | the common CHIM header, kind `ROOM`, count = placements |
| room block | 32 | bounds (6 x f32: mins, maxs), model count (u32), 0 (u32) |
| model list | 4 x models | store model ids, in load order |
| placements | 56 x placements | placed records (format 0.8 layout, light level in the flags), model field = store id |

A placement's box in the room record is its model's drawn box together with the model's collision pieces, turned by
its three angles and stored one unit outward (`tools/chim/interior.py` `record_reach`, since v0.0.76). The engine
moves a box, and traces the sight and the pick, only against the placements whose box the move meets (`chim_room.c`
`ChimRoom_Clip` and `SightClip`); a model whose authored collision reaches past its drawn faces was traced there only
where a move also came near its faces, and the player could fall through such a floor or pass such a wall. In the
v0.0.75 release build 3,767 of the 141,991 room placements, in 510 of the 1,326 room records, carried collision more
than 2 units past their stored box (up to 164 units: the walkway plate of the Dome of Serlyn in Sotha Sil, drawn as a
small block), every one of them from the model's own collision node. A model whose collision lies inside its drawn
faces keeps its drawn box, its record byte for byte as before; the rule widens 15,461 placements in 1,028 records of
that build. The fine dressing's records and the end-pose table's model rows take their box the same way.
`tools/chim/room_reach.py STORE` measures a built store: every placement whose collision reaches past its stored box,
per room, and what the rule changes (read only).

The record format and its readers (`read_room_record`, `installed_room`: the record an installed room map names,
`store_model_images`: the store models a room places) are in `tools/chim/room_records.py`; the room conversion,
`tools/chim/interior.py`, imports them from there. The image step's room actor bake and the room collision its checks
stand actors on (`tools/chim/room_scene.py`) import them from `room_records.py` directly, so the room actor key holds
this small module, not the conversion and the room settings (BUILD-ROOM-ACTOR-REKEY-67: a new room conversion setting
re-keyed all 2,342 room actor fits).

`store_model_images` reads every pack a room's models are in whole (about 9 MB each; about 68 MB each in the 64 MiB
packs before) to take a few kilobytes of
models from it; `store_model_ranges` gives the same bytes and errors, each model read at its own offset. The room
actor bake's unit inputs read through it, with the store index read once a bake: in the v0.0.70-dev6 build the
image step read about 807 GB in all, and the bake's inputs took about 110 s on one core with every resident cached
(BUILD-IMAGE-SERIAL-32). The fits themselves, the room collision of the checks and the room heap gates still read
through `store_model_images`, whose code their keys reach; they move to the range reader with the next change that
re-keys them anyway. The image step's room heap gate runs its rooms on the image step's workers (`room_map_heap`
`jobs`, the reports in room map order: the same report as one room after another), where it took about a minute on
one core for 1,321 rooms.

### The room map's keys

Worldspawn of `maps/<room>.chim`: `"_chim_world" "chimi"` (the store folder, at most 8 characters, `a-z 0-9 _`) and
`"_chim_room" "<room>"` (the record `chimi/rooms/<room>.crm`).

### End poses of the scripts' animation groups (v0.0.68)

A script's `PlayGroup` or `LoopGroup` on a placed object plays the group on the object's own model in the original,
and the group's last pose stays; its collision follows the moved parts (MWSCRIPT-PLAYGROUP-ACTORS-ONLY-68; the rules in
[MWSCRIPT_BYTECODE.md](../MWSCRIPT_BYTECODE.md)). A room's placement has no entity and no skeleton, so the store holds
the group's end state instead:

- The `chim-interiors` stage reads the game's scripts and dialogue results (the merged master, `--data-files`;
  `tools/chim/anim_poses.py` scripted_groups): every object that is not a person or a creature a call plays a group
  on, its own script's calls and the calls that name it.
- For each such placement of a room, each group's end pose: the model's NIF with its keyframe, visibility and
  material alpha controllers evaluated at the group's stop key (posed_nif), read by the same converter and the same
  collision rule as every model (`prepare_scenery.model_geometry`, `tools/collision_source.py`). A pose that draws and
  collides as the model as placed is kind B (no model); one that draws nothing is kind H; any other becomes a model
  of the store (kind M), made like the room's own (its mesh unit, its variant at the placement's scale, the room's
  settings).
- The end-pose models are stored after every room's own models, so no other model id and no other room record
  changes; only the record of a room with end poses lists them after its own (the engine loads them with the room).
  A room the 32 MB minimum cannot hold with its end-pose models keeps its record as before (`fit_poses`, the early
  room heap check's own measure; the receipt says so). A placement drawn as cut tiles takes no pose (one model per
  placement is swapped).
- `chimi/poses.txt`, one row per placement and group:
  `R <room record> <reference> <group> <M|B|H> <store model> <seconds> <loop seconds> <box: 6 ints>`; the reference
  as the record holds it, the seconds of one play and of one more loop from the model's text keys, the box with that
  model (its drawn faces and its collision, as a room record's box). The receipt's `poses` part lists every row, the
  models added and their bytes, and every pose not made with its reason.
- The engine (`aw_objpose.c`) swaps the placement's model and box when the group has played (`chim_room.c`
  ChimRoom_PoseModel: drawing and collision together, the placement's angles kept), keeps the pose as the named fact
  `amiwind:pose:<reference>` (saved games, cleared by New Game) and puts every saved pose in place when a room loads.
  `--object-poses off` builds the store as before (A/B).
- A model that fades as one (from v0.0.75; AZURA-SPIRIT-NO-FADE-72): when every drawn shape's material alpha is
  keyed (Azura's spirit at the end of the main quest: invisible in her Idle, faded in and out by her Idle2), the
  original draws the model at its keys' alpha. A placement is drawn solid or not at all, so the model counts as drawn
  from half its alpha (`fade_window`; our line, not the original's). A row of kind H whose group draws the model in
  one stretch carries it as two more numbers, `<shown from> <shown to>` in seconds into the group, and names the model
  as placed; a row of the group `@rest` says the model as placed draws nothing before any group (every shape below
  half its alpha all through its idle group). The engine hides such a placement when the room loads until a group
  has played, draws it as placed between the two times, and a group queued behind a fade (start mode 0) waits for
  the fade's own end instead of cutting it. Azura's spirit: drawn from 1.33 s to 7.67 s into her Idle2 (her fade-in
  takes 2.67 s, her fade-out 4.67 s).

Measured on the rooms of the v0.0.68-dev8 line (see the receipt of a build): the census found 19 model and group
pairs whose end pose differs from the model as placed, 50 placements in 16 rooms.

### Animated objects: mover parts and the room's track file (v0.0.72)

The collapse of Akulakhan's Chamber after the Heart of Lorkhan is destroyed is the original's global script EndGame
playing the group Death1 on two placed objects: Akulakhan (`in_akulakhan00`, 14 moving nodes over 26.6 s, the sound
keys `endboom1` to `endboom4`) and the rope bridge (`in_dagoth_bridge00`, one node turning over 4 s, the key
`ropebridge`). In the original, an object plays its own keyframe file's group, every node with its keys, holds the last
pose when the group ends, plays each `sound:` text key at the object as the group passes it, and the collision its
drawn shapes give moves with their nodes, while an authored collision node that no key moves stays (OpenMW, read:
`mwrender/objectanimation.cpp`, `mwscript/animationextensions.cpp`, `mwmechanics/character.cpp`,
`components/nifbullet/bulletnifloader.cpp`). An end pose alone (the section above) would skip the whole collapse, so
the objects in `config/object-movers.json` are played as tracks instead:

- The `chim-interiors` stage reads each listed object's group once from the game data (`tools/object_movers.py`
  `room_plan`: the moving nodes, each one's motion against the drawn rest in room units, the sound keys; the listed
  `sounds` must equal the keyframe file's keys, else the stage stops) and cuts every placement of it into one
  placement per part (`cut_room`): the still part and one part per moving node, each part its nodes' own faces,
  unreduced (the parts together hold exactly the source's faces; the stage checks it), each at the object's own spot.
  The parts take no detail budget, no recipe and no end pose. The parts' geometry is written into the stage's own
  work folder (`work/object-movers/<room>t<type>.mwpak`, one per type of the room, `<room>.mwpak` for a room without
  types), never into the room stage's work folder it reads.
- Collision as the original: a model with an authored collision keeps it on its still part and its moving parts are
  nonsolid (Akulakhan); a model without one keeps each part's own faces as its collision (the rope bridge), and the
  engine turns and moves that collision with the part.
- A part's record box holds its collision as well as its own faces (since v0.0.76, `tools/chim/interior.py`
  `record_reach`): the engine traces a placement's collision only where a move meets its record box
  (`chim_room.c` `ChimRoom_Clip`), and Akulakhan's still part draws a small base while its authored collision
  holds the ground in front of the Heart; with the drawn box alone that ground was never traced and the player fell
  through it (v0.0.72-dev6 to v0.0.75). Since the same version the rule holds for every placement ("The room
  record" above).
- `rooms/<record>.awt`, beside each record (every type of a room with types): `AWRT`, u16 1, u16 0, u32 rows, then
  per part u32 placement number, u32 object reference, u16 mover (0xFFFF the still part), u16 flags (1: the part
  collides with its own faces); then u32 objects and per object its reference, its record's bytes and the track
  record (`AWTK`, `tools/object_movers.py` and `engine/aga/src/aw_track.h`), padded to 4. At most 262,144 bytes. The
  room heap check counts it as a block of its own after the record.
- The script stage interns the listed sounds (`tools/mwscript/moversound.py`), so the engine plays each key by name.
- The engine: `chim_room.c` reads the track file after the record, before the placements, into a block of its own
  (a zone without room for it makes the room grow, as for its models); every part answers the frames' door hook
  (`aw_hinged_door.c`), so it is a mover; `PlayGroup Death1` on the object (`aw_mwhost.c`, before the end-pose table)
  starts its parts (`aw_trackplay.c`): each frame every moving part and its tiles are turned and moved where the track
  says, about the object's own placement, the sound keys play once at the object as they pass, the last frame is held.
  The play is kept as the named fact `amiwind:track:<reference>`: a room loaded after it shows the object at its last
  frame, silent. The console's script status line "PlayGroup on animated objects" counts the plays, the parts, the
  sound keys and the misses.
- Not seen in the original, inferred from these rules: a body lying on the rope bridge falls once the bridge's part
  has turned away under it (the fall itself is the engine's fall of actors and bodies, not this module). The
  original's files have no camera shake for the collapse; its earthquake is the moving parts and the sound keys.

### The rooms' fine dressing (v0.0.72)

The interior converter leaves a room's small decorations out of its scenery: every placement whose model names
`furn_bone`, `furn_de_rope`, `shack_hook` or `shack_basket` (bones, skulls, ribs, stakes, ropes, hooks, hanging
baskets; `mwad.interior.omission_reason`, "fine dressing deferred"): 5,224 placements in 491 rooms of the three
masters. The room stages keep that rule as it is and list each such reference in the room's conversion record; the
`chim-interiors` stage alone carries them back (`tools/chim/room_dressing.py`), so a change of method rebuilds that
stage and the image, never a room stage. The method is `method` in `config/room-fine-dressing.json` (a file of its
own: `config/chim-rooms.json` is read by stages outside the rooms too), or the builder option `--room-fine-dressing`:

| method | what the rooms carry |
|---|---|
| `budget` (the default) | each room its cheapest decorations first (a model placed several times before one placed once), as many as fit the room's own headroom at its Fast RAM class: a room that fits the 16 MB baseline keeps fitting it, a 32 MB room keeps fitting the 32 MB minimum with the same growth |
| `carried` | every one: a room may then need the 32 MB minimum where it fitted the 16 MB baseline |
| `deferred` | none: the store and every room record as before, byte for byte (the method up to v0.0.72-dev1) |

How the stage does it:

- One scenery export of every room's decorations (the room stages' own export: original units, 128-texel textures),
  each reference read from the game data as the room stages read it and moved by its room's own recentring. Each
  room's input takes its decorations with the export's models after its own (the town flora's way), so their meshes,
  model variants and textures are units of the stage's unit cache like every room model's.
- The store is written as without decorations (every room's own models and the end poses) and every room record
  measured in it, by the room heap gate's own figures (`chim.heap.room_blocks` and `room_heap`, as the early room heap
  check measures a room): the class each room has without decorations. The budget then
  takes a room's decorations one model at a time, cheapest first, while the room keeps its class with 32 KiB free for
  its room map (which the early check counts as nothing; over the 1,321 rooms of one whole-world build the image's
  figure was the early one or one 16 KiB zone step under it), and only while every room without decorations keeps the
  store index's growth and one zone step free (the store index, which every room loads, gains a row per model,
  texture and pack the decorations add).
- The chosen models are stored after everything else, in packs of their own, and each record lists its decorations'
  placements after its own. The early room heap check then measures every room again: under
  the budget a room whose class or 32 MB growth moved stops the stage, named. The image's room heap gate, the check of
  record, checks every room again the same way.
- `chim-interiors/fine-dressing.json`: the method, every record's class before and after, and per room its
  candidates, what it carries and what it leaves out. The world parity census reads it: a decoration left out is
  counted under "interior fine dressing: left out by its room's budget (a 16 MB room)" (or 32 MB), or "(method
  deferred)", and the census page has a table of the rooms by class ([WORLD_PARITY.md](../performance/WORLD_PARITY.md)).

Measured on the whole-world build of the v0.0.72-dev1 line, the `chim-interiors` stage run alone on every room with
each method: the budget carries all 5,224 decorations of the 491 rooms, as `carried` does. They cost far less than a
model each: a room stores one model per mesh and scale (the tilt is in the placement), so the 5,224 add 92 models
(1.1 MB) and 4 textures to the store. A room gains 57 KB in the middle and 368 KB at the most; the store index grows by
2,332 bytes in every room; no room changes its class with either method (1,289 rooms fit the 16 MB baseline, 37 need
the 32 MB minimum, as with `deferred`), and the least headroom left at 16 MB is 134,688 bytes (Ashinabi). With its
units cached the stage takes about 45 seconds more (every room measured once more). An estimate made before the
stage existed, one model per placed tilt, had priced the decorations several times higher and two rooms out of their
class.

The Imperial Prison Ship is not one of these rooms: it is the opening's compiled room, made by the `interior` stage,
which this method does not reach; its 79 decorations stay left out until that room gets its own step
(PRISON-SHIP-DRESSING-LEFT-OUT-69).

### The rooms' effects (v0.0.72)

The interior converter leaves every effect activator of a room out of its scenery (`mwad.interior.omission_reason`,
"liquid or effect activator": the waterfalls, the mist, the steam, the bubbles, the lava vents; the lava pools are drawn
as the room's liquid): 845 placements in the rooms of the three masters. As with the fine dressing, the room stages keep
that rule and the `chim-interiors` stage alone brings them back (`tools/chim/room_effects.py`, EFFECT-ACTIVATORS-DRAWN-72),
read in the same pass over the game data, so a change rebuilds that stage and the image, never a room stage. Two ways,
by what the original draws:

| What | How many | How the rooms carry it |
|---|---|---|
| A sheet: a model with a drawn shape (Vivec's waterfalls, the lava vents, Mournhold's indoor waterfalls, the Dwemer steam pipes) | 371 | with the rooms' fine dressing (above): exported, measured and chosen by the same method, within each room's headroom at its Fast RAM class; a sheet left out keeps the dressing's reason |
| An emitter: every particle emitter of an effect activator (the mist, the bubbles, the steam, and the smoke or steam of the vents and pipes) | 474 activators of particles only, and the sheets' emitters | an effect row of its room map: an `aw_efx` entity the engine reads with the map (`engine/aga/src/aw_efx_world.c`; the game code removes it at spawn), so nothing new is opened on room entry |

A row is the kind (mist, spray, steam, smoke, bubbles), its place in the room record's frame (the original position
less the room's recentring, a quarter), the placement's turn about the vertical, its scale and its reference (a script
that disables the activator hides its effect; the world parity census credits the reference). A plume (the mist) is one
row at the placement, the kind's design holding the plume's centre from the model's origin; puffs and bubbles are one
row an emitter, at the emitter's own place (each of the lava river's emitters is a row, a vent's smoke stands at its
mouth). A room holds at most 128 rows (the engine's bound; the nearest the room's middle kept, the rest named in the
stage's receipt). The kind is the effect kinds' own rule: the activator's id first, then its emitters' particle textures.
The models were measured on the three masters (drawn triangles reached from a root, no hidden node, no editor marker):
the other effect models, Solstheim's pipe parts among them, have no drawn shape but an untextured 12-triangle box beside
the emitter, which is not carried.

Some models the rooms keep as scenery carry particles that nothing else draws. Their references are read from the
room's scenery export, the model stays scenery, and a row draws its particles: the death sparkles of Dagoth Ur's first
form (chosen by its model, its id names no effect) and, from v0.0.72 (PARTICLE-STATICS-LIGHTS-NOT-DRAWN-72), the mist
statics of tombs and caves (`f/furn_mist256.nif`, `f/furn_mist512.nif`), the censer lights (`l/light_dae_censer.nif`,
`l/light_om_censure.nif`) and the steam of the cave pools and of the Dwemer pipes and machines. Each of these looks is
a variant of its kind: a design of its own in the effect table (`tools/effect_kinds.py` `VARIANTS`, after the kinds'
own designs), and its rows carry the variant as a fifth number (`kind cos sin scale variant`). A row without one draws
the kind's own design, as every row before; the kinds' own designs keep their bytes. The sparks of the Sotha Sil lights
(`l/light_sotha_sparks.nif`, `l/light_sotha_sparks_hi.nif`; OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72, v0.0.72) are such
variants of the spray whose design moves as the original's particles (thrown all round 30 degrees off straight down,
pulled down by their winds, shrinking over their last second): their rows stand at the emitters
(`tools/chim/room_effects.py` `MOVING`), not at the placement as the spray's plumes. So do the lava sparks of Tel
Uvirith, Tower Dungeon (`x/ex_lavaspark03.nif`, a static; the sparkle's variant 1, also placed outdoors): thrown all
round 72 degrees off straight down, pulled up by a wind, their additive dots drawn as glints. Their emitter draws
`tx_lavaspark`, a spark emitter, which the rooms' rows otherwise leave out (`EMITTER_KINDS`); a model of `MOVING` reads
its spark emitters too (`MOVING_EMITTER_KINDS`). The lava river steam (`steam_lavariver.nif`, an activator: 11
placements in six rooms; LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72) keeps its steam rows at its three steam emitters and gets
one row more at each of its three spark systems' emitters, sparkle variants 3, 4 and 5, each made from its own system
(`EMITTER_VARIANTS`, the same map as `tools/effect_kinds.py`'s; `system_points`): no wind pulls these sparks.

Measured on the inputs of the v0.0.72-dev4 build (1,321 room works, the three masters): 845 effect placements in 101
rooms give 556 rows (mist 324, steam 93, bubbles 94, smoke 45; no room over its 128), every one of the 101 rooms a CHIM
room; the 311 waterfall sheets name no effect kind (neither their id nor a particle texture) and so have no row.

The settings are `config/room-effects.json` (read by this stage alone): `sheets` `dressing` (the default) or `deferred`
(left out, as before), `rows` `on` (the default) or `off`. The stage's receipt `chim-rooms-receipt.json` names them under
`effects`, with the sheets carried and the rows by kind; `fine-dressing.json` names the sheets among the candidates
(`effect_sheets`). A room kept as a room map (its liquids the CHIM room cannot carry) has no rows: only the CHIM rooms
get them.

## Engine changes

1. Store by name: the index and pack paths take the folder from the map (`_chim_world`, default `chim`). Changing
   folders drops the resident index and every kept model and texture (ids are per store).
2. Placement light level: read from the flags into an `entity_t` field (appended), used by `R_BuildLightMap` in place
   of the ambient when set; the surface cache keeps the level it built with and rebuilds on a different one.
3. The room loader (`chim_room.c`): with `_chim_room`, read the record, load its models and textures whole, make its
   placements entities with efrags in the shell world, and collide with them through the placed collision path
   (`ClipPlacement`: piece tables, then turned or yawed models); free everything at the next map.
4. Hinged doors: a placement whose reference is an ordinary DOOR without a destination asks the frames' hook
   (`chim_hinged_door`) as the room loads and turns like a frame's door (`ChimRoom_DoorYaw`, `ChimRoom_DoorClip`;
   [DOOR_MAPPING.md](../DOOR_MAPPING.md#ordinary-hinged-doors-v0048-dev2)). The room record keeps every placement's
   reference, which is the hinged door table's key.
5. Rooms that need 32 MB of Fast RAM (CHIM-ROOM-16MB-REFUSAL-48): decided at build time. The image step's room heap
   gate (`tools/chim/heap.py require_room_map_heap`) checks each room's models, textures and record against the zone
   of the built heap less the loading buffer (the 16 MB baseline, or Extra RAM off) and, when they do not fit,
   against what the 32 MB minimum gives a room (its zone and the automatic cache bank, with the largest model within
   one block: the measured room model of [the door graph](DOOR_GRAPH.md), CHIM-ROOM-ESTIMATE-48, 14,336,000 bytes
   since v0.0.51, CHIM-AUTO-BANK-CLIFF-51; since v0.0.52 also what a room that does not fit them grows into,
   ROOM-AKULAKHAN-HEAP-52: 4 MiB of the free Fast RAM, then the game heap's rest past the zone, about 20.6 MB in all;
   the same thresholds the room plan uses for its `zone_over_16mb` note, `tests/test_chim_room_fast_ram.py`).
   The room's need counts the engine's own blocks (the record with its placements, every model and texture, the
   store index, the prefetch table), and a room past one bank is loaded through the engine's own allocator
   (`tools/chim/room_zone.py`), so a room whose large models do not pack fails here, not at its door. The
   `chim-interiors` stage runs the same check on the store as soon as it is written
   (`chim-room-heap-early.json`, the room map at its smallest): a room that cannot fit stops the build there.
   A room that fits only the second is marked: `"_chim_room_fast_mb" "32"` in its room map's worldspawn; the
   build prints how many. At the door, before the door sound or anything loads, the engine reads the mark
   (`aw_scene.c AW_SceneRoomFastMb`) and, on less than 32 MB of Fast RAM or with Extra RAM off, plays the locked
   sound and shows the loading art with one box: "Sorry, but this interior cannot be run with 16MB of Fast RAM."
   and "Press ENTER to return." ENTER returns to the game where the player stood. With 32 MB or more the door loads
   the room as usual. A room that fits neither fails the build.
6. See-through faces of a room's placements (HAMMOCK-CANVAS-NOT-DRAWN-70): every placement is its own entity, so the
   see-through pass (`d_fence.c`) clips and projects its faces from the placement's own origin, as the brush model
   pass does. Up to v0.0.71-dev2 it used the world's origin, which put them off screen: the hammocks' cloth, the
   see-through parts of tapestries and lanterns, and the cobwebs were drawn nowhere, in 953 of the 1,326 rooms of the
   v0.0.71-dev2 build (10,445 placements of 610 store models). `aw_seethrough_placed 2`, the default, draws them from
   the placement's origin while a room is loaded; outdoors stays as before until the outdoor pictures are seen (`1`
   draws them so everywhere, `0` is the method before; FENCE-PLACED-ORIGIN-68).

## Builder changes

1. `tools/chim/interior.py`: from each converted room's own scenery export (the placements, profiles and meshes today's
   room build uses, the meshes in the room map) the store models (placed format, one per mesh and scale), textures and
   light levels.
2. The interior store and the room records, rooms in town order so a room's models lie together in the pack files.
3. The room maps from the room maps' entities (as the town frame maps are made from the region maps,
   `tools/chim/frame_map.py`): every entity carried, the placed meshes checked to be the room record's placements at
   the same origins, actors and arrivals standing.
4. The image checks after the install read CHIM rooms (IMAGE-ROOM-MAPS-LATE-PASSES-48; before, they selected maps
   as `.bsp` or read only the room map's entities, so the Balmora A/B's CHIM rooms image counted 47 converted cells
   against 52, 81 dressing pieces against 99 and 0 actor placements against 93). The entity tracker and the dressing
   track count a room's record placements with its entities. The image fits the room's residents before the check
   (CHIM room actor bake, `tools/room_actor_bake.py`): a room map has no classic floor, so the residents of batch and
   shell rooms would otherwise keep the height the game data gives them, usually a little above the floor. The image
   step's order is: install the CHIM rooms (a shell room's world declares the standing hull, as a room converted whole
   does), fit every room resident, require that every ground resident carries a ground bake, then the actor contact
   check. The check stands the room's actors on its store models, each moved and turned by its record (the model's own
   collision; the engine's piece tables are not read, and the receipt says so per room). The scene stage's early
   check, before the image, only classifies a shell room's residents (`deferred-to-chim-room`): the room has no
   collision until the image installs it. See [room residents](../NPC_GROUND_CONTACT.md#where-a-chim-rooms-residents-are-fitted-v0048)
   and [Actor placement](../ACTOR_PLACEMENT.md). Each room's models and textures are checked against the zone the
   room map leaves (`chim-room-heap.json`; the BSP heap estimate sees only the room map's shell). A direct start in
   a room stands on its store floor. A harvestable plant in a CHIM room exists once, as its harvest entity, as on the
   CHIM world outdoors (CHIM-ROOM-HARVEST-DOUBLE-48): the CHIM rooms stage reads the harvest step's output and
   leaves those placements out of the room record (receipt row `harvest_left_out`), and the image writes the room's
   catalogue `harvest-<room>.txt`, which the engine loads with `maps/<room>.chim`. This holds for rooms converted
   whole and batch shell rooms alike. Without the harvest step (`--no-harvest`) the plants stay placed meshes, and
   the harvest receipt lists them by room (`chim_rooms_not_harvestable`).
5. Build option `--interior-format chim|bsp` (default `chim` once the A/B passes; `bsp` = today's rooms).
6. Water and lava: the stage reads each room's liquids from the brushes its room map compiles (`room.map`: the
   `*water` brush, one `*lava` prism per pool) and checks them against the room's conversion record (water height,
   the pools' tops); the receipt row carries them and the image step writes them into the room map's world.
7. Rooms by batch (v0.0.48, `--room-batches`, default `all` since the maintainer's decision of 23 October 2026; none
   in a MiniWind or with `--interior-format bsp`): the stage `chim-room-batches` converts the rooms of the selected
   batches of `config/room-batches.json` for CHIM only. A room's unit keeps of today's conversion only its scenery
   export, its kept placements (`placements.json`), its plant sprites and a shell room map with its entities. No
   visual world is compiled. The store and the room records are made from these as from any room
   (`kept_placements`). The shell room map has no placed meshes: `room_map` takes the placements from the room record
   (worldspawn key `_chim_room_shell`) and refuses an activated object. The image links every door of a batch room
   both ways. Details: [DOOR_GRAPH.md](DOOR_GRAPH.md#rooms-by-batch-in-the-builder).
8. The town rooms as shells too (v0.0.48, BUILD-SEYDA-BSP-CARRIER-48): in a build with CHIM rooms the builder runs the
   town room stages (`area`, `balmora-interiors`, `chim-rooms-TOWN`) with `--room-form shell`: each room's own
   conversion (its selection, scenery export, plant sprites, liquids and entities) without qbsp, vis and light, the
   placements the compiled room map would have placed (`prepare_area.mesh_placements`, the mesh converter's rule) in
   `placements.json`. A room with an object the engine activates (`aw_activated.h`) is still compiled, named in the
   log: a shell has no CHIM room form for its box yet. `--interior-format bsp` compiles every room as before. The
   prison and the census office stay classic compiled maps (the census office becomes a CHIM room with object state
   later).
9. What a build includes is printed at its end and kept in the CHIM inclusion ledger (`tools/interior_counts.py`,
   BUILD-SUMMARY-INTERIOR-COUNTS-48): the rooms in the plan by stage, the rooms made into CHIM rooms, the rooms kept
   as classic maps with their reasons, the rooms that need 32 MB of Fast RAM (`_chim_room_fast_mb`, from the image's
   `chim-room-heap.json`) and the room residents by animation level.
10. One model's replacement wherever that model is placed (v0.0.67, VISUAL-EVERYWHERE-ROOMS-67): every CHIM room
   takes the everywhere recipe of `config/visual-recipes.json` as the CHIM frames do, every row kind (a reduction
   ratio, a hand-made primitive such as the street lantern's shell, a panel, a collision tolerance), each row keyed by
   the mesh's source path and SHA-256, so only that model type changes and only the rooms that place it get new
   units (`tools/chim/interior.py room_visual_profiles`). A room's own `recipe_rooms` recipe still applies first, for
   room-only extras (the Ald'ruhn Manor District's shells). The receipt row's `visual_recipes` names the meshes a
   recipe changed in each room. `everywhere_in_rooms` false in `config/chim-rooms.json` keeps the method before
   (only the `recipe_rooms` rooms, ratio rows only); `AMIWIND_VISUAL_EVERYWHERE=off` keeps the original meshes
   outdoors and in the rooms. The prison ship and the census office are classic compiled maps and do not take the
   recipe yet.

## The A/B

The same rooms, the same placements, the same build otherwise. What B cannot do yet is said with every number: its
light is one level per placement, not baked lightmaps, and its faces are the mesh's own faces, not today's faces split
on each placement's light grid.

- **Where:** a MiniWind Balmora sandbox (Balmora's 42 interiors), the same build with `--interior-format bsp` (A) and
  `chim` (B).
- **Disk:** image bytes of the interiors, A and B.
- **Memory:** hunk and zone free after each test room has loaded (`dbg mem`), the busiest rooms first.
- **Load time:** door to first frame for each test room, on the 68040 preset, warp off. A couple of seconds is fine:
  entering a room shows a loading screen in Morrowind and OpenMW too (the maintainer, 22 October 2026). What must not
  get worse is the frame time and the memory inside the room.
- **Frame time:** fixed poses per test room, the renderer counters (`dbg rcount`, surface cache builds included) and
  the frame time.
- **Collision:** the tilted placements of the test rooms walked and traced (the in-game check of
  [CHIM-YAW-PLAYER-BOX-TURNS-46](../bugs/CHIM-YAW-PLAYER-BOX-TURNS-46.md)'s repair).
- **Pictures:** the same poses A and B, headlamp off and on, and a clip of a slow turn in each.

## Rooms set aside, and how they come back

The first CHIM rooms are the rooms with no hard case. Of the 1,123 Vvardenfell rooms, 871 are ready and 260 are set
aside (water 191, lava 59, over the room size limit 27, and a few unreachable, Levitate-only or teleport-only). The
numbers, the reasons and the 16 rooms with no entrance area are in [DOOR_GRAPH.md](DOOR_GRAPH.md#rooms-set-aside-and-how-they-come-back).
The design for getting them back:

- **Water.** Done in the builder (CHIM-ROOMS-WATER-LAVA-48): the room map's world gets the water plane a CHIM
  exterior chunk carries, at the cell's own water height, with the room's walls and floors from the store drawn over
  it. Below.
- **Lava.** Done in the builder: each pool keeps the liquid prism and the bed today's room map has, with Quake's own
  lava contents (the damage rule of every lava in the game). Below.
- **Over the size limit.** None, counted again on 23 October 2026 (CHIM-ROOM-ESTIMATE-48): the 27 rooms set aside
  fit the 32 MB minimum, where a room has the whole zone and the 8 MiB cache bank; the old estimate used a frame
  map's 16 MB budget and the bytes on disk. 72 rooms need more than the 16 MB zone alone. What worked and what to
  watch: [interior sections](../INTERIOR_SECTIONS.md#what-worked-for-the-27-rooms-over-the-size-limit-23-october-2026).
- **Levitate-only, teleport-only and quest-reached rooms** come in with the scripts.

### Water and lava in CHIM rooms

The room map's world is written directly, as the exterior chunks write their terrain (`tools/chim/terrain.py`), with
no BSP compiler:

- **Water:** one plane at the room's water height across the whole room box (the original game's interior water is a
  flat plane over the whole cell). Below it a water leaf (swimming), above it open air; the `*water` face on the plane,
  seen from above and below, with no lightmap, as a compiled liquid face. Its texture is the room map's own `*water`.
- **Water under every placement** (v0.0.68): a room whose cell's water lies under everything the room places has no
  plane from its room batch (`tools/chim_room_batches.py water_plane`). Its world still gets the water plane, at the
  room box's floor, with the batches' `*water` texture made from the game palette. The engine puts the plane at the
  cell's own level when the room loads (a level under the room box stays at its floor) and moves it when a script
  changes the level (`engine/aga/src/aw_water.c`).
  The level a script reads is the cell's own (`GetWaterLevel`), never the plane's. Seven rooms of the base game are
  like this, none with lava.
- **Lava:** each pool's prism, 8 units deep (`tools/lava.py pool_brushes`), cut out of the open air by the same plan
  splits the exterior chunks use (`chim.terrain.lava_plan`): a lava leaf under the `*lava` warp face. The bed under
  each pool (16 units, solid) is one more collision model of the room map, as the room edge is. The `aw_lava` ember
  entities and the lava sound loops are the room map's entities and come over unchanged.
- **Where they come from:** the brushes the room map compiles today (`room.map`), checked against the room's
  conversion record (the water height, each pool's top). A mismatch keeps the room map and says why in the receipt.
- **Still a room map:** a room whose lava lies at or under its water level (one liquid inside the other is not
  carved yet).

Measured on 22 October 2026, rebuilding only the CHIM rooms stage from earlier runs' converted rooms:

- **Balmora MiniWind** (the v0.0.48-dev2 sandbox run): its 43 rooms have no water and no lava, so none was a room map
  before and none changes. The rebuilt store and all 43 room records and room maps are byte-identical to the code
  before this change.
- **Vivec** (the 13 water rooms of the v0.0.47-dev1 Vivec rooms stage, kept as room maps before): all 13 convert. Their
  own store is 8.96 MB (models 8.45 MB, textures 0.50 MB) with 62 KB of room records and 284 KB of room maps, against
  37.2 MB of their compiled room maps (both from the converted rooms, before the image adds residents). Each world adds 2 water faces, 1 node and 2 leaves.
- **Lava:** no room stage of the earlier runs has a lava room; lava is covered by the tests only.

**To check in the game (FS-UAE), open:** swimming, and surfacing against the store collision; entering a flooded
room; standing in lava (damage) and on its bed; water and lava drawn under and over the store's walls and floors.

## When a room is hard: the method

Decided for the project, 22 October 2026, the maintainer: some rooms, like some outdoor cells before them, are harder
than the rest, and how to approach them is part of the work. The same method as the outdoors'
[failure classes](CHIMPORT.md#failure-classes), applied to rooms. It builds on the earlier work for heavy
rooms and maps: the repair order for a room over a limit ([interior sections](../INTERIOR_SECTIONS.md#interiors-over-a-limit-the-order):
plants as sprites, meshes reduced, cuts at doorways, recentring), the [mesh methods](MESH_METHODS.md) (planar merge,
the mesh optimizer with locked borders, only a measured gain kept) and the
[matched A/B protocol](../AMIWIND_MAP_OPTIMIZATION_TOOLKIT.md#matched-ab-protocol).

1. **Classify by mechanism, never room by room.** The reasons the door graph gives (water, lava, over the size limit,
   Levitate-only, teleport-only, unreachable) are the classes. A class gets one fix at the shared layer (the room
   converter, the room map, the engine) and then the whole class is converted again, not one room at a time.
2. **Never drop a room.** A room the builder cannot convert yet is set aside with a named reason and keeps its own
   state on the interior tracker under its ID (the cell's name in the game data). Rooms no door reaches go into a
   final parity batch, so every room of the game exists in the room system.
3. **Reuse what the game already does first.** Before anything new, look for the mechanism the outdoors or today's
   room maps already have: the water plane at the room's waterline, the lava pools with their damage rule, the same
   textures and contents. A new mechanism only when none fits, and then with a design note.
4. **Reproduce small.** Build a MiniWind sandbox of the room's town or area (minutes, not a full build), convert only
   the failing rooms and check that the failure repeats there before changing anything.
5. **Measure like for like.** Compare the room on CHIM rooms with the same room as today's room map: same engine, same
   pose and motion, 16 and 128 MB of fast RAM (32 and 64 MB for the busiest rooms). Frame time, memory, door load time
   each way and the door sound; stills with the headlamp off and on, and a short clip. No performance lost indoors is
   the first condition.
6. **Check what the class is about, in the game.** Water: swimming, surfacing, entering a flooded room. Lava: the
   damage and the surface. Over the size limit: memory and loading at every fast RAM size. Levitate and teleport: the
   way in, once the scripts can do it.
7. **Fix, test, register, gate, then run the class again.** Every finding goes into the bug register the same day; a
   problem seen again is marked as persisting. What the class needed is written here or in the door graph page.
8. **Unknowns stay open.** What is not verified is written as "to check" with the evidence it needs, never assumed.
