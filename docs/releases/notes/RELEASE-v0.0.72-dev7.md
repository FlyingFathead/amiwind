# AmiWind v0.0.72-dev7 (in development)

_Last updated with AmiWind v0.0.72-dev7 (7 December 2026)._

Development snapshot, 7 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.71: The Wolf Is Loose](RELEASE-v0.0.71.md); previous snapshot: [v0.0.72-dev6](RELEASE-v0.0.72-dev6.md).

The seventh snapshot of v0.0.72 (title to come). It carries the dark red of Akulakhan's Chamber kept in that chamber
only, the first step of per-area palette sets, Akulakhan drawn from the ledge of his chamber, fixes to the end of the
main quest, faster and more reusable build steps, and a bug register that shows each entry's status and the part of the
game it belongs to. Its emulator presets, `AmiWind-v0.0.72-dev7-FS-UAE.fs-uae` and `AmiWind-v0.0.72-dev7-WinUAE.uae`,
both start with 32 MB of Fast RAM, which the game needs. Each change below is fixed in the source and covered by tests
and the gates of its commits. No v0.0.72-dev7 image existed when these notes were written, so nothing of this snapshot
was seen in the emulator on its own image; the one measurement made in the emulator, Akulakhan at the 900 floor, was made
on the v0.0.72-dev6 image with the setting changed by hand. The checklist lists what to look at.

## New since v0.0.72-dev6

### Colours and palettes

- **The dark red is Akulakhan's Chamber's only.** The red placement tint's floor (`aw_red_tint_floor`, default 70) used to
  apply in every room with a red-tinted placement; measured against the original's lit colour it drew worse than the red
  ramp alone in 54 of 207 room records. It now applies in Akulakhan's Chamber (all three of its room types) and in the
  rooms of `config/red-tint-floor-rooms.json` (none today); every other red-lit room keeps its plain red light. The red
  ramp in the shared palette stays. Measured on the v0.0.72-dev6 build's tables, the chamber's mean error stays 9.21 and
  its fog still draws (47, 3, 3), the records worse than the ramp alone went from 54 to 0, and the mean over the 207
  records is 12.63 (11.16 with the floor everywhere, 12.65 with the ramp alone). The interior fog table's rows carry the
  room's flag for this
  ([RED-TINT-FLOOR-ALL-ROOMS-72](../../bugs/RED-TINT-FLOOR-ALL-ROOMS-72.md);
  [the interior store](../../chim/INTERIOR_STORE.md); [the build profile](../../BUILD_PROFILE.md)).
- **Per-area palette sets.** The engine reads an area's palette set (the shown palette, the light table and the fog
  table) on the first frame of a map and rebuilds what is made from them. A room names its set in its interior fog row;
  an exterior area names it by a key in its map, which the image step writes. Set 0 is the shared one. Set 1 is
  Solstheim's land and sea, with the ice ramp; set 2 is Akulakhan's Chamber, with the dark red ramp and the red tint floor
  as its flag. **Both sets use the shared palette for now, so nothing looks different yet.** A switch to a set equal to
  the shared one, a switch with the setting off and a switch back give the engine's frame byte for byte, and no resident
  memory is added. `aw_palette_sets 0` turns the switching off and shows the shared set everywhere; `dbg palette set`
  prints the set showing, the one asked for, the time of the last switch and the bytes it read. An early check in the
  build's first minute reads the set list, every set's ramp files and the stores each set names. The design, with the
  measurements of what the one scene palette costs each room and the options for more, is the
  [area palette study](../../PALETTE_PER_AREA.md); the console page lists the setting and the command
  ([the console commands](../../AMIWIND_CONSOLE_COMMANDS.md)).

### Akulakhan's Chamber

- **Akulakhan is drawn from the ledge.** The chamber is a listed large room and drew only to the indoor fog distance
  (default 300) while Akulakhan stands 450 to 900 units from the arrival ledge, so he was never drawn from there. A line
  of the large rooms' list may now carry a floor after its cap, and the room draws to at least the floor and never past
  its cap; the chamber's floor is 900. The player's own indoor setting above the floor still wins, and every other room
  reads floor 0 and behaves as before. The value was measured on the v0.0.72-dev6 image from the ledge at 900, 1100, 1300
  and 1500: 900 draws his head, arms and torso with no edge or surface shortage on a full turn (46.0 to 30.1 frames a
  second on the turn, in this room only); 1100 and up ran short of edges on the turn
  ([CHAMBER-FOG-HIDES-AKULAKHAN-72](../../bugs/CHAMBER-FOG-HIDES-AKULAKHAN-72.md)).

### The end of the main quest (in source, not yet seen in play)

- **The debug start waits for the player's body.** `dbg aw nerevarine` put Sunder and the tower shield on before the
  player's body was loaded again after the race change, so both were refused; the start now waits for the body (at most
  600 ticks) before the gear goes on
  ([DBG-AW-NEREVARINE-HANDS-EMPTY-72](../../bugs/DBG-AW-NEREVARINE-HANDS-EMPTY-72.md)).
- **A gain past the script queue starts its carried script.** The start gives 29 items in one run and the queue held 8 a
  frame, so the carried scripts of Keening and Sunder never started; a gain past the queue now marks the frame, and its
  flush starts every carried item's script not already running
  ([SCRIPT-GAINS-PAST-QUEUE-LOST-72](../../bugs/SCRIPT-GAINS-PAST-QUEUE-LOST-72.md)). The scripted sessions of the end
  are corrected in the same change.
- **The way out through the turning spheres is open.** The Dwemer entrance placed round the Heart's sphere and round the
  chamber's revolving drum collides with its own plates, as the original does, instead of the filled-in pieces the
  conversion made, which stopped the player 37 units before the chamber's door and in front of the drum's middle. Measured
  through the converter's own path on the v0.0.72-dev6 rooms: the cavern walk reaches the chamber's load door, and in the
  chamber the box stands in the drum's middle, stays through the whole turn back and reaches the load door
  ([FIRST-KILL-SPHERES-STILL-BLOCK-72](../../bugs/FIRST-KILL-SPHERES-STILL-BLOCK-72.md);
  [the collision meshes](../../COLLISION_MESHES.md)).
- **The Heart of Lorkhan has its own rate, and the work taken out of the last snapshot is back.** An animation group may
  run to 255 frames (it took 64), so the Heart's table at 24 frames a second, with a 102-frame idle and a 103-frame
  death, fits the layout. The Heart's death spin, hold and sound keys and the death sparkles that v0.0.72-dev6 took out
  are applied again, and a new early check bakes every model with a table rate of its own at the start of a build, so a
  rate that cannot bake stops the build in seconds
  ([HEART-TABLE-RATE-IDLE-OVER-LAYOUT-72](../../bugs/HEART-TABLE-RATE-IDLE-OVER-LAYOUT-72.md);
  [animation](../../ANIMATION.md)).
- **The world census counts an object a room cuts into moving parts.** The collapse cuts Akulakhan and the rope bridge
  into one room placement per part; the census listed both objects as converted nowhere. It now reads each room's track
  file and counts an object whose parts the room places, and the death sparkles appear among the effect objects. The
  count on the measurements page is 30 missing of 357,692 placed
  ([CENSUS-MOVER-PARTS-MISSED-72](../../bugs/CENSUS-MOVER-PARTS-MISSED-72.md);
  [the world parity measurements](../../performance/WORLD_PARITY.md)).

### Builder changes

- **The builder's slow steps run faster and reuse more.** The guard torch section's candidates are units of their own on
  the section's workers, with the verdicts judged in the order the serial loop gave, so the section is no longer held to
  one guard per core; its time and cores on a full build are measured with this snapshot's build
  ([IMAGE-GUARD-TORCHES-SLOW-66](../../bugs/IMAGE-GUARD-TORCHES-SLOW-66.md)). The reuse check and the staging of a reused
  stage of 1,000 files or more hash in worker processes instead of threads, with every placed file still hashed and
  compared with its recorded SHA-256 before it is placed
  ([BUILD-REUSE-VERIFY-UNDER-CORES-72](../../bugs/BUILD-REUSE-VERIFY-UNDER-CORES-72.md)). The outer-hull verdicts written
  while other stages run are private to the run, so a stage running beside them is still recorded as reusable
  ([BUILD-PLAYER-VIEW-OUTER-HULL-UNDECLARED-72](../../bugs/BUILD-PLAYER-VIEW-OUTER-HULL-UNDECLARED-72.md)).
- **The actor library starts sooner and fails sooner.** On a build that reuses the towns, the actor library waited for
  world stages that only replay cached work. It now starts once the census has passed, on checked copies of the reused
  towns' resident lists, and each town's real list is compared before its result is kept. In this snapshot's build plan
  it starts at 125 s instead of 1,724 s, so a creature that fails its checks stops the build about 8 minutes in instead of
  about 35 ([BUILD-ACTOR-LIBRARY-WAITS-REUSED-TOWNS-72](../../bugs/BUILD-ACTOR-LIBRARY-WAITS-REUSED-TOWNS-72.md)).
- **The actor library's two pools no longer lose a file between them.** They wrote their worker share through one
  temporary file name, and a write could find its file gone; the stage now closes the share under the writers' lock
  ([BUILD-ACTOR-LIBRARY-SHARE-RACE-67](../../bugs/BUILD-ACTOR-LIBRARY-SHARE-RACE-67.md)).
- **The first-minute memory check counts current measurements.** It took the largest figure a build folder had ever
  measured, so the outdoor world stage still read about 25 GiB after its memory fix and asked for a low-memory mode. It
  now counts only a folder's newest measurements taken after the shipped figures, by the resource plan's own rule, and
  names the older ones as not counted. On the same build folder, at 48 GiB and 24 workers, the check now reads OK with
  37.1 GiB needed, where it asked for about 59.6 GiB before
  ([BUILD-MEMNEED-STALE-HISTORY-72](../../bugs/BUILD-MEMNEED-STALE-HISTORY-72.md)).
- **The pack guar's outer-hull row is the one of the model it ships.** Its recorded row still described the model before
  the 5 December change of its reduction method, so the outer-hull check stopped the build on it. The row now holds what
  the shipped model measures: open edges 241 to 0, hull coverage 0.70 to 0.84, thinnest part 0.0 to 0.62, problems 4 to
  3, lost pieces 2 to 5. Every other model keeps its row. The pack guar still fails the outer-hull check
  ([ACTOR-MODELS-WORSE-THAN-V067-72](../../bugs/ACTOR-MODELS-WORSE-THAN-V067-72.md)).
- **The large rooms' list takes a floor,** and the builder's check accepts it (see Akulakhan's Chamber above).
- This version's emulator presets and the Toolkit's own version line follow the version.

### Documentation

- **The bug register shows each entry's status and since when.** Every report page opens with its status, when it was last
  checked and the reason, from typed filed, closed and reopened records; a reopening keeps the version and commit window
  in which the fault was closed and seen again. Listing a new report page changes one line of the release file list, as
  it should
  ([REGISTER-LIST-PAGES-REINDENT-72](../../bugs/REGISTER-LIST-PAGES-REINDENT-72.md)).
- **Every entry names the part of the game it belongs to.** An entry carries one key of the road to a feature-complete
  game: a feature, a part of one, or an outside part such as the tooling or the builder. A counted world row reads partial
  while an open fault names it, and returns to playing as the original when the fault closes; the road's first line keeps
  the claim that every space is in the game while every counted space is
  ([ROADMAP-HEADLINE-SPACES-DROPPED-ON-FAULT-72](../../bugs/ROADMAP-HEADLINE-SPACES-DROPPED-ON-FAULT-72.md);
  [the roadmap](../../ROADMAP.md)).
- **The bug register is brought up to date** with the entries and steps of 5 to 7 December. Among the new entries of
  the end of the main quest: the walk through the spheres, the census of the moving parts, the debug start's gear and the
  script queue (named above), the Heart's rate, and the red floor. These pages describe each fault with its status; the
  list is the [bug tracker](../../BUGS.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.72-dev6](RELEASE-v0.0.72-dev6.md#in-game-checklist-for-this-snapshot) and the checklists it names
stand. Switch on the developer commands first (`developer 1`). Nothing in this list has been seen in play on this
snapshot's image, because no image of it existed when the notes were written:

- **The red chamber and the other red rooms.** In Akulakhan's Chamber, look at the walls and the floor near and far, with
  and without a torch: they keep their dark red and do not turn brown. In a few other red-lit rooms (Vivec's Arena
  Storage is the one where the floor was slightly worse before) the red is the plain red light with the red ramp.
  `aw_red_tint_floor 0` shows the plain table in the chamber too.
- **The palette sets.** Enter Solstheim's land or sea and Akulakhan's Chamber: nothing should look different from
  v0.0.72-dev6, because both sets use the shared palette. Run `dbg palette set` there: it names the set showing (1 on
  Solstheim, 2 in the chamber) and the time and bytes of the last switch. With `aw_palette_sets 0` it reports the shared
  set everywhere. Report a colour that jumps at a map change, a longer map change, or a wrong set.
- **Akulakhan from the ledge.** Arrive in Akulakhan's Chamber and look across: his head, arms and torso are drawn from the
  ledge, and a turn on the spot does not stall. Other rooms draw as before. The chamber's frame rate on a turn was measured
  at 46.0 to 30.1 frames a second on the v0.0.72-dev6 image with the 900 floor set by hand; report a lower figure.
- **The debug start.** Run `dbg aw nerevarine`: the player ends in the gear that goes with the character, with Sunder and
  the shield in the hands, and the carried scripts of Keening and Sunder run.
- **The way out through the spheres.** From the Heart's cavern, walk to the Dwemer entrance and through it to the
  chamber's door; in the chamber, walk into the middle of the revolving drum, stay while it turns back, and walk out to
  the door. Report a place where the player is stopped on air.
- **The Heart of Lorkhan and the sparkles.** Kill Dagoth Ur's first form: the death sparkles play. Strike the Heart down:
  its death spin turns the right way, holds and sounds. Look at the Heart at rest: its idle at its new rate.
- **The collapse.** The collapse of the chamber is as in v0.0.72-dev6's checklist and has not been seen in play:
  [ENDGAME-CHAMBER-COLLAPSE-63](../../bugs/ENDGAME-CHAMBER-COLLAPSE-63.md) is still unresolved.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The [Known list of v0.0.72-dev6](RELEASE-v0.0.72-dev6.md#known-in-this-build) and the lists it names stand, except what is
fixed above. Still open from them, among others:

- **The creature and NPC models are not repaired yet, and their outer measurements are not enforced.** The check of a
  reduced model's outer measurements against the original fails most reduced models (102 of the 106 measured in this
  snapshot's build), and that work is open. The builder stops on a model in two cases only: the cliff racer's whole-model
  check, and a model that measures worse than its recorded outer-hull row. The bake's seam stop and the character body
  check report without stopping the build
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
- **Only the player gets the original's jump and fall.** People, creatures and dropped items still fall at the earlier
  speed ([PHYSICS-GRAVITY-SCALE-36](../../bugs/PHYSICS-GRAVITY-SCALE-36.md)).
- **The palette sets change no colour yet.** Both sets use the shared palette; the next steps of the
  [study](../../PALETTE_PER_AREA.md) give the sets palettes of their own.
- **The collapse of the Heart chamber is unresolved** until it is seen in play.
- **Four systems are marked partial** in the roadmap: the exterior world, movement, day and night, and music.
- **Mournhold's districts give no light from their lamps, lanterns and light sources**
  ([DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72](../../bugs/DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72.md)).
- Every other open entry is in the [bug tracker](../../BUGS.md).
