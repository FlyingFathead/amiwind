# Dependency checks and reference versions

_Last updated with AmiWind v0.0.76-dev1 (22 December 2026)._

<!-- contents start -->
## Contents

- [The dependency check](#the-dependency-check)
- [Toolchain parity](#toolchain-parity)
- [Confirmed installation](#confirmed-installation)
  - [Time limits of the setup steps](#time-limits-of-the-setup-steps)
- [Version comparison](#version-comparison)
- [Game inputs and editions](#game-inputs-and-editions)
- [Original game inputs; remote-work archives are excluded](#original-game-inputs-remote-work-archives-are-excluded)
- [Proposed bundled reference compiler](#proposed-bundled-reference-compiler)

<!-- contents end -->

The full AGA build has three kinds of dependency:

| Source | Dependencies | Purpose |
| --- | --- | --- |
| Ubuntu/Debian APT | Python 3.10+, python3-venv, python3-pip, build-essential, FFmpeg, unzip, xz-utils, fonts-dejavu-core | Host scripts, compilation, audio conversion, extraction and diagnostic text |
| Python virtual environment | setuptools (PyFFI distutils compatibility), PyFFI, NumPy, Pillow, SciPy, fast-simplification, amitools | Models, geometry, images and Amiga disk filesystems |
| Separate public tools | AmigaPorts GCC SDK/vasm, ericw-tools, id Quake-Tools qcc | Amiga executable, BSP maps and QuakeC |
| Vendored in the repository | meshoptimizer 1.3 simplifier (MIT, `third_party/meshoptimizer`), compiled with the host C++ compiler (build-essential) the first time a build uses it | CHIM mesh method `meshopt+merge` ([mesh methods](chim/MESH_METHODS.md)) |

The terrain-only converter needs Python and the user's base game data. The
asset-free test image needs Make, the Amiga SDK/vasm and amitools; it does not
need game data, ROMs, FFmpeg, ericw-tools or qcc. See [CI and dry-run](CI_DRY_RUN.md).

## The dependency check

Every image build, and its `--check` and `--plan`, starts by checking that
everything it needs is there, before it reads the game files, a cache or a
model. It takes a second or two and checks:

- every Python package the builder imports, imported for real in the Python the
  build runs in, at a usable version: setuptools, PyFFI, NumPy, Pillow,
  fast-simplification, SciPy and amitools. The list is in
  `tools/build_dependencies.py`; `--autoinstall` and `--install-dependencies`
  install the same list, and a test fails when the builder starts to import a
  package that is not on it. Every package is pinned to its version in the
  reference manifest `tools/build-reference.json`; another installed version is
  a note here, and the [toolchain check](#toolchain-parity) right after this one
  stops the build. Pillow is pinned to 12.3.0 since v0.0.76: the scene
  palette's ice and dark red ramps were chosen on the palette made with that
  version's results. The palette's decoder, resampling and median cut are the
  builder's own since v0.0.76 and give those results with any Pillow; Pillow
  still remaps the textures and the light table onto the palette, and when its
  remap gives other results, the early check `scene-palette-ramps` stops the
  build before its first stage
  ([the ramps and the Pillow version](PALETTE_PER_AREA.md#the-ramps-and-the-pillow-version));
- every program and kit the stages call: `make`, the C and C++ compilers
  (`cc`, `c++`), `ffmpeg` and `ffprobe`, `xdftool` and `rdbtool` (from amitools),
  the Amiga cross SDK (`m68k-amigaos-gcc`, `vasmm68k_mot` and the system
  includes; the compiler is run once, since it needs its own libraries),
  ericw-tools (`qbsp`, `vis`, `light`), a QuakeC compiler, the console font
  `DejaVuSansMono.ttf`, and FS-UAE with `--autorun-fs-uae`.

When something is missing, the build stops there with one block that names
each missing item, what needs it, and how to install it, the builder's own
`--autoinstall` first. A first build on a machine without the tools prints, for
example:

```text
========================================================================
BUILD DEPENDENCIES MISSING: the build stopped before its first step; nothing was built.
Python: /usr/bin/python3 (3.14.4)

Python packages:
  - setuptools==84.0.0 (import setuptools): not installed; needed for PyFFI on Python 3.12 and newer (it provides distutils)
  - PyFFI==2.2.3 (import pyffi): not installed; needed for reading the game's NIF models (scenery, people, creatures, items)
  - fast-simplification==0.2.0 (import fast_simplification): not installed; needed for reducing model meshes
  - amitools==0.8.1 (import amitools): not installed; needed for writing the Amiga hard disk image (its xdftool and rdbtool)

Programs and kits:
  - xdftool: not found (xdftool); needed for writing the Amiga hard disk image
  - rdbtool: not found (rdbtool); needed for writing the Amiga hard disk image
  - Amiga cross SDK (m68k-amigaos-gcc, vasmm68k_mot, system includes): not found in /home/player/amiwind-tools/sdk; needed for compiling and assembling the game engine
  - ericw-tools (qbsp, vis, light): not found on PATH or in /home/player/amiwind-tools/ericw/bin; needed for compiling and lighting the maps
  - QuakeC compiler (qcc-host, qcc or fteqcc): not found (none on PATH or in /home/player/amiwind-tools/Quake-Tools); needed for compiling the game logic

To install them:
  The builder installs what it can itself: run the same command with --autoinstall
    ./build.sh --autoinstall --data-files /games/Morrowind -j 4
  (it shows what it will install and asks first: system packages with apt, the Python packages
  into its own environment /home/player/amiwind-tools/venv, and the Amiga SDK, ericw-tools and the QuakeC compiler
  into /home/player/amiwind-tools).
  Or by hand:
    python3 -m venv /home/player/amiwind-tools/venv
    /home/player/amiwind-tools/venv/bin/python -m pip install setuptools==84.0.0 PyFFI==2.2.3 fast-simplification==0.2.0 amitools==0.8.1
    (the builder uses that environment by itself on its next start)
    Amiga cross SDK (m68k-amigaos-gcc, vasmm68k_mot, system includes): ./build.sh --autoinstall downloads the tested SDK into /home/player/amiwind-tools/sdk (./build.sh --install-sdk does only that), or --sdk names one you have
    ericw-tools (qbsp, vis, light): ./build.sh --autoinstall downloads ericw-tools 0.18.1 into /home/player/amiwind-tools/ericw, or --quake-tools names its bin folder
    QuakeC compiler (qcc-host, qcc or fteqcc): ./build.sh --autoinstall builds the tested qcc-host into /home/player/amiwind-tools/Quake-Tools, or install fteqcc (sudo apt-get install fteqcc), or --qcc names one
Then run the same command again. Help: docs/BUILD_DEPENDENCIES.md
========================================================================
```

How a build gets what is missing:

- `./build.sh --autoinstall` with your options: the setup runs first, before
  the check. It shows what it will install and asks (`--yes` answers for it),
  installs system packages with APT, the Python packages into the builder's own
  environment (`../amiwind-tools/venv` by default) and the SDK, ericw-tools and
  the reference QuakeC compiler into the tools folder. When it installed Python
  packages the build starts again in that environment by itself. Then the check
  runs; what the setup cannot install (FS-UAE, or anything on a distribution
  other than Ubuntu or Debian) is named in the block.
- Plain `./build.sh` in a terminal on Linux: the build lists what is missing and
  asks once whether to install it the same way. Yes runs the setup; no stops
  with the block, and nothing is installed.
- Without a terminal (a script, a service, CI) and without `--autoinstall`: the
  block and the stop. Nothing is ever installed without `--autoinstall` or a yes.

Once the builder's own environment exists, every build uses it by itself; no
activation is needed. The asset-free `--dry-run` and the setup and inventory
modes (`--install-dependencies`, `--install-sdk`, `--versions`,
`--check-inputs`) keep their own checks. A check that runs before the first stage
and needs one of the listed packages never reports itself as failed when the
package is missing: it names the package and the install command.

## Toolchain parity

Right after the dependency check, every image build (and its `--check` and
`--plan`) compares the toolchain it runs on with the one the game is built with,
and stops before it reads the game data when they differ: a build on another
toolchain can make another game, or fail days later in a late stage. The
reference is one manifest, `tools/build-reference.json`, measured in the builder
Docker image ([Docker builder](DOCKER_BUILD.md)) with
`python3 tools/toolchain_parity.py --measure`. It holds:

- the Python minor version (3.12);
- the exact version of every Python package the builder imports (the list in
  `tools/build_dependencies.py`, which the installer pins to the same versions);
- the exact version of every program and kit the stages call, read from its
  version banner: `make`, `cc`, `c++`, `ffmpeg`, `ffprobe`, the Amiga SDK's
  `m68k-amigaos-gcc`, `m68k-amigaos-ld` and `vasmm68k_mot`, ericw-tools
  `qbsp`, `vis` and `light`, and amitools' `xdftool` and `rdbtool`; and the
  SHA-256 of the reference `qcc-host` and of the console font
  `DejaVuSansMono.ttf`;
- the OpenBLAS kernel family NumPy and SciPy compute with (`Haswell`; see the
  linear algebra kernel below);
- behaviour fingerprints of NumPy, SciPy, Pillow and fast-simplification: the
  SHA-256 of the results of the operations the stages use, run on made-up
  inputs (arithmetic, sorting, rounding and linear algebra; k-d trees, convex
  hulls, distance transforms, rotations and optimizers; texture decoding,
  resampling and colour quantization; mesh simplification). Two builds of one
  package version that compute differently differ there.

The check takes about a second. It lists every difference at once, each with
its fix:

```text
========================================================================
BUILD TOOLCHAIN DIFFERS FROM THE REFERENCE: the build stopped before it read the game data; nothing was built (2 difference(s), checked in 1.1 s against tools/build-reference.json).
A build on another toolchain can make another game, or fail days later. Every difference:
  - package Pillow: 13.0.0; the reference is 12.3.0
  - program ffmpeg: 7.1.1; the reference is 6.1.1-3ubuntu5

To fix them:
  - run ./build.sh --install-dependencies once: it installs the exact versions of tools/build_dependencies.py into the builder's own environment, over any other installed version; or build in the builder Docker image made from this version (python3 tools/run_docker.py; docs/DOCKER_BUILD.md)
  - ffmpeg: install the version Ubuntu 24.04 ships (the system package ffmpeg), or build in the builder Docker image made from this version (python3 tools/run_docker.py; docs/DOCKER_BUILD.md)
Then run the same command again. A development build may go on with --allow-toolchain-difference (a private-test waiver: the image then says "toolchain: not reference" and no release takes it). Help: docs/BUILD_DEPENDENCIES.md, "Toolchain parity"
========================================================================
```

How to fix a stop:

- a Python package: run `./build.sh --install-dependencies` once; it installs
  the pinned versions into the builder's own environment, over any other
  installed version;
- Python itself: a Python 3.12 (`python3.12 -m venv` for the builder's own
  environment, then `--install-dependencies`);
- a system program (`make`, the compilers, FFmpeg, the console font): the
  version Ubuntu 24.04 ships;
- a kit: `./build.sh --install-sdk` downloads the tested Amiga SDK into a new
  folder (name it with `--sdk`), `./build.sh --autoinstall` the tested
  ericw-tools and `qcc-host`;
- the OpenBLAS kernel: an x86-64 processor with AVX2 and FMA, with
  `OPENBLAS_CORETYPE` left unset (the builder sets it);
- any of them, or all at once: build in the builder Docker image made from this
  version ([Docker builder](DOCKER_BUILD.md)); its toolchain is the reference.

`python3 tools/toolchain_parity.py` runs the same comparison on its own and
prints its time; it exits 1 on a difference.

There is one way to build on a differing toolchain, and it is never silent:
`--allow-toolchain-difference`. It is a private-test waiver, refused for
release candidates and finals and listed in the release readiness block (a full
development build names its tracker ID with
`--readiness-id allow-toolchain-difference=ID`). Such a build prints
`Toolchain: NOT REFERENCE` with its differences at its start and in its build
report, writes them into `build-state.json` (`toolchain`) and into the image's
`build.json` (`"toolchain": "not reference"` and `toolchain_differences`), and
the release check (`tools/release_completeness.py`) refuses that image for a
release candidate or final, as it refuses an image that has no toolchain
record. A build on the reference toolchain that would take a stage from a run
made on another toolchain stops before its first stage (early check
`toolchain-parity`) and names the stages to build again.

The manifest changes only with a measurement in the builder image: the new
version is installed there, measured with `--measure`, and recorded in the
manifest and in the pins of `tools/build_dependencies.py` in the same change.
The tests check that the pins, the program list, the Docker builder's recipe and
the scene palette check agree with the manifest.

What the fingerprints do not cover: NumPy picks the code of its transcendental
functions (sine, exponent, logarithm) by the processor's instruction set, so
they are left out; the Amiga SDK's headers and libraries are identified by its
compiler, linker and assembler versions, not by their contents.

## Confirmed installation

The quickest route installs missing dependencies and continues into the build:

```sh
./build.sh --autoinstall
```

It discovers existing tools, checks your selected game installation, shows the
missing-dependency proposal and asks for confirmation. The SDK and ericw-tools
downloads are pinned by size/SHA-256. Reference qcc source is pinned to commit
`c0d1b91c74eb654365ac7755bc837e497caaca73` with individual source-file hashes;
the setup compiles it locally and checks its output against AmiWind's VM format.
The source, licences and receipts remain beside each installed tool.

No manual shell activation is needed. Managed tools live in `../amiwind-tools/`
by default; `--tools-dir` relocates them. SDK, map tools and qcc are rediscovered
by subsequent builds and `--versions`. Explicit tool paths take precedence.
Choose `paths` at the proposal to supply existing tools elsewhere.
`--autoinstall --plan` previews dependency setup only and never installs.
`--autoinstall --check` installs only after confirmation, then checks without
game conversion. Plain interactive Linux builds and checks ask once when
[the dependency check](#the-dependency-check) finds something missing.

For host/Python setup only (no automatic continuation):

```sh
./build.sh --install-dependencies --plan
./build.sh --install-dependencies
. ../amiwind-tools/venv/bin/activate
```

The first command only prints the proposed setup. The second shows missing APT
packages, Python requirements, commands and the environment location, then asks
`Run this dependency setup? [y/N]`. No installation or directory creation occurs
before confirmation. APT keeps its own confirmation, including resolved versions
and download sizes. It uses configured distribution repositories; pip uses the
configured Python package indexes. Existing suitable packages are reused.

Add `--install-sdk` to either command to include the pinned Linux x86_64 SDK
download. It is verified against its recorded byte size and SHA-256 before safe
extraction into `../amiwind-tools/sdk`. The SDK includes its own licence notices.
An existing SDK destination is never overwritten. Use `--tools-dir /chosen/path`
to relocate the environment and optional SDK. The SDK downloader needs Python
with `tarfile.data_filter` (Python 3.12+ is the straightforward choice).
`./build.sh --install-sdk` also works on its own, with no APT/pip setup;
`--install-sdk --plan` is a read-only preview. Complete SDKs are reused.

Activation puts Python, xdftool and rdbtool from the environment on PATH. It is
not necessary to install the AmiWind project into global Python. The shell
launcher delegates the actual work to Python under tools/.

The Linux `--autoinstall` path supports Ubuntu/Debian, including Ubuntu under
WSL. Native Windows has separate `setup-windows.cmd` / `setup-windows.ps1`
provisioning around the shared pipeline; see the [Windows guide](WINDOWS_BUILD.md).
Python must already exist to launch this Linux checker. Ubuntu 22.04+ provides a sufficiently recent system Python.
The `--autoinstall` route handles ericw-tools and the reference qcc as well.
With a new tools directory it creates a fresh venv even if another active Python
environment already has the dependencies. It provisions managed map tools and
the reference qcc regardless of unrelated PATH entries; explicit tool flags win.
For CI, `--autoinstall --install-dependencies --yes` installs all conversion tools
without needing game files, then exits. `--yes` explicitly accepts setup and
APT confirmations. Normal interactive use does not require this flag.
The APT host list includes libgmp10, libmpfr6 and libmpc3 for the cross-compiler.

### Time limits of the setup steps

Every setup command runs within a time limit by its kind, so a step that stalls
(a download that stops arriving, a package index that does not answer, a command
waiting for an answer) stops with its name instead of waiting for ever:

| Setup step | Time limit |
| --- | --- |
| Refresh APT package lists | 15 minutes |
| Install missing system packages | 60 minutes |
| Create isolated Python environment | 5 minutes |
| Install Python dependencies into the isolated environment | 45 minutes |
| Download and verify Amiga SDK | 45 minutes |
| Download and verify ericw map tools | 20 minutes |
| Download, build and test reference QuakeC compiler | 10 minutes |

The limits leave a slow connection plenty of room; on a hosted CI runner the
whole setup takes under a minute. When a step runs over, it is stopped together
with every process it started, and the setup ends with `Setup [N/M]: <step> did
not finish within its time limit of S s and was stopped`, the command, and the
step's own output above it. Rerun the same command to retry; finished steps are
kept.

- `AMIWIND_SETUP_STEP_LIMIT=SECONDS` lowers every limit to at most that many
  seconds (the hosted CI sets 300). It never raises one.
- Without a terminal (CI, a pipe), each setup command reads an empty input: a
  command that asks a question gets no answer and stops, instead of waiting.
  Its "still running" lines go on every 15 seconds, for APT too.
- Each phase is printed as it starts (`Setup phase: ...`): the builder's start-up
  checks, the dependency check, each setup step with its limit, its result and
  time, and the restart into the builder's own Python. With
  `AMIWIND_SETUP_STATUS=FILE` the same lines are also appended to that file, so a
  run that is stopped from outside still shows where it was.
- After the Python packages are installed, the build starts again once in the
  builder's own Python. If a package still does not import there, the setup
  stops and names it, instead of installing and starting again.

The hosted CI gives each installer step a limit of its own (10 minutes, against
under a minute for a normal bootstrap) and prints the last recorded phase when a
step fails or is cancelled ([CI and dry-run](CI_DRY_RUN.md), "The time limits").

## Version comparison

```sh
./build.sh --versions
```

`tools/build-reference.json` is the reference manifest of the
[toolchain check](#toolchain-parity). `--versions` prints the comparison with
the labels below; the same report is printed before an AGA build and saved in
its receipt. `--versions` itself is an inventory: the toolchain check at a
build's start is the gate. Missing required tools still block the relevant
build mode.

| Label | Meaning |
| --- | --- |
| matching | Detected version equals the recorded reference; qcc uses the reference executable hash |
| newer / older | Numeric release differs from the reference |
| unknown | Unrecognized banner, failed probe, different same-release suffix, or unrecognized qcc executable |
| alternative | FTEQCC found; a different compiler family, not a version match to id qcc |
| available | xdftool/rdbtool responds to --help; its CLI has no version flag |
| missing | Package or executable was not found |

Matching version text alone does not imply identical binaries or successful
compilation. Vendor and prerelease suffix differences are not silently treated
as matching. Tool hashes are saved with actual builds. A locally rebuilt qcc may
be valid but differ from the reference binary; its SHA-256 will then be unknown.
The report shows resolved executable paths, including relative paths supplied
on the command line. The separate `amitools` package row describes the current
Python environment; it is not silently attributed to an executable from another
environment. QuakeC preflight compiles the selected hands variant in a temporary
directory and checks bytecode version, system-variable CRC, section bounds and
supported opcodes. Temporary files are removed; a runtime playtest is still needed.

Ubuntu/Debian provides `fteqcc` through APT. Discovery recognizes this executable;
`--qcc /usr/bin/fteqcc` selects it explicitly. `--autoinstall` builds a managed
reference compiler unless it is already present or an explicit `--qcc` choice
was made.

Recorded versions (measured in the builder Docker image, 22 December 2026):
Python 3.12.3, GNU Make 4.3, host GCC 13.3.0 (C and C++), the pinned Amiga SDK's
GCC 16.2.0b 20260825082934, GNU ld 2.46.0.20260504 and vasm 2.0f, FFmpeg
6.1.1-3ubuntu5, ericw-tools 0.18.1, the `qcc-host` built from qcc source revision
c0d1b91, NumPy 2.5.3, SciPy 1.18.1, Pillow 12.3.0, PyFFI 2.2.3,
fast-simplification 0.2.0, amitools 0.8.1 and setuptools 84.0.0. The record it
replaces (28 September 2026: checkpoint-017 and the source 0.12.1.dev1 rebuild)
named Python 3.12.14, SciPy 1.17.0, the standalone vasm 1.9d and another
`qcc-host` build; the builder image differs from it in those. Neither version
comparison nor CI replaces a full game conversion and playtest.

The installer pins every Python package to the version above (since v0.0.76), so
`--install-dependencies` makes the reference Python environment on any machine
with Python 3.12 and the package index; the system programs come from Ubuntu
24.04 and the kits from their pinned downloads. The toolchain check at a build's
start holds the result to the manifest.

One linear algebra kernel: the OpenBLAS library inside the NumPy and SciPy packages picks its kernels by the
processor, and kernel families round matrix products differently in the last bit, enough to change baked NPC skin
bytes. `tools/build.py` and `tools/run_tests.py` therefore set `OPENBLAS_CORETYPE=Haswell` before NumPy loads
(`tools/blas_kernel.py`; any x86-64 processor with AVX2 and FMA). An `OPENBLAS_CORETYPE` already set wins; a processor
without AVX2 and FMA stays unpinned and may bake other bytes. The NPC bake caches include the kernel in their keys.

## Game inputs and editions

Select the installation root or Data Files itself. The checker walks the loose
file tree, checks all ESM record/subrecord boundaries and BSA entry ranges, checks
required asset groups, and compares known-file sizes and SHA-256 checksums.
`config/input-reference/` contains 7,197 filename/size/hash records from the
installation used for the reference build, with no asset content. The reference
edition/language is not independently certified yet; do not label it as a
universal GOG/Steam checksum database.

When no core pair is present directly or under Data Files, it announces a bounded
search: four directory levels, at most 2,000 folders, no directory symlinks.
It locates candidates before inventory or hashing. Multiple candidates require
an interactive choice or a specific `--data-files` argument. Missing or invalid
inputs stop the build before its first stage; the dependency check, and the
setup with `--autoinstall`, come before them, since they need no game files.
The game prompt includes GOG and Steam store links. Ctrl+C cancels without a
Python traceback.

The expansions are checked the same way when the build selects them (`--dlc`,
both by default): `Tribunal.esm`, `Tribunal.bsa`, `Bloodmoon.esm` and
`Bloodmoon.bsa` of each selected expansion are required, and their sizes and
SHA-256 are compared with the `expansions` entries of
`config/input-reference/reference.json`. A missing file stops the check, and so
does a different one (unless `--allow-data-differences`), naming the file and
the expected size and SHA-256, before any build stage. An expansion left out
(`--no-dlc`, `--dlc tribunal`, `--dlc bloodmoon`) is not required.

The terrain stage compares the core master/archive. The AGA stage also compares
the reference Music and Sound files. Splash remains optional. AGA font conversion
now prefers the loose GOG GOTY `BookArt/*.ttf` sources and falls back per family to
Bethesda's `Fonts/*.fnt` + `.tex` pairs. At least one usable Magic Cards source is
required for the current UI. Missing preferred TTFs are warnings, not build errors,
when the bitmap fallback is complete. The warning identifies the Steam-typical
layout, recommends GOG GOTY, links its store page and notes that rasterized results
may vary or be inferior at scaled/non-native sizes. Additional files have no
reference checksum and are reported as unrecognized. Expansion/plugin load orders
are not applied. Videos, Windows executables and manuals are not required for the
current scene.

An unrecognized edition or intentional file modification stops by default.
`--allow-data-differences` explicitly permits checksum/missing-reference differences
while still enforcing container structure and required asset groups. This does
not certify that edition. Individual referenced models, textures and audio are
validated as conversion reaches them; a preflight cannot prove every decoder and
gameplay behavior is correct.

The GOG default-location suggestion checks both core sizes and SHA-256 hashes
before offering the folder. Full input checking still follows acceptance.

The [known-inputs check](KNOWN_INPUTS.md) then names the edition (GOG or Steam Game of
the Year), gives each master and archive, including the expansion files, a verdict
(known, unknown or invalid) and records the input hashes in the workspace lock
`amiwind-inputs.lock` (`--check-hashes`, `--game-data-policy`).

Package references: [Ubuntu Python setup](https://ubuntu.com/developers/docs/howto/python-setup/),
[AmigaPorts releases](https://github.com/AmigaPorts/m68k-amigaos-gcc/releases),
[ericw-tools](https://github.com/ericwa/ericw-tools),
[id Quake-Tools](https://github.com/id-Software/Quake-Tools).

Python 3.12 no longer includes distutils or installs setuptools in a new venv.
PyFFI 2.2.3 imports distutils, so the converter explicitly requires
`setuptools>=68`. Build preflight and CI exercise the actual TES3 NIF reader
with an in-memory synthetic write/read before conversion. This uses no game data.
See [Python 3.12 changes](https://docs.python.org/3/whatsnew/3.12.html#distutils).

## Original game inputs; remote-work archives are excluded

The Morrowind_*.zip and datafiles.zip packages supplied for remote work are not
GOG/Steam installation inputs. The builder never requires or extracts those ZIPs.
Select the installation root or Data Files directory; discovery finds the original
Morrowind.esm/Morrowind.bsa pair beneath it, then uses the original known asset
folders and subfolders (Video, Sound, Music, Meshes, Textures, Fonts, BookArt,
Icons and Splash). Name matching is case-insensitive. Only supported game asset
types enter validation and build input hashes. Personal archives stay untouched.

## Proposed bundled reference compiler

See [third-party compilers](THIRD_PARTY_COMPILERS.md) for a proposed bundled QCC
default and explicit external/download alternatives. The current bootstrap
already reuses its managed compiler; vendoring would remove the QCC source
download from fresh setups. This provider switch is not implemented in rc5.
