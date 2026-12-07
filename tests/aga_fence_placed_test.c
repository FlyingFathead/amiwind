/* SPDX-License-Identifier: GPL-2.0-or-later
 * The see-through pass (engine/aga/src/d_fence.c) and a placed model (HAMMOCK-CANVAS-NOT-DRAWN-70,
 * FENCE-PLACED-ORIGIN-68). Every placement of a CHIM room is its own entity, as the hammock in Ulummusa is: its cloth
 * is a see-through face of that entity. Here one such face stands 20 units in front of the eye, its placement 500
 * units from the world origin, and the real R_FenceAdd, D_DrawFences, FenceDrawFace and span drawer run on it; the
 * view, its frustum and the surface cache are this fixture's (a 90 degree view of 64 x 64 pixels, the model unturned).
 *
 * A face drawn from the placement's own origin covers the middle of the view; drawn from the world's origin (the
 * method before) it lies 480 units behind the eye and nothing of it is drawn: the hammocks' missing cloth.
 *   aw_seethrough_placed 2, the default:  drawn while a CHIM room is loaded, not outdoors (outdoors as before);
 *   aw_seethrough_placed 1:               drawn everywhere;
 *   aw_seethrough_placed 0:               not drawn (the method before).
 * A face of the world itself is drawn under every value.
 */
#include "quakedef.h"
#include "r_local.h"
#include "d_local.h"
#include "d_fence.h"
#include <assert.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define VIEW_W	64
#define VIEW_H	64
#define TEXEL	7		/* every texel of the face's tile: not 255, so every one is drawn */

/* what d_fence.c reads of the rest of the engine (r_main.c, r_misc.c, r_bsp.c, r_surf.c, d_edge.c, d_vars.c, cl_main.c) */
entity_t	cl_entities[MAX_EDICTS];
entity_t	*currententity;
vec3_t		r_origin, vpn, vright, vup, base_vpn, base_vright, base_vup, modelorg, base_modelorg;
vec3_t		transformed_modelorg;
clipplane_t	view_clipplanes[4];
float		xcenter, ycenter, xscale, yscale, xscaleinv, yscaleinv, scale_for_mip = 1;
float		d_sdivzstepu, d_tdivzstepu, d_zistepu, d_sdivzstepv, d_tdivzstepv, d_zistepv;
float		d_sdivzorigin, d_tdivzorigin, d_ziorigin;
fixed16_t	sadjust, tadjust, bbextents, bbextentt;
int		cachewidth, screenwidth;
pixel_t		*cacheblock, *d_viewbuffer;
short		*d_pzbuffer;
unsigned int	d_zwidth;
refdef_t	r_refdef;
drawsurf_t	r_drawsurf;
int		r_fence_cache_on, r_fence_twosided;

extern cvar_t	aw_seethrough_placed;
int	R_FenceAdd (msurface_t *surf, entity_t *ent);
void	D_DrawFences (void);

static int	room_loaded;
int ChimRoom_Active (void) { return room_loaded; }
void D_SetupFixedPointGradients (void) {}
int D_MipLevelForScale (float scale) { (void)scale; return 0; }
void D_FlushCaches (void) {}

/* console.c Con_Printf: the lines the pass says (a room's list it could not grow, FENCE-LIST-FULL-ROOM-FACES-SOLID-72),
 * counted and the last kept (tests/aga_fence_room_list_test.c reads them) */
static int	con_lines;
static char	con_last[256];
void Con_Printf (char *fmt, ...)
{
	va_list	args;

	va_start (args, fmt);
	vsnprintf (con_last, sizeof (con_last), fmt, args);
	va_end (args);
	con_lines++;
}

/* r_misc.c TransformVector: world (or model) axes into view axes */
void TransformVector (vec3_t in, vec3_t out)
{
	out[0] = DotProduct (in, vright);
	out[1] = DotProduct (in, vup);
	out[2] = DotProduct (in, vpn);
}

/* r_misc.c R_TransformFrustum for a 90 degree view: the four edge planes through the eye (modelorg), facing in */
void R_TransformFrustum (void)
{
	static const float	side[4][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}};	/* left, right, bottom, top */
	int	i, k;

	for (i=0 ; i<4 ; i++)
	{
		for (k=0 ; k<3 ; k++)
			view_clipplanes[i].normal[k] = vpn[k] + side[i][0]*vright[k] + side[i][1]*vup[k];
		view_clipplanes[i].dist = DotProduct (modelorg, view_clipplanes[i].normal);
	}
}

/* r_bsp.c R_RotateBmodel: the placements here are unturned, so only the frustum follows modelorg */
void R_RotateBmodel (void)
{
	assert (currententity->angles[0] == 0 && currententity->angles[1] == 0 && currententity->angles[2] == 0);
	R_TransformFrustum ();
}

/* d_surf.c D_CacheSurface: one 16 x 16 tile of TEXEL */
static union
{
	surfcache_t	s;
	byte		raw[sizeof (surfcache_t) + 16*16];
} tile;

surfcache_t *D_CacheSurface (msurface_t *surface, int miplevel)
{
	(void)surface; (void)miplevel;
	tile.s.width = tile.s.height = 16;
	memset (tile.s.data, TEXEL, 16*16);
	return &tile.s;
}

/* one square face of 10 x 10 units on the plane x = AT of its model, facing -x (the eye looks along +x), its corners
 * clockwise as seen from the front (top left, top right, bottom right, bottom left: +y is left, +z up) */
typedef struct
{
	model_t		model;
	msurface_t	surf;
	mtexinfo_t	texinfo;
	mplane_t	plane;
	mvertex_t	verts[4];
	medge_t		edges[5];
	int		surfedges[4];
} face_model_t;

static void FaceModel (face_model_t *f, float at)
{
	static const float	yz[4][2] = {{5, 5}, {-5, 5}, {-5, -5}, {5, -5}};
	int	i;

	memset (f, 0, sizeof (*f));
	for (i=0 ; i<4 ; i++)
	{
		f->verts[i].position[0] = at;
		f->verts[i].position[1] = yz[i][0];
		f->verts[i].position[2] = yz[i][1];
		f->edges[i+1].v[0] = i;
		f->edges[i+1].v[1] = (i+1) & 3;
		f->surfedges[i] = i+1;
	}
	f->plane.normal[0] = -1;
	f->plane.dist = -at;
	f->texinfo.vecs[0][1] = -1;		/* s = 5 - y, t = 5 - z: 0 to 10 over the face */
	f->texinfo.vecs[0][3] = 5;
	f->texinfo.vecs[1][2] = -1;
	f->texinfo.vecs[1][3] = 5;
	f->texinfo.mipadjust = 1;
	f->surf.plane = &f->plane;
	f->surf.texinfo = &f->texinfo;
	f->surf.firstedge = 0;
	f->surf.numedges = 4;
	f->surf.extents[0] = f->surf.extents[1] = 16;
	f->surf.flags = SURF_DRAWFENCE | SURF_FENCEKNOWN;
	f->model.vertexes = f->verts;
	f->model.edges = f->edges;
	f->model.surfedges = f->surfedges;
}

static pixel_t	view[VIEW_W * VIEW_H];
static short	zbuf[VIEW_W * VIEW_H];

/* the face of ENT drawn by the fence pass this frame: the pixels it wrote, and their box */
static int Drawn (face_model_t *f, entity_t *ent, int *box)
{
	int	x, y, n = 0;

	memset (view, 0, sizeof (view));
	memset (zbuf, 0, sizeof (zbuf));
	VectorCopy (base_vpn, vpn);
	VectorCopy (base_vright, vright);
	VectorCopy (base_vup, vup);
	VectorCopy (base_modelorg, modelorg);
	currententity = &cl_entities[0];
	assert (R_FenceAdd (&f->surf, ent) == 1);
	D_DrawFences ();
	box[0] = box[1] = VIEW_W;
	box[2] = box[3] = -1;
	for (y=0 ; y<VIEW_H ; y++)
		for (x=0 ; x<VIEW_W ; x++)
			if (view[y*VIEW_W + x] == TEXEL)
			{
				n++;
				if (x < box[0]) box[0] = x;
				if (y < box[1]) box[1] = y;
				if (x > box[2]) box[2] = x;
				if (y > box[3]) box[3] = y;
			}
	/* the world's drawing state is back after the pass */
	assert (currententity == &cl_entities[0]);
	assert (VectorCompare (modelorg, base_modelorg) && VectorCompare (vpn, base_vpn));
	return n;
}

static int DrawnWith (face_model_t *f, entity_t *ent, float placed, int room)
{
	int	box[4], n;

	aw_seethrough_placed.value = placed;
	room_loaded = room;
	n = Drawn (f, ent, box);
	if (n)
	{
		/* the face's 10 units at 20 units in a 90 degree view of 64 pixels: 16 pixels across, in the middle */
		assert (box[0] >= 22 && box[2] <= 41 && box[1] >= 22 && box[3] <= 41);
		assert (box[2] - box[0] >= 12 && box[3] - box[1] >= 12);
	}
	return n;
}

int main (void)
{
	static face_model_t	placed_face, world_face;
	entity_t	*placement = &cl_entities[7];
	int		i;

	/* the eye 480 units along x, looking along +x (Quake's axes: +y is left, +z up) */
	r_origin[0] = 480;
	VectorCopy (r_origin, base_modelorg);
	base_vpn[0] = 1;
	base_vright[1] = -1;
	base_vup[2] = 1;
	xcenter = VIEW_W / 2.0f;
	ycenter = VIEW_H / 2.0f;
	xscale = VIEW_W / 2.0f;
	yscale = VIEW_H / 2.0f;
	xscaleinv = 1 / xscale;
	yscaleinv = 1 / yscale;
	r_refdef.fvrectx_adj = -0.5f;
	r_refdef.fvrecty_adj = -0.5f;
	r_refdef.fvrectright_adj = VIEW_W - 0.5f;
	r_refdef.fvrectbottom_adj = VIEW_H - 0.5f;
	screenwidth = d_zwidth = VIEW_W;
	d_viewbuffer = view;
	d_pzbuffer = zbuf;
	r_fence_cache_on = 1;

	/* the placement: its model's face on its own plane x = 0, the placement at x = 500 (20 units ahead) */
	FaceModel (&placed_face, 0);
	placement->model = &placed_face.model;
	placement->origin[0] = 500;
	/* the world's own face at x = 500 */
	FaceModel (&world_face, 500);
	cl_entities[0].model = &world_face.model;

	/* the default, as Cvar_RegisterVariable reads it (2), in a room: the cloth is drawn */
	assert (DrawnWith (&placed_face, placement, (float)atof (aw_seethrough_placed.string), 1) > 100);
	assert (!strcmp (aw_seethrough_placed.string, "2"));
	assert (DrawnWith (&placed_face, placement, 2, 0) == 0);	/* outdoors as before: the maintainer's decision */
	assert (DrawnWith (&placed_face, placement, 1, 0) > 100);
	assert (DrawnWith (&placed_face, placement, 1, 1) > 100);
	assert (DrawnWith (&placed_face, placement, 0, 1) == 0);	/* the method before: the cloth drawn nowhere */
	assert (DrawnWith (&placed_face, placement, 0, 0) == 0);
	for (i=0 ; i<3 ; i++)
	{
		assert (DrawnWith (&world_face, &cl_entities[0], (float)i, 1) > 100);
		assert (DrawnWith (&world_face, &cl_entities[0], (float)i, 0) > 100);
	}
	puts ("A room placement's see-through face is drawn where the placement stands (aw_seethrough_placed 2 in a room, "
	      "1 anywhere); 0 and 2 outdoors draw it from the world origin, where none of it is on screen.");
	return 0;
}
