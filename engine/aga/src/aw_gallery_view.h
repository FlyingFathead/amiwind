/* SPDX-License-Identifier: GPL-2.0-or-later
 * NPC-FACE-GALLERY-RANKED-73: the NPC gallery's views for automated stills (aw_gallery.c, dbg npcgallery view
 * body|face|left|right|off; docs/CHARACTER_MODEL_GALLERY.md "Views for stills"). The arithmetic only, no engine state:
 * where the vertices of a model's drawn frame are in the world as the alias renderer draws them (r_alias.c
 * R_AliasSetUpTransform, R_AliasSkelFrame and the rigid head of aw_rigidhead.h), the box of the part a view frames (the
 * head bone's own vertices, the top quarter of the model, or the whole), the camera that frames that box, and the
 * screen point the renderer projects a world point to (r_main.c R_ViewChanged, r_alias.c R_AliasProjectFinalVert).
 * Nothing is kept: every call works on what it is given.
 */
#ifndef AW_GALLERY_VIEW_H
#define AW_GALLERY_VIEW_H

/* the views: off (the gallery's own camera), the whole actor from its front, its head from the front, from its left
 * side and from its right side */
enum {AW_GVIEW_OFF,AW_GVIEW_BODY,AW_GVIEW_FACE,AW_GVIEW_LEFT,AW_GVIEW_RIGHT,AW_GVIEW_COUNT};
/* what a view frames: the vertices on the head bone alone (a person's head and hair, and what it wears there), the
 * top quarter of the posed model's height (a model without a head bone: a creature), the whole posed model */
enum {AW_GVIEW_PART_HEAD,AW_GVIEW_PART_TOP,AW_GVIEW_PART_ALL};
#define AW_GVIEW_TOP_SHARE	0.25f	/* the top part: this share of the posed model's height, from its top */
#define AW_GVIEW_FILL		0.8f	/* the framed box fills this share of the view's width or height, whichever first */
#define AW_GVIEW_NEAR		8.0f	/* the camera at least this far in front of the framed box (the alias near clip is 5) */
/* The light of every model in the gallery's room while a view is on (r_main.c R_DrawEntitiesOnList): the classic room
 * clamp's top (ambient at most 128, ambient and shade at most 192) from the renderer's fixed light direction, without the
 * player's lights or Night Eye, so every still of every actor is lit the same. aw_gallery_view_light: set by aw_gallery.c,
 * 1 while a view is on in the gallery. */
#define AW_GVIEW_AMBIENT	128
#define AW_GVIEW_SHADE		64
extern int (*aw_gallery_view_light)(void);

/* The actor as the alias renderer turns and scales it (R_AliasSetUpTransform): its origin and angles (pitch yaw roll,
 * as the entity holds them: the pitch is negated here, as the renderer does), its scale on each axis (r_sprite.c
 * R_AliasAxisScale) and its model's mdl_t scale and scale_origin; AW_GViewActorReady fills the axes. */
typedef struct {
	float	origin[3], angles[3], axis_scale[3], scale[3], scale_origin[3];
	float	forward[3], right[3], up[3];
} aw_gview_actor_t;
void AW_GViewActorReady (aw_gview_actor_t *a);
/* a point of the model's grid (the units of its frame vertices; a posed skeletal vertex unrounded) in the world:
 * origin + forward * x - right * y + up * z, with x y z = (grid * scale + scale_origin) * the axis scale */
void AW_GViewGridToWorld (const aw_gview_actor_t *a, const float grid[3], float world[3]);

/* A skeletal model's vertex V (AW_SKEL_VERT_BYTES: bone, second bone, weight, i16 rest x y z, second rest x y z),
 * posed by WORLD (the bones of the drawn frame: r_alias.c R_AliasEntityBones) with the block's rest scale, pose origin
 * and pose step: its grid point, unrounded. A vertex on one bone (the rigid head's: AW_RigidHeadVert) exactly as
 * aw_rigidhead.h draws it; a blended one as AW_SkelPoseVerts blends it, before the rounding to the grid. */
void AW_GViewSkelGrid (const unsigned char *v, float rest_scale, const float world[][3][4], const float pose_origin[3],
	const float pose_step[3], float grid[3]);
/* The world box (min x y z, max x y z) of PART of the posed skeletal model (N vertices at VERTS): HEAD the vertices on
 * bone HEAD alone, TOP the vertices in the top AW_GVIEW_TOP_SHARE of the whole posed model's height, ALL every vertex.
 * Returns the count of vertices in the box (0: none, the box empty). */
int AW_GViewSkelBox (const unsigned char *verts, int n, float rest_scale, const float world[][3][4],
	const float pose_origin[3], const float pose_step[3], int head, int part, const aw_gview_actor_t *a, float box[6]);
/* The same for a frame of byte vertices (trivertx_t: x y z and the light normal, 4 bytes each): TOP or ALL. */
int AW_GViewFrameBox (const unsigned char *verts, int n, int part, const aw_gview_actor_t *a, float box[6]);
/* DBG-FACETRACK-73 (aw_facetrack.c): the same world points one by one, to EACH with CTX: a skeletal model's vertices
 * on bone HEAD alone (HEAD < 0: every vertex), or every vertex of a byte frame; the count given. */
typedef void (*aw_gview_point_fn) (void *ctx, const float point[3]);
int AW_GViewSkelPoints (const unsigned char *verts, int n, float rest_scale, const float world[][3][4],
	const float pose_origin[3], const float pose_step[3], int head, const aw_gview_actor_t *a, aw_gview_point_fn each,
	void *ctx);
int AW_GViewFramePoints (const unsigned char *verts, int n, const aw_gview_actor_t *a, aw_gview_point_fn each,
	void *ctx);
/* The world direction of the model's rest front (the skeleton's +Y: a converted character faces it, AW_GVIEW_CHARACTER_
 * FRONT) as bone BONE turns it (a matrix of R_AliasEntityBones; NULL: unturned, POSE_STEP NULL: the byte grid), unit
 * into OUT; 0 when it has no length. */
int AW_GViewSkelFacing (const float bone[3][4], const float pose_step[3], const aw_gview_actor_t *a, float out[3]);

/* The camera's yaw for VIEW when the front view's camera looks along FRONT_YAW: body and face FRONT_YAW, left (the
 * camera on the model's left side, looking at it) FRONT_YAW + 90, right FRONT_YAW - 90 (Quake's yaw grows to the left,
 * seen from above). In 0 to 360. A converted character faces its local +Y, which its yaw + 90 points to (Quake's yaw 0
 * is +X): the camera in front of it looks along its yaw + AW_GVIEW_CHARACTER_FRONT (the gallery's actor, yaw 270, faces
 * +X and is seen along yaw 180, from +X). */
#define AW_GVIEW_CHARACTER_FRONT	270
float AW_GViewYaw (int view, float front_yaw);
/* The camera on yaw YAW, level (pitch 0, roll 0), aimed at the middle of BOX, as near as lets every corner of the box
 * stay inside FILL of a view whose half width and half height at distance 1 are TAN_X and TAN_Y (the projection's:
 * r_refdef.horizontalFieldOfView / 2 and verticalFieldOfView / 2), and at least NEAR in front of the box. */
typedef struct {float aim[3], origin[3], angles[3], distance;} aw_gview_camera_t;
void AW_GViewCamera (const float box[6], float yaw, float tan_x, float tan_y, float fill, float near_side,
	aw_gview_camera_t *out);

/* The projection of a frame as the renderer holds it: r_refdef.vieworg and viewangles, and r_main.c R_ViewChanged's
 * xcenter, ycenter, xscale and yscale. The screen point of world point POINT, in pixels from the screen's top left
 * corner: x = xcenter + xscale * dot(d, vright) / dot(d, vpn), y = ycenter - yscale * dot(d, vup) / dot(d, vpn), with
 * d = POINT - vieworg and vpn, vright, vup from the view's angles (AngleVectors). The renderer draws a vertex at the
 * whole pixel below that point (its conversion to int; r_aliasuvscale 1). 0 when POINT is not in front of the view. */
typedef struct {float vieworg[3], viewangles[3], xcenter, ycenter, xscale, yscale;} aw_gview_projection_t;
int AW_GViewProject (const aw_gview_projection_t *p, const float point[3], float out[2]);

/* r_alias.c: the bones of entity E's skeletal frame as the renderer poses them for its draw (its frame and its layers),
 * into WORLD (AW_SKEL_MAX_BONES matrices); 0 when E's model is not skeletal. Nothing of the draw's own is changed. */
struct entity_s;
int R_AliasEntityBones (const struct entity_s *e, float world[][3][4]);

/* aw_gallery.c, shared with dbg facetrack (aw_facetrack.c, DBG-FACETRACK-73): the client's entity as the renderer draws
 * it, its near or far NPC model put in place for a measure (AW_NpcLodModel) and its own put back after it; then read: its
 * turn and scale, and its drawn pose (1: skeletal, bones read, its head bone or -1) or its frame of byte vertices (0) */
struct model_s;
typedef struct {struct model_s *model;int effects;float scale,zscale;} aw_gview_own_t;
struct model_s *AW_GalleryDrawnBegin (struct entity_s *ce, aw_gview_own_t *own);
void AW_GalleryDrawnEnd (struct entity_s *ce, const aw_gview_own_t *own);
#ifdef AW_SKEL_H
int AW_GalleryDrawnPose (const struct entity_s *ce, aw_gview_actor_t *a, float (*bones)[3][4], aw_skel_block_t *block,
	int *head, const unsigned char **frame, int *numverts);
#endif
#endif
