/* SPDX-License-Identifier: GPL-2.0-or-later
 * COURTYARD-ARRIVAL-STUCK-66: Seyda Neen's census courtyard and intro docks are the whole town's frame with four
 * boundary clip walls round the part the player may walk (tools/chim/frame_map.py build_docks: func_wall brush models,
 * 64 units thick, floor to ceiling, "aw_clip" "<map> boundary"). A resident whose place lay inside one started every
 * step in solid; the stuck search (sv_phys.c SV_CheckStuck: a unit aside, up to 17 up) cannot leave 64 units, so each
 * step failed and printed "player is stuck." (seen on the v0.0.72-dev4 image with Vodunius Nuccius put at 200 288 60
 * in the courtyard's north wall, model *4 at y 256..320: two lines a step, the walk never moved). The original has no
 * such walls: both places are part of the open exterior. Now a marked boundary holds the player alone.
 * The engine's own collision (world.c SV_Move through its area links, SV_TestWorldPosition), stuck search (sv_phys.c)
 * and walk (aw_walk.c AW_WalkPlayer, AW_ActorStep) run here over a synthetic world: a flat floor at z 0 and the
 * courtyard's north wall as a brush entity, with the game's boxes (engine/aga/qc/world.qc: the player's centred, a
 * resident's on its feet). */
#include "quakedef.h"
#include <assert.h>
#include <stdarg.h>

server_t sv;
int pr_edict_size = sizeof(edict_t);
double host_frametime = 0.1;
globalvars_t *pr_global_struct;
static globalvars_t globals;
extern cvar_t sv_gravity, sv_maxvelocity;
extern unsigned long aw_stuck_searches, aw_stuck_failed;
void AW_WalkPlayer(edict_t *p);   /* aw_walk.c (aw_links.h) */
void AW_BoundaryKey(edict_t *ent, const char *value);   /* world.c */
static int player_lines, body_lines;
void Con_Printf(char *fmt, ...) { (void)fmt; }
void Con_DPrintf(char *fmt, ...)
{
    if (!strcmp(fmt, "player is stuck.\n")) player_lines++;
    else if (!strncmp(fmt, "A body (not the player) is stuck at ", 36)) body_lines++;
}
void Sys_Error(char *fmt, ...) { va_list ap; va_start(ap, fmt); vprintf(fmt, ap); va_end(ap); exit(2); }
void PR_ExecuteProgram(func_t f) { (void)f; }
eval_t *GetEdictFieldValue(edict_t *e, char *field) { (void)e; (void)field; return NULL; }
/* the opening's invisible walls (aw_barrier.c): none here */
void AW_BarrierClip(vec3_t start, vec3_t mins, vec3_t maxs, vec3_t end, edict_t *entity, trace_t *trace)
{ (void)start; (void)mins; (void)maxs; (void)end; (void)entity; (void)trace; }
edict_t *EDICT_NUM(int n) { return (edict_t *)((byte *)sv.edicts + n*pr_edict_size); }   /* pr_edict.c's */
/* common.c's area links */
void ClearLink(link_t *l) { l->prev = l->next = l; }
void RemoveLink(link_t *l) { l->next->prev = l->prev; l->prev->next = l->next; }
void InsertLinkBefore(link_t *l, link_t *before) { l->next = before; l->prev = before->prev; l->prev->next = l; l->next->prev = l; }

#define FOOT 16.625f
#define HALF_X 7.32f
#define HALF_Y 7.12f
/* the courtyard's north wall (sncourt-chim.chim model *4): x -128..512, y 256..320 */
#define WALL_X0 -128.0f
#define WALL_X1 512.0f
#define WALL_Y0 256.0f
#define WALL_Y1 320.0f
static model_t world_model, wall_model;
static mleaf_t leafs[2];
static mplane_t floor_planes[2], wall_planes[2][2];
static dclipnode_t floor_nodes[2], wall_nodes[2][2];
static edict_t ents[4];
#define PLAYER (&ents[1])
#define RESIDENT (&ents[2])
#define WALL (&ents[3])

/* hull 0 (points) has its floor at z 0; hull 1 (both bodies' boxes) at the box's foot */
static void floor_hull(hull_t *h, int i, float dist, const float *clip_mins, const float *clip_maxs)
{
    floor_planes[i].normal[2] = 1; floor_planes[i].dist = dist; floor_planes[i].type = 2;
    floor_nodes[i].planenum = 0; floor_nodes[i].children[0] = CONTENTS_EMPTY; floor_nodes[i].children[1] = CONTENTS_SOLID;
    h->planes = &floor_planes[i]; h->clipnodes = &floor_nodes[i]; h->firstclipnode = 0; h->lastclipnode = 0;
    VectorCopy(clip_mins, h->clip_mins); VectorCopy(clip_maxs, h->clip_maxs);
}
/* the wall's hull I: the slab y0 - GROW .. y1 + GROW (hull 1 is the wall grown by the box's half width, as the map's
 * standing hull is; hull 0 the wall itself), solid from floor to ceiling across the whole test area */
static void wall_hull(hull_t *h, int i, float grow, const float *clip_mins, const float *clip_maxs)
{
    wall_planes[i][0].normal[1] = 1; wall_planes[i][0].dist = WALL_Y0 - grow; wall_planes[i][0].type = 1;
    wall_planes[i][1].normal[1] = 1; wall_planes[i][1].dist = WALL_Y1 + grow; wall_planes[i][1].type = 1;
    wall_nodes[i][0].planenum = 0; wall_nodes[i][0].children[0] = 1; wall_nodes[i][0].children[1] = CONTENTS_EMPTY;
    wall_nodes[i][1].planenum = 1; wall_nodes[i][1].children[0] = CONTENTS_EMPTY; wall_nodes[i][1].children[1] = CONTENTS_SOLID;
    h->planes = wall_planes[i]; h->clipnodes = wall_nodes[i]; h->firstclipnode = 0; h->lastclipnode = 1;
    VectorCopy(clip_mins, h->clip_mins); VectorCopy(clip_maxs, h->clip_maxs);
}
/* the world, and the wall as the map's func_wall; KEY is its "aw_clip" value (NULL: none) as the entity parse hands it
 * over (pr_edict.c ED_ParseEdict) */
static void make_world(const char *key)
{
    static vec3_t none = {0, 0, 0}, bmins = {-HALF_X, -HALF_Y, -FOOT}, bmaxs = {HALF_X, HALF_Y, FOOT};
    int k;
    memset(&world_model, 0, sizeof world_model);
    world_model.type = mod_brush;
    for (k = 0; k < 3; k++) { world_model.mins[k] = -4096; world_model.maxs[k] = 4096; }
    leafs[1].contents = CONTENTS_EMPTY;
    world_model.leafs = leafs; world_model.nodes = (mnode_t *)&leafs[1];
    floor_hull(&world_model.hulls[0], 0, 0, none, none);
    floor_hull(&world_model.hulls[1], 1, FOOT, bmins, bmaxs);
    world_model.hulls[2] = world_model.hulls[1];
    memset(&wall_model, 0, sizeof wall_model);
    wall_model.type = mod_brush;
    wall_hull(&wall_model.hulls[0], 0, 0, none, none);
    wall_hull(&wall_model.hulls[1], 1, HALF_Y, bmins, bmaxs);
    wall_model.hulls[2] = wall_model.hulls[1];
    memset(ents, 0, sizeof ents);
    sv.edicts = ents; sv.num_edicts = 4; sv.worldmodel = &world_model;
    sv.models[1] = &world_model; sv.models[2] = &wall_model;
    ents[0].v.solid = SOLID_BSP; ents[0].v.movetype = MOVETYPE_PUSH; ents[0].v.modelindex = 1;
    SV_ClearWorld();
    WALL->v.solid = SOLID_BSP; WALL->v.movetype = MOVETYPE_PUSH; WALL->v.modelindex = 2;
    WALL->v.mins[0] = WALL_X0; WALL->v.mins[1] = WALL_Y0; WALL->v.mins[2] = -64;
    WALL->v.maxs[0] = WALL_X1; WALL->v.maxs[1] = WALL_Y1; WALL->v.maxs[2] = 1024;
    VectorSubtract(WALL->v.maxs, WALL->v.mins, WALL->v.size);
    if (key)
        AW_BoundaryKey(WALL, key);
    SV_LinkEdict(WALL, false);
}
static void player_at(float x, float y)
{
    edict_t *p = PLAYER;
    p->v.solid = SOLID_SLIDEBOX; p->v.movetype = MOVETYPE_WALK; p->v.flags = FL_CLIENT;
    p->v.mins[0] = -HALF_X; p->v.mins[1] = -HALF_Y; p->v.mins[2] = -FOOT;
    p->v.maxs[0] = HALF_X;  p->v.maxs[1] = HALF_Y;  p->v.maxs[2] = FOOT;
    VectorSubtract(p->v.maxs, p->v.mins, p->v.size);
    p->v.origin[0] = x; p->v.origin[1] = y; p->v.origin[2] = FOOT + .25f;
    VectorCopy(p->v.origin, p->v.oldorigin); VectorCopy(vec3_origin, p->v.velocity);
    SV_LinkEdict(p, false);
}
/* a resident (world.qc aw_npc_floor: SOLID_SLIDEBOX, its box on its feet, not a client) at X Y */
static void resident_at(float x, float y)
{
    edict_t *g = RESIDENT;
    g->v.solid = SOLID_SLIDEBOX; g->v.movetype = MOVETYPE_STEP; g->v.flags = 0;
    g->v.mins[0] = -HALF_X; g->v.mins[1] = -HALF_Y; g->v.mins[2] = 0;
    g->v.maxs[0] = HALF_X;  g->v.maxs[1] = HALF_Y;  g->v.maxs[2] = 33.25f;
    VectorSubtract(g->v.maxs, g->v.mins, g->v.size);
    g->v.origin[0] = x; g->v.origin[1] = y; g->v.origin[2] = .03125f;
    VectorCopy(g->v.origin, g->v.oldorigin);
    SV_LinkEdict(g, false);
}
/* N steps of the resident along DY a step (aw_ambient.c walk: AW_ActorStep over one frame); the steps taken */
static int resident_steps(int n, float dy)
{
    vec3_t move = {0, 0, 0};
    int i, taken = 0;
    move[1] = dy;
    for (i = 0; i < n; i++)
        taken += AW_ActorStep(RESIDENT, move, host_frametime) != 0;
    return taken;
}
/* FRAMES frames of the player's walk at VY units a second */
static void player_walk(int frames, float vy)
{
    int i;
    for (i = 0; i < frames; i++) {
        PLAYER->v.velocity[0] = 0; PLAYER->v.velocity[1] = vy;
        AW_WalkPlayer(PLAYER);
        SV_LinkEdict(PLAYER, false);
    }
}

int main(void)
{
    unsigned long searches, failed;
    int taken, marked;
    pr_global_struct = &globals;
    sv_gravity.value = 800;
    sv_maxvelocity.value = 2000;

    /* which keys mark a wall: a special map's boundary only, once */
    make_world("sncourt boundary");
    resident_at(200, 288);
    assert(!SV_TestWorldPosition(RESIDENT));
    for (marked = 0; marked < 6; marked++) {
        static const char *const others[] = {"seyda frame edge", "census room edge", "census lava bed", "boundary",
                                             " boundary", "sncourt boundary wall"};
        make_world(others[marked]);
        resident_at(200, 288);
        assert(SV_TestWorldPosition(RESIDENT) == sv.edicts);   /* still a wall for everybody */
    }
    make_world("intro_docks boundary");
    AW_BoundaryKey(WALL, "intro_docks boundary");   /* a second mark of the same wall is the same mark */
    resident_at(200, 288);
    assert(!SV_TestWorldPosition(RESIDENT));
    make_world(NULL);   /* SV_ClearWorld forgets the last map's marks */
    resident_at(200, 288);
    assert(SV_TestWorldPosition(RESIDENT) == sv.edicts);

    /* a resident inside the wall, walking out of it as the session's put did (8 units a step, 10 steps, the walk's
     * STUCK_STEPS): before, held by the wall: every step refused, every stuck search failed, a line each */
    for (marked = 0; marked < 2; marked++) {
        make_world(marked ? "sncourt boundary" : "sncourt frame edge");
        player_at(0, 0);
        resident_at(200, 288);
        searches = aw_stuck_searches; failed = aw_stuck_failed; player_lines = body_lines = 0;
        taken = resident_steps(10, -8);
        printf("%s: a resident at 200 288 inside the courtyard's north wall, 10 steps of 8 units south: %d taken, at "
               "%.2f %.2f, %lu stuck searches (%lu failed), %d body lines, %d player lines\n",
               marked ? "a boundary wall" : "another clip wall", taken, RESIDENT->v.origin[0], RESIDENT->v.origin[1],
               aw_stuck_searches - searches, aw_stuck_failed - failed, body_lines, player_lines);
        assert(!player_lines);   /* a resident's failure is never the player's line */
        if (!marked) {
            assert(!taken && RESIDENT->v.origin[1] == 288);
            assert(aw_stuck_failed - failed == 10 && body_lines == 10);
        } else {
            assert(taken == 10 && fabs(RESIDENT->v.origin[1] - 208) < .01f);
            assert(aw_stuck_searches == searches && !body_lines);
        }
    }

    /* a resident walking north from inside the courtyard: held at the wall's face before; now it walks on into the
     * town as in the original (the town's own collision is all there in the frame map) */
    for (marked = 0; marked < 2; marked++) {
        make_world(marked ? "sncourt boundary" : NULL);
        player_at(0, 0);
        resident_at(200, 230);
        taken = resident_steps(16, 8);
        printf("%s: a resident at 200 230 walking north 16 steps of 8 units: %d taken, at %.2f\n",
               marked ? "a boundary wall" : "an unmarked wall", taken, RESIDENT->v.origin[1]);
        if (!marked)
            assert(RESIDENT->v.origin[1] <= WALL_Y0 - HALF_Y + .01f && RESIDENT->v.origin[1] > WALL_Y0 - HALF_Y - 1);
        else
            assert(taken == 16 && fabs(RESIDENT->v.origin[1] - 358) < .01f);
    }

    /* the wall still holds the player: walking north at 60 units a second it stops at the face, never in it */
    make_world("sncourt boundary");
    player_at(200, 230);
    resident_at(0, 0);
    player_walk(20, 60);
    printf("a boundary wall: the player walking north from 200 230 for 20 frames stops at %.2f (the face %.2f)\n",
           PLAYER->v.origin[1], WALL_Y0 - HALF_Y);
    assert(PLAYER->v.origin[1] <= WALL_Y0 - HALF_Y + .01f && PLAYER->v.origin[1] > WALL_Y0 - HALF_Y - 1);
    /* and a player inside it is in solid: the stuck search fails with the player's own line */
    player_at(200, 288);
    assert(SV_TestWorldPosition(PLAYER) == sv.edicts);
    player_lines = body_lines = 0;
    player_walk(1, 0);
    assert(player_lines == 1 && !body_lines);

    puts("boundary walls: a special map's boundary holds the player alone; a resident inside one walks out");
    return 0;
}
