/* SPDX-License-Identifier: GPL-2.0-or-later
 * The player's view: first or third person, the held-key orbit (preview),
 * the idle orbit (vanity), the wheel zoom, and the death scene
 * (docs/THIRD_PERSON.md).
 *
 * The rules are the original game's as OpenMW 0.51 reproduces them
 * (files/data/scripts/omw/camera/camera.lua, third_person.lua,
 * apps/openmw/mwrender/camera.cpp, mwmechanics/character.cpp,
 * mwmechanics/actors.cpp, mwstate/statemanagerimp.cpp) and the game's own
 * settings (fVanityDelay, sLoadLastSaveMsg, sYes, sNo), scaled 0.25 to game
 * units. Quake mechanism: the chase camera (chase.c chase_active: the client
 * draws the player's own entity, the first-person hands are not drawn).
 *
 * The pure part below has no engine dependencies (host-tested,
 * tests/aga_view_test.c).
 */
#ifndef AW_VIEW_H
#define AW_VIEW_H
#include "aw_anim.h"

enum {AW_VIEW_FIRST, AW_VIEW_THIRD, AW_VIEW_PREVIEW, AW_VIEW_VANITY, AW_VIEW_DEATH};

/* Player-only alias grids: five movement groups for draw/lower/punch.
 * No additions to the shared NPC layout or per-vertex renderer. */
#define AW_VIEW_LAYER_ROWS 15
typedef struct {
    short motion, base;
    unsigned char count, phases, action, grid_count;
    unsigned short hit_permille;
} aw_view_layer_t;
typedef struct {aw_view_layer_t rows[AW_VIEW_LAYER_ROWS];int count;} aw_view_layers_t;
/* Optional $action:motion_base:motion_count:grid_base:arm_phases[:grid_count[:hit_permille]] ANM words.
 * Five-field rows retain the original one-grid-pose-per-motion-frame rule.
 * Malformed or incomplete tables clear the entire table and return 0. */
int AW_ViewLayersParse(aw_view_layers_t *out,const char *text,int frames);
/* Bind each normal action row to normal motion, punch rows to ready motion. */
int AW_ViewLayersBind(const aw_view_layers_t *layers,const aw_anim_t *anim);
int AW_ViewLayerFrame(const aw_view_layers_t *layers,int action,int motion_frame,float fraction);

/* Original carried-torch emitter, one bounded point per companion alias frame. */
#define AW_VIEW_TORCH_FRAMES 256
typedef struct {int count;float point[AW_VIEW_TORCH_FRAMES][3];} aw_view_torch_t;
int AW_ViewTorchParse(aw_view_torch_t *out,const unsigned char *bytes,int size,int frames);
/* PLAYER-TORCH-THIRDPERSON-38: the held torch alias is optional and lives in the model
 * cache; a later load can evict it while the torch body stays (the renderer reloads the
 * body by itself, nothing reloaded the held torch). 1 = try to load it again now: it is
 * not cached, the last try is at least AW_VIEW_HELD_RETRY seconds ago, and the free hunk
 * meets the same AW_VIEW_HELD_FREE bytes as its first admission. */
#define AW_VIEW_HELD_RETRY 1.0
#define AW_VIEW_HELD_FREE (2*1024*1024)
int AW_ViewHeldRetry(int cached,int free_bytes,double now,double *next);

typedef struct {
    float switch_limit;   /* camera.lua updatePOV switchLimit: a shorter Toggle POV press switches, a longer one orbits */
    float vanity_delay;   /* GMST fVanityDelay (seconds idle before the vanity orbit) */
    float vanity_rate;    /* camera.lua updateVanity: degrees per second */
    float base_distance;  /* third_person.lua M.baseDistance x 0.25 */
    float min_distance;   /* camera.lua minDistance x 0.25 */
    float max_distance;   /* camera.lua maxDistance x 0.25 */
    float zoom_step;      /* actionbindings.lua Zoom3rdPerson: 10 per wheel click, x 0.25 */
    float height;         /* camera.cpp mHeight 124 above the feet, x 0.25 */
    float obstacle;       /* camera.cpp cameraObstacleLimit 5, x 0.25 */
} aw_view_rules_t;

typedef struct {
    int mode, primary;    /* the current mode; the primary mode (first or third) */
    float pov_held;       /* camera.lua previewTimer */
    float idle;           /* camera.lua idleTimer */
    float distance;       /* third_person.lua baseDistance (game units) */
    float orbit_yaw, orbit_pitch;   /* the camera's turn around the player (preview, vanity) */
    int locked;           /* dbg setpov: the locked mode + 1 (0 not locked): no key, timer or script changes it */
} aw_view_t;
/* dbg setpov (FP-TORCH-HAND-REGRESSION-67, the maintainer 2026-11-18: a debug switch that forces the view and locks it
 * in with a message, for the test stills): MODE AW_VIEW_FIRST, AW_VIEW_THIRD or AW_VIEW_VANITY locks the view in it
 * (the idle timer, Toggle POV, the wheel and the view commands no longer change it); -1 unlocks. Pure. */
void AW_ViewLock(aw_view_t *v,int mode);
/* The locked mode, or -1. Pure. */
int AW_ViewLockedMode(const aw_view_t *v);
/* A race or sex swap (dbg race, FP-ARMS-NO-MODEL-SLOT-67): the body's and the first-person arms' part models of the old
 * one released at once (aw_view.c), both sets assembled again at the next frame that draws them; prints the model
 * table before and after. */
void AW_ViewPartsUnload(void);
/* 1 = RACE (a race id) and sex are a beast race by the body recipe, 0 not, -1 unknown (DBG-RACE-SWAP-67). */
int AW_ViewRaceBeast(const char *race,int female);
/* dbg werewolf (WEREWOLF-BODY-63): the werewolf's look (the robe worn, the image's werewolf rows), the body's and the
 * arms' sets (their parts and tables), the model table's slots, the pinned bytes and the animation tables' bytes. */
void AW_ViewWerewolfStatus(void);

void AW_ViewRulesDefault(aw_view_rules_t *r);
void AW_ViewReset(aw_view_t *v,const aw_view_rules_t *r);
/* One frame of the Toggle POV key (camera.lua updatePOV): held = the key is down. */
void AW_ViewPOV(aw_view_t *v,const aw_view_rules_t *r,int held,float dt);
/* A Toggle POV press released before the next frame saw it: one short press (CAMERA-POV-TAP-LOST-36). */
void AW_ViewPOVTap(aw_view_t *v,const aw_view_rules_t *r);
/* One frame of the idle clock and the vanity orbit (camera.lua updateIdleTimer + updateVanity):
 * input = any key, mouse or movement this frame; allowed = vanity may start (alive, in game, enabled). */
void AW_ViewIdle(aw_view_t *v,const aw_view_rules_t *r,int input,int allowed,float dt);
/* One frame of an orbit's hold on the view (the preview and vanity orbits: the mouse turns the camera, not the
 * player): VIEW (pitch, yaw, roll: the client's view angles) stays at ANCHOR, the player's heading, and what VIEW moved
 * from it this frame turns the camera (orbit_yaw, orbit_pitch). ENTERED: the orbit began this frame, its anchor is the
 * view now. FORCED: the game turned the player this frame (a script's SetAngle on the player, an arrival's facing,
 * aw_view, aw_aim: the server's set-angle message): that is the player's new heading, so it becomes the anchor and the
 * camera starts again from it (VIEW-VANITY-UNDOES-SET-VIEW-67; OpenMW apps/openmw/mwrender/camera.cpp Camera::setMode,
 * instantTransition: leaving an orbit the camera takes the player's own rotation, which a script's turn has set). */
void AW_ViewOrbitHold(aw_view_t *v,float view[3],float anchor[3],int entered,int forced);
/* May the vanity orbit run: switched on (or started by hand), a player body, and no combat playground or Arena
 * fight: the orbit's full view skips the playground's drawing, which also runs its clock (the sounds mode went
 * silent after 30 s without input, CREATURE-SOUNDS-CLIFFRACER-SILENT-58). */
int AW_ViewVanityAllowed(int enabled,int body,int arena);
/* Is the vanity orbit switched on (AW_ViewVanityAllowed's ENABLED): AUTOMATIC (aw_view_vanity) unless HELD (dbg vanish
 * photo holds the view: DBG-VANISH-PHOTO-MODE-72), or FORCED (started by hand: dbg vanitycamera on / now) */
int AW_ViewVanityEnabled(int automatic,int forced,int held);
/* PLAYER-VANITY-WALK-STUCK-67: what the player body's animation state lives through besides the body itself: the view
 * mode (first, third, the Toggle POV orbit, the vanity orbit, death), the movement type (walking, noclip), swimming,
 * whether play has the keys (a menu, the dialogue window or the console over it), whether the body is drawn. After
 * an idle vanity orbit the walk and run stayed stuck until a map load re-made the state; now a change of any of these
 * restarts it as a load does (AW_ViewBodyRestart). SIG with valid 0 (a new map) always counts as a change. 1 when NOW
 * differs from LAST; LAST becomes NOW. */
typedef struct {int valid,mode,movetype,swimming,playing,drawn;} aw_view_body_sig_t;
int AW_ViewBodySigChanged(aw_view_body_sig_t *last,const aw_view_body_sig_t *now);
/* The body's animation clocks back to their start, as a new map leaves them: the move group (no group, the next frame
 * picks it), the jump and landing state (none). */
void AW_ViewBodyRestart(aw_anim_play_t *play,aw_anim_air_t *air);
/* The wheel (camera.lua zoom): delta > 0 zooms in (10 per click in the original, here r->zoom_step). */
void AW_ViewZoom(aw_view_t *v,const aw_view_rules_t *r,float delta);
/* The camera stands behind the player (every mode but first person). */
int AW_ViewBehind(const aw_view_t *v);
/* WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73: the frame's list of entities to draw is made (cl_main.c CL_RelinkEntities) before
 * the view decides its camera (aw_view.c, from V_RenderView), and the list takes the player's body only while the camera
 * already stands outside the player. On the frame the camera moves out (the death camera's start, a switch to third
 * person, an orbit) the body was therefore missing for that one frame. This puts it in: when the camera was not behind
 * the player as the list was made (BEHIND_AT_LIST 0), is behind now (BEHIND_NOW) and the player's entity was in the
 * last update (IN_PACKET), DRAW(CTX) gives the body to draw (NULL: none, nothing added) and FURTHER(CTX, body) its other
 * parts and held items until NULL (at most 32, as the list's own loop); ADD(CTX, entry) puts one into the list (0: the
 * list is full, counted there). Returns the entries added; 0 in every other case, so the body is never listed twice. */
int AW_ViewBodyJoin(int behind_at_list,int behind_now,int in_packet,void *(*draw)(void *ctx),
                    void *(*further)(void *ctx,void *body),int (*add)(void *ctx,void *entry),void *ctx);
/* The way back: the list was made while the camera stood behind the player (BEHIND_AT_LIST), and in the same frame the
 * camera moved into the player (BEHIND_NOW 0: the death camera's end on a retry, a switch back to first person), so the
 * list holds the body, its parts and items, which would be drawn from the first-person eye beside the hands. The COUNT
 * entries for which OWN(CTX, i) is 1 are taken out, the others kept in their order (MOVE(CTX, to, from) moves one down);
 * returns the new count, COUNT unchanged in every other case. */
int AW_ViewBodyLeave(int behind_at_list,int behind_now,int count,int (*own)(void *ctx,int i),
                     void (*move)(void *ctx,int to,int from),void *ctx);
/* dbg drawlist: one frame's draw list written out, to name what a frame drew (the death camera's first frame first).
 * MODE is what is armed: nothing, the next frame, or the next frame the death camera starts. AW_DrawListDue gives 1 for
 * the frame to write and puts MODE back to nothing (one frame per arming); 0 otherwise. */
enum {AW_DRAWLIST_OFF, AW_DRAWLIST_NEXT, AW_DRAWLIST_DEATH};
int AW_DrawListDue(int *mode,int death_camera_started);
/* Where the entry at POS of the frame's list came from: the relink (before RELINK_END: the server's entities, the
 * temporary ones, and the body while the camera stood behind the player), the body join (before JOIN_END), or later in
 * the frame (the statics, the NPCs' copies drawn from parts, the scenery). */
enum {AW_DRAWN_RELINK, AW_DRAWN_JOIN, AW_DRAWN_LATER};
int AW_DrawListFrom(int pos,int relink_end,int join_end);
/* camera.cpp updatePosition: the distance after an obstacle at fraction (0..1) of the preferred
 * distance; the camera stays obstacle units in front of it. */
float AW_ViewObstacle(float preferred,float fraction,float obstacle);

/* ---- the death scene (PLAYER-DEATH-LIMBO-35, COMBAT-PLAYER-DEATH-FALL-33) ---- */
enum {AW_DEATH_NONE, AW_DEATH_FALLING, AW_DEATH_ASK, AW_DEATH_MAIN_MENU};
/* The choices: the original's Yes (load the most recent save) and No (main menu), and the
 * AmiWind quick retry of a lost fight (build-config switch, default on). */
enum {AW_DEATH_LOAD, AW_DEATH_MENU, AW_DEATH_RETRY, AW_DEATH_CHOICES};
typedef struct {
    int stage;
    float time, fall;     /* seconds since death; the death animation's length */
    float pause, lying, late;   /* the seconds the body lies before the question; those it has lain; those it is late */
    int lain;             /* the body lies */
    int choice[AW_DEATH_CHOICES], count, selection;
} aw_death_t;
/* The player's body as it is drawn: none plays the death (the first-person death view, no body in the image, no death
 * animation: its length counts alone), it falls, it lies. */
enum {AW_DEATH_BODY_NONE, AW_DEATH_BODY_FALLS, AW_DEATH_BODY_LIES};
#define AW_DEATH_LATE 2.0f   /* the most a body that falls holds the question back past its animation's length */
/* fall: the death animation's length; pause: the seconds the body lies there before the question (aw_death_pause). retry:
 * the quick retry is offered. saved: a save exists.
 * OpenMW askLoadRecent: with no save and no retry the game goes straight to the main menu. */
void AW_DeathBegin(aw_death_t *d,float fall,float pause,int retry,int saved);
/* DEATH-VIEW-FULL-SCREEN-79: the death camera's pitch T seconds into a fall of FALL seconds: from FROM (the player's own
 * at the death) to TO (down at the body where it lies), eased at both ends; TO once the fall has run. */
float AW_DeathPitch(float from,float to,float t,float fall);
/* Advance by DT with the body as BODY says (AW_DEATH_BODY_...) in this frame's picture; returns the stage. The prompt
 * appears when the death animation has finished (actors.cpp Result_DeathAnimJustFinished -> askLoadRecent) and the pause
 * after it: the body's own animation, not a clock beside it, which ran ahead of it by a frame when the frames' lengths
 * changed (DEATH-VIEW-FULL-SCREEN-79). */
int AW_DeathStep(aw_death_t *d,float dt,int body);
/* A key on the prompt: 1 left, 2 right, 3 accept, 4 yes, 5 no. Returns the chosen choice or -1. */
int AW_DeathKey(aw_death_t *d,int key);
void AW_DeathEnd(aw_death_t *d);

/* ---- engine part (aw_view.c) ---- */
#ifndef AW_VIEW_HOST_TEST
struct entity_s;
void AW_ViewInit(void);
void AW_ViewFrame(void);            /* once per client frame, before the view is set up */
int AW_ViewCamera(void);            /* replaces Chase_Update while the view is ours; 1 = done */
void AW_ViewRoll(void);             /* the third-person and death views keep the horizon level */
struct entity_s *AW_ViewBody(struct entity_s *ent);   /* the player's body for the drawn view entity, or NULL */
/* the race's height scale of the player's assembled body (aw_player_parts.h), 1 without one (MAGIC-SHELL-EGG-STYLE-67:
 * the shell on the player at the actor's own scale, as OpenMW's Npc::adjustScale scales the whole actor) */
float AW_ViewRaceHeight(void);
void AW_ViewInput(int key,int down);/* every key event: the idle clock, Toggle POV */
int AW_ViewKey(int key);            /* the death prompt's keys; 1 = used */
void AW_ViewDraw(void);             /* the death prompt */
int AW_ViewThirdPerson(void);       /* hands and torch model hidden */
int AW_ViewVanityFullscreen(void);   /* the vanity orbit (aw_vanity_fullview) and the death camera: full screen, no HUD */
int AW_DeathLocked(void);           /* the player is dead: no talk, activate, attack or movement */
int AW_DeathFalling(void);          /* he is dead and his body has not lain there for its pause yet: no box over it */
void AW_ViewSceneSpawn(void);       /* a new map: the death scene ends */
/* dbg cam orbit (aw_cam.c): around EDICT (0: the point) at FOCAL, RATE degrees a second; PHOTO: no HUD; DISTANCE > 0:
 * the camera that far from FOCAL (the gallery's turn framing its model), 0: as far as the view stands */
int AW_ViewOrbitStart(int edict,const float *focal,int photo,float rate,float distance);
void AW_ViewOrbitPending(int photo,float rate);   /* start on the crosshair target once a recall has arrived */
void AW_ViewOrbitEnd(int say);                    /* restores everything the orbit changed */
void AW_ViewOrbitSpeed(float rate);
int AW_ViewOrbitActive(void);
/* dbg cam pan / dbg cam track (aw_cam.c, docs/CAMERA_MARKS.md "Pan" and "Track"): camera shots on the orbit's camera
 * owner, from the view as it is now. The pan turns it about its own point by DEGREES (negative: the other way) at
 * SPEED degrees a second; the track glides it to TO (VIEW_TURN: how far its pitch and yaw turn on the way, NULL:
 * held) at SPEED map units a second; both hold HOLD seconds on the opening and the closing frame. 0 = not now (said
 * why). */
int AW_ViewPanStart(float degrees,float speed,float hold,int photo);
int AW_ViewTrackStart(const float *to,const float *view_turn,float speed,float hold,int photo);
/* The kind of camera move running: AW_VIEW_CAM_NONE, ORBIT, PAN, TRACK or FIXED. */
enum {AW_VIEW_CAM_NONE,AW_VIEW_CAM_ORBIT,AW_VIEW_CAM_PAN,AW_VIEW_CAM_TRACK,AW_VIEW_CAM_FIXED};
int AW_ViewCameraMove(void);
/* NPC-FACE-GALLERY-RANKED-73 (the NPC gallery's views for stills, aw_gallery.c): the camera owner's view held at ORIGIN
 * with ANGLES (pitch yaw roll) until AW_ViewOrbitEnd, the player detached as for the orbit; called again while it holds,
 * the camera moves there. PHOTO: the full view, no HUD. Quiet: no console line. 0 = not now (no live player). */
int AW_ViewFixedStart(const float *origin,const float *angles,int photo);
#endif
#endif
