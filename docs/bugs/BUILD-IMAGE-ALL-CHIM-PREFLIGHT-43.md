# BUILD-IMAGE-ALL-CHIM-PREFLIGHT-43: the first all-CHIM build stops in the image preflight

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 20 October 2026, in v0.0.46 |
| Last checked | 18 October 2026, in v0.0.43-dev3, a report (time not recorded) |
| Status reason | Fixed in v0.0.44; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By a build check, on 19 October 2026, time not recorded, in v0.0.43 |
| Closed | By someone not recorded, on 20 October 2026, time not recorded, in v0.0.46; the maintainer's approval not recorded; fixed |
| Where | tools/payload_preflight.py disk-layout check and tools/world_volumes.py partition_batches |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 18 October 2026, in v0.0.43-dev3 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.44 |
| Severity | high: blocks every all-CHIM image; the milestone build cannot be packaged until fixed |
| Family | Disk images, partitions and launchers (`disk-image-layout`) |
| CHIM | Builder ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | 2026_10_18_v0.0.43-dev3_full-batch5_ef7e464 |
| From commit | source ef7e464, engine ef7e464, CHIM world ef7e464 |
| CHIM engine version | CHIM 0.2.1, engine ef7e464, world format 0.7 |
| Platform or emulator | Docker build (Linux) |

<!-- END GENERATED FACTS -->

_Last updated with AmiWind v0.0.43-dev3 (18 October 2026)._

## Status: 18 October 2026

Fixed in the builder on 18 October 2026 (v0.0.43-dev3 line); the dev3 image step resumes from its failed run.
Found by the v0.0.43-dev3 build.

## Symptom

The first full build with every exterior cell on CHIM converted everything, then stopped at the start of the
image step: "disk-layout: Invalid or oversized boot payload". The message names neither a file nor a limit.

## Where

The payload preflight's disk-layout check (`tools/payload_preflight.py`) and the partition planner it calls
(`tools/world_volumes.py`, `partition_batches`).

## How it happened

The preflight plans the world partitions from the classic world maps that are already on disk. CHIM region frame
maps are written later in the same image step, so they are left out of the plan. As long as some cells were
classic, the plan had maps to work with. With every exterior cell on CHIM the list is empty, and the planner
refuses an empty list with the same message it uses for an oversized boot payload.

Cause confirmed on the dev3 run's own staged files: the region directory names 2,526 open-world maps; none of them
is on disk (every cell belongs to a CHIM region frame, 1,348 frame maps under their primary names, the rest are
alias rows of divided cells or omitted maps), so the planned map list was empty. The boot payload itself was
well inside its budget (336,282,253 bytes of 1,610,612,736). The real packing step (`world_volumes.pack`) runs
after the frame maps are written, so it would have found them; only the preflight refused.

## Why it was not caught

No test ran the preflight on a world with no classic maps left; that state first existed in this build.

## Reproduction

Run the image step of a build in which every exterior cell is on CHIM.

## Repair

- The preflight puts every CHIM region frame map the image step will write into its partition plan, under its
  open-world map name (`world_volumes.PlannedMap`), so the plan has the same maps as the packing step. A frame
  map's size is a recorded upper bound (1,024 bytes plus 512 per recipe sprite row; v0.0.43-dev2's 1,295 region
  frame maps measured 808 to 9,996 bytes). Their far terrain sidecars and recipe sprites go into the boot plan
  with their exact sizes from the CHIM world. A classic map an earlier stage still made for a CHIM cell is not
  counted: the frame map replaces it. Zero classic maps is a valid world.
- `partition_batches` refuses each case with its own message and numbers: no maps to partition (with the boot
  payload size), a boot payload over the budget (its bytes, the limit and the excess; the packing step adds the
  largest boot files), a single map over the budget (its name and bytes).
- The disk-layout result in `payload-preflight.json` now records the plan: each drive and partition with its
  size, start, file count, payload and largest file.

## Verification

The preflight on the v0.0.43-dev3 run's own staged files (read only): 12 checks, 0 errors, 19.8 s. Its plan:
one drive of 2,281,734,144 bytes; DH0 (boot) 512 MiB at 32 KiB, 336,282,253 bytes in 2,815 files, largest
37,434,738 bytes; DW0 128 MiB at 512 MiB + 32 KiB, the 1,348 frame maps (1,485,312 bytes planned, largest
20,992); DW1 (the CHIM world) 1.5 GiB at 640 MiB + 32 KiB, 1,261,414,804 bytes in 35,658 files, largest
4,454,864 bytes. Every partition is below 2 GiB and starts below 2 GiB, every file is far below 1 GiB, the
drive is below 4 GiB. Tests: `tests/test_all_chim_preflight.py` (an all-CHIM world passes and partitions;
planned maps partition exactly like files of the same size; each refusal names its unit). The resumed dev3
image step is the end check.

## Prevention

`tests/test_all_chim_preflight.py` keeps an all-CHIM world in the suite. Before a milestone build, the
preflight runs on a test world already in the milestone state.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

2026-10-20 audit: 91d3aef/0f8bbae merged; B45 image preflight passes with no classic world maps ('Image: payload preflight' 54 s, then image completes).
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
- [WORLD-THIRD-PARTITION-32](WORLD-THIRD-PARTITION-32.md): The world image now needs a fourth partition (DW2); launchers were only used with three

<!-- END GENERATED CATEGORY -->
