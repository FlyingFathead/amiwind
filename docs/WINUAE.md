# WinUAE setup

_Last updated with AmiWind v0.0.77-dev5 (28 December 2026)._

<!-- contents start -->
## Contents

- [Automatically generated image configurations](#automatically-generated-image-configurations)
- [Current Windows checkpoint, 2 October 2026](#current-windows-checkpoint-2-october-2026)
- [Start directly from PowerShell](#start-directly-from-powershell)
- [Public versioned preset](#public-versioned-preset)
- [68060 presets](#68060-presets)
- [Mouse works, but WASD cannot move at initial spawn](#mouse-works-but-wasd-cannot-move-at-initial-spawn)
- [“Error validating AMIWIND / Block 1146049281 out of range”](#error-validating-amiwind--block-1146049281-out-of-range)
- [Reference settings and historical v0.0.10 / checkpoint-008 record](#reference-settings-and-historical-v0010--checkpoint-008-record)
- [Preserved A500 v0.0.6 setup](#preserved-a500-v006-setup)
- [Audio snapping investigation](#audio-snapping-investigation)

<!-- contents end -->

## Automatically generated image configurations

Full-game assembly writes `AmiWind-v<VERSION>-WinUAE.uae` and
`AmiWind-v<VERSION>-FS-UAE.fs-uae` beside the HDFs. The verified image receipt
is the source of the drive list, and every HDF on it is mounted at the same
time. The boot disk comes first. The world disks that follow are not
interchangeable, and no disk swapping is needed during play.
The boot disk's `hardfile2=` line and the image's partition table both give the
boot disk priority 6, above the priority 5 of DF0, and every floppy drive starts
empty, so that the game starts from its hard disk image rather than from a disk
left in DF0. An exchange disk can still be inserted during play.

With `--kickstart-file /path/to/owned.rom`, the build fills in the ROM path in
both configurations; without it, the licensed ROM is selected in the emulator
afterwards. ROMs and playable images are private build outputs, never public
source assets.
At the end of the build the same step also copies `AmiWind-FS-UAE-launcher.py`
beside the image. The FS-UAE configuration names its HDFs relative to itself, so
the folder can be moved or copied as a whole; the WinUAE configuration needs
absolute drive paths, so edit the `hardfile2=` lines or regenerate it after a move.
Without `--kickstart-file` the FS-UAE file holds the placeholder
`/path/to/your/kickstart-3.1-a1200.rom` and the WinUAE file an empty
`kickstart_rom_file=`: the build prints a warning, you fill in your own ROM (no ROM is
ever shipped). JIT is on in both files, with a comment on how to turn it off.
After moving a WinUAE setup, keep `build.json` and every listed HDF together and
regenerate the configurations on the destination host:

```sh
python tools/emulator_configs.py --image /path/to/AmiWind-v0.0.27-rc1.hdf --kickstart-file /path/to/owned.rom
```

When a configuration or the launcher already exists and differs, the generator keeps
it as `<name>.bak` (then `.bak2`, ...) before writing the new one; an identical file
is left untouched.
The portable FS-UAE launcher updates moved paths with its existing backup workflow.
Both FS-UAE launchers now use every drive listed in `build.json`. A missing required
world disk stops configuration instead of silently launching an incomplete world.


Official homepage and downloads: [WinUAE](https://www.winuae.net/).

## Current Windows checkpoint, 2 October 2026

The native Windows asset-free test image booted successfully in WinUAE 6.0.3
with an owned complete A1200 Kickstart 3.1 ROM. The reference profile is **2 MiB
Chip RAM, 32 MiB Z3 Fast RAM, 68040 with internal FPU and JIT**, fastest possible
CPU speed, AGA/PAL and 24-bit addressing disabled. The subsequent full Windows-built HDF also reached the main menu, played the
opening and entered the prison scene with Jiub; name entry and menu input worked,
and a clean exit returned to AmigaDOS. See the
[Windows validation record](history/validation/VALIDATION-WINDOWS-2026-10-02.md) for the limited smoke-test scope.

The first Windows-generated test image failed on its AmigaDOS startup script
because it contained CRLF line endings. Writing LF fixed the test-image boot;
this was a builder defect, not evidence of incorrect emulator settings. Historical
maintainer configuration issues (RAM capacity, split ROM selection and real CPU speed)
are described below and should not be confused with this defect.

## Start directly from PowerShell

WinUAE accepts `-f <config.uae>` (also `-config=<config.uae>`) and repeated
`-s key=value` overrides. Load a private preset containing the owned ROM and a
working HDF copy, then put overrides after `-f`:

```powershell
& 'C:\Program Files\WinUAE\winuae64.exe' `
  -f 'C:\path\to\my-amiwind.uae' `
  -s use_gui=no -s cpu_speed=max
```

Replace the example config path with your saved private preset. `use_gui=no`
starts emulation without the configuration dialog; the emulator window still
opens. Individual ROM, RAM and disk settings can also be passed with `-s`, but a
saved preset makes the complete tested configuration easier to reproduce.
The upstream [command-line parser](https://github.com/tonioni/WinUAE/blob/master/main.cpp)
implements these options. The installed WinUAE documentation also describes
`-f` and `-config` under Command Line Parameters.

## Public versioned preset

Prefer the matching configuration generated beside your HDFs: it mounts the
complete verified disk list. For manual setup, load
[AmiWind-v0.0.48-WinUAE.uae](../resources/emulators/AmiWind-v0.0.48-WinUAE.uae)
from WinUAE's Configurations panel. It sets the development machine below and
opens the GUI. It deliberately leaves the ROM path empty and mounts no disk.
In ROM, select your complete licensed A1200 Kickstart 3.1 ROM. In CD & Hard
drives, add every HDF listed in your build summary as an RDB hardfile on the
UAE controller, with the boot disk first. Save a private configured copy and Start.
If you attach the HDFs to the A1200 IDE port instead, the drive files must be
whole IDE cylinders; the builder pads them (see
[Drive size and IDE cylinders](STORAGE.md#drive-size-and-ide-cylinders)).

To produce the playable HDF, follow the [Linux](LINUX_BUILD.md) or
[Windows / WSL build guide](WINDOWS_BUILD.md) with your own Morrowind files.
The public source ZIP contains the preset, not a playable HDF or Kickstart ROM.
The separate `AmiWind-v0.0.27-dry-run.hdf` boots only to a test notice.

The preset contains no personal Windows paths, device identifiers, ROMs or
game data. Its description and filename identify the development version.
The preset describes the WinUAE 6.0.3 reference configuration. The current
Windows smoke-test scope is recorded above; earlier Linux execution tests used
FS-UAE 3.1.66. Neither establishes stock A1200 speed. See [v0.0.16 validation](history/validation/VALIDATION-v0.0.16.md)
for the tested machine and scope. Historical startup thresholds and maintainer
reports remain below for comparison.

The v0.0.23-dev2 preflight requires 14 MiB free Fast RAM before loading the
engine, including a contiguous 11 MiB heap plus 16 bytes for alignment. The
expanded town and interiors use this larger heap; the hardware preset remains
16 MiB Fast RAM.
The historical 10 MiB contiguous threshold falsely rejected a usable fragmented
pool; it is distinct from the current measured heap requirement. Type `amiwind` at the DOS prompt
to restart; run `AmiWindCheck` separately for diagnostics. Historical private
checkpoints used the tested KS3.1 ROM; supply your own licensed copy. The current
public source and private stable playtest package do not include a ROM.

## 68060 presets

[AmiWind-68060-WinUAE.uae](../resources/emulators/AmiWind-68060-WinUAE.uae) (an A1200 with a 68060, JIT)
and [AmiWind-68060-A4000-WinUAE.uae](../resources/emulators/AmiWind-68060-A4000-WinUAE.uae) (an A4000
with a 68060 and 128 MB of Fast RAM, like our first tester's machine) are the 68040 reference preset with
the CPU and memory changed; not checked in WinUAE by the developers. The game disk needs your
`68060.library` ([FPU support library](FPU_SUPPORT_LIBRARY.md)) and then starts its 68060 engine
([68060](68060.md#both-engines-on-the-game-disk)).

## Mouse works, but WASD cannot move at initial spawn

Dev3's nominal player start overlaps converted collision. The maintainer escaped
with noclip; a fresh native test reproduced the same lock. Dev4 finds grounded
standing space with room to step in every direction. Use the new image, keeping
your working ROM. For the old image: F10, `noclip`, close the console, move clear
of the obstruction, then toggle `noclip` again. This is a workaround, not a key
binding fix. See [checkpoint-011](history/checkpoints/CHECKPOINT_011_VALIDATION.md).

The maintainer resolved the reported ROM/flicker startup issue with their correct
licensed ROM. Its effective checksum is not yet recorded. The packaged test ROM
has been byte-checked against the earlier package and has a valid checksum; no
ROM modification is part of dev4.

## “Error validating AMIWIND / Block 1146049281 out of range”

The earlier image builder wrote `DOS1` into a reserved legacy root-block field.
Its numeric value is exactly the reported block number. A dirty-bitmap copy of
the shipped dev2 image reproduced the requester; correcting this field allowed
the same native filesystem to revalidate. A clean ZIP extraction postpones that
failure but retains the defective metadata. Use the corrected dev3 image.

This does not establish what originally dirtied the maintainer's volume. See
[diagnosis and targeted copy repair](FILESYSTEM_REVALIDATION.md). Keep the
original archive; never attempt repair on the only copy. This repair does not
require changing the known-working ROM or increasing memory.

## Reference settings and historical v0.0.10 / checkpoint-008 record

Start with the A1200 Quickstart template, then customize it. The **4 MB Fast
RAM expanded** preset is too small for this build. A profile name containing
"040/FPU+JIT" does not change any hardware settings.

| Panel | Setting for the reference configuration |
| --- | --- |
| Chipset | AGA, A1200, PAL; both Cycle-exact boxes off |
| CPU and FPU | 68040; CPU internal FPU; MMU none; 24-bit addressing off |
| CPU speed | Fastest possible |
| JIT | On; 8 MB cache; FPU support on |
| RAM | 2 MB Chip; Z2 Fast none; **Z3 Fast 32 MB**, the safe minimum for the whole game (since 23 October 2026; 128 MB from 21 October, 16 MB before); more is used automatically; 16 MB still starts with a warning and loads more often |
| Other RAM | Slow, Processor slot and 32-bit Chip: none |
| ROM | Complete extracted A1200 KS3.1 or KS3.1.4 ROM; see hashes below |
| CD & Hard drives | New HDF, UAE controller, RDB autodetection; eject floppy images |
| Input | Mouse on port 0; no keyboard joystick mapping consuming movement keys |

The JIT cache is host-side translation storage. Increasing it does **not** add
Amiga Fast RAM. `chipmem_size=4` in a UAE text config means 2 MiB Chip; the unit
is 512 KiB. `z3mem_size=16` means 16 MiB Z3 RAM. Z3 RAM is the emulator reference
arrangement, not an expansion available inside a stock A1200. The profiles written
with a build (`AmiWind-vVERSION-WinUAE.uae`) have `z3mem_size=32` (32 MiB, the safe minimum
for the whole game) since 23 October 2026 (`z3mem_size=128` from 21 October); `z3mem_size=16`
still starts, with a warning at boot ([why 32 MB](REAL_HARDWARE.md#why-32-mb-of-fast-ram)).
Another size (16 MiB, 64 MiB, 128 MiB, 256 MiB, 512 MiB, 1 GiB, 1.5 GiB or a custom size) is a
launcher choice: see [Fast RAM](FS-UAE-LAUNCHER.md#fast-ram) for the sizes WinUAE and
FS-UAE can make and the keys written (`z3mem_size`, `z3mem2_size`, `z3mem_start`).

Save the customized profile under a new name, restart the emulation from that
saved profile, and do not reapply a Quickstart preset afterward. Browse to the
ROM and HDF if paths in a supplied profile differ from your extraction folder.
Use a working copy of the HDF. Choose Escape > Exit, confirm, and wait at the DOS prompt
before closing the emulator.

The startup now prints `Loading AmiWind v0.0.10...`, checks CPU/FPU, OS version,
AGA and actual available memory, and stops with return code 20 if unsuitable.
It prints installed, free and largest contiguous Chip/Fast pools in KiB.
The conservative gate requires an approximately 2 MiB installed Chip pool,
512 KiB free Chip (256 KiB contiguous), 12 MiB free Fast and a 10 MiB contiguous
Fast block before loading the engine. These are startup budgets, not measured
minimum game requirements. Use the 2/16 MiB reference for this checkpoint.
The check does not certify FPU instruction emulation, disk speed or frame rate.

### ROM selection

The maintainer package supplies two complete, previously tested ROM files:

| File | Revision | SHA-256 |
| --- | --- | --- |
| `roms/kickstart-3.1-a1200.rom` | 40.68 | `6d43840d4099a74170ea0f0425b6257c3891ebcaa39c4d1840075a9ab22b5707` |
| `roms/kickstart-3.1.4-a1200.rom` | 46.143 | `f797db0b99856d9c8219ee1f11e16285fd7dbdc0cbca2e149befd3a3986eb007` |

Use the complete emulator ROM directly. Physical ROM-programming `-lo.bin`
and `-hi.bin` files require the correct reconstruction; a ZIP-member path alone
does not establish which effective ROM an emulator ultimately loaded. A reported
crash while selecting a split file is not proof that the ROM caused it.
No ROM bytes are included in public source. The AGA engine requires KS3.1+
under this checkpoint's guard; the KS1.3 A500 demo remains separate.

### Failure report from 27 September 2026

Two user-supplied configs identify WinUAE 6.0.3. One had 4 MiB Z2 Fast and no Z3
RAM; the other had 16 MiB Z3 Fast. Both selected a split ROM member, real CPU
speed, JIT cache 16 MiB and 040/internal FPU. Do not describe both as low-memory
configs: the second already had the requested capacity.

The exact `80000027` requester was reproduced in FS-UAE by reducing v0.0.9 to
2 MiB Chip + 4 MiB Fast. The 16 MiB case, including its 0x40000000 Z3 mapping
and real CPU speed, rendered the town with the complete KS3.1.4 ROM in FS-UAE.
The maintainer subsequently reported that v0.0.9 loaded in WinUAE 6.0.3 after selecting
the complete bundled KS3.1 ROM with 16 MiB Z3 RAM. The submitted "Tester 2"
configuration still had `cpu_speed=real`; the maintainer reported severe audio
repetition/breakup and low speed. Set CPU and FPU > Fastest possible and restart.
The maintainer then selected Fastest possible and reported that it ran OK. This is
a maintainer-reported v0.0.9 result, not a local WinUAE run or a quantitative audio
certification. v0.0.10 remains locally tested with FS-UAE.

Paula DMA plays a looping buffer that the game loop must refill. A late frame
can replay stale samples even when the file is successfully streamed from disk.
The hardware gate does not solve that scheduling problem. Future lower-speed
work must measure worst frame time and audio deadlines separately, then improve
mixer servicing/queueing; simply making the HDF larger does not supply CPU time.

FS-UAE 3.1.66 is the locally tested emulator. WinUAE profiles are corrected
configuration guidance, not a claim of a local WinUAE validation run. Record
WinUAE's About/version, saved `.uae`, selected image version and preflight output
with any subsequent report. Full test details are in CHECKPOINT_008_VALIDATION.md.

## Preserved A500 v0.0.6 setup

This is setup guidance, not a claim of a WinUAE validation run. The release was
tested with FS-UAE 3.1.66 on Linux; exact effective settings and ROM identity are
in OPENING_VALIDATION.md. Record your WinUAE version from its About dialog when
reporting a result, and save the configuration used.

1. Extract the private ZIP fully. In WinUAE choose the A500 profile with
   Kickstart 1.3 and 512 KiB Chip + 512 KiB slow expansion RAM.
2. Select `roms/kickstart-1.3-a500.rom` from the demo folder in the ROM settings.
   If the Quickstart ROM list is empty, point System ROMs at that extracted
   directory and rescan. An outer ZIP containing more ZIPs is not a ROM file.
3. Confirm 68000, stock speed, compatible/cycle-exact operation, PAL and OCS.
   Disable JIT, Fast/Z3 RAM, RTG and immediate blits. Use the normal mouse on
   port 0, and avoid a joystick keyboard layout that consumes WASD.
4. Add `MorrowindDemo-v0.0.6.hdf` with the UAE virtual controller and RDB/full-drive
   autodetection. It contains three 32 MiB OFS partitions plus the RDB area;
   DH0 is bootable. Its geometry is recorded in `build.json` (3073 cylinders,
   one head, 64 sectors, 512-byte blocks). Do not force the older plain-partition
   geometry. Eject floppy images for this boot. Do not select A1200 IDE for this test.
5. Click inside to capture the mouse. Enter opens the filled terrain; WASD moves,
   mouse looks, left Shift runs, Tab switches filled/wireframe, 1/2/3 select fog
   distance and Escape restores AmigaDOS and prints frame counters. Opening-only mouse
   controls are left button for the next still and right button to exit.

F6/F7 select complete tracks. Music is streamed; geometry and the voice are
preloaded. The recorded emulator results do not establish physical-HDD speed.
Keep the ROM, images, converted assets and private ZIP private. The source tree
and its public docs contain only ROM metadata, not ROM bytes.

Configuration option reference: the emulator project's
[configuration implementation](https://github.com/tonioni/WinUAE/blob/master/cfgfile.cpp).

On exit, wait at least 10 seconds at the DOS prompt before shutting down the
emulator. The runtime writes `MWBOOT:MWPROFILE.BIN`; the filesystem may still
have buffered metadata after the program returns.

## Audio snapping investigation

Local v0.0.27-rc1 playtesting reported occasional snapping in WinUAE, while the
maintainer did not hear the same symptom in earlier Linux FS-UAE runs. This does not
isolate the engine, emulator backend or host audio driver. The reference config
uses `sound_max_buff=16384`; a separate local A/B config tries `32768`. A larger
buffer trades response latency for more buffering; improvement remains unverified.
Compare the same track/scene and note whether snaps coincide with map loads.
The game audio pipeline and Linux preset are unchanged by this experiment.
WinUAE parses this setting in its [config source](https://github.com/tonioni/WinUAE/blob/master/cfgfile.cpp)
and applies it in its [Windows audio backend](https://github.com/tonioni/WinUAE/blob/master/od-win32/sounddep/sound.cpp).
