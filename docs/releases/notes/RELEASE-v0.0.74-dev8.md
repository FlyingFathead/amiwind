# AmiWind v0.0.74-dev8 (in development)

_Last updated with AmiWind v0.0.74-dev8 (16 December 2026)._

Development snapshot, 16 December 2026, in development. Running on CHIM Engine v0.2.2. Previous snapshot:
[v0.0.74-dev7](RELEASE-v0.0.74-dev7.md). Previous release: [v0.0.73: Enchant, Automate And Repair](RELEASE-v0.0.73.md).

The eighth development snapshot of v0.0.74. It makes a fight start from a character's real health and keep every blow,
so a hurt resident is no longer healed by the next fight, names what ended each rest and logs message boxes, dialogue
openings and attacks, gives every spell of the three masters its row in the spell table, makes the automated fight ask
the blow's own target rule before a swing, lets the use key talk again at once after a conversation window, carries
companions and followers through doors by the original's follow rules, keeps a script's wander round the place where its
actor stands and lets an ended follow read as itself to the scripts, ends the main quest's door legs by their scene,
puts the main quest's chart in a table and walks more of the Vivec informants' roads door by door, and holds the
casting tracker's results for the 52 batches of the v0.0.74-dev6 image. Each change is tested and gated and listed below,
each with what is seen in play of it. Its emulator presets, `AmiWind-v0.0.74-dev8-FS-UAE.fs-uae` and
`AmiWind-v0.0.74-dev8-WinUAE.uae`, both start with 32 MB of Fast RAM, which the game needs.

Whether a change has been seen in play comes from the bug tracker's own records, the tries ledgers and the casting
tracker: a change with a recorded test session in the emulator says so, and every other change is not yet seen in
play; each change below says which it is.

## New since v0.0.74-dev7

- **A fight starts from a character's real health and keeps every blow.** A fight works on a copy of an actor's values,
  the fight sheet, and the actor's record is the one store. Before, most fight starts (the player's blow, a shot, a
  harmful spell, being seen by a hostile, a resumed fight) filled the sheet from the actor's table values, so a hurt
  resident fought at full health and the fight's first frame wrote that health over the record
  ([FIGHT-START-HEALS-HURT-RESIDENT-74](../../bugs/FIGHT-START-HEALS-HURT-RESIDENT-74.md)). The sheet reached the record
  only in a frame's copy that ran while someone fought the player, so a fight between two characters never reached either
  record ([ACTOR-VS-ACTOR-DAMAGE-LOST-74](../../bugs/ACTOR-VS-ACTOR-DAMAGE-LOST-74.md)), and a blow landed in the frame
  a fight ended was lost
  ([FIGHT-RELEASE-LOSES-LAST-BLOW-74](../../bugs/FIGHT-RELEASE-LOSES-LAST-BLOW-74.md)). Now every fight start loads the
  sheet from the record (a record marked dead starts no fight), every fight's end, death, place change and save stores it
  back, and a script's read of a fighter reads the sheet and writes nothing. A dead character is no longer read as alive
  once its fight has ended, and a place no longer records every character in it as hurt when nothing happened to them
  ([DEAD-BODY-NO-SLOT-READS-ALIVE-74](../../bugs/DEAD-BODY-NO-SLOT-READS-ALIVE-74.md),
  [EVERY-RESIDENT-SAVED-AS-HURT-74](../../bugs/EVERY-RESIDENT-SAVED-AS-HURT-74.md)). Native tests also run the package
  query of a living resident through the script host's own code, the case of
  [NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74](../../bugs/NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74.md). `dbg actorstate`
  shows an actor's record, fight slot and sheet and what the one reading answers, and `dbg actorstate trace on` prints a
  line for each load and store of a fight sheet with its reason; it writes nothing, and off it costs one pointer test per
  load and store ([the actor state](../../ACTOR_STATE.md), [the console commands](../../AMIWIND_CONSOLE_COMMANDS.md)). A
  ledger lists every state and transition of an actor's health, magicka, fatigue and death, each with a native status and
  an in-play status, and a check refuses a row whose test is not found or whose pass in play has no run
  ([the actor health ledger](../../ACTOR_HEALTH.md)): 45 rows, 35 native passes, 4 by design and 6 to be shown in the game
  only. Nine automated entries are written for those rows on residents of Seyda Neen. The native tests run the engine's
  own code and fail on the earlier rules. Made and tested, not seen in play yet; the register holds the entries above
  open.
- **Every rest and wait names what ended it, and `dbg events` logs boxes, dialogue and attacks.** A rest or wait ends
  with one console line naming its one cause: the script that called `WakeUpPC`, the wilderness roll with its sleep list
  and creature, a window closed by other code, the level-up box, a full rest or wait, or the game left during the hours;
  the actors a script placed during the hours and the player's place are on the same line. `dbg events` has three new
  kinds with the player's place on their lines: every message box when it opens (who raised it, its text and buttons)
  and the button pressed, every dialogue window (who opened it, the speaker, the greeting and each topic and choice
  taken), and every fight started against the player with its cause. Off, each kind costs one pointer test. The quest
  ladder lists them per stage, the playthrough report has a column for them and a try of the tries ledger keeps them; the
  quest runs turn them on, and a session entry rests in Caius Cosades's bed from the waypoint save with the kinds on
  ([the resting page](../../RESTING.md), [the console commands](../../AMIWIND_CONSOLE_COMMANDS.md)). Made and tested, not
  seen in play yet.
- **Every spell of the three masters has its row in the spell table.** The actor table's spell rows were written only for
  the spells a character, a race, a script, the starting rule, a trap or a birthsign names: 779 of the three masters'
  1,065 spells. The other 286, the shrine and skill blessings among them, had no row, so `AddSpell`, `dbg give spell`, a
  cast and a saved game could not name them
  ([SPELLS-NOT-NAMED-LEFT-OUT-OF-BUILD-74](../../bugs/SPELLS-NOT-NAMED-LEFT-OUT-OF-BUILD-74.md)). They now follow the
  named rows in the masters' record order; the named rows keep their numbers, so a saved game made before loads the same
  spells. Measured on the three masters: 22,016 bytes more on disk and nothing more resident. A test builds the rows,
  gives such a spell through the command's own code and loads a saved game written with and without them. Made and
  tested, not seen in play yet.
- **The automated fight asks the blow's own target rule before a swing.** `dbg npcattack` and `dbg fightallhostiles`
  started a swing once the crosshair held the target, while the blow takes its actor by the hit mode's rule, so a
  companion standing nearer in the crosshair's column could take a blow meant for the enemy beside it
  ([FIGHTALL-SWINGS-THROUGH-ALLY-74](../../bugs/FIGHTALL-SWINGS-THROUGH-ALLY-74.md)). One pick now serves the swing's hit
  and the fight's question; when it takes another actor or no one, the fight does not swing and sidesteps for a clear
  line, and a line that stays blocked ends after ten seconds of real time, however long the frames are, with one
  sidestep way and the place of the fighters in the debug log
  ([FIGHTALL-ALLY-IN-LINE-STALL-74](../../bugs/FIGHTALL-ALLY-IN-LINE-STALL-74.md), fixed in source in v0.0.74-dev8). A
  fighter's cast now says its outcome, and a spell landing on the player names each effect (landed with magnitude and
  duration, absorbed or resisted) and counts the health a damage effect takes in the fight's "taken". Made and tested; the
  Huleeya road's run on the v0.0.74-dev7 image (below) is where the fight stood in front of one thug with an ally in the
  line and never swung, and this change is not seen in play yet.
- **The use key talks again at once after a conversation window.** A conversation set the use key's 4-second wait, so
  using the same person again within 4 seconds of the window opening did nothing and printed nothing
  ([TALK-USE-LOCKOUT-4S-SILENT-74](../../bugs/TALK-USE-LOCKOUT-4S-SILENT-74.md), fixed in source in v0.0.74-dev8;
  [TALK-IGNORED-4S-AFTER-WINDOW-74](../../bugs/TALK-IGNORED-4S-AFTER-WINDOW-74.md)). The wait now belongs to the
  speaker of a spoken hello or a subtitle greeting and is read after the use key has found its target, so another
  person's window opens at once after a hello and the same person talks again at once after Goodbye; a window refuses a
  second open while it is up. A native test runs the compiled use key on stand-in functions. Not seen in play yet.
- **Companions and followers go through doors by the original's follow rules.** Who goes through a load door, a travel
  or a region map's load with the player is one rule now: a follower is kept within 800 of the original's units in three
  dimensions, one fighting another actor comes along and its fight stays behind, one fighting the player stays and its
  fight ends, and a dead one stays
  ([FOLLOW-CROSSING-ANY-FIGHT-SKIPPED-74](../../bugs/FOLLOW-CROSSING-ANY-FIGHT-SKIPPED-74.md)). A guard pursuing for an
  arrest and an escort go through no door, and a follower whose script local `stayoutside` is 1 stays when it stands in
  an exterior and the destination is not one
  ([PURSUER-GOES-THROUGH-DOOR-74](../../bugs/PURSUER-GOES-THROUGH-DOOR-74.md)). Every actor that follows prints one
  console line per crossing with its choice and the reason, and the script host prints a line when a follower is
  carried, when it arrives and for every loss on the way. Made and tested, not seen in play yet.
- **An ended follow reads as itself to the scripts, and a follow waits for a target that is not here.** When a follow or
  an escort ended, `GetCurrentAIPackage` read 1 with `GetAIPackageDone` 1, so a script that asks for the end inside
  `GetCurrentAIPackage == 3` never saw its follow end and the companion stood still: fourteen scripts of the base game
  ask it that way
  ([FOLLOW-DONE-READS-AS-TRAVEL-74](../../bugs/FOLLOW-DONE-READS-AS-TRAVEL-74.md)). The slot keeps the kind of the package
  that ended, and the saved packages keep it (version 3 of the block; older blocks still load). A follow whose target is
  freed or disabled waits where it stands and its duration does not run. The tests run the fourteen endings through
  the real script interpreter and, on the earlier code, the first case of each fails. Made and tested, not seen in play
  yet.
- **A script's wander is centred where its actor stands.** A wander a script starts took its centre at the actor's spawn,
  so an actor that a follow, an escort or a travel had taken elsewhere walked back toward its spawn when its script gave
  it a wander ([AIWANDER-CENTRE-AT-SPAWN-NOT-HERE-74](../../bugs/AIWANDER-CENTRE-AT-SPAWN-NOT-HERE-74.md)). The centre is
  now the actor's place when the wander starts, a repeating wander runs its own duration again, and the saved packages
  keep a script's wander with its centre (version 4 of the block; versions 1 to 3 still load). A wander the record gives
  stays centred on the spawn. Thirteen follow endings of the base game give such a wander; the tests fail on the earlier
  rule for each. Made and tested, not seen in play yet.
- **The script routine bench.** A test tool compiles the scripts of the player's own masters at run time and runs each
  through the real script interpreter, script host and the actor AI, with the actor shaped as the engine makes it, and
  reports how far the routine gets: it runs, its package starts, the actor moves, arrives and its script sees the end.
  Nothing of the game is kept in the repository, and without the masters the game cases are skipped. When first run it
  found 39 of 103 scripts reaching their end and showed the ended follow's reading above. A follower's two ways to one reward are
  run in the same way, as a test of the interpreter, and show one reward in the usual order. A tool of the tests; not a
  change of the game.
- **A door use survives a long frame.** The automated use's watch for what a use changed counted the clock, so one long
  frame (a script tick of several seconds) spent its four seconds before a door's load had started, the run said nothing
  happened while the door took the player through, and a quest macro used the door again from the other side
  ([INTERACT-DOOR-WINDOW-LONG-FRAME-74](../../bugs/INTERACT-DOOR-WINDOW-LONG-FRAME-74.md)). The watch counts each frame
  as at most a tenth of a second, and the quest macros' door legs end by their scene, waiting a second and the load after
  each use. Made and tested, not seen in play yet.
- **The main quest's chart and the walked roads.** Every quest of the main quest's chart is a row of the quest ladder:
  its journals with their indexes (104 journals, 366 indexes), its order, and the runs that cover it, and the main quest's
  page shows each row's status from the library and the tries ledger ([the macros](../../MACROS.md), [the main quest's
  page of tries](../../macros/quest-main.md)). The third dream is a waypoint entry with a rest stage judged by the rest's
  own report, and the roads to the Vivec informants are walked door by door instead of by declared teleports: the road to
  the St. Olms Underworks in six legs, the road to Huleeya in five, the road to Addhiranirr in six, up to Duvianus
  Platorius in three and back down in three. Seen in play on the v0.0.74-dev7 image at 32 MB Fast RAM: the third dream's
  entry passed (rungs 0 to 9, 63 of 63 steps; the first rest was woken after 5 of 8 hours with the dream's box and the
  journal at A1_Dreams 10, the second passed 8 of 8 hours with no wake), and its walked road passed with six legs each
  reaching its door by the path grid, none teleported. The road to Huleeya reached Huleeya, held both talks and took the
  travel answer, then failed in the thugs' fight, where the player died after 82 seconds with an ally in the line of the
  controller's blow; the fight change above is for it. The roads to Addhiranirr and Duvianus are written and not run in
  play yet.
- **The casting tracker's ledger holds the 52 batches of the v0.0.74-dev6 image.** The sealed rows, 1,262 tries, were
  run in the game at 32 MB Fast RAM on that image. The tracker's pages state the result: of the 924 spells, 49 passed,
  263 failed, 611 are not measurable yet and 1 is not tried; of the 134 scrolls, 12 passed, 10 failed and 112 are not
  measurable yet; of the 20 powers, 2 passed, 2 failed and 16 are not measurable yet. In the effect table, 4 of 143
  effects work, 63 are in the engine and not checked in play, 68 are partial and 8 are missing ([the casting
  tracker](../../MAGIC_CASTING.md), [the magic effects](../../MAGIC_EFFECTS.md)). A tool of the tests and its records; not
  a change of the game.
- **The MWScript tracker measured on the v0.0.74-dev7 image.** Of the 1,074 scripts the original game uses, 1,066 run as
  scripts and 8 are AmiWind adaptations; none is in any other state ([the MWScript
  features](../../MWSCRIPT_FEATURES.md)). A measurement, not a change of the game.
- **The register.** The entries named above are in the [bug tracker](../../BUGS.md) with the state it holds on this
  line: the two fixed in source in v0.0.74-dev8 are the use key's wait after a conversation window and the automated
  fight's stall with an ally in its line, and the others named above are open, the change made and tested and not seen
  in play yet.

### Work in progress

These are plans, not changes; none of them is in this snapshot.

- **The automated playthroughs in the game:** the main quest past the rungs walked in play, and the seen-in-play sweep's
  remaining macros with a verdict each.
- **The casting tracker's** spell batches again on this image, and the effects that have no reader yet.
- **The checks in play** of everything above and of the earlier changes that are made and tested and not yet seen in
  play, among them the werewolf's view and the dialogue window's colours.

The rest of the open plan follows the [roadmap](../../ROADMAP.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklists of [v0.0.74-dev1](RELEASE-v0.0.74-dev1.md#in-game-checklist-for-this-snapshot),
[v0.0.74-dev2](RELEASE-v0.0.74-dev2.md#in-game-checklist-for-this-snapshot),
[v0.0.74-dev3](RELEASE-v0.0.74-dev3.md#in-game-checklist-for-this-snapshot),
[v0.0.74-dev4](RELEASE-v0.0.74-dev4.md#in-game-checklist-for-this-snapshot),
[v0.0.74-dev5](RELEASE-v0.0.74-dev5.md#in-game-checklist-for-this-snapshot),
[v0.0.74-dev6](RELEASE-v0.0.74-dev6.md#in-game-checklist-for-this-snapshot) and
[v0.0.74-dev7](RELEASE-v0.0.74-dev7.md#in-game-checklist-for-this-snapshot) stand. Switch on the developer commands
first (`developer 1`). Each part below is made and tested and is not yet seen in play:

- **A hurt resident.** Hurt a resident of Seyda Neen with a blow, leave and come back: it fights from the health it
  had, and `dbg actorstate` on it shows the same record and sheet.
- **Rests.** A rest or wait ends with one console line naming what ended it; `dbg events box` shows a message box when it
  opens.
- **Spells.** `dbg give spell` of a shrine or skill blessing gives it, and a cast of it works.
- **The automated fight.** `dbg npcattack` on an enemy with a companion in the line does not swing through the companion.
- **Talking.** Use a person, say Goodbye and use the person again at once: the window opens.
- **Followers.** A companion within reach goes through a load door with the player; a guard in pursuit does not.
- **Wander.** A companion whose script gives it a wander after a follow wanders where the follow ended.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The Known list of [v0.0.74-dev7](RELEASE-v0.0.74-dev7.md#known-in-this-build), which carries those of
[v0.0.74-dev6](RELEASE-v0.0.74-dev6.md#known-in-this-build),
[v0.0.74-dev5](RELEASE-v0.0.74-dev5.md#known-in-this-build), [v0.0.74-dev4](RELEASE-v0.0.74-dev4.md#known-in-this-build),
[v0.0.74-dev3](RELEASE-v0.0.74-dev3.md#known-in-this-build), [v0.0.74-dev2](RELEASE-v0.0.74-dev2.md#known-in-this-build),
[v0.0.74-dev1](RELEASE-v0.0.74-dev1.md#known-in-this-build) and [v0.0.73](RELEASE-v0.0.73.md#known-in-this-build) whole,
stands, except for what this line changed: a character told by its script to wander, an ended follow's reading, a hurt
resident's fight and a use key's wait after a conversation window are changed in source and not seen in play yet, and the
use key's wait and the automated fight's stall are recorded as fixed in source in v0.0.74-dev8. New in this snapshot:

- **The casting tracker's results are mostly open.** Of the 924 spells, 263 failed their try and 611 are not measurable
  yet; of the 134 scrolls, 10 failed and 112 are not measurable yet. The effect table's partial and missing rows name each
  gap.
- **The road to Huleeya failed in the thugs' fight in play** on the v0.0.74-dev7 image, and the roads to Addhiranirr and
  Duvianus are not run in play yet; the changes above are for the fight and are not seen in play.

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
- Every other open entry, among them the automated walks and uses at a hinged door in a room
  ([DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74](../../bugs/DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74.md),
  [DBG-GOTO-HINGED-DOOR-NAMED-MAP-74](../../bugs/DBG-GOTO-HINGED-DOOR-NAMED-MAP-74.md)), the Dwemer puzzle box that the
  use key cannot focus from the spot the debug teleport stood at
  ([ARK-PUZZLE-BOX-NO-FOCUS-74](../../bugs/ARK-PUZZLE-BOX-NO-FOCUS-74.md)), the test tooling's entries named in the
  [v0.0.74-dev7 notes](RELEASE-v0.0.74-dev7.md#known-in-this-build), the werewolf form's view and death shape, the dialogue
  window's colours, the sounds that do not play yet, enchanting and repair, the builder and its tools and those carried
  from v0.0.72, is in the Known list of [v0.0.74-dev7](RELEASE-v0.0.74-dev7.md#known-in-this-build) and in the [bug
  tracker](../../BUGS.md).
