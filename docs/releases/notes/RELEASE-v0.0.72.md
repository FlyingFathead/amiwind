# AmiWind v0.0.72: On The Roadmap Again

_Last updated with AmiWind v0.0.72 (9 December 2026)._

Release, 9 December 2026. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.71: The Wolf Is Loose](RELEASE-v0.0.71.md). Made from the tenth development snapshot, v0.0.72-dev10, with faster
first loads of large rooms, the bug register brought up to date, the version and these documents on top; it carries all
ten snapshots: [dev1](RELEASE-v0.0.72-dev1.md), [dev2](RELEASE-v0.0.72-dev2.md), [dev3](RELEASE-v0.0.72-dev3.md),
[dev4](RELEASE-v0.0.72-dev4.md), [dev5](RELEASE-v0.0.72-dev5.md), [dev6](RELEASE-v0.0.72-dev6.md),
[dev7](RELEASE-v0.0.72-dev7.md), [dev8](RELEASE-v0.0.72-dev8.md), [dev9](RELEASE-v0.0.72-dev9.md) and
[dev10](RELEASE-v0.0.72-dev10.md). Each snapshot's notes hold the full detail of its changes and how each was checked.
Its emulator presets, `AmiWind-v0.0.72-FS-UAE.fs-uae` and `AmiWind-v0.0.72-WinUAE.uae`, both start with 32 MB of Fast
RAM, which the game needs.

The version is titled On The Roadmap Again.

**This release is built with the verified parts of earlier builds reused.** The release image is built from the
release commit, reusing the stages of the v0.0.72-dev10 build whose inputs did not change; every reused file is hashed
and compared with its recorded SHA-256 before it is placed. The engine, the image and the two stages the release's own
changes touch are built again (see Builder and tools). Unlike v0.0.71, this release is not built from an empty
workspace.

## What v0.0.72 is

v0.0.72 brings magic. The Bound spells give their weapon or armour, to the player and to any person or creature that
casts them; Detect Animal, Detect Key and Detect Enchantment mark what they find on the local map; Night Eye brightens
the view; Spell Absorption, Dispel, Swift Swim, Paralyze, the Absorb effects, the elemental shields, the Shield and
Charm effects and the effects on Fight and Flee act by the original's rules; a diseased creature's blow passes its
disease on; and each spell shows its own look again. A table of all 143 magic effects tells which work, from the game
data, the engine's source and what was seen in play.

Around it: the end of the main quest no longer stops the game, keeps Dagoth Ur in his cavern and the Heart of Lorkhan
out of the fight, and has its way out, its collapse and Akulakhan drawn from the ledge of his chamber, which keeps its
dark red. The player jumps, moves in the air, falls and levitates by the original's rules. The original's five effect
kinds (waterfall mist, water spray, steam, smoke and bubbles) are drawn where the original places them, with
see-through smoke, moving particles and sparks. The rooms carry their small decorations, Seyda Neen its lanterns and
signs, Uvirith's Grave every stage of the stronghold, and nine room actors that were left out. A person's head is drawn
as one rigid piece, a looted body loses what was taken, character creation offers the original's class choice, every
window holds the world, saves keep more, and large rooms load faster. Building the game needs far less memory.

The version adds no new space: every room of the three game files stays in the game (1,134 of 1,134 interiors of
Morrowind, 96 of 96 of Tribunal, 98 of 98 of Bloodmoon), and the build carries more of what the original places in
them. Of this version's changes, these were seen working in play during the version (under "Seen in play" below): the
class choice, the held light, lava's harm and god mode, Levitate, Restore Health and Water Walking, the Bound Dagger,
the end of the main quest's fixes, Akulakhan from the ledge and the way out through the spheres. The rest is fixed in
the source, covered by tests and the gates of its commits, and the [bug tracker](../../BUGS.md) keeps its entries open
until they are seen in play.

## New

### Magic

- **Each spell's look follows its effect again** (dev8). The engine as compiled for the 68040 stored every effect number
  of the magic look table in the wrong place, so every spell showed and sounded like the first look of its school
  (Spark drew Fire); the same fault kept the places a script's `SetAtStart` records in one slot. The engine build now
  stops on any such store
  ([ENGINE-FLOAT-INT-STORE-CLOBBER-72](../../bugs/ENGINE-FLOAT-INT-STORE-CLOBBER-72.md)).
- **The Bound spells give their weapon or armour** (dev9). While a Bound effect is active on the player, the item its
  game setting names is added and worn, and the item it replaced is worn again at the end; Bound Gloves gives both
  gauntlets. A bound item cannot be dropped, stored, given, left on a body or sold, and a save keeps the bound state.
  A person or creature that casts a Bound effect carries its item while the effect lasts, and a bound weapon goes into
  its hand when its fight rates it the best it carries
  ([MAGIC-BOUND-ITEMS-NOT-GIVEN-72](../../bugs/MAGIC-BOUND-ITEMS-NOT-GIVEN-72.md)).
- **Detect Animal, Detect Key and Detect Enchantment mark the local map** (dev9): creatures in red, keys in yellow and
  enchanted things in blue, within the effect's range, inside and outdoors; `dbg cast spell list` prints the marks
  ([NIGHT-EYE-DETECT-NO-EFFECT-71](../../bugs/NIGHT-EYE-DETECT-NO-EFFECT-71.md)).
- **Night Eye brightens the view** as the reference engine does, on the world, every lit model and the hands (dev9).
- **Spell Absorption, Dispel, Swift Swim and Paralyze act** (dev9). Spell Absorption takes a Touch or Target effect by
  its roll and gives its bearer the spell's cost in magicka; Dispel takes away whole temporary spells; Swift Swim makes
  the player swim faster; Paralyze holds the player's movement, attacks, casting and activation
  ([SPELL-ABSORPTION-NOT-IN-ENGINE-72](../../bugs/SPELL-ABSORPTION-NOT-IN-ENGINE-72.md),
  [MAGIC-DISPEL-NO-EFFECT-72](../../bugs/MAGIC-DISPEL-NO-EFFECT-72.md),
  [MAGIC-SWIFT-SWIM-NO-EFFECT-72](../../bugs/MAGIC-SWIFT-SWIM-NO-EFFECT-72.md),
  [MAGIC-PARALYZE-DOES-NOT-HOLD-72](../../bugs/MAGIC-PARALYZE-DOES-NOT-HOLD-72.md)).
- **An Absorb gives its caster what the target loses** (dev9): health, magicka and fatigue each second, an attribute or
  skill while it lasts ([MAGIC-ABSORB-CASTER-GAINS-NOTHING-72](../../bugs/MAGIC-ABSORB-CASTER-GAINS-NOTHING-72.md)).
- **The shields** (dev8, dev9). A Shield effect lowers the blows its bearer takes, for the player and every fighter, and
  counts in the weapon rating a fighter weighs against fleeing; Fire, Lightning and Frost Shields hurt an attacker by the
  original's save and resistance
  ([COMBAT-SHIELD-EFFECT-NO-ARMOR-61](../../bugs/COMBAT-SHIELD-EFFECT-NO-ARMOR-61.md),
  [COMBAT-ELEMENTAL-SHIELD-NO-RETURN-DAMAGE-69](../../bugs/COMBAT-ELEMENTAL-SHIELD-NO-RETURN-DAMAGE-69.md)).
- **Calm, Frenzy, Demoralize, Rally and Turn Undead change Fight and Flee** (dev8), each on the kind it is made for,
  tested against the original's numbers; **a Charm on the speaker counts in its disposition** while it lasts (dev8)
  ([MAGIC-FIGHT-FLEE-EFFECTS-NONE-72](../../bugs/MAGIC-FIGHT-FLEE-EFFECTS-NONE-72.md),
  [DIALOGUE-DISPOSITION-CHARM-ZERO-67](../../bugs/DIALOGUE-DISPOSITION-CHARM-ZERO-67.md)).
- **A diseased creature's or person's blow passes its diseases on,** by the game's transfer chance and the resistance of
  the one struck, with the game's own line (dev9)
  ([COMBAT-BLOW-PASSES-NO-DISEASE-69](../../bugs/COMBAT-BLOW-PASSES-NO-DISEASE-69.md)).
- **Every magic effect has its row** (dev8, dev9). A table of all 143 magic effects of the three game files, each state
  computed from the game data, the engine's source, the reference engine and the recorded sightings: works 3, in the
  engine but not checked in play 80, partial 46, missing 14
  ([magic effects, every effect](../../MAGIC_EFFECTS.md#every-effect)).

### Movement

- **The player's jump, air movement, fall and Levitate follow the original's rules** (dev6): the jump from the live
  Acrobatics, load, fatigue and Jump effect, the move keys in the air, the original's gravity and fall speed, Levitate
  along the view, and the DisableLevitation setting. `aw_jump_rules 0` keeps the earlier jump; `dbg jump` prints the
  last jump's terms and flight (dev8) ([player movement](../../PLAYER_MOVEMENT.md); [physics](../../PHYSICS.md)).

### The end of the main quest

- **Striking down Dagoth Ur's first form no longer stops the game** with "no edges in bmodel" (dev5)
  ([CRASH-BMODEL-NO-EDGES-CAVERN-72](../../bugs/CRASH-BMODEL-NO-EDGES-CAVERN-72.md)).
- **A reset in play no longer carries the last game's place into the new game,** which laid Dagoth Ur down in the
  Facility Cavern (dev5) ([DAGOTH-UR-CAVERN-VANISHES-72](../../bugs/DAGOTH-UR-CAVERN-VANISHES-72.md)).
- **An actor that cannot fight stays out of combat when struck:** the Heart of Lorkhan no longer swings at the player
  (dev5) ([HEART-SWINGS-AFTER-DAGOTH-DEAD-72](../../bugs/HEART-SWINGS-AFTER-DAGOTH-DEAD-72.md)).
- **The ending's parts** (dev6, dev7): dead bodies fall; a script's Rotate spins the Ring of Azura; a script's 3D sound
  plays on a named object; Akulakhan and the rope bridge are cut into parts for the collapse, with its sounds; the
  Heart of Lorkhan has its own animation rate, its death spin and the death sparkles; the way out through the turning
  spheres is open; and a gain past the script queue starts its carried script, so Keening's and Sunder's scripts run
  ([ENDGAME-CHAMBER-COLLAPSE-63](../../bugs/ENDGAME-CHAMBER-COLLAPSE-63.md),
  [FIRST-KILL-SPHERES-STILL-BLOCK-72](../../bugs/FIRST-KILL-SPHERES-STILL-BLOCK-72.md),
  [SCRIPT-GAINS-PAST-QUEUE-LOST-72](../../bugs/SCRIPT-GAINS-PAST-QUEUE-LOST-72.md)).
- **A worn item's script runs once** (dev8), so Wraithguard keeps its state and Keening no longer hurts the player after a
  map change ([ITEM-SCRIPT-RUNS-TWICE-72](../../bugs/ITEM-SCRIPT-RUNS-TWICE-72.md)).
- **Akulakhan is drawn from the ledge** (dev7): a listed large room may carry a draw distance floor, 900 in Akulakhan's
  Chamber ([CHAMBER-FOG-HIDES-AKULAKHAN-72](../../bugs/CHAMBER-FOG-HIDES-AKULAKHAN-72.md)).
- **Akulakhan's Chamber keeps its dark red** (dev6, dev7). The palette gains a ramp of dark to mid reds, and the red tint
  floor (`aw_red_tint_floor`, default 70) applies in that chamber only; every other red-lit room keeps its plain red
  light ([HEART-CHAMBER-COLOURS-TURN-BROWN-72](../../bugs/HEART-CHAMBER-COLOURS-TURN-BROWN-72.md),
  [RED-TINT-FLOOR-ALL-ROOMS-72](../../bugs/RED-TINT-FLOOR-ALL-ROOMS-72.md)).
- **`dbg aw nerevarine` starts a level 30 character at the door of Dagoth Ur's first chamber** (dev6, dev7), with the
  main quest done up to its last step by a script the builder writes from the game's own records, and the gear put on
  once the body is loaded ([the console commands](../../AMIWIND_CONSOLE_COMMANDS.md)).

### Rooms, places and loading

- **Large rooms load faster** (this release). A room load takes a large pack's length from the file system instead of a
  seek to its end (`chim_open_examine_kib`, default 1024: files of 1 MiB or more; -1 is the method before), reads its
  packs through more file handles of its own while it loads, each read taking the handle that has the least to walk to
  it, closed at the load's end and on a failed load, and opened only while at least 512 KiB of Fast RAM stays free
  (`chim_room_handles`, default 12, at most 16; 4 or less is the method before), and skips a seek to where the handle
  already stands (`aw_seek_same`, default 1; 0 is the method before). Measured on a test build of the engine change, at
  32 MB of Fast RAM, from Seyda Neen, with the three fixes switched off and then on in the same build, until the scene
  was ready: Akulakhan's Chamber 43.4 s to 17.6 s, the Ashunartes Shrine 27.0 s to 6.3 s, and Tel Uvirith's Tower
  Dungeon 18.5 s to 12.5 s, with the same content loaded in every room and more Fast RAM free, not less. The emulator's
  speed differed between the runs, so the seconds carry that noise
  ([ROOM-FIRST-LOAD-SLOW-67](../../bugs/ROOM-FIRST-LOAD-SLOW-67.md)).
- **The interior store's packs close at 8 MiB instead of 64 MiB** (this release), so a seek inside a pack walks far fewer
  of the file system's extension blocks and a room load reads less to reach its data. The store refuses to write more
  packs than the engine keeps pack paths for (64), a stop rather than a pack left out. Measured on two test builds, the
  8 MiB packs against the 64 MiB packs with the three load fixes on in both, at 32 MB of Fast RAM, from Seyda Neen, in
  two pairs of runs one after the other, until the scene was ready: the time spent reading the room's data fell to about
  a third in every room, and the first load went from 19.3-23.1 s to 8.4-10.0 s in Akulakhan's Chamber, from 7.9-8.4 s
  to 4.0-6.8 s in the Ashunartes Shrine and from 4.2-10.1 s to 2.5-2.6 s in Tel Uvirith's Tower Dungeon, with the same
  content loaded and the same Fast RAM free. Read together, the two sets of runs above take the chamber's first load
  from about 43 s with neither change to about 8-10 s with both; no single pair of runs measured that whole step. The
  times vary with the emulator's speed, which differed between the runs.
- **Arriving in a town no longer stalls** (dev1): the saved changes to a town's people apply in about 1 ms instead of
  about 200 ms. **Crossing an area corner reads nothing in the crossing frame** (dev5): the cells a crossing joins are read
  ahead near a border, one read a frame (`aw_placed areas ahead 0` switches it off)
  ([CHIM-CROSSING-SLUGGISH-43](../../bugs/CHIM-CROSSING-SLUGGISH-43.md)).
- **The rooms carry their small decorations** (dev2, dev3): bones, skulls, ribs, stakes, ropes, hooks and hanging baskets,
  5,224 placed in 491 rooms, within each room's own memory budget, and the 79 of the Imperial Prison Ship's hold. The
  option `--room-fine-dressing` chooses `budget` (the default), `carried` or `deferred`
  ([the rooms' fine dressing](../../chim/INTERIOR_STORE.md#the-rooms-fine-dressing-v0072)).
- **Uvirith's Grave carries every stage of the Telvanni stronghold** the player raises there (dev2)
  ([UVIRITH-STRONGHOLD-PARTS-NOT-CARRIED-72](../../bugs/UVIRITH-STRONGHOLD-PARTS-NOT-CARRIED-72.md)).
- **Seyda Neen's lanterns, signs, lantern hooks, dock ropes and chimney smokes are back** (dev2)
  ([SEYDA-LANTERNS-MISSING-31](../../bugs/SEYDA-LANTERNS-MISSING-31.md)).
- **Nine room actors the original places have their rows** (dev5): Addamasartus' rat, the three undead of Tharys
  Ancestral Tomb, the three rats of Drarayne Thelas' house and storage, Vivec's Telvanni Mage and The Lizard's Head
  resident ([ROOM-ACTORS-NO-ROW-72](../../bugs/ROOM-ACTORS-NO-ROW-72.md)).
- **A room's placed items are back in their places** (dev8): 268 of 1,323 room maps had their items, aim and script
  positions shifted; the Heart Ring lay under the cavern floor
  ([ROOM-SHIFT-ACTOR-ANCHOR-72](../../bugs/ROOM-SHIFT-ACTOR-ANCHOR-72.md)). **A room item's reach is measured to where the
  aim meets it,** as the reference engine measures it (dev8)
  ([FOCUS-REACH-ITEM-ORIGIN-58](../../bugs/FOCUS-REACH-ITEM-ORIGIN-58.md)).
- **The census courtyard's and the docks' boundary walls hold the player only** (dev5), and **the census office's hearth
  and candles burn again after a played game and New Game** (dev5)
  ([COURTYARD-ARRIVAL-STUCK-66](../../bugs/COURTYARD-ARRIVAL-STUCK-66.md),
  [NEWGAME-STATE-RESET-62](../../bugs/NEWGAME-STATE-RESET-62.md)).
- **Plants** (dev5): the aim looks past a sprite tree's collision to the mushroom beside it, and every bracket fungus is
  measured in the frame the player sees it in and seated on its drawn support
  ([HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47](../../bugs/HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47.md),
  [HARVEST-HYPHA-FACIA-FLOATING-65](../../bugs/HARVEST-HYPHA-FACIA-FLOATING-65.md)).
- **Every open window holds the world behind it,** as in the original: the container and body window, the inventory,
  dialogue, the character creation windows, the console, and on the prison ship the name window and the guard's
  movement box (dev2) ([LOOT-WINDOW-GAME-NOT-PAUSED-72](../../bugs/LOOT-WINDOW-GAME-NOT-PAUSED-72.md),
  [SHIP-PROMPTS-WORLD-NOT-HELD-72](../../bugs/SHIP-PROMPTS-WORLD-NOT-HELD-72.md)).

### Effects

- **The original's five effect kinds are designed by the builder and drawn by the game** (dev5): the waterfall mist, the
  water spray, steam, smoke and bubbles, each from that kind's own model and particle system, placed where the original
  places an effect activator, indoors and outdoors, each kind within its own pixel budget a frame
  ([EFFECT-ACTIVATORS-NOT-DRAWN-72](../../bugs/EFFECT-ACTIVATORS-NOT-DRAWN-72.md); [DemoWind](../../DEMOWIND.md)).
- **Smoke puffs are see-through, in their emitter's own colour** (dev8)
  ([SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72](../../bugs/SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72.md)); **the mist, censers and steam of
  kept statics and lights are drawn** (dev8)
  ([PARTICLE-STATICS-LIGHTS-NOT-DRAWN-72](../../bugs/PARTICLE-STATICS-LIGHTS-NOT-DRAWN-72.md)).
- **Effects that move as the original's particles** (dev9, dev10): the ash mires' bubbles, the Solstheim ritual parts, the
  Sotha Sil lights' sparks, the lava sparks and the lava river steam's sparks, thrown, pulled and shrunk as the
  original moves them; the thrown rows are chosen apart from the steam, smoke and mist, so these keep their places and
  sprites (`aw_efx_apart 1`, the default)
  ([OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72](../../bugs/OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72.md),
  [LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72](../../bugs/LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72.md);
  [the world effects checklist](../../WORLD_EFFECTS.md)).
- **The chimneys of Mournhold's districts smoke where they are drawn, and no smoke shows where the original's texture
  shows none** (dev9) ([DISTRICT-SMOKE-NOT-IN-TABLE-72](../../bugs/DISTRICT-SMOKE-NOT-IN-TABLE-72.md),
  [CHIMNEY-CLEAR-TEXTURE-DRAWN-GREY-72](../../bugs/CHIMNEY-CLEAR-TEXTURE-DRAWN-GREY-72.md)).
- **Sotha Sil's hot oil pools are drawn as drifting, rippled layers** (dev3): the glowing oil and the dark crust plates
  over it, each drifting at its own speed (`aw_oil`, on by default) ([the lava and oil page](../../LAVA.md)).

### Colours

- **Per-area palette sets** (dev7). The engine reads an area's palette set (the shown palette, the light table and the
  fog table) on the first frame of a map: set 1 is Solstheim's land and sea, set 2 Akulakhan's Chamber. Both use the
  shared palette for now, so nothing looks different yet; `dbg palette set` prints the set showing
  ([the area palette study](../../PALETTE_PER_AREA.md)).

### People and bodies

- **A person's head is drawn as one rigid piece, by default** (dev8): every vertex that hangs on the head bone alone is
  drawn through that bone's own matrix, so the face no longer moves against itself in the idle animation (`aw_rigidhead`,
  on by default) ([NPC-FACE-POINTS-WOBBLE-IN-IDLE-72](../../bugs/NPC-FACE-POINTS-WOBBLE-IN-IDLE-72.md);
  [modular NPCs](../../MODULAR_NPCS.md#a-persons-head-drawn-as-one-piece-v0072)). A 16-bit posing grid
  (`aw_pose16`) is in the engine and off by default.
- **A looted body loses what was taken from it** (dev1, dev2): the body method 2 is the default, every strippable body is
  put together by one path, and a composed speaker's mouth moves with the voice. A weapon, shield or light a person no
  longer carries leaves the hand, a body keeps what it died holding, and every placed person has a body recipe with
  their own head and hair ([CORPSE-CLOTHES-NOT-UPDATED-62](../../bugs/CORPSE-CLOTHES-NOT-UPDATED-62.md);
  [the body's methods](../../MODULAR_NPCS.md#the-bodys-methods-v0072)).
- **An equipped light is held in the left hand with nothing readied,** lit, in first and third person (dev1)
  ([HELD-LIGHT-NOT-IN-HAND-65](../../bugs/HELD-LIGHT-NOT-IN-HAND-65.md)).
- **The first-person arms and the carried weapon are kept through every map change** (dev3).
- **A speaker turns to face the player while speaking,** and the dock guard's door line repeats again (dev3)
  ([NPC-CONVERSATION-FACING-23](../../bugs/NPC-CONVERSATION-FACING-23.md); [the opening sequence](../../OPENING_SEQUENCE.md)).
- **The guar, the pack guar and the White Guar take the reduction methods picked from the gallery** (dev5); every other
  model keeps method 1. The pack guar still fails the outer-hull check (see Known)
  ([ACTOR-PACK-GUAR-MESH-BROKEN-64](../../bugs/ACTOR-PACK-GUAR-MESH-BROKEN-64.md); [the model reduction
  page](../../MODEL_REDUCTION.md)).

### Character creation

- **The class choice as in the original** (dev1, dev2): answer the officer's questions one at a time, pick a class from
  the list, or make a custom class, with a Back button in every window. The questions are read from the Morrowind.ini of
  the game you own ([CHARGEN-CLASS-CHOICE-NOT-ORIGINAL-71](../../bugs/CHARGEN-CLASS-CHOICE-NOT-ORIGINAL-71.md);
  [Character creation](../../CHARACTER_CREATION.md)).

### Saves

- **The save keeps more** (dev1): its change entries no longer sit in fixed tables, so a long game no longer refuses its
  saves (327,644 bytes less static memory); objects a script moves, turns or scales keep their place; and a save refused
  while a saved game is still loading says so. A save of v0.0.71 loads and saves again to the same bytes
  ([SAVE-CHANGE-ENTRIES-FIXED-TABLES-72](../../bugs/SAVE-CHANGE-ENTRIES-FIXED-TABLES-72.md),
  [WORLD-OBJECT-STATE-NOT-SAVED-59](../../bugs/WORLD-OBJECT-STATE-NOT-SAVED-59.md)).

### The inventory and the debug commands

- **The item information box shows an item as the original's tooltip does,** and **one action rule serves every
  inventory item,** with a notice that says what was done (dev5)
  ([INVENTORY-ITEM-INFO-67](../../bugs/INVENTORY-ITEM-INFO-67.md),
  [INVENTORY-USE-NO-RESULT-NOTICE-72](../../bugs/INVENTORY-USE-NO-RESULT-NOTICE-72.md); [the inventory](../../INVENTORY.md)).
- **`dbg vanish`** makes the player unseen for clean shots (dev5); **`dbg npcgallery method N`** shows an actor's model of
  each reduction method (dev3); **`dbg palette set`** (dev7), **`dbg jump`** (dev8) and **`dbg aw nerevarine`** (dev6)
  ([the console commands](../../AMIWIND_CONSOLE_COMMANDS.md)).

### Seen in play

Checked in a played game or a scripted session during the version, each recorded on its register entry:

- Lava's harm with the red view and god mode, on the v0.0.72-dev1 image; the class choice of character creation and
  the held light, closed as seen working on 5 December.
- Levitate, Restore Health, Fortify Alteration and Water Walking with its refusal deep under water, on the
  v0.0.72-dev7 image; a Bound Dagger through a quick save and load, and Detect Animal marking two scribs, each with its
  change's own engine on the v0.0.72-dev8 image; a book read from the inventory asking its script first, on the
  v0.0.72-dev9 image.
- The game no longer stopping when Dagoth Ur is struck down, Dagoth Ur staying in the Facility Cavern and the Heart no
  longer swinging, closed as seen working on 6 December after the v0.0.72-dev5 build; Akulakhan drawn from the ledge,
  measured on the v0.0.72-dev6 image with the floor set by hand; and the whole ending played through in a scripted run
  on the v0.0.72-dev8 image: the Heart Ring taken through the turned spherical doors, the Ring of Azura drawn and taken,
  the chamber's collapse playing, and Wraithguard's state kept after changes of area.
- A person's face held steady in the idle animation: the byte grid, the 16-bit grid and the rigid head compared in play
  on a close view of one person, with its change's own engine on the v0.0.72-dev7 image; only the rigid head kept the
  face steady.

## Builder and tools

- **Building the game needs far less memory** (dev1, dev7): the outdoor world stage keeps one frame at a time (6.7 GiB
  at its peak instead of 25.5 GiB), so a computer with 32 GB of memory builds every stage without swap; every build
  checks its memory in its first minute from the newest measurements (`python3 tools/memory_need.py check`), and the
  memory plan gives each stage the workers its newest figures allow
  ([BUILD-TESTER-32GB-OOM-67](../../bugs/BUILD-TESTER-32GB-OOM-67.md),
  [BUILD-MEMNEED-STALE-HISTORY-72](../../bugs/BUILD-MEMNEED-STALE-HISTORY-72.md);
  [the Linux build guide](../../LINUX_BUILD.md#how-much-memory-a-build-needs)).
- **Build units are keyed by the data each one reads** (dev2, dev3, dev8): a changed visual recipe row, a gallery profile
  row or a face override row re-bakes only the units that read it, and the actor reduction methods count in a unit's key
  only for a model that uses one other than method 1
  ([BUILD-UNIT-KEYS-REACH-64](../../bugs/BUILD-UNIT-KEYS-REACH-64.md); [the build cache](../../BUILD_CACHE.md)).
- **Faster steps** (dev5, dev7): the outdoor converter's stair units made once each, the image step's actor ground check
  on the map workers, the guard torch section on its workers, the reuse check hashing in worker processes, and the actor
  library starting once the census has passed, so a creature that fails its checks stops a build about 8 minutes in
  instead of about 35.
- **Every placed object is counted against the build** (dev2 to dev8): of 357,692 placed in the three game files, the
  count names each one the build leaves out with its reason, and every placed light is matched with the light bake that
  lights it ([world object parity](../../performance/WORLD_PARITY.md)).
- **Actor models** (dev3, dev6): an outer hull check of every actor model after each stage that makes them, the options
  `--actor-hull-stop` and `--mesh-seam-stop`, a gallery stage that bakes the reduction methods side by side for test
  builds (`--actor-methods`), and a stop on the cliff racer's whole model in every frame of its animation table, with no
  warning mode ([LOOKBOOK-CLIFF-RACER-NOT-ENFORCED-72](../../bugs/LOOKBOOK-CLIFF-RACER-NOT-ENFORCED-72.md)).
- **Early checks in a build's first minute** for the hot oil table (dev3), every model with an animation rate of its own
  (dev7), the palette sets (dev7) and, right after the CHIM world stage, the bracket fungi's seats (dev5).
- **A version that opens after a published release moves its release pins together** (dev2)
  ([VERSION-BUMP-TOOLKIT-HEADER-67](../../bugs/VERSION-BUMP-TOOLKIT-HEADER-67.md)).
- **The bug register shows each entry's status and since when,** and every entry names the part of the game it belongs
  to (dev7); the feature tree follows parts of a feature, and four systems are marked partial with what is missing (dev6)
  ([the roadmap](../../ROADMAP.md); [the game features](../../GAME_FEATURES.md)).
- **What this release rebuilds.** Against the v0.0.72-dev10 build and with that build's settings, measured from the
  stage keys without a build: four of 55 stages rebuild. The engine and the image rebuild, as in every build; the CHIM
  interiors for the 8 MiB packs; and the actors' ground contact stage, whose key reads the same interior store code. No
  stage of the creature and NPC models, the residents, the item models, the terrain, the towns or the world interface
  re-keys.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this release

The [checklist of v0.0.71](RELEASE-v0.0.71.md#in-game-checklist-for-this-release) stands. The commands and places of each
item below are in the checklist of the snapshot named beside it. Switch on the developer commands first (`developer 1`).
Pictures in first person (`dbg setpov 1`), aimed at the subject. Parts seen in play are said above; the rest has not
been seen in play on a release image:

- **Large rooms load faster.** From Seyda Neen, enter Akulakhan's Chamber, the Ashunartes Shrine and Tel Uvirith's Tower
  Dungeon: report the time on the loading screen until the scene is ready, and anything missing in the room.
- **Magic** ([dev8](RELEASE-v0.0.72-dev8.md#in-game-checklist-for-this-snapshot),
  [dev9](RELEASE-v0.0.72-dev9.md#in-game-checklist-for-this-snapshot)). Each spell shows its own look; Bound weapons and
  armour come and go; Detect Animal, Key and Enchantment mark the local map; Night Eye brightens a dark cave; Paralyze,
  Absorb, Dispel, Swift Swim, Spell Absorption and the shields act; a diseased creature's blow passes its disease on;
  Calm, Frenzy and Demoralize change a fight.
- **The jump and the fall** ([dev6](RELEASE-v0.0.72-dev6.md#in-game-checklist-for-this-snapshot)). Jump at low and high
  Acrobatics, run and jump, fall from a height, levitate; `dbg jump` prints the terms.
- **The end of the main quest** ([dev6](RELEASE-v0.0.72-dev6.md#in-game-checklist-for-this-snapshot),
  [dev7](RELEASE-v0.0.72-dev7.md#in-game-checklist-for-this-snapshot)). `dbg aw nerevarine`, then the first chamber, the
  Heart's chamber in its dark red, Akulakhan from the ledge, the collapse and the way out.
- **Effects** ([dev5](RELEASE-v0.0.72-dev5.md#in-game-checklist-for-this-snapshot),
  [dev10](RELEASE-v0.0.72-dev10.md#in-game-checklist-for-this-snapshot)). The waterfall mist, spray, steam, smoke and
  bubbles where the original has them; the see-through smoke; the lava and river steam sparks beside the steam of the
  Dome of Serlyn and Akulakhan's Chamber.
- **Rooms and bodies** ([dev2](RELEASE-v0.0.72-dev2.md#in-game-checklist-for-this-snapshot),
  [dev8](RELEASE-v0.0.72-dev8.md#in-game-checklist-for-this-snapshot)). The rooms' small decorations, Seyda Neen's
  lanterns, a looted body drawn without what was taken, the shrine's shelf items on their shelf, a face in close view.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The Known lists of the ten snapshots stand, except what is fixed above. Still open, among others:

- **The character and creature models are today's and do not pass the model shape check; they ship as an exception, by
  the maintainer's decision.** No reduction, geometry check or stop of the bake changed since v0.0.72-dev8. The check of
  a reduced model's outer measurements against the original failed 102 of the 106 models it measured in the v0.0.72-dev7
  build; the pack guar fails it too, measured on the model it ships (v0.0.72-dev7). The builder stops on a model in two
  cases only, the cliff racer's whole-model check and a model that measures worse than its recorded outer-hull row; the
  bake's seam stop and the character body check report without stopping the build, so models with openings, broken
  joins or thinned limbs reach the game. Two open
  items carry the work: a normal build stops on an actor model whose geometry fails its checks, and a warning or a
  recorded baseline is never the default acceptance; and the actor model reduction keeps every surface closed and every
  neighbouring part joined, picks the cheapest result that does so, and reports a model whose budget cannot be met that
  way instead of loosening either rule
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md),
  [MESH-REDUCTION-SEAMS-62](../../bugs/MESH-REDUCTION-SEAMS-62.md),
  [ACTOR-MODELS-WORSE-THAN-V067-72](../../bugs/ACTOR-MODELS-WORSE-THAN-V067-72.md)).
- **The character bake can drop a head's minimum share without a message:** when it does not fit beside a hair kept
  whole, the budget is split again without the minimum and the head falls to a few dozen triangles. Seen in a branch's
  count; its effect on the shipped characters is not measured yet
  ([NPC-HEAD-FLOOR-DROPPED-SILENTLY-72](../../bugs/NPC-HEAD-FLOOR-DROPPED-SILENTLY-72.md)).
- **A flat dark panel stands beside an Imperial woman's ear** in a close view of her face in the model gallery
  ([NPC-FLAT-PANEL-BESIDE-HEAD-72](../../bugs/NPC-FLAT-PANEL-BESIDE-HEAD-72.md)).
- **The opening journey test fails its autosave check now and then:** when a small slaughterfish resumes its fight on
  arrival in Seyda Neen, the game holds the autosave while the fight lasts and writes it at a later map change, as its
  rule says, and the test counts the held save as a failure. It is a fault of the test, not of the game
  ([JOURNEY-AUTOSAVE-HELD-BY-FIGHT-FAILS-72](../../bugs/JOURNEY-AUTOSAVE-HELD-BY-FIGHT-FAILS-72.md)).
- **Large rooms still take seconds to load,** and the faster loads above are measured on test builds, not yet in play on
  this image; the entry stays open until they are seen
  ([ROOM-FIRST-LOAD-SLOW-67](../../bugs/ROOM-FIRST-LOAD-SLOW-67.md)).
- **Magic not finished:** a spell cast by a person or creature keeps acting after the caster dies, only an Absorb ends
  ([MAGIC-DEAD-CASTER-SPELLS-KEEP-ACTING-72](../../bugs/MAGIC-DEAD-CASTER-SPELLS-KEEP-ACTING-72.md)); a game saved while
  an Absorb with its caster is active cannot be read whole by an earlier build
  ([SAVE-EFFECTS-V4-LOST-IN-OLDER-BUILD-72](../../bugs/SAVE-EFFECTS-V4-LOST-IN-OLDER-BUILD-72.md)); a person or creature
  carries a bound armour piece without wearing it; the Detect marks are plain squares, not the game's icons; and the
  werewolf form's refusal sounds, quick keys and view are still missing
  ([WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69](../../bugs/WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69.md)).
- **The end of the main quest:** Azura's spirit is drawn solid, without her fade
  ([AZURA-SPIRIT-NO-FADE-72](../../bugs/AZURA-SPIRIT-NO-FADE-72.md)); in the fight with Dagoth Ur's first form two sprites
  of his spell are left out, and his death effect is drawn unlike the original's
  ([SPRITE-BAD-TYPE-THREADED-56](../../bugs/SPRITE-BAD-TYPE-THREADED-56.md),
  [FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72](../../bugs/FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72.md)); the collapse's entry
  stays open until its fix is seen in play
  ([ENDGAME-CHAMBER-COLLAPSE-63](../../bugs/ENDGAME-CHAMBER-COLLAPSE-63.md)).
- **Effects not finished:** the sparks and ash of torches, sconces, braziers and fire pits are not drawn, nor their smoke
  indoors ([TORCH-PARTICLES-NOT-DRAWN-72](../../bugs/TORCH-PARTICLES-NOT-DRAWN-72.md)); the steam's sprites beside the
  thrown sparks are shown by a replay and a test, not yet in play; the smoke puffs may be hard to see against a grey sky.
- **Only the player gets the original's jump and fall;** people, creatures and dropped items still fall at the earlier
  speed ([PHYSICS-GRAVITY-SCALE-36](../../bugs/PHYSICS-GRAVITY-SCALE-36.md)).
- **The palette sets change no colour yet,** and **Mournhold's districts give no light from their lamps, lanterns and
  light sources** ([DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72](../../bugs/DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72.md)).
- **Every book, note, letter and scroll opens in one plain one-page reader,** where the original has a scroll window and
  a two-page book window ([READER-ONE-VIEW-NO-SCROLL-WINDOW-72](../../bugs/READER-ONE-VIEW-NO-SCROLL-WINDOW-72.md)).
- **Found in v0.0.72 and still open,** among others: lines of the race window's stats box drawn close enough to touch
  with the image's own fonts ([CHARGEN-LINES-TOUCH-IMAGE-FONT-72](../../bugs/CHARGEN-LINES-TOUCH-IMAGE-FONT-72.md)); a
  person fighting the player shows the greeting subtitle
  ([COMBAT-NPC-GREETING-SUBTITLE-72](../../bugs/COMBAT-NPC-GREETING-SUBTITLE-72.md)); an item put into a container loses
  its own condition and charge ([CONTAINER-ITEM-OWN-STATE-LOST-72](../../bugs/CONTAINER-ITEM-OWN-STATE-LOST-72.md)); the
  carried load rises while items are dropped
  ([INVENTORY-LOAD-RISES-ON-DROP-72](../../bugs/INVENTORY-LOAD-RISES-ON-DROP-72.md)); a body's loot window stays open
  after a save and a load ([LOOT-WINDOW-OPEN-AFTER-LOAD-72](../../bugs/LOOT-WINDOW-OPEN-AFTER-LOAD-72.md)); and GetPos on
  a person reads the old place after Position has moved them
  ([MWSCRIPT-GETPOS-STALE-AFTER-POSITION-72](../../bugs/MWSCRIPT-GETPOS-STALE-AFTER-POSITION-72.md)).
- Every other open entry is in the [bug tracker](../../BUGS.md).
