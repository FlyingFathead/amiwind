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

// refresh.h -- public interface to refresh functions

#define	MAXCLIPPLANES	11

#define	TOP_RANGE		16			// soldier uniform colors
#define	BOTTOM_RANGE	96

//=============================================================================

typedef struct efrag_s
{
	struct mleaf_s		*leaf;
	struct efrag_s		*leafnext;
	struct entity_s		*entity;
	struct efrag_s		*entnext;
} efrag_t;


/* Local render proxy flag only; never sent through the entity protocol. */
#define AW_EF_ALIAS_SCALE 0x40000000
typedef struct entity_s
{
	qboolean				forcelink;		// model changed

	int						update_type;

	entity_state_t			baseline;		// to fill in defaults in updates

	double					msgtime;		// time of last update
	vec3_t					msg_origins[2];	// last two updates (0 is newest)
	vec3_t					origin;
	vec3_t					msg_angles[2];	// last two updates (0 is newest)
	vec3_t					angles;
	struct model_s			*model;			// NULL = no model
	struct efrag_s			*efrag;			// linked list of efrags
	int						frame;
	float					syncbase;		// for client-side animations
	byte					*colormap;
	int						effects;		// light, particals, etc
	int						skinnum;		// for Alias models
	int						visframe;		// last frame this entity was
											//  found in an active leaf

	int						dlightframe;	// dynamic lighting
	int						dlightbits;

// FIXME: could turn these into a union
	int						trivial_accept;
	struct mnode_s			*topnode;		// for bmodels, first world node
											//  that splits bmodel, or NULL if
											//  not split
    /* Appended: preserve prior entity member offsets used by assembly. */
    float aw_sprite_scale; /* Tagged aliases may also use this; legacy default is 1. */
    /* CHIM placements of one long structure: the structure's cut box (frame
     * mins x y z, maxs x y z; chim_cuts.c), shared by its pieces; NULL: cut on
     * the entity's own sphere (aw_fog.c AW_FarGroup). */
    const float *aw_cut_box;
    /* CHIM placements, world format 0.12: the light level its faces are drawn at
     * instead of the ambient (1-255, r_refdef.ambientlight units); 0 for every
     * other entity, which is lit as before (docs/chim/INTERIOR_STORE.md). */
    int aw_light;
    /* World format 0.13: the colour that light leans toward (0 none, 1-7: the
     * r_sky.c tint tables, r_tint_colormap); 0 for every other entity. */
    int aw_tint;
    /* 1: a static flora card (aw_flora); 2: a flora card the builder marked
     * ("aw_depth_push" "1": its trunk base stands in a wall or building box).
     * The base of a marked card tests depth about a trunk's width behind its
     * plane so it no longer draws over that wall (SEYDA-WALL-SHAPE-31); an
     * unmarked card keeps its plane's depth (aw_flora_push, BC-TREE-FLOATING-60).
     * AW_FLORA_GROUND / AW_FLORA_STANDS on a placed brush model that stood
     * near a marked card's base (r_main.c R_NeedsFloraLand, TREE-VIEW-FLOAT-38). */
    int aw_flora;
    /* With AW_EF_ALIAS_SCALE on an alias: the height scale when above 0 (x and y take aw_sprite_scale): the
     * assembled player body's parts at the race's weight and height (aw_player_parts.h); 0 = uniform, as before. */
    float aw_alias_zscale;
} entity_t;

float R_SpriteEntityScale(const entity_t *ent);
/* An alias entity's scale on one axis (0 x, 1 y, 2 z): R_SpriteEntityScale, the z axis aw_alias_zscale when set. */
float R_AliasAxisScale(const entity_t *ent, int axis);
/* An alias entity's drawn box in its own space (map units, scaled; z up from its origin): a skeletal model's last
 * drawn pose's box, else its frame's; 0 when its model is not in the cache (r_alias.c; MAGIC-SHELL-EGG-STYLE-67). */
int R_AliasEntityBox(const entity_t *e, float lo[3], float hi[3]);
/* Flora cards: the push is this share of the card's world width, and it
 * applies only to the bottom AW_FLORA_BASE_SHARE of the card's rows (the
 * trunk base); the canopy and upper trunk keep the plane's depth, so a card
 * never sinks behind a building it stands in front of. */
#define AW_FLORA_DEPTH_PUSH_FRAC 0.125f
#define AW_FLORA_BASE_SHARE 0.25f
/* Which flora cards get the base push (r_sprite.c aw_flora_push_mode, BC-TREE-FLOATING-60): only the cards the
 * builder marked (aw_flora 2; the default and the only one in a build); every card is the v0.0.58 method (on a slope
 * the ground behind a trunk then covers the trunk's lower part, so trees seem to float), none for tests. Not a cvar:
 * the resident registry budget (tests/resident_registry_budget.json); the like-for-like check runs the v0.0.61-dev1
 * engine against this one on the same image. */
enum {AW_FLORA_PUSH_NONE, AW_FLORA_PUSH_EVERY, AW_FLORA_PUSH_MARKED};
extern int aw_flora_push_mode;
/* Factor applied to a sprite's 1/z for the depth test only (1 = unchanged):
 * dist / (dist + push) for a flora card of world width WIDTH whose plane lies
 * DIST in front of the eye; texture mapping keeps the real plane. */
float R_SpriteDepthScale(const entity_t *ent, float dist, float width);
/* TREE-VIEW-FLOAT-38: a placed brush model's aw_flora once r_main.c R_NeedsFloraLand has asked about it (r_flora_ground):
 * GROUND, its model has a flora name by the builder's rule (a rock or a plant: tools/chim/frame_map.py
 * flora_wall_model), so d_edge.c draws it into the land mask like the ground and a marked card's base hides it where it
 * stands behind the card's plane; STANDS, any other model (a wall still cuts the base, SEYDA-WALL-SHAPE-31). */
#define AW_FLORA_GROUND 3
#define AW_FLORA_STANDS 4
/* The world box where something behind a marked flora card's plane can show through its base this frame (r_sprite.c):
 * 0 when the card has no drawn base texel or its sprite cannot be drawn. */
int R_FloraBaseBox(const entity_t *ent, float mins[3], float maxs[3]);

// !!! if this is changed, it must be changed in asm_draw.h too !!!
typedef struct
{
	vrect_t		vrect;				// subwindow in video for refresh
									// FIXME: not need vrect next field here?
	vrect_t		aliasvrect;			// scaled Alias version
	int			vrectright, vrectbottom;	// right & bottom screen coords
	int			aliasvrectright, aliasvrectbottom;	// scaled Alias versions
	float		vrectrightedge;			// rightmost right edge we care about,
										//  for use in edge list
	float		fvrectx, fvrecty;		// for floating-point compares
	float		fvrectx_adj, fvrecty_adj; // left and top edges, for clamping
	int			vrect_x_adj_shift20;	// (vrect.x + 0.5 - epsilon) << 20
	int			vrectright_adj_shift20;	// (vrectright + 0.5 - epsilon) << 20
	float		fvrectright_adj, fvrectbottom_adj;
										// right and bottom edges, for clamping
	float		fvrectright;			// rightmost edge, for Alias clamping
	float		fvrectbottom;			// bottommost edge, for Alias clamping
	float		horizontalFieldOfView;	// at Z = 1.0, this many X is visible
										// 2.0 = 90 degrees
	float		xOrigin;			// should probably allways be 0.5
	float		yOrigin;			// between be around 0.3 to 0.5

	vec3_t		vieworg;
	vec3_t		viewangles;

	float		fov_x, fov_y;

	int			ambientlight;
} refdef_t;


//
// refresh
//
extern	int		reinit_surfcache;


extern	refdef_t	r_refdef;
extern vec3_t	r_origin, vpn, vright, vup;

extern	struct texture_s	*r_notexture_mip;


void R_Init (void);
void R_InitTextures (void);
void R_InitEfrags (void);
void R_RenderView (void);		// must set r_refdef first
void R_ViewChanged (vrect_t *pvrect, int lineadj, float aspect);
								// called whenever r_refdef or vid change
void R_InitSky (struct texture_s *mt);	// called at level load

void R_AddEfrags (entity_t *ent);
void R_RemoveEfrags (entity_t *ent);

void R_NewMap (void);
void R_SetSkyBackground(struct model_s *model);


void R_ParseParticleEffect (void);
void R_RunParticleEffect (vec3_t org, vec3_t dir, int color, int count);
void R_RocketTrail (vec3_t start, vec3_t end, int type);

#ifdef QUAKE2
void R_DarkFieldParticles (entity_t *ent);
#endif
void R_EntityParticles (entity_t *ent);
void R_BlobExplosion (vec3_t org);
void R_ParticleExplosion (vec3_t org);
void R_ParticleExplosion2 (vec3_t org, int colorStart, int colorLength);
void R_LavaSplash (vec3_t org);
void R_TeleportSplash (vec3_t org);

void R_PushDlights (void);


//
// surface cache related
//
extern	int		reinit_surfcache;	// if 1, surface cache is currently empty and
extern qboolean	r_cache_thrash;	// set if thrashing the surface cache

int	D_SurfaceCacheForRes (int width, int height);
void D_FlushCaches (void);
void D_DeleteSurfaceCache (void);
void D_InitCaches (void *buffer, int size);
void R_SetVrect (vrect_t *pvrect, vrect_t *pvrectin, int lineadj);
