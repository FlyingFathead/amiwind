/* SPDX-License-Identifier: GPL-2.0-or-later
 * ARENA-LOADOUT-WEAPON-LOST-78: what the third-person body without parts carries, and when the light is put away, with a
 * practice loadout over the character's own worn things. held_slice.c is aw_view.c's left_put_away and view_held and the
 * two hand rules, cut out as the engine has them (tests/test_light_and_weapon.py); the inventory, the models and the
 * tags are stubs. Each case prints the things drawn, in order. */
#include "quakedef.h"
#include "aw_view.h"
#include "aw_combat.h"
#include "aw_inventory.h"
#include "aw_hand_models.h"
#include "aw_items.h"
#include "aw_player_parts.h"
#include "aw_torch.h"
#include <assert.h>

server_t sv;server_static_t svs;client_static_t cls;client_state_t cl;
int aw_magic_readied;
static entity_t body,held_body;
static model_t *body_model,*held_model;
static const void *body_parts;
static int body_torch,held_visible;
static aw_view_torch_t body_emitter;
static entity_t inventory_held[2];
static entity_t *held_draws[AW_PARTS_MAX+2];
static int held_cursor,held_draw_count;

static edict_t you;static eval_t goal;
static edict_t *local_player(void){return &you;}
static void parts_draws(edict_t *p){(void)p;assert(!"the body has no parts here");}
static int held_ready(void){return held_model!=NULL;}
eval_t *GetEdictFieldValue(edict_t *ed,char *field){return ed==&you && !strcmp(field,"aw_hand_goal")?&goal:NULL;}
int AW_ViewEquipmentReady(void){return 1;}

/* the character's worn hands and, over them, a loadout's */
static const aw_inventory_item_t *worn[2],*loadout[2];static int loadout_on;
static int hand(const aw_inventory_item_t **from,int slot,aw_inventory_item_t *out){
    const aw_inventory_item_t *item=from[slot==AW_SLOT_LEFT];
    assert(slot==AW_SLOT_LEFT || slot==AW_SLOT_RIGHT);
    if(!item)return 0;
    *out=*item;return 1;
}
int AW_InventoryEquippedItem(int slot,aw_inventory_item_t *out){return hand(worn,slot,out);}
int AW_InventoryHeldItem(int slot,aw_inventory_item_t *out){return hand(loadout_on?loadout:worn,slot,out);}
int AW_InventoryLoadoutOn(void);
int AW_InventoryLoadoutOn(void){return loadout_on;}

static model_t models[8];static int model_count;
model_t *Mod_ForName(char *name,qboolean crash){
    int i;(void)crash;
    for(i=0;i<model_count;i++)if(!strcmp(models[i].name,name))return &models[i];
    assert(model_count<8);strcpy(models[model_count].name,name);models[model_count].type=mod_alias;models[model_count].numframes=1;
    return &models[model_count++];
}
void *Cache_Check(cache_user_t *c){return c;}
int AW_ItemsAliasTag(struct model_s *model,int frame,int kind,float tag[6]){
    (void)model;(void)frame;(void)kind;memset(tag,0,6*sizeof(*tag));return 1;
}
void AW_ItemsPose(const float *tag6,const float origin[3],float yaw,float out_origin[3],float out_angles[3]){
    (void)tag6;(void)yaw;VectorCopy(origin,out_origin);out_angles[0]=out_angles[1]=out_angles[2]=0;
}
int AW_TorchEquipped(void);

#include "held_slice.c"

/* the light he carries: put away as aw_torch.c's light_lit asks it */
static int carries_light;
int AW_TorchEquipped(void){return carries_light && !left_put_away();}

static FILE *out;
static void show(const char *what,int light){
    entity_t *e;int n=0;
    carries_light=light;body_torch=AW_TorchEquipped();held_cursor=0;held_visible=0;
    fprintf(out,"%s:",what);
    while((e=view_held(&body))!=NULL){fprintf(out," %s",e->model->name);n++;assert(n<=2);}
    fprintf(out,n?" away %d\n":" nothing away %d\n",left_put_away());
}

int main(int argc,char **argv){
    static aw_inventory_item_t own_sword,own_claymore,own_shield,his_sword,his_claymore,his_shield;
    assert(argc==2);out=fopen(argv[1],"w");assert(out);
    own_sword.category=own_claymore.category=his_sword.category=his_claymore.category=AW_INV_WEAPON;
    own_shield.category=his_shield.category=AW_INV_ARMOUR;
    own_sword.weapon=his_sword.weapon=2;own_claymore.weapon=his_claymore.weapon=3;
    assert(!AW_TWO_HANDED(2) && AW_TWO_HANDED(3));
    strcpy(own_sword.model,"own-sword");strcpy(own_claymore.model,"own-claymore");strcpy(own_shield.model,"own-shield");
    strcpy(his_sword.model,"practice-sword");strcpy(his_claymore.model,"practice-claymore");strcpy(his_shield.model,"practice-shield");
    you.v.health=50;goal._float=1;body.model=body_model=Mod_ForName("body",false);held_model=Mod_ForName("torch",false);
    body_emitter.count=1;

    worn[0]=&own_sword;worn[1]=&own_shield;
    show("own sword and shield",0);
    show("own sword, shield and light",1);
    worn[0]=&own_claymore;worn[1]=NULL;
    show("own claymore and light",1);
    /* a one-handed practice weapon over his own two-handed one */
    loadout_on=1;loadout[0]=&his_sword;loadout[1]=&his_shield;
    show("practice sword over own claymore",0);
    show("practice sword over own claymore, light",1);
    loadout[1]=NULL;
    show("practice sword without a shield, light",1);
    /* a two-handed practice weapon over his own one-handed one with a shield */
    worn[0]=&own_sword;worn[1]=&own_shield;loadout[0]=&his_claymore;loadout[1]=NULL;
    show("practice claymore over own sword",0);
    show("practice claymore over own sword, light",1);
    /* nothing worn at all, the practice weapon alone */
    worn[0]=worn[1]=NULL;loadout[0]=&his_sword;loadout[1]=&his_shield;
    show("practice sword over nothing",0);
    /* magic readied: neither the weapon nor the light */
    aw_magic_readied=1;
    show("practice sword, magic ready, light",1);
    aw_magic_readied=0;goal._float=0;
    show("practice sword put up, light",1);
    assert(!fclose(out));
    return 0;
}
