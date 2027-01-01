# Running AmiWind on real Amiga hardware

_Last updated with AmiWind v0.0.78 (31 December 2026)._

<!-- contents start -->
## Contents

- [Contents](#contents-1)
- [Which machines AmiWind aims at](#which-machines-amiwind-aims-at)
- [What the game needs](#what-the-game-needs)
- [Why 32 MB of Fast RAM](#why-32-mb-of-fast-ram)
- [Before you start: 68060 and Kickstart 3.1](#before-you-start-68060-and-kickstart-31)
- [First measure, then play](#first-measure-then-play)
- [More Fast RAM: the memory settings that exist today](#more-fast-ram-the-memory-settings-that-exist-today)
  - [Extra RAM is used automatically](#extra-ram-is-used-automatically)
  - [The settings](#the-settings)
  - [Start arguments](#start-arguments)
- [Disk buffers and RAM disks](#disk-buffers-and-ram-disks)
- [A cache test plan](#a-cache-test-plan)
- [Compatibility roadmap](#compatibility-roadmap)
- [Not yet: non-blocking disk reads](#not-yet-non-blocking-disk-reads)
- [Raspberry Pi with Amiberry](#raspberry-pi-with-amiberry)
- [PiStorm](#pistorm)
  - [What the Pi 4 result suggests](#what-the-pi-4-result-suggests)
  - [What it does not say](#what-it-does-not-say)
  - [On paper](#on-paper)
  - [The PiStorm project's own DoomAttack figures](#the-pistorm-projects-own-doomattack-figures)
  - [What the published PiStorm numbers mean](#what-the-published-pistorm-numbers-mean)
  - [Our number to compare with](#our-number-to-compare-with)
  - [The Pi 4B boot stick as a reference: measured](#the-pi-4b-boot-stick-as-a-reference-measured)
- [What to send back](#what-to-send-back)

<!-- contents end -->

> **Where AmiWind stands on speed.** AmiWind currently targets a 68040 with FPU run with a JIT: the setup of the
> development emulators, of a Raspberry Pi 4B running Amiberry, and of PiStorm-class accelerators. On a Raspberry Pi 4B
> with Amiberry it plays at about 10 to 50 frames a second depending on the scene (AmiWind v0.0.56-dev1, 29 October
> 2026). Open places and plain walls are fast; the heaviest places, such as the prison ship's hold, Seyda Neen and the
> Dwemer ruins, still dip. Making them cheaper is the current engine work
> ([roadmap](ROADMAP.md#the-road-to-a-feature-complete-game),
> [PRISON-SHIP-RENDER-COST-56](bugs/PRISON-SHIP-RENDER-COST-56.md)); an RTG display path may follow later
> ([Warp3D research](ROADMAP.md#research-hardware-3d-through-warp3d-v0050-study-24-october-2026)). No run on a
> PiStorm itself has been reported. The real-Amiga figures below (classic 68060 boards at 80 to 100 MHz, under 1 frame
> a second, earlier builds from October 2026) are the floor check that the game starts, loads the world and fits in
> memory. They are not the target.

AmiWind is developed in emulators (FS-UAE: A1200, AGA, 68040 with FPU, 2 MiB Chip and 32 MiB Fast RAM,
JIT; 16 MiB before 21 October 2026, 128 MiB until 23 October 2026). The first figure from a real Amiga came from a tester in October 2026: an earlier build on an A4000 with a
68060 at 100 MHz ran at about 0.2 frames per second, about 0.1 above the same tester's emulator runs. The second,
on 23 October 2026, came from another tester who built the game from the public repository (the build took a large
desktop PC and a night) and ran it on an **A3000 with a 68060 at 80 MHz through RTG**, with RTG changes the tester
made to their own build (the shipped build has not been run on RTG yet): the menus were quick and the music played,
and a short timedemo with settings the tester also changed gave about 0.6 to 0.7 frames per second; a clean retest is
planned. Both figures are from earlier builds and from the floor-check class of machine; at those rates neither is
playable, and making the frame cheaper is the main engine work now ([AmiWind on the 68060](68060.md)). An
RTG screen does not draw the 3D for the CPU: the drawing stays on the 68k either way. Handing it to a 3D graphics card
through Warp3D is a research item ([roadmap](ROADMAP.md#research-hardware-3d-through-warp3d-v0050-study-24-october-2026)). More real
measurements, with the details listed under [what to send back](#what-to-send-back), are what turn emulator figures
into predictions for real machines. If you have one, this page lists what the game needs, what to run first, and
which settings use more memory. Measurements from real machines are very welcome: see
[how to report](#what-to-send-back).

## Contents

- [Which machines AmiWind aims at](#which-machines-amiwind-aims-at)
- [What the game needs](#what-the-game-needs)
- [Why 32 MB of Fast RAM](#why-32-mb-of-fast-ram)
- [Before you start: 68060 and Kickstart 3.1](#before-you-start-68060-and-kickstart-31)
- [First measure, then play](#first-measure-then-play)
- [More Fast RAM: the memory settings that exist today](#more-fast-ram-the-memory-settings-that-exist-today)
- [Disk buffers and RAM disks](#disk-buffers-and-ram-disks)
- [A cache test plan](#a-cache-test-plan)
- [Compatibility roadmap](#compatibility-roadmap)
- [Not yet: non-blocking disk reads](#not-yet-non-blocking-disk-reads)
- [Raspberry Pi with Amiberry](#raspberry-pi-with-amiberry)
- [PiStorm](#pistorm)
- [What to send back](#what-to-send-back)

## Which machines AmiWind aims at

The 68k Amiga lives on in new accelerators and machines: FPGA cores (the Vampire's Apollo 68080), a Raspberry Pi
in the CPU socket running a 68k JIT ([PiStorm](#pistorm)), and complete new machines built around an emulator,
such as the THEA1200 (an A1200 replica). AmiWind [runs on a real THEA1200](THEA1200.md) since 1 January 2027, at about one to
two frames a second in the opening. These are where AmiWind is meant to be played, and the
development emulators already run 68k code at that kind of speed. They also run on original Amigas fitted with a
modern accelerator, and most of them offer an RTG screen as the normal display.

A classic 68060 at 80 to 100 MHz is the floor: the check that the game starts, loads the world and stays within its
memory. It is not the goal for frame rate. The first figures from real machines are all from classic 68060 boards
(below), so a first figure from any of the modern machines is the most wanted report.

## What the game needs

- An AGA Amiga (A1200, A4000 or an AGA-compatible setup).
- A 68040 or 68060 **with an FPU** (EC and LC versions of the CPU have none).
- Kickstart 3.1 or later.
- 2 MiB Chip RAM and **32 MiB of Fast RAM, the safe minimum** for now, which should be enough for the entire
  game. More Fast RAM is used automatically ([below](#extra-ram-is-used-automatically)). 16 MiB still starts:
  the start-up check shows the Fast RAM row as `[!] WARN` and the note below, counts down ten seconds (ENTER
  starts at once) and goes on by itself, and the game loads more often ([why 32 MB](#why-32-mb-of-fast-ram)).
- A disk or card for the game's drive images. Kickstart 3.1 limits: every partition under 2 GiB, and every
  partition must **start** within the first 2 GiB of its drive.
- The game itself is built from your own copy of Morrowind with the builder ([build setup](../README.md));
  no game data is distributed.

## Why 32 MB of Fast RAM

Decided for the project on 23 October 2026, from measurements of 22 and 23 October 2026 with every outdoor NPC and
creature placed (781 actors in the 336 CHIM region frames):

- **Outdoors:** the 16 MB baseline leaves the game about 2.1 MB of model cache. 14 region frames need more than
  that; the worst, `rcp2_m7`, needs 2.0 MB more. Actor models per frame are 624 KB at the median and 4.13 MB at
  most. With more RAM (measured with a 24 MiB game heap, about 15.7 MB of cache) every frame fits.
- **Interiors** share CHIM's room store: the largest Balmora room set is 4.10 MB against a 7.03 MB room zone.
- **On 16 MB** the engine evicts models and loads them again: slower, not a crash.

With less than 32 MB the start-up check shows, for example,

    Fast RAM:             16 MB (32 MB needed)       [!] WARN

and under the checklist's closing line:

    -----------------------------------------------------
    NOTE: AmiWind has grown since v0.0.48: 32 MB of Fast RAM is now
    the minimum. Only 16 MB Fast RAM found, hence the game will
    start but may load more often.
    Press ENTER to continue anyway.
    Starting in 10 s...

The countdown never blocks the start: after ten seconds, or at once with ENTER, it reads `Starting now.` and the
game starts as usual. It repeats the note (without the countdown) on the console and on the startup logo. With
32 MB or more none of this is shown: the row reads `[x] OK` and the usual five-second countdown follows. Tracked as
[RAM-REQUIREMENT-32MB-48](bugs/RAM-REQUIREMENT-32MB-48.md).

## Before you start: 68060 and Kickstart 3.1

On a 68060 with Kickstart 3.1, the game needs your own copy of `68060.library`, which it loads at boot (AmiWind
never ships it; see [FPU support library](FPU_SUPPORT_LIBRARY.md)). Without it the start-up check stops at the FPU
line: [BOOT-68060-FPU-FAIL-32](bugs/BOOT-68060-FPU-FAIL-32.md) (open).

From v0.0.42 the game disk has two engines and starts `AmiWind060` on a 68060 (the boot console says which). The
68040 engine makes a 68060 emulate 73,000 to 424,000 instructions per frame at the benchmark places (measured on
an emulated 68060; what that costs on a real one is estimated at up to about 40 % of a 5 s frame), the 68060 engine
about 3: [trapped instructions per frame](68060.md#trapped-instructions-per-frame). 68060 owners, please report
the build, `dbg fps`, the `dbg rcount` lines at the benchmark cameras, and whether `68060.library` and `SetPatch`
are installed; a file `S:AmiWind-68040` starts the 68040 engine instead, to compare both.

## First measure, then play

`awbench` measures the machine without any game data: CPU and FPU speed, Chip and Fast RAM throughput, disk
transfers and the CPU time left while the disk reads. Running it first gives useful numbers even if the game does
not start ([hardware benchmark](HARDWARE-BENCHMARK.md)). It is not on the drive image yet: every build makes it, in
the build run's `engine/awbench` ([getting the program](HARDWARE-BENCHMARK.md#getting-the-program)); copy it to the
Amiga, for example to `RAM:`.

In the game, open the console with F10 or the backquote key. `dbg fps on` shows the frame rate on screen. For a
number another machine can be compared with, record a short walk once and play it back
([timedemo](HARDWARE-BENCHMARK.md#timedemo)):

1. `record bench balmora-chim`: the map starts again and everything from here is recorded; walk and look around
   for a moment.
2. `stop` ends the recording (`bench.dem` in the game's `id1` folder).
3. `timedemo bench` plays it back as fast as the machine can draw it, prints the frames per second and the
   renderer counters, and appends a line to `saves/timedemo-results.txt`.

Send that file with the settings you had on and where you recorded.

**The standard test (v0.0.53): `aw bench halloween`.** In an image with the Halloween scene's cast (every full-world
build from v0.0.54 on, and `--miniwind-halloween`; [HALLOWEEN.md](HALLOWEEN.md)), stand where the Halloween build
starts you (in a full image: open, level ground, the same place on every machine you compare) and type
`aw bench halloween` (or `aw bench halloween skeletons` for the lighter cast; `aw halloweenbench` and
`dbg halloween bench` are the same command). The scene plays 600 frames with its
clock stepping a tenth of a second each frame, the same camera path and the same dance every time, so every machine
draws exactly the same frames; at the end the console shows one line to copy, for example:

```
HALLOWEEN BENCH dagoth: avg 12.3 fps, min 7.9, 1% low 8.4, 600 frames, 48.8 s, Fast RAM 128 MB, CPU 68060, AmiWind v0.0.53 ...
```

The average is the frames over their time, the minimum is the slowest frame, the 1 % low is the slowest 1 % of the
frames taken together. From v0.0.62 two more lines follow it, the same figures measured apart: `drawing` over the
frames that waited on nothing from the disk (the frame rate to compare), and `disk` with the frames that did wait,
their wait in all and the worst one; the last line names the result file the run saved on the game disk,
`bench/halloween-<build>-<nnn>.txt` in the game folder (`id1`), with every frame's time and disk wait
([the result file](HALLOWEEN.md#the-result-file-and-the-figures-measured-apart)). Send that file, or the lines, with
the machine (accelerator, its clock) and the screen mode. A standard demo that every image ships, run by
one command, is planned for v0.0.49 ([roadmap](ROADMAP.md#one-standard-timedemo-for-real-amigas-v0049)). `dbg rcount`
(what each frame draws) and `dbg logs live on` (writes frame stalls, cell load times and a walk profile to log
files) give the numbers that matter most ([console commands](AMIWIND_CONSOLE_COMMANDS.md)).

## More Fast RAM: the memory settings that exist today

### Extra RAM is used automatically

At every start the game measures the free Fast RAM. What is free beyond a margin left to the system (2 MiB plus
an eighth of all Fast RAM) becomes CHIM's cache: shared models, textures and streamed pieces of the world stay in
memory, pieces you walk away from stay there too, and the world is fetched further ahead in the direction you
travel (two chunks ahead from 8 MiB of cache, three from 32 MiB). There is no upper limit other than the machine:
Fast RAM spread over several boards (accelerator RAM and a Zorro III card) is taken as several banks, largest
first, each under 2 GiB, so 2 GiB and more works too.

- **16 MiB of Fast RAM (the least that starts) takes nothing:** with the 11 MiB game heap only about 1 MiB is
  free, under the margin, so the game plays exactly as without this feature. The first cache bank needs at least
  4 MiB beyond the margin (32 MiB of Fast RAM gets a bank of about 5 MiB, measured below). Until v0.0.51 it
  needed 8 MiB, and a 32 MiB machine whose free memory fell by 1 MiB got no bank at all.
- **Measured on the v0.0.72-dev4 image** (A1200, AGA, 68040 with FPU, 2 MiB Chip; the start-up line and the
  free Fast RAM after the first load of Balmora):

  | Fast RAM | Game heap | CHIM cache | Free at start | Free after Balmora |
  | --- | --- | --- | --- | --- |
  | 32 MiB | 13 MiB | 5 MiB | 11 MiB | 2,112 KiB |
  | 64 MiB | 20 MiB | 26 MiB | 36 MiB | 6,208 KiB |

  The heap grows with the machine and every byte beyond the margin goes to the cache (the margin is 6 MiB at
  32 MiB and 10 MiB at 64 MiB), with Extra RAM left at its default (Automatic).
- **The console says what happened on every start**, for example
  `Memory: 115 MiB Fast RAM free of 128 MiB; CHIM cache 97 MiB in 2 banks (automatic); look-ahead x3`
  or `Memory: 1 MiB Fast RAM free of 16 MiB; CHIM cache off (not enough extra Fast RAM, standard memory)`.
  The `chim` console command prints the same line.
- **A notice on the startup logo** says how much extra RAM was found and what it is used for. Pressing **M**
  while it shows starts this session without it (the standard memory). It never waits for a key; starts that
  skip the logo (the test options `aw_boot_console`, `aw_test_start`, a test drive's `test.cfg`) skip the notice.
- **Off for good:** Options > Video > Extra RAM: Off (saved in `config.cfg` as `aw_autoram 0`; takes effect at the next
  start).
- **If the memory cannot be taken,** the console says so and the game plays on the standard memory.
- **A big room takes more while you are in it** (from v0.0.52): an interior holds nothing but itself, so a room
  whose models do not fit its share and the cache (Akulakhan's Chamber, with the Heart and Akulakhan) takes a bank
  of the Fast RAM still free (its largest block less 2 MiB, in 64 KiB steps; on a 32 MiB machine about 3.4 MiB
  after a town, 4 MiB when the room is the first map) and then the rest of the game heap past its share, under the
  loading screen, and gives both back at the next map. Of the heap it leaves the 2 MiB safety gap, what the map loads
  after the room and, from v0.0.75, 256 KiB more for the sound and model files the play reads while you are there,
  so the gap stays at 2 MiB through a fight in the room. Before it measures, the game gives back what it can make
  again on demand (the shared animation tables and posed frames of the skeletal actors), one console line each
  (`Fast RAM for a room's models: ... gave back ...`). The console then says `CHIM: room ...: 3456 KiB of the free
  Fast RAM taken for its models until the next map`; `chim` prints what is free now (`Memory now: ...`) and, for a
  room that grew, `room: loaded whole on try 3; it grew 2 times, ...`: each growth follows a request the full zone
  refused, so those requests are counted as failed although every model is in place. With Extra RAM off only the
  heap's rest is taken.
- **The game heap grows with the machine** (from v0.0.43, ENGINE-HEAP-FIXED-SIZE-43): the heap is sized at start,
  before CHIM's cache, from the largest free Fast RAM block less the same margin. It stays at the built size
  (11 MiB) unless that room holds the built size plus 8 MiB, then grows by a quarter of the room beyond it, to
  24 MiB at most; 128 MiB of Fast RAM gives a 24 MiB heap and an 82 MiB CHIM cache. Quake's own cache (actors and
  sounds) then keeps what it loaded across map changes, and the maps keep their 2 MiB safety gap. From 32 MiB of
  Fast RAM, the game's minimum, the heap is never under 13 MiB while the room holds it (from v0.0.73-dev6,
  BALMORA-LF5-CACHE-32MB-73): on a 32 MiB machine the largest free block sits near the step above, and in
  v0.0.73-dev5 a slightly larger engine fell under it, started with 11 MiB and could fail a Balmora load. 16 MiB keeps
  exactly the built 11 MiB. `-heapmb N` sets the heap by hand (used as asked); Options > Video > Extra RAM: Off keeps the
  built size.
- **The way ahead is read before you get there** (from v0.0.43, CHIM-CROSSING-SYNC-LOAD-43). Outdoors every cell is
  its own map, so walking over a cell border is a map change. With extra RAM the engine reads the files of the
  cells you are likely to enter next into spare RAM, a slice per frame while nothing else is read, and the
  crossing takes them from there instead of the disk. Which cells: your cell is split into four quarters; the
  corner nearest to you names the 2x2 block of cells that meet there, and its three neighbours are read first, the
  one you are heading for first (the largest first when the RAM is short for all three); then your own cell, then
  the rest of the 3x3 ring. The block moves to another corner only when you are 1,024 units past the cell's middle,
  so walking along an edge or standing on a corner does not read and drop the same cells over and over. What was
  read ahead is dropped first when a real load needs memory, and on its own only for cells more than half a cell
  beyond the ring. The same RAM keeps the world's index and each map's placement counts, which every crossing read
  again before. The bytes are the same, so the game looks and collides the same; 16 MiB machines read everything
  from the disk exactly as before.

### The settings

These are in the engine now ([CHIM engine](chim/ENGINE.md), [memory guide](chim/build_guide/MEMORY.md)):

| Setting | What it does | Default |
| --- | --- | --- |
| `-chimcache KIB` (start argument) | Extra Fast RAM for CHIM's cache, by hand: an exterior's shared models and textures stay in memory across map changes instead of being read again (a room's are freed when it is left). Taken once at start; if the memory is not there, the console says so and the standard budget is used. Given, it replaces the automatic size (`-chimcache 0`: no cache bank at all). | automatic |
| `aw_autoram` (Options > Video > Extra RAM, saved) | 1: free Fast RAM beyond the margin becomes CHIM's cache at the next start; 0: the standard memory always. | 1 |
| `-heapmb N` (start argument) | The game heap in MiB for this start (6 to 2047), used as asked. | automatic: 11 (the built size), up to 24 with plenty of Fast RAM |
| `chim prefetch 0` / `1` (console, not saved) | 1: read the cells ahead into spare Fast RAM and keep the world index there (only with extra RAM); 0: every read from the disk, the first method. `chim prefetch` alone prints what it did. | 1 |
| `chim prefetch mib N` / `kib N` | The most it reads ahead, in MiB (also at most a quarter of CHIM's cache); how much it reads per frame, in KiB (one 32 KiB block at least), only in frames where nothing else is read. | 24 / 32 |
| `chim spikes MS` (console) | Prints one console line for every frame of MS milliseconds or more, naming what ran in it (map start, index, ring prime, reads, sounds); `chim spikes report` sums them. Each line, and every frame of half a second or more (a "Long frame" line, printed even with spikes off; a run of slow frames prints its first frame in full, then one summary line every 5 seconds and one when it ends), also shows the frame's disk, screen copy and buffer swap waits ([frame waits](performance/FRAME-WAITS.md)); `chim zone` prints the engine's small memory zone. For measurements. | 0 (off) |
| `chim_prefetch` | How far ahead of the visible ring CHIM loads chunks (-1: the world's own value). | -1 |
| `chim_lookahead` | Loads ahead in the direction you walk (-1: the world's prefetch margin, two or three times that with an automatic cache of 8 or 32 MiB and more). | -1 |
| `chim_prefetch_room` | Prefetch only into free memory, so it never pushes out what is in use. | 1 |

The chunk and model cache evicts what was used longest ago (LRU), and loading has a per-frame budget.

### Start arguments

A start argument goes behind the program's name on the line that starts the game from a shell: `SYS:AmiWind -heapmb 20`. In
the disk's `S:startup-sequence` the lines are `SYS:AmiWind` and, on a disk with a 68060 program, `SYS:AmiWind060`. These four
are taken, and no others:

| Argument | What it does |
|---|---|
| `-heapmb N` | The game heap in MiB, 6 to 2047, in place of the size the game chooses by itself. The game does not start when that much is not free. |
| `-surfcachesize N` | The cache of lit surfaces in KB, 512 to 16384 (built: 2048). When that much is not free, the built size is used, and 512 KB when that is not free either; the console names the size. |
| `-chimcache N` | The cache beside the heap in KiB, 256 to 1048576; `0` turns it off. |
| `-awserial` | The debug output on the serial port, from the start, in a build made with serial debug output (the released ones are). |

The console then shows a line that begins with `Start options:`, so you can see that they arrived. A line that holds any other
word, or an option without its number, is not used at all, and the shell and the console say why.

**They work since v0.0.79-dev3.** Every earlier version ignored them without a word
([ENGINE-ARGS-32](bugs/ENGINE-ARGS-32.md)). So look at scripts of your own that have carried one of these for a while: it starts
to count now. And a comparison made with `-heapmb`, `-chimcache` or `-surfcachesize` on an earlier version compared the same
settings twice. A start from a Workbench icon takes no arguments.

On a machine with a lot of Fast RAM, for example an accelerator with 128 or 256 MiB, the cache is now sized by
itself; `-chimcache` and `-heapmb 32` remain for comparisons, and the interesting part is how the numbers compare
with Options > Video > Extra RAM: Off.

## Disk buffers and RAM disks

- **Filesystem buffers.** `AddBuffers DW1:` shows the buffers of the volume holding the game (use your own volume
  name); `AddBuffers DW1: 100` adds 100 more (it adds, it does not set the total). They are small FFS buffers that
  mostly hold filesystem blocks such as the ones that locate data inside large files, not a large data cache.
  `awbench buffers DRIVE N` repeats the disk test with another buffer count ([hardware benchmark](HARDWARE-BENCHMARK.md)).
- **Block cache tools.** A third-party disk cache may help. It is not required, and it is best judged by
  comparing runs with and without it.
- **RAM disk.** `RAM:` can hold a few frequently used files, but the game data is gigabytes, the files must be copied
  in at every start, saves must stay on a real disk, and a RAM disk copy plus CHIM's own cache keeps the same data
  twice. CHIM's own cache (`-chimcache`) is the better first choice: it keeps what the engine actually uses, already
  decoded.

## A cache test plan

Suggested settings to compare (not measured recommendations; keep the heap at its default at first):

| Run | Start arguments |
| --- | --- |
| Baseline | Options > Video > Extra RAM: Off (or M on the startup logo) |
| Automatic | none |
| Small | `-chimcache 8192` |
| Medium | `-chimcache 32768` |
| Large | `-chimcache 65536` |

Each run is a cold start followed by the same walk, twice, through Seyda Neen, Balmora and Vivec. The useful
notes are the load times, the worst stalls and the sound (whether the music skips). The console command `chim` prints the cache bank's use, loads,
evictions and file reads; `dbg rcount` adds the per-frame counts.

On accelerators whose Fast RAM comes in more than one region, the regions may differ in speed or in what a disk
controller can reach by DMA. If a large cache behaves oddly, how much memory the card has, and where, helps explain
it.


## Compatibility roadmap

Planned (project decisions, 16 October 2026; [roadmap](ROADMAP.md#near-future-one-game-for-the-68040-and-the-68060-16-october-2026)).
The baseline stays: the game is built and checked for an accelerated Amiga with the reference memory, and
everything below only adds to it.

The 68060 part has its own page, with what is known, the rules and the steps: [AmiWind on the 68060](68060.md).

- **One game for the 68040 and the 68060.** The engine reads the CPU and FPU type at start-up and picks its 68040 or
  its 68060-tuned version of each hot routine; the 68060 path avoids the instructions the 68060 emulates in
  software, and draws exactly the same picture.
- **The CPU support library, two ways.** Your own `68040.library` or `68060.library` (never shipped with AmiWind):
  put it in an `amiga-libs` folder next to your Morrowind `Data Files` folder before building, and the builder
  installs it on the game disk (`--amiga-libs DIR` chooses another folder); or drop it into the game disk's
  library folder after building. The boot script loads the one matching the CPU.
- **A clear message instead of a crash.** If the CPU needs a library that is not on the disk, the game says which
  file is missing and where to put it.
- **A boot notice when a 68060 is found without its library** (maintainer, 16 October 2026): a field set apart by
  dashed lines the width of the screen, saying that a 68060 was detected, that `68060.library` was not found, how
  to get the most out of the CPU, where to put the library on the game disk, and how to build the game with it
  (the `amiga-libs` folder next to `Data Files`). The notice waits a few seconds with a countdown and continues;
  pressing S stops the countdown so it can be read in full, and any key then continues.
- **Extra RAM as speed.** Since v0.0.42-rc1 the CHIM cache, the chunks kept after you leave them and the
  look-ahead grow with the free Fast RAM by themselves (above); still planned: a larger surface cache, visited
  interiors kept and read caching
  ([the cache plan](ROADMAP.md#the-cache-plan-extra-ram-spent-on-not-doing-work-twice-16-october-2026)).

## Not yet: non-blocking disk reads

Planned ([roadmap](ROADMAP.md), the cache plan above):

- Disk reads that never stop a frame. Some reads during play still wait for the disk
  ([ENGINE-SYNC-IO-MAIN-LOOP-36](bugs/ENGINE-SYNC-IO-MAIN-LOOP-36.md)); a real hard disk or card is slower than an
  emulator's host disk, so this matters more on real hardware.

## Raspberry Pi with Amiberry

A Raspberry Pi running Amiberry, the emulator the THEA1200 is reported to be built on, is the cheapest way to an Amiga-like box for
AmiWind. Linux runs underneath, but the box can start straight into the emulator with no desktop.

**What we have measured** (a Raspberry Pi 4B Rev 1.1, Amiberry 8.5.0, v0.0.56-dev1, 29 October 2026): the game is
playable, but the frame rate dips here and there depending on the
scene: from about 10 to 50 frames a second. Open places and plain walls are fast; places with many detailed objects
in view are the slowest: the prison ship's hold at the start, Seyda Neen (faster in Vivec than in that small town)
and the Dwemer ruins. The cause is the polygon count of the original models, made for a graphics card, which a
software renderer draws face by face; making them cheaper is our own work, not the emulator's
([PRISON-SHIP-RENDER-COST-56](bugs/PRISON-SHIP-RENDER-COST-56.md)). Amiberry's ARM64 JIT is also younger than the x86
one. The game's own counter: `dbg fps on` (before v0.0.56-dev2 it needed `dbg hud on` as well).

**Why Amiberry and not FS-UAE on a Pi.** On x86-64 (amd64) PCs FS-UAE runs AmiWind fine, even on an old single-core
Celeron, with its JIT. FS-UAE's ARM64 build has no JIT: it would emulate the 68040 instruction by instruction, far
too slow for AmiWind. Amiberry has its own ARM64 JIT, so on a Pi it is the way. We have not run FS-UAE on the Pi
itself; it is ruled out by the missing JIT.

**What we tried, and what each step gave** (in this order, on the Pi 4B):

| Step | Result |
| --- | --- |
| Screen mode 720x576 at 50 Hz (`video=HDMI-A-1:720x576@50` in `cmdline.txt`) instead of the monitor's own 1920x1200 at 59 Hz | clearly smoother: no 5x scaling, and the refresh matches the Amiga's 50 Hz PAL |
| Overclock to 2.0 GHz (`arm_freq=2000`, `over_voltage=6`, `gpu_freq=750` in `config.txt`, never `force_turbo`; with a heatsink and a fan) | better; held at 43 to 46 C with no throttling |
| JIT translation cache 16384 KB (`cachesize=16384`), the maximum | a little faster; above 16384 Amiberry reads 0, which switches the JIT off |
| The 68k CPU on its own core (`cpu_threaded=true`), an experimental Amiberry mode | the biggest step in play, much faster: the CPU and the chipset each get a core where they shared one; but loading is slower, and one load ended in an engine error ([SPRITE-BAD-TYPE-THREADED-56](bugs/SPRITE-BAD-TYPE-THREADED-56.md)): **leave it off** until that is settled |
| Zorro III Fast RAM 128 MB | runs; 32 MB is the requirement |

Checked and already right: JIT memory access `direct` (all four `comp_trust` settings; `indirect` made FPU code about
26 times slower in [Amiberry issue 2299](https://github.com/BlitterStudio/amiberry/issues/2299), fixed in 8.4.0),
every cycle-exact switch off (Amiberry's A1200 default is cycle-exact, which turns the JIT off), the FPU JIT on, no
line doubling. Amiberry's log should say `JIT=CPU/FPU=16384. fast`.

**The settings** (the project's preset, the same as the emulator presets in `resources/emulators/`):

| Setting | Value |
| --- | --- |
| CPU | 68040, FPU the CPU's own |
| JIT | on, with the FPU JIT |
| CPU speed | fastest possible |
| JIT cache | 16384 KB |
| CPU thread | shared (`cpu_threaded=false`; see below) |
| 24-bit addressing, MMU, cycle-exact | off |
| Chip RAM | 2 MB |
| Fast RAM | 32 MB, Zorro III |
| Boot drive | the AmiWind hard disk image |

**Starting straight into the emulator.** Pi distributions install Amiberry for you (for one,
[DietPi](https://dietpi.com/docs/software/gaming/#amiberry), which starts Amiberry at boot; Amibian is built around
it). Their own guides describe the classic floppy setup (an A500 with Kickstart 1.3 and `.adf` disk images), but the
start straight into a hard disk setup is Amiberry's own and has been shown working (a 2020 video tutorial, DietPi on
a Pi 400, an AGA Amiga with a hard drive, into Workbench in about 13 seconds):

1. Set the machine up in Amiberry (here: the settings above, the AmiWind image as the boot drive).
2. Save the configuration under the name `default`: Amiberry loads it when it starts.
3. In the Miscellaneous settings, untick "Show GUI on startup", and save `default` again.

From then on the Pi starts straight into the Amiga; F12 brings the settings back. The AmiWind image boots by itself,
so the Workbench install that tutorial does first is not needed. For a Pi 3 class board, Amiberry's own
[quick start guide](https://github.com/BlitterStudio/amiberry/wiki/Quick-start-guide) is the place to read which
build fits. A Pi 3B+ has not been measured: of the two boards, the 4B is the one to choose. The Kickstart ROM and the AmiWind image are yours to supply (the image is built from
your own copy of the game).

**What you need, legally yours.** Two things the project can never give you, and with them everything above is
yours to put together, an Amiberry boot image included:

- **The original game**, which the builder needs to make AmiWind: The Elder Scrolls III: Morrowind, Game of the Year
  Edition, from [GOG](https://www.gog.com/en/game/the_elder_scrolls_iii_morrowind_goty_edition) or
  [Steam](https://store.steampowered.com/app/22320/The_Elder_Scrolls_III_Morrowind_Game_of_the_Year_Edition/).
- **The Amiga Kickstart 3.1 ROM**, which the emulator needs to start an Amiga: legally from Cloanto's
  [Amiga Forever](https://www.amigaforever.com/), which licenses the original ROMs, or read from an Amiga you own.

With both, you build AmiWind on your own machine, then put the AmiWind image and your Kickstart into an Amiberry
setup, on a Pi, a THEA1200 or any computer. What you make from them stays yours: share the tools and the steps,
never the ROM, the game's files or the built image.

**Planned, the maintainer's idea (29 October 2026):** after a successful build, the builder makes a boot image for
a USB stick or SD card that starts a Pi straight into Amiberry with this preset and AmiWind, from what the player
supplies: their own Kickstart ROM and the AmiWind image they just built from their own copy of the game. DietPi is a stripped-down Debian with its own setup scripts, so the same
can be scripted by the builder: a minimal Debian for the Pi, Amiberry, the AmiWind preset on top of it as
Amiberry's `default` configuration (an Amiberry preset beside the FS-UAE and WinUAE ones the builder already makes
in `resources/emulators/`: the settings above, the GUI off at start), a service that starts Amiberry at boot, and
a quiet boot. Built complete, it needs no internet at its first start (DietPi's
first start updates itself online), and a small FAT partition on the stick or card, which any PC opens, takes the
Kickstart ROM and the AmiWind image, with no Linux tools needed to copy them in. Like the
game itself, the boot image is made on the player's machine and never published: the project ships only the tool
that makes it, never the Kickstart, AmigaOS or anything from Morrowind. The first such stick works (29 October
2026): a Pi 4B starts from it straight into AmiWind, and the numbers above are from it. Make your own with
`tools/pi_image/make_pi_image.sh`: [your own AmiWind boot stick](PI_BOOT_IMAGE.md).

## PiStorm

[PiStorm](https://pistorm.github.io/) is an open-source accelerator: a Raspberry Pi takes the place of the Amiga's
680x0 CPU, and Emu68, a bare-metal just-in-time translator, turns the 68k instruction stream into native ARM
(AArch64) code as it runs. The Amiga's own chipset stays in place, so on an A1200 (PiStorm32 Lite) the picture
still comes from AGA, as AmiWind expects. An A500, A600 or A2000 has no AGA chipset: there the game would need an RTG
screen or the unofficial AGA emulation AGA-STORM, and today's start-up check stops on such a machine; both routes are
looked at in the [PiStorm study](PISTORM_RTG_STUDY.md). The hardware and software are published under open-source licences (BSD-like to MPLv2), and the
JIT's speed can be adjusted while the machine runs, from timing-friendly settings up to full speed. Project page
and documentation: [pistorm.github.io](https://pistorm.github.io/) (read 17 October 2026); Emu68's releases:
[github.com/michalsc/Emu68/releases](https://github.com/michalsc/Emu68/releases).

**Everything in this section is a projection. No AmiWind run on a PiStorm has been reported yet; it needs a run on
the hardware** ([what to send back](#what-to-send-back)).

### What the Pi 4 result suggests

The [Raspberry Pi with Amiberry](#raspberry-pi-with-amiberry) run is the nearest measurement we have: a 68040 with an
FPU, translated by a JIT on one host core of a Pi 4B at 2.0 GHz, plays AmiWind, with the frame rate dipping from
about 10 to 50 frames a second depending on the scene. That suggests the standard 68040 and FPU build is viable on a
PiStorm. Emu68 runs the same kind of machine: it translates the 68k floating-point instructions too, so the FPU-heavy
3D code does not fall back to slow software emulation.

### What it does not say

It is not a frame-rate prediction for a PiStorm:

- **Two different JITs.** Amiberry's and Emu68's translators are separate programs and translate differently, so
  the same Pi can be faster or slower under one than under the other.
- **Bare metal against Linux.** Emu68 runs on the Pi without an operating system underneath; Amiberry runs as a
  program on Linux, with the emulated chipset sharing the host.
- **The real Amiga is still in the picture path.** On a PiStorm the Amiga's own Chip RAM and chipset stay in the
  display path unless the screen is Pi-backed RTG. AmiWind's AGA screen is drawn into Chip RAM, so what the chipset
  and the link between the Pi and the Amiga allow limits the picture, however fast the Pi is. In the Amiberry run
  the chipset is emulated and costs nothing like that.

### On paper

What it means for AmiWind, on paper:

- **The CPU and FPU.** Emu68 presents itself as a 68040 with an FPU, the CPU the standard engine build targets
  ([FAQ](FAQ.md#can-todays-heavily-upgraded-amigas-realistically-run-amiwind)).
- **Memory.** A Pi gives the Amiga far more Fast RAM than the 32 MiB reference. AmiWind uses the extra Fast RAM by
  itself as the CHIM cache ([above](#extra-ram-is-used-automatically)), so a PiStorm machine keeps more of the
  world in memory and streams less from the disk.
- **Use full speed for playing.** The timing-friendly JIT settings exist for software that needs exact 68k
  timing; AmiWind does not, and benefits from the fastest setting.
- **The disk.** The game's drive images still need a disk or card the Amiga can boot from, with the Kickstart 3.1
  partition limits above.

- **The picture goes through the chipset.** The PiStorm project's own
  [performance page](https://pistorm.github.io/docs/benchmarks/) notes that drawing to an OCS/AGA bitplane screen is
  limited by the chipset and by the PiStorm's link to the Amiga, not by the CPU. AmiWind draws every frame into
  Chip RAM for the AGA screen, so on a PiStorm the CPU work (the 3D view) should shrink a great deal while the
  per-frame copy to Chip RAM stays roughly where the chipset puts it. Measurements will tell how the two share the
  frame.
- **Comparable numbers.** The same page treats synthetic benchmarks with caution and uses real programs instead,
  among them the DoomAttack timedemo (AGA and RTG modes, frames per second from the reported ticks). A report with
  both AmiWind's own `awbench` / timedemo and that DoomAttack figure places AmiWind beside other PiStorm results.

### The PiStorm project's own DoomAttack figures

The PiStorm [benchmark page](https://pistorm.github.io/docs/benchmarks/) (read 30 October 2026) lists synthetic
tests (AIBB, SysInfo, CoreMark) and real programs: the DoomAttack timedemo and a LightWave render. Its DoomAttack
timedemo graphs, in frames per second:

| DoomAttack timedemo | PiStorm, Pi 4B at 2.2 GHz | PiStorm, Pi 3A+ at 1.4 GHz | 68060 at 100 MHz | 68060 at 50 MHz |
| --- | --- | --- | --- | --- |
| AGA, low resolution | 57.4 | 55.2 | 34.3 | 23.3 |
| RTG, 320x200, 8 bit | about 400 | 193 | 46.8 | not listed |

How we read it:

- **For DoomAttack, the AGA screen sets the figure.** The Pi 4B, with a much faster CPU than the Pi 3A+, is barely
  above it (57.4 against 55.2): in that program the screen update, not the CPU, is the limit.
- **For DoomAttack on RTG, the CPU is not the limit.** On the RTG screen, which does not go through the chipset, the
  Pi 4B reaches about 400 against 46.8 for a 68060 at 100 MHz.
- **For AmiWind this is a hypothesis, not a measurement.** DoomAttack's AGA figure is that program's ceiling, not a
  general AGA ceiling: AmiWind draws its screen differently, so its own limit on a PiStorm may be higher or lower. That
  the CPU side is ample is likewise a hypothesis until AmiWind's own workload runs there. What it suggests is where to
  look: how much of an AmiWind frame goes to drawing on the AGA screen, and the RTG screen as the way past it (the
  engine's RTG path is still slow: ENGINE-RTG-SLOW-PATH-52 in the [bug register](BUGS.md); the
  [PiStorm study](PISTORM_RTG_STUDY.md) traces that path in the code and sketches an RTG backend beside AGA).

### What the published PiStorm numbers mean

AmiWind needs a 68040 with its FPU (and 32 MB of Fast RAM), so the only PiStorm setup that runs it is Emu68 emulating a
68040. Figures for a 68020 setting, or for the older Musashi emulator, describe machines that cannot run the game.

| Figure | Where it comes from | What it is |
| --- | --- | --- |
| 23.44 MIPS, A500 PiStorm | AMIGAstore's A500 PiStorm page (https://amigastore.eu/853-pistorm.html), "CPU accelerator (23,44 MIPS)", read 31 October 2026 | A shop figure; the page names neither the emulator nor the CPU setting behind it. Not an AmiWind setup. |
| "2000 MIPS" with a Pi 4, A1200 PiStorm32 Lite | AMIGAstore's A1200 page (https://amigastore.eu/937-pistorm32-lite-amiga-1200.html), "68040 and 2000 MIPS with Raspberry 4"; RetroPassion (https://www.retropassion.co.uk/product/pistorm32-lite-a1200), "up to a 68040 and using a Pi4 you could see 2000 Plus Mips", read 31 October 2026 | Shop figures for the 68040 setting: the setting AmiWind needs. |
| 2,333 MIPS, A1200 PiStorm32 Lite, Pi 4 at 2.2 GHz | A user's blog (https://blog.stef.be/pistorm32lite), as reported in search results on 31 October 2026; the page itself not re-read by us | One SysInfo run on an overclocked Pi 4. |
| DoomAttack frames per second | The PiStorm project's own benchmark page (https://pistorm.github.io/docs/benchmarks/), the graphs re-read on 31 October 2026 | The table above: a real program, the same demo on every machine. |

How to read them:

- **SysInfo MIPS are a weak measure.** The PiStorm project's benchmark page says itself that synthetic benchmarks
  should not be trusted as a reliable performance measure and that the SysInfo speed test is one of the least reliable
  on the Amiga, and that results only compare when the same SysInfo version is used.
- **MIPS do not turn into AmiWind frames.** The AGA screen goes through the real Amiga's chip bus; the DoomAttack
  figures above show a Pi 4 barely ahead of a Pi 3A+ on AGA. The labels on that page name only "PiStorm" and the Pi
  model; since the test uses an AGA screen, the machine was an AGA Amiga (an A1200 is the likely one), but the page
  does not say which board.
- **The number that counts is AmiWind's own** (below): `aw bench halloween`, plus `awbench`, on the same machine.
  SysInfo is useful only as a bridge to the shop and blog figures above, run with the same SysInfo version on both.

The PiStorm project's FOSDEM 2024 talk, with slides, is a good overview of the hardware and of Emu68 (FOSDEM 2024 archive,
"PiStorm: the evolution of an open source Amiga accelerator"); its figures are not repeated here because we have not
checked them against the slides.

### Our number to compare with

DoomAttack and AmiWind are different programs, so their frame rates are not converted into each other. The
like-for-like number for PiStorm owners is AmiWind's own standard test, `aw bench halloween` ([above](#first-measure-then-play)):
the same 600 frames, camera path and dance on every machine. Run it, and `awbench` for the CPU, FPU and memory
throughput, on the PiStorm, and put the result beside the same machine's DoomAttack figure from the page above.

A first report from a PiStorm (which board, which Pi, the Emu68 version and its JIT settings, Fast RAM, the
`aw bench halloween` line, the `awbench` results and, if you have it, the DoomAttack figure, and whether the screen
was AGA or RTG) would turn this section into measurements. See [what to send back](#what-to-send-back).

### The Pi 4B boot stick as a reference: measured

Until a PiStorm report arrives, the project's own [Pi 4B boot stick](#raspberry-pi-with-amiberry) serves as the
reference machine. On 31 October 2026 it ran the PiStorm benchmark page's DoomAttack timedemo exactly as that page
runs it (the archive the page links, `doomattack -forcedemo -timedemo demo3`, frames per second = 35 x 2134 /
realticks), on Amiberry with the stick's AmiWind settings: AGA, 68040 with FPU, JIT, 32 MB Fast RAM, the `c2p_040`
routine, the Pi's ARM cores at 2.0 GHz (read during the run: about 44 °C, never throttled).

| DoomAttack timedemo, AGA low resolution | Frames per second |
| --- | --- |
| **Pi 4B boot stick, Amiberry, 2.0 GHz, NTSC (measured by us)** | **56.9** (2134 tics in 1313) |
| **Pi 4B boot stick, Amiberry, 2.0 GHz, PAL (measured by us)** | **47.7** (2134 tics in 1565) |
| PiStorm, Pi 4B at 2.2 GHz (the PiStorm page) | 57.4 |
| PiStorm, Pi 3A+ at 1.4 GHz (the PiStorm page) | 55.2 |
| 68060 at 100 MHz (the PiStorm page) | 34.3 |

What it shows:

- **On an AGA screen these machines are in the same class.** The stick lands within one frame per second of a
  PiStorm with a Pi 4B, and a little above the Pi 3A+.
- **The AGA figure is capped by the screen refresh.** NTSC (60 Hz) against PAL (50 Hz) gives 56.9 against 47.7, almost
  exactly the ratio of the two refresh rates: on a fast CPU, DoomAttack waits for the display, so the AGA figure cannot
  tell how fast the CPU is. An RTG run would; the stick has no RTG board set up yet. Most Amigas in Europe run PAL
  (50 Hz), so for them the ceiling is the PAL line (47.7), not the NTSC one.
- **The screen copy is the same work as AmiWind's.** DoomAttack and AmiWind both convert a 320x200, 8-bit picture into
  the AGA screen in Chip RAM every frame (64,000 bytes). On a real PiStorm A1200 that copy, through the real chip bus,
  already runs at about 57 frames a second, above the frame rates AmiWind reaches on the stick (about 10 to 50).
- **The heavy places are far below that ceiling.** On the same stick, Seyda Neen with the Halloween bench scene
  (`aw bench halloween`) ran at about 4 to 5 frames a second (31 October 2026): there the drawing of the town and
  its cast sets the frame rate, not the screen copy. That is the case the render-cost work aims at
  ([PRISON-SHIP-RENDER-COST-56](bugs/PRISON-SHIP-RENDER-COST-56.md)).

**Our estimate (not a measurement):** if AmiWind plays well on the Pi 4B boot stick, it should play about as well on a
PiStorm32 Lite with a Pi 4B running Emu68 as a 68040 with its FPU. The part the Pi cannot speed up, the copy to the
AGA screen, is shown above to keep up; the CPU part runs on Emu68, which has the whole Pi to itself where Amiberry
shares it with Linux and the emulated chipset. What could still differ: Emu68's and Amiberry's translators handle
AmiWind's floating-point code differently, and the PiStorm's link to the Amiga adds its own cost to every Chip RAM
access. Settings that emulate a 68020, or the older Musashi emulator, do not run AmiWind at all. The first real
PiStorm run replaces this paragraph ([what to send back](#what-to-send-back)).

Still to come on the stick: AmiWind's own `aw bench halloween` beside these numbers, and SysInfo (one version on every
machine) as the bridge to the shop and blog MIPS figures. How to run DoomAttack on the stick yourself:
[your own AmiWind boot stick](PI_BOOT_IMAGE.md#running-other-amiga-benchmarks-on-the-stick).

## What to send back

A useful report describes the machine (model, CPU and its revision, clock, FPU, Chip and Fast RAM, Kickstart, disk
or card) and includes the `awbench` results and the `aw bench halloween` result file (`bench/` in the game folder).
From the game, it helps to have where you were, the `dbg rcount`
lines, the log files of `dbg logs live` and a screenshot. Reports go to the project's issue tracker on GitHub.

From v0.0.78 the two-player duel over a null-modem serial cable and the serial link are experimental and off until
asked for. They have been used between emulated Amigas only, so a report from a real Amiga and a real cable is wanted
([release notes](releases/notes/RELEASE-v0.0.78.md), [the serial link](EXPERIMENTAL-SERIAL.md)).
