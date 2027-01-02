# ROOM-DECAL-ALPHA-62: A cobweb compiled into a room is drawn as a solid dark sheet instead of see-through

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 12 November 2026, in v0.0.65 |
| Last checked | 7 November 2026 15:50 UTC, in v0.0.62-dev1, a report |
| Status reason | Not seen or checked since v0.0.62-dev1 (17 releases); the last look: a sighting, 7 November 2026. Its last fix step: fixed in source, v0.0.64-dev4 (05e60666), 3 December 2026. |
| Filed | By the maintainer, on 9 November 2026, time not recorded, in v0.0.62 |
| Closed | Not closed |
| Where | Room conversion: see-through textures of meshes built into rooms (Andrano Ancestral Tomb) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 7 November 2026, in v0.0.61 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.61 (last seen) |
| Severity | medium: cobwebs and other see-through surfaces look wrong in rooms; the rest of the room works |
| Family | Town and interior import (`town-import`) |
| Feature | Interiors (`interiors`) |
| Playtest version | v0.0.61 |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM 0.2.2, engine unknown, world format unknown |
| Unknown because | a playtest report on the delivered release image; the commit of the running build was not read back |
| Platform or emulator | the delivered v0.0.61 release image (playtest) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| shipped | a numbered build | v0.0.65-dev1 (ad080ce, build 2026_11_11_v0.0.65-dev1_full-v0.0.65-dev1-try2_ad080ce) | 2026-11-11 | the delivered build's commit holds the fix commit 05e60666 (git merge-base, checked 2026-12-04) | a numbered build the master builder passed holds the fix (the earliest found, searching its builds in date order) |
| fixed in source | a gated commit | v0.0.64-dev4 (05e60666) | 2026-12-03 | gate 9762 | the item that carried the fix is finished |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-11-07 | v0.0.61 | noticed | v0.0.61 | - | - | - | maintainer | - |
| 2026-11-07 17:50 +0200 | v0.0.62-dev1 | seen again | - | - | - | - | - | Seen again in v0.0.62-dev1: the cobweb in the Andrano Ancestral Tomb is still drawn as an opaque plane with no transparency. |
| 2026-11-09 | v0.0.62 | filed | - | - | - | - | the maintainer | - |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-11-07: reported in v0.0.61
- 2026-11-07 17:50 +0200: seen again in v0.0.62-dev1: Seen again in v0.0.62-dev1: the cobweb in the Andrano Ancestral Tomb is still drawn as an opaque plane with no transparency.
- 2026-11-11: shipped: a numbered build, v0.0.65-dev1 (ad080ce, build 2026_11_11_v0.0.65-dev1_full-v0.0.65-dev1-try2_ad080ce); the delivered build's commit holds the fix commit 05e60666 (git merge-base, checked 2026-12-04): a numbered build the master builder passed holds the fix (the earliest found, searching its builds in date order)
- 2026-12-03: fixed in source: a gated commit, v0.0.64-dev4 (05e60666); gate 9762: the item that carried the fix is finished

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.62-dev1 (7 November 2026)._

## Status: 7 November 2026

Open. Seen on the v0.0.61 release image. No earlier register entry names see-through surfaces in rooms.

## Symptom

In the Andrano Ancestral Tomb a cobweb that is built into the room is drawn as a solid dark sheet. In the original it is see-through. Other surfaces with a see-through texture (leaves, banners, grates) that are built into rooms may show the same.

## Where

The conversion of meshes into room geometry: the texture of such a surface loses its transparency on the way.

## How it happened

Not known yet. The places to look at are the material flags of the converter, the room bake and the texture palette.

## Why it was not caught

No check counts the see-through surfaces of the game that end up drawn opaque.

## Reproduction

Enter the Andrano Ancestral Tomb and look at a cobweb.

## Repair

None yet. Every see-through surface of the game is to keep its transparency in rooms.

## Verification

Not verified yet. Pictures of this cobweb and two others are the proof.

## Prevention

A build-time count of see-through surfaces drawn opaque, which must be zero.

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
- [ROOM-TOWER-OF-DUSK-HOLES-67](ROOM-TOWER-OF-DUSK-HOLES-67.md): Ghostgate, Tower of Dusk: the room is drawn with holes, the room's background colour shows through
- [SEYDA-FRAME-DEFERRED-REFS-69](SEYDA-FRAME-DEFERRED-REFS-69.md): Seyda Neen's frame leaves out many of the original's objects of its own cells: lantern hooks, ropes, the inn sign, road signs and chimney smoke are drawn by nothing that names them
- [TOWN-ARRIVAL-002](TOWN-ARRIVAL-002.md): Town flora fallback picked the wrong Balmora region
- [TOWN-FLORA-BINDING-003](TOWN-FLORA-BINDING-003.md): Town flora staging rejected a valid legacy sprite binding
- [TOWN-FRAME-CEILING-32](TOWN-FRAME-CEILING-32.md): Ground above the town frame ceiling (2,048 units) leaks the map
- [TOWN-INTERIOR-SAVEID-ORDER-33](TOWN-INTERIOR-SAVEID-ORDER-33.md): Town interior save IDs are numbered across towns: listing a room for an earlier town renumbers every later town's rooms
- [VIVEC-ROOMS-UNREACHABLE-32](VIVEC-ROOMS-UNREACHABLE-32.md): Excluded Vivec hub rooms leave converted rooms unreachable

Related bugs in other categories:

- [CHIM-FENCE-WRONG-ARCHIVE-64](CHIM-FENCE-WRONG-ARCHIVE-64.md): The see-through texture check read a texture from the wrong archive and stopped the CHIM stage
- [CHIM-MODEL-FENCE-FACES-64](CHIM-MODEL-FENCE-FACES-64.md): CHIM model faces cannot be alpha-tested, so crossed tree panels cannot be drawn as model variants
- [FENCE-PLACED-ORIGIN-68](FENCE-PLACED-ORIGIN-68.md): See-through faces of outdoor placed models are not drawn see-through: the spruce needle cards show as solid sheets, and many such faces are not drawn at all

<!-- END GENERATED CATEGORY -->
