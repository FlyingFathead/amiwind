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
#include "aw_skel16.h"
#include "aw_rigidhead.h"
#include "aw_posegrid.h"
#include "aw_tryalloc.h"
#include "aw_items.h"
#include "aw_gallery_view.h"	/* R_AliasEntityBones (NPC-FACE-GALLERY-RANKED-73) */
#include "d_local.h"	// FIXME: shouldn't be needed (is needed for patch
                        // right now, but that should move)

#define LIGHT_MIN	5		// lowest light value we'll allow, to avoid the
                            //  need for inner-loop light clamping

mtriangle_t		*ptriangles;
affinetridesc_t	r_affinetridesc;

void *			acolormap;	// FIXME: should go away

trivertx_t		*r_apverts;
/* ACTOR-POSED-VERTS-16BIT-72: a skeletal frame posed on the 16-bit grid (aw_skel16.h AW_SkelPoseVerts16, the method
 * aw_pose16 1, below) is drawn from here instead of r_apverts; NULL for every other frame (R_AliasSetupFrame) */
aw_trivertx16_t	*r_apverts16;
/* DEAD-CREATURES-PRESSED-FLAT-79 (aw_posegrid.h): the grid of the frame drawn now when it has one of its own, its points
 * and its head's fold being on it; NULL when it is on the model's (R_AliasSetupFrame, R_AliasFrameTransform) */
static const aw_posegrid_t	*r_apgrid;
/* NPC-FACE-POINTS-WOBBLE-IN-IDLE-72 (the method aw_rigidhead 1, aw_rigidhead.h): the frame drawn now has its head drawn
 * as one rigid piece. R_AliasSkelFrame sets these (R_AliasRigidUse), R_AliasSetupFrame clears them. r_aprigid: the head
 * bone's matrix of the pose, folded for the grid of r_apverts or r_apverts16 (AW_RigidHeadFold); NULL when every vertex
 * draws from the grid. Then the head bone, the model's stored vertices, the moves of a speaking mouth or a lent face
 * and the rest scale their offsets are converted with; r_rigid_view: aliastransform x r_aprigid (R_AliasDrawPrepared). */
static const float		(*r_aprigid)[4];
static int				r_aprigid_head;
static const byte		*r_aprigid_verts;
static aw_rigid_moves_t	r_aprigid_moves;
static float			r_aprigid_rest = 1.0f;
static float			r_rigid_view[3][4];
static void R_AliasTransformFinalVertRigid (finalvert_t *fv, auxvert_t *av, int i, int *move, stvert_t *pstverts);
static void R_AliasTransformAndProjectRigid (finalvert_t *fv, stvert_t *pstverts);
extern cvar_t			aw_rigidhead;	/* below, with the pose cache */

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
static void R_AliasTransformFinalVert16 (finalvert_t *fv, auxvert_t *av, const aw_trivertx16_t *pverts,
    stvert_t *pstverts);
static void R_AliasTransformAndProjectFinalVerts16 (finalvert_t *fv, stvert_t *pstverts);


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
static int AW_PoseBox (const model_t *model, const aliashdr_t *hdr, int frame, int torso, float box[6]);
static void R_AliasPoseSwitched (void);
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

/* 1 when FRAME is one of the base table's that an appended table plays (aw_skel.h): the model's box was not measured over
 * it. HDR is a model in memory, or NULL. */
static int R_AliasBaseFrame (const aliashdr_t *hdr, int frame)
{
    const aw_skel_table_t *t = hdr && hdr->aw_skel ? (const aw_skel_table_t *)hdr->aw_skel_table : NULL;
    return t && t->more && frame >= t->own_frames;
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
    if(!AW_AliasSphereVisible(currententity->origin,pmodel->radius * R_SpriteEntityScale(currententity)))
    {
        /* DEAD-CREATURES-PRESSED-FLAT-79: the radius is the model's own box's, and a pose of an appended table's base can
         * reach past it: asked again with the reach such a pose may have, for a model already in memory only */
        if(!R_AliasBaseFrame((const aliashdr_t *)pmodel->cache.data,currententity->frame) ||
           !AW_AliasSphereVisible(currententity->origin,pmodel->radius * AW_POSE_REACH * R_SpriteEntityScale(currententity)))
            return false;
    }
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
    if (pahdr->aw_skel)
        R_AliasPoseSwitched ();			/* the box below is never one of a pose kept under another setting */
    {
        float box[6];
        int torso = 0, key = pahdr->aw_skel ? AW_SkelEntityKey (currententity, pmodel, pahdr, currententity->frame,
                                                             currententity->angles[YAW], NULL, NULL, &torso) : 0;
        if (!pahdr->aw_skel || !AW_PoseBox (pmodel, pahdr, key, torso, box))
            for (i=0 ; i<3 ; i++)
            {
                box[i] = (float)pframedesc->bboxmin.v[i], box[3+i] = (float)pframedesc->bboxmax.v[i];
                if (pmodel->radius > 0 && R_AliasBaseFrame (pahdr, currententity->frame))
                {
                    /* DEAD-CREATURES-PRESSED-FLAT-79: not posed yet, and the stored box does not hold it: everything within
                     * its reach, so that a body in view is drawn once and has its own box from then on */
                    float reach = pmodel->radius * AW_POSE_REACH;
                    box[i] = (-reach - pmdl->scale_origin[i]) / pmdl->scale[i];
                    box[3+i] = (reach - pmdl->scale_origin[i]) / pmdl->scale[i];
                }
            }

// x worldspace coordinates
        basepts[0][0] = basepts[1][0] = basepts[2][0] = basepts[3][0] = box[0];
        basepts[4][0] = basepts[5][0] = basepts[6][0] = basepts[7][0] = box[3];

// y worldspace coordinates
        basepts[0][1] = basepts[3][1] = basepts[5][1] = basepts[6][1] = box[1];
        basepts[1][1] = basepts[2][1] = basepts[4][1] = basepts[7][1] = box[4];

// z worldspace coordinates
        basepts[0][2] = basepts[1][2] = basepts[4][2] = basepts[5][2] = box[2];
        basepts[2][2] = basepts[3][2] = basepts[6][2] = basepts[7][2] = box[5];

        if (pahdr->aw_skel && aw_rigidhead.value)
        {
            /* NPC-FACE-POINTS-WOBBLE-IN-IDLE-72 (aw_rigidhead 1): a rigid head's points are not rounded to the grid, so
             * they lie up to half a step outside the box of the rounded frame: one step more on every side. Each
             * corner's side per axis, as set above. A head that lies past the grid itself is in the pose's own box
             * (AW_PoseBox); a speaking mouth, or a pose not drawn before, can still leave the box: what keeps the trivial
             * accept (drawing without clipping) safe is R_AliasPointsOutside, on the points as they are drawn. */
            static const signed char side[8][3] = {
                {-1,-1,-1}, {-1,1,-1}, {-1,1,1}, {-1,-1,1}, {1,1,-1}, {1,-1,-1}, {1,-1,1}, {1,1,1}};
            int k;
            for (i=0 ; i<8 ; i++)
                for (k=0 ; k<3 ; k++)
                    basepts[i][k] += side[i][k];
        }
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
    int			move = 0;		/* the rigid head's cursor in its moves (R_AliasRigidView) */

    pstverts = (stvert_t *)((byte *)paliashdr + paliashdr->stverts);
    r_anumverts = pmdl->numverts;
    fv = pfinalverts;
    av = pauxverts;

    for (i=0 ; i<r_anumverts ; i++, fv++, av++, pstverts++)
    {
        if (r_aprigid)			/* the head as one rigid piece (NPC-FACE-POINTS-WOBBLE-IN-IDLE-72, aw_rigidhead 1) */
            R_AliasTransformFinalVertRigid (fv, av, i, &move, pstverts);
        else if (r_apverts16)	/* a frame posed on the 16-bit grid (ACTOR-POSED-VERTS-16BIT-72) */
            R_AliasTransformFinalVert16 (fv, av, &r_apverts16[i], pstverts);
        else
            R_AliasTransformFinalVert (fv, av, r_apverts++, pstverts);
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
     * skeletal models drawn as the view model); and what a hand holds, a model of one frame (a weapon, a shield, a
     * candle or a lantern, aw_hand_models.c): with the world's five units a long axe head lost the blade that comes
     * nearest to the eye while the hands were whole (HELD-WEAPON-NEAR-CUT-78). The old baked torch arms (8 frames)
     * keep the five: their cut arm ends lie behind it */
    if (currententity == &cl.viewent &&
        (pmdl->numframes == 1 ||
         (pmdl->numframes == 28 &&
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

/* R_AliasTransformFinalVert for a vertex of the 16-bit grid (the transform's columns already scaled for it:
 * R_AliasDrawPrepared) */
static void R_AliasTransformFinalVert16 (finalvert_t *fv, auxvert_t *av, const aw_trivertx16_t *pverts,
    stvert_t *pstverts)
{
    int		temp;
    float	lightcos, *plightnormal;

    av->fv[0] = DotProduct(pverts->v, aliastransform[0]) + aliastransform[0][3];
    av->fv[1] = DotProduct(pverts->v, aliastransform[1]) + aliastransform[1][3];
    av->fv[2] = DotProduct(pverts->v, aliastransform[2]) + aliastransform[2][3];

    fv->v[2] = pstverts->s;
    fv->v[3] = pstverts->t;

    fv->flags = pstverts->onseam;

    plightnormal = r_avertexnormals[pverts->lightnormalindex];
    lightcos = DotProduct (plightnormal, r_plightvec);
    temp = r_ambientlight;

    if (lightcos < 0)
    {
        temp += (int)(r_shadelight * lightcos);
        if (temp < 0)
            temp = 0;
    }

    fv->v[4] = temp;
}

/* R_AliasTransformAndProjectFinalVerts for a frame of the 16-bit grid (r_apverts16), in C on every target */
static void R_AliasTransformAndProjectFinalVerts16 (finalvert_t *fv, stvert_t *pstverts)
{
    int						i, temp;
    float					lightcos, *plightnormal, zi;
    const aw_trivertx16_t	*pverts = r_apverts16;

    for (i=0 ; i<r_anumverts ; i++, fv++, pverts++, pstverts++)
    {
        zi = 1.0 / (DotProduct(pverts->v, aliastransform[2]) + aliastransform[2][3]);
        fv->v[5] = zi;
        fv->v[0] = ((DotProduct(pverts->v, aliastransform[0]) + aliastransform[0][3]) * zi) + aliasxcenter;
        fv->v[1] = ((DotProduct(pverts->v, aliastransform[1]) + aliastransform[1][3]) * zi) + aliasycenter;

        fv->v[2] = pstverts->s;
        fv->v[3] = pstverts->t;
        fv->flags = pstverts->onseam;

        plightnormal = r_avertexnormals[pverts->lightnormalindex];
        lightcos = DotProduct (plightnormal, r_plightvec);
        temp = r_ambientlight;

        if (lightcos < 0)
        {
            temp += (int)(r_shadelight * lightcos);
            if (temp < 0)
                temp = 0;
        }

        fv->v[4] = temp;
    }
}

/* NPC-FACE-POINTS-WOBBLE-IN-IDLE-72 (aw_rigidhead 1): vertex I of the frame drawn now in view space (OUT, before the
 * projection). A vertex on the head bone alone (V: its stored bytes) from its stored rest position through r_rigid_view,
 * with its move when the cursor *MOVE is on it; any other from the frame's grid through aliastransform, as drawn without
 * the method. *MOVE walks r_aprigid_moves (rising vertex order) while I rises from 0. The light normal's index (the
 * same in the grid frame and the rest frame) in *NORMAL. */
static void R_AliasRigidView (int i, const byte *v, int *move, float out[3], int *normal)
{
    const aw_rigid_moves_t	*m = &r_aprigid_moves;
    const short				*o = NULL;
    if (*move < m->n && m->index[*move] == i)
        o = m->off + (long)(*move)++ * m->stride;
    *normal = r_apverts16 ? r_apverts16[i].lightnormalindex : r_apverts[i].lightnormalindex;
    if (AW_RigidHeadVert (v, r_aprigid_head))
    {
        if (o && m->bone)
        {
            /* the talk pack's offset, in the head bone's rest units: in the stored i16 units */
            float off[3], k = m->unit / r_aprigid_rest;
            off[0] = o[0] * k;
            off[1] = o[1] * k;
            off[2] = o[2] * k;
            AW_RigidHeadPoint ((const float (*)[4])r_rigid_view, v, off, out);
            return;
        }
        AW_RigidHeadPoint ((const float (*)[4])r_rigid_view, v, NULL, out);
        if (o)
        {
            /* a lent face's offset, in the byte grid's steps (AW_POSE16_STEPS of them on the 16-bit grid, whose
             * transform columns carry 1/AW_POSE16_STEPS: R_AliasDrawPrepared) */
            float s = m->unit * (r_apverts16 ? (float)AW_POSE16_STEPS : 1.0f), d[3];
            int k;
            d[0] = o[0] * s;
            d[1] = o[1] * s;
            d[2] = o[2] * s;
            for (k=0 ; k<3 ; k++)
                out[k] += DotProduct(d, aliastransform[k]);
        }
        return;
    }
    if (r_apverts16)
    {
        const unsigned short *w = r_apverts16[i].v;
        out[0] = DotProduct(w, aliastransform[0]) + aliastransform[0][3];
        out[1] = DotProduct(w, aliastransform[1]) + aliastransform[1][3];
        out[2] = DotProduct(w, aliastransform[2]) + aliastransform[2][3];
        return;
    }
    {
        const byte *b = r_apverts[i].v;
        out[0] = DotProduct(b, aliastransform[0]) + aliastransform[0][3];
        out[1] = DotProduct(b, aliastransform[1]) + aliastransform[1][3];
        out[2] = DotProduct(b, aliastransform[2]) + aliastransform[2][3];
    }
}

/* R_AliasTransformFinalVert for vertex I under the method aw_rigidhead 1 (the clipped path) */
static void R_AliasTransformFinalVertRigid (finalvert_t *fv, auxvert_t *av, int i, int *move, stvert_t *pstverts)
{
    int		temp, normal;
    float	lightcos, *plightnormal;

    R_AliasRigidView (i, r_aprigid_verts + (long)i * AW_SKEL_VERT_BYTES, move, av->fv, &normal);

    fv->v[2] = pstverts->s;
    fv->v[3] = pstverts->t;

    fv->flags = pstverts->onseam;

    plightnormal = r_avertexnormals[normal];
    lightcos = DotProduct (plightnormal, r_plightvec);
    temp = r_ambientlight;

    if (lightcos < 0)
    {
        temp += (int)(r_shadelight * lightcos);
        if (temp < 0)
            temp = 0;
    }

    fv->v[4] = temp;
}

/* R_AliasTransformAndProjectFinalVerts under the method aw_rigidhead 1 (the unclipped path), in C on every target */
static void R_AliasTransformAndProjectRigid (finalvert_t *fv, stvert_t *pstverts)
{
    int			i, temp, normal, move = 0;
    float		lightcos, *plightnormal, zi, p[3];
    const byte	*v = r_aprigid_verts;

    for (i=0 ; i<r_anumverts ; i++, fv++, pstverts++, v += AW_SKEL_VERT_BYTES)
    {
        R_AliasRigidView (i, v, &move, p, &normal);
        zi = 1.0 / p[2];
        fv->v[5] = zi;
        fv->v[0] = (p[0] * zi) + aliasxcenter;
        fv->v[1] = (p[1] * zi) + aliasycenter;

        fv->v[2] = pstverts->s;
        fv->v[3] = pstverts->t;
        fv->flags = pstverts->onseam;

        plightnormal = r_avertexnormals[normal];
        lightcos = DotProduct (plightnormal, r_plightvec);
        temp = r_ambientlight;

        if (lightcos < 0)
        {
            temp += (int)(r_shadelight * lightcos);
            if (temp < 0)
                temp = 0;
        }

        fv->v[4] = temp;
    }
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


/* The transform's second part, once the frame is known (R_AliasSetupFrame), after R_AliasSetUpTransform */
static void R_AliasFrameTransform (void)
{
    if (r_apgrid)
    {
        /* DEAD-CREATURES-PRESSED-FLAT-79: the frame is on a grid of its own: a place on the model's grid is v x step +
         * origin, so each column takes its step and the last column the three origins (every scaling R_AliasSetUpTransform
         * made is per row: they commute). Before the 16-bit factor and the head's matrix, which are both on this grid. */
        int row, column;
        for (row = 0; row < 3; row++)
            for (column = 0; column < 3; column++)
            {
                aliastransform[row][3] += aliastransform[row][column] * r_apgrid->origin[column];
                aliastransform[row][column] *= r_apgrid->step[column];
            }
    }
    if (r_apverts16)
    {
        /* ACTOR-POSED-VERTS-16BIT-72: a step of the 16-bit grid is 1/AW_POSE16_STEPS of the byte grid's, so the
         * transform's x y z columns take that factor (every scaling R_AliasSetUpTransform made is per row: they
         * commute); the column of the origin is the same */
        int row, column;
        for (row = 0; row < 3; row++)
            for (column = 0; column < 3; column++)
                aliastransform[row][column] *= 1.0f / AW_POSE16_STEPS;
    }
    if (r_aprigid)
        /* NPC-FACE-POINTS-WOBBLE-IN-IDLE-72 (aw_rigidhead 1): the head's one matrix, from its stored rest positions to
         * view space: the transform of the frame's grid (scaled as above) over the head bone's fold for that grid */
        AW_RigidHeadConcat ((const float (*)[4])aliastransform, r_aprigid, r_rigid_view);
}

/* SURFACE-CACHE-CHAIN-BROKEN-79: 1 when one of the N projected points FV lies outside the picture. A model drawn
 * without clipping puts every row of its triangles into the picture and the depth buffer as they fall, with no test: a
 * point below the last row wrote depths into the surface cache behind the buffer, and when they hit a block's header the
 * game ended ("D_SCAlloc"). The box decides which models skip the clipping; this is the test of the points themselves,
 * so that no box, however it was made, can send a point past the picture. Two loads and a few additions a point, no
 * branch. Unsigned: a point thrown out of the integers' range by the projection counts as outside, too. */
static int R_AliasPointsOutside (const finalvert_t *fv, int n)
{
    unsigned	left = (unsigned)r_refdef.aliasvrect.x, right = (unsigned)r_refdef.aliasvrectright;
    unsigned	top = (unsigned)r_refdef.aliasvrect.y, bottom = (unsigned)r_refdef.aliasvrectbottom;
    unsigned	u, v, out = 0;
    for ( ; n>0 ; n--, fv++)
    {
        u = (unsigned)fv->v[0];
        v = (unsigned)fv->v[1];
        out |= (u - left) | (right - u) | (v - top) | (bottom - v);
    }
    return (out & 0x80000000u) != 0;
}
int	aw_alias_accept_undone;		/* models the box let through without clipping and the points did not */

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

    if (r_aprigid)				/* the head as one rigid piece (NPC-FACE-POINTS-WOBBLE-IN-IDLE-72, aw_rigidhead 1) */
        R_AliasTransformAndProjectRigid (fv, pstverts);
    else if (r_apverts16)		/* a frame posed on the 16-bit grid (ACTOR-POSED-VERTS-16BIT-72) */
        R_AliasTransformAndProjectFinalVerts16 (fv, pstverts);
    else
        R_AliasTransformAndProjectFinalVerts (fv, pstverts);

    if (R_AliasPointsOutside (fv, r_anumverts))
    {
        /* its box was wrong: drawn the clipped way, from the same frame */
        static const model_t	*told;
        aw_alias_accept_undone++;
        if (told != currententity->model)
        {
            told = currententity->model;
            Con_DPrintf ("R_AliasDrawModel: %s frame %d has a point outside its box: drawn with clipping\n",
                    told->name, currententity->frame);
        }
        currententity->trivial_accept = 0;
        r_affinetridesc.drawtype = 0;
        R_AliasSetUpTransform (0);
        R_AliasFrameTransform ();
        R_AliasPreparePoints ();
        return;
    }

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
/* With Fast RAM to spare (32 MB and more) AW_POSE_CACHE_LARGE slots (AW_TryMalloc: refused at 16 MB, the 8 above then
 * serve): a resident's idle loops through 8 table frames, so three idle actors in view pose every step with 8 slots
 * and never after their first loop with 32 (SKEL-RUNTIME-COST-52: about 10 ms a pose on the slow-CPU preset). Asked
 * at the first skeletal draw after the pool was given back: at every map change (R_NewMap) and every release before
 * a large block is sized (aw_skel_release.c), so a refusal holds until then only (R_AliasPoseGrant, below, with its
 * console line). */
#define AW_POSE_CACHE_LARGE	32
static aw_posed_t	*aw_posed = aw_posed_kept;
static int			aw_pose_slots = AW_POSE_CACHE, aw_pose_grown;
static unsigned		aw_pose_clock;	/* counts the cache's uses (its own: no renderer state needed) */
/* ACTOR-POSED-VERTS-16BIT-72 (ACTOR-BYTE-GRID-SMALL-PART-FLOOR-72, SKEL-POSE-GRID-THINS-LIMBS-68): the method aw_pose16
 * 1 poses every skeletal frame onto the 16-bit grid (aw_skel16.h AW_SkelPoseVerts16: 257 steps in each step of the byte
 * grid, in the same box), so a part narrower than one byte step (a claw, a finger, a face's features) keeps its width
 * and depth after the posing; 0 poses onto the bytes as before (the default until both are measured in play). The
 * models on disk are the same for both. Its pool holds AW_POSE16_CACHE slots of 24 KB (8 bytes a vertex), or
 * AW_POSE16_CACHE_LESS when that is refused; when both are refused the byte grid serves until the pool is given back
 * (the next map change or release, above), never for good. Changing aw_pose16 gives the pool back and asks again.
 * Every skeletal draw of the renderer goes through one pool: actors, composed heads and bodies, the third-person
 * player's parts and the first-person arms from parts (the inventory preview, aw_head.c, poses its own frame on the
 * grid aw_pose16 names). Not saved: the method is chosen per session (an A/B switch). */
cvar_t	aw_pose16 = {"aw_pose16","0",false,false,0};
#define AW_POSE16_CACHE			32		/* 32 x 24 KB: 384 KB more than the byte grid's 32 slots */
#define AW_POSE16_CACHE_LESS	16		/* 16 x 24 KB: about the byte grid's 32 slots' bytes */
typedef struct {
    const model_t		*model;
    const aliashdr_t	*hdr;
    int					frame;
    int					torso;
    unsigned			used;
    unsigned short		box[6];		/* the posed vertices' box, in the 16-bit grid's steps */
    aw_trivertx16_t		verts[MAXALIASVERTS];
} aw_posed16_t;
static aw_posed16_t	*aw_posed16;		/* NULL: the byte grid serves */
static int			aw_pose16_slots;
static int			aw_pose_method;		/* aw_pose16 when the pool was asked: a change asks again */
/* exec's largest free Fast RAM block, for the grant's line (aw_fastrelease.c AW_FastLargest, set in aw_skel_release.c;
 * NULL in host fixtures) */
unsigned long		(*r_alias_fast_largest)(void);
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
/* the same on a frame posed on the 16-bit grid (aw_talkpack.c AW_TalkApplyOf16) */
int (*R_AliasTalkApply16)(const entity_t *e, const void *hdr, const aw_skel_block_t *block, const float world[][3][4],
                          aw_trivertx16_t *out);

/* NPC-FACE-POINTS-WOBBLE-IN-IDLE-72: the method aw_rigidhead 1 (aw_rigidhead.h) draws a person's head and hair as one
 * rigid piece on the head bone, as the original attaches them: each vertex on the head bone alone from its stored rest
 * position through the head bone's matrix of the pose, never rounded to the grid; the rest of the body from its grid
 * frame (bytes, or the 16-bit grid of aw_pose16 1), as before. It keeps no vertices of its own: per slot of the pool in
 * use, the head bone's matrix folded for the slot's grid (48 bytes) and the head bone (-1: the slot draws from its grid
 * alone: no person's table, or posed before the method was on). Changing aw_rigidhead gives the pool back and asks
 * again (R_AliasPoseGrant), so no slot is drawn under the other method. 1 IS THE DEFAULT since v0.0.72-dev8: the
 * maintainer compared the three methods on a close view of Fargoth's face in the idle animation (session r1, the
 * v0.0.72-dev7 image with gate 17021's engine, 2026-12-07) and accepted only this one; the byte grid and the 16-bit grid
 * of aw_pose16 1 were rejected for the face. 0 draws the whole body from its grid, as before (an off switch, not a fix).
 * Not saved. The default is pinned by tests/test_rigidhead_native.py (RigidHeadSourceTests). */
cvar_t	aw_rigidhead = {"aw_rigidhead","1",false,false,0};
#define AW_RIGID_SLOTS	32
#if AW_POSE_CACHE > AW_RIGID_SLOTS || AW_POSE_CACHE_LARGE > AW_RIGID_SLOTS || AW_POSE16_CACHE > AW_RIGID_SLOTS
#error "aw_rigidhead keeps one head matrix per slot: AW_RIGID_SLOTS must cover every pool"
#endif
static float		aw_posed_head[AW_RIGID_SLOTS][3][4];
static signed char	aw_posed_head_bone[AW_RIGID_SLOTS];
/* SURFACE-CACHE-CHAIN-BROKEN-79: the head's box as it is drawn (min x y z, max x y z), in the byte grid's steps. The head's
 * points are not put on the grid, so the grid's ends do not hold them: in a pose the model's grid does not reach (a body
 * lying with its head past the last step) the frame's own box ends at the grid, and the head lies outside it. */
static float		aw_posed_head_box[AW_RIGID_SLOTS][6];
static int			aw_pose_rigid;		/* aw_rigidhead when the pool was asked: a change asks again */
/* DEAD-CREATURES-PRESSED-FLAT-79 (aw_posegrid.h): each slot's grid. The slot's vertices, its box, its head's matrix and
 * its head's box are all on it; AW_PoseBox gives the box back in the model's steps. Written at every posing. */
static aw_posegrid_t	aw_posed_grid[AW_RIGID_SLOTS];
int	aw_pose_regridded;				/* frames posed on a grid of their own: for a measurement or a dbg line */
/* NOT COVERED: a pose whose mouth speaks or whose face is lent stays on the model's grid (R_AliasPoseOnModelGrid) and is
 * pressed onto its sides when it reaches past them. Counted here, for `dbg speech`: the frames so posed whose points came
 * to lie on the grid's first or last step, which every pressed one does (one that only just touches it counts as well) */
int	aw_pose_talk_edge;
/* the box B of a posed frame lies inside a grid of the steps 0..LAST, on neither end of any axis */
#define AW_POSE_INSIDE(b, last) ((b)[0] && (b)[1] && (b)[2] && (b)[3] < (last) && (b)[4] < (last) && (b)[5] < (last))
/* the moves of a speaking mouth or a lent face for the rigid head at TALK, the level that keyed the pose (aw_talkpack.c
 * AW_TalkRigidOf, set in aw_debug.c; NULL in fixtures): their count, 0 none, -1 when they are not kept now (the frame
 * then draws from its grid, which holds them) */
int (*R_AliasTalkRigid)(const entity_t *e, const void *hdr, const aw_skel_block_t *block, int talk,
                        aw_rigid_moves_t *out);

/* A kept pose is read under the setting it was posed with and no other. The draw gives the pool back when aw_rigidhead or
 * aw_pose16 was changed (R_AliasPoseGrant, below); the cull runs before it (R_AliasCheckBBox), reads a slot's box and adds
 * its margin by the setting of now, so it asks the same first. Without this it took, for one frame after a switch, the box
 * of a pose the draw then made anew, and could call a body inside the picture that was not (DEAD-CREATURES-PRESSED-FLAT-79;
 * the draw's own check, R_AliasPointsOutside, clipped it after all). */
static void R_AliasPoseSwitched (void)
{
    if (aw_pose_grown && ((aw_rigidhead.value != 0) != aw_pose_rigid || (aw_pose16.value != 0) != aw_pose_method))
        R_AliasPoseCacheRelease ();
}

/* The pool for the method aw_pose16 asks now, when none is held for it (above): 16-bit, AW_POSE16_CACHE then
 * AW_POSE16_CACHE_LESS slots; else, or when both are refused, the byte grid's AW_POSE_CACHE_LARGE (refused: the
 * AW_POSE_CACHE kept). One console line each time: the slots granted, the grid, the bytes and the largest free Fast
 * RAM block before the ask. Printed without a screen update: it runs inside a draw. */
static void R_AliasPoseGrant (void)
{
    int				want = aw_pose16.value != 0, rigid = aw_rigidhead.value != 0;
    unsigned long	largest;
    if (aw_pose_grown && rigid != aw_pose_rigid)
        R_AliasPoseCacheRelease ();		/* the rigid head switched: no slot is drawn under the other method */
    aw_pose_rigid = rigid;
    if (aw_pose_grown && want == aw_pose_method)
        return;
    if (aw_pose_grown)
        R_AliasPoseCacheRelease ();		/* the method changed: the old pool goes before the new one is asked */
    aw_pose_grown = 1;
    aw_pose_method = want;
    memset (aw_posed_head_bone, -1, sizeof(aw_posed_head_bone));
    if (rigid)
        Con_SafePrintf ("Posed frames: a person's head and hair drawn as one rigid piece on the head bone "
                        "(aw_rigidhead 1), %lu bytes of head matrices\n", (unsigned long)sizeof(aw_posed_head));
    largest = r_alias_fast_largest ? r_alias_fast_largest () : 0;
    if (want)
    {
        aw_pose16_slots = AW_POSE16_CACHE;
        aw_posed16 = (aw_posed16_t *)AW_TryMalloc (AW_POSE16_CACHE * sizeof(aw_posed16_t));
        if (!aw_posed16)
        {
            aw_pose16_slots = AW_POSE16_CACHE_LESS;
            aw_posed16 = (aw_posed16_t *)AW_TryMalloc (AW_POSE16_CACHE_LESS * sizeof(aw_posed16_t));
        }
        if (aw_posed16)
        {
            memset (aw_posed16, 0, aw_pose16_slots * sizeof(aw_posed16_t));
            Con_SafePrintf ("Posed frames: %d slots on the 16-bit grid (aw_pose16 1), %lu KiB; largest Fast RAM block "
                            "%lu KiB before\n", aw_pose16_slots,
                            (unsigned long)(aw_pose16_slots * sizeof(aw_posed16_t)) / 1024, largest / 1024);
            return;
        }
        aw_pose16_slots = 0;
    }
    {
        aw_posed_t *more = (aw_posed_t *)AW_TryMalloc (AW_POSE_CACHE_LARGE * sizeof(aw_posed_t));
        if (more)
        {
            memset (more, 0, AW_POSE_CACHE_LARGE * sizeof(aw_posed_t));
            aw_posed = more;
            aw_pose_slots = AW_POSE_CACHE_LARGE;
        }
    }
    Con_SafePrintf ("Posed frames: %s%d slots on the byte grid (aw_pose16 %d), %lu KiB; largest Fast RAM block %lu KiB "
                    "before\n", want ? "16-bit grid refused (0 slots) until the next map change or release: " : "",
                    aw_pose_slots, want, (unsigned long)(aw_pose_slots * sizeof(aw_posed_t)) / 1024, largest / 1024);
}

/* The bones of a pose into WORLD, for either grid. The bones of the last pose are kept: the assembled player body's
 * parts (aw_player_parts.h) are several models on one table at one frame, so the bones are posed once for all of
 * them, only the vertices per part. */
static void R_AliasSkelBones (const aw_skel_table_t *table, int frame, int bones_key, int roots[AW_SKEL_LAYERS],
                              float layers[AW_SKEL_LAYERS], float world[][3][4])
{
    double t0;					/* the posing's two halves timed for dbg rcount (its "kp" field) */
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
}

/* NPC-FACE-POINTS-WOBBLE-IN-IDLE-72 (aw_rigidhead 1): slot S of the pool in use was just posed with WORLD: it keeps the
 * head bone's matrix folded for the pool's grid (STEPS: 1 bytes, AW_POSE16_STEPS the 16-bit grid) when the method is on
 * and the table is a person's (AW_RigidHeadBone); else it draws from its grid alone */
static void R_AliasRigidKeep (int s, const aw_skel_table_t *table, const aw_skel_block_t *block,
                              const float world[][3][4], float steps)
{
    int head = aw_rigidhead.value ? AW_RigidHeadBone (table->parent, table->bones) : -1;
    aw_posed_head_bone[s] = (signed char)head;
    if (head >= 0)
    {
        const byte	*v = (const byte *)block->data;
        float		p[3], *box = aw_posed_head_box[s];
        int			i, k;
        AW_RigidHeadFold (world[head], block->rest_scale, block->pose_origin, block->pose_step, steps, aw_posed_head[s]);
        for (k=0 ; k<3 ; k++)
            box[k] = 255, box[3+k] = 0;
        for (i=0 ; i<pmdl->numverts ; i++, v += AW_SKEL_VERT_BYTES)
        {
            if (!AW_RigidHeadVert (v, head))
                continue;
            AW_RigidHeadPoint ((const float (*)[4])aw_posed_head[s], v, NULL, p);
            for (k=0 ; k<3 ; k++)
            {
                float w = p[k] / steps;
                if (w < box[k])
                    box[k] = w;
                if (w > box[3+k])
                    box[3+k] = w;
            }
        }
    }
}

/* DEAD-CREATURES-PRESSED-FLAT-79: 1 when a pose of the model's own table stays on the model's grid without being asked: no
 * layer is played on it (ROOTS, R_AliasSkelBones), or its mouth speaks or its face is lent (TALK: those moves are counted
 * in the model's own steps, aw_talkpack.c) */
static int R_AliasPoseOnModelGrid (int talk, const int roots[AW_SKEL_LAYERS])
{
    return talk || (roots[0] < 0 && roots[1] < 0 && roots[2] < 0);
}

/* DEAD-CREATURES-PRESSED-FLAT-79: slot S is about to be posed with WORLD: it gets a grid of its own when the model's does
 * not hold the pose, and BLOCK (the caller's copy) is set to it; 1 then. A rigid head is drawn from no grid, so a head
 * alone past the model's grid changes nothing (R_AliasRigidKeep has the head by the same rule). EDGE as in aw_posegrid.h */
static int R_AliasPoseGrid (int s, const aw_skel_table_t *table, aw_skel_block_t *block, const float world[][3][4],
                            float edge)
{
    int head = aw_rigidhead.value ? AW_RigidHeadBone (table->parent, table->bones) : -1;
    if (!AW_PoseGridOf (block, pmdl->numverts, world, head, edge, &aw_posed_grid[s]))
        return 0;
    aw_pose_regridded++;
    return 1;
}

/* slot S's box BOX (the byte grid's steps) made to hold its head as it is drawn */
static void R_AliasBoxHead (int s, float box[6])
{
    int k;
    /* by what the slot was posed with, not by the setting now: until the next draw gives the frames back, a slot posed
     * with a rigid head holds that head past its grid (R_AliasPoseGrid leaves it out) */
    if (aw_posed_head_bone[s] < 0)
        return;
    for (k=0 ; k<3 ; k++)
    {
        if (aw_posed_head_box[s][k] < box[k])
            box[k] = aw_posed_head_box[s][k];
        if (aw_posed_head_box[s][3+k] > box[3+k])
            box[3+k] = aw_posed_head_box[s][3+k];
    }
}

/* slot S's box BOX from the slot's grid into the model's steps (DEAD-CREATURES-PRESSED-FLAT-79) */
static void R_AliasBoxGrid (int s, float box[6])
{
    const aw_posegrid_t *g = &aw_posed_grid[s];
    int k;
    if (!g->own)
        return;
    for (k=0 ; k<3 ; k++)
    {
        box[k] = box[k] * g->step[k] + g->origin[k];
        box[3+k] = box[3+k] * g->step[k] + g->origin[k];
    }
}

/* The frame drawn now is slot S's: its head is drawn rigid when the slot keeps a head matrix. A speaking mouth or a lent
 * face (TALK, the pose's talk level, not 0) brings its moves (R_AliasTalkRigid); when they cannot be had now the frame
 * draws from its grid, which holds them. */
static void R_AliasRigidUse (int s, int talk)
{
    aw_skel_block_t	block;
    int				i;
    r_aprigid = NULL;
    r_aprigid_moves.n = 0;
    if (!aw_rigidhead.value || aw_posed_head_bone[s] < 0)
        return;
    if (talk)
    {
        if (!R_AliasTalkRigid || !AW_SkelBlockHead ((byte *)paliashdr + paliashdr->aw_skel,
                                                    AW_SKEL_BLOCK_HEAD + (long)pmdl->numverts * AW_SKEL_VERT_BYTES,
                                                    pmdl->numverts, &block) ||
            R_AliasTalkRigid (currententity, paliashdr, &block, talk, &r_aprigid_moves) < 0)
        {
            r_aprigid_moves.n = 0;
            return;
        }
        for (i=1 ; i<r_aprigid_moves.n ; i++)
            if (r_aprigid_moves.index[i] <= r_aprigid_moves.index[i-1])
            {
                r_aprigid_moves.n = 0;		/* not in rising order: the draw's cursor could not walk them */
                return;
            }
        r_aprigid_rest = block.rest_scale;
    }
    r_aprigid_head = aw_posed_head_bone[s];
    r_aprigid_verts = (const byte *)paliashdr + paliashdr->aw_skel + AW_SKEL_BLOCK_HEAD;
    r_aprigid = (const float (*)[4])aw_posed_head[s];
}

/* R_AliasSkelFrame on the 16-bit pool (aw_pose16 1): the same key, slots and counters; the frame in r_apverts16 */
static int R_AliasSkelFrame16 (const aw_skel_table_t *table, int frame, int key, int bones_key, int talk, int torso,
                               int roots[AW_SKEL_LAYERS], float layers[AW_SKEL_LAYERS], float world[][3][4])
{
    aw_skel_block_t		block;
    trivertx_t			*rest;
    aw_posed16_t		*slot = &aw_posed16[0];
    int					i, k, v, s, asked;
    double				t0;
    for (i=0 ; i<aw_pose16_slots ; i++)
    {
        aw_posed16_t *p = &aw_posed16[i];
        if (p->used && p->model == currententity->model && p->hdr == paliashdr && p->frame == key && p->torso == torso)
        {
            p->used = ++aw_pose_clock ? aw_pose_clock : ++aw_pose_clock;
            aw_pose_hits++;
            r_apverts16 = p->verts;
            r_apgrid = aw_posed_grid[i].own ? &aw_posed_grid[i] : NULL;
            if (aw_rigidhead.value)
                R_AliasRigidUse (i, talk);
            return 1;
        }
        if (p->used < slot->used)
            slot = p;					/* the empty or least recently drawn one */
    }
    if (!AW_SkelBlockHead ((byte *)paliashdr + paliashdr->aw_skel,
                           AW_SKEL_BLOCK_HEAD + (long)pmdl->numverts * AW_SKEL_VERT_BYTES, pmdl->numverts, &block))
        return 0;
    rest = (trivertx_t *)((byte *)paliashdr + paliashdr->frames[0].frame);
    R_AliasSkelBones (table, frame, bones_key, roots, layers, world);
    s = (int)(slot - aw_posed16);
    AW_RT_BEGIN(t0);
    aw_posed_grid[s].own = 0;
    asked = R_AliasPoseOnModelGrid (talk, roots);	/* as R_AliasSkelFrame below */
    if (!talk && R_AliasBaseFrame (paliashdr, frame))
        asked = 1, R_AliasPoseGrid (s, table, &block, (const float (*)[3][4])world, .5f / AW_POSE16_STEPS);
    for (;;)
    {
        AW_SkelPoseVerts16 (block.data, &rest[0].lightnormalindex, sizeof(trivertx_t), pmdl->numverts, block.rest_scale,
                            (const float (*)[3][4])world, block.pose_origin, block.pose_step, slot->verts);
        if (talk && R_AliasTalkApply16)
            R_AliasTalkApply16 (currententity, paliashdr, &block, (const float (*)[3][4])world, slot->verts);
        for (k=0 ; k<3 ; k++)
            slot->box[k] = AW_POSE16_MAX, slot->box[3+k] = 0;
        for (v=0 ; v<pmdl->numverts ; v++)
            for (k=0 ; k<3 ; k++)
            {
                unsigned short w = slot->verts[v].v[k];
                if (w < slot->box[k])
                    slot->box[k] = w;
                if (w > slot->box[3+k])
                    slot->box[3+k] = w;
            }
        if (talk && !AW_POSE_INSIDE (slot->box, AW_POSE16_MAX))
            aw_pose_talk_edge++;
        if (asked || AW_POSE_INSIDE (slot->box, AW_POSE16_MAX))
            break;
        asked = 1;
        if (!R_AliasPoseGrid (s, table, &block, (const float (*)[3][4])world, .5f / AW_POSE16_STEPS))
            break;
    }
    if (aw_rigidhead.value)
        R_AliasRigidKeep (s, table, &block, (const float (*)[3][4])world, (float)AW_POSE16_STEPS);
    AW_RT_END(RT_SKELVERTS, t0);
    slot->model = currententity->model;
    slot->hdr = paliashdr;
    slot->frame = key;
    slot->torso = torso;
    slot->used = ++aw_pose_clock ? aw_pose_clock : ++aw_pose_clock;
    aw_pose_misses++;
    r_apverts16 = slot->verts;
    r_apgrid = aw_posed_grid[s].own ? &aw_posed_grid[s] : NULL;
    if (aw_rigidhead.value)
        R_AliasRigidUse (s, talk);
    return 1;
}

/* NPC-FACE-GALLERY-RANKED-73 (aw_gallery_view.h; the NPC gallery's views, aw_gallery.c): the bones of entity E's
 * skeletal frame as R_AliasSkelFrame poses them for its draw (its frame, its yaw and its layers: AW_SkelEntityKey), into
 * WORLD; the draw's pose cache and its posed frames are left as they are. 0 when E's model is not drawn skeletal. */
int R_AliasEntityBones (const entity_t *e, float world[][3][4])
{
    aliashdr_t				*hdr;
    const mdl_t				*m;
    const aw_skel_table_t	*table;
    int						roots[AW_SKEL_LAYERS] = {-1, -1, -1};
    float					layers[AW_SKEL_LAYERS] = {0, 0, 0};
    if (!e || !e->model || e->model->type != mod_alias || !(hdr = (aliashdr_t *)Mod_Extradata (e->model)) || !hdr->aw_skel)
        return 0;
    m = (const mdl_t *)((byte *)hdr + hdr->model);
    table = (const aw_skel_table_t *)hdr->aw_skel_table;
    if (!table || m->numverts > MAXALIASVERTS || hdr->frames[0].type != ALIAS_SINGLE)
        return 0;
    AW_SkelEntityKey (e, e->model, hdr, e->frame, e->angles[YAW], layers, roots, NULL);
    AW_SkelPoseLayers (table, (float)e->frame, AW_SKEL_LAYERS, layers, roots, world);
    return 1;
}

static int R_AliasSkelFrame (void)
{
    static float		world[AW_SKEL_MAX_BONES][3][4];
    aw_skel_block_t		block;
    const aw_skel_table_t	*table = (const aw_skel_table_t *)paliashdr->aw_skel_table;
    trivertx_t			*rest;
    aw_posed_t			*slot;
    int					i, frame = currententity->frame, key, bones_key, talk, torso, roots[AW_SKEL_LAYERS] = {-1, -1, -1};
    int					s, asked;
    float				layers[AW_SKEL_LAYERS] = {0, 0, 0};
    if (!table || pmdl->numverts > MAXALIASVERTS || paliashdr->frames[0].type != ALIAS_SINGLE)
        return 0;
    key = bones_key = AW_SkelEntityKey (currententity, currententity->model, paliashdr, frame, currententity->angles[YAW],
                                        layers, roots, &torso);
    talk = R_AliasTalkLevel ? R_AliasTalkLevel (currententity) : 0;
    if (talk)
        key = key >= 0 ? key + talk * AW_TALK_KEY : key - talk * AW_TALK_KEY;
    R_AliasPoseGrant ();
    if (aw_posed16)
        return R_AliasSkelFrame16 (table, frame, key, bones_key, talk, torso, roots, layers, world);
    slot = &aw_posed[0];
    for (i=0 ; i<aw_pose_slots ; i++)
    {
        aw_posed_t *p = &aw_posed[i];
        if (p->used && p->model == currententity->model && p->hdr == paliashdr && p->frame == key && p->torso == torso)
        {
            p->used = ++aw_pose_clock ? aw_pose_clock : ++aw_pose_clock;
            aw_pose_hits++;
            r_apverts = p->verts;
            r_apgrid = aw_posed_grid[i].own ? &aw_posed_grid[i] : NULL;
            if (aw_rigidhead.value)
                R_AliasRigidUse (i, talk);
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
        double t0;				/* the vertices' half of the posing, timed for dbg rcount (its "kp" field) */
        R_AliasSkelBones (table, frame, bones_key, roots, layers, world);
        s = (int)(slot - aw_posed);
        AW_RT_BEGIN(t0);
        /* DEAD-CREATURES-PRESSED-FLAT-79: a pose the model's grid does not hold is posed on a grid of its own
         * (aw_posegrid.h). Which poses are measured for it: a frame of an appended table's base, before it is posed (the
         * model's box was not made over it); another frame with a layer on its arms or torso only when its rounded box
         * touches the grid's first or last step, as every pressed pose's does; a frame of the model's own table alone
         * never (the builder made the grid over it). So a pose inside the grid keeps its bytes, and a body that stands
         * and fights with its own frames costs nothing more. */
        aw_posed_grid[s].own = 0;
        asked = R_AliasPoseOnModelGrid (talk, roots);
        if (!talk && R_AliasBaseFrame (paliashdr, frame))
            asked = 1, R_AliasPoseGrid (s, table, &block, (const float (*)[3][4])world, .5f);
        for (;;)
        {
            int k, v;
            AW_SkelPoseVerts (block.data, &rest[0].lightnormalindex, sizeof(trivertx_t), pmdl->numverts, block.rest_scale,
                              (const float (*)[3][4])world, block.pose_origin, block.pose_step, (unsigned char *)slot->verts);
            if (talk && R_AliasTalkApply)
                R_AliasTalkApply (currententity, paliashdr, &block, (const float (*)[3][4])world, (unsigned char *)slot->verts);
            /* the pose's own box, for the cull of its next draws (AW_PoseBox) */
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
            if (talk && !AW_POSE_INSIDE (slot->box, 255))
                aw_pose_talk_edge++;
            if (asked || AW_POSE_INSIDE (slot->box, 255))
                break;
            asked = 1;
            if (!R_AliasPoseGrid (s, table, &block, (const float (*)[3][4])world, .5f))
                break;
        }
        if (aw_rigidhead.value)
            R_AliasRigidKeep (s, table, &block, (const float (*)[3][4])world, 1.0f);
        AW_RT_END(RT_SKELVERTS, t0);
    }
    slot->model = currententity->model;
    slot->hdr = paliashdr;
    slot->frame = key;
    slot->torso = torso;
    slot->used = ++aw_pose_clock ? aw_pose_clock : ++aw_pose_clock;
    aw_pose_misses++;
    r_apverts = slot->verts;
    r_apgrid = aw_posed_grid[s].own ? &aw_posed_grid[s] : NULL;
    if (aw_rigidhead.value)
        R_AliasRigidUse (s, talk);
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
    if (aw_posed16)				/* the 16-bit pool (aw_pose16 1) */
    {
        free (aw_posed16);
        given += aw_pose16_slots * sizeof(aw_posed16_t);
        aw_posed16 = NULL;
        aw_pose16_slots = 0;
    }
    aw_pose_grown = 0;			/* asked again at the next skeletal draw, when memory allows */
    memset (aw_posed_head_bone, -1, sizeof(aw_posed_head_bone));	/* the rigid head's matrices go with their slots */
    posed_table = NULL;			/* the bones posed last belong to a table being given back */
    memset (aw_posed_kept, 0, sizeof(aw_posed_kept));	/* their models are flushed: no slot may match a new one */
    return given;
}

/* the animation table store's slot T about to hold another table (aw_skel_release.c AW_SkelRebound, v0.0.76; NULL every
 * slot): the bones posed last on it are not the new table's (the posed vertices are kept by model and header) */
void R_AliasPoseTableForget (const void *t);
void R_AliasPoseTableForget (const void *t)
{
    if (!t || (const void *)posed_table == t)
        posed_table = NULL;
}

static int AW_PoseBox (const model_t *model, const aliashdr_t *hdr, int frame, int torso, float box[6])
{
    int i, k;
    if (aw_posed16)
    {
        /* a 16-bit pose's box in the byte grid's steps, never smaller than the pose: its low corner rounded down, its
         * high corner up (65535 is 255 steps) */
        for (i=0 ; i<aw_pose16_slots ; i++)
            if (aw_posed16[i].used && aw_posed16[i].model == model && aw_posed16[i].hdr == hdr &&
                aw_posed16[i].frame == frame && aw_posed16[i].torso == torso)
            {
                for (k=0 ; k<3 ; k++)
                {
                    box[k] = (float)(aw_posed16[i].box[k] / AW_POSE16_STEPS);
                    box[3+k] = (float)((aw_posed16[i].box[3+k] + AW_POSE16_STEPS - 1) / AW_POSE16_STEPS);
                }
                R_AliasBoxHead (i, box);
                R_AliasBoxGrid (i, box);
                return 1;
            }
        return 0;
    }
    for (i=0 ; i<aw_pose_slots ; i++)
        if (aw_posed[i].used && aw_posed[i].model == model && aw_posed[i].hdr == hdr && aw_posed[i].frame == frame &&
            aw_posed[i].torso == torso)
        {
            for (k=0 ; k<6 ; k++)
                box[k] = (float)aw_posed[i].box[k];
            R_AliasBoxHead (i, box);
            R_AliasBoxGrid (i, box);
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
    float		box[6];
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
    for (k=0 ; k<3 ; k++)
        box[k] = (float)hdr->frames[f].bboxmin.v[k], box[3+k] = (float)hdr->frames[f].bboxmax.v[k];
    if (hdr->aw_skel)
    {
        int torso = 0, key = AW_SkelEntityKey (e, e->model, hdr, e->frame, e->angles[YAW], NULL, NULL, &torso);
        AW_PoseBox (e->model, hdr, key, torso, box);		/* not posed yet: the stored frame's stays */
    }
    for (k=0 ; k<3 ; k++)
    {
        s = R_AliasAxisScale (e, k);
        lo[k] = (box[k] * mdl->scale[k] + mdl->scale_origin[k]) * s;
        hi[k] = (box[3+k] * mdl->scale[k] + mdl->scale_origin[k]) * s;
    }
    return 1;
}

void R_AliasSetupFrame (void)
{
    int				frame;
    int				i, numframes;
    maliasgroup_t	*paliasgroup;
    float			*pintervals, fullinterval, targettime, time;

    r_apverts16 = NULL;			/* set by R_AliasSkelFrame16 only */
    r_aprigid = NULL;			/* set by R_AliasRigidUse only (aw_rigidhead 1) */
    r_apgrid = NULL;			/* set by R_AliasSkelFrame and R_AliasSkelFrame16 only (aw_posegrid.h) */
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
    R_AliasFrameTransform ();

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
