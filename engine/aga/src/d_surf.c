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
// d_surf.c: rasterization driver surface heap manager

#include "quakedef.h"
#include "d_local.h"
#include "r_local.h"
#include "aw_rcount.h"
#include "aw_surfext.h"

float           surfscale;
qboolean        r_cache_thrash;         // set if surface cache is thrashing

int                                     sc_size;
surfcache_t                     *sc_rover, *sc_base;
static surfcache_t              *sc_newest;     // the block allocated last; NULL after a flush
static int                      sc_packed;      // r_framecount of the view that used SC_Pack last

#define GUARDSIZE       4
#define SC_PACK_VIEWS   8               // SC_Pack at most once in so many views


int     D_SurfaceCacheForRes (int width, int height)
{
	int             size, pix;

	if (COM_CheckParm ("-surfcachesize"))
	{
		size = Q_atoi(com_argv[COM_CheckParm("-surfcachesize")+1]) * 1024;
		return size;
	}

	size = SURFCACHE_SIZE_AT_320X200;

	pix = width*height;
	if (pix > 64000)
		size += (pix-64000)*3;


	return size;
}

void D_CheckCacheGuard (void)
{
	byte    *s;
	int             i;

	s = (byte *)sc_base + sc_size;
	for (i=0 ; i<GUARDSIZE ; i++)
		if (s[i] != (byte)i)
			Sys_Error ("D_CheckCacheGuard: failed");
}

void D_ClearCacheGuard (void)
{
	byte    *s;
	int             i;

	s = (byte *)sc_base + sc_size;
	for (i=0 ; i<GUARDSIZE ; i++)
		s[i] = (byte)i;
}


/*
================
D_InitCaches

================
*/
void D_InitCaches (void *buffer, int size)
{

	if (!msg_suppress_1)
		Con_Printf ("%ik surface cache\n", size/1024);

	sc_size = size - GUARDSIZE;
	sc_base = (surfcache_t *)buffer;
	sc_rover = sc_base;
	sc_newest = NULL;
	sc_packed = r_framecount - SC_PACK_VIEWS;

	sc_base->next = NULL;
	sc_base->owner = NULL;
	sc_base->surface_next = NULL;
	sc_base->size = sc_size;

	D_ClearCacheGuard ();
}


/*
==================
D_FlushCaches
==================
*/
/* Unlink before an arena block is reused or coalesced. A backlink can point
 * at a surface head or at another live block, so repair the successor too.
 * D_FlushCaches must still precede freeing map surfaces (Host_ClearMemory). */
static void D_UnlinkSurfaceCache (surfcache_t *cache)
{
	if (cache->owner)
	{
		*cache->owner = cache->surface_next;
		if (cache->surface_next)
			cache->surface_next->owner = cache->owner;
	}
	cache->owner = NULL;
	cache->surface_next = NULL;
}

void D_FlushCaches (void)
{
	surfcache_t     *c;

	if (!sc_base)
		return;

	for (c = sc_base ; c ; c = c->next)
	{
		D_UnlinkSurfaceCache (c);
	}

	sc_rover = sc_base;
	sc_newest = NULL;
	sc_packed = r_framecount - SC_PACK_VIEWS;
	sc_base->next = NULL;
	sc_base->owner = NULL;
	sc_base->surface_next = NULL;
	sc_base->size = sc_size;
}

/*
=================
SC_Wanted, SC_Place, SC_Pack

SURFACE-CACHE-TOO-SMALL-SHIP-79. The cache was a plain ring: a new block took the place of the oldest one. A view that
asks for a little more than the cache holds then gets no hit at all, because every new block lands on the one the same
frame wants next (the prison ship's hold: 35 KB too much, 699 surfaces painted again in every frame). Now a block drawn
in this frame or the last one is passed over while a free or older place lies ahead. With none at all, the newest block
is used again, its surface is on the screen already: only the surfaces that do not fit are painted in each frame.

SC_Pack: a view that fits can find its room in pieces too small for its surfaces. Then the blocks in use are moved
together, without what their surfaces do not need, and the room is one piece behind them: what is left of a view that
fits has its place there. Moving a block costs less than painting its surface, but a view that turns leaves new pieces
in every frame and would move the whole cache each time: so once in SC_PACK_VIEWS views, and a view that stands still
comes to rest within that many. Nobody keeps a block's address over the next D_CacheSurface (d_edge.c, d_fence.c draw
from it at once).
=================
*/
#define SC_LOOK 32	/* blocks looked at for one new block; the next one looks further on */

static int SC_Wanted (surfcache_t *c)
{
	return c->owner && c->used >= r_framecount - 1;
}

static surfcache_t *SC_Place (int size)
{
	surfcache_t	*start, *c;
	int			look, have;

	start = sc_rover;
	for (look=0 ; look<SC_LOOK ; look++)
	{
		if (!start)
			start = sc_base;
		have = 0;
		for (c=start ; c && have<size && !SC_Wanted (c) ; c=c->next)
			have += c->size;
		if (have >= size)
			return start;
		start = c ? c->next : NULL;		/* past the wanted block that ended the run */
	}
	sc_rover = start ? start : sc_base;
	return NULL;
}

static qboolean SC_Pack (int size)
{
	surfcache_t	*c, *next, *to, *last;
	int			room, bytes;

	room = 0;
	for (c=sc_base ; c ; c=c->next)
		room += SC_Wanted (c) ? c->spare : c->size;
	if (room < size)
		return false;

	to = sc_base;
	last = NULL;
	for (c=sc_base ; c ; c=next)
	{
		next = c->next;
		if (!SC_Wanted (c))
		{
			D_UnlinkSurfaceCache (c);
			if (c == sc_newest)
				sc_newest = NULL;
			continue;
		}
		bytes = c->size - c->spare;
		if (c == sc_newest)
			sc_newest = to;
		if (to != c)
		{
			memmove (to, c, bytes);		/* always towards the start */
			*to->owner = to;
			if (to->surface_next)
				to->surface_next->owner = &to->surface_next;
		}
		to->size = bytes;
		to->spare = 0;
		if (last)
			last->next = to;
		last = to;
		to = (surfcache_t *)((byte *)to + bytes);
	}

/* the room, in one piece: at least SIZE, so never past the end */
	to->size = (int)((byte *)sc_base + sc_size - (byte *)to);
	to->next = NULL;
	to->width = 0;
	to->spare = 0;
	to->owner = NULL;
	to->surface_next = NULL;
	if (last)
		last->next = to;
	sc_rover = to;
	return true;
}

/*
=================
D_SCAlloc
=================
*/
surfcache_t     *D_SCAlloc (int width, int size)
{
	surfcache_t             *new, *keep;
	int                     taken;

	/* a block is one surface at one mip: at most the build's surface extent limit wide and square (aw_surfext.h;
	 * 256 and 0x10000 by default, as Quake's) */
	if ((width < 0) || (width > AW_SURF_EXTENT))
		Sys_Error ("D_SCAlloc: bad cache width %d\n", width);

	if ((size <= 0) || (size > AW_SURF_BLOCK_BYTES))
		Sys_Error ("D_SCAlloc: bad cache size %d\n", size);

	size = ((int)&((surfcache_t *)0)->data[size] + 3) & ~3;
	AW_RC(RC_SC_ALLOC);
	AW_RC_ADD(RC_SC_ALLOC_BYTES, size);
	if (size > sc_size)
		Sys_Error ("D_SCAlloc: %i > cache size",size);

/* a place nobody wants, if need be after the blocks were moved together; else the newest block again, the rover staying
 * where it looks next; else, with no newest block or no room behind it, the rover's place as before (the start when
 * there are not size bytes after it) */
	keep = NULL;
	new = SC_Place (size);
	if (!new && (unsigned)(r_framecount - sc_packed) >= SC_PACK_VIEWS)
	{
		sc_packed = r_framecount;
		if (SC_Pack (size))
			new = SC_Place (size);
	}
	if (!new)
	{
		r_cache_thrash = true;
		if (sc_newest && (byte *)sc_newest - (byte *)sc_base <= sc_size - size)
		{
			keep = sc_rover;
			new = sc_newest;
		}
		else if ((byte *)sc_rover - (byte *)sc_base > sc_size - size)
			new = sc_base;
		else
			new = sc_rover;
	}

// colect and free surfcache_t blocks until the block is large enough
	sc_rover = new;
	D_UnlinkSurfaceCache (sc_rover);

	while (new->size < size)
	{
	// free another
		sc_rover = sc_rover->next;
		if (!sc_rover)
			Sys_Error ("D_SCAlloc: hit the end of memory");
		D_UnlinkSurfaceCache (sc_rover);

		new->size += sc_rover->size;
		new->next = sc_rover->next;
	}

	taken = new->size;

// create a fragment out of any leftovers that can hold a block
	new->spare = 0;
	if (new->size - size >= (int)sizeof(surfcache_t))
	{
		sc_rover = (surfcache_t *)( (byte *)new + size);
		sc_rover->size = new->size - size;
		sc_rover->next = new->next;
		sc_rover->width = 0;
		sc_rover->spare = 0;
		sc_rover->owner = NULL;
		sc_rover->surface_next = NULL;
		new->next = sc_rover;
		new->size = size;
	}
	else
	{
		new->spare = new->size - size;
		sc_rover = new->next;
	}

/* the rover stays, unless its block has just become part of this one */
	if (keep && ((byte *)keep < (byte *)new || (byte *)keep >= (byte *)new + taken))
		sc_rover = keep;

	sc_newest = new;
	new->width = width;
	new->used = r_framecount;

	new->owner = NULL;              // should be set properly after return
	new->surface_next = NULL;

D_CheckCacheGuard ();   // DEBUG
	return new;
}


/*
=================
D_SCDump
=================
*/
void D_SCDump (void)
{
	surfcache_t             *test;

	for (test = sc_base ; test ; test = test->next)
	{
		if (test == sc_rover)
			Sys_Printf ("ROVER:\n");
		printf ("%p : %i bytes     %i width\n",test, test->size, test->width);
	}
}

//=============================================================================

// if the num is not a power of 2, assume it will not repeat

int     MaskForNum (int num)
{
	if (num==128)
		return 127;
	if (num==64)
		return 63;
	if (num==32)
		return 31;
	if (num==16)
		return 15;
	return 255;
}

int D_log2 (int num)
{
	int     c;

	c = 0;

	while (num>>=1)
		c++;
	return c;
}

//=============================================================================

/*
================
D_CacheSurface
================
*/
surfcache_t *D_CacheSurface (msurface_t *surface, int miplevel)
{
	surfcache_t     *cache;

//
// if the surface is animating or flashing, flush the cache
//
	r_drawsurf.texture = R_TextureAnimation (surface->texinfo->texture);
	r_drawsurf.lightadj[0] = d_lightstylevalue[surface->styles[0]];
	r_drawsurf.lightadj[1] = d_lightstylevalue[surface->styles[1]];
	r_drawsurf.lightadj[2] = d_lightstylevalue[surface->styles[2]];
	r_drawsurf.lightadj[3] = d_lightstylevalue[surface->styles[3]];

//
// see if the cache holds apropriate data
//
	/* There is at most one cache at each mip, so lookup examines no more
	 * than MIPLEVELS blocks. Hits need no floating-point calculation. */
	for (cache = surface->cachehead; cache; cache = cache->surface_next)
		if (cache->mip == miplevel)
			break;

	if (cache && !cache->dlight && surface->dlightframe != r_framecount
			&& cache->texture == r_drawsurf.texture
			&& cache->lightadj[0] == r_drawsurf.lightadj[0]
			&& cache->lightadj[1] == r_drawsurf.lightadj[1]
			&& cache->lightadj[2] == r_drawsurf.lightadj[2]
			&& cache->lightadj[3] == r_drawsurf.lightadj[3]
			&& cache->light == r_drawsurf.light
			&& cache->tint == r_drawsurf.tint )
	{
		cache->used = r_framecount;
		return cache;
	}

//
// determine shape of surface
//
	surfscale = 1.0 / (1<<miplevel);
	r_drawsurf.surfmip = miplevel;
	r_drawsurf.surfwidth = surface->extents[0] >> miplevel;
	r_drawsurf.rowbytes = r_drawsurf.surfwidth;
	r_drawsurf.surfheight = surface->extents[1] >> miplevel;

//
// allocate memory if needed
//
	if (!cache)     // if a texture just animated, don't reallocate it
	{
		cache = D_SCAlloc (r_drawsurf.surfwidth,
						   r_drawsurf.surfwidth * r_drawsurf.surfheight);
		cache->surface_next = surface->cachehead;
		if (cache->surface_next)
			cache->surface_next->owner = &cache->surface_next;
		surface->cachehead = cache;
		cache->owner = &surface->cachehead;
		cache->mip = miplevel;
	}

	cache->used = r_framecount;
	if (surface->dlightframe == r_framecount)
		cache->dlight = 1;
	else
		cache->dlight = 0;

	r_drawsurf.surfdat = (pixel_t *)cache->data;

	cache->texture = r_drawsurf.texture;
	cache->light = r_drawsurf.light;
	cache->tint = r_drawsurf.tint;
	cache->lightadj[0] = r_drawsurf.lightadj[0];
	cache->lightadj[1] = r_drawsurf.lightadj[1];
	cache->lightadj[2] = r_drawsurf.lightadj[2];
	cache->lightadj[3] = r_drawsurf.lightadj[3];

//
// draw and light the surface texture
//
	r_drawsurf.surf = surface;

	c_surf++;
	AW_RC(RC_SC_BUILD);
	AW_RC_ADD(RC_SC_BUILD_BYTES, r_drawsurf.surfwidth * r_drawsurf.surfheight);
	R_DrawSurface ();

	return cache;
}
