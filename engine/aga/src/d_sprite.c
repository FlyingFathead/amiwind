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
// d_sprite.c: software top-level rasterization driver module for drawing
// sprites

#include "quakedef.h"
#include "d_local.h"
#include "aw_sky.h"
#include "aw_tryalloc.h"

/* Indexed like d_pzbuffer, including view offsets and warp. One bit per
 * pixel, allocated with the video mode. Without it keep the wall test. */
static byte *land_storage;
static unsigned int land_width, land_pixels;
byte *d_flora_land;

void D_FloraLandResize (int width, int height)
{
    d_flora_land = NULL;
    if (land_storage) free (land_storage);
    land_storage = NULL;
    land_width = land_pixels = 0;
    if (width <= 0 || height <= 0 || width > MAXWIDTH || height > MAXHEIGHT)
        return;
    land_width = width;
    land_pixels = land_width * height;
    land_storage = AW_TryMalloc ((land_pixels + 7) >> 3);
}

void D_FloraLandBegin (int enabled)
{
    d_flora_land = enabled && d_zwidth == land_width ? land_storage : NULL;
    if (d_flora_land)
        memset (d_flora_land, 0, (land_pixels + 7) >> 3);
}

/* Spans can share a byte, including across rows of odd-width modes.
 * Several edge batches can contribute disjoint spans in one frame. */
void D_FloraLandSpans (const espan_t *span)
{
    unsigned int start, end, a, b, left, right;
    for (; span; span = span->pnext)
    {
        if (span->count <= 0) continue;
        start = span->v * d_zwidth + span->u;
        end = start + span->count - 1;
        if (start >= land_pixels || end >= land_pixels) continue;
        a = start >> 3; b = end >> 3;
        left = 255u << (start & 7);
        right = 255u >> (7 - (end & 7));
        if (a == b)
            d_flora_land[a] |= left & right;
        else
        {
            d_flora_land[a] |= left;
            if (b > a + 1) memset (d_flora_land + a + 1, 255, b - a - 1);
            d_flora_land[b] |= right;
        }
    }
}

static int		sprite_height;
static int		minindex, maxindex;
static sspan_t	*sprite_spans;
/* The depth test's 1/z factor for the sprite being drawn (R_SpriteDepthScale). */
static float	sprite_depthscale = 1;

#if	!id386
#if !id68k

/*
=====================
D_SpriteDrawSpans
=====================
*/
const unsigned char *d_nightshade;
static byte shade_identity[256];
static int shade_identity_ready;

void D_SpriteDrawSpans (sspan_t *pspan)
{
	const byte	*shade;
  int      count, spancount,slowdepth,depthvalue,testdepth;double pixelzi,endzi;
	unsigned int		izistep;
	unsigned int		izi;
	byte		*pbase, *pdest;
	fixed16_t	s, t, snext, tnext, sstep, tstep;
	float		sdivz, tdivz, zi, z, du, dv, spancountminus1;
	float		sdivz8stepu, tdivz8stepu, zi8stepu;
	/* Flora: texel rows from basecut down (the trunk base) test depth scaled by
	 * basescale (16.16); the rest of the card keeps its plane's depth. */
	int			basescale = (int)(sprite_depthscale * 65536.0f);
	fixed16_t	basecut = basescale < 65536 ?
		(fixed16_t)(sprite_height * (1.0f - AW_FLORA_BASE_SHARE)) << 16 : 0x7fffffff;
	byte		btemp;
	short		*pz;

	sstep = 0;	// keep compiler happy
	tstep = 0;	// ditto

	pbase = cacheblock;
	if (!shade_identity_ready)
	{
		for (count=0 ; count<256 ; count++)
			shade_identity[count] = (byte)count;
		shade_identity_ready = 1;
	}
	shade = d_nightshade ? d_nightshade : shade_identity;	// sprites are unlit: night dims them here

	sdivz8stepu = d_sdivzstepu * 8;
	tdivz8stepu = d_tdivzstepu * 8;
	zi8stepu = d_zistepu * 8;

// we count on FP exceptions being turned off to avoid range problems
	izistep = fabs(d_zistepu)<1?(unsigned int)(int)(d_zistepu*2147483648.0):0;

	do
	{
		pdest = (byte *)d_viewbuffer + (screenwidth * pspan->v) + pspan->u;
		pz = d_pzbuffer + (d_zwidth * pspan->v) + pspan->u;

		count = pspan->count;

		if (count <= 0)
			goto NextSpan;

	// calculate the initial s/z, t/z, 1/z, s, and t and clamp
		du = (float)pspan->u;
		dv = (float)pspan->v;

		sdivz = d_sdivzorigin + dv*d_sdivzstepv + du*d_sdivzstepu;
		tdivz = d_tdivzorigin + dv*d_tdivzstepv + du*d_tdivzstepu;
		zi = d_ziorigin + dv*d_zistepv + du*d_zistepu;
		z = (float)0x10000 / zi;	// prescale to 16.16 fixed-point
	// we count on FP exceptions being turned off to avoid range problems
		pixelzi=zi;endzi=pixelzi+(pspan->count-1)*(double)d_zistepu;
        slowdepth=!(pixelzi>=0 && pixelzi<=32767.0/32768 && endzi>=0 && endzi<=32767.0/32768);
        izi=slowdepth?0:(unsigned int)(pixelzi*2147483648.0);

		s = (int)(sdivz * z) + sadjust;
		if (s > bbextents)
			s = bbextents;
		else if (s < 0)
			s = 0;

		t = (int)(tdivz * z) + tadjust;
		if (t > bbextentt)
			t = bbextentt;
		else if (t < 0)
			t = 0;

		do
		{
		// calculate s and t at the far end of the span
			if (count >= 8)
				spancount = 8;
			else
				spancount = count;

			count -= spancount;

			if (count)
			{
			// calculate s/z, t/z, zi->fixed s and t at far end of span,
			// calculate s and t steps across span by shifting
				sdivz += sdivz8stepu;
				tdivz += tdivz8stepu;
				zi += zi8stepu;
				z = (float)0x10000 / zi;	// prescale to 16.16 fixed-point

				snext = (int)(sdivz * z) + sadjust;
				if (snext > bbextents)
					snext = bbextents;
				else if (snext < 8)
					snext = 8;	// prevent round-off error on <0 steps from
								//  from causing overstepping & running off the
								//  edge of the texture

				tnext = (int)(tdivz * z) + tadjust;
				if (tnext > bbextentt)
					tnext = bbextentt;
				else if (tnext < 8)
					tnext = 8;	// guard against round-off error on <0 steps

				sstep = (snext - s) >> 3;
				tstep = (tnext - t) >> 3;
			}
			else
			{
			// calculate s/z, t/z, zi->fixed s and t at last pixel in span (so
			// can't step off polygon), clamp, calculate s and t steps across
			// span by division, biasing steps low so we don't run off the
			// texture
				spancountminus1 = (float)(spancount - 1);
				sdivz += d_sdivzstepu * spancountminus1;
				tdivz += d_tdivzstepu * spancountminus1;
				zi += d_zistepu * spancountminus1;
				z = (float)0x10000 / zi;	// prescale to 16.16 fixed-point
				snext = (int)(sdivz * z) + sadjust;
				if (snext > bbextents)
					snext = bbextents;
				else if (snext < 8)
					snext = 8;	// prevent round-off error on <0 steps from
								//  from causing overstepping & running off the
								//  edge of the texture

				tnext = (int)(tdivz * z) + tadjust;
				if (tnext > bbextentt)
					tnext = bbextentt;
				else if (tnext < 8)
					tnext = 8;	// guard against round-off error on <0 steps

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
					/* Background depth is negative. Preserve the signed comparison
                     * while retaining unsigned fixed-point accumulator wrap. */
                    depthvalue=slowdepth?(!(pixelzi>0)?0:pixelzi>=32767.0/32768?32767:(int)(pixelzi*32768)):(int)(izi>>16);
                    /* The base push lets a wall mask the trunk. Store the
                     * actual plane depth so AW_FogDraw sees one tree. */
                    testdepth = depthvalue;
                    if (t >= basecut)
                    {
                        testdepth = (int)(((unsigned int)depthvalue * (unsigned int)basescale) >> 16);
                        /* Consult the mask only when the push alone would
                         * reject a root. Nearer surfaces always win. */
                        if (*pz > testdepth && *pz <= depthvalue && d_flora_land)
                        {
                            unsigned int n = (unsigned int)(pz - d_pzbuffer);
                            if (n < land_pixels && (d_flora_land[n >> 3] & (1u << (n & 7))))
                                testdepth = depthvalue;
                        }
                    }
                    if (*pz <= testdepth)
					{
						*pz = depthvalue;
						*pdest = shade[btemp];
					}
				}

				izi += izistep;if(slowdepth)pixelzi+=d_zistepu;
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
}

#endif
#endif


/*
=====================
D_SpriteScanLeftEdge

Rows inside the view only, and each row once (ENGINE-STATIC-BUFFER-AUDIT-75 A1). The span table has one entry per
screen row (MAXHEIGHT+1, r_shared.h: 257 since the renderer's tables are sized for 320 x 256, no longer 1281). The
right edge below already kept its rows inside the view; this edge did not, and both went back up with an outline
that turns back up. So a vertex a rounding step outside the view, or a badly wound or zigzag outline, could fill
more entries than the view has rows. Now each edge's rows are clamped to the view's rows, and the walk only goes
down: a row already filled is not filled again. At most one entry per view row; a convex outline inside the view
gives the same entries as before (tests/aga_span_walkers_test.c).
=====================
*/
void D_SpriteScanLeftEdge (void)
{
	int			i, v, itop, ibottom, lmaxindex;
	emitpoint_t	*pvert, *pnext;
	sspan_t		*pspan;
	float		du, dv, vtop, vbottom, slope, vfirst, vlast;
	fixed16_t	u, u_step;

	vfirst = ceil (r_refdef.fvrecty_adj);		/* the view's first row, and the row after its last */
	vlast = ceil (r_refdef.fvrectbottom_adj);
	pspan = sprite_spans;
	i = minindex;
	if (i == 0)
		i = r_spritedesc.nump;

	lmaxindex = maxindex;
	if (lmaxindex == 0)
		lmaxindex = r_spritedesc.nump;

	vtop = ceil (r_spritedesc.pverts[i].v);
	if (vtop < vfirst)
		vtop = vfirst;

	do
	{
		pvert = &r_spritedesc.pverts[i];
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
		// adjust u to ceil the integer portion
			u = (int)((pvert->u + (slope * (vtop - pvert->v))) * 0x10000) +
					(0x10000 - 1);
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

		if (vbottom > vtop)		/* down only: an edge going up fills nothing and keeps the row reached */
			vtop = vbottom;

		i--;
		if (i == 0)
			i = r_spritedesc.nump;

	} while (i != lmaxindex);
}


/*
=====================
D_SpriteScanRightEdge
=====================
*/
void D_SpriteScanRightEdge (void)
{
	int			i, v, itop, ibottom;
	emitpoint_t	*pvert, *pnext;
	sspan_t		*pspan;
	float		du, dv, vtop, vbottom, slope, uvert, unext, vvert, vnext;
	fixed16_t	u, u_step;

	pspan = sprite_spans;	/* rows clamped to the view and down only: see D_SpriteScanLeftEdge */
	i = minindex;

	vvert = r_spritedesc.pverts[i].v;
	if (vvert < r_refdef.fvrecty_adj)
		vvert = r_refdef.fvrecty_adj;
	if (vvert > r_refdef.fvrectbottom_adj)
		vvert = r_refdef.fvrectbottom_adj;

	vtop = ceil (vvert);

	do
	{
		pvert = &r_spritedesc.pverts[i];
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
		// adjust u to ceil the integer portion
			u = (int)((uvert + (slope * (vtop - vvert))) * 0x10000) +
					(0x10000 - 1);
			itop = (int)vtop;
			ibottom = (int)vbottom;

			for (v=itop ; v<ibottom ; v++)
			{
				pspan->count = (u >> 16) - pspan->u;
				u += u_step;
				pspan++;
			}
		}

		if (vbottom > vtop)		/* down only, as the left edge (ENGINE-STATIC-BUFFER-AUDIT-75 A1) */
			vtop = vbottom;
		vvert = vnext;

		i++;
		if (i == r_spritedesc.nump)
			i = 0;

	} while (i != maxindex);

	pspan->count = DS_SPAN_LIST_END;	// mark the end of the span list
}


/*
=====================
D_SpriteCalculateGradients
=====================
*/
void D_SpriteCalculateGradients (void)
{
	vec3_t		p_normal, p_saxis, p_taxis, p_temp1;
	float		distinv;
    float sprite_scale_inv = 1.0f / R_SpriteEntityScale(currententity);

	TransformVector (r_spritedesc.vpn, p_normal);
	TransformVector (r_spritedesc.vright, p_saxis);
	TransformVector (r_spritedesc.vup, p_taxis);
	VectorInverse (p_taxis);

    /* The poster is scaled in R_SetupAndDrawSprite; texels must follow the
       same transform. Keep the plane normal unscaled so depth is unchanged. */
    VectorScale(p_saxis, sprite_scale_inv, p_saxis);
    VectorScale(p_taxis, sprite_scale_inv, p_taxis);

	distinv = 1.0 / (-DotProduct (modelorg, r_spritedesc.vpn));
	sprite_depthscale = R_SpriteDepthScale (currententity,
		-DotProduct (modelorg, r_spritedesc.vpn),
		(r_spritedesc.pspriteframe->right - r_spritedesc.pspriteframe->left) /
		sprite_scale_inv);

	d_sdivzstepu = p_saxis[0] * xscaleinv;
	d_tdivzstepu = p_taxis[0] * xscaleinv;

	d_sdivzstepv = -p_saxis[1] * yscaleinv;
	d_tdivzstepv = -p_taxis[1] * yscaleinv;

	d_zistepu = p_normal[0] * xscaleinv * distinv;
	d_zistepv = -p_normal[1] * yscaleinv * distinv;

	d_sdivzorigin = p_saxis[2] - xcenter * d_sdivzstepu -
			ycenter * d_sdivzstepv;
	d_tdivzorigin = p_taxis[2] - xcenter * d_tdivzstepu -
			ycenter * d_tdivzstepv;
	d_ziorigin = p_normal[2] * distinv - xcenter * d_zistepu -
			ycenter * d_zistepv;

	TransformVector (modelorg, p_temp1);

    /* SPR frame origins can be base-anchored or asymmetric. A centered
       offset samples outside the frame and smears its clamped edge texels. */
    sadjust = (fixed16_t)((DotProduct(p_temp1, p_saxis) -
                         r_spritedesc.pspriteframe->left) * 65536.0f + 0.5f);
    tadjust = (fixed16_t)((DotProduct(p_temp1, p_taxis) +
                         r_spritedesc.pspriteframe->up) * 65536.0f + 0.5f);

// -1 (-epsilon) so we never wander off the edge of the texture
	bbextents = (cachewidth << 16) - 1;
	bbextentt = (sprite_height << 16) - 1;
}


/*
=====================
D_DrawSprite
=====================
*/
void D_DrawSprite (void)
{
	int			i, nump;
	float		ymin, ymax;
	emitpoint_t	*pverts;
	/* Static, not on the stack: sprite_spans must not point at a dead stack
	 * frame. D_DrawSprite is not reentrant. One entry per screen row and the
	 * end mark: 3,084 bytes on the 68k at MAXHEIGHT 256 (15,372 at 1280). */
	static sspan_t	spans[MAXHEIGHT+1];

	sprite_spans = spans;

// find the top and bottom vertices, and make sure there's at least one scan to
// draw
	ymin = 999999.9;
	ymax = -999999.9;
	pverts = r_spritedesc.pverts;

	for (i=0 ; i<r_spritedesc.nump ; i++)
	{
		if (pverts->v < ymin)
		{
			ymin = pverts->v;
			minindex = i;
		}

		if (pverts->v > ymax)
		{
			ymax = pverts->v;
			maxindex = i;
		}

		pverts++;
	}

	ymin = ceil (ymin);
	ymax = ceil (ymax);

	if (ymin >= ymax)
		return;		// doesn't cross any scans at all

	cachewidth = r_spritedesc.pspriteframe->width;
	sprite_height = r_spritedesc.pspriteframe->height;
	cacheblock = (byte *)&r_spritedesc.pspriteframe->pixels[0];

// copy the first vertex to the last vertex, so we don't have to deal with
// wrapping
	nump = r_spritedesc.nump;
	pverts = r_spritedesc.pverts;
	pverts[nump] = pverts[0];

	D_SpriteCalculateGradients ();
	D_SetupFixedPointGradients();
	D_SpriteScanLeftEdge ();
	D_SpriteScanRightEdge ();
	D_SpriteDrawSpans (sprite_spans);
}
