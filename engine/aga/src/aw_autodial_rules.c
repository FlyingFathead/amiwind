/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_autodial_rules.c: dbg autodialogue's rules (aw_autodial.h; DBG-AUTODIALOGUE-73): its words, a target found by
 * its id in the window's report, one step's frames and their checks, the lines. No engine dependencies: the screen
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

int AW_AdStep(const char *word,aw_ad_step_t *s,char *why,int capacity){
    char body[AW_SCREEN_ID],kind[16],name[AW_SCREEN_ID];const char *eq,*colon;int n,i;
    memset(s,0,sizeof(*s));s->entry=-1;
    eq=strrchr(word,'=');
    n=eq?(int)(eq-word):(int)strlen(word);
    if(n<=0 || n>=(int)sizeof(body)){snprintf(why,(size_t)capacity,"%s: expected topic:NAME, link:NAME, choice:N, service:NAME or goodbye",word);return 0;}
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
                    !(!strcmp(kind,"button") && same_word(name,"goodbye")))){
        snprintf(why,(size_t)capacity,"%s: expected topic:NAME, link:NAME, choice:N, service:NAME or goodbye",word);return 0;
    }
    if(!strcmp(kind,"choice") && (!digits(name) || atoi(name)<1 || atoi(name)>99)){
        snprintf(why,(size_t)capacity,"%s: a Choice row is a number from 1",word);return 0;
    }
    if(!strcmp(kind,"button") && eq){snprintf(why,(size_t)capacity,"%s: Goodbye has no answer to check",word);return 0;}
    /* DBG-TRAVEL-SERVICE-75: a service row's outcome is the service chosen, never an answer */
    if(!strcmp(kind,"service") && eq){snprintf(why,(size_t)capacity,"%s: a service has no answer to check",word);return 0;}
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
        a->steps++;
    }
    if(!a->steps){snprintf(why,(size_t)capacity,"guided: expected the steps (topic:NAME, link:NAME, choice:N, service:NAME, goodbye)");return 0;}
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
/* what the run aims at now: the step's target, or the topic list's bar while the step's row is looked for */
static const char *aim_id(const aw_ad_run_t *r){return r->scrolling?AW_AD_LIST_BAR:step_id(r);}
static const char *plural(int n){return n==1?"":"s";}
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
            return end(r,s,AW_AD_NOT_FOUND,out,capacity,"expected %s, not in the conversation's targets (lit: %s)",step_id(r),
                       lit_id(s->screen));
        return end(r,s,AW_AD_NOT_FOUND,out,capacity,"expected %s, the topic list's bar is gone after %d click%s on it",
                   step_id(r),r->scrolls,plural(r->scrolls));
    }
    if(r->scrolls>=AW_AD_SCROLLS)
        return end(r,s,AW_AD_NOT_FOUND,out,capacity,"expected %s, not drawn after %d clicks on %s, the list still moving",
                   step_id(r),r->scrolls,AW_AD_LIST_BAR);
    if(!r->scroll_dir){
        r->scroll_dir=1;
        add(out,capacity,"Autodialogue step %d/%d %s: not among the topic rows drawn: the list scrolled down by %s, a line a click",
            r->at+1,total(r),step_id(r),AW_AD_LIST_BAR);
    }
    t=&s->screen->target[i];
    r->scrolling=1;r->want=*t;r->gen_read=r->gen;
    r->tx=t->rect[0]+t->rect[2]/2;
    r->ty=r->scroll_dir>0?t->rect[1]+t->rect[3]-1-AW_AD_ARROW_IN:t->rect[1]+AW_AD_ARROW_IN;
    act->kind=AW_AD_ACT_MOVE;act->dx=r->tx-s->px;act->dy=r->ty-s->py;
    phase(r,PH_HOVER,s->now);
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
        for(i=0;i<a->steps && strlen(ids)+strlen(a->step[i].id)+16<sizeof(ids);i++){
            if(i)strcat(ids," ");
            strcat(ids,a->step[i].id);
            if(a->step[i].entry>=0)sprintf(ids+strlen(ids),"=%ld",a->step[i].entry);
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
        if((i=AW_AdFind(s->screen,step_id(r)))<0){
            /* a service row is a row of the same list, above its topics (DBG-TRAVEL-SERVICE-75) */
            if(r->a.mode==AW_AD_GUIDED && (starts(step_id(r),"topic:") || starts(step_id(r),"service:")))
                return scroll_list(r,s,act,out,capacity);
            return end(r,s,AW_AD_NOT_FOUND,out,capacity,"expected %s, not in the conversation's targets (lit: %s)",step_id(r),lit_id(s->screen));
        }
        if(r->scrolling){   /* drawn after the list moved: aimed at the row from here on */
            r->scrolling=0;
            add(out,capacity,"Autodialogue step %d/%d %s: drawn after %d click%s on %s",r->at+1,total(r),step_id(r),r->scrolls,
                plural(r->scrolls),AW_AD_LIST_BAR);
        }
        t=&s->screen->target[i];
        if(!t->on)return end(r,s,AW_AD_NOT_FOUND,out,capacity,"expected %s, shown but it takes no click now",step_id(r));
        r->want=*t;r->gen_read=r->gen;
        r->tx=t->rect[0]+t->rect[2]/2;r->ty=t->rect[1]+t->rect[3]/2;
        act->kind=AW_AD_ACT_MOVE;act->dx=r->tx-s->px;act->dy=r->ty-s->py;
        add(out,capacity,"Autodialogue step %d/%d %s: \"%s\" at %d %d %d %d, generation %lu: pointer %d %d to %d %d",
            r->at+1,total(r),step_id(r),t->label,t->rect[0],t->rect[1],t->rect[2],t->rect[3],r->gen,s->px,s->py,r->tx,r->ty);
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
                r->at+1,total(r),step_id(r),r->gen_read,r->gen);
            phase(r,PH_FIND,s->now);
            return 1;
        }
        if(s->px!=r->tx || s->py!=r->ty)
            return end(r,s,AW_AD_HOVER_FAILED,out,capacity,"expected %s, the pointer is at %d %d, not at %d %d",aim_id(r),
                       s->px,s->py,r->tx,r->ty);
        if(!s->screen->target[i].hover)
            return end(r,s,AW_AD_HOVER_FAILED,out,capacity,"expected %s lit under the pointer, lit: %s",aim_id(r),lit_id(s->screen));
        r->asked_before=s->asked;r->served_before=s->served;r->held=1;r->scroll_gen=r->gen;
        act->kind=AW_AD_ACT_PRESS;
        if(!r->scrolling)   /* a click on the bar is said by its step's lines (scrolled, drawn after N clicks) */
            add(out,capacity,"Autodialogue step %d/%d %s: lit under the pointer at %d %d, generation %lu: press",r->at+1,total(r),
                step_id(r),s->px,s->py,r->gen);
        phase(r,PH_PRESSED,s->now);
        return 1;
    case PH_PRESSED:
        act->kind=AW_AD_ACT_RELEASE;r->held=0;
        if(!r->scrolling)add(out,capacity,"Autodialogue step %d/%d %s: release",r->at+1,total(r),step_id(r));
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
                    return end(r,s,AW_AD_NOT_FOUND,out,capacity,"expected %s, not in the whole topic list (scrolled down to its "
                               "end and up to its start, %d clicks on %s) (lit: %s)",id,r->scrolls,AW_AD_LIST_BAR,lit_id(s->screen));
                r->scroll_dir=-1;
                add(out,capacity,"Autodialogue step %d/%d %s: the list's end reached after %d click%s, the row not drawn: "
                    "the list scrolled up",r->at+1,total(r),id,r->scrolls,plural(r->scrolls));
            }
            phase(r,PH_FIND,s->now);
            return 1;
        }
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
        r->done=++r->at;r->rereads=0;r->scrolling=r->scroll_dir=r->scrolls=0;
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
        else if(k->topic[0] && starts(k->id,"service:"))
            add(out,capacity,"Autodialogue report %d %s: OK at %d %d: service \"%s\"",i+1,k->id,k->x,k->y,k->topic);
        else if(k->topic[0])
            add(out,capacity,"Autodialogue report %d %s: OK at %d %d: topic \"%s\", INFO entry %ld",i+1,k->id,k->x,k->y,k->topic,
                k->entry);
        else add(out,capacity,"Autodialogue report %d %s: OK at %d %d",i+1,k->id,k->x,k->y);
    }
    add(out,capacity,"%s",r->on?"Autodialogue: the run goes on":r->last);
}
