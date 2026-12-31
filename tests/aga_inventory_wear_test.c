/* SPDX-License-Identifier: GPL-3.0-only
 * DBG-INVENTORY-WEAR-GIVES-FIRST-78: the test command that gives one of an item and puts it on, over the catalogue the
 * real builder stage wrote and with the real reader and rules of aw_inventory.c. wear_slice.c is the command's own block,
 * cut out as the engine has it (tests/test_ammo_slot_native.py). argv[1]: the id1 folder. */
#include "quakedef.h"
#include "aw_inventory.h"
#include "aw_ledger.h"
#include "aw_combat.h"
#include "aw_debuguse.h"
#include <assert.h>
server_t sv;server_static_t svs;client_state_t cl;client_static_t cls;
cmd_source_t cmd_source;
char *pr_strings;
static const char *folder;static char said[256];static int ready=1;static const char *words[3];
int Chim_Active(void){return 0;}
int AW_SceneryCount(void){return 0;}
int AW_StoryRestricted(void){return 0;}
void Con_Printf(char *format,...){va_list a;va_start(a,format);vsnprintf(said,sizeof(said),format,a);va_end(a);}
int COM_FOpenFile(char *name,FILE **file){
    char path[512];long size;
    *file=NULL;
    if(strcmp(name,"inventory/items.awi"))return -1;
    snprintf(path,sizeof(path),"%s/%s",folder,name);
    if(!(*file=fopen(path,"rb")))return -1;
    fseek(*file,0,SEEK_END);size=ftell(*file);rewind(*file);
    return (int)size;
}
void CDAudio_Update(void){}
void S_ExtraUpdate(void){}
edict_t *EDICT_NUM(int i){(void)i;assert(0);return NULL;}
edict_t *ED_Alloc(void){assert(0);return NULL;}
void ED_Free(edict_t *e){(void)e;assert(0);}
char *ED_NewString(char *name){(void)name;assert(0);return NULL;}
void SV_LinkEdict(edict_t *e,qboolean triggers){(void)e;(void)triggers;}
model_t *Mod_ForName(char *name,qboolean crash){(void)name;(void)crash;assert(0);return NULL;}
void *Cache_Check(cache_user_t *cache){(void)cache;assert(0);return NULL;}
void AW_UIPickupNotice(const char *name,double duration){(void)name;(void)duration;}
static float sheet[2]={1,1};   /* the fight's own wear of the weapon and the shield in the hands, not stored yet */
void AW_CombatEquipmentStore(void){   /* as aw_inventory.c inv_store hands it over: to the copy worn in each hand */
    AW_InventorySlotSetCondition(&aw_state,AW_SLOT_RIGHT,sheet[0]);AW_InventorySlotSetCondition(&aw_state,AW_SLOT_LEFT,sheet[1]);
}
void AW_CombatEquipmentChanged(void){}
trace_t SV_Move(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,int type,edict_t *pass){
    trace_t tr;(void)start;(void)mins;(void)maxs;(void)type;(void)pass;
    memset(&tr,0,sizeof(tr));tr.fraction=1;VectorCopy(end,tr.endpos);return tr;
}
int SV_PointContents(vec3_t p){(void)p;return CONTENTS_EMPTY;}
int AW_ViewEquipmentReady(void){return ready;}
int (*aw_combat_player_round)(unsigned char chop[2],int *enchanted,int *count);
int (*aw_combat_player_spend_round)(void);
int (*aw_combat_player_round_id)(char *id,int capacity);
int (*aw_combat_player_round_normal)(void);
aw_combat_settings_t aw_combat_settings;
void (*aw_combat_equipment)(aw_fighter_t *sheet);
void (*aw_combat_equipment_store)(const aw_fighter_t *sheet);
int (*aw_combat_player_ranged)(void);
int (*aw_combat_player_weapon_normal)(void);
int Cmd_Argc(void){return 3;}
char *Cmd_Argv(int i){assert(i>=0 && i<3);return (char *)words[i];}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
double Sys_FloatTime(void){return 1;}

static void wear_command(void){
    aw_inventory_item_t item;
#include "wear_slice.c"
    assert(!"the block did not take its own command");
}
static int carried(const char *id){return (int)AW_StateGet(&aw_state,AW_ITEM,id);}
static const char *slot(int s){return aw_state.inventory.equipped[s];}
static void wear(const char *id){
    said[0]=0;words[0]="aw_inventory";words[1]="wear";words[2]=id;
    wear_command();
}
static int row(const char *id){return AW_ItemIndex(&aw_state,id);}
/* refused, and all of what a save keeps of the item, the slots and the separate copies is as it was */
static void refused(const char *id,const char *why){
    aw_inventory_state_t slots=aw_state.inventory;int insts=aw_state.items.inst_count,i=row(id);aw_item_row_t was;char line[128];
    aw_item_inst_t copies[4];assert(insts<=4);memset(copies,0,sizeof(copies));
    if(insts)memcpy(copies,aw_state.items.inst,sizeof(copies[0])*(size_t)insts);
    memset(&was,0,sizeof(was));if(i>=0)was=*AW_ITEM_ROW(&aw_state,i);
    wear(id);
    snprintf(line,sizeof(line),"Diagnostic inventory wear refused: %s%s\n",strcmp(why,"not a catalogue item.")?id:"",why);
    assert(!strcmp(said,line));
    assert(!memcmp(&slots,&aw_state.inventory,sizeof(slots)) && aw_state.items.inst_count==insts);
    assert(!insts || !memcmp(copies,aw_state.items.inst,sizeof(copies[0])*(size_t)insts));
    if(i>=0)assert(!memcmp(&was,AW_ITEM_ROW(&aw_state,i),sizeof(was)));else assert(!carried(id));
}
int main(int argc,char **argv){
    assert(argc==2);folder=argv[1];aw_ledger_on=0;
    cmd_source=src_command;sv.active=true;svs.maxclients=1;
    /* nothing is carried: the weapon, the shield and the arrows are given and put on */
    wear("steel longsword");
    assert(!strncmp(said,"DIAGNOSTIC inventory wear: steel longsword at",45));
    assert(carried("steel longsword")==1 && !strcmp(slot(AW_SLOT_RIGHT),"steel longsword"));
    wear("steel_shield");
    assert(!strncmp(said,"DIAGNOSTIC inventory wear: steel_shield at",42));
    assert(carried("steel_shield")==1 && !strcmp(slot(AW_SLOT_LEFT),"steel_shield"));
    wear("iron arrow");
    assert(carried("iron arrow")==1 && !strcmp(slot(AW_SLOT_AMMUNITION),"iron arrow"));
    /* THE ONE SWORD CARRIED IS WORN, used in a fight and enchanted, and the hands are not ready: asking for it once more is
     * refused, and the worn one does not become a copy of its own (the store before the refusal made it one) */
    AW_ItemMark(&aw_state,row("steel longsword"),AW_ITEM_CHARGE,5);
    sheet[0]=.5f;ready=0;
    refused("steel longsword"," cannot be put on now.");
    assert(carried("steel longsword")==1 && !aw_state.items.inst_count && !aw_state.inventory.equipped_serial[AW_SLOT_RIGHT]);
    refused("steel crossbow"," cannot be put on now.");
    ready=1;
    /* worn already and ready: one more is given and it stays on; the worn one keeps its wear, the new one is whole */
    wear("steel longsword");
    assert(carried("steel longsword")==2 && !strcmp(slot(AW_SLOT_RIGHT),"steel longsword"));
    assert(AW_InventorySlotCondition(&aw_state,AW_SLOT_RIGHT)==.5f && aw_state.items.inst_count==1);
    assert(!(AW_ITEM_FLAGS(AW_ITEM_ROW(&aw_state,row("steel longsword")))&AW_ITEM_CONDITION));   /* the new one is whole */
    /* a refusal writes nothing into the worn copy either: the fight's newer wear waits */
    sheet[0]=.4f;ready=0;refused("steel longsword"," cannot be put on now.");ready=1;
    /* another weapon: the wear of the one it takes the hand from is stored first */
    sheet[0]=.25f;
    wear("iron dagger");
    assert(!strcmp(slot(AW_SLOT_RIGHT),"iron dagger") && aw_state.items.inst_count==1);
    assert(AW_ItemInst(&aw_state,0)->condition==.25f);
    assert(AW_DebugUseWord()==1U<<AW_DEBUG_USE_ITEMS);
    /* a thing that is only carried, a name the catalogue does not have, and no room for one more */
    refused("vfx_bolt"," cannot be put on now.");
    refused("no such thing","not a catalogue item.");
    assert(AW_StateSet(&aw_state,AW_ITEM,"iron arrow",INT32_MAX));
    refused("iron arrow"," cannot be given.");
    puts("wear: given and put on, or refused with nothing kept");
    return 0;
}
