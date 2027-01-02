# TOWN-INTERIOR-SAVEID-ORDER-33: Town interior save IDs are numbered across towns: listing a room for an earlier town renumbers every later town's rooms

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), in v0.0.36 (date not recorded) |
| Last checked | 9 October 2026, in v0.0.33-dev1, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.33-dev1 (46 releases); the last look: first noticed, 9 October 2026. |
| Filed | By a build check, on 10 October 2026, time not recorded, in v0.0.35 |
| Closed | Not closed |
| Where | Town table (tools/town_table.py): interior save IDs from AW_TOWN_INTERIOR_BASE |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 9 October 2026, in v0.0.33-dev1 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.33-dev1 (last seen) |
| Severity | low: No shipped save can hold a canton room yet; it becomes a save break once a canton ships. |
| Family | Town and interior import (`town-import`) |
| Feature | Interiors (`interiors`) |
| Playtest version | none: found in source (development branch, tests or gates), not in a playtest build |
| From commit | source 8f11f40, engine 8f11f40, CHIM world 8f11f40 |
| CHIM engine version | CHIM 0.1.0, engine 8f11f40, world format unknown |
| Unknown because | found in source on the legacy interior converter path; no CHIM world involved |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-09: reported in v0.0.33-dev1
- 2026-10-09: IMPORT-TOWN-NO-INTERIORS-32: the Arena Pit converts; INTERIOR-HULL-CHAIN-33 and TOWN-INTERIOR-SAVEID-ORDER-33: IMPORT-TOWN-NO-INTERIORS-32: the Arena config listed no rooms, so the importer's interior step (added with the cantons) had ...

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.36 (11 October 2026)._

## Status: 9 October 2026

Open. Found while listing the Arena Pit (`vai000`) for IMPORT-TOWN-NO-INTERIORS-32.

## Symptom

`tools/town_table.py` numbers town interiors from `AW_TOWN_INTERIOR_BASE` in save order: towns in
table order, then each town's rooms in list order. The Arena (row 3) had no rooms; listing the Pit
gave it save ID base + 0 and moved all 143 canton rooms (`vqi000` to `voi026`) up by one.

## Where

`tools/town_table.py`, `tools/town_config.py` (`town_interiors`), `engine/aga/src/aw_maps.h`
(`AW_MapId`, `AW_MapName`).

## How it happened

Each town's list is append only, so a room keeps its map name; the save ID is a running index over
all towns, so it is only stable while rooms are appended to the last town that has any.

## Why it was not caught

The cantons and their rooms were added in one change after the Arena, which listed no rooms.

## Reproduction

Append a room to `config/vivec_arena.json` and run `tools/town_table.py --write`: every canton
room's index in `AW_TOWN_INTERIOR_NAMES` moves.

## Repair

Not yet. Harmless today: no canton has shipped, so no save can hold a canton room. Before the first
canton ships, give each town a fixed block of interior save IDs (or pin the IDs in a recorded table).

## Verification

Pending.

## Prevention

`tests/test_town_interiors.py` (`ArenaPit.test_shipped_town_rooms_come_before_unshipped_ones`): the
rooms of shipped towns come before every unshipped town's rooms in save order, so rooms listed for an
unshipped town never renumber a shipped one.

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
- [IMPORT-TOWN-NO-INTERIORS-32](IMPORT-TOWN-NO-INTERIORS-32.md): The town importer converts no interiors; all Vivec Arena doors say "Interior unavailable"
- [ROOM-DECAL-ALPHA-62](ROOM-DECAL-ALPHA-62.md): A cobweb compiled into a room is drawn as a solid dark sheet instead of see-through
- [ROOM-TOWER-OF-DUSK-HOLES-67](ROOM-TOWER-OF-DUSK-HOLES-67.md): Ghostgate, Tower of Dusk: the room is drawn with holes, the room's background colour shows through
- [SEYDA-FRAME-DEFERRED-REFS-69](SEYDA-FRAME-DEFERRED-REFS-69.md): Seyda Neen's frame leaves out many of the original's objects of its own cells: lantern hooks, ropes, the inn sign, road signs and chimney smoke are drawn by nothing that names them
- [TOWN-ARRIVAL-002](TOWN-ARRIVAL-002.md): Town flora fallback picked the wrong Balmora region
- [TOWN-FLORA-BINDING-003](TOWN-FLORA-BINDING-003.md): Town flora staging rejected a valid legacy sprite binding
- [TOWN-FRAME-CEILING-32](TOWN-FRAME-CEILING-32.md): Ground above the town frame ceiling (2,048 units) leaks the map
- [VIVEC-ROOMS-UNREACHABLE-32](VIVEC-ROOMS-UNREACHABLE-32.md): Excluded Vivec hub rooms leave converted rooms unreachable

<!-- END GENERATED CATEGORY -->
