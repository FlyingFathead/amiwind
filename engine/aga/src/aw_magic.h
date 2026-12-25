/* SPDX-License-Identifier: GPL-2.0-or-later
 * Magic effects as Quake sprites and particles (docs/MAGIC_EFFECTS.md): the glow on the casting hands, the cast,
 * the bolt in flight, the hit and the area burst of a spell, from the game's own effect meshes and textures.
 * The builder (tools/prepare_magic.py) reads each chosen magic effect's cast, bolt, hit, area and hand meshes from
 * the user's game data and writes gfx/magic.awm (this table, text), one Quake sprite per effect texture
 * (progs/awmx_NN.spr, four fade frames) and the school sounds. The engine (aw_magic.c) shows them with Quake's own
 * machinery: the particle pool (r_part.c), sprites as temporary entities (cl_tent.c CL_NewTempEntity, r_sprite.c)
 * and, with aw_magic_fx 2, dynamic lights (cl_dlights).
 * Only what is SEEN: no magicka, skills, chances or effects on actors (the game logic work).
 * The rules here are pure functions (aw_magic_rules.c, host-tested); aw_magic.c is the engine glue. */
#ifndef AW_MAGIC_H
#define AW_MAGIC_H

#define AW_MAGIC_FILE "gfx/magic.awm"
#define AW_MAGIC_MAGIC "AWMG1"
#define AW_MAGIC_EFFECTS 16
/* ENCHANTING-61: the fx line's MGEF of the soul trap's look, a look of no magic effect (the masters' static
 * VFX_Soul_Trap, OpenMW 0.53 actors.cpp soulTrap 219-226; tools/prepare_magic.py SOUL_TRAP_MGEF): outside the magic
 * effects' numbers, it has its hit and no cast, and plays only where a soul is trapped (aw_magic.c AW_MagicSoulTrapLook) */
#define AW_MAGIC_SOUL_TRAP_LOOK 1000
#define AW_MAGIC_EMITTERS 3
#define AW_MAGIC_RAMP 8
#define AW_MAGIC_NAME 16
#define AW_MAGIC_PATH 40
#define AW_MAGIC_SPRITE_PIXELS 32 /* every effect sprite is 32x32 (aw_sprite_scale = world size / 32) */
#define AW_MAGIC_FADE_FRAMES 4

/* The phases of a spell's look, in the order they play (OpenMW: VFX_Hands, CVFX, BVFX, HVFX, AVFX), and the failed
 * cast: a sound only ("Spell Failure <School>"; a failed cast shows no effect). Sounds per phase: the effect's own
 * CSND / BSND / HSND / ASND, else its school's "<school> cast|bolt|hit|area"; the bolt's sound loops in flight and
 * follows the bolt (rules from OpenMW mwworld/store.cpp, mwmechanics/spellcasting.cpp, mwworld/projectilemanager.cpp). */
enum {AW_MAGIC_HAND,AW_MAGIC_CAST,AW_MAGIC_BOLT,AW_MAGIC_HIT,AW_MAGIC_AREA,AW_MAGIC_FAIL,AW_MAGIC_BUBBLE,AW_MAGIC_PHASES};
/* AW_MAGIC_BUBBLE: the translucent sphere in the effect's colour (its sprite only) that wraps the caster while casting
 * and the target while the spell lands on it (OpenMW mwrender/animation.cpp addEffect: the cast and hit models
 * attached to the actor), with small sprites swirling on its radius. */
/* Schools as the magic effect record numbers them. */
enum {AW_MAGIC_ALTERATION,AW_MAGIC_CONJURATION,AW_MAGIC_DESTRUCTION,AW_MAGIC_ILLUSION,AW_MAGIC_MYSTICISM,
      AW_MAGIC_RESTORATION,AW_MAGIC_SCHOOLS};

/* One particle emitter of an effect mesh, in map units and seconds. axis: the emission direction in the effect's
 * own space (x right, y forward, z up); spread: tan of the cone's half angle (>= 50 = all directions); jitter: the
 * start box half size; gravity: 1 when the mesh pulls its particles down. ramp: the emitter texture's colours,
 * brightest first (RGB from the build); index: the same in the running palette (aw_magic.c). */
typedef struct {
    int count;
    float size,life,life_rand,speed,speed_rand,axis[3],spread,gravity,start,stop,jitter[3];
    unsigned char ramp[AW_MAGIC_RAMP][3];
    unsigned char index[AW_MAGIC_RAMP];
} aw_magic_emitter_t;

typedef struct {
    float length,sprite_size,radius;   /* seconds; the sprite's world size; the area mesh's radius at scale 1 (the
                                        * bubble's: its middle above the feet of a standard character, the egg's
                                        * place on the body; 0 in an image before v0.0.67-dev3: placed as before) */
    char sprite[AW_MAGIC_PATH],sound[AW_MAGIC_PATH];   /* "" when the phase has none */
    int emitters,present;
    aw_magic_emitter_t em[AW_MAGIC_EMITTERS];
} aw_magic_phase_t;

/* The shell shapes of the magic effect set (each effect's bubble is built in both, tools/prepare_magic.py: the
 * shape's sprites beside progs/awmx_NN.spr): 0 the egg, the original's "cosmic egg" (the Shield's hit model
 * e\magic_hit_S.nif, the only shell shape in the game's effect visuals besides the other shields', taller than wide,
 * from the feet to above the head) worn by every effect with its own texture and colour, its own hit model laid in
 * (MAGIC-SHELL-EGG-STYLE-67; before, an effect whose hit model has only particles got the round sphere here); the
 * default; 1 the dotted sphere, a round see-through bubble of the effect's colour strongest at its rim (kept from
 * v0.0.54's first shell at the maintainer's word, for spells and effects that want it). */
enum {AW_MAGIC_SHAPE_EGG,AW_MAGIC_SHAPE_SPHERE,AW_MAGIC_SHAPES};
/* The magic effect record's flag for a hit visual that stays on the target for the spell's whole duration (rule from
 * OpenMW components/esm3/loadmgef.hpp ContinuousVfx, mwmechanics/spellcasting.cpp and character.cpp
 * updateContinuousVfx: the hit model loops while the effect is active). */
#define AW_MAGIC_CONTINUOUS_VFX 0x20
/* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: an effect's own looping rings (the table's "rg" line; tools/prepare_magic.py
 * RING_LOOKS: Levitate, e\magic_hit_Levitate.nif, three ring bands at and below the feet). OpenMW 0.53 loops the hit
 * model of a ContinuousVfx effect on its target for the effect's whole duration, attached at the actor's root
 * (spellcasting.cpp playEffects, animation.cpp addEffect); for these effects that model is the rings themselves, so
 * the engine draws them lying flat under the feet for the duration, each band at its own height and width, and the
 * egg only for the hit's moment. One oriented sprite (SPR_ORIENTED) holds every band: band B's fade F is frame
 * B x AW_MAGIC_FADE_FRAMES + F (AW_MagicRingFrame). */
#define AW_MAGIC_RINGS 3
typedef struct {
    int bands;                                     /* 0: none (the egg is held for the duration instead) */
    float size[AW_MAGIC_RINGS],z[AW_MAGIC_RINGS];  /* each band's square's width and its middle above the feet of a
                                                    * standard character, map units (negative: below the feet) */
    char sprite[AW_MAGIC_PATH];
} aw_magic_rings_t;
typedef struct {
    char name[AW_MAGIC_NAME];
    int mgef,school,flags;
    unsigned char rgb[3];
    aw_magic_phase_t phase[AW_MAGIC_PHASES];
    aw_magic_rings_t rings;
} aw_magic_effect_t;

typedef struct {
    int effects;
    float bolt_speed;   /* map units a second (fTargetSpellMaxSpeed x 0.25; each effect's speed is 1 in the data) */
    aw_magic_effect_t fx[AW_MAGIC_EFFECTS];
} aw_magic_table_t;

/* ---- rules (aw_magic_rules.c) ---- */
/* A decimal number ("-12.5"); 1 when TEXT is one, its value in *OUT. No library float parsing (68040). */
int AW_MagicNumber(const char *text,float *out);
/* The header line "AWMG1 <bolt speed>": 1 and the table emptied, or 0. */
int AW_MagicHeader(aw_magic_table_t *t,const char *line);
/* One table line (fx / ph / em / rg, # comments and blank lines skipped): 1 taken, 0 refused (the reason in WHY).
 * rg NAME SPRITE BANDS then each band's SIZE and Z (aw_magic_rings_t), once per effect. */
int AW_MagicLine(aw_magic_table_t *t,const char *line,char *why,int why_size);
/* After the last line: 1 when every effect has its cast phase and every emitter is sane. */
int AW_MagicCheck(const aw_magic_table_t *t,char *why,int why_size);
int AW_MagicFind(const aw_magic_table_t *t,const char *name);
/* ENCHANTING-61: the index of the soul trap's look (AW_MAGIC_SOUL_TRAP_LOOK), -1 when the table has none (masters
 * without VFX_Soul_Trap: the trap plays its sound alone, as OpenMW's if (fx)) */
int AW_MagicSoulTrap(const aw_magic_table_t *t);
int AW_MagicPhase(const char *word);
int AW_MagicSchool(const char *word);
const char *AW_MagicPhaseName(int phase);
const char *AW_MagicSchoolName(int school);
/* Particles an emitter starts between phase times FROM (exclusive) and TO (inclusive): its count spread evenly over
 * [start, stop] (all at start when they are equal), times SCALE (the caps), never negative. */
int AW_MagicEmitBetween(const aw_magic_emitter_t *e,float from,float to,float scale);
/* A continuous emitter (the bolt's trail): particles a second. */
float AW_MagicTrailRate(const aw_magic_emitter_t *e);
/* An emission direction in the effect's space: the axis bent by the cone from R (a random point in the unit
 * ball), normalised; all directions when the cone is wide. 0 when R and the axis give no direction. */
int AW_MagicDirection(const aw_magic_emitter_t *e,const float r[3],float out[3]);
/* The fade frame (0 full .. 3 faintest) at AGE seconds of a LENGTH-second phase. */
int AW_MagicFadeFrame(float age,float length);
/* The area mesh's scale for an area of FEET (OpenMW: area x 2, at least 1). */
float AW_MagicAreaScale(float feet);
/* The hit or area sprite's world size at AGE: grows from SIZE to SIZE x GROW over the phase. */
float AW_MagicGrow(float size,float grow,float age,float length);
/* MAGIC-SHELL-EGG-STYLE-67: an effect model on a creature whose bounds are BX x BY x BZ of the original's units, by
 * the rule of OpenMW 0.53 apps/openmw/mwrender/animation.cpp Animation::addEffect (read, not copied): *SCALE is
 * max(BX, BY, BZ / 2) / 64 when that is above 1, else 1; *OFFSET (the original's units, before the scale) is what BZ
 * lacks of 128 (negative), or BZ over 128 taken off when it is wider (BX + BY) than tall, else 0; FLIES: a twentieth
 * of it. An NPC's effect takes neither (only the actor's own scale). */
void AW_MagicCreatureFit(float bx,float by,float bz,int flies,float *scale,float *offset);
/* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: a ring band's height in the world: FEET (the character's root) plus the
 * band's Z above the feet of a standard character and the creature's LIFT (AW_MagicCreatureFit's offset, map units),
 * both at the character's SCALE, as addEffect places the looping model. */
float AW_MagicRingZ(float feet,float lift,float scale,float z);
/* The rings sprite's frame of BAND at FADE (each clamped to its range). */
int AW_MagicRingFrame(int band,int fade);
/* CAST-EGG-SYNC-62: the look of a cast that plays with the cast animation is held (its release AW_MAGIC_HELD_RELEASE)
 * until the spell itself leaves; a held look whose spell never leaves ends after AW_MAGIC_HELD_MAX seconds. */
#define AW_MAGIC_HELD_RELEASE 1000.0f
#define AW_MAGIC_HELD_MAX 4.0f
/* 1 when a look's moment AT seconds falls in this frame, from T0 to T1 seconds of its age (T0 < 0 on its first
 * frame, which takes everything at 0): every start of a phase uses it, so they share one frame. */
int AW_MagicDue(float t0,float t1,float at);
/* 1 on the one frame a look's start phases (the cast sound, the glow, the shell) begin: the first frame at age T1 >= 0
 * while STARTED (its own once-flag) is 0. Not by T0: two frames' ages rounded around 0 would start them twice. */
int AW_MagicStartDue(int started,float t1);
/* the release of a held look, AGE seconds after its start, when its spell leaves now: AGE itself (0 if negative), so
 * the look's bolt, touch or self hit starts on the frame the spell leaves */
float AW_MagicCastRelease(float age);
/* 1 when the cast animation, the cast sound and the shell started on the same host frame (all non-zero) */
int AW_MagicInSync(int anim_frame,int sound_frame,int shell_frame);
/* POISON-HIT-VISUAL-69: every magic effect that lands on someone shows its own hit look there (OpenMW 0.53
 * mwmechanics/spelleffects.cpp 1351-1358 and spellcasting.cpp playEffects 505-538: the effect record's hit model on
 * the target, and its hit sound, when an effect first lands, whatever brought it: a spell, a trap, a potion, a
 * strike). The look of a landing is a slot of its own (aw_magic.c AW_MagicHitLook) unless a look already shows it:
 * AW_MagicHitCovered is 1 when a slot of KIND (a cast's look, AW_MAGIC_LOOK_CAST, or a landing's, AW_MAGIC_LOOK_HIT;
 * a failed cast's shows no hit) of table effect SLOT_FX, LANDED or still on its way, on SLOT_TARGET (an edict
 * number, 0 none) already plays effect FX's hit on TARGET: a cast of the same effect still on its way (its own hit is
 * coming), or one that landed on the same one, or a landing's look of the same effect on the same one. */
enum {AW_MAGIC_LOOK_CAST,AW_MAGIC_LOOK_HIT,AW_MAGIC_LOOK_FAIL};
int AW_MagicHitCovered(int kind,int slot_fx,int landed,int slot_target,int fx,int target);
/* How long a landing's shell stays on its target: an effect whose record keeps its hit model for the duration
 * (CONTINUOUS 1: ContinuousVfx, OpenMW loops it while the effect lasts) its SECONDS, FALLBACK when it has none; at most
 * AW_MAGIC_HIT_HOLD_MAX; else 0 (the passing orb, the bubble's own length) */
#define AW_MAGIC_HIT_HOLD_MAX 120.0f
float AW_MagicHitHold(int continuous,float seconds,float fallback);

/* ---- engine glue (aw_magic.c) ---- */
/* The shared effect path (stable API for other effects: rain, smoke ...; independent of aw_magic_fx):
 * AW_FxParticles starts COUNT Quake particles (r_part.c's pool) at AT within a box of half size SPREAD, each moving
 * VEL plus up to VEL_RAND on every axis (map units a second), living LIFE seconds (+- a quarter), in the palette colour
 * nearest R G B, falling when GRAVITY is 1; returns how many started (the pool may be full).
 * AW_FxSprite draws the Quake sprite MODEL (Mod_ForName of a .spr) at AT for this frame only (a temporary entity,
 * cl_tent.c), WORLD_SIZE map units wide (aw_sprite_scale against its width), frame FRAME; 1 when drawn, 0 when the
 * frame's temporary entities are used up. Call it every frame the sprite should show (after CL_UpdateTEnts). */
struct model_s;
int AW_FxParticles(const float at[3],int count,float spread,const float vel[3],float vel_rand,float life,
                   int r,int g,int b,int gravity);
int AW_FxSprite(struct model_s *model,const float at[3],float world_size,int frame);
/* AW_FxEmit starts N particles of emitter E at CENTRE on the magic effects' rule (aw_magic.c particle: its start box,
 * direction, speed, life and colours), its axis and box in the world's own axes; returns how many started. The
 * skeletal actors' bursts draw this way (aw_actorfx.c). */
int AW_FxEmit(const aw_magic_emitter_t *e,const float centre[3],int n);
void AW_MagicInit(void);
void AW_MagicUpdate(void);   /* cl_main.c, after CL_UpdateTEnts: effects, sprites and lights of this frame */

#endif
