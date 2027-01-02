# BUILD-EDITION-DIFFERENCES-32: GOG and Steam editions produce different builds

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), in v0.0.35 (date not recorded) |
| Last checked | 8 October 2026, in v0.0.32-dev, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.32-dev (47 releases); the last look: first noticed, 8 October 2026. |
| Filed | By someone not recorded, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | Not closed |
| Where | Builder inputs (BookArt fonts, loose-file overrides) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.32-dev |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.32-dev (last seen) |
| Severity | medium: Steam lacks the TTF fonts and GOG loose files override archives, so builds differ by edition. |
| Family | Morrowind editions, archives and inputs (`game-data-editions`) |
| Feature | The builder, its caches and the gates (`builder`) |

<!-- END GENERATED FACTS -->

_Last updated with AmiWind v0.0.42-dev1 (17 October 2026)._

## Status: 8 October 2026

Open. Fonts confirmed; loose-file differences not yet measured.

## Symptom

The six master files are identical in the GOG and Steam Game of the Year editions, but
builds differ: the Steam edition lacks the three TrueType fonts in `BookArt`, so the
builder falls back to Bethesda's bitmap fonts for interface and book text; and the GOG
installation has about 13,800 loose files that override archive copies in several
builder steps.

## Where

`tools/prepare_ui.py` (`bake_family`: TTF first, bitmap fallback), `tools/prepare_reading.py`,
and the steps that let loose files override archives (`npc_geometry.py`,
`prepare_media_assets.py`, `prepare_shared_sky_assets.py`, `build_night_sky.py`).

## How it happened

The builder was developed against the GOG installation and follows the game's rule that
loose files override archives.

## Why it was not caught

Only one edition was ever built.

## Reproduction

Build from a Steam installation and compare the interface fonts and the files above with
a GOG build.

Measured (8 October 2026): 5,949 of the GOG loose files shadow a path in `Morrowind.bsa`
(5,895 meshes, 52 textures, 2 icons). Whether their contents differ from the archive copies
is still to be compared.

Compared by the loose-file A/B (8 October 2026): all three archives and all three masters are
byte-identical between GOG and Steam. Of 21,039 loose GOG files, 8,592 equal their winning archive
copy, 1 differs (`meshes/r/iceminion.nif`, a case-only node name), and 12,446 are loose-only:
mostly the original `.tga`/`.bmp` art behind archived `.dds` files (the game reads `.dds`), plus
the official plugins' files and 8 plugin sounds. So the original game shows the same world in
both editions; AmiWind's builder does not yet (BUILD-EDITION-SKY-32, BUILD-PLUGIN-SOUNDS-32,
ASSETS-ARCHIVE-ORDER-32).

## Repair

Not yet: measure whether GOG's loose files differ from the archive copies; make the
builder report which font source and which loose overrides it used (in the known-inputs
check and the build summary), so builds say which edition-specific inputs they used.
GOG stays the reference edition.

## Verification

Pending.

## Prevention

The known-inputs check identifies the edition and reports edition-specific inputs.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Morrowind editions, archives and inputs (`game-data-editions`). The builder reads the user's data the way Morrowind does (archive order, loose files) and checks inputs against known versions. See [families](README.md#families).

- [ASSETS-ARCHIVE-ORDER-32](ASSETS-ARCHIVE-ORDER-32.md): Asset readers ignore the Tribunal and Bloodmoon archives, so some textures are pre-expansion versions
- [BUILD-EDITION-SKY-32](BUILD-EDITION-SKY-32.md): Night sky and sky palette outputs depend on the Morrowind edition (loose .tga read before archive .dds)
- [BUILD-EXPANSION-INPUTS-UNCHECKED-66](BUILD-EXPANSION-INPUTS-UNCHECKED-66.md): With the expansions selected, the builder neither requires the Tribunal and Bloodmoon files nor checks them against known-good sizes and SHA-256
- [BUILD-EXPANSIONS-31](BUILD-EXPANSIONS-31.md): Tribunal and Bloodmoon cannot be converted with today's tools
- [BUILD-INPUTS-UNVERIFIED-32](BUILD-INPUTS-UNVERIFIED-32.md): The builder does not check user inputs (Morrowind data, Amiga libraries) against known versions
- [BUILD-PLUGIN-SOUNDS-32](BUILD-PLUGIN-SOUNDS-32.md): A GOG image includes 8 converted sounds that only an official plugin uses
- [ESS-IMPORT-REPORT-LATE-WRITE-STRANDS-77](ESS-IMPORT-REPORT-LATE-WRITE-STRANDS-77.md): The original save importer could leave a converted save or a partial report behind when the report itself failed to open or write
- [INPUT-TRANSFER-ZIPS-25](INPUT-TRANSFER-ZIPS-25.md): The input preflight refused a game folder with two differently cased transfer ZIPs beside its Video folder
- [MWAD-DELETED-RECORD-35](MWAD-DELETED-RECORD-35.md): Readers disagree on what a deleted record is
- [MWAD-READER-CHECKS-35](MWAD-READER-CHECKS-35.md): Data readers: missing length checks, duplicate FRMR, diverging master lists, lock key
- [MWAD-STRING-DECODE-35](MWAD-STRING-DECODE-35.md): Data readers decode record strings four different ways
- [SEYDA-AUTHORED-COLLISION-BASE-ARCHIVE-79](SEYDA-AUTHORED-COLLISION-BASE-ARCHIVE-79.md): Seyda Neen's original collision meshes are looked up in the base game's archive only

<!-- END GENERATED CATEGORY -->
