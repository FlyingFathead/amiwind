/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_stormfx.h: the storm sprites (BLIGHT-WIND-SPRITES-68, v0.0.70). In an ash storm, a blight storm and a blizzard,
 * small cheap sprites fly almost horizontally across the view along the storm's wind (aw_weather.h AW_WeatherStorm:
 * the ash and the blight outward from Red Mountain, the blizzard its own north), over the scene: grey-brown in an ash
 * storm, red-brown in a blight storm, white and pale blue in a blizzard.
 *
 * Five looks to choose from, each an AmiWind adaptation of an id Software way of drawing cheap particles (the GPL
 * sources read as reference only, nothing copied; the file and function named with each):
 *   1 DOTS: Quake's particles (Quake r_part.c R_DrawParticles, d_part.c D_DrawParticle): a solid square, one to four
 *     pixels by the distance;
 *   2 STREAKS: the falling weather's streak (d_part.c D_DrawParticleStreak, pt_awstreak): a line back along the
 *     flight, its length by the speed, solid at the head and see-through behind it;
 *   3 TRAILS: Quake II's trails (client/cl_fx.c CL_DiminishingTrail: particles dropped behind a moving thing, fading
 *     out) drawn with its three see-through levels (ref_soft/r_part.c R_DrawParticle: 33 %, 66 %, opaque by the
 *     particle's alpha): the head opaque and three fading dots behind it;
 *   4 FLURRY: Quake III's snow flurry (code/cgame/cg_particles.c CG_ParticleSnowFlurry, P_WEATHER_FLURRY: front-facing
 *     flakes blown along a wind with a turbulent wobble, one in ten a large faint one): small round flakes, solid in the
 *     middle and see-through round it, and the large faint ones a third opaque;
 *   5 SPRITES: temporary sprite entities (Quake cl_tent.c, drawn as d_sprite.c draws a sprite: a picture with holes,
 *     sized by the distance, facing the view): a small 8 x 8 picture of our own (grit for the ash and the blight, a
 *     flake for the blizzard).
 *
 * The motes live in a box around the view (AW_STORMFX_HALF across, centred AW_STORMFX_AHEAD ahead of the eye): one that
 * leaves it on one side comes back on the other at a new place, so the count stays what the budget gives at no cost
 * of spawning. The budget: at most AW_STORMFX_MAX motes, each look's own default count (the setting can ask for any up
 * to the maximum), and at most a pixel budget a frame (the motes past it are left out and counted). No full-screen
 * pass, no library maths (68040: no sin, cos, pow; a 32-step wobble table). The rules (aw_stormfx_rules.c) and the
 * drawing (aw_stormfx_draw.c) take no engine state, so the game (aw_atmos.c, from R_DrawParticles) and DemoWind
 * (aw_demowind.c, effects 5 to 9) run the same code. */
#ifndef AW_STORMFX_H
#define AW_STORMFX_H

#define AW_STORMFX_MAX 192            /* motes at most (the count budget's ceiling) */
#define AW_STORMFX_PIXELS 4096        /* the pixel budget a frame (6.4 % of a 320 x 200 view) */

#define AW_STORMFX_OFF 0
#define AW_STORMFX_DOTS 1
#define AW_STORMFX_STREAKS 2
#define AW_STORMFX_TRAILS 3
#define AW_STORMFX_FLURRY 4
#define AW_STORMFX_SPRITES 5
#define AW_STORMFX_LOOKS 5
/* the setting's last value and its default (v0.0.70-dev7, the maintainer's choice of 29 November 2026 from the clips):
 * each storm its own look (AW_StormFxStormLook): the sprites in ash and blight storms, the streaks in blizzards; 1 .. 5
 * draw that one look in every storm, 0 none */
#define AW_STORMFX_BY_STORM 6

#define AW_STORMFX_NONE (-1)
#define AW_STORMFX_ASH 0
#define AW_STORMFX_BLIGHT 1
#define AW_STORMFX_BLIZZARD 2
#define AW_STORMFX_KINDS 3

/* the box, local units (a quarter of the original's) */
#define AW_STORMFX_AHEAD 64.0f        /* the box's centre ahead of the eye: most of it in sight, near enough to read */
#define AW_STORMFX_HALF 72.0f         /* its half width, across and along */
#define AW_STORMFX_HALF_Z 32.0f       /* its half height ... */
#define AW_STORMFX_MID_Z 4.0f         /* ... about a centre this far over the eye (eye - 28 .. eye + 36) */
/* the flight: the original's dust and sheets (ashcloud.nif and blightcloud.nif: Tx_Ash_Cloud / Tx_Blight_Cloud puffs at
 * 375 units a second, 93.75 either way; Bloodmoon's blizzard.nif: the Tx_BM_Blizzard_01 sheets at 300), a quarter; the
 * share downward our own (almost horizontal), with a little drift across the wind */
#define AW_STORMFX_ASH_SPEED 93.75f
#define AW_STORMFX_BLIZZARD_SPEED 75.0f
#define AW_STORMFX_SPEED_RANDOM 0.25f
#define AW_STORMFX_ASH_DOWN 0.10f
#define AW_STORMFX_BLIZZARD_DOWN 0.18f
#define AW_STORMFX_SIDE 0.08f
/* the looks' sizes */
#define AW_STORMFX_STREAK_SECONDS 0.10f   /* the streak from the head back to where it was then (9.4 units in the ash) */
#define AW_STORMFX_STREAK_PIXELS 64
#define AW_STORMFX_TRAIL_SECONDS 0.025f   /* the trail's dots apart */
#define AW_STORMFX_TRAIL_DOTS 3
#define AW_STORMFX_FLAKE 1.25f            /* the flurry's flake across; one in ten AW_STORMFX_FLAKE_BIG */
#define AW_STORMFX_FLAKE_BIG 4.0f
#define AW_STORMFX_WOBBLE 3.0f            /* the flurry's turbulence across the wind, units, ... */
#define AW_STORMFX_WOBBLE_RATE 48.0f      /* ... at this many of the 32 table steps a second (1.5 a second) */
#define AW_STORMFX_SPRITE 3.5f            /* the sprite across */
#define AW_STORMFX_SPRITE_TEXELS 8
#define AW_STORMFX_Z_CLIP 8.0f            /* d_iface.h PARTICLE_Z_CLIP */

typedef struct {
    float org[3],vel[3];       /* local units; local units a second */
    unsigned char shade;       /* 0 or 1: which of the kind's two colours */
    unsigned char big;         /* the flurry's large faint flake */
    unsigned char phase;       /* the flurry's wobble: its step in the 32-step table */
    unsigned char spare;
} aw_stormfx_mote_t;

typedef struct {
    aw_stormfx_mote_t mote[AW_STORMFX_MAX];
    int alive;                 /* the first ALIVE motes fly */
    int kind;                  /* AW_STORMFX_ASH .. AW_STORMFX_BLIZZARD, AW_STORMFX_NONE */
    float wind[2];             /* unit: where the wind blows to */
    float centre[3];           /* the box's centre at the last step */
    float wobble_clock;        /* the wobble's steps (0 .. 32) */
    unsigned int seed;
    unsigned long spawned,wrapped;
} aw_stormfx_t;

/* the view a frame is drawn in: the 3D view's pixels (the game) or the whole screen (DemoWind) */
typedef struct {
    unsigned char *buffer;     /* the screen pixel X, Y is buffer[Y*rowbytes+X] (Quake's d_viewbuffer, d_scantable) */
    int rowbytes;
    short *zbuffer;            /* the depth of the nearer surfaces (izi) at zbuffer[Y*zwidth+X], NULL for none */
    int zwidth;
    int left,top,right,bottom; /* the view's pixels on the screen, inclusive */
    float origin[3];           /* the eye */
    float right_axis[3],up_axis[3];   /* scaled by the projection (Quake's r_pright, r_pup) */
    float forward[3];          /* unit (r_ppn) */
    float xcenter,ycenter;
    float scale;               /* the pixels a unit at a distance of one (Quake's xscaleshrink) */
    int pix_shift,pix_min,pix_max;    /* Quake's particle sizes by the distance (d_pix_*) */
    const unsigned char *night;       /* d_nightshade for solid colours, NULL for none */
} aw_stormfx_view_t;

/* the colours the kind is drawn in */
typedef struct {
    unsigned char solid[2];                       /* the two shades' nearest palette entries */
    const unsigned char *blend66[2],*blend33[2];  /* 256: the colour behind -> two thirds / a third of the shade's way */
    const unsigned char *sprite;                  /* 8 x 8: 0 a hole, 1 and 2 the shades, 3 the first two thirds */
} aw_stormfx_paint_t;

typedef struct {
    unsigned long drawn;       /* motes drawn */
    unsigned long pixels;      /* pixels written */
    unsigned long over;        /* motes left out past the pixel budget */
    unsigned long hidden;      /* motes behind the eye, off the view or wholly behind nearer surfaces */
} aw_stormfx_count_t;

/* ---- the rules (aw_stormfx_rules.c) ---- */
/* the storm kind of what falls (aw_weather.h AW_PRECIP_*) in WEATHER (AW_WEATHER_*): the ash of an ash storm, the ash of
 * a blight storm, a blizzard; AW_STORMFX_NONE for rain, snow and nothing */
int AW_StormFxKind(int precip,int weather);
/* the kind's colour SHADE 0 or 1 */
void AW_StormFxColour(int kind,int shade,int rgb[3]);
/* the look's own count, and its name for the status line and DemoWind (AW_STORMFX_BY_STORM: the setting's name) */
int AW_StormFxLookCount(int look);
const char *AW_StormFxLookName(int look);
/* the look storm KIND is drawn in by default (AW_STORMFX_BY_STORM): AW_STORMFX_SPRITES for the ash and the blight,
 * AW_STORMFX_STREAKS for the blizzard; AW_STORMFX_OFF for none */
int AW_StormFxStormLook(int kind);
/* the look drawn in storm KIND for the setting SETTING (aw_stormfx: 0 off, 1 .. AW_STORMFX_LOOKS that look in every
 * storm, AW_STORMFX_BY_STORM the storm's own); AW_STORMFX_OFF for anything else */
int AW_StormFxLookFor(int setting,int kind);
const char *AW_StormFxKindName(int kind);
/* the motes to fly: ASKED (0: the look's own count) capped at AW_STORMFX_MAX, by the storm's STRENGTH of STEPS */
int AW_StormFxBudget(int look,int asked,int strength,int steps);
/* a mote's flight in KIND's wind WIND (unit) with the draws R_SPEED, R_SIDE (-1 .. 1) */
void AW_StormFxVelocity(int kind,const float wind[2],float r_speed,float r_side,float vel[3]);
/* one step of SECONDS (at most a quarter of a second counts): WANT motes fly in KIND's WIND in the box ahead of EYE
 * (FORWARD: the view's direction); the flurry (LOOK) wobbles; a kind change starts the box afresh */
void AW_StormFxStep(aw_stormfx_t *s,int kind,int look,const float wind[2],const float eye[3],const float forward[3],
                    int want,float seconds);
/* the 32-step wobble table, -127 .. 127 (a sine, written out: no library maths) */
extern const signed char aw_stormfx_wobble[32];

/* ---- the drawing (aw_stormfx_draw.c) ---- */
/* the alive motes of S in LOOK over the view V in PAINT's colours, at most PIXELS pixels (0: AW_STORMFX_PIXELS); the
 * counts added to OUT (may be NULL); returns the pixels written */
unsigned long AW_StormFxDraw(const aw_stormfx_t *s,int look,const aw_stormfx_view_t *v,const aw_stormfx_paint_t *paint,
                             unsigned long pixels,aw_stormfx_count_t *out);
/* the sprites' pictures by kind (8 x 8, the codes of aw_stormfx_paint_t.sprite) */
extern const unsigned char aw_stormfx_sprite_grit[AW_STORMFX_SPRITE_TEXELS*AW_STORMFX_SPRITE_TEXELS];
extern const unsigned char aw_stormfx_sprite_flake[AW_STORMFX_SPRITE_TEXELS*AW_STORMFX_SPRITE_TEXELS];

/* ---- the game and DemoWind (aw_stormfx.c, the engine) ---- */
#define AW_STORMFX_LEVEL_66 171       /* the see-through levels of 256 (Quake II: 66 % and 33 %) */
#define AW_STORMFX_LEVEL_33 85
#define AW_STORMFX_TABLE_ENTRIES 1024 /* two shades x two levels x 256 colours */
typedef struct {
    unsigned char table[2][2][256];   /* [shade][0: two thirds, 1: a third][the colour behind] */
    aw_stormfx_paint_t paint;
    int kind;                         /* the kind built for, AW_STORMFX_NONE before the first */
    int built;                        /* entries ready, 0 .. AW_STORMFX_TABLE_ENTRIES */
} aw_stormfx_colours_t;
/* up to STEPS more of KIND's see-through entries (a palette search each: 16 a frame in play, all at once in
 * DemoWind); a new kind starts again with its solid colours; 1 when every entry is ready */
int AW_StormFxColoursStep(aw_stormfx_colours_t *c,int kind,int steps);
void AW_StormFxInit(void);            /* the settings and the hook in R_DrawParticles (aw_atmos.c AW_AtmosInit) */
void AW_StormFxUpdate(void);          /* a client frame outdoors (aw_atmos.c AW_AtmosUpdate) */
void AW_StormFxIndoors(void);         /* in a room or with no world: none fly */
void AW_StormFxStatus(void);          /* its line of dbg atmos status */
int AW_StormFxLookSetting(void);      /* the setting (aw_stormfx), 0 .. AW_STORMFX_BY_STORM */
int AW_StormFxCountSetting(void);     /* the setting's count (aw_stormfx_count), 0: each look's own */

#endif
