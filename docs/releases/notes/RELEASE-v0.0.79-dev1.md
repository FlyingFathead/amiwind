# AmiWind v0.0.79-dev1 (in development)

_Last updated with AmiWind v0.0.79-dev1 (31 December 2026)._

Development snapshot, 31 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.78: Vivec Arena Is Open](RELEASE-v0.0.78.md).

The first development snapshot of v0.0.79, "Slim Fit". The whole game, both expansions included, fits on one 2 GB
partition with room for saves, because its files are packed on the disk and unpacked as they are read. The automated
walk and fight also keep off ledges.

- **One partition of 1841 MiB instead of two:** the disk image is 1.93 GB, where v0.0.78's is 3.86 GB. 100 MiB
  stay free for saves.
- **Nothing is left out or made smaller to get there:** every packed file unpacks to exactly the bytes it was made from.
- **The automated walk keeps to a ramp,** and an automated fighter no longer steps off a landing toward a foe below.

Its emulator presets, `AmiWind-v0.0.79-dev1-FS-UAE.fs-uae` and `AmiWind-v0.0.79-dev1-WinUAE.uae`, both start with 32 MB
of Fast RAM, which the game needs.

## New since v0.0.78

### The game's size

- **What is packed.** The world's cells and sectors, the rooms, Mournhold, Solstheim and the sea, the models, the sounds
  and the area table. Each file is packed in blocks of 16 KiB, and the engine unpacks only the blocks a read touches
  ([the form of a packed file](../../chim/WORLD_FORMAT.md#packed-files-on-the-disk)).
- **What it costs in memory.** One piece of about 107 KiB of Fast RAM, taken when the first packed file opens.
- **What it changes in loading.** The disk reads about half as many bytes; the processor unpacks them instead. In an emulator, thirteen places took 48 seconds to load together, against 43 seconds from plain files (measured once, on a busy machine).
- **A damaged file is noticed.** Every block carries a checksum of its true bytes; a block that does not match is refused
  with its reason in the log and never used.
- **The builder checks the result.** It plans the partition before anything is written, stops when the game does not
  fit, and reads the finished disk back against its sources.

### The automated playthrough and the debug tools

- **Ledges.** A walk to a point (`dbg goto`) plans round an open edge and takes a bend closer to its route where the
  shortcut would cross one. It could fall off the upper ramp of Arkngthand's Hall of Centrifuge
  ([WALK-FALLS-OFF-RAMP-EDGE-78](../../bugs/WALK-FALLS-OFF-RAMP-EDGE-78.md)).
- **Fights.** An automated fighter (`dbg npcattack`, `dbg fightallhostiles`) looks at the floor before a step, waits at
  an edge for the foe to come up, and counts a foe it cannot reach as not reached
  ([DBG-NPCATTACK-STRAIGHT-LINE-APPROACH-78](../../bugs/DBG-NPCATTACK-STRAIGHT-LINE-APPROACH-78.md)).
- **The `chim` report** says how many packed blocks were read, how many bytes they made and how many were asked for.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklist of [v0.0.78](RELEASE-v0.0.78.md) stands. Also:

- **Loading.** Travel between towns, enter rooms, ride a silt strider: every place looks as before, and nothing is
  missing or silent. Note where a load feels longer than in v0.0.78.
- **Saves.** Save in several slots and load them again; the game's one partition holds them now.
- **Sounds.** Voices, footsteps, doors and spells are heard as before.

## Known in this build

The Known list of [v0.0.78](RELEASE-v0.0.78.md) stands. Also open:

- The time a load takes on a real Amiga or on a slow emulated processor is not measured yet.
- The creature and character models are not repaired yet: they still ship as an exception to the model shape check, and
  their shape checks still only warn, as since v0.0.72
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
- The changes of this snapshot are seen in scripted sessions only, not in play yet.
