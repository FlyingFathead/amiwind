# AmiWind v0.0.70: Weather The Storm

_Last updated with AmiWind v0.0.70 (30 November 2026)._

Release, 30 November 2026. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.69: Fix The World After You Put It Together](RELEASE-v0.0.69.md). Made from the seventh development snapshot,
v0.0.70-dev7, with the version and these documents on top, from the build and caches of that snapshot; it carries all
seven snapshots: [dev1](RELEASE-v0.0.70-dev1.md), [dev2](RELEASE-v0.0.70-dev2.md), [dev3](RELEASE-v0.0.70-dev3.md),
[dev4](RELEASE-v0.0.70-dev4.md), [dev5](RELEASE-v0.0.70-dev5.md), [dev6](RELEASE-v0.0.70-dev6.md) and
[dev7](RELEASE-v0.0.70-dev7.md). Each snapshot's notes hold the full detail of its changes and how each was checked. Its
emulator presets, `AmiWind-v0.0.70-FS-UAE.fs-uae` and `AmiWind-v0.0.70-WinUAE.uae`, both start with 32 MB of Fast RAM,
which the game needs.

The version is titled Weather The Storm.

## What v0.0.70 is

v0.0.70 gives the world its weather and its sounds, and brings the fighting, the locks and the magic closer to the
original's rules. Ash storms, blight storms and blizzards slow the walk into the wind, carry small storm sprites that
fly along it, and make people and the player shield their faces; the weathers have their sounds, the world's markers,
lights, machines and creatures play their loops, the regions' winds and howls are heard outdoors, and a thunderstorm's
lightning lights the picture. The player shoots a bow, crossbow or thrown weapon with arrows and bolts in an ammunition
slot, archers shoot at the actor they fight, and fighters swing, block, side-step, take blows, fall and get up as the
original does; the game has the original's difficulty setting. Keys, lockpicks, probes, the Open and Lock spells and
repair tools work on locks, traps and gear; skill books raise their skill from the inventory; signposts, beds and shrines
show their names; a cursed item or a guarded chest summons its guardian; Bloodmoon's scripted containers open; the spells
that scripts add and cast act; and a companion has a Companion Share window. The journal's Topics open on the original's
letter index.

The version carries no new world. Every room of the three game files stays in the game (1,134 of 1,134 interiors of
Morrowind, 96 of 96 of Tribunal and 98 of 98 of Bloodmoon, with the exterior cells of all three).

What was seen in play is said on each snapshot's line in its notes. A line that says "covered by tests" was checked by
the test suite and the gates of its commit and is still to be seen in play; the [bug tracker](../../BUGS.md) keeps its
entry open until then. Of this version's changes, the silt strider's calls, the regions' random sounds and the player's own
footsteps were heard on a test image of the fifth snapshot's line, the storm sprites' five looks were seen on a test image
of the seventh snapshot's line, and the entries of earlier versions listed under Checked in play were confirmed on the
v0.0.69 build; the rest is covered by tests and gates.

## New

### Weather and storms

- **Storm sprites fly across the view in ash storms, blight storms and blizzards** (dev7). Small sprites fly almost
  horizontally along the storm's wind, over the scene and behind nearer surfaces: grey-brown in an ash storm, red-brown in
  a blight storm, white and pale blue in a blizzard, at the speed of the original's storm clouds, fewer while a storm comes
  in or dies away, none in rain, snow, clear weather or rooms. Each storm has its own look by default, big square sprites
  in ash and blight storms and streaks in blizzards; `dbg stormsprites 1` to `5` draws one of five looks in every storm
  and `dbg stormsprites 0` turns them off. At most 192 fly and at most 4,096 of their pixels are drawn a frame, and
  `dbg atmos status` gives the look, the count and the cost. DemoWind's effects 5 to 9 show the five looks
  ([weather](../../DAY_NIGHT_AND_SKY.md); [DemoWind](../../DEMOWIND.md)).
- **Walking into a storm's wind is slower and walking with it is faster** (dev1), outdoors only, for the player and every
  walking actor, by the original's rule
  ([STORM-WALK-NOT-SLOWED-68](../../bugs/STORM-WALK-NOT-SLOWED-68.md)).
- **People and the player shield their faces in storms** (dev6): facing into the wind of an ash storm, a blight storm or
  a blizzard, every person and the player's body in third person shield their faces
  ([ACTOR-STORM-POSE-51](../../bugs/ACTOR-STORM-POSE-51.md)).
- **A thunderstorm's lightning lights the picture** for a moment, as the original's does; the setting `aw_weather_flash`
  switches it (dev5; [THUNDER-FLASH-NOT-DRAWN-70](../../bugs/THUNDER-FLASH-NOT-DRAWN-70.md)).
- **The rain can be drawn as the original's faint streaks and a blizzard's snow falls as the original's** (dev6), with
  the falling weather on (`dbg atmos 3`), which stays off by default until its cost in a frame is measured.

### Sound

- **The weathers have their sounds outdoors** (dev4): rain, the thunderstorm's heavy rain and thunder, the ash storm, the
  blight storm and the blizzard, faded with the weather's change and silent in rooms; the setting `aw_weather_sounds`
  switches them off ([WEATHER-SOUNDS-MISSING-68](../../bugs/WEATHER-SOUNDS-MISSING-68.md)).
- **The sound markers, the objects' and the lights' own sounds play** (dev4): the loops of the invisible sound markers,
  of scripted objects (lava, waterfalls, steam) and of the placed lights (torches, fires, Dwemer lamps) with the
  original's range and volume, the six loudest at a time; the setting `aw_area_sounds` switches them off
  ([SOUND-MARKERS-SILENT-48](../../bugs/SOUND-MARKERS-SILENT-48.md)).
- **The silt striders call, the spike traps sound and the regions' random sounds play outdoors** (dev5): the Bitter
  Coast's winds, the Ashlands' howls, rocks and winds and the wilderness calls of Solstheim, one at a time and from the
  first moment in the region a session starts in
  ([ACTIVATOR-OWN-SOUND-SILENT-70](../../bugs/ACTIVATOR-OWN-SOUND-SILENT-70.md),
  [REGION-AMBIENT-SOUNDS-SILENT-70](../../bugs/REGION-AMBIENT-SOUNDS-SILENT-70.md),
  [REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70](../../bugs/REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70.md)).
- **Every actor's footsteps play on their own channel** (dev5), so a step no longer cuts a door's closing sound, a landing
  or a drowning ([STEP-CUTS-BODY-CHANNEL-SOUNDS-70](../../bugs/STEP-CUTS-BODY-CHANNEL-SOUNDS-70.md)).
- **A refused save names its own cause** (dev5): noclip, fly mode, a book open or a load waiting
  ([SAVE-REFUSED-MESSAGE-WRONG-REASON-70](../../bugs/SAVE-REFUSED-MESSAGE-WRONG-REASON-70.md)).

### Fighting and shooting

- **The player shoots a bow, a crossbow or a thrown weapon** (dev6): the round leaves along the view by the draw's length
  with the original's draw and release sounds, falls with the original's gravity and strikes the first body on its path.
  Arrows and bolts are equipped in the ammunition slot as their stack and the count is saved. The shot leaves at the
  weapon's own release, and a round that is not enchanted turns up in the inventory of the person or creature it hits in a
  quarter of the hits (dev7)
  ([PLAYER-RANGED-SHOT-MISSING-70](../../bugs/PLAYER-RANGED-SHOT-MISSING-70.md),
  [PLAYER-SHOT-RELEASE-AT-SWING-HIT-70](../../bugs/PLAYER-SHOT-RELEASE-AT-SWING-HIT-70.md),
  [PLAYER-SHOT-ROUND-NOT-KEPT-70](../../bugs/PLAYER-SHOT-ROUND-NOT-KEPT-70.md)).
- **Archers shoot at the actor they fight, and their shots pass everyone else** (dev6); a thrown weapon flies at its own
  speeds and an actor aims straight at its target. The earlier rule stays selectable with `dbg combat shotpass off`
  ([ACTOR-SHOTS-ONLY-AT-PLAYER-69](../../bugs/ACTOR-SHOTS-ONLY-AT-PLAYER-69.md)).
- **Fighters swing, block, side-step, take blows, fall and get up as the original does** (dev6): a swing from the weapon's
  whole reach, blocking in a swing's middle and with a creature's shield, the side step in the weapon's stance, a swing's
  strength shown in its wind-up, a blow that no longer cancels its victim's own swing, a knockdown weighed before armour
  and a get-up over the end of the knockout clip; a creature aims with its Combat value and its shown attack and its
  damage are one roll; the player's first blow is a critical strike only on someone who does not notice him
  ([ACTOR-BLOCK-RULES-DIFFER-69](../../bugs/ACTOR-BLOCK-RULES-DIFFER-69.md),
  [ACTOR-HIT-CANCELS-OWN-ATTACK-69](../../bugs/ACTOR-HIT-CANCELS-OWN-ATTACK-69.md),
  [CREATURE-ATTACK-PICTURE-DAMAGE-APART-69](../../bugs/CREATURE-ATTACK-PICTURE-DAMAGE-APART-69.md)).
- **An armed creature with a shield holds it on its shield arm and swings its own weapon, and a person who fights with a
  bow, crossbow or thrown weapon holds it** (dev5), and a held weapon or shield is drawn at its holder's size (dev7)
  ([CREATURE-SHIELD-ON-STRIKING-HAND-69](../../bugs/CREATURE-SHIELD-ON-STRIKING-HAND-69.md),
  [ACTOR-RANGED-WEAPON-NOT-HELD-69](../../bugs/ACTOR-RANGED-WEAPON-NOT-HELD-69.md),
  [ACTOR-HELD-ITEM-NOT-RACE-SCALED-69](../../bugs/ACTOR-HELD-ITEM-NOT-RACE-SCALED-69.md)).
- **A shot on someone who does not notice the shooter, or is down, does the original's 1.5 times the damage** (dev7),
  never a blow's critical multiplier ([SHOT-UNAWARE-MELEE-CRITICAL-70](../../bugs/SHOT-UNAWARE-MELEE-CRITICAL-70.md)).
- **The game has the original's difficulty** (dev7): Options > Prefs > Difficulty and `dbg difficulty`, from -100 to 100,
  0 the default, saved; it scales the damage of the hits between the player and another
  ([COMBAT-DIFFICULTY-NOT-SCALED-69](../../bugs/COMBAT-DIFFICULTY-NOT-SCALED-69.md)).
- **A cliff racer and every creature are aimed at and struck in the box of their own model** (dev2)
  ([CREATURE-RACER-BODY-ABOVE-POSITION-69](../../bugs/CREATURE-RACER-BODY-ABOVE-POSITION-69.md)).

### Locks, traps and repair

- **Keys open their locks, and lockpicks and probes work from the hand** (dev2): a lockpick or a probe is equipped in the
  right hand and its attack picks a lock or disarms a trap by the original's rule; picking an owned lock is trespassing; a
  trapped door's box says Trapped (dev6). The Open and Lock spells work on a lock in reach, and a Target bolt works on the
  first lock it reaches (dev3). A probe disarms a trap, and a trap that springs or is disarmed has its sounds and shows its
  hit ([LOCKED-CONTAINERS-NEVER-OPEN-67](../../bugs/LOCKED-CONTAINERS-NEVER-OPEN-67.md),
  [DOOR-TRAPS-NOT-SPRUNG-55](../../bugs/DOOR-TRAPS-NOT-SPRUNG-55.md)).
- **Repair hammers and tongs repair weapons and armour from the inventory** with the Armorer skill, and a worn copy of a
  piece carried twice has its own row (dev2; [REPAIR-WORN-COPY-NOT-LISTED-70](../../bugs/REPAIR-WORN-COPY-NOT-LISTED-70.md)).

### Books, spells and the world's things

- **A skill book read from the inventory raises its skill once,** with the line and the sound, kept in saved games; a book
  or scroll cannot be read from the inventory in a fight (dev4; [SKILL-BOOKS-MISSING-62](../../bugs/SKILL-BOOKS-MISSING-62.md)).
- **Looking at a signpost shows the place it names, and a bed or a shrine shows its name** (dev4); an item lying in a bed's
  or a shrine's box can be taken and a person standing before a shrine or a banner keeps the talk
  ([SIGNPOST-NAMES-MISSING-65](../../bugs/SIGNPOST-NAMES-MISSING-65.md),
  [NAMED-ACTIVATOR-FOCUS-66](../../bugs/NAMED-ACTIVATOR-FOCUS-66.md)).
- **Taking a cursed item or opening a guarded chest summons its guardian,** and Bloodmoon's scripted containers open
  (dev4; [MARKS-SUMMON-CARRIERS-NOT-LIVE-63](../../bugs/MARKS-SUMMON-CARRIERS-NOT-LIVE-63.md),
  [CONTAINER-SCRIPT-ACTIVATE-67](../../bugs/CONTAINER-SCRIPT-ACTIVATE-67.md)).
- **Always-active spells act** (dev3, dev4, dev6): an ability, disease or curse a script adds acts until it is removed,
  the player's spells are kept in a saved game, a script's Cast and ExplodeSpell cast any spell by its caster, a vampire's
  Sun Damage hurts by daylight, Corprus worsens every 24 game hours, and a cure of blight no longer cures it
  ([CURE-BLIGHT-CURES-CORPRUS-70](../../bugs/CURE-BLIGHT-CURES-CORPRUS-70.md)), the shrines' cures and Remove Curse take a
  script-added spell away, and the abilities and regenerations in a character's
  own spell list act
  ([MWSCRIPT-ABILITY-EFFECTS-NOT-APPLIED-68](../../bugs/MWSCRIPT-ABILITY-EFFECTS-NOT-APPLIED-68.md),
  [ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70](../../bugs/ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70.md)). A Water Walking cast is turned
  down when its target is far below the surface (dev1).
- **Scripts move and turn the scenery they belong to** (dev2, dev3): in the rooms about its own axes, carrying whoever
  stands on it and hurting whoever touches it (the bar counter's flaps, the cranks, the Clockwork City's traps), and
  outdoors the swinging signs, lanterns and floating crates. An item's script learns when the item leaves its slot, a
  book or scroll used from the inventory asks its script first, and a door's script can speak.
- **A companion has a Companion Share window** (dev6; [DIALOGUE-COMPANION-SHARE-MISSING-68](../../bugs/DIALOGUE-COMPANION-SHARE-MISSING-68.md)).
- **The journal's Topics open on the original's letter index,** A to Z in two columns (dev1;
  [JOURNAL-TOPIC-LETTER-INDEX-68](../../bugs/JOURNAL-TOPIC-LETTER-INDEX-68.md)).

## Also corrected, covered by tests and not yet seen in play

The bug tracker keeps the entries of the corrections below and above open until each is seen in play.

- **The tutorial boxes after the ring no longer repeat the box before them,** and the ready-magic box names its key (dev2).
- **Seyda Neen's walking residents start each walk where they stand,** and a step along a wall counts as stuck (dev6).
- **Every magic effect that lands shows its own hit** on whoever it lands on, from a trap, a spell, a potion, a strike or a
  script (dev3).
- **The model gallery turns the shown model a full 360 degrees** with R, frames the whole model, hides the HUD with H and
  changes the turn's speed with the minus and plus keys (dev2, dev3).
- **A debug command that sets a number refuses a word its help does not name** (dev7;
  [DBG-SETTING-WORD-SILENT-70](../../bugs/DBG-SETTING-WORD-SILENT-70.md)).

## Checked in play

On 28 November 2026 these entries of earlier versions were confirmed fixed in play on the v0.0.69 build: the walking
residents no longer snap back and the standing ones walk, voiced characters move their mouths, the sneak key toggles, the
outdoor creatures are there, the opening's dock guard greets the player and keeps to his route, the prison ship's dishes stay
in the scene, god mode holds across a map change and both Ghostgate gate switches work with the use key; see the
[first snapshot's notes](RELEASE-v0.0.70-dev1.md#checked-and-confirmed-fixed). One entry, the opening guards' spears in a
fight, is proven in part and stays open; the report that witnesses of a theft do not attack was found to match the original,
where only a witness whose alarm is high reports and turns hostile, and is closed.

## Performance

- **The sounds' cost** was measured on the fourth snapshot's image: on the emulator 14 to 34 microseconds a frame to mix
  the area sounds and 24 to 38 the weathers', and on the Raspberry Pi 4B about 0.5 % of a frame (245 microseconds of mixing
  and 16 of choosing in a frame of 53.5 milliseconds) at about 18 to 19 frames a second, over a window of about 56 seconds
  ([the measurements](../../performance/SOUND-COST.md)). The fifth snapshot's own sounds were read on the emulator only.
- **The storm sprites cost** about 0.1 to 0.6 milliseconds a frame on the emulator, depending on the look; the
  measurement on the Raspberry Pi 4B is still to come. The falling rain, snow and ash stay off by default until their cost
  is measured.
- **The builder's image step** runs two of its slow one-core parts, the room heap check and the room actor bake, on its
  workers (dev7); the saving, about 150 seconds a full build, is expected and the next full build's profile measures it.

## Builder and tools

- **A MiniWind build with the expansions no longer stops in its image step** on a Mournhold solid box in a room the image
  does not hold (dev7; [MINIWIND-SOLID-BOX-ROOM-REFUSED-70](../../bugs/MINIWIND-SOLID-BOX-ROOM-REFUSED-70.md)).
- **The bug register reopens a bug that comes back after its fix** (dev7), moving the fix's steps into its history
  ([TRACK-SEEN-AFTER-FIX-OLD-STEPS-70](../../bugs/TRACK-SEEN-AFTER-FIX-OLD-STEPS-70.md)).
- **The roadmap is one forward page** that opens with the road to a feature-complete game, generated from the game's
  feature list, with its own check that refuses private work names; the log of earlier versions is on its own history page
  (dev2, dev3; [the road](../../ROADMAP.md#the-road-to-a-feature-complete-game)).
- **The script tracker and the progress tracker** are measured and rendered for this version
  ([MWScript tracker](../../MWSCRIPT_FEATURES.md); [CHIM progress tracker](../../chim/PROGRESS_TRACKER.md)).
- **The clip-recording test** waits for the clip's data and a failure names the wait (dev6).
- **This release is made from the caches of the seventh snapshot's build** and has not been built from nothing.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this release

The checklists of every snapshot stand, each with its places and console lines:
[dev1](RELEASE-v0.0.70-dev1.md#in-game-checklist-for-this-snapshot),
[dev2](RELEASE-v0.0.70-dev2.md#in-game-checklist-for-this-snapshot),
[dev3](RELEASE-v0.0.70-dev3.md#in-game-checklist-for-this-snapshot),
[dev4](RELEASE-v0.0.70-dev4.md#in-game-checklist-for-this-snapshot),
[dev5](RELEASE-v0.0.70-dev5.md#in-game-checklist-for-this-snapshot),
[dev6](RELEASE-v0.0.70-dev6.md#in-game-checklist-for-this-snapshot) and
[dev7](RELEASE-v0.0.70-dev7.md#in-game-checklist-for-this-snapshot). Switch on the developer commands first
(`developer 1`). In short, and not yet seen in play except where it says so:

- **The storms.** In Ald'ruhn, `dbg weather ash` and face into the wind (into the wind: `dbg aim 23 0` in Ald'ruhn, `dbg aim 61 0` in Balmora,
  `dbg aim 270 0` at Skaal Village; `dbg tp Ald'ruhn`, `dbg tp Balmora` and `dbg tp Skaal Village` take you there): big square sprites come toward the view and
  cross it when you turn aside; the walk against the wind is slower. The same in Balmora with `dbg weather blight` (red-brown
  sprites) and on Solstheim with `dbg weather blizzard` (streaks). People near you shield their faces. `dbg atmos
  status` gives the look and the cost (the five looks were seen on a test image).
- **The weather sounds and the world's sounds.** In Seyda Neen `dbg weather rain`, then `dbg weather thunder`: the rain is
  heard, the thunder sounds and each strike lights the picture. Torches, a tavern's fire, a pier's creak and the silt strider
  by the road are heard near their places; the Bitter Coast's winds play outdoors; in rooms none of the weather sounds
  play (the silt strider's calls and the regions' random sounds were heard on a test image).
- **Footsteps.** Walk among the people of Seyda Neen and through a door (the player's own steps are off by default:
  `dbg footsteps on` first; the people's are on): a step does not cut the door's closing sound
  (the player's own steps were heard on a test image).
- **The player's own bow.** Give yourself a bow and arrows with the console (`player->additem "short bow" 1`,
  `player->additem "iron arrow" 20`, `player->equip "short bow"`, `player->equip "iron arrow"`), equip both: the arrows stand in the
  ammunition slot, the attack looses an arrow along the view, the shot leaves late in the swing, and a quarter of the arrows
  that hit a person turn up in his inventory. A shot on someone who does not see you does about 1.5 times the damage.
- **The fighters.** Fight an Ordinator and a kagouti in the combat playground (`dbgmode combat group 1 ordinator wander`, then
  `dbgmode combat group 1 kagouti`, with `dbg god on`): they swing from their weapon's whole reach,
  block, side-step, are knocked down and get up; an archer shoots at the actor it fights and its arrows pass the others.
- **The difficulty.** Options > Prefs > Difficulty, set to 100: the hits on you do about 6 times the damage and yours
  about 0.8 times; Enter puts it back to 0.
- **Locks, traps and repair.** With the console give yourself a lockpick and a probe (`player->additem pick_apprentice_01 2`,
  `player->additem probe_apprentice_01 1`): a lockpick opens the chest in the
  census office, a probe disarms the trap of an urn in the Andalen Ancestral Tomb, an Open scroll unlocks the chest in
  Eldafire's House, and a repair hammer repairs a damaged weapon from the inventory.
- **Signposts, shrines and books.** On the road north of Seyda Neen a signpost shows the place it names; in Balmora's
  Temple a shrine shows its name. In Eldafire's House read a skill book from the inventory: its skill rises once, and in a
  fight the inventory refuses the reading.
- **The Companion Share window.** In Mournhold's Royal Palace: Courtyard (`dbg tp palacecourtyard`,
  `player->additem gold_001 1000`), hire Calvus Horatius through his topic "available for hire"
  (`dbg npcs talk "calvus horatius"`), talk to him again and choose Companion Share, the last entry: the share window opens
  with his things and yours, and takes the gold stack with the game's warning when it is closed with the profit below
  nothing.
- **The journal's Topics.** Open the journal and press Topics: the letters A to Z stand in two columns and a letter lists
  its topics.
- **Guardians and the Bloodmoon containers.** At the Ramimilk shrine take the Glass Dagger from its altar: its guardian
  appears. In Raven Rock's mine use the Stalhrim deposit: without a pick it refuses.

## Known in this build

The [MWScript tracker](../../MWSCRIPT_FEATURES.md) shows how many of the game's scripts run and what each function does in
play; the [CHIM progress tracker](../../chim/PROGRESS_TRACKER.md) shows how far each land and part has come. Each entry is
open in the [bug tracker](../../BUGS.md) as of this release.

- **A person or creature hurt in no fight shows no hit recovery or knockdown,** by a trap or a harmful pool
  ([ACTOR-NO-FIGHT-HIT-NOT-SHOWN-70](../../bugs/ACTOR-NO-FIGHT-HIT-NOT-SHOWN-70.md)). A person's shield is drawn only in a
  fight ([ACTOR-SHIELD-HIDDEN-OUT-OF-FIGHT-69](../../bugs/ACTOR-SHIELD-HIDDEN-OUT-OF-FIGHT-69.md)).
- **What a person or creature holds is fixed per model when the game is built,** not taken from what it has equipped in
  play ([ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69](../../bugs/ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69.md)). A weapon or shield
  that breaks in a fight stays drawn
  ([ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69](../../bugs/ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69.md)).
- **A ranged fighter has no arrow or bolt in the hand,** and its shot flies as a few particles instead of its model
  ([ACTOR-SHOT-NO-MODEL-69](../../bugs/ACTOR-SHOT-NO-MODEL-69.md)). **A fighter never changes weapon during a fight:** an
  archer does not switch to its melee weapon up close or when out of rounds
  ([ACTOR-FIGHT-WEAPON-NEVER-RERATED-69](../../bugs/ACTOR-FIGHT-WEAPON-NEVER-RERATED-69.md)).
- **A body's search shows what the game data held for the person,** not what a script, Companion Share or a kept round gave
  it ([BODY-SEARCH-NOT-ACTOR-RECORD-70](../../bugs/BODY-SEARCH-NOT-ACTOR-RECORD-70.md)); the next version starts with it.
- **The storm sprites' see-through parts are not dimmed at night,** their cost is measured on the emulator only, and the
  eye-shielding pose is not in first person yet ([ACTOR-STORM-POSE-51](../../bugs/ACTOR-STORM-POSE-51.md)). The falling
  rain, snow and ash stay off by default until their cost in a frame is measured.
- **Each thunder's sample is read from the disk in the frame it is chosen,** which a frame of a thunderstorm coming in
  shows as 112 to 191 microseconds ([AMBIENT-SOUND-READ-IN-FRAME-68](../../bugs/AMBIENT-SOUND-READ-IN-FRAME-68.md)).
- **Some of the world's sounds are still silent:** the water's lapping near the sea and lakes, the underwater sound, the
  landing sound, an animated object's sounds in the moves a script plays, and the object a script places with its own sound
  ([NEAR-WATER-SOUND-SILENT-70](../../bugs/NEAR-WATER-SOUND-SILENT-70.md),
  [UNDERWATER-SOUND-SILENT-70](../../bugs/UNDERWATER-SOUND-SILENT-70.md),
  [LANDING-SOUND-SILENT-70](../../bugs/LANDING-SOUND-SILENT-70.md),
  [OBJECT-GROUP-SOUND-KEYS-SILENT-70](../../bugs/OBJECT-GROUP-SOUND-KEYS-SILENT-70.md),
  [PLACED-ANIMATED-OBJECT-SOUND-SILENT-70](../../bugs/PLACED-ANIMATED-OBJECT-SOUND-SILENT-70.md)); a script's one-shot sound
  at an object fades in a straight line ([SCRIPT-SOUND3D-FALLOFF-LINEAR-70](../../bugs/SCRIPT-SOUND3D-FALLOFF-LINEAR-70.md)).
- **A tree's trunk collision lies across links of the path grid** that Seyda Neen's residents walk, so a walk can stop there
  ([TREE-COLLISION-ON-PATHGRID-70](../../bugs/TREE-COLLISION-ON-PATHGRID-70.md)).
- **The held lockpick or probe is drawn as an empty hand:** the pick works, but the tool's own model and animation are not
  drawn in the hand yet ([PICKPROBE-DRAWN-EMPTY-HAND-70](../../bugs/PICKPROBE-DRAWN-EMPTY-HAND-70.md)).
- **On the Seyda Neen pier the player can end up standing in a solid by the census office door**
  ([PIER-CENSUS-DOOR-PLAYER-STUCK-69](../../bugs/PIER-CENSUS-DOOR-PLAYER-STUCK-69.md)).
- **A creature still collides in the box of a person's width:** the aim and the strike use the box of its own model
  ([CREATURE-BOX-NOT-OWN-MODEL-69](../../bugs/CREATURE-BOX-NOT-OWN-MODEL-69.md)).
- **Carried from v0.0.69's list:** an armed creature's carried weapon is not drawn in combat for some records
  ([CREATURE-COMBAT-WEAPON-54](../../bugs/CREATURE-COMBAT-WEAPON-54.md)); the console refuses the original's Set line
  ([CONSOLE-SET-UNKNOWN-69](../../bugs/CONSOLE-SET-UNKNOWN-69.md)); Seyda Neen's coarse terrain fills in small ponds
  ([SEYDA-GROUND-BRIDGES-PONDS-69](../../bugs/SEYDA-GROUND-BRIDGES-PONDS-69.md)) and some of the town's hooks, ropes and
  signs are drawn by nothing yet ([SEYDA-FRAME-DEFERRED-REFS-69](../../bugs/SEYDA-FRAME-DEFERRED-REFS-69.md)); the werewolf
  form is not complete ([WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69](../../bugs/WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69.md),
  [WEREWOLF-FIGHT-RULES-LEFT-68](../../bugs/WEREWOLF-FIGHT-RULES-LEFT-68.md),
  [WEREWOLF-HEAD-NOT-REDUCED-68](../../bugs/WEREWOLF-HEAD-NOT-REDUCED-68.md)); a bow is held in the right hand
  ([NPC-BOW-RIGHT-HAND-69](../../bugs/NPC-BOW-RIGHT-HAND-69.md)) and a fast walker plays the run animation
  ([PLAYER-WALK-PLAYS-RUN-GROUP-69](../../bugs/PLAYER-WALK-PLAYS-RUN-GROUP-69.md)). The frame cost of the carried lights is
  not measured.
- **Carried from v0.0.68's list:**
  [conversation with creatures](../../bugs/DIALOGUE-CREATURE-SPEAKERS-66.md),
  [the ice wall of Penumbra](../../bugs/PENUMBRA-ICE-WALL-NO-PASSAGE-68.md),
  [water ripples under actors](../../bugs/WATER-RIPPLES-UNDER-ACTORS-MISSING-68.md),
  [each weather's cloud picture](../../bugs/WEATHER-CLOUD-TEXTURES-68.md),
  [the districts' frame rate](../../bugs/DISTRICT-FRAME-RATE-LOW-67.md); a box's destination map name
  ([LF5-BOX-DESTINATION-MAP-NAME-68](../../bugs/LF5-BOX-DESTINATION-MAP-NAME-68.md)) and the skip flag of played videos
  ([MWSCRIPT-PLAYBINK-SKIP-FLAG-68](../../bugs/MWSCRIPT-PLAYBINK-SKIP-FLAG-68.md)) are changed and still to be seen in play.
- **The builder:**
  [the image step still takes a room's models out of whole packs elsewhere](../../bugs/BUILD-ROOM-MODELS-WHOLE-PACKS-70.md),
  [the Tribunal stage's cores](../../bugs/TRIBUNAL-STAGE-UNDERUSED-68.md),
  [the memory plan](../../bugs/BUILD-MEMPLAN-CHIM-5-OF-22-68.md),
  [cache key lookups](../../bugs/CACHE-KEY-LOOKUP-NO-USE-68.md),
  [the janitor](../../bugs/JANITOR-KEEPS-RUNS-OF-FINISHED-REQUESTS-68.md) and
  [the build monitor's first minutes](../../bugs/TOOLKIT-MONITOR-BLIND-PHASES-36.md).
- From [v0.0.69](RELEASE-v0.0.69.md#known-in-this-build) and [v0.0.68](RELEASE-v0.0.68.md#known-in-this-build): their Known
  lists stand for what is not named here or fixed above. Every other open entry is in the [bug tracker](../../BUGS.md).
