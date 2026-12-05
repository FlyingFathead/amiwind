# AmiWind v0.0.72-dev3 (in development)

_Last updated with AmiWind v0.0.72-dev3 (4 December 2026)._

Development snapshot, 4 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.71: The Wolf Is Loose](RELEASE-v0.0.71.md); previous snapshot: [v0.0.72-dev2](RELEASE-v0.0.72-dev2.md).

The third snapshot of v0.0.72 (title to come). The first-person arms and the carried weapon now stay drawn through every
map change; the dock guard's door line in the opening repeats again, and a speaker turns to face the player while
speaking; Sotha Sil's hot oil pools are drawn as drifting, rippled layers; and the Imperial Prison Ship's hold carries
its small decorations. The builder gains a gallery that shows an actor's model of each reduction method side by side,
and a check of every actor model's outer hull. This snapshot is also for comparing those reduction methods on real
people: its image is built with the actor methods 5 and 6 and the outer hull check in warn mode, and the methods are
looked at in the gallery (`dbg npcgallery`, method keys 1 to 9). Its emulator presets,
`AmiWind-v0.0.72-dev3-FS-UAE.fs-uae` and `AmiWind-v0.0.72-dev3-WinUAE.uae`, both start with 32 MB of Fast RAM, which
the game needs. Each change below is fixed in the source and covered by tests and the gates of its commits; none of it
has been seen in a played game on this snapshot's image yet, and the checklist lists what to look at.

## New since v0.0.72-dev2

### The first-person arms through map changes

- **The first-person arms and the carried weapon are kept through every map change.** A new map hands every model slot
  back to the model table, and the arms' parts kept their slots through it without claiming them again. Once a session
  had loaded as many models as the table's static part holds, a later model took an arm part's slot, and first person
  drew that model in the arms' place, with the weapon on it, until a race change put the arms together again. The
  arms now claim their slots again by name right after the flush, every frame that draws them checks each part's slot by
  name first, and a part found gone is put together again by name. The arms are put together anew only when the race,
  the form or what is worn changes, never by a map change or a change of view
  (VIEW-FIRST-PERSON-OWN-BODY-SHOWN-72; [the arms through map changes](../../THIRD_PERSON.md)).

### The opening

- **The dock guard's door line repeats again.** Since the guard's fixed walk he always reaches his post left of the
  office door, 45 to 48 units from the door's front, beyond the 37.5-unit reach of his repeat line, so a player at the
  door no longer heard it. While he stands at his post the reach now also counts from the point by the door where the
  original measures it (DOCK-GUARD-DOOR-LINE-NOT-REPEATED-72;
  [the opening sequence](../../OPENING_SEQUENCE.md)).
- **A speaker turns to face the player while speaking,** at the original's turning speed, not only when the line
  starts: a player who moved during a line saw the deck guard talk to the place he had left. A walking speaker keeps
  the walk's facing, the dock guard at his post keeps his slow turn, and a script's spoken line gives a standing
  speaker the same turn for the line's length
  ([NPC-CONVERSATION-FACING-23](../../bugs/NPC-CONVERSATION-FACING-23.md)).

### Hot oil

- **Sotha Sil's hot oil pools are drawn as drifting, rippled layers.** A pool showed one baked picture under the
  engine's ripple. The image now carries a table of the original's glowing oil layer and the dark crust plates over it,
  each at its own colour, lit by the room's light and drifting at its own speed over a 48-second loop, and the engine
  draws a pool's surface from those layers, still rippling through the water warp. The setting `aw_oil` is on by
  default; `dbg oil 0` draws the baked texture as before. The table is tried in a build's first minute, so a pool mesh
  the engine cannot compose stops a build before any stage
  (OIL-POOL-SURFACE-LOOK-72; [the lava and oil page](../../LAVA.md)).

### The world parity sweep

- **The Imperial Prison Ship's hold carries its 79 small decorations:** 25 hooks, 24 hanging baskets, 19 ropes, 7 bones
  and 4 skulls that the interior converter left out. The hold is one map with one heap budget; measured on the
  v0.0.72-dev1 inputs its estimated heap grows from about 9.1 MB to about 10.9 MB of the 11 MB budget, and the image's
  map heap audit checks it. The option `--room-fine-dressing` reaches it as it reaches the rooms: `budget` and `carried`
  carry the pieces, `deferred` builds the hold as before, byte for byte
  ([PRISON-SHIP-DRESSING-LEFT-OUT-69](../../bugs/PRISON-SHIP-DRESSING-LEFT-OUT-69.md);
  [the ship's interior](../../SHIP_INTERIOR.md)).
- **The world object count reads the engine's smoke and glow tables.** The count read neither table, so outdoor steam
  and chimney smoke emitters and the plumes of the glow table were counted as missing. On the v0.0.72-dev1 build it now
  counts 330 more placed objects in the build and 6,378 missing, with 134 in the build that are not usable while the
  glow setting is off (CENSUS-EFFECT-TABLES-MISSED-72; [world object parity](../../performance/WORLD_PARITY.md)).

### The seam methods, compared on real people

- **The NPC gallery shows an actor's model of each reduction method.** `dbg npcgallery method N`, or the keys 1 to 9 in
  the gallery, loads the actor in the model that reduction method N baked, with its animation layout and tags, and the
  panel names the method drawn with its triangle and vertex counts. A method the image has no copy of shows the image's
  own model and says so on the panel. The method stays chosen from actor to actor until the gallery is left
  (MESH-SEAM-METHOD-62; [the console commands](../../AMIWIND_CONSOLE_COMMANDS.md)).
- **Test builds can bake the methods side by side.** The builder option `--actor-methods N[,N...]` adds a stage after the
  actor library that bakes the models named by `--actor-methods-models` again with each method, method 1 included and
  without the unit cache, so the methods are compared bake for bake; the image installs that stage's output as the
  actor library. The models are the listed set (the guar family, the Alit, the ash vampires' mesh, the cliff racer,
  Fargoth, Nedhelas and Jiub), all of them, or the ones named. Without the option there is no such stage and no other
  stage changes. It is for test builds only
  ([the model reduction page](../../MODEL_REDUCTION.md)).
- **An outer hull check of every actor model.** After each stage that makes actor models, and on a stage's stored
  output, every model that differs from its row in the outer hull baseline is measured, and one that fails the check and
  is worse than its row (new open edges, less hull, a thinner girth, more lost pieces) stops the build, listed with
  its numbers. The option `--actor-hull-stop` sets the mode: `ratchet` (the default), `fail` or `warn`; the option
  `--mesh-seam-stop` sets the bake's own seam check. Neither changes a stage's key. A reduction that welds an actor
  as one closed surface and weighs each face by the size of the bone that moves it replaces a model only when the
  result passes the check.
- **What this snapshot is for.** The image is built with the actor methods 5 and 6 and the outer hull check in warn
  mode, so the methods can be looked at on real people, in the gallery, before one is chosen for the game. The gallery's
  results are not in these notes yet.

### Builder changes

- The options `--actor-hull-stop`, `--mesh-seam-stop`, `--actor-methods` and `--actor-methods-models` are recorded in
  the option history, dated 0.0.72-dev3, with their defaults.
- The hot oil table is one of the image step's checks, and the first-minute check of it (above).
- The release listing test's own checkout of the repository ignores the repository variables of whoever runs it, so a
  caller that had set them no longer has its own repository re-initialised by the test
  (TEST-FIXTURE-GIT-ENV-LEAK-72).
- This version's emulator presets and the Toolkit's own version line follow the version.
- The actor reduction methods count in the unit key of a person's appearance, a creature model or a room resident only
  when that model uses a method other than method 1, the default. Before, adding the methods re-keyed 530 appearances,
  95 of 96 creature models and 2,324 residents, although the default bake writes the same bytes; a build now reuses
  them, and the earlier keys are found through the cache's legacy rows (BUILD-UNIT-KEYS-REACH-64,
  BUILD-ROOM-ACTOR-REKEY-67; docs/BUILD_CACHE.md).
- The bug register and the scripted actors page (the end of the main quest, checked against the game data) are brought
  up to date in this snapshot's source hand-over.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.72-dev2](RELEASE-v0.0.72-dev2.md#in-game-checklist-for-this-snapshot) stands, with the
[checklist of v0.0.72-dev1](RELEASE-v0.0.72-dev1.md#in-game-checklist-for-this-snapshot) and those of earlier snapshots.
Switch on the developer commands first (`developer 1`). Nothing in this list has been seen in play on this snapshot's
image:

- **The first-person arms after several door trips.** Enter and leave a dozen or more interiors by their doors, in one
  session, with a weapon readied and a robe or a gauntlet worn: the arms and the weapon stay as they were after every
  trip. Leave a barrow by its door and look again. Report an arm piece or a map's model that appears fixed on the screen.
- **The dock guard and the speakers.** In a new game, stand at the dock guard's office door: his door line repeats when
  you stand in front of it. While any speaker of the opening talks, walk round him: he turns to face you for the whole
  line.
- **A hot oil pool.** In Sotha Sil's Expanse, in the Dome of Udok (19 pools) or the Central Gearworks (one): the glowing oil and the dark crust plates drift at their own speeds and the surface ripples. `dbg oil 0` shows the
  baked picture and `dbg oil 1` the layers again.
- **The prison ship's hold.** `dbg tp prisonship`: the hooks, baskets, ropes, bones and skulls of the hold stand where
  the original places them; report a map that stutters or shows the memory warning box.
- **The seam gallery.** `dbg npcgallery`, then keys 1 to 9 or `dbg npcgallery method N` on a few actors (the guar,
  Fargoth, Nedhelas, Jiub, the Alit): look at the seams, the joints and the hands of each method, and note which
  method looks best and which models show a hole, a spike or a thin limb. Methods without a copy say so on the panel.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The [Known list of v0.0.72-dev2](RELEASE-v0.0.72-dev2.md#known-in-this-build) and the lists it names stand, except
what is fixed above (the prison ship's hold now carries its small decorations). Still open from them, among others:

- **Mournhold's districts give no light from their lamps, lanterns and light sources**
  ([DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72](../../bugs/DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72.md)).
- **A waterfall, mist, bubble, particle or lava vent effect that no table of the build carries is not drawn**
  ([EFFECT-ACTIVATORS-NOT-DRAWN-72](../../bugs/EFFECT-ACTIVATORS-NOT-DRAWN-72.md)).
- Every other open entry is in the [bug tracker](../../BUGS.md).
