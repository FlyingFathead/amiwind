# AmiWind v0.0.75-dev11 (in development)

_Last updated with AmiWind v0.0.75-dev11 (20 December 2026)._

Development snapshot, 20 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.74: In Good Company](RELEASE-v0.0.74.md). Previous snapshot: [v0.0.75-dev10](RELEASE-v0.0.75-dev10.md).

The eleventh development snapshot of v0.0.75. The Barter window's player side lists everything the player carries, as
the original's trade window does, and a thing the merchant will not take is refused with the game's own line when it is
chosen. The merchant's side follows the original's rule of which kinds each merchant buys, and the count box for a stack
asks the game's own question. The hours of a rest or a wait now age the spell effects of the people around the player,
not only the player's own, so a calm or a summon runs out with them. The main quest's
automated playthrough has rungs 63 and 67 to 70 written: Gothren's death for the Telvanni Hortator and the five votes of
the Hlaalu Hortator. The changes are tested and gated and listed below. Its emulator presets,
`AmiWind-v0.0.75-dev11-FS-UAE.fs-uae` and `AmiWind-v0.0.75-dev11-WinUAE.uae`, both start with 32 MB of Fast RAM, which
the game needs.

Whether a change has been seen in play comes from the bug tracker's own records and the macro library's tries ledger; each
change below says which checks it has.

## New since v0.0.75-dev10

### The game

- **The player's side of the Barter window lists everything carried.** It left out the player's gold, keys, summoned
  things and every kind the merchant does not buy. It now lists everything but the werewolf's robe, as the original's
  trade window does, and a thing the merchant does not take is refused when it is chosen, before any count: its put-down
  sound and the game's own line, one for a summoned thing and one for anything else. Nothing goes into the offer and its
  information box shows no price
  ([BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75](../../bugs/BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75.md)).
- **A merchant buys the kinds the original lets him buy.** Weapons, armour, clothing and books by their own flag, or by
  Magic Items when enchanted; potions, ingredients, apparatus, lights, lockpicks, probes and repair tools by their own
  flag only; other things by Misc, never a key or gold. Before, any one of six flags let a merchant buy and show every
  kind of the item table's Misc, keys included
  ([BARTER-MERCHANT-MISC-KINDS-ONE-FLAG-75](../../bugs/BARTER-MERCHANT-MISC-KINDS-ONE-FLAG-75.md)).
- **The count box asks the game's question.** Choosing a stack opened a box with the thing's name alone; it now shows the
  game's own question for a thing of the merchant's or of the player's, with the thing's name under it, as the original's
  count dialog does. Ctrl held puts one of a stack into the offer and Shift held the whole stack, without the box
  ([BARTER-COUNT-BOX-NO-HOW-MANY-LINE-75](../../bugs/BARTER-COUNT-BOX-NO-HOW-MANY-LINE-75.md)).
- **The hours of a rest age the effects of the people nearby.** A rest, a wait, a training session, a paid ride or a jail
  stay now age the spell effects of every person and creature within OpenMW's actor processing range of the player, not
  only the player's own; a dead one's effects end. A summoner calmed for twenty seconds was still calmed after a two-hour
  training, and his sixty-second summon still fought; now both run out with the hours
  ([REST-HOURS-NPC-EFFECTS-NOT-RUN-75](../../bugs/REST-HOURS-NPC-EFFECTS-NOT-RUN-75.md)).
- **A missed blow's sidestep keeps the player's footing.** The sidestep on a missed blow ends only on walkable ground
  within a step down, else it goes the other way, else there is none. A run of misses could walk the player off a ledge
  into the water below, where the fighter above could no longer fight back and fled again and again
  ([COMBAT-MISS-SIDESTEP-OFF-LEDGE-75](../../bugs/COMBAT-MISS-SIDESTEP-OFF-LEDGE-75.md),
  [COMBAT-ABOVE-BELOW-FLEE-SAME-FLOOR-75](../../bugs/COMBAT-ABOVE-BELOW-FLEE-SAME-FLOOR-75.md)).

All of these are checked by the native and Python tests and not yet seen in play.

### Debug tools and automated play

- **The main quest's automated playthrough: rungs 63 and 67 to 70 written.** Rung 63 is Gothren's death for the Telvanni
  Hortator, with the sale of the dagger read in both purses. Rungs 67 to 70 are the Hlaalu Hortator's votes: Yngling
  Half-Troll's for his price, Orvas Dren's after a bribe, Nevena Ules's and Velanda Omani's by road and two swims, and
  Crassius Curio's for his thousand drakes with the Belt of the Hortator. Rungs 64 to 66 are still being written, so rung
  67 starts from the state rung 66 is stated to leave.
- **Gold in the playthrough is checked exact.** A sale, a payment and a bribe are read in the player's purse, and where
  it counts in the merchant's purse too, before and after: the purse must change by exactly the sum, never by at least
  it. A run whose load is over the player's capacity before a swim fails by name.
- **The place rows read from the masters.** Every outdoor place of the playthrough has its local position counted from
  its map's origin; 48 rows in 10 maps did not, and some had their world position copied as the local
  ([PLACE-ROWS-MAP-ORIGIN-75](../../bugs/PLACE-ROWS-MAP-ORIGIN-75.md)). The playthrough's tests are split into a data
  module and three test modules, each under the release's size limit per file.
- **The debug screen's report choice** is documented by its number
  ([DEBUG-SCREEN-REPORT-CHOICE-NUMBER-DOC-75](../../bugs/DEBUG-SCREEN-REPORT-CHOICE-NUMBER-DOC-75.md)).
- **Not seen in play yet.** The new rungs are written and checked by the test suite (the ladder's own tests and the
  macro library's). No rung beyond what [the main quest: tries and outcomes](../../macros/quest-main.md) records as passed
  in play is claimed.

### The bug register

- The register is brought up to date with the entries filed since v0.0.75-dev10, their steps and sightings, and the pages
  drawn again: [BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75](../../bugs/BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75.md),
  [BARTER-MERCHANT-MISC-KINDS-ONE-FLAG-75](../../bugs/BARTER-MERCHANT-MISC-KINDS-ONE-FLAG-75.md),
  [BARTER-COUNT-BOX-NO-HOW-MANY-LINE-75](../../bugs/BARTER-COUNT-BOX-NO-HOW-MANY-LINE-75.md),
  [PLACE-ROWS-MAP-ORIGIN-75](../../bugs/PLACE-ROWS-MAP-ORIGIN-75.md) and
  [DEBUG-SCREEN-REPORT-CHOICE-NUMBER-DOC-75](../../bugs/DEBUG-SCREEN-REPORT-CHOICE-NUMBER-DOC-75.md) are new.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklists of [v0.0.75-dev10](RELEASE-v0.0.75-dev10.md#in-game-checklist-for-this-snapshot) and
[v0.0.75-dev9](RELEASE-v0.0.75-dev9.md#in-game-checklist-for-this-snapshot) stand. Made and tested, not yet seen on an
image:

- **The player's side of a Barter window.** Open a merchant's Barter window: the player's gold, keys and things he does
  not buy are listed; choosing one of them gives the game's refusal line and puts nothing into the offer.
- **A merchant's kinds.** A merchant who buys only potions shows no weapons, keys or gold on his side.
- **The count box.** Choose a stack of arrows or potions: the box asks the game's question over the thing's name; Ctrl
  held puts one in, Shift held the whole stack.
- **A calm that runs out.** Calm a hostile person, then wait two hours nearby: the calm is gone with the hours.
- **A missed blow at a ledge's edge.** Fight at the edge of a ledge and miss: the sidestep never steps off it.

## Known in this build

The Known list of [v0.0.75-dev10](RELEASE-v0.0.75-dev10.md#known-in-this-build) stands. Its Barter window entries are
changed again in this snapshot and stay open until they have been seen in play:

- **The Barter window's player side, merchant kinds and count box are changed, not yet seen in play**
  ([BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75](../../bugs/BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75.md),
  [BARTER-MERCHANT-MISC-KINDS-ONE-FLAG-75](../../bugs/BARTER-MERCHANT-MISC-KINDS-ONE-FLAG-75.md),
  [BARTER-COUNT-BOX-NO-HOW-MANY-LINE-75](../../bugs/BARTER-COUNT-BOX-NO-HOW-MANY-LINE-75.md)).
- **A calm or a summon through a rest, and a missed blow's sidestep at a ledge,** are changed in this snapshot and not yet seen
  in play ([REST-HOURS-NPC-EFFECTS-NOT-RUN-75](../../bugs/REST-HOURS-NPC-EFFECTS-NOT-RUN-75.md),
  [COMBAT-MISS-SIDESTEP-OFF-LEDGE-75](../../bugs/COMBAT-MISS-SIDESTEP-OFF-LEDGE-75.md)).
