# AmiWind v0.0.69-dev9 (in development)

_Last updated with AmiWind v0.0.69-dev9 (28 November 2026)._

Development snapshot, 28 November 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.68: Solstheim Is Here](RELEASE-v0.0.68.md). Previous snapshot: [v0.0.69-dev8](RELEASE-v0.0.69-dev8.md).

The ninth snapshot of v0.0.69, whose title is "Fix The World After You Put It Together". It gives the people of the world
their lights and their arrows back, and lets scripts see when an actor's walk has ended. A person whose own record carries
a light now holds it lit at night and puts it away by day, by the original game's own rule (nobody else is given one); the bow, crossbow and thrown-weapon fighters of
the combat test area shoot the rounds their records carry and take up a melee weapon or their fists when the rounds run
out; and the scripts that wait for an actor's travel to finish now get their answer, so Fargoth's night walk goes on to his
stump. Its emulator presets, `AmiWind-v0.0.69-dev9-FS-UAE.fs-uae` and `AmiWind-v0.0.69-dev9-WinUAE.uae`, both start with
32 MB of Fast RAM, which the game needs. Every change below is covered by tests and the gate of its commit; none has been
seen in play yet, and the checklist lists what to look at.

## New since v0.0.69-dev8

### People and their lights

- **A person whose own record carries a light holds it lit at night and puts it away by day.** Nobody whose record holds no
  light is given one: this is the original game's own rule for the people who carry one. Until now only the guards showed a
  light, and only the standard torch, never indoors; of the 47 people records of the three game files that carry a light,
  37 never showed it. All 47 now do, Fargoth among them (his `torch_infinite_time`), and so do 2 creature records that
  carry one. The rule is the original's: outdoors before 06:00 and after 20:00 in the weathers that allow lights (clear,
  cloudy, foggy and overcast weather and an ash storm; not rain, thunder, blight, snow or a blizzard), and indoors at any
  hour in dark rooms where sleeping is allowed; the light is put away by day. In a fight the shield comes first: a person
  with a shield holds the shield, and a person with a two-handed weapon, a bow, a crossbow or bare fists holds nothing.
  In water the light goes out. Each light is drawn as the person's own item model with its own flame, placed on the hand
  as the player's held light is; a dead person keeps what it held and a werewolf holds nothing
  ([NPC-CARRIED-LIGHTS-ONLY-GUARDS-69](../../bugs/NPC-CARRIED-LIGHTS-ONLY-GUARDS-69.md),
  [NPC-TORCH-NOT-PUT-AWAY-69](../../bugs/NPC-TORCH-NOT-PUT-AWAY-69.md);
  [the rule and its table](../../TORCH.md#the-lights-people-carry-by-their-own-record-v0069)).
- **How many carried lights light their surroundings is a named budget.** Every carried light in view draws its flames, and
  at most `dbg guardtorch budget N` of them cast a dynamic light on the surroundings: the nearest ones within reach whose
  flame can be seen from the eye. The default is 2, the number the guard torches have had since v0.0.28, and the most is 5;
  `dbg guardtorch` shows the carriers and what the budget left unlit, never silently. The cost of each light in the frame
  is not measured yet (see Known).
- **Held items take one class name a level.** Every held weapon, shield or light shown no longer takes a name string of its
  own in the level's memory; the item takes the class name once
  ([HELD-ITEM-NAME-HUNK-GROWS-68](../../bugs/HELD-ITEM-NAME-HUNK-GROWS-68.md)).

### Ranged fighters

- **Ranged fighters shoot the rounds their records carry.** A fighter that was spawned from its record id, as the combat
  test area spawns its fighters, had no rounds at all, so every bow, crossbow and thrown fighter of the playground was out of
  ammunition at its first shot and fell back to hand to hand. The rounds are now read from the record's own inventory, and
  counted for the fight that shoots them: the five archers of the parade and the skeleton archer carry 50 to 80 each
  ([ARENA-RANGED-NO-AMMO-69](../../bugs/ARENA-RANGED-NO-AMMO-69.md), RANGED-ROUNDS-READ-ONCE-69: the count of rounds is
  read for every fight).
- **Out of rounds, a fighter weighs its weapons as the original does.** A bow or crossbow with no rounds counts for
  nothing (a thrown weapon is its own round); the fighter takes up the best weapon it has left, its stance and its held
  model changing at once, or, with nothing better, puts its weapon away and raises its fists. A creature fights with its own
  attacks again; before, a creature archer out of rounds did no damage at all
  (CREATURE-ARCHER-NO-DAMAGE-OUT-OF-ROUNDS-69). Adding rounds to a placed fighter by script or from the console makes it
  weigh its weapons again, so it takes the bow up and shoots. `dbg combat` counts the weighings.

### Scripts and Fargoth

- **Scripts that wait for an actor's travel to end get the answer.** `GetAIPackageDone` and `GetCurrentAIPackage` were never
  connected to the actors' own packages, so every script read "no package" and "not done", and a walk that waits for each
  leg of its travel stood at the first leg. They now tell the truth for travel, follow and escort packages and for wander
  packages that do not repeat. Fargoth's night walk goes on from his first leg to his stump, and so do 35 other scripts that
  wait on a package: escorts, followers and freed slaves among them
  (MWSCRIPT-PACKAGE-DONE-UNWIRED-69,
  [FARGOTH-STASH-STUMP-69](../../bugs/FARGOTH-STASH-STUMP-69.md); the scripts' hour and date followed the game clock from
  v0.0.69-dev8, and the notes of that snapshot said the walk could then start: it started, and stood at its first leg).
  A test runs such a walk through the script interpreter; [the page](../../MWSCRIPT_BYTECODE.md) has the rules.

### The builder

- **The check after an expansion world stage reads only that stage's own output.** Two expansion stages rebuilt side by side
  no longer stop the build because the check of one found the other's output half written
  (BUILD-MODULE-STORE-CHECK-RACE-69). The change was already in the v0.0.69-dev8 build; the notes of that snapshot did not
  name it.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.69-dev8](RELEASE-v0.0.69-dev8.md#in-game-checklist-for-this-snapshot) stands, apart from the first
point, which this snapshot changes. None of the following has been seen in play yet:

- **Fargoth's night walk.** Take the quest from Hrisskar in Arrille's Tradehouse and wait until night near the lighthouse of
  Seyda Neen: Fargoth leaves with his torch lit, walks his legs one after the other to his hollow stump in the swamp, and
  the stump holds his stash afterwards. By day his torch is put away.
- **A street at night with people's own lights.** Stand in Balmora's streets, or in Seyda Neen, after 20:00 in clear
  weather: the guards and the other people who carry a light hold it lit, each in its own model with its flame. In rain the
  lights are put away, in a fight a person with a shield holds the shield, and a person who walks into deep water loses the
  light. Indoors, a dark room where sleeping is allowed shows its people with their lights.
- **The budget.** `dbg guardtorch` lists the carriers in view, the lights cast and the lights beyond the budget;
  `dbg guardtorch budget 5` lets five carried lights light their surroundings, `dbg guardtorch budget 0` none (their flames
  stay); the budget is not saved.
- **The bow fighters of the combat test area.** Start a fight with the parade's archers: each shoots its rounds, and when
  the rounds are out it takes up a melee weapon, or raises its fists, and comes at the player; a creature archer fights with
  its own attacks. `dbg combat` counts the shots and the weighings.
- **A script's wait.** An escort or follower script that waits for its travel, such as a freed slave's walk, goes on to its
  next step when the travel has ended.

## Known in this build

- **A fighter weighs its weapons again only when its rounds run out or come back,** not at every action: an archer does not
  change to its melee weapon up close and does not back away
  ([ACTOR-FIGHT-WEAPON-NEVER-RERATED-69](../../bugs/ACTOR-FIGHT-WEAPON-NEVER-RERATED-69.md)). A weapon or shield that breaks
  in a fight stays drawn and keeps its stance
  ([ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69](../../bugs/ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69.md); the fighter out of rounds is
  handled as above).
- **The frame cost of the carried lights is not measured.** The budget's default of 2 was chosen for the guard torches in
  v0.0.28 and not measured; the frame time with 0, 2, 4 and 5 lights is still to be taken at 32 MB Fast on the emulator and on
  the Pi 4B, and the default stays until then. A night street can show 3 to 5 carriers near one another (Fort Frostmoth 5,
  Sadrith Mora and Wolverine Hall 4, Ald-ruhn and Seyda Neen 3): the two nearest are lit and the rest keep their flames.
- **NPC weapon use does not follow the original yet** in its stance, attack types, reach, blocking and bows; the grip, the
  held weapon and the swing's length are fixed, the rest is planned as one item (NPC-WEAPON-USE-PARITY-69).
- **An armed creature with a shield swings in an odd way:** the shield is drawn on the striking hand and the weapon is not
  seen, and the creature uses the hand-to-hand swing instead of its weapon's attack
  ([CREATURE-SHIELD-ON-STRIKING-HAND-69](../../bugs/CREATURE-SHIELD-ON-STRIKING-HAND-69.md),
  [CREATURE-ARMED-SWINGS-HANDTOHAND-69](../../bugs/CREATURE-ARMED-SWINGS-HANDTOHAND-69.md)). A creature's carried weapon is
  not drawn in combat for some records ([CREATURE-COMBAT-WEAPON-54](../../bugs/CREATURE-COMBAT-WEAPON-54.md)), and the
  nix-hound's model looks coarse (CREATURE-NIXHOUND-HUMAN-MOVES-67).
- **The console refuses the original's Set line** (Set NAME to VALUE) as an unknown command
  ([CONSOLE-SET-UNKNOWN-69](../../bugs/CONSOLE-SET-UNKNOWN-69.md)).
- **The coarse terrain of Seyda Neen's map fills in small ponds and dips,** so some lily pads and roots are hidden under
  it ([SEYDA-GROUND-BRIDGES-PONDS-69](../../bugs/SEYDA-GROUND-BRIDGES-PONDS-69.md)); lantern hooks, ropes, the inn sign, road
  signs and chimney smoke of the town are drawn by nothing yet
  ([SEYDA-FRAME-DEFERRED-REFS-69](../../bugs/SEYDA-FRAME-DEFERRED-REFS-69.md)).
- **The plant pick under Original is not complete:** the small mushrooms and bracket fungi keep their one-press pick under
  both values (PLANT-PICK-COMPLETION-69).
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
  the rest of the world in some of the paths they use (OPENING-ONE-PATH-65).
- **The open entries of v0.0.68's Known list stand** (KNOWN-68-OPEN-ENTRIES-69):
  [Water Walking is applied deep under the water](../../bugs/WATER-WALKING-DEEP-CAST-NOT-REFUSED-68.md),
  [the walk in storms is not slowed](../../bugs/STORM-WALK-NOT-SLOWED-68.md),
  [the skip flag of played videos](../../bugs/MWSCRIPT-PLAYBINK-SKIP-FLAG-68.md),
  [the Companion Share entry](../../bugs/DIALOGUE-COMPANION-SHARE-MISSING-68.md),
  [conversation with creatures](../../bugs/DIALOGUE-CREATURE-SPEAKERS-66.md),
  [the ice wall of Penumbra](../../bugs/PENUMBRA-ICE-WALL-NO-PASSAGE-68.md),
  [water ripples under actors](../../bugs/WATER-RIPPLES-UNDER-ACTORS-MISSING-68.md),
  [each weather's cloud picture](../../bugs/WEATHER-CLOUD-TEXTURES-68.md),
  [the journal's topic letter index](../../bugs/JOURNAL-TOPIC-LETTER-INDEX-68.md),
  [a box's destination map name](../../bugs/LF5-BOX-DESTINATION-MAP-NAME-68.md),
  [the districts' frame rate](../../bugs/DISTRICT-FRAME-RATE-LOW-67.md) and four builder items
  ([the Tribunal stage's cores](../../bugs/TRIBUNAL-STAGE-UNDERUSED-68.md),
  [the memory plan](../../bugs/BUILD-MEMPLAN-CHIM-5-OF-22-68.md),
  [cache key lookups](../../bugs/CACHE-KEY-LOOKUP-NO-USE-68.md),
  [the janitor](../../bugs/JANITOR-KEEPS-RUNS-OF-FINISHED-REQUESTS-68.md)). They are taken in that order, the game rules
  first.
- **The build monitor's first minutes:** [TOOLKIT-MONITOR-BLIND-PHASES-36](../../bugs/TOOLKIT-MONITOR-BLIND-PHASES-36.md).
- From [v0.0.69-dev8](RELEASE-v0.0.69-dev8.md#known-in-this-build) and the snapshots before it: their Known lists stand,
  except what is fixed above. Every other open entry is in the [bug tracker](../../BUGS.md).
