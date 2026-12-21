/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg inventory repair's rules (engine/aga/src/aw_repairall_rules.c, REPAIR-ALL-WORD-75) over a stand-in of the game:
 * the repair tools and damaged pieces carried, the inventory window's use of a tool (it opens the tool's repair list),
 * and the list worked by its keys (Home, Down, Enter, Esc), each Enter one try by the original's rule as the engine's
 * list does it (aw_security.c repair_chosen; OpenMW 0.53 mwmechanics/repair.cpp 20-113, mwgui/repair.cpp): a use spent
 * first, win or lose; the roll at or below the chance repairs max(1, 3 x quality x roll) points up to full and trains
 * Armorer (here 1/42 of a point a success, Armorer 20 of a minor skill: tests/aga_repairall_game_test.c gets the 42
 * from the levelling rules); a copy used up goes and the next copy of the same tool goes on; with none left the list
 * closes. Every case of the order (the weapon in hand, worn, carried; the lowest-quality tool, then the fewest uses
 * left), the tool's last use, a failure, Armorer's point and its 100, and every way the game could break the rule (no
 * try, two tries, no use spent, a failure that mends, a success above the chance, a success that gives no Armorer, a
 * wrong amount, a key that does not move, a list that does not open or lists nothing, a box over the list, the
 * inventory and the list disagreeing, a piece gone, a list left open after the last copy), each the word's FAILED.
 * tests/aga_repairall_game_test.c runs the same word over the engine's own repair list (aw_security.c). */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "aw_repairall.h"

#define CHANCE 37.5f

static aw_repairall_tool_t tools[4];static int tool_count;
static aw_repairall_piece_t pieces[6];static int piece_count;
static int list_open,list_tool,sel,rolls[64],roll_count,roll_at,last_roll=-1,opens;
static int steps,skill;   /* Armorer progress in 1/42 steps (no float sum) */
static unsigned long tried,won;
static const char *not_now_why;
/* the faults the game could have */
static int enter_ignored,use_not_spent,no_progress,amount_short,failure_mends,down_stuck,tool_refused,list_never_opens,
           success_above_chance,empty_list,two_tries,box_over,list_stays,list_lies,piece_gone;
static char out[16384];

static void reset(void){
    memset(tools,0,sizeof(tools));memset(pieces,0,sizeof(pieces));tool_count=piece_count=0;
    list_open=0;list_tool=-1;sel=0;roll_count=roll_at=0;last_roll=-1;opens=0;steps=0;skill=20;tried=won=0;
    not_now_why=NULL;
    enter_ignored=use_not_spent=no_progress=amount_short=failure_mends=down_stuck=tool_refused=list_never_opens=0;
    success_above_chance=empty_list=two_tries=box_over=list_stays=list_lies=piece_gone=0;
    out[0]=0;
}
static void add_tool(const char *id,const char *name,float quality,long copies,int left,int uses){
    aw_repairall_tool_t *t=&tools[tool_count++];
    snprintf(t->id,sizeof(t->id),"%s",id);snprintf(t->name,sizeof(t->name),"%s",name);
    t->quality=quality;t->copies=copies;t->left=left;t->uses=uses;
}
static void add_piece(const char *id,int slot,int where,int now,int max){
    aw_repairall_piece_t *p=&pieces[piece_count++];
    snprintf(p->id,sizeof(p->id),"%s",id);snprintf(p->name,sizeof(p->name),"%s",id);
    p->slot=slot;p->where=where;p->now=now;p->max=max;
}
/* the damaged pieces in the list's order (the item table's), the I-th */
static int damaged(int i){
    int k,n=0;
    for(k=0;k<piece_count;k++)if(pieces[k].now<pieces[k].max && n++==i)return k;
    return -1;
}
static int damaged_count(void){int n=0;while(damaged(n)>=0)n++;return n;}

static const char *g_not_now(void *c){(void)c;return not_now_why;}
static int g_tool(void *c,int i,aw_repairall_tool_t *t){
    int k,n=0;(void)c;
    for(k=0;k<tool_count;k++)if(tools[k].copies>0 && n++==i){*t=tools[k];return 1;}
    return 0;
}
static int g_piece(void *c,int i,aw_repairall_piece_t *p){
    int k=damaged(i);(void)c;
    if(k<0)return 0;
    *p=pieces[k];return 1;
}
static int g_open(void *c,const char *id){
    int k;(void)c;
    assert(!list_open);
    for(k=0;k<tool_count && strcmp(tools[k].id,id);k++);
    assert(k<tool_count && tools[k].copies>0 && tools[k].left>0);
    opens++;
    if(tool_refused){strcat(out,"inventory: repair: REFUSED: the window refused\n");return 1;}
    strcat(out,"inventory: repair: tool: used\n");
    if(!list_never_opens){list_open=1;list_tool=k;sel=0;}
    return 0;
}
static int g_list(void *c,char *id,int size){
    int n;(void)c;
    if(!list_open)return -1;
    snprintf(id,(size_t)size,"%s",tools[list_tool].id);
    n=empty_list?0:damaged_count();
    return n?n:1;   /* the row that says nothing is to repair */
}
static int g_row(void *c,int r,aw_repairall_piece_t *p){
    int k;(void)c;
    if(!list_open || empty_list || (k=damaged(r))<0)return 0;
    *p=pieces[k];return 1;
}
static int g_selected(void *c){(void)c;return list_open?sel:-1;}
static int amount_of(float quality,int roll){
    int y=(int)((float)(3.0f*quality)*(float)roll);
    return y>=1?y:1;
}
static void one_try(void){
    aw_repairall_tool_t *t=&tools[list_tool];int k=damaged(sel),r,ok;
    if(k<0)return;
    assert(roll_at<roll_count);
    r=rolls[roll_at++];tried++;last_roll=r;
    if(!use_not_spent)t->left--;                     /* the use first */
    ok=(float)r<=CHANCE || success_above_chance;
    if(ok){
        int now=pieces[k].now+amount_of(t->quality,r)-(amount_short?1:0);
        pieces[k].now=now>pieces[k].max?pieces[k].max:now;won++;
        if(!no_progress && skill<100 && ++steps==42){skill++;steps=0;}
    }else if(failure_mends)pieces[k].now++;
    if(t->left<=0 && !use_not_spent){                 /* used up: the next copy, or the list closes */
        t->copies--;
        if(t->copies>0)t->left=t->uses;
        else if(!list_stays){list_open=0;return;}
    }
    if(sel>=g_list(NULL,(char[40]){0},40))sel=0;
}
static void g_press(void *c,int key){
    (void)c;
    if(!list_open)return;
    switch(key){
    case AW_WINKEYS_KEY_HOME:sel=0;break;
    case AW_WINKEYS_KEY_DOWN:if(!down_stuck && sel<damaged_count()-1)sel++;break;
    case AW_WINKEYS_KEY_ENTER:
        if(enter_ignored)break;
        one_try();
        if(two_tries && list_open)one_try();
        break;
    case AW_WINKEYS_KEY_CLOSE:list_open=0;break;
    default:assert(0);
    }
}
static void g_counts(void *c,unsigned long *t,unsigned long *w){(void)c;*t=tried;*w=won;}
static int g_last(void *c,int *roll,float *chance){(void)c;if(last_roll<0)return 0;*roll=last_roll;*chance=CHANCE;return 1;}
static void g_armorer(void *c,int *s,float *p){(void)c;*s=skill;*p=(float)steps/42.0f;}
static int g_amount(void *c,float quality,int roll){(void)c;return amount_of(quality,roll);}
static const char *g_box(void *c){(void)c;return box_over?"message box":NULL;}
static int g_condition(void *c,const char *id,int slot,int max){
    int k;(void)c;(void)max;
    for(k=0;k<piece_count;k++)
        if(pieces[k].slot==slot && !strcmp(pieces[k].id,id))return piece_gone && tried?-1:pieces[k].now-(list_lies && tried?1:0);
    return -1;
}
static void g_say(void *c,const char *line){(void)c;assert(strlen(out)+strlen(line)<sizeof(out));strcat(out,line);fputs(line,stdout);}

static int run(void){
    aw_repairall_t r;int result;
    memset(&r,0,sizeof(r));
    r.not_now=g_not_now;r.tool=g_tool;r.piece=g_piece;r.open=g_open;r.list=g_list;r.row=g_row;r.selected=g_selected;
    r.press=g_press;r.counts=g_counts;r.last=g_last;r.armorer=g_armorer;r.amount=g_amount;r.say=g_say;
    r.box=g_box;r.condition=g_condition;
    printf("----\n");
    result=AW_RepairAll(&r);
    assert(!list_open);                               /* every list closed at the end, whatever the end */
    return result;
}
static void has(const char *text){if(!strstr(out,text)){printf("MISSING: %s\n",text);assert(0);}}
static void order(const char *a,const char *b){
    const char *x=strstr(out,a),*y=strstr(out,b);
    if(!x || !y || x>y){printf("ORDER: %s before %s\n",a,b);assert(0);}
}

int main(void){
    int i;
    /* 1. nothing damaged: done at once, no window opened */
    reset();add_tool("repair_journeyman_01","Journeyman's Armorer's Hammer",1.0f,1,10,20);
    assert(run()==AW_WINKEYS_DONE && !opens);
    has("inventory: repair: start: 0 damaged (0 in hand, 0 worn, 0 carried); tools repair_journeyman_01 1x10 q 1.00; Armorer 20+0.000");
    has("inventory: repair: done: all full: 0 repaired to full; 0 tries, 0 repaired, 0 failed; tools none used");
    /* 2. damaged and no tool: out of tools, nothing opened */
    reset();add_piece("iron war axe",16,AW_REPAIRALL_IN_HAND,60,100);
    assert(run()==AW_WINKEYS_DONE && !opens);
    has("start: 1 damaged (1 in hand, 0 worn, 0 carried); tools none;");
    has("done: out of tools: 1 still damaged (iron war axe in hand 60/100), no repair tool with a use left; 0 repaired to full; 0 tries");
    /* 3. the order: the weapon in hand, then worn, then carried, each in the list's order (the carried axe listed first);
     *    the lowest-quality tool first (the prongs' last use fails: the copy goes and its list closes), then the hammer */
    reset();add_piece("iron war axe",-1,AW_REPAIRALL_CARRIED,50,100);add_piece("iron war axe",16,AW_REPAIRALL_IN_HAND,72,100);
    add_piece("nordic shield",17,AW_REPAIRALL_WORN,99,100);
    add_tool("repair_journeyman_01","Journeyman's Armorer's Hammer",1.0f,1,20,20);add_tool("repair_prongs","Repair Prongs",.5f,1,1,25);
    rolls[0]=38;rolls[1]=37;rolls[2]=0;rolls[3]=17;roll_count=4;
    assert(run()==AW_WINKEYS_DONE && opens==2);
    has("try 1: iron war axe in hand 72 -> 72/100, repair_prongs (quality 0.50) roll 38 at chance 37.50: failed; uses 1x1 -> 0x0 (a copy used up); Armorer 20+0.000 -> 20+0.000");
    has("try 2: iron war axe in hand 72 -> 100/100, repair_journeyman_01 (quality 1.00) roll 37 at chance 37.50: repaired (+28 of the rule's 111)");
    has("try 3: nordic shield worn 99 -> 100/100, repair_journeyman_01 (quality 1.00) roll 0 at chance 37.50: repaired (+1 of the rule's 1)");
    has("try 4: iron war axe carried 50 -> 100/100, repair_journeyman_01 (quality 1.00) roll 17 at chance 37.50: repaired (+50 of the rule's 51)");
    order("try 1:","try 2:");order("try 2:","try 3:");order("try 3:","try 4:");
    has("done: all full: 3 repaired to full; 4 tries, 3 repaired, 1 failed; tools repair_prongs 1x1 -> 0x0, repair_journeyman_01 1x20 -> 1x17");
    assert(tools[0].left==17 && tools[1].copies==0);
    /* 4. a copy's last use fails, the next copy of the same tool goes on in the same list (one opening) */
    reset();add_piece("iron war axe",16,AW_REPAIRALL_IN_HAND,60,100);add_tool("repair_journeyman_01","Journeyman's",1.0f,2,1,20);
    rolls[0]=99;rolls[1]=20;roll_count=2;
    assert(run()==AW_WINKEYS_DONE && opens==1);
    has("roll 99 at chance 37.50: failed; uses 2x1 -> 1x20 (a copy used up)");
    has("roll 20 at chance 37.50: repaired (+40 of the rule's 60); uses 1x20 -> 1x19");
    has("done: all full: 1 repaired to full; 2 tries, 1 repaired, 1 failed");
    /* 5. the only use fails: out of tools, nothing trained, the tool gone */
    reset();add_piece("iron war axe",16,AW_REPAIRALL_IN_HAND,50,100);add_tool("repair_prongs","Repair Prongs",.5f,1,1,25);
    rolls[0]=99;roll_count=1;
    assert(run()==AW_WINKEYS_DONE && steps==0 && tools[0].copies==0);
    has("done: out of tools: 1 still damaged (iron war axe in hand 50/100), no repair tool with a use left; 0 repaired to full; 1 tries, 0 repaired, 1 failed");
    /* 6. the only use succeeds for the prongs' 7 points (3 x 0.5 x 5 = 7.5, cut): still out of tools */
    reset();add_piece("iron war axe",16,AW_REPAIRALL_IN_HAND,50,100);add_tool("repair_prongs","Repair Prongs",.5f,1,1,25);
    rolls[0]=5;roll_count=1;
    assert(run()==AW_WINKEYS_DONE && pieces[0].now==57);
    has("repaired (+7 of the rule's 7)");has("done: out of tools: 1 still damaged (iron war axe in hand 57/100)");
    /* 7. Armorer's point: 41 of 42 steps, a success raises it to 21 with its progress reset */
    reset();add_piece("iron war axe",16,AW_REPAIRALL_IN_HAND,99,100);add_tool("repair_journeyman_01","J",1.0f,1,1,20);
    steps=41;rolls[0]=0;roll_count=1;
    assert(run()==AW_WINKEYS_DONE && skill==21 && steps==0);
    has("Armorer 20+0.976 -> 21+0.000");has("done: all full");
    /* 8. Armorer 100: a success gives no progress and that is no fault */
    reset();add_piece("iron war axe",16,AW_REPAIRALL_IN_HAND,99,100);add_tool("repair_journeyman_01","J",1.0f,1,1,20);
    skill=100;rolls[0]=15;roll_count=1;
    assert(run()==AW_WINKEYS_DONE);has("done: all full: 1 repaired to full");
    /* 9. eight failures, then a success at the last use */
    reset();add_piece("iron war axe",16,AW_REPAIRALL_IN_HAND,99,100);add_tool("repair_journeyman_01","J",1.0f,1,9,20);
    for(i=0;i<8;i++){rolls[i]=99;}rolls[8]=0;roll_count=9;
    assert(run()==AW_WINKEYS_DONE && opens==1);
    has("try 9: iron war axe in hand 99 -> 100/100");has("uses 1x1 -> 0x0 (a copy used up)");
    has("done: all full: 1 repaired to full; 9 tries, 1 repaired, 8 failed");
    /* 10. not now: refused before anything */
    reset();add_piece("iron war axe",16,AW_REPAIRALL_IN_HAND,50,100);add_tool("repair_journeyman_01","J",1.0f,1,1,20);
    not_now_why="another window is open (Barter)";
    assert(run()==AW_WINKEYS_REFUSED && !opens);has("inventory: repair: REFUSED: not now: another window is open (Barter)");
    /* 11-18. the game breaking the rule: each the word's FAILED, the list closed */
#define BROKEN(setup,text) do{reset();add_piece("iron war axe",16,AW_REPAIRALL_IN_HAND,50,100);add_piece("bonemold shield",-1,\
        AW_REPAIRALL_CARRIED,10,100);add_tool("repair_journeyman_01","J",1.0f,1,5,20);rolls[0]=10;rolls[1]=99;roll_count=2;setup;\
        assert(run()==AW_WINKEYS_FAILED);has("inventory: repair: FAILED: ");has(text);assert(!strstr(out,"done:"));}while(0)
    BROKEN(enter_ignored=1,"Enter on row 1 (iron war axe) made 0 tries, not one");
    BROKEN(two_tries=1,"made 2 tries, not one");
    BROKEN(use_not_spent=1,"the try did not spend one use of repair_journeyman_01: 1x5 -> 1x5");
    BROKEN(no_progress=1,"a success gave Armorer no progress: 20+0.000 -> 20+0.000");
    BROKEN(amount_short=1,"a success took iron war axe 50 -> 79/100, the rule's 80 (roll 10, quality 1.00)");
    BROKEN((rolls[0]=99,rolls[1]=10,failure_mends=1),"a failed try changed iron war axe 50 -> 51/100");
    BROKEN((success_above_chance=1,rolls[0]=99),"the try repaired with roll 99 at chance 37.50");
    BROKEN(list_never_opens=1,"no repair list of repair_journeyman_01 open after its use");
    BROKEN(empty_list=1,"the repair list of repair_journeyman_01 has no row to repair (1 rows) while pieces are damaged");
    BROKEN(box_over=1,"the message box is over the repair list (it takes the keys)");
    BROKEN((rolls[0]=99,list_lies=1),"the inventory holds iron war axe at 49/100, the repair list's row at 50");
    BROKEN(piece_gone=1,"iron war axe (in hand) is not carried any more after a try");
    BROKEN((tools[0].left=1,rolls[0]=99,list_stays=1),"the repair list of repair_journeyman_01 stayed open after its last copy was used up");
    /* the Down arrow that does not move: the carried shield is the second row once the axe is full */
    reset();add_piece("bonemold shield",-1,AW_REPAIRALL_CARRIED,10,100);add_piece("iron war axe",16,AW_REPAIRALL_IN_HAND,50,100);
    add_tool("repair_journeyman_01","J",1.0f,1,5,20);rolls[0]=10;roll_count=1;down_stuck=1;
    assert(run()==AW_WINKEYS_FAILED);has("the Down arrow took the repair list's selection from row 1 to row 1, not 2");
    /* the inventory window's refusal of the tool is the word's REFUSED */
    reset();add_piece("iron war axe",16,AW_REPAIRALL_IN_HAND,50,100);add_tool("repair_journeyman_01","J",1.0f,1,5,20);
    tool_refused=1;assert(run()==AW_WINKEYS_REFUSED);
    has("inventory: repair: REFUSED: the inventory window's use of repair_journeyman_01 opened no repair list");
    /* 19. the tools' order: lowest quality first, then fewest uses left (a started copy finished first) */
    reset();add_piece("iron war axe",16,AW_REPAIRALL_IN_HAND,0,400);
    add_tool("repair_master_01","Master's",1.3f,1,10,10);add_tool("repair_journeyman_01","J",1.0f,1,20,20);
    add_tool("repair_journeyman_02","J2",1.0f,1,3,20);
    for(i=0;i<33;i++){rolls[i]=99;}roll_count=33;
    assert(run()==AW_WINKEYS_DONE && opens==3);
    order("repair_journeyman_02 (quality 1.00) roll 99","repair_journeyman_01 (quality 1.00) roll 99");
    order("repair_journeyman_01 (quality 1.00) roll 99","repair_master_01 (quality 1.30) roll 99");
    has("done: out of tools: 1 still damaged (iron war axe in hand 0/400), no repair tool with a use left; 0 repaired to full; 33 tries, 0 repaired, 33 failed");
    has("tools repair_journeyman_02 1x3 -> 0x0, repair_journeyman_01 1x20 -> 0x0, repair_master_01 1x10 -> 0x0");
    /* 20. 42 successes of 1/42 raise 20 to 21 (the stand-in's step; tests/aga_repairall_game_test.c gets the 42 from the
     *     levelling rules) */
    reset();add_piece("iron war axe",16,AW_REPAIRALL_IN_HAND,0,42);add_tool("repair_prongs","Repair Prongs",.5f,2,25,25);
    for(i=0;i<42;i++){rolls[i]=1;}roll_count=42;
    assert(run()==AW_WINKEYS_DONE && skill==21 && pieces[0].now==42);
    has("done: all full: 1 repaired to full; 42 tries, 42 repaired, 0 failed");
    has("Armorer 20+0.000 -> 21+0.");
    printf("repair-all rules: all cases passed\n");
    return 0;
}
