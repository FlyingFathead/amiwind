# AmiWind v0.0.72-dev6 (in development)

_Last updated with AmiWind v0.0.72-dev6 (5 December 2026)._

Development snapshot, 5 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.71: The Wolf Is Loose](RELEASE-v0.0.71.md); previous snapshot: [v0.0.72-dev5](RELEASE-v0.0.72-dev5.md).

The sixth snapshot of v0.0.72 (title to come). It carries the player's jump, air movement, fall and Levitate by the
original's rules, the Heart chamber's dark red colours kept instead of turning brown, a debug command that starts a fully
equipped character at the end of the main quest, a builder check that stops a build when the cliff racer's model differs
from its reference page, and the feature list and roadmap showing four systems as partial with what is missing. Its
emulator presets, `AmiWind-v0.0.72-dev6-FS-UAE.fs-uae` and `AmiWind-v0.0.72-dev6-WinUAE.uae`, both start with 32 MB of
Fast RAM, which the game needs. Each change below is fixed in the source and covered by tests and the gates of its
commits; none of it has been seen in a played game on this snapshot's image yet (the jump, the red chamber and the debug
start were not seen in the emulator before this snapshot), and the checklist lists what to look at.

## New since v0.0.72-dev5

### Movement

- **The player's jump, air movement, fall and Levitate follow the original's rules.** The jump's speed is computed from
  the player's live Acrobatics, load, fatigue and Jump effect (about 307.6 of the original's units a second at Acrobatics
  35, and 7753.7 under the Scroll of Icarian Flight); a jump made while moving goes 0.707 up and 0.707 along the move and
  keeps that speed through the air; in the air the move keys act at the original's jump-move base plus its multiplier
  times Acrobatics over 100; the player falls by the original's gravity (627.2) in steps of 1/60 second, held at the
  maximum fall speed; Levitate flies along the view at the fly speed without gravity; and the DisableLevitation setting
  takes a Levitate effect off with the original's message. The rules are those of OpenMW 0.53 (its character, movement
  and spell-effect code), written independently. `aw_jump_rules 1` is the default; `aw_jump_rules 0` keeps the earlier
  fixed jump, Quake's gravity and air control. The air movement is reset by New Game. People, creatures and dropped
  items still fall by Quake's gravity. The engine's frame is driven by a test on a synthetic floor, which fails on the
  earlier method ([player movement](../../PLAYER_MOVEMENT.md); [physics](../../PHYSICS.md)).

### The end of the main quest (in source, not yet seen in play)

- **Dead bodies fall.** A body laid down by a death now falls to the ground by the rule of the fall instead of hanging
  where it died (DEAD-BODY-FALLS-72).
- **A script's Rotate turns a placed item.** The Ring of Azura, a loose item drawn in the world, now spins as its script
  asks ([MWSCRIPT-ROTATE-PLACED-ITEM-72](../../bugs/MWSCRIPT-ROTATE-PLACED-ITEM-72.md)).
- **A script's 3D sound plays on a named object that has no entity of its own**
  ([MWSCRIPT-SOUND-NO-ENTITY-72](../../bugs/MWSCRIPT-SOUND-NO-ENTITY-72.md)). The scripted session of the whole end of
  the main quest, `tests/sessions/endgame_full.txt`, has been rewritten for these steps.
- **Akulakhan and the rope bridge are cut into parts for the collapse.** Their Death1 plays from a track file for each
  room (`aw_trackplay`), with the sounds endboom1 to endboom4 and ropebridge. The moving parts are nonsolid, the bridge
  collides with its own faces and turns, and the chamber has more headroom at 32 MB. The collapse has not been seen in
  play: [ENDGAME-CHAMBER-COLLAPSE-63](../../bugs/ENDGAME-CHAMBER-COLLAPSE-63.md) is still unresolved.
- **The Heart of Lorkhan's death and the death sparkles are not in this snapshot.** The faster table that kept the
  Heart's death spin turning the right way made its idle 102 frames long, over the 64 a group can take, so the build
  could not bake the Heart; that change was taken out again (HEART-TABLE-RATE-IDLE-OVER-LAYOUT-72). The Heart and the
  first form's sparkles are as in v0.0.72-dev5.

### Colours

- **Akulakhan's Chamber keeps its dark red.** The scene palette had no dark red, so the chamber's fog colour drew a dark
  brown, and the red placement tint took the colour map's brown on its dim rows, where most of the chamber's placements
  are drawn. The palette gains a red ramp of 16 dark to mid reds, written after the ice ramp by the same rule over 16
  little-used warm entries that the engine never draws by number, and the red tint keeps at least `aw_red_tint_floor`
  percent of its hue on every light row (default 70; 0 is the plain table). Measured against the original's lit colour in
  the 207 rooms with red-tinted placements, the mean error went from 13.83 before to 11.16 with the ramp and the floor;
  in the chamber the fog now draws (47 3 3). The floor is a little worse than the ramp alone in 54 of those rooms, by at
  most 1.62
  ([HEART-CHAMBER-COLOURS-TURN-BROWN-72](../../bugs/HEART-CHAMBER-COLOURS-TURN-BROWN-72.md);
  [the interior store](../../chim/INTERIOR_STORE.md);
  [the build profile](../../BUILD_PROFILE.md)).

### The debug commands

- **`dbg aw nerevarine` starts a level 30 character at the door of Dagoth Ur's first chamber.** It resets as New Game
  does, makes Hors (the start after the census office), sets every attribute and skill to 100 at level 30, and runs a
  script the builder writes from the game's own records (the Moon-and-Star's speech block, the dialogue results of the
  tribes, the Houses and Vivec, the gifts), each statement checked against the records, so the main quest stands done up
  to its last step. The gear goes on as the inventory window puts it on, Wraithguard first. The player stands at the
  arrival of the Facility Cavern's exit door in the Lower Facility, turned to face the door into the first chamber.
  A scripted session walks into the chamber
  ([the console commands](../../AMIWIND_CONSOLE_COMMANDS.md); [the game recorder](../../GAME_RECORDER.md)).

### Builder changes

- **A build stops when the cliff racer's model is not whole.** An early check of the builder measures every model file of
  the cliff racer's mesh in the actor library against the numbers of its look book page: 965 triangles on 667 vertices,
  no open edge, one piece, and the whole surface within 0.5 units of the source both ways. It also poses the model in
  every frame its animation table holds, with the engine's own arithmetic: the 244 joins of the source (two vertices at
  one point, where parts meet) must stay on one point in every pose, and on a skeletal model the two copies must hang on
  the same bones and weights. On the v0.0.72-dev5 actor library the racer keeps all 244 joins closed in the 285 frames of
  its table; a copy with one copy of one join moved to the next bone keeps its rest frame byte for byte and is stopped.
  A model that fails stops the build; there is no warning mode. The check covers the cliff racer only
  ([LOOKBOOK-CLIFF-RACER-NOT-ENFORCED-72](../../bugs/LOOKBOOK-CLIFF-RACER-NOT-ENFORCED-72.md);
  [CREATURE-RACER-MESH-SPIKE-58](../../bugs/CREATURE-RACER-MESH-SPIKE-58.md)).
- This version's emulator presets and the Toolkit's own version line follow the version.

### Documentation

- **The feature list and the roadmap show four more systems as partial.** The exterior world, movement, day and night
  (with the sky), and music were marked as playing as the original while the register still held open faults on them
  (32, 33, 19 and 4); each fault was checked and stays open, and each row now says what is still wrong. The count is 11
  features playing as the original and 66 partial.
- **The feature tree follows parts of a feature on their own.** The main quest's ending and its five steps (the first
  meeting with Dagoth Ur, the fight in the chamber of the Heart, the Heart of Lorkhan, the collapse and Azura's farewell)
  are the first parts; a part's state is rolled up from the work items and register entries linked to it, and the check
  refuses a feature that plays as the original while an open entry is linked to it or to one of its parts. Eight
  entries are pinned to the tooling or the builder ([the roadmap](../../ROADMAP.md);
  [the game features](../../GAME_FEATURES.md)).
- **The bug register is brought up to date** with the entries and sightings of 5 December. Among the new entries: the
  end of the main quest as the register now records it (the Ring of Azura not in the world,
  [AZURA-RING-NOT-IN-WORLD-72](../../bugs/AZURA-RING-NOT-IN-WORLD-72.md); the death sparkles of Dagoth Ur's first form not
  played, [FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72](../../bugs/FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72.md); a script's
  Rotate on a loose item doing nothing,
  [MWSCRIPT-ROTATE-PLACED-ITEM-72](../../bugs/MWSCRIPT-ROTATE-PLACED-ITEM-72.md)), and the findings on the actor model
  checks ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md),
  [SEAM-STOP-ACCEPTS-THINNED-LIMB-72](../../bugs/SEAM-STOP-ACCEPTS-THINNED-LIMB-72.md),
  [REDUCE-FALLBACK-UNLOCKS-SEAMS-72](../../bugs/REDUCE-FALLBACK-UNLOCKS-SEAMS-72.md),
  [SKEL-DROPPED-BONES-MOVE-SHAPE-72](../../bugs/SKEL-DROPPED-BONES-MOVE-SHAPE-72.md)). These entries record faults that
  are open; none of them is fixed in this snapshot.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.72-dev5](RELEASE-v0.0.72-dev5.md#in-game-checklist-for-this-snapshot) and the checklists it names
stand. Switch on the developer commands first (`developer 1`). Nothing in this list has been seen in play on this
snapshot's image; the jump, the red chamber and the debug start were not seen in the emulator before this snapshot:

- **The jump.** In a town, jump standing and while running: the jump rises and carries on along the move; in the air the
  move keys steer a little; the fall ends at the ground and a long fall hurts. Look at the jump with a high and a low
  Acrobatics (`dbg aw nerevarine` gives 100). Report a jump that is far too high or too short. Run `aw_jump_rules 0` for
  the earlier jump to compare.
- **Levitate and the scroll.** Read the Scroll of Icarian Flight and jump: the leap is very long. Cast Levitate: the player
  flies along the view and does not fall. The sea between the islands is built; the long jump over it is not checked in
  play.
- **The red chamber.** In Akulakhan's Chamber, look at the walls and the floor near and far, with and without a torch:
  they keep their dark red and do not turn brown. `aw_red_tint_floor 0` shows the plain table for a comparison.
  Look at a few other red-lit rooms (Vivec's Arena Storage is the one where the floor is slightly worse).
- **The debug start.** Run `dbg aw nerevarine`: the player stands in the Lower Facility
  facing the door into the first chamber, in the gear that goes with the character, at level 30; the door leads on.
  Report what is missing from the gear or the journal.
- **The end of the main quest.** Kill Dagoth Ur's first form: a body falls to the ground. The Heart of Lorkhan is as in
  v0.0.72-dev5. The Ring of Azura spins where it lies. Look at the collapse: Akulakhan
  and the bridge break apart with the booms and the bridge sound. `dbg aw nerevarine` is the quick way there.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The [Known list of v0.0.72-dev5](RELEASE-v0.0.72-dev5.md#known-in-this-build) and the lists it names stand, except what
is fixed above. Still open from them, among others:

- **The creature and NPC models are the same as in v0.0.72-dev5, built with the same settings, and their outer
  measurements are not enforced in this snapshot.** The check of a reduced model's outer measurements against the
  original fails most reduced models, and that work is open. The only model the builder stops on is the cliff racer's.
  The actor model entries named above are in the register.
- **Only the player gets the original's jump and fall.** People, creatures and dropped items still fall at the earlier
  speed ([PHYSICS-GRAVITY-SCALE-36](../../bugs/PHYSICS-GRAVITY-SCALE-36.md)).
- **The collapse of the Heart chamber is unresolved.** The parts of the end of the main quest above are in source and
  were not seen in play; the register's entries on the Ring of Azura and the death sparkles are described as found, and
  stay open until seen.
- **Four systems are marked partial** in the roadmap: the exterior world, movement, day and night, and music.
- **Mournhold's districts give no light from their lamps, lanterns and light sources**
  ([DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72](../../bugs/DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72.md)).
- Every other open entry is in the [bug tracker](../../BUGS.md).
