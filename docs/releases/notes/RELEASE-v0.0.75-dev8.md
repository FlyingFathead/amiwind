# AmiWind v0.0.75-dev8 (in development)

_Last updated with AmiWind v0.0.75-dev8 (20 December 2026)._

Development snapshot, 20 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.74: In Good Company](RELEASE-v0.0.74.md). Previous snapshot: [v0.0.75-dev7](RELEASE-v0.0.75-dev7.md).

The eighth development snapshot of v0.0.75. It carries the main quest's automated playthrough to rung 52, the Ahemmusa
Nerevarine, and the bug register brought up to date. There is no change to the game in this snapshot, and the changes of
[v0.0.75-dev7](RELEASE-v0.0.75-dev7.md) and the earlier snapshots stand. The changes are tested and gated and listed
below. Its emulator presets, `AmiWind-v0.0.75-dev8-FS-UAE.fs-uae` and `AmiWind-v0.0.75-dev8-WinUAE.uae`, both start with
32 MB of Fast RAM, which the game needs.

Whether a change has been seen in play comes from the bug tracker's own records and the macro library's tries ledger. The
new main quest rungs of this snapshot are written and checked by the test suite; none of them has been run on an image yet,
so none is seen in play.

## New since v0.0.75-dev7

### Debug tools and automated play

- **The main quest's automated playthrough reaches rung 52: the Ahemmusa Nerevarine.** Rungs 49 to 52 are written. They
  play the quest `B2_AhemmusaSafe` with the player's own keys and windows, the route chosen by the script: Sinnammu Mirpal
  asked at the Ahemmusa Camp for her price, the spare goods sold and an Invisibility potion bought on a Barter page in Tel
  Mora, Ald Daedroth's shrine made safe, and the escort of Sinnammu Mirpal over the water to the Inner Shrine, where she
  names the Nerevarine and the player is given the Madstone. The rungs set journal entries 1, 5, 20, 35, 40 and 50 of that
  quest; the numbers of the quest and its rungs are on the page [the main quest: tries and
  outcomes](../../macros/quest-main.md).
- **The quest ladder judges an escort leg by leg.** For each leg of an escort it checks the follower at every door and
  border, her health and her distance from the player, and her feet on open water. A wait stage can require a magic
  item's charge, so a rung that waits for a shield to recharge says what it waits for. A rung can start from a named save
  file: a rung's run keeps its end as a named save, and the next rung loads it by name, so a rung can be run alone.
- **Not seen in play yet.** The four rungs are written and checked by the tests (the ladder's own tests and the macro
  library's), and they run on this snapshot's image next. Rung 52's water legs fail by name until other actors walk on
  water: the game holds only the player on the water, and a follower with Water Walking walks into the sea
  ([ACTOR-WATER-WALKING-NOT-APPLIED-75](../../bugs/ACTOR-WATER-WALKING-NOT-APPLIED-75.md)).

### The bug register

- The register is brought up to date: the shipped steps of the v0.0.75-dev6 and v0.0.75-dev7 deliveries and the entries
  filed since, with their pages drawn again. Two entries are new:
  [ACTOR-WATER-WALKING-NOT-APPLIED-75](../../bugs/ACTOR-WATER-WALKING-NOT-APPLIED-75.md) and
  [REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75](../../bugs/REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75.md).

### The game

There is no change to the game in this snapshot. The changes of [v0.0.75-dev7](RELEASE-v0.0.75-dev7.md#new-since-v0075-dev6)
and the earlier snapshots stand.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklists of [v0.0.75-dev7](RELEASE-v0.0.75-dev7.md#in-game-checklist-for-this-snapshot) stand. There is nothing new to
check in the game; the changes of this snapshot belong to the automated play. Made and tested, not yet seen on an image:

- **Main quest rungs 49 to 52.** The four rungs run in order on this snapshot's image, each from the named save the
  rung before it left. Report: the rung, the verdict, and where a rung stopped.

## Known in this build

The Known list of [v0.0.75-dev7](RELEASE-v0.0.75-dev7.md#known-in-this-build) stands. Two open entries are added from the
register:

- **Water Walking holds only the player on the water:** an actor or creature with the effect walks into the sea, so the
  Ahemmusa escort cannot cross the water to Ald Daedroth in the automated run
  ([ACTOR-WATER-WALKING-NOT-APPLIED-75](../../bugs/ACTOR-WATER-WALKING-NOT-APPLIED-75.md)).
- **A rest or wait is allowed next to an aggressive actor that has not started fighting the player yet**, where the
  original refuses it ([REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75](../../bugs/REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75.md)).
- **Main quest rungs are not seen in play past rung 27.** Rungs 49 to 52 are written in this snapshot, and none of this
  snapshot's rungs is recorded as seen in play.
