# ESS-IMPORT-REPORT-LATE-WRITE-STRANDS-77: The original save importer could leave a converted save or a partial report behind when the report itself failed to open or write

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Open, since 28 December 2026, in v0.0.77-dev6 |
| Last checked | 28 December 2026, in v0.0.77-dev6, a report (time not recorded) |
| Status reason | Seen within the last 3 releases: last seen 28 December 2026, in v0.0.77-dev6. |
| Filed | By the developer, on 28 December 2026 at 19:22 UTC, in v0.0.77-dev6 |
| Closed | Not closed |
| Where | The original save importer (tools/import_ess.py) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 28 December 2026, in v0.0.77-dev6 |
| Reproduction | sometimes |
| Duplicate of | no |
| Persists in | v0.0.77-dev6 (last seen) |
| Severity | low: A failed import could leave files that look like a finished import; the player sees an error, but the leftover files can be mistaken for a good result |
| Family | Morrowind editions, archives and inputs (`game-data-editions`) |
| Feature | Saved games (`saves`) |
| Playtest version | not built |
| From commit | source fb3d7fc, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM unknown, engine unknown, world format unknown |
| Unknown because | a fault of the save import tool; no game build is involved |
| Platform or emulator | not in game (a fault of the host-side save importer, not of the game) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Morrowind editions, archives and inputs (`game-data-editions`). The builder reads the user's data the way Morrowind does (archive order, loose files) and checks inputs against known versions. See [families](README.md#families).

- [ASSETS-ARCHIVE-ORDER-32](ASSETS-ARCHIVE-ORDER-32.md): Asset readers ignore the Tribunal and Bloodmoon archives, so some textures are pre-expansion versions
- [BUILD-EDITION-DIFFERENCES-32](BUILD-EDITION-DIFFERENCES-32.md): GOG and Steam editions produce different builds (fonts, loose files)
- [BUILD-EDITION-SKY-32](BUILD-EDITION-SKY-32.md): Night sky and sky palette outputs depend on the Morrowind edition (loose .tga read before archive .dds)
- [BUILD-EXPANSION-INPUTS-UNCHECKED-66](BUILD-EXPANSION-INPUTS-UNCHECKED-66.md): With the expansions selected, the builder neither requires the Tribunal and Bloodmoon files nor checks them against known-good sizes and SHA-256
- [BUILD-EXPANSIONS-31](BUILD-EXPANSIONS-31.md): Tribunal and Bloodmoon cannot be converted with today's tools
- [BUILD-INPUTS-UNVERIFIED-32](BUILD-INPUTS-UNVERIFIED-32.md): The builder does not check user inputs (Morrowind data, Amiga libraries) against known versions
- [BUILD-PLUGIN-SOUNDS-32](BUILD-PLUGIN-SOUNDS-32.md): A GOG image includes 8 converted sounds that only an official plugin uses
- [INPUT-TRANSFER-ZIPS-25](INPUT-TRANSFER-ZIPS-25.md): The input preflight refused a game folder with two differently cased transfer ZIPs beside its Video folder
- [MWAD-DELETED-RECORD-35](MWAD-DELETED-RECORD-35.md): Readers disagree on what a deleted record is
- [MWAD-READER-CHECKS-35](MWAD-READER-CHECKS-35.md): Data readers: missing length checks, duplicate FRMR, diverging master lists, lock key
- [MWAD-STRING-DECODE-35](MWAD-STRING-DECODE-35.md): Data readers decode record strings four different ways
- [SEYDA-AUTHORED-COLLISION-BASE-ARCHIVE-79](SEYDA-AUTHORED-COLLISION-BASE-ARCHIVE-79.md): Seyda Neen's original collision meshes are looked up in the base game's archive only

Related bugs in other categories:

- [ESS-IMPORT-NONFINITE-CHARGE-77](ESS-IMPORT-NONFINITE-CHARGE-77.md): Importing an original-game save with an impossible item charge value left a half-written report and blocked a retry

<!-- END GENERATED CATEGORY -->
