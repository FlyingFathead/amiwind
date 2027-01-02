# DBG-ENTITY-INSPECT-39: Requested click-to-pin raw entity and reference inspection

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 4 times; something has to be done

- Reported with v0.0.39-rc2 at 2026-10-13 (time not recorded): First target compile rejects missing AW_CharacterActive declaration. Candidate includes aw_character.h; fresh exact-source compile retry pending. Existing17 focused checks are not target acceptance.
- Reported with v0.0.39-rc2 at 2026-10-13 (time not recorded): Corrected target compile passes; native HUD pins background Ord201385 through the foreground actor because whole-model bounds include other poses. Visible identity selection remains open.
- Reported with v0.0.39-rc2 at 2026-10-13 (time not recorded): Current rendered frame-bounds source candidate passes one real C UBSan regression incl. death-envelope false pick, stale client/cache controls. Corrected target/native/package acceptance pending.
- Reported with v0.0.39-rc2 at 2026-10-13 (time not recorded): Latest source explicitly labels server runtime/position separate from rendered client selection. One actual C UBSan check passes differing-frame assertion; corrected target/native acceptance pending.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 17 October 2026, in v0.0.42 |
| Last checked | 13 October 2026, in v0.0.39-rc2, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.39-rc2 (40 releases); the last look: a sighting, 13 October 2026. |
| Filed | By the maintainer, on 14 October 2026, time not recorded, in v0.0.39 |
| Closed | Not closed |
| Where | Debug HUD and actor/scenery target identification |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 13 October 2026, in v0.0.39-rc1 |
| Reproduction | unknown |
| Duplicate of | no |
| Persists in | v0.0.39-rc1 (last seen) |
| Severity | medium: Maintainer-visible mechanics or diagnostic requirement; original parity and candidate native verification remain pending. |
| Family | Debug commands and remote control (`debug-commands`) |
| Feature | The Toolkit and the project's tools (`tooling`) |
| Playtest version | v0.0.39-rc1 |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM unknown, engine unknown, world format unknown |
| Unknown because | Maintainer named RC1; the exact running binary was not independently read back for this report. The mutable RC2 source candidate has not been compiled or packaged. |
| Platform or emulator | unknown (Emulator not restated for this specific observation.) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-13 | v0.0.39-rc1 | noticed | v0.0.39-rc1 | - | - | - | maintainer | - |
| 2026-10-13 | v0.0.39-rc2 | seen again | - | - | - | - | - | First target compile rejects missing AW_CharacterActive declaration. |
| 2026-10-13 | v0.0.39-rc2 | seen again | - | - | - | - | - | Corrected target compile passes; native HUD pins background Ord201385 through the foreground actor because whole-model bounds include other poses. |
| 2026-10-13 | v0.0.39-rc2 | seen again | - | - | - | - | - | Current rendered frame-bounds source candidate passes one real C UBSan regression incl. |
| 2026-10-13 | v0.0.39-rc2 | seen again | - | - | - | - | - | Latest source explicitly labels server runtime/position separate from rendered client selection. |
| 2026-10-14 | v0.0.39 | filed | - | - | - | - | the maintainer | - |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-13: reported in v0.0.39-rc1
- 2026-10-13: seen again in v0.0.39-rc2: First target compile rejects missing AW_CharacterActive declaration.
- 2026-10-13: seen again in v0.0.39-rc2: Corrected target compile passes; native HUD pins background Ord201385 through the foreground actor because whole-model bounds include other poses.
- 2026-10-13: seen again in v0.0.39-rc2: Current rendered frame-bounds source candidate passes one real C UBSan regression incl.
- 2026-10-13: seen again in v0.0.39-rc2: Latest source explicitly labels server runtime/position separate from rendered client selection.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.42-dev2 (17 October 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 4 times; something has to be done](#persisting-reported-4-times-something-has-to-be-done)
- [Timeline](#timeline)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Target compiler finding, 13 October 2026](#target-compiler-finding-13-october-2026)
- [Corrected compile and native selection limit, 13 October 2026](#corrected-compile-and-native-selection-limit-13-october-2026)
- [Current rendered frame-bounds source correction, 13 October 2026](#current-rendered-frame-bounds-source-correction-13-october-2026)
- [Explicit server metadata labels, 13 October 2026](#explicit-server-metadata-labels-13-october-2026)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Symptom

Requested during RC1 appearance investigation. Source candidate adds explicit dbg hud on/off click-to-pin entity/reference/model/position inspection; target compilation, candidate native checks and delivery remain pending. Ordinary overlay controls retain their previous combat behavior.

## Where

Debug HUD and actor/scenery target identification. Reported on 13 October 2026 during the RC1 inspection.

## How it happened

The normal target name alone cannot bind a visible foreground mesh to its original reference. The candidate reuses Quake traces, model/edict identity and existing HUD drawing. Bounds-selected objects must be labelled as bounds; world collision occludes selection. CHIM merged static geometry may have no individual source reference, which must be reported as unavailable.

## Why it was not caught

Earlier file, model-budget and scoped native checks did not exercise this exact
requirement. Source implementation and package/native acceptance are separate.

## Reproduction

Enable dbg hud on, click a target, and read the pinned raw entity ID, source NPC/object ID, reference, model and position. Turn it off and confirm attack works normally. Compare a foreground actor and an occluded background actor; test missing source IDs, merged static geometry, reloads and both camera views.

## Repair

Candidate inspection mode defaults off and is not saved. Only explicit dbg hud on enables click interception; clicks are consumed until it is disabled. Ctrl+H and dbg overlay remain overlay-only so ordinary coordinate display does not disable attacks. The ent one-shot command prints the current raw target. Pin copies identity strings and position rather than retaining live actor pointers; reset on every scene spawn, including the same map.

## Verification

Seventeen focused automated checks pass against an exact source snapshot, including an actual inspector C integration fixture for nearest actor identity, brush/world occlusion, client static selection and unavailable source fields, held-click consumption, off/release restoration, camera displacement, same-map reset, dead/menu/character gating and narrow-viewport bounds. General HUD, console and command-registry checks also pass. Target compilation, actual native inspection, package readback/delivery and maintainer acceptance remain pending. It supplies evidence for the Ordinator investigation; it does not itself repair actor appearance.

## Prevention

Exercise selection and attack interception independently of ordinary overlay toggles. Test on/off defaults, stable snapshots after actor removal, same-map reload clearing, world occlusion and honest unavailable reference fields.

## Target compiler finding, 13 October 2026

The first RC2 target compile at source858ad94 reports an implicit declaration of
AW_CharacterActive in aw_inspect.c. The focused host fixture did not make the
missing production header fail. The compiler-warning gate correctly refuses this
candidate; its earlier17 automated checks are not an Amiga compile pass.

The source correction includes the existing aw_character.h declaration header.
It changes no intended inspection or attack behavior. A fresh exact-source target
compile is required; no successful retry, native or packaged acceptance is claimed.
Keep the production compile warning gate strict and retain the failed receipt.

## Corrected compile and native selection limit, 13 October 2026

Corrected source4b968c2 passes the target compile gate. The separate native diagnostic uses the exact compiled engine, matching bootcheck and candidate debug catalogue in a fresh copy of RC1 assets. Standard dbg hud on and clicks print/pin raw identity; dbg hud off restores the ordinary mode. Both runs return to an observed AmigaDOS prompt, and post-exit engine, bootcheck and catalogue hashes match their staged inputs. This is a scoped hybrid diagnostic, not a complete RC2 package.

At the Hlaalu pose, the visible foreground unhelmeted elf is under the crosshair, but the bounds pick selects background Ordinator entity217, reference201385, model progs/a_305e68b87f69.mdl. This does not bind the foreground face to the selected actor. Source inspection and read-only payload measurements identify a concrete coarse-selection limit: model.c retains the quantization domain across every alias frame, and the inspector ray uses that domain. The Ordinator domain extends to localY-37.31 while its standing frame0 extends only to-2.44. With the recorded approximate camera ray and authored rotations, the broad domain is hit at8.18 units while all eight standing-frame boxes miss; Eloroth standing boxes are hit at14.47 units. Live Eloroth frame/yaw was not dumped, so those authored/facing rotation trials are diagnostics, not exact live-pose reconstruction. Current-frame bounds or finer geometry validation is needed before declaring visible target identification reliable.

The requested player pose115,97,-73 lies inside collision; disabling noclip was refused and movetype8 remained. The HUD reads heading32/pitch23 rather than the rounded requested31/24. This establishes neither ordinary collision nor exact original pose equivalence. The off-mode attack clip is retained; a post-release READY state alone does not prove a punch. Normal attack control and fully reliable selection remain separate acceptance gates.

## Current rendered frame-bounds source correction, 13 October 2026

The subsequent source candidate replaces the all-pose quantization-domain test
with the current rendered client-frame box, reusing R_AliasCheckBBox frame bounds
and R_AliasSetUpTransform pitch/scale conventions. Cache_Check permits resident
alias data only; absent cache entries are skipped without forced disk loading.
The client model and message time must match the current server actor before a
selection; its interpolated client origin/angles/frame drive the intersection.
Grouped MDL frames retain the renderer's group box, so selection remains bounds
based rather than exact triangle precision. Printed server runtime frame/position
can differ from the rendered pose during motion and must be read as runtime data.

One actual inspector C integration check passes with UBSAN against an immutable
source snapshot. It exercises the false death-envelope regression, actual client
frame/pose, stale-client refusal, resident-only cache access, alias pitch/scale,
and the earlier click/attack/scene-reset controls. This is source and focused
automated evidence. A fresh exact corrected-source target compile and native
Hlaalu foreground pick are pending; the earlier native false-pick receipt stays
historical and does not accept this correction. Noclip/pose, ordinary attack,
complete RC2 package and maintainer acceptance remain separate.

## Explicit server metadata labels, 13 October 2026

The latest source candidate labels server runtime frame and server local/global positions explicitly, while the intersection still uses the rendered client pose/frame. One actual C UBSan integration check passes a differing client-frame/server-frame assertion along with the prior selection/control cases, against an unchanged isolated source snapshot. This addresses metadata ambiguity in source only. Fresh corrected-selector target compilation, native foreground identification, complete RC2 package and maintainer acceptance remain pending; earlier source and native snapshots stay historical.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Debug commands and remote control (`debug-commands`). dbg commands, teleports, debug map loads and the remote console. See [families](README.md#families).

- [ACTOR-SCENE-FEET-OUT-OF-FRAME-52](ACTOR-SCENE-FEET-OUT-OF-FRAME-52.md): In a rendered actor scene the actors are cut off at the bottom of the frame from the first frame on; the camera needs to tilt down
- [AUTODIAL-NO-SERVICE-ROW-STEP-76](AUTODIAL-NO-SERVICE-ROW-STEP-76.md): The dialogue automation opens the Training page but has no step that picks one of its rows
- [AUTODIAL-STEP-COLON-SPLIT-BY-CONSOLE-74](AUTODIAL-STEP-COLON-SPLIT-BY-CONSOLE-74.md): dbg autodialogue refuses every guided step written as topic:NAME: the console splits the colon into a word of its own
- [AUTODIALOGUE-STEP-EQUALS-REFUSED-74](AUTODIALOGUE-STEP-EQUALS-REFUSED-74.md): dbg autodialogue with a guided step written TOPIC=INFO is refused as an unknown debug command
- [AW-20260928-14](AW-20260928-14.md): Master debug toggle omits coordinates
- [COMPANION-PICK-RMB-33](COMPANION-PICK-RMB-33.md): The right mouse button does not pick a companion: "MOUSE3 is unbound"
- [CONSOLE-CATALOGUE-MISSES-COMMANDS-72](CONSOLE-CATALOGUE-MISSES-COMMANDS-72.md): The console command catalogue, which feeds the in-game help and the console commands page, leaves out 46 of the engine's commands and 187 of its settings
- [CONSOLE-CENSUS-MISSES-FUNCTIONS-68](CONSOLE-CENSUS-MISSES-FUNCTIONS-68.md): The table of the original game's console commands leaves out 110 functions of the script language, most of which already work when typed
- [CONSOLE-COMMAND-SHADOWED-BY-CVAR-36](CONSOLE-COMMAND-SHADOWED-BY-CVAR-36.md): dbg combat and dbg animkit options never ran: their console commands share a name with a cvar, so Quake refused the command and the cvar answered
- [CONSOLE-EQUIP-SKIPS-ONPCEQUIP-66](CONSOLE-EQUIP-SKIPS-ONPCEQUIP-66.md): The original's console Equip on the player wears the item without its script's OnPCEquip: Wraithguard equipped with player->equip leaves wraithguardEquipped at 0
- [CONSOLE-GETPOS-SCRATCH-ORIGIN-66](CONSOLE-GETPOS-SCRATCH-ORIGIN-66.md): The console's GetPos on an actor answers a point near 0 instead of where the actor stands (dagoth_ur_2->getpos y read -0.43 while he stood at y 3700)
- [CONSOLE-LONG-FRAME-FLOOD-76](CONSOLE-LONG-FRAME-FLOOD-76.md): The console fills with two slow-frame lines per frame whenever every frame takes half a second or more
- [CONSOLE-SHOWVARS-SCRATCH-INSTANCE-66](CONSOLE-SHOWVARS-SCRATCH-INSTANCE-66.md): The console's ShowVars on a reference prints the console's own empty instance, not the reference's script (heart_akulakhan->sv: script 0, 0 locals)
- [CONSOLE-TP-ROOM-NAME-63](CONSOLE-TP-ROOM-NAME-63.md): The console teleport to a room map name stays in the current town instead of entering the room
- [DBG-AW-NEREVARINE-HANDS-EMPTY-72](DBG-AW-NEREVARINE-HANDS-EMPTY-72.md): The endgame debug start leaves Sunder and the tower shield in the pack: they are put on before the player's body has loaded again after the race change
- [DBG-CAM-ORBIT-FAR-TARGET-68](DBG-CAM-ORBIT-FAR-TARGET-68.md): The debug orbit camera refuses a placed model farther than a few hundred units away although it fills the crosshair: it looks for its centre only in the collision near the player
- [DBG-COMBAT-CALM-LEAVES-HOSTILE-MARK-68](DBG-COMBAT-CALM-LEAVES-HOSTILE-MARK-68.md): `dbg combat calm` ends the fights but leaves the actors marked as hostile, so they still refuse to talk
- [DBG-COMBAT-OFF-NO-DEBUG-MARK-77](DBG-COMBAT-OFF-NO-DEBUG-MARK-77.md): dbg combat off ends and stops every fight but leaves the save's debug-use mark clean
- [DBG-COMBAT-OFF-STOPS-PICK-PROBE-75](DBG-COMBAT-OFF-STOPS-PICK-PROBE-75.md): dbg combat off also stops the lockpick and the probe on the strike key, without saying so
- [DBG-CONTAINER-AIM-NO-SPOT-59](DBG-CONTAINER-AIM-NO-SPOT-59.md): aw_placed container aim finds no standing spot the room collision accepts in Arrille's Tradehouse
- [DBG-CONTAINER-AIM-OUT-OF-REACH-67](DBG-CONTAINER-AIM-OUT-OF-REACH-67.md): aw_placed container aim stands the player 40 units from the container, past the reach for a container on the floor, and aims above a small one
- [DBG-CONTAINER-AIM-STALE-ROW-75](DBG-CONTAINER-AIM-STALE-ROW-75.md): The debug container aim, outdoors in another cell, names another object as its target and leaves the view where the use key reaches a neighbouring crate
- [DBG-DBATTACK-ASLEEP-COUNT-67](DBG-DBATTACK-ASLEEP-COUNT-67.md): dbg dbattack reports no sleeping frame and a dead assassin when the attack wakes the player in the rest's first frame
- [DBG-DOOR-GO-AIM-CHIM-59](DBG-DOOR-GO-AIM-CHIM-59.md): aw_hinged_door go does not bring the door under the crosshair in a CHIM room
- [DBG-FIGHT-AIMS-FROM-FILM-CAMERA-79](DBG-FIGHT-AIMS-FROM-FILM-CAMERA-79.md): With the fight camera on, the automated fight does not strike, because it takes its aim from the camera's place
- [DBG-FIGHT-FISTS-WEAPON-CARRIED-76](DBG-FIGHT-FISTS-WEAPON-CARRIED-76.md): The automated fight swings bare fists while the character carries a weapon, so a rat on the road from Seyda Neen wins
- [DBG-GOTO-AVOIDS-DISABLED-ACTOR-75](DBG-GOTO-AVOIDS-DISABLED-ACTOR-75.md): dbg goto steps aside round a creature that a console Disable took out of the world
- [DBG-GOTO-CENSUS-PIER-DOOR-UNREACHED-75](DBG-GOTO-CENSUS-PIER-DOOR-UNREACHED-75.md): dbg goto walk path from the centre of Seyda Neen to the Census and Excise Office's pier-side door ends on the town's path grid short of it, and the straight walk from there stops against the building
- [DBG-GOTO-HINGED-DOOR-NAMED-MAP-74](DBG-GOTO-HINGED-DOOR-NAMED-MAP-74.md): dbg goto and dbg interact report a hinged door in a room that stops their walk as the map (a wall or a fixed shape), and their walk on the path grid stops at a shut or part-open door on its route
- [DBG-GOTO-SEYDA-GRID-LINK-SOUTH-75](DBG-GOTO-SEYDA-GRID-LINK-SOUTH-75.md): dbg goto walk path on Seyda Neen's path grid stops against a wall heading south toward the town's centre, on a link it crosses heading north
- [DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74](DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74.md): dbg interact measures a hinged door in a room by the square its room keeps round the hinge for every pose, so beside the doorway it neither walks in front of the door nor aims at it, and the use meets the wall
- [DBG-INTERACT-MOVED-ACTOR-HOME-PLACEMENT-75](DBG-INTERACT-MOVED-ACTOR-HOME-PLACEMENT-75.md): dbg interact and dbg goto look for a person moved by a script (PositionCell) at its first placement, in another room
- [DBG-INTERACT-NOTICE-READS-NOTHING-74](DBG-INTERACT-NOTICE-READS-NOTHING-74.md): The debug interact command reports nothing happened when a use shows only a notice
- [DBG-INTERACT-SEARCHES-BEFORE-USE-79](DBG-INTERACT-SEARCHES-BEFORE-USE-79.md): The console's interact command searches for a walk for 28 seconds although the door is already within reach
- [DBG-INTERACT-SECOND-SAME-EFFECT-NOT-NEW-75](DBG-INTERACT-SECOND-SAME-EFFECT-NOT-NEW-75.md): The automated player's check for new magic effects misses a second effect of the same kind: a second identical potion reads as having done nothing
- [DBG-NOCLIP-USE-PROMPT-HIDDEN-75](DBG-NOCLIP-USE-PROMPT-HIDDEN-75.md): With noclip on, the name and the use line of the aimed object are not shown, although the use key still opens it
- [DBG-NPCATTACK-STRAIGHT-LINE-APPROACH-78](DBG-NPCATTACK-STRAIGHT-LINE-APPROACH-78.md): The automated fight walks in a straight line to a distant target and gives up at the first wall it cannot step round
- [DBG-NPCLOOT-BODY-NOT-OPENED-76](DBG-NPCLOOT-BODY-NOT-OPENED-76.md): The automated loot stops after a minute beside a body it never opens, without saying why
- [DBG-PLACED-LOOK-VIEW-NOT-TURNED-61](DBG-PLACED-LOOK-VIEW-NOT-TURNED-61.md): The test commands aw_placed look and aw_view set the view angles but the view does not turn
- [DBG-QUOTED-ID-REFUSED-62](DBG-QUOTED-ID-REFUSED-62.md): A debug command with a quoted record ID holding a space is refused as an unknown debug command (dbg npcs talk "agronian guy")
- [DBG-SCREEN-NO-DEATH-BOX-74](DBG-SCREEN-NO-DEATH-BOX-74.md): The debug screen report does not list the death box: while it asks whether to load the most recent save, the report says the game is in play
- [DBG-SCREENSHOT-READING-PALETTE-76](DBG-SCREENSHOT-READING-PALETTE-76.md): A debug screenshot of a book, scroll or journal page shows the paper as coloured speckle, while the screen itself shows it correctly
- [DBG-SETTING-WORD-SILENT-70](DBG-SETTING-WORD-SILENT-70.md): dbg atmos status printed nothing and turned the falling weather and the smoke off on an image whose debug command list had no atmos status entry: the word reached the setting aw_atmos and was read as 0
- [DBG-SPAWN-CELL-ZERO-67](DBG-SPAWN-CELL-ZERO-67.md): An actor placed by the debug spawn command is booked in cell 0,0 instead of the player's cell: the focus names it under the crosshair, but nothing is drawn there
- [DBG-SPAWN-ROOM-RESIDENTS-NOT-FOUND-74](DBG-SPAWN-ROOM-RESIDENTS-NOT-FOUND-74.md): The debug spawn command cannot find people who live only in a room and reports that they have no model
- [DBG-SPAWN-SLOT-REUSE-KEEPS-HEALTH-74](DBG-SPAWN-SLOT-REUSE-KEEPS-HEALTH-74.md): After 256 debug spawns, a reused spawn slot brings back the earlier creature's health: the stats gym's sparring partner arrives already worn out
- [DBG-TOGGLE-WORDS-31](DBG-TOGGLE-WORDS-31.md): dbg on/off words turned settings off
- [DBG-TP-BEING-RESIDENT-NOT-FOUND-69](DBG-TP-BEING-RESIDENT-NOT-FOUND-69.md): A teleport to Vivec by name lands at his spot instead of beside him: the engine does not find him as a being in the loaded room
- [DBG-TP-BEINGS-66](DBG-TP-BEINGS-66.md): Requested: the dbg tp list chooses All, Exteriors, Interiors or Beings and reaches any person or creature by name
- [DBG-TP-DOOR-REACH-MISMATCH-74](DBG-TP-DOOR-REACH-MISMATCH-74.md): The debug teleport to a hinged door in Andrano Ancestral Tomb measures it 16 units from the eye, then the automated use of that door finds it 49 units away and out of reach
- [DBG-TP-DOORLIST-NO-ARRIVAL-LINE-63](DBG-TP-DOORLIST-NO-ARRIVAL-LINE-63.md): dbg tp into a room reached through a door list prints no arrival line
- [DBG-TP-DURING-LOAD-66](DBG-TP-DURING-LOAD-66.md): A dbg tp typed while a load is still running is lost: a town name does nothing, a place says no map holds the point, a room prints its name and stays
- [DBG-TP-ID-NO-FLOOR-STAIRS-73](DBG-TP-ID-NO-FLOOR-STAIRS-73.md): The person teleport finds no floor beside a person standing on stairs by the Balmora canal and leaves the player far away
- [DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74](DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74.md): The debug teleport to an item can stand the player where the use key's line to it is blocked: under the table its book lies on, or behind an urn in front of a scroll
- [DBG-TP-NO-FLOOR-FALLBACK-63](DBG-TP-NO-FLOOR-FALLBACK-63.md): dbg tp to a spot with no floor under it falls back to the frame centre
- [DBG-TP-OPENING-WRONG-REASON-79](DBG-TP-OPENING-WRONG-REASON-79.md): dbg tp with coordinates during the opening says that no map holds the point, after a long wait
- [DBG-TP-ROOM-NAME-COMMA-67](DBG-TP-ROOM-NAME-COMMA-67.md): dbg tp with a room name as the place list shows it, a comma in it, is refused as an unknown debug command
- [DBG-TP-SAME-MAP-54](DBG-TP-SAME-MAP-54.md): dbg tp X Y finds no map for a point on a MiniWind CHIM frame
- [DBG-TP-TOWN-STARTS-NEW-GAME-72](DBG-TP-TOWN-STARTS-NEW-GAME-72.md): In a session started without a character, a debug teleport to a town creates the quick character and starts a new game: the clock goes back to 09:00 and the day/night cycle setting is lost, while a teleport to a named place keeps the game as it is
- [DBG-TP-WHILE-DEAD-NO-MAP-71](DBG-TP-WHILE-DEAD-NO-MAP-71.md): A debug teleport typed while the player is dead is refused with a message that no map holds the place, for places the image holds
- [DBG-VER-BUILD-LINE-NEVER-WRITTEN-78](DBG-VER-BUILD-LINE-NEVER-WRITTEN-78.md): dbg ver always says the build's commit and date are not recorded, because no build step writes them into the image
- [DBGSCRIPT-LINE-LOST-AFTER-INSTANT-WAIT-75](DBGSCRIPT-LINE-LOST-AFTER-INSTANT-WAIT-75.md): A debug script at the watchable pace timed out waiting for a result line that had already been printed
- [DBGSCRIPT-LINE-UNSEEN-SILENT-74](DBGSCRIPT-LINE-UNSEEN-SILENT-74.md): A debug script run with the console silent never sees a console line its waits and checks name
- [DBGSCRIPT-PART-CUTS-COMMAND-FROM-WAIT-77](DBGSCRIPT-PART-CUTS-COMMAND-FROM-WAIT-77.md): A script of more than 64 steps can stop on a wait that times out, when its part of 64 steps ends right after a console command and the wait for that command's reply begins the next part
- [DBGSCRIPT-WAITFOR-LINE-LOST-IN-HANDLER-75](DBGSCRIPT-WAITFOR-LINE-LOST-IN-HANDLER-75.md): A script's wait for a console line misses the line when it is printed while an event handler runs
- [DBGSCRIPT-WAITFOR-LINE-LOST-IN-LOAD-74](DBGSCRIPT-WAITFOR-LINE-LOST-IN-LOAD-74.md): A debug script's wait for a console line misses the reply of a command that loads a place
- [DEBUG-ALIASES-29](DEBUG-ALIASES-29.md): Discoverable video-player aliases and disk-backed help
- [DEBUG-CAMERA-END-RESTORES-BODY-PITCH-75](DEBUG-CAMERA-END-RESTORES-BODY-PITCH-75.md): After a debug camera orbit, pan or face track ends, the player's view can come back tilted the other way when the player was looking up or down
- [DEBUG-GOD-LOCKED-DOORS-51](DEBUG-GOD-LOCKED-DOORS-51.md): Requested: in god mode a locked door opens, with a framed notice God mode used to enter a locked door
- [DEBUG-KILL-DEATH-LATE-TO-RECORD-73](DEBUG-KILL-DEATH-LATE-TO-RECORD-73.md): The debug kill of someone not fighting leaves their death unrecorded for scripts until a script reads that actor
- [DEBUG-POSE-AFTER-RELOAD-52](DEBUG-POSE-AFTER-RELOAD-52.md): After a map reload a scripted check cannot return to the same view: aw_view does not take and dbg tp seyda lands on a different spot each time
- [DEBUG-SCREEN-REPORT-CHOICE-NUMBER-DOC-75](DEBUG-SCREEN-REPORT-CHOICE-NUMBER-DOC-75.md): The screen report's page says a Choice row's target number is the dialogue's own Choice number, while the engine numbers the rows by their place on the page
- [DEBUG-TP-CHIM-33](DEBUG-TP-CHIM-33.md): dbg tp to original coordinates fails in a CHIM town on a pure-CHIM disk, and its help offers towns the disk does not have
- [DEBUG-TP-CHIMTOWNS-33](DEBUG-TP-CHIMTOWNS-33.md): After chim_towns 0, dbg tp from a CHIM town reloads that town on legacy maps at the current position
- [DEBUG-TP-MINIWIND-36](DEBUG-TP-MINIWIND-36.md): dbg tp X Y does nothing in a MiniWind build: the coordinate teleport needs the open-world region table, which a MiniWind image leaves out
- [DEBUG-TP-SHIP-FREEZE-32](DEBUG-TP-SHIP-FREEZE-32.md): The game froze once on dbg tp balmora issued 6 s after dbg tp prisonship
- [DEBUG-TP-TOWN-NAMES-32](DEBUG-TP-TOWN-NAMES-32.md): dbg tp help omits new towns and has no short town names
- [DEBUG-VIEW-PITCH-DRIFT-54](DEBUG-VIEW-PITCH-DRIFT-54.md): aw_view alone lets the pitch drift, and the greeting camera takes the view during scripted sessions
- [DEV2-REGION-LOAD-CRASH-57](DEV2-REGION-LOAD-CRASH-57.md): v0.0.57-dev1 dev2 image crashes with NUM_FOR_EDICT: bad pointer when a teleport loads another region (dev1 did not)
- [EDITOR-DISK-SWAP-WRONG-DISK-77](EDITOR-DISK-SWAP-WRONG-DISK-77.md): Script editor save and log export to floppy can overwrite or remove another disk's recovery files when the disk is changed mid-save
- [ENGINE-UNLINK-STUB-35](ENGINE-UNLINK-STUB-35.md): unlink was a stub that deleted nothing, so -condebug appended to the previous console log
- [FIGHT-HOLDS-BLOW-FOR-AUTO-BLOCK-79](FIGHT-HOLDS-BLOW-FOR-AUTO-BLOCK-79.md): The automated fight waits behind its shield although the block is automatic
- [FIGHT-SPARES-BYSTANDER-BEHIND-FOE-79](FIGHT-SPARES-BYSTANDER-BEHIND-FOE-79.md): The automated fight holds back its blow for a bystander who stands behind the enemy
- [FIGHT-WAITS-BLOCK-WITH-FISTS-79](FIGHT-WAITS-BLOCK-WITH-FISTS-79.md): With manual blocking on, the automated fighter with bare hands and a shield can wait for a block that never comes
- [FIGHT-WALKS-AT-ARCHER-79](FIGHT-WALKS-AT-ARCHER-79.md): The automated fight walks at an archer and is shot before it comes within reach
- [FIGHTALL-ALLY-IN-LINE-STALL-74](FIGHTALL-ALLY-IN-LINE-STALL-74.md): The automatic fight command stalls when an ally stands in its line
- [FIGHTALL-CORPSE-HOLDS-CROSSHAIR-74](FIGHTALL-CORPSE-HOLDS-CROSSHAIR-74.md): The automatic fight command never swings while a dead body lies in its crosshair in front of its target
- [FIGHTALL-GIVES-UP-WHILE-KNOCKED-DOWN-75](FIGHTALL-GIVES-UP-WHILE-KNOCKED-DOWN-75.md): The automatic fight command gives up an enemy whenever the player is knocked down
- [FIGHTALL-SWINGS-THROUGH-ALLY-74](FIGHTALL-SWINGS-THROUGH-ALLY-74.md): The automatic fight command strikes an ally standing in front of its target
- [GAME-RECORDER-FIGHT-SEED-61](GAME-RECORDER-FIGHT-SEED-61.md): A recording made while an NPC fights the player does not replay the same: the fight takes a seed of its own on the replay's load
- [GAME-RECORDER-HOTKEY-DIALOGUE-61](GAME-RECORDER-HOTKEY-DIALOGUE-61.md): While a recording runs, Ctrl+R does not stop it when the dialogue window is open: the key goes into the dialogue search field
- [GAME-RECORDER-MISSING-61](GAME-RECORDER-MISSING-61.md): Requested: a gameplay recorder that records a play session and plays it back in another game instance
- [GAME-RECORDER-WORLD-CLOCK-73](GAME-RECORDER-WORLD-CLOCK-73.md): Recorder playback times the actors' animation by the wall clock instead of the recorded frames
- [GODMODE-LOST-ON-MAP-CHANGE-64](GODMODE-LOST-ON-MAP-CHANGE-64.md): God mode switched on before a teleport, a door or a load is off again after the map change
- [GOTO-AVOIDANCE-ONE-SIDE-ONLY-75](GOTO-AVOIDANCE-ONE-SIDE-ONLY-75.md): The automated walk gives up at a roped fence post after one try at going round, and stalls on a steep slope before it, on the road from Seyda Neen
- [GOTO-BACKOUT-ZERO-REPORTS-WALKED-77](GOTO-BACKOUT-ZERO-REPORTS-WALKED-77.md): The route walk's back-out out of a pocket reports its trail as walked after moving zero units
- [GOTO-BORDER-MOVE-UNMEASURED-77](GOTO-BORDER-MOVE-UNMEASURED-77.md): After a map border crossing the route walk sometimes fails as if the player had been teleported, because the distance moved in the handoff was not measured
- [GOTO-FLY-NO-ROUTE-MINISTRY-ASCENT-75](GOTO-FLY-NO-ROUTE-MINISTRY-ASCENT-75.md): The automated flight to the Ministry of Truth's top entrance finds no open route from the Temple canton after the Levitation potion is drunk
- [GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75](GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75.md): The automated run to a target in cells without a path grid goes straight over a rocky hillside and gets stuck between two rocks, and a script has no way to send it along the road
- [GOTO-LOCAL-SEARCH-PROBE-CAP-77](GOTO-LOCAL-SEARCH-PROBE-CAP-77.md): The automated walk stops as blocked when its local search runs out of probes, even next to the target point
- [GOTO-PARTIAL-WAY-BEATS-GRID-79](GOTO-PARTIAL-WAY-BEATS-GRID-79.md): The automated walk leaves a complete path grid route for a partly searched way and ends in Balmora's canal
- [GOTO-POINT-COUNTED-WHILE-BLOCKED-75](GOTO-POINT-COUNTED-WHILE-BLOCKED-75.md): The automated walk can count a route point as reached after a one-second stall within its reach, even when the player is blocked below it in the water
- [GOTO-POINT-LABEL-EMPTY-77](GOTO-POINT-LABEL-EMPTY-77.md): A plain dbg goto point walk prints an empty label in its start and done lines
- [GOTO-TARGET-OLD-MAP-FRAME-77](GOTO-TARGET-OLD-MAP-FRAME-77.md): After a map border crossing, the route walk aims at its next point in the previous map's local coordinates, so a near point reads as thousands of units away and the walk fails
- [GOTO-WAYPOINT-BELOW-NO-DROP-77](GOTO-WAYPOINT-BELOW-NO-DROP-77.md): The automated walk gives up above a route point that lies below a ledge or steep bank, because it takes drops only after it has stood level with the point
- [GRID-POINT-IN-SLOPE-NOT-COUNTED-78](GRID-POINT-IN-SLOPE-NOT-COUNTED-78.md): The automated walk stops on a stair whose path point lies inside the slope
- [GYM-PICK-COPY-SWITCH-UNCHECKED-74](GYM-PICK-COPY-SWITCH-UNCHECKED-74.md): In the stats gym's lock workout, the pick try after a probe turn or a broken pick uses a different copy that is already partly used, so the reference check cannot confirm one use spent per try
- [GYM-RING-AIM-CENTRE-MASS-74](GYM-RING-AIM-CENTRE-MASS-74.md): The stats gym's ring leaves the view level instead of aiming at the partner, so a small creature below the view is not under the crosshair
- [GYM-RING-DEAD-PARTNER-74](GYM-RING-DEAD-PARTNER-74.md): The stats gym's next station does not start when the station before ended on its count with a kill
- [GYM-RING-STRIKE-ENDS-AT-FIRST-KILL-74](GYM-RING-STRIKE-ENDS-AT-FIRST-KILL-74.md): The stats gym's strike ring ends at the first kill when one blow kills the partner, so the count of blows is never reached
- [GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74](GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74.md): The stats gym's strike ring lands no blow while the inspect HUD is on: each press of the attack button is taken as a pin
- [GYM-SEED-NOT-COMBAT-DICE-74](GYM-SEED-NOT-COMBAT-DICE-74.md): The stats gym's seed command does not fix the combat dice, so a seeded gym run does not repeat its fights
- [GYM-SHOOT-LINE-END-EXTRA-SHOT-74](GYM-SHOOT-LINE-END-EXTRA-SHOT-74.md): When the gym's shooting line ends, one more shot is released with no draw and is not counted
- [GYM-SHOOT-PARTNER-RESET-SHOTS-STOP-SHORT-74](GYM-SHOOT-PARTNER-RESET-SHOTS-STOP-SHORT-74.md): After the shooting line's partner dies and the gym brings a new one, the next three shots stop short of it and the line ends after one shot
- [GYM-SHOOT-RANGED-WEAPON-UNSEEN-74](GYM-SHOOT-RANGED-WEAPON-UNSEEN-74.md): dbg gym shoot refuses every bow, crossbow and thrown weapon: the station reads a weapon sheet that holds melee weapons only
- [HORS-FROM-MENU-58](HORS-FROM-MENU-58.md): dbg aw hors cannot be started from the main menu
- [HORS-FROM-MENU-REGRESSED-68](HORS-FROM-MENU-REGRESSED-68.md): From the main menu, dbg aw hors 0 stops on a loading screen and returns to the main menu
- [HORS-IN-PLAY-NO-NEW-GAME-RESET-67](HORS-IN-PLAY-NO-NEW-GAME-RESET-67.md): dbg aw hors 0 started during play keeps the game before's script state: revealed map places, the explored map, the scripts' instances
- [HORS-SUPER-OVER-ENCUMBERED-78](HORS-SUPER-OVER-ENCUMBERED-78.md): The super test character preset loads over its carry limit and cannot walk
- [HUD-GLOBAL-NO-REGIONS-33](HUD-GLOBAL-NO-REGIONS-33.md): The debug HUD said "GLOBAL XYZ: unavailable" on a CHIM town on a disk without the world directory (MiniWind)
- [INSPECT-ACTOR-HEALTH-ZERO-67](INSPECT-ACTOR-HEALTH-ZERO-67.md): The inspect line shows health 0.0 for every living actor: it printed the engine's own health field, which holds the player's health only
- [INSPECT-CHIM-PLACEMENT-UNNAMED-42](INSPECT-CHIM-PLACEMENT-UNNAMED-42.md): Inspect pin on a placed mesh in a CHIM frame reports only worldspawn, no mesh or reference
- [INSPECT-NO-RIGHT-CLICK-EXIT-42](INSPECT-NO-RIGHT-CLICK-EXIT-42.md): Inspect mode cannot be left with the mouse: only the console command dbg hud off
- [INSPECT-OVER-VIEWPORT-42](INSPECT-OVER-VIEWPORT-42.md): Inspect mode (dbg hud) draws its hint and pinned panel on black boxes over the 3D view
- [INSPECT-PIN-LOAD-DOOR-51](INSPECT-PIN-LOAD-DOOR-51.md): The inspect pin at an exterior load door names the building shell around it, not the door: the drawn door looks absent
- [INTERACT-AIMS-UNMEASURED-PLACED-POINT-74](INTERACT-AIMS-UNMEASURED-PLACED-POINT-74.md): The debug teleport and interact commands aim at a standing stone's or a signpost's placement point instead of its shape, and the use misses
- [INTERACT-DOOR-WINDOW-LONG-FRAME-74](INTERACT-DOOR-WINDOW-LONG-FRAME-74.md): A door use is reported as failed when its frame is long
- [INTERACT-ROUTE-WALKS-ONTO-LOW-TARGET-74](INTERACT-ROUTE-WALKS-ONTO-LOW-TARGET-74.md): The debug interact route walks onto a low target and looks straight down, so the use key picks something else
- [INTERACT-SAME-MAP-DOOR-NOTHING-HAPPENED-75](INTERACT-SAME-MAP-DOOR-NOTHING-HAPPENED-75.md): dbg interact reports a load door into its own room as nothing happened after the load
- [INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75](INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75.md): The automated walk stops within reach of a barrel or a door with a wall in the line and never presses the use key from there
- [INTERACT-WALK-BLOCKED-BY-WANDERER-75](INTERACT-WALK-BLOCKED-BY-WANDERER-75.md): The walk to a door stops for good behind a person who wanders on the path grid's link, both sides shut
- [MACRO-DEATH-CHECK-BEFORE-BOX-76](MACRO-DEATH-CHECK-BEFORE-BOX-76.md): The main quest run's death check reads the screen one second after the death, before the load-the-last-save box appears
- [MACRO-LIBRARY-REFUSES-MOUSE-RECORDING-78](MACRO-LIBRARY-REFUSES-MOUSE-RECORDING-78.md): The macro library refuses a recorded macro that holds a mouse move: its check and its import report the recording's frames as damaged
- [MACRO-PLACE-EXTERIOR-LOCAL-Z-75](MACRO-PLACE-EXTERIOR-LOCAL-Z-75.md): Some outdoor place rows of the test macros give a wrong town-map position, its height left at the world value
- [MACRO-ROAD-POINT-UNDER-LAND-GHOSTGATE-76](MACRO-ROAD-POINT-UNDER-LAND-GHOSTGATE-76.md): A road point north of Ghostgate in three main quest macros lies under the land, so the automated walk never counts it reached
- [MACRO-ROAD-POINTS-STEEP-GROUND-79](MACRO-ROAD-POINTS-STEEP-GROUND-79.md): Automated quest walks aim at road points on slopes too steep to stand on
- [MAP-SERVED-ROCKS-AS-FLORA-77](MAP-SERVED-ROCKS-AS-FLORA-77.md): The Toolkit's Map drew rocks and other objects as plants in its flora layer, on Red Mountain among others
- [MAP-TELEPORT-28](MAP-TELEPORT-28.md): F10 map teleport intermittently fails
- [MENU-TITLE-AFTER-CONSOLE-START-68](MENU-TITLE-AFTER-CONSOLE-START-68.md): After a game is started from the main menu by a console command (dbg aw hors, a typed map), Escape in play opens the title main menu over the running game, and Escape does not close it
- [MINIWIND-CITY-COORD-TP-36](MINIWIND-CITY-COORD-TP-36.md): dbg tp X Y Z does not work inside the whole-city Vivec MiniWind: Coordinate teleport unavailable (no map on this disk holds that point)
- [MSQ-CAIUS-PROGRESSION-REGRESSED-77](MSQ-CAIUS-PROGRESSION-REGRESSED-77.md): The automated main quest playthrough stopped reaching Caius Cosades in v0.0.76: earlier versions got there with declared teleports, while the newer walk failed at a road point on the way
- [MSQ-WAYPOINT-SEGMENT-AUTO-FIGHT-UNDECLARED-77](MSQ-WAYPOINT-SEGMENT-AUTO-FIGHT-UNDECLARED-77.md): The main quest's waypoint walking step started an automatic fight on a retry without counting it as outside help
- [MWSCRIPT-MOVE-WAITS-FOR-CONSOLE-67](MWSCRIPT-MOVE-WAITS-FOR-CONSOLE-67.md): A script that moves the player to another place runs only after the console is closed
- [NEWGAME-EMPTIES-MARK-AIDS-ON-77](NEWGAME-EMPTIES-MARK-AIDS-ON-77.md): Starting a new game while a debug aid such as dbg doorlocks off is still on gives the new game a clean debug-use mark
- [NPC-GROUND-AUDIT-ALL-REVIEW-72](NPC-GROUND-AUDIT-ALL-REVIEW-72.md): The ground audit of the people in an area counts nearly all of them as needing review and keeps its rows where a test session cannot read them
- [NPCGALLERY-TURN-FRAMING-70](NPCGALLERY-TURN-FRAMING-70.md): The model gallery's 360 turn does not keep the whole model in frame: a cliff racer's raised wing leaves the top of the picture
- [NPCGALLERY-TURNTABLE-STILL-HUD-HIDDEN-70](NPCGALLERY-TURNTABLE-STILL-HUD-HIDDEN-70.md): The model gallery's turntable (T) stands still while the HUD is hidden or photo mode is on
- [QUEST-VERDICT-MERCHANT-ID-AS-NAME-75](QUEST-VERDICT-MERCHANT-ID-AS-NAME-75.md): The main quest checker fails a good purchase from Miun-Gei: it compares the name the Barter page prints with the merchant's record id, miun_gei
- [QUEST-VERDICT-POTIONS-ASSUME-EMPTY-75](QUEST-VERDICT-POTIONS-ASSUME-EMPTY-75.md): The main quest checker's potions stage expects the Levitation count to end at exactly two, so a player who already carried some fails it falsely, and the verdict then hides the real failure later in the run
- [READ-COMMAND-MARKS-SAVE-79](READ-COMMAND-MARKS-SAVE-79.md): The console command ShowVars marks a saved game as changed by debugging, although it only reads
- [RECORDER-CTRL-R-TOGGLES-SNEAK-77](RECORDER-CTRL-R-TOGGLES-SNEAK-77.md): Ctrl+R for the recorder also toggles sneak, so the player ends up crouching after a recording
- [RECORDER-MACRO-NAME-SLASH-REFUSED-74](RECORDER-MACRO-NAME-SLASH-REFUSED-74.md): Every recorder command that names a recorded macro (type/name) is answered as an unknown debug command, so a recorded macro fails at its first step and the documented repeat and macro commands cannot be typed
- [RECORDER-PLAYBACK-SAVE-NO-FOLDER-61](RECORDER-PLAYBACK-SAVE-NO-FOLDER-61.md): A save after playing back a recording made on another machine is not written and nothing says so
- [REMOTE-CONSOLE-APPEND-31](REMOTE-CONSOLE-APPEND-31.md): Remote console log keeps only the last message
- [REMOTE-CONSOLE-LOG-COST-32](REMOTE-CONSOLE-LOG-COST-32.md): With the remote console on, every console line costs about 7-18 ms in FS-UAE
- [REMOTE-STATE-WIDTH-31](REMOTE-STATE-WIDTH-31.md): Remote state file printed 51.*ld for fractional fields
- [ROUTE-POINT-REACH-CUTS-CORNER-74](ROUTE-POINT-REACH-CUTS-CORNER-74.md): The test walk along a room's path grid counts a grid point reached from short of it and walks straight on into the furniture the grid goes round
- [ROUTE-POINT-UNSTANDABLE-77](ROUTE-POINT-UNSTANDABLE-77.md): A route point on a slope too steep to stand on, or inside a rock, is not marked by the Map's route check, and the route walk fails there
- [ROUTE-WALK-BRIDGE-STRAIGHT-77](ROUTE-WALK-BRIDGE-STRAIGHT-77.md): A route walk leaves a bridge deck and goes round below the bridge instead of crossing it
- [ROUTE-WALK-CAMERA-SNAPS-77](ROUTE-WALK-CAMERA-SNAPS-77.md): Automated route walks turn the camera hard and suddenly at waypoints, making the walk hard to watch
- [ROUTE-WALK-NO-WATER-LEG-77](ROUTE-WALK-NO-WATER-LEG-77.md): A route walk stops at the shore when the next route point lies on the water, because the walk's local route has no way across water
- [ROUTE-WALK-START-UNDER-DECK-77](ROUTE-WALK-START-UNDER-DECK-77.md): A route walk that starts on a raised deck places the player on the ground under it, because the saved point holds the ground's height
- [ROUTE-WALK-STRIDER-STAIRS-77](ROUTE-WALK-STRIDER-STAIRS-77.md): A route walk cannot walk down the stairs of the Balmora silt strider port: the walk's local route finds no way down within its search
- [SERIAL-CONSOLE-ROUNDTRIP-SLOW-78](SERIAL-CONSOLE-ROUNDTRIP-SLOW-78.md): The local serial terminal takes about 0.6 s from a typed command to its output, because the game side handles one serial step per frame
- [SESSION-FAST-MB-NOT-POWER-OF-TWO-74](SESSION-FAST-MB-NOT-POWER-OF-TWO-74.md): A session with 48 MB of Fast RAM cannot boot
- [SESSION-PLAYER-ATTACK-CONSOLE-71](SESSION-PLAYER-ATTACK-CONSOLE-71.md): A scripted test session cannot make the player attack: the attack command typed into the console starts no swing
- [SESSION-SCRIPT-STALE-RESULT-79](SESSION-SCRIPT-STALE-RESULT-79.md): A test session credits a script's second run with the first run's result
- [SHIP-GUARD-FOLLOW-STOPS-BELOW-78](SHIP-GUARD-FOLLOW-STOPS-BELOW-78.md): The scripted walk through the opening can stop below the ship's stairs while the guard waits at the top
- [SMITE-ARMED-AFTER-LOAD-77](SMITE-ARMED-AFTER-LOAD-77.md): Loading a save while the debug kill aid is switched on could let a clean save gain aided kills without the debug-use mark
- [SWEEP-GNISIS-LOAD-STALL-57](SWEEP-GNISIS-LOAD-STALL-57.md): Settlement sweep: the teleport to Gnisis shows no game-clock progress for 20 s (hang or a load over 20 s)
- [SWEEP-SLOW-ARRIVALS-57](SWEEP-SLOW-ARRIVALS-57.md): Settlement sweep: 13 of 82 places run above 50 ms a frame just after arrival at 32 MB Fast
- [TELEPORT-XY-006](TELEPORT-XY-006.md): No dbg tp X Y; map teleport could land underwater
- [TP-ARRIVAL-ABOVE-DOOR-57](TP-ARRIVAL-ABOVE-DOOR-57.md): Settlement sweep: Bal Isra lands about 250 units above its door arrival (on top of the ruin?)
- [TP-ARRIVAL-BELOW-DOOR-57](TP-ARRIVAL-BELOW-DOOR-57.md): Settlement sweep: Vivec, Temple and Uvirith s Grave land 160 to 290 units below their door arrivals
- [TP-MENU-LABEL-CUT-63](TP-MENU-LABEL-CUT-63.md): The dbg tp list box is narrower than the longest room names, so their (interior) mark can be cut off
- [TP-PICKER-OPEN-FRAME-COST-57](TP-PICKER-OPEN-FRAME-COST-57.md): The dbg tp list box redraws the whole paused world every frame: 100 ms a frame open against 16 ms closed
- [TP-PLACES-NO-DOOR-SEA-57](TP-PLACES-NO-DOOR-SEA-57.md): Settlement list: Fields of Kummu arrives in the water (a place without a door used its cell middle)
- [USE-KEY-DEAD-IN-NOCLIP-68](USE-KEY-DEAD-IN-NOCLIP-68.md): With collision off (noclip), the use key does nothing on scripted objects such as levers and cranks; the original lets the player use them
- [WALK-FALLS-OFF-RAMP-EDGE-78](WALK-FALLS-OFF-RAMP-EDGE-78.md): The automated walk can leave the open edge of a ramp and fall
- [WALK-LEAVES-DECK-FOR-GROUND-BELOW-79](WALK-LEAVES-DECK-FOR-GROUND-BELOW-79.md): An automated walk leaves a raised deck for the ground under it and cannot get back up
- [WALK-NEVER-ENDS-ON-STEEP-FACE-79](WALK-NEVER-ENDS-ON-STEEP-FACE-79.md): An automated walk at the foot of a steep rock never ends: each slide off the ground starts its stall count anew
- [WALK-ROUTE-FRAME-LOOKUP-NEAREST-25-75](WALK-ROUTE-FRAME-LOOKUP-NEAREST-25-75.md): The offline walk planner stops on cells west of Vivec, saying no frame of the build holds them, while the build does hold them
- [WALK-ROUTE-LONG-PLAN-NO-ANSWER-75](WALK-ROUTE-LONG-PLAN-NO-ANSWER-75.md): The offline walk planner, asked for one 47,600-unit stretch over Red Mountain from Ghostgate to Citadel Vemynal, was still searching after 22 minutes with nothing printed, and was stopped
- [WALK-ROUTE-RAMP-END-STEP-78](WALK-ROUTE-RAMP-END-STEP-78.md): The offline walk planner goes round a bridge whose ramp ends a step above the road, although it can be walked
- [WAYPOINT-POINT-ON-WATER-LINE-NO-SWIM-79](WAYPOINT-POINT-ON-WATER-LINE-NO-SWIM-79.md): A waypoint walk does not plan a swim to a point that lies exactly on the water's surface, so it can stop while the player wades in
- [WAYPOINT-REVERSE-NOT-RESUMED-79](WAYPOINT-REVERSE-NOT-RESUMED-79.md): A waypoint file walked in reverse by a macro starts over from the file's first point after a stop, instead of going on from where it stopped

Related bugs in other categories:

- [NPC-ORDINATOR-APPEARANCE-39](NPC-ORDINATOR-APPEARANCE-39.md): Vivec Hlaalu Ordinator has an unhelmeted Fargoth-like appearance

<!-- END GENERATED CATEGORY -->
