<p align="center">
  <img src="resources/media/AmiWind_logo.png" width="900" alt="AmiWind: an open-source RPG engine for the Commodore Amiga">
</p>

# AmiWind

_Last updated with AmiWind v0.0.72-dev10 (8 December 2026)._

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

**The newest release is v0.0.71: The Wolf Is Loose.** It mends the faults found by playing v0.0.70 and finishes the
werewolf's dealings with people, with no new world of its own. It is built from scratch, from an empty workspace with
nothing reused from earlier builds, as the check that the whole builder still produces the game end to end. The
headlines:

*New*

- People attack a werewolf on sight, the weaker ones flee, and no guard arrests it or talks to it.
- In werewolf form you are refused what the original refuses (taking, reading, opening, searching, talking, sleeping
  and readying magic), with the game's own line; doors open.
- A dead body rests on the ground where its death is drawn, on a slope too, and a knocked-out person lies where it falls
  and gets up there.
- Your hands, gloves and gauntlets meet the wrists in third person, and your body walks, runs, sneaks and jumps with a
  weapon drawn instead of gliding.
- The hammocks' cloth, the see-through parts of tapestries and lanterns and the cobwebs are drawn in rooms.

*Fixed*

- A fighter swings in a busy town, so the opening journey's summoned guard strikes you again in its fight.
- A body's search shows what the person carried in play, the combat readout shows what each blow takes, and the wild's
  creature points that rolled nothing roll again.

## Current development version

The development line is **v0.0.72-dev10**, the tenth snapshot of v0.0.72 (title to come), opened after the release.
It is the ninth snapshot's game with the lava river steam's sparks given their effect rows, and the rows that throw
their particles all round chosen apart from the steam, smoke and mist, which keep their places and sprites (in the
ninth snapshot the sparks could take them, the steam of the Dome of Serlyn among them); the creature and NPC models are
those of dev8 ([its notes](docs/releases/notes/RELEASE-v0.0.72-dev10.md)). The ninth snapshot
([its notes](docs/releases/notes/RELEASE-v0.0.72-dev9.md)) carried the Bound spells giving the player their weapon or
armour and their item to any person or creature that casts them, Detect Animal, Detect Key and Detect Enchantment
marking creatures, keys and enchanted things on the local map, Night Eye brightening the view, Spell Absorption,
Dispel, Swift Swim, Paralyze on the player, an Absorb that gives its caster what it takes, the elemental shields
hurting an attacker and diseases passed on by a blow; the ash mires' bubbles, the Solstheim ritual parts, the Sotha Sil
lights' sparks and the lava sparks moving as the original's particles, and the chimneys of Mournhold's districts
smoking. The eighth snapshot
([its notes](docs/releases/notes/RELEASE-v0.0.72-dev8.md)) carried a person's head drawn as one rigid piece by default,
see-through smoke puffs in their emitter's own colour, the effects of the kept mist statics, censers and steaming pools
and machines, each spell's look following its own effect again, a table of all 143 magic effects, the placed items of
268 rooms back in their places, a worn item's script run once, and build units keyed by the data each one reads. The
seventh snapshot
([its notes](docs/releases/notes/RELEASE-v0.0.72-dev7.md)) carried the dark red of Akulakhan's Chamber kept in that
chamber only, the first step of per-area palette sets, Akulakhan drawn from the ledge of his chamber, fixes to the end
of the main quest, faster and more reusable build steps, and a bug register that shows each entry's status, since when,
and the part of the game it belongs to. The sixth snapshot
([its notes](docs/releases/notes/RELEASE-v0.0.72-dev6.md)) carried the player's jump, air movement, fall and Levitate by
the original's rules, `dbg aw nerevarine` (a fully equipped character at the end of the main quest), and a builder stop
on the cliff racer's model; the creature and NPC models are the same as in dev5 and their outer measurements are not
enforced in this line yet. The fifth snapshot ([its notes](docs/releases/notes/RELEASE-v0.0.72-dev5.md)) carried the fixes of the end of the main
quest (the game no longer stops when Dagoth Ur is struck down, he stays in the Facility Cavern after a reset in play,
and the Heart of Lorkhan no longer fights), nine room actors the build had left out, the original's five kinds of
effect (waterfall mist, water spray, steam, smoke and bubbles) drawn where the original places them, the item
information box laid out as the original's, `dbg vanish` for clean shots, the census office's hearth and candles after
New Game, crossing an area corner without a stall, and the guar by the reduction method picked from the gallery; the
builder's slow steps run faster. Earlier in the line, the four snapshots before it brought a build that needs far less memory (a 32 GB computer builds
every stage), no stall on arriving in a town, saves that keep all state in longer games, the class choice of character
creation as in the original, people's bodies that follow what they carry, the rooms' small decorations and every stage
of the Telvanni stronghold at Uvirith's Grave, a looted body that loses what was taken from it, windows that hold the
world behind them, the first-person arms and the carried weapon kept through every map change, Sotha Sil's hot oil pools
as drifting, rippled layers, and the actor reduction methods compared in the gallery on real people. The detail of each
snapshot is in the [changelog](docs/CHANGELOG.md) and its notes in `docs/releases/notes/`
([the roadmap](docs/ROADMAP.md)). Nothing of dev10 has been seen in play on its own image yet; its effect rows were
counted in a scripted session on a test build of dev9 with its changes. The emulator presets are
`AmiWind-v0.0.72-dev10-FS-UAE.fs-uae` and `AmiWind-v0.0.72-dev10-WinUAE.uae`, both with 32 MB of Fast RAM.

## Earlier releases

The detail of v0.0.71: the [v0.0.71 release notes](docs/releases/notes/RELEASE-v0.0.71.md), with its seven development
snapshots in the [changelog](docs/CHANGELOG.md). The release before it, **v0.0.70: Weather The Storm**, gave the world its weather
and its sounds and brought the fighting, the locks and the magic closer to the original's rules
([its notes](docs/releases/notes/RELEASE-v0.0.70.md)); **v0.0.69: Fix The World After You Put It Together** mended
the world that v0.0.68 put together ([its notes](docs/releases/notes/RELEASE-v0.0.69.md)); **v0.0.68: Solstheim Is Here**
brought Bloodmoon's island into the game ([its notes](docs/releases/notes/RELEASE-v0.0.68.md)), and **v0.0.67: Tribunal
Introduced** brought Tribunal and Mournhold ([its notes](docs/releases/notes/RELEASE-v0.0.67.md)). The emulator presets of
this version are `AmiWind-v0.0.71-FS-UAE.fs-uae` and `AmiWind-v0.0.71-WinUAE.uae`, both with 32 MB of Fast RAM. The
hammocks' cloth, a body resting on a slope and the gloves and gauntlets at the wrists have been seen in play, and so
have the people's reactions to a werewolf in scripted game sessions and the opening journey's fight; the rest is still to
be seen in play ([the roadmap](docs/ROADMAP.md)).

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
  you change staying changed; combat and casting by the original's rules, with bows, crossbows and thrown weapons shot by
  you and by the people and a difficulty setting; keys, lockpicks, probes, traps and repair tools; skill books; talking,
  persuasion, the services and a companion's share; crime with witnesses, guards, fines and jail; alchemy; containers and
  bodies to search and to rest where they fall; people who react to a werewolf; plants picked; torches and lanterns, also in the hands of the people who carry them; weather with its
  storms and sounds, music and travel by silt strider, boat, gondola and guild guide; levelling and resting as in the
  original ([game features](docs/GAME_FEATURES.md)).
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

- **Weapons and the werewolf:** the last of every character's and creature's weapon use (a fighter changing its weapon
  in a fight, what a person holds following what it carries, a shown hit outside a fight, a creature's hit travel), the
  measured frame cost of the carried lights, and the rest of the werewolf form (its refusal sounds, the quick keys, its
  view and screen and its icon), with Night Eye and the Detect effects.
- **Storms:** the storm sprites' cost measured on the Pi 4B, and the falling rain, snow and ash, which are off until
  measured.
- **Quests:** playing Tribunal's and Bloodmoon's quests through from start to finish.
- **Talking:** conversation with the creatures that have lines.
- **The journal's dated quest entries:** they carry no link spans yet.
- **Solstheim on the world map:** each of its sites with a marker of its own.
- **Frame rate:** the heaviest places, Mournhold's districts above all, which run at 8 to 16 frames a second in the
  emulator.
- **The base game's last parts:** the end of the main quest in the Heart Chamber, pickpocketing, making your own enchantments, schedules by the time of day, and smoother shores.

**The next version, v0.0.72 (in development as v0.0.72-dev10),** carries the expansions on to their finished content, taking the open entries of v0.0.71's list first, the game rules first, and the rest of the open plan follows. How complete the game is, area by area (the worlds, the game systems, the scripts, the interactive things and the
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
[`AmiWind-v0.0.72-dev10-FS-UAE.fs-uae`](resources/emulators/AmiWind-v0.0.72-dev10-FS-UAE.fs-uae) and
[`AmiWind-v0.0.72-dev10-WinUAE.uae`](resources/emulators/AmiWind-v0.0.72-dev10-WinUAE.uae); both start with 32 MB of Fast
RAM, the requirement (the newest release's are `AmiWind-v0.0.71-FS-UAE.fs-uae` and `AmiWind-v0.0.71-WinUAE.uae`). The presets of earlier versions are beside them in [resources/emulators](resources/emulators/). Everything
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
