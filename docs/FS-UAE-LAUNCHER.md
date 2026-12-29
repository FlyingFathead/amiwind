# Portable FS-UAE launcher

_Last updated with AmiWind v0.0.77 (29 December 2026)._

<!-- contents start -->
## Contents

- [Choosing the latest image](#choosing-the-latest-image)
- [Launcher settings](#launcher-settings)
- [FS-UAE configuration](#fs-uae-configuration)
- [Fast RAM](#fast-ram)
- [Quitting and the "not validated" request](#quitting-and-the-not-validated-request)
- [Validation](#validation)

<!-- contents end -->

The public `tools/AmiWind-FS-UAE-launcher.py` and private playable-root copy
are executable on POSIX systems: `./AmiWind-FS-UAE-launcher.py`. The source
archive preserves mode 0755; Windows can continue using `python` or `py`.

`tools/AmiWind-FS-UAE-launcher.py` is a standalone Python 3.8+ helper for existing
local images. It requires no Python packages. Install FS-UAE separately and
provide your own playable HDF and suitable Kickstart ROM.

A finished build already puts a copy of this script, plus
`AmiWind-v<version>-FS-UAE.fs-uae` and `AmiWind-v<version>-WinUAE.uae`, beside the
image (see [WinUAE setup](WINUAE.md#automatically-generated-image-configurations)).
Otherwise copy the script beside your versioned HDFs and run:

```sh
python3 AmiWind-FS-UAE-launcher.py
```

It lists the images with versions and modification dates. Press Enter to run
the suggested latest image, enter a number to choose another, or `n` to cancel.
It searches `roms/` for a Kickstart ROM. If no usable ROM is found, it asks for
a file or directory and remembers the selected file for future runs.

For immediate subsequent launches with saved settings:

```sh
python3 AmiWind-FS-UAE-launcher.py --yes
```

From the repository, point the tool at your playable directory:

```sh
python3 tools/AmiWind-FS-UAE-launcher.py --directory /path/to/playables
```

Without `--directory`, it uses the script's own folder, even when invoked from
another working directory. Discovery checks files directly in that folder.
It does not download or unpack images, ROMs or FS-UAE.

## Choosing the latest image

Recognized filenames start with `AmiWind-vMAJOR.MINOR.PATCH` and end in `.hdf`.
Suffixes such as `-dev5`, `-dev10`, `-test-006`, `-beta2` and `-rc1` are supported.
Names and extension matching are case insensitive.

1. Compare major, minor and patch as numbers: `0.0.20` beats `0.0.9`.
2. Within one base version, final releases beat prereleases. Known stages sort
   `dev < test < alpha < beta < rc < final`; their numeric suffixes are numeric,
   so `-dev10` beats `-dev5` even if an older build was copied more recently.
3. Arbitrary development labels are accepted, ranked below numbered development
   builds of that base version. Modification time resolves equal version ranks;
   filenames provide a deterministic natural-order fallback for equal dates.

Dates are a hint, not proof of build age; copying files may change timestamps.
The interactive list always allows overriding the suggestion. `-play.hdf`,
`-backup.hdf` and `-dry-run.hdf` are excluded from automatic discovery. Select
one explicitly with `--hdf FILE` if needed. Selecting a different image for one
run does not pin future launches to it.

## Launcher settings

After a successful preflight, `AmiWind-launcher.json` is created beside the HDFs.
For example:

```json
{
  "format": 1,
  "kickstart_rom": "roms/kickstart-3.1-a1200.rom",
  "hdf": "latest",
  "fs_uae": "fs-uae",
  "confirm_launch": true
}
```

Keep `"hdf": "latest"` to discover the latest image on every launch. Set
`"confirm_launch": false` to launch that suggestion immediately, or leave it
true and use `--yes` for individual quick launches. To pin a particular image,
set `hdf` to its filename. `--hdf latest` overrides a pin for one run.

ROM paths within the playable directory are stored relatively; external ROM
paths are absolute. Relative paths are interpreted from the playable directory.
`--rom FILE_OR_DIRECTORY` updates the remembered ROM. `--fs-uae EXECUTABLE`
updates the remembered emulator command. Launcher settings contain local paths
and are excluded from public source; the distributed script has none built in.

The ROM's SHA-256 is checked on every run against the development Kickstart 3.1
A1200 reference:

`6d43840d4099a74170ea0f0425b6257c3891ebcaa39c4d1840075a9ab22b5707`

A mismatch prints `[warn]`, the expected and actual hashes, and continues.
It does not claim to identify the unknown ROM's actual version. Directory search
prefers an exact checksum match regardless of filename, otherwise accepts one
plausibly sized ROM with the warning. Multiple unmatched files require explicit
selection; the launcher does not guess which machine's ROM to use. Supported
file sizes are 256 KiB, 512 KiB and 1 MiB.

## FS-UAE configuration

The launcher creates `AmiWind-vVERSION-FS-UAE.fs-uae` beside the selected HDF,
using a matching `resources/emulators/` template if present. Otherwise it uses
the embedded accelerated A1200/AGA, 68040/FPU/JIT, 2 MiB Chip and 32 MiB Z3 preset.
This is the accelerated development target. Stock A1200 performance is unproven.
A new configuration shows only the drawn 320x200 picture (`zoom = auto`), as the
shipped presets do; a `zoom` value already in your configuration is kept, and
`zoom = full` brings back the PAL screen's border.

For each HDF launch, the launcher clears floppy image paths for DF0 through
DF3 in the configuration it writes. It keeps the drive count, types and
manual disk swap list. The normal A1200 profile leaves DF0 empty. For an
HDF-only session without floppy drives, set `floppy_drive_count = 0` in
the configuration. Use a separate preset for intentional floppy boots.

The boot disk has boot priority 6 (`hard_drive_0_priority = 6`), above the
priority 5 of DF0, and the image's own partition table gives its boot
partition the same value; for such a disk the partition table decides. The
launcher also sets `workbench_disk = 0`, so FS-UAE does not put a Workbench
disk into DF0. Together this lets the HDF start ahead of a bootable disk left
in DF0. It does not stop the emulator from checking the floppy drives, and if
the HDF cannot start, the next drive may still be tried. A configuration
priority of -128 or lower still makes a disk not bootable. An older image
whose partition table holds priority 0 keeps it when only the configuration
is edited: rebuild the image.

With a drive enabled you can insert a checked exchange disk after boot.
Wait for all writes to finish and eject every disk before resetting the
Amiga. A reset inside FS-UAE does not rerun this launcher. Additional
emulator settings and command-line overrides can change what is mounted.
Clearing a path does not scan the disk or change its contents.

On reruns the launcher also updates the ROM/HDF paths, HDF type and the corrected
`uae_cpu_24bit_addressing = false` option, removing the rejected old
`uae_address_space_24` spelling. Other emulator settings and comments are kept.
An already matching config is not rewritten. Replaced configs are backed up
under `resources/emulators/backups/` with unique numbered names. If the playable
folder moves, paths in the emulator config are repaired on the next run.

```sh
python3 AmiWind-FS-UAE-launcher.py --configure-only
python3 AmiWind-FS-UAE-launcher.py --hdf AmiWind-v0.0.19.hdf
python3 AmiWind-FS-UAE-launcher.py --rom /path/to/owned.rom --yes
```

`--configure-only` creates/reuses configs without requiring or starting FS-UAE.
It and `--yes` never ask interactive questions; missing files cause a clear
error. Cancellation before configuration leaves files unchanged. Malformed
configs and config symlinks are rejected without overwriting them. FS-UAE is
started with literal arguments, without a shell, and its exit status is returned.

The launcher does not modify HDF or ROM bytes. FS-UAE can write to the selected
HDF during play; retain a clean backup. Before launching, dev6 prints a versioned
host preflight and enforces the managed AmiWind accelerated profile:

```text
AmiWind v0.0.21-dev7 host preflight
Amiga type:           A1200                   [x] OK
CPU:                  68040-NOMMU             [x] OK
FPU:                  68040 internal          [x] OK
CPU speed:            Fastest possible        [x] OK
JIT:                  ON                      [x] OK
24-bit addressing:    OFF                     [x] OK
Fast RAM in total:    32 MiB (default)        [x] OK
Cycle-exact speed:    OFF (cpu_speed=max)     [x] OK
Kickstart:            3.1 A1200 40.68         [x] OK
```

The Kickstart label above is shown only when the ROM SHA-256 matches the known
development ROM. Existing configs with different managed machine values are
backed up and corrected; unrelated custom options such as window/fullscreen
choices are preserved. This utility does not diagnose or fix the open intermittent
ship-exit/menu freeze.

## Fast RAM

The emulated Amiga gets 32 MiB of Zorro III Fast RAM by default: for now the game
requires 32 MB of Fast RAM, the safe minimum, which should be enough for the entire
game (decided for the project, 23 October 2026; the default was 128 MiB from
21 October and 16 MiB before; [why 32 MB](REAL_HARDWARE.md#why-32-mb-of-fast-ram)).
More RAM is used automatically (a larger game heap, CHIM's caches, reading ahead).
16 MiB still starts and stays a choice (menu entry 2 or `--fast-ram 16`), so that
baseline can still be played and tested: the launcher prints a warning and shows
`[!] WARN` on the preflight's Fast RAM row, and the game's boot check warns and counts
down ten seconds (ENTER skips; it never blocks); the game then loads more often. Testers can also give it more:

| Choice | Fast RAM | Zorro III boards |
| --- | --- | --- |
| 1 (default) | 32 MiB, the safe minimum for the whole game | one 32 MiB board |
| 2 | 16 MiB, starts with a warning; loads more often | one 16 MiB board |
| 3 | 64 MiB | one board |
| 4 | 128 MiB, like a 68060 accelerator card (the default from 21 to 23 October 2026) | one board |
| 5 | 256 MiB | one board |
| 6 | 512 MiB | one board |
| 7 | 1 GiB | one 1 GiB board |
| 8 | 1.5 GiB, the most the emulators give | 1 GiB + 512 MiB |
| C | custom, in MiB | checked, see below |

At the launch question (`Run latest AmiWind ...? [Y/n, M = Fast RAM]`) type
`m` for the menu; Enter keeps the current size. Or pass it on the command line,
`--fast-ram 16` (also `default`, `256`, `1G`, `1.5GiB`). The choice is remembered in
`AmiWind-launcher.json` as `"fast_ram_mib"`; back at the default the entry is
removed again, so a later default change reaches folders that never chose a size. The launcher
prints the size it starts with (`Fast RAM:` and `Starting with ... of Fast RAM`)
and checks it in the host preflight; the game's own boot check shows what the
Amiga sees (`Fast RAM: 32768K, free ...` for 32 MiB; `Fast RAM: 16 MB (32 MB needed) [!] WARN` below 32 MiB).

What the emulators can make (measured 17 October 2026 in FS-UAE 3.1.66 with
the JIT on, by booting the game and reading its boot check):

- Each Zorro III board is a power of two from 1 MiB to 1 GiB. Any other size
  gives no Zorro III RAM at all (FS-UAE logs `Unsupported Zorro III fastmem
  size`), so the launcher builds odd sizes from two boards: `zorro_iii_memory`
  (KiB) for the first board and `uae_z3mem2_size` (MiB) for a second one that
  is not larger than the first (384 MiB = 256 + 128).
- Both boards together reach at most 1.5 GiB: asking for 2 GiB gave
  1 GiB + 512 MiB, and 4 GiB gave none. 2 GiB or more is therefore not offered.
- The smallest choice is 16 MiB, the least the game starts on (32 MiB is the safe minimum).
- A size the emulator cannot make is refused with the two nearest sizes.

WinUAE uses the same rule for each board (power of two, at most 1 GiB, read from
its source); the launcher writes `z3mem_size` and `z3mem2_size` (MiB) and, above
1 GiB, `z3mem_start=0x10000000`, where FS-UAE places the boards too. WinUAE was
not started with these sizes here; please report what its boot check shows.
`tools/emulator_configs.py --fast-ram MIB` writes both profiles beside a built
image with the same choice (the build, and so every playtest package, writes them with the 32 MiB default), and
`tools/run_fs_uae.py --fast-ram MIB` takes it too.

## Quitting and the "not validated" request

Each write to the game disk leaves it marked as busy for about a second. If the
emulator is closed, reset or stopped in that second, AmigaOS checks (validates)
the whole disk at the next boot. With fast emulator settings this finishes during
the boot check; with a slow cycle-exact CPU it takes about a minute.

Since BOOT-VOLUME-NOT-VALIDATED-33 the game writes during play only what it must
keep: saves and autosaves (every 5 minutes by default). Its diagnostic logs
(`DEBUG.TXT`, `walk-profile.csv`, `frame-stalls.csv`, `heap-audit.log`,
`cell-load-profile.tsv`, `music-events.csv`, the console history and the
profiles) are held in fixed memory buffers of about 41 KiB in all, where the
oldest lines drop, and are written once at Exit game, after a crash report, or
when you type `dbg savelogs` (it says which folder). Older builds wrote them
every few seconds.

For benchmarks and diagnostics `dbg logs live on` writes the logs as they
happen, as before (saved in the settings once you set it; `dbg logs live off`
returns to memory). Images built with `--live-logs` start that way.

- Quit with Exit game in the main menu, wait for the shell prompt, then close
  the emulator.
- Since BOOT-VOLUME-NOT-VALIDATED-33 the game waits for that check before it
  starts and prints "The game volume is being validated". Older builds instead
  show the AmigaOS request "Volume AMIWIND is not validated": wait about a
  minute and choose Retry (Retry too early only shows the request again). Do
  not choose Cancel; in those builds it stops the game.
- To start without waiting, as before, add `Set AmiWindValidateWait 0` to
  `S:startup-sequence` before the line that starts the game.

## Validation

The launcher regression suite uses synthetic files, including a fake emulator
process. It covers numeric/dev/date ordering, selection and cancellation, ROM
discovery/checksum warnings, remembered settings, moved folders, preservation
and backup of configs, failed replacement, literal paths and emulator exit status.

```sh
python3 -W error -m unittest discover -s tests -p test_fs_uae_launcher.py -v
```

The existing build-time `tools/run_fs_uae.py` and `--autorun-fs-uae` interface
remain available for the builder. This standalone helper is for repeated runs
of images already built or extracted.
