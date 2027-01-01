/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_INSPECT_H
#define AW_INSPECT_H
void AW_InspectInit(void);
/* dbg cam orbit: the target under the rendered crosshair (aw_inspect.c). */
int AW_InspectTarget(int *edict,float *focal);
/* DBG-FIGHT-AIMS-FROM-FILM-CAMERA-79: the same pick along the player's own aim: from his eye, along his view, as his blow
 * takes them (aw_actor_clip.h AW_PlayerBlowView), whatever camera draws the picture (dbg cam fight, the third person).
 * FIGHTALL-CORPSE-HOLDS-CROSSHAIR-74: the ray goes through every edict PASS names (PASS NULL: through none). The automated
 * fight (aw_fight.c) is its one caller and passes the bodies: the original's blow never meets a dead actor
 * (OpenMW 0.53 mwmechanics/combat.cpp getHitContact 713 skips the dead; its line of sight, mwphysics/mtphysics.cpp
 * hasLineOfSight 754-772, tests the world, the ground and doors only), while the HUD's pin still names a body to loot. */
struct edict_s;
int AW_InspectTargetPast(int *edict,float *focal,int (*pass)(struct edict_s *e));
struct entity_s;
int AW_InspectFrameCentre(struct entity_s *candidate,float *out);
/* Optional hooks keep the ordinary input/render/server paths independent. */
extern int (*aw_inspect_buttons)(int bits);
extern int (*aw_inspect_crosshair)(void);
extern void (*aw_inspect_reset)(void);
/* DBG-NPCATTACK-NO-SWINGS-73, GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74: an automated player of the player's attack button
 * (the automated fight or autoheal of aw_fight.c, the gym's strike ring of aw_gym.c) takes the button by its own name
 * while it plays it (own 1) and lets go of that name only (own 0). While any name holds it the button passes to the hands
 * with the inspect HUD on and nothing is pinned; before, each of its presses was a pin and nothing swung. One that ends,
 * or a request that runs while another plays the button (dbg ready during the strike ring), never takes it from the
 * other: in v0.0.74-dev2 the stance request of the ring's own dbg ready wrote "no owner" over the ring's name, and every
 * press of the ring was a pin. The names are kept here only: no module writes them itself. */
void AW_InspectAttackOwn(const char *who,int own);
/* a player whose name changes (aw_fight.c: the fight's command, autoheal, none): lets go of *mine, takes want (NULL: none)
 * and keeps it in *mine; the same name again changes nothing. Names are matched by their pointer: each module's own. */
void AW_InspectAttackSwap(const char **mine,const char *want);
const char *AW_InspectAttackOwner(void);   /* the newest name holding the button, NULL when none */
/* The CHIM placement a view ray hits (INSPECT-CHIM-PLACEMENT-UNNAMED-42): a placed
 * model in a CHIM frame collides as the world, so the pin asks the frame which
 * placement record it was. Set by Chim_Init; NULL without a CHIM map. */
typedef struct {
    float fraction;               /* along start->end, as SV_Move reports it */
    unsigned pid,ref,model;       /* placement id, Morrowind reference (FRMR), model id */
    int cell_x,cell_y;            /* original exterior cell of the reference */
    float origin[3],yaw;          /* local units, degrees */
    char name[64];                /* the model's name in the CHIM index, "" if unread */
} aw_chim_pick_t;
extern int (*aw_chim_pick)(const float *start,const float *end,aw_chim_pick_t *out);
/* DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76: the loaded map's own placement of a Morrowind reference, either numbering (the
 * stable id, master index x 2^20 + number, or the merged master's number, x 2^22: tools/ref_identity.py), for dbg goto
 * ref and dbg tp id ref when the id table (tp-ids.lut) has no row of it: a static (a tree, a rock, a wall), which the
 * table leaves out (tools/tp_places_lut.py ID_KINDS). The loaded room's placements (resident: no read), else every chunk
 * of the loaded frame (a window: its frames) read again from its sector, its owned records a block at a time, until one
 * is of the reference. Defined by chim_room.c (ChimPlace_Find); asked only when a command runs, nothing kept but the
 * last frame placement found. 1 found; 0 not, OUT saying what was searched. */
typedef struct {
    unsigned pid,ref,model;       /* placement id, its record's reference (FRMR, piece bits kept), the store's model id */
    int searched;                 /* 0: no room and no frame loaded, nothing to look through */
    int room;                     /* 1 the loaded room's (its map units), 0 a frame's (the session's units) */
    int kept;                     /* 1 the frame placement found by the last search (nothing read again) */
    float origin[3];              /* its placed point */
    float mins[3],maxs[3];        /* its drawn box (the record's, rounded outward); a room's: every piece of it */
    char name[64];                /* the model's name in the CHIM index, "" if unread */
    long chunks,reads;            /* the frame chunks looked through and the reads made */
} aw_chim_found_t;
extern int (*aw_chim_place_find)(unsigned reference,aw_chim_found_t *out);
/* INSPECT-OVER-VIEWPORT-42: nothing is drawn over the 3D view, the stat bars or the weapon/magic
 * boxes. While inspect is on, aw_hud.c draws the hint and up to three lines of the pinned snapshot
 * underneath the health/magic/fatigue bars, at the bottom of the screen ("underneath the player
 * stats HUD", the maintainer); the bars, the boxes and the coordinate rows move up by
 * AW_INSPECT_LIFT pixels to make room, and screen.c grows the strip under the view to
 * AW_INSPECT_SB_LINES lines (the normal 48 + the lift). */
#define AW_INSPECT_LINE 128
#define AW_INSPECT_BOTTOM_LINES 4
#define AW_INSPECT_LINE_STEP 9
#define AW_INSPECT_LIFT (AW_INSPECT_BOTTOM_LINES*AW_INSPECT_LINE_STEP)
#define AW_INSPECT_SB_LINES (48+AW_INSPECT_LIFT)
/* aw_hud.c: AW_INSPECT_LIFT while the inspect lines are shown under the bars, else 0. */
int AW_InspectHudLift(void);
extern const char *(*aw_inspect_hint)(void);
extern int (*aw_inspect_strip)(char lines[][AW_INSPECT_LINE],int max,int width);
int AW_InspectEnabled(void);
/* dbg screenshot (aw_shotlog.c): the pinned rows joined by " | " into OUT; how many (0: nothing pinned) */
int AW_InspectPinnedLines(char *out,int size);
/* keys.c: the right (and middle) mouse button leaves inspect mode. */
extern int (*aw_inspect_key)(int key);
#endif
