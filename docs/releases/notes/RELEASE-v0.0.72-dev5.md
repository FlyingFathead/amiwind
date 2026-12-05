# AmiWind v0.0.72-dev5 (in development)

_Last updated with AmiWind v0.0.72-dev5 (5 December 2026)._

Development snapshot, 5 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.71: The Wolf Is Loose](RELEASE-v0.0.71.md); previous snapshot: [v0.0.72-dev4](RELEASE-v0.0.72-dev4.md).

The fifth snapshot of v0.0.72 (title to come). It carries the fixes found at the end of the main quest (the game no
longer stops when Dagoth Ur is struck down, Dagoth Ur stays in the Facility Cavern after a reset in play, and the
Heart of Lorkhan no longer fights), the people the original places in rooms that the build had left out, the original's
five kinds of effect (waterfall mist, water spray, steam, smoke and bubbles) drawn where the original places them,
the item information box laid out as the original's, a debug command that makes the player unseen for clean shots,
the census office's hearth and candles after New Game, crossing an area corner without a stall, and the guar by the
reduction method picked from the gallery. The builder reads its slow steps faster. Its emulator presets,
`AmiWind-v0.0.72-dev5-FS-UAE.fs-uae` and `AmiWind-v0.0.72-dev5-WinUAE.uae`, both start with 32 MB of Fast RAM, which
the game needs. Each change below is fixed in the source and covered by tests and the gates of its commits; none of it
has been seen in a played game on this snapshot's image yet, and the checklist lists what to look at.

## New since v0.0.72-dev4

### The end of the main quest

- **Striking down Dagoth Ur's first form no longer stops the game.** A face with no edges in a moving brush model (the
  doors his death turns) stopped the game with the message "no edges in bmodel". The engine now leaves such a face out,
  draws the rest of the model and names the model, the face and its edge count once on the console; the interior store
  of the builder never keeps a face of fewer than three edges
  ([CRASH-BMODEL-NO-EDGES-CAVERN-72](../../bugs/CRASH-BMODEL-NO-EDGES-CAVERN-72.md)).
- **A reset in play no longer carries the last game's place into the new game.** `dbg aw hors` run during play ran New
  Game's reset while the place the player stood in was still loaded, and the load that followed handed that place's
  actors back: Dagoth Ur's first form, killed in the Facility Cavern, was laid down as a body on the next arrival and
  disabled after his greeting. The reset now marks a place that is still loaded as the last game's, the next load
  leaves it without its capture and prints one console line, and a New Game from the main menu is unchanged
  ([DAGOTH-UR-CAVERN-VANISHES-72](../../bugs/DAGOTH-UR-CAVERN-VANISHES-72.md);
  [game state reset](../../GAME_STATE_RESET.md)).
- **An actor that cannot fight stays out of combat when struck.** The Heart of Lorkhan (Fight 0, every attack value 0,
  no means of moving) was run as an ordinary fighter: it swung at the player, counted as hostile and could be beaten
  down. Such a creature now takes a passive part only when struck, shot or hit by a spell: its blows, its health bar,
  its script's hit events and its death, and no swing, spell, battle cry or hostile mark. A creature that cannot move
  but has attack values (the Kwama Queens) still strikes. `dbg combat readout` prints one console line for every move
  into combat with its cause, and `dbg combat` counts the actors that cannot fight
  ([HEART-SWINGS-AFTER-DAGOTH-DEAD-72](../../bugs/HEART-SWINGS-AFTER-DAGOTH-DEAD-72.md); [combat](../../COMBAT.md)).

### People and places

- **Nine room actors the original places now have their rows.** The census of the earlier snapshots found nine actors
  that no room map held: Addamasartus' rat, the three undead of Tharys Ancestral Tomb, the three rats of Drarayne
  Thelas' house and storage, and Vivec's Telvanni Mage and The Lizard's Head resident. The two town stages with rooms of
  their own now write their rooms' levelled and placed creatures, and no shipped town configuration leaves a resident
  out ([ROOM-ACTORS-NO-ROW-72](../../bugs/ROOM-ACTORS-NO-ROW-72.md); [the town import](../../TOWN_IMPORT.md)).
- **The census courtyard's and the docks' boundary walls hold the player only.** Residents and creatures pass them, as
  in the original; a resident whose box stood inside a wall started in solid, and every step printed that the player was
  stuck. The stuck message names the player only when it is the player, and the map load no longer warns about the wall
  key ([COURTYARD-ARRIVAL-STUCK-66](../../bugs/COURTYARD-ARRIVAL-STUCK-66.md);
  [player movement](../../PLAYER_MOVEMENT.md)).
- **After a played game and New Game, the census office's hearth and candles burn again.** A map of another name could
  take an unreferenced slot of the model table, often the last map's own, and then never read its own placed flames; it
  drew the docks' outdoor flames instead. Every map now reads its own placed flames, and the reset registry holds them
  as a module of their own ([NEWGAME-STATE-RESET-62](../../bugs/NEWGAME-STATE-RESET-62.md)).
- **Plant aim looks past a sprite tree's collision.** The solid placement that keeps a sprite tree's trunk and roots
  solid stopped the aim at a mushroom or fungus beside the tree, so it could not be aimed at or picked. The aim now
  passes that placement; walking, shots and every other trace are unchanged
  ([HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47](../../bugs/HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47.md);
  [the sprite trees](../../WORLD_TREE_SPRITES.md)).
- **Crossing an area corner reads nothing in the crossing frame.** Crossing an exterior corner took frames of 844 and
  538 ms in measurement. Near a border (a quarter cell) the game now reads the cells a crossing joins ahead of time, one
  read a frame, the placed list's exterior keys and the region names stay resident, and the area pack stores the
  exterior records first. `aw_placed areas ahead 0` switches the read-ahead off for a comparison in one session
  ([CHIM-CROSSING-SLUGGISH-43](../../bugs/CHIM-CROSSING-SLUGGISH-43.md);
  [cell crossings](../../chim/CELL_CROSSINGS.md)).

### Effects

- **The original's five effect kinds are designed by the builder and drawn by the game.** The waterfall mist, the water
  spray, steam, smoke and bubbles each have one design made from that kind's own model and particle system, written to
  `id1/world/efx.dat` and `id1/world/efx.spr`; a plume of baked frames cycles (mist, spray), puffs rise, grow and thin
  out (steam, smoke), and the system's live bubbles rise and grow (at most 16 an emitter). Sprites are hidden behind
  nearer surfaces pixel by pixel. DemoWind shows each kind as effects 10 to 14 (`dbg demowind efx 1-5`) with the
  milliseconds, sprites, pixels and bytes on screen ([DemoWind](../../DEMOWIND.md)).
- **The kinds are placed where the original places an effect activator, indoors and outdoors, on by default.** Outdoors,
  105 placements on the three masters (the waterfalls' mist and the Mournhold pavilion's spray) are written to
  `world/efxplace.dat`; the volcanoes' steam and the chimneys' smoke keep their own drawing. Indoors, the CHIM rooms
  stage brings back the effect activators the converter left out: 556 emitter rows in 101 rooms (Vivec's waterfalls, the
  lava vents, Mournhold's indoor waterfalls, the Dwemer steam pipes), read with the map. Each kind has its own pixel
  budget a frame (mist 6000, spray 6000, steam 3000, smoke 3000, bubbles 1000, their sum capped by 6000), and a plume
  over its budget is drawn thinned, not left out. The settings are `aw_efx 1`, `aw_efx_rule 1`, `aw_efx_range 2048`
  and `aw_efx_pixels 6000`; `aw_efx_rule 0` keeps the earlier rule
  ([EFFECT-ACTIVATORS-NOT-DRAWN-72](../../bugs/EFFECT-ACTIVATORS-NOT-DRAWN-72.md);
  [the world object parity](../../performance/WORLD_PARITY.md)).

### The inventory and the debug commands

- **The item information box shows an item as the original's tooltip does.** The item's picture is drawn as large as
  the box allows in a square on the right (the 32 x 32 icon three times, a 16 x 16 one six times), the name and the
  carried count stand in the caption, the lines follow the original's order by kind (a weight or value of 0 left out,
  gold without a value line, no condition for a thrown weapon or ammunition, the armour rating for the player's skill of
  its class), and an enchantment's effect lines each carry their effect's icon. Enter closes the box without
  unequipping a worn item ([INVENTORY-ITEM-INFO-67](../../bugs/INVENTORY-ITEM-INFO-67.md);
  [ITEM-VIEW-ENTER-UNEQUIPS-67](../../bugs/ITEM-VIEW-ENTER-UNEQUIPS-67.md); [the inventory](../../INVENTORY.md)).
- **One action rule for every inventory item, and a notice that says what was done.** The use key, Enter, a double-click
  and the information box's button now all do an item's action at once, on one item, and a notice box shows what was
  done for 3 seconds: Drank, Ate, Equipped or Unequipped with the item's name, or the refusal's line. Before, the use
  key drank with nothing on screen and a double-click opened the count box. For a stack of more than one, the right
  button's menu gains Drink... and Eat..., which open the count box (its OK says, for example, Drank 3 and the name)
  ([INVENTORY-USE-NO-RESULT-NOTICE-72](../../bugs/INVENTORY-USE-NO-RESULT-NOTICE-72.md); [the inventory](../../INVENTORY.md)).
- **`dbg vanish [on/off]` makes the player unseen for clean shots.** It gives no damage of any kind (as god mode),
  flight through walls (as noclip), and no actor notices the player: no fight starts, no crime is seen, no greeting or
  turn to face, the player's body blocks nothing, locks open with no pick and no crime, and the player's blows, shots and
  spells harm and alert no one. Actors still fight each other. The HUD shows VANISH beside GOD and NOCLIP. It is not
  saved: a load, New Game or `dbg restartgame` ends it ([the console commands](../../AMIWIND_CONSOLE_COMMANDS.md)).

### The actor reduction methods

- **The guar, the pack guar and the White Guar take the reduction methods picked from the gallery.** The first
  per-model overrides: the guar by method 6 (the gaps at its legs closed), the pack guar by method 5, and the White Guar
  (the Grazelands quest creature, its own model on the guar's body) by method 6 as the guar. Every other model keeps
  method 1, byte for byte. The White Guar's faces and outer-hull row are measured by this snapshot's build
  ([CREATURE-MESH-HOLES-62](../../bugs/CREATURE-MESH-HOLES-62.md);
  [ACTOR-PACK-GUAR-MESH-BROKEN-64](../../bugs/ACTOR-PACK-GUAR-MESH-BROKEN-64.md); [the model reduction
  page](../../MODEL_REDUCTION.md) section 10).
- **Method 6 searches to the engine's limits, method 5 keeps its shape tag, and the outer-hull check judges worn parts
  over the body.** A round of method 6 that cannot reach its count no longer ends the search while a bone is still
  thin; the ceilings are today's count, 1,600 and then the engine's own limit of 2,048 triangles. Method 5 writes the
  last frame's shape tag from the bake's own face-to-shape list. The outer-hull check gains a clearance: every worn
  part must still hold the bare body it covers ([OUTER-HULL-NO-CLEARANCE-72](../../bugs/OUTER-HULL-NO-CLEARANCE-72.md)).
- **The gallery's method copies can be baked for named residents.** `--actor-methods-models` takes `resident:<record id>`
  names and the set `cases`, so the room and opening residents (Fargoth, the Imperial Guard, the Redoran guard, Ondi,
  Nelmyne Andules) have their own method copies in a test build
  ([ACTOR-METHODS-NO-RESIDENTS-72](../../bugs/ACTOR-METHODS-NO-RESIDENTS-72.md)).

### Plants

- **Every bracket fungus is seated on the support the build draws.** The flora support check looked a fungus up in the
  frame of its own cell, so 101 fungi in 14 cells of the Seyda Neen and Balmora town frames were never measured. Each
  fungus is now measured in the frame the player sees it in, and one more than 2 units from the drawn support moves
  onto it. Measured on the v0.0.72-dev4 world (735 fungi), 75 floated before; the seat rule seats the 5 on reduced
  trunks, the other 70 are measured by the first build that draws their supports as meshes. The check also runs as an
  early check right after the CHIM world stage (about 45 s), so a fungus that still floats stops the build then; six
  fungi whose supports no earlier world drew are reported and do not stop it
  ([HARVEST-HYPHA-FACIA-FLOATING-65](../../bugs/HARVEST-HYPHA-FACIA-FLOATING-65.md);
  [external harvest models](../../EXTERNAL_HARVEST_MODELS.md)).

### Builder changes

- **The outdoor converter's stair collision units go to the workers once each, longest first.** Areas that share a model
  no longer each make the same unit. On the module stage `tribunal-mournhold` the areas phase took 9 min 38 s instead of
  15 min 00 s and made 20 stair units instead of 37, with the outputs the same byte for byte except a statistics file
  ([CHIM-STAIR-UNIT-MADE-PER-FRAME-72](../../bugs/CHIM-STAIR-UNIT-MADE-PER-FRAME-72.md);
  [the build profile](../../BUILD_PROFILE.md)).
- **The image step's actor ground check asks each actor's owner on the map workers and hands out its measurements
  largest first.** On the inputs of the v0.0.72-dev4 check (2,743 actors) it took 34 s instead of 53 to 58 s, with the
  same report byte for byte ([NPC ground contact](../../NPC_GROUND_CONTACT.md)).
- This version's emulator presets and the Toolkit's own version line follow the version.

### Documentation

- **The measured memory figures of the v0.0.72-dev4 image at 32 and 64 MiB** are on the real hardware page: a 32 MiB
  machine gets a 13 MiB heap, a 5 MiB CHIM cache and 11 MiB free (2,112 KiB free after the first Balmora load); a 64 MiB
  machine a 20 MiB heap, a 26 MiB cache and 36 MiB free (6,208 KiB after Balmora)
  ([real hardware](../../REAL_HARDWARE.md)).
- **The bug register is brought up to date** with the entries and sightings since the fourth snapshot: among others
  the inventory's missing result notice for a potion
  ([INVENTORY-USE-NO-RESULT-NOTICE-72](../../bugs/INVENTORY-USE-NO-RESULT-NOTICE-72.md), fixed in source above), the actor method findings
  ([ACTOR-METHODS-NO-RESIDENTS-72](../../bugs/ACTOR-METHODS-NO-RESIDENTS-72.md),
  [SEAM-CASES-METHODS-OPEN-72](../../bugs/SEAM-CASES-METHODS-OPEN-72.md)), the chase that sinks under water
  ([NPC-CHASE-SINKS-UNDER-WATER-72](../../bugs/NPC-CHASE-SINKS-UNDER-WATER-72.md)), the chargen question's subtitle
  ([CHARGEN-QUESTION-SUBTITLE-COVERS-ANSWER-72](../../bugs/CHARGEN-QUESTION-SUBTITLE-COVERS-ANSWER-72.md)), and the
  steps fixed in source above.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.72-dev4](RELEASE-v0.0.72-dev4.md#in-game-checklist-for-this-snapshot) and
[v0.0.72-dev3](RELEASE-v0.0.72-dev3.md#in-game-checklist-for-this-snapshot) stand, with those of earlier snapshots.
Switch on the developer commands first (`developer 1`). Nothing in this list has been seen in play on this snapshot's
image:

- **Dagoth Ur's first form.** In the Facility Cavern, after his greeting, strike him down: the game runs on, he is dead,
  both doors turn and the cell door leads to the chamber. Run `dbg aw hors` in play before the visit and again: he stands
  and stays after his greeting. Report a stop with a message about edges.
- **The Heart of Lorkhan.** In Akulakhan's Chamber, strike the Heart: it takes the blows, shows its health bar and
  dies as its script says; it does not swing, push the player aside or count as hostile. `dbg combat readout` prints
  the line of each move into combat.
- **The nine room actors.** Addamasartus (a rat), Tharys Ancestral Tomb (three undead), Drarayne Thelas' house and
  storage in Balmora (three rats), Vivec's Telvanni Mage and The Lizard's Head: each is there.
- **The census courtyard and the docks.** Walk the courtyard's north wall and the docks' boundary with residents near
  it: the player is held, the residents pass, and no line about being stuck appears.
- **The census office after New Game.** Play a while, start New Game, finish the opening to the census office: the
  hearth and the candles burn (51 flames).
- **Mushrooms beside a sprite tree.** In Seyda Neen, aim at and pick a mushroom or fungus beside a sprite tree.
  Look at the bracket fungi on trunks and logs in Seyda Neen and Balmora: none floats, none sinks into the trunk.
- **An area corner.** Walk across an exterior corner of the island slowly and at speed: no stall in the crossing frame;
  `aw_placed areas ahead 0` and `1` show the difference.
- **The effects.** `dbg demowind efx 1-5` shows the five kinds with their costs. In play look at a waterfall's mist,
  the Mournhold pavilion's spray, Vivec's waterfalls, the lava vents, the Dwemer steam pipes and the bubbles of a room,
  near and far: a near plume is thinned, not left out; report a frame that stutters near several.
- **The item information box.** Open an item's information in the inventory: a potion, a weapon, armour, gold, an
  enchanted ring or the Feather Belt. The picture stands in a square on the right, the lines follow the original's order,
  an enchantment's effect lines carry their icons, and Enter closes the box and leaves a worn ring worn.
- **Using an item.** In the inventory, drink a potion and eat an ingredient with the use key, with Enter, with a
  double-click and from the information box's button: each acts at once on one item and a notice names what was done
  for 3 seconds. Equip and unequip a weapon the same way. On a stack of several, the right button's Drink... or Eat...
  opens the count box and its OK names the count.
- **`dbg vanish`.** Switch it on in a town: no one greets, chases or reports; pick a lock with no crime; the HUD shows
  VANISH; a load ends it.
- **The guar.** `dbg npcgallery` on the guar, the pack guar (Ahemmusa Camp) and the White Guar (Grazelands): the legs have
  no gaps, no spike and no thin limb; and the guar in the world.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The [Known list of v0.0.72-dev4](RELEASE-v0.0.72-dev4.md#known-in-this-build) and the lists it names stand, except what
is fixed above. Still open from them, among others:

- **Mournhold's districts give no light from their lamps, lanterns and light sources**
  ([DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72](../../bugs/DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72.md)).
- **Some of the original's effect objects are still not drawn.** By the count made before this build, about 68 are
  expected to remain after the change above; this snapshot's world census gives the number. The volcanoes' steam and
  the chimneys' smoke keep their earlier drawing, not the new designs
  ([EFFECT-ACTIVATORS-NOT-DRAWN-72](../../bugs/EFFECT-ACTIVATORS-NOT-DRAWN-72.md)).
- Every other open entry is in the [bug tracker](../../BUGS.md).
