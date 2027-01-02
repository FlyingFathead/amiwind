# AUDIO-STOP-CHANNEL-RANGE-39: Stopping an entity sound skips half the dynamic mixer slots

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 17 October 2026, in v0.0.42 |
| Last checked | 13 October 2026, in v0.0.39-dev1, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.39-dev1 (40 releases); the last look: first noticed, 13 October 2026. |
| Filed | By someone not recorded, on 14 October 2026, time not recorded, in v0.0.39 |
| Closed | Not closed |
| Where | AmiQuake entity sound cancellation in snd_dma.c |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 13 October 2026, in v0.0.39-dev1 |
| Reproduction | unknown |
| Duplicate of | no |
| Persists in | v0.0.39-dev1 (last seen) |
| Severity | medium: Upper dynamic slots can keep playing after cancellation while speech pose timing has stopped. |
| Family | Music and sound (`audio`) |
| Feature | Sound effects (`sound-effects`) |
| Playtest version | none: found in source (development branch, tests or gates), not in a playtest build |
| From commit | source and engine cb06544 |
| CHIM engine version | none: legacy engine |
| Platform or emulator | not in game (Source audit; prepared synthetic PCM fixture has not executed and native occurrence is not isolated.) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-13: reported in v0.0.39-dev1
- 2026-10-13: UI-DEATH-DAMAGE-TINT-38, candidate: AUDIO-STOP-CHANNEL-RANGE-39 (2026-10-13): RC1 integrates cancellation over the allocator dynamic interval (4..11), retaining entity/channel matching and music controls.
- 2026-10-14: Renewed RC2 gameplay reports: AUDIO-STOP-CHANNEL-RANGE-39: 13 October 2026: source review found S_StopSound scanning 0..7 while the allocator uses dynamic slots 4..11.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.42-dev1 (17 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Symptom

An entity sound assigned to dynamic mixer slots 8 through 11 can continue after
S_StopSound is called for its entity and channel. Speech-pose timing is cleared
first, so the model can stop speaking while its audio continues. This is a
source finding; a maintainer-visible occurrence has not been isolated.

## Where

AmiQuake sound channel selection and stopping in engine/aga/src/snd_dma.c.
Found while tracing cancellation for ambient speech during combat.

## How it happened

SND_PickChannel allocates eight dynamic channels starting after NUM_AMBIENTS,
which is four. S_StopSound instead scanned indices zero through seven. It
included ambient slots and missed the upper four dynamic slots. The channel
layout comment in sound.h described the same incorrect ordering.

## Why it was not caught

The existing real-mixer fixture exercised whole-scene cancellation and speech
tails, but did not stop an individual entity sound in every dynamic slot.

## Reproduction

Place an entity voice in each dynamic slot, especially indices 8 through 11,
then stop that exact entity/channel. Inspect channel activity and mixed PCM.
The old loop cannot visit the upper slots. A synthetic PCM fixture is prepared;
its execution and native audio reproduction remain pending.

## Repair

Use the same dynamic interval as SND_PickChannel. Preserve exact entity/channel
matching and AW_SpeechStop. Do not touch ambient or static channels, music or
the separately preserved scene voice tail. Correct the channel-layout comment.
This reuses the existing AmiQuake mixer; no new allocation or per-frame pass.

## Verification

Pending. The existing real-mixer fixture now includes all eight dynamic slots,
wrong-channel calls, other entities, ambient/static isolation, speech timing
and PCM silence after stopping the last slot. No test, target compile or native
audio pass has been recorded for this change. This does not itself fix greeting
policy or subtitle ownership in COMBAT-AMBIENT-SPEECH-GATING-38.

## Prevention

Exercise allocator and stopper boundaries together using the actual mixer.
Keep unrelated channels and music as controls, and require an exact-build
native combat-speech clip before claiming the broader speech issue repaired.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Music and sound (`audio`). The mixer must stay fed through loads and scene changes; music starts after loads settle. See [families](README.md#families).

- [ACTIVATOR-OWN-SOUND-SILENT-70](ACTIVATOR-OWN-SOUND-SILENT-70.md): Activators that name their own sound, such as the silt striders' call, are silent
- [ALCHEMY-INGREDIENT-ADD-NO-SOUND-76](ALCHEMY-INGREDIENT-ADD-NO-SOUND-76.md): The alchemy window plays no sound when an ingredient is put into a slot
- [AUDIO-03](AUDIO-03.md): Audio glitch at the post-movie load into the Jiub opening scene (WinUAE)
- [AUDIO-APPEARANCE-29](AUDIO-APPEARANCE-29.md): Music pause entering character race selection
- [AUDIO-CLOCK-29](AUDIO-CLOCK-29.md): Long audio DMA gaps lose elapsed playback time
- [AUDIO-DMA-CLOCK-DRIFT-35](AUDIO-DMA-CLOCK-DRIFT-35.md): The mixer estimates the audio DMA position from the EClock, not from the hardware, so the two can drift apart over a long session
- [AUDIO-EFFECTS-DEFAULT-29](AUDIO-EFFECTS-DEFAULT-29.md): Effects volume should default to 75%
- [AUDIO-ENTER-29](AUDIO-ENTER-29.md): Sub-second soundtrack cut on Enter to follow the guard
- [AUDIO-HOST-LOAD-33](AUDIO-HOST-LOAD-33.md): Music and sound crackle when the emulator shares a fully loaded CPU
- [AUDIO-LOAD-29](AUDIO-LOAD-29.md): OST crackles under heavy loading
- [AUDIO-LOCAL-SOUND-CUTS-58](AUDIO-LOCAL-SOUND-CUTS-58.md): One blow's combat sounds cut each other: every local sound replaces the player's other sounds, so only the last of swish, armour struck and Health Damage is heard
- [AUDIO-LOGO-31](AUDIO-LOGO-31.md): Music crackles while the startup logo plays (WinUAE)
- [AUDIO-MAGIC-STOPS-SPEECH-54](AUDIO-MAGIC-STOPS-SPEECH-54.md): A magic sound played as entity -1 stopped every NPC voice mid-line: AW_SpeechStop(-1) matched all speakers
- [AUDIO-NEWGAME-30](AUDIO-NEWGAME-30.md): Music crackles when confirming New Game (WinUAE)
- [AUDIO-SFX-NAME-TABLE-FULL-58](AUDIO-SFX-NAME-TABLE-FULL-58.md): The mixer's sound name table (512 entries) is never emptied during a session: once 512 different sounds have played, every new voice line or effect stays silent
- [AW-20260928-02](AW-20260928-02.md): Dock/menu freeze and looping audio
- [AW-20260928-15](AW-20260928-15.md): Prison wave ambience masks dialogue
- [AW-20260929-03](AW-20260929-03.md): Music cuts during loading
- [AW-20260929-05](AW-20260929-05.md): Ship waves too quiet
- [BOOK-JOURNAL-SOUNDS-SILENT-73](BOOK-JOURNAL-SOUNDS-SILENT-73.md): Opening, turning the pages of and closing a book, a scroll or the journal plays no sound
- [BOOK-OPEN-SOUND-SILENT-73](BOOK-OPEN-SOUND-SILENT-73.md): Opening a book to read it plays no sound, where the original plays its book-opening sound
- [CARRIED-LIGHT-SOUND-SILENT-76](CARRIED-LIGHT-SOUND-SILENT-76.md): A carried torch or lantern that has a sound plays no sound while it is held, by the player or by a person
- [CHIM-ROOMS-WATER-SOUND-48](CHIM-ROOMS-WATER-SOUND-48.md): CHIM water rooms have no ambient water sound in their water: room maps got it from their visibility pass
- [COMBAT-AMBIENT-SPEECH-GATING-38](COMBAT-AMBIENT-SPEECH-GATING-38.md): Ambient greetings and subtitles interrupt combat
- [COMBAT-MUSIC-AIR-SWING-35](COMBAT-MUSIC-AIR-SWING-35.md): Swinging at the air starts the combat music; it should start only when the player attacks a valid combat target (an NPC or creature)
- [COMBAT-MUSIC-NEVER-ENDS-65](COMBAT-MUSIC-NEVER-ENDS-65.md): The battle music keeps playing after the player has left the fight behind
- [COMBAT-MUSIC-PLAYGROUND-SILENT-69](COMBAT-MUSIC-PLAYGROUND-SILENT-69.md): In a combat playground fight the battle music does not start, though the fighter attacks the player
- [COMBAT-MUSIC-STUCK-64](COMBAT-MUSIC-STUCK-64.md): The battle music keeps playing after the fight has ended
- [COMBAT-SOUNDS-RULE-OFF-58](COMBAT-SOUNDS-RULE-OFF-58.md): The original's combat sounds are switched off by default: normal play hears one sound per outcome, not OpenMW's set (swing swish, the armour piece struck, blocks, punches, criticals)
- [COMBAT-VOICES-SILENT-33](COMBAT-VOICES-SILENT-33.md): Player pain grunts and hostile NPC taunts are not heard in fights
- [CREATURE-ANIM-SOUND-54](CREATURE-ANIM-SOUND-54.md): A creature's sound generators from its animations are not played
- [CREATURE-SOUND-KEYS-SILENT-73](CREATURE-SOUND-KEYS-SILENT-73.md): The sounds a creature's own animation names are not played: the swish of its swing, the centurions' steam, the Imperfect's machinery, the wolves' howl
- [CREATURE-SOUNDS-CLIFFRACER-SILENT-58](CREATURE-SOUNDS-CLIFFRACER-SILENT-58.md): The combat playground stops after 30 s without input: the idle vanity camera's full view skips the playground, so the sounds mode goes silent
- [CUSTOM-OST-SLOT-53](CUSTOM-OST-SLOT-53.md): Requested: a custom OST slot: the user's own track built into the image and a player routine for it, apart from the playlist
- [DIALOGUE-SERVICE-SOUNDS-SILENT-73](DIALOGUE-SERVICE-SOUNDS-SILENT-73.md): The dialogue's services play none of the original's sounds: a spell bought, a trade closed, a made spell bought, a guild guide's travel, a merchant's repair
- [DOCK-GUARD-DOOR-LINE-NOT-REPEATED-72](DOCK-GUARD-DOOR-LINE-NOT-REPEATED-72.md): The dock guard does not repeat his voiced line once he stands at his post by the office door
- [DOOR-AUDIO-SECOND-COPY-48](DOOR-AUDIO-SECOND-COPY-48.md): The door audio stage converts its own copies of the 10 door sounds the media stage already converted (166,338 bytes stored twice)
- [DROP-PLAYS-USE-SOUND-78](DROP-PLAYS-USE-SOUND-78.md): Dropping a potion from the inventory plays a sound that reads as drinking it
- [ENCHANT-SOUNDS-SILENT-73](ENCHANT-SOUNDS-SILENT-73.md): Enchanting an item, recharging one with a soul gem and trapping a soul play none of the original's sounds
- [ENGINE-MUSIC-NO-OFF-SWITCH-36](ENGINE-MUSIC-NO-OFF-SWITCH-36.md): The soundtrack has no off switch: music can only be disabled by deleting music/playlist.txt from the image
- [ENGINE-SOUND-NAME-SYSERROR-35](ENGINE-SOUND-NAME-SYSERROR-35.md): A sound name of 64 characters or more, or more than 512 sounds in a session, stopped the program
- [INVENTORY-ACTIONS-NO-SOUND-73](INVENTORY-ACTIONS-NO-SOUND-73.md): Equipping, taking off and dropping items in the inventory, and clicking its tabs and menu entries, make no sound
- [ITEM-UP-DOWN-SOUNDS-SILENT-73](ITEM-UP-DOWN-SOUNDS-SILENT-73.md): Taking, putting on, taking off or dropping an item plays none of the original's item sounds
- [LANDING-SOUND-SILENT-70](LANDING-SOUND-SILENT-70.md): Landing from a jump or a fall makes no sound, on land or in water
- [LAVA-HURT-SOUND-SILENT-73](LAVA-HURT-SOUND-SILENT-73.md): Lava and the objects that hurt whoever stands on or touches them take health without the Health Damage sound
- [MAGIC-SCHOOL-CAST-SOUNDS-NOT-IN-IMAGE-73](MAGIC-SCHOOL-CAST-SOUNDS-NOT-IN-IMAGE-73.md): Spells of six schools cast without their cast sound: the school cast sound files are missing from the image
- [MAGIC-SOUND-EFFECT-SILENT-73](MAGIC-SOUND-EFFECT-SILENT-73.md): The Sound spell effect plays no sound on its target
- [MENU-CLICK-SOUND-MISSING-73](MENU-CLICK-SOUND-MISSING-73.md): Pressing a button in the rest window (Rest, Wait, Until Healed) plays no menu click sound
- [MENU-SIZE-SOUND-SILENT-73](MENU-SIZE-SOUND-SILENT-73.md): Opening the menus plays no sound, where the original plays its window sound
- [MUSIC-DEATH-SILENT-33](MUSIC-DEATH-SILENT-33.md): No death music when the player dies
- [MUSIC-DEATH-TRACK-RANDOM-60](MUSIC-DEATH-TRACK-RANDOM-60.md): The death music played in the wilderness while the player was alive
- [MUSIC-OPENING-CLIP-31](MUSIC-OPENING-CLIP-31.md): A clip of another track plays while the opening scene loads
- [MUSIC-STARTUP-TRACK-31](MUSIC-STARTUP-TRACK-31.md): A random world track plays under the startup logo
- [MWSCRIPT-AUDIO-FIRST-48](MWSCRIPT-AUDIO-FIRST-48.md): The game's scripts start no sounds, lines or music cues: MWScript compiled by the builder, audio first
- [MWSCRIPT-ONESHOT-SLOTS-LEAK-54](MWSCRIPT-ONESHOT-SLOTS-LEAK-54.md): Script one-shot sounds never freed their slot: after 32 distinct one-shots in a map new script sounds were dropped
- [MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68](MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68.md): GetSoundPlaying and StopSound see only sounds the same script started, a loop on another object moves to the script's own object, and the pitch argument of the VP sound calls is not used
- [NEAR-WATER-SOUND-SILENT-70](NEAR-WATER-SOUND-SILENT-70.md): The water's lapping sound never plays near the sea, the lakes or a room's water
- [NPC-GREETING-PICK-33](NPC-GREETING-PICK-33.md): Greetings take the highest disposition threshold at a fixed 50, OpenMW takes the first line that matches
- [NPC-VOICE-BARKS-33](NPC-VOICE-BARKS-33.md): NPCs never say their combat, hit, flee or idle voice lines
- [NPC-VOICE-INTRUDER-THIEF-NO-EVENT-58](NPC-VOICE-INTRUDER-THIEF-NO-EVENT-58.md): NPCs never say their Intruder or Thief lines: the voice table holds them for 2,654 NPCs, but no engine event says them
- [NPC-VOICE-ON-EFFECTS-VOLUME-69](NPC-VOICE-ON-EFFECTS-VOLUME-69.md): NPC voice lines from the voice table and script Say play at the effects volume, not the dialogue volume
- [OBJECT-GROUP-SOUND-KEYS-SILENT-70](OBJECT-GROUP-SOUND-KEYS-SILENT-70.md): An animated object's sounds in the moves a script plays (the Clockwork City's levers, doors and machines) are not played
- [PLACED-ANIMATED-OBJECT-SOUND-SILENT-70](PLACED-ANIMATED-OBJECT-SOUND-SILENT-70.md): An animated object a script places, such as the werewolf change's effect, does not play the sounds of its animation
- [PLAYER-FOOTSTEPS-NONE-58](PLAYER-FOOTSTEPS-NONE-58.md): The player has no footstep sounds: only NPCs play them, and there is no setting for the player's own
- [PLAYER-FOOTSTEPS-OPTION-SILENT-70](PLAYER-FOOTSTEPS-OPTION-SILENT-70.md): With the player's own footsteps switched on in the options, walking makes no step sound
- [PUNCH-AUDIO-COVERAGE-29](PUNCH-AUDIO-COVERAGE-29.md): Original punch swing/hit sound coverage unverified
- [REGION-AMBIENT-SOUNDS-SILENT-70](REGION-AMBIENT-SOUNDS-SILENT-70.md): The regions' random ambient sounds (winds, howls, rocks, rumbles) never play outdoors
- [REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70](REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70.md): The region's random sounds stay silent in the region the game starts in until the player leaves it and comes back
- [SCRIPT-SOUND3D-FALLOFF-LINEAR-70](SCRIPT-SOUND3D-FALLOFF-LINEAR-70.md): A script's one-shot sound at an object fades in a straight line with distance and takes its volume byte linearly, not as in the original
- [SOUND-BREAKS-UP-LOW-FPS-79](SOUND-BREAKS-UP-LOW-FPS-79.md): Sound breaks up in play when the frame rate falls to about one frame a second
- [SOUND-LOST-IN-LONG-FRAME-73](SOUND-LOST-IN-LONG-FRAME-73.md): A short sound started in a frame that runs long is not heard: the first menu click on the inventory's Weapons tab is silent
- [SOUND-MARKERS-SILENT-48](SOUND-MARKERS-SILENT-48.md): The original's sound markers are placed but silent: 2,163 in Morrowind (187 outdoors in 78 cells, 1,976 in 434 rooms), water under the Khuul pier, creaking under bridges and boats
- [SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72](SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72.md): Casting Spark plays the Destruction school's cast, bolt and explosion sounds instead of the shock effect's own sounds
- [STEP-CUTS-BODY-CHANNEL-SOUNDS-70](STEP-CUTS-BODY-CHANNEL-SOUNDS-70.md): A footstep cuts the other sounds on the same actor's body channel: the player's steps (when switched on) end a load door's opening or closing sound, and an NPC's or creature's steps end its own landing or drowning sound
- [THROWN-NEXT-DRAW-SOUND-SILENT-76](THROWN-NEXT-DRAW-SOUND-SILENT-76.md): Drawing the next thrown weapon (a dart, a star, a throwing knife) into the hand for a throw plays no sound
- [TOMB-MUSIC-OVER-AMBIENT-60](TOMB-MUSIC-OVER-AMBIENT-60.md): Ancestral tombs play the exploration music over the tomb ambience
- [UNDERWATER-SOUND-SILENT-70](UNDERWATER-SOUND-SILENT-70.md): No underwater sound plays while the player is under water
- [WEATHER-SOUNDS-MISSING-68](WEATHER-SOUNDS-MISSING-68.md): The weathers have no sounds: no rain, thunderstorm, ash storm, blight storm or blizzard sound plays
- [WIN-05](WIN-05.md): Intermittent WinUAE background-music snapping

<!-- END GENERATED CATEGORY -->
