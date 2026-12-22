# AmiWind v0.0.75-dev13 (in development)

_Last updated with AmiWind v0.0.75-dev13 (21 December 2026)._

Development snapshot, 21 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.74: In Good Company](RELEASE-v0.0.74.md). Previous snapshot: [v0.0.75-dev12](RELEASE-v0.0.75-dev12.md).

The thirteenth development snapshot of v0.0.75.

- **Merchants restock as in the original.** Wares marked as restocking stay on sale after they are bought.
- **Models stay in memory while they are drawn.** The model cache no longer drops a model on the screen to keep one that
  nobody sees.
- **Less memory.** The program is 246,760 bytes smaller and reserves 312,516 bytes less while it runs.
- **Outdoor fog takes less work to draw,** with the same picture.
- **More active magic effects.** Up to 64 on the player and 96 in all.
- **Books, scrolls and the journal** are laid out on the original's paper with the same margins.
- **The Toolkit has a Playtest page.** It starts an automated playtest and follows it with its log.
- **The main quest.** Its automated playthrough is written to rung 79.

Its emulator presets, `AmiWind-v0.0.75-dev13-FS-UAE.fs-uae` and `AmiWind-v0.0.75-dev13-WinUAE.uae`, both start with 32 MB
of Fast RAM, which the game needs.

## New since v0.0.75-dev12

All of these are checked by the native and Python tests and not yet seen in play.

### The game

- **Merchants' containers restock.** A restocking ware bought out of a merchant's chest stays in it, as in the original; an
  ordinary ware is gone when it is bought
  ([MERCHANT-RESTOCK-WARES-RUN-OUT-75](../../bugs/MERCHANT-RESTOCK-WARES-RUN-OUT-75.md)).
- **The model cache.** The passes over every actor look at a model without marking it as the newest, so a model that is
  drawn is not dropped for one that is not. Options > Video > Model cache turns it off (`aw_cache_peek`, on by default)
  ([MODEL-CACHE-LRU-PROMOTED-BY-UNSEEN-ACTORS-75](../../bugs/MODEL-CACHE-LRU-PROMOTED-BY-UNSEEN-ACTORS-75.md)).
- **The outdoor fog.** The fog is drawn row by row: scenery to the right of a row's last sky pixel is fogged without
  working out the sky behind it. The picture is the same. v0.0.75-dev12 had this as an option; it is now the default, also
  for settings saved by an older build. Options > Video > Fog pass switches back to Classic (`aw_fog_rows`)
  ([RENDER-FOG-PASS-COST-33](../../bugs/RENDER-FOG-PASS-COST-33.md)).
- **Active magic effects.** The player can hold 64 and everyone together 96; before, the limits were 32 and 64. A saved
  game keeps the player's effects and the others' apart. **A game saved with more than 64 effects should not be loaded in
  an older build**: that build loses the effects and what is saved after them
  ([MAGIC-ACTIVE-EFFECTS-CAP-32-75](../../bugs/MAGIC-ACTIVE-EFFECTS-CAP-32-75.md)).
- **Books, scrolls and the journal** use the original's paper and the same margins, with the picture cards on each page
  ([JOURNAL-LOOK-NOT-ORIGINAL-75](../../bugs/JOURNAL-LOOK-NOT-ORIGINAL-75.md)).
- **Dagoth Ur** keeps his 300 health while he is not loaded.
- **Memory.** The maps' and towns' tables are in the program once instead of in every unit that reads them, and six
  buffers are smaller, shared, or held only while they are used. The build refuses a new or grown reservation of 4 KB or
  more without a written reason, and a table compiled into more than one unit.

### Debug tools and automated play

- **The Playtest page.** The Toolkit's Playtest page starts one automated playtest at a time, shows its steps and the
  game's log, and can record it ([the page's own documentation](../../PLAYTEST_PAGE.md)). Starting a run needs the listener
  to be given a playtest folder.
- **The main quest's rungs 76, 78 and 79.** Rung 76 casts the Scroll of Mark below Ghostgate, rung 78 takes Keening from
  Citadel Odrosal on foot, and rung 79 comes home by the Scroll of Leaguestep and buys for the last fights. Rung 73's
  shopping also buys the way back and more healing.
- **`dbg interact` tries more ways to reach its target:** side steps round someone in the way, the player's own jump, and
  the player's own magic when the script names it. It says every way it tried, and proves the use with its own line.
- **New commands.** `dbg focus` says what the use key would take. `dbg landing` warns when the player lands inside
  something solid. `dbg npcaim` looks at a person's upper body. `dbg reader` reads and closes an open book for a script.
  `dbg inventory use` casts a scroll. `dbg effects` lists the active effects.
- **Scripts see a reply twice.** A script that looked for the same reply two times in a row missed it the second time when
  the first look succeeded at once
  ([DBGSCRIPT-LINE-LOST-AFTER-INSTANT-WAIT-75](../../bugs/DBGSCRIPT-LINE-LOST-AFTER-INSTANT-WAIT-75.md)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklist of [v0.0.75-dev12](RELEASE-v0.0.75-dev12.md#in-game-checklist-for-this-snapshot) stands. Made and tested, not
yet seen on an image:

- **Restocking.** At Nilvyn Drothan, buy two Standard Restore Health potions, close the window and open it again: there are
  still five. Buy a Fortify Health potion: its count falls.
- **The model cache.** Walk through a busy town: people and creatures are drawn without pauses. Options > Video > Model
  cache switches the old behaviour back for a comparison.
- **Books and the journal.** Open a book, a scroll and the journal: the paper and the margins match.
- **Magic effects.** Save and load with several potions and spells active: all of them are still there.

## Known in this build

The Known list of [v0.0.75-dev12](RELEASE-v0.0.75-dev12.md#known-in-this-build) stands. Also open:

- **The model cache's gain is not measured in play yet**
  ([MODEL-CACHE-LRU-PROMOTED-BY-UNSEEN-ACTORS-75](../../bugs/MODEL-CACHE-LRU-PROMOTED-BY-UNSEEN-ACTORS-75.md)).
- **The opening's ship and docks still run slowly on a Raspberry Pi 4B**
  ([PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73](../../bugs/PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73.md)).
- **Escape in the Barter window ends the whole conversation**
  ([BARTER-ESCAPE-CLOSES-WHOLE-TALK-75](../../bugs/BARTER-ESCAPE-CLOSES-WHOLE-TALK-75.md)).
- **The new rungs are written, not played.** [The main quest: tries and outcomes](../../macros/quest-main.md) records what
  has passed in play.
