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
 * a service the speaker does not offer, a service row scrolled to). Runs in milliseconds. */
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
    if(!strcmp(t->idk,"service")){   /* aw_dialwin.c ask: the service chosen (AW_DialServed); Travel closes the window */
        w.served++;strcpy(w.served_name,t->label);w.served_refused=w.refuse;w.served_entry=w.refuse?60001:-1;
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
/* one frame: the report, the run's frame, then what it asked for */
static int frame(aw_ad_run_t *r){
    aw_ad_seen_t s;aw_ad_act_t a;char out[AW_AD_OUT];int on;
    draw();
    memset(&s,0,sizeof(s));
    s.open=w.open;s.input=w.input;s.interact=w.interact;s.screen=w.open?&scr:NULL;s.mark=w.open?w.mark:0;
    s.px=w.px;s.py=w.py;s.asked=w.asked;s.asked_choice=w.asked_choice;s.asked_entry=w.asked_entry;
    strcpy(s.asked_topic,w.asked_topic);s.now=now;
    s.served=w.served;s.served_refused=w.served_refused;s.served_entry=w.served_entry;strcpy(s.served_name,w.served_name);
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
    assert(refused("guided service:","expected topic:NAME, link:NAME, choice:N, service:NAME or goodbye"));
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
    console_stop_report(&r);
    printf("autodialogue rules: ok\n");
    return 0;
}
