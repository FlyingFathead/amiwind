# AmiWind v0.0.72-dev9 (in development)

_Last updated with AmiWind v0.0.72-dev9 (8 December 2026)._

Development snapshot, 8 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.71: The Wolf Is Loose](RELEASE-v0.0.71.md); previous snapshot: [v0.0.72-dev8](RELEASE-v0.0.72-dev8.md).

The ninth snapshot of v0.0.72 (title to come). It carries magic: the Bound spells give their weapon or armour to the
player and their item to any person or creature that casts them, Detect Animal, Detect Key and Detect Enchantment mark
creatures, keys and enchanted things on the local map, Night Eye brightens the view, Spell Absorption, Dispel, Swift
Swim, Paralyze on the player, an Absorb that gives its caster what it takes, the elemental shields that hurt an
attacker, and diseases passed on by a blow. In effects, the ash mires' bubbles, the Solstheim ritual parts, the Sotha
Sil lights' sparks and the lava sparks get effect rows that move as the original's particles, and the chimneys of
Mournhold's districts get their smoke. The people's and creatures' models are those of v0.0.72-dev8. Its emulator
presets, `AmiWind-v0.0.72-dev9-FS-UAE.fs-uae` and `AmiWind-v0.0.72-dev9-WinUAE.uae`, both start with 32 MB of Fast
RAM, which the game needs. Each change below is fixed in the source and covered by tests and the gates of its commits.
No v0.0.72-dev9 image existed when these notes were written, so nothing of this snapshot was seen in the emulator on
its own image; what was seen in play with a change's own engine on the v0.0.72-dev8 image is named at the change. The
checklist lists what to look at.

## New since v0.0.72-dev8

### Magic

- **The Bound spells give their weapon or armour.** No engine code acted on the eleven Bound effects (Bound Dagger,
  Longsword, Mace, Battle Axe, Spear, Longbow, Cuirass, Helm, Boots, Shield and Gloves), so the starting spell Bound
  Dagger and every Bound spell, scroll and power cost magicka and gave nothing. Now, while the effect is active on the
  player, the item its game setting names is added and worn in its first slot, and the item that slot held is
  remembered; Bound Gloves gives both gauntlets, and a weapon is drawn at once. An item the player cannot wear (a beast
  race's helm or boots) ends the effect at once. At the end the item goes, and the remembered item, still carried, is
  worn again. Each active effect of a kind gives one item: two spells with Bound Dagger give two daggers, and the
  earlier item is worn again when the last of them ends. A bound item cannot be dropped (the game's own line), put in a
  container, given to a companion, left on a body or sold, and a saved game keeps the bound state and the remembered
  item. Seen in play with this change's engine on the v0.0.72-dev8 image, before the rule of two effects of one kind:
  an iron dagger worn, a Bound Dagger cast, a quick save and a quick load while it lasted, then its end; one bound
  dagger was given and worn, still one after the load, and at the end it was taken and the iron dagger worn again.
- **A person or creature that casts a Bound effect carries its item.** A person, or a creature that can carry weapons
  and a shield, carries one item for each active effect of a Bound kind (Bound Gloves: both gauntlets) while it lives;
  each effect's end takes one, and its death takes them all. A bound weapon goes into its hand when its fight rates it
  the best weapon it carries, and when the weapon goes the best one left (or its fists) takes its place; a bound armour
  piece is carried, not worn. Each bound item is looked up once, the first time an actor has an active effect of its
  kind: a first version looked all twelve up at every change of any effect and gave frames of 12 to 30 seconds after an
  arrival in the gates' runs, and never reached a snapshot
  ([BOUND-ACTORS-LOOKUP-STALL-72](../../bugs/BOUND-ACTORS-LOOKUP-STALL-72.md)). Not seen in play yet
  ([MAGIC-BOUND-ITEMS-NOT-GIVEN-72](../../bugs/MAGIC-BOUND-ITEMS-NOT-GIVEN-72.md)).
- **Detect Animal marks creatures on the local map.** The range is the summed magnitude of the effects on the player,
  in feet of 22 units; a creature nearer than that, enabled and alive, is marked, or a person while the player is a
  werewolf. The list is made again every quarter second while the map is drawn, and the marks are drawn above the fog,
  inside and outdoors. A creature is told by its record, else its ambient slot, else its model, and a killed creature
  loses its mark at the next list. The mark is a small red square, not the game's own icon. `dbg cast spell list`
  prints how many lists were made, how many people and creatures the last one looked at and each mark by its reference
  and place. The first session with it marked none; after the fix, a scripted session with this change's engine on the
  v0.0.72-dev8 image in Seyda Neen marked the two scribs spawned beside the player, and after the farther one was
  killed the map showed one mark ([NIGHT-EYE-DETECT-NO-EFFECT-71](../../bugs/NIGHT-EYE-DETECT-NO-EFFECT-71.md);
  [DETECT-ANIMAL-DEAD-STILL-MARKED-72](../../bugs/DETECT-ANIMAL-DEAD-STILL-MARKED-72.md)).
- **Detect Key and Detect Enchantment mark keys and enchanted things on the local map.** Within the effect's range, as
  for Detect Animal, they look at the placed items by their own record, the containers by their contents, the things
  the player dropped and the people and creatures by what they carry. A key is a misc item that the item catalogue now
  flags as a key (the record's own key flag, or the key a placed lock names); an enchanted thing has an enchantment on
  its record, a made item's included. Keys are marked in yellow and enchanted things in blue, beside Detect Animal's red
  marks, and `dbg cast spell list` prints how many lists were made and up to eight marked references with their places.
  The key flag is written into the item catalogue when the image is built, so the key marks need an image of this
  snapshot. Levelled entries in a container's list, or in a person's or creature's own list before they are rolled,
  are not looked at, a spawned person or creature without a live record is not looked into, and the marks are plain
  squares, not the game's own icons. Not seen in play yet
  ([NIGHT-EYE-DETECT-NO-EFFECT-71](../../bugs/NIGHT-EYE-DETECT-NO-EFFECT-71.md)).
- **Night Eye brightens the view.** The player's Night Eye, from his active effects and his always-on abilities, adds
  light as the reference engine does: 0.7 of full light times the magnitude over 100 (a whole number, at most 100),
  added to the light of the world's surfaces, every lit model and the hands. Not seen in play yet
  ([NIGHT-EYE-DETECT-NO-EFFECT-71](../../bugs/NIGHT-EYE-DETECT-NO-EFFECT-71.md)).
- **Spell Absorption takes a spell's effect.** A Touch or Target effect that lands on someone carrying Spell
  Absorption rolls once for each absorbing effect (a roll from 0 to 99 under its magnitude), active spells first, then
  always-active ones such as the Wombburn birthsign; the first that succeeds takes the effect before its resistance is
  rolled, and the target's magicka rises by the spell's cost, up to its maximum. A Self effect is never absorbed. The
  absorb look on the target is still to come. Not seen in play yet
  ([SPELL-ABSORPTION-NOT-IN-ENGINE-72](../../bugs/SPELL-ABSORPTION-NOT-IN-ENGINE-72.md)).
- **Dispel takes away whole spells.** As it lands, each temporary spell of the plain kind on its target goes whole when
  a roll from 0 to 99 is under the Dispel's magnitude, one roll a spell; potions, scrolls, enchanted items, worn items,
  powers, abilities and scripts' entries stay. Not seen in play yet
  ([MAGIC-DISPEL-NO-EFFECT-72](../../bugs/MAGIC-DISPEL-NO-EFFECT-72.md)).
- **Fire, Lightning and Frost Shields hurt an attacker, and a Shield counts in the flee rating.** Every melee blow and
  every shot that lands on someone under one of these shields costs the attacker health, by the original's save and
  resistance; `dbg combat` counts the returns. A fighter's own Shield now counts in the weapon rating it weighs against
  fleeing. Not seen in play yet
  ([COMBAT-ELEMENTAL-SHIELD-NO-RETURN-DAMAGE-69](../../bugs/COMBAT-ELEMENTAL-SHIELD-NO-RETURN-DAMAGE-69.md);
  [MAGIC-SHIELD-NOT-IN-FLEE-RATING-72](../../bugs/MAGIC-SHIELD-NOT-IN-FLEE-RATING-72.md)).
- **Swift Swim makes the player swim faster** by the original's rule (Swift Swim 100 doubles the speed). Another
  person's or creature's own Swift Swim is not read yet. Not seen in play yet
  ([MAGIC-SWIFT-SWIM-NO-EFFECT-72](../../bugs/MAGIC-SWIFT-SWIM-NO-EFFECT-72.md)).
- **Paralyze holds the player.** A Paralyze effect on the living player (a spell, a scroll, a potion, or an
  always-active spell of his such as the disease Witchwither) stops walking, swimming, jumping and flight (a levitating
  player falls), attacks, casting, scrolls and activation; god mode exempts him. The view still turns, a paralysed
  swimmer does not float up, and another person or creature under Paralyze still moves and fights. Not seen in play yet
  ([MAGIC-PARALYZE-DOES-NOT-HOLD-72](../../bugs/MAGIC-PARALYZE-DOES-NOT-HOLD-72.md)).
- **An Absorb gives its caster what the target loses.** Absorb Health, Magicka and Fatigue raise the caster's current
  value each second by what the target loses; Absorb Attribute and Skill raise the caster's value while the effect
  lasts and lower it again at its end. A caster that dies ends its Absorbs. A game saved while such an Absorb is active
  writes its spell effects in a new form, which earlier builds cannot read (see Known). Not seen in play yet
  ([MAGIC-ABSORB-CASTER-GAINS-NOTHING-72](../../bugs/MAGIC-ABSORB-CASTER-GAINS-NOTHING-72.md)).
- **A diseased creature's or person's blow passes its diseases on.** Every melee blow that gets past the hit chance,
  blocked or not, rolls each disease of the attacker the one struck does not have yet, against the game's transfer
  chance and the one struck's resistance and weakness; the player is told with the game's own line. The player passes
  none on, and a shot passes none, as in the original. The particles on the one who caught it, and catching a disease
  from a body the player searches, are still to come. Not seen in play yet
  ([COMBAT-BLOW-PASSES-NO-DISEASE-69](../../bugs/COMBAT-BLOW-PASSES-NO-DISEASE-69.md)).
- **The magic effect table:** works 3 (Water Walking, Levitate and Restore Health, seen in play), in the engine but not
  checked in play 80, partial 46, missing 14 of 143 (v0.0.72-dev8: 2, 68, 39 and 34). Water Walking's refusal deep
  under water, seen in play on v0.0.72-dev7, is closed. The game features page's magic rows name what the table still
  lacks ([magic effects, every effect](../../MAGIC_EFFECTS.md#every-effect); [game features](../../GAME_FEATURES.md)).

### Effects

- **Effects that move as the original's particles.** The effect table's design row grows from 32 to 40 bytes: a design
  can now give its particles a start box, a throw within a cone or all round its axis, a pull along the vertical and a
  shrinking at the end of their life, at most 16 a emitter as before. Every design that does not move is the same row
  and draws the same sprites, and an older table is still read
  ([OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72](../../bugs/OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72.md)). With it:
  - the bubbles of the 78 ash mires and the particles of the five Solstheim ritual parts get outdoor rows at their
    emitters;
  - the sparks of the Sotha Sil lights (61 placements in rooms) get a row at each emitter, thrown all round and pulled
    down;
  - the lava sparks (six placements outdoors in cells 8,0 and 8,-1, and one in Tel Uvirith, Tower Dungeon) are thrown
    wide, pulled up and drawn as glints: the texture's few bright dots are kept and the rest is left out, as its
    nearly clear texture shows almost nothing from afar.

  The two effect files grow by 2,068 bytes, the engine's loaded effect table by 44 bytes a design, and the outdoor
  placement file by 89 rows; measured in the bake only. None of these looks, nor their cost, has been seen in play yet
  ([the world effects checklist](../../WORLD_EFFECTS.md)).
- **The chimneys of Mournhold's districts smoke where they are drawn.** The smoke table placed every chimney at its
  master position, so the districts the build presents elsewhere had no puffs; it now places them at their moved
  position ([DISTRICT-SMOKE-NOT-IN-TABLE-72](../../bugs/DISTRICT-SMOKE-NOT-IN-TABLE-72.md)).
- **No smoke where the original's texture shows none.** A particle texture is now read as the game reads it (the
  `.dds` first), and an emitter whose texture has no visible texel gets no smoke: the two green chimneys of Caldera,
  which drew grey puffs, draw none, as in the original
  ([CHIMNEY-CLEAR-TEXTURE-DRAWN-GREY-72](../../bugs/CHIMNEY-CLEAR-TEXTURE-DRAWN-GREY-72.md)). Not seen in play yet.

### Builder changes

- **What a build of this snapshot rebuilds.** Against the v0.0.72-dev8 build, measured from the stage keys without a
  build: five of 55 stages rebuild. The engine and the image rebuild (as in every build; the image also writes the item
  catalogue with its new key flag), the script stage for the rows of the twelve bound items that other casters carry,
  the world interface stage for the districts' chimney smoke and the smoke table's texture rule, and the CHIM interiors
  for the new room effect rows; no stage of the creature and NPC models, the residents, the item models, the terrain
  or the towns re-keys.
- This version's emulator presets and the Toolkit's own version line follow the version.

### Documentation

- **The bug register is brought up to date** with the entries and steps of 8 December: twelve new entries (among them
  the Bound spells, Absorb, Paralyze, a dead caster's spells that keep acting, Detect Animal on a killed creature, a
  save with an Absorb's caster read by an earlier build, the lava river steam's sparks and the image step's player
  parts on one core), the shipped step of every fix the v0.0.72-dev8 build carries, and the fixed-in-source steps of
  the changes above. A shipped step is not a confirmation in play, so each entry keeps its status until it is seen
  working. The list is the [bug tracker](../../BUGS.md).
- **The whole ending, played through in a scripted run on the v0.0.72-dev8 image,** confirms in play: the Heart Ring
  taken through the turned spherical doors and the way out through the inner doors
  ([FIRST-KILL-SPHERES-STILL-BLOCK-72](../../bugs/FIRST-KILL-SPHERES-STILL-BLOCK-72.md)), the Ring of Azura drawn and
  taken ([AZURA-RING-NOT-IN-WORLD-72](../../bugs/AZURA-RING-NOT-IN-WORLD-72.md)), the chamber's collapse
  ([ENDGAME-CHAMBER-COLLAPSE-63](../../bugs/ENDGAME-CHAMBER-COLLAPSE-63.md)), Wraithguard's state kept after changes of
  area ([ITEM-SCRIPT-RUNS-TWICE-72](../../bugs/ITEM-SCRIPT-RUNS-TWICE-72.md)) and the console's item count of Keening
  ([CONSOLE-GETITEMCOUNT-UNNAMED-ITEM-66](../../bugs/CONSOLE-GETITEMCOUNT-UNNAMED-ITEM-66.md)). Each is a step on its
  entry; none closes it. The same run found Azura's spirit drawn without her fade
  ([AZURA-SPIRIT-NO-FADE-72](../../bugs/AZURA-SPIRIT-NO-FADE-72.md)), and its sightings add two sprites of Dagoth
  Ur's spell left out in the first fight ([SPRITE-BAD-TYPE-THREADED-56](../../bugs/SPRITE-BAD-TYPE-THREADED-56.md)) and
  the first form's death effect drawn unlike the original
  ([FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72](../../bugs/FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72.md)).
- **The dialogue features page's row for Tribunal and Bloodmoon dialogue is corrected.** It said the add-ons' speakers
  and places were not in the game; measured on the v0.0.72-dev8 build, its dialogue table holds all 217 Tribunal and
  184 Bloodmoon topics and their 59 and 68 quests, every add-on speaker with dialogue has a row, and every add-on
  person is placed. The row is now partial: no add-on conversation has been seen in play yet
  ([dialogue features](../../DIALOGUE_FEATURES.md)).
- **The script features are measured against the v0.0.72-dev8 image:** 1,066 of the original game's 1,074 scripts
  run, as before ([the script features](../../MWSCRIPT_FEATURES.md)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.72-dev8](RELEASE-v0.0.72-dev8.md#in-game-checklist-for-this-snapshot) and the checklists it names
stand. Switch on the developer commands first (`developer 1`). Nothing in this list has been seen in play on this
snapshot's image, because no image of it existed when the notes were written:

- **Bound weapons and armour.** Cast the starting spell Bound Dagger with a weapon in hand, and a Bound armour spell
  or scroll: the item comes and is worn, it cannot be dropped, put in a chest or sold, and at the end it goes and the
  earlier item is worn again. Save and load while it lasts: still one item. Cast two spells with the same Bound effect:
  two items, the earlier one back only after the last ends.
- **Other casters' bound items.** Fight a person or creature that casts a Bound spell: it carries the item while the
  spell lasts (a bound weapon in its hand when it rates it its best), and the item is gone when the spell ends or it
  dies. Nothing stalls after arriving in a new place.
- **Detect Animal.** Cast it near creatures and open the local map, inside and outdoors: each creature in range shows
  a small red mark, a person does not (unless the player is a werewolf), and a creature killed loses its mark.
  `dbg cast spell list` prints the marks.
- **Detect Key and Detect Enchantment.** Cast them in a place with keys and enchanted things, such as the Census and
  Excise Office in Seyda Neen, and open the local map: keys show yellow marks and enchanted things blue ones (there,
  the Warehouse Key and the clerk Socucius Ergalla, who carries an enchanted blade), and outside, the courtyard barrel
  shows a blue mark while it still holds Fargoth's ring. `dbg cast spell list` prints them.
- **Night Eye.** In a dark cave or at night: the view is brighter while it lasts, the hands included.
- **Paralyze, Absorb, Dispel, Swift Swim, Spell Absorption and the shields.** Paralysed, the player cannot move,
  attack, cast or use anything. An Absorb Health cast on a fighter raises the caster's health by what the fighter
  loses. A strong Dispel cast on the player takes away the spells on him, never his potions. Swift Swim makes the player swim
  faster. Under Fire Shield, a fighter that strikes the player loses health (`dbg combat` counts it). With the
  Wombburn birthsign, some spells cast on the player land on nothing and give him magicka.
- **Diseases.** Fight a diseased creature: now and then a blow passes its disease on, with the game's message.
- **Effects.** The ash mires' bubbles, the Solstheim ritual parts, the Sotha Sil lights' sparks and the lava sparks
  (cells 8,0 and 8,-1, and Tel Uvirith, Tower Dungeon) move as in the original, and nothing near them is slower than
  before. The chimneys of Mournhold's districts smoke; the two green chimneys of Caldera do not.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The [Known list of v0.0.72-dev8](RELEASE-v0.0.72-dev8.md#known-in-this-build) and the lists it names stand, except what
is fixed above. Still open from them and new, among others:

- **The creature and NPC models are not repaired yet, and their outer measurements are not enforced.** This snapshot
  changes no reduction, no geometry check and no stop of the bake: the people's and creatures' models and the checks
  are those of v0.0.72-dev8 ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)); the black
  bear's claws are separate pieces beside its paws, and the actor mesh issue is unresolved
  ([MESH-REDUCTION-SEAMS-62](../../bugs/MESH-REDUCTION-SEAMS-62.md)).
- **A flat dark panel stands beside an Imperial woman's ear** in a close view of her face in the model gallery
  ([NPC-FLAT-PANEL-BESIDE-HEAD-72](../../bugs/NPC-FLAT-PANEL-BESIDE-HEAD-72.md)).
- **A game saved while an Absorb with its caster is active** (one person or creature absorbing from another) cannot be
  read whole by an earlier build: its spell effects and every part saved after them are lost there
  ([SAVE-EFFECTS-V4-LOST-IN-OLDER-BUILD-72](../../bugs/SAVE-EFFECTS-V4-LOST-IN-OLDER-BUILD-72.md)).
- **A spell cast by a person or creature keeps acting on its target after the caster dies;** only an Absorb ends
  ([MAGIC-DEAD-CASTER-SPELLS-KEEP-ACTING-72](../../bugs/MAGIC-DEAD-CASTER-SPELLS-KEEP-ACTING-72.md)).
- **A person or creature carries a bound armour piece without wearing it, and Detect Key and Detect Enchantment mark
  with plain squares** and do not look at levelled entries
  ([magic effects, every effect](../../MAGIC_EFFECTS.md#every-effect)).
- **Azura's spirit at the end of the main quest is drawn solid:** she does not fade in, and after the ending video she
  stands for nine seconds and then disappears at once
  ([AZURA-SPIRIT-NO-FADE-72](../../bugs/AZURA-SPIRIT-NO-FADE-72.md)).
- **In the fight with Dagoth Ur's first form, two sprites of his spell are left out, and his death effect is drawn
  unlike the original's** ([SPRITE-BAD-TYPE-THREADED-56](../../bugs/SPRITE-BAD-TYPE-THREADED-56.md);
  [FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72](../../bugs/FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72.md)).
- **The lava river steam's sparks are not drawn** (its steam is), and neither are the sparks and ash of torches,
  sconces, braziers and fire pits, nor their smoke indoors
  ([LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72](../../bugs/LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72.md);
  [TORCH-PARTICLES-NOT-DRAWN-72](../../bugs/TORCH-PARTICLES-NOT-DRAWN-72.md)).
- **The smoke puffs may be hard to see against a grey sky:** a first look on the v0.0.72-dev7 world found them so, and
  no look on a snapshot image built with each emitter's own colour is recorded yet
  ([SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72](../../bugs/SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72.md)).
- **The 16-bit posing grid stays off** until its cost is measured in play and on the bench.
- **Only the player gets the original's jump and fall** ([PHYSICS-GRAVITY-SCALE-36](../../bugs/PHYSICS-GRAVITY-SCALE-36.md)).
- **The collapse of the Heart chamber** was seen playing in scripted runs on the v0.0.72-dev7 and v0.0.72-dev8
  images; its entry stays open until its fix is recorded as shipped and confirmed
  ([ENDGAME-CHAMBER-COLLAPSE-63](../../bugs/ENDGAME-CHAMBER-COLLAPSE-63.md)).
- **Mournhold's districts give no light from their lamps, lanterns and light sources**
  ([DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72](../../bugs/DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72.md)).
- Every other open entry is in the [bug tracker](../../BUGS.md).
