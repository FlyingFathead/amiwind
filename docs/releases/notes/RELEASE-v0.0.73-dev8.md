# AmiWind v0.0.73-dev8 (in development)

_Last updated with AmiWind v0.0.73-dev8 (13 December 2026)._

Development snapshot, 13 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.72: On The Roadmap Again](RELEASE-v0.0.72.md).

The eighth development snapshot of v0.0.73, Enchant, Automate And Repair. It carries the changes of
[v0.0.73-dev1](RELEASE-v0.0.73-dev1.md), [v0.0.73-dev2](RELEASE-v0.0.73-dev2.md),
[v0.0.73-dev3](RELEASE-v0.0.73-dev3.md), [v0.0.73-dev4](RELEASE-v0.0.73-dev4.md),
[v0.0.73-dev5](RELEASE-v0.0.73-dev5.md), [v0.0.73-dev6](RELEASE-v0.0.73-dev6.md) and
[v0.0.73-dev7](RELEASE-v0.0.73-dev7.md), and adds the changes below. Its emulator presets,
`AmiWind-v0.0.73-dev8-FS-UAE.fs-uae` and `AmiWind-v0.0.73-dev8-WinUAE.uae`, both start with 32 MB of Fast RAM, which the
game needs.

## New since v0.0.73-dev7

Most of this snapshot is again tools for testing the game by script. Every change below is described as made, tested
and gated.
Whether a change has been seen in play comes from the bug tracker's own records, as of 13 December 2026: a change with a
recorded test session in the emulator says so, and every other change is not yet seen in play.

### Macros: recorded, run and repeated

- **The gameplay recorder records macros:** `dbg recorder macro [TYPE/]NAME` arms one, Ctrl+R starts and stops it, and
  the console commands typed while it records become steps of the macro at their frames. It is kept in the macro library
  as two files, the recording and a script that replays it in stretches, and runs by its name (`dbg script run NAME`),
  repeated a number of times or until a target ([the game recorder](../../GAME_RECORDER.md#macros-record-save-repeat),
  GAME-RECORDER-61).
  Not yet seen in play.
- **The recorder's texts are copied with one bounded copy,** never onto themselves, and its engine code builds without
  warnings.

### The census office start for tests

- **`dbg aw hors 0` starts from the census office's own end,** at Seyda Neen's centre: the state the game's own scripts
  leave when the player walks out of the census office, without the opening's tutorial messages near the office, the
  barrel or the street door. Both forms of the start (at the office door and at the town's centre) are written by one
  piece of code, read from the original's scripts, and a check refuses a message box the game would not show there
  ([character creation](../../CHARACTER_CREATION.md),
  [DBG-HORS0-TUTORIAL-BOXES-AT-CENSUS-DOOR-73](../../bugs/DBG-HORS0-TUTORIAL-BOXES-AT-CENSUS-DOOR-73.md), and for the bare
  form [DBG-HORS-TUTORIAL-BOX-LEFT-72](../../bugs/DBG-HORS-TUTORIAL-BOX-LEFT-72.md);
  the start at the census office door is seen in play in v0.0.73-dev9, the bare form is not yet seen in play).

### Automated fights made ready

- **`dbg npcattack` swings now with the inspect HUD on:** in a test of v0.0.73-dev7 beside a mudcrab the fight made no
  swing, because with `dbg hud on` every press of the attack button became an inspect pin. While a fight or autoheal
  plays the button, the HUD passes it to the hands and pins nothing, and its hint says so
  ([DBG-NPCATTACK-NO-SWINGS-73](../../bugs/DBG-NPCATTACK-NO-SWINGS-73.md); seen in play in v0.0.73-dev8).
- **The fight aims where it should and confirms before it strikes:** every frame it reads the foe's place and size and
  turns and tilts the view to a person's chest (70 % of the height) or a creature's drawn body's middle; it strikes only
  when the crosshair's own pick holds the foe, and ends with a reason line when it cannot reach it. With `dbg combat
  readout on` it prints a trace line a second: the foe's place, the aim point, the turn and tilt still to go, the reach,
  what the crosshair holds and the swings ([automated fights](../../COMBAT.md#automated-fights-v0073)).
  Not yet seen in play.
- **`dbg ready weapon`, `fists`, `magic`, `none` and `status`**, and `dbg readycombat on|off` and `dbg readymagic on|off`,
  ready the hands the way the player does (the F and R keys, the equip of the inventory), only while the hands are
  still; readying one stance puts the other away. Asking for the stance already held says OK at once. Each change prints
  a stance line on the console, written to `stance.csv` with the logs: from, to, what is readied and each hand's item by
  name and record id (the spell or enchanted item for magic, or nothing selected). The fights and autoheal use the same
  function ([the stance](../../COMBAT.md)).
  Not yet seen in play.

### The Toolkit's Faces page

- **The Faces tab** shows the character gallery's stills of many characters, one card per character with its four
  views (body, face, left, right), its record and its parts, so that many faces can be gone through at once, ranked and
  marked with what is wrong and where ([the Toolkit](../../AMIWIND_TOOLKIT.md#faces),
  [the gallery](../../CHARACTER_MODEL_GALLERY.md)).
  Not yet seen in play.

### Builder and tests

- **The macro numbers are printed with fixed widths,** as the Amiga's C library prints a variable field width
  literally.
- **The register** holds the reports filed while the v0.0.73-dev7 snapshot was made; they are in the
  [bug tracker](../../BUGS.md).

### Work in progress

These are plans, not changes; none of them is in this snapshot.

- **The remaining sounds, more rooms in the stats gym, scripted play tests of the other game windows and of whole
  quests,** and **the character and creature models brought to the model shape check**, as in
  [v0.0.73-dev7](RELEASE-v0.0.73-dev7.md#work-in-progress).

The rest of the open plan follows the [roadmap](../../ROADMAP.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

Most items are debug console commands; open the console and type them.

- `dbg aw hors 0` in a new game: the player stands at Seyda Neen's centre with the census office done; walk to the
  office door, the barrel and the street door: no tutorial message opens.
- Near a hostile creature, with `dbg hud on`, type `dbg combat readout on`, then `dbg npcattack` with its record id: the
  view turns and tilts to the creature, the weapon is drawn, the swings land and the trace lines say where it aimed.
- `dbg ready magic`, then `dbg ready weapon`, then `dbg ready status`: each prints a stance line naming what is readied.
- `dbg recorder macro routes/test1`, then Ctrl+R, walk a few steps, type `dbg hud on` in the console, Ctrl+R again: the
  console line names the two files written. `dbg script run routes/test1` plays it back with the command at its place.

The checklists of [v0.0.73-dev7](RELEASE-v0.0.73-dev7.md#in-game-checklist-for-this-snapshot) and of the earlier
snapshots stand, and the [checklist of v0.0.72](RELEASE-v0.0.72.md#in-game-checklist-for-this-release) for everything
else.

## Known in this build

The Known list of [v0.0.73-dev7](RELEASE-v0.0.73-dev7.md#known-in-this-build) stands, carried whole: among others, some
characters are drawn without a face or with a flattened one; the character and creature models do not pass the model
shape check and ship as an exception, by the maintainer's decision
([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)); large rooms still take seconds to load; and
magic, the end of the main quest, the effects and the travel menu have their open entries. Found since v0.0.73-dev7:

- **The automated fight made no swings beside a mudcrab in v0.0.73-dev7:** with the inspect HUD on, the attack presses
  became inspect pins. The change above is in this build; the entry stays open until a fight is seen swinging in play
  ([DBG-NPCATTACK-NO-SWINGS-73](../../bugs/DBG-NPCATTACK-NO-SWINGS-73.md)). Whether the crosshair's pick finds a low
  creature, or one in water, is not yet seen.
- Every other open entry is in the [bug tracker](../../BUGS.md).
