# CHIM Progress Tracker

_Last updated with AmiWind v0.0.79-dev1 (31 December 2026)._

<!-- contents start -->
## Contents

- [Current state](#current-state)
  - [Ready, per land](#ready-per-land)
  - [Exterior cells, per land](#exterior-cells-per-land)
  - [Interiors, per land](#interiors-per-land)
  - [Scripting](#scripting)
  - [Builds, newest first](#builds-newest-first)
- [Why it exists](#why-it-exists)
- [Data flow](#data-flow)
- [Statuses](#statuses)
- [The legend groups: in the game, not in the game yet, settled](#the-legend-groups-in-the-game-not-in-the-game-yet-settled)
- [Audits](#audits)
- [The lighting audit](#the-lighting-audit)
- [The lava audit and the Lava layer](#the-lava-audit-and-the-lava-layer)
- [Eligible for a release](#eligible-for-a-release)
- [The release field and the version tracker](#the-release-field-and-the-version-tracker)
- [The release plan: gold for the next release](#the-release-plan-gold-for-the-next-release)
- [Legend checkboxes and presets](#legend-checkboxes-and-presets)
- [The map view](#the-map-view)
- [The expansion views: Solstheim and Mournhold](#the-expansion-views-solstheim-and-mournhold)
- [Ready, per land: one count for every land](#ready-per-land-one-count-for-every-land)
- [Completion by part of the game: GOTY, Morrowind, Tribunal, Bloodmoon](#completion-by-part-of-the-game-goty-morrowind-tribunal-bloodmoon)
- [Interiors: every room on the tracker](#interiors-every-room-on-the-tracker)
- [Included in build: what each packaged build holds](#included-in-build-what-each-packaged-build-holds)
- [Track your own build and compare with the project](#track-your-own-build-and-compare-with-the-project)
- [Command reference](#command-reference)
- [History: current state as written 24 October 2026](#history-current-state-as-written-24-october-2026)
- [History: v0.0.41 preparation notes, 15 October 2026](#history-v0041-preparation-notes-15-october-2026)
  - [v0.0.41 candidate - visibility aprons, 15 October 2026](#v0041-candidate---visibility-aprons-15-october-2026)
  - [v0.0.41 candidate - window support, 15 October 2026](#v0041-candidate---window-support-15-october-2026)
  - [v0.0.41 candidate - lava coverage, 15 October 2026](#v0041-candidate---lava-coverage-15-october-2026)
  - [Compiled apron selection, 15 October 2026](#compiled-apron-selection-15-october-2026)
  - [Paired boundary validation, 15 October 2026](#paired-boundary-validation-15-october-2026)
  - [Apron ownership follow-up, 15 October 2026](#apron-ownership-follow-up-15-october-2026)
  - [Current mapping evidence, 15 October 2026](#current-mapping-evidence-15-october-2026)

<!-- contents end -->

## Current state

<!-- BEGIN GENERATED CURRENT STATE: from docs/chim/progress-state.json and docs/mwscript-features.json; run python3 tools/cell_progress_state.py render -->

_Counted from the tracker data generated 2026-12-31: newest ingested build **v0.0.78-dev6 (3dbf6de9)**, built 2026-12-26; the version in development, 0.0.79-dev1, has no ingested build yet, so these are the figures of the newest ingested one. Every number below is read from that data and from the MWScript tracker when this block is rendered; none is typed by hand._

### Ready, per land

Ready = in the game on CHIM, the same for every land. Open terrain: the land's exterior cells of land or empty sea (open ocean and cells beyond the world's edge are not counted), ready when the newest ingested build holds the cell on CHIM and no audit of it failed. Rooms: every interior cell, counted for the land of its master, ready when it is in the game: on CHIM rooms, or as a room map of our own (special interiors, named under the count); a district the land presents as open terrain is counted once, under open terrain. Everything else is not ready, with its reason; a room no door leads to is a room still to build, never left out.

| Land | Open terrain ready | Rooms ready | Total ready |
| :-- | --: | --: | --: |
| Vvardenfell (main game) | 1,390 of 1,390 (100.0 %) | 1,131 of 1,131 (100.0 %) | 2,521 of 2,521 (100.0 %) |
| Solstheim (Bloodmoon) | 150 of 150 (100.0 %) | 101 of 101 (100.0 %) | 251 of 251 (100.0 %) |
| Mournhold (Tribunal) | 11 of 11 (100.0 %) | 91 of 91 (100.0 %) | 102 of 102 (100.0 %) |
| **All lands** | 1,551 of 1,551 (100.0 %) | 1,323 of 1,323 (100.0 %) | **2,874 of 2,874 (100.0 %)** |

- Vvardenfell: not ready: none. Special interiors, ready, in the game as room maps of our own: Imperial Prison Ship; Seyda Neen, Census and Excise Office.
- Solstheim: not ready: none.
- Mournhold: not ready: none. Counted once, as open terrain: Mournhold, Godsreach; Mournhold, Great Bazaar; Mournhold, Plaza Brindisi Dorom; Mournhold, Royal Palace: Courtyard; Mournhold, Temple Courtyard.

### Exterior cells, per land

The tracker draws the open world as one square per cell. "On CHIM" counts what a frame of the newest build's CHIM world owns; the audit columns count cells by their measured status ("done" is complete, awaiting lighting, passed or empty sea; every figure and definition: [what we count](CELL_TRACKER.md#what-we-count)). Eligible for v0.0.79: 1,390 of 1,390 cells.

| Land | On CHIM in the newest build | Done (audited) | Fully approved cells | Fully approved terrain | Awaiting lighting | Passed, something deferred | Not started |
| :-- | --: | --: | --: | --: | --: | --: | --: |
| Vvardenfell (main game) | 1,292 land + 1,029 sea cells | 1,390 of 1,390 (100.0 %) | 0 | 0 | 817 | 376 | 0 |
| Solstheim (Bloodmoon) | 144 land + 79 sea cells | 150 of 150 (100.0 %) | 0 | 0 | 119 | 0 | 0 |
| Mournhold (Tribunal) | 11 land + 0 sea cells | 11 of 11 (100.0 %) | 0 | 0 | 10 | 1 | 0 |

Every cell of the tracker in three groups: **in the game 2,555**, not in the game yet 0, settled (beyond the world's edge, nothing to build) 140; accounted for 2,695 of 2,695.

### Interiors, per land

| Land | Rooms | In the game on CHIM rooms | In the game as a room map | Converted, not in the game yet | Not started | Set aside, with a reason |
| :-- | --: | --: | --: | --: | --: | --: |
| Vvardenfell | 1,123 | 1,121 | 2 | 0 | 0 | 0 |
| Solstheim | 96 | 96 | 0 | 0 | 0 | 0 |
| Mournhold | 91 | 86 | 0 | 0 | 0 | 0 |
| No entrance area | 18 | 18 | 0 | 0 | 0 | 0 |
| All | 1,328 | 1,321 | 2 | 0 | 0 | 0 |

This table counts every room of the door graph by the island its entrance is on, the districts among them. The Ready table above counts each room for its master's land, and the 5 districts a land presents as open terrain once, as open terrain; the rooms no door leads to are rooms still to build, not ready.

Rooms that are in the game as room maps of our own, not as CHIM rooms: Imperial Prison Ship; Seyda Neen, Census and Excise Office. The builder converts them from the original cells into regular Quake maps with the opening sequence's own markers, and counts them as in the game; they stay room maps until CHIM rooms keep object state.

- Mournhold (Tribunal.esm): 86 of its 91 rooms are in the game on CHIM rooms; 0 not started yet.
- Solstheim (Bloodmoon.esm): 96 of its 96 rooms are in the game on CHIM rooms; 0 not started yet.

### Scripting

Counted from the MWScript tracker ([MWScript features](../MWSCRIPT_FEATURES.md)), measured 31 December 2026 for AmiWind v0.0.79-dev1 with the builder's own compiler: 1,074 of the 1,074 scripts the original game uses run as scripts or are AmiWind adaptations (1,066 run, 8 adaptations: AmiWind's own code does every step of the script); 11,542 script records are bound to placed objects.

| State | Scripts |
| :-- | --: |
| runs | 1,066 |
| AmiWind adaptation | 8 |

Per game file (not yet = every other state: own code with steps open, a function missing, not attached, not in the image, not converted):

| Game file | Used in the original | Run | AmiWind adaptation | Not yet | Not used in the original (never runs there either) |
| :-- | --: | --: | --: | --: | --: |
| Morrowind (base game) | 528 | 520 | 8 | 0 | 88 |
| Tribunal | 236 | 236 | 0 | 0 | 19 |
| Bloodmoon | 310 | 310 | 0 | 0 | 26 |
| **All** | 1,074 | 1,066 | 8 | 0 | 133 |

A script that runs is not yet a script that plays as the original. Of the 259 functions the scripts call, 174 have the original's effect in play in full, 82 in part and 3 none; 9 have something seen in play so far (the rest is read from the source or kept by a test).

133 more scripts are not used in the original game (they never run there either: test and example scripts, replaced versions, cut content); they are not counted toward completion and are listed apart on that page.

### Builds, newest first

Cells on CHIM (land + sea) in each ingested build since v0.0.49, from the tracker data; older builds are in the history of this page and on the [cell tracker](CELL_TRACKER.md).

| Build | Built | Vvardenfell | Solstheim | Mournhold | All cells on CHIM |
| :-- | --: | --: | --: | --: | --: |
| v0.0.78-dev6 (3dbf6de9) | 2026-12-26 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.78-dev5 (d2fc49a3) | 2026-12-26 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.78-dev4 (44a1f090) | 2026-12-26 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.78-dev3 (79142c96) | 2026-12-26 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.78-dev2 (70a98aba) | 2026-12-26 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.78-dev1 (e65df2cf) | 2026-12-26 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.77 (34bb721a) | 2026-12-26 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.77-dev6 (8e34dbb2) | 2026-12-26 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.77-dev5 (a0501281) | 2026-12-26 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.77-dev4 (38497c68) | 2026-12-26 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.77-dev3 (06d4d032) | 2026-12-26 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.77-dev2 (67e0a782) | 2026-12-26 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.77-dev1 (67909eca) | 2026-12-24 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.76 (5f696ee3) | 2026-12-24 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.76-dev4 (c74145cd) | 2026-12-24 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.76-dev3 (cad53383) | 2026-12-24 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.76-dev2 (84e7854a) | 2026-12-21 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.76-dev1 (d1be9475) | 2026-12-21 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.75 (d4aa564f) | 2026-12-21 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.75 (330a72a9) | 2026-12-21 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.75-dev13 (923a9575) | 2026-12-21 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.75-dev12 (193c24b3) | 2026-12-21 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.75-dev9 (750b692d) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.75-dev8 (2dbfc146) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.75-dev7 (fdcf9ada) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.75-dev6 (d02ec1eb) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.75-dev5 (450aa34a) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.75-dev4 (c8975d1c) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.75-dev3 (02c1afe7) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.75-dev2 (e1f5daf2) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.75-dev1 (15b584dd) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.75-dev11 (df0e3eb1) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.75-dev10 (fb462cf6) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.74 (b4c5ce19) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.74-dev9 (d80b1a4c) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.74-dev8 (1da81243) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.74-dev7 (3d5e8615) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.74-dev6 (3be10ff5) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.74-dev5 (de107114) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.74-dev4 (7b698c2c) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.74-dev3 (d3b490c4) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.74-dev2 (716b1ed5) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.74-dev1 (ddea2a49) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.73 (7accb287) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.73-dev9 (11e434ed) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.73-dev8 (2736a5b6) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.73-dev7 (97a6a589) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.73-dev6 (2a78e169) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.73-dev5 (492b5404) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.73-dev4 (3cbaec7a) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.73-dev3 (980a8cf0) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.73-dev2 (6cd8f28b) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.73-dev1 (7a8e8c4d) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.73-dev11 (34bafaec) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.73-dev10 (9bfcac7f) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.72 (9a690290) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.72-dev9 (31b8eb48) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.72-dev8 (8a34799a) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.72-dev7 (a7fbc688) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.72-dev6 (03147db0) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.72-dev10 (3fc6217e) | 2026-12-06 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.72-dev5 (ea483f8a) | 2026-12-05 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.72-dev4 (1d7ed40e) | 2026-12-04 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.72-dev3 (613d3e2c) | 2026-12-04 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.72-dev2 (15f8132d) | 2026-12-04 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.71 (09788840) | 2026-12-03 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.72-dev1 (d47fca20) | 2026-11-28 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.71-dev7 (ff15d75e) | 2026-11-28 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.71-dev6 (3c57851c) | 2026-11-28 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.71-dev5 (cc6dbfd6) | 2026-11-28 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.71-dev4 (7a5903d5) | 2026-11-28 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.71-dev3 (823b45b7) | 2026-11-28 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.71-dev2 (17a33250) | 2026-11-28 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.71-dev1 (f3c9d44d) | 2026-11-28 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.70 (e4a5eb90) | 2026-11-28 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.70-dev7 (3be4af7f) | 2026-11-28 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.70-dev6 (07c03de9) | 2026-11-28 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.70-dev5 (5b6f02c9) | 2026-11-28 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.70-dev4 (2937213c) | 2026-11-28 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.70-dev3 (bcc18a79) | 2026-11-28 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.70-dev2 (c08e01c5) | 2026-11-28 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.70-dev1 (e4940a47) | 2026-11-28 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.69 (494c872f) | 2026-11-28 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.69-dev9 (b2848f2b) | 2026-11-28 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.69-dev8 (2aa7b52a) | 2026-11-28 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.69-dev7 (e7a15c7c) | 2026-11-24 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.69-dev6 (317c49c0) | 2026-11-24 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.69-dev5 (6bbf5621) | 2026-11-24 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.69-dev4 (9e2ef18d) | 2026-11-24 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.69-dev3 (c7af072f) | 2026-11-24 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.69-dev2 (7dfbbe60) | 2026-11-24 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.69-dev1 (1021cef6) | 2026-11-24 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.68 (85116a7a) | 2026-11-24 | 1,292 + 1,029 | 144 + 79 | 11 + 0 | 2,555 |
| v0.0.68-dev9 (32bffc95) | 2026-11-21 | 1,292 + 117 | 144 + 9 | 11 + 0 | 1,573 |
| v0.0.68-dev8 (08793a6d) | 2026-11-21 | 1,292 + 117 | 144 + 7 | 11 + 0 | 1,571 |
| v0.0.68-dev7 (24d3fb04) | 2026-11-21 | 1,292 + 117 | 135 + 0 | 11 + 0 | 1,555 |
| v0.0.68-dev12 (968790cc) | 2026-11-21 | 1,292 + 117 | 144 + 9 | 11 + 0 | 1,573 |
| v0.0.68-dev11 (371a2c27) | 2026-11-21 | 1,292 + 117 | 144 + 9 | 11 + 0 | 1,573 |
| v0.0.68-dev10 (72439e7b) | 2026-11-21 | 1,292 + 117 | 144 + 9 | 11 + 0 | 1,573 |
| v0.0.68-dev6 (95a3d6e3) | 2026-11-18 | 1,292 + 117 | 135 + 0 | 11 + 0 | 1,555 |
| v0.0.68-dev5 (4d1da821) | 2026-11-18 | 1,292 + 117 | 135 + 0 | 11 + 0 | 1,555 |
| v0.0.68-dev4 (9b63c3c4) | 2026-11-18 | 1,292 + 117 | 135 + 0 | 11 + 0 | 1,555 |
| v0.0.68-dev3 (9a91382c) | 2026-11-18 | 1,292 + 117 | 135 + 0 | 11 + 0 | 1,555 |
| v0.0.68-dev2 (ef709f6b) | 2026-11-18 | 1,292 + 117 | 0 + 0 | 11 + 0 | 1,420 |
| v0.0.68-dev1 (d0c95b15) | 2026-11-18 | 1,292 + 117 | 0 + 0 | 11 + 0 | 1,420 |
| v0.0.67 (2b086671) | 2026-11-18 | 1,292 + 117 | 0 + 0 | 11 + 0 | 1,420 |
| v0.0.67 (ca71149) | 2026-11-18 | 1,292 + 117 | 0 + 0 | 11 + 0 | 1,420 |
| v0.0.67 (bd761b88) | 2026-11-18 | 1,292 + 117 | 0 + 0 | 11 + 0 | 1,420 |
| v0.0.67 (1246c429) | 2026-11-18 | 1,292 + 117 | 0 + 0 | 11 + 0 | 1,420 |
| v0.0.67-dev3 (a375b13f) | 2026-11-18 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.67-dev2 (0d6f7ab7) | 2026-11-17 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.67-dev1 (eb5f8d83) | 2026-11-14 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.66 (ad5e9a0a) | 2026-11-14 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.66-dev9 (803f83cd) | 2026-11-14 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.66-dev8 (3a64d00e) | 2026-11-14 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.66-dev7 (a33bba98) | 2026-11-14 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.66-dev6 (629a2dbd) | 2026-11-14 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.66-dev5 (1427e0da) | 2026-11-14 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.66-dev4 (010ce4a9) | 2026-11-14 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.66-dev3 (c0ab8f11) | 2026-11-14 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.66-dev2 (3988c6e4) | 2026-11-14 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.66-dev12 (ac37e80b) | 2026-11-14 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.66-dev11 (26ed570f) | 2026-11-14 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.66-dev10 (f446092e) | 2026-11-14 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.66-dev1 (662ffae6) | 2026-11-13 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.65-rc4 (51221ddb) | 2026-11-11 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.65-rc2 (6f00103b) | 2026-11-11 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.65 (9bd80ee1) | 2026-11-11 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.65 (20c6b9c6) | 2026-11-11 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.64 (b3dc0a2b) | 2026-11-11 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.64-dev4 (dbe3869b) | 2026-11-10 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.64-dev3 (bf2743fa) | 2026-11-10 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.64-dev2 (874440d3) | 2026-11-09 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.64-dev1 (4bd67418) | 2026-11-09 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.63 (84bc6f57) | 2026-11-09 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.63-dev5 (5a4c4720) | 2026-11-09 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.63-dev4 (1ba2e352) | 2026-11-09 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.63-dev3 (6e680965) | 2026-11-09 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.63-dev2 (d2c64081) | 2026-11-09 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.63-dev1 (dc356e39) | 2026-11-09 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.62 (1d5eda8b) | 2026-11-07 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.62-dev1 (089421bf) | 2026-11-07 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.61 (1a0640a3) | 2026-11-06 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.61-dev3 (ad4f9501) | 2026-11-06 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.61-dev2 (cf155318) | 2026-11-06 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.61-dev2 (afa644d4) | 2026-11-06 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.61-dev1 (ef794b33) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.61-dev1 (be26b03b) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.61-dev1 (66d0ed70) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.61-dev1 (374d59b1) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.60 (1fed45df) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.60-dev4 (bbf3ba8f) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.60-dev3 (bcf788db) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.60-dev2 (d2388458) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.60-dev1 (e61a8b94) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.60-dev1 (e4f5aa97) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.59 (feaee79e) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.59-dev6 (dd81a5b3) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.59-dev6 (52aaeae1) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.59-dev5 (f08583e0) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.59-dev4 (ca347985) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.59-dev3 (0ce27527) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.59-dev1 (41bea321) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.58 (b370794e) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.58-dev6 (7a2c5935) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.58-dev5 (2fb3bf49) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.58-dev4 (9155d6d6) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.58-dev3 (738edf26) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.58-dev2 (25a8ddbc) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.58-dev1 (3d610fa9) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.57 (7ff625e5) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.57-dev5 (095612e9) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.57-dev4 (c53994d6) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.57-dev3 (8297a0b4) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.57-dev2 (d725e23a) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.57-dev1 (efc9db36) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.57-dev1 (4f112b16) | 2026-10-30 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |
| v0.0.56 release, Some Velvet Morning (b213657) | 2026-10-28 | 1,292 + 117 | 0 + 0 | 0 + 0 | 1,409 |

The tracker data holds no ingested build between v0.0.47 and v0.0.56; the figures of v0.0.48 are in the history table below.

<!-- END GENERATED CURRENT STATE -->

Where the conversion of the open world to CHIM stands, and how the tracker that measures it works.

The CHIM Progress Tracker is how AmiWind keeps count of the open world on CHIM: for every exterior cell of the island, whether it is converted, what each audit found, how it is lit, what it still lacks and which release it is approved for. This page is the hand-written guide. The live figures are on the generated [CHIM cell tracker](CELL_TRACKER.md), the conversion itself is described in [CHIMport](CHIMPORT.md) (how the conversion works), and the file format the conversion hands to the tracker is the [cell result format](CELL_RESULT_FORMAT.md). What each colour of the map means, and the problems usually behind it, is on [the CHIM progress map](CHIM_PROGRESS_MAP.md).

## Why it exists

The open world of Vvardenfell is 1,409 exterior cells: 1,292 land cells, 98 sea-floor cells and 19 open-sea cells
([what we count](CELL_TRACKER.md#what-we-count)); Solstheim adds 144 land cells. Converting them one at a time and judging each by eye does not scale, and "it looks fine" does not catch a stair that cannot be walked or a frame that does not fit in memory. The tracker turns the conversion into numbers: one record per cell, one result per audit, one status per cell, and the same definitions everywhere (the Toolkit map, the generated page, the release notes). Anything that is not measured says "not measured": the tracker never guesses and never counts an unmeasured audit as passed.

## Data flow

1. **CHIMport converts cells.** Each cell is built into a CHIM frame and run through every audit the CHIM builder has.
2. **Per-cell result files.** CHIMport writes `aw-cell-result-1` files: per cell its status, audit results, errors and figures ([cell result format](CELL_RESULT_FORMAT.md)).
3. **`cell_progress.py ingest`.** The one writer of the tracker folder. It stores the result files, adds what it can measure itself (the census of your own game data, the estimator's risk, the lighting audit, linked bugs, build history) and writes `cell-progress.json`.
4. **`cell-progress.json`** is what everything else reads.
5. **Shown in two places:** the Toolkit's World Map (colours, legend, cell panel, live mode) and the generated page [CELL_TRACKER.md](CELL_TRACKER.md) (`cell_progress.py render-md`).

The tracker data is derived from your own game files, so the folder it writes is yours and stays private. The one thing a release publishes is a reference file with cell IDs, statuses and audit results only (see "Compare with the project" below).

## Statuses

A cell has exactly one status. Strongest first:

| Status | Map | Meaning |
| --- | --- | --- |
| Cell complete (shown as "Fully approved cells") | bright green, solid white border around a run of such cells | Not a single polygon off, and approved by the project maintainer: terrain and every placed object converted, actors included, every measured audit passed, and the cell is lit like the original |
| Terrain complete (shown as "Fully approved terrain") | bright green | The same, except that actors (NPCs, creatures) may still be deferred |
| Cell complete, awaiting lighting | bright green with cyan stripes, white border | Everything cell complete needs except the lighting audit; counts as done |
| Terrain complete, awaiting lighting | bright green with cyan stripes | Everything terrain complete needs except the lighting audit; counts as done |
| Maintainer-approved, Playtested | gold, teal | Set by the maintainer for a converted cell that passes |
| Passed | green | Converted and every measured audit passed, but something placed is still deferred or skipped |
| Empty sea | blue | Terrain and water only, nothing placed; counts as done |
| Open ocean | silver | No LAND record; explicit ocean-frame conversion is tracked separately from native placement and packaging. Never counted as land. The legend shows it as sea in the game, settled or open sea not in the newest build (see the groups below) |
| Hull policy pending | purple | The only open problem is a standing-hull chain deeper than the limit, waiting for one shared rule; neither passed nor failed |
| Converted, failing audits | red | At least one audit failed or the conversion reported an error |
| Not converted | magenta | The conversion was tried and could not finish the cell; a failure-type state, never counted as done |
| Converted, nothing measured | light blue | Converted, no audit measured |
| Not started | grey-blue | The conversion has not reached the cell |

Precedence: cell complete, terrain complete, the two awaiting-lighting levels, maintainer-approved, playtested, passed, hull policy pending, failed, not converted, not started. Nonvisual markers (door, travel, north and editor markers) are not drawn and not required, so they never block a level; light emitters without a mesh do cast light, so they stay under Lights and the lighting audit judges them.

**Done** = cell complete + terrain complete + the two awaiting-lighting levels + passed + empty sea, each on its own line. The open ocean is **not** done: it is drawn silver, has its own legend row and its own totals row, and is counted apart (`ocean`, `map_cells`) until the tracker policy and exact runtime evidence establish otherwise. An island's figures count its land and empty-sea cells and keep the land-only figures beside them (land cells, land done, land percent); the headline's percent stays passed of land cells. The generated page repeats the exact definitions in its import policy section, built from the code's own constants.

## The legend groups: in the game, not in the game yet, settled

The status says how far a cell's conversion got; the legend group says where the cell stands today. Every square of the grid
is in exactly one group, worked out by the tracker against the newest ingested build (`cell_progress.py ingest` writes
`chim.group` and `chim.state` per cell and `groups`, `states`, `in_game_build` in the headline):

| Group | Legend states | Which cells |
| --- | --- | --- |
| In the game | the land states above (cell and terrain complete, awaiting lighting, approved, playtested, passed, nothing measured) and **sea, in the game** (sea blue with green stripes) | The newest build holds the cell. Every sea cell it holds is "sea, in the game", whatever an older run called it: seabed cells and the empty cell records in open water such as -15,-8 |
| Not in the game yet | **Solstheim (Bloodmoon)**, not started, converted but not in the newest build, empty sea and open sea not in the newest build, failing, not converted, hull policy pending | The work left. A problem state stays a problem even when the build holds the cell. Every other Solstheim cell the build does not hold counts as Solstheim, its sea cells included |
| Beyond the world's edge: settled | **settled** (faint grey) | No cell record in the original game data (the mesh census has none) and not in the newest build. The edge current ([WORLD_BOUNDS.md](../WORLD_BOUNDS.md)) turns the player back before them: there is nothing to build |

**Accounted for** = in the game + settled. Settled squares count toward it, never toward the cells in the game. In the
Toolkit each group header shows its count; a state with no cells waits in the **More states** fold-out and comes back to its
group by itself once it has cells. The generated [cell tracker](CELL_TRACKER.md) and `cell_progress.py status` print the same
three figures. Older tracker data without the fields still draws, with the flat legend; the generated page then derives the
groups from the cells.

## Audits

Eleven mechanisms are measured per cell: world format validation, stair walk, memory fit, seam tears, hull bevels / chain length, sky-bank texels, hidden faces, far-terrain coverage, sprite shape, actor grounding and doors / interior links. Each one's pass rule and limit is in the [import policy](CELL_TRACKER.md#import-policy) of the generated page; it is not repeated here so the two cannot disagree. An audit result measured on another build than the cell's current one is shown as stale and counts as not measured.

## The lighting audit

A cell is only complete when it is lit like Morrowind. `tools/cell_lighting.py` counts the original light placements of the cell (by class, with and without a mesh) from your own master files, looks at how the CHIM build brought them to the frame (baked into lightmaps, the engine's night lamp table, or not at all) and how much of the terrain and the models carries real light data. The result is **lit** (every active light baked, every surface lit), **partial** (some light or some lit surfaces) or **unlit**; **not measured** when the cell is not converted. Lit is required for both completion levels; until then a cell that otherwise qualifies is shown as awaiting lighting. The Toolkit has a colouring by lighting status.

## The lava audit and the Lava layer

`tools/cell_lava.py` judges whether a cell's molten lava became Quake liquid ([LAVA.md](../LAVA.md)). The census counts the molten lava pools the original places in each exterior and interior cell (objects whose script hurts an actor standing on them, from your own master files; Molag Amur's lava-coloured rock is not molten and is not counted). The build's lava record (the CHIM receipt's `lava`: mode and pools by source cell) says how many became liquid. The result is **converted** (every pool a Quake liquid), **partial**, **mapped, not converted** (the cell is not built, or its build is from before the lava record), **static** (built with `--lava static`) or **not measured** (a census without lava counts); cells without lava have no row. The Toolkit's "Lava (mapped / converted)" colouring and the Lava preset show it on the map; the cell panel has a Lava line, and the overview line counts lava cells, pools and converted pools. The lava audit does not change a cell's completion level.

## Eligible for a release

"Eligible for vX" is the set of cells usable now for the next release, lighting done or not: every passed status (the completion levels, awaiting lighting included, maintainer-approved states and passed) plus empty sea and sea in the game. vX is the upcoming release of the release plan, or the version in development (the repository's `VERSION`) when the plan is older than it; no version is written in the code. Eligibility is a planning filter; explicit ocean routing, frame validation and runtime/package checks still apply. The generated page prints the figure; the Toolkit has a "Show: eligible" filter and a legend preset.

## The release field and the version tracker

Which cells are approved for which release is a project decision, kept separate from the measured data:

- The field is `release` (for example `v0.0.33`, `v0.0.34`) per cell, stored in `releases.json` next to the tracker data. Only `cell_progress.py release` writes it; conversion results and ingest never change it, and a re-ingest keeps it.
- Every change is also one line in `history.jsonl` with the host-clock date and who made it.
- `v0.0.34` starts empty and is filled by approving cells; `v0.0.33` was seeded with the cells of the shipped CHIM towns (Balmora and Seyda Neen) and marked shipped.

```bash
python3 tools/cell_progress.py release --out DIR --version v0.0.33 --cells shipped-towns --shipped
python3 tools/cell_progress.py release --out DIR --version v0.0.34 --cells eligible        # approve every eligible cell
python3 tools/cell_progress.py release --out DIR --version v0.0.34 --cells "ring:1 -3,-2"   # a ring and one cell
python3 tools/cell_progress.py release --out DIR --version v0.0.34 --cells "0,0" --clear    # take a cell back out
```

Selectors: a cell ID `x,y`, `ring:N`, `status:BUCKET`, `eligible`, `unassigned`, `release:VERSION`, `shipped-towns` and `all`. The map has a version pull-down (all versions, each release, unassigned, assigned to any) with a one-line summary per version (approved cells, how many are complete or awaiting lighting, how many are lit, how many still fail), the cell panel shows the cell's release, and the generated page has a per-release table.

## The release plan: gold for the next release

Besides the maintainer's approval (above), every cell can be **planned** for an upcoming release. The plan is a layer of its own: it is stored in `plan.json` next to the tracker data (format `aw-cell-plan-1`, schema 1), written only by `cell_progress.py plan` and `cell_progress.py ship`, and it never changes a cell's conversion or audit status. Conversion results and ingest do not touch it, and a re-ingest keeps it.

Each planned cell carries one open record in the tracker data (`cell.plan`):

```json
{"release": "v0.0.36", "state": "planned", "since": "2026-10-11T09:07:18+03:00", "source": "who or what set it", "tier": "next"}
```

- `state` is `planned`, `in_build` or `shipped`. `tier` is computed: `next` for the upcoming release, `later` for a planned release after it, `shipped` once it is published.
- The record is open. Any other key (for example `--set scope=coast`) is kept, shown in the cell panel and exported; a key written by a newer tool survives a re-plan. A `plan.json` with a newer schema than the tool knows is never overwritten.
- **The upcoming release is data, not code.** It is the lowest-numbered plan release that has not shipped. Several releases may be planned at once; the next one is gold, later ones are drawn in a paler gold.
- When a release is published, one command flips all its plan cells to `shipped`; the next planned release takes the gold with no code change.

```bash
python3 tools/cell_progress.py plan --out DIR --release v0.0.36 --cells @LISTFILE --set scope=coast --source "run X"
python3 tools/cell_progress.py plan --out DIR --release v0.0.36 --cells "area:NAME build:RUN 4,-11" --state in_build
python3 tools/cell_progress.py plan --out DIR --release v0.0.36 --cells "0,0" --clear      # take a cell back out
python3 tools/cell_progress.py ship --out DIR --release v0.0.36                              # published: planned -> shipped
```

Selectors: a cell ID `x,y`, `@FILE` (cell IDs separated by whitespace), `build:RUN`, `plan:VERSION`, `state:STATE`, `unplanned`, `ring:N`, `status:BUCKET`, `eligible` and `all`. The CSV export carries `plan_release`, `plan_state`, `plan_since` and `plan_source`. The tracker data carries `schema` 2, `plan_next` (the upcoming release, or none) and `plans` (one row per plan release: planned cells and how they stand, from which the Toolkit prints the per-release table with a TOTALS row).

In the Toolkit, nothing about the plan shows while no plan exists. With a plan: the **Release plan** colouring fills the planned cells gold (the gold of the Toolkit header) and keeps every other cell in its status colour; in every other colouring the next release's cells get a gold outline; the legend has a row "Planned for vX (next release)" generated from the data, the **Preset** pull-down gets "Planned for vX (gold)", the version pull-down can filter by plan release, the cell panel and tooltip print the plan record, and a table under the legend lists each plan release with its planned cells, how many are complete, awaiting lighting, failing, hull-pending or not started, and a TOTALS row. Shipped cells keep their status colours.

## Legend checkboxes and presets

Every row of the map legend has a checkbox. Unticking a row **dims** the cells of that row (the same dimming as the status chips and the Show filter), so the island stays readable around what you picked; the box beside a gradient scale is disabled because a scale has no rows to untick. **all** and **none** tick or untick every row. The **Preset** pull-down sets the ticks in one go: Everything, In the game, Not in the game yet (work left), Eligible for the next release, Awaiting lighting, Problems only (failed, not converted, hull pending), Not started (Solstheim included), Lighting (switches to the lighting colouring), Lava (switches to the lava colouring) and Release content (only cells assigned to a release). Ticking a row by hand switches the pull-down to Custom. Your ticks, preset and version choice are remembered in the browser (local storage; the page works without it).

## The map view

The World Map shows the tracker on the island, one square per cell. The whole island fits the window (the **fit** button, and
the first view you get); you can zoom out to a fifth of that and in sixteen times, and small labels hide when a cell is under
16 pixels on the screen. The **Controls** button folds the rows of file, layer and CHIM controls away so the map gets the
window; it is closed by default in a short window and the choice is remembered, like your last zoom and position. The
A status strip in the bar above the map says where the data comes from and how fresh it is: a state dot (green live, amber
stale, grey off or final, red load error), the source, the data's own last-update time with a ticking "N s ago", and the
auto-update switch with its interval. The
overview below the map has a chart that answers what storing every mesh once saves: its title states the saving in words,
panel (a) shows meshes converted as cells are converted (store-once against every cell converting its own, log scale) and
panel (b) compares the spiral order with the risk order. Every Toolkit page carries the same header; see the
[Toolkit guide](../AMIWIND_TOOLKIT.md#chim-progress-tracker).

## The expansion views: Solstheim and Mournhold

The two expansions are on the tracker beside the base game. Everything below is read from the tracker data that is
loaded (the cells with their island, and the `interior_rooms` section), so a build or data folder without an
expansion shows no view and no figures for it.

- **Three panes, one per map**, in the view switch above the map: **Vvardenfell** (the base game), **Solstheim**
  (the Bloodmoon expansion) and **Mournhold** (the Tribunal expansion). A pane is offered only when the loaded data
  holds its cells or rooms.
- **Vvardenfell** is the exterior map with the Vvardenfell cells only; Solstheim's cells are left off it, and its counts
  are Vvardenfell's alone.
- **Solstheim** lies on the same exterior grid, north-west of Vvardenfell, so its pane is the same map framed on the
  island, with its cells coloured by the tracker states. Under the map, its rooms (those of Bloodmoon.esm) are drawn as
  small squares in the state colours of the interior tracker.
- **Mournhold** has no exterior of its own (its city is interior cells), so its pane is a screen of its own. It draws
  the five districts that act like an exterior (interior cells with the exterior flag) as large tiles and every other
  Tribunal room as a small square; hovering a tile names the room, its state, batch and reasons, and the room list of the
  interior tracker sits below.
- **Three counts per pane:** done (in the game and passed), partial (converted, but not done or not in the game yet)
  and missing (the rest). The map panes count the exterior cells (land, empty sea and sea in the game; the open ocean
  and the settled squares beyond the world's edge are not counted); the Mournhold pane counts its rooms, and rooms set
  aside are counted as missing and named. A Solstheim cell counts as partial only when the data records a CHIM
  conversion for it; otherwise it is missing.
- **Completion rate per pane:** a line under the switch gives done over total, in percent, for Vvardenfell (its cells
  and base-game rooms), Solstheim (its cells and the rooms of Bloodmoon.esm) and Mournhold (the rooms of Tribunal.esm),
  so the expansions are never mixed into the base game's figure.
The code is `amiwind-toolkit/expansion-views.js` (pure functions, checked by `tests/test_expansion_views.js`); the
page wiring is in `world-map.html`.

## Ready, per land: one count for every land

The headline above the Toolkit's map, the Ready table at the top of this page's current state and the README's progress
line all show the same three columns for every land: **open terrain ready**, **rooms ready** and **total ready**, and one
line for all lands together (the sums of the three). The Toolkit's headline puts that line on top as the **Full Morrowind
Game of the Year Edition (Morrowind + Tribunal + Bloodmoon)**, with the game's scripts ready, and hangs Vvardenfell,
Mournhold and Solstheim under it as a tree; an arrow at its side folds the whole block to that one row (folded on a first
visit), each land folds its own lines, and the browser remembers both. They come from one generator, `tools/master_completion.py`, which the tracker ingest runs
and whose result the tracker data keeps as `readiness`; the Toolkit draws that and never counts on its own (for older
data without it, it counts by the same rules, and `tests/test_master_completion.py` checks that both agree).

- **Ready** means in the game on CHIM, the same for every land.
- **Open terrain** is the land's exterior cells of land or empty sea; the open ocean and the cells beyond the world's
  edge are not counted. A cell is ready when the newest ingested build holds it on CHIM and no audit of it failed.
- **Rooms** are every interior cell of the game, counted for the land of its master (Tribunal: Mournhold, Bloodmoon:
  Solstheim, the base game: Vvardenfell; a base-game room on Solstheim counts for Solstheim, and a room with no entrance
  area counts for its master's land). A room is ready when it is in the game: on CHIM rooms, or as a room map of our
  own. The room maps of our own are the **special interiors** (today the opening sequence's Imperial Prison Ship and
  Seyda Neen, Census and Excise Office): they are ready, in the count, and named under it, from the rooms the data
  holds in that state. A district a land presents as open terrain (Mournhold's five districts) is counted once, under
  open terrain.
- **Not ready** is everything else, each with its reason: converted but not in the game yet, not started, and a room no
  door leads to, which is a room still to build (with what leads there: a script, a dialogue line, or nothing found),
  never left out of the count.
- The approval and lighting audit figures (fully approved cells and terrain, awaiting lighting, eligible for the next
  release) stay on the line under each land, apart from the readiness count.

`python3 tools/cell_progress_state.py readme-line` prints the README's line from the same snapshot.

## Completion by part of the game: GOTY, Morrowind, Tribunal, Bloodmoon

Under the view switch, the World Map has a **Completion by part of the game** panel: the **Full GOTY Edition** first
and chosen by default (the whole Game of the Year edition: Morrowind with the Tribunal and Bloodmoon expansions), then
Morrowind, Tribunal and Bloodmoon. For the whole edition the cells and rooms, the things placed and the load doors are
the three lands' added up (each cell, room, placement and door belongs to one land), the not-ready lists are merged with
each item's land named, and the scripts are given per game, never added up (a script record a later game overrides is
counted in each game). For the chosen part it gives, by number, with every count opening the list behind it:

1. **Cells and rooms:** the readiness count above, the special interiors by name, the rooms not ready by name and
   reason, and the districts counted as open terrain.
2. **Scripts:** the game file's scripts by state (runs, AmiWind adaptation, AmiWind's own code with steps open, uses a function
   the interpreter lacks, only in an add-on world, named by nothing), each by name, from the [MWScript tracker](../MWSCRIPT_FEATURES.md)
   with its states worked out again from the interpreter's function table; a script that lacks a function names it.
3. **Variables:** the game file's globals, its journal topics, and how many of them the save's state table carries and
   keeps: not measured yet; no measuring step counts them yet.
4. **Things placed, by kind** (people, creatures, items, containers, doors, activators, lights): how many the original
   places in the land's own cells (the census of the masters); in the game, keyed in the save's change list and
   aimable: not measured yet.
5. **Start scripts** and their state.
6. **Exits and entrances:** the load doors in the land's cells, how many have a door back and which do not (the census
   door records), whether the build's door tables carry them (not measured yet), and the rooms no door leads to with what
   leads there.

The data is the tracker's `completion` section (`tools/master_completion.py`, written by the ingest); the page code is
`amiwind-toolkit/completion-panel.js`, checked by `tests/test_completion_panel.js`. What no source measures yet says
"not measured yet" with the work item that will measure it, never a guess.

## Interiors: every room on the tracker

Parity with the original game: every interior cell of the game is a room on the tracker, keyed by its cell ID, and
none is left out. Since v0.0.48 ("Inner CHIM", 24 October 2026) the interiors are on CHIM too: every interior of
the base game but two is built as a CHIM room (1,134 planned, 1,132 converted; the prison ship and the census office,
where the opening sequence runs, stay classic room maps on purpose), and the tracker shows them as a room list with counts per island and state
([TRACKER-INTERIORS-NOT-SHOWN-48](../bugs/TRACKER-INTERIORS-NOT-SHOWN-48.md)). With the door graph and the batch plan ([DOOR_GRAPH.md](DOOR_GRAPH.md)), the ingest adds
`interior_rooms` to the tracker data (`--door-graph`, `--batch-plan`, and `--chim-rooms` with a CHIM rooms receipt or
a build's `chim-interiors.json`). Each room gets its master, its island (the island its entrance is on; `none` for a
room with no entrance area), its entrance cell, its state, its batch and its reasons. The states fall into the three
groups of the legend:

- **In the game:** on CHIM rooms (a build's `chim-interiors.json` installed it), or as today's room map.
- **Not in the game yet:** converted (a CHIM room record exists), or not started.
- **Set aside, with a reason:** test cell, teleport only, no entrance and no script (the rooms no door reaches,
  converted in the final parity batch or in their expansion's later batch), or another hard case (water, lava, size,
  Levitate-only).

On the World map, the **Interior tracker** block sits under the map: closed by default and remembered like the other
blocks, its title line always shows the rooms in the game, not in the game yet and set aside. Opened, it lists the
rooms by island, then by entrance (the town or place and its exterior cell; Mournhold's rooms are reached by script),
each group folding out to its rooms with their state (a chip in the legend colour), batch, reasons and master. The
search box filters by name, cell ID, town, state, batch or reason, and opens the groups that match. Clicking a room
selects and centres its entrance cell on the map. The rooms with no entrance area are their own group at the end.
The side panel's overview keeps a short table: rooms per island in the three groups. The **Interiors** layer marks
every exterior cell that holds an entrance, coloured by its rooms' state (the most common one; a tie goes to the
state further from the game); an unticked legend row hides that state.

The generated page [CELL_TRACKER.md](CELL_TRACKER.md#interiors) has the counts per island and state (aggregate counts
only). Tracker data without interiors still loads: the block stays hidden and the Interiors layer keeps its older
colouring (the converted share of the rooms behind a cell's doors).

## Included in build: what each packaged build holds

The plan says what a release should hold; the **Included in build** pull-down on the map says what a build really
holds. With a build selected, its cells are drawn green (included in a packaged or released build, checked against the
package's disk readback), amber (included in a build that is not packaged yet, or listed but not included) or grey
(not in that build); the line under it counts them.

- The data is the inclusion ledger, `amiwind-toolkit/chim-inclusion.json` (format `aw-chim-inclusion-1`; the page
  loads the same content from `chim-inclusion.js`). One entry per build, newest first: version, state (built,
  packaged or released), the build run, source commit, the SHA-256 of the package and of its disk readback, and the
  cells with their frames. The cells are stored compactly: `region_cells` lists the cells each in the region frame named
  after it (`rcm19_p14` for -19,14) and `frame_cells` the rest by frame (the town frames), one entry per line; the page
  still reads the earlier per-cell form.
- Every entry is written from the build's own records, never by hand: `tools/chim_inclusion.py` reads the run's
  `chim-world/chim-source.json` (every frame: region frames by cell, town frames by their ownership core, so the
  cells of Vivec, Seyda Neen and Balmora count with their town frame) and the cell list the build was given.
- **Built:** every build with a CHIM world writes its own entry when it ends, into the run's own copy,
  `BUILD/toolkit/chim-inclusion.json` and `.js`: the repository ledger with this build on top. The build's World map
  (the live tracker page, `toolkit_serve.py --build BUILD`) shows the build it belongs to, and
  `toolkit_serve.py --builds DIR` adds the newest runs' entries. It takes well under a second, runs beside the size
  ledger after the stages, keys no stage, and is reused when its inputs (the code, version, run, commit, CHIM world
  source and cell list) are unchanged. It needs no package yet and never fails a build.
- **Packaged:** packaging adds the package's and the readback's SHA-256 to the run's entry (both required):

```bash
python3 tools/chim_inclusion.py package --run BUILD --archive PACKAGE.zip --readback READBACK.json \
    --evidence "boot smoke PASS, readback OK" [--shipped]
```

- **Released:** only the release step changes the repository ledger, and it holds packaged and released builds only
  (a built entry stays in its run). The release run's packaged entry goes in as released, replacing any earlier entry
  of that version; commit the ledger before the source package is cut. `tools/release.py` refuses to cut the public
  source of a release candidate or final whose version the ledger lacks (`chim_inclusion.py check-release` runs the
  same check on its own).

```bash
python3 tools/chim_inclusion.py release --run BUILD
python3 tools/chim_inclusion.py check-release [--version v0.0.48]
```

The earlier one-step form still writes a packaged or released entry straight into the repository ledger
(`--version V --state packaged --source-commit C --chim-source RUN/chim-world/chim-source.json --cells CELLS.json
--archive PACKAGE.zip --readback READBACK.json --evidence TEXT`).

The cell list a build is given comes from the tracker too: `tools/chim_cell_list.py` takes the rings from the tracker
data, keeps every cell already on CHIM, and leaves cells out only by name with a reason (`--leave-out X,Y=REASON`);
`--open-pockets` also leaves out the neighbours that would enclose a classic cell in CHIM cells.

**After every packaged build:** re-ingest the tracker (the build's run as `--chim-run`), package the run's entry with
`chim_inclusion.py package`, and check that the map's pull-down lists it with the right count.

## Track your own build and compare with the project

A CHIM build writes the tracker data of its own world into `BUILD/toolkit` by default, and the Toolkit can show it live while the build runs. The commands, the live build tracker (file mode and server mode) and the compare layer are in [Track your own build](../AMIWIND_TOOLKIT.md#track-your-own-build).

## Command reference

All commands take `--out DIR`, the tracker folder, and are run with `python3 tools/cell_progress.py`.

| Command | What it does |
| --- | --- |
| `ingest --out DIR [inputs...]` | Fill the records from everything that exists now: legacy progress table, metrics, census (`--data-files`), CHIM runs (`--chim-run NAME=PATH`), bugs, build ledger, area names, interiors (`--door-graph`, `--batch-plan`, `--chim-rooms`, see [Interiors](#interiors-every-room-on-the-tracker)). Idempotent |
| `result --out DIR --file RESULT.json` | Validate and store a per-cell result file ([format](CELL_RESULT_FORMAT.md)), then ingest again |
| `record --out DIR --mechanism ID --build NAME (--results FILE or --status S --cells "x,y ...")` | Record one audit's results from another tool |
| `owner --out DIR --status playtested/approved --cells "x,y ..." [--note T]` | The maintainer's verdict on cells |
| `release --out DIR --version V --cells SELECTORS [--clear] [--shipped] [--who W]` | The maintainer's release assignment, see above |
| `export --out DIR [--csv F] [--json F]` | The cells as CSV (status, audits, every numeric stat) and JSON |
| `status --out DIR` | One line with the headline counts |
| `render-md --out DIR [--md FILE]` | Write the generated page `docs/chim/CELL_TRACKER.md` |
| `check-md [--md FILE]` | Fail when the committed page lacks its generated header, shows private content or has a stale import policy |
| `publish --out DIR [--file FILE]` | Write the project reference file `docs/chim/cell-progress-reference.json` |
| `check-reference [--file FILE]` | Fail when the reference file has a key outside its allow-list or looks private |

The current-state block at the top of this page is written by `python3 tools/cell_progress_state.py`: `snapshot --from DIR/cell-progress.json` stores the counts of the tracker data in `docs/chim/progress-state.json` (after an ingest), `render` writes the block from that file and from the [MWScript features](../MWSCRIPT_FEATURES.md) data, and `check` fails when the block differs from a fresh render or the snapshot is from another release than `VERSION`. Every version commit runs the first two; the test `tests/test_progress_state.py` and the preflight run the third.

`tools/cell_progress_build.py --out DIR --chim-world WORLD [--data-files DIR]` is the build-side ingest the CHIM builder runs for you.

## History: current state as written 24 October 2026

Kept as written on 24 October 2026 (v0.0.48), newest build first. The current state is at the [top of this page](#current-state): its figures are generated from the tracker data and show the same rows up to the newest build.

The open world is converted to CHIM release by release, lightest cells first. Exterior cells of Vvardenfell on CHIM
in each packaged build, as counted at the time, out of 1,395: the 1,390 cells with a LAND record (1,292 land cells
and 98 sea-floor cells) and the 5 open-sea cells then selected. 14 more open-sea cells joined in v0.0.43, so the
whole outdoors is 1,409 cells. Every count and what it means: [what we count](CELL_TRACKER.md#what-we-count). The cell
tracker's "Included in builds" table counts from the packaged images instead (cells with a LAND record only), so its
figures differ by a few cells.

| Build | Cells on CHIM | Notes |
| --- | --- | --- |
| v0.0.48 (released 24 October) | 1,409 (1,348 in one-cell region frames + 61 in the three town frames; no cell partly overlapped by a town frame) | Inner CHIM: the interiors are on CHIM rooms too, 1,132 of the 1,134 base-game interiors (see below and [Interiors](#interiors-every-room-on-the-tracker); [release notes](../releases/notes/RELEASE-v0.0.48.md)) |
| v0.0.47 (released 21 October) | 1,409 (1,348 in one-cell region frames + 61 in the three town frames) | The repository's builder builds every exterior cell on CHIM by default ([release notes](../releases/notes/RELEASE-v0.0.47.md)) |
| v0.0.46 (released 20 October) | 1,409 (1,348 in one-cell region frames + 61 in the three town frames) | Red Mountain getting red: a whole heap of fixes. Count from the release build's own CHIM regions line, as v0.0.45 ([release notes](../releases/notes/RELEASE-v0.0.46.md)) |
| v0.0.45 (released 20 October) | 1,409 (1,348 in one-cell region frames + 61 in the three town frames) | Crossings use spare Fast RAM; guard torches are back. Count from the release build's own CHIM regions line (1,348 region cells; the town frames as in v0.0.47) ([release notes](../releases/notes/RELEASE-v0.0.45.md)) |
| v0.0.44 (released 19 October) | as v0.0.43 | The patch release: the Bitter Coast trees fit in memory again; the same cells as v0.0.43 ([release notes](../releases/notes/RELEASE-v0.0.44.md)) |
| v0.0.44-dev1 | as v0.0.43 | Bitter Coast trees fit in memory again ([CHIM-BITTERCOAST-HEAP-SHAPEGUARD-43](../bugs/CHIM-BITTERCOAST-HEAP-SHAPEGUARD-43.md)) |
| v0.0.43 (released 19 October) | every exterior cell: 1,409 (1,348 in one-cell region frames + 61 in the three town frames) | The stair-walk cells (Ald-ruhn, Maar Gan, Suran), Balmora's border cells and 14 open-sea cells joined |
| v0.0.43-dev2 | 1,348 (97 %) | 38 more cells; the cells that waited for a hull policy pass |
| v0.0.43-dev1 (pre-release) | 1,310 (94 %) | Seabed cells without height data admitted; medium cells |
| v0.0.42 (released 17 October) | 1,168 of 1,395 (84 %) | |

From v0.0.43 on the denominator is the whole outdoors, 1,409 cells; the percentages above for earlier builds are out
of 1,395, the figure then counted.

The [cell tracker](CELL_TRACKER.md) holds the per-cell results: 1,193 of Vvardenfell's 1,292 land cells have passed
every measured audit; the other 99 land cells and the 98 sea-floor cells are empty sea (nothing placed, done as they
are). None is waiting for a hull policy and none fails an audit. Solstheim's 144 land cells are not started.

Since v0.0.43 no exterior cell of Vvardenfell is classic: no classic region maps are left outdoors. The interiors
followed in v0.0.48 ("Inner CHIM", 24 October 2026): the builder plans all 1,134 interiors of the base game as CHIM
rooms and converts 1,132 of them. The prison ship and the census office stay classic room maps on purpose: the
opening sequence runs in them with scripted objects that need object state, which CHIM rooms do not have yet (the
census office becomes a CHIM room once they do, [interior store](INTERIOR_STORE.md)). The rooms are
tracked too, see [Interiors](#interiors-every-room-on-the-tracker) below. Solstheim is not converted yet ([roadmap](../ROADMAP.md)).
The per-cell numbers above and on the [cell tracker](CELL_TRACKER.md) come from the tracker ingest after each
packaged build.

History, as written after v0.0.43-dev2 (all three items were fixed in v0.0.43). What still kept exterior cells
classic then:

- **39 cells held by the stair walk**
  ([CHIM-STAIR-STEPS-SOLID-43](../bugs/CHIM-STAIR-STEPS-SOLID-43.md)): Ald-ruhn, Maar Gan, Suran and one rope bridge
  cell fail it, and the town cells around them wait for them. The fix is in the shared converter (collision checked
  over every visible flight), on its way into v0.0.43-dev3.
- **8 Balmora border cells** were built as narrow classic strips around the town frame, and **14 open-sea cells**
  off the west coast were never selected
  ([CHIM-BALMORA-INSET-SLIVERS-43](../bugs/CHIM-BALMORA-INSET-SLIVERS-43.md),
  [CHIM-OCEAN-CELL-RECORD-CLASSIC-43](../bugs/CHIM-OCEAN-CELL-RECORD-CLASSIC-43.md)); both are fixed for
  v0.0.43-dev3.

No cell outside these was over the memory budget or failing an audit.

## History: v0.0.41 preparation notes, 15 October 2026

All of them are from 15 October 2026; within that day they stay in the order they were written.

These notes record the state during the v0.0.41 preparation and are kept as written. The current state is at the
[top of this page](#current-state).

[CHIM-CELL-FEATURE-LIST-INCOMPLETE-38](../bugs/CHIM-CELL-FEATURE-LIST-INCOMPLETE-38.md) — 15 October 2026, v0.0.41-dev1: full-build preparation rejected five explicitly selected ocean routing cells absent from the original CELL/LAND inventory, before legacy compilation. The source checklist now records additional ocean routing cells separately and allows their absence only before routing rows are appended. Final classification/stage verification still requires every row and CHIM routing flags; undeclared or unselected missing cells are rejected. All 98 targeted checks across five modules pass, including three new ocean checklist regressions. Exact production conversion, native ocean behavior, image/package and delivery checks remain pending; coverage states are unchanged.

[CHIM-FRAME-STATIC-SEAM-40](../bugs/CHIM-FRAME-STATIC-SEAM-40.md) — 15 October 2026, v0.0.41-dev1: whole-world metadata binding failed because tutorial barrel reference 172851 lacked its original CELL, while the original audit records [-2,-9]. A narrow source correction restores only that missing field before capture, rejecting nonempty wrong cells and every other identity/transform mismatch. Fifty focused Seyda/ownership checks pass, including three new semantic regressions. The preceding 4,247-test full-suite pass remains historical; the repaired world is pending. The prepared Linux source kit is held and undelivered. Native, image/package and playtest acceptance remain pending; coverage states are unchanged.

[CHIM-FRAME-STATIC-SEAM-40](../bugs/CHIM-FRAME-STATIC-SEAM-40.md) — 15 October 2026, v0.0.41-dev1 image integration follow-up: added Seyda dependency numbers and model digests are checked against the world-index-bound source manifest before source-carrier static parity includes them. Frames without supplements retain prior behavior. The focused ownership/apron module now passes 33 checks, including five new semantic regressions and missing/rebound-model rejection. The issue remains OPEN; exact world rebuild, held-boundary/native and image/package checks remain pending.

[CHIM-FRAME-STATIC-SEAM-40](../bugs/CHIM-FRAME-STATIC-SEAM-40.md) — 15 October 2026, v0.0.41-dev1: a source repair supplements only missing Seyda apron dependencies using the included original-cell owner's exact compiled mesh and textures, preserving original identity and unique ownership while translating frame-local origins. It targets rock reference 251397 and shell reference 461804; 32 focused ownership/apron checks pass. The rebuilt world and held boundary/native checks remain pending. Separately, independent normal interior/actor/UI conversion completed 2,451 files with unchanged source and inputs; it is not image, native or package acceptance. CHIM coverage states are unchanged. Earlier full-suite and world results remain bound to their preceding source; changed apron acceptance is pending.

[CHIM-FRAME-STATIC-SEAM-40](../bugs/CHIM-FRAME-STATIC-SEAM-40.md) — 15 October 2026, v0.0.41-dev1: exact source validation completed 4,242 tests (4,236 passed, three Windows-only skips and three Census expected failures), with zero failures/errors; the matching engine compiled. The completed 369-frame world passed structural/source, modeled heap, host zone-walk and scoped stair gates. Of 547 boundary comparisons, 544 measured agreement and three remain held (237, 241, 242). Of 36 sampled models, 22 have matching face counts and unique face correspondence; 14 differ in collision-only versus visual representation and require payload/sprite/native review. These measurements do not establish visual severity or universal equivalence. Native captures, independent interior conversion, image assembly/readback and package acceptance remain pending; coverage states are unchanged. Stair evidence retains 15,348 advisory findings despite zero blocking failures.

15 October 2026: active preparation now targets v0.0.41-dev1. The planned final release title is **v0.0.41: Collisions And Boundaries**. Earlier source snapshots, checks and findings retain their recorded version identities; they do not establish acceptance of this development candidate. Matching source validation, completed image assembly/readback, native checks, packaging and delivery remain separate gates. See the [current development candidate](../releases/notes/RELEASE-v0.0.41-dev1.md).

[BUILD-INVENTORY-PALETTE-41](../bugs/BUILD-INVENTORY-PALETTE-41.md) — 15 October 2026, v0.0.41 source candidate: image assembly prepares inventory before the sky palette pass, which rejected current AWIC icons and AWI2/AWST metadata as unknown images. The source repair validates each inventory format at its exact path, remaps only icon pixels and preserves metadata bytes. Scoped evidence contains 15 passing palette checks and 2 passing inventory-asset checks on matching unchanged source. Actual image assembly, native verification, packaging and shipment remain pending.

[CHIM-FRAME-STATIC-SEAM-40](../bugs/CHIM-FRAME-STATIC-SEAM-40.md) — 15 October 2026, v0.0.41 source candidate: the 941 world stopped at the unchanged ownership guard because ten explicitly deferred Seyda references reappeared through a named-town apron. The candidate applies the existing exact owner dispositions to named and regional neighbours alike. All ten original deferred IDs are verified and 38 focused checks pass. Fresh affected-world conversion and renewed boundary/memory checks remain pending; no coverage, native, package or maintainer acceptance is promoted.

[CHIM-MODEL-ARENA-RESERVE-41](../bugs/CHIM-MODEL-ARENA-RESERVE-41.md) — 15 October 2026: exact allocation and predecessor-world checks remain separately recorded. The later 941 world stopped at its ownership guard because named aprons bypassed ten existing deferred-owner dispositions. The source-only disposition repair passes 38 focused checks; fresh world, boundary/model review and native/package acceptance remain pending.

[CHIM-RECIPE-APRON-SCOPE-41](../bugs/CHIM-RECIPE-APRON-SCOPE-41.md) — 15 October 2026, v0.0.41 candidate: recipe repair converted all four affected frames with structural PASS. Three still failed the unchanged memory gate (peaks 6,957,632; 6,939,952; 6,644,768 bytes for (10,0), (10,1), (9,2)); (11,0) passed at 5,875,568 bytes. The separate placed-model reserve repair passes all four on identical world bytes. A complete successor world and recipe/model/sprite equivalence and native checks remain pending.

15 October 2026: exact-source validation completed 4,231 tests: 4,225 passed, three Windows-only skips and three tracked Census expected failures. The 71 focused tests and original-data readback across nine frame positions passed, consistently hiding 33 of 158 original references at stronghold state 6 while preserving unknown scripts. All 243 player resources are reusable after exact producer, input and file verification. Complete combined-world conversion, native comparison, packaging and shipment remain pending; coverage counts are unchanged.

### v0.0.41 candidate - visibility aprons, 15 October 2026

[CHIM-VISIBILITY-APRON-SCOPE-41](../bugs/CHIM-VISIBILITY-APRON-SCOPE-41.md) - The combined world stopped at Tel Uvirith, original cell (10, 1), because
its approved fixed stronghold snapshot required a source radius of zero.
Regional frames now audit neighbouring cells for separate aprons. The repair
keeps visibility snapshots bound to each original cell across all frames that
audit it. Unknown scripts and unaudited references remain visible. Runtime
quest progression is still deferred; complete conversion and native/package
acceptance remain pending. Coverage counts are unchanged.

### v0.0.41 candidate - window support, 15 October 2026

[CHIM-WINDOW-TOWER-SUPPORT-41](../bugs/CHIM-WINDOW-TOWER-SUPPORT-41.md) - The combined v0.0.41 world build stopped while mounting four Nordic windows
from original cell (7, 22) into the adjacent frame apron. Their supporting
thatched tower was present, but the facade search accepted only model names
containing "house". Exact source triangles support all four windows under the
existing distance and outward-normal checks.

The candidate recognizes the original thatched-tower model in both local and
neighbouring facade searches. It keeps original reference ownership, geometry,
collision, mounting range and clearance. Arbitrary props are still rejected.
The failing build is preserved; complete conversion, native comparison and
fresh package readback remain pending. Coverage counts are not promoted.

15 October 2026, v0.0.41 candidate: 50 focused lava/polygon/terrain checks
and 47 emulator preset/launcher checks pass. Both original failing chunks pass
coverage against the unchanged cached geometry. Full combined-world, exact
source suite, native, package and shipment checks remain pending.

### v0.0.41 candidate - lava coverage, 15 October 2026

[CHIM-LAVA-DUPLICATE-VERTEX-40](../bugs/CHIM-LAVA-DUPLICATE-VERTEX-40.md) - The v0.0.40 combined-world build stopped on two chunks in cell (2, -2).
Readback of the exact cached units found five affected coverage samples:
each has one lava surface and lava contents (-5) at the required depth.
A tiny edge collapses to identical adjacent vertices when the chunk is
translated into float32 frame coordinates. The polygon test mistook this
zero-length edge for a boundary through every sample.

The v0.0.41 candidate skips only exactly identical adjacent XY vertices.
It preserves edge ambiguity, outside rejection and empty/degenerate rejection;
no geometry, collision, pool height, tolerance or engine format is changed.
Full-world validation, native checks, fresh package readback and delivery
remain separate and pending. No coverage count is promoted.

### Compiled apron selection, 15 October 2026

CHIM-FRAME-STATIC-SEAM-40 — The full combined conversion found a conservative
source box overlapping an apron although the compiled rock footprint ends
0.83 game units outside it. The selection now records and excludes only external
references whose compiled pieces all miss that apron. Owned originals, reaching
pieces and missing-piece failures remain protected. The original reference and
compiled boxes remain in the source receipt. All 68 focused checks pass.
The preceding source passed 4,218 tests: 4,212 passed, three Windows checks
skipped and three tracked Census cases were expected failures. The later source
requires its own full suite and combined validation. Native, package and shipment
acceptance remain pending; no converted or accepted coverage count is promoted.

[Canonical report](../bugs/CHIM-FRAME-STATIC-SEAM-40.md).

### Paired boundary validation, 15 October 2026

CHIM-FRAME-STATIC-SEAM-40 — The latest v0.0.40 paired conversion passes structural, heap, zone-walk and
stair validation. The 3,836 tested steps and ramps pass; 610 advisory results
remain recorded. Across 2,816 paired positions, full-static support states agree
and the maximum supported-height difference is 0.000077 game units. Terrain,
water and common standing-hull controls agree. The complete 369-frame successor
is being built from the same converter source; its acceptance remains pending.
The exact source full suite is running. Native gameplay, other boundary segments,
fresh package readback and shipment remain separate unfinished gates.

[Canonical report](../bugs/CHIM-FRAME-STATIC-SEAM-40.md).

### Apron ownership follow-up, 15 October 2026

The source owner check found twelve additional references in the sampled
regional apron: four placements of the fourth kelp mesh, four objects already
deferred by Seyda, and four nonsolid grasses represented by existing sprites.
The successor retains all four original kelp models. Regional aprons now honor
the included town's exact declared deferrals; nonsolid grasses retain the same
hash-verified sprite bytes and original transforms instead of duplicate meshes.
Unrecorded missing owners, changed original identities and corrupt sprite assets
still fail. The existing ownership validator is unchanged. Forty-seven focused
checks pass, including serialized ownership and sprite corruption controls.

The earlier authored-collision source passed 4,213 tests: 4,207 passed, three
Windows-only checks skipped, and three tracked Census expected failures. This
does not certify the later source. Combined conversion, native seams, gameplay,
fresh packaging and delivery remain pending; no coverage acceptance is promoted.

[Canonical report](../bugs/CHIM-FRAME-STATIC-SEAM-40.md).

### Current mapping evidence, 15 October 2026

The public reference records historical conversion and audit results. The release
plan records the current candidate separately: 435 original cells in 369 frames,
including all five ring-0, 171 ring-1 and 160 ring-2 cells. A town frame can own
several original cells, so frames, cells and boundary segments are different counts.

| Evidence layer | Current result | Remaining gate |
| --- | --- | --- |
| Earlier combined conversion | All 369 frames passed conversion, structure, heap, zone walking and stairs on that source | Later repairs need their own compiled and combined results |
| Corrected sampled boundary | Zero full-static support-status disagreements in 2,816 samples and 5,632 queries; terrain and water controls agree | Other 541 original segments remain unmeasured |
| Corrected Seyda frame | Compilation, zero structural failures, heap and zone-walk checks pass | Complete stair gate unfinished after memory exhaustion |
| Later combined attempt | Ownership validation failed before packing: original kelp omitted | Compile and validate the next kelp source correction |
| Native verification | No complete candidate traversal count established | Matched views, normal collision crossing, actors and gameplay |
| Package and delivery | No new candidate coverage promoted | Fresh image, exact package readback and delivery |

The regional scenery apron first reduced the southern Seyda comparison from
477 to 69 support-status disagreements. Original reference 463188 had identical
63 rendered faces but 40 collision hit-presence disagreements in 588 rays:
the regional path retained the authored RootCollisionNode while the legacy
Seyda carrier omitted it. A CHIM-only supplement verifies the original NIF and
visual hashes, preserves carrier bytes and appends the original authored hulls.

The corrected Seyda frame now compiles with zero structural failures and passes
heap and zone-walk checks. Compared with the repaired regional frame, the same
boundary has zero full-static support-status disagreements across 2,816 samples
(5,632 queries); terrain and water controls also agree. Its complete stair gate
is unfinished: the parallel run exceeded its memory limit and was stopped by
out-of-memory termination. A passing boundary sample is not a complete stair,
combined-world, native or package pass.

The combined attempt then stopped at ownership validation before packing:
original kelp references, including 463098, were omitted from the Seyda frame.
These references are present in the original source carrier and absent from the
existing flora sprite receipt; a legacy dressing filter removed them. The next
source correction retains only the three known original kelp meshes 01/02/03,
binds additions to the original scenery index and leaves unrelated deferred
dressing unchanged. All 43 focused Seyda, town and ownership checks pass.
Compiled verification of this later correction, native checks and packaging
remain pending. The earlier source's running full suite does not certify it.
See [the static seam report](../bugs/CHIM-FRAME-STATIC-SEAM-40.md).

Keep the candidate source/build identity, world index and validation hashes,
measured/failed/unmeasured seam segments, native evidence and package evidence
as separate plan fields. Earlier packaged receipts stay attached to their own
builds. A newer planned candidate never inherits their acceptance.

A boundary object may appear in multiple frames so it remains visible and
collidable during handover. Its original master, reference number, type and
transform select one logical owner; other copies are dependencies. Terrain or
scenery aprons, horizon samples and external dependencies do not add owned cells.
Per-type records must retain converted, failed, deferred and excluded references,
including NPCs, creatures and meshless lights. Geometry audits do not establish
dialogue, combat, quests or other gameplay.

Ring3 feasibility is future work after v0.0.40 delivery; it does not alter the
current plan or package layer. See [the roadmap](../ROADMAP.md#v0041-dev1-ring3-feasibility-after-v0040-delivery).
