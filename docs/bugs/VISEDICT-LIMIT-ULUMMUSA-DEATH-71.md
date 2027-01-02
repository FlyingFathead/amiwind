# VISEDICT-LIMIT-ULUMMUSA-DEATH-71: After the player's death in the Ulummusa mine the list of visible objects filled up (1112 entries) and some objects were not drawn

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 12 times; something has to be done

- Reported with v0.0.71-dev4 at 2026-12-01 17:08 +0200: Seen again right after a death in Mournhold's Royal Palace reception area: the list filled up the moment the player died, as in the Ulummusa mine.
- Reported with v0.0.72-dev4 at 2026-12-05 04:51 +0200: Seen again in Seyda Neen: the visible entity limit was reached right after a body's loot window opened, twice at the same spot.
- Reported with v0.0.72-dev7 at 2026-12-07 15:14 +0200: In Akulakhan's Chamber on the v0.0.72-dev7 image a turn on the spot on the arrival ledge fills the list of visible objects (1112) and some objects are not drawn; the turn measured 24.95 frames a second.
- Reported with v0.0.73-dev4 at 2026-12-11 14:52 +0200: The visible object list also fills (1112 entries) at a plain start in Balmora, with no death involved: the warning appears in most test sessions that start there, from v0.0.57 to v0.0.73-dev4, so some objects may go undrawn in a busy town view.
- Reported with v0.0.73-dev9 at 2026-12-13 09:47 +0200: Seen again after the player's death in the open in Seyda Neen (cell -2,-9): the visible object list fills (1112) while the death window is up and the frame rate drops to about 7.
- Reported with v0.0.73-dev9 at 2026-12-13 11:37 +0200: Seen again in v0.0.73-dev9 at the centre of Seyda Neen right after leaving the census office: the console reported the full list of visible objects (1112) and that some objects are not drawn.
- Reported with v0.0.74-dev1 at 2026-12-14 21:31 +0200: Seen again in v0.0.74-dev1: the visible object limit is reached on the death camera's view of Skaal Village after the player dies there, so some objects are not drawn.
- Reported with v0.0.74-dev3 at 2026-12-15 04:00 +0200: Seen again on v0.0.74-dev3: after the player dies in werewolf form at Skaal Village, the visible object limit is reached on the death camera's view while the retry question is shown, although the death camera's first frame drew 83 objects.
- Reported with v0.0.74 at 2026-12-18 03:42 +0200: Seen again on v0.0.74 in Urshilaku, Juno Burial, with no death involved: the 1112-entry limit was hit as the wraith of Sul-Senipul's remains were opened for searching, like the Seyda Neen case where a loot window had just opened.
- Reported with v0.0.75-dev1 at 2026-12-18 11:08 +0200: Seen again in v0.0.75-dev1 during a scripted container check: the visible entity limit (1112) was reached on a Balmora street beside a crate and in the store room of the Seyda Neen tradehouse, and some objects were not drawn.
- Reported with v0.0.75-dev2 at 2026-12-18 17:55 +0200: Seen again in a one-room house in Seyda Neen (Draren Thiralas' House) by a journey on the v0.0.75-dev2 image: the visible object list filled (1112) as the use key opened a chest there, with the player standing still in front of it.
- Reported with v0.0.75-dev13 at 2026-12-21 20:49 +0200: Cause found and seen in play in Seyda Neen: while the question after a death, a container's window or the console is open, every drawn view adds the still objects to the list again, from about 130 entries to the limit of 1,112 within about 10 seconds, and the frames get several times longer; a timerefresh turn does the same within one frame

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 31 December 2026, in v0.0.78 |
| Last checked | 21 December 2026 18:49 UTC, in v0.0.75-dev13, a report |
| Status reason | Not seen or checked since v0.0.75-dev13 (4 releases); the last look: a sighting, 21 December 2026. Its last fix step: shipped, v0.0.76-dev1 (d1be9475e, build 2026_12_22_v0.0.76-dev1_full-v0.0.76-dev1_d1be947), 22 December 2026. |
| Filed | By a build check, on 1 December 2026, time not recorded, in v0.0.71-dev4 |
| Closed | Not closed |
| Where | Ulummusa, the player dead after a fight with the mine's people |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 1 December 2026, in v0.0.71-dev2 |
| Reproduction | sometimes |
| Duplicate of | no |
| Persists in | v0.0.71-dev2 (last seen) |
| Severity | low: seen once, after a death; the same view alive reads 87 entries |
| Family | Engine table limits (`engine-limits`) |
| Feature | Death and bodies (`death-corpses`) |
| Playtest version | v0.0.71-dev2 |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM 0.2.2, engine unknown, world format 0.11 |
| Unknown because | the build receipt does not record source commit, engine commit, world commit |
| Platform or emulator | emulator |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a worker's branch commit, merged into the v0.0.76-dev1 line | v0.0.76-dev1 (2a713dee0) | 2026-12-21 17:25 +0000 | the fix commit 2a713dee0 (recorded as this fault's fix in its tracker lines) is in the history of the delivered v0.0.76-dev1 build d1be9475e (git merge-base --is-ancestor) | the fix was merged and built, but no fixed-in-source step was written for it at the time |
| shipped | the v0.0.76-dev1 snapshot build | v0.0.76-dev1 (d1be9475e, build 2026_12_22_v0.0.76-dev1_full-v0.0.76-dev1_d1be947) | 2026-12-22 20:24 +0200 | the delivered build's commit d1be9475e holds the fix commit 2a713dee0 (git merge-base --is-ancestor); it is the first delivered build that does | a numbered build that the master builder passed holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-01 | v0.0.71-dev4 | filed | - | - | - | - | a build check | - |
| 2026-12-01 | v0.0.71-dev2 | noticed | v0.0.71-dev2 | - | - | - | test | - |
| 2026-12-01 17:08 +0200 | v0.0.71-dev4 | seen again | - | - | - | - | - | Seen again right after a death in Mournhold's Royal Palace reception area: the list filled up the moment the player died, as in the Ulummusa mine. |
| 2026-12-05 04:51 +0200 | v0.0.72-dev4 | seen again | - | - | - | - | - | Seen again in Seyda Neen: the visible entity limit was reached right after a body's loot window opened, twice at the same spot. |
| 2026-12-07 15:14 +0200 | v0.0.72-dev7 | seen again | 2026_12_07_v0.0.72-dev7_full-v0.0.72-dev7_a7fbc68 | `rifa4ef181ed` (interior, the base game; map file `Morrowind.esm`) | local -24 320 449; facing N 002, tilt P:-12; cell Akulakhan's Chamber; from a picture's debug HUD | - | session | In Akulakhan's Chamber on the v0.0.72-dev7 image a turn on the spot on the arrival ledge fills the list of visible objects (1112) and some objects are not drawn; the turn measured 24.95 frames a second. |
| 2026-12-11 14:52 +0200 | v0.0.73-dev4 | seen again | 2026_12_11_v0.0.73-dev4_full-v0.0.73-dev4_3cbaec7 | `balmora` (exterior, the base game; map file `maps/balmora-chim.chim`) | local -210.0 -1486.0 303.0; cell Balmora; West Gash; from a session report | - | session | The visible object list also fills (1112 entries) at a plain start in Balmora, with no death involved: the warning appears in most test sessions that start there, from v0.0.57 to v0.0.73-dev4, so some objects may go undrawn in a busy town ... |
| 2026-12-13 09:47 +0200 | v0.0.73-dev9 | seen again | - | - | - | - | - | Seen again after the player's death in the open in Seyda Neen (cell -2,-9): the visible object list fills (1112) while the death window is up and the frame rate drops to about 7. |
| 2026-12-13 11:37 +0200 | v0.0.73-dev9 | seen again | 2026_12_13_v0.0.73-dev9_full-v0.0.73-dev9_11e434e | `seyda` (exterior, the base game; map file `maps/seyda-chim.chim`) | global -11264 -71680 228; local 0 0 57; facing N 000, tilt P:0; cell -2,-9 Seyda Neen; Bitter Coast Region; from a session report | - | session | Seen again in v0.0.73-dev9 at the centre of Seyda Neen right after leaving the census office: the console reported the full list of visible objects (1112) and that some objects are not drawn. |
| 2026-12-14 21:31 +0200 | v0.0.74-dev1 | seen again | - | - | - | - | - | Seen again in v0.0.74-dev1: the visible object limit is reached on the death camera's view of Skaal Village after the player dies there, so some objects are not drawn. |
| 2026-12-15 04:00 +0200 | v0.0.74-dev3 | seen again | 2026_12_15_v0.0.74-dev3_full-v0.0.74-dev3_d3b490c | `sl0112` (exterior, Bloodmoon) | global -158938 213038 3011; local 201 -1012 752; facing N 000, tilt P:0; cell -20,26; from a picture's debug HUD | - | session | Seen again on v0.0.74-dev3: after the player dies in werewolf form at Skaal Village, the visible object limit is reached on the death camera's view while the retry question is shown, although the death camera's first frame drew 83 objects. |
| 2026-12-18 03:42 +0200 | v0.0.74 | seen again | b4c5ce1924bb5d8ebfb2f487f655f94c23e5a71f | `ri784f882d6d` (interior, the base game; map file `Morrowind.esm`) | local 1134 1787 3126; facing E 107, tilt P:25; cell Urshilaku, Juno Burial; from a session report | - | session | Seen again on v0.0.74 in Urshilaku, Juno Burial, with no death involved: the 1112-entry limit was hit as the wraith of Sul-Senipul's remains were opened for searching, like the Seyda Neen case where a loot window had just opened. |
| 2026-12-18 11:08 +0200 | v0.0.75-dev1 | seen again | 2026_12_18_v0.0.75-dev1_full-v0.0.75-dev1_15b584d | `balmora` (exterior, the base game; map file `maps/balmora-chim.chim`) | global -21474 -11181 554; local -248 276 138; facing SW 208, tilt P:47; cell -3,-2; West Gash Region; from a picture's debug HUD | - | journey | Seen again in v0.0.75-dev1 during a scripted container check: the visible entity limit (1112) was reached on a Balmora street beside a crate and in the store room of the Seyda Neen tradehouse, and some objects were not drawn. |
| 2026-12-18 17:55 +0200 | v0.0.75-dev2 | seen again | 2026_12_18_v0.0.75-dev2_full-v0.0.75-dev2_e1f5daf | `draren` (interior, the base game; map file `maps/draren.chim`) | local -25 -7 -14; facing SE 130, tilt P:40; cell Seyda Neen, Draren Thiralas' House; Bitter Coast Region; from a picture's debug HUD | - | journey | Seen again in a one-room house in Seyda Neen (Draren Thiralas' House) by a journey on the v0.0.75-dev2 image: the visible object list filled (1112) as the use key opened a chest there, with the player standing still in front of it. |
| 2026-12-21 20:49 +0200 | v0.0.75-dev13 | seen again | 2026_12_21_v0.0.75-dev13_full-v0.0.75-dev13_923a957 | `seyda` (exterior, the base game) | global -10292 -71628 279; local 243 13 70; facing NE 045, tilt P:0; cell Seyda Neen; from a session report | - | - | Cause found and seen in play in Seyda Neen: while the question after a death, a container's window or the console is open, every drawn view adds the still objects to the list again, from about 130 entries to the limit of 1,112 within about ... |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-12-01: reported in v0.0.71-dev2
- 2026-12-01 17:08 +0200: seen again in v0.0.71-dev4: Seen again right after a death in Mournhold's Royal Palace reception area: the list filled up the moment the player died, as in the Ulummusa mine.
- 2026-12-05 04:51 +0200: seen again in v0.0.72-dev4: Seen again in Seyda Neen: the visible entity limit was reached right after a body's loot window opened, twice at the same spot.
- 2026-12-07 15:14 +0200: seen again in v0.0.72-dev7: In Akulakhan's Chamber on the v0.0.72-dev7 image a turn on the spot on the arrival ledge fills the list of visible objects (1112) and some objects are not drawn; the turn measured 24.95 frames a second.
- 2026-12-11 14:52 +0200: seen again in v0.0.73-dev4: The visible object list also fills (1112 entries) at a plain start in Balmora, with no death involved: the warning appears in most test sessions that start there, from v0.0.57 to v0.0.73-dev4, so some objects may go undrawn in a busy town ...
- 2026-12-13 09:47 +0200: seen again in v0.0.73-dev9: Seen again after the player's death in the open in Seyda Neen (cell -2,-9): the visible object list fills (1112) while the death window is up and the frame rate drops to about 7.
- 2026-12-13 11:37 +0200: seen again in v0.0.73-dev9: Seen again in v0.0.73-dev9 at the centre of Seyda Neen right after leaving the census office: the console reported the full list of visible objects (1112) and that some objects are not drawn.
- 2026-12-14 21:31 +0200: seen again in v0.0.74-dev1: Seen again in v0.0.74-dev1: the visible object limit is reached on the death camera's view of Skaal Village after the player dies there, so some objects are not drawn.
- 2026-12-15 04:00 +0200: seen again in v0.0.74-dev3: Seen again on v0.0.74-dev3: after the player dies in werewolf form at Skaal Village, the visible object limit is reached on the death camera's view while the retry question is shown, although the death camera's first frame drew 83 objects.
- 2026-12-18 03:42 +0200: seen again in v0.0.74: Seen again on v0.0.74 in Urshilaku, Juno Burial, with no death involved: the 1112-entry limit was hit as the wraith of Sul-Senipul's remains were opened for searching, like the Seyda Neen case where a loot window had just opened.
- 2026-12-18 11:08 +0200: seen again in v0.0.75-dev1: Seen again in v0.0.75-dev1 during a scripted container check: the visible entity limit (1112) was reached on a Balmora street beside a crate and in the store room of the Seyda Neen tradehouse, and some objects were not drawn.
- 2026-12-18 17:55 +0200: seen again in v0.0.75-dev2: Seen again in a one-room house in Seyda Neen (Draren Thiralas' House) by a journey on the v0.0.75-dev2 image: the visible object list filled (1112) as the use key opened a chest there, with the player standing still in front of it.
- 2026-12-21 17:25 +0000: fixed in source: a worker's branch commit, merged into the v0.0.76-dev1 line, v0.0.76-dev1 (2a713dee0); the fix commit 2a713dee0 (recorded as this fault's fix in its tracker lines) is in the history of the delivered v0.0.76-dev1 build d1be9475e (git merge-base --is-ancestor): the fix was merged and built, but no fixed-in-source step was written for it at the time
- 2026-12-21 20:49 +0200: seen again in v0.0.75-dev13: Cause found and seen in play in Seyda Neen: while the question after a death, a container's window or the console is open, every drawn view adds the still objects to the list again, from about 130 entries to the limit of 1,112 within about ...
- 2026-12-22 20:24 +0200: shipped: the v0.0.76-dev1 snapshot build, v0.0.76-dev1 (d1be9475e, build 2026_12_22_v0.0.76-dev1_full-v0.0.76-dev1_d1be947); the delivered build's commit d1be9475e holds the fix commit 2a713dee0 (git merge-base --is-ancestor); it is the first delivered build that does: a numbered build that the master builder passed holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it

<!-- END GENERATED TIMELINE -->

<!-- contents start -->
## Contents

- [PERSISTING: reported 12 times; something has to be done](#persisting-reported-12-times-something-has-to-be-done)
- [Timeline](#timeline)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Engine table limits (`engine-limits`). Fixed engine tables (models, entities, faces, texinfo, flames, lamps, door rows) are checked by the builder before a map ships, never discovered in play. See [families](README.md#families).

- [ACTOR-SPAWN-FULL-TABLE-ENDS-SESSION-77](ACTOR-SPAWN-FULL-TABLE-ENDS-SESSION-77.md): An actor spawned while the entity table is full ends the session
- [ALIAS-BUDGET-32MB-48](ALIAS-BUDGET-32MB-48.md): The alias model budget is still the 16 MB era's 512 KiB: two NPCs fall back to standing-only animations
- [ANIM-TABLE-SLOTS-RUN-OUT-76](ANIM-TABLE-SLOTS-RUN-OUT-76.md): After about 18 different creature kinds have been met in one session, a newly met kind stands in its rest pose without animating
- [AW-20260928-16](AW-20260928-16.md): Two compiler-reported array bounds violations
- [AW-20260929-02](AW-20260929-02.md): NPCs missing from expanded town render
- [AW-CLIP-NOT-A-FIELD-54](AW-CLIP-NOT-A-FIELD-54.md): Every CHIM room and frame map load prints 'aw_clip' is not a field once per clip wall
- [AW-TILE-OF-NOT-A-FIELD-72](AW-TILE-OF-NOT-A-FIELD-72.md): The prison ship's 32 draw tiles each print an unknown-field warning (aw_tile_of) when the ship loads
- [BALMORA-CAPACITY-005](BALMORA-CAPACITY-005.md): Bounded Balmora maps exceed the 600-entity limit
- [BMODEL-EDGES-OUT-SEYDA-72](BMODEL-EDGES-OUT-SEYDA-72.md): Near Seyda Neen the console fills with "Out of edges for bmodel" every frame: a brush model runs out of the renderer's clip edge table and loses faces
- [BUILD-BUDGET-ENGINE-LIMITS-35](BUILD-BUDGET-ENGINE-LIMITS-35.md): Town entity and model budgets were not tied to the engine's per-map tables
- [BUILD-LEGACY-ENGINE-PATHS-48](BUILD-LEGACY-ENGINE-PATHS-48.md): The engine's legacy town region streaming was not marked or fenced as legacy
- [CHIM-ROOM-CLIPNODE-BUDGET-48](CHIM-ROOM-CLIPNODE-BUDGET-48.md): Akulakhan's Chamber cannot be made as a CHIM room: a model's collision exceeds the clipnode budget
- [CRASH-ANCESTRAL-TOMB-AUDIO-LOOP-65](CRASH-ANCESTRAL-TOMB-AUDIO-LOOP-65.md): The game froze in an ancestral tomb (the one with a chandelier), with the sound stuck in a loop
- [EFRAG-01](EFRAG-01.md): Static foliage leaf links exhausted ('Too many efrags!')
- [ENGINE-ENTITY-TEXT-UNBOUNDED-35](ENGINE-ENTITY-TEXT-UNBOUNDED-35.md): Entity and QuakeC text was copied into fixed buffers without a bound
- [ENGINE-FATAL-PATH-SWEEP-35](ENGINE-FATAL-PATH-SWEEP-35.md): Sweep of every engine fatal path that data or a player can reach
- [ENGINE-FILEBASE-UNBOUNDED-35](ENGINE-FILEBASE-UNBOUNDED-35.md): COM_FileBase copied a name of any length into a 32-byte buffer and walked before the start of a name without a slash
- [ENGINE-LEAF-LIMIT-UNCHECKED-35](ENGINE-LEAF-LIMIT-UNCHECKED-35.md): A map with more leaves than MAX_MAP_LEAFS overflowed the PVS buffers silently
- [ENGINE-MODEL-NAME-SYSERROR-35](ENGINE-MODEL-NAME-SYSERROR-35.md): Model names of any length went into 64-byte model slots, and a missing model file stopped the program
- [ENGINE-RESIDENT-REGISTRY-GROWTH-36](ENGINE-RESIDENT-REGISTRY-GROWTH-36.md): Console commands, console variables and static name tables stay resident for the whole session, and nothing stopped them from growing
- [ENGINE-SUBMODEL-LIMIT-32](ENGINE-SUBMODEL-LIMIT-32.md): Map loading does not check the submodel count against MAX_MODELS
- [ENGINE-UDP-ADDRESS-OVERFLOW-35](ENGINE-UDP-ADDRESS-OVERFLOW-35.md): A typed network connect address longer than 254 characters overflowed a stack buffer
- [ENGINE-VA-UNBOUNDED-35](ENGINE-VA-UNBOUNDED-35.md): va() formatted into its 1 KiB buffer without a bound
- [ENTITY-DIAGNOSTIC-009](ENTITY-DIAGNOSTIC-009.md): Entity-exhaustion warning reports the high-water count as live slots
- [ENTITY-EXHAUSTION-007](ENTITY-EXHAUSTION-007.md): Entity slot exhaustion terminated the game with Sys_Error
- [ERICW-TEXINFO-SIGNED-31](ERICW-TEXINFO-SIGNED-31.md): ericw vis crashes and ericw light leaves faces unlit above texinfo 32,767
- [FENCE-LIST-FULL-ROOM-FACES-SOLID-72](FENCE-LIST-FULL-ROOM-FACES-SOLID-72.md): In rooms with more than 384 see-through faces in view, the faces past the engine's per-frame list are drawn solid, their holes black: a Vivec Canalworks waterfall sheet shows as a black panel
- [FLAMES-CAP-31](FLAMES-CAP-31.md): Static flames above 128 per map are silently dropped
- [FLORA-ENTITY-001](FLORA-ENTITY-001.md): Dense vegetation exceeds the per-map entity reserve
- [FLORA-RESERVE-002](FLORA-RESERVE-002.md): Two world flora maps exceed storage and clipnode reserves
- [GEO-04](GEO-04.md): Canonical-terrain world rebuild fails VIS (too many portals)
- [IMPORT-DOORBANK-LIMIT-32](IMPORT-DOORBANK-LIMIT-32.md): Town importer did not check the engine's 128-row door bank limit
- [INTERIOR-COORDS-31](INTERIOR-COORDS-31.md): Some interiors place objects beyond the +/-4096 coordinate range
- [INTERIOR-EXCLUDE-STALE-41](INTERIOR-EXCLUDE-STALE-41.md): Two Vivec rooms stayed left out on heap numbers from an older build
- [INTERIOR-INLINE-LIMIT-31](INTERIOR-INLINE-LIMIT-31.md): Every interior object is its own inline model: 220 objects per interior at most
- [LAMPS-CACHE-31](LAMPS-CACHE-31.md): Night lamps beyond 96 per 3x3 cells are silently dropped (Vivec)
- [MAP-EXPLORED-ROOMS-CAP-66](MAP-EXPLORED-ROOMS-CAP-66.md): The explored map remembers at most 256 rooms: a room visited after the 256th never clears, so its local map stays dark with its doors hidden; the local map also searched every room name 256 times a frame
- [MAP-EXPLORED-SAVE-BLOCK-66](MAP-EXPLORED-SAVE-BLOCK-66.md): A well explored map can refuse the whole save: the explored land is written into the save's fixed 32 KB actor block with the dead counts, topics, spell effects and the other parts, and when its rows do not fit the save is refused
- [MODEL-MARKSURF-SIGNED-31](MODEL-MARKSURF-SIGNED-31.md): Face indices above 32,767 in leaf face lists become bad pointers
- [MODEL-SLOTS-256-32](MODEL-SLOTS-256-32.md): Some Vivec interiors exceed the engine's 256 model slots; the heap check does not catch it
- [MWVM-INSTANCES-256-66](MWVM-INSTANCES-256-66.md): At most 256 scripted objects run per loaded map: a map with more leaves the rest without their scripts
- [MWVM-PARKING-STORE-SMALL-66](MWVM-PARKING-STORE-SMALL-66.md): The store that keeps script values of unloaded maps holds 2,304 objects and 8,192 values: with the expansions the game has about 3,278 scripted objects with about 11,000 values
- [MWVM-PLACE-COPIES-FOUR-66](MWVM-PLACE-COPIES-FOUR-66.md): The script engine plans 4 live copies per scripted Place row in one map, and a fifth copy is refused
- [NET-VIVEC-ENTITY-PACKET-OVERFLOW-66](NET-VIVEC-ENTITY-PACKET-OVERFLOW-66.md): In Vivec the server's entity update overflows the client datagram every frame: packet overflow printed 1,938 times during one 45-second stay
- [REDUCE-CEILING-GL-HEADER-LIMIT-72](REDUCE-CEILING-GL-HEADER-LIMIT-72.md): The actor model reduction's upper search limit of 2,048 triangles, described as the engine's limit, comes from a renderer header the engine does not build; the engine allows any triangle count on at most 2,000 stored vertices
- [REMOTE-STATE-FILE-STACK-IN-3D-VIEW-75](REMOTE-STATE-FILE-STACK-IN-3D-VIEW-75.md): With aw_remote on, the state file written while the 3D view is drawn needs about 271,000 bytes of stack, more than the 262,144 the engine accepts at its start
- [RENDER-SURFACE-OVERFLOW-SILENT-36](RENDER-SURFACE-OVERFLOW-SILENT-36.md): Faces past r_maxsurfs (12,288) or edges past r_maxedges (24,576) are dropped without a warning: Vivec views send up to 37,112 placement faces
- [RENDER-VISEDICTS-OVERFLOW-32](RENDER-VISEDICTS-OVERFLOW-32.md): Entities beyond MAX_VISEDICTS (1,112) are dropped silently
- [SAVE-ACTOR-ROWS-256-66](SAVE-ACTOR-ROWS-256-66.md): The save keeps at most 256 saved actor rows: at the 256th row the capture stops and the rest of that place's NPCs (their greetings, place and health) are left out of the save without a word; only NPCs were looked at
- [SAVE-CHANGE-ENTRIES-FIXED-TABLES-72](SAVE-CHANGE-ENTRIES-FIXED-TABLES-72.md): The save's list of actor changes was four fixed tables of 2,048 entries held for the whole game (320 KB of memory), and the 2,049th entry refused every save
- [TOWN-FLORA-BUDGET-004](TOWN-FLORA-BUDGET-004.md): World 4 MiB file budget wrongly applied to town flora maps
- [VIVEC-TEXINFO-31](VIVEC-TEXINFO-31.md): Dense Vivec canton regions exceed the 32,767 texture-mapping limit

<!-- END GENERATED CATEGORY -->
