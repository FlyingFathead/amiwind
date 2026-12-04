# AmiWind v0.0.72-dev2 (in development)

_Last updated with AmiWind v0.0.72-dev2 (4 December 2026)._

Development snapshot, 4 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.71: The Wolf Is Loose](RELEASE-v0.0.71.md); previous snapshot: [v0.0.72-dev1](RELEASE-v0.0.72-dev1.md).

The second snapshot of v0.0.72 (title to come). It brings back what the build left out of the game's places: the rooms
carry their small decorations again, within each room's own memory budget, Uvirith's Grave carries every stage of the
Telvanni stronghold the player raises there, and the count of every placed object now says which light bake lights each
placed light. A looted body now loses what was taken from it, every window of the game holds the world behind it, and
the officer's questions of character creation are in this snapshot's image. Its emulator presets,
`AmiWind-v0.0.72-dev2-FS-UAE.fs-uae` and `AmiWind-v0.0.72-dev2-WinUAE.uae`, both start with 32 MB of Fast RAM, which
the game needs. Each change below is fixed in the source and covered by tests and the gates of its commits; none of it
has been seen in a played game on this snapshot's image yet, except two things checked in play on the v0.0.72-dev1
image (lava and god mode, under Confirmed in play), and the checklist lists what to look at.

## New since v0.0.72-dev1

### The rooms carry their small decorations

- **Bones, skulls, ribs, stakes, ropes, hooks and hanging baskets are back in the rooms.** The room converter left
  them out of every room: 5,224 placed in 491 rooms of the three game files. The rooms stage now carries them back
  within each room's own budget: each room takes its cheapest decorations first, as many as keep it in its Fast RAM
  class with room to spare for its map. Measured on every room of the whole world, all 5,224 fit and no room changes its
  class: they add 92 models (1.1 MB) to the room store, a room gains 57 KB in the middle and 368 KB at the most, and the
  rooms stage takes about 45 seconds more when its units are cached. The image's last checks measure every room again,
  and a room whose class moved stops the build, named. The builder option `--room-fine-dressing` chooses the method:
  `budget` (the default), `carried` (every one, even where a room would then need more memory) or `deferred` (none, the
  rooms as before, byte for byte)
  ([the rooms' fine dressing](../../chim/INTERIOR_STORE.md#the-rooms-fine-dressing-v0072)).
- The Imperial Prison Ship, the opening's own room, is made by another stage and keeps its small decorations out for now
  ([PRISON-SHIP-DRESSING-LEFT-OUT-69](../../bugs/PRISON-SHIP-DRESSING-LEFT-OUT-69.md)).

### Uvirith's Grave: every stage of the stronghold

- **The Telvanni stronghold the player raises at Uvirith's Grave can grow stage by stage.** The builder fixed the
  stronghold at its finished stage for the conversion, and so left out the 33 parts that the stage scripts hide at that
  stage: no earlier stage could ever appear. Now every part of every stage is carried, and its own script shows and
  hides it as the stronghold grows, as in the original
  ([UVIRITH-STRONGHOLD-PARTS-NOT-CARRIED-72](../../bugs/UVIRITH-STRONGHOLD-PARTS-NOT-CARRIED-72.md)). The plant count of
  every build no longer allows the stronghold's pods and mushrooms as a known gap, so a build that leaves one out names
  it.

### Seyda Neen's lights and dressing

- **Seyda Neen's lanterns, signs and smaller pieces are back.** The town's scene took only its statics, doors and named
  groups, so its 12 lights and 37 activators were drawn by nothing: the travel lanterns, the lighthouse fire, the road
  and inn signs, the lookout's chime, the wreck pieces and three chimney smokes. The town's 8 lantern hooks and 8 dock
  ropes were dropped by a rule every other town keeps them under. All of them are in the town again, each one declared
  and checked against the original's placements
  ([SEYDA-LANTERNS-MISSING-31](../../bugs/SEYDA-LANTERNS-MISSING-31.md)).

### What the build carries, object by object

- **Every placed object is counted against the build.** Since v0.0.72-dev1 the builder counts, after every full build,
  every object the three game files place, of every kind, against the tables the build carries it by, with a reason for
  each one left out. A report, it never fails a build. The count itself was corrected three times on the whole-world
  v0.0.72-dev1 build, and now reads 357,692 placed, 347,065 in the build, 3,919 with nothing to draw in the original
  either, 6,708 missing, the largest class the rooms' small decorations above
  ([world object parity](../../performance/WORLD_PARITY.md)). The corrections:
  - the 349 outdoor lava pools were listed as missing, though the world builder carves every one into the ground of the
    frames it reaches as lava liquid; the count now reads that route, and they are all in the build
    ([CENSUS-LAVA-ROUTE-MISSED-72](../../bugs/CENSUS-LAVA-ROUTE-MISSED-72.md));
  - Sotha Sil's 20 hot oil pools are counted as molten liquid, as the builder draws them;
  - the container count opens what a key, a lockpick or the Open spell opens, and counts Mournhold's districts as
    outdoors: 39,052 of 39,053 containers placed in the game open
    ([CENSUS-LOCKED-STALE-REASON-72](../../bugs/CENSUS-LOCKED-STALE-REASON-72.md),
    [CENSUS-DISTRICT-CONTAINERS-AS-ROOMS-67](../../bugs/CENSUS-DISTRICT-CONTAINERS-AS-ROOMS-67.md);
    [the containers](../../performance/CONTAINERS.md));
  - traps, locks, keys, owners and scripts are checked as well: every trap, lock and key is carried, and every script is
    compiled and attached or carried by the engine's own code. The gaps it names stay open: the faction rank that
    1,919 containers, items and lights ask reaches no table, and the global variable that frees 2 owned containers and
    13 locked rent-room doors reaches no table.
- **Every placed light is matched with the light bake that lights with it,** its room's light bake or the light table
  the game uses outdoors. Of the 5,127 light sources with no model of their own, 5,107 are lit by a bake; of the 20 that
  are not, 5 are in the Addamasartus cave, whose room is baked with its ambient light only, 12 are darkening lights
  outdoors, which the light table cannot carry, and 3 are in Mournhold's districts, whose 80 lights are in no light
  table ([LIGHT-SOURCES-NO-MODEL-NOT-CARRIED-72](../../bugs/LIGHT-SOURCES-NO-MODEL-NOT-CARRIED-72.md); see Known).

### People's bodies

- **A looted body loses what was taken from it, by default.** The body method 2 is now the default: a body whose
  clothes or armour are taken is drawn from the player's parts, without them
  ([CORPSE-CLOTHES-NOT-UPDATED-62](../../bugs/CORPSE-CLOTHES-NOT-UPDATED-62.md)). A body nobody has taken anything
  from keeps its model as before and costs nothing more; a body the method cannot compose (24 of the 2,496 dressed
  bodies measured, with more skin than it takes) keeps its model as before too. Method 1, the body as before whatever is
  taken from it, stays selectable with the builder option `--npc-body-method 1` or the setting
  `aw_npc_body_method 1`, and a character's own line can set either
  ([the body's methods](../../MODULAR_NPCS.md#the-bodys-methods-v0072)).
- **Every strippable body is put together by one path.** Women, bodies over the old skin limit and the Mournhold
  district people now compose from parts like everyone else, and a body placed dead at the start is a dead actor: never
  fought, searchable and drawn in its death pose. Every build checks the rule on its image (its pass line is "every
  strippable body composes"). On the v0.0.72-dev1 image all 3,628 placed persons compose after a take (2,245 under the
  rules of the first dev2 line). A strip whose parts pass the 1,024-face cap of one model (758 part sets of 12 heavily
  dressed records, 1,025 to 1,080 faces) is drawn as two models posed once, split at the part boundary that leaves the
  larger half smallest, and the 11 character-creation people are composed from their own frames
  ([the body's methods](../../MODULAR_NPCS.md#the-bodys-methods-v0072)).
- **A composed speaker's mouth moves with the voice again.** A person drawn from parts after a take got no speaker
  number, so it talked with a still mouth; the composed copy now speaks as the person it is drawn for, and the
  character-creation people's composed faces take their own talk and blink frames (NPC-TALK-MOUTH-STILL-69; not seen
  in play yet).

### Every window holds the world

- **Every open window stops the world behind it, as in the original.** The container and body window, the inventory,
  dialogue, the character creation windows and the console stop people, scripts, the game clock and animations; a
  voice already playing keeps its speaker's mouth moving, as the census officer's does over the class questions
  ([LOOT-WINDOW-GAME-NOT-PAUSED-72](../../bugs/LOOT-WINDOW-GAME-NOT-PAUSED-72.md)).
- **The ship's name window and the guard's movement box hold the world too.** On the prison ship of the opening, the
  box waits for its Ok button as in the original, and the ship stays drawn behind both
  ([SHIP-PROMPTS-WORLD-NOT-HELD-72](../../bugs/SHIP-PROMPTS-WORLD-NOT-HELD-72.md); the
  [debug overlay page](../../DEBUG_OVERLAYS.md) says so too).

### Character creation

- **The officer's questions are in this snapshot's image.** It is built with the Morrowind.ini of the owned game among
  the builder's inputs, as a build of your own reads it beside the Data Files folder; the v0.0.72-dev1 image was built
  without it and greyed the questions out
  ([CHARGEN-CLASS-CHOICE-NOT-ORIGINAL-71](../../bugs/CHARGEN-CLASS-CHOICE-NOT-ORIGINAL-71.md)).

### Breathing under water

- **An Argonian's water breathing is the race's spell, cast when needed, as in the original.** The race's spell
  Argonian Breathing gives Water Breathing on self for 120 seconds once cast, and no race, birthsign or ability of the
  three game files gives it for good. The engine already worked so; a test now holds that rule, and the movement page
  no longer calls the race's breathing an ability
  ([UNDERWATER-BREATH-62](../../bugs/UNDERWATER-BREATH-62.md);
  [breath and drowning](../../PLAYER_MOVEMENT.md#breath-and-drowning)).

### Confirmed in play on the v0.0.72-dev1 image

Two entries were checked in a played game on the v0.0.72-dev1 image, after its notes were written, and are not part of
this snapshot's changes:

- **Lava hurts and kills the player, with the red view,** as in the original
  ([LAVA-NO-DAMAGE-63](../../bugs/LAVA-NO-DAMAGE-63.md)).
- **God mode keeps the player from harm** by lava, drowning, script damage, falls and spells
  ([GODMODE-LAVA-DEATH-62](../../bugs/GODMODE-LAVA-DEATH-62.md)).

### Builder changes

- A changed visual recipe row re-bakes only the areas that read it: the recipes are keyed by row in the area source
  units, so adding or changing a row of an expansion's cells no longer re-keys the stages that never read it
  ([BUILD-VISUAL-RECIPES-LAYER-ROWS-KEY-67](../../bugs/BUILD-VISUAL-RECIPES-LAYER-ROWS-KEY-67.md);
  [the build cache](../../BUILD_CACHE.md)).
- The world object count and its corrections (above).
- The rooms' small decorations and the option `--room-fine-dressing` (above).
- The option `--npc-body-method` defaults to 2; the default writes no line into the game's settings, and
  `--npc-body-method 1` writes `aw_npc_body_method 1`.
- **A version that opens after a published release moves its four release pins together:** the previous-release pin,
  the size baseline, the size test's pinned payload and the Toolkit's last-updated line. A test checks them against each
  other and the Toolkit line against the version from the files alone, so a check of a copy without git history catches
  a stale line before the build
  ([VERSION-BUMP-TOOLKIT-HEADER-67](../../bugs/VERSION-BUMP-TOOLKIT-HEADER-67.md),
  [TOOLKIT-VERSION-CHECK-NO-GIT-64](../../bugs/TOOLKIT-VERSION-CHECK-NO-GIT-64.md)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.72-dev1](RELEASE-v0.0.72-dev1.md#in-game-checklist-for-this-snapshot) stands, with the
[checklist of v0.0.71](RELEASE-v0.0.71.md#in-game-checklist-for-this-release) and those of its snapshots. Switch on
the developer commands first (`developer 1`). Nothing in this list has been seen in play on this snapshot's image:

- **The rooms' small decorations.** `dbg tp ri306894df9c` (Falas Ancestral Tomb): its 81 bones, skulls and ribs lie
  on its floors and in its niches where the original places them. The same in other tombs and caves, and the ropes,
  hooks and hanging baskets in the shacks. Report a room where one floats, sinks into the floor or is missing, and a
  room that shows the memory warning box at 32 MB.
- **The prison ship.** `dbg tp prisonship`: as before, without its small decorations.
- **Uvirith's Grave.** `dbg tp teluvirith`, then `set Stronghold to 1`, `2`, `4` and `6` in turn, looking at the
  stronghold after each: each stage shows its own parts and hides those of the stage before, as in the original.
- **Seyda Neen's lights.** Walk Seyda Neen by night: the travel lanterns, the lighthouse fire, the signs, the chime at
  the lookout, the chimney smokes, the lantern hooks and the dock ropes stand where the original has them.
- **A looted body.** Kill a person who wears clothes or armour (`"fargoth"->sethealth 0` in Seyda Neen), take a piece
  of what the body wears: it is no longer drawn on the body. Save and load: the body stays as it was left. With
  `aw_npc_body_method 1` the body is drawn as before.
- **A window holds the world.** Open a body's loot window, and the inventory, and keep each open for a while with
  people near: nobody moves, speaks or greets over it, and the clock and animations wait. A voice line already playing
  goes on, and its speaker's mouth moves. Close the window: everything goes on from where it stood.
- **The ship's windows.** On the prison ship, the name entry and the guard's movement box: the world waits behind each,
  the ship drawn behind it, and the movement box waits for its Ok button.
- **A looted body, again.** Take what a body wears or carries, and look at it: its parts are as left, and a body of a
  woman, a large body or one of Mournhold's district people is drawn from its parts like the others.
- **The officer talking under the class window.** In character creation, the census officer's voice goes on while the
  class window is open, and his mouth moves with it; nobody else moves.
- **The officer's questions.** In a new game, the class step offers the questions, not greyed out; answer them one at a
  time and see the class they give.
- **An Argonian under water.** As an Argonian (`dbg race argonian m`), swim under water without casting: the breath
  runs out as for anyone. Cast the race's spell (`player->Cast "argonian breathing" player`): for 120 seconds the
  breath does not fall under water, and then it falls again.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The [Known list of v0.0.72-dev1](RELEASE-v0.0.72-dev1.md#known-in-this-build) and the lists it names stand, except
what is fixed above. Found since by the count of every placed object, or not named in that list:

- **Mournhold's districts give no light from their 80 lamps, lanterns and light sources:** no light table of the build
  carries them ([DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72](../../bugs/DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72.md)).
- **No waterfall, mist, steam, bubble, smoke, particle or lava vent effect is drawn:** the room converter leaves out 845
  of them in 101 rooms, and the 431 outdoors in 96 cells have no converted model
  ([EFFECT-ACTIVATORS-NOT-DRAWN-72](../../bugs/EFFECT-ACTIVATORS-NOT-DRAWN-72.md)).
- **The Addamasartus cave is baked with its ambient light only,** without its lights
  ([INTERIOR-BAKE-UNIFORM-32](../../bugs/INTERIOR-BAKE-UNIFORM-32.md)), and **darkening lights** bake as light in rooms
  and are not carried outdoors ([LIGHT-NEGATIVE-31](../../bugs/LIGHT-NEGATIVE-31.md)).
- **The frames around Uvirith's Grave hold more models with the stronghold's parts:** by an estimate from the models,
  up to about 1.7 MB at the most, so two frames there may need the 32 MB minimum; a whole-world build is still to
  measure it.
- **The player stays stuck beside the crossroads signpost north of Seyda Neen after a debug teleport there**
  ([SEYDA-CROSSROADS-PLAYER-STUCK-72](../../bugs/SEYDA-CROSSROADS-PLAYER-STUCK-72.md)), and **in a shrine's blessing box
  two button labels run over the frames beside them**
  ([SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72](../../bugs/SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72.md)).
- **The level-up box draws its attribute values against its right frame**
  ([LEVELUP-BOX-VALUES-AT-FRAME-EDGE-72](../../bugs/LEVELUP-BOX-VALUES-AT-FRAME-EDGE-72.md)); **a body's loot window
  stays open after a save and a load**
  ([LOOT-WINDOW-OPEN-AFTER-LOAD-72](../../bugs/LOOT-WINDOW-OPEN-AFTER-LOAD-72.md)).
- **GetPos on a person still reads the old place after Position has moved them,** so a script that moves a person and
  then measures from them reads the wrong place
  ([MWSCRIPT-GETPOS-STALE-AFTER-POSITION-72](../../bugs/MWSCRIPT-GETPOS-STALE-AFTER-POSITION-72.md)).
- Every other open entry is in the [bug tracker](../../BUGS.md).
