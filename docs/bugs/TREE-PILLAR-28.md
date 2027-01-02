# TREE-PILLAR-28: Sprite-tree roots extend into unintended striped pillars

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), in v0.0.19 (date not recorded) |
| Last checked | Not checked since it was reported |
| Status reason | Not seen or checked since it was reported (62 releases); the last look: none recorded. |
| Filed | By someone not recorded, on a date not recorded, in a version not recorded |
| Closed | Not closed |
| Where | Sprite trees, root sampling beneath the sprite |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | unknown |
| Reproduction | always |
| Duplicate of | no |
| Persists in | unknown |
| Severity | medium: Striped pillars under tree roots; visible artefact. |
| Family | Distance drawing (horizon, fog, sky, far edges) (`distance-drawing`) |
| Feature | Vvardenfell exteriors (`exterior-world`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-04: TREE-PILLAR-28: unintended pillar beneath sprite-tree roots (OPEN) (part 1 of 2): 4 October v0.0.29 source-candidate update: the maintainer's transform lead was investigated.
- 2026-10-04: TREE-PILLAR-28: unintended pillar beneath sprite-tree roots (OPEN) (part 2 of 2): Reproduction to verify: locate the pictured tree and inspect its base from several angles on the slope.

<!-- END GENERATED TIMELINE -->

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
- [SEYDA-WALL-SHAPE-31](SEYDA-WALL-SHAPE-31.md): Dark shape pokes out of a stone wall by the Seyda Neen shore
- [SHELL-TEXTURE-VOTE-32](SHELL-TEXTURE-VOTE-32.md): Distant shells: door and grille textures win over large sealed areas
- [SKY-FOG-OFF-BACKGROUND-25](SKY-FOG-OFF-BACKGROUND-25.md): With fog off, far pixels outdoors that no surface covered showed a pale solid background instead of the sky
- [SKY-NIGHT-COVER-29](SKY-NIGHT-COVER-29.md): Dense night clouds rarely reveal moons/stars
- [SKY-STARS-28](SKY-STARS-28.md): Enlarged stars cover original night artwork
- [SKY-VISUAL-01](SKY-VISUAL-01.md): Sky-only day/night remap clashed with gray distance fog
- [TREE-VIEW-FLOAT-38](TREE-VIEW-FLOAT-38.md): Sprite tree appears detached from terrain from particular viewing directions
- [WATER-UNDERWATER-SKY-44](WATER-UNDERWATER-SKY-44.md): Under water the distance shows the sky's clouds instead of blue water

Related bugs in other categories:

- [CHIM-BC-TREE-PYRAMID-BOX-47](CHIM-BC-TREE-PYRAMID-BOX-47.md): Bitter Coast trees (flora_bc_tree family) look like a pyramid trunk with a flat box floating above it
- [HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47](HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47.md): Some mushrooms in the Seyda Neen region cannot be picked: a tree sprite blocks the pick

<!-- END GENERATED CATEGORY -->
