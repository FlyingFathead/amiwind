# AmiWind v0.0.75-dev10 (in development)

_Last updated with AmiWind v0.0.75-dev10 (20 December 2026)._

Development snapshot, 20 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.74: In Good Company](RELEASE-v0.0.74.md). Previous snapshot: [v0.0.75-dev9](RELEASE-v0.0.75-dev9.md).

The tenth development snapshot of v0.0.75. The Barter window keeps the chosen item's picture and shows its information
box beside the item, so neither side's top row is covered. The main quest's automated playthrough has rungs written up to
62: the Zainab and Erabenimsun Nerevarine and the first Telvanni votes. The automated walk can go to a place with no
object, plans its roads over cells with no path grid, and plans ramps, decks and balconies above the ground. The changes
are tested and gated and listed below. Its emulator presets, `AmiWind-v0.0.75-dev10-FS-UAE.fs-uae` and
`AmiWind-v0.0.75-dev10-WinUAE.uae`, both start with 32 MB of Fast RAM, which the game needs.

Whether a change has been seen in play comes from the bug tracker's own records and the macro library's tries ledger; each
change below says which checks it has.

## New since v0.0.75-dev9

### The game

- **The Barter window's chosen item keeps its picture.** The cell picked with the keys or the pointer was drawn as an
  empty frame; it is now an outline round the item's picture, which stays visible
  ([BARTER-SELECTED-CELL-NO-ICON-75](../../bugs/BARTER-SELECTED-CELL-NO-ICON-75.md)).
- **The information box sits beside its own item.** The box always lay over the top row of the other side's pictures, so
  the player's items looked missing on the Magic and Misc tabs although the All tab showed them. It now opens beside the
  item it describes, inside that item's own side, as the original's tooltip does
  ([BARTER-TABS-HIDE-PLAYER-ITEMS-75](../../bugs/BARTER-TABS-HIDE-PLAYER-ITEMS-75.md)). The tabs themselves follow one
  rule for both sides, the original's: a scroll is a book, so it is under Misc, and under Magic too when it carries an
  enchantment. The page [The Barter window](../../BARTER_WINDOW.md) has a contents list. Both changes are checked by the
  native tests and not yet seen in play.

### Seen in play on the v0.0.75-dev9 image

An automated run of the trade and travel macros on the v0.0.75-dev9 image passed these, each with its recorded run in
[the macro library](../../MACROS.md):

- **The Barter window by its keys** (`mechanics/barter/barter_window_keys`): Arrille's window titled with his name, its
  five tabs, the information box, a dagger put into the offer, an offer two gold over his refused and his own offer taken,
  then Escape to the topics and Escape out. The stills of that run showed the two faults above.
- **Merchants' gold and sales:** a merchant pays only out of his own gold and has it back a day later
  (`mechanics/barter/merchant_gold_runs_out`), two diamonds sold to Ra'Virr in Balmora at his Sell page's price
  (`mechanics/barter/sell_to_ravirr`), and Arrille's Barter row where the game first offers it
  (`mechanics/barter/barter_arrille_offered`).
- **Silt strider fares:** the Seyda Neen caravaner's disposition and fares under a Charm and after it, and the ride bought
  under it (`mechanics/travel/charm_strider_fare`); the fares before and after an Admire, and a follower riding free as in
  the original (`mechanics/travel/strider_fare_admire`); the ride refused once taunts have brought the caravaner's
  disposition down (`mechanics/travel/strider_refuses_taunted`); and Seyda Neen's and Balmora's striders each offering
  their own destinations (`mechanics/travel/striders_own_rows`).
- **Paid services:** the gold of a bribe, a training session and a bought spell against the prices shown, and the bribed
  person's own gold up by the bribe (`mechanics/dialogue/paid_services_gold`); Raflod's Training row and Meldor's Repair
  row offered (`mechanics/training/training_raflod_offered`, `mechanics/repair/repair_meldor_offered`).
- **Persuasion, rest and wait:** admire, intimidate, taunt and the three bribes on one person
  (`mechanics/dialogue/persuasion_in_play`), a bribed person's disposition kept through a save and a load
  (`mechanics/dialogue/persuaded_disposition_saved`), and the line that names what ended a wait and a rest
  (`mechanics/rest-wait/rest_wait_end_lines`).

The same run did not pass the price macros under a Charm and a Fortify Personality or Mercantile, the haggle macro and the
Calm macro: those macros still read the text rows the Barter window replaced, and are being moved to the window's own
status lines. Their prices are not yet seen in play.

### Debug tools and automated play

- **The main quest's automated playthrough: rungs 54 to 62 written.** From the Zainab camp, the bride's errand is run to
  its end: Calvario killed in Nerano Ancestral Tomb and the bride named, Falura Llervu bought in Tel Aruhn, given her
  presents and escorted, and the player named Zainab Nerevarine (rungs 54 to 56). Then by boat, guild guide and silt
  strider to the Erabenimsun camp, the war-loving Erabenimsun killed in their yurts, Han-Ammu made ashkhan and the player
  named Erabenimsun Nerevarine (rungs 57 to 59). Then the Telvanni councilors' votes, Mistress Dratha's and Master
  Aryon's, and the three Mouths, with the kit bought round the guild guides (rungs 60 to 62). Spare loot is sold to the
  merchants who buy it on their Barter pages for the fares and the kit. The page
  [the main quest: tries and outcomes](../../macros/quest-main.md) counts 144 of the master's 366 journal indexes set by a
  rung.
- **Not seen in play yet.** The new rungs are written and checked by the test suite (the ladder's own tests and the macro
  library's). On the v0.0.75-dev9 image the ladder's run stopped at the walk into Vivec's Hall of Wisdom; that walk is
  changed in this snapshot (below). No rung beyond what that page records as passed in play is claimed.
- **A walk to a place with no object** (`dbg goto point X Y Z`): the automated walk can go to a point of the world, reached
  within a route point's reach, for a road that leads past no door or person.
- **A route whose first link is blocked starts again from another grid point.** In the Hall of Wisdom the walk's first
  link was blocked by the map and by a person standing in it, and the walk stopped short; it now picks another start on
  the path grid ([INTERACT-WALK-BLOCKED-BY-WANDERER-75](../../bugs/INTERACT-WALK-BLOCKED-BY-WANDERER-75.md)).
- **Planned roads over cells with no path grid.** Where a region has no path grid, a walk's points are planned ahead of
  time on the build's own standing surfaces, climbing stairs and bridge ends and keeping off steep faces. The opening's
  road from Seyda Neen, the road to Arkngthand (which turns the crank of its gate before the door), the road back, the
  road to the tomb and the road back to Sharn now walk planned points
  ([GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75](../../bugs/GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75.md)). The planner can also plan over
  floors above the ground (ramps, decks and balconies), described in [FS-UAE development](../../FS-UAE-DEVELOPMENT.md).

### The bug register

- The register is brought up to date with the entries filed since v0.0.75-dev9, their steps and sightings, and the pages
  drawn again: [BARTER-SELECTED-CELL-NO-ICON-75](../../bugs/BARTER-SELECTED-CELL-NO-ICON-75.md),
  [BARTER-TABS-HIDE-PLAYER-ITEMS-75](../../bugs/BARTER-TABS-HIDE-PLAYER-ITEMS-75.md) and
  [COMBAT-ABOVE-BELOW-FLEE-SAME-FLOOR-75](../../bugs/COMBAT-ABOVE-BELOW-FLEE-SAME-FLOOR-75.md) are new.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklists of [v0.0.75-dev9](RELEASE-v0.0.75-dev9.md#in-game-checklist-for-this-snapshot) and
[v0.0.75-dev8](RELEASE-v0.0.75-dev8.md#in-game-checklist-for-this-snapshot) stand. Made and tested, not yet seen on an
image:

- **The chosen item's picture.** In a Barter window, move the chosen cell over the items: each item's picture stays
  visible inside the outline.
- **The information box.** Point at an item on either side: the box opens beside it, and the other side's top row stays
  in view.
- **The tabs on both sides.** With a scroll and a note carried, the Misc tab shows both on the player's side; an enchanted
  scroll shows under Magic too.

## Known in this build

The Known list of [v0.0.75-dev9](RELEASE-v0.0.75-dev9.md#known-in-this-build) stands. Its Barter window entries are
changed in this snapshot and stay open until they have been seen in play; one open entry is added from the register:

- **The Barter window's chosen cell and its information box are changed, not yet seen in play**
  ([BARTER-SELECTED-CELL-NO-ICON-75](../../bugs/BARTER-SELECTED-CELL-NO-ICON-75.md),
  [BARTER-TABS-HIDE-PLAYER-ITEMS-75](../../bugs/BARTER-TABS-HIDE-PLAYER-ITEMS-75.md)).
- **A spellcaster on a ledge flees from a player who has stepped off it into the water below** while missing blows, as
  if the player stood straight under him
  ([COMBAT-ABOVE-BELOW-FLEE-SAME-FLOOR-75](../../bugs/COMBAT-ABOVE-BELOW-FLEE-SAME-FLOOR-75.md)).
- **In the automated playthrough, a walk whose first link is blocked by a person** is changed in this snapshot and not
  yet seen in play ([INTERACT-WALK-BLOCKED-BY-WANDERER-75](../../bugs/INTERACT-WALK-BLOCKED-BY-WANDERER-75.md)).
