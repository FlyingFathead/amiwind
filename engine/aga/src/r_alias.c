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
// r_alias.c: routines for setting up to draw alias models

#include "quakedef.h"
#include "r_local.h"
#include "aw_rcount.h"
#include "aw_skel.h"
#include "aw_tryalloc.h"
#include "aw_items.h"
#include "d_local.h"	// FIXME: shouldn't be needed (is needed for patch
                        // right now, but that should move)

#define LIGHT_MIN	5		// lowest light value we'll allow, to avoid the
                            //  need for inner-loop light clamping

mtriangle_t		*ptriangles;
affinetridesc_t	r_affinetridesc;

void *			acolormap;	// FIXME: should go away

trivertx_t		*r_apverts;

// TODO: these probably will go away with optimized rasterization
mdl_t				*pmdl;
vec3_t				r_plightvec;
int					r_ambientlight;
float				r_shadelight;
aliashdr_t			*paliashdr;
finalvert_t			*pfinalverts;
auxvert_t			*pauxverts;
static float		ziscale;
/* First-person fist geometry extends closer than the world alias near plane.
 * Camera-space scaling preserves x/z and y/z while moving the effective fist
 * near plane from 5 to 1.25. World models and the separate torch are unchanged. */
static float aw_fist_clip_scale = 1.0f;
static model_t		*pmodel;

static vec3_t		alias_forward, alias_right, alias_up;

static maliasskindesc_t	*pskindesc;

int				r_amodels_drawn;
int				a_skinwidth;
int				r_anumverts;

float	aliastransform[3][4];

typedef struct {
    int	index0;
    int	index1;
} aedge_t;

static aedge_t	aedges[12] = {
{0, 1}, {1, 2}, {2, 3}, {3, 0},
{4, 5}, {5, 6}, {6, 7}, {7, 4},
{0, 5}, {1, 4}, {2, 7}, {3, 6}
};

#define NUMVERTEXNORMALS	162

float	r_avertexnormals[NUMVERTEXNORMALS][3] = {
#include "anorms.h"
};

void R_AliasTransformAndProjectFinalVerts (finalvert_t *fv,
    stvert_t *pstverts);
void R_AliasSetUpTransform (int trivial_accept);
void R_AliasTransformVector (vec3_t in, vec3_t out);
void R_AliasTransformFinalVert (finalvert_t *fv, auxvert_t *av,
    trivertx_t *pverts, stvert_t *pstverts);
void R_AliasProjectFinalVert (finalvert_t *fv, auxvert_t *av);


/*
================
R_AliasCheckBBox
================
*/
qboolean AW_AliasSphereVisible(vec3_t origin, float radius)
{
    int i;
    if(!(radius>0))return true;
    for(i=0;i<4;i++)
        if(DotProduct(origin,view_clipplanes[i].normal)-view_clipplanes[i].dist < -radius)return false;
    return true;
}

/* The box of a posed frame in the pose cache (below), or 0: a skeletal actor is culled by the box of the pose it
 * stands in, not by its rest frame's box, which holds every pose of the table (a body lying at full length): that
 * box let an actor off screen through the cull (SKEL-RUNTIME-COST-52; 3 alias models drawn against 2 baked at the
 * Balmora pose). */
static int AW_PoseBox (const model_t *model, const aliashdr_t *hdr, int frame, int torso, byte box[6]);
/* A skeletal entity's pose: its table frame, and while it holds a torch its left arm on the table's torch group
 * (aw_items.c AW_ItemsTorchLayer; SKEL-ITEM-TAGS-52). Returns the pose's key in the pose cache: the frame, or -1 less
 * the frame for the torch pose (a frame poses one way or the other); shielding its eyes in a storm its torso and right
 * arm on the table's idlestorm group at its own clock's frame (aw_items.c AW_ItemsStormLayer; ACTOR-STORM-POSE-51),
 * AW_STORM_KEY more, the storm's frame in *TORSO.
 * LAYERS and ROOTS (AW_SKEL_LAYERS each: the torch's, the storm's, the torso's; root -1 none) may be NULL.
 * ACTOR-DRAW-STOPS-LEGS-69: an entity E (NULL: none) drawing or putting away its weapon while it moves has its torso on
 * the draw's frame and its legs on the walk's (aw_animkit.c, this send's pick: R_AliasTorsoLayer); *TORSO (may be
 * NULL) is then 1 + that frame, else 0, a second part of the pose cache's key. */
#define AW_STORM_KEY 0x100000
int (*R_AliasTorchLayer)(const struct model_s *m, const void *skel_table, int frame, float *layer_frame, int *root);
int (*R_AliasStormLayer)(const struct model_s *m, const void *skel_table, int frame, float yaw, float *layer_frame,
                         int roots[3]);
int (*R_AliasTorsoLayer)(const entity_t *e, float *layer_frame, int *root);
/* NPC-CARRIED-LIGHTS-ONLY-GUARDS-69: the entity whose layers are asked now (R_AliasTorchLayer: an actor holds its own
 * light per actor, not per model; aw_items.c AW_ItemsTorchLayer); NULL when the caller gives none */
const entity_t *r_alias_layer_entity;
static int AW_SkelEntityKey (const entity_t *e, const model_t *model, const aliashdr_t *hdr, int frame, float yaw,
                             float *layers, int *roots, int *torso)
{
    float l;
    int r, key = frame, drawing = 0, storm[3];
    r_alias_layer_entity = e;
    if (roots)
        roots[0] = roots[1] = roots[2] = -1;
    if (torso)
        *torso = 0;
    if (e && R_AliasTorsoLayer && R_AliasTorsoLayer (e, &l, &r))
    {
        drawing = 1;
        if (layers)
            layers[2] = l;
        if (roots)
            roots[2] = r;
        if (torso)
            *torso = 1 + (int)l;
    }
    /* ACTOR-STORM-POSE-51 (v0.0.70): idlestorm on the torso and the right arm, as OpenMW plays it (Torso | RightArm); the
     * left arm keeps the actor's own frame (or its torch, below). Its frame keys the pose in the torso's place (never
     * with a draw: that is upper-body work, which stops the pose) */
    if (!drawing && R_AliasStormLayer && R_AliasStormLayer (model, hdr->aw_skel_table, frame, yaw, &l, storm))
    {
        key += AW_STORM_KEY;
        if (layers)
            layers[0] = (float)frame, layers[1] = l, layers[2] = l;
        if (roots)
            roots[0] = storm[0], roots[1] = storm[1], roots[2] = storm[2];
        if (torso)
            *torso = 1 + (int)l;
    }
    if (!R_AliasTorchLayer || !R_AliasTorchLayer (model, hdr->aw_skel_table, frame, &l, &r))
        return key;
    if (layers)
        layers[0] = l;
    if (roots)
        roots[0] = r;
    return -1 - key;
}

qboolean R_AliasCheckBBox (void)
{
    int					i, flags, frame, numv;
    aliashdr_t			*pahdr;
    float				zi, basepts[8][3], v0, v1, frac;
    finalvert_t			*pv0, *pv1, viewpts[16];
    auxvert_t			*pa0, *pa1, viewaux[16];
    maliasframedesc_t	*pframedesc;
    qboolean			zclipped, zfullyclipped;
    unsigned			anyclip, allclip;
    int					minz;

// expand, rotate, and translate points into worldspace

    currententity->trivial_accept = 0;
    pmodel = currententity->model;
    /* Reject wholly off-screen aliases before a cache miss can read the model
     * from disk. The exact animated bbox still handles every surviving model. */
    if(!AW_AliasSphereVisible(currententity->origin,pmodel->radius * R_SpriteEntityScale(currententity)))return false;
    pahdr = Mod_Extradata (pmodel);
    pmdl = (mdl_t *)((byte *)pahdr + pahdr->model);

    R_AliasSetUpTransform (0);

// construct the base bounding box for this frame
// (a skeletal model's frame is a frame of its animation table: its stored rest frame carries a box that holds
// every pose, written so by the builder)
    frame = pahdr->aw_skel ? 0 : currententity->frame;
// TODO: don't repeat this check when drawing?
    if ((frame >= pmdl->numframes) || (frame < 0))
    {
        Con_DPrintf ("No such frame %d %s\n", frame,
                pmodel->name);
        frame = 0;
    }

    pframedesc = &pahdr->frames[frame];
    {
        byte box[6];
        const byte *bmin = pframedesc->bboxmin.v, *bmax = pframedesc->bboxmax.v;
        int torso = 0, key = pahdr->aw_skel ? AW_SkelEntityKey (currententity, pmodel, pahdr, currententity->frame,
                                                             currententity->angles[YAW], NULL, NULL, &torso) : 0;
        if (pahdr->aw_skel && AW_PoseBox (pmodel, pahdr, key, torso, box))
            bmin = box, bmax = box + 3;

// x worldspace coordinates
        basepts[0][0] = basepts[1][0] = basepts[2][0] = basepts[3][0] = (float)bmin[0];
        basepts[4][0] = basepts[5][0] = basepts[6][0] = basepts[7][0] = (float)bmax[0];

// y worldspace coordinates
        basepts[0][1] = basepts[3][1] = basepts[5][1] = basepts[6][1] = (float)bmin[1];
        basepts[1][1] = basepts[2][1] = basepts[4][1] = basepts[7][1] = (float)bmax[1];

// z worldspace coordinates
        basepts[0][2] = basepts[1][2] = basepts[4][2] = basepts[5][2] = (float)bmin[2];
        basepts[2][2] = basepts[3][2] = basepts[6][2] = basepts[7][2] = (float)bmax[2];
    }

    zclipped = false;
    zfullyclipped = true;

    minz = 9999;
    for (i=0; i<8 ; i++)
    {
        R_AliasTransformVector  (&basepts[i][0], &viewaux[i].fv[0]);

        if (viewaux[i].fv[2] < ALIAS_Z_CLIP_PLANE)
        {
        // we must clip points that are closer than the near clip plane
            viewpts[i].flags = ALIAS_Z_CLIP;
            zclipped = true;
        }
        else
        {
            if (viewaux[i].fv[2] < minz)
                minz = viewaux[i].fv[2];
            viewpts[i].flags = 0;
            zfullyclipped = false;
        }
    }


    if (zfullyclipped)
    {
        return false;	// everything was near-z-clipped
    }

    numv = 8;

    if (zclipped)
    {
    // organize points by edges, use edges to get new points (possible trivial
    // reject)
        for (i=0 ; i<12 ; i++)
        {
        // edge endpoints
            pv0 = &viewpts[aedges[i].index0];
            pv1 = &viewpts[aedges[i].index1];
            pa0 = &viewaux[aedges[i].index0];
            pa1 = &viewaux[aedges[i].index1];

        // if one end is clipped and the other isn't, make a new point
            if (pv0->flags ^ pv1->flags)
            {
                frac = (ALIAS_Z_CLIP_PLANE - pa0->fv[2]) /
                       (pa1->fv[2] - pa0->fv[2]);
                viewaux[numv].fv[0] = pa0->fv[0] +
                        (pa1->fv[0] - pa0->fv[0]) * frac;
                viewaux[numv].fv[1] = pa0->fv[1] +
                        (pa1->fv[1] - pa0->fv[1]) * frac;
                viewaux[numv].fv[2] = ALIAS_Z_CLIP_PLANE;
                viewpts[numv].flags = 0;
                numv++;
            }
        }
    }

// project the vertices that remain after clipping
    anyclip = 0;
    allclip = ALIAS_XY_CLIP_MASK;

// TODO: probably should do this loop in ASM, especially if we use floats
    for (i=0 ; i<numv ; i++)
    {
    // we don't need to bother with vertices that were z-clipped
        if (viewpts[i].flags & ALIAS_Z_CLIP)
            continue;

        zi = 1.0 / viewaux[i].fv[2];

    // FIXME: do with chop mode in ASM, or convert to float
        v0 = (viewaux[i].fv[0] * xscale * zi) + xcenter;
        v1 = (viewaux[i].fv[1] * yscale * zi) + ycenter;

        flags = 0;

        if (v0 < r_refdef.fvrectx)
            flags |= ALIAS_LEFT_CLIP;
        if (v1 < r_refdef.fvrecty)
            flags |= ALIAS_TOP_CLIP;
        if (v0 > r_refdef.fvrectright)
            flags |= ALIAS_RIGHT_CLIP;
        if (v1 > r_refdef.fvrectbottom)
            flags |= ALIAS_BOTTOM_CLIP;

        anyclip |= flags;
        allclip &= flags;
    }

    if (allclip)
        return false;	// trivial reject off one side

    currententity->trivial_accept = !anyclip & !zclipped;

    if (currententity->trivial_accept)
    {
        if (minz > (r_aliastransition + (pmdl->size * r_resfudge)))
        {
            currententity->trivial_accept |= 2;
        }
    }

    return true;
}


/*
================
R_AliasTransformVector
================
*/
void R_AliasTransformVector (vec3_t in, vec3_t out)
{
    out[0] = DotProduct(in, aliastransform[0]) + aliastransform[0][3];
    out[1] = DotProduct(in, aliastransform[1]) + aliastransform[1][3];
    out[2] = DotProduct(in, aliastransform[2]) + aliastransform[2][3];
}


/*
================
R_AliasPreparePoints

General clipped case
================
*/
void R_AliasPreparePoints (void)
{
    int			i;
    stvert_t	*pstverts;
    finalvert_t	*fv;
    auxvert_t	*av;
    mtriangle_t	*ptri;
    finalvert_t	*pfv[3];

    pstverts = (stvert_t *)((byte *)paliashdr + paliashdr->stverts);
    r_anumverts = pmdl->numverts;
    fv = pfinalverts;
    av = pauxverts;

    for (i=0 ; i<r_anumverts ; i++, fv++, av++, r_apverts++, pstverts++)
    {
        R_AliasTransformFinalVert (fv, av, r_apverts, pstverts);
        if (av->fv[2] < ALIAS_Z_CLIP_PLANE)
            fv->flags |= ALIAS_Z_CLIP;
        else
        {
             R_AliasProjectFinalVert (fv, av);

            if (fv->v[0] < r_refdef.aliasvrect.x)
                fv->flags |= ALIAS_LEFT_CLIP;
            if (fv->v[1] < r_refdef.aliasvrect.y)
                fv->flags |= ALIAS_TOP_CLIP;
            if (fv->v[0] > r_refdef.aliasvrectright)
                fv->flags |= ALIAS_RIGHT_CLIP;
            if (fv->v[1] > r_refdef.aliasvrectbottom)
                fv->flags |= ALIAS_BOTTOM_CLIP;
        }
    }

//
// clip and draw all triangles
//
    r_affinetridesc.numtriangles = 1;

    ptri = (mtriangle_t *)((byte *)paliashdr + paliashdr->triangles);
    for (i=0 ; i<pmdl->numtris ; i++, ptri++)
    {
        pfv[0] = &pfinalverts[ptri->vertindex[0]];
        pfv[1] = &pfinalverts[ptri->vertindex[1]];
        pfv[2] = &pfinalverts[ptri->vertindex[2]];

        if ( pfv[0]->flags & pfv[1]->flags & pfv[2]->flags & (ALIAS_XY_CLIP_MASK | ALIAS_Z_CLIP) )
            continue;		// completely clipped

        if ( ! ( (pfv[0]->flags | pfv[1]->flags | pfv[2]->flags) &
            (ALIAS_XY_CLIP_MASK | ALIAS_Z_CLIP) ) )
        {	// totally unclipped
            r_affinetridesc.pfinalverts = pfinalverts;
            r_affinetridesc.ptriangles = ptri;
            D_PolysetDraw ();
        }
        else
        {	// partially clipped
            R_AliasClipTriangle (ptri);
        }
    }
}


/*
================
R_AliasSetUpTransform
================
*/
void R_AliasSetUpTransform (int trivial_accept)
{
    int				i;
    float			rotationmatrix[3][4], t2matrix[3][4];
    static float	tmatrix[3][4];
    static float	viewmatrix[3][4];
    vec3_t			angles;

// TODO: should really be stored with the entity instead of being reconstructed
// TODO: should use a look-up table
// TODO: could cache lazily, stored in the entity

    angles[ROLL] = currententity->angles[ROLL];
    angles[PITCH] = -currententity->angles[PITCH];
    angles[YAW] = currententity->angles[YAW];
    AngleVectors (angles, alias_forward, alias_right, alias_up);

    /* per axis: a model's x y z may take a scale each (the assembled player body's weight and height) */
    tmatrix[0][0] = pmdl->scale[0] * R_AliasAxisScale(currententity, 0);
    tmatrix[1][1] = pmdl->scale[1] * R_AliasAxisScale(currententity, 1);
    tmatrix[2][2] = pmdl->scale[2] * R_AliasAxisScale(currententity, 2);

    tmatrix[0][3] = pmdl->scale_origin[0] * R_AliasAxisScale(currententity, 0);
    tmatrix[1][3] = pmdl->scale_origin[1] * R_AliasAxisScale(currententity, 1);
    tmatrix[2][3] = pmdl->scale_origin[2] * R_AliasAxisScale(currententity, 2);

// TODO: can do this with simple matrix rearrangement

    for (i=0 ; i<3 ; i++)
    {
        t2matrix[i][0] = alias_forward[i];
        t2matrix[i][1] = -alias_right[i];
        t2matrix[i][2] = alias_up[i];
    }

    t2matrix[0][3] = -modelorg[0];
    t2matrix[1][3] = -modelorg[1];
    t2matrix[2][3] = -modelorg[2];

// FIXME: can do more efficiently than full concatenation
    R_ConcatTransforms (t2matrix, tmatrix, rotationmatrix);

// TODO: should be global, set when vright, etc., set
    VectorCopy (vright, viewmatrix[0]);
    VectorCopy (vup, viewmatrix[1]);
    VectorInverse (viewmatrix[1]);
    VectorCopy (vpn, viewmatrix[2]);

//	viewmatrix[0][3] = 0;
//	viewmatrix[1][3] = 0;
//	viewmatrix[2][3] = 0;

    R_ConcatTransforms (viewmatrix, rotationmatrix, aliastransform);

    aw_fist_clip_scale = 1.0f;
    /* the hands' near clip: the baked arms (28 frames) and the arms from parts (skeletal: aw_view.c, the only
     * skeletal models drawn as the view model) */
    if (currententity == &cl.viewent &&
        ((pmdl->numframes == 28 &&
          (!strcmp(currententity->model->name, "progs/v_nord.mdl") ||
           !strncmp(currententity->model->name, "progs/hands/", 12))) ||
         (paliashdr && paliashdr->aw_skel)))
    {
        int row, column;
        aw_fist_clip_scale = 4.0f;
        for (row = 0; row < 3; row++)
            for (column = 0; column < 4; column++)
                aliastransform[row][column] *= aw_fist_clip_scale;
        /* Use the clipped path even if stale entity metadata says otherwise. */
        currententity->trivial_accept = trivial_accept = 0;
    }


// do the scaling up of x and y to screen coordinates as part of the transform
// for the unclipped case (it would mess up clipping in the clipped case).
// Also scale down z, so 1/z is scaled 31 bits for free, and scale down x and y
// correspondingly so the projected x and y come out right
// FIXME: make this work for clipped case too?
    if (trivial_accept)
    {
        for (i=0 ; i<4 ; i++)
        {
            aliastransform[0][i] *= aliasxscale *
                    (1.0 / ((float)0x8000 * 0x10000));
            aliastransform[1][i] *= aliasyscale *
                    (1.0 / ((float)0x8000 * 0x10000));
            aliastransform[2][i] *= 1.0 / ((float)0x8000 * 0x10000);

        }
    }
}


/*
================
R_AliasTransformFinalVert
================
*/
void R_AliasTransformFinalVert (finalvert_t *fv, auxvert_t *av,
    trivertx_t *pverts, stvert_t *pstverts)
{
    int		temp;
    float	lightcos, *plightnormal;

    av->fv[0] = DotProduct(pverts->v, aliastransform[0]) +
            aliastransform[0][3];
    av->fv[1] = DotProduct(pverts->v, aliastransform[1]) +
            aliastransform[1][3];
    av->fv[2] = DotProduct(pverts->v, aliastransform[2]) +
            aliastransform[2][3];

    fv->v[2] = pstverts->s;
    fv->v[3] = pstverts->t;

    fv->flags = pstverts->onseam;

// lighting
    plightnormal = r_avertexnormals[pverts->lightnormalindex];
    lightcos = DotProduct (plightnormal, r_plightvec);
    temp = r_ambientlight;

    if (lightcos < 0)
    {
        temp += (int)(r_shadelight * lightcos);

    // clamp; because we limited the minimum ambient and shading light, we
    // don't have to clamp low light, just bright
        if (temp < 0)
            temp = 0;
    }

    fv->v[4] = temp;
}


#if	!id386
#if !id68k

/*
================
R_AliasTransformAndProjectFinalVerts
================
*/
void R_AliasTransformAndProjectFinalVerts (finalvert_t *fv, stvert_t *pstverts)
{
    int			i, temp;
    float		lightcos, *plightnormal, zi;
    trivertx_t	*pverts;

    pverts = r_apverts;

    for (i=0 ; i<r_anumverts ; i++, fv++, pverts++, pstverts++)
    {
    // transform and project
        zi = 1.0 / (DotProduct(pverts->v, aliastransform[2]) +
                aliastransform[2][3]);

    // x, y, and z are scaled down by 1/2**31 in the transform, so 1/z is
    // scaled up by 1/2**31, and the scaling cancels out for x and y in the
    // projection
        fv->v[5] = zi;

        fv->v[0] = ((DotProduct(pverts->v, aliastransform[0]) +
                aliastransform[0][3]) * zi) + aliasxcenter;
        fv->v[1] = ((DotProduct(pverts->v, aliastransform[1]) +
                aliastransform[1][3]) * zi) + aliasycenter;

        fv->v[2] = pstverts->s;
        fv->v[3] = pstverts->t;
        fv->flags = pstverts->onseam;

    // lighting
        plightnormal = r_avertexnormals[pverts->lightnormalindex];
        lightcos = DotProduct (plightnormal, r_plightvec);
        temp = r_ambientlight;

        if (lightcos < 0)
        {
            temp += (int)(r_shadelight * lightcos);

        // clamp; because we limited the minimum ambient and shading light, we
        // don't have to clamp low light, just bright
            if (temp < 0)
                temp = 0;
        }

        fv->v[4] = temp;
    }
}

#endif
#endif


/*
================
R_AliasProjectFinalVert
================
*/
void R_AliasProjectFinalVert (finalvert_t *fv, auxvert_t *av)
{
    float	zi;

// project points
    zi = 1.0 / av->fv[2];

    if (aw_fist_clip_scale != 1.0f)
    {
        float depth = zi * ziscale * aw_fist_clip_scale;
        /* Preserve the usual viewmodel depth bias. Newly visible geometry
         * nearer than three units saturates safely in the signed depth range. */
        if (depth > 2147418112.0f) depth = 2147418112.0f;
        fv->v[5] = depth;
    }
    else
        fv->v[5] = zi * ziscale;

    fv->v[0] = (av->fv[0] * aliasxscale * zi) + aliasxcenter;
    fv->v[1] = (av->fv[1] * aliasyscale * zi) + aliasycenter;
}


/*
================
R_AliasPrepareUnclippedPoints
================
*/
void R_AliasPrepareUnclippedPoints (void)
{
    stvert_t	*pstverts;
    finalvert_t	*fv;

    pstverts = (stvert_t *)((byte *)paliashdr + paliashdr->stverts);
    r_anumverts = pmdl->numverts;
// FIXME: just use pfinalverts directly?
    fv = pfinalverts;

    R_AliasTransformAndProjectFinalVerts (fv, pstverts);

    if (r_affinetridesc.drawtype)
        D_PolysetDrawFinalVerts (fv, r_anumverts);

    r_affinetridesc.pfinalverts = pfinalverts;
    r_affinetridesc.ptriangles = (mtriangle_t *)
            ((byte *)paliashdr + paliashdr->triangles);
    r_affinetridesc.numtriangles = pmdl->numtris;

    D_PolysetDraw ();
}

/*
===============
R_AliasSetupSkin
===============
*/
void R_AliasSetupSkin (void)
{
    int					skinnum;
    int					i, numskins;
    maliasskingroup_t	*paliasskingroup;
    float				*pskinintervals, fullskininterval;
    float				skintargettime, skintime;

    skinnum = currententity->skinnum;
    if ((skinnum >= pmdl->numskins) || (skinnum < 0))
    {
        Con_DPrintf ("R_AliasSetupSkin: no such skin # %d\n", skinnum);
        skinnum = 0;
    }

    pskindesc = ((maliasskindesc_t *)
            ((byte *)paliashdr + paliashdr->skindesc)) + skinnum;
    a_skinwidth = pmdl->skinwidth;

    if (pskindesc->type == ALIAS_SKIN_GROUP)
    {
        paliasskingroup = (maliasskingroup_t *)((byte *)paliashdr +
                pskindesc->skin);
        pskinintervals = (float *)
                ((byte *)paliashdr + paliasskingroup->intervals);
        numskins = paliasskingroup->numskins;
        fullskininterval = pskinintervals[numskins-1];

        skintime = cl.time + currententity->syncbase;

    // when loading in Mod_LoadAliasSkinGroup, we guaranteed all interval
    // values are positive, so we don't have to worry about division by 0
        skintargettime = skintime -
                ((int)(skintime / fullskininterval)) * fullskininterval;

        for (i=0 ; i<(numskins-1) ; i++)
        {
            if (pskinintervals[i] > skintargettime)
                break;
        }

        pskindesc = &paliasskingroup->skindescs[i];
    }

    r_affinetridesc.pskindesc = pskindesc;
    r_affinetridesc.pskin = (void *)((byte *)paliashdr + pskindesc->skin);
    r_affinetridesc.skinwidth = a_skinwidth;
    r_affinetridesc.seamfixupX16 =  (a_skinwidth >> 1) << 16;
    r_affinetridesc.skinheight = pmdl->skinheight;
}

/*
================
R_AliasSetupLighting
================
*/
void R_AliasSetupLighting (alight_t *plighting)
{

// guarantee that no vertex will ever be lit below LIGHT_MIN, so we don't have
// to clamp off the bottom
    r_ambientlight = plighting->ambientlight;

    if (r_ambientlight < LIGHT_MIN)
        r_ambientlight = LIGHT_MIN;

    r_ambientlight = (255 - r_ambientlight) << VID_CBITS;

    if (r_ambientlight < LIGHT_MIN)
        r_ambientlight = LIGHT_MIN;

    r_shadelight = plighting->shadelight;

    if (r_shadelight < 0)
        r_shadelight = 0;

    r_shadelight *= VID_GRADES;

// rotate the lighting vector into the model's frame of reference
    r_plightvec[0] = DotProduct (plighting->plightvec, alias_forward);
    r_plightvec[1] = -DotProduct (plighting->plightvec, alias_right);
    r_plightvec[2] = DotProduct (plighting->plightvec, alias_up);
}

/*
=================
R_AliasSetupFrame

set r_apverts
=================
*/
/* A skeletal model (aliashdr_t aw_skel, aw_skel.h): its vertices posed from the shared animation table at the
 * entity's frame (a frame of the table) into a scratch frame; everything after this draws it as any frame.
 * 0 when the block or its table cannot be used: the rest frame draws. */
/* Posed frames kept (SKEL-RUNTIME-COST-52): an actor's table frame changes about 8 times a second while it is drawn
 * 20 to 30 times, and actors of one model on one table frame (guards walking together) pose alike, so a posed frame
 * is made once per model and table frame and drawn from here until it is pushed out (the least recently used of
 * AW_POSE_CACHE). The key is the model, its header's place in the cache (a model evicted and loaded again elsewhere
 * misses, never matches stale bytes) and the frame. */
#define AW_POSE_CACHE	8		/* 8 x 12 KB; most skeletal models use under half of MAXALIASVERTS */
typedef struct {
    const model_t		*model;
    const aliashdr_t	*hdr;
    int					frame;
    int					torso;		/* 1 + the torso layer's frame, 0 none (ACTOR-DRAW-STOPS-LEGS-69) */
    unsigned			used;		/* aw_pose_clock when last drawn; 0 empty */
    byte				box[6];		/* the posed vertices' box (min x y z, max x y z), in the model's bytes */
    trivertx_t			verts[MAXALIASVERTS];
} aw_posed_t;
static aw_posed_t	aw_posed_kept[AW_POSE_CACHE];
/* With Fast RAM to spare (32 MB and more) AW_POSE_CACHE_LARGE slots, asked once (AW_TryMalloc: refused at 16 MB, the
 * 8 above then serve): a resident's idle loops through 8 table frames, so three idle actors in view pose every
 * step with 8 slots and never after their first loop with 32 (SKEL-RUNTIME-COST-52: about 10 ms a pose on the
 * slow-CPU preset). Held for the session; the C library's pool is freed at exit. */
#define AW_POSE_CACHE_LARGE	32
static aw_posed_t	*aw_posed = aw_posed_kept;
static int			aw_pose_slots = AW_POSE_CACHE, aw_pose_grown;
static unsigned		aw_pose_clock;	/* counts the cache's uses (its own: no renderer state needed) */
/* the table, key and layers of the bones R_AliasSkelFrame posed last (its static world); cleared with the cache, as
 * the tables are given back with it (a table loaded again at the same address is never taken for the old one) */
static const aw_skel_table_t	*posed_table;
static int			posed_key, posed_roots[AW_SKEL_LAYERS];
static float		posed_layers[AW_SKEL_LAYERS];
int	aw_pose_hits, aw_pose_misses;	/* frames drawn from the cache and posed: for a measurement or a dbg line */

/* NPC-TALK-MOUTH-STILL-69: a speaking NPC's open mouth (aw_talkpack.c; the hooks set in aw_debug.c, NULL in fixtures):
 * its talk level (1..3) keys the pose as well, AW_TALK_KEY a level (above every frame and AW_STORM_KEY), and its
 * head's talking vertices are posed again after AW_SkelPoseVerts; the bones' own pose is shared with the shut one */
#define AW_TALK_KEY 0x400000
int (*R_AliasTalkLevel)(const entity_t *e);
int (*R_AliasTalkApply)(const entity_t *e, const void *hdr, const aw_skel_block_t *block, const float world[][3][4],
                        unsigned char *out);
static int R_AliasSkelFrame (void)
{
    static float		world[AW_SKEL_MAX_BONES][3][4];
    aw_skel_block_t		block;
    const aw_skel_table_t	*table = (const aw_skel_table_t *)paliashdr->aw_skel_table;
    trivertx_t			*rest;
    aw_posed_t			*slot;
    int					i, frame = currententity->frame, key, bones_key, talk, torso, roots[AW_SKEL_LAYERS] = {-1, -1, -1};
    float				layers[AW_SKEL_LAYERS] = {0, 0, 0};
    if (!table || pmdl->numverts > MAXALIASVERTS || paliashdr->frames[0].type != ALIAS_SINGLE)
        return 0;
    key = bones_key = AW_SkelEntityKey (currententity, currententity->model, paliashdr, frame, currententity->angles[YAW],
                                        layers, roots, &torso);
    talk = R_AliasTalkLevel ? R_AliasTalkLevel (currententity) : 0;
    if (talk)
        key = key >= 0 ? key + talk * AW_TALK_KEY : key - talk * AW_TALK_KEY;
    if (!aw_pose_grown)
    {
        aw_posed_t *more = (aw_posed_t *)AW_TryMalloc (AW_POSE_CACHE_LARGE * sizeof(aw_posed_t));
        aw_pose_grown = 1;
        if (more)
        {
            memset (more, 0, AW_POSE_CACHE_LARGE * sizeof(aw_posed_t));
            aw_posed = more;
            aw_pose_slots = AW_POSE_CACHE_LARGE;
        }
    }
    slot = &aw_posed[0];
    for (i=0 ; i<aw_pose_slots ; i++)
    {
        aw_posed_t *p = &aw_posed[i];
        if (p->used && p->model == currententity->model && p->hdr == paliashdr && p->frame == key && p->torso == torso)
        {
            p->used = ++aw_pose_clock ? aw_pose_clock : ++aw_pose_clock;
            aw_pose_hits++;
            r_apverts = p->verts;
            return 1;
        }
        if (p->used < slot->used)
            slot = p;					/* the empty or least recently drawn one */
    }
    if (!AW_SkelBlockHead ((byte *)paliashdr + paliashdr->aw_skel,
                           AW_SKEL_BLOCK_HEAD + (long)pmdl->numverts * AW_SKEL_VERT_BYTES, pmdl->numverts, &block))
        return 0;
    rest = (trivertx_t *)((byte *)paliashdr + paliashdr->frames[0].frame);
    {
        double t0;				/* the posing's two halves timed for dbg rcount (its "kp" field) */
        /* the bones of the last pose kept: the assembled player body's parts (aw_player_parts.h) are several models
         * on one table at one frame, so the bones are posed once for all of them, only the vertices per part */
        AW_RT_BEGIN(t0);
        if (table != posed_table || bones_key != posed_key || memcmp (roots, posed_roots, sizeof(posed_roots)) ||
            memcmp (layers, posed_layers, sizeof(posed_layers)))
        {
            AW_SkelPoseLayers (table, (float)frame, AW_SKEL_LAYERS, layers, roots, world);
            posed_table = table;
            posed_key = bones_key;
            memcpy (posed_roots, roots, sizeof(posed_roots));
            memcpy (posed_layers, layers, sizeof(posed_layers));
        }
        AW_RT_END(RT_SKELPOSE, t0);
        AW_RT_BEGIN(t0);
        AW_SkelPoseVerts (block.data, &rest[0].lightnormalindex, sizeof(trivertx_t), pmdl->numverts, block.rest_scale,
                          (const float (*)[3][4])world, block.pose_origin, block.pose_step, (unsigned char *)slot->verts);
        if (talk && R_AliasTalkApply)
            R_AliasTalkApply (currententity, paliashdr, &block, (const float (*)[3][4])world, (unsigned char *)slot->verts);
        AW_RT_END(RT_SKELVERTS, t0);
    }
    slot->model = currententity->model;
    slot->hdr = paliashdr;
    slot->frame = key;
    slot->torso = torso;
    {
        /* the pose's own box, for the cull of its next draws (AW_PoseBox) */
        int k, v;
        for (k=0 ; k<3 ; k++)
            slot->box[k] = 255, slot->box[3+k] = 0;
        for (v=0 ; v<pmdl->numverts ; v++)
            for (k=0 ; k<3 ; k++)
            {
                byte b = slot->verts[v].v[k];
                if (b < slot->box[k])
                    slot->box[k] = b;
                if (b > slot->box[3+k])
                    slot->box[3+k] = b;
            }
    }
    slot->used = ++aw_pose_clock ? aw_pose_clock : ++aw_pose_clock;
    aw_pose_misses++;
    r_apverts = slot->verts;
    return 1;
}

unsigned long R_AliasPoseCacheRelease (void)
{
    unsigned long given = 0;
    if (aw_posed != aw_posed_kept)
    {
        free (aw_posed);
        given = AW_POSE_CACHE_LARGE * sizeof(aw_posed_t);
        aw_posed = aw_posed_kept;
        aw_pose_slots = AW_POSE_CACHE;
    }
    aw_pose_grown = 0;			/* asked again at the next skeletal draw, when memory allows */
    posed_table = NULL;			/* the bones posed last belong to a table being given back */
    memset (aw_posed_kept, 0, sizeof(aw_posed_kept));	/* their models are flushed: no slot may match a new one */
    return given;
}

static int AW_PoseBox (const model_t *model, const aliashdr_t *hdr, int frame, int torso, byte box[6])
{
    int i;
    for (i=0 ; i<aw_pose_slots ; i++)
        if (aw_posed[i].used && aw_posed[i].model == model && aw_posed[i].hdr == hdr && aw_posed[i].frame == frame &&
            aw_posed[i].torso == torso)
        {
            memcpy (box, aw_posed[i].box, 6);
            return 1;
        }
    return 0;
}

/* MAGIC-SHELL-EGG-STYLE-67: an alias entity's drawn box in its own space (map units, its scale on each axis applied,
 * x across, y along, z up from its origin): a skeletal model's box of the pose it was last drawn in (AW_PoseBox, the
 * cull's own box), else its frame's box. 0 when the model is not in the cache (never read from disk here: the cache
 * pointer itself, what Cache_Check returns, without touching its age; the host tests link this file without it). */
int R_AliasEntityBox (const entity_t *e, float lo[3], float hi[3])
{
    aliashdr_t	*hdr;
    mdl_t		*mdl;
    byte		pose[6];
    const byte	*bmin, *bmax;
    int			f, k;
    float		s;
    if (!e || !e->model || e->model->type != mod_alias || !(hdr = (aliashdr_t *)e->model->cache.data))
        return 0;
    mdl = (mdl_t *)((byte *)hdr + hdr->model);
    if (mdl->numframes <= 0)
        return 0;
    f = hdr->aw_skel ? 0 : e->frame;
    if (f < 0 || f >= mdl->numframes)
        f = 0;
    bmin = hdr->frames[f].bboxmin.v;
    bmax = hdr->frames[f].bboxmax.v;
    if (hdr->aw_skel)
    {
        int torso = 0, key = AW_SkelEntityKey (e, e->model, hdr, e->frame, e->angles[YAW], NULL, NULL, &torso);
        if (AW_PoseBox (e->model, hdr, key, torso, pose))
            bmin = pose, bmax = pose + 3;
    }
    for (k=0 ; k<3 ; k++)
    {
        s = R_AliasAxisScale (e, k);
        lo[k] = (bmin[k] * mdl->scale[k] + mdl->scale_origin[k]) * s;
        hi[k] = (bmax[k] * mdl->scale[k] + mdl->scale_origin[k]) * s;
    }
    return 1;
}

void R_AliasSetupFrame (void)
{
    int				frame;
    int				i, numframes;
    maliasgroup_t	*paliasgroup;
    float			*pintervals, fullinterval, targettime, time;

    if (paliashdr->aw_skel && R_AliasSkelFrame ())
        return;
    frame = currententity->frame;
    if ((frame >= pmdl->numframes) || (frame < 0))
    {
        Con_DPrintf ("R_AliasSetupFrame: no such frame %d\n", frame);
        frame = 0;
    }

    if (paliashdr->frames[frame].type == ALIAS_SINGLE)
    {
        r_apverts = (trivertx_t *)
                ((byte *)paliashdr + paliashdr->frames[frame].frame);
        return;
    }

    paliasgroup = (maliasgroup_t *)
                ((byte *)paliashdr + paliashdr->frames[frame].frame);
    pintervals = (float *)((byte *)paliashdr + paliasgroup->intervals);
    numframes = paliasgroup->numframes;
    fullinterval = pintervals[numframes-1];

    time = cl.time + currententity->syncbase;

//
// when loading in Mod_LoadAliasGroup, we guaranteed all interval values
// are positive, so we don't have to worry about division by 0
//
    targettime = time - ((int)(time / fullinterval)) * fullinterval;

    for (i=0 ; i<(numframes-1) ; i++)
    {
        if (pintervals[i] > targettime)
            break;
    }

    r_apverts = (trivertx_t *)
                ((byte *)paliashdr + paliasgroup->frames[i].frame);
}


/*
================
R_AliasDrawModel
================
*/
static void R_AliasDrawPrepared(alight_t *plighting,finalvert_t *finalverts,auxvert_t *auxverts)
{
    r_amodels_drawn++;

// cache align
    pfinalverts = (finalvert_t *)
            (((long)&finalverts[0] + CACHE_SIZE - 1) & ~(CACHE_SIZE - 1));
    pauxverts = &auxverts[0];

    R_AliasSetupSkin ();
    R_AliasSetUpTransform (currententity->trivial_accept);
    R_AliasSetupLighting (plighting);
    R_AliasSetupFrame ();

    if (!currententity->colormap)
        Sys_Error ("R_AliasDrawModel: !currententity->colormap");

    r_affinetridesc.drawtype = (currententity->trivial_accept == 3) &&
            r_recursiveaffinetriangles;

    if (r_affinetridesc.drawtype)
    {
        D_PolysetUpdateTables ();		// FIXME: precalc...
    }
    else
    {
#if	id386
        D_Aff8Patch (currententity->colormap);
#endif
    }

    acolormap = currententity->colormap;

    if (currententity != &cl.viewent)
        ziscale = (float)0x8000 * (float)0x10000;
    else
        ziscale = (float)0x8000 * (float)0x10000 * 3.0;

    if (currententity->trivial_accept)
        R_AliasPrepareUnclippedPoints ();
    else
        R_AliasPreparePoints ();
}

/* Separate non-inlined frames preserve the original 2000-vertex stack budget
 * for ordinary models. Expanded scratch exists only while drawing a larger one.
 * No persistent allocation and no increase to the 11 MiB engine arena. */
#ifdef __GNUC__
#define AW_ALIAS_NOINLINE __attribute__((noinline))
#else
#define AW_ALIAS_NOINLINE
#endif
static void AW_ALIAS_NOINLINE R_AliasDrawSmall(alight_t *lighting) {
    finalvert_t finalverts[2000+((CACHE_SIZE-1)/sizeof(finalvert_t))+1];
    auxvert_t auxverts[2000];
    R_AliasDrawPrepared(lighting,finalverts,auxverts);
}
static void AW_ALIAS_NOINLINE R_AliasDrawExpanded(alight_t *lighting) {
    finalvert_t finalverts[MAXALIASVERTS+((CACHE_SIZE-1)/sizeof(finalvert_t))+1];
    auxvert_t auxverts[MAXALIASVERTS];
    R_AliasDrawPrepared(lighting,finalverts,auxverts);
}
/* Alias triangles drawn this frame and the last (dbg npclod stats; aw_npc_lod.c rolls them). */
int aw_alias_tris_frame,aw_alias_tris_last;
void R_AliasDrawModel(alight_t *lighting) {
    paliashdr=(aliashdr_t *)Mod_Extradata(currententity->model);
    pmdl=(mdl_t *)((byte *)paliashdr+paliashdr->model);
    if(!AW_AliasBudgetAllows(pmdl->numverts,pmdl->numtris))return;
    AW_RC_ADD(RC_ALIAS_TRIS,pmdl->numtris);aw_alias_tris_frame+=pmdl->numtris;
    if(pmdl->numverts>2000)R_AliasDrawExpanded(lighting);
    else R_AliasDrawSmall(lighting);
}
