# The screen report (dbg screen, schema aw-screen 1)

_Last updated with AmiWind v0.0.76-dev3 (23 December 2026)._

<!-- contents start -->
## Contents

- [What it is for](#what-it-is-for)
- [The commands](#the-commands)
- [The line format](#the-line-format)
  - [The five records](#the-five-records)
  - [Windows and their names](#windows-and-their-names)
  - [Texts: what is drawn](#texts-what-is-drawn)
  - [Targets: what can be clicked](#targets-what-can-be-clicked)
  - [Generations: never a click on a stale layout](#generations-never-a-click-on-a-stale-layout)
- [Worked example 1: the dialogue window](#worked-example-1-the-dialogue-window)
- [Worked example 2: the inventory window](#worked-example-2-the-inventory-window)
- [Worked example 3: a message box with buttons](#worked-example-3-a-message-box-with-buttons)
- [The other windows' targets](#the-other-windows-targets)
- [How a scripted run uses it](#how-a-scripted-run-uses-it)
- [The run log's line](#the-run-logs-line)
- [What it costs](#what-it-costs)
- [What is not in it yet](#what-is-not-in-it-yet)

<!-- contents end -->

## What it is for

A scripted play test has to know what the player sees and what can be clicked, without looking at a picture. The
screen report says it in one machine-readable form for every window: the windows open (top first), every text drawn,
every clickable target with its rectangle, its label and its record id, what the pointer is on, and a generation number
per window that moves whenever the layout may have changed. A script asserts against it ("the dialogue window is on
top and shows the topic ring") and clicks by name ("click the target topic:ring"), never by a guessed pixel.

The report says what is SHOWN. What HAPPENED in the game (a journal entry, an item added, a death) is said by the game's
event lines; the two are kept apart.

## The commands

| Command | What it does |
|---|---|
| `dbg screen` | One report of the next frame drawn (it describes a frame the player saw: the command runs before the frame is drawn, the report is made right after it). |
| `dbg screen push on` / `off` | While on, a report is printed by itself each time the screen generation changes (a window opens or closes, a layout changes, a text or notice appears or goes); `push on` prints the screen as it is at once. Off by default, not saved. |
| `dbg screen status` | Whether push is on, the reports printed, the last screen generation, the last report's size and what it cost (in all, and apart: putting it together and printing its lines), the memory a report takes for its frame, and since push was last switched on what its per-frame comparison cost in the frames without a report. |

The reports are console lines, so a test session reads them from the remote console's log like every other reply.
They never show as notice lines over the picture, and they are printed while the debug text is switched off too (a
reply a script asked for).

## The line format

Every line of a report starts with `aw-screen 1 ` (the schema's name and version) followed by ONE JSON object on the
same line. A reader takes every line that starts with that prefix and ignores the rest of the console. Strings are
plain ASCII; any other byte of the game's text is written as `\u00XX` (the game's own code page, Windows-1252). A string
longer than its field's room is cut (a title or label at 240 bytes, a text at 360, an id or record id at 120). Rectangles
are `[x, y, w, h]` in the game's screen pixels (320 x 200, the space `dbg pointer to X Y` takes); a target is clicked at
its centre.

### The five records

| `"r"` | When | Fields |
|---|---|---|
| `screen` | first line | `seq` (reports printed since the start), `frame` (the frame drawn), `gen` (screen generation), `why` (`ask` or `push`), `ms` (milliseconds since the engine started), `size` ([w, h]), `top` (the top window's name), `input` (the window that takes the keys and the mouse: the top modal one, else `game`), `pointer` ({`win`, `x`, `y`, `down`} or null: no pointer on screen) |
| `window` | one per open window, top first | `z` (0 = top), `name`, `gen` (its own generation), `modal` (it stops play and takes the keys), `rect` (or null when it has no frame of its own), `title` (or null) |
| `text` | one per drawn line of text | `win`, `kind`, `rect`, `text` |
| `target` | one per clickable thing | `win`, `kind`, `id`, `rect`, `label`, `rec` (record id or null), `on` (enabled), `hover` (the pointer is on it, by the window's own hit test), `sel` (the keyboard selection is on it), `key` (the key that picks it, or null) |
| `end` | last line | `seq`, `frame`, `gen`, `windows`, `texts`, `targets` (the counts of the lines above), `hidden` (texts drawn but covered whole by a frame drawn after them, left out), `cut` (entries left out because a table was full), `cost_us` (microseconds the report took after its frame, up to this line, its printing included) |

A report is complete only when its `end` line has arrived with the same `seq` and the counts of the lines read; a reader
drops a report without it.

### Windows and their names

The names are fixed words: `console`, `messagebox`, `death` (the death box over play, under a message box), `dialogue`,
`inventory`, the other world windows by their own names (`map`, `journal`, `window` for the panels such as the stats),
`levelup`, `wait`, `rest`, `help`, `save`, `character`, `book`, `listbox`, `gallery`, `container`, `menu`, `notices`
(the timed notice line while one shows) and `game` (the view with its HUD, always last). A window without its own target list yet still appears, with the texts drawn in it and
no targets.

### Texts: what is drawn

Texts come from the frame's own drawing: every line the screen's text routines drew in that frame is recorded with the
rectangle its letters cover. The dialogue window's text pane and right column, drawn in the console's letters, are given
by the window itself from the same code that draws them, line by line as drawn. A text belongs to the notices when the
current notice holds its words; otherwise to the top-most window with a frame that holds its centre; otherwise to the
top-most window without a frame (the view, `game`, under all the others). A text covered whole by a frame drawn after it
is hidden and left out (counted in `hidden`); the same text at the same place twice in a frame is one text, and so is a
text with its shadow (the same words one pixel aside, as the inventory draws its weight and armour lines).

Kinds: `title` (the window's title in its title row), `line` (a line of the conversation), `heading` (a topic's heading
in the conversation), `message` (a message box's text kept in the conversation), `choice` (a line of a choice the
answer offers), `label` (a row's or a field's label), `value` (a figure, the disposition), `notice`, `hud` (a line over
the view), `name` (the name under the crosshair), and `text` (a line of a window that gives no kind of its own).

### Targets: what can be clicked

Each window gives its targets from the same rectangles its click test uses, so a click at a target's centre picks that
target. `id` is a logical id, stable while the thing is there, in lower case: `topic:ring`, `service:persuasion`,
`link:ring`, `choice:1`, `button:goodbye`, `bar:text`, `tab:weapons`, `item:chargen dagger`, `menu:drop one`,
`button:2`. The same id twice in one window gets `#2`, `#3` after it (two rows of the same item). `rec` is the record id
behind it (the item's, the topic's) where there is one. `on` false = drawn but refused (a greyed topic while a choice
waits, a scroll bar with nothing to scroll). `key` is the keyboard key that does the same as the click (a message box's
`1` to `9`, `Esc` for Goodbye and Close), null when there is none.

### Generations: never a click on a stale layout

Each window's `gen` moves whenever anything it reports changes (a text, a target's rectangle, label, enabled state or
presence), but not when only the pointer, `hover` or `sel` changed; the view's HUD lines never move the `game` window's.
The screen's `gen` moves when any window's does or a window opens or closes. It is worked out when a report is made,
from what the report holds, so it costs nothing while nobody asks. A scripted click reads the window's targets, then
right before the click reads the report again: if that window's `gen` moved, it reads the targets again instead of
clicking.

## Worked example 1: the dialogue window

Fargoth in Seyda Neen, the pointer on the topic "ring". The rectangles follow the window's layout in the small console
letters (4 x 6, rows 8 high; the right column at x 202, its rows from y 54); the list and the texts are shortened and
the counters illustrate the form.

```
aw-screen 1 {"r":"screen","seq":3,"frame":18342,"gen":12,"why":"ask","ms":915320,"size":[320,200],"top":"dialogue","input":"dialogue","pointer":{"win":"dialogue","x":254,"y":81,"down":false}}
aw-screen 1 {"r":"window","z":0,"name":"dialogue","gen":4,"modal":true,"rect":[8,6,304,188],"title":"Fargoth"}
aw-screen 1 {"r":"window","z":1,"name":"game","gen":7,"modal":false,"rect":null,"title":null}
aw-screen 1 {"r":"text","win":"dialogue","kind":"title","rect":[146,11,28,9],"text":"Fargoth"}
aw-screen 1 {"r":"text","win":"dialogue","kind":"line","rect":[14,25,144,6],"text":"Hello, outlander. Sorry, but I don't"}
aw-screen 1 {"r":"text","win":"dialogue","kind":"value","rect":[242,25,24,6],"text":"60/100"}
aw-screen 1 {"r":"text","win":"dialogue","kind":"line","rect":[14,33,72,6],"text":"have time to talk."}
aw-screen 1 {"r":"text","win":"dialogue","kind":"label","rect":[204,39,28,6],"text":"Find: _"}
aw-screen 1 {"r":"text","win":"dialogue","kind":"label","rect":[204,54,40,6],"text":"Persuasion"}
aw-screen 1 {"r":"text","win":"dialogue","kind":"label","rect":[204,70,40,6],"text":"background"}
aw-screen 1 {"r":"text","win":"dialogue","kind":"label","rect":[204,78,16,6],"text":"ring"}
aw-screen 1 {"r":"text","win":"dialogue","kind":"label","rect":[240,180,28,6],"text":"Goodbye"}
aw-screen 1 {"r":"target","win":"dialogue","kind":"service","id":"service:persuasion","rect":[202,53,104,8],"label":"Persuasion","rec":null,"on":true,"hover":false,"sel":true,"key":null}
aw-screen 1 {"r":"target","win":"dialogue","kind":"topic","id":"topic:background","rect":[202,69,104,8],"label":"background","rec":"background","on":true,"hover":false,"sel":false,"key":null}
aw-screen 1 {"r":"target","win":"dialogue","kind":"topic","id":"topic:ring","rect":[202,77,104,8],"label":"ring","rec":"ring","on":true,"hover":true,"sel":false,"key":null}
aw-screen 1 {"r":"target","win":"dialogue","kind":"button","id":"button:goodbye","rect":[202,179,104,8],"label":"Goodbye","rec":null,"on":true,"hover":false,"sel":false,"key":"Esc"}
aw-screen 1 {"r":"target","win":"dialogue","kind":"bar","id":"bar:text","rect":[196,23,5,165],"label":"","rec":null,"on":false,"hover":false,"sel":false,"key":null}
aw-screen 1 {"r":"target","win":"dialogue","kind":"bar","id":"bar:list","rect":[302,53,5,120],"label":"","rec":null,"on":false,"hover":false,"sel":false,"key":null}
aw-screen 1 {"r":"end","seq":3,"frame":18342,"gen":12,"windows":2,"texts":9,"targets":6,"hidden":0,"cut":0,"cost_us":0}
```

The divider row under the service entries is no target. A link inside the answer text is a target of kind `link`
(`link:ring`), each run of it on screen its own rectangle; a Choice line is `choice:N`, N its row on the page, from 1
in the order the answer's Choice command lists them, never the number the script gives it (an answer offering only
its Choice 3 and Choice 4, as Yngling Half-Troll's on the Hlaalu Hortator does, shows them as `choice:1` and
`choice:2`; `dbg autodialogue guided choice:N` picks the same row), and while one waits the topics and Goodbye have `on`
false. The persuasion page's rows are of kind `row`
(`row:admire`, `row:bribe 10 gold`), as are the service pages' rows.

## Worked example 2: the inventory window

The Weapons tab open, the census dagger worn, the pointer on its row. The rectangles are the inventory's click tests:
the tabs in two rows from x 130, 12 high; the item rows 16 high from y 54, from x 128 to the scroll bar (to x 312 with
no bar); Close over its hint. The texts are shortened (the tab labels and the hints are texts too).

```
aw-screen 1 {"r":"screen","seq":5,"frame":20410,"gen":15,"why":"ask","ms":1002440,"size":[320,200],"top":"inventory","input":"inventory","pointer":{"win":"inventory","x":216,"y":62,"down":false}}
aw-screen 1 {"r":"window","z":0,"name":"inventory","gen":9,"modal":true,"rect":[2,2,316,196],"title":"Iron Dagger"}
aw-screen 1 {"r":"window","z":1,"name":"game","gen":7,"modal":false,"rect":null,"title":null}
aw-screen 1 {"r":"text","win":"inventory","kind":"title","rect":[136,6,48,9],"text":"Iron Dagger"}
aw-screen 1 {"r":"text","win":"inventory","kind":"text","rect":[56,23,19,5],"text":"7/165"}
aw-screen 1 {"r":"text","win":"inventory","kind":"text","rect":[152,58,43,5],"text":"Iron Dagger"}
aw-screen 1 {"r":"text","win":"inventory","kind":"text","rect":[252,58,31,5],"text":"Equipped"}
aw-screen 1 {"r":"text","win":"inventory","kind":"text","rect":[132,153,83,5],"text":"Weight 3.00  Value 10"}
aw-screen 1 {"r":"target","win":"inventory","kind":"tab","id":"tab:all","rect":[130,20,28,12],"label":"All","rec":null,"on":true,"hover":false,"sel":false,"key":null}
aw-screen 1 {"r":"target","win":"inventory","kind":"tab","id":"tab:weapons","rect":[158,20,48,12],"label":"Weapons","rec":null,"on":true,"hover":false,"sel":true,"key":null}
aw-screen 1 {"r":"target","win":"inventory","kind":"tab","id":"tab:armour","rect":[206,20,48,12],"label":"Armour","rec":null,"on":true,"hover":false,"sel":false,"key":null}
aw-screen 1 {"r":"target","win":"inventory","kind":"tab","id":"tab:clothing","rect":[254,20,60,12],"label":"Clothing","rec":null,"on":true,"hover":false,"sel":false,"key":null}
aw-screen 1 {"r":"target","win":"inventory","kind":"tab","id":"tab:potions","rect":[130,32,44,12],"label":"Potions","rec":null,"on":true,"hover":false,"sel":false,"key":null}
aw-screen 1 {"r":"target","win":"inventory","kind":"tab","id":"tab:ingredients","rect":[174,32,66,12],"label":"Ingredients","rec":null,"on":true,"hover":false,"sel":false,"key":null}
aw-screen 1 {"r":"target","win":"inventory","kind":"tab","id":"tab:books","rect":[240,32,40,12],"label":"Books","rec":null,"on":true,"hover":false,"sel":false,"key":null}
aw-screen 1 {"r":"target","win":"inventory","kind":"tab","id":"tab:misc","rect":[280,32,30,12],"label":"Misc","rec":null,"on":true,"hover":false,"sel":false,"key":null}
aw-screen 1 {"r":"target","win":"inventory","kind":"row","id":"item:chargen dagger","rect":[128,54,184,16],"label":"Iron Dagger","rec":"chargen dagger","on":true,"hover":true,"sel":true,"key":null}
aw-screen 1 {"r":"target","win":"inventory","kind":"button","id":"button:close","rect":[132,176,44,8],"label":"I/Esc close","rec":null,"on":true,"hover":false,"sel":false,"key":"Esc"}
aw-screen 1 {"r":"end","seq":5,"frame":20410,"gen":15,"windows":2,"texts":5,"targets":10,"hidden":0,"cut":0,"cost_us":0}
```

With more than six items the scroll bar is `bar:list`. The right button's menu, while open, holds the window's clicks:
its targets are the menu's entries named after their words (`menu:equip`, `menu:drop one`, `menu:info`); the count box
holds them the same way with `button:ok`, `button:cancel` and `slider:count`. While the item information box is open
the window gives no targets (its own controls are not in the report yet).

## Worked example 3: a message box with buttons

A script's box over play with three buttons, the pointer on the second. The box and its buttons use the message box's
own layout (centred, at most 300 wide, buttons sized to their labels); the numbers here illustrate the form.

```
aw-screen 1 {"r":"screen","seq":7,"frame":21007,"gen":18,"why":"push","ms":1031900,"size":[320,200],"top":"messagebox","input":"messagebox","pointer":{"win":"messagebox","x":160,"y":107,"down":false}}
aw-screen 1 {"r":"window","z":0,"name":"messagebox","gen":1,"modal":true,"rect":[10,72,300,56],"title":null}
aw-screen 1 {"r":"window","z":1,"name":"game","gen":7,"modal":false,"rect":null,"title":null}
aw-screen 1 {"r":"text","win":"messagebox","kind":"text","rect":[92,80,136,9],"text":"Would you like to rest here?"}
aw-screen 1 {"r":"text","win":"messagebox","kind":"text","rect":[99,99,17,9],"text":"Yes"}
aw-screen 1 {"r":"text","win":"messagebox","kind":"text","rect":[156,99,13,9],"text":"No"}
aw-screen 1 {"r":"text","win":"messagebox","kind":"text","rect":[206,99,26,9],"text":"Later"}
aw-screen 1 {"r":"target","win":"messagebox","kind":"button","id":"button:1","rect":[83,96,48,22],"label":"Yes","rec":null,"on":true,"hover":false,"sel":false,"key":"1"}
aw-screen 1 {"r":"target","win":"messagebox","kind":"button","id":"button:2","rect":[139,96,48,22],"label":"No","rec":null,"on":true,"hover":true,"sel":true,"key":"2"}
aw-screen 1 {"r":"target","win":"messagebox","kind":"button","id":"button:3","rect":[195,96,48,22],"label":"Later","rec":null,"on":true,"hover":false,"sel":false,"key":"3"}
aw-screen 1 {"r":"end","seq":7,"frame":21007,"gen":18,"windows":2,"texts":4,"targets":3,"hidden":0,"cut":0,"cost_us":0}
```

Enter, Space and E press the button whose `sel` is true; the pointer moving onto a button makes it the selection, as
the original's mouse does. `dbg pointer` moves the box's own pointer while a box is open.

## The other windows' targets

Like the three windows above, these give their targets from the rectangles their own click tests use, so a click at a
target's centre does what the target names. Ids are in lower case as everywhere.

| Window | Targets | Keys |
|---|---|---|
| `listbox` (the console-font list boxes: the debug pickers, the gym's menus, the repair window, the script browser) | `tab:NAME` (the category buttons; `sel` the one chosen), `filter:NAME` (the filter buttons; `sel` the one on), `row:LABEL` (each row shown: the label up to its tab, the record id after the tab as `rec`; `on` false for a row the box refuses, drawn dim; `sel` the selected row), `down:LABEL` and `up:LABEL` (a box that steps a value: the triangles at the ends of its rows), `bar:list` (the scroll bar, while there are more rows than shown), `check:WORDS` (the switch row), `setting:down` and `setting:up` (the halves of the setting row) | `Space` turns the switch |
| `levelup` (the level-up box) | `attribute:NAME` (the eight attributes; `on` false at 100; `sel` the keyboard's focus), `button:ok` (`on` false until every point is placed: OK then only says so) | `1` to `8`, `Enter` |
| `book` (a book, a scroll or a note open) | `button:prev`, `button:next` (while there is a page that way), the action's button by its word (`button:take`, `button:steal`, `button:duties`, `button:accept`), `button:close`, and each picture of the pages shown, `card:N` (N the picture's number; its box the card's, or the picture's own for one drawn in the text) | `Left`, `Right`, `Enter`, `Esc`; `Tab` the first picture |
| `death` (the death box: the most recent save to load, the main menu, or the fight to try again) | `button:load`, `button:menu`, `button:retry` (named by what each does, whatever the game's words on them; `on` false once one is chosen; `sel` the one Enter presses) | `Y` the first button, `N` the menu; `Enter`, `Space` or `E` the selected one; `Left`, `Right`, `A`, `D` and `Tab` move the selection |
| `container` (the container strip) | `button:close`, `button:take all`, a body's dispose button by its word; `side:container` and `side:inventory` (the side names; `sel` the side shown); `arrow:left` and `arrow:right` (`on` false when the side has no more that way); `item:ID` (each cell in view, its record id as `rec`; clicking the selected cell again takes or puts it) | `Esc`, the take-all and dispose keys as the strip's own line names them, `1`, `2`, `PgUp`, `PgDn`, `Enter` on the selected cell |

The list box and the container strip take every key and click while open, so they are modal in the report (the strip
although the keys stay with the game). Their lines are drawn letter by letter in the console's letters; each line is
recorded whole as it is drawn, so their texts are in the report too, as is the reader's line of keys. A page of a book
turns on a click on its left or right half as Prev and Next do; those halves are not targets, since a picture card can
lie on them, as can a picture drawn in the text. While a picture is shown full screen it takes every key and click back to the pages, and the reader gives
no target. While the strip's closing question is up its two buttons are its targets (`button:1`, `button:2`, keys `1`
and `2`); while the count box over a stack is up the strip gives no target.

The death box comes after the player's death, once the body has fallen, and stays until a button is chosen. It is
modal: the state file's screen line reads `death` while it is drawn (so `waitfor screen death` waits for it), and the
step executor does not count the map as in play (`waitfor loaded` waits for the load it starts). Its question (the
game's own, with the most recent save's name; with no save, whether to try the fight again) is a text of the window. `dbg pointer` moves the box's own pointer, as
for a message box; a click on a button chooses it.

## How a scripted run uses it

1. Ask `dbg screen`; take the report whose `end` arrives.
2. Find the target by window and id. A topic row the list does not draw: click `bar:list` at its down arrow, a line a
   click, reading the targets again after each, to the list's end, then at its up arrow to its start. Not there:
   TARGET NOT FOUND.
3. Move the pointer to its centre (`dbg pointer to X Y`), ask again: the target's `hover` must be true and the window's
   `gen` unchanged (moved: read the targets again). Not hovered: HOVER FAILED.
4. Press and release (`dbg pointer down`, `dbg pointer up`); what was picked is read from the window's own lines or the
   next report. Another target: WRONG SELECTION. The right one with the wrong result: WRONG OUTCOME.
5. A target whose label is not among the window's drawn texts in its rectangle, or a state the game reports that no
   drawn text shows (a notice), is NOT SHOWN.

In a conversation, `dbg autodialogue` takes steps 2 to 4 itself, frame by frame, with the window's own targets and
pointer, and ends each run with the first of the four failures above or OK
([Talking by script](FS-UAE-DEVELOPMENT.md#talking-by-script)).

`tools/screen_report.py` reads the lines (the reference reader: `parse` gives the complete reports and refuses a line
that is not of the schema; `window`, `target`, `centre`, `texts_in` and `shown` answer the questions above; run on a
console log it prints each report). `tests/test_screen_report.py` reads this page's three examples with it, and the
lines the engine's own rules write (`tests/aga_screen_test.c`).

## The run log's line

While a batch of debug steps runs, each report the engine prints (asked or pushed) is also written to that batch's run
log as ONE line, tagged there with the step that was running, so the log of a run shows what was on screen at each step
and a scripted playthrough can react to what interrupts it (an arrest, a guard's greeting, a message box, the level-up
window, the death box). The line never holds a `|`, has no line end and is at most 900 bytes (a longer one is cut and ends in `...`):

```
screen seq=9 why=ask gen=1 f=509 top=messagebox input=messagebox stack=messagebox:1,dialogue:1,game:1 title="" texts="Rest here?" / "Yes" / "No" / "Later" targets=button:1,button:2,button:3
```

`stack` is every window, top first, with its own generation. `title`, `texts` and `targets` are those of the window that
takes the input (the top modal one, else `game`): its texts in reading order without its title (over play the notice's
lines come first and the view's HUD lines are left out), and the ids of its targets that take a click now (`on`). In
the quoted texts `"` and `\` are escaped; any other byte outside printable ASCII, any `|` and (in a name or an id) any
`,` is written `\u00XX`. `logged` in `tools/screen_report.py` reads it back.

## What it costs

Off (the default): nothing in play. Nothing is read or worked out per frame: the frame loop tests one pointer that is set
only while a report is wanted, and the drawing routines test the recorder's pointer as they did before (NULL in play).
No memory is held: a report takes about 220 KB of free memory for one frame and gives it back (`dbg screen status`
says the exact size).

Asked or pushed: the frame the report describes records what its UI routines draw (one call per box, button and text),
and after the frame the report is put together, its generations worked out and its lines printed; `cost_us` in its end
line is that after-frame time. With push on, the windows' open state and their counters are compared once a frame (no
text is read or formatted), and a report is made only on a change.

Measured in the game in two sessions (11 December 2026, the v0.0.73-dev2 image with this engine, 32 MB Fast, Seyda
Neen, the emulated frame about 66 to 80 ms; in the second the emulated machine ran at about three quarters of its real
speed; also in docs/performance/DEBUG_COST.md):

| What | Measured | Read from |
|---|---|---|
| Push off | one pointer test a frame; too small to measure | the source |
| Push on, nothing changing | first session: 4.3 us a frame in play (453 frames), 1.1 us in the conversation (382 frames), 1.8 us in the inventory (365 frames); second: 7.0 us in play (245 frames), 23.5 us in the conversation (141 frames) | `dbg screen status` |
| One report of the view alone (no window, no text) | 0.27 to 1.5 ms, once 4.4 ms | `cost_us` |
| One report: a notice over play, the debug HUD's lines, a message box (5 texts, 1 target) | 0.8 to 2.3 ms, 6.5 ms, 2.9 to 3.8 ms | `cost_us` |
| One report: the inventory (22 to 35 texts, 10 to 16 targets) | 2.0 to 6.7 ms | `cost_us` |
| One report: the conversation (17 to 24 texts, 13 targets) | 2.5 to 10.9 ms; three reports 24.9 to 30.5 ms, the first conversation report of each session among them | `cost_us` |

`dbg screen status` gives the last report's time apart: putting it together (the windows, the texts' attribution, the
order, the generations) and printing its lines (the console and its log). Read after each report of the second
session:

| Report | Lines | Put together | Printed |
|---|---|---|---|
| Play with the debug HUD (7 texts) | 11 | 1.2 ms | 5.5 ms |
| The view alone | 3 | 1.3 ms | 0.3 ms |
| The conversation, its first report | 34 | 22.1 ms | 5.0 ms |
| The conversation, the same screen asked again, then pushed | 34 | 5.5 ms, 4.3 ms | 5.5 ms, 2.5 ms |
| The conversation after a topic, pushed, then asked | 41 | 2.3 ms, 1.9 ms | 8.3 ms, 2.2 ms |
| The message box | 10 | 1.5 ms | 2.4 ms |
| The inventory (33 texts, 16 targets) | 53 | 2.0 ms | 4.8 ms |

So the long first conversation report lies in putting it together, not in printing it; the conversation's later reports
take 1.9 to 5.5 ms to put together. Why the first one is slow is not measured yet (one guess is the emulator's first run
of the conversation's code); the first session's other long one (24.9 ms, after a topic) was not timed apart. Printing
takes 0.3 to 8.3 ms and is the larger part of most reports. A report's frame is
one frame; push adds a report only when a window changes.

## What is not in it yet

- Target lists of the other windows (barter, magic, rest and wait, journal, the map, the save menu, the character
  windows, the gallery, the game's menus), the count box over the container strip and the item information box's own
  controls: they appear with their texts and no targets until their slice gives them.
- Texts drawn letter by letter in the console's letters outside the dialogue window, the list box, the reader's line
  of keys and the container strip (the action line under the crosshair's name, the game's own menus): the name is
  there, those lines are not. The HUD's lines (`dbg hud on`) and the inventory's small letters are drawn whole and are
  there.
- Hover and selection changes alone do not move a generation, so push prints no report for them; ask for one.
