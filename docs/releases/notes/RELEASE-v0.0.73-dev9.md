# AmiWind v0.0.73-dev9 (in development)

_Last updated with AmiWind v0.0.73-dev9 (13 December 2026)._

Development snapshot, 13 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.72: On The Roadmap Again](RELEASE-v0.0.72.md).

The ninth development snapshot of v0.0.73, Enchant, Automate And Repair. It carries the changes of
[v0.0.73-dev1](RELEASE-v0.0.73-dev1.md), [v0.0.73-dev2](RELEASE-v0.0.73-dev2.md),
[v0.0.73-dev3](RELEASE-v0.0.73-dev3.md), [v0.0.73-dev4](RELEASE-v0.0.73-dev4.md),
[v0.0.73-dev5](RELEASE-v0.0.73-dev5.md), [v0.0.73-dev6](RELEASE-v0.0.73-dev6.md),
[v0.0.73-dev7](RELEASE-v0.0.73-dev7.md) and [v0.0.73-dev8](RELEASE-v0.0.73-dev8.md), and adds the changes below. Its
emulator presets, `AmiWind-v0.0.73-dev9-FS-UAE.fs-uae` and `AmiWind-v0.0.73-dev9-WinUAE.uae`, both start with 32 MB of
Fast RAM, which the game needs.

## New since v0.0.73-dev8

Every change below is described as made, tested and gated.
Whether a change has been seen in play comes from the bug tracker's own records, as of 13 December 2026: a change with a
recorded test session in the emulator says so, and every other change is not yet seen in play.

### Lockpicks and probes held in the hand

- **An equipped lockpick or probe is held in the right hand with its own model,** in first and third person: the
  first-person arms hold it at a stance of its own (the original's pickprobe group; a first-person table without it falls
  back to the one-handed stance), and the third-person body plays the pickprobe group for idle, walking, equipping,
  putting away and use, with the one-handed group where a body has none, as the original does
  ([PICKPROBE-DRAWN-EMPTY-HAND-70](../../bugs/PICKPROBE-DRAWN-EMPTY-HAND-70.md); open until seen in play).
- **Readying or putting away a weapon, lockpick or probe plays the item's own up and down sound,** with F and with the
  step into the spell stance alike; nothing plays for the fists, ammunition or a werewolf.
  Not yet seen in play.
- **`dbg camera`** names the first-person item model and its stance.
  Not yet seen in play.
- Only the player's first-person parts are built again for this (the first-person table grows from 308 to 336 frames);
  no world, character or creature model changes.

### The werewolf's view, measured

- **`dbg werewolf` also prints what each view draws:** first or third person or the death camera, the hands and their
  state, the view model, whether the last first-person frame drew the arms from their parts, each arm part with a note
  when it has left its slot, and the model third person draws as the body. A test session that switches views or dies
  in the form reads these lines before and after, so the step that loses the arms shows. A new engine test switches a
  werewolf's first-person arms to third person and back ten times and the arms are drawn after every switch; it passes
  on the earlier engine too, so the loss of the arms after a view switch is not in those pieces and stays open
  ([WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73](../../bugs/WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73.md)).
  Not yet seen in play.

### Look book pages at reported spots

- **A look book page can stand at a reported spot:** the camera marks are written from a register entry's own place
  rows (the map, the position, the heading and the tilt, of the entry or of one of its sightings), never typed by hand;
  a row that is missing is refused with its field named. The page checks by number that the engine placed the camera
  there, and a held view with the surface and edge overflow reports on fails the page on any shortage
  ([camera marks](../../CAMERA_MARKS.md), [the look book](../../LOOKBOOK.md)).
  Seen in play in v0.0.73-dev9: a session put the camera at the reported spot of an entry, taken from the
  entry's own place rows.
- **Two pages use it:** the Imperial Prison Ship's upper deck
  ([PRISON-SHIP-UPPER-DECK-WORLD-GONE-73](../../bugs/PRISON-SHIP-UPPER-DECK-WORLD-GONE-73.md)) and the Census and Excise
  Office ([CENSUS-FLOOR-CEILING-NOT-DRAWN-73](../../bugs/CENSUS-FLOOR-CEILING-NOT-DRAWN-73.md));
  a session on v0.0.73-dev9 saw both spots drawn whole (seen in play), and both entries stay open.

### Earlier changes seen in play on this snapshot

Test sessions in the emulator on this snapshot saw these changes of earlier snapshots work, as the bug tracker's
records show (each entry holds the session's steps):

- [ADDSOULGEM-FIRST-GEM-73](../../bugs/ADDSOULGEM-FIRST-GEM-73.md): The first AddSoulGem of a game adds the soul but no
  gem to the inventory. Seen working in play: The first soul gem a script gives in a game now arrives with its soul,
  where before only the soul was added.
- [CONSOLE-MAP-TITLE-LETTERS-SCRAMBLED-73](../../bugs/CONSOLE-MAP-TITLE-LETTERS-SCRAMBLED-73.md): The console's title
  lines at a map load (the game's name and version, the place's name) show scrambled letters, each one replaced by an
  unrelated plain letter. Seen working in play: These title lines were drawn with every letter replaced by an unrelated
  one on v0.0.73-dev4; on this build they read as written.
- [CONSOLE-PAGER-KEYS-TERMINAL-73](../../bugs/CONSOLE-PAGER-KEYS-TERMINAL-73.md): In the default console mode the help
  window does not scroll and a paged listing ignores Enter and q (q is typed into the input line). Seen working in play:
  In the default console mode the help window now scrolls and a paged listing takes Enter and q, with q no longer typed
  into the input line.
- [DBG-HELP-PAGER-TITLE-SPLIT-67](../../bugs/DBG-HELP-PAGER-TITLE-SPLIT-67.md): The debug command list can end a page on
  a group's title, its separator line opening the next page. Seen working in play: A group title in the debug command
  list is never left alone at the end of a page any more.
- [EFFECT-FIXED-FLAGS-MISSING-73](../../bugs/EFFECT-FIXED-FLAGS-MISSING-73.md): Spellmaking and Enchanting offer every
  range for every effect and show magnitude or duration on effects that have none. Seen working in play: The effect
  editor offers each effect only the ranges and settings it has in the original.
- [ENCHANT-WINDOW-IN-DIALOGUE-LIST-73](../../bugs/ENCHANT-WINDOW-IN-DIALOGUE-LIST-73.md): Self-enchanting is shown as
  rows of text in the dialogue window's topic list instead of its own window. Seen working in play: Self-enchanting has
  its own window, as in the original, instead of rows of text in the dialogue window.
- [HELPWIN-EXTRA-THIN-RULE-73](../../bugs/HELPWIN-EXTRA-THIN-RULE-73.md): The console help window draws an extra thin
  line under the frame above its footer. Seen working in play: On v0.0.73-dev3 the same window drew a thin line under
  the list frame above the footer; on this build it is gone.
- [INVENTORY-ROW-NO-HOVER-73](../../bugs/INVENTORY-ROW-NO-HOVER-73.md): The inventory window draws no hover or pressed
  colour on the item row under the mouse pointer, which the original's text has. Seen working in play: The item rows now
  show a hover and a pressed colour, which the window lacked before.
- [ITEM-INFO-ACTION-LABEL-CUT-73](../../bugs/ITEM-INFO-ACTION-LABEL-CUT-73.md): The item details box cuts its action
  button's label off mid-word: a repair hammer's "Use to repair items" shows as "Use to repair i". Seen working in play:
  The details box keeps the whole action label, where it was cut off mid-word before.
- [LOOKBOOK-CANDLE-BURNS-OUT-AT-ONCE-73](../../bugs/LOOKBOOK-CANDLE-BURNS-OUT-AT-ONCE-73.md): A held Iron Candlestick
  goes out at once, which fails the look book's held-light page. Seen working in play: A held candle with a burning time
  now stays lit, where the one used before went out at once.
- [PLAYER-LIGHT-WATER-NOT-OUT-73](../../bugs/PLAYER-LIGHT-WATER-NOT-OUT-73.md): A light the player holds stays lit and
  is kept when the player swims; the original puts it out and takes it from the inventory. Seen working in play: A light
  held in the hand now goes out in the water and is used up, as in the original.
- [REPAIR-ROW-CONDITION-POINT-LOST-73](../../bugs/REPAIR-ROW-CONDITION-POINT-LOST-73.md): The repair lists show a
  piece's condition one point below its information box, and a successful repair can lose a point of what it adds. Seen
  working in play: The repair list now shows the same condition as the details box, and a successful repair keeps every
  point it adds.
- [SAVE-EQUIPMENT-29](../../bugs/SAVE-EQUIPMENT-29.md): Quickload returns with hands and torch put away. Seen working in
  play: A quick load now brings back the held light and the hands as they were saved, instead of putting them away.
- [TORCH-FUEL-29](../../bugs/TORCH-FUEL-29.md): Torch never burns out; no unlit or fuel state. Seen working in play: A
  held light now burns down and burns out by its own time, pausing while it is put out, as in the original.

### Builder and tests

- **A new engine warning is gone:** the ready sound's lookup is declared in its own file.
- **The register** holds the reports filed while the v0.0.73-dev8 snapshot was made, among them a flora check of the
  game image that refused a valid world index once and passed on the next run
  ([BUILD-FLORA-CHECK-INDEX-ORDER-FAIL-73](../../bugs/BUILD-FLORA-CHECK-INDEX-ORDER-FAIL-73.md)); all are in the
  [bug tracker](../../BUGS.md).

### Work in progress

These are plans, not changes; none of them is in this snapshot.

- **Rebaking one character at a time** without baking the whole set waits for a builder fix: an edit of the bake
  table's own bookkeeping re-keyed every stage that reads it
  ([BUILD-METHOD-TABLE-REKEYS-STAGES-73](../../bugs/BUILD-METHOD-TABLE-REKEYS-STAGES-73.md)).
- **The remaining sounds, more rooms in the stats gym, scripted play tests of the other game windows and of whole
  quests,** and **the character and creature models brought to the model shape check**, as in
  [v0.0.73-dev8](RELEASE-v0.0.73-dev8.md#work-in-progress).

The rest of the open plan follows the [roadmap](../../ROADMAP.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

Most items are debug console commands; open the console and type them.

- Equip a lockpick, then a probe, from the inventory and press F: the hand holds the item in first person; switch to
  third person: the body holds it the same way; each ready and put-away plays the item's sound.
- `dbg camera` with a lockpick readied: the line names the item's model and its stance.
- As a werewolf, `dbg werewolf`, switch to third person and back, `dbg werewolf` again: the two readouts say what each
  view drew.

The checklists of [v0.0.73-dev8](RELEASE-v0.0.73-dev8.md#in-game-checklist-for-this-snapshot) and of the earlier
snapshots stand, and the [checklist of v0.0.72](RELEASE-v0.0.72.md#in-game-checklist-for-this-release) for everything
else.

## Known in this build

The Known list of [v0.0.73-dev8](RELEASE-v0.0.73-dev8.md#known-in-this-build) stands, carried whole: among others, some
characters are drawn without a face or with a flattened one; the character and creature models do not pass the model
shape check and ship as an exception, by the maintainer's decision
([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)); large rooms still take seconds to load; and
magic, the end of the main quest, the effects and the travel menu have their open entries. Found since v0.0.73-dev8:

- **The werewolf's first-person arms can still go after a view switch;** the readout above is there to find the step
  ([WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73](../../bugs/WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73.md)).
- Every other open entry is in the [bug tracker](../../BUGS.md).
