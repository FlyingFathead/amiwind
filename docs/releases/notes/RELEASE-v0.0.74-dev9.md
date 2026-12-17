# AmiWind v0.0.74-dev9 (in development)

_Last updated with AmiWind v0.0.74-dev9 (16 December 2026)._

Development snapshot, 16 December 2026, in development. Running on CHIM Engine v0.2.2. Previous snapshot:
[v0.0.74-dev8](RELEASE-v0.0.74-dev8.md). Previous release: [v0.0.73: Enchant, Automate And Repair](RELEASE-v0.0.73.md).

The ninth development snapshot of v0.0.74. It lowers an actor's magicka and fatigue by the effects of a fight and lets a
Damage Attribute under 15 a second act, names each item's use in the inventory's key line and opens the alchemy window
from every apparatus, lets a potion be named and made several times over, makes a summoned creature fight its summoner's
foes, lets a caster wear its bound items at once, gives every person the armour and clothing it is given and starts it
in what the original puts on it, makes fighters drink the potions they carry and use their enchanted items with one
combat decision per reaction as the original weighs them, carries a follower through a load door to the player's side
with its follow still running, and ends a script's travel that stops just short of its target as the original does. It
also carries the repairs the automated runs of the previous snapshot called for and a record of why a script package
ended. Each change is tested and gated and listed below, each with what is seen in play of it. Its emulator presets,
`AmiWind-v0.0.74-dev9-FS-UAE.fs-uae` and `AmiWind-v0.0.74-dev9-WinUAE.uae`, both start with 32 MB of Fast RAM, which the
game needs.

Whether a change has been seen in play comes from the bug tracker's own records, the tries ledgers and the casting
tracker: a change with a recorded test session in the emulator says so, and every other change is not yet seen in
play; every change of this snapshot is not yet seen in play, and each change below says so.

## New since v0.0.74-dev8

- **An actor's magicka and fatigue are lowered by the effects of a fight, and a short Damage Attribute acts.** An effect
  that acts each second on another actor in a fight changed only the actor's record, which the next frame's store of its
  fight sheet wrote over, so a Damage or an Absorb of its magicka or fatigue took nothing and the end of a Drain gave
  nothing back
  ([MAGIC-ACTOR-MAGICKA-NOT-LOWERED-74](../../bugs/MAGIC-ACTOR-MAGICKA-NOT-LOWERED-74.md)). Each actor's effects now
  step after the frame's store and what they change reaches the sheet; a Damage stops at 0 and a Drain may go below it, as
  in the original. A Damage Attribute or Damage Skill took its magnitude times the frame's seconds, rounded to a whole
  point every frame, so one under 15 a second took nothing at 30 frames a second; the parts of a point now build up on the
  effect and act as whole points, a Restore Attribute or Skill alike, and a damage takes at most what the value has
  ([MAGIC-DAMAGE-ATTRIBUTE-SHORT-74](../../bugs/MAGIC-DAMAGE-ATTRIBUTE-SHORT-74.md)). The casting tracker judges what the
  partner lost by the original's resistance rules, lowers a value before it casts a Restore, gives the disease before a
  cure, judges the losses of one value together and never past what it had, and reads a short effect 1 second after its
  cast; two retry batches cast again the 35 casts whose effect rows the previous runs left failed
  ([the casting tracker](../../MAGIC_CASTING.md), [the magic effects](../../MAGIC_EFFECTS.md)). Made and tested, not seen
  in play yet.
- **The key line names each item's use, every apparatus opens the alchemy window, and a potion can be named and made
  again.** The inventory's key line, the right button's menu, the count box's question and the information box's button
  now say Drink for a potion, Eat for an ingredient and Alchemy for a piece of apparatus, from one word table, where the
  key line and the information box said Use for all three; every apparatus record of
  the base game, the skooma pipes included, opens the alchemy window. The alchemy window has a name box filled with the
  suggested name, which the player types over; the made potion keeps its name in the inventory, the information box, the
  drink notice and the saved game, and Create with an empty name is refused with the game's own line. When the chosen
  ingredients make more than one potion, Create opens the inventory's count box and makes that many one after the other,
  each with its own roll, and the slots keep their ingredients so Create again makes more while they last. The ingredient
  list draws each ingredient's picture beside its name; the window's state grows by 112 bytes while it is open
  ([the alchemy page](../../ALCHEMY.md), [the inventory page](../../INVENTORY.md)). Made and tested, not seen in play yet.
- **A summoned creature fights its summoner's foes.** A summoned creature fights for its summoner by the original's
  rule: the summoner keeps the first actor whose blow, shot or harmful spell reached it, or that it struck itself, and the
  summon fights that one at once; a summon of a character also takes the one its summoner fights once it sees and notices
  it. The record is dropped when that actor dies, leaves, ends its fight or is out of range, a summon never takes its
  summoner, and the player's blows and harmful spells on his own summon in no fight are friendly hits until the fourth. A
  summoning effect cast by a person or creature now calls up its creature in front of its caster, which follows the caster
  and goes when the effect ends, the caster dies or the caster leaves the loaded area; two of the eight summon slots are kept
  for the player's own. The magic table's 22 summoning rows are written again, 21 of them in the engine
  ([COMBAT-SUMMON-ALLY-62](../../bugs/COMBAT-SUMMON-ALLY-62.md), [CREATURE-SUMMONED-62](../../bugs/CREATURE-SUMMONED-62.md),
  [the magic effects](../../MAGIC_EFFECTS.md)). A macro checks it in the stats gym with a scamp against a mudcrab. Made
  and tested, not seen in play yet.
- **A caster wears its bound items at once and its own again at the end, and a fighter back from werewolf form takes them
  up.** A person or creature that casts a Bound spell on itself equips the bound item in the first slot of its kind as the
  original does; its record answers the bound item as worn and its own piece in that slot as not until the item goes. In a
  fight the bound weapon goes into the hand at once, a bound bow only with arrows, and the own weapon is drawn again when
  it ends; bound armour counts on the fight sheet and a bound shield is the shield it blocks with. A fighter in werewolf
  form keeps its claws and its sheet aside, and weighs and wears a bound item given or taken meanwhile when it is back in
  its own form ([MAGIC-BOUND-ITEMS-NOT-GIVEN-72](../../bugs/MAGIC-BOUND-ITEMS-NOT-GIVEN-72.md), [the actor
  state](../../ACTOR_STATE.md)). The body does not show bound armour yet, and the beast races and the bound helm and
  boots stay open in the magic table. A macro for the gym's tour checks it in play. Made and tested, not seen in play yet.
- **A person puts on the armour and clothing it is given, and starts in what the original puts on it.** Armour or clothing
  added to a person (a script's or a conversation's `AddItem`, the console's, a companion's share) chooses its whole set
  again from what it carries by the original's rule: the weapon of its best weapon skill, armour above its unarmoured
  rating and better than the slot's piece, clothing by its value, no head or foot part for a beast race, a ring on both
  hands; never the player, a creature or a werewolf. A script's `RemoveItem` takes worn copies first, and a merchant offers
  and sells only its spare copies ([MWSCRIPT-ADDITEM-NO-EQUIP-68](../../bugs/MWSCRIPT-ADDITEM-NO-EQUIP-68.md)). The set a
  person starts the game wearing is now the original's own choice from its list, made by the builder with the same rule:
  before, a person started in the pieces of its fight sheet only, wore none of its clothes, and a merchant offered the
  clothing it wore. The builder's rule and the engine's agree on all 3,041 persons of the three masters, 214 of which
  start in other armour than their sheet; the table's size is unchanged, and a saved game of the build before loads with
  every person in its start set. A fight throws the rounds of the weapon its sheet holds, not of the worn marks: 68 of the
  masters' persons whose sheet holds a bow, a crossbow or a thrown weapon start with another weapon, and such a thrower
  threw nothing or another kind of dart. Made and tested, not seen in play yet.
- **Fighters drink the potions they carry and use their enchanted items.** A fighting character or creature weighs each
  potion it carries at each of its reactions while it is ready for its next action, by the rating the original gives a
  potion, and drinks the best one when it rates at least as high as the weapon in its hand and the spell it chose; the
  potion leaves its record, its effects land on the drinker and the Drink sound plays. A fighter weighs its Cast When Used and Cast Once items
  with its potions as well: a scroll as its effects rate, a worn item with charge left a little higher, and the best of
  them is used when it rates above the potion, the weapon and the spell, from its range with the target in sight, the
  charge spent at the release. `dbg combat potions on|off`
  and `dbg combat items on|off` switch them and the combat readout counts them. Two macros check them in the stats gym.
  Made and tested, not seen in play yet.
- **One combat decision per reaction, as the original weighs them.** A fighting character weighs its next action once per
  reaction (a quarter of a second, give or take a tenth), after the last action's wait: its potions and magic items, the
  weapon in its hand, its spells and the flight in one weighing, each taking over only by a rating above all before it. An
  action starts only when the target is within its range and in sight, tested every half second; a spell or item chosen out
  of its range makes the fighter close in to that range without swinging, and fighters turn toward their target at a
  limited rate and act only when facing it. Spells, potions and magic items are used against any enemy, not only the
  player. A character's spell cost now comes off its fight sheet too, so a fighting caster runs out of magicka
  ([NPC-CAST-MAGICKA-NOT-PAID-66](../../bugs/NPC-CAST-MAGICKA-NOT-PAID-66.md)). A creature waits its own attack delay, a
  person its own, each with the original's roll added; the attack line is said only when a cast's first effect is on a
  target, and a shot says it too. The attack delay counts down only at the reactions that find the fighter ready to
  attack, so the next swing waits the whole delay
  ([COMBAT-ATTACK-DELAY-CUT-BY-THINK-74](../../bugs/COMBAT-ATTACK-DELAY-CUT-BY-THINK-74.md), recorded as fixed in source
  in v0.0.74-dev9). At each reaction a fighter also asks whether it can fight its target at all: a water creature does not
  go after a player on land, nor does anyone after a player hidden by magic that it does not notice, a land creature does
  not follow a swimming or levitating target out of reach, and when it cannot, the fight ends or the fighter flees by the
  original's order. `dbg combat` counts the weighings, sight tests, turns, closing steps, delays and the reasons a fighter
  could not fight ([the combat page](../../COMBAT.md)). Made and tested, not seen in play yet.
- **A follower carried through a load door arrives on the player's side and keeps following.** A follower was put 40 units
  straight behind the player, which for a load door's destination could lie past the door, and its kept follow was
  started again as a new one, so it waited for a target in reach and stood where it arrived: in the main quest Huleeya
  stayed in the Lower Waistworks and her quest stopped at its stage
  ([FOLLOWER-STANDS-AFTER-DOOR-74](../../bugs/FOLLOWER-STANDS-AFTER-DOOR-74.md)). A follower now stands 40 units out where
  a person's body fits on a floor within a step of the player's feet with no wall or door between: behind, else beside,
  else ahead, else on the player's own spot; and a follow that had started goes on at once after a door or a load, with its
  remaining hours and final point, while one that never started still waits for its start. A follow also starts with its
  target near and in sight eye to eye, the line running from each box's middle plus 0.9 of its half height, where it ran
  from the follower's feet to the player's middle, so a counter or a low step between them no longer keeps it from starting
  ([FOLLOW-START-SIGHT-FROM-FEET-74](../../bugs/FOLLOW-START-SIGHT-FROM-FEET-74.md), recorded as fixed in source in
  v0.0.74-dev9). Made and tested, not seen in play yet.
- **A scripted travel that stops just short of its target ends after two seconds near it, and each package end names its
  reason.** As in the original, a travel is done once its actor has stood near the target for two seconds: its distance in
  the plane, less half its height, within 64 original units or the frame's step if that is longer. Before, a target the walk
  could not reach exactly ended the travel only when the stuck steps ran out, which a walk sliding along a shelf or a wall
  may never do, and a wait for ground that had none was not counted and could run for ever
  ([NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74](../../bugs/NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74.md)). In diagnostics only,
  every travel, follow and escort end is counted by its reason (arrived, near its target long enough, stuck, interrupted,
  out of waits for its ground, its hours run out), the actor trace prints an end line with it, and each script travel's
  record names the actor, the script and quest that ordered it, the dialogue answer where there was one, the target, the
  distance left and what the original's ending rule would have decided on the same walk. A second query of an actor's death
  was merged as superseded: every death test on an actor that is not the player asks the line's one reading of it, and a
  source check refuses a new comparison of an entity's health with 0 or 1. Made and tested, not seen in play yet.
- **The debug use command reads a notice and a new magic effect on the player.** A use whose only result was a notice (a
  script's message box without buttons, which the game shows as a fading notice) read "failed: nothing happened": the Stone
  of Erlendr gave its gift of speed and the run failed
  ([DBG-INTERACT-NOTICE-READS-NOTHING-74](../../bugs/DBG-INTERACT-NOTICE-READS-NOTHING-74.md), recorded as fixed in
  source in v0.0.74-dev9). The watch after a use now counts the notices shown and the player's active magic effects: a
  notice is the outcome when nothing else changed and follows another outcome after "also", and a new effect is told with
  its name, magnitude and seconds. Neither ends the watch, so a window, another scene, an item or a door within the 4
  seconds is still the outcome ([the console commands](../../AMIWIND_CONSOLE_COMMANDS.md)). Made and tested, not seen in
  play yet.
- **The previous snapshot's automated entries brought to their causes.** The nine entries of that run that failed were
  traced: god mode turned on before a New Game reset that turns it off, a run that ended outside play, a test aid's forced
  error lines failing a run, the recorder's macro names with a slash refused as unknown commands, a recorded macro that
  had no save to start from, and one wait that fell across a part cut. The debug route now takes the slash for the
  recorder ([RECORDER-MACRO-NAME-SLASH-REFUSED-74](../../bugs/RECORDER-MACRO-NAME-SLASH-REFUSED-74.md)), the macro library
  runs a recorded macro without a save as the recorder's repeat from where the player stands
  ([RECORDED-SAMPLE-RUN-BY-ITS-STEPS-74](../../bugs/RECORDED-SAMPLE-RUN-BY-ITS-STEPS-74.md)), the smoke leaves a test aid's
  forced error lines out of the engine's
  ([SMOKE-FORCED-ERROR-LINES-FAIL-RUN-74](../../bugs/SMOKE-FORCED-ERROR-LINES-FAIL-RUN-74.md)), and the macro library's
  check now refuses a debug word its route refuses, god mode turned on before a New Game and never after it, a wait for a
  line that opens a part after a command or another wait, a wait for the console's own echo text with a character it
  splits off, and a fight limit outside the range the engine takes. The gym's security try is logged as its expected
  outcome ([GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74](../../bugs/GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74.md)). Tools
  of the tests; not changes of the game.
- **The quest runs.** Save and reload probes of the main quest step of Mehra Milo, each from the waypoint save, ask what a
  resident's walk does across a save, a load and a cell return; her cell return keeps its goto and the wait for it in one
  part of 64 steps. Huleeya's second talk waits out the use key's 4 seconds after a conversation opened. Test runs of this
  work on the earlier images passed: Caius's orders for the three Vivec informants on the v0.0.74-dev5 image, and Mehra
  Milo's rung and her walk probe on the v0.0.74-dev7 image, both at 32 MB Fast RAM; they are runs of the previous images,
  not of this snapshot.
- **The register.** The entries named above are in the [bug tracker](../../BUGS.md) with the state it holds on this line:
  eight are recorded as fixed in source in v0.0.74-dev9 (the attack delay, the debug use command's notice, the follow
  start's sight, the gym's security try, the alchemy window test linking again, the recorder's slash, the recorded
  sample's run and the smoke's forced error lines), and the others named above are open, the change made and tested and not
  seen in play yet.

After the version commit of this snapshot the line also holds a repaired shadowed local in the actor status, the CHIM and
dialogue feature pages, the console commands page and the progress block written again, and the MWScript tracker measured
for v0.0.74-dev9 against the v0.0.74-dev8 image: of 1,207 scripts, 1,066 run as scripts, 8 are AmiWind adaptations, 133
are inert and none misses a function ([the MWScript features](../../MWSCRIPT_FEATURES.md)). That is a measurement, not a
change of the game.

### Work in progress

These are plans, not changes; none of them is in this snapshot.

- **The automated playthroughs in the game:** the main quest past the rungs walked in play, and the seen-in-play sweep of
  this snapshot's work in the automated runs.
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
[v0.0.74-dev6](RELEASE-v0.0.74-dev6.md#in-game-checklist-for-this-snapshot),
[v0.0.74-dev7](RELEASE-v0.0.74-dev7.md#in-game-checklist-for-this-snapshot) and
[v0.0.74-dev8](RELEASE-v0.0.74-dev8.md#in-game-checklist-for-this-snapshot) stand. Switch on the developer commands
first (`developer 1`). Each part below is made and tested and is not yet seen in play:

- **Effects in a fight.** Cast a Damage Magicka or Damage Fatigue spell on a fighting character: its magicka or fatigue
  falls, and a Damage Attribute of under 15 a second takes points.
- **Alchemy.** The inventory's key line says Drink, Eat or Alchemy for the item; any apparatus opens the alchemy window; a
  potion can be named, and Create with several ingredients asks how many to make.
- **Summons.** A summoned creature attacks the one who struck its summoner.
- **Bound items.** A character that casts a Bound spell on itself holds the bound weapon at once and its own again when
  the spell ends.
- **Clothes.** Give a person armour or clothing: it puts it on; a merchant's own clothes are not for sale.
- **Fighters.** A hurt fighter drinks a potion it carries, and one that carries an enchanted ring uses it.
- **Followers.** A companion within reach goes through a load door with the player, arrives beside the player and keeps
  following.
- **Travel.** A scripted walk to a target it cannot reach exactly ends once the walker has stood near it for two seconds.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The Known list of [v0.0.74-dev8](RELEASE-v0.0.74-dev8.md#known-in-this-build), which carries those of
[v0.0.74-dev7](RELEASE-v0.0.74-dev7.md#known-in-this-build), [v0.0.74-dev6](RELEASE-v0.0.74-dev6.md#known-in-this-build),
[v0.0.74-dev5](RELEASE-v0.0.74-dev5.md#known-in-this-build), [v0.0.74-dev4](RELEASE-v0.0.74-dev4.md#known-in-this-build),
[v0.0.74-dev3](RELEASE-v0.0.74-dev3.md#known-in-this-build), [v0.0.74-dev2](RELEASE-v0.0.74-dev2.md#known-in-this-build),
[v0.0.74-dev1](RELEASE-v0.0.74-dev1.md#known-in-this-build) and [v0.0.73](RELEASE-v0.0.73.md#known-in-this-build) whole,
stands, except for what this line changed: a follower carried through a load door, a travel that stops short of its
target, a fighter's potions and enchanted items, a summon's foes, a person's armour and clothing and the attack delay are
changed in source and not seen in play yet, and the attack delay, the follow start's sight and the debug use command's
notice are recorded as fixed in source in v0.0.74-dev9. New in this snapshot:

- **The body does not show a bound armour piece yet,** and the beast races and the bound helm and boots are open in the
  magic table.
- **The road to Huleeya, and the roads to Addhiranirr and Duvianus,** are not run in play on this snapshot; the changes
  to followers, travel and fights above are for them and are not seen in play.
- **The casting tracker's results are mostly open** as in the previous snapshot: the effect table's partial and missing
  rows name each gap.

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
  from v0.0.72, is in the Known list of [v0.0.74-dev8](RELEASE-v0.0.74-dev8.md#known-in-this-build) and in the [bug
  tracker](../../BUGS.md).
