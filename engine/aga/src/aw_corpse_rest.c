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
 * Cost (the budget sheet of the job's hand-back): nothing resident (a 3 KB static pose buffer); per dead fighter, only
 * while its death plays and only when its drawn frame changes (about 14 times a death): one bones' pose of its table
 * and at most 3 x 4 + 2 box sweeps (a travel of up to 32 units in 8-unit strides); a model not in the cache is never
 * loaded for it (it waits for the next frame). */
#include "quakedef.h"
#include "aw_skel.h"
#include "aw_corpse_rest.h"
#include "aw_activate.h"

/* aw_animkit.c (declared here, not in a header a build stage keys): the death pose this send's pick showed for E */
int AW_AnimKitDeathPose(edict_t *e, const void **table, int *first, int *frame);
/* aw_combat.c: the hook this module sets, and a dead fighter's rest record for the report */
extern int (*aw_combat_body_rest)(edict_t *e, const float base[3], int first, float out[3]);
int AW_CombatBodyRestRecord(edict_t *e, float base[3], int *first, int *kind, int *on);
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
 * cache now or it has no frames to read. FIRST: the fight's death group's first frame (its layout's). */
static int death_root(edict_t *e, int first, float model[2], int *drawn_frame)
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
    }
    else
    {
        const byte *lo, *hi, *lo0, *hi0;
        if (f < 0 || f >= md->numframes || f0 < 0 || f0 >= md->numframes)
            return 0;
        lo = h->frames[f].bboxmin.v;
        hi = h->frames[f].bboxmax.v;
        lo0 = h->frames[f0].bboxmin.v;
        hi0 = h->frames[f0].bboxmax.v;
        for (k = 0; k < 2; k++)
            model[k] = ((float)(lo[k] + hi[k]) - (float)(lo0[k] + hi0[k])) * .5f * md->scale[k] * s;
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

/* aw_combat.c's hook: E's origin OUT for its drawn death, from BASE where it fell; an AW_REST_* kind, -1 not now */
static int body_rest(edict_t *e, const float base[3], int first, float out[3])
{
    float model[2], travel[2], mins[3], maxs[3];
    aw_rest_world_t w;
    if (!e || e->free || !death_root(e, first, model, NULL))
        return -1;
    turn(e, model, travel);
    rest_box(e, mins, maxs);
    w.sweep = sweep;
    w.liquid = liquid;
    w.ctx = e;
    return AW_CorpseRestWalk(&w, base, mins, maxs, travel, out, NULL);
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

/* `aw_placed body`: where the body is drawn against the ground (CORPSE-SINKS-INTO-GROUND-70's numbers) */
static void report(edict_t *e)
{
    static const char *const kinds[AW_REST_KINDS] = {"still (no travel)", "rested where the root lies",
        "stopped short (a wall, a steep face, a deep drop or water)", "stuck (inside solid)", "no ground under it",
        "in water (left to the water)"};
    float model[2], travel[2], base[3], g_root = 0, g_origin = 0, lo[3], hi[3];
    int frame = -1, first = -1, kind = -1, on = 0, n = NUM_FOR_EDICT(e), have_root, have_origin, have_box, fought;
    fought = AW_CombatBodyRestRecord(e, base, &first, &kind, &on);
    have_root = death_root(e, first, model, &frame);
    if (!have_root)
        model[0] = model[1] = 0;
    turn(e, model, travel);
    have_origin = ground_at(e, e->v.origin[0], e->v.origin[1], e->v.origin[2], &g_origin);
    (void)ground_at(e, e->v.origin[0] + travel[0], e->v.origin[1] + travel[1], e->v.origin[2], &g_root);
    have_box = n > 0 && n < cl.num_entities && R_AliasEntityBox(&cl_entities[n], lo, hi);
    Con_Printf("aw_placed body: rest: origin z %.2f; the drawn root %.1f %.1f from it (frame %d%s), %.1f away\n",
               (double)e->v.origin[2], (double)travel[0], (double)travel[1], frame, have_root ? "" : ", not known",
               (double)sqrt(travel[0] * travel[0] + travel[1] * travel[1]));
    Con_Printf("aw_placed body: rest: the ground under the root %.2f (the origin %+.2f over it), under the origin %s%.2f\n",
               (double)g_root, (double)(e->v.origin[2] - g_root), have_origin ? "" : "none: ", (double)g_origin);
    if (have_box)
        Con_Printf("aw_placed body: rest: the drawn pose from %.2f to %.2f over the origin: its lowest point %+.2f, its "
                   "highest %+.2f against the ground under the root\n", (double)lo[2], (double)hi[2],
                   (double)(e->v.origin[2] + lo[2] - g_root), (double)(e->v.origin[2] + hi[2] - g_root));
    if (fought)
        Con_Printf("aw_placed body: rest: fell at %.1f %.1f %.2f; %s (dbg combat bodyrest %s); %lu sweeps so far\n",
                   (double)base[0], (double)base[1], (double)base[2], kind >= 0 && kind < AW_REST_KINDS ? kinds[kind] :
                   "not rested yet", on ? "on" : "off", sweeps);
}

void AW_CorpseRestInit(void)
{
    aw_combat_body_rest = body_rest;
    aw_corpse_rest_report = report;
    aw_combat_knock_rest = knock_rest;   /* ACTOR-KNOCKOUT-DRAWN-AWAY-71 */
}
