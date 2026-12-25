/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_autodial_rules.c: dbg autodialogue's rules (aw_autodial.h; DBG-AUTODIALOGUE-73): its words, a target found by
 * its id in the window's report (a row step's row by its name, AUTODIAL-NO-SERVICE-ROW-STEP-76), one step's frames and
 * their checks, the lines. No engine dependencies: the screen
 * report's id rule (aw_screen_rules.c AW_ScreenId) is the only other code it calls (tests/aga_autodial_test.c). */
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_autodial.h"

static const char *results[AW_AD_RESULTS]={"OK","TARGET NOT FOUND","HOVER FAILED","WRONG SELECTION","WRONG OUTCOME",
                                            "NOT OPENED","STOPPED"};
const char *AW_AdResultName(int result){return result>=0 && result<AW_AD_RESULTS?results[result]:"?";}

/* a run's phases, one frame each from FIND to RELEASED */
enum {PH_TALK,PH_OPENING,PH_BEGIN,PH_FIND,PH_HOVER,PH_PRESSED,PH_RELEASED,PH_END};
static const char *phases[]={"talk","opening","begin","find","hover","pressed","released","end"};
static const char *modes[]={"none","guided","explore","branch","status","stop","report"};

static int lower(int c){return c>='A' && c<='Z'?c-'A'+'a':c;}
static int same_word(const char *a,const char *b){
    for(;*a && *b;a++,b++)if(lower((unsigned char)*a)!=lower((unsigned char)*b))return 0;
    return !*a && !*b;
}
/* two names alike but for case and runs of spaces (a topic's name against the row's label) */
static int same_name(const char *a,const char *b){
    char x[AW_SCREEN_ID],y[AW_SCREEN_ID];
    AW_ScreenId(x,sizeof(x),"",a);AW_ScreenId(y,sizeof(y),"",b);
    return !strcmp(x,y);
}
static void copy(char *out,int capacity,const char *s){
    int n=0;
    if(capacity<=0)return;
    if(s)for(;s[n] && n<capacity-1;n++)out[n]=s[n];
    out[n]=0;
}
/* one line appended to OUT, with its line end (cut to fit) */
static void add(char *out,int capacity,const char *fmt,...){
    int n=(int)strlen(out);va_list ap;
    if(capacity-n<2)return;
    va_start(ap,fmt);vsnprintf(out+n,(size_t)(capacity-n-1),fmt,ap);va_end(ap);
    n=(int)strlen(out);out[n]='\n';out[n+1]=0;
}
static int digits(const char *s){
    if(!*s)return 0;
    for(;*s;s++)if(*s<'0' || *s>'9')return 0;
    return 1;
}
/* the step kinds a word may name */
#define STEP_KINDS "topic:NAME, link:NAME, choice:N, service:NAME, row:NAME, persuade:ACTION or goodbye"

/* ---- the persuasion step (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): its words and the window's rows ---- */
static const char *const persuade_names[AW_AD_PERSUADE_KINDS]={"admire","intimidate","taunt","bribe10","bribe100",
                                                               "bribe1000"};
/* the game's own words for the rows (sAdmire ... sBribe1000Gold, sBack, sPersuasion), when the window gives none */
static const char *const persuade_words[AW_AD_PERSUADE_ROWS]={"Admire","Intimidate","Taunt","Bribe 10 Gold",
                                                              "Bribe 100 Gold","Bribe 1000 Gold","Back","Persuasion"};
static const int persuade_gold[AW_AD_PERSUADE_KINDS]={0,0,0,10,100,1000};
#define TAUNT 2                     /* the one action whose goal is a disposition at or below it */
/* an action by its name, without case or blanks (bribe_10 is bribe10), -1 none */
static int persuade_kind(const char *name){
    char x[24];int i,n=0;
    for(i=0;name[i] && n<(int)sizeof(x)-1;i++)if(name[i]!=' ')x[n++]=(char)lower((unsigned char)name[i]);
    x[n]=0;
    for(i=0;i<AW_AD_PERSUADE_KINDS;i++)if(!strcmp(x,persuade_names[i]))return i;
    return -1;
}
/* a persuasion step's words after it: until N (a disposition 0..100) and max N (tries 1..AW_AD_PERSUADE_MAX), each at
 * most once, in either order; the words taken, or -1 with the reason in WHY */
static int persuade_words_after(int argc,char **argv,int i,aw_ad_step_t *p,char *why,int capacity){
    int taken=0,max=-1,until;long v;
    while(i+1+taken<argc && (same_word(argv[i+1+taken],"until") || same_word(argv[i+1+taken],"max"))){
        until=same_word(argv[i+1+taken],"until");
        if(i+2+taken>=argc || !digits(argv[i+2+taken]) || strlen(argv[i+2+taken])>3 ||
           (v=atol(argv[i+2+taken]),until?(v>100):(v<1 || v>AW_AD_PERSUADE_MAX))){
            if(until)snprintf(why,(size_t)capacity,"%s: until takes a disposition from 0 to 100",p->id);
            else snprintf(why,(size_t)capacity,"%s: max takes a number of tries from 1 to %d",p->id,AW_AD_PERSUADE_MAX);
            return -1;
        }
        if(until?p->until>=0:max>=0){snprintf(why,(size_t)capacity,"%s: %s given twice",p->id,until?"until":"max");return -1;}
        if(until)p->until=(int)v;else max=(int)v;
        taken+=2;
    }
    p->tries=max>=0?max:p->until>=0?AW_AD_PERSUADE_TRIES:1;
    return taken;
}

int AW_AdStep(const char *word,aw_ad_step_t *s,char *why,int capacity){
    char body[AW_SCREEN_ID],kind[16],name[AW_SCREEN_ID];const char *eq,*colon;int n,i;
    memset(s,0,sizeof(*s));s->entry=-1;s->until=-1;
    eq=strrchr(word,'=');
    n=eq?(int)(eq-word):(int)strlen(word);
    if(n<=0 || n>=(int)sizeof(body)){snprintf(why,(size_t)capacity,"%s: expected " STEP_KINDS,word);return 0;}
    memcpy(body,word,(size_t)n);body[n]=0;
    if(eq){
        if(!digits(eq+1) || strlen(eq+1)>9){snprintf(why,(size_t)capacity,"%s: the INFO entry after = must be a number",word);return 0;}
        s->entry=atol(eq+1);
    }
    colon=strchr(body,':');
    if(!colon){
        if(same_word(body,"goodbye")){copy(kind,sizeof(kind),"button");copy(name,sizeof(name),"goodbye");}
        else{copy(kind,sizeof(kind),"topic");copy(name,sizeof(name),body);}
    }else{
        n=(int)(colon-body);
        if(n>=(int)sizeof(kind))n=(int)sizeof(kind)-1;
        memcpy(kind,body,(size_t)n);kind[n]=0;
        copy(name,sizeof(name),colon+1);
        for(i=0;kind[i];i++)kind[i]=(char)lower((unsigned char)kind[i]);
    }
    for(i=0;name[i];i++)if(name[i]=='_')name[i]=' ';   /* a name's spaces, written as '_' in a command */
    if(!name[0] || (strcmp(kind,"topic") && strcmp(kind,"link") && strcmp(kind,"choice") && strcmp(kind,"service") &&
                    strcmp(kind,"row") && strcmp(kind,"persuade") && !(!strcmp(kind,"button") && same_word(name,"goodbye")))){
        snprintf(why,(size_t)capacity,"%s: expected " STEP_KINDS,word);return 0;
    }
    /* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a persuasion's outcome is the game's roll, never an answer given beforehand */
    if(!strcmp(kind,"persuade")){
        int k=persuade_kind(name);
        if(k<0){snprintf(why,(size_t)capacity,"%s: expected persuade:admire, intimidate, taunt, bribe10, bribe100 or bribe1000",
                         word);return 0;}
        if(eq){snprintf(why,(size_t)capacity,"%s: a persuasion has no answer to check (the roll decides it)",word);return 0;}
        s->persuade=k+1;s->tries=1;
        AW_ScreenId(s->id,sizeof(s->id),kind,persuade_names[k]);
        return 1;
    }
    if(!strcmp(kind,"choice") && (!digits(name) || atoi(name)<1 || atoi(name)>99)){
        snprintf(why,(size_t)capacity,"%s: a Choice row is a number from 1",word);return 0;
    }
    if(!strcmp(kind,"button") && eq){snprintf(why,(size_t)capacity,"%s: Goodbye has no answer to check",word);return 0;}
    /* DBG-TRAVEL-SERVICE-75: a service row's outcome is the service chosen, never an answer */
    if(!strcmp(kind,"service") && eq){snprintf(why,(size_t)capacity,"%s: a service has no answer to check",word);return 0;}
    /* AUTODIAL-NO-SERVICE-ROW-STEP-76: a row's outcome is the page's own training, sale or repair, never an answer */
    if(!strcmp(kind,"row")){
        if(eq){snprintf(why,(size_t)capacity,"%s: a row has no answer to check",word);return 0;}
        s->row=1;
    }
    AW_ScreenId(s->id,sizeof(s->id),kind,name);
    return 1;
}

int AW_AdArgs(int argc,char **argv,aw_ad_args_t *a,char *why,int capacity){
    int i=0,n;
    memset(a,0,sizeof(*a));
    if(argc<1){snprintf(why,(size_t)capacity,"expected guided STEP ..., explore, branch, status, stop or report");return 0;}
    for(n=AW_AD_STATUS;n<=AW_AD_REPORT;n++)if(same_word(argv[0],modes[n])){
        if(argc>1){snprintf(why,(size_t)capacity,"%s takes no other words",modes[n]);return 0;}
        a->mode=n;return 1;
    }
    if(same_word(argv[0],"id")){   /* dbg interact's words, up to the form's word */
        for(i=1;i<argc && !same_word(argv[i],"guided") && !same_word(argv[i],"explore") && !same_word(argv[i],"branch");i++){
            const char *w=argv[i];
            if(strchr(w,';') || strchr(w,'"') || strchr(w,'\n') ||
               strlen(a->words)+strlen(w)+2>sizeof(a->words)){
                snprintf(why,(size_t)capacity,"id: %s: not a word dbg interact takes",w);return 0;
            }
            if(a->words[0])strcat(a->words," ");
            strcat(a->words,w);
        }
        if(!a->words[0]){snprintf(why,(size_t)capacity,"id: expected the speaker's record id (or ref REFERENCE) and how to get there");return 0;}
        if(i>=argc){snprintf(why,(size_t)capacity,"id %s: expected guided, explore or branch after it",a->words);return 0;}
    }
    for(n=AW_AD_GUIDED;n<=AW_AD_BRANCH;n++)if(same_word(argv[i],modes[n]))a->mode=n;
    if(!a->mode){snprintf(why,(size_t)capacity,"%s: expected guided, explore, branch, id, status, stop or report",argv[i]);return 0;}
    if(a->mode!=AW_AD_GUIDED){
        if(i+1<argc){snprintf(why,(size_t)capacity,"%s takes no steps (guided does)",modes[a->mode]);return 0;}
        return 1;
    }
    for(i++;i<argc;i++){
        if(a->steps>=AW_AD_STEPS){snprintf(why,(size_t)capacity,"at most %d steps",AW_AD_STEPS);return 0;}
        if(!AW_AdStep(argv[i],&a->step[a->steps],why,capacity))return 0;
        if(a->step[a->steps].persuade){   /* its until and max: the words right after it */
            if((n=persuade_words_after(argc,argv,i,&a->step[a->steps],why,capacity))<0)return 0;
            i+=n;
        }
        a->steps++;
    }
    if(!a->steps){snprintf(why,(size_t)capacity,"guided: expected the steps (topic:NAME, link:NAME, choice:N, service:NAME, "
                           "row:NAME, persuade:ACTION, goodbye)");return 0;}
    return 1;
}

int AW_AdFind(const aw_screen_t *s,const char *id){
    int i;
    if(!s)return -1;
    for(i=0;i<s->targets;i++)if(!strcmp(s->target[i].win,AW_AD_WIN) && !strcmp(s->target[i].id,id))return i;
    return -1;
}
int AW_AdLit(const aw_screen_t *s){
    int i;
    if(!s)return -1;
    for(i=0;i<s->targets;i++)if(!strcmp(s->target[i].win,AW_AD_WIN) && s->target[i].hover)return i;
    return -1;
}
static const char *lit_id(const aw_screen_t *s){int i=AW_AdLit(s);return i<0?"nothing":s->target[i].id;}
static int starts(const char *s,const char *prefix){return !strncmp(s,prefix,strlen(prefix));}
/* ---- the row step (AUTODIAL-NO-SERVICE-ROW-STEP-76): a row of the Training, Spells or Repair page by its name ---- */
static const char *const page_names[]={"other","topics","Persuasion","Training","Spells","Repair"};
static const char *page_name(int page){return page>=0 && page<=AW_AD_PAGE_REPAIR?page_names[page]:"other";}
static int row_page(int page){return page==AW_AD_PAGE_TRAINING || page==AW_AD_PAGE_SPELLS || page==AW_AD_PAGE_REPAIR;}
/* a row's name as a step names it: its label up to its price, the last " - " ("Axe" of "Axe - 450gp"; "Back") */
static void row_name(char *out,int capacity,const char *label){
    const char *cut=NULL,*p=label;int n;
    if(capacity<=0)return;
    while((p=strstr(p," - "))!=NULL){cut=p;p++;}
    n=cut?(int)(cut-label):(int)strlen(label);
    if(n>capacity-1)n=capacity-1;
    memcpy(out,label,(size_t)n);out[n]=0;
}
/* the page's row the step names (ID "row:NAME"): its index among the window's targets, the first of that name; -1 none */
static int find_row(const aw_screen_t *s,const char *id){
    char name[AW_SCREEN_ID];int i;
    if(!s || !starts(id,"row:"))return -1;
    for(i=0;i<s->targets;i++){
        if(strcmp(s->target[i].win,AW_AD_WIN) || !starts(s->target[i].id,"row:"))continue;
        row_name(name,sizeof(name),s->target[i].label);
        if(same_name(name,id+4))return i;
    }
    return -1;
}
/* the Choice rows shown, one line each, and their count */
static int choices(const aw_screen_t *s,char *out,int capacity,const char *head){
    int i,n=0;const aw_screen_target_t *t;
    for(i=0;s && i<s->targets;i++){
        t=&s->target[i];
        if(strcmp(t->win,AW_AD_WIN) || !starts(t->id,"choice:"))continue;
        add(out,capacity,"%s %s \"%s\" at %d %d %d %d",head,t->id,t->label,t->rect[0],t->rect[1],t->rect[2],t->rect[3]);
        n++;
    }
    return n;
}

static void phase(aw_ad_run_t *r,int p,double now){r->phase=p;r->phase_at=now;}
static int total(const aw_ad_run_t *r){return r->a.steps;}
static const char *step_id(const aw_ad_run_t *r){return r->at<r->a.steps?r->a.step[r->at].id:"-";}
/* what the run aims at now: the step's target (a persuasion step's: its row, aw_ad_run_t aim), or the topic list's bar
 * while that row is looked for */
static const char *aim_id(const aw_ad_run_t *r){return r->scrolling?AW_AD_LIST_BAR:r->aim;}
static const char *plural(int n){return n==1?"":"s";}
static int persuading(const aw_ad_run_t *r){return r->at<r->a.steps && r->a.step[r->at].persuade>0;}
static int row_step(const aw_ad_run_t *r){return r->at<r->a.steps && r->a.step[r->at].row;}
/* the step as its lines name it: its id, and a persuasion step's row after it when it aims at one */
static const char *tag(aw_ad_run_t *r){
    if(!persuading(r) || !r->aim[0] || !strcmp(r->aim,step_id(r)))return step_id(r);
    snprintf(r->tag,sizeof(r->tag),"%s (%s)",step_id(r),r->aim);
    return r->tag;
}
/* the run's end: RESULT, its line (OK, or the first failure with the step, what was expected, the generation and the
 * pointer) into OUT and kept for report */
static int end(aw_ad_run_t *r,const aw_ad_seen_t *s,int result,char *out,int capacity,const char *fmt,...){
    char detail[400];va_list ap;
    detail[0]=0;
    if(fmt){va_start(ap,fmt);vsnprintf(detail,sizeof(detail),fmt,ap);va_end(ap);}
    r->on=0;r->result=result;r->phase=PH_END;
    if(result==AW_AD_OK)
        snprintf(r->last,sizeof(r->last),"Autodialogue: done: OK (%s%s%s)",detail,r->speaker[0]?", ":"",r->speaker);
    else{
        if(r->at<AW_AD_STEPS && r->at>=r->done){   /* the failed step in the record too */
            aw_ad_record_t *k=&r->rec[r->at];
            memset(k,0,sizeof(*k));copy(k->id,sizeof(k->id),step_id(r));
            k->result=result;k->x=s?s->px:-1;k->y=s?s->py:-1;k->gen=r->gen;k->entry=-1;
            if(r->at<total(r))r->done=r->at+1;
        }
        if(result==AW_AD_STOPPED && !total(r))snprintf(r->last,sizeof(r->last),"Autodialogue: done: STOPPED: %s",detail);
        else if(result==AW_AD_STOPPED)
            snprintf(r->last,sizeof(r->last),"Autodialogue: done: STOPPED at step %d/%d %s: %s",r->at+1,total(r),step_id(r),
                     detail);
        else if(!total(r) || result==AW_AD_NOT_OPENED)   /* before the first step */
            snprintf(r->last,sizeof(r->last),"Autodialogue: done: FAILED: %s: %s",AW_AdResultName(result),detail);
        else snprintf(r->last,sizeof(r->last),"Autodialogue: done: FAILED step %d/%d %s: %s: %s (generation %lu, pointer %d %d)",
                      r->at+1,total(r),step_id(r),AW_AdResultName(result),detail,r->gen,s?s->px:-1,s?s->py:-1);
    }
    add(out,capacity,"%s",r->last);
    return 0;
}

/* AUTODIAL-TOPIC-BELOW-LIST-NOT-FOUND-74: a guided step's topic row is not drawn (the list draws only its first rows):
 * the list's scroll bar is clicked at an arrow end, a line a click, as a player does, and the rows read again after
 * each click (PH_FIND), down to the list's end, then up to its start. No bar, or nothing to scroll: the whole list is
 * drawn, and the topic is not in it. */
static int scroll_list(aw_ad_run_t *r,const aw_ad_seen_t *s,aw_ad_act_t *act,char *out,int capacity){
    const aw_screen_target_t *t;int i=AW_AdFind(s->screen,AW_AD_LIST_BAR);
    if(i<0 || !s->screen->target[i].on){
        if(!r->scroll_dir)
            return end(r,s,AW_AD_NOT_FOUND,out,capacity,"expected %s, not in the conversation's targets (lit: %s)",r->aim,
                       lit_id(s->screen));
        return end(r,s,AW_AD_NOT_FOUND,out,capacity,"expected %s, the topic list's bar is gone after %d click%s on it",
                   r->aim,r->scrolls,plural(r->scrolls));
    }
    if(r->scrolls>=AW_AD_SCROLLS)
        return end(r,s,AW_AD_NOT_FOUND,out,capacity,"expected %s, not drawn after %d clicks on %s, the list still moving",
                   r->aim,r->scrolls,AW_AD_LIST_BAR);
    if(!r->scroll_dir){
        r->scroll_dir=1;
        add(out,capacity,"Autodialogue step %d/%d %s: not among the %s rows drawn: the list scrolled down by %s, a line a click",
            r->at+1,total(r),tag(r),row_step(r)?"page's":"topic",AW_AD_LIST_BAR);
    }
    t=&s->screen->target[i];
    r->scrolling=1;r->want=*t;r->gen_read=r->gen;
    r->tx=t->rect[0]+t->rect[2]/2;
    r->ty=r->scroll_dir>0?t->rect[1]+t->rect[3]-1-AW_AD_ARROW_IN:t->rect[1]+AW_AD_ARROW_IN;
    act->kind=AW_AD_ACT_MOVE;act->dx=r->tx-s->px;act->dy=r->ty-s->py;
    phase(r,PH_HOVER,s->now);
    return 1;
}

/* ---- the persuasion step (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75) ----
 * Its stages: P_DECIDE reads the window (the goal, the try limit, which row to click), P_OPEN clicks the list's
 * Persuasion entry, P_TRY the action's row, P_BACK the page's Back at the end. Each click is a target's click as for
 * any other step (PH_FIND to PH_RELEASED); the window's own persuasion decides each try. */
enum {P_NONE,P_DECIDE,P_OPEN,P_TRY,P_BACK};
#define DO_FIND 2                   /* persuade_find: aim at r->aim as any step does */
static const char *persuade_label(const aw_ad_seen_t *s,int row){
    return s->persuade_label[row] && s->persuade_label[row][0]?s->persuade_label[row]:persuade_words[row];
}
/* a persuasion row's id in the window's report: the list's Persuasion entry is a service row, the page's rows rows */
static void persuade_row(char *id,int capacity,const aw_ad_seen_t *s,int row){
    AW_ScreenId(id,capacity,row==AW_AD_PERSUADE_ENTRY?"service":"row",persuade_label(s,row));
}
static int goal_met(const aw_ad_step_t *p,int disposition){
    return p->until>=0 && disposition>=0 && (p->persuade-1==TAUNT?disposition<=p->until:disposition>=p->until);
}
/* the step's end with its verdict OK: its record and its line; then the next step, or the run's end */
static int persuade_done(aw_ad_run_t *r,const aw_ad_seen_t *s,char *out,int capacity,const char *after){
    aw_ad_record_t *k=&r->rec[r->at];
    memset(k,0,sizeof(*k));copy(k->id,sizeof(k->id),step_id(r));copy(k->topic,sizeof(k->topic),r->pwhy);
    k->result=AW_AD_OK;k->x=r->tx;k->y=r->ty;k->gen=r->gen;k->entry=-1;
    k->tries=r->ptries;k->from=r->pfrom;k->to=r->pto;
    add(out,capacity,"Autodialogue step %d/%d %s: OK: %s, disposition %d to %d in %d tr%s, %s, generation %lu",r->at+1,
        total(r),step_id(r),r->pwhy,r->pfrom,r->pto,r->ptries,r->ptries==1?"y":"ies",after,r->gen);
    r->done=++r->at;r->rereads=0;r->scrolling=r->scroll_dir=r->scrolls=0;r->psub=P_NONE;r->aim[0]=0;
    if(r->at>=total(r))return end(r,s,AW_AD_OK,out,capacity,"%d step%s",total(r),plural(total(r)));
    phase(r,PH_FIND,s->now);
    return 1;
}
/* the tries end (WHY): its line; with a goal not reached the run fails WRONG OUTCOME; else the page's Back is clicked
 * (DO_FIND), unless the next step persuades too or the conversation is over, or the step ends here */
static int persuade_stop(aw_ad_run_t *r,const aw_ad_seen_t *s,char *out,int capacity,const char *why){
    const aw_ad_step_t *p=&r->a.step[r->at];char row[AW_SCREEN_ID];int page;
    copy(r->pwhy,sizeof(r->pwhy),why);
    add(out,capacity,"Autodialogue step %d/%d %s: stopped after %d tr%s: %s, disposition %d to %d",r->at+1,total(r),
        step_id(r),r->ptries,r->ptries==1?"y":"ies",why,r->pfrom,r->pto);
    if(p->until>=0 && !goal_met(p,r->pto)){
        int tries=r->ptries,from=r->pfrom,to=r->pto;
        end(r,s,AW_AD_WRONG_OUTCOME,out,capacity,"the goal %d not reached: %s, disposition %d to %d in %d tr%s",p->until,why,
            from,to,tries,tries==1?"y":"ies");
        r->rec[r->at].tries=tries;r->rec[r->at].from=from;r->rec[r->at].to=to;
        return 0;
    }
    persuade_row(row,sizeof(row),s,p->persuade-1);
    page=s->open && s->screen && AW_AdFind(s->screen,row)>=0;
    if(!s->open)return persuade_done(r,s,out,capacity,"the conversation closed");
    if(!page)return persuade_done(r,s,out,capacity,"the persuasion page not open");
    if(r->at+1<total(r) && r->a.step[r->at+1].persuade)
        return persuade_done(r,s,out,capacity,"the persuasion page left open for the next step");
    r->psub=P_BACK;
    persuade_row(r->aim,sizeof(r->aim),s,AW_AD_PERSUADE_BACK);
    return DO_FIND;
}
/* PH_FIND of a persuasion step: the stops before a try, then the row to click (r->aim, DO_FIND); 0 or 1 when the step
 * or the run ended here */
static int persuade_find(aw_ad_run_t *r,const aw_ad_seen_t *s,char *out,int capacity){
    const aw_ad_step_t *p=&r->a.step[r->at];int kind=p->persuade-1,i;char row[AW_SCREEN_ID],why[AW_AD_NAME];
    if(r->psub==P_NONE){r->psub=P_DECIDE;r->ptries=0;r->pfrom=r->pto=s->disposition;}
    if(r->psub==P_BACK){persuade_row(r->aim,sizeof(r->aim),s,AW_AD_PERSUADE_BACK);return DO_FIND;}
    r->pto=s->disposition;
    if(goal_met(p,s->disposition)){
        snprintf(why,sizeof(why),"the goal reached (until %d)",p->until);
        return persuade_stop(r,s,out,capacity,why);
    }
    if(r->ptries>=p->tries){
        snprintf(why,sizeof(why),"the try limit (max %d)",p->tries);
        return persuade_stop(r,s,out,capacity,why);
    }
    persuade_row(row,sizeof(row),s,kind);
    if((i=AW_AdFind(s->screen,row))>=0){
        if(!s->screen->target[i].on && persuade_gold[kind]){   /* the window greys a bribe more than the player's gold */
            if(!r->ptries)
                return end(r,s,AW_AD_NOT_FOUND,out,capacity,"expected %s, shown but greyed: a bribe of %d gold, the player "
                           "has %ld",row,persuade_gold[kind],s->gold);
            snprintf(why,sizeof(why),"no gold for another bribe of %d (the player has %ld)",persuade_gold[kind],s->gold);
            return persuade_stop(r,s,out,capacity,why);
        }
        r->psub=P_TRY;copy(r->aim,sizeof(r->aim),row);
        return DO_FIND;
    }
    r->psub=P_OPEN;
    persuade_row(r->aim,sizeof(r->aim),s,AW_AD_PERSUADE_ENTRY);
    return DO_FIND;
}
/* PH_RELEASED of a persuasion step: the click's outcome checked; a try's line */
static int persuade_released(aw_ad_run_t *r,const aw_ad_seen_t *s,char *out,int capacity){
    const aw_ad_step_t *p=&r->a.step[r->at];int kind=p->persuade-1;char row[AW_SCREEN_ID],line[200];
    const char *want_name=r->want.rec[0]?r->want.rec:r->want.label;const aw_ad_persuasion_t *m=&s->persuasion;
    persuade_row(row,sizeof(row),s,kind);
    if(r->psub==P_OPEN){   /* the list's Persuasion entry: chosen as a service row is, and the page open */
        if(s->served==r->served_before)
            return end(r,s,AW_AD_WRONG_SELECTION,out,capacity,"expected %s, the click chose no service (lit: %s)",r->aim,
                       s->open?lit_id(s->screen):"nothing, closed");
        if(!same_name(s->served_name,want_name))
            return end(r,s,AW_AD_WRONG_SELECTION,out,capacity,"expected %s, the service \"%s\" was chosen",r->aim,s->served_name);
        if(!s->open || AW_AdFind(s->screen,row)<0)
            return end(r,s,AW_AD_WRONG_OUTCOME,out,capacity,"%s clicked, the persuasion page not open (no %s)",r->aim,row);
        add(out,capacity,"Autodialogue step %d/%d %s: the persuasion page open, generation %lu",r->at+1,total(r),tag(r),r->gen);
        r->psub=P_DECIDE;r->rereads=0;r->scrolling=r->scroll_dir=r->scrolls=0;
        phase(r,PH_FIND,s->now);
        return 1;
    }
    if(r->psub==P_BACK){   /* the page closed, the conversation still open */
        if(!s->open)return end(r,s,AW_AD_WRONG_OUTCOME,out,capacity,"%s clicked, the conversation closed",r->aim);
        if(AW_AdFind(s->screen,row)>=0)
            return end(r,s,AW_AD_WRONG_OUTCOME,out,capacity,"%s clicked, the persuasion page still open",r->aim);
        return persuade_done(r,s,out,capacity,"the persuasion page closed by its Back");
    }
    /* P_TRY: one persuasion made, of this action */
    if(s->persuaded==r->persuaded_before)
        return end(r,s,AW_AD_WRONG_SELECTION,out,capacity,"expected %s, the click made no persuasion (lit: %s)",r->aim,
                   s->open?lit_id(s->screen):"nothing, closed");
    if(m->kind!=kind)
        return end(r,s,AW_AD_WRONG_SELECTION,out,capacity,"expected %s, the persuasion made was %s",r->aim,
                   m->kind>=0 && m->kind<AW_AD_PERSUADE_KINDS?persuade_names[m->kind]:"?");
    r->ptries++;r->pto=m->after;
    line[0]=0;
    if(persuade_gold[kind]){
        if(m->their_before>=0)
            snprintf(line,sizeof(line),", gold %ld to %ld, theirs %ld to %ld",m->gold_before,m->gold_after,m->their_before,
                     m->their_after);
        else snprintf(line,sizeof(line),", gold %ld to %ld, theirs not known",m->gold_before,m->gold_after);
    }
    add(out,capacity,"Autodialogue step %d/%d %s: try %d/%d: %s: %s, disposition %d to %d%s%s",r->at+1,total(r),step_id(r),
        r->ptries,p->tries,r->want.label,m->success?"success":"failure",m->before,m->after,line,
        m->hostile?", the speaker attacks":"");
    if(m->hostile || !s->open){   /* the window closes as the speaker attacks (aw_dialwin.c persuade, fight_started) */
        int rc=persuade_stop(r,s,out,capacity,m->hostile?"the speaker attacks":"the conversation ended");
        if(rc!=DO_FIND)return rc;
    }else r->psub=P_DECIDE;
    r->rereads=0;
    phase(r,PH_FIND,s->now);
    return 1;
}

/* where a mended piece was (aw_autodial.h aw_ad_pick_t slot) */
static const char *piece_place(const aw_ad_pick_t *p,char *buf,int capacity){
    if(p->slot<0)snprintf(buf,capacity,"the kind's plain copies");
    else snprintf(buf,capacity,"worn in slot %d",(int)p->slot);
    return buf;
}
/* a spell bought or a piece mended as the original's (AUTODIAL-NO-SERVICE-ROW-STEP-76; before, judged by the player's
 * gold only): the row's price into the speaker's trading gold (OpenMW 0.53 spellbuyingwindow.cpp 191-193,
 * merchantrepair.cpp 165-167: the gold pool plus the price); a spell among the player's spells after it and not before
 * (spellbuyingwindow.cpp 129: the page lists none he knows; 188: spells.add); the same piece (its record id and its
 * slot, or the kind's plain copies) below its maximum before (merchantrepair.cpp 60-67 lists no other) and at it after
 * (156-157: the charge set to the maximum). A field the window did not read (-1 or "": no run on, no player record, a
 * copy gone) is not measured, never a pass. 1 as the original's; else 0 with the run's end in *RC. */
static int service_kept(aw_ad_run_t *r,const aw_ad_seen_t *s,char *out,int capacity,const char *id,int *rc){
    const aw_ad_pick_t *p=&s->pick;char where[32];long got=p->pool_after-p->pool_before;
    int spell=p->page==AW_AD_PAGE_SPELLS;
    if(p->back || (!spell && p->page!=AW_AD_PAGE_REPAIR))return 1;
    if(!p->thing[0] || p->pool_before<0 || p->pool_after<0 ||
       (spell?p->known_before<0 || p->known_after<0:p->condition_max<=0 || p->condition_before<0)){
        *rc=end(r,s,AW_AD_WRONG_OUTCOME,out,capacity,"%s %s, not measured: the window read %s (%s \"%s\", the speaker's gold "
                "%ld to %ld)",id,spell?"bought":"mended",spell?"no spell or whether the player knew it":
                "no piece or its condition",spell?"spell":"piece",p->thing,p->pool_before,p->pool_after);
        return 0;
    }
    if(got!=(long)p->price){
        *rc=end(r,s,AW_AD_WRONG_OUTCOME,out,capacity,"%s %s %s: the speaker's gold %ld to %ld (%ld): the original gives it "
                "the row's price %d (gold %ld to %ld)",id,spell?"bought":"mended",p->thing,p->pool_before,p->pool_after,got,
                p->price,p->gold_before,p->gold_after);
        return 0;
    }
    if(spell){
        if(p->known_before){
            *rc=end(r,s,AW_AD_WRONG_OUTCOME,out,capacity,"%s: the spell %s was the player's before it: the original's page "
                    "lists none he knows (gold %ld to %ld)",id,p->thing,p->gold_before,p->gold_after);
            return 0;
        }
        if(!p->known_after){
            *rc=end(r,s,AW_AD_WRONG_OUTCOME,out,capacity,"%s: the spell %s is not among the player's spells after it: the "
                    "original adds it (gold %ld to %ld)",id,p->thing,p->gold_before,p->gold_after);
            return 0;
        }
        return 1;
    }
    piece_place(p,where,sizeof(where));
    if(p->condition_before>=p->condition_max){
        *rc=end(r,s,AW_AD_WRONG_OUTCOME,out,capacity,"%s: the piece %s (%s) at its maximum before it, condition %d of %d: the "
                "original lists only a piece below it",id,p->thing,where,p->condition_before,p->condition_max);
        return 0;
    }
    if(p->condition_after<0){
        *rc=end(r,s,AW_AD_WRONG_OUTCOME,out,capacity,"%s: the piece %s (%s) gone after it, condition %d of %d before",id,
                p->thing,where,p->condition_before,p->condition_max);
        return 0;
    }
    if(p->condition_after!=p->condition_max){
        *rc=end(r,s,AW_AD_WRONG_OUTCOME,out,capacity,"%s: the piece %s (%s) condition %d to %d: the original sets it to its "
                "maximum %d",id,p->thing,where,p->condition_before,p->condition_after,p->condition_max);
        return 0;
    }
    return 1;
}

/* PH_RELEASED of a row step (AUTODIAL-NO-SERVICE-ROW-STEP-76): the pick the window recorded must be that row, done,
 * and the gold fallen by the row's price; a training also the skill's base one up and the original's hours passed (a
 * measure that only printed them let a training with neither pass); a spell bought or a piece mended also the
 * speaker's gold up by the price and the spell or the piece as the original leaves it (service_kept); its line; then
 * the next step, or the run's end */
static int row_released(aw_ad_run_t *r,const aw_ad_seen_t *s,char *out,int capacity){
    const char *id=step_id(r);const aw_ad_pick_t *p=&s->pick;char name[AW_SCREEN_ID],where[32];aw_ad_record_t *k;long paid;
    double hours=(double)p->hours_after-(double)p->hours_before;int rc=0;
    if(s->picked==r->picked_before)
        return end(r,s,AW_AD_WRONG_SELECTION,out,capacity,"expected %s, the click picked no row (lit: %s)",id,
                   s->open?lit_id(s->screen):"nothing, closed");
    row_name(name,sizeof(name),p->label);
    if(!same_name(name,id+4))
        return end(r,s,AW_AD_WRONG_SELECTION,out,capacity,"expected %s, the row \"%s\" was picked",id,p->label);
    if(!p->done)
        return end(r,s,AW_AD_WRONG_OUTCOME,out,capacity,"%s refused by the %s page: %s, gold %ld to %ld",id,page_name(p->page),
                   p->why[0]?p->why:"no reason given",p->gold_before,p->gold_after);
    paid=p->gold_before-p->gold_after;
    if(!p->back && paid!=(long)p->price)
        return end(r,s,AW_AD_WRONG_OUTCOME,out,capacity,"%s: %ld gold paid, the row's price is %d (gold %ld to %ld)",id,paid,
                   p->price,p->gold_before,p->gold_after);
    /* a training as the original's (OpenMW 0.53 trainingwindow.cpp 194: the skill one up by skillLevelUp; 222-223: two
     * hours rested and the clock moved; TRAINING-TRAVEL-HOURS-NO-REST-75): the base skill exactly one up and the hours
     * passed, else WRONG OUTCOME with the numbers. The game's clock not running before it (AW_LedgerGameHours 0: no
     * hours read) leaves the hours unmeasured, which is never a pass. */
    if(!p->back && p->page==AW_AD_PAGE_TRAINING){
        if(p->skill_before<0 || p->skill_after!=p->skill_before+1)
            return end(r,s,AW_AD_WRONG_OUTCOME,out,capacity,"%s trained, the skill %d to %d: the original raises it by one (gold "
                       "%ld to %ld)",id,p->skill_before,p->skill_after,p->gold_before,p->gold_after);
        if(p->hours_before<=0.0f)
            return end(r,s,AW_AD_WRONG_OUTCOME,out,capacity,"%s trained, its hours not measured: the game's clock was not "
                       "running before it (hours %.1f to %.1f)",id,(double)p->hours_before,(double)p->hours_after);
        if(hours<AW_AD_TRAIN_HOURS-AW_AD_HOURS_OFF || hours>AW_AD_TRAIN_HOURS+AW_AD_HOURS_OFF)
            return end(r,s,AW_AD_WRONG_OUTCOME,out,capacity,"%s trained, %.2f hours passed: the original passes %d (hours %.2f "
                       "to %.2f)",id,hours,AW_AD_TRAIN_HOURS,(double)p->hours_before,(double)p->hours_after);
    }
    if(!service_kept(r,s,out,capacity,id,&rc))return rc;
    k=&r->rec[r->at];
    memset(k,0,sizeof(*k));copy(k->id,sizeof(k->id),id);copy(k->topic,sizeof(k->topic),p->label);
    k->result=AW_AD_OK;k->x=r->tx;k->y=r->ty;k->gen=r->gen;k->entry=-1;
    if(p->back)
        add(out,capacity,"Autodialogue step %d/%d %s: OK: \"%s\": the %s page left, the conversation %s, generation %lu",r->at+1,
            total(r),id,p->label,page_name(p->page),s->open?"still open":"closed",r->gen);
    else if(p->page==AW_AD_PAGE_TRAINING)
        add(out,capacity,"Autodialogue step %d/%d %s: OK: trained \"%s\": skill %d to %d, gold %ld to %ld (%ld paid), %.1f hours "
            "passed, the conversation %s, generation %lu",r->at+1,total(r),id,p->label,p->skill_before,p->skill_after,
            p->gold_before,p->gold_after,paid,hours,s->open?"still open":"closed",r->gen);
    else if(p->page==AW_AD_PAGE_REPAIR)
        add(out,capacity,"Autodialogue step %d/%d %s: OK: mended \"%s\": %s (%s), condition %d to %d of %d, gold %ld to %ld (%ld "
            "paid), the speaker's gold %ld to %ld, the conversation %s, generation %lu",r->at+1,total(r),id,p->label,p->thing,
            piece_place(p,where,sizeof(where)),p->condition_before,p->condition_after,p->condition_max,p->gold_before,
            p->gold_after,paid,p->pool_before,p->pool_after,s->open?"still open":"closed",r->gen);
    else
        add(out,capacity,"Autodialogue step %d/%d %s: OK: bought \"%s\": the spell %s, the player's after it, gold %ld to %ld (%ld "
            "paid), the speaker's gold %ld to %ld, the conversation %s, generation %lu",r->at+1,total(r),id,p->label,p->thing,
            p->gold_before,p->gold_after,paid,p->pool_before,p->pool_after,s->open?"still open":"closed",r->gen);
    r->done=++r->at;r->rereads=0;r->scrolling=r->scroll_dir=r->scrolls=0;r->aim[0]=0;
    if(r->at>=total(r))return end(r,s,AW_AD_OK,out,capacity,"%d step%s",total(r),plural(total(r)));
    phase(r,PH_FIND,s->now);
    return 1;
}

void AW_AdStart(aw_ad_run_t *r,const aw_ad_args_t *a,double now,char *out,int capacity){
    int i;
    memset(r,0,sizeof(*r));
    r->a=*a;r->on=1;r->started=r->phase_at=now;r->result=-1;
    r->phase=a->words[0]?PH_TALK:PH_BEGIN;
    if(capacity>0)out[0]=0;
    if(a->mode==AW_AD_GUIDED){
        char ids[400];ids[0]=0;
        for(i=0;i<a->steps && strlen(ids)+strlen(a->step[i].id)+32<sizeof(ids);i++){
            if(i)strcat(ids," ");
            strcat(ids,a->step[i].id);
            if(a->step[i].entry>=0)sprintf(ids+strlen(ids),"=%ld",a->step[i].entry);
            if(a->step[i].persuade && a->step[i].until>=0)sprintf(ids+strlen(ids)," until %d",a->step[i].until);
            if(a->step[i].persuade)sprintf(ids+strlen(ids)," max %d",a->step[i].tries);
        }
        add(out,capacity,"Autodialogue: guided, %d step%s: %s%s",a->steps,a->steps==1?"":"s",ids,i<a->steps?" ...":"");
    }else add(out,capacity,"Autodialogue: %s",modes[a->mode]);
}

int AW_AdFrame(aw_ad_run_t *r,const aw_ad_seen_t *s,aw_ad_act_t *act,char *out,int capacity){
    const aw_screen_target_t *t;int i,n;
    act->kind=AW_AD_ACT_NONE;act->dx=act->dy=0;
    if(capacity>0)out[0]=0;
    if(!r->on)return 0;
    if(s->mark!=r->mark){r->mark=s->mark;r->gen++;}   /* the layout's generation: one more at each change seen */
    /* the console or a box over the window has the input: the run waits (said once) */
    if(r->phase>=PH_BEGIN && r->phase<=PH_HOVER && s->open && !s->input){
        if(!r->waiting)add(out,capacity,"Autodialogue: waits: the console or a box is over the conversation");
        r->waiting=1;return 1;
    }
    r->waiting=0;
    switch(r->phase){
    case PH_TALK:
        act->kind=AW_AD_ACT_TALK;
        add(out,capacity,"Autodialogue: talking to %s (dbg interact)",r->a.words);
        phase(r,PH_OPENING,s->now);
        return 1;
    case PH_OPENING:
        if(s->open){
            phase(r,PH_BEGIN,s->now);   /* the next frame reads the window as it is drawn */
            return 1;
        }
        if(s->interact){
            r->talk_seen=1;
            if(s->now-r->started>AW_AD_OPEN_WAIT)
                return end(r,s,AW_AD_NOT_OPENED,out,capacity,"no conversation with %s after %d s",r->a.words,(int)AW_AD_OPEN_WAIT);
            return 1;
        }
        if(r->talk_seen){
            if(r->talk_end<=0)r->talk_end=s->now;
            if(s->now-r->talk_end>=AW_AD_AFTER_TALK)
                return end(r,s,AW_AD_NOT_OPENED,out,capacity,"dbg interact %s ended without a conversation (its done line says why)",r->a.words);
            return 1;
        }
        if(s->now-r->phase_at>=AW_AD_START_WAIT)
            return end(r,s,AW_AD_NOT_OPENED,out,capacity,"dbg interact %s did not start (its line says why)",r->a.words);
        return 1;
    case PH_BEGIN:
        if(!s->open || !s->screen)return end(r,s,AW_AD_NOT_OPENED,out,capacity,"no conversation open");
        n=AW_ScreenFind(s->screen,AW_AD_WIN);
        if(n>=0)copy(r->speaker,sizeof(r->speaker),s->screen->window[n].title);
        add(out,capacity,"Autodialogue: conversation open (%s), generation %lu",r->speaker[0]?r->speaker:"no name",r->gen);
        if(r->a.mode==AW_AD_BRANCH){
            n=choices(s->screen,out,capacity,"Autodialogue branch:");
            if(!n)return end(r,s,AW_AD_OK,out,capacity,"branch: no Choice open");
            return end(r,s,AW_AD_OK,out,capacity,"branch: %d Choice row%s, each its own run from the same save (guided choice:N)",
                       n,n==1?"":"s");
        }
        if(r->a.mode==AW_AD_EXPLORE){   /* every topic row shown now, in its order */
            for(i=0;i<s->screen->targets && r->a.steps<AW_AD_STEPS;i++){
                t=&s->screen->target[i];
                if(strcmp(t->win,AW_AD_WIN) || !starts(t->id,"topic:") || !t->on)continue;
                copy(r->a.step[r->a.steps].id,sizeof(r->a.step[0].id),t->id);r->a.step[r->a.steps++].entry=-1;
            }
            if(!r->a.steps)return end(r,s,AW_AD_NOT_FOUND,out,capacity,"explore: no topic row takes a click");
            add(out,capacity,"Autodialogue: explore, %d topic row%s shown",r->a.steps,r->a.steps==1?"":"s");
        }
        phase(r,PH_FIND,s->now);
        /* this frame's report is the one to aim with */
        /* fall through */
    case PH_FIND:
        if(!s->open || !s->screen)return end(r,s,AW_AD_NOT_FOUND,out,capacity,"expected %s, the conversation is closed",step_id(r));
        if(r->a.mode==AW_AD_EXPLORE && r->at>0 && AW_AdFind(s->screen,"choice:1")>=0){
            n=choices(s->screen,out,capacity,"Autodialogue choice:");
            return end(r,s,AW_AD_OK,out,capacity,"explore: %d of %d topics, stopped at a Choice of %d row%s (dbg autodialogue branch lists them)",
                       r->at,total(r),n,n==1?"":"s");
        }
        /* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a persuasion step decides first which of its rows to click, or stops */
        if(persuading(r)){if((n=persuade_find(r,s,out,capacity))!=DO_FIND)return n;}
        else copy(r->aim,sizeof(r->aim),step_id(r));
        if(row_step(r)){   /* AUTODIAL-NO-SERVICE-ROW-STEP-76: the page's row of that name, aimed at by its own id */
            if(!row_page(s->page))
                return end(r,s,AW_AD_NOT_FOUND,out,capacity,"expected %s, the conversation shows no Training, Spells or Repair "
                           "page (it shows %s)",step_id(r),page_name(s->page));
            if((i=find_row(s->screen,step_id(r)))<0){
                n=AW_AdFind(s->screen,AW_AD_LIST_BAR);
                if(!r->scroll_dir && (n<0 || !s->screen->target[n].on))
                    return end(r,s,AW_AD_NOT_FOUND,out,capacity,"expected %s, not among the %s page's rows (lit: %s)",step_id(r),
                               page_name(s->page),lit_id(s->screen));
                return scroll_list(r,s,act,out,capacity);
            }
            copy(r->aim,sizeof(r->aim),s->screen->target[i].id);
        }else if((i=AW_AdFind(s->screen,r->aim))<0){
            /* a service row is a row of the same list, above its topics (DBG-TRAVEL-SERVICE-75) */
            if(r->a.mode==AW_AD_GUIDED && (starts(r->aim,"topic:") || starts(r->aim,"service:")))
                return scroll_list(r,s,act,out,capacity);
            return end(r,s,AW_AD_NOT_FOUND,out,capacity,"expected %s, not in the conversation's targets (lit: %s)",r->aim,lit_id(s->screen));
        }
        if(r->scrolling){   /* drawn after the list moved: aimed at the row from here on */
            r->scrolling=0;
            add(out,capacity,"Autodialogue step %d/%d %s: drawn after %d click%s on %s",r->at+1,total(r),tag(r),r->scrolls,
                plural(r->scrolls),AW_AD_LIST_BAR);
        }
        t=&s->screen->target[i];
        if(!t->on && row_step(r))   /* the page greys a row whose price is more than the player's gold */
            return end(r,s,AW_AD_NOT_FOUND,out,capacity,"expected %s, shown but greyed: \"%s\" costs more than the player's gold",
                       step_id(r),t->label);
        if(!t->on)return end(r,s,AW_AD_NOT_FOUND,out,capacity,"expected %s, shown but it takes no click now",r->aim);
        r->want=*t;r->gen_read=r->gen;
        r->tx=t->rect[0]+t->rect[2]/2;r->ty=t->rect[1]+t->rect[3]/2;
        act->kind=AW_AD_ACT_MOVE;act->dx=r->tx-s->px;act->dy=r->ty-s->py;
        add(out,capacity,"Autodialogue step %d/%d %s: \"%s\" at %d %d %d %d, generation %lu: pointer %d %d to %d %d",
            r->at+1,total(r),tag(r),t->label,t->rect[0],t->rect[1],t->rect[2],t->rect[3],r->gen,s->px,s->py,r->tx,r->ty);
        phase(r,PH_HOVER,s->now);
        return 1;
    case PH_HOVER:
        if(!s->open || !s->screen)return end(r,s,AW_AD_NOT_FOUND,out,capacity,"expected %s, the conversation closed",step_id(r));
        i=AW_AdFind(s->screen,aim_id(r));
        if(r->gen!=r->gen_read || i<0){   /* the layout moved since it was read: read it again, never click a stale spot */
            if(i<0 && r->gen==r->gen_read)
                return end(r,s,AW_AD_NOT_FOUND,out,capacity,"expected %s, gone from the conversation's targets",aim_id(r));
            if(++r->rereads>AW_AD_REREADS)
                return end(r,s,AW_AD_NOT_FOUND,out,capacity,"expected %s, the layout changed %d times while aiming at it",aim_id(r),r->rereads);
            add(out,capacity,"Autodialogue step %d/%d %s: the layout changed (generation %lu to %lu): read again",
                r->at+1,total(r),tag(r),r->gen_read,r->gen);
            phase(r,PH_FIND,s->now);
            return 1;
        }
        if(s->px!=r->tx || s->py!=r->ty)
            return end(r,s,AW_AD_HOVER_FAILED,out,capacity,"expected %s, the pointer is at %d %d, not at %d %d",aim_id(r),
                       s->px,s->py,r->tx,r->ty);
        if(!s->screen->target[i].hover)
            return end(r,s,AW_AD_HOVER_FAILED,out,capacity,"expected %s lit under the pointer, lit: %s",aim_id(r),lit_id(s->screen));
        /* AUTODIAL-NO-SERVICE-ROW-STEP-76: a row step presses only when the window's own hover names that row */
        if(row_step(r) && !r->scrolling && (s->hover_row<0 || strcmp(s->hover_label,s->screen->target[i].label))){
            if(s->hover_row<0)
                return end(r,s,AW_AD_HOVER_FAILED,out,capacity,"expected %s, the window's hover names no list row",step_id(r));
            return end(r,s,AW_AD_HOVER_FAILED,out,capacity,"expected %s, the window's hover: list row %d %s",step_id(r),s->hover_row,
                       s->hover_label);
        }
        r->asked_before=s->asked;r->served_before=s->served;r->persuaded_before=s->persuaded;r->picked_before=s->picked;
        r->held=1;r->scroll_gen=r->gen;
        act->kind=AW_AD_ACT_PRESS;
        if(row_step(r) && !r->scrolling)
            add(out,capacity,"Autodialogue step %d/%d %s: lit under the pointer at %d %d (Dial hover: list row %d %s), generation %lu: "
                "press",r->at+1,total(r),tag(r),s->px,s->py,s->hover_row,s->hover_label,r->gen);
        else if(!r->scrolling)   /* a click on the bar is said by its step's lines (scrolled, drawn after N clicks) */
            add(out,capacity,"Autodialogue step %d/%d %s: lit under the pointer at %d %d, generation %lu: press",r->at+1,total(r),
                tag(r),s->px,s->py,r->gen);
        phase(r,PH_PRESSED,s->now);
        return 1;
    case PH_PRESSED:
        act->kind=AW_AD_ACT_RELEASE;r->held=0;
        if(!r->scrolling)add(out,capacity,"Autodialogue step %d/%d %s: release",r->at+1,total(r),tag(r));
        phase(r,PH_RELEASED,s->now);
        return 1;
    case PH_RELEASED:{
        const char *id=step_id(r),*want_name=r->want.rec[0]?r->want.rec:r->want.label;
        aw_ad_record_t *k;
        if(r->scrolling){   /* a click on the bar: the list moved a line, or that end of it is reached */
            r->scrolls++;
            if(r->gen!=r->scroll_gen)r->rereads=0;   /* a new read of the rows: its own three rereads */
            else{
                if(r->scroll_dir<0)
                    return end(r,s,AW_AD_NOT_FOUND,out,capacity,"expected %s, not in the whole %s (scrolled down to its "
                               "end and up to its start, %d clicks on %s) (lit: %s)",r->aim,row_step(r)?"page":"topic list",
                               r->scrolls,AW_AD_LIST_BAR,lit_id(s->screen));
                r->scroll_dir=-1;
                add(out,capacity,"Autodialogue step %d/%d %s: the list's end reached after %d click%s, the row not drawn: "
                    "the list scrolled up",r->at+1,total(r),tag(r),r->scrolls,plural(r->scrolls));
            }
            phase(r,PH_FIND,s->now);
            return 1;
        }
        if(persuading(r))return persuade_released(r,s,out,capacity);   /* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 */
        if(row_step(r))return row_released(r,s,out,capacity);           /* AUTODIAL-NO-SERVICE-ROW-STEP-76 */
        if(starts(id,"button:goodbye")){
            if(s->open)return end(r,s,AW_AD_WRONG_OUTCOME,out,capacity,"Goodbye clicked, the conversation is still open");
        }else if(starts(id,"service:")){   /* DBG-TRAVEL-SERVICE-75: the service chosen, not refused */
            if(s->served==r->served_before)
                return end(r,s,AW_AD_WRONG_SELECTION,out,capacity,"expected %s, the click chose no service (lit: %s)",id,
                           s->open?lit_id(s->screen):"nothing, closed");
            if(!same_name(s->served_name,want_name))
                return end(r,s,AW_AD_WRONG_SELECTION,out,capacity,"expected %s, the service \"%s\" was chosen",id,s->served_name);
            if(s->served_refused)
                return end(r,s,AW_AD_WRONG_OUTCOME,out,capacity,"%s refused by the speaker's Service Refusal, INFO entry %ld",id,
                           s->served_entry);
        }else{
            if(s->asked==r->asked_before)
                return end(r,s,AW_AD_WRONG_SELECTION,out,capacity,"expected %s, the click asked nothing (lit: %s)",id,
                           s->open?lit_id(s->screen):"nothing, closed");
            if(starts(id,"choice:")){
                if(!s->asked_choice)
                    return end(r,s,AW_AD_WRONG_SELECTION,out,capacity,"expected %s, the topic \"%s\" was asked",id,s->asked_topic);
                if(s->asked_choice!=atoi(id+7))
                    return end(r,s,AW_AD_WRONG_SELECTION,out,capacity,"expected %s, choice:%d was picked",id,s->asked_choice);
            }else{
                if(s->asked_choice)
                    return end(r,s,AW_AD_WRONG_SELECTION,out,capacity,"expected %s, Choice row %d was picked",id,s->asked_choice);
                if(!same_name(s->asked_topic,want_name))
                    return end(r,s,AW_AD_WRONG_SELECTION,out,capacity,"expected %s, the topic \"%s\" was asked",id,s->asked_topic);
            }
            if(s->asked_entry<0)
                return end(r,s,AW_AD_WRONG_OUTCOME,out,capacity,"%s asked (topic \"%s\"), no answer",id,s->asked_topic);
            if(r->a.step[r->at].entry>=0 && s->asked_entry!=r->a.step[r->at].entry)
                return end(r,s,AW_AD_WRONG_OUTCOME,out,capacity,"%s answered by INFO entry %ld, expected %ld",id,s->asked_entry,
                           r->a.step[r->at].entry);
        }
        k=&r->rec[r->at];
        memset(k,0,sizeof(*k));copy(k->id,sizeof(k->id),id);
        k->result=AW_AD_OK;k->x=r->tx;k->y=r->ty;k->gen=r->gen;
        if(starts(id,"button:goodbye")){
            k->entry=-1;
            add(out,capacity,"Autodialogue step %d/%d %s: OK: the conversation closed",r->at+1,total(r),id);
        }else if(starts(id,"service:")){
            copy(k->topic,sizeof(k->topic),s->served_name);k->entry=-1;
            add(out,capacity,"Autodialogue step %d/%d %s: OK: service \"%s\" chosen, the conversation %s, generation %lu",
                r->at+1,total(r),id,s->served_name,s->open?"still open":"closed",r->gen);
        }else{
            copy(k->topic,sizeof(k->topic),s->asked_topic);k->entry=s->asked_entry;
            add(out,capacity,"Autodialogue step %d/%d %s: OK: topic \"%s\", INFO entry %ld, generation %lu",r->at+1,total(r),id,
                s->asked_topic,s->asked_entry,r->gen);
        }
        r->done=++r->at;r->rereads=0;r->scrolling=r->scroll_dir=r->scrolls=0;r->aim[0]=0;
        if(r->at>=total(r))return end(r,s,AW_AD_OK,out,capacity,"%d step%s",total(r),total(r)==1?"":"s");
        phase(r,PH_FIND,s->now);
        return 1;}
    default:
        return 0;
    }
}

int AW_AdStop(aw_ad_run_t *r,char *out,int capacity){
    int held;
    if(capacity>0)out[0]=0;
    if(!r || !r->on)return 0;
    held=r->held;r->held=0;
    end(r,NULL,AW_AD_STOPPED,out,capacity,"stopped by dbg autodialogue stop in its %s phase",phases[r->phase]);
    return held;
}

void AW_AdStatus(const aw_ad_run_t *r,double now,char *out,int capacity){
    if(capacity>0)out[0]=0;
    if(!r){add(out,capacity,"Autodialogue: no run yet");return;}
    if(!r->on){add(out,capacity,"Autodialogue: no run going; the last: %s",r->last);return;}
    add(out,capacity,"Autodialogue: %s, step %d/%d %s, %s phase, %.1f s%s%s",modes[r->a.mode],r->at+1,total(r),step_id(r),
        phases[r->phase],now-r->started,r->speaker[0]?", with ":"",r->speaker);
}

void AW_AdReport(const aw_ad_run_t *r,char *out,int capacity){
    int i;const aw_ad_record_t *k;
    if(capacity>0)out[0]=0;
    if(!r){add(out,capacity,"Autodialogue: no run yet");return;}
    add(out,capacity,"Autodialogue report: %s%s%s, %d of %d step%s",modes[r->a.mode],r->speaker[0]?" with ":"",r->speaker,
        r->done,total(r),total(r)==1?"":"s");
    for(i=0;i<r->done && i<AW_AD_STEPS;i++){
        k=&r->rec[i];
        if(k->result!=AW_AD_OK)
            add(out,capacity,"Autodialogue report %d %s: %s at %d %d, generation %lu",i+1,k->id,AW_AdResultName(k->result),k->x,
                k->y,k->gen);
        else if(starts(k->id,"persuade:"))   /* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 */
            add(out,capacity,"Autodialogue report %d %s: OK at %d %d: disposition %d to %d in %d tr%s, %s",i+1,k->id,k->x,k->y,
                k->from,k->to,k->tries,k->tries==1?"y":"ies",k->topic);
        else if(k->topic[0] && starts(k->id,"service:"))
            add(out,capacity,"Autodialogue report %d %s: OK at %d %d: service \"%s\"",i+1,k->id,k->x,k->y,k->topic);
        else if(k->topic[0] && starts(k->id,"row:"))   /* AUTODIAL-NO-SERVICE-ROW-STEP-76 */
            add(out,capacity,"Autodialogue report %d %s: OK at %d %d: row \"%s\"",i+1,k->id,k->x,k->y,k->topic);
        else if(k->topic[0])
            add(out,capacity,"Autodialogue report %d %s: OK at %d %d: topic \"%s\", INFO entry %ld",i+1,k->id,k->x,k->y,k->topic,
                k->entry);
        else add(out,capacity,"Autodialogue report %d %s: OK at %d %d",i+1,k->id,k->x,k->y);
    }
    add(out,capacity,"%s",r->on?"Autodialogue: the run goes on":r->last);
}
