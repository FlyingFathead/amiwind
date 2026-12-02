/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_corpse_rest_rules.c: where a dead body rests (CORPSE-SINKS-INTO-GROUND-70; the rule and its sources in
 * aw_corpse_rest.h). Pure: the world through the caller's sweep, the pose through aw_skel.c. */
#include <math.h>
#include <string.h>
#include "aw_corpse_rest.h"

static void set3(float out[3], const float in[3]) {out[0] = in[0]; out[1] = in[1]; out[2] = in[2];}

/* The box at POS lifted by UP into TOP (a ceiling stops it lower). A box that starts in the ground (an actor the
 * spawn's floor snap stood on a slope by its middle, the box's uphill edge in the slope) is taken up whole when the box
 * is clear UP over it: nothing can lie between, its own box and the lifted one overlap. 0 when it is stuck. */
static int lift(const aw_rest_world_t *w, const float pos[3], const float mins[3], const float maxs[3], float up,
                float top[3])
{
    float end[3], normal[3], f;
    set3(end, pos);
    end[2] += up;
    if (!w->sweep(w->ctx, pos, mins, maxs, end, &f, top, normal))
        return 1;
    if (w->sweep(w->ctx, end, mins, maxs, end, &f, top, normal))
        return 0;
    set3(top, end);
    return 1;
}

/* the ground under POS within DEPTH below it, searched from LIFT above it (a step's height): 1 and *GROUND (where the
 * box rests) when there is walkable ground; *STEEP 1 when what it met is too steep to lie on */
static int ground_under(const aw_rest_world_t *w, const float pos[3], const float mins[3], const float maxs[3],
                        float up, float depth, float ground[3], int *steep)
{
    float top[3], end[3], at[3], normal[3], f;
    if (!lift(w, pos, mins, maxs, up, top))
        return 0;
    set3(end, top);
    end[2] = pos[2] - depth;
    normal[0] = normal[1] = normal[2] = 0;
    if (w->sweep(w->ctx, top, mins, maxs, end, &f, at, normal) || f >= 1)
        return 0;
    *steep = normal[2] < AW_REST_WALKABLE;
    set3(ground, at);
    return 1;
}

/* The ground under the drawn root itself, at POS where the box rests: a point traced down from a quarter unit over the
 * box's floor (inside the box, which is clear) as deep as a box on walkable ground can stand over the ground under its
 * middle, half its diagonal x AW_REST_SLOPE_RISE and AW_REST_REACH_SLACK more. 1 and *FLOOR, the height the box's floor
 * takes there, when that ground is walkable; 0 when the point starts in solid, meets nothing that deep (a gap narrower
 * than the box, a ledge's edge) or meets a face too steep to lie on: the box's own height stays. */
/* REGRESSION CORPSE-SINKS-INTO-GROUND-70: broke in v0.0.71-dev2 by 28f47fa8c; fixed in v0.0.71-dev3 (c8f15ac81); guarded by tests/test_corpse_rest.py; a change here must keep that test passing */
static int root_ground(const aw_rest_world_t *w, const float pos[3], const float mins[3], const float maxs[3],
                       float *floor_z)
{
    static const float point[3] = {0, 0, 0};
    float start[3], end[3], at[3], normal[3], f, hx, hy, reach;
    hx = (maxs[0] - mins[0]) * .5f;
    hy = (maxs[1] - mins[1]) * .5f;
    reach = AW_REST_SLOPE_RISE * (float)sqrt(hx * hx + hy * hy) + AW_REST_REACH_SLACK;
    set3(start, pos);
    start[2] += mins[2] + AW_REST_CLEARANCE;
    set3(end, start);
    end[2] -= AW_REST_CLEARANCE + reach;
    normal[0] = normal[1] = normal[2] = 0;
    if (w->sweep(w->ctx, start, point, point, end, &f, at, normal) || f >= 1 || normal[2] < AW_REST_WALKABLE)
        return 0;
    *floor_z = at[2];
    return 1;
}
/* REGRESSION CORPSE-SINKS-INTO-GROUND-70 end */

int AW_CorpseRestWalk(const aw_rest_world_t *w, const float base[3], const float mins[3], const float maxs[3],
                      const float travel[2], float out[3], float *walked)
{
    return AW_CorpseRestWalkTo(w, base, mins, maxs, travel, out, walked, NULL);
}

int AW_CorpseRestWalkTo(const aw_rest_world_t *w, const float base[3], const float mins[3], const float maxs[3],
                        const float travel[2], float out[3], float *walked, float place[3])
{
    float pos[3], top[3], end[3], across[3], below[3], normal[3], f, len, sx, sy, up, feet[3], d, floor_z;
    int strides, i, landed = 0, wall, steep = 0, kind = AW_REST_RESTED;
    set3(out, base);
    if (place)
        set3(place, base);
    if (walked)
        *walked = 0;
    len = (float)sqrt(travel[0] * travel[0] + travel[1] * travel[1]);
    if (!(len >= AW_REST_STILL_UNDER))
        return AW_REST_STILL;
    set3(feet, base);
    feet[2] += mins[2] + 1;
    if (w->liquid && w->liquid(w->ctx, feet))
        return AW_REST_IN_WATER;
    strides = (int)ceil(len / AW_REST_STRIDE);
    sx = travel[0] / strides;
    sy = travel[1] / strides;
    /* up by a step's height and what a walkable slope rises over a stride (rise <= run at sMaxSlope's 46 degrees) */
    up = AW_REST_STEP_UP + len / strides;
    set3(pos, base);
    for (i = 0; i < strides; i++)
    {
        if (!lift(w, pos, mins, maxs, up, top))
        {
            if (!i)
                return AW_REST_STUCK;
            kind = AW_REST_SHORT;
            break;
        }
        set3(end, top);
        end[0] += sx;
        end[1] += sy;
        if (w->sweep(w->ctx, top, mins, maxs, end, &f, across, normal))
        {
            kind = AW_REST_SHORT;
            break;
        }
        wall = f < 1;   /* a wall: the body goes on to it and stops there, as the movement solver stops it */
        /* down onto the ground: within the climb and the ground test, else a fall off a ledge */
        set3(end, across);
        end[2] -= up + AW_REST_GROUND_TEST;
        normal[0] = normal[1] = normal[2] = 0;
        if (w->sweep(w->ctx, across, mins, maxs, end, &f, below, normal))
        {
            kind = AW_REST_SHORT;
            break;
        }
        if (f >= 1)
        {
            set3(end, across);
            end[2] -= AW_REST_FALL;
            normal[0] = normal[1] = normal[2] = 0;
            if (w->sweep(w->ctx, across, mins, maxs, end, &f, below, normal) || f >= 1)
            {
                kind = AW_REST_SHORT;   /* deeper than a fall is followed */
                break;
            }
        }
        if (normal[2] < AW_REST_WALKABLE)
        {
            kind = AW_REST_SHORT;   /* too steep to lie on: a wall to the walk */
            break;
        }
        set3(feet, below);
        feet[2] += mins[2] + 1;
        if (w->liquid && w->liquid(w->ctx, feet))
        {
            kind = AW_REST_SHORT;   /* the water's edge: a body in water is the water's rule */
            break;
        }
        if (walked)
        {
            d = (float)sqrt((below[0] - pos[0]) * (below[0] - pos[0]) + (below[1] - pos[1]) * (below[1] - pos[1]));
            *walked += d;
        }
        set3(pos, below);
        landed = 1;
        if (wall)
        {
            kind = AW_REST_SHORT;
            break;
        }
    }
    /* a walk stopped before its first stride landed rests the origin's own place */
    if (!landed && !ground_under(w, base, mins, maxs, AW_REST_STEP_UP, AW_REST_GROUND_TEST, pos, &steep))
        return AW_REST_NO_GROUND;
    out[0] = pos[0] - travel[0];
    out[1] = pos[1] - travel[1];
    out[2] = pos[2] + AW_REST_CLEARANCE;
    /* ACTOR-KNOCKOUT-DRAWN-AWAY-71: where the standing box rests at the drawn root's place, as an actor stands there */
    if (place)
    {
        set3(place, pos);
        place[2] += AW_REST_CLEARANCE;
    }
    /* REGRESSION CORPSE-SINKS-INTO-GROUND-70: broke in v0.0.71-dev2 by 28f47fa8c; fixed in v0.0.71-dev3 (c8f15ac81); guarded by tests/test_corpse_rest.py; a change here must keep that test passing */
    /* the height from the ground under the drawn root, not from the box's highest contact (aw_corpse_rest.h) */
    if (root_ground(w, pos, mins, maxs, &floor_z))
        out[2] = floor_z - mins[2] + AW_REST_CLEARANCE;
    /* REGRESSION CORPSE-SINKS-INTO-GROUND-70 end */
    return kind;
}

void AW_CorpseRestTurn(float cos_yaw, float sin_yaw, const float model[2], float out[2])
{
    out[0] = model[0] * cos_yaw - model[1] * sin_yaw;
    out[1] = model[0] * sin_yaw + model[1] * cos_yaw;
}

int AW_CorpseRestRoot(const aw_skel_table_t *t)
{
    int b;
    if (!t)
        return -1;
    for (b = 0; b < t->bones && b < AW_SKEL_MAX_BONES; b++)
        if (t->kind[b] == AW_SKEL_MOVES)
            return b;
    return -1;
}

int AW_CorpseRestRootAt(const aw_skel_table_t *t, float frame, float out[2])
{
    static float world[AW_SKEL_MAX_BONES][3][4];   /* 3 KB: not on the stack */
    int root = AW_CorpseRestRoot(t);
    if (root < 0)
        return 0;
    AW_SkelPose(t, frame, world);
    out[0] = world[root][0][3];
    out[1] = world[root][1][3];
    return 1;
}
