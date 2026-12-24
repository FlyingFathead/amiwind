/* SPDX-License-Identifier: GPL-3.0-only
 * CONSOLE-EQUIP-SKIPS-ONPCEQUIP-66: the console's Equip on the player (player->equip ITEM, aw_mwhost.c console_command)
 * runs the item's script around the equipping as the inventory window's E does. OpenMW 0.51
 * mwscript/containerextensions.cpp OpEquip: the player's Equip is WindowManager::useItem with force set;
 * mwgui/inventorywindow.cpp useItem: PCSkipEquip 1 takes it (OnPCEquip 1, nothing worn), else OnPCEquip 0, the item worn
 * with its up sound, OnPCEquip 1. Through the real interpreter (aw_mwvm.c) on a file the builder's own compiler and writer
 * made (tests/test_console_equip_script.py), the real inventory rules (aw_inventory.c, aw_state.c) and the script host's
 * own code cut out of aw_mwhost.c into equip_slice.c: the console line's Equip case, the item scripts' equip phases
 * (equip_row, equip_script and the carried items) and the carried items' tick that runs them each frame. Stand-ins: the
 * item catalogue reader (AW_InventoryRead: three armour rows, two with a script), the inventory window's sound player
 * (ui_sound: the id kept), the fight sheet's store and change (counted).
 *
 * Usage: aga_console_equip_test OUT FILE.awm WORN_GLOBAL ASKED_GLOBAL */
#include <assert.h>
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_format.h"
#include "aw_mwvm.h"
#include "aw_mwconsole.h"
#include "aw_inventory.h"
#include "aw_ledger.h"
#include "aw_state.h"
#include "aw_tryalloc.h"

static unsigned char buf[1 << 20];
static long nbuf;
static FILE *report;
/* aw_mwhost.c's resident copy of the compiled file (equip_row reads its EQUP rows there): the whole file here */
static unsigned char *resident;static unsigned long resident_bytes;
/* aw_mwhost.c's counts of the carried runs started (by a gain, by a load), which carried_single compares */
static unsigned long carried_started,pcadd_carried;
static uint32_t be32(const unsigned char *p){return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];}
/* aw_mwhost.c's string reader (the compiled file's STRS), here from the loaded buffer */
static int read_string(int index,char *s,int capacity){
    uint32_t off,count,bytes;const unsigned char *t;int n=0;
    s[0]=0;
    if(index<0 || !AW_MwvmSection("STRS",&off,&count,&bytes) || (uint32_t)index>=count)return 0;
    t=buf+off+4*count+be32(buf+off+4*(uint32_t)index);
    while(t[n] && n<capacity-1){s[n]=(char)t[n];n++;}
    s[n]=0;return n;
}
/* the item catalogue (id1/inventory/items.awi) for these three rows: armour pieces, the first two with their scripts */
static const struct {const char *id,*script;unsigned slot;} catalogue[]={
    {"wraith_test","WraithTest",AW_SLOT_RGAUNTLET},{"sealed_test","SealedTest",AW_SLOT_HELMET},
    {"plain_test","",AW_SLOT_BOOTS}};
int AW_InventoryRead(const char *id,aw_inventory_item_t *it){
    unsigned i;
    for(i=0;i<sizeof(catalogue)/sizeof(catalogue[0]);i++){
        if(strcmp(catalogue[i].id,id))continue;
        memset(it,0,sizeof(*it));strcpy(it->id,catalogue[i].id);strcpy(it->script,catalogue[i].script);
        it->category=AW_INV_ARMOUR;it->slots=1U<<catalogue[i].slot;it->shield_class=2;it->health=100;
        it->flags=AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED;strcpy(it->model,"progs/items/m.mdl");
        return 1;
    }
    return 0;
}
static char sound_played[64];static int sounds;
static int ui_sound(const char *id){snprintf(sound_played,sizeof(sound_played),"%s",id);sounds++;return 1;}
static int sheet_stores,sheet_changes;
void AW_CombatEquipmentStore(void){sheet_stores++;}
void AW_CombatEquipmentChanged(void){sheet_changes++;}
#include "equip_slice.c"

/* the console line "player->equip ID" (WHO the player) or "ref->equip ID" (WHO the line's target) */
static void equip(int who,const char *id,char *answer,int capacity){
    static aw_mwcon_line_t l;
    memset(&l,0,sizeof(l));strcpy(l.name,"equip");snprintf(l.arg[0],sizeof(l.arg[0]),"%s",id);l.args=1;
    answer[0]=0;
    console_equip_case(who,&l,answer,capacity);
    if(answer[0] && answer[strlen(answer)-1]=='\n')answer[strlen(answer)-1]=0;   /* one report line */
}
/* the frames after the line: the carried items' scripts attached at the player (carried_tick), then run */
static void frames(int n){
    float player[3]={0,0,0};
    while(n-->0){carried_tick(player);AW_MwvmTick(0.25f,player);}
}
static int worn(const char *id){return AW_InventoryEquipped(&aw_state,id);}
int main(int argc,char **argv){
    FILE *f;int worn_global,asked_global,found;char answer[160];static aw_mwvm_host_t host;equip_row_t r;
    aw_inventory_item_t it;
    if(argc<5){printf("usage: OUT FILE WORN_GLOBAL ASKED_GLOBAL\n");return 2;}
    if(!(report=fopen(argv[1],"w")))return 2;
    if(!(f=fopen(argv[2],"rb")))return 2;
    nbuf=(long)fread(buf,1,sizeof(buf),f);fclose(f);
    worn_global=atoi(argv[3]);asked_global=atoi(argv[4]);
    assert(AW_MwvmLoad(buf,(unsigned long)nbuf,&host));
    resident=buf;resident_bytes=(unsigned long)nbuf;
    AW_StateReset();
    assert(AW_ItemAdd(&aw_state,"wraith_test",1) && AW_ItemAdd(&aw_state,"sealed_test",1) &&
           AW_ItemAdd(&aw_state,"plain_test",1));
    AW_MwvmBeginMap();
    /* the EQUP rows the compiler wrote: both scripted pieces, OnPCEquip's slot, PCSkipEquip's (-1 none) */
    found=equip_row("wraith_test",&r);
    fprintf(report,"row wraith %d %d\n",found?r.on:-9,found?r.skip:-9);
    found=equip_row("sealed_test",&r);
    fprintf(report,"row sealed %d %d\n",found?r.on:-9,found?r.skip:-9);
    frames(2);
    fprintf(report,"before %d %d\n",(int)AW_MwvmGlobalInt(worn_global),worn("wraith_test"));
    /* 1 Wraithguard's stand-in: worn by the line, its script told (OnPCEquip 1): the global goes to 1 */
    equip(AW_MWVM_PLAYER,"wraith_test",answer,sizeof(answer));
    fprintf(report,"answer-wraith [%s]\n",answer);
    frames(3);
    assert(AW_InventoryRead("wraith_test",&it));
    fprintf(report,"wraith %d %d sound %s %d expected %s sheet %d %d\n",(int)AW_MwvmGlobalInt(worn_global),
            worn("wraith_test"),sounds?sound_played:"none",sounds,AW_InventoryItemSound(&it,1),sheet_stores,sheet_changes);
    /* 2 the same line again while it is worn: still worn, its script told again (as useItem), the global stays 1 */
    equip(AW_MWVM_PLAYER,"wraith_test",answer,sizeof(answer));
    frames(2);
    fprintf(report,"again %d %d\n",(int)AW_MwvmGlobalInt(worn_global),worn("wraith_test"));
    /* 3 a script that takes the equipping (its PCSkipEquip 1, as its own script set it): nothing worn, OnPCEquip 1,
     * the script reacts (the second global); no sound */
    assert(equip_row("sealed_test",&r) && r.skip>=0);
    assert(AW_MwvmLocalSet(carried_key("sealed_test"),r.script,r.skip,1));
    sounds=0;
    equip(AW_MWVM_PLAYER,"sealed_test",answer,sizeof(answer));
    fprintf(report,"answer-sealed [%s]\n",answer);
    frames(3);
    fprintf(report,"sealed %d %d sounds %d\n",(int)AW_MwvmGlobalInt(asked_global),worn("sealed_test"),sounds);
    /* 4 an item without a script: worn, nothing else */
    equip(AW_MWVM_PLAYER,"plain_test",answer,sizeof(answer));
    fprintf(report,"plain [%s] %d\n",answer,worn("plain_test"));
    /* 5 not carried, no such item, not the player: refused, nothing worn */
    assert(AW_ItemAdd(&aw_state,"plain_test",-1));
    equip(AW_MWVM_PLAYER,"plain_test",answer,sizeof(answer));
    fprintf(report,"uncarried [%s] %d\n",answer,worn("plain_test"));
    equip(AW_MWVM_PLAYER,"no_such_item",answer,sizeof(answer));
    fprintf(report,"unknown [%s]\n",answer);
    equip(AW_MWVM_SELF,"wraith_test",answer,sizeof(answer));
    fprintf(report,"other [%s]\n",answer);
    fprintf(report,"done\n");
    fclose(report);
    return 0;
}
