# How AmiWind reduces a model, and how to check it

_Last updated with AmiWind v0.0.76-dev3 (24 December 2026)._

<!-- contents start -->
## Contents

- [1. Measure the original first](#1-measure-the-original-first)
- [2. Budgets](#2-budgets)
- [3. The reduction](#3-the-reduction)
- [4. The proof, by numbers](#4-the-proof-by-numbers)
- [5. Running the seam check](#5-running-the-seam-check)
- [6. The Toolkit page](#6-the-toolkit-page)
- [7. The outer-hull check: the original's outer measures](#7-the-outer-hull-check-the-originals-outer-measures)
- [8. The werewolf: the shared-vertex reduction at its least passing count](#8-the-werewolf-the-shared-vertex-reduction-at-its-least-passing-count)
- [9. The outer-measures reduction, within today's triangles](#9-the-outer-measures-reduction-within-todays-triangles)
- [10. The numbered reduction methods](#10-the-numbered-reduction-methods)
- [11. Facade detail: the Seyda Neen windows](#11-facade-detail-the-seyda-neen-windows)

<!-- contents end -->

What was found out about reducing actor models, and its status: [MESH_REDUCTION_FINDINGS.md](MESH_REDUCTION_FINDINGS.md).

The original game's characters and creatures carry far more triangles than an Amiga can draw at speed, so the
builder reduces every actor model it bakes. A reduction is only correct when the reduced model still has every
part, every limb keeps its thickness and every seam between parts stays closed. This page describes how the
builder does it and how anyone can check a reduced model against its original. The method is tracked as
MESH-REDUCTION-SEAMS-62 in the [bug register](bugs/README.md); the bake details are in
[NPC_MODEL_CACHE.md](NPC_MODEL_CACHE.md), and how a modular NPC's parts meet at its joints in
[MODULAR_NPCS.md](MODULAR_NPCS.md#joint-seams).

## 1. Measure the original first

Before anything is reduced, the original model is measured in 3D, at the pose the bake uses:

- **Parts.** A character is built from separate body parts (head, hair or helmet, neck, chest, hands, wrists,
  forearms, upper arms, feet, ankles, knees, upper legs, clothing and armour that replace some of them). A creature
  is several shapes, often plates that meet at rims. Each part's bounding box (width x depth x height) and surface
  area are recorded.
- **Limb thickness along the length.** For every limb part, the cross-section is measured across its two narrow
  axes, at points along the limb (25 %, 50 % and 75 % of its length), with the least and the mean.
- **Open edges.** An edge used by exactly one triangle is open. Positions that coincide are welded first, within
  each part and across parts, so a seam where two parts meet counts as closed. Some originals have legitimate open
  edges (a mouth, the hem of a robe over skin); they are counted, and only openings the original does not have
  are faults.
- **The join map.** Which part meets which part, where (the seam's centre and the ring of shared points) and how
  long the seam is.

## 2. Budgets

Every actor model has a face budget: the triangles it may draw, set by its class (an NPC's whole-model bake, a
resident's ladder of smaller budgets, a creature's budget). A model gets more faces than its class gives it only
through an entry in `config/model-face-overrides.json`, which names the model, the faces it may add, the reason,
the measured cost as before / added / total, and whether it has been checked on the Raspberry Pi 4B. The builder
reads no other route to more faces, and a test keeps it that way.

A body whose locked seams fit inside its total only when its head gives up more faces than the default floor of
120 is listed in `config/model-head-floors.json` with its own floor (90 or 60), keyed by its body appearance (the
head and hair part ids, so every character sharing that head and hair gets it), the faces before and after (never
more) and the measured result. An entry is accepted only from a bake measured with no uncovered opening and every
limb at 0.5 or more, and the bake's stop still judges every bake that reads it; the receipt names the floor used.
The default floor is not lowered for everyone.

The items of a compiled room have no class budget: the room converter draws every triangle of the original model,
except those its surface pass leaves out for being smaller than its area floor (a triangle of under 0.4 square
original units). That floor is right for walls and furniture, but on a small item it can take the fine parts. An
item that must keep them has an entry in `config/room-item-faces.json`: the room, the model, the triangles it may
keep under the floor, the reason, the cost in drawn faces as before / added / total, and the Raspberry Pi check. The
room's stage then draws the whole model and stops the build if the drawn model is smaller than the original along
any axis or in area. The first entry is the Iron Dagger standing in the note on the Census and Excise Office table:
the floor took 118 of its 206 triangles, among them the ends of its guard, so it was drawn at two thirds of its
width; with its entry it is drawn at the original's size (206 faces, one room).

## 3. The reduction

- **Weld and lock the seams.** The points that two parts share at a seam are found once for the whole model, and
  locked on both sides, so both reductions keep the same seam and it cannot drift apart.
- **Floors per part.** Each part keeps at least the faces it needs to hold its shape: the fewest at which its
  cross-section stays at 80 % of the original and no surface is lost. Hands, wrists, forearms and the neck are
  limbs, never four-face details.
- **Who gives up faces.** Inside the model's total, the hair or helmet gives faces first, then the head (never
  below its floor), so the body and limbs keep theirs. A model that still does not fit needs an override entry.
- **Head and hair rims stay put.** The head and the hair or helmet are reduced with their rims locked, and the
  rims stay locked through the steps that keep the head under the hair and the hair outside the head. Before
  this, those steps slid the rims away: the edge round the patch of head the hair hides moved inward and a
  hair's edge slid over the scalp, which opened edges the reduction had kept and that no number of extra faces
  closed (`AMIWIND_NPC_HEAD_RIMS=pushed` is the step before, for comparison). The head faces the hair hides are
  left out, except those touching another part (the nape against the neck): removing those opened an edge at a
  join. A head or hair that still opens an edge is baked again kept whole, and that bake is used when the model
  then passes inside its total.
- **Armour as one piece per slot.** The worn pieces of one limb slot (a pauldron's parts, a greave's parts, a
  bracer's parts) are merged into one shape before reducing, each face keeping its own material, so the slot is
  reduced as one piece with one width floor. Before, a heavily armoured outfit (69 separate pieces on a Hlaalu
  guard) left most pieces at four faces, and its bracers kept a few hundredths of their width.
  `AMIWIND_NPC_WORN_MERGE=pieces` is the step before. Every piece of a limb slot of 24 or more faces is judged on
  its own width (`AMIWIND_NPC_WORN_WIDTHS=each`; `slot` judges the slot as a whole, the step before).
- **Seams that do not fit.** When the locked seams of a dressed character do not fit its total, the locks of one
  piece at a time are let go, clothing and armour first, up to six pieces, before the whole model falls back to
  the free reducer; the receipt names the pieces.
- **Open panels.** A part that is an open panel (a creature's plate) is reduced with its rim kept, so it cannot
  fold away.

## 4. The proof, by numbers

A reduced model passes only when, measured against its original:

- it has **no new open edge** (an opening the original does not have);
- **no limb is under 0.5 of its original width** at its narrowest;
- **every join is kept**: each seam of the join map still meets its partner at the same place.

The bake writes these numbers into each actor's receipt, with the faces before and after: the new openings (for a
character, split into covered and uncovered: an opening counts as covered only on a head patch the bake removed
because the hair or helmet hides it, away from every join), the join map (every seam: the two parts, the seam's
length, how much of it stayed open and the widest opening) and each limb's thickness at 25 %, 50 % and 75 % of its
length. Pictures are for people to look at; the verdict is the numbers.

**The bake stop, a ratchet.** A character fails the seam check with any uncovered new opening or a limb under 0.5
of its width; a creature with any new opening. A creature's thickness is recorded but not judged: its parts are
plates, claws and chains rather than limbs, and a per-part profile reads near zero on parts that are whole.

- `config/mesh-seam-baseline.json` lists today's known failures, per model, with their counts, a date and a reason.
  It is written by `tools/mesh_seam_baseline.py write` from a sweep or from a build's own library records, never by
  hand, and that tool refuses a new failing model or a worse line: the list can only shrink.
- The bake fails when a model that is not in the baseline fails, or when a baselined model gets worse (more
  uncovered openings, or a thinner limb). A baselined model that is no worse prints its numbers and goes on. A
  model with an entry in `config/model-face-overrides.json` prints its numbers and goes on.
- A baselined model that starts passing is printed as leaving the baseline; the next `write` drops it, so it can
  never fail again unnoticed.
- Each library prints its totals: passing, baselined, by an override entry, new, worse. Every stopped model is
  listed before the stage fails; a stopped model is never quietly left out.
- **The first run.** The baseline is recorded by a full build, not a separate sweep: a full build runs once with
  `AMIWIND_MESH_SEAM_STOP=warn`, then
  `python3 tools/mesh_seam_baseline.py write --sweep <that build's NPC library manifest> --sweep <its creature
  library records> --first --reason "..."` writes the file, which is committed. From then on every build runs the
  ratchet. Until that run, the file lists only the models measured by hand (a sample of every race and sex, the
  opening's actors and every creature), and a ratchet build stops on any other model that fails.
- `AMIWIND_MESH_SEAM_STOP=ratchet` is the default; `fail` stops every failing model, baselined or not; `warn`
  prints only (a build in `warn` mode is the whole-game sweep the baseline is written from).

## 5. Running the seam check

In the project's shell container, from a checkout:

    python3 tools/mesh_seam_check.py check --mesh r/duskyalit.nif --model <baked model .mdl> --data-files <game data> --png out.png --json out.json

It prints the open edges of the original and of the reduced model, every new opening with its part and position,
the join map, the thickness of every part at 25 / 50 / 75 % of its length, and PASS or FAIL. With `--png` it draws
the reduced model from the front, the side and three-quarter view with each new opening marked in red. Reading the
counts: "source open" are the original's own open edges, "reduced open" the reduced model's, and "new" the ones the
reduction made; only "new" fails a model there. The thickness table is for reading: a character's limbs are
judged in the bake by their least width over the whole limb (under 0.5 stops the bake), and the 25 / 50 / 75 %
stations show where along the limb it thinned.

## 6. The Toolkit page

`amiwind-toolkit/seam-check.html` (the [Toolkit](AMIWIND_TOOLKIT.md#seam-check)) shows a receipt: the verdict, the
uncovered and covered openings with their positions, the thickness table with every station under 0.5 in red, and
the join map with the open seams first. Open the `--json` file of the seam check, or an actor's bake receipt, with
the button on the page; served by `tools/toolkit_serve.py`, `seam-check.html?receipt=<path>` opens one directly.

Status on 7 November 2026: the checks run in the bake on the development branch; the measurements of the first
models (Jiub, the prison ship guards, Nels Llendo, the Alit) are in the [NPC model page](NPC_MODEL_CACHE.md), and
the sweep over every actor model is in progress.

## 7. The outer-hull check: the original's outer measures

Decided for the project on 20 November 2026: a reduced model keeps the original's outer measures. Its outer hull has
no gap, and its outer dimensions (the extent of the body, the girth of the arms, legs and other parts, the surface
it covers) stay those of the original; the reduced parts are stitched to that hull, so a seam never opens and a limb
never thins to a stick. `tools/outer_hull.py` measures exactly that, on the model as the build wrote it, against the
original posed the way the bake posed it (a creature in its idle's first pose, a character in the first pose of its
animation kit):

| Measure | What it reads | Passes when |
| --- | --- | --- |
| extent | the box of the reduced surface against the original's, per axis | every axis within 3 % |
| girth | per part: the faces each bone moves (a character's arms, legs, neck and tail; a creature's limbs and body segments; the largest piece of each bone; the bones of fingers, toes, eyes, jaws, ears and hair are details), the cut across the part's long axis at 25, 50 and 75 % of its length: the reduced surface near the part's own original surface, against the original cut (a flat plate's thickness is not a girth; a piece under 4 % of the model's size is a detail) | every part keeps 80 % |
| lost | the original's pieces (a claw, an antenna, a hand) the reduced surface no longer reaches | none |
| hull | the share of the original's surface within one unit of the reduced surface | 97 % or more |
| open | open edges of the reduced model (all parts welded where their points meet) that the original does not have | none |
| seams | every join where one part's rim rests on another part without sharing its points (a neck on a chest, a wrist on a hand): the reduced model must still cover a point half a unit in from the rim | at most 5 % of the joins' length open, no opening past half a unit |
| clearance | every worn part (armour, clothing) over the bare body it covers (a sleeve over a wrist, a helmet over a head): the body's points that lie behind the worn part's original surface, between a quarter unit and 1.5 units from it, on the worn face's own bone or the next one (its parent or child), and not under the last half unit of the worn part's open rim; along the same line outwards, the reduced model must still have a surface where the worn part was (at least a quarter unit out, or half the original gap where that is less) | at most 5 % of each worn part's held points let through (one point alone is a touch, not an opening) |
| tear | a skeletal model's copies of one point (vertices that meet in the rest pose), over every pose of its animation table | reported, not judged yet |

In the project's shell container, from a checkout:

    python3 tools/outer_hull.py library --run <a build's run folder> --data-files <game data> [--creatures all|MESH,...] [--npcs ID,...] [--json OUT]
    python3 tools/outer_hull.py creature --mesh r/guar.nif --model <baked model .mdl> --data-files <game data> [--table <its .awsk>]

The first measures every creature model of the build's creature library and the named characters (from the room
batches' resident records, or the NPC library), prints one line per model and exits 1 when one fails. The numbers
are the verdict; a picture is for people to look at.

**The clearance.** The hull and girth measures cannot see a sleeve reduced narrower than the arm inside it: both
surfaces stay within a unit of their original, while the arm now shows through the sleeve. The clearance sees it. The
bare body is the race's own meshes (its skin, head and hair), told apart from what is worn by the texture each piece
carries: skinned armour and clothing name their pieces as the body does (a robe's or a cuirass's chest, a glove's
hand), and the beast races' own feet and tail carry names of their own, so the names alone cannot tell them. A body
point is held by a worn part only when:

- it lies behind that part's surface (a hand hanging beside the trousers is not inside them);
- it lies at least a quarter unit under it: nearer, the byte grid the engine reads a model's frames on (its pose box
  in 255 steps: Fargoth's are 0.25 and 0.30 units across and 0.15 up) moves either surface by up to half a step, so
  a shirt lying on the forearm has no side to keep;
- its bone and the bone of the worn face over it are one bone or parent and child (a hand inside a skirt or a coat's
  tail moves apart from it; a wrist in a sleeve moves with it). A model whose parts carry no bones is judged without
  this rule;
- it does not lie under the last half unit of the worn part's own open rim (a collar, a cuff, a hem): the reduction
  lets an open rim thin along itself (section 9), which can uncover that strip; measured on 5 December 2026, every
  point the reduction let through on the common robe's cuffs (336 to 700 triangles) lay in that strip with no surface
  of the robe left over it, while the robe as shipped lets the wrists through 1.7 to 1.9 units in from its cuffs.

A worn part fails when more than 5 % of the points it holds come through and they are at least two points apart: one
point alone (counted again by its copies on a texture seam) is where the two surfaces meet, not an opening. A player's
worn part, baked on its own, is judged against each wearer's own body parts beside it. Creatures take no part in it.
The player's common robe as drawn today lets the wrists through its sleeves (see section 10).

**As a build check.** The builder runs the check on the actor models it makes (`tools/actor_hull_check.py`), right
after each stage that makes them (the actor library's creatures and NPC library, the room batches' and the towns'
residents), and on a stage's stored output when a build takes it from an earlier run. Each model is compared with
its row in `config/outer-hull-baseline.json` (a release's models: every creature and 32 characters per stage, each
with its model file's SHA-256 and its numbers):

- a model whose file is the baseline's passes without a measurement;
- a changed model the baseline measured is measured again; one that fails the check and is worse than its row (more
  new open edges, less hull, a thinner least girth, a smaller or larger box, more lost pieces, more of its seams
  open) stops the build, every such model listed with its numbers against the baseline (the clearance is in the
  verdicts but not compared with the baseline yet: the baseline was measured before it);
- a model the baseline has no row for is counted.

`--actor-hull-stop` sets the mode: `ratchet` (the default, as above), `fail` (every model is measured and every
failing one stops the build: hours for the characters of a full build) or `warn` (the verdicts are printed, nothing
stops). The verdicts are written to `outer-hull/<stage>.json` in the build's run folder, and
`python3 tools/actor_hull_check.py baseline --run <a build's run folder> --data-files <game data> --out
config/outer-hull-baseline.json` writes a new baseline from a build. `--mesh-seam-stop` sets the mode of the bake's
own seam check of section 4 (default: the shipped `warn`). The build receipt records both modes and the baseline's
SHA-256 (`seam_checks`).

Measured on the v0.0.67 release library, 20 November 2026 (the first run of the check): the cliff racer, baked whole
since v0.0.67-dev3, passes; the guar family, the Dagoth ash vampires' mesh, the Alit and the sampled characters of
the gallery fail it, as do 77 of the library's 83 creature models. The guar keeps 90 % of its original's surface and
has 134 new open edges, the pack guar 70 % and 241 with two parts lost; the sampled characters' forearms and upper
arms fall to between 0.2 and 0.5 of their girth, and some bodies are 5 to 13 % narrower than the original. The work
that brings every model through the check is MESH-REDUCTION-SEAMS-62 in the [bug register](bugs/README.md).

## 8. The werewolf: the shared-vertex reduction at its least passing count

The werewolf's two models (the body in third person, the arms in first person; [THIRD_PERSON.md](THIRD_PERSON.md#the-werewolf))
are the first models of a release made by the outer-measures reduction (`tools/outer_reduce.py`):

- **One surface.** The whole model is welded (the parts that share points at a seam become one surface) and reduced as
  one closed surface by the manifold quadric reducer: no new rim can open, the six extreme points are kept (the box
  stays the original's), and the original's own open rims may thin along themselves but not pull inward.
- **Thin limbs count as much as the body.** Every face's error is weighed by the size of the bone that moves it; a
  bone whose girth still falls short gets four times its weight and the reduction runs again, up to six times.
- **On shared vertices.** The model keeps its original textures in one atlas, each vertex is posed once, and a vertex
  on a texture seam is one vertex per texture piece. The engine draws any triangle count on at most 2,000 shared
  vertices (and at most 2,048 triangles), so a model may pass 1,024 triangles, where a model of today's form, three
  vertices a triangle, stops.
- **The fewest faces that pass, judged as drawn.** From today's face count up (the werewolf's own today's model is
  refused by the bake's body check: its joints open at 480 faces, so the search starts there), then the first ceiling
  (1,600 or the original's own count) and, when no model passes there, the second, the engine's own limit of 2,048
  triangles; a ceiling whose model passes but needs more than the engine's 2,000 shared vertices is lowered by that
  share and tried again (up to four times). Then halving in steps of 40 between the last count that failed and the
  ceiling that passed, the first count whose model, as the engine reads it (the byte grid of its pose box), passes the
  outer-hull check of section 7 by the model's own bones. A werewolf no count passes is refused, never drawn torn.

The route is used for the werewolf only (`werewolf_parts.needed_model`); every other model keeps today's bake, byte for
byte, and keeps its unit key. Measured on the game's data on 23 November 2026, the original as drawn (the original
draws the skin's ten chest shapes; the method draws the skin's own head and the head part's eyes with them, see
THIRD_PERSON.md):

| Model | Original | Reduced (faces / shared vertices) | Today's form at that count | Outer hull, as drawn |
| --- | --- | --- | --- | --- |
| Werewolf body, the skin's own head and the head part's eyes | 3,666 / 2,918 | 1,214 / 1,180 | 1,214 / 3,642 (over its 1,024-face limit) | extent 1.005 / 0.999 / 0.998, least girth 0.85 (right hand), nothing lost, hull 99.4 %, no new open edge, joins closed |
| Werewolf body, the head part whole (the original's shapes) | 4,254 | none passes up to 1,600 | | the head part is not reduced at all (WEREWOLF-HEAD-NOT-REDUCED-68) |
| Werewolf arms (first person) | 2,562 / 1,375 | 362 / 208 | 362 / 1,086 | extent 1.003 / 1.000 / 1.006, least girth 0.91 (left upper arm), nothing lost, hull 100 %, no new open edge, joins closed |

The shared form poses about a third of the vertices of today's form at the same count; it draws more triangles than
a model of today's form could hold. What that costs the Pi 4B against today's form is to be measured in the game.

## 9. The outer-measures reduction, within today's triangles

`tools/outer_reduce.py` is one rule for the characters and the creatures:

- **One surface.** The whole model is welded (the parts that share points at a seam become one surface) and
  reduced as one closed surface by the manifold quadric reducer: no new rim can open, the six extreme points are kept
  (the model's box stays the original's), and the original's own open rims (a skirt's hem) may thin along themselves
  but not pull inward.
- **Thin limbs count as much as the body.** Every face's error is weighed by the size of the bone that moves it,
  so a millimetre lost on a forearm costs as much as a proportionally larger one on the chest. A bone whose girth
  still falls short gets four times its weight and the reduction runs again, up to six times. A round the reducer
  cannot bring down to the asked count is not taken, but the rounds go on with the thin bones weighed more (a later
  round can reach the count); a round with no bone thin ends them.
- **Judged as drawn.** The model is kept only when its rest frame, as the engine reads it (the byte grid of its pose
  box), passes the outer-hull check of section 7.
- **Never more triangles.** The bake makes today's model first and tries this reduction at today's face count; the
  new model replaces today's only when it passes. A model that does not pass keeps today's output. Adding drawn
  triangles to a model is a separate decision, per model.

`AMIWIND_ACTOR_REDUCER` selects it: `outer` or `today` (the default since v0.0.72: never tried, the model as before;
which reduction a model takes is now the numbered method of section 10). It applies to the residents' bake and the
creature library's skeletal bake; the player's own parts, the cliff racer's whole model and the seam-locked bake of
the largest creatures keep their own routes. The model's record names the reducer used and, for `outer`, its
outer-hull numbers.

Measured on 20 November 2026 (the faces the reduction needs to pass, the reduced surface before the byte grid; today's
model in brackets): Fargoth 602 (662), Ten-Tongues Weerhat 604 (664), An-Deesei 603 (664), Abassel Asserbassalit 750
(670), Ah-Meesei 1,103 (663), the pack guar 654 (455), the werewolf's body (Bloodmoon's werewolf skin, no model of it
yet) 942. As drawn, Fargoth passes at today's count; Ten-Tongues Weerhat's thin forearms lose a little more to the
pose box's byte grid and keep today's model.

**On shared vertices: the comparison on the Pi.** Today's models give every triangle its own texture tile and three
vertices of its own, so a model stops at 1,024 triangles and every vertex is posed three times. Two more values of
`AMIWIND_ACTOR_REDUCER` write the reduction on shared vertices instead: the model's original textures in one atlas
(as the cliff racer's whole model), each vertex posed once, a vertex on a texture seam once per texture piece, a tint
moved into a texture of its own. `shared` reduces to today's face count and keeps the result whether or not it passes
(the same triangles as today, about a third of the vertices); `needed` takes the fewest faces, from today's count up,
at which the model as drawn passes, by the ceilings and the halving of section 8 (a model may pass 1,024 faces: the
engine draws up to 2,048 triangles on at most 2,000 shared vertices). Both are for the comparison on the Pi, not for
a release build, and the model's record names the mode, its faces, vertices and outer-hull numbers. A creature is
judged by its source's own bones in every mode, as the build check judges it.

Measured on 20 November 2026 (faces / vertices; today's per-face model in brackets):

| Model | `shared` | `needed` (passes) |
| --- | --- | --- |
| Fargoth | 662 / 697, passes | 662 / 697 (662 / 1,986) |
| Ten-Tongues Weerhat | 664 / 679, fails | 868 / 857 (664 / 1,992) |
| Ah-Meesei | 795 / 565, fails (the reducer stops at 795 with the hem's rim) | 1,334 / 1,129 (663 / 1,989) |
| the guar | 482 / 439, fails | 1,320 / 1,040 (482 / 1,446) |
| the white guar | 482 / 435, fails | 1,320 / 1,045 (482 / 1,446) |
| the pack guar | 454 / 490, fails | 1,098 / 1,159 (455 / 1,365) |
| the Dagoth ash vampires' mesh | 469 / 435, fails | 998 / 837 (469 / 1,407) |

Every model that passes on shared vertices has fewer vertices than today's per-face model has; it draws more
triangles. Which costs the Pi more is what the comparison measures.

## 10. The numbered reduction methods

Which reduction an actor model takes is one recorded build switch, `config/actor-reduction-methods.json`
(`tools/seam_methods.py`): a default method and a list of per-model overrides (a resident's record id or a creature's
mesh path, each with its method number and the reason it was taken). The default is method 1, today's reduction, byte
for byte; an override is written from the measured A/B table (the fewest triangles that pass both the girth and the
closed-join checks), never by eye. Since v0.0.72-dev5 three creatures take an override, picked by the maintainer from
the gallery's turntables: the guar method 6 (1,320 triangles on 1,040 shared vertices, the gaps at its legs closed;
today's 482 triangles), the White Guar, its own model on the guar's body, method 6 as the guar, and the pack guar
method 5 (454 triangles, today's 455). `AMIWIND_ACTOR_METHOD=N` sets every model's
method for one build (the A/B builds).
The file and the variable are part of the actor stages' cache keys, so each method's models are cached apart. The
methods apply to the residents' bake and the creature library's per-part bake; the player's own parts, the cliff
racer's whole model and the seam-locked bake of the largest creatures keep their own routes.

| Method | Name | What it does |
| --- | --- | --- |
| 1 | today | each body part reduced on its own, as every release since v0.0.62 (the seam locks where they fit the model's total, else the free reducer; a creature: the free reducer) |
| 2 | border | border-locked: the points of every join of a part with its neighbour locked on both sides, the inside of each part reduced to today's triangles for that part; both parts end on the same points, so the join is closed by construction; the locks may keep triangles over today's |
| 3 | stitch | today's parts, then each welded join's two reduced rims moved onto the join's own line and onto one shared set of points; a rim edge that lacks a point of the set is split there (one triangle each) |
| 4 | seamline | today's parts, then each welded join closed by a strip between its two reduced rims: triangles only along the joins |
| 5 | whole | the whole model welded and reduced as one surface by relative error, the girth of every bone kept (section 9), at today's triangle count, kept whatever it measures |
| 6 | needed | the reference: the fewest triangles from today's up at which the model passes the outer-hull check, on shared vertices (section 9) |
| 7 | shared | method 5 on shared vertices at today's count (section 9) |
| 8 | sealed | method 5 with the rim points of every part that rests on another part locked |
| 9 | dpstitch | method 2 with fewer locks (the points of each join's line that a Douglas-Peucker simplification keeps), then method 3 |

The head and hair keep today's geometry in methods 2, 3, 4 and 9. Each baked model's record names its method and its
outer-hull numbers as drawn.

**Measured on 4 December 2026** (the game's data, each model baked by each method and measured as drawn, by the
outer-hull check of section 7 as it was then, without the clearance; triangles, the change against today's, and the
verdict: "closed" is no new open edge and the joins within their limits, "passes" is every measure of section 7):

| Model | 1 today | 2 border | 3 stitch | 4 seamline | 5 whole |
| --- | --- | --- | --- | --- | --- |
| guar | 482: 134 open edges, joins 37 % open | 908 (+88 %), closed | 511 (+6 %), 107 open | 539 (+12 %), 90 open | 482: no open edge, joins 14 % open; girth 0.16, hull 91.6 % |
| white guar | 483: 137 open | 906 (+88 %), closed | 513 (+6 %), 106 open | 544 (+13 %), 91 open | 482: no open edge, joins 63 % open; girth 0.00 |
| pack guar | 455: 241 open | not made (over the largest triangle limit) | 473 (+4 %), 218 open | 515 (+13 %), 186 open | 454, closed; girth 0.62, hull 84.6 %, 5 pieces lost |
| Dagoth Ulen's mesh | 469: 133 open | 597 (+27 %), 5 open | 492 (+5 %), 109 open | 510 (+9 %), 101 open | 469: 8 open; girth 0.41, hull 98.3 % |
| Alit | 475: 161 open | 802 (+69 %), closed | 495 (+4 %), 131 open | 580 (+22 %), 99 open | 474, closed; girth 0.55, hull 91.4 % |
| cliff racer, per-part route | 474: 60 open | 481 (+1.5 %), closed; girth 0.13 | 504 (+6 %), 15 open | 502 (+6 %), 23 open | 474, closed; girth 0.77, hull 100 % |
| Fargoth | 662: 8 open, girth 0.23 | 661, 8 open | 614, 18 open | 749 (+13 %), 10 open | 662, passes (girth 0.89, hull 100 %) |
| Ten-Tongues Weerhat | 664: closed, girth 0.02 | 662: joins 9 % open | 623, 9 open | 736 (+11 %), 4 open | 664: 1 open, joins 18 % open; girth 0.73 |
| An-Deesei | 664: 30 open, joins 15 % open | 853 (+28 %), 13 open | 666, 28 open | 699 (+5 %), 23 open | 664: no open edge, joins 8 % open; girth 0.74 |
| Nedhelas (a resident's bake) | 612: 18 open, girth 0.22 | 611, 18 open | 580, 27 open | 699 (+14 %), 20 open | 612, passes (girth 0.89, hull 100 %) |
| Abassel Asserbassalit | 670: 21 open, girth 0.00 | not made (today's kept) | 620, 17 open | 686 (+2.4 %), 17 open | 670: 10 open, joins 14 % open; girth 0.51 |
| Ah-Meesei | 663: 5 open, joins 87 % open, girth 0.00 | not made (today's kept) | 663, nothing to stitch (today's) | 663, nothing added (today's) | 795 (+20 %): 3 open, joins 95 % open; girth 0.00, hull 86.1 % |

The shipped cliff racer is baked whole (965 triangles) and passes; its row above is the per-part route for comparison.
Methods 8 and 9, measured on the creatures, did worse: method 8 cannot reach today's count with the locks (the guar
811, +68 %, the Alit 776, +63 %) and its joins stay open; method 9 leaves more open edges than today's (the guar 543,
254 open).

What the numbers say:

- **Per part, the joins close only with their points locked, and the locks cost triangles.** The creatures are many
  parts welded along long joins (the guar: 16 parts, 55 joins, 764 join points): method 2 closes them at 1.3 to 1.9
  times today's triangles. Today's free reduction moves a part's rim up to 25 units off its join, so there is often
  nothing left to stitch (methods 3 and 4 close 6 to 20 joins of 30 to 143 and leave most of the open edges).
- **One surface closes the welded joins at today's count.** Method 5 has no new open edge on the pack guar, the Alit,
  the cliff racer's per-part route and the characters that pass; it keeps today's triangle count or one fewer on every
  model measured but Ah-Meesei, whose open rims (the skirt's hem) are kept whole and hold it at 795 triangles (+20 %).
- **Within today's triangles, the creatures do not keep their girth.** Every creature measured fails the girth or the
  hull check under every method at today's count; the counts at which they pass are those of method 6 (section 9: the
  guar 1,320, the pack guar 1,098, Dagoth Ulen's mesh 998). Two characters pass with method 5 at today's count
  (Fargoth, Nedhelas).

**Seeing the methods side by side (test builds only).** `tools/build.py --actor-methods 5,6` adds the stage
`actor-methods` after the actor library (`tools/actor_methods.py`): the models named by `--actor-methods-models`
(`listed`, the default: the guar family, the Alit, the ash vampires' mesh, the cliff racer, Fargoth, Nedhelas and
Jiub; `all`: every model of the actor library; or creature meshes and record ids) are baked again by each named method
through the library's own bakes and written to `methods/N/<the model's path>`, with their layout and tag files beside
them. Every method, method 1 included, is baked by the stage itself without the unit cache, so the methods are
compared bake for bake: the actor library can carry models an earlier build stored, and a fresh bake of the same
model has been seen to differ from them (ACTOR-UNITS-FRESH-BAKE-DIFFERS-72). Where the stage's method-1 bake differs
from the library's file, method 1 gets a copy too (`methods/1/...`, listed under `image_differs`); a method-N copy is
written where its model differs from the method-1 bake, and a model whose animation table differs from the library's
is left out (the model names its table by path). The stage's `actor-methods.json` lists each copy's triangles,
vertices, bytes and outer-hull row, and every model left out with the reason. The image installs the stage's output
as the actor library. In the NPC gallery (`dbg npcgallery`), the keys 1 to 9 or `dbg npcgallery method N` load the
gallery's map again with the model on show wearing its method-N copy; the panel shows the method drawn with its
triangles and vertices, and says so when the image has no copy of that method for the model (then method 1 is
drawn: its copy where there is one, else the image's own model). The method stays chosen from model to model until
the gallery is left. Without the option the build has no such stage and nothing else changes.

**Residents in the gallery.** The gallery row of a room or opening resident draws the resident's own model
(`progs/a_<...>.mdl`), not the actor library's: Fargoth's row draws the opening's model, so a library copy of
Fargoth never reaches the gallery (the v0.0.72-dev4 gallery showed method 1 for Fargoth in every method). A name
`resident:<record id>` in `--actor-methods-models`, or the set `cases` (Fargoth, the Imperial Guard, the Redoran
guard, Ondi and Nelmyne Andules: the seam cases of MESH-SEAM-METHOD-62), is baked from the record of the room batches
or the opening (`--residents`, which the builder passes for such a name; the stage then also waits for the room
batches stage, and for the area and opening-references stages that finish the opening's residents):
its appearance, its animation profile and that stage's palette, through the stage's own skeletal bake, a guard's torch
included. Its copies go to `methods/N/<its model's path>`, judged against that stage's own files; its layout is the
stage's. Sets may stand in a list: `--actor-methods-models listed,cases`.

**The seam cases with the wider search and the clearance, measured on 5 December 2026** (the v0.0.72-dev4 build's
records and the game's data; each model baked by each method through the bake's own route and measured as drawn by
section 7's check; "before" is the bake and the check as they were, without the clearance, "after" is the search to
the engine's limits of section 8, method 5's kept shape tag and the clearance; triangles / shared vertices for
method 6):

| Model | 1 today (after: the clearance) | 5 whole, before | 5 whole, after | 6 needed, before | 6 needed, after |
| --- | --- | --- | --- | --- | --- |
| Imperial Guard | 684: girth 0.00, hull 93.4 %, 20 open, joins 70 % open; the pauldron lets 90 % of the forearm under it through | refused (a vertex lost its shape tag) | 683: girth 0.00, 5 open, joins 50 % open; the helmet lets 65 % of the head through, up to 2.1 units | today's kept | today's kept |
| Redoran guard | 629: girth 0.00, 46 open, joins 6 % open; the chest piece lets 22 % of the neck through | 629: girth 0.00, hull 95.0 %, 17 open, joins 35 % open | 629: the same; the helmet lets 16 % of the neck through | today's kept | 1,724 / 1,997, passes (girth 0.88, hull 100 %) |
| Ondi | 670: girth 0.17, hull 94.9 %, 53 open; the helmet lets 43 % of the head through | 672: girth 0.00, hull 87.2 %, joins 100 % open | 672: the same; the helmet lets 76 % of the head through | today's kept | today's kept |
| Nelmyne Andules | 665: girth 0.37, 22 open; the chest piece lets 50 % of the neck through | 664: girth 0.67 | 664: girth 0.67; the chest piece lets 14 % of the neck through | 1,424 / 1,015, passes | 1,627 / 1,156, passes |
| Fargoth | 662: girth 0.23, 8 open; the shirt lets 53 % of the neck through | 662, passes | 662: the shirt lets 53 % of the neck through, up to 0.84 units | 662 / 697, passes | none passes up to 2,047: today's kept |
| Nedhelas | 612: girth 0.22, 18 open; the chest piece lets 73 % of the neck through | 612, passes | 612: the chest piece lets 67 % of the neck through, up to 0.83 units | 612 / 610, passes | 1,964 / 1,316, passes |
| Jiub | 666: girth 0.42, joins 9 % open; the trousers let 90 % of the chest under them through | 666: girth 0.79 | 666: girth 0.79 | 781 / 698, passes | 781 / 698, passes |

The creatures of the gallery keep their method 6 counts (the guar and the white guar 1,320, the pack guar 1,098, Dagoth
Ulen's mesh 998, the Alit 1,036, all passing; no creature takes part in the clearance), and the werewolf's two models
are baked byte for byte as before the change.

What the numbers say:

- **The search reaches the Redoran guard.** It passes at no count up to the old ceiling of 1,600 faces; the search
  now goes on to the engine's limit (and past a round the reducer could not bring to its count) and finds it passing
  at 1,724 triangles on 1,997 shared vertices.
- **The Imperial Guard and Ondi do not pass at any count up to the engine's limit.** Ondi's forearm, as drawn, keeps
  0.78 of its girth at 1,600 faces and 0.74 at 2,048. The Imperial Guard's right hand stays at 0.84 to 0.86 in every
  round at 1,600 and 2,048 faces, inside the byte grid's margin, so no round is judged; judged anyway (tried and not
  kept, since the same rule halves the werewolf's first-person arms, a model that passes today), its 2,048-face model
  fails as drawn on the left collarbone, 0.70 of its girth (0.86 before the byte grid).
- **Method 5 keeps its shape tag.** The Imperial Guard's method-5 model was refused by the bake ("a baked vertex lost
  its shape tag"): a vertex the whole-model reduction places off its shape's surface came out up to 0.002 off the tag
  frame. The tag is now written from the bake's own list of which shape each face belongs to.
- **The clearance costs two characters whose collars lie close over the neck.** Fargoth's shirt lies 0.35 to 0.6
  units over his neck where the collar holds it. Reduced to today's count as one surface, half his collar and half
  of Nedhelas's sink into the neck (up to 0.84 units: the neck shows where the collar was); method 6 needs 1,964
  triangles for Nedhelas, and for Fargoth no count up to 2,047 keeps the collar as drawn: before the byte grid one
  point of 15 touches the neck, as drawn 3 of 15 come through by up to 0.35 units, with the pose box's steps at 0.25
  and 0.30 units across and 0.15 up. Whether a collar that close is judged on the drawn model, or within the byte
  grid's reach, is open (OUTER-HULL-NO-CLEARANCE-72).

**The player's common robe.** The robe is three chest shapes of 1,310 triangles; the player's clothing parts take no
numbered method (`prepare_player_parts.bake_part` reduces a part through the skeletal bake without a reducer, to the
slot's cap, 72 for the robe). Measured against the eight races' male wrists and hands beside it (the female bodies not
measured), the reduced surface before the byte grid:

| Robe | Triangles | Outer-hull check with the clearance |
| --- | --- | --- |
| the original | 1,310 | passes |
| as shipped (today's route, cap 72) | 337 | fails: girth 0.07 (the chest), hull 93.6 %, 41 open edges; the sleeves let 78 % of the wrist through, up to 1.7 units, 1.7 to 1.9 units in from the cuffs |
| today's route at cap 288 | 446 | fails: 0.95 of the box's depth, girth 0.79, 54 open edges |
| the whole-model reduction (method 5's) at today's count | 336 | passes (girth 0.89, hull 99.9 %) |
| the whole-model reduction at 446, 560, 700, 760 | 446 to 760 | passes |

At 336 to 700 triangles, the points the whole-model reduction lets through all lie under the last half unit of a
cuff, with no robe surface left over them (the cuff's rim thinned along itself); the clearance leaves that strip out.
Giving the player's parts the method switch takes three changes in their bake, not one rule: the method in the
part's bake and in its unit key, the whole-model route in `bake_part`, and the wearers' body parts given to the drawn
check (a part baked alone has no body to hold). Not done here.

## 11. Facade detail: the Seyda Neen windows

The houses and huts of Seyda Neen are not reduced: every house model keeps all its triangles, only merged into flat
faces where they lie in one plane with one texture mapping. Their windows are separate models, the Nord window
`ex_nord_win_01` (161 triangles) and its second form `ex_nord_win_02` (142): a stone surround standing out of the
wall, a wooden shutter set back inside it, and metal strips and hinges in relief. Since v0.0.23 the exterior rule of
`config/surface-flattening.json` bakes each of them into one flat textured face on its wall, for frame time (the
measurement and the rule: [MESH_TIPS_AND_TRICKS.md](MESH_TIPS_AND_TRICKS.md#case-1-seyda-neen-façades-and-projecting-windows)).
Seen at an angle, or close up, those windows show no depth: the facades look as if their windows were painted on
(SEYDA-HOUSE-WINDOWS-LOST-IN-REDUCTION-76 in the [bug register](bugs/README.md)). Interiors already kept the window
models (since v0.0.25).

**The rule.** In the areas `config/window-detail.json` names (today: Seyda Neen), each window is a model again
(`tools/window_detail.py`). Its profile is the first rung of its ladder whose mesh passes the acceptance check; the
last rung is the original's own triangles with planar merge only; a window that no rung passes stops the build, with
its numbers. It never falls back to the flat panel and never to a thinner window. Areas the file does not name keep
the flat panel.

| Window | Original | Flat panel | Rung 1: reduced (relative error 0.01), merged | Rung 2: the original, merged |
| --- | --- | --- | --- | --- |
| `ex_nord_win_01` | 161 triangles | 1 face | 132 faces (151 triangles) | 140 faces |
| `ex_nord_win_02` | 142 triangles | 1 face | 114 faces (136 triangles) | 119 faces |

**The acceptance check**, measured on the faces the mesh unit writes (fanned back into triangles) against the
original's drawn triangles, in the model's own units (4 to a map unit):

- the outer measures: on every axis the result's box is at least 0.99 of the original's, and never larger;
- every part (shutter, strips, surround, hinges) is present, and each part's own box keeps 0.99 on every axis;
- each part's surface facing out of the wall keeps 0.98 of its area, and its surface facing each of the four sides
  (the surround's reveals, seen at an angle) keeps 0.98;
- the Hausdorff distance between the two surfaces is at most 1.5 units (0.375 map units);
- no opening is added or closed and no seam or rim is torn;
- the written faces cover the reduced triangles exactly (planar merge loses nothing); otherwise the measured mesh is
  not the one the unit wrote, and the build stops.

Measured on rung 1: `ex_nord_win_01` keeps 0.996 of its outer measures, 0.991 of the surround's front and 0.99 of its
sides, Hausdorff 1.35 units; `ex_nord_win_02` keeps all of its outer measures, 0.989 of the front and 0.992 of the
sides, Hausdorff 1.34 units. The shutter, the strips and the hinges keep every triangle (the reducer keeps parts of
12 triangles or fewer whole). Stronger reductions were tried and rejected: relative error 0.015 (117 and 99 faces)
moves the surface 1.96 and 1.68 units; 0.02 (115 and 91 faces) keeps 0.978 and 0.962 of the front.
The lines above are recommended values, open for approval: at 1.5 units of Hausdorff distance no point of a
window's surface lies more than 0.375 map units from the original's, and at 0.98 a part loses at most 2 % of the area
it shows from the front or from a side.

**What it costs**, measured on the Seyda Neen frame as the builder writes it (the 25 window placements the area
owns): 232,203 placed faces become 235,316 (3,113 more, 1.3 %); the stored model faces grow by 221; the model records
go from 570 to 547 (25 panels, one per placement, become two shared models); the frame's files shrink by 9,244
bytes; the memory gate's peak for the frame's active ring at 16 MB grows by 2,112 bytes, to 4,570,032 of its
6,242,304. Frame time is not measured yet: the full windows cost about 10 % of the frame time at one view in v0.0.23,
before the CHIM world.

**Other towns.** The same two windows stand in Caldera, Dagon Fel and Pelagiad, and there they keep the flat panel. A
window is drawn by every frame whose edge it reaches, each built by that frame's own area: Caldera's 47 windows are
drawn by twelve frames, Dagon Fel's 18 by four, and Pelagiad's by its two frames. Of the 25 windows the Seyda Neen
area owns, 21 are on Seyda Neen's houses and four are near Pelagiad (references of exterior cell 0,-7): those four
become models in the Seyda Neen frame and stay flat in Pelagiad's frames. Six more of Pelagiad's windows
reach the Seyda Neen frame copied from Pelagiad's own frame, so they stay flat in both. Adding area ids to the file's
`areas` list rebuilds only those areas' two window meshes and their frames.
