/* SPDX-License-Identifier: GPL-3.0-only
 * BARTER-SELL-PAGE-HIDES-WORN-KIND-75: the player's worn things on the Barter window's Sell side, over a catalogue the
 * real builder stage wrote (tools/prepare_inventory.py from a synthetic master; tests/test_barter_worn_native.py), read
 * and worn by the real rules (aw_inventory.c, aw_state.c), and the script host's list of the player's wares cut out of
 * aw_mwhost.c as it is (ware_of, AW_MwscriptPlayerWares). The original's rules: OpenMW 0.53
 * mwgui/inventoryitemmodel.cpp update (an equipped stack is its own row, Type_Equipped), tradeitemmodel.cpp 197-203
 * (only the MERCHANT's worn things are hidden), inventorywindow.cpp sellItem 430-432 and ensureSelectedItemUnequipped
 * 383-414 (the worn copy taken off as it is offered: InventoryStore::unequipItemQuantity, a stack only when all of it
 * goes), tradewindow.cpp getEffectiveValue 38-45 (each copy's value by its own condition). Before the fix the list left
 * a kind with one copy worn out whole, and the window's dbg word refused it as "equipped". argv[1]: the id1 folder;
 * argv[2]: the output file. */
#include "quakedef.h"
#include "aw_inventory.h"
#include "aw_ledger.h"
#include "aw_combat.h"
#include "aw_dial.h"
#include <assert.h>
server_t sv;server_static_t svs;client_state_t cl;client_static_t cls;
char *pr_strings;
static const char *folder;
int Chim_Active(void){return 0;}
int AW_SceneryCount(void){return 0;}
int AW_StoryRestricted(void){return 0;}
void Con_Printf(char *format,...){(void)format;}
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
void AW_CombatEquipmentStore(void){}
void AW_CombatEquipmentChanged(void){}
trace_t SV_Move(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,int type,edict_t *pass){
    trace_t tr;(void)start;(void)mins;(void)maxs;(void)type;(void)pass;
    memset(&tr,0,sizeof(tr));tr.fraction=1;VectorCopy(end,tr.endpos);return tr;
}
int SV_PointContents(vec3_t p){(void)p;return CONTENTS_EMPTY;}
int AW_ViewEquipmentReady(void){return 1;}
int (*aw_combat_player_round)(unsigned char chop[2],int *enchanted,int *count);
int (*aw_combat_player_spend_round)(void);
int (*aw_combat_player_round_id)(char *id,int capacity);
int (*aw_combat_player_round_normal)(void);   /* PLAYER-SHOT-ROUND-ORDINARY-NOT-READ-74 */
aw_combat_settings_t aw_combat_settings;
void (*aw_combat_equipment)(aw_fighter_t *sheet);
void (*aw_combat_equipment_store)(const aw_fighter_t *sheet);
int (*aw_combat_player_ranged)(void);
int (*aw_combat_player_weapon_normal)(void);
/* aw_inventory.c, declared where they are used (not in aw_inventory.h) */
int AW_InventoryWornCopies(const aw_state_t *s,const char *id,float *condition,int *stack);
int AW_InventoryTakeOffOne(aw_state_t *s,const char *id,uint32_t *serial);
int AW_InventoryRemoveCopy(aw_state_t *s,const char *id,uint32_t serial);
/* the script host's list, as aw_mwhost.c has it */
#include "worn_slice.c"

static FILE *out;
static aw_inventory_item_t row(const char *id){aw_inventory_item_t it;assert(AW_InventoryRead(id,&it));return it;}
static int carried(const char *id){return (int)AW_StateGet(&aw_state,AW_ITEM,id);}
static const char *slot(int s){return aw_state.inventory.equipped[s][0]?aw_state.inventory.equipped[s]:"-";}
/* the Sell side's list: each ware's id, count, worn mark and value */
static void wares(const char *what){
    static aw_dial_ware_t page[16];int n=AW_MwscriptPlayerWares(page,16),i;
    fprintf(out,"%s",what);
    for(i=0;i<n;i++)fprintf(out," %s:%d:%d:%d",page[i].id,page[i].count,page[i].worn,page[i].value);
    fprintf(out,"\n");
}
int main(int argc,char **argv){
    aw_inventory_item_t dagger,arrow,fork;uint32_t serial=99;float wear=-1;int stack=-1,n;
    assert(argc==3);folder=argv[1];aw_ledger_on=0;
    assert((out=fopen(argv[2],"w"))!=NULL);
    dagger=row("iron dagger");arrow=row("iron arrow");fork=row("iron fork");
    /* two daggers, one in the right hand worn to half; ten arrows in the ammunition slot (the stack); a fork carried */
    assert(AW_ItemAdd(&aw_state,"iron dagger",2) && AW_InventoryEquip(&aw_state,&dagger));
    assert(AW_InventorySlotSetCondition(&aw_state,AW_SLOT_RIGHT,0.5f));
    assert(AW_ItemAdd(&aw_state,"iron arrow",10) && AW_InventoryEquip(&aw_state,&arrow));
    assert(AW_ItemAdd(&aw_state,"iron fork",1));(void)fork;
    n=AW_InventoryWornCopies(&aw_state,"iron dagger",&wear,&stack);
    fprintf(out,"worn dagger %d wear %.2f stack %d",n,wear,stack);
    n=AW_InventoryWornCopies(&aw_state,"iron arrow",&wear,&stack);
    fprintf(out," arrow %d wear %.2f stack %d",n,wear,stack);
    n=AW_InventoryWornCopies(&aw_state,"iron fork",&wear,&stack);
    fprintf(out," fork %d wear %.2f stack %d",n,wear,stack);
    fprintf(out," none %d\n",AW_InventoryWornCopies(&aw_state,"glass dagger",NULL,NULL));
    wares("list");
    /* the worn dagger offered: taken off, its own copy (half worn) kept apart by its serial, then that copy sold */
    assert(AW_InventoryTakeOffOne(&aw_state,"iron dagger",&serial));
    fprintf(out,"off hand %s serial %d worn %d carried %d\n",slot(AW_SLOT_RIGHT),serial!=0,
            AW_InventoryEquipped(&aw_state,"iron dagger"),carried("iron dagger"));
    wares("list-off");
    assert(AW_InventoryRemoveCopy(&aw_state,"iron dagger",serial));
    fprintf(out,"sold carried %d instances %d condition %.2f\n",carried("iron dagger"),AW_ItemInstCount(&aw_state),
            AW_InventoryCondition("iron dagger"));
    /* the same without the serial: the plain copy goes, the worn one is left (why the sale carries it) */
    assert(AW_ItemAdd(&aw_state,"iron dagger",1) && AW_InventoryEquip(&aw_state,&dagger));
    assert(AW_InventorySlotSetCondition(&aw_state,AW_SLOT_RIGHT,0.25f));
    assert(AW_InventoryTakeOffOne(&aw_state,"iron dagger",&serial) && serial);
    assert(AW_InventoryRemoveCopy(&aw_state,"iron dagger",0));
    fprintf(out,"plain carried %d instances %d\n",carried("iron dagger"),AW_ItemInstCount(&aw_state));
    /* the arrows: their slot holds the stack, taken off whole, no instance of their own */
    assert(AW_InventoryTakeOffOne(&aw_state,"iron arrow",&serial));
    fprintf(out,"arrows slot %s serial %u carried %d again %d\n",slot(AW_SLOT_AMMUNITION),(unsigned)serial,
            carried("iron arrow"),AW_InventoryTakeOffOne(&aw_state,"iron arrow",&serial));
    wares("list-end");
    /* a copy not carried is no sale */
    fprintf(out,"none %d\n",AW_InventoryRemoveCopy(&aw_state,"glass dagger",0));
    fprintf(out,"done\n");
    fclose(out);
    return 0;
}
