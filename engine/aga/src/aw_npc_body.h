/* SPDX-License-Identifier: GPL-2.0-or-later
 * A body drawn from parts once what it wears changes (NPC-PARTS-RUNTIME-59 step S3, method 2 of the build switch
 * --npc-body-method; docs/MODULAR_NPCS.md "The body's methods"). Pure C, no engine headers: the engine (aw_npc_parts.c)
 * and the native tests (tests/aga_npc_body_test.c) use the same code.
 *
 * A character keeps its fused model (one model per character, baked by the builder) until its record loses an item of
 * what the fused model wears (a take from its body, a theft, a script's RemoveItem). From then on it is drawn as the
 * player is: assembled from the player's part library (aw_player_parts.c AW_PartsAssemble, the character's own recipe:
 * race, sex, the record's own head and hair, the worn items it still carries), and the parts are composed into ONE
 * model here, so it draws as any one actor does (one entity, one pose of the shared table per frame).
 *
 * The composer takes the parts' model files as the loader reads them (Quake's MDL, its one skin inline, followed by the
 * skeletal block "AWSB" of aw_skel.h) and writes one such file: the vertices and faces one after another, every face's
 * own 16 x 16 skin tile (the part library bakes each face into a tile of its own) repacked into one 512 pixels wide skin
 * (a tile repeated in another face stored once), the positions put in one quantisation that encloses every part's, and
 * the skeletal block's vertices (their bones, weights and positions in bone space) in one rest scale. It copies and
 * converts; nothing is guessed. A part it cannot take (another skin layout, a seam, another table) refuses the whole
 * body, which then keeps its fused model. */
#ifndef AW_NPC_BODY_H
#define AW_NPC_BODY_H
#include <stdint.h>

#define AW_BODY_TILE 16
#define AW_BODY_SKIN_WIDTH 512           /* the part library's skins: 32 tiles a row */
#define AW_BODY_SKIN_ROWS 480            /* the loader's tallest skin (d_iface.h MAX_LBM_HEIGHT): 960 tiles */
#define AW_BODY_FACES 1024               /* the model limit with the budget's allowance (model.c AW_AliasBudgetAllows) */
#define AW_BODY_PARTS 24                 /* aw_player_parts.h AW_PARTS_MAX */
/* a composed body's game path: the prefix, then the body's key as 8 hex digits; no file of the image has it, the
 * model loader asks the composer for it (model.c AW_AliasFile, aw_alias_compose) */
#define AW_BODY_NAME_PREFIX "*body/"
#define AW_BODY_NAME 24

enum {
    AW_BODY_OK = 0,
    AW_BODY_NOT_A_MODEL,                 /* not a one-skin, one-frame MDL of this layout */
    AW_BODY_NOT_FACE_LOCAL,              /* a vertex shared by faces, or a face outside a tile of its own */
    AW_BODY_SEAM,                        /* an on-seam vertex (a skin wrapped around: no tile to move) */
    AW_BODY_NO_SKELETON,                 /* no skeletal block, or a broken one */
    AW_BODY_TABLES_DIFFER,               /* the parts name other animation tables or frame counts */
    AW_BODY_SCALES_DIFFER,               /* the parts' model scale is not the same multiple of their pose step */
    AW_BODY_TOO_BIG,                     /* over AW_BODY_FACES faces, or no part */
    AW_BODY_SKIN_FULL,                   /* its tiles need more than AW_BODY_SKIN_ROWS rows */
    AW_BODY_NO_MEMORY,
    AW_BODY_REFUSALS
};
typedef struct {
    int refused;                         /* AW_BODY_* */
    int part;                            /* the part that refused (-1 none) */
    int verts, faces;
    int tiles, tiles_shared;             /* tiles in the composed skin; faces whose tile another face's already holds */
    int skin_rows;
    long bytes;                          /* the composed file */
} aw_body_compose_t;
/* N part files (PARTS[i], BYTES[i] long, as model.c's file loader returns them) into one composed file: 1 and *OUT (a
 * malloc block the caller frees, *OUT_BYTES long), or 0 and INFO->refused. INFO may be NULL. */
int AW_BodyCompose(const unsigned char *const *parts, const long *bytes, int n, unsigned char **out, long *out_bytes,
                   aw_body_compose_t *info);
/* the refusal's words for a dbg line ("another skin layout") */
const char *AW_BodyRefusal(int refused);

/* Two item or body ids the same: any case, a space and the recipes' '|' alike. */
int AW_BodyIdSame(const char *a, const char *b);
/* The worn items left: those of ITEMS (N) whose bit in GONE is clear, in their order, into LEFT; their count. */
int AW_BodyWornLeft(const char *const *items, int n, unsigned long gone, const char **left);
/* The key of a body (race, sex, head, hair and the worn items left, in any order): equal bodies share one composed
 * model. NAME: its game path (AW_BODY_NAME_PREFIX + 8 hex digits + ".mdl", under AW_BODY_NAME bytes). */
unsigned long AW_BodyKey(const char *race, int female, const char *head, const char *hair, const char *const *items,
                         int n);
void AW_BodyName(unsigned long key, char *out, int size);
/* The per-character choice of the method (id1/npc-body-methods.txt, written by the builder from
 * config/npc-body-method-overrides.json; tools/npc_body_recipes.py): "AWBM1" then one line "<record id or fused model
 * path> <method>" each. The method named for ID or for MODEL (either may be NULL), else 0. */
int AW_BodyOverride(const char *text, long size, const char *id, const char *model);

/* The bodies a frame looks after: those whose record took what they wear (state CHECK until assembled, DRAWN while their
 * composed model draws, FUSED when they keep the fused model: no recipe, a refusal). Bounded; the least recently drawn
 * goes when it is full. A new game or map lets every body go (AW_BodySetReset); the record keeps what was taken, so a
 * body is found again when its place is loaded. */
#define AW_BODY_SET 32
enum {AW_BODY_FREE = 0, AW_BODY_CHECK = 1, AW_BODY_DRAWN = 2, AW_BODY_FUSED = -1};
typedef struct {
    int edict;                           /* its edict number (0: a free entry) */
    uint32_t reference;                  /* its placed reference (an edict the next map gives another actor) */
    int state;                           /* AW_BODY_* */
    int model;                           /* its composed model's slot in the engine's list, -1 none */
    unsigned long key;                   /* its body's key (AW_BodyKey), 0 none */
    const void *fused;                   /* the engine's: the fused model its table was checked on */
    unsigned used;                       /* the set's clock when last drawn */
} aw_body_t;
typedef struct {
    aw_body_t b[AW_BODY_SET];
    unsigned clock;
    int count;
} aw_body_set_t;
aw_body_t *AW_BodySetFind(aw_body_set_t *s, int edict, uint32_t reference);
/* the body of EDICT and REFERENCE in the set (added in state CHECK when new; a full set lets its least recently drawn
 * go: *DROPPED gets a copy of it, edict 0 when none went) */
aw_body_t *AW_BodySetAdd(aw_body_set_t *s, int edict, uint32_t reference, aw_body_t *dropped);
/* EDICT's record changed what it carries: checked again (1), or 0 when it is not in the set */
int AW_BodySetChanged(aw_body_set_t *s, int edict);
/* bodies of the set drawing composed model slot MODEL */
int AW_BodySetUsers(const aw_body_set_t *s, int model);
/* every body goes; how many there were */
int AW_BodySetReset(aw_body_set_t *s);

#endif
