# World tree sprites and the Balmora comparison zone

_Last updated with AmiWind v0.0.72-dev5 (5 December 2026)._

<!-- contents start -->
## Contents

- [The plant's aim beside a sprite tree (5 December 2026)](#the-plants-aim-beside-a-sprite-tree-5-december-2026)
- [Floating trunks and the base depth push (6 November 2026)](#floating-trunks-and-the-base-depth-push-6-november-2026)
- [Open sprite-root regression - 4 October 2026](#open-sprite-root-regression---4-october-2026)
- [Study: cheap trees with some depth (29 October 2026)](#study-cheap-trees-with-some-depth-29-october-2026)
  - [Tree type 2 for Solstheim: the star prism and the baked copies (10 November 2026)](#tree-type-2-for-solstheim-the-star-prism-and-the-baked-copies-10-november-2026)
  - [The rally-game trees: picture planes from the original (22 November 2026)](#the-rally-game-trees-picture-planes-from-the-original-22-november-2026)
  - [Bloodmoon: Solstheim's forests (29 October 2026)](#bloodmoon-solstheims-forests-29-october-2026)
- [Balmora mesh exclusion](#balmora-mesh-exclusion)
- [Reproducible shared sprite conversion](#reproducible-shared-sprite-conversion)
- [Scale and visibility investigation](#scale-and-visibility-investigation)
- [Acceptance](#acceptance)
- [Converter evidence after v0.0.27](#converter-evidence-after-v0027)
- [Current development checkpoint: Trees and Grass](#current-development-checkpoint-trees-and-grass)
- [Reserves fail fast (11 October 2026)](#reserves-fail-fast-11-october-2026)

<!-- contents end -->

## The plant's aim beside a sprite tree (5 December 2026)

A solid sprite tree is two things: the picture the client draws, which no trace meets, and a placement of a model with
no faces that keeps the trunk and roots solid for walking (named with the sprite recipe's `#collision_only` mark in the
open world, under its flora name in the rooms). The plant's aim (`engine/aga/src/aw_harvest_runtime.c` `target()`)
casts the view ray 72 units and skips a plant behind the first thing the ray meets, unless the plant's centre is inside
that solid (HARVEST-PLANTS-IN-COLLISION-33). The trunk's collision was that first thing, so a mushroom or fungus beside
the tree's picture could not be aimed at or picked
([HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47](bugs/HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47.md)).

Now the plant's aim looks with the eye's sight. The scene's three harvest calls (the aim's distance, the name, the
pick) set it for their own call and put the old value back when the call returns. While it is set, the CHIM clip skips
only a placement whose model has no faces and a flora name by the builder's own rule (`tools/chim/frame_map.py`
`flora_wall_model`: under `f/`, a name starting with `flora`, or the `#collision_only` mark). Everything else stops the
ray as before:

- drawn models of any name;
- a model with no faces of any other name (a room's collision-only wall tile, a ring with no faces);
- the world, the doors and other edicts, the frame maps' wall boxes, the authored barriers and the town scenery
  catalogue.

Walking, shots and every other trace never see the sight, so the trunk stays solid. During a pick, the witnesses of an
owned plant's theft look with it clear.

On the v0.0.72-dev4 build's stores, the rule passes these models with no faces:

- 84 in the open world: 80 with the mark and 4 ash trees without it;
- 49 in the rooms, all flora.

It keeps these models with no faces solid to the aim:

- 2 room wall tiles;
- the ring in the Solstheim store.

Host tests:

- `tests/aga_chim_world_test.c` `sight` and `roomsight`: a frame and a room;
- `tests/aga_scene_test.c`: the wrappers;
- `tests/test_tree_sight.py`: the source contracts.

A plant standing right behind the trunk can now be picked through it as well, as through the picture. The alternative
tree crowns of the test builds (`aw_tree_crowns` 1 to 5) are drawn models and keep stopping the ray; that path is not
checked in game.

## Floating trunks and the base depth push (6 November 2026)

Since v0.0.58 the bottom quarter of every tree card's rows was depth-tested an eighth of the card's width behind the
card, so that one trunk base by the Seyda Neen shore wall no longer drew over the wall
([SEYDA-WALL-SHAPE-31](bugs/SEYDA-WALL-SHAPE-31.md)). The card is flat, so the ground just behind a trunk lies inside
that distance almost everywhere on a slope: it covered the pushed rows, and the trunk ended in a flat horizontal cut
above the ground (BC-TREE-FLOATING-60 in the [bug register](BUGS.md)). The baked cards themselves reach the ground:
each holds its model from the lowest to the highest vertex, so the trunk of a Bitter Coast tree goes well into the
terrain under it.

Now the push is kept only where it was meant to work: the builder marks a card (`"aw_depth_push" "1"`) when its pushed
rows (the bottom quarter, an eighth of its width around the trunk) meet the box of a wall, building or rock of the
frame; trees and other flora never count (`tools/chim/frame_map.py` `flora_push_refs`, for the town, special and
region frame maps alike). On the v0.0.61-dev1 build that is 124 of the 885 cards (14 %), the Seyda Neen shore wall's
among them; the other 761 keep their plane's depth. The engine pushes only the marked cards; the earlier method
(every card) stays in the engine source for tests, and the like-for-like comparison runs the v0.0.61-dev1 engine
against the new one on the same image and poses. No triangles are added. This is in v0.0.61-dev3; the shore wall pose in
Seyda Neen after the change has not yet been seen in game.

## Open sprite-root regression - 4 October 2026

A maintainer screenshot from the post-release v0.0.28 playtest shows an unintended
vertically striped pillar beneath a sprite-tree trunk on a slope. The exact
placement still needs target replay. A source reproduction found a scale and
authored-origin mismatch between projected geometry and sprite texture gradients.
The old rasterizer produced 90 incorrect pixels of 105 checked; the corrected
v0.0.29 candidate passes seven real projection/raster cases. Assets, transforms
and collision are unchanged. Native root/contact acceptance remains pending. Do not treat earlier sprite conversion
checks as acceptance of this root/contact defect; preserve original intended
roots when investigating. See
[TREE-PILLAR-28](BUGS.md).

Development after v0.0.27; not yet an enabled world-wide runtime feature.

Use the original source placements, positions and scales. Bake one shared sprite
image per tree model rather than a fresh image for every placement or scale.
Billboard trees deliberately approximate the original three-dimensional view;
tilted trunks, collision and interactive stumps need explicit preservation checks.
Never silently omit non-unit scales or replace container state with decoration.
Generated sprites, original inputs and preview images remain private.

## Study: cheap trees with some depth (29 October 2026)

The maintainer asked how trees could stay cheap and still have some dimensionality. Two classic bitmap
techniques, both drawing one baked tree image (branches and foliage in the picture, transparent around the outline)
instead of modelled geometry:

| Technique | Seen from above | Pieces | What it gives | What it costs |
| --- | --- | --- | --- | --- |
| Camera-facing billboard (what the sprite trees are today; Daggerfall-style) | One line turning around the trunk | 1 panel | The same full tree from every side; the cheapest fill | Flat: no parallax, the tree turns with the player; a slope shows its root edge |
| Crossed planes, 2 panels at 90 degrees | A cross | 4 half-panels | Fixed in the world: real parallax while walking past, no turning | Twice the panels; the edge-on panel shows as a thin line at 45 degree steps; more overdraw |
| Crossed planes, 4 panels at 45 degrees | An eight-spoked star | 8 half-panels | A rounder crown from every side, steadier silhouette | Four times the panels and the overdraw of one billboard |

Each full panel crosses the trunk, so N panels make 2N half-panels around it. The engine already has the pieces
for the star (the maintainer's pick, 29 October 2026: seen from above, two crossed planes that together make eight
half-planes): Quake's SPR_ORIENTED sprite keeps its own angle in the world (engine/aga/src/r_sprite.c), so a
tree becomes four oriented sprites at 0, 45, 90 and 135 degrees on the trunk, the same sprite pixels the billboard
uses, no new sprite format. The cost is four sprites drawn instead of one, which is why it belongs near the player
only. Still to check in our engine: that intersecting sprites sort per pixel (the depth test and write of the
sprite spans), so the planes cut each other cleanly. Crossed panels stay fixed in the world
(a placed model, like any static mesh), while a billboard turns to face the camera every frame.

A fourth kind, from the maintainer (29 October 2026): **directional sprites**, eight views of the tree baked at 45
degree steps, one camera-facing panel that shows the view for the angle the player looks from (the classic
eight-rotation sprite). It reads as solid from every side at a billboard's fill cost; the price is eight images per
tree model in memory instead of one; five with mirroring (the three mirrored views drawn from their opposites, as
the classic games did; a mirrored tree reads as natural). Daggerfall's own trees are single-image billboards; its
eight-direction sprites are its creatures and people. Two things to know: the draw cost per frame is the same as a
billboard (one panel, only the picture changes), and it is still a camera-facing panel, so on its own it does not
fix the pick (HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47): the pick trace must skip sprite panels either way. Quake's
sprite format has no view-angle frame choice; the engine needs that added.

**Distance levels (the maintainer, 29 October 2026: world streaming could have a level of detail where trees turn from
billboards into crossed planes or eight-sided sprites as they come nearer).** The tree's form
picked by distance in the streamer: crossed panels (or directional sprites) near the player and wherever a harvest
plant grows at the tree's foot, plain billboards far away. The switch distance is a measured number, with a margin
so trees do not flicker between forms at the boundary. And the nearest level can be the tree itself (the maintainer, 29 October 2026: with a streaming world, the tree can
simply be loaded in as the player gets closer): the original mesh streamed in
within a short radius, like any other cell content, and dropped again as the player moves on, so only the few trees
around the player cost mesh memory and drawing. Type 2's levels, nearest first: the mesh, crossed panels or
eight-direction sprites, the billboard. The Balmora mesh zone (below) gives the measured cost of a mesh tree to set
the radii from. Both stay selectable (the maintainer, 29 October 2026:
tree type 1 is the billboard and tree type 2 the new method), as a saved setting like the Arena Pit types: tree type 1
is the billboard of today, type 2 the new form with depth and the distance switch. This is the fix direction of
[HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47](bugs/HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47.md).

For AmiWind's budget, the cost that matters is fill (overdraw of the transparent pixels) and the panel count per
leaf, not the image: all three can share the one baked image per tree model this page already requires (crossed
panels can use side views baked at their angles). Candidates to measure, like for like at 32 MB Fast:
- billboards everywhere (today);
- two crossed panels near the player, billboards past a distance (the depth where it shows, the cheap path where
  it does not);
- four panels only for the few large landmark trees.

The checks under "Acceptance" apply unchanged: collision, roots on slopes (TREE-PILLAR-28), leaf membership of the
wider footprint, measured frame times and heap. Not started; a study item, nothing enabled.

### Tree type 2 for Solstheim: the star prism and the baked copies (10 November 2026)

Crossed panels need see-through texels, and CHIM model faces have none: the surface renderer has no masked face kind
(see-through index 255 exists only for sprites and 2D pictures; CHIM-MODEL-FENCE-FACES-64, the same cause as
ROOM-DECAL-ALPHA-62). The near copy is therefore a closed opaque volume, decided for the project on 10 November 2026:
seen from above a four-pointed star (four long points with inner corners between them), a crown of stacked tiers each
smaller than the one below, starting where the model's needles start so the bare trunk shows, on a hexagonal bark
trunk (six faces, no caps: the crown covers its top and the ground its foot). Every face is an ordinary face, so the
CHIM model path draws it as it is. The needle faces take an opaque texture baked from the model's side view, its
see-through texels filled from their neighbours.

| Copy | Tool | Form | Cost per tree |
| --- | --- | --- | --- |
| Near: star prism | `tools/chim_tree_star.py` | 3 tiers of 8 sides (the top one closes on a point), hexagonal trunk | 30 faces (472-724 for the model) |
| Far: billboard | `tools/chim_tree_copies.py` | one camera-facing sprite (the shared tree sprite bake) | 1 sprite |
| Baked side views | `tools/chim_tree_copies.py` | four oriented sprites at 0, 45, 90 and 135 degrees, each with its outline polygon | texture source, route C |

Settings live in `config/tree-copies.json`: the tiers (2-4), the star's point depth, the tier overlap, the shade of
the inner corners, the texture scale, undersides (off), the trunk's sides (6), the needle texture (baked), the star
angles and the outline's point count. Sizes come from each model's vertices: the crown starts at the lowest vertex of
a see-through (needle) material, a tier reaches as far as the crown reaches in its height band, and the trunk's width
is the bark's (the opaque material nearest the axis) at the foot and just under the crown. Collision stays the
model's own.

Only the Solstheim test stages use this: `tools/build.py --chim-sol-test CELLS --chim-sol-tree-copies star` runs the
chim-sol stage through `chim_tree_star.py` and adds the stage chim-sol-trees for the baked copies; unset, nothing
changes. The base CHIM stage reads none of these files and keeps its key (tests/test_tree_copies.py). Measured on the
densest Solstheim forest frame: the median view falls from 45,964 to 6,096 faces
([SOLSTHEIM-FIRST-FRAME-v0.0.64.md](performance/SOLSTHEIM-FIRST-FRAME-v0.0.64.md)). Still to do: the distance level
in the engine (star prisms in a near ring, billboards beyond) and the frame time on the emulator and the Pi.

### The rally-game trees: picture planes from the original (22 November 2026)

On the Raspberry Pi 4B the frame rate fell to about 8 frames a second among the spruces of the Brodir Grove Region,
and most of Solstheim is that kind of forest. The renderer counters of the same forest frame (-23,20) on FS-UAE show
where the time goes: the spruces' faces. Each tree is 472 to 724 faces after the converter; every front face is
clipped face by face down the terrain tree (22,000 to 59,000 nodes visited a frame at fog 540), and the brush models
take 41 to 60 % of the renderer's time, more than the edges, spans and fill that follow. The maintainer's direction:
the trees of the 1990s rally games, the trunk in polygons and the crown as a few flat pictures.

`tools/chim_tree_rally.py` builds them from each original spruce model:

- seen from above, the crown is cut into wedges by vertical planes through the trunk's axis: 4 planes = 8 panes;
- each plane is one flat face per side (a mirrored copy behind it), cut to the convex outline of what it shows (at
  most 8 corners), with a picture rendered offline from the original crown: its needle textures with their
  see-through texels, its vertex colours and tint, at one texel per map unit, supersampled three times;
- two kinds of picture: the whole crown seen across the plane (silhouette), or only the needles in that plane's own
  wedge (slice: every needle in exactly one plane);
- the trunk: the model's own 120 bark triangles (original), or a tapered bark prism of 6 faces (prism), as wide as
  the bark at its foot and its top, with the bark's own texel density;
- all panes of one model share one picture atlas (the converter's baked-panel material), made a see-through texture:
  palette index 255 wherever the picture is clear;
- collision stays the model's own.

The panes are see-through model faces, not sprites: the engine draws such faces in its see-through pass, off the edge
list and off the face-by-face clip down the terrain tree, depth-tested per texel, and they go through the CHIM model
path that already carries the trees. Sprites would be entities (512 static entities, shared with torches and lights,
against 321 trees in the frame) and CHIM placements have no sprite path. That pass drew the see-through faces of
placed models from the world's origin, so outdoors they were not drawn at all and every face past its list was
drawn solid (the spruce needle cards show as solid sheets): `aw_seethrough_placed 1` draws them from each placement's
own origin ([FENCE-PLACED-ORIGIN-68](BUGS.md)). The panes need it. The default, 2, does so in the rooms only (the
hammocks' cloth, HAMMOCK-CANVAS-NOT-DRAWN-70); outdoors stays as before until the pictures are seen.

Settings in `config/tree-copies.json` under `rally`: planes, the picture kind, the trunk, texels per map unit,
supersampling, the coverage a texel needs to be solid, the outline's corners. A test image built with
`--chim-sol-tree-copies rally-switch` (recipe `config/recipes/miniwind-solstheim-rally.json`) holds the original trees
and four rally methods in one store, picked in game by `aw_tree_crowns` at the next map load: 2 silhouette with the
original trunk, 3 slice with the original trunk, 4 silhouette with the prism, 5 slice with the prism.
`--chim-sol-tree-copies rally` builds the rally trees alone. Nothing else changes: no base stage reads the rally tool.

Measured on the built frame -23,20 (one-frame test build, the same builder and data for every method):

| Frame -23,20 | original trees | 2 silhouette, original trunk | 3 slice, original trunk | 4 silhouette, prism | 5 slice, prism |
| --- | --- | --- | --- | --- | --- |
| Faces per spruce | 472 to 724 | 128 (8 panes, 120 trunk) | 128 | 14 (8 panes, 6 trunk) | 14 |
| Tree faces placed (321 trees) | 204,640 | 41,088 | 41,088 | 4,494 | 4,494 |
| Faces drawn per view, median / maximum | 45,964 / 61,175 | 12,330 / 23,418 | 12,330 / 23,418 | 4,985 / 15,780 | 4,985 / 15,780 |
| Tree models' render bytes | 1,785,920 | 451,664 | 451,064 | 86,980 | 86,380 |
| Ring peak: model bytes / texture bytes | 3,084,564 / 75,360 | 2,019,576 / 975,920 | 2,019,072 / 975,920 | 1,725,476 / 975,920 | 1,724,972 / 975,920 |
| Ring peak, all | 3,173,492 | 3,009,064 | 3,008,560 | 2,714,964 | 2,714,460 |
| Picture atlases (14 models) | none | 320 x 112 to 576 x 160 texels, 57,120 to 122,400 bytes with mip levels each | as 2 | as 2 | as 2 |

The pictures cost texture memory (about 0.9 MB more texture bytes in the frame's ring peak) and save more in model
bytes. The median view of the frame falls below Vvardenfell's median (7,562 faces) with the prism trunk. Their fill is the see-through pass's per-texel cost, which a face count does not show: the frame time on
FS-UAE and the Pi 4B, the pass's own counters (`dbg rcount`: faces, texels visited and written) and the pictures go
to the maintainer before any default is chosen. Still to do: a distance level (rally trees far, the spruce near) if
the numbers call for it.

### Bloodmoon: Solstheim's forests (29 October 2026)

The maintainer, on why this matters most for Bloodmoon: Solstheim has a very large number of spruce trees drawn in an
inefficient way, which makes it a real performance sink. Bloodmoon is not in the build yet: the builder
converts the base game only ([BUILD-EXPANSIONS-31](bugs/BUILD-EXPANSIONS-31.md); both expansions, exteriors and
interiors, are step 7 of the [roadmap](ROADMAP.md)), so this plan is ready before Solstheim's cells are. His direction: do them in the traditional rally
style, the way the rally games of the 1990s lined their tracks with whole forests of crossed-plane trees.

A spruce is close to the best case for that: tall, narrow and much the same from every side, so the eight-plane
star (four oriented sprites at 45 degrees) reads as a solid tree, and a cone of plain billboards reads well at a
distance. The plan for Solstheim, when its exteriors come in:
- tree type 2 from the start, with the distance levels above: the mesh only close up and only where needed (a
  harvest plant at its foot, a tree the player can bump into), the star in the middle, billboards far;
- one shared sprite set per spruce model, baked once (as this page requires for every tree);
- first step, before any design: a census of Solstheim's tree and shrub references (models, counts per cell,
  scales) from the builder's own inventory, and the frame time of a dense forest cell with meshes against
  billboards, like for like at 32 MB Fast. No Solstheim figure is measured yet.

## Balmora mesh exclusion

`config/world-flora.json` defines a staged compiler selection policy. Its source
XY rectangle is [-32768, -24576] to [-8192, 0], with Z unrestricted. It is derived
from the outer Balmora core in `config/balmora.json`, not from an expanded loading
apron. This is 24,576 source units per side, or 6,144 at the current 0.25 conversion
scale. A mismatch with the current town bounds must fail validation.

Use transformed whole-object bounds for intersection, including scale and tilt.
Objects touching the exclusion remain meshes across loading copies. The current
base-game audit identifies 68 existing Balmora tree references plus three
outside-origin footprints touching the boundary: 71 mesh-policy references,
9,002 sprite-policy references outside. The three extras require explicit
mesh coverage; the selection count alone does not establish their implementation.

The policy helper preserves source identity and exact transforms and rejects
invalid values and duplicate source keys. Its receipt states runtime activation
is false. Consumer integration, collision, bounded residency, heap auditing and
target crossings must pass before enabling the overlay or claiming completion.

## Reproducible shared sprite conversion

`tools/prepare_tree_sprites.py` accepts your owned game installation, a hashed
exterior tree census, a 768-byte palette and an output directory outside the
checkout. The census contains `master_sha256` (or `source_sha256`) and
`references` (or `placements`), each with model, source record type, cell,
reference number, position, rotation and scale. It must match your base master.

```sh
python tools/prepare_tree_sprites.py --data-files /path/to/owned/Data\ Files \
  --census /private/tree-census.json --palette /private/palette.lmp \
  --out /private/tree-sprites-001 --jobs 8
```

Quote paths containing spaces on your host. The same Python entry point works
on Windows and Linux. Repeated `--model` arguments select an explicitly marked
diagnostic subset. `--policy` selects another reviewed exclusion configuration.
The default consumes `config/world-flora.json` and writes each placement's
mesh/sprite decision, exact source transform and identity into `tree-sprites.json`.
Images are shared per model; their stable names do not depend on town-local indices.
The tool rejects source mismatches, missing models, invalid transforms and
incomplete export. Output creation refuses an existing directory.

The guided build runs this conversion as its `world-flora-assets` stage (without
`--census`: the stage takes its own inventory), then `prepare_world_flora.py` as
`world-flora`, and the image installs the overlay in the world and both towns.
Every normal AGA build does this; `--no-tree-sprites` leaves it out for debugging
only ([world flora default](LINUX_BUILD.md#world-flora-default)). The
scale-aware runtime path remains pending. A successful bake is not permission to
package unsupported instances or omit their collisions.

## Scale and visibility investigation

Observed 3 October 2026 in the v0.0.27 source: `prepare_quake.py` skips placements
whose scale differs from one by more than 0.02. The existing static sprite path
does not carry an instance scale. Extending the current path must scale quad
extents, leaf linkage and distance/culling bounds together, retain scale one for
legacy messages, validate finite positive scales, and account for added memory.

The loader's sprite bounds use header half-width/height, while frames may have
asymmetric origins. That can underestimate a frame footprint; its radius also
needs tracing. This is source evidence, not a reproduced target rendering bug.
Proposed repair: derive conservative bounds from actual frames (including grouped
frames), then use the same instance scale throughout rendering and visibility.
Do not enlarge geometry without updating leaf membership.

## Acceptance

Compare small and large instances, canopy clipping at leaf boundaries, camera
turning and vertical views, collision and both-direction map crossings. Compare
Balmora mesh performance with sprite regions using measured frame times and the
heap watcher/profiler. Audit exact final assets and packaged map payloads. Private
preview bakes and host tests do not establish Amiga gameplay acceptance.

## Converter evidence after v0.0.27

On 3 October 2026, the public converter baked all 51 base-game exterior
tree/stump model types privately and retained all 9,073 original references in
its selection receipt: 71 mesh-policy references, 9,002 sprite-policy references.
Eight Python workers completed the bake in 2.563 seconds; all SPR headers,
pixel lengths and recorded hashes passed independent readback. Ten focused
policy/converter tests passed on Windows Python. Generated images remain private.

The complete image set contains 3,642,006 pixel bytes. That is the sum across
all models, not a per-map loading estimate or permission to load every tree type.
Only required types should be resident, with per-map counts and bytes audited.
The normal image pipeline and scale-aware runtime remain unintegrated; no new
playtest, collision acceptance or performance gain is claimed by this result.

## Current development checkpoint: Trees and Grass

The next intended release is v0.0.28. Existing rocks and giant mushrooms,
including closed caps, remain. Original vegetation placements and sizes are
retained; Balmora remains a mesh-foliage comparison zone.

The automatic inventory/bake now covers 19,984 exterior references, 90 exported
geometries and 76 shared sprite images. Stateful containers remain mesh fallbacks;
2,062 ivy/lilypad references are explicitly deferred. This extends the earlier
51-model tree-only result, rather than replacing its historical evidence.

The scale-aware runtime is now applied in development source. Its first snapshot
passed 569 Linux tests (three skips), the native scale fixture and an asset-free
Amiga compile in Docker. Later float-pose and integration changes require fresh
validation. Normal builder installation and target acceptance remain incomplete;
the earlier statements that the runtime patch was unapplied are historical.

Four diagnostic retained-map overlays passed host content/reserve checks. A dense
grass region instead failed the entity reserve, as recorded in the bug journal.
An opt-in collision-packing comparison is implemented but not yet accepted.
No new playable image or FPS improvement is claimed. Final map and sprite memory
auditing, matching packaging and target lifecycle tests remain required.

## Reserves fail fast (11 October 2026)

The world flora stage reads every open-world map's scenery first (brush models against the 240 models + sprites
reserve, clipnodes against 32,767; in parallel, no compile) and converts the maps already at 70 % or more of a
reserve before all others, largest first. If one of those cannot be packed, the stage stops at once with the map
and the reserve it passes (`conversion-status.json` lists them under `budget_first`), instead of failing after
hundreds of maps. On the v0.0.36-dev5 coast build 31 of 2,201 maps go first, vf0779 among them (82 %); a collision
change that pushes it over its clipnode reserve is now seen in the first minute of the stage
(BUILD-FLORA-STAIR-PLATES-BUDGET-36).
