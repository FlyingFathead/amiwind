/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_charmenu_rules.c: dbg charactermenu's decisions (aw_charmenu.h, OPENING-PLAYED-FROM-RESTART-75). No engine
 * dependencies: host-tested by tests/aga_charmenu_test.c. One key at a time, from what the windows show now, as the
 * windows' own keys work (engine/aga/src/aw_character.c AW_CharacterKey, aw_intro.c AW_IntroKey and AW_NameEdit):
 *   the race window: Left/Right change the race on its first row; Up/Down go round its rows (Race, Sex, Face, Hair,
 *     View Stats, OK); Enter on the first four rows goes to the next, on View Stats it opens the stats box (Enter
 *     closes it), on OK it opens the "Really choose" box;
 *   the class step: in the choice of the three ways Up/Down move the row and Enter takes it (the class list); in the
 *     list Left/Right change the class and Enter opens the box; a question, the own class form and the generated class
 *     go back to the choice with Escape;
 *   the birthsign: Left/Right change it, Enter opens the box; the review: Enter opens the box;
 *   the box: Left/Right toggle Yes and No, Enter takes the one lit;
 *   the name entry: a letter adds it (Shift for a capital), Backspace takes the last off, Enter accepts;
 *   a book window (aw_reader.c) or the container strip (aw_cstrip.c) open over them takes the keys first: a step
 *     then presses nothing and fails, naming it.
 * The arrows go the short way round. A step whose window is not open yet waits for it (the glue bounds the wait). */
#include <stdio.h>
#include <string.h>
#include "aw_charmenu.h"

const char *AW_CmStepWord(int kind)
{
    static const char *const w[]={"?","name","ok","race","class","sign","review"};
    return kind>=AW_CM_NAME && kind<=AW_CM_REVIEW?w[kind]:w[0];
}
const char *AW_CmWindowWord(int kind)
{
    static const char *const w[]={"?","the name entry","the movement hint","the race window","the class step",
                                  "the birthsign window","the review"};
    return kind>=AW_CM_NAME && kind<=AW_CM_REVIEW?w[kind]:w[0];
}
int AW_CmLine(const aw_cm_goal_t *g,char *out,int size,int r,const char *what)
{
    if(g->text[0])snprintf(out,size,"charactermenu: %s %s: %s\n",AW_CmStepWord(g->kind),g->text,what);
    else snprintf(out,size,"charactermenu: %s: %s\n",AW_CmStepWord(g->kind),what);
    return r;
}
static int press(aw_cm_goal_t *g,aw_cm_key_t *k,int key)
{
    k->key=key;g->presses++;
    return 1;
}
/* toward TARGET from AT in a ring of COUNT, the short way */
static int toward(int at,int target,int count)
{
    int d=count>0?((target-at)%count+count)%count:0;
    return d<=count/2?AW_CMK_RIGHT:AW_CMK_LEFT;
}
static int box(aw_cm_goal_t *g,const aw_cm_seen_t *s,aw_cm_key_t *k)
{
    return press(g,k,s->confirm_yes?AW_CMK_ENTER:AW_CMK_LEFT);
}
/* the window the step works, open now */
static int open_now(const aw_cm_goal_t *g,const aw_cm_seen_t *s)
{
    switch(g->kind){
    case AW_CM_NAME:return s->prompt==1;
    case AW_CM_OK:return s->prompt==2;
    case AW_CM_RACE:return s->menu==AW_CM_MENU_RACE;
    case AW_CM_CLASS:return s->menu==AW_CM_MENU_CLASS;
    case AW_CM_SIGN:return s->menu==AW_CM_MENU_SIGN;
    default:return s->menu==AW_CM_MENU_REVIEW;
    }
}
/* the race window's rows in the order Down goes round them (aw_character.c: Race, Sex, Face, Hair, View Stats, OK) */
static int race_row_at(int row)
{
    static const int order[6]={0,1,2,3,AW_CM_ROW_STATS,AW_CM_ROW_OK};
    int at=0;
    while(at<5 && order[at]!=row)at++;
    return at;
}

int AW_CmNext(aw_cm_goal_t *g,const aw_cm_seen_t *s,aw_cm_key_t *k,char *out,int size)
{
    char why[160];
    memset(k,0,sizeof(*k));out[0]=0;
    if(g->kind<AW_CM_NAME || g->kind>AW_CM_REVIEW)return AW_CmLine(g,out,size,-1,"FAILED: no such step");
    if(!g->started){
        if(!open_now(g,s))return 2;   /* its window not open yet: wait */
        g->started=1;
    }
    if(g->presses>=AW_CM_PRESSES){
        snprintf(why,sizeof(why),"FAILED: %d keys pressed and %s has not taken it",g->presses,AW_CmWindowWord(g->kind));
        return AW_CmLine(g,out,size,-1,why);
    }
    if(open_now(g,s) && (!s->input || (s->reader || s->container))){
        snprintf(why,sizeof(why),"FAILED: %s is over %s (it takes no key)",
                 !s->input?"the console or a menu":s->reader?"a book window":"the container strip",AW_CmWindowWord(g->kind));
        return AW_CmLine(g,out,size,-1,why);
    }
    switch(g->kind){
    case AW_CM_NAME:{
        size_t n=strlen(s->typed),want=strlen(g->text);
        if(s->prompt!=1){
            if(!strcmp(s->typed,g->text))return AW_CmLine(g,out,size,0,"done (the name entry took it)");
            snprintf(why,sizeof(why),"FAILED: the name entry closed with \"%s\"",s->typed);
            return AW_CmLine(g,out,size,-1,why);
        }
        if(n>want || strncmp(s->typed,g->text,n))return press(g,k,AW_CMK_BACKSPACE);
        if(n<want){
            char c=g->text[n];
            k->ch=c>='A' && c<='Z'?c-'A'+'a':c;k->shift=c>='A' && c<='Z';
            return press(g,k,AW_CMK_CHAR);
        }
        return press(g,k,AW_CMK_ENTER);
    }
    case AW_CM_OK:
        if(s->prompt!=2)return AW_CmLine(g,out,size,0,"done (the movement hint closed)");
        return press(g,k,AW_CMK_ENTER);
    case AW_CM_RACE:
        if(s->menu!=AW_CM_MENU_RACE){
            if(s->taken_race==g->target)return AW_CmLine(g,out,size,0,"done (the race window took it)");
            snprintf(why,sizeof(why),"FAILED: the race window closed with race row %d, not %d",s->taken_race,g->target);
            return AW_CmLine(g,out,size,-1,why);
        }
        if(s->stats_open)return press(g,k,AW_CMK_ENTER);       /* the stats box closes, back on its button */
        if(s->confirming)return box(g,s,k);
        if(s->race!=g->target){
            int at=race_row_at(s->row);
            if(at)return press(g,k,at<=3?AW_CMK_UP:AW_CMK_DOWN);   /* round the rows back to Race, the short way */
            return press(g,k,toward(s->race,g->target,g->count));
        }
        if(s->row==AW_CM_ROW_STATS)return press(g,k,AW_CMK_DOWN);   /* View Stats, then OK */
        return press(g,k,AW_CMK_ENTER);                        /* the next row, or OK's box */
    case AW_CM_CLASS:
        if(s->menu!=AW_CM_MENU_CLASS){
            if(s->taken_class==g->target)return AW_CmLine(g,out,size,0,"done (the class step took it)");
            snprintf(why,sizeof(why),"FAILED: the class step closed with class row %d, not %d",s->taken_class,g->target);
            return AW_CmLine(g,out,size,-1,why);
        }
        if(s->confirming)return box(g,s,k);
        if(s->class_window==AW_CM_CLASS_CHOICE){
            if(s->way_row==AW_CM_WAY_LIST)return press(g,k,AW_CMK_ENTER);   /* the class list, taken */
            return press(g,k,s->way_row<AW_CM_WAY_LIST?AW_CMK_DOWN:AW_CMK_UP);
        }
        if(s->class_window==AW_CM_CLASS_LIST)
            return press(g,k,s->clas!=g->target?toward(s->clas,g->target,g->count):AW_CMK_ENTER);
        return press(g,k,AW_CMK_ESCAPE);   /* a question, the own class or the generated class: back to the choice */
    case AW_CM_SIGN:
        if(s->menu!=AW_CM_MENU_SIGN){
            if(s->taken_birth==g->target)return AW_CmLine(g,out,size,0,"done (the birthsign window took it)");
            snprintf(why,sizeof(why),"FAILED: the birthsign window closed with sign row %d, not %d",s->taken_birth,g->target);
            return AW_CmLine(g,out,size,-1,why);
        }
        if(s->confirming)return box(g,s,k);
        return press(g,k,s->birth!=g->target?toward(s->birth,g->target,g->count):AW_CMK_ENTER);
    default:   /* AW_CM_REVIEW */
        if(!s->menu)return AW_CmLine(g,out,size,0,"done (the review took the character)");
        if(s->menu!=AW_CM_MENU_REVIEW){
            snprintf(why,sizeof(why),"FAILED: the review went to character window %d",s->menu);
            return AW_CmLine(g,out,size,-1,why);
        }
        if(s->confirming)return box(g,s,k);
        return press(g,k,AW_CMK_ENTER);
    }
}

static void fold(const char *in,char *out,int size)
{
    int i=0;
    for(;*in && i<size-1;in++){
        char c=*in=='_'?' ':*in;
        out[i++]=c>='A' && c<='Z'?c-'A'+'a':c;
    }
    out[i]=0;
}
int AW_CmMatch(const char *want,const char *id,const char *name)
{
    char w[64],a[64],b[64];const char *wn,*bn;
    if(!want || !want[0])return 0;
    fold(want,w,sizeof(w));fold(id?id:"",a,sizeof(a));fold(name?name:"",b,sizeof(b));
    if(!strcmp(w,a) || !strcmp(w,b))return 1;
    wn=strncmp(w,"the ",4)?w:w+4;bn=strncmp(b,"the ",4)?b:b+4;
    return bn[0] && !strcmp(wn,bn);
}
int AW_CmNameOk(const char *text,char *out,int size)
{
    int i=0;
    if(!text || !text[0])return 0;
    for(;*text;text++){
        char c=*text=='_'?' ':*text;
        if(!((c>='a' && c<='z') || (c>='A' && c<='Z') || (c>='0' && c<='9') || c==' ' || c=='\'' || c=='-' || c=='.'))
            return 0;
        if(i>=size-1 || i>=AW_CM_TEXT-1)return 0;
        out[i++]=c;
    }
    out[i]=0;
    return 1;
}
