/* SPDX-License-Identifier: GPL-2.0-or-later
 * CREATURE-SCALE-NOT-HELD-66 (v0.0.76): a creature is drawn and collides at its record's own scale times its
 * reference's. The original multiplies a creature record's scale (XSCL; OpenMW 0.53 components/esm3/loadcrea.cpp
 * 154-155) into the reference's for the drawn node and for the collision box (apps/openmw/mwclass/creature.cpp
 * adjustScale 850-854, apps/openmw/mwrender/objects.cpp 66-69, apps/openmw/mwphysics/actor.cpp updateScaleUnsafe
 * 250-262); a person's collision box takes his reference's scale only (npc.cpp adjustScale 1082-1086: the race is
 * drawn, never collided). One creature model serves every record of its mesh here, and an entity carried only its
 * reference's scale (aw_scale): the 42 records of the three masters with a scale of their own were drawn, aimed at and
 * collided at their mesh's size. Measured on the game data: goblin_grunt 1.2 (Tribunal, 12 placed), bm_bear_black 1.5
 * (Bloodmoon), durzog_wild 0.8 (Tribunal); the goblin's and the bear's own boxes are their rows of the v0.0.75 release
 * build's creature_boxes.dat (map units: centre 0 0 11.69, half 7.69 8.5 11.69; centre 0 0 17.13, half 12.38 19.94
 * 17.13). Here the two tables as tools/creature_boxes.py writes them are read at start-up (aw_actor_clip.c
 * AW_ActorClipInit), actors get their spawn box (AW_ActorClipSet, as pr_cmds.c SetMinMaxSize asks it) and the rule's
 * answers are checked: the own box, the melee contact height and the collision top follow the record's scale times the
 * reference's, a person's collision top follows his reference's scale below 1, the drawn scale is the product, and an
 * edict taken by a new entity (pr_edict.c ED_ClearEdict) has none. Before v0.0.76 the goblin's own box stood 23.38
 * units tall, the size of its mesh: the first check fails there. */
#include "quakedef.h"
#include "aw_actor_clip.h"
#include <assert.h>
#include <stdarg.h>

server_t sv;
int pr_edict_size = sizeof(edict_t);
static char strings[1024];
char *pr_strings = strings;
float (*aw_actor_clip_top)(const edict_t *e);   /* world.c's */
int (*aw_actor_creature)(edict_t *e);           /* aw_scene.c's slot answer; NULL here: by the model's name */
int com_filesize;
void Con_Printf(char *fmt, ...) { (void)fmt; }
void Cvar_RegisterVariable(cvar_t *v) { (void)v; }
void *Mod_Extradata(model_t *m) { return m->cache.data; }
edict_t *EDICT_NUM(int n) { return (edict_t *)((byte *)sv.edicts + n*pr_edict_size); }
int NUM_FOR_EDICT(edict_t *e) { return (int)(((byte *)e - (byte *)sv.edicts) / pr_edict_size); }

/* the new functions of aw_actor_clip.c (declared there, not in its header): weak here, so the checks of the rule's
 * answers above run against a tree without them too (they are NULL there) */
extern int AW_CreatureScaleDecode(const byte *raw, int size) __attribute__((weak));
extern float AW_CreatureScaleOf(unsigned key) __attribute__((weak));
extern float AW_ActorRecordScale(const edict_t *e) __attribute__((weak));
extern float AW_ActorDrawnScale(const edict_t *e) __attribute__((weak));
extern void AW_ActorClipClear(edict_t *e) __attribute__((weak));

/* the box table as tools/creature_boxes.py writes it: 'AWCB', version 1, 2 rows sorted by key */
static const byte boxes[12 + 32] = {
    'A', 'W', 'C', 'B', 0x01, 0x00, 0x00, 0x00, 0x02, 0x00, 0x00, 0x00,
    0xb7, 0x66, 0x2d, 0x1f, 0x00, 0x00, 0x00, 0x00, 0xbb, 0x00, 0x7b, 0x00, 0x88, 0x00, 0xbb, 0x00,   /* goblin_grunt */
    0x97, 0x5d, 0xb8, 0x4f, 0x00, 0x00, 0x00, 0x00, 0x12, 0x01, 0xc6, 0x00, 0x3f, 0x01, 0x12, 0x01,   /* bm_bear_black */
};
/* the scale table as tools/creature_boxes.py write_scales writes it: 'AWCS', version 1, 3 rows (key, float32) sorted
 * by key: goblin_grunt 1.2, bm_bear_black 1.5, durzog_wild 0.8 (the records' own values) */
static const byte scales[12 + 24] = {
    'A', 'W', 'C', 'S', 0x01, 0x00, 0x00, 0x00, 0x03, 0x00, 0x00, 0x00,
    0xb7, 0x66, 0x2d, 0x1f, 0x9a, 0x99, 0x99, 0x3f,   /* goblin_grunt */
    0x97, 0x5d, 0xb8, 0x4f, 0x00, 0x00, 0xc0, 0x3f,   /* bm_bear_black */
    0xb1, 0x9f, 0xa9, 0xaf, 0xcd, 0xcc, 0x4c, 0x3f,   /* durzog_wild */
};
static int scale_reads;
/* start-up's reads (aw_actor_clip.c AW_ActorClipInit): the two tables of this fixture */
byte *COM_LoadHunkFile(char *path)
{
    if (!strcmp(path, "progs/creature_boxes.dat")) { com_filesize = (int)sizeof boxes; return (byte *)boxes; }
    if (!strcmp(path, "progs/creature_scales.dat")) { com_filesize = (int)sizeof scales; scale_reads++; return (byte *)scales; }
    return NULL;
}

#define ENTS 8
static eval_t id_value[ENTS], scale_value[ENTS];
static edict_t ents[ENTS];
eval_t *GetEdictFieldValue(edict_t *e, char *field)
{
    int n = (int)(e - ents);
    if (!strcmp(field, "aw_source_id"))
        return &id_value[n];
    if (!strcmp(field, "aw_scale"))
        return &scale_value[n];
    return NULL;
}

static int string_at(const char *s)
{
    static int used = 1;
    int at = used;
    strcpy(strings + used, s);
    used += (int)strlen(s) + 1;
    return at;
}

/* an alias model whose one rest frame is drawn from 0 to TOP over its origin (two vertices), a skeletal actor's */
static struct { aliashdr_t h; mdl_t md; trivertx_t v[2]; } bodies[ENTS];
static model_t models[ENTS];
static void body_model(int k, const char *name, float top)
{
    memset(&bodies[k], 0, sizeof bodies[k]);
    memset(&models[k], 0, sizeof models[k]);
    bodies[k].h.model = (int)((byte *)&bodies[k].md - (byte *)&bodies[k].h);
    bodies[k].h.aw_skel = 1;
    bodies[k].h.frames[0].type = ALIAS_SINGLE;
    bodies[k].h.frames[0].frame = (int)((byte *)bodies[k].v - (byte *)&bodies[k].h);
    bodies[k].md.numverts = 2; bodies[k].md.numframes = 1;
    bodies[k].md.scale[0] = bodies[k].md.scale[1] = 1;
    bodies[k].md.scale[2] = top / 255; bodies[k].md.scale_origin[2] = 0;
    bodies[k].v[0].v[2] = 0; bodies[k].v[1].v[2] = 255;
    models[k].type = mod_alias; models[k].cache.data = &bodies[k].h;
    strcpy(models[k].name, name);
    sv.models[k] = &models[k];
}

/* actor N (an aw_npc) of model K drawn TOP units tall, record ID, reference scale SCALE (0: unset), after its spawn
 * box: the person box (world.qc aw_npc_floor), then the rule (pr_cmds.c SetMinMaxSize -> AW_ActorClipSet) */
static edict_t *actor(int n, int k, const char *model, float top, const char *id, float scale)
{
    edict_t *e = &ents[n];
    memset(e, 0, sizeof *e);
    body_model(k, model, top);
    e->v.classname = string_at("aw_npc");
    e->v.modelindex = k;
    e->v.model = string_at(model);
    e->v.mins[0] = -7.32f; e->v.mins[1] = -7.12f; e->v.mins[2] = 0;
    e->v.maxs[0] = 7.32f; e->v.maxs[1] = 7.12f; e->v.maxs[2] = 33.25f;
    id_value[n].string = string_at(id);
    scale_value[n]._float = scale;
    AW_ActorClipSet(e);
    return e;
}

static int near(float a, float b) { return fabs(a - b) < 0.02f; }

static float own_top(const edict_t *e)
{
    float lo[3], hi[3];
    return AW_CreatureOwnBox(e, lo, hi) ? hi[2] : -1;
}

int main(void)
{
    edict_t *grunt, *bear, *big, *durzog, *person, *small, *item;
    float lo[3], hi[3];

    sv.edicts = ents;
    sv.num_edicts = ENTS;
    AW_ActorClipInit();                           /* start-up: both tables onto the Hunk */
    aw_actor_clip.value = 1;                      /* the defaults (Cvar_RegisterVariable is a stub here) */
    aw_creature_box.value = 1;

    /* the goblin grunt (record 1.2, no reference scale), drawn 23 units tall at its mesh's size */
    grunt = actor(1, 1, "progs/c_goblin_k.mdl", 23, "goblin_grunt", 0);
    printf("goblin_grunt (its record's scale 1.20): own box top %.2f (its mesh's 23.38 x 1.2 = 28.05), contact height "
           "%.2f, collides up to %.2f (drawn 23.00 x 1.2 = 27.60)\n", (double)own_top(grunt),
           (double)AW_CreatureContactHeight(grunt), (double)AW_ActorClipTop(grunt));
    assert(near(own_top(grunt), 28.05f));
    assert(near(AW_CreatureContactHeight(grunt), 28.05f));
    assert(near(AW_ActorClipTop(grunt), 27.6f));
    /* the same record placed at a reference scale of its own (1.1): the two multiply (1.32) */
    big = actor(2, 2, "progs/c_goblin_k.mdl", 23, "Goblin_Grunt", 1.1f);
    printf("goblin_grunt at a reference scale of 1.10: own box top %.2f (23.38 x 1.32 = 30.86), collides up to %.2f\n",
           (double)own_top(big), (double)AW_ActorClipTop(big));
    assert(near(own_top(big), 30.86f) && near(AW_ActorClipTop(big), 30.36f));
    /* the black bear (1.5): its own box 34.25 x 1.5; it collides no higher than the person box it was given (the
     * widths and a top above it: CREATURE-BOX-NOT-OWN-MODEL-69) */
    bear = actor(3, 3, "progs/c_bear_k.mdl", 30, "bm_bear_black", 0);
    printf("bm_bear_black (1.50): own box top %.2f (34.25 x 1.5 = 51.38), contact height %.2f, collides up to %.2f\n",
           (double)own_top(bear), (double)AW_CreatureContactHeight(bear), (double)AW_ActorClipTop(bear));
    assert(near(own_top(bear), 51.38f) && near(AW_CreatureContactHeight(bear), 51.38f));
    assert(near(AW_ActorClipTop(bear), 33.25f));
    /* a durzog (0.8) without a box row: its collision top from its drawn body, 30 x 0.8 */
    durzog = actor(4, 4, "progs/c_durzog_k.mdl", 30, "durzog_wild", 0);
    printf("durzog_wild (0.80, no box row): collides up to %.2f (30 x 0.8 = 24.00)\n", (double)AW_ActorClipTop(durzog));
    assert(own_top(durzog) < 0 && near(AW_ActorClipTop(durzog), 24));
    /* a person at a reference scale of 0.94 (High Pockets, Mournhold): the person box's top times it; at 1 as given */
    person = actor(5, 5, "progs/n_0123456789ab.mdl", 34, "high pockets", 0.94f);
    small = actor(6, 6, "progs/n_0123456789ac.mdl", 34, "fargoth", 0);
    printf("a person at a reference scale of 0.94: collides up to %.3f (33.25 x 0.94 = 31.255); at 1: %.2f\n",
           (double)AW_ActorClipTop(person), (double)AW_ActorClipTop(small));
    assert(near(AW_ActorClipTop(person), 31.255f) && near(AW_ActorClipTop(small), 33.25f));
    assert(!AW_CreatureOwnBox(person, lo, hi));

    /* the drawn scale (sv_main.c SV_AliasScale sends aw_scale times AW_ActorRecordScale) and the table's own reads */
    assert(scale_reads == 1);
    assert(AW_ActorRecordScale && AW_ActorDrawnScale && AW_ActorClipClear && AW_CreatureScaleDecode &&
           AW_CreatureScaleOf);
    printf("drawn scales: goblin %.2f, goblin at 1.1 %.2f (its record's %.2f), bear %.2f, durzog %.2f, person %.2f\n",
           (double)AW_ActorDrawnScale(grunt), (double)AW_ActorDrawnScale(big), (double)AW_ActorRecordScale(big),
           (double)AW_ActorDrawnScale(bear), (double)AW_ActorDrawnScale(durzog), (double)AW_ActorDrawnScale(person));
    assert(near(AW_ActorDrawnScale(grunt), 1.2f) && near(AW_ActorDrawnScale(big), 1.32f));
    assert(near(AW_ActorRecordScale(big), 1.2f) && near(AW_ActorDrawnScale(bear), 1.5f));
    assert(near(AW_ActorDrawnScale(durzog), 0.8f) && near(AW_ActorDrawnScale(person), 0.94f));
    assert(AW_ActorRecordScale(person) == 1 && AW_ActorRecordScale(small) == 1);
    assert(near(AW_CreatureScaleOf(AW_CreatureBoxKey("goblin_grunt")), 1.2f) && AW_CreatureScaleOf(7) == 1);
    /* a script's SetScale (aw_mwhost.c asks the rule again): the record's share stays */
    scale_value[1]._float = 0.5f;
    AW_ActorClipSet(grunt);
    assert(near(AW_ActorDrawnScale(grunt), 0.6f) && near(own_top(grunt), 14.03f) && near(AW_ActorClipTop(grunt), 13.8f));
    /* a body placed dead (aw_corpse) of a scaled record is drawn at its size too */
    item = &ents[7];
    memset(item, 0, sizeof *item);
    item->v.classname = string_at("aw_corpse");
    id_value[7].string = string_at("durzog_wild");
    scale_value[7]._float = 0;
    AW_ActorClipSet(item);
    assert(near(AW_ActorDrawnScale(item), 0.8f));
    /* the edict taken by a new entity (ED_Alloc -> ED_ClearEdict) has no record scale until its first box: a held item
     * in the durzog's old edict is drawn at its own size */
    memset(&item->v, 0, sizeof item->v);
    id_value[7].string = 0;
    AW_ActorClipClear(item);
    assert(AW_ActorRecordScale(item) == 1 && AW_ActorDrawnScale(item) == 1);
    /* an entity that is no actor finds no row, its record id named or not */
    item->v.classname = string_at("aw_item");
    id_value[7].string = string_at("goblin_grunt");
    AW_ActorClipSet(item);
    assert(AW_ActorRecordScale(item) == 1);

    /* refused tables leave none: another magic, not sorted, a short size, a scale the client cannot draw */
    {
        static const byte empty[12] = {'A', 'W', 'C', 'S', 1, 0, 0, 0, 0, 0, 0, 0};
        byte bad[sizeof scales];
        memcpy(bad, scales, sizeof bad); bad[0] = 'X';
        assert(AW_CreatureScaleDecode(bad, (int)sizeof bad) < 0);
        assert(AW_CreatureScaleDecode(scales, (int)sizeof scales - 1) < 0);
        memcpy(bad, scales, sizeof bad);
        memcpy(bad + 12, scales + 20, 8); memcpy(bad + 20, scales + 12, 8);
        assert(AW_CreatureScaleDecode(bad, (int)sizeof bad) < 0);
        memcpy(bad, scales, sizeof bad);
        bad[16] = bad[17] = bad[18] = bad[19] = 0;          /* the goblin's scale 0 */
        assert(AW_CreatureScaleDecode(bad, (int)sizeof bad) < 0);
        assert(AW_ActorRecordScale(big) == 1);              /* no table: the reference's scale alone */
        /* Morrowind.esm alone has no scaled creature record: a valid empty table, no rows */
        assert(AW_CreatureScaleDecode(empty, (int)sizeof empty) == 0 && AW_ActorRecordScale(big) == 1);
        assert(AW_CreatureScaleDecode(scales, (int)sizeof scales) == 3);
        assert(near(AW_ActorRecordScale(big), 1.2f));
    }
    puts("creature scale: OK");
    return 0;
}
