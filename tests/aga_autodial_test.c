/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_autodial_rules.c with the screen report's rules (aw_screen_rules.c): dbg autodialogue's rules (DBG-AUTODIALOGUE-73).
 * A small conversation window stands in for aw_dialwin.c: it reports its targets as AW_DialScreen does (the ids, the
 * rectangles, lit under its pointer, on or not), moves its pointer by the run's moves and answers a press as its key()
 * does (a topic row or a link asks its topic, a Choice row its row, Goodbye closes). Checked: the words read and
 * refused; a guided step's frames in order (move, the lit check a frame later, press, release, the answer's check);
 * every failure kind, the first one ending the run with the expected id, what was lit or asked, the generation and
 * the pointer; a layout that moves while aimed at is read again, never clicked stale; a topic row the list does not
 * draw reached by the list's bar as a player scrolls it (below the rows drawn, above them, in neither: not in the
 * whole list; a list that keeps moving; a link step never scrolls); explore and its stop at a Choice; branch's listing;
 * the talk through dbg interact and its failures; the console over the window; stop, status and report; a service row
 * (DBG-TRAVEL-SERVICE-75: Travel chosen and the conversation closed, a Service Refusal, another service or none chosen,
 * a service the speaker does not offer, a service row scrolled to); a persuasion (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the
 * Persuasion entry, the action's row try after try with a fixed seed's rolls, the goal, the try limit, a greyed bribe, a
 * speaker who attacks, Back, two in a row, a wrong row or none, the window's own words); a row of the Training, Spells
 * or Repair page (AUTODIAL-NO-SERVICE-ROW-STEP-76: picked by its name, the window's own hover naming it before the
 * press, trained, bought or mended with the gold, skill and hours before and after, the page's Back, the page reached
 * from the topics, a row scrolled to, a refusal, a greyed row, a row not offered, no such page, a hover naming another
 * row or none, another row picked or none, a price not the row's; a training whose skill does not go one up, whose hours
 * are not the original's two, or whose clock was not running, each a WRONG OUTCOME; a spell bought whose price the
 * speaker's trading gold did not get, that the player knew before or does not know after, and a piece mended whose
 * price the speaker did not get, that was at its maximum before, is short of it or past it after, or is gone, each a
 * WRONG OUTCOME with the numbers and the id, and either one the window did not read not measured). Runs in
 * milliseconds. */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_autodial.h"
/* every check runs, the calls inside it included, whatever NDEBUG says */
#undef assert
#define assert(x) do{if(!(x)){printf("%s:%d: check failed: %s\n",__FILE__,__LINE__,#x);exit(1);}}while(0)

static aw_screen_t scr;
static const int box[4]={10,20,300,170};
typedef struct {const char *idk,*name,*label;int rect[4],on;long entry;} fake_t;
static struct {
    int open,input,px,py,interact,talk_frames,talk_opens,offset,no_hover,swap,choices_after,move_layout,dead_click;
    unsigned long mark,asked;int asked_choice;long asked_entry;char asked_topic[AW_AD_NAME];
    int base_n,list_n,list_rows,list_top,bar_spins;   /* a long topic list: its rows, those drawn, the first drawn */
    unsigned long served;int served_refused,refuse,service_top;long served_entry;char served_name[AW_AD_NAME];
    /* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a person's Persuasion page (persuader below) */
    int person,page,disposition,hostile_at,their_known;long gold,their;unsigned seed;unsigned long persuaded;
    aw_ad_persuasion_t last;const char *labels[AW_AD_PERSUADE_ROWS];
    /* AUTODIAL-NO-SERVICE-ROW-STEP-76: a Training, Spells or Repair page (trainer below) */
    int rowpage,rowfrom,rows_n,rows_top,rows_drawn,skill,hover_lie,refuse_row,overcharge;float hours;
    /* a window whose training goes wrong (lie 1): the skill RAISE and the hours RESTED in place of the original's 1 and
     * 2; no_clock: the game's clock not running before it (AW_LedgerGameHours 0, then started at 9:00 by the rest) */
    int lie,raise,no_clock;float rested;
    unsigned long picked;aw_ad_pick_t pick;const char *row_name[8];int row_price[8];char row_label[9][40];
    /* the spell's and the piece's verdict: the speaker's trading gold (pool; pool_short: a window that keeps that much
     * of the price from it); a spell the player knew before (known_already) or does not know after (spell_lost); a piece
     * at its maximum before (full_before), mended short of it by mend_short, or gone after (piece_gone); unread: no run
     * on, so the window read none of it (-1 and "", aw_dialwin.c pick_begin) */
    long pool;int pool_short,known_already,spell_lost,full_before,mend_short,piece_gone,unread;
    const char *row_thing[8];int row_cond[8],row_max[8],row_slot[8];
    int n;fake_t t[16];
    int acts[64],nacts;
} w;
static double now;
static char log_text[20000];

static void topic(const char *name,int row,long entry){
    fake_t *t=&w.t[w.n++];
    t->idk="topic";t->name=name;t->label=name;t->rect[0]=202;t->rect[1]=53+8*row;t->rect[2]=104;t->rect[3]=8;t->on=1;
    t->entry=entry;
}
static void link_at(const char *name,int x,int y,int width,long entry){
    fake_t *t=&w.t[w.n++];
    t->idk="link";t->name=name;t->label=name;t->rect[0]=x;t->rect[1]=y;t->rect[2]=width;t->rect[3]=8;t->on=1;t->entry=entry;
}
/* DBG-TRAVEL-SERVICE-75: a service row above the topics, as AW_DialScreen reports it (kind "service", no record) */
static void service(const char *name,int row){
    fake_t *t=&w.t[w.n++];
    t->idk="service";t->name=name;t->label=name;t->rect[0]=202;t->rect[1]=53+8*row;t->rect[2]=104;t->rect[3]=8;t->on=1;
    t->entry=-1;
}
static void choice(const char *number,const char *label,int y,long entry){
    fake_t *t=&w.t[w.n++];
    t->idk="choice";t->name=number;t->label=label;t->rect[0]=20;t->rect[1]=y;t->rect[2]=160;t->rect[3]=8;t->on=1;t->entry=entry;
}
/* Fargoth's window: three topic rows ("ring" at 202 101 104 8, as the first slice's receipt read it), a link in the
 * text and Goodbye */
static void fargoth(void){
    memset(&w,0,sizeof(w));
    w.open=w.input=1;w.px=160;w.py=100;w.mark=7;w.asked_entry=-1;
    topic("Background",0,20001);topic("little secret",5,20005);topic("ring",6,22579);
    link_at("ring",40,60,24,22579);
    {fake_t *t=&w.t[w.n++];t->idk="button";t->name="goodbye";t->label="Goodbye";t->rect[0]=202;t->rect[1]=179;
     t->rect[2]=104;t->rect[3]=8;t->on=1;t->entry=-1;}
}
/* AUTODIAL-TOPIC-BELOW-LIST-NOT-FOUND-74: Caius's window, a topic list of 12 rows of which 4 are drawn from list_top
 * (aw_dialwin.c AW_DialScreen: the rows from box.top), and its bar as the window reports it (bar:list at the list's
 * right edge, on while the list is longer than its rows); the rows stop short of the bar, as bar_at takes the click
 * first in the window */
static const char *long_names[12]={"Background","Blades Apprentice","Caius Cosades","Census and Excise","latest rumors",
                                   "little advice","Morag Tong","Nerevarine","orders","someplace private","specific place",
                                   "Vivec"};
static void relist(void){
    int i;fake_t *t;
    w.n=w.base_n;
    t=&w.t[w.n++];
    t->idk="bar";t->name="list";t->label="";t->rect[0]=302;t->rect[1]=53;t->rect[2]=5;t->rect[3]=8*w.list_rows;
    t->on=w.list_n>w.list_rows;t->entry=-1;
    for(i=0;i<w.list_rows && w.list_top+i<w.list_n;i++){
        if(w.service_top && w.list_top+i==0)service("Travel",i);   /* the list's first row a service */
        else topic(long_names[w.list_top+i],i,40000+w.list_top+i);
        w.t[w.n-1].rect[2]=96;
    }
}
/* DBG-TRAVEL-SERVICE-75: a shipmaster's window: Barter and Travel above a topic, then Goodbye; Travel closes the
 * conversation as its click does (aw_dialwin.c ask: travel_after, the menu opened once the window has gone) */
static void shipmaster(void){
    memset(&w,0,sizeof(w));
    w.open=w.input=1;w.px=160;w.py=100;w.mark=7;w.asked_entry=-1;w.served_entry=-1;
    service("Barter",0);service("Travel",1);topic("go fishing",3,50001);
    {fake_t *t=&w.t[w.n++];t->idk="button";t->name="goodbye";t->label="Goodbye";t->rect[0]=202;t->rect[1]=179;
     t->rect[2]=104;t->rect[3]=8;t->on=1;t->entry=-1;}
}
static void caius(int top){
    memset(&w,0,sizeof(w));
    w.open=w.input=1;w.px=160;w.py=100;w.mark=7;w.asked_entry=-1;
    {fake_t *t=&w.t[w.n++];t->idk="button";t->name="goodbye";t->label="Goodbye";t->rect[0]=202;t->rect[1]=179;
     t->rect[2]=104;t->rect[3]=8;t->on=1;t->entry=-1;}
    w.base_n=w.n;w.list_n=12;w.list_rows=4;w.list_top=top;
    relist();
}
/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a person's window with the list's Persuasion entry, and its Persuasion page as
 * aw_dialwin.c draws it (mode 1: the six actions, then Back; a bribe more than the player's gold greyed). A click on
 * an action persuades as persuade() does, with a roll from a fixed seed: the chance and the change per action are this
 * stand-in's own (the game's rule is AW_DialPersuade, tests/test_persuasion_62.py); a bribe taken moves the gold from
 * the player to the speaker; a taunt that brings the disposition to hostile_at or below makes the speaker attack and the
 * window close. */
static const char *const persuade_words[AW_AD_PERSUADE_ROWS]={"Admire","Intimidate","Taunt","Bribe 10 Gold",
                                                              "Bribe 100 Gold","Bribe 1000 Gold","Back","Persuasion"};
static const char *plabel(int i){return w.labels[i]?w.labels[i]:persuade_words[i];}
static long bribe_of(int k){return k==3?10:k==4?100:k==5?1000:0;}
static void persuasion_list(void){
    int i;fake_t *t;
    w.n=0;
    if(w.page)for(i=0;i<=AW_AD_PERSUADE_BACK;i++){
        t=&w.t[w.n++];
        t->idk="row";t->name=t->label=plabel(i);t->rect[0]=202;t->rect[1]=53+8*i;t->rect[2]=104;t->rect[3]=8;
        t->on=w.gold>=bribe_of(i);t->entry=-1;
    }else{service(plabel(AW_AD_PERSUADE_ENTRY),0);topic("Background",2,20001);topic("ring",3,22579);}
    t=&w.t[w.n++];t->idk="button";t->name="goodbye";t->label="Goodbye";t->rect[0]=202;t->rect[1]=179;
    t->rect[2]=104;t->rect[3]=8;t->on=1;t->entry=-1;
}
static void persuader(int disposition,long gold,long their){
    memset(&w,0,sizeof(w));
    w.open=w.input=1;w.px=160;w.py=100;w.mark=7;w.asked_entry=-1;w.served_entry=-1;
    w.person=1;w.disposition=disposition;w.gold=gold;w.their=their;w.their_known=1;w.seed=20261219u;
    persuasion_list();
}
static void fake_persuade(int k){
    static const int chance[AW_AD_PERSUADE_KINDS]={55,45,50,60,80,95},win[AW_AD_PERSUADE_KINDS]={5,4,-6,2,7,15},
                     lose[AW_AD_PERSUADE_KINDS]={-1,-2,1,0,0,0};
    aw_ad_persuasion_t *m=&w.last;int roll;
    w.seed=w.seed*1103515245u+12345u;roll=(int)((w.seed>>16)%100u);
    m->kind=k;m->before=w.disposition;m->gold_before=w.gold;m->their_before=w.their_known?w.their:-1;
    m->success=roll<chance[k];
    w.disposition+=m->success?win[k]:lose[k];
    if(w.disposition<0)w.disposition=0;
    if(w.disposition>100)w.disposition=100;
    if(m->success && bribe_of(k)){w.gold-=bribe_of(k);w.their+=bribe_of(k);}
    m->after=w.disposition;m->gold_after=w.gold;m->their_after=w.their_known?w.their:-1;
    m->hostile=k==2 && w.hostile_at>0 && w.disposition<=w.hostile_at;
    w.persuaded++;w.asked++;w.mark++;   /* its answer ("Admire Success") is asked as the window's answer_of does */
    if(m->hostile)w.open=0;else persuasion_list();
}
/* AUTODIAL-NO-SERVICE-ROW-STEP-76: a trainer's or a merchant's page as aw_dialwin.c draws it (mode 2 Training, 3
 * Spells, 6 Repair): its rows "NAME - PRICEgp" (kind "row"; a row whose price is more than the player's gold greyed),
 * then Back; a long page draws four rows from rows_top, with the list's bar. A click on a row picks it as train,
 * buy_spell and mend do (AW_DialPicked): the price paid, a trained skill one up and two hours passed and the
 * conversation ended, a spell bought or a piece mended gone from the page; Back to the topics. The topics page offers
 * Training (rowfrom: the page it opens). */
static void page_rows(void){
    int i,shown=0;fake_t *t;
    w.n=0;
    if(w.rowpage){
        if(w.rows_drawn && w.rows_top>w.rows_n+1-w.rows_drawn)w.rows_top=w.rows_n+1-w.rows_drawn;
        if(w.rows_top<0)w.rows_top=0;
        for(i=0;i<w.rows_n;i++)sprintf(w.row_label[i],"%s - %dgp",w.row_name[i],w.row_price[i]);
        if(w.rows_drawn && w.rows_n+1>w.rows_drawn){
            t=&w.t[w.n++];t->idk="bar";t->name="list";t->label="";t->rect[0]=302;t->rect[1]=53;t->rect[2]=5;
            t->rect[3]=8*w.rows_drawn;t->on=1;t->entry=-1;
        }
        for(i=w.rows_top;i<=w.rows_n && (!w.rows_drawn || shown<w.rows_drawn);i++,shown++){
            t=&w.t[w.n++];t->idk="row";t->entry=-1;
            if(i<w.rows_n){t->name=t->label=w.row_label[i];t->on=w.gold>=w.row_price[i];}
            else{t->name=t->label="Back";t->on=1;}
            t->rect[0]=202;t->rect[1]=53+8*shown;t->rect[2]=w.rows_drawn?96:104;t->rect[3]=8;
        }
    }else{service("Training",0);topic("Background",2,20001);}
    t=&w.t[w.n++];t->idk="button";t->name="goodbye";t->label="Goodbye";t->rect[0]=202;t->rect[1]=179;
    t->rect[2]=104;t->rect[3]=8;t->on=1;t->entry=-1;
}
static void trainer(int page,long gold,int long_list){
    static const char *const training[3]={"Axe","Blunt Weapon","Long Blade"},
                      *const spells[6]={"Bound Dagger","Fireball","Frostbite","Heal Companion","Hearth Heal","Shield"},
                      *const repairs[2]={"Iron War Axe","Chitin Cuirass"},
                      *const spell_ids[6]={"bound dagger","fireball","frostbite","heal companion","hearth heal","shield"},
                      *const repair_ids[2]={"iron war axe","chitin cuirass"};
    static const int training_gp[3]={300,450,200},spells_gp[6]={20,80,35,45,25,30},repairs_gp[2]={12,40},few[3]={1,3,5},
                     repairs_now[2]={450,120},repairs_max[2]={900,300},repairs_slot[2]={16,-1};
    int i;
    memset(&w,0,sizeof(w));
    w.open=w.input=1;w.px=160;w.py=100;w.mark=7;w.asked_entry=-1;w.served_entry=-1;
    w.rowpage=page;w.gold=gold;w.skill=30;w.hours=100.0f;w.pool=1000;
    for(i=0;i<3 && page==AW_AD_PAGE_TRAINING;i++){w.row_name[i]=training[i];w.row_price[i]=training_gp[i];w.rows_n++;}
    for(i=0;i<(long_list?6:3) && page==AW_AD_PAGE_SPELLS;i++){   /* three, or six of which four are drawn */
        int k=long_list?i:few[i];
        w.row_name[i]=spells[k];w.row_price[i]=spells_gp[k];w.row_thing[i]=spell_ids[k];w.rows_n++;
    }
    if(long_list)w.rows_drawn=4;
    for(i=0;i<2 && page==AW_AD_PAGE_REPAIR;i++){   /* the axe worn in the right hand's slot, the cuirass carried */
        w.row_name[i]=repairs[i];w.row_price[i]=repairs_gp[i];w.row_thing[i]=repair_ids[i];w.row_cond[i]=repairs_now[i];
        w.row_max[i]=repairs_max[i];w.row_slot[i]=repairs_slot[i];w.rows_n++;
    }
    page_rows();
}
static void fake_pick(int k){   /* aw_dialwin.c train, buy_spell, mend, and the page's Back (AW_DialPicked) */
    aw_ad_pick_t *p=&w.pick;int j,page=w.rowpage,thing=0;
    memset(p,0,sizeof(*p));w.picked++;
    p->page=page;p->skill_before=p->skill_after=-1;p->gold_before=w.gold;p->hours_before=w.hours;
    /* pick_begin: the verdict's fields not read (-1, ""), then read while a run is on */
    p->pool_before=p->pool_after=-1;p->known_before=p->known_after=p->slot=-1;
    p->condition_before=p->condition_after=p->condition_max=-1;
    if(!w.unread)p->pool_before=w.pool;
    if(k>=w.rows_n){strcpy(p->label,"Back");p->back=p->done=1;w.rowpage=0;}
    else{
        strcpy(p->label,w.row_label[k]);p->price=w.row_price[k];
        if(page==AW_AD_PAGE_TRAINING)p->skill_before=p->skill_after=w.skill;
        thing=!w.unread && (page==AW_AD_PAGE_SPELLS || page==AW_AD_PAGE_REPAIR);
        if(thing){   /* pick_spell, pick_piece: before the sale or the mend */
            strcpy(p->thing,w.row_thing[k]);
            if(page==AW_AD_PAGE_SPELLS)p->known_before=(signed char)(w.known_already!=0);
            else{
                p->slot=(signed char)w.row_slot[k];p->condition_max=w.row_max[k];
                p->condition_before=w.full_before?w.row_max[k]:w.row_cond[k];
            }
        }
        if(w.refuse_row)strcpy(p->why,"the trainer knows it no better than the player");
        else{
            p->done=1;w.gold-=w.row_price[k]+w.overcharge;w.pool+=w.row_price[k]-w.pool_short;
            if(thing && page==AW_AD_PAGE_SPELLS)p->known_after=(signed char)!w.spell_lost;
            if(thing && page==AW_AD_PAGE_REPAIR)p->condition_after=w.piece_gone?-1:w.row_max[k]-w.mend_short;
            if(page==AW_AD_PAGE_TRAINING){
                if(w.no_clock){w.hours=0.0f;p->hours_before=0.0f;}
                w.skill+=w.lie?w.raise:1;p->skill_after=w.skill;
                w.hours=(w.no_clock?9.0f:w.hours)+(w.lie?w.rested:2.0f);
            }
            else{
                for(j=k;j+1<w.rows_n;j++){
                    w.row_name[j]=w.row_name[j+1];w.row_price[j]=w.row_price[j+1];w.row_thing[j]=w.row_thing[j+1];
                    w.row_cond[j]=w.row_cond[j+1];w.row_max[j]=w.row_max[j+1];w.row_slot[j]=w.row_slot[j+1];
                }
                w.rows_n--;
            }
        }
    }
    p->gold_after=w.gold;p->hours_after=w.hours;
    if(!w.unread)p->pool_after=w.pool;   /* pick_end */
    w.mark++;
    if(p->done && !p->back && page==AW_AD_PAGE_TRAINING)w.open=0;   /* a training ends the conversation (leave_after) */
    else page_rows();
}
static int inside(const fake_t *t,int x,int y){return x>=t->rect[0] && x<t->rect[0]+t->rect[2] && y>=t->rect[1] && y<t->rect[1]+t->rect[3];}
static void draw(void){   /* the window's part of the report, as AW_DialScreen gives it */
    int i;
    AW_ScreenReset(&scr);
    if(!w.open)return;
    AW_ScreenWindow(&scr,"dialogue","Fargoth",1,box);
    for(i=0;i<w.n;i++){
        const fake_t *t=&w.t[i];
        AW_ScreenTarget(&scr,"dialogue",t->idk,t->idk,t->name,t->rect,t->label,
                        !strcmp(t->idk,"topic") || !strcmp(t->idk,"link")?t->name:NULL,t->on,
                        !w.no_hover && inside(t,w.px,w.py),0,NULL);
    }
}
static int under(void){int i;for(i=0;i<w.n;i++)if(inside(&w.t[i],w.px,w.py))return i;return -1;}
static void press(void){
    int i=under();const fake_t *t;
    if(i<0 || w.dead_click)return;
    if(w.swap && i+1<w.n)i++;            /* a hit-test that picks the row below */
    t=&w.t[i];
    if(!t->on)return;
    if(!strcmp(t->idk,"bar") && w.rowpage){   /* AUTODIAL-NO-SERVICE-ROW-STEP-76: a long page's bar, a line a click */
        int y=w.py-t->rect[1],top=w.rows_top;
        if(y<4)top--;
        else if(y>=t->rect[3]-4)top++;
        if(top>w.rows_n+1-w.rows_drawn)top=w.rows_n+1-w.rows_drawn;
        if(top<0)top=0;
        if(top!=w.rows_top){w.rows_top=top;w.mark++;page_rows();}
        return;
    }
    if(!strcmp(t->idk,"bar")){   /* an arrow end scrolls a line, clamped at the list's ends (aw_dial_links.c AW_DialBarClick) */
        int y=w.py-t->rect[1],top=w.list_top;
        if(y<4)top--;
        else if(y>=t->rect[3]-4)top++;
        if(top>w.list_n-w.list_rows)top=w.list_n-w.list_rows;
        if(top<0)top=0;
        if(w.bar_spins){w.mark++;return;}   /* a window whose layout moves at every click and never draws more */
        if(top!=w.list_top){w.list_top=top;w.mark++;relist();}
        return;
    }
    if(!strcmp(t->idk,"button")){w.open=0;return;}
    if(!strcmp(t->idk,"row") && w.rowpage){   /* AUTODIAL-NO-SERVICE-ROW-STEP-76: a row picked, or Back */
        int k;
        for(k=0;k<w.rows_n && strcmp(t->label,w.row_label[k]);k++){}
        fake_pick(k);
        return;
    }
    if(!strcmp(t->idk,"row")){   /* the Persuasion page: an action, or Back to the topics */
        int k;
        for(k=0;k<=AW_AD_PERSUADE_BACK && strcmp(t->name,plabel(k));k++){}
        if(k==AW_AD_PERSUADE_BACK){w.page=0;w.mark++;persuasion_list();}
        else if(k<AW_AD_PERSUADE_KINDS)fake_persuade(k);
        return;
    }
    if(!strcmp(t->idk,"service")){   /* aw_dialwin.c ask: the service chosen (AW_DialServed); Travel closes the window */
        w.served++;strcpy(w.served_name,t->label);w.served_refused=w.refuse;w.served_entry=w.refuse?60001:-1;
        if(w.rowfrom && !w.refuse && !strcmp(t->name,"Training")){w.rowpage=w.rowfrom;w.mark++;page_rows();return;}
        if(w.person && !strcmp(t->name,plabel(AW_AD_PERSUADE_ENTRY))){w.page=1;w.mark++;persuasion_list();return;}
        if(w.refuse || strcmp(t->name,"Travel"))w.mark++;   /* the refusal's answer, or the service's page */
        else w.open=0;
        return;
    }
    w.asked++;w.asked_entry=t->entry;
    if(!strcmp(t->idk,"choice")){w.asked_choice=atoi(t->name);strcpy(w.asked_topic,"ring");w.n-=w.n>5?w.n-5:0;}
    else{w.asked_choice=0;strcpy(w.asked_topic,t->name);}
    w.mark++;                            /* the answer in the text: the layout moves */
    if(w.choices_after && !w.asked_choice){
        int k;
        for(k=0;k<w.n;k++)if(!strcmp(w.t[k].idk,"topic"))w.t[k].on=0;   /* nothing is chosen while a Choice is open */
        choice("1","Yes, I have it.",150,30001);choice("2","No.",158,30002);
        w.choices_after=0;
    }
}
/* AUTODIAL-NO-SERVICE-ROW-STEP-76: the list row lit under the pointer as the window's hover_find finds it
 * (AW_DialHoverRow): its index in the list (a long page's from rows_top) and its label; -1 none. hover_lie 1: a window
 * whose hover names the row below the pointer; 2: one whose hover names none */
static void hover_row(aw_ad_seen_t *s){
    int i,lr=w.rowpage?w.rows_top:0;
    s->hover_row=-1;s->hover_label[0]=0;
    if(!w.open || w.no_hover || w.hover_lie==2)return;
    for(i=0;i<w.n;i++){
        const fake_t *t=&w.t[i];
        if(strcmp(t->idk,"topic") && strcmp(t->idk,"service") && strcmp(t->idk,"row"))continue;
        if(inside(t,w.px,w.py)){
            if(w.hover_lie==1 && i+1<w.n){t=&w.t[i+1];lr++;}
            s->hover_row=lr;strcpy(s->hover_label,t->label);
            return;
        }
        lr++;
    }
}
/* one frame: the report, the run's frame, then what it asked for */
static int frame(aw_ad_run_t *r){
    aw_ad_seen_t s;aw_ad_act_t a;char out[AW_AD_OUT];int on;
    draw();
    memset(&s,0,sizeof(s));
    s.open=w.open;s.input=w.input;s.interact=w.interact;s.screen=w.open?&scr:NULL;s.mark=w.open?w.mark:0;
    s.px=w.px;s.py=w.py;s.asked=w.asked;s.asked_choice=w.asked_choice;s.asked_entry=w.asked_entry;
    strcpy(s.asked_topic,w.asked_topic);s.now=now;
    s.served=w.served;s.served_refused=w.served_refused;s.served_entry=w.served_entry;strcpy(s.served_name,w.served_name);
    s.disposition=w.open && w.person?w.disposition:-1;s.gold=w.gold;s.persuaded=w.persuaded;s.persuasion=w.last;
    {int i;for(i=0;i<AW_AD_PERSUADE_ROWS;i++)s.persuade_label[i]=w.labels[i];}
    s.page=!w.open?AW_AD_PAGE_OTHER:w.rowpage?w.rowpage:w.page?AW_AD_PAGE_PERSUASION:AW_AD_PAGE_TOPICS;
    hover_row(&s);s.picked=w.picked;s.pick=w.pick;
    on=AW_AdFrame(r,&s,&a,out,sizeof(out));
    assert(strlen(log_text)+strlen(out)<sizeof(log_text));
    strcat(log_text,out);
    if(a.kind!=AW_AD_ACT_NONE && w.nacts<64)w.acts[w.nacts++]=a.kind;
    switch(a.kind){
    case AW_AD_ACT_MOVE:w.px+=a.dx+w.offset;w.py+=a.dy;break;
    case AW_AD_ACT_PRESS:press();break;
    case AW_AD_ACT_TALK:w.interact=1;break;
    default:break;
    }
    if(w.move_layout)w.mark++;
    if(w.interact && w.talk_frames && !--w.talk_frames){w.interact=0;if(w.talk_opens)w.open=1;}
    now+=0.02;
    return on;
}
static int run_words(aw_ad_run_t *r,const char *words){
    aw_ad_args_t a;char copy[512],*argv[AW_AD_ARGS],*p,why[160],out[AW_AD_OUT];int argc=0,i;
    strcpy(copy,words);
    for(p=strtok(copy," ");p && argc<AW_AD_ARGS;p=strtok(NULL," "))argv[argc++]=p;
    assert(AW_AdArgs(argc,argv,&a,why,sizeof(why))==1);
    log_text[0]=0;now=100;
    AW_AdStart(r,&a,now,out,sizeof(out));
    strcat(log_text,out);
    for(i=0;i<2000 && frame(r);i++){}
    assert(!r->on);
    return r->result;
}
static int has(const char *text){return strstr(log_text,text)!=NULL;}
static int refused(const char *words,const char *reason){
    aw_ad_args_t a;char copy[512],*argv[AW_AD_ARGS],*p,why[160];int argc=0;
    strcpy(copy,words);why[0]=0;
    for(p=strtok(copy," ");p && argc<AW_AD_ARGS;p=strtok(NULL," "))argv[argc++]=p;
    if(AW_AdArgs(argc,argv,&a,why,sizeof(why)))return 0;
    if(!strstr(why,reason)){printf("refusal of '%s': %s\n",words,why);return 0;}
    return 1;
}

static void words(void){
    aw_ad_args_t a;char *v[8],why[160];aw_ad_step_t s;
    v[0]="guided";v[1]="ring";v[2]="topic:Little_Secret=20005";v[3]="link:ring";v[4]="choice:2=30002";v[5]="Goodbye";
    assert(AW_AdArgs(6,v,&a,why,sizeof(why)) && a.mode==AW_AD_GUIDED && a.steps==5 && !a.words[0]);
    assert(!strcmp(a.step[0].id,"topic:ring") && a.step[0].entry==-1);
    assert(!strcmp(a.step[1].id,"topic:little secret") && a.step[1].entry==20005);   /* the screen report's id */
    assert(!strcmp(a.step[2].id,"link:ring") && !strcmp(a.step[3].id,"choice:2") && a.step[3].entry==30002);
    assert(!strcmp(a.step[4].id,"button:goodbye"));
    v[0]="id";v[1]="fargoth";v[2]="walk";v[3]="explore";
    assert(AW_AdArgs(4,v,&a,why,sizeof(why)) && a.mode==AW_AD_EXPLORE && !strcmp(a.words,"fargoth walk"));
    v[0]="id";v[1]="ref";v[2]="112233";v[3]="tp";v[4]="branch";
    assert(AW_AdArgs(5,v,&a,why,sizeof(why)) && a.mode==AW_AD_BRANCH && !strcmp(a.words,"ref 112233 tp"));
    v[0]="status";assert(AW_AdArgs(1,v,&a,why,sizeof(why)) && a.mode==AW_AD_STATUS);
    v[0]="STOP";assert(AW_AdArgs(1,v,&a,why,sizeof(why)) && a.mode==AW_AD_STOP);
    v[0]="report";assert(AW_AdArgs(1,v,&a,why,sizeof(why)) && a.mode==AW_AD_REPORT);
    assert(AW_AdStep("link:Little   Secret",&s,why,sizeof(why)) && !strcmp(s.id,"link:little secret"));
    /* refused, each with its reason */
    assert(refused("","expected guided"));
    assert(refused("guided","expected the steps"));
    assert(refused("talk","expected guided, explore, branch"));
    assert(refused("guided bar:text","expected topic:NAME"));
    /* DBG-TRAVEL-SERVICE-75: a service row is a step (it was refused up to v0.0.75-dev1); it has no answer to check */
    assert(AW_AdStep("service:Travel",&s,why,sizeof(why)) && !strcmp(s.id,"service:travel") && s.entry==-1);
    assert(AW_AdStep("service:Companion_Share",&s,why,sizeof(why)) && !strcmp(s.id,"service:companion share"));
    assert(refused("guided service:travel=5","a service has no answer to check"));
    assert(refused("guided service:","expected topic:NAME, link:NAME, choice:N, service:NAME, row:NAME, persuade:ACTION or "
                   "goodbye"));
    assert(refused("guided choice:x","a Choice row is a number"));
    assert(refused("guided choice:0","a Choice row is a number"));
    assert(refused("guided ring=abc","must be a number"));
    assert(refused("guided goodbye=5","no answer to check"));
    assert(refused("explore ring","takes no steps"));
    assert(refused("status now","takes no other words"));
    assert(refused("id explore","expected the speaker"));
    assert(refused("id fargoth walk","expected guided, explore or branch after it"));
    assert(refused("id fargoth;quit guided ring","not a word dbg interact takes"));
    {char many[600]="guided";int i;for(i=0;i<AW_AD_STEPS+1 && i<60;i++)strcat(many," ring");
     assert(AW_AD_STEPS+1<=60 && refused(many,"at most"));}
    assert(!strcmp(AW_AdResultName(AW_AD_NOT_FOUND),"TARGET NOT FOUND") && !strcmp(AW_AdResultName(AW_AD_HOVER_FAILED),"HOVER FAILED"));
    assert(!strcmp(AW_AdResultName(AW_AD_WRONG_SELECTION),"WRONG SELECTION"));
    assert(!strcmp(AW_AdResultName(AW_AD_WRONG_OUTCOME),"WRONG OUTCOME"));
}

static void guided(aw_ad_run_t *r){
    /* one topic: move, then a frame later the lit check and the press, release, the answer's check */
    fargoth();
    assert(run_words(r,"guided ring=22579")==AW_AD_OK);
    assert(w.nacts==3 && w.acts[0]==AW_AD_ACT_MOVE && w.acts[1]==AW_AD_ACT_PRESS && w.acts[2]==AW_AD_ACT_RELEASE);
    assert(w.px==254 && w.py==105);   /* the row's centre */
    assert(has("Autodialogue: guided, 1 step: topic:ring=22579\n"));
    assert(has("Autodialogue: conversation open (Fargoth)"));
    assert(has("Autodialogue step 1/1 topic:ring: \"ring\" at 202 101 104 8, generation 1: pointer 160 100 to 254 105\n"));
    assert(has("Autodialogue step 1/1 topic:ring: lit under the pointer at 254 105, generation 1: press\n"));
    assert(has("Autodialogue step 1/1 topic:ring: release\n"));
    assert(has("Autodialogue step 1/1 topic:ring: OK: topic \"ring\", INFO entry 22579, generation 2\n"));
    assert(has("Autodialogue: done: OK (1 step, Fargoth)\n"));
    assert(r->done==1 && r->rec[0].result==AW_AD_OK && r->rec[0].entry==22579 && r->rec[0].x==254);
    /* several: a topic, a link in the text, a topic with spaces, then Goodbye closes the window */
    fargoth();
    assert(run_words(r,"guided Background link:ring little_secret=20005 goodbye")==AW_AD_OK);
    assert(w.nacts==12 && !w.open && w.asked==3);
    assert(has("step 2/4 link:ring: OK: topic \"ring\", INFO entry 22579"));
    assert(has("step 3/4 topic:little secret: OK: topic \"little secret\", INFO entry 20005"));
    assert(has("step 4/4 button:goodbye: OK: the conversation closed"));
    assert(has("Autodialogue: done: OK (4 steps, Fargoth)"));
    /* a Choice: the topic brings it, its row is picked by its number and answered */
    fargoth();w.choices_after=1;
    assert(run_words(r,"guided ring choice:1=30001")==AW_AD_OK);
    assert(w.asked_choice==1 && has("step 2/2 choice:1: OK: topic \"ring\", INFO entry 30001"));
}

static void failures(aw_ad_run_t *r){
    /* TARGET NOT FOUND: not in the window, or shown but taking no click (a topic row while a Choice is open) */
    fargoth();
    assert(run_words(r,"guided duties")==AW_AD_NOT_FOUND && w.nacts==0);
    assert(has("Autodialogue: done: FAILED step 1/1 topic:duties: TARGET NOT FOUND: expected topic:duties, not in the "
               "conversation's targets (lit: nothing) (generation 1, pointer 160 100)\n"));
    fargoth();w.choices_after=1;
    assert(run_words(r,"guided ring Background")==AW_AD_NOT_FOUND);
    assert(has("FAILED step 2/2 topic:background: TARGET NOT FOUND: expected topic:background, shown but it takes no click now"));
    assert(r->done==2 && r->rec[0].result==AW_AD_OK && r->rec[1].result==AW_AD_NOT_FOUND);
    /* HOVER FAILED: the pointer did not get there, or nothing lights under it */
    fargoth();w.offset=3;
    assert(run_words(r,"guided ring")==AW_AD_HOVER_FAILED && w.nacts==1);   /* no press after a failed hover */
    assert(has("FAILED step 1/1 topic:ring: HOVER FAILED: expected topic:ring, the pointer is at 257 105, not at 254 105"));
    fargoth();w.no_hover=1;
    assert(run_words(r,"guided ring")==AW_AD_HOVER_FAILED && w.nacts==1);
    assert(has("HOVER FAILED: expected topic:ring lit under the pointer, lit: nothing (generation 1, pointer 254 105)"));
    /* WRONG SELECTION: the click picked another row, or nothing */
    fargoth();w.swap=1;
    assert(run_words(r,"guided little_secret")==AW_AD_WRONG_SELECTION);
    assert(has("WRONG SELECTION: expected topic:little secret, the topic \"ring\" was asked"));
    fargoth();w.dead_click=1;
    assert(run_words(r,"guided ring")==AW_AD_WRONG_SELECTION);
    assert(has("WRONG SELECTION: expected topic:ring, the click asked nothing (lit: topic:ring)"));
    /* WRONG OUTCOME: the right topic, another INFO entry; or no answer; or Goodbye that leaves the window open */
    fargoth();
    assert(run_words(r,"guided ring=22580")==AW_AD_WRONG_OUTCOME);
    assert(has("WRONG OUTCOME: topic:ring answered by INFO entry 22579, expected 22580"));
    fargoth();w.t[2].entry=-1;
    assert(run_words(r,"guided ring")==AW_AD_WRONG_OUTCOME && has("WRONG OUTCOME: topic:ring asked (topic \"ring\"), no answer"));
    fargoth();w.dead_click=1;
    assert(run_words(r,"guided goodbye")==AW_AD_WRONG_OUTCOME && has("Goodbye clicked, the conversation is still open"));
    /* the first failure ends the run: the steps after it never run */
    fargoth();
    assert(run_words(r,"guided duties ring")==AW_AD_NOT_FOUND && w.nacts==0 && w.asked==0 && r->done==1);
}

static void stale(aw_ad_run_t *r){
    /* the layout moves once between the read and the press: read again, aimed again, then clicked */
    int moves=0,i;
    fargoth();
    {aw_ad_args_t a;char *v[2],why[96],out[AW_AD_OUT];
     v[0]="guided";v[1]="ring";assert(AW_AdArgs(2,v,&a,why,sizeof(why)));
     log_text[0]=0;AW_AdStart(r,&a,now,out,sizeof(out));
     for(i=0;i<50 && r->on;i++){
         if(w.nacts==1 && !moves){w.mark++;moves=1;}   /* a reflow right after the first move */
         frame(r);
     }}
    assert(!r->on && r->result==AW_AD_OK && moves==1);
    assert(has("step 1/1 topic:ring: the layout changed (generation 1 to 2): read again"));
    assert(w.nacts==4 && w.acts[0]==AW_AD_ACT_MOVE && w.acts[1]==AW_AD_ACT_MOVE && w.acts[2]==AW_AD_ACT_PRESS);
    /* a layout that never holds still is never clicked */
    fargoth();w.move_layout=1;
    assert(run_words(r,"guided ring")==AW_AD_NOT_FOUND && w.asked==0);
    for(i=0;i<w.nacts;i++)assert(w.acts[i]==AW_AD_ACT_MOVE);
    assert(has("the layout changed 4 times while aiming at it"));
}

static void scrolled(aw_ad_run_t *r){
    /* AUTODIAL-TOPIC-BELOW-LIST-NOT-FOUND-74: a topic below the rows drawn. The bar's down arrow is clicked, a line a
     * click, the rows read again after each, until the row is drawn; then the row is clicked as any other. Before
     * this the step ended TARGET NOT FOUND at once, the list unmoved (the main quest's rung 8, Caius's orders). */
    char line[300];
    caius(0);
    assert(run_words(r,"guided topic:orders=40008")==AW_AD_OK);
    assert(has("Autodialogue step 1/1 topic:orders: not among the topic rows drawn: the list scrolled down by bar:list, a line a click\n"));
    assert(has("Autodialogue step 1/1 topic:orders: drawn after 5 clicks on bar:list\n"));
    assert(has("Autodialogue step 1/1 topic:orders: \"orders\" at 202 77 96 8, generation 6: pointer 304 83 to 250 81\n"));
    assert(has("Autodialogue step 1/1 topic:orders: OK: topic \"orders\", INFO entry 40008"));
    assert(w.list_top==5 && w.asked==1 && w.nacts==5*3+3 && r->rec[0].entry==40008 && r->rec[0].x==250);
    /* a drawn row is clicked at once, the list left where it is */
    caius(0);
    assert(run_words(r,"guided Background=40000")==AW_AD_OK && w.nacts==3 && w.list_top==0 && !has("not among"));
    /* above the rows drawn: down to the end first (the click there moves nothing), then up */
    caius(8);
    assert(run_words(r,"guided Caius_Cosades=40002")==AW_AD_OK);
    assert(has("Autodialogue step 1/1 topic:caius cosades: the list's end reached after 1 click, the row not drawn: the list scrolled up\n"));
    assert(has("Autodialogue step 1/1 topic:caius cosades: drawn after 7 clicks on bar:list\n"));
    assert(w.list_top==2 && w.asked==1);
    /* in no row of the whole list: down to its end, up to its start, then TARGET NOT FOUND saying so */
    caius(0);
    assert(run_words(r,"guided dagoth_ur")==AW_AD_NOT_FOUND && w.asked==0 && w.list_top==0 && w.nacts==18*3);
    assert(has("Autodialogue: done: FAILED step 1/1 topic:dagoth ur: TARGET NOT FOUND: expected topic:dagoth ur, not in the "
               "whole topic list (scrolled down to its end and up to its start, 18 clicks on bar:list) (lit: bar:list) "
               "(generation 17, pointer 304 54)\n"));
    /* a list whose layout moves at every click but never draws the row: at most AW_AD_SCROLLS clicks */
    caius(0);w.bar_spins=1;
    assert(run_words(r,"guided dagoth_ur")==AW_AD_NOT_FOUND && w.asked==0);
    snprintf(line,sizeof(line),"expected topic:dagoth ur, not drawn after %d clicks on bar:list, the list still moving",AW_AD_SCROLLS);
    assert(has(line));
    /* a link is a word of the text, never a row of the list: not drawn = not found, nothing scrolled */
    caius(0);
    assert(run_words(r,"guided link:orders")==AW_AD_NOT_FOUND && w.nacts==0 && w.list_top==0);
    assert(has("expected link:orders, not in the conversation's targets (lit: nothing)"));
}

static void explore_branch(aw_ad_run_t *r){
    /* explore: every topic row shown, in order */
    fargoth();
    assert(run_words(r,"explore")==AW_AD_OK);
    assert(has("Autodialogue: explore, 3 topic rows shown\n") && w.asked==3);
    assert(has("step 1/3 topic:background: OK") && has("step 3/3 topic:ring: OK: topic \"ring\", INFO entry 22579"));
    assert(has("Autodialogue: done: OK (3 steps, Fargoth)"));
    /* it stops at a Choice, listing its rows */
    fargoth();w.t[0].on=0;w.choices_after=1;
    assert(run_words(r,"explore")==AW_AD_OK && w.asked==1);
    assert(has("Autodialogue: explore, 2 topic rows shown\n"));
    assert(has("Autodialogue choice: choice:1 \"Yes, I have it.\" at 20 150 160 8\n"));
    assert(has("Autodialogue choice: choice:2 \"No.\" at 20 158 160 8\n"));
    assert(has("Autodialogue: done: OK (explore: 1 of 2 topics, stopped at a Choice of 2 rows (dbg autodialogue branch lists them), Fargoth)"));
    /* branch: the rows listed, nothing clicked */
    fargoth();choice("1","Yes, I have it.",150,30001);choice("2","No.",158,30002);
    assert(run_words(r,"branch")==AW_AD_OK && w.nacts==0 && w.asked==0);
    assert(has("Autodialogue branch: choice:1 \"Yes, I have it.\" at 20 150 160 8\n"));
    assert(has("Autodialogue: done: OK (branch: 2 Choice rows, each its own run from the same save (guided choice:N), Fargoth)"));
    fargoth();
    assert(run_words(r,"branch")==AW_AD_OK && has("Autodialogue: done: OK (branch: no Choice open, Fargoth)"));
}

static void talk(aw_ad_run_t *r){
    /* id: dbg interact's words queued once, the walk runs, the window opens, then the steps */
    fargoth();w.open=0;w.talk_frames=40;w.talk_opens=1;
    assert(run_words(r,"id fargoth walk guided ring")==AW_AD_OK);
    assert(w.acts[0]==AW_AD_ACT_TALK && w.acts[1]==AW_AD_ACT_MOVE && w.nacts==4);
    assert(has("Autodialogue: talking to fargoth walk (dbg interact)\n") && has("Autodialogue: done: OK (1 step, Fargoth)"));
    /* the walk ends without a conversation, or never starts */
    fargoth();w.open=0;w.talk_frames=40;w.talk_opens=0;
    assert(run_words(r,"id fargoth walk guided ring")==AW_AD_NOT_OPENED);
    assert(has("Autodialogue: done: FAILED: NOT OPENED: dbg interact fargoth walk ended without a conversation (its done line says why)\n"));
    assert(now-100<AW_AD_AFTER_TALK+40*0.02+0.1);
    fargoth();w.open=0;w.talk_frames=0;
    {aw_ad_args_t a;char *v[4],why[96],out[AW_AD_OUT];int i;
     v[0]="id";v[1]="nobody";v[2]="explore";assert(AW_AdArgs(3,v,&a,why,sizeof(why)));
     log_text[0]=0;now=100;AW_AdStart(r,&a,now,out,sizeof(out));
     for(i=0;i<1000 && r->on;i++){frame(r);w.interact=0;}}   /* refused: dbg interact never runs */
    assert(r->result==AW_AD_NOT_OPENED && has("FAILED: NOT OPENED: dbg interact nobody did not start (its line says why)"));
    assert(now-100>=AW_AD_START_WAIT && now-100<AW_AD_START_WAIT+0.1);
}

static void services(aw_ad_run_t *r){
    char out[AW_AD_OUT];
    /* DBG-TRAVEL-SERVICE-75: a service row is clicked as a topic row is; its outcome is the service chosen: Travel, and
     * the conversation closes (its menu opens next, dbg travel) */
    shipmaster();
    assert(run_words(r,"guided go_fishing=50001 service:Travel")==AW_AD_OK);
    assert(w.served==1 && w.asked==1 && !w.open && !strcmp(w.served_name,"Travel"));
    assert(has("Autodialogue step 2/2 service:travel: \"Travel\" at 202 61 104 8, generation 2: pointer 254 81 to 254 65\n"));
    /* the window gone moves the layout's mark (none: 0), so the generation is one more */
    assert(has("Autodialogue step 2/2 service:travel: OK: service \"Travel\" chosen, the conversation closed, generation 3\n"));
    assert(has("Autodialogue: done: OK (2 steps, Fargoth)\n"));
    AW_AdReport(r,out,sizeof(out));
    assert(strstr(out,"Autodialogue report 2 service:travel: OK at 254 65: service \"Travel\"\n"));
    /* another service keeps the window open (its page) */
    shipmaster();
    assert(run_words(r,"guided service:barter")==AW_AD_OK && w.open);
    assert(has("step 1/1 service:barter: OK: service \"Barter\" chosen, the conversation still open"));
    /* the speaker's Service Refusal: WRONG OUTCOME, with its INFO entry */
    shipmaster();w.refuse=1;
    assert(run_words(r,"guided service:travel")==AW_AD_WRONG_OUTCOME && w.open);
    assert(has("WRONG OUTCOME: service:travel refused by the speaker's Service Refusal, INFO entry 60001"));
    /* another service chosen, or none: WRONG SELECTION */
    shipmaster();w.swap=1;
    assert(run_words(r,"guided service:barter")==AW_AD_WRONG_SELECTION);
    assert(has("WRONG SELECTION: expected service:barter, the service \"Travel\" was chosen"));
    shipmaster();w.dead_click=1;
    assert(run_words(r,"guided service:travel")==AW_AD_WRONG_SELECTION && w.served==0);
    assert(has("WRONG SELECTION: expected service:travel, the click chose no service (lit: service:travel)"));
    /* a service the speaker does not offer: TARGET NOT FOUND, nothing clicked */
    shipmaster();
    assert(run_words(r,"guided service:training")==AW_AD_NOT_FOUND && w.nacts==0 && w.served==0);
    assert(has("expected service:training, not in the conversation's targets"));
    /* Travel ends the conversation: a step after it finds it closed */
    shipmaster();
    assert(run_words(r,"guided service:travel go_fishing")==AW_AD_NOT_FOUND && w.served==1 && w.asked==0);
    assert(has("FAILED step 2/2 topic:go fishing: TARGET NOT FOUND: expected topic:go fishing, the conversation is closed"));
    /* a service row above the rows drawn: the list's bar clicked as for a topic row, down to its end, then up */
    caius(3);w.service_top=1;relist();
    assert(run_words(r,"guided service:travel")==AW_AD_OK && w.served==1 && !w.open && w.list_top==0);
    assert(has("Autodialogue step 1/1 service:travel: drawn after 14 clicks on bar:list\n"));
}

static int count(const char *text){int n=0;const char *p=log_text;while((p=strstr(p,text))!=NULL){n++;p+=strlen(text);}return n;}
static void persuasion(aw_ad_run_t *r){
    /* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the persuasion step (up to v0.0.75-dev6 refused: "expected topic:NAME, ...") */
    aw_ad_step_t s;aw_ad_args_t a;char why[160],out[AW_AD_OUT],*v[8];int tries,i;
    assert(AW_AdStep("persuade:Bribe_1000",&s,why,sizeof(why)) && !strcmp(s.id,"persuade:bribe1000") && s.persuade==6);
    assert(s.tries==1 && s.until==-1 && s.entry==-1);
    assert(AW_AdStep("persuade:admire",&s,why,sizeof(why)) && s.persuade==1 && !strcmp(s.id,"persuade:admire"));
    assert(refused("guided persuade:flatter","persuade:flatter: expected persuade:admire, intimidate, taunt, bribe10, bribe100 or bribe1000"));
    assert(refused("guided persuade:admire=3","a persuasion has no answer to check"));
    assert(refused("guided persuade:admire until","persuade:admire: until takes a disposition from 0 to 100"));
    assert(refused("guided persuade:admire until 101","until takes a disposition from 0 to 100"));
    assert(refused("guided persuade:admire until 50 until 60","persuade:admire: until given twice"));
    assert(refused("guided persuade:admire max 100","persuade:admire: max takes a number of tries from 1 to 99"));
    assert(refused("guided persuade:admire max 0","max takes a number of tries"));
    assert(refused("guided persuade:admire max x","max takes a number of tries"));
    /* until and max belong to the persuasion step right before them, in either order; elsewhere a word is a topic */
    v[0]="guided";v[1]="until";v[2]="persuade:taunt";v[3]="MAX";v[4]="4";v[5]="until";v[6]="10";v[7]="goodbye";
    assert(AW_AdArgs(8,v,&a,why,sizeof(why)) && a.steps==3 && !strcmp(a.step[0].id,"topic:until") && !a.step[0].persuade);
    assert(a.step[1].persuade==3 && a.step[1].until==10 && a.step[1].tries==4 && !strcmp(a.step[2].id,"button:goodbye"));
    v[1]="persuade:admire";v[2]="until";v[3]="70";
    assert(AW_AdArgs(4,v,&a,why,sizeof(why)) && a.step[0].until==70 && a.step[0].tries==AW_AD_PERSUADE_TRIES);

    /* to a goal: the list's Persuasion entry clicked once, then Admire try after try (each the window's own roll), the
     * goal reached, the page's Back clicked; every click a target's move, lit check, press and release */
    persuader(40,0,0);
    assert(run_words(r,"guided persuade:admire until 70 max 12")==AW_AD_OK);
    assert(has("Autodialogue: guided, 1 step: persuade:admire until 70 max 12\n"));
    assert(has("Autodialogue step 1/1 persuade:admire (service:persuasion): \"Persuasion\" at 202 53 104 8, generation 1: "
               "pointer 160 100 to 254 57\n"));
    assert(has("Autodialogue step 1/1 persuade:admire (service:persuasion): the persuasion page open, generation 2\n"));
    assert(has("Autodialogue step 1/1 persuade:admire (row:admire): \"Admire\" at 202 53 104 8, generation 2: pointer 254 57 to 254 57\n"));
    /* the fixed seed's rolls: a failure first, then seven successes */
    assert(has("Autodialogue step 1/1 persuade:admire: try 1/12: Admire: failure, disposition 40 to 39\n"));
    assert(has("Autodialogue step 1/1 persuade:admire: try 2/12: Admire: success, disposition 39 to 44\n"));
    assert(has("Autodialogue step 1/1 persuade:admire: try 8/12: Admire: success, disposition 69 to 74\n"));
    tries=count("Autodialogue step 1/1 persuade:admire: try ");
    assert(tries==8 && w.persuaded==8 && w.served==1 && w.disposition==74 && w.page==0 && w.open && w.nacts==3*(1+8+1));
    for(i=1;i<=tries;i++){char line[80];sprintf(line,": try %d/12: Admire: ",i);assert(count(line)==1);}
    assert(count(" (row:admire): lit under the pointer at 254 57")==8 && count(" (row:back): release\n")==1);
    assert(has("Autodialogue step 1/1 persuade:admire: stopped after 8 tries: the goal reached (until 70), disposition 40 to 74\n"));
    assert(has("Autodialogue step 1/1 persuade:admire (row:back): \"Back\" at 202 101 104 8, generation 10: pointer 254 57 to 254 105\n"));
    assert(has("Autodialogue step 1/1 persuade:admire: OK: the goal reached (until 70), disposition 40 to 74 in 8 tries, "
               "the persuasion page closed by its Back, generation 11\n"));
    assert(has("Autodialogue: done: OK (1 step, Fargoth)\n"));
    assert(r->rec[0].result==AW_AD_OK && r->rec[0].tries==8 && r->rec[0].from==40 && r->rec[0].to==74);
    AW_AdReport(r,out,sizeof(out));
    assert(strstr(out,"Autodialogue report 1 persuade:admire: OK at 254 105: disposition 40 to 74 in 8 tries, the goal reached (until 70)\n"));
    /* no goal: one try (the try limit of 1), then Back */
    persuader(40,0,0);
    assert(run_words(r,"guided persuade:intimidate")==AW_AD_OK && w.persuaded==1 && w.page==0 && w.last.kind==1);
    assert(has("Autodialogue: guided, 1 step: persuade:intimidate max 1\n"));
    assert(has("Autodialogue step 1/1 persuade:intimidate (row:intimidate): \"Intimidate\" at 202 61 104 8"));
    assert(has("Autodialogue step 1/1 persuade:intimidate: try 1/1: Intimidate: failure, disposition 40 to 38\n"));
    assert(has("stopped after 1 try: the try limit (max 1), disposition 40 to 38\n"));
    assert(has("OK: the try limit (max 1), disposition 40 to 38 in 1 try, the persuasion page closed by its Back"));
    /* a goal not reached in the tries: WRONG OUTCOME, saying why; the run ends there, the page left open */
    persuader(40,0,0);
    assert(run_words(r,"guided persuade:admire until 99 max 3 goodbye")==AW_AD_WRONG_OUTCOME && w.persuaded==3);
    assert(w.page==1 && w.open && w.disposition==49);
    assert(has("stopped after 3 tries: the try limit (max 3), disposition 40 to 49\n"));
    assert(has("Autodialogue: done: FAILED step 1/2 persuade:admire: WRONG OUTCOME: the goal 99 not reached: the try limit "
               "(max 3), disposition 40 to 49 in 3 tries (generation 5, pointer 254 57)\n"));
    assert(r->done==1 && r->rec[0].result==AW_AD_WRONG_OUTCOME && r->rec[0].tries==3 && r->rec[0].from==40 && r->rec[0].to==49);
    /* the goal reached already: nothing clicked, the step OK */
    persuader(80,0,0);
    assert(run_words(r,"guided persuade:admire until 70")==AW_AD_OK && w.nacts==0 && w.persuaded==0 && w.served==0);
    assert(has("stopped after 0 tries: the goal reached (until 70), disposition 80 to 80\n"));
    assert(has("OK: the goal reached (until 70), disposition 80 to 80 in 0 tries, the persuasion page not open"));
    /* a taunt's goal is a disposition at or below it */
    persuader(40,0,0);
    assert(run_words(r,"guided persuade:taunt until 30 max 20")==AW_AD_OK && w.disposition<=30 && w.page==0);
    assert(has("stopped after ") && has(": the goal reached (until 30), disposition 40 to "));

    /* a bribe: the player's gold and the speaker's own before and after each try; a bribe taken moves it */
    persuader(40,1200,15);
    assert(run_words(r,"guided persuade:bribe100 max 2")==AW_AD_OK && w.persuaded==2 && w.page==0);
    assert(has("Autodialogue step 1/1 persuade:bribe100 (row:bribe 100 gold): \"Bribe 100 Gold\" at 202 85 104 8"));
    assert(has("Autodialogue step 1/1 persuade:bribe100: try 1/2: Bribe 100 Gold: success, disposition 40 to 47, gold 1200 to "
               "1100, theirs 15 to 115\n"));
    assert(has("Autodialogue step 1/1 persuade:bribe100: try 2/2: Bribe 100 Gold: "));
    assert(w.gold+w.their==1215);   /* nothing made or lost: what left the player is the speaker's */
    /* the speaker's own gold not known: said so */
    persuader(40,1200,15);w.their_known=0;
    assert(run_words(r,"guided persuade:bribe100")==AW_AD_OK);
    assert(has("try 1/1: Bribe 100 Gold: success, disposition 40 to 47, gold 1200 to 1100, theirs not known\n"));
    /* a bribe refused: the gold stays */
    persuader(40,1200,15);
    assert(run_words(r,"guided persuade:bribe10")==AW_AD_OK && w.gold==1200 && w.their==15);
    assert(has("try 1/1: Bribe 10 Gold: failure, disposition 40 to 40, gold 1200 to 1200, theirs 15 to 15\n"));
    /* a bribe more than the player's gold: its row greyed. Before any try the step fails (nothing it could click);
     * after one, the tries end there */
    persuader(40,50,0);
    assert(run_words(r,"guided persuade:bribe100")==AW_AD_NOT_FOUND && w.persuaded==0 && w.served==1 && w.page==1);
    assert(has("Autodialogue: done: FAILED step 1/1 persuade:bribe100: TARGET NOT FOUND: expected row:bribe 100 gold, shown "
               "but greyed: a bribe of 100 gold, the player has 50 (generation 2, pointer 254 57)\n"));
    persuader(40,150,0);
    assert(run_words(r,"guided persuade:bribe100 max 5")==AW_AD_OK && w.gold==50 && w.page==0);
    assert(has(": no gold for another bribe of 100 (the player has 50), disposition 40 to 47\n"));
    persuader(40,150,0);
    assert(run_words(r,"guided persuade:bribe100 until 60 max 5")==AW_AD_WRONG_OUTCOME && w.gold==50);
    assert(has("WRONG OUTCOME: the goal 60 not reached: no gold for another bribe of 100 (the player has 50), disposition 40 "
               "to 47 in 1 try"));

    /* the speaker attacks (a taunt brings its Fight up): the window closes, the tries end, said on the try's line */
    persuader(40,0,0);w.hostile_at=25;
    assert(run_words(r,"guided persuade:taunt max 20")==AW_AD_OK && !w.open && w.disposition<=25);
    assert(has(", the speaker attacks\n") && has(": the speaker attacks, disposition 40 to "));
    assert(has(" tries, the conversation closed, generation "));
    persuader(40,0,0);w.hostile_at=25;
    assert(run_words(r,"guided persuade:taunt until 0 max 20")==AW_AD_WRONG_OUTCOME && !w.open);
    assert(has("WRONG OUTCOME: the goal 0 not reached: the speaker attacks, disposition 40 to "));
    /* a step after the conversation ended finds it closed */
    persuader(40,0,0);w.hostile_at=25;
    assert(run_words(r,"guided persuade:taunt max 20 ring")==AW_AD_NOT_FOUND);
    assert(has("FAILED step 2/2 topic:ring: TARGET NOT FOUND: expected topic:ring, the conversation is closed"));

    /* two persuasions in a row: the page opened once and left open between them, Back after the second; a topic and
     * Goodbye after it */
    persuader(40,1200,15);
    assert(run_words(r,"guided persuade:admire persuade:bribe10 max 1 ring goodbye")==AW_AD_OK && w.served==1 && !w.open);
    assert(w.persuaded==2 && count(" (row:back): release\n")==1 && count("(service:persuasion): release\n")==1);
    assert(has("Autodialogue: guided, 4 steps: persuade:admire max 1 persuade:bribe10 max 1 topic:ring button:goodbye\n"));
    assert(has("Autodialogue step 1/4 persuade:admire: OK: the try limit (max 1), disposition 40 to 39 in 1 try, the "
               "persuasion page left open for the next step"));
    assert(has("Autodialogue step 2/4 persuade:bribe10: OK: the try limit (max 1), disposition 39 to "));
    assert(has("step 3/4 topic:ring: OK: topic \"ring\", INFO entry 22579") && has("Autodialogue: done: OK (4 steps, Fargoth)"));
    AW_AdReport(r,out,sizeof(out));
    assert(strstr(out,"Autodialogue report 1 persuade:admire: OK at 254 57: disposition 40 to 39 in 1 try, the try limit (max 1)\n"));

    /* the click picks another row, or nothing: WRONG SELECTION */
    persuader(40,0,0);w.page=1;persuasion_list();w.swap=1;
    assert(run_words(r,"guided persuade:admire")==AW_AD_WRONG_SELECTION && w.persuaded==1 && w.last.kind==1);
    assert(has("WRONG SELECTION: expected row:admire, the persuasion made was intimidate"));
    persuader(40,0,0);w.page=1;persuasion_list();w.dead_click=1;
    assert(run_words(r,"guided persuade:admire")==AW_AD_WRONG_SELECTION && w.persuaded==0);
    assert(has("WRONG SELECTION: expected row:admire, the click made no persuasion (lit: row:admire)"));
    /* the page already open (another step or the player opened it): its row clicked at once */
    persuader(40,0,0);w.page=1;persuasion_list();
    assert(run_words(r,"guided persuade:taunt")==AW_AD_OK && w.served==0 && w.persuaded==1 && w.page==0);
    /* no Persuasion entry (a creature, or Fargoth's window here): TARGET NOT FOUND, nothing clicked */
    fargoth();
    assert(run_words(r,"guided persuade:admire")==AW_AD_NOT_FOUND && w.nacts==0);
    assert(has("FAILED step 1/1 persuade:admire: TARGET NOT FOUND: expected service:persuasion, not in the conversation's "
               "targets (lit: nothing)"));
    /* the rows by the words the window draws (the game's own words, another language's included) */
    persuader(40,0,0);w.labels[0]="Bewundern";w.labels[AW_AD_PERSUADE_BACK]="Zurueck";
    w.labels[AW_AD_PERSUADE_ENTRY]="Ueberreden";persuasion_list();
    assert(run_words(r,"guided persuade:admire")==AW_AD_OK && w.persuaded==1 && w.page==0);
    assert(has("persuade:admire (service:ueberreden): \"Ueberreden\" at ") && has("persuade:admire (row:bewundern): \"Bewundern\" at "));
    assert(has("try 1/1: Bewundern: failure, disposition 40 to 39\n") && has("persuade:admire (row:zurueck): release\n"));
}

static void rows(aw_ad_run_t *r){
    /* AUTODIAL-NO-SERVICE-ROW-STEP-76: a row of the Training, Spells or Repair page by its name (up to v0.0.76-dev3
     * refused: "expected topic:NAME, ...") */
    aw_ad_step_t s;char why[160],out[AW_AD_OUT];
    assert(AW_AdStep("row:Long_Blade",&s,why,sizeof(why)) && !strcmp(s.id,"row:long blade") && s.row==1 && s.entry==-1);
    assert(AW_AdStep("row:Axe",&s,why,sizeof(why)) && !strcmp(s.id,"row:axe") && s.row==1 && !s.persuade);
    assert(AW_AdStep("service:Training",&s,why,sizeof(why)) && !s.row);
    assert(refused("guided row:axe=5","row:axe=5: a row has no answer to check"));
    assert(refused("guided row:","expected topic:NAME, link:NAME, choice:N, service:NAME, row:NAME, persuade:ACTION or goodbye"));

    /* a training: the row found by its name, the window's own hover naming it before the press, the window's training
     * (the price paid, the skill one up, two hours) checked; the conversation ends after it, as the original's */
    trainer(AW_AD_PAGE_TRAINING,1000,0);
    assert(run_words(r,"guided row:axe")==AW_AD_OK);
    assert(w.nacts==3 && w.picked==1 && w.gold==700 && w.skill==31 && !w.open);
    assert(has("Autodialogue: guided, 1 step: row:axe\n"));
    assert(has("Autodialogue step 1/1 row:axe: \"Axe - 300gp\" at 202 53 104 8, generation 1: pointer 160 100 to 254 57\n"));
    assert(has("Autodialogue step 1/1 row:axe: lit under the pointer at 254 57 (Dial hover: list row 0 Axe - 300gp), "
               "generation 1: press\n"));
    assert(has("Autodialogue step 1/1 row:axe: release\n"));
    assert(has("Autodialogue step 1/1 row:axe: OK: trained \"Axe - 300gp\": skill 30 to 31, gold 1000 to 700 (300 paid), "
               "2.0 hours passed, the conversation closed, generation 2\n"));
    assert(has("Autodialogue: done: OK (1 step, Fargoth)\n"));
    AW_AdReport(r,out,sizeof(out));
    assert(strstr(out,"Autodialogue report 1 row:axe: OK at 254 57: row \"Axe - 300gp\"\n"));
    /* from the topics: the Training row, then the skill's row on the page it opens */
    trainer(AW_AD_PAGE_TRAINING,1000,0);w.rowfrom=w.rowpage;w.rowpage=0;page_rows();
    assert(run_words(r,"guided service:training row:long_blade")==AW_AD_OK && w.served==1 && w.gold==800 && !w.open);
    assert(has("Autodialogue step 1/2 service:training: OK: service \"Training\" chosen, the conversation still open, "
               "generation 2\n"));
    assert(has("Autodialogue step 2/2 row:long blade: \"Long Blade - 200gp\" at 202 69 104 8, generation 2: pointer 254 57 to "
               "254 73\n"));
    assert(has("(Dial hover: list row 2 Long Blade - 200gp), generation 2: press\n"));
    assert(has("Autodialogue step 2/2 row:long blade: OK: trained \"Long Blade - 200gp\": skill 30 to 31, gold 1000 to 800 "
               "(200 paid), 2.0 hours passed, the conversation closed, generation 3\n"));
    /* a spell bought, the page left by its Back: the conversation goes on */
    trainer(AW_AD_PAGE_SPELLS,500,0);
    assert(run_words(r,"guided row:shield row:back")==AW_AD_OK && w.gold==470 && w.pool==1030 && w.open && !w.rowpage &&
           w.picked==2);
    assert(has("Autodialogue step 1/2 row:shield: OK: bought \"Shield - 30gp\": the spell shield, the player's after it, gold "
               "500 to 470 (30 paid), the speaker's gold 1000 to 1030, the conversation still open, generation 2\n"));
    assert(has("Autodialogue step 2/2 row:back: OK: \"Back\": the Spells page left, the conversation still open, "
               "generation 3\n"));
    /* a repair: the worn axe (its own slot) and the carried cuirass (the kind's plain copies), each to its maximum */
    trainer(AW_AD_PAGE_REPAIR,100,0);
    assert(run_words(r,"guided row:Iron_War_Axe")==AW_AD_OK && w.gold==88 && w.pool==1012 && w.open && w.rows_n==1);
    assert(has("Autodialogue step 1/1 row:iron war axe: OK: mended \"Iron War Axe - 12gp\": iron war axe (worn in slot 16), "
               "condition 450 to 900 of 900, gold 100 to 88 (12 paid), the speaker's gold 1000 to 1012, the conversation still "
               "open, generation 2\n"));
    trainer(AW_AD_PAGE_REPAIR,100,0);
    assert(run_words(r,"guided row:chitin_cuirass")==AW_AD_OK && w.gold==60 && w.pool==1040);
    assert(has("OK: mended \"Chitin Cuirass - 40gp\": chitin cuirass (the kind's plain copies), condition 120 to 300 of 300, "
               "gold 100 to 60 (40 paid), the speaker's gold 1000 to 1040"));
    /* a row below the rows drawn: the page's bar clicked, a line a click, as for a topic row */
    trainer(AW_AD_PAGE_SPELLS,500,1);
    assert(run_words(r,"guided row:shield")==AW_AD_OK && w.gold==470 && w.rows_top==2);
    assert(has("Autodialogue step 1/1 row:shield: not among the page's rows drawn: the list scrolled down by bar:list, a line "
               "a click\n"));
    assert(has("Autodialogue step 1/1 row:shield: drawn after 2 clicks on bar:list\n"));
    assert(has("Autodialogue step 1/1 row:shield: \"Shield - 30gp\" at 202 77 96 8, generation 3: pointer 304 83 to 250 81\n"));
    assert(has("Autodialogue step 1/1 row:shield: lit under the pointer at 250 81 (Dial hover: list row 5 Shield - 30gp), "
               "generation 3: press\n"));

    /* the window refuses it: WRONG OUTCOME with its reason, nothing paid */
    trainer(AW_AD_PAGE_TRAINING,1000,0);w.refuse_row=1;
    assert(run_words(r,"guided row:axe")==AW_AD_WRONG_OUTCOME && w.gold==1000 && w.skill==30 && w.open);
    assert(has("Autodialogue: done: FAILED step 1/1 row:axe: WRONG OUTCOME: row:axe refused by the Training page: the trainer "
               "knows it no better than the player, gold 1000 to 1000 (generation 2, pointer 254 57)\n"));
    /* a price paid that is not the row's: WRONG OUTCOME */
    trainer(AW_AD_PAGE_TRAINING,1000,0);w.overcharge=5;
    assert(run_words(r,"guided row:axe")==AW_AD_WRONG_OUTCOME && w.gold==695);
    assert(has("WRONG OUTCOME: row:axe: 305 gold paid, the row's price is 300 (gold 1000 to 695)"));
    /* a training the window records as done must be the original's (trainingwindow.cpp 194, 222-223): the base skill
     * exactly one up and two hours passed (up to v0.0.76-dev4 the lines printed both and the step passed whatever they
     * were); each other outcome is WRONG OUTCOME with its numbers */
    trainer(AW_AD_PAGE_TRAINING,1000,0);w.lie=1;w.raise=0;w.rested=2.0f;
    assert(run_words(r,"guided row:axe")==AW_AD_WRONG_OUTCOME && w.gold==700 && w.skill==30 && !w.open);
    assert(has("Autodialogue: done: FAILED step 1/1 row:axe: WRONG OUTCOME: row:axe trained, the skill 30 to 30: the original "
               "raises it by one (gold 1000 to 700) (generation 2, pointer 254 57)\n"));
    trainer(AW_AD_PAGE_TRAINING,1000,0);w.lie=1;w.raise=2;w.rested=2.0f;
    assert(run_words(r,"guided row:axe")==AW_AD_WRONG_OUTCOME && w.skill==32);
    assert(has("WRONG OUTCOME: row:axe trained, the skill 30 to 32: the original raises it by one (gold 1000 to 700)"));
    /* the hours: none passed (TRAINING-TRAVEL-HOURS-NO-REST-75 as it was before v0.0.75-dev3: only the clock, or not
     * even that), one, and either side of the 0.01 allowed around two */
    trainer(AW_AD_PAGE_TRAINING,1000,0);w.lie=1;w.raise=1;w.rested=0.0f;
    assert(run_words(r,"guided row:axe")==AW_AD_WRONG_OUTCOME && w.skill==31 && w.gold==700);
    assert(has("Autodialogue: done: FAILED step 1/1 row:axe: WRONG OUTCOME: row:axe trained, 0.00 hours passed: the original "
               "passes 2 (hours 100.00 to 100.00) (generation 2, pointer 254 57)\n"));
    trainer(AW_AD_PAGE_TRAINING,1000,0);w.lie=1;w.raise=1;w.rested=1.0f;
    assert(run_words(r,"guided row:axe")==AW_AD_WRONG_OUTCOME);
    assert(has("WRONG OUTCOME: row:axe trained, 1.00 hours passed: the original passes 2 (hours 100.00 to 101.00)"));
    trainer(AW_AD_PAGE_TRAINING,1000,0);w.lie=1;w.raise=1;w.rested=2.02f;
    assert(run_words(r,"guided row:axe")==AW_AD_WRONG_OUTCOME);
    assert(has("WRONG OUTCOME: row:axe trained, 2.02 hours passed: the original passes 2 (hours 100.00 to 102.02)"));
    trainer(AW_AD_PAGE_TRAINING,1000,0);w.lie=1;w.raise=1;w.rested=1.98f;
    assert(run_words(r,"guided row:axe")==AW_AD_WRONG_OUTCOME);
    assert(has("WRONG OUTCOME: row:axe trained, 1.98 hours passed: the original passes 2 (hours 100.00 to 101.98)"));
    trainer(AW_AD_PAGE_TRAINING,1000,0);w.lie=1;w.raise=1;w.rested=2.005f;
    assert(run_words(r,"guided row:axe")==AW_AD_OK);
    assert(has("OK: trained \"Axe - 300gp\": skill 30 to 31, gold 1000 to 700 (300 paid), 2.0 hours passed"));
    trainer(AW_AD_PAGE_TRAINING,1000,0);w.lie=1;w.raise=1;w.rested=1.995f;
    assert(run_words(r,"guided row:axe")==AW_AD_OK);
    /* the game's clock not running before the training: its hours are not measured, never a pass */
    trainer(AW_AD_PAGE_TRAINING,1000,0);w.no_clock=1;
    assert(run_words(r,"guided row:axe")==AW_AD_WRONG_OUTCOME && w.skill==31 && w.gold==700);
    assert(has("Autodialogue: done: FAILED step 1/1 row:axe: WRONG OUTCOME: row:axe trained, its hours not measured: the "
               "game's clock was not running before it (hours 0.0 to 11.0) (generation 2, pointer 254 57)\n"));
    /* a spell bought and a piece mended pass no skill or hours check (the window records neither) */
    trainer(AW_AD_PAGE_SPELLS,500,0);w.lie=1;w.raise=0;w.rested=0.0f;
    assert(run_words(r,"guided row:shield")==AW_AD_OK && w.gold==470);
    /* a spell bought as the original's (spellbuyingwindow.cpp 129, 188, 191-193): the price into the speaker's trading
     * gold, the spell not the player's before and his after (the row step's first form judged it by the player's gold
     * only, so each case below passed); every other outcome is WRONG OUTCOME with the numbers and the spell's id */
    trainer(AW_AD_PAGE_SPELLS,500,0);w.pool_short=30;
    assert(run_words(r,"guided row:shield")==AW_AD_WRONG_OUTCOME && w.gold==470 && w.pool==1000);
    assert(has("Autodialogue: done: FAILED step 1/1 row:shield: WRONG OUTCOME: row:shield bought shield: the speaker's gold "
               "1000 to 1000 (0): the original gives it the row's price 30 (gold 500 to 470) (generation 2, pointer 254 73)\n"));
    trainer(AW_AD_PAGE_SPELLS,500,0);w.pool_short=1;   /* one short of the price, and one over it */
    assert(run_words(r,"guided row:shield")==AW_AD_WRONG_OUTCOME);
    assert(has("WRONG OUTCOME: row:shield bought shield: the speaker's gold 1000 to 1029 (29): the original gives it the row's "
               "price 30 (gold 500 to 470)"));
    trainer(AW_AD_PAGE_SPELLS,500,0);w.pool_short=-1;
    assert(run_words(r,"guided row:shield")==AW_AD_WRONG_OUTCOME);
    assert(has("the speaker's gold 1000 to 1031 (31): the original gives it the row's price 30"));
    trainer(AW_AD_PAGE_SPELLS,500,0);w.known_already=1;
    assert(run_words(r,"guided row:shield")==AW_AD_WRONG_OUTCOME && w.gold==470);
    assert(has("WRONG OUTCOME: row:shield: the spell shield was the player's before it: the original's page lists none he "
               "knows (gold 500 to 470)"));
    trainer(AW_AD_PAGE_SPELLS,500,0);w.spell_lost=1;
    assert(run_words(r,"guided row:shield")==AW_AD_WRONG_OUTCOME && w.gold==470);
    assert(has("WRONG OUTCOME: row:shield: the spell shield is not among the player's spells after it: the original adds it "
               "(gold 500 to 470)"));
    trainer(AW_AD_PAGE_SPELLS,500,0);w.overcharge=5;   /* a price not the row's, on the Spells page */
    assert(run_words(r,"guided row:shield")==AW_AD_WRONG_OUTCOME && w.gold==465);
    assert(has("WRONG OUTCOME: row:shield: 35 gold paid, the row's price is 30 (gold 500 to 465)"));
    trainer(AW_AD_PAGE_SPELLS,500,0);w.unread=1;      /* the window read none of it: not measured, never a pass */
    assert(run_words(r,"guided row:shield")==AW_AD_WRONG_OUTCOME && w.gold==470);
    assert(has("WRONG OUTCOME: row:shield bought, not measured: the window read no spell or whether the player knew it "
               "(spell \"\", the speaker's gold -1 to -1)"));
    /* a piece mended as the original's (merchantrepair.cpp 60-67, 156-157, 165-167): the price into the speaker's
     * trading gold, the same piece below its maximum before and at it after; else WRONG OUTCOME with the condition before,
     * after and the maximum */
    trainer(AW_AD_PAGE_REPAIR,100,0);w.pool_short=12;
    assert(run_words(r,"guided row:iron_war_axe")==AW_AD_WRONG_OUTCOME && w.gold==88 && w.pool==1000);
    assert(has("Autodialogue: done: FAILED step 1/1 row:iron war axe: WRONG OUTCOME: row:iron war axe mended iron war axe: the "
               "speaker's gold 1000 to 1000 (0): the original gives it the row's price 12 (gold 100 to 88) (generation 2, pointer "
               "254 57)\n"));
    trainer(AW_AD_PAGE_REPAIR,100,0);w.mend_short=1;  /* one point short of the maximum, one over it */
    assert(run_words(r,"guided row:iron_war_axe")==AW_AD_WRONG_OUTCOME && w.gold==88);
    assert(has("WRONG OUTCOME: row:iron war axe: the piece iron war axe (worn in slot 16) condition 450 to 899: the original "
               "sets it to its maximum 900"));
    trainer(AW_AD_PAGE_REPAIR,100,0);w.mend_short=-1;
    assert(run_words(r,"guided row:iron_war_axe")==AW_AD_WRONG_OUTCOME);
    assert(has("the piece iron war axe (worn in slot 16) condition 450 to 901: the original sets it to its maximum 900"));
    trainer(AW_AD_PAGE_REPAIR,100,0);w.mend_short=180;
    assert(run_words(r,"guided row:chitin_cuirass")==AW_AD_WRONG_OUTCOME && w.gold==60);
    assert(has("WRONG OUTCOME: row:chitin cuirass: the piece chitin cuirass (the kind's plain copies) condition 120 to 120: the "
               "original sets it to its maximum 300"));
    trainer(AW_AD_PAGE_REPAIR,100,0);w.full_before=1;
    assert(run_words(r,"guided row:iron_war_axe")==AW_AD_WRONG_OUTCOME && w.gold==88);
    assert(has("WRONG OUTCOME: row:iron war axe: the piece iron war axe (worn in slot 16) at its maximum before it, condition "
               "900 of 900: the original lists only a piece below it"));
    trainer(AW_AD_PAGE_REPAIR,100,0);w.piece_gone=1;
    assert(run_words(r,"guided row:iron_war_axe")==AW_AD_WRONG_OUTCOME && w.gold==88);
    assert(has("WRONG OUTCOME: row:iron war axe: the piece iron war axe (worn in slot 16) gone after it, condition 450 of 900 "
               "before"));
    trainer(AW_AD_PAGE_REPAIR,100,0);w.overcharge=5;
    assert(run_words(r,"guided row:iron_war_axe")==AW_AD_WRONG_OUTCOME && w.gold==83);
    assert(has("WRONG OUTCOME: row:iron war axe: 17 gold paid, the row's price is 12 (gold 100 to 83)"));
    trainer(AW_AD_PAGE_REPAIR,100,0);w.unread=1;
    assert(run_words(r,"guided row:iron_war_axe")==AW_AD_WRONG_OUTCOME && w.gold==88);
    assert(has("WRONG OUTCOME: row:iron war axe mended, not measured: the window read no piece or its condition (piece \"\", "
               "the speaker's gold -1 to -1)"));
    /* the page's Back and a training are judged as before when the window read none of it */
    trainer(AW_AD_PAGE_SPELLS,500,0);w.unread=1;
    assert(run_words(r,"guided row:back")==AW_AD_OK && !w.rowpage);
    trainer(AW_AD_PAGE_TRAINING,1000,0);w.unread=1;
    assert(run_words(r,"guided row:axe")==AW_AD_OK && w.skill==31);
    /* a row the player cannot pay for is greyed: TARGET NOT FOUND, nothing clicked */
    trainer(AW_AD_PAGE_TRAINING,250,0);
    assert(run_words(r,"guided row:blunt_weapon")==AW_AD_NOT_FOUND && w.nacts==0 && w.picked==0);
    assert(has("Autodialogue: done: FAILED step 1/1 row:blunt weapon: TARGET NOT FOUND: expected row:blunt weapon, shown but "
               "greyed: \"Blunt Weapon - 450gp\" costs more than the player's gold (generation 1, pointer 160 100)\n"));
    /* a row the page does not offer; no such page open (the topics, or the Persuasion page, whose rows persuade: steps
     * click) */
    trainer(AW_AD_PAGE_TRAINING,1000,0);
    assert(run_words(r,"guided row:alchemy")==AW_AD_NOT_FOUND && w.nacts==0);
    assert(has("TARGET NOT FOUND: expected row:alchemy, not among the Training page's rows (lit: nothing)"));
    fargoth();
    assert(run_words(r,"guided row:axe")==AW_AD_NOT_FOUND && w.nacts==0);
    assert(has("TARGET NOT FOUND: expected row:axe, the conversation shows no Training, Spells or Repair page (it shows "
               "topics)"));
    persuader(40,0,0);w.page=1;persuasion_list();
    assert(run_words(r,"guided row:admire")==AW_AD_NOT_FOUND && w.persuaded==0);
    assert(has("the conversation shows no Training, Spells or Repair page (it shows Persuasion)"));
    /* the window's hover names another row, or none: HOVER FAILED, nothing pressed */
    trainer(AW_AD_PAGE_TRAINING,1000,0);w.hover_lie=1;
    assert(run_words(r,"guided row:axe")==AW_AD_HOVER_FAILED && w.picked==0 && w.nacts==1);
    assert(has("Autodialogue: done: FAILED step 1/1 row:axe: HOVER FAILED: expected row:axe, the window's hover: list row 1 "
               "Blunt Weapon - 450gp (generation 1, pointer 254 57)\n"));
    trainer(AW_AD_PAGE_TRAINING,1000,0);w.hover_lie=2;
    assert(run_words(r,"guided row:axe")==AW_AD_HOVER_FAILED && w.picked==0);
    assert(has("HOVER FAILED: expected row:axe, the window's hover names no list row"));
    /* the click picks another row, or none: WRONG SELECTION */
    trainer(AW_AD_PAGE_TRAINING,1000,0);w.swap=1;
    assert(run_words(r,"guided row:axe")==AW_AD_WRONG_SELECTION && w.picked==1 && w.gold==550);
    assert(has("WRONG SELECTION: expected row:axe, the row \"Blunt Weapon - 450gp\" was picked"));
    trainer(AW_AD_PAGE_TRAINING,1000,0);w.dead_click=1;
    assert(run_words(r,"guided row:axe")==AW_AD_WRONG_SELECTION && w.picked==0 && w.gold==1000);
    assert(has("WRONG SELECTION: expected row:axe, the click picked no row (lit: row:axe - 300gp)"));
}

static void console_stop_report(aw_ad_run_t *r){
    aw_ad_args_t a;char *v[3],why[96],out[AW_AD_OUT];int i;
    /* the console over the window: the run waits, said once, and goes on when it closes */
    fargoth();w.input=0;
    v[0]="guided";v[1]="ring";v[2]="goodbye";assert(AW_AdArgs(3,v,&a,why,sizeof(why)));
    log_text[0]=0;AW_AdStart(r,&a,now,out,sizeof(out));
    for(i=0;i<10;i++)frame(r);
    assert(r->on && w.nacts==0);
    {const char *p=strstr(log_text,"Autodialogue: waits: the console or a box is over the conversation\n");
     assert(p && !strstr(p+20,"waits:"));}
    AW_AdStatus(r,now,out,sizeof(out));
    assert(strstr(out,"Autodialogue: guided, step 1/2 topic:ring, begin phase"));
    w.input=1;
    for(i=0;i<3;i++)frame(r);   /* move, press, release */
    assert(r->on && r->held==0 && w.nacts==3);
    frame(r);frame(r);          /* ring answered, Goodbye aimed */
    assert(r->on && w.nacts==4 && r->done==1);
    frame(r);                   /* Goodbye lit: pressed */
    assert(r->held==1);
    /* stop while the button is held: the engine is told to release it */
    assert(AW_AdStop(r,out,sizeof(out))==1 && !r->on && r->result==AW_AD_STOPPED);
    assert(strstr(out,"Autodialogue: done: STOPPED at step 2/2 button:goodbye: stopped by dbg autodialogue stop in its pressed phase"));
    assert(AW_AdStop(r,out,sizeof(out))==0 && !out[0]);
    AW_AdReport(r,out,sizeof(out));
    assert(strstr(out,"Autodialogue report: guided with Fargoth, 2 of 2 steps\n"));
    assert(strstr(out,"Autodialogue report 1 topic:ring: OK at 254 105: topic \"ring\", INFO entry 22579\n"));
    assert(strstr(out,"Autodialogue report 2 button:goodbye: STOPPED at -1 -1"));
    AW_AdStatus(r,now,out,sizeof(out));
    assert(strstr(out,"Autodialogue: no run going; the last: Autodialogue: done: STOPPED"));
    AW_AdStatus(NULL,now,out,sizeof(out));assert(strstr(out,"no run yet"));
    AW_AdReport(NULL,out,sizeof(out));assert(strstr(out,"no run yet"));
}

int main(void){
    static aw_ad_run_t r;
    words();
    guided(&r);
    failures(&r);
    stale(&r);
    scrolled(&r);
    explore_branch(&r);
    talk(&r);
    services(&r);
    persuasion(&r);
    rows(&r);
    console_stop_report(&r);
    printf("autodialogue rules: ok\n");
    return 0;
}
