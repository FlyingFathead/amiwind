/* SPDX-License-Identifier: GPL-2.0-or-later
 * Named camera marks (dbg cam mark / recall / list, docs/CAMERA_MARKS.md).
 * aw_cam_rules.c: the marks file line format, no engine dependencies
 * (host-tested, tests/aga_cam_test.c); aw_cam.c: the console command. */
#ifndef AW_CAM_H
#define AW_CAM_H

#define AW_CAM_MAGIC "AWCM1"
#define AW_CAM_NAME 32          /* name: 1..31 of A-Z a-z 0-9 _ - . (matched without case) */
#define AW_CAM_MAP 16           /* a map name: 1..15 of a-z 0-9 _ */
#define AW_CAM_NOTE 160
#define AW_CAM_LINE 384         /* one line, without its line end */
#define AW_CAM_FILE_BYTES 16384 /* each marks file */
#define AW_CAM_GLOBAL_BOUND 2000000.0  /* as dbg tp X Y [Z] */
#define AW_CAM_LOCAL_BOUND 32768.0     /* as aw_view; the engine also applies its own range */

typedef struct {
    char name[AW_CAM_NAME];
    int global;               /* 1: original Morrowind coordinates (the map is chosen as dbg tp does) */
    char map[AW_CAM_MAP];     /* global 0: the map, coordinates in its local units */
    float point[3];
    int has_z;                /* global: 0 = X Y (on the ground there), 1 = X Y Z (first floor at or below Z) */
    float yaw,pitch;          /* yaw 0..<360, pitch -89..89, the look range (aw_look.h; as aw_aim / aw_view) */
    int time;                 /* HHMM 0000..2359, -1 = left as it is */
    int headlamp;             /* 0 off, 1 on, -1 left as it is */
    int fog;                  /* fog/draw distance 100..4096, -1 left as it is */
    char note[AW_CAM_NOTE];
} aw_cam_mark_t;

int AW_CamValidName(const char *name);
int AW_CamSameName(const char *a,const char *b);
/* 1 = a mark, 0 = a comment or an empty line, -1 = invalid. LINE has no line end. */
int AW_CamParse(const char *line,aw_cam_mark_t *mark);
/* The line for MARK without its line end; 0 when it does not fit or is invalid. */
int AW_CamFormat(const aw_cam_mark_t *mark,char *out,int size);

/* ---- camera shots: dbg cam pan and dbg cam track (docs/CAMERA_MARKS.md "Pan" and "Track") ----
 * A shot as a film camera makes it: the opening frame held, the move with an eased start and stop (the speed rises
 * and falls along aw_ease.h's curve, the Halloween director's) and a constant speed between, the closing frame held.
 * The distance covered is a function of the shot's own clock alone, so any frame times that add up to the same
 * clock give the same frame, and a slow frame moves further, never a fixed step (tests/aga_cam_test.c). */
#define AW_CAM_SHOT_EASE 1.25f     /* seconds of eased speed at each end of the move (less for a very short move) */
#define AW_CAM_SHOT_HOLD 3.0f      /* the default seconds held on the opening and on the closing frame */
#define AW_CAM_SHOT_HOLD_MAX 60.0f
#define AW_CAM_SHOT_MAX_DT .25f    /* a longer frame (a load) counts as this, as the view's own clock: no jump */
/* The pan's default speed: the frame's width in AW_CAM_PAN_CROSS seconds (film's rule of thumb: a thing should take
 * 5 to 7 s to cross the frame, or the pan judders), so the field of view over 6 s: 15 degrees a second at the
 * game's field of view of 90 degrees (the fov setting, screen.c). */
#define AW_CAM_PAN_CROSS 6.0f
#define AW_CAM_PAN_SPEED_MAX 90.0f
#define AW_CAM_PAN_DEGREES_MAX 3600.0f
/* The tracking glide's default speed in map units a second: a slow walk (128 of the original's units a second, under
 * its walking speeds; the map is a quarter of the original's scale, aw_move.h AW_MOVE_UNIT_SCALE). */
#define AW_CAM_TRACK_SPEED 32.0f
#define AW_CAM_TRACK_SPEED_MAX 1024.0f
#define AW_CAM_TRACK_MAX 8192.0f   /* the longest glide, map units */
typedef struct {
    float distance;     /* > 0: degrees (a pan) or map units (a track) */
    float speed;        /* > 0: the constant speed between the eased ends, a second */
    float hold;         /* >= 0: seconds held on the opening and on the closing frame */
    float ease;         /* seconds of eased speed at each end: AW_CAM_SHOT_EASE, or distance/speed when shorter */
    float clock;        /* seconds since the shot began (AW_CamShotStep) */
} aw_cam_shot_t;
/* 1 = SHOT set up for DISTANCE at SPEED with HOLD at each end, its clock at 0; 0 = refused (nothing changed). */
int AW_CamShotBegin(aw_cam_shot_t *shot,float distance,float speed,float hold);
/* The move alone (both eased ends and the constant middle) and the whole shot (two holds and the move), seconds. */
float AW_CamShotMoveSeconds(const aw_cam_shot_t *shot);
float AW_CamShotSeconds(const aw_cam_shot_t *shot);
/* The shot's clock on by DT seconds (negative or not a number: 0; over AW_CAM_SHOT_MAX_DT: that). */
void AW_CamShotStep(aw_cam_shot_t *shot,float dt);
/* The distance covered at the shot's clock, 0..distance (0 through the opening hold, distance from the closing). */
float AW_CamShotTravel(const aw_cam_shot_t *shot);
int AW_CamShotDone(const aw_cam_shot_t *shot);
/* The pan's default speed for the horizontal field of view FOV_X (degrees; out of range: 90). */
float AW_CamPanSpeed(float fov_x);
/* The shortest turn from yaw FROM to yaw TO in degrees: -180 < turn <= 180. */
float AW_CamTurn(float from,float to);

/* ---- dbg cam orbit's speed (aw_cam.c, aw_view.c), the model gallery's 360 turn too (aw_gallery.c: R, - and +;
 * NPCGALLERY-ORBIT-HOTKEY-70) ---- */
#define AW_CAM_ORBIT_RATE 36.0f       /* degrees a second: one orbit in 10 s */
#define AW_CAM_ORBIT_STEP 6.0f        /* + and -: 6 degrees a second a press */
#define AW_CAM_ORBIT_RATE_MAX 360.0f  /* either way: a negative speed turns the other way, 0 holds */
/* RATE one step faster (FASTER 1) or slower (0), held within -AW_CAM_ORBIT_RATE_MAX..AW_CAM_ORBIT_RATE_MAX. */
float AW_CamOrbitStep(float rate,int faster);
/* aw_cam.c, shared with dbg facetrack (DBG-FACETRACK-73): the edict of this map whose original reference is REF (the
 * debug HUD's, dbg cam orbit ref N's), its number; 0 when none */
int AW_CamRefEdict(long ref);
/* The model gallery's turn (aw_cam.c): dbg cam orbit around entity NUMBER, framed on its model's whole drawn box (the
 * centre at the box's middle, the distance AW_CamFrameDistance's); 0 = not now (the orbit says why). */
int AW_CamOrbitEntity(int number,int photo,float rate);
/* ---- the model gallery's turn framing (NPCGALLERY-TURN-FRAMING-70) ----
 * The camera's distance from the middle of a model's whole drawn box (every pose and frame: the model's own box, the
 * domain its poses are drawn in) at which all of it stays in the picture from every side and at every pitch: the
 * box's bounding sphere inside the narrower of the two fields of view, AW_CAM_FRAME_MARGIN more, held within
 * AW_CAM_FRAME_MIN..AW_CAM_FRAME_MAX. HALF: the box's half extents in map units. TAN_X, TAN_Y: the tangents of half
 * the horizontal and half the vertical field of view (the view's half width and half height at distance 1, as the
 * renderer projects them: r_main.c horizontalFieldOfView); no sine or tangent is taken here (the C library's reach
 * the 68040's unimplemented instructions, tools/check_fpu_unimplemented.py). A tangent out of the fov setting's range
 * (10..170 degrees) takes the other one (both out: 1, 90 degrees). 0 = no box (not a number, negative or huge): the
 * caller keeps the view's own distance. A cliff racer's raised wing reached out of the picture when the turn took the
 * current frame's box and the distance from where the view stood (the gallery's camera, 1.5 times the largest side). */
#define AW_CAM_FRAME_MARGIN 1.1f
#define AW_CAM_FRAME_MIN 32.0f
#define AW_CAM_FRAME_MAX 1024.0f      /* the orbit's farthest (aw_view.c ORBIT_MAX_DISTANCE) */
#define AW_CAM_FRAME_TAN_MIN .0874887f   /* tan 5 degrees: half the fov setting's least (10) */
#define AW_CAM_FRAME_TAN_MAX 11.430052f  /* tan 85 degrees: half its most (170) */
float AW_CamFrameDistance(const float half[3],float tan_x,float tan_y);

/* ---- dbg cam fight (DBG-COMBAT-CAMERA-73; aw_view.c, aw_cam.c, docs/CAMERA_MARKS.md "Fight") ----
 * An observer's camera on a fight: it keeps the player and his current enemy in the picture and follows the fight as it
 * moves and when the enemy changes. A view only: the player plays on as before (his movement, aim, blows and sight are
 * the server's and are not touched; the camera writes the drawn view alone). The goal of a frame: the point looked at
 * is the middle of the two, the camera stands AW_CAM_FIGHT_SIDE degrees off the line from the player to the enemy on
 * one side (a three-quarter view from behind the player), AW_CAM_FIGHT_PITCH degrees above, at the distance that
 * frames the sphere around both whole (AW_CamFrameDistance), at least the asked distance. With no enemy: the player
 * alone, from behind at his own heading. The camera eases to its goal (AW_CamFightFollow), never jumps. The angles
 * are additions here (the line's heading comes in from the caller's Q_atan2): no sine or tangent. */
#define AW_CAM_FIGHT_SIDE 60.0f         /* degrees off the line from the player to the enemy */
#define AW_CAM_FIGHT_PITCH 20.0f        /* degrees down onto the fight */
#define AW_CAM_FIGHT_DISTANCE 96.0f     /* the least distance by default, map units (384 of the original's) */
#define AW_CAM_FIGHT_DISTANCE_MAX 1024.0f
#define AW_CAM_FIGHT_FOLLOW .35f        /* seconds: the share DT/(FOLLOW+DT) of the way to the goal each frame */
typedef struct {float focal[3],yaw,pitch,distance;} aw_cam_fight_t;
/* The goal: PLAYER and ENEMY the centres of the two (ENEMY NULL: the player alone), LINE_YAW the heading from the
 * player to the enemy in degrees (the caller's Q_atan2; with no enemy the player's own heading), R_PLAYER and R_ENEMY
 * each one's half size, SIDE > 0: the camera looks along the heading turned AW_CAM_FIGHT_SIDE to the left (Quake's
 * yaw grows to the left), so it stands behind the player on the line's right; else the mirror, on its left;
 * MIN_DISTANCE the least distance (out of 8..AW_CAM_FIGHT_DISTANCE_MAX: the default), TAN_X and TAN_Y as for
 * AW_CamFrameDistance. 1 = OUT set; 0 = a value not a number or out of range (OUT not touched). */
int AW_CamFightGoal(const float player[3],const float *enemy,float line_yaw,float r_player,float r_enemy,int side,
                    float min_distance,float tan_x,float tan_y,aw_cam_fight_t *out);
/* NOW eased toward GOAL over DT seconds (0..AW_CAM_SHOT_MAX_DT; not a number: no move): every value the share
 * DT/(AW_CAM_FIGHT_FOLLOW+DT) of the way, the yaw the shorter way round (AW_CamTurn), the yaw kept in 0..<360. */
void AW_CamFightFollow(aw_cam_fight_t *now,const aw_cam_fight_t *goal,float dt);
/* aw_view.c: the camera itself (one camera owner with dbg cam orbit, pan and track: starting one ends the other).
 * Start with the least DISTANCE (0: the default) and PHOTO (no HUD); 0 = not now (the console says why). */
int AW_ViewFightStart(float distance,int photo);
int AW_ViewFightActive(void);
void AW_ViewFightEnd(int say);
void AW_ViewFightStatus(void);
#endif
