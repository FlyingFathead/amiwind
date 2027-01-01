/* SPDX-License-Identifier: GPL-2.0-or-later
 * A walk from a level floor onto one that rises by a tenth of a degree (sv_phys.c SV_FlyMove, aw_walk.c AW_WalkPlayer,
 * AW_ActorStep), on the numbers of the doorway of the hinged door 332331 in Andrano Ancestral Tomb (map ri8c361151ce):
 * the level floor tile ends at local y 1408, the next one rises .00179 a unit from there. The walk goes along x here
 * (x = -y); the heights are the room's. The box sweep is the one of tests/aga_actor_walk_test.c: exact, a contact
 * margin of 1/32 kept, a point on a plane outside it. The player's speed is made as sv_user.c makes it on the ground
 * (SV_UserFriction, SV_Accelerate). Prints, for every height above the floor he can stand at, where he ends. */
#include "quakedef.h"
#include "aw_ambient.h"
#include <assert.h>
#include <stdarg.h>

server_t sv;
server_static_t svs;
int pr_edict_size = sizeof(edict_t);
double host_frametime = 0.05;
globalvars_t *pr_global_struct;
static globalvars_t globals;
static edict_t world;
extern cvar_t sv_gravity, sv_maxvelocity;
void Con_Printf(char *fmt, ...) { (void)fmt; }
void Con_DPrintf(char *fmt, ...) { (void)fmt; }
void Sys_Error(char *fmt, ...) { va_list ap; va_start(ap, fmt); vprintf(fmt, ap); va_end(ap); exit(2); }
void SV_LinkEdict(edict_t *e, qboolean touch) { (void)e; (void)touch; }
int SV_PointContents(vec3_t p) { (void)p; return CONTENTS_EMPTY; }
void PR_ExecuteProgram(func_t f) { (void)f; }
eval_t *GetEdictFieldValue(edict_t *e, char *field) { (void)e; (void)field; return NULL; }
edict_t *SV_TestEntityPosition(edict_t *e)
{
    return SV_Move(e->v.origin, e->v.mins, e->v.maxs, e->v.origin, MOVE_NORMAL, e).startsolid ? &world : NULL;
}
edict_t *SV_TestWorldPosition(edict_t *e) { return SV_TestEntityPosition(e); }
int SV_FlyMove(edict_t *ent, float time, trace_t *steptrace);

#define MAXPTS 4
#define EPS 0.03125f
typedef struct { int n; float x[MAXPTS], z[MAXPTS]; } solid_t;   /* convex, counter-clockwise in x/z */
static solid_t solids[4];
static int nsolids;
static void solid(int n, const float *xz)
{
    solid_t *s = &solids[nsolids++];
    int i;
    s->n = n;
    for (i = 0; i < n; i++) { s->x[i] = xz[2*i]; s->z[i] = xz[2*i+1]; }
}
static void clip_solid(const solid_t *s, const vec3_t a, const vec3_t b, float ex, float ez, trace_t *tr)
{
    float pn[MAXPTS+4][2], pd[MAXPTS+4], enter = -1, leave = 1, minx = 1e9f, maxx = -1e9f, minz = 1e9f, maxz = -1e9f;
    int i, np = 0, getout = 0, startout = 0, hit = -1;
    for (i = 0; i < s->n; i++) {
        int j = (i + 1) % s->n;
        float dx = s->x[j] - s->x[i], dz = s->z[j] - s->z[i], len = sqrt(dx*dx + dz*dz);
        pn[np][0] = dz/len; pn[np][1] = -dx/len;
        pd[np] = pn[np][0]*s->x[i] + pn[np][1]*s->z[i] + fabs(pn[np][0])*ex + fabs(pn[np][1])*ez;
        np++;
        if (s->x[i] < minx) minx = s->x[i];
        if (s->x[i] > maxx) maxx = s->x[i];
        if (s->z[i] < minz) minz = s->z[i];
        if (s->z[i] > maxz) maxz = s->z[i];
    }
    pn[np][0] = 1;  pn[np][1] = 0;  pd[np++] = maxx + ex;
    pn[np][0] = -1; pn[np][1] = 0;  pd[np++] = -(minx - ex);
    pn[np][0] = 0;  pn[np][1] = 1;  pd[np++] = maxz + ez;
    pn[np][0] = 0;  pn[np][1] = -1; pd[np++] = -(minz - ez);
    for (i = 0; i < np; i++) {
        float d1 = pn[i][0]*a[0] + pn[i][1]*a[2] - pd[i], d2 = pn[i][0]*b[0] + pn[i][1]*b[2] - pd[i], f;
        if (d2 >= 0) getout = 1;
        if (d1 >= 0) startout = 1;
        if (d1 >= 0 && d2 >= 0) return;
        if (d1 < 0 && d2 < 0) continue;
        if (d1 > d2) { f = (d1 - EPS)/(d1 - d2); if (f < 0) f = 0; if (f > enter) { enter = f; hit = i; } }
        else { f = (d1 + EPS)/(d1 - d2); if (f < leave) leave = f; }
    }
    if (!startout) { tr->startsolid = true; if (!getout) tr->allsolid = true; return; }
    if (enter < leave && enter > -1 && enter < tr->fraction) {
        tr->fraction = enter;
        tr->plane.normal[0] = pn[hit][0]; tr->plane.normal[1] = 0; tr->plane.normal[2] = pn[hit][1];
        tr->ent = &world;
    }
}
trace_t SV_Move(vec3_t start, vec3_t mins, vec3_t maxs, vec3_t end, int type, edict_t *passedict)
{
    trace_t tr;
    vec3_t a, b;
    float ex = (maxs[0] - mins[0])*.5f, ez = (maxs[2] - mins[2])*.5f;
    int i;
    (void)type; (void)passedict;
    memset(&tr, 0, sizeof tr);
    tr.fraction = 1;
    for (i = 0; i < 3; i++) { float c = (mins[i] + maxs[i])*.5f; a[i] = start[i] + c; b[i] = end[i] + c; }
    for (i = 0; i < nsolids; i++) clip_solid(&solids[i], a, b, ex, ez, &tr);
    for (i = 0; i < 3; i++) tr.endpos[i] = start[i] + tr.fraction*(end[i] - start[i]);
    return tr;
}

#define FLOOR 3440.2f        /* the level floor's height */
#define SEAM -1408.0f        /* where it ends and the gentle one begins */
#define RISE .00179f         /* the gentle floor's rise a unit */
static float rise = RISE;    /* the rise of the floor behind the seam in this case */
#define FEET 16.625f
#define START -1437.0f       /* before the doorway */
#define GOAL -1376.0f        /* past it */
static void floors(void)
{
    float a[8] = { -1472, 3375, SEAM, 3375, SEAM, FLOOR, -1472, FLOOR };
    float b[8] = { SEAM, 3375, -1224, 3375, -1224, FLOOR + rise*184, SEAM, FLOOR };
    nsolids = 0;
    solid(4, a);
    solid(4, b);
}
static float floor_at(float x)      /* under the front edge, the highest floor the box meets */
{
    x += 7.12f;
    return x > SEAM ? FLOOR + rise*(x - SEAM) : FLOOR;
}
static void player(edict_t *p, float margin)
{
    memset(p, 0, sizeof *p);
    p->v.movetype = MOVETYPE_WALK;
    p->v.mins[0] = -7.12f; p->v.mins[1] = -7.32f; p->v.mins[2] = -FEET;
    p->v.maxs[0] = 7.12f;  p->v.maxs[1] = 7.32f;  p->v.maxs[2] = FEET;
    p->v.origin[0] = START; p->v.origin[2] = FLOOR + FEET + margin;
    p->v.flags = FL_ONGROUND;
}
/* sv_user.c on the ground: friction 4, stop speed 100, acceleration 10, toward WISH along x */
static void speed(edict_t *p, float wish)
{
    float v = p->v.velocity[0], drop = (v < 100 ? 100 : v)*4*host_frametime, add, acc;
    v = v > drop ? v - drop : 0;
    add = wish - v; acc = 10*host_frametime*wish;
    if (add > 0) v += acc < add ? acc : add;
    p->v.velocity[0] = v; p->v.velocity[1] = 0;
}
/* Walked until GOAL or SECONDS: where he ends; *HIGH the most he stood over the floor and its contact margin */
static int airborne;        /* frames off the ground */
static float walked(edict_t *p, float wish, float seconds, float *high)
{
    int n = (int)(seconds/host_frametime);
    *high = 0;
    while (n-- > 0 && p->v.origin[0] < GOAL) {
        float over;
        speed(p, wish);
        AW_WalkPlayer(p);
        over = p->v.origin[2] - FEET - floor_at(p->v.origin[0]) - EPS;
        if (over > *high) *high = over;
        if (!((int)p->v.flags & FL_ONGROUND)) airborne++;
    }
    return p->v.origin[0];
}

/* One move of SV_FlyMove's own, the box MARGIN over the floor at X: the way covered along x; *UP the up speed after it */
static float one_move(edict_t *p, float x, float margin, float vx, float vz, float *up)
{
    p->v.origin[0] = x; p->v.origin[1] = 0; p->v.origin[2] = floor_at(x) + FEET + margin;
    p->v.velocity[0] = vx; p->v.velocity[1] = 0; p->v.velocity[2] = vz;
    SV_FlyMove(p, 1/30.0f, NULL);
    *up = p->v.velocity[2];
    return p->v.origin[0] - x;
}

int main(void)
{
    static const float margins[] = { .03125f, .028f, .025f, .02f, .015f, .0145f, .01f, .005f, .001f };
    static const double frames[] = { 1/60.0, .0165, 1/40.0, 1/30.0, 1/20.0 };
    static const float speeds[] = { 42.7f, 46.9f };      /* the player in his armour, and one with nothing on him */
    edict_t p;
    int i, k, s, held = 0, n = 0;
    float end, high;
    setvbuf(stdout, NULL, _IONBF, 0);
    pr_global_struct = &globals;
    sv.edicts = &world;
    world.v.solid = SOLID_BSP;
    sv_gravity.value = 800;
    sv_maxvelocity.value = 2000;

    /* 1. Through: whatever the height over the floor he comes with, from a full contact margin to none */
    floors();
    for (i = 0; i < (int)(sizeof margins/sizeof *margins); i++)
        for (k = 0; k < (int)(sizeof frames/sizeof *frames); k++)
            for (s = 0; s < 2; s++) {
                host_frametime = frames[k];
                player(&p, margins[i]);
                end = walked(&p, speeds[s], 4, &high);
                n++;
                if (end < GOAL) {
                    held++;
                    printf("HELD: margin %.4f, frame %.4f s, speed %.1f: at y %.2f\n", margins[i], frames[k], speeds[s], -end);
                }
                assert(high < .1f && !airborne);  /* never lifted off the floor to be seen */
            }
    printf("onto the gentle floor: %d of %d walks held\n", held, n);

    /* 2. The same for an actor's steps (the ambient's 0.1 s think): no step refused by the floor */
    {
        int refused = 0;
        host_frametime = 1/30.0;
        for (i = 0; i < (int)(sizeof margins/sizeof *margins); i++) {
            vec3_t move;
            player(&p, margins[i]);
            p.v.movetype = MOVETYPE_STEP;
            for (k = 0; k < 40 && p.v.origin[0] < GOAL; k++) {
                move[0] = 3; move[1] = move[2] = 0;
                if (!AW_ActorStep(&p, move, host_frametime)) refused++;
            }
            if (p.v.origin[0] < GOAL) { held++; printf("HELD: an actor, margin %.4f: at y %.2f\n", margins[i], -p.v.origin[0]); }
        }
        printf("an actor's steps: %d refused\n", refused);
    }

    /* 3. What stops him still stops him, and lifts him no higher: a wall on the gentle floor, and a face of 58 degrees,
     * too steep to stand on. Both at the height a contact margin keeps (no walk on this floor is held from there) and at
     * the least one. He crawls up such a face a little by the Quake rules (tests/aga_step_rules_test.c): no more here */
    for (i = 0; i < 2; i++)
        for (k = 0; k < (int)(sizeof frames/sizeof *frames); k++) {
            float wall[8] = { -1390, 3375, -1300, 3375, -1300, 3520, -1390, 3520 };
            float face[6] = { -1390, 3440, -1340, 3440, -1340, 3520 };
            float wall_end, wall_high;
            host_frametime = frames[k];
            floors(); solid(4, wall);
            player(&p, i ? .001f : EPS);
            wall_end = walked(&p, 42.7f, 4, &wall_high);
            floors(); solid(3, face);
            player(&p, i ? .001f : EPS);
            end = walked(&p, 42.7f, 4, &high);
            printf("margin %.4f, frame %.4f s: a wall, at y %.2f and %.2f over the floor; a steep face, at y %.2f and %.2f over it\n",
                   i ? .001f : EPS, frames[k], -wall_end, wall_high, -end, high);
            assert(wall_end <= -1390 - 7.12f && wall_end > -1390 - 7.12f - .1f && wall_high < .2f);
            assert(end < -1390 + 7.12f);
        }

    /* 4. Another floor is a second plane, however alike the two are: over the seam with the last of the margin left and a
     * little speed down, both floors are met at once, and the move goes on up the second (.92 units the least, at 30
     * degrees: what two planes leave). From a tenth of a degree to 30 */
    {
        static const float rises[] = { RISE, .00873f, .01746f, .03492f, .08749f, .13165f, .14054f, .26795f, .57735f };
        float up, x;
        for (i = 0; i < (int)(sizeof rises/sizeof *rises); i++) {
            rise = rises[i]; floors();
            for (k = 0; k < 2; k++) {
                player(&p, .01f);
                x = one_move(&p, SEAM - 7.12f + .01f, .01f, 42.7f, k ? 0 : -10.0f, &up);
                if (x < .9f) { held++; printf("HELD: over the seam, rise %.5f, %s: %.3f units\n", rise, k ? "level" : "down", x); }
            }
            host_frametime = 1/30.0;
            player(&p, .01f);
            end = walked(&p, 42.7f, 4, &high);
            if (end < GOAL) { held++; printf("HELD: a walk, rise %.5f: at y %.2f\n", rise, -end); }
        }
        printf("over the seam: the last rise %.5f, %.3f units in one move\n", rise, x);
        rise = RISE; floors();
    }

    /* 5. The lift is the walker's alone: who flies, falls or jumps, and who meets a body, moves as he did before it */
    {
        static const struct { const char *who; float movetype, flags, solid; int lifted; } rows[] = {
            { "a walker on the ground", MOVETYPE_WALK, FL_ONGROUND, SOLID_BSP, 1 },
            { "a walker in the air", MOVETYPE_WALK, 0, SOLID_BSP, 0 },
            { "a flying client", MOVETYPE_FLY, FL_ONGROUND, SOLID_BSP, 0 },
            { "a falling actor", MOVETYPE_STEP, 0, SOLID_BSP, 0 },
            { "an actor's own fall from the ground", MOVETYPE_STEP, FL_ONGROUND, SOLID_BSP, 0 },
            { "a walker against a body", MOVETYPE_WALK, FL_ONGROUND, SOLID_SLIDEBOX, 0 } };
        int wrong = 0;
        float up, x;
        for (i = 0; i < (int)(sizeof rows/sizeof *rows); i++) {
            player(&p, .0005f);
            p.v.movetype = rows[i].movetype; p.v.flags = rows[i].flags; world.v.solid = rows[i].solid;
            x = one_move(&p, -1395, .0005f, 42.7f, 0, &up);
            if ((up > .5f) != rows[i].lifted || (x > 1) != rows[i].lifted) {
                wrong++;
                printf("WRONG: %s: %.3f units, up speed %.3f\n", rows[i].who, x, up);
            }
        }
        world.v.solid = SOLID_BSP;
        printf("the lift: %d of %d wrong\n", wrong, (int)(sizeof rows/sizeof *rows));
        held += wrong;
    }
    if (held) { printf("gentle floor: %d HELD\n", held); return 1; }
    puts("gentle floor: every walk went through");
    return 0;
}
