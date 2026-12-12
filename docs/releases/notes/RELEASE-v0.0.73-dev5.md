# AmiWind v0.0.73-dev5 (in development)

_Last updated with AmiWind v0.0.73-dev5 (11 December 2026)._

Development snapshot, 11 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.72: On The Roadmap Again](RELEASE-v0.0.72.md).

The fifth development snapshot of v0.0.73, Enchant, Automate And Repair,. It carries the changes of
[v0.0.73-dev1](RELEASE-v0.0.73-dev1.md), [v0.0.73-dev2](RELEASE-v0.0.73-dev2.md),
[v0.0.73-dev3](RELEASE-v0.0.73-dev3.md) and [v0.0.73-dev4](RELEASE-v0.0.73-dev4.md), and adds the changes below, each tested and gated. Its emulator presets,
`AmiWind-v0.0.73-dev5-FS-UAE.fs-uae` and `AmiWind-v0.0.73-dev5-WinUAE.uae`, both start with 32 MB of Fast RAM, which
the game needs.

## New since v0.0.73-dev4

Four of the changes below are fixed in the source and have not yet been seen in a build; they are described as
changed, not as confirmed working.

- **The Imperial Prison Ship's upper deck keeps its floors and walls.** The deck's own floors and walls were not drawn
  on the upper deck, only the placed objects and the people; they are drawn again, and the hold's decorations wait for
  a view that fits
  ([PRISON-SHIP-UPPER-DECK-WORLD-GONE-73](../../bugs/PRISON-SHIP-UPPER-DECK-WORLD-GONE-73.md)). Fixed in the source,
  not yet seen in play.
- **The Census and Excise Office is drawn whole after a new game.** The office's floor, a wall and the ceiling were left
  out on the first visit, though the player stood on them: a room piece fell as a dead body, and the list of dead
  bodies is now emptied at every map load
  ([CENSUS-FLOOR-CEILING-NOT-DRAWN-73](../../bugs/CENSUS-FLOOR-CEILING-NOT-DRAWN-73.md)). Fixed in the source, not yet
  seen in play.
- **The console prints a map's title as written.** The title lines at a map load, the game's name and the place's name,
  no longer come out as unrelated letters: a title printed with a colour prefix is stored as printed, so the console
  reads "AmiWind - Seyda Neen"
  ([CONSOLE-MAP-TITLE-LETTERS-SCRAMBLED-73](../../bugs/CONSOLE-MAP-TITLE-LETTERS-SCRAMBLED-73.md)). Fixed in the
  source, not yet seen in play.
- **A script's death event waits for the player's spawn.** In the first frames after a map loads, before the player has
  spawned, a test batch no longer reports the player's death
  ([EXEC-DEATH-EVENT-ON-MAP-LOAD-73](../../bugs/EXEC-DEATH-EVENT-ON-MAP-LOAD-73.md)). Fixed in the source, not yet seen
  in play.
- **The stats gym,** a training area for testing, reached from the debug console with `dbg gym` and left back to the
  place and view the player came from, with every gain kept. It is a plain lit grid in every image, and a skill use in it
  is the game's own skill use through the game's own rules. Its first room is the Security room, with workouts for
  lockpicks and probes on a locked and trapped box, gym copies of kits of the game's items (`dbg gym kits`,
  `dbg gym give`), a log of every try and skill gain, and a reference check of the log against the game's records. The
  game cannot be saved in the gym, and no gym copy reaches a saved game. More rooms follow
  ([the stats gym](../../STATS_GYM.md)).
- **The Options window is saved when it closes** with a changed setting, so a reset or a closed emulator keeps the
  session's changes.
- **The menus' click sound can be switched off** in Options > Audio and with `dbg clicksound`; it is on by default and
  is kept in the saved settings. The four sliders of the Audio page are 25 lines high, so the click row ends inside the
  group's frame.
- **The console's help window finds and indexes.** F finds commands as the characters are typed, and I opens the index
  of its topics; the window shows its frame's rule
  above the footer without an extra thin line
  ([HELPWIN-EXTRA-THIN-RULE-73](../../bugs/HELPWIN-EXTRA-THIN-RULE-73.md)).
- **More debug console commands for scripted play tests.** `dbg tp id` goes to a placed person, creature or object by
  its record id and stands on the map's floor, never on a creature's back or a thing, facing it, and prints the map,
  cell, position and facing; `dbg consume` uses a
  carried potion or ingredient as the inventory window's Use does; `dbg rest` and `dbg wait` rest or wait a number of
  hours as the rest window does, with its refusals; and `dbg setattr` sets base attributes, alone it opens an attribute
  menu ([the console commands](../../AMIWIND_CONSOLE_COMMANDS.md)). The rest report costs one flag test a frame while
  no `dbg rest` or `dbg wait` runs.
- **The Toolkit's gallery is split into pages** of 200 rows, with a page bar above and below the list in place of a
  Show more button ([TOOLKIT-GALLERY-PAGINATION-73](../../bugs/TOOLKIT-GALLERY-PAGINATION-73.md)). The gallery also lists
  seven pictures of v0.0.72 (the lava plain, interiors, the end of the main quest, the dialogue and note windows), the
  inventory window on its clothing tab and the item details of three armour pieces, and the Options window's Audio page
  ([the gallery](../../GALLERY_INDEX.md)).
- **The register** holds the reports filed while this snapshot was made; the findings about the builder and the test
  tools are in the [bug tracker](../../BUGS.md).

### Work in progress

These are plans, not changes; none of them is in this snapshot.

- **The remaining sounds:** the 55 sound records the game uses and does not play yet, each with its register entry in
  the sound table.
- **More rooms in the stats gym:** training for the other skills (a sparring partner, a slope station, running,
  jumping, swimming, combat and magic), each skill's gain per use, the level progress and their keeping in the save
  measured in play against the original's rules ([the stats gym](../../STATS_GYM.md)).
- **Scripted play tests** of the other game windows, through the screen report.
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

- On the Imperial Prison Ship's upper deck, look around: the ship's floors and walls are drawn, not only the objects and
  people. In the Census and Excise Office after a new game, look at the floor, the walls and the ceiling.
- Open the console at a map load: the title lines read as written, with the game's name and the place's name.
- In the console, enter `dbg gym`: the gym opens; `dbg gym leave` returns to the same place and view.
- Open Options > Audio and switch the menu click off and on; change a setting, close the window and reset the
  emulator: the setting is kept.
- In the console, enter `dbg help`, press F and type part of a command's name: the list narrows; press I for the topic
  index.

The checklists of [v0.0.73-dev4](RELEASE-v0.0.73-dev4.md#in-game-checklist-for-this-snapshot),
[v0.0.73-dev3](RELEASE-v0.0.73-dev3.md#in-game-checklist-for-this-snapshot),
[v0.0.73-dev2](RELEASE-v0.0.73-dev2.md#in-game-checklist-for-this-snapshot) and
[v0.0.73-dev1](RELEASE-v0.0.73-dev1.md#in-game-checklist-for-this-snapshot) stand, and the
[checklist of v0.0.72](RELEASE-v0.0.72.md#in-game-checklist-for-this-release) for everything else, with the checklists
of its snapshots.

## Known in this build

The Known list of v0.0.73-dev4, which is that of v0.0.72, stands, carried here whole: none of its entries is fixed
by this snapshot's changes. The entries found while this snapshot was made are listed under the register above, and two found in
v0.0.73-dev3 are added below. Each is open in the register until it is seen:

- **Some characters are drawn without a face,** a pale surface in the hair's texture where the face should be, or with a
  flattened face: to keep a reduced head inside its hair, the bake moves the head's points in to just inside the first
  hair surface on the line from the head's centre, and some hair models have a surface that runs inside the skull, which
  pulls the face in behind it. The rule dates from v0.0.54. Measured on every head and hair pairing of the game's
  characters, the face is pulled in by more than 0.3 units on 554 of 960 pairings. A fix is written and tested and is
  not in this build: it needs every character model to be baked again
  ([NPC-FACE-TEXTURE-BROKEN-BALMORA-73](../../bugs/NPC-FACE-TEXTURE-BROKEN-BALMORA-73.md)).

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
- **Travel services:** the silt strider's destination list takes only the keyboard, with no pointer and no hover
  highlight, and the status bars stay drawn below it. It was found in v0.0.73-dev3 and is open, so Travel services moves
  back in the road to a feature-complete game, from playing as the original to seen in play
  ([TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73](../../bugs/TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73.md)).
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
