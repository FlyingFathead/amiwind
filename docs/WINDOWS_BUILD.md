# Windows build entry points and WSL notes

_Last updated with AmiWind v0.0.76-dev1 (22 December 2026)._

<!-- contents start -->
## Contents

- [Windows build and known issues](#windows-build-and-known-issues)
  - [Intermittent Python worker failure (unresolved, 2 October 2026)](#intermittent-python-worker-failure-unresolved-2-october-2026)
  - [Diagnostic interpretation and performance](#diagnostic-interpretation-and-performance)
- [Automated setup](#automated-setup)
  - [Version policy](#version-policy)
  - [Offline use](#offline-use)
- [Native Windows launcher](#native-windows-launcher)
  - [Required tools](#required-tools)
  - [Linux and Windows parity](#linux-and-windows-parity)
- [Preferred direction: native Windows/MSYS2](#preferred-direction-native-windowsmsys2)
- [Fallback: Ubuntu under WSL2](#fallback-ubuntu-under-wsl2)
- [WSL fallback resources and first checkpoint](#wsl-fallback-resources-and-first-checkpoint)
- [Run the result on Windows](#run-the-result-on-windows)
- [Input checks without a full build](#input-checks-without-a-full-build)
- [Share a checksum inventory without sharing game data](#share-a-checksum-inventory-without-sharing-game-data)
  - [Historical WinError 206: bounded Windows image commands implemented](#historical-winerror-206-bounded-windows-image-commands-implemented)

<!-- contents end -->

**Linux is the established build baseline. Native Windows 11 building is
experimental.** A complete conversion of the then-current recipe and verified HDF, followed by WinUAE game
entry, passed on 2 October 2026 after correcting/retrying image assembly.
See [the validation record](history/validation/VALIDATION-WINDOWS-2026-10-02.md) for scope and timing.
Intermittent Python worker failures remain open; this success does not establish
that the Windows path is consistently reliable.
See [known issues and recovery limits](#windows-build-and-known-issues).

After a failed Windows run, its logs and validated caches are worth keeping,
and the next attempt uses a fresh run name. Run in the same build folder, the
next build takes every stage an earlier build there passed unchanged, by default,
as on Linux ([reuse earlier builds by default](BUILD_CACHE.md#reuse-earlier-builds-by-default));
`.\build.cmd --no-reuse` runs every stage again, and
`.\build.cmd --clean --workspace ..\amiwind-clean` builds from scratch in a new
build folder. How often a
retry succeeds is not known, and a retry that works is not a fix. Changes made
for Windows keep the Linux build path and its validation gates working.

When a build fails, send the one file `out\logs\BUILD-REPORT-<run>.txt` (the
build prints where it is). It starts with a summary of the environment
(Windows version, container, Python against the reference, cores, memory read
through Windows itself, free space) and holds what failed, every setting and
the versions. It stays on your computer until you send it; see
[when a build fails](LINUX_BUILD.md#when-a-build-fails).

`setup-windows.cmd` / `setup-windows.ps1` provision a native Windows environment.
`build.cmd` / `build.ps1` use the same `tools/build.py` pipeline as Linux.
Native Windows engine compilation and asset-free HDF creation passed locally
on 2 October 2026 with the reference SDK. The asset-free image also booted
to its expected notice in WinUAE. Full-game conversion, corrected image assembly and a prison-scene WinUAE smoke
test have now passed. The open issues and exact recovery scope remain below.

## Windows build and known issues

### Intermittent Python worker failure (unresolved, 2 October 2026)

Canonical record: [WIN-01 in the bug tracker](BUGS.md).

Native Windows full-conversion attempts have intermittently failed in Python's
`ProcessPoolExecutor`, while preparing interior, Balmora or Census BSP geometry:

```text
multiprocessing/queues.py: self._sem.release()
OSError: [WinError 6] The handle is invalid
concurrent.futures.process.BrokenProcessPool
```

This is a host asset-conversion failure. The Amiga engine compiler completed
successfully in the affected runs. Failures have occurred with 24- and 12-worker total budgets
(effective failing pools of 17 and 12 workers); excessive worker count has not been established as the cause. An
isolated 24-worker interior conversion, eight rounds of a 24-worker synthetic
geometry test, and five repetitions of the two affected Balmora regions at
12 workers passed. Those passes do not establish a fix or full-build success.

The root cause and a reliable workaround remain under investigation. A reduced
job count or a successful retry must not be described as a confirmed repair.
The later conversion and image-retry checkpoint reached the game in WinUAE,
as recorded in [validation](history/validation/VALIDATION-WINDOWS-2026-10-02.md);
that is not comprehensive gameplay validation.

Preserve the failed run's `build-state.json`, `build-summary.json` and stage
logs. Keep validated model caches; use a fresh `--name` for a new full build.
After cancellation, check for remaining workers from that build: Windows
stage termination has left child Python processes alive during diagnosis.
Close only identified build descendants, not every Python process on the host.
Do not bypass content or image-validation gates to obtain a successful status.

Linux's existing launcher, scheduler, worker-count logic and engine build are
unchanged from the cloned v0.0.25 baseline during this investigation. Any
process-management workaround must be Windows-specific. Shared archive-name
and LF-output fixes preserve Linux's existing formats; changed converter source
hashes invalidate older model-cache entries and require their regeneration.

### Diagnostic interpretation and performance

The confirmed failure point is the Python worker's local queue semaphore, not
the Amiga compiler. Worker startup, handle duplication/closure and possible
native-library interactions remain hypotheses. The [bug tracker](BUGS.md)
records the evidence and exact fix status for WIN-01 and the separate WIN-02
process-tree cleanup defect. Do not publish private diagnostic logs containing
local paths, usernames, machine identities or owned asset details.

Record actual pool sizes separately from the top-level `--jobs` budget. Pools
can be smaller because of task count or concurrent stage reservations, never
because of the CPU count: an explicit `--jobs N` is used exactly (one warning
when N exceeds the usable CPU threads). The scheduler rebalances running
stages: their pools shrink when another stage starts and grow when one
finishes (map tool threads keep their start value). CPU graphs alone cannot establish throughput or
identify a failure. Compare stage wall times, fresh models/second, cache hits,
active worker count and memory headroom for comparable workloads. Preserve
complete content, quality and validation gates when optimizing the builder.

One completed Windows gallery diagnostic used twelve workers: 3,551 models,
790 validated cache hits, 2,761 fresh conversions, zero failed conversions,
and 988 seconds in model processing. Including dependency/cache checks took
1,051.828 seconds. Final catalogue and payload validation passed for 7,107
files. This is a gallery-stage measurement, not a cold full-game build time
or individual visual acceptance of every model.

## Automated setup

From PowerShell or Command Prompt in the checkout:

```powershell
.\setup-windows.cmd -Plan
.\setup-windows.cmd -Yes
.\build.cmd --versions
.\build.cmd --dry-run --jobs 4
```

The first command previews without requiring Python, downloads or writes.
`-Yes` explicitly authorizes installation. `-ToolsDir C:\Projects\AmiWind\amiwind-tools`
selects a different external tools folder; use a short local ASCII path without
spaces as recommended by MSYS2. The Amiga SDK installer may request Windows
administrator approval. Other than installer registration/shortcuts and normal
OS temporary/cache locations, tools and build data stay in the selected tree.
The script does not change firewall policy or global PATH.

Setup verifies cached/downloaded installers by size and SHA-256, checks the
Python Software Foundation signature during online installation, installs the
managed Python/MSYS2/SDK, provisions Python packages, installs map tools and
FFmpeg, and builds QCC from the same hash-pinned sources as Linux. It retains
licences, tests both QuakeC hands variants and the synthetic TES3 NIF reader,
then records tool hashes and versions in `TOOLS/windows-setup.json`.

### Version policy

`config/windows-toolchain.json` records **fresh-install defaults**, including
the tested SDK release, Python installer, Python package constraints and verified
download hashes. The SDK release matches Linux's `fetch_toolchain.SPEC`; QCC
revision/file hashes and dependency requirements are imported from shared code.
Update these defaults deliberately with both host checks, not floating URLs.

An existing Python environment satisfying the shared requirements is reused and
its actual package versions are cached; fresh environments use the tested defaults.
Existing tools are not rejected merely for being older or newer. Older versions
emit an explicit warning naming the original reference version. Newer/different
versions are reported; compatibility checks and actual builds determine whether
they work. Existing managed FFmpeg is reused, including a newer version; if
absent, a pinned build from Gyan (linked by FFmpeg's official download page)
is installed. This script uses direct verified downloads, **not winget**.
Existing managed SDK binaries that differ from the default produce a warning.
Unsupported Python (<3.10), missing files, corrupted downloads, incompatible
dependencies or failed checks still stop setup. Existing source/tool directories
are not overwritten to resolve a conflict.

The Windows Python default is 3.12.10, the conventional installer used for this
checkpoint; the Linux reference is Python 3.12 (3.12.3 in the builder Docker
image). Since v0.0.76 an image build compares its whole toolchain with the Linux
reference at its start ([toolchain parity](BUILD_DEPENDENCIES.md#toolchain-parity)):
a native Windows toolchain differs from it (its FFmpeg, compilers and package
builds), so a native image build stops there, unless a development version is
built with `--allow-toolchain-difference`, whose image no release takes. The
[Docker builder](DOCKER_BUILD.md) builds on the reference toolchain on Windows.
The 3.12.10 default is a compatibility baseline, not a claim that it is the
newest security release. Likewise, MSYS2 packages are signed rolling packages, not a
globally reproducible lock: setup records their resolved versions and retains
their package cache. The tested source build reported 78 compiler warning lines.

### Offline use

After one successful online setup:

```powershell
.\setup-windows.cmd -Yes -Offline
.\build.cmd --dry-run --jobs 4
```

Keep `TOOLS/downloads` (installers, source archives, wheels and wheel checksums),
the provisioned `TOOLS/msys64` tree and its `var/cache/pacman/pkg` directory.
Offline setup verifies caches and installs Python dependencies using `--no-index`.
It never runs package-repository updates or downloads. It requires an already
provisioned MSYS2 tree; restoring a brand-new MSYS2 installation entirely from
cached packages is not implemented. Ordinary builds use installed tools offline.
Missing offline prerequisites fail with a specific path instead of accessing the
network. No game assets or ROMs are downloaded by setup.

## Native Windows launcher

Keep the checkout, tools and private game inputs separate under a common parent:

```text
C:\Projects\AmiWind\
  amiwind\          Git checkout
  amiwind-tools\    Python, venv, MSYS2, SDK and conversion tools
  builds\           Optional external build workspace
  GOG Games\        Owned installation (read-only build inputs)
```

From PowerShell in the checkout:

```powershell
.\build.cmd --help
.\build.cmd --host-plan
.\build.cmd --setup-python --plan
.\build.cmd --setup-python
.\build.cmd --dry-run --workspace 'C:\Projects\AmiWind\builds' --jobs 4
```

`--setup-python` explicitly installs packages using pip and then exits. Its
requirements come directly from the same `PYTHON_PACKAGES` tuple as Linux;
it creates `amiwind-tools/venv` without changing global Python packages.
`--plan` previews setup without writes. It does not install the native tools.
`--dry-run` actually compiles the engine and creates an asset-free notice HDF.
It needs the SDK and disk tools, but no game files, ROM, map tools or QCC.

You can invoke `build.ps1` directly if your PowerShell execution policy permits
local scripts. `build.cmd` uses Windows PowerShell with a process-local execution
policy and forwards its exit code; it does not change the saved execution policy.

### Required tools

1. **Official Windows CPython 3.10+**, including pip and venv. Start with the
   project's Python 3.12 series when evaluating package compatibility. Use a
   normal installation or `amiwind-tools/python/python.exe`. Do not use MSYS2's
   MinGW Python for the converter's Windows wheels. `AMIWIND_PYTHON` can select
   an explicit executable; otherwise the launcher checks the selected tools
   directory's venv/Python and then `py -3` or `python.exe` on PATH.
2. **[MSYS2](https://www.msys2.org/)** in `amiwind-tools/msys64`, or select its
   existing root using `--msys2 C:\msys64`. Complete its normal `pacman -Syu`
   update, reopening the terminal when requested, then install `make gcc` with
   `pacman -S --needed make gcc`. GNU make and its POSIX shell serve the shared
   engine Makefile; host GCC is for QCC. No global PATH edit is required.
3. **A Windows-hosted [AmigaPorts SDK](https://github.com/AmigaPorts/m68k-amigaos-gcc/releases)**.
   The Linux reference pins `v16.2-rc11`; select the corresponding Windows build
   if available and validate its layout. Set `--sdk PATH` or place it at
   `amiwind-tools/sdk`. Required files include `bin/m68k-amigaos-gcc.exe`,
   `bin/vasmm68k_mot.exe` and `m68k-amigaos/ndk-include/exec/exec_lib.i`, plus the
   SDK's linker, runtime libraries and any host DLLs. No Windows SDK archive
   or installer hash has been verified by this change. Do not use the Linux
   tarball on native Windows.
4. For a **full conversion**, provide ericw-tools 0.18.1 Windows `qbsp`, `vis`
   and `light` in `amiwind-tools/ericw/bin` (or use `--quake-tools`), Windows
   FFmpeg in `amiwind-tools/ffmpeg/bin` (or `--ffmpeg`), and DejaVuSansMono.ttf
   in `amiwind-tools/fonts` (or `--fallback-font`). Build the pinned reference
   QCC revision from the roadmap, including any documented portability patch,
   and select it with `--qcc`. Its bytecode must pass the shared VM checks.

After the asset-free compile and QCC checks succeed, the same pipeline accepts:

```powershell
.\build.cmd --data-files 'C:\Projects\AmiWind\GOG Games\Morrowind' --workspace 'C:\Projects\AmiWind\builds' --jobs 4
```

Use your actual installation path. `--jobs 4` is a conservative first trial,
not a measured recommendation for every machine. Keep all gallery/content
defaults and validation gates enabled. Test the resulting HDF separately in WinUAE.

**Free space (from v0.0.53).** A first build in a new workspace needs about
**58 GiB** free on the workspace's drive: the last known good build's measured
figure (`config/disk-footprint.json`, 44.3 GiB for v0.0.52) plus 30 %. A
workspace that already holds a passing build's caches and pool needs only the
run's share with the margin, and never less than 35 GiB. `build.cmd` checks
this first, right after reading its options, and each stage checks its own last
measured need before it starts; a short build stops with the numbers. The
minimum and the margin are `min_free_gib` and `disk_margin_percent` in
`config/build-defaults.json` (or `--min-free-gib` / `--disk-margin-percent`);
changing them rebuilds nothing. Under WSL the same check runs inside Ubuntu,
and the Windows volume holding the distro's virtual disk needs that room too.

### Linux and Windows parity

`.gitattributes` keeps text source files at LF on both hosts so source hashes
and shell scripts remain consistent, including when Git has `core.autocrlf=true`.

Build arguments, dependency requirements, conversion stages, image layout,
source version and validation gates remain shared. Windows adds only `--msys2`
and `--setup-python`; Linux retains `--autoinstall` and its APT/SDK provisioning.
Windows rejects Linux installation switches with a specific setup explanation; use `setup-windows.cmd -Yes` for Windows provisioning.
`--host-plan`, `--versions` and `--check-inputs` can run before MSYS2 is installed.

The CI host-contract matrix runs on Ubuntu and Windows, including real `.cmd`
and `.ps1` argument/exit-code tests on Windows. The existing Linux SDK/image CI
remains in place. This is launcher parity coverage, not evidence of a successful
Windows SDK compile, full game conversion or emulator boot.

## Preferred direction: native Windows/MSYS2

The native Windows/MSYS2 route uses the shared Python builder. Its dependency
setup, Amiga compilation, full conversion and recovered image/game-entry checks
passed at the dated checkpoint above; intermittent reliability limits remain.
For an initial read-only inventory, run `py -3 tools\build.py --host-plan`.
The inventory does not install dependencies or certify a working build.

WSL2 is an optional fallback if native Windows compilation proves troublesome.
The earlier rc5 proposal to try WSL2 first is historical. Native Windows and
Docker on WSL2 have separate full-build evidence; neither result is a complete
performance characterization or proof of reliable operation for every recipe.

## Fallback: Ubuntu under WSL2

Use these trial notes only when evaluating that fallback. WSL2 Ubuntu can reuse
the existing Linux dependencies and build recipes.
The notes below describe the separate Ubuntu-under-WSL2 route; a complete
full-game run through this specific route is not recorded here. Docker Desktop
with its WSL2 backend has completed a full conversion, as recorded in
[Docker validation](history/validation/VALIDATION-DOCKER-2026-10-02.md). See the
[v0.0.27 release notes](releases/notes/RELEASE-v0.0.27.md) for later source/CI evidence and limits.

1. Install Ubuntu using [Microsoft's WSL guide](https://learn.microsoft.com/windows/wsl/install).
   Choose a named distribution with `wsl --list --online`. For an Ubuntu 24.04
   trial, from administrator PowerShell: `wsl --install -d Ubuntu-24.04`.
   Restart if requested, finish Ubuntu first-run setup, and check that
   `wsl --list --verbose` reports version 2 for that distribution.
2. Extract the public source ZIP into your Ubuntu home directory and open a
   terminal in its `amiwind/` directory. Keep tools and build outputs in the
   Linux filesystem; you can read your existing Windows game installation.
   For repeated builds, an owned input copy inside WSL also avoids repeated
   cross-filesystem reads. This follows [Microsoft's filesystem performance guidance](https://learn.microsoft.com/en-us/windows/wsl/filesystems).
3. Run:

```sh
./build.sh --autoinstall
```

Enter your installed Morrowind folder when asked. For example, a Windows install
at `C:\GOG Games\Morrowind` is normally `/mnt/c/GOG Games/Morrowind` in WSL:

```sh
./build.sh --autoinstall --data-files '/mnt/c/GOG Games/Morrowind'
```

The Linux builder is designed to locate nested Data Files folders, check game
inputs, propose missing APT/Python/native dependencies and continue after approved
installation. That automatic path still needs complete WSL validation. Progress,
commands and per-stage logs stay visible; download failures report manual setup
information.

Supply your own installed Morrowind files; buy the game from
[GOG](https://www.gog.com/en/game/the_elder_scrolls_iii_morrowind_goty_edition) or
[Steam](https://store.steampowered.com/app/22320/The_Elder_Scrolls_III_Morrowind_Game_of_the_Year_Edition/).
The builder does not download the game or run its Windows executable.

Keep source, dependencies and generated output in separate sibling directories.
Use explicit `--tools-dir` and `--workspace` paths inside WSL; the final image is
`<workspace>/build/<run>/image/AmiWind-v<VERSION>.hdf`. `--autoinstall --plan` previews setup; `--autoinstall --dry-run`
builds only the asset-free notice image. See the [Linux guide](LINUX_BUILD.md)
for options and manual setup. Normal builds include the NPC gallery, the
world flora (trees and grass) and the harvestable mushrooms; `--no-npc-gallery`,
`--no-tree-sprites` and `--no-harvest` are for debugging only
([world flora default](LINUX_BUILD.md#world-flora-default),
[harvestable mushrooms default](LINUX_BUILD.md#harvestable-mushrooms-default)).

## WSL fallback resources and first checkpoint

Review [WSL Settings](https://learn.microsoft.com/en-us/windows/wsl/wsl-config)
(or `%UserProfile%\.wslconfig`) before a large build. The default RAM cap is 50%
of host RAM and is configurable; the default processor allocation includes all
Windows logical processors. This does not imply half the CPU or half the build
speed. Choose resource settings from available capacity and measured usage.
A full build of the whole game needs at least about 15 GiB of memory and swap
together, and about 34 GiB to run at full speed on 22 cores: set `memory=` (and
`swap=`) in `.wslconfig` to match, or the build says so in its first minute
([how much memory a build needs](LINUX_BUILD.md#how-much-memory-a-build-needs)).
Memory, CPU and swap settings affect all WSL2 distributions. If
restarting with `wsl --shutdown`, finish all WSL work first: it stops every
running distribution. Use `free -h`, `nproc` and `df -h` inside Ubuntu, and also
check free space on the Windows volume holding the distro's virtual disk.
The [roadmap](WINDOWS_BUILD_ROADMAP.md)
records the fallback conditions and remaining acceptance work.

From the source directory inside Ubuntu, first try a new asset-free run:

```bash
(
set -euo pipefail
bash build.sh --autoinstall --dry-run \
  --tools-dir "$HOME/amiwind-tools" \
  --workspace "$HOME/amiwind-tests" \
  --name "wsl-dry-run-$(date +%Y%m%d-%H%M%S)"
)
```

This requires no game assets or ROM. A passing result proves the selected
compile/test-image stages only. Then run the full conversion with the same tools
and an owned installation, a new name and no `--dry-run`. Record both results,
including the [completion summary](BUILD_OUTPUT.md). Native WinUAE testing is a
separate checkpoint; Windows FS-UAE autorun is not implemented by these commands.

## Run the result on Windows

Install [WinUAE](https://www.winuae.net/) and prefer the matching configuration
generated beside your images; it lists every required HDF. For manual setup,
use the [v0.0.48 template](../resources/emulators/AmiWind-v0.0.48-WinUAE.uae)
with the [WinUAE guide](WINUAE.md). If moving a WSL build to Windows, keep
`build.json` and all listed HDFs together, then regenerate or update their host
paths. Select your own **A1200 Kickstart 3.1 ROM** and save the private
configuration. The template includes the accelerated AGA/68040/FPU settings.
Compilation itself needs no ROM.

Alternatively, if Linux FS-UAE and GUI support work in your WSL installation,
you can request automatic configuration and launch:

```sh
./build.sh --autoinstall --autorun-fs-uae \
  --kickstart-file '/mnt/c/path/to/your/kickstart-3.1-a1200.rom'
```

Replace that example with a real WSL-readable file or ROM directory. `fs-uae`
must be on the Linux PATH. The launcher accepts a file or searches immediate
files in a directory for the recorded SHA-256; if no ROM is selected it asks
interactively. It fills both ROM and HDF paths in the generated config.
Missing FS-UAE stops before installation/conversion. WSL GUI autorun is untested;
see the [FS-UAE guide](FS-UAE-PLAYTESTING.md). No ROM is downloaded or included.

## Input checks without a full build

With Python 3.10+ installed, check inputs from PowerShell:

```powershell
py -3 tools\build.py --check-inputs --data-files 'C:\GOG Games\Morrowind'
```

Within WSL, Morrowind drive paths can also be translated by `wslpath`. Explicit
`--data-files` wins over discovery. Other editions or languages may differ from
the reference; see [input comparison](BUILD_DEPENDENCIES.md).

## Share a checksum inventory without sharing game data

This optional PowerShell command hashes every installed file and writes a CSV to
the Desktop. It reads the game folder without modifying it. Change `$root` for
your installation. The CSV contains relative paths, byte counts and SHA-256,
not file contents. It can help add an explicitly identified edition reference.

```powershell
$root = (Resolve-Path -LiteralPath 'C:\GOG Games\Morrowind').Path.TrimEnd('\')
$report = Join-Path ([Environment]::GetFolderPath('Desktop')) "Morrowind-GOG-GOTY-$(Get-Date -Format yyyyMMdd-HHmmss)-SHA256.csv"

Get-ChildItem -LiteralPath $root -Recurse -File -ErrorAction Stop |
    Sort-Object FullName |
    ForEach-Object {
        [pscustomobject]@{
            Path   = $_.FullName.Substring($root.Length + 1).Replace('\', '/')
            Bytes  = $_.Length
            SHA256 = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256 -ErrorAction Stop).Hash.ToLowerInvariant()
        }
    } |
    Export-Csv -LiteralPath $report -NoTypeInformation -Encoding UTF8

Write-Host "Saved: $report"
```

### Historical WinError 206: bounded Windows image commands implemented

An instrumented v0.0.25 Windows-port run passed all pre-image stages, including
the complete gallery and all 2,526 terrain regions. It then failed at image
packing with WinError 206: the xdftool command exceeded the Windows process
argument limit. The Windows-only batching correction passed focused file-readback
and regression checks, then passed full HDF validation and WinUAE game entry.
See [the exact successful checkpoint](history/validation/VALIDATION-WINDOWS-2026-10-02.md).
See [WIN-03](BUGS.md).
The original failed receipt remains failed; an image-only retry records its own
result. WIN-01 was not observed in this run and remains unresolved.
