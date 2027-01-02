# UI-INVENTORY-LAYOUT-40: Inventory text overlaps fields and footer; preview initially faces away

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 3 times; something has to be done

- Reported with v0.0.40-dev1 at 2026-10-14 (time not recorded): Native first-open screenshot and two supplied crops show field/footer overlap; source repair awaits independent target/native verification.
- Reported with v0.0.40-dev1 at 2026-10-14 (time not recorded): Further playtest crop shows a rigid inventory standing pose. Dedicated original inventory posture remains open; scrollbar source checks do not verify posture.
- Reported with v0.0.40-dev2 at 2026-10-14 (time not recorded): Native preview first refused missing model allowances; corrected table restores male Nord unarmed/sword/shield previews and close/reopen. Broader visuals and appearance remain open.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 19 October 2026, in v0.0.43 |
| Last checked | 14 October 2026, in v0.0.40-dev2, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.40-dev2 (39 releases); the last look: a sighting, 14 October 2026. |
| Filed | By the maintainer, on 15 October 2026, time not recorded, in v0.0.40 |
| Closed | Not closed |
| Where | Full-screen inventory: item fields, details/footer, name header and character preview |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 14 October 2026, in v0.0.40-dev1 |
| Reproduction | once |
| Duplicate of | no |
| Persists in | v0.0.40-dev1 (last seen) |
| Severity | medium: Overlapping text obscures names and controls; the initial preview faces away. No item loss is established. |
| Family | Menus, HUD, map screen and text (`ui-text`) |
| Feature | Inventory (`inventory`) |
| Playtest version | v0.0.40-dev1 |
| From commit | source 7a783e0, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM 0.2.0, engine unknown, world format unknown |
| Unknown because | Native executable SHA-256 and screenshot binding are retained privately; engine commit and CHIM world identity are not separately established. |
| Build note | Native diagnostic inventory run; no package or acceptance claim. |
| Platform or emulator | FS-UAE native Amiga diagnostic |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-14 | v0.0.40-dev1 | noticed | v0.0.40-dev1 | - | - | - | maintainer | - |
| 2026-10-14 | v0.0.40-dev1 | seen again | - | - | - | - | - | Native first-open screenshot and two supplied crops show field/footer overlap; source repair awaits independent target/native verification. |
| 2026-10-14 | v0.0.40-dev1 | seen again | - | - | - | - | - | Further playtest crop shows a rigid inventory standing pose. |
| 2026-10-14 | v0.0.40-dev2 | seen again | - | - | - | - | - | Native preview first refused missing model allowances; corrected table restores male Nord unarmed/sword/shield previews and close/reopen. |
| 2026-10-15 | v0.0.40 | filed | - | - | - | - | the maintainer | - |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-14: reported in v0.0.40-dev1
- 2026-10-14: seen again in v0.0.40-dev1: Native first-open screenshot and two supplied crops show field/footer overlap; source repair awaits independent target/native verification.
- 2026-10-14: seen again in v0.0.40-dev1: Further playtest crop shows a rigid inventory standing pose.
- 2026-10-14: seen again in v0.0.40-dev2: Native preview first refused missing model allowances; corrected table restores male Nord unarmed/sword/shield previews and close/reopen.
- 2026-10-14: UI-INVENTORY-LAYOUT-40: native preview and allowance correction
- 2026-10-14: UI-INVENTORY-LAYOUT-40: scrollbar source and repeated posture report: The v0.0.40-dev2 source adds the shared right scrollbar for lists over six rows, preserving visible selection and authoritative inventory state.
- 2026-10-14: UI-INVENTORY-INTEGRATION-40: scoped native equipment: UI-INVENTORY-INTEGRATION-40/INVENTORY-CATALOG-LOOKUP-40: actual names/icons, equip, modal pause and Russula persistence scoped; missing resources separate.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.42 (17 October 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 3 times; something has to be done](#persisting-reported-3-times-something-has-to-be-done)
- [Timeline](#timeline)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Latest original-reference requirements, 14 October 2026](#latest-original-reference-requirements-14-october-2026)
- [Title content and separate stats panel, 14 October 2026](#title-content-and-separate-stats-panel-14-october-2026)
- [Bottom control-hint margin follow-up, 14 October 2026](#bottom-control-hint-margin-follow-up-14-october-2026)
- [Inset control rows source follow-up, 14 October 2026](#inset-control-rows-source-follow-up-14-october-2026)
- [Right scrollbar source follow-up, 14 October 2026](#right-scrollbar-source-follow-up-14-october-2026)
- [Dedicated inventory pose source follow-up, 14 October 2026](#dedicated-inventory-pose-source-follow-up-14-october-2026)
- [Scoped native inventory observation, 14 October 2026](#scoped-native-inventory-observation-14-october-2026)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Symptom

Native playtesting shows item names painted across their list fields and icons,
while the details/status rows overlap the footer and its controls. The initial
character preview faces away from the viewer. The panel is difficult to read.
No inventory ownership loss is established by these screenshots.

The same run also shows unavailable catalogue details and raw record IDs. That
lookup failure is [INVENTORY-CATALOG-LOOKUP-40](INVENTORY-CATALOG-LOOKUP-40.md),
not proof that a layout repair restores item metadata or actions.

## Where

The full-screen inventory in the v0.0.40-dev1 native diagnostic, on first open:
item names, quantity/detail/status fields, footer, character-name header and
initial portrait orientation. Original native pixels and the two supplied crops
are retained privately; they are not public repository assets.

## How it happened

The existing AmiQuake-based UI helper `AW_UITextBox` centres text using its glyph
width and visible vertical bounds. Its rectangle is alignment geometry, not a
clip region. Inventory fields used it with strings wider or taller than their
available field. The catalogue failure exposes long record IDs, making the
overflow especially visible. Fixing lookup alone would not bound long valid
item names. The initial preview angle was zero, which presents the back of the
current body model in this camera setup.

## Why it was not caught

Earlier inventory checks exercised transactions, metadata and preview drawing,
but did not establish readable bounded fields in the exact native first-open
view. Source compilation and nonvisual checks did not prove that the chosen
font fit at 320x200 or that the initial preview faced the viewer.

## Reproduction

Open inventory with I in the v0.0.40-dev1 diagnostic. Inspect the first-open
portrait and the list containing long book/directions IDs. Check names against
icon and quantity columns, then inspect the details/status rows and footer.
The native screenshot and two playtest crops reproduce this layout failure.
Repeat with long valid names after catalogue lookup is repaired, a long player
name, each category, context actions, quantities and different font settings.
The latter checks remain required, not completed reproduction coverage.

## Repair

The proposed source change keeps the original-art frame and existing modal.
It uses console-derived 3x5 glyphs for bounded inventory fields, truncates long
strings with an ellipsis, gives the player name a full-width header and starts
the portrait at a half-turn. It reuses the engine's UI/text and existing alias
preview machinery rather than adding another rendering system.

This is a source candidate. It must not hide unsupported metadata/actions or
claim the separate catalogue lookup is fixed. Four affected checks pass; the full target build, new native
capture and original-reference comparison remain pending.

## Verification

The original native screenshot and supplied crops were visually inspected;
source inspection confirms that `AW_UITextBox` centres without clipping.
Private evidence binds the diagnostic source, executable and image hashes.
Integration reports four affected checks passing for the proposed source repair;
this is scoped automated evidence, not repaired native acceptance.
No repaired native image, package readback, full appearance coverage or gameplay
acceptance is established here. The issue remains open with no fixed version.
CHIM converted, audited, native-checked and packaged counts are unchanged.

## Prevention

Exercise field widths and vertical bounds with long actual names and IDs,
maximum quantities, unavailable metadata, context menus, a long player name and
each supported font. Check truncation, footer legibility and initial front view
at native 320x200. Retain a fresh actual-game screenshot of the repaired exact
build and a matched original comparison before claiming visual acceptance.

## Latest original-reference requirements, 14 October 2026

The subsequent exact native diagnostic now displays selected actual item names,
icons and equipped sword/shield appearance. This establishes that limited
catalogue/equipment observation, not complete layout or appearance acceptance.
The maintainer still finds the character-preview posture unlike the original.

Source comparison confirms the posture gap: OpenMW InventoryPreview::update
selects the dedicated inventoryhandtohand or inventory-plus-weapon long
animation group and fixes its pose time at zero. The current runtime
AW_ViewInventoryBody returns the live body frame or ordinary idle. Rotating that
body does not supply the original inventory pose. Dedicated original pose
references and drag-to-character requirements remain planned work; the latest
maintainer feedback finds the listing readable but still requires original
Morrowind/OpenMW comparison.

The original Steel Longsword preview uses inventoryweapononehand; original
preview setup forces weapon visibility and suppresses a left-hand item for
two-handed weapons. The current orthographic bounds-fit camera also differs
from the original preview camera; matched visual comparison remains required.
A persistent list-versus-icon-grid View option is also planned, sharing actual
selection and actions rather than copying inventory state.

Final UI artwork must be converted from locally supplied original game data
and stay outside public source. The fixed right corner mirrors the left border
pattern; no resize or movable-window corner control is wanted. This requirement
does not turn authored interim HUD placeholders into original-asset acceptance.

Further original-reference requirements are golden title/tab frames and font,
a full-screen frame without movable-window corner decoration, actual
encumbrance (carried weight/capacity) and Armor rating, and a right-side
mouse-operable vertical scrollbar with keyboard access. These are planned
improvements, not completed UI/game-logic coverage.

Equipped items additionally need the maintainer's requested thin golden outline.
That outline, the dedicated inventory pose and camera refinement remain
planned and unimplemented.

The next layout refinement must reproduce Morrowind's inset black character-name
plaque within the golden top border and use the original inventory-specific
preview posture. A full-width name label or a simple camera half-turn does not
establish those original details. These are planned improvements; this
documentation update implements neither the plaque nor a new posture.
Compare the actual original and candidate at matched appearance/pose and
AGA resolution before claiming visible parity or maintainer acceptance.

## Title content and separate stats panel, 14 October 2026

The latest requirement clarifies the inventory heading: the original inset
title plaque must read literal "Inventory". The planned separate attributes/
stats panel carries the actual player-name header. Do not replace the inventory
title with that name. The full-screen black/paused stats panel and rebindable
gameplay O action remain planned; current inventory-modal O sorting stays.
Installed OpenMW 0.51 and the current gameplay keymap leave O unassigned;
the original base-game manual default is unverified.

## Bottom control-hint margin follow-up, 14 October 2026

A further supplied inventory image shows the control hint crowded against the
bottom edge. The observation concerns spacing and readability; it does not
establish item loss, broken input or a diagnosed clipping cause. The exact
running executable cannot be identified from the image alone.

Reserve a readable hint/status area inside the bottom border with a visible
inset margin. Wrap or otherwise accommodate the controls without overlapping
item details or shrinking them below a readable native size. Check the final
layout at supported AGA resolutions with long names, categories and open
context actions, using actual unedited game views.

The previously requested original title/tab frames and font, dedicated preview
pose/camera, equipped-item outline, encumbrance/Armor readouts and right
scrollbar remain unfinished design work. Full icons and expanded interactions
remain separately tracked under
[UI-INVENTORY-INTEGRATION-40](UI-INVENTORY-INTEGRATION-40.md) and the
[inventory roadmap](../INVENTORY.md). This new observation completes none of
those features and does not change CHIM coverage or accept the layout.

## Inset control rows source follow-up, 14 October 2026

The unreleased follow-up uses the existing AmiQuake-derived modal, bounded
console glyphs and actual item actions. Six item rows share their draw and hit
geometry. Details, two status lines and two control lines occupy separate
regions; footer glyphs end at row 188 before the border begins at 192.
The 168-pixel character preview, 16-pixel icons and current glyph size remain.
Context actions stay above the controls. Clicking the navigation hint no longer
closes the modal; only the displayed close label does. The heading now reads
literal "Inventory"; the original inset plaque and artwork remain unfinished.

The executable host fixture rejects the old footer bounds and passes the new
bounds with long names, unavailable actions, a wrapped status, real context
selection/equip/drop and the close/navigation targets. The existing map/journal
fixture also passes. Status strings beyond the two-line capacity retain an
explicit ellipsis; arbitrary-length text is not claimed to fit. Ownership and
refused-drop checks remain intact. These are source/host checks, not an Amiga
build, matched OpenMW/FS-UAE observation or visual acceptance. The issue stays
open, delivered dev1 is unchanged, and CHIM coverage is unchanged.


## Right scrollbar source follow-up, 14 October 2026

The unreleased v0.0.40-dev2 source reuses AmiQuake-based `AW_UIScrollbar`
and `AW_UIScrollHit`, already used by the journal. Lists longer than six rows
reserve the right rail; shorter lists retain their original column width.
Arrow clicks step once and the inner rail supports dragging. A selected item
stays visible so Equip and Drop refer to the displayed list. Scrolling does
not change carried counts, equipment, condition or save state.

Mouse release, focus loss, category changes, keyboard actions and panel close
cancel dragging. Sanitized executable checks exercise those transitions,
empty/six/twelve-item lists, row bounds and real equip identity. The same
fixture rejects the previous source because it lacks the scrollbar. Existing
map/journal and actual shared UI-helper checks also pass. The full suite and
Amiga/FPU target subsequently passed; counts are recorded below. Matched
original/native comparison and packaging remain pending.
This does not accept the overall layout or mark a first fixed version.

Further dev1 playtesting supplied a crop with three equipped clothing rows,
no visible equipped weapon and a rigid standing inventory preview. It
reconfirms the dedicated-pose gap above; the crop alone does not establish the
race, exact binary or all equipped slots. Scrollbar and spacing changes do not
repair the preview pose. CHIM coverage is unchanged.

## Dedicated inventory pose source follow-up, 14 October 2026

The unreleased v0.0.40-dev2 source adds a separate ten-frame alias for each
race/sex body: unarmed plus the nine supported original melee weapon types.
The converter samples the original inventory animation START keys, preferring
the matching group and using the original one-/two-handed fallback when needed.
Human, female and beast animation data resolve all ten poses and their weapon
and shield matrices. All twenty race/sex bodies have now converted, each with
ten inventory frames. Independent readback checks model structure, exact hashes,
frame names, triangle indices and finite attachment rows. Together the models
and tags occupy 8,286,220 bytes. This is conversion evidence, not native visual
acceptance or a shipped asset set.

The modal selects that pose from actual right-hand equipment and hides the
left-hand attachment for two-handed weapons. It reuses AmiQuake's alias model
cache and existing frame/tag representation without advancing the gameplay
animation clock or replacing locomotion frames. One optional portrait model is
released on panel close. Existing alias-size and free-hunk admission limits
remain; missing, malformed or unsupported poses refuse the preview rather than
pretending ordinary idle is the original pose.

Six converter checks pass, including real ten-frame model/tag serialization.
The sanitized runtime fixture rejects the old live-frame behavior and passes
unarmed/melee selection, attachment alignment, two-handed left hiding, stable
world frame/clock, cache reload, close and missing/low-memory refusal cases.
The exact implementation completes the full suite: 4,086 tests, comprising
4,080 passes, three Windows-only skips and three expected failures tracked in
[TEST-CENSUS-CONTRACTS-40](TEST-CENSUS-CONTRACTS-40.md), with no unexpected
failures or errors. The Amiga/FPU build also passes. Matched OpenMW/FS-UAE
visuals remain pending. No target RAM, speed or image-quality improvement is
measured; test and conversion success do not establish those results.

Torch preview retains its existing live companion; its dedicated left-arm
layer is unfinished. Ranged equipment is outside the supported melee scope.
Bodies still use starting clothes and the first head/hair for the selected
race/sex; full selected appearance and changing worn body parts remain pending.
Original UI artwork, camera parity and the complete layout are not accepted.
This source follow-up remains OPEN, with no first fixed version or shipment.
Delivered dev1 and CHIM coverage are unchanged.

## Scoped native inventory observation, 14 October 2026

The first unreleased diagnostic omitted the matching model-budget entries for
the new inventory companions. The native loader correctly refused the oversized
model and the preview was unavailable. Regenerating the table with the normal
builder preserved existing allowances and added twenty byte-matching entries;
the engine and model bytes were unchanged.

On the corrected candidate, physical I opens the dedicated unarmed male Nord
preview. Tab and Enter equip the diagnostic steel longsword, changing the pose
and showing its attachment; equipping the steel shield shows it on the left arm.
Closing and reopening retains both. The original OpenMW reference matches the
baked race, sex, head/hair, starting clothes and equipment. Resolution, framing
and world camera differ. This is a scoped posture/attachment observation,
not universal image-quality or appearance acceptance.

The first refusal remains a failed observation. The corrected observation does
not verify all twenty appearances, torch posture, selected appearance, changing
clothes, pause, save reload, target memory or performance. Those checks and
remaining UI work stay open. Delivered dev1 and CHIM coverage are unchanged.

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
- [TOOLKIT-WORLD-FORMAT-STALE-64](TOOLKIT-WORLD-FORMAT-STALE-64.md): The 3D Map Inspector cannot open a current CHIM open world (format 0.11)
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

- [UI-INVENTORY-INTEGRATION-40](UI-INVENTORY-INTEGRATION-40.md): Inventory integration and safe world placement remain incomplete

<!-- END GENERATED CATEGORY -->
