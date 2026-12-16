# AmiWind v0.0.74-dev5 (in development)

_Last updated with AmiWind v0.0.74-dev5 (15 December 2026)._

Development snapshot, 15 December 2026, in development. Running on CHIM Engine v0.2.2. Previous snapshot:
[v0.0.74-dev4](RELEASE-v0.0.74-dev4.md). Previous release: [v0.0.73: Enchant, Automate And Repair](RELEASE-v0.0.73.md).

The fifth development snapshot of v0.0.74. It carries three fixes found by the stats gym's shooting line on the
v0.0.74-dev4 image (a fight that starts before a creature's first think, a fight that begins while the player's swing
plays out, and the line's end naming the Marksman uses apart), the first run in the game of the macro library on that
image, a quest ladder that counts the journal notice the game prints before its journal line, and three changes of the
builder's gate and test runner, each tested and gated and listed below, each with what is seen in play of it. Its
emulator presets, `AmiWind-v0.0.74-dev5-FS-UAE.fs-uae` and `AmiWind-v0.0.74-dev5-WinUAE.uae`, both start with 32 MB of
Fast RAM, which the game needs.

Whether a change has been seen in play comes from the bug tracker's own records: a change with a recorded test session
in the emulator says so, and every other change is not yet seen in play; each change below says which it is.

## New since v0.0.74-dev4

- **A fight that starts before a creature's first think runs that think first.** A person or creature that has just been
  put down has no box and is not solid until its first think, a tenth of a second later, sets it on the floor and gives
  it its box, and a fight holds the actor's own think until it ends. The stats gym's partner put back after a kill was
  engaged in the next frame, so it was fought with no box and every shot passed through it to the floor: on the
  v0.0.74-dev4 image three shots stopped short of it and a line of ten bow shots ended after one. The fight now runs the
  first think before it holds it, so the actor stands with its box at the fight's start; the same holds for a fight on
  sight and for a script's StartCombat right after a placement. The source tests start a fight before the first think and
  fail on the previous code, and a test of the gym's shooting line shoots the partner put back after a kill
  ([GYM-SHOOT-PARTNER-RESET-SHOTS-STOP-SHORT-74](../../bugs/GYM-SHOOT-PARTNER-RESET-SHOTS-STOP-SHORT-74.md), fixed in
  source on this line; [combat](../../COMBAT.md), [the stats gym](../../STATS_GYM.md#the-shooting-line)). Made and tested,
  not seen in play yet.
- **A fight that begins while the player's swing plays out no longer strikes that swing a second time.** A new encounter
  set the player's blow watch back, so a fight that began while a swing was still playing out took that swing as a new
  one and struck it again at once, at no strength. The first blow of a fight that started with a blow was struck twice,
  and at the end of the stats gym's shooting line, where the partner's fight starts again on sight, one more arrow left
  at no draw and was not counted; the same happened after a partner was put back. The swing under way now stays the
  one it is
  ([PLAYER-FIRST-BLOW-STRUCK-TWICE-74](../../bugs/PLAYER-FIRST-BLOW-STRUCK-TWICE-74.md),
  [GYM-SHOOT-LINE-END-EXTRA-SHOT-74](../../bugs/GYM-SHOOT-LINE-END-EXTRA-SHOT-74.md), both fixed in source on this line;
  [combat](../../COMBAT.md), [the stats gym](../../STATS_GYM.md#the-shooting-line)). The combat test begins a fight during
  a swing and fails on the previous code. Made and tested, not seen in play yet.
- **The shooting line's end line names the Marksman uses apart from the other skill uses.** A blow of the partner's that
  was already under way when the line began trains the armour it lands on, so the line's skill uses were more than its
  hits. The end line now counts the Marksman uses, one for each hit, and the other uses apart; the gym's reference model
  and the run report judge the Marksman uses against the hits, and an end line of v0.0.74-dev4 or before still reads
  ([the stats gym](../../STATS_GYM.md#the-shooting-line)). Checked by tests, not seen in play yet.
- **The macro library ran in the game for the first time, and 17 of its 20 entries passed.** The entries were run on the
  v0.0.74-dev4 image: the new-game smoke, ten mechanics at placed objects of the original game (a signpost, a bar's flap,
  barter, training, enchanting, repair, the Ghostgate switch, a bed's rest, a picked chest and a probed chest), the main
  quest's opening as a chain of segments up to Hasphat Antabolis' favour, and five tours of the stats gym. Each passing
  entry now carries its last-pass row in the library's index ([the macros](../../MACROS.md)). Three mechanics macros
  were corrected after their first runs: the two chests end with `dbg unstuck`, since leaving no-clip off was refused
  inside the chest's room, and the bed waits once for its rest's own end line. Seen in play on the v0.0.74-dev4 image.
  Three entries do not pass yet: the lighthouse's skill book and the First Barrier scroll, because the debug teleport
  stands the player where the use key's line to the item is blocked
  ([DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74](../../bugs/DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74.md), open), and the
  gym's shooting tour, which met the shooting line's faults above and has not run again.
- **The quest ladder counts the journal notice printed just before the journal line.** The game prints its Journal Updated
  notice before the line that names the journal entry, and the ladder judged the notice missing on the first run of the
  opening chain on the v0.0.74-dev4 image, whose notices were all shown. A notice just before its journal line now
  counts ([the macros](../../MACROS.md)). Checked by tests, not run again in the game.
- **The builder's gate may leave the release documents to the kit on a development snapshot.** A version commit is
  followed by the version's documents, and twelve tests compare generated pages that name the version with a fresh
  render, so they fail on a version commit until the documents are written. The test runner can now run the suite without
  exactly those tests, listed in `config/release-document-checks.json`, and names each as deferred to the kit; each of
  them still runs beside the suite, on the commit itself and on a copy of the tree with its version text set back to the
  previous version, and must pass at one of the two, so a page that is stale for its data still fails. A snapshot's kit
  runs only those tests and fails when any of them fails or does not run, and the documents stay required before a kit.
  The mode is refused for a release candidate, a final, an unreadable version and a test shard
  ([development](../../DEVELOPMENT.md), [the release workflow](../../RELEASE_WORKFLOW.md)). Two follow-ups: the suite
  runner finds the listed test modules among the test folder's own files, since a run-time file name ending in .py is
  refused by the check of what every build stage reads, and the release document checks make their copies in the
  builder's scratch folder and not in the system's temporary one. Tested; a change of the builder and the gate, nothing
  of it is in the game.
- **The register.** Two entries are new: the debug teleport's standing spot where the use key's line to an item is blocked
  ([DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74](../../bugs/DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74.md), open) and the
  first blow of a fight struck twice (above). The gym's shooting line after a kill was seen again in the shooting tour,
  and the automated dialogue's guided steps were run in play on the v0.0.74-dev4 image and the fault was not seen
  ([AUTODIALOGUE-STEP-EQUALS-REFUSED-74](../../bugs/AUTODIALOGUE-STEP-EQUALS-REFUSED-74.md)).

### Work in progress

These are plans, not changes; none of them is in this snapshot.

- **The automated playthroughs in the game:** the quest chain past Hasphat Antabolis' favour, the seen-in-play sweep's
  remaining macros with a verdict each, and the macro library's three entries that do not pass yet.
- **The debug teleport's standing spot,** so that the use key's line to the item is not blocked
  ([DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74](../../bugs/DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74.md)).
- **The stats gym:** the shooting line in play after this snapshot's fixes, the remaining stations, a slope station, and
  kits for the training types that have none yet.
- **Checks in play** of everything above and of the earlier changes that are made and tested and not yet seen in play,
  among them the dialogue window's colours and the werewolf's view.

The rest of the open plan follows the [roadmap](../../ROADMAP.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklists of [v0.0.74-dev1](RELEASE-v0.0.74-dev1.md#in-game-checklist-for-this-snapshot),
[v0.0.74-dev2](RELEASE-v0.0.74-dev2.md#in-game-checklist-for-this-snapshot),
[v0.0.74-dev3](RELEASE-v0.0.74-dev3.md#in-game-checklist-for-this-snapshot) and
[v0.0.74-dev4](RELEASE-v0.0.74-dev4.md#in-game-checklist-for-this-snapshot) stand. Switch on the developer commands
first (`developer 1`). Each part below is made and tested and is not yet seen in play:

- **The shooting line after a kill.** `dbg gym give marksman`, `dbg gym spawn mudcrab`, `dbg gym shoot 10 bow`: when a
  creature is killed, the rest of the line's shots strike the one put back in its place, and the line goes on to its ten
  shots. The same with `crossbow`.
- **No arrow after a line's end line.** When the line ends, no further arrow or bolt leaves, and none is spent at no draw;
  the same after a partner was put back.
- **The first punch on a creature in no fight.** `dbg gym spawn mudcrab` and one punch with the attack key: the blow is
  struck once, not twice.
- **The Marksman uses on the end line.** The shooting line's end line names its Marksman uses apart from the other skill
  uses, and the Marksman uses are the line's hits.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The Known list of [v0.0.74-dev4](RELEASE-v0.0.74-dev4.md#known-in-this-build), which carries those of
[v0.0.74-dev3](RELEASE-v0.0.74-dev3.md#known-in-this-build), [v0.0.74-dev2](RELEASE-v0.0.74-dev2.md#known-in-this-build),
[v0.0.74-dev1](RELEASE-v0.0.74-dev1.md#known-in-this-build) and [v0.0.73](RELEASE-v0.0.73.md#known-in-this-build) whole,
stands, except where a change of this snapshot is said.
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
  first-person view, overlay, eye height and HUD hand of the form are made in v0.0.74-dev3 and not seen in play yet
  ([WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69](../../bugs/WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69.md); the change does not cover
  the refusal sounds or quick keys the entry also names, and the entry's register status has not been checked again
  since v0.0.72). **The shape drawn at the werewolf's death is still open:** the dead player is drawn as a normal body
  where the original shows the werewolf's, and v0.0.74-dev3 only makes the body present on the death camera's first
  frame and adds `dbg drawlist` to name what a frame drew
  ([WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73](../../bugs/WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73.md)).
- **The stats gym:** the ring's fixes (the first kill, the attack button under the inspect view) and its aim, the fall
  shaft and the lockpick and probe copies are not seen in play, and the gym's help and stations beyond the ring are
  checked by tests only
  ([GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74](../../bugs/GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74.md), fixed in source
  on the v0.0.74-dev4 line, after the fix of the second snapshot did not hold with the inspect view on;
  [GYM-RING-STRIKE-ENDS-AT-FIRST-KILL-74](../../bugs/GYM-RING-STRIKE-ENDS-AT-FIRST-KILL-74.md)). **The shooting line's
  two faults,** the shots that stop short of the partner put back after a kill and the extra shot at a line's end, and
  **the first blow of a fight struck twice,** are fixed in source on this line and not seen in play yet
  ([GYM-SHOOT-PARTNER-RESET-SHOTS-STOP-SHORT-74](../../bugs/GYM-SHOOT-PARTNER-RESET-SHOTS-STOP-SHORT-74.md),
  [GYM-SHOOT-LINE-END-EXTRA-SHOT-74](../../bugs/GYM-SHOOT-LINE-END-EXTRA-SHOT-74.md),
  [PLAYER-FIRST-BLOW-STRUCK-TWICE-74](../../bugs/PLAYER-FIRST-BLOW-STRUCK-TWICE-74.md)). A weapon's skill use on a blocked
  blow is checked by tests, not seen in play
  ([MELEE-BLOCKED-BLOW-NO-WEAPON-USE-74](../../bugs/MELEE-BLOCKED-BLOW-NO-WEAPON-USE-74.md)). **The macro library** ran
  in the game on the v0.0.74-dev4 image and 17 of its 20 entries passed, among them the opening chain up to Hasphat
  Antabolis' favour and, in the talk with Fargoth, the automated dialogue's guided steps with a colon and an answer entry
  ([AUTODIALOGUE-STEP-EQUALS-REFUSED-74](../../bugs/AUTODIALOGUE-STEP-EQUALS-REFUSED-74.md)); three entries do not pass
  yet (the lighthouse's skill book and the First Barrier scroll, for
  [DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74](../../bugs/DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74.md), open, and the
  gym's shooting tour), and the quest chain past that favour and the rest of the sweep's macros have not run. **The debug
  script's line condition** is fixed in source and its entry is not yet confirmed in play, though the macros that wait on a
  line ran on that image
  ([DBGSCRIPT-WAITFOR-LINE-LOST-IN-LOAD-74](../../bugs/DBGSCRIPT-WAITFOR-LINE-LOST-IN-LOAD-74.md)); the two corrected
  entries of the sweep and the debug walks' box are made and tested and not seen in play as such.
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
