/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_efx.h: the original's effect activators, one effect per kind (EFFECT-ACTIVATORS-DRAWN-72, v0.0.72). Morrowind places
 * waterfall mist, water spray, steam, smoke and rising bubbles as activators whose models hold a particle system and no
 * solid shape. Each KIND is designed once by the builder from its own model's particle system (tools/effect_kinds.py:
 * id1/world/efx.dat, one design a kind, its numbers; id1/world/efx.spr, the designs' frames, one Quake sprite, as the
 * glow's world/glow.awg and glow.spr) and drawn here, wherever the original places it:
 *   AW_EFX_PLUME   the mist and the water spray: the particles thrown out and pulled back down, baked into one plume
 *                  seen from the side, its frames cycled (as the Ghostfence glow), one sprite facing the view;
 *   AW_EFX_PUFFS   steam and smoke: the smoke's puffs (aw_atmos.c before v0.0.72, the same numbers: AW_EfxPuffAge),
 *                  rising the emitter's rise along its direction in its particle life, growing, their frames thinning;
 *   AW_EFX_RISING  bubbles: the system's live bubbles rising their life and growing as the original's.
 * The rules (aw_efx_rules.c) and the drawing (aw_efx_draw.c) take no engine state, so the game and DemoWind (aw_demowind.c,
 * effects 10 to 14) run the same code; tests/aga_efx_test.c draws into a small buffer. The drawing: each sprite projected
 * as Quake projects a particle (one divide), its frame scaled onto the screen, palette index 255 a hole, hidden pixel by
 * pixel by the nearer surfaces (the depth buffer, never written). Two budget rules: AW_EfxDraw (DemoWind's first
 * sessions; aw_efx_rule 0) gives the frame's pixels to the nearest first, a sprite past them thinned (every other
 * pixel, then every fourth) and past that left out; AW_EfxDrawKinds (the default from v0.0.72-dev5, aw_efx_rule 1)
 * gives each kind its own budget and spreads it over all of the kind's sprites, the smallest first, each at the densest
 * of AW_EFX_LEVELS screen doors its share fits, so a kind near the view is drawn whole, its large near sprites with
 * fewer, wider-spaced pixels, instead of one drawn and the rest left out. The game places them (aw_efx_world.c): the
 * rooms' effect rows (aw_efx entities of the room maps) and the outdoor table (world/efx.awe). No library maths (68040:
 * no sin, cos, sqrt).
 * THE HAZE (MIST-STATIC-WHITE-SCREEN-79, v0.0.79): the mist statics of tombs and caves (the mist's variants, AW_EfxHazes)
 * are the one plume not drawn in its frame's own colours. A frame is the mist's cover dithered with a 4 x 4 ordered
 * matrix, drawn full bright: in a dark tomb an upright screen of white squares in a checker, as bright far as near. The
 * original shows many faint layers (its particle texture's most opaque texel is 51 of 255) in the room's light. So the
 * haze's frames are turned back from the dither into the cover (AW_EfxHazeFrames, once at load, in place), falling to
 * nothing over their outer quarter, and drawn as scattered single pixels that stand still on the screen, as many as the
 * cover says, fewer with distance (AW_EfxHazeShare), each tinting what is behind it part of the way to the mist's
 * colour in the room's light at its place (AW_EfxHazeShade, AW_EfxSeeThrough). It visits at most half the pixels the
 * same sprite visits drawn as a plume, and writes fewer. */
#ifndef AW_EFX_H
#define AW_EFX_H

#define AW_EFX_MIST 1
#define AW_EFX_SPRAY 2
#define AW_EFX_STEAM 3
#define AW_EFX_SMOKE 4
#define AW_EFX_BUBBLES 5
/* the sparkle (FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72): an activator chosen by its MODEL, not its id (tools/chim/
 * room_effects.py MODEL_KINDS: i/active_dag_port10.nif, the death sparkles in Dagoth Ur's Facility Cavern), its two
 * particle systems pulled toward each other's emitter, baked over the systems' own cycle (a plume whose frames are the
 * cycle's moments, tools/effect_kinds.py bake_cycle); a room's alone, so DemoWind keeps its five (DW_EFX_KINDS) */
#define AW_EFX_SPARKLE 6
#define AW_EFX_KINDS 6

#define AW_EFX_PLUME 1
#define AW_EFX_PUFFS 2
#define AW_EFX_RISING 3

/* id1/world/efx.dat, the designs (tools/effect_kinds.py AWX_*: no pixels, so the image's palette overlay passes it by),
 * and id1/world/efx.spr, their frames (a Quake sprite of single frames, each its own size: the overlay keeps its pixels
 * off the sky bank as it does every sprite's) */
#define AW_EFX_PATH "world/efx.dat"
#define AW_EFX_FRAMES_PATH "world/efx.spr"
#define AW_EFX_MAGIC "AWX1"
/* OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72 (v0.0.72): version 2, the design row 32 -> 40 bytes, the rising look's motion
 * appended (byte 32 on: tools/effect_kinds.py AWX_DESIGN); every byte before it as in version 1, which is still read
 * (AW_EFX_DESIGN_V1 rows, the motion 0) */
#define AW_EFX_VERSION 2
#define AW_EFX_HEAD 16
#define AW_EFX_DESIGN 40
#define AW_EFX_DESIGN_V1 32
#define AW_EFX_IDSP_HEAD 36                 /* the sprite's header (tools/effect_kinds.py IDSP_HEAD) */
#define AW_EFX_IDSP_FRAME 20                /* a single frame's header (IDSP_FRAME) */
#define AW_EFX_DESIGNS_MAX 32
#define AW_EFX_FRAMES_MAX 128
#define AW_EFX_SIDE_MAX 128
#define AW_EFX_BYTES_MAX 65536              /* the two files together */
#define AW_EFX_HOLE 255

#define AW_EFX_LOCAL 0.25f            /* local units an original unit */
#define AW_EFX_PUFF_GROW 1.5f         /* a puff's width grows by this share over its life (the smoke's) */
#define AW_EFX_RISING_MAX 16          /* bubbles of one emitter at most */
#define AW_EFX_RISING_SPREAD 0.2f     /* a bubble's drift across its rise (the cone's 0.07 + 0.21 radians, about) */
#define AW_EFX_BOX_STEP 4.0f          /* original units a step of the start box's bytes 32 and 33 */
#define AW_EFX_RING 1                 /* byte 39's bit: thrown all round the direction at the cone's angle */
/* byte 39's bit: byte 36 is the throw's angle off its direction (0 to 90 degrees in 255 steps of AW_EFX_WIDE_STEP
 * radians), not the tangent, and RISE is the whole speed x life (the lava sparks': thrown 72 and 88 degrees off their
 * axis, past what a tangent byte holds) */
#define AW_EFX_WIDE 2
#define AW_EFX_WIDE_STEP 0.0061599855f   /* a quarter turn / 255 */
#define AW_EFX_QUARTER 1.5707963f
#define AW_EFX_SPRITES_MAX 64         /* sprites drawn in one call (AW_EfxDrawApart: each of its two parts) */
/* THE ROWS OF A FRAME (LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72, v0.0.72): the nearest AW_EFX_DRAW_MAX rows emit, nearest
 * first, into the frame's AW_EFX_SPRITES_MAX sprites. A row of a thrown design (aw_efx_design_t apart) emits
 * AW_EFX_RISING_MAX particles, so the rows of the lava sparks and the Sotha Sil lights' sparks took the places and the
 * sprites of the steam, smoke and mist rows drawn before them (measured 8 December 2026 on the game data: the lava river
 * steam's sparks left rows out in 47.7 % of the views of Akulakhan's Chamber; the Sotha Sil sparks left the Dome of
 * Serlyn's steam without a sprite in 38.7 %). Apart (aw_efx_apart 1, AW_EfxChoose), the thrown rows have
 * AW_EFX_APART_MAX places of their own, AW_EFX_SPRITES_MAX sprites of their own and their own budget
 * (AW_EfxDrawApart): the other rows are chosen, emit and are budgeted exactly as with no thrown row in view. Four
 * places: AW_EFX_SPRITES_MAX / AW_EFX_RISING_MAX, so every thrown row that emitted a sprite under the one choice (at
 * most four can: each takes 16 of the 64) is among the four nearest. */
#define AW_EFX_DRAW_MAX 16
#define AW_EFX_APART_MAX 4
#define AW_EFX_TURN_MAX 1.25f         /* a placement's turn (cos, sin) at most this long (aw_efx_world.c efx_row_ok: its
                                         square under 1.5) */
#define AW_EFX_PIXELS 6000            /* the pixels visited a frame (9.4 % of a 320 x 200 view): the plan's budget */
#define AW_EFX_Z_CLIP 8.0f            /* d_iface.h PARTICLE_Z_CLIP */
/* MIST-STATIC-WHITE-SCREEN-79: the haze (the module text) */
#define AW_EFX_HAZE_COVER 64          /* a haze texel's full cover, and its full share near by */
#define AW_EFX_HAZE_NEAR 256.0f       /* local units: the haze is full up to here, past it as 1 / its depth (an eighth
                                         at aw_efx_range's 2048) */
/* AW_EfxDrawKinds: the screen doors (a sprite's level: 0 every pixel, 1 a checker of half, 2 every other row's half, 3
 * an eighth, 4 a sixteenth, 5 a thirty-second, 6 one in 64, each row's start staggered), a level's cost the sprite's
 * area shifted right by it; and each kind's budget of pixels visited a frame, from DemoWind's costs (sessions s4 and
 * s6, v0.0.72-dev5: six plumes of mist or spray at most 5,928 px, four steam or smoke emitters 5,434 to 5,880 px past
 * steam's planned 3,000, forty bubbles 331 px; at most 0.08 ms a frame, so the pixels, not the time, are the limit):
 * mist and spray the plan's whole frame (one plume kind is what a waterfall or a fountain shows), steam and smoke
 * half of it, the bubbles a sixth; the frame's own budget (aw_efx_pixels, AW_EFX_PIXELS) caps their sum, each kind's
 * share cut in proportion when several kinds are in view. */
#define AW_EFX_LEVELS 7
#define AW_EFX_BUDGET_MIST 6000
#define AW_EFX_BUDGET_SPRAY 6000
#define AW_EFX_BUDGET_STEAM 3000
#define AW_EFX_BUDGET_SMOKE 3000
#define AW_EFX_BUDGET_BUBBLES 1000
/* the sparkle: one plume a placement, a thin column (about 64 x 10 texels a frame, original 30 x 220 units), a sixth
 * of the frame as the bubbles (estimated from its frame size, not yet measured in DemoWind or the game) */
#define AW_EFX_BUDGET_SPARKLE 1000

typedef struct {
    int kind,look,frame0,frames,fps,count,additive;
    /* PARTICLE-STATICS-LIGHTS-NOT-DRAWN-72 (v0.0.72): 0 the kind's own design, else the look of the particles of a
     * model the rooms keep as a model of their own (tools/effect_kinds.py VARIANTS: the mist statics, the censers, the
     * kept steam), drawn where a row asks for that variant of the kind (AW_EfxDesignOf); the design row's byte 29, 0 in
     * every table before it */
    int variant;
    unsigned char rgb[3];             /* the colour its particles show (tools/particle_emitters.py emitter_colour): the
                                         steam's and the smoke's puffs are drawn see-through in it (AW_EfxSeeThrough) */
    float width,height;               /* original units: a plume's extent; a puff's or a bubble's particle size */
    float centre[3];                  /* the plume's centre from its model's origin, model frame, original units (the game
                                         turns it by the placement's turn and scales it: aw_efx_world.c) */
    float rise,life,grow;             /* original units over a life; seconds; seconds (0 none) */
    float dir[3];                     /* unit, model frame */
    float rate;                       /* births a second */
    /* OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72 (v0.0.72): the rising look moving as the original's particles (version 2's
     * bytes 32 to 38; all 0, as in every version 1 row and every design of a kind's own, MOVES 0: the rule of before).
     * A particle is born at a place in the start box (BOX: its two sides, original units, model frame), thrown along
     * DIR at the speed RISE / LIFE (each its own share of SPREAD faster or slower) and across it within CONE of that
     * speed (the tangent of the spread's angle; RING: at CONE exactly, all round, byte 39's AW_EFX_RING), pulled
     * along the vertical by PULL (original units a second squared, + up; the winds), and shrinks to nothing over the
     * last FADE of its life (a share); place = birth + throw x t + pull x t x t / 2. SHOWN: the seconds of its life
     * it is drawn, its life, or less when a throw up is pulled back down to its birth height (a mire's bubbles fall
     * back under the mud; a throw down pulled up lives its whole life). ALONG: the share of the speed along DIR, 1;
     * a WIDE design's (byte 39's AW_EFX_WIDE) the cosine of its angle, its CONE then the sine (the speed across). */
    int moves,ring;
    float box[2],pull,cone,spread,fade,speed,shown,along;
    /* THE THROWN PARTICLES (LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72, v0.0.72), set by AW_EfxParse for a design that moves
     * (all 0 otherwise). APART: thrown all round (MOVES and RING: the lava sparks and the Sotha Sil lights' sparks), a
     * row of it chosen and drawn apart from the nearest rows (AW_EfxChoose, AW_EfxDrawApart). TRAVEL: the farthest a
     * particle of it gets from its emitter, original units, at most (half its start box's two sides, its fastest throw
     * over its shown life and the pull's half t x t, for a placement turned by a turn up to AW_EFX_TURN_MAX). TALL: its
     * frames' greatest height / width. DOT: 1 when each of its frames draws nothing on a square of one or two pixels a
     * side (the texels such a square samples, aw_efx_draw.c place and blit: the middle and the quarters, all holes: the
     * lava sparks' glints), so a particle of it under a pixel each way shows nothing (AW_EfxDotDepth). */
    int apart,dot;
    float travel,tall;
} aw_efx_design_t;

typedef struct {
    int width,height;
    const unsigned char *pixels;      /* width x height palette indices, AW_EFX_HOLE a hole */
} aw_efx_frame_t;

typedef struct {
    int designs,frames;
    aw_efx_design_t design[AW_EFX_DESIGNS_MAX];
    aw_efx_frame_t frame[AW_EFX_FRAMES_MAX];
    unsigned long bytes;              /* the two files' */
} aw_efx_table_t;

/* one sprite of a frame: AT its centre (local units), WIDTH across (local units; the height by the frame's shape) */
typedef struct {
    float org[3];
    float width;
    int frame;                        /* an index of aw_efx_table_t.frame */
    int kind;                         /* its design's kind (AW_EfxEmit): AW_EfxDrawKinds' budget */
    /* SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72: NULL, each texel drawn in its own colour (AW_EfxEmit sets it so); else a
     * see-through table (256: the colour behind -> part of the way to the emitter's colour, AW_EFX_SEE_*), each texel
     * of the frame drawing table[the colour behind], so the scene shows through the puff */
    const unsigned char *blend;
    /* filled by AW_EfxDraw and AW_EfxDrawKinds */
    float zi;
    int x0,y0,x1,y1;
    short thin;
    /* MIST-STATIC-WHITE-SCREEN-79: 0 (AW_EfxEmit sets it so): the frame's texels are colours; 1: its texels are the cover
     * (AW_EfxHazeFrames), drawn as scattered pixels through BLEND (none without one) */
    short haze;
    long area;
} aw_efx_sprite_t;

/* the view a frame is drawn in: the 3D view (the game) or the whole screen (DemoWind), as aw_stormfx_view_t plus the
 * vertical scale */
typedef struct {
    unsigned char *buffer;            /* pixel X, Y is buffer[Y*rowbytes+X] */
    int rowbytes;
    short *zbuffer;                   /* the nearer surfaces' depth (izi), NULL for none */
    int zwidth;
    int left,top,right,bottom;        /* inclusive */
    float origin[3];
    float right_axis[3],up_axis[3];   /* scaled by the projection (Quake's r_pright, r_pup) */
    float forward[3];                 /* unit */
    float xcenter,ycenter;
    float xscale,yscale;              /* pixels a unit at a distance of one, across and up (xscaleshrink, yscaleshrink) */
    const unsigned char *night;       /* a colour remap (d_nightshade), NULL for none */
} aw_efx_view_t;

typedef struct {
    unsigned long sprites;            /* sprites asked for */
    unsigned long drawn;              /* drawn (a pixel or more written) */
    unsigned long thinned;            /* drawn thinned (past the budget at full) */
    unsigned long over;               /* left out past the budget */
    unsigned long hidden;             /* behind the eye, off the view or wholly behind nearer surfaces */
    unsigned long visited;            /* pixels visited */
    unsigned long pixels;             /* pixels written */
} aw_efx_count_t;

/* ---- the rules (aw_efx_rules.c) ---- */
/* the designs RAW (SIZE bytes) and their frames SPR (SPR_SIZE bytes), both kept by the caller while T is used, into T:
 * 1, or 0 with *WHY (may be NULL) */
int AW_EfxParse(const unsigned char *raw,unsigned long size,const unsigned char *spr,unsigned long spr_size,
                aw_efx_table_t *t,const char **why);
/* the first design of KIND and VARIANT, -1 for none (a row of a variant the table lacks draws nothing) */
int AW_EfxDesignOf(const aw_efx_table_t *t,int kind,int variant);
/* the kind's own design (its variant 0: AW_EfxDesignOf(T,KIND,0)), -1 for none; DemoWind draws these */
int AW_EfxDesignOfKind(const aw_efx_table_t *t,int kind);
const char *AW_EfxKindName(int kind);
const char *AW_EfxLookName(int look);
/* a puff's age (0 .. 1 of its life) at CLOCK seconds: PUFF of PUFFS, a third of a life apart, seeded by SEED (the
 * smoke table's own numbers, aw_atmos.c, as its puffs had them before the rule was shared in v0.0.72) */
float AW_EfxPuffAge(double clock,float life,int puff,int puffs,int seed);
/* the frame of a puff of AGE among FRAMES (thinning as it rises) */
int AW_EfxPuffFrame(float age,int frames);
/* SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72: how far a puff covers the scene behind it, AW_EFX_SEE_66 or AW_EFX_SEE_33 (the
 * storm sprites' two see-through levels, aw_stormfx.h AW_STORMFX_LEVEL_*: Quake II's 66 % and 33 %). The original's
 * smoke and steam emitters fade their particles out over their life (read on the game data, 7 December 2026: 16 of the
 * 21 models the smoke table rows, 526 of its 531 rows, have colour keys whose alpha falls to 0 by the end of the life),
 * so a puff in the first half of its life (FRAME below half of FRAMES) covers two thirds and in the second half a
 * third; a FAINT one (steam: its particle texture's most opaque texel, 68 of 255, is about half the smoke's 119) a
 * third all its life. With the puffs' width 2 (AW_EfxPuffWidth) a faint one covers AW_EFX_SEE_44 in its first half and
 * a third in its second (the level measured with puffs that wide: the original's ex_volcano_steam covers 0.365 of its
 * plume's lower half and 0.117 of its upper half, puffs twice as wide 0.306 / 0.126 at a third all their life and
 * 0.376 / 0.132 so); the smoke's levels are the same at either width. */
#define AW_EFX_SEE_66 171
#define AW_EFX_SEE_44 112
#define AW_EFX_SEE_33 85
int AW_EfxPuffLevel(int frame,int frames,int faint);
/* SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72 (v0.0.76): the puffs' width, the saved setting aw_puff_width (aw_atmos.c, set each
 * frame by AW_AtmosUpdate): 1 (the default) a puff is its particle size across, as before; 2 twice that, as the
 * original's particle, a view-facing square whose corners lie the size from its centre along each axis (osgParticle
 * 3.6.5 ParticleSystem::drawImplementation, the size times the square root of the detail, 1, along unit axes; OpenMW's
 * nifloader sets LOCAL_COORDINATES and the size from the system's own). Measured on a side view of the original's
 * particles at their steady state, a chimney's three puffs at the size alone cover 0.126 of the lower half of the
 * original's plume against its 0.446, at twice it 0.466. It changes the puffs only (the smoke table's, aw_atmos.c, and
 * the steam and smoke designs', AW_EfxEmit), never the plumes or the bubbles. Any other value is 1. */
void AW_EfxPuffWidthSet(int width);
int AW_EfxPuffWidth(void);
/* the frames of a Quake sprite of single frames SPR (SIZE bytes, kept by the caller) into T (its designs none): 1, or
 * 0 with *WHY (the effect kinds' frames are read so; the smoke's puff sprite world/smoke.spr too) */
int AW_EfxFrames(const unsigned char *spr,unsigned long size,aw_efx_table_t *t,const char **why);
/* the sprites of one emitter of DESIGN at AT (local units; a plume: its centre) along DIR (unit; NULL the design's), its
 * size times SCALE, at CLOCK seconds, SEED its place: at most MAX into OUT; returns how many */
int AW_EfxEmit(const aw_efx_table_t *t,int design,const float at[3],const float dir[3],float scale,double clock,int seed,
               aw_efx_sprite_t *out,int max);
/* AW_EfxEmit with the placement's TURN about the vertical (cos, sin: where the model's +X points; NULL none), which a
 * design that moves (aw_efx_design_t moves) turns its start box by; AW_EfxEmit is this with no turn */
int AW_EfxEmitTurned(const aw_efx_table_t *t,int design,const float at[3],const float dir[3],const float turn[2],
                     float scale,double clock,int seed,aw_efx_sprite_t *out,int max);
/* LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72: the rows that emit in a frame, of COUNT candidates (each in front of the view,
 * within its range and not disabled: the caller's tests) in the rows' order, D2 each one's squared distance and THROWN
 * (may be NULL: none) 1 for a row of a thrown design (aw_efx_design_t apart). With APART 0 the rule of before: the
 * nearest AW_EFX_DRAW_MAX of all into NEAREST; with APART the thrown ones are left out of those and their nearest
 * AW_EFX_APART_MAX go into THROWN_ROWS (*NTHROWN; 0 with APART 0). Candidate numbers, nearest first, of equals the
 * earlier first. Returns how many are in NEAREST. */
int AW_EfxChoose(const float *d2,const unsigned char *thrown,int count,int apart,int *nearest,int *thrown_rows,
                 int *nthrown);
/* LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72: the depth along the view (local units) at and past which no particle of the
 * design D, scaled SCALE, writes a pixel in a view of XSCALE and YSCALE (pixels a unit at a depth of one, across and
 * up): its widest particle, its TRAVEL nearer to the eye at most, is under a pixel each way there, and its frames draw
 * nothing on such a square (DOT). 0 when there is no such depth (a design that does not move, or whose frames show a
 * texel at a pixel or two). */
float AW_EfxDotDepth(const aw_efx_design_t *d,float scale,float xscale,float yscale);
/* MIST-STATIC-WHITE-SCREEN-79: the haze (the module text). AW_EfxHazes: the design D is drawn as haze: a plume of the
 * mist with a variant of its own, the mist statics' two (tools/effect_kinds.py VARIANTS); a waterfall's mist (variant 0)
 * and every other kind are not. AW_EfxHazeFrames: the frames of T's haze designs, in the writable frames SPR that
 * AW_EfxParse read T from, once: each texel the share of the 4 x 4 texels round it that are not holes (the dither's
 * cover), times a fall to nothing over the outer quarter of each side, 1 to AW_EFX_HAZE_COVER, or AW_EFX_HOLE for none.
 * AW_EfxHazeShare: how much of the cover is drawn at the depth 1 / ZI, 1 to AW_EFX_HAZE_COVER. AW_EfxHazeShade: the
 * colour RGB in the light LIGHT (0 to 255, a room's static light) into OUT, in four steps, so a room's mists share the
 * see-through colours (AW_EFX_SEE_COLOURS); the darkest a quarter, so the few dots still show faintly over a floor at
 * the light tables' darkest row (0.15: tools/prepare_quake.py colormap_bytes). */
int AW_EfxHazes(const aw_efx_design_t *d);
void AW_EfxHazeFrames(aw_efx_table_t *t,unsigned char *spr);
int AW_EfxHazeShare(float zi);
void AW_EfxHazeShade(const unsigned char rgb[3],int light,unsigned char out[3]);

/* ---- the drawing (aw_efx_draw.c) ---- */
/* N sprites of T over the view V, the budget of PIXELS visited (0: AW_EFX_PIXELS) to the nearest first, drawn far to
 * near; the counts added to OUT (may be NULL); returns the pixels written */
unsigned long AW_EfxDraw(const aw_efx_table_t *t,aw_efx_sprite_t *s,int n,const aw_efx_view_t *v,unsigned long pixels,
                         aw_efx_count_t *out);
/* N sprites of T over the view V, each kind its BUDGET (AW_EFX_KINDS pixels visited, by kind - 1; NULL: the
 * AW_EFX_BUDGET_* numbers), their sum capped at PIXELS (0: AW_EFX_PIXELS), each kind's share spread over its sprites
 * (the module text), drawn far to near; a sprite without a kind is left out; the counts added to OUT (may be NULL);
 * returns the pixels written */
unsigned long AW_EfxDrawKinds(const aw_efx_table_t *t,aw_efx_sprite_t *s,int n,const aw_efx_view_t *v,
                              const unsigned long *budget,unsigned long pixels,aw_efx_count_t *out);
/* LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72: two parts, S[0 .. FIRST) the nearest rows' sprites and S[FIRST .. N) the
 * thrown rows' (AW_EfxChoose), each at most AW_EFX_SPRITES_MAX, each under its own budget by the rule RULE (1
 * AW_EfxDrawKinds': each kind its BUDGET, NULL the AW_EFX_BUDGET_* numbers, their sum capped at PIXELS; 0 AW_EfxDraw's:
 * PIXELS to the nearest first; PIXELS 0: AW_EFX_PIXELS), so each part's sprites get the levels they get drawn alone;
 * all drawn together far to near (a nearer covers a farther, whichever part it is in); the counts added to OUT (may be
 * NULL); returns the pixels written. FIRST = N is AW_EfxDrawKinds (RULE 1) or AW_EfxDraw (RULE 0), pixel for pixel. */
unsigned long AW_EfxDrawApart(const aw_efx_table_t *t,aw_efx_sprite_t *s,int n,int first,const aw_efx_view_t *v,
                              int rule,const unsigned long *budget,unsigned long pixels,aw_efx_count_t *out);

/* ---- the game (aw_efx_world.c; the engine only) ---- */
int AW_EfxWorldRule(void);                     /* aw_efx_rule: 1 AW_EfxDrawKinds (the default), 0 AW_EfxDraw */
unsigned long AW_EfxWorldPixels(void);         /* aw_efx_pixels: the frame's budget */
void AW_EfxWorldInit(void);                    /* the settings and the hook in R_DrawParticles (aw_atmos.c AW_AtmosInit) */
void AW_EfxWorldStatus(void);                  /* their lines of dbg atmos status (aw_atmos.c atmos_status) */
/* SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72: the see-through table of the colour RGB at LEVEL (AW_EFX_SEE_66 or AW_EFX_SEE_33;
 * AW_EFX_SEE_44 with the puffs' width 2): for each colour behind, the palette's nearest to the colour LEVEL/256 of the
 * way to RGB (as the storm sprites' colours, aw_stormfx.c AW_StormFxColoursStep). AW_EFX_SEE_COLOURS colours are kept,
 * the least recently used one replaced (never one used this frame); a new one is built AW_EFX_SEE_STEPS palette
 * searches a frame, shared by every caller, and is NULL until it is ready: its 66 and 33 tables together, as before; its
 * 44 table after them, only once a puff asks for it (so with width 1 the tables are built and kept as before). The
 * smoke's puffs (aw_atmos.c) and the effect kinds' puffs use it. */
#define AW_EFX_SEE_COLOURS 8
#define AW_EFX_SEE_STEPS 16
const unsigned char *AW_EfxSeeThrough(const unsigned char rgb[3],int level);

#endif
