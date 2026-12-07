# CHAMBER-FOG-HIDES-AKULAKHAN-72: Akulakhan's Chamber: at the default indoor fog distance the giant and the rope bridge are not drawn from the entrance; only the red fog shows until within about 300 units

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Open, since 6 December 2026, in v0.0.72-dev6 |
| Last checked | 6 December 2026, in v0.0.72-dev6, a report (time not recorded) |
| Status reason | Fixed in source in v0.0.72-dev7 (aed9950d, after v0.0.72-dev6), 6 December 2026; not in a release yet. |
| Filed | By a worker, on 6 December 2026 at 18:00 UTC, in v0.0.72-dev6 |
| Closed | Not closed |
| Where | Akulakhan's Chamber (map rifa4ef181ed, Interior, Morrowind.esm), the arrival ledge at local XYZ -24 320 449, global XYZ N/A (interior), facing north 002, tilt 0; also side on from local -700 1080 at heights 700 to -1000, facing east 090, tilt 0; the large-room fog of this room |
| Map | `rifa4ef181ed` (interior, the base game; map file `maps/rifa4ef181ed.chim`) |
| Coordinates | local -24 320 449; facing N 002, tilt P:0; cell Akulakhan's Chamber; from a picture's debug HUD |
| Clicked on | `dagoth_ur_2`, Dagoth Ur, reference 262014; entity entity 11 / frame bounds pick; model `progs/c_a2b24f2d42df_k.mdl`; position -15.2 493.8 432.4; pinned lines: `PINNED: entity 11 / frame bounds pick`<br>`class/name: aw_npc / Dagoth Ur`<br>`source id: dagoth_ur_2`<br>`source ref: 262014`<br>`model: progs/c_a2b24f2d42df_k.mdl`<br>`server runtime: frame 74 / skin 0 / health 1000.0 of 1000 (record)`<br>`scene: rifa4ef181ed / hit -17.3 455.1 464.8`<br>`server local XYZ: -15.2 493.8 432.4`<br>`global XYZ: unavailable` |
| First noticed | 6 December 2026, in v0.0.72-dev6 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.72-dev6 (last seen) |
| Severity | medium: On entering the final chamber the player does not see the giant at its centre, nor the bridge below, until close by; raising the indoor fog distance in the options shows more, at a frame cost not yet measured. |
| Family | Distance drawing (horizon, fog, sky, far edges) (`distance-drawing`) |
| Feature | The fight in the chamber of the Heart (`quest-main-ending-chamber-fight`) |
| Playtest version | v0.0.72-dev6 |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM 0.2.2, engine unknown, world format 0.11 |
| Unknown because | the build receipt does not record source commit, engine commit, world commit |
| Platform or emulator | FS-UAE, scripted session, 32 MB Fast, JIT, deterministic=1 |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.72-dev7 (aed9950d, after v0.0.72-dev6) | 2026-12-06 | gate 16640 | A large room may carry its own draw floor; Akulakhan's Chamber draws to at least 900 units, so Akulakhan shows from the ledge |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-12-06: reported in v0.0.72-dev6
- 2026-12-06: fixed in source: a gated commit, v0.0.72-dev7 (aed9950d, after v0.0.72-dev6); gate 16640: A large room may carry its own draw floor; Akulakhan's Chamber draws to at least 900 units, so Akulakhan shows from the ledge

<!-- END GENERATED TIMELINE -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Distance drawing (horizon, fog, sky, far edges) (`distance-drawing`). Far-plane fog, the skyline fill, distant sprites and resident ground. See [families](README.md#families).

- [CHIM-BRIDGE-POP-PIECES-44](CHIM-BRIDGE-POP-PIECES-44.md): Bridges pop into view piece by piece as the player approaches (Balmora)
- [CHIM-STAR-TREES-POP-64](CHIM-STAR-TREES-POP-64.md): Star trees (crossed-plane crowns) pop in and out of view while the camera moves
- [CHIM-TERRAIN-TEXTURE-BLOCKY-43](CHIM-TERRAIN-TEXTURE-BLOCKY-43.md): Roads and paths on the ground look blocky: each texture square is drawn with hard edges instead of blending into its neighbours
- [FOG-TOWN-HEAVY-32](FOG-TOWN-HEAVY-32.md): Heavy fog at the Vivec Arena and in Balmora in v0.0.32-dev1
- GEO-02 (no report page): Seyda Neen ground ends before the world terrain handoff
- [HORIZON-FLORA-SPRITES-32](HORIZON-FLORA-SPRITES-32.md): Horizon silhouetting: not yet perfect
- [HORIZON-HOLES-31](HORIZON-HOLES-31.md): Distant buildings break up against the sky
- [HORIZON-POP-29](HORIZON-POP-29.md): Ashlands horizon pops or breaks up while turning
- [LAND-HORIZON-GAPS-29](LAND-HORIZON-GAPS-29.md): Sky visible through gaps in distant resident ground
- [RENDER-FOG-PASS-COST-33](RENDER-FOG-PASS-COST-33.md): The per-pixel fog and day-night sky pass costs 150-210 ms per frame on a slow 68040
- [SEYDA-WALL-SHAPE-31](SEYDA-WALL-SHAPE-31.md): Dark shape pokes out of a stone wall by the Seyda Neen shore
- [SHELL-TEXTURE-VOTE-32](SHELL-TEXTURE-VOTE-32.md): Distant shells: door and grille textures win over large sealed areas
- [SKY-FOG-OFF-BACKGROUND-25](SKY-FOG-OFF-BACKGROUND-25.md): With fog off, far pixels outdoors that no surface covered showed a pale solid background instead of the sky
- SKY-NIGHT-COVER-29 (no report page): Dense night clouds rarely reveal moons/stars
- [SKY-STARS-28](SKY-STARS-28.md): Enlarged stars cover original night artwork
- [SKY-VISUAL-01](SKY-VISUAL-01.md): Sky-only day/night remap clashed with gray distance fog
- [TREE-PILLAR-28](TREE-PILLAR-28.md): Sprite-tree roots extend into unintended striped pillars
- [TREE-VIEW-FLOAT-38](TREE-VIEW-FLOAT-38.md): Sprite tree appears detached from terrain from particular viewing directions
- [WATER-UNDERWATER-SKY-44](WATER-UNDERWATER-SKY-44.md): Under water the distance shows the sky's clouds instead of blue water

Related bugs in other categories:

- [INTERIOR-FAR-BLANK-MANOR-56](INTERIOR-FAR-BLANK-MANOR-56.md): In Ald'ruhn's Manor District the far parts appear as blank spots instead of fading into dark grey, and the room is slow

<!-- END GENERATED CATEGORY -->
