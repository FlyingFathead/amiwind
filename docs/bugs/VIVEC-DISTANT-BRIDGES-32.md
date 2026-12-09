# VIVEC-DISTANT-BRIDGES-32: Distant bridges between the Vivec cantons are not drawn

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 21 October 2026, in v0.0.47 |
| Last checked | 19 October 2026 15:28 UTC, in v0.0.44, a report |
| Status reason | Not seen or checked since v0.0.44 (28 releases); the last look: a sighting, 19 October 2026. |
| Filed | By the maintainer, on 8 October 2026, time not recorded, in v0.0.32 |
| Closed | Not closed |
| Where | Vivec Arena preview, from a canton top; pose not recorded |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.32-dev3 |
| Reproduction | unknown |
| Duplicate of | no |
| Persists in | v0.0.32-dev3, v0.0.32 (last seen) |
| Severity | low: Visual. |
| Family | Vivec preview frame and its joins to the world (`vivec-frame-edge`) |
| Feature | Vvardenfell exteriors (`exterior-world`) |
| Playtest version | v0.0.32-dev3 |
| From commit | source and engine 91a7eeb |
| CHIM engine version | none: legacy engine |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-08 | v0.0.32 | filed | - | - | - | - | the maintainer | - |
| 2026-10-08 | v0.0.32-dev3 | noticed | v0.0.32-dev3 | - | - | - | maintainer | - |
| 2026-10-19 18:28 +0300 | v0.0.44 | seen again | - | - | - | - | - | maintainer: distant views still break up, Vivec bridges cut in the middle; idea: a very low-poly world proxy drawn in the distance; later to-do |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.32-dev3
- 2026-10-19 18:28 +0300: seen again in v0.0.44: maintainer: distant views still break up, Vivec bridges cut in the middle; idea: a very low-poly world proxy drawn in the distance; later to-do

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.45 (20 October 2026)._

## Status: 8 October 2026

Open; cause unknown. Project decision: ship v0.0.32 as is; known in v0.0.32. Found by the maintainer in
v0.0.32-dev3 play (8 October 2026) in a screenshot taken for the release gallery: "distant bridges
not rendering".

## Symptom

From a Vivec canton top in daytime (an armoured guard nearby, the Arena dome in the distance, low
sun), the bridges between the cantons in the distance are not drawn: the gaps between the canton
bodies are empty. The coordinate overlay was off, so the pose was not recorded.

## Where

The Vivec Arena preview (`config/vivec_arena.json`: bounds +-1536, draw distance 540) and the
region maps written by `tools/import_town.py`.

## How it happened

Unknown. Candidates: the bridges lie outside the frame and are cut by it
([VIVEC-ARENA-FRAME-EDGE-32](VIVEC-ARENA-FRAME-EDGE-32.md)); they are beyond the 540-unit draw
and fog distance while the larger canton bodies are kept, the same far culling that breaks up
distant buildings ([HORIZON-HOLES-31](HORIZON-HOLES-31.md)); or brush model distance culling drops
the thinner pieces first.

## Why it was not caught

No visual check of the Arena preview looks across to the other cantons from a canton top.

## Reproduction

Pose not recorded; needs the coordinate overlay next time. Stand on a canton top in the Arena
preview in daylight and look across towards the other cantons. The maintainer's frame is kept with the
private evidence.

## Repair

Not yet. First record the pose, then check whether the missing bridges are in the frame's maps at
all, and at what distance they are culled.

Plan of 19 October 2026 (maintainer): no distance cut where the fog is still see-through, then a far shell of the
whole island drawn in one fog colour through the engine's existing solid-surface path, with the real world emerging
from it and grouped, overlapping switches so no transition leaves a hole ([distant terrain
notes](../DISTANT_TERRAIN.md#horizon-ponderings-the-island-cut-out-19-october-2026),
[roadmap](../ROADMAP.md#distant-views-without-pop-in-and-the-screen-the-amiga-need-not-redraw-19-october-2026)).
This bug is fixed on its own as well; the shell does not merely hide it.

20 October 2026, in source (not built yet): on the CHIM Vivec frame of v0.0.45 the bridges between the cantons
are separate placements (`ex_vivec_b_*` spans 51 units apart with short gap pieces between them, `ex_vivec_bt_*`),
and the canton bodies are cut into tiles by the large-model cut; under the default far detail, Strong, a small gap
piece goes at 40 % of the fog distance (fog still clear) and a span at 85 %. The candidate fixes, the fog rule
(`dbg fog rule on`) and whole-structure cuts (`dbg cut groups on`: all 34 `ex_vivec_b` spans and all 315 canton tiles
fall into structures), and their cost on paper are on
[CHIM-BRIDGE-POP-PIECES-44](CHIM-BRIDGE-POP-PIECES-44.md#in-source-20-october-2026-v0046-fog-cuts-not-built-yet).
The legacy Arena preview of this report is no longer built; the check is the look-across from a canton top on the
CHIM Vivec frame.

## Verification

Pending.

## Prevention

Proposed: a look-across pose from each reachable canton top in the Arena smoke test, compared with
the original game in OpenMW.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Vivec preview frame and its joins to the world (`vivec-frame-edge`). The Vivec Arena preview is one isolated frame: what lies at or beyond its edge (canton cuts, sea, bridges, the open-world maps around it) is missing, cut or wrong until the world streamer joins Vivec to the world. See [families](README.md#families).

- [DOCS-VIVEC-FRAME-PLAN-36](DOCS-VIVEC-FRAME-PLAN-36.md): The docs contradict each other on how Vivec goes onto CHIM (one frame vs eight district frames vs the coordinate range)
- [TOWN-EDGE-UNBUILT-32](TOWN-EDGE-UNBUILT-32.md): Leaving a town into an unbuilt neighbour drops the player into a bare world map
- [VIVEC-ARENA-FLOATING-NPC-32](VIVEC-ARENA-FLOATING-NPC-32.md): A Vivec resident stands at the end of a walkway by the Telvanni canton with sky drawn below his feet
- [VIVEC-ARENA-FRAME-EDGE-32](VIVEC-ARENA-FRAME-EDGE-32.md): Neighbouring canton bodies end at the Arena frame edge, in view
- [VIVEC-ARENA-HANDOFF-32](VIVEC-ARENA-HANDOFF-32.md): The Arena frame's handoff area reaches into neighbouring cantons; its frame edge can be in view
- [VIVEC-ARENA-WATER-FALL-32](VIVEC-ARENA-WATER-FALL-32.md): The sea ends at the Arena canton edge: sky below the horizon, and the player falls out of the area through the water
- [VIVEC-CANTON-SKY-HOLE-32](VIVEC-CANTON-SKY-HOLE-32.md): Sky shows through a Vivec canton wall seen from below

Related bugs in other categories:

- [HORIZON-HOLES-31](HORIZON-HOLES-31.md): Distant buildings break up against the sky

<!-- END GENERATED CATEGORY -->
