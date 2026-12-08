# AmiWind v0.0.72-dev8 (in development)

_Last updated with AmiWind v0.0.72-dev8 (8 December 2026)._

Development snapshot, 8 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.71: The Wolf Is Loose](RELEASE-v0.0.71.md); previous snapshot: [v0.0.72-dev7](RELEASE-v0.0.72-dev7.md).

The eighth snapshot of v0.0.72 (title to come). It carries a person's head drawn as one rigid piece by default, so the
face no longer bends in the idle animation; smoke puffs drawn see-through in their emitter's own colour; the mist,
censer and steam effects of the kept statics and lights; each spell's look following its own effect again; a table of
all 143 magic effects with the Shield and Charm effects counted where the original counts them and Calm, Frenzy,
Demoralize, Rally and Turn Undead changing Fight and Flee; the placed items of 268 rooms back in their places and the reach to
them measured as the reference engine measures it; a worn item's script run once; and build units keyed by the data
each one reads. Its emulator presets, `AmiWind-v0.0.72-dev8-FS-UAE.fs-uae` and `AmiWind-v0.0.72-dev8-WinUAE.uae`, both
start with 32 MB of Fast RAM, which the game needs. Each change below is fixed in the source and covered by tests and
the gates of its commits. No v0.0.72-dev8 image existed when these notes were written, so nothing of this snapshot was
seen in the emulator on its own image; what was seen in play with a change's own engine on the v0.0.72-dev7 image is
named at the change. The checklist lists what to look at.

## New since v0.0.72-dev7

### People and creatures

- **A person's head is drawn as one rigid piece, by default.** In the original a person's head and hair hang on the
  head bone alone and move with it as one piece. The posed frame rounded each vertex to its own grid step, so the
  points of a face moved against each other from one pose to the next: on one shipped person in the idle loop, up to
  0.21 units, about 8 pixels in a close view. Every vertex that hangs on the head bone alone is now drawn from its
  stored rest position through the head bone's own matrix, never rounded to the grid; a speaking mouth and a lent face
  move on the same points, and the rest of the body is drawn from the grid as before. It applies to the people's tables
  (the shared humanoid table, the tables appended to it and the beast table); a creature's own skeleton keeps its grid.
  It costs 1,568 bytes and changes no stored model. The maintainer compared the byte grid, the 16-bit grid and this
  method on a close view of a face in the idle animation in play, on one person with this change's engine on the
  v0.0.72-dev7 image, and only this one kept the face steady. The setting is `aw_rigidhead` (`dbg rigidhead`), on by
  default; `aw_rigidhead 0` draws the whole body from the grid as before. It is a drawing setting of its own, not one
  of the numbered reduction methods of the build, which decide how a model is reduced when it is baked
  ([NPC-FACE-POINTS-WOBBLE-IN-IDLE-72](../../bugs/NPC-FACE-POINTS-WOBBLE-IN-IDLE-72.md);
  [modular NPCs](../../MODULAR_NPCS.md#a-persons-head-drawn-as-one-piece-v0072)).
- **The 16-bit posing grid, off by default.** The setting `aw_pose16` poses skeletal actors on a grid of 257 steps in
  each byte step, from a pool of 32, then 16 slots (769 KiB at 32), and falls back to the bytes when the memory is not
  there; a refused pool is asked for again at the next map change. On a test claw thinner than one byte step, posed at
  five frames and decoded as the renderer draws it, it keeps every cut's width, depth and section area within 5 % of
  the source's, where the byte grid flattens the claw below the geometry verdict's line (`tests/test_skel_native.py`).
  The stored model and its format are unchanged. It stays off (`aw_pose16 0`); for a face it is not the answer, the rigid head above is. Its
  default for the rest of the body is set from numbers measured in play and on the bench, not yet taken
  ([SKEL-POSE-GRID-THINS-LIMBS-68](../../bugs/SKEL-POSE-GRID-THINS-LIMBS-68.md)).

### Effects

- **Smoke puffs are see-through, in their emitter's own colour.** The smoke table's puffs (chimneys, fires, vents, the
  volcanoes' steam) were drawn opaque in the puff sprite's own grey-blue, every emitter alike. They are now drawn with
  the effect kinds' drawing, hidden pixel by pixel behind nearer surfaces, and see-through: each texel tints the colour
  behind it toward the emitter's colour, two thirds in the first half of a puff's life and one third in the second, a
  steam puff one third all its life. An emitter's colour is its particle texture's mean colour times the mean of its
  colour keys. The puffs keep their age, frame, growth and rise; `dbg atmos status` prints their time a frame and their
  counts. A first look with this change's engine on the v0.0.72-dev7 image found them hard to see against a grey sky:
  they are to be checked on this image
  ([SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72](../../bugs/SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72.md)).
- **The mist, censers and steam of kept statics and lights are drawn.** The mist statics of tombs and caves, the censer
  lights, the steam of the four cave pools, and the Dwemer fitting, corridor pipes, transmission, dynamo and belt drive
  now have effect rows in their rooms, each drawn as a design variant of its kind (mist, spray or steam) made after the
  kind's own design. A row of a kind's own design is the same as before, and DemoWind keeps its looks. The bake's effect
  tables grew to hold the new designs; that is measured in the bake only, not in play yet. None of these looks has been seen in play: to be checked on this image. Sotha Sil's lamp sparks and a
  few other particle objects are still open
  ([PARTICLE-STATICS-LIGHTS-NOT-DRAWN-72](../../bugs/PARTICLE-STATICS-LIGHTS-NOT-DRAWN-72.md);
  [the world effects checklist](../../WORLD_EFFECTS.md)).
- **The world census judges an effect by what it draws.** An effect route counts as drawn only where its rows draw
  something in the image's own effect frames, and the smoke table is matched at each smoke or steam emitter of a model;
  a kept model whose particles no route draws is listed as a gap. A census run without the game data, which cannot tell
  a smoke row at a placement's origin from that model's own emitter, credits such a row only to a placement no other
  route carries ([the world census](../../performance/WORLD_PARITY.md);
  [CENSUS-EFFECT-ROW-DRAWS-NOTHING-72](../../bugs/CENSUS-EFFECT-ROW-DRAWS-NOTHING-72.md)). A new
  [world effects checklist](../../WORLD_EFFECTS.md) lists each kind of animated effect, placed against drawn, and every
  method that draws or animates it, with its version and its newest sighting in play.

### Magic

- **Each spell's look follows its effect again.** The engine as compiled for the 68040 stored every effect number of the
  magic look table in the wrong place, so every look read effect 0 and a spell showed and sounded like the first look
  of its school: Spark drew Fire. The look table now reads its effect numbers and flags as whole numbers, so each effect
  with a look of its own shows it again. The same fault kept every place a script's `SetAtStart` records in its first
  slot; it now keeps each object's own place. Not seen in play yet
  ([ENGINE-FLOAT-INT-STORE-CLOBBER-72](../../bugs/ENGINE-FLOAT-INT-STORE-CLOBBER-72.md)).
- **Calm, Frenzy, Demoralize, Rally and Turn Undead change Fight and Flee.** The nine Fight and Flee effects (Calm,
  Frenzy, Demoralize and Rally for humanoids and for creatures, and Turn Undead) were kept for their duration, but
  nothing read them. Now only the effect of the target's own kind counts (the humanoid one on a person, the creature one
  on a creature, Turn Undead on an undead creature only, never the player). Frenzy raises and Calm lowers the Fight that
  decides an attack on sight; Demoralize and Turn Undead raise and Rally lowers the Flee that decides fleeing in a fight;
  both read at least 0 there, while a script's `GetFight` and `GetFlee` read them uncapped. Under Calm of its own kind
  an actor stops its fight at every update, starts none and joins no ally's fight. The rule is tested against the
  original's numbers: Frenzy 50 brings a townsperson with Fight 30 to 100 and he attacks, 49 does not; Demoralize 70
  brings the Flee to 100 and he flees, 69 does not. `dbg combat status` shows the calm refusals and the changed flee decisions. Not seen in
  play yet ([MAGIC-FIGHT-FLEE-EFFECTS-NONE-72](../../bugs/MAGIC-FIGHT-FLEE-EFFECTS-NONE-72.md)).
- **Every magic effect has its row.** A new table lists all 143 magic effects of the base game, Tribunal and Bloodmoon,
  each with its state computed from the game data, the engine's source, the reference engine and the recorded evidence;
  no state is written by hand, and a check fails when the table and the engine disagree. On this snapshot: works 2 (seen
  in play), in the engine but not checked in play 68, partial 39, missing 34
  ([magic effects, every effect](../../MAGIC_EFFECTS.md#every-effect)).
- **Levitate and Restore Health read works.** A spells session with the v0.0.72-dev7 image saw Levitate rise, hold its
  height, sink and land without damage, and Restore Health heal up to the full and not above. The same session saw a
  cast of Fortify Alteration raise Alteration by its magnitude, and Water Walking cast after a dive refused with the
  game's message, then cast at the surface and walked on
  ([the recorded sightings](../../MAGIC_EFFECTS.md#every-effect), kept in `config/magic-parity-evidence.json`).
- **A Shield effect lowers the blows its bearer takes.** Its magnitude adds to the armour rating a blow is lowered by,
  for the player and for every other fighter; a creature's rating is the Shield alone. A fighter's own Shield in the
  weapon rating it weighs against fleeing is still open, so the row stays partial. Not seen in play yet
  ([COMBAT-SHIELD-EFFECT-NO-ARMOR-61](../../bugs/COMBAT-SHIELD-EFFECT-NO-ARMOR-61.md)).
- **A Charm on the speaker counts in its disposition while it lasts.** The disposition reads the speaker's Charm, and
  saying goodbye no longer makes the charmed value the speaker's own. Not seen in play yet
  ([DIALOGUE-DISPOSITION-CHARM-ZERO-67](../../bugs/DIALOGUE-DISPOSITION-CHARM-ZERO-67.md)).

### Rooms and items

- **A room's placed items are back in their places.** A room map took its placement shift from its first scripted
  actor's position, which grounding and effect moves had shifted, so 268 of 1,323 room maps had their placed items,
  item aim and script positions off by more than one unit (Vivec, Redoran Temple Shrine, which has no such actor, by
  its whole recentring of 4096 units); the Heart Ring was drawn and aimed about 15 units under the cavern floor. The
  shift now comes from the room's own record, and `mw status` prints the room frame. Seen in a scripted session with
  this change's engine on the v0.0.72-dev7 image, in the Facility Cavern and five rooms: the Heart Ring on the cavern
  floor and taken by aim, and the shrine's shelf items on their shelf
  ([ROOM-SHIFT-ACTOR-ANCHOR-72](../../bugs/ROOM-SHIFT-ACTOR-ANCHOR-72.md)).
- **A room item's reach is measured to where the aim meets it.** When a room item's origin lies just past the
  activation reach (by at most 64 units) but the view ray enters its drawn box within the reach, with a clear line of
  sight, the item is focused and can be taken there, as the reference engine measures the activation distance to the
  hit point. Within the reach nothing changes, and dropped items still measure to their origin. Not seen in play yet
  ([FOCUS-REACH-ITEM-ORIGIN-58](../../bugs/FOCUS-REACH-ITEM-ORIGIN-58.md)).
- **A worn item's script runs once.** An item worn this session also ran its script a second time as a carried item at
  every map change, so with Wraithguard worn its global could read worn and not worn, and Keening hurt the player in
  Akulakhan's Chamber after a map change. The carried run now leaves out an item with its own instance. Not seen in
  play yet ([ITEM-SCRIPT-RUNS-TWICE-72](../../bugs/ITEM-SCRIPT-RUNS-TWICE-72.md)).

### Debugging

- **`dbg jump` prints the last jump and a jump now.** `dbg jump [status]` lists the terms the jump is computed from
  (Acrobatics, the Jump effect, the load, the run key and fatigue), the race's weight, the take-off speed up and along,
  and the flight measured: how far, how high, how long and where it ended. The terms come from the same sums the jump
  uses, and tests check them at a high Acrobatics, at half load and over the load
  ([the player's movement](../../PLAYER_MOVEMENT.md)). Not used in play yet.

### Builder changes

- **Build units are keyed by the data each one reads.** The gallery quality profiles and the three per-model tables of
  the face overrides counted whole in every key that could reach their reader, so one changed row re-keyed every NPC
  appearance, room resident, first-person part, player view unit, arena fighter and creature model. A unit now counts
  only the rows its own flow reads; units stored with the whole tables are still found under the earlier form, so the
  v0.0.72-dev7 build's units are reused without a rebuild
  ([BUILD-UNIT-KEYS-REACH-64](../../bugs/BUILD-UNIT-KEYS-REACH-64.md);
  [UNIT-KEY-WHOLE-FILE-63](../../bugs/UNIT-KEY-WHOLE-FILE-63.md); [the build cache](../../BUILD_CACHE.md)).
- **The 16-bit posing declarations have a header of their own,** so the skeleton header is the v0.0.72-dev7 one again
  and the stored creature models keep their key; no behaviour changes. The key's own fault, an error message of the
  creature table code that names the skeleton header, is still open
  ([UNIT-KEY-HEADER-NAMED-IN-MESSAGE-72](../../bugs/UNIT-KEY-HEADER-NAMED-IN-MESSAGE-72.md)).
- **The engine build refuses a decimal-to-whole-number store through the conversion's own scratch register.** On the
  68040 the compiler builds the conversion's rounding mode in a scratch register that can also be the store's address
  register, which is how the magic look table above went wrong. The engine build now reads the linked engine's
  disassembly and stops on any such store; the one other place it found, the screen height of a person's level label,
  now goes through a register first, and every engine file passes at both optimisation levels
  ([ENGINE-FLOAT-INT-STORE-CLOBBER-72](../../bugs/ENGINE-FLOAT-INT-STORE-CLOBBER-72.md)).
- **What a build of this snapshot rebuilds.** Against the v0.0.72-dev7 build, measured from the stage keys without a
  build: four stages rebuild. The engine and the image rebuild (as in every build), the world interface stage for the
  smoke colours, and the CHIM interiors for the new room effect rows; no stage of the creature and NPC models, the
  residents, the items, the terrain or the towns re-keys.
- This version's emulator presets and the Toolkit's own version line follow the version.

### Documentation

- **The bug register is brought up to date** with the entries and steps of 7 and 8 December, among them the face points
  moving in the idle animation, the room frame, the smoke puffs and the particle objects named above. These pages
  describe each fault with its status; the list is the [bug tracker](../../BUGS.md). New since v0.0.72-dev7 are also
  the actor geometry verdict's open questions (the models it cannot read, which stay unverified:
  [VERDICT-INPUTS-UNREAD-MODELS-72](../../bugs/VERDICT-INPUTS-UNREAD-MODELS-72.md); a flat limb, a part's end, the
  cut's plane and ring), magic effects still missing in part or whole (Dispel, Swift Swim, Spell Absorption, a
  fighter's Shield in its flee rating), and two builder test races. Fifteen entries whose newest step was already a
  confirmation got their closing record, and every fix the v0.0.72-dev7 build carries got its shipped step, read from
  the delivery records; a shipped step is not a confirmation in play, so each keeps its status until it is seen
  working.
- **The script features are measured against the v0.0.72-dev7 image:** 1,066 of the original game's 1,074 scripts run,
  as before, and the effect rows record the shipped step of the fix they were checked against
  ([the script features](../../MWSCRIPT_FEATURES.md)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.72-dev7](RELEASE-v0.0.72-dev7.md#in-game-checklist-for-this-snapshot) and the checklists it names
stand. Switch on the developer commands first (`developer 1`). Nothing in this list has been seen in play on this
snapshot's image, because no image of it existed when the notes were written:

- **Faces in the idle animation.** Stand close to a few people of different races, men and women, while they idle and
  while they talk: the face keeps its shape, with no points sliding against each other, and the mouth still talks.
  `dbg rigidhead` switches the method off and on for a side-by-side look. Report a head that is torn from its neck, a
  face that still moves, or a frame rate lower than with `aw_rigidhead 0`.
- **Smoke puffs.** Look at chimneys, camp fires and the volcanoes' steam by day against a grey and a blue sky, and by
  night: the puffs are see-through and tinted in their emitter's colour, not opaque grey-blue squares. Report puffs that
  cannot be seen at all, and `dbg atmos status` there.
- **Mist, censers and steam.** In a tomb or cave with mist, a room with a censer, a cave with a steaming pool and a
  Dwemer ruin with pipes and machines: each draws its own effect where the original does, and nothing in those rooms is
  slower than before.
- **Magic.** Cast Spark and a few spells of other effects and schools: each shows and sounds like its own effect, and
  Spark no longer like Fire. Cast Shield and take blows from a fighter: they do less damage than without it. Charm a
  speaker and talk: the disposition is higher while the spell lasts and back to its own value after it. Cast Calm on a
  creature that attacks: it stops fighting while the spell lasts; a strong enough Frenzy makes a peaceful townsperson
  attack, and a strong enough Demoralize makes a fighter flee (`dbg combat status` shows why).
- **Jumps.** Jump with `dbg jump` on, standing and running, lightly and heavily loaded: the readout's distance and
  height follow the load and the run key.
- **Room items.** In Balmora's Temple, the Eight Plates, the Vivec Guild of Mages and the Library of Vivec, look at items
  on tables and shelves: they rest on their surfaces, and `mw status` prints the room frame. In the Heart's cavern, take
  the Heart Ring by aim.
- **Wraithguard and Keening.** With Wraithguard worn and Keening in hand, enter Akulakhan's Chamber and change maps: the
  player is not hurt by Keening.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The [Known list of v0.0.72-dev7](RELEASE-v0.0.72-dev7.md#known-in-this-build) and the lists it names stand, except what is
fixed above. Still open from them and new, among others:

- **The creature and NPC models are not repaired yet, and their outer measurements are not enforced.** This snapshot
  changes no reduction, no geometry check and no stop of the bake: the models and the checks are those of
  v0.0.72-dev7, where the check of a reduced model's outer measurements against the original failed 102 of the 106
  models it measured, and the bake's seam stop and the character body check report without stopping the build
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
- **The black bear's claws are separate pieces beside its paws,** not attached to them, seen again on v0.0.72-dev7 with
  either posing precision; the actor mesh issue is unresolved
  ([MESH-REDUCTION-SEAMS-62](../../bugs/MESH-REDUCTION-SEAMS-62.md)).
- **A flat dark panel stands beside an Imperial woman's ear** in a close view of her face in the model gallery
  ([NPC-FLAT-PANEL-BESIDE-HEAD-72](../../bugs/NPC-FLAT-PANEL-BESIDE-HEAD-72.md)).
- **The smoke puffs may be hard to see against a grey sky;** they are judged on this image. Two chimneys in Caldera
  draw grey steam puffs although the original's texture for their smoke decodes as fully transparent, so the original
  may show no smoke there ([CHIMNEY-CLEAR-TEXTURE-DRAWN-GREY-72](../../bugs/CHIMNEY-CLEAR-TEXTURE-DRAWN-GREY-72.md)).
- **The 16-bit posing grid stays off** until its cost is measured in play and on the bench.
- **Only the player gets the original's jump and fall** ([PHYSICS-GRAVITY-SCALE-36](../../bugs/PHYSICS-GRAVITY-SCALE-36.md)).
- **The collapse of the Heart chamber is unresolved** until it is seen in play
  ([ENDGAME-CHAMBER-COLLAPSE-63](../../bugs/ENDGAME-CHAMBER-COLLAPSE-63.md)).
- **Mournhold's districts give no light from their lamps, lanterns and light sources**
  ([DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72](../../bugs/DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72.md)).
- Every other open entry is in the [bug tracker](../../BUGS.md).
