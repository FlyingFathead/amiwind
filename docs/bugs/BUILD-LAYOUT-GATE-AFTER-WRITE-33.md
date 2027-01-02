# BUILD-LAYOUT-GATE-AFTER-WRITE-33: The disk-layout gate ran only after the partitions and drives were written, and not on the dry-run image

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 17 October 2026, in v0.0.42-dev1 |
| Last checked | 9 October 2026, in v0.0.33-dev, a report (time not recorded) |
| Status reason | Fixed in v0.0.33; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By the developer, on 9 October 2026, time not recorded, in v0.0.33 |
| Closed | By someone not recorded, on 17 October 2026, time not recorded, in v0.0.42-dev1; the maintainer's approval not recorded; fixed |
| Where | image step partition and drive writers; the asset-free dry-run image |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 9 October 2026, in v0.0.33-dev |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.33 |
| Severity | low: Every over-limit layout was still refused, but only after its partitions and drives were written (up to 4 GiB each); the dry-run image was not measured at all. |
| Family | Disk images, partitions and launchers (`disk-image-layout`) |
| Playtest version | none: found in source (development branch, tests or gates), not in a playtest build |
| From commit | source and engine c4e14ab |
| CHIM engine version | none: legacy engine |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-09: reported in v0.0.33-dev
- 2026-10-09: BUILD-LAYOUT-GATE-AFTER-WRITE-33: BUILD-LAYOUT-GATE-AFTER-WRITE-33: the disk-layout gate measured each drive only after it was written, so an over-limit layout was refused after up to 4 GiB of images, and a world map between 1 GiB and 1.5 ...

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.43-dev3 (18 October 2026)._

## Status: 9 October 2026

Open, repair ready on branch `v0.0.33-layout-selftest`.

## Symptom

None in a build so far: every layout over an Amiga limit was refused. The cost was in when and where:
the disk-layout gate of
[BUILD-WORLD-PARTITION-MOUNT-33](BUILD-WORLD-PARTITION-MOUNT-33.md) measured each drive only after it
was written and read back, so a layout over a limit was refused after up to 4 GiB of partition and
drive images had been written. The asset-free `--dry-run` boot-notice image was not measured at all.

## Where

`tools/world_volumes.py` (world partition writer, drive grouping), the drive loop of the image step in
`tools/build_aga.py`, and `tools/build_dry_run.py`.

## How it happened

The gate was added to the drive loop after `rdbtool` and the readback, the only place where the
written partition table could be read. Nothing measured the layout before that, although every size
and offset is known in advance: a partition's size follows from its payload (`partition_mib`), and
`rdbtool` places partitions back to back after one 32 KiB cylinder. One gap went further than cost:
the world map batcher admits a single map up to its 1.5 GiB partition budget, so a map between 1 GiB
(the file limit) and 1.5 GiB was copied into a partition before the gate refused it. The dry-run image
is written by its own short script, which the change did not touch.

## Why it was not caught

The gate's unit tests call `require_disk_layout` with hand-made receipts; no test sent an over-limit
payload through the packing code, and no test covered the dry-run receipt.

## Reproduction

Before the repair: a world map of 1.2 GiB passes `partition_batches` and is written into a partition
by `xdftool`; the build stops only at the gate after the drive is assembled and read back.

## Repair

- The gate runs on the plan first. `write_partitions` gates every planned world partition (size and
  files) before the first `xdftool` call; the image step plans every drive (`plan_drives`: the boot
  partition, `hardfile_groups`, offsets as `rdbtool` writes them) and gates that plan before the boot
  partition or any drive is written. The drive loop moved into `assemble_drives`, which still gates
  every drive as written and stops when a written partition differs in size from its plan. Partition
  sizes come from one function (`partition_mib`) for the plan and both writers.
- The dry-run image is read back with `verify_combined` after `rdbtool`, gated with
  `require_mountable` and `require_disk_layout`, and `dry-run-build.json` records `disk_layout`.
- `tools/build.py --layout-selftest` (`tools/layout_selftest.py`) sends sparse dummy payloads through
  the same functions and expects refusals for a 2.5 GB file, a 2048 MiB partition, a partition
  starting past 2 GiB and a drive over 4 GiB, a pass for a layout just under every limit, and a tiny
  payload written end to end. The dummies are always removed (also on failure and Ctrl-C).

## Verification

`tests/test_layout_selftest.py`: every case refused with its message, the largest legal layout passes
with the expected offsets, a refused plan never reaches a writer, the packer's own grouping keeps the
forced layouts legal, the writer refuses a 1.2 GiB map before writing, nothing is left behind when a
case raises (including KeyboardInterrupt), the run takes seconds and the dummies occupy almost no disk,
the end-to-end case writes and gates a real drive, and the dry-run image is read back, gated and
refused over a (lowered) limit. The full gate runs the suite.

## Prevention

The self-test is part of the test suite, so the gate is proven end to end in every gate run and in CI.
A new image writer gets its layout from `plan_drives` and `assemble_drives` instead of its own loop.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Fixed in v0.0.33 (59557e2): the layout gate runs on the plan before any write and on the dry-run image; build.py --layout-selftest; tests/test_layout_selftest.py.
<!-- END GENERATED ACCOUNT -->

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
- [WORLD-THIRD-PARTITION-32](WORLD-THIRD-PARTITION-32.md): The world image now needs a fourth partition (DW2); launchers were only used with three

<!-- END GENERATED CATEGORY -->
