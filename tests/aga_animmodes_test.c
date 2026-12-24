/* SPDX-License-Identifier: GPL-2.0-or-later
 * ANIM-ALL-CHARACTERS-57: every animation mode of the original (aw_animpick_rules.inc AW_PickModes), the verdict on a
 * table (AW_PickModeVerdict) and the first-person hands' poses (AW_PickHandsPose). The humanoid modes cover every group
 * of the humanoid tables (aga_animpick_groups.h) and each one's state plays its own group on a full table; a beast table,
 * a table without a section's key and a small creature table give the fallbacks of the rules; the hands pose the stance
 * groups of tools/prepare_hands.py. With an argument, every mode is written to that file, one tab-separated line each
 * (tests/test_anim_modes.py compares it with config/anim-modes.json and tools/anim_modes.py). */
#include <stdio.h>
#include <string.h>
#include "aw_animpick.h"
#include "aga_animpick_groups.h"

#define NG ((int)(sizeof(table_groups)/sizeof(table_groups[0])))
#define MAXM 256
static aw_pick_mode_t modes[MAXM];
static int nmodes,fails;
static const char *const *set;
static int set_n;
static const char *drop[4];          /* groups the table under test lacks (a beast's death4, death5) */
static const char *no_key;           /* a key the table lacks ("slash start"); NULL: every key */

static void fail(const char *what,const char *group,const char *variant,const char *more) {
    printf("FAIL %s: %s %s %s\n",what,group,variant?variant:"",more?more:"");fails++;
}
static void collect(const aw_pick_mode_t *m,void *c) {(void)c;if(nmodes<MAXM)modes[nmodes]=*m;nmodes++;}
static int dropped(const char *n) {int i;for(i=0;i<4;i++)if(drop[i] && !strcmp(drop[i],n))return 1;return 0;}
/* the common humanoid table: its plain names (the views' f: and d: groups are no modes of their own) */
static int original(void *c,const char *n) {
    int i;(void)c;
    if(dropped(n))return 0;
    for(i=0;i<NG;i++)if(!strcmp(table_groups[i],n))return 1;
    return 0;
}
static int in_set(void *c,const char *n) {int i;(void)c;for(i=0;i<set_n;i++)if(!strcmp(set[i],n))return 1;return 0;}
static int key_ok(void *c,const char *g,const char *k) {(void)c;(void)g;return !no_key || strcmp(k,no_key);}
static const aw_pick_mode_t *mode(int kind,const char *group,const char *variant) {
    int i;
    for(i=0;i<nmodes && i<MAXM;i++)
        if(modes[i].kind==kind && !strcmp(modes[i].group,group) && !strcmp(modes[i].variant,variant?variant:""))return &modes[i];
    fail("no such mode",group,variant,NULL);
    return &modes[0];
}
static void expect(const aw_pick_mode_t *m,aw_pick_has_t has,int verdict,const char *played) {
    char got[AW_PICK_NAME],why[64];int r=AW_PickModeVerdict(m,has,key_ok,NULL,got);
    if(r!=verdict || (played && strcmp(got,played))){
        snprintf(why,sizeof(why),"verdict %d played %s, wanted %d %s",r,got,verdict,played?played:"");
        fail("verdict",m->group,m->variant,why);
    }
}
static int distinct(int kind,int fp_only) {
    int i,j,n=0;
    for(i=0;i<nmodes;i++){
        int seen=0;
        if(modes[i].kind!=kind || (fp_only && !(modes[i].flags&AW_PMF_FP)))continue;
        for(j=0;j<i;j++)if(modes[j].kind==kind && (!fp_only || modes[j].flags&AW_PMF_FP) && !strcmp(modes[j].group,modes[i].group))seen=1;
        n+=!seen;
    }
    return n;
}
static void hands(const char *group,const char *variant,int posed,const char *stance,int part) {
    char st[AW_PICK_STANCE];int p=-1,r=AW_PickHandsPose(mode(AW_PK_HUMANOID,group,variant),st,&p);
    if(r!=posed || (posed && (strcmp(st,stance) || p!=part)))fail("hands pose",group,variant,st);
}

int main(int argc,char **argv) {
    static const char *const creature[]={"idle","idle2","walkforward","turnleft","attack1","attack2","hit1","death1",
                                         "knockdown","swimwalkforward"};
    static const char *const stances[]={"hh","1h","2c","2w","bow","xb","1t","light","sps","spt","sp","pp"};
    int n,i,j,fp=0,posed=0,first;char st[AW_PICK_STANCE],got[AW_PICK_NAME];FILE *out;

    /* the humanoid modes: 165 in all, over the 139 groups of the original's humanoid file */
    n=AW_PickModes(AW_PK_HUMANOID,collect,NULL);
    if(n!=165 || nmodes!=165)printf("FAIL humanoid modes: %d (visited %d), wanted 165\n",n,nmodes),fails++;
    if(distinct(AW_PK_HUMANOID,0)!=139)printf("FAIL humanoid groups: %d, wanted 139\n",distinct(AW_PK_HUMANOID,0)),fails++;
    if(distinct(AW_PK_HUMANOID,1)!=103)printf("FAIL first-person groups: %d, wanted 103\n",distinct(AW_PK_HUMANOID,1)),fails++;
    for(i=0;i<nmodes;i++){
        fp+=!!(modes[i].flags&AW_PMF_FP);
        if(!original(NULL,modes[i].group))fail("not a table group",modes[i].group,modes[i].variant,NULL);
        expect(&modes[i],original,AW_PV_PRESENT,modes[i].group);  /* each state plays its own group on a full table */
    }
    if(fp!=129)printf("FAIL first-person modes: %d, wanted 129\n",fp),fails++;
    /* every plain group of the humanoid tables is a mode, but the two dodges the build adds (skeletal_actor EXTRA_GROUPS)
     * and the beast file's second spellcast */
    for(i=0;i<NG;i++){
        int found=0;
        if(strchr(table_groups[i],':') || !strcmp(table_groups[i],"dodgel") || !strcmp(table_groups[i],"dodger") ||
           !strcmp(table_groups[i],"spellcast_2"))continue;
        for(j=0;j<nmodes;j++)if(!strcmp(modes[j].group,table_groups[i]))found=1;
        if(!found)fail("table group without a mode",table_groups[i],NULL,NULL);
    }
    /* a beast's table: no death4, death5 (base_animkna.nif): the random death picks among death1..3 */
    drop[0]="death4";drop[1]="death5";
    expect(mode(AW_PK_HUMANOID,"death4",NULL),original,AW_PV_FALLBACK,"death1");
    expect(mode(AW_PK_HUMANOID,"death5",NULL),original,AW_PV_FALLBACK,"death2");
    expect(mode(AW_PK_HUMANOID,"death3",NULL),original,AW_PV_PRESENT,"death3");
    drop[0]="walkforward2w";drop[1]="idlestorm";drop[2]="shield";drop[3]="torch";
    expect(mode(AW_PK_HUMANOID,"walkforward2w",NULL),original,AW_PV_FALLBACK,"walkforward2c");
    expect(mode(AW_PK_HUMANOID,"idlestorm",NULL),original,AW_PV_FALLBACK,"idle");
    expect(mode(AW_PK_HUMANOID,"shield","block"),original,AW_PV_MISSING,NULL);
    expect(mode(AW_PK_HUMANOID,"torch",NULL),original,AW_PV_MISSING,NULL);
    memset(drop,0,sizeof(drop));
    /* a table whose groups lack the slash's keys: the group is there, its section is not */
    no_key="slash start";
    expect(mode(AW_PK_HUMANOID,"weapononehand","slash"),original,AW_PV_NO_KEY,"weapononehand");
    expect(mode(AW_PK_HUMANOID,"weapononehand","chop"),original,AW_PV_PRESENT,"weapononehand");
    no_key=NULL;
    /* the hands: one pose per stance part, the chop's or the shot's swing; no gait, turn, jump, hit, slash or thrust */
    hands("idle1h",NULL,1,"1h",0);hands("weapononehand","equip",1,"1h",1);hands("weapononehand","unequip",1,"1h",2);
    hands("weapononehand","chop",1,"1h",3);hands("weapononehand","slash",0,NULL,0);hands("weapontwowide","thrust",0,NULL,0);
    hands("bowandarrow","shoot",1,"bow",3);hands("crossbow","shoot",1,"xb",3);hands("idlecrossbow",NULL,1,"xb",0);
    hands("throwweapon","shoot",1,"1t",3);hands("spellcast","touch",1,"spt",3);hands("spellcast","target",1,"sp",3);
    hands("spellcast","self",1,"sps",3);hands("idlespell",NULL,1,"sps",0);hands("pickprobe",NULL,1,"pp",3);
    hands("torch",NULL,1,"light",0);hands("handtohand","chop",1,"hh",3);hands("walkforward1h",NULL,0,NULL,0);
    hands("idle",NULL,0,NULL,0);hands("shield","block",0,NULL,0);hands("hit1",NULL,0,NULL,0);hands("death1",NULL,0,NULL,0);
    for(i=0;i<(int)(sizeof(stances)/sizeof(stances[0]));i++){
        int used=0,p;
        for(j=0;j<nmodes;j++)if(AW_PickHandsPose(&modes[j],st,&p) && !strcmp(st,stances[i]))used=1;
        if(!used)fail("hands stance without a mode",stances[i],NULL,NULL);
    }
    for(j=0;j<nmodes;j++){int p;posed+=AW_PickHandsPose(&modes[j],st,&p);}

    /* the creature modes: 61, over a small creature's table */
    first=nmodes;
    n=AW_PickModes(AW_PK_CREATURE,collect,NULL);
    if(n!=61 || nmodes-first!=61)printf("FAIL creature modes: %d, wanted 61\n",n),fails++;
    set=creature;set_n=(int)(sizeof(creature)/sizeof(creature[0]));
    expect(mode(AW_PK_CREATURE,"walkforward",NULL),in_set,AW_PV_PRESENT,"walkforward");
    expect(mode(AW_PK_CREATURE,"runforward",NULL),in_set,AW_PV_FALLBACK,"walkforward");
    expect(mode(AW_PK_CREATURE,"runleft",NULL),in_set,AW_PV_FALLBACK,"idle");     /* no gait that way: it stands */
    expect(mode(AW_PK_CREATURE,"attack2",NULL),in_set,AW_PV_PRESENT,"attack2");
    expect(mode(AW_PK_CREATURE,"attack3",NULL),in_set,AW_PV_FALLBACK,"attack1");
    expect(mode(AW_PK_CREATURE,"swimattack1",NULL),in_set,AW_PV_FALLBACK,"attack1");
    expect(mode(AW_PK_CREATURE,"swimhit2",NULL),in_set,AW_PV_FALLBACK,"hit1");
    expect(mode(AW_PK_CREATURE,"spellcast","self"),in_set,AW_PV_MISSING,NULL);
    expect(mode(AW_PK_CREATURE,"idle3",NULL),in_set,AW_PV_FALLBACK,"idle");
    expect(mode(AW_PK_CREATURE,"idleswim",NULL),in_set,AW_PV_FALLBACK,"idle");
    expect(mode(AW_PK_CREATURE,"swimrunforward",NULL),in_set,AW_PV_FALLBACK,"walkforward");
    expect(mode(AW_PK_CREATURE,"knockout",NULL),in_set,AW_PV_MISSING,NULL);
    expect(mode(AW_PK_CREATURE,"deathknockdown",NULL),in_set,AW_PV_FALLBACK,"death1");
    expect(mode(AW_PK_CREATURE,"death2",NULL),in_set,AW_PV_FALLBACK,"death1");
    if(AW_PickHandsPose(mode(AW_PK_CREATURE,"idle",NULL),st,&i))fail("creature hands pose","idle",NULL,NULL);
    if(AW_PickModes(AW_PK_COUNT,collect,NULL)!=0)printf("FAIL unknown kind gives modes\n"),fails++;
    if(strcmp(AW_PickFamilyName(AW_PFAM_CARRY),"carry") || AW_PickFamilyName(AW_PFAM_COUNT)[0])printf("FAIL family names\n"),fails++;
    (void)got;

    if(argc>1 && (out=fopen(argv[1],"w"))!=NULL){
        for(i=0;i<nmodes && i<MAXM;i++){
            int p=0,r=AW_PickHandsPose(&modes[i],st,&p);
            fprintf(out,"%s\t%s\t%s\t%s\t%d\t%d\t%s\t%d\n",modes[i].kind==AW_PK_CREATURE?"creature":"humanoid",
                    AW_PickFamilyName(modes[i].family),modes[i].group,modes[i].variant,!!(modes[i].flags&AW_PMF_FP),
                    !!(modes[i].flags&AW_PMF_NAMED),r?st:"",r?p:-1);
        }
        fclose(out);
    }
    printf("%d humanoid modes (%d first-person, %d posed by the hands), %d creature modes, %d failures\n",165,fp,posed,61,fails);
    return fails?1:0;
}
