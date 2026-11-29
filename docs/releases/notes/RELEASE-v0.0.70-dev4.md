# AmiWind v0.0.70-dev4 (in development)

_Last updated with AmiWind v0.0.70-dev5 (29 November 2026)._

Development snapshot, 29 November 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.69: Fix The World After You Put It Together](RELEASE-v0.0.69.md). Previous snapshot:
[v0.0.70-dev3](RELEASE-v0.0.70-dev3.md).

The fourth snapshot of v0.0.70 (title to come). The world makes sound: the looping sounds of the markers, the objects
and the lights play with the original's range and volume, and the weathers' rain, thunder and winds are heard outdoors. A guarded item or
chest summons its guardian when it is taken or opened, and Bloodmoon's scripted containers open. Looking at a signpost,
a bed or a shrine shows its name. Skill books raise their skill when they are read from the inventory, and a vampire's
Sun Damage, Corprus and the abilities in a character's own spell list act. The emulator presets,
`AmiWind-v0.0.70-dev4-FS-UAE.fs-uae` and `AmiWind-v0.0.70-dev4-WinUAE.uae`, both start with 32 MB of Fast RAM, which the
game needs. Each change below is fixed in the source, covered by tests and the gate of its commit, and still to be seen
in play; the checklist lists what to look at.

## New since v0.0.70-dev3

### Sound

- **The sound markers, the objects' and the lights' own sounds play.** The looping sounds of the invisible sound markers
  (cave wind and drips, tomb voices, docks, ruins), of scripted objects (lava, waterfalls, steam) and of the placed
  lights (torches and fires crackle, the Dwemer lamps hum) are heard with the original's range and volume: full up to the
  record's near distance, quieter with distance, silent past its far distance. The six loudest different sounds at the
  player are mixed, and they never take the channel of a voice, a footstep, a door or a spell. `dbg areasounds status`
  tells what plays; the setting `aw_area_sounds` (`dbg areasounds off`) switches them off
  ([SOUND-MARKERS-SILENT-48](../../bugs/SOUND-MARKERS-SILENT-48.md);
  [the area sounds](../../MWSCRIPT_BYTECODE.md#the-area-sounds-v0070)).
- **The weathers have their sounds outdoors.** The rain loops its rain, the thunderstorm its heavy rain with a thunder
  about four times a minute, and the ash storm, the blight storm and the blizzard their wind. A change of weather
  fades the old sound out before the new one fades in, and in a room the weather is silent. They ride the same sound
  route, within the same six sounds; the setting `aw_weather_sounds` (`dbg weather sounds off`) silences them
  ([WEATHER-SOUNDS-MISSING-68](../../bugs/WEATHER-SOUNDS-MISSING-68.md);
  [the weathers' sounds](../../MWSCRIPT_BYTECODE.md#the-weathers-sounds-v0070);
  [weather](../../DAY_NIGHT_AND_SKY.md)).
- **What it costs.** On this snapshot's image the area sounds take 14 to 34 microseconds a frame to mix and the weathers'
  sounds 24 to 38 on the emulator, a frame of 16.5 ms, and about 0.5 % of a frame on the Raspberry Pi 4B, where a reading window was about 56 seconds at
  about 18 to 19 frames a second; both settings
  default to on
  ([the measurements](../../performance/SOUND-COST.md)).

### Guardians, containers and names

- **A cursed item or a guarded chest summons its guardian.** Taking the Glass Dagger of the Ramimilk shrine or opening
  the cursed chest of Almurbalarammi's shrine makes the Dremora Lord appear and attack, and the dwarven ghost of the
  cursed Dwemer coins and the ancestor ghosts of the cursed silver daggers are made the same way. A creature the game
  places only in rooms is now made from its record, so the guardian a script places appears when the item is taken or
  the chest opened ([MARKS-SUMMON-CARRIERS-NOT-LIVE-63](../../bugs/MARKS-SUMMON-CARRIERS-NOT-LIVE-63.md),
  [MWSCRIPT-PLACE-ROOM-CREATURE-NOTHING-70](../../bugs/MWSCRIPT-PLACE-ROOM-CREATURE-NOTHING-70.md);
  [creatures](../../CREATURES.md)).
- **Bloodmoon's scripted containers open.** The Stalhrim deposits open with a pick and refuse without one, and Hircine's
  chest, the totem chest and the other containers whose script takes the use open through it
  ([CONTAINER-SCRIPT-ACTIVATE-67](../../bugs/CONTAINER-SCRIPT-ACTIVATE-67.md);
  [containers](../../CONTAINERS.md)).
- **Looking at a signpost, a bed or a shrine shows its name.** A road signpost shows the place its board names, a bed or
  a shrine its own name. An item lying in a bed's or a shrine's box is aimed first, and a person standing before a
  shrine or a banner keeps the talk
  ([SIGNPOST-NAMES-MISSING-65](../../bugs/SIGNPOST-NAMES-MISSING-65.md),
  [NAMED-ACTIVATOR-FOCUS-66](../../bugs/NAMED-ACTIVATOR-FOCUS-66.md); [the HUD](../../HUD.md)).

### Books and always-active spells

- **A skill book read from the inventory raises its skill once.** The first read of a skill book raises its skill by one
  wherever it is read, with the game's own line and the skill-raise sound, and the book is remembered as read in a saved
  game; a book read again raises nothing
  ([SKILL-BOOKS-MISSING-62](../../bugs/SKILL-BOOKS-MISSING-62.md);
  [character creation and levelling](../../CHARACTER_CREATION.md)).
- **A book or scroll in the inventory is not read in a fight,** as in the original: the inventory shows the game's line
  and stays open. A book lying in the world can still be read
  ([BOOK-READ-IN-COMBAT-70](../../bugs/BOOK-READ-IN-COMBAT-70.md)).
- **A vampire's Sun Damage hurts outdoors by daylight,** by the sun's height and the weather, and not indoors or at night
  ([ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70](../../bugs/ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70.md);
  [magic effects](../../MAGIC_EFFECTS.md)).
- **Corprus worsens every 24 game hours,** with the game's own line, and is kept in a saved game; a Cure Blight Disease
  no longer cures it ([CURE-BLIGHT-CURES-CORPRUS-70](../../bugs/CURE-BLIGHT-CURES-CORPRUS-70.md);
  [the saved game](../../SAVEGAME_PLAN.md)).
- **The abilities, diseases and curses in a character's own spell list act from its spawn:** a quest character's
  fortified skills, a vampire's gains, a blighted creature's drains.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.70-dev3](RELEASE-v0.0.70-dev3.md#in-game-checklist-for-this-snapshot), the
[checklist of v0.0.70-dev2](RELEASE-v0.0.70-dev2.md#in-game-checklist-for-this-snapshot) and the
[checklist of v0.0.70-dev1](RELEASE-v0.0.70-dev1.md#in-game-checklist-for-this-snapshot) stand. None of the following
has been seen in play yet:

- **A skill book read from the inventory.** In Seyda Neen's Eldafire's House (`dbg tp Seyda Neen, Eldafire's House`),
  give the book (`player->AddItem bookskill_alchemy1 1`, "A Game at Dinner") and read the Alchemy skill
  (`player->GetAlchemy`). Open the inventory (I), press Tab until the Books tab shows (six times from the All tab), select
  the book and read it (E or a double-click): the book opens with
  "Your Alchemy skill increased to N." over it and the raise sound plays, and `player->GetAlchemy` is one higher. Read it
  again: no line and no raise. Save (`save skillbooks`), load (`load skillbooks`) and read it again: still no raise.
- **A skill book read where it lies.** In the same house the book "Notes on Racial Phylogeny" lies on the bed. Look at it
  (it, not the bed, shows its name) and use it: Restoration rises by one with the line (`player->GetRestoration`
  before and after); use it a second time and nothing rises.
- **A vampire in the sun.** Outdoors in Seyda Neen (`dbg tp -1790 -57340`), with god mode off (`dbg god off`), a clear
  noon (`dbg weather clear`, `dbg timeofday 12`) and the ability given (`player->AddSpell "vampire sun damage"`), the
  health falls by about 5 a second (`player->GetHealth` twice, four seconds apart). Restore health (`dbg restorestats`)
  before each of the following readings. At night (`dbg timeofday 23`) it does not fall; at noon under an overcast sky
  (`dbg weather overcast`, then wait about 20 seconds for the weather to settle) it falls about half as fast; in Arrille's Tradehouse
  (`dbg tp Seyda Neen, Arrille's Tradehouse`) it does not fall. `player->RemoveSpell "vampire sun damage"` ends it.
- **Corprus worsening.** In Arrille's Tradehouse, with god mode on (`dbg god on`), read `player->GetStrength` and
  `player->GetIntelligence`, add the disease (`player->AddSpell corprus`: Strength 1 higher, Intelligence 1 lower at
  once), then let a game day pass: `dbg 24hrcycle 0.25` steps through 24 game hours, wait nine seconds, and the box "Your
  case of Corprus has worsened." shows. Do it twice more (three days in all): Strength is 4 higher and Intelligence 4
  lower than before the disease. Cast the cure (`player->Cast "cure blight
  disease" player`): Corprus is still there (`player->GetSpellEffects corprus`).
- **A character's own abilities.** In the Palace of Vivec (`dbg tp Vivec, Palace of Vivec`), `vivec_god->GetStrength`
  reads 200 (his record says 100, and his ability Divine Abilities adds 100), and `ash_ghoul->GetIntelligence` reads 70
  (his record says 100 and the blight Ash Woe Blight drains 20 to 40, 30 here).
- **A book in a fight.** Outdoors in Seyda Neen (`dbg tp -1790 -57340`), give the book (`dbg give bk_LivesOfTheSaints
  2`), start a fight with a rat (`dbg spawn rat`, `dbg combat`) and, in the inventory, read the book: "You cannot read
  during battle." shows and the book does not open. Drop one copy and use it where it lies: it opens. End the fight
  (`dbg combat calm`) and read the carried copy: it opens.
- **The sounds of a pier.** On Khuul's pier (`dbg tp -84000 122000 900`, then `dbg tp -87400 127400 300`), the creak of
  the boats grows as you come to them and is not heard from afar. `dbg areasounds status` lists the sounds mixed now
  (never more than six) with their left and right levels; `dbg areasounds off` silences them and `dbg areasounds` brings
  them back.
- **A tavern's fire and a ruin's machinery.** In Balmora's Eight Plates (`dbg tp Balmora, Eight Plates`) the torches
  crackle; in Arkngthand's Hall of Centrifuge (`dbg tp Arkngthand, Hall of Centrifuge`) the machinery, the steam and the
  lamps are heard. The lights' sounds come with this snapshot's script file; an older image is silent there.
- **The weathers' sounds.** In Seyda Neen (`dbg tp Seyda Neen`, then `dbg weather rain`), the rain is heard; `dbg weather
  thunder` adds the heavy rain and a thunder about every fifteen seconds; `dbg weather ash` and `dbg weather blight`
  play their wind. At Skaal Village (`dbg tp Skaal Village`, `dbg weather blizzard`) the blizzard is heard. In Arrille's
  Tradehouse the weather is silent and outdoors again it returns. `dbg weather sounds off` silences it. `dbg weather`
  names the sound playing.
- **A change into a thunderstorm.** In Seyda Neen, `dbg weather clear`, `dbg weather auto`, `ChangeWeather "Bitter
  Coast Region" 0`, then after a few seconds `ChangeWeather "Bitter Coast Region" 5`: the change takes about half a minute, the rain is silent at first and then
  rises, and the first thunders come once the storm is well in.
- **The cursed dagger.** At the Ramimilk shrine (`dbg tp Ramimilk, Shrine`), look at the Glass Dagger on its altar and
  take it: a Dremora Lord appears behind you and attacks (god mode on keeps you safe: `dbg god on`).
  `PlaceAtPC "dwarven ghost" 1 128 0` in the console puts a dwarven ghost in front of you the same way.
- **The guarded chest.** With god mode on (`dbg god on`), at the Almurbalarammi shrine (`dbg tp Almurbalarammi,
  Shrine`), use the chest: a Dremora Lord appears, the trap's spell lands and the chest stays shut. Use it again once
  the paralysis has ended (about fifteen seconds): its window opens.
- **A Stalhrim deposit.** In Raven Rock's mine (`dbg tp Raven Rock, Mine`), use the Stalhrim deposit: "You don't have
  the tools to do anything with this." shows and it stays shut. Give the pick (`player->AddItem "BM Nordic Pick" 1`) and
  use it again: its window opens with the Stalhrim.
- **A signpost.** Outdoors north of Seyda Neen (`dbg tp -1790 -57340` puts you on the road in front of the crossroads
  boards), look at the boards: "Seyda Neen" and "Hla Oad" show under the view, and the use key does nothing.
- **A shrine, a bed and a priest.** In Balmora's Temple (`dbg tp Balmora, Temple`), looking at a shrine shows its name;
  in Arrille's Tradehouse a bed shows its name and the use key opens its rest question. A priest of the Temple who stands
  before a shrine keeps the talk when you look at him.

## Known in this build

- **Some always-active spells are not complete:** the regenerations in a character's own spell list in the game data do
  not act
  ([OWN-LIST-REGEN-NOT-ACTING-70](../../bugs/OWN-LIST-REGEN-NOT-ACTING-70.md)).
- **A thunderstorm's lightning does not flash:** the thunder sounds and the sky and the land stay as they are
  ([THUNDER-FLASH-NOT-DRAWN-70](../../bugs/THUNDER-FLASH-NOT-DRAWN-70.md)).
- **A save that is refused names the wrong reason:** a save refused in noclip, with a book open or while a load waits
  tells the player to complete the registration and release and to check the save folder, which has nothing to do
  with the cause
  ([SAVE-REFUSED-MESSAGE-WRONG-REASON-70](../../bugs/SAVE-REFUSED-MESSAGE-WRONG-REASON-70.md)).
- **The held lockpick or probe is drawn as an empty hand:** the pick works, but the tool's own model and the original's
  pick and probe animation are not drawn in the hand yet
  ([PICKPROBE-DRAWN-EMPTY-HAND-70](../../bugs/PICKPROBE-DRAWN-EMPTY-HAND-70.md)).
- **NPC weapon use does not follow the original yet** in its stance, attack types, reach, blocking and bows; the people's
  ranged weapons are not drawn or used as the original does
  ([ACTOR-RANGED-WEAPON-NOT-HELD-69](../../bugs/ACTOR-RANGED-WEAPON-NOT-HELD-69.md),
  [ACTOR-SHOTS-ONLY-AT-PLAYER-69](../../bugs/ACTOR-SHOTS-ONLY-AT-PLAYER-69.md)). An armed creature with a shield swings
  in an odd way, with the shield drawn on the striking hand and the hand-to-hand swing used in place of its weapon's
  attack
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
  [Known list of v0.0.70-dev3](RELEASE-v0.0.70-dev3.md#known-in-this-build), the
  [Known list of v0.0.70-dev2](RELEASE-v0.0.70-dev2.md#known-in-this-build), the
  [Known list of v0.0.70-dev1](RELEASE-v0.0.70-dev1.md#known-in-this-build), the
  [Known list of v0.0.69-dev9](RELEASE-v0.0.69-dev9.md#known-in-this-build) and the lists before it stand, except what is
  fixed above. Every other open entry is in the [bug tracker](../../BUGS.md).
