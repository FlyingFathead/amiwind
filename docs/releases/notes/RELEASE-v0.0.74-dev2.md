# AmiWind v0.0.74-dev2 (in development)

_Last updated with AmiWind v0.0.74-dev2 (14 December 2026)._

Development snapshot, 14 December 2026, in development. Running on CHIM Engine v0.2.2. Previous snapshot:
[v0.0.74-dev1](RELEASE-v0.0.74-dev1.md). Previous release: [v0.0.73: Enchant, Automate And Repair](RELEASE-v0.0.73.md).

The second development snapshot of v0.0.74. It carries the werewolf's first-person paws while sneaking, the
first-person claws in the original's dark grey, the stats gym's ring made to hold up in play, the ring's aim, two fixes of the debug console, the weapon skills trained by every blow
that passes the hit chance, and the first two sets of automated playthroughs, each tested and gated and listed below,
each with what is seen in play of it. Its emulator presets, `AmiWind-v0.0.74-dev2-FS-UAE.fs-uae` and
`AmiWind-v0.0.74-dev2-WinUAE.uae`, both start with 32 MB of Fast RAM, which the game needs.

Whether a change has been seen in play comes from the bug tracker's own records: a change with a recorded test session
in the emulator says so, and every other change is not yet seen in play; each change below says which it is.

## New since v0.0.74-dev1

- **A sneaking werewolf shows its paws in first person with the claws put away,** as the original does. Standing, the
  paws move on the original's sneaking idle; moving, on the sneak gait of the movement (forward, back, or to a side when
  the side movement is over twice the forward one), its lead-in once and then its loop; they go below the view again
  when the sneak ends. The first-person arm table holds two more stances for it and the bake stops when a werewolf file
  lacks one of the groups ([the werewolf's first-person model](../../THIRD_PERSON.md#the-werewolf),
  [the werewolf's claws](../../COMBAT.md#the-werewolfs-claws-v0068),
  [WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74](../../bugs/WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74.md)). Made and
  tested, not seen in play yet; the paws while running are not checked yet either.
- **The werewolf's first-person claws are drawn in the original's dark grey.** In the original each claw is a small cone
  mapped onto a near-black square of the first-person texture. The reduced model folds nine of the ten claws into their
  fingertips, and those fingertip faces took the finger ends of the hand picture, a reddish brown. The first-person bake
  now gives each claw's colour to the fingertip faces where its claw was folded in: all ten tips are drawn in the
  palette's nearest match to the original's dark grey. The model's points, faces and bones are unchanged, and only the
  werewolf's first-person arms are baked again ([the werewolf's first-person model](../../THIRD_PERSON.md#the-werewolf),
  [WEREWOLF-FP-CLAWS-NOT-GREY-74](../../bugs/WEREWOLF-FP-CLAWS-NOT-GREY-74.md)). Made and tested, not seen in play yet.
  The tips are blunt rather than pointed, because the claws themselves are cut back into the fingertips
  ([WEREWOLF-FP-CLAWS-CUT-BACK-74](../../bugs/WEREWOLF-FP-CLAWS-CUT-BACK-74.md)).
- **Seen in play on the v0.0.74-dev1 image, the werewolf's claws strike once they are readied.** In a scripted session
  in the stats gym, the claws are readied with the ready key as in the original, and then strike in first and in third
  person for the original's damage: Hand-to-Hand times the swing times the claw multiplier times the hand-to-hand health
  share, 125 at a full swing with Hand-to-Hand 100. The paws came back after switching the view away and back
  ([WEREWOLF-PLAYER-NO-ATTACK-73](../../bugs/WEREWOLF-PLAYER-NO-ATTACK-73.md),
  [WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73](../../bugs/WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73.md)).
- **The stats gym's ring has been seen in play** (the strike, take and block roles, in the v0.0.74-dev1 image against a
  mudcrab: strike with a long blade and with the werewolf's claws, take in light armour, block with a shield), and the
  ring part of those logs passes the reference model. Two faults found there are fixed on this line: with the inspect HUD
  on (`dbg hud on`) each press of the strike ring's attack button was taken as a pin of the inspected target, so no blow
  landed; and a partner killed by one blow ended the strike ring before its count of blows was reached, where it is now
  put back as a worn one is; in take and block a death still ends the station
  ([the stats gym](../../STATS_GYM.md),
  [GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74](../../bugs/GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74.md),
  [GYM-RING-STRIKE-ENDS-AT-FIRST-KILL-74](../../bugs/GYM-RING-STRIKE-ENDS-AT-FIRST-KILL-74.md)). The two fixes are made
  and tested and not seen in play yet.
- **Aiming in the automation.** While the ring runs, the view is kept on its partner's centre of mass (a person's chest,
  a creature's body middle), turned and tilted every frame, so a small creature below the view is looked down at and the
  crosshair and the blows are on it. Seen in play on the v0.0.74-dev1 image with the session's own aim line (the view
  tilted 31 degrees down onto a mudcrab); the ring aiming by itself is new in this snapshot and not seen in play yet.
  The macro library now refuses a macro or session that presses the attack with no aim at the target before it
  ([the macro library](../../../tests/macros/README.md), "Adding one";
  [GYM-RING-AIM-CENTRE-MASS-74](../../bugs/GYM-RING-AIM-CENTRE-MASS-74.md)).
- **Weapon skills train on every blow that passes the hit chance,** as in the original: the player's blow that is blocked
  or that has no effect (a full resistance to normal weapons) trains the weapon's skill (Hand-to-hand for fists) like one
  that lands, and so does a shot that has no effect (Marksman or the thrown weapon's skill); before, only a blow or a shot
  that landed with an effect trained it ([combat](../../COMBAT.md),
  [MELEE-BLOCKED-BLOW-NO-WEAPON-USE-74](../../bugs/MELEE-BLOCKED-BLOW-NO-WEAPON-USE-74.md)). Checked by tests, not seen
  in play yet.
- **The debug console.** The stats gym's station words (`dbg gym spawn`, `ring`, `menu`, `log`, `kits`) reach their
  commands: the first lost their own word on the way, so `dbg gym spawn mudcrab` arrived as an unknown word. A guided
  step of `dbg autodialogue` written `TOPIC=INFO` is no longer refused as an unknown debug command
  ([DBG-SUBWORD-ROUTE-DROPPED-62](../../bugs/DBG-SUBWORD-ROUTE-DROPPED-62.md),
  [AUTODIALOGUE-STEP-EQUALS-REFUSED-74](../../bugs/AUTODIALOGUE-STEP-EQUALS-REFUSED-74.md)). The autodialogue's guided
  topic was seen in play on the v0.0.74-dev1 image (Fargoth's ring topic in Seyda Neen, by the command itself); the gym
  words are made and tested and not seen in play yet.
- **Automated playthroughs begin.** The main quest's opening, from the census office in Seyda Neen with the package to
  Caius Cosades in Balmora (the package handed over, the Blades joined, the first orders and the orders to see Hasphat
  Antabolis, all kept over a save and its load), is one macro with a ten-rung verdict that names the first rung that
  failed (`tests/macros/quests/main/opening_seyda_to_caius.awdbg`, `tools/quest_ladder.py`; [the macro
  library](../../MACROS.md), [FS-UAE development guide](../../FS-UAE-DEVELOPMENT.md)). Checked by tests, not run in the
  game yet.
- **The seen-in-play sweep.** The rows of the game feature table that are not yet seen in play are listed, 40 of them,
  and the first ten have a macro that goes to a real place of the row, does the thing and waits for what proves it: a
  conversation answer's script, a skill book, a scroll, a bar counter flap, a locked door, a container with its own
  script, a cursed item, a temple shrine, a blessing stone of Solstheim and a signpost
  (`tests/macros/sweep.json`, `tests/macros/sweep/`; [the macro library](../../MACROS.md#the-seen-in-play-sweep)). Checked
  by tests, not run in the game yet.
- **The register** holds the entries filed or changed on this line: the stats gym's ring and its aim, the werewolf's
  first-person claws colour, the console's autodialogue step and the gym's help line read as a fixed key by a test
  ([GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74](../../bugs/GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74.md),
  [GYM-RING-STRIKE-ENDS-AT-FIRST-KILL-74](../../bugs/GYM-RING-STRIKE-ENDS-AT-FIRST-KILL-74.md),
  [GYM-RING-AIM-CENTRE-MASS-74](../../bugs/GYM-RING-AIM-CENTRE-MASS-74.md),
  [WEREWOLF-FP-CLAWS-NOT-GREY-74](../../bugs/WEREWOLF-FP-CLAWS-NOT-GREY-74.md),
  [AUTODIALOGUE-STEP-EQUALS-REFUSED-74](../../bugs/AUTODIALOGUE-STEP-EQUALS-REFUSED-74.md),
  [GYM-HELP-READ-AS-FIXED-KEY-74](../../bugs/GYM-HELP-READ-AS-FIXED-KEY-74.md),
  [MELEE-BLOCKED-BLOW-NO-WEAPON-USE-74](../../bugs/MELEE-BLOCKED-BLOW-NO-WEAPON-USE-74.md)); a build that compiled the
  engine with two jobs was closed as a duplicate of an older entry
  ([BUILD-ENGINE-TWO-JOBS-IN-REUSE-BUILD-74](../../bugs/BUILD-ENGINE-TWO-JOBS-IN-REUSE-BUILD-74.md)).

### Work in progress

These are plans, not changes; none of them is in this snapshot.

- **The automated playthroughs in the game:** the quest macro and the sweep's ten macros run in the emulator, each with
  its stills and its verdict, and the rest of the sweep's rows after them.
- **The werewolf form:** the paws while running, the form's refusal sounds, quick keys and view.
- **The stats gym:** the remaining stations in play, a slope and fall station, and kits for the training types that have
  none yet.
- **Checks in play** of everything above and of the earlier changes that are made and tested and not yet seen in play,
  among them the dialogue window's colours.

The rest of the open plan follows the [roadmap](../../ROADMAP.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.74-dev1](RELEASE-v0.0.74-dev1.md#in-game-checklist-for-this-snapshot) stands. Switch on the
developer commands first (`developer 1`). Each part below is made and tested and is not yet seen in play unless it says
so:

- **The werewolf.** Become a werewolf (`BecomeWerewolf` or `dbg werewolf on`), outdoors. Press the ready key: the claws
  are readied and the attack button strikes (seen in play on the v0.0.74-dev1 image). Put the claws away, sneak in first
  person, stand and then move forward, back and to the sides: the paws show on the sneaking idle and on the sneak gait of
  each move, and go below the view when the sneak ends. Switch the view away and back with the claws readied: the paws
  stay. `dbg werewolf` names the group the paws are on and why no paws are drawn while sneaking. With the claws readied
  in first person, in daylight, all ten fingertips are dark grey, as the original's claws are, and the rest of the paw
  looks as before; the tips are blunt (noted in the Known list).
- **The stats gym ring.** `dbg gym` enters it; `dbg gym spawn mudcrab`, then `dbg gym ring strike 5`: five blows, with
  `dbg hud on` too, and the view on the creature's middle while it runs; `dbg gym ring take 3` and `dbg gym ring block 3`
  as well. A partner killed by a blow of the strike ring comes back and the count goes on. `dbg gym log on` first, then
  `dbg gym leave`, and check the log with `tools/gym_reference.py check`.
- **Weapon skill use.** In the gym or outdoors, strike a partner that blocks with a shield and a creature that takes no
  harm from normal weapons: the weapon's skill progress rises with each blow that passes the hit chance (the end line of
  the gym's ring counts the skill uses).
- **The console words.** `dbg gym spawn`, `ring`, `menu`, `log` and `kits` each reach the gym with their own word; in
  Seyda Neen after the census, `dbg autodialogue id fargoth walk guided ring=22579` is accepted.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The Known list of [v0.0.74-dev1](RELEASE-v0.0.74-dev1.md#known-in-this-build), which carries that of
[v0.0.73](RELEASE-v0.0.73.md#known-in-this-build) whole, stands, except where a change of this snapshot is said. Still
open, among others:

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
  ([WEREWOLF-PLAYER-NO-ATTACK-73](../../bugs/WEREWOLF-PLAYER-NO-ATTACK-73.md)), and the paws came back after a view
  switch in the same session, while that entry stays open until its own step is recorded
  ([WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73](../../bugs/WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73.md);
  `dbg werewolf` prints what each view draws). **The first-person claws are cut back into the fingertips:** the
  reduced model keeps nine of the ten claws only as blunt dark tips, where the original has small pointed cones, and
  the model shape check does not judge parts as small as a claw
  ([WEREWOLF-FP-CLAWS-CUT-BACK-74](../../bugs/WEREWOLF-FP-CLAWS-CUT-BACK-74.md)); their colour is fixed in this
  snapshot and not seen in play yet
  ([WEREWOLF-FP-CLAWS-NOT-GREY-74](../../bugs/WEREWOLF-FP-CLAWS-NOT-GREY-74.md)). The sneaking werewolf's paws are
  made and tested and not seen in play, so their entry stays open
  ([WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74](../../bugs/WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74.md)). The
  werewolf form's refusal sounds, quick keys and view are still missing
  ([WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69](../../bugs/WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69.md); its register status has
  not been checked again since v0.0.72).
- **The stats gym's ring:** the two fixes of this snapshot and its aim are not seen in play, and the gym's help and
  stations beyond the ring are checked by tests only
  ([GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74](../../bugs/GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74.md),
  [GYM-RING-STRIKE-ENDS-AT-FIRST-KILL-74](../../bugs/GYM-RING-STRIKE-ENDS-AT-FIRST-KILL-74.md),
  [GYM-RING-AIM-CENTRE-MASS-74](../../bugs/GYM-RING-AIM-CENTRE-MASS-74.md)). A weapon's skill use on a blocked blow is
  checked by tests, not seen in play
  ([MELEE-BLOCKED-BLOW-NO-WEAPON-USE-74](../../bugs/MELEE-BLOCKED-BLOW-NO-WEAPON-USE-74.md)).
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
