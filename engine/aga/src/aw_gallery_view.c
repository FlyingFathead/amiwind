/* SPDX-License-Identifier: GPL-2.0-or-later
 * NPC-FACE-GALLERY-RANKED-73: the arithmetic of the NPC gallery's views for stills (aw_gallery_view.h). No engine
 * state, nothing kept; the angles go through the engine's own AngleVectors (mathlib.c), so a view's axes are the
 * renderer's to the last bit.
 */
#include "quakedef.h"
#include "aw_skel.h"
#include "aw_rigidhead.h"
#include "aw_gallery_view.h"

void AW_GViewActorReady (aw_gview_actor_t *a)
{
	vec3_t	turned;
	turned[PITCH] = -a->angles[PITCH];	/* as R_AliasSetUpTransform turns a model */
	turned[YAW] = a->angles[YAW];
	turned[ROLL] = a->angles[ROLL];
	AngleVectors (turned, a->forward, a->right, a->up);
}

void AW_GViewGridToWorld (const aw_gview_actor_t *a, const float grid[3], float world[3])
{
	float	m[3];
	int		k;
	for (k=0 ; k<3 ; k++)
		m[k] = (grid[k] * a->scale[k] + a->scale_origin[k]) * a->axis_scale[k];
	for (k=0 ; k<3 ; k++)
		world[k] = a->origin[k] + a->forward[k] * m[0] - a->right[k] * m[1] + a->up[k] * m[2];
}

/* bone B's matrix times the rest point at V (i16 x y z) times REST: the posed point in the skeleton's units */
static void posed (const float bone[3][4], const unsigned char *v, float rest, float out[3])
{
	float	in[3];
	int		k;
	in[0] = (float)AW_RIGID_I16 (v) * rest;
	in[1] = (float)AW_RIGID_I16 (v + 2) * rest;
	in[2] = (float)AW_RIGID_I16 (v + 4) * rest;
	for (k=0 ; k<3 ; k++)
		out[k] = bone[k][0] * in[0] + bone[k][1] * in[1] + bone[k][2] * in[2] + bone[k][3];
}

void AW_GViewSkelGrid (const unsigned char *v, float rest_scale, const float world[][3][4], const float pose_origin[3],
	const float pose_step[3], float grid[3])
{
	float	a[3], b[3];
	int		k;
	posed (world[v[0]], v + 4, rest_scale, a);
	if (v[1] != AW_SKEL_NONE && v[2])
	{
		float	w = (float)v[2] * (1.0f / 255.0f);
		posed (world[v[1]], v + 10, rest_scale, b);
		for (k=0 ; k<3 ; k++)
			a[k] += (b[k] - a[k]) * w;
	}
	for (k=0 ; k<3 ; k++)
		grid[k] = (a[k] - pose_origin[k]) / pose_step[k];
}

static void box_empty (float box[6])
{
	int	k;
	for (k=0 ; k<3 ; k++)
	{
		box[k] = 1e30f;
		box[3+k] = -1e30f;
	}
}

static void box_add (float box[6], const float p[3])
{
	int	k;
	for (k=0 ; k<3 ; k++)
	{
		if (p[k] < box[k])
			box[k] = p[k];
		if (p[k] > box[3+k])
			box[3+k] = p[k];
	}
}

/* KIND 0: skeletal (AW_GViewSkelGrid), 1: byte frame; the world point of vertex I */
typedef struct {
	const unsigned char		*verts;
	int						kind;
	float					rest;
	const float				(*world)[3][4];
	const float				*origin, *step;
	const aw_gview_actor_t	*a;
} source_t;

static void point_of (const source_t *s, int i, float out[3])
{
	float	grid[3];
	if (!s->kind)
		AW_GViewSkelGrid (s->verts + (long)i * AW_SKEL_VERT_BYTES, s->rest, s->world, s->origin, s->step, grid);
	else
	{
		const unsigned char	*v = s->verts + (long)i * 4;
		grid[0] = v[0];
		grid[1] = v[1];
		grid[2] = v[2];
	}
	AW_GViewGridToWorld (s->a, grid, out);
}

/* the box of every vertex (HEAD < 0) or of those on bone HEAD alone; TOP: the vertices in the whole box's top share */
static int source_box (const source_t *s, int n, int head, int part, float box[6])
{
	float	p[3], cut;
	int		i, count = 0;
	box_empty (box);
	for (i=0 ; i<n ; i++)
	{
		if (part == AW_GVIEW_PART_HEAD && !AW_RigidHeadVert (s->verts + (long)i * AW_SKEL_VERT_BYTES, head))
			continue;
		point_of (s, i, p);
		box_add (box, p);
		count++;
	}
	if (part != AW_GVIEW_PART_TOP || !count)
		return count;
	cut = box[5] - (box[5] - box[2]) * AW_GVIEW_TOP_SHARE;
	box_empty (box);
	count = 0;
	for (i=0 ; i<n ; i++)
	{
		point_of (s, i, p);
		if (p[2] < cut)
			continue;
		box_add (box, p);
		count++;
	}
	return count;
}

int AW_GViewSkelBox (const unsigned char *verts, int n, float rest_scale, const float world[][3][4],
	const float pose_origin[3], const float pose_step[3], int head, int part, const aw_gview_actor_t *a, float box[6])
{
	source_t	s;
	s.verts = verts;
	s.kind = 0;
	s.rest = rest_scale;
	s.world = world;
	s.origin = pose_origin;
	s.step = pose_step;
	s.a = a;
	if (part == AW_GVIEW_PART_HEAD && head < 0)
	{
		box_empty (box);
		return 0;
	}
	return source_box (&s, n, head, part, box);
}

int AW_GViewFrameBox (const unsigned char *verts, int n, int part, const aw_gview_actor_t *a, float box[6])
{
	source_t	s;
	memset (&s, 0, sizeof(s));
	s.verts = verts;
	s.kind = 1;
	s.a = a;
	if (part == AW_GVIEW_PART_HEAD)
	{
		box_empty (box);
		return 0;
	}
	return source_box (&s, n, -1, part, box);
}

/* DBG-FACETRACK-73: the same points one by one (point_of), for a measure of its own (dbg facetrack's head camera) */
int AW_GViewSkelPoints (const unsigned char *verts, int n, float rest_scale, const float world[][3][4],
	const float pose_origin[3], const float pose_step[3], int head, const aw_gview_actor_t *a, aw_gview_point_fn each,
	void *ctx)
{
	source_t	s;
	float		p[3];
	int			i, count = 0;
	memset (&s, 0, sizeof(s));
	s.verts = verts;
	s.rest = rest_scale;
	s.world = world;
	s.origin = pose_origin;
	s.step = pose_step;
	s.a = a;
	for (i=0 ; i<n ; i++)
	{
		if (head >= 0 && !AW_RigidHeadVert (verts + (long)i * AW_SKEL_VERT_BYTES, head))
			continue;
		point_of (&s, i, p);
		each (ctx, p);
		count++;
	}
	return count;
}

int AW_GViewFramePoints (const unsigned char *verts, int n, const aw_gview_actor_t *a, aw_gview_point_fn each,
	void *ctx)
{
	source_t	s;
	float		p[3];
	int			i;
	memset (&s, 0, sizeof(s));
	s.verts = verts;
	s.kind = 1;
	s.a = a;
	for (i=0 ; i<n ; i++)
	{
		point_of (&s, i, p);
		each (ctx, p);
	}
	return n;
}

int AW_GViewSkelFacing (const float bone[3][4], const float pose_step[3], const aw_gview_actor_t *a, float out[3])
{
	float	grid[3], m[3], len;
	int		k;
	/* the rest front (the skeleton's +Y) turned by the bone, into grid steps, into the world (AW_GViewGridToWorld
	 * without its translations: a direction) */
	for (k=0 ; k<3 ; k++)
		grid[k] = (bone ? bone[k][1] : (k == 1 ? 1.0f : 0.0f)) / (pose_step ? pose_step[k] : 1.0f);
	for (k=0 ; k<3 ; k++)
		m[k] = grid[k] * a->scale[k] * a->axis_scale[k];
	for (k=0 ; k<3 ; k++)
		out[k] = a->forward[k] * m[0] - a->right[k] * m[1] + a->up[k] * m[2];
	len = (float)sqrt (out[0] * out[0] + out[1] * out[1] + out[2] * out[2]);
	if (len < 1e-9f)
		return 0;
	for (k=0 ; k<3 ; k++)
		out[k] /= len;
	return 1;
}

float AW_GViewYaw (int view, float front_yaw)
{
	float	yaw = front_yaw;
	if (view == AW_GVIEW_LEFT)
		yaw += 90;
	else if (view == AW_GVIEW_RIGHT)
		yaw -= 90;
	return yaw - 360 * (float)floor (yaw / 360);
}

void AW_GViewCamera (const float box[6], float yaw, float tan_x, float tan_y, float fill, float near_side,
	aw_gview_camera_t *out)
{
	vec3_t	angles, f, r, u;
	float	d = 0;
	int		i, c;
	angles[PITCH] = 0;
	angles[YAW] = yaw;
	angles[ROLL] = 0;
	AngleVectors (angles, f, r, u);
	for (i=0 ; i<3 ; i++)
		out->aim[i] = (box[i] + box[3+i]) * 0.5f;
	for (c=0 ; c<8 ; c++)
	{
		float	p[3], x, y, z, need;
		for (i=0 ; i<3 ; i++)
			p[i] = ((c >> i) & 1 ? box[3+i] : box[i]) - out->aim[i];
		x = DotProduct (p, r);
		y = DotProduct (p, u);
		z = DotProduct (p, f);		/* below 0: on the camera's side of the aim */
		need = (x < 0 ? -x : x) / (fill * tan_x) - z;
		if (need > d)
			d = need;
		need = (y < 0 ? -y : y) / (fill * tan_y) - z;
		if (need > d)
			d = need;
		need = near_side - z;
		if (need > d)
			d = need;
	}
	out->distance = d;
	for (i=0 ; i<3 ; i++)
	{
		out->origin[i] = out->aim[i] - d * f[i];
		out->angles[i] = angles[i];
	}
}

int AW_GViewProject (const aw_gview_projection_t *p, const float point[3], float out[2])
{
	vec3_t	angles, ahead, side, above, d;
	float	z;
	int		i;
	for (i=0 ; i<3 ; i++)
	{
		angles[i] = p->viewangles[i];
		d[i] = point[i] - p->vieworg[i];
	}
	AngleVectors (angles, ahead, side, above);	/* the view's vpn, vright and vup (r_main.c R_SetupFrame) */
	z = DotProduct (d, ahead);
	if (!(z > 0))
		return 0;
	out[0] = p->xcenter + p->xscale * DotProduct (d, side) / z;
	out[1] = p->ycenter - p->yscale * DotProduct (d, above) / z;
	return 1;
}
