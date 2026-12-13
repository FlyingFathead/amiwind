<p align="center">
  <img src="resources/media/AmiWind_logo.png" width="900" alt="AmiWind: an open-source RPG engine for the Commodore Amiga">
</p>

# AmiWind

_Last updated with AmiWind v0.0.73-dev10 (13 December 2026)._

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

**The newest release is v0.0.72: On The Roadmap Again.** It brings magic by the original's rules, the end of the main
quest mended, the original's effects drawn and the rooms filled in, with no new space of its own. It is built with the
verified parts of earlier builds reused, not from an empty workspace. Its character and creature models do not pass the
model shape check yet and ship as an exception (the release notes' Known list). The headlines:

*New*

- Magic: the Bound spells give their weapon or armour, Detect Animal, Detect Key and Detect Enchantment mark the local
  map, Night Eye brightens the view, and Spell Absorption, Dispel, Swift Swim, Paralyze, the Absorb effects, the
  elemental shields, Shield, Charm and the effects on Fight and Flee act; a diseased blow passes its disease on.
- You jump, move in the air, fall and levitate by the original's rules.
- The original's waterfall mist, water spray, steam, smoke and bubbles are drawn where the original places them, with
  see-through smoke, moving particles and sparks.
- The rooms carry their small decorations, Seyda Neen its lanterns and signs, Uvirith's Grave every stage of the
  stronghold, and nine room actors that were missing are in their rooms.
- Character creation offers the original's class choice, a person's head is drawn as one rigid piece, and a looted body
  loses what was taken from it.

*Fixed*

- The end of the main quest: the game no longer stops when Dagoth Ur is struck down, the Heart of Lorkhan stays out of
  the fight, Akulakhan is drawn from the ledge of his chamber, which keeps its dark red, and the way out is open.
- Each spell shows its own look again, a worn item's script runs once, and every open window holds the world behind it.
- Large rooms load faster (measured on test builds, not yet seen on the release image), arriving in a town or crossing
  an area corner no longer stalls, and a long game no longer refuses its saves.

## Current development version

The development snapshot is **v0.0.73-dev10**, the tenth of v0.0.73, Enchant, Automate And Repair. The game itself is as
in v0.0.73-dev9; this snapshot carries what test sessions in the emulator saw on v0.0.73-dev9. Seen in play there: held
lights that burn down, go out in water and come back after a quick load, self-enchanting in its own window with an
effect editor that offers each effect its own ranges, the repair window and lists, the inventory rows' hover colours,
the console's help window and its paged listings, the prison ship's upper deck and the census office drawn whole, a
spell cast just after a load, a test batch's death handler that stays quiet over map loads, guards that leave a dead
summoned creature alone, and a shrine's blessing box with every button label inside its frame; the fight command that
swings was seen in play on v0.0.73-dev8. The other changes of the snapshots before it are made and tested but not yet
seen in play.

**New**

- Carried lights, repair and enchanting are marked seen in play on the roadmap, and the notes say change by change what
  was seen in play.
- Five bug entries are closed as seen working in play on v0.0.73-dev9.

The snapshots before it are in the [changelog](docs/CHANGELOG.md): **v0.0.73-dev9** (lockpicks and probes held in the
hand with their own model, `dbg werewolf` printing what each view draws, look book pages at the spots of reported
faults; [notes](docs/releases/notes/RELEASE-v0.0.73-dev9.md)), **v0.0.73-dev8** (macros for the gameplay recorder,
automated fights made ready, a census office start for tests, the Toolkit's Faces page;
[notes](docs/releases/notes/RELEASE-v0.0.73-dev8.md)), **v0.0.73-dev7** (enchanted shots, walking to a person or thing
and using it, automated fights, face cameras for stills; [notes](docs/releases/notes/RELEASE-v0.0.73-dev7.md)),
**v0.0.73-dev6** (every character model baked again, so a hair surface no longer pulls a face in behind it;
[notes](docs/releases/notes/RELEASE-v0.0.73-dev6.md)), **v0.0.73-dev5** (the Imperial Prison Ship's upper deck, a stats
gym for testing, the Options window saved on close; [notes](docs/releases/notes/RELEASE-v0.0.73-dev5.md)),
**v0.0.73-dev4** (enchanting with soul gems, wear and repair, message boxes that fit every text, Mark and Recall, every
sound of the original mapped; [notes](docs/releases/notes/RELEASE-v0.0.73-dev4.md)) and v0.0.73-dev3 to dev1 (the
inventory sounds, lights that burn out, a progress bar; [dev3](docs/releases/notes/RELEASE-v0.0.73-dev3.md),
[dev2](docs/releases/notes/RELEASE-v0.0.73-dev2.md), [dev1](docs/releases/notes/RELEASE-v0.0.73-dev1.md)). The detail of
this snapshot is in [its notes](docs/releases/notes/RELEASE-v0.0.73-dev10.md). Being made: the dialogue topic under the
pointer lit brighter than the others, rebaking one character at a time, the remaining sounds, more rooms in the stats
gym, the other windows tested through the screen report, and the character and creature models brought to the model
shape check ([the roadmap](docs/ROADMAP.md)). The emulator presets are `AmiWind-v0.0.73-dev10-FS-UAE.fs-uae` and
`AmiWind-v0.0.73-dev10-WinUAE.uae`, both with 32 MB of Fast RAM.

## Earlier releases

The detail of v0.0.72: the [v0.0.72 release notes](docs/releases/notes/RELEASE-v0.0.72.md), with its ten development
snapshots in the [changelog](docs/CHANGELOG.md). The release before it, **v0.0.71: The Wolf Is Loose**, mended the
faults found by playing v0.0.70 and finished the werewolf's dealings with people
([its notes](docs/releases/notes/RELEASE-v0.0.71.md)); **v0.0.70: Weather The Storm** gave the world its weather
and its sounds and brought the fighting, the locks and the magic closer to the original's rules
([its notes](docs/releases/notes/RELEASE-v0.0.70.md)); **v0.0.69: Fix The World After You Put It Together** mended
the world that v0.0.68 put together ([its notes](docs/releases/notes/RELEASE-v0.0.69.md)); **v0.0.68: Solstheim Is Here**
brought Bloodmoon's island into the game ([its notes](docs/releases/notes/RELEASE-v0.0.68.md)), and **v0.0.67: Tribunal
Introduced** brought Tribunal and Mournhold ([its notes](docs/releases/notes/RELEASE-v0.0.67.md)). The emulator presets of
this version are `AmiWind-v0.0.72-FS-UAE.fs-uae` and `AmiWind-v0.0.72-WinUAE.uae`, both with 32 MB of Fast RAM. Lava's
harm and god mode, the class choice, the held light, Levitate, Restore Health and Water Walking, the Bound Dagger,
Detect Animal, the end of the main quest's fixes and Akulakhan seen from the ledge have been seen working in play or in
scripted sessions; the rest is still to be seen in play ([the roadmap](docs/ROADMAP.md)).

## What already works

<!-- BEGIN GENERATED README-WORKS: tools/complete_game.py render from docs/complete-game.json; do not edit by hand -->
**How complete the game is (11 December 2026):** every one of the 2,874 spaces of Vvardenfell, Mournhold and Solstheim is in the game, and of the 117 features in five areas **8 play as the original**, 70 are partial, 0 are missing and 39 are not checked in play yet. In 4 of them AmiWind goes beyond the original.

- **Vvardenfell.** 1,390 of its 1,390 outdoor cells of land and seabed and 1,131 of its 1,131 rooms, caves and ruins are in the game on CHIM, streamed as you walk, with the people and creatures the game places in them ([CHIM progress tracker](docs/chim/PROGRESS_TRACKER.md), [the map's colours](docs/chim/CHIM_PROGRESS_MAP.md)); every load door of the base game leads in and back out, except the few that are one-way in the original.
- **Tribunal, Mournhold.** Its city districts (11 of 11 cells) and 91 of its 91 rooms are in the game, reached from Ebonheart as in the original and walked from the palace to the Plaza, together with Tribunal's additions to Vvardenfell.
- **Bloodmoon, Solstheim.** 150 of its 150 outdoor cells of land and sea and 101 of its 101 rooms are built; one open sea joins it to Vvardenfell, so you can take the boat from Khuul or swim across, its quest and underwater entrances can be used, and its werewolves, its weathers and its ice are in.
- **Play.** Character creation through the opening; the inventory, the journal and the map; saving and loading, with what you change staying changed; combat and casting by the original's rules, with bows, crossbows and thrown weapons shot by you and by the people and a difficulty setting; keys, lockpicks, probes, traps and repair tools; skill books; talking, persuasion, the services and a companion's share; crime with witnesses, guards, fines and jail; alchemy; containers and bodies to search and to rest where they fall; people who react to a werewolf; plants picked; torches and lanterns that burn out after their time and go out in water, also in the hands of the people who carry them; weather with its storms and sounds, music and travel by silt strider, boat, gondola and guild guide; levelling and resting as in the original ([game features](docs/GAME_FEATURES.md)).
- **Dialogue, the journal and the quests.** The clickable topic words in conversation, lit under the pointer in the original's colours; the journal with dated entries and the quest book, its indexes kept by the dialogue and the scripts so that quests progress, the entry of the ending each quest reaches, quests moving under the finished ones (success and failure alike), a restart entry that reopens a quest, and dates read as in the original; the topic pages of the journal carry working links.
- **The game's scripts.** Of Morrowind's 528 scripts that do something, 520 run whole and 8 more are carried out by AmiWind's own code, which does every step of the script; Tribunal's 236 of 236 and Bloodmoon's 310 of 310 run whole. Of the 259 functions they call, 167 have the original's whole effect so far and 88 a part of it ([the MWScript tracker](docs/MWSCRIPT_FEATURES.md)).

**Beyond the original.** In 4 features AmiWind already does more than the original game:

- **Followers and companions:** A companion can copy the player's speed (the mimic speed mode, on by default), so it runs when the player runs. (The original: a follower runs only when it falls behind.)
- **Weapons:** An optional held block (Options > Controls): hold the right mouse button to raise the shield; whether the block holds is still decided by the original's formula. (The original: blocking is automatic whenever a shield is equipped; there is no block button.)
- **Weapons:** A missed blow is shown: the defender raises its shield or steps aside, without a second roll (the AmiWind combat style; the original style is a switch in Options > Controls). (The original: a failed roll is a swing through the air with the miss sound; there is no dodge.)
- **Weapons:** An option to fight without dice rolls: every swing in reach hits, while damage, armour, fatigue and condition keep the original's rules. (The original: whether a swing hits is always a roll.)
- **Death and bodies:** After a lost fight the death question offers a third choice, Retry fight, which puts everyone back where the fight began, with the health and fatigue they had then. (The original: the death question offers only to load the most recent save.)
- **The in-game map:** Named markers of your own on the map (256 by default), a Markers menu to find, rename and follow them, and a hot marker the compass points to. (The original: the map has no markers of the player's own.)

Every feature with its state, the way it follows and its open work, area by area: the [road to a feature-complete game](docs/ROADMAP.md#the-road-to-a-feature-complete-game).
<!-- END GENERATED README-WORKS -->
- **Hardware:** the target is an A1200-class machine with AGA, a 68040 with FPU, 2 MiB Chip and 32 MiB Fast RAM, in
  emulators with JIT; accelerators such as the PiStorm are a route to real hardware. On a Raspberry Pi 4B with
  Amiberry's JIT it plays at about 10 to 50 frames a second depending on the scene (AmiWind v0.0.56-dev1, 29 October
  2026); the heaviest places still dip and optimising continues. No run on a PiStorm itself has been reported. The
  October 2026 figures from classic 68060 boards (under 1 frame a second, earlier builds) are the floor check that the
  game starts and fits in memory, not the target ([real hardware](docs/REAL_HARDWARE.md)).

## What comes next

<!-- BEGIN GENERATED README-NEXT: tools/complete_game.py render from docs/complete-game.json; do not edit by hand -->
The next work, feature by feature, as the roadmap keeps it:

- **Vvardenfell exteriors:** Smoother shores.
- **Wander, idle and travel:** Schedules by the time of day.
- **Weapons:** The last of every character's and creature's weapon use: a fighter changing its weapon in a fight, what a person holds following what it carries, a shown hit outside a fight, and a creature's hit travel.
- **Dialogue:** Conversation with the creatures that have lines.
- **The player's body and gear:** The rest of the werewolf form: its refusal sounds, the quick keys, its view and screen, and its icon.
- **Journal and quests:** Link spans in the journal's dated quest entries.
- **Weather:** The storm sprites' cost measured on the Raspberry Pi 4B, and the falling rain, snow and ash, which are off until measured.
- **Enchanting:** The Soultrap effect filling a gem when its target dies, recharging an item from a filled soul gem, and enchanting ranged and thrown weapons.
- **The in-game map:** Each of Solstheim's sites with a marker of its own on the world map.
- **Sneaking and stealing:** Pickpocketing.
- **Lights that can be carried:** Their frame cost on the Amiga, measured.
- **Bloodmoon: the main quest:** Played through from its start to its finish.
- **Tribunal: the main quest:** Played through from its start to its finish.
- **The builder, its caches and the gates:** Each reduced character and creature model keeps the original's outer measurements, its surfaces closed and its parts joined, and a build stops on a model that does not.
<!-- END GENERATED README-NEXT -->
- **Frame rate:** the heaviest places, Mournhold's districts above all, which run at 8 to 16 frames a second in the
  emulator. That is the emulator's slowest place, not the typical frame rate.
- **The base game's last parts:** the end of the main quest in the Heart Chamber, pickpocketing, making your own enchantments, schedules by the time of day, and smoother shores.

<!-- BEGIN GENERATED README-VERSION: tools/complete_game.py render from docs/complete-game.json; do not edit by hand -->
**The version being made is v0.0.73**, in development as the snapshot v0.0.73-dev10; what it carries and the order of the rest are the [next versions](docs/ROADMAP.md#the-next-versions) of the roadmap, which is also the order of record; no dates are promised. Every system with its state: [game features](docs/GAME_FEATURES.md). Known problems: [the bug tracker](docs/BUGS.md).
<!-- END GENERATED README-VERSION -->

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

**Memory: a full build of the whole game needs about 34 GiB to run at full speed on 22 cores, and at least about
15 GiB of memory, or of memory and swap together.** From v0.0.72 the outdoor world stage no longer holds the whole
world in one process: its main process peaked at 6.7 GiB in a whole-world build, against 25.5 GiB in the v0.0.71
build from scratch. Fewer workers (`-j`) do not make one process smaller. A build given 32 GiB runs every stage
without swap, three of them on 21 of 22 workers (about a quarter of an hour slower in all); with less, the large stages
run on fewer workers and take longer (about 5 h 40 min instead of under 4 for the outdoor world at 24 GiB, about
12 hours at 16 GiB). With less memory and swap than its largest process needs (the image step's, 11.1 GiB), a first
build stops in its first minute with the figures and what to change, instead of running out of memory hours in.
Every build prints this check at its start; `python3 tools/memory_need.py check` prints it without building
([how much memory a build needs](docs/LINUX_BUILD.md#how-much-memory-a-build-needs)).

**If a build fails, send the file `logs/BUILD-REPORT-<run>.txt`** from the build workspace (`out/` by default; the
build prints where it is): one file with what failed and every setting, kept on your computer until you send it
([when a build fails](docs/LINUX_BUILD.md#when-a-build-fails)). **A build that stopped, out of memory included, is
never started over:** do not delete the build folder, run the same command again from the same folder, and the
finished work is taken back; the build's last lines say what to change first
([the build stopped or ran out of memory: what now?](docs/LINUX_BUILD.md#the-build-stopped-or-ran-out-of-memory-what-now)).

The emulator presets of this version are
[`AmiWind-v0.0.73-dev6-FS-UAE.fs-uae`](resources/emulators/AmiWind-v0.0.73-dev6-FS-UAE.fs-uae) and
[`AmiWind-v0.0.73-dev6-WinUAE.uae`](resources/emulators/AmiWind-v0.0.73-dev6-WinUAE.uae); both start with 32 MB of Fast
RAM, the requirement (the newest release's are `AmiWind-v0.0.72-FS-UAE.fs-uae` and `AmiWind-v0.0.72-WinUAE.uae`). The presets of earlier versions are beside them in [resources/emulators](resources/emulators/). Everything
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
