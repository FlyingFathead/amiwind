# WORLD-THIRD-PARTITION-32: The world image now needs a fourth partition (DW2); launchers were only used with three

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## Reported 2 times before it was closed

- Reported with v0.0.32-dev1 at 2026-10-08 (time not recorded): WORLD-THIRD-PARTITION-32: the world image needs more partitions
- Reported with v0.0.36-dev3 at 2026-10-11 00:43 +0300: two disks and three world partitions; the target is one HDF

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Closed, since 20 October 2026, in v0.0.46 |
| Last checked | 10 October 2026 21:43 UTC, in v0.0.36-dev3, a report |
| Status reason | Not recorded when it was closed. |
| Filed | By the developer, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | By someone not recorded, on 20 October 2026, time not recorded, in v0.0.46; the maintainer's approval not recorded; explanation not recorded |
| Where | World disk layout and launchers (fourth partition DW2) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.32-dev1 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.32-dev1 (last seen) |
| Severity | medium: Launchers and emulator setups were only used with three partitions; WinUAE untested. |
| Family | Disk images, partitions and launchers (`disk-image-layout`) |
| Feature | Emulators, real Amigas and the Raspberry Pi (`platform`) |
| Playtest version | v0.0.32-dev1 |
| From commit | source and engine 978475d |
| CHIM engine version | none: legacy engine |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-08 | v0.0.32-dev1 | filed | - | - | - | - | the developer | - |
| 2026-10-08 | v0.0.32-dev1 | noticed | v0.0.32-dev1 | - | - | - | developer | - |
| 2026-10-08 | v0.0.32-dev1 | seen again | - | - | - | - | - | WORLD-THIRD-PARTITION-32: the world image needs more partitions |
| 2026-10-11 00:43 +0300 | v0.0.36-dev3 | seen again | - | - | - | - | - | two disks and three world partitions; the target is one HDF |
| 2026-10-20 | v0.0.46 | closed | - | - | - | - | someone not recorded | explanation not recorded; the maintainer's approval not recorded |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.32-dev1
- 2026-10-08: seen again in v0.0.32-dev1: WORLD-THIRD-PARTITION-32: the world image needs more partitions
- 2026-10-08: v0.0.32-dev1: v0.0.32-dev1 delivery and smoke test findings: The recorded Seyda Neen maps are rewritten by later image passes (high priority for v0.0.32 final), the Arena and Balmora are heavily fogged, the world disk image is just over 2 GiB and the ...
- 2026-10-08: dev1 image build findings: The dev1 image passed the xdftool step and then stopped on an undefined report in its last step (fixed).
- 2026-10-11 00:43 +0300: seen again in v0.0.36-dev3: two disks and three world partitions; the target is one HDF

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.43-dev3 (18 October 2026)._

## Status: 8 October 2026

Open. Found in the v0.0.32-dev1 image build.

## Symptom

With trees and grass the world payload needs a fourth partition, DW2, on the second world drive (v0.0.31 used DH0,
DW0, DW1). The launchers and emulator setups have only been used with the old layout.

## Where

`tools/world_volumes.py`; launcher and emulator configs.

## How it happened

Flora adds about 5,000 sprites and map size.

## Why it was not caught

First from-scratch build with flora.

## Reproduction

dev1 image build.

dev1 smoke test (8 October 2026): the launchers add the world disk with every partition and the
game runs in FS-UAE; WinUAE mounting of DW2 is untested. The static emulator templates list no
world disk at all ([EMULATOR-TEMPLATES-WORLD-32](EMULATOR-TEMPLATES-WORLD-32.md)), and the world
disk image is now slightly over 2 GiB ([WORLD-HDF-OVER-2GIB-32](WORLD-HDF-OVER-2GIB-32.md)).

## Repair

Not yet: smoke-test that DW2 mounts in FS-UAE and WinUAE with the shipped launchers; record the layout.

## Verification

Pending (dev1 smoke test).

## Prevention

The smoke test checks every partition is mounted.

## Outlook

The need for more than one world partition is an early-development scaling problem, and it is being
worked on. Today's world is stored as thousands of overlapping region maps, and every exterior object is
duplicated into each region that can see it, so the converted world outgrows one partition.

The world streamer (the CHIM engine, from v0.0.33) stores every model, texture and placement once and loads
the world in small chunks. On the first converted town it needs about an eighth of the disk space of the
region maps. The goal for the whole game is a single hard file, so additional partitions beyond one should
stop being an issue as the engine changes. Until then, the launchers and the partition check must handle
however many world partitions a build produces.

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
- [FFS-DIRECTORY-HASH-32](FFS-DIRECTORY-HASH-32.md): Thousands of files in one directory are slow to open on a real FFS disk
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

<!-- END GENERATED CATEGORY -->
