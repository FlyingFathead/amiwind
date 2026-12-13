/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_facetrack.h: dbg facetrack (DBG-FACETRACK-73, docs/CAMERA_MARKS.md "Face tracking"), a camera with no other function
 * than to show a person's, a creature's or a thing's front as the world runs on: the camera on the head's own forward
 * axis, looking back at the middle of the head as it is drawn this frame, as near as lets the whole head fit the view
 * with a margin; the player a ghost (dbg vanish: no one sees, greets, chases or reports him), photo mode's clean view;
 * every way out puts the player back where he typed it.
 *
 * The rules (aw_facetrack_rules.c) are pure C on mathlib.c's AngleVectors and Q_atan2, nothing kept: the command's
 * words, the camera of a head, the easing, the menu's distance steps. The native test is tests/aga_facetrack_test.c.
 * The engine side (aw_facetrack.c) measures the drawn model through the gallery's view arithmetic
 * (aw_gallery_view.c AW_GViewSkelPoints: the same points the NPC gallery frames) and holds the camera with the orbit's
 * still camera (aw_view.c AW_ViewFixedStart).
 */
#ifndef AW_FACETRACK_H
#define AW_FACETRACK_H
#include "aw_gallery_view.h"

#define AW_FT_FILL			0.8f	/* the head fills at most this share of the view's width or height (AW_GVIEW_FILL) */
#define AW_FT_NEAR			8.0f	/* the camera at least this far in front of the head's nearest point (AW_GVIEW_NEAR) */
#define AW_FT_PITCH_MAX		80.0f	/* the camera's tilt either way, the view's own limit (aw_view.c) */
#define AW_FT_EASE_RATE		8.0f	/* the easing: a frame of DT seconds covers RATE*DT/(1+RATE*DT) of the way */
#define AW_FT_FRONT_SHARE	0.3f	/* no head bone: the points in this front share of the model along its facing */
#define AW_FT_MIN_POINTS	4		/* fewer points in the front share: the whole model is framed */
#define AW_FT_DIST_MAX		1024.0f	/* dist N: at most this far (the orbit's own limit, ORBIT_MAX_DISTANCE) */

/* ---- the words: dbg facetrack [ID|NAME|ref N] [N] [orbit|front] [dist N] [fov F] | off | status | orbit | front ---- */
enum {AW_FT_CMD_BAD,AW_FT_CMD_MENU,AW_FT_CMD_TRACK,AW_FT_CMD_OFF,AW_FT_CMD_STATUS,AW_FT_CMD_ORBIT,AW_FT_CMD_FRONT};
#define AW_FT_ID 64
typedef struct {
	int		command;		/* AW_FT_CMD_* */
	char	id[AW_FT_ID];	/* the record id or the shown name: its words, one space between ("" with ref) */
	long	ref;			/* ref N: the reference (the debug HUD's and dbg cam's), 0 none */
	long	copy;			/* N after the id: that copy of several placements (dbg tp id's N), 0 none */
	int		orbit;			/* 1: orbit the head; 0: the front, the default */
	float	distance;		/* dist N (or distance N): the camera that far from the head's middle; 0: fit the head */
	float	fov;			/* fov F: the field of view while it runs; 0: as it is */
} aw_ft_args_t;
/* The words after the command (WORDS[0..ARGC-1]); 0 when they make no command (a number where none fits, dist without
 * a number, two ids). Alone: the menu. The option words may stand anywhere after the id, in any order. */
int AW_FaceTrackArgs (int argc, const char *const *words, aw_ft_args_t *out);

/* ---- the camera of a head ---- */
/* The points of what is framed, gathered in one pass (AW_FaceTrackAdd is an aw_gview_point_fn): their sum, their
 * extents along the camera's axes from the first point and, for the view set by AW_FaceTrackLens, how far back each
 * one needs the camera (its depth plus its side offset over the view's share), the furthest kept: so the fit is exact,
 * point by point, in one pass, whatever the middle turns out to be. The axes come from the facing given to
 * AW_FaceTrackBegin: the camera looks back along it, its tilt held within AW_FT_PITCH_MAX, never rolled. */
typedef struct {
	float	angles[3];		/* the camera's: pitch (down positive), yaw, 0 */
	float	axis[3][3];		/* the camera's right, up and back (toward the camera: minus its forward) */
	float	origin[3];		/* the first point: the others are measured from it */
	float	lo[3], hi[3];	/* the points' extents along right, up and back, from ORIGIN */
	float	sum[3];
	long	n;
	float	cut;			/* AW_FaceTrackAdd keeps only points at least this far along CUT_AXIS (-1e30: every point) */
	float	cut_axis[3];	/* the back axis at Begin; a front share's cut comes with its own frame's back axis */
	float	kx, ky;			/* 1 / (fill x the half field of view's tangent), across and up (AW_FaceTrackLens; 0: none) */
	float	reach[4];		/* the most of back + kx right, back - kx right, back + ky up, back - ky up (from ORIGIN) */
} aw_ft_frame_t;
void AW_FaceTrackBegin (aw_ft_frame_t *f, const float facing[3]);
/* the view the points are fitted to, before they are added: half its field of view's tangents and the share filled */
void AW_FaceTrackLens (aw_ft_frame_t *f, float tan_x, float tan_y, float fill);
void AW_FaceTrackAdd (void *frame, const float point[3]);
/* the back coordinate (along the facing, absolute) from which the points of the front SHARE of frame F lie: a second
 * frame with this cut keeps only them (a model without a head bone: the front of its head end) */
float AW_FaceTrackFrontCut (const aw_ft_frame_t *f, float share);
/* The camera's facing (unit, toward the camera) from a yaw and pitch (pitch down positive, as the view's), the camera
 * at that yaw and tilt looking back: the orbit's circle and the item's view use it. */
void AW_FaceTrackFacing (float yaw, float pitch, float facing[3]);

typedef struct {
	float	aim[3];			/* the middle of the head (the mean of its points): the exact centre of the view */
	float	origin[3];		/* the camera */
	float	angles[3];
	float	distance;		/* from AIM to ORIGIN */
	float	fit;			/* the distance at which the whole head fits (FILL, NEAR) */
} aw_ft_camera_t;
/* The camera of frame F: on its back axis through the points' middle, at DISTANCE (0: the fit, the nearest at which
 * every point lies within the share of the view set by AW_FaceTrackLens; never nearer than NEAR in front of the
 * nearest point). 0 without points. */
int AW_FaceTrackCamera (const aw_ft_frame_t *f, float near_side, float distance, aw_ft_camera_t *out);

/* ---- what is framed: the drawn model's points, the same the NPC gallery frames (aw_gallery_view.c) ---- */
enum {AW_FT_PART_HEAD,AW_FT_PART_FRONT,AW_FT_PART_WHOLE,AW_FT_PART_BOX};
typedef struct {
	const unsigned char	*verts;		/* a skeletal model's vertices (its block's data), else the drawn frame's trivertx */
	int			numverts;
	const float	(*bones)[3][4];		/* the drawn pose (R_AliasEntityBones); NULL: a frame model */
	float		rest_scale;
	const float	*pose_origin, *pose_step;
	int			head;				/* the head bone (AW_RigidHeadBone), -1 none: the front of the head end */
	const float	(*ref)[3];			/* the head bone's rotation in the idle pose (AW_FaceTrackHeadRef); NULL: the rest front */
	const aw_gview_actor_t	*a;		/* the drawn entity's place, turn and scale */
	int			orbit;				/* 1: the camera at ORBIT_YAW and ORBIT_PITCH round the head, else on its facing */
	float		orbit_yaw, orbit_pitch;
	float		tan_x, tan_y, fill;	/* the view the head is fitted to (AW_FaceTrackLens) */
} aw_ft_measure_t;
/* The head's facing (unit, toward a camera in front of it) and the frame of the points to frame: the head bone's own
 * points (AW_FT_PART_HEAD); without a head bone the front share of the model along its facing (AW_FT_PART_FRONT), or
 * the whole model when that share holds fewer than AW_FT_MIN_POINTS (AW_FT_PART_WHOLE); -1 when nothing is drawn.
 * The facing: the model's rest front (+Y, a converted character's front) turned by the head bone's turn from its idle
 * pose (NOW times REF transposed) and by the entity's own turn and scale; without a head bone the rest front. */
int AW_FaceTrackMeasure (const aw_ft_measure_t *m, aw_ft_frame_t *f, float facing[3]);
/* the turn NOW (a pose matrix, rotation and translation) times REF transposed, no translation */
void AW_FaceTrackTurn (const float now[3][4], const float ref[3][3], float turn[3][4]);
#ifdef AW_SKEL_H
/* the head bone's rotation in table T's idle pose (the first frame of its "idle" group, else frame 0), posed into
 * SCRATCH (AW_SKEL_MAX_BONES matrices): 1, REF filled; 0 when T has no such bone */
int AW_FaceTrackHeadRef (const aw_skel_table_t *t, int head, float (*scratch)[3][4], float ref[3][3]);
#endif
/* a thing framed as a box: its eight corners into F (its middle, half its width each way, half its height) */
void AW_FaceTrackBox (aw_ft_frame_t *f, const float centre[3], float half_width, float half_height);

/* ---- the easing: the aim, the facing and the distance follow the frame's own, a share each frame ---- */
typedef struct {
	int		ready;
	float	aim[3], facing[3], distance;
} aw_ft_ease_t;
/* EASE moved toward CAMERA by DT seconds (the first call: there at once); OUT the camera drawn this frame: looking
 * exactly at the eased aim, so the head's middle is the view's centre in every frame. */
void AW_FaceTrackEase (aw_ft_ease_t *ease, const aw_ft_camera_t *camera, float dt, float rate, aw_ft_camera_t *out);

/* ---- the menu's bottom row: the distance steps (dist N typed takes any number) ---- */
enum {AW_FT_DIST_FIT,AW_FT_DIST_CLOSE,AW_FT_DIST_MEDIUM,AW_FT_DIST_FAR,AW_FT_DIST_STEPS};
float AW_FaceTrackDistanceOf (int step);		/* its units: 0 = fit the head */
const char *AW_FaceTrackDistanceName (int step);
int AW_FaceTrackDistanceStep (int step, int delta);	/* one step either way, held within the steps */
/* the console line the menu runs for its row (record id ID, COPIES placements: copy 1 of several), its bottom row's
 * ORBIT and distance STEP: "aw_facetrack \"ID\" [1] [orbit] [dist N]\n"; its length, or -1 when it does not fit SIZE */
int AW_FaceTrackMenuLine (const char *id, long copies, int orbit, int step, char *out, int size);

/* ---- the engine (aw_facetrack.c) ---- */
extern int aw_facetrack_on;			/* the one flag screen.c and keys.c test each frame and key: nothing else while off */
void AW_FaceTrackInit (void);
void AW_FaceTrackFrame (void);		/* screen.c, after the world is drawn: the camera, the checks, the hint */
int AW_FaceTrackKey (int key, int control);	/* keys.c: Ctrl+X, Esc, the right button, the orbit's speed keys */
/* aw_photo.c: photo mode for a camera that owns the player's place: its hide list and keys, no notice, the player neither
 * flown nor put back by it */
int AW_PhotoModeSetCamera (int on);
/* aw_tpplaces.c, dbg tp's own lookups shared: a live being of the scene by record id (the nearest NEAR, NULL: any); an
 * edict a live being; a teleport list name as a being's record id (1; 0 a place, not a being; -2 several; -1 none); a
 * room object's drawn box (dbg tp id's measure: 1, its middle and half sizes); the list's memory rule (1: a block of
 * SIZE may be held whole) */
struct edict_s;
struct edict_s *AW_TpLiveBeing (const char *id, const float *near);
int AW_TpLiveActor (struct edict_s *e);
int AW_TpNameToId (const char *text, char *id, int size);
int AW_TpIdMeasure (const char *map, unsigned long reference, const float *point, float *centre, float *half_width,
	float *half_height);
int AW_TpWholeFits (long size);

#endif
