/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg inventory repair (REPAIR-ALL-WORD-75) over the engine's own repair window: the word's rules (aw_repairall_rules.c)
 * and its engine side (aw_repairall.c) work the real repair list (aw_security.c, included here so the inventory's Use
 * reaches its hooks worldui_use and window_open as aw_worldui.c calls them; repair_open, repair_chosen, the tool's uses,
 * the roll, the mend, Armorer's use), the real list box rules (aw_listbox_rules.c), the real inventory window's key rules
 * (aw_winkeys_rules.c, AW_WINKEYS_REPAIR) and the real levelling rules (aw_levelup_rules.c). Stand-ins only for the
 * keyboard's routing to the open window, the item table, the player's sheet, sounds and the dice (each roll scripted).
 *
 * The player: Strength 60, Luck 40, Armorer 20 at full fatigue: chance (0.1 x 60 + 0.1 x 40 + 20) x 1.25 = 37.5
 * (repair.cpp 37-50), so a roll of 37 repairs and 38 fails. Armorer a minor skill of a class whose specialisation is
 * Combat, as Armorer's: the requirement (20 + 1) x fMinorSkillBonus 1 x fSpecialSkillBonus 0.8 = 16.8, the Armorer
 * record's use 0.4 a success: 42 successes from 20 to 21 (the last case counts them through the real rules).
 *
 * Thirteen scenarios after an outside review's draft of the same word (its repair_test.c), adapted to this word's lines
 * and to one rule of ours: a fight is no reason to refuse (the original's inventory opens in one, and OpenMW 0.53's repair
 * window and rule check for none), so the draft's fight case is the console holding the keys here. Two more: a message
 * box over the list, and a tool row found by its name only. */
#include <assert.h>
#include <stdarg.h>
int scripted_draw(void);
#define rand scripted_draw
#include "aw_security.c"
#undef rand
#include "aw_repairall.h"
#include "aw_winkeys.h"
#include "aw_levelup.h"

aw_state_t aw_state;
/* dbg transactionlog's hooks (aw_state.c; DBG-GOLD-TRANSACTION-LOG-75): off here, so a change names no cause */
void (*aw_tx_item)(const char *id,int32_t before,int32_t after,const char *cause,unsigned long caller);
void AW_TxCause(const char *fmt,...){(void)fmt;}
void AW_TxCauseEnd(void){}
aw_character_t aw_character;
keydest_t key_dest;
server_t sv;
int con_asked_reply;
static aw_levelup_rules_t rules;
static aw_class_t cls_barb;
static aw_item_row_t rows[AW_ITEM_BLOCK],*blocks[]={rows};
static aw_listbox_t box;
static aw_listbox_spec_t spec;
static int shown[64],active,cursor,inv,ignore,stuck,skipgain,msgbox,ui_opens;
static int rolls[256],len,pos;
static float worn;
static char names[]="shield\0axe\0repair_journeyman_01\0repair_prongs\0";
static char output[65536];
enum {SHIELD,AXE,HAMMER,PRONGS};
static const char *item(int i){return AW_ITEM_ID(&aw_state,i);}
static int which(const char *id){int i;for(i=0;i<4;i++)if(!strcmp(id,item(i)))return i;assert(0);return 0;}
/* the roll R as AW_Roll(100) gives it from one draw */
int scripted_draw(void){assert(pos<len);return (int)((rolls[pos++]+.5)*((double)RAND_MAX+1)/100);}
void Con_Printf(char *fmt,...){
    va_list ap;size_t i=strlen(output);va_start(ap,fmt);vsnprintf(output+i,sizeof(output)-i,fmt,ap);va_end(ap);
    fputs(output+i,stdout);
}
int COM_FOpenFile(char *s,FILE **f){(void)s;*f=NULL;return -1;}
int AW_MsgBoxActive(void){return msgbox;}
void AW_MsgBoxShow(const char *s,const char *const *a,int n){(void)s;(void)a;assert(!n);}   /* timed notices only */
void S_LocalSound(char *s){(void)s;}
float AW_CombatPlayerFatigue(float *m){*m=100;return 100;}
aw_actor_t *AW_MwscriptPlayerRecord(void){return NULL;}
float AW_ActorStat(const aw_actor_t *a,int st){(void)a;(void)st;assert(0);return 0;}
int AW_StatsSheet(aw_stats_sheet_t *s){
    memset(s,0,sizeof(*s));s->attributes[0]=60;s->attributes[7]=40;s->skills[1]=aw_character.skills[1];return 1;
}
int AW_LevelupUse(int s,int u,float a){
    assert(s==1 && u==0 && a==1);   /* Armorer, its one use (Armorer_Repair), scale 1 */
    return skipgain?0:AW_LevelupSkillUsed(&rules,&cls_barb,&aw_character,s,u,a);
}
int AW_ItemCount(const aw_state_t *s){(void)s;return 4;}
int AW_ItemInstFind(const aw_state_t *s,uint32_t serial){(void)s;return serial==1?0:-1;}
int32_t AW_StateGet(const aw_state_t *s,int k,const char *id){(void)s;assert(k==AW_ITEM);return rows[which(id)].value;}
int AW_ItemAdd(aw_state_t *s,const char *id,int32_t n){(void)s;assert(n==-1);rows[which(id)].value--;return 1;}
float AW_InventoryCondition(const char *id){return rows[which(id)].condition;}
int AW_InventorySetCondition(const char *id,float f){if(!stuck)rows[which(id)].condition=f;return 1;}
float AW_InventorySlotCondition(const aw_state_t *s,int slot){(void)s;assert(slot==AW_SLOT_RIGHT);return worn;}
int AW_InventoryConditionPoints(float f,float h){return (int)(f*h+.5f);}
int AW_InventoryRead(const char *id,aw_inventory_item_t *t){
    int i=which(id);memset(t,0,sizeof(*t));strcpy(t->id,id);strcpy(t->name,id);
    if(i>=HAMMER){t->flags=AW_INV_TOOL;t->tool_kind=AW_TOOL_REPAIR;t->health=i==HAMMER?20:25;t->tool_quality=i==HAMMER?1:.5f;}
    else{t->category=i==SHIELD?AW_INV_ARMOUR:AW_INV_WEAPON;t->health=100;}
    return 1;
}
/* the repair list's rows in the item table's order (aw_mwhost.c): the shield's and the axe's plain copies, then the axe
 * worn in the right hand as a copy of its own */
int AW_MwscriptRepairables(aw_dial_ware_t *v,int *maximum,int *durability,int limit){
    int i,k=0;
    for(i=0;i<3 && k<limit;i++){
        float share=i==2?worn:rows[i].condition;
        int cur=AW_InventoryConditionPoints(share,100);
        if(cur>=100)continue;
        memset(&v[k],0,sizeof(*v));strcpy(v[k].id,item(i==2?AXE:i));strcpy(v[k].name,v[k].id);
        v[k].row=i==2?AW_SLOT_RIGHT:-1;maximum[k]=100;durability[k]=cur;k++;
    }
    return k;
}
int AW_MwscriptMendCopy(const char *id,int row,float share){
    if(row<0)rows[which(id)].condition=share;else{assert(row==AW_SLOT_RIGHT);worn=share;}return 1;
}
/* the list box: its rules real, its routing a stand-in (the engine's aw_listbox.c) */
int AW_ListBoxActive(void){return active;}
int AW_ListBoxActiveSelected(void){return active?AW_ListBoxSelected(&box):-1;}
int AW_WorldUIActive(void){return active || inv;}
const char *AW_WorldUIName(void){return active?"List":inv?"Inventory":"none";}
int AW_ListBoxOpen(const aw_listbox_spec_t *s){
    assert(!active);active=1;key_dest=key_menu;spec=*s;
    AW_ListBoxReset(&box,s->count,s->label,s->ctx,shown,10);return 1;
}
void AW_ListBoxRows(int n){box.count=n;if(n)AW_ListBoxFilter(&box);}
void Key_Event(int k,qboolean down){
    int r;if(!down)return;
    assert(active);
    if(k==K_HOME || k==K_DOWNARROW){AW_ListBoxKey(&box,k==K_HOME?AW_LBKEY_HOME:AW_LBKEY_DOWN);return;}
    if(k==K_ENTER){
        if(ignore)return;
        r=AW_ListBoxSelected(&box);assert(r>=0);spec.chosen(spec.ctx,r);if(box.count)return;
    }else assert(k==K_ESCAPE);
    active=0;key_dest=key_game;spec.closed(spec.ctx);
}
/* the inventory window: its key rules real (aw_winkeys_rules.c); its rows the item table, its Use the engine's
 * (aw_worldui.c: aw_worldui_use, 2 = the window closes and aw_worldui_alchemy_open opens the tool's list) */
static int inv_n(void *p){(void)p;return inv?4:-1;}
static int inv_row(void *p,int i,char *id,int n,char *nm,int cap){(void)p;snprintf(id,n,"%s",item(i));snprintf(nm,cap,"%s",i==HAMMER?"Journeyman's Armorer's Hammer":item(i));return 1;}
static int sel(void *p){(void)p;return cursor;}
static int category(void *p){(void)p;return 0;}
static int kind(void *p){(void)p;return cursor>=HAMMER?AW_WINKEYS_KIND_USE:AW_WINKEYS_KIND_EQUIP;}
static const char *none(void *p){(void)p;return NULL;}
static long carried(void *p,const char *id){(void)p;return rows[which(id)].value;}
static int not_worn(void *p,const char *id){(void)p;(void)id;return 0;}
static const char *usekey(void *p){(void)p;return "E";}
static void press(void *p,int k){
    aw_inventory_item_t it;(void)p;
    if(k==AW_WINKEYS_KEY_HOME)cursor=0;
    else if(k==AW_WINKEYS_KEY_DOWN)cursor++;
    else if(k==AW_WINKEYS_KEY_USE){
        AW_InventoryRead(item(cursor),&it);
        if(worldui_use(&it)==2){inv=0;key_dest=key_game;window_open();}
    }else if(k==AW_WINKEYS_KEY_CLOSE){inv=0;key_dest=key_game;}   /* Esc shuts the window */
    else assert(0);
}
static void t_say(void *p,const char *s){(void)p;Con_Printf("%s",(char *)s);}
int AW_WinKeysRun(int what,const char *id,int count,void (*say_line)(void *,const char *)){
    aw_winkeys_inventory_t ui;(void)say_line;
    assert(!active && !inv && what==AW_WINKEYS_REPAIR && count==1);ui_opens++;inv=1;cursor=0;key_dest=key_menu;
    memset(&ui,0,sizeof(ui));
    ui.rows=inv_n;ui.row=inv_row;ui.selected=sel;ui.category=category;ui.kind=kind;ui.box=none;ui.carried=carried;
    ui.worn=not_worn;ui.use_key=usekey;ui.press=press;ui.say=t_say;
    return AW_WinKeysInventory(&ui,what,id,count);
}
static void reset(int h,int hu,int p,int pu){
    int i,offset=0;assert(!active && !inv);memset(&aw_character,0,sizeof(aw_character));
    aw_character.valid=1;aw_character.skills[1]=20;
    memset(&aw_state,0,sizeof(aw_state));
    aw_state.items.block=blocks;aw_state.items.names=names;aw_state.items.count=4;
    for(i=0;i<4;i++){rows[i].value=1;rows[i].condition=1;rows[i].name=offset;offset+=strlen(item(i))+1;}
    rows[AXE].value=2;strcpy(aw_state.inventory.equipped[AW_SLOT_RIGHT],item(AXE));
    aw_state.inventory.equipped_serial[AW_SLOT_RIGHT]=1;worn=1;
    rows[HAMMER].value=h;rows[HAMMER].condition=hu/20.f;rows[PRONGS].value=p;rows[PRONGS].condition=pu/25.f;
    sv.active=true;key_dest=key_game;ignore=stuck=skipgain=msgbox=ui_opens=len=pos=0;output[0]=0;
}
static int run(void){int r;printf("----\n");r=AW_RepairAllRun();assert(!active && !inv && pos==len);return r;}
static void has(const char *text){if(!strstr(output,text)){printf("MISSING: %s\n",text);assert(0);}}
static void check(int result,const char *expect){
    assert(run()==result);has(expect);
    if(result!=AW_WINKEYS_DONE)assert(!strstr(output,"inventory: repair: done:"));
}
int main(void){
    int i;
    setvbuf(stdout,NULL,_IONBF,0);   /* every line out before an assert stops the run */
    /* a Combat class with Armorer a minor skill (its first pair's minor place), the settings' values */
    cls_barb.skills[0]=1;rules.loaded=1;rules.use[1][0]=.4f;rules.special=.8f;rules.minor=1;rules.minor_mult=1;
    /* 1. nothing damaged: done at once, no window opened */
    reset(1,10,0,0);check(AW_WINKEYS_DONE,"done: all full: 0 repaired to full; 0 tries");assert(!ui_opens);
    /* 2. damaged and no tool */
    reset(0,0,0,0);worn=.6f;
    check(AW_WINKEYS_DONE,"done: out of tools: 1 still damaged (axe in hand 60/100), no repair tool with a use left");
    assert(!ui_opens);
    /* 3. the order: the axe in hand first, the prongs (lowest quality) first; their only use fails and their list closes;
     *    the hammer then mends the axe in hand, the carried shield and the carried axe */
    reset(1,20,1,1);worn=.72f;rows[SHIELD].condition=.99f;rows[AXE].condition=.50f;
    rolls[0]=38;rolls[1]=37;rolls[2]=0;rolls[3]=17;len=4;
    check(AW_WINKEYS_DONE,"done: all full: 3 repaired to full; 4 tries, 3 repaired, 1 failed; tools repair_prongs 1x1 -> 0x0, "
                          "repair_journeyman_01 1x20 -> 1x17");
    has("try 1: axe in hand 72 -> 72/100, repair_prongs (quality 0.50) roll 38 at chance 37.50: failed; uses 1x1 -> 0x0 (a copy used up)");
    has("try 2: axe in hand 72 -> 100/100, repair_journeyman_01 (quality 1.00) roll 37 at chance 37.50: repaired (+28 of the rule's 111)");
    has("try 3: shield carried 99 -> 100/100");has("try 4: axe carried 50 -> 100/100");
    assert(worn==1 && rows[AXE].condition==1 && rows[SHIELD].condition==1 && ui_opens==2 && rows[PRONGS].value==0);
    assert(AW_SecurityUsesLeft(rows[HAMMER].condition,20)==17);
    /* 4. two hammers: the first copy's last use fails, the second goes on in the same list */
    reset(2,1,0,0);worn=.6f;rolls[0]=99;rolls[1]=20;len=2;
    check(AW_WINKEYS_DONE,"done: all full: 1 repaired to full; 2 tries, 1 repaired, 1 failed");
    has("failed; uses 2x1 -> 1x20 (a copy used up)");has("repaired (+40 of the rule's 60); uses 1x20 -> 1x19");
    assert(ui_opens==1 && rows[HAMMER].value==1);
    /* 5. the prongs' one use fails: nothing trained, the prongs gone */
    reset(0,0,1,1);worn=.50f;rolls[0]=99;len=1;
    check(AW_WINKEYS_DONE,"done: out of tools: 1 still damaged (axe in hand 50/100), no repair tool with a use left; 0 repaired "
                          "to full; 1 tries, 0 repaired, 1 failed");
    assert(aw_character.progress[1]==0 && rows[PRONGS].value==0);
    /* 6. the prongs' one use succeeds: 3 x 0.5 x 5 = 7.5, cut to 7 */
    reset(0,0,1,1);worn=.50f;rolls[0]=5;len=1;
    check(AW_WINKEYS_DONE,"done: out of tools: 1 still damaged (axe in hand 57/100)");has("repaired (+7 of the rule's 7)");
    assert(worn==.57f);
    /* 7. Armorer's point: progress 0.99 and one success raise 20 to 21 and the class's level progress */
    reset(1,1,0,0);worn=.99f;rolls[0]=0;len=1;aw_character.progress[1]=.99f;
    check(AW_WINKEYS_DONE,"done: all full: 1 repaired to full");has("Armorer 20+0.990 -> 21+0.000");
    assert(aw_character.level_progress==1 && aw_character.skills[1]==21 && aw_character.progress[1]==0);
    /* 8. Armorer 100: a success trains nothing, and that is no fault */
    reset(1,1,0,0);worn=.99f;rolls[0]=15;len=1;aw_character.skills[1]=100;
    check(AW_WINKEYS_DONE,"done: all full: 1 repaired to full");assert(aw_character.skills[1]==100);
    /* 9. eight failures, then the last use repairs */
    reset(1,9,0,0);worn=.99f;for(i=0;i<8;i++){rolls[i]=99;}rolls[8]=0;len=9;
    check(AW_WINKEYS_DONE,"done: all full: 1 repaired to full; 9 tries, 1 repaired, 8 failed");assert(rows[HAMMER].value==0);
    /* 10. not now: the console has the keys; nothing opened (the draft refused a fight here: no refusal of ours) */
    reset(1,1,0,0);worn=.5f;key_dest=key_console;
    check(AW_WINKEYS_REFUSED,"inventory: repair: REFUSED: not now: the console has the keys");assert(!ui_opens);
    /* 11. Enter that makes no try */
    reset(1,1,0,0);worn=.5f;ignore=1;check(AW_WINKEYS_FAILED,"FAILED: Enter on row 1 (axe) made 0 tries, not one");
    /* 12. a try that spends no use of the tool */
    reset(1,5,0,0);worn=.5f;stuck=1;rolls[0]=99;len=1;
    check(AW_WINKEYS_FAILED,"FAILED: the try did not spend one use of repair_journeyman_01: 1x5 -> 1x5");
    /* 13. a success that gives Armorer nothing */
    reset(1,5,0,0);worn=.5f;skipgain=1;rolls[0]=10;len=1;
    check(AW_WINKEYS_FAILED,"FAILED: a success gave Armorer no progress: 20+0.000 -> 20+0.000");
    /* 14. a message box over the list: no key pressed into it */
    reset(1,5,0,0);worn=.5f;msgbox=1;
    check(AW_WINKEYS_FAILED,"FAILED: the message box is over the repair list (it takes the keys)");
    assert(rows[HAMMER].condition==.25f);
    /* 15. the tool's row by its record id only: a name is refused before its Use */
    reset(1,5,0,0);worn=.5f;inv=1;key_dest=key_menu;
    {aw_winkeys_inventory_t ui;memset(&ui,0,sizeof(ui));
     ui.rows=inv_n;ui.row=inv_row;ui.selected=sel;ui.category=category;ui.kind=kind;ui.box=none;ui.carried=carried;
     ui.worn=not_worn;ui.use_key=usekey;ui.press=press;ui.say=t_say;
     assert(AW_WinKeysInventory(&ui,AW_WINKEYS_REPAIR,"Journeyman's Armorer's Hammer",1)==AW_WINKEYS_REFUSED);
     has("REFUSED: not a repair tool's record id: Journeyman's Armorer's Hammer matched row 3 by its name");
     assert(!inv && !active && rows[HAMMER].condition==.25f);}
    /* 16. the levelling rules' count: 42 successes raise Armorer 20 to 21 */
    reset(0,0,0,0);for(i=0;aw_character.skills[1]==20 && i<100;i++)AW_LevelupUse(1,0,1);
    printf("Armorer 20 to 21 took %d successful repairs.\n",i);assert(i==42);
    printf("repair-all over the repair window: all cases passed\n");
    return 0;
}
