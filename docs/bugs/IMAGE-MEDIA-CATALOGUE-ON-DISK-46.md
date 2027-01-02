# IMAGE-MEDIA-CATALOGUE-ON-DISK-46: a 64 MB build report shipped on the Amiga disk

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 25 December 2026, in v0.0.76 |
| Last checked | 25 December 2026, in v0.0.77-dev1, a test, the fault not seen (time not recorded) |
| Status reason | The fix is confirmed: confirmed by a test, v0.0.77-dev1 line (a52ca365c6), 25 December 2026. |
| Filed | By the maintainer, on 21 October 2026, time not recorded, in v0.0.47-dev3 |
| Closed | By a worker, on 25 December 2026 at 21:16 UTC, in v0.0.76; approved by the maintainer; fixed (a52ca36) |
| Where | tools/prepare_media_assets.py stage_catalogue (image step): id1/media/catalogue.json |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 20 October 2026, in v0.0.46 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.57 |
| Severity | medium: 64,068,821 bytes (4.4 % of the boot payload) of dead weight in every image |
| Family | Disk images, partitions and launchers (`disk-image-layout`) |
| Feature | The builder, its caches and the gates (`builder`) |
| Playtest version | 2026_10_20_v0.0.46_release_a3fb9b74 |
| From commit | source a3fb9b7, engine a3fb9b7, CHIM world a3fb9b7 |
| CHIM engine version | CHIM 0.2.1, engine a3fb9b7, world format 0.7 |
| Platform or emulator | not in game (builder: payload files of the release run) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a commit | v0.0.57 (10dca0112f) | 2026-10-20 | commit 10dca0112f of 2026-10-20, in the history of the development line at a52ca365c6; the first pushed snapshot that holds it is v0.0.57 | the commit that carries the fix of this entry (its message names the entry) |
| shipped | the v0.0.57 release | v0.0.57 (a6f1fdde62) | 2026-10-31 | the pushed v0.0.57 release is the tree of a6f1fdde62, which holds the fix commit 10dca0112f (git merge-base --is-ancestor) | A pushed release holds the fix; it stays open until a test or a build confirms it. |
| confirmed by a test | a test module | v0.0.77-dev1 line (a52ca365c6) | 2026-12-25 | with src, tools and tests on the import path: python3 -B -m unittest, on the development line at a52ca365c6, which holds the fix 10dca0112f: tests/test_build_defaults.py DefaultBuildShipsTheRelease.test_media_catalogue_stays_off_the_image_by_default (29 tests OK); tests/test_media_assets.py MediaAssetsTests.test_catalogue_stays_off_the_payload_unless_asked (17 tests OK) | A builder fault: the test names this entry and passes; the fix is in the pushed v0.0.57; the game is not involved, so no play check applies. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-20: reported in v0.0.46
- 2026-10-20: fixed in source: a commit, v0.0.57 (10dca0112f); commit 10dca0112f of 2026-10-20, in the history of the development line at a52ca365c6; the first pushed snapshot that holds it is v0.0.57: the commit that carries the fix of this entry (its message names the entry)
- 2026-10-31: shipped: the v0.0.57 release, v0.0.57 (a6f1fdde62); the pushed v0.0.57 release is the tree of a6f1fdde62, which holds the fix commit 10dca0112f (git merge-base --is-ancestor): A pushed release holds the fix; it stays open until a test or a build confirms it.
- 2026-12-25: confirmed by a test: a test module, v0.0.77-dev1 line (a52ca365c6); with src, tools and tests on the import path: python3 -B -m unittest, on the development line at a52ca365c6, which holds the fix 10dca0112f: tests/test_build_defaults.py DefaultBuildShipsTheRelease.test_media_catalogue_stays_off_the_image_by_default (29 tests OK); tests/test_media_assets.py MediaAssetsTests.test_catalogue_stays_off_the_payload_unless_asked (17 tests OK): A builder fault: the test names this entry and passes; the fix is in the pushed v0.0.57; the game is not involved, so no play check applies.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.46 (20 October 2026)._

## Symptom

The v0.0.46 image carries `id1/media/catalogue.json` on its boot partition: 64,068,821 bytes, 4.4 % of the
boot payload, which nothing in the game reads.

## Where

The image step's media staging (`tools/prepare_media_assets.py`, `stage_catalogue`), called by
`tools/build_aga.py`.

## How it happened

The media stage's coverage report (every source, its converted output, its lookups) was written into the
payload as a "lookup catalogue" when the complete media import was added, as a record of what the image holds.
The engine never got a reader for it: it finds sounds and videos by their own names and the video list
`id1/intro/videos.awl`. The report grew with every sound and voice line of the game.

## Why it was not caught

Nothing measured the payload by file until the size split of the v0.0.46 image (20 October 2026). The size
guard compares totals between builds, and the file was there from the start.

## Reproduction

Any full build up to v0.0.46: `image/boot/id1/media/catalogue.json`.

## Repair

Checked again before the change: no reader in `engine/` (C and QuakeC), the Toolkit or the release tooling; the
only reader is the harvest stage (`tools/prepare_harvest.py`), which reads the media stage's own copy at build
time. The image step now keeps the report beside the image only (`image/media-coverage.json`); the payload
preflight no longer counts it. `build.py --media-catalogue on` (debugging only) still writes it into the
payload. The release payload classes no longer list it.

## Verification

Unit tests (`tests/test_media_assets.py`, `tests/test_build_defaults.py`): the catalogue is not in the payload by
default, is with the option, and the image command has no `--media-catalogue` by default. Saving on the v0.0.46
payload: 64,068,821 bytes. Not yet checked in a built image (builds are on hold).

## Prevention

The size split of each release image lists its largest files by kind; a payload file no runtime reads is a
finding ([PAYLOAD_SHARING.md](../PAYLOAD_SHARING.md) for the other repeats found the same way).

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
- [IMAGE-ONE-HDF-TARGET-36](IMAGE-ONE-HDF-TARGET-36.md): The game ships on two drive images and three world partitions; the project target is the whole game on one HDF
- [PI-IMAGE-WORK-FOLDER-65](PI-IMAGE-WORK-FOLDER-65.md): The Pi 4B drive image builder stops when its system half comes from the cache: the work folder is never made
- [PI-UPGRADE-PICKS-SNAPSHOT-OVER-RELEASE-77](PI-UPGRADE-PICKS-SNAPSHOT-OVER-RELEASE-77.md): With a snapshot and the release on the Raspberry Pi 4B drive, the start-up picks the snapshot, and the upgrade note does not fit the drive or warn about saves
- [ROOM-RESIDENT-MODELS-SIZE-48](ROOM-RESIDENT-MODELS-SIZE-48.md): The batch rooms' resident models take 1.66 GB in about 10,800 files, more than all the rooms themselves
- [WORLD-HDF-OVER-2GIB-32](WORLD-HDF-OVER-2GIB-32.md): The world hard disk image is 32,768 bytes over 2 GiB
- [WORLD-THIRD-PARTITION-32](WORLD-THIRD-PARTITION-32.md): The world image now needs a fourth partition (DW2); launchers were only used with three

<!-- END GENERATED CATEGORY -->
