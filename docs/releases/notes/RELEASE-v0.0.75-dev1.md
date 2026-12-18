# AmiWind v0.0.75-dev1 (in development)

_Last updated with AmiWind v0.0.75-dev1 (18 December 2026)._

Development snapshot, 18 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.74: In Good Company](RELEASE-v0.0.74.md).

The first development snapshot of v0.0.75, made after the v0.0.74 release. It mends two faults that stopped automated
runs, the debug gym's reused spawn slot and the automated fight's strike behind a body, and it carries the automated
playthroughs of the main quest further: library macros for the rungs from Sul-Matuul's initiation rite on, and the
library's entries for earlier changes, run on the v0.0.74 release image. It also records what the automated runs on that
image showed. Each change is tested and gated and listed below, each with what is seen in play of it. Its emulator
presets, `AmiWind-v0.0.75-dev1-FS-UAE.fs-uae` and `AmiWind-v0.0.75-dev1-WinUAE.uae`, both start with 32 MB of Fast RAM,
which the game needs.

Whether a change has been seen in play comes from the bug tracker's own records and the macro library's tries ledger: a
change with a recorded test session in the emulator says so, and every other change is not yet seen in play. Where a
change below says "seen in play on the v0.0.74 release image", the run was made on that release's build, before this
snapshot, and not on this snapshot.

## New since v0.0.74

- **A reused spawn slot starts as a new reference.** From the 257th debug spawn of a session a spawn slot whose actor is
  gone is handed out again. Only the slot's row of the list of changed actors and its script values were dropped; the
  actor's live record, which holds its health, magicka, fatigue and death, stayed under the reused key, so the stats gym's
  new ring partner came in at the worn-out health of the slot's first one and the ring ended its rounds on twenty partner
  resets ([DBG-SPAWN-SLOT-REUSE-KEEPS-HEALTH-74](../../bugs/DBG-SPAWN-SLOT-REUSE-KEEPS-HEALTH-74.md)). A key that comes free
  is now forgotten whole: its row and script values, its live record, effects, always-active spells and item charges,
  every fight order against it, what was sold to it, and on the world's change list what was taken from or put into its
  body, its disposition, its faction rank, its pose and the map's hidden entry. As in the original, where a placed
  creature or person is a new reference of its record, the next actor given the key starts from its record: a spawned
  creature or character arrives with its record's health, never the damage or death of the one before it. The debug
  spawn, the stats gym, a cut-short rest's creature, the despawn commands, a summon's end and a deleted script-made
  placement all go through it ([the stats gym](../../STATS_GYM.md)). A native test runs the slot's reuse over the real
  actor records, effects, spells and change list. Made and tested, not seen in play yet.
- **The automated fight strikes a target with a body lying in the line.** The fight's strike confirmation took the
  inspect view's pick, which tests every drawn actor by its box, bodies included, so a dead actor lying in front of the
  target held the crosshair and the fight never swung: in Vivec's Black Shalk Cornerclub, and in a fight at Urven Davor
  with a dead man in front of him. In the original a blow never meets the dead, and the blow's own rule here already
  passed them. The pick now takes an optional pass, asked only of an actor the ray meets, and the fight passes every dead
  actor but its target; the inspect view's pin and the camera orbit still pick bodies
  ([FIGHTALL-CORPSE-HOLDS-CROSSHAIR-74](../../bugs/FIGHTALL-CORPSE-HOLDS-CROSSHAIR-74.md), [the combat page](../../COMBAT.md)).
  Made and tested, not seen in play yet.
- **The player's blows at a low creature, checked in play.** Two library macros run the player's blows at a mudcrab and a
  kwama forager in the stats gym, view level and then on the creature's body, and count each blow found by the crosshair.
  Seen in play on the v0.0.74 release image: every blow at a mudcrab and at a kwama forager was found by the crosshair; at
  Short Blade 75, 12 of 12 blows hit each; at Short Blade 5 the misses follow the original's hit chance
  ([PLAYER-MELEE-MISSES-LOW-CREATURE-73](../../bugs/PLAYER-MELEE-MISSES-LOW-CREATURE-73.md), confirmed in play).
- **The main quest's rungs 15 to 21 as library macros.** Each rung of the main quest from Zabamund's tribute to the caves
  of Ilunibi is a library macro that runs from the save before it, with a console log segment and named stills at its look
  points: rung 15, Zabamund's tribute, Sul-Matuul's initiation rite and the burial caverns; rungs 16 to 21 take the
  quest on through the Bonebiter errand, the test of Nibani Maesa, the orders of the Sixth House, Raesa's report, the
  mouth of the caves of Ilunibi and the walk down to Soul's Rattle ([the main quest's page](../../macros/quest-main.md),
  [the macro library](../../MACROS.md)). Rung 15 passed in play on the v0.0.74 release image. Rungs 16 to 21 are not run
  yet and are not seen in play.
- **The macro library's entries for earlier changes, run on the release image.** The library gained entries for changes
  the v0.0.74 notes list as made and tested and not seen in play, fixes to entries that failed on their own steps, and a
  check that refuses a macro waiting twice in a row for lines of one report. Seen in play on the v0.0.74 release image,
  each recorded as a pass in the tries ledger: the stats gym's ring from a new game (ten blows struck, ten taken and ten
  blocked), its Security station and its shooting line; a resident hurt in a fight that does not end in a death, with his
  hurt kept after the end and the next start from it, and the same resident read after a save and a load; a script's travel
  to a point the walker cannot reach exactly, ended once it stood near it for two seconds; the werewolf's first-person view;
  and a summoned scamp taking as its foe a creature that attacks its summoner. On the same image five entries failed at a
  step that waits for a line, and are not seen in play: a person casting Bound Dagger and Bound Helm on itself, a hurt
  fighter drinking the potion it carries, a follower going through a load door, the load refusals and failures with their
  boxes, and a wait and a rest each ending with the line that names what ended them
  ([the macro library](../../MACROS.md)).
- **Also seen in play on the v0.0.74 release image.** Main quest rungs 10 to 14 passed in the automated runs, and with
  them the escorts that walk with the follower through load doors (see the correction to the
  [v0.0.74 notes](RELEASE-v0.0.74.md)): Mehra Milo to Huleeya, Huleeya to Addhiranirr, Addhiranirr to Caius's report,
  Caius's report to Zainsubani, and Zainsubani to the Urshilaku orders. Rung 9, the Vivec informants to Mehra Milo, passed.
  Alchemy passed: the alchemy window with the ingredient pictures, a named potion made two at a time through the count box
  and made again, a retort brew, and drinking and eating.

### Work in progress

These are plans, not changes; none of them is in this snapshot.

- **The automated playthroughs in the game:** the main quest past rung 15 in the automated runs, and the seen-in-play
  sweep of the changes the v0.0.74 notes list as not yet seen in play.

The rest of the open plan follows the [roadmap](../../ROADMAP.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklists of [v0.0.74](RELEASE-v0.0.74.md#in-game-checklist-for-this-release) stand. Switch on the developer
commands first (`developer 1`). Each part below is made and tested and is not yet seen in play:

- **Spawned actors.** In the stats gym, spawn and despawn creatures and characters many times over: a newly spawned one
  has its record's health, never the damage or death of an earlier one.
- **The automated fight.** With a body lying in front of a target, the automated fight still strikes the target.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The Known list of [v0.0.74](RELEASE-v0.0.74.md#known-in-this-build) stands, except for what the correction of
18 December 2026 in those notes says: the road to Huleeya, Addhiranirr and Duvianus and the followers' door crossing were
run in play on the release image (rungs 10 to 14), and the debug spawn's reused slot and the automated fight's strike
behind a body are changed in source and not seen in play yet. New in this snapshot:

- **Five library macros failed on the v0.0.74 release image** at a step that waits for a line: the bound items of a
  casting person, a hurt fighter's potion, a follower through a load door, the load refusals with their boxes, and the
  wait and rest end lines. They are not seen in play, and the changes they check keep their earlier state.
- **Main quest rungs 16 to 21 are not run yet,** and the quests after the main quest's early rungs are not played through
  by script.
- **Most of the casting tracker's results are open** as in the release.
- **A save can be refused after a drained fatigue comes back.** When a Drain Fatigue ends, the drained points are given
  back without a cap, so the current fatigue can stand above its maximum; from then on every save is refused as "a value
  out of its range" and the earlier saves are kept
  ([SAVE-REFUSED-VALUE-RANGE-NIBANI-75](../../bugs/SAVE-REFUSED-VALUE-RANGE-NIBANI-75.md)). The main quest's scripted
  run met it in the Urshilaku Camp after the Ancestral Tomb of the burial caverns. The fix comes in the next snapshot.
- **The end of the main quest:** the Heart chamber's colours turn brown during the fight
  ([HEART-CHAMBER-COLOURS-TURN-BROWN-72](../../bugs/HEART-CHAMBER-COLOURS-TURN-BROWN-72.md)), and Azura's spirit is
  drawn solid from the start instead of fading in and out
  ([AZURA-SPIRIT-NO-FADE-72](../../bugs/AZURA-SPIRIT-NO-FADE-72.md)); the fade's fix comes in the next snapshot.
