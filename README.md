<p align="center">
  <img src="resources/media/AmiWind_logo.png" width="900" alt="AmiWind: an open-source RPG engine for the Commodore Amiga">
</p>

# AmiWind

_Last updated with AmiWind v0.0.76-dev3 (23 December 2026)._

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

**The newest release is v0.0.75: Waiting For The Nerevarine.** It is about trade and the main quest, with no new space of its own:
money works as in the original game, with haggling and the Mercantile skill, silt strider fares that follow the driver's
disposition and services that charge their gold. The character and creature models do not pass the model shape check yet
and ship as an exception (the release notes' Known list). The headlines:

*New*

- Trading has a window of its own, as in the original: the merchant's wares and the player's as item pictures, tabs for
  each kind, an information box beside the item pointed at, and an offer box where the player names a price and the
  merchant accepts or refuses it. The player's side lists everything carried, a thing the merchant does not buy is refused
  with the game's own line, and a stack's count box asks the game's question.
- The hours of a rest age the spell effects of the people nearby, so a calm runs out with them. Water Walking holds every
  person and creature on the water, and a rest is refused while an aggressive actor is near.
- Personality and Luck count at their modified values in how people treat the player, and a person's disposition and
  own reputation are read and changed by scripts as in the original.
- Books, scrolls, notes and the journal use a new reading font by default: the game's book lettering with smoothed edges
  in the page's own colours. Pictures in books are shown again, on the page and in a picture view of their own.
- The journal draws its headings, topic names and quest names in the original's red, with the topic links in the
  original's colours.
- Repair works out its amount as the original does. The loading bar is a thinner bar in shaded gold.
- Tel Aruhn's arch floor is solid, and the passage through Ghostgate's gate building is open again.
- The automated walk searches a short way round rocks, fences and steep ground. `dbg gold` prints the player's gold and
  `dbg transactionlog` lists every change of it. The Toolkit's Live Feed can show a scripted session as video while
  someone watches it.
- Merchants' restocking wares stay on sale after they are bought, as in the original. Up to 64 magic effects are active
  on the player at once, where 32 were before.
- Models that are drawn stay in memory, and the program itself takes less of it: 246,760 bytes smaller, with 312,516
  bytes less reserved while it runs.
- Books, scrolls and the journal are laid out on the original's paper with the same margins.
- The Toolkit has a Playtest page, which starts an automated playtest and follows it with its log.
- The main quest's automated playthrough is written to rung 79, the way home from Red Mountain's citadels.

**Seen working in play**, by automated runs on the snapshots' images: the Barter window by its keys, a haggled offer and
a sale; a merchant's gold running out and coming back; the merchant's price under Charm, Fortify Personality and Fortify
Mercantile; silt strider fares under a Charm and an Admire, and the ride refused to a taunting player; paid services and
their gold, the gold of a bribe, a training session and a bought spell; persuasion kept through a save; the end lines of
a rest and a wait. On the v0.0.75-dev11 image, 18 of the 19 trade, travel and service checks passed. In the main
quest's automated playthrough, as that image left it, two of the 28 rungs up to Caius Cosades' recall had passed in play
with no teleport and no debug step: from Mehra Milo to Huleeya, and from the Souls' Rattle to Dagoth Gares. Eighteen more
had passed on earlier snapshots only through a declared intervention (seventeen with a teleport standing in for part of
the way, one with debug steps); they count as intervened, not played. The climb to the Ministry of Truth had not passed,
and the rungs after it were written and checked by the tests but not yet played on an image. How far each rung has been
played since is on [the main quest: tries and outcomes](docs/macros/quest-main.md#the-chain-rung-by-rung).

**Being worked on now:** every written rung of the main quest's automated playthrough, to its last (Dagoth Ur and the
Heart), run in play on an image; the creature merchants' trading and the restocking seen in play; the frame rate at the opening's docks and
ship; and the transaction log covering every item, not only gold.

**Known.** While a container's window, the console or the question after the player's death stays open outdoors, the frames
get longer within about ten seconds; closing it ends that. The fix is made for v0.0.76.

The detail of v0.0.75: the [v0.0.75 release notes](docs/releases/notes/RELEASE-v0.0.75.md), with its thirteen development
snapshots in the [changelog](docs/CHANGELOG.md). Its emulator presets are `AmiWind-v0.0.75-FS-UAE.fs-uae` and
`AmiWind-v0.0.75-WinUAE.uae`, both with 32 MB of Fast RAM. Being made next: that fix, a world built again from nothing, a
smaller use of memory, and the main quest played through end to end by script ([the roadmap](docs/ROADMAP.md)).

## Current development version

The development line is **v0.0.76-dev3**, the third snapshot of v0.0.76
([its notes](docs/releases/notes/RELEASE-v0.0.76-dev3.md); the one before: [v0.0.76-dev2](docs/releases/notes/RELEASE-v0.0.76-dev2.md)).
The first-person arms play the chop, slash or thrust the attack chooses, more of the original's magic is in
(Command Creature and Humanoid, Cure Corprus Disease, Reflect, Disintegrate Weapon and Armor, the burst of an area
effect), every fighter weighs its weapons and load by its own stats, followers keep up with the player, a dead body
lies along a slope, Red Mountain keeps its blight, the automated walk reaches Ghostgate and drops to a lower floor by
the fall rule, and the Toolkit has a Dev Tracker page. These changes are made and tested, not yet seen in play. Its
emulator presets are `AmiWind-v0.0.76-dev3-FS-UAE.fs-uae` and `AmiWind-v0.0.76-dev3-WinUAE.uae`, both with 32 MB of
Fast RAM. The creature and character models are not repaired yet.

**What v0.0.76 is for.** The main quest played through to its end in play by the automated playthrough, on the player's
own keys and windows, with no teleport and no debug step; the end of the main quest in Akulakhan's Chamber working as in
the original; and the game keeping its memory over a long session.

The automated playthrough is written to the end of the main quest in this snapshot (rungs 80 to 83 are new). How far
each rung has been played is on [the main quest: tries and outcomes](docs/macros/quest-main.md#the-chain-rung-by-rung).

**New in v0.0.76 so far**, snapshot by snapshot:
- The blow finds the Heart of Lorkhan, and Dagoth Ur's fight in the Heart chamber goes on when the player drops below his
  balcony: a fighter's harmful spell that lands counts as its attempt to hit, as in the original.
- Scripts see a change of place on every step from one outdoor cell to the next, and a loaded save no longer counts as
  one.
- The map of a room is a picture of the room from above, textured, with the parts placed in it and a soft edge to the
  unexplored part, in place of a grid of lines.
- The battle music ends when the fight is over: a fighter more than 7,168 units away no longer counts, and one that fled
  holds it for 10 seconds at most.
- Animation tables no model uses are given back at every map change, so the free Fast RAM no longer falls with every new
  kind of creature or person met; the renderer and the start take 59,392 bytes less.
- A room's floor holds under its rocks and boulders, where the ground under a rock reaching past its drawn shape was
  missed, mostly in the ice caves of Solstheim.
- A large room's fog and draw distance can be set in play, and less work is done each frame.
- The automated main quest is written to its end: from Ghostgate into Dagoth Ur's citadel, to the Heart, and out to Azura.

**Seen working in play**: nothing of this snapshot yet; its first image is being built. What v0.0.75 was seen doing
stands ([its notes](docs/releases/notes/RELEASE-v0.0.75.md)).

**Being worked on now:** every rung of the main quest run in play on the new image, the way back from Tel Fyr by Divine
Intervention among them; spells, potions and enchantments that raise or lower a stat changing what the stat does in play;
hostile creatures that run from the player on open ground; a room's map turned by the room's north marker; and the
Toolkit's Playtest page starting a real session.

## Earlier releases

The release before it, **v0.0.74: In Good Company**, brought followers who go through load doors with the player, alchemy
with every apparatus, and fights from a character's real health ([its notes](docs/releases/notes/RELEASE-v0.0.74.md), with
its nine development snapshots in the changelog). Before it, **v0.0.73: Enchant, Automate And Repair** brought enchanting with soul gems, wear and repair as in
the original, and a game that can be played by script ([its notes](docs/releases/notes/RELEASE-v0.0.73.md), with its eleven
development snapshots in the changelog). Before it, **v0.0.72: On The Roadmap Again** brought magic by the original's rules and mended the end of the main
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
**Where the game stands (11 December 2026):** you can go everywhere: every one of the 2,874 places of Vvardenfell, Mournhold and Solstheim (towns, wilderness, rooms, caves and ruins) is in the game. The road below follows 117 parts of the game: 9 for the lands and their places, 45 game systems, 8 for the game's scripts, 37 kinds of things you use in the world and the 18 quest lines. **6 of them play as in the original**, 73 work but are not complete yet, 0 are missing, and 38 are in the game but not yet tried in play. In 5 of them AmiWind does more than the original.

- **Vvardenfell.** 1,390 of its 1,390 outdoor cells of land and seabed and 1,131 of its 1,131 rooms, caves and ruins are in the game on CHIM, streamed as you walk, with the people and creatures the game places in them ([CHIM progress tracker](docs/chim/PROGRESS_TRACKER.md), [the map's colours](docs/chim/CHIM_PROGRESS_MAP.md)); every load door of the base game leads in and back out, except the few that are one-way in the original.
- **Tribunal, Mournhold.** Its city districts (11 of 11 cells) and 91 of its 91 rooms are in the game, reached from Ebonheart as in the original and walked from the palace to the Plaza, together with Tribunal's additions to Vvardenfell.
- **Bloodmoon, Solstheim.** 150 of its 150 outdoor cells of land and sea and 101 of its 101 rooms are built; one open sea joins it to Vvardenfell, so you can take the boat from Khuul or swim across, its quest and underwater entrances can be used, and its werewolves, its weathers and its ice are in.
- **Play.** Character creation through the opening; the inventory, the journal and the map; saving and loading, with what you change staying changed; combat and casting by the original's rules, with bows, crossbows and thrown weapons shot by you and by the people and a difficulty setting; keys, lockpicks, probes, traps and repair tools; skill books; talking, persuasion, the services and a companion's share; crime with witnesses, guards, fines and jail; alchemy; containers and bodies to search and to rest where they fall; people who react to a werewolf; plants picked; torches and lanterns that burn out after their time and go out in water, also in the hands of the people who carry them; weather with its storms and sounds, music and travel by silt strider, boat, gondola and guild guide; levelling and resting as in the original ([game features](docs/GAME_FEATURES.md)).
- **Dialogue, the journal and the quests.** The clickable topic words in conversation, lit under the pointer in the original's colours; the journal with dated entries and the quest book, its indexes kept by the dialogue and the scripts so that quests progress, the entry of the ending each quest reaches, quests moving under the finished ones (success and failure alike), a restart entry that reopens a quest, and dates read as in the original; the topic pages of the journal carry working links.
- **The game's scripts.** Of Morrowind's 528 scripts that do something, 520 run whole and 8 more are carried out by AmiWind's own code, which does every step of the script; Tribunal's 236 of 236 and Bloodmoon's 310 of 310 run whole. Of the 259 functions they call, 171 have the original's whole effect so far and 84 a part of it ([the MWScript tracker](docs/MWSCRIPT_FEATURES.md)).

**Beyond the original.** In 5 features AmiWind already does more than the original game:

- **Followers and companions:** A companion can copy the player's speed (the mimic speed mode, on by default), so it runs when the player runs. (The original: a follower runs only when it falls behind.)
- **Weapons:** An optional held block (Options > Controls): hold the right mouse button to raise the shield; whether the block holds is still decided by the original's formula. (The original: blocking is automatic whenever a shield is equipped; there is no block button.)
- **Weapons:** A missed blow is shown: the defender raises its shield or steps aside, without a second roll (the AmiWind combat style; the original style is a switch in Options > Controls). (The original: a failed roll is a swing through the air with the miss sound; there is no dodge.)
- **Weapons:** An option to fight without dice rolls: every swing in reach hits, while damage, armour, fatigue and condition keep the original's rules. (The original: whether a swing hits is always a roll.)
- **Death and bodies:** After a lost fight the death question offers a third choice, Retry fight, which puts everyone back where the fight began, with the health and fatigue they had then. (The original: the death question offers only to load the most recent save.)
- **The in-game map:** Named markers of your own on the map (256 by default), a Markers menu to find, rename and follow them, and a hot marker the compass points to. (The original: the map has no markers of the player's own.)
- **Keys, lockpicks, probes and repair tools:** The use key on a lock it does not open readies a lockpick the player carries (a short list to choose from when several kinds are carried, the best first), or says that none is carried. (The original: the use key on a locked door or container only plays the locked sound; a lockpick is readied from the inventory.)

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
**The version being made is v0.0.76**, in development as the snapshot v0.0.76-dev3; what it carries and the order of the rest are the [next versions](docs/ROADMAP.md#the-next-versions) of the roadmap, which is also the order of record; no dates are promised. Every system with its state: [game features](docs/GAME_FEATURES.md). Known problems: [the bug tracker](docs/BUGS.md).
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

The emulator presets of the current development version, v0.0.76-dev3, are
[`AmiWind-v0.0.76-dev3-FS-UAE.fs-uae`](resources/emulators/AmiWind-v0.0.76-dev3-FS-UAE.fs-uae) and
[`AmiWind-v0.0.76-dev3-WinUAE.uae`](resources/emulators/AmiWind-v0.0.76-dev3-WinUAE.uae); those of the newest release, v0.0.75, are
[`AmiWind-v0.0.75-FS-UAE.fs-uae`](resources/emulators/AmiWind-v0.0.75-FS-UAE.fs-uae) and
[`AmiWind-v0.0.75-WinUAE.uae`](resources/emulators/AmiWind-v0.0.75-WinUAE.uae); both start with 32 MB of Fast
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
