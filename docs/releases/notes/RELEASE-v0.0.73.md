# AmiWind v0.0.73: Enchant, Automate And Repair

_Last updated with AmiWind v0.0.73 (13 December 2026)._

Release, 13 December 2026. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.72: On The Roadmap Again](RELEASE-v0.0.72.md). Made from the eleventh development snapshot, v0.0.73-dev11, with
the dialogue window's own palette, rain falling by default, the road to a feature-complete game opened in plain words, the changelog's links to
the bug register restored, and the version and these documents on top; it carries all eleven snapshots:
[dev1](RELEASE-v0.0.73-dev1.md), [dev2](RELEASE-v0.0.73-dev2.md), [dev3](RELEASE-v0.0.73-dev3.md),
[dev4](RELEASE-v0.0.73-dev4.md), [dev5](RELEASE-v0.0.73-dev5.md), [dev6](RELEASE-v0.0.73-dev6.md),
[dev7](RELEASE-v0.0.73-dev7.md), [dev8](RELEASE-v0.0.73-dev8.md), [dev9](RELEASE-v0.0.73-dev9.md),
[dev10](RELEASE-v0.0.73-dev10.md) and [dev11](RELEASE-v0.0.73-dev11.md). Each snapshot's notes hold the full detail of
its changes and how each was checked. Its emulator presets, `AmiWind-v0.0.73-FS-UAE.fs-uae` and
`AmiWind-v0.0.73-WinUAE.uae`, both start with 32 MB of Fast RAM, which the game needs.

The version is titled Enchant, Automate And Repair.

**This release is built with the verified parts of earlier builds reused.** The release image is built from the
release commit, reusing the stages of the v0.0.73-dev11 build whose inputs did not change; every reused file is hashed
and compared with its recorded SHA-256 before it is placed. The engine and the image are built again. It is not built
from an empty workspace: the maintainer deferred the from-scratch check for this release.

## What v0.0.73 is

v0.0.73 is named for three things. Enchanting works with soul gems: a creature that dies under the player's Soultrap
fills a soul gem, a filled gem recharges an enchanted item or makes a new one in an enchanting window of its own, an
enchanted arrow, bolt or thrown weapon casts its effect on what it hits, and other characters' spent charges are kept in
saved games. Repair and wear follow the original: a worn armour piece wears where a blow lands, a piece at 0 is taken
off until it is repaired, and the repair window stays open between tries and shows what decides a try. And the game can
be played by script: a stats gym for testing, debug console commands that walk to a person or thing and use it, fight
and loot, heal, ready the hands, rest and wait, record macros and run them by name, and report every open window, with
the debug cost measured and off by default.

Around them: lights that burn down and go out by the original's rules, also in water; the inventory's sounds and hover
colours; Mark and Recall; the original's sounds for landing, swimming and lava, with every sound record of the original
mapped to its event; every letter of the game's text drawn as the original draws it; message boxes that fit every text;
the Imperial Prison Ship's upper deck and the Census and Excise Office drawn whole; lockpicks and probes held in the
hand; the dialogue window's topics lit under the pointer in the gold the maintainer picked; and rain falling by default
in rain and thunderstorms.

The version adds no new space: every room of the three game files stays in the game (1,134 of 1,134 interiors of
Morrowind, 96 of 96 of Tribunal, 98 of 98 of Bloodmoon). Of this version's changes, these were seen working in play
during the version (under "Seen in play" below): held lights burning down, going out in water and coming back after a
quick load, self-enchanting in its own window, the repair list, Mark and Recall, the inventory rows' hover colours, the
console's help window and its paged listings, the prison ship's upper deck and the census office drawn whole, and the
automated fight swinging. The rest is fixed in the source, covered by tests and the gates of its commits, and the
[bug tracker](../../BUGS.md) keeps its entries open until they are seen in play. The dialogue topic colours of the last
change are made and tested and have not been seen in play.

## New

### Enchanting

- **Enchanting with soul gems, by the player too** (dev4). A creature that dies under the player's Soultrap fills the
  smallest empty soul gem that holds its soul, with the game's line and sound; Soultrap on a person or on a creature
  without a soul does not land and says so. A filled soul gem used from the inventory asks whether to recharge an
  enchanted item or make one: recharging lists the items that have spent charge and rolls the original's chance; making
  one opens the enchanting window with the player as the enchanter. The enchanting service and the player's own
  enchanting have a window of their own, and offer each effect only the ranges, magnitude and duration its record allows
  ([the enchanting window](../../ENCHANTING_WINDOW.md),
  [ENCHANT-WINDOW-IN-DIALOGUE-LIST-73](../../bugs/ENCHANT-WINDOW-IN-DIALOGUE-LIST-73.md),
  [EFFECT-FIXED-FLAGS-MISSING-73](../../bugs/EFFECT-FIXED-FLAGS-MISSING-73.md)). Self-enchanting in its own window and
  the effect editor's ranges were seen in play (see below); the recharge and the soul trap are checked by tests and not
  yet seen in play.
- **Enchanted shots and other characters' charges** (dev7). An enchanted arrow, bolt or thrown weapon casts its Cast
  When Strikes effect on the one it hits, at a hit only, once, before the damage, so that a Soultrap on the shot still
  takes the soul of a creature the shot kills; a shot spends no charge, and the area burst on the others near the hit is
  not done yet. Other characters' enchanted weapons keep their spent charge in saved games, a respawned character's
  charges are forgotten before its spells and effects, and the soul trap shows its look where the soul is trapped.
  `dbg soulgem` gives a soul gem, filled or empty, and lists the gems and souls held. Checked by tests, not yet seen in
  play.
- **The first soul gem a script gives in a game arrives with its soul** (dev3), where before only the soul was added
  ([ADDSOULGEM-FIRST-GEM-73](../../bugs/ADDSOULGEM-FIRST-GEM-73.md)).

### Repair and wear

- **Wear and repair as in the original** (dev4). Every worn armour piece of the player wears where a blow lands, by the
  damage its armour took off, and a weapon, shield or armour piece at 0 is taken off and cannot be worn until it is
  repaired ([ARMOUR-PIECE-NO-WEAR-73](../../bugs/ARMOUR-PIECE-NO-WEAR-73.md)). The repair window stays open between
  tries, one try a click, and shows a line with Armorer, Strength, Luck, the fatigue share, the chance in percent and the
  most one success restores. Its rows read whole points and a successful repair keeps every point it adds
  ([REPAIR-ROW-CONDITION-POINT-LOST-73](../../bugs/REPAIR-ROW-CONDITION-POINT-LOST-73.md)), and the item box names a
  repair tool's action in full ([ITEM-INFO-ACTION-LABEL-CUT-73](../../bugs/ITEM-INFO-ACTION-LABEL-CUT-73.md)). Other
  characters' armour pieces do not wear yet
  ([NPC-GEAR-CONDITION-NOT-KEPT-73](../../bugs/NPC-GEAR-CONDITION-NOT-KEPT-73.md)).
- **An equipped lockpick or probe is held in the right hand with its own model** (dev9), in first person at a stance of
  its own and in third person with the original's pickprobe group; readying or putting away a weapon, lockpick or probe
  plays the item's up and down sound, and `dbg camera` names the held item's model and stance
  ([PICKPROBE-DRAWN-EMPTY-HAND-70](../../bugs/PICKPROBE-DRAWN-EMPTY-HAND-70.md)). Not yet seen in play.

### Lights, the save and the inventory

- **Lights burn down and go out by the original's rules** (dev1 to dev3). A burnt-out light goes out at once, a lit
  light the player holds goes out when the player swims, with the original's sound of a torch going out, and the debug
  torch never goes out ([PLAYER-LIGHT-WATER-NOT-OUT-73](../../bugs/PLAYER-LIGHT-WATER-NOT-OUT-73.md),
  [LOOKBOOK-CANDLE-BURNS-OUT-AT-ONCE-73](../../bugs/LOOKBOOK-CANDLE-BURNS-OUT-AT-ONCE-73.md),
  [TORCH-FUEL-29](../../bugs/TORCH-FUEL-29.md), [DEBUG-TORCH-OUT-IN-WATER-73](../../bugs/DEBUG-TORCH-OUT-IN-WATER-73.md)).
  A saved game keeps the light held in hand and the hands as saved
  ([SAVE-EQUIPMENT-29](../../bugs/SAVE-EQUIPMENT-29.md)). Seen in play (see below).
- **The inventory window plays the original's sounds** (dev3): putting an item on plays its up sound, taking it off its
  down sound, a one-step drop the up and then the down sound, each by the item's kind; the category tabs, the Tab key,
  the right button's menu entries and the count box's buttons play the menu click. Nothing plays on a refusal
  ([INVENTORY-ACTIONS-NO-SOUND-73](../../bugs/INVENTORY-ACTIONS-NO-SOUND-73.md)).
- **The inventory row under the pointer is drawn in the original's hover colour,** and in the pressed colour while the
  left button is held on it; the lit row is the row a click picks
  ([INVENTORY-ROW-NO-HOVER-73](../../bugs/INVENTORY-ROW-NO-HOVER-73.md)). Seen in play.
- **Message boxes fit every text** (dev4): buttons sized to their labels and placed one under another when a row does
  not fit, a box that grows to keep every line, the console font only as the last resort
  ([SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72](../../bugs/SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72.md)). Seen in play.
- **The Options window is saved when it closes** with a changed setting (dev5), and **the menus' click sound can be
  switched off** in Options > Audio and with `dbg clicksound`.

### Magic, sounds and text

- **Mark and Recall,** the game's own spells, kept in the saved game (dev4). A successful Mark or Recall is one use of
  Mysticism, a failed one none, and a spell cast just after a load goes off
  ([CAST-DROPPED-AFTER-LOAD-73](../../bugs/CAST-DROPPED-AFTER-LOAD-73.md)); numbered debug marks (`dbg mark`,
  `dbg recall`) are kept for testing. Seen in play (see below).
- **The original's sounds for landing, swimming and lava** (dev4): the landing sound on land and in water, the
  underwater loop, the water's lapping near the sea and Health Damage as lava hurts the player
  ([LANDING-SOUND-SILENT-70](../../bugs/LANDING-SOUND-SILENT-70.md),
  [UNDERWATER-SOUND-SILENT-70](../../bugs/UNDERWATER-SOUND-SILENT-70.md),
  [NEAR-WATER-SOUND-SILENT-70](../../bugs/NEAR-WATER-SOUND-SILENT-70.md),
  [LAVA-HURT-SOUND-SILENT-73](../../bugs/LAVA-HURT-SOUND-SILENT-73.md)). Every sound record of the original is mapped to
  the event that plays it in one checked table: of the 554 the game uses, 489 play, 10 in part and 55 not yet
  ([the sound table](../../SOUND_PARITY.md)).
- **Each letter as the original draws it** (dev4): every byte of the game's text is drawn with the glyph the original
  shows, and the accented letters of the TrueType face carry the original's accent
  ([FONT-TTF-COVERAGE-32](../../bugs/FONT-TTF-COVERAGE-32.md),
  [FONT-BITMAP-INDEX-32](../../bugs/FONT-BITMAP-INDEX-32.md),
  [BOOK-PICTURE-MARKER-SHOWN-67](../../bugs/BOOK-PICTURE-MARKER-SHOWN-67.md)). Checked on the font sheets, not yet on
  screen in play.
- **The global Random100 is rolled every frame outside the menus,** as the game's Main script does
  ([MWSCRIPT-MAIN-RANDOM100-NOT-ROLLED-69](../../bugs/MWSCRIPT-MAIN-RANDOM100-NOT-ROLLED-69.md)).

### The dialogue window

- **The dialogue window lights the topic under the pointer** (dev2, dev11, and this release). Unlit topics are drawn in a
  darker gold, the topic under the pointer in a lighter gold and a held press near white, all three in the same gold
  hue, as picked by the maintainer. The game's palette had no colour near the darker gold or the near white: v0.0.73-dev11
  drew the unlit topics in a salmon colour. While the window is open the screen now shows its own palette, the game's
  with two entries of the reserved status-bar colours set to the darker gold (202, 165, 96) and the near white
  (243, 237, 221); the lighter gold under the pointer was already right. Made and tested, not yet seen in play
  ([DIALOGUE-HOVER-COLOURS-MISSING-73](../../bugs/DIALOGUE-HOVER-COLOURS-MISSING-73.md)).

### Weather

- **Rain falls by default** (this release). In rain and thunderstorm weather outdoors the drops now fall around the view
  in first and third person, as faint streaks along their fall, with the lightning, the rain and thunder sounds and the
  darker sky that were already there; snow, blizzards and the storms' ash fall the same way. Before, the falling weather
  was off until its frame cost was known: the maintainer played rain with it on, on a Raspberry Pi 4B, at an even frame
  rate. `dbg atmos 3` turns the falling weather on and `dbg atmos 2` keeps the smoke alone; the setting is saved. A
  configuration saved by an earlier version gets the falling weather once, and if it is switched off, the first rain of
  a session says in the console how to turn it on
  ([RAIN-DROPS-NOT-DRAWN-BY-DEFAULT-73](../../bugs/RAIN-DROPS-NOT-DRAWN-BY-DEFAULT-73.md),
  [the sky and weather page](../../DAY_NIGHT_AND_SKY.md)).

### Places

- **The Imperial Prison Ship's upper deck keeps its floors and walls, and the Census and Excise Office is drawn whole
  after a new game** (dev5): the office's floor, a wall and the ceiling were left out on the first visit because a room
  piece fell as a dead body, and the list of dead bodies is now emptied at every map load
  ([PRISON-SHIP-UPPER-DECK-WORLD-GONE-73](../../bugs/PRISON-SHIP-UPPER-DECK-WORLD-GONE-73.md),
  [CENSUS-FLOOR-CEILING-NOT-DRAWN-73](../../bugs/CENSUS-FLOOR-CEILING-NOT-DRAWN-73.md)). Both spots were seen drawn whole
  in play on v0.0.73-dev9, and the census office's second room again by the maintainer on v0.0.73-dev11, which closed
  its entry; the prison ship's entry stays open.
- **The console prints a map's title as written** (dev5), and a script's death event waits for the player's spawn, so a
  map's first frames are no death
  ([CONSOLE-MAP-TITLE-LETTERS-SCRAMBLED-73](../../bugs/CONSOLE-MAP-TITLE-LETTERS-SCRAMBLED-73.md),
  [EXEC-DEATH-EVENT-ON-MAP-LOAD-73](../../bugs/EXEC-DEATH-EVENT-ON-MAP-LOAD-73.md)). Both seen in play.
- **Balmora loads at 32 MB of Fast RAM every time** (dev6). From 32 MB the game heap is no longer smaller than 13 MiB,
  and the boot smoke stops on a run with a smaller heap or a warning about a gap in the heap; before, a third trip to
  Balmora in one session could stop with "Not enough memory to load balmora". The boot smoke at 32 MB loaded Balmora
  three times with no memory warning; not yet seen in play
  ([BALMORA-LF5-CACHE-32MB-73](../../bugs/BALMORA-LF5-CACHE-32MB-73.md)).
- **A character's face is no longer pulled in behind a hair surface** (dev6). The bake keeps a reduced head under only
  the hair that lies at or outside the original head, and every character model is baked again with it. It is not yet
  measured on the baked models or seen in play
  ([NPC-FACE-TEXTURE-BROKEN-BALMORA-73](../../bugs/NPC-FACE-TEXTURE-BROKEN-BALMORA-73.md)).

### Playing the game by script

- **The stats gym** (dev5), a training area for testing reached with `dbg gym`: the Security room with lockpick and
  probe workouts, kits of gym copies read from the file `id1/gym-kits.txt` (dev7), a log of every try and a reference
  check of the log; the game cannot be saved in it, and the gym keeps the health the player arrived with
  ([the stats gym](../../STATS_GYM.md)).
- **Debug commands for scripted play tests** (dev2 to dev8): `dbg pointer` and `dbg dialrows`, `dbg invrows` and
  `dbg events`, `dbg tp id`, `dbg consume`, `dbg rest`, `dbg wait` and `dbg setattr`, `dbg help` with a scrolling help
  window that finds commands (F) and opens the topic index (I), `dbg screen` describing the open windows, their texts and
  click targets, `dbg consolestream`, `dbg all off` and `dbg status` to turn the engine's debug text and overlays off, and
  script files that answer events and run several command steps a frame
  ([the console commands](../../AMIWIND_CONSOLE_COMMANDS.md)). The debug features are off by default and cost nothing in
  play when off ([the debug cost](../../performance/DEBUG_COST.md)).
- **`dbg goto` and `dbg interact`** walk the player to one placed person, creature or object, by record id or reference,
  face it and, for `interact`, use it the way the player does; with the word `path` they follow the original's path grids
  (dev7).
- **Automated fights** (dev7, dev8): `dbg npcattack` fights a chosen person or creature and loots the body, `dbg npcloot`
  searches a body, `dbg fightallhostiles` fights every enemy in combat with the player, and `dbg autoheal` drinks a
  healing potion or casts a healing spell at a chosen share of health. With the inspect HUD on, the attack button now
  reaches the hands instead of becoming an inspect pin, and the fight aims every frame at a person's chest or a
  creature's drawn body's middle and strikes only when the crosshair's pick holds the foe
  ([DBG-NPCATTACK-NO-SWINGS-73](../../bugs/DBG-NPCATTACK-NO-SWINGS-73.md)). `dbg npcattack` swinging was seen in play;
  the other commands are not yet seen in play.
- **`dbg ready weapon|fists|magic|none|status`, `dbg readycombat` and `dbg readymagic`** ready the hands the way the
  player does and print a stance line (dev8). Not yet seen in play.
- **The gameplay recorder records macros** (dev8): `dbg recorder macro [TYPE/]NAME` arms one, Ctrl+R starts and stops it,
  and the commands typed while it records become steps at their frames; the macros are kept in a library
  (`tests/macros`) and run by name, repeated a number of times or until a target
  ([the game recorder](../../GAME_RECORDER.md#macros-record-save-repeat)). Not yet seen in play.
- **`dbg aw hors 0`** starts from the census office's own end at Seyda Neen's centre, without the opening's tutorial
  messages (dev8); the start at the census office door was seen in play
  ([DBG-HORS0-TUTORIAL-BOXES-AT-CENSUS-DOOR-73](../../bugs/DBG-HORS0-TUTORIAL-BOXES-AT-CENSUS-DOOR-73.md),
  [DBG-HORS-TUTORIAL-BOX-LEFT-72](../../bugs/DBG-HORS-TUTORIAL-BOX-LEFT-72.md)).
- **The character gallery and cameras for stills** (dev7, dev8): `dbg npcgallery view body|face|left|right|off`,
  `dbg levitate`, `dbg cam fight` and `dbg facetrack`; the Toolkit's Faces tab shows many characters' stills, one card
  per character with its four views.
- **Look book pages at reported spots** (dev9): the camera marks are written from a register entry's own place rows,
  never typed by hand, and a page fails on any surface or edge overflow at the spot; a session put the camera at the
  reported spot of an entry, which was seen in play ([camera marks](../../CAMERA_MARKS.md),
  [the look book](../../LOOKBOOK.md)).
- **`dbg werewolf` prints what each view draws** (dev9), so a session that switches views shows the step that loses the
  werewolf's first-person arms; the loss itself is not fixed (see Known).

### Seen in play

Test sessions in the emulator on v0.0.73-dev9 (and, for the fight command, on v0.0.73-dev8) saw these changes of the
version work, as the bug tracker's own records show:

- Held lights: a light burning down and out by its own time and pausing while it is put out, going out in the water and
  being used up, a candle with a burning time staying lit, and the held light and the hands coming back as saved after a
  quick load ([TORCH-FUEL-29](../../bugs/TORCH-FUEL-29.md),
  [PLAYER-LIGHT-WATER-NOT-OUT-73](../../bugs/PLAYER-LIGHT-WATER-NOT-OUT-73.md),
  [LOOKBOOK-CANDLE-BURNS-OUT-AT-ONCE-73](../../bugs/LOOKBOOK-CANDLE-BURNS-OUT-AT-ONCE-73.md),
  [SAVE-EQUIPMENT-29](../../bugs/SAVE-EQUIPMENT-29.md)).
- Self-enchanting in its own window, and an effect editor that offers each effect only the ranges and settings it has in
  the original ([ENCHANT-WINDOW-IN-DIALOGUE-LIST-73](../../bugs/ENCHANT-WINDOW-IN-DIALOGUE-LIST-73.md),
  [EFFECT-FIXED-FLAGS-MISSING-73](../../bugs/EFFECT-FIXED-FLAGS-MISSING-73.md)); the first soul gem a script gives
  arriving with its soul ([ADDSOULGEM-FIRST-GEM-73](../../bugs/ADDSOULGEM-FIRST-GEM-73.md)).
- The repair list showing the same condition as the details box and keeping every point a repair adds, and the details
  box keeping the whole action label ([REPAIR-ROW-CONDITION-POINT-LOST-73](../../bugs/REPAIR-ROW-CONDITION-POINT-LOST-73.md),
  [ITEM-INFO-ACTION-LABEL-CUT-73](../../bugs/ITEM-INFO-ACTION-LABEL-CUT-73.md)).
- Mark in Seyda Neen and in Mournhold, a save and a load, Recall into a room and outdoors, and the refusal while a script
  disables teleporting; eight Recall spells, each cast shortly after a load, all went off
  ([CAST-DROPPED-AFTER-LOAD-73](../../bugs/CAST-DROPPED-AFTER-LOAD-73.md)).
- The inventory rows' hover and pressed colours ([INVENTORY-ROW-NO-HOVER-73](../../bugs/INVENTORY-ROW-NO-HOVER-73.md)).
- The console's help window scrolling and its paged listings taking Enter and q, a group title never left alone at the
  end of a page, and no extra thin line above the help window's footer
  ([CONSOLE-PAGER-KEYS-TERMINAL-73](../../bugs/CONSOLE-PAGER-KEYS-TERMINAL-73.md),
  [DBG-HELP-PAGER-TITLE-SPLIT-67](../../bugs/DBG-HELP-PAGER-TITLE-SPLIT-67.md),
  [HELPWIN-EXTRA-THIN-RULE-73](../../bugs/HELPWIN-EXTRA-THIN-RULE-73.md)), and the console's map title lines reading as
  written.
- A shrine's blessing box keeping every button label inside its frame, guards leaving a dead summoned creature alone
  ([GUARD-ORDER-DEAD-SPAWNED-TARGET-72](../../bugs/GUARD-ORDER-DEAD-SPAWNED-TARGET-72.md)), and a test batch's death
  handler staying quiet over three map loads.
- The prison ship's upper deck and the census office drawn whole, at the reported spots taken from the entries' own place
  rows.
- `dbg npcattack` swinging with the inspect HUD on (v0.0.73-dev8), and the census office door start of `dbg aw hors 0`.

The maintainer played v0.0.73-dev11 on a Raspberry Pi 4B (Amiberry) from the prison ship through the tutorial to Seyda
Neen's streets and the Bitter Coast, with clear sound placement and no crackling, and confirmed:

- Socucius Ergalla's mouth moving with his voice lines in the Census and Excise Office
  ([NPC-TALK-MOUTH-STILL-69](../../bugs/NPC-TALK-MOUTH-STILL-69.md)) and the office's second room drawn with its wall
  and floor ([CENSUS-FLOOR-CEILING-NOT-DRAWN-73](../../bugs/CENSUS-FLOOR-CEILING-NOT-DRAWN-73.md)); both entries are
  closed.
- In rain and thunderstorms the lightning flashes, the rain and thunder sounds and the darker sky, and, with
  `dbg atmos 3`, the falling rain at an even frame rate, which this release turns on by default.

## Fixed

- **The game heap and Balmora** at 32 MB of Fast RAM (dev6), **the prison ship and the census office** (dev5) and **the
  console's map titles and a script's death event at a map load** (dev5), each under New above.
- **The macro numbers are printed with fixed widths,** the recorder's texts are copied with one bounded copy, and the
  ready sound's lookup is declared in its own file, so the engine builds without a new warning (dev8, dev9).

## Changed

- **The engine build's instruction check** reads text stored beside the code as text, so a string that looks like an
  instruction is no longer counted as one (dev7); its linear decode still runs across some function starts
  ([FPU-CHECK-STRING-AS-DIV64-73](../../bugs/FPU-CHECK-STRING-AS-DIV64-73.md),
  [FPU-CHECK-MISALIGNED-DECODE-73](../../bugs/FPU-CHECK-MISALIGNED-DECODE-73.md); both entries stay open until a build
  that carries the change is checked).
- **The console's brush-model edge warning** names each model once, the first time it runs out of clip edges, instead
  of printing at every clip of every frame; the faces past the end of the edge table are still not drawn
  ([BMODEL-EDGES-OUT-SEYDA-72](../../bugs/BMODEL-EDGES-OUT-SEYDA-72.md)).
- **The documents.** The road to a feature-complete game in the [roadmap](../../ROADMAP.md) opens in plain words: every
  place, game system, script, usable thing and quest line by name and where it stands, then the tables, then how the road
  is kept. The roadmap marks lights that can be carried, Repair and Enchanting as seen in play, each move naming its
  picture and, for repair and enchanting, the tests that check them (dev10). The front page, the notes and the changelog
  say change by change what was seen in play, and a test refuses a page of the line being made that says in one sentence
  that nothing of a snapshot was seen in play
  ([NOTES-NONE-SEEN-IN-PLAY-STALE-73](../../bugs/NOTES-NONE-SEEN-IN-PLAY-STALE-73.md)). The changelog links every bug
  register entry it names again (830 mentions of 526 entries), and a test refuses an unlinked one.
- **The front page** carries the facts on speed before the classic 68060 figures: the target is a 68040 with FPU run with
  a JIT (dev3); networking notes for two Amigas, and pages for the sound table, the enchanting window, the screen
  report, the debug cost and the console channel (dev4).

## Builder and tools

- **The Toolkit** keeps its own server running, serves a copy of a finished build and has a gallery of the pictures and
  clips taken while the game is made, in pages of 200 rows; its server only reads (dev4, dev5)
  ([TOOLKIT-GALLERY-PAGINATION-73](../../bugs/TOOLKIT-GALLERY-PAGINATION-73.md)).
- **The engine tests of the debug tools** (dev7, dev8, dev9): the fight tests find their units in the engine's source
  list, a test of ten view switches keeps the werewolf's arms, and a formula check holds the gym's levelling to the
  original's rules.
- **What this release rebuilds.** The engine and the image are built again, from the release commit, with the stages of
  the v0.0.73-dev11 build whose inputs did not change reused and checked against their recorded SHA-256.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this release

The [checklist of v0.0.72](RELEASE-v0.0.72.md#in-game-checklist-for-this-release) stands. The commands and places of each
item below are in the checklist of the snapshot named beside it. Switch on the developer commands first (`developer 1`).
Parts seen in play are said above; the rest has not been seen in play on a release image:

- **Rain.** Outdoors in rain or a thunderstorm (wait near Seyda Neen until one comes, or bring one with `dbg weather rain` or
  `dbg weather thunder`, which holds that weather until `dbg weather auto` or `dbg weather reset` names the region's
  weather that takes over), the drops fall around you in first and third person. `dbg atmos 2` stops them, `dbg atmos 3` brings them back; a
  configuration from an earlier version has them on after its first start.
- **The dialogue topics.** Talk to anyone and move the pointer over the topic list: unlit topics are a darker gold, the
  topic under the pointer a lighter gold, and a held press near white; the frame around the list stays one colour
  ([dev11](RELEASE-v0.0.73-dev11.md#in-game-checklist-for-this-snapshot)).
- **Enchanting and repair** ([dev4](RELEASE-v0.0.73-dev4.md#in-game-checklist-for-this-snapshot)). Soultrap a creature
  and see the gem filled, recharge an item from a filled gem, enchant in the window, wear an armour piece to 0 and
  repair it.
- **Hands and lights** ([dev9](RELEASE-v0.0.73-dev9.md#in-game-checklist-for-this-snapshot)). Equip a lockpick, then a
  probe, and press F: the hand holds the item in first and third person; each ready and put-away plays the item's
  sound.
- **Scripted play** ([dev7](RELEASE-v0.0.73-dev7.md#in-game-checklist-for-this-snapshot),
  [dev8](RELEASE-v0.0.73-dev8.md#in-game-checklist-for-this-snapshot)). `dbg goto`, `dbg interact`, `dbg ready`,
  `dbg autoheal`, a recorded macro run by name.
- **Faces and Balmora.** Walk Balmora three times in one session at 32 MB, and look at the characters' faces and hair
  ([dev6](RELEASE-v0.0.73-dev6.md#in-game-checklist-for-this-snapshot)).
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The Known lists of the eleven snapshots stand, except what is fixed above. Still open, among others:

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
- **The dialogue topic colours are not yet seen in play:** the palette change of this release is made and tested; the
  entry stays open until a session shows the topics in the gold the maintainer picked
  ([DIALOGUE-HOVER-COLOURS-MISSING-73](../../bugs/DIALOGUE-HOVER-COLOURS-MISSING-73.md)).
- **In werewolf form the player cannot attack,** in first or third person
  ([WEREWOLF-PLAYER-NO-ATTACK-73](../../bugs/WEREWOLF-PLAYER-NO-ATTACK-73.md)), **and the first-person paws are not
  drawn** (seen on v0.0.73-dev11 without a view switch; `dbg werewolf` prints what each view draws)
  ([WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73](../../bugs/WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73.md)).
  The werewolf form's refusal sounds, quick keys and view are still missing
  ([WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69](../../bugs/WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69.md); its register status has
  not been checked again since v0.0.72).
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
  ([DEV-KIT-REGISTER-DOCS-STALE-72](../../bugs/DEV-KIT-REGISTER-DOCS-STALE-72.md)).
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
