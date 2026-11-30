# AmiWind v0.0.70-dev7 (in development)

_Last updated with AmiWind v0.0.70-dev7 (30 November 2026)._

Development snapshot, 30 November 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.69: Fix The World After You Put It Together](RELEASE-v0.0.69.md). Previous snapshot:
[v0.0.70-dev6](RELEASE-v0.0.70-dev6.md).

The seventh and last snapshot of v0.0.70, whose title is "Weather The Storm"; the v0.0.70 release comes next. Ash
storms, blight storms and blizzards now carry storm sprites, small sprites that fly almost level across the view along
the wind, and each storm has its own look: big square sprites in ash and blight storms, streaks in blizzards. The
fighting takes five more of the original's rules: a round the player shoots into a person or creature turns up in its
inventory in a quarter of the hits, the shot leaves at the weapon's own release, a shot on someone who does not notice
the shooter or is down takes the shot's own extra damage instead of a blow's critical strike, a held weapon or shield is
drawn at its holder's size, and the game has the original's difficulty setting in Options > Prefs. A MiniWind build
with the expansions no longer stops in its image step, the builder's image step runs two of its slow one-core parts on
its workers, and a bug that comes back after its fix is reopened in the register. The emulator presets,
`AmiWind-v0.0.70-dev7-FS-UAE.fs-uae` and `AmiWind-v0.0.70-dev7-WinUAE.uae`, both start with 32 MB of Fast RAM, which
the game needs. The storm sprites' five looks have been seen in play on a test image of their branch, before each storm
had its own look; every other change below is fixed in the source, covered by tests and the gate of its commit, and
still to be seen in play. The checklist lists what to look at.

## New since v0.0.70-dev6

### Storms

- **Storm sprites fly across the view in storms.** Outdoors in an ash storm, a blight storm or a blizzard, small sprites
  fly almost horizontally along the storm's wind (outward from Red Mountain in the ash and the blight, the blizzard's
  own), over the scene and behind nearer surfaces: grey-brown in an ash storm, red-brown in a blight storm, white and
  pale blue in a blizzard. They fly at the speed of the original's own storm clouds and grow fewer while a storm comes
  in or dies away; none fly in rain, snow, clear weather or rooms. By default each storm has its own look, the big
  square sprites in ash and blight storms and the streaks in blizzards, chosen by the maintainer from clips of all five
  looks; `dbg stormsprites 1` to `5` draws one look in every storm (dots, streaks, trails, flurry, sprites) and `dbg
  stormsprites 0` turns them off (not saved). At most 192 fly and at most 4,096 of their pixels are drawn a frame; `dbg
  atmos status` gives the look drawn, how many fly and their cost a frame
  ([weather](../../DAY_NIGHT_AND_SKY.md)).
- **A debug command refuses a word its setting does not take.** A debug command that sets a number now refuses a word
  that its help does not name, as an unknown debug command, and `dbg atmos status` prints its cost line every time.
  Before, on an image whose command list had no `atmos status` entry, `dbg atmos status` set the falling weather and the
  smoke to 0 and printed nothing
  ([DBG-SETTING-WORD-SILENT-70](../../bugs/DBG-SETTING-WORD-SILENT-70.md)).
- **DemoWind shows the storm sprites' five looks.** Effects 5 to 9 of the effects test kit are the five looks over a
  storm backdrop (Up and Down, or `dbg demowind storm 0` to `2`, pick the ash storm, the blight storm or the blizzard),
  each with its milliseconds and pixels a frame on the screen and in `dbg demowind status`, whatever `dbg stormsprites`
  is set to. The MiniWind preset `--miniwind-demowind` starts on them
  ([DemoWind](../../DEMOWIND.md)).

### Fighting

- **A round the player shoots into a person or creature turns up in its inventory in a quarter of the hits.** As in the
  original (its fProjectileThrownStoreChance, 25), an arrow, bolt or thrown weapon that is not enchanted goes onto the
  record of the actor it hits, where its scripts see it and Companion Share keeps its things, as the rounds of the
  actors' own shots already did. `dbg combat` counts the rounds kept. A body's search does not list it yet (see the
  list below) ([PLAYER-SHOT-ROUND-NOT-KEPT-70](../../bugs/PLAYER-SHOT-ROUND-NOT-KEPT-70.md);
  [combat](../../COMBAT.md)).
- **The player's shot leaves at the weapon's own release.** The round leaves as the hands show the original's release
  key of the bow, crossbow or throw: 0.7 of the swing for a bow, 0.2 for a crossbow and 0.3 for a throw, instead of at
  the punch's hit moment (0.71) for every weapon, which came well after a crossbow or a throw is seen to let go. The
  keys come from the people's common animation table, which the people around load; once read, each weapon's moment is
  kept, and until then a shot leaves at the hit moment as before. `dbg combat` says which moment each shot took
  ([PLAYER-SHOT-RELEASE-AT-SWING-HIT-70](../../bugs/PLAYER-SHOT-RELEASE-AT-SWING-HIT-70.md);
  [the first-person hands](../../FIRST_PERSON_HANDS.md)).
- **A shot on someone who does not notice the shooter, or is down, takes the shot's own extra damage.** As in the
  original, such a shot does 1.5 times the damage once (fCombatKODamageMult), with the critical sound when the victim
  is not down, and never a blow's critical multiplier: before, a sneak shot did four times the damage, and six times on
  a victim that was also down. The rule holds for every shot, the player's and an actor's; a blow keeps its own. `dbg
  combat` counts the shots on an unaware or downed victim
  ([SHOT-UNAWARE-MELEE-CRITICAL-70](../../bugs/SHOT-UNAWARE-MELEE-CRITICAL-70.md)).
- **A held weapon or shield is drawn at its holder's size.** The original's item takes the actor's own scale with the
  skeleton; here every held item kept the one size it was baked at, so an Imperial guard's sword was a tenth too small.
  Now an item a person or creature holds takes the mean of the actor's own scales (its race's weight and height and its
  own scale): Seyda Neen's boat guard 1.073 and the dock guard 1.167; a race of weight and height 1 changes nothing. An
  actor drawn from a baked model's rows keeps its items' size. `dbg animkit pick` counts the items drawn so
  ([ACTOR-HELD-ITEM-NOT-RACE-SCALED-69](../../bugs/ACTOR-HELD-ITEM-NOT-RACE-SCALED-69.md);
  [actor records](../../ACTOR_RECORDS.md)).
- **The game has the original's difficulty.** Options > Prefs > Difficulty goes from -100 to 100 (0, the default,
  changes nothing): above 0 the blows and shots that strike the player do more damage and his do less, below 0 the
  other way, by the original's rule with its fDifficultyMult (5); at 100 a hit on the player does 6 times the damage
  and his own 0.8 times. Hits between two others are not scaled, nor is fatigue damage. Left and Right change it by 10
  (with Shift by 1) and Enter puts it back to 0; `dbg difficulty` sets the same saved value, and `dbg combat` gives
  the two factors and counts the hits scaled
  ([COMBAT-DIFFICULTY-NOT-SCALED-69](../../bugs/COMBAT-DIFFICULTY-NOT-SCALED-69.md);
  [the keyboard and command reference](../../KEYMAPS.md)).

### The builder and the register

- **A MiniWind build with the expansions no longer stops in its image step.** A solid box in a room the image does not
  hold (a Mournhold district a MiniWind does not present) is left out and counted in the image step's
  `world-barriers.json` instead of stopping the step on the first one; a box in a room the image holds still stops it.
  A full build writes the same `world-barriers.txt` as before
  ([MINIWIND-SOLID-BOX-ROOM-REFUSED-70](../../bugs/MINIWIND-SOLID-BOX-ROOM-REFUSED-70.md);
  [collision meshes](../../COLLISION_MESHES.md)).
- **The image step's room heap check and its room actor bake run on its workers.** The check measures the rooms side
  by side, one room a task, and the bake, with every resident cached, reads each room's models at their own place in
  their pack instead of taking whole packs, and looks each resident up once. In the v0.0.70-dev6 full build the check
  took about 61 seconds and the bake about 114 seconds, each on about one core. On that build's own files the new code
  gives the same room heap report and the same inputs for every room resident, so the image does not change; the
  saving, about 150 seconds a full build, is expected, and the next full build's profile measures it
  ([IMAGE-ROOM-HEAP-ONE-CORE-66](../../bugs/IMAGE-ROOM-HEAP-ONE-CORE-66.md),
  [IMAGE-ROOM-RESIDENTS-CACHED-ONE-CORE-66](../../bugs/IMAGE-ROOM-RESIDENTS-CACHED-ONE-CORE-66.md);
  [interiors on CHIM](../../chim/INTERIOR_STORE.md)).
- **A bug that comes back after its fix is reopened.** A bug still open with the steps of its fix that is seen again
  in a build holding that fix is now reopened by the register tool: the fix's steps move into its history, the
  sighting and a dated line that it came back are recorded, and its severity goes up one step; a sighting in a build
  without the fix stays a plain report
  ([TRACK-SEEN-AFTER-FIX-OLD-STEPS-70](../../bugs/TRACK-SEEN-AFTER-FIX-OLD-STEPS-70.md);
  [bug tracking](../../bugs/README.md)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.70-dev6](RELEASE-v0.0.70-dev6.md#in-game-checklist-for-this-snapshot), the
[checklist of v0.0.70-dev5](RELEASE-v0.0.70-dev5.md#in-game-checklist-for-this-snapshot), the
[checklist of v0.0.70-dev4](RELEASE-v0.0.70-dev4.md#in-game-checklist-for-this-snapshot), the
[checklist of v0.0.70-dev3](RELEASE-v0.0.70-dev3.md#in-game-checklist-for-this-snapshot), the
[checklist of v0.0.70-dev2](RELEASE-v0.0.70-dev2.md#in-game-checklist-for-this-snapshot) and the
[checklist of v0.0.70-dev1](RELEASE-v0.0.70-dev1.md#in-game-checklist-for-this-snapshot) stand. Switch on the developer
commands first (`developer 1`). Nothing in this list has been seen in play on this snapshot's image:

- **The storm sprites in an ash storm.** `dbg tp Ald'ruhn`, `dbg weather ash`, `dbg camera first`, then face into the
  wind (`dbg aim 23 0`): big square grey-brown sprites come toward the view and pass it; turned sideways (`dbg aim 113
  0`) they cross the view almost level from one side to the other. `dbg atmos status` ends with two lines on them:
  "Storm sprites (aw_stormfx 6: by storm (ash and blight: sprites; blizzard: streaks); ...): ash storm drawn as sprites
  (temporary entities), N flying of N ..." and "Storm sprites since the last status: ... D drawn and P pixels a frame
  (budget 4096) ..." with D and P above 0. The same in third person (`dbg camera third`), with people in view (`dbg
  spawn fargoth`).
- **The blight storm and the blizzard.** `dbg tp Balmora`, `dbg weather blight`, `dbg aim 61 0` into the wind and `dbg
  aim 151 0` sideways: red-brown sprites, and the status says "blight storm drawn as sprites". `dbg tp Skaal Village`,
  `dbg weather blizzard`, `dbg aim 270 0` into the wind and `dbg aim 0 0` sideways: white and pale blue streaks,
  "blizzard drawn as streaks".
- **The five looks and the count.** In one of the storms, `dbg stormsprites 1` to `dbg stormsprites 5`, about 6 seconds
  each: dots, streaks, trails, flurry and sprites in that storm. `dbg stormsprites count 64` and `dbg stormsprites count
  192` change how many fly; `dbg stormsprites count 0` and `dbg stormsprites 6` go back to the defaults. Once the
  weather has changed to snow (`dbg weather snow`) or rain (`dbg weather rain`), and in a room (`dbg tp Seyda Neen,
  Arrille's Tradehouse`), none fly: the first line says "no storm here". `dbg weather auto` at the end.
- **DemoWind's storm looks.** `dbg demowind effect 5` to `dbg demowind effect 9`, each with `dbg demowind storm 0`, `1`
  and `2` (the ash storm, the blight storm, the blizzard), about 5 seconds each: the look flies across the storm
  backdrop with its milliseconds and pixels a frame on the screen. `dbg demowind status` lists every look measured so
  far in each storm; `dbg demowind off` ends it.
- **The status line every time.** `dbg atmos status` twice: each time it prints its "Since the last status" line and
  the two storm sprite lines, and the smoke of the chimneys and fires stays on.
- **The player's rounds kept.** In Seyda Neen (`dbg tp Seyda Neen`), `dbg god on`, `aw_combat_readout 1`,
  `player->additem "chitin short bow" 1`, `player->additem "iron arrow" 60`, `player->equip "chitin short bow"`,
  `player->equip "iron arrow"`, `dbg spawn fargoth`, then from the side in third person (`dbg camera third`, `dbg camera
  distance 90`) with the crosshair kept on him (`aw_aim follow fargoth`). Hold the attack button for about a second and
  let go, twelve times (he fights back): `fargoth->getitemcount "iron arrow"` answers about 3, a quarter of the hits,
  and `dbg combat` says "Your rounds kept by the actors they struck (a quarter of the hits, not an enchanted round): N"
  with N the same. His body's search does not list them yet. `aw_aim follow off`, `dbg combat calm` and `dbg despawn
  all` after.
- **The release moment.** In first person (`dbg camera first`, `r_drawviewmodel 1`), aimed a little upward (`aw_aim 0
  -20`), shoot the bow three times: the arrow leaves late in the swing, as the string is let go. Then `player->additem
  "steel crossbow" 1`, `player->additem "iron bolt" 20`, `player->equip "steel crossbow"`, `player->equip "iron bolt"`
  and three shots: the bolt leaves about a fifth into the swing. Then `player->additem "iron dart" 10`, `player->equip
  "iron dart"` and three throws: the dart leaves about a third in. `dbg combat` says "Your shots leave at the weapon
  group's release key N times (bow 0.70, crossbow 0.20, thrown 0.30 of the swing ...)", N rising by 3 with each
  weapon, or by 2 with the first, and the count "at the punch's hit moment" does not rise (the keys are read from the
  people's animation table, so with no person yet drawn near you the first shot may still take the hit moment; stand
  in Seyda Neen among its residents). `player->equip "chitin short bow"` and `player->equip "iron arrow"` after.
- **The sneak shot.** A fresh Fargoth (`dbg spawn fargoth`), third person (`dbg camera third`), sneak (`+aw_sneak`),
  turn behind him (`aw_aim 180 0`) and shoot one arrow, the attack button held for one second: the readout's
  first-blow line says it does not notice (a critical strike: that wording is the awareness check's; the damage is the
  shot's 1.5 times, not a critical blow's 4) and the critical sound plays once; `-aw_sneak`, `dbg combat calm`, `dbg
  despawn all`. Then another fresh Fargoth, shot once from the front (`aw_aim 0 0`), the attack button held for the
  same one second: the sneak shot's damage in the readout is about 1.5 times this one's, not 4 times. `dbg combat`
  says "Shots on a victim unaware of the shooter N, ..." with N 1 or more.
- **The difficulty.** `dbg difficulty 100`, a fresh Fargoth and one arrow from the front, the attack button held for
  the same one second: the readout's damage is about 0.8 times the front shot before, and `dbg combat` says
  "Difficulty 100 (aw_difficulty, Options > Prefs): your hits x 0.80, the hits on you x 6.00; N hits scaled" with N 1
  or more. Options > Prefs shows "Difficulty: 100" as its last row; Left and Right change it by 10 and Enter puts it
  back to 0. `dbg difficulty 0` after.
- **A guard's weapon at his size.** `dbgmode combat group 1 imperial guard`, seen from the side (`aw_aim 80 10`, `dbg
  camera distance 70`): his weapon is a little larger against his hand than before, and `dbg animkit pick` says "Held
  items drawn at their actor's race size: N" with N above 0. `dbgmode combat exit` after.

## Known in this build

- **A person or creature hurt while in no fight shows no hit recovery or knockdown,** by a trap or a harmful pool, or by
  a stray shot under `dbg combat shotpass off`
  ([ACTOR-NO-FIGHT-HIT-NOT-SHOWN-70](../../bugs/ACTOR-NO-FIGHT-HIT-NOT-SHOWN-70.md)).
- **A person's shield is drawn only in a fight;** outside one the arm is bare
  ([ACTOR-SHIELD-HIDDEN-OUT-OF-FIGHT-69](../../bugs/ACTOR-SHIELD-HIDDEN-OUT-OF-FIGHT-69.md)).
- **What a person or creature holds is fixed per model when the game is built,** not taken from what it has equipped
  in play ([ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69](../../bugs/ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69.md)).
- **A ranged fighter has no arrow or bolt in the hand,** and its shot or thrown weapon flies as a few particles instead
  of its model ([ACTOR-SHOT-NO-MODEL-69](../../bugs/ACTOR-SHOT-NO-MODEL-69.md)).
- **A fighter never changes weapon during a fight:** an archer does not switch to its melee weapon up close or when out
  of rounds
  ([ACTOR-FIGHT-WEAPON-NEVER-RERATED-69](../../bugs/ACTOR-FIGHT-WEAPON-NEVER-RERATED-69.md)).
- **A body's search shows what the game data held for the person,** not what a script, Companion Share or a kept round
  gave it, so a mercenary's contract gold and the player's arrows are not on the body
  ([BODY-SEARCH-NOT-ACTOR-RECORD-70](../../bugs/BODY-SEARCH-NOT-ACTOR-RECORD-70.md)).
- **The storm sprites' see-through parts are not dimmed at night** as their solid parts are, and their cost in a frame
  is measured on the emulator only: about 0.1 to 0.6 ms a frame in the emulator, depending on the look, with the
  measurement on the Pi 4B still to come. The eye-shielding pose is not in first person yet. The
  falling rain, snow and ash stay off by default until their cost in a frame is measured; the weathers' sky, sounds and
  storm sprites are on.
- **A tree's trunk collision lies across links of the path grid** that Seyda Neen's residents walk, so a walk can stop
  there ([TREE-COLLISION-ON-PATHGRID-70](../../bugs/TREE-COLLISION-ON-PATHGRID-70.md)).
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
- **The builder still takes a room's models out of whole packs elsewhere:** the image step's room checks and room fits
  and the interiors stage's early room heap check read whole packs for a few kilobytes of models; the image is the same
  either way ([BUILD-ROOM-MODELS-WHOLE-PACKS-70](../../bugs/BUILD-ROOM-MODELS-WHOLE-PACKS-70.md)).
- **The open entries of v0.0.69's list stand,** the game rules first. The
  [Known list of v0.0.70-dev6](RELEASE-v0.0.70-dev6.md#known-in-this-build), the
  [Known list of v0.0.70-dev5](RELEASE-v0.0.70-dev5.md#known-in-this-build), the
  [Known list of v0.0.70-dev4](RELEASE-v0.0.70-dev4.md#known-in-this-build), the
  [Known list of v0.0.70-dev3](RELEASE-v0.0.70-dev3.md#known-in-this-build), the
  [Known list of v0.0.70-dev2](RELEASE-v0.0.70-dev2.md#known-in-this-build), the
  [Known list of v0.0.70-dev1](RELEASE-v0.0.70-dev1.md#known-in-this-build), the
  [Known list of v0.0.69-dev9](RELEASE-v0.0.69-dev9.md#known-in-this-build) and the lists before it stand, except what
  is fixed above. Every other open entry is in the [bug tracker](../../BUGS.md).
