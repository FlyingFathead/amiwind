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

static float world[AW_SKEL_MAX_BONES][3][4];   /* 3 KB: not on the stack */

int AW_CorpseRestRootAt(const aw_skel_table_t *t, float frame, float out[2])
{
    int root = AW_CorpseRestRoot(t);
    if (root < 0)
        return 0;
    AW_SkelPose(t, frame, world);
    out[0] = world[root][0][3];
    out[1] = world[root][1][3];
    return 1;
}

/* CORPSE-SINKS-INTO-GROUND-70 seen again in v0.0.76-dev1: the lie along the ground (aw_corpse_rest.h) */
int AW_CorpseRestExtent(const aw_skel_table_t *t, float frame, float lo[2], float hi[2])
{
    int b, k, n;
    if (!t || t->bones <= 0)
        return 0;
    n = t->bones < AW_SKEL_MAX_BONES ? t->bones : AW_SKEL_MAX_BONES;
    AW_SkelPose(t, frame, world);
    for (k = 0; k < 2; k++)
        lo[k] = hi[k] = world[0][k][3];
    for (b = 1; b < n; b++)
        for (k = 0; k < 2; k++)
        {
            if (world[b][k][3] < lo[k])
                lo[k] = world[b][k][3];
            if (world[b][k][3] > hi[k])
                hi[k] = world[b][k][3];
        }
    return 1;
}

/* the ground under the point X Y (world) traced down from TOP to BOTTOM: 1 and *Z on walkable ground; 0 when the point
 * starts in solid (a wall, a rock over it), meets nothing or a face too steep to lie on */
static int ground_point(const aw_rest_world_t *w, float x, float y, float top, float bottom, float *z)
{
    static const float point[3] = {0, 0, 0};
    float start[3], end[3], at[3], normal[3], f;
    start[0] = end[0] = x;
    start[1] = end[1] = y;
    start[2] = top;
    end[2] = bottom;
    normal[0] = normal[1] = normal[2] = 0;
    if (w->sweep(w->ctx, start, point, point, end, &f, at, normal) || f >= 1 || normal[2] < AW_REST_WALKABLE)
        return 0;
    *z = at[2];
    return 1;
}

/* the 3 x 3 determinant of the rows A B C */
static double det3(const double a[3], const double b[3], const double c[3])
{
    return a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0]);
}

int AW_CorpseRestLie(const aw_rest_world_t *w, const float origin[3], const float travel[2], float cos_yaw,
                     float sin_yaw, const float lo[2], const float hi[2], const float mins[3], const float maxs[3],
                     aw_rest_lie_t *out)
{
    float px[AW_REST_LIE_SAMPLES], py[AW_REST_LIE_SAMPLES], pz[AW_REST_LIE_SAMPLES], rx, ry, ref, tall, gx, gy;
    double m[3][3], r[3], c[3], d, col[3][3];
    float fit = 0, over = 0, e;
    int i, j, k, n = 0;
    out->slope[0] = out->slope[1] = 0;
    out->walk_ground = origin[2] + mins[2] - AW_REST_CLEARANCE;
    out->ground = out->walk_ground;
    out->fit = 0;
    out->samples = 0;
    rx = origin[0] + travel[0];
    ry = origin[1] + travel[1];
    ref = out->walk_ground;
    tall = maxs[2] - mins[2];
    for (i = 0; i < AW_REST_LIE_SAMPLES; i++)
    {
        float mx, my, x, y, dx, dy, reach, top;
        if (i == 0)
            x = rx, y = ry;         /* the ground under the drawn root */
        else
        {
            j = (i - 1) % 3;
            k = (i - 1) / 3;
            mx = j == 0 ? lo[0] - AW_REST_LIE_PAD : j == 1 ? (lo[0] + hi[0]) * .5f : hi[0] + AW_REST_LIE_PAD;
            my = k == 0 ? lo[1] - AW_REST_LIE_PAD : k == 1 ? (lo[1] + hi[1]) * .5f : hi[1] + AW_REST_LIE_PAD;
            x = origin[0] + mx * cos_yaw - my * sin_yaw;
            y = origin[1] + mx * sin_yaw + my * cos_yaw;
        }
        dx = x - rx;
        dy = y - ry;
        /* as high and as deep as walkable ground can rise or fall that far from the root, the top no higher than the
         * box stood (inside it there is no ceiling) */
        reach = AW_REST_SLOPE_RISE * (float)sqrt(dx * dx + dy * dy) + AW_REST_GROUND_TEST;
        top = ref + (reach < tall ? reach : tall);
        if (ground_point(w, x, y, top, ref - reach, &pz[n]))
        {
            px[n] = dx;
            py[n] = dy;
            n++;
        }
    }
    out->samples = n;
    if (n < 4)
        return AW_LIE_FEW;
    /* least squares: z = c0 + c1 dx + c2 dy (Cramer's rule on the normal equations) */
    memset(m, 0, sizeof(m));
    memset(r, 0, sizeof(r));
    for (i = 0; i < n; i++)
    {
        double v[3];
        v[0] = 1; v[1] = px[i]; v[2] = py[i];
        for (j = 0; j < 3; j++)
        {
            for (k = 0; k < 3; k++)
                m[j][k] += v[j] * v[k];
            r[j] += v[j] * pz[i];
        }
    }
    d = det3(m[0], m[1], m[2]);
    if (!(d > 1e-6 * m[1][1] * m[2][2]) || !(m[1][1] > 0) || !(m[2][2] > 0))
        return AW_LIE_FEW;        /* the points on a line: no plane */
    for (k = 0; k < 3; k++)
    {
        memcpy(col, m, sizeof(col));
        for (j = 0; j < 3; j++)
            col[j][k] = r[j];
        c[k] = det3(col[0], col[1], col[2]) / d;
    }
    for (i = 0; i < n; i++)
    {
        e = pz[i] - (float)(c[0] + c[1] * px[i] + c[2] * py[i]);
        if ((float)fabs(e) > fit)
            fit = (float)fabs(e);
        if (e > over)
            over = e;
    }
    out->fit = fit;
    gx = (float)c[1];
    gy = (float)c[2];
    if (fit > AW_REST_LIE_FIT)
        return AW_LIE_UNEVEN;
    if (gx * gx + gy * gy > AW_REST_SLOPE_RISE * AW_REST_SLOPE_RISE)
        return AW_LIE_STEEP;
    if (gx * gx + gy * gy < AW_REST_LIE_FLAT * AW_REST_LIE_FLAT)
        return AW_LIE_FLAT;
    out->slope[0] = gx;
    out->slope[1] = gy;
    out->ground = (float)c[0] + AW_REST_LIE_LIFT * over;
    return AW_LIE_ALONG;
}

float AW_CorpseRestLieHeight(const float up[3], const float travel[2], float ground, const float mins[3])
{
    /* the floor plane through the origin rises -(up x dx + up y dy) / up z over a run dx dy: the origin lies that much
     * under the ground at the root's place */
    float rise = up[2] > 0.01f ? -(up[0] * travel[0] + up[1] * travel[1]) / up[2] : 0;
    return ground - rise - mins[2] + AW_REST_CLEARANCE;
}

float AW_CorpseRestWireAngle(float degrees, float *drawn)
{
    /* the nearest step of 360/256; whole degrees no fewer than the step's (integers only: no rounding instruction
     * the 68040 lacks) */
    int k = (int)(degrees * (256.0f / 360.0f) + (degrees < 0 ? -.5f : .5f)), a = k < 0 ? -k : k, d;
    if (a > 127)
        a = 127, k = k < 0 ? -127 : 127;
    d = (a * 360 + 255) / 256;
    if (drawn)
        *drawn = (float)k * (360.0f / 256.0f);
    return (float)(k < 0 ? -d : d);
}
