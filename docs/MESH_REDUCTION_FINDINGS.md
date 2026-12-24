# Actor polygon reduction: what we found

_Last updated with AmiWind v0.0.76-dev2 (23 December 2026)._

<!-- contents start -->
## Contents

- [1. The rule](#1-the-rule)
- [2. What we found](#2-what-we-found)
- [3. What keeping the shape costs](#3-what-keeping-the-shape-costs)
- [4. How the measurements went wrong, and the method now](#4-how-the-measurements-went-wrong-and-the-method-now)
- [5. How the check's measures are defined, and what the posed check found](#5-how-the-checks-measures-are-defined-and-what-the-posed-check-found)
- [6. The acceptance gate, to be enforced](#6-the-acceptance-gate-to-be-enforced)
- [7. What is not known yet](#7-what-is-not-known-yet)
- [8. Status: UNRESOLVED](#8-status-unresolved)

<!-- contents end -->

**Status: UNRESOLVED.** The reduction of actor models (characters and creatures) does not yet keep every model's shape,
and the build does not yet refuse the models that fail. This page records what was measured, what the measurements
did and did not show, the cost of keeping the shape where it is measured, and the method now in force. It is not a
release claim. The status changes only when the end-to-end demonstration of section 8 exists.

This page is the findings. How each reduction method works, and the numbers it was measured with, are in
[MODEL_REDUCTION.md](MODEL_REDUCTION.md); the bake itself is in [NPC_MODEL_CACHE.md](NPC_MODEL_CACHE.md). The faults
are MESH-REDUCTION-SEAMS-62 and ACTOR-BAKE-GATE-WARN-ONLY-72 in the [bug register](bugs/README.md).

A note on reading the numbers. A number on this page says what it measures: the resting model or the posed model;
before or after the byte-grid encoding the engine reads a model's frames on; and by which check. Each one names the
file of the repository or the register entry it comes from. A number without that is not a result, and is not given
here.

## 1. The rule

A reduced model keeps the original's outer measures (decided on 20 November 2026; MODEL_REDUCTION.md section 7 and
`tools/outer_hull.py`). Concretely, a reduced model is accepted only when, measured on the model as the engine decodes
it and in the poses the engine draws:

- its outer extent, and the girth of every part, stay those of the original: each part keeps its width **and** its
  depth along its whole length, not its width alone;
- no opening exists that the original does not have, and every join (the neck on the chest, a wrist on a hand) stays
  closed;
- the parts keep their positions and attachments;
- none of the original's pieces (a claw, a hand) is lost.

`tools/outer_hull.py` measures these (section 7 of MODEL_REDUCTION.md: extent, girth, lost pieces, hull share, open
edges, seams, clearance of worn parts over the body). A measure that does not decide is not a check: each of these is
an acceptance condition, and a model that fails one is rejected and made again, or the build stops.

## 2. What we found

The counts of this section come from the outer-hull baseline written from the v0.0.72-dev1 build
(`config/outer-hull-baseline.json`): 187 actor models, 83 creatures, 25 characters of the actor library and 79
residents of the room batches and towns, each measured on that build's own model files by the outer-hull check of
that build, rest pose.

- **185 of the 187 baseline rows record at least one problem.** Two rows record none: the cliff racer (baked whole,
  965 triangles on 667 vertices: [the look book page CLIFF-RACER-WHOLE](lookbook/CLIFF-RACER-WHOLE.md)) and the kwama
  forager. Each of the other 185 fails one or more of extent, girth, lost pieces, hull share, open edges or seams.
- **The bake's own seam stop ran as a warning.** When the seam check stopped the bake of the character-creation class
  character (14 new openings, BUILD-INTRO-SEAM-STOP-CHARGEN-CLASS-64), the development builds ran the seam check and
  the body check as warnings from then on, and the model was not repaired. ACTOR-BAKE-GATE-WARN-ONLY-72 records the
  outcome: a normal build only warns about actor models with openings, broken joins or thinned limbs.
- **The face count was held, and the shape gave way.** Method 1, today's reduction, uses the seam locks (the points
  two parts share at a join) only where they fit the model's total, else the free reducer (MODEL_REDUCTION.md section
  10). A model made that way can have open joins. The same section records that within today's triangles the
  creatures do not keep their girth: every creature measured fails the girth or the hull check under every method at
  today's count.
- **The build check is a ratchet against failing rows.** The baseline's own rule: a measured model that fails the
  outer-hull check and is worse than its row stops the build (`config/outer-hull-baseline.json`, its "rule";
  `tools/actor_hull_check.py`). The baseline was written from the failing models, so it holds the failures in place:
  a model stops the build only when it is worse than its failing row.
- **Girth is one number per part.** The outer-hull check takes the narrowest of three cuts along a part against the
  source's cut, as one share (`tools/outer_hull.py`, girth); a part that keeps its width and loses its depth is not
  judged on its depth apart.
- **Rest pose only.** A reduced model is kept when its rest frame, as the engine reads it, passes the check
  (MODEL_REDUCTION.md section 9), and the baseline's rows are rest-pose rows. There was no comparison of the decoded
  model, posed as the engine poses it, against the original posed the same way.

The point of this section is not that numbers were absent: the measuring was done and written down. The outcome was
wrong, because the measures reported and did not decide.

## 3. What keeping the shape costs

Measured per model, on 20 November and 4 December 2026, by the outer-hull check as it was then, without the clearance
(MODEL_REDUCTION.md sections 9 and 10): the fewest triangles at which a model passes as drawn, on shared vertices, with
today's per-face model in brackets.

| Model | passes at (triangles / vertices) | today's model |
| --- | ---: | ---: |
| Fargoth | 662 / 697 | 662 / 1,986 |
| Ten-Tongues Weerhat | 868 / 857 | 664 / 1,992 |
| Ah-Meesei | 1,334 / 1,129 | 663 / 1,989 |
| the guar | 1,320 / 1,040 | 482 / 1,446 |
| the pack guar | 1,098 / 1,159 | 455 / 1,365 |
| the Dagoth ash vampires' mesh | 998 / 837 | 469 / 1,407 |

- Every model that passes on shared vertices has fewer vertices than today's per-face model, which stores three
  vertices a triangle; it draws more triangles (MODEL_REDUCTION.md section 9).
- Three creatures already take another method by the maintainer's choice from the gallery turntables
  (`config/actor-reduction-methods.json`): the guar method 6, 1,320 triangles on 1,040 shared vertices, its gallery
  draw time +69 % against method 1 (emulated, the frame time at the display cap); the White Guar the guar's method;
  the pack guar method 5, 454 triangles (today's 455), where its method 6 measured 1,098 triangles on 1,159 shared
  vertices and +90 % draw time.
- **Not measured in the repository yet:** the cost over every actor model of a build, per cell, and on the target
  machine (section 7). Until a measurement of it is kept with the build that made it, no total is given here.

## 4. How the measurements went wrong, and the method now

- **A rest-pose number was read as a bound on what is drawn.** During bone assignment, each reduced rest vertex's
  distance to the nearest original vertex is measured (`largest_move` in `tools/skeletal_actor.py`). It describes the
  resting model. It was read as a bound on what the engine draws after encoding and animation, and a conclusion drawn
  from it was withdrawn. Every number now names what it measures: rest or posed, before or after encoding, which
  skeleton.
- **Face counts before the byte-grid encoding are not results as drawn.** Fargoth 602 and the pack guar 654 were
  counted on the reduced surface before the engine's byte grid. As drawn, on shared vertices: Fargoth 662, the guar
  1,320 on 1,040 shared vertices, the pack guar 1,098 (MODEL_REDUCTION.md section 9).
- **A reduced skeleton moves vertices differently.** When a bone is dropped, its vertices are rebound to a kept
  ancestor. They rest in the same place but move differently, so a join closed at rest can open in a pose. The check
  therefore compares the posed surface the engine draws, not the rest surface.
- **The reference and the candidate.** The reference is the original geometry with its own skeleton and weights at the
  chosen animation time. The candidate is the decoded model with the reduced skeleton and the shipped weights, posed as
  the engine poses it, in the same coordinates at corresponding times. Vertex by vertex only for an unreduced control.
  A reduced candidate is compared by corresponding parts and surfaces: its intended joins and each part's local width
  and depth, never by vertex number and never by the nearest vertex.
- **Broken seams are a failure to keep the model, not a cost of fewer triangles.** The fallback that dropped the seam
  locks to reach a count is to be removed. A seam-keeping reducer simplifies a shared boundary on both sides together.
- **A passing count is a candidate, not a minimum.** Each method's lowest demonstrated count is reported with its
  triangles, stored vertices and measured runtime cost.
- **The shape sets the budget, not the other way round.** A target that no shape-keeping candidate can meet is a budget
  conflict, reported per model with its numbers. It is never met by thinning, shortening or opening a part. A limb
  with four sides around it is 8 triangles (two per side), not 4; a four-sided prism per limb is the reference for
  what a limb costs.
- **Unmeasured is unverified.** A model that was not read, a part that was skipped, or a measure that returned nothing
  is never counted as a pass.
- **An exception is never a pass.** A model that ships without a recorded pass on the decoded, posed output is labelled
  as an exception, and is not counted or reported as passing.
- **"Checked" names the stop.** A report that a geometry rule is checked states which stop would have refused a failing
  model, and in which mode in that build. A measure that only logs is reported as measured, not enforced, with the count
  of models that fail it.

## 5. How the check's measures are defined, and what the posed check found

### The measures, defined

The acceptance check being written for the actor bake (ACTOR-BAKE-GATE-WARN-ONLY-72) judges each part of the source on
its own: a closed but thinned leg fails, a well-sized arm with a detached wrist fails, and a good torso never makes up
for a lost hand. There is no averaging across parts or across measures. Its limits are those the earlier checks
defined (`tools/outer_hull.py`, `tools/npc_geometry.py`).

- **The thickness line.** A cut across a limb must keep 80 % of the original's width and, separately, 80 % of its depth.
  The value is the earlier reducer's (GIRTH_KEEP in `tools/npc_geometry.py`, which the outer-hull check takes over), set
  so that a six-sided ring placed inside a round limb passes (0.866); it was an implementation choice, not a
  requirement. 80 % of both dimensions is 64 % of the cross-section area. The line is under review: a recommended
  tolerance will come from candidates built to keep the original's dimensions, with their remaining errors after the
  encoding and in the poses, their cost, and pictures of what the tolerance allows. Until then a pass is reported with
  each part's retained width, depth and area, never as a bare pass at 80 %.
- **Area.** The enclosed area of the actual section contour (the plane cut through the part's own surface), never
  width times depth.
- **Small parts.** A check of a small part by its distance to the whole model shows proximity only: a foot can satisfy
  it after its claw is gone. A small part is to be measured against the candidate's own corresponding part, with a
  test that removes one claw and must fail.
- **The tests around the line.** Limbs just below, at and just above the line are measured after the encoding, and the
  check fails only below the line; a share is never rounded before it is compared (VERDICT-RATIO-ROUNDED-BEFORE-LINE-72).
  The deliberately broken cases (an opened seam, a limb at half its width, one just under the line, the damaged guar of
  the v0.0.72-dev4 image) must still fail every time a false alarm in the checker is corrected. A limb thinned to a
  tenth shows only that the check works at all.
- **A known-good control.** The shipped cliff racer is the control for seams, joins and the skeleton: its model keeps
  the source's 965 triangles on 667 vertices with no open edge, and the source's 244 joins stay closed in every pose the
  engine draws from its animation table, checked on every development build
  ([CLIFF-RACER-WHOLE](lookbook/CLIFF-RACER-WHOLE.md), `tools/whole_model_check.py`). That covers its shipped bake and
  its animation table, and no rebake. Its beak and tail-fin tips come out thinner after the 8-bit encoding
  (SKEL-POSE-GRID-THINS-LIMBS-68). That is a question of encoding precision, judged at that feature in the rendered
  result, never against the whole model's size; the racer's geometry is not changed because of it.
- **Four kinds of finding are reported apart:** seams, skeleton, encoding precision, and faults of the checker itself.

### What the posed check found

These were measured on the decoded models of the built images against the original on its full skeleton, as the
register entries named below record. This is not the real bake path: the status stays UNRESOLVED (section 8).

- **Skeleton reduction moves the drawn model.** Where the bake merges or drops bones, the vertices of those bones move
  with another bone. Measured in twelve table frames each on the guar and Fargoth, the drawn body differs from the
  original in animated poses: the guar's hips by up to 1.3 units and a person's torso by up to 7.1 units. The cliff
  racer and the kwama forager are not affected (SKEL-DROPPED-BONES-MOVE-SHAPE-72). The entry records no per-pose
  distances beyond these two maxima.
- **The 8-bit position grid is one box over every pose, so thin parts get thinner** (SKEL-POSE-GRID-THINS-LIMBS-68).
  On one resident of the v0.0.67 release the grid steps were 0.20, 0.39 and 0.16 units over a box of 50 by 100 by 42
  units around a figure about 32 units tall; the forearm's girth fell from 0.81 to 0.75 of the original between the
  reduced model and the model as drawn. On the unreduced models of v0.0.72-dev5, the cliff racer's grid (0.41, 0.88
  and 0.44 units per step) collapses a tail fin's tip in one pose and thins the bottom beak's tip from 0.47 by 0.23 to
  0.36 by 0.09 units, while all its joins stay closed in the twelve poses measured. The guar's front feet and a
  person's head pieces lose a fifth to a third of their depth or width. On a reduced person model, joins closed in the
  original open by up to 0.29 units. In v0.0.72-dev7, with steps of about 0.16 to 0.31 units, 1,747 of 2,445 creature
  parts, 21,518 of 28,701 parts of the person models and 88,526 of 117,771 resident parts were less than five grid steps
  across, so the grid cannot keep them at four fifths of their width or depth even unreduced.
- **The checker had faults of its own.** Some failures the check under development first reported came from the
  checker, not from the models (VERDICT-RING-SELECTION-DROPS-SMALL-PART-72, VERDICT-END-LIMIT-ABSOLUTE-72,
  VERDICT-RATIO-ROUNDED-BEFORE-LINE-72). They are reported apart from the three kinds above, and the broken cases
  listed above keep failing after each such correction.

## 6. The acceptance gate, to be enforced

ACTOR-BAKE-GATE-WARN-ONLY-72 tracks the change from reporting to deciding:

- the actor bake returns one verdict; a model without a pass receipt is refused by packaging;
- there is no warn mode for that verdict, and the flag that set the build's outer-hull stop to warn is taken out of the
  build chains;
- the model is judged as decoded, in the poses the engine draws, against the original posed the same way.

None of this is done until the demonstration below exists.

## 7. What is not known yet

- The cost of keeping the shape over every actor model of a build and per cell, and its runtime cost on the target
  machine (section 3 gives the per-model counts and the emulated gallery times only).
- Whether every model of the baseline can be reduced to pass at a count the engine can draw (up to 2,048 triangles on
  at most 2,000 shared vertices, MODEL_REDUCTION.md section 9), or is a budget conflict to be reported one by one.
- Whether a collar lying within a fraction of a unit of the neck (Fargoth's shirt) is judged on the drawn model or
  within the byte grid's reach (OUTER-HULL-NO-CLEARANCE-72).
- The posed comparison of sections 4 and 5 over the whole baseline: today's rows are rest-pose rows.

## 8. Status: UNRESOLVED

The actor mesh issue is **unresolved** until one end-to-end demonstration exists, made through the real production bake
on a named actor that fails today (the damaged guar or Fargoth):

1. the real bake **rejects** the old damaged result, with its verdict record;
2. the real bake **accepts** a repaired result for the same actor;
3. the exact decoded, packaged model, as the engine reads it, keeps the original's local shape (each part's width and
   depth along its length) and its intended joins in the tested poses, with numbers per part and per pose against the
   original posed the same way; and the accepted model's triangles, vertices and runtime cost are measured.

Until then no item on this subject is called fixed, and no release note calls it so, whatever checks or documents have
been added. The demonstration's record will be linked here.
