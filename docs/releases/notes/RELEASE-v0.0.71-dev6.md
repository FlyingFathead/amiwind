# AmiWind v0.0.71-dev6 (in development)

_Last updated with AmiWind v0.0.71-dev6 (2 December 2026)._

Development snapshot, 2 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.70: Weather The Storm](RELEASE-v0.0.70.md); previous snapshot: [v0.0.71-dev5](RELEASE-v0.0.71-dev5.md).

The sixth snapshot of v0.0.71 (title to come). It takes two faults of the whole game. The werewolf form refused only the
talk, and that without a word: the player in the form could still take items, read books, open containers and plants,
use activators, search bodies and sleep in a bed. It now refuses all of them with the game's own line, as the original
does. And a person knocked out, or a creature knocked down or out, was drawn about 18 units from where it stood and
jumped back when it got up; it now lies on the ground where its fall takes it and gets up there, as the dead bodies do
since v0.0.71-dev2. Both changes are fixed in the source and covered by tests and the gate of their commits. The refusals
were tried in a scripted session on the previous snapshot's image with the fixed engine, where three of the uses were
reached; a knocked-out person on flat ground and an alit on a slope were seen lying where their fall took them, also
in a scripted session, and their get-up is still to be seen; the checklist lists what to look at. Its emulator
presets, `AmiWind-v0.0.71-dev6-FS-UAE.fs-uae` and `AmiWind-v0.0.71-dev6-WinUAE.uae`, both start with 32 MB of Fast RAM,
which the game needs.

## New since v0.0.71-dev5

### What a werewolf cannot use

- **The form refuses what the original refuses, with its line.** In werewolf form, taking an item (placed or dropped) or
  a plant, reading a book or scroll, opening a container, using an activator that has no script of its own, searching a
  body, talking to a person and sleeping in a bed are refused with the message "You cannot do this as a werewolf.", and
  nothing is taken, read, opened, searched or slept in. Readying magic shows the same line. The refusal comes at the
  point where the original asks for it: an object whose script takes the use answers first, and while the game's scripts
  keep the inventory closed an item or container stays as silent as before.
- **Doors open.** A door, a load door into a room or out of it included, opens as in the player's own form.
- **A bed no longer lets a werewolf sleep.** The earlier reading of the original had allowed it; the original refuses the
  bed first.
- **What was seen in the scripted session** (the previous snapshot's image with the fixed engine, in Arrille's Tradehouse
  in Seyda Neen, first person, the pictures and the console as the proof): the silverware plate, the book and readying
  magic were refused with the line in the message box. The sack, the bed and a person were not reached by the scripted
  aim (see [USE-KEY-DEAD-IN-NOCLIP-68](../../bugs/USE-KEY-DEAD-IN-NOCLIP-68.md)); they are in the checklist. The rules are in
  [Combat](../../COMBAT.md#what-a-werewolf-cannot-use-v0071)
  ([WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69](../../bugs/WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69.md)).

### Knocked-out people and creatures

- **A knocked-out person lies on the ground where its fall takes it, and gets up there.** The knockout's animation
  carries the body about 18 units away from where it began (the knockdown up to 12 and back; a creature's own up to 51).
  The engine drew the body that far from a place that stayed where the person was knocked, at that height, so on a slope
  the body lay in or over the ground, and when the get-up ended it jumped back by the whole distance. Now the body is
  followed over the ground as a dead body is, the person stands up where it lay, and a death while it is down rests the
  body from where it was knocked. People and creatures with a knock group alike.
- **The earlier method stays selectable.** `dbg combat knockrest off` draws a knocked actor from where it was knocked,
  for a comparison; `dbg combat` counts the rests, the moves and the get-ups where the body lay, and with the combat
  readout on (`aw_combat_readout 1`) each step of the rest prints. The rules are in
  [Combat](../../COMBAT.md#a-knocked-down-or-knocked-out-actor-v0071)
  ([ACTOR-KNOCKOUT-DRAWN-AWAY-71](../../bugs/ACTOR-KNOCKOUT-DRAWN-AWAY-71.md)).
- **Found while fixing it, not fixed:** a hit recovery's own travel, in 13 creature animation tables, can move a creature
  the same way ([ACTOR-HIT-ROOT-TRAVEL-JUMP-71](../../bugs/ACTOR-HIT-ROOT-TRAVEL-JUMP-71.md)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.71-dev5](RELEASE-v0.0.71-dev5.md#in-game-checklist-for-this-snapshot) stands, with those of
[v0.0.71-dev4](RELEASE-v0.0.71-dev4.md#in-game-checklist-for-this-snapshot), of
[v0.0.71-dev3](RELEASE-v0.0.71-dev3.md#in-game-checklist-for-this-snapshot), of
[v0.0.71-dev2](RELEASE-v0.0.71-dev2.md#in-game-checklist-for-this-snapshot), of
[v0.0.71-dev1](RELEASE-v0.0.71-dev1.md#in-game-checklist-for-this-snapshot), of v0.0.70 and of their snapshots. Switch on
the developer commands first (`developer 1`). The subjects of this list are the werewolf's refusals and the knocked-out
person's place, so the pictures are in first person (`dbg setpov 1`), aimed at the object or the person
(`dbg aim actor NAME`); `dbg all on` shows the overlay, `aw_combat_readout 1` the combat readout and `dbg headlamp on` a
light. Nothing in this list has been seen in play on this snapshot's image, except what is said above:

- **Set up past the character creation.** `dbg aw hors 0` starts a new game as Hors after the census at Seyda Neen's
  centre; press Return to close the census's map box about 30 seconds after it, then `dbg god on` (after `dbg aw hors 0`,
  which clears it), so the player survives what attacks him.
- **The refusals, in Arrille's Tradehouse** (`dbg tp "seyda neen, arrille's tradehouse"`, then `dbg werewolf on`). Aim at
  each object and press the use key (E): the silverware plate on the shelf by the counter, the book "Lives of the
  Saints", the sack on the ground floor, Tolvise Othralen, and the bed upstairs. Each should show the message box "You
  cannot do this as a werewolf." within a second, and nothing is taken, no reader opens, no inventory of the sack or the
  person opens, no talk and no rest window opens. `aw_placed crime` prints the refusals by kind. In the scripted
  session the sack, the bed and the person could not be reached by the aim, so walking up to each object is the surer
  way. People who see the change may attack: god mode holds.
- **Readying magic** in the form shows the same line and the spell is not readied.
- **A door opens.** The sturdy arched door upstairs opens with no box.
- **Plants and bodies.** Outdoors in the form, a plant (a bush, a fungus) and the body of a person are refused with the
  same line; a plant is picked normally after `dbg werewolf off`.
- **Back in his own form** (`dbg werewolf off`): the plate is taken ("Picked up Silverware Plate."), the book's reader
  opens, the sack's inventory opens and the bed gives its own answer (the rest window, or the refusal of its owner); no
  refusal line shows any more.
- **A knocked-out person on flat ground: Fargoth in Seyda Neen** (`dbg tp seydaneen`). Switch the combat readout on
  (`aw_combat_readout 1`), take the fists (`dbg combat loadout fists`) and hit him until he is knocked out
  (`"fargoth"->startcombat player` starts the fight). Look at him in first person: he lies on the ground, the readout
  prints "Combat: Fargoth lies with its origin at ..." and, when he gets up, "stands up where it lay", at 17 to 19 units
  from where he was knocked, and he stands up there without jumping back. `dbg combat` counts the walks and the longest
  distance.
- **A knocked-out person on a slope** (`dbg tp -9817 -48542`, Ascadian Isles, then `dbg dbattack` and wait about 20
  seconds for the assassins): knock one out with the fists. The body should lie on the ground under the drawn body, not
  in it or over it, and stand up there.
- **The comparison.** `dbg combat knockrest off`, then knock out the same person: the earlier picture, the body lying
  about 18 units from where he then stands up again, in or over the slope. Switch it on again with `dbg combat knockrest on`.
- **Report.** For each part: what the picture shows (first person), the box or the readout line, and for a person that
  was knocked out whether it jumped when it got up. A use that was not refused, or a body that lay in the ground, with the
  console lines of `aw_placed crime` or `dbg combat`, is the finding.

## Known in this build

The [Known list of v0.0.71-dev5](RELEASE-v0.0.71-dev5.md#known-in-this-build) and the lists it names stand, except what
is fixed above. Still open, or found while fixing the faults above:

- **The werewolf form's refusals are not complete:** the original also plays a werewolf sound for each refused kind, and
  refuses the quick keys and the cycling of weapons and spells with the same line; a script's Activate on a living
  person opens the talk as before. The rest key away from a bed does not yet show the original's own wait line. The camera
  keeps the player's own eye height, with no werewolf overlay or field of view, and the HUD shows no werewolf icon
  ([WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69](../../bugs/WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69.md)).
- **Night Eye and the Detect effects do nothing:** the view does not brighten and the map shows nothing detected
  ([NIGHT-EYE-DETECT-NO-EFFECT-71](../../bugs/NIGHT-EYE-DETECT-NO-EFFECT-71.md)).
- **The use key does not reach every object from a scripted session's aim,** which kept three of the refusals out of the
  session ([USE-KEY-DEAD-IN-NOCLIP-68](../../bugs/USE-KEY-DEAD-IN-NOCLIP-68.md)).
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
