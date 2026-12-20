/* SPDX-License-Identifier: GPL-2.0-or-later
 * Water Walking (WATER-WALKING-NOT-ON-SURFACE-68): the engine's own walk (aw_walk.c AW_WalkPlayer, sv_phys.c
 * SV_CheckWater / SV_WalkMove / SV_FlyMove) over a synthetic sea. With a Water Walking magnitude over 0 the water's
 * surface holds the player as ground holds him: he lands on it from a fall, stands, walks and jumps on it, steps off a
 * quay onto it, and is lifted onto it from under the water when the way up is clear (OpenMW 0.51 mwphysics/
 * physicssystem.cpp 656-665, actor.cpp 147-155 and 325-335, mtphysics.cpp 177-182). Without it (no hook, magnitude 0,
 * the effect gone) he swims as before. A roof over him or a slab beside him keeps him swimming; lava never counts.
 * ACTOR-WATER-WALKING-NOT-APPLIED-75 (v0.0.75): every actor's step (AW_ActorStep) keeps the same rule with its own
 * magnitude (an ability counts): off a shore or a quay onto the surface, on over the open sea, a stair up onto the land
 * again, lifted from under the water at a step's start; without the effect it wades on the bottom as before; never off a
 * cliff. The world is axis-aligned solids extruded along y; the water is every point below
 * the surface height W (not 0, so no assumed sea level), as hull 0 answers it (a point on the plane is open air). */
#include "quakedef.h"
#include "aw_links.h"
#include <assert.h>
#include <stdarg.h>

server_t sv;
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
void PR_ExecuteProgram(func_t f) { (void)f; }
eval_t *GetEdictFieldValue(edict_t *e, char *field) { (void)e; (void)field; return NULL; }
edict_t *SV_TestEntityPosition(edict_t *e) { (void)e; return NULL; }
extern qboolean AW_ActorStep(edict_t *p, vec3_t move, double dt);

#define W 3.3f                         /* the water's surface (map units) */
#define FOOT 16.625f
#define EPS 0.03125f
#define MAXSOLIDS 8
typedef struct { float x0, z0, x1, z1; } solid_t;
static solid_t solids[MAXSOLIDS];
static int nsolids, water_on = 1;
static float lava_x0 = 1e9f, lava_x1 = 1e9f;
static unsigned long contents_calls;

static void quad(float x0, float z0, float x1, float z1)
{
    solid_t *s = &solids[nsolids++];
    s->x0 = x0; s->z0 = z0; s->x1 = x1; s->z1 = z1;
}
int SV_PointContents(vec3_t p)
{
    int i;
    contents_calls++;
    for (i = 0; i < nsolids; i++)
        if (p[0] > solids[i].x0 && p[0] < solids[i].x1 && p[2] > solids[i].z0 && p[2] < solids[i].z1) return CONTENTS_SOLID;
    if (p[2] < W && p[0] >= lava_x0 && p[0] < lava_x1) return CONTENTS_LAVA;
    return water_on && p[2] < W ? CONTENTS_WATER : CONTENTS_EMPTY;
}
/* The box sweep against one axis-aligned solid in x/z (the solid grown by the box), a point on a face outside it. */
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

/* The player's Water Walking magnitude as aw_move.c's hook gives it, and how often the walk asked it. */
static float magnitude;
static unsigned long asked;
static float hook(edict_t *p) { (void)p; asked++; return magnitude; }

static edict_t p;
static void player(float x, float feet)
{
    memset(&p, 0, sizeof p);
    p.v.movetype = MOVETYPE_WALK;
    p.v.mins[0] = -7.32f; p.v.mins[1] = -7.12f; p.v.mins[2] = -FOOT;
    p.v.maxs[0] = 7.32f;  p.v.maxs[1] = 7.12f;  p.v.maxs[2] = FOOT;
    p.v.view_ofs[2] = 14;
    p.v.origin[0] = x; p.v.origin[2] = feet + FOOT;
}
static float feet(void) { return p.v.origin[2] - FOOT; }
static int on_surface(void)
{
    return feet() >= W - .001f && feet() <= W + EPS + .001f && ((int)p.v.flags & FL_ONGROUND) && p.v.waterlevel == 0 &&
           p.v.velocity[2] == 0;
}
static void frames(int n, float vx) { int i; for (i = 0; i < n; i++) { p.v.velocity[0] = vx; AW_WalkPlayer(&p); } }

/* ---- ACTOR-WATER-WALKING-NOT-APPLIED-75: the actors' steps (AW_ActorStep) ---- */
static edict_t a;
static float actor_magnitude;   /* the actor's own; the hook answers per edict, as aw_move.c's (the combat layer's) */
static float each(edict_t *e) { asked++; return e == &a ? actor_magnitude : magnitude; }
/* (this world's trace takes every box as centred on its origin, so the actor's box is the player's shape; the rule reads
 * the feet as origin + mins z, whatever the box) */
static void actor(float x, float feet_z)
{
    memset(&a, 0, sizeof a);
    a.v.movetype = MOVETYPE_STEP;
    a.v.mins[0] = -7.32f; a.v.mins[1] = -7.12f; a.v.mins[2] = -FOOT;
    a.v.maxs[0] = 7.32f;  a.v.maxs[1] = 7.12f;  a.v.maxs[2] = FOOT;
    a.v.origin[0] = x; a.v.origin[2] = feet_z + FOOT;
    a.v.flags = FL_ONGROUND;
}
static float afeet(void) { return a.v.origin[2] - FOOT; }
static int actor_on_surface(void)
{
    return afeet() >= W - .001f && afeet() <= W + EPS + .001f && ((int)a.v.flags & FL_ONGROUND) && a.v.waterlevel == 0;
}
static int step(float dx) { vec3_t move; move[0] = dx; move[1] = move[2] = 0; return AW_ActorStep(&a, move, host_frametime); }
static void shore(float height)                   /* land up to x 0, its top HEIGHT over the water; the sea bed beyond */
{
    nsolids = 1;
    quad(-400, W - 400, 0, W + height);
}
static void actor_section(void)
{
    unsigned long before, lifts, steps, calls;
    int i, held;
    aw_walk_water_walking = each; magnitude = 0;   /* the player has none: the actor's own magnitude is the one read */

    /* A shelving shore: land 4 over the water to x 0, then a beach 2, 8 and 14 under the surface, then the open sea
     * (its bed 300 down). Without the effect the actor wades down the beach on the bottom and is refused where the
     * bottom drops away, as before. */
    shore(4);
    quad(0, W - 400, 40, W - 2); quad(40, W - 400, 80, W - 8); quad(80, W - 400, 120, W - 14);
    actor_magnitude = 0;
    actor(-20, W + 4);
    for (i = 0, held = 0; i < 60; i++) held += step(4);
    assert(held < 60 && a.v.origin[0] > 120 && a.v.origin[0] < 132 && fabs(afeet() - (W - 14)) < .1f);

    /* Her ability (Sinnammu Mirpal's "water walking (unique)", magnitude 1): off the shore onto the surface, on over
     * the beach and the open sea at the surface, every step held, the magnitude asked at most once a step. */
    actor_magnitude = 1;
    actor(-20, W + 4);
    AW_WaterWalkCounts(&lifts, NULL);
    before = asked;
    for (i = 0, steps = 0; i < 80; i++) {
        assert(step(4));
        if (a.v.origin[0] > 8) { assert(actor_on_surface()); steps++; }
    }
    assert(fabs(a.v.origin[0] - 300) < .01f && actor_on_surface() && steps >= 70);
    calls = asked - before;
    assert(calls <= 80);
    AW_WaterWalkCounts(&before, NULL); assert(before == lifts);   /* the player's own counts untouched */
    printf("an actor walked 320 units off the shore and over the sea at the surface in 80 steps, %lu asks of the "
           "magnitude\n", calls);

    /* And back: on the surface to the shore, a stair's step up onto the land, on over it. */
    for (i = 0, held = 0; i < 34; i++) held += step(-10);
    assert(held == 34 && fabs(a.v.origin[0] + 40) < .01f && fabs(afeet() - (W + 4)) < .1f);

    /* Under the water when the step comes (the effect landed on a swimmer, or it walked the bottom): magnitude 0 = it
     * swims and the step finds no ground: refused, put back; with the effect it is lifted onto the surface at the step's
     * start (OpenMW's InitPosition) and the step holds there. */
    nsolids = 1;
    actor_magnitude = 0;
    actor(200, W - 60);
    assert(!step(4) && fabs(a.v.origin[0] - 200) < .01f && fabs(afeet() - (W - 60)) < .01f);
    actor_magnitude = 1;
    assert(step(4) && actor_on_surface() && fabs(a.v.origin[0] - 204) < .01f);

    /* A roof under the surface over it: no way up (canMoveToWaterSurface), nothing to stand on: refused, put back. */
    quad(170, W - 40, 230, W - 30);
    actor(200, W - 120);
    assert(!step(4) && fabs(afeet() - (W - 120)) < .01f && fabs(a.v.origin[0] - 200) < .01f);
    nsolids = 1;

    /* A quay 4 over the water: off its edge onto the surface; a cliff 30 over it: never off it (a ledge higher than a
     * stair, as every step). */
    shore(4);
    actor(-20, W + 4);
    for (i = 0; i < 10; i++) assert(step(4));
    assert(a.v.origin[0] > 15 && actor_on_surface());
    shore(30);
    actor(-20, W + 30);
    for (i = 0, held = 0; i < 10; i++) held += step(4);
    assert(held < 10 && a.v.origin[0] < 12 && fabs(afeet() - (W + 30)) < .1f);

    /* Slice 1b, a path search's cell (aw_walk.c AW_WalkWaterCell; the follow's and the fight's floods, aw_companion.c
     * standing and aw_combat.c cell): over the open sea the surface is a floor for the actor with the effect at a cell
     * whose height is within the step (9) of standing on it; not for one without it; not out of the step's reach; not
     * where its box does not fit standing on it (a deck just over the water); a dry cell costs one point test, no ask. */
    {
        float z = 0;
        nsolids = 1;
        actor(200, W);
        actor_magnitude = 1;
        assert(AW_WalkWaterCell(&a, 200, 0, W + FOOT, 9, &z) && fabs(z - (W + FOOT)) < EPS + .001f);
        assert(AW_WalkWaterCell(&a, 200, 0, W + FOOT + 8, 9, &z) && AW_WalkWaterCell(&a, 200, 0, W + FOOT - 8, 9, &z));
        assert(!AW_WalkWaterCell(&a, 200, 0, W + FOOT + 20, 9, &z) && !AW_WalkWaterCell(&a, 200, 0, W + FOOT - 20, 9, &z));
        actor_magnitude = 0;
        assert(!AW_WalkWaterCell(&a, 200, 0, W + FOOT, 9, &z));
        actor_magnitude = 1;
        quad(170, W + 2, 230, W + 10);                   /* a deck 2 over the water: the box does not fit under it */
        assert(!AW_WalkWaterCell(&a, 200, 0, W + FOOT, 9, &z) && AW_WalkWaterCell(&a, 300, 0, W + FOOT, 9, &z));
        nsolids = 1;
        quad(-400, W - 400, 0, W + 4);                   /* dry land */
        before = asked; calls = contents_calls;
        assert(!AW_WalkWaterCell(&a, -100, 0, W + 4 + FOOT, 9, &z));
        assert(contents_calls - calls == 1 && asked == before);
        nsolids = 1;
    }

    /* The cost on dry land: three point tests a step (two at its start, one at its end), no box trace, no ask. */
    nsolids = 1;
    quad(-400, W - 400, 400, W + 4);
    actor(-100, W + 4);
    aw_walk_water_walking = NULL;
    calls = contents_calls; assert(step(4)); calls = contents_calls - calls;
    aw_walk_water_walking = each;
    before = asked; steps = contents_calls; assert(step(4)); steps = contents_calls - steps;
    assert(asked == before && steps <= calls + 3);
    printf("an actor's step on dry land: %lu point tests (%lu without the rule)\n", steps, calls);

    nsolids = 1;
    aw_walk_water_walking = hook;
}

int main(void)
{
    unsigned long lifts, refused, before;
    int i, swam;
    pr_global_struct = &globals;
    sv.edicts = &world;
    world.v.solid = SOLID_BSP;
    sv_gravity.value = 800;
    sv_maxvelocity.value = 2000;
    nsolids = 0;
    quad(-4000, W - 400, 4000, W - 300);                /* the sea bed, 300 below the surface */

    /* Before (no hook, a build without it): a fall from 40 over the water goes in and swims. */
    aw_walk_water_walking = NULL;
    player(0, W + 40);
    for (i = 0, swam = 0; i < 20; i++) { AW_WalkPlayer(&p); if (p.v.waterlevel >= 2) swam = 1; }
    assert(swam && feet() < W - FOOT && feet() > W - 300);

    /* Magnitude 0: the same. */
    aw_walk_water_walking = hook; magnitude = 0;
    player(0, W + 40);
    for (i = 0, swam = 0; i < 20; i++) { AW_WalkPlayer(&p); if (p.v.waterlevel >= 2) swam = 1; }
    assert(swam && feet() < W - FOOT && feet() > W - 300);

    /* Water Walking: the fall from 40 lands on the surface and stands there, frame after frame. */
    magnitude = 10;
    player(0, W + 40);
    frames(30, 0);
    assert(on_surface());
    for (i = 0; i < 200; i++) { AW_WalkPlayer(&p); assert(on_surface()); }
    /* the cost of standing on it: about ten point tests and one box sweep a frame */
    before = contents_calls; AW_WalkPlayer(&p);
    assert(contents_calls - before <= 12 && on_surface());
    printf("standing on the water: %lu point tests a frame\n", contents_calls - before);

    /* Walks and runs on it. */
    frames(50, 40);
    assert(fabs(p.v.origin[0] - 100) < .01f && on_surface());
    frames(20, 100);
    assert(fabs(p.v.origin[0] - 200) < .01f && on_surface());

    /* Jumps from it and lands on it again; the magnitude is not asked while the feet are out of the water. */
    p.v.velocity[0] = 0; p.v.velocity[2] = 150;
    before = asked; AW_WalkPlayer(&p);
    assert(feet() > W + 5 && !((int)p.v.flags & FL_ONGROUND));
    AW_WalkPlayer(&p); assert(asked == before);
    frames(40, 0);
    assert(on_surface());

    /* Under the water when the effect comes: lifted onto the surface in one frame (OpenMW's step start). */
    magnitude = 0;
    player(0, W - 120);
    frames(3, 0);
    assert(p.v.waterlevel == 3 && feet() < W - 100);
    AW_WaterWalkCounts(&lifts, &refused);
    magnitude = 10; AW_WalkPlayer(&p);
    assert(on_surface());
    AW_WaterWalkCounts(&before, NULL); assert(before > lifts);

    /* The effect ends on the water: he drops in and swims as before. */
    magnitude = 0;
    for (i = 0, swam = 0; i < 40; i++) { AW_WalkPlayer(&p); if (p.v.waterlevel >= 2) swam = 1; }
    assert(swam && feet() < W - FOOT);

    /* A roof under the surface over him (a ledge, a sunken deck): no way up, he swims on. */
    magnitude = 10;
    quad(-30, W - 40, 30, W - 30);
    player(0, W - 120);
    AW_WaterWalkCounts(NULL, &refused);
    frames(5, 0);
    AW_WaterWalkCounts(NULL, &before);
    assert(before > refused && feet() < W - 100 && p.v.waterlevel == 3);
    /* A slab beside the column, over the box: the sweep up meets it (canMoveToWaterSurface), he swims on. */
    nsolids = 1;
    quad(4, W - 40, 40, W - 30);
    player(0, W - 120);
    AW_WaterWalkCounts(NULL, &refused);
    frames(5, 0);
    AW_WaterWalkCounts(NULL, &before);
    assert(before > refused && feet() < W - 100);
    nsolids = 1;

    /* A quay 4 over the water: he walks off its edge and on over the water. */
    quad(-400, W - 400, 0, W + 4);
    player(-40, W + 4 + EPS);
    p.v.flags = FL_ONGROUND;
    frames(60, 40);
    assert(p.v.origin[0] > 60 && on_surface());
    nsolids = 1;

    /* Lava is walked on already (docs/LAVA.md): never lifted by Water Walking. */
    lava_x0 = -100; lava_x1 = 100;
    player(0, W - 60);
    AW_WalkPlayer(&p);
    assert(feet() < W - 50);
    lava_x0 = lava_x1 = 1e9f;

    /* ACTOR-WATER-WALKING-NOT-APPLIED-75: every actor's step (AW_ActorStep) keeps the same rule (OpenMW 0.53
     * physicssystem.cpp 643-665 for every active mobile actor; actor.cpp 147-155; mtphysics.cpp 177-182; 325-334).
     * Until v0.0.75 the step never asked the effect, so the surface held the player alone. */
    actor_section();

    /* WATER-WALKING-DEEP-CAST-NOT-REFUSED-68: may a Water Walking cast land (aw_walk.c AW_WaterWalkCastable; OpenMW
     * 0.53 worldimp.cpp 2153-2171)? The body is 2 x FOOT = 33.25 high, so the depth limit is (fSwimHeightScale 0.9 + 1)
     * x 33.25 = 63.2 of water over the feet; deeper, or with no room up to the surface, the cast is refused. */
    nsolids = 1;                                         /* the sea bed alone */
    before = contents_calls;
    player(0, W + 10);       assert(AW_WaterWalkCastable(&p));       /* dry feet: lands */
    player(0, W - 2*FOOT);   assert(AW_WaterWalkCastable(&p));       /* one height under, way up clear */
    player(0, W - 60);       assert(AW_WaterWalkCastable(&p));       /* 1.8 heights under: still within */
    player(0, W - 70);       assert(!AW_WaterWalkCastable(&p));      /* 2.1 heights under: too deep */
    player(0, W - 250);      assert(!AW_WaterWalkCastable(&p));      /* far down */
    assert(contents_calls - before < 200);               /* a handful of point tests per cast, never a scan */
    quad(-30, W - 20, 30, W - 10);                        /* a roof under the surface over him */
    player(0, W - 60);       assert(!AW_WaterWalkCastable(&p));
    nsolids = 1;
    quad(4, W - 20, 40, W - 10);                          /* a slab over part of his box: the sweep up meets it */
    player(0, W - 60);       assert(!AW_WaterWalkCastable(&p));
    nsolids = 1;
    lava_x0 = -100; lava_x1 = 100;                        /* lava is never water: nothing to refuse */
    player(0, W - 70);       assert(AW_WaterWalkCastable(&p));
    lava_x0 = lava_x1 = 1e9f;
    assert(AW_WaterWalkCastable(NULL));
    puts("water walking cast: lands with dry feet and within 1.9 heights under the water, refused deeper, under a roof "
         "and with no room up");
    puts("water walking: lands on the surface, stands, walks, runs and jumps on it, steps off a quay onto it, is lifted "
         "from under it, swims again when the effect ends; a roof or a slab keeps him swimming; lava never; every actor "
         "with the effect walks on it the same way, one without it wades as before");
    return 0;
}
