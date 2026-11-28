# AmiWind v0.0.69-dev8 (in development)

_Last updated with AmiWind v0.0.69-dev8 (28 November 2026)._

Development snapshot, 28 November 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.68: Solstheim Is Here](RELEASE-v0.0.68.md). Previous snapshot: [v0.0.69-dev7](RELEASE-v0.0.69-dev7.md).

The eighth snapshot of v0.0.69, whose title is "Fix The World After You Put It Together". It draws what the world
showed as offered but empty, and makes the game's clock reach its scripts. Seyda Neen's outdoor plants, green muck ponds
and plant containers are drawn, and a plant picked outdoors disappears until it refills; the battle music starts in a
fight again; the scripts' time of day and date follow the game clock, so the night events of the game can start; a quest
debugger, `dbg quest`, shows every stage of every quest and where it is set; and the werewolf form follows the game's
rules for health, attributes, speed, witnesses and rest. Its emulator presets, `AmiWind-v0.0.69-dev8-FS-UAE.fs-uae`
and `AmiWind-v0.0.69-dev8-WinUAE.uae`, both start with 32 MB of Fast RAM, which the game needs. Every change below is
covered by tests and the gate of its commit; the ones marked as not yet seen in play are listed in the checklist.

## New since v0.0.69-dev7

### The world's plants and items

- **Seyda Neen's outdoor plants, muck ponds and plant containers are drawn.** The town's own cells now draw 392 plants
  (lily pads, Bitter Coast roots, moss and vines), 24 green muck discs, one of them under Fargoth's stump, and 118 plant
  containers that the aim offered with nothing standing where they were: Draggle-Tails, kollop shells, Heather,
  Marshmerrow, Black Anther, Willow Flower, Corkbulb, Comberry, Hackle-lo, Gold Kanet and Stoneflower. They are drawn
  as the island's other outdoor plants are. A build switch chooses meshes (the default) or sprites for the roots, moss
  and vines; the lily pads, the muck discs and the plant containers stay meshes under both values. Every full build now
  ends with a count of the outdoor plants of the three game files that nothing draws; the 12 pieces of the Telvanni
  stronghold's construction stages are the known gap in it
  ([OUTDOOR-PLANTS-NOT-DRAWN-69](../../bugs/OUTDOOR-PLANTS-NOT-DRAWN-69.md),
  PLANT-PICK-COMPLETION-69). The frame's measured faces and memory
  come with this build's own numbers; the estimate is about a tenth more faces in the town's frame, which fits its
  memory plan at 16 MB.
- **A plant picked outdoors disappears until it refills.** The plant is taken out of the view by its world pieces, as one
  in a room is, and comes back when it grows back
  ([PLANT-PICKED-OUTDOOR-STAYS-DRAWN-69](../../bugs/PLANT-PICKED-OUTDOOR-STAYS-DRAWN-69.md)).
- **An object without a name shows its record id.** In the focus box and in the pick-up notice, every object but an
  activator whose record has no name is shown by its record id, as OpenMW does; the hidden markers stay out. The burned-out
  torches of the Temple Sewers West show their id when aimed at
  ([ITEM-NAMELESS-NO-NAME-SHOWN-69](../../bugs/ITEM-NAMELESS-NO-NAME-SHOWN-69.md)).
- **A placed container takes AddItem from the console and from its own script.** All three forms reach its contents:
  another object's script naming the container, the container's own script and the console with the container as the target
  ([CONSOLE-ADDITEM-PLACED-CONTAINER-69](../../bugs/CONSOLE-ADDITEM-PLACED-CONTAINER-69.md)). The console's RemoveItem and
  GetItemCount on the player also find an item that no script names and nobody carries, by its catalogue id, as AddItem
  gives it ([CONSOLE-GETITEMCOUNT-UNNAMED-ITEM-66](../../bugs/CONSOLE-GETITEMCOUNT-UNNAMED-ITEM-66.md)).

### The game clock and the scripts

- **The scripts' time values follow the game clock.** GameHour, Day, Month, Year and DaysPassed are written from the
  clock once a game minute, and a script's or the console's write of one of them moves the clock. Until now every script
  read the data file's start values for ever, so the night events never started: Fargoth's walk to his hiding place and
  the filling of his stump, the Bloodmoon werewolf nights, Raven Rock's night scripts and the others that read the hour
  ([MWSCRIPT-TIME-GLOBALS-NOT-CLOCK-69](../../bugs/MWSCRIPT-TIME-GLOBALS-NOT-CLOCK-69.md),
  SCRIPTED-EVENTS-CENSUS-62).

### Fighting and the werewolf

- **The battle music starts in a fight again.** The title music ended only when a new game began, so play begun by any
  other route, a loaded save, the quick start, a console or debug map or the combat test area, kept the title music through
  the whole fight. It now ends when play begins. A check in the combat test area with this change showed the battle music
  for the whole fight
  ([COMBAT-MUSIC-PLAYGROUND-SILENT-69](../../bugs/COMBAT-MUSIC-PLAYGROUND-SILENT-69.md)).
- **Creatures with a skeleton of their own keep their weapon and shield bones.** Every armed creature record is on a model
  with its item tag, the rieklings, the lich Barilzar (`lich_barilzar`) and the Centurion Archers included, and a creature
  that is not two-legged uses its own animation groups instead of the people's: 26 of the 30 creature models on the shared
  human table, goblins, Almalexia, ash creatures, daedroths and nix-hounds among them, no longer take the human stance,
  draw and swing
  ([CREATURE-OWN-TABLE-NO-ITEM-BONES-69](../../bugs/CREATURE-OWN-TABLE-NO-ITEM-BONES-69.md),
  [CREATURE-NIXHOUND-HUMAN-MOVES-67](../../bugs/CREATURE-NIXHOUND-HUMAN-MOVES-67.md)).
- **The werewolf form follows the game's rules.** The change doubles the health and divides it again on the change back;
  the werewolf's attributes and skills stand at the game's settings whatever fortified them, and the player's own
  modifiers are given back afterwards; the run is faster only with the claws put away, and nothing carried weighs in the
  form; the rest window only waits unless a bed is used; a witness within the alarm radius makes the player a known
  werewolf and, when the witness reports it, adds the bounty. The werewolf body and the arms are drawn as in v0.0.68
  ([WEREWOLF-TRANSFORM-RULES-PARTIAL-68](../../bugs/WEREWOLF-TRANSFORM-RULES-PARTIAL-68.md),
  [WEREWOLF-STATS-FORTIFY-ON-TOP-69](../../bugs/WEREWOLF-STATS-FORTIFY-ON-TOP-69.md),
  [WEREWOLF-RUN-SPEED-63](../../bugs/WEREWOLF-RUN-SPEED-63.md)). The refusals of the form are still to come
  (see Known).

### Console and debug commands

- **`dbg quest`, the quest debugger.** `dbg quest` with a quest's id or words lists every stage of the quest from the game
  data: its index, the entry's text and, under each stage, the dialogue answers and scripts that set it. The stage the game
  is at is marked and so are the stages earned, with their date. `dbg quest ID N` sets a stage as a script's Journal does,
  with the dated entry and the notice and never lower; `dbg quest ID N quiet` sets it as SetJournalIndex does, the index
  alone, also lower. `dbg quest list` shows the started quests with their stage, and `dbg quest` alone opens a list box
  like `dbg tp`'s with every quest, the started first, and a stage box for the quest you choose
  ([DBG-QUEST-STAGES-69](../../WORLD_MAP_AND_JOURNAL.md#the-quest-debugger-dbg-quest-since-v0069)). The image carries a
  table of where each stage is set: 3,474 rows for 743 of the 758 journal quests of the three game files.
- **`aw_aim actor` and `aw_aim follow`.** `aw_aim actor NAME` turns the view once to the chest of the nearest living actor
  or the one the name picks; `aw_aim follow NAME` keeps it there each frame while the player stays in play, and
  `aw_aim follow off` ends it. It serves the weapon parade, which films each fighter
  (PARADE-CAMERA-FACES-FIGHTER-69).
- **`dbg tp` finds a person or creature by name.** The teleport to a being, `dbg tp lordvivec` and the Beings rows of the
  list, found no living actor and put nobody beside it; it now stands the player beside the being, facing it, on its
  floor. Outdoors it waits up to 3 seconds for an actor that joins the scene after the arrival
  ([DBG-TP-BEING-RESIDENT-NOT-FOUND-69](../../bugs/DBG-TP-BEING-RESIDENT-NOT-FOUND-69.md)).

### Documents

- The actor records page and the roadmap name the lich Barilzar by his record, `lich_barilzar`, and not by a file name.
  The notes of v0.0.69-dev7 stay as they were shipped; this correction is the one that stands
  ([DOCS-BARILZAR-FILE-NAME-69](../../bugs/DOCS-BARILZAR-FILE-NAME-69.md)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.69-dev7](RELEASE-v0.0.69-dev7.md#in-game-checklist-for-this-snapshot) stands. In addition, none
of the following has been seen in play yet except where it says so:

- **Fargoth's night walk.** Take the quest from Hrisskar in Arrille's Tradehouse, then wait on top of the lighthouse of
  Seyda Neen until night: the script on the lighthouse's top lets Fargoth sneak to his hollow stump in the swamp, and the
  stump holds his stash afterwards. The hour and the date the scripts read advance with the game clock.
- **Outdoor plants.** North of Seyda Neen the Draggle-Tails and the lily pads, roots and green muck ponds are drawn. Pick a
  plant outdoors: it disappears at the pick and comes back when it refills. The stump of Fargoth is drawn with the green
  muck under it.
- **A nameless object.** In the Temple Sewers West aim at a burned-out torch: its record id shows in the focus box, and
  the pick-up notice names it.
- **The battle music.** In the combat test area start a fight from the menu's quick start: the battle music plays for the
  whole fight and the explore music returns after it. (The change was seen with a test engine in the combat test area.)
- **The quest debugger.** `dbg quest ms_lookout` lists the stages 10, 20, 30, 40 and 100 with where each is set; `dbg quest
  ms_lookout 30` sets a stage with its journal entry; `dbg quest` alone opens the list box, Enter opens a quest's stage
  box, Enter on a stage sets it and Space sets it quietly.
- **The view to an actor.** In the combat test area `aw_aim follow` keeps the view on the fighter; `aw_aim follow off`
  lets the view go.
- **A teleport to a being.** `dbg tp lordvivec` stands the player beside Lord Vivec in his palace, facing him.
- **The werewolf form, in first and third person.** Change into the werewolf with `becomewerewolf`: `dbg werewolf` shows
  the doubled health and the stats at the game's settings, a Speed bonus of the birthsign does not add to the Speed, the
  run with the claws put away is faster than with them readied, the rest window only waits, and a person who sees the change
  and reports it adds the bounty. `undowerewolf` gives the health and the own attributes back.
- **Armed creatures.** Meet a skeleton, a dremora, a goblin, a nix-hound and the rieklings: each holds the weapon and
  shield of its record and moves with its own animations, a nix-hound like a four-legged animal.

## Known in this build

- **NPC weapon use does not follow the original yet** in its stance, attack types, reach, blocking and bows; the grip, the
  held weapon and the swing's length are fixed, the rest is planned as one item (NPC-WEAPON-USE-PARITY-69).
- **People who carry a torch do not light it at night yet,** and only guards carry a light, at most two lit at once
  ([NPC-CARRIED-LIGHTS-ONLY-GUARDS-69](../../bugs/NPC-CARRIED-LIGHTS-ONLY-GUARDS-69.md)).
- **The combat playground's bow, crossbow and thrown fighters have no ammunition** at their first shot, so they fall back to
  hand to hand ([ARENA-RANGED-NO-AMMO-69](../../bugs/ARENA-RANGED-NO-AMMO-69.md)).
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
- From [v0.0.69-dev7](RELEASE-v0.0.69-dev7.md#known-in-this-build) and the snapshots before it: their Known lists stand,
  except what is fixed above. Every other open entry is in the [bug tracker](../../BUGS.md).
