/* SPDX-License-Identifier: GPL-2.0-or-later
 * The span tables' rows (ENGINE-STATIC-BUFFER-AUDIT-75 A1). The sprite pass and the see-through pass fill one span
 * table entry per screen row from an outline's left and right edges, and the tables hold MAXHEIGHT+1 entries
 * (r_shared.h: the renderer's tables are sized for 320 x 256 since A1, for 1600 x 1280 before). The engine file is
 * included here, so its own walkers and drawer run, and the see-through pass's own static table (fence_spans) is
 * the one written; built with -fsanitize=address, a write past a table or a screen stops the run.
 *   1. 2,000 convex outlines inside a 320 x 200 view and 2,000 inside a MAXWIDTH x MAXHEIGHT view (the tables'
 *      limit), 3 to 16 points, both windings, and the view's own rectangle: the same entries as the walkers before
 *      A1 (kept below as the reference).
 *   2. Convex outlines reaching up to 1.5 rows above and below the view: every entry's row is inside the view, each
 *      row once, top to bottom, and the left and right edges fill the same rows.
 *   3. Outlines whose two edges zigzag down and up eight times over the whole view, both windings: the table holds,
 *      each row is filled once, top to bottom.
 * Every outline is then drawn (the engine's span drawer, into a screen of exactly the view's size): every span inside
 * its row of the screen, and as many pixels drawn as the spans hold.
 * Built twice: on d_sprite.c (D_SpriteScanLeftEdge, D_SpriteScanRightEdge, D_SpriteDrawSpans) and, with WALK_FENCE,
 * on d_fence.c (FenceScanLeftEdge, FenceScanRightEdge, FenceDrawSpans).
 */
#ifdef WALK_FENCE
#include "d_fence.c"
#else
#include "d_sprite.c"
#endif
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define NPTS	64		/* points of an outline at most (fence_pts holds AW_FENCE_VERTS + 1) */
#define SENT	0x5a5a5a5a	/* an entry no walker filled */
#define REFMAX	4096

/* what the walkers and drawers read of the rest of the engine */
float		d_sdivzstepu, d_tdivzstepu, d_zistepu, d_sdivzstepv, d_tdivzstepv, d_zistepv;
float		d_sdivzorigin, d_tdivzorigin, d_ziorigin;
fixed16_t	sadjust, tadjust, bbextents, bbextentt;
int		cachewidth, screenwidth;
pixel_t		*cacheblock, *d_viewbuffer;
short		*d_pzbuffer;
unsigned int	d_zwidth;
refdef_t	r_refdef;

#ifdef WALK_FENCE
/* d_fence.c's other functions read these */
entity_t	cl_entities[MAX_EDICTS];
entity_t	*currententity;
vec3_t		r_origin, vpn, vright, vup, base_vpn, base_vright, base_vup, modelorg, base_modelorg;
vec3_t		transformed_modelorg;
clipplane_t	view_clipplanes[4];
float		xcenter, ycenter, xscale, yscale, xscaleinv, yscaleinv, scale_for_mip = 1;
drawsurf_t	r_drawsurf;
int		r_fence_cache_on, r_fence_twosided;
int ChimRoom_Active (void) { return 0; }
void D_SetupFixedPointGradients (void) {}
int D_MipLevelForScale (float scale) { (void)scale; return 0; }
void D_FlushCaches (void) {}
void Con_Printf (char *fmt, ...) { (void)fmt; }
void TransformVector (vec3_t in, vec3_t out) { VectorCopy (in, out); }
void R_TransformFrustum (void) {}
void R_RotateBmodel (void) {}
surfcache_t *D_CacheSurface (msurface_t *surface, int miplevel) { (void)surface; (void)miplevel; return NULL; }
#define TABLE		fence_spans
#define NUMP		fence_nump
#define MINI		fence_minindex
#define MAXI		fence_maxindex
#define WALK()		(FenceScanLeftEdge (), FenceScanRightEdge ())
#define DRAW()		FenceDrawSpans (fence_spans)
#define KIND		"see-through pass (d_fence.c)"
static void SetPoint (int i, float u, float v) { fence_pts[i].u = u; fence_pts[i].v = v; }
#else
spritedesc_t	r_spritedesc;
static emitpoint_t	pts[NPTS + 1];
static sspan_t		sprite_table[MAXHEIGHT + 1];	/* as D_DrawSprite's own */
#define TABLE		sprite_table
#define NUMP		r_spritedesc.nump
#define MINI		minindex
#define MAXI		maxindex
#define WALK()		(sprite_spans = sprite_table, r_spritedesc.pverts = pts, \
			 D_SpriteScanLeftEdge (), D_SpriteScanRightEdge ())
#define DRAW()		D_SpriteDrawSpans (sprite_table)
#define KIND		"sprite pass (d_sprite.c)"
static void SetPoint (int i, float u, float v) { pts[i].u = u; pts[i].v = v; }
#endif

typedef struct { float u, v; } refpt_t;
static refpt_t	rp[NPTS + 1];
static sspan_t	ref[REFMAX];
static int	npts, view_w, view_h;
static unsigned int	seed = 75;

static float Rand01 (void)
{
	seed = seed * 1103515245u + 12345u;
	return (float)((seed >> 8) & 0xffffff) / 16777216.0f;
}

static void Point (int i, float u, float v)
{
	assert (i <= NPTS);
	SetPoint (i, u, v);
	rp[i].u = u;
	rp[i].v = v;
}

/* the outline's points 0..n-1 closed and its top and bottom points found, as D_DrawSprite and FenceDrawFace do;
 * 0 when it crosses no row (they draw nothing then) */
static int Close (int n)
{
	int	i, mini = 0, maxi = 0;

	for (i=1 ; i<n ; i++)
	{
		if (rp[i].v < rp[mini].v)
			mini = i;
		if (rp[i].v > rp[maxi].v)
			maxi = i;
	}
	Point (n, rp[0].u, rp[0].v);
	npts = n;
	NUMP = n;
	MINI = mini;
	MAXI = maxi;
	return ceil (rp[mini].v) < ceil (rp[maxi].v);
}

/* The walkers as they were before A1 (d_sprite.c D_SpriteScanLeftEdge and D_SpriteScanRightEdge; d_fence.c's two
 * are the same walk): the left edge's rows not clamped, the right edge's clamped to the view, both following an
 * outline back up. Returns the end mark's entry. */
static int RefWalk (void)
{
	int		i, v, itop, ibottom, lmaxindex;
	refpt_t		*pvert, *pnext;
	sspan_t		*pspan = ref;
	float		du, dv, vtop, vbottom, slope, uvert, unext, vvert, vnext;
	fixed16_t	u, u_step;

	i = MINI;
	if (i == 0)
		i = npts;
	lmaxindex = MAXI;
	if (lmaxindex == 0)
		lmaxindex = npts;
	vtop = ceil (rp[i].v);
	do
	{
		pvert = &rp[i];
		pnext = pvert - 1;
		vbottom = ceil (pnext->v);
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
				assert (pspan < ref + REFMAX);
				pspan->u = u >> 16;
				pspan->v = v;
				u += u_step;
				pspan++;
			}
		}
		vtop = vbottom;
		i--;
		if (i == 0)
			i = npts;
	} while (i != lmaxindex);

	pspan = ref;
	i = MINI;
	vvert = rp[i].v;
	if (vvert < r_refdef.fvrecty_adj)
		vvert = r_refdef.fvrecty_adj;
	if (vvert > r_refdef.fvrectbottom_adj)
		vvert = r_refdef.fvrectbottom_adj;
	vtop = ceil (vvert);
	do
	{
		pvert = &rp[i];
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
				assert (pspan < ref + REFMAX);
				pspan->count = (u >> 16) - pspan->u;
				u += u_step;
				pspan++;
			}
		}
		vtop = vbottom;
		vvert = vnext;
		i++;
		if (i == npts)
			i = 0;
	} while (i != MAXI);
	return pspan - ref;
}

static const char	*now;		/* the case being walked, for the message of a failed check */

/* a failed check: the case, the outline and the table's first entries, then the stop */
#define CHECK(c)	((c) ? (void)0 : Failed (#c, __LINE__))
static void Failed (const char *what, int line)
{
	int	i;

	fprintf (stderr, "%s: line %d: %s failed: %s, view %d x %d, %d points (top %d, bottom %d):\n", KIND, line, what,
	         now, view_w, view_h, npts, MINI, MAXI);
	for (i=0 ; i<npts ; i++)
		fprintf (stderr, "  point %d: %.4f %.4f\n", i, rp[i].u, rp[i].v);
	for (i=0 ; i<8 && i<MAXHEIGHT+1 ; i++)
		fprintf (stderr, "  entry %d: u %d v %d count %d\n", i, TABLE[i].u, TABLE[i].v, TABLE[i].count);
	abort ();
}

/* The engine's walk of the closed outline. Checks what holds for every outline: the end mark inside the table,
 * every filled row inside the view, each row once, top to bottom, the left edge's rows the right edge's (the right
 * edge fills a count on each row the left edge filled and the end mark on the next entry, nothing past it).
 * Returns the end mark's entry. A wrongly wound outline's counts are negative; one can be -128, the end mark's own
 * value, so the end is found from the rows filled, not by looking for -128. */
static int Walk (void)
{
	int	k, end;

	for (k=0 ; k<MAXHEIGHT+1 ; k++)
		TABLE[k].u = TABLE[k].v = TABLE[k].count = SENT;
	WALK ();
	for (end=0 ; end<MAXHEIGHT+1 && TABLE[end].v != SENT ; end++)
		;
	CHECK (end < MAXHEIGHT+1);
	CHECK (end <= view_h);
	CHECK (TABLE[end].count == DS_SPAN_LIST_END);
	CHECK (end + 1 >= MAXHEIGHT+1 || TABLE[end+1].count == SENT);
	for (k=0 ; k<end ; k++)
	{
		CHECK (TABLE[k].v >= 0 && TABLE[k].v < view_h);
		CHECK (k == 0 || TABLE[k].v == TABLE[k-1].v + 1);
		CHECK (TABLE[k].count != SENT);
	}
	return end;
}

/* the walked spans drawn by the engine's drawer into a screen of exactly the view's size */
static void Draw (int end)
{
	static pixel_t	texel = 7;
	pixel_t		*screen = calloc ((size_t)view_w * view_h, 1);
	short		*zb = calloc ((size_t)view_w * view_h, sizeof (short));
	long		expect = 0, drawn = 0, i;
	int		k;

	assert (screen && zb);
	for (k=0 ; k<end && TABLE[k].count != DS_SPAN_LIST_END ; k++)		/* where the drawer stops */
		if (TABLE[k].count > 0)
		{
			CHECK (TABLE[k].u >= 0 && TABLE[k].u + TABLE[k].count <= view_w);
			expect += TABLE[k].count;
		}
	d_viewbuffer = screen;
	d_pzbuffer = zb;
	screenwidth = view_w;
	d_zwidth = view_w;
	cacheblock = &texel;
	cachewidth = 1;
	d_ziorigin = 0.5f;
	if (end > 0)
		DRAW ();
	for (i=0 ; i<(long)view_w * view_h ; i++)
		drawn += screen[i] == texel;
	CHECK (drawn == expect);
	free (screen);
	free (zb);
}

static void View (int w, int h)
{
	view_w = w;
	view_h = h;
	r_refdef.vrect.x = r_refdef.vrect.y = 0;
	r_refdef.vrect.width = w;
	r_refdef.vrect.height = h;
	r_refdef.vrectright = w;
	r_refdef.vrectbottom = h;
	r_refdef.fvrectx_adj = -0.5f;		/* r_main.c R_ViewChanged */
	r_refdef.fvrecty_adj = -0.5f;
	r_refdef.fvrectright_adj = w - 0.5f;
	r_refdef.fvrectbottom_adj = h - 0.5f;
}

/* a convex outline: n points on an ellipse, in screen clockwise order or reversed */
static int Ellipse (int n, float cu, float cv, float ru, float rv, int reversed)
{
	float	a[NPTS], t;
	int	i, j;

	for (i=0 ; i<n ; i++)
		a[i] = Rand01 () * 6.2831853f;
	for (i=1 ; i<n ; i++)
		for (j=i ; j>0 && a[j-1] > a[j] ; j--)
		{
			t = a[j]; a[j] = a[j-1]; a[j-1] = t;
		}
	for (i=0 ; i<n ; i++)
	{
		j = reversed ? n-1-i : i;
		Point (i, cu + ru * (float)cos (a[j]), cv + rv * (float)sin (a[j]));
	}
	return Close (n);
}

/* the view's own rectangle, its four corners on the view's edges (clockwise on screen, or reversed) */
static int WholeView (int reversed)
{
	float	u[4] = {-0.5f, 0, 0, -0.5f};
	float	v[4] = {-0.5f, -0.5f, 0, 0};
	int	i;

	u[1] = u[2] = view_w - 0.5f;
	v[2] = v[3] = view_h - 0.5f;
	for (i=0 ; i<4 ; i++)
		Point (i, u[reversed ? 3-i : i], v[reversed ? 3-i : i]);
	return Close (4);
}

/* both edges zigzag: from the top, each edge goes down to the last row and back up to row 0 eight times, then to the
 * bottom point */
static int Zigzag (int reversed)
{
	float	u[NPTS], v[NPTS];
	int	m = 8, n = 4*m + 2, i, j;

	u[0] = view_w / 2.0f;
	v[0] = -0.5f;
	for (j=1 ; j<=2*m ; j++)		/* the right edge, walked 1, 2, ... */
	{
		u[j] = view_w * 0.6f + j;
		v[j] = (j & 1) ? view_h - 1.0f : 0.25f;
	}
	u[2*m+1] = view_w / 2.0f;
	v[2*m+1] = view_h - 0.5f;
	for (j=1 ; j<=2*m ; j++)		/* the left edge, walked n-1, n-2, ... */
	{
		u[n-j] = view_w * 0.1f + j;
		v[n-j] = (j & 1) ? view_h - 1.0f : 0.25f;
	}
	for (i=0 ; i<n ; i++)
		Point (i, u[reversed ? (n-i) % n : i], v[reversed ? (n-i) % n : i]);
	return Close (n);
}

static long walked, compared;

/* inside the view: the same entries as the walk before A1, then drawn */
static void Same (void)
{
	int	end = Walk (), refend = RefWalk (), k;

	CHECK (end == refend);
	for (k=0 ; k<end ; k++)
		CHECK (TABLE[k].u == ref[k].u && TABLE[k].v == ref[k].v && TABLE[k].count == ref[k].count);
	Draw (end);
	compared++;
	walked++;
}

static void Run (int w, int h)
{
	int	c, n, r;
	float	ru, rv, cu, cv, d;

	View (w, h);
	/* 1. convex, inside the view: the same entries as before; the view's own rectangle fills every row */
	now = "the view's rectangle";
	for (r=0 ; r<2 ; r++)
	{
		assert (WholeView (r));
		Same ();
		CHECK (Walk () == h);
	}
	now = "a convex outline inside the view";
	for (c=0 ; c<2000 ; c++)
	{
		n = 3 + (int)(Rand01 () * 14);
		ru = 1 + Rand01 () * (w/2.0f - 1);
		rv = 1 + Rand01 () * (h/2.0f - 1);
		cu = -0.5f + ru + Rand01 () * (w - 2*ru);
		cv = -0.5f + rv + Rand01 () * (h - 2*rv);
		if (Ellipse (n, cu, cv, ru, rv, c & 1))
			Same ();
	}
	/* 2. convex, reaching up to 1.5 rows above and below the view */
	now = "a convex outline reaching past the view's top and bottom";
	for (c=0 ; c<500 ; c++)
	{
		n = 3 + (int)(Rand01 () * 14);
		d = 0.05f + Rand01 () * 1.45f;
		ru = 1 + Rand01 () * (w/2.0f - 1);
		cu = -0.5f + ru + Rand01 () * (w - 2*ru);
		if (Ellipse (n, cu, h / 2.0f - 0.5f, ru, h / 2.0f + d, c & 1))
		{
			Draw (Walk ());
			walked++;
		}
	}
	/* 3. both edges zigzag over the whole view */
	now = "a zigzag outline";
	for (r=0 ; r<2 ; r++)
	{
		assert (Zigzag (r));
		n = Walk ();
		CHECK (n == h);
		Draw (n);
		walked++;
	}
}

int main (void)
{
	Run (320, 200);
	Run (MAXWIDTH, MAXHEIGHT);
	printf ("%s: %ld outlines walked and drawn at 320 x 200 and %d x %d (a table of %d entries), %ld of them the same "
	        "entries as the walk before; every row inside the view, once, top to bottom\n",
	        KIND, walked, MAXWIDTH, MAXHEIGHT, MAXHEIGHT + 1, compared);
	return 0;
}
