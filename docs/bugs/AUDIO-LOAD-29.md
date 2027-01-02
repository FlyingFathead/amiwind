# AUDIO-LOAD-29: OST crackles under heavy loading

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 2 times; something has to be done

- Reported with v0.0.51-dev1 at 2026-10-25 01:16 +0300: v0.0.51-dev1 image, FS-UAE 32 MB, same five loads: longest gaps 44-121 ms after the first load (319 ms), 0 late in every load; the first load printed 'music ran dry 1 times'. WinUAE listen pending
- Reported with v0.0.51-dev2 at 2026-10-25 03:53 +0200: dev2, FS-UAE 32 MB: first load of a session 310 ms, music ran dry 3 times (311 ms, 2 on the chamber run; dev1 319 ms, 1); later loads 39-129 ms, 0 late

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 28 October 2026, in v0.0.54 |
| Last checked | 25 October 2026 01:53 UTC, in v0.0.51-dev2, a report |
| Status reason | Not seen or checked since v0.0.51-dev2 (28 releases); the last look: a sighting, 25 October 2026. Its last fix step: shipped, v0.0.57 (a6f1fdde62), 31 October 2026. |
| Filed | By the maintainer, on a date not recorded, in a version not recorded |
| Closed | Not closed |
| Where | Music mixer during heavy loads (ship hull to deck, entering Census office) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 6 October 2026, in v0.0.29-rc1 |
| Reproduction | unknown |
| Duplicate of | no |
| Persists in | v0.0.29-rc1, v0.0.29-rc2, v0.0.30-rc1 (last seen) |
| Severity | high: The music never crackling through loads is the project s golden standard (the maintainer, 24 October 2026); the opening is the first thing every player hears |
| Family | Music and sound (`audio`) |
| Feature | Sound effects (`sound-effects`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a commit | v0.0.57 (9ba12f9edf) | 2026-10-25 | commit 9ba12f9edf of 2026-10-25, in the history of the development line at a52ca365c6; the first pushed snapshot that holds it is v0.0.57 | the commit that carries the fix of this entry (its message names the entry) |
| shipped | the v0.0.57 release | v0.0.57 (a6f1fdde62) | 2026-10-31 | the pushed v0.0.57 release is the tree of a6f1fdde62, which holds the fix commits a0e27aec42, f35218255c, 5ffd556d44, 646190fae2, 9ba12f9edf (git merge-base --is-ancestor) | A pushed release holds the fix; it stays open until a check in play confirms it. |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-06 | v0.0.29-rc1 | noticed | - | - | - | - | maintainer | - |
| 2026-10-25 01:16 +0300 | v0.0.51-dev1 | seen again | - | - | - | - | - | v0.0.51-dev1 image, FS-UAE 32 MB, same five loads: longest gaps 44-121 ms after the first load (319 ms), 0 late in every load; the first load printed 'music ran dry 1 times'. |
| 2026-10-25 03:53 +0200 | v0.0.51-dev2 | seen again | - | - | - | - | - | dev2, FS-UAE 32 MB: first load of a session 310 ms, music ran dry 3 times (311 ms, 2 on the chamber run; dev1 319 ms, 1); later loads 39-129 ms, 0 late |
| unknown | unknown | filed | - | - | - | - | the maintainer | - |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-06: reported in v0.0.29-rc1
- 2026-10-06: Latest scoped RC2 playtest confirmations: WinUAE guard-follow, race-selection and heavy-load music continuity remain open, including the reopened appearance-entry report below.
- 2026-10-06: v0.0.29-rc2: Latest v0.0.29-rc2 playtest report: AUDIO-ENTER-29 / AUDIO-LOAD-29 remain open: the current WinUAE playtest still reports music crackle and pauses, including Enter to follow the guard.
- 2026-10-06: v0.0.29-rc2: v0.0.29-rc2: Let There Be (Just a Bit More) Light: Recorded 2026-10-06T21:23:03+03:00.
- 2026-10-06: Current RC1 regression checkpoint: Delivered playtest remains v0.0.29-rc1.
- 2026-10-06: Loading-audio candidate evidence: The next candidate limits loading-only asset reads to 4 KiB and services audio between reads.
- 2026-10-06: RC1 the maintainer playtest follow-up: Recorded 2026-10-06T13:09:20+00:00.
- 2026-10-06: Current RC1 regression checkpoint: Consolidated RC1 reports, coordinates and scoped positive observations: RC1 playtest ledger (docs/history/feedback/RC1_PLAYTEST_LEDGER.md).
- 2026-10-07: v0.0.30-rc1: v0.0.30-rc1 the maintainer playtest summary: WinUAE playtest by the maintainer: Census office interiors work (CENSUS-ENTITIES-30 accepted), mushroom picking on the road to Balmora works, Balmora works and torches work.
- 2026-10-07: v0.0.30-rc1: CENSUS-ENTITIES-30: maintainer-accepted in v0.0.30-rc1: The maintainer WinUAE playtest of v0.0.30-rc1: the Census and Excise Office interiors work.
- 2026-10-07: AUDIO-NEWGAME-30: rc1 playtest audio reports: v0.0.30-rc1 WinUAE playtest by the maintainer: music crackles when confirming New Game (new, report (AUDIO-NEWGAME-30)); crackles as the game fades in after the intro (AUDIO-03); a split-second ...
- 2026-10-09: AUDIO-HOST-LOAD-33: crackle on a saturated host: AUDIO-HOST-LOAD-33: the maintainer heard music and sound crackle and snap throughout CHIM Preview 1 played on a PC whose CPU was at 100 % with build jobs; the same build was clean on a ...
- 2026-10-25: fixed in source: a commit, v0.0.57 (9ba12f9edf); commit 9ba12f9edf of 2026-10-25, in the history of the development line at a52ca365c6; the first pushed snapshot that holds it is v0.0.57: the commit that carries the fix of this entry (its message names the entry)
- 2026-10-25 01:16 +0300: seen again in v0.0.51-dev1: v0.0.51-dev1 image, FS-UAE 32 MB, same five loads: longest gaps 44-121 ms after the first load (319 ms), 0 late in every load; the first load printed 'music ran dry 1 times'.
- 2026-10-25 03:53 +0200: seen again in v0.0.51-dev2: dev2, FS-UAE 32 MB: first load of a session 310 ms, music ran dry 3 times (311 ms, 2 on the chamber run; dev1 319 ms, 1); later loads 39-129 ms, 0 late
- 2026-10-31: shipped: the v0.0.57 release, v0.0.57 (a6f1fdde62); the pushed v0.0.57 release is the tree of a6f1fdde62, which holds the fix commits a0e27aec42, f35218255c, 5ffd556d44, 646190fae2, 9ba12f9edf (git merge-base --is-ancestor): A pushed release holds the fix; it stays open until a check in play confirms it.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.51 (25 October 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 2 times; something has to be done](#persisting-reported-2-times-something-has-to-be-done)
- [Timeline](#timeline)
- [Status: 25 October 2026](#status-25-october-2026)
- [Symptom](#symptom)
- [Measured](#measured)
- [Where](#where)
- [Next](#next)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 25 October 2026

Open. Fixed in part on v0.0.51: the CHIM world's large reads (rooms, frames, models) now go in slices with the
music fed between them, as the other loads already did, and every load prints one "Loading audio" line. The
maintainer's listen on WinUAE through the opening (ship hull to deck, the census office) decides; it is pending.

## Symptom

The background music crackles while the game loads a place, most of all through the opening: from the ship's hull
to its deck and into the census office (the maintainer, from v0.0.29-rc1 on). The music never crackling through a
load is the project's golden standard.

## Measured

Every load prints `Loading audio: N mixer updates, longest gap X ms (mixes Y ms ahead), K late (...), music ran dry
D times`: the longest time the music went without being fed, whether any sound came late, and how often the mixer
had nothing left to play.

FS-UAE, 32 MB of Fast RAM, the same five loads (the default smoke's two maps and the scripted five-load run):

| Build | First load of the session | Later loads | Late |
| --- | --- | --- | --- |
| v0.0.50 engine (no slices), v0.0.50 image | Seyda Neen 216 ms | ship 39, census 55, Akulakhan's Chamber 218, Balmora 205 ms | 0 |
| v0.0.51 engine (slices), the same image | Seyda Neen 221 ms | ship 37, census 52, Akulakhan's Chamber 204, Balmora 46 ms | 0 |
| v0.0.51-dev1 | 319 ms, ran dry once (the intro movie, see below) | 44-121 ms | 0 |
| v0.0.51-dev2 | 310 ms, ran dry 3 times (the intro movie, see below) | 39-129 ms | 0 |
| v0.0.51 meter leaving the movie out, the dev2 image | 58 ms outside a 4,893 ms intro movie, ran dry 3 times | 43, 52, 115 (Akulakhan's Chamber), 49 ms | 0 |

**The first load's long "gap" was the intro movie.** The first load of a session is New Game: after the map loads,
the intro movie plays inside the same load. It pauses the music and the mixer plays the movie's own sound, but the
meter went on timing the paused music, so every first load showed 219-319 ms and the music "running dry". The line
now names the load step at both ends of the longest gap, prints the ticks inside a gap over 150 ms, and leaves the
movie's time out (the line says how much). Measured that way, no load starves the music for longer than 115 ms in
FS-UAE. Whether the movie's own sound crackles is a separate question for the listen. The 3 "ran dry" counts of the
first load outside the movie are not explained yet (most likely the music restarting after the movie).

## Where

The music mixer (engine/aga/src/snd_dma.c) during blocking loads: map loads, model and room reads
(chim/chim_world.c Chim_PackReadRaw, read in slices since v0.0.51), and the first load after the game starts.

## Next

The WinUAE listen through the opening (the intro movie's own sound included); the first load's dry counts after
the movie.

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
- [AUDIO-LOCAL-SOUND-CUTS-58](AUDIO-LOCAL-SOUND-CUTS-58.md): One blow's combat sounds cut each other: every local sound replaces the player's other sounds, so only the last of swish, armour struck and Health Damage is heard
- [AUDIO-LOGO-31](AUDIO-LOGO-31.md): Music crackles while the startup logo plays (WinUAE)
- [AUDIO-MAGIC-STOPS-SPEECH-54](AUDIO-MAGIC-STOPS-SPEECH-54.md): A magic sound played as entity -1 stopped every NPC voice mid-line: AW_SpeechStop(-1) matched all speakers
- [AUDIO-NEWGAME-30](AUDIO-NEWGAME-30.md): Music crackles when confirming New Game (WinUAE)
- [AUDIO-SFX-NAME-TABLE-FULL-58](AUDIO-SFX-NAME-TABLE-FULL-58.md): The mixer's sound name table (512 entries) is never emptied during a session: once 512 different sounds have played, every new voice line or effect stays silent
- [AUDIO-STOP-CHANNEL-RANGE-39](AUDIO-STOP-CHANNEL-RANGE-39.md): Stopping an entity sound skips half the dynamic mixer slots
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

Related bugs in other categories:

- [SEYDA-LOAD-HANG-30](SEYDA-LOAD-HANG-30.md): Rare freeze during a Seyda Neen region load

<!-- END GENERATED CATEGORY -->
