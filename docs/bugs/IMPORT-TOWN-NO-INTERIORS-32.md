# IMPORT-TOWN-NO-INTERIORS-32: The town importer converts no interiors; all Vivec Arena doors say "Interior unavailable"

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), in v0.0.35 (date not recorded) |
| Last checked | 8 October 2026, in v0.0.32-dev1, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.32-dev1 (47 releases); the last look: first noticed, 8 October 2026. |
| Filed | By a build check, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | Not closed |
| Where | Town importer (tools/import_town.py), Vivec Arena doors |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.32-dev1 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.32-dev1, v0.0.32 (last seen) |
| Severity | high: All 26 Arena doors say Interior unavailable. |
| Family | Town and interior import (`town-import`) |
| Feature | Interiors (`interiors`) |
| Playtest version | v0.0.32-dev1 |
| From commit | source and engine 978475d |
| CHIM engine version | none: legacy engine |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.32-dev1
- 2026-10-08: First from-scratch build with the repository builder: The public builder has not built the game from scratch since v0.0.28 (Seyda Neen full-town hull 2 over the clipnode limit) and its actor stage fails since v0.0.27; five Vivec Arena ...
- 2026-10-09: IMPORT-TOWN-NO-INTERIORS-32: the Arena Pit converts; INTERIOR-HULL-CHAIN-33 and TOWN-INTERIOR-SAVEID-ORDER-33: IMPORT-TOWN-NO-INTERIORS-32: the Arena config listed no rooms, so the importer's interior step (added with the cantons) had ...
- 2026-10-11: BUILD-MINIWIND-ARENA-PIT-REFUSED-36: BUILD-MINIWIND-ARENA-PIT-REFUSED-36: the Vivec Arena Pit preset was refused as "not converted" (IMPORT-TOWN-NO-INTERIORS-32) although the Pit (vai000) shipped in v0.0.35.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.42-dev2 (17 October 2026)._

## Status: 11 October 2026

Repaired for the Vivec Arena Pit: the importer's interior step converts it (`vai000`), and it shipped in v0.0.35
(eecb4eb, project decision D1). A CHIM-native Arena build (the default since v0.0.36) runs no stage that makes it:
BUILD-MINIWIND-ARENA-PIT-REFUSED-36. The direct start no longer cites this ID for the Pit. The other 27 of 29 Arena door
rows (Waistworks, Underworks) stay unavailable until those rooms are listed.

9 October 2026:

Partly repaired in source on v0.0.33-arena-interiors, not shipped at the time of writing. The
importer's interior step exists since the Vivec canton change; the Arena now lists its first room,
"Vivec, Arena Pit" (`vai000`, the combat test spot). Both exterior doors into the Pit and the Pit's
two exits to the Arena are linked; the other 27 of the 29 Arena door rows (Waistworks, Underworks)
stay "Interior unavailable" until those rooms are listed.

8 October 2026: open. Found by the first from-scratch build with the repository builder (v0.0.32-dev1
attempt).

## Symptom

`tools/import_town.py` has no interior step, so all 26 Arena doors have no target and the
engine shows "Interior unavailable".

## Where

`tools/import_town.py`.

## How it happened

The generic importer was built for exteriors first. Its interior step came with the Vivec cantons
(rooms listed per town config, converted with the shared interior converter, door banks both ways),
but the Arena's config was left unchanged so that the v0.0.32 Arena preview kept its payload: it
listed no rooms, so every Arena door kept target "-".

## Why it was not caught

First town with doors through the importer.

## Reproduction

Build with `--extra-town vivec_arena` and use any Arena door.

## Repair

`config/vivec_arena.json` lists "Vivec, Arena Pit" as the Arena's first room (append only: map
`vai000`, save ID base + 0). The builder's town stage (`tools/import_town.py --town vivec_arena`)
converts it with the shared interior converter (every selected placement kept, dressing policy
unchanged), places its four residents (classified as standing in `config/actor_grounding.json`) and
writes the door banks: the Arena's two Pit doors (466158, 466159) lead in; the Pit's canton doors
(466201, 466202) lead out to the Arena frame; its two Waistworks doors stay unavailable. The engine's
town table lists the room (`tools/town_table.py`). On a CHIM build the exits name the town map
(`vivec_arena`), which the engine resolves to the CHIM frame.

## Verification

9 October 2026, owned data, the builder's town stage (3 jobs, 12 min 15 s for the whole Arena town),
the Pit's map identical to a direct interior conversion:

| Check | Result |
| --- | --- |
| Map | `vai000`: 21,992 faces, 37,393 clipnodes, 44 placements (38 models), 3,613,068 B, coordinates within 534 units |
| Stair gate | passed: 44 flight steps, 312 ramps walked; 10 advisory ramp results on the upper stands (92 s with the routed hull, 95 min with the chain) |
| Actor ground gate | passed after the image stage's grounding: the four residents grounded on the upper ledge |
| Heap estimate | pass: 9,381,668 B, clearance 2,152,668 B of 11,534,336 B |
| Heap on the emulator | peak 6,538,912 B of 11,534,336 B after load (FS-UAE, this branch's engine) |
| Combat floor | flat sand floor at one height, about 161,000 square units reachable with the standing box, closed (no fall, no edge); stairs lead to the residents' ledge |
| Visibility | one leaf (the interior converter's sealed box): everything is potentially visible (TOWN-VIS-OCCLUSION-31) |
| OpenMW A/B | five poses, headlamp off and on: geometry, doors, braziers, stairs and residents match |

Not yet: a builder image with the room (the MiniWind preset `vivec-arena-pit`), and the remaining
Arena rooms. Collision cost: INTERIOR-HULL-CHAIN-33 (repaired in source); ROUTED-HULL-NODE-ORDER-33.

## Prevention

Importer test with a synthetic interior behind a door.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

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
- [ROOM-DECAL-ALPHA-62](ROOM-DECAL-ALPHA-62.md): A cobweb compiled into a room is drawn as a solid dark sheet instead of see-through
- [ROOM-TOWER-OF-DUSK-HOLES-67](ROOM-TOWER-OF-DUSK-HOLES-67.md): Ghostgate, Tower of Dusk: the room is drawn with holes, the room's background colour shows through
- [SEYDA-FRAME-DEFERRED-REFS-69](SEYDA-FRAME-DEFERRED-REFS-69.md): Seyda Neen's frame leaves out many of the original's objects of its own cells: lantern hooks, ropes, the inn sign, road signs and chimney smoke are drawn by nothing that names them
- [TOWN-ARRIVAL-002](TOWN-ARRIVAL-002.md): Town flora fallback picked the wrong Balmora region
- [TOWN-FLORA-BINDING-003](TOWN-FLORA-BINDING-003.md): Town flora staging rejected a valid legacy sprite binding
- [TOWN-FRAME-CEILING-32](TOWN-FRAME-CEILING-32.md): Ground above the town frame ceiling (2,048 units) leaks the map
- [TOWN-INTERIOR-SAVEID-ORDER-33](TOWN-INTERIOR-SAVEID-ORDER-33.md): Town interior save IDs are numbered across towns: listing a room for an earlier town renumbers every later town's rooms
- [VIVEC-ROOMS-UNREACHABLE-32](VIVEC-ROOMS-UNREACHABLE-32.md): Excluded Vivec hub rooms leave converted rooms unreachable

Related bugs in other categories:

- [BUILD-MINIWIND-ARENA-PIT-REFUSED-36](BUILD-MINIWIND-ARENA-PIT-REFUSED-36.md): Regression against v0.0.35: the Vivec Arena Pit is in no CHIM build (no CHIM-native stage made the Arena's rooms), and its start was refused as not converted
- [CHIM-REGION-DOORS-NO-PROMPT-42](CHIM-REGION-DOORS-NO-PROMPT-42.md): Doors in CHIM region cells show no entrance at all (no prompt, not even Interior unavailable), e.g. every door in Khuul

<!-- END GENERATED CATEGORY -->
