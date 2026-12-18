# AmiWind v0.0.74: In Good Company

_Last updated with AmiWind v0.0.75-dev1 (18 December 2026)._

Release, 17 December 2026. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.73: Enchant, Automate And Repair](RELEASE-v0.0.73.md). Made from the ninth snapshot of the version; the nine
snapshots are [v0.0.74-dev1](RELEASE-v0.0.74-dev1.md), [dev2](RELEASE-v0.0.74-dev2.md), [dev3](RELEASE-v0.0.74-dev3.md),
[dev4](RELEASE-v0.0.74-dev4.md), [dev5](RELEASE-v0.0.74-dev5.md), [dev6](RELEASE-v0.0.74-dev6.md),
[dev7](RELEASE-v0.0.74-dev7.md), [dev8](RELEASE-v0.0.74-dev8.md) and [dev9](RELEASE-v0.0.74-dev9.md). The emulator presets
are `AmiWind-v0.0.74-FS-UAE.fs-uae` and `AmiWind-v0.0.74-WinUAE.uae`, both with 32 MB of Fast RAM.

The version is titled In Good Company.

## What v0.0.74 is

The version is named for the company the player keeps and for alchemy. The company: followers come through a load door
with the player and keep following, summoned creatures fight for their summoner, fighters drink the potions they carry and
use their enchanted items, and people put on the armour and clothing they are given and start dressed as the original
dresses them. Alchemy: the player drinks a potion, eats an ingredient, opens the alchemy window from a mortar and pestle
and makes potions, and a stronger one with a better apparatus. Alchemy was seen in play on the v0.0.74-dev7 image: a potion
drunk, an ingredient eaten, the window opened from the mortar and pestle, two potions made, and a stronger one made with a
Journeyman's Retort ([ALCHEMY-MISSING-61](../../bugs/ALCHEMY-MISSING-61.md)).

Around that, the version plays the game by script further than before: a stats gym that measures each skill and attribute
against the original's numbers, a dialogue command, walks that use the door, the object or the person the way the use key
does, macros for the main quest's opening and its road to the rank of Blades Apprentice and beyond, and trackers that
measure the spells, powers and scrolls of the three masters and the original's scripts. It also finishes the werewolf's
form in first person, puts the player's own shots and the weapon skills on the fight's sheet, and makes a fight start from
a character's real health.

The parts of this version that were seen in play are said beside each change. Every other change is made and tested and
has not been seen in play yet; it is not called working here until it has been.

## New

### Company

- **Followers go through load doors with the player.** A companion within reach of a load door arrives on the player's
  side and keeps following; a follower that is not at the door is not carried; the original's follow rules decide whether a
  fight blocks the crossing, and a pursuer goes through a door after its target. A follow that ended reads as itself and
  not as a travel. Made and tested, not seen in play yet (v0.0.74-dev8 and dev9;
  [FOLLOW-CROSSING-ANY-FIGHT-SKIPPED-74](../../bugs/FOLLOW-CROSSING-ANY-FIGHT-SKIPPED-74.md),
  [PURSUER-GOES-THROUGH-DOOR-74](../../bugs/PURSUER-GOES-THROUGH-DOOR-74.md),
  [FOLLOW-DONE-READS-AS-TRAVEL-74](../../bugs/FOLLOW-DONE-READS-AS-TRAVEL-74.md),
  [FOLLOWER-STANDS-AFTER-DOOR-74](../../bugs/FOLLOWER-STANDS-AFTER-DOOR-74.md),
  [FOLLOW-START-SIGHT-FROM-FEET-74](../../bugs/FOLLOW-START-SIGHT-FROM-FEET-74.md)).

  **Correction, 18 December 2026.** The followers' door crossing was seen in play on the release image itself (build
  b4c5ce1, 17 December 2026): main quest rungs 10 to 14 passed in the automated runs, and the escorts walked with the
  follower through the load doors: Mehra Milo to Huleeya, Huleeya to Addhiranirr, Addhiranirr to Caius's report, Caius's
  report to Zainsubani, and Zainsubani to the Urshilaku orders. The sentence above is left as it shipped.
- **A summoned creature fights its summoner's foes.** It attacks the one who struck its summoner. Made and tested, not
  seen in play yet (v0.0.74-dev9; [COMBAT-SUMMON-ALLY-62](../../bugs/COMBAT-SUMMON-ALLY-62.md),
  [CREATURE-SUMMONED-62](../../bugs/CREATURE-SUMMONED-62.md)).
- **Fighters drink the potions they carry and use their enchanted items.** A hurt fighter drinks a potion, one that carries
  an enchanted ring uses it, and the fighter makes one combat decision per reaction as the original weighs them; the
  debug commands `dbg combat potions` and `dbg combat items` show what a fighter carries. Made and tested, not seen in play
  yet (v0.0.74-dev9; [NPC-CAST-MAGICKA-NOT-PAID-66](../../bugs/NPC-CAST-MAGICKA-NOT-PAID-66.md),
  [COMBAT-ATTACK-DELAY-CUT-BY-THINK-74](../../bugs/COMBAT-ATTACK-DELAY-CUT-BY-THINK-74.md)).
- **People put on what they are given and start dressed as the original has it.** A person puts on the armour or clothing
  it is given, a merchant's own clothes are not for sale, and the 214 of the 3,041 persons that start in other armour than
  their sheet names are dressed as the original dresses them. Made and tested, not seen in play yet (v0.0.74-dev9;
  [MWSCRIPT-ADDITEM-NO-EQUIP-68](../../bugs/MWSCRIPT-ADDITEM-NO-EQUIP-68.md),
  [the actor state page](../../ACTOR_STATE.md)).
- **A caster wears its bound items at once.** A character that casts a Bound spell on itself holds the bound weapon or
  armour at once and its own again when the spell ends. Made and tested, not seen in play yet (v0.0.74-dev9;
  [MAGIC-BOUND-ITEMS-NOT-GIVEN-72](../../bugs/MAGIC-BOUND-ITEMS-NOT-GIVEN-72.md)).
- **A script's travel ends near its target.** A scripted walk to a target it cannot reach exactly ends once the walker has
  stood near it for two seconds, so a quest that waits for the walk goes on. Made and tested, not seen in play yet
  (v0.0.74-dev9; [NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74](../../bugs/NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74.md)).

### Alchemy

- **Alchemy works.** The inventory's key line names each item's use (Drink, Eat or Alchemy), every apparatus opens the
  alchemy window, a potion can be named, and Create with several ingredients asks how many to make. Seen in play on the
  v0.0.74-dev7 image: a potion drunk, an ingredient eaten, the window opened from the mortar and pestle, two potions
  made, and a stronger one made with a Journeyman's Retort. The key line and the several-at-once making came after that
  image and are made and tested, not seen in play yet
  ([ALCHEMY-MISSING-61](../../bugs/ALCHEMY-MISSING-61.md), [the alchemy page](../../ALCHEMY.md),
  [the inventory page](../../INVENTORY.md)).

### Fights, magic and rest

- **A fight starts from a character's real health and keeps every blow.** One store holds the health of a fighter, a blow
  between two characters is kept, the last blow of a released fight is kept, a dead body reads as dead, and a resident is
  saved with its real health. `dbg actorstate` shows the store. Made and tested, not seen in play yet (v0.0.74-dev8;
  [FIGHT-START-HEALS-HURT-RESIDENT-74](../../bugs/FIGHT-START-HEALS-HURT-RESIDENT-74.md),
  [ACTOR-VS-ACTOR-DAMAGE-LOST-74](../../bugs/ACTOR-VS-ACTOR-DAMAGE-LOST-74.md),
  [FIGHT-RELEASE-LOSES-LAST-BLOW-74](../../bugs/FIGHT-RELEASE-LOSES-LAST-BLOW-74.md),
  [DEAD-BODY-NO-SLOT-READS-ALIVE-74](../../bugs/DEAD-BODY-NO-SLOT-READS-ALIVE-74.md),
  [EVERY-RESIDENT-SAVED-AS-HURT-74](../../bugs/EVERY-RESIDENT-SAVED-AS-HURT-74.md),
  [the health page](../../ACTOR_HEALTH.md)).
- **A fight lowers an actor's magicka and fatigue.** The Damage Magicka and Damage Fatigue effects lower them, and a
  Damage Attribute of under 15 a second takes points. Made and tested, not seen in play yet (v0.0.74-dev9;
  [MAGIC-ACTOR-MAGICKA-NOT-LOWERED-74](../../bugs/MAGIC-ACTOR-MAGICKA-NOT-LOWERED-74.md),
  [MAGIC-DAMAGE-ATTRIBUTE-SHORT-74](../../bugs/MAGIC-DAMAGE-ATTRIBUTE-SHORT-74.md)).
- **Paralyze holds a fighter.** Seen in play on the v0.0.74-dev6 image
  ([MAGIC-PARALYZE-DOES-NOT-HOLD-72](../../bugs/MAGIC-PARALYZE-DOES-NOT-HOLD-72.md)). Divine and Almsivi Intervention act
  by the original's rule and Telekinesis by the effect's magnitude: made and tested, not seen in play yet (v0.0.74-dev7).
- **Every spell of the three masters is in the spell table.** 286 spell rows that the build left out are in it
  (v0.0.74-dev8; [SPELLS-NOT-NAMED-LEFT-OUT-OF-BUILD-74](../../bugs/SPELLS-NOT-NAMED-LEFT-OUT-OF-BUILD-74.md)). Made and
  tested, not seen in play yet.
- **Rest and wait name what ended them,** and `dbg events` lists the message boxes, the dialogue and the attacks that
  happened (v0.0.74-dev8; [the resting page](../../RESTING.md)). Made and tested, not seen in play yet.
- **The player's own bow, crossbow and thrown weapon are on the fight's sheet.** A shot is rolled with Marksman and scores
  the weapon's damage and not a bare-handed blow's; melee reaches a low creature with a "Melee hits" setting; the weapon
  skills are trained by every blow that passes the hit chance, a blocked blow included. The bow and the crossbow were seen
  in play on the v0.0.74-dev4 image, the thrown weapon was not; the rest is made and tested and not seen in play yet
  (v0.0.74-dev2 and dev4; [PLAYER-RANGED-SHOT-MISSING-70](../../bugs/PLAYER-RANGED-SHOT-MISSING-70.md),
  [PLAYER-MELEE-MISSES-LOW-CREATURE-73](../../bugs/PLAYER-MELEE-MISSES-LOW-CREATURE-73.md),
  [MELEE-BLOCKED-BLOW-NO-WEAPON-USE-74](../../bugs/MELEE-BLOCKED-BLOW-NO-WEAPON-USE-74.md),
  [PLAYER-FIRST-BLOW-STRUCK-TWICE-74](../../bugs/PLAYER-FIRST-BLOW-STRUCK-TWICE-74.md)).

### The werewolf

- **The werewolf has its own sounds and its claws strike once readied.** Its own equip, swing, hit and run sounds play, and
  the claws strike for the original's damage in first and third person. Seen in play on the v0.0.74-dev1 image
  ([WEREWOLF-PLAYER-NO-ATTACK-73](../../bugs/WEREWOLF-PLAYER-NO-ATTACK-73.md)).
- **The first-person view is the original's.** The wider view, the red overlay and the lower eye, the paws while sneaking,
  dark grey claws, the death camera on its first frame and `dbg drawlist`, which names the shape drawn at the death. Made and
  tested, not seen in play yet (v0.0.74-dev2 and dev3;
  [WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74](../../bugs/WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74.md),
  [WEREWOLF-FP-CLAWS-NOT-GREY-74](../../bugs/WEREWOLF-FP-CLAWS-NOT-GREY-74.md),
  [WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73](../../bugs/WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73.md)).

### Playing by script

- **The stats gym.** A debug training area (`dbg gym spawn`, `menu`, `run`, `jump`, `cast`, `stop`) that measures each skill
  and attribute against the original's numbers: a run lane, a jump spot, a casting station, a sparring ring for strike, take
  and block, a fall shaft that trains Acrobatics and a shooting line that trains Marksman. The sparring ring was seen in play
  on the v0.0.74-dev1 image against a mudcrab; its later fixes and the other stations are made and tested and not seen in
  play yet ([GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74](../../bugs/GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74.md),
  [GYM-RING-STRIKE-ENDS-AT-FIRST-KILL-74](../../bugs/GYM-RING-STRIKE-ENDS-AT-FIRST-KILL-74.md),
  [GYM-SHOOT-PARTNER-RESET-SHOTS-STOP-SHORT-74](../../bugs/GYM-SHOOT-PARTNER-RESET-SHOTS-STOP-SHORT-74.md)).
- **The dialogue command.** `dbg autodialogue` talks to a person in guided, explore and branch modes, scrolls the topic list
  and reaches the console whole with a colon in a step.
- **Walks that use things.** `dbg tp id` and `dbg interact` aim at the box the use key tests, stand where the use key
  focuses the object, go round an object, aim at a load door's use box, and stop beside a low target; the item under the
  view takes the focus. `dbg interact` reads the notice a use raises and the effect it adds
  ([INTERACT-ROUTE-WALKS-ONTO-LOW-TARGET-74](../../bugs/INTERACT-ROUTE-WALKS-ONTO-LOW-TARGET-74.md),
  [DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74](../../bugs/DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74.md),
  [DBG-INTERACT-NOTICE-READS-NOTHING-74](../../bugs/DBG-INTERACT-NOTICE-READS-NOTHING-74.md)).
- **Macros and the main quest.** The main quest's opening and its road to the rank of Blades Apprentice run as seven
  automated rungs, each from the save before it, and all passed in play on the v0.0.74-dev5 image; a macro library ran in
  play on the v0.0.74-dev4 image (17 of its 20 entries passing); the main quest's third dream and its walked road passed in
  play on the v0.0.74-dev7 image, and the road to Huleeya failed in the thugs' fight. A tries ledger keeps every run, with a
  page of outcomes for each quest ([the macro pages](../../macros/README.md)).
- **The casting tracker.** The spells, powers and scrolls of the three masters (924 spells, 20 powers and 134 scrolls) are
  checked by automated runs, 52 batches of which ran in play on the v0.0.74-dev6 image: of the spells 49 passed, 263 failed,
  611 could not be measured and 1 was not tried; of the scrolls 12 passed and 10 failed; of the powers 2 passed and 2 failed
  ([the casting page](../../MAGIC_CASTING.md), [the effects page](../../MAGIC_EFFECTS.md)).
- **The MWScript tracker.** 1,207 scripts measured, 1,066 of them run, 8 adaptations and 133 inert.
- **Toolkit.** A Live Feed page (made and tested, not seen in play yet).

## Fixed

- **The shooting line's shots** strike the partner put back after a kill, and no extra shot leaves at its end
  ([GYM-SHOOT-LINE-END-EXTRA-SHOT-74](../../bugs/GYM-SHOOT-LINE-END-EXTRA-SHOT-74.md)).

## Made and tested, not seen in play yet

These changes are in the release and pass their tests; they have not been seen in play yet, so the register keeps them
open until they are.

- **The stats gym puts back a partner that lies dead** before the next station starts, so a station's fight always
  starts ([GYM-RING-DEAD-PARTNER-74](../../bugs/GYM-RING-DEAD-PARTNER-74.md)); its seed command now fixes the fights'
  rolls too, so a seeded gym run repeats its fights
  ([GYM-SEED-NOT-COMBAT-DICE-74](../../bugs/GYM-SEED-NOT-COMBAT-DICE-74.md)).
- **Console words and steps reach their command.** A sub-word route is no longer dropped, an equals sign or a colon in an
  automated dialogue step reaches the command, and the debug script's line condition survives a load
  ([DBG-SUBWORD-ROUTE-DROPPED-62](../../bugs/DBG-SUBWORD-ROUTE-DROPPED-62.md),
  [AUTODIALOGUE-STEP-EQUALS-REFUSED-74](../../bugs/AUTODIALOGUE-STEP-EQUALS-REFUSED-74.md),
  [DBGSCRIPT-WAITFOR-LINE-LOST-IN-LOAD-74](../../bugs/DBGSCRIPT-WAITFOR-LINE-LOST-IN-LOAD-74.md),
  [EXEC-WAITFOR-REPLY-LOST-IN-LOAD-73](../../bugs/EXEC-WAITFOR-REPLY-LOST-IN-LOAD-73.md)).
- **The use key talks again at once** after a conversation window, and a door's use survives a long frame
  ([TALK-USE-LOCKOUT-4S-SILENT-74](../../bugs/TALK-USE-LOCKOUT-4S-SILENT-74.md),
  [TALK-IGNORED-4S-AFTER-WINDOW-74](../../bugs/TALK-IGNORED-4S-AFTER-WINDOW-74.md),
  [INTERACT-DOOR-WINDOW-LONG-FRAME-74](../../bugs/INTERACT-DOOR-WINDOW-LONG-FRAME-74.md)).
- **An automated fight asks the blow's own target rule** before a swing, so it no longer swings through an ally
  ([FIGHTALL-SWINGS-THROUGH-ALLY-74](../../bugs/FIGHTALL-SWINGS-THROUGH-ALLY-74.md),
  [FIGHTALL-ALLY-IN-LINE-STALL-74](../../bugs/FIGHTALL-ALLY-IN-LINE-STALL-74.md)).
- **A wander is centred where the actor stands,** not where it was placed
  ([AIWANDER-CENTRE-AT-SPAWN-NOT-HERE-74](../../bugs/AIWANDER-CENTRE-AT-SPAWN-NOT-HERE-74.md)).
- **The chances of picking a lock and disarming a trap near 0** are worked out in single precision
  ([GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74](../../bugs/GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74.md)).
- **The recorder** accepts a macro name with a slash, a recorded sample runs by its own steps, and a forced error line no
  longer fails a smoke run ([RECORDER-MACRO-NAME-SLASH-REFUSED-74](../../bugs/RECORDER-MACRO-NAME-SLASH-REFUSED-74.md),
  [RECORDED-SAMPLE-RUN-BY-ITS-STEPS-74](../../bugs/RECORDED-SAMPLE-RUN-BY-ITS-STEPS-74.md),
  [SMOKE-FORCED-ERROR-LINES-FAIL-RUN-74](../../bugs/SMOKE-FORCED-ERROR-LINES-FAIL-RUN-74.md)).

## Changed

- The debug screen, console and help carry the new commands (`dbg gym`, `dbg autodialogue`, `dbg actorstate`, `dbg events`,
  `dbg drawlist`, `dbg combat`, `dbg pointer`); the list is in [the console commands page](../../AMIWIND_CONSOLE_COMMANDS.md).
- The dialogue window's topic colours come from palette entries reserved for them
  ([DIALOGUE-LINK-CHOICE-COLOURS-74](../../bugs/DIALOGUE-LINK-CHOICE-COLOURS-74.md) stays open).
- The journal's events are written as lines the automated runs can read.

## Builder and tools

- The build's engine stage and the test shards are balanced better
  ([BUILD-ENGINE-STAGE-UNDERUSED-73](../../bugs/BUILD-ENGINE-STAGE-UNDERUSED-73.md),
  [CI-TEST-SHARDS-UNBALANCED-73](../../bugs/CI-TEST-SHARDS-UNBALANCED-73.md)); a reuse build no longer runs two engine jobs
  at once ([BUILD-ENGINE-TWO-JOBS-IN-REUSE-BUILD-74](../../bugs/BUILD-ENGINE-TWO-JOBS-IN-REUSE-BUILD-74.md)).
- The gate may leave the release documents' checks to the kit
  (`config/release-document-checks.json`).
- The main quest chart holds 104 journals and 366 indexes, and the trackers read the original's data.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this release

The checklists of [v0.0.74-dev1](RELEASE-v0.0.74-dev1.md#in-game-checklist-for-this-snapshot) to
[v0.0.74-dev9](RELEASE-v0.0.74-dev9.md#in-game-checklist-for-this-snapshot) stand; the commands and places of each item
are in the checklist of the snapshot that made it. Switch on the developer commands first (`developer 1`). Parts seen in
play are said above; the rest has not been seen in play on a release image:

- **Alchemy.** The inventory's key line says Drink, Eat or Alchemy for the item; any apparatus opens the alchemy window; a
  potion can be named, and Create with several ingredients asks how many to make.
- **Company.** A companion within reach goes through a load door with the player and keeps following; a summoned creature
  attacks the one who struck its summoner; a hurt fighter drinks a potion it carries, and one with an enchanted ring uses
  it; give a person armour or clothing and it puts it on.
- **Effects in a fight.** Cast a Damage Magicka or Damage Fatigue spell on a fighting character: its magicka or fatigue
  falls.
- **Bound items.** A character that casts a Bound spell on itself holds the bound weapon at once.
- **Fights and rests.** A fight starts from the character's real health; a rest names what ended it.
- **The werewolf.** In first person: the view, the paws while sneaking and the grey claws.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The Known lists of [v0.0.74-dev9](RELEASE-v0.0.74-dev9.md#known-in-this-build) and the snapshots before it, and of
[v0.0.73](RELEASE-v0.0.73.md#known-in-this-build), stand, except where a change above is said. Still open, among others:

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
- **Hair and faces:** hair colour is not drawn on some heads, a face texture is broken in Balmora, a head's floor is dropped
  silently and a flat panel stands beside some heads
  ([NPC-HAIR-COLOUR-NOT-DRAWN-73](../../bugs/NPC-HAIR-COLOUR-NOT-DRAWN-73.md),
  [NPC-FACE-TEXTURE-BROKEN-BALMORA-73](../../bugs/NPC-FACE-TEXTURE-BROKEN-BALMORA-73.md),
  [NPC-HEAD-FLOOR-DROPPED-SILENTLY-72](../../bugs/NPC-HEAD-FLOOR-DROPPED-SILENTLY-72.md),
  [NPC-FLAT-PANEL-BESIDE-HEAD-72](../../bugs/NPC-FLAT-PANEL-BESIDE-HEAD-72.md)).
- **The dialogue window's hover colours and its link colours are not seen in play**
  ([DIALOGUE-HOVER-COLOURS-MISSING-73](../../bugs/DIALOGUE-HOVER-COLOURS-MISSING-73.md),
  [DIALOGUE-LINK-CHOICE-COLOURS-74](../../bugs/DIALOGUE-LINK-CHOICE-COLOURS-74.md)).
- **The werewolf:** the refusal sounds and quick keys are missing, the claws are cut back, and the death shows the
  normal body
  ([WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69](../../bugs/WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69.md),
  [WEREWOLF-FP-CLAWS-CUT-BACK-74](../../bugs/WEREWOLF-FP-CLAWS-CUT-BACK-74.md),
  [WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73](../../bugs/WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73.md)).
- **The body does not show bound armour** on the beast races, and the bound helm and boots are open in the magic table.
- **A weapon's enchantment is not cast on a strike, and the condition of a person's gear is not kept**
  ([WEAPON-STRIKE-ENCHANT-NOT-CAST-61](../../bugs/WEAPON-STRIKE-ENCHANT-NOT-CAST-61.md),
  [NPC-GEAR-CONDITION-NOT-KEPT-73](../../bugs/NPC-GEAR-CONDITION-NOT-KEPT-73.md)).
- **The console's AddItem on a person other than the player refuses an item that no actor carries and no script
  names** ([CONSOLE-ADDITEM-ACTOR-UNLISTED-ITEM-74](../../bugs/CONSOLE-ADDITEM-ACTOR-UNLISTED-ITEM-74.md)).
- **Several sounds do not play yet;** the entries are in [the register](../../BUGS.md).
- **The Dwemer puzzle box in Arkngthand, Cells of Hollow Hand cannot be focused with the use key,** and the debug screen
  report does not list the death box
  ([ARK-PUZZLE-BOX-NO-FOCUS-74](../../bugs/ARK-PUZZLE-BOX-NO-FOCUS-74.md),
  [DBG-SCREEN-NO-DEATH-BOX-74](../../bugs/DBG-SCREEN-NO-DEATH-BOX-74.md)).
- **Hinged doors:** the debug walk to a hinged door aims at the hinge's box and cannot name its map
  ([DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74](../../bugs/DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74.md),
  [DBG-GOTO-HINGED-DOOR-NAMED-MAP-74](../../bugs/DBG-GOTO-HINGED-DOOR-NAMED-MAP-74.md)).
- **The quest roads to Huleeya, Addhiranirr and Duvianus are not run through on this build,** and most of the casting
  tracker's results are open.

  **Correction, 18 December 2026.** The roads to Huleeya, Addhiranirr and Duvianus were run through on the release image
  itself (build b4c5ce1, 17 December 2026): main quest rungs 10 to 14 passed in play in the automated runs, 10 Mehra Milo
  to Huleeya, 11 Huleeya to Addhiranirr, 12 Addhiranirr to Caius's report, 13 Caius's report to Zainsubani and 14
  Zainsubani to the Urshilaku orders. The line above is left as it shipped; the casting tracker's results are still mostly
  open.
- **The builder:** the method table rekeys stages, a flora check fails on the index order, and the console's frame rate
  is low
  ([BUILD-METHOD-TABLE-REKEYS-STAGES-73](../../bugs/BUILD-METHOD-TABLE-REKEYS-STAGES-73.md),
  [BUILD-FLORA-CHECK-INDEX-ORDER-FAIL-73](../../bugs/BUILD-FLORA-CHECK-INDEX-ORDER-FAIL-73.md),
  [CONSOLE-UP-FRAME-RATE-LOW-73](../../bugs/CONSOLE-UP-FRAME-RATE-LOW-73.md),
  [DEV-KIT-REGISTER-DOCS-STALE-72](../../bugs/DEV-KIT-REGISTER-DOCS-STALE-72.md)).

The entries carried from v0.0.72 and v0.0.73 are in the Known list of
[v0.0.73](RELEASE-v0.0.73.md#known-in-this-build).
