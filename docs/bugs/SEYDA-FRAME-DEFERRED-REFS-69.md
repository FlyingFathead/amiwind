# SEYDA-FRAME-DEFERRED-REFS-69: Seyda Neen's frame leaves out many of the original's objects of its own cells: lantern hooks, ropes, the inn sign, road signs and chimney smoke are drawn by nothing that names them

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 21 December 2026, in v0.0.75 |
| Last checked | 4 December 2026 00:25 UTC, in v0.0.72-dev1, a report |
| Status reason | Not seen or checked since v0.0.72-dev1 (7 releases); the last look: a sighting, 4 December 2026. Its last fix step: shipped, v0.0.72-dev2 (15f8132db, build 2026_12_04_v0.0.72-dev2_full-v0.0.72-dev2_15f8132), 4 December 2026. |
| Filed | By someone not recorded, on 27 November 2026, time not recorded, in v0.0.69-dev6 |
| Closed | Not closed |
| Where | Seyda Neen and the roads around it, cells (-3,-8) to (0,-10): the frame's source list of the original's references (tools/chim/seyda.py), 1,150 left out of the frame, 829 of them drawn by no piece, entity or placed item |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 26 November 2026, in v0.0.69-dev5 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.69-dev5 (last seen) |
| Severity | medium: the first town of the game lacks props and signs the original shows; whether each is truly missing needs a look in play |
| Family | Town and interior import (`town-import`) |
| Feature | Interiors (`interiors`) |
| Playtest version | v0.0.69-dev5 |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM 0.2.2, engine unknown, world format 0.11 |
| Unknown because | the build receipt does not record source commit, engine commit, world commit |
| Platform or emulator | not in game (read from the v0.0.69-dev5 run's Seyda Neen source list, CHIM world and frame maps; an eye check in play is still needed) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.72-dev3 (30bfe2049) | 2026-12-04 | tests/test_chim_seyda.py and tests/test_seyda_frame_town.py (fail on the code before); the builder's early check on the v0.0.72-dev1 inputs: 1,448 predicted placements equal the town's 1,448; gate 15243 | Seyda Neen's frame takes back the 65 objects of its owned cells it left out: the 8 lantern hooks and 8 dock ropes the exterior dressing rule dropped, and the 12 lights and 37 activators (road and inn signs, the lookout chime, floating wreck pieces, chimney smoke) its scene selection never kept; each declared in the frame's parity record and bound to its rule |
| shipped | the v0.0.72-dev2 snapshot build | v0.0.72-dev2 (15f8132db, build 2026_12_04_v0.0.72-dev2_full-v0.0.72-dev2_15f8132) | 2026-12-04 15:39 +0200 | the delivered build's commit 15f8132db holds the fix commit 30bfe2049 (in its git history); it is the first delivered build that does | a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-11-26 | v0.0.69-dev5 | noticed | v0.0.69-dev5 | - | - | - | audit | - |
| 2026-11-27 | v0.0.69-dev6 | filed | - | - | - | - | someone not recorded | - |
| 2026-12-04 02:25 +0200 | v0.0.72-dev1 | seen again | - | - | - | - | - | A whole-world count of the build finds Seyda Neen and its roads still without 65 of the original's objects: 27 signs, 8 lantern hooks, 8 ropes, 3 chimney smokes, 6 floating wreck pieces, the lookout, 8 lanterns, 2 log piles, a fire and the ... |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-11-26: reported in v0.0.69-dev5
- 2026-12-04: fixed in source: a gated commit, v0.0.72-dev3 (30bfe2049); tests/test_chim_seyda.py and tests/test_seyda_frame_town.py (fail on the code before); the builder's early check on the v0.0.72-dev1 inputs: 1,448 predicted placements equal the town's 1,448; gate 15243: Seyda Neen's frame takes back the 65 objects of its owned cells it left out: the 8 lantern hooks and 8 dock ropes the exterior dressing rule dropped, and the 12 lights and 37 activators (road and inn signs, the lookout chime, floating ...
- 2026-12-04 02:25 +0200: seen again in v0.0.72-dev1: A whole-world count of the build finds Seyda Neen and its roads still without 65 of the original's objects: 27 signs, 8 lantern hooks, 8 ropes, 3 chimney smokes, 6 floating wreck pieces, the lookout, 8 lanterns, 2 log piles, a fire and the ...
- 2026-12-04 15:39 +0200: shipped: the v0.0.72-dev2 snapshot build, v0.0.72-dev2 (15f8132db, build 2026_12_04_v0.0.72-dev2_full-v0.0.72-dev2_15f8132); the delivered build's commit 15f8132db holds the fix commit 30bfe2049 (in its git history); it is the first delivered build that does: a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it

<!-- END GENERATED TIMELINE -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Possibly related

Entries that are probably the same fault seen another way, or that may share its cause; each keeps its own timeline. One listed here as fixed or closed may have come back: read its history and check its guard before calling this one new.

- Possibly related: [SEYDA-LANTERNS-MISSING-31](SEYDA-LANTERNS-MISSING-31.md) (open): Seyda Neen lanterns light the night but are not in its maps. Why: Both are objects of the original that the Seyda Neen frame leaves out (the lantern hooks are among the deferred references); they are planned as one rebuild of the frame, which re-keys 19 build stages.

## Bugs in the same category

Family: Town and interior import (`town-import`). The town importer converts every town and interior within engine limits; doors lead somewhere. See [families](README.md#families).

- [AW-20260928-08](AW-20260928-08.md): Census wall/hanging texture quality or mapping
- [CHIM-TOWN-RECEIPT-MERGED-MASTERS-66](CHIM-TOWN-RECEIPT-MERGED-MASTERS-66.md): With the expansions selected, the CHIM stage stopped while listing a town's receipt files
- [DISTRICT-GATE-ON-CELL-BORDER-67](DISTRICT-GATE-ON-CELL-BORDER-67.md): Godsreach's gate to Plaza Brindisi Dorom cannot be used: it stands on the border of the district's two cells, in the door table of the cell the player does not stand in
- [DISTRICT-PEOPLE-NOT-PLACED-67](DISTRICT-PEOPLE-NOT-PLACED-67.md): The people of Mournhold's five districts are not in the game: 50 of Mournhold's 168 people and 8 of its 244 creatures are not placed
- [DISTRICT-PLAZA-NOT-DRAWN-FROM-ARRIVAL-67](DISTRICT-PLAZA-NOT-DRAWN-FROM-ARRIVAL-67.md): From its arrival point Plaza Brindisi Dorom is not drawn looking south: flat ground to the horizon and a flat grey rectangle in the sky
- [DOOR-CHECK-MODULE-FRAME-MAPS-67](DOOR-CHECK-MODULE-FRAME-MAPS-67.md): The image's door check stopped on the first frame map of Mournhold's districts: its table of neighbouring frames knew only the open-world directory
- [DOORS-DISTRICT-FRAMES-NOT-HOLDERS-67](DOORS-DISTRICT-FRAMES-NOT-HOLDERS-67.md): The image's door tables knew only the Vvardenfell world's frames: with Mournhold's districts as a world of their own, every door into or out of a district would have stayed closed
- [IMPORT-DOORBANK-CITY-36](IMPORT-DOORBANK-CITY-36.md): The whole-city Vivec frame holds 157 load doors, over the engine's 128-row door bank
- [IMPORT-TEST-CELLS-31](IMPORT-TEST-CELLS-31.md): Development test cells would be imported with the world
- [IMPORT-TOWN-NO-INTERIORS-32](IMPORT-TOWN-NO-INTERIORS-32.md): The town importer converts no interiors; all Vivec Arena doors say "Interior unavailable"
- [ROOM-DECAL-ALPHA-62](ROOM-DECAL-ALPHA-62.md): A cobweb compiled into a room is drawn as a solid dark sheet instead of see-through
- [ROOM-TOWER-OF-DUSK-HOLES-67](ROOM-TOWER-OF-DUSK-HOLES-67.md): Ghostgate, Tower of Dusk: the room is drawn with holes, the room's background colour shows through
- [TOWN-ARRIVAL-002](TOWN-ARRIVAL-002.md): Town flora fallback picked the wrong Balmora region
- [TOWN-FLORA-BINDING-003](TOWN-FLORA-BINDING-003.md): Town flora staging rejected a valid legacy sprite binding
- [TOWN-FRAME-CEILING-32](TOWN-FRAME-CEILING-32.md): Ground above the town frame ceiling (2,048 units) leaks the map
- [TOWN-INTERIOR-SAVEID-ORDER-33](TOWN-INTERIOR-SAVEID-ORDER-33.md): Town interior save IDs are numbered across towns: listing a room for an earlier town renumbers every later town's rooms
- [VIVEC-ROOMS-UNREACHABLE-32](VIVEC-ROOMS-UNREACHABLE-32.md): Excluded Vivec hub rooms leave converted rooms unreachable

Related bugs in other categories:

- [SEYDA-LANTERNS-MISSING-31](SEYDA-LANTERNS-MISSING-31.md): Seyda Neen lanterns light the night but are not in its maps

<!-- END GENERATED CATEGORY -->
