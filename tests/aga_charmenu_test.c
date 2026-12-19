/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg charactermenu's decisions (engine/aga/src/aw_charmenu_rules.c, OPENING-PLAYED-FROM-RESTART-75), against a model
 * of the windows' own keys as engine/aga/src/aw_character.c AW_CharacterKey and aw_intro.c AW_IntroKey work them: the
 * name typed with Shift for its capitals and a wrong text taken off first; the movement hint; every race from every
 * start race and row, the short way round; the stats box and the box with No lit; the class from every row of the
 * choice and from a question opened by mistake; every sign; the review; a step waiting for its window; nothing pressed
 * while the console, a book window or the container strip is over the window; the press limit; the done and
 * FAILED lines; the names. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "../src/aw_charmenu.h"

#define RACES 10
#define CLASSES 21
#define SIGNS 13
static aw_cm_seen_t w;     /* the windows' model */
static int presses_seen;

/* one key, as the windows take it */
static void key(const aw_cm_key_t *k)
{
    static const int order[6]={0,1,2,3,AW_CM_ROW_STATS,AW_CM_ROW_OK};
    presses_seen++;
    if(w.prompt==1){
        size_t n=strlen(w.typed);
        if(k->key==AW_CMK_BACKSPACE && n)w.typed[n-1]=0;
        else if(k->key==AW_CMK_CHAR && n<sizeof(w.typed)-1){
            w.typed[n]=(char)(k->shift && k->ch>='a' && k->ch<='z'?k->ch-'a'+'A':k->ch);w.typed[n+1]=0;
        }
        else if(k->key==AW_CMK_ENTER && n)w.prompt=0;
        return;
    }
    if(w.prompt==2){if(k->key==AW_CMK_ENTER)w.prompt=0;return;}
    if(w.confirming){
        if(k->key==AW_CMK_LEFT || k->key==AW_CMK_RIGHT)w.confirm_yes=!w.confirm_yes;
        if(k->key==AW_CMK_ESCAPE)w.confirming=0;
        if(k->key==AW_CMK_ENTER){
            w.confirming=0;
            if(w.confirm_yes){
                if(w.menu==1)w.taken_race=w.race;
                if(w.menu==2)w.taken_class=w.clas;
                if(w.menu==3)w.taken_birth=w.birth;
                w.menu=0;
            }
        }
        return;
    }
    if(w.stats_open){if(k->key==AW_CMK_ENTER || k->key==AW_CMK_ESCAPE){w.stats_open=0;w.row=AW_CM_ROW_STATS;}return;}
    if(w.menu==1){
        int at=0;
        if(k->key==AW_CMK_ENTER && w.row==AW_CM_ROW_STATS){w.stats_open=1;return;}
        if((k->key==AW_CMK_LEFT || k->key==AW_CMK_RIGHT) && w.row==0)w.race=(w.race+(k->key==AW_CMK_LEFT?-1:1)+RACES)%RACES;
        if((k->key==AW_CMK_LEFT || k->key==AW_CMK_RIGHT) && w.row==1)assert(0);   /* the sex is never changed */
        if(k->key==AW_CMK_UP || k->key==AW_CMK_DOWN){
            while(at<5 && order[at]!=w.row)at++;
            w.row=order[(at+(k->key==AW_CMK_UP?5:1))%6];
        }
        if(k->key==AW_CMK_ENTER){if(w.row<4)w.row++;else {w.confirming=1;w.confirm_yes=1;}}
        assert(k->key!=AW_CMK_ESCAPE);   /* Escape there opens the pause menu */
        return;
    }
    if(w.menu==2){
        if(w.class_window==AW_CM_CLASS_CHOICE){
            if(k->key==AW_CMK_UP)w.way_row=(w.way_row+3)%4;
            if(k->key==AW_CMK_DOWN)w.way_row=(w.way_row+1)%4;
            if(k->key==AW_CMK_ENTER){
                if(w.way_row==AW_CM_WAY_LIST)w.class_window=AW_CM_CLASS_LIST;
                else assert(0);   /* the questions, the own class or Back: never taken by the step */
            }
            assert(k->key!=AW_CMK_ESCAPE);   /* Escape there opens the pause menu */
            return;
        }
        if(w.class_window==AW_CM_CLASS_LIST){
            if(k->key==AW_CMK_LEFT || k->key==AW_CMK_RIGHT)w.clas=(w.clas+(k->key==AW_CMK_LEFT?-1:1)+CLASSES)%CLASSES;
            if(k->key==AW_CMK_ENTER){w.confirming=1;w.confirm_yes=1;}
            if(k->key==AW_CMK_ESCAPE)w.class_window=AW_CM_CLASS_CHOICE;
            return;
        }
        if(k->key==AW_CMK_ESCAPE)w.class_window=AW_CM_CLASS_CHOICE;   /* a question, the own class, the result */
        return;
    }
    if(w.menu==3){
        if(k->key==AW_CMK_LEFT || k->key==AW_CMK_RIGHT)w.birth=(w.birth+(k->key==AW_CMK_LEFT?-1:1)+SIGNS)%SIGNS;
        if(k->key==AW_CMK_ENTER){w.confirming=1;w.confirm_yes=1;}
        return;
    }
    if(w.menu==4 && k->key==AW_CMK_ENTER){w.confirming=1;w.confirm_yes=1;}
}
/* a step run to its end (or to its first wait): its result; *PRESSES the keys it pressed */
static int run(aw_cm_goal_t *g,char *out,int size,int *presses)
{
    aw_cm_key_t k;int r,guard=0;
    presses_seen=0;
    while((r=AW_CmNext(g,&w,&k,out,size))==1){key(&k);assert(++guard<1000);}
    if(presses)*presses=presses_seen;
    return r;
}
static aw_cm_goal_t goal(int kind,int target,int count,const char *text)
{
    aw_cm_goal_t g;memset(&g,0,sizeof(g));
    g.kind=kind;g.target=target;g.count=count;snprintf(g.text,sizeof(g.text),"%s",text);g.on=1;
    return g;
}
static void fresh(void){memset(&w,0,sizeof(w));w.input=1;w.taken_race=w.taken_class=w.taken_birth=-1;}

int main(void)
{
    char out[240];aw_cm_goal_t g;int r,n,race,row,target;

    /* the name: a wrong text taken off, typed with Shift for its capital, then Enter */
    fresh();w.prompt=1;strcpy(w.typed,"Hx");
    g=goal(AW_CM_NAME,0,0,"Hors");
    r=run(&g,out,sizeof out,&n);
    assert(r==0 && !strcmp(out,"charactermenu: name Hors: done (the name entry took it)\n"));
    assert(!strcmp(w.typed,"Hors") && w.prompt==0 && n==1+3+1);   /* Backspace, o r s, Enter */
    /* a name with a space, an apostrophe and two capitals */
    fresh();w.prompt=1;
    g=goal(AW_CM_NAME,0,0,"Test O'Neil");
    assert(run(&g,out,sizeof out,NULL)==0 && !strcmp(w.typed,"Test O'Neil"));
    /* the entry not open yet: the step waits, pressing nothing, and goes on once it opens */
    fresh();
    g=goal(AW_CM_NAME,0,0,"Hors");
    assert(run(&g,out,sizeof out,&n)==2 && !n && !out[0] && !g.started);
    w.prompt=1;
    assert(run(&g,out,sizeof out,NULL)==0 && !strcmp(w.typed,"Hors"));
    /* the console over it: nothing pressed, failed */
    fresh();w.prompt=1;w.input=0;g=goal(AW_CM_NAME,0,0,"Hors");
    assert(run(&g,out,sizeof out,&n)==-1 && !n &&
           !strcmp(out,"charactermenu: name Hors: FAILED: the console or a menu is over the name entry (it takes no key)\n"));
    /* a name the entry closed on with another text */
    fresh();w.prompt=1;g=goal(AW_CM_NAME,0,0,"Hors");
    {aw_cm_key_t k;assert(AW_CmNext(&g,&w,&k,out,sizeof out)==1);}
    w.prompt=0;strcpy(w.typed,"H");
    {aw_cm_key_t k;assert(AW_CmNext(&g,&w,&k,out,sizeof out)==-1 && strstr(out,"FAILED: the name entry closed with \"H\""));}

    /* the movement hint */
    fresh();w.prompt=2;
    g=goal(AW_CM_OK,0,0,"");
    assert(run(&g,out,sizeof out,&n)==0 && !strcmp(out,"charactermenu: ok: done (the movement hint closed)\n") && n==1);

    /* every race from every start race and row, the short way round: at most RACES/2 arrows, 2 rows back to Race,
     * the five rows to OK, the box */
    for(target=0;target<RACES;target++)for(race=0;race<RACES;race++)for(row=0;row<6;row++){
        fresh();w.menu=1;w.race=race;w.row=row;
        g=goal(AW_CM_RACE,target,RACES,"X");
        r=run(&g,out,sizeof out,&n);
        assert(r==0 && strstr(out,"done (the race window took it)") && w.taken_race==target && !w.menu);
        assert(n<=RACES/2+3+5+1);
    }
    /* the stats box open, then the box with No lit */
    fresh();w.menu=1;w.race=2;w.row=AW_CM_ROW_STATS;w.stats_open=1;
    g=goal(AW_CM_RACE,2,RACES,"Nord");
    assert(run(&g,out,sizeof out,&n)==0 && w.taken_race==2 && n==1+1+1+1);   /* Enter, Down, Enter, Enter */
    fresh();w.menu=1;w.race=2;w.row=AW_CM_ROW_OK;w.confirming=1;w.confirm_yes=0;
    g=goal(AW_CM_RACE,2,RACES,"Nord");
    assert(run(&g,out,sizeof out,&n)==0 && w.taken_race==2 && n==2);   /* Left lights Yes, Enter */
    /* closed with another race: failed, its rows named */
    fresh();w.menu=1;g=goal(AW_CM_RACE,2,RACES,"Nord");
    {aw_cm_key_t k;assert(AW_CmNext(&g,&w,&k,out,sizeof out)==1);}
    w.menu=0;w.taken_race=5;
    {aw_cm_key_t k;assert(AW_CmNext(&g,&w,&k,out,sizeof out)==-1 &&
                          !strcmp(out,"charactermenu: race Nord: FAILED: the race window closed with race row 5, not 2\n"));}
    /* the race window not open yet: waits */
    fresh();g=goal(AW_CM_RACE,2,RACES,"Nord");
    assert(run(&g,out,sizeof out,&n)==2 && !n);

    /* the class from every row of the choice and from a question opened by mistake (Escape back to the choice) */
    for(target=0;target<CLASSES;target+=4)for(row=0;row<4;row++){
        fresh();w.menu=2;w.class_window=AW_CM_CLASS_CHOICE;w.way_row=row;w.clas=7;
        g=goal(AW_CM_CLASS,target,CLASSES,"X");
        r=run(&g,out,sizeof out,&n);
        assert(r==0 && w.taken_class==target && strstr(out,"done (the class step took it)"));
        assert(n<=2+1+CLASSES/2+1+1);
    }
    fresh();w.menu=2;w.class_window=1;w.way_row=0;w.clas=0;
    g=goal(AW_CM_CLASS,3,CLASSES,"Barbarian");
    assert(run(&g,out,sizeof out,&n)==0 && w.taken_class==3 && n==1+1+1+3+1+1);   /* Escape, Down, Enter, 3 Right, Enter, Enter */

    /* every sign; the review */
    for(target=0;target<SIGNS;target++){
        fresh();w.menu=3;w.birth=6;
        g=goal(AW_CM_SIGN,target,SIGNS,"X");
        assert(run(&g,out,sizeof out,&n)==0 && w.taken_birth==target && n<=SIGNS/2+2);
    }
    fresh();w.menu=4;
    g=goal(AW_CM_REVIEW,0,0,"");
    assert(run(&g,out,sizeof out,&n)==0 && !strcmp(out,"charactermenu: review: done (the review took the character)\n") && n==2);

    /* a book window or the container strip over a character window: nothing pressed, the step fails and names it */
    fresh();w.menu=3;w.container=1;
    g=goal(AW_CM_SIGN,2,SIGNS,"Lady");
    assert(run(&g,out,sizeof out,&n)==-1 && !n && strstr(out,"FAILED: the container strip is over the birthsign window"));
    fresh();w.menu=1;w.reader=1;
    g=goal(AW_CM_RACE,2,RACES,"Nord");
    assert(run(&g,out,sizeof out,&n)==-1 && !n &&
           !strcmp(out,"charactermenu: race Nord: FAILED: a book window is over the race window (it takes no key)\n"));

    /* the press limit: a window that never takes the key */
    fresh();w.menu=3;w.birth=0;
    g=goal(AW_CM_SIGN,1,SIGNS,"Lady");
    {aw_cm_key_t k;int i;for(i=0;i<AW_CM_PRESSES;i++)assert(AW_CmNext(&g,&w,&k,out,sizeof out)==1);
     assert(AW_CmNext(&g,&w,&k,out,sizeof out)==-1 &&
            !strcmp(out,"charactermenu: sign Lady: FAILED: 96 keys pressed and the birthsign window has not taken it\n"));}

    /* the names */
    assert(AW_CmMatch("nord","nord","Nord") && AW_CmMatch("NORD","nord","Nord") && !AW_CmMatch("nor","nord","Nord"));
    assert(AW_CmMatch("The_Steed","charioteer","The Steed") && AW_CmMatch("steed","charioteer","The Steed"));
    assert(AW_CmMatch("charioteer","charioteer","The Steed") && AW_CmMatch("Dark_Elf","dark elf","Dark Elf"));
    assert(!AW_CmMatch("","nord","Nord"));
    {char t[64];assert(AW_CmNameOk("Test_Name",t,sizeof t) && !strcmp(t,"Test Name"));
     assert(!AW_CmNameOk("bad;name",t,sizeof t) && !AW_CmNameOk("",t,sizeof t));
     assert(!AW_CmNameOk("abcdefghijklmnopqrstuvwxyzabcdefg",t,sizeof t));}
    puts("charactermenu: the name, the hint, every race from every row, the boxes, the class from every row of the "
         "choice, every sign, the review, the waits, the failures and the names");
    return 0;
}
