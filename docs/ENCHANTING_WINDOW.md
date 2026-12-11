# The Enchanting window

_Last updated with AmiWind v0.0.73-dev4 (11 December 2026)._

Enchanting an item has its own window, for an enchanter's service and for "Make an Enchanted Item" on a filled soul gem
alike. Before, the enchanting page was a list of text rows inside the conversation window. The window replaces only the
drawing and the input: the enchanting itself (the points, the cast cost, the price, the chance of the player's own
attempt, the gem spent, the item made) is the same code as before (`engine/aga/src/aw_dialwin.c`), and the rules and
formulas are those of [GAME_FORMULAS.md](GAME_FORMULAS.md) "Enchanting, alchemy, repair and soul gems".

The window is `engine/aga/src/aw_enchwin.c` (its drawing, its click test and its keys, no game state); the page fills its
view and carries out what the player chooses.

## The screens

The window fills the screen as the inventory window does: the same frame and title bar, the title in the game's font in
the bar's plaque, every other text in the console font. A picker or the effect editor takes the whole screen while it is
open; Esc goes back. Each screen has a name in the screen report (`dbg dialrows`, below).

| Screen | Report name | What it shows |
| --- | --- | --- |
| Enchanting | `enchanting` | the Name field; the Item and Soul slots, each with its picture and, beside it, the item's name or the gem and its soul (an empty slot: an empty frame and a grey hint); Enchantment (points used / the item's capacity), Cast Cost, Charge, and at an enchanter Price and Gold; the Effects list (each effect's icon, its line, its cost); the cast type, Add Effect, Create (Buy at an enchanter) and Cancel |
| Select Item | `enchant-item` | the things that can take an enchantment: picture, Name, Type, Enchant Pts (the capacity), Count |
| Soul Gems with Souls | `enchant-soul` | the filled gems, one row per gem and soul (the copies in the name): picture, Name, Soul, Charge |
| Magic Effects | `enchant-effect` | the effects the player knows that may go on an item: icon, Name, School, Base Cost; a box with the effect's large icon, name, school and the game's description for the row under the pointer, or after a key for the row the keys are on; it stands under that row, or over it when it would reach the hint line |
| Customize Effect | `enchant-customize` | the effect's icon, name, school and cost; Range, Skill or Attribute, Magnitude Min, Magnitude Max, Duration and Area, each with arrows and a bar (a choice shows its word); OK, Cancel, and Delete for an effect already on the item |

Long names wrap onto a second line; no text is cut. The pickers keep their rows in name order and filter them as the
other list boxes do: typing narrows the list (spaces and punctuation do not count, any part of the name matches).

The original lists the known effects and the item's effects side by side. At 320 x 200 in the console font that leaves
31 characters for an effect's line; the window's one list holds 62, so the known effects are the Magic Effects screen,
opened by Add Effect.

## Keys and the pointer

| Where | Key | Does |
| --- | --- | --- |
| Enchanting | typing, Backspace | names the item (every printable key, W and S included) |
| | Tab | the next stop: Name, Item, Soul, the Effects list, the cast type, Add Effect, Create, Cancel (a stop that cannot act is passed over) |
| | Enter | acts on the stop: opens the picker, edits the selected effect, presses the button |
| | Up, Down, Page Up, Page Down, Home, End, the wheel | move through the effects |
| | Left, Right | move along the buttons |
| | Esc | closes the window (at an enchanter: back to the conversation) |
| a picker | typing, Backspace | the filter |
| | the list keys, Enter | choose a row |
| | Esc | back to the Enchanting screen |
| Customize Effect | Up, Down | the row |
| | Left, Right | the value one step, or the next choice |
| | Enter, Esc, Del | OK, Cancel, Delete |

The pointer does the same: a slot opens its picker, a row of the Effects list opens it in the editor, a picker's row is
chosen, an arrow steps, a bar is set where it is clicked and follows the pointer while the button is held.

The last input leads. While the pointer was moved or clicked last, the place under it is lit and Magic Effects describes
the row under it. After a key, only the keys' selection is lit and described, until the pointer moves again.

## The rules

As the original (OpenMW 0.53 `mwgui/spellcreationdialog.cpp` EffectEditorBase and EditEffectDialog,
`mwgui/enchantingdialog.cpp`, `mwmechanics/enchanting.cpp`), with the game's own messages:

- Only effects that may go on an item are offered (the effect record's AllowEnchanting flag), each once.
- At most eight effects; a ninth is refused with the game's line (sNotifyMessage28).
- The same effect twice is refused (sOnetypeEffectMessage), unless it names a skill or an attribute.
- An effect that allows no range on this item is passed over.
- A new effect starts at magnitude 1 to 1, 1 second, no area, on the first range it allows; Cancel takes it off again, and
  on an edited effect Cancel puts it back as it was.
- Magnitude runs 1 to 100 (Max never below Min), Duration 1 to 1440 seconds, Area 0 to 50 feet. An effect without a
  magnitude or a duration does not show that row; Area shows only off Self.
- A constant effect is on Self, and shows no Duration.
- Create (Buy) is shown greyed while there is no effect, item or soul, or while the points used are above the item's
  capacity (equal is allowed); pressed, it gives the game's refusal for what is missing. The refusals and a failed
  attempt also show in a box in the window.
- Each effect's cost is the part it adds to Enchantment, so the column adds up to the figure.
- The chance of the player's own attempt is not shown, as in the original.

## Pictures

The items' pictures are the inventory's 16 x 16 icons, the effects' the small and large effect icons, and the
description the game's own, all read from the build's files. A picture the build does not have is drawn as an empty
framed place.

## What differs from the original

- The skill or attribute an effect names is chosen on its row in Customize Effect, not in a picker of its own.
- One item is enchanted at a time (no count).
- No sound plays when an item is put in the Item slot; the clicks play the game's menu click.
- The Magic Effects list is taken from at most 48 known effects (the same list Spellmaking uses).

## The screen report

`dbg dialrows` (`aw_dial_rows`) prints, while the window is open, `Dial window: NAME, N targets` and a line for each
target, from the same rectangles the clicks are tested against:

```
Dial target ID: X Y W H[ off][ hover][ sel][ key KEY] "LABEL"
```

ID is the kind and the name in lower case (`slot:item`, `effect:feather`, `button:add effect`, `bar:duration`,
`arrow:magnitude min more`); `off` marks a target that does not act now (Create while refused, an arrow at its limit),
`hover` the one under the pointer, `sel` the one the keys are on, `key` the key that does the same.

## Tests

`tests/test_enchwin.py`: the window's choices natively (`tests/aga_enchwin_test.c`: every key and click, the pickers'
order and filter, the editor's limits, the targets equal to the click test) and the wiring in the page.
`tests/test_ui_layout.py` draws every screen with its longest texts through the shared layout check
(`tests/aga_ui_layout_test.c`): nothing touches its frame, nothing overlaps, nothing is cut.
