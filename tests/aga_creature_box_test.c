/* SPDX-License-Identifier: GPL-2.0-or-later
 * CREATURE-RACER-BODY-ABOVE-POSITION-69 (v0.0.70): a creature is aimed at and struck in its own box.
 * The measured case: the cliff racer of the combat playground (the v0.0.69 release image, 2026-11-28): its model is
 * drawn as the original draws it, the body 49 to 75 units over its origin (5 to 95 per cent of its vertices); its own
 * box, the "Bounding Box" node of meshes/r/xcliffracer.nif (centre -0.8 -5.6 291.6, half extents 102.2 81.6 147.2 game
 * units), stands 36.06 to 109.69 units over it (map units = game units x 0.25). Every actor stood in the person box
 * (world.qc aw_npc_floor, 0 .. 33.25), so the view put on the drawn body met no box the aim names, and the player's
 * melee contact (aw_combat_rules.c AW_CombatContact, OpenMW 0.53 combat.cpp getHitContact 735-749) took 33.25 as the
 * racer's height: the body was above its head line. Here the table (tools/creature_boxes.py, two rows: the racer and the
 * rat), a creature edict after its spawn box (aw_actor_clip.c AW_ActorClipSet), the use key's ray against the box it is
 * aimed at in (aw_activate_rules.c AW_RayBox, as aw_scene.c AW_NPCTargetReach casts it) and the contact rule run
 * natively: with aw_creature_box 0 (the method before v0.0.70) the view on the body names nothing and the swing does not
 * connect; with 1 (the default) both do; a person and a creature without a row keep the box they were given. */
#include "quakedef.h"
#include "aw_actor_clip.h"
#include "aw_activate.h"
#include "aw_combat.h"
#include <assert.h>
#include <stdarg.h>

server_t sv;
int pr_edict_size = sizeof(edict_t);
static char strings[512];
char *pr_strings = strings;
float (*aw_actor_clip_top)(const edict_t *e);   /* world.c's */
int (*aw_actor_creature)(edict_t *e);           /* aw_scene.c's slot answer; NULL here: by the model's name */
int com_filesize;
void Con_Printf(char *fmt, ...) { (void)fmt; }
void Cvar_RegisterVariable(cvar_t *v) { (void)v; }
byte *COM_LoadHunkFile(char *path) { (void)path; return NULL; }   /* start-up's read: no table in this fixture */
void *Mod_Extradata(model_t *m) { return m->cache.data; }
edict_t *EDICT_NUM(int n) { return (edict_t *)((byte *)sv.edicts + n*pr_edict_size); }
int NUM_FOR_EDICT(edict_t *e) { return (int)(((byte *)e - (byte *)sv.edicts) / pr_edict_size); }

/* the two fields AW_ActorClipSet reads */
static eval_t id_value[4], scale_value[4];
static edict_t ents[4];
eval_t *GetEdictFieldValue(edict_t *e, char *field)
{
    int n = (int)(e - ents);
    if (!strcmp(field, "aw_source_id"))
        return &id_value[n];
    if (!strcmp(field, "aw_scale"))
        return scale_value[n]._float > 0 ? &scale_value[n] : NULL;
    return NULL;
}

/* the table as tools/creature_boxes.py writes it: 'AWCB', version 1, 2 rows sorted by key; the racer's row from its NIF
 * (centre -0.8 -5.6 291.6, half 102.2 81.6 147.2 game units), the rat's (centre 0 0 29.75, half 22 59.76 29.75) */
static const byte table[12 + 32] = {
    'A', 'W', 'C', 'B', 1, 0, 0, 0, 2, 0, 0, 0,
    0x84, 0xdc, 0xe8, 0x32, 0xfd, 0xff, 0xea, 0xff, 0x8e, 0x04, 0x99, 0x01, 0x46, 0x01, 0x4d, 0x02,   /* cliff racer */
    0x38, 0x0e, 0xff, 0x40, 0x00, 0x00, 0x00, 0x00, 0x77, 0x00, 0x58, 0x00, 0xef, 0x00, 0x77, 0x00,   /* rat */
};

static model_t models[4];
static int string_at(const char *s)
{
    static int used = 1;
    int at = used;
    strcpy(strings + used, s);
    used += (int)strlen(s) + 1;
    return at;
}

/* an actor in the person box at ORIGIN, with model MODEL (index K) and record id ID, after its spawn box */
static edict_t *actor(int n, int k, const char *model, const char *id, float x, float y, float z, float scale)
{
    edict_t *e = &ents[n];
    memset(e, 0, sizeof *e);
    strcpy(models[k].name, model);
    models[k].type = mod_brush;            /* no alias frames: the collision top stays the box's */
    sv.models[k] = &models[k];
    e->v.modelindex = k;
    e->v.model = string_at(model);
    e->v.origin[0] = x; e->v.origin[1] = y; e->v.origin[2] = z;
    e->v.mins[0] = -7.32f; e->v.mins[1] = -7.12f; e->v.mins[2] = 0;
    e->v.maxs[0] = 7.32f; e->v.maxs[1] = 7.12f; e->v.maxs[2] = 33.25f;
    id_value[n].string = string_at(id);
    scale_value[n]._float = scale;
    AW_ActorClipSet(e);                    /* pr_cmds.c SetMinMaxSize asks it after every new box */
    return e;
}

static int near(float a, float b) { return fabs(a - b) < 0.07f; }

/* the use key's ray from EYE along F against E's aim box (aw_scene.c AW_NPCTargetReach: the box in the actor's axes,
 * yaw 0 here): its own box when it has one, else the box it was given */
static int aimed(const edict_t *e, const float eye[3], const float f[3], float *at)
{
    float lo[3], hi[3], from[3], out;
    int j;
    if (!AW_CreatureOwnBox(e, lo, hi))
        for (j = 0; j < 3; j++) { lo[j] = e->v.mins[j]; hi[j] = e->v.maxs[j]; }
    for (j = 0; j < 3; j++)
        from[j] = eye[j] - e->v.origin[j];
    return AW_RayBox(from, f, lo, hi, at, &out);
}

int main(void)
{
    static edict_t *player, *racer, *rat, *person;
    aw_combat_settings_t s;
    float lo[3], hi[3], eye[3], f[3], to[3], len, at, height;
    int r;

    sv.edicts = ents;
    assert(AW_CreatureBoxKey("cliff racer") == 0x32e8dc84u && AW_CreatureBoxKey("Cliff Racer") == 0x32e8dc84u);
    assert(AW_CreatureBoxKey("rat") == 0x40ff0e38u);
    /* refused tables leave none */
    assert(!AW_CreatureBoxDecode(table, (int)sizeof table - 1));
    {
        byte swapped[sizeof table];
        memcpy(swapped, table, sizeof table);
        memcpy(swapped + 12, table + 28, 16); memcpy(swapped + 28, table + 12, 16);   /* not sorted */
        assert(!AW_CreatureBoxDecode(swapped, (int)sizeof swapped));
        swapped[0] = 'X';
        assert(!AW_CreatureBoxDecode(swapped, (int)sizeof swapped));
    }
    assert(AW_CreatureBoxDecode(table, (int)sizeof table) == 2);
    assert(AW_CreatureBoxFind(0x32e8dc84u) == 0 && AW_CreatureBoxFind(0x40ff0e38u) == 1 && AW_CreatureBoxFind(7) < 0);
    height = AW_CreatureBoxRule(0, 1, lo, hi);
    assert(near(lo[2], 36.06f) && near(hi[2], 109.69f) && near(height, 73.62f) && near(lo[0], -25.75f));

    memset(&s, 0, sizeof s);
    s.fCombatAngleXY = 60; s.fCombatAngleZ = 60;          /* Morrowind.esm */
    aw_creature_box.value = 1;
    player = &ents[0];
    memset(player, 0, sizeof *player);
    player->v.view_ofs[2] = 22;
    /* the playground: the racer 40 units ahead, its origin 16 units under the player's (a combat playground session on
     * the v0.0.69 release image: the racer at 13 -128 -114 against the player's -98) */
    racer = actor(1, 1, "progs/c_64031b3f740e_k.mdl", "cliff racer", 40, 0, -16, 0);
    rat = actor(2, 2, "progs/c_6f3c7d2e0a11_k.mdl", "rat", 30, 10, 0, 2);
    person = actor(3, 3, "progs/n_0123456789ab.mdl", "fargoth", -40, 0, 0, 0);

    /* the view on the racer's drawn body: its middle, 72.9 over its origin */
    eye[0] = 0; eye[1] = 0; eye[2] = 22;
    f[0] = 40; f[1] = 0; f[2] = -16 + 72.9f - 22;
    len = (float)sqrt(f[0]*f[0] + f[2]*f[2]); f[0] /= len; f[2] /= len;
    to[0] = 40; to[1] = 0; to[2] = -16;                     /* feet to feet (both boxes start at their origin) */
    for (r = 0; r <= 1; r++)
    {
        int named, contact;
        aw_creature_box.value = (float)r;
        named = aimed(racer, eye, f, &at);
        contact = AW_CombatContact(&s, to, 22, AW_CreatureContactHeight(racer), 20, -16, 32, 64, f);
        printf("aw_creature_box %d: the view on the racer's body %s it (aim box z %.2f..%.2f), contact height %.2f: the "
               "swing %s\n", r, named ? "names" : "misses",
               AW_CreatureOwnBox(racer, lo, hi) ? lo[2] : racer->v.mins[2],
               AW_CreatureOwnBox(racer, lo, hi) ? hi[2] : racer->v.maxs[2], AW_CreatureContactHeight(racer),
               contact ? "connects" : "does not connect");
        assert(named == r && contact == r);
    }
    /* the view under the body, where only the tail chain is drawn: the person box named it before; its own box does not
     * reach down there */
    f[0] = 40; f[1] = 0; f[2] = -16 + 16 - 22;
    len = (float)sqrt(f[0]*f[0] + f[2]*f[2]); f[0] /= len; f[2] /= len;
    aw_creature_box.value = 0; assert(aimed(racer, eye, f, &at));
    aw_creature_box.value = 1; assert(!aimed(racer, eye, f, &at));

    /* the rat at scale 2: its own box doubled, its contact height twice its half height (14.88 x 2) */
    assert(AW_CreatureOwnBox(rat, lo, hi) && near(hi[2], 29.75f) && near(lo[1], -29.88f));
    assert(near(AW_CreatureContactHeight(rat), 29.75f));
    /* a person keeps the box he was given; so does a creature whose edict now has another model */
    assert(!AW_CreatureOwnBox(person, lo, hi) && near(AW_CreatureContactHeight(person), 33.25f));
    racer->v.modelindex = 3;
    assert(!AW_CreatureOwnBox(racer, lo, hi) && near(AW_CreatureContactHeight(racer), 33.25f));
    racer->v.modelindex = 1;
    assert(AW_CreatureOwnBox(racer, lo, hi));
    /* the setting off: the person box for every actor */
    aw_creature_box.value = 0;
    assert(!AW_CreatureOwnBox(rat, lo, hi) && near(AW_CreatureContactHeight(rat), 33.25f));
    /* no table (an image without one): nothing changes */
    aw_creature_box.value = 1;
    assert(!AW_CreatureBoxDecode(NULL, 0));
    assert(!AW_CreatureOwnBox(racer, lo, hi) && near(AW_CreatureContactHeight(racer), 33.25f));
    puts("creature box: OK");
    return 0;
}
