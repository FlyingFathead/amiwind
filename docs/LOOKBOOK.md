# The confirmed look book

_Last updated with AmiWind v0.0.79 (1 January 2027)._

<!-- contents start -->
## Contents

- [State at v0.0.67](#state-at-v0067)
- [What a page is](#what-a-page-is)
- [Running the book](#running-the-book)
- [Pages at a reported spot](#pages-at-a-reported-spot)
- [Numbers from the engine](#numbers-from-the-engine)
- [Marked code](#marked-code)
- [Regression markers](#regression-markers)
- [Pictures](#pictures)

<!-- contents end -->

## State at v0.0.67

The book has six pages: three session pages that run in the emulator on every development build (the held light in the
left hand, the worn robe, the teleport arrivals), one journey page (the dock guard's post), one more session page
(the inventory's hint per kind) and one image page (the cliff racer whole), the last two still drafts. On the
v0.0.67-dev3 image, from which the v0.0.67 release is made, the three active session pages passed (`LOOKBOOK RESULT PASS
3/3 pages`; the journey page of the dock guard's post is run with the opening journey, not in that session, and the two
drafts are not run yet; the release's own delivery runs the book again on the release image before the kit): the debug torch, the glass lantern and a candle were within 1.8 units of the left hand in first person and 1.9 in
third, which closed the register's first-person torch fault (FP-TORCH-OUT-OF-HAND-67). The run kept its stills; the pages have no reference
pictures yet, so only their numbers count.

Every look and behaviour the maintainer has confirmed in play is kept as a page of the look book, and every development
build is checked against the whole book before it is delivered. A regression of something already confirmed is then
caught by the build, not found again in play. The pages, their reference pages and an overview are in
[docs/lookbook](lookbook/README.md).

## What a page is

A page is one confirmed thing (register: [REGRESSION-GUARD-MISSING-67](BUGS.md)). It names:

- what the maintainer confirmed, when, and on which version;
- the register entries it guards, and the feature pages that describe it;
- the code it lives in: the files and functions (the modules) of the confirmed behaviour;
- how it is checked. Numbers are the main check, pictures the second.

The book is `tests/lookbook/pages.json`. A page is one of four kinds:

- **session**: scripted steps in the emulator, written in the language of the gameplay journeys
  ([GAME_RECORDER.md](GAME_RECORDER.md#gameplay-journeys)) in a file of `tests/lookbook/`. The steps read the game's own
  state (`probe`, `pick`, `expect`); `expect NAME near VALUE TOL` checks a number within a tolerance, and `still NAME`
  takes a picture that is compared with the page's reference pictures over its regions (when it has them);
- **journey**: the checks of named steps of a journey that already runs on every build (the opening journey), read from
  that journey's result on the same image;
- **image**: a check of the image's own files (a model's triangles, vertices and surface against its source);
- **gate**: a data check that runs in the gate itself, without the emulator (for example the dialogue's answer choices
  against the original's rules for every character).

The book also lists the pages still to write: every register entry with a step confirmed by the maintainer, and every
confirmed item reported broken again.

## Running the book

All session pages run in one emulator session, at 32 MB of Fast RAM and without warp: a short start (a test character
after the census office at Seyda Neen), then each page in turn. A page that stops the session fails with its reason and
the pages after it go on in a new session. `tools/lookbook.py`:

- `check`: the book, its page files, the marked code and the reference pages;
- `compose OUTDIR [--pages A,B] [--from PAGE]`: the session script (`lookbook-session.txt`) and the composed journey;
- `judge OUT SCRIPTS:RUN ...`: one line per page and check, the pictures compared, `LOOKBOOK-REPORT.json` and `.md`, and
  the last line `LOOKBOOK RESULT PASS n/n pages` or `LOOKBOOK RESULT FAIL m of n pages: PAGE, ...` (exit 1 on a miss);
- `render [--check]`: the reference pages in [docs/lookbook](lookbook/README.md).

A delivery runs the book on the build's image after the image is made and before the kit; a miss stops it and names
the page.

## Pages at a reported spot

A page about a fault seen at one place in the game checks that place, taken from the register entry itself. The page
lists its spots as `"marks"`: `{"name", "register": the entry, optional "report": the number of its sighting}`, and its
steps visit them with two words:

- `spot NAME`: the camera at the entry's place. `compose` writes every spot of the session into
  `OUTDIR/camera-marks.txt` from the register's typed place fields (map, local position, compass heading, tilt;
  [CAMERA_MARKS.md](CAMERA_MARKS.md#marks-from-the-bug-register)); no position or view is typed in a page. The step
  recalls the mark (the travel, then again in place) and checks by number that the engine placed it: the recall
  answers in place, and the position, the map, first person and the view's pitch are the mark's.
- `overflow LABEL SECS`: SECS seconds (1 to 120) where the view stands with the renderer's shortage reports on
  (`r_reportsurfout`, `r_reportedgeout`). Any frame that prints `Short N surfaces` or `Short roughly N edges` (the
  surfaces and edges of that view the renderer had no room for, which are then not drawn) fails the page, with the
  number of such frames and the largest shortage. It is never a warning and never a known gap.

The session runner must place that file as the game's private marks (`--id1-place
OUTDIR/camera-marks.txt=saves/camera-marks.txt`). The judge reads the session's preparation log and fails every page
with spots when the session placed no marks file or another one than the composed file, so a session whose camera
never reached the spot cannot pass. Two pages work this way: the Imperial Prison Ship's upper deck
([PRISON-SHIP-UPPER-DECK-WHOLE](lookbook/PRISON-SHIP-UPPER-DECK-WHOLE.md)) and the Census and Excise Office
([CENSUS-OFFICE-WHOLE](lookbook/CENSUS-OFFICE-WHOLE.md)), each at the place of its report and of its sighting on
v0.0.73-dev4.

## Numbers from the engine

Where a page needs a number the console did not give, the engine has a small read-only readout for it:

- `dbg camera held`: the light in the left hand against the hand it is drawn in, in the view now (first or third
  person). It poses the vertices of the arms (or of the body) that hang on the left hand as the renderer draws them,
  places the light as it is drawn, and prints how far the light's attach point and its nearest vertex are from the
  hand. A light floating away from the hand reads several units; a light in the hand under two.
- `dbg ui palette` (`aw_ui_palette`): the palette the screen is drawn through now (the game palette, the title art's own,
  a loading art's or black) and the screen it is read on (inventory, map, journal, a window, menu, game). The page of
  the windows' colours reads it with each window open after the book's start from the title menu by a console command:
  until v0.0.68-dev7 such a start left the inventory, the map and the other windows on the title art's palette until
  Escape was pressed ([MENU-COLOURS-GAME-PALETTE](lookbook/MENU-COLOURS-GAME-PALETTE.md)). Since v0.0.76 that page
  closes the inventory with Q, its close key in the default style 2, where I opens the item's information box.
- `dbg inventory keys` (`aw_inventory keys`, v0.0.76): the open inventory's key line as the next frame draws it for the
  selected row: the row, its record id, its tab and whether it is worn, the action the line names (`equip`, `unequip`,
  `use`, `drink`, `eat`, `read`, `alchemy` or `none`) and both rows. The page of the key line per kind reads it on the
  first row of each tab ([INVENTORY-HINT-PER-KIND](lookbook/INVENTORY-HINT-PER-KIND.md)).
- `dbg camera` (`aw_camera`): three of its lines are read by pages of v0.0.79.
  - `First-person arms: N parts, ... slots ...` lists the places of the arms that are drawn. Bare arms have eight, with
    the wrists (8 and 9) among them; a worn pair of gauntlets or gloves leaves six
    ([GAUNTLETS-COVER-WRISTS](lookbook/GAUNTLETS-COVER-WRISTS.md)). The places come from the image's own parts table, so
    this page checks the image as well as the engine.
  - `First-person right hand: MODEL, stance N, ...` is what the last frame drew in the right hand, `no item model drawn`
    when it drew nothing ([WEAPON-BESIDE-RAISED-SHIELD](lookbook/WEAPON-BESIDE-RAISED-SHIELD.md)). `dbg combat` says
    beside it whether the shield is up (`guarding`).
  - `Death view: the last death's first frame drew W x H at X Y, the first one after it ...` gives the size of the
    picture when the player died and after the load; with `Body animation: frame N/COUNT, group 7`, which stands still
    once the body lies, the state file's `screen`, and the pause set with `dbg camera deathpause`, the page of the
    player's death checks the whole screen and the moment of the question
    ([PLAYER-DEATH-FULL-SCREEN](lookbook/PLAYER-DEATH-FULL-SCREEN.md)).

## Marked code

Code a page guards carries a marker around it:

```c
/* LOOKBOOK HELD-LIGHT-IN-HAND: confirmed by the maintainer 2026-11-07 on v0.0.61; a change here must pass this page */
... the guarded lines ...
/* LOOKBOOK HELD-LIGHT-IN-HAND end */
```

A marker is read only in a file of its page's code list, and its date and version must be one of the page's
confirmations. `tests/lookbook/guards.json` keeps the SHA-256 of each marked block as the page last passed it. The gate
fails when a marked block changes, and names the page to run. Once the page has passed on an engine built with the
change, `tools/lookbook.py record PAGE REPORT` records the new block with that run, and the change can be merged. A
marker is never taken out without the page's own tracker item.

## Regression markers

A page guards what the maintainer confirmed. Code that broke once and was fixed is guarded too, whether or not a page
covers it: every regression fix marks the code it fixed with the register entry, the version and the commits that broke
it, the version and the commit that fixed it, and the test that fails on the old behaviour. The marker is one line in
the file's own comment form, in any source of `engine/`, `tools/` or `src/`:

```c
/* REGRESSION PLAYER-READY-MOVEMENT-39: broke in v0.0.66-dev4 by ec909e212, 26075634f; fixed in v0.0.71-dev1 (dfcf8aa99, 30de50c93); guarded by tests/test_tp_stances.py; a change here must keep that test passing */
... the fixed lines ...
/* REGRESSION PLAYER-READY-MOVEMENT-39 end */
```

The test is a module of the suite (`tests/test_<name>.py`), optionally with one test of it
(`tests/test_anim_coverage.py::Coverage.test_every_table_group_is_catalogued_and_reached_by_the_rules`). The gate
(`tests/test_lookbook.py`) and the pregate check every marker: it has its end line, its entry is in the register, and its
test exists, is on the release list the gate stages from and holds the named test. `tools/lookbook.py regressions
--report` lists the markers and, for information only, every fixed regression of the register that no marker with a
running test names yet. An edit of a marked block is met with a warning that names the entry, how often it broke, the
commits that broke it, the fix, the test and the tracker items; from two regressions on, the edit must name the open
tracker item that asks for it.

The first marked regression is the third-person stance after a blow (PLAYER-READY-MOVEMENT-39): from v0.0.66-dev4 a
damaging blow left every looping stance of a drawn weapon on its first frame until the fight ended, and nothing
noticed for five versions. Besides its tests, the delivery's boot smoke now checks it on every image with the
parts-assembled body: third person, an axe drawn, a test blow (`dbg combat hit`), then a walk and a crouched walk, each
read about a second apart from `dbg camera` and judged on three readings, counted from the first that shows the body in
the gait (at most two earlier readings, taken before the move started, are left out and logged). The body's frame must
take more than one value inside the gait's frames, the stance must not be picked again every frame, and the blow's
recovery must have played. An engine
without the stance clock readout, or with `aw_player_stances 0` (the body's own layout), fails it.

## Pictures

A picture is never read as showing that something is missing or present: the frame may not contain it (in the normal
first-person view the left hand can sit below the screen's edge, and shows when the view looks down or in photo mode).
Whether a part is drawn, and where, is a number check (a part's drawn vertices, a grip point against a bone), or
nothing. First-person stills of the hands are taken looking down, looking steeply down and in photo mode with the hands.

A still is a screenshot of the emulator's screen (1024 x 768). A page's reference pictures are the parts of a confirmed
still inside its regions, in `tests/lookbook/ref/<PAGE>/`, made with `tools/lookbook.py reference PAGE STILL RUN`. A still
is compared by the mean difference per colour channel and the share of pixels that changed by more than a fixed step,
each with the page's limit. A page without reference pictures keeps its stills for the next confirmation and counts
only its numbers.
