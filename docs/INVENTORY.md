# Inventory

_Last updated with AmiWind v0.0.79 (1 January 2027)._

<!-- contents start -->
## Contents

- [Items and actions](#items-and-actions)
  - [One action per kind, and the key line (v0.0.67)](#one-action-per-kind-and-the-key-line-v0067)
  - [The ammunition slot (v0.0.70)](#the-ammunition-slot-v0070)
  - [The item information box (v0.0.67)](#the-item-information-box-v0067)
  - [The item tip and the window's keys, style 2 (v0.0.76)](#the-item-tip-and-the-windows-keys-style-2-v0076)
  - [Weapon kit for testing (dbg give weapons)](#weapon-kit-for-testing-dbg-give-weapons)
  - [Every weapon, shield and piece of gear (dbg weapon, dbg gear)](#every-weapon-shield-and-piece-of-gear-dbg-weapon-dbg-gear)
  - [Every item the hands can hold (the holdable index)](#every-item-the-hands-can-hold-the-holdable-index)
  - [Any item, and gold (dbg give, dbg give money)](#any-item-and-gold-dbg-give-dbg-give-money)
  - [Soul gems without a fight (dbg soulgem, v0.0.73)](#soul-gems-without-a-fight-dbg-soulgem-v0073)
- [Carry weight](#carry-weight)
- [Armour rating](#armour-rating)
- [World models](#world-models)
  - [Lockpicks, probes and the Open spell (v0.0.70)](#lockpicks-probes-and-the-open-spell-v0070)
  - [Repair with a hammer or tongs (v0.0.70)](#repair-with-a-hammer-or-tongs-v0070)
- [Item pictures, slots and the house button style](#item-pictures-slots-and-the-house-button-style)
- [The container strip](#the-container-strip)
  - [Where container data comes from (AREA-TABLES-59)](#where-container-data-comes-from-area-tables-59)
- [Debug torch (test only)](#debug-torch-test-only)
- [Appearance and implementation boundary](#appearance-and-implementation-boundary)
- [Next inventory pass: v0.0.40-dev2, 14 October 2026](#next-inventory-pass-v0040-dev2-14-october-2026)
- [Validation, 14 October 2026](#validation-14-october-2026)
  - [Inventory scrollbar source follow-up, 14 October 2026](#inventory-scrollbar-source-follow-up-14-october-2026)
- [Dedicated pose source progress, 14 October 2026](#dedicated-pose-source-progress-14-october-2026)
- [Inventory native checkpoint, 14 October 2026](#inventory-native-checkpoint-14-october-2026)
- [Icons and the HUD boxes, 17 October 2026](#icons-and-the-hud-boxes-17-october-2026)
- [Stats and Magic windows, 23 October 2026](#stats-and-magic-windows-23-october-2026)

<!-- contents end -->

The v0.0.40-dev1 source candidate adds **I** as a full-screen inventory modal.
It captures gameplay input and freezes the world simulation and rendering while
UI and audio service continue. Escape closes it, and so does Q since v0.0.76 (I on an item then opens its
information; in style 1, I closes it as before: [style 2](#the-item-tip-and-the-windows-keys-style-2-v0076)). It reuses the existing
map modal and the original-art UI frame, with a nearly full-height player body
on the left and carried items on the right.

## Items and actions

As in the original, there is no limit on the number of kinds of item the player carries; the only limit is the
weight (see [Carry weight](#carry-weight)). Since v0.0.61 the item table grows as kinds come: 24-byte rows in blocks
of 32 from the game's memory, each id kept once in a name pool (about 42 bytes per kind on average; 400 kinds take
about 17 KB). v0.0.61-dev1 held 32 kinds, which a short session filled
([COLLECT-CAPACITY-REJECTED-60](bugs/COLLECT-CAPACITY-REJECTED-60.md)); the v0.0.61 line held 128 for a while. A new
kind takes a row whose count fell to 0 before a new row. A refused pickup names why: "not enough memory for another
kind of item", "too many of this item", or, for a plant, its saved state or its data. Saves are written as before for
up to 32 kinds; past 32 they set a feature bit (512, the condition and charge marks one word per 32 kinds) that older
versions refuse rather than lose items; the saves of the 128-kind table (feature bit 256) still load. There are 32
persistent ground stacks. A loaded level admits up to 64 distinct new item models for dropped items
(`AW_INVENTORY_MODELS`). Every map is built with room for 16 of them in its model
table (`AW_INVENTORY_MODELS_GUARANTEED`, counted by the map limits check); past
those a drop takes only slots the map leaves free, keeps one slot for the arena
opponent, and is refused with "World model table full; kept." when none is left.
Repeated models reuse their slot, and scene changes reset this runtime cache.
These are separate capacities; no unsupported expansion is implied. The item list reads actual AW_ITEM ownership and source-derived identities,
names, categories, quantities, weights, values and converted icons. All, Weapons,
Armour, Clothing, Potions, Ingredients, Books and Misc tabs filter the list;
O cycles name/value/weight sorting. Up/down and wheel select, Tab changes category,
left/right rotates the body preview. Right-click opens only available actions.
E or Enter does the selected item's action; D drops one.

### One action per kind, and the key line (v0.0.67)

Every carried item has one action, decided by its kind from the game data. The use key (E or Enter, as bound), the
double-click on a row, the action in the right button's menu and the information box's action button all do it the
same way, at once, on one item, and the key line at the bottom names it:

| Kind | Action | Key line |
| --- | --- | --- |
| Weapon, arrows and bolts, shield, armour piece, clothing, ring, amulet, carried light | Equip; Unequip when worn or held | `E/Enter equip`, `E/Enter unequip` |
| Lockpick, probe | Equip to pick locks, Equip to disarm; Unequip when held | `E/Enter equip to pick locks`, `E/Enter equip to disarm`, `E/Enter unequip` |
| Scroll with a Cast Once enchantment | Use: cast at once, the scroll used up | `E/Enter use` |
| Potion | Drink: one drunk | `E/Enter drink` |
| Ingredient | Eat: one eaten | `E/Enter eat` |
| Alchemy apparatus (mortar and pestle, alembic, calcinator, retort, the skooma pipes) | Alchemy: the alchemy window | `E/Enter alchemy` |
| Repair tool | Use to repair items: the repair window | `E/Enter use to repair items` |
| Any other book, note or scroll | Read | `E/Enter read` |
| Misc items, keys, soul gems | none | (none) |

What the action did is said for 3 seconds in a short box over the list (since v0.0.72): `Drank <name>` for a potion,
`Ate <name>` for an ingredient, `Equipped <name>` or `Unequipped <name>`, and a refusal's own line in the same box
(`Cannot use this item now.`, the line of an item that cannot be worn now, the game's line for a book in a fight). An
action that closes the inventory (a book read, a Cast Once scroll cast, an apparatus or a repair tool opening its
window) says nothing in it. The game data has no line of its own for drinking or eating (only sUse), and OpenMW's inventory
shows none, so these words are the project's. Before v0.0.72 the use key drank a potion with nothing on screen, the
double-click asked first in a count box, and the use key's equip said only "Equipment updated." in the line above the
key line (INVENTORY-USE-NO-RESULT-NOTICE-72). Several of a stack at once: the right button's Drink... or Eat... (the
double-click paragraph below).

The words of the actions are the original's (sEquip, sUnequip, sUse in the game data), except for the tools (since
v0.0.73): a repair tool's `Use to repair items`, a lockpick's `Equip to pick locks` and a probe's `Equip to disarm` are
AmiWind's words, as the original names no action for them; each fits the key line (at most 20 letters after the key),
which then leaves out the drop key for them. Since v0.0.74 a potion's action is `Drink`, an ingredient's `Eat` and a
piece of apparatus's `Alchemy` (the game's name of the skill): AmiWind's words for what the use does, from one table,
so the key line, the right button's menu, the count box's question and the information box's button always say the
same word (before, the menu said Drink and Eat but the key line and the information box said Use, and a piece of
apparatus said Use everywhere). The information box's action button is sized to its words and the box
widens sideways, centred, to hold the button row, so no action label is cut (in v0.0.73-dev2 the box kept 15
characters and the hammer's button read "Use to repair i"); a row too wide even for the widest box is drawn in the
console font instead of being cut (the shared layout's rule, see HUD.md). Every label is measured at 320 x 200 by
`tests/aga_ui_layout_test.c`. The key line's second row shows
the list keys, then the selected item's action and the drop key when it can be dropped
(`Up/Down select   E/Enter unequip   D drop`); its first row keeps the close keys and `Tab category`, and names the
information key: `Q/Esc close` and `I info` in style 2, the default since v0.0.76 (the close key `aw_key_inv_close`,
bindable, and the key bound to the Inventory command, I by default); in style 1 `I/Esc close` (since v0.0.75 the key
bound to the Inventory command, which closes the window too) and `P info` (below). A worn or held item says **Equipped** at the end of its row in a highlight colour
(it was a `*` before the name). A drop's result (one dropped, a drop refused) shows in the line above the key line for
a few seconds and only for the row it was said for; before v0.0.67 an action's result stayed there for every row until
the next action, so after one Equip no other item showed its key hint (EQUIP-ACTION-REGRESSION-62 seen again on the
v0.0.67-dev2 image). Since v0.0.76 `dbg inventory keys` (`aw_inventory keys`) reads the key line back as the next frame
draws it for the selected row, for scripted checks such as the look book's page of the key line per kind: the row, its
record id, its tab and whether it is worn, the action the line names as drawn (`equip`, `unequip`, `use`, `drink`,
`eat`, `read`, `alchemy`, or `none` when the item has no action or its words do not fit) and both rows. It is composed
by the draw's own code only when asked: nothing is kept and nothing runs per frame. `tests/aga_inventory_ui_test.c`
checks it per kind in style 2 against the line drawn, and that style 1 draws the same second row.

Arrows and bolts are equipped in the ammunition slot since v0.0.70, as in the original (INVENTORY-EQUIP-KINDS-NOT-YET-67;
below, "The ammunition slot"). Lockpicks and probes are equipped and repair tools used since v0.0.70 (below,
"Lockpicks, probes and the Open spell" and "Repair with a hammer or tongs").

### The ammunition slot (v0.0.70)

Arrows and bolts are equipped in their own slot, the ammunition slot, as their whole stack: equipping a stack of 20
iron arrows puts all 20 there, and the row says **Equipped**. As in the original (OpenMW 0.53 `mwclass/weapon.cpp`
getEquipmentSlots and canBeEquipped), carrying them is enough: they have no condition, nothing is drawn for them, and
the hands keep what they hold. Equipping another kind of arrow or bolt puts the first back in the pack; there is one
ammunition slot. A record without a name of its own (the bolts the game's spells use, `VFX_DefaultBolt`) stays carried
with no action. The slot and the stack's count are part of the save.

The catalogue row of an arrow or a bolt carries its own numbers, as a held weapon's: its type, Marksman, its chop,
slash and thrust, reach, speed (`tools/prepare_inventory.py` AMMO_WEAPONS). The shot asks the inventory for its round
through two hooks: the round for the right-hand weapon (a bow: an arrow in the ammunition slot; a crossbow: a bolt; a
thrown weapon: its own stack in the hand; none otherwise, as `mwmechanics/character.cpp` decides it), with the round's
chop, whether it is enchanted, and the stack's count; and one round spent, taken off that stack, the slot empty with
the stack's last one, as the original's release of the arrow (`mwrender/weaponanimation.cpp` releaseArrow). The
player's shot takes its round from these hooks ([COMBAT.md](COMBAT.md), PLAYER-RANGED-SHOT-MISSING-70). Tests: `tests/test_ammo_slot_native.py`,
`tests/aga_ammo_slot_test.c`, the ammunition block of `tests/aga_inventory_save_test.c`.
A table over every item kind and subtype the catalogue takes, built by the real
builder stage and judged by the engine's own reader and rule, fails the gate when a kind's action changes or a new
kind has none decided (`tests/test_inventory_actions.py`, `tests/aga_inventory_actions_test.c`).

### The item information box (v0.0.67)

P (`aw_key_inv_info`, bindable), I in style 2 (the default since v0.0.76; in style 1 I closes the window) or Info in
the right button's menu opens a box over the window
with the selected item as the original's tooltip shows it (OpenMW 0.53 `mwgui/tooltips.cpp` createToolTip and
`mwclass/<kind>.cpp` getToolTipInfo are the reference), and its written text. Since v0.0.72:

- the caption: the item's name, followed by the count when more than one is carried ("Iron Arrow (20)"), centred;
- the item's picture as large as the box allows, in a square on the right under the caption (the maintainer's design;
  the original's tooltip puts a 32 x 32 icon beside the name): the original's 32 x 32 icon three times its size, 96 x
  96, every pixel repeated in its own colours (an item that only has the inventory's 16 x 16 picture shows that six
  times); 96 is the largest multiple of the icon's size that fits between the caption and the button row. The lines
  keep to its left, their scroll bar beside them;
- the lines, each centred as in the original, in this order by kind:
  - a weapon: its type (the skill it trains, one or two handed), Chop, Slash and Thrust (a bow or a crossbow: Attack;
    a thrown weapon: Attack at twice its damage, as it is the weapon and the ammunition), its condition now and full
    (not a thrown weapon's, nor arrows' or bolts': they have none; arrows and bolts show no type or damage);
  - armour and shields: the Armor Rating for the player (the piece's armour times the player's skill of its class,
    divided by the game's base armour skill, as a whole number; a piece that weighs nothing rates its own armour), the
    condition, the weight with its class (Light, Medium, Heavy);
  - an apparatus: its quality; a lockpick, probe or repair tool: its uses left and its quality;
  - every item: its weight (left out when it weighs nothing, but a potion's is always shown) and value (left out at
    0; gold shows none, its amount is the caption's count);
  - an enchanted item: the enchantment's kind (Cast Once, Cast When Strikes, Cast When Used, Constant Effect), then
    one line per effect ("Jump 10 pts for 30 secs on Self") at the left, each beside its effect's icon as the race and
    birthsign windows list a spell's effects (the same 12 x 12 icons, a 13-pixel row, a longer line wrapping under its
    text; an effect whose icon is not in the build shows an empty framed place), then its charge now and full for
    When Strikes and When Used;
  - a potion or an ingredient: its effects; one the player's Alchemy skill cannot know yet shows "?", as in the
    original;
  - a book or a scroll: its text, after an empty line, at the left (a scroll's text is read here; its Use casts it).
    The original's tooltip has no text; the box shows it as the item's written description.

The box is as wide as its widest part (the caption, a line and the picture's square, the button row) and as high as
its lines or the square, as the original's tooltip is sized, centred over the window; before v0.0.72 it was one fixed
box with the name, left-aligned lines and no picture. A text longer than the box can hold gets a vertical scroll bar
between the lines and the square: Up/Down, Page Up/Down,
Home/End, the wheel, or the bar with the mouse. The button row at the bottom has OK (back to the window; Enter, Esc,
I and P do the same, and Q in style 2) and the item's action (Equip, Unequip, Use, Read; the use key E as bound, or the button), when
it has one. Since v0.0.68 Enter in the box is always its OK and never acts on the item (in v0.0.67 it did the item's
action, so Enter on a worn item took it off); the whole window is tested for it too since v0.0.72 (P then Enter on a
worn ring leaves it worn). The window's total under the picture counts every worn piece. The box is laid out by the
shared layout helper and measured by the layout check (`tests/aga_ui_layout_test.c`: the square and the effect icons
are held to the text's rules, inside the box and on no text; the fixture walks the Feather Belt and Wraithguard, whose
eight effects scroll); it keeps its text, lines, picture (at most 1,024 bytes) and effect icons (at most 8 of 144
bytes) only while it is open, a book's text is read once from the book file, the picture once (a carried item's from
the area load's picture cache) and the effect icons in one read of the effect file when the box opens. Not yet: a
potion's and an ingredient's effects with their icons, the charge as a bar, a soul gem's soul in the caption, keys
without a value line.

A double-click on a row (two clicks within half a second) does what dropping the item on the character picture does
in the original and OpenMW 0.51, and since v0.0.72 it is the use key's action on that row, the same call: a weapon,
armour, clothing, a ring, an amulet or a light goes on (or comes off when worn), a potion is drunk and an ingredient
eaten, one at once, a book is read, an apparatus or a repair tool opens its window; the short box says what was done
for 3 seconds, as above (`Equipped <name>`, `Drank <name>`, the refusal's own line). Before v0.0.72 a double-click on
a potion or an ingredient opened the count box while the use key drank or ate one at once; the two now never differ.
Several of a stack at once: for a potion or an ingredient of which more than one is carried, the right button's menu
has Drink... or Eat... below Drink or Eat. It opens a box naming the item with OK and Cancel, a slider and a number
field for how many (1 to the stack, starting at 1; Left/Right, Page Up/Down, Home/End, digits and Backspace, or the
mouse on the slider); OK uses that many one after the other, as OpenMW uses a dragged stack one at a time, stops at
the first refusal, and the short box says how many (`Drank 3 <name>`; `Drank <name>` for one). Enter is OK; Esc or I
(and Q in style 2) is Cancel and keeps the window open. OpenMW's own count box starts at the whole stack; this one starts at one (OpenMW's
controller Use takes one at once without the box, as the use key and the double-click do here). Since v0.0.74 the
same box (its slider, number field and keys; Esc cancels) asks how many potions the alchemy window's Create makes
(`docs/ALCHEMY.md`). A scroll with a Cast
Once enchantment is cast by its Use (E, Enter or a double-click): the window closes and the scroll's spell is cast as the cast button casts a magic item, no success
roll, the scroll used up (decided for the project on 18 November 2026; the original reads a scroll there and casts it
only from the magic menu, which still works: the Magic window's Magic Items, below, since v0.0.64). A script that
switches magic off (the opening, before the release papers) refuses it. Any scroll or book can still be read from the
right button's menu. Since v0.0.70 a book's or scroll's Read and Use ask the item's own script first, as the original
does: a script that keeps the item shut takes the use and the window stays (the sealed papers ask whether to break
their seal, the Scroll of the Wolf Ender cures a werewolf); otherwise the book is read or the scroll cast, and the
script learns it was used (the council books of 3E 426 start their topics). Tests: `tests/aga_inventory_ui_test.c`.

The row under the pointer (v0.0.73): the item row under the mouse pointer has its name and count drawn in the
original's hover colour for text (the game's font colour "over", which OpenMW's text lists also use), and in its pressed
colour while the left button is held on that row. The row is found with the same test a click on a row makes, so the row
that lights up is the row a click picks. Nothing lights while the count box, the information box or the right button's
menu is over the list. Where the original shows its item grid, the item under the pointer brings up the item's
information (its tooltip); since v0.0.76 the row under the pointer does the same (the item tip, below). For scripted play
tests, `dbg invrows` lists the visible rows (screen rectangle, count, worn mark, record id and name, with the list's
layout generation), the row under the pointer and the item tip shown beside it, and `dbg pointer` moves the pointer and
presses the left button (`down`, `up`) or the right one (`rdown`, `rup`: the item menu over a row) through the mouse's
own input path.

### The item tip and the window's keys, style 2 (v0.0.76)

The window has two styles, `aw_inventory_style` (`dbg ui invstyle 1` or `2`, saved; no number prints it). Style 2 is
the default since v0.0.76 and plays as OpenMW plays the original's inventory; style 1 is the window as it was before.

- The item tip (style 2): while the pointer rests on an item's row, the item's information shows beside the pointer,
  as the original's tooltip shows an item under the pointer (OpenMW 0.53 `mwgui/tooltips.cpp`: at once, its tooltip
  delay 0 by default). It has the same caption and lines as the information box above (the name and count, the type,
  damage, condition, armour rating, weight, value, an enchantment's effects beside their icons and its charge, a
  potion's or an ingredient's effects), without its picture, a book's text or the buttons: the original's tooltip of
  an item in a list. It is as wide as its widest line (200 pixels at most), placed 16 rows under the pointer and moved
  left by the pointer's share of the screen's width, as OpenMW places it (32 rows at its own height), and above the
  pointer when it would not fit under it; it always stays on the screen. Lines past the screen's height are left out
  (a potion with very many effects), never scrolled. It goes when the pointer leaves the row, when the count box, the
  information box or the right button's menu opens, when a key of the keyboard is pressed (until the pointer moves
  again) and when the window closes.
- The keys (style 2): I (the key bound to the Inventory command) on an item opens its information box: the row under
  the pointer when the pointer was the last thing moved (that row is then selected, as a click selects it), else the
  selected row. With nothing carried I closes the window, as before. Q (`aw_key_inv_close`, bindable and saved like the
  window's other keys) or Esc goes back to the game; with the count box or the information box open, either closes
  that box first and the window stays. P opens the box in both styles. The key line names them: `Q/Esc close` and
  `I info`.
- Style 1: no tip; I or Esc closes the window, Q does nothing, P opens the box; the key line says `I/Esc close` and
  `P info`.

What it costs: the two console variables (48 bytes of structure and 64 bytes of names and values, under the variables'
cap), 20 bytes in the open window's state and 12 bytes of counters (on the Amiga, where a pointer and a long are 4
bytes). The tip itself is made only while it is shown and freed when it goes: about 3 KB for an item with a few lines
(the box's own structure, 2,448 bytes on the host build that measured it, its text and its lines), about 4 KB with 29
effect lines, more than any item of the game has. It is made once each time the
pointer comes to a row (again only when that row's item or its count changes), from what the inventory already holds
and, for an enchanted item, a potion or an ingredient, one read of its effect lines and icons; nothing is made or read
per frame. `dbg invrows` prints its `Inv tip:` line (its row, caption, lines and those left out, its box, how many were
made, the reads of the game's files they took and the last one's bytes; or none and why). Tests:
`tests/aga_inventory_ui_test.c` (the tip on the rows, its place, made once a row, when it goes, the style 2 keys and
style 1 kept; each of its three parts runs alone with `AW_INV_SECTION=tip`, `style2` or `style1`),
`tests/aga_ui_layout_test.c` (the tip's lines, its size, its place and its cut on the layout check). A play-test macro
for it: `tests/macros/mechanics/inventory/hover_item_info.session`.

The window's sounds (v0.0.73): every action in the window plays the original's sound for it, by the game's own sound
records. Putting an item on plays the item's "up" sound and taking it off its "down" sound; dropping one item plays the
up sound and then the down sound (the original's pick and drop). The sound follows the item's kind as the original's:
a weapon by its type (short blade, long blade, blunt and axe, spear, bow, crossbow, arrows and bolts), an armour piece by
its weight class (light, medium, heavy), a ring or other clothing, gold, books, potions, ingredients, apparatus,
lockpicks, probes, repair tools, and every other item (lights included) the misc sound. A click on a category tab, on an
entry of the right button's menu or on the count box's OK or Cancel plays the menu click, and so does the next category
by the Tab key. Drinking a potion and eating an
ingredient keep their own sounds (see [ALCHEMY.md](ALCHEMY.md)); nothing plays when an action is refused. The sounds
are in the compiled scripts' sound table from the build that carries this change; `dbg invrows` names the last sound the
window asked for and whether it played.

The equipment set is rings and amulets (a Constant Effect ring or amulet acts while worn and ends when taken off, also
across a save; see [MAGIC_EFFECTS.md](MAGIC_EFFECTS.md) "Magic items"), clothing, armour, and converted melee, ranged
and thrown weapons and shields, among them those with a Cast When Strikes or Cast When Used enchantment (before
v0.0.61-dev3, 191 strike weapons, 59 use weapons and 20 use shields, the iron shardaxe among them, were refused).
Every weapon, armour piece, clothing piece, ring, amulet and carried light offers Equip (Unequip when worn) from its
class; whether it can go on now (one of it, its condition) is decided when E is pressed, with a message.
From v0.0.59 to v0.0.61 the builder refused Equip and Drop for any wearable item whose record has a script attached
(EQUIP-ACTION-REGRESSION-62). The original refuses equipping only when the script sets PCSkipEquip, and dropping only
when the script handles OnPCDrop. Affected were weapons (the Census Office dagger, Sunder, Keening), shields (the
Darksun shield), armour (Imperial, Indoril, Templar and Dukesguard pieces, the Lord's cuirass, Wraithguard), clothing
(Therana's skirt, a glove) and scripted amulets. Since v0.0.62 the builder follows the original rule, and the catalogue
stage checks every item record of the game and stops on a wearable one refused without a named reason. The scripts'
OnPCEquip reactions (the census dagger's tutorial message, the faction armour's checks) run since v0.0.62. Since
v0.0.70 an item's script also learns that the item was taken off by any route, as in the original: another item put
into its slot, the rings' turn, the two-handed weapon and the shield taking each other's place, Unequip, or a drop of
the worn copy (a Legion or Ordinator uniform swapped for another cuirass no longer counts as worn, Sunder put away by
drawing another weapon stops hurting). A script's RemoveItem of the last worn copy does not tell it, as in the
original. The original starter shirt, pants and
shoes are initialized once from the original player record. Earned items remain earned: opening inventory does not
grant gold, the healing ring, a sword or a shield. The healing ring is a CastWhenUsed item; wearing it never heals the
player.

Equipment changes update persistent slots and live combat gear fields while
preserving health, fatigue, knockdown and opponents. Actual source weapon damage,
reach, speed, weight and weapon/shield condition are used. Condition is captured
before saves and equipment changes, and is retained through drop/pickup rather
than repaired by re-equipping. A durable stack with differing individual
conditions is not supported; incompatible merges and durable stacked equips
are refused.

Worn armour (v0.0.54): every armour piece goes into its own slot (helmet, cuirass, each pauldron, greaves, boots,
each gauntlet or bracer, the shield in the left hand), as OpenMW 0.51 places it (`mwclass/armor.cpp`
getEquipmentSlots). The armour rating is the original weighting (`mwclass/npc.cpp` getArmorRating): cuirass 0.3;
shield, helmet, greaves, boots and each pauldron 0.1; each gauntlet 0.05; an empty slot counts the Unarmored skill.
A piece rates its armour times the skill of its class (light, medium or heavy, by its weight) over iBaseArmorSkill,
times its condition. Each worn piece also gives the hit sound of a blow landing on it ([COMBAT.md](COMBAT.md)
"Sounds"). Since v0.0.59 the third-person body shows what is worn, assembled from parts by slot
([THIRD_PERSON.md](THIRD_PERSON.md)), and the character picture in the window follows a change at once: a changed
outfit loads its parts over several frames, so the picture waits for them (at most 5 seconds) and is drawn once; a
cuirass, a robe or trousers put on or taken off show in the window and on the third-person body. The first-person
sleeves of a worn shirt or robe show (see [FIRST_PERSON_HANDS.md](FIRST_PERSON_HANDS.md)); gloves and bracers on the
first-person hands are not yet seen in game. A two-handed weapon
and a shield exclude each other: equipping one takes the other off and back to the pack (`actionequip.cpp`,
`weapon.cpp` and `armor.cpp` canBeEquipped). Not yet: the rule that beast races cannot wear helmets that cover the
head or boots (armor.cpp). The engine's call `AW_InventoryEquippedWeaponType()` gives the type of the weapon in the
right hand (-1: hand to hand) for the hands and the player body.

A drop transfers one actual item into a persistent world record with its source
ID, count, scene, placement, yaw and condition. The converted ground model must
load, an entity must satisfy the engine allocator reuse rule, and the complete
swept footprint must have clear space and dry solid support before ownership
changes. Drops work in plain BSP scenes, in rooms and, since v0.0.59-dev4, on the streamed CHIM towns (a drop was
refused on every streamed map before). Since v0.0.69 a drop works in every kind of area: the room maps of the opening
(the Imperial Prison Ship and the Census and Excise Office, also during the registration, where the inventory opens
with the release papers as in the original), tombs, caves, houses, the CHIM rooms, the towns and the open land. The
item lands on the floor about an arm's length ahead; when that spot cannot take it (a wall, a ledge, water, an
invisible wall of the game), it lands on the floor under the player, as the original's drop does when the cursor
points at no floor. A drop in a room is a row of that room in the world change list: it is gone in other places,
back where it lay when the player returns, kept by a save, and taken again with E. Only the older table of 32
ground stacks (`aw_placed ledger off`) still refuses the areas its check cannot see ("Cannot place items in this
area yet; kept."; [DROP-REFUSED-CENSUS-ROOM-67](bugs/DROP-REFUSED-CENSUS-ROOM-67.md)). A refused drop (deep water
under the player, the area's 32 shown drops) keeps the item and says "This item cannot be dropped here."; the check
that refused it is named in the window only with the debug display on (`dbg all on`). For test sessions,
`aw_inventory drop "ID"` drops a carried item through the same rule and prints the reason, and `aw_inventory drops`
lists the drops the current area shows (`aw_inventory drops look N` turns the view to one of them).
An item standing in a piece of furniture (the Limeware Platter on the bookshelf of the census office's first room)
is aimed at and taken like any other: the furniture's collision is one solid hull over its open front, so the aim
looks past the furniture it meets first and takes the item standing inside it, as the original's aim meets the
drawn item ([CENSUS-SHELF-PLATE-BAKED-67](bugs/CENSUS-SHELF-PLATE-BAKED-67.md)). The image step counts every placed
reference of the opening's two rooms against what their maps hold (tools/room_item_census.py; the image's
opening-item-sweep.md) and stops when an item there could not be taken or a container opened. The same tool counts
the whole world after every full build (`room_item_census.py world`): every item the three masters place in a room or
outdoors, whether it is drawn, aimed at and taken with its owner kept; the measurements and what is still missing are on
[performance/WORLD_ITEMS.md](performance/WORLD_ITEMS.md), and a gate test holds them. An item lying outdoors is drawn
once, by its model from the placed item list: a piece of the world's scenery that would draw it again at the same spot
is hidden by the item's row in its area (the hide rows that also carry the taken lights), so the take leaves nothing
behind ([OUTDOOR-ITEM-CHIM-COPY-STAYS-69](bugs/OUTDOOR-ITEM-CHIM-COPY-STAYS-69.md)).
Refused placement retains the item, quantity and condition. Aim at the dropped item
and press E to pick it up. Full inventory or incompatible condition retains the
world item. Save/load and scene re-entry restore the records: drops are rows of the world change list
([PERSISTENCE_AND_STREAMING.md](PERSISTENCE_AND_STREAMING.md)), which holds across rooms, outdoor areas and saves; the
older table of 32 ground stacks stays selectable (`aw_placed ledger off`). A test drops every kind of item indoors and
outdoors, picks it up again and checks that it stays where it was left across a save.

For explicit testing, use dbg inventory grant "steel longsword" 1 and
dbg inventory grant steel_shield 1 to grant actual catalogue items. These are
diagnostics, not starter inventory or accepted gameplay acquisition. Character
change and grants use the on-demand debug catalogue; the I action adds one
32-byte resident command record. The console line aw_inventory equip "steel longsword"
then equips a carried item by the same rules as E in the inventory window (used by
the scripted first- and third-person gear checks).

### Weapon kit for testing (dbg give weapons)

`dbg give weapons` gives one of the game's own weapons of every weapon type (short
blade, long blade one- and two-handed, blunt one- and two-handed, staff, spear, axe
one- and two-handed, bow, crossbow, thrown weapons, arrows and bolts) plus a light
and a heavy shield, all at once, and prints each one's stats on the console from
its record: chop, slash and thrust damage (for bows, crossbows, thrown weapons and
ammunition, their damage), speed, reach, weight, value, health, enchantment points,
and armour for the shields. `dbg give weapons stats` prints the table again without
giving anything. Each row ends with `equip "ID"` (equippable now, with
`aw_inventory equip "ID"` or the inventory window; arrows and bolts go to the
ammunition slot since v0.0.70) or `carry "ID"`. Since v0.0.61 bows, crossbows and
thrown weapons are equipped and drawn in both views; since v0.0.70 their attack
shoots the round of the ammunition slot (a thrown weapon: one off its own stack;
[COMBAT.md](COMBAT.md)), before that it struck nobody. The lines wrap to the
console's width.

The items are chosen when the image is built, by a rule, not by a list
(`tools/prepare_weapon_kit.py`): per type, the plain items (no enchantment, no
script, a name, a world model and an icon), iron, steel or chitin first, then the
one the game's records name most often (placed references, NPC, creature and
container inventories, levelled lists), then the cheaper one. On the original game
data that gives, for example, the iron dagger, steel longsword, steel claymore,
chitin short bow, steel crossbow with steel bolts, the chitin shield and the steel
shield. The choice is written to `inventory/weapon-kit.txt` (about 1 KB) and named
in the build receipt (`inventory-data.json` "weapon_kit"); the engine reads it only
when the command runs. The kit is given whole or not at all: it needs up to 16
new kinds of item, which the inventory always takes unless memory says no (then the
console says so). The items are an ordinary grant, saved and loaded like any other.
Tests: `tests/test_weapon_kit.py` and `tests/aga_weapon_kit_test.c`.

### Every weapon, shield and piece of gear (dbg weapon, dbg gear)

`dbg weapon` opens the console-font list box (the one `dbg tp` uses) with every weapon and shield of the game,
sorted by type: short blades, long blades, long blades two-handed, blunt, blunt two-handed, staffs, spears, axes,
axes two-handed, bows, crossbows, thrown weapons, arrows, bolts, then the light, medium and heavy shields. `dbg gear`
does the same for armour (by piece and weight class: helmet, cuirass, pauldrons, greaves, boots, gauntlets,
bracers) and clothing (pants, shoes, shirt, belt, robe, gloves, skirt, ring, amulet). Typing searches the lines,
letters and digits only ("longblade2h", "glass", "heavy boots"); Up/Down, Page Up/Down, Enter and the mouse choose.

Choosing a row gives one of it when the player has none (a test grant, saved and loaded like any other) and equips
or wears it by the inventory window's own rules (a two-handed weapon takes the shield off, a weapon only when its
hand is free to change; arrows and bolts the ammunition slot). A row marked "carry only" is given but not equipped:
what this engine does not equip yet (enchanted pieces). There is no limit on the kinds of item;
a grant is refused only when memory says no, and the console says so.

The rows come from the item catalogue (`inventory/items.awi`), read once when the box opens (a debug command, never in
play) and freed when it closes: nothing is kept while it is shut. The console says how many rows it read, the bytes
the box held and how long the read took. Tests: `tests/aga_weapon_kit_test.c` (which box, the order, the line).

### Every item the hands can hold (the holdable index)

The image step writes `inventory/holdable.txt` beside the item catalogue (`tools/holdable_items.py`, from the same
records of Morrowind, Tribunal and Bloodmoon; never written by hand): one line per item the player can hold in the
hands, with its game name, its id, its kind, its hand or hands and its action. By the original's rules (as OpenMW
0.51 reads them): a weapon in the right hand, both hands for a two-handed weapon, a bow or a crossbow (arrows and bolts
are ammunition, not held); a shield or a carried light in the left hand; a lockpick or a probe in the right. The
action is the original's animation of its use: the weapon type's attack (`shortbladeonehand`, `weapononehand`,
`weapontwohand`, `bluntonehand`, `blunttwohand`, `weapontwowide`, `bowandarrow`, `crossbow`, `throwweapon`), `block`
for a shield, `pickprobe` for a lockpick or a probe, `none` for a light (it is carried). A last column says whether
the inventory equips it today. On the game data of v0.0.69 that was 632 items, 620 of them equipped (417 weapons, 51
shields, 152 lights); since v0.0.70 the 6 lockpicks and the 6 probes are held too. It is the list the item tester goes
through (`dbg cycleitems`, [ITEM_CYCLING.md](ITEM_CYCLING.md)); nothing reads it in play. The build receipt names its counts (`inventory-data.json` "holdable"). Tests:
`tests/test_holdable_items.py`.

### Any item, and gold (dbg give, dbg give money)

`dbg give` alone (also `dbg additem`) opens the same list box with every item of the game: its in-game name, and its
record id beside it in a dimmer colour, grouped by kind (weapons, armour, clothing, potions, ingredients, books,
lights, apparatus, the rest). Typing searches the name and the id. Enter or a click picks an item, then a second box
asks how many (1 to 1000); choosing the count gives them, a test grant saved and loaded like any other, with the
notice "N <item> added to your inventory." on screen and a line on the console. `dbg give ID [N]` gives N of one item
at once (1 to 99999, default 1). The rows are read from the item catalogue when the box opens and freed when it
closes (about 50 bytes a row while open; the console prints the bytes and the time), nothing while it is shut.

`dbg give money [N]` (also `dbg give coin`, `dbg give rich`) gives N gold, 1,000,000 when no number follows.

The gold limit is 999,999,999. The original and OpenMW 0.51 keep an item count as a signed 32-bit number, so
2,147,483,647 is the most either can hold; AmiWind adds a gain to the purse in 32-bit arithmetic, so a sale near
that number would wrap below zero. Nine digits leave over a thousand million of room for any single gain (a script
adds at most 65,535 at once). Every way gold comes in (a pick-up, a sale, a script, a loaded save, `dbg give`) keeps
to the limit: what would go past it is not added, and nothing is refused. The item list's count column shows counts
over 9,999 in four characters as OpenMW does: 10k, 1m, 999m.
Tests: `tests/aga_inventory_test.c` (the limit on add, set and load; the count column), `tests/aga_console_test.c`
(the routes).

### Soul gems without a fight (dbg soulgem, v0.0.73)

`dbg soulgem NAME [SOUL]` gives one soul gem as `dbg give` does, filled with the soul of the creature SOUL or empty
without it. NAME is petty, lesser, common, greater, grand, azura or the gem's record id; SOUL is a creature's record id
with a soul (mudcrab, scamp, "golden saint"). The soul goes into the gem as a script's AddSoulGem puts it, and the
filled gem is saved and loaded like one filled by a trap, so a test can recharge or enchant from it at once. A name
that is no soul gem, a creature without a soul (a person included) or one the game does not have gives nothing and
says why. `dbg soulgem list` lists the soul gems carried (how many, how many with a soul, how many empty) and every
soul held with its creature, its size and the gem's value with it. `dbg soulgem` alone prints the soul traps, uses
and recharges so far. Nothing plays and nothing is kept in memory for it until it is typed.
Tests: `tests/aga_soulgem_glue_test.c` (the gem, the soul, the list, the refusals), `tests/aga_console_test.c` (the
routes).

## Carry weight

The original's encumbrance, by the OpenMW 0.51 rules (`mwclass/actor.cpp` getEncumbrance, `mwclass/npc.cpp`
getCapacity, `mwworld/class.cpp` getNormalizedEncumbrance), with the game settings from the user's own master file:

- the load is the carried items' weights times their counts, plus Burden, less Feather (Burden does not count in god
  mode), never below 0; the capacity is Strength (with its changes) times fEncumbranceStrMult (5);
- the inventory window shows it as the original does: a blue bar above the character picture with "load/capacity",
  the load rounded up (the numbers are legible and placed as in the original since v0.0.61-dev3);
- the movement rules use it ([PLAYER_MOVEMENT.md](PLAYER_MOVEMENT.md)): walking, running, swimming and levitating
  slow by fEncumberedMoveEffect (0.3) times the load over the capacity, the jump by fJumpEncumbranceBase +
  fJumpEncumbranceMultiplier times what is left, the running and sneaking fatigue rises with the load; over the
  capacity the player cannot move or jump, and trying shows the game's own line, "You are over-encumbered.", again
  every 2 seconds while he keeps trying;
- the original shows no burden on the HUD, so AmiWind does not either.

The load is a running total kept by the item table: every count change adds or takes away its weight, and the total
is summed again exactly when a place loads (from the records the load reads anyway). Nothing is summed per frame.
Burden and Feather come from the spell effects, which set them with `AW_EncumbranceSetEffects` (aw_move.h). Register:
[ENCUMBRANCE-INCOMPLETE-61](bugs/ENCUMBRANCE-INCOMPLETE-61.md).

For testing, `dbg noburden` (also `dbg unburdened`, `dbg noweight`) turns on a mode with no burden at all: while it is
on, the load (with Burden and Feather) counts as 0 in every rule, so nothing slows the walk, run, swim or jump, the
fatigue costs and the rest are those of an empty pack, and the player is never over-encumbered. The burden bar then
shows the real load over 999999: the bar's text field holds 28 characters for "load/capacity", and six nines leave
the load as many. The same command turns it off again (or `on`/`off`); a message says which. It is not saved and a
New Game turns it off. The original's real capacity is Strength times fEncumbranceStrMult (5): 500 at Strength 100,
more with Fortify Strength. Tests: `tests/aga_move_rules_test.c`, `tests/aga_move_test.c`.

## Armour rating

Under the character picture the window shows "Armor: N", as the original does (OpenMW 0.51
`mwgui/inventorywindow.cpp` updateArmorRating, the line under the picture in `openmw_inventory_window.layout`). N is the
whole number of the player's armour rating (`mwclass/npc.cpp` getArmorRating): the cuirass counts 0.3, the shield,
helmet, greaves, boots and each pauldron 0.1, each gauntlet or bracer 0.05; a worn piece rates its armour times its
class's skill over iBaseArmorSkill (its own armour when it weighs nothing) times its condition, an empty slot the
unarmored rating (fUnarmoredBase1 and fUnarmoredBase2 by the Unarmored skill); an active Shield effect adds its
magnitude. It is the same rating the blows landing on the player are reduced by (the combat sheet, `aw_inventory.c`),
worked out when the window opens and after each action in it, not every frame (it reads the worn pieces' records).
The line uses the burden bar's small font with its shadow; the picture is 150 pixels high to leave room for it.
Register: INVENTORY-NO-ARMOR-RATING-61 ([BUGS.md](BUGS.md)). Tests: `tests/aga_inventory_ui_test.c`,
`tests/aga_combat_test.c`.

## World models

Every item the catalogue holds has its own world model when it lies on the
ground. The build stage `item-models` (`tools/prepare_item_models.py`) converts
each distinct original mesh once, on every core, into one alias model under
`progs/items/`, and writes the table `progs/items/models.awt` (the mesh path and
its model, one line each). Every item naming the same mesh shares that one file;
the same table draws the items the game data places in rooms and outdoors (v0.0.59-dev4), which can be aimed at and
taken. Each model's skin is cut to
the part its texture coordinates reach, which takes the set from about 124 MB to
about 48 MB (880 models). Nothing of it is resident: the engine loads a model
from disk only when an item is dropped. Each mesh's result is cached on its own,
so a later build converts only what changed.

`tools/item_census.py` checks this per kind of item (weapons, armour, clothing,
potions, ingredients, books, misc items, gold, keys, carried lights, apparatus,
lockpicks, probes, repair tools): how many item records the game data holds, how
many have a catalogue row, a picture and a world model in the table, and, with
`--id1`, how many an image carries and draws. It exits with a failure when a
kind has items missing from the catalogue, a mesh without a model, or no model or
picture at all; `tests/test_item_census.py` keeps the rule. The spell-effect
pseudo weapons are not items. Measured on the game data of 1 November 2026: all
2,910 item records are catalogued and every one names a model that the table
holds; two records name no picture. A build made before the model table
converted only ten models.

The catalogue also holds apparatus, lockpicks, probes, repair tools (weight,
value, and the apparatus type; a tool's kind, uses and quality) and every light that can be carried (weight,
value, burn time, radius and colour; equipped in the left hand like the torch).

### Lockpicks, probes and the Open spell (v0.0.70)

A lockpick or a probe is equipped in the right hand, as in the original. With the weapon stance up (F), the attack on a locked
door (a hinged one or a door to another place) or a locked container under the crosshair tries to pick it, by the
original's rule ([GAME_FORMULAS.md](GAME_FORMULAS.md) "Lockpicking"): the chance from Security, Agility, Luck, the
pick's quality, the fatigue term and the lock's level; the game's own lines (`Lock pick success!`, `Lock pick
failed.`, `Lock too complex.`) and sounds at the lock; one use spent either way, and the pick gone with its last use.
A picked lock stays open, in saved games too, and Security is trained. An unlocked lock is not tried. While a pick is
held the attack strikes nobody. Picking an owned lock is trespassing, a crime when a witness sees it. The information
box shows a tool's uses left and its quality. A locked container's use plays the game's locked chest sound.

Since v0.0.75 the action line under a locked or trapped door or container names the key first, as every other prompt:
`E: Open`, `E: Unlock` while the player carries its key, the attack key's `Pick lock` with a lockpick readied on a
locked one and `Disarm trap` with a probe readied on a trapped one (readied: in the right hand with the weapon stance
up; the use and attack keys named as bound in Options > Controls, `E` and `Mouse1` by default); the status line under it says `Locked, level 50`
or `Trapped`. An AmiWind adaptation (the original only plays its locked sound): the use key on a lock it does not open
(no key) readies a lockpick when one is carried, equipped in the right hand with the weapon stance up; with several
kinds carried a short list opens to choose one, the best quality first; with none it says `You don't have a lockpick.`
(AmiWind's words: the game has no line for it). A lockpick already in the hand is only raised. Readying one from the
inventory, the original's way, works as before. A trapped lock that is not locked opens and springs its trap on the use
key as before, so the use key never readies a probe: a probe is readied from the inventory. `dbg door security`
counts these refused uses and what came of them.

A probe works the same way on a trapped door or container ([GAME_FORMULAS.md](GAME_FORMULAS.md) "Disarming a trap"):
the chance from Security, Agility, Luck, the probe's quality and the fatigue term; `Trap disarmed!` and the disarm
sound, or `Disarm trap failed.`; one use spent either way. A disarmed trap stays disarmed in saved games. A trap that
springs on the one who opens the object plays the game's trap sound, and the key that opens its lock disarms it with the
disarm sound. A trapped container's focus box says Trapped, and in the AmiWind name-label style its status line under
the action says "(Trapped)" (with the lock, "(Locked, level 50, trapped)"; v0.0.75). Probing an owned trapped object
is trespassing.

A Touch spell, scroll or item with Open or Lock, cast with no one in reach, works on the door or container under the
crosshair: Open unlocks a lock of its magnitude or lower, Lock locks one to its magnitude. A Target Open or Lock spell's
bolt works on the first door or container it reaches along the view, with the same rules (an actor nearer along the line
takes the bolt first).

The tools' numbers are in the catalogue row (`tools/prepare_security.py`: the kind, the uses, the quality), the lines,
sounds and settings in `security/settings.txt`, the door owners in the door table (`id1/hinged-doors.txt` O rows). In
the console: `dbg door security` (the lock under the crosshair, its level, trap and owner, the tool in hand, its uses
and the chance now) and `dbg door pick` (the attack's attempt on it, with the pick or the probe). Since v0.0.73 the
readied tool is drawn in the right hand with its own model, in first and third person, and the hands play the
original's `pickprobe` group (its draw, its use at the attack, its put-away), with the tool's own up and down sounds as
it is readied and put away; before, it was drawn as the empty hand playing the punch ([THIRD_PERSON.md](THIRD_PERSON.md)
"A lockpick or probe in the hand", PICKPROBE-DRAWN-EMPTY-HAND-70). Since v0.0.75 the tool's model is at least one game
unit across both ways, so a lockpick (0.34 by 0.19 units across as made) shows in the hand as a probe does
(`tests/test_held_blade_thickness.py`). Tests: `tests/test_security.py`
(`tests/aga_security_test.c`, `tests/aga_security_glue_test.c`), `tests/test_hand_models_native.py`.

### Repair with a hammer or tongs (v0.0.70)

A repair tool (an armorer's hammer or repair tongs) is used from the inventory (`E/Enter use to repair items`, or a
double-click): the inventory closes and the repair window opens with the game's Item Repair Up sound, in the list box
AmiWind's own lists use, with the tool, its uses left and its quality in its title and a row for every weapon and armour
piece below its full condition, with its condition now and its full one (a worn piece of a kind carried twice or more is
its own row, marked worn). The condition is in whole points, read as the item's information shows them (since v0.0.73;
before, the list cut the stored share, so a piece at 1800 of 2000 could read 1799 and a success built on that value lost
its point; the merchant's Repair service reads the same rows). Choosing a row (a click or Enter) is one try, by the original's rule
([GAME_FORMULAS.md](GAME_FORMULAS.md) "Repair with a tool"): one use spent first; the chance from Strength, Luck, Armorer
and the fatigue term; a success adds points from the tool's quality and the roll, up to the full condition, with the
game's `Your repair succeeded!` and Repair sound, and trains Armorer; else `Your repair failed!` and the Repair Fail
sound. The window stays open (since v0.0.73; before, it closed and opened again a frame later, so a quick second click
fell on the world): its rows, title and line are written again after every try, a mended piece at full condition
leaves the rows, and each click is one more try. With a tool's last use that copy is gone (`The <tool> has been used
up.`) and the next copy of the same tool is taken (Item Repair Up); with no copy left the window closes.

The line under the rows (AmiWind's, since v0.0.73; the original's window shows none) says what decides the next try:
`Armorer 30 Str 50 Luck 40 Fatigue 100%   chance 49%, up to 216`: the three values, the fatigue as a share of its
maximum, the chance as the share of the rolls 0 to 99 at or below it (48.75 there: the rolls 0 to 48 succeed), and the
most one success restores (the points of the highest roll that succeeds, before the item's full condition caps them).
It fits the small console font; the large one cuts it, as it cuts the title.

The tool's uses and every repaired condition are kept in saved games. The merchant's Repair service lists the same
rows. In the console: `dbg repair "<tool id>"` (`aw_inventory repair`) opens the window of that tool; `dbg repair` alone
prints the open window's title and line, and every try prints its roll, chance, result, the condition now and the uses
left. `dbg condition` alone prints every worn piece's condition (now and full), `dbg condition <slot / "item id">` that
piece's; for tests, `dbg condition <slot / "item id"> <percent>` sets the condition of the piece worn in a slot (helmet,
cuirass, greaves, lpauldron, rpauldron, lgauntlet, rgauntlet, boots, weapon, shield) or of the carried copies of an
item, and nothing else (for a worn and a carried copy of one kind, the slot first).
Tests: `tests/test_security.py` (the rule in `tests/aga_security_test.c`, the window, its tries and its sounds in
`tests/aga_security_glue_test.c`), `tests/test_inventory_actions.py` (a repair tool's action is Use),
`tests/aga_inventory_ui_test.c` (the tools' action words), `tests/aga_ui_layout_test.c` (the information box's button
carries the whole words), `tests/aga_inventory_test.c` (whole points read back from the stored share).

A held candle, candlestick or lantern is drawn as itself (HELD-LIGHT-OWN-MODEL-61): its own item model on the left
hand, in first and third person, with the flames its placed copy has (a three-candle holder keeps its three; the
paper lantern has none), and its light reaches the torch's distance scaled by its record's radius against the
torch's 256, never further (a candle of radius 128 lights half as far; the lanterns and the three-candle holders,
radius 256, as far as the torch). It flickers only when its record says so. In first person the arms from parts hold
it in the original's torch pose (the first-person table's light stance); in third person the assembled body's left
arm takes the same pose. The torch itself is drawn and lit as before. Beside the light's item model the image holds
one small file (`progs/items/m<hex>.hld`, `tools/held_lights.py`: the place on the hand and the flame points), read
once when the light is equipped; catalogue byte 511 holds the record's flicker and fire flags. Not yet: the light's
colour (the dynamic light is one shade), the Bloodmoon and Tribunal lights (the catalogue reads Morrowind's records),
and the light in the inventory picture.

Since v0.0.73 the light the player holds burns down, by the original's rule (TORCH-FUEL-29; OpenMW 0.53
`updateEquippedLight`): its record's burn time (a torch 210 seconds, the glass lantern 150) is counted while it is lit
in the left hand and the game runs, never while paused, in a window or the console, or while waiting or resting; a
light put out with V or put away does not burn. At zero one copy is taken from the inventory and the left hand is
empty (no other copy is taken up); the other copies keep their full time. A record time of -1 never runs out (the
debug torch). A record time of 0 is a light that is already burnt out (Morrowind's Burned out Torch
`light_com_torch_burnedout_01`, a Silver Candlestick `light_com_candle_03` and the Bamboo Candlestick
`light_de_candle_ivory_dead`): held, it goes out at once (LIGHT-TIME-ZERO-BURNT-OUT-73; until then the catalogue wrote
every time below 1 as -1, so such a light never ran out). The time left is the held copy's condition share of its record's time: its own copy when more are
carried, so it is kept when the light is taken off and held again, dropped and picked up, saved and loaded. People's
carried lights do not burn. `aw_inventory worn` prints `held light: N s of T s left, burning` (or `not burning`, or
`never runs out`). Tests: `tests/aga_inventory_test.c` (the rule), `tests/test_torch_fuel.py` (where it runs and
where it does not).

A lit light held in the hand goes out when the player swims, as in the original (PLAYER-LIGHT-WATER-NOT-OUT-73; OpenMW
0.53 `updateEquippedLight`): once a second the game looks whether the player is in the water by the same test as the
people who carry lights (deep enough to swim, or the chest under the surface); then the held copy leaves the inventory
and the left hand is empty, whatever time it had left, a light that never runs out included. A light put out with V or
put away is not touched. The console says `<light> went out in the water.` Not yet: the original's "torch out" sound
(PLAYER-LIGHT-WATER-SOUND-73).

## Item pictures, slots and the house button style

Every item that has an icon in the game data shows it in the container window, as in the inventory window (before,
clothing, armour, books, scrolls and potions showed only their names in the container: its pictures were made for
the HUD's weapons alone). The builder makes a 32 x 32 picture of each item with an icon ("big:" in the icon table, black
behind it, the magic backdrop when enchanted) beside the 16 x 16 inventory one; a build that has only the inventory
pictures shows those at twice the size. A slot takes the largest whole-number scale that fits and centres the picture
with the same margin on both sides, and one function draws it for the inventory, container and barter windows. The
slots are black. Only an item whose record names no icon at all shows its name as text.

The house style of a small button or box (decided by the maintainer, 7 November 2026, for every later UI fix): a black
face inside a 1 pixel line in the frame's muted gold, the text centred in the whole inside (a 56 x 14 button gives its
text 54 x 12), and the line in the bright gold while the button is hovered or selected. It is one helper, `AW_UIButton`
(`AW_UIThinBox` for a box without text), used for Take All, Close, OK, Cancel and the class window's buttons. The
skin frame (4 pixel edges) stays for windows. Since v0.0.67 buttons are drawn in the skin frame by default
(`aw_ui_button_frame` 1; 0 is the thin line), which leaves a button 8 rows less inside; the loot window's buttons are 24
rows high since v0.0.76 for that reason (see [the container strip](#the-container-strip)).

Taking an item from a container: the original and OpenMW 0.51 show no text, only the item's own sound. In the AmiWind
name-label style (the default) a short line confirms it, "Took Iron Sparksword", "Took Gold x 8", "Took 5 items from
Tarhiel" for Take All, with "(stolen)" from an owned container; the Morrowind style shows no line.

## The container strip

Placed containers (baskets, crates, barrels, chests, urns, sacks, cupboards,
desks, closets, the corpse and mummy containers and the rest) can be opened. Aim
at one within the activation distance: its name shows below the view (the framed
box over the view only in the Morrowind name-label style, see
[Dialogue and wait](DIALOGUE_AND_WAIT.md#name-labels-amiwind-or-morrowind)) and the line under
the view reads "E: Open", in red when it belongs to someone (opening is free, taking
from it is theft; until v0.0.67 the line read "E: Steal" there), and the strip's key
line then reads "E: Steal" in red. A container belongs to someone when its placement
names an owner or a faction (in the game data: 9,698 owned and 601 faction-owned of
42,044 placed containers, 25,695 of them flora; the outdoor crates, barrels and chests
of Seyda Neen belong to no one). As in the original, a faction's members of the
rank the placement asks (or higher) take from it freely, and a placement whose
global variable is set (a rented room) belongs to no one: the line is then not red,
nothing taken is marked stolen and picking its lock is no trespass (the rank and the
global are in the focus table's owner list and the area records, since v0.0.75;
before, any member took freely and no global was read). A locked container reads
"Locked", its box shows "Lock Level: N" as the original's tooltip does, and E does
not open it; the lock level comes from the placement in the game data, and a
script's Lock or Unlock on the world change list overrides it. A container that
names a key is locked even at lock level 0, as in the original (since v0.0.75), and
its box then shows no level. Organic containers (flora) are not
opened: E picks them as before. A container is aimed at by its box: in a room the
placement box the room draws; outdoors the container model's measured box, which
the builder writes into its row (from v0.0.66; before, the containers outdoors
could not be aimed at). The world-wide numbers are in [CONTAINERS.md](CONTAINERS.md).

E opens the strip: a box along the bottom of the screen, up to the view, with a
title row (the container's name, red when owned; the Inventory side; the buttons:
on a body Dispose of Corpse, then Take All and Close), one row of cells with each
item's picture and count, the selected item's name, and the keys.

The buttons stand together at the title row's right end, as the original's window
has Dispose of Corpse, Take All and Close in one row (since v0.0.76;
[LOOT-WINDOW-LAYOUT-60](bugs/LOOT-WINDOW-LAYOUT-60.md)). Each is the house button,
24 rows high as the original's buttons are, its label centred inside the frame with
room above and below it, at least 56 pixels wide and wider for a longer label, 4
pixels apart. When the row would reach the side names (a body's three buttons on
the default 320 x 200 screen) the buttons have the title row to themselves and the
side names stand in a row under it, so the strip is that row higher; a container's
Take All and Close stay beside the names. Before, the buttons were 14 rows high,
which inside the regular frame left the labels on the buttons' bottom edge.

The second side name, Inventory, stands at one place behind a short name and right
after a long one, always with room between the two (since v0.0.79). Before, it stood
at that place whatever the name's length, so a longer one ran into it: the Mages'
Guild Supply Chest, and nine more of the game's containers. When the two names then
reach the buttons, they have the row under the buttons, as a body's do. A name too
long even for that row ends in three dots; no name in the game is. A click on a name
shows its side wherever it stands.

| Key | In the strip |
|---|---|
| A / D, Left / Right | select the previous / next item (Page Up / Down: a row of cells) |
| Enter | take (on the Inventory side: put in) the selected item; a stack asks how many first |
| E | take one (on the Inventory side: put one in) |
| Q | take (or put) the whole stack |
| T | take everything |
| X | on a body: Dispose of Corpse |
| Tab, W / S, Up / Down, 1 / 2 | the container side or the Inventory side |
| Esc | close |

The mouse: a cell selects its item, and the selected cell again takes (or puts) it,
asking how many first for a stack; Ctrl with that click takes one, Shift the whole
stack, without asking; the title row's side names, Take All and Close are buttons.

A stack asks how many, as the original's count dialog does (since v0.0.76;
LOOT-STACK-TAKEN-ONE-BY-ONE-76): Enter or the click over a stack of more than one
opens the count box the inventory and the Barter window use, with the game's "Take"
over the thing's name, the number starting at the whole stack. The arrows, Page Up /
Down, Home, End, a typed number and the slider set it; OK or Enter moves that many,
Cancel or Esc nothing. It works both ways: a take from the container or body, a put
from the Inventory side. One thing moves at once, and a bound item is refused before
any box opens. While the box is up it has every key and click; closing the strip
closes it. Before, Enter and the click moved one thing, so a stack of arrows or
coins was taken one by one or all at once with Q.

A dead person's or creature's strip has the original's Dispose of Corpse button
beside Take All and Close, and the key line names its key, X
(since v0.0.76; [CORPSE-DISPOSE-MISSING-65](bugs/CORPSE-DISPOSE-MISSING-65.md)). The
button or the key takes everything the body holds as Take All does, closes the strip
and removes the body for good: the actor stays dead (its death, the death counts and
anything a quest asks about it are unchanged), no body is laid down there again, and
saves keep it gone. A body whose record is flagged Persistent must stay: its strip
shows no button, and the key shows the game's refusal line, as in the original (the
original shows no button there). As OpenMW does with a disposed body, a
Respawn-flagged person or creature comes back the original's corpse clear delay after
its death, and a levelled creature's place rolls again at the next visit (see
[the save plan](SAVEGAME_PLAN.md)). If the player cannot carry everything the body
holds, the take's refusal is shown and the body stays. The button's word and the
refusal are the game's own texts from the image, with plain English where an image
has none. The actor table's status line (`chim actors`) counts the bodies disposed of
and the Persistent ones kept. Before, the strip had no such button and a body stayed
until the clear delay (and a Respawn-flagged one's never cleared).

Taking from an owned
container marks the items stolen from its owner (the world change list's stolen
pairs). Every take and put is a container delta on the world change list, so the
contents stay changed across maps and in saves. The console's `aw_placed container`
shows the aimed or nearest container's contents and lock; `aw_placed container open`
opens its strip as E would; `aw_placed container take ID [N]` and `put ID [N]` move
items the same way.

The strip is assembled when it opens and freed when it closes: nothing of it is
resident while it is closed, and it adds no console command or variable. The
container's contents and owner are read from the image's focus table once, when
the strip opens, and kept until it closes, so a take or a put reads nothing from
the disk again (CONTAINER-STRIP-TAKE-STALL-59); a take or put that still holds the
frame for 100 ms or more says so in the console. While the strip is open the
whole screen is copied out only for two frames after a change (a key, the mouse,
a take or a put), otherwise only the view (CONTAINER-STRIP-REDRAW-COST-59). E and
`aw_placed container REF open` open the strip the same way. The strip belongs to the
place it opened in: a new map or a teleport (the player more than 64 map units from
where it opened) closes it at the next frame, as OpenMW closes its container window
when the container is no longer available; it stayed open through a teleport and a
take then changed the first container (CONTAINER-WINDOW-SURVIVES-PLACE-CHANGE-67).
The game's state file for test sessions reads `screen container` while it is open.
For in-game checks, `aw_placed container REF aim` (noclip on) puts the eye 24 map
units from the container's point (the centre of its box) on a side with a clear line
to it, looks at it, and asks the use test with that view: it says `Aimed at` only
when the use takes that container, else which row it takes instead
(DBG-CONTAINER-AIM-OUT-OF-REACH-67). The line counts as clear when it reaches the
container's own box (a crate's own collision stops it about 10 units before its
centre), and a side is taken only when the use test from there takes that container,
so a crate stacked between others is aimed from the side where it is in front; when
no side does, it says so and names what the use takes from the player's side
(DBG-CONTAINER-AIM-NO-SPOT-59, DBG-CONTAINER-AIM-STALE-ROW-75). Bodies of dead people
and creatures open in the same strip ("E: Search"; v0.0.60; `aw_placed body` in the
console opens the nearest). Since v0.0.71-dev1 a body's strip lists the dead actor's own
record: what its game data gave it and every change made while it lived (a script's
or a conversation's AddItem and RemoveItem, a sale, Companion Share), and a take or a
put changes that record instead of the world change list, so a script's GetItemCount
on the dead actor reads the same. Taking from a body is never theft, and the record's
barter gold is not on the body, as in the original. Before, the strip showed the
body's game-data list with its own takes and puts kept apart, so a hired mercenary's
contract gold was missing
([BODY-SEARCH-NOT-ACTOR-RECORD-70](bugs/BODY-SEARCH-NOT-ACTOR-RECORD-70.md); the rule
and old saves: [the actor record](ACTOR_STATE.md#a-bodys-things)). With hundreds of kinds
carried the strip still opens fast: its rows are named in one pass over the item table
instead of one file search per kind, so with 415 kinds carried a body's strip opens in
82 ms (it took 10.3 s before) and in 65 ms again after Take All
([CONTAINER-STRIP-OPEN-MANY-KINDS-61](bugs/CONTAINER-STRIP-OPEN-MANY-KINDS-61.md)). Tests:
`tests/aga_container_strip_test.c` (the rows, the buttons' row and the side names),
`tests/aga_container_strip_open_test.c` (the real strip opened both ways; its stack
and dispose parts, the buttons drawn where the layout puts them),
`tests/aga_ui_clearance_test.c` (each button's label measured inside its frame),
`tests/test_loot_window.py` (the count box over the strip, Dispose of Corpse, long names),
the actors' `dispose` part of `tests/aga_actors_test.c` (dead and gone for good,
through a save) and `tests/test_focus_box.py`; in game:
`tests/sessions/container_strip_both_opens.txt` and the macros
`tests/macros/mechanics/death-corpses/dispose_corpse_gold_carrier.awdbg`,
`tests/macros/mechanics/death-corpses/loot_window_buttons.session` (stills of a
body's and a container's window) and
`tests/macros/mechanics/inventory/loot_stack_count_box.awdbg`.

### Where container data comes from (AREA-TABLES-59)

The builder writes one small binary table per room and per exterior cell into
one pack, `id1/areas.awa` (`tools/prepare_area_tables.py`): the area's placed
rows, its containers (contents, owner, lock level, trap and refill flags), the
owners it names, the catalogue records of every item its containers hold, its
placed items and its keys, and those items' strip pictures. The pack's index sits
at its head and stays in memory, so an area costs one seek and one read; it is
loaded with its room, or outdoors with the player's cell and its eight
neighbours. Opening a container, a take or a put, the strip's names and
pictures, a placed item's take and its owner then read only memory. Areas the
player has left stay in a small cache (16 areas, at most 256 KiB) and come back
without a read; the cache is emptied first when memory is short. A lookup
outside the loaded areas (an item carried from elsewhere, a container a script
names) goes through a small directory held in memory (8 bytes per item) to the
one area that has it, never through the island-wide files. When the pack is
missing the engine searches `focus.awf` and `inventory/items.awi` as before and
counts each such search; `aw_placed areas` shows the loaded areas, their bytes
and load times, the cache and that count. Tests: `tests/aga_area_tables_test.c`.

Outdoors the next cells are read before the player reaches them
([CHIM-CROSSING-SLUGGISH-43](bugs/CHIM-CROSSING-SLUGGISH-43.md)). Within a quarter
cell (2,048 game units) of a border, the read-ahead reads the area tables of the
cells a crossing there would join (3 at an edge, 7 near a corner) into the cache
of areas, and their placed-item rows into a small cache of their own (16 cells,
at most 16 KiB): one read a frame, more only while the frame's reading stays
under 20 ms. The crossing then takes everything from memory. What is small stays
in memory: the placed list's exterior keys (12 bytes a key, about 1 KB) and the
region names (about 11 KB), each read once. The carried items' records are not
read again at a crossing when every carried item is already weighed, and a
carried item's picture that no cell in memory has is read by the read-ahead in
the next frame, never in the crossing's frame. In the pack the exterior cells'
tables come first and the rooms' last, so a cell's read seeks less far into the
file. `aw_placed areas ahead 0` turns the read-ahead off (the method before, for
a comparison in one session; not saved), `aw_placed areas ahead 1` turns it back
on; `aw_placed areas` shows what it read. Tests: `tests/aga_corner_read_test.c`.

## Debug torch (test only)

Since v0.0.65 no torch is given at the census office: the switch `aw_debug_torch` in `config/game.cfg` is 0, as in
the original game (the maintainer's decision of 12 November 2026). `dbg torch` still gives one for tests. From
17 October 2026 to v0.0.65-rc4 the player left the census office with a torch that never burns out, the maintainer's
request while AmiWind was a preview, so a tester got a torch to use. The rest of this section describes that torch.

- **What it is:** one catalogue row, `aw_debug_torch`, named "Debug torch (test only)", made by
  `tools/prepare_inventory.py` from the original torch (the LIGH record `torch`: its model, icon, weight, value,
  light radius and colour). Its burn time is -1, the value OpenMW treats as a light that never runs out
  (`apps/openmw/mwmechanics/actors.cpp`); the original record's own time (210 seconds) stays in the build report.
  When it was made no other light was an inventory item and nothing burnt down; since v0.0.73 every other held
  light burns down by its record's time (see the held lights above), and this one still never runs out.
- **When:** once, when the player goes through the census office's exit door to the courtyard (the point where
  the opening hands over control). A saved mark (`amiwind:debug_torch:granted`) keeps it from being given again:
  not on a reload, not when leaving the office again, not after it was dropped. A quick-start character
  (the New Game screen of a `--skip-census` build) skips the office and gets no torch.
- **Use:** Equip in the inventory puts it in the left hand and lights the carried torch (raise hands with F to
  see it); unequip puts it out. V still toggles the carried torch as before.
- **The switch:** `aw_debug_torch 1` in the game config the builder writes (`config/game.cfg`, staged as
  `default-game.cfg`), on for every build until the final game, which sets it to 0. It is not a saved setting,
  so the image decides. The build receipt says it (`build.json` "debug_torch") and the image step prints
  `[debug torch] ON`.
- **Tests:** `tests/aga_inventory_test.c` (given once, never when off or when the inventory is full, unlimited
  burn time, an ordinary light counts down), `tests/aga_inventory_metadata_test.c` (the catalogue row),
  `tests/test_inventory_assets.py` (the row from the original record), `tests/test_debug_torch.py` (the switch,
  the receipt, the census exit, the lit torch).

## Appearance and implementation boundary

The preview uses the same race/sex alias body as gameplay, with real per-frame
weapon/shield attachments and a shared depth buffer. It fits body and held
models inside the left panel without changing the world camera. Player tags
reuse the existing AW_Items format, bone conversion and pose transform, keeping
the body's selected frames unchanged. This adds no animation frame reduction.

The selected dev1 normal-body set contains nineteen current bodies and a retained
122-frame Argonian male/layout with matching 122-row item tags. The latter
preserves hit/death/jump sampling but its legacy held-block sample is about
67 ms early; native held/release and movement are scoped observations, while
closer pose, anatomy/quality, jump/death and complete acceptance remain open.
This exception must not be labelled twenty new exact-hit bodies. See
[body fitting](bugs/BUILD-PLAYER-BODY-BUDGET-FALLBACK-39.md).

The existing gameplay body still bakes the default head/hair and starter outfit.
Selected full-body head/hair and arbitrary clothing/armour composition remain
required work in the [equipment roadmap](CHARACTER_EQUIPMENT_ROADMAP.md).
Unsupported worn clothing cannot be removed through this modal while its baked
appearance would remain unchanged. Carried-light inventory ownership, arbitrary
item resource conversion, scripted equip/drop events and quantity dialogs
remain incomplete (containers and bodies: see the container strip above; enchanted items:
[MAGIC_EFFECTS.md](MAGIC_EFFECTS.md)). Missing models, tags or metadata disable the
corresponding action instead of substituting unrelated values or appearance.

The converter writes a bounded, sorted AWI2 catalogue and selected original
model/icon resources into the private game image. The runtime searches rows on
disk rather than retaining the whole catalogue. UI rows, icons and preview depth
are allocated on open and released on close. Equipment/drop state uses a new
optional AWS4 feature section; older save payloads remain readable. Older readers
reject that new feature instead of silently discarding inventory.

## Next inventory pass: v0.0.40-dev2, 14 October 2026

The unreleased source now reserves inset status/control rows and uses the
literal "Inventory" heading, with unchanged preview and glyph/icon sizes.
Executable layout/action and map/journal checks pass; native visual comparison
remains pending. The original inset plaque, artwork and dedicated pose below
remain planned. Delivered dev1 does not contain this follow-up.

Plan compact lookup tables for all original item identities, properties and
effects, with explicit support states and bounded on-demand resources. Preserve
original typed effect, enchantment/charge, equip/use and save semantics; do not
substitute default values for unsupported records. Current basic AWI2 rows and
ten selected asset pairs are incomplete: actual picked Luminous Russula resolves
name/count/weight/value but has no converted icon/model or admitted action.
Keep authoritative carried IDs, counts, condition and equipped state reliable.
Quest logic must query actual AW_ITEM inventory, not a hot-swap list or the UI's
visible rows. A bounded hotbar/equipped asset cache may stay resident for fast
use; other descriptors, icons and models load on demand. Full-catalogue lookup
coverage does not require full-catalogue residency. This is a cache plan, not
an implemented optimization or measured speed/memory saving.

Original UI textures must be derived from the locally supplied owned game
during conversion and excluded from public source. The fixed right-hand corner
must mirror the left border pattern, with no movable-window or resize control.
Interim authored placeholders do not establish original artwork parity.

Require original golden title/tab frames and font, with no movable-window
top-right corner decoration in the full-screen modal. Add actual carried-weight/
capacity and Armor-rating readouts from game state, plus a mouse-operable
vertical scrollbar on the right and keyboard navigation. These readouts and
visual refinements remain planned. The dev2 scrollbar source follow-up below
has focused automated checks; native acceptance remains pending.

Add a persistent View option for item list versus icon grid, reusing the same
actual carried selection, category/filter/sort, equip/use/drop admission and
keyboard/mouse actions. Persisting a view must not duplicate inventory state
or change item ownership. This list/grid option remains planned follow-up.

Plan E or a double-click on the actual selected carried item to open its
context actions: equip/unequip, consume/use and read books or papers as the item
supports. Share the existing action admission and authoritative ownership state;
unsupported effects or reading paths must be labelled unavailable rather than
simulated. These expanded shortcuts/use/read actions are planned, not dev1
implementation.

Equipped items also require a thin golden outline. Dedicated original inventory
poses, the original inset black name plaque and camera parity remain planned;
none of these additions is implemented by this roadmap update.


The inventory heading is literal "Inventory"; the separate planned O stats
modal has the player-name header. Inventory-modal O keeps its existing sort
cycle; gameplay O is a planned rebindable action, not implemented here.

These are dev2 requirements; the scrollbar source progress is recorded below.
Dev1's implemented subset, delivery records and remaining verification gates
stay separate. No CHIM conversion, native or packaged coverage changes.
Track this work with [UI-INVENTORY-INTEGRATION-40](bugs/UI-INVENTORY-INTEGRATION-40.md)
and the [equipment roadmap](CHARACTER_EQUIPMENT_ROADMAP.md).

The inventory character must match the actual player: selected race, sex, head,
hair, clothing, armour and equipped items. Composition and visibility must follow
the original body-part and equipment rules. The existing race/sex alias, default
head/hair and baked starter outfit leave full appearance matching pending.
Convert the full original item-icon catalogue from the maintainer's game data and
track missing, held and unsupported icons per item. Dev1's ten selected test
models/icons do not establish full icon or item coverage.

Research and implement the original equip, unequip, use and drop behavior using
owned records, OpenMW source and matched original-game interaction. Preserve
ownership, quantities, condition, stack compatibility, scripts, active effects,
scene changes and save/load. Enchanted item use and constant effects require
actual effect handling and their original eligibility and timing. Dragging an
owned item onto the character must invoke the supported equip or use action
through the same ownership and state checks as context actions and keyboard
controls. Cancellation, invalid targets, ineligible items and failed actions
must retain the original ownership, quantity, condition and equipment. The
drag interaction must not claim an unsupported use or effect occurred.

Keep the black full-screen backdrop, paused world, original golden borders and
tall character panel. Place the literal "Inventory" title in the original inset black
plaque within the golden top border. The planned separate stats screen uses
the actual player name in its header. The latest maintainer reference still rejects
the preview posture; both plaque and original-posture refinements are planned,
not implemented here. Provide readable item-hover details at AGA resolution,
including a variant in the readable F10 console-font style. Hover interaction
remains pending.
Keep category selection and add value, weight and relevant item-stat sorting
and filtering. Existing category tabs and O's name/value/weight sort cycle are
a partial implementation; verify mouse and keyboard behavior and legibility
against the original interaction and the target display.

Minimize resident item memory with compact lookup tables (LUTs), meaning the
compact tables and indexes used to find an item's metadata and resources. Retain
stable original IDs and the data needed for ownership, actions and effects.
Use on-demand disk access for icons and other item assets, with a bounded cache
for visible items. The existing sorted on-disk catalogue is the starting point;
measure table/index sizes, decoder work and cache limits before choosing further
compression. Memory reduction must preserve item identity, rules and save data.

The delivered dev1 preview uses the live body frame/ordinary idle; a camera half-turn
does not reproduce OpenMW's dedicated inventoryhandtohand or inventory-plus-
weapon pose fixed at time zero. The latest maintainer finds the listing readable,
but dedicated posture and original-reference parity remain pending.

Use the original inventory-specific posture for the still preview. Evaluate
a higher-detail head or body only for this single-frame render, measuring peak
memory and latency. Cache by appearance/equipment/pose/view/palette revision:
a quick reopen may reuse matching pixels, while equip, unequip, drop or character
changes invalidate them. Compare a bounded RAM cache with an optional disk cache;
do not save or trust a stale portrait as authoritative character state. The cache
tracks current carried/equipped item state and condition; ordinary movement
is not an inventory-state change.

Compare the existing live body preview with a cached bitmap refreshed when the
appearance, pose or equipment changes. Record any additional invalidation needed
for view or palette changes. The bitmap is an option to measure, not an
implemented optimization or a promised saving. Measure open/closed allocations,
peak RAM, icon/asset residency, frame cost and disk-load latency at the reference
machine budget. Pausing does not itself release world memory. Release transient
panel/preview resources on close; unloading world dependencies requires a safe
restoration contract.

Add an explicit inventory preparation phase to the master builder, with its own
inputs, outputs, dependency hashes and completion/failure receipt. Measure build
elapsed time, peak memory and asset/table sizes while this work is developed;
keep runtime open/close, scrolling and preview costs in the same performance
record. Keep the inventory producer, runtime format/consumer, documentation,
release allowlist and exported public source synchronized in each reviewed
change. Public source contains conversion code and permitted metadata, while
original game icons and models remain user-supplied inputs/private outputs.
This phase and its performance monitoring are planned work.

Plan a MiniWind `--inventory-test` entry that loads a controlled scene with
explicit, tracked test items. This flag is proposed, not available through this
roadmap entry. Record the selected original IDs, types, quantities, initial
ownership/equipment and expected actions; keep diagnostic grants distinct from
normal earned inventory. Track each item's source, metadata, model/icon,
action/effect support, conversion, native verification and exact package
readback. Exercise appearance changes, drag cancellation, equip/use/drop,
pickup, capacity/condition refusal, scene re-entry and save/load without losing
or duplicating items. Retain original-versus-native comparison and separate
maintainer acceptance; a controlled test scene does not establish full-game support.

Inventory state must persist through panel close/reopen, scene changes and
save/load: carried counts, quest items such as the starting ring, equipment
and condition share the authoritative game-state records. Existing harvest
and ring transitions are integration controls, not a separate UI inventory.
The compact LUT/catalogue supplies names and rules, not a second ownership
database. Keep UI fields, framing and text rendering modular and reusable;
layout options must not duplicate item or gameplay state. Establish and
review the intended visual layout before selecting pre-baked low-cost UI
backgrounds; dynamic data and reusable controls remain separate.

For the planned configurable layout, expose inventory font and item-icon frame
preferences in the normal saved configuration, with bounded drawing for each
font size. Default icon framing may be removed after a readability comparison.
Keep controls reusable across AmiWind menus. These switches are planned; the
current candidate uses the small bounded font. Friendly item names are read
from original data during private conversion and resolved through the catalogue.

## Validation, 14 October 2026

Focused host checks cover atomic ownership/equipment/drop/pickup, condition and
save roundtrips, malformed/nonfinite equipment metadata, real UI input and
context actions, preview pixel bounds/depth, and existing map/journal/UI
regressions. Source-derived selected asset readback verifies ten item models and
icons plus twenty unchanged-body tag tables. The original inventory was
inspected in OpenMW 0.51, including actual ring slot state; this guides the
adapted full-screen layout.

Thirty-nine additional integration checks pass, including actual runtime
placement/capacity/no-loss cases and map model/entity reservations. Six affected
C units compile. These checks do not resolve full-game drop support.

The earlier complete suite and Amiga target passed, then native testing exposed
catalogue and layout failures. Later exact diagnostics verify selected names/icons,
actual sword/shield equip and scoped male-Nord modal pause/input; the later full
suite and Amiga/FPU target pass. Physical third-person shield hold/release is
observed for male Nord, with incoming block evidence separately scoped to the
previous female-Nord run. The subsequent exact target/FPU and full suite pass; native centre Guard
removal and live no-dice readout controls are observed. These scoped results
do not establish complete inventory or selected-body acceptance. Matched original comparison, complete appearance/clothing,
full-game drop placement, scene/save/load and target memory/performance remain
separate pending checks. This is a source
candidate, not a shipped or maintainer-accepted feature. No CHIM cell coverage changes
are claimed. [Current roadmap](ROADMAP_HISTORY.md#world-map-inventory-and-journal-todo-maintainer-request-1-october-2026)
and [blocking issue](bugs/COMBAT-BLOCKING-36.md) retain their pending gates.

### Inventory scrollbar source follow-up, 14 October 2026

The unreleased dev2 source adds the shared journal scrollbar to inventory
lists longer than six rows, reserving the right rail without shrinking the
character preview. Selected items stay visible and actual ownership remains
unchanged. Mouse arrows/rail/drag, release, focus loss, category changes,
keyboard navigation and close/reopen have focused executable coverage, along
with real equip targeting, empty/six/twelve-item lists and map/journal controls.
The actual shared UI-helper test also passes. The full suite and Amiga/FPU
build subsequently passed with the counts in the dedicated-pose section below.
Original/native visual comparison and packaging remain required. The ordinary
standing preview is still reported in dev1; dedicated inventory poses are now
converted but await native review. Original artwork remains unfinished.
No CHIM coverage changes.
[Inventory layout](bugs/UI-INVENTORY-LAYOUT-40.md).

## Dedicated pose source progress, 14 October 2026

The unreleased source selects dedicated original START poses for unarmed and
melee-equipped inventory bodies, with matching attachment tags and two-handed
left hiding. Six converter checks and the before/after runtime regression pass;
original human/female/beast keys and matrices resolve. Gameplay frame counts and
animation clocks are unchanged. All twenty race/sex companions have converted
with ten frames each; independent binary/tag readback passes (8,286,220 bytes).
The exact implementation passes the Amiga/FPU build and the full 4,086-test suite:
4,080 passes, three Windows-only skips and three tracked expected failures.
Matched native visuals remain pending. Torch-specific posture, full chosen head/hair
and changing worn body parts are unfinished; starting clothing is still used.
The optional modal alias is released on close. No measured target cost or
complete appearance/visual acceptance is claimed. CHIM coverage is unchanged.
[Inventory layout](bugs/UI-INVENTORY-LAYOUT-40.md).

## Inventory native checkpoint, 14 October 2026

The corrected candidate shows the dedicated male Nord unarmed, steel longsword
and steel shield preview through physical inventory controls and close/reopen.
The initial missing-model-allowance refusal is preserved in the report. Original
OpenMW appearance/equipment match is scoped; full appearance, torch, all-race
visuals and remaining UI work are still open. No new shipment or CHIM coverage.
[UI-INVENTORY-LAYOUT-40](bugs/UI-INVENTORY-LAYOUT-40.md).

## Icons and the HUD boxes, 17 October 2026

The image step's inventory conversion also imports the item icons, the hand-to-hand icon and the HUD box
and bar art into one lookup table (`gfx/icons.awl`, pictures in the pack `gfx/icons.awp`, each stored once by SHA-256) and
writes each item's enchantment type and maximum charge into the catalogue (bytes 496..511, zero in older
catalogues). It prints one line with the rows, pictures and anything held back. The HUD weapon and magic boxes
draw from it, and so do the inventory rows: every ownable item's original icon (UI-ICONS-INVENTORY-42). Details: [the HUD](HUD.md).

## Stats and Magic windows, 23 October 2026

**P** opens the original's Stats window (`aw_stats`) and **O** the Magic window (`aw_magicmenu`). Both use
the inventory's window: the same frame, the original title bar, the same fonts and colours, the same pause
and input handling. Escape, or the window's own key (P or O, or whatever key is bound to it), closes it.
Both keys can be changed in Options > Controls ([keymaps](KEYMAPS.md)).

The Stats window is titled with the character's name, as in the original. The left side shows the health,
magicka and fatigue bars with current and maximum, the level, race and class, the eight attributes and the
birthsign. The right side lists the 27 skills under Major Skills, Minor Skills and Misc Skills as the class
defines them; Up/Down, the wheel, Page Up/Down, Home/End or the scrollbar scroll it. Everything is read
from the character sheet every frame, so values change as they change in the game. An attribute
raised or lowered by a modifier shows in green. The layout follows the original window, read from OpenMW's
stats window for structure (`mwgui/statswindow.cpp` and its layout). Two differences: the birthsign
sits under the attributes instead of under the skills, and factions, reputation and bounty are not shown,
because the engine has no faction state yet.

The Magic window shows the original's headings, Powers, Spells and Magic Items. With casting in the build
(v0.0.61, [Magic effects: Casting](MAGIC_EFFECTS.md#casting-v0061)) it lists the spells and powers the player
knows and the spells he made: Up and Down (or W and S) move the cursor, Enter or a click selects the spell to cast,
the selected one is marked with a star, and the bottom line names it with its magicka cost and chance. Since v0.0.64
Magic Items lists every carried Cast Once scroll and Cast When Used item, as in the original: selecting one makes it
the thing the cast button uses, in place of a spell. A scroll is then cast once: its enchantment's effects land
without a success roll and the scroll is used up; a Cast When Used item pays its charge instead (the bottom line
shows how many scrolls are carried, or the item's charge). Without
casting it lists the character's race and birthsign spells by their names from the game data
(`character/spells.aws`, written by the image builder; powers under Powers, spells under Spells, abilities left
out) and says "(Not yet implemented)" at the bottom. An empty heading shows "None". Its title is "Magic"; the
original titles it with the selected spell. The race, birthsign and class spells are not yet on the player's record
([PLAYER-START-SPELLS-NOT-KNOWN-61](bugs/PLAYER-START-SPELLS-NOT-KNOWN-61.md)), so a new character lists only what
it bought or made.
