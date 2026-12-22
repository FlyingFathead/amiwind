/*
Copyright (C) 1996-1997 Id Software, Inc.

This program is free software; you can redistribute it and/or
modify it under the terms of the GNU General Public License
as published by the Free Software Foundation; either version 2
of the License, or (at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.

See the GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program; if not, write to the Free Software
Foundation, Inc., 59 Temple Place - Suite 330, Boston, MA  02111-1307, USA.

*/
// r_bsp.c

#include "quakedef.h"
#include "r_local.h"
#include "aw_rcount.h"
#include "d_fence.h"

//
// current entity info
//
qboolean		insubmodel;
entity_t		*currententity;
vec3_t			modelorg, base_modelorg;
								// modelorg is the viewpoint reletive to
								// the currently rendering entity
vec3_t			r_entorigin;	// the currently rendering entity in world
								// coordinates

float			entity_rotation[3][3];

vec3_t			r_worldmodelorg;

int				r_currentbkey;

typedef enum {touchessolid, drawnode, nodrawnode} solidstate_t;

#define MAX_BMODEL_VERTS	500			// 6K
#define MAX_BMODEL_EDGES	1000		// 12K

static mvertex_t	*pbverts;
static bedge_t		*pbedges;
static int			numbverts, numbedges;

static mvertex_t	*pfrontenter, *pfrontexit;

static qboolean		makeclippededge;


//===========================================================================

/*
================
R_EntityRotate
================
*/
void R_EntityRotate (vec3_t vec)
{
	vec3_t	tvec;

	VectorCopy (vec, tvec);
	vec[0] = DotProduct (entity_rotation[0], tvec);
	vec[1] = DotProduct (entity_rotation[1], tvec);
	vec[2] = DotProduct (entity_rotation[2], tvec);
}


/*
================
R_RotateBmodel
================
*/
static void R_BuildBmodelRotation (entity_t *e)
{
	float	s, c, temp1[3][3], temp2[3][3], temp3[3][3];

	AW_FPUCOUNT(AW_FPU_ROTATE_TRIG);
// yaw
	Q_SinCosDeg (e->angles[YAW], &s, &c);

	temp1[0][0] = c;
	temp1[0][1] = s;
	temp1[0][2] = 0;
	temp1[1][0] = -s;
	temp1[1][1] = c;
	temp1[1][2] = 0;
	temp1[2][0] = 0;
	temp1[2][1] = 0;
	temp1[2][2] = 1;

// yaw only (converted buildings, doors): pitch and roll are identity
// matrices, so the products below would return temp1 unchanged
	if (!e->angles[PITCH] && !e->angles[ROLL])
	{
		memcpy (entity_rotation, temp1, sizeof(entity_rotation));
		return;
	}

// pitch
	Q_SinCosDeg (e->angles[PITCH], &s, &c);

	temp2[0][0] = c;
	temp2[0][1] = 0;
	temp2[0][2] = -s;
	temp2[1][0] = 0;
	temp2[1][1] = 1;
	temp2[1][2] = 0;
	temp2[2][0] = s;
	temp2[2][1] = 0;
	temp2[2][2] = c;

	R_ConcatRotations (temp2, temp1, temp3);

// roll
	Q_SinCosDeg (e->angles[ROLL], &s, &c);

	temp1[0][0] = 1;
	temp1[0][1] = 0;
	temp1[0][2] = 0;
	temp1[1][0] = 0;
	temp1[1][1] = c;
	temp1[1][2] = s;
	temp1[2][0] = 0;
	temp1[2][1] = -s;
	temp1[2][2] = c;

	R_ConcatRotations (temp1, temp3, entity_rotation);
}

/*
AmiWind: id's TODOs here ("should use a look-up table", "should really be
stored with the entity", "could cache lazily, stored in the entity") done the
GLQuake way: R_DrawBrushModel rotates only when an angle is non-zero. A model
with all angles zero gets the identity (rotating the view vectors by it
changes nothing, so that is skipped); otherwise the basis is kept in a small
cache keyed by the entity and rebuilt only when its angles change (the entity
structure keeps its size: no heap budget change). The edge drawer calls this
once per submodel surface, so most calls are cache hits. ENGINE-FPU-UNIMPL-31.
*/
#define	ROTATION_CACHE	64	// power of two; collisions only cost a rebuild
static struct
{
	entity_t	*entity;
	float		angles[3];
	float		rotation[3][3];
} rotation_cache[ROTATION_CACHE];

void R_RotateBmodel (void)
{
	entity_t	*e = currententity;
	int			slot;

	AW_FPUCOUNT(AW_FPU_ROTATE);
	if (!e->angles[0] && !e->angles[1] && !e->angles[2])
	{
		memset (entity_rotation, 0, sizeof(entity_rotation));
		entity_rotation[0][0] = entity_rotation[1][1] = entity_rotation[2][2] = 1;
		R_TransformFrustum ();
		return;
	}
	slot = ((unsigned long)e / sizeof(entity_t)) & (ROTATION_CACHE-1);
	if (rotation_cache[slot].entity == e && VectorCompare (rotation_cache[slot].angles, e->angles))
		memcpy (entity_rotation, rotation_cache[slot].rotation, sizeof(entity_rotation));
	else
	{
		R_BuildBmodelRotation (e);
		rotation_cache[slot].entity = e;
		VectorCopy (e->angles, rotation_cache[slot].angles);
		memcpy (rotation_cache[slot].rotation, entity_rotation, sizeof(entity_rotation));
	}

//
// rotate modelorg and the transformation matrix
//
	R_EntityRotate (modelorg);
	R_EntityRotate (vpn);
	R_EntityRotate (vright);
	R_EntityRotate (vup);

	R_TransformFrustum ();
}


/*
================
R_BmodelEdgesOut

A brush model whose clip into the world needs more than MAX_BMODEL_EDGES
clip edges loses the rest of that face this frame. id printed "Out of edges
for bmodel" at every such clip, every frame, which filled the console and
cost a print per clip (BMODEL-EDGES-OUT-SEYDA-72: near Seyda Neen and in the
wilderness). One console line the first time a model runs out, with its
name, as R_BmodelFaceSkipped does; r_bmodel_edgeouts counts every clip that
ran out since start-up. The faces are still cut: the limit is the open entry.
================
*/
#define BMODEL_EDGES_NAMED	8
int				r_bmodel_edgeouts;	/* clips out of edges since start-up */
static model_t	*r_bmodel_edgenamed[BMODEL_EDGES_NAMED];

static void R_BmodelEdgesOut (void)
{
	int		i;
	model_t	*m;

	r_bmodel_edgeouts++;
	m = currententity ? currententity->model : NULL;
	for (i=0 ; i<BMODEL_EDGES_NAMED ; i++)
	{
		if (r_bmodel_edgenamed[i] == m)
			return;
		if (!r_bmodel_edgenamed[i])
		{
			r_bmodel_edgenamed[i] = m;
			Con_Printf ("Out of edges for bmodel %s (said once per model)\n",
				m ? m->name : "?");
			return;
		}
	}
}


/*
================
R_RecursiveClipBPoly
================
*/
void R_RecursiveClipBPoly (bedge_t *pedges, mnode_t *pnode, msurface_t *psurf)
{
	bedge_t		*psideedges[2], *pnextedge, *ptedge;
	int			i, side, lastside;
	float		dist, frac, lastdist;
	mplane_t	*splitplane, tplane;
	mvertex_t	*pvert, *plastvert, *ptvert;
	mnode_t		*pn;

	AW_RC(RC_CLIP_NODES);
	psideedges[0] = psideedges[1] = NULL;

	makeclippededge = false;

// transform the BSP plane into model space
// FIXME: cache these?
	splitplane = pnode->plane;
	tplane.dist = splitplane->dist -
			DotProduct(r_entorigin, splitplane->normal);
	tplane.normal[0] = DotProduct (entity_rotation[0], splitplane->normal);
	tplane.normal[1] = DotProduct (entity_rotation[1], splitplane->normal);
	tplane.normal[2] = DotProduct (entity_rotation[2], splitplane->normal);

// clip edges to BSP plane
	for ( ; pedges ; pedges = pnextedge)
	{
		pnextedge = pedges->pnext;

	// set the status for the last point as the previous point
	// FIXME: cache this stuff somehow?
		plastvert = pedges->v[0];
		lastdist = DotProduct (plastvert->position, tplane.normal) -
				   tplane.dist;

		if (lastdist > 0)
			lastside = 0;
		else
			lastside = 1;

		pvert = pedges->v[1];

		dist = DotProduct (pvert->position, tplane.normal) - tplane.dist;

		if (dist > 0)
			side = 0;
		else
			side = 1;

		if (side != lastside)
		{
		// clipped
			if (numbverts >= MAX_BMODEL_VERTS)
				return;

		// generate the clipped vertex
			frac = lastdist / (lastdist - dist);
			ptvert = &pbverts[numbverts++];
			ptvert->position[0] = plastvert->position[0] +
					frac * (pvert->position[0] -
					plastvert->position[0]);
			ptvert->position[1] = plastvert->position[1] +
					frac * (pvert->position[1] -
					plastvert->position[1]);
			ptvert->position[2] = plastvert->position[2] +
					frac * (pvert->position[2] -
					plastvert->position[2]);

		// split into two edges, one on each side, and remember entering
		// and exiting points
		// FIXME: share the clip edge by having a winding direction flag?
			if (numbedges >= (MAX_BMODEL_EDGES - 1))
			{
				R_BmodelEdgesOut ();
				return;
			}

			ptedge = &pbedges[numbedges];
			ptedge->pnext = psideedges[lastside];
			psideedges[lastside] = ptedge;
			ptedge->v[0] = plastvert;
			ptedge->v[1] = ptvert;

			ptedge = &pbedges[numbedges + 1];
			ptedge->pnext = psideedges[side];
			psideedges[side] = ptedge;
			ptedge->v[0] = ptvert;
			ptedge->v[1] = pvert;

			numbedges += 2;

			if (side == 0)
			{
			// entering for front, exiting for back
				pfrontenter = ptvert;
				makeclippededge = true;
			}
			else
			{
				pfrontexit = ptvert;
				makeclippededge = true;
			}
		}
		else
		{
		// add the edge to the appropriate side
			pedges->pnext = psideedges[side];
			psideedges[side] = pedges;
		}
	}

// if anything was clipped, reconstitute and add the edges along the clip
// plane to both sides (but in opposite directions)
	if (makeclippededge)
	{
		if (numbedges >= (MAX_BMODEL_EDGES - 2))
		{
			R_BmodelEdgesOut ();
			return;
		}

		ptedge = &pbedges[numbedges];
		ptedge->pnext = psideedges[0];
		psideedges[0] = ptedge;
		ptedge->v[0] = pfrontexit;
		ptedge->v[1] = pfrontenter;

		ptedge = &pbedges[numbedges + 1];
		ptedge->pnext = psideedges[1];
		psideedges[1] = ptedge;
		ptedge->v[0] = pfrontenter;
		ptedge->v[1] = pfrontexit;

		numbedges += 2;
	}

// draw or recurse further
	for (i=0 ; i<2 ; i++)
	{
		if (psideedges[i])
		{
		// draw if we've reached a non-solid leaf, done if all that's left is a
		// solid leaf, and continue down the tree if it's not a leaf
			pn = pnode->children[i];

		// we're done with this branch if the node or leaf isn't in the PVS
			/* Match world far clipping: a culled leaf has no current sort key.
			 * Emitting its brush fragments can sort distant water over a wall. */
			if (pn->visframe == r_visframecount && AW_NodeVisible(pn->minmaxs))
			{
				if (pn->contents < 0)
				{
					if (pn->contents != CONTENTS_SOLID)
					{
						r_currentbkey = ((mleaf_t *)pn)->key;
						AW_RC(RC_FRAGMENTS);
						if (aw_rprof_on)
						{	/* dbg rprof: the emit share of the clip walk */
							unsigned long rp_t0;
							AW_RP_BEGIN(rp_t0);
							R_RenderBmodelFace (psideedges[i], psurf);
							AW_RP_END(RP_EMIT, rp_t0);
						}
						else
							R_RenderBmodelFace (psideedges[i], psurf);
					}
				}
				else
				{
					R_RecursiveClipBPoly (psideedges[i], pnode->children[i],
									  psurf);
				}
			}
		}
	}
}


/*
================
R_FaceSkipped

The tests of one front face of the current pass before its edges are copied
and clipped, in one walk over its vertices (every polygon vertex is the first
vertex of one of its edges); a test that is off costs nothing.

R_FACE_FAR, the aw_fog.c far tests (aw_far_faces, set by AW_FarPassBegin in
model space): bit 0, every vertex beyond the fog-exact depth and below the sky
ray's horizon (the face would draw only pixels that take the same colour
without it); bit 1 (aw_cull 5/6), the face's largest extent covers fewer than
aw_far_detail_pixels pixels at its nearest vertex.

R_FACE_OUT, the view (aw_view_reject; HEART-CHAMBER-FPS-NO-FOG-75): VIEW holds
the sides of the view the model's box crosses (its clip flags; the planes are
view_clipplanes, in model space after R_TransformFrustum). Every vertex more
than R_VIEW_MARGIN behind one of them: R_ClipEdge would cut each edge of the
face away at that plane (both of its ends behind it), and the screen-edge
pieces too (their ends lie on the face's edges), so no edge is emitted and no
surface is posted; the face draws no pixel. The margin is far above the
rounding of the points the clips make on the way (R_RecursiveClipBPoly,
R_ClipEdge): a face nearer the plane than that is sent as before.
================
*/
#define R_FACE_FAR		1
#define R_FACE_OUT		2
#define R_VIEW_MARGIN	1.0f

cvar_t aw_view_reject = {"aw_view_reject", "1", true};

static int R_FaceSkipped (model_t *pmodel, msurface_t *psurf, int view)
{
	int		j, k, lindex, hidden = aw_far_faces & 1, small = aw_far_faces & 2;
	float	*p, depth, nearest = 1e30f, lo[3], hi[3], size;

	for (j=0 ; j<psurf->numedges ; j++)
	{
		lindex = pmodel->surfedges[psurf->firstedge+j];
		p = r_pcurrentvertbase[lindex > 0 ? pmodel->edges[lindex].v[0] :
			pmodel->edges[-lindex].v[1]].position;
		if (hidden && (DotProduct (p, aw_far_depth) < aw_far_depth[3] ||
			DotProduct (p, aw_far_down) >= aw_far_down[3]))
			hidden = 0;
		if (small)
		{
			depth = DotProduct (p, aw_far_view);
			if (depth < nearest)
				nearest = depth;
			for (k=0 ; k<3 ; k++)
			{
				if (!j || p[k] < lo[k])
					lo[k] = p[k];
				if (!j || p[k] > hi[k])
					hi[k] = p[k];
			}
		}
		for (k=0 ; view >> k ; k++)
			if ((view & (1<<k)) && DotProduct (p, view_clipplanes[k].normal) -
				view_clipplanes[k].dist >= -R_VIEW_MARGIN)
				view &= ~(1<<k);	// this vertex is not behind side k
		if (!hidden && !small && !view)
			return 0;
	}
	if (hidden)
	{
		AW_RC(RC_FAR_FOG_FACES);
		return R_FACE_FAR;
	}
	if (small)
	{
		nearest -= aw_far_view[3];
		size = hi[0] - lo[0];
		if (hi[1] - lo[1] > size) size = hi[1] - lo[1];
		if (hi[2] - lo[2] > size) size = hi[2] - lo[2];
		if (nearest > 1 && size * xscale < aw_far_detail_pixels * nearest)
		{
			AW_RC(RC_FAR_DETAIL);
			return R_FACE_FAR;
		}
	}
	return view ? R_FACE_OUT : 0;
}


/*
================
R_FenceDivert

A see-through face (texture name prefix '{', d_fence.c) goes to the fence list
instead of the edge list: 1 = listed. The texture test runs once per face
(SURF_FENCEKNOWN); with aw_fence 0 or a full list R_FenceAdd refuses and the
face is drawn solid as before.
================
*/
/* d_fence.c sets it (D_FenceInit) to R_FenceAdd; host tests of this file link without it */
int (*r_fence_add) (msurface_t *surf, entity_t *ent);

static int R_FenceDivert (msurface_t *psurf)
{
	if (!(psurf->flags & SURF_FENCEKNOWN))
	{
		psurf->flags |= SURF_FENCEKNOWN;
		if (psurf->texinfo && psurf->texinfo->texture &&
			psurf->texinfo->texture->name[0] == AW_FENCE_TEXTURE_PREFIX &&
			!(psurf->flags & (SURF_DRAWSKY|SURF_DRAWTURB)))
			psurf->flags |= SURF_DRAWFENCE;
	}
	return (psurf->flags & SURF_DRAWFENCE) && r_fence_add && r_fence_add (psurf, currententity);
}

/* aw_fence_twosided 1 (d_fence.c sets it each frame): a see-through face that the back-face test
 * dropped (seen from behind) still goes to the fence list. d_fence.c draws it with its own clip,
 * projection and depth test, so its side does not matter there: the same texels, seen mirrored.
 * Only SURF_DRAWFENCE faces; every other face stays culled. */
int r_fence_twosided;

static int R_FenceBack (msurface_t *psurf)
{
	if (!r_fence_twosided)
		return 0;
	if ((psurf->flags & SURF_FENCEKNOWN) && !(psurf->flags & SURF_DRAWFENCE))
		return 0;
	return R_FenceDivert (psurf);
}


/*
================
R_BmodelFaceSkipped

A brush-model face the submodel paths cannot draw: no edges, or (the clipped
path, limit MAX_BMODEL_EDGES) more edges than its edge buffer holds. id's code
stopped the game with "no edges in bmodel" (CRASH-BMODEL-NO-EDGES-CAVERN-72:
a moved door in the Facility Cavern); the face is left out instead and the
rest of the model is drawn. One console line the first time a model has
such a face, with its name, the face number and its edge count, so the
model and the builder step that wrote it can be found.
================
*/
#define BMODEL_BAD_NAMED	8
int				r_bmodel_badfaces;	/* faces left out since start-up */
static model_t	*r_bmodel_badnamed[BMODEL_BAD_NAMED];

static int R_BmodelFaceSkipped (model_t *pmodel, msurface_t *psurf, int limit)
{
	int		i;

	if (psurf->numedges > 0 && psurf->numedges <= limit)
		return 0;
	r_bmodel_badfaces++;
	for (i=0 ; i<BMODEL_BAD_NAMED ; i++)
	{
		if (r_bmodel_badnamed[i] == pmodel)
			return 1;
		if (!r_bmodel_badnamed[i])
		{
			r_bmodel_badnamed[i] = pmodel;
			Con_Printf ("Brush model %s: face %d has %d edges, not drawn\n",
				pmodel->name, (int)(psurf - pmodel->surfaces), (int)psurf->numedges);
			return 1;
		}
	}
	return 1;
}


/*
================
R_DrawSolidClippedSubmodelPolygons
================
*/
void R_DrawSolidClippedSubmodelPolygo (model_t *pmodel)
{
	int			i, j, lindex, skip, view;
	vec_t		dot;
	msurface_t	*psurf;
	int			numsurfaces;
	mplane_t	*pplane;
	mvertex_t	bverts[MAX_BMODEL_VERTS];
	bedge_t		bedges[MAX_BMODEL_EDGES], *pbedge;
	medge_t		*pedge, *pedges;

// the sides of the view the model's box crosses (r_clipflags, R_BmodelCheckBBox): R_FaceSkipped
	view = aw_view_reject.value ? r_clipflags & 15 : 0;

	psurf = &pmodel->surfaces[pmodel->firstmodelsurface];
	numsurfaces = pmodel->nummodelsurfaces;
	pedges = pmodel->edges;

	for (i=0 ; i<numsurfaces ; i++, psurf++)
	{
	// a face with no edges, or more than bedges holds, is left out
		if (R_BmodelFaceSkipped (pmodel, psurf, MAX_BMODEL_EDGES))
			continue;

	// find which side of the node we are on
		pplane = psurf->plane;

		dot = DotProduct (modelorg, pplane->normal) - pplane->dist;
		AW_RC(RC_BF_TESTED);

	// a see-through face seen from behind (aw_fence_twosided)
		if (r_fence_twosided && !(((psurf->flags & SURF_PLANEBACK) && (dot < -BACKFACE_EPSILON)) ||
			(!(psurf->flags & SURF_PLANEBACK) && (dot > BACKFACE_EPSILON))) && R_FenceBack (psurf))
			continue;

	// draw the polygon
		if (((psurf->flags & SURF_PLANEBACK) && (dot < -BACKFACE_EPSILON)) ||
			(!(psurf->flags & SURF_PLANEBACK) && (dot > BACKFACE_EPSILON)))
		{
			AW_RC(RC_BF_FRONT);
			skip = aw_far_faces || view ? R_FaceSkipped (pmodel, psurf, view) : 0;
			if (skip == R_FACE_FAR)
				continue;
			if (R_FenceDivert (psurf))
				continue;	// the fence list clips and draws it itself, as before
			if (skip == R_FACE_OUT)
				continue;	// off the view: its edges would all be clipped away
			AW_RC(RC_CLIP_FACES);

		// copy the edges to bedges, flipping if necessary so always
		// clockwise winding
		// FIXME: if edges and vertices get caches, these assignments must move
		// outside the loop, and overflow checking must be done here
			pbverts = bverts;
			pbedges = bedges;
			numbverts = numbedges = 0;

			/* R_BmodelFaceSkipped left out a face with no edges: id stopped the game here */
			{
				pbedge = &bedges[numbedges];
				numbedges += psurf->numedges;

				for (j=0 ; j<psurf->numedges ; j++)
				{
				   lindex = pmodel->surfedges[psurf->firstedge+j];

					if (lindex > 0)
					{
						pedge = &pedges[lindex];
						pbedge[j].v[0] = &r_pcurrentvertbase[pedge->v[0]];
						pbedge[j].v[1] = &r_pcurrentvertbase[pedge->v[1]];
					}
					else
					{
						lindex = -lindex;
						pedge = &pedges[lindex];
						pbedge[j].v[0] = &r_pcurrentvertbase[pedge->v[1]];
						pbedge[j].v[1] = &r_pcurrentvertbase[pedge->v[0]];
					}

					pbedge[j].pnext = &pbedge[j+1];
				}

				pbedge[j-1].pnext = NULL;	// mark end of edges

				if (aw_rprof_on)
				{	/* dbg rprof: walk + emit of this face */
					unsigned long rp_t0;
					AW_RP_BEGIN(rp_t0);
					R_RecursiveClipBPoly (pbedge, currententity->topnode, psurf);
					AW_RP_END(RP_CLIP, rp_t0);
				}
				else
					R_RecursiveClipBPoly (pbedge, currententity->topnode, psurf);
			}
		}
	}
}


/*
================
R_DrawSubmodelPolygons
================
*/
void R_DrawSubmodelPolygons (model_t *pmodel, int clipflags)
{
	int			i, skip, view;
	vec_t		dot;
	msurface_t	*psurf;
	int			numsurfaces;
	mplane_t	*pplane;

// the sides of the view the model's box crosses (clipflags, R_BmodelCheckBBox): R_FaceSkipped
	view = aw_view_reject.value ? clipflags & 15 : 0;

	psurf = &pmodel->surfaces[pmodel->firstmodelsurface];
	numsurfaces = pmodel->nummodelsurfaces;

	for (i=0 ; i<numsurfaces ; i++, psurf++)
	{
	// a face with no edges is left out (R_RenderFace has no edge limit of its own)
		if (R_BmodelFaceSkipped (pmodel, psurf, 0x7fff))
			continue;

	// find which side of the node we are on
		pplane = psurf->plane;

		dot = DotProduct (modelorg, pplane->normal) - pplane->dist;
		AW_RC(RC_BF_TESTED);

	// a see-through face seen from behind (aw_fence_twosided)
		if (r_fence_twosided && !(((psurf->flags & SURF_PLANEBACK) && (dot < -BACKFACE_EPSILON)) ||
			(!(psurf->flags & SURF_PLANEBACK) && (dot > BACKFACE_EPSILON))) && R_FenceBack (psurf))
			continue;

	// draw the polygon
		if (((psurf->flags & SURF_PLANEBACK) && (dot < -BACKFACE_EPSILON)) ||
			(!(psurf->flags & SURF_PLANEBACK) && (dot > BACKFACE_EPSILON)))
		{
			AW_RC(RC_BF_FRONT);
			skip = aw_far_faces || view ? R_FaceSkipped (pmodel, psurf, view) : 0;
			if (skip == R_FACE_FAR)
				continue;
			if (R_FenceDivert (psurf))
				continue;	// the fence list clips and draws it itself, as before
			if (skip == R_FACE_OUT)
				continue;	// off the view: its edges would all be clipped away
			AW_RC(RC_LEAF_FACES);
			r_currentkey = ((mleaf_t *)currententity->topnode)->key;

			R_RenderFace (psurf, clipflags);
		}
	}
}


/*
================
R_RecursiveWorldNode
================
*/
void R_RecursiveWorldNode (mnode_t *node, int clipflags)
{
	if (node->contents == CONTENTS_SOLID)
		return;		// solid

	if (node->visframe != r_visframecount)
		return;
    if (!AW_NodeVisible(node->minmaxs)) return;

// cull the clipping planes if not trivial accept
// FIXME: the compiler is doing a lousy job of optimizing here; it could be
//  twice as fast in ASM
	if (clipflags)
	{
		short *minmaxs;
		int i;

		minmaxs = node->minmaxs;
		for (i=0 ; i<4 ; i++)
		{
			int *pindex;
			vec_t *normal;
			float d, dist;

			if (! (clipflags & (1<<i)) )
				continue;	// don't need to clip against it

		// generate accept and reject points
		// FIXME: do with fast look-ups or integer tests based on the sign bit
		// of the floating point values

			pindex = pfrustum_indexes[i];
			normal = view_clipplanes[i].normal;
			dist = view_clipplanes[i].dist;

			d = minmaxs[pindex[0]] * normal[0]
			  + minmaxs[pindex[1]] * normal[1]
			  + minmaxs[pindex[2]] * normal[2]
			  - dist;

			if (d <= 0.0)
				return;

			d = minmaxs[pindex[3+0]] * normal[0]
			  + minmaxs[pindex[3+1]] * normal[1]
			  + minmaxs[pindex[3+2]] * normal[2]
			  - dist;

			if (d >= 0.0)
				clipflags &= ~(1<<i);	// node is entirely on screen
		}
	}

// if a leaf node, draw stuff
	if (node->contents < 0)
	{
		int c;
		mleaf_t *pleaf;
		msurface_t **mark;

		pleaf = (mleaf_t *)node;

		mark = pleaf->firstmarksurface;
		c = pleaf->nummarksurfaces;

		if (c)
		{
			do
			{
				(*mark)->visframe = r_framecount;
				mark++;
			} while (--c);
		}

	// deal with model fragments in this leaf
		if (pleaf->efrags)
		{
			R_StoreEfrags (&pleaf->efrags);
		}

		pleaf->key = r_currentkey;
		r_currentkey++;		// all bmodels in a leaf share the same key
	}
	else
	{
	// node is just a decision point, so go down the apropriate sides

	// find which side of the node we are on
		double dot;
		int c, side;
		mplane_t *plane;

		plane = node->plane;

		switch (plane->type)
		{
		case PLANE_X:
			dot = modelorg[0] - plane->dist;
			break;
		case PLANE_Y:
			dot = modelorg[1] - plane->dist;
			break;
		case PLANE_Z:
			dot = modelorg[2] - plane->dist;
			break;
		default:
			dot = DotProduct (modelorg, plane->normal) - plane->dist;
			break;
		}

		if (dot >= 0)
			side = 0;
		else
			side = 1;

	// recurse down the children, front side first
		R_RecursiveWorldNode (node->children[side], clipflags);

	// draw stuff
		c = node->numsurfaces;

		if (c)
		{
			msurface_t *surf;

			surf = cl.worldmodel->surfaces + node->firstsurface;

			if (dot < -BACKFACE_EPSILON)
			{
				do
				{
					if ((surf->flags & SURF_PLANEBACK) &&
						(surf->visframe == r_framecount))
					{
						if (r_drawpolys)
						{
							if (r_worldpolysbacktofront)
							{
								if (numbtofpolys < MAX_BTOFPOLYS)
								{
									pbtofpolys[numbtofpolys].clipflags =
											clipflags;
									pbtofpolys[numbtofpolys].psurf = surf;
									numbtofpolys++;
								}
							}
							else
							{
								R_RenderPoly (surf, clipflags);
							}
						}
						else if (!R_FenceDivert (surf))
						{
							AW_RC(RC_WORLD_FACES);
							R_RenderFace (surf, clipflags);
						}
					}
					else if (surf->visframe == r_framecount)
						(void) R_FenceBack (surf);	/* a see-through face seen from behind (aw_fence_twosided) */

					surf++;
				} while (--c);
			}
			else if (dot > BACKFACE_EPSILON)
			{
				do
				{
					if (!(surf->flags & SURF_PLANEBACK) &&
						(surf->visframe == r_framecount))
					{
						if (r_drawpolys)
						{
							if (r_worldpolysbacktofront)
							{
								if (numbtofpolys < MAX_BTOFPOLYS)
								{
									pbtofpolys[numbtofpolys].clipflags =
											clipflags;
									pbtofpolys[numbtofpolys].psurf = surf;
									numbtofpolys++;
								}
							}
							else
							{
								R_RenderPoly (surf, clipflags);
							}
						}
						else if (!R_FenceDivert (surf))
						{
							AW_RC(RC_WORLD_FACES);
							R_RenderFace (surf, clipflags);
						}
					}
					else if (surf->visframe == r_framecount)
						(void) R_FenceBack (surf);	/* a see-through face seen from behind (aw_fence_twosided) */

					surf++;
				} while (--c);
			}

		// all surfaces on the same node share the same sequence number
			r_currentkey++;
		}

	// recurse down the back side
		R_RecursiveWorldNode (node->children[!side], clipflags);
	}
}



/*
================
R_RenderWorld
================
*/
void R_RenderWorld (void)
{
	int			i;
	model_t		*clmodel;
	btofpoly_t	btofpolys[MAX_BTOFPOLYS];

	pbtofpolys = btofpolys;

	currententity = &cl_entities[0];
	VectorCopy (r_origin, modelorg);
	clmodel = currententity->model;
	r_pcurrentvertbase = clmodel->vertexes;

	R_RecursiveWorldNode (clmodel->nodes, 15);

// if the driver wants the polygons back to front, play the visible ones back
// in that order
	if (r_worldpolysbacktofront)
	{
		for (i=numbtofpolys-1 ; i>=0 ; i--)
		{
			R_RenderPoly (btofpolys[i].psurf, btofpolys[i].clipflags);
		}
	}
}
