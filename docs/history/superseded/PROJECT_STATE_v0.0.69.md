# Project state up to v0.0.69

_Last updated with AmiWind v0.0.69 (28 November 2026)._

<!-- contents start -->
## Contents

- [28 November 2026: v0.0.69 - Fix The World After You Put It Together](#28-november-2026-v0069---fix-the-world-after-you-put-it-together)
  - [What already works](#what-already-works)
  - [What comes next](#what-comes-next)
- [24 November 2026: v0.0.68 - Solstheim Is Here](#24-november-2026-v0068---solstheim-is-here)
  - [What already works (v0.0.68)](#what-already-works-v0068)
  - [What comes next (v0.0.68)](#what-comes-next-v0068)
- [19 November 2026: v0.0.67 - Tribunal Introduced](#19-november-2026-v0067---tribunal-introduced)
  - [What already works (v0.0.67)](#what-already-works-v0067)
  - [What comes next (v0.0.67)](#what-comes-next-v0067)
- [6 November 2026: v0.0.61-dev3 - development snapshot](#6-november-2026-v0061-dev3---development-snapshot)
- [25 October 2026: v0.0.51 - Let There Be More Inner Light](#25-october-2026-v0051---let-there-be-more-inner-light)
- [21 October 2026: v0.0.47-dev1 - development snapshot](#21-october-2026-v0047-dev1---development-snapshot)
- [19 October 2026: v0.0.45 - CHIM Streaming Improved, Guard Torches Are Back](#19-october-2026-v0045---chim-streaming-improved-guard-torches-are-back)
- [19 October 2026: v0.0.44 - By Azura's Trees!](#19-october-2026-v0044---by-azuras-trees)
- [7 October 2026: v0.0.30 - The Temple](#7-october-2026-v0030---the-temple)
- [4 October 2026 (historical)](#4-october-2026-historical)
  - [In preparation: v0.0.28 — Trees and Grass, Day and Night](#in-preparation-v0028--trees-and-grass-day-and-night)
- [Published: v0.0.27 — Rocks, Mushrooms, and Then Some](#published-v0027--rocks-mushrooms-and-then-some)
- [Current limits and next checks](#current-limits-and-next-checks)
- [Historical checkpoints](#historical-checkpoints)
  - [AmiWind v0.0.27-rc2 - Rocks and Mushrooms](#amiwind-v0027-rc2---rocks-and-mushrooms)
  - [Published v0.0.26 baseline — historical](#published-v0026-baseline--historical)
  - [Earlier gameplay and performance checkpoints](#earlier-gameplay-and-performance-checkpoints)
  - [RC3 recovery baseline (historical)](#rc3-recovery-baseline-historical)
  - [RC1 baseline (historical)](#rc1-baseline-historical)
  - [Previous checkpoint notes](#previous-checkpoint-notes)
  - [Historical context](#historical-context)
  - [Project identity and build access, 28 September 2026](#project-identity-and-build-access-28-september-2026)
  - [Historical priority — v0.0.16](#historical-priority--v0016)
  - [Open issues and measured findings](#open-issues-and-measured-findings)
  - [Final recovery handover update, 27 September 23:32–23:35 Helsinki](#final-recovery-handover-update-27-september-23322335-helsinki)
  - [28 September 15:50 maintainer follow-up](#28-september-1550-maintainer-follow-up)

<!-- contents end -->

> History: this was the project state page until v0.0.74, kept as it stood on 28 November 2026 (v0.0.69) and never brought forward. The page that says what the project is now is [Project state](../../PROJECT_STATE.md).

## 28 November 2026: v0.0.69 - Fix The World After You Put It Together

The newest release is [v0.0.69: Fix The World After You Put It Together](../../releases/notes/RELEASE-v0.0.69.md), running on
CHIM Engine v0.2.2 and needing 32 MB of Fast RAM. The sections below this one describe the project as it stood on
earlier dates and are kept as history; the [changelog](../../CHANGELOG.md) and the release notes have every version in
between.

### What already works

The framework of the Game of the Year edition is in the game: from your own copy of Morrowind, Tribunal and Bloodmoon,
AmiWind builds the three game files into one game. Vvardenfell's outdoors (1,409 exterior cells on CHIM, 1,292 of them
land and 117 sea) and 1,121 of its 1,123 interiors are CHIM maps, with the people and creatures the game places in them
(the other two rooms are room maps of our own, in the game all the same). Every room of the three game files is in the
game: 1,134 of 1,134 interiors of Morrowind, 96 of 96 of Tribunal and 98 of 98 of Bloodmoon. Tribunal's Mournhold is
reached from Ebonheart and walked from the palace to the Plaza. Bloodmoon's Solstheim is in: its 144 land cells and the
open sea around them (79 sea cells) and all of its rooms are built, one open sea joins it to Vvardenfell, so you can
take the boat from Khuul or swim across, its quest and underwater entrances can be used, and its werewolves, weathers
and ice are in. The game's scripts run: of the 1,074 the original uses, 1,066 run and 7 more are AmiWind adaptations
(AmiWind's own code does every step of the script). Character creation through the opening, the inventory, the journal
and the map, saving and loading with what the player changes staying changed, combat and casting, talking and the
services, crime with witnesses, guards and jail, alchemy, containers, plants picked, and torches and lanterns, also in
the hands of the people who carry them, are in. The tracker of the base game's systems
([game features](../../GAME_FEATURES.md)) counts what is done, partial and missing.

### What comes next

Every character's and creature's weapon use as in the original, the measured frame cost of the carried lights, the rest
of the werewolf form, playing Tribunal's and Bloodmoon's quests through from start to finish, conversation with the
creatures that have lines, the journal's dated quest entries (they carry no link spans yet) and its topic list (no
letter index yet), a marker for each Solstheim site on the world map, the frame rate of the heaviest places
(Mournhold's districts above all), the end of the main quest, pickpocketing, locks, making your own enchantments and
real-hardware speed (the first figures from testers are in [AmiWind on real hardware](../../REAL_HARDWARE.md)). The order is
in the [roadmap](../../ROADMAP.md); the known problems are in the [bug tracker](../../BUGS.md) and under "Known in this build" in
the release notes.

## 24 November 2026: v0.0.68 - Solstheim Is Here

The release before it was [v0.0.68: Solstheim Is Here](../../releases/notes/RELEASE-v0.0.68.md). This section is kept as
history of the project's state on that date.

### What already works (v0.0.68)

The framework of the Game of the Year edition is in the game: from your own copy of Morrowind, Tribunal and Bloodmoon,
AmiWind builds the three game files into one game. Vvardenfell's outdoors (1,409 exterior cells on CHIM, 1,292 of them
land and 117 sea) and 1,121 of its 1,123 interiors are CHIM maps, with the people and creatures the game places in them
(the other two rooms are room maps of our own, in the game all the same). Every room of the three game files is in the
game: 1,134 of 1,134 interiors of Morrowind, 96 of 96 of Tribunal and 98 of 98 of Bloodmoon. Tribunal's Mournhold is
reached from Ebonheart and walked from the palace to the Plaza. Bloodmoon's Solstheim is in: all 153 of its cells (land
and sea) and all of its rooms are built, one open sea joins it to Vvardenfell, so you can take the boat from Khuul or
swim across, its quest and underwater entrances can be used, and its werewolves, weathers and ice are in. The game's
scripts run: of the 1,074 the original uses, 1,065 run and 8 more are AmiWind adaptations (AmiWind's own
code does every step of the script). Character creation
through the opening, the inventory, the journal and the map, saving and loading with what the player changes staying
changed, combat and casting, talking and the services, crime with witnesses, guards and jail, alchemy, and containers
are in. The tracker of the base game's systems ([game features](../../GAME_FEATURES.md)) counts what is done, partial and
missing.

### What comes next (v0.0.68)

Playing Tribunal's and Bloodmoon's quests through from start to finish, conversation with the creatures that have lines,
the journal's dated quest entries (they carry no link spans yet) and its topic list (no letter index yet), a marker for
each Solstheim site on the world map, the frame rate of the heaviest places (Mournhold's districts above all), the end of
the main quest, pickpocketing, locks, making your own enchantments and real-hardware speed (the first figures from
testers are in [AmiWind on real hardware](../../REAL_HARDWARE.md)). The order is in the [roadmap](../../ROADMAP.md); the known
problems are in the [bug tracker](../../BUGS.md) and under "Known in this build" in the release notes.

## 19 November 2026: v0.0.67 - Tribunal Introduced

The newest release before it was [v0.0.67: Tribunal Introduced](../../releases/notes/RELEASE-v0.0.67.md). This section and
the ones below it are kept as history of the project's state on earlier dates.

### What already works (v0.0.67)

All of Vvardenfell's outdoors (1,408 exterior cells) and 1,121 of its 1,123 interiors are CHIM maps, with the people and
creatures the game places in them; character creation through the opening, the inventory, the journal and the map,
saving and loading with what the player changes staying changed, combat and casting, talking and the services, crime
with witnesses, guards and jail, alchemy, and containers. Tribunal's additions to Vvardenfell are in the build, and
Mournhold is reached from Ebonheart and walked from the palace to the Plaza; on the release image a new game starts the
city in peace, the Great Bazaar's teleport arrival and Godsreach's gate work, a fight is not carried to the next map,
and the Dark Brotherhood's attack on a rest was seen at level 40. The tracker of the base game's systems
([game features](../../GAME_FEATURES.md)) counts what is done, partial and missing.

### What comes next (v0.0.67)

Mournhold's quests and most of its play, the districts' frame rate, Solstheim and Bloodmoon, the end of the main quest,
pickpocketing, locks, making your own enchantments and real-hardware speed (the first figures from testers are in
[AmiWind on real hardware](../../REAL_HARDWARE.md)). The order is in the [roadmap](../../ROADMAP.md); the known problems are in the
[bug tracker](../../BUGS.md) and under "Known in this build" in the release notes.

## 6 November 2026: v0.0.61-dev3 - development snapshot

The newest release is [v0.0.60: Work With What You've Got](../../releases/notes/RELEASE-v0.0.60.md), running on CHIM Engine
v0.2.2 and needing 32 MB of Fast RAM. The development line is
[v0.0.61-dev3](../../releases/notes/RELEASE-v0.0.61-dev3.md), the third snapshot of v0.0.61, "Keep Your Lantern Lit" (not a
release). The sections below this one describe the project as it stood in October 2026 and are kept as history; the
changelog and the release notes have every version in between.

Where the game stands: all of Vvardenfell's outdoors (1,409 exterior cells) and 1,132 of the 1,134 interiors are CHIM
maps, with the people and creatures the game places in them; the player is built from parts (body and first-person
arms) and shows what is worn and wielded; the conversation system runs (topics, choices, disposition, persuasion and the
services); containers and the bodies of the dead open in a strip; the world keeps what the player changes across rooms
and saved games; and the player casts spells, with a spell-effect system, enchanted items that cast, class starting
spells, witnessed theft, weapons and shields of every type in both views, carriable and held lights, an inventory with
no limit on the number of kinds, and an in-game recorder for testing. The tracker of the base game's systems
([game features](../../GAME_FEATURES.md)) counts what is done, partial and missing.

What is not in: quests beyond what the scripts run, guards who arrest, pickpocketing, trespass, alchemy, making
your own enchantments, the shot of bows and thrown weapons, Tribunal and Bloodmoon, and real-hardware
speed (the first figures from testers are in [AmiWind on real hardware](../../REAL_HARDWARE.md)). What comes next is in the
[roadmap](../../ROADMAP.md); the known problems are in the [bug register](../../BUGS.md) and under "Known in this build" in each
snapshot's notes.

## 25 October 2026: v0.0.51 - Let There Be More Inner Light

The newest release (as of this section, 25 October) is [v0.0.51: Let There Be More Inner Light](../../releases/notes/RELEASE-v0.0.51.md), running on CHIM Engine v0.2.2.
Akulakhan's Chamber, the game's final room, loads on 32 MB. Every interior is baked with its cell's sunlight, the
light the original gives a room from one fixed direction, which the bake had always left out; the interior
brightness default is back to 1.0 ([interior lighting](../../INTERIOR_LIGHTING.md)). The music keeps playing through the
CHIM world's loads, and the game's scripts (experimental) can enable, disable, lock and unlock objects and show
message boxes.

Since the last section here: v0.0.47 put the whole outdoors in the repository's own builder, v0.0.48 moved 1,132 of
the 1,134 base-game interiors onto CHIM rooms with their actors, v0.0.49 made a version change rebuild only the
engine and the image, and v0.0.50 linked every door both ways (the [changelog](../../CHANGELOG.md) has each).

What is next, in the [roadmap](../../ROADMAP.md): v0.0.52 continues the light input audit (the colour of the light, the
fog in rooms, the weather's light outdoors), the census office's own light, a larger CHIM model zone, smaller actor
models and more of the game's scripts. Open problems are in the [bug register](../../BUGS.md).

## 21 October 2026: v0.0.47-dev1 - development snapshot

The newest development snapshot is [v0.0.47-dev1](../../releases/notes/RELEASE-v0.0.47-dev1.md) (not a release; the newest release is
still v0.0.46). It adds the shimmering Ghostfence, a lighter image, a Workbench icon, pursuit on slopes and a builder
that walks no stairs by default. The emulator presets start with 128 MiB of Fast RAM. The type 1 crossing, the
outdoor actor table and the smaller world formats are in the source behind switches that are off
([experimental flags](../../EXPERIMENTAL_FLAGS.md)).

## 19 October 2026: v0.0.45 - CHIM Streaming Improved, Guard Torches Are Back

The newest release is [v0.0.45: CHIM Streaming Improved, Guard Torches Are Back](../../releases/notes/RELEASE-v0.0.45.md), running on
CHIM Engine v0.2.1. Crossing from one CHIM cell to the next reads the frames around the player ahead into spare
Fast RAM, and the engine's heap grows with the RAM the machine has; the 16 MiB baseline keeps its sizes. The
guards in the streets carry their torches at night again. Most of what is left of a crossing is the engine
restarting the game for every new frame; the next step switches the frame in place
([roadmap](../../ROADMAP.md#cell-crossings-one-continuous-world-19-october-2026)).

## 19 October 2026: v0.0.44 - By Azura's Trees!

The newest release is [v0.0.44: By Azura's Trees!](../../releases/notes/RELEASE-v0.0.44.md), a patch release for
[v0.0.43: Let There Be CHIM: Vvardenfell's Outdoors, All of It](../../releases/notes/RELEASE-v0.0.43.md). Both run on CHIM Engine v0.2.1.

- **The outdoors.** Every exterior cell of Vvardenfell is on CHIM since v0.0.43: 1,409 cells, of which 1,348 are
  in one-cell region frames and 61 in the town frames of Balmora, Seyda Neen and Vivec (1,292 land cells, 98
  sea-floor cells and 19 open-sea cells). No classic region maps are left outdoors. What each number counts:
  [what we count](../../chim/CELL_TRACKER.md#what-we-count). Solstheim is not converted.
- **v0.0.44.** The Bitter Coast trees are 16 to 42 % lighter and fit in memory again, the player body is built
  for every race, the guards in the streets carry their torches at night again and every room installs its plant
  sprites.
- **Interiors.** They are still ordinary Quake maps. Measured on 19 October 2026, 176 of Vvardenfell's 1,134
  interior cells are converted and reachable, and 919 are not converted yet
  ([checklist](../plans/PLAN-v0.0.45.md#3-every-interior-of-the-base-game)).
- **Known problems** are listed in the [v0.0.44 notes](../../releases/notes/RELEASE-v0.0.44.md#known-in-this-build) and the
  [bug register](../../BUGS.md), among them the pauses when crossing from one CHIM cell to the next
  ([CHIM-CROSSING-SLUGGISH-43](../../bugs/CHIM-CROSSING-SLUGGISH-43.md)).
- **Next.** The [v0.0.45 plan](../plans/PLAN-v0.0.45.md): cell crossings first, then the bugs from the v0.0.43 playtests,
  then every interior of the base game. Object and container state, NPC placement and compiled MWScript follow, in
  the [roadmap](../../ROADMAP.md#the-road-after-v0044-19-october-2026).
- **Where to look.** The [CHIM Progress Tracker](../../chim/PROGRESS_TRACKER.md) and the [CHIM cell tracker](../../chim/CELL_TRACKER.md)
  for the cells, the [FAQ](../../FAQ.md) for the aims, the [CHIM engine](../../chim/README.md) for how the world is streamed.

The sections below are dated records of earlier states and are kept as written.

## 7 October 2026: v0.0.30 - The Temple

v0.0.30 follows v0.0.29 (published 6 October 2026). It repairs the Balmora
Temple, Tharys Ancestral Tomb and five Seyda Neen fireplace interiors (the
converter applied NIF root-node rotations that Morrowind ignores), fixes a
crash on Seyda Neen region changes, adds Options > Controls and arrow-key
movement, lights NPCs by the floor they stand on, adds glow and flames in
rebuilt maps, reads converted NPC models once instead of twice, and builds the
engine without compiler warnings. Release candidate 1 also fixed misplaced
objects in dev5's Census and Excise Office. Details:
[release notes](../../releases/notes/RELEASE-v0.0.30.md), [changelog](../../CHANGELOG.md).

Gates for the release candidate: 1,361-file source preflight, 1,072 Linux
tests (0 failures, 4 skipped) and a warning-free asset-free Amiga build, all in
Docker.

Open, in priority order:

1. **v0.0.31 - Revisiting Seyda Neen,** with a new approach to how the town
   is built and mapped. Seyda Neen sub-cells are up to about
   5 MB and fill the 11 MiB heap, so each crossing drops cached models and
   pauses for about 1.0-1.5 s in the emulator. Plan: make the Seyda Neen build
   reproducible from the public tools ([BUILD-SEYDA-REGEN-30](../../bugs/BUILD-SEYDA-REGEN-30.md)),
   then rebuild the maps lighter (ground simplification, merged flat faces,
   simpler collision for clutter) with placements and mechanics unchanged.
   See [Seyda Neen performance](SEYDA_NEEN_PERFORMANCE.md).
2. **Load freeze (SEYDA-LOAD-HANG-30):** rare stop during automated Seyda Neen
   loads; a disk read never completes. Cause open.
3. **Lighting:** flame tuning, the prison ship's cabin lantern, Balmora street
   lanterns (exterior pipeline).
4. Carried from v0.0.29: WinUAE music pauses and crackle on some map changes,
   the Bitter Coast mushroom report, hand transitions, 44 modeled memory
   reserve warnings.

## 4 October 2026 (historical)

### In preparation: v0.0.28 — Trees and Grass, Day and Night

VERSION is 0.0.28; scoped local image015 native acceptance passed. Hosted CI, tag and public publication remain pending the maintainer's Linux step.
v0.0.27 is the latest published release. Default V3 adds two cloud layers,
red/gold sunset, purple twilight, blue hour and a moving sun, with clock-aligned
fog/world tone and default-on sun/cloud controls. Foliage remains 19,984 unique
placements (19,787 sprites across 76 types plus 197 meshes, 192 in Balmora),
alongside 37,960 rocks and 816 joined mushrooms.

The latest source gate, finalization011, passed at 17:45 EEST on 4 October 2026.
It ran 824 tests per host: Linux 820 passed / 4 skipped and Windows 732 passed /
92 skipped, with no failures or errors. Fresh actual Amiga cross-compiles on
Windows and Linux Docker used the same 206 runtime sources and produced identical
744,860-byte executables (SHA-256
`a5aa451e297b517cd0d2e072c4e5ccc4eb39bf09e93c67eed72586b55265955b`). The 1,096
frozen source files match across hosts, with no source drift. The target ABI was
measured in Linux Docker, not with a Windows size probe.

These gates include the full upper-sky star conversion, `dbg nightgallery`,
the ceiling-start arrival correction, the latest cloud-speed change and
64 KiB of music-only source read-ahead. Shared mixer timing, speech and
guard voices are unchanged. The current WinUAE listening report still notes
intermittent artifacts, mostly at load-ins and in heavy scenes. The audio issue
remains open; publication proceeds with this known limitation, with further
audio investigation deferred until after publication. See [WIN-05](../../BUGS.md).
The compiler retains 86 warnings; these are successful builds, not warning-free
builds. The earlier 816-test/739,156-byte result is
superseded for this source. Compilation and host fixtures do not establish
native image appearance, gameplay or performance acceptance.

Image015 assembly uses the exact matching engine and passes 10,766 payload
readbacks plus three partition-ownership checks. The audit records 59 modeled
reserve warnings and no modeled hard allocation-ceiling failures. These are
estimates and file-verification results, not a production-memory pass. Earlier
native startup, restored town ground and clock checks apply to a preceding image.

Independent actual WinUAE acceptance of engine011/image015 passed within its
declared scope. Two fresh cold-cache sessions exercised Imperial and Hlaalu
guards: each admitted all three eligible actors with no frame/model skips or
evictions, and boundary checks showed torches on at 20:01/05:59 and off at
06:00/20:00. Bounded close captures confirmed subtle moving gold/ember particles.
Five pressure maps completed without crashes or renderer overflow. All eight day
and four night gallery stages were captured, independently caption-reviewed and
restored. The 137 fresh native captures were preserved, alongside image014's
historical captures and saves. All 10,766 image files and three partition
ownership checks passed. This is a scoped native pass, not all-map, unrestricted
world, or physical-hardware certification. The minimum logged peak clearance
was 1,812,304 bytes at sn012, 284,848 bytes below the unchanged 2 MiB safety
reference. That remains a reserve warning; the production memory gate did not
pass. Intermittent music artifacts remain a maintainer-deferred known issue, and no
clean-audio pass is claimed. Stable v0.0.28 is accepted locally within this
scope; hosted CI, tag and public publication remain pending the maintainer's Linux
publication step.

The coherent 049/050 Seyda batch passes bounded host checks: all 64 maps repeat
stably across 2,129,800 placed polygons; 12 NPC identities/support checks and
1,696 standing probes across town cores plus the 32-unit guard pass. A seven-map
float32 serialization correction replaces 13 faces and adds 1,776 bytes without
changing collision/PVS/actor bindings. Prior 034/039 findings remain historical;
29 old probes outside mapped town coverage are not current target defect proof.

The 051 orientation repair reverses only 442,861 LAND edge loops across the
64 maps. A matched-camera diagnostic and initial combined-engine WinUAE replay
show restored brown ground. Initial New Game/movie skip/Jiub/name entry,
default V3/cloud settings and clock freeze/invalid-time/resume checks passed.
Image015 passed the tested day/night gallery, guard appearance, renderer-state restoration and session-stability checks within scope. Full ground/NPC routes and travel/save flows remain open. Historical V1 captures do not demonstrate the new effects. No whole-world canonical-culling or physical-hardware performance claim follows.

See [stable preparation](../../releases/notes/RELEASE-v0.0.28.md), [sky controls](../../DAY_NIGHT_AND_SKY.md),
[canonical terrain evidence](../../CANONICAL_TERRAIN_CULLING.md) and the
[historical rc1 record](../../releases/notes/RELEASE-v0.0.28-rc1.md).

## Published: v0.0.27 — Rocks, Mushrooms, and Then Some

[AmiWind v0.0.27 is published as a stable release](https://github.com/FlyingFathead/amiwind/releases/tag/v0.0.27)
at commit `8da838784efa619a12da39d29095be4c0fe6e44d`. Official `main` and the
peeled release tag were verified at that commit. The Linux publisher completed
release creation and downloaded-asset verification; all four jobs in
[CI run 37113138642](https://github.com/FlyingFathead/amiwind/actions/runs/37113138642)
passed: Docker builder, Linux and Windows launcher parity, and source/asset-free
build. See the [release record](../../releases/notes/RELEASE-v0.0.27.md#publication-and-source-validation--3-october-2026).

The release adds 37,960 exterior rock placements and 816 giant mushrooms across
2,526 world regions. All five giant-mushroom models retain joined cap geometry
and original UVs; the corrected caps were accepted in the rc2 WinUAE playtest.
Seyda Neen and Balmora now each have 64 bounded exterior cores, with the existing
opening scenes and interiors retained. Held controls and player state are
preserved by automatic-crossing logic; target crossing checks remain open.

The repaired rc5 package passed the complete actor-ground gate with zero
unresolved findings and static target-ABI heap estimates for all 2,717 maps.
The smallest modeled post-reserve margin is 135,952 bytes under the unchanged
3 MiB non-map allowance and 2 MiB safety reserve. The stable private image
retains those maps, includes the final engine/boot checker and passed both HDF
filesystem readbacks. The exact release source also passed 558 Linux Docker
tests with 3 skips and the asset-free Amiga compile gate before publication.
These are build and estimate results, not measured target heap or FPS.

The rc5 map-selector correction is included: settlement markers draw in both
Debug and In-Game modes, with readable selected-button styling. The repaired
Linux world-UI fixture passed in the full suite; target map-panel verification
remains pending. In-Game remains a terrain-overview prototype. The private
playable package includes all 18 catalogued OST tracks and 124 alias rows;
target playback verification is still open. Existing opening clips work through
their established path; the complete 17-video catalogue and condition-aware
voiced dialogue remain future work.

## Current limits and next checks

Publication does not establish a target heap lifecycle trace, FPS improvement,
full playthrough, or exhaustive crossing/state/map-UI validation. The original
rc3 heap crash has a packaged host-validated repair; it stays open until the
exact route passes target lifecycle playtesting. Verify cold/warm loads, seams,
collision and player/actor/equipment state in both crossing directions. The
smallest modeled margin is not certification of headroom for later content.

Linux remains the established build foundation. Native Windows remains
experimental with worker/cancellation reliability limits. Required host support
is shared across the pipeline; passing hosted launcher parity does not establish
a complete native Windows suite or a full-game run on every host.

Next work covers target playtests, memory and frame-cost profiling, the building
geometry/collision audit, map completion and later dialogue/video integration.
Build-time profiling and verified cache reuse remain priorities. Full-VIS
comparison was stopped with a private checkpoint; it is deferred optional
research with no completed comparison or verified resumption. Vivec remains
inactive, and the static asset gallery remains planned.

See [memory policy](../../MEMORY_ALLOCATION.md), [cell changes](../../CELL_CHANGING.md),
[bug tracker](../../BUGS.md), [roadmap](../../ROADMAP.md), and
[release notes](../../releases/notes/RELEASE-v0.0.27.md). Original and converted proprietary assets,
ROMs and playable/playtest packages remain private; the public release is source
and documentation only.

## Historical checkpoints

The records below preserve what was known at each earlier checkpoint, including
then-pending checks and historical priorities. References there to a “current”,
“next” or unpublished release describe that checkpoint, not today's release
status. The published v0.0.27 state above supersedes earlier publication gates;
it does not retroactively establish unrecorded runtime acceptance.

### AmiWind v0.0.27-rc2 - Rocks and Mushrooms

The local correction candidate is assembled. All 2,526 world regions cover
37,960 original exterior rocks and 816 giant mushrooms. All five giant-mushroom
models retain exact source geometry and UVs on joined material sections to
correct the cap gaps reported in rc1. Full world overlay, strict actor contact
(zero unresolved), complete NPC gallery and filesystem/HDF verification passed.
The two generated emulator configurations mount both HDFs simultaneously.

Corrected-image maintainer playtest, texture/boundary acceptance, fresh Linux/Docker
pipeline validation and hosted CI remain pending. The published baseline is
v0.0.26. See [rc2 notes](../../releases/notes/RELEASE-v0.0.27-rc2.md),
[What are rocks?](../../WHAT_ARE_ROCKS.md) and [known issues](../../BUGS.md).

### Published v0.0.26 baseline — historical


**v0.0.26 full conversion, game entry, hosted CI and publication completed.** The
final helper/export run on Windows 11 / Docker Desktop WSL 2 completed all 3,551
NPC models and 2,526 terrain regions. The strict packaged actor-ground gate passed
with zero unresolved findings. Its verified HDF is 3,489,693,696 bytes, SHA-256
`da3f80b3d7ebefe30c53031fdd29c34a094d0b486328daa46739a4a5ad6364a3`; Conversion elapsed was 1,566.061 seconds (26 minutes 6 seconds), excluding export, provisioning and emulator testing; the cached run
reported 78 warnings. WinUAE 6.0.3 played the opening
movie, entered Jiub's prison scene and responded to Enter/Escape. Local wrapper
validation passed 433 tests with 3 skips. See [v0.0.26 release notes](../../releases/notes/RELEASE-v0.0.26.md).

The cold offline rc1-identity Docker run remains historical evidence: 35 minutes
3 seconds, same HDF size, full conversion, strict actor-ground pass and WinUAE
game-entry check. Linux remains the established foundation; native Windows stays
experimental with known worker/cancellation failures. Hosted Docker CI and public
publication completed for v0.0.26; they remain pending for v0.0.27-rc2. See [rc1 scope](../../releases/notes/RELEASE-v0.0.26-rc1.md),
[Windows evidence](../validation/VALIDATION-WINDOWS-2026-10-02.md) and
[Docker evidence](../validation/VALIDATION-DOCKER-2026-10-02.md).

### Earlier gameplay and performance checkpoints

**Top engineering priority:** reduce world-terrain build time and avoid
unnecessary recompilation between runs. The [toolkit roadmap](BUILD_TOOLKIT_ROADMAP.md)
puts `vfXXXX` phase profiling, persistent reuse and duplicate BSP/collision work
as an ongoing priority alongside host support; speculative QCC acceleration
remains future work. The build machine
build completed world-terrain in 4232.5 seconds, then failed image assembly's
world/journal receipt check. rc6 repairs that receipt and provides checked
[image recovery](../../IMAGE_RECOVERY.md). The maintainer has since reported successful
rc3 private-test assembly with 23 explicitly accepted contact findings. That rc3 result remains historical evidence. Current rc7 actor-fit validation
is recorded separately below.

**Source reconciliation:** see [RECONCILE-v0.0.25-rc1.md](../merges/RECONCILE-v0.0.25-rc1.md). Earlier native results describe the original candidate, not the merged runtime.

**Previous source release: v0.0.25**, completion-driven character-model scheduling and verified reuse,
original-model torch and source-region HUD,
including the rc8 crash correction. See [v0.0.25 scope](../../releases/notes/RELEASE-v0.0.25.md) and
[validation](../../validation/v0.0.25-source.json). Target playtesting remains pending.
The regular, very brief fist blink every 1–2 seconds is still open. The
static asset gallery and broad scenery coverage remain future work.
The maintainer completed rc7 engine/image recovery with strict actor checking and no
waiver: 2026-10-01 23:49:33 to 2026-10-02 00:00:28 +03:00, about 10m55s.
The reported HDF is 3,221,258,240 bytes, SHA-256
`20b63b78c95f5fbcba5b741bf7ee8dd14e7ff57c1cede4f0ce6fdcfc6837d1b8`.
Source commit `176524e0fc8f4f3e07163282d8f2a81e42a9cfce` passed GitHub run
36925716217; the maintainer verified the prerelease downloads. These are reported
build/publication results, not a claim of successful runtime playtesting.

Subsequent rc7 playtesting found an F-then-V crash. The host regression reproduces
an invalid access through a negative collision-tree root in brush lighting.
rc8 uses each model's visible face range instead. See [release notes](../../releases/notes/RELEASE-v0.0.25-rc8.md)
and [validation](../../validation/rc8-source.json). Target torch retesting is pending;
final release remains blocked until this regression is checked in the emulator.

World-terrain profiling, reusable conversion results and reduced BSP/collision
work are the top engineering priority. Native Windows/MSYS2 remains the
preferred native Windows direction. The earlier untested status is superseded
by the native Windows and Docker/WSL 2 results at the top of this document.
GPU asset conversion and GPU-assisted QCC remain proposals, not implemented
acceleration. The configurable WSL2 RAM default is not a performance result.

The prior rc3 Linux rebuild passed 21 stages, including area and Balmora
interiors, then failed with `ENOSPC` while copying world-terrain BSPs into the
final scene. The world-terrain stage did not pass; image assembly was not
reached. That result is separate from the native compile and asset-free image checks for later checkpoints.

The Seyda Neen boundary uses ground coverage, preserving detailed Seyda Neen AND
Balmora. The frozen survey still supplies 2,526 terrain/water regions. Shoreline
triangles retain original wet/dry samples; the water datum remains source Z=0.
Outside the two towns, other scenery, settlements and actors remain future work.

Universal source XYZ, local XYZ and the map cross use the live simulated player
position. The optional compass/heading HUD defaults off; `dbg compass on` enables it. M/N typing is protected from the
Amiga screen shortcuts; intentional desktop access is debug Alt+M. Ctrl debug
noclip flight is twice Shift speed. Editable keymaps are separate from settings,
with a maintained [control reference](../../KEYMAPS.md). Unexplored-map masking is a
TODO and is explicitly outside rc1.

The rc7 fitter addresses the previously reported 23 contact cases using the
actual quantized idle mesh. The strict production audit remains unchanged;
its measured result is recorded in the current validation receipt. Inventory, general quest execution and complete playthrough
acceptance remain future work. See [candidate verification](../../releases/notes/RELEASE-v0.0.25-rc7.md)
and [terrain conversion](../../WORLD_TERRAIN.md). Published dev1 and v0.0.24 archives
remain immutable.

Source review also confirms a separate [character-state gap](../../CHARACTER_STATES.md):
the converted Balmora Dreamer is disabled by original startup logic and appears
later through a quest-conditioned enable transition. Contact acceptance does not
verify that transition or justify unconditional new-game presence. Fargoth, the
dock guard, Vodunius and the Addamasartus slaves likewise have progression-related
behavior that must remain distinct from geometric placement correction.

### RC3 recovery baseline (historical)

**AmiWind v0.0.24-rc3 — maintainer-requested recovery candidate.** All 2,935
base-master NPC/creature records map to 3,551 successfully converted assets.
There are 29 exact-model opt-in geometry allowances, bounded at 1,024 triangles.
Dagoth Ur retains the original mask/crest geometry and a larger texture atlas.
The gallery browser now owns its mouse cursor and supports paging and scrolling.
The old pale-face blotches traced to stale palette lookup columns; RC3 repairs
lighting/fog tables and adds a packaging consistency check.

Vivec and the cliff racer use selected authored idle poses and retain their
height above the gallery floor. These are static inspection poses, not a full
creature animation system. Conversion coverage does not certify every model's
appearance. Gallery return, greeting previews and search remain available.

Grounding still resolves residents in their owning sub-cell and preserves
copies. All reported Balmora floater references pass the mesh-contact check,
but 23 broader contact findings remain unresolved. The three new RC2 walking
stalls have a collision-trace correction; old positive-Y stairs10 and exact wedge
reports remain open. The candidate carries the failed contact audit; the normal
production image gate still requires a complete pass. Method 1 remains the
loading default. See [RC3 scope](../../releases/notes/RELEASE-v0.0.24-rc3.md).

### RC1 baseline (historical)

**AmiWind v0.0.24-rc1 — candidate for Welcome to Balmora.**

Balmora now includes 43 destination interiors (42 city interiors plus Tharys
Ancestral Tomb), 93 NPC placements (90 living and three authored corpses), and
80 living NPC voice sets. Original links cover 70 exterior entrances and two
additional same-room Fighters Guild links. All 43 maps passed native loading;
all 70 entrance/return routes and both internal links passed targeted native
checks. Ordinary walking checks cover the reported stairs/arches except the
unresolved positive-Y report. The exact stairs/rock wedge is also still open.

Full selected interior geometry is retained, including distant-origin towers
and previously omitted dressing. The checklist records stair collision and
slope classification, ground-material repairs, clearer gold e/H glyphs, shared
NPC targeting, the guard's final dock post and filename packaging corrections.
These are local checks, not maintainer acceptance of every route or the full game.

The accepted Strider, frozen-frame Loading... box, Shift+V, 90-degree FOV,
base player hull and race/sex eye heights remain. Balmora has 64 overlapping
regions; Seyda Neen has 25 regular regions plus the intro pier and ring
courtyard. Loading replaces a BSP synchronously. Background streaming,
whole-map polygon-density analysis, full NPC services, schedules, combat and
quest simulation remain future work. Greetings use a bounded authored fixture.

Stable v0.0.23 and the published dev5 prerelease remain unchanged. Final
v0.0.24 needs the maintainer's green light. See [RC scope](../../releases/notes/RELEASE-v0.0.24-rc1.md),
[complete checklist](../investigations/INVESTIGATION-v0.0.24-rc1.md),
[conversion lessons](../../BALMORA_CONVERSION_LESSONS.md) and
[Amiga naming constraints](../../RELEASE_WORKFLOW.md#amiga-limitations).

### Previous checkpoint notes

**AmiWind v0.0.24-dev4: Seyda Neen subdivision, opening controls and teleport shortcuts.**

Seyda Neen now has 30 overlapping regular regions plus compact arrival-pier and
Census ring-courtyard BSPs. The first ship exit uses the compact pier. Shared
coordinates, overlap, hysteresis and state restoration extend the Balmora method;
frozen-frame Loading... presentation remains the default. Both exteriors cap
effective distance at 540 to stay within their certified overlap.

`dbg tp` opens the destination picker; direct shortcuts include `balmora`,
`seydaneen`, `prisonship` and the other converted scene names. Seyda Neen interior
lookup works from Balmora. Choose defaults highlighted, review has page numbers,
Shift+V replaces bare numeric distance presets, and the Census front exit stays
locked during registration. See [dev4 scope](../../releases/notes/RELEASE-v0.0.24-dev4.md) and
[investigation findings](../investigations/INVESTIGATION-v0.0.24-dev4.md).

Seyda Neen, thirteen town interiors, Addamasartus, the prison ship and Balmora's
exterior are converted. Balmora uses 64 overlapping resident regions and return
Strider travel. Dev2 restores missing architectural facades, repairs two concave
underpass colliders, the guard's final approach and Talk hints. Race/sex now
selects eye height; the measured base player body and Quake 90-degree FOV remain.

Maintainer playtest: dev3 Balmora regions/sub-cells work surprisingly well and are a
promising basis for the wider world. The Strider is explicitly accepted: leave
its conversion unchanged. Balmora often feels faster than Seyda Neen; this
observation remains distinct from matched measurements. The loader replaces
one BSP synchronously and does not yet stream in the background.

See [earlier findings and evidence](../investigations/INVESTIGATION-v0.0.24-dev2.md),
[mesh mapping notes](../../MESH_TIPS_AND_TRICKS.md), [race heights](../../PLAYER_MOVEMENT.md#original-race-based-heights)
and [roadmap](../../ROADMAP.md). Boat performance still needs optimization; the matched
v0.0.23/dev1 test did not reproduce a new slowdown. Boundary loading remains
synchronous. Balmora interiors, most services, combat, broader NPC behaviour, day/night sky
and blight remain unfinished. Full natural-opening and citywide walking acceptance
are still open; focused checks do not close those items.

### Historical context

The following describes the preceding v0.0.22 release.

v0.0.22 promotes the reconciled v0.0.21-dev8 source checkpoint to the current
normal public release without adding gameplay features. The dev7 boot checker,
launcher, dry-run builder and version generator remain preserved. TTF paper output
stays preferred; bitmap-derived paper ink defaults to the approved filled candidate,
with JSON/CLI opt-out. The small character UI, other menus and dialogue retain their
existing fonts. CPU-job detection tolerates a failed process CPU-count query.
See [v0.0.22 scope](../../releases/notes/RELEASE-v0.0.22.md) and [paper settings](../../PAPER_FONT_OPTIONS.md).

Whole-pipeline parallel scheduling remains pending. This source merge does not
claim a new Amiga/HDF build or emulator playtest. The maintainer completed all 17
stages of the earlier dev5 Steam build; that is separate historical evidence.

Dev7 makes the native preflight visible long enough to diagnose startup: after a
successful check it counts down for five seconds, with Space or Enter as an immediate
skip. The asset-free dry-run image now runs `AmiWindCheck` before `AmiWindDryRun`,
then shows the existing dry-run notice. This avoids relying on Amiga console
scrollback and makes the dry-run HDF a useful preflight test image. See
[dev7 scope](../../releases/notes/RELEASE-v0.0.21-dev7.md).

Dev6 added a two-layer startup diagnostics path. The native `AmiWindCheck` prints
its exact AmiWind version at entry and exit and reports guest-observable CPU/FPU,
AGA, PAL timing, Exec API and memory state. JIT, fastest-possible CPU mode,
cycle-exact policy and exact ROM-file identity remain host-side facts; the portable
FS-UAE launcher now enforces the accelerated reference profile, prints a checklist,
and maps the known ROM SHA-256 to Kickstart 3.1 A1200 40.68. See
[dev6 scope](../../releases/notes/RELEASE-v0.0.21-dev6.md).

Dev5 preserves the dev4 gameplay/world-mapping checkpoint and fixes host-side
font-source portability. GOG GOTY remains the preferred source installation: its
loose BookArt TTFs are preferred for rasterization. Steam GOTY normally lacks
those TTFs, so the build reports the difference and falls back to Bethesda FNT+TEX
font data rather than failing at the reading stage. See [dev5 scope](../../releases/notes/RELEASE-v0.0.21-dev5.md).

Dev4 packages Horstator's 28 September evening notes and the optional polygonal
POI-region design in WORLD_MAPPING_PLAN.md and ROADMAP.md. Region swapping and
assisted doorway simplification remain planned, not shipped.

Dev3 corrects the omitted Census room and dock approach distance, improves paper
contrast and Census wall-art conversion, and selects New Game by default. The
fixed Y/N/version index is in BUGS.md. Full opening acceptance remains pending.

The dev2 correction preserves the original invisible enclosure while fixing its
compound rotations. Focused native plank passage/containment passed; maintainer
confirmation and full opening acceptance remain pending.

The opening/character/save prototype and UI changes are described in
[the checkpoint notes](../../releases/notes/RELEASE-v0.0.21-dev3.md). Native validation is recorded
separately from implemented source; incomplete acceptance items remain open.
Numeric journal indices, globals, item counts and NPC script locals are separate
state. The intro stage only coordinates this opening UI sequence.

The following v0.0.20 and earlier notes are historical.

The standalone [FS-UAE launcher](../../FS-UAE-LAUNCHER.md) now speeds up repeat
playtests: latest-image selection, remembered ROM and generated local config.
This host-tool addition does not change the runtime or resolve the open freeze.

Maintainer chose maintenance first. The next milestone includes [dock character
creation and Census Office interiors/NPCs](../../CHARACTER_CREATION.md), attributes set,
and working [save/load with adjustable autosave history](../../SAVEGAME_PLAN.md). These are not v0.0.20 features.

Ship wave/hull ambience is reduced by 5 dB relative to v0.0.19. This release
documents the intermittent freezes; it does not claim to fix them. See
[release notes](../../releases/notes/RELEASE-v0.0.20.md).

**Open stability reports (28 September):** intermittent prison-ship exit freeze
and a separate dock/menu freeze with looping music on FS-UAE 3.1.66. The hatch
worked on retry. Both remain unresolved; see [bug register](../../BUGS.md).

New Game enters the first ship introduction with original voices, name entry,
speech-driven facial poses and bounded guard navigation. UI bars have distinct
colors and the optional outer frame defaults off. See [scope and verification](../../releases/notes/RELEASE-v0.0.19.md).
Version 0.0.19 also silences routine track-change notices when the debug overlay is off.
Dev5 refines menus, increases movie/logo resolution, hides transition console/debug
overlays by default, restores deck-guard speech and exposes town entrance names.
Compiler jobs default to available CPU capacity. Dev4 added the project-logo fade before that menu, title music and the selected
New Game opening track, maps the hatch surface and adds ship NPC body collision.
The disk indicator is optional and off by default. Optional streamed movie playback
precedes Jiub and supports Esc; see INTRO_VIDEO.md for source availability and tests. Dock/Census creation and the complete opening remain unfinished. The historical
state below describes preceding releases, not the complete current feature set.

The maintainer completed all 12 full game-data build stages with test-004 and
confirmed test-006 works on 28 September 2026. That v0.0.17 release included FS-UAE
autorun and the default `early_game_demo_start_1` town-center opening with
track 04. Final ROM-directory prompting and documentation updates follow that
confirmation; the engine is unchanged from test-006. Hosted CI is checked by
the maintainer when pushing the release commit. See [validation](../validation/VALIDATION-v0.0.17.md)
and [demo opening](../../EARLY_GAME_DEMO_START.md).

The published v0.0.16 release includes boot credits, a blue ordinary-water tint and
the 540 fog/draw default. See RELEASE-v0.0.16.md for the completed validation
record. The sections below preserve checkpoint-017 and consolidation history.
Created by FlyingFathead a.k.a. Horstator. Thanks to ChaosWhisperer.

### Project identity and build access, 28 September 2026

The maintainer selected **amiwind** as the repository name and
**https://github.com/FlyingFathead/amiwind** as the official project home.
This records the intended publication location; remote creation/publication
remains with the maintainer. The working README now identifies this URL.

Source 0.12.1.dev1 consolidates both public source components under one
`amiwind/` repository root. `engine/aga/` now contains authoritative native source;
the builder compiles an external copy instead of extracting and patching upstream.
Existing runtime C/header/QuakeC/preflight sources retain checkpoint-017 bytes;
a separate asset-free dry-run notice program has been added. Earlier
release ZIPs remain immutable. See REPOSITORY_LAYOUT.md for validation and paths.

The build tools now provide confirmed Ubuntu/Debian dependency installation, a
pinned optional SDK download, reference-version reporting, WSL/GOG discovery and
size/SHA-256 input checks. Outputs default to ignored out/. The asset-free CI
workflow compiles an engine and a public boot-notice HDF; see CI_DRY_RUN.md.
113 host tests, native compilation and a local notice-screen boot passed. Hosted
CI, clean installation and Windows/WSL full conversion were untested at that
historical checkpoint. Current host validation is recorded at the top; the
113-test count is historical.

Font/UI steering: prefer 16px or 14px Magic Cards with three ink shades plus
transparency. Use 12px only where space demands it; reject the monochrome 12px
trial. Match original Morrowind message/subtitle/dialogue box designs. The host
font preview is not an accepted final layout or native implementation. Detailed
choices and original input hashes are in UI_FONT_VARIANTS.md.

Historical Windows 11 build inquiry (priority superseded by the current
[roadmap](../../WINDOWS_BUILD_ROADMAP.md)): full-build instructions and toolchain were
Linux-oriented. WSL2 with Ubuntu was initially proposed first, without
validation. Native Windows needs build/path/dependency work, including the
hard-coded Linux font check and external cross-toolchain provisioning. The
Windows Morrowind installation supplies data files; Morrowind.exe is not executed
by the conversion path. That historical inquiry is superseded by the full
Windows and Docker build evidence at the top of this document.

Latest validated runtime: bounded Seyda Neen exterior and separate prison-ship
interior, streaming18-track music selection, three idle exterior NPCs, Nord
unarmed hands, menu/console, noclip, scene picker, live fog/cull distance and FPS.
Checkpoint-017 repairs the lower ship hull flattened by blanket reduction; it
preserves structural groups while retaining reduction elsewhere. Exterior map
is byte-identical to checkpoint-016. This remains a proof of concept.

At the archived checkpoint-017, 97 host tests passed against the final engine source. Native validation uses
FS-UAE3.1.66, A1200/AGA, 68040/FPU/JIT/max speed, 2MiB Chip +16MiB Z3 Fast,
Kickstart3.1 A1200 revision40.68. Heap reservation9MiB. No stock-A1200 or physical
hardware performance claim. Buildings are resident; music streams.

See CHECKPOINT_017_VALIDATION.md for exact hashes, checks and limitations.
Development source ZIP and private playable ZIP are immutable. Public source
contains no game/ROM data; private recovery packages contain user-supplied data.

### Historical priority — v0.0.16

Maintainer requested complete development recovery before moving sessions. That recovery backup is complete. The v0.0.16 release
updates build access, versioning, ordinary-water tint and the fog default. Next milestone is an opt-in reconstruction of the
opening sequence: audit original scripts/voice completion timing; implement the
first playable beat and dark bordered UI/subtitle/message boxes; evaluate an
optional converted Morrowind font. Original Fonts/*.fnt and *.tex are present.
At the preceding release there was no intro state machine, UI box implementation, converted original font,
Jiub/intro-guard actor or Census interior has yet been implemented.

Preserve existing readable/retro fonts, debug free-roam, scene links, hand paths,
ship method_001 and old checkpoints. New variants must be selectable and have a
rollback path. Never destructively replace an existing feature during experiments.

### Open issues and measured findings

- Roof/beam spikes and position-specific disappearing structures remain open.
  Native distance-cull on/off tests at two report poses produce identical scene
  crops, so the added fog-distance cutoff does not explain those sampled lines.
  Frustum/backface/BSP clipping and span depth ordering remain to investigate.
- Source triangles versus merged/split host geometry match at one nearby pose;
  a bounded serialized-BSP audit found no broken edge loops or reversed windings.
  This does not prove the whole converter/render path correct.
- Localized slowdown remains unassigned. Ship-only face suppression improved one
  short view trial from10.52 to12.44FPS; closer fog700→400 improved a different
  short comparison from11.46 to17.21FPS. Preserve camera/settings and do not
  treat these accelerated-emulator numbers as hardware benchmarks.
- Occasional music clicks/late updates remain. Underwater tint, exterior formation,
  deck holes and Silt Strider coverage remain open. Continuous lower-to-upper
  ship walking route and hatch open/closed state are not certified/implemented.
- NPC inventory/activity/dialogue, containers, full character generation, sky/day
  cycle, torches, combat, Balmora, Census interior and saves remain roadmap work.
- New small requests: move FPS to the left; add `dbg show fps` alias. Current
  `dbg fps on/off` works, but those two changes have not been made.

All recent maintainer coordinates and reusable LOD ideas are in SEYDA_NEEN_NEXT_STEPS.md.
OPTIMIZATION_HISTORY.md and the implementation journals preserve causes, trials
and known limitations. Correctness must accompany performance measurements.

### Final recovery handover update, 27 September 23:32–23:35 Helsinki

The latest chosen NEXT-build fog/culling default is **540**, superseding the450
proposal above. Current frozen dev2 still starts at700; live command:
`dbg fog distance 540`. Update config/runtime/menu reset/tests/docs together in
the next build, preserving the old packages and selectable distances.

New persistent rock/Silt Strider-port report: XYZ337 643 34, DEG304, P-16,
v0.0.15-dev2, image(20260927-203433).png. Maintainer screenshot shows a projecting
terrain/rock section with missing-looking lower geometry; exact source identity
and cause still require comparison. HUD reads28.4FPS in that one screenshot,
not a benchmark. Do not conflate the already-known omitted Silt Strider ACTI
with proof of this formation's geometry cause. Backup first; keep this open.

### 28 September 15:50 maintainer follow-up

The Silt Strider-port defect persists in v0.0.19 at XYZ260/417/30, DEG11, P-19;
the strider and driver are still absent. Track as AW-20260928-03 in [BUGS.md](../../BUGS.md).
The v0.0.20 maintenance work does not close this scene-conversion issue.


Latest dev3 maintenance also adds the two-line interaction layout (name in 12 px
Morrowind font, action in the console font), arrows/WASD choices, separate
fighting permission after hall acceptance, and persisted courtyard ring depletion.
The room audit reproduces94 unsupported old-map samples and restores all94 with
the original room section. General loot/icons, Fargoth return dialogue and status
effects are roadmap work, not completed gameplay.


#### Historical image recovery evidence — v0.0.25 candidates

The receipt-patched rc3 image reached QCC, then stopped on 23 known actor-contact
findings. The maintainer subsequently reported successful private-test image assembly
with exact-report acceptance: 144.664 seconds, 3,221,258,240 bytes, SHA-256
`b99358fc5342b8c8dfc827d4db8353acd113daad1420853d8b2a4865080acb47`.
The terrain was reused. This is a maintainer-reported rc3 diagnostic result; actor
production acceptance remains false and no emulator result is recorded.

rc6 keeps strict default acceptance, adds a separate explicitly requested
private-test option, and runs actor contact before terrain on new builds. The
retained rc3 scene reproduces all 23 at that early gate. Full rc6 game assembly
still awaits validation; do not promote diagnostic acceptance to a production
pass. All 373 source tests and a fresh native asset-free build pass.

The rc9 default game recipe includes the previously omitted NPC gallery. The
exceptional debugging-only `--no-npc-gallery` opt-out is recorded; a missing default catalogue is
an error. Recovery now schedules engine, gallery and image while retaining terrain.

**Outside approval is required for any exception affecting either gallery.**
Neither the NPC gallery nor the upcoming static-asset gallery may be disabled,
reduced or bypassed, including model/asset generation, catalogue coverage,
quality and validation, without a specific documented case or scenario **and
explicit approval from the project maintainer**. A builder or contributor cannot
approve its own exception. Build time, disk pressure and convenience do not
supply that approval. An opt-out flag is a mechanism for an approved exceptional
debugging case, not permission to choose that exception independently.

All NPCs and other game assets must remain intact, packaged and loadable by the
engine for the complete game to function properly. Skipping their creation
alongside either gallery is pointless and counterproductive: the final product
requires those assets anyway. An exceptional debug build must be labelled
incomplete and cannot redefine the complete game's required content. Runtime
loading may be on demand; this does not require every asset to reside in RAM
simultaneously. The static-asset gallery is still planned, not implemented.
