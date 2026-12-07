# TOWN-EDGE-UNBUILT-32: Leaving a town into an unbuilt neighbour drops the player into a bare world map

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Closed, since 20 October 2026, in v0.0.46 |
| Last checked | 8 October 2026, in v0.0.32-dev, a report (time not recorded) |
| Status reason | Not recorded when it was closed. |
| Filed | By the developer, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | By someone not recorded, on 20 October 2026, time not recorded, in v0.0.46; the maintainer's approval not recorded; explanation not recorded |
| Where | Vivec Arena preview frame edge and open-world neighbours |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.32-dev |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.32-dev3 (last seen) |
| Severity | high: Leaving the Vivec area drops the player onto bare flat grey ground, and Vivec is invisible from outside. |
| Family | Vivec preview frame and its joins to the world (`vivec-frame-edge`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.32-dev
- 2026-10-08: v0.0.32-dev3: v0.0.32-dev3 the maintainer play reports: VIVEC-ARENA-WATER-FALL-32: east of the Arena canton the sea ends at the canton edge; sky is drawn below the horizon (LOCAL 1076 -150 65) and the player falls out of the area through the water ...
- 2026-10-08: Vivec cantons import and loader rework findings: Four cantons convert within all limits; the Temple, St.
- 2026-10-09: AUDIO-HOST-LOAD-33: crackle on a saturated host: AUDIO-HOST-LOAD-33: the maintainer heard music and sound crackle and snap throughout CHIM Preview 1 played on a PC whose CPU was at 100 % with build jobs; the same build was clean on a ...

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.42-dev1 (17 October 2026)._

## Status: 8 October 2026

Open. Found by the Vivec cantons import.

## Symptom

Walking off a canton bridge into a neighbour that is not installed drops the player into an
open-world terrain map without the Vivec structures; doors into towns that are blocked or not
opted in say "Interior not found" (no crash).

Maintainer report in v0.0.32-dev3 play (8 October 2026, "the transition between Vivec's area and the
local flora and fauna" is broken): after leaving the Vivec Arena area, at GLOBAL 42527 -94856 794
(LOCAL -120 349 198), heading NW 311, pitch 3, time 21:35, label "Vvardenfell / Ascadian Isles
Region" (an open-world map south of the Vivec frame, not yet identified), the view is a flat,
featureless grey ground slab with a hard straight edge under the night sky, with no flora or
objects. The Vivec preview does not join the open-world maps around it, and those maps show bare
flat ground there; why the ground is flat and empty is not yet measured. Project decision: ship
v0.0.32 as is; joining Vivec to the world is CHIM work (M3/M4).

Second maintainer pose, same play session: GLOBAL 33587 -93027 1991 (LOCAL -307 -216 753), heading N
355, pitch 30, time 04:53, label "Vivec, St. Olms", seen from above (likely in noclip): the ground
beyond the canton is one flat grey slab with a hard edge, and the horizon fill is a flat grey band.

It goes both ways: from Vivec the world is bare flat ground, and from the open world Vivec cannot be
seen at all. Third maintainer pose: GLOBAL 49804 -84005 1015 (LOCAL -860 502 253), heading W 254, pitch
5, time 05:32, label "Ascadian Isles Region" (an open-world map east of Vivec): looking west toward
the city there is only flat grey terrain and a flat brown horizon band under the sunrise sky, no
cantons in the distance. The world maps' distant drawing does not contain the city; the preview
frame and the world maps are not merged ("it's not merged into the existing topomap correctly").
Fourth maintainer pose: GLOBAL 32225 -93454 2106 (LOCAL 376 -323 782), heading NE 059, pitch 30, time
02:08, label "Vivec, St. Delyn": where the St. Delyn canton should stand there is only a flat grey
slab; the canton is missing.

## Where

Town handoff (`aw_world.c`) and door targets.

## How it happened

Partial town sets were never installed together before.

## Why it was not caught

First multi-town city.

## Reproduction

Install one canton and walk off a bridge.

## Repair

Not yet: block or warn at frame edges toward uninstalled towns, or install cantons as a set.

## Verification

Pending.

## Prevention

Builder check of town sets with shared edges.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Vivec preview frame and its joins to the world (`vivec-frame-edge`). The Vivec Arena preview is one isolated frame: what lies at or beyond its edge (canton cuts, sea, bridges, the open-world maps around it) is missing, cut or wrong until the world streamer joins Vivec to the world. See [families](README.md#families).

- [DOCS-VIVEC-FRAME-PLAN-36](DOCS-VIVEC-FRAME-PLAN-36.md): The docs contradict each other on how Vivec goes onto CHIM (one frame vs eight district frames vs the coordinate range)
- [VIVEC-ARENA-FLOATING-NPC-32](VIVEC-ARENA-FLOATING-NPC-32.md): A Vivec resident stands at the end of a walkway by the Telvanni canton with sky drawn below his feet
- [VIVEC-ARENA-FRAME-EDGE-32](VIVEC-ARENA-FRAME-EDGE-32.md): Neighbouring canton bodies end at the Arena frame edge, in view
- [VIVEC-ARENA-HANDOFF-32](VIVEC-ARENA-HANDOFF-32.md): The Arena frame's handoff area reaches into neighbouring cantons; its frame edge can be in view
- [VIVEC-ARENA-WATER-FALL-32](VIVEC-ARENA-WATER-FALL-32.md): The sea ends at the Arena canton edge: sky below the horizon, and the player falls out of the area through the water
- [VIVEC-CANTON-SKY-HOLE-32](VIVEC-CANTON-SKY-HOLE-32.md): Sky shows through a Vivec canton wall seen from below
- [VIVEC-DISTANT-BRIDGES-32](VIVEC-DISTANT-BRIDGES-32.md): Distant bridges between the Vivec cantons are not drawn

<!-- END GENERATED CATEGORY -->
