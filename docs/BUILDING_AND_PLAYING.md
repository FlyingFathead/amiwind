# Building and playing

_Last updated with AmiWind v0.0.77-dev6 (28 December 2026)._

How to build AmiWind from your own Morrowind copy and run it in an emulator. The short version is in the [README](../README.md#build-it-from-your-own-morrowind).

**Native Windows entry point (experimental):** `build.cmd` or `build.ps1`.
Start with `.\setup-windows.cmd -Plan`, then `.\setup-windows.cmd -Yes`, and follow the
[Windows setup guide](WINDOWS_BUILD.md). Windows and Linux share the Python
build pipeline. Earlier native Windows full conversion and WinUAE game-entry
checks passed; experimental reliability limits remain. The published v0.0.27
passed Linux/Windows launcher CI, Docker builder CI and the source/asset-free
build job. See the [release notes](releases/notes/RELEASE-v0.0.27.md) for the scope of each
check; these results do not certify a full v0.0.27 gameplay run on either host.

**Quickest way to compile on Ubuntu/Debian Linux (or Ubuntu under WSL):**

```sh
./build.sh --autoinstall
```

**Easiest way to build and run on Linux:** install [FS-UAE](https://fs-uae.net/),
then point the command at your own **A1200 Kickstart 3.1 ROM**:

```sh
./build.sh --autoinstall --autorun-fs-uae \
  --kickstart-file "/path/to/your/kickstart-3.1-a1200.rom"
```

Every finished build also writes, beside the HDF, `AmiWind-FS-UAE-launcher.py`
(run it: it asks for your ROM once and starts FS-UAE), `AmiWind-v<version>-FS-UAE.fs-uae`
and `AmiWind-v<version>-WinUAE.uae`. Without `--kickstart-file` the two configs carry a
placeholder ROM setting to fill in; see [WinUAE setup](WINUAE.md) and the
[FS-UAE launcher](FS-UAE-LAUNCHER.md).

The example ROM path stands for your own ROM file, or for a directory that
contains ROMs. The builder checks FS-UAE and the ROM before setup, fills in the
ROM and HDF paths of the [documented preset](FS-UAE-PLAYTESTING.md), and
launches the finished image. Without `--kickstart-file`, it looks for
`~/.roms/kickstart-3.1-a1200.rom` in your home directory, and then for a file
directly in `~/.roms/` with the known SHA-256. If it still has no ROM, it
**asks for a file or directory**. In a directory it picks the file whose
checksum matches; a different ROM chosen by name is accepted with a warning
that compatibility is unverified. A run without a terminal stops with
instructions when no ROM is selected. ROMs are never downloaded or included.

Next, the tool asks for your Morrowind installation and shows the dependencies
it proposes to install. Once you confirm, it reuses what is already installed,
fetches the missing pinned SDK and map tools, builds the reference QuakeC
compiler if needed, sets up its own Python environment and carries on into the
build. APT may also ask for your sudo password and to confirm packages.
`--autoinstall --plan` shows the setup steps without installing anything.

Start with [Linux build instructions](LINUX_BUILD.md) or
[Windows host options](WINDOWS_BUILD.md). Native Windows/MSYS2 has completed a full
conversion and WinUAE game-entry smoke test; its reliability limits remain
[documented](WINDOWS_BUILD_ROADMAP.md). The Linux Docker builder on WSL 2 has
also completed full conversion and verified HDF assembly. These are separate
host validation results; Linux remains the established build foundation.
The tool accepts your Morrowind installation root, checks required file sizes
and known SHA-256 hashes, and reports dependency versions. Build outputs default
to ignored `out/`.

```sh
./build.sh --install-dependencies --plan
./build.sh --versions
./build.sh --check
```

These commands preview setup and check prerequisites. Follow the linked build
guide to install the required tools and build the playable HDF.

With `--reuse-from` or `--reuse-all-available`, `--check` also runs the build's first-minute reuse stop and exits with
code 6 and its `STOP` lines when the build would stop there. In a build folder that holds earlier builds, a plain
`--check` plans the default reuse (below) the same way, with its stops as notices, and prints what the build would ask.
A full build's image step stops early, with a named
cause, on a staged file of an unknown format, a bracket fungus floating away from its tree and an actor shortfall
against the original: [the checks at the image step](BUILD_PROFILE.md#the-checks-a-contributor-meets-at-the-image-step).

**When a build fails:** send the file `logs/BUILD-REPORT-<run>.txt` from the build workspace (`out/logs/` by default;
the build prints where it is). It starts with a summary of the environment (operating system, container, Python against
the reference, cores, memory, free space; on Linux, macOS and Windows alike) and holds what failed with the stage's own
log, every setting, the versions, which copy of the game data and the stage plan in one file, and it stays on your
computer until you send it ([when a build fails](LINUX_BUILD.md#when-a-build-fails)). A Docker build's helper copies
it into its results folder.

**When a build stops or runs out of memory:** do not start over and do not delete the build folder. Run the same
command again, from the same folder: every finished stage and unit is taken back (by default from v0.0.67; with
v0.0.66 or older add `--reuse-all-available`). The build's last lines say why it stopped, give that command ready to
copy and what to change first (for memory: about half the workers with `-j`, or swap and more memory for the stages
whose main process holds it). The whole answer, with the measured memory a build needs:
[the build stopped or ran out of memory: what now?](LINUX_BUILD.md#the-build-stopped-or-ran-out-of-memory-what-now).

**Build speed:** `--jobs N` sets the exact worker count. While a build runs,
`./build.sh status out/build/NAME` shows its progress, the cores in use and an
ETA; afterwards `./build.sh profile report|compare|optimize out/build/NAME`
shows where the time went and what to parallelize next. A rebuild in the same build
folder reuses unchanged stages by default (below); `--reuse-from RUN` names one earlier
run. See
[performance options](BUILD_PROFILE.md#performance-options). `--clean` builds the
way a first-time user does (no earlier run, an empty cache), and `--public-defaults`
refuses options a public user would not have: see
[clean builds](BUILD_CACHE.md#clean-builds-and-public-defaults). The numbers of
every build and gate can be kept in one database for comparisons across runs:
[perf database](PERF_DATABASE.md).

**Building again after an update:** after `git pull`, run the same build command in the
same build folder. When the folder holds earlier builds, the builder reuses every stage
they hold unchanged, by default, and makes again only what changed; every reused file is
checked by its SHA-256. A stage after one whose outputs changed is still reused when it read
none of the changed files (when that holds and when it does not:
[build cache](BUILD_CACHE.md#an-earlier-stage-with-other-outputs-what-the-stage-read-v0076-dev4)).
In its first minute it lists each stage with the earlier build it
comes from (its version and date), or why it is made again, and in a terminal it asks once:

```text
Found N earlier builds in this build folder: M of T stages can be reused unchanged. Reuse them? [Y/n]
```

Enter means yes; without a terminal the answer is yes. At its start and in
its end summary it says how many stages and units came from earlier builds and from which.
If something in the game then looks wrong or unstable, build once from scratch in a new
build folder: `./build.sh --clean --workspace ../amiwind-clean` (Windows:
`.\build.cmd --clean --workspace ..\amiwind-clean`), with the options you build with; the
notice says how long the last build of that folder that ran every stage took. `--no-reuse`
runs every stage again for one build (their units still come from the build cache). See
[reuse earlier builds by default](BUILD_CACHE.md#reuse-earlier-builds-by-default).

**Disk space:** every build keeps its run folder and adds to the build cache, so
the workspace grows with each release you build. When the build disk is 80 % full
or more, the build prints a `[disk] WARNING` line naming the garbage collector:
`python tools/build_gc.py plan out` lists what has expired (old release
series, finished scratch, cache objects nothing uses any more) and deletes nothing.
The plan is a report and authorises no deletion, by hand included; the
collector's deletion is closed in this release. See
[free disk space](BUILD_CACHE.md#free-disk-space).

### What a build costs: time and machine

Plan for a first build to take hours and to use the whole machine.

| Kind of build | Measured time | What it means |
| --- | --- | --- |
| First build from scratch (`--clean`, nothing reused, empty cache) | about 265 minutes (4 h 25 min) for v0.0.57; 323 minutes for v0.0.51 | Every stage runs. Measured with up to 24 cores and 44 GiB of memory on a 12-core / 24-thread desktop CPU with 64 GB of RAM. |
| Rebuild that reuses earlier builds (the default in a build folder that holds them, or `--reuse-from`) | from about 8 minutes to two hours; full builds up to v0.0.61 took 20 to 75 minutes; the v0.0.62 full build took hours more, because the new character bake costs more per character and a change of the bake code bakes every character again (room batches about 2 h 40 min, actor library about 40 min, the image step's player bodies over 35 min) | Only the stages whose inputs changed run again. The time depends on what changed: a version label alone is cheap, a change to the CHIM world, the models or the character bake is not. |
| Smaller test build ([MiniWind](MINIWIND.md)) | minutes: 3 to 25 minutes for recent ones, reusing a previous run | One spot of the world instead of the whole island. |

Why the difference: every stage is keyed by its inputs (your game files, the
builder's source and the options). A stage whose inputs have not changed is taken from
the earlier run or from the build cache instead of being built again, so a rebuild pays
only for what changed. A from-scratch build has nothing to take. The result is the
same either way: the v0.0.57 from-scratch image matched the image built with reuse
file by file, apart from build records such as run names, times and cache states.

Times scale with the number of cores: the heavy stages (the CHIM world, the rooms, the
NPC gallery and the open-world terrain) run in parallel, and the figures above come
from 24 cores. With fewer cores expect proportionally longer builds; `--jobs N` sets the
worker count, and `./build.sh status out/build/NAME` shows the cores in use and an ETA.
The disk grows by one run folder per build, see the disk space note above.

**Memory:** the figures above used up to 44 GiB. 16 GiB of RAM is not enough today for
a whole build: a tester's build on a machine with 15 GiB of RAM and 14 GiB of swap
ran out of memory and stopped after about 38 hours
([BUILD-CHIM-MAIN-MEMORY-46](bugs/BUILD-CHIM-MAIN-MEMORY-46.md)). The v0.0.66 from-scratch
build peaked at 43.7 GiB with the CHIM world stage (25.1 GiB, 24.1 GiB of it in one
process) and the room batches running side by side, so a 32 GiB machine needs swap for
the difference for now ([measured per stage](LINUX_BUILD.md#the-build-stopped-or-ran-out-of-memory-what-now);
[BUILD-TESTER-32GB-OOM-67](bugs/BUILD-TESTER-32GB-OOM-67.md)). The least memory a
whole build needs is still being worked out (plan item PLAN-16GB-CHECK); until it is
measured, no smaller figure is promised.
A normal build includes everything the release ships; no extra option is
needed. From v0.0.33 the default builder is CHIM, with Balmora and Seyda Neen on
CHIM, both converted from your own data (from v0.0.35 the recorded v0.0.31
Seyda Neen maps, `--seyda-recorded DIR`, are optional and NOT RECOMMENDED since v0.0.31:
the default converts Seyda Neen from your data; which Seyda Neen an image holds:
[docs/LINUX_BUILD.md](LINUX_BUILD.md#which-seyda-neen-is-in-my-build); what fills the disk images and
where their size is going: [docs/IMAGE_SIZE.md](IMAGE_SIZE.md)), and `--builder legacy`
still builds the old way (see
[builder types](chim/build_guide/BUILDER_TYPES.md)). The Vivec Arena preview
of v0.0.32 is withdrawn from v0.0.33 (`--extra-town vivec_arena` still builds it
for testing). Options that leave shipped content out are for debugging only and
say so; see [shipped towns](LINUX_BUILD.md#shipped-towns-default).
For a quick Balmora-only playtest image (a private test, never a release), add
`--miniwind` or a ready-made sandbox such as `--miniwind-balmora-exterior`; see
[MiniWind: the test ground](MINIWIND.md) and the
[build type reference](MINIWIND_PLAYTESTER.md).
For quick test builds of one spot (fewer videos, voices, rooms or NPCs), see the
[CHIM build guide](chim/build_guide/README.md).

Update (v0.0.44): the default CHIM areas are Balmora, Seyda Neen and the whole city of Vivec, and the exterior cells
between them are CHIM region frames; every exterior cell of Vvardenfell is on CHIM since v0.0.43.

**FPU support library (optional, your own copy):** a real 68040 or 68060 needs
`68040.library` or `68060.library` for the rare FPU cases its hardware does not
handle. Add `--amiga-libs DIR` with a folder from your own Workbench or
accelerator installation; the builder copies the library into `LIBS:` on the
boot disk and opens it at start-up. Without it the build continues and the boot
check shows a warning. AmiWind never includes the library; see
[FPU support library](FPU_SUPPORT_LIBRARY.md).

### Run AmiWind in an emulator

Already have a playable HDF? Copy
[`AmiWind-FS-UAE-launcher.py`](../tools/AmiWind-FS-UAE-launcher.py) beside it and run
`python3 AmiWind-FS-UAE-launcher.py`. It suggests the newest version, remembers
your ROM, checks its checksum and configures FS-UAE. Use `--yes` for immediate
subsequent launches. See the [launcher guide](FS-UAE-LAUNCHER.md).

The FS-UAE autorun command above handles configuration and launch automatically.
For manual setup or WinUAE, use the guides and steps below.

| Emulator / official homepage | Host platforms | AmiWind setup | v0.0.48 preset |
| --- | --- | --- | --- |
| [FS-UAE](https://fs-uae.net/) | Linux, Windows, macOS | [FS-UAE guide](FS-UAE-PLAYTESTING.md) | [Download/view `.fs-uae` preset](../resources/emulators/AmiWind-v0.0.48-FS-UAE.fs-uae) |
| [WinUAE](https://www.winuae.net/) | Windows | [WinUAE guide](WINUAE.md) | [Download/view `.uae` preset](../resources/emulators/AmiWind-v0.0.48-WinUAE.uae) |

1. Build the current source from your own Morrowind installation using the guide
   above. Keep every HDF listed in the build summary together. The source ZIP
   contains tools and templates; playable images are private build outputs.
2. Install an emulator from its official homepage above. Prefer the matching
   configuration generated beside your HDFs: it lists every required disk. The
   v0.0.48 presets above provide a starting point for manual setup.
3. Follow the matching setup guide to select your licensed **A1200 Kickstart
   3.1 ROM** and all the built HDFs. WinUAE uses RDB hardfiles on the UAE
   controller; FS-UAE uses the ROM and HDF paths in its configuration file.
4. Start emulation and click inside the window to capture the mouse. Use
   **WASD** to move and the mouse to look; see [controls and setup](AGA_BUILD.md).

The presets use A1200/AGA, 68040 with FPU, 2 MiB Chip and 32 MiB Z3 Fast RAM, the
safe minimum for the whole game (since 23 October 2026; 128 MiB from 21 October, 16 MiB
before; more is used automatically; 16 MiB still starts with a warning and loads more
often, see [Fast RAM](FS-UAE-LAUNCHER.md#fast-ram)), with JIT and maximum CPU speed. The v0.0.16 playable image was tested with
FS-UAE 3.1.66 on Linux. The Windows checkpoint reached the game in WinUAE 6.0.3
using this hardware profile; see the [test scope](history/validation/VALIDATION-WINDOWS-2026-10-02.md).
The public [dry-run build](CI_DRY_RUN.md) contains no game assets or ROMs
and boots to a test notice; it is not the playable demo.

The presets of a release are named after it, `AmiWind-vX.Y.Z-FS-UAE.fs-uae` and `AmiWind-vX.Y.Z-WinUAE.uae`; the
newest release's notes name them.

**Model seam checks.** Right after each stage that makes actor models (the actor library, the room batches, the towns), the builder checks them against their originals with the outer-hull check: a model whose file differs from its row in `config/outer-hull-baseline.json` is measured, and one that fails the check and is worse than its row (a new gap, a thinner limb, less of the original's surface) stops the build, every such model listed. `--actor-hull-stop` sets the mode: `ratchet` (the default), `fail` (every model measured, every failing one stops; hours for a full build) or `warn` (printed only). The bake's own seam check of the named NPC bakes follows `--mesh-seam-stop` (default `warn`, against `config/mesh-seam-baseline.json`). The build receipt records both. Details: [How AmiWind reduces a model](MODEL_REDUCTION.md), section 7.

**Reduction methods side by side (test builds only).** `--actor-methods 5,6` bakes the actor library's listed models
again with the named reduction methods (`--actor-methods-models` picks the models) and puts the copies into the image
beside the usual ones; in the NPC gallery the keys 1 to 9 or `dbg npcgallery method N` switch the model on show to
method N. Without the option nothing changes. Details: [How AmiWind reduces a model](MODEL_REDUCTION.md), section 10.
