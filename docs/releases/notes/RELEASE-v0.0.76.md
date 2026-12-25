# AmiWind v0.0.76: Groove Is In The Heart Chamber

_Last updated with AmiWind v0.0.76 (24 December 2026)._

Release, 24 December 2026. Running on CHIM Engine v0.2.2. Previous release: [v0.0.75: Waiting For The Nerevarine](RELEASE-v0.0.75.md). Made from the
fourth snapshot of the version with only the version and the documents changed. The four snapshots are
[v0.0.76-dev1](RELEASE-v0.0.76-dev1.md), [dev2](RELEASE-v0.0.76-dev2.md), [dev3](RELEASE-v0.0.76-dev3.md) and
[dev4](RELEASE-v0.0.76-dev4.md). The emulator presets are `AmiWind-v0.0.76-FS-UAE.fs-uae` and
`AmiWind-v0.0.76-WinUAE.uae`, both with 32 MB of Fast RAM.

The version is titled Groove Is In The Heart Chamber.

## What v0.0.76 is

The version is about the end of the main quest in Akulakhan's Chamber, and about the game keeping to the original's rules
in the places around it: fights and magic, followers and people who wander, saves that survive a change of build, and
the memory of a long game. Beside it the automated playthrough of the main quest is written to its end, and the builder
and the Toolkit are faster and say more about what runs. No space is new. The [roadmap](../../ROADMAP.md) follows it.

The changes are made and checked by the native and Python tests. None of the version's changes has been seen in play
yet, and the main quest has not been played to its end in the honest automated run; the sections below say so where it
matters.

## New

### The end of the main quest

- The Heart of Lorkhan takes the player's blow, so a strike at it from the bridge before it reaches it
  ([HEART-TAKES-NO-BLOW-75](../../bugs/HEART-TAKES-NO-BLOW-75.md)).
- Dagoth Ur keeps fighting from his balcony: a fighter's harmful spell that lands on the player counts as its attempt to
  hit, as in the original ([DAGOTH-UR-NO-ATTACK-NO-FOLLOW-75](../../bugs/DAGOTH-UR-NO-ATTACK-NO-FOLLOW-75.md)).
- The Heart of Lorkhan's four shells, the rays and glows of its death and its ten bursts are drawn from the model's own
  keys ([HEART-EFFECT-SHELLS-OPAQUE-64](../../bugs/HEART-EFFECT-SHELLS-OPAQUE-64.md),
  [HEART-DEATH-LIGHT-BURST-MISSING-72](../../bugs/HEART-DEATH-LIGHT-BURST-MISSING-72.md)).
- A large room's fog and draw distance can be chosen in play: `dbg fog room density` and `dbg fog room floor`
  ([HEART-CHAMBER-FPS-NO-FOG-75](../../bugs/HEART-CHAMBER-FPS-NO-FOG-75.md)). At their defaults the game draws as before.

### Fights, magic and creatures

- First-person arms play the chop, slash or thrust the player's move chooses, as the third-person body does
  ([ATTACK-TYPE-ANIMS-62](../../bugs/ATTACK-TYPE-ANIMS-62.md)).
- Every fighter weighs its weapons, its flight and its load by its own stats, as the original does.
- Command Creature and Command Humanoid, Cure Corprus Disease, Reflect, Disintegrate Weapon and Armor and the burst of an
  area effect around a hit follow the original more closely.
- Raised and lowered attributes and skills count in play, potions of one kind add up, a spell cast again renews, and a
  Fortify effect that ends leaves the stat as it was
  ([PLAYER-FORTIFY-END-AS-DAMAGE-61](../../bugs/PLAYER-FORTIFY-END-AS-DAMAGE-61.md)).
- The scale of a creature's or person's record, and a race's height, reach the drawn model and the collision box
  ([CREATURE-SCALE-NOT-HELD-66](../../bugs/CREATURE-SCALE-NOT-HELD-66.md)).
- Hostile creatures in the wild attack when the ground between them and the player is open, instead of fleeing
  ([CREATURE-HOSTILE-FLEES-67](../../bugs/CREATURE-HOSTILE-FLEES-67.md)).
- A guard chasing the player for a crime takes nobody's side, so two guards no longer fight each other
  ([GUARDS-FIGHT-EACH-OTHER-65](../../bugs/GUARDS-FIGHT-EACH-OTHER-65.md)).
- A person's weapon and shield wear and break.
- A rest or a wait is refused for an enemy within the range where actors are processed, and no longer for one anywhere in
  the area ([REST-REFUSED-AT-ANY-DISTANCE-76](../../bugs/REST-REFUSED-AT-ANY-DISTANCE-76.md)).
- A new character's starting spells follow the original's rule
  ([PLAYER-START-SPELLS-NOT-KNOWN-61](../../bugs/PLAYER-START-SPELLS-NOT-KNOWN-61.md)).

### People, followers and orders

- Creatures and people follow the behaviour package lists of their records: travel, follow, escort and activate
  ([ACTOR-PACKAGES-NOT-HELD-66](../../bugs/ACTOR-PACKAGES-NOT-HELD-66.md)).
- A follower walks the player's trail, keeps to the player's level, keeps up by the original's distances and passes a door
  with the player ([FOLLOWER-FALLS-BEHIND-ON-WALK-74](../../bugs/FOLLOWER-FALLS-BEHIND-ON-WALK-74.md)).
- People with no path grid point near them wander to spots near their start by the original's rule
  ([AMBIENT-WANDER-NEAR-START-NEVER-WALKS-75](../../bugs/AMBIENT-WANDER-NEAR-START-NEVER-WALKS-75.md)).
- Standing people no longer shake in place
  ([STANDING-NPC-RAPID-SHAKE-73](../../bugs/STANDING-NPC-RAPID-SHAKE-73.md)).
- SetHello, ModHello, SetFlee and ModFlee reach the actor they name, and a Hello is kept whole up to 65,535
  ([MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68](../../bugs/MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68.md)).
- A levelled list that names people places them where the original does, in Old Mournhold and on Solstheim
  ([LEVELLED-LISTS-NPC-ENTRIES-GIVE-NOTHING-76](../../bugs/LEVELLED-LISTS-NPC-ENTRIES-GIVE-NOTHING-76.md)).

### Saves and scripts

- A save made by another build keeps its characters' changes and who is dead (SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76).
- A death script runs once, and not again after a load (MWSCRIPT-ONDEATH-AGAIN-AFTER-LOAD-76).
- Scripts see a change of place on every step from one outdoor cell to the next, a loaded save no longer counts as one,
  and a started script reads it only when the player's cell changed in that frame
  ([MWSCRIPT-CELLCHANGED-OUTDOOR-STEP-68](../../bugs/MWSCRIPT-CELLCHANGED-OUTDOOR-STEP-68.md),
  [MWSCRIPT-CELLCHANGED-ON-LOAD-75](../../bugs/MWSCRIPT-CELLCHANGED-ON-LOAD-75.md),
  [MWSCRIPT-CELLCHANGED-STARTSCRIPT-FIRST-RUN-76](../../bugs/MWSCRIPT-CELLCHANGED-STARTSCRIPT-FIRST-RUN-76.md)).
- Journal topic pages keep an entry as it was said
  ([JOURNAL-TOPIC-PAGES-VALUES-AT-READ-67](../../bugs/JOURNAL-TOPIC-PAGES-VALUES-AT-READ-67.md)).

### Windows, maps and the screen

- The loot window has Dispose of Corpse and a count box for stacks, and its buttons sit in one row with each label inside
  its frame ([CORPSE-DISPOSE-MISSING-65](../../bugs/CORPSE-DISPOSE-MISSING-65.md),
  [LOOT-STACK-TAKEN-ONE-BY-ONE-76](../../bugs/LOOT-STACK-TAKEN-ONE-BY-ONE-76.md),
  [LOOT-WINDOW-LAYOUT-60](../../bugs/LOOT-WINDOW-LAYOUT-60.md)).
- The map of a room is a picture of the room from above, textured, with a soft edge to the unexplored part, turned by the
  room's north marker ([INTERIOR-MAP-SPLIT-INTO-GRID-75](../../bugs/INTERIOR-MAP-SPLIT-INTO-GRID-75.md)).
- The inventory's key line names the action each kind of item has and never offers equip on a potion, an ingredient or a
  book. The alchemy window has a picture layout beside the text layout.
- The travel menu takes the pointer, lights the row under it and shows no status bars behind it
  ([TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73](../../bugs/TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73.md)).
- The battle music ends when the fight is over: a fighter more than 7,168 units away no longer counts, and one that fled
  holds it for 10 seconds at most ([COMBAT-MUSIC-NEVER-ENDS-65](../../bugs/COMBAT-MUSIC-NEVER-ENDS-65.md)).
- A sprite tree fades into the fog as one, down to the ground
  ([TREE-VIEW-FLOAT-38](../../bugs/TREE-VIEW-FLOAT-38.md)).
- A dead body lies along the ground on a slope, and Red Mountain keeps its blight
  ([CORPSE-SINKS-INTO-GROUND-70](../../bugs/CORPSE-SINKS-INTO-GROUND-70.md),
  [SKY-REDMOUNTAIN-BLUE-44](../../bugs/SKY-REDMOUNTAIN-BLUE-44.md)).
- The two Nord window models are drawn as models again in Seyda Neen's houses
  ([SEYDA-HOUSE-WINDOWS-LOST-IN-REDUCTION-76](../../bugs/SEYDA-HOUSE-WINDOWS-LOST-IN-REDUCTION-76.md)), and the cave
  Addamasartus holds its 19 placed lights.
- A room's floor holds under its rocks and boulders, mostly in the ice caves of Solstheim.
- The sounds of an item taken, a container's take and put, alchemy, spells and dialogue are played as the original plays
  them.

### Memory and speed

- Animation tables no model uses are given back at every map change, so the free Fast RAM no longer falls with every new
  kind of creature or person met, and a freed slot takes the next kind
  ([FAST-RAM-FALLS-ON-REPEATED-VISITS-75](../../bugs/FAST-RAM-FALLS-ON-REPEATED-VISITS-75.md),
  [ANIM-TABLE-SLOTS-RUN-OUT-76](../../bugs/ANIM-TABLE-SLOTS-RUN-OUT-76.md)).
- The renderer's tables and the start take 59,392 bytes less.
- Each view keeps its own list of still objects, so a window held over the world no longer fills the list of things to
  draw again ([VISEDICT-LIMIT-ULUMMUSA-DEATH-71](../../bugs/VISEDICT-LIMIT-ULUMMUSA-DEATH-71.md)).
- A frame does less work: faces off one side of the view are left out early, the renderer's edge search and span tests
  skip work that cannot change the picture, and a fight no longer reads every model again on each frame. Each is a saved
  setting, on by default, and draws the same picture.

### The automated playthrough and the debug tools

- The main quest's playthrough is written to its end: rungs 80 to 83 take the player on foot from Ghostgate into Dagoth
  Ur's citadel, to the Heart and out of Akulakhan's Chamber to Azura. Written is not played
  ([the main quest's page](../../macros/quest-main.md)).
- The rides of rungs 30 to 33 are judged by the gold that left the purse, the census office's dagger is readied before
  the first road leg, the Tribunal ladder has its levelling block and paid lessons, and a quest fight or cast passes only
  on the player's own kill or the effect read on the player.
- A rung that rests or reads may stand in for the player only within the use key's reach, and the macro checker classes
  every debug line that stands in for the player, so a rung that sets state is never counted as played.
- The debug tools record and play routes, the mouse and chains of macros; a script browser lists the macros by title;
  `dbg soundlog`, `dbg mwscript global`, `dbg savecheck list`, `dbg inventory keys` and `dbg combat music` read the game's
  state back.

### The builder and the Toolkit

- A build makes the same scene palette on every machine, and a clean-room palette is a second choice
  ([BUILD-PALETTE-RAMP-PILLOW-VERSION-75](../../bugs/BUILD-PALETTE-RAMP-PILLOW-VERSION-75.md)).
- A build is faster: the visibility units are keyed by what their sight lines read, a stage after one with other outputs
  is kept when it read none of the files that differ, and the image step's early checks run before the first stage
  ([BUILD-CHIM-PVS-FULL-RECOMPUTE-HOURS-76](../../bugs/BUILD-CHIM-PVS-FULL-RECOMPUTE-HOURS-76.md)).
- The flora and fauna census is a build check, and a build without it stops
  ([FLORA-FAUNA-PARITY-SWEEP-76](../../bugs/FLORA-FAUNA-PARITY-SWEEP-76.md)).
- The Toolkit's header says what runs now, and its Dev Tracker shows the bug register as one table with the stale
  entries' review and a History tab.

## Seen in play, and not yet

Nothing of the version has been seen in play. The changes are tested outside the game, and the release image goes through
the automatic start, map, journey and look book checks. These have not been seen in play on this version yet:

- the Heart of Lorkhan taking the player's blow, and Dagoth Ur's fight from his balcony;
- the main quest's rungs 80 to 83, and the quest played from its first step to its last in one game;
- a save made by an earlier build loaded in this one;
- the loot window, the room maps, the travel menu and the inventory's key line;
- followers, wandering people and hostile creatures in the wild.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM, and both emulator presets are set to it. With less memory parts of the game run, but
that is below the requirement.

## In-game checklist for this release

The checklists of [v0.0.75](RELEASE-v0.0.75.md#in-game-checklist-for-this-release),
[v0.0.76-dev1](RELEASE-v0.0.76-dev1.md#in-game-checklist-for-this-snapshot),
[v0.0.76-dev2](RELEASE-v0.0.76-dev2.md#in-game-checklist-for-this-snapshot),
[v0.0.76-dev3](RELEASE-v0.0.76-dev3.md#in-game-checklist-for-this-snapshot) and
[v0.0.76-dev4](RELEASE-v0.0.76-dev4.md#in-game-checklist-for-this-snapshot) stand. The first checks to make:

- Cross the bridge to the Heart of Lorkhan in Akulakhan's Chamber and strike it: each blow lands, and Dagoth Ur's spells
  keep coming while the player stands below his balcony.
- Load a save made by v0.0.76-dev3 or earlier: a creature killed before the save stays dead.
- Open the local map in the Census and Excise Office in Seyda Neen: a picture of the room from above, with no grid lines.
- Search a body in the open: Close, Take All and Dispose of Corpse sit in one row, and a stack asks how many.
- Walk a long way with a follower and through a door: it keeps up and passes the door with the player.

## Known in this build

The Known lists of [v0.0.75](RELEASE-v0.0.75.md#known-in-this-build) and of the four snapshots stand, except for the
changes of this version that are to be tested. Also open:

- The character and creature models do not pass the model shape check yet and ship as an exception, and their shape checks
  still only warn, as since v0.0.72
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
- In Akulakhan's Chamber the floor in front of the Heart of Lorkhan was changed in v0.0.75; its entry stays open until it
  is seen holding in play ([HEART-CHAMBER-FLOOR-FALL-THROUGH-75](../../bugs/HEART-CHAMBER-FLOOR-FALL-THROUGH-75.md)).
- The fixes for the Heart taking the player's blow and for Dagoth Ur's fight are fixed in source and not yet seen in play
  ([HEART-TAKES-NO-BLOW-75](../../bugs/HEART-TAKES-NO-BLOW-75.md),
  [DAGOTH-UR-NO-ATTACK-NO-FOLLOW-75](../../bugs/DAGOTH-UR-NO-ATTACK-NO-FOLLOW-75.md)).
- The frames get longer while a window or the console stays open outdoors: the fix is in this version and not yet seen in
  play ([VISEDICT-LIMIT-ULUMMUSA-DEATH-71](../../bugs/VISEDICT-LIMIT-ULUMMUSA-DEATH-71.md)).
- The frame rate drops on the opening ship and at the docks on the Raspberry Pi 4B
  ([PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73](../../bugs/PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73.md)).
- The main quest is not yet played to its end in the honest automated run.
