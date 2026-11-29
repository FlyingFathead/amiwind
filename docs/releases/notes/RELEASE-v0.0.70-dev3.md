# AmiWind v0.0.70-dev3 (in development)

_Last updated with AmiWind v0.0.70-dev3 (29 November 2026)._

Development snapshot, 29 November 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.69: Fix The World After You Put It Together](RELEASE-v0.0.69.md). Previous snapshot:
[v0.0.70-dev2](RELEASE-v0.0.70-dev2.md).

The third snapshot of v0.0.70 (title to come). Spells that scripts give now do what they say: an ability, a disease or a
curse a script adds acts until it is taken away, the shrines' cures and Remove Curse take them away, the player's spells
are kept in a saved game, and a script's Cast and ExplodeSpell cast any spell by its caster. Outdoors, scripts turn and
move the scenery they belong to, so the signs and lanterns of the towns swing and the floating crates float. Item scripts
follow the original: an item's script learns when it leaves its slot by any route, a book or scroll used from the
inventory asks its script first, and a door or other object without a body of its own is heard when its script speaks.
A Target Open or Lock spell's bolt works on the first lock it reaches, every magic effect that lands shows its own hit
on whoever it lands on, and the model gallery's turn keeps a whole model in the picture. The emulator presets,
`AmiWind-v0.0.70-dev3-FS-UAE.fs-uae` and `AmiWind-v0.0.70-dev3-WinUAE.uae`, both start with 32 MB of Fast RAM, which the
game needs. Each change below is fixed in the source, covered by tests and the gate of its commit, and still to be seen in
play; the checklist lists what to look at.

## New since v0.0.70-dev2

### Spells that scripts add and cast

- **An ability, a disease or a curse that a script adds acts until it is removed.** What `AddSpell` puts in a character's
  list, the player's included, acts on that character while it stays there: a disease's or a blight's Drain lowers the
  attribute at once, a curse's Fortify raises it, an ability changes the base values (a vampire's Strength, a
  werewolf's), and an effect that acts every second, such as a regeneration, acts every second. `RemoveSpell` and the
  cures (Cure Common Disease, Cure Blight Disease and the shrines' cures) take away what
  the spell did, and Remove Curse takes the curses away. A dead or respawned person's or creature's effects end
  ([MWSCRIPT-ABILITY-EFFECTS-NOT-APPLIED-68](../../bugs/MWSCRIPT-ABILITY-EFFECTS-NOT-APPLIED-68.md);
  [always-active spells](../../MAGIC_EFFECTS.md#always-active-spells-v0070)).
- **The player's spells are kept in a saved game.** The spells bought or given by a script, a disease caught, and the
  race's and the birthsign's are in a block of their own; before, a load kept only the spells character creation gives.
  Older saves still load, and a save made with this build keeps its other blocks as before
  ([PLAYER-SPELLS-NOT-SAVED-70](../../bugs/PLAYER-SPELLS-NOT-SAVED-70.md);
  [the saved game](../../SAVEGAME_PLAN.md#magic-items-and-effects-in-saved-games-v0061)).
- **A script's Cast and ExplodeSpell cast any spell, by its caster, with a bolt as the original.** The player as the
  caster selects the spell; a character casts it as its own cast does; an object such as a shrine or a trapped door
  lands its Touch effects on the target and sends its Target effects as a bolt. The effects meet the target's
  resistances and carry the spell as their source, so a shrine's blessing reads as active while it lasts; Cure Poison
  and Cure Paralyzation end those effects
  ([MWSCRIPT-CAST-PARTIAL-68](../../bugs/MWSCRIPT-CAST-PARTIAL-68.md);
  [Cast and ExplodeSpell](../../MWSCRIPT_BYTECODE.md)).

### Scenery and scripts

- **Outdoors, scripts turn and move the scenery they belong to.** A script's Rotate, Move, SetPos, SetAngle and
  SetAtStart on its own object drawn as scenery outdoors now act on it, as they already did in the rooms: the swinging
  signs and lanterns of the towns and camps, the floating crates and the Holamayan cover move as in the original
  ([MWSCRIPT-ROTATE-NO-ENTITY-59](../../bugs/MWSCRIPT-ROTATE-NO-ENTITY-59.md)).
- **An item's script learns when the item leaves its slot, by any route.** Another cuirass put into the slot, a
  two-handed weapon and a shield taking each other's place, the rings' turn, Unequip and a drop of the worn copy all set
  the item's equipped mark back, so a Legion or Ordinator uniform swapped for another cuirass no longer counts as worn
  and Sunder put away by drawing another weapon stops hurting ([ONPCEQUIP-NOT-RESET-OFF-SLOT-70](../../bugs/ONPCEQUIP-NOT-RESET-OFF-SLOT-70.md);
  [inventory](../../INVENTORY.md)).
- **A book or scroll used from the inventory asks its script first.** The sealed papers, Sovngarde, a Reexamination and
  the Scroll of the Wolf Ender now see their use, and the Red, Yellow and Brown Books of 3E 426 read from the pack start
  their council topics ([BOOK-USE-SKIPS-SCRIPT-70](../../bugs/BOOK-USE-SKIPS-SCRIPT-70.md)).
- **A door or other object without a body of its own is heard when its script speaks.** The Cavern of the Incarnate's
  door says its lines when it refuses and when it opens at dawn, and the riddle door of Hrothmund's Barrow asks and
  answers with its voice and its lines ([SAY-NO-ENTITY-SILENT-70](../../bugs/SAY-NO-ENTITY-SILENT-70.md)).

### Magic and locks

- **A Target Open or Lock spell's bolt works on the first lock it reaches.** The bolt flies along the view; the nearest
  hinged door, load door or container in its path takes the effect with the Touch rules: the sounds, the lines, the
  trespass on an owned lock, and the lock kept in saved games. An actor nearer along the line takes the bolt first
  ([the rules](../../GAME_FORMULAS.md); [lockpicks, probes and the Open spell](../../INVENTORY.md#lockpicks-probes-and-the-open-spell-v0070)).
- **Every magic effect that lands shows its own hit on whoever it lands on.** A sprung trap's spell, a potion drunk, a
  weapon's enchantment on a strike and a script's spell now show the effect's hit and its sound when the effect first
  lands, as a cast spell does; a cast spell shows its hit once
  ([magic effects](../../MAGIC_EFFECTS.md)).

### The model gallery

- **The 360 turn frames the whole model.** In `dbg npcgallery`, R now circles the middle of the model's whole drawn
  box at a distance where all of it fits, so a cliff racer's raised wing stays in the picture from every side
  ([NPCGALLERY-TURN-FRAMING-70](../../bugs/NPCGALLERY-TURN-FRAMING-70.md); [looking at a model from every side](../../CHARACTER_MODEL_GALLERY.md#looking-at-a-model-from-every-side)).

### The roadmap

- **The roadmap's own check refuses pages that carry private work names,** so the forward page names only the game's
  features and the register's entries ([the roadmap](../../ROADMAP.md)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.70-dev2](RELEASE-v0.0.70-dev2.md#in-game-checklist-for-this-snapshot) and the
[checklist of v0.0.70-dev1](RELEASE-v0.0.70-dev1.md#in-game-checklist-for-this-snapshot) stand. None of the following
has been seen in play yet:

- **A shrine's cure of a disease, and a blessing that lasts.** Give gold (`player->additem gold_001 200`) and a disease
  (`player->addspell "rust chancre"`: Personality and Speed drop by 10), go to the Shrine of the Tribunal in Balmora's
  Temple (`dbg tp Balmora, Temple`), accept the donation and choose Cure Disease: both attributes come back. Choose a
  blessing instead and it lasts its time and reads as active until it ends.
- **A save and load after a new spell is learned.** Buy a spell at a spell merchant, or give one with `dbg give spell`,
  save, load: the spell is still in the list. Do the same with a disease caught: it is still there after the load, with
  what it did to the stats. A save made with an earlier build still loads.
- **A swinging sign outdoors.** In Balmora's guild street (the signs of the Fighters Guild and the Mages Guild) and in
  Pelagiad (the Halfway Tavern's sign), look at the hanging signs: they tip a few degrees each way.
- **A uniform worn and swapped.** Give the Imperial Chain Cuirass and a chitin cuirass (`player->additem
  imperial_chain_cuirass 1`, `player->additem "chitin cuirass" 1`), wear the first, then the second: `getglobal
  WearingLegionUni` reads 1 after the first and 0 after the second. Wear the first again and drop it: it reads 0.
- **A sealed paper read from the inventory.** Give the Treasury Orders with the console (`player->additem
  bk_treasuryorders 1`), open the inventory, select them and read them: a box asks whether to break the seal before the
  reader opens; Yes breaks the seal, and the next read opens the reader. A plain scroll (`player->additem
  sc_ondusisunhinging 1`) still reads at once.
- **A door's voice.** Outside the Cavern of the Incarnate in the Ashlands, use its large stone door: it says it is
  locked and will not open, and the line is heard and shown. Set the journal with the console (`Journal A2_6_Incarnate
  15`) and the hour to seven in the morning (`set GameHour to 7`) and use it again: it says the dawn line and opens.
- **Eldafire's chest from afar.** In Seyda Neen, in Eldafire's House, cast a Target Open spell of enough magnitude
  (`dbg give spell` for a spell with Open, or a made spell) at the large chest (lock 30) from across the room: the chest
  unlocks with the Open sound. A Target Lock spell locks an open one. A door in the line works the same.
- **A trapped urn's hit on the player.** In the Andalen Ancestral Tomb (`dbg tp "Andalen Ancestral Tomb"`), open the
  urn that carries a frost trap, without a probe: the trap's spell shows its hit on the player with its sound. A potion drunk shows its
  effects' hit too.
- **The gallery's turn on a cliff racer.** In the console `dbg npcgallery cliff racer`, then press R: the whole
  creature, the raised wing included, stays in the picture all the way round.

## Known in this build

- **Some always-active spells are not complete:** a vampire's Sun Damage does not hurt, Corprus does not worsen with
  time, and the abilities in a character's own spell list in the game data do not change its attributes and skills
  ([ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70](../../bugs/ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70.md)).
- **The held lockpick or probe is drawn as an empty hand:** the pick works, but the tool's own model and the original's
  pick and probe animation are not drawn in the hand yet.
- **The weathers have no sounds:** no rain, thunder, ash storm, blight storm or blizzard sound plays
  ([WEATHER-SOUNDS-MISSING-68](../../bugs/WEATHER-SOUNDS-MISSING-68.md)).
- **NPC weapon use does not follow the original yet** in its stance, attack types, reach, blocking and bows; the people's
  ranged weapons are not drawn or used as the original does
  ([ACTOR-RANGED-WEAPON-NOT-HELD-69](../../bugs/ACTOR-RANGED-WEAPON-NOT-HELD-69.md),
  [ACTOR-SHOTS-ONLY-AT-PLAYER-69](../../bugs/ACTOR-SHOTS-ONLY-AT-PLAYER-69.md)). An armed creature with a shield swings in an odd way, with the shield drawn on the striking
  hand and the hand-to-hand swing used in place of its weapon's attack
  ([CREATURE-SHIELD-ON-STRIKING-HAND-69](../../bugs/CREATURE-SHIELD-ON-STRIKING-HAND-69.md),
  [CREATURE-ARMED-SWINGS-HANDTOHAND-69](../../bugs/CREATURE-ARMED-SWINGS-HANDTOHAND-69.md)).
- **On the Seyda Neen pier the player can end up standing in a solid by the census office door:** for a few seconds in
  some opening runs, for good in one play session
  ([PIER-CENSUS-DOOR-PLAYER-STUCK-69](../../bugs/PIER-CENSUS-DOOR-PLAYER-STUCK-69.md)).
- **The talk window has no Companion Share entry** for a companion, and there is no share window
  ([DIALOGUE-COMPANION-SHARE-MISSING-68](../../bugs/DIALOGUE-COMPANION-SHARE-MISSING-68.md)).
- **A trapped door's box does not say Trapped:** only a trapped container's box does; a trap's spell has landed on
  whoever opens a trapped door or container since v0.0.64 and has not been seen in play yet
  ([DOOR-TRAPS-NOT-SPRUNG-55](../../bugs/DOOR-TRAPS-NOT-SPRUNG-55.md)).
- **A creature still collides in the box of a person's width:** the aim and the strike use the box of its own model, the
  collision box is unchanged
  ([CREATURE-BOX-NOT-OWN-MODEL-69](../../bugs/CREATURE-BOX-NOT-OWN-MODEL-69.md)).
- **Arrows and bolts cannot be equipped from the inventory yet**
  ([INVENTORY-EQUIP-KINDS-NOT-YET-67](../../bugs/INVENTORY-EQUIP-KINDS-NOT-YET-67.md)).
- **The open entries of v0.0.69's list stand,** the game rules first. The
  [Known list of v0.0.70-dev2](RELEASE-v0.0.70-dev2.md#known-in-this-build), the
  [Known list of v0.0.70-dev1](RELEASE-v0.0.70-dev1.md#known-in-this-build), the
  [Known list of v0.0.69-dev9](RELEASE-v0.0.69-dev9.md#known-in-this-build) and the lists before it stand, except what is
  fixed above. Every other open entry is in the [bug tracker](../../BUGS.md).
