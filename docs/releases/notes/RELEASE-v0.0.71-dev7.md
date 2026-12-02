# AmiWind v0.0.71-dev7 (in development)

_Last updated with AmiWind v0.0.71-dev7 (2 December 2026)._

Development snapshot, 2 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.70: Weather The Storm](RELEASE-v0.0.70.md); previous snapshot: [v0.0.71-dev6](RELEASE-v0.0.71-dev6.md).

The seventh snapshot of v0.0.71 (title to come). It takes one fault of the whole game: in a busy scene a fighter never
swung. The opening journey's summoned guard, a copy of a Guard set to fight at Seyda Neen, stood at the player's feet
and took no health off the player, in every snapshot since v0.0.71-dev2. The engine keeps the animation state of 48
actors, and when more than 48 were driven in one update, the last ones lost their state in every update; a fighter's
weapon draw then began again each time, and a fight starts no swing under a draw. v0.0.71-dev2 let the empty creature
points of Seyda Neen roll again, as the original does, which took the town from 53 to 66 creatures. Now a fighter (or a
turned werewolf) keeps its animation state first, a state in use is never taken, and the table holds 96. The change is
fixed in the source and covered by tests and the gate of its commit. It was seen in play: the opening journey passes 50
of 50 steps again with this engine on the v0.0.71-dev6 image, where the guard takes health off the player in its fight
step. Its emulator presets, `AmiWind-v0.0.71-dev7-FS-UAE.fs-uae` and `AmiWind-v0.0.71-dev7-WinUAE.uae`, both start with
32 MB of Fast RAM, which the game needs.

## New since v0.0.71-dev6

### Fighters swing in a busy scene

- **A fighter keeps its animation state.** The state that decides which weapon pose and which swing an actor plays is
  kept per actor, as the original keeps one per actor in the scene. The table that holds them took the one seen longest
  ago when it was full, and every actor of one update is seen at the same moment, so with more than 48 actors the last
  ones of every update lost theirs: a fighter's weapon draw began again each update and it never reached its first
  swing, and a person or creature standing in a busy town looked drawn but struck nothing. Now a free place is taken
  first, then one that no actor was driven on in the last two updates, and a fighter (or a turned werewolf) takes the
  place of a resident that does not fight if there is none; a state in use is never taken. The table holds 96 instead
  of 48 (about 15 KB). The fight holds a draw only while the draw was driven in the last two updates.
- **What it fixes in play.** The opening journey's summoned guard strikes the player again in the fight step, and the
  fighters of a busy town (Seyda Neen, with 66 creatures among its people, is one) swing and move as they do in a small
  scene ([JOURNEY-STEP7-FIGHT-NO-DAMAGE-71](../../bugs/JOURNEY-STEP7-FIGHT-NO-DAMAGE-71.md)).
- **What was seen in play:** the opening journey on the v0.0.71-dev6 image with the fixed engine passed 50 of 50 steps;
  in the fight step the guard took health off the player. The fighters of other busy places have not been looked at
  one by one.
- **The table is shown.** `dbg animkit pick` prints the table: the places in use, the ones a fighter took from a
  resident, the actors sent without a state and the most actors driven in one update. The rules are in
  [Animation kit](../../ANIMKIT.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.71-dev6](RELEASE-v0.0.71-dev6.md#in-game-checklist-for-this-snapshot) stands, with those of
[v0.0.71-dev5](RELEASE-v0.0.71-dev5.md#in-game-checklist-for-this-snapshot), of
[v0.0.71-dev4](RELEASE-v0.0.71-dev4.md#in-game-checklist-for-this-snapshot), of
[v0.0.71-dev3](RELEASE-v0.0.71-dev3.md#in-game-checklist-for-this-snapshot), of
[v0.0.71-dev2](RELEASE-v0.0.71-dev2.md#in-game-checklist-for-this-snapshot), of
[v0.0.71-dev1](RELEASE-v0.0.71-dev1.md#in-game-checklist-for-this-snapshot), of v0.0.70 and of their snapshots. Switch on
the developer commands first (`developer 1`). The subject of this list is the fighters of a busy scene, so the pictures
are in first person (`dbg setpov 1`), aimed at the fighter (`dbg aim actor NAME`); `aw_combat_readout 1` shows the
combat readout and `dbg animkit pick` the table. Nothing in this list has been seen in play on this snapshot's image,
except what is said above:

- **The opening journey's fight.** In a new game past the character creation, the journey's fight step: a guard is
  summoned at Seyda Neen's centre and set to fight (`dbg aw hors 0`, press Return to close the census's map box about
  30 seconds after it, `dbg god off`, then set a guard to fight the player). The guard should draw its weapon within
  a second or two, walk up and strike, and the player's health should fall; the combat readout prints its blows.
- **The table, in Seyda Neen.** `dbg animkit pick` in the town prints the table: the places in use (more than 48 at
  the fight) and the actors left past it in the update, which should be none.
- **A fighter among many.** Start a fight with a person near the census office (`"fargoth"->startcombat player`),
  with the fists (`dbg combat loadout fists`) or a weapon: the fighter draws once and swings again and again, and does not
  start its draw anew after each blow. A guard that sees a crime does the same.
- **A werewolf in a busy scene.** After `dbg werewolf on` in the town, the people who attack the player draw and
  strike as above, and the player in werewolf form (a turned person is a fighter of the table) keeps its pose.
- **Report.** For each part: whether the fighter swung and how soon, the readout's blows, the lines of `dbg animkit pick`
  and the player's health before and after. A fighter that stands drawn and never swings, with the console lines of
  `dbg animkit pick`, is the finding.

## Known in this build

The [Known list of v0.0.71-dev6](RELEASE-v0.0.71-dev6.md#known-in-this-build) and the lists it names stand, except what
is fixed above. Still open:

- **The werewolf form's refusals are not complete:** the original also plays a werewolf sound for each refused kind, and
  refuses the quick keys and the cycling of weapons and spells with the same line; a script's Activate on a living
  person opens the talk as before. The rest key away from a bed does not yet show the original's own wait line. The camera
  keeps the player's own eye height, with no werewolf overlay or field of view, and the HUD shows no werewolf icon
  ([WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69](../../bugs/WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69.md)).
- **Night Eye and the Detect effects do nothing:** the view does not brighten and the map shows nothing detected
  ([NIGHT-EYE-DETECT-NO-EFFECT-71](../../bugs/NIGHT-EYE-DETECT-NO-EFFECT-71.md)).
- **The use key does not reach every object from a scripted session's aim,** which kept three of the werewolf's refusals
  out of the session ([USE-KEY-DEAD-IN-NOCLIP-68](../../bugs/USE-KEY-DEAD-IN-NOCLIP-68.md)).
- **A hit recovery's own travel can move a creature,** in 13 creature animation tables
  ([ACTOR-HIT-ROOT-TRAVEL-JUMP-71](../../bugs/ACTOR-HIT-ROOT-TRAVEL-JUMP-71.md)).
- **A knocked-out person's get-up is still to be seen in play;** the place where it lies was seen in a scripted session
  (Fargoth on flat ground, an alit on a slope)
  ([ACTOR-KNOCKOUT-DRAWN-AWAY-71](../../bugs/ACTOR-KNOCKOUT-DRAWN-AWAY-71.md)). The werewolf's reaction among people was
  seen in a scripted session on the v0.0.71-dev5 image (the alarm box, guards attacking, townsfolk running) and waits for
  a check in a played game ([WEREWOLF-FORM-NO-REACTION-71](../../bugs/WEREWOLF-FORM-NO-REACTION-71.md)).
- **A debug teleport typed while the player is dead is refused** with a message that no map holds the place, for places the
  image holds ([DBG-TP-WHILE-DEAD-NO-MAP-71](../../bugs/DBG-TP-WHILE-DEAD-NO-MAP-71.md)).
- **After a death in the Ulummusa mine the list of visible objects filled up** and some objects were not drawn
  ([VISEDICT-LIMIT-ULUMMUSA-DEATH-71](../../bugs/VISEDICT-LIMIT-ULUMMUSA-DEATH-71.md)).
- **Nine gauntlet hand parts stand 2.0 to 3.5 units off the arm they are worn on in third person,** on some races, and two
  gloves draw their third-person hands with 45 to 60 triangles, over the 32 the builder allows a hand: both are fixed in
  the source as far as they can be and still to be seen in play
  ([PLAYER-3P-GAUNTLET-WRIST-AT-CAP-71](../../bugs/PLAYER-3P-GAUNTLET-WRIST-AT-CAP-71.md),
  [PLAYER-3P-GLOVE-PART-OVER-CAP-71](../../bugs/PLAYER-3P-GLOVE-PART-OVER-CAP-71.md)). The other gloves and gauntlets
  were seen at the wrist in play on the v0.0.71-dev4 image.
- **Outdoor see-through faces are drawn as before:** the setting that fixes the rooms is left at the world's origin
  outdoors until the outdoor pictures are seen
  ([FENCE-PLACED-ORIGIN-68](../../bugs/FENCE-PLACED-ORIGIN-68.md)).
- **The see-through parts of tapestries, lanterns and cobwebs in rooms (v0.0.71-dev3) are still to be seen in play.**
  The hammocks' cloth and a body resting on a slope were seen in play on the v0.0.71-dev3 image
  ([HAMMOCK-CANVAS-NOT-DRAWN-70](../../bugs/HAMMOCK-CANVAS-NOT-DRAWN-70.md),
  [CORPSE-SINKS-INTO-GROUND-70](../../bugs/CORPSE-SINKS-INTO-GROUND-70.md)).
- **No outdoor creatures were met while roaming on the v0.0.70-dev7 image,** and scripted sessions did not reproduce it
  ([OUTDOOR-CREATURES-REGRESSION-66](../../bugs/OUTDOOR-CREATURES-REGRESSION-66.md)).
- **The body of the Dark Brotherhood attacker killed outdoors was empty,** where the original leaves his armour and
  weapon on it ([BODY-SEARCH-NOT-ACTOR-RECORD-70](../../bugs/BODY-SEARCH-NOT-ACTOR-RECORD-70.md)).
- **The stance check of the boot smoke does not run at the gate,** only in the delivery: the gate's own smoke image is
  older than the assembled third-person body.
- **The Bitter Coast trees are flat pictures:** bracket fungi that grow from a trunk float beside the tree, and a
  luminous russula right beside a tree often cannot be picked
  ([FUNGI-FLOATING-62](../../bugs/FUNGI-FLOATING-62.md),
  [HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47](../../bugs/HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47.md),
  [CHIM-BC-TREE-PYRAMID-BOX-47](../../bugs/CHIM-BC-TREE-PYRAMID-BOX-47.md)).
- **The third-person stances with a weapon drawn are fixed in the source and still to be seen in play**
  ([PLAYER-READY-MOVEMENT-39](../../bugs/PLAYER-READY-MOVEMENT-39.md)).
- **A person's or creature's levelled carried items are picked once when the game is built,** where the original rolls them
  by the player's level when the actor is first met
  ([ACTOR-LEVELLED-ITEMS-BUILD-PICK-70](../../bugs/ACTOR-LEVELLED-ITEMS-BUILD-PICK-70.md)).
- **Moved to v0.0.71 by the v0.0.70 release,** still open: the jagged inland shoreline
  ([INLAND-SHORE-29](../../bugs/INLAND-SHORE-29.md));
  the container window's Take All and Close buttons, with too little room above and below them
  ([LOOT-WINDOW-LAYOUT-60](../../bugs/LOOT-WINDOW-LAYOUT-60.md));
  a scripted test session that stops after a long frame, confirmed fixed once and waiting for a second confirming run
  ([SESSION-STALL-AFTER-LONG-FRAME-62](../../bugs/SESSION-STALL-AFTER-LONG-FRAME-62.md));
  the gate's boot smoke, which now and then gets no remote control after boot
  ([GATE-SMOKE-NO-REMOTE-CONTROL-60](../../bugs/GATE-SMOKE-NO-REMOTE-CONTROL-60.md));
  and seven of the builder: parts of the image step on few cores
  ([BUILD-IMAGE-UNDERUSED-32](../../bugs/BUILD-IMAGE-UNDERUSED-32.md)), its map scan and ground check
  ([BUILD-IMAGE-SCAN-GROUND-UNDERUSED-52](../../bugs/BUILD-IMAGE-SCAN-GROUND-UNDERUSED-52.md)), the room batches under
  their cores ([BUILD-ROOM-BATCHES-UNDERUSED-54](../../bugs/BUILD-ROOM-BATCHES-UNDERUSED-54.md)), the player bodies'
  bake, fixed and waiting for a build that bakes them
  ([BUILD-PLAYER-VIEW-UNDERUSED-48](../../bugs/BUILD-PLAYER-VIEW-UNDERUSED-48.md)), the NPC appearances baked again
  without their unit cache ([NPC-LIBRARY-NO-UNIT-CACHE-63](../../bugs/NPC-LIBRARY-NO-UNIT-CACHE-63.md)), unit keys that
  reach more than a unit reads ([BUILD-UNIT-KEYS-REACH-64](../../bugs/BUILD-UNIT-KEYS-REACH-64.md)) and the memory
  leases that kept a large build waiting behind the gates
  ([AW-LEASE-MEMORY-DEADLOCK-36](../../bugs/AW-LEASE-MEMORY-DEADLOCK-36.md)).
- Every other open entry is in the [bug tracker](../../BUGS.md).
