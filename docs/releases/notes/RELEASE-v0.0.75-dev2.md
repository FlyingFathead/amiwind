# AmiWind v0.0.75-dev2 (in development)

_Last updated with AmiWind v0.0.75-dev2 (18 December 2026)._

Development snapshot, 18 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.74: In Good Company](RELEASE-v0.0.74.md). Previous snapshot: [v0.0.75-dev1](RELEASE-v0.0.75-dev1.md).

The second development snapshot of v0.0.75. It mends two faults the main quest's automated run met: a save refused after
a drained value came back, and Azura's spirit drawn before she appears. It carries the automated playthroughs of the main
quest on through the Ministry of Truth, adds debug commands that let a script read a book and ride a ferry or a
caravan, and records every run that the automated runs made on the v0.0.74 release image since the first snapshot. Each
change is tested and gated and listed below, each with what is seen in play of it. Its emulator presets,
`AmiWind-v0.0.75-dev2-FS-UAE.fs-uae` and `AmiWind-v0.0.75-dev2-WinUAE.uae`, both start with 32 MB of Fast RAM, which the
game needs.

Whether a change has been seen in play comes from the bug tracker's own records and the macro library's tries ledger: a
change with a recorded test session in the emulator says so, and every other change is not yet seen in play. Where an
item below says "passed in play on the v0.0.74 release image", the run was made on that release's build, before this
snapshot, and not on this snapshot.

## New since v0.0.75-dev1

- **A save is no longer refused for a value the game itself made.** After a quicksave taken while a Drain Fatigue was
  running was loaded, the fatigue came back to its maximum, then the drain ended and gave its whole magnitude back on
  top; the current fatigue stood above its maximum and every later save was refused as "a value out of its range"
  ([SAVE-REFUSED-VALUE-RANGE-NIBANI-75](../../bugs/SAVE-REFUSED-VALUE-RANGE-NIBANI-75.md)). A drain that ends now gives
  its points back only up to the maximum, as in OpenMW, and a current already above its maximum is kept as it is. The
  save keeps the values the game makes: the position, the level, the attributes and the skills have the full width of
  their fields, and an actor's row far from the map is written with its three coordinates instead of refusing the save.
  A refusal that can still happen names the field, its value and its range. Every save of the earlier format reads and
  writes back unchanged ([the save page](../../SAVEGAME_PLAN.md#the-values-a-save-keeps-and-a-refusal-that-names-its-field-v0075)).
  A native test runs the effects module from the quicksave's own active effects and the codec with each value. Made and
  tested, not seen in play yet: the main quest's automated run from the Urshilaku burial caverns onwards on the dev2 image
  decides it.
- **Azura's spirit is drawn only from her fade-in to her fade-out.** At the end of the main quest her model fades in and
  out by its animation, and the room drew it solid from the moment she is enabled, so she stood there before she
  appeared and after she left. A model whose shapes all fade together is now drawn only between half its alpha going
  up and going down, and hidden when the room loads; her spirit is drawn from 1.33 s to 7.67 s into her second idle
  ([AZURA-SPIRIT-NO-FADE-72](../../bugs/AZURA-SPIRIT-NO-FADE-72.md), [the interior store](../../chim/INTERIOR_STORE.md)).
  Tests on the pose table and the engine's pose rows fail on the earlier code. Made and tested, not seen in play yet.
- **The main quest's rungs 22 to 32 as library macros, and a book reader for scripts.** New library macros carry the quest
  on to rung 32, among them Caius Cosades recalled to the Imperial City and the promotion to Operative (rung 27),
  Mehra Milo's note to Amaya and the key to the Ministry of Truth (rung 28), Mehra Milo freed from the Ministry of
  Truth (rung 29), Blatta Hateria's boat to Holamayan and the monastery's shield opening at dawn (rung 30), the Lost
  Prophecies from Gilvas Barelo (rung 31), and the boat back to Ebonheart (rung 32). The Urshilaku camp in rungs 15 and
  17 is now walked through its yurt doors instead of crossed by a teleport. A debug script can read a book: `dbg reader` names the open book, note or
  scroll, takes it with the reader's own Take and closes it with its Close ([the console commands](../../AMIWIND_CONSOLE_COMMANDS.md),
  [the main quest's page](../../macros/quest-main.md), [the macro library](../../MACROS.md)). The new rungs are not run yet
  and are not seen in play.
- **A debug script can ride a ferry or a caravan.** `dbg travel` lists the destinations, prices and hours of the open
  travel window; `dbg travel ride` picks one with the window's own keys and pays the fare as a player does, so the clock,
  the fade and the arrival are the window's own; `dbg travel close` leaves it. A scripted conversation step opens a
  service (Travel, Barter, Training and the others) by its row ([the console commands](../../AMIWIND_CONSOLE_COMMANDS.md),
  [the scripting guide](../../FS-UAE-DEVELOPMENT.md), [the cost of the debug tools](../../performance/DEBUG_COST.md)). Made
  and tested, not run in a session yet.
- **The debug automatic fight walks round its target when its line stays blocked.** When another actor or a wall holds
  the line to the target for two seconds, the fight command walks round the target at striking reach with the view held
  on it, turning back when one way gets nowhere, and strikes as soon as the line is clear; it never moves or strikes the
  follower and never teleports ([FIGHTALL-ALLY-IN-LINE-STALL-74](../../bugs/FIGHTALL-ALLY-IN-LINE-STALL-74.md),
  [the combat page](../../COMBAT.md)). A native test with a wall on one side and a follower walking back into the line
  fails on the earlier code. Made and tested, not seen in play yet: the main quest's tenth rung on the dev2 image decides
  it.
- **The macro library's entries for earlier changes, with new ones.** The library gained entries for the Telekinesis reach,
  persons dressed as the original, a spell no record names learnt and cast, the debug gym's seeded ring repeating its
  fights, and three entries mended after the release runs. The Telekinesis entry passed in play on the v0.0.75-dev1 image:
  with the effect the reach grows from 48 to 186 units and an ordinary food crate in Balmora opens from 74 units away. The
  gym's seed entry has not passed in play yet.
- **The docs pages have a declared kind and a freshness check.** Every public page is listed in the docs page list with its
  kind, and a check refuses a page of the current state that names an older release as the newest. The project state page
  is a short current page, and its earlier text is kept as history. Builder and documentation only.

### Seen in play on the v0.0.74 release image since v0.0.75-dev1

These are the automated runs of 18 December 2026 on the build of the v0.0.74 release, recorded as passes in the macro
library's tries ledger. They show the release's behaviour; none of them is a run of this snapshot.

- **Main quest rung 16**, the Bonebiter errand in the Urshilaku burial caverns, passed in play.
- **The sweep of changes the v0.0.74 notes list as not yet seen in play.** Passed in play: a follower's end read by the
  script that waits for it (the Huleeya informant step); a fighter's spell paying its magicka; Damage Magicka and Damage
  Fatigue lowering a fighter's magicka and fatigue, and a Damage Attribute of under 15 a second taking points; a
  scripted wander centred where the actor stands; a blocked blow training the weapon skill; a door used by the debug
  interaction while the load's long frame fell inside its window; a skill book read at the Seyda Neen lighthouse raising
  Unarmored from 15 to 16; a rest in Caius Cosades' bed with the event lines on; persons dressed as the original dresses
  them (Hrisskar Flat-Foot with his shield and sword, Dranas Dradas in his shirt and pants, and Fargoth and Varus Vatinius
  putting on what a script gives them); a spell no record names, the shrine blessing for Unarmored, learnt and cast; and
  a fighter casting its Cast When Used ring and drinking the Restore Health potion it carries.
- **Seen in play too:** the use key talking again at once after a conversation window, a caster wearing the bound items of
  its own Bound spell, a wait and a rest each ending with the line that names what ended them, and Divine and Almsivi
  Intervention cast from scrolls taking the player where the original's rule says.
- **The sweep's batch of scripted places** passed in play: the hollow treestump of Seyda Neen opening through its own
  script; the ring given back to Fargoth ending his quest; the Open scroll on a Seyda Neen shack door; The First Barrier
  scroll taken in Veloth Ancestral Tomb and cast; the Balmora board at the Seyda Neen crossroads naming its place; the
  bar counter flap of a Balmora shop swinging up; a donation at the Shrine of St. Rilm in Balmora's temple; the Stone of
  Erlendr at Brodir Grove giving its gift of speed; and the cursed glass dagger of the Ramimilk shrine calling a
  Dremora Lord.

### Work in progress

These are plans, not changes; none of them is in this snapshot.

- **The automated playthroughs in the game:** the main quest past rung 16 in the automated runs. A save refused after the
  burial caverns stopped rung 17 on the release image; the change above is what the next runs check.
- **The seen-in-play sweep** of the changes the v0.0.74 notes list as not yet seen in play, and of the changes of the
  first and second snapshots of this line.

The rest of the open plan follows the [roadmap](../../ROADMAP.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklists of [v0.0.75-dev1](RELEASE-v0.0.75-dev1.md#in-game-checklist-for-this-snapshot) stand. Switch on the
developer commands first (`developer 1`). Each part below is made and tested and is not yet seen in play:

- **Saves.** After a Drain Fatigue ends, the fatigue stays at or under its maximum, and a save made then is accepted; a
  refusal names its field.
- **Azura's spirit.** At the end of the main quest she is not there before her fade-in and is gone after her fade-out.
- **Debug book reader.** With a book open under a debug script, `dbg reader` names it and takes or closes it.
- **Debug travel.** At a shipmaster's or caravaner's travel window, `dbg travel` lists the rows and `dbg travel ride`
  pays the fare and travels.
- **Debug automatic fight.** With a follower standing between the player and an enemy, `dbg fightallhostiles` walks round
  the enemy and strikes it, and never the follower.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The Known list of [v0.0.75-dev1](RELEASE-v0.0.75-dev1.md#known-in-this-build) stands, adjusted below, and with it the
list of [v0.0.74](RELEASE-v0.0.74.md#known-in-this-build) as corrected there on 18 December 2026.

- **Fixed in source in this snapshot, not seen in play yet:** the save refused after a drained fatigue comes back
  ([SAVE-REFUSED-VALUE-RANGE-NIBANI-75](../../bugs/SAVE-REFUSED-VALUE-RANGE-NIBANI-75.md)) and Azura's spirit drawn solid
  from the start ([AZURA-SPIRIT-NO-FADE-72](../../bugs/AZURA-SPIRIT-NO-FADE-72.md)).
- **The Heart chamber's colours turn brown during the fight at the end of the main quest**
  ([HEART-CHAMBER-COLOURS-TURN-BROWN-72](../../bugs/HEART-CHAMBER-COLOURS-TURN-BROWN-72.md)).
- **The player's Invisibility does not end** on a cast, an attack, an item used or a pick-up, as it does in the original;
  found by reading the source ([INVISIBILITY-NEVER-BROKEN-75](../../bugs/INVISIBILITY-NEVER-BROKEN-75.md)).
- **The debug automatic fight stalled when a follower stayed between the player and its target** on the v0.0.75-dev1 image
  (the main quest's tenth rung). It is a debug tool and not part of normal play. Fixed in source in this snapshot (the walk
  round the target above), not seen in play yet
  ([FIGHTALL-ALLY-IN-LINE-STALL-74](../../bugs/FIGHTALL-ALLY-IN-LINE-STALL-74.md)).
- **The silt striders of Balmora and Seyda Neen offer only the town table's destination**: the town table replaces their
  travel rows, so Balmora's offers Seyda Neen alone; found by reading the source
  ([BALMORA-STRIDER-TOWN-TABLE-ONLY-75](../../bugs/BALMORA-STRIDER-TOWN-TABLE-ONLY-75.md)).
- **Telekinesis does not reach the barrel in a Seyda Neen courtyard** that is an opening's own object, unlike the original;
  ordinary containers are reached
  ([TELEKINESIS-COURTYARD-BARREL-NO-RANGE-74](../../bugs/TELEKINESIS-COURTYARD-BARREL-NO-RANGE-74.md)).
- **Two library macros failed on the v0.0.74 release image** at a step that waits for a line: a follower going through a
  load door and the load refusals with their boxes. The wait and rest end lines, a hurt fighter's potion and a caster's
  bound items passed on a later run. The changes behind the two keep their earlier state.
- **Main quest rungs 17 to 32 are not seen in play.** Rung 17 stopped at the refused save above, rungs 18 and 19 stopped at
  their starts, and rungs 20 to 32 are not run yet. The quests after the main quest's early rungs are not played through
  by script.
- **Most of the casting tracker's results are open** as in the release.
