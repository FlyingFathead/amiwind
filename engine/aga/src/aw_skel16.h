/* aw_skel16.h: the skeletal posing onto the 16-bit grid, beside AW_SkelPoseVerts (aw_skel.h); the code is in aw_skel.c.
 * A header of its own so that aw_skel.h keeps its bytes: the build cache counts aw_skel.h whole in the creature-model
 * unit key (UNIT-KEY-HEADER-NAMED-IN-MESSAGE-72), so an edit there re-bakes every creature. It needs no other header. */
#ifndef AW_SKEL16_H
#define AW_SKEL16_H

/* ACTOR-POSED-VERTS-16BIT-72 (the method aw_pose16 1, r_alias.c): the same posing onto a grid 257 times finer, in the
 * same box: (pos - origin) / scale x AW_POSE16_STEPS, rounded and clamped 0..65535 (65535 = 255 x 257, so the byte
 * grid's last step is this grid's last). A part smaller than one byte step (a claw tip, a finger, a face's features:
 * ACTOR-BYTE-GRID-SMALL-PART-FLOOR-72, SKEL-POSE-GRID-THINS-LIMBS-68) keeps its width and depth. The model on disk
 * is unchanged; only the posed frame in memory is 8 bytes a vertex instead of 4. A drawn position is
 * v x (scale / AW_POSE16_STEPS) + scale_origin. */
#define AW_POSE16_STEPS		257
#define AW_POSE16_MAX		65535
typedef struct {
	unsigned short	v[3];
	unsigned char	lightnormalindex;
	unsigned char	pad;
} aw_trivertx16_t;
/* As AW_SkelPoseVerts, onto the 16-bit grid: out = n aw_trivertx16_t (pad 0). */
void AW_SkelPoseVerts16 (const unsigned char *verts, const unsigned char *normals, int normal_stride, int n,
	float rest_scale, const float world[][3][4], const float origin[3], const float scale[3], aw_trivertx16_t *out);

#endif
