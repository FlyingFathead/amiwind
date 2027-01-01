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
// r_main.c

#include "quakedef.h"
#include "r_local.h"
#include "aw_sky.h"
#include "aw_hand_models.h"
#include "aw_torch.h"
#include "aw_rcount.h"
#include "aw_npc_lod.h"
#include "aw_gallery_view.h"	/* the NPC gallery's views: one light for every still (NPC-FACE-GALLERY-RANKED-73) */

//define	PASSAGES

void		*colormap;
vec3_t		viewlightvec;
alight_t	r_viewlighting = {128, 192, viewlightvec};
float		r_time1;
int			r_numallocatededges;
qboolean	r_drawpolys;
qboolean	r_drawculledpolys;
qboolean	r_worldpolysbacktofront;
qboolean	r_recursiveaffinetriangles = false;
int			r_pixbytes = 1;
float		r_aliasuvscale = 1.0;
int			r_outofsurfaces;
int			r_outofedges;

qboolean	r_dowarp, r_dowarpold, r_viewchanged;

int			numbtofpolys;
btofpoly_t	*pbtofpolys;
mvertex_t	*r_pcurrentvertbase;

int			c_surf;
int			r_maxsurfsseen, r_maxedgesseen, r_cnumsurfs;
qboolean	r_surfsonstack;
int			r_clipflags;

byte		*r_warpbuffer __attribute__((aligned(4)));

byte		*r_stack_start;

qboolean	r_fov_greater_than_90;

//
// view origin
//
vec3_t	vup, base_vup;
vec3_t	vpn, base_vpn;
vec3_t	vright, base_vright;
vec3_t	r_origin;

//
// screen size info
//
refdef_t	r_refdef;
float		xcenter, ycenter;
float		xscale, yscale;
float		xscaleinv, yscaleinv;
float		xscaleshrink, yscaleshrink;
float		aliasxscale, aliasyscale, aliasxcenter, aliasycenter;

int		screenwidth;

float	pixelAspect;
float	screenAspect;
float	verticalFieldOfView;
float	xOrigin, yOrigin;

mplane_t	screenedge[4];

//
// refresh flags
//
int		r_framecount = 1;	// so frame counts initialized to 0 don't match
int		r_visframecount;
int		d_spanpixcount;
int		r_polycount;
int		r_drawnpolycount;
int		r_wholepolycount;

#define		VIEWMODNAME_LENGTH	256
char		viewmodname[VIEWMODNAME_LENGTH+1];
int			modcount;

int			*pfrustum_indexes[4];
int			r_frustum_indexes[4*6];

int		reinit_surfcache = 1;	// if 1, surface cache is currently empty and
								// must be reinitialized for current cache size

mleaf_t		*r_viewleaf, *r_oldviewleaf;

texture_t	*r_notexture_mip;

float		r_aliastransition, r_resfudge;

int		d_lightstylevalue[256];	// 8.8 fraction of base light value

float	dp_time1, dp_time2, db_time1, db_time2, rw_time1, rw_time2;
float	se_time1, se_time2, de_time1, de_time2, dv_time1, dv_time2;

void R_MarkLeaves (void);

cvar_t aw_drawdistance = {"aw_drawdistance","300",true};	/* FOG-300-DEFAULT-57: the universal default */
cvar_t	r_draworder = {"r_draworder","0"};
/* dbg ghostfence on/off: turbulent textures ripple (1, default) or are drawn straight and still (0); not saved. */
cvar_t	aw_ghostfence = {"aw_ghostfence","1"};
cvar_t	r_speeds = {"r_speeds","0"};
cvar_t	r_timegraph = {"r_timegraph","0"};
cvar_t	r_graphheight = {"r_graphheight","10"};
cvar_t	r_clearcolor = {"r_clearcolor","2"};
cvar_t	r_waterwarp = {"r_waterwarp","1"};
cvar_t	r_fullbright = {"r_fullbright","0"};
cvar_t	r_drawentities = {"r_drawentities","1"};
cvar_t	r_drawviewmodel = {"r_drawviewmodel","1"};
cvar_t	r_aliasstats = {"r_polymodelstats","0"};
cvar_t	r_dspeeds = {"r_dspeeds","0"};
cvar_t	r_drawflat = {"r_drawflat", "0"};
cvar_t	r_ambient = {"r_ambient", "0"};
cvar_t	r_reportsurfout = {"r_reportsurfout", "0"};
cvar_t	r_maxsurfs = {"r_maxsurfs", "0"};
cvar_t	r_numsurfs = {"r_numsurfs", "0"};
cvar_t	r_reportedgeout = {"r_reportedgeout", "0"};
cvar_t	r_maxedges = {"r_maxedges", "0"};
cvar_t	r_numedges = {"r_numedges", "0"};
cvar_t	r_aliastransbase = {"r_aliastransbase", "200"};
cvar_t	r_aliastransadj = {"r_aliastransadj", "100"};

extern cvar_t	scr_fov;

void CreatePassages (void);
void SetVisibilityByPassages (void);

/*
==================
R_InitTextures
==================
*/
void	R_InitTextures (void)
{
	int		x,y, m;
	byte	*dest;

// create a simple checkerboard texture for the default
	r_notexture_mip = Hunk_AllocName (sizeof(texture_t) + 16*16+8*8+4*4+2*2, "notexture");

	r_notexture_mip->width = r_notexture_mip->height = 16;
	r_notexture_mip->offsets[0] = sizeof(texture_t);
	r_notexture_mip->offsets[1] = r_notexture_mip->offsets[0] + 16*16;
	r_notexture_mip->offsets[2] = r_notexture_mip->offsets[1] + 8*8;
	r_notexture_mip->offsets[3] = r_notexture_mip->offsets[2] + 4*4;

	for (m=0 ; m<4 ; m++)
	{
		dest = (byte *)r_notexture_mip + r_notexture_mip->offsets[m];
		for (y=0 ; y< (16>>m) ; y++)
			for (x=0 ; x< (16>>m) ; x++)
			{
				if (  (y< (8>>m) ) ^ (x< (8>>m) ) )
					*dest++ = 0;
				else
					*dest++ = 0xff;
			}
	}
}

/*
===============
R_Init
===============
*/
extern cvar_t aw_depthslop, aw_surface_order;
extern cvar_t aw_edge_hint;		/* r_edge.c: where a new edge's search starts (PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73) */
extern cvar_t aw_emissive, aw_actor_brush_light, aw_actor_light_grid;
extern cvar_t aw_pose16;		/* r_alias.c: the posed frames' grid (ACTOR-POSED-VERTS-16BIT-72) */
extern cvar_t aw_rigidhead;		/* r_alias.c: a person's head drawn as one rigid piece (NPC-FACE-POINTS-WOBBLE-IN-IDLE-72) */
unsigned long R_AliasPoseCacheRelease (void);
/* the animation tables' map change (aw_skel_release.c sets it; NULL without the skeletal actors) */
void (*r_skel_newmap) (void);
extern cvar_t aw_span_skip;		/* r_edge.c: the spans' needless work left out (PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73) */
extern cvar_t aw_view_reject;	/* r_bsp.c: a face off one side of the view left out before its edges (HEART-CHAMBER-FPS-NO-FOG-75) */
void R_LightProbe_f (void);
void R_Init (void)
{
	int		dummy;

// get stack position so we can guess if we are going to overflow
	r_stack_start = (byte *)&dummy;

	R_InitTurb ();

	Cmd_AddCommand ("timerefresh", R_TimeRefresh_f);
	Cmd_AddCommand ("pointfile", R_ReadPointFile_f);

	AW_FarDetailSavedBefore(AW_ConfigWithout("aw_cull"));
	AW_FogInit();
    R_InitDayNight();
	Cvar_RegisterVariable (&aw_drawdistance);
	Cvar_RegisterVariable (&r_draworder);
	Cvar_RegisterVariable (&aw_ghostfence);
    Cvar_RegisterVariable (&aw_depthslop);
    Cvar_RegisterVariable (&aw_surface_order);
    Cvar_RegisterVariable (&aw_span_skip);
    Cvar_RegisterVariable (&aw_edge_hint);
    Cvar_RegisterVariable (&aw_view_reject);
	Cvar_RegisterVariable (&r_speeds);
	Cvar_RegisterVariable (&r_timegraph);
	Cvar_RegisterVariable (&r_graphheight);
	Cvar_RegisterVariable (&r_drawflat);
	Cvar_RegisterVariable (&r_ambient);
	R_InteriorLumaInit();
	Cvar_RegisterVariable (&r_clearcolor);
	Cvar_RegisterVariable (&r_waterwarp);
	Cvar_RegisterVariable (&r_fullbright);
	Cvar_RegisterVariable (&aw_emissive);
	Cvar_RegisterVariable (&aw_actor_brush_light);
	Cvar_RegisterVariable (&aw_actor_light_grid);
	Cvar_RegisterVariable (&aw_pose16);
	Cvar_RegisterVariable (&aw_rigidhead);
	Cmd_AddCommand ("aw_light_probe", R_LightProbe_f);
	Cvar_RegisterVariable (&r_drawentities);
	Cvar_RegisterVariable (&r_drawviewmodel);
	Cvar_RegisterVariable (&r_aliasstats);
	Cvar_RegisterVariable (&r_dspeeds);
	Cvar_RegisterVariable (&r_reportsurfout);
	Cvar_RegisterVariable (&r_maxsurfs);
	Cvar_RegisterVariable (&r_numsurfs);
	Cvar_RegisterVariable (&r_reportedgeout);
	Cvar_RegisterVariable (&r_maxedges);
	Cvar_RegisterVariable (&r_numedges);
	Cvar_RegisterVariable (&r_aliastransbase);
	Cvar_RegisterVariable (&r_aliastransadj);

	Cvar_SetValue ("r_maxedges", (float)NUMSTACKEDGES);
	Cvar_SetValue ("r_maxsurfs", (float)NUMSTACKSURFACES);

	view_clipplanes[0].leftedge = true;
	view_clipplanes[1].rightedge = true;
	view_clipplanes[1].leftedge = view_clipplanes[2].leftedge =
			view_clipplanes[3].leftedge = false;
	view_clipplanes[0].rightedge = view_clipplanes[2].rightedge =
			view_clipplanes[3].rightedge = false;

	r_refdef.xOrigin = XCENTERING;
	r_refdef.yOrigin = YCENTERING;

	R_InitParticles ();

// TODO: collect 386-specific code in one place
#if	id386
	Sys_MakeCodeWriteable ((long)R_EdgeCodeStart,
					     (long)R_EdgeCodeEnd - (long)R_EdgeCodeStart);
#endif	// id386

	D_Init ();
}

/*
===============
R_NewMap
===============
*/
void R_NewMap (void)
{
	int		i;
    R_SetSkyBackground(cl.worldmodel);
    AW_RenderRangesNewMap();
    R_LightGridNewMap();
    /* ACTOR-POSED-VERTS-16BIT-72: the posed frames' pool is given back at every map change and asked again at the next
     * skeletal draw (r_alias.c R_AliasPoseGrant, with its console line): a refusal holds until here, never for good */
    R_AliasPoseCacheRelease ();
    /* FAST-RAM-FALLS-ON-REPEATED-VISITS-75: then the animation tables no loaded model uses and the frames the last stay
     * did not pose (aw_skel_release.c AW_SkelNewMap): the new map's models are loaded by now (cl_parse.c) */
    if (r_skel_newmap)
        r_skel_newmap ();

// clear out efrags in case the level hasn't been reloaded
// FIXME: is this one short?
	for (i=0 ; i<cl.worldmodel->numleafs ; i++)
		cl.worldmodel->leafs[i].efrags = NULL;

	r_viewleaf = NULL;
	R_ClearParticles ();

	r_cnumsurfs = r_maxsurfs.value;

	if (r_cnumsurfs <= MINSURFACES)
		r_cnumsurfs = MINSURFACES;

	if (r_cnumsurfs > NUMSTACKSURFACES)
	{
		surfaces = Hunk_AllocName (r_cnumsurfs * sizeof(surf_t), "surfaces");
		surface_p = surfaces;
		surf_max = &surfaces[r_cnumsurfs];
		r_surfsonstack = false;
	// surface 0 doesn't really exist; it's just a dummy because index 0
	// is used to indicate no edge attached to surface
		surfaces--;
		R_SurfacePatch ();
	}
	else
	{
		r_surfsonstack = true;
	}

	r_maxedgesseen = 0;
	r_maxsurfsseen = 0;

	r_numallocatededges = r_maxedges.value;

	if (r_numallocatededges < MINEDGES)
		r_numallocatededges = MINEDGES;

	if (r_numallocatededges <= NUMSTACKEDGES)
	{
		auxedges = NULL;
	}
	else
	{
		auxedges = Hunk_AllocName (r_numallocatededges * sizeof(edge_t),
								   "edges");
	}

	r_dowarpold = false;
	r_viewchanged = false;
#ifdef PASSAGES
CreatePassages ();
#endif
}


/*
===============
R_SetVrect
===============
*/
/* DEATH-VIEW-FULL-SCREEN-79: a full view (screen.c SCR_AWFullView: photo mode, the idle orbit, a death, the hidden HUD) is
 * the whole screen at every viewsize; the setting itself is not changed */
int		r_full_view;

void R_SetVrect (vrect_t *pvrectin, vrect_t *pvrect, int lineadj)
{
	int		h;
	float	size;

	size = scr_viewsize.value > 100 ? 100 : scr_viewsize.value;
	if (cl.intermission || r_full_view)
	{
		size = 100;
		lineadj = 0;
	}
	size /= 100;

	h = pvrectin->height - lineadj;
	pvrect->width = pvrectin->width * size;
	if (pvrect->width < 96)
	{
		size = 96.0 / pvrectin->width;
		pvrect->width = 96;	// min for icons
	}
	pvrect->width &= ~7;
	pvrect->height = pvrectin->height * size;
	if (pvrect->height > pvrectin->height - lineadj)
		pvrect->height = pvrectin->height - lineadj;

	pvrect->height &= ~1;

	pvrect->x = (pvrectin->width - pvrect->width)/2;
	pvrect->y = (h - pvrect->height)/2;

	{
		if (lcd_x.value)
		{
			pvrect->y >>= 1;
			pvrect->height >>= 1;
		}
	}
}


/*
===============
R_ViewChanged

Called every time the vid structure or r_refdef changes.
Guaranteed to be called before the first refresh
===============
*/
void R_ViewChanged (vrect_t *pvrect, int lineadj, float aspect)
{
	int		i;
	float	res_scale;

	r_viewchanged = true;

	R_SetVrect (pvrect, &r_refdef.vrect, lineadj);

	r_refdef.horizontalFieldOfView = 2.0 * Q_TanRad(r_refdef.fov_x/360*M_PI);
	r_refdef.fvrectx = (float)r_refdef.vrect.x;
	r_refdef.fvrectx_adj = (float)r_refdef.vrect.x - 0.5;
	r_refdef.vrect_x_adj_shift20 = (r_refdef.vrect.x<<20) + (1<<19) - 1;
	r_refdef.fvrecty = (float)r_refdef.vrect.y;
	r_refdef.fvrecty_adj = (float)r_refdef.vrect.y - 0.5;
	r_refdef.vrectright = r_refdef.vrect.x + r_refdef.vrect.width;
	r_refdef.vrectright_adj_shift20 = (r_refdef.vrectright<<20) + (1<<19) - 1;
	r_refdef.fvrectright = (float)r_refdef.vrectright;
	r_refdef.fvrectright_adj = (float)r_refdef.vrectright - 0.5;
	r_refdef.vrectrightedge = (float)r_refdef.vrectright - 0.99;
	r_refdef.vrectbottom = r_refdef.vrect.y + r_refdef.vrect.height;
	r_refdef.fvrectbottom = (float)r_refdef.vrectbottom;
	r_refdef.fvrectbottom_adj = (float)r_refdef.vrectbottom - 0.5;

	r_refdef.aliasvrect.x = (int)(r_refdef.vrect.x * r_aliasuvscale);
	r_refdef.aliasvrect.y = (int)(r_refdef.vrect.y * r_aliasuvscale);
	r_refdef.aliasvrect.width = (int)(r_refdef.vrect.width * r_aliasuvscale);
	r_refdef.aliasvrect.height = (int)(r_refdef.vrect.height * r_aliasuvscale);
	r_refdef.aliasvrectright = r_refdef.aliasvrect.x +
			r_refdef.aliasvrect.width;
	r_refdef.aliasvrectbottom = r_refdef.aliasvrect.y +
			r_refdef.aliasvrect.height;

	pixelAspect = aspect;
	xOrigin = r_refdef.xOrigin;
	yOrigin = r_refdef.yOrigin;

	screenAspect = r_refdef.vrect.width*pixelAspect /
			r_refdef.vrect.height;
// 320*200 1.0 pixelAspect = 1.6 screenAspect
// 320*240 1.0 pixelAspect = 1.3333 screenAspect
// proper 320*200 pixelAspect = 0.8333333

	verticalFieldOfView = r_refdef.horizontalFieldOfView / screenAspect;

// values for perspective projection
// if math were exact, the values would range from 0.5 to to range+0.5
// hopefully they wll be in the 0.000001 to range+.999999 and truncate
// the polygon rasterization will never render in the first row or column
// but will definately render in the [range] row and column, so adjust the
// buffer origin to get an exact edge to edge fill
	xcenter = ((float)r_refdef.vrect.width * XCENTERING) +
			r_refdef.vrect.x - 0.5;
	aliasxcenter = xcenter * r_aliasuvscale;
	ycenter = ((float)r_refdef.vrect.height * YCENTERING) +
			r_refdef.vrect.y - 0.5;
	aliasycenter = ycenter * r_aliasuvscale;

	xscale = r_refdef.vrect.width / r_refdef.horizontalFieldOfView;
	aliasxscale = xscale * r_aliasuvscale;
	xscaleinv = 1.0 / xscale;
	yscale = xscale * pixelAspect;
	aliasyscale = yscale * r_aliasuvscale;
	yscaleinv = 1.0 / yscale;
	xscaleshrink = (r_refdef.vrect.width-6)/r_refdef.horizontalFieldOfView;
	yscaleshrink = xscaleshrink*pixelAspect;

// left side clip
	screenedge[0].normal[0] = -1.0 / (xOrigin*r_refdef.horizontalFieldOfView);
	screenedge[0].normal[1] = 0;
	screenedge[0].normal[2] = 1;
	screenedge[0].type = PLANE_ANYZ;

// right side clip
	screenedge[1].normal[0] =
			1.0 / ((1.0-xOrigin)*r_refdef.horizontalFieldOfView);
	screenedge[1].normal[1] = 0;
	screenedge[1].normal[2] = 1;
	screenedge[1].type = PLANE_ANYZ;

// top side clip
	screenedge[2].normal[0] = 0;
	screenedge[2].normal[1] = -1.0 / (yOrigin*verticalFieldOfView);
	screenedge[2].normal[2] = 1;
	screenedge[2].type = PLANE_ANYZ;

// bottom side clip
	screenedge[3].normal[0] = 0;
	screenedge[3].normal[1] = 1.0 / ((1.0-yOrigin)*verticalFieldOfView);
	screenedge[3].normal[2] = 1;
	screenedge[3].type = PLANE_ANYZ;

	for (i=0 ; i<4 ; i++)
		VectorNormalize (screenedge[i].normal);

	res_scale = sqrt ((double)(r_refdef.vrect.width * r_refdef.vrect.height) /
			          (320.0 * 152.0)) *
			(2.0 / r_refdef.horizontalFieldOfView);
	r_aliastransition = r_aliastransbase.value * res_scale;
	r_resfudge = r_aliastransadj.value * res_scale;

	if (scr_fov.value <= 90.0)
		r_fov_greater_than_90 = false;
	else
		r_fov_greater_than_90 = true;

// TODO: collect 386-specific code in one place
#if	id386
	if (r_pixbytes == 1)
	{
		Sys_MakeCodeWriteable ((long)R_Surf8Start,
						     (long)R_Surf8End - (long)R_Surf8Start);
		colormap = vid.colormap;
		R_Surf8Patch ();
	}
	else
	{
		Sys_MakeCodeWriteable ((long)R_Surf16Start,
						     (long)R_Surf16End - (long)R_Surf16Start);
		colormap = vid.colormap16;
		R_Surf16Patch ();
	}
#endif	// id386

	D_ViewChanged ();
}


/*
===============
R_MarkLeaves
===============
*/
void R_MarkLeaves (void)
{
	byte	*vis;
	mnode_t	*node;
	int		i;

	if (r_oldviewleaf == r_viewleaf)
		return;

	r_visframecount++;
	r_oldviewleaf = r_viewleaf;

	vis = Mod_LeafPVS (r_viewleaf, cl.worldmodel);

	for (i=0 ; i<cl.worldmodel->numleafs ; i++)
	{
		if (vis[i>>3] & (1<<(i&7)))
		{
			node = (mnode_t *)&cl.worldmodel->leafs[i+1];
			do
			{
				if (node->visframe == r_visframecount)
					break;
				node->visframe = r_visframecount;
				node = node->parent;
			} while (node);
		}
	}
}


/*
=============
R_DrawEntitiesOnList
=============
*/
int (*aw_fall_far_event)(int edict);   /* aw_fall.c sets it (none in the native tests) */
int (*aw_gallery_view_light)(void);    /* aw_gallery.c sets it (aw_gallery_view.h; none in the native tests) */
/* dbg drawlist (aw_view.c sets it; none in the native tests): the frame's draw list written out after its entities were
 * drawn, when it was asked for this frame (WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73) */
void (*aw_drawlist_hook)(void);
static int r_far_event_pass, r_far_event_pending;
void R_DrawEntitiesOnList (void)
{
	int			i, j;
	int			lnum;
	alight_t	lighting;
// FIXME: remove and do real lighting
	float		lightvec[3] = {-1, 0, 0};
	vec3_t		dist;
	float		add;

	if (!r_drawentities.value)
		return;

	if (!r_far_event_pass)
	{
		AW_RC_ADD (RC_ENTITIES, cl_numvisedicts);
		AW_NpcLodFrame ();
		AW_RC_ADD (RC_LOD_SLOTS, AW_NpcLodResident (NULL));
	}
	for (i=0 ; i<cl_numvisedicts ; i++)
	{
		currententity = AW_GuardTorchEntity(cl_visedicts[i]);
        if(!currententity)continue;
        /* SCRIPTED-EVENT-PAST-DRAW-DISTANCE-62: a live far event's actor is drawn only in the pass after the fog,
         * with no far-plane test; every other entity only in the first pass */
        if(aw_fall_far_event && currententity->model->type==mod_alias && currententity>=cl_entities && currententity<cl_entities+MAX_EDICTS &&
           aw_fall_far_event((int)(currententity-cl_entities))){
            if(!r_far_event_pass){r_far_event_pending=1;continue;}
        }else{
            if(r_far_event_pass)continue;
            if(!AW_ModelVisible(currententity->origin,currententity->model->radius * R_SpriteEntityScale(currententity)))continue;
        }

		if (currententity == &cl_entities[cl.viewentity])
			continue;	// don't draw the player

		switch (currententity->model->type)
		{
		case mod_sprite:
			VectorCopy (currententity->origin, r_entorigin);
			VectorSubtract (r_origin, r_entorigin, modelorg);
			R_DrawSprite ();
			AW_RC_ADD (RC_SPRITES, 1);
			break;

		case mod_alias:
		{
			/* Near/far NPC models (aw_npc_lod.c): a render-only swap for
			 * this draw; the entity keeps its own model and frame. A turned
			 * NPC's werewolf body is drawn at its race's size (the swap's
			 * scale, WEREWOLF-RACE-SCALE-68): its own scale put back too. */
			model_t	*own = currententity->model;
			int		own_effects = currententity->effects;
			float	own_scale = currententity->aw_sprite_scale;
			float	own_zscale = currententity->aw_alias_zscale;
			currententity->model = AW_NpcLodModel (currententity);
			VectorCopy (currententity->origin, r_entorigin);
			VectorSubtract (r_origin, r_entorigin, modelorg);

		// see if the bounding box lets us trivially reject, also sets
		// trivial accept status
			if (R_AliasCheckBBox ())
			{
				if (currententity->model != own)
				{
					if (!strncmp (currententity->model->name, "progs/l0/", 9))
						AW_RC_ADD (RC_LOD_NEAR, 1);
					else
						AW_RC_ADD (RC_LOD_COARSE, 1);
				}
				j = R_ActorLight (currententity, 1);

				lighting.ambientlight = j;
				lighting.shadelight = j;

				lighting.plightvec = lightvec;

			/* Preserve the classic static-light baseline, including maps with
			 * no lightdata (R_LightPoint returns 255), before adding local
			 * lights. Clamping afterwards erased every torch on those maps. */
				if (lighting.ambientlight > 128)
					lighting.ambientlight = 128;
				if (lighting.ambientlight + lighting.shadelight > 192)
					lighting.shadelight = 192 - lighting.ambientlight;

				for (lnum=0 ; lnum<MAX_DLIGHTS ; lnum++)
				{
					if (cl_dlights[lnum].die >= cl.time)
					{
						VectorSubtract (currententity->origin,
										cl_dlights[lnum].origin,
										dist);
						add = (cl_dlights[lnum].radius - Length(dist))*
                            AW_TorchLightGain(cl_dlights[lnum].key,cl_dlights[lnum].radius,0);

						if (add > 0 && isfinite(add))
						{
							if (add >= 255 - lighting.ambientlight)
								lighting.ambientlight = 255;
							else
								lighting.ambientlight += add;
						}
					}
				}

			/* NIGHT-EYE-DETECT-NO-EFFECT-71: the player's Night Eye light on the model too, added as a local
			 * light's (aw_sky.h r_night_eye; 0 changes nothing) */
				if (r_night_eye > 0)
				{
					if (r_night_eye >= 255 - lighting.ambientlight)
						lighting.ambientlight = 255;
					else
						lighting.ambientlight += r_night_eye;
				}

			/* Stay inside the alias renderer's 0..255 brightness range.
			 * This never changes an actor without a positive local light. */
				if (lighting.ambientlight + lighting.shadelight > 255)
					lighting.shadelight = 255 - lighting.ambientlight;

			/* NPC-FACE-GALLERY-RANKED-73: while the NPC gallery shows a view for stills (dbg npcgallery view, aw_gallery.c
			 * sets the hook), every model in its room is lit the same, whatever the camera, the player's lights or Night
			 * Eye: the room clamp's own top, from the fixed light direction (aw_gallery_view.h) */
				if (aw_gallery_view_light && aw_gallery_view_light ())
				{
					lighting.ambientlight = AW_GVIEW_AMBIENT;
					lighting.shadelight = AW_GVIEW_SHADE;
				}

                /* The isolated inspection plane promises steady daylight.
                 * Rest-mesh exports do not yet carry animated vertex normals;
                 * the world-light clamp otherwise makes every face half dark. */
                if(AW_GalleryActive() && !AW_TorchTestActive() && !strncmp(currententity->model->name,"gallery/",8)) {
                    lighting.ambientlight=200;
                    lighting.shadelight=0;
                }

				R_AliasDrawModel (&lighting);
			}
			currententity->model = own;
			currententity->effects = own_effects;
			currententity->aw_sprite_scale = own_scale;
			currententity->aw_alias_zscale = own_zscale;
			break;
		}

		default:
			break;
		}
	}
}

/*
=============
R_DrawViewModel
=============
*/
/* FP-FOREARMS-BELOW-VIEW-61: the first-person model (arms, weapon, torch, held light and their flames) drawn with its
 * own vertical field of view (view.c V_FP_FOV, 60 as OpenMW 0.51; aw_fp_view 0 = the world's): only the projection's
 * scales change, the centre, the clipping (in screen space, r_alias.c) and the depth stay the world's. ON 1 sets them,
 * 0 puts the world's back; nested or unmatched calls do nothing. One tangent a frame. */
void R_FirstPersonProjection (int on)
{
    static float saved[6];
    static int active;
    float k;
    if (on && !active)
    {
        if (aw_fp_view.value == 0)
            return;
        k = V_FirstPersonScale (Q_TanRad ((float)(V_FP_FOV * M_PI / 360)),
                                r_refdef.vrect.height * .5f, yscale);
        if (k == 1)
            return;
        saved[0] = xscale; saved[1] = yscale; saved[2] = xscaleinv; saved[3] = yscaleinv;
        saved[4] = aliasxscale; saved[5] = aliasyscale;
        xscale *= k; yscale *= k; xscaleinv /= k; yscaleinv /= k; aliasxscale *= k; aliasyscale *= k;
        active = 1;
    }
    else if (!on && active)
    {
        xscale = saved[0]; yscale = saved[1]; xscaleinv = saved[2]; yscaleinv = saved[3];
        aliasxscale = saved[4]; aliasyscale = saved[5];
        active = 0;
    }
}
/* aw_view.c: third person hides the first-person hands, weapon and torch (as GLQuake's chase_active). */
int (*aw_view_hide_hands)(void);
/* aw_view.c: the further parts of the first-person arms drawn this frame (I from 1), NULL after the last (and in
 * fixtures without it). */
struct model_s *(*aw_view_hand_part)(int i);
void R_DrawViewModel (void)
{
    entity_t saved_view;
    entity_t *saved_current;
// FIXME: remove and do real lighting
	float		lightvec[3] = {-1, 0, 0};
	int			j;
	int			lnum;
	vec3_t		dist;
	float		add;
	dlight_t	*dl;

	if (!r_drawviewmodel.value || r_fov_greater_than_90)
		return;

	if (cl.items & IT_INVISIBILITY)
		return;

	if (cl.stats[STAT_HEALTH] <= 0)
		return;

	if (aw_view_hide_hands && aw_view_hide_hands ())
		return;

	currententity = &cl.viewent;
	if (!currententity->model)
		return;

#if AMIWIND_SPRITE_HANDS
    AW_TorchViewModel();AW_HandSpritesDraw();return;
#endif
    /* Resolve the optional current appearance before loading a legacy torch.
     * Other frames/equipment remain ordinary cache-reloadable model metadata. */
    if(!AW_HandBlockApply() && !AW_HandModelsApply())AW_TorchViewModel();
	VectorCopy (currententity->origin, r_entorigin);
	VectorSubtract (r_origin, r_entorigin, modelorg);

	VectorCopy (vup, viewlightvec);
	VectorInverse (viewlightvec);

	j = R_ActorLight (currententity, 0);

	if (j < 64)
		j = 64;		// allways give some light on gun
	r_viewlighting.ambientlight = j;
	r_viewlighting.shadelight = j;

// add dynamic lights
	for (lnum=0 ; lnum<MAX_DLIGHTS ; lnum++)
	{
		float dist_sq, radius_sq;

		dl = &cl_dlights[lnum];
		if (!dl->radius)
			continue;
		if (dl->die < cl.time)
			continue;

		VectorSubtract (currententity->origin, dl->origin, dist);

		// Use squared distance to avoid expensive sqrt when possible
		dist_sq = dist[0]*dist[0] + dist[1]*dist[1] + dist[2]*dist[2];
		radius_sq = dl->radius * dl->radius;

		if (dist_sq < radius_sq) {
			add = (dl->radius - sqrt(dist_sq))*AW_TorchLightGain(dl->key,dl->radius,0);
			r_viewlighting.ambientlight += add;
		}
	}
	/* NIGHT-EYE-DETECT-NO-EFFECT-71: the player's Night Eye light on the hands, as a local light's (aw_sky.h) */
	r_viewlighting.ambientlight += r_night_eye;

// clamp lighting so it doesn't overbright as much
	if (r_viewlighting.ambientlight > 128)
		r_viewlighting.ambientlight = 128;
	if (r_viewlighting.ambientlight + r_viewlighting.shadelight > 192)
		r_viewlighting.shadelight = 192 - r_viewlighting.ambientlight;

	r_viewlighting.plightvec = lightvec;

#ifdef QUAKE2
	cl.light_level = r_viewlighting.ambientlight;
#endif

	R_AliasDrawModel (&r_viewlighting);
    /* Draw actual equipped equipment through cl.viewent too: the inherited
     * alias renderer gives this entity its viewmodel depth scale. Restore all
     * shared entity state before returning to the rest of the renderer. */
    saved_view=cl.viewent;saved_current=currententity;
    /* The first-person arms from parts (aw_view.c, PLAYER-GEAR-VISUAL-59): the further parts at the first one's
     * frame and place; the bones are posed once for all of them (r_alias.c). */
    if(aw_view_hand_part){
        int part;struct model_s *m;
        for(part=1;;part++){
            cl.viewent=saved_view;
            if(!(m=aw_view_hand_part(part)))break;
            cl.viewent.model=m;currententity=&cl.viewent;
            R_AliasDrawModel(&r_viewlighting);
        }
        cl.viewent=saved_view;currententity=&cl.viewent;
    }
    if(AW_HandBlockItemApply()){
        currententity=&cl.viewent;
        VectorCopy(currententity->origin,r_entorigin);
        VectorSubtract(r_origin,r_entorigin,modelorg);
        R_AliasDrawModel(&r_viewlighting);
    }
    cl.viewent=saved_view;
    /* The equipped weapon on the stance arms' Weapon Bone tag (PLAYER-GEAR-VISUAL-59): one alias, only while armed. */
    if(AW_HandWeaponItemApply()){
        currententity=&cl.viewent;
        VectorCopy(currententity->origin,r_entorigin);
        VectorSubtract(r_origin,r_entorigin,modelorg);
        R_AliasDrawModel(&r_viewlighting);
    }
    cl.viewent=saved_view;
    /* A held candle, candlestick or lantern on the arms' shield bone (HELD-LIGHT-OWN-MODEL-61): one alias. */
    if(AW_HandLightItemApply()){
        currententity=&cl.viewent;
        VectorCopy(currententity->origin,r_entorigin);
        VectorSubtract(r_origin,r_entorigin,modelorg);
        R_AliasDrawModel(&r_viewlighting);
    }
    cl.viewent=saved_view;currententity=saved_current;
    VectorCopy(currententity->origin,r_entorigin);
    VectorSubtract(r_origin,r_entorigin,modelorg);
}


/*
=============
R_BmodelCheckBBox
=============
*/
int R_BmodelCheckBBox (model_t *clmodel, float *minmaxs)
{
	int			i, *pindex, clipflags;
	vec3_t		acceptpt, rejectpt;
	double		d;

	clipflags = 0;

	if (currententity->angles[0] || currententity->angles[1]
		|| currententity->angles[2])
	{
		for (i=0 ; i<4 ; i++)
		{
			d = DotProduct (currententity->origin, view_clipplanes[i].normal);
			d -= view_clipplanes[i].dist;

			if (d <= -clmodel->radius)
				return BMODEL_FULLY_CLIPPED;

			if (d <= clmodel->radius)
				clipflags |= (1<<i);
		}
	}
	else
	{
		for (i=0 ; i<4 ; i++)
		{
		// generate accept and reject points
		// FIXME: do with fast look-ups or integer tests based on the sign bit
		// of the floating point values

			pindex = pfrustum_indexes[i];

			rejectpt[0] = minmaxs[pindex[0]];
			rejectpt[1] = minmaxs[pindex[1]];
			rejectpt[2] = minmaxs[pindex[2]];

			d = DotProduct (rejectpt, view_clipplanes[i].normal);
			d -= view_clipplanes[i].dist;

			if (d <= 0)
				return BMODEL_FULLY_CLIPPED;

			acceptpt[0] = minmaxs[pindex[3+0]];
			acceptpt[1] = minmaxs[pindex[3+1]];
			acceptpt[2] = minmaxs[pindex[3+2]];

			d = DotProduct (acceptpt, view_clipplanes[i].normal);
			d -= view_clipplanes[i].dist;

			if (d <= 0)
				clipflags |= (1<<i);
		}
	}

	return clipflags;
}


/* dbg rprof: world leaves (non-solid) the entity box r_emins/r_emaxs touches
 * below node, and how many of them are in the current PVS and draw range. */
static void R_RProfCountLeaves (mnode_t *node, int *leaves, int *visible)
{
	int sides;

	while (node->contents >= 0)
	{
		sides = BOX_ON_PLANE_SIDE(r_emins, r_emaxs, node->plane);
		if (sides == 3)
			R_RProfCountLeaves (node->children[1], leaves, visible);
		node = node->children[sides & 1 ? 0 : 1];
	}
	if (node->contents == CONTENTS_SOLID)
		return;
	(*leaves)++;
	if (node->visframe == r_visframecount && AW_NodeVisible(node->minmaxs))
		(*visible)++;
}

/*
=============
R_DrawBEntitiesOnList
=============
*/
void R_DrawBEntitiesOnList (void)
{
	int			i, j, clipflags, range_pass, far_result;
    model_t range_view;
	vec3_t		oldorigin;
	model_t		*clmodel;
	float		minmaxs[6];
	unsigned long	rp_t0, rp_t1;
	long		rp_front = 0, rp_sent = 0;
	int		rp_leaves, rp_visible;

	if (!r_drawentities.value)
		return;

	VectorCopy (modelorg, oldorigin);
	insubmodel = true;
	r_dlightframecount = r_framecount;

	for (i=0 ; i<cl_numvisedicts ; i++)
	{
		currententity = cl_visedicts[i];


		switch (currententity->model->type)
		{
		case mod_brush:

			/* aw_fog.c: a placement of a long structure is cut on the
			 * structure's box (aw_cull + 16; chim_cuts.c sets the box). */
			AW_FarGroup(currententity->aw_cut_box);
			for(range_pass=-1;;range_pass++){
                if(range_pass<0)clmodel=currententity->model;
                else {
                    if(!AW_RenderRangeView(currententity,range_pass,&range_view))break;
                    clmodel=&range_view;
                }
            AW_RC(RC_BM_PASSES);
            if(!AW_PassVisible(currententity->origin,clmodel->radius))break;
            AW_RC(RC_BM_VISIBLE);

		// see if the bounding box lets us trivially reject, also sets
		// trivial accept status
			for (j=0 ; j<3 ; j++)
			{
				minmaxs[j] = currententity->origin[j] +
						clmodel->mins[j];
				minmaxs[3+j] = currententity->origin[j] +
						clmodel->maxs[j];
			}

            if(currententity->angles[0] || currententity->angles[1] || currententity->angles[2])
                for(j=0;j<3;j++){minmaxs[j]=currententity->origin[j]-clmodel->radius;minmaxs[3+j]=currententity->origin[j]+clmodel->radius;}
            /* aw_fog.c: the fog-exact far test (the same picture) and the
             * detail options of aw_cull; each render-range pass on its own box. */
            far_result=AW_BrushPassFar(currententity->origin,clmodel->radius,minmaxs);
            if(far_result==AW_FAR_SKIP){AW_RC(RC_FAR_FOG_MODELS);continue;}
            if(far_result==AW_FAR_SIZE){AW_RC(RC_FAR_SIZE);continue;}
			clipflags = R_BmodelCheckBBox (clmodel, minmaxs);

			if (clipflags != BMODEL_FULLY_CLIPPED)
			{
				AW_RC(RC_BM_INVIEW);
				rp_leaves = rp_visible = 0;
				if (aw_rprof_on)
				{
					rp_front = AW_RC_GET(RC_BF_FRONT);
					rp_sent = AW_RC_GET(RC_FRAGMENTS) + AW_RC_GET(RC_LEAF_FACES);
				}
				AW_RP_BEGIN(rp_t0);
				VectorCopy (currententity->origin, r_entorigin);
				VectorSubtract (r_origin, r_entorigin, modelorg);
			// FIXME: is this needed?
				VectorCopy (modelorg, r_worldmodelorg);

				r_pcurrentvertbase = clmodel->vertexes;

			// FIXME: stop transforming twice
				R_RotateBmodel ();

            /* Mesh collision nodes need not contain the visible faces and
             * their root may be a negative leaf index. Light the model's
             * actual surface range after setting its local transform. */
            R_MarkBrushLights(clmodel);
            aw_far_faces=0;
            if((far_result&15)==AW_FAR_FACES)AW_FarPassBegin(far_result);

			// if the driver wants polygons, deliver those. Z-buffering is on
			// at this point, so no clipping to the world tree is needed, just
			// frustum clipping
				if (r_drawpolys | r_drawculledpolys)
				{
					R_ZDrawSubmodelPolys (clmodel);
				}
				else
				{
					r_pefragtopnode = NULL;

					for (j=0 ; j<3 ; j++)
					{
						r_emins[j] = minmaxs[j];
						r_emaxs[j] = minmaxs[3+j];
					}

					R_SplitEntityOnNode2 (cl.worldmodel->nodes);

					if (r_pefragtopnode)
					{
						currententity->topnode = r_pefragtopnode;

						if (aw_rprof_on)
							R_RProfCountLeaves (r_pefragtopnode, &rp_leaves, &rp_visible);
						if (r_pefragtopnode->contents >= 0)
						{
						// not a leaf; has to be clipped to the world BSP
							r_clipflags = clipflags;
							AW_RC(RC_BM_CLIPPED);
							R_DrawSolidClippedSubmodelPolygo (clmodel);
						}
						else
						{
						// falls entirely in one leaf, so we just put all the
						// edges in the edge list and let 1/z sorting handle
						// drawing order
							AW_RC(RC_BM_ONELEAF);
							AW_RP_BEGIN(rp_t1);
							R_DrawSubmodelPolygons (clmodel, clipflags);
							AW_RP_END(RP_ONELEAF, rp_t1);
						}

						currententity->topnode = NULL;
					}
				}

			// put back world rotation and frustum clipping
			// FIXME: R_RotateBmodel should just work off base_vxx
				VectorCopy (base_vpn, vpn);
				VectorCopy (base_vup, vup);
				VectorCopy (base_vright, vright);
				VectorCopy (base_modelorg, modelorg);
				VectorCopy (oldorigin, modelorg);
				R_TransformFrustum ();
				aw_far_faces=0;
				AW_RP_END(RP_PASS, rp_t0);
				if (aw_rprof_on)
					AW_RProfModel (currententity->origin, clmodel->radius,
						AW_RC_GET(RC_BF_FRONT) - rp_front,
						AW_RC_GET(RC_FRAGMENTS) + AW_RC_GET(RC_LEAF_FACES) - rp_sent,
						rp_leaves, rp_visible);
			}

            } /* common model followed by placement-specific pool ranges */
			break;

		default:
			break;
		}
	}

	insubmodel = false;
}


/*
================
R_EdgeDrawing
================
*/
/* d_fence.c sets both (D_FenceInit); host tests of this file link without it */
void (*r_fence_begin) (void), (*r_fence_draw) (void);

/* TREE-VIEW-FLOAT-38: aw_debug.c sets it to chim_room.c ChimRoom_FloraGround (NULL in the host tests of this file).
 * For a placed brush model ENT: 1 when its model has a flora name by the builder's rule (a rock or a plant), 0 any other
 * name, -1 not known yet (its name is read in a later FRAME: only a few are read a frame) or not a CHIM placement. */
int (*r_flora_ground) (entity_t *ent, int frame);
/* the marked cards' bases a frame keeps to test the placed models against; with more in view every one is asked */
#define FLORA_BASES 16

/* R_RenderWorld has collected the visible entities before the edge scan. 1 when a card the builder marked is in view:
 * the land mask is kept this frame (d_sprite.c). TREE-VIEW-FLOAT-38: a marked card's base tests depth the push behind
 * its plane, so a placed rock or plant standing just behind the card cut holes through the trunk's foot; the mask held
 * only the world (the grafted terrain), and with the base storing its plane's depth the fog drew those holes (the
 * rock's own, farther depth) paler than the trunk around them. Now every placed brush model not asked yet whose box
 * meets a visible marked card's base
 * box (r_sprite.c R_FloraBaseBox) is asked once: ground (AW_FLORA_GROUND: d_edge.c draws it into the mask, and the
 * base hides it where it stands behind the plane, as it hides the ground) or not (AW_FLORA_STANDS: a wall still cuts
 * the base, SEYDA-WALL-SHAPE-31). The answer stays on the entity. Not static: tests/aga_flora_ground_frame_test.c. */
int R_NeedsFloraLand (void);
int R_NeedsFloraLand (void)
{
    float base[FLORA_BASES][6], lo[3], hi[3];
    int i, j, k, bases = 0, every = 0, marked = 0, turned, ground;
    entity_t *e;
    model_t *m;
    if (r_drawpolys || r_drawculledpolys || aw_flora_push_mode != AW_FLORA_PUSH_MARKED)
        return 0;
    for (i = 0; i < cl_numvisedicts; ++i)
    {
        e = cl_visedicts[i];
        if (e->aw_flora != 2)
            continue;
        marked = 1;
        if (!r_flora_ground || every)
            continue;
        if (bases == FLORA_BASES)
            every = 1;
        else if (R_FloraBaseBox (e, base[bases], base[bases] + 3))
            bases++;
    }
    if (!marked || !r_flora_ground || (!bases && !every))
        return marked;
    for (i = 0; i < cl_numvisedicts; ++i)
    {
        e = cl_visedicts[i];
        m = e->model;
        if (e->aw_flora || !m || m->type != mod_brush)
            continue;
        /* its box as R_DrawBEntitiesOnList takes it */
        turned = e->angles[0] || e->angles[1] || e->angles[2];
        for (k = 0; k < 3; ++k)
        {
            lo[k] = e->origin[k] + (turned ? -m->radius : m->mins[k]);
            hi[k] = e->origin[k] + (turned ? m->radius : m->maxs[k]);
        }
        for (j = 0; j < bases && !every; ++j)
        {
            for (k = 0; k < 3 && lo[k] <= base[j][3+k] && hi[k] >= base[j][k]; ++k)
                ;
            if (k == 3)
                break;
        }
        if (!every && j == bases)
            continue;
        ground = r_flora_ground (e, r_framecount);
        if (ground >= 0)
            e->aw_flora = ground ? AW_FLORA_GROUND : AW_FLORA_STANDS;
    }
    return 1;
}

void R_EdgeDrawing (void)
{
	edge_t	ledges[NUMSTACKEDGES +
				((CACHE_SIZE - 1) / sizeof(edge_t)) + 1];
	surf_t	lsurfs[NUMSTACKSURFACES +
				((CACHE_SIZE - 1) / sizeof(surf_t)) + 1];
	double	t0;

	if (auxedges)
	{
		r_edges = auxedges;
	}
	else
	{
		r_edges =  (edge_t *)
				(((long)&ledges[0] + CACHE_SIZE - 1) & ~(CACHE_SIZE - 1));
	}

	if (r_surfsonstack)
	{
		surfaces =  (surf_t *)
				(((long)&lsurfs[0] + CACHE_SIZE - 1) & ~(CACHE_SIZE - 1));
		surf_max = &surfaces[r_cnumsurfs];
	// surface 0 doesn't really exist; it's just a dummy because index 0
	// is used to indicate no edge attached to surface
		surfaces--;
		R_SurfacePatch ();
	}

	R_BeginEdgeFrame ();
	if (r_fence_begin)
		r_fence_begin ();	/* see-through faces: an empty list, the cache state of aw_fence */

	if (r_dspeeds.value)
	{
		rw_time1 = Sys_FloatTime ();
	}

	AW_RT_BEGIN(t0);
	R_RenderWorld ();
	AW_RT_END(RT_WORLD, t0);
    D_FloraLandBegin (R_NeedsFloraLand ());

	if (r_drawculledpolys)
		R_ScanEdges ();

// only the world can be drawn back to front with no z reads or compares, just
// z writes, so have the driver turn z compares on now
	D_TurnZOn ();

	if (r_dspeeds.value)
	{
		rw_time2 = Sys_FloatTime ();
		db_time1 = rw_time2;
	}

	AW_RT_BEGIN(t0);
	R_DrawBEntitiesOnList ();
	AW_RT_END(RT_BMODELS, t0);

	if (r_dspeeds.value)
	{
		db_time2 = Sys_FloatTime ();
		se_time1 = db_time2;
	}

	if (!r_dspeeds.value)
	{
		VID_UnlockBuffer ();
		S_ExtraUpdate ();	// don't let sound get messed up if going slow
		VID_LockBuffer ();
	}

	if (!(r_drawpolys | r_drawculledpolys))
	{
		AW_RT_BEGIN(t0);
		R_ScanEdges ();
		AW_RT_END(RT_SCAN, t0);
	}
}


/*
================
R_RenderView

r_refdef must be set before the first call
================
*/
void R_RenderView_ (void)
{
	byte	warpbuffer[WARP_WIDTH * WARP_HEIGHT];
	double	view_t0, t0;

	AW_RT_BEGIN(view_t0);
	r_warpbuffer = warpbuffer;

	if (r_timegraph.value || r_speeds.value || r_dspeeds.value)
		r_time1 = Sys_FloatTime ();

	R_SetupFrame ();
    AW_CullBegin();

#ifdef PASSAGES
SetVisibilityByPassages ();
#else
	R_MarkLeaves ();	// done here so we know if we're in water
#endif

// make FDIV fast. This reduces timing precision after we've been running for a
// while, so we don't do it globally.  This also sets chop mode, and we do it
// here so that setup stuff like the refresh area calculations match what's
// done in screen.c
	Sys_LowFPPrecision ();

	if (!cl_entities[0].model || !cl.worldmodel)
		Sys_Error ("R_RenderView: NULL worldmodel");

	if (!r_dspeeds.value)
	{
		VID_UnlockBuffer ();
		S_ExtraUpdate ();	// don't let sound get messed up if going slow
		VID_LockBuffer ();
	}

	AW_Mark(0); R_EdgeDrawing (); AW_EndMark(0);

	if (!r_dspeeds.value)
	{
		VID_UnlockBuffer ();
		S_ExtraUpdate ();	// don't let sound get messed up if going slow
		VID_LockBuffer ();
	}

	if (r_dspeeds.value)
	{
		se_time2 = Sys_FloatTime ();
		de_time1 = se_time2;
	}

	/* see-through faces after the opaque world wrote its z, before models and sprites test it (d_fence.c) */
	if (r_fence_draw)
		r_fence_draw ();

	AW_RT_BEGIN(t0);
	AW_Mark(1); R_DrawEntitiesOnList (); AW_EndMark(1);
	AW_RT_END(RT_ALIAS, t0);
	if (aw_drawlist_hook)
		aw_drawlist_hook ();	/* dbg drawlist: the list as drawn, when asked for */

	if (r_dspeeds.value)
	{
		de_time2 = Sys_FloatTime ();
		dv_time1 = de_time2;
	}

	/* First-person presentation follows world fog, below. */

	if (r_dspeeds.value)
	{
		dv_time2 = Sys_FloatTime ();
		dp_time1 = Sys_FloatTime ();
	}

	R_DrawParticles ();

	if (r_dspeeds.value)
		dp_time2 = Sys_FloatTime ();

	{ double fog_t0; AW_RT_BEGIN(fog_t0); AW_FogDraw(); AW_RT_END(RT_FOG, fog_t0); }
	/* SCRIPTED-EVENT-PAST-DRAW-DISTANCE-62: a live far event's actor over the fog, against the z-buffer as drawn */
	if (r_far_event_pending)
	{
		r_far_event_pass = 1; R_DrawEntitiesOnList (); r_far_event_pass = 0; r_far_event_pending = 0;
	}
    AW_GuardTorchDraw(); /* Same world camera/depth, before hands and water warp. */
    AW_StaticFlamesDraw();
    AW_LavaEmbersDraw();
    { double hands_t0; AW_RT_BEGIN(hands_t0); AW_Mark(4);R_FirstPersonProjection(1);R_DrawViewModel();R_FirstPersonProjection(0);AW_EndMark(4); AW_RT_END(RT_HANDS, hands_t0); }
	if (r_dowarp)
		D_WarpScreen ();

	V_SetContentsColor (r_viewleaf->contents);

	if (r_timegraph.value)
		R_TimeGraph ();

	if (r_aliasstats.value)
		R_PrintAliasStats ();

	if (r_speeds.value)
		R_PrintTimes ();

	if (r_dspeeds.value)
		R_PrintDSpeeds ();

	if (r_reportsurfout.value && r_outofsurfaces)
		Con_Printf ("Short %d surfaces\n", r_outofsurfaces);

	if (r_reportedgeout.value && r_outofedges)
		Con_Printf ("Short roughly %d edges\n", r_outofedges * 2 / 3);

// back to high floating-point precision
	Sys_HighFPPrecision ();
	AW_RT_END(RT_VIEW, view_t0);
}

void R_RenderView (void)
{
	int		dummy;
	int		delta;
	int		listed;
	static float	emissive_seen = -1;

	if (aw_emissive.value != emissive_seen)
	{	// cached surfaces hold the old lighting
		emissive_seen = aw_emissive.value;
		D_FlushCaches ();
	}

	delta = (byte *)&dummy - r_stack_start;
	if (delta < -10000 || delta > 10000)
		Sys_Error ("R_RenderView: called without enough stack");

	if ( Hunk_LowMark() & 3 )
		Sys_Error ("Hunk is missaligned");

	if ( (long)(&dummy) & 3 )
		Sys_Error ("Stack is missaligned");

	if ( (long)(&r_warpbuffer) & 3 )
		Sys_Error ("Globals are missaligned");

	/* AmiWind (VISEDICT-LIMIT-ULUMMUSA-DEATH-71): the still objects a view adds to the visible list (R_StoreEfrags) are
	 * that view's own. Only CL_RelinkEntities empties the list, once a server frame, and not while a window holds the
	 * world (AW_ModalWorldFrozen); timerefresh draws 128 views in one frame. Each such view added the same objects
	 * again, to MAX_VISEDICTS, and drew every entry. What was listed before the view (actors, parts, held and placed
	 * things, effects) stays. */
	listed = cl_numvisedicts;
	R_RenderView_ ();
	cl_numvisedicts = listed;
}

/*
================
R_InitTurb
================
*/
void R_InitTurb (void)
{
	int		i;

	for (i=0 ; i<(SIN_BUFFER_SIZE) ; i++)
	{
		sintable[i] = AMP + Q_SinRad(i*3.14159*2/CYCLE)*AMP;
		intsintable[i] = AMP2 + Q_SinRad(i*3.14159*2/CYCLE)*AMP2;	// AMP2, not 20
	}
	for (i=0 ; i<CYCLE ; i++)
		stillturbtable[i] = AMP;
}
