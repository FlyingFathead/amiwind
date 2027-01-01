# SEYDA-AUTHORED-COLLISION-BASE-ARCHIVE-79: Seyda Neen's original collision meshes are looked up in the base game's archive only

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Open, since 1 January 2027, in v0.0.79-dev2 |
| Last checked | 1 January 2027, in v0.0.79-dev2, a report (time not recorded) |
| Status reason | Seen within the last 3 releases: last seen 1 January 2027, in v0.0.79-dev2. |
| Filed | By a worker, on 1 January 2027 at 10:19 UTC, in v0.0.79-dev2 |
| Closed | Not closed |
| Where | Builder, the CHIM stage of Seyda Neen (tools/chim/seyda.py, retain_authored_collision) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 1 January 2027, in v0.0.79-dev2 |
| Reproduction | unknown |
| Duplicate of | no |
| Persists in | v0.0.79-dev2 (last seen) |
| Severity | low: Found by reading the code; no build has stopped on it, and the town's models that need it are in the base archive so far. |
| Family | Morrowind editions, archives and inputs (`game-data-editions`) |
| Feature | Vvardenfell exteriors (`exterior-world`) |
| Playtest version | v0.0.79-dev2 |
| From commit | source af47876, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM unknown, engine unknown, world format unknown |
| Unknown because | found in the builder's source, not in a build's output |
| Platform or emulator | not in game (a stage of the builder, read in its code) |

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
- [ESS-IMPORT-REPORT-LATE-WRITE-STRANDS-77](ESS-IMPORT-REPORT-LATE-WRITE-STRANDS-77.md): The original save importer could leave a converted save or a partial report behind when the report itself failed to open or write
- [INPUT-TRANSFER-ZIPS-25](INPUT-TRANSFER-ZIPS-25.md): The input preflight refused a game folder with two differently cased transfer ZIPs beside its Video folder
- [MWAD-DELETED-RECORD-35](MWAD-DELETED-RECORD-35.md): Readers disagree on what a deleted record is
- [MWAD-READER-CHECKS-35](MWAD-READER-CHECKS-35.md): Data readers: missing length checks, duplicate FRMR, diverging master lists, lock key
- [MWAD-STRING-DECODE-35](MWAD-STRING-DECODE-35.md): Data readers decode record strings four different ways

<!-- END GENERATED CATEGORY -->
