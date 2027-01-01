# Storage profiles and disk-backed preprocessing

_Last updated with AmiWind v0.0.79-dev2 (1 January 2027)._

<!-- contents start -->
## Contents

- [Compatibility profiles](#compatibility-profiles)
- [Current AGA image layout](#current-aga-image-layout)
  - [The boot volume seen from Workbench](#the-boot-volume-seen-from-workbench)
- [Drive size and IDE cylinders](#drive-size-and-ide-cylinders)
- [The image layout gate](#the-image-layout-gate)
- [Directory hash chains and disk buffers](#directory-hash-chains-and-disk-buffers)
  - [Why at least 160 buffers](#why-at-least-160-buffers)
  - [One disk command for one fill](#one-disk-command-for-one-fill)
  - [Single rows through the partition's buffers](#single-rows-through-the-partitions-buffers)
  - [Crowded folders in subfolders](#crowded-folders-in-subfolders)
- [How the partitions are written](#how-the-partitions-are-written)
- [Historical v0.0.25 single-HDF layout](#historical-v0025-single-hdf-layout)
- [Preferred future content placement](#preferred-future-content-placement)
  - [CPU, memory and loading costs](#cpu-memory-and-loading-costs)
- [Historical A500 image layout](#historical-a500-image-layout)
- [Capacity budget](#capacity-budget)
- [Proposed raw asset archive](#proposed-raw-asset-archive)
- [Profiling decisions](#profiling-decisions)

<!-- contents end -->

Disk capacity is a design resource. Bake sprite directions, animation frames,
scaled variants, surface colours and simplified geometry on the PC, then load
only the active working set. Bigger images are acceptable when measurements show
less runtime computation or fewer stalls. Extra bytes alone do not accelerate
rendering. Repeated disk reads can consume CPU time and compete with audio.

## Compatibility profiles

| Profile | Intended storage | Status and limits |
| --- | --- | --- |
| Current AGA emulator baseline | Simultaneously mounted RDB HDFs, DOS1 FFS, UAE controller, A1200 KS 3.1 | v0.0.27 private builds span two HDFs. Every device stays below 4 GiB and each filesystem partition below 2 GiB; generated configurations include all required disks. |
| Historical A500 checkpoint-004 | Three 32 MiB OFS partitions, UAE controller, KS 1.3 | Earlier 1 MiB A500 prototype; not the current AGA image |
| Physical A500 candidate | Named controller/driver plus a modest boot volume and asset files | Keep the entire addressed range below 4 GiB; choose smaller volumes where the actual controller requires them. Hardware not yet validated. |
| Large UAE candidate | RDB boot partition plus separate asset area, potentially 8/16/32 GiB | Proposal only. Requires tested driver/API support for every offset used, and documented emulator version/settings. |
| Expanded Amiga alternative | A1200 or accelerator/Fast RAM with a named storage stack | Separate target; never presented as stock A500 performance. |

The classic 32-bit byte-offset device path has a 4 GiB addressing boundary.
Keep offset + length inside that range. Staying below it is necessary for that
path, but is not sufficient to establish compatibility with arbitrary old
controllers, ROMs, filesystems, geometries or transfer restrictions.

A conservative FFS planning option is partitions below 2 GiB, within a device
below 4 GiB. These are upper planning bounds, not a promise that a KS 1.3 system
supports a 3.9 GiB disk. The current AGA image uses DOS1 FFS from its owned
Kickstart 3.1 ROM; the older A500 prototype used OFS. Filesystem and driver versions must be recorded
before choosing a larger physical-machine layout.

64-bit disk extensions require capability discovery and suitable device-side
support. TD64 and the NSD 64-bit command family are distinct interfaces; do not
send either blindly. The emulator's ability to hold a huge host file does not
by itself make that file accessible through every Amiga-side driver.

## Current AGA image layout

Since v0.0.79 the full game is one HDF with one partition, `DH0` (volume `AMIWIND`), of 1841 MiB with 100 MiB free for saves:
most files lie packed on it ([image size](IMAGE_SIZE.md#v0079-one-partition)). The builder refuses the image when the disk
would be larger than 1,999,872,000 bytes; its option for two partitions is in [build output](BUILD_OUTPUT.md). Until v0.0.78
the CHIM world had a partition of its own.

The paragraphs below are the history of the layouts before it.

Stable v0.0.27 private assembly uses two simultaneously mounted HDFs. The verified
build receipt supplies the complete drive list to both FS-UAE and WinUAE
configuration generation. Missing world disks stop configuration; this is not
disk swapping. Both final HDF filesystem readbacks passed. The complete static
heap gate covered 2,717 maps, but storage capacity does not add runtime heap or
certify target gameplay. See [release evidence](releases/notes/RELEASE-v0.0.27.md) and
[build output](BUILD_OUTPUT.md).

Keep each HDF below 4 GiB and each partition below 2 GiB. Measure the current
payload and allocated/free space separately; the earlier single-HDF sizes below
are historical measurements, not the size of a current v0.0.27 build.

### The boot volume seen from Workbench

The game starts by booting from the image's first partition (volume
`AMIWIND`), whose `S:startup-sequence` runs the boot check and the engine.
When someone boots their own Workbench with the AmiWind disk attached instead,
the volume carries a project icon named `AmiWind v<VERSION>` that starts the
game from Workbench (or, built with `--workbench-icon requester`, says to boot
from the disk). The engine binary itself has no icon. See
[Workbench icon](WORKBENCH_ICON.md).

## Drive size and IDE cylinders

An IDE port reads a drive's size as whole cylinders of 16 heads x 63 sectors
(1008 sectors, 516,096 bytes). Anything after the last whole cylinder is not
seen: a read there fails, and Kickstart shows the requester "has a read error
on disk block N" on the screen, which the game cannot show or answer.

What happened with v0.0.59-dev6 (3 November 2026): the drive file had 6,266,944
sectors, which IDE reads as 6217 cylinders (6,266,736 sectors). The last
partition, AW_WORLD0 (DW0), ends at sector 6,266,880, so its last 144 sectors
lay past what IDE sees. Khuul's files were stored there, and the teleport from
Ald'ruhn to Khuul stopped on that requester. It did not show earlier because the
UAE hard-file controller sees the whole file; the test sessions moved to the
emulated A1200 IDE port on 3 November. The dev5 image has the same layout and
stops the same way on IDE.

The fix: after rdbtool writes a drive, the builder pads it with zeros to whole
IDE cylinders (under 1008 sectors, under 0.5 MB per drive; nothing changes in
the game). The cylinder rule is one rule of the image layout gate (below), judged
at plan time on the padded size (the plan records it as `ide_bytes`) and again
on the written drive. See `IMAGE-IDE-CYLINDER-TAIL-59` in the bug register.

If you write an image to a CF card or an IDE drive, write the whole drive file
(its padded size) and keep the card or drive at least as large; never cut or
re-create the file at its unpadded length. The partition table (RDB) in the
image describes the partitions; the padding after the last partition is empty
and is only there so the drive's size is whole cylinders.

## The image layout gate

The image layout gate is one check that covers the whole image. It passes the
image or stops the build, naming every failing rule in one message
(`require_disk_layout` in `tools/world_volumes.py`, which the layout self-test
exercises). It runs on the plan of every drive before any partition is written,
and again on every drive as written (after the partition table is read back).
The rules:

| Rule | Limit |
| --- | --- |
| Format | The drive is an RDB; the partition table holds exactly the partitions the layout wrote (DOS1 FFS, the filesystem and every file read back first) |
| Partition size | Each partition below 2 GiB |
| Partition start | Each partition starts below 2 GiB of its drive (Kickstart 3.1 does not mount it otherwise) |
| File size | Each file below 1 GiB |
| Drive size | Each drive below 4 GiB, judged on the padded size |
| IDE cylinders | Each drive is whole cylinders of 16 heads x 63 sectors, and every partition ends inside the last whole cylinder |

The finished image is checked again where it is accepted or shipped: the master
builder's build result has an `ide-cylinders` step (`tools/ide_cylinders.py`), the
gate's boot smoke refuses a smoke image whose drive is not whole cylinders before
it boots, the Raspberry Pi image script and stick update refuse such a drive, and
the release guard checks the drives of the release image.

## Directory hash chains and disk buffers

The Fast File System finds a file by its name, one folder of the path at a time. Each folder block holds 72 hash
chains; a name belongs to one of them, and the file system reads the header block of every entry ahead of it in that
chain. The header blocks of one lookup add up over the path: for `id1/sound/fx/door.wav` they are the root block, then
the entries up to `id1`, `sound`, `fx` and `door.wav` in their chains.

The image writer adds every new entry at the head of its chain, so a chain lists its entries newest first. The image
step made every folder before any file, so a folder ended at the tail of its chain, behind the loose files of its
parent. On the v0.0.66-dev2 boot partition `id1/sound` was the 28th entry of 28 in its chain (the 20th of 20 in
v0.0.66-dev1), and no lookup of a sound outside the sound pool fitted the partition's buffers any more
(IMAGE-LOADS-SLOWER-66).

Each partition keeps a number of block buffers. When a lookup reads no more blocks than there are buffers, a second one of
the same name is served from memory, and the next file of the same folder finds the folder's own blocks there too; when
it reads more, every walk pushes out the blocks the next one starts with, and every block is read from the disk again.

The engine asks for a name once (since v0.0.79). Before, a model was looked up three times, because three loaders each
opened it to see whether it was theirs: the first read 124 bytes, the second 4, the third the model. Now the file closed
last stays open until the engine opens anything else, until a file is written, renamed or deleted, or until the frame
ends, whichever comes first; the same name asked again in between gets it back at its first byte. A file whose reading
failed is closed at once and never handed on. A file's length comes from its header block. Before, the engine went to the
end of the file for it, and the file system then reads one more block for every 36 KiB of the file: about 600 of them for
the 22 MB `id1/areas.awa`.

The image step now:

- relinks every chain of every partition it writes, busiest first: an entry with more files under it comes first (a
  file counts as one), and entries with as many keep the order they were written in. Only the chain links and their
  checksums change: no block moves and every file keeps its data (`tools/ffs_chains.py`, called by each partition
  writer, then read back);
- spreads the files of a crowded folder over subfolders ([below](#crowded-folders-in-subfolders));
- gives every partition the buffers its longest name lookup needs: that lookup plus 10, in steps of 10, at least 160
  and at most 500. The value is written in the partition table, read back with the drive and recorded in `build.json`
  (`disk_layout_plan`, each partition's `buffers` and `lookup_blocks`). [Why at least 160](#why-at-least-160-buffers).

Measured on the v0.0.66-dev4 boot partition (29,385 files), header blocks per lookup:

| Files | As written: median, longest | Busiest first: median, longest |
| --- | --- | --- |
| `id1/sound` outside the pool (370) | 34, 42 | 6, 14 |
| `id1/sound/pool` (7,086) | 81, 159 | 54, 132 |
| `id1/progs` (13,322) | 113, 169 | 20, 140 |
| `id1/maps` (3,865) | 58, 105 | 30, 77 |
| Every file | 73, 169 | 25, 140 |

As written, 3,613 of the 29,385 lookups fit 30 buffers; busiest first, 16,306 do, and all of them fit the 150 buffers
the partition gets. The relink changed 86 of the 4,559 chains (232 header blocks). The CHIM world partition (37,006
files) was already short, its longest lookup 30 header blocks, and got 40 buffers (160 since v0.0.79).

For an A/B build, the image step's environment selects the methods before: `AMIWIND_CHAIN_ORDER=as-written` keeps the
writer's chain order, `AMIWIND_PARTITION_BUFFERS=30` gives every partition 30 buffers, and `AMIWIND_FILE_FOLDERS=plain`
splits no folder. `tools/ffs_chains.py IMAGE --partition DH0` prints the lookup figures of a partition of a drive (read
only).

### Why at least 160 buffers

Name lookups are not the only use of the buffers. They also hold the list blocks of every file that is being read (a file
keeps the places of its blocks in lists, one block for every 36 KiB), and every sector that is read in part. A seek in a
large file walks its lists, so a list that was thrown out is read from the disk again. Once the crowded folders lay in
subfolders, the longest lookup read 19 header blocks and the rule for lookups alone gave 30 buffers. That was far too few:

| Buffers | Lines in the emulator's disk log, against 160 | Fast RAM |
| --- | --- | --- |
| 30 | 3.92 times | 16,800 bytes |
| 60 | 1.17 times | 33,600 bytes |
| 160 | 1 | 89,600 bytes |
| 320 | 0.98 times | 179,200 bytes |

Measured in the emulator with one engine on the v0.0.79-dev2 files: the game's start, Seyda Neen twice, Balmora, Vivec and
Balmora again. The Fast RAM is measured too, as the free memory at the same place of the same start with each number: a
buffer takes 560 bytes, of which 512 are the block it holds.

### One disk command for one fill

The engine reads a file through a buffer of 16 KiB, and a packed file's blocks start at any byte. The file system hands
whole sectors over in one disk command, but only to an even address. Filled from an odd place of the file, the buffer got its
whole sectors at odd addresses, and they came one at a time through the partition's buffers: 32 to 33 commands for one
fill, and the list blocks those buffers held were thrown out. From an even place inside a sector a fill took two commands or
three.

Since v0.0.79 a seek of a file that is only read goes to the start of the place's sector, the buffer is filled from there
and the reader moves on inside it: one seek, one read, one command, no memory (`AW_SeekStraight`,
`engine/aga/src/aw_spike.h`). A place that lies in the buffer already costs nothing at all; the console counts those as
kept when a scene is ready. What the engine sees of a seek (the place, the end of the file, errors, the bytes) is the C
library's own; the tests compare the two at every place from 0 to past the end of a file of odd length.
`aw_seek_same 0` in the console gives the C library's own seeks back.

The C library would do much the same by itself, but it first asks for the file's status, and its call for that answers without
filling anything in. Whether a seek kept the buffer, started at a whole kilobyte or started at the place itself hung on
what lay on the stack.

In the trace of the five loads above (split folders, 160 buffers) every fill from an odd place of a packed file was cut up
(577 of 577), while 1,191 of the 1,270 files read from their first sector on gave 16 KiB in one command. Replayed with
fills from a sector's start, the 75,464 commands from the first load on become about 37,900. That figure is a replay on a model of the partition's buffers, not a measurement.

### Single rows through the partition's buffers

The file of the compiled scripts also holds the tables of the actors, their items and the names, and the engine reads
single rows of it: a person's row, its items, an item's row, a name. They lie far from each other, so nearly every read
fills the stream's buffer again. With a buffer of 1 KiB each of those was a disk command, because whole sectors go past the
partition's buffers: in the trace of the five loads 16,892 reads for about 1,060 different kilobytes, a fifth of all
commands. Since v0.0.79 these two streams have 128 bytes (`ROW_BUFFER`, `engine/aga/src/aw_mwhost.c`). Less than a sector
is served from the partition's buffers, which keep the sectors that are asked for in turns. 128 bytes hold the longest row
(98 bytes) and all but 109 of the 25,712 strings of the v0.0.79-dev2 files.

Replayed on the trace (from the first load on, fills from a sector's start, a model of the 160 buffers; the trace names the
kilobyte of a row, the row itself is a stand-in):

| Buffer of the row streams | Calls into the file system | Disk commands for rows | All disk commands | Copied in the buffers |
| --- | --- | --- | --- | --- |
| 1,024 bytes, past the buffers (before) | 34,210 | 17,726 | 37,860 | none |
| 512 bytes from a sector's start | 35,040 | 2,971 | 23,946 | 9.0 MB |
| 256 bytes from the row | 33,596 | 3,776 | 24,902 | 4.1 MB |
| 128 bytes from the row | 33,704 | 3,163 | 24,163 | 2.1 MB |
| 64 bytes from the row | 41,531 | 3,044 | 24,026 | 1.5 MB |

The calls are what a fast disk would notice, and they stay the same. 512 bytes would go through the partition's buffers only
from an odd address in memory.

With both changes the replay gives about 24,200 commands from the first load on, and about 27,900 with the game's start,
against the 80,830 measured before them. What a command costs depends on the machine: in the emulator the engine's own
count of its disk wait fits 0.13 ms a command and 0.125 ms a sector (a fit over eight stretches of two runs, each within
11 %). On a real machine it has not been measured.

### Crowded folders in subfolders

Relinking a chain does not make it shorter: with 7,986 files in `id1/progs` a chain holds about 110 entries, and a name
that is not there costs all of them. Since v0.0.79 the image step writes the files that lie directly in a crowded folder
one level down, into 72 subfolders, one for each hash chain of the folder (`tools/disk_folders.py`):
`id1/progs/guar.mdl` is written as `id1/progs/ad/guar.mdl`. The two letters come from the file's name alone (FNV-1a of
the name in upper case, its upper 16 bits modulo 72).

- A folder is split when more than 200 files lie directly in it, and only if the engine opens its files through its
  search path alone: models, maps, sounds, room stores, items, scenery, and the loose files `doors-*` and `harvest-*`.
  Saves, music, recordings, the debug scripts and the configuration files are never split.
- The image carries the list of the split folders, `id1/file-folders.txt`. The engine reads it at its start and looks for
  a file of such a folder in its subfolder first, then at its plain path. It says so on the console:
  `File folders: 13 crowded folders in subfolders`.
- Only the boot partition is split. In the optional layout with more partitions, the others keep plain folders, and
  their files are found at the plain path.
- The data of the files lies on the disk in the same order as before. The staged folder, the receipts and the size
  reports keep the plain paths.

Header blocks per lookup, from the writer run on the names of the v0.0.79-dev2 image (99,541 files, all written empty,
so this counts names and chains, not loading time):

| | Plain folders | In subfolders |
| --- | --- | --- |
| Every file: average, longest | 18.1, 143 | 6.7, 19 |
| `id1/progs`: average | 59.6 | 5.9 |
| `id1/sound/pool`: average | 54.1 | 6.7 |
| `id1/maps`: average | 51.7 | 5.7 |
| Lookups that fit 30 buffers | 83,153 | all |
| Folders | 2,991 | 3,847 (428 KiB more) |

In the game, on the same files, engine and 160 buffers (five loads in the emulator, counted from its disk log):

| | Plain folders | In subfolders |
| --- | --- | --- |
| Disk commands | 170,316 | 80,830 |
| of them header blocks of files | 84,689 | 3,387 |
| of them list blocks | 19,534 | 9,154 |
| of them the files' data | 60,599 | 62,425 |
| Read from the disk | 173.7 MB | 129.3 MB |
| Loading time of the five loads | 57.5 s | 35.5 s |

An engine of v0.0.79 or later runs an image of an earlier version as before: without the list every file is at its plain
path. An engine of an earlier version does not find the split files of a newer image, so that combination does not work.

To replace a game file on the disk yourself, put yours where `tools/disk_folders.py id1/file-folders.txt NAME` says,
because the copy in the subfolder is found before one at the plain path; a file in the folder of a modification (`-game`)
still wins over both.

## How the partitions are written

The image step writes its partitions at the same time, one worker each: the boot partition (DH0), the CHIM world
volume and any volume of open-world maps (`tools/world_volumes.py` `write_layout`). Each partition is written by
`tools/ffs_write.py`.

Until v0.0.66-dev11 every partition was one xdftool command queue (create, format, every folder, every file), cut into
batches of about 1,700 files to stay below the system's argument limit. xdftool finds the folder of each file it writes
by comparing the path with the entries of every folder on the way, one at a time, and each batch opens the image
again, so a folder's entries come back in the order of its hash table. Every file paid a scan of its folder and of the
folders above it, and that cost grows with the square of a folder's entries. On the v0.0.66-dev11 boot partition
(29,385 files; 7,757 entries directly in `id1/progs`, 7,086 in `id1/sound/pool`, 3,865 in `id1/maps`) the queue made
223 million name comparisons, 26 % more than on the v0.0.66-dev1 one (176.9 million, 26,532 files): a profile put 91 %
of the write in those scans. The boot partition took 86 to 109 s to write in every build from v0.0.66-dev2 on
(66 to 82 s before), and the dev11 build failed its performance guard on it (BUILD-IMAGE-LAYOUT-WRITE-SLOWER-66).

Now xdftool still creates and formats each partition (and installs the boot block), and the builder makes every
folder and file in the same order through the same file system code, in one pass, each in the folder object it goes
into, so nothing is looked up by name. The same code allocates the same blocks in the same order: the partition is
the one the queue wrote. Written both ways with the clock held still (every write dates its blocks with the moment it
runs), the v0.0.66-dev11 boot partition had the same SHA-256 (`tests/test_ffs_write.py` checks the same on small trees,
with many batches, a partition whose allocation wraps past its end, and files that need extension blocks). A file's
data is written after its blocks are allocated, one write per run of consecutive blocks.

Measured on the v0.0.66-dev11 payload (16 November 2026), one partition at a time:

| Partition | The queue | Written directly |
| --- | --- | --- |
| DH0, 29,385 files, 2,019 MiB, with the chain relink and the check | 115.5 s (file writes 114.4 s) | 16.8 s (format 0.4 s, folders and files 9.8 s on one core, file data 4.9 s) |
| The CHIM world volume, 35,658 files, 1,408 MiB (without the 1,348 frame maps the image step adds), with the relink, the readback of every file and the layout gate | 41.8 s (write 27.8 s) | 22.1 s (write 8.0 s) |

The file data is written on one thread: on four threads it took 8.2 s and on eight 13.0 s, against 4.9 s on one,
since every write goes into the same image file. The allocation itself is one pass in write order, because the order
decides where every block goes.

For an A/B build, `AMIWIND_PARTITION_WRITER=xdftool` in the image step's environment writes every partition with the
queue, the method before.

A partition whose contents, size, volume name and writer are those of a partition an earlier build wrote is not
written again: it is copied from the partition cache with its SHA-256 checked (`tools/partition_cache.py`; see
[Build cache](BUILD_CACHE.md#hierarchical-output-hashes)). Between the v0.0.66-dev9, dev10 and dev11 builds the CHIM
world volume's 35,658 files were the same; of the boot partition's 29,385 files, 3 and then 4 changed (the engine
binaries, then also the game settings) and the two version-named icon files took the new version's name. Measured on the v0.0.66-dev11 inputs, a CHIM world volume
taken from the cache took 4.5 s against 29.6 s written and stored, and a boot partition 6.8 s against 13.9 s. Not yet
measured on a build of v0.0.66-dev12.

## Historical v0.0.25 single-HDF layout

The v0.0.25-rc1 HDF was **3,489,693,696 bytes**: two **1,664 MiB**
partitions plus a 32 KiB RDB cylinder. The payload is 2,711,140,228 bytes, with
364,228,608 bytes free on AMIWIND and 368,716,288 on AW_WORLD0. All 10,622 files
were independently read back and hashed. The refined shoreline data still fits
below the same 2 GiB partition and 4 GiB device planning bounds.

The historical v0.0.25-dev1 HDF is 3,221,258,240 bytes: two 1,536 MiB partitions plus
a 32 KiB RDB cylinder. Its payload is 2,599,581,307 bytes; independent readback
covers all 10,621 files. Native loading from the highest used disk range passed.

That island-terrain build used one RDB HDF with two FFS partitions, each below
2 GiB and the complete device below 4 GiB. The boot/save partition also carries
some terrain; the second carries the rest. The packer balances actual payload
bytes before adding filesystem/free-space allowance. There is no artificial
1 GiB cap on either partition.

Original installation size cannot determine the converted budget: overlapping
BSPs duplicate geometry, visibility and collision. The v0.0.25-dev1 lossless pass
removes 382,833,220 bytes of repeated lighting/visibility data, taking terrain from
2,220,222,432 to 1,837,389,212 bytes. The existing town/gallery/audio payload adds
about 762 MB. Both costs are measured, not inferred from the original BSA size.
See [terrain storage details](WORLD_TERRAIN.md).

Verify every file from both partitions after packing and record the actual free
space and highest used device offset. Native reads beyond the first 2 GiB are a
separate gate from ordinary host readback.

## Preferred future content placement

The maintainer's preference is to keep the main Morrowind game together on partition
1 if the measured, deduplicated payload fits. If two larger partitions are
eventually needed, use the following order of priority:

| Partition | Preferred contents |
| --- | --- |
| 1: main game and boot/save volume | Base-game exterior terrain, detailed towns, frequently visited interiors, shared resources, regularly used audio, executable, configuration and saves. |
| 2: additional content | Future Bloodmoon and Tribunal conversions, videos and other infrequently accessed assets. Move selected base-game interiors here only if capacity requires it. |

Interiors are not automatically infrequent: guilds, shops and quest hubs can be
visited repeatedly. Keep those with the main game where possible. Keep expansion
assets together because they become frequently accessed while that expansion is
being played. Store shared assets once, with explicit ownership/routing, rather
than duplicating them on both volumes. Videos still need adequate read throughput
and buffering during playback even if they are opened rarely.

This is a preferred future packing policy, not the current implementation.
For the historical v0.0.25-rc1 measurement, there were no expansion conversions;
its base-game terrain alone was
split across both volumes by measured payload size. Its combined 2,711,140,228-byte
payload cannot fit on one partition below 2 GiB. Reaching the preferred layout
therefore requires further measured reductions or selective base-game overflow.
Do not relabel the present terrain volume as an expansion partition.

Keep each partition **below 2 GiB** and the entire device **below 4 GiB**, including
RDB/alignment space. Two partitions of exactly 2 GiB plus an RDB would exceed
the classic device boundary. Budget filesystem overhead and useful free space
inside each partition as well; capacity is not all available to asset bytes.

Every partition must also **start below 2 GiB** of its device: Kickstart 3.1
(measured in FS-UAE 3.1.66) does not mount a partition whose first byte lies at
or beyond 2 GiB ("Not a DOS disk"), although partitions may end beyond it. The
image step orders each drive so every partition starts below 2 GiB (largest
partition last when needed) and refuses a written drive that breaks the rule
(BUILD-WORLD-PARTITION-MOUNT-33).

### CPU, memory and loading costs

Two partitions in one HDF share the same backing device. Partition 2 has no
inherent speed advantage, and selecting it does not require loading or swapping
an entire partition into RAM. Our plain Kickstart 3.1 baseline has no automatic
virtual-memory paging. Scene replacement is explicit engine loading and occurs
on either volume; it is distinct from operating-system swapping.

The additional filesystem handler and its buffers do consume memory, and file
lookup/read processing consumes CPU time. Buffer memory depends on filesystem
and configuration, so account for it in the existing RAM budget. There is no
measured zero-overhead claim. In the current `COM_FindFile` implementation,
`AW_WORLD0:id1` is appended after the primary search paths: a file on partition
2 incurs failed earlier lookups before it is opened there. Subsequent reads use
that open handle; they do not search both volumes for every byte or frame.

Future content packing should pair an asset-to-volume index with direct routing
so second-volume assets avoid unnecessary failed lookups. This routing is not
implemented yet. Group assets used together and measure actual read patterns;
the partition number alone is not a performance optimization. On a physical
rotating disk, placement can also affect seek distance; one emulated HDF does
not provide two independent storage channels.

Before claiming a performance benefit, compare identical assets and routes with
the same ROM, CPU, RAM and filesystem-buffer settings. Record cold/warm load
times, failed lookups, read bytes, CPU/frame stalls, free memory and audio refill
failures. The current high-offset native test proves correct access to partition
2, not a speed advantage or a comparative performance result.

## Historical A500 image layout

The checkpoint-004 image is 100,696,064 bytes (96 MiB plus one 32 KiB RDB
cylinder). `MWBOOT:` contains the executable/startup file and the first music
files; `MWMUSIC1:` and `MWMUSIC2:` contain the rest. A conservative sequential
packer leaves spare space within each 32 MiB OFS partition. Volume-qualified
paths make the playlist independent of the shell's current directory.

A single 64 MiB OFS image read successfully in checkpoint-003, but a later native
write test produced a volume-not-validated requester. The smaller RDB partitions
were introduced to avoid that observed case; its precise root cause has not
been established. The current boot partition has passed native file creation,
write and host readback under the recorded KS 1.3 setup. This does not validate
all controllers or every possible filesystem operation. Allow filesystem buffers
to flush before stopping an emulator; the test harness waits at least ten seconds.

## Capacity budget

The maintainer's roughly 1.2 GB original installation fits inside a 2 GiB planning
budget. This is not a requirement to carry all original files onto the Amiga.
Converted sprite directions, animations and scale variants can exceed the source
size; streamable PCM can also be larger than MP3. Budget the converted runtime
set and its index/cache metadata, rather than inferring capacity from BSA size.
The complete base Music conversion currently occupies about 56 MB.

## Proposed raw asset archive

A future RDB image could contain a small boot/save filesystem partition and a
separate, explicitly reserved read-only raw asset partition. A PC-built index
would map asset IDs to aligned extents, lengths, formats and checksums. This
could avoid repeated filesystem block processing and improve batching.

The runtime must query the configured device/unit, enforce archive and device
bounds, and use only supported commands. Raw access does not bypass 32-bit
offsets. Never append unreserved data to filesystem free space or overlap the
boot/save partition. A single indexed archive inside the filesystem is the
simpler comparison implementation before adding raw device support.

This layout is not implemented. There is no reason to allocate multi-gigabyte
images until baked assets or a controlled throughput experiment require them.

## Profiling decisions

Compare identical routes, audio, ROM and CPU/memory settings. Record read sizes,
read-latency distribution, rendering/frame intervals, starvation count, bytes
read and memory use. Distinguish emulated driver/CPU cost from physical disk
latency. Test file boundaries, track changes, missing/truncated data and escape
while I/O is pending. Prefer the measured winner, not the largest image.

Audio has refill priority. Cache nearby world chunks and likely sprite variants;
prepare them before the camera can expose them. Fog bounds rendering demand but
does not remove the need for surrounding data or cover arbitrary storage stalls.

References: [AmigaOS 64-bit disk standard](https://wiki.amigaos.net/wiki/TrackDisk64_Standard),
[Cloanto on host filesystems and hardfiles](https://www.amigaforever.com/kb/13-156),
[AmigaDOS filesystem buffers](https://developer.amigaos3.net/autodocs/dos.library/AddBuffers.html),
and [Exec memory allocation](https://wiki.amigaos.net/wiki/Exec_Memory_Allocation)
(its pre-4.0 comparison applies to our baseline; its OS4 paging APIs do not).
