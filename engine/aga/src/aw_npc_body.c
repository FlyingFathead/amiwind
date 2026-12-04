/* SPDX-License-Identifier: GPL-2.0-or-later
 * A body drawn from parts once what it wears changes: the composer, the worn set and the bodies' set (aw_npc_body.h).
 * Pure C: the engine (aw_npc_parts.c) and the native tests (tests/aga_npc_body_test.c) build this same file. */
#include "aw_npc_body.h"
#include "aw_skel.h"
#include "aw_tryalloc.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* the model file (Quake's MDL) is little-endian, the skeletal block big-endian: read and written byte by byte, so the
 * same code runs on the Amiga and on the host test */
static long le32(const unsigned char *p)
{
    return (long)((unsigned long)p[0] | (unsigned long)p[1] << 8 | (unsigned long)p[2] << 16 | (unsigned long)p[3] << 24);
}
static float lef(const unsigned char *p)
{
    union {uint32_t u; float f;} v;
    v.u = (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
    return v.f;
}
static unsigned be16(const unsigned char *p) {return (unsigned)p[0] << 8 | p[1];}
static int sbe16(const unsigned char *p) {int v = (int)be16(p); return v >= 32768 ? v - 65536 : v;}
static unsigned long be32(const unsigned char *p)
{
    return (unsigned long)p[0] << 24 | (unsigned long)p[1] << 16 | (unsigned long)p[2] << 8 | (unsigned long)p[3];
}
static float bef(const unsigned char *p)
{
    union {uint32_t u; float f;} v;
    v.u = (uint32_t)be32(p);
    return v.f;
}
static unsigned char *put_le32(unsigned char *p, long v)
{
    unsigned long u = (unsigned long)v;
    p[0] = (unsigned char)u; p[1] = (unsigned char)(u >> 8); p[2] = (unsigned char)(u >> 16); p[3] = (unsigned char)(u >> 24);
    return p + 4;
}
static unsigned char *put_lef(unsigned char *p, float f)
{
    union {uint32_t u; float f;} v;
    v.f = f;
    return put_le32(p, (long)v.u);
}
static unsigned char *put_be16(unsigned char *p, unsigned v) {p[0] = (unsigned char)(v >> 8); p[1] = (unsigned char)v; return p + 2;}
static unsigned char *put_be32(unsigned char *p, unsigned long v)
{
    p[0] = (unsigned char)(v >> 24); p[1] = (unsigned char)(v >> 16); p[2] = (unsigned char)(v >> 8); p[3] = (unsigned char)v;
    return p + 4;
}
static unsigned char *put_bef(unsigned char *p, float f)
{
    union {uint32_t u; float f;} v;
    v.f = f;
    return put_be32(p, (unsigned long)v.u);
}
/* rounded to the nearest integer, halves away from zero (no math library) */
static long round_of(float x) {return x >= 0 ? (long)(x + 0.5f) : -(long)(-x + 0.5f);}

#define HEAD 84                          /* mdl_t on disk */
#define BLOCK_HEAD 76                    /* aw_skel.h AW_SKEL_BLOCK_HEAD */
#define VERT_BYTES 16                    /* aw_skel.h AW_SKEL_VERT_BYTES */
#define TABLE_NAME 32
#define FRAME_HEAD 28                    /* type, bboxmin, bboxmax, name[16] */
#define MAX_VERTS (3 * AW_BODY_FACES)

typedef struct {
    const unsigned char *raw;
    float scale[3], origin[3], radius, eye[3], size;
    int sw, sh, nv, nt, synctype, flags;
    const unsigned char *skin, *st, *tri, *frame, *block;
    float rest_scale, pose_origin[3], pose_step[3];
    unsigned long frames;
} part_t;

static unsigned char used_vert[MAX_VERTS];

/* the face's tile (its three texture points inside one 16 x 16 tile of the skin), 0 when they are not */
static int face_tile(const part_t *p, int f, int *tx, int *ty)
{
    int k, s[3], t[3], lo_s, lo_t, hi_s, hi_t;
    for (k = 0; k < 3; k++) {
        long v = le32(p->tri + 16 * f + 4 + 4 * k);
        s[k] = (int)le32(p->st + 12 * v + 4);
        t[k] = (int)le32(p->st + 12 * v + 8);
    }
    lo_s = hi_s = s[0]; lo_t = hi_t = t[0];
    for (k = 1; k < 3; k++) {
        if (s[k] < lo_s) lo_s = s[k];
        if (s[k] > hi_s) hi_s = s[k];
        if (t[k] < lo_t) lo_t = t[k];
        if (t[k] > hi_t) hi_t = t[k];
    }
    if (lo_s < 0 || lo_t < 0)
        return 0;
    *tx = lo_s / AW_BODY_TILE; *ty = lo_t / AW_BODY_TILE;
    if (hi_s > *tx * AW_BODY_TILE + AW_BODY_TILE || hi_t > *ty * AW_BODY_TILE + AW_BODY_TILE ||
        (*tx + 1) * AW_BODY_TILE > p->sw || (*ty + 1) * AW_BODY_TILE > p->sh)
        return 0;
    return 1;
}

static int part_parse(const unsigned char *raw, long bytes, part_t *p)
{
    long at;
    int i, k;
    memset(p, 0, sizeof(*p));
    p->raw = raw;
    if (!raw || bytes < HEAD + 4 || memcmp(raw, "IDPO", 4) || le32(raw + 4) != 6 || le32(raw + 48) != 1 ||
        le32(raw + 68) != 1 || le32(raw + HEAD) != 0)
        return AW_BODY_NOT_A_MODEL;
    for (k = 0; k < 3; k++) {
        p->scale[k] = lef(raw + 8 + 4 * k);
        p->origin[k] = lef(raw + 20 + 4 * k);
        p->eye[k] = lef(raw + 36 + 4 * k);
        if (!(p->scale[k] > 0))
            return AW_BODY_NOT_A_MODEL;
    }
    p->radius = lef(raw + 32);
    p->sw = (int)le32(raw + 52); p->sh = (int)le32(raw + 56);
    p->nv = (int)le32(raw + 60); p->nt = (int)le32(raw + 64);
    p->synctype = (int)le32(raw + 72); p->flags = (int)le32(raw + 76);
    p->size = lef(raw + 80);
    if (p->sw < AW_BODY_TILE || p->sw > 2048 || p->sh < AW_BODY_TILE || p->sh > AW_BODY_SKIN_ROWS ||
        p->sw % AW_BODY_TILE || p->sh % AW_BODY_TILE || p->nt < 1 || p->nt > AW_BODY_FACES)
        return AW_BODY_NOT_A_MODEL;
    if (p->nv != 3 * p->nt)
        return AW_BODY_NOT_FACE_LOCAL;
    at = HEAD + 4 + (long)p->sw * p->sh;
    p->skin = raw + HEAD + 4;
    p->st = raw + at; at += 12L * p->nv;
    p->tri = raw + at; at += 16L * p->nt;
    p->frame = raw + at; at += FRAME_HEAD + 4L * p->nv;
    if (at + BLOCK_HEAD > bytes || le32(p->frame) != 0)
        return AW_BODY_NOT_A_MODEL;
    p->block = raw + at;
    if (bytes != at + BLOCK_HEAD + (long)VERT_BYTES * p->nv || memcmp(p->block, "AWSB", 4) || be16(p->block + 4) != 1 ||
        (long)be32(p->block + 44) != p->nv || p->block[8 + TABLE_NAME - 1] || !p->block[8])
        return AW_BODY_NO_SKELETON;
    p->rest_scale = bef(p->block + 40);
    p->frames = be32(p->block + 48);
    if (!(p->rest_scale > 0) || p->frames < 1)
        return AW_BODY_NO_SKELETON;
    for (k = 0; k < 3; k++) {
        p->pose_origin[k] = bef(p->block + 52 + 4 * k);
        p->pose_step[k] = bef(p->block + 64 + 4 * k);
        if (!(p->pose_step[k] > 0))
            return AW_BODY_NO_SKELETON;
    }
    /* every vertex in exactly one face, no seam, every face in a tile of its own */
    memset(used_vert, 0, (size_t)p->nv);
    for (i = 0; i < p->nt; i++) {
        int tx, ty;
        for (k = 0; k < 3; k++) {
            long v = le32(p->tri + 16 * i + 4 + 4 * k);
            if (v < 0 || v >= p->nv || used_vert[v])
                return AW_BODY_NOT_FACE_LOCAL;
            used_vert[v] = 1;
            if (le32(p->st + 12 * v))
                return AW_BODY_SEAM;
        }
        if (!face_tile(p, i, &tx, &ty))
            return AW_BODY_NOT_FACE_LOCAL;
    }
    for (i = 0; i < p->nv; i++) {
        int b0 = p->block[BLOCK_HEAD + VERT_BYTES * i], b1 = p->block[BLOCK_HEAD + VERT_BYTES * i + 1];
        if (b0 >= 64 || (b1 != 255 && b1 >= 64))
            return AW_BODY_NO_SKELETON;
    }
    return AW_BODY_OK;
}

/* the composed skin's tiles: each distinct 16 x 16 picture once (hashed, compared byte for byte on a match) */
#define TILE_SLOTS 2048
typedef struct {int part, tx, ty; unsigned long hash;} tile_t;
static tile_t tiles[AW_BODY_FACES];
static short tile_slot[TILE_SLOTS];      /* 1 + the tile, 0 empty */
static short face_tile_of[AW_BODY_FACES];

static unsigned long tile_hash(const part_t *p, int tx, int ty)
{
    unsigned long h = 2166136261UL;
    int r, c;
    const unsigned char *at = p->skin + (long)ty * AW_BODY_TILE * p->sw + tx * AW_BODY_TILE;
    for (r = 0; r < AW_BODY_TILE; r++, at += p->sw)
        for (c = 0; c < AW_BODY_TILE; c++)
            h = ((h ^ at[c]) * 16777619UL) & 0xFFFFFFFFUL;
    return h;
}
static int tile_same(const part_t *a, int ax, int ay, const part_t *b, int bx, int by)
{
    int r;
    const unsigned char *p = a->skin + (long)ay * AW_BODY_TILE * a->sw + ax * AW_BODY_TILE;
    const unsigned char *q = b->skin + (long)by * AW_BODY_TILE * b->sw + bx * AW_BODY_TILE;
    for (r = 0; r < AW_BODY_TILE; r++, p += a->sw, q += b->sw)
        if (memcmp(p, q, AW_BODY_TILE))
            return 0;
    return 1;
}

static int refuse(aw_body_compose_t *info, int why, int part)
{
    if (info) {info->refused = why; info->part = part;}
    return 0;
}

int AW_BodySkinWidth(int n_tiles, int *rows)
{
    int width, r;
    for (width = AW_BODY_SKIN_WIDTH; width <= AW_BODY_SKIN_WIDTH_MAX; width *= 2) {
        r = (n_tiles + width / AW_BODY_TILE - 1) / (width / AW_BODY_TILE) * AW_BODY_TILE;
        if (r <= AW_BODY_SKIN_ROWS) {
            if (rows) *rows = r;
            return width;
        }
    }
    if (rows) *rows = 0;
    return 0;
}

int AW_BodyTablesShareFrames(const struct aw_skel_table_s *a, const struct aw_skel_table_s *b)
{
    if (!a || !b)
        return 0;
    if (a == b)
        return 1;
    /* a view is a copy of its table with a group prefix (aw_skel_load.c): the same frames, groups and keys in the same
     * memory; another table never shares them */
    return a->frames == b->frames && a->bones == b->bones && a->groups == b->groups && a->group_data == b->group_data &&
           a->key_data == b->key_data && a->base == b->base && a->keys == b->keys && a->pages == b->pages &&
           a->more == b->more;
}

int AW_BodyDrawFrame(int shared, int dead, int death, int frames)
{
    if (shared)
        return AW_BODY_OWN_FRAME;
    return dead && death >= 0 && death < frames ? death : -1;
}

int AW_BodyCompose(const unsigned char *const *parts, const long *bytes, int n, unsigned char **out, long *out_bytes,
                   aw_body_compose_t *info)
{
    static part_t p[AW_BODY_PARTS];
    aw_body_compose_t local;
    float k_ratio[3], origin_c[3], step_c[3], end[3], scale_c[3], origin_m[3], rest_c = 0, radius = 0, size = 0;
    int i, k, f, nv = 0, nt = 0, n_tiles = 0, shared = 0, rows = 0, why, width, across;
    long total;
    unsigned char *o, *w;
    if (!info) info = &local;
    memset(info, 0, sizeof(*info));
    info->part = -1;
    *out = NULL;
    if (out_bytes) *out_bytes = 0;
    if (n < 1 || n > AW_BODY_PARTS)
        return refuse(info, AW_BODY_TOO_BIG, -1);
    for (i = 0; i < n; i++) {
        if ((why = part_parse(parts[i], bytes[i], &p[i])) != AW_BODY_OK)
            return refuse(info, why, i);
        nv += p[i].nv; nt += p[i].nt;
    }
    if (nt > AW_BODY_FACES)
        return refuse(info, AW_BODY_TOO_BIG, -1);
    for (k = 0; k < 3; k++)
        k_ratio[k] = p[0].scale[k] / p[0].pose_step[k];
    for (i = 0; i < n; i++) {
        if (strncmp((const char *)p[i].block + 8, (const char *)p[0].block + 8, TABLE_NAME) || p[i].frames != p[0].frames)
            return refuse(info, AW_BODY_TABLES_DIFFER, i);
        for (k = 0; k < 3; k++) {
            float want = k_ratio[k] * p[i].pose_step[k], at = k_ratio[k] * p[i].pose_origin[k];
            float d = p[i].scale[k] - want, e = p[i].origin[k] - at, room = 1e-3f * (at < 0 ? -at : at) + 1e-3f;
            if ((d < 0 ? -d : d) > 1e-3f * want || (e < 0 ? -e : e) > room)
                return refuse(info, AW_BODY_SCALES_DIFFER, i);
        }
        if (p[i].rest_scale > rest_c) rest_c = p[i].rest_scale;
        if (p[i].radius > radius) radius = p[i].radius;
        size += p[i].size * (float)p[i].nt;
    }
    size /= (float)nt;
    /* one quantisation enclosing every part's (the skeleton's units), the model's scale the same multiple of it */
    for (k = 0; k < 3; k++) {
        origin_c[k] = p[0].pose_origin[k];
        end[k] = p[0].pose_origin[k] + 255.0f * p[0].pose_step[k];
        for (i = 1; i < n; i++) {
            float e = p[i].pose_origin[k] + 255.0f * p[i].pose_step[k];
            if (p[i].pose_origin[k] < origin_c[k]) origin_c[k] = p[i].pose_origin[k];
            if (e > end[k]) end[k] = e;
        }
        step_c[k] = (end[k] - origin_c[k]) / 255.0f;
        if (!(step_c[k] > 0)) step_c[k] = p[0].pose_step[k];
        scale_c[k] = k_ratio[k] * step_c[k];
        origin_m[k] = k_ratio[k] * origin_c[k];
    }
    /* the tiles, each distinct picture once */
    memset(tile_slot, 0, sizeof(tile_slot));
    for (i = 0, f = 0; i < n; i++) {
        int t;
        for (t = 0; t < p[i].nt; t++, f++) {
            int tx = 0, ty = 0, j, found = -1;
            unsigned long h;
            face_tile(&p[i], t, &tx, &ty);
            h = tile_hash(&p[i], tx, ty);
            for (j = (int)(h % TILE_SLOTS); tile_slot[j]; j = (j + 1) % TILE_SLOTS) {
                tile_t *u = &tiles[tile_slot[j] - 1];
                if (u->hash == h && tile_same(&p[u->part], u->tx, u->ty, &p[i], tx, ty)) {found = tile_slot[j] - 1; break;}
            }
            if (found < 0) {
                found = n_tiles++;
                tiles[found].part = i; tiles[found].tx = tx; tiles[found].ty = ty; tiles[found].hash = h;
                tile_slot[j] = (short)(found + 1);
            } else
                shared++;
            face_tile_of[f] = (short)found;
        }
    }
    /* the narrowest skin that holds the tiles (AW_BodySkinWidth: 512, else 1024) */
    if (!(width = AW_BodySkinWidth(n_tiles, &rows)))
        return refuse(info, AW_BODY_SKIN_FULL, -1);
    across = width / AW_BODY_TILE;
    total = HEAD + 4 + (long)width * rows + 12L * nv + 16L * nt + FRAME_HEAD + 4L * nv + BLOCK_HEAD +
            (long)VERT_BYTES * nv;
    if (!(o = (unsigned char *)AW_TryMalloc((unsigned long)total)))
        return refuse(info, AW_BODY_NO_MEMORY, -1);
    memset(o, 0, (size_t)total);
    /* the header */
    memcpy(o, "IDPO", 4);
    w = put_le32(o + 4, 6);
    for (k = 0; k < 3; k++) w = put_lef(w, scale_c[k]);
    for (k = 0; k < 3; k++) w = put_lef(w, origin_m[k]);
    w = put_lef(w, radius);
    for (k = 0; k < 3; k++) w = put_lef(w, p[0].eye[k]);
    w = put_le32(w, 1); w = put_le32(w, width); w = put_le32(w, rows);
    w = put_le32(w, nv); w = put_le32(w, nt); w = put_le32(w, 1);
    w = put_le32(w, p[0].synctype); w = put_le32(w, p[0].flags); w = put_lef(w, size);
    /* the skin */
    w = put_le32(w, 0);
    for (i = 0; i < n_tiles; i++) {
        const part_t *q = &p[tiles[i].part];
        int r;
        const unsigned char *from = q->skin + (long)tiles[i].ty * AW_BODY_TILE * q->sw + tiles[i].tx * AW_BODY_TILE;
        unsigned char *to = w + (long)(i / across) * AW_BODY_TILE * width + (i % across) * AW_BODY_TILE;
        for (r = 0; r < AW_BODY_TILE; r++)
            memcpy(to + (long)r * width, from + (long)r * q->sw, AW_BODY_TILE);
    }
    w += (long)width * rows;
    {
        /* the texture points (each vertex is one face's: moved with its face's tile), the faces, the rest frame and the
         * skeletal block, part after part */
        unsigned char *st = w, *tri = st + 12L * nv, *frame = tri + 16L * nt, *verts = frame + FRAME_HEAD,
                      *block = verts + 4L * nv, *bv = block + BLOCK_HEAD;
        int base = 0, face = 0, lo[3] = {255, 255, 255}, hi[3] = {0, 0, 0};
        for (i = 0; i < n; i++) {
            const part_t *q = &p[i];
            int t, v;
            for (t = 0; t < q->nt; t++, face++) {
                int tx = 0, ty = 0, slot = face_tile_of[face];
                int nx = slot % across, ny = slot / across;
                unsigned char *tw = tri + 16L * face;
                face_tile(q, t, &tx, &ty);
                tw = put_le32(tw, le32(q->tri + 16 * t));
                for (k = 0; k < 3; k++) {
                    long vi = le32(q->tri + 16 * t + 4 + 4 * k);
                    unsigned char *sw = st + 12L * (base + vi);
                    tw = put_le32(tw, base + vi);
                    sw = put_le32(sw, 0);
                    sw = put_le32(sw, le32(q->st + 12 * vi + 4) - (long)tx * AW_BODY_TILE + (long)nx * AW_BODY_TILE);
                    put_le32(sw, le32(q->st + 12 * vi + 8) - (long)ty * AW_BODY_TILE + (long)ny * AW_BODY_TILE);
                }
            }
            for (v = 0; v < q->nv; v++) {
                const unsigned char *rv = q->frame + FRAME_HEAD + 4 * v, *pb = q->block + BLOCK_HEAD + VERT_BYTES * v;
                unsigned char *ov = verts + 4L * (base + v), *ob = bv + (long)VERT_BYTES * (base + v);
                float ratio = q->rest_scale / rest_c;
                for (k = 0; k < 3; k++) {
                    float pos = q->origin[k] + (float)rv[k] * q->scale[k];
                    long b = round_of((pos - origin_m[k]) / scale_c[k]);
                    ov[k] = (unsigned char)(b < 0 ? 0 : b > 255 ? 255 : b);
                }
                ov[3] = rv[3];
                memcpy(ob, pb, 4);
                for (k = 0; k < 6; k++) {
                    long s = round_of((float)sbe16(pb + 4 + 2 * k) * ratio);
                    if (s > 32767) s = 32767;
                    if (s < -32767) s = -32767;
                    put_be16(ob + 4 + 2 * k, (unsigned)(s & 0xFFFF));
                }
            }
            /* the frame's box: the parts' own boxes in the composed quantisation */
            for (k = 0; k < 3; k++) {
                long a = round_of((q->origin[k] + (float)q->frame[4 + k] * q->scale[k] - origin_m[k]) / scale_c[k]);
                long b = round_of((q->origin[k] + (float)q->frame[8 + k] * q->scale[k] - origin_m[k]) / scale_c[k]);
                a = a < 0 ? 0 : a > 255 ? 255 : a;
                b = b < 0 ? 0 : b > 255 ? 255 : b;
                if (a < lo[k]) lo[k] = (int)a;
                if (b > hi[k]) hi[k] = (int)b;
            }
            base += q->nv;
        }
        put_le32(frame, 0);
        for (k = 0; k < 3; k++) {frame[4 + k] = (unsigned char)lo[k]; frame[8 + k] = (unsigned char)hi[k];}
        memcpy(frame + 12, "body", 4);
        memcpy(block, "AWSB", 4);
        w = put_be16(block + 4, 1);
        w = put_be16(w, 0);
        memcpy(w, p[0].block + 8, TABLE_NAME); w += TABLE_NAME;
        w = put_bef(w, rest_c);
        w = put_be32(w, (unsigned long)nv);
        w = put_be32(w, p[0].frames);
        for (k = 0; k < 3; k++) w = put_bef(w, origin_c[k]);
        for (k = 0; k < 3; k++) w = put_bef(w, step_c[k]);
    }
    info->verts = nv; info->faces = nt; info->tiles = n_tiles; info->tiles_shared = shared; info->skin_rows = rows;
    info->skin_width = width;
    info->bytes = total;
    *out = o;
    if (out_bytes) *out_bytes = total;
    return 1;
}

int AW_BodySplit(const unsigned char *const *parts, const long *bytes, int n, int cap)
{
    long faces[AW_BODY_PARTS], total = 0, run = 0, worst, best = -1;
    int i, k, at = -1;
    if (n < 1 || n > AW_BODY_PARTS || cap < 1)
        return 0;
    for (i = 0; i < n; i++) {
        if (!parts[i] || bytes[i] < HEAD)
            return 0;                     /* the composer refuses the part itself */
        faces[i] = le32(parts[i] + 64);   /* mdl_t numtris */
        if (faces[i] < 0)
            return 0;
        total += faces[i];
    }
    if (total <= cap)
        return 0;
    for (k = 1; k < n; k++) {
        run += faces[k - 1];
        worst = run > total - run ? run : total - run;
        if (worst <= cap && (best < 0 || worst < best)) {best = worst; at = k;}
    }
    return at;
}

const char *AW_BodyRefusal(int refused)
{
    static const char *const words[AW_BODY_REFUSALS] = {
        "composed", "not a part model of this layout", "a vertex shared or a face outside its own tile",
        "a seam in its skin", "no skeletal block", "parts on other animation tables", "parts of other scales",
        "too many faces", "its skin tiles do not fit", "no memory"};
    return refused >= 0 && refused < AW_BODY_REFUSALS ? words[refused] : "?";
}

static int id_char(int c)
{
    if (c == '|') return ' ';
    return c >= 'A' && c <= 'Z' ? c - 'A' + 'a' : c;
}
int AW_BodyIdSame(const char *a, const char *b)
{
    if (!a || !b)
        return 0;
    for (; *a && *b; a++, b++)
        if (id_char((unsigned char)*a) != id_char((unsigned char)*b))
            return 0;
    return !*a && !*b;
}

int AW_BodyWornLeft(const char *const *items, int n, unsigned long gone, const char **left)
{
    int i, m = 0;
    for (i = 0; i < n; i++)
        if (items[i] && !(i < 32 && (gone >> i & 1)))
            left[m++] = items[i];
    return m;
}

static unsigned long word_hash(unsigned long h, const char *s)
{
    for (; s && *s; s++)
        h = ((h ^ (unsigned long)id_char((unsigned char)*s)) * 16777619UL) & 0xFFFFFFFFUL;
    return ((h ^ 0xFFUL) * 16777619UL) & 0xFFFFFFFFUL;     /* a word's end */
}
unsigned long AW_BodyKey(const char *race, int female, const char *head, const char *hair, const char *const *items,
                         int n)
{
    unsigned long h = 2166136261UL, sum = 0;
    int i;
    h = word_hash(h, race);
    h = word_hash(h, female ? "1" : "0");
    h = word_hash(h, head);
    h = word_hash(h, hair);
    for (i = 0; i < n; i++)            /* any order: each item's own hash, summed */
        if (items[i])
            sum = (sum + word_hash(2166136261UL, items[i])) & 0xFFFFFFFFUL;
    h = ((h ^ sum) * 16777619UL) & 0xFFFFFFFFUL;
    return h ? h : 1;
}

void AW_BodyName(unsigned long key, char *out, int size)
{
    if (size < (int)sizeof(AW_BODY_NAME_PREFIX) + 12) {
        if (size > 0) out[0] = 0;
        return;
    }
    sprintf(out, AW_BODY_NAME_PREFIX "%08lx.mdl", key & 0xFFFFFFFFUL);
}
void AW_BodyHalfName(unsigned long key, char *out, int size)
{
    if (size < (int)sizeof(AW_BODY_NAME_PREFIX) + 14) {
        if (size > 0) out[0] = 0;
        return;
    }
    sprintf(out, AW_BODY_NAME_PREFIX "%08lx-2.mdl", key & 0xFFFFFFFFUL);
}

int AW_BodyOverride(const char *text, long size, const char *id, const char *model)
{
    long at = 0;
    char line[160];
    int first = 1;
    if (!text)
        return 0;
    while (at < size) {
        long e = at;
        int len, method = 0;
        char *space;
        while (e < size && text[e] != '\n') e++;
        len = (int)(e - at < (long)sizeof(line) - 1 ? e - at : (long)sizeof(line) - 1);
        memcpy(line, text + at, (size_t)len);
        line[len] = 0;
        if (len && line[len - 1] == '\r') line[len - 1] = 0;
        at = e + 1;
        if (first) {
            if (strcmp(line, "AWBM1"))
                return 0;
            first = 0;
            continue;
        }
        /* "<name> <method>": the name has no space (the builder writes a space as '|') */
        if (!(space = strchr(line, ' ')) || space[1] < '1' || space[1] > '9' || space[2])
            continue;
        *space = 0;
        method = space[1] - '0';
        if ((id && AW_BodyIdSame(line, id)) || (model && AW_BodyIdSame(line, model)))
            return method;
    }
    return 0;
}

aw_body_t *AW_BodySetFind(aw_body_set_t *s, int edict, uint32_t reference)
{
    int i;
    if (edict <= 0)
        return NULL;
    for (i = 0; i < AW_BODY_SET; i++)
        if (s->b[i].edict == edict && s->b[i].reference == reference)
            return &s->b[i];
    return NULL;
}

aw_body_t *AW_BodySetAdd(aw_body_set_t *s, int edict, uint32_t reference, aw_body_t *dropped)
{
    int i, pick = -1;
    aw_body_t *b;
    if (dropped) memset(dropped, 0, sizeof(*dropped));
    if (edict <= 0)
        return NULL;
    if ((b = AW_BodySetFind(s, edict, reference)) != NULL)
        return b;
    for (i = 0; i < AW_BODY_SET && pick < 0; i++)
        if (s->b[i].edict == edict) pick = i;                  /* the edict's earlier actor: it is gone */
    for (i = 0; i < AW_BODY_SET && pick < 0; i++)
        if (!s->b[i].edict) pick = i;                          /* a free entry */
    if (pick < 0)                                              /* full: the least recently drawn goes */
        for (pick = 0, i = 1; i < AW_BODY_SET; i++)
            if (s->b[i].used < s->b[pick].used) pick = i;
    b = &s->b[pick];
    if (b->edict) {
        if (dropped) *dropped = *b;
        s->count--;
    }
    memset(b, 0, sizeof(*b));
    b->edict = edict; b->reference = reference; b->state = AW_BODY_CHECK; b->model = -1; b->pose = AW_BODY_OWN_FRAME;
    b->used = ++s->clock;
    s->count++;
    return b;
}

int AW_BodySetChanged(aw_body_set_t *s, int edict)
{
    int i, n = 0;
    for (i = 0; i < AW_BODY_SET; i++)
        if (edict > 0 && s->b[i].edict == edict) {s->b[i].state = AW_BODY_CHECK; n = 1;}
    return n;
}

int AW_BodySetUsers(const aw_body_set_t *s, int model)
{
    int i, n = 0;
    for (i = 0; i < AW_BODY_SET; i++)
        if (s->b[i].edict && s->b[i].model == model) n++;
    return n;
}

int AW_BodySetReset(aw_body_set_t *s)
{
    int n = s->count;
    memset(s, 0, sizeof(*s));
    return n;
}
