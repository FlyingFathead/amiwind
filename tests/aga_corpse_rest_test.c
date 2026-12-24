/* SPDX-License-Identifier: GPL-2.0-or-later
 * CORPSE-SINKS-INTO-GROUND-70: where a dead body rests (aw_corpse_rest_rules.c), on the tables the builder writes
 * (tests/test_corpse_rest.py: a humanoid table whose root is its first bone and a creature table whose root sits under
 * the file's own root node, each with a death that falls 88 original units back, as the humanoid death1 does) and in a
 * small world of solid boxes, sloped half-spaces and water. Every result is printed; the Python side checks them.
 *
 * Usage: aga_corpse_rest_test HUMANOID.awsk CREATURE.awsk */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_corpse_rest.h"

static unsigned char *read_file(const char *path, long *size)
{
    FILE *f = fopen(path, "rb");
    unsigned char *data;
    if (!f)
        return NULL;
    fseek(f, 0, SEEK_END);
    *size = ftell(f);
    fseek(f, 0, SEEK_SET);
    data = (unsigned char *)malloc((size_t)*size);
    if (!data || fread(data, 1, (size_t)*size, f) != (size_t)*size)
        exit(2);
    fclose(f);
    return data;
}

/* the world: solid boxes, solid half-spaces below a plane (n . p < d), liquid boxes */
typedef struct {float lo[3], hi[3];} box_t;
typedef struct {float n[3], d;} plane_t;
static box_t solids[4], liquids[2];
static plane_t planes[2];
static int nsolids, nliquids, nplanes;
static unsigned long sweeps;

static void clear_world(void) {nsolids = nliquids = nplanes = 0;}
static void solid(float x0, float y0, float z0, float x1, float y1, float z1)
{
    box_t *b = &solids[nsolids++];
    b->lo[0] = x0; b->lo[1] = y0; b->lo[2] = z0; b->hi[0] = x1; b->hi[1] = y1; b->hi[2] = z1;
}
/* ground z = gx * x + gy * y + z0, solid below */
static void ground(float gx, float gy, float z0)
{
    plane_t *p = &planes[nplanes++];
    float l = (float)sqrt(gx * gx + gy * gy + 1);
    p->n[0] = -gx / l; p->n[1] = -gy / l; p->n[2] = 1 / l; p->d = z0 / l;
}

#define EPS 0.03125f
static int sweep(void *ctx, const float start[3], const float mins[3], const float maxs[3], const float end[3],
                 float *fraction, float endpos[3], float normal[3])
{
    float best = 1, len, d[3], bn[3] = {0, 0, 0};
    int i, k, solid_start = 0;
    (void)ctx;
    sweeps++;
    for (k = 0; k < 3; k++)
        d[k] = end[k] - start[k];
    len = (float)sqrt(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]);
    for (i = 0; i < nplanes; i++)
    {
        const plane_t *p = &planes[i];
        float m = 0, a, b, t;
        for (k = 0; k < 3; k++)
            m += p->n[k] > 0 ? mins[k] * p->n[k] : maxs[k] * p->n[k];
        a = p->n[0] * start[0] + p->n[1] * start[1] + p->n[2] * start[2] + m - p->d;
        b = p->n[0] * end[0] + p->n[1] * end[1] + p->n[2] * end[2] + m - p->d;
        if (a < -0.001f)
            solid_start = 1;
        else if (b < 0 && a - b > 0)
        {
            t = a / (a - b);
            if (t < best)
            {
                best = t;
                for (k = 0; k < 3; k++)
                    bn[k] = p->n[k];
            }
        }
    }
    for (i = 0; i < nsolids; i++)
    {
        /* the solid grown by the moving box, against the segment (slabs) */
        float lo[3], hi[3], t0 = -1e30f, t1 = 1e30f, en[3] = {0, 0, 0}, inside = 1;
        for (k = 0; k < 3; k++)
        {
            lo[k] = solids[i].lo[k] - maxs[k];
            hi[k] = solids[i].hi[k] - mins[k];
            if (!(start[k] > lo[k] + 0.001f && start[k] < hi[k] - 0.001f))
                inside = 0;
        }
        if (inside)
        {
            solid_start = 1;
            continue;
        }
        for (k = 0; k < 3; k++)
        {
            if (fabs(d[k]) < 1e-9)
            {
                if (start[k] <= lo[k] || start[k] >= hi[k])
                    t0 = 2;
                continue;
            }
            {
                float ta = (lo[k] - start[k]) / d[k], tb = (hi[k] - start[k]) / d[k], s = -1;
                if (ta > tb)
                {
                    float x = ta; ta = tb; tb = x; s = 1;
                }
                if (ta > t0)
                {
                    t0 = ta;
                    en[0] = en[1] = en[2] = 0;
                    en[k] = s;
                }
                if (tb < t1)
                    t1 = tb;
            }
        }
        if (t0 <= t1 && t0 >= 0 && t0 < best)
        {
            best = t0;
            for (k = 0; k < 3; k++)
                bn[k] = en[k];
        }
    }
    if (best < 1 && len > 0)
        best = best - EPS / len > 0 ? best - EPS / len : 0;
    *fraction = best;
    for (k = 0; k < 3; k++)
    {
        endpos[k] = start[k] + d[k] * best;
        normal[k] = bn[k];
    }
    return solid_start;
}
static int liquid(void *ctx, const float p[3])
{
    int i, k, in;
    (void)ctx;
    for (i = 0; i < nliquids; i++)
    {
        for (in = 1, k = 0; k < 3; k++)
            if (!(p[k] >= liquids[i].lo[k] && p[k] <= liquids[i].hi[k]))
                in = 0;
        if (in)
            return 1;
    }
    return 0;
}

static const float mins[3] = {-7.32f, -7.12f, 0}, maxs[3] = {7.32f, 7.12f, 33.25f};
static aw_rest_world_t world = {sweep, liquid, NULL};

/* the engine turns by its own Q_CosRad and Q_SinRad; the host's cos and sin here */
static void turn(float yaw, const float model[2], float out[2])
{
    double a = yaw * (3.14159265358979323846 / 180.0);
    AW_CorpseRestTurn((float)cos(a), (float)sin(a), model, out);
}

static void walk(const char *name, const float base[3], const float travel[2])
{
    float out[3], walked = -1;
    int kind;
    sweeps = 0;
    kind = AW_CorpseRestWalk(&world, base, mins, maxs, travel, out, &walked);
    printf("walk %s kind %d out %.3f %.3f %.3f walked %.3f sweeps %lu\n", name, kind, (double)out[0], (double)out[1],
           (double)out[2], (double)walked, sweeps);
}

/* ACTOR-KNOCKOUT-DRAWN-AWAY-71: a knocked actor's walk, and where it stands up (PLACE) */
static void knock(const char *name, const float base[3], const float travel[2])
{
    float out[3], place[3], walked = -1;
    int kind;
    sweeps = 0;
    kind = AW_CorpseRestWalkTo(&world, base, mins, maxs, travel, out, &walked, place);
    printf("knock %s kind %d out %.3f %.3f %.3f place %.3f %.3f %.3f sweeps %lu\n", name, kind, (double)out[0],
           (double)out[1], (double)out[2], (double)place[0], (double)place[1], (double)place[2], sweeps);
}

/* CORPSE-SINKS-INTO-GROUND-70 seen again in v0.0.76-dev1: the lie along the ground, as aw_corpse_rest.c lay does it
 * (the engine's AngleVectors and Q_atan2 here the host's): the walk from BASE, then the plane under the footprint LO HI
 * (model axes), the pitch and roll as far as T of the death has played, whole steps of the network's angles, and the
 * origin's height so the floor plane passes through the plane's height under the root. Printed: the lie's kind, its
 * numbers, the angles drawn and the origin; the Python side places a lying body with them. */
static void drawn_up(const float angles[3], float up[3])
{
    double p = -angles[0] * (3.14159265358979323846 / 180.0), y = angles[1] * (3.14159265358979323846 / 180.0),
           r = angles[2] * (3.14159265358979323846 / 180.0);
    up[0] = (float)(cos(r) * sin(p) * cos(y) + sin(r) * sin(y));
    up[1] = (float)(cos(r) * sin(p) * sin(y) - sin(r) * cos(y));
    up[2] = (float)(cos(r) * cos(p));
}
static void lie(const char *name, const float base[3], float yaw, const float travel[2], const float lo[2],
                const float hi[2], float t)
{
    float out[3], angles[3], up[3], a, b, c = (float)cos(yaw * 3.14159265358979323846 / 180.0),
          s = (float)sin(yaw * 3.14159265358979323846 / 180.0), walk_z, pitch = 0, roll = 0;
    aw_rest_lie_t plane;
    int kind, k;
    sweeps = 0;
    kind = AW_CorpseRestWalk(&world, base, mins, maxs, travel, out, NULL);
    walk_z = out[2];
    angles[0] = angles[2] = 0;
    angles[1] = yaw;
    k = AW_CorpseRestLie(&world, out, travel, c, s, lo, hi, mins, maxs, &plane);
    if (k == AW_LIE_ALONG)
    {
        a = t * (plane.slope[0] * c + plane.slope[1] * s);
        b = t * (plane.slope[1] * c - plane.slope[0] * s);
        pitch = AW_CorpseRestWireAngle((float)(atan2(a, 1) * 180.0 / 3.14159265358979323846), &angles[0]);
        roll = AW_CorpseRestWireAngle((float)(atan2(b, sqrt(1 + a * a)) * 180.0 / 3.14159265358979323846), &angles[2]);
        drawn_up(angles, up);
        out[2] = AW_CorpseRestLieHeight(up, travel, plane.walk_ground + t * (plane.ground - plane.walk_ground), mins);
    }
    printf("lie %s walk %d kind %d samples %d fit %.4f slope %.5f %.5f ground %.4f walk_ground %.4f walk_z %.4f "
           "pitch %.4f roll %.4f kept %.1f %.1f origin %.4f %.4f %.4f sweeps %lu\n", name, kind, k, plane.samples,
           (double)plane.fit, (double)plane.slope[0], (double)plane.slope[1], (double)plane.ground,
           (double)plane.walk_ground, (double)walk_z, (double)angles[0], (double)angles[2], (double)pitch,
           (double)roll, (double)out[0], (double)out[1], (double)out[2], sweeps);
}

int main(int argc, char **argv)
{
    aw_skel_table_t human, creature;
    unsigned char *h, *c;
    long hs, cs;
    float at[2], model[2], travel[2], base[3] = {0, 0, 0}, g;
    int k;
    if (argc < 3 || !(h = read_file(argv[1], &hs)) || !(c = read_file(argv[2], &cs)))
    {
        printf("no tables\n");
        return 2;
    }
    if (!AW_SkelParse(h, hs, &human) || !AW_SkelParse(c, cs, &creature))
    {
        printf("parse failed\n");
        return 1;
    }
    /* the accumulation root: the first bone that moves */
    printf("root human %d creature %d\n", AW_CorpseRestRoot(&human), AW_CorpseRestRoot(&creature));
    /* where the root is drawn: standing, and at the death's last frame (frames 3 .. 16, the death 3 .. 16) */
    for (k = 0; k < 2; k++)
    {
        const aw_skel_table_t *t = k ? &creature : &human;
        AW_CorpseRestRootAt(t, 0, at);
        printf("%s idle %.3f %.3f", k ? "creature" : "human", (double)at[0], (double)at[1]);
        AW_CorpseRestRootAt(t, 16, at);
        printf(" death-end %.3f %.3f", (double)at[0], (double)at[1]);
        AW_CorpseRestRootAt(t, 9.5f, at);
        printf(" death-mid %.3f %.3f\n", (double)at[0], (double)at[1]);
    }
    /* turned by the yaw: 0 keeps it, 90 turns x into y */
    model[0] = 3; model[1] = -22;
    turn(0, model, travel);
    printf("turn yaw0 %.3f %.3f", (double)travel[0], (double)travel[1]);
    turn(90, model, travel);
    printf(" yaw90 %.3f %.3f\n", (double)travel[0], (double)travel[1]);

    /* the humanoid's death-end root in map units (the actor's scale 0.25), at yaw 0 */
    AW_CorpseRestRootAt(&human, 16, at);
    model[0] = at[0] * 0.25f; model[1] = at[1] * 0.25f;
    turn(0, model, travel);
    printf("travel %.3f %.3f\n", (double)travel[0], (double)travel[1]);

    /* A flat ground: the body where it fell, a quarter unit over the ground */
    clear_world(); ground(0, 0, 0);
    walk("flat", base, travel);
    /* B the maintainer's slope: the ground rises 7.4 units over the 22 the body falls (cell -2 -6, the assassin) */
    g = 7.4f / 22.0f;
    clear_world(); ground(g * travel[0] / (float)sqrt(travel[0] * travel[0] + travel[1] * travel[1]),
                          g * travel[1] / (float)sqrt(travel[0] * travel[0] + travel[1] * travel[1]), 0);
    walk("uphill", base, travel);
    /* C the same slope falling away */
    clear_world(); ground(-g * travel[0] / (float)sqrt(travel[0] * travel[0] + travel[1] * travel[1]),
                          -g * travel[1] / (float)sqrt(travel[0] * travel[0] + travel[1] * travel[1]), 0);
    walk("downhill", base, travel);
    /* D a wall behind: its face 10 units back (y -10) */
    clear_world(); ground(0, 0, 0); solid(-100, -100, -1, 100, -10, 100);
    walk("wall", base, travel);
    /* E a ledge 5 units back, the ground 20 below beyond it */
    clear_world(); solid(-100, -5, -100, 100, 100, 0); solid(-100, -100, -100, 100, -5, -20);
    walk("ledge", base, travel);
    /* F water 12 units back: the walk ends at its edge; a body that died in it stays */
    clear_world(); ground(0, 0, 0); liquids[0].lo[0] = -100; liquids[0].lo[1] = -100; liquids[0].lo[2] = -50;
    liquids[0].hi[0] = 100; liquids[0].hi[1] = -12; liquids[0].hi[2] = 2; nliquids = 1;
    walk("water-edge", base, travel);
    {float in[3] = {0, -30, 0}; walk("in-water", in, travel);}
    /* G a body 3 units into the ground (the spawn's floor snap stands an actor on a slope by its middle): taken up out of
     * it and rested; a body inside solid all round: left as it is */
    clear_world(); ground(0, 0, 0);
    {float under[3] = {0, 0, -3}; walk("embedded", under, travel);}
    clear_world(); solid(-50, -50, -50, 50, 50, 100);
    walk("stuck", base, travel);
    clear_world(); ground(0, 0, 0);
    /* H no travel (the standing root): left as it is */
    {float none[2] = {0.1f, 0.2f}; walk("still", base, none);}
    /* I no world at all: no ground, left as it is */
    clear_world();
    walk("void", base, travel);
    /* J the creature's death on the maintainer's slope, its root under the file's own root node */
    AW_CorpseRestRootAt(&creature, 16, at);
    model[0] = at[0] * 0.25f; model[1] = at[1] * 0.25f;
    turn(90, model, travel);
    printf("creature-travel %.3f %.3f\n", (double)travel[0], (double)travel[1]);
    clear_world(); ground(g * travel[0] / (float)sqrt(travel[0] * travel[0] + travel[1] * travel[1]),
                          g * travel[1] / (float)sqrt(travel[0] * travel[0] + travel[1] * travel[1]), 0);
    walk("creature-uphill", base, travel);
    /* K the v0.0.71-dev2 session on the maintainer's slope (cell -2 -6): the assassin's drawn root 24.1 14.1 behind
     * where it fell, the ground under it 8.12 higher (the engine's point trace), and under the box's uphill corner
     * something higher still (the LAND there lifts the box 3.6; the engine's box floor stood 7.28 over the ground under
     * the root): a stone under that corner, not under the root, its top 7.25 over the ground under the root */
    {
        float t2[2] = {-24.1f, -14.1f}, l, ux, uy, gs, rx, ry, gr;
        l = (float)sqrt(t2[0] * t2[0] + t2[1] * t2[1]);
        ux = t2[0] / l; uy = t2[1] / l;
        gs = 8.12f / l;
        rx = t2[0]; ry = t2[1];
        gr = gs * l;
        clear_world(); ground(gs * ux, gs * uy, 0);
        solid(rx + mins[0] - 3, ry + mins[1] - 3, -100, rx - 4.5f, ry - 4.5f, gr + 7.25f);
        printf("stone-ground %.3f\n", (double)gr);
        walk("stone", base, t2);
    }
    /* L a gap narrower than the box across the humanoid's fall, under its root (6 wide, 20 deep): the box bridges it,
     * the body keeps the box's height */
    AW_CorpseRestRootAt(&human, 16, at);
    model[0] = at[0] * 0.25f; model[1] = at[1] * 0.25f;
    turn(0, model, travel);
    clear_world();
    solid(-100, -100, -100, 100, travel[1] - 3, 0);
    solid(-100, travel[1] + 3, -100, 100, 100, 0);
    solid(-100, -100, -100, 100, 100, -20);
    walk("gap", base, travel);
    /* ACTOR-KNOCKOUT-DRAWN-AWAY-71: the humanoid knockout's end (v0.0.71-dev5 humanoid.awsk, frames 828 to 854: the root
     * 39.1 back and 61.5 aside of where the group starts, original units), at yaw 0 in map units */
    {
        float kt[2] = {-9.78f, 15.38f}, l = (float)sqrt(kt[0] * kt[0] + kt[1] * kt[1]), none[2] = {0.1f, 0.2f};
        /* M flat ground: it lies where it was knocked and stands up at its drawn root's place */
        clear_world(); ground(0, 0, 0);
        knock("flat", base, kt);
        /* N the maintainer's slope rising the way it falls: it lies on the ground under its root; it stands where its
         * standing box rests there (on its uphill corner, as every standing actor) */
        clear_world(); ground(g * kt[0] / l, g * kt[1] / l, 0);
        knock("uphill", base, kt);
        /* O a wall 10 units on the way it falls (y 10): it stands up at the wall, its body drawn there */
        clear_world(); ground(0, 0, 0); solid(-100, 10, -1, 100, 100, 100);
        knock("wall", base, kt);
        /* P no travel: it stands up where it was knocked */
        knock("still", base, none);
        /* Q knocked in water: the water's rule, it stays */
        clear_world(); ground(0, 0, -40); liquids[0].lo[0] = -100; liquids[0].lo[1] = -100; liquids[0].lo[2] = -50;
        liquids[0].hi[0] = 100; liquids[0].hi[1] = 100; liquids[0].hi[2] = 2; nliquids = 1;
        knock("water", base, kt);
    }
    /* CORPSE-SINKS-INTO-GROUND-70 seen again in v0.0.76-dev1. R the pose's footprint: the posed bones' x y box (the
     * humanoid's root and its child at the death's end; the creature's file root node at the origin and its root) */
    {
        float lo[2], hi[2];
        for (k = 0; k < 2; k++)
        {
            AW_CorpseRestExtent(k ? &creature : &human, 16, lo, hi);
            printf("extent %s %.3f %.3f %.3f %.3f\n", k ? "creature" : "human", (double)lo[0], (double)lo[1],
                   (double)hi[0], (double)hi[1]);
        }
    }
    /* S the network's angles: what is kept, and what arrives (common.c MSG_WriteAngle then MSG_ReadAngle) */
    {
        static const float deg[] = {0, 0.6f, 0.8f, 2.9f, 10.0f, 16.9f, 17.7f, 20.0f, 45.0f, -0.8f, -2.9f, -17.7f, -45.0f};
        for (k = 0; k < (int)(sizeof(deg) / sizeof(deg[0])); k++)
        {
            float drawn, kept = AW_CorpseRestWireAngle(deg[k], &drawn);
            float sent = (float)(signed char)((((int)kept * 256 / 360) & 255)) * (360.0f / 256.0f);
            float before = (float)(signed char)((((int)deg[k] * 256 / 360) & 255)) * (360.0f / 256.0f);
            printf("wire %.2f kept %.1f drawn %.5f sent %.5f before %.5f\n", (double)deg[k], (double)kept,
                   (double)drawn, (double)sent, (double)before);
        }
    }
    /* T the lie on the slopes of the reports, the humanoid's death-end travel and a lying body's
     * footprint (model axes, map units: from beside the origin to past the root, a shoulder's width each side) */
    {
        float lo[2] = {-12, -36}, hi[2] = {15, 2}, tr[2], m2[2];
        static const struct {const char *name; float gx, gy, yaw, t;} slopes[] = {
            {"flat", 0, 0, 0, 1},
            {"report-spot-0", 0.062f, 0.312f, 0, 1},          /* the reported spot (cell 0 -9): 17.7 degrees */
            {"report-spot-135", 0.062f, 0.312f, 135, 1},
            {"report-spot-250", 0.062f, 0.312f, 250, 1},
            {"report-spot-half", 0.062f, 0.312f, 0, .5f},     /* halfway through the fall */
            {"report-spot-start", 0.062f, 0.312f, 0, 0},      /* the fall's first frame: upright */
            {"november-0", -0.312f, -0.188f, 0, 1},          /* the first report's slope (cell -2 -6): 20 degrees */
            {"november-200", -0.312f, -0.188f, 200, 1},
            {"body-place-0", 0.125f, 0.125f, 0, 1},                /* the body's own place: 10 degrees */
        };
        AW_CorpseRestRootAt(&human, 16, at);
        m2[0] = at[0] * 0.25f; m2[1] = at[1] * 0.25f;
        for (k = 0; k < (int)(sizeof(slopes) / sizeof(slopes[0])); k++)
        {
            turn(slopes[k].yaw, m2, tr);
            clear_world(); ground(slopes[k].gx, slopes[k].gy, 0);
            lie(slopes[k].name, base, slopes[k].yaw, tr, lo, hi, slopes[k].t);
        }
        turn(0, m2, tr);
        /* steeper than a body lies on (50 degrees): level; the walk cannot climb it, so the lie is asked where it stops */
        clear_world(); ground(1.2f, 0, 0);
        lie("steep", base, 90, tr, lo, hi, 1);
        /* a rock 10 high under one corner of the footprint (not on the walk's way): the ground is no plane, level */
        clear_world(); ground(0, 0, 0); solid(-20, -44, -100, -10, -32, 10);
        lie("rock", base, 0, tr, lo, hi, 1);
        /* a step 6 high under the far half (the root on it): within AW_REST_LIE_FIT, laid across it along the plane */
        clear_world(); ground(0, 0, 0); solid(-100, -100, -100, 100, -20, 6);
        lie("step", base, 0, tr, lo, hi, 1);
        /* a ledge's edge: ground only under a narrow strip along the travel (4 wide): the corners find nothing */
        clear_world(); solid(-2, -100, -100, 2, 100, 0);
        lie("strip", base, 0, tr, lo, hi, 1);
    }
    free(h);
    free(c);
    printf("rest ok\n");
    return 0;
}
