/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_rigidhead.h: a person's head and hair drawn as one rigid piece on the head bone (NPC-FACE-POINTS-WOBBLE-IN-IDLE-72,
 * the method aw_rigidhead 1 in r_alias.c, the default since v0.0.72-dev8). Pure C on aw_skel.h, no engine state: the
 * renderer and the native test (tests/aga_rigidhead_test.c) use the same code. A header of its own: aw_skel.h keeps its
 * bytes (the build cache counts it whole in the creature-model unit key, UNIT-KEY-HEADER-NAMED-IN-MESSAGE-72).
 *
 * Why. A skeletal frame is posed into a grid that holds every pose of the table (the byte grid, or the 16-bit grid of
 * aw_pose16 1), and every vertex is rounded to its own step of it. On the shipped Fargoth (v0.0.72-dev7, the gallery's
 * idle loop) the byte steps are 0.25, 0.29 and 0.14 drawn units, and the points of his face moved against each other by
 * up to 0.32 units from one idle frame to the next (8 pixels in a close view at fov 40), though every point of his
 * head and hair hangs on the head bone alone and the pose before the rounding is rigid. In the original the head and
 * the hair are separate shapes on the head bone (OpenMW npcanimation.cpp: the head and hair parts are attached to
 * "Head"); their only motion of their own is the head's talk and blink morph.
 *
 * The method. Every vertex that hangs on the head bone alone is drawn from its stored rest position (the model's i16
 * rest position in the head bone's space, rest_scale apart: about 0.0003 drawn units on a person) through ONE matrix per
 * pose: the head bone's matrix folded with the grid's quantisation exactly as AW_SkelPoseVerts folds it, then the
 * renderer's view transform. It is never rounded to the grid, so the head keeps its shape in every pose; the rest of
 * the body keeps its grid frame. The talk pack's mouth offsets (in the head bone's rest units) and the face lent to an
 * opening person drawn from parts (in the byte grid's steps) are added to the same points (aw_talkpack.c
 * AW_TalkRigidOf). The head is known only on a table built on the humanoid stick (tools/skeletal_actor.py
 * STICK_BONES): a creature's own skeleton keeps its grid. */
#ifndef AW_RIGIDHEAD_H
#define AW_RIGIDHEAD_H

#include "aw_skel.h"

#define AW_RIGID_STICK_BONES	29
#define AW_RIGID_STICK_HEAD		4

/* a stored vertex's i16 rest position, big-endian (16-byte vertices: always at an even address): one load on the 68k,
 * the byte form elsewhere (as aw_skel.c SKEL_I16) */
#if defined(__m68k__)
#define AW_RIGID_I16(p)	(*(const short *)(const void *)(p))
#else
#define AW_RIGID_I16(p)	((short)(((p)[0] << 8) | (p)[1]))
#endif

/* The functions are static __inline__ (as aw_coord.h's): a file that includes this header for the moves' type alone
 * (aw_talkpack.c, aw_debug.c) gets no unused-function warning, which the engine build refuses. */

/* The head bone of a table built on the humanoid stick: its first 29 bones' parents are the stick's (the shared
 * humanoid table and the tables appended to it, and the beast table, whose extra bones follow the 29); else -1. */
static __inline__ int AW_RigidHeadBone (const short *parent, int bones)
{
	/* the humanoid stick's 29 bones' parents (tools/skeletal_actor.py STICK_BONES: bip01, pelvis, spine2, neck, head,
	 * the left arm with its shield bone and fingers, the right arm with its weapon bone and fingers, the legs); the
	 * head (bip01 head) is bone 4 */
	static const short aw_rigid_stick[AW_RIGID_STICK_BONES] = {
		-1, 0, 1, 2, 3, 3, 5, 6, 7, 8, 8, 10, 8, 12, 3, 14, 15, 16, 17, 17, 19, 17, 21, 1, 23, 24, 1, 26, 27
	};
	int i;
	if (!parent || bones < AW_RIGID_STICK_BONES)
		return -1;
	for (i=0 ; i<AW_RIGID_STICK_BONES ; i++)
		if (parent[i] != aw_rigid_stick[i])
			return -1;
	return AW_RIGID_STICK_HEAD;
}

/* 1 when a stored vertex (AW_SKEL_VERT_BYTES) hangs on HEAD alone: no second bone, or one weighted 0 (as
 * AW_SkelPoseVerts reads it) */
static __inline__ int AW_RigidHeadVert (const unsigned char *v, int head)
{
	return v[0] == head && (v[1] == AW_SKEL_NONE || !v[2]);
}

/* The head bone's matrix BONE (a matrix of AW_SkelPose's world) folded as AW_SkelPoseVerts folds it: a stored vertex's
 * i16 rest position in, its place on the grid out, not rounded: (BONE x (i16 x REST_SCALE) - ORIGIN) / SCALE x STEPS
 * (1 on the byte grid, AW_POSE16_STEPS on the 16-bit grid). */
static __inline__ void AW_RigidHeadFold (const float bone[3][4], float rest_scale, const float origin[3],
	const float scale[3],
	float steps, float out[3][4])
{
	int k, j;
	for (k=0 ; k<3 ; k++)
	{
		float inv = steps / scale[k];
		for (j=0 ; j<3 ; j++)
			out[k][j] = bone[k][j] * rest_scale * inv;
		out[k][3] = (bone[k][3] - origin[k]) * inv;
	}
}

/* OUT = M x the stored vertex V's i16 rest position, plus OFF (in i16 units; NULL: none) */
static __inline__ void AW_RigidHeadPoint (const float m[3][4], const unsigned char *v, const float *off, float out[3])
{
	float in[3];
	in[0] = (float)AW_RIGID_I16 (v + 4);
	in[1] = (float)AW_RIGID_I16 (v + 6);
	in[2] = (float)AW_RIGID_I16 (v + 8);
	if (off)
	{
		in[0] += off[0];
		in[1] += off[1];
		in[2] += off[2];
	}
	out[0] = m[0][0]*in[0] + m[0][1]*in[1] + m[0][2]*in[2] + m[0][3];
	out[1] = m[1][0]*in[0] + m[1][1]*in[1] + m[1][2]*in[2] + m[1][3];
	out[2] = m[2][0]*in[0] + m[2][1]*in[1] + m[2][2]*in[2] + m[2][3];
}

/* C = A x M, both 3 x 4 column form (M applied first): the view transform A of the grid's units over the folded head M */
static __inline__ void AW_RigidHeadConcat (const float a[3][4], const float m[3][4], float c[3][4])
{
	int r;
	for (r=0 ; r<3 ; r++)
	{
		c[r][0] = a[r][0]*m[0][0] + a[r][1]*m[1][0] + a[r][2]*m[2][0];
		c[r][1] = a[r][0]*m[0][1] + a[r][1]*m[1][1] + a[r][2]*m[2][1];
		c[r][2] = a[r][0]*m[0][2] + a[r][1]*m[1][2] + a[r][2]*m[2][2];
		c[r][3] = a[r][0]*m[0][3] + a[r][1]*m[1][3] + a[r][2]*m[2][3] + a[r][3];
	}
}

/* The vertices a speaking person's mouth or a lent face moves now, for the rigid head (aw_talkpack.c AW_TalkRigidOf):
 * N of them in rising order, vertex INDEX[i] moved by OFF[i x STRIDE + 0..2] x UNIT: in the head bone's rest units when
 * BONE is 1 (the talk pack's Talk morph), in the byte grid's steps when BONE is 0 (a face lent from an opening person's
 * own model, aw_npc_face.h). */
typedef struct {
	int						n, stride, bone;
	float					unit;
	const unsigned short	*index;
	const short				*off;
} aw_rigid_moves_t;

#endif
