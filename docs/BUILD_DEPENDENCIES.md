# Dependency checks and reference versions

_Last updated with AmiWind v0.0.75-dev5 (19 December 2026)._

<!-- contents start -->
## Contents

- [The dependency check](#the-dependency-check)
- [Confirmed installation](#confirmed-installation)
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
  package that is not on it. A version below the list's minimum stops the build;
  another version of a pinned package (PyFFI, fast-simplification, amitools) is
  a note, and the build goes on;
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
  - setuptools>=68 (import setuptools): not installed; needed for PyFFI on Python 3.12 and newer (it provides distutils)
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
    /home/player/amiwind-tools/venv/bin/python -m pip install 'setuptools>=68' PyFFI==2.2.3 fast-simplification==0.2.0 amitools==0.8.1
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

## Version comparison

```sh
./build.sh --versions
```

`tools/build-reference.json` records the environment used for checkpoint-017 and
the source 0.12.1.dev1 rebuild. The same report is printed before an AGA build
and saved in its receipt. `--versions` is an informational inventory, not a build
success gate. Missing required tools still block the relevant build mode.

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

Recorded versions: Python 3.12.14, GNU Make 4.3, host GCC 13.3.0, Amiga GCC
16.2.0b 20260825082934, FFmpeg 6.1.1-3ubuntu5, ericw-tools 0.18.1, qcc source
revision c0d1b91, NumPy 2.5.3, SciPy 1.17.0, Pillow 12.3.0, PyFFI 2.2.3,
fast-simplification 0.2.0 and amitools 0.8.1. The earlier standalone assembler is
vasm 1.9d. The pinned SDK's vasm 2.0f also passed the source 0.12.1.dev1 engine,
boot-checker and dry-run notice compilation; the notice was boot-tested locally.
Neither version comparison nor CI replaces a full game conversion and playtest.

The installer uses the project's supported Python dependency constraints rather
than forcing all these environment versions onto another machine. Its results
can therefore differ and must be reported and tested. This is not a lockfile.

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
