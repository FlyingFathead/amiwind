# AmiWind v0.0.73-dev4 (in development)

_Last updated with AmiWind v0.0.73-dev4 (11 December 2026)._

Development snapshot, 11 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.72: On The Roadmap Again](RELEASE-v0.0.72.md).

The fourth development snapshot of v0.0.73, Enchant, Automate And Repair,. It carries the changes of
[v0.0.73-dev1](RELEASE-v0.0.73-dev1.md), [v0.0.73-dev2](RELEASE-v0.0.73-dev2.md) and
[v0.0.73-dev3](RELEASE-v0.0.73-dev3.md), and adds the changes below, each tested and gated. Its emulator presets,
`AmiWind-v0.0.73-dev4-FS-UAE.fs-uae` and `AmiWind-v0.0.73-dev4-WinUAE.uae`, both start with 32 MB of Fast RAM, which
the game needs.

## New since v0.0.73-dev3

- **Enchanting with soul gems, by the player too.** A creature that dies under the player's Soultrap fills the
  smallest empty soul gem that holds its soul, with the game's line and sound; Soultrap on a person or on a creature
  without a soul does not land and says so; a soul gem's information lists the souls of its filled copies with their
  value. A filled soul gem used from the inventory asks whether to recharge an enchanted item or make one: recharging
  lists the items that have spent charge and rolls the original's chance; making one opens the enchanting window with
  the player as the enchanter (no price, the player's own chance, the gem spent either way). The enchanting service and
  the player's own enchanting have a window of their own, with the row under the pointer lit and the effect's
  description in a box of its own, and they offer each effect only the ranges, magnitude and duration its record allows
  ([the enchanting window](../../ENCHANTING_WINDOW.md),
  [ENCHANT-WINDOW-IN-DIALOGUE-LIST-73](../../bugs/ENCHANT-WINDOW-IN-DIALOGUE-LIST-73.md),
  [EFFECT-FIXED-FLAGS-MISSING-73](../../bugs/EFFECT-FIXED-FLAGS-MISSING-73.md)). The window is checked by tests and not
  yet seen in play.
- **Wear and repair as in the original.** Every worn armour piece of the player wears when a blow lands on it, by the
  damage its armour took off, and a weapon, shield or armour piece at 0 is taken off and cannot be worn until it is
  repaired ([ARMOUR-PIECE-NO-WEAR-73](../../bugs/ARMOUR-PIECE-NO-WEAR-73.md)). The repair window stays open between
  tries, one try a click, and shows a line with Armorer, Strength, Luck, the fatigue share, the chance in percent and the
  most one success restores; its rows read whole points, as the item's information box does
  ([REPAIR-ROW-CONDITION-POINT-LOST-73](../../bugs/REPAIR-ROW-CONDITION-POINT-LOST-73.md)), and the item box names a
  repair tool's action in full ([ITEM-INFO-ACTION-LABEL-CUT-73](../../bugs/ITEM-INFO-ACTION-LABEL-CUT-73.md)). Other
  characters' armour pieces do not wear yet.
- **Every text in a message box fits.** The buttons are sized to their labels and placed one under another when a row
  does not fit, a box grows to keep every line of its text, and the console font is used only as the last resort; a
  shrine's blessing box shows its two long labels whole
  ([SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72](../../bugs/SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72.md)).
- **Mark and Recall,** the game's own spells, kept in the saved game. Seen in play: the failed cast, Mark in Seyda Neen
  and in Mournhold, a save and a load, Recall into a room and outdoors with its hit heard, and the refusal with the
  game's line while a script disables teleporting. A successful Mark or Recall is one use of Mysticism, a failed one none.
  A spell cast just after a load now goes off
  ([CAST-DROPPED-AFTER-LOAD-73](../../bugs/CAST-DROPPED-AFTER-LOAD-73.md)), and numbered debug marks (`dbg mark`,
  `dbg recall`) are kept for testing ([magic effects](../../MAGIC_EFFECTS.md)).
- **The original's sounds for landing, swimming and lava.** Landing from a jump or a fall plays the original's landing
  sound, on land and in water ([LANDING-SOUND-SILENT-70](../../bugs/LANDING-SOUND-SILENT-70.md)); under water the
  underwater loop plays ([UNDERWATER-SOUND-SILENT-70](../../bugs/UNDERWATER-SOUND-SILENT-70.md)); the water's lapping
  plays near the sea ([NEAR-WATER-SOUND-SILENT-70](../../bugs/NEAR-WATER-SOUND-SILENT-70.md), a room's water still to
  come); and lava plays Health Damage as it hurts the player
  ([LAVA-HURT-SOUND-SILENT-73](../../bugs/LAVA-HURT-SOUND-SILENT-73.md), other characters still to come). Every sound
  record of the original is mapped to the event that plays it in one checked table: of the 554 the game uses, 489 play,
  10 in part and 55 not yet ([the sound table](../../SOUND_PARITY.md)).
- **Each letter as the original draws it.** Every byte of the game's text is drawn with the glyph the original shows,
  so brackets are brackets again in books and in the interface, and the accented letters of the TrueType face carry the
  original's accent ([FONT-TTF-COVERAGE-32](../../bugs/FONT-TTF-COVERAGE-32.md),
  [FONT-BITMAP-INDEX-32](../../bugs/FONT-BITMAP-INDEX-32.md),
  [BOOK-PICTURE-MARKER-SHOWN-67](../../bugs/BOOK-PICTURE-MARKER-SHOWN-67.md)). Checked on the font sheets, not yet on
  screen in play. The dialogue window's answers and topics are still drawn in the console font without accents
  ([DIALOGUE-ACCENTS-DROPPED-CONSOLE-FONT-73](../../bugs/DIALOGUE-ACCENTS-DROPPED-CONSOLE-FONT-73.md)).
- **The global Random100 is rolled every frame** outside the menus, as the game's Main script does, so the scripts that
  read it no longer always read 0
  ([MWSCRIPT-MAIN-RANDOM100-NOT-ROLLED-69](../../bugs/MWSCRIPT-MAIN-RANDOM100-NOT-ROLLED-69.md)).
- **The debug console.** `dbg help` opens a scrolling window of every debug command, and the help window and paged
  listings take their keys in the default console mode
  ([CONSOLE-PAGER-KEYS-TERMINAL-73](../../bugs/CONSOLE-PAGER-KEYS-TERMINAL-73.md)); `dbg consolestream on`, `off` and
  `silent`, `dbg all off` and `dbg status` turn the engine's debug text and overlays off, with their cost measured
  ([debug cost](../../performance/DEBUG_COST.md)); `dbg screen` describes the open windows, their texts and their click
  targets for scripted play tests ([the screen report](../../DEBUG_SCREEN_REPORT.md)); and a script file can answer
  events and run several command steps a frame ([the console channel](../../performance/CONSOLE-CHANNEL.md),
  [the console commands](../../AMIWIND_CONSOLE_COMMANDS.md)).
- **The Toolkit** keeps its own server running and serves a copy of a finished build from the builder's own tools, and
  has a gallery of the pictures and clips taken while the game is made, with where each was taken
  ([the gallery](../../GALLERY_INDEX.md), [the Toolkit](../../AMIWIND_TOOLKIT.md)). Its server only reads.
- **The documentation** has notes on networking for two Amigas ([networking](../../NETWORKING.md)), and the road to a
  feature-complete game records each row's stage with the evidence for it ([the roadmap](../../ROADMAP.md)).
- **The register** holds the reports filed while this snapshot was made; the findings about the builder and the test
  tools are in the [bug tracker](../../BUGS.md).

### Work in progress

These are plans, not changes; none of them is in this snapshot.

- **The remaining sounds:** the 55 sound records the game uses and does not play yet, each with its register entry in
  the sound table.
- **A training area for testing,** reached from the debug console, where each skill's gain per use, the level progress
  and their keeping in the save are measured in play against the original's rules.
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

- At an enchanter, choose enchanting: its own window opens, the row under the pointer is lit, and an effect offers only
  the ranges its record allows. Use a filled soul gem from the inventory: it asks whether to recharge or make an item.
- Let a creature strike the player, then open a repair hammer's window: the armour piece that was hit has lost
  condition, the window stays open between tries, and its line shows the chance.
- Cast Mark, walk away and cast Recall: the player is taken back to the mark, also after a save and a load.
- Jump and land on the ground and into water, then swim under: the landing sounds and the underwater loop play.
- Open a book with brackets in its text: they show as brackets. In the console, enter `dbg help`: a scrolling window of
  the debug commands opens.

The checklists of [v0.0.73-dev3](RELEASE-v0.0.73-dev3.md#in-game-checklist-for-this-snapshot),
[v0.0.73-dev2](RELEASE-v0.0.73-dev2.md#in-game-checklist-for-this-snapshot) and
[v0.0.73-dev1](RELEASE-v0.0.73-dev1.md#in-game-checklist-for-this-snapshot) stand, and the
[checklist of v0.0.72](RELEASE-v0.0.72.md#in-game-checklist-for-this-release) for everything else, with the checklists
of its snapshots.

## Known in this build

The Known list of v0.0.73-dev3, which is that of v0.0.72, stands, carried here whole: none of its entries is fixed
by this snapshot's changes. The entries found while this snapshot was made are listed under the register above. Each is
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
