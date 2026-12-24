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
// r_sprite.c

#include "quakedef.h"
#include "r_local.h"

static int				clip_current;
static vec5_t			clip_verts[2][MAXWORKINGVERTS];
static int				sprite_width, sprite_height;

spritedesc_t			r_spritedesc;


/*
================
R_RotateSprite
================
*/
void R_RotateSprite (float beamlength)
{
	vec3_t	vec;

	if (beamlength == 0.0)
		return;

	VectorScale (r_spritedesc.vpn, -beamlength, vec);
	VectorAdd (r_entorigin, vec, r_entorigin);
	VectorSubtract (modelorg, vec, modelorg);
}


/*
=============
R_ClipSpriteFace

Clips the winding at clip_verts[clip_current] and changes clip_current
Throws out the back side
==============
*/
int R_ClipSpriteFace (int nump, clipplane_t *pclipplane)
{
	int		i, outcount;
	float	dists[MAXWORKINGVERTS+1];
	float	frac, clipdist, *pclipnormal;
	float	*in, *instep, *outstep, *vert2;

	clipdist = pclipplane->dist;
	pclipnormal = pclipplane->normal;

// calc dists
	if (clip_current)
	{
		in = clip_verts[1][0];
		outstep = clip_verts[0][0];
		clip_current = 0;
	}
	else
	{
		in = clip_verts[0][0];
		outstep = clip_verts[1][0];
		clip_current = 1;
	}

	instep = in;
	for (i=0 ; i<nump ; i++, instep += sizeof (vec5_t) / sizeof (float))
	{
		dists[i] = DotProduct (instep, pclipnormal) - clipdist;
	}

// handle wraparound case
	dists[nump] = dists[0];
	Q_memcpy (instep, in, sizeof (vec5_t));


// clip the winding
	instep = in;
	outcount = 0;

	for (i=0 ; i<nump ; i++, instep += sizeof (vec5_t) / sizeof (float))
	{
		if (dists[i] >= 0)
		{
			Q_memcpy (outstep, instep, sizeof (vec5_t));
			outstep += sizeof (vec5_t) / sizeof (float);
			outcount++;
		}

		if (dists[i] == 0 || dists[i+1] == 0)
			continue;

		if ( (dists[i] > 0) == (dists[i+1] > 0) )
			continue;

	// split it into a new vertex
		frac = dists[i] / (dists[i] - dists[i+1]);

		vert2 = instep + sizeof (vec5_t) / sizeof (float);

		outstep[0] = instep[0] + frac*(vert2[0] - instep[0]);
		outstep[1] = instep[1] + frac*(vert2[1] - instep[1]);
		outstep[2] = instep[2] + frac*(vert2[2] - instep[2]);
		outstep[3] = instep[3] + frac*(vert2[3] - instep[3]);
		outstep[4] = instep[4] + frac*(vert2[4] - instep[4]);

		outstep += sizeof (vec5_t) / sizeof (float);
		outcount++;
	}

	return outcount;
}


/*
================
R_SetupAndDrawSprite
================
*/
float R_SpriteEntityScale(const entity_t *ent)
{
    /* Existing dynamic and legacy entities are zero-initialized. */
    float s = ent && ent->model && (ent->model->type == mod_sprite ||
           (ent->model->type == mod_alias && (ent->effects & AW_EF_ALIAS_SCALE))) &&
           ent->aw_sprite_scale > 0 ? ent->aw_sprite_scale : 1;
    /* a height scale of its own (the assembled player body): the larger of the two, so a cull or a box on this one
     * number still holds the whole model */
    if (ent && ent->model && ent->model->type == mod_alias && (ent->effects & AW_EF_ALIAS_SCALE) &&
        ent->aw_alias_zscale > s)
        s = ent->aw_alias_zscale;
    return s;
}

float R_AliasAxisScale(const entity_t *ent, int axis)
{
    float s = ent && ent->model && ent->model->type == mod_alias && (ent->effects & AW_EF_ALIAS_SCALE) &&
              ent->aw_sprite_scale > 0 ? ent->aw_sprite_scale : 1;
    if (axis == 2 && ent && ent->model && ent->model->type == mod_alias && (ent->effects & AW_EF_ALIAS_SCALE) &&
        ent->aw_alias_zscale > 0)
        s = ent->aw_alias_zscale;
    return s;
}

int aw_flora_push_mode = AW_FLORA_PUSH_MARKED;

float R_SpriteDepthScale(const entity_t *ent, float dist, float width)
{
    float push;
    if (!ent || !ent->aw_flora || !(dist > 0) || !(width > 0))
        return 1;
    /* BC-TREE-FLOATING-60: the push for every card hid the lower trunk behind the ground of a slope behind it; only
     * the cards the builder marked (their base in a wall's box) keep it */
    if (aw_flora_push_mode == AW_FLORA_PUSH_NONE ||
        (aw_flora_push_mode != AW_FLORA_PUSH_EVERY && ent->aw_flora != 2))
        return 1;
    push = width * AW_FLORA_DEPTH_PUSH_FRAC;
    return isfinite(push) ? dist / (dist + push) : 1;
}

void R_SetupAndDrawSprite ()
{
	int			i, nump;
	float		dot, scale, *pv;
    float sprite_scale = R_SpriteEntityScale(currententity);
	vec5_t		*pverts;
	vec3_t		left, up, right, down, transformed, local;
	emitpoint_t	outverts[MAXWORKINGVERTS+1], *pout;

	dot = DotProduct (r_spritedesc.vpn, modelorg);

// backface cull
	if (dot >= 0)
		return;

// build the sprite poster in worldspace
	VectorScale (r_spritedesc.vright, r_spritedesc.pspriteframe->right * sprite_scale, right);
	VectorScale (r_spritedesc.vup, r_spritedesc.pspriteframe->up * sprite_scale, up);
	VectorScale (r_spritedesc.vright, r_spritedesc.pspriteframe->left * sprite_scale, left);
	VectorScale (r_spritedesc.vup, r_spritedesc.pspriteframe->down * sprite_scale, down);

	pverts = clip_verts[0];

	pverts[0][0] = r_entorigin[0] + up[0] + left[0];
	pverts[0][1] = r_entorigin[1] + up[1] + left[1];
	pverts[0][2] = r_entorigin[2] + up[2] + left[2];
	pverts[0][3] = 0;
	pverts[0][4] = 0;

	pverts[1][0] = r_entorigin[0] + up[0] + right[0];
	pverts[1][1] = r_entorigin[1] + up[1] + right[1];
	pverts[1][2] = r_entorigin[2] + up[2] + right[2];
	pverts[1][3] = sprite_width;
	pverts[1][4] = 0;

	pverts[2][0] = r_entorigin[0] + down[0] + right[0];
	pverts[2][1] = r_entorigin[1] + down[1] + right[1];
	pverts[2][2] = r_entorigin[2] + down[2] + right[2];
	pverts[2][3] = sprite_width;
	pverts[2][4] = sprite_height;

	pverts[3][0] = r_entorigin[0] + down[0] + left[0];
	pverts[3][1] = r_entorigin[1] + down[1] + left[1];
	pverts[3][2] = r_entorigin[2] + down[2] + left[2];
	pverts[3][3] = 0;
	pverts[3][4] = sprite_height;

// clip to the frustum in worldspace
	nump = 4;
	clip_current = 0;

	for (i=0 ; i<4 ; i++)
	{
		nump = R_ClipSpriteFace (nump, &view_clipplanes[i]);
		if (nump < 3)
			return;
		if (nump >= MAXWORKINGVERTS)
			Sys_Error("R_SetupAndDrawSprite: too many points");
	}

// transform vertices into viewspace and project
	pv = &clip_verts[clip_current][0][0];
	r_spritedesc.nearzi = -999999;

	for (i=0 ; i<nump ; i++)
	{
		VectorSubtract (pv, r_origin, local);
		TransformVector (local, transformed);

		if (transformed[2] < NEAR_CLIP)
			transformed[2] = NEAR_CLIP;

		pout = &outverts[i];
		pout->zi = 1.0 / transformed[2];
		if (pout->zi > r_spritedesc.nearzi)
			r_spritedesc.nearzi = pout->zi;

		pout->s = pv[3];
		pout->t = pv[4];

		scale = xscale * pout->zi;
		pout->u = (xcenter + scale * transformed[0]);

		scale = yscale * pout->zi;
		pout->v = (ycenter - scale * transformed[1]);

		pv += sizeof (vec5_t) / sizeof (*pv);
	}

// draw it
	r_spritedesc.nump = nump;
	r_spritedesc.pverts = outverts;
	D_DrawSprite ();
}


/*
================
R_GetSpriteframe
================
*/
mspriteframe_t *R_GetSpriteframe (msprite_t *psprite)
{
	mspritegroup_t	*pspritegroup;
	mspriteframe_t	*pspriteframe;
	int				i, numframes, frame;
	float			*pintervals, fullinterval, targettime, time;

	frame = currententity->frame;

	if ((frame >= psprite->numframes) || (frame < 0))
	{
		Con_Printf ("R_DrawSprite: no such frame %d\n", frame);
		frame = 0;
	}

	if (psprite->frames[frame].type == SPR_SINGLE)
	{
		pspriteframe = psprite->frames[frame].frameptr;
	}
	else
	{
		pspritegroup = (mspritegroup_t *)psprite->frames[frame].frameptr;
		pintervals = pspritegroup->intervals;
		numframes = pspritegroup->numframes;
		fullinterval = pintervals[numframes-1];

		time = cl.time + currententity->syncbase;

	// when loading in Mod_LoadSpriteGroup, we guaranteed all interval values
	// are positive, so we don't have to worry about division by 0
		targettime = time - ((int)(time / fullinterval)) * fullinterval;

		for (i=0 ; i<(numframes-1) ; i++)
		{
			if (pintervals[i] > targettime)
				break;
		}

		pspriteframe = pspritegroup->frames[i];
	}

	return pspriteframe;
}


/* SPRITE-BAD-TYPE-THREADED-56: an entity reached the renderer with a sprite model whose data is not a sprite (the
 * type read 1073750932 = 0x40002094, an address: the model's memory was freed or reused while the entity still
 * pointed at it). Seen twice (Amiberry on a Pi 4; FS-UAE after 28 teleports of a settlement sweep), never at will.
 * Until its cause is found the entity is left out of this frame instead of ending the game, and the console names
 * it once per model pointer: the entity (a CHIM streamed static says which through aw_sprite_describe, bound to
 * ChimStatics_Describe in aw_debug.c; else its address), its model's name and the bad fields. */
const char *(*aw_sprite_describe)(const entity_t *ent, char *out, int size);
static void *bad_sprite_models[8];
static int bad_sprite_reports;
unsigned long aw_bad_sprite_skips;

static int R_SpriteValid (const msprite_t *psprite)
{
	return psprite && psprite->type >= SPR_VP_PARALLEL_UPRIGHT && psprite->type <= SPR_VP_PARALLEL_ORIENTED &&
		psprite->numframes >= 1 && psprite->numframes <= 1000;	/* the game's sprites have a few frames */
}

static void R_BadSprite (const entity_t *ent, const msprite_t *psprite)
{
	char where[96], name[40];
	int i, n;
	aw_bad_sprite_skips++;
	for (i=0 ; i<bad_sprite_reports ; i++)
		if (bad_sprite_models[i] == (void *)ent->model)
			return;
	if (bad_sprite_reports >= (int)(sizeof(bad_sprite_models)/sizeof(bad_sprite_models[0])))
		return;
	bad_sprite_models[bad_sprite_reports++] = (void *)ent->model;
	/* a CHIM streamed static names itself; any other entity by its address (the dbg entity tools map it) */
	if (!aw_sprite_describe || !aw_sprite_describe (ent, where, sizeof(where)))
		sprintf (where, "entity %p", (const void *)ent);
	for (n=0 ; n<(int)sizeof(name)-1 && ent->model->name[n] ; n++)	/* printable only: the name may be garbage too */
		name[n] = ent->model->name[n] >= 32 && ent->model->name[n] < 127 ? ent->model->name[n] : '?';
	name[n] = 0;
	Con_Printf ("SPRITE-BAD-TYPE: %s, model %p \"%s\", sprite %p type %d frames %d: left out (not drawn)\n",
		where, (void *)ent->model, name, (const void *)psprite, psprite ? psprite->type : -1,
		psprite ? psprite->numframes : -1);
}

/* 1 when ENT's sprite data can be drawn; else the report above and 0 (the caller leaves it out). */
int R_SpriteDrawable (const entity_t *ent)
{
	const msprite_t *psprite = ent->model->cache.data;
	if (R_SpriteValid (psprite))
		return 1;
	R_BadSprite (ent, psprite);
	return 0;
}

/* TREE-VIEW-FLOAT-38: the world box where a surface can cut through a marked flora card's base this frame (r_main.c
 * R_NeedsFloraLand asks the placed models in it whether they are ground). d_sprite.c D_SpriteDrawSpans tests the base
 * rows (texel rows from basecut down) against the depth of a plane the push behind the card's own: along each eye ray
 * through a base texel, from the card's plane out to (dist + push) / dist times as far. The box holds those rays'
 * segments for the base rows between their first and last drawn column, the corners as R_SetupAndDrawSprite places
 * them for this view. A card of another type than the billboard (every flora card of the builder's is one) gets the
 * whole world. 0: no drawn base texel, the sprite cannot be drawn (R_DrawSprite reports it) or it lies behind the eye. */
int R_FloraBaseBox (const entity_t *ent, float mins[3], float maxs[3])
{
	const msprite_t *psprite;
	const mspriteframe_t *f;
	vec3_t to;
	float s, dist, grow, u, v, at, p;
	int frame, row, col, c0, c1, cut, i, k;

	if (!ent || !ent->model || ent->model->type != mod_sprite)
		return 0;
	psprite = ent->model->cache.data;
	if (!R_SpriteValid (psprite))
		return 0;
	frame = ent->frame >= 0 && ent->frame < psprite->numframes ? ent->frame : 0;
	f = psprite->frames[frame].type == SPR_SINGLE ? psprite->frames[frame].frameptr :
		((const mspritegroup_t *)psprite->frames[frame].frameptr)->frames[0];
	if (!f || f->width <= 0 || f->height <= 0)
		return 0;
	cut = (int)(f->height * (1.0f - AW_FLORA_BASE_SHARE));	/* d_sprite.c basecut */
	c0 = f->width;
	c1 = -1;
	for (row = cut ; row < f->height ; row++)
		for (col = 0 ; col < f->width ; col++)
			if (f->pixels[row*f->width + col] != 255)
			{
				if (col < c0) c0 = col;
				if (col > c1) c1 = col;
			}
	if (c1 < 0)
		return 0;
	if (psprite->type != SPR_VP_PARALLEL)
	{
		for (k=0 ; k<3 ; k++)
		{
			mins[k] = -1e30f;
			maxs[k] = 1e30f;
		}
		return 1;
	}
	s = R_SpriteEntityScale (ent);
	VectorSubtract (ent->origin, r_origin, to);
	dist = DotProduct (to, vpn);
	if (!(dist > 0))
		return 0;
	grow = 1 + (f->right - f->left) * s * AW_FLORA_DEPTH_PUSH_FRAC / dist;
	for (k=0 ; k<3 ; k++)
	{
		mins[k] = 1e30f;
		maxs[k] = -1e30f;
	}
	for (i=0 ; i<8 ; i++)
	{
		u = (f->left + (i & 1 ? c1 + 1 : c0)) * s;
		v = (i & 2 ? f->up - cut : f->down) * s;
		at = i & 4 ? grow : 1;
		for (k=0 ; k<3 ; k++)
		{
			p = r_origin[k] + (to[k] + vright[k]*u + vup[k]*v) * at;
			if (p - 1 < mins[k]) mins[k] = p - 1;
			if (p + 1 > maxs[k]) maxs[k] = p + 1;
		}
	}
	return 1;
}

/*
================
R_DrawSprite
================
*/
void R_DrawSprite (void)
{
	int				i;
	msprite_t		*psprite;
	vec3_t			tvec;
	float			dot, angle, sr, cr;

	if (!R_SpriteDrawable (currententity))
		return;
	psprite = currententity->model->cache.data;

	r_spritedesc.pspriteframe = R_GetSpriteframe (psprite);

	sprite_width = r_spritedesc.pspriteframe->width;
	sprite_height = r_spritedesc.pspriteframe->height;

// TODO: make this caller-selectable
	if (psprite->type == SPR_FACING_UPRIGHT)
	{
	// generate the sprite's axes, with vup straight up in worldspace, and
	// r_spritedesc.vright perpendicular to modelorg.
	// This will not work if the view direction is very close to straight up or
	// down, because the cross product will be between two nearly parallel
	// vectors and starts to approach an undefined state, so we don't draw if
	// the two vectors are less than 1 degree apart
		tvec[0] = -modelorg[0];
		tvec[1] = -modelorg[1];
		tvec[2] = -modelorg[2];
		VectorNormalize (tvec);
		dot = tvec[2];	// same as DotProduct (tvec, r_spritedesc.vup) because
						//  r_spritedesc.vup is 0, 0, 1
		if ((dot > 0.999848) || (dot < -0.999848))	// cos(1 degree) = 0.999848
			return;
		r_spritedesc.vup[0] = 0;
		r_spritedesc.vup[1] = 0;
		r_spritedesc.vup[2] = 1;
		r_spritedesc.vright[0] = tvec[1];
								// CrossProduct(r_spritedesc.vup, -modelorg,
		r_spritedesc.vright[1] = -tvec[0];
								//              r_spritedesc.vright)
		r_spritedesc.vright[2] = 0;
		VectorNormalize (r_spritedesc.vright);
		r_spritedesc.vpn[0] = -r_spritedesc.vright[1];
		r_spritedesc.vpn[1] = r_spritedesc.vright[0];
		r_spritedesc.vpn[2] = 0;
					// CrossProduct (r_spritedesc.vright, r_spritedesc.vup,
					//  r_spritedesc.vpn)
	}
	else if (psprite->type == SPR_VP_PARALLEL)
	{
	// generate the sprite's axes, completely parallel to the viewplane. There
	// are no problem situations, because the sprite is always in the same
	// position relative to the viewer
		for (i=0 ; i<3 ; i++)
		{
			r_spritedesc.vup[i] = vup[i];
			r_spritedesc.vright[i] = vright[i];
			r_spritedesc.vpn[i] = vpn[i];
		}
	}
	else if (psprite->type == SPR_VP_PARALLEL_UPRIGHT)
	{
	// generate the sprite's axes, with vup straight up in worldspace, and
	// r_spritedesc.vright parallel to the viewplane.
	// This will not work if the view direction is very close to straight up or
	// down, because the cross product will be between two nearly parallel
	// vectors and starts to approach an undefined state, so we don't draw if
	// the two vectors are less than 1 degree apart
		dot = vpn[2];	// same as DotProduct (vpn, r_spritedesc.vup) because
						//  r_spritedesc.vup is 0, 0, 1
		if ((dot > 0.999848) || (dot < -0.999848))	// cos(1 degree) = 0.999848
			return;
		r_spritedesc.vup[0] = 0;
		r_spritedesc.vup[1] = 0;
		r_spritedesc.vup[2] = 1;
		r_spritedesc.vright[0] = vpn[1];
										// CrossProduct (r_spritedesc.vup, vpn,
		r_spritedesc.vright[1] = -vpn[0];	//  r_spritedesc.vright)
		r_spritedesc.vright[2] = 0;
		VectorNormalize (r_spritedesc.vright);
		r_spritedesc.vpn[0] = -r_spritedesc.vright[1];
		r_spritedesc.vpn[1] = r_spritedesc.vright[0];
		r_spritedesc.vpn[2] = 0;
					// CrossProduct (r_spritedesc.vright, r_spritedesc.vup,
					//  r_spritedesc.vpn)
	}
	else if (psprite->type == SPR_ORIENTED)
	{
	// generate the sprite's axes, according to the sprite's world orientation
		AngleVectors (currententity->angles, r_spritedesc.vpn,
					  r_spritedesc.vright, r_spritedesc.vup);
	}
	else if (psprite->type == SPR_VP_PARALLEL_ORIENTED)
	{
	// generate the sprite's axes, parallel to the viewplane, but rotated in
	// that plane around the center according to the sprite entity's roll
	// angle. So vpn stays the same, but vright and vup rotate
		angle = currententity->angles[ROLL] * (M_PI*2 / 360);
		sr = Q_SinRad(angle);
		cr = Q_CosRad(angle);

		for (i=0 ; i<3 ; i++)
		{
			r_spritedesc.vpn[i] = vpn[i];
			r_spritedesc.vright[i] = vright[i] * cr + vup[i] * sr;
			r_spritedesc.vup[i] = vright[i] * -sr + vup[i] * cr;
		}
	}
	else
	{
		Sys_Error ("R_DrawSprite: Bad sprite type %d", psprite->type);
	}

	R_RotateSprite (psprite->beamlength);

	R_SetupAndDrawSprite ();
}
