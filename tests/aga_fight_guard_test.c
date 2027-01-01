/* SPDX-License-Identifier: GPL-2.0-or-later
 * When an automated fight holds its blow for a block (FIGHT-WAITS-BLOCK-WITH-FISTS-79): only when the block button raises
 * a shield with what he has in his hands. The combat code decides that (aw_combat.c AW_CombatGuardReady): a shield worn, a
 * one-handed weapon in the right hand, the held block chosen. Bare hands and a two-handed weapon block nothing. Up to
 * v0.0.79-dev2 the fight looked at the worn shield alone, held the button under every blow of the enemy, and struck only
 * between them.
 *
 * Real code: the fight (aw_fight.c and its rules) with the world of tests/aga_fight_camera_test.c, and the combat code's own
 * answer, its text taken out of aw_combat.c by tests/test_fight_guard.py (on a tree before it only the guard itself). */
#define main camera_main
#include "aga_fight_camera_test.c"
#undef main

/* ---- what the text out of aw_combat.c reads */
aw_fighter_t you;int you_valid,settings_ok=1,guard_key;
cvar_t block_cvar={"aw_combat_block","0"},combat_on={"aw_combat","1"};
int AW_CombatGuarding(void);
edict_t *player(void){return &ed[1];}
static aw_fighter_t character;          /* his own sheet, for the time no fight is on */
void AW_CombatPlayerSheet(aw_fighter_t *out){*out=character;}
float Cvar_VariableValue(char *name){return !strcmp(name,"aw_combat_block")?block_cvar.value:0;}

/* ---- the enemy's swing: on its way to the hit in every frame, or none */
static int winding;
int AW_CombatSwingClock(edict_t *e,float *seconds,float *hit,float *progress){
    *seconds=1;*hit=.5f;*progress=.2f;return winding && e==&ed[2];
}

enum {BARE=0,SHORT_BLADE=1,LONG_BLADE=2,CLAYMORE=3,AXE_TWO=8+1,THROWN=12};
static void armed(aw_fighter_t *f,int weapon,int shield){memset(f,0,sizeof(*f));f->weapon=weapon;f->shield=shield;f->health=100;}
static int sent(const char *key){return strstr(cbuf,key)!=NULL;}
static void frames(int n){while(n-->0 && aw_fight_frame){realtime+=host_frametime;aw_fight_frame();draw(OWN_EYES);}}
/* the fight in front of the skeleton for N frames */
static void fight_on(int all,int n){world(SKELETON,20);draw(OWN_EYES);typed(all,all?"once":"101");frames(n);}

static void row(const char *what,int weapon,int shield,int hold,int in_fight,int want_guard){
    char line[200];int all;
    for(all=1;all>=0;all--){
        const char *name=all?"fightallhostiles":"npcattack";
        armed(&you,weapon,shield);character=you;you_valid=in_fight;block_cvar.value=(float)hold;winding=1;guard_key=0;
        if(!in_fight)memset(&you,0,sizeof(you));
        fight_on(all,40);
        Q_snprintf(line,sizeof(line),"%s, %s: %s",what,name,want_guard?"the blow waits behind the shield":"he strikes, no button held");
        check(want_guard?sent("+aw_alt") && !sent("+attack"):sent("+attack") && !sent("+aw_alt"),line);
        guard_key=1;
        Q_snprintf(line,sizeof(line),"%s, %s: the button %s",what,name,want_guard?"raises the shield":"would raise nothing");
        check(!AW_CombatGuarding()==!want_guard,line);guard_key=0;
        over(all);
    }
}

int main(void){
    setvbuf(stdout,NULL,_IONBF,0);
    AW_FightInit();combat_on.value=1;       /* as registered */
    printf("-- hold to block\n");
    row("a long blade and a shield",LONG_BLADE,1,1,1,1);
    row("a short blade and a shield, no fight on yet",SHORT_BLADE,1,1,0,1);
    row("bare hands and a shield",BARE,1,1,1,0);
    row("bare hands and a shield, no fight on yet",BARE,1,1,0,0);
    row("a claymore, the shield on his back",CLAYMORE,1,1,1,0);
    row("a long blade alone",LONG_BLADE,0,1,1,0);
    printf("-- the automatic block\n");
    row("a long blade and a shield",LONG_BLADE,1,0,1,0);
    row("bare hands and a shield",BARE,1,0,1,0);
    printf("-- the shield breaks behind the guard, then the hands are emptied behind it\n");
    armed(&you,LONG_BLADE,1);you_valid=1;block_cvar.value=1;winding=1;
    fight_on(1,10);check(sent("+aw_alt") && !sent("+attack"),"behind the shield");
    cbuf_n=0;cbuf[0]=0;you.shield=0;frames(3);
    check(sent("-aw_alt") && sent("+attack"),"the shield gone: the button let go and the blow struck within three frames");over(1);
    armed(&you,LONG_BLADE,1);fight_on(1,10);check(sent("+aw_alt") && !sent("+attack"),"behind the shield again");
    cbuf_n=0;cbuf[0]=0;you.weapon=BARE;frames(3);
    check(sent("-aw_alt") && sent("+attack"),"the weapon gone: the same");over(1);
    printf("-- no blow coming\n");
    armed(&you,LONG_BLADE,1);winding=0;fight_on(1,40);check(sent("+attack") && !sent("+aw_alt"),"he strikes, the shield down");over(1);
    printf("VERDICT: %d passed, %d failed\n",passed,failed);
    return failed!=0;
}
