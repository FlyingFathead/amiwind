<p align="center">
  <img src="resources/media/AmiWind_logo.png" width="900" alt="AmiWind: an open-source RPG engine for the Commodore Amiga">
</p>

# AmiWind

_Last updated with AmiWind v0.0.74-dev9 (16 December 2026)._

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

**The newest release is v0.0.73: Enchant, Automate And Repair.** It brings enchanting with soul gems, wear and repair
as in the original, and a game that can be played by script, with no new space of its own. It is built with the verified
parts of earlier builds reused, not from an empty workspace. Its character and creature models do not pass the model
shape check yet and ship as an exception, and the dialogue window's topic colours are made and tested but not yet seen in
play (the release notes' Known list). The headlines:

*New*

- Enchanting: a creature that dies under the player's Soultrap fills a soul gem, a filled gem recharges an enchanted
  item or makes a new one in an enchanting window of its own, and an enchanted arrow, bolt or thrown weapon casts its
  effect on what it hits.
- Wear and repair: a worn armour piece wears where a blow lands and is taken off at 0 until repaired, and the repair
  window stays open between tries and shows what decides a try.
- Held lights burn down and go out by the original's rules, also in water, and a quick load brings back the light and the
  hands as saved; lockpicks and probes are held in the hand.
- The inventory plays the original's sounds and lights the row under the pointer; Mark and Recall work; the original's
  sounds for landing, swimming and lava play, with every sound record of the original mapped to its event.
- Rain falls by default in rain and thunderstorms, in first and third person (`dbg atmos 2` stops the drops,
  `dbg atmos 3` brings them back).
- Playing by script: a stats gym for testing, debug commands that walk to a person or thing and use it, fight and loot,
  heal, ready the hands, rest and wait, a recorder for macros that run by name, and a report of every open window.

*Fixed*

- The Imperial Prison Ship's upper deck and the Census and Excise Office are drawn whole, Balmora loads at 32 MB of Fast
  RAM every time, message boxes fit every text, and the console prints a map's title as written.
- The dialogue window's topics are lit under the pointer in a darker and a lighter gold (made and tested, not yet seen in
  play).

Seen in play during the version: held lights burning down, going out in water and coming back after a quick load,
self-enchanting in its own window with an effect editor that offers each effect its own ranges, the repair window and
lists, Mark and Recall, the inventory rows' hover colours, the console's help window and its paged listings, the prison
ship's upper deck and the census office drawn whole, and the fight command that swings; and, by the maintainer on a
Raspberry Pi 4B, Socucius Ergalla's mouth moving with his voice lines, the census office's second room drawn whole, and
the rain with its lightning and sounds. The other changes are made and tested but not yet seen in play. On a Raspberry
Pi 4B the prison ship, the docks and the towns run slower than in v0.0.72 (the release notes' Known list).

## Current development version

The development line is **v0.0.74-dev9**, the ninth snapshot of v0.0.74, made after the v0.0.73 release (the newest
release stays v0.0.73). The first snapshot added the werewolf form's own sounds and a claws-readied attack, the stats
gym's stations, `dbg autodialogue` for talking to a character by script, and the dialogue window's own colours; the
second the werewolf's paws while sneaking, the gym's ring made to hold up in play, weapon skills trained by every blow
that passes the hit chance, and the first automated playthroughs; the third the werewolf's first-person view as the
original has it, the werewolf's death camera drawing the body from its first frame and `dbg drawlist` to name what a
frame drew, the item under the view taking the focus and the automated walk stopping beside a low target, the gym's fall
shaft and shooting line, and a debug script's line condition that survives a place load; the fourth the player's own
bow, crossbow and thrown weapon on the fight's sheet, so a shot is rolled with Marksman and scores the weapon's damage
instead of a bare-handed blow's, three fixes of the stats gym, `dbg tp id` and `dbg interact` aiming at an object by the
box the use key tests, and the automated dialogue's guided steps reaching the command whole; the fifth fixed what the
gym's shooting line found on the fourth snapshot's image (a fight that starts before a creature's first think, and a
fight that begins during the player's swing, which no longer strikes that swing twice), named the Marksman uses on the
shooting line's end line, and carried the first run of the macro library in the game; the sixth made the debug
teleport to an item, container, plant or named activator stand only where the use key's focus is the object, gave the
automated walks, talks and fights one aim point (a person at three quarters of its drawn height, a creature at the
middle of its drawn body), and carried the main quest from the start of the game to the rank of Blades Apprentice as
seven automated runs, each from the save before it, with a tries ledger and a page of outcomes per quest; the seventh
adds a casting tracker that checks the spells, powers and scrolls of the three masters by automated runs, Divine and
Almsivi Intervention by the original's rule, a Telekinesis that reaches by the effect's magnitude, a Paralyze that holds
every fighter, an orbit round an object for the debug use of objects, an aim at a load door's use box, a scripted
conversation that scrolls the topic list, security chances near 0 worked out in single precision as the original works
them out, and the main quest continued past the rank of Blades Apprentice as automated runs; the eighth makes a fight start
from a character's real health and keep every blow, names what ended each rest, gives every spell of the three masters
its row in the spell table, makes the automated fight ask the blow's own target rule before a swing, lets the use key
talk again at once after a conversation window, carries companions and followers through doors by the original's
follow rules, and walks more of the Vivec informants' roads door by door; the ninth lowers an actor's magicka and fatigue by the effects of a fight, names each item's use in the inventory's key line and lets a potion be named and made several times over, makes a summoned creature fight its summoner's foes, lets a caster wear its bound items at once, gives a person the armour and clothing it is given, makes fighters drink the potions they carry and use their enchanted items with one combat decision per reaction, carries a follower through a load door to the player's side with its follow still running, and ends a script's travel that stops just short of its target after two seconds near it. Each is made and tested; the notes say per
change what is seen in play: the claws striking once readied and the
gym's ring were seen on the first snapshot's image, the bow's and the crossbow's shots rolled with Marksman on the fourth
snapshot's, 17 of the macro library's 20 entries passed on that image, all seven runs of the main quest passed on the
fifth snapshot's, and the casting tracker's tries of scrolls and the main quest's rung 8 ran on that image too; the
Paralyze holding a fighter was seen in play on the sixth snapshot's image, the main quest's third dream and its walked
road passed in play on the seventh snapshot's image, the casting tracker's 52 batches ran on the sixth snapshot's image,
and the other changes to the game itself of the seventh, eighth and ninth snapshots are not seen in play yet
([release notes](docs/releases/notes/RELEASE-v0.0.74-dev9.md), [the eighth snapshot's](docs/releases/notes/RELEASE-v0.0.74-dev8.md), [the seventh snapshot's](docs/releases/notes/RELEASE-v0.0.74-dev7.md),
[the sixth snapshot's](docs/releases/notes/RELEASE-v0.0.74-dev6.md),
[the fifth snapshot's](docs/releases/notes/RELEASE-v0.0.74-dev5.md),
[the fourth snapshot's](docs/releases/notes/RELEASE-v0.0.74-dev4.md),
[the third snapshot's](docs/releases/notes/RELEASE-v0.0.74-dev3.md),
[the second snapshot's](docs/releases/notes/RELEASE-v0.0.74-dev2.md), [the first snapshot's](docs/releases/notes/RELEASE-v0.0.74-dev1.md)).
Its emulator presets are `AmiWind-v0.0.74-dev9-FS-UAE.fs-uae` and `AmiWind-v0.0.74-dev9-WinUAE.uae`, both with 32 MB of
Fast RAM.

## Earlier releases

The detail of v0.0.73: the [v0.0.73 release notes](docs/releases/notes/RELEASE-v0.0.73.md), with its eleven development
snapshots in the [changelog](docs/CHANGELOG.md). Its emulator presets are `AmiWind-v0.0.73-FS-UAE.fs-uae` and
`AmiWind-v0.0.73-WinUAE.uae`, both with 32 MB of Fast RAM. Being made next: rebaking one character at a time, the
remaining sounds, more rooms in the stats gym, the other windows tested through the screen report, and the character and
creature models brought to the model shape check ([the roadmap](docs/ROADMAP.md)).

The release before it, **v0.0.72: On The Roadmap Again**, brought magic by the original's rules and mended the end of the main
quest ([its notes](docs/releases/notes/RELEASE-v0.0.72.md), with its ten development snapshots in the changelog). Before it, **v0.0.71: The Wolf Is Loose**, mended the
faults found by playing v0.0.70 and finished the werewolf's dealings with people
([its notes](docs/releases/notes/RELEASE-v0.0.71.md)); **v0.0.70: Weather The Storm** gave the world its weather
and its sounds and brought the fighting, the locks and the magic closer to the original's rules
([its notes](docs/releases/notes/RELEASE-v0.0.70.md)); **v0.0.69: Fix The World After You Put It Together** mended
the world that v0.0.68 put together ([its notes](docs/releases/notes/RELEASE-v0.0.69.md)); **v0.0.68: Solstheim Is Here**
brought Bloodmoon's island into the game ([its notes](docs/releases/notes/RELEASE-v0.0.68.md)), and **v0.0.67: Tribunal
Introduced** brought Tribunal and Mournhold ([its notes](docs/releases/notes/RELEASE-v0.0.67.md)). The emulator presets of
v0.0.72 are `AmiWind-v0.0.72-FS-UAE.fs-uae` and `AmiWind-v0.0.72-WinUAE.uae`, both with 32 MB of Fast RAM. Lava's
harm and god mode, the class choice, the held light, Levitate, Restore Health and Water Walking, the Bound Dagger,
Detect Animal, the end of the main quest's fixes and Akulakhan seen from the ledge have been seen working in play or in
scripted sessions; the rest is still to be seen in play ([the roadmap](docs/ROADMAP.md)).

## What already works

<!-- BEGIN GENERATED README-WORKS: tools/complete_game.py render from docs/complete-game.json; do not edit by hand -->
**Where the game stands (11 December 2026):** you can go everywhere: every one of the 2,874 places of Vvardenfell, Mournhold and Solstheim (towns, wilderness, rooms, caves and ruins) is in the game. The road below follows 117 parts of the game: 9 for the lands and their places, 45 game systems, 8 for the game's scripts, 37 kinds of things you use in the world and the 18 quest lines. **8 of them play as in the original**, 70 work but are not complete yet, 0 are missing, and 39 are in the game but not yet tried in play. In 4 of them AmiWind does more than the original.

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

Every system, place, script, thing you use and quest line by name, with where it stands and what is still missing: the [road to a feature-complete game](docs/ROADMAP.md#the-road-to-a-feature-complete-game).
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
**The version being made is v0.0.74**, in development as the snapshot v0.0.74-dev9; what it carries and the order of the rest are the [next versions](docs/ROADMAP.md#the-next-versions) of the roadmap, which is also the order of record; no dates are promised. Every system with its state: [game features](docs/GAME_FEATURES.md). Known problems: [the bug tracker](docs/BUGS.md).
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
[`AmiWind-v0.0.74-dev9-FS-UAE.fs-uae`](resources/emulators/AmiWind-v0.0.74-dev9-FS-UAE.fs-uae) and
[`AmiWind-v0.0.74-dev9-WinUAE.uae`](resources/emulators/AmiWind-v0.0.74-dev9-WinUAE.uae); both start with 32 MB of Fast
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
