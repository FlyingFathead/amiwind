/* SPDX-License-Identifier: GPL-2.0-or-later
 * Character animation kit, engine side (docs/ANIMATION.md).
 *
 * An actor model's frame groups come from the layout written beside it
 * (<model>.anm, tools/npc_anim.py):
 *   NAME:BASE:COUNT:STEP[:X]   X = own speed in units/s (walk, run, swim) or
 *                              the hit fraction (attack)
 *   @NAME:OFFSET:EVENT         footstep event (left, right) on a group frame
 *   ~EVENT:DRY:WADE:SWIM       its sound files (relative to sound/)
 *   >PATH                      the mover model (all groups), loaded only while the actor moves
 *   !TOPIC:HEX16[:KOPV]..      a voice line (attack, hit, flee, idle): sound/pool/aHEX16.wav, said when its
 *                              conditions hold (K h/p/r = speaker health %, player health %, Random100)
 * Quake mechanism: vertex frames played by changing the edict's frame, sounds
 * through SV_StartSound with names precached at spawn. A model without a
 * layout keeps the previous behaviour (idle 0..7; town actors walk 13..20).
 */
#ifndef AW_ANIM_H
#define AW_ANIM_H

enum {AW_ANIM_IDLE, AW_ANIM_WALK, AW_ANIM_RUN, AW_ANIM_SWIM, AW_ANIM_SWIMIDLE,
      AW_ANIM_HIT, AW_ANIM_KNOCK, AW_ANIM_DEATH, AW_ANIM_ATTACK,
      /* combat (aw_combat.c): the original shield block; the dodge sidesteps are an
       * AmiWind extension (no original dodge group exists) */
      AW_ANIM_BLOCK, AW_ANIM_DODGEL, AW_ANIM_DODGER,
      /* Player-only takeoff/air hold and landing; append to preserve existing group IDs. */
      AW_ANIM_JUMP, AW_ANIM_LAND,
      AW_ANIM_READY, AW_ANIM_READYWALK, AW_ANIM_READYRUN,
      AW_ANIM_READYJUMP, AW_ANIM_READYLAND,
      /* a creature's own spellcast group (tools/creature_tables.py KIT 'cast'; DAGOTH-UR-NO-ANIMATIONS-65) */
      AW_ANIM_CAST, AW_ANIM_GROUPS};
enum {AW_ANIM_LEFT, AW_ANIM_RIGHT, AW_ANIM_EVENT_KINDS};     /* the events with sound files (~EVENT:...) */
/* The creature sound generator events (@NAME:OFFSET:moan ...; CREATURE-ANIM-SOUND-54): no files in the layout, the
 * creature's row of the voice table names them (aw_creature_sound). ev_kind values after the footstep kinds. */
enum {AW_ANIM_EV_MOAN=AW_ANIM_EVENT_KINDS, AW_ANIM_EV_ROAR, AW_ANIM_EV_SCREAM, AW_ANIM_EV_LAND, AW_ANIM_EVENT_ALL};
/* The voice table's creature sounds (aw_glut.c sets it; NULL: none): the pool path of E's sound generator moment
 * (aw_glut.h AW_SNDG_*) in OUT, 1 when the creature has one. */
struct edict_s;
/* The player's own footsteps, once a frame (aw_glut.c sets it, PLAYER-FOOTSTEPS-NONE-58; NULL: none). */
extern void (*aw_player_steps)(void);
extern int (*aw_creature_sound)(struct edict_s *e,int moment,char *out,int size);
enum {AW_ANIM_DRY, AW_ANIM_WADE, AW_ANIM_SWIMMING, AW_ANIM_MEDIA};
/* The entity channel of every actor's footsteps, the player's, the NPCs' and the creatures' (STEP-CUTS-BODY-CHANNEL-
 * SOUNDS-70): their own, so a step never cuts, and is never cut by, the same actor's sounds on the body channel 4 (a
 * load door's opening and closing on the view entity, a landing, drowning, the water); a step replaces only that
 * actor's step before it (snd_dma.c SND_PickChannel). 2 is the voices', 5 the scripts'; 6 is the hinged doors' and the
 * security sounds' on entities of their own; nothing else uses 7. */
#define AW_ANIM_FEET_CHANNEL 7
#define AW_ANIM_EVENTS 24
/* The frames of one layout group at most: its count is an unsigned char (aw_anim_group_t; the builder's
 * creature_tables.LAYOUT_MAX and actor_frames.audit_payload for a skeletal actor; an alias model's and an NPC table's
 * groups stay within 64 in the builder). 64 before HEART-TABLE-RATE-IDLE-OVER-LAYOUT-72: the Heart of Lorkhan's table
 * at 24 frames a second has a 102-frame idle and a 103-frame death. Events and footsteps play on a group's frames 0..31
 * only (the 32-bit crossed mask, AW_AnimEvents). */
#define AW_ANIM_GROUP_FRAMES 255
#define AW_ANIM_SOUND_NAME 40
#define AW_ANIM_MOVER_NAME 64     /* MAX_QPATH */
/* Voice barks (the original's voice topics; docs/ANIMATION.md "Voices") */
enum {AW_VOICE_ATTACK_LINE, AW_VOICE_HIT_LINE, AW_VOICE_FLEE_LINE, AW_VOICE_IDLE_LINE, AW_VOICE_TOPICS};
#define AW_VOICE_LINES 12         /* per topic and model (tools: mwad.npc.voice_lines limit) */
typedef struct {
    unsigned char hash[8];        /* sound/pool/a<16 hex>.wav */
    char kind[2], op[2];          /* conditions: kind h|p|r (0 = none), op = ! > g < l */
    short value[2];
} aw_voice_line_t;

typedef struct {
    short base;
    unsigned char count, present;
    float step;     /* seconds per frame at rate 1 */
    float x;        /* own speed (units/s) or hit fraction; 0 = none */
} aw_anim_group_t;

typedef struct {
    aw_anim_group_t g[AW_ANIM_GROUPS];
    unsigned char ev_group[AW_ANIM_EVENTS], ev_offset[AW_ANIM_EVENTS], ev_kind[AW_ANIM_EVENTS];
    unsigned char events, from_layout;
    char sound[AW_ANIM_EVENT_KINDS][AW_ANIM_MEDIA][AW_ANIM_SOUND_NAME];
    char mover[AW_ANIM_MOVER_NAME];   /* >PATH: the full-kit model this actor wears while it moves */
    aw_voice_line_t voice[AW_VOICE_TOPICS][AW_VOICE_LINES];   /* !TOPIC:HEX16[:KOPV[:KOPV]] */
    unsigned char voices[AW_VOICE_TOPICS];
} aw_anim_t;

/* The play state of one actor (per edict, owned by the caller). */
typedef struct {
    float phase;            /* frames into the group, fractional */
    unsigned char group, index;
} aw_anim_play_t;

/* Player visual state only: no movement, velocity or collision changes. */
typedef struct {
    aw_anim_play_t play;
    unsigned char airborne, landing;
} aw_anim_air_t;

extern const char *const aw_anim_group_names[AW_ANIM_GROUPS];

/* Pure parts (host-tested): */
void AW_AnimDefault(aw_anim_t *a,int numframes);
int AW_AnimParse(aw_anim_t *a,const char *layout,int numframes);
/* Movement group for a horizontal speed: walk or run by the nearer own speed,
 * swim in water; *rate = speed / own speed (clamped 0.25..4); idle below 1 u/s. */
int AW_AnimMoveGroup(const aw_anim_t *a,float speed,int swimming,float *rate);
/* The player's bare-hand ready stance. Missing variants and swimming retain
 * normal locomotion; NPC selection and first-person hand state are unchanged. */
int AW_AnimPlayerMoveGroup(const aw_anim_t *a,float speed,int swimming,int ready,float *rate);
/* 1 when the layout has both swim groups (swim, swimidle): the body it animates can swim (SWIM-BAKED-CLOTHES-60). */
int AW_AnimSwims(const aw_anim_t *a);
/* Advance by dt seconds at rate; returns the frame. *crossed gets a bit per
 * group frame index entered, frames 0..31 only (loop groups wrap; one-shot groups hold the last). */
int AW_AnimAdvance(const aw_anim_t *a,aw_anim_play_t *p,int group,float dt,float rate,unsigned long *crossed);
/* Preserve the leg-cycle fraction when switching normal/ready player stance. */
int AW_AnimPlayerAdvance(const aw_anim_t *a,aw_anim_play_t *p,int group,float dt,float rate);
int AW_AnimDone(const aw_anim_t *a,const aw_anim_play_t *p);
/* -1 leaves the normal body animation visible. enabled excludes swimming,
 * noclip, death and disabled animation. Rising starts takeoff; a ledge fall
 * starts at the airborne pose. Ground contact plays landing once. */
int AW_AnimAirFrame(const aw_anim_t *a,aw_anim_air_t *s,int enabled,int airborne,int rising,int ready,float dt);
/* The voice line to say for a topic, or -1: the first line whose conditions hold (OpenMW Filter::search),
 * or with pick_random a random one of them (an AmiWind option). random100: a roll 0..100. */
int AW_VoicePick(const aw_anim_t *a,int topic,int speaker_health,int player_health,int random100,int pick_random,int roll);
/* Events of group whose frame offset bit is set in crossed: calls emit(kind). */
void AW_AnimEvents(const aw_anim_t *a,int group,unsigned long crossed,void (*emit)(void *,int),void *context);

/* Engine part (aw_anim.c without AW_ANIM_HOST_TEST): */
struct edict_s;
/* A new server clears precaches even when model.c reuses the same world-model
 * pointer. Reset before spawning actors so their layouts/movers register again. */
void AW_AnimSceneReset(void);
/* Spawn time (aw_animprep, #81): load <model>.anm once per model, precache its sounds. */
void AW_AnimPrep(struct edict_s *e);
/* The layout of an edict's model (default layout when it has none). */
const aw_anim_t *AW_AnimOf(struct edict_s *e);
/* Play footstep events crossed: medium = dry, wading or swimming. */
void AW_AnimSounds(struct edict_s *e,const aw_anim_t *a,int group,unsigned long crossed,int medium);
int AW_AnimMedium(struct edict_s *e);
void AW_AnimInit(void);
/* The mover model (aw_anim_t.mover): on = load it and wear it (companion follows,
 * combat engages); off = back to the standing model, the mover's cache freed when
 * no other edict wears it. Returns 1 when the edict changed model. */
int AW_AnimMover(struct edict_s *e,int on);
int AW_AnimMoving(struct edict_s *e);
/* The model index the edict stands on under the mover it wears now; 0: it wears none. */
int AW_AnimWornBase(struct edict_s *e);
/* Saves write the standing model: begin swaps it in for every moving edict, end back. */
void AW_AnimSaveSwap(int begin);
/* A mover model the client must not load at sign-on (cl_parse.c). */
int AW_AnimLazy(const char *name);
/* model.c: the entry only, nothing loaded (declared here: model.h is pinned by tools/edge_cache_heap.py) */
struct model_s *Mod_FindName (char *name);
/* Say a voice topic (AW_VOICE_*_LINE) with the original odds (per 10,000; 10000 = always); 1 when said. Not
 * while the actor speaks already (OpenMW DialogueManager::say). The idle topic also needs the player in
 * sight within 3000 original units (750). */
int AW_VoiceSay(struct edict_s *e,int topic,int odds);
/* Play one voice file (sound/pool/a<16 hex of hash>.wav) on the actor's voice channel: 0 when the actor is speaking
 * already or the file is not in this build's voice pool (then quiet). Barks and the voice table's hello use it. */
int AW_VoicePlay(struct edict_s *e,const unsigned char hash[8]);
/* The voice table (aw_glut.c) when the engine has it: an edict's table row (-1 none) and a bark's pick (-1 none,
 * 0 without a sound, 1 with HASH). NULL: every actor keeps its model's lines. */
extern int (*aw_voice_table_row)(struct edict_s *e);
extern int (*aw_voice_table_bark)(struct edict_s *e,int row,int topic,int pick_random,unsigned char hash[8]);
#endif
