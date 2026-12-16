# AmiWind v0.0.74-dev4 (in development)

_Last updated with AmiWind v0.0.74-dev4 (15 December 2026)._

Development snapshot, 15 December 2026, in development. Running on CHIM Engine v0.2.2. Previous snapshot:
[v0.0.74-dev3](RELEASE-v0.0.74-dev3.md). Previous release: [v0.0.73: Enchant, Automate And Repair](RELEASE-v0.0.73.md).

The fourth development snapshot of v0.0.74. It carries the player's own bow, crossbow and thrown weapon reaching the
fight's sheet, so a shot is rolled and scored by the weapon, the player's melee blow reaching a low creature in reach
(with a setting for the original game's own cone), three fixes of the stats gym (the strike ring under the
inspect view, the lockpick and probe copies, and the shooting line finding the weapon in hand), the debug commands that
walk to an object measuring it by the box the use key tests, the automated dialogue's guided steps reaching the command
whole through the console, and two corrected entries of the seen-in-play sweep, each tested and gated and listed below,
each with what is seen in play of it. Its emulator presets, `AmiWind-v0.0.74-dev4-FS-UAE.fs-uae` and
`AmiWind-v0.0.74-dev4-WinUAE.uae`, both start with 32 MB of Fast RAM, which the game needs.

Whether a change has been seen in play comes from the bug tracker's own records: a change with a recorded test session
in the emulator says so, and every other change is not yet seen in play; each change below says which it is.

## New since v0.0.74-dev3

- **The player's bow, crossbow and thrown weapon reach the fight's sheet.** The sheet the fight reads for the player took
  the weapon in the right hand for the melee kinds only, a rule from before the player could shoot. Since the player's
  shot came ([PLAYER-RANGED-SHOT-MISSING-70](../../bugs/PLAYER-RANGED-SHOT-MISSING-70.md)) a ranged weapon in the right
  hand is loosed before any reach, blow or fists' damage is read, but the shot itself reads the sheet, and with the
  weapon missing from it a shot was rolled with Hand-to-hand and did the fists' damage in place of the weapon's and the
  round's; no draw sound played, a throw's release for a bow was left at the moment a punch lands, the bow was never
  worn, and a thrown weapon took the bow's speed. Now the sheet holds the weapon in the right hand, a bow, a crossbow or a
  thrown weapon, with its skill (Marksman), damage, reach, speed and weight: a shot is rolled with Marksman, scores the
  weapon's damage and the round's (a thrown weapon, being its own round, adds its damage twice), wears a bow and a
  crossbow with each shot (a thrown weapon keeps no condition), costs the fatigue of the weapon's weight, and plays the
  draw sound and the release by the weapon's own speed. Found on the first run of the stats gym's shooting line in the
  game, on the v0.0.74-dev3 image, which refused the kit's bow in hand
  (`GYM-SHOOT-RANGED-WEAPON-UNSEEN-74`, `PLAYER-SHOT-ROLLED-AS-HAND-TO-HAND-74`, both fixed on this line;
  [the stats gym](../../STATS_GYM.md#the-shooting-line)). The inventory's native test now puts each weapon in hand, reads
  the sheet the fight gets and runs the shot's own rule on it with the dice off: Marksman aims it, the weapon's and the
  round's damage land as health damage, the bow and crossbow wear and the thrown weapon does not, and the fatigue is the
  weapon's weight; on the earlier rule it stops at the bow. Seen in play on this snapshot's image in the stats gym: the
  bow and the crossbow shots are rolled with Marksman and their hits take health (a bow hit 15.4, a crossbow hit 26.2);
  a thrown weapon's hit is not seen yet (its ten throws missed).
- **The player's melee blow reaches low creatures in reach.** A first blow on a creature that was in no fight yet was
  searched for along a thin line from the standing eye, as long as the weapon's reach; looking level, that line passed
  over a mudcrab, a rat, a kwama forager or a scrib standing in reach, and looking down at a far one it ran out before the
  body, so the blow missed. Sneaking lowered only the drawn view, not the eye the search started from. Now a blow looks
  from the eye the view is drawn from (lower while sneaking) and takes the body under the crosshair, in its column from
  head to feet, within the original's upward and downward tolerance, with nothing in between; the old line and the
  fighters' cone follow it, so nothing struck before is missed now. A setting, **Melee hits** (Options > Controls, and
  `dbg combat melee exact|cone`), chooses between this exact rule, the default, and the original game's cone: the nearest
  living actor within the weapon's reach and the cone's angles, as the original finds it. The blow's readout names the
  rule that found the target, and `dbg combat` counts each
  ([PLAYER-MELEE-MISSES-LOW-CREATURE-73](../../bugs/PLAYER-MELEE-MISSES-LOW-CREATURE-73.md),
  [combat](../../COMBAT.md)). The native tests strike each of the four creatures facing and side on, standing and
  sneaking, looking level and down, at gaps up to the reach, and fail on the previous code. Made and tested, not seen in
  play yet.
- **Checking macros for the stats gym, the mechanics and the main quest's opening.** The macro library gains one
  checking macro per station of the stats gym and six tours of it from a new game; twelve mechanics, each at a placed
  object of the original game (a lock picked and a trap probed in the world, an eight-hour rest in a bed, a lever, a
  bar's flap, a signpost, a skill book, a scroll taken and cast, and whether a merchant, a trainer, an enchanter and a
  smith offer their service); and the main quest's opening as a chain of short segments, from the start through Caius
  Cosades' orders to Hasphat Antabolis' favour. A new report reads a batch of run folders into one summary and a table,
  and the quest ladder judges the chain stage by stage ([the macros](../../MACROS.md)). Checked by tests, not run in the
  game yet; the quest chain needs this snapshot's automated dialogue fix.
- **The AmiWind Toolkit's Live Feed.** A new page of the Toolkit shows one tile per scripted test session that is
  running: the newest picture of its screen, the step it is on out of how many, the last step's result, its place in
  the game and how long ago it last moved; a session that stops moving is marked stalled, and an ended one links to its
  pictures in the gallery. Each session writes a small status file and its newest picture into a folder the Toolkit's
  server is given, and the page only reads them ([the Live Feed](../../LIVE_FEED.md),
  [the Toolkit](../../AMIWIND_TOOLKIT.md#live-feed)). Nothing of it is in the game. The page and its writer are tested;
  the test sessions do not write to it yet, so no session has been watched on it.
- **The stats gym's shooting line finds the weapon in hand.** The station reads the weapon by the game's own test, the
  one the attack key asks before it shoots, and the right hand's item for its kind, where it read the fight's sheet and
  found no ranged weapon on it. The gym's reference now fails a shot that was rolled without a bow, crossbow or thrown
  weapon on the shooter's sheet, as a shot rolled by the fists ([the stats gym](../../STATS_GYM.md#the-shooting-line)).
  Checked by tests, not seen in play yet; whether every shot of the kit's weapons reaches the partner is still to be seen.
- **The stats gym's strike ring keeps the attack button under the inspect view.** With the inspect view on (`dbg hud
  on`), each press of the ring's attack button became a pin of the inspected target and no blow came: on the
  v0.0.74-dev2 image three presses, three pins, none of eight blows. The ring held the button by a name it wrote at its
  start, and its own queued `dbg ready` then ran the stance request of the automated fights, which wrote "no owner" over
  that name. The inspect view now keeps the names that hold the button, and each player of it (an automated fight,
  autoheal, the strike ring) takes and lets go of its own name only, so no other module writes it; a fight or autoheal
  inside the ring, a stance request and a reset of the fights leave the ring the button, and after the ring a click pins
  again ([GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74](../../bugs/GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74.md), fixed in
  source on this line; [the stats gym](../../STATS_GYM.md), [combat](../../COMBAT.md)). The native test drives the order
  of play and fails on the previous code with three pins. Made and tested, not seen in play yet.
- **The stats gym follows each lockpick and probe copy by its uses.** The lock workout's run in the game failed the
  mechanical check at two tries where a pick put away partly used came back (23 uses after a probe turn, 16 after
  another copy's last use). The game was right: it keeps each copy's uses as the original does (one use a try, the copy
  gone with its last use, a partly used item never stacking with another), and the gym's reference allowed only the same
  copy one use less, or a full one. The try row of the gym's log now ends with the copy in the hand (its own number, 0
  for an item's only copy), and the reference follows each copy by that number, or in an older log by its uses; a try that
  spends no use or two fails both ways, and by number a copy that comes back with other uses, a copy tried again after its
  last use and a partly used new copy fail too. A test reproduces the 69 pick tries of that run with the game's rule: the
  earlier reference fails them at the same two tries, the new one passes them. Found with it in the inventory: an item's
  last copy that is its own instance, a pick put away partly used or a damaged piece, was worn as a whole one and its own
  uses or condition were not read; it is now worn as itself
  (`GYM-PICK-COPY-SWITCH-UNCHECKED-74`, fixed in source on this line; [the stats gym](../../STATS_GYM.md)). Checked by
  tests, not seen in play yet.
- **`dbg tp id` and `dbg interact` measure an object by the box the use key's focus tests.** Outdoors nothing was
  measured, so every object was aimed at its placed point: a tall stone at its middle, far over the eye and out of reach
  from the ground, a stump at a point under the ground, a sign board beside its post. In a room an object was measured by
  its placement box, which for a mover such as the bar's hinged flap is the cube the room grows round the hinge to hold
  every pose, so the tools aimed at the hinge while the focus tests only the flap's own board. Both tools now measure an
  object, in a room as outdoors, by the box the focus itself tests (a named activator's board box, an outdoor
  container's box), then by its room placement, then by the model the placed list draws for an item. They face the box's
  point nearest the eye, kept 12 units in from its faces (a small object keeps its middle), and judge the reach where the
  line from the eye enters the box, as the focus does; only an object with none of these is aimed at its placed point, and
  the words say why. The use line of `dbg tp id` and the refusal of `dbg interact` name a focused placed row (a sign
  board's place name), and `dbg facetrack` frames an outdoor object by the same box
  (`INTERACT-AIMS-UNMEASURED-PLACED-POINT-74`, `BAR-FLAP-MELDOR-NO-FOCUS-74`;
  [the debug overlays](../../DEBUG_OVERLAYS.md), [the camera marks](../../CAMERA_MARKS.md),
  [automated walks](../../FS-UAE-DEVELOPMENT.md)). The native tests take a stone, a stump and the flap with the image's own
  boxes and fail on the old code. Made and tested, not seen in play yet.
- **Two entries of the seen-in-play sweep are corrected, and the macro library refuses a blind line wait.** The harness's
  key acts between two batches, so the line a key brings (the second box's question, the gold's event) is printed before
  the next batch starts, where a `waitfor line` never sees it. The shrine in Balmora's temple now reads what holds after
  each key: the screen report asked for with `dbg screen` and its question waited for, and the gold carried (187 before,
  152 after a donation of 35). Fargoth's ring now follows the master's own order: the topic gives his question first (the
  journal to 10 and a Choice), the answer that ends his quest and takes the ring is the Choice's second row, with the ring
  carried, and Goodbye takes no click while the Choice is open, so the entry picks `choice:2` before Goodbye. The library
  check fails a `waitfor line` that is first in a batch after a key ([the macro
  library](../../MACROS.md#the-seen-in-play-sweep)). Checked by tests, not run in the game yet.
- **The automated dialogue's guided steps reach the command whole through the console.** The console's word splitting
  makes `:` and an apostrophe words of their own, so a guided step written as the help and the docs show it
  (`topic:NAME`, `link:NAME`, `choice:N`, `topic:NAME=INFO`) reached `dbg autodialogue` as `topic`, `:` and `NAME`, and every
  such step was refused as `:`; the quest macro from Seyda Neen to Caius Cosades stopped there, at its report to Caius.
  The router now reads this command's words from the line as it was typed or written in a script: a blank ends a step, a
  quoted run is one word, and each step is handed to the command as one quoted word; the route's own words must match the
  tokenizer's, else the line is refused. Reading the line as typed cannot join two steps, and a step left without its name
  (`topic: goodbye`) is refused and not joined to the next word. A `dbg` line holds at most 20 of the console's words and a
  step with a colon counts three of them, so `dbg autodialogue guided` takes five such steps in one line and a sixth is
  refused with the usual too-many-arguments line; the quest macros give each step its own line. The step limit is written
  down in the developer page
  (`AUTODIAL-STEP-COLON-SPLIT-BY-CONSOLE-74`,
  [AUTODIALOGUE-STEP-EQUALS-REFUSED-74](../../bugs/AUTODIALOGUE-STEP-EQUALS-REFUSED-74.md), both fixed in source on this
  line; [automated dialogue](../../FS-UAE-DEVELOPMENT.md), [the console commands](../../AMIWIND_CONSOLE_COMMANDS.md)). A
  native test runs the real command buffer, tokenizer and router with the shipped command catalogue and the real
  command, typed and as a script's step, with every documented step form, `=INFO`, an apostrophe, the refusals and every
  macro's own line; it fails on the previous router with the refusal above. Made and tested, not seen in play yet.

### Work in progress

These are plans, not changes; none of them is in this snapshot.

- **The automated playthroughs in the game:** the quest macro past its first rungs, now that its guided steps reach the
  command and the line condition survives the place load, the rest of the sweep's macros with a verdict each, a library
  of checking macros and one report of a batch of runs, and a live view of the running sessions in the Toolkit.
- **The stats gym:** the fall shaft, the shooting line, the ring and the lock stations in play, the remaining stations, a
  slope station, and kits for the training types that have none yet.
- **The player's melee blows against a low creature,** which miss one standing and hit it crouched
  ([PLAYER-MELEE-MISSES-LOW-CREATURE-73](../../bugs/PLAYER-MELEE-MISSES-LOW-CREATURE-73.md)).
- **Checks in play** of everything above and of the earlier changes that are made and tested and not yet seen in play,
  among them the dialogue window's colours and the werewolf's view.

The rest of the open plan follows the [roadmap](../../ROADMAP.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklists of [v0.0.74-dev1](RELEASE-v0.0.74-dev1.md#in-game-checklist-for-this-snapshot),
[v0.0.74-dev2](RELEASE-v0.0.74-dev2.md#in-game-checklist-for-this-snapshot) and
[v0.0.74-dev3](RELEASE-v0.0.74-dev3.md#in-game-checklist-for-this-snapshot) stand. Switch on the developer commands
first (`developer 1`). Each part below is made and tested and is not yet seen in play:

- **The player's ranged weapons.** With a bow and arrows, a crossbow and bolts, and a thrown weapon in turn, shoot a
  creature: the draw sound plays, the shot rolls with Marksman and the skill rises with a use, the damage is the weapon's
  and the round's and not a fist's, a bow and a crossbow wear a little with each shot and a thrown weapon does not, and
  the fatigue goes down more with a heavier weapon.
- **The gym's shooting line.** `dbg gym give marksman`, `dbg gym spawn mudcrab`, `dbg gym shoot 10 bow`, then the same with
  `crossbow` and `thrown`: the station finds the weapon in hand, the partner takes the shots as the weapon's own, and the
  log's `shot` rows pass `tools/gym_reference.py check`.
- **The gym's ring under the inspect view.** `dbg hud on`, `dbg gym spawn mudcrab`, `dbg gym ring strike 8`: the blows
  land and nothing is pinned; after the ring ends, a click on the inspected target pins it again.
- **The gym's lock station.** `dbg gym give security`, `dbg gym log on`, then `dbg gym security both 50 40` and the same
  with `pick`: lockpick and probe copies are put away partly used and taken again; the log's try rows end with the copy
  in the hand, `tools/gym_reference.py check` passes it, and a pick put away partly used and worn again has the uses it
  had left.
- **The box a debug walk aims at.** `dbg tp id` and `dbg interact` at a standing stone, a stump and a sign board outdoors,
  and at the flap of a shop's bar in a room: the view is on the object's own box, the use line names the box it was
  reached by, the walk ends within reach, and the use key's focus is the object.
- **Talking by script.** In a conversation that is open, `dbg autodialogue guided topic:NAME choice:1` with the name of a
  topic the window shows, then a line of five steps with a colon and one of six: the steps are taken one by one, and the
  line of six is refused with the too-many-arguments line.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The Known list of [v0.0.74-dev3](RELEASE-v0.0.74-dev3.md#known-in-this-build), which carries those of
[v0.0.74-dev2](RELEASE-v0.0.74-dev2.md#known-in-this-build), [v0.0.74-dev1](RELEASE-v0.0.74-dev1.md#known-in-this-build)
and [v0.0.73](RELEASE-v0.0.73.md#known-in-this-build) whole, stands, except where a change of this snapshot is said.
Still open, among others:

- **On a Raspberry Pi 4B the frame rate drops on the prison ship's decks, on the Seyda Neen docks and in the towns,**
  more than in v0.0.72; the stairway, the census office and the wilderness stay fast
  ([PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73](../../bugs/PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73.md)).
- **Townspeople sometimes run instead of walking on their daily rounds,** and walkers can gather around one person for a
  while before they pass, as they step straight toward their next point without going round each other
  ([PLAYER-WALK-PLAYS-RUN-GROUP-69](../../bugs/PLAYER-WALK-PLAYS-RUN-GROUP-69.md),
  [SEYDA-GUARDS-BUNCH-AROUND-RESIDENT-73](../../bugs/SEYDA-GUARDS-BUNCH-AROUND-RESIDENT-73.md)).

- **The character and creature models are today's and do not pass the model shape check; they ship as an exception, by
  the maintainer's decision.** No reduction, geometry check or stop of the bake changed in this version except the head
  and hair change of dev6. The check of a reduced model's outer measurements against the original failed 102 of the 106
  models it measured in the v0.0.72-dev7 build, and the builder stops on a model in two cases only, the cliff racer's
  whole-model check and a model that measures worse than its recorded outer-hull row, so models with openings, broken
  joins or thinned limbs reach the game
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md),
  [MESH-REDUCTION-SEAMS-62](../../bugs/MESH-REDUCTION-SEAMS-62.md),
  [ACTOR-MODELS-WORSE-THAN-V067-72](../../bugs/ACTOR-MODELS-WORSE-THAN-V067-72.md)).
- **Some characters' hair is not drawn:** the top of the head shows bare skin where the original has hair
  ([NPC-HAIR-COLOUR-NOT-DRAWN-73](../../bugs/NPC-HAIR-COLOUR-NOT-DRAWN-73.md)); and some characters are drawn without a
  face or with a flattened one, a change of v0.0.73-dev6 being in this build and not yet measured on the baked models or
  seen in play ([NPC-FACE-TEXTURE-BROKEN-BALMORA-73](../../bugs/NPC-FACE-TEXTURE-BROKEN-BALMORA-73.md)). The character
  bake can still drop a head's minimum share without a message
  ([NPC-HEAD-FLOOR-DROPPED-SILENTLY-72](../../bugs/NPC-HEAD-FLOOR-DROPPED-SILENTLY-72.md)), and a flat dark panel stands
  beside an Imperial woman's ear in the model gallery
  ([NPC-FLAT-PANEL-BESIDE-HEAD-72](../../bugs/NPC-FLAT-PANEL-BESIDE-HEAD-72.md)).
- **The dialogue topic colours are not yet seen in play:** the palette change of v0.0.73 is made and tested, and the
  three colours are drawn from palette entries reserved for the window; the entry stays open until a session shows the
  topics in the gold the maintainer picked
  ([DIALOGUE-HOVER-COLOURS-MISSING-73](../../bugs/DIALOGUE-HOVER-COLOURS-MISSING-73.md)). **The window's links and
  Choice rows are drawn in a light blue** near the original's link colour but not its own, and a Choice row uses the link
  colour where the original uses its answer colours
  ([DIALOGUE-LINK-CHOICE-COLOURS-74](../../bugs/DIALOGUE-LINK-CHOICE-COLOURS-74.md)).
- **The werewolf form.** The claws strike once they are readied with F, as in the original; that was seen in play on the
  v0.0.74-dev1 image, the entry is recorded as shipped in that snapshot
  ([WEREWOLF-PLAYER-NO-ATTACK-73](../../bugs/WEREWOLF-PLAYER-NO-ATTACK-73.md)). On the v0.0.74-dev3 image the
  first-person paws were seen drawn after a switch to third person and back, while running, and while sneaking with the
  claws put away, and the claws in their dark colour; those entries are closed (`dbg werewolf` prints what each view
  draws). **The first-person claws are cut back into the fingertips:** the
  reduced model keeps nine of the ten claws only as blunt dark tips, where the original has small pointed cones, and
  the model shape check does not judge parts as small as a claw
  ([WEREWOLF-FP-CLAWS-CUT-BACK-74](../../bugs/WEREWOLF-FP-CLAWS-CUT-BACK-74.md)). The
  first-person view, overlay, eye height and HUD hand of the form are made in this snapshot and not seen in play yet
  ([WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69](../../bugs/WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69.md); the change does not cover
  the refusal sounds or quick keys the entry also names, and the entry's register status has not been checked again
  since v0.0.72). **The shape drawn at the werewolf's death is still open:** the dead player is drawn as a normal body
  where the original shows the werewolf's, and this snapshot only makes the body present on the death camera's first
  frame and adds `dbg drawlist` to name what a frame drew
  ([WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73](../../bugs/WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73.md)).
- **The stats gym:** the ring's fixes (the first kill, the attack button under the inspect view of this snapshot) and its
  aim, the fall shaft, the shooting line and the lockpick and probe copies are not seen in play, and the gym's help and
  stations beyond the ring are checked by tests only
  ([GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74](../../bugs/GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74.md), fixed in source
  on this line, after the fix of the second snapshot did not hold with the inspect view on;
  [GYM-RING-STRIKE-ENDS-AT-FIRST-KILL-74](../../bugs/GYM-RING-STRIKE-ENDS-AT-FIRST-KILL-74.md)). **The shooting line**
  stops after its first kill, when the new partner closes in and the next shots end short of it, and each line lets one
  more shot go at its end, uncounted
  ([GYM-SHOOT-PARTNER-RESET-SHOTS-STOP-SHORT-74](../../bugs/GYM-SHOOT-PARTNER-RESET-SHOTS-STOP-SHORT-74.md),
  [GYM-SHOOT-LINE-END-EXTRA-SHOT-74](../../bugs/GYM-SHOOT-LINE-END-EXTRA-SHOT-74.md)). A weapon's skill use on a
  blocked blow is checked by tests, not seen in play
  ([MELEE-BLOCKED-BLOW-NO-WEAPON-USE-74](../../bugs/MELEE-BLOCKED-BLOW-NO-WEAPON-USE-74.md)). **The debug script's line
  condition** is fixed in source and not run in the game yet, so the quest macro and most of the sweep's macros have not
  run in it; the automated dialogue's guided steps with a colon and an answer entry are seen in play on this snapshot's
  image (a talk with Fargoth by the ring topic, the Choice and Goodbye), while the two corrected entries of the sweep and
  the debug walks' box are made and tested and not seen in play
  ([AUTODIALOGUE-STEP-EQUALS-REFUSED-74](../../bugs/AUTODIALOGUE-STEP-EQUALS-REFUSED-74.md)).
- **Held lockpicks and probes are not yet seen in play**
  ([PICKPROBE-DRAWN-EMPTY-HAND-70](../../bugs/PICKPROBE-DRAWN-EMPTY-HAND-70.md)); **Travel services:** the silt
  strider's destination list takes only the keyboard, with no pointer and no hover highlight, and the status bars stay
  drawn below it, so Travel services moves back in the road to a feature-complete game, from playing as the original to
  seen in play ([TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73](../../bugs/TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73.md)); **a page of the paged debug
  command list** is taller than the console shown on screen, so its first lines are out of view
  ([DBG-HELP-PAGER-PAGE-TALLER-THAN-VIEW-73](../../bugs/DBG-HELP-PAGER-PAGE-TALLER-THAN-VIEW-73.md)); whether the
  automated fight's crosshair pick finds a low creature, or one in water, is not yet seen
  ([DBG-NPCATTACK-NO-SWINGS-73](../../bugs/DBG-NPCATTACK-NO-SWINGS-73.md)); the player's melee blows, standing, miss a
  low creature such as a kwama forager
  ([PLAYER-MELEE-MISSES-LOW-CREATURE-73](../../bugs/PLAYER-MELEE-MISSES-LOW-CREATURE-73.md)); and the bare form of `dbg aw hors 0` is not
  yet seen in play ([DBG-HORS-TUTORIAL-BOX-LEFT-72](../../bugs/DBG-HORS-TUTORIAL-BOX-LEFT-72.md)).
- **Enchanting and repair are not finished:** a shot's area burst is not done, a Soultrap cast by someone other than the
  player fills nothing, and other characters' armour does not wear
  ([WEAPON-STRIKE-ENCHANT-NOT-CAST-61](../../bugs/WEAPON-STRIKE-ENCHANT-NOT-CAST-61.md),
  [NPC-GEAR-CONDITION-NOT-KEPT-73](../../bugs/NPC-GEAR-CONDITION-NOT-KEPT-73.md)). The inventory has no drag to the doll
  or the world, no item information on hover, and a worn piece shares a row with a carried copy
  ([INVENTORY-NO-DRAG-TO-DOLL-OR-WORLD-73](../../bugs/INVENTORY-NO-DRAG-TO-DOLL-OR-WORLD-73.md),
  [INVENTORY-HOVER-NO-ITEM-INFO-73](../../bugs/INVENTORY-HOVER-NO-ITEM-INFO-73.md),
  [INVENTORY-WORN-COPY-SHARES-ROW-73](../../bugs/INVENTORY-WORN-COPY-SHARES-ROW-73.md)).
- **Sounds not finished:** 55 of the original's sound records the game uses do not play yet, among them the dialogue's
  services, enchanting, a creature's animation keys and the Sound spell effect
  ([DIALOGUE-SERVICE-SOUNDS-SILENT-73](../../bugs/DIALOGUE-SERVICE-SOUNDS-SILENT-73.md),
  [ENCHANT-SOUNDS-SILENT-73](../../bugs/ENCHANT-SOUNDS-SILENT-73.md),
  [CREATURE-SOUND-KEYS-SILENT-73](../../bugs/CREATURE-SOUND-KEYS-SILENT-73.md),
  [MAGIC-SOUND-EFFECT-SILENT-73](../../bugs/MAGIC-SOUND-EFFECT-SILENT-73.md),
  [MAGIC-SCHOOL-CAST-SOUNDS-NOT-IN-IMAGE-73](../../bugs/MAGIC-SCHOOL-CAST-SOUNDS-NOT-IN-IMAGE-73.md),
  [LAVA-HURT-SOUND-SILENT-73](../../bugs/LAVA-HURT-SOUND-SILENT-73.md),
  [SOUND-LOST-IN-LONG-FRAME-73](../../bugs/SOUND-LOST-IN-LONG-FRAME-73.md)). The dialogue's answers and topics are still
  drawn in the console font without accents
  ([DIALOGUE-ACCENTS-DROPPED-CONSOLE-FONT-73](../../bugs/DIALOGUE-ACCENTS-DROPPED-CONSOLE-FONT-73.md)), and the Daedric
  letters of books and scrolls in the book font
  ([BOOK-DAEDRIC-FACE-DRAWN-LATIN-73](../../bugs/BOOK-DAEDRIC-FACE-DRAWN-LATIN-73.md)). A checkerboard still surrounds a
  creature hit by Soul Trap
  ([SPELL-HIT-CHECKERBOARD-73](../../bugs/SPELL-HIT-CHECKERBOARD-73.md)).
- **The prison ship's upper deck** was seen drawn whole; its entry stays open
  ([PRISON-SHIP-UPPER-DECK-WORLD-GONE-73](../../bugs/PRISON-SHIP-UPPER-DECK-WORLD-GONE-73.md)), and **Balmora's memory fix** at
  32 MB is not yet seen in play, so Vvardenfell: the open land moves back in the road to a feature-complete game, from
  plays as the original to seen in play ([BALMORA-LF5-CACHE-32MB-73](../../bugs/BALMORA-LF5-CACHE-32MB-73.md)).
- **The builder and its tools:** rebaking one character at a time waits for a builder fix, because an edit of the bake
  table's own bookkeeping re-keyed every stage that reads it
  ([BUILD-METHOD-TABLE-REKEYS-STAGES-73](../../bugs/BUILD-METHOD-TABLE-REKEYS-STAGES-73.md)); the game image's flora check
  refused a valid world index once and passed on the next run
  ([BUILD-FLORA-CHECK-INDEX-ORDER-FAIL-73](../../bugs/BUILD-FLORA-CHECK-INDEX-ORDER-FAIL-73.md)); the console slows the
  game while it is up ([CONSOLE-UP-FRAME-RATE-LOW-73](../../bugs/CONSOLE-UP-FRAME-RATE-LOW-73.md)); and the source
  hand-over of a development snapshot was once built before the register held the snapshot's own fixes
  ([DEV-KIT-REGISTER-DOCS-STALE-72](../../bugs/DEV-KIT-REGISTER-DOCS-STALE-72.md)). The six parallel parts of the test
  suite take uneven times, the slowest about three times as long as the fastest, and the engine stage uses a fraction of
  its workers when it runs alone
  ([CI-TEST-SHARDS-UNBALANCED-73](../../bugs/CI-TEST-SHARDS-UNBALANCED-73.md),
  [BUILD-ENGINE-STAGE-UNDERUSED-73](../../bugs/BUILD-ENGINE-STAGE-UNDERUSED-73.md)).
- **Carried from v0.0.72,** none of it fixed by this version: large rooms still take seconds to load
  ([ROOM-FIRST-LOAD-SLOW-67](../../bugs/ROOM-FIRST-LOAD-SLOW-67.md)); a spell cast by a person or creature keeps acting
  after the caster dies, and a game saved while an Absorb with its caster is active cannot be read whole by an earlier
  build ([MAGIC-DEAD-CASTER-SPELLS-KEEP-ACTING-72](../../bugs/MAGIC-DEAD-CASTER-SPELLS-KEEP-ACTING-72.md),
  [SAVE-EFFECTS-V4-LOST-IN-OLDER-BUILD-72](../../bugs/SAVE-EFFECTS-V4-LOST-IN-OLDER-BUILD-72.md)); Azura's spirit is
  drawn solid, two sprites of Dagoth Ur's first form's spell are left out, his death effect is drawn unlike the
  original's, and the collapse's entry stays open until its fix is seen in play
  ([AZURA-SPIRIT-NO-FADE-72](../../bugs/AZURA-SPIRIT-NO-FADE-72.md),
  [SPRITE-BAD-TYPE-THREADED-56](../../bugs/SPRITE-BAD-TYPE-THREADED-56.md),
  [FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72](../../bugs/FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72.md),
  [ENDGAME-CHAMBER-COLLAPSE-63](../../bugs/ENDGAME-CHAMBER-COLLAPSE-63.md)); the sparks and ash of torches, sconces,
  braziers and fire pits are not drawn, and the smoke puffs may be hard to see against a grey sky
  ([TORCH-PARTICLES-NOT-DRAWN-72](../../bugs/TORCH-PARTICLES-NOT-DRAWN-72.md),
  [SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72](../../bugs/SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72.md)); only the player gets the
  original's jump and fall ([PHYSICS-GRAVITY-SCALE-36](../../bugs/PHYSICS-GRAVITY-SCALE-36.md); its register status has
  not been checked again since v0.0.72); Mournhold's districts give no light from their lamps, lanterns and light
  sources ([DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72](../../bugs/DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72.md)); every book,
  note, letter and scroll opens in one plain one-page reader
  ([READER-ONE-VIEW-NO-SCROLL-WINDOW-72](../../bugs/READER-ONE-VIEW-NO-SCROLL-WINDOW-72.md)); the opening journey test
  fails its autosave check now and then, a fault of the test
  ([JOURNEY-AUTOSAVE-HELD-BY-FIGHT-FAILS-72](../../bugs/JOURNEY-AUTOSAVE-HELD-BY-FIGHT-FAILS-72.md)); and, among others,
  lines of the race window's stats box drawn close enough to touch, a person fighting the player showing the greeting
  subtitle, an item put into a container losing its own condition and charge, the carried load rising while items are
  dropped, a body's loot window staying open after a save and a load, and GetPos on a person reading the old place after
  Position
  ([CHARGEN-LINES-TOUCH-IMAGE-FONT-72](../../bugs/CHARGEN-LINES-TOUCH-IMAGE-FONT-72.md),
  [COMBAT-NPC-GREETING-SUBTITLE-72](../../bugs/COMBAT-NPC-GREETING-SUBTITLE-72.md),
  [CONTAINER-ITEM-OWN-STATE-LOST-72](../../bugs/CONTAINER-ITEM-OWN-STATE-LOST-72.md),
  [INVENTORY-LOAD-RISES-ON-DROP-72](../../bugs/INVENTORY-LOAD-RISES-ON-DROP-72.md),
  [LOOT-WINDOW-OPEN-AFTER-LOAD-72](../../bugs/LOOT-WINDOW-OPEN-AFTER-LOAD-72.md),
  [MWSCRIPT-GETPOS-STALE-AFTER-POSITION-72](../../bugs/MWSCRIPT-GETPOS-STALE-AFTER-POSITION-72.md)).
- Every other open entry is in the [bug tracker](../../BUGS.md).
