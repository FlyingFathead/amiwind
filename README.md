<p align="center">
  <img src="resources/media/AmiWind_logo.png" width="900" alt="AmiWind: an open-source RPG engine for the Commodore Amiga">
</p>

# AmiWind

_Last updated with AmiWind v0.0.70-dev6 (29 November 2026)._

An unofficial, experimental RPG engine and enthusiast project bringing Morrowind
to the Commodore Amiga, featuring CHIM: an AmiQuake-based engine and an asset
conversion pipeline that builds the game from your own legally obtained copy of
Morrowind, and, in time, a base for your own Amiga RPG adventures.

Like community projects such as
[OpenMW](https://openmw.org), [MGE XE](https://github.com/Hrnchamd/MGE-XE) and
[MWSE](https://github.com/MWSE/MWSE), AmiWind ships with no game data or proprietary assets.

*Not affiliated with or endorsed by Bethesda Softworks or ZeniMax. Please support the original creators: buy Morrowind.*

<p align="center">
  <img src="docs/images/amiwind-v0.0.32-gallery.gif" width="800" alt="AmiWind v0.0.32 in Vivec: ten in-game screenshots in turn">
</p>

<p align="center">Not painted backdrops: every frame is rendered in real time by the engine.</p>

More in the [gallery](docs/GALLERY.md).

## Where AmiWind stands

The framework of the Game of the Year edition is in the game, both expansions included: **Tribunal** with the city of
**Mournhold**, and **Bloodmoon** with the island of **Solstheim**, beside the whole of Vvardenfell. From your own copy of
Morrowind, Tribunal and Bloodmoon, AmiWind builds the three game files into one game for the Amiga. You can walk
Vvardenfell, take the road from Ebonheart into Tribunal's Mournhold, and cross the sea to Bloodmoon's Solstheim, with
their people, creatures, doors and scripts around you. It runs on CHIM Engine v0.2.2 with 32 MB of Fast RAM.

**The newest release is v0.0.69: Fix The World After You Put It Together.** It mends the world that v0.0.68 put together,
with no new world of its own. The headlines:

*New*

- The people of the world hold the weapons, shields and lights of their own records: whoever's own record carries a light
  takes it out at night by the original game's own rule (nobody whose record holds no light is given one), and every armed
  person and creature holds its own weapon.
- Bow, crossbow and thrown-weapon fighters shoot the rounds they carry and take up a melee weapon or their fists when the
  rounds run out.
- Plants, mushrooms and egg sacks are picked with one press, and Seyda Neen's outdoor plants and plant containers are
  drawn.
- The scripts' clock follows the game's, so the night events can start: Fargoth's night walk goes on to his stump.
- `dbg quest` shows every stage of every quest and where it is set.

*Fixed*

- The walking residents no longer snap back, voiced characters move their mouths, the sneak key toggles again and items
  can be dropped in every room.
- The werewolf form follows the game's rules for health, attributes, speed and witnesses.
- The open sea off Solstheim has no invisible wall, a place shows on the world map as soon as any cell of it is explored,
  and the game finds a usable screen mode on more graphics card setups.

The detail: the [v0.0.69 release notes](docs/releases/notes/RELEASE-v0.0.69.md), with its nine development snapshots in
the [changelog](docs/CHANGELOG.md). The release before it, **v0.0.68: Solstheim Is Here**, brought Bloodmoon's island into
the game ([its notes](docs/releases/notes/RELEASE-v0.0.68.md)), and **v0.0.67: Tribunal Introduced** brought Tribunal and
Mournhold ([its notes](docs/releases/notes/RELEASE-v0.0.67.md)). The emulator presets of this version are
`AmiWind-v0.0.69-FS-UAE.fs-uae` and `AmiWind-v0.0.69-WinUAE.uae`, both with 32 MB of Fast RAM.

The snapshot in development is **v0.0.70-dev6**, the sixth of v0.0.70 (title to come): the player shoots a bow, crossbow
or thrown weapon with arrows and bolts equipped in an ammunition slot, archers shoot at the actor they fight and their
shots pass everyone else, fighters swing, block, side-step, take blows, fall and get up as the original does, creatures
aim and attack by the original's rules, people and the player shield their faces in ash storms, blight storms and
blizzards, a trapped door's box says Trapped, a companion has a Companion Share window, and the regenerations in a
character's own spell list act ([its notes](docs/releases/notes/RELEASE-v0.0.70-dev6.md)). The fifth snapshot,
[v0.0.70-dev5](docs/releases/notes/RELEASE-v0.0.70-dev5.md) (a development snapshot, on GitHub main), made the silt striders call and the regions' winds, howls
and wilderness calls play, lit a thunderstorm's lightning, and mended armed creatures' shields and ranged fighters'
weapons. The fourth snapshot,
[v0.0.70-dev4](docs/releases/notes/RELEASE-v0.0.70-dev4.md), made the world's looping sounds and the weathers' rain,
thunder and winds play, a cursed item or a guarded chest summon its guardian, Bloodmoon's scripted containers open,
signposts, beds and shrines show their names, skill books raise their skill from the inventory, and a vampire's Sun
Damage, Corprus and a character's own abilities act. The third snapshot, [v0.0.70-dev3](docs/releases/notes/RELEASE-v0.0.70-dev3.md), made the spells that scripts add and
cast act, moved the swinging signs outdoors and made item scripts follow the original; the second,
[v0.0.70-dev2](docs/releases/notes/RELEASE-v0.0.70-dev2.md), brought keys, lockpicks, probes and the Open and Lock spells
on locks, repair tools, the creature box and the gallery's full turn, and the first,
[v0.0.70-dev1](docs/releases/notes/RELEASE-v0.0.70-dev1.md), took the Water Walking, storm-wind and journal-index rules.
The emulator presets are `AmiWind-v0.0.70-dev6-FS-UAE.fs-uae` and `AmiWind-v0.0.70-dev6-WinUAE.uae`, both with 32 MB of
Fast RAM.

## What already works

- **Vvardenfell.** All 1,409 exterior cells of the main island on CHIM (1,292 land and 117 sea), streamed as you walk;
  the tracker counts 1,390 of them as ready by its own rule, the cells with terrain data (land and flat seabed), so the
  two figures are two groupings of the same island ([what the tracker counts](docs/chim/CELL_TRACKER.md#what-we-count)).
  The open sea built around and between the islands adds sea cells of its own, which the tracker counts too (1,029 sea
  cells by Vvardenfell, 79 by Solstheim).
  1,121 of its 1,123 interiors as CHIM rooms (the prison ship and the census office are room maps of our own, in the
  game all the same), with the people and creatures the game places in them ([CHIM progress tracker](docs/chim/PROGRESS_TRACKER.md),
  [the map's colours](docs/chim/CHIM_PROGRESS_MAP.md)). Every load door
  of the base game leads in and back out.
- **Every room of the three game files is in the game:** 1,134 of 1,134 interiors of Morrowind, 96 of 96 of Tribunal and
  98 of 98 of Bloodmoon, with the exterior cells of all three, and every load door leading in and back out except the few
  that are one-way in the original.
- **Tribunal, Mournhold:** its five districts and all of its rooms are in the game, reached from Ebonheart as
  in the original and walked from the palace to the Plaza, together with Tribunal's additions to Vvardenfell. Of its 236
  scripts, all 236 run.
- **Bloodmoon, Solstheim:** its 144 land cells and the open sea around them (79 sea cells) and all of its rooms are built,
  one open sea joins it to Vvardenfell, so you can take the boat from Khuul or swim across, its quest and underwater entrances can be used, and its
  werewolves, its weathers and its ice are in. Of Bloodmoon's 310 scripts, all 310 run.
- **Play:** character creation through the opening; the inventory, the journal and the map; saving and loading, with what
  you change staying changed; combat and casting by the original's rules; talking, persuasion and the services; crime with
  witnesses, guards, fines and jail; alchemy; containers and bodies to search; plants picked; torches and lanterns, also in the hands of the people who carry them; weather, music and
  travel by silt strider, boat, gondola and guild guide; levelling and resting as in the original
  ([game features](docs/GAME_FEATURES.md)).
- **Dialogue, the journal and the quests:** the clickable topic words in conversation; the journal with dated entries
  and the quest book, its indexes kept by the dialogue and the scripts so that quests progress, the entry of the ending
  each quest reaches, quests moving under the finished ones (success and failure alike), a restart entry that reopens a
  quest, and dates read as in the original; the topic pages of the journal carry working links.
- **The game's scripts:** of the 1,074 scripts the original uses, 1,066 run and 7 more are AmiWind adaptations, where
  AmiWind's own code does every step of the script; of the 259 functions they call, 166 have the original's effect in
  play in full so far and 87 in part ([the MWScript tracker](docs/MWSCRIPT_FEATURES.md)).
- **Hardware:** the target is an A1200-class machine with AGA, a 68040 with FPU, 2 MiB Chip and 32 MiB Fast RAM, in
  emulators with JIT; accelerators such as the PiStorm are a route to real hardware. The figures so far come from
  emulators and the Raspberry Pi 4B ([real hardware](docs/REAL_HARDWARE.md)).

## What comes next

With the framework in place, the next work is playing it through:

- **Weapons and the werewolf:** every character's and creature's weapon use as in the original (stance, attack types,
  reach, blocking, bows), the measured frame cost of the carried lights, and the rest of the werewolf form (its
  refusals, view and icon).
- **Quests:** playing Tribunal's and Bloodmoon's quests through from start to finish.
- **Talking:** conversation with the creatures that have lines, and the Companion Share entry.
- **The journal's dated quest entries:** they carry no link spans yet.
- **Solstheim on the world map:** each of its sites with a marker of its own.
- **Frame rate:** the heaviest places, Mournhold's districts above all, which run at 8 to 16 frames a second in the
  emulator.
- **The base game's last parts:** the end of the main quest in the Heart Chamber, pickpocketing, making your own enchantments, schedules by the time of day, and smoother shores.

**The next version** carries the expansions on to their finished content, taking the open entries of v0.0.69's list first, the game rules first, and the rest of the open plan follows. How complete the game is, area by area (the worlds, the game systems, the scripts, the interactive things and the
quests), with each feature's state, the way it follows and its open work, is the
[road to a feature-complete game](docs/ROADMAP.md#the-road-to-a-feature-complete-game) at the top of the roadmap, which
is also the order of record; no dates are promised. Every system with its state: [game features](docs/GAME_FEATURES.md). Known problems: [the bug tracker](docs/BUGS.md).

## Build it from your own Morrowind

**Original Morrowind game files are required. You must provide your own copy**, and you need your own licensed
Amiga Kickstart 3.1 ROM to run the result. The repository includes neither. AmiWind recommends the GOG GOTY edition
(the best tested; the Steam GOTY edition is a supported fallback with bitmap fonts). More: [About AmiWind](docs/ABOUT.md).

On Ubuntu/Debian (or Ubuntu under WSL), compile with:

```sh
./build.sh --autoinstall
```

and, with FS-UAE installed, build and run in one go:

```sh
./build.sh --autoinstall --autorun-fs-uae \
  --kickstart-file "/path/to/your/kickstart-3.1-a1200.rom"
```

`--autoinstall --plan` shows the setup steps without installing anything. On Windows start with
`.\setup-windows.cmd -Plan` (experimental; [Windows setup guide](docs/WINDOWS_BUILD.md)). A normal build includes
everything the release ships, Tribunal and Bloodmoon read by default where you own them (`--no-dlc` for the base game
alone). The recorded v0.0.31 Seyda Neen maps (`--seyda-recorded DIR`) are optional and NOT RECOMMENDED since v0.0.31
([which Seyda Neen is in my build](docs/LINUX_BUILD.md#which-seyda-neen-is-in-my-build)). For a quick test image of one
spot: [MiniWind: the test ground](docs/MINIWIND.md) and the [build type reference](docs/MINIWIND_PLAYTESTER.md).

**If a build fails, send the file `logs/BUILD-REPORT-<run>.txt`** from the build workspace (`out/` by default; the
build prints where it is): one file with what failed and every setting, kept on your computer until you send it
([when a build fails](docs/LINUX_BUILD.md#when-a-build-fails)). **A build that stopped, out of memory included, is
never started over:** do not delete the build folder, run the same command again from the same folder, and the
finished work is taken back; the build's last lines say what to change first
([the build stopped or ran out of memory: what now?](docs/LINUX_BUILD.md#the-build-stopped-or-ran-out-of-memory-what-now)).

The emulator presets of this version are
[`AmiWind-v0.0.69-FS-UAE.fs-uae`](resources/emulators/AmiWind-v0.0.69-FS-UAE.fs-uae) and
[`AmiWind-v0.0.69-WinUAE.uae`](resources/emulators/AmiWind-v0.0.69-WinUAE.uae); both start with 32 MB of Fast
RAM, the requirement. The presets of earlier versions are beside them in [resources/emulators](resources/emulators/). Everything
else about building and playing: [Building and playing](docs/BUILDING_AND_PLAYING.md), the
[Linux build guide](docs/LINUX_BUILD.md) and the [FS-UAE launcher](docs/FS-UAE-LAUNCHER.md).

## Where to read more

- Every document, by topic: [the documentation index](docs/README.md) · every release with its notes:
  [releases](docs/releases/README.md) · the history of every version: [changelog](docs/CHANGELOG.md)
- Project: [FAQ](docs/FAQ.md) · [Gallery](docs/GALLERY.md) · [Project state](docs/PROJECT_STATE.md) ·
  [Roadmap: the road to a feature-complete game](docs/ROADMAP.md) · [Open bug reports](docs/BUGS.md)
- How it works: [Architecture](docs/ARCHITECTURE.md) · [CHIM](docs/chim/README.md) ·
  [CHIM progress tracker](docs/chim/PROGRESS_TRACKER.md) · [Game features](docs/GAME_FEATURES.md)
- Building: [Building and playing](docs/BUILDING_AND_PLAYING.md) · [Build dependencies](docs/BUILD_DEPENDENCIES.md) ·
  [Release workflow](docs/RELEASE_WORKFLOW.md)
- Development: [Repository layout](docs/REPOSITORY_LAYOUT.md) · [Project rules](docs/PROJECT_RULES.md) ·
  [Earlier README sections](docs/README_ARCHIVE.md)
- Licences and credits: [About AmiWind](docs/ABOUT.md) · [Licensing and credits](docs/LICENSING_AND_CREDITS.md)

## About

Created by **FlyingFathead a.k.a. Horstator**.
**Official project repository:** [FlyingFathead/amiwind](https://github.com/FlyingFathead/amiwind).

Thanks to: **ChaosWhisperer**, and to the people of the SAKU (Finnish Amiga Users Group) community, especially
**tohtoris** and **jvaltane**, for beta testing and tips on hardware implementation, and **jtsiren** for positive
feedback.

AmiWind runs on the CHIM engine, built on GPLv2 code from **id Software's Quake** (John Carmack and the id team) and
its Amiga port **AmiQuake** (Peter McGavin, NovaCoder, Stephen Leary). The CHIM builder that converts your own
Morrowind files is GPLv3 ([LICENSE](LICENSE)). The public source package holds no Quake or Morrowind game data, ROMs
or compiled AmiWind executable; game images you build yourself are private build outputs. Copyrights stay with their
holders; the full statement is in [About AmiWind](docs/ABOUT.md).

> Massive thanks to everyone in the Amiga community who have been willing to
> share code and ideas to make this dream come true to a beloved platform.
> *May the wind be on your back!*

---

<p align="center"><i>AmiWind is brought to you by <a href="https://github.com/FlyingFathead/">FlyingFathead</a></i></p>
