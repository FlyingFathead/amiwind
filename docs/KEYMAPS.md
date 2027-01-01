# Keyboard and command reference

_Last updated with AmiWind v0.0.79-dev1 (31 December 2026)._

<!-- contents start -->
## Contents

- [v0.0.29 F/V regression gate](#v0029-fv-regression-gate)
- [The menu in play](#the-menu-in-play)
  - [The title menu's style](#the-title-menus-style)
- [Options](#options)
- [Options > Controls](#options--controls)
- [Configurable gameplay bindings](#configurable-gameplay-bindings)
- [Reserved and contextual controls](#reserved-and-contextual-controls)
- [Photo mode and crosshair](#photo-mode-and-crosshair)
- [Console line editing](#console-line-editing)
- [Reconciled input and defaults](#reconciled-input-and-defaults)

<!-- contents end -->

## v0.0.29 F/V regression gate

The 4 October maintainer playtest reported F no longer raising hands and V printing
torch on/off without visible hands or a working torch, especially in debug play.
The [canonical bug register](BUGS.md#fix-index) holds the current evidence and
status for TORCH-INPUT-29. This historical report is not the current diagnosis.
Controls below describe the required behavior; acceptance uses the
[full input/state/visibility/light matrix](TORCH.md#v0029-required-hands-and-light-acceptance-matrix).
Do not replace personal bindings or bypass intentional story restrictions to
hide the failure. Capture the active bindings and input destination first.

Maintain this list whenever a binding or reserved shortcut changes. The editable
source defaults live in [`config/keymaps.cfg`](../config/keymaps.cfg). The image
builder installs them as `id1/keymaps-default.cfg`. Personal bindings live in
**`id1/keymaps.cfg`**, separately from the settings in `id1/config.cfg`.

Startup reads defaults, legacy `config.cfg` and `keymap.cfg`, personal `keymaps.cfg`, then
`autoexec.cfg`. Legacy bindings remain readable for migration. Normal shutdown
writes the current bindings to `keymaps.cfg` and settings to `config.cfg`.
Edit the personal file while the game is closed; an active session saves its own
bindings when it exits. Keep the shipped defaults for recovery.

## The menu in play

Escape during play pauses the game and opens the original game's menu over it:
Return To Game, New Game, Save Game, Load Game, Options Menu and Exit Game, each
label the game's own text where the game data carries it. The top of the menu
says Paused where the title menu shows the AmiWind logo; the original game shows
no such caption, and `aw_menu_paused_caption 0` (dbg ui paused 0, saved) puts the
logo back. Escape or Return To Game goes back into the game.

Save Game and Load Game open the save list. Each row shows its slot (the
quicksave, Manual 1 to 4 and, in Load Game, the autosaves) with the save's title,
or Empty, and under it the character and level, the place and the game time; the
selected save's health and day are on the line below the list. A save without a
title of its own is shown by its character, place and time. Up and Down (or W
and S) choose a slot. In Save Game, Enter on a manual slot opens a title field in
its row, offered as the slot's own title or as the character, place and time:
the first key typed replaces the offer, Backspace takes the last character away
(the first one clears the offer), Enter saves and Escape goes back to the list.
A slot that holds a save asks before it is written over. Enter on the quicksave
saves at once. In Load Game, Left and Right (or A and D) change the character
when there are several, and Enter asks before it loads.

While a game runs, the menu asks the original game's own questions before the
current game is lost, each with No (Escape) and Yes: Exit Game asks whether to
quit the current game, warning that unsaved progress will be lost, and on Yes
leaves for the title menu; New Game asks whether to start a new game and lose the
current one; loading a saved game asks whether to load it and lose the current
game. The title menu keeps its own rows and questions: New game, Load game,
Options, Credits, Extras, and Exit game as the bottom row (since v0.0.78). Extras
opens the [Vivec Arena's pages](#extras-and-the-vivec-arena) (since v0.0.79); the
menu of a running game has the same row above Exit Game, and its other rows are
the original game's. Credits opens a choice of credits: Morrowind plays
the game's credits video with the title music under it (Esc ends it), and
AmiWind shows AmiWind's credits pages. Left, Right and Tab move between the two
buttons, Enter or a click picks one, and Esc goes back to the title menu with
Credits selected. On the pages, Up, Down, Page Up, Page Down, Home, End, the
mouse wheel and the scrollbar scroll the text; Left, Right, Tab or a click on a
page's tab changes the page; Esc, Enter, Backspace or Back returns to the choice.

<a id="extras-and-the-vivec-arena"></a>**Extras and the Vivec Arena (since v0.0.79, experimental).** Extras has one
entry, Vivec Arena, with Practice fight, Host duel, Join duel and Setup. Up, Down,
Tab and the mouse wheel move, Enter or a click picks, Esc, Backspace or Back goes
up one page, to the row that opened the page. TCP/IP is planned: it is shown greyed
and nothing selects it. Practice fight, Host duel and Join duel need a game in
progress: from the title menu, or when something else stands in the way, a box says
what it is and Back returns to the page. The pages never load, start or save a game.

Host duel and Join duel open the Duel page, a full-screen picture with four buttons:
Host Duel, Join Duel, Setup and Back, the chosen one lit. Tab takes them in turn, Left
and Right the two of a line, Up, Down and the wheel the other line; the pointer lights
the button under it. Host Duel and Join Duel show the cable warning, with Cancel
selected, and Cancel comes back to the picture. While a duel is open, or when the image
has no picture or no memory for it, the two rows do this at once.

Setup has the serial speed of the cable duel: Left,
Right, Enter or a click switches between 38400 baud (the speed at first) and 19200.
Both players must select the same speed. It is saved when the page is left, and
cannot be changed while a duel is open. See
[the cable duel](NETWORKING.md#the-cable-duel-in-v0078-dev1).

The title menu's box shows four rows at a time and keeps the same height at
every UI font size, so it stays clear of the game's title art; the rows scroll
inside it, with a scrollbar on its right edge. Each label is centred on the
box's centre, which in the default style is the screen's, under the triangle of
the title art; the scrollbar's width is left out of the centring, and a label
always ends before the bar. Up, Down and Tab move the
selection (from the last row to the first and back) and the list follows it;
the mouse wheel scrolls the list one row at a time, as do the bar's arrows; a
click on the bar moves the list there and its thumb can be dragged; a click on
a row picks it.

### The title menu's style

How the title menu is laid out is a saved setting, Prefs > Title menu (Enter or
Right the next style, Left the one before) or `dbg ui titlemenu 1`, `2` or `3`;
`dbg ui titlemenu` alone prints the style, every flag with its value and where
the box and the version line are drawn.

- 3, the default: the box of four rows centred, with its scrollbar, and the
  AmiWind version line in the lower right corner in the console font, on a dark
  rectangle sized to it.
- 2: the same box at the left, the version line in the menus' font.
- 1: every row at the left with no scrollbar, as before the list scrolled, the
  version line in the menus' font.

Each part of the title menu is a flag of its own, saved in `config.cfg`; a style
sets all of them, and a flag set by hand (typed in the console) makes a custom
layout, which `dbg ui titlemenu` and the Prefs row name as such. Whatever the
flags say, every part stays on the screen and clear of the others: the box moves
up or down out of the version line's way where they share columns, and both stay
below the header of a partial-area build. The keys, the wheel, the scrollbar, the
pointer and the console's `dbg menurows` and `dbg menu pick` work the same in
every style.

| Flag | What it sets | Style 1 | Style 2 | Style 3 (default) |
|---|---|---|---|---|
| `aw_title_box_place` | the box: 0 at the left, 1 centred, 2 at the right | 0 | 0 | 1 |
| `aw_title_box_bottom` | the line the rows end at, 0 to 196 | 192 | 192 | 192 |
| `aw_title_box_rows` | the rows shown at a time, 0 every row | 0 | 4 | 4 |
| `aw_title_box_bar` | 1 the scrollbar while rows are hidden, 0 none | 0 | 1 | 1 |
| `aw_title_version_place` | the version line: 0 lower right, 1 lower left, 2 upper right, 3 upper left | 0 | 0 | 0 |
| `aw_title_version_font` | 0 the menus' font, 1 the console font | 0 | 0 | 1 |
| `aw_title_version_shown` | 1 the version line shown, 0 hidden | 1 | 1 | 1 |

## Options

Options (from the pause menu or the title screen) fills the whole screen. Like
the original game's Options it has four pages, each a framed tab along the top:
Prefs, Audio, Controls and Video. A page's settings sit in one framed group under
the tabs (seven rows at a time; a longer page scrolls), with a help line and Back
at the bottom. Up and Down move between the tab row, the page's rows and Back;
on the tab row Left and Right change the page, on a row they change its value;
Enter or a click acts and Escape returns to the menu. The mouse works throughout:
click a tab, a row, a slider or Back; the wheel moves like Up and Down. The game
world is not drawn while Options is open.

```text
[ Prefs ]  [ Audio ]  [ Controls ]  [ Video ]
Prefs     Show crosshairs, Crosshair colour, Crosshair shape, Mouse cursor,
          Gold frame, UI font, Voice speaker names, Dialogue style,
          Text box, Topic colours, Alchemy window, Aimed NPC names, NPC (name place),
          Objects (name place), Name labels, Always use best attack,
          Plant and mushroom picking,
          Autosave history, Difficulty, Console stream, Title menu
Audio     Master, Music, Effects, Dialogue (sliders)
Controls  Mouse sensitivity (slider), Invert Y axis, the gameplay actions,
          Combat style, Dice rolls, Blocking, Weapon sway, Sneak key,
          Melee hits, Reset to defaults
Video     Fog distance outdoors, Fog distance auto, Fog distance indoors,
          Fog in large rooms, Far detail, Photo mode, Area loading,
          Load method, Read-ahead buffer, Extra RAM, Tree crowns
```

Books, scrolls, notes and the journal are always lettered in font option 2, the
reading font at 16 coverage levels, its edges blended into the page; Prefs has no
reading font row. The older lettering (font option 1) is kept for comparison in
the console only, for one session (`dbg ui readingfont 1`, not saved;
[PAPER_FONT_OPTIONS.md](PAPER_FONT_OPTIONS.md#font-option-2-the-default)).

Video > Fog distance auto is on by default: each region uses its own draw distance
from the game's region table, 300 in most places. While it is on, the Fog distance
outdoors row shows the distance of the region you are in and cannot be changed;
switch Auto off and the distance you set applies everywhere (a place with its own
shorter fog, such as a dense town at night, still shortens it). Turning Auto off
starts your value at the distance shown, so nothing jumps. Auto replaced the
earlier Reset distance row: Auto on is the default. The indoor fog distance has no
Auto, as rooms have no region.

Until v0.0.48 these were one list with Interface..., Audio... and Controls...
sub-menus; every setting kept its name and its saved value.

Prefs > Mouse cursor chooses the pointer every window draws (inventory, journal,
map, stats, dialogue, list boxes, books, character creation and these menus):
Morrowind (the default) is the original game's own pointer, converted from your
game data (`textures/tx_cursor.dds`) when the image is built; AmiWind is the
small drawn cursor of earlier releases. An image built without the original's
pointer always shows AmiWind's. `dbg cursortype 2` and `dbg cursortype 1` do the
same from the console; the choice is saved in `config.cfg` (`aw_cursor_type`).

Prefs > Plant and mushroom picking chooses what the use key does with a plant.
AmiWind (the default) picks it with one press: what it holds goes into the
inventory with the pick sound and a "Picked up" line, no window opens, and the
plant is not offered again until it grows back (the plants that regrow do so as
in the original game). The picked plant is taken out of the view, in a room and
outdoors, until it grows back. This covers the plants, the kwama egg sacks, the
kollops, the spore pods and the ore and gem rocks (a rock always stays drawn).
Original opens the container window of each one, as the original game does.
Stashes keep their window under both values: Fargoth's hollow treestump in Seyda
Neen, Ahnassi's two barrels and the guild supply chests. The small mushrooms and
the bracket fungi keep their one-press pick under both values for now.
`dbg plantpick 1` and `dbg plantpick 0` do the same from the console; the choice
is saved in `config.cfg` (`aw_plant_pick`).

Prefs > Alchemy window chooses how the alchemy window draws its apparatus and its
four ingredient slots: Text (the default) as lines with their names, or Pictures
as boxes with the items' pictures, as the original game's window does
([ALCHEMY.md](ALCHEMY.md#two-layouts-since-v0076)). The choice is saved in
`config.cfg` (`aw_alchemy_layout`).

Prefs > Difficulty is the original game's difficulty, from -100 to 100 (0, the
default, changes nothing). Left and Right change it by 10 (with Shift by 1) and
Enter puts it back to 0. Above 0 the blows and shots that strike you do more
damage and yours do less, below 0 the other way, by the game's own rule (see
[COMBAT.md](COMBAT.md)). `dbg difficulty 50` does the same from the console; the
value is saved in `config.cfg` (`aw_difficulty`). Since v0.0.70-dev7; before,
there was no difficulty.

## Options > Controls

Mouse sensitivity is Quake's `sensitivity` setting, saved in `config.cfg`. Its
default stays 3.0. The page steps it from 0.5 to 10 by 0.5 (Shift with an arrow:
0.1; Home and End: the ends), or drag its rail. `dbg sensitivity` prints it, and
`dbg sensitivity 1.5` sets any value from 0.1 to 20. Invert Y axis turns the
vertical mouse look upside down (Quake's own invert: the sign of the saved
`m_pitch`), as the original game's Invert Y Axis.

The view tilts 89 degrees up and 89 down, almost straight up and almost
straight down as in the original game, by the mouse and by the look keys
(`+lookup`, `+lookdown`) alike; the debug commands that set a view (`dbg aim`,
`aw_view`, the camera marks) and the automated walks take the same range. Since
v0.0.76; before, the view stopped at 70 up and 80 down.

The gameplay actions follow with their current keys (Sneak among them, default
Left Ctrl). Select an
action and press Enter or click, then press the new key; Escape cancels.
Delete or Backspace clears the action's keys. Each action holds up to two keys;
a third key replaces both. A key already used by another action moves to the
new action. Reset to defaults reloads the shipped `keymaps-default.cfg` (the key
bindings only; sensitivity and invert stay). Changes use the same bindings as
`bind` and are saved to `keymaps.cfg` on exit.
F1-F12 and the console keys are handled before the menu and cannot be captured
there; bind them with the console.

The inventory is bound to I by default (`aw_inventory`), the Stats window to P
(`aw_stats`) and the Magic window to O (`aw_magicmenu`); older saved key files get
P and O when those keys are free. Since v0.0.61 R readies and lowers the magic (the attack button then casts the
selected spell, [MAGIC_EFFECTS.md](MAGIC_EFFECTS.md)), and after `dbg recorder` F7 starts and stops a recording and
F3 marks a benchmark segment while it runs (the settings `aw_recorder_key` and `aw_recorder_mark_key`; Ctrl+R and
Ctrl+B until v0.0.77-dev4, whose Ctrl also toggled sneak; [GAME_RECORDER.md](GAME_RECORDER.md#the-keys)). Inside the inventory window its own keys are console settings
(`aw_key_inv_use`, default E and Enter: the selected item's action; `aw_key_inv_drop`, D: drop one; since v0.0.67
`aw_key_inv_info`, P: the item information box; since v0.0.76 `aw_key_inv_close`, Q: back to the game, in the
window's style 2, the default, where I on an item opens its information box and Esc closes too;
[INVENTORY.md](INVENTORY.md)); P there opens the box, not the Stats window. `dbg ui invstyle 1` keeps the window of
before (I or Esc closes it). In the dialogue window Up and Down move the highlighted topic or answer, Enter
picks it and Tab switches to the conversation text, where Up and Down scroll it. Weapon sway has two styles,
still hands (Morrowind stiff, the default) and the AmiWind groove. Sneak key: Toggle (the default: one press sneaks, the next stands
up) or Hold (sneak while the key is held), the console's `aw_sneak_toggle` 1 or 0. Melee hits: Exact (the default:
your melee blow strikes the actor on the crosshair's vertical line, a low creature too, within the original's
up-and-down tolerance), Morrowind cone (the original's rule: the nearest actor in reach inside the cone around your
facing), or Larger hitboxes (extra room above and beside small creatures if Exact finds nobody).
Use `dbg combat melee exact`, `cone` or `large` ([COMBAT.md](COMBAT.md) "How combat works"). Greyed rows are planned
actions (quick keys) with their intended
keys. They become selectable when the action exists. The action table
and the steps for adding one are documented in `engine/aga/src/aw_menu.c`.

## Configurable gameplay bindings

The dev1 help-screen candidate reads current bindings and uses readable action
labels. It fits two columns with the compact console font and one with the
larger font at 320 by 200. Reserved shortcuts remain listed after the
configurable keys; both console keys stay in the footer. Rebinding, font-size
changes and clearing bindings update its page count. Native layout verification
is tracked in [UI-KEY-HELP-STALE-38](bugs/UI-KEY-HELP-STALE-38.md).

| Default key | Command | Action / condition |
| --- | --- | --- |
| W / S, Up / Down | `+forward` / `+back` | Forward / backward |
| A / D, Left / Right | `+moveleft` / `+moveright` | Strafe |
| (unbound) | `+left` / `+right` | Keyboard turn; mouse turns by default. Earlier saved key files keep Left / Right as turn. |
| Space | `+jump` | Jump |
| Shift | `+speed` | Run; faster noclip flight |
| Ctrl | `+aw_sneak` | Sneak (the original's default key, Left Ctrl): one press starts sneaking, the next press stands up (since v0.0.69; Options > Controls "Sneak key: Hold", or `aw_sneak_toggle 0`, sneaks only while the key is held, as the original). Sneaking: slower walking by the game's sneak speed setting, no running, a lower view, sneaking fatigue, the third-person body's sneak groups and the original's sneak indicator beside the HUD boxes; not while swimming (out of the water the sneak goes on). Menus do not end it; New Game does. In debug noclip it is the fast-flight key (twice Shift flight speed) and a press changes no sneak. Older saved key files that bound `+aw_fastflight` get `+aw_sneak` on that key. |
| E | `+aw_use` | Use / interact; up in noclip. On a book, scroll or letter ("E: Read", red when it belongs to someone) E opens the reader: a book on the original's open book, a scroll or letter on its scroll ([the paper](PAPER_FONT_OPTIONS.md#books-and-scrolls-on-the-paper)). Left / Right, Up / Down or Page Up / Page Down turn the pages (a book's two at a time), E takes it ("E: Take", or "E: Steal" in red), Esc closes it; the mouse clicks the Prev, Take, Close and Next buttons, or the page's left or right half to turn back or on. Reading is free. A picture in the text is a card on its page: while a card is on the pages shown, Tab shows the first one's picture full screen (a book's left page before its right page), and a click on a card shows its picture and never turns the page (Tab again: a lettered map's original art, arrows or the wheel: move, Esc: back to the page; [BOOK_PICTURES.md](BOOK_PICTURES.md)). With no card on the pages shown, Tab does nothing in the reader, as before the cards (outside it, Tab is `+aw_pov` below). Magic scrolls are taken without reading. The texts come from the game data (build stage `books`, `tools/prepare_books.py`: id1/books.awb, read one book at a time). |
| Q | `+movedown` | Down in noclip |
| Mouse 1 | `+attack` | Attack |
| Right mouse (Amiga sends it as `MOUSE3`) | `+aw_alt` | Block: hold to raise your shield (only with `aw_combat_block 1`, an AmiWind extension and an option in Options > Controls; the default is the original automatic block, docs/COMBAT.md "Blocking"). In pick mode (`dbg companion pick`) it picks a companion, like the left button. Older saved key files get it if `MOUSE3` is unbound. |
| F | `impulse 202` | Draw / lower hands |
| V | `aw_torch` | Toggle the carried torch while hands are raised |
| Tab | `+aw_pov` | Tap to change first/third person; hold to orbit the camera |
| Mouse wheel up / down | `aw_view_zoom 1` / `aw_view_zoom -1` | Third-person camera zoom in / out; see [camera behavior](THIRD_PERSON.md) |
| M | `aw_worldmap` | Open world map, including debug/noclip |
| J | `aw_journal` | Open journal |
| I | `aw_inventory` | Open inventory |
| P | `aw_stats` | Open the Stats window: health, magicka, fatigue, level, race, class, attributes, skills ([windows](INVENTORY.md#stats-and-magic-windows-23-october-2026)) |
| O | `aw_magicmenu` | Open the Magic window (placeholder until spells exist: race and birthsign spells by name) |
| R | `aw_magicfx ready` | Ready or lower the magic; the attack button then casts the selected spell ([MAGIC_EFFECTS.md](MAGIC_EFFECTS.md)). The game's `^ActionReadyMagic` in a text names this key. In the shipped key file since v0.0.70-dev1, so Reset to defaults keeps it. |
| T | `aw_wait` | Wait panel. In the Vivec Arena cable duel (v0.0.78-dev1, [networking notes](NETWORKING.md#the-cable-duel-in-v0078-dev1)) T throws a taunt instead, from the voice lines of your own race and sex, shown in the subtitle box; waiting is refused there |
| F1 | `aw_quick_help` | Quick help |
| F5 / F9 | `aw_quicksave` / `aw_quickload` | Quick save / load |
| F6 | `aw_music_next` | Next music track |
| F8 | `aw_music_mode` | Music mode |
| Alt+M | `aw_desktop` | Send game screen behind desktop; debug must be on |

Ctrl flight requires debug overlays enabled, noclip active, and gameplay input.
It applies to all flight directions, including E/Q. Ctrl+Shift does not multiply
the boost again. Releasing movement stops flight without inertia. Normal walking
and running retain their existing speeds.

`ALT+M` is an explicit supported chord name, not a general modifier-expression
parser. For example, `bind "ALT+M" aw_desktop` restores its default. `bind m`
reports M's assignment; `bind m aw_worldmap` restores it; `unbind m` removes it.
Use `bind`, `unbind` and `unbindall` with care: `unbindall` clears all configurable
gameplay assignments. Positive button commands have matching release commands
handled by the input system; do not bind their negative forms for ordinary use.

## Reserved and contextual controls

These controls are handled by their panel or by the input layer. They are not
all remappable through gameplay bindings.

| Context | Keys | Behavior |
| --- | --- | --- |
| Game / console | Key left of 1, F10 | Cycle half console, full console, closed |
| Game / console | Shift plus either console key | Toggle full-height console |
| Any panel / console | Escape | Close/back; ordinary gameplay opens menu |
| Console | M, N and other printable letters | Enter text; no desktop action |
| Console | PageUp / PageDown; Shift+Up / Down | Scroll text |
| Console | Shift+Home / Shift+End | Scroll to the oldest / newest text |
| Console | Left / Right, Home / End, Ctrl+A / Ctrl+E | Move the cursor without deleting |
| Console | Backspace / Del | Delete before / at the cursor |
| Console | Ctrl+U / Ctrl+K | Cut to the start / end of the line |
| Console | Up / Down | Previous / next command; Down past the newest returns the typed line |
| Console | Ctrl+P / Ctrl+N | Previous / next command, as Up / Down (no cursor keys needed) |
| Console | Tab | Complete a command or variable name |
| Gameplay | Alt+V | Cycle requested draw distance |
| Gameplay | Ctrl+Alt+H | Hide / show the HUD and the crosshair (also `dbg photomode hud`; not saved) |
| Photo mode | Ctrl+F | Fog on/off (the fog setting from before photo mode returns when it ends) |
| Photo mode | Ctrl+H | Debug HUD on/off, the same as `dbg hud on/off` |
| Face tracking (`dbg facetrack`) | Ctrl+X, Escape, right mouse button | Leave face tracking: back where the command was typed |
| Face tracking (`dbg facetrack`) | Ctrl+H | Hide / show the `Ctrl+X: leave face tracking` line (and the debug HUD, as in photo mode) |
| Face tracking (`dbg facetrack orbit`) | + / - / 0 | Orbit faster / slower / hold |
| Face tracking menu (`dbg facetrack`) | Tab, or Down past the last row | Reach the `Orbit the head` and `Distance` settings under the list |
| Face tracking menu (`dbg facetrack`) | Space / Left, Right / Enter | Switch `Orbit the head` / step the distance / run the chosen row |
| Inspect mode (`dbg hud on`) | Left click / right click | Pin the target under the crosshair / leave inspect mode (the same as `dbg hud off`); the hint and the pin are the bottom lines of the screen, under the stat bars |
| Gameplay | Shift+F5 / Shift+F6 | Previous / next music track |
| Any window, after `dbg recorder` | F7 (`aw_recorder_key`) | Start / stop a recording; stop a playback, a macro's run or repeat ([GAME_RECORDER.md](GAME_RECORDER.md#the-keys)) |
| Any window, while recording | F3 (`aw_recorder_mark_key`) | A benchmark segment begins / ends |
| World map | M, Escape | Close map |
| World map | Wheel, +/- | Zoom |
| World map | Arrows, mouse drag | Pan |
| World map | P | Centre on current player |
| World map | Home / G | Fit island / toggle exterior-cell grid |
| Debug teleport map | Left click | Select target; click TELEPORT to confirm |
| Debug teleport map | Enter / Escape | Confirm selected target / cancel |
| Debug teleport map | Right drag / arrows | Pan without selecting a target |
| Journal | J, Escape | Close journal |
| Stats window | P (or its bound key), Escape | Close the window |
| Stats window | Up / Down, wheel, Page Up / Down, Home / End, scrollbar | Scroll the skill list |
| Stats window | V | Open the list of every active effect (icon, name, description, magnitude, sources, time left; [active effects](HUD_ACTIVE_EFFECTS.md#in-the-game-v0064)); Up / Down, wheel, Page Up / Down, Home / End and its scrollbar scroll it, V or Escape go back to the Stats window |
| Magic window | O (or its bound key), Escape | Close the window |
| Gallery | Wheel / middle mouse | Navigate model view / return to browser |
| Menus | Arrows, Enter, Escape | Select, activate, back |

While the game window is active, an input handler strips Amiga modifiers
from M/N before Intuition handles its system screen shortcuts. This protects map
access and console typing even if that modifier is held. Deliberate desktop access
is the debug-gated Alt+M binding. Once another window is active, normal Amiga
screen controls are available again. Other applications' input is not filtered.

For diagnostics, use `debug all on`, `debug noclip`, `debug pos`, and
`debug view x y z yaw pitch`; see [DEBUG_OVERLAYS.md](DEBUG_OVERLAYS.md).
`aw_input_trace 1` logs native raw-key/qualifier events; restore `0` after checking.
`aw_desktop` also works as an explicit console command when debug is enabled.
The compass is normal gameplay UI and does not require debug mode.

## Photo mode and crosshair

`dbg photomode` (also `dbg killhud`) toggles photo mode for clean screenshots;
`dbg photomode on` / `off` set it. Options > Video > Photo mode does the same from the
pause menu (Leave photo mode while it is on). Photo mode hides everything drawn
over the view: the health/magicka/fatigue bars, the crosshair, the first-person
hands, weapon and torch (Quake's `r_drawviewmodel`; the torch light stays, so
the lighting does not change), door and pickup prompts, names, subtitles, the
compass, the gold frame, the `dbg hud` overlays (title, coordinates, FPS,
console notify lines), test-room and gallery text and the `dbg lightgallery`
strip (its keys keep working), and the 3D view uses the whole screen. The fog stays as it is in
play (from v0.0.79; `aw_photomode_nofog 1` switches it off on entry, the default before), and by
default you get a free noclip camera (`aw_photomode_noclip 1`; 0 to stay on foot). `aw_photomode_hands 1` keeps the hands in view (default 0: hidden).
A short notice in the game's message box says how to leave; it disappears
after a few seconds, so the following frames are clean.

While photo mode is on, Ctrl+F switches the fog and Ctrl+H the debug HUD
(`dbg hud`; its coordinate strip then spans the whole bottom edge, and an open
light gallery strip comes back with it), each with a
brief notice in the same box. Outside photo mode these keys keep their bindings (F raises the
hands, Ctrl is the sneak key and the noclip fast-flight key). F10 still opens the console, which
reminds you how to leave. Leaving photo mode restores every setting it changed
exactly as before (fog, debug HUD and the rest, whatever Ctrl+F/Ctrl+H did) and
puts the player back where photo mode started, standing, with no momentum.
Photo mode is not saved: game saves need the player on foot, and `config.cfg`
is written with the settings from before photo mode.

`dbg vanish photo` (`on` / `off`; no argument toggles) turns `dbg vanish` and
photo mode on together for clean shots and clips: no one sees, hears or attacks
you, nothing hurts you, the free camera flies through walls, the view fills the
whole screen with nothing over it, and the idle orbit camera does not start
while it is on, however long the view is held. In photo mode alone a held view
turns into the slow idle orbit after the game's delay (`fVanityDelay`, 30
seconds), as it does in play. `dbg vanish photo off` ends both: photo mode
first, which restores its settings and puts you back where it began, then
vanish. The fog stays on unless `aw_photomode_nofog` is 1; `dbg fog`
and Ctrl+F work beside it. Either part's own off (`dbg photomode off`,
`dbg vanish off`) ends that part and the hold on the idle orbit, and the other
stays on. `dbg vanitycamera on` still starts an orbit by hand. It is not saved:
a load or New Game ends it. `dbg tp id ... vanish photo` turns it on at the
arrival.

`dbg crosshair` (also `dbg crosshairs`) toggles the crosshair; `on` / `off` set
it. Options > Prefs > Show crosshairs does the same. It is the player's preference,
saved in `config.cfg` (Quake's `crosshair` setting, default on). Photo mode hides
the crosshair by default; turning it on or off from the console during photo mode
(`dbg crosshair on`, or `crosshair 1`) shows the change at once, keeps it after
photo mode ends, and the Options menu shows it. The crosshair is never drawn in
the vanity (idle) orbit, the Toggle POV orbit, `dbg cam orbit` or with the HUD
hidden (Ctrl+Alt+H). In inspect mode (`dbg hud on`) the inspect mark is the
player's crosshair, in the chosen colour and shape, and it follows the same rules.
The original game and OpenMW give no cue for owned things by default; `dbg crosshair
owned on` turns the crosshair red over a thing that has an owner (a plant someone owns:
taking it is theft), as OpenMW's "show owned" option does, for the session (`off` again).

Ctrl+Alt+H hides the HUD while playing (the bars, compass, gold frame, prompts,
names and the crosshair; the view uses the whole screen); messages, dialogue and
menus still show. Ctrl+Alt+H again, or `dbg photomode hud`, brings it back. It
is not saved and changes nothing else.

Options > Prefs > Crosshair colour and Crosshair shape choose its look, with a
preview beside each row; `dbg crosshair colour NAME` and `dbg crosshair shape
NAME` do the same (a number or the start of a name is enough; no name prints the
current one and the choices), and `dbg crosshair style` prints all three. Both
are saved in `config.cfg` (`aw_crosshair_colour`, `aw_crosshair_shape`).

| Colour | Drawn with |
| --- | --- |
| Warm white (default) | The look of every release before v0.0.48: palette entry 254, the brightest colour of the game's palette (238, 221, 170). The palette has no pure white; it stays as it is, so no palette is rebuilt (UI-PALETTE-NO-WHITE-48) |
| Yellow | The enemy health bar's yellow from the reserved status-bar colours (palette 225 to 253) |
| Green | The fatigue bar's green from the same colours |
| Blue | The magicka bar's light blue from the same colours |

Red is left out: the red crosshair means "this NPC can be picked" in
`dbg companion pick`, which keeps drawing its own red cross.

| Shape | Form |
| --- | --- |
| Cross (default) | The 5 by 5 pixel plus of every release before v0.0.48 |
| Open cross | Four 3-pixel arms around a gap, the form of the original game's crosshair |
| Small cross | A 3 by 3 pixel plus |
| Dot | A 3 by 3 pixel square |

The original game has only Crosshair on/off (Options > Prefs); its crosshair is a
white open cross drawn partly transparent. OpenMW offers the same on/off switch
(Options > Prefs) and tints the crosshair red over items an NPC owns when its
"show owned" setting asks for it; neither offers a colour or shape choice.

## Console line editing
Animation kit console commands (`dbg animkit`): [ANIMKIT.md](ANIMKIT.md#console-dbg-animkit).

The console edits its line like a terminal prompt (`aw_console_mode 1`, the
default): the cursor moves without deleting, typing inserts at the cursor, and
the keys are in the table above. Up and Down walk the last 31 commands; Up stops
at the oldest, each opening of the console starts from the newest, and Down past
the newest brings back the line you were typing. Empty lines and a command equal
to the previous one are not stored. The history is kept between sessions in
`console-history.txt` in the game folder, written at Exit game or with
`dbg savelogs` (with `dbg logs live on` it is rewritten whenever Enter stores a new
command, as before; BOOT-VOLUME-NOT-VALIDATED-33). Held Left, Right, Del and Backspace repeat.

`aw_console_mode 0` (or `false`) restores id's Quake line editor: Left deletes like
Backspace, Right does nothing, Home/End scroll the text, and nothing is saved.
The history walk is the same in both modes. The setting is saved in `config.cfg`.

Amiga keys: Del is the Amiga Del key. Home and End are the extended keys of
PC-style Amiga keyboards (raw 0x70/0x71); FS-UAE sends a PC keyboard's Home and
End as keypad `(` and Help, so the AmiWind FS-UAE presets map them to the unused
keys 0x6A/0x6C, which the game also reads as Home/End. Without such a key, use
Ctrl+A and Ctrl+E. The Amiga keypad has no cursor keys: keypad 8 and 2 type
digits. FS-UAE sends a PC keyboard's Insert as the key left of Return (raw 0x2B),
which the game reads as Enter.

If the arrows do nothing, `aw_input_trace 1` shows whether they arrive: Up is raw 76 and
Down raw 77. No line means the emulator or host kept them, for example a keyboard
joystick on the cursor keys; the AmiWind presets turn that off. The Amiga keypad has
no cursor keys, so keypad 8 and 2 always type digits.

## Reconciled input and defaults

Shift/Ctrl/Alt are refreshed from each native input qualifier, with Caps Lock
limited to letters and focus changes clearing held input. Legacy personal
keymap.cfg loads before keymaps.cfg. The maintained canonical reference is
KEYMAPS.md. Autosave default is five; aw_autosaves 0..16 remains an archived
setting in config.cfg and Options > Prefs > Autosave history.


The compass/heading HUD defaults to hidden in rc6. Use `dbg compass on` or
`dbg compass off`; `1/0` and `true/false` are also accepted, case-insensitively.
`dbg compass` alone reports the current setting. It remains independent of
`dbg all`/`dbg hud`. The archived config variable is `aw_compass`, with shipped
`config/game.cfg` default `aw_compass 0`; saved user settings override that
default on startup. Invalid values leave the setting unchanged.
