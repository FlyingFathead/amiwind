/* SPDX-License-Identifier: GPL-2.0-or-later
 * DBG-FACETRACK-73: the rules of dbg facetrack (aw_facetrack.h): the command's words, the camera of a head, the easing,
 * the menu's distance steps. No engine state, nothing kept; the angles go through the engine's own AngleVectors and
 * Q_atan2 (mathlib.c), so the camera's axes are the renderer's to the last bit and no unimplemented FPU instruction is
 * used (tools/check_fpu_unimplemented.py). The native test: tests/aga_facetrack_test.c.
 */
#include "quakedef.h"
#include "aw_skel.h"
#include "aw_facetrack.h"

/* ---- the words ---- */
static int fold (int c) {return c >= 'A' && c <= 'Z' ? c - 'A' + 'a' : c;}
static int same_word (const char *a, const char *b)
{
	for (; *a && *b; a++, b++)
		if (fold ((unsigned char)*a) != fold ((unsigned char)*b))
			return 0;
	return !*a && !*b;
}
/* a plain number (digits, at most one point): 1 and *OUT; 0 when it is none */
static int number (const char *s, float *out)
{
	float	v = 0, scale = 1;
	int		digits = 0, point = 0;
	for (; *s; s++)
	{
		if (*s == '.' && !point) {point = 1; continue;}
		if (*s < '0' || *s > '9' || digits > 9)
			return 0;
		if (point) {scale *= 0.1f; v += (float)(*s - '0') * scale;}
		else v = v * 10 + (float)(*s - '0');
		digits++;
	}
	if (!digits)
		return 0;
	*out = v;
	return 1;
}
/* a whole number without a point */
static int whole (const char *s, long *out)
{
	float	v;
	const char	*p;
	for (p = s; *p; p++)
		if (*p < '0' || *p > '9')
			return 0;
	if (!number (s, &v) || v < 1 || v > 2000000000.0f)
		return 0;
	*out = (long)v;
	return 1;
}

int AW_FaceTrackArgs (int argc, const char *const *words, aw_ft_args_t *out)
{
	int		i = 0, id_words = 0, id_closed = 0;
	size_t	used = 0, n;
	memset (out, 0, sizeof (*out));
	if (argc <= 0) {out->command = AW_FT_CMD_MENU; return 1;}
	if (argc == 1)
	{
		if (same_word (words[0], "off")) {out->command = AW_FT_CMD_OFF; return 1;}
		if (same_word (words[0], "status")) {out->command = AW_FT_CMD_STATUS; return 1;}
		if (same_word (words[0], "orbit")) {out->command = AW_FT_CMD_ORBIT; out->orbit = 1; return 1;}
		if (same_word (words[0], "front")) {out->command = AW_FT_CMD_FRONT; return 1;}
	}
	if (argc >= 2 && same_word (words[0], "ref"))
	{
		if (!whole (words[1], &out->ref))
			return 0;
		i = 2;
		id_closed = 1;		/* a reference names the target: no id words after it */
	}
	for (; i < argc; i++)
	{
		const char	*w = words[i];
		if (same_word (w, "orbit")) {out->orbit = 1; if (id_words) id_closed = 1; continue;}
		if (same_word (w, "front")) {out->orbit = 0; if (id_words) id_closed = 1; continue;}
		if (same_word (w, "dist") || same_word (w, "distance"))
		{
			if (i + 1 >= argc || !number (words[i + 1], &out->distance) || out->distance <= 0 ||
				out->distance > AW_FT_DIST_MAX)
				return 0;
			i++;
			if (id_words) id_closed = 1;
			continue;
		}
		if (same_word (w, "fov"))
		{
			if (i + 1 >= argc || !number (words[i + 1], &out->fov) || out->fov < 10 || out->fov > 170)
				return 0;
			i++;
			if (id_words) id_closed = 1;
			continue;
		}
		{
			long	copy;
			if (whole (w, &copy))
			{
				/* a number: the copy after the id (dbg tp id's N), once; anywhere else it makes no command */
				if (!id_words || out->ref || out->copy)
					return 0;
				out->copy = copy;
				id_closed = 1;
				continue;
			}
		}
		if (id_closed || out->ref)
			return 0;
		n = strlen (w);
		if (!n || used + n + (id_words ? 1 : 0) >= sizeof (out->id))
			return 0;
		if (id_words)
			out->id[used++] = ' ';
		memcpy (out->id + used, w, n);
		used += n;
		out->id[used] = 0;
		id_words++;
	}
	if (!id_words && !out->ref)
		return 0;
	out->command = AW_FT_CMD_TRACK;
	return 1;
}

/* ---- the camera of a head ---- */
static void angles_of (const float facing[3], float angles[3], vec3_t forward, vec3_t right, vec3_t up)
{
	float	dir[3], flat;
	vec3_t	a;
	dir[0] = -facing[0]; dir[1] = -facing[1]; dir[2] = -facing[2];
	flat = (float)sqrt (dir[0] * dir[0] + dir[1] * dir[1]);
	angles[YAW] = flat > 1e-6f ? (float)(Q_atan2 (dir[1], dir[0]) * 180 / M_PI) : 0;
	if (angles[YAW] < 0)
		angles[YAW] += 360;
	angles[PITCH] = (float)(Q_atan2 (-dir[2], flat) * 180 / M_PI);
	if (angles[PITCH] > AW_FT_PITCH_MAX)
		angles[PITCH] = AW_FT_PITCH_MAX;
	if (angles[PITCH] < -AW_FT_PITCH_MAX)
		angles[PITCH] = -AW_FT_PITCH_MAX;
	angles[ROLL] = 0;
	VectorCopy (angles, a);
	AngleVectors (a, forward, right, up);
}

void AW_FaceTrackFacing (float yaw, float pitch, float facing[3])
{
	vec3_t	a, forward, right, up;
	a[PITCH] = pitch; a[YAW] = yaw; a[ROLL] = 0;
	AngleVectors (a, forward, right, up);
	facing[0] = -forward[0]; facing[1] = -forward[1]; facing[2] = -forward[2];
}

void AW_FaceTrackBegin (aw_ft_frame_t *f, const float facing[3])
{
	vec3_t	forward, right, up;
	int		k;
	memset (f, 0, sizeof (*f));
	angles_of (facing, f->angles, forward, right, up);
	for (k=0 ; k<3 ; k++)
	{
		f->axis[0][k] = right[k];
		f->axis[1][k] = up[k];
		f->axis[2][k] = -forward[k];
		f->cut_axis[k] = -forward[k];
	}
	f->cut = -1e30f;
}

void AW_FaceTrackLens (aw_ft_frame_t *f, float tan_x, float tan_y, float fill)
{
	f->kx = tan_x > 0 && fill > 0 ? 1.0f / (fill * tan_x) : 0;
	f->ky = tan_y > 0 && fill > 0 ? 1.0f / (fill * tan_y) : 0;
}

void AW_FaceTrackAdd (void *frame, const float point[3])
{
	aw_ft_frame_t	*f = (aw_ft_frame_t *)frame;
	float	q[3], c[3], r[4];
	int		k;
	if (f->cut > -1e29f && DotProduct (point, f->cut_axis) < f->cut)
		return;
	if (!f->n)
		VectorCopy (point, f->origin);
	VectorSubtract (point, f->origin, q);
	for (k=0 ; k<3 ; k++)
	{
		c[k] = DotProduct (q, f->axis[k]);
		if (!f->n || c[k] < f->lo[k])
			f->lo[k] = c[k];
		if (!f->n || c[k] > f->hi[k])
			f->hi[k] = c[k];
		f->sum[k] += point[k];
	}
	/* the camera this point needs on the back axis through ORIGIN's line: its depth plus its offset over the view's
	 * share, either side (the middle's own offset is taken off once it is known, in AW_FaceTrackCamera) */
	r[0] = c[2] + f->kx * c[0];
	r[1] = c[2] - f->kx * c[0];
	r[2] = c[2] + f->ky * c[1];
	r[3] = c[2] - f->ky * c[1];
	for (k=0 ; k<4 ; k++)
		if (!f->n || r[k] > f->reach[k])
			f->reach[k] = r[k];
	f->n++;
}

float AW_FaceTrackFrontCut (const aw_ft_frame_t *f, float share)
{
	float	o = DotProduct (f->origin, f->axis[2]);
	return o + f->hi[2] - share * (f->hi[2] - f->lo[2]);
}

int AW_FaceTrackCamera (const aw_ft_frame_t *f, float near_side, float distance, aw_ft_camera_t *out)
{
	float	centre[3], q[3], c[3], need[4], front, fit, d;
	int		k;
	memset (out, 0, sizeof (*out));
	if (f->n <= 0)
		return 0;
	for (k=0 ; k<3 ; k++)
		centre[k] = f->sum[k] / (float)f->n;
	VectorSubtract (centre, f->origin, q);
	for (k=0 ; k<3 ; k++)
		c[k] = DotProduct (q, f->axis[k]);
	front = f->hi[2] - c[2];		/* the head's front-most point, in front of its middle toward the camera */
	/* point i at (x, y, z) from the middle is drawn within the share while the camera stands at least
	 * z + |x| kx and z + |y| ky back: the most of the four reaches, each taken from the middle */
	need[0] = f->reach[0] - c[2] - f->kx * c[0];
	need[1] = f->reach[1] - c[2] + f->kx * c[0];
	need[2] = f->reach[2] - c[2] - f->ky * c[1];
	need[3] = f->reach[3] - c[2] + f->ky * c[1];
	fit = front + near_side;
	for (k=0 ; k<4 ; k++)
		if (need[k] > fit)
			fit = need[k];
	d = distance > 0 ? distance : fit;
	if (d < front + near_side)
		d = front + near_side;		/* never inside the head */
	VectorCopy (centre, out->aim);
	for (k=0 ; k<3 ; k++)
		out->origin[k] = centre[k] + f->axis[2][k] * d;
	VectorCopy (f->angles, out->angles);
	out->distance = d;
	out->fit = fit;
	return 1;
}

/* ---- what is framed ---- */
void AW_FaceTrackTurn (const float now[3][4], const float ref[3][3], float turn[3][4])
{
	int		i, j, k;
	for (i=0 ; i<3 ; i++)
	{
		for (j=0 ; j<3 ; j++)
		{
			turn[i][j] = 0;
			for (k=0 ; k<3 ; k++)
				turn[i][j] += now[i][k] * ref[j][k];
		}
		turn[i][3] = 0;
	}
}

int AW_FaceTrackHeadRef (const aw_skel_table_t *t, int head, float (*scratch)[3][4], float ref[3][3])
{
	aw_skel_group_t	g;
	int		group, i, j;
	float	frame = 0;
	if (!t || head < 0 || head >= t->bones)
		return 0;
	if ((group = AW_SkelGroup (t, "idle")) >= 0)
	{
		AW_SkelGroupAt (t, group, &g);
		frame = (float)g.first;
	}
	AW_SkelPose (t, frame, scratch);
	for (i=0 ; i<3 ; i++)
		for (j=0 ; j<3 ; j++)
			ref[i][j] = scratch[head][i][j];
	return 1;
}

static int gather (const aw_ft_measure_t *m, int head, aw_ft_frame_t *f)
{
	if (m->bones)
		return AW_GViewSkelPoints (m->verts, m->numverts, m->rest_scale, m->bones, m->pose_origin, m->pose_step, head,
			m->a, AW_FaceTrackAdd, f);
	return AW_GViewFramePoints (m->verts, m->numverts, m->a, AW_FaceTrackAdd, f);
}

int AW_FaceTrackMeasure (const aw_ft_measure_t *m, aw_ft_frame_t *f, float facing[3])
{
	aw_ft_frame_t	pass;
	float	turn[3][4], camera[3];
	int		head = m->bones && m->head >= 0;
	if (head && m->ref)
	{
		AW_FaceTrackTurn (m->bones[m->head], m->ref, turn);
		if (!AW_GViewSkelFacing ((const float (*)[4])turn, m->pose_step, m->a, facing))
			AW_GViewSkelFacing (NULL, NULL, m->a, facing);
	}
	else
		AW_GViewSkelFacing (NULL, NULL, m->a, facing);
	if (m->orbit)
		AW_FaceTrackFacing (m->orbit_yaw, m->orbit_pitch, camera);
	else
		VectorCopy (facing, camera);
	AW_FaceTrackBegin (f, camera);
	AW_FaceTrackLens (f, m->tan_x, m->tan_y, m->fill);
	if (head)
	{
		gather (m, m->head, f);
		return f->n > 0 ? AW_FT_PART_HEAD : -1;
	}
	/* no head bone: the front share along the model's own facing, then the camera's frame of those points alone */
	AW_FaceTrackBegin (&pass, facing);
	gather (m, -1, &pass);
	if (!pass.n)
		return -1;
	f->cut = AW_FaceTrackFrontCut (&pass, AW_FT_FRONT_SHARE);
	VectorCopy (pass.axis[2], f->cut_axis);
	gather (m, -1, f);
	if (f->n >= AW_FT_MIN_POINTS)
		return AW_FT_PART_FRONT;
	AW_FaceTrackBegin (f, camera);
	AW_FaceTrackLens (f, m->tan_x, m->tan_y, m->fill);
	gather (m, -1, f);
	return f->n > 0 ? AW_FT_PART_WHOLE : -1;
}

void AW_FaceTrackBox (aw_ft_frame_t *f, const float centre[3], float half_width, float half_height)
{
	int		i;
	float	p[3];
	for (i=0 ; i<8 ; i++)
	{
		p[0] = centre[0] + (i & 1 ? half_width : -half_width);
		p[1] = centre[1] + (i & 2 ? half_width : -half_width);
		p[2] = centre[2] + (i & 4 ? half_height : -half_height);
		AW_FaceTrackAdd (f, p);
	}
}

/* ---- the easing ---- */
void AW_FaceTrackEase (aw_ft_ease_t *e, const aw_ft_camera_t *camera, float dt, float rate, aw_ft_camera_t *out)
{
	float	want[3], k, len;
	vec3_t	forward, right, up;
	int		i;
	VectorSubtract (camera->origin, camera->aim, want);
	len = (float)sqrt (DotProduct (want, want));
	if (len > 1e-6f)
		VectorScale (want, 1.0f / len, want);
	else
		{want[0] = 1; want[1] = 0; want[2] = 0;}
	if (!e->ready || dt < 0)
	{
		VectorCopy (camera->aim, e->aim);
		VectorCopy (want, e->facing);
		e->distance = camera->distance;
		e->ready = 1;
	}
	else
	{
		k = rate * dt / (1 + rate * dt);
		for (i=0 ; i<3 ; i++)
		{
			e->aim[i] += (camera->aim[i] - e->aim[i]) * k;
			e->facing[i] += (want[i] - e->facing[i]) * k;
		}
		len = (float)sqrt (DotProduct (e->facing, e->facing));
		if (len > 1e-6f)
			VectorScale (e->facing, 1.0f / len, e->facing);
		else
			VectorCopy (want, e->facing);
		e->distance += (camera->distance - e->distance) * k;
	}
	angles_of (e->facing, out->angles, forward, right, up);
	VectorCopy (e->aim, out->aim);
	for (i=0 ; i<3 ; i++)
		out->origin[i] = e->aim[i] - forward[i] * e->distance;
	out->distance = e->distance;
	out->fit = camera->fit;
}

/* ---- the menu's distance steps ---- */
static const float distance_units[AW_FT_DIST_STEPS] = {0, 40, 96, 200};
static const char *const distance_names[AW_FT_DIST_STEPS] = {"Fit head", "Close", "Medium", "Far"};
float AW_FaceTrackDistanceOf (int step) {return step >= 0 && step < AW_FT_DIST_STEPS ? distance_units[step] : 0;}
const char *AW_FaceTrackDistanceName (int step)
{
	return step >= 0 && step < AW_FT_DIST_STEPS ? distance_names[step] : distance_names[0];
}
int AW_FaceTrackDistanceStep (int step, int delta)
{
	step += delta < 0 ? -1 : delta > 0 ? 1 : 0;
	return step < 0 ? 0 : step >= AW_FT_DIST_STEPS ? AW_FT_DIST_STEPS - 1 : step;
}
int AW_FaceTrackMenuLine (const char *id, long copies, int orbit, int step, char *out, int size)
{
	float	d = AW_FaceTrackDistanceOf (step);
	int		n;
	if (!id || !*id || strchr (id, '"') || strchr (id, ';') || strchr (id, '\n'))
		return -1;
	n = snprintf (out, (size_t)size, "aw_facetrack \"%s\"%s%s", id, copies > 1 ? " 1" : "", orbit ? " orbit" : "");
	if (n < 0 || n >= size)
		return -1;
	if (d > 0)
		n += snprintf (out + n, (size_t)(size - n), " dist %d", (int)d);
	if (n + 1 >= size)
		return -1;
	out[n++] = '\n';
	out[n] = 0;
	return n;
}
