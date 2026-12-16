# AmiWind v0.0.74-dev7 (in development)

_Last updated with AmiWind v0.0.74-dev7 (15 December 2026)._

Development snapshot, 15 December 2026, in development. Running on CHIM Engine v0.2.2. Previous snapshot:
[v0.0.74-dev6](RELEASE-v0.0.74-dev6.md). Previous release: [v0.0.73: Enchant, Automate And Repair](RELEASE-v0.0.73.md).

The seventh development snapshot of v0.0.74. It carries a casting tracker that checks the spells, powers and scrolls of
the three masters by automated runs, the original's Divine and Almsivi Intervention, a Telekinesis that reaches by the
effect's magnitude, a Paralyze that holds every fighter, more of the debug automation (the orbit round an object for the
use key's focus, an aim at a load door's use box, and a scripted conversation that scrolls the topic list), security chances near 0 worked out in single precision as the original works
them out, and the main quest continued as automated runs past the rank of Blades Apprentice. Each change is tested and gated and listed below,
each with what is seen in play of it. Its emulator presets, `AmiWind-v0.0.74-dev7-FS-UAE.fs-uae` and
`AmiWind-v0.0.74-dev7-WinUAE.uae`, both start with 32 MB of Fast RAM, which the game needs.

Whether a change has been seen in play comes from the bug tracker's own records, the tries ledgers and the casting
tracker: a change with a recorded test session in the emulator says so, and every other change is not yet seen in
play; each change below says which it is.

## New since v0.0.74-dev6

- **A casting tracker for spells, powers and scrolls.** A catalog lists every spell (924), power (20) and scroll (134)
  of the three masters with its effects. Batch sessions of the game cast scrolls on the player and on the gym partner;
  each run reads what the game shows before, during and after a cast, and a tool turns the run's console log into one
  sealed row per try (`tests/magic/casts.json`). An effect table (`docs/magic-parity.json`, [the magic
  effects](../../MAGIC_EFFECTS.md)) takes its sightings from these rows, and pages per kind and school are generated
  from them ([the casting tracker](../../MAGIC_CASTING.md)). A script function's read of an effect, which shows the
  magnitude on the actor and not what the effect does, is never counted a pass; an effect meant for the other kind of
  actor, such as Command Creature on a person, passes only when the game drops it as the original does. A cast's own
  rule is judged too: a scroll is used up, a spell pays its cost. Seen in play: the sealed tries were run in the game on
  the v0.0.74-dev5 image at 32 MB Fast RAM, in 8 batches of scrolls (4 cast on the player, 4 on the gym partner). The tracker's pages
  state the result: of the 134 scrolls, 12 passed, 10 failed, 111 are not measurable yet and 1 is not tried; the 924
  spells and the 20 powers are not tried yet. In the effect table, 7 of 143 effects work, 77 are in the engine and not
  checked in play, 51 are partial and 8 are missing. A tool of the tests and its records; not a change of the game.
- **Divine and Almsivi Intervention send the player to the nearest shrine or temple by the original's rule.** The build
  reads the masters' Divine and Temple marker objects into a table of the image, with each marker's place, and for every
  interior cell the marker the original's door search reaches. Outdoors the engine finds the marker by the smallest
  square ring of exterior cells around the player's cell; indoors by that cell's entry in the table. The player travels
  as Mark and Recall do, with the summon look on arrival; on anyone else the effect does nothing, and while the game's
  scripts disable teleporting it is refused with the game's line. A spell, power, scroll, enchanted item and potion act
  alike, and `dbg mark spell` shows where each would lead from the player's place ([the magic
  effects](../../MAGIC_EFFECTS.md)). The native and tool tests check the search and the table. Made and tested, not seen
  in play yet.
- **Telekinesis reaches by the effect's magnitude.** While the effect lasts the use key's reach grows by its magnitude
  in feet, as the original does by kind: items, containers, plants in rooms, activators and ordinary doors can be used at
  range. A person or creature, or a load door that is neither locked nor trapped, met past its own reach takes the focus
  and nothing is shown or used there, the things behind it included; a locked or trapped load door used at range acts on
  its lock and trap but takes nobody through, and a trap sprung at range goes off at the door or container that holds
  it. A door used at range glows in the effect's colour for a second. The plants of the outdoor harvest keep their own
  reach for now. The native tests cover 10, 20 and 50 feet and an effect that ends mid-reach. Made and tested, not seen
  in play yet.
- **Paralyze holds every fighter.** A Paralyze above 0 on a person or creature in a fight holds it where it stands,
  as the original does: no chase, swing, shot, cast, block, dodge or flight, and its animation stops on its frame, so a
  swing or cast under way lands nothing until the effect ends and then goes on from that frame. The dead are never held,
  and the blows on a held fighter are judged as before. Before, only the player was held and a paralysed sparring
  partner kept swinging at the normal rate ([MAGIC-PARALYZE-DOES-NOT-HOLD-72](../../bugs/MAGIC-PARALYZE-DOES-NOT-HOLD-72.md)).
  A native combat test fails on the earlier rules. Seen in play: in the stats gym on the v0.0.74-dev6 image, a scroll
  of Sertise's Porphyry cast twice at the sparring partner held it each time, with no swing while held, and its swings
  began again as the effect ended. The register records the entry as fixed in source in v0.0.74-dev6 and confirmed in
  play on that image.
- **The automated use of objects goes round an object.** `dbg interact`, and `dbg goto ... auto`, now go round an
  object the way a player does when the use key's focus is not the object after its aim points: in rings round its
  middle within the use band, a stand every 30 degrees, reached by the player's own forward and strafe keys with the view
  held on it, and at each stand with the crosshair on nine positions over and round it, crouched by the sneak key where the
  object lies lower than the standing eye. Every try is a line of the console's output; where the focus is the object,
  the command holds the view and uses it, and the player's stance is put back at the end (180 seconds at most; the word
  `noorbit` leaves it out). The use key's focus looks from the eye the view is drawn from, lower while sneaking, so
  crouching moves the focus as well as the crosshair. The walk and the face measure the reach to the box where the line
  from the eye enters it, as `dbg tp id` does, and they wait while the player is knocked down, out or paralysed. The
  native tests run the orbit in small worlds of boxes ([the console commands](../../AMIWIND_CONSOLE_COMMANDS.md),
  [the development guide](../../FS-UAE-DEVELOPMENT.md)). Made and tested, not seen in play yet.
- **Automated walks and uses aim at a load door's use box.** `dbg goto` and `dbg interact` aimed at a load door's placed
  point, the middle of its model. Outside Andrano Ancestral Tomb the doorway holds the player 42 units from that point
  while the walk wanted 40, so the walk never reached the door that the use key takes from where the walk leaves the
  player. The commands now measure a load door by the box the use key tests for it, after the focus's own boxes and before
  the room and drawn shapes; a door switched off by its script, another map's door and an unknown reference have none
  ([INTERACT-AIMS-UNMEASURED-PLACED-POINT-74](../../bugs/INTERACT-AIMS-UNMEASURED-PLACED-POINT-74.md)). The scene test
  checks the box by reference. Made and tested, not seen in play yet.
- **A scripted conversation scrolls the topic list.** The topic list draws only the rows that fit above Goodbye, and a
  guided topic step of `dbg autodialogue` looked only among the rows drawn, so a topic below them ended as not found.
  A topic step whose row is not drawn now clicks the list's scroll bar as a player does, a line a click, and reads the rows
  again after each click; at the list's end it scrolls back up. Only a topic in no row of the whole list ends as not
  found, with the clicks it took. A list with no bar ends as before, and link and choice steps never scroll. The native
  test uses a list of 12 topics with 4 rows drawn and fails on the earlier rules ([the screen
  report](../../DEBUG_SCREEN_REPORT.md)). Made and tested, not seen in play yet.
- **Security chances near 0 are worked out in single precision, step by step.** The chances of picking a lock, disarming
  a trap with a probe and repairing are worked out as the original works them out, each step rounded to a single-precision
  value, in the engine and in the stats gym's reference. Near a chance of 0 that rounding decides whether a lock is too
  complex or rolled: Agility 30, Luck 40 and Security 6 with an apprentice's pick at a level 20 lock, rested, give exactly
  0. An emulator that runs the code compiled, without its strict float setting, kept the longer result (0.000000186 for
  that try), a roll that fails, so in a gym workout the first try was too complex and every later one with the same
  inputs failed, whichever copy of the pick was in the hand. Each step now goes through a store to memory, which rounds
  it everywhere, and the probe's chance multiplies by quality times the fatigue term in the original's order. The gym's
  log keeps the fatigue term and the chance to 9 decimals (5 showed a chance a float's step above 0, a roll, as 0), and the
  reference classes a try whose chance is within 0.001 of 0 by the rule's chance on its logged inputs; in an older log
  whose digits leave the term either side of 0 the try is counted undecided, so the gym's combined lock and trap workout
  no longer logs a failure where both are impossible ([the stats gym](../../STATS_GYM.md),
  [GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74](../../bugs/GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74.md)). The native
  and tool tests run the rules and the engine's pick path at, just below and just above 0, with a fresh and a used
  copy, built as usual and with extended precision as the compiled code runs it (the old rules fail there). Made and
  tested, not seen in play yet; the gym run that checks it comes with the v0.0.74-dev7 image.
- **The MWScript tracker measured on the v0.0.74-dev6 image.** Of the 1,074 scripts the original game uses, 1,066 run as
  scripts and 8 are AmiWind adaptations; none is in any other state. The 133 scripts the original never uses are listed
  apart, 1,207 script records in all, and all 7,411 dialogue result scripts run whole ([the MWScript
  features](../../MWSCRIPT_FEATURES.md)). A measurement, not a change of the game.
- **A living town resident is no longer taken for dead by the scripts.** The script functions that ask for the AI package
  of an actor, or for who stands on or touches something, and the residents' reset took an entity's health of 0 for death,
  and a resident's entity carries no health of its own. `GetCurrentAIPackage` therefore read -1 for every living
  resident, a script that asks for its package before it reads `GetAIPackageDone` never saw its travel end, and a quest
  waiting for Mehra Milo's walk at the back of the Library of Vivec never moved on, the journal staying at 10 although her
  walk had ended. The death test now reads the actor's record (its dead flag) and its body (a fight's dead body, one
  placed dead, an entity the engine killed), as the original's engine reads an actor's death state, never the health
  alone. The native test walks a resident whose entity has no health, checks that the package still reads Travel when
  each leg's end is seen, and reads it dead (-1) and living again (1). Fixed in source, not seen in play yet; the
  register entries for it are not on this line's register yet.
- **The console reads a named reference.** A position line on a named reference read 0 0 0, because the console's
  stand-in for the reference had no position, and the variable listing printed script 0 and no locals; both now read the
  reference itself, its own script and its locals, attached or kept while it is away, with the script's name beside the
  row. A test of the console checks both.
- **A bounded console trace of one actor.** `chim actors ambient trace REF [LINES] [RADIUS]` follows one actor for a quest
  step that waits on an actor's walk: before and after each of its thinks while its travel runs near the target, and at
  every change of its walk, its place in map units and in the original's, the distance in the plane less its half height,
  the arrival distance, its speed and step, the ground and how the next step moves, the greeting's pause and the player's
  distance; why a frame passed it by; and its script's runs, with what each query returned to the script, the locals it
  set and how the run ended. A line equal to the last is counted, not printed, and the line count bounds each part. It is
  a readout only: a native test runs a travel watch with the trace on, off and cut short and finds the same locals at
  every tick, and source checks keep the actor side from writing to the actor ([the script engine's
  bytecode](../../MWSCRIPT_BYTECODE.md), [the pathfinding page](../../NPC_PATHFINDING.md)). Made and tested, not seen in
  play yet.
- **The main quest continues as automated runs.** Rung 8 plays level 3 by two visits to the stats gym and two played
  level-ups, rests in Caius Cosades's bed and the level-up box answered with the pointer, then his orders about the
  informants in Vivec. The walk through Andrano Ancestral Tomb is its own entry: the road on foot, the two hinged doors
  on the tomb's path opened, the undead fought and the skull taken, with the weapon readied that the ancestor ghost does
  not resist. Rungs 9 to 14 are written as waypoint entries: Mehra Milo in the Library of Vivec, Huleeya, Addhiranirr,
  the report to Caius, Hassour Zainsubani and the Urshilaku orders. The quest verdict gains a level-up stage that is
  played, never an intervention, and its road stage takes a walk that must not be teleported and the creatures that must
  have been fought ([the macros](../../MACROS.md), [the main quest's page of tries](../../macros/quest-main.md)). Seen in
  play on the v0.0.74-dev5 image at 32 MB Fast RAM: rung 8 passed, both level-ups played, with its waypoint save kept.
  In the tomb both hinged doors were opened and the undead fought in play and the skull was taken, but the walk to the
  tomb's outside door did not reach it, so that run counts as failed (the load door aim above is for it). Rungs 9 to 14
  are written and not run yet. The quest verdict and the segments from the Vivec informants on named six Vivec rooms (the
  Library of Vivec, the Black Shalk Cornerclub, the Foreign Quarter Lower Waistworks, Jobasha's Rare Books, the St. Olms
  Waistworks and Underworks) by batch names the image does not ship, so a run stopped at its first map check in the right
  room. Every room's map now comes from the builder's own naming rule, by the room's cell name, and a new test holds
  every map a quest macro names to the names the build ships; it fails on the earlier files
  ([QUEST-LADDER-MAP-IDS-NOT-SHIPPED-74](../../bugs/QUEST-LADDER-MAP-IDS-NOT-SHIPPED-74.md)). Made and tested, not run in
  play yet. Mehra Milo's second greeting waits for her script to see her walk end, and a try there stopped with the journal at
  10, so rung 9 is not passed in play; the
  rung's segment now reads her walk at each try and starts the bounded trace above from her first greeting, so both
  trials of the rung carry it, and a probe entry watches her walk for 60 seconds with the player standing still. These
  are readouts and change nothing in the game; the resident fix above is for that stop.
- **The builder.** The build's start-up watch writes its final heartbeat after its thread's last write; before, a test of
  it could fail by timing on a busy machine ([TEST-BUILD-STALL-STARTUP-TIMING-67](../../bugs/TEST-BUILD-STALL-STARTUP-TIMING-67.md)).
  The register records the entry as fixed in source in v0.0.74-dev6.
- **The register.** The entries named above are in the [bug tracker](../../BUGS.md) with the state it holds on this line:
  - Fixed in source in v0.0.74-dev6: the Paralyze entry, also confirmed in play on that image, and the build start-up
    watch's entry.
  - Open, the change on this line made and tested and not seen in play yet: the debug commands' aim at a placed point
    ([INTERACT-AIMS-UNMEASURED-PLACED-POINT-74](../../bugs/INTERACT-AIMS-UNMEASURED-PLACED-POINT-74.md)), the quest's
    room names, and the gym's combined lock and trap workout.
  - Open and filed since the v0.0.74-dev6 notes: `dbg interact` measuring a hinged door in a room by the square round
    its hinge ([DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74](../../bugs/DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74.md)); `dbg goto`
    and `dbg interact` taking such a door for the map and their walk stopping at a shut or part-open door on its route
    ([DBG-GOTO-HINGED-DOOR-NAMED-MAP-74](../../bugs/DBG-GOTO-HINGED-DOOR-NAMED-MAP-74.md)); a scripted emulator session
    that writes a waypoint save ending without keeping it
    ([SESSION-WAYPOINT-SAVE-LOST-NO-SAVES-OUT-74](../../bugs/SESSION-WAYPOINT-SAVE-LOST-NO-SAVES-OUT-74.md)); the
    development session launcher running one scripted emulator session at a time although it has several slots
    ([EMU-SESSIONS-SERIAL-DESPITE-SLOTS-74](../../bugs/EMU-SESSIONS-SERIAL-DESPITE-SLOTS-74.md)); and a development build
    chain taking its own dry-run check's result for a finished build and skipping the build
    ([CHAIN-RESUME-TAKES-CHECK-AS-BUILD-74](../../bugs/CHAIN-RESUME-TAKES-CHECK-AS-BUILD-74.md)).
  - Seen in play on the v0.0.74-dev6 image, from the register: with the inspect view on, the stats gym's strike ring of
    10 blows with a steel longsword landed 2 hits and ended 10 of 10 blows, with no press taken as a pin
    ([GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74](../../bugs/GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74.md)); and a mudcrab
    partner that died twice was put back each time, the line going on to 10 of 10 blows
    ([GYM-RING-STRIKE-ENDS-AT-FIRST-KILL-74](../../bugs/GYM-RING-STRIKE-ENDS-AT-FIRST-KILL-74.md)).

### Work in progress

These are plans, not changes; none of them is in this snapshot.

- **The automated playthroughs in the game:** the main quest past rung 8 in play, and the seen-in-play sweep's remaining
  macros with a verdict each.
- **The casting tracker's** spells and powers, and the run of the scrolls that are not measurable yet.
- **The werewolf's view** and the checks in play of everything above and of the earlier changes that are made and tested
  and not yet seen in play, among them the dialogue window's colours.

The rest of the open plan follows the [roadmap](../../ROADMAP.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklists of [v0.0.74-dev1](RELEASE-v0.0.74-dev1.md#in-game-checklist-for-this-snapshot),
[v0.0.74-dev2](RELEASE-v0.0.74-dev2.md#in-game-checklist-for-this-snapshot),
[v0.0.74-dev3](RELEASE-v0.0.74-dev3.md#in-game-checklist-for-this-snapshot),
[v0.0.74-dev4](RELEASE-v0.0.74-dev4.md#in-game-checklist-for-this-snapshot),
[v0.0.74-dev5](RELEASE-v0.0.74-dev5.md#in-game-checklist-for-this-snapshot) and
[v0.0.74-dev6](RELEASE-v0.0.74-dev6.md#in-game-checklist-for-this-snapshot) stand. Switch on the developer commands
first (`developer 1`). Each part below is made and tested and is not yet seen in play:

- **Paralyze.** A Paralyze scroll on the gym partner holds it where it stands, with no swing and no step, until the
  effect ends.
- **Intervention.** A scroll of Divine Intervention and one of Almsivi Intervention each send the player to the nearest
  shrine or temple.
- **Telekinesis.** With the effect on, an item is taken from beyond the normal reach.
- **The orbit.** `dbg interact` on the Dwemer puzzle box in Arkngthand reaches it.
- **Security chances.** The gym's combined lock and trap workout at a chance near 0 logs no failure where both are
  impossible.
- **Mehra Milo.** Her walk to the back of the Library of Vivec ends and her second greeting moves the journal on from
  10.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The Known list of [v0.0.74-dev6](RELEASE-v0.0.74-dev6.md#known-in-this-build), which carries those of
[v0.0.74-dev5](RELEASE-v0.0.74-dev5.md#known-in-this-build), [v0.0.74-dev4](RELEASE-v0.0.74-dev4.md#known-in-this-build),
[v0.0.74-dev3](RELEASE-v0.0.74-dev3.md#known-in-this-build), [v0.0.74-dev2](RELEASE-v0.0.74-dev2.md#known-in-this-build),
[v0.0.74-dev1](RELEASE-v0.0.74-dev1.md#known-in-this-build) and [v0.0.73](RELEASE-v0.0.73.md#known-in-this-build) whole,
stands, except for what this line changed: a person or creature under Paralyze is held in a fight, fixed in source in
v0.0.74-dev6 and seen in play on that image
([MAGIC-PARALYZE-DOES-NOT-HOLD-72](../../bugs/MAGIC-PARALYZE-DOES-NOT-HOLD-72.md)), the debug commands aim at a load
door by its use box, not seen in play yet
([INTERACT-AIMS-UNMEASURED-PLACED-POINT-74](../../bugs/INTERACT-AIMS-UNMEASURED-PLACED-POINT-74.md)), and the build's
start-up watch test no longer fails by timing, fixed in source in v0.0.74-dev6
([TEST-BUILD-STALL-STARTUP-TIMING-67](../../bugs/TEST-BUILD-STALL-STARTUP-TIMING-67.md)). New in this snapshot:

- **The casting tracker's results are mostly open.** Of the 134 scrolls, 10 failed their try and 111 are not measurable
  yet, because the effect has no reader yet or only landed and ended; the spells and powers are not tried. The effect
  table's partial and missing rows name each gap.
- **The walk to Andrano Ancestral Tomb's outside door did not reach it in play** on the v0.0.74-dev5 image, so the
  tomb walk's run counts as failed; the aim at the door's use box on this line is for it and is not seen in play yet.
- **The automated walks and uses at a hinged door in a room are open:** `dbg interact` measures such a door by the
  square round its hinge, so beside the doorway it neither walks in front of the door nor aims at it, and `dbg goto` and
  `dbg interact` take such a door for the map and stop at a shut or part-open one on their route
  ([DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74](../../bugs/DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74.md),
  [DBG-GOTO-HINGED-DOOR-NAMED-MAP-74](../../bugs/DBG-GOTO-HINGED-DOOR-NAMED-MAP-74.md)).
- **A scripted emulator session that writes a waypoint save can end without keeping it,** the session launcher runs
  one scripted session at a time although it has several slots, and a development build chain can take its dry-run
  check for a finished build
  ([SESSION-WAYPOINT-SAVE-LOST-NO-SAVES-OUT-74](../../bugs/SESSION-WAYPOINT-SAVE-LOST-NO-SAVES-OUT-74.md),
  [EMU-SESSIONS-SERIAL-DESPITE-SLOTS-74](../../bugs/EMU-SESSIONS-SERIAL-DESPITE-SLOTS-74.md),
  [CHAIN-RESUME-TAKES-CHECK-AS-BUILD-74](../../bugs/CHAIN-RESUME-TAKES-CHECK-AS-BUILD-74.md)); all three belong to
  the test tooling, not to the game.

Still open, among others, from the earlier lists:

- **On a Raspberry Pi 4B the frame rate drops on the prison ship's decks, on the Seyda Neen docks and in the towns,**
  more than in v0.0.72; the stairway, the census office and the wilderness stay fast
  ([PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73](../../bugs/PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73.md)).
- **Townspeople sometimes run instead of walking on their daily rounds,** and walkers can gather around one person for a
  while before they pass
  ([PLAYER-WALK-PLAYS-RUN-GROUP-69](../../bugs/PLAYER-WALK-PLAYS-RUN-GROUP-69.md),
  [SEYDA-GUARDS-BUNCH-AROUND-RESIDENT-73](../../bugs/SEYDA-GUARDS-BUNCH-AROUND-RESIDENT-73.md)).
- **The character and creature models are today's and do not pass the model shape check; they ship as an exception, by
  the maintainer's decision**
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md),
  [MESH-REDUCTION-SEAMS-62](../../bugs/MESH-REDUCTION-SEAMS-62.md),
  [ACTOR-MODELS-WORSE-THAN-V067-72](../../bugs/ACTOR-MODELS-WORSE-THAN-V067-72.md)).
- Every other open entry, among them the Dwemer puzzle box that the use key cannot focus from the spot the debug
  teleport stood at
  ([ARK-PUZZLE-BOX-NO-FOCUS-74](../../bugs/ARK-PUZZLE-BOX-NO-FOCUS-74.md)), the debug screen report that does not list the
  death box ([DBG-SCREEN-NO-DEATH-BOX-74](../../bugs/DBG-SCREEN-NO-DEATH-BOX-74.md)), the werewolf form's view and death
  shape, the dialogue window's colours, the sounds that do not play yet, enchanting and repair, the builder and its tools
  and those carried from v0.0.72, is in the Known list of [v0.0.74-dev6](RELEASE-v0.0.74-dev6.md#known-in-this-build) and
  in the [bug tracker](../../BUGS.md).
