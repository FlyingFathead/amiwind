# Save/load milestone: compact state and a manageable save list

_Last updated with AmiWind v0.0.79-dev3 (1 January 2027)._

<!-- contents start -->
## Contents

- [The save design in brief](#the-save-design-in-brief)
  - [1. What a save is](#1-what-a-save-is)
  - [2. What must be kept](#2-what-must-be-kept)
  - [3. Item kinds and item instances](#3-item-kinds-and-item-instances)
  - [4. The journal](#4-the-journal)
  - [5. Scripts](#5-scripts)
  - [6. Stable identities](#6-stable-identities)
  - [7. When and how a save is written](#7-when-and-how-a-save-is-written)
  - [8. Memory](#8-memory)
  - [9. The gameplay contract](#9-the-gameplay-contract)
  - [10. Acceptance tests](#10-acceptance-tests)
  - [11. Where v0.0.72 stands](#11-where-v0072-stands)
- [First usable save](#first-usable-save)
- [Avoid clutter in files and in the UI](#avoid-clutter-in-files-and-in-the-ui)
- [Format and failure recovery](#format-and-failure-recovery)
- [Sanity check against original saves and OpenMW](#sanity-check-against-original-saves-and-openmw)
- [Planned: importing original and OpenMW saves](#planned-importing-original-and-openmw-saves)
- [Actors in rooms and their packages (v0.0.57)](#actors-in-rooms-and-their-packages-v0057)
- [The world change list (v0.0.59)](#the-world-change-list-v0059)
- [Magic, items and effects in saved games (v0.0.61)](#magic-items-and-effects-in-saved-games-v0061)
- [The actor block, the saved actor rows and the explored map (v0.0.66)](#the-actor-block-the-saved-actor-rows-and-the-explored-map-v0066)
- [Bounds above the game (v0.0.66)](#bounds-above-the-game-v0066)
- [Item instances: two copies of one kind kept apart (v0.0.66)](#item-instances-two-copies-of-one-kind-kept-apart-v0066)
- [Bounds checked against the game, and old saves (v0.0.72)](#bounds-checked-against-the-game-and-old-saves-v0072)
- [The values a save keeps, and a refusal that names its field (v0.0.75)](#the-values-a-save-keeps-and-a-refusal-that-names-its-field-v0075)
- [A load holds what its save held (v0.0.75)](#a-load-holds-what-its-save-held-v0075)
- [A load gives back the creatures its save had (v0.0.75)](#a-load-gives-back-the-creatures-its-save-had-v0075)
- [Headroom: every count a save holds against the most the game reaches (v0.0.75)](#headroom-every-count-a-save-holds-against-the-most-the-game-reaches-v0075)
- [The same play with and without a save and its load (v0.0.76)](#the-same-play-with-and-without-a-save-and-its-load-v0076)
- [The debug-use mark (v0.0.76)](#the-debug-use-mark-v0076)
- [Saves of another actor table (v0.0.76)](#saves-of-another-actor-table-v0076)
- [The selected spell, the powers used, the breath and a stored copy's own state (v0.0.77)](#the-selected-spell-the-powers-used-the-breath-and-a-stored-copys-own-state-v0077)
- [The save list and a manual save's title (v0.0.77)](#the-save-list-and-a-manual-saves-title-v0077)
- [Where outdoor actors stand, and a save two versions write (v0.0.79)](#where-outdoor-actors-stand-and-a-save-two-versions-write-v0079)
- [References inspected](#references-inspected)

<!-- contents end -->

## The save design in brief

### 1. What a save is

**The restored game is the game's content plus the persistent player and world state.** The content (terrain, buildings,
placements, item and character definitions, dialogue, scripts) comes from the installed game files and is never copied
into a save. The save records what happened in this playthrough.

**Every save is complete and self-contained.** It holds every persistent change relative to the original game data, not
only the changes since the previous save: objects in cells visited long ago, script variables, quest progress,
inventories and timers included. Loading a save never needs an earlier save or a leftover session file. The original
game and the reference engine, OpenMW (GPL-3.0), work this way, and AmiWind follows them.

Two flags are kept apart:

| Flag | Meaning |
| --- | --- |
| Changed from the original | The change stays in every later save. Clearing it would make later saves forget earlier actions: a theft in Seyda Neen must still be known after a second save in Balmora. |
| Changed since the last save | A working flag only, for caches and snapshots. It may be cleared after a save. |

Something never touched costs nothing in the save. Small systems (the player, the globals) may be written whole where
that is simpler than a difference; the large population of placed references is written sparsely. For a changed object
only its latest state is kept: opening and closing a door many times leaves one entry, and a field that returns to its
original value loses its override. Where the game data still contains an object, its removal is written explicitly,
otherwise the next load would recreate it.

### 2. What must be kept

The rule: **keep what would change the continuing game; rebuild what is only implementation.** Forgetting which actor
someone was pursuing, or the fireball about to hit, changes the game; a path search or a particle effect can be built
again.

| Category | Kept |
| --- | --- |
| Player and progression | Name, appearance, race, class, birthsign, attributes, skills, health, magicka, fatigue, level progress, faction standing and ranks, reputation, bounty, place and facing |
| Inventory and equipment | Items with count, condition, charge and soul-gem contents; what is worn or wielded; the selected enchanted item |
| World references | Taken, moved, dropped and deleted objects, enabled state, ownership, locks, traps, doors |
| NPCs and creatures | Changed statistics, death and where the body lies, whether it was cleared, disposition, items, AI packages with their targets and destinations, fights, companions |
| Quests, journal, dialogue | Quest stages, journal entries, topics known, lines heard |
| Scripts | Globals, each object's script variables, running global scripts |
| Magic | Known spells, active effects with their remaining durations and magnitudes, power cooldowns, who cast what |
| World simulation | Time, weather, respawn clocks, projectiles in flight, the random state |
| Made things | Spells, potions and enchantments the player made, with the counter that names the next one |
| Map and controls | The explored map, map markers, quick keys |

### 3. Item kinds and item instances

"Iron longsword" is a kind of item, not one sword. A stack of identical items is saved as a count. When condition,
charge, ownership or script state differ, the copies are separate entries, and equipment points at the entry it uses.
Merely saving a count for a kind cannot tell three swords apart.

### 4. The journal

The current stage of a quest does not say which entries the player received, in what order, or on which day. The
journal is saved as ordered entries. Text that is fixed in the game data is referred to, not copied; text whose
wording depends on the moment it was written (names and numbers filled in) keeps its value from that moment, so an old
entry does not change when the character does.

### 5. Scripts

Script state is saved as data, never as an interpreter's stack: the named variables with their values, whether a global
script is running or stopped, and the identity of the object that owns the variables. A save is made at a defined
point between script runs, so no script is caught half way. A stopped script stays stopped after a load.

### 6. Stable identities

Every placed reference has an identity made from its content file and its reference number, so a save names the same
object whatever the order of loading, the map it is drawn in, a rebuilt world or an added expansion. An object moved to
another place stays the same object, and the move is recorded so that its original placement does not appear again.
Objects created in play are saved with their ids and with the counter that gives the next id, so a new object never
takes an id a restored one holds. A save made with other game data is told apart by what changed: a rebuilt asset that
keeps the identities loads; a reordered table needs mapping; a changed script layout needs migration; removed content
cannot be restored, and the load says what was left out.

### 7. When and how a save is written

A save is captured all at once at a settled point: the current gameplay step and script run are finished first, so no
transfer is caught half way (an item removed from a chest and not yet in the pack would be lost, the other order would
copy it). Capture is checked as complete; a failed export refuses the save. The file is then written to the inactive of
two generations, closed and read back and checked, and only then reported as saved. The checksum shows the bytes are
intact; the completeness check shows the state is all there. Both are needed.

Loading restores the whole state first, and only then do scripts and gameplay events run again, so that a load never
repeats a reward, rolls loot again or fires a pick-up.

Autosaves (`aw_autosaves`, Options > Prefs > Autosave history: 5 kept by default, 0 turns them off) are written after
every map change once the player has been released from the opening, as soon as the player has stood settled for three
seconds (alive, walking, on the ground, out of lava, slime and deep water, no fight, no window or menu, no loading
screen, no photo mode, no voice line playing), and every five minutes of play in between. `dbg save status` shows how
many autosaves the character has, when the next one is due, what holds it back at that moment and how the last save
ended (written, or the part that refused it). The opening journey checks after the release that an autosave is on
disk, so a game that stops writing them fails a test instead of going unnoticed. A save asked for while a script step
runs waits for the step to end; a step that an error ended without finishing (the game's error handling jumped out of
it) is let go at the next frame, with one console line, so it never holds the saves for the rest of the session.

A save the game may not take at that moment is refused with the game's own line, "You cannot save your game right
now." (the game setting sSaveGameDenied, read from the image), followed by its own cause in plain words: the
registration in the Census and Excise Office is not finished yet, the player is dead, noclip or the fly mode is on, a
scene holds the player in place, the character window or a book is open, or a saved game is still loading. The quick
save key shows that line on screen as well as in the console. A save slot out of range, an image without its save
content and a save folder that cannot be made are refused with a line of their own; only the last one asks to check
that the saves folder can be written to. Up to v0.0.70-dev4 every one of these refusals printed the same line, which
asked the player to finish the registration and to check the save folder whatever the cause was. A load under way is
asked first: until the loaded game is in place, the player and the game's state are still being set up (a new player is
spawned with no health yet), so up to v0.0.72-dev1 a save asked for during a quick load, and the autosave status, named
the player as dead. Since then they say that a saved game is still loading.

**Saves on another drive.** In Load game, press F (the key line names it as the keyboard has it) to
type a mounted AmigaDOS path. The field starts with `DF0:`. Backspace edits it, Delete clears it and
Escape returns to the slot list. Enter asks first, then loads the file, such as `DF1:Hors` or
`DH1:games/Hors.aws`, as a new local character; the other drive is only read. A path one character
longer than the field holds is never cut to a shorter one: Enter waits until it is shortened. Normal
slots and quick saves stay on the game drive.

Saving a copy to another drive is written but held in this build: the save list does not offer it.
The copy never replaces a file. It is written to `aw-save.new` beside the chosen name, read back and
only then renamed. A drive name such as `DF0:` names whatever disk is in the drive at that moment, so
once `aw-save.new` exists every check, rename and delete goes through the disk it was made on (a lock
on its folder), never through the drive's name, and the same volume, the same file and the same bytes
are proved before each step. If the disk is changed during the save or after the read-back, nothing
is renamed or deleted on either disk, and the game asks for the first disk to be put back; its
`aw-save.new` is kept until the player removes it. A change in the middle of the rename or of the
clean-up still reaches only the first disk: a save renamed there is reported as saved on that disk,
now out of the drive, never as saved and verified. The disk put in is never written to, and none of
its files, its own `aw-save.new` included, is renamed or deleted.

What cannot be told apart: a disk copied block by block keeps the original's name and creation date.
AmigaDOS identifies a disk by exactly these, so it treats such a copy as the same disk, and so do the
checks above. Whatever is left of the save when the copy is put in is done on the copy: a copy that
holds the same `aw-save.new` gets the save renamed on it after its bytes are checked there, and a copy
without that file refuses the rename. A copy given another name with Relabel is a different disk and
is refused like any other. In the host test a copy is another folder and is told apart, so this limit
follows from how AmigaDOS identifies disks and is not yet checked on the Amiga.

The hold is lifted once this is checked on the Amiga with real disk changes.

### 8. Memory

The peak extra memory while saving and loading is measured first: the live state, the temporary copies, the encoded
file and the state decoded but not yet applied. If it is a problem, the file is written through a small reusable buffer
(a few KB), with the lengths known beforehand or patched, an incremental checksum and a streamed check of the result.
That keeps the file format and the recovery behaviour. Changes of cells that are not loaded could move to disk if a very
long game ever needs it, copied across at each save; the save still stands on its own.

### 9. The gameplay contract

For every system the question is: what must be true right after loading? Examples:

- A partly burned light keeps its fuel.
- An effect keeps its remaining duration, and a power its cooldown.
- A companion still follows or escorts.
- A dead quest character stays dead.
- A restored stat is not changed again by an effect that is already in it.
- A container keeps the contents it had, not a fresh roll.

Authoritative values are saved together with what is needed to rebuild the derived ones.

### 10. Acceptance tests

| Test | Required result |
| --- | --- |
| Take an object, leave, save twice, load | It is still gone from its original place |
| Move or drop an object into another cell | Exactly one copy, in the right place |
| Change script variables, stop a global script, rebuild with reordered scripts | The same scripts get the same state, or the load says it cannot |
| Save a carried item that has a script | Its variables and one-time behaviour survive |
| Carry two copies with different condition or charge | Each keeps its own values and its worn state |
| Active effects, a cooldown and a companion | Their continuing behaviour survives |
| Export failure, full disk, truncated file | No incomplete save is reported as made; the previous one still loads |
| Load and save an unchanged game again and again | Nothing accumulates: no duplicates, rewards or stat changes |
| Every part at the game's full count (all its NPCs, creatures, quests, topics) | It saves and loads, or the save is refused with a clear message |
| Save, load, save | The two files are the same bytes |
| Play a stretch of the game straight, and again with a save and its load in the middle | The same state part by part and entry by entry, right after the load and ten seconds later, apart from the named differences the game makes by itself |

Every change to the save also has to answer one question: what happens when this part fills?

### 11. Where v0.0.72 stands

What exists: the sparse world change list (the parts below), tagged and versioned sections that older saves still load
through, checksums, two generations with a read-back check, and fingerprints of the content a save was made with. The
engine refuses a save when the script, change-list, object or actor-block export fails, and the refusal names the part.
The saves of the original game and of OpenMW store the same kinds of state; AmiWind keeps its own format with packed
fields (short reference ids, a field mask, positions in steps) instead of their record layout.

Done since v0.0.66 (each with its test; the table of every count against the game is in
[Bounds checked against the game, and old saves (v0.0.72)](#bounds-checked-against-the-game-and-old-saves-v0072)):
export failures refuse the save; script variables are matched by name with a layout signature; carried items' script
variables are kept; item instances keep two copies of a kind apart; the saved actor rows are an open list for NPCs and
creatures (it stopped at 256); made spells, items and potions and filled soul gems are no longer held to 64; the
explored map has its own section; the save's list of actor changes is no longer four fixed tables, and an object a
script moves, turns or scales keeps it (both v0.0.72).

Known gaps, in the order they are being worked on (`SAVE-STATE-FIXED-CAPS-66` in the [bug register](BUGS.md)):

1. An item put into a container keeps only its count: its own condition and charge are lost.
2. The save and load times on the 68040 at 32 MB Fast are still to be measured in the emulator.
3. An actor's size a script changed (the spriggans' SetScale) is not kept yet; its place and health are.

Where each kind of state is kept, for the reference engine's records:

| Reference engine record | Where AmiWind keeps it | State |
| --- | --- | --- |
| Journal and quest state | The change list, fourth part, and the dated journal | Done |
| Dialogue state | The change list: topics known, disposition | Done |
| Cell state: placed objects | The change list, first part (taken, disabled, moved, dropped) and the ninth (poses) | Done |
| Doors | The change list, second part (open, locked) | Done |
| Containers | The change list, third part (difference against the contents) | Done; items' own state: gap 1 |
| NPC states | The change list, sixth part, and the saved actor rows | Done |
| Creature states | The same rows | Done |
| Globals and script locals | The change list, fourth, fifth and eighth parts | Done |
| Active spell effects | A block of its own (v0.0.61) | Done |
| The map's fog and markers | The explored map and the markers | Done |
| Stolen items | The change list, second part (by item and owner) | Done |
| Weather, projectiles, random state | Not confirmed in this page | Planned |

The references used are listed at the end of this page, among them the reference engine's save code at
[commit 57e437a](https://github.com/OpenMW/openmw/tree/57e437a85b312f31fb6c110e28e5a6f3ab9f60bc).

**Status:** the post-RC3 checkpoint adds AWS2 dated journal history, retaining
AWS1 decoding without invented history. See [journal schema and limits](WORLD_MAP_AND_JOURNAL.md).
The original AWS1 prototype was implemented for the v0.0.21-dev1 opening slice,
with registration/release eligibility. Character folders, quicksave, four fixed
manual slots, 0–16 autosaves (default 5) and dual validated generations are
implemented. Native filesystem and failure acceptance are recorded with the
playtest evidence. The design below remains the broader target; named manual
saves, general object deltas and controlled original ESS comparisons are pending.
Since v0.0.59-dev4 a world change list keeps taken, dropped, moved, disabled and locked objects (below); since
v0.0.59-dev5 it keeps the actors too, and respawn and saves made with other game data are handled (seventh part).
See [checkpoint limits](releases/notes/RELEASE-v0.0.21-dev1.md). Requested 28 September 2026. Deliver with the next dock/Census milestone once its character
record is authoritative: attributes set and the game saveable/loadable. See [character creation](CHARACTER_CREATION.md) and
[world persistence](PERSISTENCE_AND_STREAMING.md).

## First usable save

Persist name; race, sex, head and hair IDs; class and birthsign IDs; level;
Strength, Intelligence, Willpower, Agility, Speed, Endurance, Personality and
Luck; skills; health/magicka/fatigue; scene, position and facing; inventory;
creation/quest globals, actor/script state and player-control permissions.
Use stable source reference IDs for changed objects. Store attributes as base
values plus applicable modifiers/damage and resources as current/maximum values.
Define which effects survive reload; avoid accidentally applying class/race
bonuses twice. Initial attribute fields alone are a foundation, not a complete
save system, and should be labeled as such during development.

## Avoid clutter in files and in the UI

Proposed defaults, to validate in the first implementation:

- Group saves by character. Show name, location, level and play time (since v0.0.77 each row shows its title,
  the character and level, the place and the game time: see "The save list and a manual save's title").
- Player-adjustable autosave history: retain the last **X snapshots** per
  character. Proposed initial default 3; expose the count in Load/Save options
  with a measured safe range and an explicit off setting. X means save generations,
  not character levels or visited maps. Rotate only after the new snapshot fully
  validates. Changing retention must not discard the only good recovery copy.
- One rotating quicksave with a recovery copy.
  Manual saves are named (a title of their own since v0.0.77) and deliberately created/overwritten. Never silently
  delete manual saves or another character's saves to meet a quota.
- Show the newest useful entries first; allow explicit expansion of older manual
  saves. Small optional thumbnails; avoid embedding large duplicate artwork.
- Store immutable meshes, textures, sound and base cell data once in content
  packs. Save changed state only, with one canonical entry per object/global.
- Compact superseded deltas only after writing and validating a replacement;
  preserve tombstones for removed/taken objects so they do not respawn on reload.
- Report file size and counts per state category in diagnostics. Repeated
  save/load and unchanged-cell revisits should stabilize rather than accumulate
  duplicate state. Do not promise arbitrary size limits before measurement.

## Format and failure recovery

Use a documented format version, build metadata, content-set fingerprint,
bounded section lengths/counts, explicit byte order and integrity checksum.
Optional future sections must be safely skippable; unsupported required sections
or incompatible content must fail with a readable explanation before replacing
the live session. Never serialize heap addresses, renderer caches, live file
handles, decoded audio buffers or transient preview resources.

Write a new sibling temporary file in bounded chunks. Check every write and
close, validate the result, then promote it with a recoverable old copy. Test the
actual Amiga filesystem's rename/overwrite behavior; do not assume POSIX atomic
replacement. Choose the newest fully validated generation after interruption.
Keep the active session and last good save intact after disk-full, truncated or
failed writes. Compression is optional only after timing and memory measurements.

Original scripts make normal saving available after CharGenState becomes -1.
OpenMW's save-eligibility check also checks completed chargen. Respect that gate
for ordinary play; any temporary developer-only creation checkpoint must be
explicitly separate and restore the entire interrupted state.

## Sanity check against original saves and OpenMW

Bethesda's original engine source/save implementation was not supplied. The
comparison here is with the owned game scripts/records and OpenMW's reader for
original ESS files, plus OpenMW's own save writer. No claim of binary ESS or
OMWSAVE compatibility, or a completed corruption comparison, is made.

OpenMW's ESS importer handles many distinct state categories (including globals,
NPC/reference changes, cells, journal and dialogue). Its writer separately
serializes world, script, journal/dialogue, mechanics, input/UI and profile data.
This is evidence for an explicit state inventory; copying a save header and
player coordinates would omit required behavior. OpenMW stages serialization in
memory to avoid replacing an existing save on serialization failure. For the
Amiga target, use bounded disk staging with measured memory instead of buffering
the whole growing world snapshot.

Before enabling Save/Load:

1. Capture controlled original-game and OpenMW saves before/after one action:
   character choice, moved item, taken item, door change, NPC movement, quest
   update, cell transition and rest. Compare semantic changes, not padding bytes.
2. Verify our state inventory covers each relevant change; document deliberate
   prototype omissions and keep affected menu functions disabled.
3. Round-trip every race/sex and boundary attribute value; class/birthsign
   application, appearance IDs, selected scene and story gates must match.
4. Test duplicate IDs, missing/changed content, invalid versions/counts, NaN or
   out-of-range values, truncated files and checksum errors before state mutation.
5. Inject write/close/rename failures and disk-full conditions. The previous save
   and running game must survive. Repeated load/reload must not grow objects,
   inventory, bonuses or file size without a corresponding gameplay change.
6. Test autosave X=1, the default and maximum, history reduction/increase,
   disabling/re-enabling, rotation after a failed write and per-character isolation.
   Never rotate manual saves. Trigger autosaves only at settled safe states after
   chargen; coalesce simultaneous triggers and test transition/audio interactions.
7. Run on the reference FS-UAE configuration and then WinUAE/physical hardware;
   measure save latency, audio behavior, memory peaks and long-session growth.

## Planned: importing original and OpenMW saves

Planned for v0.0.57 (decided 30 October 2026). A save from the original game (`.ess`) or from OpenMW can be loaded into
AmiWind once and becomes an AmiWind save. Why: the same save opened in OpenMW and in AmiWind puts both in the same
game state (place, quest stage, inventory, time of day), so every comparison between the two (scripts, wandering,
dialogue, weapons, fog) is like for like, with no walking both games to the same spot by hand.

How:

- **Reading is cheap.** Both save formats use the game's own record layout (a record tag, a size, then sub-records).
  The game reads the file once, one record at a time from disk, with a small buffer; the embedded screenshot and map
  image are skipped. Nothing of the foreign format stays in memory, and nothing foreign is read during play.
- **Matching is the work.** A save names the original game's references (the content file and the reference number,
  and record ids). The builder writes a lookup table on disk from those to AmiWind's own placements; the import looks
  each changed reference up in it and writes the change into an AmiWind save.
- **What cannot land is said.** Anything the game cannot place yet (a character AmiWind does not spawn, an item kind it
  does not support) is listed by the import, never silently dropped.
- **In the menu: a save browser.** Load Game shows three tabs, **AmiWind**, **Morrowind** and **OpenMW**. The
  Morrowind and OpenMW tabs list the saves of that kind found in the game's import folder, each with its character
  name, place and level read from its header, before anything is converted. Choosing one imports it (an **Import
  Save** step with a short report of what came over and what could not) and the new save appears under AmiWind,
  ready to load. Keyboard and mouse both work.
- **One way, into AmiWind's own format.** The import only reads the original and OpenMW formats and only writes
  AmiWind's own save; AmiWind never writes a `.ess` or an OpenMW save. It also checks and cleans while it reads:
  every record is validated before anything is written, duplicate and orphaned references are dropped, whole copies
  of cells and containers become only the real changes, and a save too damaged to trust is refused with a readable
  reason (original saves are known to grow and break down over a long game). Only files that start with the
  original game's own save header are taken: Oblivion and Skyrim saves use the same `.ess` name in another format.
- A tool on the PC that does the same conversion stays the fallback.

Order: first the study of what each format keeps and loses, then AmiWind's own complete save (every change to the
world as a compact list against the game's data), then the import. OpenMW's own importer of original saves
(below) is studied for the rules; AmiWind's import is its own code.

**Hors test save and the original-save prototype (SAVE-IMPORT-57).** Save your current game first.
`dbg aw hors super` loads `id1/hors-super.aws` into a fresh profile at the recorded position in
Balmora, Tyravel Manor. It includes the post-main-quest stages, faction ranks, clock, and matched
world changes. `dbg aw hors supergear` requires an active living character. It replaces the sheet
values, carried inventory, equipment and spell lists in place. It keeps the current character
identity, location, quest stages, clock, factions, dropped items and actor state. Both mark debug
use. The original census commands are unchanged.

The fixture in `config/hors-super.aws` is a partial AWS4 import. It covers 214 item IDs, 15 worn
slots, 61 catalogue spells and 14 made spells. It omits 12 potions across four custom IDs, individual
wear on stacked tools, fractional skill progress, active effects, script locals, crime, overall
reputation, journal prose and exploration. Scripts, local changes to containers and actors, and
unresolved references can make the world differ from the original. Keep the original save.
The import is partial: in the reviewed fixture 67 references to the original game's objects could
not be resolved and are left out, and script locals and active effects are not complete. A save
that lists masters other than the three official ones, or lists them in another order, is refused.

In a Linux worker container with the source checkout and a built image available, run
`python3 -B tools/import_ess.py INPUT.ess MASTERS_DIR BUILD_DIR OUTPUT.aws`. The prototype expects
the three official masters in game order and a mapped interior in the room receipt. It compiles the
native codec helper in a temporary directory. Use a new output name. Keep the input and companion
JSON report private. The report can contain journal text. Only the reviewed AWS4 fixture belongs in
the repository. Its SHA-256 is pinned twice with the same value: in `tools/build_aga.py` for the image build
and in `tools/release.py` (`SAVE_FIXTURE_SHA256`) for the source package. Both refuse any other file under that
name, a truncated one or one with a single byte changed. A new conversion is reviewed first, and its digest is
written in both places in the same change; `tests/test_hors_preset.py` holds the two equal. To check both modes, run
`AW_HORS_ID1=BUILD_DIR/image/boot/id1 python3 -B tests/test_hors_preset.py` in that container.
The native check uses real tables and room lookup with a stand-in server. Also check spawn,
movement, worn models, spell casting and quest consequences in the emulator.

## Actors in rooms and their packages (v0.0.57)

The change list keys an actor captured in a room by the room's stable number (worldspawn `_aw_cell_int`) and keeps
its position in the room's own coordinates (flag AW_CHANGE_ROOM); an entry of another room or of the outdoors is not
applied in this one. In a room the actors' state is captured as they stand and applied after a load and when the
room is entered again (rooms have no CHIM window tick, so `AW_ActorsRoomTick` does it). The actors' travel and
follow packages started by the scripts (AITravel, AIFollow) are saved as their own block (AWPK, 26 bytes a package:
the actor, the state, the target point, the followed actor, the hours left) and started again when the actor is in
the map; OpenMW keeps the whole package sequence in the actor's state (components/esm3/aisequence.cpp), here only those
two. Since v0.0.62 the block is version 2 (30 bytes a package, the place an AIFollowCell or AIEscortCell names added)
and holds the escorts too; since v0.0.74 version 3 (31 bytes a package: a byte more, the kind of a package that
ended, so a finished follow or escort reads as itself after a load); since v0.0.74 version 4 too (39 bytes a package:
a script's Wander is kept, with its centre, the hours left, its distance, duration, repeat flag and idle chances, so it
wanders again where it was after a load); a version 1, 2 or 3 block still loads. Kept by `tests/aga_save_changes_test.c` (a room entry round trip and its refusals) and `tests/test_wander_centre.py`.

## The world change list (v0.0.59)

The first part of "every change to the world as a compact list against the game's data" is in (CELL-CHANGES-59,
shipped in v0.0.59-dev4). One sorted list for the whole world, every outdoor cell, room and CHIM frame, holds only
what the player or a script changed on a placed object, for the whole session, and is written into the save as its
own block (feature bit 32 of the AWS4 save). The game data is the base: a row holds only the fields that differ from it,
and no row means "as in the data", the rule of the original's saves and of OpenMW 0.51's cell store.

- **Identity.** The builder gives every placed reference a stable id made from its content file's index and its
  reference number, so a save names the same object whatever the map or the order of loading. A thing the player
  dropped is keyed by its inventory serial.
- **What a row keeps.** Taken, disabled by a script, locked (with the level), stolen from an owner, moved (position and
  facing), and dropped (item, count, position, facing, condition). Taken and disabled are separate marks, so a script's
  Enable never brings back what the player took.
- **Where it lives.** Rows grow in steps in memory up to 32,768 rows (a late original game changes about 7,700
  references), and a second order by place (outdoor cell, room or scene) means a map load reads only its own rows. A
  save is read and checked in full before it replaces anything, and saves made with earlier snapshots still load.
- **Selectable.** `aw_placed ledger off` returns to the earlier fixed tables from the next new game or load.

Checked in game at 32 MB Fast RAM: an item taken in a room stays taken across a map change and a quick load, and an
outdoor drop is kept. Not yet checked: frame to frame, an outdoor take after a load, moved objects and the rows on
disk.

Second part (v0.0.59): a hinged door left open stays open, a lock or unlock by a script, the console or the player's key
is kept, and an owned item taken is recorded as stolen from its owner (by item and owner, so the mark goes with the
item through drops, map changes and saves).

Third part (v0.0.59): container contents and NPC ranks on the same list.

- **Containers.** What the player or a script takes out of or puts into a placed container is kept per container as
  the difference against its game-data contents (one entry per container and item, with a signed count), the rule of
  OpenMW 0.51's container store: a container never touched has no entry and shows the data's contents. The data's
  contents are read from disk only when a container is looked at (the focus table's contents list); nothing of them stays
  in memory. Taking from an owned container is theft and marks the item stolen from whom it belongs to, as for a placed item. A
  script's AddItem, RemoveItem and GetItemCount on a container use the same entries. There is no container window yet:
  `aw_placed container` lists the aimed or nearest container's contents and takes or puts items
  (`aw_placed container take ID [N]`, `put ID [N]`, `all` for every changed container).
- **NPC ranks.** A script's RaiseRank or LowerRank changes the NPC's rank in its own faction (OpenMW 0.51's rule: a rank
  changed before goes on from there, LowerRank stops at 0, nothing on the player or a factionless NPC); the rank is kept
  by the NPC's reference and saved, and the conversation reads it (the speaker's rank in conditions and text).
- **Not yet.** Respawning containers keep what was taken (no restock), and levelled lists inside containers are not
  resolved and cannot be taken; both come with the respawn part.
- **Saved form.** The list's third form is written only when it holds a container change or a rank, so a save without
  them stays readable by the earlier engines; every earlier save loads.

Fourth part (v0.0.59): what scripts and conversations change, on the same list.

- **Journal.** Every quest's stage (Journal, SetJournalIndex, GetJournalIndex) is kept by the quest's id, only when it
  is past the start, for all quests of the game; the fixed table of 32 quests no longer limits what is saved.
- **Globals.** The scripts' globals are kept by the global's id, only those that differ from the game data's start
  value, and set back on a load (globals the save does not name go back to their start value, as in a new game).
- **Topics.** The topics the player knows (AddTopic, a link heard in a conversation) are kept as a set of topic
  names, so a rebuilt topic table in another order still matches them.
- **Disposition.** An NPC's disposition changed by a script (SetDisposition, ModDisposition) or a conversation is kept
  by the NPC's reference, with no limit on how many NPCs; back at the game data's value, the entry goes.
- **The engine's own facts.** Named values of the engine (the clock, the map marker and the like) past the 32 slots of
  the state table go onto the list instead of being refused.
- Ids are matched by a hash of the id folded to lower case (the dialogue table's hash); keys are the game's own record
  ids, so the counts are the game's own: 143 globals, 632 quests, about 2,400 topics, every NPC.
- **Saved form.** The list's fourth form is written only when one of these has an entry; every earlier save loads, and
  an earlier save's quest stages from the table of 32 are taken over on the load.
- **Not yet.** The journal book still lists the quests of the table of 32 (the stages are kept beyond it).

Fifth part (v0.0.59): the scripts' own state, on the same list
([MWSCRIPT-STATE-NOT-SAVED-48](bugs/MWSCRIPT-STATE-NOT-SAVED-48.md)).

- **Script locals.** The local variables (short, long, float) of every object's and every NPC's script are kept by the
  object's reference, only those that differ from their start value (0), the rule of OpenMW 0.51 (a reference's local
  script state is part of its saved state). Within a session they were already kept while the player is away from the
  object's map; the interpreter now holds a whole game's worth (the game places 2,115 objects whose script has locals,
  7,388 values in all; the store held 512 objects before). At a save they go onto the list, and at a load they are
  set back, on the loaded map at once and for every other object when its map is next loaded.
- **Global scripts.** A global script started (StartScript) or stopped (StopScript) is kept with its running state
  when that differs from a new game's (the start scripts running, every other one not), and its locals with it (OpenMW
  0.51's global scripts rule). After a load, a started script runs on and a stopped start script stays stopped.
- **Script identity.** A script is named by the hash of its id, with its row in the compiled scripts as a hint. In
  v0.0.59 a load took the values only when that row still had the same name; since v0.0.66 a script whose row moved in
  a rebuilt file is found by its name (the eighth part below).
- **A load starts from the beginning.** Before the saved values are set, every script value goes back to 0 and only the
  start scripts run, so nothing of the session before the load is carried into it; an earlier save, which has no
  script state, loads with the scripts as in a new game.
- **Saved form.** The list's fifth form is written only when a local or a global script is kept; every earlier save
  loads.
- **Checks on the console.** `dbg mwscript call setlocal VALUE [REF]` and `getlocal [REF]` set and read local 0 of an
  object's script (no REF: the first object on the map whose script has a local); `startscript ROW`, `stopscript ROW`,
  `scriptrunning ROW` and `globallocal ROW [VALUE]` act on the script of that row as a script would.

Checked in game at 32 MB Fast RAM on the Seyda Neen MiniWind: a placed object's script local stays as set across a map
change and across a quicksave, a change and a quickload, and a global script started with StartScript runs on across the
map change and runs again after the quickload although it was stopped after the save.

Sixth part (v0.0.59): the actors, on the same list
([ACTOR-STATE-POOL-LIMITS-54](bugs/ACTOR-STATE-POOL-LIMITS-54.md)).

- **Actor rows.** What happens to an NPC or a creature is kept by its reference, only where it differs from the game
  data (the rule of OpenMW 0.51 and of the original's saves): killed (it is not spawned again; a body a script
  removed is the reference's disabled mark of the first part), where it was left with its health then (outdoors on the
  island, or in a numbered room), hostile to the player, following the player, and a levelled reference's roll. These
  rows replace the fixed list of 2,048 entries the actors had; the list holds up to 8,192 of them (the game's actor
  table has 3,437 entries; the original places 2,673 NPCs).
- **Actor records.** The record of an actor that play or a script changed (stats, health, fatigue and magicka, the behaviour
  ratings, disposition, items and spells added or removed, a fight started by a script) is never dropped any more: the
  pool grows in blocks of 128 while every record in it is changed, up to 8,192 (it refused the 129th before), and each
  actor's item and spell changes grow as needed (12 and 8 before). The changed records go into the save with the list,
  so the actor block no longer meets its 32 KB limit; the block keeps the dead counts.
- **Saved form.** The list's sixth form is written only when an actor row or a changed record is kept; every earlier
  save loads. An earlier save's actor entries and actor records are taken over on the load. The actors alive at the
  moment of the save are written as before, and their state replaces their row at the load.
- **Respawn.** Not changed by this part: a killed actor stays dead (the seventh part, with the respawn rules).
- **Checks on the console.** `chim actors kill`, `chim actors fight` and `chim actors hurt N` act on the nearest
  resident; `aw_mwscript_status` lists the actor rows and the live records.

Checked in game at 32 MB Fast RAM on the Seyda Neen MiniWind: a guard killed and an NPC hurt to 7 health stay dead and
hurt (and hostile) after a trip to the tradehouse and back, and after a quicksave and a quickload.

Seventh part (v0.0.59): respawn, and saves made with other game data. With it the change list is complete for
v0.0.59.

- **Respawning containers.** A container whose record is flagged to respawn gets its game-data contents back (its
  entries on the list go) when its place, an outdoor cell or a room, is entered more than iMonthsToRespawn months
  (4 in Morrowind.esm, 2,880 game hours) after the place's last refill; the first refill comes that long after the
  game's start. The place's time is set at each refill, whether a container needed it or not. This is OpenMW 0.51's
  rule (each cell keeps the time of its last respawn); a container not flagged never refills.
- **Respawning actors.** A dead levelled creature comes back when its cell is next loaded, min(fCorpseRespawnDelay,
  fCorpseClearDelay) game hours (72 in Morrowind.esm) after its death, and its levelled list rolls again; a dead NPC or
  creature whose record is flagged to respawn comes back the same way, as the game data has it (its row and its
  changed record go). Any other dead actor stays dead. The time of death is the first moment the list keeps the actor
  dead (when it leaves the window, at a save, or when its fight slot is reused). The clock is the game's own clock,
  which resting and waiting move.
- **Empty levelled points roll again (v0.0.71).** A levelled creature point whose roll gave no creature (the list's
  chance of nothing, or nothing at the player's level) rolls again each time its cell or room is loaded again, as the
  original does (OpenMW 0.51 CellStore::respawn and CreatureLevList::respawn), so the wild fills in as the player
  travels back and forth. A creature such a roll gives is kept like any pick and saved. Before v0.0.71 the empty roll
  was kept for good, and as the first roll of a point is the same in every game, the same levelled points
  stayed empty in every game (17 of 29 around one spot of the Ascadian Isles). `chim actors reroll 0` gives the
  method before, for a comparison; the actor table's status line counts the points rolled again and how many gave a
  creature.
- **Bodies cleared away (v0.0.66).** A dead actor that does not come back (no Respawn flag, not a levelled list's)
  and whose record is not flagged Persistent loses its body when its cell is next loaded fCorpseClearDelay game hours
  (72 in Morrowind.esm) after its death: the body and what it carried go, and the actor stays dead for good (its row
  keeps the death and a "cleared" mark, saved in the seventh form). A Persistent actor's body stays (OpenMW 0.51
  CellStore::clearCorpse; the builder marks such references in the identity table). As in OpenMW, the respawn and
  the clearing happen only when a cell is loaded; resting or waiting in a cell moves the clock but does not respawn
  anything there.
- **Bodies until then (v0.0.66).** Until its clear time a body lies where the actor fell, and it can be looted, in
  every kind of place: a room, a town's own map and an outdoor cell that joins the view again. Before v0.0.66 a dead
  actor of a joining outdoor cell was not spawned at all, so its body was gone at once on a later visit; that older
  method stays selectable with `chim actors corpses 0` (default 1). A body laid down again from the list is not a new
  death: an essential character's message is not shown a second time.
- **Bodies disposed of (v0.0.76).** The loot window's Dispose of Corpse removes a dead actor's body at once (after
  taking what it holds): its row keeps the death time and takes the "cleared" mark, so no body is laid down again and
  saves keep it gone; the death and the death counts are unchanged. A Persistent actor's body is refused and stays. A
  Respawn-flagged actor disposed of comes back fCorpseClearDelay game hours after its death, and a levelled creature's
  point rolls again at the next load, as OpenMW 0.51 respawns a deleted reference (npc.cpp and creature.cpp respawn,
  creaturelevlist.cpp).
- **The original data, counted (v0.0.66).** Morrowind.esm: 2,675 NPC records, 61 flagged Respawn (438 placed
  references; the clan lairs' vampires among them), 40 essential, 83 Persistent, none both Respawn and
  Persistent; 260 creature records, 28 flagged Respawn (87 placed references), 2 essential, 17 Persistent; 890
  containers, 91 flagged Respawn; 116 levelled creature lists. GMSTs: fCorpseRespawnDelay 72, fCorpseClearDelay 72,
  iMonthsToRespawn 4. Tribunal.esm: 8 of 159 NPCs and 16 of 97 creatures flagged Respawn. Bloodmoon.esm: 13 of 215
  NPCs and 3 of 75 creatures. So most of the island's people stay dead once killed; the wild creatures come back
  through the levelled lists.
- **Essential characters (v0.0.66).** When an actor whose record is flagged essential dies, by any cause (a fight, a
  spell, a fall or a script), the game's own sKilledEssential text is shown in a message box, once per death (OpenMW
  0.51 mwmechanics/actors.cpp). Play goes on; loading a save is the player's choice.
- **Saves made with other game data.** The save names the content files it was made with, and every reference it
  changed by the game's identity (the content file and the reference number, as in the first part) with a hash of the
  reference's record id. The builder writes a table of every placed reference with its record hash and its respawn flag
  (with the focus table). A save whose game data or build differs now loads: a change whose reference no longer
  exists, whose content file is gone, or whose reference now names another record is dropped and counted, never
  applied to another object (OpenMW 0.51's rule: a saved state is applied only to the reference with the same number
  and the same record id). Up to v0.0.76-dev4, levelled rolls were rolled again and the changed actor records and dead
  counts, which name rows of the other build's actor table, were left out. Since v0.0.76 they are matched by reference
  and record id ([Saves of another actor table](#saves-of-another-actor-table-v0076)). The load says how many changes
  were left out, by kind, in the console and on screen. Without the table (an older image) such a save is refused as
  before.
- **Saved form.** The list's seventh form is written only when it holds a refill time, a time of death, or the record
  hashes and content files of a list that is saved anyway; every earlier save loads.
- **Checks on the console.** `aw_placed pass HOURS` moves the game clock on as waiting does (nothing else of a rest),
  `aw_placed container` says whether the aimed container respawns, and `aw_mwscript_status` lists the refills, the
  actors back and what the last load of other game data left out.

Checked in game at 32 MB Fast RAM on the Seyda Neen MiniWind: the spore pods taken from a slough fern (flagged to
respawn) are back after 2,900 game hours and a trip to the tradehouse; an imperial guard (flagged to respawn) killed is
back; Fargoth (not flagged) stays dead. The town's levelled creatures are not spawned on that MiniWind (the outdoor
actor table is off by default), so the levelled case is checked by the native tests only.

Not yet: the actor block's other parts (spell effects, soul gems, packages) are taken over as saved. The save import
above builds on this list.

Eighth part (v0.0.66): script values by their variable's name, and the items' script values
([SAVE-SCRIPT-ROW-HINT-ONLY-65](BUGS.md), [SAVE-ITEM-SCRIPT-LOCALS-66](BUGS.md)).

- **Variables by name.** The compiled scripts name every script's variables (a key per variable: a hash of its name
  folded to lower case and its type). Every saved value carries its variable's key, and every script with saved values
  a signature of its variables (their names and types in order). While a script's variables are as saved, a value goes
  back by its slot; when a rebuilt script has a variable inserted, removed, moved or retyped, each value goes to the
  variable of its name, converted between whole numbers and floats as the original engine's rule does (a float made a
  whole number is cut toward zero, a short keeps 16 bits). A value whose variable no longer exists is left out; the load
  says in one line how many went by name and how many were left out (OpenMW 0.51 restores a reference's locals by name
  the same way).
- **Script identity.** A saved script is found by the hash of its name, its saved row only tried first; a script whose
  row moved is found with one read of every row's name hash. Two names that share a hash are never mixed: the builder
  refuses a script file in which two scripts, two globals, two quests or two worn items' ids share one, and two
  variables of one script that share one are saved without a name, so they go back only while the script is unchanged.
- **Items' script values.** The values of an item's script are saved with the item, by its holder (the player, or the
  container, NPC or creature that holds it), its item id and its instance (one instance per item kind until items are
  kept one by one): before v0.0.66 they were not saved at all. An item a container or an actor holds keeps its values
  between visits once its script changed one; an item the player wears keeps its values across map changes (they were
  dropped at every door) and, after a load, runs its script again if it is still carried, so a one-time message or
  effect does not repeat.
- **Saved form.** The list's eighth form is written only when a value keeps a name, a script a signature or an item a
  value; every earlier save loads, its values by their slot as before.

**The settled capture boundary (v0.0.66, [SAVE-INSIDE-SCRIPT-STEP-66](bugs/SAVE-INSIDE-SCRIPT-STEP-66.md)).** A save is
taken only between script steps. While the frame's script tick or a dialogue answer's result script runs, a gameplay
transaction may be half done (an item moving, a reward being given), so a save asked for then (a console command a
script's message box lets through, the save menu) is queued, not taken: the line says so, and the save is written at the
first following frame that is outside a script step and has no load waiting, with the usual Saved line. The autosave
already waited for a settled state; the recorder's starting save and the debug snapshot refuse while a step runs.

**Every part or none (v0.0.66, [SAVE-EXPORT-FAILURE-ACCEPTED-65](BUGS.md)).** A save is written only when every part of
it was kept: the changed actor records, the scripts' values, globals, quest stages and known topics, the references'
identities, the actors' and the objects' changes, the actor block, the dated journal. When one cannot be kept (no
memory, a table at its bound, a name table that cannot be read), or the world change list refuses a row while the save
is taken, the save is refused with one line naming the part: nothing of it is written, the previous save stays as it
was, and the game goes on unchanged. A native test runs the save with each part made to fail in turn. The actor
block's own parts (the spell effects, the things sold, the made spells and items, the soul gems, the faction reactions,
the revealed places, the topic pages, the forced sneak and run, the scripted weather, the crime marks, the werewolf
state, the moved placements, the packages) each name themselves, so the line says which of them could not be kept; a
part that only wanted a bigger block is not a refusal (the block grows first).

## Magic, items and effects in saved games (v0.0.61)

- **Active spell effects** are kept in a block of their own (older saves still load). Every effect applied to an actor
  by reference is kept with its time left; the player's constant-effect items are set again from what is worn after a
  load. In v0.0.61-dev2 the block was read at the wrong size, so a save made with an effect active lost the effects,
  and the made spells, enchanted items, soul gems and the other blocks stored after them, when it was loaded; it is read
  at its real size since v0.0.61-dev3 (`SAVE-EFFECTS-BLOCK-SIZE-61`). Since v0.0.75-dev13 the player can have 64 effects
  at once and all the others together 32 (before, 32 and 32). Older saves load as before, but **a save made with more than
  32 effects active on the player needs v0.0.75-dev13 or later**: with more than 64 in all, an older version drops the
  effects and also what is stored after them in the same block (the things sold, the made spells and enchanted items, the
  soul gems and the rest). Since v0.0.75-dev13 effects that cannot be read no longer take the blocks after them along.
  Since v0.0.76 an effect another character cast keeps its caster in the block (the same 21-byte entries Absorb
  effects use, with a kind of its own), so the same caster's next cast renews it after a load. An older version refuses
  such a block: the game loads with no effects active and everything saved after the block.
- **The player's attributes and skills** (v0.0.76) keep their modifier and their damage apart. The attributes' were
  always saved; the skills' modifier and damage are saved as their own part (feature bit 32768), only while one of them
  or an attribute's damage is not 0, so a save without effects on the player is byte for byte as before; an older version
  refuses a save that has the part. A save made before loads with each attribute's value kept and its damage worked out
  from the Drain effects it holds (see [MAGIC_EFFECTS.md](MAGIC_EFFECTS.md#what-reads-the-effects-and-what-stacks-v0076)).
- **Items.** The item table has no fixed number of kinds: it grows in blocks of 32 rows. A save with more than 32 kinds
  sets a feature bit (512) that older versions refuse rather than lose items; saves of the earlier 128-kind table
  (feature bit 256) still load. The player's items keep their condition and charge, and recharge over time; an NPC
  weapon's charge is kept for the session only.
- **Starting spells** are chosen once, when the character is made, and kept with the character.
- **The player's spells** (v0.0.70) are kept in a block of their own: the spells bought or given by a script, a
  disease caught, the race's and the birthsign's. Before, a load kept only the spells character creation gives, so a
  bought spell, an ability a quest gave or a disease was gone after loading a game. The abilities, diseases, blights
  and curses of an actor's list keep what they did to its stats (saved with the stats) and a mark that they act, and
  their effects that act every second are kept with the other active effects (that block is one byte longer an effect
  when it holds one of them; older saves still load).
- **Corprus** (v0.0.70) keeps its stage: each Corprus a character has, the player's or a person's, is saved with how
  many times it has worsened and when the next worsening is due, in a small block of its own after the player's
  spells (twelve bytes a Corprus; none, no block). An actor whose own spell list in the game data acts on it carries a
  mark with its saved record, so a later cure or removal undoes exactly what the list did.

## The actor block, the saved actor rows and the explored map (v0.0.66)

- **The actor block is a setting.** The block that holds the dead counts, the standing and crime marks, the known
  topics, the spell effects, the made spells and items, soul gems, sold items, the scripts' weather and movers and the
  actors' packages is `aw_save_block_kb` in `config/game.cfg`: 64 KB by default (it was a fixed 32 KB), 32 to 256
  (values outside are clamped, a value that is not a number reads as 64). Its buffer is taken only while a game is
  saved, and a buffer of the loaded block's own size only while a load waits for its scene; before, two fixed 32 KB
  buffers were held for the whole game. A save made with any earlier version (its block at most 32 KB) still loads.
  A block that needs more than the setting refuses the save with a line naming the setting; the previous save stays.
- **The explored map has a section of its own** (feature bit 4096), as long as it needs. Before, the explored land
  was written into the actor block, and a well explored map with a full block refused the whole save. A save never
  cuts the land: every explored cell is written (5 bytes for a fully explored one, 13 for the others); the rooms
  follow. Saves made by the earlier v0.0.66 builds keep it in the actor block and still load. A well explored game
  (1,752 cells, 300 rooms) takes 20,268 bytes.
- **More rooms remembered.** The explored part of 2,048 rooms is kept (it was 256: a room visited after the 256th never
  cleared on the local map, its doors hidden). That covers every room of the base game and both expansions (about
  1,750). A room costs 52 bytes in memory (its name, its 16 x 16 squares and its share of the name index); the local
  map finds a room by its name index once a frame instead of 256 searches of every name.
- **The saved actor rows** hold, for every NPC and creature of every place, what no other part of the save holds: for
  an actor of the game data, its greetings (how often it has greeted the player, and whether it has); its place,
  facing, health and death are in the world change list and the actor records (above). For a role the builder made
  (the intro's), the row also holds its place and health. An actor with nothing to keep has no row, and a row whose
  greetings are back at the game data's goes. The rows are taken when a place is left (a door, a crossing, a
  teleport), when the actor window lets an actor go, and at the save, so a place left long ago is as it was left.
  There is no fixed number any more (it was 256 rows: the 256th row stopped the capture of the rest of that place and
  the save went on without them); the rows grow as needed. A capture that memory refuses says so on the console and
  the save it belongs to is refused.
- **The rows' saved form** (feature bit 8192): per place its save ID and its rows, each row a 3-byte reference, a
  byte saying what follows, then only that (the place in whole units, the facing in 1.4 degree steps, the health,
  the greeting counts). A greeted NPC takes 4 to 6 bytes (5.7 on average with the places counted), a builder's role 11
  to 15, the most a row can take 25; the earlier form took 48 bytes for every row. 2,720 rows (2,700 greeted NPCs and
  20 roles) take 15,541 bytes. Saves of the earlier form still load, and a row in an expansion's room no longer refuses
  the save (the earlier form's place range ended before the expansions' rooms). Since v0.0.75 a row whose place is past
  32,767 whole units (an actor fallen through the world) holds it as three floats (the row's bit 128, six bytes more:
  the most a row can take is 31) instead of refusing the save; every other row is written byte for byte as before.
- **Memory.** The two fixed 32 KB buffers and the fixed 256-row tables in the five resident copies of the saved game
  held 126,936 bytes for the whole game; they are gone. What is held now: the explored map (12 bytes a cell, 52 a
  room, both in blocks of 64), the saved actor rows (48 bytes a row, in blocks of 64), and while a save is written or a
  load waits, the actor block, the explored map's section and the rows' copy.
- **Sizes measured** (the codec's test, synthetic data): a fresh save 852 bytes; with a full 64 KB actor block and the
  well explored map above, 86,760 bytes.

## Bounds above the game (v0.0.66)

Every fixed count in the save is now a guard above the game's own counts with both expansions, never a cap play can
reach: the world change list's actor rows 32,768 (the game places about 13,800 actor references; was 8,192;
[SAVE-ACTOR-ROWS-BOUND-UNDER-GAME-66](bugs/SAVE-ACTOR-ROWS-BOUND-UNDER-GAME-66.md)) and saved script locals 65,536 (the
base game declares 7,388; was 8,192; [SAVE-LOCALS-BOUND-UNDER-GAME-66](bugs/SAVE-LOCALS-BOUND-UNDER-GAME-66.md)); made
spells, enchanted items and potions, and filled soul gems 1,024 each (were 64, the 65th refused; the first 255 of each
stay in the blocks older builds read, the rest ride in blocks of their own;
[SAVE-MADE-RECORDS-64-CAP-66](bugs/SAVE-MADE-RECORDS-64-CAP-66.md)); the explored land rows 8,192
(under 1,600 land cells); the map markers' allowance up to 4,096 with 256 the default. The NPCs' crime marks grow from
32 rows by doubling to 1,024 (was 32 fixed: the 33rd witness took a bystander's row, and a save held at most 32;
[SAVE-CRIME-MARKS-32-ROWS-66](bugs/SAVE-CRIME-MARKS-32-ROWS-66.md)), the places a script reveals on the map from 128 to
1,024 (the dialogue results alone call ShowMap 249 times;
[SAVE-REVEALED-PLACES-128-CAP-66](bugs/SAVE-REVEALED-PLACES-128-CAP-66.md)), both with their first 255 in the blocks
older builds read and the rest in blocks of their own; the scripts' region weather rows 32 (was 8, under the three
masters' 16 regions). The actors' travel and follow packages keep their 255 as a guard (128 slots and 64 pending
packages cannot reach it); a package of an actor without a stable reference cannot be found again after a load and is
not saved. Each raise is a declared worst case in the resident registry's budget, with its reason; the rows cost memory
only while kept.

## Item instances: two copies of one kind kept apart (v0.0.66)

The player's items are counted per kind, with one condition and one charge per kind: two iron longswords, one worn down
in a fight and one new, could not be told apart, a copy picked up with a different condition from the carried ones was
refused, and a weapon or shield could be equipped only when exactly one was carried
([SAVE-ITEM-INSTANCES-ONE-PER-KIND-66](bugs/SAVE-ITEM-INSTANCES-ONE-PER-KIND-66.md)). Since v0.0.66 a kind's count stays
one number and ordinary identical copies stay a stack; a copy whose state differs becomes an **instance** of its own:

- An instance is one copy (or several equal copies) of a kind with its own condition or charge, or simply the copy a slot
  wears or the magic selection names. It takes its serial from the same allocator as the dropped items, so a copy dropped
  on the ground is the same thing when picked up again. The sum of a kind's instances never passes its count; a kind that
  loses its last copy loses its instances; an instance whose state equals the plain copies' and that nothing names
  merges back into the stack.
- Equipping a copy of a kind with several copies makes that copy an instance, so a blow lands on the worn copy alone; the
  slot remembers which copy it wears across a save. Spending a selected enchanted item's charge does the same for the
  selected copy; the instances recharge with the rest.
- Dropping takes the plain copies first, then one instance at a time with its condition; picking up a copy whose
  condition differs from the carried plain ones makes it an instance instead of refusing it.
- The save writes the instances, the slots' copies and the selection's copy as their own section (feature bit 16384),
  only when there is one, so a save without instances is byte for byte as before; an older build refuses such a save
  rather than merging the copies. Kept by the two-swords test (`tests/aga_item_instances_test.c`): two swords through a
  blow, a save and a load (the loaded game saves again to the same bytes), a drop and a pickup, merged when alike.
- A scripted copy's own local variables: the carried script runs for the worn copy, so its values are saved under that
  copy's instance serial (0 for a plain copy, and for an item a placed holder holds). After a load the values go back
  only while that copy is still the player's instance of that kind; a copy dropped, merged or given away since does not
  pass its values to another copy. An item's ownership (stolen) stays by kind and owner on the world change list.

## Bounds checked against the game, and old saves (v0.0.72)

Every count the save keeps was checked again against what the original game with both expansions can produce. A bound
is a guard against a damaged file, above that count; reaching one in play is a bug. Each row has a test that fails at the
old bound.

| What the save keeps | The game's count | Before | Now | The test |
| --- | --- | --- | --- | --- |
| Saved actor rows (greetings, the builder's roles) | about 3,050 NPCs placed (2,673 in the base game) | 256, the rest of a place left out | open list, guard 16,384 | 2,720 rows through the codec; 301 rows through leaving, saving and loading two places |
| Actor rows of the world change list | about 13,800 placed actor references (NPCs, creatures, levelled lists) | 8,192 | 32,768 | rows filled to the guard, one more refused and counted |
| Script variables of placed objects | 7,388 in the base game, about 11,000 with both expansions | 8,192 | 65,536 | filled to the guard |
| Made spells, enchanted items and potions; filled soul gems | the player's own: a long game brews hundreds of potions | 64 each, the 65th refused | 1,024 each, the first 255 in the blocks older builds read | 300 of each through a save |
| The NPCs' crime marks | every witness of a long game | 32, the 33rd took a bystander's row | 1,024 | 300 through a save |
| Places revealed on the map by scripts | the dialogue results alone call ShowMap 249 times | 128 | 1,024 | 300 through a save |
| Explored land, explored rooms | under 1,600 land cells, about 1,750 rooms | 2,048 cells, 256 rooms | 8,192 cells, 2,048 rooms (the land never cut) | a well explored game, 1,752 cells and 300 rooms |
| The save's list of actor changes (the actors alive at the save, an older save's entries) | at most 600 actors alive on a map, and an older save's 2,048 | four fixed tables of 2,048 for the whole game, the 2,049th refused the save | from the heap while a game is saved or loaded, guard 4,096 | 2,648 entries through a save; the guard |
| Item kinds, item instances | the game's items | 32, then one row per kind | open, an instance per differing copy | the two-swords test |

**Memory at 32 MB Fast.** The save's list of actor changes was four fixed tables of 2,048 entries of 40 bytes, held from
boot to the end of the game: 327,856 bytes of the 68040 build's static memory (the save, a load, the codec's sorted
copy and the actors' carried entries). They now take 40 bytes an entry only while a game is saved or a load waits for
its scene (600 live actors: 24,000 bytes), and nothing in play: measured in the 68040 engine's link map, its static
memory went from 3,846,344 to 3,518,700 bytes (327,644 less; [the save's budget](performance/SAVE-BUDGET.md)). The other
parts above grow by doubling and cost memory only for what is kept.

**Old saves keep loading.** A save written by the v0.0.71 release's own code (`tests/saves/v0.0.71-codec.json`, its bytes as text: the
character, 41 kinds of item and an instance, 300 actor rows, 300 change entries, the actor block, a world change list
with every part, the dated journal and the explored map) is read by every later build, each part as it was written,
and saved again to the very same bytes (`tests/test_save_old_build.py`). A save with more than 2,048 change entries is
refused by a build before v0.0.72 (its own bound), never cut.

**Objects moved by scripts.** An object with its own entity that a script moves, turns or scales (SetPos, SetAngle,
Move, MoveWorld, Rotate, RotateWorld, Position, PositionCell within its place, SetScale, ModScale) went back to the game
data's place, turn and size when its map loaded again or a game was loaded. Now, as the original engine and OpenMW
keep a changed reference's position, rotation and scale, it keeps them on the world change list: its row's place,
position and yaw, and a pose with its pitch, roll and scale (16 bytes an object, up to a guard of 1,024; about 50 of
the game's scripts move objects, each the same few). They are kept at each such call; the map's next load puts the
object back where it was left, before its scripts run; a saved game holds them in the list's ninth form, written only
when one is kept, so every other save is byte for byte as before. SetAtStart gives the place and turn back to the game
data (a scale a script gave stays, as in the original). A change the list cannot keep is said on the console. An
actor keeps its place through the actor rows as before (`tests/test_script_moved_objects.py`,
`tests/aga_ledger_poses_test.c`).

## The values a save keeps, and a refusal that names its field (v0.0.75)

A save is refused only for a state that cannot be right (a damaged table, a value that is not a number), never for a
value the game itself made. Until v0.0.75 the save's checks were tighter than the game in places, and a refusal said
only "the game state (a value out of its range)". In the main quest, a quicksave taken while a Drain Fatigue was running
loaded; the fatigue came back to its maximum, then the drain ended and gave its whole magnitude back on top, and the
current fatigue stood above its maximum: every later save was refused (SAVE-REFUSED-VALUE-RANGE-NIBANI-75).

- **Drains end at the maximum.** A Drain Health, Magicka or Fatigue that ends gives its magnitude back up to the
  maximum, and a current already above it stays where it is, as the original engine and OpenMW do (OpenMW's spell
  effect removal and its dynamic stat's setCurrent). Restore effects and the end of a Fortify never pass the maximum.
- **A current above its maximum is kept.** The game can hold one (a script's ModCurrentHealth, a lowered maximum), and
  the save writes it as it is.
- **Widened checks** (the field's width in the file is unchanged, so every older save reads as before):

| Field | Before | Now |
| --- | --- | --- |
| Health, magicka, fatigue: current and maximum | maximum 0 to 100,000; current -100,000 to 100,000 and at most the maximum | any finite number |
| The character's level | 1 to 1,000 | 1 to 2,147,483,647 |
| Attributes, their damage, skills | 0 to 1,000 | the field's full width, -32,768 to 32,767 |
| An attribute's fortify | -1,000 to 1,000 | -32,768 to 32,767 |
| The player's position | +-32,767 | +-1,000,000 |
| An actor row's place | +-32,767, else the save was refused | any place up to +-1,000,000 (the row's bit 128) |
| An actor row's health | -10,000 to 100,000 | any finite number |

- **Every refusal names its field.** The save says, for example, "Save refused: the character's level 0 is out of its
  range 1..2147483647; previous saves retained.", and a load that finds no readable generation names the field that
  stopped it. The other refusals (a part of the game that could not be kept, the generation numbers used up) keep their
  own lines.
- Kept by `tests/test_save_value_ranges_native.py` (the effects module driven from that quicksave's own active effects;
  the codec with each value above and each named refusal; a far actor row), the named line through the real save path
  (`tests/aga_save_refusal_test.c`), and every save of that main quest step read with the new code and written again
  to the very same bytes.

## A load holds what its save held (v0.0.75)

A save keeps an actor's changes in one of two places: the world change list's actor rows (a death, a fight, a levelled
point's roll, an actor let go away from where the game data puts it) and the save's own entries for the actors alive at
the save that have no row (where each one stands, its facing, its health). Until v0.0.75 a load made every entry a row
of the list for good. A save at the new game's start in Seyda Neen held 97 rows and the town map's 17 actors as
entries; after its load the list held 114 rows, the console's state check (`dbg savecheck`) named the actors part as
changed, and a save made at once wrote all 114 as rows and no entry, so each of the 17 kept a row for the rest of the
game, which no actor does without a save in between (SAVE-LOAD-ACTOR-ROWS-GROW-75).

- **An entry is the place of its actor at the save, taken once.** A load reads each entry as a scene row, held in
  memory only. When its actor spawns (the map's own actors at the scene's first tick, a joining cell's actors at their
  spawn) it takes its place, facing and fight from that row, and the row goes, unless it holds a death, a fight or a
  levelled roll, which stay rows as play keeps them.
- **Nothing the save held is lost.** A scene row no actor has taken yet (its cell has not joined since the load) is
  written by the next save as the entry it came from; the list's own form never writes it.
- **An actor alive at the save whose row holds nothing** (a respawned actor, its row emptied) is saved as an actor
  without a row: its place as an entry. Before, the save left its place out.
- **The check counts what a save writes.** `dbg savecheck`'s actors part counts and hashes the rows a save writes: not
  a row with no field left, and not a scene row. The load's console line names both parts: `actors: N changes from the
  save (R rows of the list, E entries of actors alive at the save; C carried for other modules)`.
- Kept by the actors' native test (`tests/aga_actors_test.c`, mode `loadrows`): four residents alive at the save (one
  walked), two rows and the entry of an actor the load does not spawn; after the load each resident stands where it was
  saved, the list holds 3 rows with the save's very bytes, and a save at once writes the same five entries (the code
  before: 7 rows, and no entry). The state check's test (`tests/aga_savecmd_test.c`) holds a row emptied by a respawn
  and a scene row, neither counted.

## A load gives back the creatures its save had (v0.0.75)

A load spawns the save's map first, and the player's scene set-up joins the cells around the player while it does,
before the save's world change list becomes the game's. Until v0.0.75 those joins read the list of the game before the
load, and a levelled creature point that had rolled nothing rolled again, as it does when its cell joins in play. A
save at the new game's start in Seyda Neen had 53 creatures waiting to spawn; after its load 62 waited, with the list
itself equal: seven cells had rolled their empty points again, and the creatures stood where the loaded list says
those points gave nothing. A point the game before the load had changed since the save could stand there too
(LOAD-JOINS-READ-OLD-LIST-REROLL-75).

- **The joins of a load read the save's list.** While a load waits for its map, the cells that join, the town's own
  cells and a room's levelled creatures read the save's list, never the game's before the load. A point the save never
  rolled rolls once and its roll goes into the save's list.
- **A load rolls nothing again.** A point that gave nothing at the save gives nothing after its load, a creature dead
  long enough stays as the save left it, and a body is cleared only by the delay that runs in play. The next time the
  cell joins in play the original's rules apply again. This follows OpenMW 0.51, whose load of a saved game changes to
  the save's cell without the change event, so its cells load without their respawn (`statemanagerimp.cpp`,
  `scene.cpp` `Scene::loadCell` with respawn off).
- **The load's creatures wait for its list.** The creatures the load's joins queue spawn once the save's list is the
  game's, so each takes its own row from that list.
- **The check counts them.** `dbg savecheck` has a part for it, `levelled`: the levelled creature points that give a
  creature at the place now, each point and the creature it gave, whether it already stands there or still waits for
  its spawn (`N creatures of levelled points here: S standing, W waiting`). A save and its load at the same place give
  the same; the window's status line (`chim actors table`) counts the empty points a load kept empty.
- Kept by the actors' native test (`tests/aga_actors_test.c`, mode `loadjoin`): a save with a levelled point empty,
  then play gives that point a rat, then twelve loads of the save in the engine's order; after each the place holds the
  save's actors, the point stays empty on the list, and the same two points give a creature, both waiting while the
  load waits. The code before spawned the rat at the first load and rolled the point again at every later one (11 of
  23 rolls gave a creature).

## Headroom: every count a save holds against the most the game reaches (v0.0.75)

Every count a saved game holds, with its limit (the engine's own constant), the most the game can reach with both
expansions where it has been counted, and the room left between them. A limit is a guard against a damaged file or a
runaway, never a cap play should meet; reaching one is a bug. The game's counts come from the game data as the
earlier rounds counted them (the sections above, `aw_ledger.h`), and from a late original save of one long playthrough
(about 100 hours: 7,700 changed objects, 242 touched containers, 3,000 changed actors, 2,800 script locals, 1,400
refilled places; [the save's budget](performance/SAVE-BUDGET.md)). "Not counted" means nobody has counted it yet: the
room left is then unknown, not ample.

**The world change list** (what play changed against the game data; held in play, written by every save):

| What it holds | Limit | The most the game reaches | Room left | At the limit |
| --- | --- | --- | --- | --- |
| Changed objects (taken, moved, disabled, locked, opened, dropped) | 32,768 | about 7,700 in the long game (Morrowind.esm alone places 316,116 objects) | about 25,000 (4.3 x) | not kept, counted |
| Of them with a place (moved objects, the player's drops) | 4,096 | 800 drops in the long game; the objects scripts move not counted | about 3,300 over the drops | not kept, counted |
| Stolen marks (one per kind of item and owner) | 1,024 | not counted | unknown | not kept, counted |
| Container changes (one per container and kind of item) | 8,192 | 726 in the long game (242 containers, 3 kinds each); Morrowind.esm has 890 containers | 7,466 (11 x) | not kept, counted |
| NPC faction ranks a script raised or lowered (one per NPC) | 2,048 | not counted; only an NPC a script raises or lowers takes one (the game places about 3,050 NPCs) | unknown | not kept, counted |
| Globals | 8,192 | 143 | 8,049 (57 x) | not kept, counted |
| Quest stages | 8,192 | 632 quests | 7,560 (13 x) | not kept, counted |
| Known topics | 8,192 | about 2,400 | about 5,800 (3.4 x) | not kept, counted |
| Changed dispositions (one per NPC) | 8,192 | at most one per placed NPC, about 3,050 | about 5,140 (2.7 x) | not kept, counted |
| The engine's own named facts past its 32 numbered ones | 1,024 | not counted (their names are made per place or row: drowning, water levels) | unknown | not kept, counted |
| Script locals of placed objects and global scripts | 65,536 | 7,388 declared in the base game, about 11,000 with both expansions; 2,800 changed in the long game | about 54,500 (6 x) | not kept, counted |
| Global scripts started or stopped against a new game | 2,048 | not counted; at most one per script of the game (811 of them have variables) | unknown | not kept, counted |
| Script layouts (one per script a kept local belongs to) | 4,096 | 811 scripts with variables, both expansions | 3,285 (5 x) | not kept, counted |
| Locals of scripted items (by holder and copy) | 4,096 | 929 values of 491 scripted items in placed holders; 40 scripted items the player can wear (their values not counted) | about 3,100 over the held ones | not kept, counted |
| Changed actors (death, place, fight, levelled roll) | 32,768 | about 13,800 placed actors (about 3,050 NPCs, 4,798 creatures, 6,352 levelled points) | about 19,000 (2.4 x) | not kept, counted |
| Changed actor records, the save's copy | 2,097,152 bytes (8,192 records of 182 bytes) | 546,012 bytes in the long game (3,000 records) | about 1.5 MB (3.8 x) | not kept, counted |
| Places with a refill time | 8,192 | 1,420 exterior cells and about 1,000 rooms; 1,400 in the long game | about 5,770 (3.4 x) | not kept, counted |
| Reference identities (one per reference the list names) | 65,536 | at most about 10,700 in the long game (its changed objects and actors) | about 54,800 (6 x) | not kept, counted |
| Poses of objects scripts moved | 1,024 | not counted; about 50 of the game's scripts move, turn or scale objects | unknown | not kept, counted |

**The save's other parts:**

| What it holds | Limit | The most the game reaches | Room left | At the limit |
| --- | --- | --- | --- | --- |
| The file | 4,194,304 bytes | 984,606 bytes for the long game | about 3.2 MB (4.3 x) | the save is refused and names the part |
| Live actor records (the actors' changed stats) | 8,192 | 3,000 changed in the long game; the game places about 7,850 NPCs and creatures and 6,352 levelled points | 5,192 over the long game; under the game's actors if nearly every one is changed | no new record (an unchanged record gives its place first) |
| Saved actor rows (greetings, the builder's roles), every place | 16,384 | about 3,050 placed NPCs | about 13,300 (5.4 x) | the place keeps its earlier rows, said on the console |
| Change entries (the actors alive at the save, an older save's entries) | 4,096 | 2,648: 600 actors alive on a map and an older save's 2,048 | 1,448 (1.5 x) | not kept |
| Dated journal entries | 8,192 | 2,489 in Morrowind.esm (the expansions' not counted) | 5,703 (3.3 x) | not kept, counted |
| Explored land cells | 8,192 | under 1,600 (the island and Solstheim) | over 6,590 (5.1 x) | not marked explored |
| Explored rooms | 2,048 | about 1,750 | about 300 (1.17 x) | not marked explored |
| Item kinds carried | 65,536 | not counted | unknown | no new kind taken |
| Item instances (copies with their own condition or charge) | 65,536 | not counted | unknown | no new instance |
| Made spells | 1,024 | the player's own: not counted | unknown | not made, said in the spellmaking window |
| Made items (enchanted items and potions) | 1,024 | the player's own: a long game brews hundreds of potions | unknown | not made |
| Filled soul gems | 1,024 | the player's own: not counted | unknown | not kept |
| The NPCs' crime marks | 1,024 | every witness of a long game: hundreds, not counted | unknown | a bystander's mark is reused |
| Places revealed on the map by scripts | 1,024 | the dialogue results call ShowMap 249 times, scripts more | about 775 over the dialogue's | not kept |
| Scripted weather rows | 32 | 16 regions in the three masters | 16 (2 x) | not kept |
| Saved AI packages: travel, follow, escort and a script's Wander (64 a load read before v0.0.75) | 255, written and read | 128 actor slots each with a package, and 8 more taken through a door: about 136 in play; the game's scripts and dialogue give a package to 273 actors, so the loose bound is 401 (the 128 slots full and every one of those 273 waiting as well) | about 119 over play (1.9 x); under the loose bound | the window's packages are written first; a waiting one past 255 is left out of the save, named on the console and counted in the save status and in `dbg savecheck` |
| Map markers | 4,096 (the setting's allowance, 256 by default) | the player's own | as the setting allows | no new marker |
| Charges of enchanted items other actors hold | 256 | not counted | unknown | no new one kept |
| Merchants' gold | 1,024 | one per merchant: not counted | unknown | a merchant's row goes, one holding its record's own gold first |
| Items sold to merchants | 1,024 | one per merchant and kind: not counted | unknown | the oldest is forgotten |
| One actor's inventory and spell changes | 255 each | an actor's own: not counted | unknown | not kept |

**Three counts sit close to, or under, what the game can hold:**

- **Explored rooms** keep 2,048 against about 1,750 rooms: 17 % room. The land is never cut; a room past the limit is
  not marked explored.
- **Live actor records** keep 8,192: a long game changes about 3,000, but the game places about 7,850 NPCs and creatures
  and 6,352 levelled points, so a game that changes nearly every actor would pass it. How many a whole playthrough
  changes is not counted.
- **Saved AI packages:** until v0.0.75 a load read at most 64, while a save wrote every travel, follow and escort
  package of the 128 actor slots and the packages still waiting from a load; a save with more than 64 of those loaded
  with none (register entry SAVE-PACKAGES-LOAD-READS-64-75, found reading the code; no session had reached it). Now a
  load reads all 255 a save can write (below). Play reaches about 136; only the loose bound of 401 passes 255.

**Saved AI packages since v0.0.75.** The block keeps its form (`AWPK`, version 4, a one-byte count, 39 bytes a
package), so earlier saves load as before. The limit is 255 for the save and the load alike (a static list in
`aw_ambient.c`, `SAVED_PACKAGES`), and a script's Wander counts with the others instead of being left out past 64. A
save writes the window's packages first (the actors in the 128 slots, travel, follow and escort before the Wanders),
then the packages still waiting for their actor. A waiting package past 255 is left out of the save: the console names
it (its kind, its actor's reference, whom it follows or escorts) and gives the count written and left out; the save
status (`dbg save status`) shows the last save's two counts, and `dbg savecheck` has a `packages` part (each package's
actor, kind and the actor it follows or escorts, in the window or waiting, and how many the last save left out), so a
load that kept fewer is named. The host tests: `tests/test_wander_centre.py` (100 packages saved and loaded; 255 waiting
and 10 in the window, the 10 left out named) and `tests/aga_savecmd_test.c`.

**Open: the waiting list can grow across saves.** A loaded package whose actor is not in the window waits for it (a
follow or escort also waits for its target), and every save writes it again. Nothing bounds how long it waits: an actor
that never comes back keeps its package in every later save. A long game can therefore fill the waiting list from
saves alone; past 255 the last of the waiting list are the ones left out. This slice does not change it: whether a
waiting package should end (after some days, or when its place is left) is a decision still to be taken, with these
numbers.

The limits are the engine's own constants (`engine/aga/src/aw_ledger.h`, `aw_save.h`, `aw_actorstate.h`,
`aw_mapfog.h`, `aw_jhist.h`, `aw_state.h`, `aw_mapmarks.h`, `aw_weather.h`, `aw_crime.h`, `aw_actorstate.c`,
`aw_ambient.c`, `quakedef.h`); the bound tests of the sections above keep them.

## The same play with and without a save and its load (v0.0.76)

A save is right when the game goes on after its load as it would have gone on without it. `dbg savecheck`'s hashes
show that a part changed, not which entry; and a part that comes back right at the load can still go wrong a moment
later, when a script runs its first frame again (the Ring of Azura in the Facility Cavern, ref 481184, disabled by its
own script after a load, MWSCRIPT-CELLCHANGED-ON-LOAD-75). So the same macro play is run twice, straight and with a
save and its load at a point between two of its stages, and the two runs are compared entry by entry
(SAVE-LOAD-EQUIVALENCE-REGRESSION-76):

- **What is listed.** `dbg savecheck list LABEL [PART ...]` prints the game's state as it is now, one line an entry,
  in the 14 parts of `dbg savecheck` and a 15th, `locals`: the place, the bars, the character, the inventory with each
  stack's condition and charge, the quest indices, the scripts' globals and known topics read from the interpreter
  itself, the world objects changed (enabled, disabled, moved, removed), each script's locals, the actors of the place
  as they stand (position, facing, health, dead, fighting, following) and the changed actor records (disposition, behaviour
  settings, packages), the levelled points, the spells, every owner's active effects with the time left, the standing
  and the clock. It keeps nothing and changes nothing; with the command not used it costs nothing.
- **What is compared.** `tools/save_equivalence.py` reads the two runs' lists: the reloaded run's list just after its
  save against its list once the load has settled (what the load gave back against what was saved), and the straight
  run against the reloaded run at the load, ten seconds later and at the end of the macro. A field the two runs
  already differed in before the save (each run's own pace, a roll before the point) is named as not judged.
- **What may differ.** Only what is named, part by part, in `tests/macros/save-equivalence.json`, each with its
  tolerance, the stages where it holds and its reason: the clock and `GameHour` running on, fatigue coming back, the
  player settling on the ground, the people of the place walking, an effect's time counting down. An allowance never
  takes a whole part or a whole entry, and anything else that differs fails with its part, its entry and its field.
- **Where it runs.** Main quest rungs mark the point (tests/macros/README.md, "Save and load equivalence"): the release
  from the census office in Seyda Neen, the arrival in Caius Cosades' house in Balmora and Azura's ring in the
  Facility Cavern at the end of the main quest.

## The debug-use mark (v0.0.76)

A save is often the end of a chain of runs, each started from the save the one before kept. The record of each run
(tests/macros/README.md, "Save ancestry") is the primary witness of how the save was reached. Since v0.0.76 the save
also carries a witness of its own, kept by the engine (SAVE-ANCESTRY-75):

- **What it marks.** One bit for each kind of debug command that stands in for play:
  - bit 0, a gym visit;
  - bit 1, a teleport;
  - bit 2, items given;
  - bit 3, god mode;
  - bit 4, no-clip;
  - bit 5, stats or skills set;
  - bit 6, a quest stage or the journal set;
  - bit 7, the world changed by a command (an actor placed, killed, unlocked, sent on an AI package, a script started);
  - bit 8, the clock set;
  - bit 9, vanish.

  Bits 10 to 13 are kept free for later kinds. The commands of each kind are listed in
  `engine/aga/src/aw_debuguse.c` and in the [console commands](AMIWIND_CONSOLE_COMMANDS.md#the-debug-use-mark).
  These set nothing:
  - a command that only reads or shows something;
  - `dbg mark`, which only records, and the console's saves and loads (a load brings in the loaded save's own mark);
  - the player's own ways: the Recall spell, a script's own PositionCell, a rest, the level-up read.
- **Where it is set.** In the command, where it takes effect. `AW_DebugUse` ORs one bit into a word; the game does no
  work for it each frame. The original console commands mark by what they do:
  - AddItem and Equip mark items given;
  - SetStrength on the player marks stats set;
  - the same on another actor, or Disable, marks the world changed;
  - Position on the player marks a teleport;
  - a Get marks nothing.
- **How long it lasts.** The word belongs to the session. New Game clears it (its entry in the reset registry is "the
  debug-use mark"), a load replaces it with the loaded save's mark, and every save writes it. Nothing in the game clears
  a bit.
- **Where it is in the file.** The mark is the last two bytes of the save's 32-byte label (file bytes 98 and 99,
  little-endian):
  - A label holds at most 29 letters and its reader stops at the first zero byte. Those two bytes were always zero, so
    no field moves and the file keeps its size.
  - Bit 15 says the mark is kept: the save was written by a build that keeps it.
  - Bit 14 says the history before it is unknown: the game was loaded from a save without the mark.
  - A save with any kind set also sets AWS4 feature bit 65536 (`AW_SAVE_FEATURE_DEBUG_USE`). A build without the mark
    refuses that save through its own range check ("the save's feature bits N is out of its range 0..65535") instead of
    loading it as if nothing had been used.
  - A clean save sets no feature bit, so every build of the AWS4 form loads it.
- **Why there.** The features word comes after the place, character and journal fields, so where it lies in the file
  depends on them. The label always lies at the same place: after the 12-byte header, the sequence, the profile, the
  32-byte content fingerprint and the 16-byte place. A reader outside the game finds the mark there without decoding
  the save. A new optional block would make every save longer, and it would still need a feature bit for the refusal.
- **Unknown, never clean.** A save without bit 15 reads as unknown: an older build's save, or one of the AWS1 to AWS3
  forms. The decoder refuses a save whose feature bit and kinds disagree, or whose features word is above 0x1ffff.
- **Reading it.**
  - In the game, `dbg save status` ends with the mark the next save carries ("Debug-use mark: 0x8008 god mode (the next
    save carries it)").
  - Outside the game, `tools/save_ancestry.py inspect SAVE.aws` prints each set bit by name, with the commands that set
    it.
  - `write` keeps each kept save's mark in the run's record.
  - `check` counts a kept save with a kind set as a rung that was not played, even when the run's own lines show no
    shortcut.
  - The macro `mechanics/saves/debug_use_mark` shows the mark in play: a clean save, god mode switched on, and a marked
    save that is still marked after its load.
- **Cost.** No byte in the save, 4 bytes of static memory and nothing allocated. The code grows by 5,256 bytes, 2,600
  of them in the new unit with its names and command lists. Measured unit by unit with `m68k-amigaos-size`, built by
  the 68040 compiler of the gate's c variant at -O1.

## Saves of another actor table (v0.0.76)

A save keeps each changed person's and creature's record (its health, death, disposition, inventory and spell
changes), the dead count of each kind of actor, and the world change list's levelled rolls. Each of these names rows of
the build's actor table: an actor's base, an item, a spell. Another build numbers those rows anew whenever an actor,
an item or a spell is added or removed before it. Up to v0.0.76-dev4, a save of another build therefore dropped every
changed record and every dead count at its load: a body killed in an older build stood up again, and a hurt one was
whole (SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76). OpenMW keeps an actor's state across such changes by its reference
number and its record id, and drops a state whose reference is gone or now holds another record.

- **What the save holds.** Since v0.0.76 the actor block ends with the record ids of the rows the save names
  (`AWID`):
  - the base, the item and spell changes and the worn items of every kept record;
  - every row with a dead count;
  - the player's own spell changes;
  - the actor rows of the levelled rolls.

  Never the gold row, which is the same in every table. Each entry is the row (2 bytes), the id's length (1 byte)
  and the id itself, so 3 bytes more than the id. With the masters' ids that is about 16 bytes an actor, 21 an item
  and 19 a spell. The block adds 26 bytes of its own: the table's counts and size, then its length and its tag. The
  host test's save of 4 actors, 3 items and 3 spells takes 150 bytes. A save names only what play changed: no save
  has been measured yet. The bound is every row of the three kinds (3,437 actors, 3,931 items, 1,065 spells), about
  158 KB; the actors alone are at most about 55 KB. The block grows as before (64 KB by default, doubled as needed up
  to 256 KB). At 256 KB the ids leave themselves out, and the console says so: such a save loads in another build as
  a save written before v0.0.76 does.
- **The load.** A load reads the ids when the save is of other game data, or of the same game data with a different
  actor table. Each saved row is matched to the row of the same id in this build's table. Then OpenMW's rule applies:
  a record is kept only when its reference is in this game and still holds the same record. The builder's identity
  table gives each reference's record (a levelled list's reference holds whatever it rolled). Anything else is left
  out and named, never applied to another record:
  - a record whose id is no longer in the game data;
  - an id two saved rows share, or that one saved row has twice;
  - a reference that is gone or holds another record;
  - two records of one reference;
  - a row the save does not name.

  A kept record's item or spell change whose id is gone is left out by itself; the rest of the record is kept. A worn
  item that is gone leaves its slot empty. The dead counts, the levelled rolls and the player's spell changes are
  matched by id the same way. The load prints one console line: the records, dead counts and levelled rolls kept and
  left out, the item and spell changes left out, and the first several names left out with their reference and
  reason. The load's own lines give the place.
- **What is still left out.** These name rows that the ids do not carry yet, so a save of another actor table still
  leaves them out, each with its own console line:
  - the charges of enchanted items that other actors hold;
  - the Corprus stages.

  A save of other game data also leaves out the merchants' gold and the known topics, as before.
- **The same table.** A save whose table counts and size are this build's loads exactly as before. So does one whose
  rows all match themselves: the same game data, a build whose scripts changed but whose actor table did not.
- **Older saves and older builds.** A save written before v0.0.76 holds no ids. In another build its changed records
  and dead counts are dropped as before, and the console says why. The block's own version did not change: the ids
  are read from its end, so a save without them reads as it always did. An older build that loads a v0.0.76 save
  holding AI packages reads the ids as part of those packages, which it then cannot read: it keeps none of that
  save's packages and says "Saved actor packages unreadable: none kept." Everything else of the save loads.
- **Memory.** Nothing more stays resident: the ids are written into the actor block while a game is saved. The match
  is held from the load until the scene spawns, then freed: a copy of the ids and a pair of rows for each entry.
  The code grows by 8,140 bytes in four units (the actor record 6,240, the host 1,540, the world change list 224, the
  save 136), and the static data by 16 bytes. Measured unit by unit with `m68k-amigaos-size`, built by the 68040
  compiler of the gate's c variant at -O1.
- **Tests.** `tests/test_actorstate_remap.py` builds two actor tables whose rows differ in every kind and runs the
  engine's actor record natively on both. It covers a dead mark, a wound, item, spell and worn changes, the dead counts,
  the levelled rolls and the player's spells, a reference gone, a reference that holds another record, two records of
  one reference, an ambiguous id, a save without ids and the same table. The macros `mechanics/saves/other_build_kill_part1`
  and `_part2` keep a death in play from one build's image to a later one's ([tests/macros/README.md](../tests/macros/README.md),
  "Saves from the console").

## The selected spell, the powers used, the breath and a stored copy's own state (v0.0.77)

Compared field by field with what OpenMW 0.53 writes into its save (SAVE-STATE-PARITY-73), four things were kept for
the session only. A load kept the spell selected before it, a row of whatever list the loaded character has
(SAVE-SELECTED-SPELL-NOT-KEPT-77). Every power was ready again after a load, and New Game reset none
(POWER-COOLDOWN-NOT-SAVED-66). A load gave a full breath under water. A copy put into a container lost its own
condition and charge: the container kept a count per kind of item, so a worn blade or a spent enchanted ring came back
as new (CONTAINER-ITEM-OWN-STATE-LOST-72).

- **The selected spell and the powers.** OpenMW keeps the selected spell's id and each used power with the game time
  of its use (`components/esm3/spellstate.cpp`, `SLCT`, `USED` and `TIME`); a power is ready again 24 game hours after
  its use (`mwmechanics/spells.cpp` canUsePower). The engine keeps them as named facts of the world change list:
  `amiwind:castsel` (0 none, 1 a spell, 2 a made spell), `amiwind:castselid` (the spell's record id as its name hash,
  or the made spell's place) and eight pairs `amiwind:powerN` / `amiwind:poweratN` (the power's id hash and the game
  hour of its use as a float's bits). A load selects the saved spell in the loaded character's own list by its id,
  never by its row; a spell that character no longer knows, an older save and damaged facts select nothing. New Game
  selects nothing and uses no power. `dbg cast spell list` prints what the save keeps.
- **The breath.** OpenMW keeps the seconds before drowning starts (`components/esm3/npcstats.cpp`, `DRTI`). The fact
  `amiwind:breath` holds the breath left in tenths of a second plus 1, and none when it is full. A load takes it back
  on the loaded map; a door still gives a full breath, as before.
- **A stored copy's own state.** OpenMW saves each item of a container with its own reference
  (`components/esm3/containerstate.hpp`; `cellref.cpp` writes its condition `INTV` and its enchantment charge
  `XCHG`). The world change list now keeps, per container and item, the copies put in with a state of their own: their
  count, which marks they carry, the condition (a share of the record's health) and the charge left. A put records the
  states of the copies that leave the inventory (the plain copies first, then the instances, as the inventory gives
  them up); a take gives the last put copies first, each as the kind's own state when it is all the player then holds
  of it, else as an instance. A script that takes copies out of a container drops the states past what is left, and a
  container's refill drops them all. `aw_placed container all` lists them. They are saved as the list's tenth form
  (`AWLA`), written only when one is kept: a save without one is byte for byte its earlier form, and an older save
  loads with none. An engine before v0.0.77 refuses a tenth form, as every earlier engine refused the forms after its
  own.
- **No new save section for the first three.** Named facts are part of the list since v0.0.48; an older build carries
  facts it does not know unchanged.
- **Cost.** Measured unit by unit with `m68k-amigaos-size`, the gate's c variant at -O1, the ten changed units: code 291,012 to 297,796 bytes (+6,784), initialised data
unchanged, static data 193,780 to 193,856 bytes (+76: the two lists' new fields, the cast and breath state, the two
load hooks and the counters). Resident: the
  stored states are on the heap only while there are any, 52 bytes each in steps of 16 (at most 1,024 entries, a
  damaged-file guard); the facts are 68 bytes each in the list's named facts, 2 for a selection and 2 for each power
  used, 1 while the breath is not full.
- **Tests.** `tests/test_save_state_parity.py` runs the engine's own selection and load (`aw_cast.c`) on a fact store
  with another build's row order, a spell no longer known, an older save, damaged facts and a power kept through the
  load; the 24-hour rule; the breath's value; and the list's tenth form (`tests/aga_ledger_cstate_test.c`: every field
  read back, the last put first out, a refill, damaged entries refused, the guard). The macro
  `mechanics/saves/save_state_parity_round_trip` changes each of them in play and is judged by
  `tools/save_equivalence.py` around a save and its load.

## The save list and a manual save's title (v0.0.77)

Before, the Save game and Load game lists named only the slot ("Quicksave", "Manual 1" to "Manual 4", "Autosave 1" to
"Autosave 16", with "(empty)" or why a slot cannot load), and only the selected row's facts were shown, under the
list, as the character's name, the map's id and the level. A manual save asked "Overwrite this manual slot?" and never
for a title, so after a save nothing in the list showed what it held (SAVE-SLOT-TITLES-SHOWN-77). The titles were never
there: every version of the menu since v0.0.21 drew the slot's name alone.

- **Each row.** Two lines in the small font: the slot and its title ("Manual 1: Before the talk with Caius"), or
  "Empty"; then the character and level, the place and the game time ("Hors, level 1, Molag Amur Region, 18 Last Seed
  5 a.m."). A save without a title of its own (the quicksave, the autosaves, every save before v0.0.77) shows the
  default title made from its own head: the character, the place and the time. The place is the original's name of
  the cell there outdoors, else its region's (as the map's title, OpenMW `World::getCellName`); a room, a town or a
  district by its map's title. The selected row's health and day are on the line under the list. A slot that cannot
  load still says why: "(unreadable)", or "(other game data or build)" after its title. A text wider than its row is
  drawn in the console's letters, and cut with "..." only when even they do not fit. The Load game list shows the
  same rows for the quicksave, the manual saves and the autosaves.
- **A manual save's title.** Choosing a manual slot in the Save game list opens a title field in its row. It is
  offered as the slot's own title, else as the default (the game now: "Hors, Seyda Neen, 18 Last Seed 9 a.m."). The
  first key typed replaces the offer and the first Backspace clears it, as the game's own name fields do; Enter saves,
  and Esc goes back to the list without saving. A slot that holds a save asks "Write over the save in Manual N?" with
  the new title shown first. An offer of the default left as it is saves no title, and the list then shows the same
  default from the save's head. Right after the save the list is read again and the row shows the new title. The
  quicksave writes at once, as before. A save asked for inside a script step keeps its title until it is written.
  OpenMW 0.53 (`apps/openmw/mwgui/savegamedialog.cpp`) works the same way: each save's description in the list, the
  chosen slot's description in the name field, and the cell, level and date in the details.
- **The title is the label.** A title is kept in the save's 32-byte label, the field that held the slot's name: at
  most 29 characters, printable, the spaces at its ends taken off (the label's last two bytes are the debug-use mark).
  No field, section or feature bit is added. A titled save loads in an earlier build, which reads the label and does
  not show it, and every earlier save loads here; a label that is a slot's own name is no title. A save with a title
  is exactly as long as one without. The console's lines keep naming the slot ("Saved Manual 1 (...)").
- **Read from the head only.** The list reads its rows when it opens and after every save, never while it draws:
  the first 2,936 bytes of each generation's file (the fixed fields and the 32 named values that hold the clock),
  never the whole save. Before, every slot's two files were read whole and decoded each time the list opened: up to
  21 slots of up to about a megabyte each in a long game. The clock comes from the named values
  `amiwind:clock:ready`, `:days` and `:ms`; a save whose clock is not among them shows no time, never a wrong one.
  A head's values are taken only within the codec's own ranges (the place, the view angles, a finite health, a day the
  clock keeps), so a damaged head is never drawn. A file that is there but could not be read now (no memory for its
  head, a disk error) shows "(could not be read)", never "Empty".
- **A preview, then the whole save.** The rows are a cheap preview: a head says what a file claims, not that its body
  loads, and a damaged body behind a whole head shows in the list like any other save. Before anything is asked, the
  chosen slot is read whole and checked as the load itself reads it. The load question names the save that will load
  (the slot's newest that decodes: when the newest head's body does not, the question names the generation before it
  and says why), and asks nothing when no generation loads. The question is bound to that save's file: its generation,
  its generation number, its length and its checksum field (the codec's CRC of the bytes from byte 12 to the end, so
  the first 12 bytes, the format, the length and the field itself, are not in it). The yes loads it only when the
  read that loads finds the same, compared on the very bytes the load decodes, before the generation numbers are set
  or a map is queued. A file written again in between, by another save or by one with the same file and number, is
  asked about again, and nothing loads until a second yes.
- **Which file a save writes.** The writer reads the slot again at the yes, whole, and writes over the older of its two
  saves, or a missing file, or a damaged one. It never writes over a file it could not read now: a disk error opening
  it, no memory for its bytes, or no memory in its decode (the actor rows, the change entries, the item table's rows,
  names and instances, the sections a load keeps). Every allocation of a decode says when it failed, so such a file is
  never taken as damaged. The bytes the load's refusal then names are the failed allocation's own, but for an item
  row: the table's append does not say which of its allocations failed, so it names one block of rows, an estimate
  when the blocks' directory or the name pool was the one. When neither file loads, none is missing and one could not
  be read, the save is refused and both files stay as they are. The save list reads the slots of the running
  character's own folder, never through the folder listing (which may fail, or hold 32 characters and leave this one
  out); only a character with no folder yet, whose first save makes one, has none.
- **The save written is the one the slot loads.** A slot loads the newer of its two saves by generation number, so a
  save is numbered above the slot's other file before it is encoded: above that file's save that loads, or, when that
  file is there but could not be read whole now, above the number it holds; when it could not be read even so, the
  save is refused and nothing is written. The number is checked once more just before the file is opened, and at the
  last number the save is refused, as before. A load sets the game's number to the highest of the character's saves,
  as before (a slot's load and a named file's), and now counts a file it could not read whole too; when one could not
  be read even so, the load says so, and the next save reads the character's files again first and is refused while
  one of them still cannot be read, so the character's latest save, the one a death's "load your last save" and the
  recovery from a failed load take, is always its newest. Before, a load at such a moment kept a number below that
  file's save: the next save into its slot went to the other file under it and read back fine, the slot still loaded
  the older save, and the save after that wrote over the new one; and a save into another slot was numbered under it.
- **A number is taken only from a file that checks whole.** The number of a file that could not be read whole now (no
  memory for its decode, a disk error at the first open) is taken from its bytes only once they check as the decode
  checks them first: the format, a length field that is the file's length, the codec's checksum over the bytes from
  byte 12, and the character and a place of this game in its head. They are read in pieces of 256 bytes on the stack,
  so a shortage of memory never leaves the number unknown. A file whose bytes do not check holds no save that loads
  and gives no number. The number a save is given is worked out apart from the game's: the game's number changes only
  once the file is opened for writing, and a save refused on the way leaves it as it was. Before, a damaged number in a
  file not read whole was taken as it stood: FFFFFFFF became the game's number and every later save was refused as all
  numbers used, and FEFFFFFF had a save written at the last number, which a load of it then kept.
- **Cost.** Measured unit by unit with `m68k-amigaos-size`, the gate's c variant at -O1, against the line before the
  titles: code 83,120 to 96,036 bytes (+12,916: `aw_save.c` +5,452, `aw_savemenu.c` +5,304, the new
  `aw_savelist_rules.c` 1,932, `aw_save_codec.c` +152, `aw_savecmd.c` +76), initialised data unchanged, static data
  160,928 to 162,804 bytes (+1,876: in the menu +1,764, the list's rows, 21 of 166 bytes, in place of its
  descriptions, 21 of 96 bytes, the save the load question names, 172 bytes, and the title field; in the writer and
  reader +112, the two titles, each generation's length and checksum, and the mark that has the next save read the
  files again). Opening the list takes one buffer of 2,936 bytes for the heads, given back before it draws, where it
  took one of 262,144 bytes for every file it read whole; the chosen slot's whole read when it is asked about takes
  what a load's own first read takes. A file not read whole is read again for its number in pieces of 256 bytes on the
  stack, with no allocation, its checksum worked out on the way (a second read of that file's bytes, only for such a
  file); a save's numbering after such a load reads the character's files once more, as a load does, in the record
  the writer already holds. The save file does not grow.
- **Tests.** `tests/test_save_titles.py` runs the real menu, writer and reader on real files
  (`tests/aga_save_list_test.c`): each row's title and facts, the default of a save made before the titles, a region
  outdoors, a title typed (capitals with Shift; W, A, S and D are letters there), Backspace, the question before
  writing over a save, Esc, the 29-character limit, a save queued inside a script step, the Load game list, a damaged
  file, and the bytes asked of the disk when the list opens (at most a head of each file). With faults made on cue:
  a head that cannot be had (for every slot, and for one slot alone), a disk error at the open and at the yes, a good
  head over a damaged body (past the head, at its first byte past it and at its own last byte, and a file cut right
  after the head), both files damaged, a damaged file beside a missing one, an allocation of the item table's rows, names or instances refused in
  the writer's own read (whichever file holds the only good save or the newest: nothing is opened for writing, both
  files keep their bytes, the save then loads), the folder listing failed or crowded (the running character's rows and
  the question all the same), a file written again before the yes or between the load's check and its read (asked
  again, no map queued), and a load whose look over the character's saves could not read one file whole, ended at its
  spawn and followed by saves (each save is the slot's newest and loads at its place, the next keeps it; either file,
  and at the very number the save takes; a save into another slot numbered above that file's too, and refused while
  that file still cannot be read, then the character's latest), a missing file written beside one not read (above its
  number, or refused when it could not be read even so), a file whose number is damaged to FFFFFFFF or FEFFFFFF and not
  read whole at a load and at a save (no number taken; the saves after it numbered one by one, with no load between
  and after one), and a character whose saves have used every number (refused, read whole or not). The rules
  (`tests/aga_save_titles_test.c`): the head of the codec's own bytes in each format the reader takes, refusals of a
  head that is not a save's, the title and its default, the facts line and the title field's keys.

## Where outdoor actors stand, and a save two versions write (v0.0.79)

The place of an actor let go outdoors is kept in the island's units. Until v0.0.79 a place on a town's map whose middle is
no cell's centre (Seyda Neen, Vivec) went into the save in that map's own units and was read back as the island's: around
Seyda Neen most creatures were gone as soon as the player stepped into the country beside the town
(OUTDOOR-CREATURES-REGRESSION-66). Balmora's map is centred on a cell, and the places there were kept right in every
version. The numbers alone do not say which of the two they are: `-4429 555` is a place on the island and one on Seyda
Neen's map. So since v0.0.79 the save says it.

- **The facing says whose place it is.** Every version reads a facing from -720 to 720 degrees and writes one from 0 up
  to below 360. For an actor moved outdoors this version writes one turn more (360 up to below 720) when the place is
  the island's, and one turn less (-360 up to below 0) when an earlier version stored it and its actor has not been met
  since. A facing without a turn says nothing. In the running game a facing is always 0 up to below 360; a room's place
  is the room's own and carries no mark. No save form, flag or byte was added for it.
- **One named fact, `amiwind:places`,** is in every save of this version. Versions from v0.0.59 on carry a named fact
  they do not know. A save without it was never written by this version. A game holds 1,024 named facts at most; one that
  has all of them in use and not this one is not saved: the console says so, no other fact is dropped, and the save
  before it stays on the disk as it was.
- **A save of an earlier version.** Each of its outdoor places is judged once, when its actor takes it. It is put right
  when only a town map's reading puts the actor within 4,096 units (two cells) of where the game data places it;
  otherwise it stays as stored. A town's map centred on a cell (Balmora) is not among those readings. Until the actor is
  met the save goes on saying that the place waits. The rule can be wrong for an actor that a script or the player had
  moved far from there, where the numbers happen to fit.
- **A save an earlier version wrote after this one.** A game does not go back to an earlier version and on again without
  loss. That version writes places without the mark, and takes the mark off the actors that were alive at the save it
  loaded. Such a place may be of either kind (`-4429 555` is a place on Seyda Neen's map, and one on the island a script
  may have chosen), so it is not judged: it stays as stored, the load says how many there are, and `dbg oldplaces`
  counts them. Those the earlier version stored on Seyda Neen's map or Vivec's are then wrong by that town's distance
  from the island's middle: their actors are missing in the town too, not only in the country beside it. To have them
  put right: copy the save's files, so that the game as it is stays; type `dbg oldplaces next`; load the copy before
  playing the save on. That load, and only that one, judges them by the same rule. It can also move an actor that stands
  where it should: one that a script has put somewhere in Seyda Neen or Vivec (by about 18,000 and 24,000 units). So look
  at the copy before going on with it, and keep the save it was made from.
- Kept by the actors' native test (`tests/aga_actors_test.c`, modes `oldplaces`, `newplaces` and `placemarks`) and the
  codec's (`tests/aga_save_changes_test.c`): places and facings through three saves and loads, an earlier save's place
  that waits beside this version's through two saves, a save an earlier version loaded and wrote again in between, and
  the facing at the edge of each band (359.99997 degrees and a turn make 720 in a float, so 719.99994 is written). A
  facing no save may hold (721, infinite, no number) is refused with a mark as it is without one, and so are both marks
  at once; the game whose named facts are all in use: `tests/aga_save_refusal_test.c`.

## References inspected

- Owned CharGen and CharGenDoorExitCaptain scripts: original completion/save gate.
- [OpenMW ESS importer](https://github.com/OpenMW/openmw/blob/openmw-0.49.0/apps/essimporter/importer.cpp)
- [OpenMW state manager](https://github.com/OpenMW/openmw/blob/openmw-0.49.0/apps/openmw/mwstate/statemanagerimp.cpp)
- [OpenMW creature stats fields](https://github.com/OpenMW/openmw/blob/openmw-0.49.0/components/esm3/creaturestats.hpp)

Retain original supplied saves as read-only references when collected. No such
controlled ESS comparison pair was supplied in this session; that gate is pending.
