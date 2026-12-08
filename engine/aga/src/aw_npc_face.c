/* SPDX-License-Identifier: GPL-2.0-or-later
 * A character-creation person drawn from parts: its frames on the parts' table and its face (aw_npc_face.h). */
#include "aw_npc_face.h"
#include <string.h>

#define VERT_BYTES 16                   /* aw_skel.h AW_SKEL_VERT_BYTES */
#define NO_BONE 255                     /* aw_skel.h AW_SKEL_NONE */

static int i16(const unsigned char *p) {int v = (int)p[0] << 8 | p[1]; return v >= 32768 ? v - 65536 : v;}
/* v rounded to the nearest integer, clamped to 0..255, as aw_skel.c byte_of (no float-to-integer conversion: the 68040
 * has no FINTRZ) */
static int byte_of(float v)
{
    union {float f; unsigned int u;} m;
    if (!(v > 0))
        return 0;
    if (v >= 255)
        return 255;
    m.f = v + 12582912.0f;
    return (int)(m.u & 0x3FFFFF);
}
/* the same, clamped to 0..65535: the 16-bit grid (aw_skel.c word_of) */
static int word_of(float v)
{
    union {float f; unsigned int u;} m;
    if (!(v > 0))
        return 0;
    if (v >= 65535)
        return 65535;
    m.f = v + 12582912.0f;
    return (int)(m.u & 0x3FFFFF);
}

int AW_FaceLevel(int np_frame)
{
    return np_frame > AW_FACE_SHUT && np_frame <= AW_FACE_SHUT + AW_FACE_LEVELS ? np_frame - AW_FACE_SHUT : 0;
}

int AW_FaceTableFrame(int np_frame, int idle_first, int idle_last, int walk_first, int walk_last)
{
    if (np_frame >= 0 && np_frame < 8)
        return idle_first < 0 || idle_last < idle_first ? -1 : idle_first + (np_frame * (idle_last - idle_first) + 4) / 8;
    if (np_frame >= AW_FACE_SHUT && np_frame <= AW_FACE_SHUT + AW_FACE_LEVELS)
        return idle_first < 0 ? -1 : idle_first;
    if (np_frame >= 13 && np_frame < AW_FACE_NP_FRAMES)
        return walk_first < 0 || walk_last < walk_first ? -1 :
               walk_first + ((np_frame - 13) * (walk_last - walk_first) + 4) / 8;
    return -1;
}

int AW_FaceSource(const unsigned char *const frames[1 + AW_FACE_LEVELS], int nv, const float scale[3],
                  const float origin[3], aw_face_source_t *out)
{
    int v, l, k, any = 0, lo[3] = {255, 255, 255}, hi[3] = {0, 0, 0}, r[3];
    memset(out, 0, sizeof(*out));
    for (k = 0; k < 3; k++) {out->scale[k] = scale[k]; out->origin[k] = origin[k];}
    if (nv <= 0)
        return 0;
    /* the box of the vertices that move */
    for (v = 0; v < nv; v++) {
        const unsigned char *s = frames[0] + 4 * v;
        int moves = 0;
        for (l = 1; l <= AW_FACE_LEVELS && !moves; l++)
            for (k = 0; k < 3; k++)
                if (frames[l][4 * v + k] != s[k]) moves = 1;
        if (!moves)
            continue;
        any = 1;
        for (k = 0; k < 3; k++) {
            if (s[k] < lo[k]) lo[k] = s[k];
            if (s[k] > hi[k]) hi[k] = s[k];
        }
    }
    if (!any)
        return 0;
    /* and AW_FACE_RADIUS around it, in the model's steps */
    for (k = 0; k < 3; k++)
        r[k] = scale[k] > 0 ? (int)(AW_FACE_RADIUS / scale[k]) + 1 : 255;
    for (v = 0; v < nv; v++) {
        const unsigned char *s = frames[0] + 4 * v;
        for (k = 0; k < 3; k++)
            if (s[k] + r[k] < lo[k] || s[k] > hi[k] + r[k]) break;
        if (k < 3)
            continue;
        if (out->n >= AW_FACE_SOURCE) {out->n = 0; return 0;}
        for (k = 0; k < 3; k++)
            out->pos[out->n][k] = s[k];
        for (l = 0; l < AW_FACE_LEVELS; l++)
            for (k = 0; k < 3; k++) {
                int d = (int)frames[1 + l][4 * v + k] - s[k];
                out->d[out->n][l][k] = (signed char)(d > 127 ? 127 : d < -127 ? -127 : d);
            }
        out->n++;
    }
    return out->n;
}

/* POSED: bytes (WIDE 0, 4 a vertex) or unsigned shorts (WIDE 1, 4 a vertex, AW_FACE_WIDE_STEPS a byte step) */
static int face_transfer(const aw_face_source_t *src, const void *posed, int wide, int nv, const float scale[3],
                         const float origin[3], const float actor[3], aw_face_t *out)
{
    float lo[3], hi[3], at[3], to_body[3], r2 = AW_FACE_RADIUS * AW_FACE_RADIUS;
    const unsigned char *pb = (const unsigned char *)posed;
    const unsigned short *pw = (const unsigned short *)posed;
    int v, j, k, l;
    memset(out, 0, sizeof(*out));
    if (!src || src->n <= 0 || nv <= 0)
        return 0;
    for (k = 0; k < 3; k++) {
        lo[k] = 1e9f; hi[k] = -1e9f;
        if (!(scale[k] > 0) || !(actor[k] > 0))
            return 0;
        /* an np_ offset (its steps) in the body's steps: through the model space, the body drawn at ACTOR */
        to_body[k] = src->scale[k] / (actor[k] * scale[k]);
    }
    for (j = 0; j < src->n; j++)
        for (k = 0; k < 3; k++) {
            float p = src->origin[k] + src->pos[j][k] * src->scale[k];
            if (p - AW_FACE_RADIUS < lo[k]) lo[k] = p - AW_FACE_RADIUS;
            if (p + AW_FACE_RADIUS > hi[k]) hi[k] = p + AW_FACE_RADIUS;
        }
    for (v = 0; v < nv && out->n < AW_FACE_MAX; v++) {
        float sum = 0, acc[AW_FACE_LEVELS][3], big = 0;
        /* the body's vertex where the np_ model is drawn: its model space at the copy's scale */
        for (k = 0; k < 3; k++) {
            float step = wide ? pw[4 * v + k] * (1.0f / AW_FACE_WIDE_STEPS) : (float)pb[4 * v + k];
            at[k] = (origin[k] + step * scale[k]) * actor[k];
            if (at[k] < lo[k] || at[k] > hi[k]) break;
        }
        if (k < 3)
            continue;
        memset(acc, 0, sizeof(acc));
        for (j = 0; j < src->n; j++) {
            float d[3], d2, w;
            for (k = 0; k < 3; k++) {
                d[k] = src->origin[k] + src->pos[j][k] * src->scale[k] - at[k];
                if (d[k] > AW_FACE_RADIUS || d[k] < -AW_FACE_RADIUS) break;
            }
            if (k < 3)
                continue;
            d2 = d[0] * d[0] + d[1] * d[1] + d[2] * d[2];
            if (d2 > r2)
                continue;
            w = 1.0f / (d2 + 1e-4f); sum += w;
            for (l = 0; l < AW_FACE_LEVELS; l++)
                for (k = 0; k < 3; k++)
                    acc[l][k] += w * (float)src->d[j][l][k];
        }
        if (sum <= 0)
            continue;
        for (l = 0; l < AW_FACE_LEVELS; l++)
            for (k = 0; k < 3; k++) {
                acc[l][k] = acc[l][k] / sum * to_body[k];
                if (acc[l][k] > big) big = acc[l][k];
                if (-acc[l][k] > big) big = -acc[l][k];
            }
        if (big < 1.0f / AW_FACE_OFF_UNITS)
            continue;
        out->index[out->n] = (unsigned short)v;
        for (l = 0; l < AW_FACE_LEVELS; l++)
            for (k = 0; k < 3; k++) {
                float o = acc[l][k] * AW_FACE_OFF_UNITS;
                out->off[out->n][l][k] = (short)(o > 32767 ? 32767 : o < -32767 ? -32767 : o);
            }
        out->n++;
    }
    return out->n;
}

int AW_FaceTransfer(const aw_face_source_t *src, const unsigned char *posed, int nv, const float scale[3],
                    const float origin[3], const float actor[3], aw_face_t *out)
{
    return face_transfer(src, posed, 0, nv, scale, origin, actor, out);
}

int AW_FaceTransfer16(const aw_face_source_t *src, const unsigned short *posed, int nv, const float scale[3],
                      const float origin[3], const float actor[3], aw_face_t *out)
{
    return face_transfer(src, posed, 1, nv, scale, origin, actor, out);
}

/* OUT: bytes (WIDE 0) or unsigned shorts (WIDE 1), 4 a vertex */
static int face_apply(const aw_face_t *face, int level, const unsigned char *verts, float rest_scale,
                      const float world[][3][4], const float origin[3], const float step[3], void *out, int wide)
{
    int i, k, b0, b1;
    float inv[3], a[3], b[3], in[3], unit = 1.0f / AW_FACE_OFF_UNITS, w;
    if (!face || level < 1 || level > AW_FACE_LEVELS)
        return 0;
    for (k = 0; k < 3; k++)
        inv[k] = 1.0f / step[k];
    for (i = 0; i < face->n; i++) {
        const unsigned char *p = verts + (long)face->index[i] * VERT_BYTES;
        const short *o = face->off[i][level - 1];
        unsigned char *q = (unsigned char *)out + 4 * (long)face->index[i];
        unsigned short *qw = (unsigned short *)out + 4 * (long)face->index[i];
        b0 = p[0];
        b1 = p[1] != NO_BONE && p[2] ? p[1] : -1;
        for (k = 0; k < 3; k++)
            in[k] = (float)i16(p + 4 + 2 * k) * rest_scale;
        for (k = 0; k < 3; k++)
            a[k] = world[b0][k][0] * in[0] + world[b0][k][1] * in[1] + world[b0][k][2] * in[2] + world[b0][k][3];
        if (b1 >= 0) {
            w = (float)p[2] * (1.0f / 255.0f);
            for (k = 0; k < 3; k++)
                in[k] = (float)i16(p + 10 + 2 * k) * rest_scale;
            for (k = 0; k < 3; k++) {
                b[k] = world[b1][k][0] * in[0] + world[b1][k][1] * in[1] + world[b1][k][2] * in[2] + world[b1][k][3];
                a[k] += (b[k] - a[k]) * w;
            }
        }
        if (wide)
            for (k = 0; k < 3; k++)
                qw[k] = (unsigned short)word_of(((a[k] - origin[k]) * inv[k] + o[k] * unit) * AW_FACE_WIDE_STEPS);
        else
            for (k = 0; k < 3; k++)
                q[k] = (unsigned char)byte_of((a[k] - origin[k]) * inv[k] + o[k] * unit);
    }
    return face->n;
}

int AW_FaceApply(const aw_face_t *face, int level, const unsigned char *verts, float rest_scale,
                 const float world[][3][4], const float origin[3], const float step[3], unsigned char *out)
{
    return face_apply(face, level, verts, rest_scale, world, origin, step, out, 0);
}

int AW_FaceApply16(const aw_face_t *face, int level, const unsigned char *verts, float rest_scale,
                   const float world[][3][4], const float origin[3], const float step[3], unsigned short *out)
{
    return face_apply(face, level, verts, rest_scale, world, origin, step, out, 1);
}
