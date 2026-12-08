# AmiWind v0.0.72-dev10 (in development)

_Last updated with AmiWind v0.0.72-dev10 (8 December 2026)._

Development snapshot, 8 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.71: The Wolf Is Loose](RELEASE-v0.0.71.md); previous snapshot: [v0.0.72-dev9](RELEASE-v0.0.72-dev9.md).

The tenth snapshot of v0.0.72 (title to come). It is the ninth snapshot's game with two changes to the effects: the
sparks of the lava river steam get effect rows, and the rows that throw their particles all round (the lava sparks,
the river steam's sparks and the Sotha Sil lights' sparks) are chosen apart from the steam, smoke and mist, so these
keep their places and sprites. In the ninth snapshot the sparks could take them: a replay of how the engine picks the
effect rows of a frame found the steam of the Dome of Serlyn without a sprite in about two views of five. The bug
register is brought up to date. The people's and creatures' models are those of v0.0.72-dev8. Its emulator presets,
`AmiWind-v0.0.72-dev10-FS-UAE.fs-uae` and `AmiWind-v0.0.72-dev10-WinUAE.uae`, both start with 32 MB of Fast RAM, which
the game needs. Each change below is fixed in the source and covered by tests and the gates of its commits. No
v0.0.72-dev10 image existed when these notes were written; what a scripted session counted on a test build of the
ninth snapshot with these changes is named at the change. The checklist lists what to look at.

## New since v0.0.72-dev9

### Effects

- **The lava river steam's sparks get their rows.** The lava river steam's model has six particle systems: three are
  its steam, drawn already (outdoors by the smoke table, in rooms by the steam rows), and three throw sparks, which
  nothing drew. Each of the three is now a sparkle design of its own, made from that system as the original moves it
  (thrown 72 and 84 degrees off straight down and 88 off straight up, with no wind), its dots drawn as glints like the
  lava sparks'. Every placement gets one row at each of its spark emitters: 27 rows at the 9 placements outdoors (cell
  6,21 at the Mzuleft ruin, and cells 7,21, 9,2 and 10,2) and 33 rows at the 11 placements in six rooms (Tel Uvirith,
  Tower Dungeon; Ashunartes, Shrine; Forgotten Vaults of Anudnabia, Forge of Hilbongard; Sur Egg Mine; Akulakhan's
  Chamber; Sotha Sil, Central Gearworks). No other row is added or lost. The two effect files grow by 120 bytes and the
  outdoor placement file by 702 bytes, measured in the bake
  ([LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72](../../bugs/LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72.md)).
- **The thrown particles no longer take the places and sprites of the steam, smoke and mist.** A row whose design
  throws its particles all round emits 16 particles. Chosen among the 16 nearest rows of a frame, such rows took the
  places and the frame's 64 sprites of the steam, smoke and mist drawn before them. Replaying the engine's choice of
  rows: on the v0.0.72-dev9 build the steam of the Dome of Serlyn had no sprite in 38.7 % of its views, its four lamp
  spark rows taking them (a regression of v0.0.72-dev9, found by the replay, not seen in play), and with the lava river
  steam's sparks added, a steam row of Akulakhan's Chamber was left out in 47.7 % of its views. Now the thrown rows are
  chosen apart (`aw_efx_apart 1`, the default): the 4 nearest in view emit into 64 sprites of their own under a budget
  of their own, and every other row is chosen, emits and is budgeted exactly as in a view without thrown rows; both are
  drawn together, far to near. `aw_efx_apart 0` keeps the one choice of before, and `dbg atmos status` prints a line
  for the thrown rows. Over 4,165,248 views of the rooms and outdoor cells of the v0.0.72-dev8 and v0.0.72-dev9 builds
  and of a test build with the river steam's sparks, the replay gives 0 rows pushed out of the 16 and 0 rows that are
  not thrown with fewer sprites, and no spark row of the v0.0.72-dev9 data loses a sprite. In outdoor cells 8,1 and
  9,1 the lava sparks lose 7,827 row-views, at 1,496 to 2,048 units, to the nearer sparks of the river steam, as they
  would under the rule of before. The test of the rule fails on the rule of before in every run. The engine holds
  5,760 bytes more ([OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72](../../bugs/OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72.md);
  [the world effects checklist](../../WORLD_EFFECTS.md)).
- **Counted in a scripted session** at 32 MB of Fast RAM, on a test build of the ninth snapshot with both changes,
  against the v0.0.72-dev9 image at the same stations: at every station the rows that are not thrown emit as many as on
  v0.0.72-dev9 (Akulakhan's Chamber 16, 14 and 8 at its three stations; Tel Uvirith's Tower Dungeon, the Ashunartes
  shrine and the Central Gearworks the same), with at most 4 thrown rows a frame on top. The effect drawing took 118
  microseconds a frame at a station of the Dome of Serlyn against 90 on v0.0.72-dev9, and Akulakhan's Chamber ran at
  41.9 frames a second against 40.8. That session counted the rows and timed the drawing; no check of the sparks' look
  against the original's is recorded.

### Builder changes

- **What a build of this snapshot rebuilds.** Against the v0.0.72-dev9 build, measured from the stage keys without a
  build: three of 55 stages rebuild. The engine and the image rebuild, as in every build (the image writes the effect
  table with the three new designs and the outdoor effect rows), and the CHIM interiors for the room rows of the lava
  river steam's sparks, whose code now reads the model's particle systems; no stage of the creature and NPC models,
  the residents, the item models, the terrain, the towns or the world interface re-keys.
- This version's emulator presets and the Toolkit's own version line follow the version.

### Documentation

- **The bug register is brought up to date** with the entries and steps of 8 December written after the v0.0.72-dev9
  notes. Closed after their checks in play: a book or scroll read from the inventory asks its script first, seen on
  the v0.0.72-dev9 image (the sealed Treasury Report asks to break its seal before the reader opens)
  ([BOOK-USE-SKIPS-SCRIPT-70](../../bugs/BOOK-USE-SKIPS-SCRIPT-70.md)), and, from the whole ending played through in a
  scripted run on the v0.0.72-dev8 image, the Heart Ring taken through the turned spherical doors, Wraithguard's state
  kept after changes of area and the console's item count of Keening
  ([FIRST-KILL-SPHERES-STILL-BLOCK-72](../../bugs/FIRST-KILL-SPHERES-STILL-BLOCK-72.md);
  [ITEM-SCRIPT-RUNS-TWICE-72](../../bugs/ITEM-SCRIPT-RUNS-TWICE-72.md);
  [CONSOLE-GETITEMCOUNT-UNNAMED-ITEM-66](../../bugs/CONSOLE-GETITEMCOUNT-UNNAMED-ITEM-66.md)). The outdoor bubbles and
  sparks entry is reopened as the regression above, with the fixed-in-source steps of this snapshot's two changes. The
  shipped step of every fix the v0.0.72-dev9 build carries is recorded (15 entries); a shipped step is not a
  confirmation in play.
  New entries: every book, note, letter and scroll opens in one plain reader instead of the original's scroll and book
  windows; the test state names the window under a message box instead of the box; a scheduler test that failed once
  on a busy machine; and two on the model checks (the identity calibration rounds the unreduced source on its own
  grid, and a failure is called limited by the encoding however far below the identity it lies). The model checks'
  entries also record steps of a branch this snapshot does not carry; none of them changes this snapshot's models or
  checks. Sightings, among them: pictures in books still shown as a marker line, the image step's underused cores, the
  Bloodmoon levelled creature points left unplaced, the slow first load of Akulakhan's Chamber, and a test of the
  build's scheduler failing again under load. The list is the [bug tracker](../../BUGS.md).
- **The script features are measured against the v0.0.72-dev9 image:** 1,066 of the original game's 1,074 scripts
  run, as before ([the script features](../../MWSCRIPT_FEATURES.md)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.72-dev9](RELEASE-v0.0.72-dev9.md#in-game-checklist-for-this-snapshot) and the checklists it
names stand. Switch on the developer commands first (`developer 1`). Nothing in this list has been seen in play on this
snapshot's image, because no image of it existed when the notes were written:

- **The lava river steam's sparks.** At a lava river steam, outdoors (cells 9,2 and 10,2, or cell 6,21 at the Mzuleft
  ruin) and in Akulakhan's Chamber, the Central Gearworks or Tel Uvirith's Tower Dungeon: sparks are thrown from it
  as in the original, beside its steam, and nothing near it is slower than before.
- **The steam keeps its sprites.** In the Dome of Serlyn and in Akulakhan's Chamber, look at the steam with the sparks
  in view, from near and far: the steam does not vanish while the sparks are drawn. `dbg atmos status` prints the
  rows emitting and the thrown rows' line; `aw_efx_apart 0` shows the one choice of before for a comparison.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The [Known list of v0.0.72-dev9](RELEASE-v0.0.72-dev9.md#known-in-this-build) and the lists it names stand, except
what is fixed above. Still open from them and new, among others:

- **The creature and NPC models are not repaired yet, and their outer measurements are not enforced.** This snapshot
  changes no reduction, no geometry check and no stop of the bake: the people's and creatures' models and the checks
  are those of v0.0.72-dev8 ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)), and the
  actor mesh issue is unresolved ([MESH-REDUCTION-SEAMS-62](../../bugs/MESH-REDUCTION-SEAMS-62.md)). Two new entries
  name faults of the model checks themselves
  ([VERDICT-IDENTITY-OWN-POSE-BOX-72](../../bugs/VERDICT-IDENTITY-OWN-POSE-BOX-72.md);
  [VERDICT-LIMITED-IGNORES-MAGNITUDE-72](../../bugs/VERDICT-LIMITED-IGNORES-MAGNITUDE-72.md)).
- **A flat dark panel stands beside an Imperial woman's ear** in a close view of her face in the model gallery
  ([NPC-FLAT-PANEL-BESIDE-HEAD-72](../../bugs/NPC-FLAT-PANEL-BESIDE-HEAD-72.md)).
- **The steam of the Dome of Serlyn and the lava river steam's sparks are not confirmed in play yet.** The rule that
  keeps the steam's sprites is shown by the replay and the test, and counted in the session above on a test build, not
  on this snapshot's image. Both entries stay open until they are seen working in play
  ([OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72](../../bugs/OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72.md);
  [LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72](../../bugs/LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72.md)). The effect drawing at the
  Dome of Serlyn took 118 microseconds a frame in that session against 90 on v0.0.72-dev9.
- **Entering Akulakhan's Chamber takes a long time.** In a test session on a v0.0.72-dev9 build the teleport into the
  chamber took one frame of 132.6 seconds, 129.3 of them waiting on reads of the room from the interiors store, with
  the emulator at about a sixth of its normal speed; a very long load is also seen in play
  ([ROOM-FIRST-LOAD-SLOW-67](../../bugs/ROOM-FIRST-LOAD-SLOW-67.md)).
- **Every book, note, letter and scroll opens in one plain one-page reader;** the original opens notes and scrolls in
  a scroll window and books in a two-page book window
  ([READER-ONE-VIEW-NO-SCROLL-WINDOW-72](../../bugs/READER-ONE-VIEW-NO-SCROLL-WINDOW-72.md)).
- **The sparks and ash of torches, sconces, braziers and fire pits are not drawn, nor their smoke indoors**
  ([TORCH-PARTICLES-NOT-DRAWN-72](../../bugs/TORCH-PARTICLES-NOT-DRAWN-72.md)).
- Every other open entry is in the [bug tracker](../../BUGS.md).
