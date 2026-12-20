# AmiWind v0.0.75-dev9 (in development)

_Last updated with AmiWind v0.0.75-dev9 (20 December 2026)._

Development snapshot, 20 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.74: In Good Company](RELEASE-v0.0.74.md). Previous snapshot: [v0.0.75-dev8](RELEASE-v0.0.75-dev8.md).

The ninth development snapshot of v0.0.75. Trading has a window of its own, with item pictures, tabs, an information box
and an offer box. Water Walking holds every person and creature on the water, a rest is refused while an aggressive actor
is near, and Personality and Luck count at their modified values in how people treat the player. The main quest's
automated playthrough reaches rung 53. The changes are tested and gated and listed below. Its emulator presets,
`AmiWind-v0.0.75-dev9-FS-UAE.fs-uae` and `AmiWind-v0.0.75-dev9-WinUAE.uae`, both start with 32 MB of Fast RAM, which the
game needs.

Whether a change has been seen in play comes from the bug tracker's own records and the macro library's tries ledger; each
change below says which checks it has.

## New since v0.0.75-dev8

### The game

- **The Barter window.** Trading with a merchant has a window of its own, as in the original game. Its title names the
  merchant ("Barter: " and his name). The merchant's wares and the player's own are shown side by side as item pictures,
  as in the inventory, with tabs along the top for all wares and for each kind (weapons, apparel, magic and the rest).
  Pointing at an item opens an information box with its name, its properties and the price the merchant asks or gives for
  it. Under the pictures is the offer box, where the player names a price with the plus and minus buttons or by typing it,
  and the merchant accepts or refuses it by the original's haggle: a refused offer lowers the merchant's disposition and
  leaves the window open for another try, an accepted one moves the goods and the gold. Escape closes the window and
  leaves the conversation's topics; the next Escape ends the conversation. Before this snapshot the Barter pages were rows
  of text in the conversation's column, one thing at a time. The window, its layout, its keys and its memory budget are on
  the page [The Barter window](../../BARTER_WINDOW.md). Its own macro, `mechanics/barter/barter_window_keys`, works it by
  the keys a player presses ([the macro library](../../MACROS.md)). The window is checked by the test suite and not yet
  seen in play on an image.
- **Water Walking holds every person and creature on the water, and a rest is refused with an aggressive actor near.**
  Before, only the player stood on the water, and a follower or creature with the effect walked into the sea
  ([ACTOR-WATER-WALKING-NOT-APPLIED-75](../../bugs/ACTOR-WATER-WALKING-NOT-APPLIED-75.md); see
  [Water Walking](../../PLAYER_MOVEMENT.md#water-walking) and [Magic effects](../../MAGIC_EFFECTS.md)). Now every other
  person and creature with the effect, its own magnitude or an ability, stands and walks on the surface. A rest, a wait or
  a sleep in a bed is refused when an aggressive actor is within 7,168 units, by the original's rule: a person or creature
  (not a follower, not one that only swims, not one that cannot move or is calmed) whose Fight + 20 - 0.005 x the
  distance + 0.2 x (50 - their disposition) reaches 100, whether or not it has seen the player yet
  ([REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75](../../bugs/REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75.md); see
  [Resting](../../RESTING.md)). Both are checked by the test suite and not yet seen in play.
- **Magic that changes how people treat the player.** The player's Personality and Luck count at their modified values, as
  in the original: a Charm, a Fortify Personality or Luck, a birthsign's ability and a Drain count in a person's
  disposition, in every price, in the haggle and in persuasion, and in the dialogue conditions on the player's attributes
  (PcStrength to PcLuck). Before, the base values were read
  ([DISPOSITION-PRICES-BASE-PERSONALITY-75](../../bugs/DISPOSITION-PRICES-BASE-PERSONALITY-75.md),
  [DIALOGUE-PC-ATTRIBUTE-CONDITIONS-BASE-75](../../bugs/DIALOGUE-PC-ATTRIBUTE-CONDITIONS-BASE-75.md); see
  [Dialogue features](../../DIALOGUE_FEATURES.md)). Checked natively by `tests/test_disposition_modified_native.py`, and
  five macros are written to read the effects in play: `mechanics/barter/charm_merchant_price`,
  `mechanics/barter/fortify_personality_price`, `mechanics/barter/fortify_mercantile_price`,
  `mechanics/travel/charm_strider_fare` and `mechanics/training/calm_qorwynn_training`. They run on the next image.
- **A person's disposition and own reputation, as in the original.** A script's or the console's GetDisposition on a
  person now returns the disposition the conversation shows, with the Charm, a drawn weapon, a crime, the faction and the
  race terms in it (held to 0 to 100, and 0 on a creature); before, it returned the person's own disposition alone. A
  person's own reputation is now kept, saved and changed by SetReputation and ModReputation as the original does it (held
  to 0 to 255); before, those changed nothing on a person. The speaker's Reputation condition in dialogue is still decided
  from the record when the build is made, not from the live value; one dialogue result in the three masters changes a
  person's own reputation. Checked by `tests/test_person_standing_native.py`; not yet seen in play.
- **The player's worn things on the Barter window's Sell side.** A kind of item the player wears is shown on the Sell
  side too, as in the original: the worn copy as its own cell first, drawn with the inventory's worn backdrop, and the
  spare copies as another cell, each valued by its own condition. Putting the worn copy into the offer takes it off at
  once, and the sale removes that exact copy, never a spare; an arrow stack in the ammunition slot comes off only when
  all of it is offered. Before, a worn kind was left off the Sell side. Checked by `tests/test_barter_worn_native.py`;
  not yet seen in play.

### Debug tools and automated play

- **The main quest's automated playthrough reaches rung 53: the Zainab Nerevarine begun.** The rung takes the named save
  left after the Ahemmusa Nerevarine to Tel Mora, where the spare tokens are sold and the bride's clothes bought on Barter
  pages, then to the Zainab camp, where Ashkhan Kaushad is asked on the Nerevarine and scoffs, the wise woman Sonummu
  Zabamat gives her counsel, the exquisite shoes are given and his task is asked (journal entries 1, 3, 4 and 5 of
  `B3_ZainabBride`). The gold ledger now counts bribes, and a check of gold is a floor, not an exact sum. The page
  [the main quest: tries and outcomes](../../macros/quest-main.md) counts 58 rungs, 55 of them played with the player's own
  keys and windows and 3 assisted, and 117 of the master's 366 journal indexes set by a rung.
- **Not seen in play yet.** The rung is written and checked by the test suite (the ladder's own tests and the macro
  library's). The ladder's run on the v0.0.75-dev8 image stopped early: the opening's tutorial boxes come in a row, and a
  door in Vivec does not open for the script. No rung beyond what that page records as passed in play is claimed.
- **The opening answers every message box a script shows in a row.** Fargoth's ring shows two tutorial boxes one after
  the other; the opening's handler now answers each until the game is back. With it, the opening played from a new game
  (the ship, the pier, the census office, the ring, out to Seyda Neen) ran to its end on the v0.0.75-dev8 image, every
  step, with no shortcut.
- **The walk to a load door's front ends only in front of the door.** A walk that stalled beside a door now lines up in
  front of its face before it uses it, as a player does; before, it counted the front as reached where it stood, and the
  door in Vivec's St. Olms canton to the Hall of Wisdom was never opened. Checked by a native test that walks the line
  from the stall to the front; not yet seen in play.

### The bug register

- The register is brought up to date with the entries filed since v0.0.75-dev8, their steps and sightings, and the pages
  drawn again: [BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75](../../bugs/BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75.md),
  [DIALOGUE-PC-ATTRIBUTE-CONDITIONS-BASE-75](../../bugs/DIALOGUE-PC-ATTRIBUTE-CONDITIONS-BASE-75.md) and
  [BUILD-START-LOW-CORES-75](../../bugs/BUILD-START-LOW-CORES-75.md) are new.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklists of [v0.0.75-dev8](RELEASE-v0.0.75-dev8.md#in-game-checklist-for-this-snapshot) and
[v0.0.75-dev7](RELEASE-v0.0.75-dev7.md#in-game-checklist-for-this-snapshot) stand. Made and tested, not yet seen on an
image, the Barter window:

- **Open a merchant's Barter.** Talk to a merchant and pick Barter: the window opens with "Barter: " and his name, his
  wares on one side and the player's on the other, as pictures.
- **The tabs.** Step through the tabs (Tab, or a click): each shows only its kind of item.
- **The information box.** Point at an item (or move the keys' cell onto it): its name, properties and price show.
- **An offer refused and one accepted.** Put one of the merchant's items in the offer, lower the offer well below his
  price and press Offer: he may refuse, and a refusal keeps the window open. Bring the offer back to his price and Offer
  again: the trade is made.
- **A worn item on the Sell side.** With a weapon worn and a spare of the same kind carried, the worn copy is its own
  cell, first, with the worn backdrop; its information box shows its own condition. Put it in the offer: it comes off at
  once. Sell it: the spare stays carried.
- **Escape.** In an open Barter window, Escape closes the window only and the topics are back; a second Escape ends the
  conversation.

## Known in this build

The Known list of [v0.0.75-dev8](RELEASE-v0.0.75-dev8.md#known-in-this-build) stands. Its Water Walking and rest entries
and the Sell side's worn things are changed in this snapshot and stay open until they have been seen in play; three open
entries are added from the register:

- **Water Walking and the rest next to an aggressive actor are changed, not yet seen in play**
  ([ACTOR-WATER-WALKING-NOT-APPLIED-75](../../bugs/ACTOR-WATER-WALKING-NOT-APPLIED-75.md),
  [REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75](../../bugs/REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75.md)).
- **The Sell side's worn things are changed, not yet seen in play**
  ([BARTER-SELL-PAGE-HIDES-WORN-KIND-75](../../bugs/BARTER-SELL-PAGE-HIDES-WORN-KIND-75.md)).
- **A faction member's reputation is the stored value, not the one the original works out from the faction rank**
  ([NPC-FACTION-REPUTATION-NOT-DERIVED-75](../../bugs/NPC-FACTION-REPUTATION-NOT-DERIVED-75.md)).
- **Persuading a person who saw an unpaid crime makes the crime's temporary disposition change part of that person's own
  disposition** ([DIALOGUE-CRIME-DISPOSITION-KEPT-75](../../bugs/DIALOGUE-CRIME-DISPOSITION-KEPT-75.md)).
- **In the automated playthrough, the run from Seyda Neen to the road north stops at a hill** where no path grid leads
  round it ([GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75](../../bugs/GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75.md)).
