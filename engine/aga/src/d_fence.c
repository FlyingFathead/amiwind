/* SPDX-License-Identifier: GPL-2.0-or-later
 * d_fence.c: see-through ("fence") faces of the world, rooms and brush models
 * (ROOM-DECAL-ALPHA-62, CHIM-MODEL-FENCE-FACES-64).
 *
 * A face whose texture name starts with '{' (the converter names every texture
 * with see-through texels so; palette index 255 is its transparent texel) is
 * kept out of the edge list: r_bsp.c hands it to R_FenceAdd instead, which
 * appends it to a small per-frame list. After R_ScanEdges has drawn the opaque
 * world (z written), D_DrawFences draws each listed face on its own: rotated for
 * its entity as D_DrawSurfaces does for submodels, its lit tile from the surface
 * cache (r_surf.c passes index 255 through unshaded for these faces), clipped
 * against the view planes and the near plane in model space, one span per row
 * (the sprite rasteriser's pattern), then per texel: 255 = skip, else z read,
 * compare, z write and colour write. Models and sprites drawn after it z-test
 * against it. No sorting: nothing blends, and a transparent texel writes no z.
 *
 * The setting is aw_seethrough_material (cvar.c handles its values and the quiet
 * aliases aw_seethrough and aw_fence): cobwebs, hanging moss and leaves are drawn
 * with their see-through parts instead of solid rectangles. 1 is the default
 * since v0.0.64-dev4 (the fix ships on; its cost is measured on the dev4 bench
 * and the Pi), 2 = also seen from behind, 0 keeps every face on the edge list
 * as before: the old path stays selectable. Counters on the rcount line ("fn"):
 * faces drawn this way, texels visited, texels written.
 *
 * THE LIST'S LENGTH (FENCE-LIST-FULL-ROOM-FACES-SOLID-72): outdoors it holds AW_FENCE_FACES faces a frame, as before.
 * In a CHIM room it grows on demand, doubling from AW_FENCE_FACES up to AW_FENCE_ROOM_FACES. Until v0.0.72-dev6 a room
 * had the 384 too, and a busy room's faces past them were drawn solid on the edge list with their holes in palette
 * colour 255 (black). The Foreign Quarter Canalworks (vqi006) has 2,642 see-through faces; seen from one spot it lists
 * 475, and the last waterfall sheet came out as a black panel. 452 of the 1,326 rooms can list more than 384.
 * A growth the memory cannot give is refused once: the faces past the list are then drawn solid, as before, and
 * the room says so on the console once; the next room tries again. The room's list goes with the room
 * (chim_room.c ChimRoom_End calls chim_room_end_hook, D_FenceRelease), before the next room loads.
 */
#include "quakedef.h"
#include "r_local.h"
#include "d_local.h"
#include "aw_rcount.h"
#include "d_fence.h"
#include "aw_tryalloc.h"

cvar_t	aw_seethrough_material = {"aw_seethrough_material", "1"};
/* the engine route for two-sided see-through planes (cobwebs, hanging moss and vines): 1 = a fence face seen from
 * behind is drawn too (r_bsp.c R_FenceBack), mirrored; 0 = the back side stays culled (the method before; the
 * converter route, the build option --chim-fence-twosided-faces mirror, adds a mirrored face instead). Default 0
 * until the A/B on a full image decides (ROOM-DECAL-ALPHA-62). Only SURF_DRAWFENCE faces, never ordinary ones.
 * Since v0.0.64-dev4 aw_seethrough_material 2 selects the same route; this name is kept as a quiet alias. */
cvar_t	aw_fence_twosided = {"aw_fence_twosided", "0"};
extern int	r_fence_twosided;	/* r_bsp.c */
/* aw_seethrough_placed (FENCE-PLACED-ORIGIN-68, HAMMOCK-CANVAS-NOT-DRAWN-70): where a see-through face of a placed
 * model (any entity but the world: every placement of a CHIM room, the CHIM world's trees, vines and moss) is clipped
 * and projected from. Its own origin is the eye R_DrawBEntitiesOnList gives the same entity; the world's origin puts
 * the face where the placement would stand at the world origin: off screen for nearly every placement, so the listed
 * faces were not drawn at all (and every face past the list drawn solid).
 *   2 (the default) = from the placement's own origin while a CHIM room is loaded (chim_room.c ChimRoom_Active; a
 *     room links every placement as its own entity), outdoors from the world's origin as before. Up to v0.0.71-dev2
 *     the rooms were drawn as 0: the hammocks' cloth, the tapestries' and lanterns' see-through parts and the
 *     cobwebs of 953 of the 1,326 rooms were drawn nowhere (v0.0.71-dev2 build);
 *   1 = from the placement's own origin everywhere (the rally-game trees' panes, tools/chim_tree_rally.py,
 *     SOLSTHEIM-TREES-THREE-LOD-68, need it outdoors);
 *   0 = from the world's origin everywhere (the method before).
 * Outdoors stays as before until the maintainer has seen the pictures (it changes the look of every outdoor
 * see-through face). */
/* REGRESSION HAMMOCK-CANVAS-NOT-DRAWN-70: broke in v0.0.64-dev4 by b6558e73e; fixed in v0.0.71-dev3 (7661b2bde); guarded by tests/test_chim_fence.py::PlacedOriginNative.test_a_room_placements_see_through_face_is_drawn_where_it_stands; a change here must keep that test passing */
cvar_t	aw_seethrough_placed = {"aw_seethrough_placed", "2"};
int	ChimRoom_Active (void);		/* chim/chim_room.c: 1 while a CHIM room is loaded */

/* 1 = this frame's listed faces of placed models are drawn from each one's own origin, 0 = from the world's */
static int FencePlacedOwnOrigin (void)
{
	int	mode = (int)aw_seethrough_placed.value;

	return mode == 1 || (mode == 2 && ChimRoom_Active ());
}
/* REGRESSION HAMMOCK-CANVAS-NOT-DRAWN-70 end */

extern int	r_fence_cache_on;	/* r_surf.c: the fence block drawer for SURF_DRAWFENCE tiles */
extern vec3_t	transformed_modelorg;	/* d_edge.c */

#define AW_FENCE_FACES	384		/* faces per frame outdoors, and a room's list to start; more are drawn solid */
#define AW_FENCE_VERTS	72		/* polygon vertices after clipping (5 planes) */
/* a CHIM room's list at most: 16 x 384 (the build's busiest room, ric5e9a38a4d, has 5,174 see-through faces in all,
 * front and back); a face past it is drawn solid, as before */
#define AW_FENCE_ROOM_FACES	6144
#define AW_FENCE_FACE_BYTES	8		/* fenceface_t on the 68k: two pointers */
AW_RESIDENT_GROWS("a CHIM room's see-through faces past 384 (FENCE-LIST-FULL-ROOM-FACES-SOLID-72)",AW_FENCE_ROOM_FACES,AW_FENCE_FACE_BYTES);

typedef struct
{
	msurface_t	*surf;
	entity_t	*ent;
} fenceface_t;

static fenceface_t	fence_first[AW_FENCE_FACES];
static fenceface_t	*fence_faces = fence_first;	/* fence_first, or the list a room grew */
static int		fence_cap = AW_FENCE_FACES;	/* fence_faces' entries */
static int		fence_refused;			/* this room's growth was refused: no more tries until the next */
static int		fence_count;
extern void (*chim_room_end_hook) (void);	/* chim/chim_room.c: called when the room goes */
void D_FenceRelease (void);			/* below; the hook D_FenceInit sets (declared here, not in r_local.h) */
static int		fence_cache_state = -1;
static int		fence_miplevel;

typedef struct
{
	float	u, v;
} fencept_t;

static fencept_t	fence_pts[AW_FENCE_VERTS + 1];
static int		fence_nump, fence_minindex, fence_maxindex;
static sspan_t		fence_spans[MAXHEIGHT + 1];

extern int (*r_fence_add) (msurface_t *surf, entity_t *ent);	/* r_bsp.c */
extern void (*r_fence_begin) (void), (*r_fence_draw) (void);	/* r_main.c */

/* d_init.c D_Init: the switch and the hooks (r_bsp.c and r_main.c hold only
 * pointers, so their host tests link without this file) */
void D_FenceInit (void)
{
	Cvar_RegisterVariable (&aw_seethrough_material);
	Cvar_RegisterVariable (&aw_fence_twosided);
	Cvar_RegisterVariable (&aw_seethrough_placed);
	r_fence_add = R_FenceAdd;
	r_fence_begin = D_FenceBeginFrame;
	r_fence_draw = D_DrawFences;
	chim_room_end_hook = D_FenceRelease;
}

/* The surface cache holds a fence tile drawn one way or the other: flush it when
 * the switch changes, so aw_fence 0 shows exactly the old solid tiles. */
static void FenceCacheState (void)
{
	int	on = aw_seethrough_material.value != 0;

	if (on != fence_cache_state)
	{
		if (fence_cache_state != -1)
			D_FlushCaches ();
		fence_cache_state = on;
		r_fence_cache_on = on;
	}
}

void D_FenceBeginFrame (void)
{
	fence_count = 0;
	FenceCacheState ();
	/* aw_seethrough_material 2 = also seen from behind (the engine two-sided route); aw_fence_twosided 1 is its old name */
	r_fence_twosided = r_fence_cache_on && (aw_seethrough_material.value >= 2 || aw_fence_twosided.value != 0);
}

/* FENCE-LIST-FULL-ROOM-FACES-SOLID-72: a room's list doubled, at most AW_FENCE_ROOM_FACES, the faces listed so far
 * kept. 0 when it is at the most or the memory is not there: the face is drawn solid, as before; a refusal is said
 * once and not tried again until the next room. */
static int FenceGrow (void)
{
	int		cap = fence_cap * 2;
	fenceface_t	*grown;

	if (fence_refused || fence_cap >= AW_FENCE_ROOM_FACES)
		return 0;
	if (cap > AW_FENCE_ROOM_FACES)
		cap = AW_FENCE_ROOM_FACES;
	grown = (fenceface_t *)AW_TryMalloc ((unsigned long)cap * sizeof (fenceface_t));
	if (!grown)
	{
		fence_refused = 1;
		Con_Printf ("See-through faces: no memory for a list of %d in this room; the faces past %d are drawn solid\n",
			cap, fence_cap);
		return 0;
	}
	memcpy (grown, fence_faces, (size_t)fence_count * sizeof (fenceface_t));
	if (fence_faces != fence_first)
		free (fence_faces);
	fence_faces = grown;
	fence_cap = cap;
	return 1;
}

/* chim/chim_room.c ChimRoom_End (chim_room_end_hook): the room goes, the list it grew with it, before the next room
 * loads; the next room starts from AW_FENCE_FACES and may try to grow again */
void D_FenceRelease (void)
{
	if (fence_faces != fence_first)
		free (fence_faces);
	fence_faces = fence_first;
	fence_cap = AW_FENCE_FACES;
	fence_count = 0;
	fence_refused = 0;
}

/* r_bsp.c: 1 = the face is listed (keep it off the edge list), 0 = draw it solid. Past AW_FENCE_FACES only in a CHIM
 * room (outdoors the 384 stay: the placed models' listed faces are drawn from the world origin there,
 * FENCE-PLACED-ORIGIN-68, so a longer list would change the outdoor look). */
int R_FenceAdd (msurface_t *surf, entity_t *ent)
{
	if (!r_fence_cache_on)
		return 0;
	if (fence_count >= AW_FENCE_FACES && (!ChimRoom_Active () || (fence_count >= fence_cap && !FenceGrow ())))
		return 0;
	fence_faces[fence_count].surf = surf;
	fence_faces[fence_count].ent = ent;
	fence_count++;
	return 1;
}

/* One clip of the winding IN (n points) against PLANE into OUT; the back side goes. */
static int FenceClip (float (*in)[3], int n, float (*out)[3], clipplane_t *plane)
{
	int	i, count = 0;
	float	dists[AW_FENCE_VERTS + 1], frac;
	float	*a, *b;

	for (i=0 ; i<n ; i++)
		dists[i] = DotProduct (in[i], plane->normal) - plane->dist;
	dists[n] = dists[0];
	for (i=0 ; i<n ; i++)
	{
		a = in[i];
		b = in[i+1 < n ? i+1 : 0];
		if (dists[i] >= 0)
		{
			if (count >= AW_FENCE_VERTS)
				return 0;
			VectorCopy (a, out[count]);
			count++;
		}
		if (dists[i] == 0 || dists[i+1] == 0 || (dists[i] > 0) == (dists[i+1] > 0))
			continue;
		if (count >= AW_FENCE_VERTS)
			return 0;
		frac = dists[i] / (dists[i] - dists[i+1]);
		out[count][0] = a[0] + frac*(b[0] - a[0]);
		out[count][1] = a[1] + frac*(b[1] - a[1]);
		out[count][2] = a[2] + frac*(b[2] - a[2]);
		count++;
	}
	return count;
}

/* D_CalcGradients (d_edge.c) with this pass's own mip level. */
static void FenceGradients (msurface_t *pface, int mip)
{
	float	mipscale, t;
	vec3_t	p_temp1, p_saxis, p_taxis;

	mipscale = 1.0 / (float)(1 << mip);
	TransformVector (pface->texinfo->vecs[0], p_saxis);
	TransformVector (pface->texinfo->vecs[1], p_taxis);

	t = xscaleinv * mipscale;
	d_sdivzstepu = p_saxis[0] * t;
	d_tdivzstepu = p_taxis[0] * t;
	t = yscaleinv * mipscale;
	d_sdivzstepv = -p_saxis[1] * t;
	d_tdivzstepv = -p_taxis[1] * t;
	d_sdivzorigin = p_saxis[2] * mipscale - xcenter * d_sdivzstepu - ycenter * d_sdivzstepv;
	d_tdivzorigin = p_taxis[2] * mipscale - xcenter * d_tdivzstepu - ycenter * d_tdivzstepv;

	VectorScale (transformed_modelorg, mipscale, p_temp1);
	t = 0x10000*mipscale;
	sadjust = ((fixed16_t)(DotProduct (p_temp1, p_saxis) * 0x10000 + 0.5)) -
			((pface->texturemins[0] << 16) >> mip) + pface->texinfo->vecs[0][3]*t;
	tadjust = ((fixed16_t)(DotProduct (p_temp1, p_taxis) * 0x10000 + 0.5)) -
			((pface->texturemins[1] << 16) >> mip) + pface->texinfo->vecs[1][3]*t;
	bbextents = ((pface->extents[0] << 16) >> mip) - 1;
	bbextentt = ((pface->extents[1] << 16) >> mip) - 1;
}

/* The left edges (D_SpriteScanLeftEdge's walk over fence_pts). Rows inside the view only and each row once, as
 * there (ENGINE-STATIC-BUFFER-AUDIT-75 A1): fence_spans has one entry per screen row (MAXHEIGHT+1), so neither a
 * vertex a rounding step outside the view nor an outline that turns back up fills more entries than the view has
 * rows. A convex outline inside the view gives the same entries as before. */
static void FenceScanLeftEdge (void)
{
	int		i, v, itop, ibottom, lmaxindex;
	fencept_t	*pvert, *pnext;
	sspan_t		*pspan = fence_spans;
	float		du, dv, vtop, vbottom, slope;
	float		vfirst = ceil (r_refdef.fvrecty_adj), vlast = ceil (r_refdef.fvrectbottom_adj);
	fixed16_t	u, u_step;

	i = fence_minindex;
	if (i == 0)
		i = fence_nump;
	lmaxindex = fence_maxindex;
	if (lmaxindex == 0)
		lmaxindex = fence_nump;
	vtop = ceil (fence_pts[i].v);
	if (vtop < vfirst)
		vtop = vfirst;
	do
	{
		pvert = &fence_pts[i];
		pnext = pvert - 1;
		vbottom = ceil (pnext->v);
		if (vbottom > vlast)
			vbottom = vlast;
		if (vtop < vbottom)
		{
			du = pnext->u - pvert->u;
			dv = pnext->v - pvert->v;
			slope = du / dv;
			u_step = (int)(slope * 0x10000);
			u = (int)((pvert->u + (slope * (vtop - pvert->v))) * 0x10000) + (0x10000 - 1);
			itop = (int)vtop;
			ibottom = (int)vbottom;
			for (v=itop ; v<ibottom ; v++)
			{
				pspan->u = u >> 16;
				pspan->v = v;
				u += u_step;
				pspan++;
			}
		}
		if (vbottom > vtop)		/* down only */
			vtop = vbottom;
		i--;
		if (i == 0)
			i = fence_nump;
	} while (i != lmaxindex);
}

/* The right edges, clamped to the view rectangle, down only (D_SpriteScanRightEdge). */
static void FenceScanRightEdge (void)
{
	int		i, v, itop, ibottom;
	fencept_t	*pvert, *pnext;
	sspan_t		*pspan = fence_spans;
	float		du, dv, vtop, vbottom, slope, uvert, unext, vvert, vnext;
	fixed16_t	u, u_step;

	i = fence_minindex;
	vvert = fence_pts[i].v;
	if (vvert < r_refdef.fvrecty_adj)
		vvert = r_refdef.fvrecty_adj;
	if (vvert > r_refdef.fvrectbottom_adj)
		vvert = r_refdef.fvrectbottom_adj;
	vtop = ceil (vvert);
	do
	{
		pvert = &fence_pts[i];
		pnext = pvert + 1;
		vnext = pnext->v;
		if (vnext < r_refdef.fvrecty_adj)
			vnext = r_refdef.fvrecty_adj;
		if (vnext > r_refdef.fvrectbottom_adj)
			vnext = r_refdef.fvrectbottom_adj;
		vbottom = ceil (vnext);
		if (vtop < vbottom)
		{
			uvert = pvert->u;
			if (uvert < r_refdef.fvrectx_adj)
				uvert = r_refdef.fvrectx_adj;
			if (uvert > r_refdef.fvrectright_adj)
				uvert = r_refdef.fvrectright_adj;
			unext = pnext->u;
			if (unext < r_refdef.fvrectx_adj)
				unext = r_refdef.fvrectx_adj;
			if (unext > r_refdef.fvrectright_adj)
				unext = r_refdef.fvrectright_adj;
			du = unext - uvert;
			dv = vnext - vvert;
			slope = du / dv;
			u_step = (int)(slope * 0x10000);
			u = (int)((uvert + (slope * (vtop - vvert))) * 0x10000) + (0x10000 - 1);
			itop = (int)vtop;
			ibottom = (int)vbottom;
			for (v=itop ; v<ibottom ; v++)
			{
				pspan->count = (u >> 16) - pspan->u;
				u += u_step;
				pspan++;
			}
		}
		if (vbottom > vtop)		/* down only, as the left edges */
			vtop = vbottom;
		vvert = vnext;
		i++;
		if (i == fence_nump)
			i = 0;
	} while (i != fence_maxindex);
	pspan->count = DS_SPAN_LIST_END;
}

/* D_SpriteDrawSpans without the flora base push and the night shade (the tile is
 * lit already): texel 255 is skipped, every other texel z-tested and written. */
static void FenceDrawSpans (sspan_t *pspan)
{
	int		count, spancount, slowdepth, depthvalue;
	double		pixelzi, endzi;
	unsigned int	izistep, izi;
	byte		*pbase = cacheblock, *pdest, btemp;
	short		*pz;
	fixed16_t	s, t, snext, tnext, sstep = 0, tstep = 0;
	float		sdivz, tdivz, zi, z, du, dv, spancountminus1;
	float		sdivz8stepu = d_sdivzstepu * 8, tdivz8stepu = d_tdivzstepu * 8, zi8stepu = d_zistepu * 8;
	long		visited = 0, written = 0;

	izistep = fabs (d_zistepu) < 1 ? (unsigned int)(int)(d_zistepu*2147483648.0) : 0;
	do
	{
		pdest = (byte *)d_viewbuffer + (screenwidth * pspan->v) + pspan->u;
		pz = d_pzbuffer + (d_zwidth * pspan->v) + pspan->u;
		count = pspan->count;
		if (count <= 0)
			goto NextSpan;
		visited += count;

		du = (float)pspan->u;
		dv = (float)pspan->v;
		sdivz = d_sdivzorigin + dv*d_sdivzstepv + du*d_sdivzstepu;
		tdivz = d_tdivzorigin + dv*d_tdivzstepv + du*d_tdivzstepu;
		zi = d_ziorigin + dv*d_zistepv + du*d_zistepu;
		z = (float)0x10000 / zi;
		pixelzi = zi;
		endzi = pixelzi + (count-1)*(double)d_zistepu;
		slowdepth = !(pixelzi >= 0 && pixelzi <= 32767.0/32768 && endzi >= 0 && endzi <= 32767.0/32768);
		izi = slowdepth ? 0 : (unsigned int)(pixelzi*2147483648.0);

		s = (int)(sdivz * z) + sadjust;
		if (s > bbextents) s = bbextents; else if (s < 0) s = 0;
		t = (int)(tdivz * z) + tadjust;
		if (t > bbextentt) t = bbextentt; else if (t < 0) t = 0;

		do
		{
			spancount = count >= 8 ? 8 : count;
			count -= spancount;
			if (count)
			{
				sdivz += sdivz8stepu;
				tdivz += tdivz8stepu;
				zi += zi8stepu;
				z = (float)0x10000 / zi;
				snext = (int)(sdivz * z) + sadjust;
				if (snext > bbextents) snext = bbextents; else if (snext < 8) snext = 8;
				tnext = (int)(tdivz * z) + tadjust;
				if (tnext > bbextentt) tnext = bbextentt; else if (tnext < 8) tnext = 8;
				sstep = (snext - s) >> 3;
				tstep = (tnext - t) >> 3;
			}
			else
			{
				spancountminus1 = (float)(spancount - 1);
				sdivz += d_sdivzstepu * spancountminus1;
				tdivz += d_tdivzstepu * spancountminus1;
				zi += d_zistepu * spancountminus1;
				z = (float)0x10000 / zi;
				snext = (int)(sdivz * z) + sadjust;
				if (snext > bbextents) snext = bbextents; else if (snext < 8) snext = 8;
				tnext = (int)(tdivz * z) + tadjust;
				if (tnext > bbextentt) tnext = bbextentt; else if (tnext < 8) tnext = 8;
				if (spancount > 1)
				{
					sstep = (snext - s) / (spancount - 1);
					tstep = (tnext - t) / (spancount - 1);
				}
			}
			do
			{
				btemp = *(pbase + (s >> 16) + (t >> 16) * cachewidth);
				if (btemp != 255)
				{
					depthvalue = slowdepth ? (!(pixelzi > 0) ? 0 : pixelzi >= 32767.0/32768 ? 32767 :
						(int)(pixelzi*32768)) : (int)(izi >> 16);
					if (*pz <= depthvalue)
					{
						*pz = depthvalue;
						*pdest = btemp;
						written++;
					}
				}
				izi += izistep;
				if (slowdepth)
					pixelzi += d_zistepu;
				pdest++;
				pz++;
				s += sstep;
				t += tstep;
			} while (--spancount > 0);
			s = snext;
			t = tnext;
		} while (count > 0);
NextSpan:
		pspan++;
	} while (pspan->count != DS_SPAN_LIST_END);
	AW_RC_ADD(RC_FENCE_VISITED, visited);
	AW_RC_ADD(RC_FENCE_WRITTEN, written);
}

static void FenceDrawFace (fenceface_t *f)
{
	static float	clip[2][AW_FENCE_VERTS + 1][3];
	msurface_t	*s = f->surf;
	model_t		*m = f->ent->model;
	clipplane_t	nearplane;
	vec3_t		local, tv, p_normal;
	float		distinv, zi, nearzi = 0, ymin = 999999.9f, ymax = -999999.9f;
	int		i, n, cur = 0, lindex;
	surfcache_t	*pcache;

	if (s->numedges < 3 || s->numedges > AW_FENCE_VERTS - 8)
		return;
	for (i=0 ; i<s->numedges ; i++)
	{
		lindex = m->surfedges[s->firstedge + i];
		VectorCopy (m->vertexes[lindex > 0 ? m->edges[lindex].v[0] : m->edges[-lindex].v[1]].position, clip[0][i]);
	}
	n = s->numedges;
	/* the four view planes and the near plane, in model space (R_TransformFrustum) */
	VectorCopy (vpn, nearplane.normal);
	nearplane.dist = DotProduct (modelorg, vpn) + NEAR_CLIP;
	for (i=0 ; i<5 && n >= 3 ; i++)
	{
		n = FenceClip (clip[cur], n, clip[!cur], i < 4 ? &view_clipplanes[i] : &nearplane);
		cur = !cur;
	}
	if (n < 3)
		return;

	for (i=0 ; i<n ; i++)
	{
		VectorSubtract (clip[cur][i], modelorg, local);
		TransformVector (local, tv);
		if (tv[2] < NEAR_CLIP)
			tv[2] = NEAR_CLIP;
		zi = 1.0f / tv[2];
		if (zi > nearzi)
			nearzi = zi;
		fence_pts[i].u = xcenter + xscale * zi * tv[0];
		fence_pts[i].v = ycenter - yscale * zi * tv[1];
		if (fence_pts[i].v < ymin)
		{
			ymin = fence_pts[i].v;
			fence_minindex = i;
		}
		if (fence_pts[i].v > ymax)
		{
			ymax = fence_pts[i].v;
			fence_maxindex = i;
		}
	}
	if (ceil (ymin) >= ceil (ymax))
		return;
	fence_nump = n;
	fence_pts[n] = fence_pts[0];

	/* the plane's 1/z gradients (R_RenderFace) */
	TransformVector (s->plane->normal, p_normal);
	distinv = 1.0f / (s->plane->dist - DotProduct (modelorg, s->plane->normal));
	d_zistepu = p_normal[0] * xscaleinv * distinv;
	d_zistepv = -p_normal[1] * yscaleinv * distinv;
	d_ziorigin = p_normal[2] * distinv - xcenter * d_zistepu - ycenter * d_zistepv;

	fence_miplevel = D_MipLevelForScale (nearzi * scale_for_mip * s->texinfo->mipadjust);
	r_drawsurf.light = currententity ? currententity->aw_light : 0;
	r_drawsurf.tint = currententity ? currententity->aw_tint : 0;
	pcache = D_CacheSurface (s, fence_miplevel);
	cacheblock = (pixel_t *)pcache->data;
	cachewidth = pcache->width;
	FenceGradients (s, fence_miplevel);
	D_SetupFixedPointGradients ();

	FenceScanLeftEdge ();
	FenceScanRightEdge ();
	FenceDrawSpans (fence_spans);
	AW_RC(RC_FENCE_FACES);
}

/* r_main.c, after R_EdgeDrawing (the opaque world and its z) and before the
 * entities: every listed face, then the world drawing state back. */
void D_DrawFences (void)
{
	int	i, own_origin;
	vec3_t	local;
	double	t0;

	if (!fence_count)
		return;
	AW_RT_BEGIN(t0);
	own_origin = FencePlacedOwnOrigin ();
	/* start from the world's drawing state, whatever the last brush model left */
	VectorCopy (base_vpn, vpn);
	VectorCopy (base_vup, vup);
	VectorCopy (base_vright, vright);
	VectorCopy (base_modelorg, modelorg);
	R_TransformFrustum ();
	for (i=0 ; i<fence_count ; i++)
	{
		fenceface_t	*f = &fence_faces[i];

		currententity = f->ent;
		if (f->ent != &cl_entities[0])
		{
			VectorSubtract (r_origin, f->ent->origin, local);
			TransformVector (local, transformed_modelorg);
			/* the eye in the entity's own frame, as R_DrawBEntitiesOnList sets it before R_RotateBmodel turns it
			 * (the clip planes, the near plane and the projection below all read modelorg) */
			if (own_origin)
				VectorCopy (local, modelorg);
			R_RotateBmodel ();
		}
		else
			TransformVector (modelorg, transformed_modelorg);
		FenceDrawFace (f);
		if (f->ent != &cl_entities[0])
		{
			VectorCopy (base_vpn, vpn);
			VectorCopy (base_vup, vup);
			VectorCopy (base_vright, vright);
			VectorCopy (base_modelorg, modelorg);
			R_TransformFrustum ();
		}
	}
	fence_count = 0;
	currententity = &cl_entities[0];
	AW_RT_END(RT_FENCE, t0);
}
