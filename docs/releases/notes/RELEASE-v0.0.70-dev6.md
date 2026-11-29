# AmiWind v0.0.70-dev6 (in development)

_Last updated with AmiWind v0.0.70-dev6 (29 November 2026)._

Development snapshot, 29 November 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.69: Fix The World After You Put It Together](RELEASE-v0.0.69.md). Previous snapshot:
[v0.0.70-dev5](RELEASE-v0.0.70-dev5.md).

The sixth snapshot of v0.0.70 (title to come). The player shoots: a bow, a crossbow or a thrown weapon looses its round,
with arrows and bolts equipped in a slot of their own from the inventory. Archers shoot at the actor they fight, their
shots fly through everyone else on the way, and people and creatures fight more as the original does: they swing from
their weapon's whole reach, block in the middle of a swing and with a creature's shield, step aside in their weapon's
stance, show a swing's strength in its wind-up, go on with their swing when struck, get up at the end of a knockout and
are knocked down by a blow's damage before armour. A creature aims with its Combat value and the attack it shows is the
one that lands, a thrown weapon flies at its own speed, and the player's first blow is a critical strike only on
someone who does not notice him. Every person and the player's body in third person shield their faces facing into an
ash storm, a blight storm or a blizzard, the rain can be drawn as the original's faint streaks and, with the falling
weather on, the blizzard's snow falls at the original's speed. A trapped door's box says Trapped, the regenerations in
a character's own spell list act, the Seyda Neen guard's walks start where he stands, and a companion has a Companion
Share entry with its share window. The emulator presets, `AmiWind-v0.0.70-dev6-FS-UAE.fs-uae` and
`AmiWind-v0.0.70-dev6-WinUAE.uae`, both start with 32 MB of Fast RAM, which the game needs. None of the changes below
has been seen in play yet: each is fixed in the source, covered by tests and the gate of its commit, and still to be
seen in play. The checklist lists what to look at.

## New since v0.0.70-dev5

### The player's shot

- **The player shoots a bow, a crossbow or a thrown weapon.** The attack looses a round from the eye along the view, as
  fast as the draw was long (the attack button held), with the original's draw and release sounds. The round falls with
  the original's projectile gravity and strikes the first body on its path as the player's blow does: a resident not
  fighting starts its fight, the hit roll is by Marksman, the damage is the weapon's and the round's, and a hit trains
  Marksman. With no round of the weapon's kind the attack shoots nothing, as in the original. `dbg combat` counts the
  player's shots
  ([PLAYER-RANGED-SHOT-MISSING-70](../../bugs/PLAYER-RANGED-SHOT-MISSING-70.md);
  [combat](../../COMBAT.md)).
- **Arrows and bolts are equipped in the ammunition slot.** Equipping a stack puts all of it in the slot, the row says
  Equipped, the bow keeps the right hand, and another kind of arrow or bolt puts the first back in the pack. A thrown
  weapon is its own round, one off its stack. Each shot takes one round off the stack. The slot and the count are kept
  by a save
  ([INVENTORY-EQUIP-KINDS-NOT-YET-67](../../bugs/INVENTORY-EQUIP-KINDS-NOT-YET-67.md);
  [the ammunition slot](../../INVENTORY.md#the-ammunition-slot-v0070);
  [the first-person hands](../../FIRST_PERSON_HANDS.md)).

### Fighters

- **An archer shoots at any actor it fights, and its shot strikes only that one.** A person or creature with a bow,
  crossbow or thrown weapon, set against another actor, shoots at it from its place instead of striking it with the
  bow. Its shot flies on through every other actor on its path (the player when it fights someone else, other fighters,
  people and creatures in no fight), as the original's does; the player's own shots strike any actor they meet.
  `dbg combat` counts the shots that passed through an actor
  ([ACTOR-SHOTS-ONLY-AT-PLAYER-69](../../bugs/ACTOR-SHOTS-ONLY-AT-PLAYER-69.md),
  [ACTOR-SHOT-HITS-NON-TARGETS-70](../../bugs/ACTOR-SHOT-HITS-NON-TARGETS-70.md);
  [combat](../../COMBAT.md)).
- **The earlier rule stays selectable, and in it a stray shot hurts whoever it meets.** With `dbg combat shotpass off`
  (not saved) an actor's shot stops at the first body on its path, and one that meets a person or creature in no fight
  hurts it: the health stays on its record, it can die of it, it counts as attacked for the scripts and says a hit
  line, and it does not take up the fight
  ([SHOT-STRAY-ACTOR-NO-DAMAGE-70](../../bugs/SHOT-STRAY-ACTOR-NO-DAMAGE-70.md)).
- **A shot flies by the original's numbers.** A thrown weapon flies at 300 to 1,000 units a second by the draw (a bow's
  or crossbow's round at 400 to 3,000), an actor aims straight at its target, so a weak shot falls short of a far one,
  and a shot flies until it meets a body or the world (one far from the player is cleared) instead of ending after five
  seconds. `dbg combat shotaim raised` (not saved) aims above the target by the drop, as before
  ([ACTOR-SHOT-FLIGHT-NUMBERS-69](../../bugs/ACTOR-SHOT-FLIGHT-NUMBERS-69.md)).
- **A fighter swings from its weapon's whole reach.** It no longer steps in to 80 % of the reach first, so a spear or
  staff fighter stops at the original's distance
  ([ACTOR-SWING-FROM-80-PERCENT-REACH-69](../../bugs/ACTOR-SWING-FROM-80-PERCENT-REACH-69.md)).
- **Blocking follows the original.** A person or creature can block in the middle of its own swing (the swing goes on and
  its blow still lands), the block's clip plays from its start, after the blow, and the next attack may start under
  it. A creature with a weapon and a shield (golden saints, goblins, rieklings, skeleton champions) blocks with the
  shield
  ([ACTOR-BLOCK-RULES-DIFFER-69](../../bugs/ACTOR-BLOCK-RULES-DIFFER-69.md),
  [CREATURE-SHIELD-NEVER-BLOCKS-69](../../bugs/CREATURE-SHIELD-NEVER-BLOCKS-69.md)).
- **The side step shows the weapon's stance.** In a fight the sideways run is the original's, with the weapon raised as
  in its idle (`runleft1h`, `runright2w`, `runlefthh`), not the walk with the arms hanging
  ([ACTOR-SIDE-STEP-NO-STANCE-69](../../bugs/ACTOR-SIDE-STEP-NO-STANCE-69.md);
  [the animation page](../../ANIMATION.md)).
- **A swing shows its strength.** The wind-up stops at the strength's point, the release skips more of its way for a
  weaker blow, the blow lands as the weapon strikes, and the follow-through is the small, medium or large one. A weak
  one-handed chop takes 0.5 seconds and a full one 1.25
  ([ACTOR-SWING-STRENGTH-NOT-SHOWN-69](../../bugs/ACTOR-SWING-STRENGTH-NOT-SHOWN-69.md);
  [the animation kit](../../ANIMKIT.md)).
- **A blow no longer cancels its victim's own swing.** A person struck in the middle of its own swing, shot or spell is
  staggered under it, and its attack goes on and lands; a creature in the middle of its attack is not staggered at all.
  Only a knockdown or a knockout stops an attack, as in the original
  ([ACTOR-HIT-CANCELS-OWN-ATTACK-69](../../bugs/ACTOR-HIT-CANCELS-OWN-ATTACK-69.md)).
- **A knockdown is weighed on the blow's damage before armour.** The blow still has to do damage through the armour,
  but the chance to knock its victim down comes from the damage before it, as in the original, so a well armoured
  fighter is knocked down as often as there
  ([COMBAT-KNOCKDOWN-AFTER-ARMOUR-69](../../bugs/COMBAT-KNOCKDOWN-AFTER-ARMOUR-69.md)).
- **A knocked-out fighter gets up over the end of its knockout clip.** Once its fatigue is back it stays down while the
  clip plays on to its end, the get-up, and stands only then, instead of snapping up
  ([ACTOR-KNOCKOUT-NO-GET-UP-69](../../bugs/ACTOR-KNOCKOUT-NO-GET-UP-69.md);
  [the animation kit](../../ANIMKIT.md)).
- **A creature aims with its Combat value.** Its chance to hit with its own attacks, its fists or a short blade comes
  from its Combat value, as in the original, no longer from its Stealth value, so a creature with a low Stealth value
  no longer misses far more often; its shots keep their Marksman
  ([CREATURE-HIT-CHANCE-STEALTH-VALUE-69](../../bugs/CREATURE-HIT-CHANCE-STEALTH-VALUE-69.md)).
- **A creature's shown attack is the one that lands.** A creature that attacks with its own attack groups rolls one of
  them, and the blow is that attack's (the first a chop, the second a slash, the third a thrust), landing as it strikes
  and timed by that attack's own clip
  ([CREATURE-ATTACK-PICTURE-DAMAGE-APART-69](../../bugs/CREATURE-ATTACK-PICTURE-DAMAGE-APART-69.md)).
- **The player's first blow is a critical strike only on someone who does not notice him.** The first blow or shot on
  a person or creature in no fight is a critical strike only when it fails the original's awareness check of the
  player (his sneaking, Chameleon and Invisibility against its Sneak, Agility, Luck and fatigue, easier from behind); a
  player who does not sneak is always noticed. With the combat readout on, a line says whether it noticed him
  ([COMBAT-OPENING-BLOW-ALWAYS-CRITICAL-69](../../bugs/COMBAT-OPENING-BLOW-ALWAYS-CRITICAL-69.md)).

### Weather

- **People and the player shield their faces in storms.** Facing into the wind of an ash storm, a blight storm or a
  blizzard, every person and the player's body in third person put the right hand up over the eyes and lean, hold it
  while they face the wind and lower it when they turn away or the storm ends; the left arm and the legs go on, so a
  guard keeps his torch. With a weapon or spell ready, in a fight, in water or in clear weather or rain, nobody does
  ([ACTOR-STORM-POSE-51](../../bugs/ACTOR-STORM-POSE-51.md);
  [weather](../../DAY_NIGHT_AND_SKY.md)).
- **The rain can be drawn as the original's faint streaks.** With the falling weather on (it stays off by default until
  its cost is measured), each drop is a thin, nearly see-through streak along its fall instead of a dot; `dbg rainlook
  0` draws the dots of before to compare. The ash of ash and blight storms has four forms to compare (`dbg ashfall 0` to
  `3`; the thin drift stays the default), the last the original's dark specks falling fast. `dbg atmos status` prints
  what falls and what it costs a frame
  ([weather](../../DAY_NIGHT_AND_SKY.md)).
- **A blizzard's snow falls as the original's, with the falling weather on.** The flakes fall fast and slanted along
  the wind instead of drifting; `dbg blizzardlook 0` shows the slow drift of before
  ([BLIZZARD-FLAKES-SLOWER-THAN-ORIGINAL-70](../../bugs/BLIZZARD-FLAKES-SLOWER-THAN-ORIGINAL-70.md)).

### Doors and spells

- **A trapped door's box says Trapped.** The box also gives the lock level when the door is locked, as a trapped
  container's does, and goes back to its name alone once the trap has sprung. A test shows the trap's spell landing on
  whoever opened the door
  ([DOOR-TRAPS-NOT-SPRUNG-55](../../bugs/DOOR-TRAPS-NOT-SPRUNG-55.md)).
- **The regenerations in a character's own spell list act.** An ability's Restore Health, Restore Magicka and Restore
  Fatigue bring the stat back each second by their magnitude, up to its maximum, for the 60 records that have one (the
  trolls, bears and draugr of Solstheim, goblins, ogrims and fabricants among them); a dead character does not
  regenerate
  ([OWN-LIST-REGEN-NOT-ACTING-70](../../bugs/OWN-LIST-REGEN-NOT-ACTING-70.md);
  [magic effects](../../MAGIC_EFFECTS.md)).

### People

- **Seyda Neen's walking residents start each walk where they stand.** A walk starts at the path grid point nearest the
  walker, not at the point after the last destination, and a step along a wall that brings the walker hardly closer
  counts as stuck. The guard who stood facing the east wall of the house by its door no longer starts a walk through
  that house
  ([GUARD-STUCK-FACING-WALL-70](../../bugs/GUARD-STUCK-FACING-WALL-70.md);
  [the pathfinding page](../../NPC_PATHFINDING.md)).
- **A companion has a Companion Share entry.** The talk window of a companion shows Companion Share as its last entry
  and opens the share window: the companion's things on one side, the player's on the other, its load on the burden
  bar, and, for a mercenary, the profit (a hired Calvus Horatius in Mournhold's Royal Palace), with the game's question
  when the share is closed with the profit below nothing
  ([DIALOGUE-COMPANION-SHARE-MISSING-68](../../bugs/DIALOGUE-COMPANION-SHARE-MISSING-68.md);
  [the dialogue design](../../DIALOGUE_DESIGN.md)).

### The builder

- The clip-recording test waits for the clip's data instead of a fixed time, so it no longer fails under load, and a
  failure names the wait and the recorder's log.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.70-dev5](RELEASE-v0.0.70-dev5.md#in-game-checklist-for-this-snapshot), the
[checklist of v0.0.70-dev4](RELEASE-v0.0.70-dev4.md#in-game-checklist-for-this-snapshot), the
[checklist of v0.0.70-dev3](RELEASE-v0.0.70-dev3.md#in-game-checklist-for-this-snapshot), the
[checklist of v0.0.70-dev2](RELEASE-v0.0.70-dev2.md#in-game-checklist-for-this-snapshot) and the
[checklist of v0.0.70-dev1](RELEASE-v0.0.70-dev1.md#in-game-checklist-for-this-snapshot) stand. Switch on the developer
commands first (`developer 1`). Nothing in this list has been seen in play on this snapshot's image:

- **The player's own bow.** In Seyda Neen (`dbg tp Seyda Neen`), `player->additem "short bow" 1`, `player->additem
  "iron arrow" 20`, `player->equip "short bow"`, `player->equip "iron arrow"`, `dbg spawn mudcrab`, and keep the
  crosshair on it (`aw_aim follow`; `aw_aim follow off` at the end). Hold the attack button for about a second and let
  go: the draw sound as the draw starts, the release sound at the shot, the arrow leaves along the view and falls a
  little over its flight, and the mudcrab takes it and fights you (`dbg combat` says "Your shots: N fired, H hit;
  refused for want of a round 0; draw and release sounds S"). Do it three times. Then `player->removeitem "iron arrow"
  20` and attack again: nothing is shot, no sound but the swing's, and "refused for want of a round" counts up.
- **The ammunition slot.** `player->additem "long bow" 1`, `player->additem "iron arrow" 20`, `player->additem "iron
  bolt" 5`, then `aw_inventory equip "long bow"` and `aw_inventory equip "iron arrow"`: `aw_inventory worn` says "right
  hand: long bow" and "ammunition: iron arrow, 20 carried"; open the inventory (the `i` key): the arrows' row says
  Equipped. `aw_inventory equip "iron bolt"` puts the arrows back (`player->hasitemequipped "iron arrow"` answers 0),
  `aw_inventory equip "iron arrow"` and `player->removeitem "iron arrow" 3` leave "17 carried". `aw_quicksave`, then load
  it from the menu: the slot still holds the 17 arrows and the bow is in the right hand.
- **A shot passes the people its shooter does not fight.** In Seyda Neen, `dbg god on`, `dbg spawn mudcrab`, `dbg
  spawn fargoth`, `dbg spawn aglaril`, the camera in third person from the side (`dbg camera third`, `dbg camera
  distance 90`, `aw_aim 80 10`), `aw_combat_readout 1` and `aglaril->startcombat mudcrab`, with Fargoth between them
  on the line: the arrows fly through Fargoth and on to the mudcrab, he says no hit line and `fargoth->gethealth` is
  unchanged afterwards, and `dbg combat` has "An actor's shots: through every actor it does not fight ...; passed
  through actors the shooter does not fight N" with N above 0. Then `dbg combat shotpass off` and the same again (the
  earlier rule): arrows that meet Fargoth hurt him (the readout has "aglaril -> fargoth: ... HIT"), he draws no weapon
  and fights nobody, and `dbg combat` has "Shots at actors: ... met an actor in no fight M (hit H, killed K)" with M
  and H above 0; he does not flinch (the list below says so). `dbg combat shotpass on` after. Your own arrow at
  Fargoth strikes him, and he fights you.
- **A shot at another actor.** `aglaril->startcombat mudcrab` without Fargoth: she shoots at the mudcrab from where she
  stands ("Combat: aglaril shoots (N left)" lines counting down, "chance ... HIT ..." as shots land), and `dbg combat`
  says "Shots at actors: fired F, hit an actor H" with F and H above 0. The same with `dbg spawn "birama andaram"` (a
  crossbow) and `dbg spawn "both gro-durug"` (thrown stars).
- **The reach.** `dbg spawn mudcrab`, `dbg spawn "imperial guard"`, `"imperial guard"->startcombat mudcrab`, seen from
  the side (`dbg camera third`, `dbg camera distance 90`, `aw_aim 80 10`): the guard stops and swings with his spear
  from about its whole length, a gap of about 58 game units between the two bodies, and does not step in closer first.
- **Blocking and the side step.** In the combat playground (`dbgmode combat group 1 ordinator wander`, god mode on, the
  readout on, `aw_combat_miss 1`) punch the Ordinator several times: when he blocks the shield comes up after the blow,
  he may swing again before the block's clip is over, and a blow that lands while he swings is blocked too and his
  swing goes on; `dbg combat` has "Blocks in the middle of the defender's own swing or cast (it goes on) N" and "blocks:
  you ..., NPCs B" rising. On a missed blow his side step is the run to one side with his weapon raised: `dbg animkit
  pick` with the crosshair on him names "runleft1h" or "runright1h". With `dbgmode combat group 1 golden saint` it
  blocks your blows with its shield ("BLOCKED" in the readout, a shield sound by its class) and `dbg combat` says
  "creature sheets with a shield 1".
- **A swing's strength.** The Ordinator's swings at you, several in a row, seen close and from the side: a weak one is
  short, a strong one long with the weapon held back, and `dbg animkit pick` during a swing prints "strength 0.xx:
  wind-up frames ..., release ..., follow-through ..." and "Swings by strength: N plans read" with N above 0.
- **A blow in the middle of a swing.** In the combat playground (`dbgmode combat group 1 ordinator wander`, god mode on,
  `aw_combat_readout 1`, `aw_combat_miss 1`), from the side (`dbg camera third`, `dbg camera distance 90`, `aw_aim 80
  10`), punch the Ordinator again and again while he swings: his swing goes on to its end and his blow still lands
  ("Combat: ordinator wander -> you: ... HIT" right after your "You -> ordinator wander: ... HIT"); his swing is not
  replaced by the flinch. `dbg combat` says "Hits in the middle of the victim's own swing or cast (it goes on): a
  person's recovery under it N" with N above 0.
- **A creature's aim, and a blow in the middle of its attack.** `dbgmode combat group 1 kagouti` (Combat 40, Stealth
  10), the same view: in the readout lines its chance comes from its Combat value (about 40 with its Agility, Luck and
  fatigue, less your evasion), not from 10, and your punches in the middle of its attack do not make it flinch (`dbg
  combat`: "an attacking creature's none N" with N above 0).
- **The get-up after a knockout.** `dbgmode combat group 1 ordinator wander`, the same view, then `"ordinator
  wander"->setfatigue -30`: he falls and lies while he is out; once his fatigue is back he stays down while his
  knockout clip plays on to its end and gets up over it ("Combat: ordinator wander gets up from its knockout (its
  knockout group played to its stop key)"), and `dbg combat` says "Get-ups after a knockout N" with N above 0.
- **A knockdown through armour.** `dbg god off`, `dbgmode arenapit loadout sword_shield`, `dbgmode combat group 1
  ordinator wander`, the same view: hold the attack for about two seconds a blow; now and then a strong blow knocks the
  heavily armoured Ordinator down ("knocked down" in the readout). `dbgmode arenapit loadout off` and `dbg god on`
  after.
- **The opening blow.** In Seyda Neen, `dbg spawn fargoth`, stand in front of him (`aw_aim 0 0`), not sneaking, and
  strike him once: "Combat: your first blow on Fargoth: it notices you", no critical sound. `dbg combat calm`, `dbg
  despawn all`, `dbg spawn fargoth` again, sneak (`+aw_sneak`), turn behind him (`aw_aim 180 0`) and strike once: most
  times "it does not notice (a critical strike) you" and the critical sound; `-aw_sneak` after. `dbg combat` says "Your
  first blows or shots on an actor in no fight N, unaware of you (a critical strike) U; awareness check connected".
- **A creature's own attacks.** `dbgmode combat group 1 nix-hound` (its own attack groups, no weapon stance), the same
  view: each of its swings shows one attack, `dbg animkit pick` with the crosshair on it names the group (`attack1`,
  `attack2` or `attack3`), the readout's attack type for that swing is the same (the first a chop, the second a slash,
  the third a thrust), the blow lands as the shown attack strikes, and `dbg combat` says "Creature swings with their
  own attack groups, the attack shown and its damage one roll N" with N above 0.
- **A straight aim and the throws.** `dbg spawn mudcrab`, walk about 40 metres away from it, `dbg spawn aglaril` and
  `aglaril->startcombat mudcrab`: she aims straight at it, weak draws fall short and land on the ground in front of it,
  strong ones reach it, and `dbg combat` says "Shots' flight: an actor aims straight at its target". `dbg combat
  shotaim raised` aims above it as before (`dbg combat shotaim straight` to go back). A thrower (`dbg spawn "both
  gro-durug"`, throwing stars, set against a mudcrab) throws visibly slower than an archer shoots.
- **The eye-shielding pose in an ash storm.** `dbg tp Ald'ruhn`, `dbg weather ash`, `dbg aim actor` on a person, then
  `dbg animkit pick`: "storm pose on ... (frame F); P people shield their eyes now" with P above 0 and F in the
  idlestorm group (2701 to 2725); the hand is at the eyes and the body leans. In third person (`dbg camera third`) face
  into the wind (`dbg aim 23 0`): the player's hand comes up within a quarter of a second; turned with the wind (`dbg
  aim 203 0`) it comes down; `dbg camera vanity now` shows the front. Walking 4 seconds into the wind and 4 with it,
  `aw_pos` before and after, the distance with the wind is about 1.67 times the distance into it.
- **The same in a blight storm and a blizzard.** `dbg tp Balmora`, `dbg weather blight`, `dbg aim 61 0`; and `dbg tp
  Skaal Village`, `dbg weather blizzard`, `dbg aim 270 0`. In clear weather, rain and snow the count is 0 and in a room
  (`dbg tp Seyda Neen, Arrille's Tradehouse`) nothing falls and nobody poses.
- **The rain's streaks.** `dbg atmos 3` turns the falling weather on. In Seyda Neen (`dbg tp Seyda Neen`), `dbg weather
  rain`: `dbg rainlook 1` faint white streaks along the fall, seen through, `dbg rainlook 0` the dots of before; `dbg
  atmos status` prints "Since the last status: N frames; the update U us a frame; particles drawn D a frame ... S drops
  started (K as streaks), X streak pixels a frame". Put it back with `dbg atmos 2`.
- **The ash forms and the blizzard's fall.** In an ash storm at Ald'ruhn (`dbg weather ash`) and a blight storm at
  Balmora, `dbg ashfall 0` to `dbg ashfall 3`, 8 seconds each: the thin drift, the blizzard's form, the same at the old
  speed, the dark specks falling fast as short streaks. At Skaal Village in a blizzard (`dbg weather blizzard`, `dbg
  aim 0 0`), `dbg blizzardlook 1` flakes falling fast and slanted along the wind, `dbg blizzardlook 0` the slow drift
  of before.
- **A trapped door.** `dbg tp "Arano Ancestral Tomb"`, `aw_hinged_door go 167188`, `dbg door security`: "hinged door
  167188", "trapped: trap_poison00" and "its box says Trapped"; `aw_hinged_door go 167186` the locked one: "trapped:
  trap_health00" and "its box says Lock Level: 10, Trapped". With god mode switched off (`dbg god off`),
  `player->gethealth`, `aw_hinged_door go 167188`, `aw_hinged_door use`: the health is lower afterwards and `dbg door
  security` now says "its box says its name only".
- **A regenerating ogrim.** In Seyda Neen (`dbg tp Seyda Neen`), `dbg god on`, `dbg spawn ogrim`, `chim actors hurt
  20`, then `dbg combat` right away, after 10 seconds and after 20: the "Ogrim: health" reading rises each time; `dbg
  cast resist` lists "Own lists' regenerations:" with the Ogrim line.
- **The Seyda Neen guard.** Leave character creation first (`set CharGenState to -1`), then stand east of the house
  south of his post (`dbg tp -10464 -70720 300`, `aw_aim 198 0`), `chim actors ambient reset`, and stay still for three
  minutes, `chim actors ambient list` every 20 seconds (his line is the one with "ref 128965"): his state and
  the point he walks to change from sample to sample and he never stays at the house's east wall facing it. `chim actors
  ambient` at the end has the line "where a walk starts (routestart on ...)" with walks counted and some of them
  "elsewhere than the old way's". `chim actors ambient routestart off` and `chim actors ambient progress off` give the
  old way back for a comparison.
- **Companion Share.** In Mournhold's Royal Palace: Courtyard (`dbg tp palacecourtyard`, `player->additem gold_001
  1000`), talk to Calvus Horatius (`dbg npcs talk "calvus horatius"`): no Companion Share entry. Hire him through his
  topic "available for hire" (or with the test aid `dbg mwscript result "available for hire" "calvus horatius" 3`; the
  console line must show his contract script) and talk again: Companion Share is the last entry above the separator.
  Choose it (type "companion", Enter): the share opens with his 250 gold and his gear on his side, his load on the bar
  and "Profit Value 0". Take one gold (`E`): "Profit Value -1" in red; give one thing back (`Tab` to the other side,
  `E`): the profit rises by its value; take the gold stack (`Q`), then Escape: the game's question with its two buttons;
  the second returns to the share, the first lets him quit and closes it with his quitting greeting.

## Known in this build

- **The player's shot has its limits.** A round that hits an actor never turns up in that actor's inventory
  ([PLAYER-SHOT-ROUND-NOT-KEPT-70](../../bugs/PLAYER-SHOT-ROUND-NOT-KEPT-70.md)), and the shot leaves at the swing's hit
  moment instead of at the bow's, crossbow's or thrower's release
  ([PLAYER-SHOT-RELEASE-AT-SWING-HIT-70](../../bugs/PLAYER-SHOT-RELEASE-AT-SWING-HIT-70.md)).
- **A person or creature hurt while in no fight shows no hit recovery or knockdown,** by a trap or a harmful pool, or by
  a stray shot under `dbg combat shotpass off`
  ([ACTOR-NO-FIGHT-HIT-NOT-SHOWN-70](../../bugs/ACTOR-NO-FIGHT-HIT-NOT-SHOWN-70.md)).
- **The player's shot on someone who does not notice him takes a blow's critical multiplier,** four times the damage,
  where the original's shot takes its own smaller one, and on such a person or creature that is down it takes both
  multipliers ([SHOT-UNAWARE-MELEE-CRITICAL-70](../../bugs/SHOT-UNAWARE-MELEE-CRITICAL-70.md)).
- **A fighter never changes weapon during a fight:** an archer does not switch to its melee weapon up close or when out
  of rounds
  ([ACTOR-FIGHT-WEAPON-NEVER-RERATED-69](../../bugs/ACTOR-FIGHT-WEAPON-NEVER-RERATED-69.md)).
- **The storm sprites that fly across the view in a storm are being made and are not drawn yet,** and the
  eye-shielding pose is not in first person yet. The falling rain, snow and ash are off by default until their cost in a
  frame is measured; the weathers' sky and sounds are on.
- **A tree's trunk collision lies across links of the path grid** that Seyda Neen's residents walk, so a walk can stop
  there ([TREE-COLLISION-ON-PATHGRID-70](../../bugs/TREE-COLLISION-ON-PATHGRID-70.md)).
- **A body's search shows what the game data held for the person,** not what a script or Companion Share gave it, so a
  mercenary's contract gold is not on his body
  ([BODY-SEARCH-NOT-ACTOR-RECORD-70](../../bugs/BODY-SEARCH-NOT-ACTOR-RECORD-70.md)).
- **Each thunder's sample is read from the disk in the frame it is chosen,** which a frame of a thunderstorm coming in
  shows as 112 to 191 microseconds
  ([AMBIENT-SOUND-READ-IN-FRAME-68](../../bugs/AMBIENT-SOUND-READ-IN-FRAME-68.md)).
- **The held lockpick or probe is drawn as an empty hand:** the pick works, but the tool's own model and the original's
  pick and probe animation are not drawn in the hand yet
  ([PICKPROBE-DRAWN-EMPTY-HAND-70](../../bugs/PICKPROBE-DRAWN-EMPTY-HAND-70.md)).
- **On the Seyda Neen pier the player can end up standing in a solid by the census office door:** for a few seconds in
  some opening runs, for good in one play session
  ([PIER-CENSUS-DOOR-PLAYER-STUCK-69](../../bugs/PIER-CENSUS-DOOR-PLAYER-STUCK-69.md)).
- **A creature still collides in the box of a person's width:** the aim and the strike use the box of its own model, the
  collision box is unchanged
  ([CREATURE-BOX-NOT-OWN-MODEL-69](../../bugs/CREATURE-BOX-NOT-OWN-MODEL-69.md)).
- **The open entries of v0.0.69's list stand,** the game rules first. The
  [Known list of v0.0.70-dev5](RELEASE-v0.0.70-dev5.md#known-in-this-build), the
  [Known list of v0.0.70-dev4](RELEASE-v0.0.70-dev4.md#known-in-this-build), the
  [Known list of v0.0.70-dev3](RELEASE-v0.0.70-dev3.md#known-in-this-build), the
  [Known list of v0.0.70-dev2](RELEASE-v0.0.70-dev2.md#known-in-this-build), the
  [Known list of v0.0.70-dev1](RELEASE-v0.0.70-dev1.md#known-in-this-build), the
  [Known list of v0.0.69-dev9](RELEASE-v0.0.69-dev9.md#known-in-this-build) and the lists before it stand, except what is
  fixed above. Every other open entry is in the [bug tracker](../../BUGS.md).
