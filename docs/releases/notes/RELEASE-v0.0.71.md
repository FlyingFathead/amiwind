# AmiWind v0.0.71: The Wolf Is Loose

_Last updated with AmiWind v0.0.71 (2 December 2026)._

Release, 2 December 2026. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.70: Weather The Storm](RELEASE-v0.0.70.md). Made from the seventh development snapshot, v0.0.71-dev7, with the
version and these documents on top; it carries all seven snapshots: [dev1](RELEASE-v0.0.71-dev1.md),
[dev2](RELEASE-v0.0.71-dev2.md), [dev3](RELEASE-v0.0.71-dev3.md), [dev4](RELEASE-v0.0.71-dev4.md),
[dev5](RELEASE-v0.0.71-dev5.md), [dev6](RELEASE-v0.0.71-dev6.md) and [dev7](RELEASE-v0.0.71-dev7.md). Each snapshot's notes
hold the full detail of its changes and how each was checked. Its emulator presets, `AmiWind-v0.0.71-FS-UAE.fs-uae` and
`AmiWind-v0.0.71-WinUAE.uae`, both start with 32 MB of Fast RAM, which the game needs.

The version is titled The Wolf Is Loose.

**This release is built from scratch.** The build started from an empty workspace with nothing reused from any earlier
build, as the check that the whole builder still produces the game end to end. It ran with `--reuse none` in a new,
empty workspace and without the clean switch: that switch refuses a new workspace, because the builder's own early checks
write into its cache before it looks
([BUILD-CLEAN-REFUSED-BY-OWN-EARLY-CHECKS-71](../../bugs/BUILD-CLEAN-REFUSED-BY-OWN-EARLY-CHECKS-71.md)).

## What v0.0.71 is

v0.0.71 takes the faults found by playing v0.0.70 and the werewolf form that was still half made, and mends them one
snapshot at a time. People now react to a werewolf everywhere in the game: they attack it on sight, the weaker ones
flee, and no guard arrests it or talks to it; in the form the player is refused what the original refuses, with the
game's own line. A dead body rests on the ground where its death is drawn, on a slope too, and a knocked-out person lies
where its fall takes it and gets up there. The player's hands, gloves and gauntlets meet the wrists in third person, and
the body walks, runs, sneaks and jumps with a weapon drawn instead of gliding on one pose. The hammocks' cloth, the
see-through parts of tapestries and lanterns and the cobwebs are drawn in rooms. A body's search shows what the person
carried in play, the combat readout shows what each blow takes, the wild creature points that rolled nothing roll
again, and a fighter swings in a busy town, which brings the opening journey's guard back to its fight.

The version carries no new world. Every room of the three game files stays in the game (1,134 of 1,134 interiors of
Morrowind, 96 of 96 of Tribunal, 98 of 98 of Bloodmoon). Of this version's changes, the hammocks' cloth, a body resting on
a slope and the gloves and gauntlets at the wrists were seen in play; the people's reactions to a werewolf, three of
the werewolf's refusals, a knocked-out person on flat ground and an alit on a slope lying where their fall took them
were seen in scripted game sessions; and the opening journey passed its 50 of 50 steps with the guard striking in the
fight step. The rest is fixed in the source, covered by tests and the gates of its commits, and the
[bug tracker](../../BUGS.md) keeps its entries open until they are seen in play.

## New

### The werewolf

- **People react to a werewolf everywhere** (dev5). A person's Fight rating toward the player in werewolf form, or once
  known as a werewolf, gains the game setting iWerewolfFightMod (100 in Tribunal and in Bloodmoon), so anyone who sees
  the werewolf attacks it, and a person below iWereWolfLevelToAttack (20) flees. Creatures gain nothing, as in the
  original. People who could not reach a Fight of 100 were dropped from the fights for good; they are tried again. The
  rules hold in towns and their rooms, the wilderness, Mournhold and Solstheim alike
  ([WEREWOLF-FORM-NO-REACTION-71](../../bugs/WEREWOLF-FORM-NO-REACTION-71.md);
  [Combat](../../COMBAT.md#a-werewolf-among-people-v0071)).
- **No guard arrests a werewolf or talks to one** (dev5). The arrest pursuit and its talk no longer run for the form,
  so the bounty of the change stays for the change back, where the talk used to clear it. A guard joins a fight against
  a character a script turned into a werewolf, and such a character is no crime's victim.
- **The image carries the form's settings and lines** (dev5). The builder writes the werewolf's settings and the lines
  of the alarm and the refusal from Bloodmoon, so the box "You have been detected as a known werewolf." shows when a
  person sees a change.
- **The form refuses what the original refuses, with its line** (dev6). Taking an item or a plant, reading a book or
  scroll, opening a container, using an activator that has no script of its own, searching a body, talking and sleeping
  in a bed are refused with "You cannot do this as a werewolf.", and readying magic shows the same line. Doors open as
  in the player's own form, and a bed no longer lets a werewolf sleep
  ([WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69](../../bugs/WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69.md);
  [Combat](../../COMBAT.md#what-a-werewolf-cannot-use-v0071)).

### Bodies and fallen people

- **A dead body rests on the ground where its death is drawn** (dev2, dev3). A death carries the body 21 to 32 map units
  away from where the actor stood, and the engine kept its height from where it fell, so on a slope or an uneven cave
  floor a body lay under the ground or in the air. The place of the body's root is now followed over the world, and
  the body is set on the ground under the point where its death is drawn; a wall, a face too steep to lie on, a deep
  drop or the water's edge ends the move. It holds for every kind of actor. `dbg combat bodyrest off` keeps the earlier
  method for a comparison
  ([CORPSE-SINKS-INTO-GROUND-70](../../bugs/CORPSE-SINKS-INTO-GROUND-70.md);
  [where a body comes to rest](../../COMBAT.md#where-a-body-comes-to-rest-v0071)).
- **A knocked-out person lies where its fall takes it, and gets up there** (dev6). The knockout's animation carries the
  body about 18 units from where it began (a creature's own up to 51); it was drawn that far from a place that stayed
  put, so on a slope the body lay in or over the ground and jumped back when it got up. It is now followed over the
  ground as a dead body is, for people and for creatures with a knock group. `dbg combat knockrest off` keeps the
  earlier method
  ([ACTOR-KNOCKOUT-DRAWN-AWAY-71](../../bugs/ACTOR-KNOCKOUT-DRAWN-AWAY-71.md);
  [Combat](../../COMBAT.md#a-knocked-down-or-knocked-out-actor-v0071)).
- **A body's search shows what the person or creature carried in play** (dev1). It lists the actor record: the things
  the game data gave it, its levelled entries as the builder picks them, and every change made while it lived (a script's
  or a conversation's items, a sale, Companion Share). A hired mercenary's contract gold is on his body, and what a script
  took from a person is no longer there to take again. A saved game keeps its bodies' takes and puts
  ([BODY-SEARCH-NOT-ACTOR-RECORD-70](../../bugs/BODY-SEARCH-NOT-ACTOR-RECORD-70.md)).

### The player's body in third person

- **The hands meet the wrists** (dev1). The palm, the one shape of a hand that meets the wrist, takes 20 of the hand's 32
  triangles, so no gap of light shows between a wrist and its hand on any race or sex
  ([PLAYER-3P-HAND-SEAMS-DETACHED-70](../../bugs/PLAYER-3P-HAND-SEAMS-DETACHED-70.md)).
- **Gloves and gauntlets meet the wrist or forearm they are worn on** (dev4). Each hand part takes the split of its 32
  triangles from a ladder of splits measured against every arm part that meets it. Of 1,123 pairs of a worn hand and an
  arm, 264 stood more than 2 units apart before; the worst, 4.44, was the Bear gauntlets on an Orc man's forearm. Nine
  gauntlet hand parts that no split can hold are listed, not hidden
  ([PLAYER-3P-GAUNTLET-WRIST-AT-CAP-71](../../bugs/PLAYER-3P-GAUNTLET-WRIST-AT-CAP-71.md);
  [the player's body](../../PLAYER_BODY.md#the-hands-at-the-wrists-third-person)).
- **The body walks, runs, sneaks and jumps with a weapon drawn** (dev1). After a damaging blow the ended hit was picked
  again every frame and every looping stance showed its first frame, since v0.0.66-dev4. A played hit is not picked
  again and each looping stance keeps its own clock; a swing while moving plays on the upper body only. `aw_player_stances 0`
  keeps the old way
  ([PLAYER-READY-MOVEMENT-39](../../bugs/PLAYER-READY-MOVEMENT-39.md);
  [third person](../../THIRD_PERSON.md#every-stance-one-mapping-v0071)).

### Fighting

- **A fighter swings in a busy scene** (dev7). The engine kept the animation state of 48 actors; with more driven in one
  update, the last ones lost theirs every update, so a fighter's weapon draw began again each time and never reached its
  swing. The opening journey's summoned guard took no health off the player in every snapshot since dev2, when Seyda
  Neen's empty creature points began to roll again (53 to 66 creatures). A fighter or a turned werewolf now keeps its
  state first, a state in use is never taken, and the table holds 96 (about 15 KB). `dbg animkit pick` prints it
  ([JOURNEY-STEP7-FIGHT-NO-DAMAGE-71](../../bugs/JOURNEY-STEP7-FIGHT-NO-DAMAGE-71.md);
  [Animation kit](../../ANIMKIT.md)).
- **The combat readout shows what each blow takes** (dev1). Every landed blow of the player's ends its line with the
  target's fatigue and health (`[fatigue 42 of 180, health 61 of 61]`, with `down`, `out` or `dead`), and a swing that
  reaches no one says `out of reach`. The fists follow the original's rule, checked number for number: fatigue first,
  health once the target is out
  ([HAND-TO-HAND-NO-HIT-64](../../bugs/HAND-TO-HAND-NO-HIT-64.md);
  [Combat](../../COMBAT.md#how-combat-works)).

### Rooms and creatures

- **The hammocks' cloth, the see-through parts of tapestries and lanterns and the cobwebs are drawn in rooms** (dev3).
  The pass that draws see-through faces projected a room placement's faces from the world's origin, which put them off
  screen: since v0.0.64-dev4 they were drawn nowhere, in 953 of the 1,326 rooms. They are now drawn from the placement's
  own origin; outdoors the look is left as it was (`dbg seethroughplaced`)
  ([HAMMOCK-CANVAS-NOT-DRAWN-70](../../bugs/HAMMOCK-CANVAS-NOT-DRAWN-70.md);
  [interiors on a shared store](../../chim/INTERIOR_STORE.md)).
- **A levelled creature point that rolled nothing rolls again** (dev2). The roll was kept for good and its numbers are
  the same in every game, so the same points stayed empty (17 of 29 around one spot of the Ascadian Isles). As in the
  original, an empty point now rolls again each time its cell is loaded. `chim actors reroll 0` gives the method before
  ([LEVELLED-NOTHING-NEVER-ROLLED-AGAIN-71](../../bugs/LEVELLED-NOTHING-NEVER-ROLLED-AGAIN-71.md)).

## Builder and tools

- **The boot smoke looks for creatures in the open country** (dev2): it stops at the Bitter Coast and the Ascadian Isles
  and after a walk, and fails unless creatures are alive near the player, sent and drawn. It reads the game's network
  status again, and checks the third-person stance after a blow
  ([SMOKE-WILD-STOP-IN-TOWN-71](../../bugs/SMOKE-WILD-STOP-IN-TOWN-71.md),
  [SMOKE-NETSTAT-READING-NEVER-READ-71](../../bugs/SMOKE-NETSTAT-READING-NEVER-READ-71.md)). A wild stop of the smoke
  calms a fight that holds the autosave ([SMOKE-WILD-STOP-FIGHT-HOLDS-AUTOSAVE-71](../../bugs/SMOKE-WILD-STOP-FIGHT-HOLDS-AUTOSAVE-71.md)).
- **Code that broke once carries a regression marker** (dev2, dev3): the register entry, the commits that broke it and
  fixed it and the test that fails on the old behaviour. The gate and the pregate check each marker and an edit of a
  marked block meets a warning ([the look book](../../LOOKBOOK.md#regression-markers)).
- **The build's player-view step measures every glove and gauntlet** against its arm and stops past 2 units, except the
  nine listed parts (dev4).
- **The build cache can be pruned to what the kept build runs use** (dev5): `tools/cache_prune.py` writes a dry-run list,
  removes only a fresh list on request and checks again; run folders are never touched
  ([the build cache](../../BUILD_CACHE.md#pruning-the-cache-to-the-kept-runs)).
- **Console and debug commands:** `dbg creatures near [RANGE]` counts the creatures alive near the player (dev2),
  `dbg combat hit [FATIGUE]` leaves a blow's state for tests (dev2), `dbg animkit pick` prints the animation table (dev7).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this release

The [checklist of v0.0.70](RELEASE-v0.0.70.md#in-game-checklist-for-this-release) stands. The commands and places of each
item below are in the checklist of the snapshot named beside it. Switch on the developer commands first (`developer 1`).
Pictures in first person (`dbg setpov 1`), aimed at the subject; `aw_combat_readout 1` shows the combat readout. Parts
seen in play are said above; the rest has not been seen in play on a release image:

- **The werewolf seen and reported** ([dev5](RELEASE-v0.0.71-dev5.md#in-game-checklist-for-this-snapshot)). In Seyda
  Neen, `dbg werewolf on`: the box "You have been detected as a known werewolf." shows, people nearby attack, the weaker
  ones run, and no guard talks of an arrest; the bounty stays until the change back. Then Balmora, Arrille's Tradehouse,
  Mournhold, Raven Rock and Ahemmusa Camp.
- **What the werewolf form refuses** ([dev6](RELEASE-v0.0.71-dev6.md#in-game-checklist-for-this-snapshot)). In the form,
  aim at a plate, a book, a sack, a bed, a plant, a body and a person: each is refused with "You cannot do this as a
  werewolf." and nothing is taken, read, opened or slept in; a door opens. Readying magic shows the line too.
- **A knocked-out person lying where it falls, and getting up** (dev6). Knock out Fargoth on flat ground and a person on
  a slope: the body lies on the ground, no jump back when it gets up, and the readout prints the steps.
- **A dead body resting on the ground and on a slope** ([dev2](RELEASE-v0.0.71-dev2.md#in-game-checklist-for-this-snapshot),
  [dev3](RELEASE-v0.0.71-dev3.md#in-game-checklist-for-this-snapshot)). Kill a person on flat ground and on a slope in
  the Ascadian Isles, and one in the Ulummusa mine: no body under the ground and none in the air.
- **The gloves at the wrists** ([dev1](RELEASE-v0.0.71-dev1.md#in-game-checklist-for-this-snapshot),
  [dev4](RELEASE-v0.0.71-dev4.md#in-game-checklist-for-this-snapshot)). Third person, fog or a storm, the view turned
  round the body: no gap of light at a wrist, with bare hands and with gloves and gauntlets, on a few races.
- **See-through parts in rooms** (dev3). The hammocks of the Ulummusa mine show their cloth; tapestries, lanterns and
  cobwebs show their see-through parts.
- **A fighter swinging in a busy town** ([dev7](RELEASE-v0.0.71-dev7.md#in-game-checklist-for-this-snapshot)). Start a
  fight with a person in Seyda Neen: the fighter draws once and swings again and again; `dbg animkit pick` lists no
  actor left without a state.
- **The opening journey's fight** (dev7). In a new game past the character creation, the summoned guard draws, walks up,
  strikes, and the player's health falls.
- **A body's search, the fists and the third-person stances** (dev1). A mercenary's body lists his gold and gear; the
  fists' readout lines end with fatigue and health; the body walks with an axe instead of gliding.
- **Report.** For each part: what the picture shows, the readout or console lines and, for a fight, the health before
  and after.

## Known in this build

Seen in play on the snapshots, or found while fixing the faults above. Each is open in the register until it is seen:

- **The werewolf form's refusals are not complete:** the original also plays a werewolf sound for each refused kind, and
  refuses the quick keys and the cycling of weapons and spells with the same line; a script's Activate on a living person
  opens the talk as before. The camera keeps the player's own eye height, with no werewolf overlay or field of view, and
  the HUD shows no werewolf icon
  ([WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69](../../bugs/WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69.md)).
- **Night Eye and the Detect effects do nothing:** the view does not brighten and the map shows nothing detected
  ([NIGHT-EYE-DETECT-NO-EFFECT-71](../../bugs/NIGHT-EYE-DETECT-NO-EFFECT-71.md)).
- **The use key does not reach every object from a scripted session's aim,** which kept three of the werewolf's refusals
  out of the session ([USE-KEY-DEAD-IN-NOCLIP-68](../../bugs/USE-KEY-DEAD-IN-NOCLIP-68.md)).
- **A hit recovery's own travel can move a creature,** in 13 creature animation tables
  ([ACTOR-HIT-ROOT-TRAVEL-JUMP-71](../../bugs/ACTOR-HIT-ROOT-TRAVEL-JUMP-71.md)).
- **A knocked-out person's get-up is still to be seen in play,** and the werewolf's reaction among people was seen only
  in scripted sessions ([ACTOR-KNOCKOUT-DRAWN-AWAY-71](../../bugs/ACTOR-KNOCKOUT-DRAWN-AWAY-71.md),
  [WEREWOLF-FORM-NO-REACTION-71](../../bugs/WEREWOLF-FORM-NO-REACTION-71.md)).
- **A debug teleport typed while the player is dead is refused** with a message that no map holds the place, for places
  the image holds ([DBG-TP-WHILE-DEAD-NO-MAP-71](../../bugs/DBG-TP-WHILE-DEAD-NO-MAP-71.md)).
- **After a death in the Ulummusa mine the list of visible objects filled up** and some objects were not drawn
  ([VISEDICT-LIMIT-ULUMMUSA-DEATH-71](../../bugs/VISEDICT-LIMIT-ULUMMUSA-DEATH-71.md)).
- **Nine gauntlet hand parts stand 2.0 to 3.5 units off the arm they are worn on in third person,** on some races, and two
  gloves draw their third-person hands with 45 to 60 triangles, over the 32 the builder allows a hand
  ([PLAYER-3P-GAUNTLET-WRIST-AT-CAP-71](../../bugs/PLAYER-3P-GAUNTLET-WRIST-AT-CAP-71.md),
  [PLAYER-3P-GLOVE-PART-OVER-CAP-71](../../bugs/PLAYER-3P-GLOVE-PART-OVER-CAP-71.md)).
- **Outdoor see-through faces are drawn as before:** the setting that fixes the rooms is left at the world's origin
  outdoors until the outdoor pictures are seen ([FENCE-PLACED-ORIGIN-68](../../bugs/FENCE-PLACED-ORIGIN-68.md)). The
  see-through parts of tapestries, lanterns and cobwebs in rooms are still to be seen in play
  ([HAMMOCK-CANVAS-NOT-DRAWN-70](../../bugs/HAMMOCK-CANVAS-NOT-DRAWN-70.md),
  [CORPSE-SINKS-INTO-GROUND-70](../../bugs/CORPSE-SINKS-INTO-GROUND-70.md)).
- **No outdoor creatures were met while roaming on the v0.0.70-dev7 image,** and scripted sessions did not reproduce it
  ([OUTDOOR-CREATURES-REGRESSION-66](../../bugs/OUTDOOR-CREATURES-REGRESSION-66.md)).
- **The body of the Dark Brotherhood attacker killed outdoors was empty,** where the original leaves his armour and weapon
  on it ([BODY-SEARCH-NOT-ACTOR-RECORD-70](../../bugs/BODY-SEARCH-NOT-ACTOR-RECORD-70.md)).
- **The stance check of the boot smoke does not run at the gate,** only in the delivery: the gate's own smoke image is
  older than the assembled third-person body.
- **The Bitter Coast trees are flat pictures:** bracket fungi that grow from a trunk float beside the tree, and a
  luminous russula right beside a tree often cannot be picked
  ([FUNGI-FLOATING-62](../../bugs/FUNGI-FLOATING-62.md),
  [HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47](../../bugs/HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47.md),
  [CHIM-BC-TREE-PYRAMID-BOX-47](../../bugs/CHIM-BC-TREE-PYRAMID-BOX-47.md)).
- **The third-person stances with a weapon drawn are fixed in the source and still to be seen in play**
  ([PLAYER-READY-MOVEMENT-39](../../bugs/PLAYER-READY-MOVEMENT-39.md)).
- **A person's or creature's levelled carried items are picked once when the game is built,** where the original rolls
  them by the player's level when the actor is first met
  ([ACTOR-LEVELLED-ITEMS-BUILD-PICK-70](../../bugs/ACTOR-LEVELLED-ITEMS-BUILD-PICK-70.md)).
- **Moved to v0.0.71 by the v0.0.70 release,** still open: the jagged inland shoreline
  ([INLAND-SHORE-29](../../bugs/INLAND-SHORE-29.md));
  the container window's Take All and Close buttons, with too little room above and below them
  ([LOOT-WINDOW-LAYOUT-60](../../bugs/LOOT-WINDOW-LAYOUT-60.md));
  a scripted test session that stops after a long frame
  ([SESSION-STALL-AFTER-LONG-FRAME-62](../../bugs/SESSION-STALL-AFTER-LONG-FRAME-62.md));
  the gate's boot smoke, which now and then gets no remote control after boot
  ([GATE-SMOKE-NO-REMOTE-CONTROL-60](../../bugs/GATE-SMOKE-NO-REMOTE-CONTROL-60.md));
  and seven of the builder: parts of the image step on few cores
  ([BUILD-IMAGE-UNDERUSED-32](../../bugs/BUILD-IMAGE-UNDERUSED-32.md)), its map scan and ground check
  ([BUILD-IMAGE-SCAN-GROUND-UNDERUSED-52](../../bugs/BUILD-IMAGE-SCAN-GROUND-UNDERUSED-52.md)), the room batches under
  their cores ([BUILD-ROOM-BATCHES-UNDERUSED-54](../../bugs/BUILD-ROOM-BATCHES-UNDERUSED-54.md)), the player bodies'
  bake, fixed and waiting for a build that bakes them
  ([BUILD-PLAYER-VIEW-UNDERUSED-48](../../bugs/BUILD-PLAYER-VIEW-UNDERUSED-48.md)), the NPC appearances baked again
  without their unit cache ([NPC-LIBRARY-NO-UNIT-CACHE-63](../../bugs/NPC-LIBRARY-NO-UNIT-CACHE-63.md)), unit keys that
  reach more than a unit reads ([BUILD-UNIT-KEYS-REACH-64](../../bugs/BUILD-UNIT-KEYS-REACH-64.md)) and the memory
  leases that kept a large build waiting behind the gates
  ([AW-LEASE-MEMORY-DEADLOCK-36](../../bugs/AW-LEASE-MEMORY-DEADLOCK-36.md)); and two found by this release's own builds:
  the clean switch, which refuses a new, empty workspace
  ([BUILD-CLEAN-REFUSED-BY-OWN-EARLY-CHECKS-71](../../bugs/BUILD-CLEAN-REFUSED-BY-OWN-EARLY-CHECKS-71.md)), and the
  idle-cores warning, which also fires for a short step that was reused
  ([UNDERUSED-ALARM-SHORT-REUSED-STEP-71](../../bugs/UNDERUSED-ALARM-SHORT-REUSED-STEP-71.md)).
- Every other open entry is in the [bug tracker](../../BUGS.md).
