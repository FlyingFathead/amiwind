# Alchemy

_Last updated with AmiWind v0.0.76-dev2 (23 December 2026)._

<!-- contents start -->
## Contents

- [Using items from the inventory](#using-items-from-the-inventory)
- [Characters drink too (v0.0.74)](#characters-drink-too-v0074)
- [The alchemy window](#the-alchemy-window)
- [Data and cost](#data-and-cost)
- [Test words](#test-words)
- [Not yet](#not-yet)

<!-- contents end -->

Since v0.0.62 alchemy works as in the original game: potions are drunk, ingredients are eaten, and a mortar and pestle
(or any other piece of apparatus) opens the alchemy window, where up to four ingredients make a potion. The rules are
the original's, written independently; the OpenMW engine (0.51) is the reference used to check them
(`apps/openmw/mwmechanics/alchemy.cpp`, `spellutil.cpp` and `spellcasting.cpp`). Every number and every line on screen
comes from your own game files when the image is built. The rules are in `engine/aga/src/aw_alchemy_rules.c`, the
window, the drink and the meal in `engine/aga/src/aw_alchemy.c`, the data in `tools/prepare_alchemy.py`.

## Using items from the inventory

Select a potion, an ingredient or a piece of apparatus in the inventory window and press E or Enter, double-click it,
right-click it and choose **Drink**, **Eat** or **Alchemy**, or press the same button in its information box (P). The
inventory names the action for each kind in the key line, the right-click menu and the information box alike:
`E/Enter drink` for a potion, `E/Enter eat` for an ingredient and `E/Enter alchemy` for a piece of apparatus (since
v0.0.74; before, the key line and the information box said Use for all three).

- **A potion** is used up and all of its effects land on you at once, whatever range the record names. They run
  through the same active effects as spells (`docs/MAGIC_EFFECTS.md` "Active effects"): a Restore effect works each
  second it lasts, a Fortify raises the stat until it ends.
- **An ingredient** is used up. Only its first effect can take hold, and only when a roll against your Alchemy skill,
  Intelligence, Luck and fatigue allows it; its strength and length grow with that skill. When it takes hold your
  Alchemy skill gets a use; when it does not, the game's own line says that the ingredient has no effect on you.
- **Apparatus** opens the alchemy window (the inventory window closes first); nothing is used up. Every piece of
  apparatus of the base game and the expansions does: the four kinds (mortar and pestle, alembic, calcinator, retort)
  in every grade, and the two skooma pipes, which the game's records make alembics of quality 0.15. A test builds the
  item catalogue from the player's own three masters and checks that each of their apparatus records is read as a
  piece of apparatus whose action is Alchemy.

## Characters drink too (v0.0.74)

A character or creature in a fight drinks the potions it carries, as in the original. About four times a second, while
it is ready for its next move (not in the middle of a swing, a shot, a cast or a stagger), it weighs each potion it
carries for what the potion would do for it now: Restore Health counts only when it is hurt (more the worse it is
hurt, and a potion that would heal far past the wound is kept for later once it is above half its health), a cure
only for an effect it has, Restore Magicka only when it lacks magicka for a spell it knows; harmful effects and
effects aimed at someone else count for nothing. The best potion is drunk when it rates at least as high as the
weapon in its hand and the spell it would cast. One potion leaves its inventory (the saved game keeps the count), its
effects land on it as your drink lands them on you, and the drinking sound plays at its place. For the next three
quarters of a second it neither attacks, casts nor decides to flee; then it weighs again. A werewolf, a creature that
cannot move and a paralysed fighter drink nothing. The rules are OpenMW's (0.51: `aicombataction.cpp`,
`spellpriority.cpp`), written independently; the weighing is in `engine/aga/src/aw_cast_rules.c`
(`AW_SpellAiRatePotion`), the turn in `engine/aga/src/aw_combat.c`, the drink in `engine/aga/src/aw_alchemy.c`.
`dbg combat potions off` turns it off (not saved); `dbg combat` counts the weighings and the drinks, and with
`dbg combat readout on` every drink is printed with its rating.

## The alchemy window

- **Apparatus**: the best piece you carry of each kind (mortar and pestle, alembic, calcinator, retort), by quality.
  The mortar and pestle is needed to make anything.
- **Ingredients**: four slots. Up/Down choose an ingredient from the list on the right, Enter or E (or a click) puts it
  in the next free slot, 1 to 4 (or a click on a slot) take one out again, Backspace takes out the last. Each
  ingredient only once. Since v0.0.74 each row of the list shows the ingredient's small picture beside its name and
  count, drawn as the inventory draws its rows' pictures (from the same resident picture slots; with the
  `aw_hud_icons` setting off, or for an ingredient without a picture, an empty box stands in its place). In the text
  layout (the default) the left side (apparatus and slots) is text; the picture layout draws it as boxes (below).
- **What your skill reveals**: under the list, the selected ingredient's effects; one more of its four effects shows
  for every 15 points of Alchemy (the game's `fWortChanceValue`), the rest show as "?".
- **Effects**: the potion the slots would make. Every effect that at least two of the ingredients share, in slot order,
  with its magnitude and duration; the first two show from 15 Alchemy, two more at 30, 45 and 60.
  A made potion shows the picture of the game's potion whose bottle it has.
- **Name** (since v0.0.74): a name box under the slots, filled with the name the game suggests (the first effect's
  name) whenever the potion's first effect changes; a name typed over it stays as long as that effect does. Tab (or a
  click on the box) gives the keys to the box: the first key typed replaces the suggestion, Shift gives capitals,
  Backspace erases, up to 31 characters; Tab again, an arrow key or a click elsewhere gives the keys back to the list.
  Create with an empty name is refused with the game's own line (`sNotifyMessage37`, "You need to type in your
  name.") and the keys go to the box. The potion keeps the name it was made with: its row in the inventory, its
  information box, the drink notice and the save all show it. Two names for the same effects are two kinds of potion.
- **Create** (C, Enter in the name box, or the button): when the chosen ingredients make only one potion, it is made
  at once. When they make more, the inventory's count box asks how many ("Create NAME?", from 1 to the fewest carried
  of the chosen ingredients; digits, the arrows or the slider, OK or Enter, Esc cancels). That many are then made one
  after the other, each with its own roll as in OpenMW; a failed roll uses up that potion's ingredients too. One line
  and one sound for all of them: the game's success line, followed by the name and the count in brackets when more
  than one was made, else the failure line. The slots keep their ingredients, so Create again
  makes more while they last; an ingredient that runs out leaves its slot.

### Two layouts (since v0.0.76)

**Options > Prefs > Alchemy window** chooses how the left side of the window is drawn; the choice is saved with the
other settings (the console setting `aw_alchemy_layout`, 0 or 1) and the window opened next shows it, or the open one
at once.

- **Text** (the default): the apparatus as lines with their quality, the four slots as numbered lines with the
  ingredient's name, as in every version before.
- **Pictures**: the original's window. A row of four boxes for the apparatus (mortar and pestle, alembic, calcinator,
  retort, in that order), each showing the picture of the best piece you carry of that kind with its quality in the
  corner (written as the game's information box writes it: 1, 1.2, 0.25), and a row of four boxes for the slots, each
  showing the chosen ingredient's picture with how many you carry in the corner when more than one. An empty box stays
  empty. A click on a slot's box takes its ingredient out (1 to 4 and Backspace work as in the text layout); the
  apparatus boxes take no click, since the best piece of each kind is always the one used. The effects are listed
  under the boxes, as many lines as in the text layout. The ingredient list, the name box and the buttons are the same
  in both layouts. The pictures are the inventory's own (the same item pictures, and a made potion shows its bottle's);
  with the `aw_hud_icons` setting off the boxes stay empty, as the inventory's rows do. The names of the apparatus and
  the ingredients are shown in the text layout only; in the picture layout the ingredient's name is in the list beside
  its picture.

### How strong the potion is

As the original: the alchemy value is your Alchemy skill plus a tenth of Intelligence and a tenth of Luck, times the
mortar's quality, times the game's potion strength setting. Each effect's magnitude and duration come from that value
and the effect's base cost; a retort strengthens a helpful effect, an alembic weakens a harmful one, a calcinator adds
to both. An effect too weak to last is dropped. The potion's value follows the same alchemy value, its weight is the
average of the ingredients'. Create succeeds when a roll of 0 to 99 is not above your Alchemy skill plus a tenth of
Intelligence and a tenth of Luck; a success gives an Alchemy skill use, a failure says "Your potion failed."

A potion made before with the same name, effects, weight and value is made again as the same item (as the original
does); a new one gets one of the six bottles of the game's potions at random.

## Data and cost

- An ingredient's four effects, a potion's effects and an apparatus' quality are written into the item's own row of the
  item catalogue (`inventory/items.awi`, bytes 440 to 495 of a 512-byte row, in place of the weapon and armour numbers
  such a row does not use; flag 64). Reading the item reads them: no file of its own, no extra disk read when an item is
  used.
- `alchemy/settings.txt` (about 1 KB): the five game settings, the game's lines, the four sounds (Drink, Swallow,
  potion success, potion fail, in `sound/alchemy/`) and the bottle looks. Read when the window opens and freed when it
  closes; read once for a drink or a meal and freed.
- Resident memory: none while the window is closed, beyond about 60 bytes of counters. Every item record kept in
  memory is 54 bytes larger (the alchemy numbers; 582 bytes a record in the Amiga engine): up to about 14 KB more when
  the item records cache (256 records) is full. While the window is open: its state and the game's lines (about
  3 KB) and about 60 bytes per kind of ingredient carried (4,952 bytes in all with four kinds on v0.0.62-dev1; the name
  box and the line for a missing name add 112 bytes since v0.0.74). The ingredient pictures take no memory of their
  own: they are drawn from the inventory's eight resident row picture slots (about 8.8 KB, there before), each loaded
  only when its row's ingredient changes. The count box is the inventory's: one box of about 120 bytes, resident.
- The picture layout (since v0.0.76) adds 8,880 bytes while the window is open: eight picture slots of 1,100 bytes,
  one per box, each loaded once for its item, and the rows of the carried apparatus. They are allocated with the
  window and freed when it closes; the text layout allocates none of it. Resident, in either layout: the setting (one
  console variable) and two pointers to the engine's picture drawing. No new art: the boxes are the window's own thin
  frames and the pictures are the item pictures every image already holds (in the original, an ordinary item's box has
  no frame texture of its own, and an apparatus or an ingredient is never enchanted, so the frames for magic items are
  never needed there). On a machine with 32 MB Fast RAM that is less than 0.03 % of the memory.
- Measured on FS-UAE at 32 MB Fast (68040 preset with JIT, v0.0.62-dev1 MiniWind of Seyda Neen, engine of gate 8222):
  the window opens in 52 to 64 ms (it reads the carried items' records as the inventory window does); Create takes 104
  to 269 ms (the roll, the made potion and the list read again); a drink or a meal 18 to 21 ms. Nothing runs while
  the window is closed; it draws only 2D text and fills, no models.
- A made potion is kept with the enchanted items you made (64 at most together) and saved with them; no new save
  block. A potion made again with the same name, effects, weight and value is the same item (the second of two
  identical potions in the measured session was).

## Test words

`aw_inventory use "ID"` drinks, eats or opens the window as the inventory's E does (the item must be carried).
With the window open: `aw_inventory alchemy add "ID"`, `aw_inventory alchemy remove N`,
`aw_inventory alchemy name "TEXT"` (the name box's text, as if typed), `aw_inventory alchemy create` (as the button:
the count box opens when more than one can be made) or `aw_inventory alchemy create N` (N at once, at most the fewest
carried, no box), `aw_inventory alchemy close`; `aw_inventory alchemy status` prints the apparatus, the slots, every
effect (also those the skill does not reveal), the name, whether the name box has the keys and whether its name is
the suggestion or typed, how many the slots make at most, and the counts of drinks, meals and potions made; its last
line names the layout, and in the picture layout the item each box shows (`-` for an empty box). `aw_alchemy_layout 1`
on the console switches to the picture layout, `aw_alchemy_layout 0` back to text.

The test session `tests/sessions/alchemy_name_repeat.txt` (the macro library's `mechanics/alchemy/alchemy_name_repeat`)
plays all of it by the windows' own keys: a potion drunk and bread eaten from the inventory, the window opened from the
mortar, a name typed, two potions through the count box and the last one by Create again, a retort brew, the game's
quicksave loaded in a new session, the named potion found in the Potions list and drunk.

## Not yet

- The picture layout is built (above), and the text layout stays the default until the picture layout has been seen
  in play and chosen as the default. Unlike the original, its boxes have no drop shadow, and the name of an apparatus
  or an ingredient is not shown on pointing at its box.
- In both layouts the best piece of apparatus of each kind is always the one used. OpenMW's window also lets a click
  take a piece out of its box, and offers the carried pieces of that kind for an empty box; that is not built.
- Putting an ingredient in a slot plays no sound; OpenMW's window plays the ingredient's pick-up sound.
