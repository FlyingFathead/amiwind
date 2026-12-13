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

Every change below is described as made, tested and gated; none of them has been seen in a running build yet.

### Lockpicks and probes held in the hand

- **An equipped lockpick or probe is held in the right hand with its own model,** in first and third person: the
  first-person arms hold it at a stance of its own (the original's pickprobe group; a first-person table without it falls
  back to the one-handed stance), and the third-person body plays the pickprobe group for idle, walking, equipping,
  putting away and use, with the one-handed group where a body has none, as the original does
  ([PICKPROBE-DRAWN-EMPTY-HAND-70](../../bugs/PICKPROBE-DRAWN-EMPTY-HAND-70.md); open until seen in play).
- **Readying or putting away a weapon, lockpick or probe plays the item's own up and down sound,** with F and with the
  step into the spell stance alike; nothing plays for the fists, ammunition or a werewolf.
- **`dbg camera`** names the first-person item model and its stance.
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

### Look book pages at reported spots

- **A look book page can stand at a reported spot:** the camera marks are written from a register entry's own place
  rows (the map, the position, the heading and the tilt, of the entry or of one of its sightings), never typed by hand;
  a row that is missing is refused with its field named. The page checks by number that the engine placed the camera
  there, and a held view with the surface and edge overflow reports on fails the page on any shortage
  ([camera marks](../../CAMERA_MARKS.md), [the look book](../../LOOKBOOK.md)).
- **Two pages use it:** the Imperial Prison Ship's upper deck
  ([PRISON-SHIP-UPPER-DECK-WORLD-GONE-73](../../bugs/PRISON-SHIP-UPPER-DECK-WORLD-GONE-73.md)) and the Census and Excise
  Office ([CENSUS-FLOOR-CEILING-NOT-DRAWN-73](../../bugs/CENSUS-FLOOR-CEILING-NOT-DRAWN-73.md)); both entries stay open.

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
