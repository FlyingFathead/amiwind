# AmiWind v0.0.75-dev3 (in development)

_Last updated with AmiWind v0.0.75-dev3 (18 December 2026)._

Development snapshot, 18 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.74: In Good Company](RELEASE-v0.0.74.md). Previous snapshot: [v0.0.75-dev2](RELEASE-v0.0.75-dev2.md).

The third development snapshot of v0.0.75. It brings trading closer to the original (travel fares, a merchant's limited
gold, haggling, stolen goods and bribes), makes the silt striders of Seyda Neen and Balmora offer their own destinations,
ends the player's Invisibility on every act that ends it in the original, makes the maximum magicka and fatigue follow
changed attributes, draws Levitate's rings under the feet and mends a slowdown in rooms whose people no longer fit the
model cache twice. It also carries debug commands for a script to start a new game, to save and load, and the automated
playthroughs of the main quest from the opening on. Each change is tested and gated and listed below, each with what is
seen in play of it. Its emulator presets, `AmiWind-v0.0.75-dev3-FS-UAE.fs-uae` and `AmiWind-v0.0.75-dev3-WinUAE.uae`, both
start with 32 MB of Fast RAM, which the game needs.

Whether a change has been seen in play comes from the bug tracker's own records and the macro library's tries ledger: a
change with a recorded test session in the emulator says so, and every other change is not yet seen in play. The image of
this snapshot has not been played yet, so no change of this snapshot is recorded as seen in play. Where an item below says
"passed in play on the v0.0.75-dev2 image", the run was made on the previous snapshot's build, before this snapshot, and
not on this one.

## New since v0.0.75-dev2

### The game

- **The silt striders of Seyda Neen and Balmora offer their own destinations.** The town table used to replace their
  travel rows, so Balmora's strider offered the ride back to Seyda Neen alone. The travel window now lists each strider's
  destinations with the fare and the hours
  ([BALMORA-STRIDER-TOWN-TABLE-ONLY-75](../../bugs/BALMORA-STRIDER-TOWN-TABLE-ONLY-75.md)). Made and tested, not seen in
  play yet.
- **Every activation ends the player's Invisibility, and a worn item's broken Invisibility stays off through a load.** A
  door, a container, a person, an item taken, a cast and an attack each end it, as in the original, with the cast list's
  new lines saying how many were ended and by what act. A worn item whose Invisibility was ended stays visible through a
  save and its load until the item is put on again, while every other worn effect comes back at the magnitude the save
  holds ([INVISIBILITY-NEVER-BROKEN-75](../../bugs/INVISIBILITY-NEVER-BROKEN-75.md),
  [the magic effects page](../../MAGIC_EFFECTS.md)). Native tests and library macros cover each act. Made and tested, not
  seen in play yet.
- **Transactions as in the original.** Seen from a player's side: a travel fare follows the provider's disposition, the
  player's Mercantile and the companions who ride along, and it is asked for while the conversation is still open, so
  persuading the provider changes it; the hours of a ride or a training session pass with the rest they give. A merchant
  has only the gold of its record: it pays a sale out of it, takes every price paid to it, and is restocked a day later;
  its gold is kept in the save. An offer can be typed on a barter page and is held against the original's haggling
  formula, with the barter prices held at three quarters of the value, a creature merchant at the base price and a worn
  weapon or armour piece priced by its condition. A ware the merchant's record restocks is never used up by a purchase. A
  thing stolen from a merchant that is offered back is taken, and the theft is reported. A bribe that succeeds moves its
  gold to the person bribed, and the disposition a bribe or a trade gave is kept through a save
  ([TRAVEL-FARE-NOT-AS-ORIGINAL-75](../../bugs/TRAVEL-FARE-NOT-AS-ORIGINAL-75.md),
  [TRAVEL-MENU-AFTER-CONVERSATION-75](../../bugs/TRAVEL-MENU-AFTER-CONVERSATION-75.md),
  [TRAINING-TRAVEL-HOURS-NO-REST-75](../../bugs/TRAINING-TRAVEL-HOURS-NO-REST-75.md),
  [BARTER-PRICE-WEAR-CAP-CREATURE-75](../../bugs/BARTER-PRICE-WEAR-CAP-CREATURE-75.md),
  [MERCHANT-RESTOCK-WARES-RUN-OUT-75](../../bugs/MERCHANT-RESTOCK-WARES-RUN-OUT-75.md),
  [STOLEN-GOODS-SOLD-BACK-TO-OWNER-75](../../bugs/STOLEN-GOODS-SOLD-BACK-TO-OWNER-75.md),
  [BRIBE-GOLD-NOT-GIVEN-TO-NPC-75](../../bugs/BRIBE-GOLD-NOT-GIVEN-TO-NPC-75.md),
  [the dialogue features page](../../DIALOGUE_FEATURES.md)). Native tests cover the prices, the gold and the restock, and
  six library checks read the gold and the disposition before and after. The barter window is still partial (the page
  names what is missing). Made and tested, not seen in play yet.
- **Maximum magicka and fatigue follow changed attributes.** A Damage, Drain, Fortify or Restore Attribute effect, a
  script's change of an attribute and a level-up now move the maximum magicka (the modified Intelligence times the
  character's factor) and the maximum fatigue (the modified sum of Strength, Willpower, Agility and Endurance), each
  current value keeping its share, as in the original. Before, a Damage Agility left the maximum fatigue where it was and
  so did its Restore ([MWSCRIPT-DERIVED-MAXIMA-NOT-FOLLOWED-68](../../bugs/MWSCRIPT-DERIVED-MAXIMA-NOT-FOLLOWED-68.md)).
  A native test runs the real rules. Made and tested, not seen in play yet; the earlier fault was seen in play on the
  v0.0.75-dev2 image.
- **Levitate's rings are drawn under the feet while it lasts.** The original loops the effect's hit model on its target
  for the whole duration; the three ring bands are now drawn flat under the character's feet, at the character's scale,
  for as long as the effect runs, where the held look was an egg with a sliver at its foot. The Levitation potion, scroll
  and spell checks run as a player plays them, with no god mode ([the magic effects page](../../MAGIC_EFFECTS.md)). Made
  and tested, not seen in play yet.
- **A room's people are read once instead of every frame.** The player's kept models stayed wherever they had loaded in the
  model cache and cut it into pieces smaller than one person's model, so in a room whose people fit the cache in all, every
  frame read them from disk again (about 2 frames a second for over a minute after coming in by the back door of Arrille's
  Tradehouse). The kept blocks now gather at the top end of the cache
  ([FIGHT-FRAMES-REOPEN-MODELS-74](../../bugs/FIGHT-FRAMES-REOPEN-MODELS-74.md),
  [the third person page](../../THIRD_PERSON.md)). A native test with the real cache code reads each actor once where it
  read each ten times. Made and tested, not seen in play yet.
- **The noclip commands.** `dbg noclip on` and `dbg noclip off` set noclip, and `dbg noclip use` shows the aimed object's
  use line while in noclip ([the console commands](../../AMIWIND_CONSOLE_COMMANDS.md)). Made and tested, not seen in play
  yet.

### Debug tools and automated play

- **A new game from the console.** `dbg completegamerestart [skipintro]` starts a new game with the resets New Game runs,
  `dbg menudelay MS` sets a delay on scripted menu input (off by default) and `dbg charactermenu` works the opening's
  character windows with their own keys. The opening, from a new game to the Census office's door, is played as rung 0 of
  the main quest ([the console commands](../../AMIWIND_CONSOLE_COMMANDS.md), [the main quest's page](../../macros/quest-main.md)).
  Not seen in play yet.
- **Saves and loads from the console.** `dbg savegame`, `dbg loadgame` (a menu of saves when given no argument),
  `dbg quicksave` and `dbg quickload` run a save and a load as a player does; the file NAME forms save to a named file to
  fetch and inspect; `dbg savecheck` compares a digest of the game's state, part by part, across a save and its load. The
  quest macros save through them ([the console commands](../../AMIWIND_CONSOLE_COMMANDS.md)). Not seen in play yet.
- **The main quest walked without teleports.** The debug walk crosses the open world's map borders and cells that have no
  path grid, steps round only the people and creatures that are drawn, waits for a person who stands in its way, opens a
  hinged door in its way and names a locked one, and plans again without a link that stays blocked. A quest run is judged
  played only when nothing stood in for the player. Rungs 28 to 36 walk inside their maps, rung 29 walks to Mehra Milo in
  the Holding Cells, rung 22's fight with Dagoth Gares is taken up again after a knockdown, and the debug interact finds a
  person where a script moved it
  ([DBG-GOTO-SEYDA-GRID-LINK-SOUTH-75](../../bugs/DBG-GOTO-SEYDA-GRID-LINK-SOUTH-75.md),
  [DBG-GOTO-AVOIDS-DISABLED-ACTOR-75](../../bugs/DBG-GOTO-AVOIDS-DISABLED-ACTOR-75.md),
  [DBG-INTERACT-MOVED-ACTOR-HOME-PLACEMENT-75](../../bugs/DBG-INTERACT-MOVED-ACTOR-HOME-PLACEMENT-75.md),
  [the main quest's page](../../macros/quest-main.md)). A script's wait for a console line now sees a line printed while
  an event handler runs ([DBGSCRIPT-WAITFOR-LINE-LOST-IN-HANDLER-75](../../bugs/DBGSCRIPT-WAITFOR-LINE-LOST-IN-HANDLER-75.md)).
  Made and tested; the later rungs are not seen in play.
- **The automatic fight.** It never starts a swing that a companion could step into, waits while the player is knocked
  down, ends a lasting paralysis after a bound and takes on an enemy standing in its line
  ([FIGHTALL-GIVES-UP-WHILE-KNOCKED-DOWN-75](../../bugs/FIGHTALL-GIVES-UP-WHILE-KNOCKED-DOWN-75.md),
  [the combat page](../../COMBAT.md)). Not seen in play yet.
- **Containers, lockpicking and traps in the library.** The debug container aim takes the side the use test takes the
  container from; the lockpicking and trap journeys, the gym's probe check and the Pelagiad containers journey are library
  entries ([the macro library](../../MACROS.md)).
- **A proof level for every claim.** Every seen-in-play claim of the macro library carries a proof level, which the
  roadmap, the feature list and the register read: 0 not seen in play, 1 seen in play by an automated run, 2 confirmed by
  a reviewer, 3 approved by the maintainer ([the game features](../../GAME_FEATURES.md)). A closed register entry that
  moved into an archive is still read as an entry by the macro library and dialogue checks
  ([REGISTER-IDS-ARCHIVE-UNREAD-CHECKS-75](../../bugs/REGISTER-IDS-ARCHIVE-UNREAD-CHECKS-75.md)). Builder and
  documentation only.
- **The macro try ledger and the macro headers** record the runs of 18 December 2026 on the v0.0.75-dev1 and v0.0.75-dev2
  images, with each macro's last pass in its header. Builder data only.

### Seen in play on the v0.0.75-dev2 image since that snapshot

These are the automated runs of 18 December 2026 on the build of the v0.0.75-dev2 snapshot, recorded as passes in the macro
library's tries ledger. They show that snapshot's behaviour; none of them is a run of this snapshot.

- **Main quest legs from the Urshilaku burial caverns to Caius Cosades' recall** (rungs 16 to 27) passed in play in the
  runs the ledger records, among them the legs after Nibani Maesa's test, the Sixth House orders, Raesa's report, Dagoth
  Gares, the Corprus orders and the cure. Some legs failed on their first runs (the Ilunibi mouth to the Soul's Rattle,
  Divayth Fyr to Yagrum Bemol's boots, and Mehra Milo's key) and are not counted as passed.
- **The save after Nibani Maesa's test** is accepted
  ([SAVE-REFUSED-VALUE-RANGE-NIBANI-75](../../bugs/SAVE-REFUSED-VALUE-RANGE-NIBANI-75.md): confirmed in play on the
  v0.0.75-dev2 image).
- **Lockpicking:** a locked chest picked at a normal skill, a lock too complex refused, a door picked, a pick seen by a
  guard with the bounty and the fine, a pick wearing out, and the shack door
  ([LOCKED-CONTAINERS-NEVER-OPEN-67](../../bugs/LOCKED-CONTAINERS-NEVER-OPEN-67.md)).
- **Traps:** a trapped urn springing on the use key in Samarys Ancestral Tomb, and a probe disarming the trapped box of the
  stats gym ([DOOR-TRAPS-NOT-SPRUNG-55](../../bugs/DOOR-TRAPS-NOT-SPRUNG-55.md): confirmed in play on the v0.0.75-dev2
  image).

### Work in progress

These are plans, not changes; none of them is in this snapshot.

- **The main quest walked end to end without debug teleports.** The first rungs are converted; the rungs past them still
  keep teleports that each name the capability they need.
- **A watchable pace for a streamed playthrough** of the automated runs.
- **A build check of every lock, key, trap and owner against the original.**
- **The area change freeing the old area's models.**
- **The lock and trap words on the action line:** a trapped container's name does not yet say it is trapped (below).

The rest of the open plan follows the [roadmap](../../ROADMAP.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklists of [v0.0.75-dev2](RELEASE-v0.0.75-dev2.md#in-game-checklist-for-this-snapshot) stand. Switch on the
developer commands first (`developer 1`). Each part below is made and tested and is not yet seen in play:

- **Silt striders.** The strider of Seyda Neen and the strider of Balmora each list their own destinations with the fare
  and the hours.
- **Invisibility.** After an Invisibility potion, using a door, opening a container, taking or dropping an item, casting
  and attacking each end it; a worn item whose Invisibility was ended stays visible through a save and load.
- **Travel and trade.** A travel fare changes with the provider's disposition and with companions; a merchant refuses a sale
  it cannot pay for and is restocked a day later; a typed offer on a barter page is refused or taken; a bribe's gold goes
  to the person.
- **Maximum fatigue and magicka.** After a Damage Agility effect, the maximum fatigue is lower, and a Restore gives it back.
- **Levitate.** The rings are drawn under the feet while the effect lasts and are gone after it.
- **Arrille's Tradehouse.** Coming in by the back door keeps the frame rate, with the room's people drawn.
- **Debug commands.** `dbg noclip use`, `dbg quicksave` and `dbg quickload` work from the console.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The Known list of [v0.0.75-dev2](RELEASE-v0.0.75-dev2.md#known-in-this-build) stands, adjusted below.

- **Fixed in source in this snapshot, not seen in play yet:** the silt striders' destinations
  ([BALMORA-STRIDER-TOWN-TABLE-ONLY-75](../../bugs/BALMORA-STRIDER-TOWN-TABLE-ONLY-75.md)), the player's Invisibility not
  ending ([INVISIBILITY-NEVER-BROKEN-75](../../bugs/INVISIBILITY-NEVER-BROKEN-75.md)), the maximum magicka and fatigue not
  following attributes ([MWSCRIPT-DERIVED-MAXIMA-NOT-FOLLOWED-68](../../bugs/MWSCRIPT-DERIVED-MAXIMA-NOT-FOLLOWED-68.md)),
  the slowdown after coming in by the back door of Arrille's Tradehouse
  ([FIGHT-FRAMES-REOPEN-MODELS-74](../../bugs/FIGHT-FRAMES-REOPEN-MODELS-74.md)) and the transaction faults named above.
- **Confirmed in play on the v0.0.75-dev2 image:** the save refused after Nibani Maesa's test
  ([SAVE-REFUSED-VALUE-RANGE-NIBANI-75](../../bugs/SAVE-REFUSED-VALUE-RANGE-NIBANI-75.md)) and trapped doors and containers
  opening without their trap ([DOOR-TRAPS-NOT-SPRUNG-55](../../bugs/DOOR-TRAPS-NOT-SPRUNG-55.md)); the lockpick and the
  key open locked containers ([LOCKED-CONTAINERS-NEVER-OPEN-67](../../bugs/LOCKED-CONTAINERS-NEVER-OPEN-67.md)).
- **A trapped container's name does not say "Trapped"** in the AmiWind focus style
  ([FOCUS-BOX-NO-TRAPPED-WORD-75](../../bugs/FOCUS-BOX-NO-TRAPPED-WORD-75.md)).
- **In a room, a turned container stacked on another can take the use key** while the crosshair is on the side of the
  container below it ([ROOM-CONTAINER-AXIS-BOX-TAKES-AIM-75](../../bugs/ROOM-CONTAINER-AXIS-BOX-TAKES-AIM-75.md)).
- **During a long automated fight in the Black Shalk Cornerclub, a third of the frames take more than half a second**
  ([FIGHT-CORNERCLUB-LONG-FRAMES-75](../../bugs/FIGHT-CORNERCLUB-LONG-FRAMES-75.md)).
- **Debug tools, open:** the walk to the Census office's pier-side door stops short
  ([DBG-GOTO-CENSUS-PIER-DOOR-UNREACHED-75](../../bugs/DBG-GOTO-CENSUS-PIER-DOOR-UNREACHED-75.md)), the walk to a door
  stops behind a person who wanders on the path grid's link
  ([INTERACT-WALK-BLOCKED-BY-WANDERER-75](../../bugs/INTERACT-WALK-BLOCKED-BY-WANDERER-75.md)), the debug container aim can
  name another object outdoors ([DBG-CONTAINER-AIM-STALE-ROW-75](../../bugs/DBG-CONTAINER-AIM-STALE-ROW-75.md)) and
  `dbg combat off` also stops the pick and the probe
  ([DBG-COMBAT-OFF-STOPS-PICK-PROBE-75](../../bugs/DBG-COMBAT-OFF-STOPS-PICK-PROBE-75.md)). They are not part of normal play.
- **The Heart chamber's colours turn brown during the fight at the end of the main quest**
  ([HEART-CHAMBER-COLOURS-TURN-BROWN-72](../../bugs/HEART-CHAMBER-COLOURS-TURN-BROWN-72.md)).
- **Telekinesis does not reach the barrel in a Seyda Neen courtyard** that is an opening's own object, unlike the original;
  ordinary containers are reached
  ([TELEKINESIS-COURTYARD-BARREL-NO-RANGE-74](../../bugs/TELEKINESIS-COURTYARD-BARREL-NO-RANGE-74.md)).
- **Two library macros failed on the v0.0.74 release image** at a step that waits for a line (a follower going through a
  load door and the load refusals with their boxes); their changes keep their earlier state.
- **Main quest rungs are not seen in play past rung 27.** The quests after the main quest's early rungs are not played
  through by script, and rungs 28 to 36 walk in the automated runs but are not yet seen in play.
- **Most of the casting tracker's results are open** as in the release.
