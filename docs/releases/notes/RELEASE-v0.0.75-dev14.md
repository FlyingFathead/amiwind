# AmiWind v0.0.75-dev14 (in development)

_Last updated with AmiWind v0.0.75-dev14 (21 December 2026)._

Development snapshot, 21 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.74: In Good Company](RELEASE-v0.0.74.md). Previous snapshot: [v0.0.75-dev13](RELEASE-v0.0.75-dev13.md).

The fourteenth development snapshot of v0.0.75. It was not published: v0.0.75 was released from v0.0.75-dev13, and
this change comes with [v0.0.76-dev1](RELEASE-v0.0.76-dev1.md).

- **The picture behind an open window is drawn once.** While a window held the world still, the same objects were listed
  again at every picture and drawn many times over, which slowed the game down.

Its emulator presets, `AmiWind-v0.0.75-dev14-FS-UAE.fs-uae` and `AmiWind-v0.0.75-dev14-WinUAE.uae`, both start with 32 MB
of Fast RAM, which the game needs.

## New since v0.0.75-dev13

Checked by the native and Python tests and not yet seen in play.

- **Each view keeps its own list of still objects.** The list of things to draw was emptied once per step of the world, and
  not at all while a window held the world. Every picture drawn meanwhile added the same still objects again, up to the
  limit of 1,112, where others are left out. With the console open in Seyda Neen, v0.0.75-dev13 went from 176 entries to
  1,112 within seconds, and from about 30 to about 200 milliseconds a picture. The list now goes back to its length from
  before the view ([VISEDICT-LIMIT-ULUMMUSA-DEATH-71](../../bugs/VISEDICT-LIMIT-ULUMMUSA-DEATH-71.md)).
- **Full-turn timings.** `timerefresh` draws 128 views in one step of the world, so its earlier results are too slow and are
  not compared with new ones.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklist of [v0.0.75-dev13](RELEASE-v0.0.75-dev13.md#in-game-checklist-for-this-snapshot) stands. Also:

- **An open window.** Open the console, then a container, in a busy town and wait ten seconds each: the picture behind stays
  whole, and the game answers as fast as when the window was opened.

## Known in this build

The Known list of [v0.0.75-dev13](RELEASE-v0.0.75-dev13.md#known-in-this-build) stands. Also open:

- **The gain is not measured yet,** and whether every earlier report of missing objects had this cause is not known
  ([VISEDICT-LIMIT-ULUMMUSA-DEATH-71](../../bugs/VISEDICT-LIMIT-ULUMMUSA-DEATH-71.md)).
