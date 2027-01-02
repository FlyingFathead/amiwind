# CHIM-EXTERIOR-ACTORS-MISSING-46: most of the outdoor world's NPCs and every outdoor creature are missing

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## Reported 5 times before the fix

- Reported with v0.0.48-dev2 at 2026-10-22 (time not recorded): the maintainer: outdoors NPCs only in Seyda Neen, Balmora and Vivec
- Reported with v0.0.54-dev1 at 2026-10-27 15:58 +0200: Still no outdoor creature in the v0.0.54-dev1 MiniWinds. The maintainer asked, 27 October 2026, about the in-game creatures: none is seen anywhere in game (wild guars, cliff racers, slaughterfish and the rest). The image carries all 5,981 exterior creature references and the frames place 317 direct ones; the 4,853 levelled ones are rolled at run time. Taken by the creatures worker, who is diagnosing the run time cause in game.
- Reported with v0.0.54-dev1 at 2026-10-27 16:30 +0200: Cause found 27 October 2026 by the creatures worker: the actor table setting was dropped silently at game start (CHIM-ACTOR-TABLE-OFF-IN-GAME-47), so only 317 direct creature rows appeared outdoors and the 5,082 levelled references were never rolled. Fix on branch v0.0.54-creatures, in-game check pending.
- Reported with v0.0.61 at 2026-11-07 (time not recorded): Seen again on the v0.0.61 release image: no worms, wild guars or mudcrabs are seen in the wilderness. Per the register the region frames place 317 direct creature references of 5,981 and the 4,853 levelled ones are rolled at run time; the builder default for placing region actors is on in build_parser.py but off in build_aga.py (tracker WILD-CREATURES-MISSING-62).
- Reported with v0.0.65 at 2026-11-13 10:28 +0200: Seen again with v0.0.65: no mudcrabs or slaughterfish around Seyda Neen. Counted on the v0.0.65 release image: the region frames reach all 325 placed creatures and 4,970 levelled points of their cells, but the cells inside a town map (Seyda Neen 16 cells: 3 placed and 97 levelled; Balmora 7 cells: 1 and 15) never join the actor table, and the town frames place NPCs only, so 116 creature points there were never spawned. Fix on branch v0.0.66-outdoorcreatures: a town map joins its own cells' creatures and levelled points from the actor table, and a build check (tools/chim/actor_census_check.py) fails a build whose placed counts per area fall short of the original.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 28 November 2026, in v0.0.70-dev1 |
| Last checked | 28 November 2026, in v0.0.69, a build, the fault not seen (time not recorded) |
| Status reason | The fix is confirmed: confirmed by a build, v0.0.69 (d70955cf9, build 2026_11_28_v0.0.69_full-v0.0.69-release_494c872), 28 November 2026. |
| Filed | By the maintainer, on 21 October 2026, time not recorded, in v0.0.47-dev3 |
| Closed | By someone not recorded, on 28 November 2026, time not recorded, in v0.0.70-dev1; the maintainer's approval not recorded; fixed (d3dc249) |
| Where | CHIM region frames (1,348); town frames place their residents |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 20 October 2026, in v0.0.46 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.66-dev2 |
| Severity | high: the open world is empty of people and creatures; gameplay outdoors is missing |
| Family | CHIM world streamer (`chim-streamer`) |
| Feature | The builder, its caches and the gates (`builder`) |
| CHIM | Builder ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | v0.0.46 release |
| From commit | source a3fb9b7, engine a3fb9b7, CHIM world a3fb9b7 |
| CHIM engine version | CHIM unknown, engine a3fb9b7, world format unknown |
| Unknown because | counted from the release image and the game data, CHIM version not material |
| Platform or emulator | FS-UAE 3.1.66, JIT, A1200 68040 preset |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.66-dev2 (d3dc2493) | 2026-11-13 | a town map joins its own cells' creatures and levelled points from the actor table; tools/chim/actor_census_check.py stops a build whose placed counts per area fall short of the original | the 116 creature points of the Seyda Neen and Balmora cells are placed; a shortfall fails the build |
| shipped | the v0.0.66-dev2 release build | v0.0.66-dev2 (3988c6e4, build 2026_11_14_v0.0.66-dev2_full) | 2026-11-15 | the delivered dev2 build holds the commit | a numbered build carries the fix |
| shipped | the v0.0.67-dev2 build | v0.0.67-dev2 (0d6f7ab7, build 2026_11_18_v0.0.67-dev2_full-v0.0.67-dev2_0d6f7ab) | 2026-11-18 | the delivered build holds 635f6a10c: a region frame map joins its own arrival cell's levelled points from the actor table | the arrival cell, the last outdoor area that placed none of its creatures, is joined in a numbered build |
| confirmed in play | the maintainer's playtest and the opening journeys | v0.0.69 (d70955cf9, build 2026_11_28_v0.0.69_full-v0.0.69-release_494c872) | 2026-11-28 | in the v0.0.67 release playtest of 2026-11-20 the maintainer fought mudcrabs on the Ascadian Isles shore (cell 0,-6) and was chased by a slaughterfish in the sea; journey step 5 of all 15 delivered builds from v0.0.68-dev8 to v0.0.69 counts 53 creatures alive at Seyda Neen; the v0.0.69 release build's actor spec check places every outdoor reference: region cells 329 creatures, 4974 levelled points and 534 NPCs, town cells 4, 112 and 35, water 131 and 1236 | the outdoor NPCs and creatures of the original are placed and met in play |
| confirmed by a build | the v0.0.69 release build | v0.0.69 (d70955cf9, build 2026_11_28_v0.0.69_full-v0.0.69-release_494c872) | 2026-11-28 | the image step's actor spec check counts what the game can spawn and passed: region cells 329 of 329 placed creatures, 4974 of 4974 levelled points and 534 of 534 NPCs, town cells 4, 112 and 35, water 131 and 1236, the actor table and the creatures on in the shipped settings | every outdoor actor reference of the original is placed in the shipped image; the town join of v0.0.66-dev2 is the entry's own fix |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-20 | v0.0.46 | noticed | v0.0.46 release | - | - | - | maintainer | - |
| 2026-10-21 | v0.0.47-dev3 | filed | - | - | - | - | the maintainer | - |
| 2026-10-22 | v0.0.48-dev2 | seen again | - | - | - | - | - | the maintainer: outdoors NPCs only in Seyda Neen, Balmora and Vivec |
| 2026-10-27 15:58 +0200 | v0.0.54-dev1 | seen again | - | - | - | - | - | Still no outdoor creature in the v0.0.54-dev1 MiniWinds. |
| 2026-10-27 16:30 +0200 | v0.0.54-dev1 | seen again | - | - | - | - | - | Cause found 27 October 2026 by the creatures worker: the actor table setting was dropped silently at game start (CHIM-ACTOR-TABLE-OFF-IN-GAME-47), so only 317 direct creature rows appeared outdoors and the 5,082 levelled references were ... |
| 2026-11-07 | v0.0.61 | seen again | - | - | - | - | - | Seen again on the v0.0.61 release image: no worms, wild guars or mudcrabs are seen in the wilderness. |
| 2026-11-13 10:28 +0200 | v0.0.65 | seen again | - | - | - | - | - | Seen again with v0.0.65: no mudcrabs or slaughterfish around Seyda Neen. |
| 2026-11-28 | v0.0.70-dev1 | fixed | d3dc249 | - | - | - | someone not recorded | fixed; the maintainer's approval not recorded |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-20: reported in v0.0.46
- 2026-10-21: CHIM-EXTERIOR-ACTORS-MISSING-46: the actor table, off by default: CHIM-EXTERIOR-ACTORS-MISSING-46: the actor table is in the source behind `--chim-actor-table on` (experimental, off): every exterior NPC and creature reference of the game ...
- 2026-10-22: seen again in v0.0.48-dev2: the maintainer: outdoors NPCs only in Seyda Neen, Balmora and Vivec
- 2026-10-27 15:58 +0200: seen again in v0.0.54-dev1: Still no outdoor creature in the v0.0.54-dev1 MiniWinds.
- 2026-10-27 16:30 +0200: seen again in v0.0.54-dev1: Cause found 27 October 2026 by the creatures worker: the actor table setting was dropped silently at game start (CHIM-ACTOR-TABLE-OFF-IN-GAME-47), so only 317 direct creature rows appeared outdoors and the 5,082 levelled references were ...
- 2026-11-07: seen again in v0.0.61: Seen again on the v0.0.61 release image: no worms, wild guars or mudcrabs are seen in the wilderness.
- 2026-11-13: fixed in source: a gated commit, v0.0.66-dev2 (d3dc2493); a town map joins its own cells' creatures and levelled points from the actor table; tools/chim/actor_census_check.py stops a build whose placed counts per area fall short of the original: the 116 creature points of the Seyda Neen and Balmora cells are placed; a shortfall fails the build
- 2026-11-13 10:28 +0200: seen again in v0.0.65: Seen again with v0.0.65: no mudcrabs or slaughterfish around Seyda Neen.
- 2026-11-15: shipped: the v0.0.66-dev2 release build, v0.0.66-dev2 (3988c6e4, build 2026_11_14_v0.0.66-dev2_full); the delivered dev2 build holds the commit: a numbered build carries the fix
- 2026-11-18: shipped: the v0.0.67-dev2 build, v0.0.67-dev2 (0d6f7ab7, build 2026_11_18_v0.0.67-dev2_full-v0.0.67-dev2_0d6f7ab); the delivered build holds 635f6a10c: a region frame map joins its own arrival cell's levelled points from the actor table: the arrival cell, the last outdoor area that placed none of its creatures, is joined in a numbered build
- 2026-11-28: confirmed in play: the maintainer's playtest and the opening journeys, v0.0.69 (d70955cf9, build 2026_11_28_v0.0.69_full-v0.0.69-release_494c872); in the v0.0.67 release playtest of 2026-11-20 the maintainer fought mudcrabs on the Ascadian Isles shore (cell 0,-6) and was chased by a slaughterfish in the sea; journey step 5 of all 15 delivered builds from v0.0.68-dev8 to v0.0.69 counts 53 creatures alive at Seyda Neen; the v0.0.69 release build's actor spec check places every outdoor reference: region cells 329 creatures, 4974 levelled points and 534 NPCs, town cells 4, 112 and 35, water 131 and 1236: the outdoor NPCs and creatures of the original are placed and met in play
- 2026-11-28: confirmed by a build: the v0.0.69 release build, v0.0.69 (d70955cf9, build 2026_11_28_v0.0.69_full-v0.0.69-release_494c872); the image step's actor spec check counts what the game can spawn and passed: region cells 329 of 329 placed creatures, 4974 of 4974 levelled points and 534 of 534 NPCs, town cells 4, 112 and 35, water 131 and 1236, the actor table and the creatures on in the shipped settings: every outdoor actor reference of the original is placed in the shipped image; the town join of v0.0.66-dev2 is the entry's own fix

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

## Status: 22 October 2026

PERSISTING: the maintainer saw it again in v0.0.48-dev2 on 22 October 2026. Outdoors there are NPCs only in Seyda
Neen, Balmora and Vivec (the CHIM town frames); the rest of the island has none.

Fourth step in the source, experimental, off by default (no build yet): with `--chim-region-actors on` every CHIM
region frame map places the NPC and creature references of its cells the way a town frame places its residents
(`tools/chim/region_actors.py`): the actor library stage's models and base texts, each actor at its authored
position and rotation ([actors start where the game puts them](../NPC_GROUND_CONTACT.md#actors-start-where-the-game-puts-them)),
the ordinary ground contact for one within 32 units of the ground (x and y kept, the towns' contact rule for the
height, the frame map's contact check), and one authored higher kept where it is and listed with its height and
script. Levelled creature lists are listed per frame as deferred: the game rolls them at the player's level, so the
builder does not pick one. One unit per region frame with actors on the shared worker pool, cached by the SHA-256 of
what it reads; a frame without actors keeps its frame map bytes and its pass-cache key. With the actor table on, the
table is now written after the frame maps when region actors are on, so it takes their placed rows.

Measured read only on the v0.0.47 release run (its CHIM world, actor library stage and frame reports; no build):
781 actors placed in 336 of the 999 region frames that have actor references (468 NPCs, 313 creatures; by region:
Ascadian Isles 97, Ashlands 106, Azura's Coast 188, Bitter Coast 62, Grazelands 44, Molag Mar 58, Red Mountain 1,
Sheogorad 74, West Gash 151). 5 references are left to the town frames, 9 have no library model, 4,853 levelled
references are deferred. 101 actors start more than 32 units off the ground: 85 swimming or flying creatures kept
by the policy or their record, and 16 others kept and listed (8 with a script). Memory (Quake's Cache, not the CHIM
zone): the actors' models per frame take a median of 624 KB and at most 4.1 MB (rcp2_m7); 14 frames pass the
2.1 MB Cache room of the 16 MB baseline (11 MiB heap), by 134 KB to 2.0 MB, and none passes the 15.7 MB room the
engine has with more RAM (24 MiB heap); past the room the engine evicts models (slower, not fatal). At most 58 of
600 edicts and 35 of 256 model slots per map; 240 KB more frame map bytes in all. The actor step took 36.7 s of CPU
for the 336 frames (the longest frame 1.4 s).

Status of 21 October 2026: open. Third step in the source, experimental, off by default (no build yet): with `--chim-actor-table on` a build
gets an actor library stage (`tools/actor_library.py`, after the census and the CHIM towns, before the image) that
bakes the creature models (39 meshes, standing and mover models, 24.3 MB) and a standing model for each appearance
of the exterior NPCs outside the CHIM towns (434 NPC records, 413 appearances, 115 MB, median 257 KB: the resident
bake's own standing model, byte for byte on a sample); the image step installs them and the actor table names them,
so 485 of the 566 exterior NPC references have a model besides the 91 built rows. The engine now draws a live actor
at its instance scale (sent with the entity update, scaled as statics are), so models baked at a scale are
optional (10.6 MB less). The default build has no such stage and its unit keys are unchanged; the engine change
makes every stage whose fingerprint covers the engine sources run again.

Second step in the source, experimental, off by default (host tests only, no build): the actor table's
version 2 carries the 61 levelled creature lists the exterior uses, and the type 1 window rolls a levelled
reference at the player's level when its cell joins, with the game's rule (read from OpenMW 0.51), keeping the pick
in the change list. A creature model library (`tools/creature_library.py`, one model per creature mesh instead of
one per creature record: 39 meshes for the 81 creature records the exterior can show) is in the source but not in
any build; a read-only bake of it on the game data made 25 of the 39 models (about 200 KB each, 5.1 MB together;
32 s on 8 cores) and stopped on 14 (CREATURE-BAKE-NIF-UNSUPPORTED-47: the cliff racer, the rat, the guar and the
nix-hound among them). With those 25, about 2,000 of the 5,415 creature references could spawn at player level 30;
the outdoor NPCs outside the towns still have no model.

Earlier the same day: the actor table is in the source behind `--chim-actor-table on` (experimental, off): every exterior NPC and
creature reference of the game data in one table outside the frames, read by the type 1 window with
`chim actors table 1` ([world format](../chim/WORLD_FORMAT.md#actor-table-experimental)). Host tests only, not built.
Only actors whose model a build makes can spawn from it: today the 90 living town residents; the other 476 NPC references and every
creature have no model yet.

Status of 20 October 2026: open. Present in v0.0.46. The maintainer confirmed it from play the same evening ("the world is missing most of its
NPC's as well").

## Symptom

Outside the town frames the CHIM world has no NPCs and no creatures: the region frames hold only the ground, the
objects and the player start. Of the game's 566 exterior NPC references, 93 are placed, all in town frames; of its
5,415 exterior creature references, none is placed.

## Where

The CHIM region frames (1,348 frames). Town frames (Balmora, Seyda Neen, Vivec) place their residents. Interiors have
their own entry: INTERIOR-CREATURES-MISSING-41.

## How it happened

Residents are placed only by the town pipeline; the region frames were converted for ground and objects, and no
stage places the actors of a region cell. Creatures were never part of the resident stage outdoors.

## Why it was not caught

The actor placement gate checks the residents a frame declares; it does not compare a frame's actors with the
references in the game data for its cells.

## Reproduction

Count the NPC and creature references of the exterior cells in the game data and the actors placed in the CHIM frames
of the v0.0.46 release image (crossing measurement of 20 October 2026: region frames spawn 0 actors).

## Repair

In the source, experimental, off by default (21 October 2026): the actor table (`tools/chim/actors.py`, written by
the image step with `--chim-actor-table on`): 5,981 exterior references (566 NPC, 333 creature, 5,082 levelled
creature lists) on the v0.0.46 data, about 197 KB. A record per reference keyed by its reference number, a base
per base record with the entity text of its built actor row. The type 1 window spawns a joining cell's actors from
it (`aw_actors.c`, the same queue and spawn as the frame map path). Still missing: actor models for the NPCs
outside the towns and for every creature (the resident stage bakes only town residents). Per 2 x 2-cell window: at
most 50 actors; with doors, containers, items and activators at most 312 edicts.

Second step (21 October 2026, experimental, off): the levelled creature lists in the table (version 2) and their
roll at join time in the engine; the creature model library, one idle model per creature mesh (not wired into a
build). Measured on the game data: the exterior's levelled references can give 49 creature records at player
levels 1 to 30, which with the 49 placed directly make 81 creature records on 39 meshes. A roll gives nothing for
about 2,040 of the 5,082 levelled references at level 3 and above (their chance none) and for about 2,920 at level 1.
Model memory per 2 x 2-cell window with one model per creature mesh and today's whole NPC models (standing models
only): median about 1.5 MB, 99th percentile about 4.9 MB, at most about 7.7 MB (a town window with 22 NPCs).
Still missing: models for 14 creature meshes (CREATURE-BAKE-NIF-UNSUPPORTED-47) and for 402 NPC appearances
outside the towns; creature movement and attack frames; the respawn of levelled lists.

The design: the actor layer of the next template places every actor from one world-state table, outside the
frames, so outdoor NPCs and creatures come with type 1 streamed crossings (v0.0.47 goal 1).

Fourth step (22 October 2026, experimental, off: `--chim-region-actors on`): the region frame maps carry their
cells' NPCs and creatures as the town frames carry their residents (see the status above). Still missing: a build
with it and a look in game; the levelled creature lists in the frame maps (deferred; the table rolls them on a
join; if every creature a list can give were loaded, a frame's models would take a median of 2.5 MB, past the 16 MB
baseline's Cache room in 519 frames); the 14 frames past that room; a check in game of the 16 actors authored high
above the converted ground.

## Verification

Host tests (`tests/test_chim_region_actors.py`): a region frame with an NPC and a creature reference places both,
x and y kept; an actor 2,000 game units up with a script keeps its spot, one 2 units up gets the ground contact;
a levelled reference is deferred with its reason; a frame over its Cache room is reported; a frame without actor
references and the town frames are unchanged. Not built and not checked in game yet.

## Prevention

A gate that compares, per cell, the game data's NPC and creature references with the actors the build places, and
names every missing one.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: CHIM world streamer (`chim-streamer`). The CHIM streamer keeps Quake's visibility effective and its renderer counters must not get worse. See [families](README.md#families).

- [BUILD-CHIM-HEAP-GATE-LATE-36](BUILD-CHIM-HEAP-GATE-LATE-36.md): The CHIM heap gate runs after the stair walk: a ring over the zone is found 69 minutes late
- [BUILD-CHIM-STAIR-WALK-UNCACHED-36](BUILD-CHIM-STAIR-WALK-UNCACHED-36.md): CHIM frames are stair-walked again on every build: about 69 minutes for 270 frames
- [BUILD-CHIM-VALIDATE-LATE-36](BUILD-CHIM-VALIDATE-LATE-36.md): The CHIM world is validated only after the whole chim stage: a bad chunk is found 45 minutes in
- [BUILD-IMAGE-CHIM-NATIVE-TOWN-36](BUILD-IMAGE-CHIM-NATIVE-TOWN-36.md): The image step of a CHIM-native town read legacy region maps that are never built: the Bitter Coast test build failed at the end of its image step on maps/bc000.bsp
- [BUILD-LEGACY-CHAIN-DEFAULT-36](BUILD-LEGACY-CHAIN-DEFAULT-36.md): Builds still prepared CHIM towns through the legacy region-map chain by default, and a retired flag (--legacy-area) was accepted with only a warning
- [CHIM-ACTOR-RING-33](CHIM-ACTOR-RING-33.md): A scripted actor step could move the CHIM chunk ring to the actor
- [CHIM-ACTOR-SPAWN-HITCH-54](CHIM-ACTOR-SPAWN-HITCH-54.md): A joining cell's actor spawns cost 5 to 135 ms a tick: the first model load of one mudcrab took 135 ms, ten spawns took 502 ms
- [CHIM-ACTOR-TABLE-OFF-IN-GAME-47](CHIM-ACTOR-TABLE-OFF-IN-GAME-47.md): The actor table ships in v0.0.47-dev2, but the engine does not read it by default
- [CHIM-ACTORS-OUTSIDE-RING-33](CHIM-ACTORS-OUTSIDE-RING-33.md): Actors outside the CHIM ring have no terrain collision
- [CHIM-ACTORS-TOWN-RETURN-EMPTY-47](CHIM-ACTORS-TOWN-RETURN-EMPTY-47.md): With the type 1 window and the actor table, a town is empty after the player comes back into it from the region frames
- [CHIM-ALIAS-STATIC-HUNK-35](CHIM-ALIAS-STATIC-HUNK-35.md): Streamed alias statics load into the cache mid-map without being counted in the map's Hunk rest
- [CHIM-ANIM-TEXTURES-33](CHIM-ANIM-TEXTURES-33.md): Animated shared textures in CHIM show only their first frame
- [CHIM-ARENA-MEMORY-33](CHIM-ARENA-MEMORY-33.md): The Vivec Arena does not fit the CHIM zone: canton bodies are single models of 1.4-2.5 MB
- [CHIM-BALMORA-INSET-SLIVERS-43](CHIM-BALMORA-INSET-SLIVERS-43.md): Balmora's town frame hands over 96 units inside its cells: the 8 cells around the town keep classic strips, built as 15 legacy maps (11.5 MB) with every object of those cells
- [CHIM-BALMORA-LIGHT-ROOM-33](CHIM-BALMORA-LIGHT-ROOM-33.md): Balmora's CHIM active ring has 2,528 bytes of headroom: no stored lighting fits
- [CHIM-BORDER-COLLISION-33](CHIM-BORDER-COLLISION-33.md): Collision near CHIM chunk borders ignores the neighbour chunk's ground
- [CHIM-BRUSH-BAD-DATA-35](CHIM-BRUSH-BAD-DATA-35.md): A damaged or truncated CHIM model or terrain image ends the game (Sys_Error) instead of failing that load
- [CHIM-CHUNK-LOAD-FAIL-33](CHIM-CHUNK-LOAD-FAIL-33.md): Balmora chunks fail to load on CHIM, never recover, and leave holes without ground
- [CHIM-COMPILED-HULL-OVERFILL-46](CHIM-COMPILED-HULL-OVERFILL-46.md): CHIM model standing hulls without edge bevels are solid where their own collision pieces leave room: up to 82 units, mostly in open air
- [CHIM-COMPILED-HULL-SHORT-36](CHIM-COMPILED-HULL-SHORT-36.md): Compiled standing hulls lose pieces: terrain up to 3 units below the ground, Hlaalu houses up to 139 units
- [CHIM-CROSSING-SLUGGISH-43](CHIM-CROSSING-SLUGGISH-43.md): Crossing between CHIM cells is sluggish, worst at cell corners
- [CHIM-DETAIL-BUDGET-SEAM-UNAUDITED-36](CHIM-DETAIL-BUDGET-SEAM-UNAUDITED-36.md): The seam-tear audit does not measure the CHIM detail budgets: the Vivec statues at 900 of 5,451 triangles are not checked for opened seams
- [CHIM-DEV3-MAPLOAD-CRASH-36](CHIM-DEV3-MAPLOAD-CRASH-36.md): v0.0.36-dev3 image: the emulator exits about 2 s after a map load (JIT preset); the game stops advancing on the cycle-exact preset
- [CHIM-EFRAG-UNCAPPED-35](CHIM-EFRAG-UNCAPPED-35.md): CHIM placements link efrags without a cap: a large ring can reach the efrag pool limit and end the map (Host_Error)
- [CHIM-EMPTY-POINT-HULL-36](CHIM-EMPTY-POINT-HULL-36.md): A CHIM model without collision has no point-hull node: the engine reads it as solid, or refuses it on load
- [CHIM-FAR-BAND-GAP-36](CHIM-FAR-BAND-GAP-36.md): From a CHIM area's border the ground ends at the frame edge: up to 476 units with no land before the fog plane
- [CHIM-FAR-OBJECTS-33](CHIM-FAR-OBJECTS-33.md): Houses between the CHIM ring and the legacy overlap depth are missing from the fogged horizon
- [CHIM-FAR-TERRAIN-33](CHIM-FAR-TERRAIN-33.md): A CHIM frame has no distant ground: beyond the active ring the land is missing (empty valleys, Vivec not visible from the world)
- [CHIM-FERN-NCO-SOLID-38](CHIM-FERN-NCO-SOLID-38.md): Fire ferns marked NCO become solid in CHIM mesh conversion
- [CHIM-FRAME-16MB-REFUSAL-48](CHIM-FRAME-16MB-REFUSAL-48.md): Five CHIM region frames are over or within 64 KiB of the 16 MB heap budget: on 16 MB of Fast RAM (or with Extra RAM off) their rings may not fit the zone
- [CHIM-FRAME-COORD-RANGE-33](CHIM-FRAME-COORD-RANGE-33.md): One Vivec city frame does not fit Quake's coordinate range (network coordinates are 1/8-unit shorts)
- [CHIM-FRAME-EDGE-CLAMPS-OUTSIDE-TILES-68](CHIM-FRAME-EDGE-CLAMPS-OUTSIDE-TILES-68.md): A large model's tiles that lie beyond a CHIM frame's edge are all given to its edge chunks, so one memory ring at the frame's corner holds every tile of the model
- [CHIM-FRAME-EDGE-EFRAG-CRASH-36](CHIM-FRAME-EDGE-EFRAG-CRASH-36.md): R_StoreEfrags: Bad entity type 270440 ends the game: a leaf link to an entity whose model is NULL (normal play in Seyda Neen; noclip past the Vivec frame edge)
- [CHIM-FRAME-GROUND-TRACE-38](CHIM-FRAME-GROUND-TRACE-38.md): CHIM image assembly exceeds collision traversal guard in cell 6,-5
- [CHIM-FRAME-WORLD-BOUNDS-33](CHIM-FRAME-WORLD-BOUNDS-33.md): A CHIM frame map must carry an empty world whose bounds cover the frame
- [CHIM-FROZEN-ACTORS-33](CHIM-FROZEN-ACTORS-33.md): Frozen CHIM actors: projectiles stop mid-air and timers stop
- [CHIM-GONE-LIST-64-CAP-68](CHIM-GONE-LIST-64-CAP-68.md): Outdoors, after 64 placement pieces have been taken or switched off, the next ones stay drawn and solid: the engine's list of hidden placements is full
- [CHIM-GRAFT-FAIL-NO-FLOOR-35](CHIM-GRAFT-FAIL-NO-FLOOR-35.md): A CHIM map whose frame world cannot start loses its far terrain too: the player may spawn over void
- [CHIM-GRAFT-REPACK-EMPTY-33](CHIM-GRAFT-REPACK-EMPTY-33.md): A frame world repack without room for the whole ring drops every chunk: the world vanishes and the player falls under Seyda Neen
- [CHIM-HANDOFF-POPIN-36](CHIM-HANDOFF-POPIN-36.md): Most of a CHIM area's objects are not drawn from the legacy side and appear at the handover (Gnaar Mok, a Dwemer ruin)
- [CHIM-HARVEST-NAMING-33](CHIM-HARVEST-NAMING-33.md): A town-wide CHIM harvest catalogue does not fit the name and size limits
- [CHIM-HARVEST-REMOVED-MAPS-33](CHIM-HARVEST-REMOVED-MAPS-33.md): A pure CHIM image stops at the save fingerprint: harvest catalogues of the removed town region maps have no matching map
- [CHIM-HEAP-INT-MATMUL-36](CHIM-HEAP-INT-MATMUL-36.md): The CHIM heap scan multiplies 0/1 tables as int32: numpy's plain loop, 6 of 24 cores, about 60 s per check
- [CHIM-HIDDEN-FACES-33](CHIM-HIDDEN-FACES-33.md): CHIM draws placed-model faces under the terrain that the recorded Seyda Neen region maps cull
- [CHIM-HULL-CHAIN-COST-33](CHIM-HULL-CHAIN-COST-33.md): Large placed models collide through one long chain of convex pieces: a trace near the Arena canton walks about 6,600 planes
- [CHIM-HULL-ROUTE-NO-CUT-43](CHIM-HULL-ROUTE-NO-CUT-43.md): Two flora meshes keep a standing hull that is one chain over the depth limit although routed: 14 cells fail the hull audit (hull policy pending)
- [CHIM-HULL2-33](CHIM-HULL2-33.md): CHIM terrain uses the player hull for large entities
- [CHIM-LAVA-RECOVER-38](CHIM-LAVA-RECOVER-38.md): Debug recovery fails to find a clear spawn after lava contact
- [CHIM-LAVA-TERRAIN-AUDIT-37](CHIM-LAVA-TERRAIN-AUDIT-37.md): Terrain validation omits lava beds, surfaces and contents
- [CHIM-LEAF-SPAN-33](CHIM-LEAF-SPAN-33.md): 160 of 1,488 Balmora placements span more than 16 leaves
- [CHIM-LIGHT-CONTENTS-33](CHIM-LIGHT-CONTENTS-33.md): Actor lighting and water contents ignore CHIM chunks
- [CHIM-MEASURE-EMPTY-FRAME-33](CHIM-MEASURE-EMPTY-FRAME-33.md): CHIM world measurement stops on a frame without models (every empty sea cell)
- [CHIM-MESH-PROFILE-SPLIT-36](CHIM-MESH-PROFILE-SPLIT-36.md): Seyda Neen converts the same meshes with other profiles than the other CHIM areas (texture size 64 against 32, no surface collision rule), so they are stored twice
- [CHIM-MIPTEX-OFFSET-UNCHECKED-35](CHIM-MIPTEX-OFFSET-UNCHECKED-35.md): CHIM texture mip offsets are taken from disk unchecked: a wrong offset makes the rasterizer read past its block
- [CHIM-MODEL-ARENA-RESERVE-41](CHIM-MODEL-ARENA-RESERVE-41.md): Placed CHIM models reserve renderer nodes that their point-hull loader never allocates
- [CHIM-MOLAG-MEMORY-38](CHIM-MOLAG-MEMORY-38.md): Tel Uvirith exterior cell (10,1) exceeds the CHIM active-ring memory budget
- [CHIM-MOURNHOLD-PLAZA-OVER-16MB-67](CHIM-MOURNHOLD-PLAZA-OVER-16MB-67.md): The two frames of Mournhold's Plaza Brindisi Dorom are over the 16 MB zone budget: built as 32 MB frames, with about 50 chunk loads without room on a walk across
- [CHIM-OCEAN-CELL-RECORD-CLASSIC-43](CHIM-OCEAN-CELL-RECORD-CLASSIC-43.md): 14 open-sea cells with a CELL record and no LAND stay classic: the build keeps a legacy map for each, the tracker counts them as open ocean and no cell list selects them
- [CHIM-OCEAN-CELL-RECORD-ROUTING-43](CHIM-OCEAN-CELL-RECORD-ROUTING-43.md): The dev3 full build stops 30 minutes in, in world terrain: the 14 open-sea cells with a CELL record are routed as map-less ocean cells although each has an open-world map
- [CHIM-PACK-DIRS-33](CHIM-PACK-DIRS-33.md): CHIM pack directories are fully resident and would grow to about 400 KB for the island
- [CHIM-PACK-LRU-STREAM-35](CHIM-PACK-LRU-STREAM-35.md): A streamed model keeps a sector file handle the four-file cache may close: the next stream step reads a closed file
- [CHIM-PAYLOAD-PARITY-33](CHIM-PAYLOAD-PARITY-33.md): The CHIM world misses the image step's edits to Balmora (harvest mushrooms, town flora)
- [CHIM-PLACEMENT-MARGIN-COPIES-46](CHIM-PLACEMENT-MARGIN-COPIES-46.md): Every object placement is stored in about 3.5 frames (the region frame margins) plus 619,074 reach copies: 52 MB of placement records for 132,369 objects
- [CHIM-PLANE-TYPE-ALL-SLANTED-46](CHIM-PLANE-TYPE-ALL-SLANTED-46.md): Every CHIM plane is stored as slanted (type 3), so axial planes never take Quake's fast paths in collision and drawing
- [CHIM-PREDICT-VIVEC-LOW-36](CHIM-PREDICT-VIVEC-LOW-36.md): The CHIM memory predictor under-predicts every Vivec district frame by 28-54 %: Vivec architecture decodes to 1.3-2.3 times the bytes per triangle it was fitted on
- [CHIM-PVS-HOLLOW-33](CHIM-PVS-HOLLOW-33.md): Chunk visibility culls almost nothing in Balmora: houses have hollow collision shells
- [CHIM-READ-BUDGET-33](CHIM-READ-BUDGET-33.md): CHIM per-frame read budget can be exceeded by a whole lump
- [CHIM-REBUILD-COST-33](CHIM-REBUILD-COST-33.md): Each CHIM crossing rebuilds the whole frame world; the cost is not measured
- [CHIM-RECEIPT-COMMIT-33](CHIM-RECEIPT-COMMIT-33.md): CHIM world receipts do not record the commit the world was built from
- [CHIM-RECIPE-APRON-SCOPE-41](CHIM-RECIPE-APRON-SCOPE-41.md): Regional aprons lose original-cell visual recipes and regress the memory gate
- [CHIM-RED-MOUNTAIN-SOLID-SKY-43](CHIM-RED-MOUNTAIN-SOLID-SKY-43.md): On the Red Mountain summit (cell 2,9) the player ends up inside solid and only the sky is drawn, no terrain
- [CHIM-REGION-DIVIDED-CELLS-36](CHIM-REGION-DIVIDED-CELLS-36.md): Most converted land cells cannot switch to CHIM inside the open world: the legacy builder split them over several maps and a region frame replaces exactly one
- [CHIM-REGION-MARGIN-STORAGE-36](CHIM-REGION-MARGIN-STORAGE-36.md): One-cell CHIM region frames store about 3.5 times their cell's terrain (the terrain-only margin)
- [CHIM-REGION-POCKET-TOWN-CELLS-42](CHIM-REGION-POCKET-TOWN-CELLS-42.md): The legacy-pocket rule counts cells wholly inside a town frame as legacy: CHIM region cells around a town are left out for nothing
- [CHIM-REGION-SEABED-NO-HEIGHTS-42](CHIM-REGION-SEABED-NO-HEIGHTS-42.md): The full build refuses the 98 heightless seabed cells as region cells (no original LAND), without naming the cell, although CHIMport converts them
- [CHIM-ROOM-16MB-REFUSAL-48](CHIM-ROOM-16MB-REFUSAL-48.md): On 16 MB of Fast RAM (or with Extra RAM off) a CHIM room larger than the zone ended the game with a host error at its door
- [CHIM-ROOM-BLANK-WALLS-54](CHIM-ROOM-BLANK-WALLS-54.md): Our capture camera stood inside a booth wall in Desele's House: the room drew blank from there; not visible to a player
- [CHIM-ROOM-EFRAG-LIMIT-48](CHIM-ROOM-EFRAG-LIMIT-48.md): The efrag pool limit can leave CHIM room placements undrawn in large rooms
- [CHIM-ROOM-ESTIMATE-48](CHIM-ROOM-ESTIMATE-48.md): 27 rooms set aside as too large for a CHIM room by a wrong estimate
- [CHIM-ROOM-HARVEST-DOUBLE-48](CHIM-ROOM-HARVEST-DOUBLE-48.md): CHIM rooms kept harvestable mushrooms in their room records: the image stopped on addamasartus (8 record placements not in the room map), and batch rooms had unpickable mushrooms
- [CHIM-ROOM-POPIN-51](CHIM-ROOM-POPIN-51.md): Some large interiors, in Vivec above all, are still loading in after the player has arrived: models appear while you look
- [CHIM-ROOM-STORE-SWITCH-DROPS-MODELS-48](CHIM-ROOM-STORE-SWITCH-DROPS-MODELS-48.md): Switching CHIM room stores drops the kept models
- [CHIM-ROOM-SURFCACHE-LIGHT-48](CHIM-ROOM-SURFCACHE-LIGHT-48.md): The surface cache must rebuild when the same model is drawn at different room light levels
- [CHIM-ROOMS-WATER-LAVA-48](CHIM-ROOMS-WATER-LAVA-48.md): Rooms with water or lava are not converted to CHIM rooms yet
- [CHIM-SEA-BETWEEN-ISLANDS-64](CHIM-SEA-BETWEEN-ISLANDS-64.md): The CHIM cell list holds no sea between Vvardenfell and Solstheim
- [CHIM-SEYDA-ACTOR-CONTACT-33](CHIM-SEYDA-ACTOR-CONTACT-33.md): rc1 image step refuses Seyda Neen's CHIM frame map: six actors stand 0.8-3.3 units off the CHIM ground
- [CHIM-SEYDA-BALMORA-LOAD-HANG-43](CHIM-SEYDA-BALMORA-LOAD-HANG-43.md): Travelling from Seyda Neen to Balmora sometimes hangs on the Loading screen (boot smoke, 2 of about 5 runs)
- [CHIM-SOLSTHEIM-CROWNS-NOT-DRAWN-64](CHIM-SOLSTHEIM-CROWNS-NOT-DRAWN-64.md): The Solstheim test frame draws the tree trunks but not their crowns
- [CHIM-SOLSTHEIM-STAR-HITCHES-64](CHIM-SOLSTHEIM-STAR-HITCHES-64.md): Single frames of about 100 to 134 ms in the Solstheim forest frame with the star trees
- [CHIM-STAIR-PLATE-BEVELS-PER-PIECE-43](CHIM-STAIR-PLATE-BEVELS-PER-PIECE-43.md): CHIM model variants take only the mesh-wide exact-bevel flag: stair plates marked for exact standing bevels get the approximate axial hull
- [CHIM-STAIR-STEPS-SOLID-43](CHIM-STAIR-STEPS-SOLID-43.md): Three stair meshes fail the CHIM stair walk: Redoran steps start in solid (Ald-ruhn, Maar Gan), Hlaalu steps blocked (Suran), a rope bridge starts in solid (0,8)
- [CHIM-STATIC-PLACE-HOST-ERROR-35](CHIM-STATIC-PLACE-HOST-ERROR-35.md): Bad flora data at CHIM chunk activation ended the session with zone locks held; the next map then stopped the program
- [CHIM-STATICS-FALLBACK-41](CHIM-STATICS-FALLBACK-41.md): A frame map with more than 512 streamed statics crashes when its CHIM world cannot load, instead of running without its chunks
- [CHIM-STITCH-SHORELINE-36](CHIM-STITCH-SHORELINE-36.md): A CHIM area in the legacy world has no shoreline refinement: steps of up to 28 units at its border
- [CHIM-STORE-ONE-AT-A-TIME-64](CHIM-STORE-ONE-AT-A-TIME-64.md): The engine streams one CHIM store at a time, so frames of a second store cannot sit beside the first in the open world
- [CHIM-TERRAIN-GRAFT-33](CHIM-TERRAIN-GRAFT-33.md): CHIM chunk terrain is a brush entity, not part of the world tree, so it does not occlude
- [CHIM-TERRAIN-HULL-BEVELS-33](CHIM-TERRAIN-HULL-BEVELS-33.md): A standing box rests above the ground at convex CHIM terrain edges
- [CHIM-TERRAIN-RECORDS-SIZE-46](CHIM-TERRAIN-RECORDS-SIZE-46.md): CHIM terrain records were stored whole: 489.4 MB of the v0.0.46 world's frame segments
- [CHIM-TEXTURE-SPECKS-33](CHIM-TEXTURE-SPECKS-33.md): CHIM-drawn surfaces show bright single-texel specks that legacy frames do not
- [CHIM-TILT-VARIANTS-SPLIT-33](CHIM-TILT-VARIANTS-SPLIT-33.md): Tilted placements each get their own model variant: 39,103 extra model variants on the base island, breaking store-once
- [CHIM-TOWN-HEAP-ROUTED-HULL-36](CHIM-TOWN-HEAP-ROUTED-HULL-36.md): With the routed terrain hull for every chunk, Balmora and Seyda Neen rings no longer fit the CHIM zone
- [CHIM-UNIT-CACHE-RACE-33](CHIM-UNIT-CACHE-RACE-33.md): Two processes storing the same CHIM unit at once: the second rename fails
- [CHIM-UNIT-FP-SOURCE-LAYOUT-33](CHIM-UNIT-FP-SOURCE-LAYOUT-33.md): The same mesh is converted again for every source stage: CHIM mesh unit fingerprints include archive offsets and texture list positions
- [CHIM-VALIDATOR-ORDER-33](CHIM-VALIDATOR-ORDER-33.md): The CHIM validator walk depended on Python string hashing
- [CHIM-VARIANT-YAW-DUPLICATES-36](CHIM-VARIANT-YAW-DUPLICATES-36.md): One CHIM model variant is stored several times: each frame builds it at the yaw of its own first placement
- [CHIM-VIEW-FACES-33](CHIM-VIEW-FACES-33.md): Model faces dominate each Balmora view: the streamer alone does not fix frame rate
- [CHIM-VIEW-LEAF-NO-PVS-35](CHIM-VIEW-LEAF-NO-PVS-35.md): A view leaf without a visibility row draws everything, with no counter saying so
- [CHIM-WINDOW-MOUNT-CROSS-CELL-33](CHIM-WINDOW-MOUNT-CROSS-CELL-33.md): A one-cell CHIM frame stops when a window placed in it mounts on a facade placed in the next cell
- [CHIM-WORLD-AUDIT-SCALING-33](CHIM-WORLD-AUDIT-SCALING-33.md): The CHIM world audits grow much faster than the world: the heap gate took 3.6 s for 171 frames, 473 s for 331, and over an hour for 844
- [CHIM-WORLD-INDEX-FILE-LIMIT-36](CHIM-WORLD-INDEX-FILE-LIMIT-36.md): The engine refuses a CHIM world index with more than 4096 file rows; the dev3 coast world has 7,236, so every CHIM frame map fails
- [CHIM-YAW-PLAYER-BOX-TURNS-46](CHIM-YAW-PLAYER-BOX-TURNS-46.md): The player collision box turns with a yawed CHIM model (OpenMW keeps it world-aligned)
- [CHIM-ZONE-RELEASE-FLICKER-42](CHIM-ZONE-RELEASE-FLICKER-42.md): Full CHIM zone: distant buildings pop in and out while standing still, and the retry costs frames
- [CHIM-ZONE-RING-THRASH-33](CHIM-ZONE-RING-THRASH-33.md): Balmora's chunk ring does not fit the default 6 MiB CHIM zone, so the cache thrashes
- [CHIM-ZONE-TMP-NOEXEC-33](CHIM-ZONE-TMP-NOEXEC-33.md): The CHIM zone walk gate cannot load its host library when /tmp is mounted noexec
- [CHIM-ZONE-UNSATISFIABLE-EVICT-35](CHIM-ZONE-UNSATISFIABLE-EVICT-35.md): The CHIM zone evicts every unlocked block for a request no free run can hold
- [CHIMPORT-OCEAN-LAND-41](CHIMPORT-OCEAN-LAND-41.md): 98 seabed cells (land records entirely under water) are marked open ocean: CHIMport never plans them and the ocean admission refuses them
- [CHIMPORT-RETRY-LAVA-STALE-SOURCE-36](CHIMPORT-RETRY-LAVA-STALE-SOURCE-36.md): CHIMport --retry-failed cannot rerun a lava cell of the island run: its stored source stage predates the lava conversion
- [CHIMPORT-SEABED-NO-ISLAND-42](CHIMPORT-SEABED-NO-ISLAND-42.md): Seabed cells measured as empty sea lose their island in the tracker: they drop out of the published reference and the build calls them unknown
- [COMBAT-PURSUIT-SLOPE-STALL-46](COMBAT-PURSUIT-SLOPE-STALL-46.md): A pursuer stops on a walkable slope: an actor step was refused when it moved more than a stair height along the slope
- [EXPANSION-STORE-DISABLE-NOT-HIDDEN-68](EXPANSION-STORE-DISABLE-NOT-HIDDEN-68.md): In the expansions' outdoor areas a placement a script switches off stays drawn and solid: the ice covers in front of the underwater entrances to Stahlman's Gorge and the Caves of Fjalding stay in place after their quest stage
- [HULL-CHECK-RESULT-NOT-KEPT-79](HULL-CHECK-RESULT-NOT-KEPT-79.md): The check of compiled standing hulls leaves no record for the tiles of the icebergs and for rooms, so a wrong hull there is not noticed
- [IMAGE-FORMATS-CHIM-ROOMS-48](IMAGE-FORMATS-CHIM-ROOMS-48.md): The payload preflight stops a CHIM rooms build: the image step does not know the room store and room record formats
- [IMAGE-FRAME-HEAP-LAYER-STORES-UNCHECKED-68](IMAGE-FRAME-HEAP-LAYER-STORES-UNCHECKED-68.md): The image step's per-map memory check reads only the main island's frame maps: Solstheim's and Mournhold's frame maps are not checked with their store index and the other memory users at 32 MB
- [IMAGE-ROOM-MAPS-ENGINE-REFUSED-48](IMAGE-ROOM-MAPS-ENGINE-REFUSED-48.md): Every CHIM room is refused at its door and the game hangs on Loading: the engine accepts a .chim map only with a CHIM frame key
- [IMAGE-ROOM-MAPS-FINGERPRINT-48](IMAGE-ROOM-MAPS-FINGERPRINT-48.md): A CHIM rooms build stops at the content fingerprint: it requires maps/<room>.bsp after the room became maps/<room>.chim
- [IMAGE-ROOM-MAPS-LATE-PASSES-48](IMAGE-ROOM-MAPS-LATE-PASSES-48.md): Image checks after the CHIM rooms install skip CHIM rooms: entity tracker 47 cells against 52, dressing 81 pieces against 99, actor contact 0 placements against 93
- [IMAGE-ROOM-MAPS-OPTIMIZER-RECEIPT-48](IMAGE-ROOM-MAPS-OPTIMIZER-RECEIPT-48.md): A CHIM rooms build stops at the map optimizer check: the room maps are staged but not in the optimizer receipt
- [IMAGE-ROOM-MAPS-SKIP-PASSES-48](IMAGE-ROOM-MAPS-SKIP-PASSES-48.md): CHIM rooms were installed before the image passes that write a room worldspawn, so CHIM room maps would miss interior sky, hand metadata and cell numbers
- [MOURNHOLD-PLATFORM-INVISIBLE-WALL-79](MOURNHOLD-PLATFORM-INVISIBLE-WALL-79.md): An invisible wall stands across a platform in Mournhold's Godsreach: one piece of the model's collision has no top
- [OCEAN-APRON-EXPANSION-HEIGHTLESS-68](OCEAN-APRON-EXPANSION-HEIGHTLESS-68.md): The world build stops on an expansion land record without heights next to the open sea
- [OUTDOOR-DISABLE-NOT-HIDDEN-68](OUTDOOR-DISABLE-NOT-HIDDEN-68.md): Outdoors, a placement a script switches off stays drawn and solid unless it is a carriable light
- [SEYDA-WORLD-VANISH-FALL-33](SEYDA-WORLD-VANISH-FALL-33.md): In Seyda Neen the land and buildings vanish and the player falls through the ground near the silt strider and the bridge, while the console repeats that the CHIM frame world was repacked full
- [SURFACE-CACHE-TOO-SMALL-SHIP-79](SURFACE-CACHE-TOO-SMALL-SHIP-79.md): The prison ship's surfaces are painted again in every frame because the view needs slightly more than the surface cache
- [WORLD-REGION-NAMES-VF-ONLY-64](WORLD-REGION-NAMES-VF-ONLY-64.md): The open-world region directory accepts only Vvardenfell region names
- [WORLDMAP-ONE-ISLAND-64](WORLDMAP-ONE-ISLAND-64.md): The in-game world map covers Vvardenfell only

Related bugs in other categories:

- [CREATURE-BAKE-NIF-UNSUPPORTED-47](CREATURE-BAKE-NIF-UNSUPPORTED-47.md): The creature bake refuses 14 of the 39 creature meshes the outdoor world can show, the cliff racer, the rat, the guar and the nix-hound among them
- [OUTDOOR-CREATURES-HOME-CELL-67](OUTDOOR-CREATURES-HOME-CELL-67.md): The cell the player arrives in has none of its levelled creatures: the window's home frame never joins the actor table
- [OUTDOOR-CREATURES-REGRESSION-66](OUTDOOR-CREATURES-REGRESSION-66.md): Regression: no outdoor creatures spawn, no mudcrabs or slaughterfish, though earlier versions had them

<!-- END GENERATED CATEGORY -->
