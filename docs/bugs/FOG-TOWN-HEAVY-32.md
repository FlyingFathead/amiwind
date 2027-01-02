# FOG-TOWN-HEAVY-32: Heavy fog at the Vivec Arena and in Balmora in v0.0.32-dev1

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), in v0.0.35 (date not recorded) |
| Last checked | 8 October 2026, in v0.0.32-dev1, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.32-dev1 (47 releases); the last look: first noticed, 8 October 2026. |
| Filed | By the maintainer, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | Not closed |
| Where | Exterior fog and far drawing, Vivec Arena and Balmora |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.32-dev1 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.32-dev1 (last seen) |
| Severity | medium: Arena shows as a flat silhouette; Balmora looks hazy. |
| Family | Distance drawing (horizon, fog, sky, far edges) (`distance-drawing`) |
| Feature | Day, night and sky (`day-night`) |
| Playtest version | v0.0.32-dev1 |
| From commit | source and engine 978475d |
| CHIM engine version | none: legacy engine |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.32-dev1
- 2026-10-08: HORIZON-FLORA-SPRITES-32: horizon silhouetting, not yet perfect: The maintainer report on dev1: the horizon is meant to follow the highest topography, and the sprite trees break it (partly the maintainer's own call; not a v0.0.32 blocker).
- 2026-10-08: v0.0.32-dev1: v0.0.32-dev1 delivery and smoke test findings: The recorded Seyda Neen maps are rewritten by later image passes (high priority for v0.0.32 final), the Arena and Balmora are heavily fogged, the world disk image is just over 2 GiB and the ...

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.45 (19 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Status: 8 October 2026](#status-8-october-2026)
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

## Status: 8 October 2026

Open. Found in the v0.0.32-dev1 smoke test (FS-UAE, playtest profile). Fog settings measured
identical to v0.0.31 (8 October 2026, below); the Seyda Neen silhouettes are the skyline fill
([HORIZON-FLORA-SPRITES-32](HORIZON-FLORA-SPRITES-32.md)).

## Symptom

From about 1,500 units the Vivec Arena shows only as a flat fog-coloured silhouette; even close up
its upper parts look patchy, with sky and fog showing through. Balmora's buildings also look hazy,
unlike the Balmora look of v0.0.31.

Maintainer evidence from real play of dev1 (8 October 2026, screenshot kept in private evidence):
Seyda Neen, global position -11037 -70598 317 (local 56 270 79), heading 165, pitch -14, game time
13:35. A large flat, fog-coloured "castle" silhouette with a rounded, canopy-like outline stands
behind the town buildings and disappears when walking closer. Cause not established; possibly the
same mechanism as [HORIZON-FLORA-SPRITES-32](HORIZON-FLORA-SPRITES-32.md) (distant flora sprites
drawn as flat fog silhouettes). That record ("Horizon silhouetting: not yet perfect") also holds a
second maintainer screenshot: a fog-coloured wall of vertical spikes and blocks north-west of Seyda Neen.

## Where

Exterior fog and far drawing: the location fog table (`fog-locations.txt`), the far clip and the
distance drawing (`aw_fog.c`, `aw_horizon.c`).

## How it happened

Measured 8 October 2026 (dev1 image readback against the v0.0.31 payload, engine sources at
v0.0.31 against now):

- `id1/world/fog-locations.txt` is byte-identical to v0.0.31 (181 bytes, one line, Balmora 300/250)
  and has no effect by default: location fog is off (`aw_fog_location 0`) and can only shorten the
  distance. The Arena having no line changes nothing.
- `default.cfg`, `default-game.cfg`, `gfx/palette.lmp`, `colormap.lmp`, `fog.lmp`,
  `aw_shared_sky.lmp` and `aw_night_sky.lmp` are byte-identical to v0.0.31.
- The fog and far distance is 540 local units in Balmora, Seyda Neen and the Arena (the town table's
  `draw_distance`; the player's larger setting is capped in converted towns, as in v0.0.31 for
  Seyda Neen and Balmora). The fog runs linearly from about 44 % of that distance to solid at 540.
  `AW_FogDraw`, the far plane and `aw_horizon.c` are unchanged since v0.0.31 apart from the town
  table lookup.
- The Seyda Neen silhouettes that the maintainer reported are the skyline fill, measured on the
  v0.0.31 engine too: [HORIZON-FLORA-SPRITES-32](HORIZON-FLORA-SPRITES-32.md). The new default
  (`aw_skyline_fill 0`) removes the fog-colour columns everywhere, including at the Arena.

So nothing in the fog settings is heavier than in v0.0.31. The Arena canton is far larger than any
Balmora building, so at the town distance of 540 most of it lies in the fog band and the far
cut-off removes pieces of its upper parts ([HORIZON-HOLES-31](HORIZON-HOLES-31.md)). A longer
Arena distance (its region overlap is 896) is a project decision with a frame-time cost to measure.
Balmora's haze has not been compared at a matched pose and time against v0.0.31.

Earlier candidates:

- the fog table: v0.0.32 is the first image whose `fog-locations.txt` is written by the builder
  ([BUILD-NIGHT-TABLES-31](BUILD-NIGHT-TABLES-31.md)); v0.0.31's table reached the disks by hand,
  and the Arena is new and may have no entry or a default one;
- the far clip: large buildings near the limit lose pieces and keep others
  ([HORIZON-HOLES-31](HORIZON-HOLES-31.md)), which matches the patchy upper parts;
- distance detail.

## Why it was not caught

No fog or far-view comparison with the previous release in the image checks.

## Reproduction

dev1 in FS-UAE: `dbg tp vivec_arena`, step back to about 1,500 units; Balmora street views. Compare
the same poses (same time of day) with v0.0.31, and the dev1 `fog-locations.txt` with v0.0.31's.

## Repair

Fog tables and settings: nothing to repair (identical to v0.0.31). The skyline fill columns: the
land-outline default of HORIZON-FLORA-SPRITES-32. Open: the Arena distance (project decision) and a
matched Balmora view.

## Verification

Pending: matched dev1 / v0.0.31 views at fixed poses, headlamp off.

## Prevention

The image step compares its fog table with the last release's and reports changed or missing
locations; matched far views on fixed cameras before a playtest is packaged.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Distance drawing (horizon, fog, sky, far edges) (`distance-drawing`). Far-plane fog, the skyline fill, distant sprites and resident ground. See [families](README.md#families).

- [CHAMBER-FOG-HIDES-AKULAKHAN-72](CHAMBER-FOG-HIDES-AKULAKHAN-72.md): Akulakhan's Chamber: at the default indoor fog distance the giant and the rope bridge are not drawn from the entrance; only the red fog shows until within about 300 units
- [CHIM-BRIDGE-POP-PIECES-44](CHIM-BRIDGE-POP-PIECES-44.md): Bridges pop into view piece by piece as the player approaches (Balmora)
- [CHIM-STAR-TREES-POP-64](CHIM-STAR-TREES-POP-64.md): Star trees (crossed-plane crowns) pop in and out of view while the camera moves
- [CHIM-TERRAIN-TEXTURE-BLOCKY-43](CHIM-TERRAIN-TEXTURE-BLOCKY-43.md): Roads and paths on the ground look blocky: each texture square is drawn with hard edges instead of blending into its neighbours
- [CHUNK-DETAIL-CULLED-BEFORE-ITS-BUILDING-77](CHUNK-DETAIL-CULLED-BEFORE-ITS-BUILDING-77.md): Windows and other small details of a building disappear at mid distance while the building is still drawn
- [GEO-02](GEO-02.md): Seyda Neen ground ends before the world terrain handoff
- [HEART-CHAMBER-FPS-NO-FOG-75](HEART-CHAMBER-FPS-NO-FOG-75.md): Akulakhan's Chamber runs at about 6 frames a second on a Raspberry Pi 4B since the room's fog distance was raised to 900 units
- [HORIZON-FLORA-SPRITES-32](HORIZON-FLORA-SPRITES-32.md): Horizon silhouetting: not yet perfect
- [HORIZON-HOLES-31](HORIZON-HOLES-31.md): Distant buildings break up against the sky
- [HORIZON-POP-29](HORIZON-POP-29.md): Ashlands horizon pops or breaks up while turning
- [LAND-HORIZON-GAPS-29](LAND-HORIZON-GAPS-29.md): Sky visible through gaps in distant resident ground
- [RENDER-FOG-PASS-COST-33](RENDER-FOG-PASS-COST-33.md): The per-pixel fog and day-night sky pass costs 150-210 ms per frame on a slow 68040
- [SEYDA-WALL-SHAPE-31](SEYDA-WALL-SHAPE-31.md): Dark shape pokes out of a stone wall by the Seyda Neen shore
- [SHELL-TEXTURE-VOTE-32](SHELL-TEXTURE-VOTE-32.md): Distant shells: door and grille textures win over large sealed areas
- [SKY-FOG-OFF-BACKGROUND-25](SKY-FOG-OFF-BACKGROUND-25.md): With fog off, far pixels outdoors that no surface covered showed a pale solid background instead of the sky
- [SKY-NIGHT-COVER-29](SKY-NIGHT-COVER-29.md): Dense night clouds rarely reveal moons/stars
- [SKY-STARS-28](SKY-STARS-28.md): Enlarged stars cover original night artwork
- [SKY-VISUAL-01](SKY-VISUAL-01.md): Sky-only day/night remap clashed with gray distance fog
- [TREE-PILLAR-28](TREE-PILLAR-28.md): Sprite-tree roots extend into unintended striped pillars
- [TREE-VIEW-FLOAT-38](TREE-VIEW-FLOAT-38.md): Sprite tree appears detached from terrain from particular viewing directions
- [WATER-UNDERWATER-SKY-44](WATER-UNDERWATER-SKY-44.md): Under water the distance shows the sky's clouds instead of blue water

<!-- END GENERATED CATEGORY -->
