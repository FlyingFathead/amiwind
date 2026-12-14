# AmiWind v0.0.74-dev1 (in development)

_Last updated with AmiWind v0.0.74-dev1 (14 December 2026)._

Development snapshot, 14 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.73: Enchant, Automate And Repair](RELEASE-v0.0.73.md).

The first development snapshot of v0.0.74, made after the v0.0.73 release. It carries the werewolf form's own sounds, the
stats gym's stations, the dialogue automation and the dialogue window's own colours, each tested and gated and listed
below, each with what is seen in play of it. Its emulator presets, `AmiWind-v0.0.74-dev1-FS-UAE.fs-uae` and
`AmiWind-v0.0.74-dev1-WinUAE.uae`, both start with 32 MB of Fast RAM, which the game needs.

Whether a change has been seen in play comes from the bug tracker's own records: a change with a recorded test session
in the emulator says so, and every other change is not yet seen in play; each change below says which it is.

## New since v0.0.73

- **The werewolf form has its own sounds.** Readying the claws plays WolfEquip, every swing plays WolfSwing in place of
  the weapon swish, a blow that connects plays WolfHit, and a breathing loop, WolfRun, plays while the player in the form
  runs on foot with the claws put away; it stops at once when the run, the form or the claws end, and while the game is
  paused or a window is open. Each is a record picked at random among Bloodmoon's; a game without those records plays the
  weapon swish and nothing else ([the werewolf's claws](../../COMBAT.md#the-werewolfs-claws-v0068)). Not seen in play yet.
- **The werewolf's claws strike once they are readied.** As in the original, the change of form readies nothing: F readies
  the claws, the first-person paws come up and the third-person body takes the hand-to-hand stance, and the attack button
  does nothing with the claws put away; the first-person view shows no paws while standing, walking or running with them
  put away
  ([WEREWOLF-PLAYER-NO-ATTACK-73](../../bugs/WEREWOLF-PLAYER-NO-ATTACK-73.md),
  [WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74](../../bugs/WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74.md)). Not seen in
  play yet.
- **The stats gym has its stations,** for testing the skills and attributes against the original's rules
  ([the stats gym](../../STATS_GYM.md)): `dbg gym spawn` puts any person or creature of the build at the ring with its
  script off; `dbg gym menu` lists every skill and attribute with the station that trains it and takes the player there;
  `dbg gym run` runs the lane for Athletics and recalls the player to the start without a walk back; `dbg gym jump` jumps
  at the jump spot for Acrobatics; `dbg gym cast` casts the selected spell at the casting station for the magic schools,
  with the magicka brought back by resting or by a potion; `dbg gym stop` ends the station that runs. The reference check
  of a gym log gives a verdict for each station and the levelling formulas are checked against the original's rules. The
  stations are checked by tests and not yet seen in play.
- **Talking to a character by script: `dbg autodialogue`.** `guided` clicks a list of steps in the open conversation (a
  topic, a link, a Choice row or goodbye), each with the pointer moved onto the row, the row checked lit, then pressed,
  and the answer checked; `explore` asks every topic the window shows and stops at a Choice; `branch` lists the open
  Choices; `id NPC` in front walks to the character and opens the conversation first. Every run ends with one
  `Autodialogue: done:` line (OK, FAILED or STOPPED) that a test script can wait on, and a failure names one of: target not
  found, hover failed, wrong selection, wrong outcome. It reaches only the topics the window shows, with no scrolling yet
  (the page's "Talking by script" in the emulator development guide). Not seen in play yet.
- **The dialogue window's topic colours are drawn from palette entries reserved for the window** (unlit, under the pointer
  and pressed) instead of the nearest colour of the scene; `dbg dialrows` prints them. Not seen in play yet.
- **The journal prints event lines when it changes** (a notice, an entry, a quest status) that a test script can wait on
  (`dbg events journal`), and `dbg pointer` presses and lets go of the right mouse button too.
- **The register** holds the entries filed on this line: the werewolf's first-person paws while sneaking, the test suite's
  uneven parts and the engine stage's use of its workers
  ([WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74](../../bugs/WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74.md),
  [CI-TEST-SHARDS-UNBALANCED-73](../../bugs/CI-TEST-SHARDS-UNBALANCED-73.md),
  [BUILD-ENGINE-STAGE-UNDERUSED-73](../../bugs/BUILD-ENGINE-STAGE-UNDERUSED-73.md),
  [DIALOGUE-LINK-CHOICE-COLOURS-74](../../bugs/DIALOGUE-LINK-CHOICE-COLOURS-74.md)).

### Work in progress

These are plans, not changes; none of them is in this snapshot.

- **The stats gym's sparring ring:** the partner's set moves (only punching, only blocking, being hit), a slope and fall
  station, and kits for the training types that have none yet.
- **Automated playthroughs,** parts of the game played by script from the debug commands.
- **Checks in play** of everything above and of the earlier changes that are made and tested and not yet seen in play,
  among them the werewolf form's fight, the first-person paws and the dialogue window's colours.

The rest of the open plan follows the [roadmap](../../ROADMAP.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.73](RELEASE-v0.0.73.md#in-game-checklist-for-this-release) stands. Switch on the developer commands
first (`developer 1`). Each part below is made and tested and is not yet seen in play:

- **The werewolf's fight.** Become a werewolf (`BecomeWerewolf` or `dbg werewolf on`), outdoors. With the claws put away,
  the attack button does nothing and the first-person view shows no paws while standing, walking or running. Press F: the
  paws come up and WolfEquip plays; strike: each swing plays WolfSwing, and a blow that connects plays WolfHit. Run with
  the claws put away: a breathing loop plays and stops when you stop, sneak, swim or open a window. Sneak in first person
  with the claws put away and note whether the paws show (the register entry holds that they should). With `dbg hud on`
  the left button pins the inspected target: leave that mode with the right button first. `dbg mwscript` counts the
  werewolf sounds asked and played.
- **The stats gym.** `dbg gym` enters it; `dbg gym menu` lists the skills; pick Athletics and run `dbg gym run 3`: three
  laps, each ending in a recall to the start. `dbg gym jump 5` counts five jumps. Select a spell and run `dbg gym cast 5`:
  five casts, with the magicka brought back by rest. `dbg gym spawn` and choose a creature: it stands at the ring with its
  script off. `dbg gym log on` first, then `dbg gym leave`, and check the log with `tools/gym_reference.py check`.
- **Talking by script.** In Seyda Neen after the census: `dbg autodialogue id fargoth walk guided ring`, then
  `dbg autodialogue report`. The run ends with an `Autodialogue: done:` line.
- **The dialogue window's colours.** Talk to anyone and move the pointer over the topics: unlit, under the pointer and
  pressed each show their own gold; links and Choice rows show the light blue noted in the Known list. `dbg dialrows`
  prints the colours.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The Known list of [v0.0.73](RELEASE-v0.0.73.md#known-in-this-build) stands, carried here whole, except where a
change of this snapshot is said. Still open, among others:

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
- **The dialogue topic colours are not yet seen in play:** the palette change of v0.0.73 is made and tested, and in this
  snapshot the three colours are drawn from palette entries reserved for the window; the entry stays open until a session
  shows the topics in the gold the maintainer picked
  ([DIALOGUE-HOVER-COLOURS-MISSING-73](../../bugs/DIALOGUE-HOVER-COLOURS-MISSING-73.md)). **The window's links and
  Choice rows are drawn in a light blue** near the original's link colour but not its own, and a Choice row uses the link
  colour where the original uses its answer colours
  ([DIALOGUE-LINK-CHOICE-COLOURS-74](../../bugs/DIALOGUE-LINK-CHOICE-COLOURS-74.md)).
- **In werewolf form the player could not attack in v0.0.73.** In this snapshot the claws strike once they are readied
  with F, as in the original; that is made and tested and not yet seen in play, so the entry stays open
  ([WEREWOLF-PLAYER-NO-ATTACK-73](../../bugs/WEREWOLF-PLAYER-NO-ATTACK-73.md)). **The first-person paws are not
  drawn** (seen on v0.0.73-dev11 without a view switch; `dbg werewolf` prints what each view draws)
  ([WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73](../../bugs/WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73.md)).
  The werewolf form's refusal sounds, quick keys and view are still missing
  ([WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69](../../bugs/WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69.md); its register status has
  not been checked again since v0.0.72). **A sneaking werewolf shows no paws in first person with the claws put
  away,** where the original shows them
  ([WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74](../../bugs/WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74.md)).
- **Held lockpicks and probes are not yet seen in play**
  ([PICKPROBE-DRAWN-EMPTY-HAND-70](../../bugs/PICKPROBE-DRAWN-EMPTY-HAND-70.md)); **Travel services:** the silt
  strider's destination list takes only the keyboard, with no pointer and no hover highlight, and the status bars stay
  drawn below it, so Travel services moves back in the road to a feature-complete game, from playing as the original to
  seen in play ([TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73](../../bugs/TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73.md)); **a page of the paged debug
  command list** is taller than the console shown on screen, so its first lines are out of view
  ([DBG-HELP-PAGER-PAGE-TALLER-THAN-VIEW-73](../../bugs/DBG-HELP-PAGER-PAGE-TALLER-THAN-VIEW-73.md)); whether the
  automated fight's crosshair pick finds a low creature, or one in water, is not yet seen
  ([DBG-NPCATTACK-NO-SWINGS-73](../../bugs/DBG-NPCATTACK-NO-SWINGS-73.md)); and the bare form of `dbg aw hors 0` is not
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
