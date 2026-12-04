# AmiWind v0.0.72-dev1 (in development)

_Last updated with AmiWind v0.0.72-dev1 (4 December 2026)._

Development snapshot, 4 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.71: The Wolf Is Loose](RELEASE-v0.0.71.md).

The first snapshot of v0.0.72 (title to come), opened after the v0.0.71 release. It carries the first changes of the
line: building the game needs far less memory, arriving in a town no longer stalls, a save no longer refuses a long
game, character creation offers the original's class choice, and people's bodies follow what they carry. The changes are
fixed in the source and covered by tests and the gates of their commits; the snapshot is built and delivered with this
page, and nothing in it has been seen in a played game yet except what is said below. Its emulator presets,
`AmiWind-v0.0.72-dev1-FS-UAE.fs-uae` and `AmiWind-v0.0.72-dev1-WinUAE.uae`, both start with 32 MB of Fast RAM, which
the game needs.

## New since v0.0.71

### Building the game needs far less memory

- **The outdoor world stage keeps one frame at a time.** The stage that converts the outdoor world held the whole world
  in its main process while converting it and while checking it. It now keeps one frame at a time in both: its main
  process peaked at 6.7 GiB in a build of the whole world, against 25.5 GiB before, so a computer with 32 GB of memory
  builds every stage without swap (three stages then run on 21 of 22 workers, about a quarter of an hour slower in all).
- **Every build checks its memory in its first minute.** The build prints what will happen on this computer, or what to
  change, instead of running for hours and stopping late: with less memory and swap than its largest process needs (the
  image step's, 11.1 GiB), a first build stops in its first minute with the figures. `python3 tools/memory_need.py
  check` prints the check without building.
- **The build's memory plan uses a stage's newest figures.** After a stage's code changes, the plan takes its latest
  measured figures instead of the older ones, so the workers it gives a stage fit the memory the stage now needs
  ([BUILD-TESTER-32GB-OOM-67](../../bugs/BUILD-TESTER-32GB-OOM-67.md),
  [BUILD-MEMPLAN-CHIM-5-OF-22-68](../../bugs/BUILD-MEMPLAN-CHIM-5-OF-22-68.md)). The figures and the sizes of
  computer are in [the Linux build guide](../../LINUX_BUILD.md#how-much-memory-a-build-needs) and the build profile.

### Arriving in a town no longer stalls

- **The saved changes to a town's people apply in about 1 ms instead of about 200 ms,** and the quarter-second frame
  after the arrival is gone ([CHIM-CROSSING-SLUGGISH-43](../../bugs/CHIM-CROSSING-SLUGGISH-43.md); the crossings are
  described in [Cell crossings](../../chim/CELL_CROSSINGS.md)). A played game is still to look at it.

### Saves keep more

- **The save's change entries no longer sit in fixed tables.** The save kept the changes made to the game's people in
  four tables of 2,048 entries held for the whole game, and the 2,049th entry refused every save. Those tables are gone:
  327,644 bytes less static memory
  ([SAVE-CHANGE-ENTRIES-FIXED-TABLES-72](../../bugs/SAVE-CHANGE-ENTRIES-FIXED-TABLES-72.md),
  [SAVE-STATE-FIXED-CAPS-66](../../bugs/SAVE-STATE-FIXED-CAPS-66.md)). A save of v0.0.71 loads and saves again to the
  same bytes.
- **Objects that a script moves, turns or scales keep their place** in a save and after a load
  ([WORLD-OBJECT-STATE-NOT-SAVED-59](../../bugs/WORLD-OBJECT-STATE-NOT-SAVED-59.md)). The budget is in
  [the save budget](../../performance/SAVE-BUDGET.md).
- **A save refused while a saved game is still loading says so.** It named death as the reason during a quick load
  ([SAVE-REFUSED-MESSAGE-WRONG-REASON-70](../../bugs/SAVE-REFUSED-MESSAGE-WRONG-REASON-70.md)).

### The carried light

- **An equipped light is held in the left hand with nothing readied,** lit, in first and third person, as in the
  original; before, it showed only with the hands raised
  ([HELD-LIGHT-NOT-IN-HAND-65](../../bugs/HELD-LIGHT-NOT-IN-HAND-65.md)).

### Character creation: the class choice as in the original

- **The three ways to a class.** As in the original, character creation first offers to answer the officer's questions
  (read aloud, one at a time), to pick a class from the list, or to make a custom class. The result window shows the
  class with its picture, and every window has a Back button
  ([CHARGEN-CLASS-CHOICE-NOT-ORIGINAL-71](../../bugs/CHARGEN-CLASS-CHOICE-NOT-ORIGINAL-71.md);
  [Character creation](../../CHARACTER_CREATION.md)).
- **The questions come from your own game install.** They are read from the Morrowind.ini of the Morrowind you own. A
  build made without it greys the questions out, and the other two ways stay open. The builder looks for the file beside
  the Data Files folder.

### People's bodies follow what they carry

- **A weapon, shield or light a person no longer carries leaves the hand,** and a body keeps what it died holding
  ([ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69](../../bugs/ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69.md),
  [CORPSE-WEAPON-GONE-AFTER-FIGHT-69](../../bugs/CORPSE-WEAPON-GONE-AFTER-FIGHT-69.md)).
- **Every placed person, women included, has a body recipe with their own head and hair**
  ([NPC-RECIPE-HELMET-AS-HEAD-72](../../bugs/NPC-RECIPE-HELMET-AS-HEAD-72.md)).
- **A new body method, an option to try.** The option `--npc-body-method` (the setting `aw_npc_body_method`) draws a
  looted body from its remaining parts. The default is 1, the method as before, so nothing changes unless it is chosen;
  clothes and armour taken from a body are still drawn on it by default
  ([CORPSE-CLOTHES-NOT-UPDATED-62](../../bugs/CORPSE-CLOTHES-NOT-UPDATED-62.md) stays open). The method is in
  [Modular people](../../MODULAR_NPCS.md).

### Builder changes

- The memory check at the start of a build and the memory figures (above).
- The character creation stage takes `--data-files` and `--ffmpeg`.
- The option `--npc-body-method` (above).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.71](RELEASE-v0.0.71.md#in-game-checklist-for-this-release) stands, with the checklists of its
snapshots. Nothing below has been seen in a played game on this snapshot's image yet. Switch on the developer commands
first (`developer 1`).

- **Arrival.** Walk into Seyda Neen and Balmora from the next map: the arrival should not stop the game for a moment.
- **Character creation.** In a new game, the class step offers the three ways. Try each: the officer's questions one at
  a time (greyed out when the build had no Morrowind.ini), the class list, and a custom class; the result window shows
  the class picture; Back leads one window back from every window.
- **A save of a long game.** Save and load after a long stretch of play, and after moving a world object with a script
  command; the object should stay where it was put.
- **Bodies.** Kill a person who carries a weapon, shield or light: the body keeps what it died holding. Take a held
  weapon from a person (a trade, a theft): the hand is empty. Report a person who has the wrong head or hair.
- **The body method.** Set `aw_npc_body_method 2` and loot a body: it should be drawn from its remaining parts. This
  is an option to try; report what you see.
- **The carried light.** Equip a torch or a lantern and keep nothing readied: it should be lit in the left hand, in
  first and third person; no weapon arm should show.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The list of v0.0.71 stands, except what is fixed above, with three entries found since. Each is open in the register
until it is seen:

- **New since v0.0.71:** with the image's own fonts, lines of the race window's stats box and of the class list are
  drawn close enough to touch ([CHARGEN-LINES-TOUCH-IMAGE-FONT-72](../../bugs/CHARGEN-LINES-TOUCH-IMAGE-FONT-72.md)); a
  person fighting the player shows the greeting subtitle during the fight
  ([COMBAT-NPC-GREETING-SUBTITLE-72](../../bugs/COMBAT-NPC-GREETING-SUBTITLE-72.md)); and an item put into a container
  loses its own condition and charge, so a damaged weapon comes back as new
  ([CONTAINER-ITEM-OWN-STATE-LOST-72](../../bugs/CONTAINER-ITEM-OWN-STATE-LOST-72.md)).
- **The werewolf form's refusals are not complete:** the original also plays a werewolf sound for each refused kind, and
  refuses the quick keys and the cycling of weapons and spells with the same line; a script's Activate on a living
  person opens the talk as before. The camera keeps the player's own eye height, with no werewolf overlay or field of
  view, and the HUD shows no werewolf icon
  ([WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69](../../bugs/WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69.md)).
- **Night Eye and the Detect effects do nothing:** the view does not brighten and the map shows nothing detected
  ([NIGHT-EYE-DETECT-NO-EFFECT-71](../../bugs/NIGHT-EYE-DETECT-NO-EFFECT-71.md)).
- **The use key does not reach every object from a scripted session's aim,** which kept three of the werewolf's refusals
  out of the session ([USE-KEY-DEAD-IN-NOCLIP-68](../../bugs/USE-KEY-DEAD-IN-NOCLIP-68.md)).
- **A hit recovery's own travel can move a creature,** in 13 creature animation tables
  ([ACTOR-HIT-ROOT-TRAVEL-JUMP-71](../../bugs/ACTOR-HIT-ROOT-TRAVEL-JUMP-71.md)).
- **A knocked-out person's get-up is still to be seen in play,** and the werewolf's reaction among people was seen only
  in scripted sessions ([ACTOR-KNOCKOUT-DRAWN-AWAY-71](../../bugs/ACTOR-KNOCKOUT-DRAWN-AWAY-71.md),
  [WEREWOLF-FORM-NO-REACTION-71](../../bugs/WEREWOLF-FORM-NO-REACTION-71.md)).
- **A debug teleport typed while the player is dead is refused** with a message that no map holds the place, for places
  the image holds ([DBG-TP-WHILE-DEAD-NO-MAP-71](../../bugs/DBG-TP-WHILE-DEAD-NO-MAP-71.md)).
- **After a death in the Ulummusa mine the list of visible objects filled up** and some objects were not drawn
  ([VISEDICT-LIMIT-ULUMMUSA-DEATH-71](../../bugs/VISEDICT-LIMIT-ULUMMUSA-DEATH-71.md)).
- **Nine gauntlet hand parts stand 2.0 to 3.5 units off the arm they are worn on in third person,** on some races,
  and two gloves draw their third-person hands with 45 to 60 triangles, over the 32 the builder allows a hand
  ([PLAYER-3P-GAUNTLET-WRIST-AT-CAP-71](../../bugs/PLAYER-3P-GAUNTLET-WRIST-AT-CAP-71.md),
  [PLAYER-3P-GLOVE-PART-OVER-CAP-71](../../bugs/PLAYER-3P-GLOVE-PART-OVER-CAP-71.md)).
- **Outdoor see-through faces are drawn as before:** the setting that fixes the rooms is left at the world's origin
  outdoors until the outdoor pictures are seen ([FENCE-PLACED-ORIGIN-68](../../bugs/FENCE-PLACED-ORIGIN-68.md)). The
  see-through parts of tapestries, lanterns and cobwebs in rooms are still to be seen in play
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
- **A person's or creature's levelled carried items are picked once when the game is built,** where the original rolls
  them by the player's level when the actor is first met
  ([ACTOR-LEVELLED-ITEMS-BUILD-PICK-70](../../bugs/ACTOR-LEVELLED-ITEMS-BUILD-PICK-70.md)).
- **Moved to v0.0.71 by the v0.0.70 release,** still open: the jagged inland shoreline
  ([INLAND-SHORE-29](../../bugs/INLAND-SHORE-29.md));
  the container window's Take All and Close buttons, with too little room above and below them
  ([LOOT-WINDOW-LAYOUT-60](../../bugs/LOOT-WINDOW-LAYOUT-60.md));
  a scripted test session that stops after a long frame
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
  ([AW-LEASE-MEMORY-DEADLOCK-36](../../bugs/AW-LEASE-MEMORY-DEADLOCK-36.md)); and two found by the v0.0.71 release's own
  builds: the clean switch, which refuses a new, empty workspace
  ([BUILD-CLEAN-REFUSED-BY-OWN-EARLY-CHECKS-71](../../bugs/BUILD-CLEAN-REFUSED-BY-OWN-EARLY-CHECKS-71.md)), and the
  idle-cores warning, which also fires for a short step that was reused
  ([UNDERUSED-ALARM-SHORT-REUSED-STEP-71](../../bugs/UNDERUSED-ALARM-SHORT-REUSED-STEP-71.md)).
- Every other open entry is in the [bug tracker](../../BUGS.md).
