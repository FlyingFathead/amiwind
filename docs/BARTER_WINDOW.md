# The Barter window

_Last updated with AmiWind v0.0.75-dev9 (20 December 2026)._

<!-- contents start -->
## Contents

- [The layout](#the-layout)
- [The info box](#the-info-box)
- [Trading](#trading)
- [Keys](#keys)
- [Budget](#budget)
- [dbg barter](#dbg-barter)
- [The window's own macro](#the-windows-own-macro)

<!-- contents end -->

Trading with a merchant has its own window, opened by the conversation's Barter entry: "Barter: <the merchant's name>"
in the title bar, the merchant's things and the player's side by side as pictures, the categories along the top and
the offer underneath, as the original game's trade window and inventory show them together. Before v0.0.75-dev8 the
Barter pages were rows of text in the conversation's right-hand column, one thing an offer.

The window is `engine/aga/src/aw_barterwin.c` (its drawing, its click test and its keys, no game state); the
conversation (`engine/aga/src/aw_dialwin.c`) fills its view and carries out the trade with the rules it already had:
the price of each thing (the original's barter offer from disposition and Mercantile, held at 75 percent of the value,
a worn thing by its condition, a creature merchant at the base price), the haggle, the merchant's gold and its restock,
the disposition's change and a thing stolen from the merchant taken back. The rules and their formulas are those of
[GAME_FORMULAS.md](GAME_FORMULAS.md) and [DIALOGUE_FEATURES.md](DIALOGUE_FEATURES.md) ("Barter: the original trade
window").

## The layout

The window fills the 320 x 200 screen as the inventory window does: the same frame and title bar, the title in the
game's font in the bar's plaque, every other text in the console font. Its parts follow the original's trade window as
OpenMW lays it out (its tabs over the item view, its bottom pane with the total, the offer, both purses and the
buttons), the player's inventory beside it as the original shows it.

| Part | Where (x, y, width, height) | What it shows |
| --- | --- | --- |
| Title bar | 6, 6, 308, 12 | "Barter: <name>": the game's word for Barter and the merchant's name |
| Tabs | from 6, 19; 11 high | All, Weapons, Apparel, Magic, Misc (the game's sAllTab ... sMiscTab), the one shown lit; one filter for both grids |
| Keys | 162, 22 | the window's own keys in one line |
| The merchant's grid | 4, 31, 156, 114 | the merchant's name, then his things: 4 columns by 3 rows of 32 x 32 pictures, a scroll bar when there are more |
| The player's grid | 160, 31, 156, 114 | "Inventory", then the player's things the merchant trades in, the same way |
| + and - | 6, 147 and 6, 160; 15 x 11 | one gold more or less of the offer (the original's IncreaseButton and DecreaseButton) |
| The total | 25, 150 | Total Cost while the player pays, Total Sold while he is paid (sTotalCost, sTotalSold) |
| The offer | 25, 160, 52, 11 | the offer itself, the amount of the balance, typed with the digits (a cursor after it while typed) |
| Your Gold, Seller Gold | right-aligned at 313, on the total's and the offer's rows | the player's gold and the merchant's (sYourGold, sSellerGold) |
| Buttons | the button row at the bottom | Max Sale (sMaxSale) at the left, Offer (sBarterDialog8) and Cancel at the right |
| Info box | beside the thing in its own grid: centred on its cell, under it (or above it when there is no room under it); as wide as its widest line (64 to 156), as high as its lines (to 194 at most) | the thing pointed at, or the keys' cell: its name and properties, its price (below) |

A cell shows the thing's picture (its 32 x 32 picture, else its inventory picture at twice the size), its count in the
lower right corner when there is more than one, and, while some of it is in the offer, a green outline and "in the offer
/ the count". The keyboard's cell has a lit outline round its picture, the one under the pointer a plain one; the
picture stays in both, as the original's focused item keeps its icon (since v0.0.75, BARTER-SELECTED-CELL-NO-ICON-75;
before, the chosen cell showed as an empty frame on every tab and both grids).

The player's worn things are on his grid too, as the original lists them (since v0.0.75,
BARTER-SELL-PAGE-HIDES-WORN-KIND-75; before, a kind with one copy worn was left out whole): the copies worn are a cell
of their own, first in the grid as the original sorts an equipped stack, drawn with the inventory's worn picture (the
equipped backdrop), valued and described by the worn copy's own condition; the kind's other copies are their own cell.
Put into the offer, a worn copy is taken off at once, as the original does (an arrow stack in its slot only when all of
it is offered, the rest staying worn otherwise); it stays off when it comes back out of the offer or the window is
cancelled, and its cell then shows the plain picture in the same place. The copy taken off, with its own condition, is
the one sold. Only the merchant's worn things are never offered. A summoned thing and a kind the merchant does not buy
are left out as before (the game's lines sBarterDialog9 and sBarterDialog4 when a script asks for them). Each part is a target of
the screen report (`dbg dialrows` while the window is open: `tab:weapons`, `merchant:<name>`, `player:<name>`,
`bar:merchant`, `button:offer`, `button:cancel`), the same rectangles its clicks are tested against.

## The info box

The thing under the pointer is described in a box beside it, as the original's tooltip describes a thing by the
pointer; after a key the box describes the keys' cell, as the original puts the pointer on the item a controller has
chosen. The box stays in the thing's own grid: centred on its cell and held inside the grid, under the cell when it fits
there, else above it, else under it down to the frame's edge (over the offer's row), so the thing itself and the whole
other grid stay in view; only a box taller than that (a thing with many effects) goes over the other grid from its top.
Since v0.0.75 (BARTER-TABS-HIDE-PLAYER-ITEMS-75): before, the box always lay over the other grid's top rows, so the
player's things of a tab, which on a tab of a few things all sit in that row, looked missing.

Its lines are the inventory's own information box's ([INVENTORY.md](INVENTORY.md)): the name (with the count when there
is more than one), then by kind
the weapon's type and damage, the armour rating (by the player's skill of its class), the condition or uses, the
quality, the weight and the value, an enchantment's kind, its effects (each with its effect's icon, left-aligned) and
its charge, a potion's or an ingredient's effects, a soul gem's souls; then the merchant's price for one at the current
disposition and Mercantile (what he asks on his grid, what he gives on the player's). A thing on the player's grid shows
the condition and charge of the player's own copy, one on the merchant's its full condition. No book text: the original's
tooltip shows none. The record is read when the box moves to another thing (one record read, its lines, its effects'
icons in one read of the effect file), never in a frame of its own. Lines that would reach the frame's edge are left out
(never drawn over it).

The categories are the original's: Weapons the weapons; Apparel armour and clothing; Magic potions, ingredients and
anything enchanted (an enchanted weapon shows under Weapons and Magic); Misc the rest (apparatus, books, lights, keys,
lockpicks, probes, repair tools and other things). A scroll is a book: it shows under Misc, and under Magic too when it
is enchanted; a note (a book of no value) under Misc. The same rule picks both grids' things. Within a grid the things
are sorted as OpenMW sorts them: by kind (weapons, armour, clothing, potions, ingredients, books, then the rest), then by name, an enchanted thing before a plain
one of the same name, the dearer first.

## Trading

A thing is put into the offer by clicking it or by Enter on it; when there is more than one, the inventory's count box
asks how many. Chosen again it comes out of the offer. Things of both sides may be in one offer: the merchant's offer is
what he asks for the things bought less what he gives for the things sold, each stack priced as a whole as the original
does, and the offer starts at it. The player may change the offer before offering it, as in the original: + asks one
gold more (or pays one more while buying), - one less, the digits type the amount over the one shown (its sign kept:
a purchase stays a purchase), Backspace takes the last digit off, and Max Sale asks for all the merchant's gold. Each
change of the things in the offer moves the offer by as much as the merchant's offer moved, the player's haggling kept,
and the next digit types over it. Offer then asks, in the original's order: is anything in it (sBarterDialog11), can
the player pay (sBarterDialog1), can the merchant pay (sBarterDialog2), is a thing of the player's stolen from the
merchant or his faction (it is taken back with the merchant's line sNotifyMessage49, the theft is reported and the
conversation ends); then the haggle decides, as one offer (an offer no worse for the merchant than his own is taken
without a roll). A refused offer says the game's line (sNotifyMessage9), lowers the disposition and stays for another
try; an accepted one moves every thing and the gold, sounds "Item Gold Up", raises the disposition, trains Mercantile
when a haggle was won, and closes the window. Cancel or Esc closes it with the offer dropped; either way the
conversation's topics are back, and the next Esc ends the conversation.

Sounds: a thing's own pick-up sound when it goes into the offer or comes out of it, the menu click on a tab or a button,
"Item Gold Up" on an accepted offer; the count box keeps its own.

## Keys

| Key | What it does |
| --- | --- |
| Arrows | move across both grids as one field of eight columns: Right off the merchant's last column (or his last thing) to the player's grid, Left off the player's first column back |
| W, S | up and down, as in every list window |
| Home, End, Page Up, Page Down | the first and last thing of the grid, a page of twelve |
| Mouse wheel | scrolls the grid under the pointer |
| Enter, a click | the thing into the offer, or out of it |
| Tab, a click on a tab | the next category |
| = (or +), -, the small buttons | the offer one gold more or less |
| 0 to 9, Backspace | type the offer, take its last digit off |
| M, the Max Sale button | asks the merchant's gold |
| O, the Offer button | offers |
| Esc, the Cancel button | closes the window, the offer dropped |

## Budget

Nothing is resident: the window, its view, both grids' things (256 each), their pictures' places (24) and the window's
words and the info box's last lines and icons (about 3 KB) are allocated when it opens and freed when it closes, about
91 KB at most. The window's words, the game's barter
lines and the two disposition settings are read in one pass of the game's settings file when it opens; an offer reads
no file (before, each line was read from the file at the offer: a frame of about two seconds in the v0.0.75-dev7 run,
BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75 in the register). A frame reads at most four
pictures; a cell whose picture is not read yet shows an empty frame until its turn, so an open, a tab or a scroll that
shows 24 new things spreads its reads over six frames. Drawing a frame fills the screen and copies at most 24 pictures:
not measured on the target machine yet.

## dbg barter

`dbg barter buy ITEM [COUNT] [offer N]`, `dbg barter sell ITEM [COUNT] [offer N | max]`, `dbg barter close` and `dbg
barter status` work this window with its own keys (Home, the arrows, Enter, the count box's digits, the offer's digits,
M, O, Esc), so a script's purchase or sale is the window's own, its offer haggled as a player's: [FS-UAE-DEVELOPMENT.md](FS-UAE-DEVELOPMENT.md) "Buying by script" and "Selling by script".
`dbg barter status` names the window's tab and lists the things that tab shows on the grid the keys are in.

## The window's own macro

`mechanics/barter/barter_window_keys` ([MACROS.md](MACROS.md)) works the window by the keys a player presses, at
Arrille in Seyda Neen: the Barter topic opens it; the screen report shows its title, tabs, buttons and Seller Gold; Tab
steps through the five tabs, each named by the status line; the info box of the keys' thing shows its lines and its
price; the arrows cross into the player's grid to an iron dagger, Enter puts it into the offer, = and - set the offer two
gold over the merchant's, O offers it and the haggle refuses it, the window staying open; two presses of - bring it back
to his offer, O sells it without a roll and the window closes to the topics; a second opening is closed by Escape back to
the topics, and a second Escape ends the conversation. Its stills are named by those steps (`barter-window-opened`,
`barter-tab-weapons`, `barter-dagger-info-box`, `barter-offer-refused`, `barter-escape-topics` and the others).
