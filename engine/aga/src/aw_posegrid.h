/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_posegrid.h: a grid of its own for a posed frame that the model's grid does not hold (DEAD-CREATURES-PRESSED-FLAT-79).
 * The code is in aw_skel.c; the renderer (r_alias.c) and the body's depth line (aw_corpse_rest.c) use it. A header of its
 * own: aw_skel.h keeps its bytes (the build cache counts it whole in the creature-model unit key).
 *
 * Why. A skeletal frame is posed onto the model's grid: 256 steps an axis over the box the builder measured. A creature
 * on the people's skeleton plays an appended table (aw_skel.h): its own few groups, then every group of the people's
 * table that it lacks. Its box is measured over its own groups alone, and a pose of the people's table that reaches past
 * it was pressed onto the grid's sides: a skeleton fallen in death3 was a sheet one step thick. A box over every frame of
 * both tables would hold them, with steps up to five times as coarse for the body that stands and fights.
 *
 * The method. The pose is measured before it is rounded. An axis the model's grid holds stays on the model's grid, step
 * for step; an axis it does not hold gets an origin of its own and, when the pose is longer than the grid, a coarser
 * step. A pose the model's grid holds on every axis is not touched: the same bytes as without the method.
 *
 * The allowance. A frame of the model's own groups, with no layer on it, is never measured: the standing and the fighting
 * body keeps its bytes and costs nothing. The builder holds such a frame to half a BYTE step (0.5) past the model's grid
 * (tools/pose_reach.py HALF). The byte grid rounds such a point onto its last step. The 16-bit grid (aw_pose16 1) draws
 * it there as well, so it is off by up to that half step, which is the byte grid's own rounding, and not by half a 16-bit
 * step. Measured over the v0.0.79 library: two frames, 0.0029 and 0.0034 of a byte step past. */
#ifndef AW_POSEGRID_H
#define AW_POSEGRID_H

#include "aw_skel.h"

/* a posed frame's grid in the steps of the model's: a place on the model's grid = v x step + origin. OWN 0: the model's
 * grid itself (step 1, origin 0 on every axis) */
typedef struct {
	float	step[3], origin[3];
	int		own;
} aw_posegrid_t;

/* How far a pose of an appended table's base may reach from the model's origin, in radii of the model's own box
 * (model_t radius): the renderer's first cull and the box of a pose it has not drawn yet hold a body up to here. The
 * builder refuses a creature that reaches farther (tools/pose_reach.py, the same number; tests/test_pose_grid.py holds
 * the two together). */
#define AW_POSE_REACH	1.5f

/* the box LO..HI of N vertices posed with WORLD, not rounded and not clamped, in the steps of the grid ORIGIN, SCALE (as
 * AW_SkelPoseVerts takes them). HEAD: the head bone when the head is drawn as one rigid piece (aw_rigidhead.h), whose
 * points are drawn from no grid and are left out; -1 measures every vertex. No vertex measured: LO over HI */
void AW_SkelPoseRange (const unsigned char *verts, int n, float rest_scale, const float world[][3][4],
	const float origin[3], const float scale[3], int head, float lo[3], float hi[3]);
/* the grid G of a pose whose box is LO..HI in the model's steps; 1 when it is one of its own. EDGE: how far past the
 * grid's first and last step a point still rounds onto it, half a step of the grid the pose is stored on (in the model's
 * steps: 0.5 for the byte grid, 0.5 / AW_POSE16_STEPS for the 16-bit one) */
int AW_PoseGridFit (const float lo[3], const float hi[3], float edge, aw_posegrid_t *g);
/* both, for BLOCK's vertices posed with WORLD: when the pose gets a grid of its own, BLOCK's pose origin and step are set
 * to it, so that whatever is then posed or folded with BLOCK is on that grid; 1 then */
int AW_PoseGridOf (aw_skel_block_t *block, int n, const float world[][3][4], int head, float edge, aw_posegrid_t *g);

#endif
