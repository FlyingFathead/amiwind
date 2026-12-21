# AmiWind v0.0.75-dev12 (in development)

_Last updated with AmiWind v0.0.75-dev12 (21 December 2026)._

Development snapshot, 21 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.74: In Good Company](RELEASE-v0.0.74.md). Previous snapshot: [v0.0.75-dev11](RELEASE-v0.0.75-dev11.md).

The twelfth development snapshot of v0.0.75.

- **Reading font.** Books, scrolls, notes and the journal use a new reading font by default: the game's book lettering
  with smoothed edges, drawn in the page's own colours. The old reading font is no longer offered in the Options menu and
  can be selected only from the console.
- **Repair.** It works out its amount as the original does. A repaired weapon in the hand stays repaired, and the smith's
  repair plays its sound.
- **Tel Aruhn.** The arch's floor above its ramp is solid.
- **Ghostgate.** The passage through the gate building is open again; its walls, vault and lintels still stop you.
- **The journal.** Day headings, topic names and quest names are drawn in the original's red, and topic names in the
  entries are links in the original's colours. A topic page shows its own page count under the pages. The letter index
  shows each letter alone in two columns on the bookmark.
- **The loading bar.** A thinner bar in shaded gold, the same distance from the frame on both sides.
- **Book pictures.** Pictures in books are shown again, on the page and in a picture view of their own.
- **The main quest.** Its automated playthrough is written to rung 76: the Telvanni Hortator's rungs 64 to 66, Vivec's
  rungs 71 and 72, the kit for the last rungs bought in Vivec, the road from Balmora to Ghostgate, Ghostgate's blessings
  and the way through its gates. The opening rungs' roads are walked by planned points.
- **The automated walk plans its own way round obstacles.** A short search over the ground, judged as the player
  moves, takes it round rocks, fences and steep ground instead of a single side-step.
- **The Toolkit's Live Feed** can show a scripted session as video while someone watches it.

On the v0.0.75-dev11 image, 18 of the 19 trade, travel and service checks passed in play.

Its emulator presets, `AmiWind-v0.0.75-dev12-FS-UAE.fs-uae` and `AmiWind-v0.0.75-dev12-WinUAE.uae`, both start with 32 MB
of Fast RAM, which the game needs.

Whether a change has been seen in play comes from the bug tracker's own records and the macro library's tries ledger; each
change below says which checks it has.

## New since v0.0.75-dev11

### The game

- **A new reading font, the default.** Books, scrolls, notes and the journal use the game's book lettering with smoothed
  edges.
  - Every edge pixel is a mix of the ink and the paper under it, at 16 levels, drawn with the image's own palette.
  - Every letter keeps the old font's width and line height, so pages wrap the same and the journal's links stay where
    they were.
  - Dialogue, the HUD and the menus keep their fonts.
- **The old reading font is no longer offered in the Options menu.**
  - The Prefs page has no Reading font row.
  - The console command `dbg ui readingfont 1` selects the old font for the current session only. It is never saved.
  - A configuration saved by an earlier build loads with the new font.
- **The journal's day headings, topic names and quest names in the original's red, the text in black.**
  - While the journal is open, three of the window's colours are set to the original's header red and its two link
    blues, since the area's palette has no colour near them.
  - The new reading font's edge mixes blend toward these colours.
  - Part of [JOURNAL-LOOK-NOT-ORIGINAL-75](../../bugs/JOURNAL-LOOK-NOT-ORIGINAL-75.md); the page colours are still to
    come.
- **The journal's letter index: each letter alone, in two columns on the bookmark.**
  - The letters are drawn without brackets, A to M and N to Z, in the reading font, 12 rows apart, inside the bookmark
    and above its buttons. No letter overlaps another; with the default font a few neighbours touch.
  - The buttons' row is one pixel lower, so the first button no longer meets the last letter
    ([JOURNAL-INDEX-LETTERS-OVERLAP-75](../../bugs/JOURNAL-INDEX-LETTERS-OVERLAP-75.md)).
- **The loading bar in shaded gold.**
  - The bar is 164 by 5 pixels with a three-row fill (highlight, body, shadow), 4 pixels from the drawn frame on both
    sides, and the box is 3 pixels shorter.
  - Its six colours are kept in each loading picture's palette, and over a held view they go into palette entries the
    screen does not use, so the bar keeps its shading and nothing else on the screen changes colour.
- **Book pictures are shown again.** A book's pictures appear on its pages as cards and open in a picture view, where
  the mouse wheel pans a large picture. All seven maps are lettered in the reading font
  ([BOOK-PICTURES-DROPPED-75](../../bugs/BOOK-PICTURES-DROPPED-75.md)).
- **Links in the journal's dated entries and a quest's entries.**
  - Every topic name the journal holds is a link. Names are matched as the original does: at the start of the text or
    after a space or punctuation mark, ignoring case, the longest name winning where two overlap.
  - Links use the game's colours at rest, under the pointer and while held, and keep their colour across line and page
    breaks.
  - A link opens its topic page when the button is released over it. Topic pages use the same colours and the same press
    and release
    ([JOURNAL-HYPERLINKS-QUEST-ENTRIES-67](../../bugs/JOURNAL-HYPERLINKS-QUEST-ENTRIES-67.md)).
- **A topic page's line under the pages shows its own page count.**
  - It used to show the quest view's counter, -1 of the entries.
  - Home and End on a topic page now go to its first and last pages instead of loading a quest entry over it
    ([JOURNAL-TOPIC-PAGE-HINT-MINUS-ONE-75](../../bugs/JOURNAL-TOPIC-PAGE-HINT-MINUS-ONE-75.md)).
- **Repair works out its amount as the original does.** The amount is computed in single precision: a Master's hammer at
  roll 10 gives 39, as in the original
  ([REPAIR-AMOUNT-EXTENDED-PRECISION-75](../../bugs/REPAIR-AMOUNT-EXTENDED-PRECISION-75.md)).
- **A repaired weapon or shield in the hand stays repaired.** Before, the fight's own record wrote the old condition back
  at the next save or change of gear
  ([REPAIR-HELD-GEAR-UNDONE-BY-FIGHT-SHEET-75](../../bugs/REPAIR-HELD-GEAR-UNDONE-BY-FIGHT-SHEET-75.md)).
- **The smith's repair plays its sound.** The Repair sound plays before the gold is taken
  ([DIALOGUE-SERVICE-SOUNDS-SILENT-73](../../bugs/DIALOGUE-SERVICE-SOUNDS-SILENT-73.md)).
- **Tel Aruhn's arch: the floor above the ramp.** Its collision follows the floor room rule, so the floor is solid where
  it belongs ([BAKE-TELARUHN-ARCH-FLOOR-ABOVE-RAMP-75](../../bugs/BAKE-TELARUHN-ARCH-FLOOR-ABOVE-RAMP-75.md)).
- **Ghostgate's passage is open.** The gate building's passage was one solid collision piece, so the walk north through
  the Ghostfence stopped at its south mouth. A new rule splits a piece that fills room the original model leaves open,
  for the models its table lists; Ghostgate's gate building is the first. Measured against the original model, the walls,
  the vault and the lintels still stop the player within about one unit of the original, and no part of the surface is
  lost; the portcullises are unchanged
  ([GHOSTGATE-PASSAGE-SEALED-HULL-75](../../bugs/GHOSTGATE-PASSAGE-SEALED-HULL-75.md)).

All of these are checked by the native and Python tests and not yet seen in play.

### Debug tools and automated play

- **The main quest's automated playthrough: rungs 64 to 66 and 71 to 74 written.**
  - Rungs 64 to 66 finish the Telvanni Hortator: Master Neloth's vote with the flights to Tel Naga's upper tower,
    Mistress Therana's vote with the climb up Tel Branora's shaft, and Master Aryon's robe with the three boats to Vos.
  - Rung 67 now starts from the save rung 66 leaves.
  - Rung 71 is Archcanon Saryoni's keys.
  - Rung 72 is Lord Vivec's Wraithguard and plan.
  - Rung 73 buys the kit for the last rungs in Vivec, after reading the character sheet. Its leg to the palace goes by
    the foot of the stair and the bridge.
  - Rung 74 walks and runs the road from Balmora's Guild of Mages to Ghostgate's Tower of Dawn, about 74,800 units over
    nine maps, with no Levitation, ride or teleport.
  - Rung 75 takes Ghostgate's twelve blessings, the repair prongs and the Armiger's word.
  - Rung 76 goes through Ghostgate's two portcullises by their switches to the Ghostgate shrine's blessing, and keeps the
    save beyond the Ghostfence.
- **The main quest's chain as data.** The rungs, their saves and their order are one table with a check that the chain is
  closed, and [the main quest page](../../macros/quest-main.md) has a section per rung: its files, saves, how to reproduce
  it, its register entries and its tries.
- **The opening rungs' roads by planned points.** The walks of rungs 0 to 6, from Seyda Neen to Balmora, to the
  ancestral tomb and back, and to the ark east of Balmora, go by points planned on the collision, each stretch short
  enough that the walker's route rule keeps it straight instead of leaving for a far path grid. The route planner now
  judges each stretch by that rule.
- **The automated walk plans its own way.** Every `dbg goto` and `dbg interact` walk with `path` now plans the stretches
  the path grid does not cover (to the grid, off it, or the whole way where there is none) with a bounded search over the
  ground, each step judged the way the player moves: the box dropped to the floor and swept, the step and slope limits,
  no water or drop, a corner only with both sides open. It weighs the grid against this plan over the whole way left, so
  it no longer leaves for a far grid. On a stall it plans again from where it stands, up to 8 times, remembering the
  approaches that failed; the side check follows the ground; when both sides are shut it says so instead of turning
  right. `dbg goto route [walk|run] [path] X Y Z ...` walks up to 16 points in turn. With `path` the walk prints each plan:
  its search area, what it found, its probes and what closed the steps. The search spends at most 16 traces a frame and a
  scratch block of about 75 KB that is freed at the walk's end
  ([GOTO-AVOIDANCE-ONE-SIDE-ONLY-75](../../bugs/GOTO-AVOIDANCE-ONE-SIDE-ONLY-75.md),
  [GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75](../../bugs/GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75.md)).
- **The stats gym's sparring.**
  - `dbg gym spar [ID] [SECONDS] [rounds R] [death]` is a free fight in the ring through the game's own combat. A round
    ends when a side falls below a third of its health; between rounds both sides are restored.
  - `dbg spawn`'s list has Hostile and Not hostile filters, judged by the same on-sight rule the game's combat uses.
  - After a skill is chosen in `dbg gym menu`, a box asks how many or how long.
- **The Toolkit's Live Feed: video while watched.** A scripted session started for the Live Feed can be watched as video
  in the page's player, full screen if wanted. The stream is made only while a player is open and ends a few seconds
  after the last one closes; nothing is written to disk. Picture only for now: the sessions' sound is off.
- **Rung 28: the Levitation potion is drunk on the open walkway.** It used to be drunk under the canton entrance's
  overhang, where no flight route could leave
  ([GOTO-FLY-NO-ROUTE-MINISTRY-ASCENT-75](../../bugs/GOTO-FLY-NO-ROUTE-MINISTRY-ASCENT-75.md)).
- **Flight routes.** A route may now rise straight up beside its start
  ([FLY-PLANNER-NO-RISE-OVER-RIM-75](../../bugs/FLY-PLANNER-NO-RISE-OVER-RIM-75.md)), and in a narrow shaft it climbs
  straight to height ([FLY-PLANNER-NO-SHAFT-CLIMB-75](../../bugs/FLY-PLANNER-NO-SHAFT-CLIMB-75.md)).
- **Vivec's place rows** are counted in their cell's own frame
  ([PLACE-ROWS-VIVEC-CELL-FRAME-75](../../bugs/PLACE-ROWS-VIVEC-CELL-FRAME-75.md)).
- **The training session reads the summon as cast again.** After the training hours, the calmed summoner opens the fight
  that comes back with a new summon, as the original does. The session expected none.
- **Every noclip line in the sessions and macros says on or off.** A bare toggle is refused by the session checks, the
  macro library's check and the engine smoke runner, before anything runs.
- **`dbg inventory repair`.** It repairs every damaged weapon and piece of armour with the carried tools, through the
  repair window's own keys, and checks each try against the rule. Five repair macros come with it.
- **`dbg gym seed random`.** The stats gym logs each fight's own seed.
- **`dbg gold` and `dbg transactionlog`.** `dbg gold` prints the gold the player carries. `dbg transactionlog on|off|status`
  prints one line for each change of the player's gold: before, after, the change and its cause (barter, a service, a
  fare, a script, the console, sharing, taking, putting, picking up, dropping, a debug gift, confiscation). Nothing runs
  while it is off, and it is not saved. Logging every item, not only gold, follows in a later snapshot.
- **The emulator's warp mode is not used for sessions.** The December 2026 measurements and the decision are on
  [the warp page](../../performance/EMULATOR-WARP.md)
  ([EMU-WARP-STARVES-GAME-CPU-67](../../bugs/EMU-WARP-STARVES-GAME-CPU-67.md)).
- **Not seen in play yet.** The new rungs are written and checked by the test suite. No rung is claimed beyond what
  [the main quest: tries and outcomes](../../macros/quest-main.md) records as passed in play.

### Seen in play on the v0.0.75-dev11 image

The macro library's tries ledger records the v0.0.75-dev11 image's trade ladder.

**Passed in play:**
- the Barter window's keys, a haggled offer and a sale to Ravirr;
- a merchant's gold running out, and clothes he does not sell;
- the merchant price under Charm, Fortify Personality and Fortify Mercantile;
- the silt strider fares under Charm and Admire, a refusal after a Taunt, and each caravaner's own rows;
- paid services and their gold;
- persuasion in play, with its disposition kept through a save;
- the trainer's, the smith's and Arrille's offers;
- the end lines of a rest and a wait.

**Did not pass:**
- The training session under Calm stopped on its own wrong expectation of the summon. It is corrected in this snapshot.
- Rung 28 stopped at the Ministry ascent's flight. Its drink spot is moved in this snapshot.

### The bug register

- The register is brought up to date with the entries filed since v0.0.75-dev11, their steps and sightings, and the pages
  drawn again.
- New entries:
  [GOTO-FLY-NO-ROUTE-MINISTRY-ASCENT-75](../../bugs/GOTO-FLY-NO-ROUTE-MINISTRY-ASCENT-75.md),
  [JOURNAL-LOOK-NOT-ORIGINAL-75](../../bugs/JOURNAL-LOOK-NOT-ORIGINAL-75.md),
  [RECALL-WATCH-NO-BEAT-DURING-SCAN-75](../../bugs/RECALL-WATCH-NO-BEAT-DURING-SCAN-75.md),
  [REPAIR-AMOUNT-EXTENDED-PRECISION-75](../../bugs/REPAIR-AMOUNT-EXTENDED-PRECISION-75.md) and
  [REPAIR-HELD-GEAR-UNDONE-BY-FIGHT-SHEET-75](../../bugs/REPAIR-HELD-GEAR-UNDONE-BY-FIGHT-SHEET-75.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklists of [v0.0.75-dev11](RELEASE-v0.0.75-dev11.md#in-game-checklist-for-this-snapshot) and
[v0.0.75-dev10](RELEASE-v0.0.75-dev10.md#in-game-checklist-for-this-snapshot) stand. Made and tested, not yet seen on an
image:

- **The reading font.** Open a book, a note and the journal: the letters have smoothed edges on the paper.
- **The Options menu.** Options > Prefs has no Reading font row. In the console, `dbg ui readingfont 1` brings back the
  old font until the game is restarted.
- **A repair.** Repair a damaged weapon with a hammer, ready it, save and load: it keeps its new condition. A smith's repair
  plays the Repair sound.
- **Tel Aruhn's arch.** Walk the floor above the ramp: it holds.
- **Ghostgate.** With the gates open, walk north through the gate building's passage: you pass through to the Ghostfence's
  far side, and the walls and the arch above still stop you.
- **The journal.** Open it: the day headings are red and the text black, and topic names in the entries are dark blue
  links that turn lighter under the pointer. Click one: its topic page opens. On a topic page the line under the pages
  reads "Page N/M", and Home and End stay on its pages. Open the Topics view: the letters stand alone in two columns on
  the bookmark, none overlapping.
- **The loading bar.** Cross into a new area: the bar is thin and gold with a lighter top and darker bottom row, the
  same distance from the frame on the left and the right, also on the small box over a held view.
- **A book with pictures.** Open one: its pictures show as cards; open a card and pan a large one with the mouse wheel.
- **The automated walk.** In Balmora, standing beside signpost reference 6130 (the first rung's leg 5 start), type
  `dbg goto ref 363568 run path`: the console shows its plans, and the walk goes round the rock in its way and reaches
  signpost 363568 with "goto: done:".

## Known in this build

The Known list of [v0.0.75-dev11](RELEASE-v0.0.75-dev11.md#known-in-this-build) stands. Also open:

- **The journal's two pages differ in colour.**
  ([JOURNAL-LOOK-NOT-ORIGINAL-75](../../bugs/JOURNAL-LOOK-NOT-ORIGINAL-75.md))
- **The automated walk's new route search is not yet seen in play.** It finds the first rung's road between Balmora's
  signposts on this build's own collision, and its cost on the Amiga is not measured yet; hinged doors are not seen by
  the search
  ([GOTO-AVOIDANCE-ONE-SIDE-ONLY-75](../../bugs/GOTO-AVOIDANCE-ONE-SIDE-ONLY-75.md)).
- **Other models may have open passages or rooms filled in by one collision piece, as Ghostgate's was.** Each is being
  measured and opened in turn ([COLLISION-OPEN-ROOM-CLASS-75](../../bugs/COLLISION-OPEN-ROOM-CLASS-75.md)).
