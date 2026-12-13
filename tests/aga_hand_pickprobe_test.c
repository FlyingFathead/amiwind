/* SPDX-License-Identifier: GPL-2.0-or-later
 * PICKPROBE-HELD-MODEL-70: a lockpick or probe in the right hand is held in first person with its own model, on the
 * arms from parts' weapon bone, in their pickprobe stance (the first-person table's 'pp' group, aw_hand_models.h
 * AW_HAND_PICKPROBE_STANCE); a table without that stance (an older image) holds it in the one-handed stance; no baked
 * arms or tags hold it. The real aw_hand_models.c, the hooks of aw_inventory.c (the item in the hand) and aw_view.c
 * (the arms from parts and their bone) stubbed. Before v0.0.73 the hand item hook took weapons only and the arms showed
 * the empty hand (PICKPROBE-DRAWN-EMPTY-HAND-70). */
#include "quakedef.h"
#include "aw_character.h"
#include "aw_hand_models.h"
#include "aw_torch.h"
#include <assert.h>
#include <stdarg.h>
#ifndef AW_HAND_PICKPROBE_ITEM          /* an engine before the stance: the same values, so the test runs and fails */
#define AW_HAND_PICKPROBE_ITEM 64
#define AW_HAND_PICKPROBE_STANCE 11
#endif
const char *AW_HandWeaponDrawn(int *stance,int *on_bone) __attribute__((weak));
extern int (*aw_hand_parts_apply)(const char *race,int female,int stance,int frame);   /* aw_hand_models.c */
client_state_t cl;aw_character_t aw_character;aw_race_t aw_races[16];int aw_race_count;
int com_filesize;
int r_framecount;
int aw_magic_cast_range=2;
int (*aw_hand_held_light)(float origin[3],float angles[3]);
const aw_held_light_t *AW_HeldLight(void){return NULL;}
const aw_held_light_t *AW_HeldLightShown(void){return NULL;}
int AW_TorchLoadHandAssets(void){return 1;}
void AW_TorchUseHandAssets(int enabled){(void)enabled;}
void AW_TorchReleaseLegacyCache(void){}
int AW_TorchFrame(void){return 0;}
int AW_TorchEquipped(void){return 0;}
static int warnings;
void Con_Printf(char *fmt,...){(void)fmt;warnings++;}
int Hunk_LowMark(void){return 0;}
void Hunk_FreeToLowMark(int mark){(void)mark;}
/* the hand catalogue (one appearance, the Nord man) and the weapon tags (one stance, the one-handed, at rest) */
static byte catalogue[8+196],tags[8+28*24],tokens[8];
byte *COM_LoadHunkFile(char *name){
    if(!strcmp(name,"gfx/hand-models.awh")){com_filesize=sizeof(catalogue);return catalogue;}
    assert(!strcmp(name,"gfx/hand-weapons.aww"));com_filesize=sizeof(tags);return tags;
}
qboolean Mod_CanFindName(const char *name){(void)name;return 1;}
#define PICK "progs/inv/misc_lockpick.mdl"
#define SWORD "progs/items/w_longsword.mdl"
static const char *const files[]={"progs/hands/nord_m.mdl","progs/hands/nord_m_t.mdl",PICK,SWORD};
static const int file_frames[]={28,8,1,1};
static model_t legacy,models[4],parts;
static int file_of(const char *name){
    int i;
    for(i=0;i<4;i++)if(!strcmp(files[i],name))return i;
    return -1;      /* any other file (the baked stance arms) is not in this image */
}
int COM_FOpenFile(char *name,FILE **file){
    byte header[84];int i=file_of(name);*file=NULL;
    if(i<0)return -1;
    memset(header,0,sizeof(header));memcpy(header,"IDPO",4);header[4]=6;header[68]=(byte)file_frames[i];
    *file=tmpfile();assert(*file);assert(fwrite(header,1,sizeof(header),*file)==sizeof(header));rewind(*file);
    return sizeof(header);
}
model_t *Mod_ForName(char *name,qboolean crash){
    int i=file_of(name);assert(!crash && i>=0);
    strcpy(models[i].name,name);models[i].type=mod_alias;models[i].numframes=file_frames[i];
    models[i].cache.data=&tokens[i];return &models[i];
}
void Cache_Free(cache_user_t *cache){assert(cache->data);cache->data=NULL;}
/* aw_inventory.c (inv_weapon_item): what the right hand holds */
static int held_value;static const char *held_model;
static int held_item(int *weapon,char model[64]){
    if(!held_value)return 0;
    *weapon=held_value;strcpy(model,held_model);return 1;
}
/* aw_view.c (hand_parts_apply, hand_parts_bone_tag): a table of TABLE_STANCES stances of 28 frames */
static int table_stances,asked[4],asks,bone_ok;
static int parts_apply(const char *race,int female,int stance,int frame){
    (void)race;(void)female;
    if(asks<4)asked[asks]=stance;
    asks++;
    if(stance<0 || stance>=table_stances)return 0;
    strcpy(parts.name,"progs/parts/aa/aaaaaaaaaa.mdl");parts.type=mod_alias;
    cl.viewent.model=&parts;cl.viewent.frame=stance*AW_HAND_WEAPON_FRAMES+frame;return 1;
}
static int bone_tag(int hand,float tag[6]){
    int i;
    assert(hand==AW_HAND_RIGHT);
    for(i=0;i<6;i++)tag[i]=0;
    tag[0]=3;tag[1]=-2;tag[2]=1;           /* the weapon bone 3 forward, 2 right, 1 up of the view model */
    return bone_ok;
}
static void build(void){
    byte *p=catalogue+8;
    memset(catalogue,0,sizeof(catalogue));memcpy(catalogue,"AWH1",4);catalogue[5]=1;catalogue[7]=196;
    strcpy((char *)p,"nord");sprintf((char *)p+68,"%s",files[0]);sprintf((char *)p+132,"%s",files[1]);
    memset(tags,0,sizeof(tags));memcpy(tags,"AWW1",4);tags[5]=1;tags[7]=AW_HAND_WEAPON_FRAMES;
    strcpy(legacy.name,"progs/v_nord.mdl");legacy.type=mod_alias;legacy.cache.data=&tokens[7];
    aw_race_count=1;strcpy(aw_races[0].id,"nord");
}
/* one frame of the first-person view: the arms (AW_HandModelsApply), then the right hand's item (AW_HandWeaponItemApply)
 * as r_main.c R_DrawViewModel draws them. Returns the item model drawn, or NULL. */
static model_t *frame_drawn(int frame,model_t **arms){
    cl.viewent.model=&legacy;cl.viewent.frame=frame;
    memset(cl.viewent.origin,0,sizeof(cl.viewent.origin));memset(cl.viewent.angles,0,sizeof(cl.viewent.angles));
    asks=0;
    assert(AW_HandModelsApply());
    *arms=cl.viewent.model;
    return AW_HandWeaponItemApply()?cl.viewent.model:NULL;
}
int main(void){
    model_t *arms,*item;int stance=-1,on_bone=-1,f;
    build();AW_HandModelsLoad();
    aw_hand_weapon_item=held_item;aw_hand_parts_apply=parts_apply;aw_hand_parts_bone_tag=bone_tag;
    /* the pure rules: the tool's stance after the spell stances, held beside a carried light (not a two-handed type) */
    assert(AW_HandStance(AW_HAND_PICKPROBE_ITEM)==AW_HAND_PICKPROBE_STANCE-1);
    assert(AW_HandStanceOneHanded(AW_HAND_PICKPROBE_STANCE-1));
    assert(AW_HAND_PICKPROBE_STANCE==AW_HAND_SPELL_STANCE+3);   /* after self, touch and target */
    assert(AW_HandStance(13)==-1 && AW_HandStance(63)==-1 && AW_HandStance(65)==-1);
    /* 1. a lockpick readied, the image's table with the pickprobe stance (12 stances): the arms at stance 11, the pick's
     *    own model on their weapon bone, every frame of the stance (idle, draw, lower, the use) */
    held_value=AW_HAND_PICKPROBE_ITEM;held_model=PICK;table_stances=12;bone_ok=1;
    for(f=0;f<AW_HAND_WEAPON_FRAMES;f++){
        item=frame_drawn(f,&arms);
        assert(asked[0]==AW_HAND_PICKPROBE_STANCE && arms==&parts);
        assert(item==&models[2] && !strcmp(item->name,PICK) && cl.viewent.frame==0);
        assert(cl.viewent.origin[0]==3 && cl.viewent.origin[1]==-2 && cl.viewent.origin[2]==1);
    }
    assert(AW_HandWeaponDrawn);
    assert(!strcmp(AW_HandWeaponDrawn(&stance,&on_bone),PICK) && stance==AW_HAND_PICKPROBE_STANCE && on_bone==1);
    /* 2. no weapon bone this frame: no baked tags hold a pick, it is not drawn (never at the view's origin) */
    bone_ok=0;item=frame_drawn(5,&arms);assert(arms==&parts && !item);
    assert(!AW_HandWeaponDrawn(&stance,&on_bone)[0] && stance==-1);
    bone_ok=1;
    /* 3. an older image's table (11 stances, no pickprobe): the one-handed stance holds it, as the original falls back to
     *    the one-handed long blade's group */
    table_stances=11;item=frame_drawn(7,&arms);
    assert(asks==2 && asked[0]==AW_HAND_PICKPROBE_STANCE && asked[1]==1 && cl.viewent.model==&models[2] && item);
    assert(!strcmp(AW_HandWeaponDrawn(&stance,&on_bone),PICK) && stance==1 && on_bone==1);
    /* 4. the arms from parts off (aw_hand_parts 0): the baked arms have no pickprobe stance: the bare hands, no item */
    aw_hand_parts_apply=NULL;table_stances=12;item=frame_drawn(3,&arms);
    assert(arms==&models[0] && !item);
    aw_hand_parts_apply=parts_apply;
    /* 5. a long blade (weapon value 2) still rides the one-handed stance (1) on the bone, unchanged */
    held_value=2;held_model=SWORD;item=frame_drawn(9,&arms);
    assert(asked[0]==1 && item==&models[3]);
    assert(!strcmp(AW_HandWeaponDrawn(&stance,&on_bone),SWORD) && stance==1 && on_bone==1);
    /* 6. nothing in the hand: the bare hands' stance, nothing drawn */
    held_value=0;item=frame_drawn(2,&arms);assert(asked[0]==0 && !item);
    puts("A lockpick or probe is held in first person: its own model on the arms' weapon bone at the pickprobe stance; "
         "the one-handed stance on an older table; never on the baked arms; a weapon unchanged.");
    return 0;
}
