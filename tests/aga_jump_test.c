/* SPDX-License-Identifier: GPL-2.0-or-later
 * The jump, the air move, the fall and Levitate by the original's rules (JUMP-LEVITATE-ICARIAN-PHYSICS-72; aw_move.h,
 * docs/PLAYER_MOVEMENT.md "Jumping, the air and Levitate"). The engine's own frame on a synthetic floor: the move
 * (sv_user.c SV_AirMove with aw_move.c's hooks), the after-move step (aw_move.c, where the jump is made), the game code's
 * pre-think as world.qc writes it (its fixed 150 units/s jump on the ground), the velocity check and the walk (aw_walk.c
 * AW_WalkPlayer, sv_phys.c), with the effects' clock (aw_effects.c) and the character sheet as the host writes it
 * (aw_mwhost.c player_store: each skill = base + modifier). The reference numbers are the original's rules as OpenMW
 * 0.53 computes them (character.cpp 2198-2238 getJump and the air factor, movementsolver.cpp 162-177 and 430-443 the
 * inertia, gravity and fall cap, spelleffects.cpp 965-977 the disabled levitation), with Morrowind.esm's settings
 * (AW_MoveSettingsDefault): GravityUnits 627.2, MaxFallSpeed -4005.5, OpenMW's physics step 1/60 s. AmiWind units are
 * the original's x 0.25. Every flight is run under aw_jump_rules 1 and again under 0, the method before (the fixed jump,
 * Quake's air acceleration and sv_gravity 800), which must miss the same numbers. */
#include "quakedef.h"
#include "aw_move.h"
#include "aw_character.h"
#include "aw_inventory.h"
#include "aw_effects.h"
#include "aw_story.h"
#include <assert.h>
#include <stdarg.h>

/* ---- the engine around the movement code ---- */
server_t sv;
server_static_t svs;
int pr_edict_size = sizeof(edict_t);
double host_frametime = 0.05;
double realtime;
globalvars_t *pr_global_struct;
static globalvars_t globals;
char *pr_strings = "";
static edict_t world;
extern cvar_t sv_gravity, sv_maxvelocity, sv_friction, sv_stopspeed, sv_edgefriction, sv_maxspeed, sv_accelerate;
extern edict_t *sv_player;
extern float *velocity, *origin;
extern qboolean onground;
extern usercmd_t cmd;
extern float wishspeed;
extern void SV_AirMove(void);
extern void SV_CheckVelocity(edict_t *ent);
extern void (*aw_move_after)(float seconds);
cvar_t cl_forwardspeed = {"cl_forwardspeed", "120"}, cl_backspeed = {"cl_backspeed", "120"};
cvar_t cl_sidespeed = {"cl_sidespeed", "120"}, cl_upspeed = {"cl_upspeed", "200"}, cl_movespeedkey = {"cl_movespeedkey", "1.8"};
kbutton_t in_speed, in_sneak;
aw_character_t aw_character;
aw_race_t aw_races[16];
int aw_race_count;
float (*aw_worldui_encumbrance)(float *capacity);
/* the console's text, kept from the last reset for the jump readout's check (MAGIC-EFFECTS-PARITY-TABLE-72) */
static char printed[4096]; static size_t printed_n;
void Con_Printf(char *fmt, ...)
{
    va_list ap; int n;
    if (printed_n + 1 >= sizeof printed) return;
    va_start(ap, fmt); n = vsnprintf(printed + printed_n, sizeof printed - printed_n, fmt, ap); va_end(ap);
    if (n > 0) printed_n = printed_n + (size_t)n < sizeof printed ? printed_n + (size_t)n : sizeof printed - 1;
}
void Con_DPrintf(char *fmt, ...) { (void)fmt; }
void Sys_Error(char *fmt, ...) { va_list ap; va_start(ap, fmt); vprintf(fmt, ap); va_end(ap); exit(2); }
void SV_LinkEdict(edict_t *e, qboolean touch) { (void)e; (void)touch; }
void PR_ExecuteProgram(func_t f) { (void)f; }
eval_t *GetEdictFieldValue(edict_t *e, char *field) { (void)e; (void)field; return NULL; }
edict_t *SV_TestEntityPosition(edict_t *e) { (void)e; return NULL; }
int Q_strcasecmp(char *a, char *b) { return strcasecmp(a, b); }
static cvar_t *variables[8]; static int variable_count;
void Cvar_RegisterVariable(cvar_t *v) { v->value = (float)atof(v->string); variables[variable_count++] = v; }
void Cvar_SetValue(char *name, float value) { int i; for (i = 0; i < variable_count; i++) if (!strcmp(variables[i]->name, name)) variables[i]->value = value; }
static xcommand_t jump_status;   /* aw_jump_status, dbg jump's command */
static xcommand_t levitate_command;   /* aw_levitate, dbg levitate's (DBG-LEVITATE-73) */
void Cmd_AddCommand(char *name, xcommand_t f)
{
    if (!strcmp(name, "aw_jump_status")) jump_status = f;
    if (!strcmp(name, "aw_levitate")) levitate_command = f;
}
static int argc_now; static char *argv_now[4];
int Cmd_Argc(void) { return argc_now; }
char *Cmd_Argv(int i) { return i < argc_now ? argv_now[i] : ""; }
/* dbg levitate [A [B]], the console's text from it alone */
static void levitate(char *a, char *b)
{
    argc_now = 0; argv_now[argc_now++] = "aw_levitate";
    if (a) argv_now[argc_now++] = a;
    if (b) argv_now[argc_now++] = b;
    printed_n = 0; printed[0] = 0;
    levitate_command();
    argc_now = 0;
}
/* the New Game registry (aw_reset.c): dbg levitate's entry */
#include "aw_reset.h"
static aw_reset_fn levitate_reset; static aw_reset_digest_fn levitate_digest;
int AW_ResetRegister(const char *name, aw_reset_fn reset, aw_reset_digest_fn digest)
{
    if (!strcmp(name, "debug levitate (dbg levitate)")) { levitate_reset = reset; levitate_digest = digest; }
    return 1;
}
/* the player's record as the host gives it (aw_mwhost.c AW_MwscriptPlayerRecord): the fixture's own */
static aw_actor_t rec;                     /* the player's live record: the effects act on it */
aw_actor_t *AW_MwscriptPlayerRecord(void) { return &rec; }
int AW_EffectsHasFrom(uint32_t owner, int effect, int source);   /* aw_effects.c */
static int debug_levitate_on(void) { return AW_EffectsHasFrom(AW_ACTOR_PLAYER_REF, AW_EFFECT_LEVITATE, AW_EFFECT_SOURCE_DEBUG); }
int COM_FOpenFile(char *name, FILE **file) { (void)name; *file = NULL; return -1; }   /* no image data: the originals */
static char subtitle[128]; static int subtitles;
void AW_UISubtitle(const char *name, const char *text, double seconds) { (void)name; (void)seconds; strcpy(subtitle, text); subtitles++; }
int AW_LevelupGameText(const char *key, char *out, int size) { (void)key; (void)out; (void)size; return 0; }
/* the fight sheet: fatigue 200 of 200, not knocked down; the hurts a landing deals */
static float fatigue = 200, hurt_total; static int hurts, fatigue_kept;
int AW_CombatPlayerKnocked(void) { return 0; }
float AW_CombatPlayerFatigue(float *maximum) { if (maximum) *maximum = 200; return fatigue; }
void AW_CombatPlayerFatigueLoss(float loss) { if (!fatigue_kept) fatigue = AW_MoveFatigueAfter(fatigue, loss); }
void AW_CombatPlayerFatigueFill(void) { fatigue = 200; }
int AW_CombatHurtPlayer(float damage, const char *cause) { assert(!strcmp(cause, "a fall")); hurt_total += damage; hurts++; return 0; }
/* the landing's sounds (LANDING-SOUND-SILENT-70): aw_glut.c AW_GlutLand (DefaultLand, DefaultLandWater) and aw_combat.c's
 * Health Damage (key 0, aw_combat.h AW_SND_HEALTH) */
static int lands, lands_water, health_sounds;
int AW_GlutLand(edict_t *e, int water) { assert(e == sv_player); if (water) lands_water++; else lands++; return 1; }
int AW_CombatSoundPlay(int key) { assert(key == 0); health_sounds++; return 1; }
static int jumps_reported, falls_reported;
int AW_LevelupUse(int skill_index, int use, float scale) { (void)skill_index; (void)scale; if (use) falls_reported++; else jumps_reported++; return 0; }
void AW_LevelupMoveSeconds(int running, int swimming, float seconds) { (void)running; (void)swimming; (void)seconds; }
/* the scripts' levitation switch (aw_story.c; DisableLevitation / EnableLevitation) */
static int levitation_allowed = 1;
int AW_ControlAllowed(int controls) { return (controls & AW_CONTROL_LEVITATION) ? levitation_allowed : 1; }

/* ---- the world: a floor whose top is z 0, axis-aligned solids extruded along y (tests/aga_waterwalk_test.c) ---- */
#define FOOT 16.625f
#define EPS 0.03125f
typedef struct { float x0, z0, x1, z1; } solid_t;
static solid_t solids[4];
static int nsolids;
int SV_PointContents(vec3_t p)
{
    int i;
    for (i = 0; i < nsolids; i++)
        if (p[0] > solids[i].x0 && p[0] < solids[i].x1 && p[2] > solids[i].z0 && p[2] < solids[i].z1) return CONTENTS_SOLID;
    return CONTENTS_EMPTY;
}
static void clip_solid(const solid_t *s, const vec3_t a, const vec3_t b, float ex, float ez, trace_t *tr)
{
    float lo[2], hi[2], pa[2], pb[2], enter = -1, leave = 1, n[2] = {0, 0};
    int k, startout = 0, getout = 0;
    lo[0] = s->x0 - ex; hi[0] = s->x1 + ex; lo[1] = s->z0 - ez; hi[1] = s->z1 + ez;
    pa[0] = a[0]; pa[1] = a[2]; pb[0] = b[0]; pb[1] = b[2];
    for (k = 0; k < 4; k++) {
        int axis = k >> 1, low = !(k & 1);
        float d1 = low ? lo[axis] - pa[axis] : pa[axis] - hi[axis], d2 = low ? lo[axis] - pb[axis] : pb[axis] - hi[axis], f;
        if (d2 >= 0) getout = 1;
        if (d1 >= 0) startout = 1;
        if (d1 >= 0 && d2 >= 0) return;
        if (d1 < 0 && d2 < 0) continue;
        if (d1 > d2) { f = (d1 - EPS)/(d1 - d2); if (f > enter) { enter = f; n[0] = axis ? 0 : (low ? -1 : 1); n[1] = axis ? (low ? -1 : 1) : 0; } }
        else { f = (d1 + EPS)/(d1 - d2); if (f < leave) leave = f; }
    }
    if (!startout) { tr->startsolid = true; if (!getout) tr->allsolid = true; return; }
    if (enter < leave && enter > -1 && enter < tr->fraction) {
        tr->fraction = enter < 0 ? 0 : enter;
        tr->plane.normal[0] = n[0]; tr->plane.normal[1] = 0; tr->plane.normal[2] = n[1];
        tr->ent = &world;
    }
}
trace_t SV_Move(vec3_t start, vec3_t mins, vec3_t maxs, vec3_t end, int type, edict_t *passedict)
{
    trace_t tr;
    float ex = (maxs[0] - mins[0])*.5f, ez = (maxs[2] - mins[2])*.5f;
    int i;
    (void)type; (void)passedict;
    memset(&tr, 0, sizeof tr);
    tr.fraction = 1;
    for (i = 0; i < nsolids; i++) clip_solid(&solids[i], start, end, ex, ez, &tr);
    for (i = 0; i < 3; i++) tr.endpos[i] = start[i] + tr.fraction*(end[i] - start[i]);
    return tr;
}

/* ---- the player and the frame ---- */
#define ACRO 20
static edict_t p;
static client_t client;
static float feet(void) { return p.v.origin[2] - FOOT; }
static int grounded(void) { return ((int)p.v.flags & FL_ONGROUND) != 0; }
static void stand(float x)
{
    memset(&p, 0, sizeof p);
    p.v.movetype = MOVETYPE_WALK; p.v.health = 100;
    p.v.mins[0] = -7.32f; p.v.mins[1] = -7.12f; p.v.mins[2] = -FOOT;
    p.v.maxs[0] = 7.32f;  p.v.maxs[1] = 7.12f;  p.v.maxs[2] = FOOT;
    p.v.origin[0] = x; p.v.origin[2] = FOOT + EPS; p.v.flags = FL_ONGROUND;
}
/* what one frame showed */
static float after_air_vx;                 /* the level speed the move set (before the walk) */
static int took_off; static float takeoff_v[3];
/* One server frame of DT seconds: SV_ClientThink (the body's angles from the view, the command, the move, the
 * after-move step), SV_Physics_Client (the game code's pre-think, the velocity check, the walk), then the effects'
 * clock and the sheet as the host writes it. FORWARD the command's forward move (120 full), JUMP the jump key. With
 * the run key held the command is x cl_movespeedkey, as the client sends it (cl_input.c CL_BaseMove). */
static void frame(float dt, float forward, int jump)
{
    int was_ground = grounded();
    host_frametime = dt; sv.time += dt; realtime += dt;
    memset(&cmd, 0, sizeof cmd); cmd.forwardmove = forward*((in_speed.state & 1) ? cl_movespeedkey.value : 1);
    p.v.button2 = jump;
    p.v.angles[0] = -p.v.v_angle[0]/3; p.v.angles[1] = p.v.v_angle[1];
    onground = was_ground; origin = p.v.origin; velocity = p.v.velocity;
    SV_AirMove();
    after_air_vx = p.v.velocity[0];
    aw_move_after(dt);
    /* world.qc PlayerPreThink */
    if (p.v.button2) {
        if (p.v.waterlevel >= 2 && p.v.watertype != CONTENTS_LAVA) p.v.velocity[2] = 140;
        else if (grounded()) { p.v.velocity[2] = 150; p.v.flags = (int)p.v.flags & ~FL_ONGROUND; }
    }
    took_off = was_ground && !grounded() && p.v.velocity[2] > 0;
    if (took_off) VectorCopy(p.v.velocity, takeoff_v);
    SV_CheckVelocity(&p);
    AW_WalkPlayer(&p);
    AW_EffectsTick(&rec, dt);
    aw_character.skills[ACRO] = (short)(rec.skill_base[ACRO] + rec.skill_mod[ACRO]);
}
static void rules(int on) { Cvar_SetValue("aw_jump_rules", (float)on); assert(AW_MoveJumpRules() == on); }

/* A jump from standing (or running, RUN 1) at frame time DT, the forward key held in the air when AIR_FORWARD; every
 * number of the flight. */
typedef struct {
    float takeoff[3];       /* AmiWind units/s */
    float height;           /* the feet's highest point over the floor, original units */
    float air;              /* from the jump frame's start to the end of the frame that landed, s */
    float last_air;         /* ... to the end of the last frame still off the ground */
    float lowest_vz;        /* the lowest up speed seen in the air, AmiWind units/s */
    float air_vx;           /* the level speed the second air frame's move set, AmiWind units/s */
} flight_t;
static flight_t jump_once(float dt, int run, int air_forward, float limit)
{
    flight_t f; float t0 = 0, end_prev = 0, base; int i, up = 0, n = 0, tries = 0;
    memset(&f, 0, sizeof f); f.lowest_vz = 1e9f;
    stand(0);
    in_speed.state = run ? 1 : 0;
    for (i = 0; i < (run ? 20 : 3); i++) frame(dt, run ? 120 : 0, 0);   /* standing, or running up to speed */
    base = feet();                                                     /* the feet at rest, over the floor */
    for (;;) {
        float start = (float)sv.time;
        frame(dt, run || (up && air_forward) ? 120 : 0, !up);
        if (!up) {
            if (!took_off) { assert(++tries < 5); continue; }
            up = 1; t0 = start; VectorCopy(takeoff_v, f.takeoff);
        } else if (++n == 1) f.air_vx = after_air_vx;
        if ((feet() - base)/AW_MOVE_UNIT_SCALE > f.height) f.height = (feet() - base)/AW_MOVE_UNIT_SCALE;
        if (grounded()) { f.air = (float)sv.time - t0; f.last_air = end_prev - t0; break; }
        if (p.v.velocity[2] < f.lowest_vz) f.lowest_vz = p.v.velocity[2];
        end_prev = (float)sv.time;
        assert(sv.time - t0 < limit);
    }
    in_speed.state = 0;
    return f;
}
static int near(float a, float b, float tolerance) { return fabs(a - b) <= tolerance; }

/* GYM-FALL-STATION-74: the stats gym's fall observer (aw_move.c, declared there and by the gym, not in aw_move.h): what
 * the landing's rule took in and gave out, with the hurts and the Acrobatics uses counted at the moment of the call */
extern void (*aw_move_fall_seen)(float height, float acrobatics, float jump, float fatigue, float fatigue_max, float loss,
                                 int knockdown, float health_before);
static struct { int calls, knockdown, falls_at_call, sounds_at_call; float height, acrobatics, jump, fatigue, fatigue_max,
                loss, before, hurt_at_call; } seen;
static void fall_seen(float height, float acrobatics, float jump, float fatigue, float fatigue_max, float loss, int knockdown,
                      float health_before)
{
    seen.calls++; seen.height = height; seen.acrobatics = acrobatics; seen.jump = jump; seen.fatigue = fatigue;
    seen.fatigue_max = fatigue_max; seen.loss = loss; seen.knockdown = knockdown; seen.before = health_before;
    seen.falls_at_call = falls_reported; seen.hurt_at_call = hurt_total; seen.sounds_at_call = health_sounds;
}
/* the gym's drop (aw_gym.c put_player): the player put HEIGHT original units over the floor, still, then the game's own
 * fall to the floor and the after-move step of the next frame, at OpenMW's 1/60 s step */
static void gym_drop(float height)
{
    int i;
    stand(0); frame(1/60.0f, 0, 0); frame(1/60.0f, 0, 0);
    p.v.origin[2] += height*AW_MOVE_UNIT_SCALE;
    VectorCopy(p.v.origin, p.v.oldorigin); VectorCopy(vec3_origin, p.v.velocity);
    for (i = 0; i < 2 || !grounded(); i++) { frame(1/60.0f, 0, 0); assert(i < 600); }
    frame(1/60.0f, 0, 0);
}

/* ---- the reference numbers (OpenMW 0.53's rules, the originals' settings) ---- */
#define V35 307.593f                /* getJump at Acrobatics 35: ((35/15)^4 + 128) x 1.5 x 1.25 + 627.2, / 3 */
#define V1035 7753.73f              /* at 1035: (128 + (50/15)^4 + 3 x 985 x 4) x 1.5 x 1.25 + 627.2, / 3 */
#define G 627.2f
#define AIR35 (2*V35/G)             /* 0.981 s: the flight up and down again, as a continuous fall */
#define HEIGHT35 (V35*V35/(2*G))    /* 75.43: its height */
#define HEIGHT35_STEPS 78.01f       /* OpenMW's own 1/60 s steps (the move by the speed at the step's start): 78.0 */
/* a flight's numbers agree with Acrobatics 35's: the take-off speed, the height between the continuous flight's and
 * OpenMW's steps', and the landing within the frame that crosses 0.981 s, give or take OpenMW's 1/30 s */
static int is_jump35(const flight_t *f)
{
    return near(f->takeoff[2], V35*AW_MOVE_UNIT_SCALE, .01f) && f->height >= HEIGHT35 - .1f &&
           f->height <= HEIGHT35_STEPS + .1f && f->last_air < AIR35 + 1/30.0f && f->air > AIR35 - 1/30.0f;
}

int main(void)
{
    aw_move_settings_t s;
    static const float rates[] = {1/60.0f, .02f, .05f, .08f, .1f};
    flight_t f, old;
    int i;
    float ground_walk, walk;

    setvbuf(stdout, NULL, _IONBF, 0);                     /* the numbers printed so far stay in a failed run's output */
    pr_global_struct = &globals;
    sv.edicts = &world; sv.active = true;
    world.v.solid = SOLID_BSP;
    sv_gravity.value = 800; sv_maxvelocity.value = 2000; sv_friction.value = 4; sv_stopspeed.value = 100;
    sv_edgefriction.value = 2; sv_maxspeed.value = 320; sv_accelerate.value = 10;
    cl_forwardspeed.value = cl_backspeed.value = cl_sidespeed.value = 120; cl_upspeed.value = 200; cl_movespeedkey.value = 1.8f;
    nsolids = 0;
    solids[nsolids].x0 = -100000; solids[nsolids].z0 = -64; solids[nsolids].x1 = 100000; solids[nsolids].z1 = 0; nsolids++;
    memset(&client, 0, sizeof client); client.edict = &p; svs.clients = &client; svs.maxclients = 1; sv_player = &p;
    /* the character: every attribute 50, Athletics 30, Acrobatics 35; nothing carried */
    aw_character.valid = 1;
    for (i = 0; i < 8; i++) aw_character.attributes[i] = 50;
    for (i = 0; i < 27; i++) aw_character.skills[i] = 5;
    aw_character.skills[8] = 30;
    AW_EffectsReset();
    memset(&rec, 0, sizeof rec); rec.reference = AW_ACTOR_PLAYER_REF;
    rec.skill_base[ACRO] = 35; aw_character.skills[ACRO] = 35;
    AW_MoveSettingsDefault(&s);
    assert(AW_MOVE_GRAVITY == G && AW_MOVE_MAX_FALL_SPEED == -4005.5f && s.fJumpMoveBase == .5f && s.fJumpMoveMult == .5f);

    AW_MoveInit();
    assert(AW_MoveJumpRules());                           /* aw_jump_rules 1 is the default */
    assert(jump_status);                                  /* dbg jump's command (MAGIC-EFFECTS-PARITY-TABLE-72) */

    /* 0. getJump's terms as the jump readout shows them (MAGIC-EFFECTS-PARITY-TABLE-72, AW_MoveJumpTerms): the same sums
     * as AW_MoveJumpVelocity, term by term. At the Icarian scroll's Acrobatics 1035: skill 128 + (50/15)^4 + 3 x 985 x 4
     * = 12,071.457, load 1.5 with nothing carried, fatigue 1.25 at full: getJump 7,753.7; half the limit carried (125 of
     * Strength 50 x 5): load 1.0 and 5,238.8; over the limit: no jump, the terms still there. At Acrobatics 35 with a
     * Jump of 10, running, at half fatigue: Jump 640, run x fJumpRunMultiplier (1), fatigue 1.0, air move x 0.675. */
    {aw_move_inputs_t in; aw_move_jump_terms_t t; float skill35;
     memset(&in, 0, sizeof in); in.acrobatics = 1035; in.strength = 50; in.fatigue = in.fatigue_max = 100; in.scale = 1;
     AW_MoveJumpTerms(&s, &in, &t);
     printf("jump terms at Acrobatics 1035: skill %.3f, Jump %.1f, load %.3f (%.3f), run %.2f, fatigue %.4f: getJump %.2f\n",
            t.skill_term, t.jump_term, t.load_term, t.load, t.run_term, t.fatigue_term, t.velocity);
     assert(t.acrobatics == 1035 && near(t.skill_term, 12071.457f, .01f) && t.jump_term == 0 && t.load == 0);
     assert(t.load_term == 1.5f && t.run_term == 1 && t.fatigue_term == 1.25f && t.air_factor == 1);
     assert(near(t.velocity, V1035, .05f) && t.velocity == AW_MoveJumpVelocity(&s, &in));
     in.carried = 125; AW_MoveJumpTerms(&s, &in, &t);
     assert(near(t.load, .5f, 1e-6f) && near(t.load_term, 1, 1e-6f) && near(t.velocity, 5238.84f, .05f));
     assert(t.velocity == AW_MoveJumpVelocity(&s, &in));
     in.carried = 300; AW_MoveJumpTerms(&s, &in, &t);
     assert(t.load > 1 && t.velocity == 0 && AW_MoveJumpVelocity(&s, &in) == 0 && near(t.skill_term, 12071.457f, .01f));
     in.carried = 0; in.acrobatics = 35; in.jump = 10; in.running = 1; in.fatigue = 50; AW_MoveJumpTerms(&s, &in, &t);
     skill35 = 128 + (35/15.0f)*(35/15.0f)*(35/15.0f)*(35/15.0f);
     assert(near(t.skill_term, skill35, .001f) && t.jump_term == 640 && t.run_term == s.fJumpRunMultiplier);
     assert(near(t.fatigue_term, 1, 1e-6f) && near(t.air_factor, .675f, 1e-6f) && t.velocity == AW_MoveJumpVelocity(&s, &in));
     assert(near(t.velocity, ((skill35 + 640)*1.5f*s.fJumpRunMultiplier + G)/3, .01f));}

    /* 1. The jump at Acrobatics 35 (getJump 307.6 original units/s): up 75.4 to 78.0, down again after 0.98 s, at every
     * frame rate; with OpenMW's 1/60 s step (and 0.05 s, three of them) in the 60th step, at 1.0 s. */
    stand(0);
    {aw_move_inputs_t in; AW_MovePlayerInputs(&in); assert(in.acrobatics == 35 && near(AW_MoveJumpVelocity(&s, &in), V35, .01f));}
    for (i = 0; i < (int)(sizeof rates/sizeof rates[0]); i++) {
        unsigned long jumps; float v;
        fatigue = 200;
        f = jump_once(rates[i], 0, 0, 3);
        AW_MoveJumpStatus(&jumps, &v, NULL, NULL);
        printf("Acrobatics 35, frame %.4f s: take-off %.3f orig/s, height %.2f orig, landed %.4f s (last in the air %.4f s)\n",
               rates[i], f.takeoff[2]/AW_MOVE_UNIT_SCALE, f.height, f.air, f.last_air);
        assert(near(v, V35, .01f) && f.takeoff[0] == 0 && f.takeoff[1] == 0);
        assert(is_jump35(&f));
        if (i == 0 || rates[i] == .05f) assert(near(f.air, 1.0f, 1e-4f) && near(f.height, HEIGHT35_STEPS, .1f));
        assert(hurts == 0);                               /* 78 units is under fFallDamageDistanceMin 400 */
    }
    assert(jumps_reported == 5 && near(fatigue, 195, .001f));   /* one Acrobatics use and 5 fatigue a jump */
    /* the landings (LANDING-SOUND-SILENT-70): each of the five, seen by the next frame's after-move step, played
     * DefaultLand once; no Health Damage (no fall damage). Before the change: none. */
    frame(.05f, 0, 0);
    printf("landing sounds after five jumps: %d on the ground, %d in water, %d Health Damage\n", lands, lands_water,
           health_sounds);
    assert(lands == 5 && lands_water == 0 && health_sounds == 0);
    /* the method before: the game code's 150 units/s (600 original), Quake's gravity: 14 units (56 original) for
     * 0.375 s. It misses every number above. */
    rules(0); fatigue = 200;
    old = jump_once(.05f, 0, 0, 3);
    printf("aw_jump_rules 0: take-off %.3f orig/s, height %.2f orig, landed %.4f s\n", old.takeoff[2]/AW_MOVE_UNIT_SCALE,
           old.height, old.air);
    assert(near(old.takeoff[2], 150, .001f) && !is_jump35(&old) && old.height < 60 && old.air < .45f);
    rules(1);

    /* 2. The air move (character.cpp 2217-2224): in the air the move on the ground x min(1, 0.5 + 0.5 x Acrobatics / 100),
     * 0.675 at Acrobatics 35; Quake's air acceleration gave a half of the walk in the first frame. */
    /* The walk on the ground: the move ground() makes is the walk speed exactly; SV_AirMove's wishspeed is its length by
     * mathlib.c VectorNormalize, whose fast inverse square root is about 0.1 % short (37.47 for 37.5), so it is compared
     * with mathlib.c Length of the same vector. The air move takes ground()'s move before that length, so the air
     * factor is measured against the exact walk speed. */
    stand(0); frame(.05f, 120, 0); ground_walk = wishspeed;
    {aw_move_inputs_t in; vec3_t w; AW_MovePlayerInputs(&in); walk = AW_MoveWalkSpeed(&s, &in)*AW_MOVE_UNIT_SCALE;
     w[0] = walk; w[1] = w[2] = 0;
     printf("walk: %.4f units/s (%.2f orig/s); the ground's wishspeed %.4f (Length %.4f)\n", walk, walk/AW_MOVE_UNIT_SCALE,
            ground_walk, Length(w));
     assert(near(walk, 37.5f, 1e-4f) && near(ground_walk, Length(w), 1e-4f) && near(ground_walk, walk, walk*.002f));}
    assert(near(AW_MoveAirFactor(&s, 35), .675f, 1e-6f) && AW_MoveAirFactor(&s, 1035) == 1 && AW_MoveAirFactor(&s, 0) == .5f);
    f = jump_once(.05f, 0, 1, 3);
    printf("air move at Acrobatics 35: %.4f of the walk (%.3f of %.3f units/s)\n", f.air_vx/walk, f.air_vx, walk);
    assert(near(f.air_vx/walk, .675f, .001f));
    rules(0); old = jump_once(.05f, 0, 1, 3); rules(1);
    printf("aw_jump_rules 0: %.4f of the walk\n", old.air_vx/walk);
    assert(!near(old.air_vx/walk, .675f, .01f));

    /* 3. The moving jump (character.cpp 2230-2237): running, 0.707 of getJump up and 0.707 along the run, which becomes
     * the inertia (movementsolver.cpp 172-176): the air move adds to it. The run-up's fatigue is kept at 200 (term 1.25). */
    fatigue = 200; fatigue_kept = 1;
    f = jump_once(.05f, 1, 1, 3);
    {float share = V35*AW_MOVE_JUMP_SHARE*AW_MOVE_UNIT_SCALE, run, xy[2]; aw_move_inputs_t in;
     in_speed.state = 1; AW_MovePlayerInputs(&in); run = AW_MoveRunSpeed(&s, &in)*AW_MOVE_UNIT_SCALE; in_speed.state = 0;
     printf("running jump: take-off %.3f along, %.3f up (units/s); in the air %.3f = %.3f + %.3f x 0.675\n",
            f.takeoff[0], f.takeoff[2], f.air_vx, share, run);
     assert(near(f.takeoff[0], share, .01f) && near(f.takeoff[2], share, .01f) && f.takeoff[1] == 0);
     assert(near(f.air_vx, share + run*.675f, .01f));
     frame(.05f, 0, 0); AW_MoveAirInertia(xy); assert(xy[0] == 0 && xy[1] == 0);   /* on the ground: no inertia */
     /* the readout of this jump (MAGIC-EFFECTS-PARITY-TABLE-72): moving and running, the race's weight 1, the take-off
      * velocity, and its flight measured from the take-off to the landing the next after-move step sees */
     {aw_move_jump_record_t r; float along;
      assert(AW_MoveJumpLast(&r) && r.moving && r.running && r.scale == 1 && r.end == AW_MOVE_JUMP_END_GROUND);
      assert(near(r.velocity[0], share, .01f) && near(r.velocity[2], share, .01f) && near(r.terms.velocity, V35, .01f));
      along = r.to[0] - r.from[0];
      printf("running jump readout: %.1f orig along, top %.2f orig, %.4f s in the air (the flight's %.4f s)\n",
             along/AW_MOVE_UNIT_SCALE, (r.peak - r.from[2])/AW_MOVE_UNIT_SCALE, r.air, f.air);
      assert(near(r.air, f.air, 1e-3f) && near((r.peak - r.from[2])/AW_MOVE_UNIT_SCALE, f.height, .1f));
      assert(along >= share*(f.air - .1f) && along <= (share + run)*f.air);}
     /* New Game's reset (aw_loadfail.c) clears it in the air too */
     stand(0); in_speed.state = 1; for (i = 0; i < 20; i++) frame(.05f, 120, 0); frame(.05f, 120, 1); in_speed.state = 0;
     AW_MoveAirInertia(xy); assert(xy[0] > 50); AW_MoveAirReset(); AW_MoveAirInertia(xy); assert(xy[0] == 0 && xy[1] == 0);}
    fatigue_kept = 0;

    /* 4. The Scroll of Icarian Flight (sc_icarianflight: Fortify Acrobatics 1000 for 7 s on self, as the UESP mirror
     * gives the record): Acrobatics 1035 for 7 s. The jump: getJump 7753.7 original units/s, up about 47,928 for 12.4 s,
     * the air move x 1; the fall stops growing at MaxFallSpeed -4005.5; the effect has ended long before the landing at
     * about 27.5 s, which costs the original's fall damage at Acrobatics 35. */
    fatigue = 200; hurts = 0; hurt_total = 0; falls_reported = 0;
    stand(0); frame(.05f, 0, 0);
    assert(AW_EffectsLand(&rec, 83, ACRO, 1000, 7, AW_EFFECT_SOURCE_ITEM) == 1);   /* Fortify Skill (83), Acrobatics */
    frame(.05f, 0, 0);
    assert(aw_character.skills[ACRO] == 1035);
    {aw_move_inputs_t in; AW_MovePlayerInputs(&in); assert(near(AW_MoveJumpVelocity(&s, &in), V1035, .05f));}
    {float height_cont = V1035*V1035/(2*G), cap = -4005.5f, t_cap, fall_cap, air_cont, landed, term, expected;
     unsigned long jumps; float v; int knockdown, lands0 = lands, health0 = health_sounds;
     t_cap = -cap/G; fall_cap = cap*cap/(2*G);
     air_cont = V1035/G + t_cap + (height_cont - fall_cap)/-cap;
     /* the jump frame starts a fresh flight; the forward key in the air from the second frame */
     f = jump_once(.05f, 0, 1, 40);
     frame(.05f, 0, 0);       /* the landing's damage is dealt in the next frame's after-move step (player_fall) */
     /* LANDING-SOUND-SILENT-70: the landing that costs health plays DefaultLand and Health Damage, once each */
     assert(lands == lands0 + 1 && health_sounds == health0 + 1);
     AW_MoveJumpStatus(&jumps, &v, &landed, NULL);
     printf("Icarian Flight: take-off %.2f orig/s, height %.1f orig (%.1f continuous), lowest up speed %.2f orig/s, "
            "landed after %.3f s (%.3f continuous), air move %.4f of the walk\n", f.takeoff[2]/AW_MOVE_UNIT_SCALE,
            f.height, height_cont, f.lowest_vz/AW_MOVE_UNIT_SCALE, f.air, air_cont, f.air_vx/walk);
     assert(near(v, V1035, .05f) && near(f.takeoff[2], V1035*AW_MOVE_UNIT_SCALE, .02f));
     assert(near(f.air_vx/walk, 1, .001f));                            /* Acrobatics 1035: the full move in the air */
     /* OpenMW's steps move by the speed at each step's start: g x 1/120 x the time over the continuous flight, v / 120
      * at the top; 4 units for the float sums of 250 frames at 12,000 units up */
     assert(f.height >= height_cont - 4 && f.height <= height_cont + V1035/120 + 4);
     assert(near(f.lowest_vz, cap*AW_MOVE_UNIT_SCALE, .01f));          /* MaxFallSpeed, reached and kept */
     assert(near(f.air, air_cont, .15f));
     assert(aw_character.skills[ACRO] == 35 && rec.skill_mod[ACRO] == 0);   /* the 7 s ended in the air */
     /* the readout (MAGIC-EFFECTS-PARITY-TABLE-72): the take-off's terms under the scroll and the flight, and dbg jump's
      * text */
     {aw_move_jump_record_t r;
      assert(AW_MoveJumpLast(&r) && !r.moving && !r.running && r.scale == 1 && r.end == AW_MOVE_JUMP_END_GROUND);
      assert(r.terms.acrobatics == 1035 && near(r.terms.skill_term, 12071.457f, .01f) && r.terms.load_term == 1.5f);
      assert(r.terms.fatigue_term == 1.25f && near(r.terms.velocity, V1035, .05f) && r.terms.air_factor == 1);
      assert(near(r.air, f.air, 1e-3f) && near((r.peak - r.from[2])/AW_MOVE_UNIT_SCALE, f.height, .1f));
      printed_n = 0; printed[0] = 0; jump_status();
      printf("dbg jump after the scroll's jump:\n%s", printed);
      assert(strstr(printed, "getJump 7753.7 orig/s = ((skill 12071.457 + Jump 0.0) x load 1.500 x run 1.00 x fatigue 1.2500"));
      assert(strstr(printed, "race weight 1.000") && strstr(printed, "flight: landed after") && strstr(printed, "A jump now"));}
     /* the landing: getFallDamage at Acrobatics 35 from the height fallen, the health lost at the fatigue then */
     assert(hurts == 1 && near(landed, f.height, 2));
     {aw_move_inputs_t in; AW_MovePlayerInputs(&in);
      term = AW_MoveFatigueTerm(&s, &in);
      expected = AW_MoveFallHealthLoss(AW_MoveFallDamage(&s, landed, 35, 0), term);
      knockdown = AW_MoveFallKnockdown(AW_MoveFallDamage(&s, landed, 35, 0), 35, term);}
     printf("Icarian Flight landing: fell %.1f orig, damage %.1f, health lost %.1f at fatigue term %.4f "
            "((height - 400 - 52.5) x 0.07 x 0.9 x (1 - 0.25 x term))\n", landed, AW_MoveFallDamage(&s, landed, 35, 0),
            hurt_total, term);
     assert(near(term, 1.2375f, 1e-4f));                               /* the jump's 5 fatigue spent */
     assert(near(hurt_total, expected, .01f) && near(hurt_total, (landed - 452.5f)*.063f*(1 - .25f*1.2375f), .5f));
     assert(hurt_total > 2060 && hurt_total < 2075 && knockdown && falls_reported == 0);}
    /* the method before ignores the scroll: the same 150 units/s */
    rules(0); fatigue = 200;
    assert(AW_EffectsLand(&rec, 83, ACRO, 1000, 7, AW_EFFECT_SOURCE_ITEM) == 1);
    frame(.05f, 0, 0); assert(aw_character.skills[ACRO] == 1035);
    old = jump_once(.05f, 0, 0, 3);
    printf("aw_jump_rules 0 under the scroll: take-off %.1f orig/s, height %.1f orig\n", old.takeoff[2]/AW_MOVE_UNIT_SCALE,
           old.height);
    assert(near(old.takeoff[2], 150, .001f) && old.height < 60);
    AW_EffectsEnd(&rec, AW_ACTOR_PLAYER_REF, 83); assert(aw_character.skills[ACRO] == 1035 && rec.skill_mod[ACRO] == 0);
    frame(.05f, 0, 0); assert(aw_character.skills[ACRO] == 35);
    rules(1);

    /* 5. Levitate (npc.cpp getMaxSpeed, movementsolver.cpp 162-167): along the view at the fly speed, fMinFlySpeed +
     * 0.01 x (Speed + magnitude) x (fMaxFlySpeed - fMinFlySpeed) = 5 + 0.7 x 295 = 211.5 original units/s at Speed 50
     * and Levitate 20; no gravity: it hovers without input. */
    fatigue = 200; hurts = 0;
    stand(0); frame(.05f, 0, 0);
    assert(AW_EffectsLand(&rec, AW_EFFECT_LEVITATE, AW_EFFECT_NO_ARG, 20, 60, AW_EFFECT_SOURCE_ITEM) == 1);
    {float fly = 211.5f*AW_MOVE_UNIT_SCALE, x0, z0, d; aw_move_inputs_t in; int lands0 = lands;
     AW_MovePlayerInputs(&in); assert(in.levitate == 20 && in.levitation_enabled && near(AW_MoveMaxSpeed(&s, &in), 211.5f, .01f));
     p.v.v_angle[0] = -45;                                              /* looking up 45 degrees */
     x0 = p.v.origin[0]; z0 = p.v.origin[2];
     for (i = 0; i < 20; i++) frame(.05f, 120, 0);
     d = (float)sqrt((p.v.origin[0] - x0)*(p.v.origin[0] - x0) + (p.v.origin[2] - z0)*(p.v.origin[2] - z0));
     printf("Levitate 20: %.3f units in 1 s (%.3f units/s, %.2f orig/s), up %.3f, along %.3f\n", d, d, d/AW_MOVE_UNIT_SCALE,
            p.v.origin[2] - z0, p.v.origin[0] - x0);
     assert(near(d, fly, fly*.005f) && near(p.v.origin[2] - z0, p.v.origin[0] - x0, .01f) && !grounded());
     z0 = p.v.origin[2];
     for (i = 0; i < 40; i++) frame(.05f, 0, 0);                      /* no input: it hovers */
     assert(near(p.v.origin[2], z0, .001f) && p.v.velocity[2] == 0 && !grounded());
     p.v.v_angle[0] = 45;                                               /* down to the floor, and held there */
     for (i = 0; i < 40; i++) frame(.05f, 120, 0);
     assert(feet() >= 0 && feet() < .1f);
     p.v.v_angle[0] = -90;                                              /* straight up 20 units */
     for (i = 0; i < 2; i++) frame(.05f, 120, 0);
     p.v.v_angle[0] = 0;
     for (i = 0; i < 4; i++) frame(.05f, 0, 0);
     z0 = feet(); assert(z0 > 5 && !grounded());
     assert(hurts == 0);
     assert(lands == lands0);              /* flying down onto the floor and up again: no landing (character.cpp !flying) */
     /* the method before: Levitate does not fly, the forward key walks on the floor */
     rules(0); p.v.v_angle[0] = -45;
     for (i = 0; i < 20; i++) frame(.05f, 120, 0);
     assert(grounded() && feet() < .1f);
     printf("aw_jump_rules 0 with Levitate: on the floor (%.3f over it)\n", feet());
     rules(1);
     p.v.v_angle[0] = -90; for (i = 0; i < 3; i++) frame(.05f, 120, 0);
     p.v.v_angle[0] = 0; frame(.05f, 0, 0); z0 = feet(); assert(z0 > 5 && !grounded());

     /* 6. DisableLevitation (spelleffects.cpp 965-977): the Levitate effect is taken off with the game's line, the
      * player falls by the original's gravity and lands; EnableLevitation and a new Levitate fly again. */
     {unsigned long removed; float t = 0, expected_t;
      levitation_allowed = 0; subtitles = 0;
      while (!grounded()) { frame(.05f, 0, 0); t += .05f; assert(t < 3); }
      AW_MoveJumpStatus(NULL, NULL, NULL, &removed);
      expected_t = (float)sqrt(2*(z0 - EPS)/AW_MOVE_UNIT_SCALE/G);
      printf("DisableLevitation: Levitate taken off (%lu), \"%s\"; fell %.2f units in %.2f s (%.3f s by the original's "
             "gravity)\n", removed, subtitle, z0, t, expected_t);
      assert(removed == 1 && subtitles == 1 && !strcmp(subtitle, "Levitation magic does not work here."));
      assert(AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF, AW_EFFECT_LEVITATE, AW_EFFECT_NO_ARG) == 0);
      assert(t >= expected_t - .05f && t <= expected_t + .1f);
      /* the fall once the Levitate is gone ends in a landing: DefaultLand, seen in the next frame */
      frame(.05f, 0, 0); assert(lands == lands0 + 1);
      levitation_allowed = 1;
      assert(AW_EffectsLand(&rec, AW_EFFECT_LEVITATE, AW_EFFECT_NO_ARG, 20, 60, AW_EFFECT_SOURCE_ITEM) == 1);
      p.v.v_angle[0] = -90; for (i = 0; i < 3; i++) frame(.05f, 120, 0);
      assert(feet() > 5 && !grounded());
      AW_MoveJumpStatus(NULL, NULL, NULL, &removed); assert(removed == 1);
      AW_EffectsEnd(NULL, AW_ACTOR_PLAYER_REF, AW_EFFECT_LEVITATE);
      p.v.v_angle[0] = 0;
      for (i = 0, t = 0; !grounded(); i++) { frame(.05f, 0, 0); assert(i < 60); }}}

    /* 6b. dbg levitate (DBG-LEVITATE-73): the player's own Levitate until it is switched off, through the command and
     * the engine's frame: the flight and its speed are the effect's; it flies where the scripts disable levitation,
     * whose switch it never changes, while a spell's Levitate there is still taken off with the game's line; a removal
     * of the player's effects takes it for one frame; a load ends it with a line; off, the player falls; New Game's
     * reset ends it. */
    {aw_move_inputs_t in; unsigned long removed0, removed; float z0;
     assert(levitate_command && levitate_reset && levitate_digest && !levitate_digest());
     levitate("status", NULL); assert(strstr(printed, "dbg levitate: off"));
     levitate("on", "0"); assert(strstr(printed, "whole number 1..100") && !debug_levitate_on());
     levitate("101", NULL); assert(strstr(printed, "whole number 1..100") && !debug_levitate_on());
     levitate("on", "x"); assert(strstr(printed, "whole number 1..100") && !debug_levitate_on());
     levitate("off", "20"); assert(strstr(printed, "Usage: dbg levitate") && !debug_levitate_on());
     AW_MoveJumpStatus(NULL, NULL, NULL, &removed0);
     levitation_allowed = 0; subtitles = 0;                         /* the scripts' DisableLevitation */
     AW_MovePlayerInputs(&in); assert(!in.levitation_enabled && in.levitate == 0);
     levitate("on", "20");
     printf("dbg levitate on 20 with levitation disabled: %s", printed);
     assert(strstr(printed, "dbg levitate ON: Levitate 20 pts") && strstr(printed, "this one flies anyway"));
     assert(debug_levitate_on() && levitate_digest() == 1);
     AW_MovePlayerInputs(&in);
     assert(in.levitate == 20 && in.levitation_enabled && near(AW_MoveMaxSpeed(&s, &in), 211.5f, .01f));
     p.v.v_angle[0] = -90; for (i = 0; i < 3; i++) frame(.05f, 120, 0);
     p.v.v_angle[0] = 0; for (i = 0; i < 40; i++) frame(.05f, 0, 0);   /* two seconds with the switch off: it hovers */
     z0 = feet();
     assert(z0 > 5 && !grounded() && levitation_allowed == 0 && subtitles == 0 && debug_levitate_on());
     AW_MoveJumpStatus(NULL, NULL, NULL, &removed); assert(removed == removed0);
     /* a spell's Levitate there: taken off with the game's line, the debug one put back at once and flying on */
     assert(AW_EffectsLand(&rec, AW_EFFECT_LEVITATE, AW_EFFECT_NO_ARG, 5, 60, AW_EFFECT_SOURCE_ITEM) == 1);
     frame(.05f, 0, 0);
     AW_MoveJumpStatus(NULL, NULL, NULL, &removed);
     assert(removed == removed0 + 1 && subtitles == 1 && debug_levitate_on() && !grounded());
     assert(AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF, AW_EFFECT_LEVITATE, AW_EFFECT_NO_ARG) == 20);
     for (i = 0; i < 20; i++) frame(.05f, 0, 0);
     assert(near(feet(), z0, .001f));
     /* a script removes the player's effects: put back by the next frame */
     assert(AW_EffectsRemoveSource(&rec, AW_EFFECT_SOURCE_DEBUG) == 1 && !debug_levitate_on());
     frame(.05f, 0, 0); assert(debug_levitate_on() && !grounded());
     /* a load (the effects read again, aw_effects.c AW_EffectsImport): off with a line, and he falls */
     printed_n = 0; printed[0] = 0;
     AW_EffectsReset();
     frame(.05f, 0, 0);
     assert(strstr(printed, "dbg levitate: off (a game was loaded or started)") && !debug_levitate_on() && !levitate_digest());
     for (i = 0; !grounded(); i++) { frame(.05f, 0, 0); assert(i < 60); }
     /* the default magnitude, off by the command, the bare toggle both ways, New Game */
     levitate(NULL, NULL); AW_MovePlayerInputs(&in); assert(debug_levitate_on() && in.levitate == 10 && in.levitation_enabled);
     levitate("15", NULL); AW_MovePlayerInputs(&in); assert(in.levitate == 15);   /* a new magnitude replaces the old */
     levitate("off", NULL); assert(strstr(printed, "dbg levitate: off (switched off)") && !debug_levitate_on());
     AW_MovePlayerInputs(&in); assert(in.levitate == 0 && !in.levitation_enabled);
     levitate(NULL, NULL); assert(debug_levitate_on());
     levitate(NULL, NULL); assert(!debug_levitate_on() && !levitate_digest());
     levitate("on", NULL); levitate_reset(1); AW_EffectsReset();   /* New Game: the registry, then the pool's own reset */
     assert(!levitate_digest() && !debug_levitate_on());
     printed_n = 0; printed[0] = 0; frame(.05f, 0, 0); assert(!printed[0]);   /* off already: no second line */
     levitation_allowed = 1;
     printf("dbg levitate: flew with levitation disabled (the switch unchanged), kept over a spell's removal and a "
            "script's, off at a load with its line, the bare toggle, New Game\n");}

    /* 7. MAGIC-PARALYZE-DOES-NOT-HOLD-72 (OpenMW 0.53 creaturestats.cpp isParalyzed, worldimp.cpp 2083 isFlying,
     * physicssystem.cpp 673 inert, character.cpp skipAnim): a Paralyze on the levitating player takes his flight: he falls
     * by the original's gravity and lands, the forward key held; on the floor it moves him nowhere, his speed and jump
     * are 0; in god mode it holds nothing; when it ends he flies again. Before the change he flew and walked on under it. */
    {float x0, z0, t = 0, expected_t; aw_move_inputs_t in;
     stand(0); frame(.05f, 0, 0);
     assert(AW_EffectsLand(&rec, AW_EFFECT_LEVITATE, AW_EFFECT_NO_ARG, 20, 60, AW_EFFECT_SOURCE_ITEM) == 1);
     p.v.v_angle[0] = -90; for (i = 0; i < 3; i++) frame(.05f, 120, 0);
     p.v.v_angle[0] = 0; for (i = 0; i < 4; i++) frame(.05f, 0, 0);
     z0 = feet(); assert(z0 > 5 && !grounded());
     assert(AW_EffectsLand(&rec, AW_EFFECT_PARALYZE, AW_EFFECT_NO_ARG, 1, 30, AW_EFFECT_SOURCE_ITEM) == 1);
     AW_MovePlayerInputs(&in);
     assert(in.paralyzed && in.levitate == 0 && AW_MoveMaxSpeed(&s, &in) == 0 && AW_MoveJumpVelocity(&s, &in) == 0);
     x0 = p.v.origin[0];
     while (!grounded()) { frame(.05f, 120, 0); t += .05f; assert(t < 3); }
     expected_t = (float)sqrt(2*(z0 - EPS)/AW_MOVE_UNIT_SCALE/G);
     printf("Paralyze while levitating: fell %.2f units in %.2f s (%.3f s by the original's gravity), %.3f along with the "
            "forward key held\n", z0, t, expected_t, p.v.origin[0] - x0);
     assert(t >= expected_t - .05f && t <= expected_t + .1f && near(p.v.origin[0], x0, .001f));
     for (i = 0; i < 20; i++) frame(.05f, 120, 0);
     assert(near(p.v.origin[0], x0, .001f) && grounded());                    /* on the floor: the key moves him nowhere */
     frame(.05f, 0, 1); frame(.05f, 0, 0); assert(grounded() && feet() < .1f); /* and the jump key lifts him nowhere */
     p.v.flags = (float)((int)p.v.flags | FL_GODMODE);                         /* god mode: nothing holds him */
     AW_MovePlayerInputs(&in); assert(!in.paralyzed && in.levitate == 20 && AW_MoveMaxSpeed(&s, &in) > 0);
     p.v.flags = (float)((int)p.v.flags & ~FL_GODMODE);
     AW_EffectsEnd(NULL, AW_ACTOR_PLAYER_REF, AW_EFFECT_PARALYZE);
     AW_MovePlayerInputs(&in); assert(!in.paralyzed && in.levitate == 20);
     p.v.v_angle[0] = -90; for (i = 0; i < 3; i++) frame(.05f, 120, 0);
     assert(feet() > 5 && !grounded());                                        /* free: he flies again */
     AW_EffectsEnd(NULL, AW_ACTOR_PLAYER_REF, AW_EFFECT_LEVITATE);
     p.v.v_angle[0] = 0;
     for (i = 0; !grounded(); i++) { frame(.05f, 0, 0); assert(i < 60); }}

    /* 8. The landing's sounds in water (LANDING-SOUND-SILENT-70; OpenMW 0.53 character.cpp 2198-2290): a jump that comes
     * down with the feet in the water plays DefaultLandWater; one that comes down into water deep enough to swim lands
     * there (no longer in a jump) and plays it too; walking on the floor plays none. The water level is set by hand as
     * the walk would set it (this floor has no water). */
    {int l0, w0;
     fatigue = 200;
     f = jump_once(.05f, 0, 0, 3);
     l0 = lands; w0 = lands_water;
     p.v.waterlevel = 1;
     frame(.05f, 0, 0);
     assert(lands == l0 && lands_water == w0 + 1);
     p.v.waterlevel = 0;
     for (i = 0; i < 20; i++) frame(.05f, 120, 0);
     assert(lands == l0 && lands_water == w0 + 1);
     stand(0); frame(.05f, 0, 0);
     for (i = 0; i < 5 && grounded(); i++) frame(.05f, 0, 1);
     frame(.05f, 0, 0); frame(.05f, 0, 0);
     assert(!grounded() && lands == l0 && lands_water == w0 + 1);
     p.v.waterlevel = 2;
     frame(.05f, 0, 0);
     printf("landing sounds in water: %d (a shallow landing and a dive), on the ground %d\n", lands_water - w0, lands - l0);
     assert(lands == l0 && lands_water == w0 + 2);}

    /* 9. GYM-FALL-STATION-74 (STATS-GYM-73: the gym's fall shaft): the landing tells the gym's observer the height fallen,
     * the Acrobatics and Jump the rule read, the fatigue, the health lost, the knockdown and the health before, after the
     * hurt and before the Acrobatics use. At Acrobatics 35, full fatigue (term 1.25), no Jump (OpenMW 0.53 character.cpp
     * 282-311 and 2243-2277 with Morrowind.esm's fFallDamageDistanceMin 400, fFallDistanceBase 0, fFallDistanceMult 0.07,
     * fFallAcroBase 0.25, fFallAcroMult 0.01): 300 units cost nothing (under 400; the observer still sees the landing);
     * 460 cost (460 - 400 - 52.5) x 0.07 x 0.9 = 0.4725 damage, 0.325 health, a use; 800 cost 21.89 damage, 15.05 health, a
     * use; 1300 cost 53.39 damage, over 35 x 1.25 = 43.75: a knockdown, 36.71 health and no use. In god mode the landing is
     * not judged and the observer sees nothing. Before the change there was no observer (this does not link). */
    {static const float heights[] = {300, 460, 800, 1300};
     static const int hurt[] = {0, 1, 1, 1}, knocked[] = {0, 0, 0, 1};
     static const float loss[] = {0, .3248f, 15.05f, 36.71f};
     stand(0); frame(1/60.0f, 0, 0);
     assert(!aw_move_fall_seen);                                     /* nothing listens until the gym does */
     aw_move_fall_seen = fall_seen;
     for (i = 0; i < 4; i++) {
         float damage, term; int falls0 = falls_reported, sounds0 = health_sounds, calls0 = seen.calls;
         fatigue = 200; hurt_total = 0; hurts = 0;
         gym_drop(heights[i]);
         term = 1.25f;
         damage = AW_MoveFallDamage(&s, seen.height, 35, 0);
         printf("gym drop %.0f: seen height %.2f, Acrobatics %.0f, Jump %.0f, fatigue %.0f of %.0f, loss %.4f (damage %.4f), "
                "knockdown %d, health before %.1f; uses %d at the call, %d after\n", heights[i], seen.height, seen.acrobatics,
                seen.jump, seen.fatigue, seen.fatigue_max, seen.loss, damage, seen.knockdown, seen.before,
                seen.falls_at_call - falls0, falls_reported - falls0);
         assert(seen.calls == calls0 + 1 && near(seen.height, heights[i], .5f));
         assert(seen.acrobatics == 35 && seen.jump == 0 && seen.fatigue == 200 && seen.fatigue_max == 200 && seen.before == 100);
         assert(near(seen.loss, loss[i], .01f) && near(seen.loss, AW_MoveFallHealthLoss(damage, term), 1e-4f));
         assert(seen.knockdown == knocked[i] && seen.knockdown == AW_MoveFallKnockdown(damage, 35, term));
         assert(hurts == hurt[i] && near(hurt_total, seen.loss, 1e-6f) && near(seen.hurt_at_call, seen.loss, 1e-6f));
         assert(seen.sounds_at_call == sounds0 + hurt[i]);           /* the Health Damage before the call */
         assert(seen.falls_at_call == falls0);                       /* the use after it */
         assert(falls_reported == falls0 + (hurt[i] && !knocked[i]));
     }
     /* god mode: no judged landing, nothing seen (the gym refuses god mode and dbg vanish) */
     {int calls0 = seen.calls; stand(0); p.v.flags = (float)((int)p.v.flags | FL_GODMODE);
      frame(1/60.0f, 0, 0); p.v.origin[2] += 800*AW_MOVE_UNIT_SCALE; VectorCopy(vec3_origin, p.v.velocity);
      for (i = 0; i < 2 || !grounded(); i++) { frame(1/60.0f, 0, 0); assert(i < 600); }
      frame(1/60.0f, 0, 0);
      assert(seen.calls == calls0);
      p.v.flags = (float)((int)p.v.flags & ~FL_GODMODE);}
     aw_move_fall_seen = NULL;
     printf("gym fall observer: 4 drops seen with the rule's inputs and outputs, the use after the call; god mode unseen\n");}

    puts("jump rules: getJump from the live Acrobatics (307.6 at 35, 7753.7 under Icarian Flight), the original's gravity "
         "in 1/60 s steps with MaxFallSpeed, the air move x 0.675 / 1, the running jump's 0.707 shares and inertia, the fall "
         "damage after the scroll, Levitate along the view without gravity, DisableLevitation; aw_jump_rules 0 misses them");
    return 0;
}
