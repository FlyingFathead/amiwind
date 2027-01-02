# OUTDOOR-CREATURES-REGRESSION-66: no outdoor creatures spawn around the towns

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 3 times; something has to be done

- Reported with v0.0.66-dev1 at 2026-11-13 15:09 +0200: the actor spec check on the v0.0.66-dev1 build (source 7130bd0, before the town join): the town maps place 0 of 4 creatures and 0 of 112 levelled creature points of their cells
- Reported with v0.0.66 at 2026-11-17 19:42 +0200: seen again in play on the v0.0.66 release: no outdoor creatures at all; v0.0.67-dev1 has the same engine
- Reported with v0.0.79-dev2 at 2027-01-01 14:01 +0200: Creatures met round a town are lost when the player walks or is taken from the town's map into the wild beside it. Their places are kept in the town map's own units and read back as places on the island, so they come back thousands of units away and are let go at once. Round Seyda Neen 28 mudcrabs and slaughterfish of the coast were alive; after the change to the coast beside it one of them was left, far from its place.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Open, since 1 January 2027, in v0.0.79-dev2 |
| Last checked | 1 January 2027 12:01 UTC, in v0.0.79-dev2, a report |
| Status reason | Fixed in source in v0.0.79 (74c33a91, after v0.0.79-dev3), 2 January 2027; not in a release yet. Came back 2 times; last between v0.0.71-dev2 and v0.0.79-dev2. |
| Filed | By the maintainer, on 15 November 2026, time not recorded, in v0.0.66-dev4 |
| Closed | Not closed |
| Reopened | &bull; 30 November 2026, 10:07 UTC, version v0.0.70-dev7<br>&bull; 1 January 2027, 12:01 UTC, version v0.0.79-dev2 |
| Where | The whole island outdoors (the Bitter Coast, the waters, the roads) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 13 November 2026, in v0.0.65 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.79-dev2 (last seen) |
| Severity | critical: the island has no wildlife: no creatures to fight, a core part of the game gone |
| Family | Actors and NPCs (`actors-npc`) |
| Feature | Creatures (`creatures`) |
| Deferred by the maintainer | 2027-01-02: moved to v0.0.80 at the v0.0.79 release, after a review of each entry (the maintainer can change it): repaired in v0.0.79 (people and creatures keep their places after a walk to the coast, a save and a load, seen on an emulated Amiga); closes when the reported route is seen in the released image |
| Regression guard | test `tests/test_aw_actors_native.py::ActorsNativeTests.test_home_cell_joins_its_levelled_points` ([regression markers](../LOOKBOOK.md#regression-markers)) |
| Regression window | Came back between v0.0.67-dev2 (0d6f7ab) and v0.0.70-dev7 (commit not recorded)<br>Came back between v0.0.71-dev2 (c21a2cb) and v0.0.79-dev2 (af47876) |
| Playtest version | v0.0.65 |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM 0.2.2, engine unknown, world format 0.11 |
| Unknown because | the build receipt does not record source commit, engine commit, world commit |
| Platform or emulator | Raspberry Pi 4B, Amiberry, the v0.0.65 release image |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | session | v0.0.79 (commit 5696f8507e, merged into the release line) | 2027-01-01 | A save now says in which map's numbers an outdoor person's or creature's place is kept, and a place from an older save that was read with a town's numbers is put right once. Seven game sessions with saves of v0.0.79-dev2: 19 of 19 checks pass; the same sessions on the engine before the last repair fail two of them. | Seyda Neen's and Vivec's maps count from another middle than the open land around them, and the saved place did not say which of the two it meant. |
| fixed in source | a gated commit | v0.0.79 (74c33a91, after v0.0.79-dev3) | 2027-01-02 | gate 18598 | The outdoor creatures stand at their own places again. (commit 5696f8507e) |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-11-13 | v0.0.65 | noticed | v0.0.65 | - | - | - | maintainer | - |
| 2026-11-13 15:09 +0200 | v0.0.66-dev1 | seen again | - | - | - | - | - | the actor spec check on the v0.0.66-dev1 build (source 7130bd0, before the town join): the town maps place 0 of 4 creatures and 0 of 112 levelled creature points of their cells |
| 2026-11-15 | v0.0.66-dev4 | filed | - | - | - | - | the maintainer | - |
| 2026-11-17 19:42 +0200 | v0.0.66 | seen again | - | - | - | - | - | seen again in play on the v0.0.66 release: no outdoor creatures at all; v0.0.67-dev1 has the same engine |
| 2026-11-30T10:07Z | v0.0.70-dev7 | came back | not recorded | - | - | - | someone not recorded | Came back between v0.0.67-dev2 (0d6f7ab) and v0.0.70-dev7 (commit not recorded). |
| 2027-01-01 14:01 +0200 | v0.0.79-dev2 | seen again | - | - | - | - | - | Creatures met round a town are lost when the player walks or is taken from the town's map into the wild beside it. |
| 2027-01-01T12:01Z | v0.0.79-dev2 | came back | 2027_01_01_v0.0.79-dev2_full-v0.0.79-dev2-kithead_af47876 | `vf0690` (exterior, the base game) | global -25500 -69300 125; local 793 83 31; facing N 351, tilt P:0; cell -4,-9; Bitter Coast Region; from a session report | - | the developer | Came back between v0.0.71-dev2 (c21a2cb) and v0.0.79-dev2 (af47876). |
| unknown | v0.0.67-dev2 | fixed | 0d6f7ab | - | - | - | someone not recorded | fixed; the maintainer's approval not recorded |

Reopened, oldest first (each return, with its regression window: the cause lies between the closing's commit and the commit it was seen at):

| n | When | Version | Window | Where | What |
| --- | --- | --- | --- | --- | --- |
| 1 | 30 November 2026, 10:07 UTC | v0.0.70-dev7 | Came back between v0.0.67-dev2 (0d6f7ab) and v0.0.70-dev7 (commit not recorded) | not recorded | Reported again on the v0.0.70-dev7 image: while roaming outdoors no wandering creatures were met; to be measured with a creature count near the places visited. |
| 2 | 1 January 2027, 12:01 UTC | v0.0.79-dev2 | Came back between v0.0.71-dev2 (c21a2cb) and v0.0.79-dev2 (af47876) | `vf0690` (exterior, the base game); global -25500 -69300 125; local 793 83 31; facing N 351, tilt P:0; cell -4,-9; Bitter Coast Region; from a session report | Creatures met round a town are lost when the player walks or is taken from the town's map into the wild beside it. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-11-13: reported in v0.0.65
- 2026-11-13 15:09 +0200: seen again in v0.0.66-dev1: the actor spec check on the v0.0.66-dev1 build (source 7130bd0, before the town join): the town maps place 0 of 4 creatures and 0 of 112 levelled creature points of their cells
- 2026-11-17: v0.0.66: Cause found. The build holds every outdoor creature: the v0.0.66 release build's actor table has all 329 placed creatures and 4,974 levelled points of the region cells and the 4 and 112 of the town cells, each with a model, and the town ...
- 2026-11-17: v0.0.66: When it changed, from the delivery hops of every version (the same teleports each time): the region frames of v0.0.62, v0.0.65 and v0.0.66-dev1 join the same three cells around the arrival with the same counts (by Ald'ruhn -3 6, -3 7, -2 ...
- 2026-11-17: v0.0.66: Seen again in play on the v0.0.66 release on 17 November: no wildlife outdoors.
- 2026-11-17 19:42 +0200: seen again in v0.0.66: seen again in play on the v0.0.66 release: no outdoor creatures at all; v0.0.67-dev1 has the same engine
- 2026-11-18: Before the regression: shipped, v0.0.67-dev2 (0d6f7ab7, build 2026_11_18_v0.0.67-dev2_full-v0.0.67-dev2_0d6f7ab) (the v0.0.67-dev2 build; the delivered build holds 635f6a10c (the arrival cell joins its levelled creatures, a new map drops ...
- 2026-11-28: Before the regression: confirmed in play, v0.0.69 (d70955cf9, build 2026_11_28_v0.0.69_full-v0.0.69-release_494c872) (the maintainer's playtest and the opening journeys; in the v0.0.67 release playtest of 2026-11-20 the maintainer fought ...
- 2026-11-30T10:07Z: came back in v0.0.70-dev7 (fixed in v0.0.67-dev2 before): Reported again on the v0.0.70-dev7 image: while roaming outdoors no wandering creatures were met; to be measured with a creature count near the places visited.
- 2026-12-01 02:04 +0200: Before the regression: shipped, v0.0.71-dev2 (17a33250f, build 2026_11_30_v0.0.71-dev2_full-v0.0.71-dev2_17a3325) (the v0.0.71-dev2 snapshot build; the delivered build's commit 17a33250f holds the fix commit c21a2cbd (in its git history) ...
- 2026-12-04: Before the regression: fixed in source, v0.0.71-dev2 (c21a2cbd) (a gated commit; gate 14794: the item that carried the fix is finished)
- 2027-01-01: fixed in source: session, v0.0.79 (commit 5696f8507e, merged into the release line); A save now says in which map's numbers an outdoor person's or creature's place is kept, and a place from an older save that was read with a town's numbers is put right once. Seven game sessions with saves of v0.0.79-dev2: 19 of 19 checks pass; the same sessions on the engine before the last repair fail two of them.: Seyda Neen's and Vivec's maps count from another middle than the open land around them, and the saved place did not say which of the two it meant.
- 2027-01-01 14:01 +0200: seen again in v0.0.79-dev2: Creatures met round a town are lost when the player walks or is taken from the town's map into the wild beside it.
- 2027-01-01 14:01 +0200: v0.0.79-dev2: Came back in v0.0.79-dev2 after its fix (v0.0.71-dev2, closed internally) did not hold: Creatures met round a town are lost when the player walks or is taken from the town's map into the wild beside it.
- 2027-01-01T12:01Z: came back in v0.0.79-dev2 (closed internally in v0.0.71-dev2 before): Creatures met round a town are lost when the player walks or is taken from the town's map into the wild beside it.
- 2027-01-02: fixed in source: a gated commit, v0.0.79 (74c33a91, after v0.0.79-dev3); gate 18598: The outdoor creatures stand at their own places again.
- 2027-01-02: deferred by the maintainer: moved to v0.0.80 at the v0.0.79 release, after a review of each entry (the maintainer can change it): repaired in v0.0.79 (people and creatures keep their places after a walk to the coast, a save and a load, seen on an emulated Amiga) ...

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.67-dev1 (17 November 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 3 times; something has to be done](#persisting-reported-3-times-something-has-to-be-done)
- [Timeline](#timeline)
- [Status: 17 November 2026](#status-17-november-2026)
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

## Status: 17 November 2026

Open, seen again in play on the v0.0.66 release: no outdoor creatures at all. The cause is found; its two parts are
fixed in source on the v0.0.67 line (not in a numbered build yet), each under its own entry:
NET-VIVEC-ENTITY-PACKET-OVERFLOW-66 (the entity update) and OUTDOOR-CREATURES-HOME-CELL-67 (the arrival cell). To be
seen in play once both are in a build: creatures in the cell the player arrives in and in the cells around it, at
Seyda Neen and on the Bitter Coast.

## Symptom

No mudcrab and no slaughterfish near Seyda Neen, where the game starts, and in v0.0.66 no creatures anywhere in the
wild, where earlier versions had them.

## Where

The whole island outdoors: the town maps' cells (until v0.0.66-dev2) and the region frames.

## How it happened

Three causes, one after the other:

1. Until v0.0.66-dev2 the cells inside a town map (Seyda Neen, Balmora) never joined the actor table, and the town
   frames place people only, so their 4 placed creatures and 112 levelled creature points were never spawned. The
   town join of v0.0.66-dev2 fixed that: the v0.0.66 delivery smoke queues and spawns 53 creatures at Seyda Neen.
2. The cell the player arrives in (after a teleport, a load, a door, a level change) never gets its levelled
   creatures: the region frame map brings its people and placed creatures but no levelled point, and the window's
   home frame never joins the table (OUTDOOR-CREATURES-HOME-CELL-67). Levelled points are about nine in ten of the
   wild's creatures (4,974 of 5,303 in the region cells).
3. The server sends the entity updates in edict order and stops when the datagram is full. The creatures the cells
   join are spawned last, so they are the highest edicts and the first left out of every frame that overflows
   (NET-VIVEC-ENTITY-PACKET-OVERFLOW-66); in v0.0.66 the overflow happens in the wild, so the creatures that did spawn
   were not drawn.

The build itself holds every outdoor creature: the v0.0.66 release build's actor table has all 329 placed creatures
and 4,974 levelled points of the region cells and the 4 and 112 of the town cells, and each one has a model.

When it changed, read from the delivery hops of every version (the same teleports each time):

| Version | Region frames (the hops by Ald'ruhn and Khuul) | Entity update |
| --- | --- | --- |
| v0.0.47-dev3 to v0.0.66-dev1 | the three cells around the arrival join the actor table, the arrival cell never (cause 2) | never overflows |
| v0.0.62, v0.0.65, v0.0.66-dev1 | the same cells with the same counts (-3 6, -3 7, -2 7; -9 16, -8 16, -8 17) | never overflows |
| v0.0.66-dev2 | the same; the town join added (Vivec queues 85 creatures, and 83 of them were still queued when the next region map started, to spawn there: ACTOR-QUEUE-OTHER-MAP-67) | never overflows |
| v0.0.66-dev3 to v0.0.67-dev1 | the same | overflows in Vivec (732 lines a stay in dev3, about 2,100 since) |
| v0.0.66 (in play) | the same | overflows in the wild as well |

So nothing changed in the region frames' actor joins or in the entity sending between v0.0.62, when the wild's
creatures of the cells beside the player were seen (cliff racers, rats, scribs), and v0.0.65, whose report was the
town cells of Seyda Neen (cause 1). The wild lost the rest in v0.0.66, when the entity update began to overflow and
drop the joined creatures first (cause 3), on top of the arrival cell's gap that every version had (cause 2).

## Why it was not caught

The image step's actor spec check counted the rows of the actor table, not what the game spawns or sends
(BUILD-ACTOR-SPEC-UNSPAWNABLE-67), and no delivery check counted the creatures alive and drawn in the wild.

## Reproduction

Always: teleport into the wild (the Bitter Coast west of Seyda Neen) and look around the arrival point.

## Repair

- The town join (v0.0.66-dev2): a town map joins its cells' creatures and levelled points from the actor table.
- The home join (v0.0.67): a region frame map's first window tick joins its own cell's levelled points from the
  table; a new map drops the queue of the map before (ACTOR-QUEUE-OTHER-MAP-67).
- The entity update (v0.0.67, NET-VIVEC-ENTITY-PACKET-OVERFLOW-66): the actors are sent before still scenery and
  nothing is lost when the datagram is full.

## Verification

The engine's native test (`tests/test_aw_actors_native.py`, the home join) checks that a new map's home cell spawns
exactly the builder's roll of its levelled points and nothing else, and that a map change drops the old queue. A
scripted session on the v0.0.66 release image (before the fixes) counted, 30 seconds after each teleport: Seyda Neen 69
actors alive (53 creatures of the town join); the Bitter Coast (cell -4 -9, 13 creature rows) 1; by Pelagiad (cell 1
-6) 20 and by Moonmoth Legion Fort (cell 2 -3) 11, all from the cells beside the arrival cell; no overflow at those
spots. In play, on the first build with both fixes: creatures in the arrival cell and the cells beside it at Seyda
Neen, on the Bitter Coast (cell -4 -9) and on Red Mountain (cell 1 6, cliff racers), with a Tribunal Dwemer room as
the control (its creatures were there before the fixes too).

## Prevention

- The image step's actor spec check (`tools/actor_spec_check.py`, docs/ACTOR_RECORDS.md "The build's actor spec
  check") counts an outdoor row only when the game can spawn it: a model in the build, a levelled list that can give
  a modelled creature, the actor table and the creatures switched on in the image's own settings.
- The early check `outdoor-creature-models` (`tools/actor_early_checks.py`) stops a build in its first minutes when
  any outdoor creature or outdoor levelled list of the base game has no model in the actor library.
- The home join's native test fails if the arrival cell's levelled points stop joining.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Actors and NPCs (`actors-npc`). Actor placement, models and behaviour; the actor placement gate. See [families](README.md#families).

- [ACTOR-AMBIENT-STALE-EDICT-57](ACTOR-AMBIENT-STALE-EDICT-57.md): Teleporting from Seyda Neen to the Ascadian Isles crashes the game: NUM_FOR_EDICT: bad pointer (ambient slots of the old map)
- [ACTOR-AMBIENT-WALK-COST-59](ACTOR-AMBIENT-WALK-COST-59.md): Walking residents can cost 170 to 300 ms each per think in Seyda Neen
- [ACTOR-ANIM-PICK-SLOTS-RECYCLED-69](ACTOR-ANIM-PICK-SLOTS-RECYCLED-69.md): With more than 48 skeletal actors in view the animation state slots are reused, so a fighter can play its draw again
- [ACTOR-ANNOTATE-ROOM-REFERENCE-48](ACTOR-ANNOTATE-ROOM-REFERENCE-48.md): The image step stopped on a room corpse: its actor annotation looked up the support class by id alone, but room actors are classified by reference
- [ACTOR-ATTACK-ONE-CLOCK-69](ACTOR-ATTACK-ONE-CLOCK-69.md): Every weapon swing, shot and hit reaction of a person is timed by one hand-to-hand clip, so the blow lands off the moment the shown weapon strikes
- [ACTOR-BAKE-CENTRE-SEAM-48](ACTOR-BAKE-CENTRE-SEAM-48.md): Bradil Elarven (Glassworker's Hall) left unbaked: his centre probe falls through the seam of two floor pieces
- [ACTOR-BAKED-KIT-ONE-CHOP-69](ACTOR-BAKED-KIT-ONE-CHOP-69.md): Fighters without a skeletal table swing one chop for every attack type, never draw, and a two-handed hammer takes the staff stance
- [ACTOR-BLOCK-RULES-DIFFER-69](ACTOR-BLOCK-RULES-DIFFER-69.md): An actor in the middle of its swing cannot block, and a block plays from its hit moment and holds the defender for the rest of the clip
- [ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69](ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69.md): A weapon or shield that breaks in a fight, or a ranged weapon out of rounds, stays drawn and keeps its stance
- [ACTOR-CHAMELEON-DRAWN-SOLID-78](ACTOR-CHAMELEON-DRAWN-SOLID-78.md): Ghosts and everyone else under a Chameleon or Invisibility effect are drawn solid instead of see-through
- [ACTOR-CHECKS-MISS-PLACED-MODELS-69](ACTOR-CHECKS-MISS-PLACED-MODELS-69.md): The build's actor checks cover 6 of about 3,100 placed actors and can judge a model no map uses: the animation coverage table reads only one kind of map file, and the record audit takes the first model it finds per record
- [ACTOR-CLIP-ABOVE-DRAWN-BODY-69](ACTOR-CLIP-ABOVE-DRAWN-BODY-69.md): Every creature collides in a person-sized box, so a creature lower than a person has collision over its back where nothing is drawn, and a swimming creature's box stands above the water surface
- [ACTOR-DRAW-STOPS-LEGS-69](ACTOR-DRAW-STOPS-LEGS-69.md): While a fighter draws its weapon the whole body takes the draw pose, so its legs stand still while it runs at its enemy
- [ACTOR-FIGHT-IN-WATER-LAND-GROUPS-69](ACTOR-FIGHT-IN-WATER-LAND-GROUPS-69.md): A fighter in water plays the land hit, knockdown and death, and a swimmer never plays its swim attacks
- [ACTOR-FIGHT-WEAPON-NEVER-RERATED-69](ACTOR-FIGHT-WEAPON-NEVER-RERATED-69.md): A fighter never changes weapon during a fight: an archer does not switch to its melee weapon up close or when out of rounds, and does not back away
- [ACTOR-GROUND-BAKE-CHIM-ROOMS-48](ACTOR-GROUND-BAKE-CHIM-ROOMS-48.md): The image step stopped in the actor ground bake: it loaded the batch-room shell maps as classic collision scenes, and its error named no map
- [ACTOR-GROUNDING-CENSUS-CONFLICTS-67](ACTOR-GROUNDING-CENSUS-CONFLICTS-67.md): The exterior grounding census measures seven people listed as standing on the ground as off the ground, and cannot read five effect models as support
- [ACTOR-HELD-ITEM-NOT-RACE-SCALED-69](ACTOR-HELD-ITEM-NOT-RACE-SCALED-69.md): A held weapon or shield keeps one size whatever the race size of the actor holding it
- [ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69](ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69.md): What an actor holds is fixed per model when the game is built, not taken from what the actor has equipped in play
- [ACTOR-HIT-CANCELS-OWN-ATTACK-69](ACTOR-HIT-CANCELS-OWN-ATTACK-69.md): A blow taken in the middle of an actor's own swing or spell cast cancels it
- [ACTOR-HIT-ROOT-TRAVEL-JUMP-71](ACTOR-HIT-ROOT-TRAVEL-JUMP-71.md): Some creatures are drawn away from their place during a hit recovery and jump back when it ends: their hit animation ends up to 22 units from where it starts
- [ACTOR-KNOCKOUT-DRAWN-AWAY-71](ACTOR-KNOCKOUT-DRAWN-AWAY-71.md): A knocked-out person is drawn lying about 18 units from where it stands and jumps back when it gets up; on a slope its body lies in or over the ground
- [ACTOR-KNOCKOUT-NO-GET-UP-69](ACTOR-KNOCKOUT-NO-GET-UP-69.md): A knocked-out actor snaps back to standing: the end of the knockout clip is not played
- [ACTOR-LEVELLED-INVENTORY-ONE-PICK-66](ACTOR-LEVELLED-INVENTORY-ONE-PICK-66.md): An actor's levelled inventory is chosen once when the game is built, not when the actor is made
- [ACTOR-LEVELLED-NO-WANDER-56](ACTOR-LEVELLED-NO-WANDER-56.md): Levelled creatures (most wild creatures) never wander or aggro: the Wander table held placed actors only
- [ACTOR-METHODS-NO-RESIDENTS-72](ACTOR-METHODS-NO-RESIDENTS-72.md): The A/B gallery shows method 1 for Fargoth in every method and can show no method for a room resident: the method stage copies only the actor library's models, while those gallery rows draw the residents' own models
- [ACTOR-NO-AIM-PITCH-69](ACTOR-NO-AIM-PITCH-69.md): A ranged fighter does not lean up or down toward a target above or below it while shooting
- [ACTOR-NO-FIGHT-HIT-NOT-SHOWN-70](ACTOR-NO-FIGHT-HIT-NOT-SHOWN-70.md): A person or creature that is hurt while in no fight shows no hit recovery or knockdown
- [ACTOR-PACK-GUAR-MESH-BROKEN-64](ACTOR-PACK-GUAR-MESH-BROKEN-64.md): The pack guar at Ahemmusa Camp is drawn with its body parts scattered apart
- [ACTOR-PACKAGES-NOT-HELD-66](ACTOR-PACKAGES-NOT-HELD-66.md): Travel, follow and escort packages of the people and creature records are not carried by the build
- [ACTOR-QUEUE-OTHER-MAP-67](ACTOR-QUEUE-OTHER-MAP-67.md): Actors still queued when the map changes spawn in the next map at the old map's coordinates
- [ACTOR-RANGED-COMBAT-MISSING-66](ACTOR-RANGED-COMBAT-MISSING-66.md): People and creatures that carry a bow, crossbow or thrown weapon fight hand to hand or with a melee weapon
- [ACTOR-RANGED-WEAPON-NOT-HELD-69](ACTOR-RANGED-WEAPON-NOT-HELD-69.md): A person who fights with a bow, crossbow or thrown weapon never holds it: the hand shows a melee weapon or nothing while the fight shoots
- [ACTOR-RESPAWN-CORPSE-RULES-66](ACTOR-RESPAWN-CORPSE-RULES-66.md): Dead bodies are never cleared away; the death rules over time need the original numbers
- [ACTOR-SHIELD-HIDDEN-OUT-OF-FIGHT-69](ACTOR-SHIELD-HIDDEN-OUT-OF-FIGHT-69.md): A person's shield is drawn only in a fight: outside one the arm is bare
- [ACTOR-SHOT-FLIGHT-NUMBERS-69](ACTOR-SHOT-FLIGHT-NUMBERS-69.md): A shot's flight differs from the original's numbers: thrown weapons fly at arrow speeds, gravity is stronger, shots end after five seconds and archers aim above the target
- [ACTOR-SHOT-HITS-NON-TARGETS-70](ACTOR-SHOT-HITS-NON-TARGETS-70.md): An actor's shot strikes any person or creature on its path, also one it does not fight
- [ACTOR-SHOT-NO-MODEL-69](ACTOR-SHOT-NO-MODEL-69.md): A ranged fighter has no arrow or bolt in the hand, and its shot or thrown weapon flies as a few particles instead of its model
- [ACTOR-SHOTS-ONLY-AT-PLAYER-69](ACTOR-SHOTS-ONLY-AT-PLAYER-69.md): A ranged fighter never shoots at another actor: it strikes it in melee with the bow, and a shot is stopped by any body but hurts only the player
- [ACTOR-SIDE-STEP-NO-STANCE-69](ACTOR-SIDE-STEP-NO-STANCE-69.md): A fighter's side step in a fight plays the plain walk without its weapon stance
- [ACTOR-SPAWN-DROPTOFLOOR-49](ACTOR-SPAWN-DROPTOFLOOR-49.md): The resident spawn grounding as Quake's droptofloor, one rule with the build's room bake
- [ACTOR-STATE-NOT-READ-ON-SPAWN-54](ACTOR-STATE-NOT-READ-ON-SPAWN-54.md): A spawned actor never reads its actor record back: a killed NPC respawns alive and lowered health resets on re-entry or load
- [ACTOR-STATE-POOL-LIMITS-54](ACTOR-STATE-POOL-LIMITS-54.md): The actor record drops changes past 128 changed actors, 12 item changes or 8 spell changes per actor; package changes of the behaviour records and NPC positions are not saved
- [ACTOR-STEP-STEEP-CONTACT-REFUSED-69](ACTOR-STEP-STEEP-CONTACT-REFUSED-69.md): A walking resident stops where its box touches a too-steep face (the foot of a rock or wall, the top edge of a crate), although the player walks on there
- [ACTOR-STORM-POSE-51](ACTOR-STORM-POSE-51.md): Requested: characters shield their eyes in ash and blight storms (the idlestorm pose), as all regular NPCs and the player do in the original, often seen in Ald'ruhn
- [ACTOR-SWING-FROM-80-PERCENT-REACH-69](ACTOR-SWING-FROM-80-PERCENT-REACH-69.md): An actor starts its swing only from 80 percent of its weapon's reach
- [ACTOR-SWING-STRENGTH-NOT-SHOWN-69](ACTOR-SWING-STRENGTH-NOT-SHOWN-69.md): An actor's swing shows no wind-up by strength: the whole clip plays every time and always ends in the large follow-through
- [ACTOR-TABLE-SAME-MAP-RELOAD-67](ACTOR-TABLE-SAME-MAP-RELOAD-67.md): A reload of the map in play joins none of its actor table cells: no creatures until the next map change
- [ACTOR-VS-ACTOR-DAMAGE-LOST-74](ACTOR-VS-ACTOR-DAMAGE-LOST-74.md): Damage one character deals another is lost when nobody is fighting the player
- [ACTOR-WANDER-AGGRO-52](ACTOR-WANDER-AGGRO-52.md): Requested: NPCs and creatures wander, idle and aggro by their own record variables (AI packages, Fight), as the original game does
- [ACTOR-WEAPON-ALWAYS-ORDINARY-69](ACTOR-WEAPON-ALWAYS-ORDINARY-69.md): An actor's weapon or round always counts as an ordinary weapon against a target that resists normal weapons
- [ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69](ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69.md): A drawn weapon appears in the hand on the first frame of the draw and vanishes before the put-away plays, and a first swing can start under the draw pose
- [AIWANDER-CENTRE-AT-SPAWN-NOT-HERE-74](AIWANDER-CENTRE-AT-SPAWN-NOT-HERE-74.md): A character told by its script to wander walks back to where it first stood instead of wandering where it is
- [AIWANDER-DURATION-COUNTED-FROM-SLOT-76](AIWANDER-DURATION-COUNTED-FROM-SLOT-76.md): A script's Wander with a duration ends at once when its actor has been near the player for longer than that duration
- [AMBIENT-RESIDENTS-NOT-VISIBLE-54](AMBIENT-RESIDENTS-NOT-VISIBLE-54.md): From the matched pose OpenMW shows four residents on the Seyda Neen square, AmiWind one far figure
- [AMBIENT-TRAVEL-NEAR-END-MISSING-74](AMBIENT-TRAVEL-NEAR-END-MISSING-74.md): A script's travel package never ends when its actor stops just short of a target it cannot reach exactly (a shelf or a wall at the point), so a quest that waits for the walk stalls, as with Mehra Milo at the back of the Library of Vivec
- [AMBIENT-TRAVEL-STUCK-REPORTS-DONE-74](AMBIENT-TRAVEL-STUCK-REPORTS-DONE-74.md): A walk ordered by a script counts as finished when the walker is stuck on the way, wherever it stands, so a script waiting for the arrival can go on too early
- [AMBIENT-UNSTUCK-FLOOD-61](AMBIENT-UNSTUCK-FLOOD-61.md): Walking residents in Seyda Neen keep falling back to the stuck-movement retry
- [AMBIENT-WALK-STUCK-COLLISION-54](AMBIENT-WALK-STUCK-COLLISION-54.md): Eight of 15 resident walks in the Seyda Neen MiniWind ended stuck: the step trace against the CHIM frame collision blocks most routes
- [AMBIENT-WANDER-NEAR-START-NEVER-WALKS-75](AMBIENT-WANDER-NEAR-START-NEVER-WALKS-75.md): A person with a wander distance but no path grid point within it never moves from her spot, and holds a narrow corridor for good
- [ANIM-TABLE-REUSE-FREEZES-CASTER-76](ANIM-TABLE-REUSE-FREEZES-CASTER-76.md): An actor casting out of view freezes in its cast's first frame, and a scripted animation loop ends, when its animation table's slot is reused for another kind
- [ANIMKIT-ACTOR-ABI-SITES-35](ANIMKIT-ACTOR-ABI-SITES-35.md): With the animation kit on, the image step stopped late, one tool at a time, on actor models with more than the previous 8 or 21 frames (guard torch companions last)
- [ANIMKIT-COVERAGE-35](ANIMKIT-COVERAGE-35.md): NPCs that move or fight have no walk, run or attack animation: Fargoth and other Seyda Neen villagers glitch toward the player
- [ANIMKIT-GROUND-CHECK-LAYOUT-35](ANIMKIT-GROUND-CHECK-LAYOUT-35.md): With the animation kit on, every image step stopped: the actor ground check refused resident models with more than 8 frames
- [ANIMKIT-IMAGE-FORMATS-35](ANIMKIT-IMAGE-FORMATS-35.md): With the animation kit on, the image step stopped late on the kit's layout files: their format was unknown to the palette overlay
- [ANIMKIT-ITEM-TAG-FRAMES-35](ANIMKIT-ITEM-TAG-FRAMES-35.md): With the animation kit on, residents fought without their weapon and shield: the item tag tables had one row per kit sample, not per model frame, and the mover model had none
- [ARCHER-WAITS-UNDER-PLAYER-79](ARCHER-WAITS-UNDER-PLAYER-79.md): A skeleton archer that has no way to the player runs to the spot under him and stays, so the fight never ends
- [ARENA-RANGED-NO-AMMO-69](ARENA-RANGED-NO-AMMO-69.md): The combat playground's bow, crossbow and thrown fighters are out of ammunition at their first shot, though their records carry rounds
- [AW-20260928-05](AW-20260928-05.md): Dock guard misses approach interception
- [AW-20260929-01](AW-20260929-01.md): Player passes through town NPCs
- [AW25-10](AW25-10.md): Actor-contact failures stopped image assembly only after terrain
- [AZURA-SPIRIT-NO-FADE-72](AZURA-SPIRIT-NO-FADE-72.md): Azura's spirit at the end of the main quest is drawn solid: she does not fade in, and after the ending video she stands for nine seconds and then disappears at once
- [BALMORA-PEOPLE-FLOATING-65](BALMORA-PEOPLE-FLOATING-65.md): In Balmora several people stand in the air above the street, as in early versions
- [BARTER-SOLD-ITEM-LOST-58](BARTER-SOLD-ITEM-LOST-58.md): A thing the player sells to a merchant who does not stock it leaves the game instead of going into the merchants stock
- [BLIZZARD-NOT-A-STORM-68](BLIZZARD-NOT-A-STORM-68.md): A blizzard was not treated as a storm: no eye-shielding pose and a fixed drift for its snow
- [BUILD-ACTOR-SPEC-EMPTY-ROOMS-66](BUILD-ACTOR-SPEC-EMPTY-ROOMS-66.md): The image stage stopped on the actor spec check: the check did not read the room batch stage's new list of empty cells, so the one NPC of an empty Tribunal cell counted as missing
- [BUILD-ACTOR-SPEC-UNSPAWNABLE-67](BUILD-ACTOR-SPEC-UNSPAWNABLE-67.md): The actor spec check counted every actor table row outdoors as placed, also rows the game cannot spawn
- [BUILD-BAKE-FALLBACK-UNNAMED-73](BUILD-BAKE-FALLBACK-UNNAMED-73.md): The bake's fallback lines do not name the model, so the characters made with fallback geometry cannot be listed from a build
- [CAMERA-POV-TAP-LOST-36](CAMERA-POV-TAP-LOST-36.md): A Toggle POV (Tab) tap released before the next frame did not switch the view
- [CAMERA-THIRDPERSON-COMBAT-NPC-HIDDEN-36](CAMERA-THIRDPERSON-COMBAT-NPC-HIDDEN-36.md): In combat, switching to third person (Tab) hides the NPC you are fighting; it reappears back in first person
- [CAPTAIN-SCRIPT-LOCALS-NOT-KEPT-69](CAPTAIN-SCRIPT-LOCALS-NOT-KEPT-69.md): The census office captain's script values are not kept: his conversation's conditions on them always read zero and its results cannot set them
- [CENSUS-CAPTAIN-OUT-OF-PLACE-69](CENSUS-CAPTAIN-OUT-OF-PLACE-69.md): Sellus Gravius (chargen captain) stands at a different spot than before in the second Census and Excise Office building
- [CENSUS-GUARD-NO-PATH-TO-THIEF-65](CENSUS-GUARD-NO-PATH-TO-THIEF-65.md): A theft in the census office brings the guard only when he can walk to the player: across the table he cannot
- [CENSUS-NPC-NO-ATTACK-ANIM-65](CENSUS-NPC-NO-ATTACK-ANIM-65.md): The opening's people fight back with no attack animation
- [CHARGEN-BIRTHSIGN-REVIEW-58](CHARGEN-BIRTHSIGN-REVIEW-58.md): Character creation on the v0.0.58-dev5 image: the birthsign step jumps to the confirm box, the review sheet shows an empty name, and Questions is not greyed out without Morrowind.ini
- [CHIM-ACTOR-GROUNDING-POLICY-36](CHIM-ACTOR-GROUNDING-POLICY-36.md): A CHIM area outside the shipped towns stops at its chim-town stage: the NPC grounding policy lists only the shipped towns' NPCs, and the check runs 40 minutes into the build
- [CHIM-ACTOR-TABLE-BEFORE-FRAME-MAPS-48](CHIM-ACTOR-TABLE-BEFORE-FRAME-MAPS-48.md): The CHIM actor table was written before any frame map existed, so even town residents in it carry no frame-map position (built_rows_used 0)
- [COMBAT-ABOVE-BELOW-FLEE-SAME-FLOOR-75](COMBAT-ABOVE-BELOW-FLEE-SAME-FLOOR-75.md): Qorwynn in Indoranyon flees for a minute as if the player stood straight above or below him, while both are on one floor
- [COMBAT-ACTOR-EFFECTS-NOT-IN-BLOWS-69](COMBAT-ACTOR-EFFECTS-NOT-IN-BLOWS-69.md): An actor's Fortify and Damage effects on attributes and skills, and its Shield effect, do not count in the blows it deals and takes
- [COMBAT-ACTOR-VS-ACTOR-62](COMBAT-ACTOR-VS-ACTOR-62.md): A dialogue answer that sets two characters against each other does nothing: only fights with the player are carried out
- [COMBAT-ARMOUR-NEVER-WEARS-69](COMBAT-ARMOUR-NEVER-WEARS-69.md): Armour never wears in a fight, and the wear of an actor's weapon and shield is forgotten when the fight ends
- [COMBAT-BLOW-PASSES-NO-DISEASE-69](COMBAT-BLOW-PASSES-NO-DISEASE-69.md): A diseased creature's or person's blow never passes its disease on
- [COMBAT-DEAD-ACTOR-RELOAD-59](COMBAT-DEAD-ACTOR-RELOAD-59.md): A killed actor briefly starts combat when its scene loads again
- [COMBAT-DIFFICULTY-NOT-SCALED-69](COMBAT-DIFFICULTY-NOT-SCALED-69.md): There is no difficulty setting that scales the damage dealt and taken in melee
- [COMBAT-ELEMENTAL-SHIELD-NO-RETURN-DAMAGE-69](COMBAT-ELEMENTAL-SHIELD-NO-RETURN-DAMAGE-69.md): A fire, frost or lightning shield does not hurt the attacker who strikes its bearer
- [COMBAT-FLYER-FLEES-57](COMBAT-FLYER-FLEES-57.md): A cliff racer that turns hostile cannot reach the player and flees instead of diving to attack
- [COMBAT-KNOCKDOWN-AFTER-ARMOUR-69](COMBAT-KNOCKDOWN-AFTER-ARMOUR-69.md): A knockdown is decided on the damage left after armour instead of the damage before it
- [COMBAT-OPENING-BLOW-ALWAYS-CRITICAL-69](COMBAT-OPENING-BLOW-ALWAYS-CRITICAL-69.md): The player's first blow on any calm actor counts as a strike on an unaware target: critical damage and no evasion, without sneaking
- [COMBAT-PACK-SLOTS-57](COMBAT-PACK-SLOTS-57.md): In a pack of more than four hostiles the fifth never attacks: fallen fighters keep their combat slots
- [COMBAT-PLAYGROUND-CREATURE-HUMANOID-61](COMBAT-PLAYGROUND-CREATURE-HUMANOID-61.md): The combat playground group mode draws a cliff racer as a humanoid figure walking on the ground
- [COMBAT-RUN-ROOT-DRIFT-33](COMBAT-RUN-ROOT-DRIFT-33.md): Arena fighters' run frames carry the root's forward motion: the body slides ahead and snaps back each cycle
- [COMBAT-SHOT-POOL-FULL-SKIPS-68](COMBAT-SHOT-POOL-FULL-SKIPS-68.md): A ranged fighter's shot is skipped without a count when sixteen shots are already in flight
- [COMBAT-SUMMON-ALLY-62](COMBAT-SUMMON-ALLY-62.md): A summoned creature does not fight for the player: the fight has no side where one actor attacks another
- [COMPANION-NO-RUN-ANIM-33](COMPANION-NO-RUN-ANIM-33.md): The companion slides instead of walking or running, and mimic mode does not mirror the gait
- [CORPSE-CLOTHES-NOT-UPDATED-62](CORPSE-CLOTHES-NOT-UPDATED-62.md): Clothing, armour and held items taken from a body or a living actor stay drawn on it
- [CORPSE-NEEDS-FIGHT-SLOT-68](CORPSE-NEEDS-FIGHT-SLOT-68.md): A dead actor's body is not laid down when every fight slot holds a living fighter: the body is missing and cannot be searched
- [CORPSE-SINKS-INTO-GROUND-70](CORPSE-SINKS-INTO-GROUND-70.md): A Dark Brotherhood assassin killed outdoors lies mostly under the ground
- [CORPSE-WEAPON-GONE-AFTER-FIGHT-69](CORPSE-WEAPON-GONE-AFTER-FIGHT-69.md): A fallen fighter's weapon disappears from its hand when its fight slot is given up or the area loads again
- [CREATURE-ARCHER-NO-DAMAGE-OUT-OF-ROUNDS-69](CREATURE-ARCHER-NO-DAMAGE-OUT-OF-ROUNDS-69.md): A creature with a bow that runs out of rounds fights on with no damage: its own attacks are zeroed
- [CREATURE-ARMED-SWINGS-HANDTOHAND-69](CREATURE-ARMED-SWINGS-HANDTOHAND-69.md): An armed creature swings the hand-to-hand chop instead of its weapon's attack, so a skeleton champion with axe and shield seems to strike with its shield in both hands
- [CREATURE-ATTACK-PICTURE-DAMAGE-APART-69](CREATURE-ATTACK-PICTURE-DAMAGE-APART-69.md): A creature's shown attack and the attack whose damage lands are chosen separately, and every attack takes the first attack's timing
- [CREATURE-BAKE-NIF-UNSUPPORTED-47](CREATURE-BAKE-NIF-UNSUPPORTED-47.md): The creature bake refuses 14 of the 39 creature meshes the outdoor world can show, the cliff racer, the rat, the guar and the nix-hound among them
- [CREATURE-BONES-OVER-MAX-54](CREATURE-BONES-OVER-MAX-54.md): Four creature meshes have more bones than AW_SKEL_MAX_BONES (64): 67, 84, 69 and 74
- [CREATURE-BOX-NOT-OWN-MODEL-69](CREATURE-BOX-NOT-OWN-MODEL-69.md): A creature collides in a box of a person's width, not in the box of its own model, so the player can walk into the drawn flank of a wide creature and combat reads a person's height
- [CREATURE-COMBAT-ANIM-GROUPS-54](CREATURE-COMBAT-ANIM-GROUPS-54.md): A creature does not use its own animation groups in a fight
- [CREATURE-COMBAT-FRAMES-MISSING-61](CREATURE-COMBAT-FRAMES-MISSING-61.md): In a fight the ancestor ghost asks its model for frames it does not have: "No such frame" fills the console
- [CREATURE-COMBAT-WEAPON-54](CREATURE-COMBAT-WEAPON-54.md): A creature's carried weapon is not drawn in combat
- [CREATURE-DAGOTH-UR-ABSENT-52](CREATURE-DAGOTH-UR-ABSENT-52.md): Dagoth Ur and the Heart of Lorkhan are not in their rooms: the room creature list never named them, so Akulakhan s Chamber has neither
- [CREATURE-DUPLICATE-SPAWN-WARP-68](CREATURE-DUPLICATE-SPAWN-WARP-68.md): A wilderness mudcrab turns into several copies that stand inside each other and jump between positions; the combat music keeps playing after they are dead
- [CREATURE-EXPANSION-62](CREATURE-EXPANSION-62.md): The creatures of Tribunal and Bloodmoon are not in the game: 136 creature records, their 491 placements and 1,126 levelled creature points
- [CREATURE-FLOATING-SHALK-64](CREATURE-FLOATING-SHALK-64.md): Shalks on Azura's Coast hang high in the air
- [CREATURE-HIT-CHANCE-STEALTH-VALUE-69](CREATURE-HIT-CHANCE-STEALTH-VALUE-69.md): A creature's chance to hit is worked out from its Stealth value where the original uses its Combat value
- [CREATURE-NETCH-BULL-LEG-REDUCED-58](CREATURE-NETCH-BULL-LEG-REDUCED-58.md): The netch bull's reduced model loses a long stretch of one leg (up to 20 units from the source surface)
- [CREATURE-NIXHOUND-HUMAN-MOVES-67](CREATURE-NIXHOUND-HUMAN-MOVES-67.md): A nix-hound moves like a person and attacks with a weapon swing, and its model looks wrong
- [CREATURE-OWN-TABLE-NO-ITEM-BONES-69](CREATURE-OWN-TABLE-NO-ITEM-BONES-69.md): Armed creatures with their own skeleton lose the weapon and shield bones when their animation table is built
- [CREATURE-RACER-BODY-ABOVE-POSITION-69](CREATURE-RACER-BODY-ABOVE-POSITION-69.md): A cliff racer's body is drawn 50 to 90 units above the point it is placed at, so a view aimed at the racer shows only a thin line hanging below it
- [CREATURE-RACER-DRAWN-TINY-57](CREATURE-RACER-DRAWN-TINY-57.md): The cliff racer is drawn many times too small: a dark speck the size of a bird while its hit box is a full cliff racer
- [CREATURE-RACER-MESH-SPIKE-58](CREATURE-RACER-MESH-SPIKE-58.md): The cliff racer's model is drawn broken: the wings do not join the body, the parts sit apart, and a long spike runs far below
- [CREATURE-SCALE-KEYS-54](CREATURE-SCALE-KEYS-54.md): The Heart of Lorkhan beats by a scale key, and the skeletal animation table format holds no scale
- [CREATURE-SCALE-NOT-HELD-66](CREATURE-SCALE-NOT-HELD-66.md): A creature record's own size (scale) is not carried by the build
- [CREATURE-SHIELD-NEVER-BLOCKS-69](CREATURE-SHIELD-NEVER-BLOCKS-69.md): A creature that carries a shield never blocks with it
- [CREATURE-SHIELD-ON-STRIKING-HAND-69](CREATURE-SHIELD-ON-STRIKING-HAND-69.md): An armed creature with a shield swings its shield in the striking hand and its weapon is not seen (the skeleton champion)
- [CREATURE-SUMMONED-62](CREATURE-SUMMONED-62.md): The 16 creatures that summoning spells call up are not built: a summoning has no creature to show
- [CREATURE-TABLE-ROOT-TRAVEL-67](CREATURE-TABLE-ROOT-TRAVEL-67.md): A creature whose root bone is not named Bip01 keeps its walk and run travel in its own animation table: its drawn poses are coarse and it is drawn away from its place
- [DAGOTH-IDLE-BASE-CHECK-66](DAGOTH-IDLE-BASE-CHECK-66.md): The image stage stopped on Dagoth Ur: its actor-frames check took his idle at frames 30 to 37 for a fault, though his map entity loops exactly that span
- [DAGOTH-UR-CAVERN-VANISHES-72](DAGOTH-UR-CAVERN-VANISHES-72.md): Dagoth Ur moves past the player and disappears from the Facility Cavern after his greeting
- [DAGOTH-UR-NO-ANIMATIONS-65](DAGOTH-UR-NO-ANIMATIONS-65.md): Dagoth Ur in Akulakhan's Chamber has no running and no attack animations
- [DAGOTH-UR-NO-ATTACK-NO-FOLLOW-75](DAGOTH-UR-NO-ATTACK-NO-FOLLOW-75.md): In Akulakhan's Chamber Dagoth Ur does not attack the player and does not follow the player onto the bridge to the Heart
- [DANCER-OWN-ANIM-IGNORED-53](DANCER-OWN-ANIM-IGNORED-53.md): The Suran dancers only idle: an NPC's own animation file (anim_dancingGirl.nif) was ignored by the skeletal actors
- [DEAD-BODY-NO-SLOT-READS-ALIVE-74](DEAD-BODY-NO-SLOT-READS-ALIVE-74.md): A dead character can be treated as alive once its fight has ended
- [DEAD-CREATURES-PRESSED-FLAT-79](DEAD-CREATURES-PRESSED-FLAT-79.md): Dead humanoid creatures are drawn squashed: a skeleton lying dead is a thin sheet with only its skull in the right place
- [DIALOGUE-FIGHT-DISPOSITION-57](DIALOGUE-FIGHT-DISPOSITION-57.md): Requested: disposition drives combat as in the original: a low-disposition NPC turns hostile (effective Fight from disposition), Taunt can start a fight
- [DIALOGUE-TEXT-LINKS-57](DIALOGUE-TEXT-LINKS-57.md): Requested: topic names inside an answer are plain text; the original draws them as blue links that ask about the topic
- [DIALOGUE-WINDOW-LAYOUT-57](DIALOGUE-WINDOW-LAYOUT-57.md): Requested: the dialogue window has no disposition bar, no Persuasion and no service entries, as the original has
- [DREMORA-JOINTS-APART-78](DREMORA-JOINTS-APART-78.md): The Dremora is drawn with its joints apart while it fights
- [DREMORA-SKELETAL-LOST-76](DREMORA-SKELETAL-LOST-76.md): The Dremora lost its full animated model: the new effect-part bake refused models on the shared humanoid table, so it fell back to a coarse model with fewer frames and more open seams
- [ESCORT-LEFT-AT-REGION-CROSSING-76](ESCORT-LEFT-AT-REGION-CROSSING-76.md): An escort is left behind at the border of an area map and never reaches its destination
- [ESSENTIAL-DEATH-MESSAGE-66](ESSENTIAL-DEATH-MESSAGE-66.md): The essential character death message is shown only for deaths in a fight
- [EVERY-RESIDENT-SAVED-AS-HURT-74](EVERY-RESIDENT-SAVED-AS-HURT-74.md): Leaving a place records every character in it as hurt and moved, even when nothing happened to them
- [FARGOTH-STANDING-NO-LAYOUT-66](FARGOTH-STANDING-NO-LAYOUT-66.md): Fargoth's and the opening Imperial guard's standing models carry no animation layout
- [FIGHT-RELEASE-LOSES-LAST-BLOW-74](FIGHT-RELEASE-LOSES-LAST-BLOW-74.md): A blow landed in the same moment a fight ends can be lost from the character's health
- [FIGHT-START-HEALS-HURT-RESIDENT-74](FIGHT-START-HEALS-HURT-RESIDENT-74.md): A fight started by a blow, a shot, a spell or being seen starts a hurt character at full health, so earlier damage is lost
- [FIGHTER-DROPS-OFF-BRIDGE-FAR-78](FIGHTER-DROPS-OFF-BRIDGE-FAR-78.md): An enemy on a bridge who notices the player from far away drops through the bridge and ends up on the ground below it
- [FOLLOW-DISTANCE-FROM-PLAYER-MIDDLE-74](FOLLOW-DISTANCE-FROM-PLAYER-MIDDLE-74.md): Someone following the player halts about 20 units too close, as the gap is taken from their feet up to the centre of the player's body
- [FOLLOW-DISTANCE-NARROWER-THAN-ORIGINAL-76](FOLLOW-DISTANCE-NARROWER-THAN-ORIGINAL-76.md): A follower stops closer to the one it follows than in the original: about 152 game units instead of 256 for a person following a person, and later followers keep no extra space
- [FOLLOW-FINAL-POINT-MAP-UNITS-76](FOLLOW-FINAL-POINT-MAP-UNITS-76.md): A follow with a final point that starts in a room or crosses an area map never ends at its point outdoors
- [FOLLOW-POINT-ENDS-IN-ROOM-76](FOLLOW-POINT-ENDS-IN-ROOM-76.md): A follow with a final point and no cell ends at the point inside a room
- [FOLLOW-START-SIGHT-FROM-FEET-74](FOLLOW-START-SIGHT-FROM-FEET-74.md): The sight check that starts a follow package runs from the follower's feet, not its eyes: a low obstacle can stop the follow
- [FOLLOWER-FIRST-BLOW-HOSTILE-74](FOLLOWER-FIRST-BLOW-HOSTILE-74.md): A follower turns hostile at the first accidental blow
- [FOLLOWERS-OF-FOLLOWERS-LEFT-AT-DOOR-76](FOLLOWERS-OF-FOLLOWERS-LEFT-AT-DOOR-76.md): A follower's own follower stays behind when the player goes through a door
- [FP-TORCH-OUT-OF-HAND-67](FP-TORCH-OUT-OF-HAND-67.md): In first person a held torch floats away from the left hand: a regression, the torch was held in the hand before
- [GAENOR-ATTACKS-AT-START-67](GAENOR-ATTACKS-AT-START-67.md): Two Gaenors, one of them at level 50, attack a new player in the Temple Courtyard
- [GETRESIST-ABILITIES-LEFT-OUT-74](GETRESIST-ABILITIES-LEFT-OUT-74.md): GetResistFire, GetResistFrost and the other resistance functions leave out an actor's always-active spells, so a Nord reads Resist Frost 0
- [GUARD-ORDER-DEAD-SPAWNED-TARGET-72](GUARD-ORDER-DEAD-SPAWNED-TARGET-72.md): Guards who helped kill a creature brought in by the debug spawn command start a fight against its body again every second
- [GUARD-PURSUIT-ENDS-FAR-AFTER-SEEN-PICK-75](GUARD-PURSUIT-ENDS-FAR-AFTER-SEEN-PICK-75.md): A guard marked as pursuing after a seen lockpick try sometimes walks away and never reaches the player
- [GUARD-STUCK-FACING-WALL-70](GUARD-STUCK-FACING-WALL-70.md): A guard in Seyda Neen stands stuck facing a house wall by its door
- [GUARD-WALK-REGRESSION-62](GUARD-WALK-REGRESSION-62.md): The guard at the start turns on the spot on his way to his post beside the door and then stands in the player's route into the Census and Excise Office
- [GUARDS-FIGHT-EACH-OTHER-65](GUARDS-FIGHT-EACH-OTHER-65.md): Two guards who come after the player in Seyda Neen start fighting each other
- [HAIR-CHECK-ACTOR-GROUND-1999-54](HAIR-CHECK-ACTOR-GROUND-1999-54.md): The actor ground check still refused skeletal models past 1,999 vertices
- [HALLOWEEN-SCENE-53](HALLOWEEN-SCENE-53.md): Requested: a Halloween scene by 31 October: the game's skeletons, Desele's dancers and Dagoth Ur dance on the animation stage to a beat
- [HEART-EFFECT-SHELLS-OPAQUE-64](HEART-EFFECT-SHELLS-OPAQUE-64.md): The Heart of Lorkhan is baked with its fire shield and its hidden death glows as opaque skin, so the heart itself is covered and its own texture is not seen
- [HEART-OF-LORKHAN-FOLLOWS-DAGOTH-65](HEART-OF-LORKHAN-FOLLOWS-DAGOTH-65.md): In Akulakhan's Chamber the Heart of Lorkhan leaves its place and follows Dagoth Ur to attack the player
- [HEART-SWINGS-AFTER-DAGOTH-DEAD-72](HEART-SWINGS-AFTER-DAGOTH-DEAD-72.md): After Dagoth Ur is killed, a weapon swing is heard by the Heart of Lorkhan and the player is pushed aside
- [HELD-ITEM-TABLE-FULL-69](HELD-ITEM-TABLE-FULL-69.md): After a session has met 64 different armed actor models, the actors met after them draw no weapon, shield or carried torch
- [HELD-MODEL-GAPS-54](HELD-MODEL-GAPS-54.md): 17 of 65 shields have no held model
- [HELD-WEAPON-WRONG-MODEL-62](HELD-WEAPON-WRONG-MODEL-62.md): An actor's held weapon is drawn with another actor's model after the opening is skipped
- [HLAALU-GUARD-SPIKES-DETACHED-73](HLAALU-GUARD-SPIKES-DETACHED-73.md): The spikes of the Hlaalu guards' armour are drawn apart from the body, with gaps between them and the shoulders
- [INTERIOR-CREATURES-MISSING-41](INTERIOR-CREATURES-MISSING-41.md): No creature is placed in any interior: the resident stage takes NPC records only, so the demigod Vivec is missing from his palace
- [INTRO-DOCK-GUARD-BLOCKS-DOOR-62](INTRO-DOCK-GUARD-BLOCKS-DOOR-62.md): Opening: the dock guard turns on the spot on his way to the Census and Excise Office and stops in the doorway
- [INVENTORY-PREVIEW-BAKED-BODY-59](INVENTORY-PREVIEW-BAKED-BODY-59.md): Inventory preview draws the race's baked body with its own outfit, not what the player wears
- [KHAJIIT-STICK-LEGS-73](KHAJIIT-STICK-LEGS-73.md): Khajiit characters are drawn with legs much thinner than the original's
- [LEVELLED-NOTHING-NEVER-ROLLED-AGAIN-71](LEVELLED-NOTHING-NEVER-ROLLED-AGAIN-71.md): A levelled creature point that rolled nothing never rolls again, and with the fixed roll numbers the same points stay empty in every game: about half of the wild's levelled creatures are never met
- [LOOKBOOK-CLIFF-RACER-NOT-ENFORCED-72](LOOKBOOK-CLIFF-RACER-NOT-ENFORCED-72.md): The cliff racer's confirmed whole model is not protected by a running check, so a change to the creature bake can break it again unnoticed
- [MAGIC-DISPEL-NO-EFFECT-72](MAGIC-DISPEL-NO-EFFECT-72.md): Dispel lands on its target but takes no spell away
- [MAGIC-FIGHT-FLEE-EFFECTS-NONE-72](MAGIC-FIGHT-FLEE-EFFECTS-NONE-72.md): Calm, Frenzy, Demoralize, Rally and Turn Undead land on a person or creature and change nothing: a calmed enemy fights on, a frenzied one does not attack
- [MAGIC-SHIELD-NOT-IN-FLEE-RATING-72](MAGIC-SHIELD-NOT-IN-FLEE-RATING-72.md): A fighter's Shield effect counts in the blows it takes but not in the weapon rating it weighs against fleeing, so a shielded fighter flees sooner than in the original
- [MERCHANT-ITEM-CAP-58](MERCHANT-ITEM-CAP-58.md): An actor keeps only 12 item changes, so a merchant refuses the thirteenth kind of item sold to it
- [MOURNHOLD-RESIDENTS-NOT-WALKING-69](MOURNHOLD-RESIDENTS-NOT-WALKING-69.md): Mournhold's district residents with a wander package are not seen walking in the residents' census
- [MWSCRIPT-INSTANCE-TABLE-FULL-CACHE-OFF-58](MWSCRIPT-INSTANCE-TABLE-FULL-CACHE-OFF-58.md): With the CHIM cache turned off for one start, the game reports its script instance table full and then freezes with a message box up
- [NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74](NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74.md): A person sent walking by a script can stop short and never finish the walk, so a quest step that waits for the arrival never comes (Mehra Milo in the Library of Vivec)
- [NPC-ANIM-IDLE-ONLY-33](NPC-ANIM-IDLE-ONLY-33.md): NPCs have only an 8-frame idle: walking, running, swimming, hit and death are not animated
- [NPC-ANIMATION-OFFSET-40](NPC-ANIMATION-OFFSET-40.md): Simplified actor vertices keep a fixed offset while limbs rotate
- [NPC-ATTACK-ANIMS-MISSING-65](NPC-ATTACK-ANIMS-MISSING-65.md): Most creatures play only six baked animation groups: no knockdown, spell cast, second or third attack
- [NPC-BAKE-FALLBACK-62](NPC-BAKE-FALLBACK-62.md): Characters the new seam and floor bake cannot fit in the alias budget are baked a second time with the v0.0.62-dev1 body rules
- [NPC-BAKE-VERTEX-32](NPC-BAKE-VERTEX-32.md): NPC resident baking can exceed the alias vertex budget
- [NPC-BOW-RIGHT-HAND-69](NPC-BOW-RIGHT-HAND-69.md): A bow carried by a person or creature is placed on the right hand: the original attaches a bow to the left hand's weapon bone
- [NPC-CARRIED-LIGHTS-ONLY-GUARDS-69](NPC-CARRIED-LIGHTS-ONLY-GUARDS-69.md): Only guards carry a light, only the standard torch, never indoors, and at most two are lit at once
- [NPC-CAST-MAGICKA-NOT-PAID-66](NPC-CAST-MAGICKA-NOT-PAID-66.md): A fighter's spell costs it no magicka: the cast's payment names the wrong stat
- [NPC-CHASE-SINKS-UNDER-WATER-72](NPC-CHASE-SINKS-UNDER-WATER-72.md): A person chasing the player into the sea goes under the surface, about 137 units below a player who walks on the water, and then gives up the chase
- [NPC-CONVERSATION-FACING-23](NPC-CONVERSATION-FACING-23.md): NPCs do not turn to face the player in conversation
- [NPC-DAGOTH-BODY-DECIMATION-33](NPC-DAGOTH-BODY-DECIMATION-33.md): Dagoth Ur's body is decimated; his whole model exceeds the alias ceiling
- [NPC-FACE-POINTS-WOBBLE-IN-IDLE-72](NPC-FACE-POINTS-WOBBLE-IN-IDLE-72.md): During the idle animation the points of a character's face move against each other: the nose appears to slide across the face
- [NPC-FACE-TEXTURE-BROKEN-BALMORA-73](NPC-FACE-TEXTURE-BROKEN-BALMORA-73.md): In Balmora, Dralsea Arethi's head is drawn without her face: a pale, streaked surface where the face texture should be
- [NPC-FEMALE-SKELETON-33](NPC-FEMALE-SKELETON-33.md): Female humans are posed on the male skeleton file (base_anim.nif), the original uses base_anim_female.nif
- [NPC-FLAT-PANEL-BESIDE-HEAD-72](NPC-FLAT-PANEL-BESIDE-HEAD-72.md): A flat dark square panel stands out beside an Imperial woman's ear in the model gallery
- [NPC-FOLLOW-FLOORS-33](NPC-FOLLOW-FLOORS-33.md): The test companion cannot find stairs to another floor of an interior; it is placed beside the player after 6 seconds
- [NPC-GREETINGS-LIBRARY-MUTE-48](NPC-GREETINGS-LIBRARY-MUTE-48.md): NPCs placed by the actor library had no greeting, and every NPC said only part of its voice vocabulary
- [NPC-HAIR-BACK-MISSING-53](NPC-HAIR-BACK-MISSING-53.md): Some Suran dancers have no hair at the back of the head
- [NPC-HAIR-COLOUR-NOT-DRAWN-73](NPC-HAIR-COLOUR-NOT-DRAWN-73.md): Some characters' hair is not drawn: the top of the head shows bare skin where the original has red or dark hair, and a white crest is cut down to a spike
- [NPC-HEAD-DECIMATION-33](NPC-HEAD-DECIMATION-33.md): NPC heads decimated into unrecognisable faces
- [NPC-HEAD-NECK-JOIN-DEV6-REBAKE-73](NPC-HEAD-NECK-JOIN-DEV6-REBAKE-73.md): After the v0.0.73-dev6 face rebake, some characters' heads do not join their bodies: Mistress Brara Morvayn's head and collar float above her robe, and Hamvir's head is drawn as a cone with no neck
- [NPC-HEAD-STARVED-WHOLE-HAIR-54](NPC-HEAD-STARVED-WHOLE-HAIR-54.md): With whole hair some heads got only 28 to 52 triangles: Dark Elf women in robes
- [NPC-IDLE-ONLY-ANIM-33](NPC-IDLE-ONLY-ANIM-33.md): NPCs play only their idle animation: no walking, running, turning or other animation groups
- [NPC-IDLE-TRACK-PLAYER-67](NPC-IDLE-TRACK-PLAYER-67.md): Requested: an idle character turns its head and body slowly towards the player and follows the player's movements (the dock guard in the opening, the clerk of the Census and Excise Office)
- [NPC-NEAR-SKIN-TEXELS-33](NPC-NEAR-SKIN-TEXELS-33.md): Original-head models had blurrier bodies than the budget model
- [NPC-NO-RUN-ANIM-35](NPC-NO-RUN-ANIM-35.md): Companions and hostile NPCs walk but never run, and the walk looks wrong: release residents had only idle frames
- [NPC-NO-SPELLCASTING-65](NPC-NO-SPELLCASTING-65.md): Hostile characters never cast spells in a fight
- [NPC-ORDINATOR-APPEARANCE-39](NPC-ORDINATOR-APPEARANCE-39.md): Vivec Hlaalu Ordinator has an unhelmeted Fargoth-like appearance
- [NPC-PATH-FLOOD-SEEN-BEFORE-STEP-75](NPC-PATH-FLOOD-SEEN-BEFORE-STEP-75.md): The followers' path search marks a spot as visited before checking the step to it, so a route through another neighbour at a different height can be missed
- [NPC-RECIPE-FILES-ROOM-HELD-60](NPC-RECIPE-FILES-ROOM-HELD-60.md): With the earlier recipe files, a room's table stays held outdoors and the town's own cells are not read
- [NPC-RECIPE-HELMET-AS-HEAD-72](NPC-RECIPE-HELMET-AS-HEAD-72.md): A resident's parts recipe names its helmet as its head, so a body without its helmet would be drawn with the race's first face and hair
- [NPC-ROW-SHARED-APPEARANCE-IGNORED-73](NPC-ROW-SHARED-APPEARANCE-IGNORED-73.md): Per-character reduction method rows and forced rebakes take effect only on the first record of a shared NPC appearance
- [NPC-SPEAR-ATTACK-REGRESSION-39](NPC-SPEAR-ATTACK-REGRESSION-39.md): Seyda Neen guard spear attack animation is missing in first-person view
- [NPC-STORY-DISABLED-AT-START-42](NPC-STORY-DISABLED-AT-START-42.md): Story NPCs the original disables at the start (the twelve town Dreamers, the Dreamer Prophet) stand in the world from the first minute
- [NPC-TALK-MOUTH-STILL-69](NPC-TALK-MOUTH-STILL-69.md): Socucius Ergalla (chargen class) no longer moves his mouth while his voice lines play in the Census and Excise Office
- [NPC-TALK-POSES-ONLY-OPENING-69](NPC-TALK-POSES-ONLY-OPENING-69.md): Only the eight hand-built characters of the opening move their mouths when they speak; every other voiced character, built on the shared body model, has no mouth shapes
- [NPC-TORCH-NOT-PUT-AWAY-69](NPC-TORCH-NOT-PUT-AWAY-69.md): A torch carrier keeps its torch in the shield hand in a fight with a shield or a two-handed weapon, and under water
- [NPC-VOICE-NONASCII-IDS-48](NPC-VOICE-NONASCII-IDS-48.md): Two Orc NPCs with accented letters in their record ids are left out of the voice table and stay silent
- [NPC-VOICE-TABLE-ADDONS-54](NPC-VOICE-TABLE-ADDONS-54.md): The 368 Tribunal and Bloodmoon NPCs have no voices
- [NPC-WALK-RUBBERBAND-69](NPC-WALK-RUBBERBAND-69.md): Walking residents in Seyda Neen (Indrele Rathryon, Eldafire) move forward and then snap back, again and again
- [NPC-WANDER-NOT-EXECUTED-35](NPC-WANDER-NOT-EXECUTED-35.md): Residents stand still: the original's Wander AI packages (radius, duration, idles) are decoded but not executed
- [NPC-WEAPON-GRIP-WRONG-69](NPC-WEAPON-GRIP-WRONG-69.md): NPCs do not hold their weapons in their hands while attacking: the weapon floats beside the body (a battle axe, a knife)
- [NPC-WEAPON-MESH-33](NPC-WEAPON-MESH-33.md): NPCs hold no weapons or shields; combat uses them unseen
- [NPC-WEREWOLF-FIGHTS-ARMED-68](NPC-WEREWOLF-FIGHTS-ARMED-68.md): A character turned into a werewolf by a script is drawn holding nothing but still uses its own weapon and spells in a fight
- [NPC-WEREWOLF-NO-MODEL-66](NPC-WEREWOLF-NO-MODEL-66.md): The werewolf NPCs of Bloodmoon get no model: their hair part has no attached geometry
- [NPC-WEREWOLF-TALK-OFFERED-68](NPC-WEREWOLF-TALK-OFFERED-68.md): The use key offers to talk to a character that a script has turned into a werewolf
- [OPENING-PEOPLE-STAND-IN-OLD-BAKED-MODEL-69](OPENING-PEOPLE-STAND-IN-OLD-BAKED-MODEL-69.md): The opening's eight people stand in a separate 21-frame model: no weapon or shield shown until a fight, no idle variants or turns, no footsteps, no run, hit or death of their own
- [OPENING-PROTOTYPE-MODELS-SHIPPED-UNUSED-69](OPENING-PROTOTYPE-MODELS-SHIPPED-UNUSED-69.md): Four prototype actor models of the first Seyda Neen build are still baked and shipped although no map places them
- [OPENING-SHIP-DOCK-ACTORS-ROLE-EXCLUDED-69](OPENING-SHIP-DOCK-ACTORS-ROLE-EXCLUDED-69.md): The five people of the prison ship and the Seyda Neen dock cannot be talked to, show no name, never greet or speak an idle line, and run no behaviour of their own
- [OPENING-SHIP-DOCK-SCRIPTS-HAND-ACTED-69](OPENING-SHIP-DOCK-SCRIPTS-HAND-ACTED-69.md): The prison ship's and the dock's people are acted by hand-written opening code instead of their own scripts: fixed-speed walks with eight frames, lines from separate files, hidden by role instead of the script's Disable
- [OUTDOOR-CORPSE-NEIGHBOUR-JOIN-67](OUTDOOR-CORPSE-NEIGHBOUR-JOIN-67.md): The dead bodies the original places outdoors show only when the player arrives in their cell, never when their cell joins around the player
- [OUTDOOR-CREATURES-HOME-CELL-67](OUTDOOR-CREATURES-HOME-CELL-67.md): The cell the player arrives in has none of its levelled creatures: the window's home frame never joins the actor table
- [OUTDOOR-DEAD-BODY-GONE-66](OUTDOOR-DEAD-BODY-GONE-66.md): An outdoor body is gone at once on a later visit: it cannot be looted after leaving
- [OUTER-HULL-NO-CLEARANCE-72](OUTER-HULL-NO-CLEARANCE-72.md): The outer-hull check passes a reduced garment whose sleeve lies inside the arm under it: the common robe reduced to 336 triangles as one welded surface passes, while most of the forearm and hand lie outside its narrower sleeves
- [PICKUP-E-OWNED-NO-TAKE-58](PICKUP-E-OWNED-NO-TAKE-58.md): On the v0.0.58-dev5 image the activate key on an aimed owned item (the Census Office Quill Pen, red name, red E: Steal) takes nothing; it is not in the inventory after a save and reload
- [PIER-GUARD-WALKS-INTO-DOOR-65](PIER-GUARD-WALKS-INTO-DOOR-65.md): After the race choice the dock guard walks against the office door for about half a minute before stepping aside
- [PLAGUE-WOLF-CROWD-SOLSTHEIM-72](PLAGUE-WOLF-CROWD-SOLSTHEIM-72.md): Seven "Plague Wolf" creatures attack together on the Isinfier Plains of Solstheim, more than the original places there
- [PLAYER-3P-GAUNTLET-WRIST-AT-CAP-71](PLAYER-3P-GAUNTLET-WRIST-AT-CAP-71.md): In third person the Fist of Randagulf gauntlets stand about 2.2 units off an Orc man's forearm, and the left Wraithguard about 2.15 off a Breton man's wrist
- [PLAYER-3P-GLOVE-PART-OVER-CAP-71](PLAYER-3P-GLOVE-PART-OVER-CAP-71.md): Two gloves draw their third-person hands with 45 to 60 triangles, over the 32 the builder allows a hand
- [PLAYER-3P-HAND-SEAMS-DETACHED-70](PLAYER-3P-HAND-SEAMS-DETACHED-70.md): In third person the player's hands are drawn apart from the arms: a gap shows at both wrists
- [PLAYER-BODY-THIRD-PERSON-GEAR-59](PLAYER-BODY-THIRD-PERSON-GEAR-59.md): Third-person view: the assembled player body shows no worn clothes or armour, and the shield is not drawn
- [PLAYER-FP-BODY-SEAMS-UMBRA-78](PLAYER-FP-BODY-SEAMS-UMBRA-78.md): Visible seams in the player's body while the Umbra sword is held
- [PLAYER-GAIT-RATE-VELOCITY-STEPS-69](PLAYER-GAIT-RATE-VELOCITY-STEPS-69.md): The third-person body's walk, run and sneak play a little too slowly: the body reads the player's speed in steps of 16 units
- [PLAYER-ROBE-RUN-ANIM-67](PLAYER-ROBE-RUN-ANIM-67.md): With a robe on, the player's run animation does not play in third person
- [PLAYER-ROBE-WAIST-SEAM-67](PLAYER-ROBE-WAIST-SEAM-67.md): With a robe on, the third-person player body shows a cut at the waist: the robe's skirt and the upper body do not join
- [PLAYER-SPELL-CAP-58](PLAYER-SPELL-CAP-58.md): The player can hold only 8 spell changes, so a ninth bought spell is refused
- [PLAYER-VANITY-WALK-STUCK-67](PLAYER-VANITY-WALK-STUCK-67.md): After the idle vanity camera starts, the player's walk and run animations stop in third person until the next map load
- [PLAYER-WALK-PLAYS-RUN-GROUP-69](PLAYER-WALK-PLAYS-RUN-GROUP-69.md): A fast walker plays the run animation: the walk or run animation is chosen by the speed, not by whether the character runs
- [PLAZA-FABRICANTS-LIVE-AT-START-67](PLAZA-FABRICANTS-LIVE-AT-START-67.md): Plaza Brindisi Dorom holds the fabricants of a later quest from the start of a new game, one ready to attack on sight
- [RANDOM-SPAWN-IDLE-63](RANDOM-SPAWN-IDLE-63.md): Creatures from the Ghostgate random spawn stand idle next to the player instead of attacking
- [RANGED-ROUNDS-READ-ONCE-69](RANGED-ROUNDS-READ-ONCE-69.md): A ranged fighter reads its rounds once a fight: rounds taken from it or given to it during the fight are not counted, and out of rounds it never takes its bow up again
- [RESIDENT-ANIM-BYTE-BUDGET-48](RESIDENT-ANIM-BYTE-BUDGET-48.md): A room resident whose animation kit model is over the alias byte budget at every rung stopped the whole room stage (ienas nadus)
- [RESIDENT-DEATH-TEST-HEALTH-74](RESIDENT-DEATH-TEST-HEALTH-74.md): Script functions and the residents' reset take every living town resident for dead, because they read a health value residents do not carry
- [ROBE-RING-RIGHT-HAND-72](ROBE-RING-RIGHT-HAND-72.md): With a common robe on, a sharp ring shows around the player's right hand where the sleeve ends
- [ROOM-ACTORS-NO-ROW-72](ROOM-ACTORS-NO-ROW-72.md): Nine actors placed in rooms are in no room's actor table
- [ROOM-LEVELLED-INTRO-ROOMS-62](ROOM-LEVELLED-INTRO-ROOMS-62.md): Addamasartus and Tharys Ancestral Tomb have no levelled creatures: the intro scene converts their rooms without the levelled creature points
- [ROOM-NPC-DEFERRED-VIVEC-66](ROOM-NPC-DEFERRED-VIVEC-66.md): Two interior NPCs of Vivec are not placed: one in the Telvanni Mage room, one in The Lizard's Head
- [ROOM-PLACED-CORPSES-NOT-SPAWNED-68](ROOM-PLACED-CORPSES-NOT-SPAWNED-68.md): Creatures the game places dead in rooms (skeletons, dead scamps, scribs, centurions, the Hall of Ministry's dead rat) are never spawned, so their bodies are missing
- [ROOM-RESIDENTS-NO-FIT-48](ROOM-RESIDENTS-NO-FIT-48.md): 19 batch room residents have no spot their room's collision supports: slopes, a rope bridge's hull, no floor in reach
- [SCRIB-NO-ATTACK-65](SCRIB-NO-ATTACK-65.md): A scrib walks its path but never attacks the player on its own
- [SCRIPT-GETDISTANCE-READS-SHORT-74](SCRIPT-GETDISTANCE-READS-SHORT-74.md): Script distance checks read slightly short
- [SCRIPT-PLACED-ACTOR-NO-RECORD-PACKAGE-69](SCRIPT-PLACED-ACTOR-NO-RECORD-PACKAGE-69.md): A person or creature a script places, or a spell summons, stands still: it gets no wander behaviour of its record
- [SEAM-CASES-METHODS-OPEN-72](SEAM-CASES-METHODS-OPEN-72.md): Methods 5 and 6 close one of four NPC seam cases: method 6 passes Nelmyne Andules at 1,424 triangles but keeps today's model for the Imperial Guard, the Redoran guard and Ondi; method 5 is refused for the Imperial Guard and leaves the others open or thinner
- [SEYDA-GUARDS-BUNCH-AROUND-RESIDENT-73](SEYDA-GUARDS-BUNCH-AROUND-RESIDENT-73.md): Two of Seyda Neen's guards stand pressed together back to back, and later stay clustered around a resident, instead of keeping their own rounds
- [SHOT-STRAY-ACTOR-NO-DAMAGE-70](SHOT-STRAY-ACTOR-NO-DAMAGE-70.md): A shot that meets an actor who is not in any fight stops there without hurting it
- [SHOT-UNAWARE-MELEE-CRITICAL-70](SHOT-UNAWARE-MELEE-CRITICAL-70.md): A shot of the player on an unaware actor takes the four times critical multiplier of a blow, and on an unaware actor that is down both multipliers
- [SKEL-ANIM-STAGE-52](SKEL-ANIM-STAGE-52.md): Requested: a MiniWind animation stage where NPCs of Seyda Neen and Balmora run every action from the shared table, nothing baked
- [SKEL-BUDGET-SHAPES-52](SKEL-BUDGET-SHAPES-52.md): A skeletal resident with many head shapes fits no budget of the ladder: the Vivec town stage stopped on Too many separate shapes for budget
- [SKEL-DROPPED-BONES-MOVE-SHAPE-72](SKEL-DROPPED-BONES-MOVE-SHAPE-72.md): Bones the actor bake merges or drops move their vertices with another bone, so the drawn body differs from the original in animated poses: the guar's hips by up to 1.3 units and a person's torso by up to 7.1 units
- [SKEL-GROUND-SOLES-52](SKEL-GROUND-SOLES-52.md): Two skeletal residents found no standing spot in their CHIM rooms: the rest frame soles came out unlike the baked idle soles
- [SKEL-GROUP-SPAN-52](SKEL-GROUP-SPAN-52.md): The beast table s spellcast group spanned 200 seconds of other animations: a phased group was cut from its first key to its last
- [SKEL-ITEM-TAGS-52](SKEL-ITEM-TAGS-52.md): Skeletal actors draw no carried weapon, shield or torch: the item tags hold one row per model frame, and a skeletal model has every table frame
- [SKEL-POSE-GRID-THINS-LIMBS-68](SKEL-POSE-GRID-THINS-LIMBS-68.md): A skeletal model's rest frame is stored on a byte grid spanning every pose, which thins narrow limbs as drawn
- [SKEL-READERS-BLOCK-52](SKEL-READERS-BLOCK-52.md): The builder s readers of actor models refused or misjudged a skeletal model: the ground check stopped the build, the stream estimate called it unstreamable
- [SKEL-TABLE-VIVEC-LAYERED-54](SKEL-TABLE-VIVEC-LAYERED-54.md): Vivec's animation table is layered over the whole humanoid base table: 141 groups, 684 KB
- [SKEL-VERTEX-LIMIT-52](SKEL-VERTEX-LIMIT-52.md): A skeletal actor with the full-detail head (about 3,000 vertices) cannot be read: the skeletal block is read only by the alias stream, which takes at most 2,000 vertices
- [SOL-COVENTINA-NO-GROUND-CLASS-68](SOL-COVENTINA-NO-GROUND-CLASS-68.md): A Solstheim cell stops converting because one person placed outdoors there has no grounding class yet
- [SPAWNED-ACTORS-STACK-ON-ONE-SPOT-77](SPAWNED-ACTORS-STACK-ON-ONE-SPOT-77.md): Several creatures made in front of the player from one standing place appear on the same spot and stay inside one another
- [SPELL-ABSORPTION-NOT-IN-ENGINE-72](SPELL-ABSORPTION-NOT-IN-ENGINE-72.md): Spell Absorption absorbs nothing: a spell lands in full on a target that carries it, and the target gains no magicka (The Atronach's birth sign included)
- [SPELL-HIT-CHECKERBOARD-73](SPELL-HIT-CHECKERBOARD-73.md): A black-and-white checkerboard pattern shows around a mudcrab while a Soul Trap spell lands on it
- [STANDING-NPC-RAPID-SHAKE-73](STANDING-NPC-RAPID-SHAKE-73.md): Guards and other people standing idle sometimes shake rapidly in place
- [SUMMON-SPAWN-FRAME-62](SUMMON-SPAWN-FRAME-62.md): The frame a summoned creature appears in takes about 570 ms: its model files and the actor table are read in that frame
- [SWEEP-SEYDA-EIGHT-FAIL-59](SWEEP-SEYDA-EIGHT-FAIL-59.md): dbg sweep reports 8 failing entities in Seyda Neen on a v0.0.59-dev3 MiniWind with the placed world items; the Census Office map reported 3 in v0.0.58 sessions
- [SWIM-BAKED-CLOTHES-60](SWIM-BAKED-CLOTHES-60.md): Swimming in third-person view shows default clothes instead of the player's own
- [TALK-USE-LOCKOUT-4S-SILENT-74](TALK-USE-LOCKOUT-4S-SILENT-74.md): Talking to someone again right away does nothing
- [TOMB-NO-CREATURES-60](TOMB-NO-CREATURES-60.md): Samarys Ancestral Tomb has no ghosts, skeletons or other creatures
- [TOWN-EDGE-CREATURES-NOT-JOINED-77](TOWN-EDGE-CREATURES-NOT-JOINED-77.md): Creatures in the cells on either side of a town's edge are not placed, so the road out of Seyda Neen has fewer creatures near the player than the original
- [TOWN-EXTERIOR-RESIDENTS-REDUCED-BAKE-69](TOWN-EXTERIOR-RESIDENTS-REDUCED-BAKE-69.md): The street residents of Balmora and Vivec are built by a shorter copy of the resident routine: no handling of people placed dead, ground rules by record only, no part tables
- [WANDER-DOOR-RULE-66](WANDER-DOOR-RULE-66.md): A wandering resident can stop at a destination right by a door and stand there; the original sends an idle wanderer near a door walking
- [WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73](WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73.md): Dying in werewolf form shows the player's normal body in the third-person death, overlapping the werewolf
- [WEREWOLF-FIGHT-RULES-LEFT-68](WEREWOLF-FIGHT-RULES-LEFT-68.md): In a fight with a werewolf, silver weapons do no extra damage, the werewolf's own sounds are missing and nobody is readier to attack it
- [WEREWOLF-FORM-NO-REACTION-71](WEREWOLF-FORM-NO-REACTION-71.md): The werewolf form draws neither fight nor flight from townsfolk and guards; a guard starts talking to it, and its bounty never reaches the crime level
- [WEREWOLF-RACE-SCALE-68](WEREWOLF-RACE-SCALE-68.md): A werewolf is drawn at one size whatever the race of the player or the character turned
- [WEST-GASH-DARK-PLANES-AT-MUDCRAB-73](WEST-GASH-DARK-PLANES-AT-MUDCRAB-73.md): Large flat black triangles are drawn across the water around a mudcrab on the West Gash shore

Related bugs in other categories:

- [CHIM-EXTERIOR-ACTORS-MISSING-46](CHIM-EXTERIOR-ACTORS-MISSING-46.md): Most outdoor NPCs and every outdoor creature are missing: region frames place no actors (93 of 566 exterior NPC references, 0 of 5,415 creature references)
- [SMOKE-WILD-STOP-IN-TOWN-71](SMOKE-WILD-STOP-IN-TOWN-71.md): The smoke check's wild stop lands in the Seyda Neen town map and counts every creature of that map, so it passes while the wild has no creatures near the player

<!-- END GENERATED CATEGORY -->
