# AmiWind v0.0.69: Fix The World After You Put It Together

_Last updated with AmiWind v0.0.69 (28 November 2026)._

Release, 28 November 2026. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.68: Solstheim Is Here](RELEASE-v0.0.68.md). Made from the ninth development snapshot, v0.0.69-dev9, with the
version and these documents on top, from the build and caches of that snapshot; it carries all nine snapshots:
[dev1](RELEASE-v0.0.69-dev1.md), [dev2](RELEASE-v0.0.69-dev2.md), [dev3](RELEASE-v0.0.69-dev3.md),
[dev4](RELEASE-v0.0.69-dev4.md), [dev5](RELEASE-v0.0.69-dev5.md), [dev6](RELEASE-v0.0.69-dev6.md),
[dev7](RELEASE-v0.0.69-dev7.md), [dev8](RELEASE-v0.0.69-dev8.md) and [dev9](RELEASE-v0.0.69-dev9.md). Each snapshot's
notes hold the full detail of its changes and how each was checked. Its emulator presets,
`AmiWind-v0.0.69-FS-UAE.fs-uae` and `AmiWind-v0.0.69-WinUAE.uae`, both start with 32 MB of Fast RAM, which the game needs.

The version is titled Fix The World After You Put It Together.

## What v0.0.69 is

v0.0.69 mends the world that v0.0.68 put together. It answers a long play report and the lists of what the earlier
versions left open: the people of the world hold the weapons, shields and lights of their own records, fight with their
own animations and shoot the rounds they carry; plants, mushrooms and items are picked, aimed at, drawn and dropped as
they should be; the walking residents of Seyda Neen no longer snap back; voiced characters move their mouths; the sneak
key toggles again; the scripts' clock follows the game's, so the night events of the game can start, and the scripts that
wait for an actor's travel get their answer, so Fargoth's night walk goes on to his stump; the werewolf form follows the
game's rules; and a quest debugger, `dbg quest`, shows every stage of every quest. The open sea off Solstheim has no
invisible wall any more, a place shows on the world map as soon as any cell of it is explored, and the game finds a
usable screen mode on more graphics card setups.

The version carries no new world. Every room of the three game files stays in the game (1,134 of 1,134 interiors of
Morrowind, 96 of 96 of Tribunal and 98 of 98 of Bloodmoon, with the exterior cells of all three). Of the 1,074 scripts the
original game uses, 1,066 run and 7 more are AmiWind adaptations; all 236 of Tribunal's and all 310 of Bloodmoon's run.

What was seen in play is said on each snapshot's line in its notes. A line that says "covered by tests" was checked by
the test suite and the gates of its commit and is still to be seen in play; the [bug tracker](../../BUGS.md) keeps its
entry open until then. Of this version's changes, the map fix of dev1 was seen in play on its image, and the battle music
of dev8 was seen with a test engine in the combat test area; the rest is covered by tests and gates.

## New

### People, their weapons and their lights

- **A person whose own record carries a light holds it lit at night and puts it away by day** (dev9). Nobody whose record
  holds no light is given one: this is the original game's own rule for the people who carry one. Until now only the guards
  showed a light, and never indoors; of the 47 people records of the three game files that carry a light, 37 never showed
  it. All 47 now do, Fargoth among them, and so do 2 creature records that carry one. Outdoors the light is lit before
  06:00 and after 20:00 in the weathers that allow lights (clear, cloudy, foggy and overcast weather and an ash storm; not
  rain, thunder, blight, snow or a blizzard), and indoors at any hour in dark rooms where sleeping is allowed; by day it is
  put away. In a fight the shield comes first, and in water the light goes out. Each light is drawn as the person's own
  item model with its own flame
  ([NPC-CARRIED-LIGHTS-ONLY-GUARDS-69](../../bugs/NPC-CARRIED-LIGHTS-ONLY-GUARDS-69.md),
  [NPC-TORCH-NOT-PUT-AWAY-69](../../bugs/NPC-TORCH-NOT-PUT-AWAY-69.md);
  [the rule and its table](../../TORCH.md#the-lights-people-carry-by-their-own-record-v0069)). How many carried lights
  light their surroundings is a named budget, `dbg guardtorch budget N` (default 2, at most 5); every light keeps its flame.
- **Each actor holds its own weapon and shield** (dev7). What an actor holds comes from its own record, ranged fighters hold
  their bow, crossbow or thrown weapon, and 47 of the 58 armed creature records get a tag of bones and scale of their own;
  in dev8 every armed creature record is on such a model, the rieklings, the lich Barilzar (`lich_barilzar`) and the
  Centurion Archers included, and the creatures that are not two-legged use their own animation groups instead of the
  people's (26 of the 30 creature models that shared the human table). When the item tag tables are full, armed people met
  late in a session still show their weapon, shield and torch
  ([ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69](../../bugs/ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69.md),
  [CREATURE-OWN-TABLE-NO-ITEM-BONES-69](../../bugs/CREATURE-OWN-TABLE-NO-ITEM-BONES-69.md),
  [HELD-ITEM-TABLE-FULL-69](../../bugs/HELD-ITEM-TABLE-FULL-69.md)).
- **Swings, shots and draws follow the weapon's own animation** (dev7). Each swing and shot lasts as long as its weapon's
  own animation and lands on the shown hit or release moment; the weapon appears at the draw and goes at the put-away, and a
  draw while moving plays on the torso so the legs keep walking
  ([ACTOR-ATTACK-ONE-CLOCK-69](../../bugs/ACTOR-ATTACK-ONE-CLOCK-69.md)).
- **Armed people hold their weapons in their hands** (dev6), also the two Seyda Neen guards of the opening, who fought
  empty-handed ([NPC-WEAPON-GRIP-WRONG-69](../../bugs/NPC-WEAPON-GRIP-WRONG-69.md)).
- **Ranged fighters shoot the rounds their records carry** (dev9). The bow, crossbow and thrown fighters of the combat test
  area no longer start without ammunition, and out of rounds a fighter weighs its weapons as the original does: it takes up
  the best weapon it has left or raises its fists, and a creature fights with its own attacks
  ([ARENA-RANGED-NO-AMMO-69](../../bugs/ARENA-RANGED-NO-AMMO-69.md),
  [CREATURE-ARCHER-NO-DAMAGE-OUT-OF-ROUNDS-69](../../bugs/CREATURE-ARCHER-NO-DAMAGE-OUT-OF-ROUNDS-69.md)).
- **Voiced characters move their mouths** (dev6). Every voice line moves the speaker's mouth from its own loudness, and
  every voiced character whose face is drawn moves it from the original heads' talk shapes, in conversation and in the world
  alike ([NPC-TALK-MOUTH-STILL-69](../../bugs/NPC-TALK-MOUTH-STILL-69.md),
  [NPC-TALK-POSES-ONLY-OPENING-69](../../bugs/NPC-TALK-POSES-ONLY-OPENING-69.md)).
- **The werewolf form follows the game's rules** (dev8): the health is doubled and divided again on the change back, the
  attributes and skills stand at the game's settings and the player's own modifiers are given back, the run is faster only
  with the claws put away, nothing carried weighs in the form, the rest window only waits unless a bed is used, and a
  witness within the alarm radius makes the player a known werewolf and adds the bounty
  ([WEREWOLF-TRANSFORM-RULES-PARTIAL-68](../../bugs/WEREWOLF-TRANSFORM-RULES-PARTIAL-68.md),
  [WEREWOLF-RUN-SPEED-63](../../bugs/WEREWOLF-RUN-SPEED-63.md)); the kill count starts at zero again (dev7).

### Items, plants and the world

- **Plants, mushrooms, egg sacks, kollops, spore pods and ore rocks are picked with one press** (dev7), with the pick sound
  and no window; the option **Plant and mushroom picking** has two values, **AmiWind** (the default) and **Original**, which
  opens the original's container window. Stashes keep their window; Fargoth's hollow stump is one of them, and it holds his
  stash. Plants have measured aim boxes, so a plant is aimed at anywhere on it (
  [PLANT-BOX-AIM-69](../../bugs/PLANT-BOX-AIM-69.md), [FARGOTH-STASH-STUMP-69](../../bugs/FARGOTH-STASH-STUMP-69.md)).
- **Seyda Neen's outdoor plants, muck ponds and plant containers are drawn** (dev8): 392 plants, 24 green muck discs and 118
  plant containers that the aim offered with nothing standing where they were. A plant picked outdoors disappears until it
  refills. Every full build ends with a count of the outdoor plants of the three game files that nothing draws
  ([OUTDOOR-PLANTS-NOT-DRAWN-69](../../bugs/OUTDOOR-PLANTS-NOT-DRAWN-69.md),
  [PLANT-PICKED-OUTDOOR-STAYS-DRAWN-69](../../bugs/PLANT-PICKED-OUTDOOR-STAYS-DRAWN-69.md)).
- **Items without a name can be taken, and show their record id** (dev7, dev8): the burned-out torches of the Temple Sewers
  can be picked up, and a nameless object shows its record id in the focus box and the pick-up notice
  ([ITEM-NAMELESS-NOT-TAKEN-69](../../bugs/ITEM-NAMELESS-NOT-TAKEN-69.md),
  [ITEM-NAMELESS-NO-NAME-SHOWN-69](../../bugs/ITEM-NAMELESS-NO-NAME-SHOWN-69.md)). Items outdoors are drawn once, and the
  census office's table items are drawn whole, so the Iron Dagger shows its guard
  ([OUTDOOR-ITEM-CHIM-COPY-STAYS-69](../../bugs/OUTDOOR-ITEM-CHIM-COPY-STAYS-69.md),
  [ITEM-AIM-UNDER-OTHERS-69](../../bugs/ITEM-AIM-UNDER-OTHERS-69.md)).
- **A place shows on the world map as soon as any of its own cells is explored** (dev1), Raven Rock on Solstheim among
  them; seen in play ([MAP-PLACE-HIDDEN-IN-ITS-OWN-CELL-68](../../bugs/MAP-PLACE-HIDDEN-IN-ITS-OWN-CELL-68.md)).
- **The battle music starts in a fight again** (dev8), whichever way play began
  ([COMBAT-MUSIC-PLAYGROUND-SILENT-69](../../bugs/COMBAT-MUSIC-PLAYGROUND-SILENT-69.md)).

### Scripts, the console and the debug commands

- **The scripts' time values follow the game clock** (dev8): the hour, day, month, year and days passed are written from the
  clock, and a script's or the console's write moves the clock. The night events of the game, Fargoth's walk, the Bloodmoon
  werewolf nights and Raven Rock's night scripts, can start now
  ([MWSCRIPT-TIME-GLOBALS-NOT-CLOCK-69](../../bugs/MWSCRIPT-TIME-GLOBALS-NOT-CLOCK-69.md)).
- **Scripts that wait for an actor's travel or package get the answer** (dev9). Fargoth's night walk goes on from its first
  leg to his stump, and so do 35 other scripts that wait on a package: escorts, followers and freed slaves
  ([MWSCRIPT-PACKAGE-DONE-UNWIRED-69](../../bugs/MWSCRIPT-PACKAGE-DONE-UNWIRED-69.md)).
- **`dbg quest`, the quest debugger** (dev8): every stage of every quest from the game data with where each is set, a quest
  and stage box like `dbg tp`'s, set as the Journal does or quietly as SetJournalIndex does
  ([the quest debugger](../../WORLD_MAP_AND_JOURNAL.md#the-quest-debugger-dbg-quest-since-v0069)). `dbg tp lordvivec` and
  the other teleports to a person or creature stand the player beside it, facing it (dev7, dev8); `aw_aim actor` and
  `aw_aim follow` turn the view to an actor's chest; a placed container takes AddItem from the console and its own script.
- **The MWScript tracker is measured true again** (dev7): every function shows in-play and checked fields, a function is an
  AmiWind adaptation only when every step matches the original, and 133 scripts the original does not use are confirmed.

### On a graphics card and at the start

- **The game finds a usable screen mode on more graphics card setups** (dev2): the card's answer is checked, its modes are
  searched when the answer cannot be used, and the normal AGA screen opens when the card has no usable mode
  ([VIDEO-P96-MODEID-LOOKUP-FAILS-69](../../bugs/VIDEO-P96-MODEID-LOOKUP-FAILS-69.md)).
- **A video a script plays to its end cannot be skipped** (dev3), while the startup logo and the debug video still can
  ([MWSCRIPT-PLAYBINK-SKIP-FLAG-68](../../bugs/MWSCRIPT-PLAYBINK-SKIP-FLAG-68.md)).
- **The failed-load box names the place** (dev4, dev5), for example "Not enough memory to load Vivec, map vivec_city"
  ([LF5-BOX-DESTINATION-MAP-NAME-68](../../bugs/LF5-BOX-DESTINATION-MAP-NAME-68.md)).

## Also corrected, covered by tests and not yet seen in play

The bug tracker keeps the entries of the corrections below open until each is seen in play. Three corrections are
marked fixed in the bug tracker on the strength of their tests and are listed first.

- **Fixed:** items can be dropped in every room, also during the opening, and the census office's Limeware Platter can
  be taken (dev6; [DROP-REFUSED-CENSUS-ROOM-67](../../bugs/DROP-REFUSED-CENSUS-ROOM-67.md),
  [CENSUS-SHELF-PLATE-BAKED-67](../../bugs/CENSUS-SHELF-PLATE-BAKED-67.md)).
- **Fixed:** the journal's first-time hint leaves no empty box under the dialogue window (dev6;
  [UI-JOURNAL-HINT-EMPTY-BOX-67](../../bugs/UI-JOURNAL-HINT-EMPTY-BOX-67.md)).

- **Walking residents no longer stride ahead and snap back** (dev6), and residents whose ground is not loaded walk their
  routes and settle when it loads ([NPC-WALK-RUBBERBAND-69](../../bugs/NPC-WALK-RUBBERBAND-69.md),
  [NPC-WANDER-NOT-EXECUTED-35](../../bugs/NPC-WANDER-NOT-EXECUTED-35.md)).
- **The sneak key toggles again** and the crouched walk keeps the original's rate; the third-person body keeps pace with
  the ground (dev6; [PLAYER-SNEAK-NOT-HELD-69](../../bugs/PLAYER-SNEAK-NOT-HELD-69.md)).
- **No invisible wall in the open sea off Solstheim** (dev7): a creature collides only up to its drawn height, so a horker
  resting under the water no longer stops a player walking on the water
  ([SOL-SEA-INVISIBLE-BLOCKER-68](../../bugs/SOL-SEA-INVISIBLE-BLOCKER-68.md)).
- **The opening's dock-side guards and props go by the scripts' own Disable,** the census office captain's dialogue values
  are kept between his lines, and the opening's item sweep reads the right room (dev7;
  [CAPTAIN-SCRIPT-LOCALS-NOT-KEPT-69](../../bugs/CAPTAIN-SCRIPT-LOCALS-NOT-KEPT-69.md),
  [OPENING-SWEEP-BEFORE-STAMP-69](../../bugs/OPENING-SWEEP-BEFORE-STAMP-69.md)).
- **Held items take one class name a level** (dev9), so held weapons, shields and lights no longer grow the level's memory
  ([HELD-ITEM-NAME-HUNK-GROWS-68](../../bugs/HELD-ITEM-NAME-HUNK-GROWS-68.md)).

## Performance

- **Seyda Neen's frame:** the drawn outdoor plants add about a tenth more faces to the town's frame (an estimate, which
  fits its memory plan at 16 MB); the frame's measured faces and memory come with the build's own numbers.
- **The carried lights:** every carried light in view draws its flames, and at most two (the default) cast a dynamic light
  on the surroundings. The cost of each light in the frame is not measured yet (see Known).

## Builder and tools

- **The v0.0.68 release was built again from nothing and came out the same** (dev1): every game data file was identical to
  the released image. The check measured two weak spots, the expansion stages' use of their cores and the actor library's
  memory limit, both still open
  ([TRIBUNAL-STAGE-UNDERUSED-68](../../bugs/TRIBUNAL-STAGE-UNDERUSED-68.md),
  [BUILD-MEMPLAN-CHIM-5-OF-22-68](../../bugs/BUILD-MEMPLAN-CHIM-5-OF-22-68.md)). This release itself is made from the
  caches of the ninth snapshot's build and has not been built from nothing.
- **The check after an expansion world stage reads only that stage's own output** (dev8, dev9), so two expansion stages
  rebuilt side by side no longer stop the build
  ([BUILD-MODULE-STORE-CHECK-RACE-69](../../bugs/BUILD-MODULE-STORE-CHECK-RACE-69.md)).
- **The world's seams and store edges are checked by a gate test, the actor checks judge every placed actor, and the
  image's checks census every placed actor and the opening rooms' items** (dev6, dev7).
- **The bug tracker** takes every write under one lock, refuses a report page that has no entry, and links entries as
  probable variants or possibly related (dev6; [REGISTER-CONCURRENT-WRITE-LOST-67](../../bugs/REGISTER-CONCURRENT-WRITE-LOST-67.md)).
- **The Toolkit** shows script counts per land (dev7), and its version is 0.1.32.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this release

The checklist of [v0.0.68](RELEASE-v0.0.68.md#what-to-check-in-play) stands. In addition, none of the
following has been seen in play yet except where it says so:

- **The map.** Walk into Raven Rock on Solstheim and open the world map: the place's marker shows on the normal map once
  any cell of the place is explored (seen in play).
- **Fargoth's night walk.** Take the quest from Hrisskar in Arrille's Tradehouse and wait until night near the lighthouse
  of Seyda Neen: Fargoth leaves with his torch lit, walks his legs one after the other to his hollow stump in the swamp,
  and the stump holds his stash afterwards. By day his torch is put away.
- **A street at night.** Stand in Balmora's streets, or in Seyda Neen, after 20:00 in clear weather: the guards and the
  other people who carry a light hold it lit, each in its own model with its flame. In rain the lights are put away, in a
  fight a person with a shield holds the shield, and a person who walks into deep water loses the light. `dbg guardtorch`
  lists the carriers in view; `dbg guardtorch budget 5` lets five lights light their surroundings.
- **The bow fighters of the combat test area.** Start a fight with the parade's archers: each shoots its rounds, and when
  they are out it takes up a melee weapon, or raises its fists, and comes at the player.
- **Weapons and creatures.** Fight armed people in several towns and meet a skeleton, a dremora, a goblin, a nix-hound and
  the rieklings: each holds the weapon and shield of its record and moves with its own animations. Watch a fighter draw
  while walking: the weapon appears at the draw and the legs keep walking.
- **Plants.** Pick a comberry, a marshmerrow plant, a mushroom and an egg sack: one press takes the ingredient, the pick
  sound plays and no window opens. In the options set **Plant and mushroom picking** to **Original**: the plants open the
  container window. North of Seyda Neen the Draggle-Tails, lily pads, roots and green muck ponds are drawn; a plant picked
  outdoors disappears and comes back when it refills.
- **Items.** In the Temple Sewers aim at a burned-out torch: its record id shows and it can be taken. In the Census and
  Excise Office aim at the Iron Dagger on the table and the Limeware Platter on the shelf: both show their names and can
  be taken. Drop an item in a tomb, a house and the first room of the office: it lies where it was dropped.
- **Walking, sneaking, talking.** Watch the walking residents of Seyda Neen: they move steadily. Press the sneak key once:
  the player stays crouched until the next press. Talk to Socucius Ergalla and other voiced characters: the mouth moves
  with each line.
- **The sea off Solstheim.** Walk on the water with Water Walking west from Khuul: there is no wall in the open sea.
- **The werewolf and the debug commands.** Change into the werewolf with `becomewerewolf`: `dbg werewolf` shows the doubled
  health and the stats at the game's settings. `dbg quest ms_lookout` lists the stages with where each is set; `dbg tp
  lordvivec` stands the player beside Lord Vivec in his palace.
- **The battle music.** In the combat test area start a fight from the menu's quick start: the battle music plays for the
  whole fight (seen with a test engine).
- **A graphics card.** On an Amiga with a graphics card, the console's lines show the mode offered, why it was refused and
  the mode chosen; the test suite has covered this only, and a log from an affected setup will confirm it.

## Known in this build

The [MWScript tracker](../../MWSCRIPT_FEATURES.md) shows how many of the game's scripts run and what each function does in
play; the [CHIM progress tracker](../../chim/PROGRESS_TRACKER.md) shows how far each land and part has come.

- **A fighter weighs its weapons again only when its rounds run out or come back,** not at every action: an archer does not
  change to its melee weapon up close and does not back away
  ([ACTOR-FIGHT-WEAPON-NEVER-RERATED-69](../../bugs/ACTOR-FIGHT-WEAPON-NEVER-RERATED-69.md)). A weapon or shield that breaks
  in a fight stays drawn and keeps its stance
  ([ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69](../../bugs/ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69.md)).
- **The frame cost of the carried lights is not measured.** The budget's default of 2 was chosen for the guard torches in
  v0.0.28; the frame time with 0, 2, 4 and 5 lights is still to be taken at 32 MB Fast on the emulator and on the Pi 4B. A
  night street can show 3 to 5 carriers near one another: the two nearest are lit and the rest keep their flames.
- **NPC weapon use does not follow the original yet** in its stance, attack types, reach, blocking and bows; the grip, the
  held weapon and the swing's length are fixed, the rest is still to do, as one piece of work.
- **An armed creature with a shield swings in an odd way:** the shield is drawn on the striking hand and the weapon is not
  seen, and the creature uses the hand-to-hand swing instead of its weapon's attack
  ([CREATURE-SHIELD-ON-STRIKING-HAND-69](../../bugs/CREATURE-SHIELD-ON-STRIKING-HAND-69.md),
  [CREATURE-ARMED-SWINGS-HANDTOHAND-69](../../bugs/CREATURE-ARMED-SWINGS-HANDTOHAND-69.md)). A creature's carried weapon is
  not drawn in combat for some records ([CREATURE-COMBAT-WEAPON-54](../../bugs/CREATURE-COMBAT-WEAPON-54.md)), and the
  nix-hound's model looks coarse.
- **The console refuses the original's Set line** (Set NAME to VALUE) as an unknown command
  ([CONSOLE-SET-UNKNOWN-69](../../bugs/CONSOLE-SET-UNKNOWN-69.md)).
- **The coarse terrain of Seyda Neen's map fills in small ponds and dips,** so some lily pads and roots are hidden under
  it ([SEYDA-GROUND-BRIDGES-PONDS-69](../../bugs/SEYDA-GROUND-BRIDGES-PONDS-69.md)); lantern hooks, ropes, the inn sign, road
  signs and chimney smoke of the town are drawn by nothing yet
  ([SEYDA-FRAME-DEFERRED-REFS-69](../../bugs/SEYDA-FRAME-DEFERRED-REFS-69.md)).
- **The plant pick under Original is not complete:** the small mushrooms and bracket fungi keep their one-press pick under
  both values; finishing it is still to do.
- **The werewolf form is not complete:** it can still take items, open containers, read books and use activators; the view
  keeps the player's eye height with no werewolf overlay or field of view; there is no werewolf icon on the HUD; and the
  game's werewolf lines are not in the image
  ([WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69](../../bugs/WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69.md)). Silver weapons do no extra damage
  against a werewolf and its sounds are missing
  ([WEREWOLF-FIGHT-RULES-LEFT-68](../../bugs/WEREWOLF-FIGHT-RULES-LEFT-68.md)), and the outer-measures reduction leaves the
  werewolf's head whole ([WEREWOLF-HEAD-NOT-REDUCED-68](../../bugs/WEREWOLF-HEAD-NOT-REDUCED-68.md)).
- **A bow is held in the right hand** where the original attaches it to the left hand's weapon bone
  ([NPC-BOW-RIGHT-HAND-69](../../bugs/NPC-BOW-RIGHT-HAND-69.md)); **a fast walker plays the run animation**
  ([PLAYER-WALK-PLAYS-RUN-GROUP-69](../../bugs/PLAYER-WALK-PLAYS-RUN-GROUP-69.md)); the opening's people still differ from
  the rest of the world in some of the paths they use, which is still to do.
- **The open entries of v0.0.68's Known list stand**:
  [Water Walking is applied deep under the water](../../bugs/WATER-WALKING-DEEP-CAST-NOT-REFUSED-68.md),
  [the walk in storms is not slowed](../../bugs/STORM-WALK-NOT-SLOWED-68.md),
  [the Companion Share entry](../../bugs/DIALOGUE-COMPANION-SHARE-MISSING-68.md),
  [conversation with creatures](../../bugs/DIALOGUE-CREATURE-SPEAKERS-66.md),
  [the ice wall of Penumbra](../../bugs/PENUMBRA-ICE-WALL-NO-PASSAGE-68.md),
  [water ripples under actors](../../bugs/WATER-RIPPLES-UNDER-ACTORS-MISSING-68.md),
  [each weather's cloud picture](../../bugs/WEATHER-CLOUD-TEXTURES-68.md),
  [the journal's topic letter index](../../bugs/JOURNAL-TOPIC-LETTER-INDEX-68.md),
  [a box's destination map name](../../bugs/LF5-BOX-DESTINATION-MAP-NAME-68.md) (the box now names the place and its map
  file and offers OK only; Load Game and New Game follow),
  [the districts' frame rate](../../bugs/DISTRICT-FRAME-RATE-LOW-67.md), the
  [skip flag of played videos](../../bugs/MWSCRIPT-PLAYBINK-SKIP-FLAG-68.md) (changed in dev3, to be seen in play) and four
  builder items
  ([the Tribunal stage's cores](../../bugs/TRIBUNAL-STAGE-UNDERUSED-68.md),
  [the memory plan](../../bugs/BUILD-MEMPLAN-CHIM-5-OF-22-68.md),
  [cache key lookups](../../bugs/CACHE-KEY-LOOKUP-NO-USE-68.md),
  [the janitor](../../bugs/JANITOR-KEEPS-RUNS-OF-FINISHED-REQUESTS-68.md)). They are taken in that order, the game rules
  first.
- **The build monitor's first minutes:** [TOOLKIT-MONITOR-BLIND-PHASES-36](../../bugs/TOOLKIT-MONITOR-BLIND-PHASES-36.md).
- **Trees and distance:** the rally trees and the see-through fix are off by default and not seen in play; the region
  distance of Solstheim is a trial until the frame rate is measured on real hardware. Akulakhan's Chamber keeps its old
  look, as it cannot hold its end poses within 32 MB yet.
- From [v0.0.68](RELEASE-v0.0.68.md#known-in-this-build) and [v0.0.67](RELEASE-v0.0.67.md#known-in-this-build): their Known
  lists stand for what is not named here. Every other open entry is in the [bug tracker](../../BUGS.md).
