# TOOLKIT-WORLD-FORMAT-STALE-64: The 3D Map Inspector cannot open a current CHIM open world

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 7 December 2026, in v0.0.72-dev7 |
| Last checked | 7 December 2026, in v0.0.72-dev5, a test, the fault not seen (time not recorded) |
| Status reason | The fix is confirmed: confirmed by a test, v0.0.72-dev5 line (07affb6a6, gate 16142), 7 December 2026. |
| Filed | By someone not recorded, on 11 November 2026, time not recorded, in v0.0.64-dev4 |
| Closed | By a worker, on 7 December 2026 at 19:00 UTC, in v0.0.72-dev7; the maintainer was not asked; fixed (07affb6, gate 15001) |
| Where | Toolkit 3D Map Inspector, CHIM world panel (amiwind-toolkit/chim-reader.js) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 10 November 2026, in v0.0.64-dev3 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.72-dev1 |
| Severity | medium: The open-world inspector and its memory heatmap are unusable on current builds; the game is unaffected. |
| Family | Menus, HUD, map screen and text (`ui-text`) |
| Feature | The Toolkit and the project's tools (`tooling`) |
| Playtest version | none: found in source (development branch, tests or gates), not in a playtest build |
| From commit | source and engine 868a23a |
| CHIM engine version | none: legacy engine |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.71 (5fadedf2) | 2026-12-03 | gate 15001 | the item that carried the fix is finished |
| shipped | a numbered build | v0.0.72-dev1 (34e3557, build 2026_12_03_v0.0.72-dev1_full-build-chim-main-memory-46-whole-world-proof_34e3557) | 2026-12-03 | the delivered build's commit holds the fix commit 5fadedf2 (git merge-base, checked 2026-12-04); the fix commit is the integration head the sweep recorded; the earliest delivered build holding it | a numbered build the master builder passed holds the fix (the earliest found, searching its builds in date order) |
| confirmed by a test | a test | v0.0.72-dev5 line (07affb6a6, gate 16142) | 2026-12-05 | tests/test_toolkit_chim.py::ToolkitChimVersionTests.test_the_reader_lists_every_format_the_builder_writes passed in gate 16142 on 07affb6a6 (10405 tests run, 0 failures, 0 errors), which holds the fix f2bbb24c2 | A tooling fault: the test checks that the Toolkit reader lists every world and store format the builder writes; the game is not involved, so no play check applies. |
| confirmed by a test | a test | v0.0.72-dev5 line (07affb6a6, gate 16142) | 2026-12-07 | closing record: the test confirmation of 2026-12-05 read against the whole entry, with the same module's tests that open a generated world of format 0.11 in the inspector and find the frame that holds a cell, all passed in gate 16142 | the inspector reads every world format the builder writes and opens a 0.11 world with generated terrain; nothing of the entry is left open |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-11-10 | v0.0.64-dev3 | noticed | source | - | - | - | audit | - |
| 2026-11-11 | v0.0.64-dev4 | filed | - | - | - | - | someone not recorded | - |
| 2026-11-17 14:31 +0200 | v0.0.67-dev1 | seen again | - | - | - | - | - | seen again on the served v0.0.66 world (format 0.11: 94,901 generated terrain records, 97 compact, 3,655 plain; 48-byte placement records): opening a cell of the open world from the World tab cannot show its frame |
| 2026-12-07T19:00Z | v0.0.72-dev7 | fixed | 07affb6 | - | - | - | a worker | fixed; the maintainer was not asked |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-11-10: reported in v0.0.64-dev3
- 2026-11-17 14:31 +0200: seen again in v0.0.67-dev1: seen again on the served v0.0.66 world (format 0.11: 94,901 generated terrain records, 97 compact, 3,655 plain; 48-byte placement records): opening a cell of the open world from the World tab cannot show its frame
- 2026-12-03: fixed in source: a gated commit, v0.0.71 (5fadedf2); gate 15001: the item that carried the fix is finished
- 2026-12-03: shipped: a numbered build, v0.0.72-dev1 (34e3557, build 2026_12_03_v0.0.72-dev1_full-build-chim-main-memory-46-whole-world-proof_34e3557); the delivered build's commit holds the fix commit 5fadedf2 (git merge-base, checked 2026-12-04); the fix commit is the integration head the sweep recorded; the earliest delivered build holding it: a numbered build the master builder passed holds the fix (the earliest found, searching its builds in date order)
- 2026-12-05: confirmed by a test: a test, v0.0.72-dev5 line (07affb6a6, gate 16142); tests/test_toolkit_chim.py::ToolkitChimVersionTests.test_the_reader_lists_every_format_the_builder_writes passed in gate 16142 on 07affb6a6 (10405 tests run, 0 failures, 0 errors), which holds the fix f2bbb24c2: A tooling fault: the test checks that the Toolkit reader lists every world and store format the builder writes; the game is not involved, so no play check applies.
- 2026-12-07: confirmed by a test: a test, v0.0.72-dev5 line (07affb6a6, gate 16142); closing record: the test confirmation of 2026-12-05 read against the whole entry, with the same module's tests that open a generated world of format 0.11 in the inspector and find the frame that holds a cell, all passed in gate 16142: the inspector reads every world format the builder writes and opens a 0.11 world with generated terrain; nothing of the entry is left open

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.67-dev1 (17 November 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Symptom

Opening a build's `chim-world` folder in the 3D Map Inspector stops at the index with "CHIM world format 0.11,
expected 0.5 or 0.7". The open world of current builds is written in format 0.11, so no frame can be shown.

## Where

`amiwind-toolkit/chim-reader.js`: the world reader accepts formats 0.5 and 0.7 only. The builder has since moved
through 0.8 (56-byte placed records), 0.9 (reach records), 0.10 and 0.11 (terrain changes); the reader was not
carried along.

## How it happened

Each format step registered itself with the builder's Python reader (`tools/chim/*.py` add their version to
`chim.format.READ_VERSIONS`), but the Toolkit's JavaScript reader has its own list and its own record layouts.

## Why it was not caught

The Toolkit tests read synthetic worlds written in format 0.5 and 0.7 only.

## Reproduction

Always, on any build of v0.0.64.

## Repair

Not a version-list change alone: the frame and chunk readers must learn the 56-byte placed records and the
later chunk and terrain records, checked against the Python reader on synthetic worlds of every format. The CHIM
room path (interior store) already reads 0.5 to 0.13, because the store index and room records kept their layout.

Fix in source (v0.0.67): the reader takes 0.5 to 0.12. A generated terrain record (`THG1`, 0.11, both record
versions) is generated into the terrain image by a port of `tools/chim/thgt.py`'s generator, in the same double
arithmetic, so the image is the builder's byte for byte; a compact one (`TRC1`, 0.10) is expanded as
`tools/chim/terc.py` does; a chunk head's record size selects the 56-byte placed records (0.8), whose model turns by
all three angles; `CHK2`/`CHK3` reach references (0.9) are resolved to their owner records; the light level in a 0.12
record's flags is read. The v0.0.66 world holds 94,901 generated, 97 compact and 3,655 plain terrain records and
48-byte records.

## Verification

Open the dev build's `chim-world` folder and show a frame; the test suite reads a synthetic world of each format.
`tests/test_toolkit_chim.py` builds a world of each later format with the builder's own code (placed records with
tilts, reach references, compact terrain, generated terrain of both record versions) and compares every terrain lump,
count, byte figure and the ring scan with the Python reader and the heap gate. On the v0.0.66 world, frames of
Balmora, Seyda Neen, Vivec and the open land read with no problem, through the served build as well.

## Prevention

A test that fails when the builder writes a world format the Toolkit reader does not list
(`ToolkitChimVersionTests` in `tests/test_toolkit_chim.py`).

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Menus, HUD, map screen and text (`ui-text`). Menus, HUD, map screen, fonts and messages. See [families](README.md#families).

- [ACTIVE-EFFECTS-BOX-320-LINES-CUT-75](ACTIVE-EFFECTS-BOX-320-LINES-CUT-75.md): With about 64 different effects active, the last lines of the Active Effects list can be missing without a word
- [AIM-BOX-NO-WEIGHT-VALUE-72](AIM-BOX-NO-WEIGHT-VALUE-72.md): Aiming at an item shows only its name and the Take or Steal hint, not its weight and value
- [ALCHEMY-WINDOW-TEXT-ON-FRAME-EDGE-76](ALCHEMY-WINDOW-TEXT-ON-FRAME-EDGE-76.md): The alchemy window's labels and list start on the inner edge of their frames
- [ARRIVAL-LONG-FRAME-DEV6-59](ARRIVAL-LONG-FRAME-DEV6-59.md): Arriving in Seyda Neen, the first frame of play lasts about 13 to 15 seconds; v0.0.59-dev6 test sessions stopped on it as a stall
- [AW-20260928-09](AW-20260928-09.md): Papers unreadable
- [AW-20260928-13](AW-20260928-13.md): New Game confirmation defaults to Cancel
- [AW25-03](AW25-03.md): Map marker reported stale; HUD lacked global/local positions
- [BARTER-COUNT-BOX-NO-HOW-MANY-LINE-75](BARTER-COUNT-BOX-NO-HOW-MANY-LINE-75.md): The Barter window's count box shows only the thing's name, without the game's question to buy or sell how many, and a stack cannot be traded whole or one at a time without it
- [BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75](BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75.md): The Barter window leaves the player's things the merchant does not buy out of the player's grid instead of listing them and refusing them when chosen
- [BARTER-SELECTED-CELL-NO-ICON-75](BARTER-SELECTED-CELL-NO-ICON-75.md): The Barter window draws the selected item's cell as an empty frame without its icon
- [BARTER-TABS-HIDE-PLAYER-ITEMS-75](BARTER-TABS-HIDE-PLAYER-ITEMS-75.md): The Barter window's Magic and Misc tabs show nothing on the player's side, and the merchant's scrolls appear under Misc
- [BARTER-TRADE-WINDOW-MISSING-67](BARTER-TRADE-WINDOW-MISSING-67.md): Missing: the original trade window: an offer the player changes, a running total of both sides, the merchant gold limit and restocking, haggling
- [BLANK-PAPER-READ-60](BLANK-PAPER-READ-60.md): A blank sheet of paper offers Read although it has no text
- [BODY-WINDOW-ARROWS-PLACED-78](BODY-WINDOW-ARROWS-PLACED-78.md): The body window's page triangles sit far from the item row
- [BOOK-DAEDRIC-FACE-DRAWN-LATIN-73](BOOK-DAEDRIC-FACE-DRAWN-LATIN-73.md): Text marked for the Daedric font in 137 books and scrolls (the incantation line of most magic scrolls and two letters) is drawn in the ordinary book font
- [BOOK-PICTURE-MARKER-SHOWN-67](BOOK-PICTURE-MARKER-SHOWN-67.md): A book shows a line with a literal picture marker where the original draws an image (seen in a book on the stars, page 3 of 15)
- [BOOK-PICTURES-DROPPED-75](BOOK-PICTURES-DROPPED-75.md): Pictures inside books and notes are left out: the reader shows only their text
- [BOOK-TEXT-MACROS-58](BOOK-TEXT-MACROS-58.md): A book read where it lies shows the text defines as written (Name: %PCName Race: %PCRace Class: %PCClass)
- [CAPTION-ENDS-BEFORE-LATE-VOICE-79](CAPTION-ENDS-BEFORE-LATE-VOICE-79.md): After one long frame the caption of a spoken line can disappear a moment before the voice ends
- [CHAR-CONFIRM-BORDER-29](CHAR-CONFIRM-BORDER-29.md): Character Go back / Choose actions lack OK-style frames
- [CHARGEN-ABILITY-DESCRIPTIONS-65](CHARGEN-ABILITY-DESCRIPTIONS-65.md): The birthsign and race menus do not show what an ability or a special power does
- [CHARGEN-CLASS-CHOICE-NOT-ORIGINAL-71](CHARGEN-CLASS-CHOICE-NOT-ORIGINAL-71.md): Character creation's class step opens the class list at once; the original first offers a choice of answering the officer's questions, picking from the list or making a custom class, and asks the questions one at a time
- [CHARGEN-LINES-TOUCH-IMAGE-FONT-72](CHARGEN-LINES-TOUCH-IMAGE-FONT-72.md): With the image's own fonts, lines of the race window's stats box and of the class list are drawn close enough to touch
- [CHARGEN-OWN-CLASS-NAME-DESCRIPTION-72](CHARGEN-OWN-CLASS-NAME-DESCRIPTION-72.md): The Make your own class window has no class name field and no Description button; the own class is always named Custom class
- [CHARGEN-QUESTION-SUBTITLE-COVERS-ANSWER-72](CHARGEN-QUESTION-SUBTITLE-COVERS-ANSWER-72.md): At the class step's first question, the box of the officer's spoken line is drawn over the lower part of the question window and hides the end of the third answer
- [CHIM-REGION-DOORS-NO-PROMPT-42](CHIM-REGION-DOORS-NO-PROMPT-42.md): Doors in CHIM region cells show no entrance at all (no prompt, not even Interior unavailable), e.g. every door in Khuul
- [CLASS-LIST-LAYOUT-62](CLASS-LIST-LAYOUT-62.md): The class choice window runs its lists together without separating lines
- [COMBAT-NPC-GREETING-SUBTITLE-72](COMBAT-NPC-GREETING-SUBTITLE-72.md): A person fighting the player shows the greeting subtitle "All right, I'm listening" during the fight
- [CONSOLE-HELP-HINT-LINE-JOINED-73](CONSOLE-HELP-HINT-LINE-JOINED-73.md): At a map load the console's help hint is not ended by a line break, so the next console line is drawn on the same row
- [CONSOLE-MAP-TITLE-LETTERS-SCRAMBLED-73](CONSOLE-MAP-TITLE-LETTERS-SCRAMBLED-73.md): The console's title lines at a map load (the game's name and version, the place's name) show scrambled letters, each one replaced by an unrelated plain letter
- [CONTAINER-OWNED-PROMPT-WORDING-67](CONTAINER-OWNED-PROMPT-WORDING-67.md): An owned container's aim hint reads "E: Steal" instead of "E: Open" in red, and the container window's "E: Steal" is not red
- [CONTAINER-STRIP-REDRAW-COST-59](CONTAINER-STRIP-REDRAW-COST-59.md): The container strip redraws the whole screen every frame: about 17 fps while it is open
- [CONTAINER-STRIP-TAKE-STALL-59](CONTAINER-STRIP-TAKE-STALL-59.md): A take or put in the container strip can hold the game for seconds
- [CONTAINER-TAKE-NO-CONFIRM-62](CONTAINER-TAKE-NO-CONFIRM-62.md): Taking an item from a container shows only its name; nothing says it was taken
- [CRIME-RELEASE-LINE-CUT-62](CRIME-RELEASE-LINE-CUT-62.md): The release from jail shows only its first three lines: the skills that changed are cut off
- [DBG-HELP-PAGER-PAGE-TALLER-THAN-VIEW-73](DBG-HELP-PAGER-PAGE-TALLER-THAN-VIEW-73.md): Each page of the paged debug command list is taller than the console shown on screen, so its first lines, such as a group's title, have scrolled out of view when the more line appears
- [DBG-HELP-PAGER-TITLE-SPLIT-67](DBG-HELP-PAGER-TITLE-SPLIT-67.md): The debug command list can end a page on a group's title, its separator line opening the next page
- [DBG-MWSCRIPT-SILENT-56](DBG-MWSCRIPT-SILENT-56.md): dbg mwscript on prints nothing: the switch gives no answer, so it looks as if it did nothing
- [DBG-TP-TYPED-PLACE-NOT-FOUND-67](DBG-TP-TYPED-PLACE-NOT-FOUND-67.md): dbg tp ghostgate says the place is not found and sends the player to Balmora; the list box reaches Ghostgate but also prints not found
- [DEATH-BOX-SAVE-MAP-ID-79](DEATH-BOX-SAVE-MAP-ID-79.md): The load question after a death shows an internal map ID instead of the save's title
- [DIALOGUE-ACCENTS-DROPPED-CONSOLE-FONT-73](DIALOGUE-ACCENTS-DROPPED-CONSOLE-FONT-73.md): The dialogue window draws its answers in the console font, which shows an accented letter as its plain letter: the word protégé in a Bloodmoon answer reads protege
- [DIALOGUE-ARROWS-MOVE-POINTER-60](DIALOGUE-ARROWS-MOVE-POINTER-60.md): In the dialogue window the Up and Down keys move the mouse pointer instead of the topic selection
- [DIALOGUE-BACKDROP-HUD-60](DIALOGUE-BACKDROP-HUD-60.md): The status bars stay visible behind the dialogue screen
- [DIALOGUE-CHOICE-LINE-UNMARKED-60](DIALOGUE-CHOICE-LINE-UNMARKED-60.md): An answer picked from a dialogue choice is printed like the NPC's text, not as the player's line
- [DIALOGUE-CLOSE-FRAME-FREEZE-59](DIALOGUE-CLOSE-FRAME-FREEZE-59.md): The talk window takes seconds to open
- [DIALOGUE-EXHAUSTED-TOPICS-NOT-SEEN-67](DIALOGUE-EXHAUSTED-TOPICS-NOT-SEEN-67.md): Incomplete: a topic whose answer is already in the journal is drawn greyed, but it has not been seen in a built game
- [DIALOGUE-GOODBYE-BLOCKED-HINT-67](DIALOGUE-GOODBYE-BLOCKED-HINT-67.md): While an answer waits for Continue, Goodbye does nothing and nothing shows why; requested: Goodbye and the topics greyed out, and a box "Continue the conversation first." when Goodbye is chosen
- [DIALOGUE-GOODBYE-ONLY-NOT-SEEN-67](DIALOGUE-GOODBYE-ONLY-NOT-SEEN-67.md): Incomplete: after a result script calls Goodbye only the Goodbye button is left in the window, not seen in a built game
- [DIALOGUE-HOVER-COLOURS-MISSING-73](DIALOGUE-HOVER-COLOURS-MISSING-73.md): The dialogue window shows no hover or pressed colour on topics, links and choices under the pointer, which the original has
- [DIALOGUE-ITEM-NOTICE-MISSING-61](DIALOGUE-ITEM-NOTICE-MISSING-61.md): An item a dialogue answer gives or takes shows no notice while talking
- [DIALOGUE-LINK-CHOICE-COLOURS-74](DIALOGUE-LINK-CHOICE-COLOURS-74.md): The dialogue window draws its links in a lighter blue than the original's link colour, and its Choice rows in that blue instead of the original's answer colour
- [DIALOGUE-LINK-MARK-AS-DEFINE-58](DIALOGUE-LINK-MARK-AS-DEFINE-58.md): Dialogue links lose their first two letters to a number, and the link itself, since the text defines table
- [DIALOGUE-LINKS-62](DIALOGUE-LINKS-62.md): The blue topic words in dialogue text cannot be clicked, a word is highlighted inside a longer word, and asking about a dead person gives "Who?"
- [DIALOGUE-MSGBOX-BEHIND-60](DIALOGUE-MSGBOX-BEHIND-60.md): Message boxes raised during a conversation open behind the dialogue window
- [DIALOGUE-OPEN-STALL-58](DIALOGUE-OPEN-STALL-58.md): Opening a conversation hangs the game for many seconds
- [DIALOGUE-PADDING-UNEVEN-23](DIALOGUE-PADDING-UNEVEN-23.md): Two dialogue rows had uneven vertical spacing
- [DIALOGUE-SPENT-COLOUR-LOST-AFTER-REFUSED-ANSWER-77](DIALOGUE-SPENT-COLOUR-LOST-AFTER-REFUSED-ANSWER-77.md): A heard topic can lose its spent colour when an earlier answer in its list was refused for low disposition
- [DIALOGUE-WINDOW-24-LINK-CAP-77](DIALOGUE-WINDOW-24-LINK-CAP-77.md): A dialogue answer with more than 24 links drops the links after the 24th, so topics named late in it are never learned
- [DOOR-BOX-LOCK-LEVEL-READ-FIRST-75](DOOR-BOX-LOCK-LEVEL-READ-FIRST-75.md): In the Morrowind name-label style a locked door's box can lack its Lock Level line: the level was read before the call that sets it
- [DOOR-LABEL-TOWN-PART-MISSING-72](DOOR-LABEL-TOWN-PART-MISSING-72.md): The census office's street door in Seyda Neen names its destination without the town's name that the original's destination cell carries
- [DROP-NAME-ONLY-BOX-78](DROP-NAME-ONLY-BOX-78.md): Dropping an item shows only the item name in a box, with no line saying it was dropped
- [ENCHANT-WINDOW-IN-DIALOGUE-LIST-73](ENCHANT-WINDOW-IN-DIALOGUE-LIST-73.md): Self-enchanting is shown as rows of text in the dialogue window's topic list instead of its own window
- [EXTRAS-MENU-54](EXTRAS-MENU-54.md): Requested: an Extras choice on the main menu that opens what the game holds: the arena, the dance scenes, the in-game videos, later a library of every book
- [FOCUS-BOX-NO-TRAPPED-WORD-75](FOCUS-BOX-NO-TRAPPED-WORD-75.md): In the AmiWind focus style a trapped container does not say "Trapped"
- [FOCUS-BOX-TWO-AT-ONCE-59](FOCUS-BOX-TWO-AT-ONCE-59.md): Two item boxes at once: the box of the item aimed at before stays while the next item's box is drawn below the view
- [FOCUS-BOX-UNDRAWN-ITEMS-58](FOCUS-BOX-UNDRAWN-ITEMS-58.md): The focus box showed for room items that the room does not draw, and the activate key then took nothing
- [FOCUS-BOX-ZERO-WEIGHT-VALUE-SHOWN-76](FOCUS-BOX-ZERO-WEIGHT-VALUE-SHOWN-76.md): The aimed item's box shows a weight or value of 0, and a value for keys and gold, where the original's tooltip leaves them out
- [FOCUS-NPC-OVERRIDES-ITEM-62](FOCUS-NPC-OVERRIDES-ITEM-62.md): Trying to take an item near a character talks to the character instead: the nearby character overrides the item under the crosshair
- [FOCUS-REACH-ITEM-ORIGIN-58](FOCUS-REACH-ITEM-ORIGIN-58.md): The focus box measures the reach to an item's origin, not to its nearer surface as the original does
- [FOCUS-ROWS-WINDOW-OVERFLOW-66](FOCUS-ROWS-WINDOW-OVERFLOW-66.md): In the busiest outdoor places some placed things have no focus row
- [FONT-BITMAP-INDEX-32](FONT-BITMAP-INDEX-32.md): Bitmap font path keeps the .fnt glyph order; the engine indexes by game byte (wrong characters)
- [FONT-TTF-COVERAGE-32](FONT-TTF-COVERAGE-32.md): Magic Cards TrueType font silently lacks many characters and replaces ASCII brackets with ornaments
- [HELPWIN-EXTRA-THIN-RULE-73](HELPWIN-EXTRA-THIN-RULE-73.md): The console help window draws an extra thin line under the frame above its footer
- [HUD-DEBUG-STRIP-OVER-BOXES-42](HUD-DEBUG-STRIP-OVER-BOXES-42.md): Debug coordinate strip's black fill and text cover the weapon and magic boxes
- [HUD-EFFECT-ICONS-AT-ACTION-ROW-76](HUD-EFFECT-ICONS-AT-ACTION-ROW-76.md): With the debug HUD on, the active-effect icons are drawn at the height of the aim's action row under the view
- [HUD-ENEMY-BAR-COLOUR-33](HUD-ENEMY-BAR-COLOUR-33.md): The enemy health bar draws orange, not yellow
- [HUD-FPS-NEEDS-DBG-HUD-56](HUD-FPS-NEEDS-DBG-HUD-56.md): dbg fps shows nothing unless dbg hud is on; with it, the box sits over the view near the top left
- [HUD-INTERIOR-CLOCK-CUT-54](HUD-INTERIOR-CLOCK-CUT-54.md): The dbg hud line GLOBAL XYZ: unavailable (interior) is so long that the clock is cut off
- [HUD-NOTIFY-OVERLAP-31](HUD-NOTIFY-OVERLAP-31.md): Console messages print over the location title
- [HUD-STATS-29](HUD-STATS-29.md): Health uses fixed 100; other bars hardcoded full
- [HUD-STRIP-TEXTS-OVERDRAWN-72](HUD-STRIP-TEXTS-OVERDRAWN-72.md): In the strip below the view, an aimed door's title is drawn over the line with the version and the place name, and a spoken line's box over the position read-out of the debug display
- [HUD-TEXTS-OVERLAP-67](HUD-TEXTS-OVERLAP-67.md): Two texts are drawn on top of each other in the HUD: the name of the aimed character and the place name
- [HUD-WEAPON-BOX-EMPTY-59](HUD-WEAPON-BOX-EMPTY-59.md): HUD weapon box stays empty after equipping a weapon from the console
- [HUD-WEAPON-BOX-FIST-WITH-PICK-75](HUD-WEAPON-BOX-FIST-WITH-PICK-75.md): The HUD's weapon box shows the fist while a lockpick or probe is equipped in the right hand
- [INFO-BOX-TEXT-CUT-62](INFO-BOX-TEXT-CUT-62.md): The name of an aimed door or object is drawn in a box over the view that cuts its text; before, the name was shown only below the view
- [INTERIOR-MAP-SPLIT-INTO-GRID-75](INTERIOR-MAP-SPLIT-INTO-GRID-75.md): The map in interiors is split into a visible grid of squares
- [INVENTORY-ARROWS-SCROLL-62](INVENTORY-ARROWS-SCROLL-62.md): The arrow keys do not move through any list window: dialogue topics, bartering, the inventory, containers and spells
- [INVENTORY-BURDEN-TEXT-UNREADABLE-61](INVENTORY-BURDEN-TEXT-UNREADABLE-61.md): The carried and maximum weight on the inventory burden bar cannot be read
- [INVENTORY-EQUIPPED-LABEL-67](INVENTORY-EQUIPPED-LABEL-67.md): An item the player already wears or holds still shows "E/Enter equip" in the inventory, and nothing marks it as equipped
- [INVENTORY-HOVER-NO-ITEM-INFO-73](INVENTORY-HOVER-NO-ITEM-INFO-73.md): The inventory shows no item information when the pointer rests on an item; the original shows it on hover
- [INVENTORY-ITEM-INFO-67](INVENTORY-ITEM-INFO-67.md): Requested: an item information button in the inventory that opens a box with the item's properties, where the game data has them
- [INVENTORY-NO-ARMOR-RATING-61](INVENTORY-NO-ARMOR-RATING-61.md): The inventory window shows no armour rating under the character picture
- [INVENTORY-NO-DRAG-TO-DOLL-OR-WORLD-73](INVENTORY-NO-DRAG-TO-DOLL-OR-WORLD-73.md): The inventory has no drag: an item cannot be put on the character picture or dropped into the world with the pointer
- [INVENTORY-OPEN-WINDOW-NO-REFRESH-61](INVENTORY-OPEN-WINDOW-NO-REFRESH-61.md): An item given and worn through the console while the inventory window is open does not show in that window until it is opened again
- [INVENTORY-PREVIEW-STALE-61](INVENTORY-PREVIEW-STALE-61.md): The inventory character preview does not change when equipment is put on or taken off in the window
- [INVENTORY-ROW-NO-HOVER-73](INVENTORY-ROW-NO-HOVER-73.md): The inventory window draws no hover or pressed colour on the item row under the mouse pointer, which the original's text has
- [INVENTORY-USE-NO-RESULT-NOTICE-72](INVENTORY-USE-NO-RESULT-NOTICE-72.md): Using a potion from the inventory with the use key gives no word on screen
- [INVENTORY-WORN-COPY-SHARES-ROW-73](INVENTORY-WORN-COPY-SHARES-ROW-73.md): A worn piece and a carried copy of the same kind share one inventory row, and its information shows the carried copy's condition, so the worn piece's wear is not visible there
- [ITEM-ICONS-MISSING-62](ITEM-ICONS-MISSING-62.md): The container window shows clothing, armour, books, scrolls and potions as text without a picture, and the pictures it does show are small and sit in the corner of the slot, on a brown background
- [ITEM-INFO-ACTION-LABEL-CUT-73](ITEM-INFO-ACTION-LABEL-CUT-73.md): The item details box cuts its action button's label off mid-word: a repair hammer's "Use to repair items" shows as "Use to repair i"
- [ITEM-VIEW-ENTER-UNEQUIPS-67](ITEM-VIEW-ENTER-UNEQUIPS-67.md): In the inventory's item information view, Enter unequips the item being viewed instead of only closing the view
- [JOURNAL-HYPERLINKS-QUEST-ENTRIES-67](JOURNAL-HYPERLINKS-QUEST-ENTRIES-67.md): Incomplete: the journal hyperlinks work on topic pages only: the quest entries (the dated pages) carry no link spans
- [JOURNAL-INDEX-LETTERS-OVERLAP-75](JOURNAL-INDEX-LETTERS-OVERLAP-75.md): The letters of the journal's Topics index touch and overlap the letters above and below them
- [JOURNAL-LOOK-NOT-ORIGINAL-75](JOURNAL-LOOK-NOT-ORIGINAL-75.md): The journal's day headings, entry links and letter index do not look like the original's
- [JOURNAL-NOTICE-EMPTY-ENTRY-67](JOURNAL-NOTICE-EMPTY-ENTRY-67.md): Incomplete: the journal updated notice is shown for a new entry with empty text, where OpenMW skips it
- [JOURNAL-QUEST-ENTRIES-NOT-SEEN-67](JOURNAL-QUEST-ENTRIES-NOT-SEEN-67.md): Incomplete: the quests and their finished and restart marks in the journal book are not seen in a built game
- [JOURNAL-TOPIC-LETTER-INDEX-68](JOURNAL-TOPIC-LETTER-INDEX-68.md): The journal's Topics view lists every topic in one scrolling list instead of the original's A to Z letter index
- [JOURNAL-TOPIC-LETTERS-NOT-CLICKABLE-75](JOURNAL-TOPIC-LETTERS-NOT-CLICKABLE-75.md): The journal's Topics letter index does not react to the mouse: no letter highlights under the pointer and a click opens nothing
- [JOURNAL-TOPIC-PAGE-HINT-MINUS-ONE-75](JOURNAL-TOPIC-PAGE-HINT-MINUS-ONE-75.md): The journal's line under a topic page shows a quest counter of -1 and the quest list's keys
- [JOURNAL-TOPIC-PAGES-VALUES-AT-READ-67](JOURNAL-TOPIC-PAGES-VALUES-AT-READ-67.md): Incomplete: the journal topic pages fill the %-values of an entry when the page is read, not when it was said
- [KEY-ONLY-LOCK-PICK-PROMPT-75](KEY-ONLY-LOCK-PICK-PROMPT-75.md): A lock opened only by its key offers "Pick lock" when a lockpick is readied
- [LEVEL-UP-MISSING-57](LEVEL-UP-MISSING-57.md): Requested: levelling as in the original: skills rise with use, the level-up box with its text and sound, attributes raised, the new values used by every check
- [LEVELUP-BOX-VALUES-AT-FRAME-EDGE-72](LEVELUP-BOX-VALUES-AT-FRAME-EDGE-72.md): The attribute values on the right side of the level-up box are drawn against its frame
- [LOCK-STATUS-LINE-OVERLAPS-PLACE-LINE-75](LOCK-STATUS-LINE-OVERLAPS-PLACE-LINE-75.md): The lock status line under a focused door is drawn over the HUD's place line when the place line is long
- [LOOT-WINDOW-GAME-NOT-PAUSED-72](LOOT-WINDOW-GAME-NOT-PAUSED-72.md): The world keeps running while a body's loot window is open: a bystander's greeting shows over it
- [LOOT-WINDOW-ITEM-PROPERTIES-60](LOOT-WINDOW-ITEM-PROPERTIES-60.md): Loot window does not show the selected item's type, weight and value
- [LOOT-WINDOW-LAYOUT-60](LOOT-WINDOW-LAYOUT-60.md): Loot window: key help cut off, item names clipped, buttons crammed against the frame
- [LOOT-WINDOW-OPEN-AFTER-LOAD-72](LOOT-WINDOW-OPEN-AFTER-LOAD-72.md): After a save and a load the loot window of a body stays open
- [LORE-DATE-FORMAT-62](LORE-DATE-FORMAT-62.md): Game dates are printed as 18/08/427 instead of the original's form: day, month name, era and year
- [MADE-ITEM-NO-PICTURE-62](MADE-ITEM-NO-PICTURE-62.md): A made potion or a made enchanted item shows an empty picture in the inventory list
- [MAP-FOCUS-DRAG-29](MAP-FOCUS-DRAG-29.md): Map or journal keeps dragging after window focus returns
- [MAP-LOCAL-ROOM-PLAN-CHIM-ROOMS-68](MAP-LOCAL-ROOM-PLAN-CHIM-ROOMS-68.md): Inside a room the map opens on the World view instead of the room's plan in rooms built on the shared room store
- [MAP-MARKER-29](MAP-MARKER-29.md): Requested: click to place a user map marker
- [MAP-ORIGINAL-FEATURES-66](MAP-ORIGINAL-FEATURES-66.md): The map window lacks the original's map: the explored fog, the local map, the interior map and the place markers
- [MAP-PLACE-HIDDEN-IN-ITS-OWN-CELL-68](MAP-PLACE-HIDDEN-IN-ITS-OWN-CELL-68.md): The normal map does not show a place while the player stands in it, until the place's averaged marker spot is explored
- [MAP-REG-01](MAP-REG-01.md): In-Game map mode hid settlement markers (regression)
- [MAP-RIGHT-DRAG-29](MAP-RIGHT-DRAG-29.md): Advertised right-drag does not pan teleport map
- [MAP-SPOTS-28](MAP-SPOTS-28.md): In-game map screen has white/yellow spots
- [MAP-WORLD-TAB-BLANK-67](MAP-WORLD-TAB-BLANK-67.md): The World tab of the in-game map draws no land: only the player arrow and the place markers show on a blank background
- [MENU-LOGO-LINE-THROUGH-32](MENU-LOGO-LINE-THROUGH-32.md): In the options menu a horizontal line is drawn at the AmiWind logo; a divider belongs underneath the logo or not at all
- [MENU-PALETTE-RED-CAST-68](MENU-PALETTE-RED-CAST-68.md): The map screen, the inventory and the item icons have a red cast since the scene palette change for ice and snow
- [MENU-TEXT-LEFT-OF-TRIANGLE-77](MENU-TEXT-LEFT-OF-TRIANGLE-77.md): The main menu's labels sit about 18 pixels left of the title triangle
- [MSGBOX-NO-CURSOR-62](MSGBOX-NO-CURSOR-62.md): The death message box shows no mouse cursor
- [NAMED-ACTIVATOR-FOCUS-66](NAMED-ACTIVATOR-FOCUS-66.md): Named objects such as beds and shrines show no name when looked at
- [NOCLIP-BOB-DEFAULT-42](NOCLIP-BOB-DEFAULT-42.md): Head bob still on in noclip mode by default, although the noclip bob was set to off by default
- [NPC-DREAMER-GREETING-DEFAULT-42](NPC-DREAMER-GREETING-DEFAULT-42.md): Dreamers (Sixth House sleepers) give a default greeting instead of their own Sixth House greeting
- [OPENING-QUOTE-OVERLAY-23](OPENING-QUOTE-OVERLAY-23.md): The first prophecy quote of the intro showed unreadable burned-in lettering again
- [OPENING-SPEECH-LEADING-DOTS-65](OPENING-SPEECH-LEADING-DOTS-65.md): A speech line in the opening starts with a long row of dots before its text
- [OPENING-TUTORIAL-KEYS-65](OPENING-TUTORIAL-KEYS-65.md): The opening's tutorial boxes name the original game's controls (right click for the menus) instead of AmiWind's keys
- [OPTIONS-CROSSHAIR-STYLE-48](OPTIONS-CROSSHAIR-STYLE-48.md): Requested: crosshair colour and shape in Options, and Options in framed categories, full screen
- [OPTIONS-MOUSE-SENSITIVITY-48](OPTIONS-MOUSE-SENSITIVITY-48.md): Requested: mouse sensitivity in Options and the console (the default is too fast for some players)
- [PHOTO-CROSSHAIR-51](PHOTO-CROSSHAIR-51.md): In photo mode the crosshair stays: crosshair off and dbg crosshair off do nothing, and photo mode does not hide it by itself
- [PHOTO-DEBUG-STRIP-33](PHOTO-DEBUG-STRIP-33.md): Photo mode with Ctrl+H: the coordinate strip blacks out only from x=88, leaving the bottom-left corner of the view
- [PHOTO-GALLERY-TEXT-33](PHOTO-GALLERY-TEXT-33.md): Photo mode leaves test-room and gallery instruction text over the view
- [PICKUP-NAME-ONLY-BOX-67](PICKUP-NAME-ONLY-BOX-67.md): Picking up an item shows only the item name in a box
- [PLACE-NAMES-INTERIOR-31](PLACE-NAMES-INTERIOR-31.md): Location label has no place name inside interiors
- [QUICKSAVE-NO-PROFILE-SILENT-57](QUICKSAVE-NO-PROFILE-SILENT-57.md): Quicksave says nothing when no character profile is chosen (a game started from the console with map), while quickload says why
- [RACE-MENU-OK-HIGHLIGHT-65](RACE-MENU-OK-HIGHLIGHT-65.md): The OK box of the character windows shows no highlight when the keys reach it
- [RAM-WARNING-BOX-52](RAM-WARNING-BOX-52.md): Requested: under 32 MB of Fast RAM a WARNING message box for a few seconds before the AmiWind logo
- [READER-BUTTON-WORDS-ILLEGIBLE-76](READER-BUTTON-WORDS-ILLEGIBLE-76.md): The "Take", "Close" and "Next" buttons under a scroll are too small to read
- [READER-ONE-VIEW-NO-SCROLL-WINDOW-72](READER-ONE-VIEW-NO-SCROLL-WINDOW-72.md): Every book, note, letter and scroll opens in the same plain one-page reader; the original opens notes and scrolls in a scroll window and books in a two-page book window
- [READER-TITLE-SHOWN-TWICE-76](READER-TITLE-SHOWN-TWICE-76.md): The reader adds the item's name above a text that already starts with it ("Lives of the Saints")
- [REST-ENEMIES-MESSAGE-WORDING-72](REST-ENEMIES-MESSAGE-WORDING-72.md): The message that refuses a rest with enemies near reads as one run-on sentence; the original's exact wording and punctuation are not yet compared
- [ROPE-BRIDGE-NAME-SHOWN-HEART-CHAMBER-72](ROPE-BRIDGE-NAME-SHOWN-HEART-CHAMBER-72.md): In Akulakhan's Chamber a rope bridge shows its name when looked at, although nothing can be done with it; whether the original shows it is not yet checked
- [SHIP-PROMPTS-WORLD-NOT-HELD-72](SHIP-PROMPTS-WORLD-NOT-HELD-72.md): The world keeps running behind the name window and the guard's movement box on the prison ship
- [SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72](SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72.md): In a shrine's blessing box two button labels are wider than their buttons and run over the frames beside them
- [SIGNPOST-NAMES-MISSING-65](SIGNPOST-NAMES-MISSING-65.md): Signposts do not show what they read when the player looks at them
- [STATS-CUSTOM-CLASS-DASH-78](STATS-CUSTOM-CLASS-DASH-78.md): The stats view shows a dash for a class the player made
- [STATS-WINDOW-COLOURS-UNTIL-LOAD-67](STATS-WINDOW-COLOURS-UNTIL-LOAD-67.md): Stats window draws a raised attribute almost black and the birthsign icons brown until a saved game is loaded
- [SUBTITLE-BOX-HIDES-STATS-63](SUBTITLE-BOX-HIDES-STATS-63.md): The box of a spoken line rises over the whole lower part of the screen and hides the stat bar
- [TITLE-MENU-CREDITS-MISSING-76](TITLE-MENU-CREDITS-MISSING-76.md): The title menu has no Credits row, so the credits video never plays
- [TOOLKIT-CELL-HIGHLIGHT-SCALE-38](TOOLKIT-CELL-HIGHLIGHT-SCALE-38.md): Selected-cell outline offset on scaled displays
- [TOOLKIT-INCLUSION-PACKAGE-38](TOOLKIT-INCLUSION-PACKAGE-38.md): CHIM inclusion metadata omitted from Toolkit packaging rules
- [TOOLKIT-TEXT-ENCODING-38](TOOLKIT-TEXT-ENCODING-38.md): Toolkit labels contain corrupted Unicode characters
- [TRADEHOUSE-LONG-FRAME-59](TRADEHOUSE-LONG-FRAME-59.md): In Arrille's Tradehouse one frame can last about 10 seconds, with or without the container strip open
- [TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73](TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73.md): The silt strider's destination list takes only the keyboard (no pointer, no hover highlight), and the status bars stay drawn below it
- [TUTORIAL-BOX-SHOWN-TWICE-65](TUTORIAL-BOX-SHOWN-TWICE-65.md): After the papers the same tutorial box is shown twice in a row
- [UI-ACCEPT-29](UI-ACCEPT-29.md): Character selection lacks a visible OK button
- [UI-CHARGEN-CLASS-FONT-67](UI-CHARGEN-CLASS-FONT-67.md): Requested: the Make your own class window uses the console font for the attribute and skill rows (as the race stats screen does), keeps the heading in the game font, and gives its hint row and Cancel and OK buttons the regular frame
- [UI-CONSOLE-FONT-SPECIAL-LETTERS-67](UI-CONSOLE-FONT-SPECIAL-LETTERS-67.md): Accented letters and curly quotes in game texts drawn in the console font show as other characters: an acute u as z, an acute e as i, a right single quote as a coloured digit
- [UI-DEATH-DAMAGE-TINT-38](UI-DEATH-DAMAGE-TINT-38.md): Lava damage tint also colours the death menu and selection
- [UI-ICONS-INVENTORY-42](UI-ICONS-INVENTORY-42.md): Inventory rows show icons only for the few staged items, squeezed 32 to 14 pixels; no magic or equipped backdrops
- [UI-INVENTORY-FONT-TABS-42](UI-INVENTORY-FONT-TABS-42.md): Inventory categories use the console font as plain text instead of the original Morrowind font on button tabs
- [UI-INVENTORY-HEADING-CENTRE-42](UI-INVENTORY-HEADING-CENTRE-42.md): The Inventory heading text is not vertically centred in its bar
- [UI-INVENTORY-LAYOUT-40](UI-INVENTORY-LAYOUT-40.md): Inventory text overlaps fields and footer; preview initially faces away
- [UI-INVENTORY-ORIGINAL-LAYOUT-42](UI-INVENTORY-ORIGINAL-LAYOUT-42.md): The inventory lacks the original encumbrance bar, armour rating and item icon grid
- [UI-INVENTORY-PREVIEW-GAP-41](UI-INVENTORY-PREVIEW-GAP-41.md): Inventory shows 'Character preview unavailable': a fixed 2 MiB memory guard refuses the 128 KB pose model in Seyda Neen
- [UI-INVENTORY-PREVIEW-STILL-42](UI-INVENTORY-PREVIEW-STILL-42.md): The inventory character is drawn live and turns instead of being a still picture
- [UI-JOURNAL-HINT-EMPTY-BOX-67](UI-JOURNAL-HINT-EMPTY-BOX-67.md): An empty box flashes after the first journal hint has gone: the frame stays on screen for a moment without its text
- [UI-KEY-HELP-STALE-38](UI-KEY-HELP-STALE-38.md): Key help exposes raw actions and uses a sparse outdated layout
- [UI-MAP-PLAYER-ARROW-51](UI-MAP-PLAYER-ARROW-51.md): Requested: the map shows the player as the original s arrow that turns with the player, not a crosshair
- [UI-MENU-LOGO-32](UI-MENU-LOGO-32.md): The menu logo has a line above the name and reddish-pink letters instead of gold
- [UI-NO-SHARED-LAYOUT-67](UI-NO-SHARED-LAYOUT-67.md): Menus place their boxes and buttons at fixed pixel positions of their own, so margins differ from screen to screen and buttons sit against the bottom edge of the box
- [UI-OK-BUTTON-THIN-FRAME-67](UI-OK-BUTTON-THIN-FRAME-67.md): The OK button in the menus has a thin outline instead of the regular button frame that View Stats has
- [UI-OPTIONS-WRAP-29](UI-OPTIONS-WRAP-29.md): Setup selection wraps despite a bounded scrollbar
- [UI-ORNAMENT-GLYPHS-23](UI-ORNAMENT-GLYPHS-23.md): The name-entry caret drew as a ball and the rotation hints as a skull and a tree (ornamental font glyphs)
- [UI-PALETTE-NO-WHITE-48](UI-PALETTE-NO-WHITE-48.md): The game palette has no white: a White crosshair draws as the console ink cream (238,221,170)
- [UI-RACE-STATS-RETURN-SPACING-67](UI-RACE-STATS-RETURN-SPACING-67.md): Requested: the race stats screen gets a Return button under the attributes and space under the Attributes heading
- [UI-STATS-WINDOW-48](UI-STATS-WINDOW-48.md): No Stats window (attributes, skills, health/magicka/fatigue) and no Magic window: the original's P and O windows
- [UI-TEXT-BOX-CLEARANCE-64](UI-TEXT-BOX-CLEARANCE-64.md): Text boxes leave too little room above and below their text (the opening hint: the last line touches the bottom edge)
- [UI-WINDOW-TITLE-BAR-42](UI-WINDOW-TITLE-BAR-42.md): Menu windows lack the original title bar (tiled frame with the window name on a dark plaque)
- [WAIT-NOCLIP-MESSAGE-32](WAIT-NOCLIP-MESSAGE-32.md): Wait refusal names registration, dry ground and speech together instead of the reason that applied (noclip)
- [WORLDMAP-LAVA-MISMATCH-36](WORLDMAP-LAVA-MISMATCH-36.md): The in-game map shows a lava band in Molag Amar where the world has grass and no lava

Related bugs in other categories:

- [TOOLKIT-HEADLINE-EXPANSIONS-NOT-STARTED-67](TOOLKIT-HEADLINE-EXPANSIONS-NOT-STARTED-67.md): The Toolkit headline calls Mournhold and Solstheim not started while the view switch above the map shows 89 of 96 Mournhold rooms and 99 of 101 Solstheim rooms in the game
- [TOOLKIT-LOCAL-CHIM-CELL-NO-MAP-67](TOOLKIT-LOCAL-CHIM-CELL-NO-MAP-67.md): On a CHIM cell in the game, the Toolkit offers no map: the World tab says the Local view is 2D only, the Local tab asks for its terrain file (island-cells.json) by hand, its map list is empty and its Show in 3D button does nothing

<!-- END GENERATED CATEGORY -->
