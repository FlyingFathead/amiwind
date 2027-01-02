# FFS-DIRECTORY-HASH-32: Thousands of files in one directory are slow to open on a real FFS disk

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Open, since 8 October 2026, in v0.0.32-dev |
| Last checked | 1 January 2027 07:49 UTC, in v0.0.79-dev2, a report |
| Status reason | Seen within the last 3 releases: last seen 1 January 2027, in v0.0.79-dev2. |
| Filed | By someone not recorded, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | Not closed |
| Where | Flat maps/ directory in the disk layout (tools/build_aga.py) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.32-dev |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.32-dev (last seen) |
| Severity | medium: Crowded directory adds about 20 ms per map load in the emulator. |
| Family | Disk images, partitions and launchers (`disk-image-layout`) |
| Feature | Emulators, real Amigas and the Raspberry Pi (`platform`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-08 | v0.0.32-dev1 | filed | - | - | - | - | someone not recorded | - |
| 2026-10-08 | v0.0.32-dev | noticed | - | - | - | - | review | - |
| 2027-01-01 09:49 +0200 | v0.0.79-dev2 | seen again | - | - | - | - | session | Measured on the v0.0.79-dev2 disk image with the emulator's own disk trace, five loads in a row, the same engine and 160 buffers each time: 170,322 disk commands and 173.7 MB read with the large folders as they are, 80,836 commands and ... |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.32-dev
- 2026-10-08: CHIM world-format follow-up findings: FFS sweep, walk replay and per-placement visibility (branch v0.0.33-chim-format).
- 2026-10-08: Independent review of the open-world plan: All performance figures were taken with the emulator at host speed; flat directories are slow on real FFS; brush models may fragment down the terrain BSP; the loader stages lumps before decoding.
- 2027-01-01 09:49 +0200: seen again in v0.0.79-dev2: Measured on the v0.0.79-dev2 disk image with the emulator's own disk trace, five loads in a row, the same engine and 160 buffers each time: 170,322 disk commands and 173.7 MB read with the large folders as they are, 80,836 commands and ...

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.43-dev3 (18 October 2026)._

## Status: 8 October 2026

Open. Found by an independent review of the open-world plan. First emulator measurement
8 October 2026 (CHIM world-format follow-up, branch v0.0.33-chim-format).

## Symptom

Classic FFS resolves names through 72 hash chains per directory. With thousands of maps in
`maps/`, each open walks long chains (an estimated ~135 block reads for 9,698 maps), which
costs seconds on a real disk and is invisible in the emulator.

## Where

Disk layout written by `tools/build_aga.py` (flat `maps/` directory).

## How it happened

Few maps until now.

## Why it was not caught

The emulator reads host files quickly.

## Reproduction

Count files per directory in a whole-world layout; time opens on a real FFS disk.

Measured in FS-UAE (8 October 2026): the legacy `maps/` folder holds about 2,741 entries. The same
maps loaded alone in a directory and among 2,677 dummy files: median 94 ms against 120 ms per map
load, about 20 ms extra per load from the crowded directory alone, in the emulator. A real disk is
expected to be slower per block read.

## Repair

Not yet: few large spatially ordered pack files (Quake PAK) instead of thousands of loose files.

## Verification

Pending: the emulator figure above; a real FFS disk number is still needed.

## Prevention

The builder reports files per directory with a limit (the classic FFS few-files-per-directory rule
of the disk-layout gate).

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Disk images, partitions and launchers (`disk-image-layout`). Classic FFS limits: partitions under 2 GiB, few files per directory; launchers list every disk. See [families](README.md#families).

- [ADF-CREATE-LATE-ARRIVAL-OVERWRITE-77](ADF-CREATE-LATE-ARRIVAL-OVERWRITE-77.md): Creating a floppy image without the replace option could overwrite a disk image that appeared at the same path meanwhile
- [ADF-REPLACE-OWN-ERROR-LEAVES-NAME-EMPTY-77](ADF-REPLACE-OWN-ERROR-LEAVES-NAME-EMPTY-77.md): A save over its own floppy image whose move aside reports an error after the move took place leaves the image's name empty and the original under an unreported temporary name, while saying the file was left as it is
- [ADF-ROLLBACK-FAILED-LOOK-RESTORES-REJECTED-77](ADF-ROLLBACK-FAILED-LOOK-RESTORES-REJECTED-77.md): A refused save over its own floppy image can put the rejected image back under the image's name when one look at the file it moved off the name fails with a read error
- [ADF-ROLLBACK-OLD-NAME-SWAP-TRUSTED-77](ADF-ROLLBACK-OLD-NAME-SWAP-TRUSTED-77.md): Rolling back a refused save over its own floppy image can give the image's name to the wrong file when the kept original is moved or replaced during the rollback
- [ADF-ROLLBACK-RESTORE-ERRORS-SILENT-77](ADF-ROLLBACK-RESTORE-ERRORS-SILENT-77.md): A refused save over its own floppy image can leave the image's name empty when one look at the kept original fails, and a failed restore of the original is not reported
- [AMIGA-DISK-2GIB-LIMIT-33](AMIGA-DISK-2GIB-LIMIT-33.md): Amiga disk limits: partitions below 2 GiB and starting below 2 GiB, files well under 2 GiB, drive images below 4 GiB
- [AW-20260928-17](AW-20260928-17.md): FS-UAE 24-bit-addressing option rejected
- [BENCH-FSUAE-PLAIN-HDF-32](BENCH-FSUAE-PLAIN-HDF-32.md): FS-UAE does not mount a plain 1.5 GiB partition hard file
- [BUILD-HDF-BUFFERS-32](BUILD-HDF-BUFFERS-32.md): Hard disk buffer and MaxTransfer defaults depend on the disk type
- [BUILD-IMAGE-ALL-CHIM-PREFLIGHT-43](BUILD-IMAGE-ALL-CHIM-PREFLIGHT-43.md): The first build with every exterior on CHIM stops in the image preflight: with no classic world maps left, the disk layout check refuses with a message that names no file or limit
- [BUILD-LAYOUT-GATE-AFTER-WRITE-33](BUILD-LAYOUT-GATE-AFTER-WRITE-33.md): The disk-layout gate ran only after the partitions and drives were written, and not on the dry-run image
- [BUILD-WORLD-PARTITION-MOUNT-33](BUILD-WORLD-PARTITION-MOUNT-33.md): Full v0.0.33-dev1 image stops at 'Please insert volume AW_WORLD3': a partition starts beyond 2 GiB
- [EMULATOR-TEMPLATES-WORLD-32](EMULATOR-TEMPLATES-WORLD-32.md): The static emulator templates list only the boot disk, not the world disk
- [HDF-WRITER-01](HDF-WRITER-01.md): Private image refresh left file-owned blocks marked free
- [IMAGE-ACTOR-SKIN-REPEATS-46](IMAGE-ACTOR-SKIN-REPEATS-46.md): Every actor skin is stored twice (standing and mover model): 65 MB of repeated skin pixels
- [IMAGE-BOOT-PAYLOAD-OVER-2GIB-48](IMAGE-BOOT-PAYLOAD-OVER-2GIB-48.md): The v0.0.48-dev2 image stopped in its payload preflight: the boot payload (2.75 GB with the batch room residents and the CHIM interior store) is over one partition and the layout could not split it
- [IMAGE-DUPLICATE-FILES-46](IMAGE-DUPLICATE-FILES-46.md): 26 MB of byte-identical files on the boot disk (actor models, voice lines, sprites under two names)
- [IMAGE-LAYOUT-PLAN-ACTOR-LIBRARY-48](IMAGE-LAYOUT-PLAN-ACTOR-LIBRARY-48.md): The image step stopped at its disk layout check: the layout plan left out the actor library it installs (+145 MB on a MiniWind boot partition)
- [IMAGE-MEDIA-CATALOGUE-ON-DISK-46](IMAGE-MEDIA-CATALOGUE-ON-DISK-46.md): A 64 MB build report (the media catalogue) shipped on the Amiga boot disk; nothing in the game reads it
- [IMAGE-ONE-HDF-TARGET-36](IMAGE-ONE-HDF-TARGET-36.md): The game ships on two drive images and three world partitions; the project target is the whole game on one HDF
- [PI-IMAGE-WORK-FOLDER-65](PI-IMAGE-WORK-FOLDER-65.md): The Pi 4B drive image builder stops when its system half comes from the cache: the work folder is never made
- [PI-UPGRADE-PICKS-SNAPSHOT-OVER-RELEASE-77](PI-UPGRADE-PICKS-SNAPSHOT-OVER-RELEASE-77.md): With a snapshot and the release on the Raspberry Pi 4B drive, the start-up picks the snapshot, and the upgrade note does not fit the drive or warn about saves
- [ROOM-RESIDENT-MODELS-SIZE-48](ROOM-RESIDENT-MODELS-SIZE-48.md): The batch rooms' resident models take 1.66 GB in about 10,800 files, more than all the rooms themselves
- [WORLD-HDF-OVER-2GIB-32](WORLD-HDF-OVER-2GIB-32.md): The world hard disk image is 32,768 bytes over 2 GiB
- [WORLD-THIRD-PARTITION-32](WORLD-THIRD-PARTITION-32.md): The world image now needs a fourth partition (DW2); launchers were only used with three

Related bugs in other categories:

- [IMAGE-LOADS-SLOWER-66](IMAGE-LOADS-SLOWER-66.md): Area loads on the v0.0.66-dev2 image take 1.3 to 2.2 times as long as on v0.0.66-dev1 with the same file work (Vivec 13.6 s against 29.9 s)
- [STREAM-FFS-SEEK-32](STREAM-FFS-SEEK-32.md): Random 16 KiB reads on FFS run at 0.44 MB/s and take most of the CPU

<!-- END GENERATED CATEGORY -->
