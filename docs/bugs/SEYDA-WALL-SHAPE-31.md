# SEYDA-WALL-SHAPE-31: dark shape pokes out of a stone wall by the Seyda Neen shore

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## Reported 2 times before the fix

- Reported with v0.0.51 at 2026-10-25 14:21 +0200: Seen again on the v0.0.51 final (trees as CHIM models): dbg tp -10474 -73437, aw_aim 58 10: the dark triangle at the wall end by the shore, so not the old tree billboard
- Reported with v0.0.53 at 2026-10-27 16:58 +0200: PERSISTING on the v0.0.53 final with the CHIM trees (27 October 2026, FS-UAE 16 MB, Seyda Neen arrival): the drystone wall x/ex_drystonewall_c_01s1 (CHIM placement 74143, reference 113892, cell -2,-9) shows the wrong shape; stills kept privately.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 1 November 2026, in v0.0.58 |
| Last checked | 27 October 2026 14:58 UTC, in v0.0.53, a report |
| Status reason | Fixed in v0.0.58; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, in `docs/bugs/bugs.json`. |
| Filed | By the maintainer, on 8 October 2026, time not recorded, in v0.0.31 |
| Closed | By someone not recorded, on 1 November 2026, time not recorded, in v0.0.58; the maintainer's approval not recorded; fixed |
| Where | Seyda Neen shore stone wall near map sn019 |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 7 October 2026, in v0.0.31-dev2 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.58 |
| Severity | low: A tree card's dark trunk base is drawn over a stone wall from some headings; cosmetic. |
| Family | Distance drawing (horizon, fog, sky, far edges) (`distance-drawing`) |
| Feature | Vvardenfell exteriors (`exterior-world`) |
| Playtest version | v0.0.31-dev2 |
| From commit | source and engine unknown |
| CHIM engine version | none: legacy engine |
| Unknown because | the build receipt records no source commit (builds before v0.0.32-dev1 were assembled from earlier images, not by the repository builder) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-07 | v0.0.31-dev2 | noticed | v0.0.31-dev2 | - | - | - | maintainer | - |
| 2026-10-08 | v0.0.31 | filed | - | - | - | - | the maintainer | - |
| 2026-10-25 14:21 +0200 | v0.0.51 | seen again | - | - | - | - | - | Seen again on the v0.0.51 final (trees as CHIM models): dbg tp -10474 -73437, aw_aim 58 10: the dark triangle at the wall end by the shore, so not the old tree billboard |
| 2026-10-27 16:58 +0200 | v0.0.53 | seen again | - | - | - | - | - | PERSISTING on the v0.0.53 final with the CHIM trees (27 October 2026, FS-UAE 16 MB, Seyda Neen arrival): the drystone wall x/ex_drystonewall_c_01s1 (CHIM placement 74143, reference 113892, cell -2,-9) shows the wrong shape; stills kept ... |
| 2026-11-01 | v0.0.58 | fixed | - | - | - | - | someone not recorded | fixed; the maintainer's approval not recorded |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-07: reported in v0.0.31-dev2
- 2026-10-07: SEYDA-WALL-SHAPE-31: likely a tree card drawn through a wall: Ray-cast of the reported pose: the dark shape matches the trunk base of a camera-facing tree card standing 230 units behind the wall, depth-tested at the tree's centre.
- 2026-10-25 14:21 +0200: seen again in v0.0.51: Seen again on the v0.0.51 final (trees as CHIM models): dbg tp -10474 -73437, aw_aim 58 10: the dark triangle at the wall end by the shore, so not the old tree billboard
- 2026-10-27 16:58 +0200: seen again in v0.0.53: PERSISTING on the v0.0.53 final with the CHIM trees (27 October 2026, FS-UAE 16 MB, Seyda Neen arrival): the drystone wall x/ex_drystonewall_c_01s1 (CHIM placement 74143, reference 113892, cell -2,-9) shows the wrong shape; stills kept ...

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.45 (19 October 2026)._

<!-- contents start -->
## Contents

- [Reported 2 times before the fix](#reported-2-times-before-the-fix)
- [Timeline](#timeline)
- [Status: 7 October 2026](#status-7-october-2026)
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

## Status: 7 October 2026

Open. Maintainer report from the v0.0.31-dev2 playtest. Likely cause found by a
ray-cast simulation of the reported pose; not yet confirmed with an in-game
capture. No repair yet.

## Symptom

A dark, brown, roughly triangular shape sticks out of the side of a stone wall,
level with the ground, near the shore and the docks. The maintainer had not seen it
in earlier builds.

## Where

Seyda Neen, global XYZ -10474 -73437 135 (local 197 -439 33), looking
north-east toward the docks; map `sn019` (or an overlapping neighbour with the
same content).

## How it happened

The shape is most likely the trunk base of the Bitter Coast tree
`flora_bc_tree_02` (original reference 483210, scale 1.37), which in the
original stands about 230 units behind the dry-stone wall corner
`ex_drystonewall_c_01` (reference 113892). Trees are drawn as camera-facing
cards (sprite type 2, `tools/prepare_tree_sprites.py`, since v0.0.28), and the
card is depth-tested at the depth of the tree's origin, about 107 units along
the view axis here (AmiQuake `R_SetupAndDrawSprite`). The far end of the wall
is about 126 units deep, behind the card, so where the card's dark trunk base
overlaps the wall's far end, the trunk is drawn over it.

Placement, rotation and scale match the original; nothing between v0.0.30 and
v0.0.31-dev2 changed the sprite, its entity or the sprite code. A ray-cast of
the same pose against the v0.0.30 map shows the same shape (575 sprite pixels
over the wall, 573 in dev2). The card turns with the view, so the artifact
appears only from some headings, which is why it was not seen before.

## Why it was not caught

Billboard depth errors only show where a card's lower part overlaps nearer
geometry from particular angles; no check looks for card pixels drawn in front
of geometry that should hide them.

## Reproduction

v0.0.31-dev2 (or v0.0.30): `dbg tp -10474 -73437`, face north-east (about
052), pitch about +10, look at the stone wall on the left.

## Repair

Not done. Options: push the card's depth back by about the trunk radius (or
clamp it); draw the trunk as a small mesh or crossed quads and keep only the
canopy as a card; or orient the card plane at the tree's position instead of
the view plane. Confirm first with an in-game capture (headlamp off and on)
and an OpenMW reference view of the same pose.

## Verification

Pending.

## Prevention

A capture set of tree cards next to walls from several headings.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Distance drawing (horizon, fog, sky, far edges) (`distance-drawing`). Far-plane fog, the skyline fill, distant sprites and resident ground. See [families](README.md#families).

- [CHAMBER-FOG-HIDES-AKULAKHAN-72](CHAMBER-FOG-HIDES-AKULAKHAN-72.md): Akulakhan's Chamber: at the default indoor fog distance the giant and the rope bridge are not drawn from the entrance; only the red fog shows until within about 300 units
- [CHIM-BRIDGE-POP-PIECES-44](CHIM-BRIDGE-POP-PIECES-44.md): Bridges pop into view piece by piece as the player approaches (Balmora)
- [CHIM-STAR-TREES-POP-64](CHIM-STAR-TREES-POP-64.md): Star trees (crossed-plane crowns) pop in and out of view while the camera moves
- [CHIM-TERRAIN-TEXTURE-BLOCKY-43](CHIM-TERRAIN-TEXTURE-BLOCKY-43.md): Roads and paths on the ground look blocky: each texture square is drawn with hard edges instead of blending into its neighbours
- [CHUNK-DETAIL-CULLED-BEFORE-ITS-BUILDING-77](CHUNK-DETAIL-CULLED-BEFORE-ITS-BUILDING-77.md): Windows and other small details of a building disappear at mid distance while the building is still drawn
- [FOG-TOWN-HEAVY-32](FOG-TOWN-HEAVY-32.md): Heavy fog at the Vivec Arena and in Balmora in v0.0.32-dev1
- [GEO-02](GEO-02.md): Seyda Neen ground ends before the world terrain handoff
- [HEART-CHAMBER-FPS-NO-FOG-75](HEART-CHAMBER-FPS-NO-FOG-75.md): Akulakhan's Chamber runs at about 6 frames a second on a Raspberry Pi 4B since the room's fog distance was raised to 900 units
- [HORIZON-FLORA-SPRITES-32](HORIZON-FLORA-SPRITES-32.md): Horizon silhouetting: not yet perfect
- [HORIZON-HOLES-31](HORIZON-HOLES-31.md): Distant buildings break up against the sky
- [HORIZON-POP-29](HORIZON-POP-29.md): Ashlands horizon pops or breaks up while turning
- [LAND-HORIZON-GAPS-29](LAND-HORIZON-GAPS-29.md): Sky visible through gaps in distant resident ground
- [RENDER-FOG-PASS-COST-33](RENDER-FOG-PASS-COST-33.md): The per-pixel fog and day-night sky pass costs 150-210 ms per frame on a slow 68040
- [SHELL-TEXTURE-VOTE-32](SHELL-TEXTURE-VOTE-32.md): Distant shells: door and grille textures win over large sealed areas
- [SKY-FOG-OFF-BACKGROUND-25](SKY-FOG-OFF-BACKGROUND-25.md): With fog off, far pixels outdoors that no surface covered showed a pale solid background instead of the sky
- [SKY-NIGHT-COVER-29](SKY-NIGHT-COVER-29.md): Dense night clouds rarely reveal moons/stars
- [SKY-STARS-28](SKY-STARS-28.md): Enlarged stars cover original night artwork
- [SKY-VISUAL-01](SKY-VISUAL-01.md): Sky-only day/night remap clashed with gray distance fog
- [TREE-PILLAR-28](TREE-PILLAR-28.md): Sprite-tree roots extend into unintended striped pillars
- [TREE-VIEW-FLOAT-38](TREE-VIEW-FLOAT-38.md): Sprite tree appears detached from terrain from particular viewing directions
- [WATER-UNDERWATER-SKY-44](WATER-UNDERWATER-SKY-44.md): Under water the distance shows the sky's clouds instead of blue water

Related bugs in other categories:

- [BC-TREE-FLOATING-60](BC-TREE-FLOATING-60.md): A Bitter Coast tree near cell -2,-8 floats above the ground

<!-- END GENERATED CATEGORY -->
