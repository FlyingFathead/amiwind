# AmiWind v0.0.70-dev5 (in development)

_Last updated with AmiWind v0.0.70-dev5 (29 November 2026)._

Development snapshot, 29 November 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.69: Fix The World After You Put It Together](RELEASE-v0.0.69.md). Previous snapshot:
[v0.0.70-dev4](RELEASE-v0.0.70-dev4.md).

The fifth snapshot of v0.0.70 (title to come). The world's sounds are completed: the silt striders call and the
Clockwork City's spike traps sound from their own animations, the regions' winds, howls and wilderness calls play
outdoors from the first moment of a session, every person's and creature's footsteps keep to their own channel, and a
thunderstorm's lightning lights the picture. An armed creature with a shield holds the shield on its shield arm and
swings its own weapon, a person who fights with a bow, crossbow or thrown weapon holds it, and a save that is refused
says why. The emulator presets, `AmiWind-v0.0.70-dev5-FS-UAE.fs-uae` and `AmiWind-v0.0.70-dev5-WinUAE.uae`, both start
with 32 MB of Fast RAM, which the game needs. The silt strider's call, the regions' random sounds and the player's own
footsteps have been seen in play on a test image of this line; every other change below is fixed in the source, covered
by tests and the gate of its commit, and still to be seen in play. The checklist lists what to look at.

## New since v0.0.70-dev4

### Sound

- **The silt striders call, and the spike traps sound.** An animated object plays its idle animation over and over, and
  every sound key of that animation plays as the animation passes it, at the object, as in the original. Seyda Neen's
  silt strider makes its two calls every 26.6 seconds; they are heard at its place, quieter with distance and silent
  past its range, and they wait while the console is open. The Clockwork City's spike traps sound the same way
  ([ACTIVATOR-OWN-SOUND-SILENT-70](../../bugs/ACTIVATOR-OWN-SOUND-SILENT-70.md);
  [the animated objects' sounds](../../MWSCRIPT_BYTECODE.md#the-animated-objects-sounds-v0070)). The strider has been
  seen in play; the spike traps have not.
- **The regions' random sounds play outdoors.** The winds of the Bitter Coast, the howls, rocks and winds of the
  Ashlands, the wilderness calls of Solstheim play one at a time with a wait of a few seconds between them, as in the
  original, and none in a room. The Ashlands at Ald'ruhn, Solstheim and the Bitter Coast have been seen in play
  ([REGION-AMBIENT-SOUNDS-SILENT-70](../../bugs/REGION-AMBIENT-SOUNDS-SILENT-70.md);
  [the regions' random sounds](../../MWSCRIPT_BYTECODE.md#the-regions-random-sounds-v0070)).
- **They play from the first moment in the region a session starts in.** The region's list was read before the script
  data had loaded and stayed empty until the player went into a room and came out again; it is now read again once the
  data has loaded
  ([REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70](../../bugs/REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70.md)).
- **A step no longer cuts the other sounds of a body.** Every person's, creature's and the player's footsteps play on
  their own channel, so a step no longer cuts a door's closing sound, a landing or drowning, and the player's steps test
  for water only in the frame a step is due. The player's own footsteps (Options > Audio, off by default; the people's and
  creatures' are on by default) have been seen in play, four walks in Arrille's Tradehouse
  ([STEP-CUTS-BODY-CHANNEL-SOUNDS-70](../../bugs/STEP-CUTS-BODY-CHANNEL-SOUNDS-70.md);
  [the animation page](../../ANIMATION.md)).
- **What the sounds cost.** Measured on the v0.0.70-dev4 image (the sound markers, the lights and the weathers' sounds),
  the area sounds take 14 to 34 microseconds a frame to mix and 1 to 4 to choose on the emulator (the busiest place, 32
  sources and 5 heard at once, about 20), the weathers' 24 to 38 to mix and 2 to 33 to choose, and 112 to 191 while a
  thunderstorm comes in, a frame being 16.5 ms. On the Raspberry Pi 4B, with the same image, each reading window lasted
  about 56 seconds, the same with the sounds on and off: the Hall of Centrifuge in Arkngthand, at about 18 to 19 frames
  a second, takes 245 microseconds to mix and 16 to choose, about 0.5 % of a frame, with 1,047 frames in the window with
  the sounds on and 1,053 with them off; Seyda Neen in a thunderstorm, at about 15 frames a second, takes 174 with the
  weather's sounds on and 164 off, about 0.25 % of a frame. The animated objects' calls and the regions' random sounds of
  this snapshot were read on the emulator on a test image of this line: by Seyda Neen's silt strider 7 to 51
  microseconds choosing and 38 to 52 mixing a frame, in the Ashlands over 60 seconds 74 choosing and 10 mixing, and in the
  first seconds after an arrival up to 216 to 263 choosing, while the region's next sound is read from the disk in that
  frame (the same cause as the thunder, [AMBIENT-SOUND-READ-IN-FRAME-68](../../bugs/AMBIENT-SOUND-READ-IN-FRAME-68.md)).
  They are not yet measured on the Raspberry Pi. Both settings stay on
  ([the measurements](../../performance/SOUND-COST.md)).

### Weather

- **A thunderstorm's lightning lights the picture.** A strike brightens the whole picture for a moment and the
  brightness fades away again, as the original's flash lights the sky and the land; strikes close together add up.
  The setting `aw_weather_flash` (on by default; `dbg weather flash on|off`) switches it
  ([THUNDER-FLASH-NOT-DRAWN-70](../../bugs/THUNDER-FLASH-NOT-DRAWN-70.md);
  [weather](../../DAY_NIGHT_AND_SKY.md)).

### Fighters

- **An armed creature with a shield holds the shield on its shield arm and swings its own weapon.** The skeleton
  champion, after a skeleton with a two-handed warhammer, held its axe and shield in the warhammer's grip: the shield
  over its striking hands, the axe hidden, a two-handed chop. What the animation picks keep for an actor (its stance,
  whether it fights, a draw under way) now belongs to that actor alone and starts afresh at every map and every spawn
  ([CREATURE-SHIELD-ON-STRIKING-HAND-69](../../bugs/CREATURE-SHIELD-ON-STRIKING-HAND-69.md),
  [CREATURE-ARMED-SWINGS-HANDTOHAND-69](../../bugs/CREATURE-ARMED-SWINGS-HANDTOHAND-69.md);
  [the animation kit](../../ANIMKIT.md)).
- **A person who fights with a bow, a crossbow or a thrown weapon holds it.** 71 of the 193 ranged fighters' records
  had a model with no item tag and shot with an empty hand; their weapon now hangs on the right hand's weapon bone, as in
  the original
  ([ACTOR-RANGED-WEAPON-NOT-HELD-69](../../bugs/ACTOR-RANGED-WEAPON-NOT-HELD-69.md);
  [actor records](../../ACTOR_RECORDS.md)).

### Saving

- **A save that is refused names its own cause.** After the game's own line, a save refused in noclip, in fly mode, with
  a book open or while a saved game is still loading says which of them it is, and no longer tells the player to finish
  the registration and check the save folder
  ([SAVE-REFUSED-MESSAGE-WRONG-REASON-70](../../bugs/SAVE-REFUSED-MESSAGE-WRONG-REASON-70.md);
  [the saved game](../../SAVEGAME_PLAN.md)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.70-dev4](RELEASE-v0.0.70-dev4.md#in-game-checklist-for-this-snapshot), the
[checklist of v0.0.70-dev3](RELEASE-v0.0.70-dev3.md#in-game-checklist-for-this-snapshot), the
[checklist of v0.0.70-dev2](RELEASE-v0.0.70-dev2.md#in-game-checklist-for-this-snapshot) and the
[checklist of v0.0.70-dev1](RELEASE-v0.0.70-dev1.md#in-game-checklist-for-this-snapshot) stand. The sounds below come
with this snapshot's script file; an older image is silent there. Nothing in this list has been seen in play on this
snapshot's own image unless it says so:

- **Seyda Neen's silt strider.** In Seyda Neen (`dbg tp Seyda Neen`), stand near it (`player->Position -8800 -70100 -60
  180`): its two calls are heard about every 26 seconds, louder on the side it stands. `dbg areasounds status` has the
  line "timed sounds (the animated objects' keys)" with the count played, which grows by 2 every 26.6 seconds. Come
  off to 4,500 units (`player->Position -8800 -66000 -60 180`): still faintly heard; at 6,500
  (`player->Position -8800 -64000 -60 180`): not heard, the count still grows. Back near it, open the console (the
  backquote key) for 30 seconds: the count does not grow while it is open. `dbg areasounds off` silences it. Seen in play
  on a test image of this line.
- **The winds of the Bitter Coast.** Outdoors in Seyda Neen, `dbg areasounds status` has the line "region sounds on:
  region Bitter Coast (12 sounds)", and a wind is heard about every 5 to 10 seconds. In Arrille's Tradehouse (`dbg tp
  Seyda Neen, Arrille's Tradehouse`) the line says "region: none" and no new region sound plays; back outdoors
  (`dbg tp Seyda Neen`) they return. Seen in play on a test image of this line.
- **The howls of the Ashlands and the calls of Solstheim.** At Ald'ruhn (`dbg tp Ald'ruhn`, then `player->Position -17946
  54300 1620 0`) the Ashlands' howls, rocks and winds are heard, 20 sounds in the region's list; at Skaal Village (`dbg tp
  Skaal Village`) the wilderness calls of Solstheim, each about 12 seconds long. Seen in play on a test image of this
  line.
- **The region's sounds from the first moment.** Start a New Game, leave the Census and Excise Office and stay outdoors at
  Seyda Neen (or load a game saved outdoors at Seyda Neen and stay where you are): the winds are heard within about ten
  seconds, without going into a room and out again first.
- **The player's own footsteps.** In Arrille's Tradehouse (`dbg tp Seyda Neen, Arrille's Tradehouse`), `dbg footsteps
  on`, then walk across the wooden floor: with no boots worn, a bare foot's step for each foot in turn; `dbg footsteps off` ends them. Seen
  in play on a test image of this line.
- **The people's footsteps and a step that cuts nothing.** Among the walking people of Seyda Neen (`dbg tp Seyda Neen`),
  the walkers' steps are heard; `aw_npc_footsteps 0` silences them and `aw_npc_footsteps 1` brings them back. A step no
  longer cuts a door's closing sound or a landing; listen for them while people walk by.
- **A thunderstorm's lightning.** In Seyda Neen (`dbg tp Seyda Neen`), `dbg weather thunder`: at each strike the picture
  brightens for a moment and fades, about four strikes a minute, a close one brighter than a far one; `dbg weather` ends
  with the strikes counted and the flash level. `dbg weather flash off` leaves the picture as it is while the thunder
  still sounds; `dbg weather flash on` brings it back.
- **The skeleton champion.** In the combat playground, fight a skeleton first (`dbgmode combat group 1 skeleton`), then the
  champion on the same pit (`dbgmode combat group 1 skeleton champion`, with god mode on: `dbg god on`): the champion
  draws its silver war axe in the right hand and its iron shield on the left forearm, and chops, slashes and thrusts
  one-handed; at the wind-up of a chop the shield comes up across the face and the axe goes up behind the head, never
  both hands on one grip. `dbg animkit pick` with the crosshair on it names its stance, the axe's one-handed stance 7
  (the warhammer's two-handed stance is 4), and counts the picks started afresh. Look at it also in third person
  (`dbg camera third`).
- **People with a bow, a crossbow and thrown stars.** With god mode on, away from the playground (`dbgmode combat exit`),
  `dbg spawn aglaril` (a long bow), `dbg spawn "birama andaram"` (a steel crossbow) and `dbg spawn "both gro-durug"`
  (chitin throwing stars) one at a time: the weapon is in the right hand and the stance is the bow's, the crossbow's or
  the thrower's. `aglaril->startcombat player` (and the same for the other two) makes the person shoot at you:
  `dbg combat` says "Shots: fired ..., hit you ...". `dbg animkit pick` says "Held items on models without a tag: N
  models" with N at least 1. Against a mudcrab (`dbg spawn mudcrab`, `aglaril->startcombat mudcrab`) the person does not
  shoot yet, as the list below says.
- **A save that is refused.** Switch on the developer commands first (`developer 1`). In Seyda Neen (`dbg tp Seyda Neen`), `noclip`, then `aw_quicksave`: "You cannot save your
  game right now: noclip is on."; `noclip` again to end it. `fly` and `aw_quicksave`: "fly mode is on."; `fly` again.
  Give a book (`player->additem bk_a1_1_caiuspackage 1`), open it from the inventory and `aw_quicksave`: "a book or a
  scroll is open."; close it (Escape) and `aw_quicksave` saves. `aw_quickload; aw_quicksave`: "a saved game is still
  loading." None of them mentions the registration or the save folder.

## Known in this build

- **The player cannot shoot a bow, a crossbow or a thrown weapon:** the attack does nothing
  ([PLAYER-RANGED-SHOT-MISSING-70](../../bugs/PLAYER-RANGED-SHOT-MISSING-70.md)).
- **A ranged fighter shoots only at the player:** against another actor it strikes with the weapon in melee
  ([ACTOR-SHOTS-ONLY-AT-PLAYER-69](../../bugs/ACTOR-SHOTS-ONLY-AT-PLAYER-69.md)).
- **People do not shield their faces in ash storms, blight storms and blizzards yet**
  ([ACTOR-STORM-POSE-51](../../bugs/ACTOR-STORM-POSE-51.md)).
- **The falling rain, snow and ash are off by default** until their cost in a frame is measured; the weathers' sky and
  sounds are on.
- **Each thunder's sample is read from the disk in the frame it is chosen,** which a frame of a thunderstorm coming in
  shows as 112 to 191 microseconds
  ([AMBIENT-SOUND-READ-IN-FRAME-68](../../bugs/AMBIENT-SOUND-READ-IN-FRAME-68.md)).
- **Some always-active spells are not complete:** the regenerations in a character's own spell list in the game data do
  not act
  ([OWN-LIST-REGEN-NOT-ACTING-70](../../bugs/OWN-LIST-REGEN-NOT-ACTING-70.md)).
- **The held lockpick or probe is drawn as an empty hand:** the pick works, but the tool's own model and the original's
  pick and probe animation are not drawn in the hand yet
  ([PICKPROBE-DRAWN-EMPTY-HAND-70](../../bugs/PICKPROBE-DRAWN-EMPTY-HAND-70.md)).
- **NPC weapon use does not follow the original yet** in its stance, attack types, reach and blocking
  ([ACTOR-BLOCK-RULES-DIFFER-69](../../bugs/ACTOR-BLOCK-RULES-DIFFER-69.md),
  [ACTOR-FIGHT-WEAPON-NEVER-RERATED-69](../../bugs/ACTOR-FIGHT-WEAPON-NEVER-RERATED-69.md)).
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
  [Known list of v0.0.70-dev4](RELEASE-v0.0.70-dev4.md#known-in-this-build), the
  [Known list of v0.0.70-dev3](RELEASE-v0.0.70-dev3.md#known-in-this-build), the
  [Known list of v0.0.70-dev2](RELEASE-v0.0.70-dev2.md#known-in-this-build), the
  [Known list of v0.0.70-dev1](RELEASE-v0.0.70-dev1.md#known-in-this-build), the
  [Known list of v0.0.69-dev9](RELEASE-v0.0.69-dev9.md#known-in-this-build) and the lists before it stand, except what is
  fixed above. Every other open entry is in the [bug tracker](../../BUGS.md).
