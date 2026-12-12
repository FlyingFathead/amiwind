# AmiWind v0.0.73-dev3 (in development)

_Last updated with AmiWind v0.0.73-dev3 (11 December 2026)._

Development snapshot, 11 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.72: On The Roadmap Again](RELEASE-v0.0.72.md).

The third development snapshot of v0.0.73, Enchant, Automate And Repair,. It carries the three changes of
[v0.0.73-dev1](RELEASE-v0.0.73-dev1.md) and the three of [v0.0.73-dev2](RELEASE-v0.0.73-dev2.md), and adds the changes
below, each tested and gated. Its emulator presets, `AmiWind-v0.0.73-dev3-FS-UAE.fs-uae` and
`AmiWind-v0.0.73-dev3-WinUAE.uae`, both start with 32 MB of Fast RAM, which the game needs.

## New since v0.0.73-dev2

- **The inventory window plays the original's sounds.** Putting an item on plays the item's up sound and taking it off
  its down sound, and dropping one item plays the up sound and then the down sound, the original's pick and drop. The
  sound follows the item's kind as the original's does: a weapon by its type, an armour piece by its weight class, a
  ring or other clothing, gold, books, potions, ingredients, apparatus, lockpicks, probes, repair tools, and the misc
  sound for every other item. A click on a category tab, on an entry of the right button's menu or on the count box's
  OK or Cancel plays the menu click, and so does the next category by the Tab key. Drinking a potion and eating an
  ingredient keep their own sounds, and nothing plays when an action is refused
  ([the inventory](../../INVENTORY.md),
  [INVENTORY-ACTIONS-NO-SOUND-73](../../bugs/INVENTORY-ACTIONS-NO-SOUND-73.md)).
- **The inventory row under the pointer lights up.** The item row under the mouse pointer has its name and count drawn
  in the original's hover colour for text, and in its pressed colour while the left button is held on it. The row that
  lights up is the row a click picks; nothing lights while the count box, the information box or the right button's
  menu is over the list ([INVENTORY-ROW-NO-HOVER-73](../../bugs/INVENTORY-ROW-NO-HOVER-73.md)). The item's information
  box on hover, where the original shows it, is not in yet
  ([INVENTORY-HOVER-NO-ITEM-INFO-73](../../bugs/INVENTORY-HOVER-NO-ITEM-INFO-73.md)).
- **Debug console commands for scripted play tests.** `dbg invrows` lists the open inventory's visible rows with their
  screen rectangles, counts, worn marks, record ids and names, the row lit under the pointer and the last sound the
  window asked for; `dbg pointer` also reports the inventory's lit row. `dbg events` prints the game's changes as
  console lines with the masters' record ids: the journal, quest marks, topics, the player's items, bounty and
  reputation, faction standing, spells, a script's global sets and deaths. It is off by default, not saved, and never
  changes the game ([the console commands](../../AMIWIND_CONSOLE_COMMANDS.md)).
- **Where AmiWind stands on speed.** The front page and the pages that gave the classic 68060 frame rates first now
  open with the target: a 68040 with FPU run with a JIT. On a Raspberry Pi 4B with Amiberry the game plays at about 10
  to 50 frames a second depending on the scene (measured with v0.0.56-dev1), the heaviest places still dip, and the
  October 2026 figures from classic 68060 boards are the check that the game starts and fits in memory, not the target
  ([real hardware](../../REAL_HARDWARE.md)).
- **The register** holds the reports filed while this snapshot was made. Sounds of the original the game does not play
  yet: taking an item from the world ([ITEM-UP-DOWN-SOUNDS-SILENT-73](../../bugs/ITEM-UP-DOWN-SOUNDS-SILENT-73.md)),
  books, scrolls and the journal ([BOOK-OPEN-SOUND-SILENT-73](../../bugs/BOOK-OPEN-SOUND-SILENT-73.md),
  [BOOK-JOURNAL-SOUNDS-SILENT-73](../../bugs/BOOK-JOURNAL-SOUNDS-SILENT-73.md)), the dialogue's services
  ([DIALOGUE-SERVICE-SOUNDS-SILENT-73](../../bugs/DIALOGUE-SERVICE-SOUNDS-SILENT-73.md)), enchanting
  ([ENCHANT-SOUNDS-SILENT-73](../../bugs/ENCHANT-SOUNDS-SILENT-73.md)), the sounds a creature's own animation names
  ([CREATURE-SOUND-KEYS-SILENT-73](../../bugs/CREATURE-SOUND-KEYS-SILENT-73.md)), lava
  ([LAVA-HURT-SOUND-SILENT-73](../../bugs/LAVA-HURT-SOUND-SILENT-73.md)), the Sound spell effect
  ([MAGIC-SOUND-EFFECT-SILENT-73](../../bugs/MAGIC-SOUND-EFFECT-SILENT-73.md)), the cast sounds of six schools of magic
  ([MAGIC-SCHOOL-CAST-SOUNDS-NOT-IN-IMAGE-73](../../bugs/MAGIC-SCHOOL-CAST-SOUNDS-NOT-IN-IMAGE-73.md)), the buttons of
  the rest window and the message boxes ([MENU-CLICK-SOUND-MISSING-73](../../bugs/MENU-CLICK-SOUND-MISSING-73.md)),
  opening the menus ([MENU-SIZE-SOUND-SILENT-73](../../bugs/MENU-SIZE-SOUND-SILENT-73.md)), and a short sound started
  in a frame that runs long ([SOUND-LOST-IN-LONG-FRAME-73](../../bugs/SOUND-LOST-IN-LONG-FRAME-73.md)); one frame was
  held for about five seconds while a sound file was read
  ([SOUND-READ-FIVE-SECOND-FRAME-73](../../bugs/SOUND-READ-FIVE-SECOND-FRAME-73.md)). The inventory has no drag to the
  character picture or into the world
  ([INVENTORY-NO-DRAG-TO-DOLL-OR-WORLD-73](../../bugs/INVENTORY-NO-DRAG-TO-DOLL-OR-WORLD-73.md)), and a worn piece
  shares one row with a carried copy of the same kind, so the worn piece's wear is not shown there
  ([INVENTORY-WORN-COPY-SHARES-ROW-73](../../bugs/INVENTORY-WORN-COPY-SHARES-ROW-73.md)). Other characters' armour,
  weapons and shields do not keep their wear
  ([NPC-GEAR-CONDITION-NOT-KEPT-73](../../bugs/NPC-GEAR-CONDITION-NOT-KEPT-73.md)). Text that books and scrolls mark
  for the Daedric letters is drawn in the ordinary book font
  ([BOOK-DAEDRIC-FACE-DRAWN-LATIN-73](../../bugs/BOOK-DAEDRIC-FACE-DRAWN-LATIN-73.md)). The console runs the game
  slowly while it is open over it, and in its default mode the help window does not scroll and a paged listing ignores
  its keys ([CONSOLE-UP-FRAME-RATE-LOW-73](../../bugs/CONSOLE-UP-FRAME-RATE-LOW-73.md),
  [CONSOLE-PAGER-KEYS-TERMINAL-73](../../bugs/CONSOLE-PAGER-KEYS-TERMINAL-73.md)). In magic and scripts: a
  checkerboard pattern around a creature while a Soul Trap spell lands on it
  ([SPELL-HIT-CHECKERBOARD-73](../../bugs/SPELL-HIT-CHECKERBOARD-73.md)), Spellmaking and Enchanting offering every
  range for every effect ([EFFECT-FIXED-FLAGS-MISSING-73](../../bugs/EFFECT-FIXED-FLAGS-MISSING-73.md)), a spell cast
  shortly after a load dropped without a message
  ([CAST-DROPPED-AFTER-LOAD-73](../../bugs/CAST-DROPPED-AFTER-LOAD-73.md)), the first AddSoulGem of a game adding no
  gem ([ADDSOULGEM-FIRST-GEM-73](../../bugs/ADDSOULGEM-FIRST-GEM-73.md)), and the debug kill leaving a death
  unrecorded for scripts for a while
  ([DEBUG-KILL-DEATH-LATE-TO-RECORD-73](../../bugs/DEBUG-KILL-DEATH-LATE-TO-RECORD-73.md)). The findings about the
  builder and the test tools, and one more report on an open entry about the development snapshots' deliveries
  ([DEV-KIT-REGISTER-DOCS-STALE-72](../../bugs/DEV-KIT-REGISTER-DOCS-STALE-72.md)), are in the
  [bug tracker](../../BUGS.md).

### Work in progress

These are plans, not changes; none of them is in this snapshot.

- **Every action plays the original's sounds:** each sound the original uses mapped to its event in one checked table,
  or listed as a known gap with its fix planned.
- **Enchanting and repair completed:** a trapped soul put into an item at an enchanter or by the player, and worn
  armour losing condition where a blow lands, with the original's repair list for the damaged items.
- **Mark and Recall,** the spells by the original's rules, and numbered debug marks for testing.
- **A training area for testing,** reached from the debug console, where each skill's gain per use, the level progress
  and their keeping in the save are measured in play against the original's rules, with debug commands to rest or wait
  a number of hours, to use a consumable item, to set attributes and to give or take a whole set of gear.
- **Scripted play tests:** the other game windows reporting what they draw and what can be clicked, as the inventory
  now does; a quicker way for the test sessions to send their console commands to the game; and a console command that
  turns the engine's debug text off completely, kept between sessions and in the options.
- **The character and creature models brought to the model shape check.** The models that shipped in v0.0.72 as an
  exception are to be reduced so that each keeps the original's outer measurements, its surfaces closed and its parts
  joined, with a build that stops on a model that does not
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md),
  [MESH-REDUCTION-SEAMS-62](../../bugs/MESH-REDUCTION-SEAMS-62.md),
  [ACTOR-MODELS-WORSE-THAN-V067-72](../../bugs/ACTOR-MODELS-WORSE-THAN-V067-72.md)).

The rest of the open plan follows the [roadmap](../../ROADMAP.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

- Open the inventory, put a weapon on and take it off: the weapon's up and down sounds play. Do the same with a piece of
  armour and a ring, drop one item, and click a category tab and press Tab: each plays its own sound, the tab the menu
  click.
- Move the pointer over the item rows: the row under the pointer is lit, in a brighter colour while the left button is
  held on it, and goes back when the pointer moves off; nothing lights while the count box or the right button's menu
  is open.
- Open the console with the inventory open and enter `dbg invrows`: the visible rows are listed with their rectangles.
  Enter `dbg events on`, close the console and pick up an item: an Event line names it by its record id.

The checklists of [v0.0.73-dev2](RELEASE-v0.0.73-dev2.md#in-game-checklist-for-this-snapshot) (a light that goes out
in water, the dialogue window lit under the pointer, `dbg dialrows`) and
[v0.0.73-dev1](RELEASE-v0.0.73-dev1.md#in-game-checklist-for-this-snapshot) (a light that burns out, a held light kept
by a quick load, the progress bar) stand, and the
[checklist of v0.0.72](RELEASE-v0.0.72.md#in-game-checklist-for-this-release) for everything else, with the checklists
of its snapshots.

## Known in this build

The Known list of v0.0.73-dev2, which is that of v0.0.72, stands, carried here whole: none of its entries is fixed by
this snapshot's changes. The entries found while this snapshot was made are listed under the register above. Each is
open in the register until it is seen:

- **The character and creature models are today's and do not pass the model shape check; they ship as an exception, by
  the maintainer's decision.** No reduction, geometry check or stop of the bake changed since v0.0.72-dev8. The check of
  a reduced model's outer measurements against the original failed 102 of the 106 models it measured in the v0.0.72-dev7
  build; the pack guar fails it too, measured on the model it ships (v0.0.72-dev7). The builder stops on a model in two
  cases only, the cliff racer's whole-model check and a model that measures worse than its recorded outer-hull row; the
  bake's seam stop and the character body check report without stopping the build, so models with openings, broken
  joins or thinned limbs reach the game. Two open items carry the work: a normal build stops on an actor model whose
  geometry fails its checks, and a warning or a recorded baseline is never the default acceptance; and the actor model
  reduction keeps every surface closed and every neighbouring part joined, picks the cheapest result that does so, and
  reports a model whose budget cannot be met that way instead of loosening either rule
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
- **Large rooms still take seconds to load,** and the faster loads of v0.0.72 are measured on test builds, not yet in
  play on a release image; the entry stays open until they are seen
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
  thrown sparks are shown by a replay and a test, not yet in play; the smoke puffs are see-through in their emitter's
  own colour, as in v0.0.72, and may be hard to see against a grey sky; a change that draws them twice as wide is held
  back until its frame time is measured again
  ([SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72](../../bugs/SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72.md)).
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
