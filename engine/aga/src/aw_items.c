/* Carried items on a hand bone's per-frame tag (aw_items.h; tools/npc_items.py). */
#ifdef AW_ITEMS_HOST_TEST
#include <string.h>
float Q_SinRad(float radians);
float Q_CosRad(float radians);
#else
#include <stdint.h>
#include "quakedef.h"
#include "aw_anim.h"
#include "aw_skel.h"
#include "aw_torch.h"
#include "aw_weather.h"
#endif
#include "aw_items.h"
#include "aw_tryalloc.h"

/* A decimal number "-12.345" (the tag writer's %.3f); no library float parsing. */
static int number(const char **p,float *out) {
    const char *s=*p;float v=0,scale=1;int neg=0,digits=0;
    while(*s==' ')s++;
    if(*s=='-'){neg=1;s++;}
    while(*s>='0' && *s<='9'){v=v*10+(float)(*s-'0');s++;digits++;}
    if(*s=='.'){s++;while(*s>='0' && *s<='9'){scale*=.1f;v+=(float)(*s-'0')*scale;s++;digits++;}}
    if(!digits || v>100000.f)return 0;
    *out=neg?-v:v;*p=s;return 1;
}
static const char *line_end(const char *p) {while(*p && *p!='\n')p++;return p;}

/* The "weapon <path|->" and "shield <path|->" lines of both tag forms. */
static int item_paths(const char **pp,char paths[AW_ITEMS_KINDS][AW_ITEMS_PATH]) {
    static const char *const kind[AW_ITEMS_KINDS]={"weapon ","shield "};
    const char *p=*pp,*e;int i,k,n;
    for(k=0;k<AW_ITEMS_KINDS;k++){
        if(strncmp(p,kind[k],7))return 0;
        p+=7;e=line_end(p);n=(int)(e-p);if(n>0 && p[n-1]=='\r')n--;
        if(n<1 || n>=AW_ITEMS_PATH)return 0;
        if(n==1 && *p=='-')paths[k][0]=0;
        else{
            for(i=0;i<n;i++)if(p[i]<=' ' || p[i]>'~' || (p[i]=='.' && p[i+1]=='.'))return 0;
            memcpy(paths[k],p,(size_t)n);paths[k][n]=0;
        }
        p=*e?e+1:e;
    }
    *pp=p;return 1;
}

int AW_ItemsParse(const char *text,int numframes,float *rows,int maxframes,char paths[AW_ITEMS_KINDS][AW_ITEMS_PATH]) {
    const char *p=text;float f;int frames,i,k;
    if(strncmp(p,"AWTG1 ",6))return 0;
    p+=6;if(!number(&p,&f) || f<1 || f>AW_ITEMS_MAX_FRAMES || f>maxframes)return 0;
    frames=(int)f;if(frames!=numframes)return 0;
    p=line_end(p);if(*p)p++;
    if(!item_paths(&p,paths))return 0;
    for(i=0;i<frames;i++){
        for(k=0;k<AW_ITEMS_ROW;k++)if(!number(&p,&rows[i*AW_ITEMS_ROW+k]))return 0;
        while(*p==' ' || *p=='\r')p++;
        if(*p!='\n' && *p)return 0;
        if(*p)p++;
    }
    return frames;
}

int AW_ItemsParseSkel(const char *text,int numframes,char paths[AW_ITEMS_KINDS][AW_ITEMS_PATH],int bones[AW_ITEMS_KINDS],
                      float scale[3],char light[AW_ITEMS_PATH],float emitter[3],int *has_emitter) {
    const char *p=text;float f;int frames,k;
    if(has_emitter)*has_emitter=0;
    if(light)light[0]=0;
    if(strncmp(p,"AWTS1 ",6))return 0;
    p+=6;if(!number(&p,&f) || f<1 || f>AW_ITEMS_MAX_SKEL_FRAMES)return 0;
    frames=(int)f;if(frames!=numframes)return 0;
    p=line_end(p);if(*p)p++;
    if(!item_paths(&p,paths) || strncmp(p,"bones ",6))return 0;
    p+=6;
    for(k=0;k<AW_ITEMS_KINDS;k++){
        if(!number(&p,&f) || f<-1 || f>=AW_ITEMS_MAX_BONES || f!=(float)(int)f)return 0;
        bones[k]=(int)f;
    }
    p=line_end(p);if(*p)p++;
    if(strncmp(p,"scale ",6))return 0;
    p+=6;
    for(k=0;k<3;k++)if(!number(&p,&scale[k]) || !(scale[k]>0))return 0;
    /* optional: a carried light (a guard's torch; SKEL-ITEM-TAGS-52), its model on the shield bone and its flame
     * point in that bone's space; it takes the shield hand while torches are carried (night, or forced) */
    p=line_end(p);if(*p)p++;
    if(!strncmp(p,"light ",6)){
        const char *e;float pt[3];int n,i;
        p+=6;e=line_end(p);n=(int)(e-p);if(n>0 && p[n-1]=='\r')n--;
        if(n<1 || n>=AW_ITEMS_PATH || bones[1]<0)return 0;
        for(i=0;i<n;i++)if(p[i]<=' ' || p[i]>'~' || (p[i]=='.' && p[i+1]=='.'))return 0;
        if(light){memcpy(light,p,(size_t)n);light[n]=0;}
        p=*e?e+1:e;
        if(strncmp(p,"emitter ",8))return 0;
        p+=8;
        for(k=0;k<3;k++)if(!number(&p,&pt[k]))return 0;
        if(emitter)for(k=0;k<3;k++)emitter[k]=pt[k];
        if(has_emitter)*has_emitter=1;
    }
    return frames;
}

/* GUARD-WEAPON-INVISIBLE-65: the frame count a model's tag is read against. NUMFRAMES is the model's when it is
 * known; 0 when it is not: a model registered by name only, as a layout's mover is at spawn (aw_anim.c lazy_index,
 * Mod_FindName: nothing is loaded, and a reused slot still holds the count of the model it held before). Not known:
 * the tag's own declared count, of either form (AWTS1 skeletal, AWTG1 rows), which the engine checks against the
 * model once it is loaded and worn (frames_match), as the row form's movers are read since ANIMKIT-ITEM-TAG-FRAMES-35.
 * 0: no tag, or no valid count. Before, the skeletal form was parsed against the unknown count, so the tag of every
 * skeletal mover was refused and its actor fought with nothing drawn in its hands (the opening's people, whose
 * layouts name an actor-library model as their mover). Declared here and in its fixture, not in aw_items.h: that
 * header is read by the build stages that check the engine's limits (tools/map_engine_limits.py). */
int AW_ItemsTagFrames(const char *text,int numframes);
int AW_ItemsTagFrames(const char *text,int numframes) {
    const char *p=text;float f;int skel;
    if(numframes>0)return numframes;
    if(!p || numframes<0)return 0;
    skel=!strncmp(p,"AWTS1 ",6);
    if(!skel && strncmp(p,"AWTG1 ",6))return 0;
    p+=6;
    if(!number(&p,&f) || f<1 || f>(skel?AW_ITEMS_MAX_SKEL_FRAMES:AW_ITEMS_MAX_FRAMES) || f!=(float)(int)f)return 0;
    return (int)f;
}

void AW_ItemsPose(const float *tag6,const float origin[3],float yaw,float out_origin[3],float out_angles[3]) {
    float r=yaw*(float)(3.14159265358979323846/180.0),c=Q_CosRad(r),s=Q_SinRad(r);
    out_origin[0]=origin[0]+c*tag6[0]-s*tag6[1];
    out_origin[1]=origin[1]+s*tag6[0]+c*tag6[1];
    out_origin[2]=origin[2]+tag6[2];
    /* r_alias.c R_AliasSetUpTransform negates an alias entity's pitch before AngleVectors,
     * so the entity carries minus the tag's (true AngleVectors) pitch. */
    out_angles[0]=-tag6[3];out_angles[1]=tag6[4]+yaw;out_angles[2]=tag6[5];
}

/* NPC-WEAPON-GRIP-WRONG-69: held items follow the frame the actor is SENT with. The fight, the walk and the idle
 * think pose an actor's items from the frame they set (SV_Physics); just before the send the state pick moves a
 * skeletal actor's frame into the group of its weapon (aw_animkit.c AW_AnimPickPreSend), so the body was drawn at one
 * frame and its weapon posed from another: the weapon hung where the hand of the driver's pose was, up to an arm's
 * length from the drawn hand. The original hangs the weapon on its bone, a child of the bone's node, so it moves with
 * the bone in every frame (rule from OpenMW apps/openmw/mwrender/npcanimation.cpp insertBoundedPart and showWeapons,
 * actoranimation.cpp attachMesh, creatureanimation.cpp updatePart; read, not copied). AW_ItemsStale: 1 when a set
 * posed at POSED_FRAME, POSED (origin x y z, yaw) is not where the actor is now. */
int AW_ItemsStale(int posed_frame,const float posed[4],int frame,const float origin[3],float yaw);
int AW_ItemsStale(int posed_frame,const float posed[4],int frame,const float origin[3],float yaw) {
    return posed_frame!=frame || posed[0]!=origin[0] || posed[1]!=origin[1] || posed[2]!=origin[2] || posed[3]!=yaw;
}
/* 1 for a group played with a weapon or the fists readied (the original's stance suffixes: idle1h, runforward2c,
 * walkback2w, turnlefthh, ...; a view's own prefix "f:" is the caller's to skip). An actor in one never shields its
 * eyes from a storm: the storm pose plays only with no upper-body action (rule from OpenMW
 * apps/openmw/mwmechanics/character.cpp updateIdleStormState, the upper body state test; read, not copied), and the
 * arm layer would lift the weapon hand off its weapon. */
int AW_ItemsStanceGroup(const char *name);
int AW_ItemsStanceGroup(const char *name) {
    static const char *const suffix[]={"1h","2c","2w","hh"};
    int n=name?(int)strlen(name):0,k;
    if(n<3)return 0;
    for(k=0;k<4;k++)if(name[n-2]==suffix[k][0] && name[n-1]==suffix[k][1])return 1;
    return 0;
}

/* HELD-ITEM-TABLE-FULL-69: the entry a new model's tag table takes. USED of SIZE entries hold a table; FLAGS, one per
 * entry in use: AW_ITEMS_SLOT_SKEL its table is the skeletal form (no rows on the level's memory, so the entry can be
 * given to another model), AW_ITEMS_SLOT_BUSY a live actor stands on, wears or may wear its model, or carries its
 * light. A free entry first; in a full table the first skeletal entry nobody uses; -1: every entry is in use. Before,
 * a full table took no new model at all: a CHIM session is one level (the island and every room it joins), so every
 * armed actor met after the level's 64th distinct armed model drew no weapon, shield or torch until the next load. */
#define AW_ITEMS_SLOT_SKEL 1
#define AW_ITEMS_SLOT_BUSY 2
int AW_ItemsTableSlot(int used,int size,const unsigned char *flags);
int AW_ItemsTableSlot(int used,int size,const unsigned char *flags) {
    int k;
    if(used<0 || size<1 || used>size)return -1;
    if(used<size)return used;
    for(k=0;k<used;k++)if((flags[k]&AW_ITEMS_SLOT_SKEL) && !(flags[k]&AW_ITEMS_SLOT_BUSY))return k;
    return -1;
}

unsigned AW_ItemsPathHash(const char *s) {
    unsigned h=2166136261u;
    if(!s)return 0;
    while(*s)h=(h^(unsigned char)*s++)*16777619u;
    return h;
}
/* A held item's model is an item model: its path has an "items/" folder (tools/npc_items.py). */
int AW_ItemsIsItemPath(const char *s) {
    const char *p;
    if(!s)return 0;
    for(p=s;(p=strstr(p,"items/"))!=NULL;p++)if(p==s || p[-1]=='/')return 1;
    return 0;
}

/* ---- NPC-CARRIED-LIGHTS-ONLY-GUARDS-69 / NPC-TORCH-NOT-PUT-AWAY-69: every actor that carries a light ----
 * The original's rule, read in OpenMW and written down before this code (read, not copied):
 *  - apps/openmw/mwmechanics/actors.cpp updateEquippedLight 1053-1109, called once a second (updateEquippedLightInterval
 *    1.0, 1527-1539) for every live actor with an inventory (1669-1670; NPCs, and creatures with the weapon-and-shield
 *    flag, mwclass/creature.cpp 476-479; a dead one is skipped, 1594): a non-player actor whose inventory holds a light
 *    it can equip (the can-carry flag, mwclass/light.cpp 235-242; the first one, 1067-1069) equips it while the world
 *    says torches are out (mayEquip): out of a fight the light wins over anything else in the left hand (1074-1079); in
 *    a fight a shield comes first when the left hand is empty or holds a light (1080-1086), the light only when the
 *    hand is still empty (1088-1094); otherwise (by day) a held light is put away and a shield taken up (1097-1108).
 *  - 1137-1146: a held light goes out in water, NPCs' too: it is removed from the inventory.
 *  - apps/openmw/mwworld/worldimp.cpp useTorches 3086-3104, at the PLAYER's cell for every actor (actors.cpp 1543):
 *    outdoors WeatherManager::useTorches (mwworld/weather.cpp 1023-1028): the hour before Weather_Sunrise_Time (6) or
 *    after the night start, Weather_Sunset_Time + Weather_Sunset_Duration (18 + 2 = 20; weather.cpp 710, files/
 *    openmw.cfg 214-217), and the weather in effect lets torches out (canUseTorches, files/data-mw/scripts/omw/
 *    esmfallbacks.lua 201-211, 318: clear, cloudy, foggy, overcast and the ash storm do; rain, thunder, blight, snow and
 *    blizzard do not); indoors (a quasi-exterior counts as indoors) at any hour when sleeping is allowed there (no
 *    NoSleep flag) and the cell's ambient light R + G + B is at most 201.
 *  - apps/openmw/mwrender/npcanimation.cpp updateCarriedLeftVisible 984-1007, showCarriedLeft 1009-1032: the left hand
 *    is not drawn while the readied weapon takes both hands (mwworld/store.cpp 890-923: two-handed blades, blunts, axes,
 *    spears, the bow, the crossbow, the fists and a readied spell); a held light is drawn as its own mesh with its own
 *    light (addExtraLight), the "torch" group on the left arm.
 * Ours, before (v0.0.69-dev8): only actor models whose tag named the standard torch (the guard classes, tools/
 * prepare_guard_torches.py guard_eligibility) carried a light, never indoors, put away in an ash storm too, the torch
 * replaced the shield in a fight, and nothing happened in water. */
#define AW_ITEMS_LEFT_NONE 0
#define AW_ITEMS_LEFT_LIGHT 1
#define AW_ITEMS_LEFT_SHIELD 2
/* What the left hand of an actor holds and shows. LIGHT: it carries a light it can equip; OUT: torches are out now
 * (aw_guard_torch.c AW_GuardTorchWanted: AW_CarriedLightsOut, or forced); FIGHTING: it fights; SHIELD: it has a shield; HIDES: the weapon it fights with hides the left
 * hand (AW_ItemsWeaponHidesLeft; only while drawn, so only in a fight); IN_WATER: it is in water (a held light goes
 * out). Declared here and in its fixture (tests/aga_items_lights_test.c), not in aw_items.h: that header is read by a
 * build stage (tools/map_engine_limits.py). */
int AW_ItemsLeftHand(int light,int out,int fighting,int shield,int hides,int in_water);
int AW_ItemsLeftHand(int light,int out,int fighting,int shield,int hides,int in_water) {
    int held;
    if(!out)held=shield?AW_ITEMS_LEFT_SHIELD:AW_ITEMS_LEFT_NONE;                 /* by day: the light put away */
    else if(!fighting)held=light?AW_ITEMS_LEFT_LIGHT:shield?AW_ITEMS_LEFT_SHIELD:AW_ITEMS_LEFT_NONE;
    else held=shield?AW_ITEMS_LEFT_SHIELD:light?AW_ITEMS_LEFT_LIGHT:AW_ITEMS_LEFT_NONE;   /* a fight: the shield first */
    if(fighting && hides)return AW_ITEMS_LEFT_NONE;          /* a two-handed draw hides whatever the left hand holds */
    if(held==AW_ITEMS_LEFT_LIGHT && in_water)return AW_ITEMS_LEFT_NONE;                   /* it goes out */
    return held;
}
/* 1 when a drawn weapon of WPDT TYPE takes both hands and so hides the left one: the two-handed long blade 2, blunts 4
 * and 5, spear 6, axe 8, the bow 9 and the crossbow 10, and -1, no weapon: the fists; 0 for the one-handed 0, 1, 3, 7,
 * the thrown 11 and anything else (OpenMW apps/openmw/mwworld/store.cpp Store<ESM::WeaponType>::setUp 890-923). */
int AW_ItemsWeaponHidesLeft(int type);
int AW_ItemsWeaponHidesLeft(int type) {
    switch(type){
    case -1:case 2:case 4:case 5:case 6:case 8:case 9:case 10:return 1;
    default:return 0;
    }
}
/* (When torches are out: the hours, the weather, the rooms and the light budget: aw_guard_torch.c AW_CarriedLightsOut.)
 * The actor's own scale (weight, weight, height x the map scale) of a skeletal model, as its tag would give it: the
 * model's MDL scale over its skeletal block's pose step (aw_skel.h: the pose step is the model's scale divided by the
 * actor's own; every tag of the v0.0.69-dev7 image agrees, 1,733 of 1,733). 0 when a step is not usable. */
int AW_ItemsActorScale(const float mdl_scale[3],const float pose_step[3],float out[3]);
int AW_ItemsActorScale(const float mdl_scale[3],const float pose_step[3],float out[3]) {
    int k;
    for(k=0;k<3;k++){
        if(!(pose_step[k]>1e-6f) || !(mdl_scale[k]>0))return 0;
        out[k]=mdl_scale[k]/pose_step[k];
        if(!(out[k]>.01f && out[k]<4))return 0;
    }
    return 1;
}

/* ACTOR-HELD-ITEM-NOT-RACE-SCALED-69: the drawn size of an item an actor holds. The original's item is a child of its
 * bone and takes the actor's own scale with the skeleton, the race's weight on the two flat axes and its height on the
 * vertical (OpenMW 0.53 apps/openmw/mwrender/actoranimation.cpp attachMesh 69-87 under the scaled root; read, not
 * copied); every item here kept the one size it was baked at (0.25, tools/npc_items.py), whatever the race: an Imperial
 * guard's sword (weight 1.1, height 1.02) a tenth too small. An alias entity takes one uniform scale (aw_scale, the
 * client draws it: AWU_SCALE), and the skeleton's scale does not keep its axes on an item turned in the hand, so the
 * item takes the mean of the actor's three: SCALE the actor's own (weight, weight, height x the map's 0.25, its tag's
 * "scale" line). 1 when the scale is not usable or within a hundredth of 1 (nothing sent). Pure; declared here and in
 * its fixture, not in aw_items.h (a build stage reads that header). */
#define ITEMS_MAP_SCALE .25f
float AW_ItemsHeldScale(const float scale[3]);
float AW_ItemsHeldScale(const float scale[3]) {
    float s;
    if(!scale || !(scale[0]>0) || !(scale[1]>0) || !(scale[2]>0))return 1;
    s=(scale[0]+scale[1]+scale[2])/(3*ITEMS_MAP_SCALE);
    if(!(s>.5f && s<2) || (s>.99f && s<1.01f))return 1;
    return s;
}

/* ---- ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69 (v0.0.72): what an actor holds follows its record while it holds it ----
 * The original draws what the inventory's two slots hold, every time they change (OpenMW 0.51 apps/openmw/mwrender/
 * npcanimation.cpp updateParts: the parts are made again from the inventory store's slots; showWeapons and
 * showCarriedLeft): a weapon or a shield taken from a body, stolen, or removed by a script leaves the hand at once.
 * Here an actor's held set was chosen at its spawn from its record and stayed until its fight ended, so a body kept
 * drawing the sword the player had just taken from it. Per edict: the item rows of the weapon and the shield its
 * record has equipped (-1 none) and which of them it no longer has. Pure, native-tested (tests/aga_items_taken_test.c);
 * declared here and in its fixture, not in aw_items.h (a build stage reads that header). */
typedef struct {short row[AW_ITEMS_KINDS];unsigned char gone;} aw_items_own_t;
/* at a spawn: ROWS the item rows (AITM) of the weapon and the shield (-1 none), LEFT how many of each the record has
 * now (a record that cannot say: 1); an item it has none of is gone from the start (a body whose sword was taken before
 * its place was loaded again) */
void AW_ItemsOwnSet(aw_items_own_t *o,const int rows[AW_ITEMS_KINDS],const int left[AW_ITEMS_KINDS]);
void AW_ItemsOwnSet(aw_items_own_t *o,const int rows[AW_ITEMS_KINDS],const int left[AW_ITEMS_KINDS]) {
    int k;
    o->gone=0;
    for(k=0;k<AW_ITEMS_KINDS;k++){
        o->row[k]=(short)(rows && rows[k]>=0 && rows[k]<0x7fff?rows[k]:-1);
        if(o->row[k]>=0 && left && left[k]<=0)o->gone|=(unsigned char)(1<<k);
    }
}
/* the record's count of ITEM is LEFT now: the kinds (bit k) that leave the hands now; a kind put back (LEFT above 0
 * again) is the actor's to show again from its next show */
int AW_ItemsOwnChanged(aw_items_own_t *o,int item,int left);
int AW_ItemsOwnChanged(aw_items_own_t *o,int item,int left) {
    int k,out=0;
    if(item<0)return 0;
    for(k=0;k<AW_ITEMS_KINDS;k++){
        if(o->row[k]!=item)continue;
        if(left>0)o->gone&=(unsigned char)~(1<<k);
        else if(!(o->gone&(1<<k))){o->gone|=(unsigned char)(1<<k);out|=1<<k;}
    }
    return out;
}
/* 1 while kind K is the actor's to show: it still has the item, or nothing is known of it */
int AW_ItemsOwnShows(const aw_items_own_t *o,int k);
int AW_ItemsOwnShows(const aw_items_own_t *o,int k) {return k<0 || k>=AW_ITEMS_KINDS || !(o->gone&(1<<k));}

/* FIGHT-FRAMES-REOPEN-MODELS-74 (v0.0.76): the animation table a held set is posed on, with nothing read from disk for
 * it. HEADER: the actor's model's header when the model is in memory (NULL when it is not), HEADER_TABLE the table that
 * header names; *KEPT the table the set's model was posed on last (set here from the header), KEPT_LIVE 1 while the
 * table store still holds that table. 1: *OUT is the table; 0: the model has none (no bones: the set goes, as before);
 * -1: neither the model nor its table is in memory now, and the set stays where it was posed. Declared where it is
 * called (below, tests/aga_fight_frames_cache_test.c), not in aw_items.h (a build stage reads that header). */
int AW_ItemsBonesTable(const void *header,const void *header_table,const void **kept,int kept_live,const void **out);
int AW_ItemsBonesTable(const void *header,const void *header_table,const void **kept,int kept_live,const void **out) {
    *out=NULL;
    if(header){*kept=header_table;*out=header_table;return header_table?1:0;}
    if(*kept && kept_live){*out=*kept;return 1;}
    return -1;
}

#ifndef AW_ITEMS_HOST_TEST
/* One tag table per actor model in use, reset per level (like aw_anim.c's layouts);
 * rows live on the hunk, which the level owns. */
#define TABLE 64
/* rows: a baked model's tag rows; or skel: a skeletal model's item bones and actor scale (rows NULL). */
typedef struct {model_t *model;int frames;float *rows;int item[AW_ITEMS_KINDS];
               int skel,bone[AW_ITEMS_KINDS];float scale[3];
               float emitter[3];int has_emitter,light_item;   /* a carried light (guard torch) */
               unsigned item_hash[AW_ITEMS_KINDS];   /* the tag's own item paths (HELD-WEAPON-WRONG-MODEL-62) */
               int given,told;                       /* the model's count prep had (0: not known), a mismatch said */
               int unloaded;                         /* the tag names items that were not loaded (prep LOAD 0) */
               const void *bones;} aw_items_entry_t; /* the table its sets were posed on last (bones_table) */
static aw_items_entry_t table[TABLE];
static int used;
static int rows_first;   /* 1 while a set made now is posed: from its model, read when not in memory (bones_table) */
static int by_own_count,full_spawns;   /* tables read with the tag's own count; spawns that found the table full */
static int reclaims;                   /* entries of models nobody used, given to another model (HELD-ITEM-TABLE-FULL-69) */
static unsigned char slot_flags[TABLE];   /* per entry: skeletal, in use (AW_ItemsTableSlot), as of the last scan */
static double slot_scan_time=-1;          /* the server time of that scan (-1: none this level) */
static int slot_scans;
static model_t *level_world;
/* precache names live through the level. 256: the game data has 235 weapon and shield meshes, and an actor's own
 * items (below) can name any of them in one session; 128 held the tags' item models only */
#define NAMES 256
static char names[NAMES][AW_ITEMS_PATH];
static int named,names_full;
/* ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69: what each actor holds comes from its own record, not from its model. The
 * tag beside a model named ONE weapon and shield for every actor drawn with that model, chosen when the game was
 * built: actors sharing a model could not hold different weapons, a ranged fighter held its melee weapon, and a
 * creature (one model per mesh, many records) held nothing. Now the actor's record says which weapon and shield it
 * has equipped (aw_items_held: the actor table's row, aw_actorstate.c AW_ActorHeldModels) and the tag gives the bones
 * and the scale; the original draws what the inventory's two slots hold (rule from OpenMW
 * apps/openmw/mwrender/npcanimation.cpp showWeapons, showCarriedLeft and creatureanimation.cpp updateParts; read, not
 * copied). own_item: per edict, the precache index of its weapon and its shield (0 none), valid while own_known; an
 * actor whose record cannot say (no actor table, a table without the held models, no row) keeps its tag's items.
 * 5 bytes an edict (3,000 bytes for 600), set at the actor's spawn, cleared with the level. */
int (*aw_items_held)(edict_t *actor,char weapon[AW_ITEMS_PATH],char shield[AW_ITEMS_PATH]);
static short own_item[MAX_EDICTS][AW_ITEMS_KINDS];
static unsigned char own_known[MAX_EDICTS];
/* v0.0.72: the record's rows of those two and which it no longer has (AW_ItemsOwnSet above; 6 bytes an edict, 3,600 for
 * 600), asked at the spawn with them (aw_items_held_rows: the actor table's rows and the live record's counts; NULL in
 * the tools' tests: nothing is known, everything shows as before), changed by AW_ItemsRecordChanged. HELD_BITS: one
 * bit per item row modulo 1,024 that some actor of the level holds, so the record's every other change (an arrow
 * spent, a trade) is turned away by one bit test. */
int (*aw_items_held_rows)(edict_t *actor,int rows[AW_ITEMS_KINDS],int left[AW_ITEMS_KINDS]);
static aw_items_own_t own_state[MAX_EDICTS];
#define HELD_BITS 1024
static unsigned char held_bits[HELD_BITS/8];
static unsigned long own_gone_shown,own_gone_lights,own_gone_at_spawn;   /* dbg animkit pick */
static int own_actors,own_tag_actors;   /* spawns whose items came from their record; from their model's tag */
static unsigned long stick_armed;       /* models without a tag given the stick figure's entry for their record's items */
/* ARENA-RANGED-NO-AMMO-69: the weapons a fighter whose record holds a bow, crossbow or thrown weapon may take up when
 * its rounds run out (its record's carried melee weapons, its best first: aw_items_spares, set by aw_combat.c; NULL in
 * the tools' tests: none). Their models are loaded at its spawn, the only time an item model may be (precache), and
 * AW_ItemsWield puts one into its hand in the fight, as the original's inventory equips the weapon it rated best
 * (OpenMW apps/openmw/mwmechanics/aicombataction.cpp ActionWeapon::prepare; read, not copied). One shared list of
 * SPARES rows (6 bytes each, emptied with the level), SPARES_EACH an actor; an edict's rows go when it is prepared
 * again; a full list takes the rows of edicts that are gone, else the spare is not loaded (counted: spares_full).
 * MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.74): the bound weapons an actor's spells can give it come first in its rows (the
 * one it casts is in its hand at once), so an actor has up to 4 (two bound weapons and two melee weapons of a ranged
 * fighter; 2 before); a bound weapon's model is one model of the level whoever holds it (precache finds it). */
#define SPARES 64
#define SPARES_EACH 4
int (*aw_items_spares)(edict_t *actor,unsigned short *items,char paths[][AW_ITEMS_PATH],int max);
static struct {short edict,model;unsigned short item;} spares[SPARES];
static int spare_count,spares_full;
#define CARRIERS AW_ITEMS_CARRIERS
/* NPC-CARRIED-LIGHTS-ONLY-GUARDS-69: every actor whose own record carries a light it can equip is a carrier (asked at
 * its spawn: aw_items_light, aw_mwhost.c, the actor table's item rows, aw_actorstate.c AW_ActorCarriedLight), not only
 * the actor models whose tag names the guard torch. Its light is its own: the item model of the light's own mesh,
 * placed on the shield bone by the light's held file (aw_torch.h aw_held_light_t, progs/items/m<hex>.hld, tools/
 * held_lights.py: its carried place and its flames), as the player's own held light is; a carrier whose tag names the
 * torch keeps that torch item (the guards: their record's light is the torch's mesh, prepare_guard_torches.py
 * guard_eligibility refuses any other), and an actor whose record cannot say keeps its tag's torch as before. The
 * light's model is precached at the spawn (a level's own light models: LIGHT_MODELS, each held file read once).
 * 1 KB a level for the light models' files; per carrier about 80 bytes. */
#define LIGHT_MODELS 8            /* the three masters' carriers hold 2 distinct light meshes (the torch, a lantern) */
static struct {int index;int ok;aw_held_light_t held;} light_models[LIGHT_MODELS];
static int light_model_count;
int (*aw_items_light)(edict_t *actor,char model[AW_ITEMS_PATH],int light[6]);
int (*aw_items_light_out)(edict_t *actor,int item);
typedef struct {
    edict_t *actor,*light;int table;
    int item;                     /* the light's model: a precache index */
    int own;                      /* its light_models entry; -1 the torch of its model's tag */
    int radius,torch_radius,flags,record_item,count,weapon;   /* its record's light (aw_items_light's six) */
    float water_at;               /* the server time of its next look at the water (once a second, as the original) */
    int wet;                      /* it was in water at that look */
} carrier_t;
static carrier_t carriers[CARRIERS];
static struct {int frame;float at[4];} carrier_posed[CARRIERS];   /* what each light was posed at (AW_ItemsPreSend) */
static int carrier_count;
static model_t *carrier_world;
/* per edict: the carrier (its index + 1) whose light that edict is, and the carrier an actor is that holds its light
 * now (the renderer's arm pose, AW_ItemsTorchLayer; the flame drawer, AW_ItemsCarriedLight); 0 none. 2 bytes an edict. */
static unsigned char light_of_edict[MAX_EDICTS],holding_of_edict[MAX_EDICTS];
static unsigned long carried_derived,carried_own,carried_tag,carried_out_water,carried_swaps;   /* dbg guardtorch */
/* HELD-ITEM-NAME-HUNK-GROWS-68: the class name of every item edict, made once a level (ED_NewString puts each copy on
 * the level's memory, 32 bytes for every weapon, shield and light shown until the map changed; a light taken out every
 * evening and put away every morning made one more each time) */
static int item_class;
static model_t *item_class_world;
static int item_classname(void) {
    if(!item_class || item_class_world!=sv.worldmodel){item_class=ED_NewString("aw_item")-pr_strings;item_class_world=sv.worldmodel;}
    return item_class;
}
/* NPC-WEAPON-GRIP-WRONG-69: the item sets shown now (AW_ItemsShow .. AW_ItemsHide), each with the frame and the place
 * it was posed at, so AW_ItemsPreSend poses again exactly those whose actor is sent otherwise. items: the caller's own
 * array (a fight slot's, a stage actor's), the set's identity. As many as can be shown: the fight's slots and the
 * animation stage's cast. 28 bytes a set. */
#define AW_ITEMS_SHOWN 48
static struct {edict_t *actor;edict_t **items;int frame;float at[4];} shown[AW_ITEMS_SHOWN];
static int shown_count;
static unsigned long presend_sets,presend_lights;   /* posed again at the sent frame since the level began */
static float presend_far;                           /* the largest move of an item by it, units */
static int shown_of(edict_t **items) {
    int i;
    for(i=0;i<shown_count;i++)if(shown[i].items==items)return i;
    return -1;
}
static void shown_drop(edict_t **items) {
    int i=shown_of(items);
    if(i>=0)shown[i]=shown[--shown_count];
}
static int pose_key(edict_t *actor);
static void posed_at(edict_t *actor,int *frame,float at[4]) {
    *frame=pose_key(actor);   /* the frame, and a torso layer's frame in it (ACTOR-DRAW-STOPS-LEGS-69) */
    at[0]=actor->v.origin[0];at[1]=actor->v.origin[1];at[2]=actor->v.origin[2];at[3]=actor->v.angles[1];
}
/* NPC-WEREWOLF-NO-MODEL-66 (v0.0.68): an NPC a script turned into a werewolf holds nothing, its weapon, shield and
 * carried light neither shown nor kept (the original's setWerewolf takes every item off any actor: OpenMW 0.51
 * mwmechanics/mechanicsmanagerimp.cpp 1880-1908, read not copied); it is drawn as the werewolf (aw_view.c). Set by
 * aw_mwhost.c (AW_MwscriptWerewolfNpc); NULL: nobody is turned (the tools' tests). */
int (*aw_items_werewolf)(edict_t *actor);
static int turned(edict_t *actor) {return aw_items_werewolf && aw_items_werewolf(actor);}

/* HELD-WEAPON-WRONG-MODEL-62: the tables hold precache indices of one server. A reload of the same world (the opening
 * skipped with `dbg aw hors 0` reloads Seyda Neen) keeps sv.worldmodel, so the worldmodel test alone kept the opening's
 * indices, which then named other models of the new precache (a guard drew an opening NPC as his weapon). Every new
 * server clears them (SV_SpawnServer, beside AW_AnimSceneReset). */
void AW_ItemsSceneReset(void) {
    used=0;named=0;memset(table,0,sizeof(table));level_world=NULL;by_own_count=full_spawns=0;
    reclaims=slot_scans=0;slot_scan_time=-1;
    memset(own_known,0,sizeof(own_known));own_actors=own_tag_actors=names_full=0;stick_armed=0;
    memset(held_bits,0,sizeof(held_bits));own_gone_shown=own_gone_lights=own_gone_at_spawn=0;   /* v0.0.72 */
    carrier_count=0;memset(carriers,0,sizeof(carriers));carrier_world=NULL;
    shown_count=0;memset(shown,0,sizeof(shown));presend_sets=presend_lights=0;presend_far=0;
    /* NPC-CARRIED-LIGHTS-ONLY-GUARDS-69: the light models and their edicts go with the server, the class name too */
    light_model_count=0;memset(light_models,0,sizeof(light_models));
    memset(light_of_edict,0,sizeof(light_of_edict));memset(holding_of_edict,0,sizeof(holding_of_edict));
    carried_derived=carried_own=carried_tag=carried_out_water=carried_swaps=0;
    item_class=0;item_class_world=NULL;
    spare_count=spares_full=0;   /* ARENA-RANGED-NO-AMMO-69: their precache indices were this server's */
}

static void level_check(void) {
    R_AliasTorchLayer=AW_ItemsTorchLayer;   /* the renderer poses a torch-holding guard's arm (r_alias.c) */
    R_AliasStormLayer=AW_ItemsStormLayer;   /* and an actor's eye-shielding arm in an ash or blight storm */
    if(level_world!=sv.worldmodel){
        level_world=sv.worldmodel;used=0;named=0;memset(table,0,sizeof(table));by_own_count=full_spawns=0;
        reclaims=slot_scans=0;slot_scan_time=-1;
        memset(own_known,0,sizeof(own_known));own_actors=own_tag_actors=names_full=0;stick_armed=0;
        memset(held_bits,0,sizeof(held_bits));      /* the rows its actors held (v0.0.72) */
        shown_count=0;      /* the last world's sets went with its edicts */
        light_model_count=0;memset(light_models,0,sizeof(light_models));   /* and its light models' indices */
        spare_count=spares_full=0;
    }
}
static model_t *model_of(edict_t *e) {
    int i=(int)e->v.modelindex;
    return i>0 && i<MAX_MODELS?sv.models[i]:NULL;
}
static int entry_of(model_t *m) {
    int i;
    for(i=0;i<used;i++)if(table[i].model==m)return i;
    return -1;
}
/* Carried lights (SKEL-ITEM-TAGS-52; every carrier since NPC-CARRIED-LIGHTS-ONLY-GUARDS-69): one entity per carrier
 * while it holds its light (AW_ItemsLeftHand), made when it takes it out and freed when it puts it away, moved with
 * the actor every server frame (AW_ItemsCarriedUpdate); reset per level. */
static void carriers_check(void) {
    if(carrier_world!=sv.worldmodel){
        carrier_world=sv.worldmodel;carrier_count=0;memset(carriers,0,sizeof(carriers));
        memset(light_of_edict,0,sizeof(light_of_edict));memset(holding_of_edict,0,sizeof(holding_of_edict));
    }
}
/* a table whose tag names a carried light (the torch item and its flame point) */
static int carries_light(int t) {return t>=0 && table[t].skel && table[t].has_emitter && table[t].light_item;}
static int edict_number(const edict_t *e) {
    int n=e?NUM_FOR_EDICT((edict_t *)e):0;
    return n>0 && n<MAX_EDICTS?n:0;
}
/* the carrier ACTOR is (its index), -1 none */
static int carrier_of(const edict_t *actor) {
    int n=edict_number(actor),i=n?(int)holding_of_edict[n]-1:-1;
    if(i>=0 && i<carrier_count && carriers[i].actor==actor)return i;
    for(i=0;i<carrier_count;i++)if(carriers[i].actor==actor)return i;
    return -1;
}
/* a carrier's light edict freed (put away, its actor gone): its edict marks cleared */
static void light_free(int i) {
    int n;
    if(carriers[i].light && !carriers[i].light->free){
        if((n=edict_number(carriers[i].light))!=0)light_of_edict[n]=0;
        ED_Free(carriers[i].light);carried_swaps++;
    }
    carriers[i].light=NULL;
    if(carriers[i].actor && (n=edict_number(carriers[i].actor))!=0 && holding_of_edict[n]==(unsigned char)(i+1))
        holding_of_edict[n]=0;
}
/* Precache an item model while the level loads (spawn functions only). */
static int precache(const char *path) {
    int i;model_t *m;
    for(i=1;i<MAX_MODELS && sv.model_precache[i];i++)if(!strcmp(sv.model_precache[i],path))return i;
    if(i>=MAX_MODELS || sv.state!=ss_loading)return 0;
    if(named>=NAMES){       /* said once a level, counted for dbg animkit pick: never a silent empty hand */
        if(!names_full++)Con_Printf("Held item %s: the level's %d item model names are in use, not drawn\n",path,NAMES);
        return 0;
    }
    if(!(m=Mod_ForName((char *)path,false)))return 0;
    strcpy(names[named],path);sv.model_precache[i]=names[named++];sv.models[i]=m;
    return i;
}

/* The refusal, with both counts (GUARD-WEAPON-INVISIBLE-65): the model's frames prep had (0: not known yet) and the
 * tag's own (0: none readable). */
static void refused(const char *path,int model_frames,int tag_frames) {
    Con_Printf("Item tags %s: invalid against %d model frames (the tag has %d), items not drawn\n",path,model_frames,
               tag_frames);
}
/* One model's tag table. numframes 0: a model that is not loaded yet (a mover: aw_anim.c registers it by
 * name only): the tag's own frame count is kept and checked against the model when it is worn
 * (frames_match), for both tag forms (AW_ItemsTagFrames); the builder writes one row per frame of each model
 * (ANIMKIT-ITEM-TAG-FRAMES-35). */
/* HELD-ITEM-TABLE-FULL-69: the entry for a new model's table (AW_ItemsTableSlot): a free one, else, in a full table,
 * a skeletal entry whose model no live actor stands on, wears as its mover, stands on under a worn mover or may wear
 * (its layout names it), and whose light no live actor carries. The scan runs only at a spawn that finds the table
 * full: one pass over the edicts, per alias-model edict one compare an entry, and a name compare an entry for an
 * actor whose layout names a mover. No memory: the entry is used again in place (the indices the carriers hold stay
 * good); a row table is never given back (its rows are on the level's memory). */
static int table_slot(void) {
    unsigned char *flags=slot_flags;int i,k,base;model_t *m;const aw_anim_t *a;
    if(used<TABLE)return used;
    /* one scan serves every spawn of the same server time (an area's actors join in one frame): within it actors are
     * only added, and a model that takes an entry is marked in use at once (table_taken) */
    if(slot_scan_time==sv.time)return AW_ItemsTableSlot(used,TABLE,flags);
    slot_scan_time=sv.time;slot_scans++;
    for(k=0;k<TABLE;k++)flags[k]=(unsigned char)(table[k].skel && !table[k].rows?AW_ITEMS_SLOT_SKEL:0);
    for(i=1;i<sv.num_edicts;i++){
        edict_t *e=EDICT_NUM(i);
        if(e->free || !(m=model_of(e)) || m==sv.worldmodel)continue;
        for(k=0;k<TABLE;k++)if(table[k].model==m)flags[k]|=AW_ITEMS_SLOT_BUSY;
        if((base=AW_AnimWornBase(e))>0 && base<MAX_MODELS && sv.models[base])
            for(k=0;k<TABLE;k++)if(table[k].model==sv.models[base])flags[k]|=AW_ITEMS_SLOT_BUSY;
        a=AW_AnimOf(e);
        if(a->mover[0])
            for(k=0;k<TABLE;k++)if(!strcmp(table[k].model->name,a->mover))flags[k]|=AW_ITEMS_SLOT_BUSY;
    }
    for(i=0;i<carrier_count;i++)
        if(carriers[i].actor && !carriers[i].actor->free && carriers[i].light && !carriers[i].light->free &&
           carriers[i].table>=0 && carriers[i].table<TABLE)flags[carriers[i].table]|=AW_ITEMS_SLOT_BUSY;
    return AW_ItemsTableSlot(used,TABLE,flags);
}
/* A new model's table put into entry AT: a new entry, or one given up by a model nobody used: then a carrier slot that
 * still names the entry (its actor is gone) is free again. The entry counts as in use for the rest of this scan. */
static void table_taken(int at,const aw_items_entry_t *fresh) {
    int i;
    if(at==used)used++;
    else{
        reclaims++;
        for(i=0;i<carrier_count;i++)if(carriers[i].table==at){light_free(i);carriers[i].actor=NULL;}
    }
    table[at]=*fresh;if(!fresh->given)by_own_count++;
    slot_flags[at]=(unsigned char)((fresh->skel && !fresh->rows?AW_ITEMS_SLOT_SKEL:0)|AW_ITEMS_SLOT_BUSY);
}
/* LOAD 0 (ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69): the tag's own item models are not loaded now: the actor's record
 * names what it holds, and the entry is kept for its bones and scale (also a tag that names no item at all, a
 * creature's); tag_items loads them later for an actor whose record cannot say. */
static void prep(model_t *m,const char *name,int numframes,int load) {
    char path[MAX_QPATH+4],items[AW_ITEMS_KINDS][AW_ITEMS_PATH];byte *text;aw_items_entry_t fresh;
    int mark,n,k,frames,any=0,given=numframes,declared,at;float *rows;
    if(!m)return;
    if((k=entry_of(m))>=0){slot_flags[k]|=AW_ITEMS_SLOT_BUSY;return;}   /* in use, also for a scan made just before */
    n=(int)strlen(name);
    if(n<5 || n>=(int)sizeof(path) || strcmp(name+n-4,".mdl") || numframes<0 || numframes>AW_ITEMS_MAX_SKEL_FRAMES)
        return;
    memcpy(path,name,(size_t)(n-4));strcpy(path+n-4,".tag");
    /* The rows stay on the level's hunk; the text is read into temporary memory. */
    mark=Hunk_LowMark();
    text=COM_LoadTempFile(path);
    if(!text){Hunk_FreeToLowMark(mark);return;}
    declared=AW_ItemsTagFrames((const char *)text,0);
    /* a CHIM session is one level (the island and every room it joins), so a full table gives the entry of a model
     * nobody uses any more to the new one (HELD-ITEM-TABLE-FULL-69: table_slot); only when every entry is in use by a
     * live actor does a model with a tag draw no items: said once a level, counted for dbg animkit pick */
    if((at=table_slot())<0){
        if(declared && !full_spawns++)
            Con_Printf("Item tags %s: the level's %d tag tables are in use by live actors, items not drawn\n",path,
                       TABLE);
        Hunk_FreeToLowMark(mark);return;
    }
    numframes=AW_ItemsTagFrames((const char *)text,numframes);   /* not known: the tag's own */
    /* built beside the table and put in only when it holds an item: an entry in use is never written over by a tag
     * that is refused or names nothing */
    memset(&fresh,0,sizeof(fresh));fresh.model=m;fresh.given=given;
    if(!strncmp((const char *)text,"AWTS1 ",6)){
        /* a skeletal model: its items follow the table's bones, posed when drawn (SKEL-ITEM-TAGS-52) */
        int bones[AW_ITEMS_KINDS];float scale[3];char light[AW_ITEMS_PATH];
        frames=numframes?AW_ItemsParseSkel((const char *)text,numframes,items,bones,scale,light,fresh.emitter,
                                           &fresh.has_emitter):0;
        Hunk_FreeToLowMark(mark);
        if(!frames){refused(path,given,declared);return;}
        fresh.frames=frames;fresh.skel=1;
        for(k=0;k<3;k++)fresh.scale[k]=scale[k];
        for(k=0;k<AW_ITEMS_KINDS;k++){
            fresh.bone[k]=bones[k];
            fresh.item[k]=load && items[k][0] && bones[k]>=0?precache(items[k]):0;
            fresh.item_hash[k]=fresh.item[k]?AW_ItemsPathHash(items[k]):0;
            if(fresh.item[k])any=1;
            if(!load && bones[k]>=0){any=1;if(items[k][0])fresh.unloaded=1;}
        }
        fresh.light_item=fresh.has_emitter && light[0]?precache(light):0;
        if(fresh.light_item)any=1;
        if(any)table_taken(at,&fresh);
        return;
    }
    if(numframes>AW_ITEMS_MAX_FRAMES){Hunk_FreeToLowMark(mark);return;}
    if(!numframes){refused(path,given,declared);Hunk_FreeToLowMark(mark);return;}   /* no tag, or no count */
    rows=(float *)Hunk_AllocName(numframes*AW_ITEMS_ROW*(int)sizeof(float),"awtag");
    frames=AW_ItemsParse((const char *)text,numframes,rows,numframes,items);
    if(!frames){
        refused(path,given,declared);
        Hunk_FreeToLowMark(mark);return;
    }
    fresh.frames=frames;fresh.rows=rows;
    for(k=0;k<AW_ITEMS_KINDS;k++){
        fresh.item[k]=load && items[k][0]?precache(items[k]):0;
        fresh.item_hash[k]=fresh.item[k]?AW_ItemsPathHash(items[k]):0;
        if(fresh.item[k])any=1;
        if(!load){any=1;if(items[k][0])fresh.unloaded=1;}
    }
    if(any)table_taken(at,&fresh);else Hunk_FreeToLowMark(mark);
}
/* The item models a table's own tag names, loaded after all (prep with LOAD 0 left them): for an actor whose record
 * cannot say what it holds. The tag is read once more; its frames and bones were checked when the entry was made. */
static void tag_items(int t) {
    char path[MAX_QPATH+4],items[AW_ITEMS_KINDS][AW_ITEMS_PATH];const char *p;byte *text;int mark,n,k;
    if(t<0 || !table[t].unloaded)return;
    table[t].unloaded=0;
    n=(int)strlen(table[t].model->name);
    if(n<5 || n>=(int)sizeof(path))return;
    memcpy(path,table[t].model->name,(size_t)(n-4));strcpy(path+n-4,".tag");
    mark=Hunk_LowMark();
    if((text=COM_LoadTempFile(path))!=NULL){
        p=line_end((const char *)text);if(*p)p++;
        if(item_paths(&p,items))for(k=0;k<AW_ITEMS_KINDS;k++){
            table[t].item[k]=items[k][0] && (!table[t].skel || table[t].bone[k]>=0)?precache(items[k]):0;
            table[t].item_hash[k]=table[t].item[k]?AW_ItemsPathHash(items[k]):0;
        }
    }
    Hunk_FreeToLowMark(mark);
}
/* NPC-CARRIED-LIGHTS-ONLY-GUARDS-69: the table entry of a skeletal model without a tag (an actor with no weapon and no
 * shield, so the builder wrote it none: Fargoth's): the stick figure's item bones, the weapon bone 18 and the shield
 * bone 9 (tools/skeletal_actor.py STICK_BONES, the order every shared actor table keeps; every tag of the v0.0.69-dev7
 * image names them, 1,733 of 1,733), used only on a table shaped so (AW_SkelLeftArmRoot: both arms' chains meet at two
 * clavicles of one spine), and the actor's own scale from the model itself (AW_ItemsActorScale). No items: its record
 * gives its light. -1 when the model is not such a model or no entry is free. Asked only for an actor that carries a
 * light (an unarmed model costs nothing). */
#define STICK_WEAPON_BONE 18
#define STICK_SHIELD_BONE 9
/* 1 when M is a skeletal model of that shape (nothing allocated), with the actor's own scale in SCALE */
static int stick_shape(model_t *m,float scale[3]) {
    aliashdr_t *hdr;mdl_t *pmdl;aw_skel_block_t block;const aw_skel_table_t *tab;
    if(!m || m->type!=mod_alias || m->numframes<1 || !(hdr=(aliashdr_t *)Mod_Extradata(m)) || !hdr->aw_skel ||
       !(tab=(const aw_skel_table_t *)hdr->aw_skel_table))return 0;
    pmdl=(mdl_t *)((byte *)hdr+hdr->model);
    if(!AW_SkelBlockHead((byte *)hdr+hdr->aw_skel,AW_SKEL_BLOCK_HEAD+(long)pmdl->numverts*AW_SKEL_VERT_BYTES,
                         pmdl->numverts,&block))return 0;
    if(STICK_SHIELD_BONE>=tab->bones || STICK_WEAPON_BONE>=tab->bones ||
       AW_SkelLeftArmRoot(tab,STICK_SHIELD_BONE,STICK_WEAPON_BONE)<0)return 0;
    return AW_ItemsActorScale(pmdl->scale,block.pose_step,scale);
}
/* the entry, made when the model has none (counted in *MADE) */
static int stick_new(model_t *m,unsigned long *made) {
    aw_items_entry_t fresh;int at;
    if(!m)return -1;
    if((at=entry_of(m))>=0)return at;
    memset(&fresh,0,sizeof(fresh));
    if(!stick_shape(m,fresh.scale) || (at=table_slot())<0)return -1;
    fresh.model=m;fresh.frames=m->numframes;fresh.given=m->numframes;fresh.skel=1;
    fresh.bone[0]=STICK_WEAPON_BONE;fresh.bone[1]=STICK_SHIELD_BONE;
    table_taken(at,&fresh);(*made)++;
    return at;
}
static int stick_entry(model_t *m) {return stick_new(m,&carried_derived);}   /* a light carrier's */
/* ACTOR-RANGED-WEAPON-NOT-HELD-69: the same entry for an actor whose own record holds a weapon or a shield while its
 * model has no tag. The builder writes a tag only for an actor that has a melee weapon or a shield to show (tools/
 * npc_items.py carried_items: the melee choice), so a person who fights with a bow, crossbow or thrown weapon and has
 * neither got none, and the item prep, which asked a record for its held models only when its model had a tag, never
 * asked it: 71 of the 193 ranged fighter records of the v0.0.70-dev4 image (44 bow, 7 crossbow, 20 thrown) are
 * skeletal models without a tag, and fought with an empty hand. The original draws the weapon the inventory's slot
 * holds, whatever the actor (rule from OpenMW apps/openmw/mwrender/npcanimation.cpp showWeapons; read, not copied).
 * Counted for dbg animkit pick (stick_armed, beside own_actors). */
unsigned long AW_ItemsStickArmed(void);      /* dbg animkit pick (aw_animkit.c), declared there */
unsigned long AW_ItemsStickArmed(void) {return stick_armed;}
/* A carrier's own light model PATH (its mesh's item model): its light_models entry, the model precached and its held
 * file (progs/items/m<hex>.hld: the carried place on the shield bone and the flames) read once a level; -1 when it is
 * no item model, has no valid held file (said once) or the level's LIGHT_MODELS are in use (said once). */
static int light_model(const char *path) {
    static int told;
    char file[AW_ITEMS_PATH+4];byte *text;int i,k,n,mark,ok=0;aw_held_light_t held;
    memset(&held,0,sizeof(held));
    n=path?(int)strlen(path):0;
    if(n<5 || n>=AW_ITEMS_PATH || strcmp(path+n-4,".mdl") || !AW_ItemsIsItemPath(path))return -1;
    for(i=0;i<light_model_count;i++)
        if(light_models[i].index>0 && sv.model_precache[light_models[i].index] &&
           !strcmp(sv.model_precache[light_models[i].index],path))return light_models[i].ok?i:-1;
    if(light_model_count>=LIGHT_MODELS){
        if(!told++)Con_Printf("Carried light %s: the level's %d light models are in use, not drawn\n",path,LIGHT_MODELS);
        return -1;
    }
    memcpy(file,path,(size_t)(n-4));strcpy(file+n-4,".hld");
    mark=Hunk_LowMark();
    if((text=COM_LoadTempFile(file))!=NULL)ok=AW_HeldLightParse((const char *)text,com_filesize,path,&held);
    Hunk_FreeToLowMark(mark);
    k=ok?precache(path):0;
    i=light_model_count++;
    memset(&light_models[i],0,sizeof(light_models[i]));
    light_models[i].index=k;light_models[i].ok=ok && k>0;
    if(light_models[i].ok)light_models[i].held=held;
    else Con_Printf("Carried light %s: %s, not drawn\n",path,ok?"not loaded":"no valid held light file");
    return light_models[i].ok?i:-1;
}
/* ACTOR carries a light: its carrier slot (its own, a slot whose actor is gone, or a new one, at most CARRIERS: said
 * once a level when none is left), its table T, its own light model OWN (light_models; -1 its tag's torch) and its
 * record's LIGHT (aw_items_light's six; NULL: not known, as for an actor whose record cannot say) */
static void carrier_add(edict_t *actor,int t,int own,const int *light) {
    static model_t *told;
    int i;carrier_t *c;
    carriers_check();
    for(i=0;i<carrier_count && carriers[i].actor!=actor;i++);
    /* HELD-ITEM-TABLE-FULL-69: a slot whose actor is gone is used again (a session is one level: the slots were never
     * given back either, so the 33rd torch carrier met carried none) */
    if(i==carrier_count)for(i=0;i<carrier_count && carriers[i].actor && !carriers[i].actor->free;i++);
    if(i==carrier_count && carrier_count>=CARRIERS){
        if(told!=sv.worldmodel){told=sv.worldmodel;Con_Printf("Carried lights: the level's %d carriers are in use\n",CARRIERS);}
        return;
    }
    if(i==carrier_count)carrier_count++;
    light_free(i);              /* whatever this slot held: a gone actor's light, or this actor's from its last spawn */
    c=&carriers[i];
    memset(c,0,sizeof(*c));
    c->actor=actor;c->table=t;c->own=own;
    c->item=own>=0?light_models[own].index:table[t].light_item;
    if(light){
        c->radius=light[0];c->torch_radius=light[1];c->flags=light[2];c->record_item=light[3];c->count=light[4];
        c->weapon=light[5];
        /* v0.0.72: a take of its light from its body reaches it (AW_ItemsRecordChanged) */
        if(c->record_item>=0)held_bits[(c->record_item%HELD_BITS)>>3]|=(unsigned char)(1<<(c->record_item&7));
    }else{c->record_item=-1;c->count=1;c->weapon=-2;}     /* -2: its weapon not known: the left hand is not hidden */
    if(own>=0)carried_own++;else carried_tag++;
}
/* The full-kit model ACTOR's layout names as its mover (aw_anim.c AW_AnimMover; AW_AnimPrep has registered it by
 * name), NULL none or M itself; *NAME its name as the layout writes it. */
static model_t *mover_model(edict_t *actor,model_t *m,const char **name) {
    const aw_anim_t *a=AW_AnimOf(actor);int i;
    *name=a->mover;
    if(!a->mover[0])return NULL;
    for(i=1;i<MAX_MODELS && sv.model_precache[i];i++)
        if(!strcmp(sv.model_precache[i],a->mover))return sv.models[i] && sv.models[i]!=m?sv.models[i]:NULL;
    return NULL;
}

/* ARENA-RANGED-NO-AMMO-69: edict N's spare weapons go (another actor takes the edict, or it is prepared again) */
static void spares_drop(int n) {
    int i;
    for(i=0;i<spare_count;)if(spares[i].edict==n)spares[i]=spares[--spare_count];else i++;
}
/* and ACTOR's (edict N) are loaded: their models precached now, while it spawns */
static void spares_prep(edict_t *actor,int n) {
    unsigned short items[SPARES_EACH];char paths[SPARES_EACH][AW_ITEMS_PATH];int k,i,m,got;
    if(!aw_items_spares || (got=aw_items_spares(actor,items,paths,SPARES_EACH))<=0)return;
    for(k=0;k<got && k<SPARES_EACH;k++){
        if(!AW_ItemsIsItemPath(paths[k]))continue;
        if(spare_count==SPARES){      /* full: the rows of edicts that are gone */
            for(i=0;i<spare_count;){if(EDICT_NUM(spares[i].edict)->free)spares[i]=spares[--spare_count];else i++;}
        }
        if(spare_count==SPARES){   /* said once a level: never a silent empty hand */
            if(!spares_full++)Con_Printf("Held items: the level's %d spare weapon rows are in use; %s not loaded\n",SPARES,
                                         paths[k]);
            continue;
        }
        if(!(m=precache(paths[k])))continue;   /* loaded only with a row to name it */
        spares[spare_count].edict=(short)n;spares[spare_count].model=(short)m;spares[spare_count].item=items[k];
        spare_count++;
    }
}
/* CREATURE-SHIELD-ON-STRIKING-HAND-69: told at every actor's spawn, the one call every spawn makes (a placed actor's spawn
 * function, a script's PlaceAtPC, the combat playground, a summoned copy): aw_animkit.c drops the edict's animation
 * picks, as the last actor's stance and draw are not this one's. NULL: nobody is told (the tools' fixtures). */
void (*aw_items_spawned)(edict_t *actor);
/* ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69 (v0.0.72): edict N's (ACTOR's) record rows of its weapon and shield and which it
 * no longer has, one more read of its row at its spawn (the same row aw_items_held read); nothing known without the
 * hook or when the record cannot say */
static void own_rows(edict_t *actor,int n) {
    int rows[AW_ITEMS_KINDS],left[AW_ITEMS_KINDS],k;
    for(k=0;k<AW_ITEMS_KINDS;k++){rows[k]=-1;left[k]=1;}
    if(aw_items_held_rows && aw_items_held_rows(actor,rows,left)<0)for(k=0;k<AW_ITEMS_KINDS;k++)rows[k]=-1;
    AW_ItemsOwnSet(&own_state[n],rows,left);
    for(k=0;k<AW_ITEMS_KINDS;k++)
        if(own_state[n].row[k]>=0)held_bits[(own_state[n].row[k]%HELD_BITS)>>3]|=(unsigned char)(1<<(own_state[n].row[k]&7));
    if(own_state[n].gone)own_gone_at_spawn++;
}
void AW_ItemsPrep(edict_t *actor) {
    model_t *m,*mover;const char *mover_name;int i,n,k,t,tm,held=-1,lazy=aw_items_held!=NULL;
    char own[AW_ITEMS_KINDS][AW_ITEMS_PATH];
    level_check();
    if(!actor)return;
    n=NUM_FOR_EDICT(actor);
    if(n>0 && n<MAX_EDICTS)own_known[n]=0;      /* this edict's last actor's items are not this one's */
    spares_drop(n);
    if(aw_items_spawned)aw_items_spawned(actor);   /* nor its picks (aw_animkit.c) */
    if(!(m=model_of(actor)) || sv.state!=ss_loading)return;
    /* 0: a model known by name only (another layout's mover, registered before this actor spawned, so its precache
     * loaded nothing): read with its tag's own count, as a mover is */
    if(m->numframes<0 || m->numframes>AW_ITEMS_MAX_SKEL_FRAMES)return;
    prep(m,m->name,m->numframes,!lazy);
    /* The full-kit model the actor wears while it moves or fights (aw_anim.c AW_AnimMover) has its own
     * tag table beside it; AW_AnimPrep has registered it by name. GUARD-WEAPON-INVISIBLE-65: never its numframes
     * here (as AW_AnimPrep reads the mover's layout): it is not loaded (0), or its reused slot still holds the count
     * of the model it held before; the tag is read with its own count and checked against the model once it is
     * loaded and worn (frames_match). Passed before, the skeletal tag of every such mover was refused. */
    if((mover=mover_model(actor,m,&mover_name))!=NULL)prep(mover,mover_name,0,!lazy);
    t=entry_of(m);tm=mover?entry_of(mover):-1;
    /* ACTOR-RANGED-WEAPON-NOT-HELD-69: a skeletal model of the stick figure's shape without a tag is asked too, and
     * takes the stick figure's entry when its record holds a weapon or a shield (stick_armed above); one record read
     * at the spawn of such an actor, as its light is read (below) */
    if(lazy && t<0 && tm<0 && n>0 && n<MAX_EDICTS){
        float stick_scale[3];
        if(stick_shape(m,stick_scale) && (held=aw_items_held(actor,own[0],own[1]))>0)t=stick_new(m,&stick_armed);
    }
    /* ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69: an actor that has a table (bones to hold with) is asked what its own
     * record has equipped; those models are loaded, the tag's own are not. An actor whose record cannot say keeps
     * the tag's items, loaded now. Asked only for a model with a table: an unarmed model costs no read. */
    if(lazy && (t>=0 || tm>=0)){
        if(n>0 && n<MAX_EDICTS && (held>0 || (held=aw_items_held(actor,own[0],own[1]))>=0)){
            for(k=0;k<AW_ITEMS_KINDS;k++)
                own_item[n][k]=(short)((held&(1<<k)) && AW_ItemsIsItemPath(own[k])?precache(own[k]):0);
            own_known[n]=1;own_actors++;
            own_rows(actor,n);      /* v0.0.72: which of them its record still has */
            spares_prep(actor,n);   /* ARENA-RANGED-NO-AMMO-69: a ranged fighter's melee weapons */
        }else{tag_items(t);tag_items(tm);own_tag_actors++;}
    }
    /* NPC-CARRIED-LIGHTS-ONLY-GUARDS-69: an actor whose own record carries a light it can equip carries it (its own
     * mesh's model), whatever its model's tag says; its model needs the item bones: its tag's, or, for a skeletal model
     * without a tag (an actor with no weapon or shield), the stick figure's (stick_entry). An actor whose record
     * carries none, or cannot say (no actor table, an older one), keeps the torch its tag names, as before. One read
     * of the record's inventory at the spawn (the item rows of its own list). */
    {
        char lmodel[AW_ITEMS_PATH];int light[6],got=-1,lown=-1,lt=t;
        memset(light,0,sizeof(light));lmodel[0]=0;
        if(aw_items_light && n>0 && n<MAX_EDICTS)got=aw_items_light(actor,lmodel,light);
        if(got>0 && lt<0)lt=stick_entry(m);
        if(got>0 && lt>=0 && !carries_light(lt))lown=table[lt].skel && table[lt].bone[1]>=0?light_model(lmodel):-1;
        if(lown<0 && !carries_light(lt))lt=-1;         /* no light of its own to show, and no torch on its tag */
        if(lt>=0)carrier_add(actor,lt,lown,got>0?light:NULL);
        else if((i=carrier_of(actor))>=0){light_free(i);carriers[i].actor=NULL;}   /* the edict's last actor's */
    }
}

/* ACTOR's edict number when its items are its own record's (AW_ItemsPrep), else 0. */
static int own_of(edict_t *actor) {
    int n=NUM_FOR_EDICT(actor);
    return n>0 && n<MAX_EDICTS && own_known[n]?n:0;
}
/* A table is used only when its rows match the model's frames (a mover's are checked once it is loaded). */
static int frames_match(model_t *m,int t) {return t>=0 && m && m->numframes==table[t].frames;}

/* HELD-WEAPON-WRONG-MODEL-62: a held item's precache slot must still name the tag's own item model, and an item model
 * at that; anything else is drawn as nothing and said once per server. */
static int held_item_ok(edict_t *actor,int t,int k,int i) {
    static int said_used=-1;
    const char *name=i>0 && i<MAX_MODELS?sv.model_precache[i]:NULL;
    if(name && AW_ItemsPathHash(name)==table[t].item_hash[k] && AW_ItemsIsItemPath(name))return 1;
    if(said_used!=named){
        said_used=named;
        Con_Printf("Held item: slot %d of %s names %s, not its item model; not drawn\n",i,
                   model_of(actor)?model_of(actor)->name:"?",name?name:"nothing");
    }
    return 0;
}

/* GUARD-WEAPON-INVISIBLE-65: a table read with its tag's own count whose model loaded with another (a skeletal model
 * whose animation table did not link stays on its one rest frame) is drawn as nothing; said once a level a table. */
static void mismatch_told(int t) {
    if(t<0 || table[t].told)return;
    table[t].told=1;
    Con_Printf("Item tags of %s: %d frames, the model has %d, items not drawn\n",table[t].model->name,table[t].frames,
               table[t].model->numframes);
}
/* CREATURE-SCALE-NOT-HELD-66 (v0.0.76): the scale ACTOR is drawn at, its reference's (aw_scale) times its creature
 * record's own (aw_actor_clip.c; declared where it is called, not in aw_actor_clip.h, which the CHIM world stages key).
 * The original hangs an item on its bone under the actor's scaled root (OpenMW 0.53 apps/openmw/mwrender/
 * actoranimation.cpp attachMesh 69-87), so the item's place on the hand and its size follow that scale: a goblin grunt
 * (its record's 1.2) holds its weapon in its drawn hand, at its size. */
float AW_ActorDrawnScale(const edict_t *e);
static float actor_scale(const edict_t *actor) {
    float s=actor?AW_ActorDrawnScale(actor):1;
    return s>.01f && s<64?s:1;
}
/* table row TAG (origin, angles) of an actor drawn at SCALE: its place on the scaled body */
static const float *scaled_tag(const float *tag,float scale,float out[6]) {
    int j;
    if(scale==1)return tag;
    for(j=0;j<6;j++)out[j]=j<3?tag[j]*scale:tag[j];
    return out;
}
/* ACTOR-HELD-ITEM-NOT-RACE-SCALED-69: an item entity E of table entry T's ACTOR drawn at the actor's race size
 * (AW_ItemsHeldScale, the entity's aw_scale), times the actor's drawn scale (above); a baked model's rows carry no race
 * scale of their own: its items at the actor's drawn scale only */
static unsigned long held_scaled;   /* item entities given their actor's size (dbg animkit pick) */
unsigned long AW_ItemsHeldScaled(void);   /* declared where it is read (aw_animkit.c), not in aw_items.h */
unsigned long AW_ItemsHeldScaled(void) {return held_scaled;}
static void held_scale(edict_t *e,int t,const edict_t *actor) {
    eval_t *v;float s;
    if(!e || t<0 || t>=used)return;
    s=(table[t].skel?AW_ItemsHeldScale(table[t].scale):1)*actor_scale(actor);
    if(s==1 || !(s>.01f && s<64) || !(v=GetEdictFieldValue(e,"aw_scale")))return;
    v->_float=s;held_scaled++;
}
int AW_ItemsShow(edict_t *actor,edict_t *out[AW_ITEMS_KINDS]) {
    int t=-1,k,n=0,own;edict_t *e;
    level_check();
    for(k=0;k<AW_ITEMS_KINDS;k++)out[k]=NULL;
    if(!actor || actor->free || turned(actor) || !frames_match(model_of(actor),t=entry_of(model_of(actor)))){
        mismatch_told(t);return 0;}
    own=own_of(actor);      /* the actor's own weapon and shield (its record's), else its model's tag's */
    for(k=0;k<AW_ITEMS_KINDS;k++){
        int i=own?own_item[own][k]:table[t].item[k];
        /* NPC-TORCH-NOT-PUT-AWAY-69: in a fight the shield comes first, the carried light is put away for it
         * (AW_ItemsLeftHand); before, the torch kept the shield hand all night, in a fight too */
        if(i<=0 || i>=MAX_MODELS || !sv.model_precache[i])continue;
        if(own && !AW_ItemsOwnShows(&own_state[own],k))continue;   /* v0.0.72: its record no longer has it */
        /* HELD-WEAPON-WRONG-MODEL-62: the slot must still name the tag's own item model, and an item model at that;
         * anything else is drawn as nothing and said once per level. An actor's own item: an item model, on a bone
         * the table has */
        if(own?!AW_ItemsIsItemPath(sv.model_precache[i]) || (table[t].skel && table[t].bone[k]<0):
               !held_item_ok(actor,t,k,i))continue;
        e=ED_Alloc();
        e->v.classname=item_classname();      /* one string a level (HELD-ITEM-NAME-HUNK-GROWS-68) */
        e->v.model=sv.model_precache[i]-pr_strings;e->v.modelindex=i;
        e->v.movetype=MOVETYPE_NONE;e->v.solid=SOLID_NOT;e->v.frame=0;
        held_scale(e,t,actor);                /* ACTOR-HELD-ITEM-NOT-RACE-SCALED-69: at its actor's race size */
        out[k]=e;n++;
    }
    /* the set is known from here to its AW_ItemsHide, so the send can pose it at the frame sent (AW_ItemsPreSend) */
    if(n && shown_of(out)<0 && shown_count<AW_ITEMS_SHOWN){
        shown[shown_count].actor=actor;shown[shown_count].items=out;shown[shown_count].frame=-1;shown_count++;
    }
    if(!n)shown_drop(out);
    rows_first=1;AW_ItemsUpdate(actor,out);rows_first=0;   /* new entities: posed from the model (bones_table) */
    return n;
}

/* A skeletal model's item rows at one table frame (SKEL-ITEM-TAGS-52): the table posed at the frame and each item
 * bone made into a tag row. The last pose is kept (an armed actor's items follow it every server frame while its
 * table frame changes about 8 times a second). 0 when the model has no table. */
int (*aw_items_player_layer)(const model_t *m,const void *skel_table,int frame,float *layer_frame,int *root);
/* the "torch" group on the left arm of table entry T's model M (the original plays it for any held light: OpenMW
 * apps/openmw/mwmechanics/character.cpp, the carried-left light's "torch" group on the left arm) */
static int torch_layer(int t,const model_t *m,const aw_skel_table_t *tab,int frame,float *layer_frame,int *root) {
    aw_skel_group_t g;int i,span;
    if(t<0 || t>=used || table[t].model!=m || !table[t].skel || table[t].bone[1]<0)return 0;
    if((*root=AW_SkelLeftArmRoot(tab,table[t].bone[1],table[t].bone[0]))<0 || (i=AW_SkelGroup(tab,"torch"))<0)return 0;
    AW_SkelGroupAt(tab,i,&g);
    span=(int)(g.last-g.first)+1;
    if(span<1)return 0;
    /* the group's frames in turn with the actor's own (the baked guards: its eight phases), so a frame poses alike */
    *layer_frame=(float)(g.first+(unsigned)(frame<0?0:frame)%(unsigned)span);
    return 1;
}
/* the carrier ACTOR is when it holds its light now (AW_ItemsCarriedUpdate), -1 otherwise */
static int holding(const edict_t *actor) {
    int n=edict_number(actor),c=n?(int)holding_of_edict[n]-1:-1;
    return c>=0 && c<carrier_count && carriers[c].actor==actor && carriers[c].light && !carriers[c].light->free?c:-1;
}
/* r_alias.c AW_SkelEntityKey: the entity whose arm layers the renderer asks for now (NULL: none known) */
extern const entity_t *r_alias_layer_entity;
int AW_ItemsTorchLayer(const model_t *m,const void *skel_table,int frame,float *layer_frame,int *root) {
    const aw_skel_table_t *tab=(const aw_skel_table_t *)skel_table;
    uintptr_t at=(uintptr_t)r_alias_layer_entity,base=(uintptr_t)cl_entities;int c;
    if(m && tab && aw_items_player_layer && aw_items_player_layer(m,skel_table,frame,layer_frame,root))return 1;
    /* NPC-CARRIED-LIGHTS-ONLY-GUARDS-69: per actor, not per model (a model is shared by actors that carry a light and
     * actors that do not): the drawn entity's edict (the local server's, the client entity of the same number) holds
     * its light now */
    if(!m || !tab || at<base || (at-base)%sizeof(entity_t) || (at-base)/sizeof(entity_t)>=MAX_EDICTS)return 0;
    carriers_check();                     /* a carrier of the last world is no carrier of this one */
    c=(int)((at-base)/sizeof(entity_t));
    if(c<=0 || c>=sv.num_edicts || (c=holding(EDICT_NUM(c)))<0)return 0;
    return torch_layer(entry_of((model_t *)m),m,tab,frame,layer_frame,root);
}

/* ACTOR-STORM-POSE-51: the frames an actor may shield its eyes in. Rule from OpenMW file
 * apps/openmw/mwmechanics/character.cpp (updateIdleStormState, read, not copied): only with no upper-body action
 * (no attack, cast, weapon or hit) and out of the water; here: a frame of the idle groups (idle, idle2..idle9, and
 * since v0.0.70 idlesneak) or of walking, running, turning, sneaking or jumping; a view's own prefix ("f:", "d:f:") is
 * skipped. One answer kept. Asked by the storm pose's clocks (aw_animkit.c for the people, aw_view.c for the player's
 * body), declared there. */
int AW_ItemsStormFrame(const void *skel_table,int frame);
/* the table of the answer kept (at file scope since v0.0.76: forgotten when its slot takes another table) */
static const aw_skel_table_t *storm_memo_table;
int AW_ItemsStormFrame(const void *skel_table,int frame) {
    static int last_frame=-1,last_ok;
    const aw_skel_table_t *tab=(const aw_skel_table_t *)skel_table;
    aw_skel_group_t g;int i;const char *name,*c;
    if(!tab)return 0;
    if(tab==storm_memo_table && frame==last_frame)return last_ok;
    storm_memo_table=tab;last_frame=frame;last_ok=0;
    for(i=0;i<tab->groups;i++){
        AW_SkelGroupAt(tab,i,&g);
        if(frame<(int)g.first || frame>(int)g.last)continue;
        for(name=c=g.name;*c && c<g.name+AW_SKEL_NAME;c++)if(*c==':')name=c+1;
        {   /* NPC-WEAPON-GRIP-WRONG-69: never in a weapon stance group (the arm layer would lift the hand off its
             * weapon; the original plays the storm pose only with no weapon readied, AW_ItemsStanceGroup) */
            char stance[AW_SKEL_NAME+1];int n=0;
            for(c=name;*c && c<g.name+AW_SKEL_NAME;c++)stance[n++]=*c;
            stance[n]=0;
            if(AW_ItemsStanceGroup(stance))break;
        }
        if(!Q_strncasecmp((char *)name,"idle",4))
            last_ok=!name[4] || (name[4]>='2' && name[4]<='9' && !name[5]) || !Q_strcasecmp((char *)name+4,"sneak");
        else last_ok=!Q_strncasecmp((char *)name,"walk",4) || !Q_strncasecmp((char *)name,"run",3) ||
                     !Q_strncasecmp((char *)name,"turn",4) || !Q_strncasecmp((char *)name,"sneak",5) ||
                     !Q_strncasecmp((char *)name,"jump",4);
        break;
    }
    return last_ok;
}
/* ACTOR-STORM-POSE-51: the three roots the storm pose plays on, from the model's item bones (its table entry's, else
 * the stick figure's: every shared actor table keeps them, stick_entry below): ROOTS[0] the left arm (it keeps the
 * actor's own frame or its torch), [1] the right arm, [2] the torso (the bone both arms' roots hang from hangs from it:
 * Bip01 Spine2, which carries the original's Spine1 lean, tools/skeletal_actor.py STICK_BONES). 0 when the table is
 * not shaped so. Declared where it is used (r_alias.c through the hook, aw_view.c). */
int AW_ItemsStormRoots(const model_t *m,const void *skel_table,int roots[3]);
int AW_ItemsStormRoots(const model_t *m,const void *skel_table,int roots[3]) {
    const aw_skel_table_t *tab=(const aw_skel_table_t *)skel_table;int t,shield=STICK_SHIELD_BONE,weapon=STICK_WEAPON_BONE,neck;
    if(!tab)return 0;
    for(t=0;m && t<used && table[t].model!=m;t++);
    if(m && t<used && table[t].skel && table[t].bone[0]>=0 && table[t].bone[1]>=0){weapon=table[t].bone[0];shield=table[t].bone[1];}
    if(shield>=tab->bones || weapon>=tab->bones)return 0;
    roots[0]=AW_SkelLeftArmRoot(tab,shield,weapon);roots[1]=AW_SkelRightArmRoot(tab,shield,weapon);
    if(roots[0]<0 || roots[1]<0 || (neck=tab->parent[roots[0]])<0 || neck!=tab->parent[roots[1]] || tab->parent[neck]<=0)return 0;
    roots[2]=tab->parent[neck];
    return 1;
}
/* ACTOR-STORM-POSE-51: the storm pose's frame of entity N at this send (aw_animkit.c: the people's clocks, -1 none) and
 * of the player's own body (aw_view.c); NULL: none (the tools' tests) */
int (*aw_items_storm_frame)(int entity,float *frame);
int (*aw_items_player_storm)(const model_t *m,const void *skel_table,int frame,float *layer_frame,int roots[3]);
/* r_alias.c R_AliasStormLayer: the drawn entity (r_alias_layer_entity) shields its eyes now: 1 with the storm's frame
 * and the roots it plays on. Its clock decides (facing, the group, the frames it is free in); here only who it is. */
int AW_ItemsStormLayer(const model_t *m,const void *skel_table,int frame,float yaw,float *layer_frame,int roots[3]) {
    uintptr_t at=(uintptr_t)r_alias_layer_entity,base=(uintptr_t)cl_entities;int n;
    (void)yaw;
    if(!m || !skel_table)return 0;
    if(aw_items_player_storm && aw_items_player_storm(m,skel_table,frame,layer_frame,roots))return 1;
    if(!aw_items_storm_frame || at<base || (at-base)%sizeof(entity_t) || (n=(int)((at-base)/sizeof(entity_t)))<=0 ||
       n>=MAX_EDICTS || !aw_items_storm_frame(n,layer_frame))return 0;
    return AW_ItemsStormRoots(m,skel_table,roots);
}

/* ACTOR-DRAW-STOPS-LEGS-69: the torso layer of ACTOR at this send (aw_animkit.c: a draw or put-away played over the
 * walk), NULL in the fixtures: 1 with the draw's table frame and the torso's root bone */
int (*aw_items_torso_layer)(edict_t *actor,float *layer_frame,int *root);
/* The torso's root bone of a skeletal model of an item table (Bip01 Spine2 of the stick figure, tools/skeletal_actor.py
 * STICK_BONES): the parent of the bone both arms' roots hang on (the neck), -1 when the table is not shaped so or the
 * model has no item table. Declared where it is called (aw_animkit.c). */
int AW_ItemsTorsoRoot(const model_t *m,const void *skel_table);
int AW_ItemsTorsoRoot(const model_t *m,const void *skel_table) {
    const aw_skel_table_t *tab=(const aw_skel_table_t *)skel_table;int t,l,r,neck;
    if(!m || !tab)return -1;
    for(t=0;t<used && table[t].model!=m;t++);
    if(t==used || !table[t].skel)return -1;
    l=AW_SkelLeftArmRoot(tab,table[t].bone[1],table[t].bone[0]);r=AW_SkelRightArmRoot(tab,table[t].bone[1],table[t].bone[0]);
    if(l<0 || r<0 || (neck=tab->parent[l])<0 || neck!=tab->parent[r] || tab->parent[neck]<=0)return -1;
    return tab->parent[neck];
}
/* the frame an actor's set is posed at, the torso layer's frame in it (AW_ItemsStale compares it whole) */
static int pose_key(edict_t *actor) {
    float lf;int root;
    if(actor && aw_items_torso_layer && aw_items_torso_layer(actor,&lf,&root))   /* unsigned: wraps, never overflows */
        return (int)((unsigned)(int)actor->v.frame+(unsigned)(1+(int)lf)*(unsigned)(AW_ITEMS_MAX_SKEL_FRAMES+1));
    /* ACTOR-STORM-POSE-51: the storm pose's frame keys the set as a torso layer's does (never both: a draw is upper-body
     * work, which stops the pose) */
    if(actor && aw_items_storm_frame && aw_items_storm_frame(edict_number(actor),&lf))
        return (int)((unsigned)(int)actor->v.frame+(unsigned)(1+(int)lf)*(unsigned)(AW_ITEMS_MAX_SKEL_FRAMES+1));
    return (int)actor->v.frame;
}
/* the table of the bones posed last for the held items (at file scope since v0.0.76, as storm_memo_table) */
static const aw_skel_table_t *rows_memo_table;
/* the animation table store's slot T about to hold another table (aw_skel_release.c AW_SkelRebound, v0.0.76; NULL every
 * slot): the storm answer and the bones posed last on it are not the new table's */
void AW_ItemsTableForget(const void *t);
void AW_ItemsTableForget(const void *t) {
    int i;
    if(!t || (const void *)storm_memo_table==t)storm_memo_table=NULL;
    if(!t || (const void *)rows_memo_table==t)rows_memo_table=NULL;
    for(i=0;i<used;i++)if(!t || table[i].bones==t)table[i].bones=NULL;   /* FIGHT-FRAMES-REOPEN-MODELS-74 */
}
/* FIGHT-FRAMES-REOPEN-MODELS-74 (v0.0.76): the table entry T's held sets are posed on (AW_ItemsBonesTable above). Every
 * fight frame poses every fighter's set (aw_combat.c AW_CombatPhysics: the fallen fighters' too, until the fight ends;
 * the sets being put away), the send poses again the sets and carried lights whose actor's frame moved
 * (AW_ItemsPreSend), and the lights follow their carriers (AW_ItemsCarriedUpdate). Each asked the actor's model's header
 * for its table through Mod_Extradata: the model was made the newest in the cache whether anybody saw the actor or not,
 * and read from its file again whenever the cache had let it go. At the Black Shalk Cornerclub at 32 MB, with the player
 * turned to the last attacker, the fallen fighters' models were read in the fight's stage of every frame and the view's
 * models after them, about a hundred file lookups a frame. At aw_cache_peek 1 (Drawn first, the default) the header is
 * looked at only when the model is in memory, without making it the newest (zone.c Cache_Resident), else the table the
 * set was posed on last while the table store holds it (aw_skel_load.c AW_SkelTableLive; a slot given to another table
 * forgets it, AW_ItemsTableForget): nothing is read from disk for a set. Neither in memory (rare: the table is shared by
 * every actor of its kind): -1, the set stays where it was posed. A set made now (AW_ItemsShow, a weapon taken in hand
 * by AW_ItemsWield, a light taken out) is posed from the model as before (rows_first): its entities have no place yet.
 * At 0 (Classic): Mod_Extradata, as before. Cost: a pointer test, and a compare per table slot when the model is out. */
void *Cache_Resident(cache_user_t *c);   /* zone.c, declared here (zone.h keys a world stage) */
extern cvar_t aw_cache_peek;
int AW_SkelTableLive(const void *t);     /* aw_skel_load.c, declared here (aw_skel.h keys build stages) */
static int bones_table(int t,const aw_skel_table_t **tab) {
    const aliashdr_t *hdr;const void *got=NULL;int r;
    if(aw_cache_peek.value<=0 || rows_first){
        hdr=(const aliashdr_t *)Mod_Extradata(table[t].model);
        got=hdr && hdr->aw_skel?hdr->aw_skel_table:NULL;
        table[t].bones=got;*tab=(const aw_skel_table_t *)got;
        return got?1:0;
    }
    hdr=(const aliashdr_t *)Cache_Resident(&table[t].model->cache);
    r=AW_ItemsBonesTable(hdr,hdr && hdr->aw_skel?hdr->aw_skel_table:NULL,&table[t].bones,
                         table[t].bones && AW_SkelTableLive(table[t].bones),&got);
    *tab=(const aw_skel_table_t *)got;
    return r;
}
/* 1 with the rows; 0 when the model has no table; -1 when nothing to pose on is in memory now (bones_table) */
static int skel_rows(int t,int f,edict_t *actor,float rows[AW_ITEMS_ROW]) {
    static int last_frame=-1,last_roots[AW_SKEL_LAYERS];
    static float last_layers[AW_SKEL_LAYERS];
    static float world[AW_SKEL_MAX_BONES][3][4];
    const aw_skel_table_t *tab=NULL;
    int k,root=-1,layered,roots[AW_SKEL_LAYERS],storm[3];float layer=0,layers[AW_SKEL_LAYERS],sf;
    if((k=bones_table(t,&tab))<=0)return k;
    /* an actor holding its light has its left arm on the torch group, as it is drawn (AW_ItemsTorchLayer, per actor
     * since NPC-CARRIED-LIGHTS-ONLY-GUARDS-69); a fighter drawing while it moves has its torso on the draw
     * (ACTOR-DRAW-STOPS-LEGS-69), as r_alias.c draws it */
    layered=actor && holding(actor)>=0?torch_layer(t,table[t].model,tab,f,&layer,&root):0;
    layers[0]=layer;roots[0]=layered?root:-1;layers[1]=0;roots[1]=-1;layers[2]=0;roots[2]=-1;
    if(actor && aw_items_torso_layer && !aw_items_torso_layer(actor,&layers[1],&roots[1])){layers[1]=0;roots[1]=-1;}
    /* ACTOR-STORM-POSE-51: shielding its eyes, as r_alias.c draws it: idlestorm on the torso and the right arm, the left
     * arm on the actor's own frame (or its torch), so a torch or a shield on the left arm stays in the hand */
    if(actor && roots[1]<0 && aw_items_storm_frame && aw_items_storm_frame(edict_number(actor),&sf) &&
       AW_ItemsStormRoots(table[t].model,tab,storm)){
        layers[1]=sf;roots[1]=storm[2];layers[2]=sf;roots[2]=storm[1];
        if(roots[0]<0){layers[0]=(float)f;roots[0]=storm[0];}
    }
    if(tab!=rows_memo_table || f!=last_frame || memcmp(roots,last_roots,sizeof(roots)) ||
       memcmp(layers,last_layers,sizeof(layers))){
        AW_SkelPoseLayers(tab,(float)f,AW_SKEL_LAYERS,layers,roots,world);rows_memo_table=tab;last_frame=f;
        memcpy(last_roots,roots,sizeof(roots));memcpy(last_layers,layers,sizeof(layers));
    }
    for(k=0;k<AW_ITEMS_KINDS;k++){
        int b=table[t].bone[k];
        if(b>=0 && b<tab->bones)AW_SkelBoneTag((const float (*)[4])world[b],table[t].scale,&rows[k*6]);
        else memset(&rows[k*6],0,6*sizeof(float));
    }
    return 1;
}

/* aw_hand_models.c: a tag (origin, Quake angles) placed on a base (origin, alias angles: the pitch negated), alias
 * angles out; the one composition the player's own held light takes too (aw_view.c parts_draws) */
void AW_BlockCompose(const float base_origin[3],const float base_angles[3],const float tag[6],float origin[3],float angles[3]);
/* CORPSE-SINKS-INTO-GROUND-70 seen again in v0.0.76-dev1: a dead body laid along a slope is drawn with a pitch and a
 * roll (aw_corpse_rest.c lay), and what it holds turns with it (the actor's whole turn composed); an actor drawn upright
 * (pitch and roll 0) keeps the yaw-only placement exactly as before. */
static void pose_on(const float *tag6,const edict_t *actor,float out_origin[3],float out_angles[3]) {
    if(actor->v.angles[0]==0 && actor->v.angles[2]==0)
        AW_ItemsPose(tag6,actor->v.origin,actor->v.angles[1],out_origin,out_angles);
    else AW_BlockCompose(actor->v.origin,actor->v.angles,tag6,out_origin,out_angles);
}

void AW_ItemsUpdate(edict_t *actor,edict_t *items[AW_ITEMS_KINDS]) {
    int t,k,f;float skel[AW_ITEMS_ROW],scale,tag[6];const float *row;
    if(!actor || actor->free || turned(actor) || !frames_match(model_of(actor),t=entry_of(model_of(actor)))){
        AW_ItemsHide(items);return;}   /* NPC-WEREWOLF-NO-MODEL-66: a werewolf holds nothing (turned in the fight too) */
    f=(int)actor->v.frame;if(f<0 || f>=table[t].frames)f=0;
    if(table[t].skel){
        if((k=skel_rows(t,f,actor,skel))<0)return;   /* FIGHT-FRAMES-REOPEN-MODELS-74: kept where it was posed */
        if(!k){AW_ItemsHide(items);return;}
        row=skel;
    }else row=&table[t].rows[f*AW_ITEMS_ROW];
    scale=actor_scale(actor);         /* CREATURE-SCALE-NOT-HELD-66: on the hand of the body as it is drawn */
    for(k=0;k<AW_ITEMS_KINDS;k++){
        edict_t *e=items[k];
        if(!e || e->free)continue;
        pose_on(scaled_tag(&row[k*6],scale,tag),actor,e->v.origin,e->v.angles);
        SV_LinkEdict(e,false);
    }
    if((k=shown_of(items))>=0){shown[k].actor=actor;posed_at(actor,&shown[k].frame,shown[k].at);}
}

/* One carrier's light on its hand at the actor's frame now; what it was posed at is kept (AW_ItemsPreSend). Its own
 * light model is placed on the shield bone at its carried place (the held file's offset, tools/held_lights.py
 * carried_place: the carried-light turn about its mesh's BoneOffset), as the player's own held light; the tag's torch
 * item is already in the shield bone's axes. */
static void carried_pose(int i) {
    float rows[AW_ITEMS_ROW],tag[6];edict_t *a=carriers[i].actor,*e=carriers[i].light;int t=carriers[i].table,own=carriers[i].own;
    if(skel_rows(t,(int)a->v.frame<0 || (int)a->v.frame>=table[t].frames?0:(int)a->v.frame,a,rows)<=0)return;
    /* CREATURE-SCALE-NOT-HELD-66: in the hand of the body as it is drawn (its reference's scale) */
    pose_on(scaled_tag(&rows[6],actor_scale(a),tag),a,e->v.origin,e->v.angles);
    if(own>=0 && own<light_model_count && light_models[own].ok){
        float origin[3],angles[3];
        VectorCopy(e->v.origin,origin);VectorCopy(e->v.angles,angles);
        AW_BlockCompose(origin,angles,light_models[own].held.offset,e->v.origin,e->v.angles);
    }
    SV_LinkEdict(e,false);
    posed_at(a,&carrier_posed[i].frame,carrier_posed[i].at);
}

/* NPC-WEAPON-GRIP-WRONG-69: just before the server sends the entities, after the state pick has put every skeletal
 * actor on the frame it is drawn at (sv_main.c SV_SendClientMessages, between aw_animkit.c AW_AnimPickPreSend and
 * AW_AnimPickPostSend): every item set shown and every carried light whose actor is sent on another frame, or at
 * another place, than its items were posed at is posed again, so the weapon, the shield and the torch are on the hand
 * of the pose that is drawn. Cost: per set and per light five compares; one pose of the table's bones (no vertices)
 * for each actor the pick moved. Declared where it is called, not in aw_items.h (a build stage reads that header's
 * limits: tools/map_engine_limits.py). */
void AW_ItemsPreSend(void);
void AW_ItemsPreSend(void) {
    int i,k;float was[AW_ITEMS_KINDS][3],d,m;
    if(sv.state!=ss_active)return;
    level_check();
    for(i=shown_count-1;i>=0;i--){      /* backwards: a set that cannot be posed is hidden and leaves the list */
        edict_t *a=shown[i].actor,**items=shown[i].items;
        if(!a || a->free){AW_ItemsHide(items);continue;}
        if(!AW_ItemsStale(shown[i].frame,shown[i].at,pose_key(a),a->v.origin,a->v.angles[1]))continue;
        for(k=0;k<AW_ITEMS_KINDS;k++)if(items[k] && !items[k]->free)VectorCopy(items[k]->v.origin,was[k]);
        AW_ItemsUpdate(a,items);
        if(shown_of(items)!=i)continue;                 /* hidden by the update */
        presend_sets++;
        for(k=0;k<AW_ITEMS_KINDS;k++)if(items[k] && !items[k]->free){
            d=(items[k]->v.origin[0]-was[k][0])*(items[k]->v.origin[0]-was[k][0])+
              (items[k]->v.origin[1]-was[k][1])*(items[k]->v.origin[1]-was[k][1])+
              (items[k]->v.origin[2]-was[k][2])*(items[k]->v.origin[2]-was[k][2]);
            m=d>0?(float)sqrt(d):0;
            if(m>presend_far)presend_far=m;
        }
    }
    carriers_check();
    for(i=0;i<carrier_count;i++){
        edict_t *a=carriers[i].actor,*e=carriers[i].light;
        if(!a || a->free || !e || e->free || model_of(a)!=table[carriers[i].table].model)continue;
        if(!AW_ItemsStale(carrier_posed[i].frame,carrier_posed[i].at,pose_key(a),a->v.origin,a->v.angles[1]))continue;
        carried_pose(i);presend_lights++;
    }
}
/* dbg animkit pick (aw_animkit.c): how many item sets and carried lights the send posed again since the level began,
 * and the largest move of an item by it (how far the weapon was from the drawn hand before the send's pose). */
void AW_ItemsPreSendCount(unsigned long *sets,unsigned long *lights,float *far_units,int *shown_now);
void AW_ItemsPreSendCount(unsigned long *sets,unsigned long *lights,float *far_units,int *shown_now) {
    *sets=presend_sets;*lights=presend_lights;*far_units=presend_far;*shown_now=shown_count;
}
/* dbg animkit pick (GUARD-WEAPON-INVISIBLE-65): the level's tag tables: counts[0] in use, [1] the table's size, [2]
 * read with the tag's own frame count (a model not loaded at spawn, a mover), [3] spawns of a tagged model that found
 * the table full of entries in use, [4] entries of models nobody used given to another model, [5] the scans of the
 * edicts made for that (HELD-ITEM-TABLE-FULL-69), [6] spawns whose held items came from the actor's own record, [7]
 * from its model's tag (the record could not say), [8] item model names in use, [9] of so many, [10] items not loaded
 * because the names were used up (ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69). For ACTOR (NULL: none), the table of its
 * model, else of its layout's mover: its model's name, the tag's frames, the model's frames now and the count prep
 * had (0: not known). 1 when ACTOR has one. */
int AW_ItemsTables(edict_t *actor,int counts[11],const char **model,int info[3]);
int AW_ItemsTables(edict_t *actor,int counts[11],const char **model,int info[3]) {
    int t=-1,i;const aw_anim_t *a;
    level_check();
    counts[0]=used;counts[1]=TABLE;counts[2]=by_own_count;counts[3]=full_spawns;counts[4]=reclaims;counts[5]=slot_scans;
    counts[6]=own_actors;counts[7]=own_tag_actors;counts[8]=named;counts[9]=NAMES;counts[10]=names_full;
    if(!actor || actor->free || !model_of(actor))return 0;
    if((t=entry_of(model_of(actor)))<0 && (a=AW_AnimOf(actor))->mover[0])
        for(i=1;i<MAX_MODELS && sv.model_precache[i];i++)
            if(!strcmp(sv.model_precache[i],a->mover)){t=sv.models[i]?entry_of(sv.models[i]):-1;break;}
    if(t<0)return 0;
    *model=table[t].model->name;info[0]=table[t].frames;info[1]=table[t].model->numframes;info[2]=table[t].given;
    return 1;
}

/* The shield-slot item's flame point of a carried light model (the torch item's own model space), 1 if it is one;
 * by model, so for the tag's torch item only (a light's own item model is the world's and the player's too): the
 * drawer asks AW_ItemsCarriedLight by the light's edict since NPC-CARRIED-LIGHTS-ONLY-GUARDS-69.
 * The tag states it in the shield bone's units (tools/prepare_guard_torches.py torch_item); the item model is that
 * bone space at the items' own scale, 0.25 (tools/npc_items.py: an item keeps its size, it is not scaled with the
 * actor), so the point is taken at that scale: unscaled it sat about three torch lengths out, the flame and its light
 * away from the torch (SKEL-ITEM-TAGS-52). */
#define AW_ITEMS_ITEM_SCALE 0.25f
int AW_ItemsLightEmitter(const model_t *item,float out[3]) {
    int t,k;
    if(!item)return 0;
    for(t=0;t<used;t++){
        int i=table[t].light_item;
        if(!carries_light(t) || sv.models[i]!=item)continue;
        for(k=0;k<3;k++)out[k]=table[t].emitter[k]*AW_ITEMS_ITEM_SCALE;
        return 1;
    }
    return 0;
}

/* NPC-CARRIED-LIGHTS-ONLY-GUARDS-69 (aw_guard_torch.c, the flame and light drawer): the carried light by its edict
 * NUMBER (its client entity's index): 1 with its flames into FLAMES (up to AW_HELD_FLAMES rows: x y z in its own
 * model's space, then a placed flame's size, particle, rise and spread; the tag's torch: one row, its flame point,
 * the rest 0, drawn as the torch's own flame) and their *COUNT (0: a light without one, lit from its model's place),
 * its light's reach against the torch's (*SCALE: its record's radius over the torch record's, at most 1, as the
 * player's own light, aw_torch.c AW_HeldLightRadius; 1 for the torch) and whether it flickers (*FLICKER: its record
 * flickers or pulses; the torch does); 0 when the entity is no carried light. */
int AW_ItemsCarriedLight(int edict,float flames[AW_HELD_FLAMES][7],int *count,float *scale,int *flicker);
int AW_ItemsCarriedLight(int edict,float flames[AW_HELD_FLAMES][7],int *count,float *scale,int *flicker) {
    int c,k,j,t;const carrier_t *cr;const aw_held_light_t *h;
    *count=0;*scale=1;*flicker=1;
    carriers_check();
    if(edict<=0 || edict>=MAX_EDICTS || (c=(int)light_of_edict[edict]-1)<0 || c>=carrier_count)return 0;
    cr=&carriers[c];
    if(!cr->light || cr->light->free || edict_number(cr->light)!=edict)return 0;
    if(cr->own<0){
        if((t=cr->table)<0 || t>=used || !carries_light(t))return 0;
        memset(flames[0],0,sizeof(flames[0]));
        for(k=0;k<3;k++)flames[0][k]=table[t].emitter[k]*AW_ITEMS_ITEM_SCALE;
        *count=1;return 1;
    }
    if(cr->own>=light_model_count || !light_models[cr->own].ok)return 0;
    h=&light_models[cr->own].held;
    for(k=0;k<h->flames && k<AW_HELD_FLAMES;k++)for(j=0;j<7;j++)flames[k][j]=h->flame[k][j];
    *count=k;
    if(cr->torch_radius>0 && cr->radius>0)*scale=cr->radius<cr->torch_radius?(float)cr->radius/(float)cr->torch_radius:1;
    *flicker=(cr->flags&1)!=0;
    return 1;
}
/* dbg guardtorch: COUNTS[0] carriers this level, [1] of them with their own light model, [2] with their tag's torch,
 * [3] entries made from the stick figure (no tag), [4] holding their light now, [5] lights put out in water, [6] lights
 * put away (freed), [7] light models in use, [8] of so many. */
void AW_ItemsCarriedCounts(unsigned long counts[9]);
void AW_ItemsCarriedCounts(unsigned long counts[9]) {
    int i;unsigned long held=0;
    for(i=0;i<carrier_count;i++)if(carriers[i].actor && !carriers[i].actor->free && carriers[i].light &&
                                    !carriers[i].light->free)held++;
    counts[0]=(unsigned long)carrier_count;counts[1]=carried_own;counts[2]=carried_tag;counts[3]=carried_derived;
    counts[4]=held;counts[5]=carried_out_water;counts[6]=carried_swaps;counts[7]=(unsigned long)light_model_count;
    counts[8]=LIGHT_MODELS;
}
int AW_CombatSlotState(edict_t *e,float *health);   /* aw_combat.c: 0 not fighting, 1 fighting, 2 dead */
/* Every server frame (SV_Physics): each carrier's left hand by the original's rule (AW_ItemsLeftHand): its light taken
 * out while torches are out (AW_GuardTorchWanted: the hour, the weather and the room at the player's place, or
 * forced) and it does not fight with a shield or a weapon that takes both hands, put away otherwise; its light moved
 * with its hand. Its look at the water once a second, as the original's update (a light held in water goes out: one
 * fewer in its record, aw_items_light_out). A dead carrier keeps what it held (the original updates no dead actor); a
 * werewolf holds nothing. Cost per carrier: one fight lookup and a few compares a frame, one point test a second; an
 * edict made or freed only when its light is taken out or put away (the light model stays precached, its held file in
 * memory: about 130 bytes a light model). */
void AW_ItemsCarriedUpdate(void) {
    int i,t,n,out,fight,shield,hides,left,made;carrier_t *c;edict_t *a,*e;
    carriers_check();
    out=AW_GuardTorchWanted();
    for(i=0;i<carrier_count;i++){
        c=&carriers[i];a=c->actor;t=c->table;
        if(!a || a->free || t<0 || t>=used || model_of(a)!=table[t].model || turned(a) || c->item<=0 ||
           c->item>=MAX_MODELS || !sv.model_precache[c->item]){light_free(i);continue;}
        if((fight=AW_CombatSlotState(a,NULL))==2){            /* dead: as it was */
            if(c->light && !c->light->free)carried_pose(i);
            continue;
        }
        n=edict_number(a);
        shield=n && own_known[n]?own_item[n][1]>0:table[t].item[1]>0;
        hides=AW_ItemsWeaponHidesLeft(c->weapon);
        if(sv.time>=c->water_at){
            vec3_t torso;
            c->water_at=(float)sv.time+1;
            VectorCopy(a->v.origin,torso);torso[2]+=16;
            c->wet=a->v.waterlevel>=2 || SV_PointContents(torso)<=CONTENTS_WATER;
            /* the light it would hold goes out in the water, one a second while it has one (actors.cpp 1137-1146) */
            if(c->wet && c->count>0 && AW_ItemsLeftHand(1,out,fight==1,shield,hides,0)==AW_ITEMS_LEFT_LIGHT){
                carried_out_water++;
                c->count=aw_items_light_out && c->record_item>=0?aw_items_light_out(a,c->record_item):0;
                if(c->count<0)c->count=0;
            }
        }
        left=AW_ItemsLeftHand(c->count>0,out,fight==1,shield,hides,c->wet);
        if(left!=AW_ITEMS_LEFT_LIGHT){light_free(i);continue;}
        made=0;
        if(!(e=c->light) || e->free){
            e=carriers[i].light=ED_Alloc();       /* one edict a carrier, at most CARRIERS (the map gate's count) */
            e->v.classname=item_classname();      /* one string a level (HELD-ITEM-NAME-HUNK-GROWS-68) */
            e->v.model=sv.model_precache[c->item]-pr_strings;e->v.modelindex=c->item;
            e->v.movetype=MOVETYPE_NONE;e->v.solid=SOLID_NOT;e->v.frame=0;
            if((n=edict_number(e))!=0)light_of_edict[n]=(unsigned char)(i+1);
            made=1;
        }
        if((n=edict_number(a))!=0)holding_of_edict[n]=(unsigned char)(i+1);
        rows_first=made;carried_pose(i);rows_first=0;   /* a light taken out now: posed from the model (bones_table) */
    }
}

void AW_ItemsHide(edict_t *items[AW_ITEMS_KINDS]) {
    int k;
    for(k=0;k<AW_ITEMS_KINDS;k++){if(items[k] && !items[k]->free)ED_Free(items[k]);items[k]=NULL;}
    shown_drop(items);
}
/* ARENA-RANGED-NO-AMMO-69: the weapon in ACTOR's hand changes in a fight (aw_combat.c rerate, its rounds ran out):
 * ITEMS' weapon entity goes at once (what the swap leaves is never kept: memory unload-previous-on-swap) and, for ITEM
 * an AITM row among its spare weapons or -2 its record's own weapon (the ranged one, its rounds back), a new one shows
 * that weapon's model on the same bone; -1 leaves the hand empty (the fists). The set stays in the send's list while it
 * holds anything (AW_ItemsPreSend). 1 when the hand shows the weapon. Declared where it is called (aw_combat.c), not in
 * aw_items.h (a build stage reads that header). */
int AW_ItemsWield(edict_t *actor,edict_t *items[AW_ITEMS_KINDS],int item);
int AW_ItemsWield(edict_t *actor,edict_t *items[AW_ITEMS_KINDS],int item) {
    int t=-1,k,own,i=0;edict_t *e;string_t name=0;
    level_check();
    if(items[0] && !items[0]->free)ED_Free(items[0]);
    items[0]=NULL;
    name=item_classname();      /* one string a level, as every item edict (HELD-ITEM-NAME-HUNK-GROWS-68) */
    if(item!=-1 && actor && !actor->free && !turned(actor) && frames_match(model_of(actor),t=entry_of(model_of(actor)))){
        own=own_of(actor);
        /* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.74): its record's own weapon by its row is its own model again (a bound
         * weapon went and rerate took its own one up; before, that row was looked for among the spares only) */
        if(item>=0 && own && own_state[own].row[0]==item)item=-2;
        if(item==-2){i=own?own_item[own][0]:table[t].item[0];if(!own && i>0 && !held_item_ok(actor,t,0,i))i=0;
                     if(own && !AW_ItemsOwnShows(&own_state[own],0))i=0;}   /* v0.0.72: taken from it: an empty hand */
        else for(k=0;k<spare_count;k++)
            if(spares[k].edict==NUM_FOR_EDICT(actor) && spares[k].item==(unsigned short)item){i=spares[k].model;break;}
        if(i>0 && i<MAX_MODELS && sv.model_precache[i] && AW_ItemsIsItemPath(sv.model_precache[i]) &&
           !(table[t].skel && table[t].bone[0]<0)){
            e=ED_Alloc();
            e->v.classname=name;
            e->v.model=sv.model_precache[i]-pr_strings;e->v.modelindex=i;
            e->v.movetype=MOVETYPE_NONE;e->v.solid=SOLID_NOT;e->v.frame=0;
            held_scale(e,t,actor);            /* ACTOR-HELD-ITEM-NOT-RACE-SCALED-69 */
            items[0]=e;
            if(shown_of(items)<0 && shown_count<AW_ITEMS_SHOWN){
                shown[shown_count].actor=actor;shown[shown_count].items=items;shown[shown_count].frame=-1;shown_count++;
            }
            rows_first=1;AW_ItemsUpdate(actor,items);rows_first=0;   /* the new weapon: posed from the model */
            return 1;
        }
    }
    if(!items[1] || items[1]->free)shown_drop(items);
    return 0;
}
/* ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69: a shown set handed from one holder to another (a fight slot's to the sheathe
 * list of aw_combat.c while its put-away plays): the entities and the send's pose of them follow (AW_ItemsPreSend);
 * FROM is left empty. Declared where it is called (aw_combat.c), not in aw_items.h (a build stage reads that header). */
void AW_ItemsMoveSet(edict_t *from[AW_ITEMS_KINDS],edict_t *to[AW_ITEMS_KINDS]);
void AW_ItemsMoveSet(edict_t *from[AW_ITEMS_KINDS],edict_t *to[AW_ITEMS_KINDS]) {
    int k,i=shown_of(from);
    for(k=0;k<AW_ITEMS_KINDS;k++){to[k]=from[k];from[k]=NULL;}
    if(i>=0)shown[i].items=to;
}
/* ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69 (v0.0.72): ITEM (an AITM row) may be held by an actor of this level: the one
 * bit test aw_mwhost.c makes for every change of a record's items before it looks for the actor's edict. Declared
 * where it is called, not in aw_items.h (a build stage reads that header). */
void AW_ItemsOwnCounts(unsigned long out[3]);   /* dbg animkit pick (aw_animkit.c), declared there */
void AW_ItemsOwnCounts(unsigned long out[3]) {out[0]=own_gone_shown;out[1]=own_gone_lights;out[2]=own_gone_at_spawn;}
int AW_ItemsHoldsRow(int item);
int AW_ItemsHoldsRow(int item) {
    return item>=0 && (held_bits[(item%HELD_BITS)>>3]&(1<<(item&7)));
}
/* ACTOR's record now has LEFT of ITEM (aw_mwhost.c, from aw_actorstate.c aw_actor_item_changed: a take from its body, a
 * steal, a trade, a script's RemoveItem): the weapon or the shield it held of that item leaves every set showing it
 * (its fight slot's, the put-away's, its body's) at once, and the light it carries goes out of its hand when none is
 * left; an item put back shows from its next show. A dead carrier keeps holding a light it still has (OpenMW updates no
 * dead actor's light) but lets go of one taken from it. Cost: one look per set shown (at most AW_ITEMS_SHOWN), for an
 * item an actor holds; nothing for any other. Declared where it is called. */
void AW_ItemsRecordChanged(edict_t *actor,int item,int left);
void AW_ItemsRecordChanged(edict_t *actor,int item,int left) {
    int n,gone,i,k;
    if(!actor || actor->free || item<0)return;
    level_check();
    n=edict_number(actor);
    if(n && own_known[n] && (gone=AW_ItemsOwnChanged(&own_state[n],item,left))!=0){
        for(i=shown_count-1;i>=0;i--){       /* backwards: a set left empty leaves the list */
            edict_t **items=shown[i].items;int any=0;
            if(shown[i].actor!=actor)continue;
            for(k=0;k<AW_ITEMS_KINDS;k++){
                if((gone&(1<<k)) && items[k]){if(!items[k]->free)ED_Free(items[k]);items[k]=NULL;own_gone_shown++;}
                if(items[k])any=1;
            }
            if(!any)shown_drop(items);
        }
    }
    if((i=carrier_of(actor))>=0 && carriers[i].record_item==item){
        carriers[i].count=left>0?left:0;
        if(!carriers[i].count && carriers[i].light){light_free(i);own_gone_lights++;}
    }
}

int AW_ItemsKinds(edict_t *actor) {
    int t,k,kinds=0,own;
    level_check();
    if(!actor || actor->free || (t=entry_of(model_of(actor)))<0)return 0;
    own=own_of(actor);
    for(k=0;k<AW_ITEMS_KINDS;k++)if(own?own_item[own][k]>0:table[t].item[k])kinds|=1<<k;
    if(carrier_of(actor)>=0)kinds|=AW_ITEMS_LIGHT;     /* its own record's light, or its tag's torch */
    return kinds;
}
/* A single active player alias: optional per-frame tags use the same parser
 * and bounds as NPC attachments. Storage is released on model/scene change. */
static model_t *player_tag_model;
static float *player_tag_rows;
static int player_tag_frames,player_tag_failed;
void AW_ItemsAliasClear(void){
    free(player_tag_rows);player_tag_rows=NULL;player_tag_model=NULL;
    player_tag_frames=player_tag_failed=0;
}
int AW_ItemsAliasTag(model_t *model,int frame,int kind,float tag[6]){
    FILE *f=NULL;int size,n;char path[96],paths[AW_ITEMS_KINDS][AW_ITEMS_PATH],*text;
    if(!model || model->type!=mod_alias || kind<0 || kind>=AW_ITEMS_KINDS)return 0;
    if(player_tag_model!=model){AW_ItemsAliasClear();player_tag_model=model;}
    if(player_tag_failed)return 0;
    if(!player_tag_rows){
        n=(int)strlen(model->name);
        if(n<5 || n>80 || model->numframes<1 || model->numframes>AW_ITEMS_MAX_FRAMES)goto unavailable;
        strcpy(path,model->name);strcpy(path+n-4,".tag");
        size=COM_FOpenFile(path,&f);
        if(!f || size<20 || size>AW_ITEMS_MAX_FRAMES*AW_ITEMS_ROW*16+256)goto unavailable;
        text=(char *)AW_TryMalloc(size+1);if(!text)goto unavailable;
        if(fread(text,1,size,f)!=(size_t)size){free(text);goto unavailable;}
        fclose(f);f=NULL;text[size]=0;
        player_tag_rows=(float *)AW_TryMalloc(model->numframes*AW_ITEMS_ROW*sizeof(float));
        if(!player_tag_rows){free(text);goto unavailable;}
        player_tag_frames=AW_ItemsParse(text,model->numframes,player_tag_rows,model->numframes,paths);
        free(text);
        if(player_tag_frames!=model->numframes){free(player_tag_rows);player_tag_rows=NULL;goto unavailable;}
    }
    if(frame<0)return 1;
    if(frame>=player_tag_frames || !tag)return 0;
    memcpy(tag,player_tag_rows+frame*AW_ITEMS_ROW+kind*6,6*sizeof(float));return 1;
 unavailable:
    if(f)fclose(f);
    player_tag_failed=1;
    Con_Printf("Player equipment tags unavailable for %s; item pose not substituted.\n",model->name);return 0;
}
#endif
