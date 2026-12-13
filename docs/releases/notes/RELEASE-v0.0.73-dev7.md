# AmiWind v0.0.73-dev7 (in development)

_Last updated with AmiWind v0.0.73-dev7 (13 December 2026)._

Development snapshot, 13 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.72: On The Roadmap Again](RELEASE-v0.0.72.md).

The seventh development snapshot of v0.0.73, Enchant, Automate And Repair. It carries the changes of
[v0.0.73-dev1](RELEASE-v0.0.73-dev1.md), [v0.0.73-dev2](RELEASE-v0.0.73-dev2.md),
[v0.0.73-dev3](RELEASE-v0.0.73-dev3.md), [v0.0.73-dev4](RELEASE-v0.0.73-dev4.md),
[v0.0.73-dev5](RELEASE-v0.0.73-dev5.md) and [v0.0.73-dev6](RELEASE-v0.0.73-dev6.md), and adds the changes below.
Its emulator presets, `AmiWind-v0.0.73-dev7-FS-UAE.fs-uae` and `AmiWind-v0.0.73-dev7-WinUAE.uae`, both start with 32 MB
of Fast RAM, which the game needs.

## New since v0.0.73-dev6

Most of this snapshot is tools for testing the game by script, and a few changes to enchanting. Every change below is
described as made, tested and gated.
Whether a change has been seen in play comes from the bug tracker's own records, as of 13 December 2026: a change with a
recorded test session in the emulator says so, and every other change is not yet seen in play.

### Enchanting

- **Other characters' enchanted weapons keep their spent charge in a saved game,** and a character that respawns
  forgets its charges before its spells and effects, so the respawn leaves a whole record.
  Not yet seen in play.
- **An enchanted arrow, bolt or thrown weapon casts its Cast When Strikes effect on the one it hits,** as in the
  original: the player's shots and a character's, at a hit only, once, before the damage, so that a Soultrap on the
  shot still takes the soul of a creature the shot kills. A shot spends no charge. The area burst of an area effect on
  the others near the hit, and a shot that hits a wall, are not done yet ([combat](../../COMBAT.md)).
  Not yet seen in play.
- **The soul trap shows its look where the soul is trapped.**
  Not yet seen in play.
- **`dbg soulgem`** gives a soul gem, filled with a creature's soul or empty, lists the soul gems carried and the souls
  held, and prints the soul traps, uses and recharges so far, so a test can recharge or enchant at once.
  Not yet seen in play.
### Walking to a thing and using it

- **`dbg goto` and `dbg interact`** walk the player to one placed person, creature or object (by record id, or by
  reference), face it and, for `interact`, use it the way the player does: open the dialogue, use the door, take the
  item, open the container. They walk with the player's own keys, run, teleport, or choose by themselves; `stop` and
  `status` end and show the run. They let a scripted test reach a named character and then talk to them, as quests
  need ([how to use them](../../FS-UAE-DEVELOPMENT.md)). Not yet seen in play.
- **`dbg goto ... path` and `dbg interact ... path`** follow the original's path grids to the target and step aside for
  people in the way, so a walk no longer needs a route saved beforehand where the grids lead there
  ([the pathfinding page](../../NPC_PATHFINDING.md)).
  Not yet seen in play.

### Automated fights

- **`dbg npcattack`, `dbg npcloot`, `dbg fightallhostiles` and `dbg autoheal`** play a fight for a test the way a player
  would, through the player's own controls and the game's combat rules: fight a chosen person or creature and loot the
  body, search a body alone, fight every enemy that is in combat with the player, and drink a healing potion or cast a
  healing spell when health falls to a chosen share. Each prints what it did
  ([automated fights](../../COMBAT.md#automated-fights-v0073)).
  `dbg npcattack` is seen in play in v0.0.73-dev8
  ([DBG-NPCATTACK-NO-SWINGS-73](../../bugs/DBG-NPCATTACK-NO-SWINGS-73.md)); the other three are not yet seen in play.

### Cameras and views for stills

- **The NPC gallery's views:** `dbg npcgallery view body, face, left, right, off` shows each character whole, face on and
  from either side, for stills ranked one by one ([the gallery](../../CHARACTER_MODEL_GALLERY.md)).
  Not yet seen in play.
- **`dbg levitate`** turns levitation on and off, moving as the Levitate spell does, and **`dbg cam fight`** watches a
  fight from outside while the player plays on ([camera marks](../../CAMERA_MARKS.md)).
  Not yet seen in play.
- **`dbg facetrack ID`** is a camera on the front of a person's or creature's face, or of a thing, keeping the head in
  the middle of the picture at the distance where it fits, optionally circling it (`orbit`, `dist N`), with a menu
  ([face tracking](../../CAMERA_MARKS.md#face-tracking), DBG-FACETRACK-73).
  Not yet seen in play.

### The stats gym and the macro library

- **The stats gym's kits are read from the file `id1/gym-kits.txt`** when a kit command runs: `dbg gym kits` lists them,
  `give` puts a set of gear on the player at a chosen condition and `ditch` takes exactly that set away again; the
  kits cover every training type and are gym copies only ([the stats gym](../../STATS_GYM.md)). The gym keeps the health the player arrived with, and its
  levelling is checked against the original's rules by a formula check.
  Not yet seen in play.
- **One library of test macros** in the repository (`tests/macros`), sorted by kind and run by name, each with a header
  saying what it tests ([macro library](../../MACROS.md), MACRO-LIBRARY-73).
  Not yet seen in play.

### Builder and tests

- **The builder's engine instruction check reads text stored beside the code as text,** not as instructions, so a build
  no longer stops on a string that looks like an instruction, and its linear decode runs across function starts
  ([FPU-CHECK-STRING-AS-DIV64-73](../../bugs/FPU-CHECK-STRING-AS-DIV64-73.md),
  [FPU-CHECK-MISALIGNED-DECODE-73](../../bugs/FPU-CHECK-MISALIGNED-DECODE-73.md); the entries stay open until a build
  that carries the change is checked).
- **The fight tests find their units in the engine's source list,** and the goto, interact and pathfinding units follow
  the events unit.
- **The register** holds the reports filed while the v0.0.73-dev6 snapshot was made; they are in the
  [bug tracker](../../BUGS.md).

### Work in progress

These are plans, not changes; none of them is in this snapshot.

- **The remaining sounds:** the 55 sound records the game uses and does not play yet, each with its register entry in
  the sound table.
- **More rooms in the stats gym:** training for the other skills (a sparring partner, a slope station, running,
  jumping, swimming, combat and magic), each skill's gain per use, the level progress and their keeping in the save
  measured in play against the original's rules ([the stats gym](../../STATS_GYM.md)).
- **Scripted play tests** of the other game windows, through the screen report, and of whole quests with the
  commands above.
- **The character and creature models brought to the model shape check.** The models that shipped in v0.0.72 as an
  exception are to be reduced so that each keeps the original's outer measurements, its surfaces closed and its parts
  joined, with a build that stops on a model that does not
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md),
  [MESH-REDUCTION-SEAMS-62](../../bugs/MESH-REDUCTION-SEAMS-62.md),
  [ACTOR-MODELS-WORSE-THAN-V067-72](../../bugs/ACTOR-MODELS-WORSE-THAN-V067-72.md)).

The rest of the open plan follows the [roadmap](../../ROADMAP.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

Most items are debug console commands; open the console and type them.

- Enchanting: shoot an enchanted arrow, bolt or thrown weapon at a creature: the effect lands on it with its hit sound
  and look. `dbg soulgem petty mudcrab` gives a filled gem; trap a soul with a Soultrap and look at the trap's look
  where the soul is taken.
- In Seyda Neen type `dbg interact fargoth auto`, or any placed person's record id: the player walks to them, faces
  them and opens the dialogue. Try `dbg goto` with a door's id, and the same with `path`.
- Stand near a hostile creature and type `dbg npcattack` with its record id, then `dbg autoheal 40`: the fight is played
  through the player's controls and the lines it prints say what each swing did.
- `dbg npcgallery view face`, `left`, `right`, `body` and `off`: the character gallery shows the one view named.
- `dbg levitate` rises and falls like the spell; `dbg cam fight` watches a fight from outside; `dbg facetrack` and a
  person's record id shows the front of that face, centred, with the player out of view.
- `dbg gym kits` lists the kits in the stats gym; `dbg gym give` and `dbg gym ditch` with a kit's name put it on and take
  exactly that set away again.

The checklists of [v0.0.73-dev6](RELEASE-v0.0.73-dev6.md#in-game-checklist-for-this-snapshot),
[v0.0.73-dev5](RELEASE-v0.0.73-dev5.md#in-game-checklist-for-this-snapshot),
[v0.0.73-dev4](RELEASE-v0.0.73-dev4.md#in-game-checklist-for-this-snapshot),
[v0.0.73-dev3](RELEASE-v0.0.73-dev3.md#in-game-checklist-for-this-snapshot),
[v0.0.73-dev2](RELEASE-v0.0.73-dev2.md#in-game-checklist-for-this-snapshot) and
[v0.0.73-dev1](RELEASE-v0.0.73-dev1.md#in-game-checklist-for-this-snapshot) stand, and the
[checklist of v0.0.72](RELEASE-v0.0.72.md#in-game-checklist-for-this-release) for everything else, with the checklists
of its snapshots.

## Known in this build

The Known list of v0.0.73-dev6, which carries that of v0.0.72, stands, carried here whole. Its first entry is the one
the face change of v0.0.73-dev6 is made for; it stays open until the baked faces are measured and seen. Each is open in
the register until it is seen:

- **Some characters are drawn without a face,** a pale surface in the hair's texture where the face should be, or with a
  flattened face: to keep a reduced head inside its hair, the bake moved the head's points in to just inside the first
  hair surface on the line from the head's centre, and some hair models have a surface that runs inside the skull, which
  pulled the face in behind it. The rule dates from v0.0.54. Measured on every head and hair pairing of the game's
  characters, the face was pulled in by more than 0.3 units on 554 of 960 pairings. The change of v0.0.73-dev6 is in this build,
  with the character models baked again; whether every face is now kept is not yet measured on the baked models or seen
  in play ([NPC-FACE-TEXTURE-BROKEN-BALMORA-73](../../bugs/NPC-FACE-TEXTURE-BROKEN-BALMORA-73.md)).

- **The character and creature models do not pass the model shape check; they ship as an exception, by the
  maintainer's decision.** Apart from the face change of v0.0.73-dev6, no reduction, geometry check or stop of the bake changed
  since v0.0.72-dev8. The check of
  a reduced model's outer measurements against the original failed 102 of the 106 models it measured in the v0.0.72-dev7
  build; the pack guar fails it too, measured on the model it ships (v0.0.72-dev7). The builder stops on a model in two
  cases only, the cliff racer's whole-model check and a model that measures worse than its recorded outer-hull row; the
  bake's seam stop and the character body check report without stopping the build, so models with openings, broken
  joins or thinned limbs reach the game. Two open items carry the work: a normal build stops on an actor model whose
  geometry fails its checks, and a warning or a recorded baseline is never the default acceptance; and the actor model
  reduction keeps every surface closed and every neighbouring part joined, picks the cheapest result that does so, and
  reports a model whose budget cannot be met that way instead of loosening either rule
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md),
  [MESH-REDUCTION-SEAMS-62](../../bugs/MESH-REDUCTION-SEAMS-62.md),
  [ACTOR-MODELS-WORSE-THAN-V067-72](../../bugs/ACTOR-MODELS-WORSE-THAN-V067-72.md)).
- **The character bake can drop a head's minimum share without a message:** when it does not fit beside a hair kept
  whole, the budget is split again without the minimum and the head falls to a few dozen triangles. Seen in a branch's
  count; its effect on the shipped characters is not measured yet
  ([NPC-HEAD-FLOOR-DROPPED-SILENTLY-72](../../bugs/NPC-HEAD-FLOOR-DROPPED-SILENTLY-72.md)).
- **A flat dark panel stands beside an Imperial woman's ear** in a close view of her face in the model gallery
  ([NPC-FLAT-PANEL-BESIDE-HEAD-72](../../bugs/NPC-FLAT-PANEL-BESIDE-HEAD-72.md)).
- **The opening journey test fails its autosave check now and then:** when a small slaughterfish resumes its fight on
  arrival in Seyda Neen, the game holds the autosave while the fight lasts and writes it at a later map change, as its
  rule says, and the test counts the held save as a failure. It is a fault of the test, not of the game
  ([JOURNEY-AUTOSAVE-HELD-BY-FIGHT-FAILS-72](../../bugs/JOURNEY-AUTOSAVE-HELD-BY-FIGHT-FAILS-72.md)).
- **Large rooms still take seconds to load,** and the faster loads of v0.0.72 are measured on test builds, not yet in
  play on a release image; the entry stays open until they are seen
  ([ROOM-FIRST-LOAD-SLOW-67](../../bugs/ROOM-FIRST-LOAD-SLOW-67.md)).
- **Magic not finished:** a spell cast by a person or creature keeps acting after the caster dies, only an Absorb ends
  ([MAGIC-DEAD-CASTER-SPELLS-KEEP-ACTING-72](../../bugs/MAGIC-DEAD-CASTER-SPELLS-KEEP-ACTING-72.md)); a game saved while
  an Absorb with its caster is active cannot be read whole by an earlier build
  ([SAVE-EFFECTS-V4-LOST-IN-OLDER-BUILD-72](../../bugs/SAVE-EFFECTS-V4-LOST-IN-OLDER-BUILD-72.md)); a person or creature
  carries a bound armour piece without wearing it; the Detect marks are plain squares, not the game's icons; and the
  werewolf form's refusal sounds, quick keys and view are still missing
  ([WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69](../../bugs/WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69.md)).
- **The end of the main quest:** Azura's spirit is drawn solid, without her fade
  ([AZURA-SPIRIT-NO-FADE-72](../../bugs/AZURA-SPIRIT-NO-FADE-72.md)); in the fight with Dagoth Ur's first form two sprites
  of his spell are left out, and his death effect is drawn unlike the original's
  ([SPRITE-BAD-TYPE-THREADED-56](../../bugs/SPRITE-BAD-TYPE-THREADED-56.md),
  [FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72](../../bugs/FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72.md)); the collapse's entry
  stays open until its fix is seen in play
  ([ENDGAME-CHAMBER-COLLAPSE-63](../../bugs/ENDGAME-CHAMBER-COLLAPSE-63.md)).
- **Effects not finished:** the sparks and ash of torches, sconces, braziers and fire pits are not drawn, nor their smoke
  indoors ([TORCH-PARTICLES-NOT-DRAWN-72](../../bugs/TORCH-PARTICLES-NOT-DRAWN-72.md)); the steam's sprites beside the
  thrown sparks are shown by a replay and a test, not yet in play; the smoke puffs are see-through in their emitter's
  own colour, as in v0.0.72, and may be hard to see against a grey sky; a change that draws them twice as wide is held
  back until its frame time is measured again
  ([SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72](../../bugs/SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72.md)).
- **Only the player gets the original's jump and fall;** people, creatures and dropped items still fall at the earlier
  speed ([PHYSICS-GRAVITY-SCALE-36](../../bugs/PHYSICS-GRAVITY-SCALE-36.md)).
- **The palette sets change no colour yet,** and **Mournhold's districts give no light from their lamps, lanterns and
  light sources** ([DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72](../../bugs/DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72.md)).
- **Every book, note, letter and scroll opens in one plain one-page reader,** where the original has a scroll window and
  a two-page book window ([READER-ONE-VIEW-NO-SCROLL-WINDOW-72](../../bugs/READER-ONE-VIEW-NO-SCROLL-WINDOW-72.md)).
- **Travel services:** the silt strider's destination list takes only the keyboard, with no pointer and no hover
  highlight, and the status bars stay drawn below it. It was found in v0.0.73-dev3 and is open, so Travel services moves
  back in the road to a feature-complete game, from playing as the original to seen in play
  ([TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73](../../bugs/TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73.md)).
- **Found in v0.0.72 and still open,** among others: lines of the race window's stats box drawn close enough to touch
  with the image's own fonts ([CHARGEN-LINES-TOUCH-IMAGE-FONT-72](../../bugs/CHARGEN-LINES-TOUCH-IMAGE-FONT-72.md)); a
  person fighting the player shows the greeting subtitle
  ([COMBAT-NPC-GREETING-SUBTITLE-72](../../bugs/COMBAT-NPC-GREETING-SUBTITLE-72.md)); an item put into a container loses
  its own condition and charge ([CONTAINER-ITEM-OWN-STATE-LOST-72](../../bugs/CONTAINER-ITEM-OWN-STATE-LOST-72.md)); the
  carried load rises while items are dropped
  ([INVENTORY-LOAD-RISES-ON-DROP-72](../../bugs/INVENTORY-LOAD-RISES-ON-DROP-72.md)); a body's loot window stays open
  after a save and a load ([LOOT-WINDOW-OPEN-AFTER-LOAD-72](../../bugs/LOOT-WINDOW-OPEN-AFTER-LOAD-72.md)); and GetPos on
  a person reads the old place after Position has moved them
  ([MWSCRIPT-GETPOS-STALE-AFTER-POSITION-72](../../bugs/MWSCRIPT-GETPOS-STALE-AFTER-POSITION-72.md)).
- Every other open entry is in the [bug tracker](../../BUGS.md).
