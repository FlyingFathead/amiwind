# AmiWind v0.0.77-dev1 (in development)

_Last updated with AmiWind v0.0.77-dev1 (26 December 2026)._

Development snapshot, 26 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.76: Groove Is In The Heart Chamber](RELEASE-v0.0.76.md).

The first development snapshot of v0.0.77. It carries the work finished after the v0.0.76 final was cut, saves that
keep more of the player's state, creatures that cross a town's edge, a scrolling title menu with its Credits row, the
catalogue videos, the original's look range, a faster and more careful build, and a Toolkit that says what runs on the machine.

- **Save parity with the original, the next part:** the save is compared field by field with what OpenMW writes into
  its save, and this snapshot adds the selected spell, the powers used, the breath left under water and a stored item's
  own condition and charge. The rest of that comparison is still being closed.
- **Creatures on both sides of a town's edge are joined,** each point once.
- **The title menu scrolls:** four rows at a time in a box as high as before, with a scrollbar for the rest. Its Credits
  row plays the credits video, and the catalogue's 17 videos each have a macro that reaches them by what plays them in
  the game.
- **The look range is the original's:** 89 degrees up and 89 down, every rule from one place.
- **The aim row** shows an aimed item's weight and value after its action.
- **`dbg vanish photo`** turns vanish and photo mode on in one switch.
- **A build is faster and reuses more:** the image stage's world readback and layout run on the free cores, and the unit
  caches and the CHIM room records are keyed by what they really read.
- **The Toolkit** shows the machine's CPU percent and only the live builds, and the Dev Tracker shows where each fix
  was made and shipped.

Its emulator presets, `AmiWind-v0.0.77-dev1-FS-UAE.fs-uae` and `AmiWind-v0.0.77-dev1-WinUAE.uae`, both start with 32 MB
of Fast RAM, which the game needs.

## New since v0.0.76

Checked by the native and Python tests and not yet seen in play.

### In the game

- **Save parity with the original.** The save was compared field by field with what OpenMW writes into its save: of
  the 92 fields in 13 groups, v0.0.76 kept 72 and 2 more in part, 13 were not kept and 4 were not yet checked. This
  snapshot keeps the selected spell, the powers used and when, the breath left when the player is under water, and the
  condition and charge of an item stored in a container, where a load reset them; the rest of the 13 and the 4 not
  checked are the next work ([the save plan](../../SAVEGAME_PLAN.md))
  ([SAVE-SELECTED-SPELL-NOT-KEPT-77](../../bugs/SAVE-SELECTED-SPELL-NOT-KEPT-77.md),
  [POWER-COOLDOWN-NOT-SAVED-66](../../bugs/POWER-COOLDOWN-NOT-SAVED-66.md),
  [CONTAINER-ITEM-OWN-STATE-LOST-72](../../bugs/CONTAINER-ITEM-OWN-STATE-LOST-72.md)).
- **Creatures at a town's edge.** The creatures placed on both sides of the edge between a town and the land around it
  are joined into one set, each placement once
  ([TOWN-EDGE-CREATURES-NOT-JOINED-77](../../bugs/TOWN-EDGE-CREATURES-NOT-JOINED-77.md)).
- **The look range.** The camera looks up to 89 degrees and down to 89 degrees, as in the original, and every rule that
  limits the view reads that range from one place.
- **The aim row.** An aimed item's weight and value are shown after its action.
- **The title menu.** It shows four rows at a time in a box as high as the earlier one, with a scrollbar beside them:
  the keys, the mouse wheel, a click on the bar and a drag of its thumb scroll the list, at every interface font size.
  Its Credits row plays the credits video, and each video names its start and end.

### The automated playthrough and the debug tools

- **Videos.** A macro for each of the 17 videos of the catalogue reaches it by what plays it in the game.
- **`dbg vanish photo`** turns vanish and photo mode on in one switch, with no idle orbit camera while it is on;
  its memory cost has its row.
- **Place rows of the macros** take the outdoor rule for exterior rows
  ([MACRO-PLACE-EXTERIOR-LOCAL-Z-75](../../bugs/MACRO-PLACE-EXTERIOR-LOCAL-Z-75.md)).
- **The script feature table's OnDeath row** is checked against its fix as shipped in v0.0.76.
- **Tries.** The finished runs of the automated playthrough are recorded in the tries ledger and the macro pages are
  drawn again from it.

### The builder and the Toolkit

- **The image stage uses the free cores.** Its CHIM world readback and layout run in parallel, the expansion worlds are
  read once, and the finishing steps that had no time line are timed
  ([BUILD-IMAGE-FINALIZE-UNDERUSED-48](../../bugs/BUILD-IMAGE-FINALIZE-UNDERUSED-48.md)).
- **Unit caches keyed by their code.** The player parts, the first-person parts and the animation table are cached under
  the code their units run, so a change of that code makes them again and nothing else does
  ([UNIT-CACHE-SCRIPT-KEY-MISSES-BAKE-CODE-77](../../bugs/UNIT-CACHE-SCRIPT-KEY-MISSES-BAKE-CODE-77.md)).
- **CHIM reuse.** A stage's record is settled when the stage finishes, the room record holds content only, and the door
  check decides on the rooms it reads
  ([CHIM-ROOM-BATCHES-CACHED-EXTRA-FILES-76](../../bugs/CHIM-ROOM-BATCHES-CACHED-EXTRA-FILES-76.md),
  [CHIM-DOOR-TRAVERSAL-CHECK-ZERO-DOORS-CACHED-ROOMS-76](../../bugs/CHIM-DOOR-TRAVERSAL-CHECK-ZERO-DOORS-CACHED-ROOMS-76.md),
  [CHIM-SECTOR-STORES-GROWTH-016GIB-76](../../bugs/CHIM-SECTOR-STORES-GROWTH-016GIB-76.md)).
- **The boot smoke** judges the remote control by the content of its state file, not its size
  ([GATE-SMOKE-NO-REMOTE-CONTROL-60](../../bugs/GATE-SMOKE-NO-REMOTE-CONTROL-60.md)).
- **The Toolkit's Machine panel** shows the jobs' cores as a share of the machine and the busy share of all processors,
  and the running panel lists only the live builds, folded and hideable.
- **The Dev Tracker** shows where each fix was made and in which build it shipped, locks a closed entry, marks a
  stalemate, asks its confirm question in its own box, takes a Close request, and no longer lists a shipped fix as a fix
  inbound. The stale entries' review counts its decisions and keeps a log of what was applied.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklist of [v0.0.76](RELEASE-v0.0.76.md#in-game-checklist-for-this-release) stands. Also:

- **Saves.** Select a spell, use a power, dive until half the breath is gone, put a worn weapon and a charged item in a
  chest, then save and load: the spell is still selected, the power cannot be used again the same day, the breath bar is
  where it was, and the weapon and the item keep their condition and charge.
- **A town's edge.** Walk out of Seyda Neen into the land around it and back: the creatures near the edge are there once,
  never twice and never missing.
- **The look range.** Look straight up and straight down: the view stops at the original's limit.
- **The title menu.** Press Down until Exit game: the list scrolls and the thumb moves to the bottom; the wheel and the
  bar scroll it too. Choose Credits: the credits video plays.
- **The aim row.** Aim at an item on a table: its weight and value show after the action.
- **`dbg vanish photo`.** Turn it on and off: the player and the HUD vanish and come back, and the camera does not orbit.

## Known in this build

The Known list of [v0.0.76](RELEASE-v0.0.76.md#known-in-this-build) stands, except for the changes of this snapshot to
test. Also open:

- The creature and character models are not repaired yet: they still ship as an exception to the model shape check, and
  their shape checks still only warn, as since v0.0.72
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
- The main quest is not yet played to its end in the honest automated run.
- The changes of this snapshot are not seen in play yet.
