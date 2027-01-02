# AmiWind v0.0.79: Slim Fit

_Last updated with AmiWind v0.0.79 (2 January 2027)._

Release, 2 January 2027. Running on CHIM Engine v0.2.2. Previous release: [v0.0.78: Vivec Arena Is Open](RELEASE-v0.0.78.md).

Happy New Year! The Amiga image has lost some weight over the holidays, so this release is called Slim Fit. A fit and healthy
new year to everyone.

The whole game, both expansions included, now fits on one 2 GB partition with room for saves. It loads with far fewer disk
commands, sounds steadier on slow machines, and starts and plays on a real THEA1200, slowly for now. The three snapshots are
[v0.0.79-dev1](RELEASE-v0.0.79-dev1.md), [dev2](RELEASE-v0.0.79-dev2.md) and [dev3](RELEASE-v0.0.79-dev3.md). The emulator
presets are `AmiWind-v0.0.79-FS-UAE.fs-uae` and `AmiWind-v0.0.79-WinUAE.uae`, both with 32 MB of Fast RAM.

## What v0.0.79 is

The version is about size and about slow machines. No space of the game is new, and nothing was left out to make it smaller:
every packed file unpacks to exactly the bytes it was made from. 32 MB of Fast RAM is required. It does not draw faster than
v0.0.78; that work comes next ([roadmap](../../ROADMAP.md)).

The changes are checked by the native and Python tests. What has been seen in play is listed below; the rest is changed and
not yet seen in play.

## New

### The game's size

- **One partition instead of two.** The disk image is 1.93 GB, where v0.0.78's is 3.86 GB. 100 MiB stay free for saves.
- **What is packed:** the world's cells and sectors, the rooms, Mournhold, Solstheim and the sea, the models, the sounds and
  the area table, in blocks of 16 KiB ([packed files](../../chim/WORLD_FORMAT.md#packed-files-on-the-disk)). Only the blocks a
  read touches are unpacked, and each carries a checksum of its true bytes.
- **What it costs in memory:** 109,900 bytes of Fast RAM, taken once, when the first packed file opens.

### On slow machines and on the THEA1200

- **Loading asks the disk for less.** Five loads in a row took 30,858 disk commands, where they took 170,322, counted
  in an emulator. How much time it saves on a real drive has not been measured.
- **Sound at low picture rates.** The game prepares as much sound as its long pictures need, so old sound is not played again.
  Clicks, blows and doors join the prepared sound soon after they start; this takes 32 KiB of Fast RAM, and
  `dbg prompteffects off` brings the old way back.
- **Typing a name** counts every key pressed during a long picture.
- **Start options** can be given on the start line, such as the size of the surface store.
- **The THEA1200:** the settings file and a short start guide are in the playtest package
  ([AmiWind on the THEA1200](../../THEA1200.md)). On a real one the third snapshot draws about 1.5 pictures a second in the opening ship and 2.4 to 2.7 in Seyda Neen, no faster than the first one, and its sound hardly crackles any more.

### The game

- **The player's death fills the screen,** in third person and without the bars, until the body lies on the ground. The
  question whether to load a save comes one and a half seconds later, names the save as the save list does, and loads only
  that one ([the views](../../THIRD_PERSON.md)).
- **Photo mode keeps the fog.** Ctrl+F switches it.
- **A loaded game keeps its view.** Each load used to turn the player a little.
- **Dead creatures lie as whole bodies,** and the mist of tombs and caves is a faint haze instead of white dots.
- **Goodbye lights up** under the pointer in a conversation.
- **A body a quest has laid out can be searched,** such as the tax collector's near Seyda Neen.
- **The Vivec Arena Duel** is a submenu of its own under Extras.

### Repaired

- **The game could end beside a dead skeleton.** A head drawn partly below the picture wrote over the store of drawn surfaces
  ([SURFACE-CACHE-CHAIN-BROKEN-79](../../bugs/SURFACE-CACHE-CHAIN-BROKEN-79.md)).
- **The weapon stays in the hand while the shield is raised,** in first person: it used to vanish until the shield
  came down ([BLOCK-HIDES-WEAPON-79](../../bugs/BLOCK-HIDES-WEAPON-79.md)).
- **Gauntlets and gloves cover the whole hand and wrist** in first person. A patch of bare skin came through the cuff of all
  65 pieces in the three games ([FP-GAUNTLET-BARE-WRIST-79](../../bugs/FP-GAUNTLET-BARE-WRIST-79.md)).
- **People and creatures near Seyda Neen and Vivec keep their places.** Most creatures around Seyda Neen were gone as soon as
  the player stepped from the town's map into the country beside it, and after loading a save. The places an older save
  holds are put right when their person or creature is met again
  ([OUTDOOR-CREATURES-REGRESSION-66](../../bugs/OUTDOOR-CREATURES-REGRESSION-66.md)).
- **A container with a long name** no longer writes its name over the word Inventory in its window
  ([LOOT-WINDOW-LAYOUT-60](../../bugs/LOOT-WINDOW-LAYOUT-60.md)).

### The automated playthrough and the debug tools

- The main quest's walks in Balmora follow roads recorded in play, and a walk keeps off open edges.
- A fighter goes at a foe that shoots, finds its way to another floor, and does not step off a landing.
- `dbg goto roads stuck on` lets a stuck walk go on over the nearest recorded road.

## Seen in play, and not yet

**Seen on a real THEA1200:** the first and the third snapshot start there, and the opening, the prison ship and Seyda Neen were
played with both, Balmora with the first. In the third one the sound hardly crackles any more, not even where the opening
film gives way to the ship ([AmiWind on the THEA1200](../../THEA1200.md)).

**Seen on emulated Amigas,** the repairs of this release with test programs on the files of the second and third snapshot:

- the player's death over the whole screen, and Goodbye lit up under the pointer;
- a longsword, a war axe, a mace, a dagger and throwing knives that stay in the hand while the shield is raised, through
  two blocked blows as well;
- six pairs of gauntlets and gloves from the three games that cover the wrist, and the bare wrist back when they are off;
- a container with a long name, its name on a row of its own;
- people and creatures round Seyda Neen and Balmora in their places after a walk to the coast, a save and a load;
- a fight with the dead of the Andrano tomb to its end;
- in recorded walks, the main quest from the Dwemer puzzle box as far as Caius Cosades's order to find the Urshilaku. Huleeya
  finished one fight, and the character died on the road to the camp. The saves of these walks carry the mark that debug
  commands leave, so they are not counted as played without help until they are repeated on clean saves.

**Not seen in play on this version yet:** the Vivec Arena Duel over a real null modem cable and between two machines; the
prompt effects judged by ear.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM, and both emulator presets are set to it. With less memory parts of the game run, but that is
below the requirement.

## In-game checklist for this release

The checklists of [v0.0.78](RELEASE-v0.0.78.md), [v0.0.79-dev1](RELEASE-v0.0.79-dev1.md), [dev2](RELEASE-v0.0.79-dev2.md) and
[dev3](RELEASE-v0.0.79-dev3.md) stand.

## Known in this build

- **The character and creature models are still unsettled.** They are the models of v0.0.78, unchanged. The model shape check
  only warns about them, and they ship as an exception to it until they are repaired
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
- **A pose with a speaking mouth** is not covered by the repair of the pressed poses and can still be pressed.
- **A game does not go back to an older version and on again without loss.** A save that an older version wrote after this one
  can hold wrong places near Seyda Neen and Vivec. They stay as they are; `dbg oldplaces next` puts them right, on a copy
  of the save ([how](../../SAVEGAME_PLAN.md#where-outdoor-actors-stand-and-a-save-two-versions-write-v0079)).
- **A person whom a quest script moved outdoors** can be back at the old place later in the game
  ([MWSCRIPT-MOVED-ACTOR-PLACE-LOST-79](../../bugs/MWSCRIPT-MOVED-ACTOR-PLACE-LOST-79.md)).
- **Bare hands in first person:** an Argonian's fingers glitter more than in the original (their colour is the original's own),
  and the arms of a Khajiit man and of an Argonian are redder than there ([FP-FINGER-COLOUR-79](../../bugs/FP-FINGER-COLOUR-79.md),
  [FP-KHAJIIT-ARM-RED-79](../../bugs/FP-KHAJIIT-ARM-RED-79.md)).
- **With the shield raised both arms are bare,** whatever gauntlets are worn
  ([FP-GUARD-ARMS-BARE-79](../../bugs/FP-GUARD-ARMS-BARE-79.md)).
- **Mournhold has an invisible wall:** the player is stopped at two places of an open platform in Godsreach, with nothing
  drawn there. The roadmap moves the districts back for it. *Regressed* - Mournhold: the city districts, back from plays as the original to seen in play
  ([MOURNHOLD-PLATFORM-INVISIBLE-WALL-79](../../bugs/MOURNHOLD-PLATFORM-INVISIBLE-WALL-79.md)).
- **A quick save that fails says so only in the console,** not on the picture. The earlier saves stay intact. Saves from the menu
  and autosaves do show a message ([QUICKSAVE-FAILURE-NOT-ON-SCREEN-79](../../bugs/QUICKSAVE-FAILURE-NOT-ON-SCREEN-79.md)).
- **Roads painted on the ground** still have steps at their edges
  ([CHIM-TERRAIN-TEXTURE-BLOCKY-43](../../bugs/CHIM-TERRAIN-TEXTURE-BLOCKY-43.md)).
- **The water's edge runs in saw-tooth steps** at ponds and along the coast. Its repair needs the whole land built again and is
  planned for v0.0.80 ([INLAND-SHORE-29](../../bugs/INLAND-SHORE-29.md)).
- **No picture is drawn faster than in v0.0.78.** The measured work on that is for the next version.
- **The duel has run between emulated machines only,** not between two real ones and not over a real cable.
- The Known list of [v0.0.78](RELEASE-v0.0.78.md) stands.
