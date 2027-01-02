/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "quakedef.h"
#include "aw_character.h"
#include "aw_hand_models.h"
#include "aw_torch.h"
#include <assert.h>
#include <stdarg.h>
client_state_t cl;server_t sv;aw_character_t aw_character;aw_race_t aw_races[16];int aw_race_count;
double host_frametime=.05;
int com_filesize;
static unsigned char metadata[372];
static model_t arms,shield,axe,stance,base;
/* BLOCK-HIDES-WEAPON-79: the weapon in the right hand while the shield guards */
static unsigned char weapon_tags[8+6*28*24];
static int weapon_kind,light_down,magic_ready;
static const char *weapon_file="progs/items/steel_axe.mdl";
static int weapon_item(int *weapon,char path[64]){if(!weapon_kind)return 0;*weapon=weapon_kind;strcpy(path,weapon_file);return 1;}
static int nothing_readied(void){return light_down;}
static int magic(void){return magic_ready;}
static int owned=1,guarding=1,warnings,loads,probes,reads,badframes,missing,slots=1,torch;
static int slot_budget=-1;
int AW_CombatGuarding(void){return guarding;}
static float block_left;   /* the seconds a blocked hit is still shown */
float AW_CombatBlockShown(void){return block_left;}
int AW_TorchEquipped(void){return torch;}
/* the held light's half in aw_torch.c and the renderer's frame (HELD-LIGHT-OWN-MODEL-61): no held light here */
int r_framecount;
int (*aw_hand_held_light)(float origin[3],float angles[3]);
const aw_held_light_t *AW_HeldLight(void){return NULL;}
const aw_held_light_t *AW_HeldLightShown(void){return NULL;}
void AW_TorchUseHandAssets(int value){(void)value;}
/* the ordinary arms after the guard: no torch and no magic here */
int aw_magic_cast_range;
int AW_TorchFrame(void){return 0;}
void AW_TorchReleaseLegacyCache(void){}
int AW_ModalWorldFrozen(void){return 0;}
void Con_Printf(char *fmt,...){(void)fmt;warnings++;}
void Cache_Free(cache_user_t *c){c->data=NULL;}
int Hunk_LowMark(void){return 0;}
void Hunk_FreeToLowMark(int mark){assert(!mark);}
byte *COM_LoadHunkFile(char *name){
    if(!strcmp(name,"gfx/hand-weapons.aww")){com_filesize=sizeof(weapon_tags);return weapon_tags;}
    assert(!strcmp(name,"gfx/block-models.awb"));reads++;com_filesize=missing?0:sizeof(metadata);
    return missing?NULL:metadata;
}
static void be32(unsigned char *p,unsigned long n){p[0]=n>>24;p[1]=n>>16;p[2]=n>>8;p[3]=n;}
static int equipment(char id[64],char path[64]){
    if(!owned)return 0;strcpy(id,"steel_shield");strcpy(path,"progs/inv/steel_shield.mdl");return 1;
}
int COM_FOpenFile(char *name,FILE **file){
    byte header[84];int frames=!strcmp(name,"progs/hands/nord_m_b.mdl")?8:!strcmp(name,"progs/hands/nord_m_1h.mdl") ||
        !strcmp(name,"progs/hands/nord_m.mdl")?28:!strcmp(name,"progs/hands/nord_m_t.mdl")?8:1;
    assert(frames>=8 || !strcmp(name,"progs/inv/steel_shield.mdl") || !strcmp(name,weapon_file));
    probes++;memset(header,0,sizeof(header));memcpy(header,"IDPO",4);header[4]=6;header[68]=badframes?2:frames;
    *file=tmpfile();assert(*file);fwrite("PAK OFFSET",1,10,*file);fwrite(header,1,84,*file);fseek(*file,10,SEEK_SET);return 84;
}
qboolean Mod_CanFindName(const char *name){(void)name;return slots && slot_budget!=0;}
model_t *Mod_ForName(char *name,qboolean crash){
    model_t *m;assert(!crash);loads++;m=strstr(name,"nord_m_b")?&arms:strstr(name,"nord_m_1h")?&stance:strstr(name,"shield")?&shield:&axe;
    if(slot_budget>=0){assert(slot_budget>0);slot_budget--;}
    strcpy(m->name,name);m->type=mod_alias;m->numframes=m==&arms?8:m==&stance?28:1;return m;
}
static int apply(void){cl.viewent.model=&base;cl.viewent.frame=18;return AW_HandBlockApply();}
static void setup(void){
    static const unsigned long times[8]={0,167,333,533,733,933,1133,1333};int i;
    memset(metadata,0,sizeof(metadata));memcpy(metadata,"AWB1",4);metadata[5]=1;metadata[7]=132;
    be32(metadata+8,1333);be32(metadata+12,333);
    for(i=0;i<8;i++)be32(metadata+16+28*i,times[i]);
    strcpy((char *)metadata+240,"nord");strcpy((char *)metadata+308,"progs/hands/nord_m_b.mdl");
    strcpy(base.name,"progs/v_nord.mdl");base.type=mod_alias;base.numframes=28;
}
/* The weapon drawn this frame after the guard's arms and its shield, as r_main.c R_DrawViewModel asks for them: 1 with
 * its place less the view's own, in the view's axes (a level view straight ahead). */
static int weapon_beside(int kind,float at[3]){
    entity_t saved;int i,drawn,on_bone,stance;
    weapon_kind=kind;
    memset(cl.viewent.angles,0,sizeof(cl.viewent.angles));
    cl.viewent.origin[0]=100;cl.viewent.origin[1]=200;cl.viewent.origin[2]=300;
    assert(apply() && cl.viewent.model==&arms);
    saved=cl.viewent;
    assert(AW_HandBlockItemApply() && cl.viewent.model==&shield);
    cl.viewent=saved;drawn=AW_HandWeaponItemApply();
    if(drawn){
        assert(cl.viewent.model==&axe && !cl.viewent.frame);
        assert(!strcmp(AW_HandWeaponDrawn(&stance,&on_bone),weapon_file) && !on_bone);
        for(i=0;i<3;i++)at[i]=cl.viewent.origin[i]-saved.origin[i];
    }else assert(cl.viewent.model==&arms && !AW_HandWeaponDrawn(NULL,NULL)[0]);
    cl.viewent=saved;return drawn;
}
static void weapon_while_guarding(void){
    /* 1 + the record's type: short blade, long blade, mace, axe; then the two-handed ones, the bow and the crossbow */
    static const int one_handed[5]={1,2,4,8,12},others[7]={3,5,6,7,9,10,11};
    unsigned char looks[8+196];float at[3];int i,s,f;
    memset(looks,0,sizeof(looks));memcpy(looks,"AWH1",4);looks[5]=1;looks[7]=196;
    strcpy((char *)looks+8,"nord");strcpy((char *)looks+8+68,"progs/hands/nord_m.mdl");
    strcpy((char *)looks+8+132,"progs/hands/nord_m_t.mdl");
    /* every stance's first frame holds the weapon at (8 + stance, -5, -6): any other frame is a wrong place */
    memset(weapon_tags,0,sizeof(weapon_tags));memcpy(weapon_tags,"AWW1",4);weapon_tags[5]=6;weapon_tags[7]=28;
    for(s=0;s<6;s++)for(f=0;f<28;f++){
        unsigned char *p=weapon_tags+8+(s*28+f)*24;
        be32(p,(unsigned long)((f?60:8+s)*65536));be32(p+4,(unsigned long)(-5*65536));be32(p+8,(unsigned long)(-6*65536));
    }
    assert(AW_HandModelsDecode(looks,sizeof(looks)));
    guarding=1;owned=1;
    assert(!weapon_beside(0,at));                                  /* nothing in the hand */
    aw_hand_weapon_item=weapon_item;
    for(i=0;i<5;i++){
        int kind=one_handed[i],row=kind==12?5:0;
        for(f=0;f<20;f++){                                         /* the whole guard: up, and held */
            assert(weapon_beside(kind,at));
            assert(fabs(at[0]-(8+row+AW_BLOCK_VIEW_FORWARD))<.01 && fabs(at[1]+5)<.01 && fabs(at[2]+6)<.01);
        }
    }
    /* a lockpick or probe is held in the one-handed pose too */
    assert(weapon_beside(AW_HAND_PICKPROBE_ITEM,at) && fabs(at[0]-(8+AW_BLOCK_VIEW_FORWARD))<.01);
    for(i=0;i<7;i++)assert(!weapon_beside(others[i],at));          /* no second hand here to hold them */
    /* put away, or magic ready: as the hands beside no shield show it */
    aw_hand_light_down=nothing_readied;light_down=1;assert(!weapon_beside(8,at));light_down=0;assert(weapon_beside(8,at));
    aw_hand_weapon_hidden=magic;weapon_kind=8;magic_ready=1;assert(!apply() && !AW_HandWeaponItemApply());
    magic_ready=0;assert(weapon_beside(8,at));
    /* a blocked hit alone, the key not held: the same guard, the weapon in it from the hit to the recovery's end */
    AW_HandModelsReset();guarding=0;weapon_kind=8;
    for(f=0,block_left=1;block_left>0;block_left-=.05f,f++){
        assert(weapon_beside(8,at) && fabs(at[0]-(8+AW_BLOCK_VIEW_FORWARD))<.01);
        assert(cl.viewent.frame>=2);                               /* from the hit on, never the raise */
    }
    assert(f>=19);block_left=0;guarding=1;
    /* no model slot left for the weapon: the guard and its shield stay, the weapon is missing, said once */
    AW_HandModelsReset();slot_budget=2;i=loads;f=warnings;
    for(s=0;s<30;s++)assert(!weapon_beside(8,at));
    assert(loads==i+2 && warnings==f+1);slot_budget=-1;
    AW_HandModelsReset();assert(weapon_beside(8,at));
    /* the shield comes down: its arms leave the view, and the weapon no longer rides them */
    guarding=0;for(i=0;i<60 && apply();i++);assert(i<60);
    assert(cl.viewent.model==&base && !AW_HandWeaponItemApply());
    /* and the ordinary arms hold it again at their own tag, not four units further forward */
    memset(cl.viewent.angles,0,sizeof(cl.viewent.angles));cl.viewent.frame=0;
    cl.viewent.origin[0]=100;cl.viewent.origin[1]=200;cl.viewent.origin[2]=300;
    assert(AW_HandModelsApply() && cl.viewent.model==&stance && AW_HandWeaponItemApply() && cl.viewent.model==&axe);
    assert(fabs(cl.viewent.origin[0]-108)<.01 && fabs(cl.viewent.origin[1]-195)<.01 && fabs(cl.viewent.origin[2]-294)<.01);
    aw_hand_weapon_item=NULL;aw_hand_weapon_hidden=NULL;aw_hand_light_down=NULL;guarding=1;weapon_kind=0;
    AW_HandModelsReset();
}
int main(void){
    int i,before,probe_before;
    setup();AW_HandModelsReset();assert(!apply() && !loads && !reads);
    aw_hand_block_item=equipment;owned=0;assert(!apply() && !reads);
    owned=1;guarding=0;assert(!apply() && !reads);
    guarding=1;assert(apply() && cl.viewent.model==&arms && loads==2 && reads==1 && probes==2);
    before=loads;probe_before=probes;
    for(i=0;i<50;i++)assert(apply());
    assert(cl.viewent.frame==2 && loads==before && probes==probe_before && reads==1);
    assert(AW_HandBlockItemApply() && cl.viewent.model==&shield && cl.viewent.frame==0);
    owned=0;assert(!apply() && !AW_HandBlockItemApply());owned=1;
    torch=1;assert(!apply());torch=0;
    AW_HandModelsReset();badframes=1;before=warnings;assert(!apply());
    for(i=0;i<30;i++)assert(!apply());assert(warnings==before+1);badframes=0;
    AW_HandModelsReset();missing=1;before=warnings;assert(!apply());
    for(i=0;i<30;i++)assert(!apply());assert(warnings==before+1);missing=0;
    AW_HandModelsReset();slots=0;before=warnings;assert(!apply());
    for(i=0;i<30;i++)assert(!apply());assert(warnings==before+1);slots=1;
    AW_HandModelsReset();slot_budget=1;before=loads;assert(!apply());
    assert(loads==before+1); /* Arms consume the last slot; no shield load is attempted. */
    slot_budget=-1;
    AW_HandModelsReset();assert(apply());cl.paused=1;
    for(i=0;i<30;i++)assert(apply());assert(cl.viewent.frame==0);cl.paused=0;
    weapon_while_guarding();
    puts("Actual equipment gating, lazy block probes, torch/ownership fallback, once-only failures and the weapon "
         "beside the guard passed.");return 0;
}
