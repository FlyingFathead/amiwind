# AmiWind v0.0.74-dev6 (in development)

_Last updated with AmiWind v0.0.74-dev6 (15 December 2026)._

Development snapshot, 15 December 2026, in development. Running on CHIM Engine v0.2.2. Previous snapshot:
[v0.0.74-dev5](RELEASE-v0.0.74-dev5.md). Previous release: [v0.0.73: Enchant, Automate And Repair](RELEASE-v0.0.73.md).

The sixth development snapshot of v0.0.74. It carries two changes of the engine's debug automation, the debug
teleport's standing spot for an object and one aim point for the automated walks, talks and fights, and the main quest
from the start of the game to the rank of Blades Apprentice as seven automated runs, which were played in the game on
the v0.0.74-dev5 image. A tries ledger now keeps every run of the macro library, and each quest has a page of what was
tried. Each change is tested and gated and listed below, each with what is seen in play of it. Its emulator presets,
`AmiWind-v0.0.74-dev6-FS-UAE.fs-uae` and `AmiWind-v0.0.74-dev6-WinUAE.uae`, both start with 32 MB of Fast RAM, which
the game needs.

Whether a change has been seen in play comes from the bug tracker's own records and the tries ledger: a change with a
recorded test session in the emulator says so, and every other change is not yet seen in play; each change below says
which it is.

## New since v0.0.74-dev5

- **The debug teleport to an item, container, plant or named activator stands only where the use key can take it.**
  `dbg tp id` took a standing spot when the line from the eye to the object's aim point met nothing beyond the object's
  own box size, so the map or another placed object could stand in front of it: the Seyda Neen lighthouse's skill book
  was faced from the floor below its table's edge, where the use key's focus was nothing, and the scroll of the First
  Barrier in Veloth Ancestral Tomb from behind an urn, where the focus was the urn. A spot is now taken only where the
  focus the use key itself finds, asked from that spot at the arrival's angles, is the object; spots passed over are
  counted and the last focus found is named, and when no spot qualifies nothing moves and the failure line says how many
  were passed over. People, creatures and doors keep their own rules. A focus asked from a spot outdoors that lies past
  an exterior cell's edge keeps the placed objects read for where the player stands, so the ask does not make the
  placed list start again
  ([DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74](../../bugs/DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74.md), fixed in
  source on this line; [debug overlays](../../DEBUG_OVERLAYS.md), [the console commands](../../AMIWIND_CONSOLE_COMMANDS.md)).
  The native tests put a book on a slab and a scroll behind an urn and fail on the previous code. Made and tested, not
  seen in play yet.
- **One aim point for the automated walks, talks and fights.** `dbg interact`, the automated fight (`dbg npcattack`,
  `dbg fight`, `dbg fightallhostiles`) and `dbg aim actor` and `dbg aim follow`, and through them the stats gym's ring,
  each had an aim of their own at a person or creature: three quarters of its box, seven tenths of it, two thirds of it,
  with a box that is the same height for every race. They now take one rule. A person is aimed at three quarters of its
  drawn height above its feet, that height being the box's height times the person's race and sex height and its own
  scale (a male wood elf at 22.4 units, a high elf at 27.4); a creature at the middle of its drawn body, so a mudcrab is
  aimed at low and a cliff racer in flight high; an object as before, at the box the use key tests. The walk keeps the
  view level, and the face at the end turns and tilts toward the point. The console's lines name the aim in plain words
  ([combat](../../COMBAT.md), [the stats gym](../../STATS_GYM.md), [the console commands](../../AMIWIND_CONSOLE_COMMANDS.md)).
  The tests give the same point for `dbg interact`, the fight and `dbg aim`, and fail on the earlier rules. Made and
  tested, not seen in play yet.
- **The main quest from the start of the game to the rank of Blades Apprentice runs as seven automated rungs.** Each
  rung is a run from the save the rung before it wrote: the Dwemer puzzle box taken in Arkngthand, Cells of Hollow Hand;
  the box given to Hasphat Antabolis and his notes on the Sixth House; the notes taken to Caius Cosades and his orders
  for Sharn gra-Muzgob; Sharn gra-Muzgob's errand and her directions to Andrano Ancestral Tomb; the skull of Llevule
  Andrano taken from the tomb; the skull given to Sharn and her notes on the Nerevarine cult; and the notes taken back to
  Caius Cosades for the promotion to Blades Apprentice and his gift of the scrolls of Divine and Almsivi Intervention.
  A run that starts from a save loads the quicksave of the earlier run's character before its script. Each run keeps the
  journal over a quicksave and its load and reads each quest's status back, and the quest verdict judges the approach,
  the item taken, the script's lines, the journal index and the notice. A debug help a run used is declared in its
  script and judged apart from the played pass: a verdict that stood on such a help ends as intervened, never as a
  played pass. All seven runs passed in the game, on the v0.0.74-dev5 image at 32 MB Fast RAM ([the macros](../../MACROS.md),
  [the main quest's page of tries](../../macros/quest-main.md)). The only debug help was an iron battle axe and
  Restore Health potions given before the fight at the puzzle box, since the character dies bare-handed against the
  bandits there, and the road into Andrano Ancestral Tomb was a declared teleport; the tomb's own walk is still to be
  played. Because the use key cannot focus the box from the spot the debug teleport stood at, the puzzle box segment
  also carries one declared fallback, a console activate of the box that is taken only when the use ends blocked and that
  the verdict marks as intervened, never as a played pass; the entry that records the box's focus is under Known below.
  Seen in play on the v0.0.74-dev5 image.
- **The macro library keeps a tries ledger and a page per quest.** Every automated run of a library entry is a try, kept
  whether it passed or failed: one sealed row of `tests/macros/tries.json` holds the entry and its quest, the
  conversation path the run took, the journal indexes it set, the result, for a failure its kind, step and place, the
  stills and clips, and the version and commit. A pass moves the entry's last-pass row, which no other command writes.
  The check refuses a row whose seal does not match its fields, the same run twice and a last-pass row that is not the
  entry's last pass, and the ledger merges by union, so parallel branches keep both sides' rows. `tools/macro_library.py
  index write` renders a page per quest (`docs/macros/`) with its entries, their last try and last pass, an outcome tree
  of the topics and Choice rows tried and passed, tried and failed with where and why, or not tried yet, and the journal
  indexes reached; a quest page says none is listed yet until a run lists a Choice row. The ledger holds nine tries of the
  main quest from 15 December: seven passed and two failed, the first two tries of the puzzle box rung
  ([the macros](../../MACROS.md), [the main quest's page](../../macros/quest-main.md)). A tool of the library and its
  records; not a change of the game.
- **The register.** Two entries are new, both found by the main quest's runs on the v0.0.74-dev5 image and open: the
  Dwemer puzzle box on its shelf cannot be focused with the use key from the spot the debug teleport stood at
  ([ARK-PUZZLE-BOX-NO-FOCUS-74](../../bugs/ARK-PUZZLE-BOX-NO-FOCUS-74.md)), and the debug screen report does not list the
  death box, so a run cannot wait for it or answer it ([DBG-SCREEN-NO-DEATH-BOX-74](../../bugs/DBG-SCREEN-NO-DEATH-BOX-74.md)).
  The debug teleport's entry above is fixed in source on this line.

### Work in progress

These are plans, not changes; none of them is in this snapshot.

- **The automated playthroughs in the game:** the main quest past the rank of Blades Apprentice, the walk into Andrano
  Ancestral Tomb in place of the declared teleport, and the seen-in-play sweep's remaining macros with a verdict each.
- **A casting tracker for spells and scrolls,** with Divine and Almsivi Intervention and Telekinesis.
- **An approach from several angles** for the automated use of objects.
- **The stats gym:** the remaining stations, a slope station, and kits for the training types that have none yet.
- **Checks in play** of everything above and of the earlier changes that are made and tested and not yet seen in play,
  among them the dialogue window's colours and the werewolf's view.

The rest of the open plan follows the [roadmap](../../ROADMAP.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklists of [v0.0.74-dev1](RELEASE-v0.0.74-dev1.md#in-game-checklist-for-this-snapshot),
[v0.0.74-dev2](RELEASE-v0.0.74-dev2.md#in-game-checklist-for-this-snapshot),
[v0.0.74-dev3](RELEASE-v0.0.74-dev3.md#in-game-checklist-for-this-snapshot),
[v0.0.74-dev4](RELEASE-v0.0.74-dev4.md#in-game-checklist-for-this-snapshot) and
[v0.0.74-dev5](RELEASE-v0.0.74-dev5.md#in-game-checklist-for-this-snapshot) stand. Switch on the developer commands
first (`developer 1`). Each part below is made and tested and is not yet seen in play:

- **The debug teleport to an item.** `dbg tp id` to the skill book in the Seyda Neen lighthouse and to the scroll of the
  First Barrier in Veloth Ancestral Tomb: the player stands where the use key's focus is the object, and the use key
  takes the book or reads the scroll.
- **The aim of the automated walks, talks and fights.** An automated talk or fight aims at a person's upper body and at a
  creature's middle, and the view stays level while it walks.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The Known list of [v0.0.74-dev5](RELEASE-v0.0.74-dev5.md#known-in-this-build), which carries those of
[v0.0.74-dev4](RELEASE-v0.0.74-dev4.md#known-in-this-build), [v0.0.74-dev3](RELEASE-v0.0.74-dev3.md#known-in-this-build),
[v0.0.74-dev2](RELEASE-v0.0.74-dev2.md#known-in-this-build), [v0.0.74-dev1](RELEASE-v0.0.74-dev1.md#known-in-this-build)
and [v0.0.73](RELEASE-v0.0.73.md#known-in-this-build) whole, stands, except that the debug teleport's standing spot
([DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74](../../bugs/DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74.md)) is fixed in
source on this line and not seen in play yet, so the macro library's lighthouse skill book and First Barrier entries
have not run again. New and open:

- **The Dwemer puzzle box in Arkngthand, Cells of Hollow Hand cannot be focused with the use key** from the spot the
  debug teleport stood at: the line to it meets its shelf first, although the box shows on the shelf's open lower
  board. The entry is open and its cause is not known yet; it matters most if a player cannot take the box either,
  since the main quest goes on from the box
  ([ARK-PUZZLE-BOX-NO-FOCUS-74](../../bugs/ARK-PUZZLE-BOX-NO-FOCUS-74.md)).
- **The debug screen report does not list the death box:** while the game asks whether to load the most recent save,
  the report says the game is in play, so an automated run cannot wait for the box or answer it
  ([DBG-SCREEN-NO-DEATH-BOX-74](../../bugs/DBG-SCREEN-NO-DEATH-BOX-74.md)).

Still open, among others, from the earlier lists:

- **On a Raspberry Pi 4B the frame rate drops on the prison ship's decks, on the Seyda Neen docks and in the towns,**
  more than in v0.0.72; the stairway, the census office and the wilderness stay fast
  ([PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73](../../bugs/PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73.md)).
- **Townspeople sometimes run instead of walking on their daily rounds,** and walkers can gather around one person for a
  while before they pass, as they step straight toward their next point without going round each other
  ([PLAYER-WALK-PLAYS-RUN-GROUP-69](../../bugs/PLAYER-WALK-PLAYS-RUN-GROUP-69.md),
  [SEYDA-GUARDS-BUNCH-AROUND-RESIDENT-73](../../bugs/SEYDA-GUARDS-BUNCH-AROUND-RESIDENT-73.md)).
- **The character and creature models are today's and do not pass the model shape check; they ship as an exception, by
  the maintainer's decision**
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md),
  [MESH-REDUCTION-SEAMS-62](../../bugs/MESH-REDUCTION-SEAMS-62.md),
  [ACTOR-MODELS-WORSE-THAN-V067-72](../../bugs/ACTOR-MODELS-WORSE-THAN-V067-72.md)).
- **The stats gym and the automated playthroughs:** the first blow struck twice is fixed in source and not seen in play
  yet, the macro library ran in the game on the v0.0.74-dev4 image with 17 of its 20 entries passing, and the gym's
  remaining stations are checked by tests only; the shooting line's two faults were seen fixed in the game on the
  v0.0.74-dev5 image, as were the quest runs above
  ([PLAYER-FIRST-BLOW-STRUCK-TWICE-74](../../bugs/PLAYER-FIRST-BLOW-STRUCK-TWICE-74.md)).
- Every other open entry, among them the werewolf form's view and death shape, the dialogue window's colours, the
  sounds that do not play yet, enchanting and repair, the builder and its tools and those carried from v0.0.72, is in
  the Known list of [v0.0.74-dev5](RELEASE-v0.0.74-dev5.md#known-in-this-build) and in the [bug tracker](../../BUGS.md).
