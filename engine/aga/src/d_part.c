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
// d_part.c: software driver module for drawing particles

#include "quakedef.h"
#include "d_local.h"
#include "aw_sky.h"


/*
==============
D_EndParticles
==============
*/
void D_EndParticles (void)
{
// not used by software driver
}


/*
==============
D_StartParticles
==============
*/
void D_StartParticles (void)
{
// not used by software driver
}


#if	!id386
#if !id68k

/*
==============
D_DrawParticle
==============
*/
void D_DrawParticle (particle_t *pparticle)
{
	vec3_t	local, transformed;
	float	zi;
	byte	*pdest;
	short	*pz;
	int		i, izi, pix, count, u, v;
	byte	colour;

	colour = d_nightshade ? d_nightshade[(int)pparticle->color] : (byte)pparticle->color;	// unlit: night dims here

// transform point
	VectorSubtract (pparticle->org, r_origin, local);

	transformed[0] = DotProduct(local, r_pright);
	transformed[1] = DotProduct(local, r_pup);
	transformed[2] = DotProduct(local, r_ppn);

	if (transformed[2] < PARTICLE_Z_CLIP)
		return;

// project the point
// FIXME: preadjust xcenter and ycenter
	zi = 1.0 / transformed[2];
	u = (int)(xcenter + zi * transformed[0] + 0.5);
	v = (int)(ycenter - zi * transformed[1] + 0.5);

	if ((v > d_vrectbottom_particle) ||
		(u > d_vrectright_particle) ||
		(v < d_vrecty) ||
		(u < d_vrectx))
	{
		return;
	}

	pz = d_pzbuffer + (d_zwidth * v) + u;
	pdest = d_viewbuffer + d_scantable[v] + u;
	izi = (int)(zi * 0x8000);

	pix = izi >> d_pix_shift;

	if (pix < d_pix_min)
		pix = d_pix_min;
	else if (pix > d_pix_max)
		pix = d_pix_max;

	switch (pix)
	{
	case 1:
		count = 1 << d_y_aspect_shift;

		for ( ; count ; count--, pz += d_zwidth, pdest += screenwidth)
		{
			if (pz[0] <= izi)
			{
				pz[0] = izi;
				pdest[0] = colour;
			}
		}
		break;

	case 2:
		count = 2 << d_y_aspect_shift;

		for ( ; count ; count--, pz += d_zwidth, pdest += screenwidth)
		{
			if (pz[0] <= izi)
			{
				pz[0] = izi;
				pdest[0] = colour;
			}

			if (pz[1] <= izi)
			{
				pz[1] = izi;
				pdest[1] = colour;
			}
		}
		break;

	case 3:
		count = 3 << d_y_aspect_shift;

		for ( ; count ; count--, pz += d_zwidth, pdest += screenwidth)
		{
			if (pz[0] <= izi)
			{
				pz[0] = izi;
				pdest[0] = colour;
			}

			if (pz[1] <= izi)
			{
				pz[1] = izi;
				pdest[1] = colour;
			}

			if (pz[2] <= izi)
			{
				pz[2] = izi;
				pdest[2] = colour;
			}
		}
		break;

	case 4:
		count = 4 << d_y_aspect_shift;

		for ( ; count ; count--, pz += d_zwidth, pdest += screenwidth)
		{
			if (pz[0] <= izi)
			{
				pz[0] = izi;
				pdest[0] = colour;
			}

			if (pz[1] <= izi)
			{
				pz[1] = izi;
				pdest[1] = colour;
			}

			if (pz[2] <= izi)
			{
				pz[2] = izi;
				pdest[2] = colour;
			}

			if (pz[3] <= izi)
			{
				pz[3] = izi;
				pdest[3] = colour;
			}
		}
		break;

	default:
		count = pix << d_y_aspect_shift;

		for ( ; count ; count--, pz += d_zwidth, pdest += screenwidth)
		{
			for (i=0 ; i<pix ; i++)
			{
				if (pz[i] <= izi)
				{
					pz[i] = izi;
					pdest[i] = colour;
				}
			}
		}
		break;
	}
}

#endif
#endif	// !id386

/*
==============
D_DrawParticleStreak

WEATHER-RAIN-67 (v0.0.70): a falling drop as the original draws its rain (meshes/raindrop.nif: twenty drops, each two
crossed quads 32.4 units long and 1.6 wide in tx_raindrop_01, white at about a fifth of its opacity, unlit): a line
one pixel wide from the drop back to where it was AW_STREAK_SECONDS ago (at the rain's fall, Precip Gravity 575, that
is the drop's own 32.4 units), each pixel the table's colour for the one already there (TABLE: 256 entries, the
translucent drop over each colour), behind the scene's nearer surfaces (the z buffer, which it does not write). At most
AW_STREAK_PIXELS pixels a drop; no work for a drop off the screen. d_part_streak_pixels counts the pixels written.
==============
*/
#define AW_STREAK_SECONDS	0.0563f		/* 32.4 / 575: the drop's length at the rain's fall */
#define AW_STREAK_PIXELS	48
#define AW_STREAK_SPAN_MAX	2048.0f		/* pixels: a streak longer on screen is a drop at the eye (or a NaN) */
#define AW_STREAK_ABS(x)	((x) < 0 ? -(x) : (x))
unsigned long d_part_streak_pixels;
void D_DrawParticleStreak (particle_t *pparticle, const byte *table);
void D_DrawParticleStreak (particle_t *pparticle, const byte *table)
{
	vec3_t	local, transformed, tail;
	float	zi0, zi1, u0, v0, u1, v1, du, dv, dzi, u, v, zi, span;
	int		i, n, iu, iv;
	byte	*pdest;
	short	*pz;

	VectorSubtract (pparticle->org, r_origin, local);
	transformed[2] = DotProduct (local, r_ppn);
	if (transformed[2] < PARTICLE_Z_CLIP)
		return;
	tail[0] = local[0] - AW_STREAK_SECONDS * pparticle->vel[0];
	tail[1] = local[1] - AW_STREAK_SECONDS * pparticle->vel[1];
	tail[2] = local[2] - AW_STREAK_SECONDS * pparticle->vel[2];
	if (DotProduct (tail, r_ppn) < PARTICLE_Z_CLIP)
		VectorCopy (local, tail);			/* its tail behind the eye: the drop alone */
	transformed[0] = DotProduct (local, r_pright);
	transformed[1] = DotProduct (local, r_pup);
	zi0 = 1.0 / transformed[2];
	u0 = xcenter + zi0 * transformed[0] + 0.5;
	v0 = ycenter - zi0 * transformed[1] + 0.5;
	zi1 = 1.0 / DotProduct (tail, r_ppn);
	u1 = xcenter + zi1 * DotProduct (tail, r_pright) + 0.5;
	v1 = ycenter - zi1 * DotProduct (tail, r_pup) + 0.5;
	span = AW_STREAK_ABS (u1 - u0) > AW_STREAK_ABS (v1 - v0) ? AW_STREAK_ABS (u1 - u0) : AW_STREAK_ABS (v1 - v0);
	if (!(span < AW_STREAK_SPAN_MAX))
		return;							/* a NaN or a drop at the eye */
	n = (int)span;
	if (n > AW_STREAK_PIXELS)
		n = AW_STREAK_PIXELS;
	du = n ? (u1 - u0) / n : 0;
	dv = n ? (v1 - v0) / n : 0;
	dzi = n ? (zi1 - zi0) / n : 0;
	u = u0; v = v0; zi = zi0;
	for (i=0 ; i<=n ; i++, u += du, v += dv, zi += dzi)
	{
		iu = (int)u;
		iv = (int)v;
		if (iv > d_vrectbottom_particle || iu > d_vrectright_particle || iv < d_vrecty || iu < d_vrectx)
			continue;
		pz = d_pzbuffer + (d_zwidth * iv) + iu;
		if (*pz > (int)(zi * 0x8000))
			continue;						/* behind a nearer surface */
		pdest = d_viewbuffer + d_scantable[iv] + iu;
		*pdest = table[*pdest];
		d_part_streak_pixels++;
	}
}
