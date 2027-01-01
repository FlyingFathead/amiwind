/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_corpse_rest.c: a dead body rests on the ground where its death's fall takes it (CORPSE-SINKS-INTO-GROUND-70; the
 * rule, its sources and its walk: aw_corpse_rest.h, aw_corpse_rest_rules.c). Here the engine's side: the drawn death
 * pose's root for every kind of actor model, the world's sweeps, and the numbers `aw_placed body` prints.
 *
 * Where the death's root is drawn: a skeletal model (its animation table) at the frame this send's pick shows
 * (aw_animkit.c: the actor's death1..5, deathknockdown, a creature's own death), else at the fight's own death frame on
 * its table; the root is the table's accumulation root (AW_CorpseRestRoot), in the skeleton's units turned into map
 * units by the model's own scale (the race's weight, and the map scale: its scale over its pose step, aw_skel.h) and
 * the actor's instance scale (its reference's times its creature record's own). A baked model (its frames carry the death's root motion too, docs/ANIMATION.md) by the
 * middle of its drawn frame's box against the death's first frame. Then turned by the actor's yaw.
 *
 * The lie along the ground (CORPSE-SINKS-INTO-GROUND-70 seen again in v0.0.76-dev1, aw_corpse_rest.h): the drawn pose's
 * footprint (a skeletal model's posed bones, a baked one's frame box) gives AW_CorpseRestLie its ground points; the body
 * is turned onto the plane by its pitch and roll (whole steps of the network's angles), as far as its death has played
 * (aw_combat.c AW_CombatBodyTilt: the standing body upright, the lying one along the plane), and its origin set so its
 * floor plane passes through the plane's height under the drawn root. Held items follow the turned body (aw_items.c).
 *
 * Cost (the budget sheet of the job's hand-back): nothing resident (a 3 KB static pose buffer); per dead fighter, only
 * while its death plays and only when its drawn frame changes (about 14 times a death): two bones' poses of its table
 * (the root and the footprint), at most 3 x 4 + 2 box sweeps (a travel of up to 32 units in 8-unit strides) and 10
 * point traces (the lie's ground points); a model not in the cache is never loaded for it (it waits for the next
 * frame). `aw_placed body` (debug, on demand) poses the body's vertices once and traces the ground under each 4-unit
 * cell of them. */
#include "quakedef.h"
#include "aw_skel.h"
#include "aw_posegrid.h"
#include "aw_corpse_rest.h"
#include "aw_activate.h"
#include "aw_tryalloc.h"

/* aw_animkit.c (declared here, not in a header a build stage keys): the death pose this send's pick showed for E */
int AW_AnimKitDeathPose(edict_t *e, const void **table, int *first, int *frame);
/* aw_combat.c: the hook this module sets, and a dead fighter's rest record for the report */
extern int (*aw_combat_body_rest)(edict_t *e, const float base[3], int first, float out[3]);
int AW_CombatBodyRestRecord(edict_t *e, float base[3], int *first, int *kind, int *on);
/* aw_combat.c: how far E's body is laid along the ground (its death's played share 0..1), -1 with `dbg combat bodytilt
 * off` or when E is no dead fighter */
float AW_CombatBodyTilt(edict_t *e);
/* aw_corpse.c: `aw_placed body`'s line for the body it found */
extern void (*aw_corpse_rest_report)(edict_t *e);
/* ACTOR-KNOCKOUT-DRAWN-AWAY-71: aw_animkit.c, the knockdown or knockout pose this send's pick showed for E; aw_combat.c,
 * the knock hook this module sets */
int AW_AnimKitKnockPose(edict_t *e, const void **table, int *first, int *frame);
extern int (*aw_combat_knock_rest)(edict_t *e, const float base[3], int first, int force, int *frame_seen, float seen[2],
                                   float out[3], float stand[3]);

/* aw_actor_clip.c: a creature record's own scale, which the original multiplies into the reference's for the drawn body
 * (CREATURE-SCALE-NOT-HELD-66; declared where it is called, not in aw_actor_clip.h, which the CHIM world stages key) */
float AW_ActorRecordScale(const edict_t *e);

/* the scale E's model is drawn at (sv_main.c SV_AliasScale): its reference's times its creature record's own */
static float instance_scale(edict_t *e)
{
    eval_t *v = GetEdictFieldValue(e, "aw_scale");
    float s = (v && v->_float > 0 ? v->_float : 1.0f) * AW_ActorRecordScale(e);
    return s > 0.01f && s < 64.0f ? s : 1.0f;
}

/* the drawn death root of E, x y from its origin in the model's own axes (map units); 0 when its model is not in the
 * cache now or it has no frames to read. FIRST: the fight's death group's first frame (its layout's). LO HI (may be
 * NULL): the drawn pose's footprint in the same axes (a skeletal model's posed bones, a baked one's frame box). */
static int death_root(edict_t *e, int first, float model[2], int *drawn_frame, float lo[2], float hi[2])
{
    int mi = (int)e->v.modelindex, f0 = first, f = (int)e->v.frame, k;
    model_t *m;
    aliashdr_t *h;
    mdl_t *md;
    float s;
    if (mi <= 0 || mi >= MAX_MODELS || !(m = sv.models[mi]) || m->type != mod_alias ||
        !(h = (aliashdr_t *)Cache_Check(&m->cache)))
        return 0;
    md = (mdl_t *)((byte *)h + h->model);
    s = instance_scale(e);
    if (h->aw_skel)
    {
        const void *picked = NULL;
        const aw_skel_table_t *t;
        aw_skel_block_t block;
        float at[2];
        if (!AW_AnimKitDeathPose(e, &picked, &f0, &f))
            picked = h->aw_skel_table;      /* no pick this send: the fight's own death frames, on its table */
        t = (const aw_skel_table_t *)picked;
        if (!t || f < 0 || f >= t->frames ||
            !AW_SkelBlockHead((byte *)h + h->aw_skel, AW_SKEL_BLOCK_HEAD + (long)md->numverts * AW_SKEL_VERT_BYTES,
                              md->numverts, &block) || !(block.pose_step[0] > 0) || !(block.pose_step[1] > 0) ||
            !AW_CorpseRestRootAt(t, (float)f, at))
            return 0;
        for (k = 0; k < 2; k++)
            model[k] = at[k] * md->scale[k] / block.pose_step[k] * s;
        if (lo && !AW_CorpseRestExtent(t, (float)f, lo, hi))
            lo[0] = lo[1] = hi[0] = hi[1] = 0;
        if (lo)
            for (k = 0; k < 2; k++)
            {
                lo[k] = lo[k] * md->scale[k] / block.pose_step[k] * s;
                hi[k] = hi[k] * md->scale[k] / block.pose_step[k] * s;
            }
    }
    else
    {
        const byte *blo, *bhi, *lo0, *hi0;
        if (f < 0 || f >= md->numframes || f0 < 0 || f0 >= md->numframes)
            return 0;
        blo = h->frames[f].bboxmin.v;
        bhi = h->frames[f].bboxmax.v;
        lo0 = h->frames[f0].bboxmin.v;
        hi0 = h->frames[f0].bboxmax.v;
        for (k = 0; k < 2; k++)
            model[k] = ((float)(blo[k] + bhi[k]) - (float)(lo0[k] + hi0[k])) * .5f * md->scale[k] * s;
        if (lo)
            for (k = 0; k < 2; k++)
            {
                lo[k] = (blo[k] * md->scale[k] + md->scale_origin[k]) * s;
                hi[k] = (bhi[k] * md->scale[k] + md->scale_origin[k]) * s;
            }
    }
    if (drawn_frame)
        *drawn_frame = f;
    return 1;
}

/* the box E rests in: its own, or the person's hull while it has none (a body laid down before world.qc's floor think
 * gave it one) */
static void rest_box(edict_t *e, float mins[3], float maxs[3])
{
    int k;
    if (e->v.maxs[0] - e->v.mins[0] >= 1 && e->v.maxs[2] - e->v.mins[2] >= 1)
    {
        for (k = 0; k < 3; k++)
            mins[k] = e->v.mins[k], maxs[k] = e->v.maxs[k];
        return;
    }
    mins[0] = -AW_PERSON_HALF_X; maxs[0] = AW_PERSON_HALF_X;
    mins[1] = -AW_PERSON_HALF_Y; maxs[1] = AW_PERSON_HALF_Y;
    mins[2] = 0; maxs[2] = AW_PERSON_TOP;
}

static unsigned long sweeps;
static int sweep(void *ctx, const float start[3], const float mins[3], const float maxs[3], const float end[3],
                 float *fraction, float endpos[3], float normal[3])
{
    trace_t t = SV_Move((float *)start, (float *)mins, (float *)maxs, (float *)end, MOVE_NOMONSTERS, (edict_t *)ctx);
    sweeps++;
    *fraction = t.fraction;
    VectorCopy(t.endpos, endpos);
    VectorCopy(t.plane.normal, normal);
    return t.startsolid || t.allsolid;
}
/* ACTOR-KNOCKOUT-DRAWN-AWAY-71: a knocked actor is alive and solid: its walk meets the other actors too (the player, the
 * other fighters), as the original's movement solver stops a living actor's animation travel at them. A knockout falls
 * forward, toward whoever struck it: without this it would stand up inside its attacker. */
static int sweep_actors(void *ctx, const float start[3], const float mins[3], const float maxs[3], const float end[3],
                        float *fraction, float endpos[3], float normal[3])
{
    trace_t t = SV_Move((float *)start, (float *)mins, (float *)maxs, (float *)end, MOVE_NORMAL, (edict_t *)ctx);
    sweeps++;
    *fraction = t.fraction;
    VectorCopy(t.endpos, endpos);
    VectorCopy(t.plane.normal, normal);
    return t.startsolid || t.allsolid;
}
static int liquid(void *ctx, const float point[3])
{
    int c = SV_PointContents((float *)point);
    (void)ctx;
    return c == CONTENTS_WATER || c == CONTENTS_SLIME || c == CONTENTS_LAVA;
}

/* the model's x y turned by E's yaw into the world's (the engine's own sine and cosine) */
static void turn(edict_t *e, const float model[2], float travel[2])
{
    float yaw = e->v.angles[1] * (float)(M_PI / 180.0);
    AW_CorpseRestTurn(Q_CosRad(yaw), Q_SinRad(yaw), model, travel);
}

/* E's up axis as r_alias.c draws it with ANGLES (the pitch negated before AngleVectors) */
static void drawn_axes(const float angles[3], vec3_t forward, vec3_t right, vec3_t up)
{
    vec3_t a;
    a[0] = -angles[0];
    a[1] = angles[1];
    a[2] = angles[2];
    AngleVectors(a, forward, right, up);
}

/* CORPSE-SINKS-INTO-GROUND-70 seen again in v0.0.76-dev1: E's body, its origin OUT from a walk of KIND, laid along the
 * ground's plane under its footprint LO HI as far as its death has played (aw_corpse_rest.h). Its pitch and roll are
 * set (0 0 on level ground, in water, stuck), OUT's height moved to the plane; nothing with dbg combat bodytilt off.
 * *LIE (may be NULL): the kind (an AW_LIE_*, -1 not asked). */
static void lay(edict_t *e, const aw_rest_world_t *w, int kind, const float travel[2], const float lo[2],
                const float hi[2], const float mins[3], const float maxs[3], float out[3], int *lie)
{
    float t = AW_CombatBodyTilt(e), yaw, c, s, a, b, pitch, roll, drawn[3], ground;
    vec3_t forward, right, up;
    aw_rest_lie_t plane;
    int k;
    if (lie)
        *lie = -1;
    if (t < 0)
        return;                     /* off: drawn level, as before v0.0.76 */
    e->v.angles[0] = e->v.angles[2] = 0;
    if (kind != AW_REST_RESTED && kind != AW_REST_SHORT && kind != AW_REST_STILL)
        return;                     /* stuck, no ground, in water: as the walk left it */
    yaw = e->v.angles[1] * (float)(M_PI / 180.0);
    c = Q_CosRad(yaw);
    s = Q_SinRad(yaw);
    k = AW_CorpseRestLie(w, out, travel, c, s, lo, hi, mins, maxs, &plane);
    if (lie)
        *lie = k;
    if (k != AW_LIE_ALONG)
        return;
    /* the plane's rise along the body's forward (its pitch) and its left (its roll), as far as the death has played */
    a = t * (plane.slope[0] * c + plane.slope[1] * s);
    b = t * (plane.slope[1] * c - plane.slope[0] * s);
    pitch = AW_CorpseRestWireAngle((float)(Q_atan2(a, 1) * (180.0 / M_PI)), &drawn[0]);
    roll = AW_CorpseRestWireAngle((float)(Q_atan2(b, sqrt(1 + a * a)) * (180.0 / M_PI)), &drawn[2]);
    drawn[1] = e->v.angles[1];
    drawn_axes(drawn, forward, right, up);
    ground = plane.walk_ground + t * (plane.ground - plane.walk_ground);
    out[2] = AW_CorpseRestLieHeight(up, travel, ground, mins);
    e->v.angles[0] = pitch;
    e->v.angles[2] = roll;
}

/* aw_combat.c's hook: E's origin OUT for its drawn death, from BASE where it fell; an AW_REST_* kind, -1 not now */
static int body_rest(edict_t *e, const float base[3], int first, float out[3])
{
    float model[2], travel[2], mins[3], maxs[3], lo[2], hi[2];
    aw_rest_world_t w;
    int kind;
    if (!e || e->free || !death_root(e, first, model, NULL, lo, hi))
        return -1;
    turn(e, model, travel);
    rest_box(e, mins, maxs);
    w.sweep = sweep;
    w.liquid = liquid;
    w.ctx = e;
    kind = AW_CorpseRestWalk(&w, base, mins, maxs, travel, out, NULL);
    lay(e, &w, kind, travel, lo, hi, mins, maxs, out, NULL);
    return kind;
}

/* ACTOR-KNOCKOUT-DRAWN-AWAY-71: the knock pose E is drawn in: its model's header, its table (NULL: a baked model), the
 * group's start frame F0 and the frame F shown (the pick's, else the fight's own knock frames from FIRST on its model);
 * 0 when its model is not in the cache now or the frames are not its */
static int knock_pose(edict_t *e, int first, aliashdr_t **hp, const aw_skel_table_t **tp, int *f0, int *f)
{
    int mi = (int)e->v.modelindex;
    model_t *m;
    aliashdr_t *h;
    const void *picked = NULL;
    *f0 = first;
    *f = (int)e->v.frame;
    *tp = NULL;
    if (mi <= 0 || mi >= MAX_MODELS || !(m = sv.models[mi]) || m->type != mod_alias ||
        !(h = (aliashdr_t *)Cache_Check(&m->cache)))
        return 0;
    *hp = h;
    if (h->aw_skel)
    {
        if (!AW_AnimKitKnockPose(e, &picked, f0, f))
            picked = h->aw_skel_table;      /* no pick this send: the fight's own knock frames, on its table */
        *tp = (const aw_skel_table_t *)picked;
        return *tp && *f >= 0 && *f < (*tp)->frames && *f0 >= 0 && *f0 < (*tp)->frames;
    }
    {
        mdl_t *md = (mdl_t *)((byte *)h + h->model);
        return *f >= 0 && *f < md->numframes && *f0 >= 0 && *f0 < md->numframes;
    }
}

/* the drawn root of that pose, x y from where it was at the group's start (F0), in the model's own axes (map units): a
 * skeletal model by its table's accumulation root, a baked one by the middle of its frame's box */
static int knock_root(edict_t *e, aliashdr_t *h, const aw_skel_table_t *t, int f0, int f, float model[2])
{
    mdl_t *md = (mdl_t *)((byte *)h + h->model);
    float s = instance_scale(e);
    int k;
    if (t)
    {
        aw_skel_block_t block;
        float at[2], at0[2];
        if (!AW_SkelBlockHead((byte *)h + h->aw_skel, AW_SKEL_BLOCK_HEAD + (long)md->numverts * AW_SKEL_VERT_BYTES,
                              md->numverts, &block) || !(block.pose_step[0] > 0) || !(block.pose_step[1] > 0) ||
            !AW_CorpseRestRootAt(t, (float)f, at) || !AW_CorpseRestRootAt(t, (float)f0, at0))
            return 0;
        for (k = 0; k < 2; k++)
            model[k] = (at[k] - at0[k]) * md->scale[k] / block.pose_step[k] * s;
        return 1;
    }
    {
        const byte *lo = h->frames[f].bboxmin.v, *hi = h->frames[f].bboxmax.v;
        const byte *lo0 = h->frames[f0].bboxmin.v, *hi0 = h->frames[f0].bboxmax.v;
        for (k = 0; k < 2; k++)
            model[k] = ((float)(lo[k] + hi[k]) - (float)(lo0[k] + hi0[k])) * .5f * md->scale[k] * s;
    }
    return 1;
}

/* aw_combat.c's knock hook: E's origin OUT for its drawn knock pose and where it stands up (STAND), from BASE where it
 * was knocked; an AW_REST_* kind, -1 not now, -2 nothing new: the drawn frame is FRAME_SEEN, or its travel is within
 * AW_REST_STILL_UNDER of SEEN (the knockout's lying loop moves it a quarter unit), unless FORCE. Cost while nothing is
 * new: one picker lookup; else two poses of the root and at most 14 box sweeps and a point trace (aw_corpse_rest.h). */
static int knock_rest(edict_t *e, const float base[3], int first, int force, int *frame_seen, float seen[2],
                      float out[3], float stand[3])
{
    aliashdr_t *h = NULL;
    const aw_skel_table_t *t;
    float model[2], travel[2], mins[3], maxs[3], dx, dy;
    int f0, f, key;
    aw_rest_world_t w;
    if (!e || e->free || !knock_pose(e, first, &h, &t, &f0, &f))
        return -1;
    key = f0 * 8192 + f;
    if (!force && key == *frame_seen)
        return -2;
    if (!knock_root(e, h, t, f0, f, model))
        return -1;
    *frame_seen = key;
    turn(e, model, travel);
    dx = travel[0] - seen[0];
    dy = travel[1] - seen[1];
    if (!force && dx * dx + dy * dy < AW_REST_STILL_UNDER * AW_REST_STILL_UNDER)
        return -2;
    seen[0] = travel[0];
    seen[1] = travel[1];
    rest_box(e, mins, maxs);
    w.sweep = sweep_actors;
    w.liquid = liquid;
    w.ctx = e;
    return AW_CorpseRestWalkTo(&w, base, mins, maxs, travel, out, NULL, stand);
}

/* the ground a point traced down from ABOVE its height finds (map units), NULL-safe: 0 when none within 128 */
static int ground_at(edict_t *e, float x, float y, float z, float *ground)
{
    vec3_t a, b;
    trace_t t;
    a[0] = b[0] = x; a[1] = b[1] = y;
    a[2] = z + AW_REST_GROUND_TEST;
    b[2] = z - 128;
    t = SV_Move(a, vec3_origin, vec3_origin, b, MOVE_NOMONSTERS, e);
    if (t.startsolid || t.allsolid || t.fraction >= 1)
        return 0;
    *ground = t.endpos[2];
    return 1;
}

/* the angle the client draws for A (common.c MSG_WriteAngle, then MSG_ReadAngle) */
static float wire_drawn(float a)
{
    return (float)(signed char)((((int)a * 256 / 360) & 255)) * (360.0f / 256.0f);
}

/* CORPSE-SINKS-INTO-GROUND-70 seen again in v0.0.76-dev1: EVERY drawn vertex of E against the ground under it, not the
 * pose's lowest point against the ground under its root (the measure of v0.0.71, which a level body on a slope passes
 * with half of it under). The death pose as death_root reads it, posed whole (a skeletal model's vertices on its table,
 * a baked one's frame), placed as the client draws it (the angles as they arrive), binned in DEPTH_CELL cells across;
 * the lowest vertex of each cell is traced down to the ground (actors left out). *DEEPEST the most a cell's lowest
 * vertex lies under its ground (negative: the whole body over it, by that much), at AT; *UNDER the cells more than half
 * a unit under, *CELLS the cells traced, *SOLID those whose vertex is deeper than DEPTH_TOP in solid. 0 when the model
 * is not in the cache, its frame is not readable or there is no memory for it (debug only: allocated and given back). */
#define DEPTH_CELL  4.0f
#define DEPTH_SIDE  32              /* cells across: 128 units around the origin */
#define DEPTH_TOP   32.0f
static int drawn_depth(edict_t *e, int first, float *deepest, float at[2], int *under, int *cells, int *solid)
{
    int mi = (int)e->v.modelindex, f0 = first, f = (int)e->v.frame, i, k, nv, cx, cy;
    model_t *m;
    aliashdr_t *h;
    mdl_t *md;
    const trivertx_t *v;
    unsigned char *posed = NULL;
    float (*low)[3] = NULL, s, angles[3], p[3], x, y, z;
    vec3_t forward, right, up;
    aw_posegrid_t grid;             /* the pose's own, when the model's does not hold it (aw_posegrid.h), as drawn */
    grid.own = 0;
    *deepest = -1e9f;
    *under = *cells = *solid = 0;
    if (mi <= 0 || mi >= MAX_MODELS || !(m = sv.models[mi]) || m->type != mod_alias ||
        !(h = (aliashdr_t *)Cache_Check(&m->cache)))
        return 0;
    md = (mdl_t *)((byte *)h + h->model);
    nv = md->numverts;
    s = instance_scale(e);
    if (h->aw_skel)
    {
        const void *picked = NULL;
        const aw_skel_table_t *t;
        aw_skel_block_t block;
        const trivertx_t *rest = (const trivertx_t *)((byte *)h + h->frames[0].frame);
        float (*world)[3][4];
        if (!AW_AnimKitDeathPose(e, &picked, &f0, &f))
            picked = h->aw_skel_table;
        t = (const aw_skel_table_t *)picked;
        if (!t || f < 0 || f >= t->frames || h->frames[0].type != ALIAS_SINGLE ||
            !AW_SkelBlockHead((byte *)h + h->aw_skel, AW_SKEL_BLOCK_HEAD + (long)nv * AW_SKEL_VERT_BYTES, nv, &block) ||
            !AW_SkelBlockFits(&block, t->bones) ||
            !(world = (float (*)[3][4])AW_TryMalloc((unsigned long)sizeof(float) * AW_SKEL_MAX_BONES * 12)))
            return 0;
        if (!(posed = (unsigned char *)AW_TryMalloc((unsigned long)nv * 4)))
        {
            free(world);
            return 0;
        }
        AW_SkelPose(t, (float)f, world);
        AW_PoseGridOf(&block, nv, (const float (*)[3][4])world, -1, .5f, &grid);
        AW_SkelPoseVerts(block.data, &rest[0].lightnormalindex, sizeof(trivertx_t), nv, block.rest_scale,
                         (const float (*)[3][4])world, block.pose_origin, block.pose_step, posed);
        free(world);
        v = (const trivertx_t *)posed;
    }
    else
    {
        if (f < 0 || f >= md->numframes || h->frames[f].type != ALIAS_SINGLE)
            return 0;
        v = (const trivertx_t *)((byte *)h + h->frames[f].frame);
    }
    if (!(low = (float (*)[3])AW_TryMalloc((unsigned long)sizeof(float) * 3 * DEPTH_SIDE * DEPTH_SIDE)))
    {
        free(posed);
        return 0;
    }
    for (i = 0; i < DEPTH_SIDE * DEPTH_SIDE; i++)
        low[i][2] = 1e9f;
    for (k = 0; k < 3; k++)
        angles[k] = wire_drawn(e->v.angles[k]);
    drawn_axes(angles, forward, right, up);
    for (i = 0; i < nv; i++)
    {
        for (k = 0; k < 3; k++)
        {
            p[k] = v[i].v[k];
            if (grid.own)
                p[k] = p[k] * grid.step[k] + grid.origin[k];
            p[k] = (p[k] * md->scale[k] + md->scale_origin[k]) * s;
        }
        x = e->v.origin[0] + p[0] * forward[0] - p[1] * right[0] + p[2] * up[0];
        y = e->v.origin[1] + p[0] * forward[1] - p[1] * right[1] + p[2] * up[1];
        z = e->v.origin[2] + p[0] * forward[2] - p[1] * right[2] + p[2] * up[2];
        cx = (int)((x - e->v.origin[0]) / DEPTH_CELL + DEPTH_SIDE / 2);
        cy = (int)((y - e->v.origin[1]) / DEPTH_CELL + DEPTH_SIDE / 2);
        if (cx < 0 || cx >= DEPTH_SIDE || cy < 0 || cy >= DEPTH_SIDE)
            continue;
        k = cy * DEPTH_SIDE + cx;
        if (z < low[k][2])
            low[k][0] = x, low[k][1] = y, low[k][2] = z;
    }
    free(posed);
    for (i = 0; i < DEPTH_SIDE * DEPTH_SIDE; i++)
    {
        vec3_t a, b;
        trace_t tr;
        float depth;
        if (low[i][2] > 1e8f)
            continue;
        a[0] = b[0] = low[i][0];
        a[1] = b[1] = low[i][1];
        a[2] = low[i][2] + DEPTH_TOP;
        b[2] = low[i][2] - 64;
        tr = SV_Move(a, vec3_origin, vec3_origin, b, MOVE_NOMONSTERS, e);
        if (tr.startsolid || tr.allsolid)
        {
            (*solid)++;
            continue;
        }
        if (tr.fraction >= 1)
            continue;                   /* nothing under it within 64: over a drop, not counted */
        (*cells)++;
        depth = tr.endpos[2] - low[i][2];
        if (depth > .5f)
            (*under)++;
        if (depth > *deepest)
        {
            *deepest = depth;
            at[0] = low[i][0];
            at[1] = low[i][1];
        }
    }
    free(low);
    return *cells > 0 || *solid > 0;
}

/* `aw_placed body`: where the body is drawn against the ground (CORPSE-SINKS-INTO-GROUND-70's numbers) */
static void report(edict_t *e)
{
    static const char *const kinds[AW_REST_KINDS] = {"still (no travel)", "rested where the root lies",
        "stopped short (a wall, a steep face, a deep drop or water)", "stuck (inside solid)", "no ground under it",
        "in water (left to the water)"};
    static const char *const lies[AW_LIE_KINDS] = {"laid along the ground", "level ground", "level: the ground under it is "
        "uneven", "level: steeper than a body lies on", "level: too few ground points"};
    float model[2], travel[2], base[3], g_root = 0, g_origin = 0, lo[3], hi[3], flo[2], fhi[2], mins[3], maxs[3];
    float deepest, at[2] = {0, 0}, tilt = AW_CombatBodyTilt(e), yaw = e->v.angles[1] * (float)(M_PI / 180.0), from[3];
    int frame = -1, first = -1, kind = -1, on = 0, n = NUM_FOR_EDICT(e), have_root, have_origin, have_box, fought;
    int lie, under, cells, solid, have_ground;
    aw_rest_lie_t plane;
    aw_rest_world_t w;
    fought = AW_CombatBodyRestRecord(e, base, &first, &kind, &on);
    have_root = death_root(e, first, model, &frame, flo, fhi);
    if (!have_root)
        model[0] = model[1] = 0;
    turn(e, model, travel);
    have_origin = ground_at(e, e->v.origin[0], e->v.origin[1], e->v.origin[2], &g_origin);
    /* from as high over the origin as walkable ground rises that far: a body laid uphill has its origin under it */
    have_ground = ground_at(e, e->v.origin[0] + travel[0], e->v.origin[1] + travel[1], e->v.origin[2] +
                            AW_REST_SLOPE_RISE * (float)sqrt(travel[0] * travel[0] + travel[1] * travel[1]), &g_root);
    have_box = n > 0 && n < cl.num_entities && R_AliasEntityBox(&cl_entities[n], lo, hi);
    Con_Printf("aw_placed body: rest: origin z %.2f; the drawn root %.1f %.1f from it (frame %d%s), %.1f away\n",
               (double)e->v.origin[2], (double)travel[0], (double)travel[1], frame, have_root ? "" : ", not known",
               (double)sqrt(travel[0] * travel[0] + travel[1] * travel[1]));
    Con_Printf("aw_placed body: rest: the ground under the root %.2f (the origin %+.2f over it), under the origin %s%.2f\n",
               (double)g_root, (double)(e->v.origin[2] - g_root), have_origin ? "" : "none: ", (double)g_origin);
    if (have_box)
        Con_Printf("aw_placed body: rest: the drawn pose from %.2f to %.2f over the origin in its own axes: its lowest "
                   "point %+.2f, its highest %+.2f against the ground under the root (level: not every part's ground)\n",
                   (double)lo[2], (double)hi[2], (double)(e->v.origin[2] + lo[2] - g_root),
                   (double)(e->v.origin[2] + hi[2] - g_root));
    if (fought)
        Con_Printf("aw_placed body: rest: fell at %.1f %.1f %.2f; %s (dbg combat bodyrest %s); %lu sweeps so far\n",
                   (double)base[0], (double)base[1], (double)base[2], kind >= 0 && kind < AW_REST_KINDS ? kinds[kind] :
                   "not rested yet", on ? "on" : "off", sweeps);
    /* the lie (v0.0.76): the plane under it now, and the angles it is drawn with */
    rest_box(e, mins, maxs);
    w.sweep = sweep;
    w.liquid = liquid;
    w.ctx = e;
    if (!have_root)
        flo[0] = flo[1] = fhi[0] = fhi[1] = 0;
    /* asked from where the walk left the origin (the box on the ground under the root), not from the laid origin: a
     * body laid uphill has its origin under the ground there */
    VectorCopy(e->v.origin, from);
    if (have_ground)
        from[2] = g_root - mins[2] + AW_REST_CLEARANCE;
    lie = AW_CorpseRestLie(&w, from, travel, Q_CosRad(yaw), Q_SinRad(yaw), flo, fhi, mins, maxs, &plane);
    Con_Printf("aw_placed body: lie: %s (the plane under it now: rise %.3f %.3f per unit, %.1f degrees, %d of %d ground "
               "points, within %.2f; under the root %.2f); drawn pitch %.2f roll %.2f (kept %.0f %.0f); %s, laid %.2f "
               "of the way\n", lie >= 0 && lie < AW_LIE_KINDS ? lies[lie] : "?",
               (double)plane.slope[0], (double)plane.slope[1],
               Q_atan2(sqrt(plane.slope[0] * plane.slope[0] + plane.slope[1] * plane.slope[1]), 1) * (180.0 / M_PI),
               plane.samples, AW_REST_LIE_SAMPLES, (double)plane.fit, (double)plane.ground,
               (double)wire_drawn(e->v.angles[0]), (double)wire_drawn(e->v.angles[2]), (double)e->v.angles[0],
               (double)e->v.angles[2], !fought ? "not a fight's body" : tilt < 0 ? "dbg combat bodytilt off" :
               "dbg combat bodytilt on", (double)(tilt < 0 ? 0 : tilt));
    /* the measure that decides (v0.0.76): every drawn vertex against the ground under it */
    if (drawn_depth(e, first, &deepest, at, &under, &cells, &solid))
        Con_Printf("aw_placed body: depth: the drawn pose's deepest vertex %+.2f under the ground under it (minus: the "
                   "whole body over it) at %.0f %.0f; %d of %d cells of %.0f units more than 0.5 under; %d deeper than "
                   "%.0f in solid\n", (double)deepest, (double)at[0], (double)at[1], under, cells, (double)DEPTH_CELL,
                   solid, (double)DEPTH_TOP);
    else
        Con_Printf("aw_placed body: depth: not measured (its model not in the cache, or no frame or memory)\n");
}

void AW_CorpseRestInit(void)
{
    aw_combat_body_rest = body_rest;
    aw_corpse_rest_report = report;
    aw_combat_knock_rest = knock_rest;   /* ACTOR-KNOCKOUT-DRAWN-AWAY-71 */
}
