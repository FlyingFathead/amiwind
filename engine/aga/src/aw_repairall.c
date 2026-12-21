/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg inventory repair (aw_repairall.h, REPAIR-ALL-WORD-75): the engine's side. The rules (aw_repairall_rules.c) get the
 * game through what the player sees and the keys the player presses, nothing else: the repair tools and the damaged
 * pieces carried (the inventory's item table, AW_MwscriptRepairables: the repair list's own rows), each tool used from
 * the inventory window with its own keys (aw_winkeys.c AW_WinKeysRun, AW_WINKEYS_REPAIR), the repair list it opens
 * (aw_security.c AW_SecurityRepairList*, aw_listbox.c AW_ListBoxActiveSelected) worked with Home, the Down arrow, Enter
 * and Esc through Key_Event, as the keyboard gives them; its tries and results read back (aw_security.c's counts, the
 * last roll and chance) with Armorer's value and progress (aw_character). Nothing here repairs, spends, trains or sets
 * anything: the list's own code (aw_security.c repair_chosen) does it all at the Enter.
 * COST: nothing a frame and nothing resident; the list of damaged pieces (64 rows of about 130 bytes) on the heap while
 * the word runs, freed at its end. */
#include <stdlib.h>
#include <string.h>
#include "quakedef.h"
#include "aw_repairall.h"
#include "aw_winkeys.h"
#include "aw_security.h"
#include "aw_inventory.h"
#include "aw_character.h"
#include "aw_listbox.h"
#include "aw_msgbox.h"
#include "aw_state.h"
#include "aw_dial.h"
#include "aw_tryalloc.h"

#define ROWS 64                      /* the repair list's rows (aw_security.c REPAIR_ROWS) */
#define SKILL_ARMORER 1

extern int con_asked_reply;          /* console.c: > 0 while a reply a script asked for prints */

static aw_dial_ware_t *wares;static int *maxima,*nows,piece_count;

static void say(void *ctx,const char *line){(void)ctx;con_asked_reply++;Con_Printf("%s",line);con_asked_reply--;}
static void key(int k){Key_Event(k,true);Key_Event(k,false);}
static char shut_why[96];
static const char *not_now(void *ctx){
    (void)ctx;
    if(!sv.active)return "start or load a game first";
    if(AW_WorldUIActive()){Q_snprintf(shut_why,sizeof(shut_why),"another window is open (%s)",AW_WorldUIName());return shut_why;}
    if(key_dest!=key_game)return key_dest==key_console?"the console has the keys":"the menu has the keys";
    return NULL;
}
static int is_repair_tool(const aw_inventory_item_t *it){return (it->flags&AW_INV_TOOL) && it->tool_kind==AW_TOOL_REPAIR;}
/* the I-th repair tool kind carried, in the item table's order */
static int tool(void *ctx,int i,aw_repairall_tool_t *out){
    int row,k=0,uses;aw_inventory_item_t it;long n;
    (void)ctx;
    for(row=0;row<AW_ItemCount(&aw_state);row++){
        if((n=AW_ITEM_ROW(&aw_state,row)->value)<=0 || !AW_InventoryRead(AW_ITEM_ID(&aw_state,row),&it) || !is_repair_tool(&it))
            continue;
        if(k++<i)continue;
        memset(out,0,sizeof(*out));
        Q_strcpy_bounded(out->id,it.id,sizeof(out->id));Q_strcpy_bounded(out->name,it.name,sizeof(out->name));
        uses=(int)(it.health+.5f);   /* a tool's uses are its condition (aw_security.c uses_of) */
        out->quality=it.tool_quality;out->copies=n;out->uses=uses;
        out->left=AW_SecurityUsesLeft(AW_InventoryCondition(it.id),uses);
        return 1;
    }
    return 0;
}
/* where a listed piece is: a worn copy of its own by its slot; the kind's plain copies are worn when one of them is worn
 * without an instance of its own (aw_mwhost.c AW_MwscriptRepairables lists that one with them), else carried */
static int where_of(const char *id,int slot){
    int s;
    if(slot<0)
        for(s=0;s<AW_INVENTORY_SLOTS;s++)
            if(!strcmp(aw_state.inventory.equipped[s],id) && AW_ItemInstFind(&aw_state,aw_state.inventory.equipped_serial[s])<0){
                slot=s;break;}
    return slot<0?AW_REPAIRALL_CARRIED:slot==AW_SLOT_RIGHT?AW_REPAIRALL_IN_HAND:AW_REPAIRALL_WORN;
}
/* the I-th damaged piece, the repair list's own read (I 0 reads them again) */
static int piece(void *ctx,int i,aw_repairall_piece_t *out){
    (void)ctx;
    if(!i)piece_count=AW_MwscriptRepairables(wares,maxima,nows,ROWS);
    if(i<0 || i>=piece_count)return 0;
    memset(out,0,sizeof(*out));
    Q_strcpy_bounded(out->id,wares[i].id,sizeof(out->id));
    Q_strcpy_bounded(out->name,wares[i].name[0]?wares[i].name:wares[i].id,sizeof(out->name));
    out->slot=wares[i].row;out->now=nows[i];out->max=maxima[i];out->where=where_of(wares[i].id,wares[i].row);
    return 1;
}
static int tool_open(void *ctx,const char *id){(void)ctx;return AW_WinKeysRun(AW_WINKEYS_REPAIR,id,1,NULL);}
static int list(void *ctx,char *id,int size){(void)ctx;return AW_ListBoxActive()?AW_SecurityRepairListRows(id,size):-1;}
static int row(void *ctx,int r,aw_repairall_piece_t *out){
    (void)ctx;memset(out,0,sizeof(*out));
    if(!AW_SecurityRepairListRow(r,out->id,sizeof(out->id),out->name,sizeof(out->name),&out->slot,&out->now,&out->max))return 0;
    out->where=where_of(out->id,out->slot);
    return 1;
}
static int selected(void *ctx){(void)ctx;return AW_ListBoxActiveSelected();}
static const char *box(void *ctx){(void)ctx;return AW_MsgBoxActive()?"message box":NULL;}
/* the piece's condition as the repair list reads it (aw_mwhost.c AW_MwscriptRepairables): a worn copy of its own by its
 * slot, the kind's plain copies by the kind; -1 when it is not carried any more */
static int condition(void *ctx,const char *id,int slot,int max){
    aw_inventory_item_t it;float share;
    (void)ctx;(void)max;
    if(!AW_InventoryRead(id,&it))return -1;
    if(slot>=0){
        if(slot>=AW_INVENTORY_SLOTS || strcmp(aw_state.inventory.equipped[slot],id) ||
           AW_ItemInstFind(&aw_state,aw_state.inventory.equipped_serial[slot])<0)return -1;
        share=AW_InventorySlotCondition(&aw_state,slot);
    }else{
        if(AW_StateGet(&aw_state,AW_ITEM,id)<=0)return -1;
        share=AW_InventoryCondition(id);
    }
    return AW_InventoryConditionPoints(share,it.health);
}
static void press(void *ctx,int which){
    (void)ctx;
    switch(which){
    case AW_WINKEYS_KEY_HOME:key(K_HOME);break;
    case AW_WINKEYS_KEY_DOWN:key(K_DOWNARROW);break;
    case AW_WINKEYS_KEY_ENTER:key(K_ENTER);break;
    case AW_WINKEYS_KEY_CLOSE:key(K_ESCAPE);break;
    }
}
static void counts(void *ctx,unsigned long *tries,unsigned long *won){(void)ctx;AW_SecurityRepairCounts(tries,won);}
static int last(void *ctx,int *roll,float *chance){(void)ctx;return AW_SecurityRepairLast(roll,chance);}
static void armorer(void *ctx,int *level,float *progress){   /* 'skill' is a global of the engine (-Wshadow) */
    (void)ctx;
    if(!aw_character.valid){*level=-1;*progress=0;return;}
    *level=aw_character.skills[SKILL_ARMORER];*progress=aw_character.progress[SKILL_ARMORER];
}
static int amount(void *ctx,float quality,int roll){(void)ctx;return AW_SecurityRepairPoints(quality,roll);}

int AW_RepairAllRun(void){
    aw_repairall_t r;int result;
    wares=(aw_dial_ware_t *)AW_TryCalloc(ROWS,sizeof(*wares));maxima=(int *)AW_TryCalloc(2*ROWS,sizeof(int));
    if(!wares || !maxima){
        free(wares);free(maxima);wares=NULL;maxima=NULL;
        say(NULL,"inventory: repair: FAILED: no memory for the list of damaged pieces\n");return AW_WINKEYS_FAILED;
    }
    nows=maxima+ROWS;piece_count=0;
    memset(&r,0,sizeof(r));
    r.not_now=not_now;r.tool=tool;r.piece=piece;r.open=tool_open;r.list=list;r.row=row;r.selected=selected;r.press=press;
    r.box=box;r.condition=condition;
    r.counts=counts;r.last=last;r.armorer=armorer;r.amount=amount;r.say=say;
    result=AW_RepairAll(&r);
    free(wares);free(maxima);wares=NULL;maxima=nows=NULL;piece_count=0;
    return result;
}
