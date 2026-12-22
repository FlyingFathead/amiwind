/* SPDX-License-Identifier: GPL-2.0-or-later
 * COMBAT-MUSIC-NEVER-ENDS-65: the battle music ends when the fight is over.
 *
 * Built by tests/test_combat_music.py the way tests/test_combat.py builds aga_combat_test.c (the same sources, defines
 * and flags), around that fixture's synthetic server (included below with its main renamed). The console's lines are
 * kept here (Con_Printf below) so the readout and dbg combat music are read as the player reads them.
 *
 * OpenMW's rule (OpenMW 0.51, read): the battle playlist plays while any actor within the actors processing range of the
 * player has a combat target (files/data/scripts/omw/music/actor.lua 14-22, files/data-mw/scripts/omw/music/music.lua
 * 55-63 and 122-123), the range being 7168 original units, the whole 3D distance (settings-default.cfg; mwlua/types/
 * actor.cpp isInActorsProcessingRange 388-405); the player's own "in combat" for books, alchemy, repair and soul gems is
 * the same set (mwworld/player.cpp 229-232, mwmechanics/actors.cpp getActorsFighting 2276-2295). A fleeing or
 * unreachable actor keeps its combat package (aicombat.cpp 201-204, 345-354), so in OpenMW it keeps the music while it
 * stays within the range; the explore playlist returns the frame after the last one (music.lua 125-146).
 *
 * The engine: a fighter counts within the range (before, at any distance: a fighter left far behind held the music for
 * good), and the battle music alone has a hold on top, an AmiWind presentation rule: a fighter that fled (it cannot
 * reach the player, cannot fight it, or fled by its Flee rating) stops holding the battle music 10 seconds after its
 * flight unless it attacked, a blow or spell passed between it and the player, or it came nearer since; dbg combat music
 * hold 0 gives OpenMW's rule alone. The fight itself goes on as OpenMW's.
 *
 * Only functions the engine had before the change are called, so this file also builds against the engine before it
 * (AMIWIND_RUNTIME_SOURCE) and fails there by its checks: R2 to R5, H1, H3, D1, D2, S1, S2, A1, O2 and O3 (13 of 25).
 */
#include <stdarg.h>
#define main aga_combat_main
#define Con_Printf aga_combat_con_printf      /* the base fixture's counter: replaced below by one that keeps the text */
#include "aga_combat_test.c"
#undef Con_Printf
#undef main
#include "aw_actors.h"                        /* AW_CombatTestEngage */

static char log_text[8192],music_end_line[400];static int log_len;
void Con_Printf(char *f,...){
    char line[1024];va_list ap;int n;
    va_start(ap,f);n=vsnprintf(line,sizeof(line),f,ap);va_end(ap);
    printed++;
    if(n<0)return;
    n=(int)strlen(line);
    if(strstr(line,"the battle music ends")){
        int m=n<(int)sizeof(music_end_line)-1?n:(int)sizeof(music_end_line)-1;
        memcpy(music_end_line,line,(size_t)m);music_end_line[m]=0;
    }
    if(log_len+n<(int)sizeof(log_text)){memcpy(log_text+log_len,line,(size_t)n+1);log_len+=n;}
}
static void log_clear(void){log_len=0;log_text[0]=0;}
static int count_of(const char *text,const char *words){
    int n=0;const char *at=text;while((at=strstr(at,words))!=NULL){n++;at+=strlen(words);}return n;
}

static int failures,passes;
#define CHECK(cond,text) do{int ok_=(cond)!=0;printf("%s  %s\n",ok_?"PASS":"FAIL",text);if(ok_)passes++;else failures++;}while(0)
#define ORIGINAL .25f        /* game units per original unit (aw_combat.c SCALE) */

/* the player DISTANCE original units from the fighter E along x (the whole 3D distance of their origins) */
static void player_at(edict_t *e,float distance){
    edict_t *p=&edicts[1];float dz=p->v.origin[2]-e->v.origin[2],d=distance*ORIGINAL;
    p->v.origin[0]=e->v.origin[0]+(float)sqrt(d*d-dz*dz);p->v.origin[1]=e->v.origin[1];
}
static void fighter_at(edict_t *e,float x,float y){e->v.origin[0]=x;e->v.origin[1]=y;e->v.origin[2]=0;}
/* the first time (sv.time) each of the two fighters is seen fleeing, N frames at most; the later of the two, -1 never */
static double both_fled(edict_t *a,edict_t *b,int n){
    double ta=-1,tb=-1;int i;
    for(i=0;i<n && (ta<0 || tb<0);i++){
        tick(1);
        if(ta<0 && AW_CombatActorFleeing(a))ta=sv.time;
        if(tb<0 && AW_CombatActorFleeing(b))tb=sv.time;
    }
    if(ta<0 || tb<0)return -1;
    return ta>tb?ta:tb;
}
/* frames until the battle music is switched off (N at most); the time from FROM, -1 never */
static double music_ends_after(double from,int n){
    int off0=music_off,i;
    for(i=0;i<n && music_off==off0;i++)tick(1);
    return music_off!=off0?sv.time-from:-1;
}

int main(void){
    edict_t *p=&edicts[1],*a=&edicts[2],*b=&edicts[3];int i,k,on0,off0;unsigned long swings0;double last,ended;
    setvbuf(stdout,NULL,_IONBF,0);
    /* the base fixture's data files (aga_combat_test.c main), in the folder the test module runs this in */
    strcpy(dir,"data");mkdir(dir,0700);
    {char sub[96];sprintf(sub,"%s/combat",dir);mkdir(sub,0700);}
    write_file("combat/settings.txt","AWCS1\nfFatigueBase 1.25\nfFatigueMult 0.5\nfCombatDistance 128\nfHandToHandReach 1\n"
        "fMinHandToHandMult 0.1\nfMaxHandToHandMult 0.5\nfHandtoHandHealthPer 0.1\nfDamageStrengthBase 0.5\n"
        "fDamageStrengthMult 0.1\nfCombatArmorMinMult 0.25\nfCombatKODamageMult 1.5\nfCombatCriticalStrikeMult 4\n"
        "fKnockDownMult 0.5\niKnockDownOddsBase 50\niKnockDownOddsMult 50\nfFatigueAttackBase 2\nfFatigueAttackMult 0\n"
        "fWeaponFatigueMult 0.25\nfFatigueReturnBase 2.5\nfFatigueReturnMult 0.02\nfUnarmoredBase1 0.1\nfUnarmoredBase2 0.065\n"
        "iBlockMinChance 10\niBlockMaxChance 50\nfSwingBlockBase 1\nfSwingBlockMult 1\nfBlockStillBonus 1.25\n"
        "fFatigueBlockBase 4\nfFatigueBlockMult 0\nfWeaponFatigueBlockMult 1\nfCombatBlockLeftAngle -90\n"
        "fCombatBlockRightAngle 30\nfCombatDelayNPC 0.1\nfNPCHealthBarTime 3\nfNPCHealthBarFade 0.5\nfWeaponDamageMult 0.1\n"
        "fCombatAngleXY 60\nfCombatAngleZ 60\nfCombatInvisoMult 0.2\n"
        "anim knockdown 2.667\nanim block 1.333 0.25\n"
        "sound health combat/health.wav\nsound miss combat/miss.wav\n");
    write_actors();
    {char from[160],to[160];sprintf(from,"%s/actors.txt",dir);sprintf(to,"%s/combat/actors.txt",dir);assert(!rename(from,to));}
    pr_strings=strings;progs=&program;program.entityfields=sizeof(entvars_t)/4;
    sv.active=1;sv.edicts=edicts;sv.num_edicts=8;sv.models[1]=&model;model.numframes=31;sv.time=1;
    svs.maxclients=1;svs.clients=&client;client.edict=p;client.active=client.spawned=1;cls.state=ca_connected;key_dest=key_game;
    fields[0][2]._float=.9f;
    p->v.origin[2]=16.625f;p->v.mins[2]=-16.625f;p->v.maxs[0]=7.32f;p->v.health=60;
    p->v.flags=(float)FL_GODMODE;                    /* the player lives through every case */
    aw_character.valid=1;for(i=0;i<8;i++)aw_character.attributes[i]=50;for(i=0;i<27;i++)aw_character.skills[i]=30;
    aw_character.current[0]=aw_character.maximum[0]=60;aw_character.current[2]=aw_character.maximum[2]=200;
    a->v.classname=add_string("aw_npc");a->v.netname=add_string("Mevil Molor");a->v.modelindex=1;
    a->v.solid=SOLID_BBOX;a->v.nextthink=2;a->v.think=7;
    a->v.mins[0]=-7.32f;a->v.mins[1]=-7.12f;a->v.maxs[0]=7.32f;a->v.maxs[1]=7.12f;a->v.maxs[2]=33.25f;
    fields[2][3].string=add_string("mevil molor");
    AW_CombatInit();aw_combat_result=result;aw_combat_voice=bark;
    run("aw_combat_cmd seed 777");
    for(k=2;k<=3;k++){
        edict_t *e=&edicts[k];
        if(k>2){*e=edicts[2];fields[k][3].string=fields[2][3].string;}
        e->free=0;fields[k][4]._float=(float)(1000+k);
    }
    p->v.origin[0]=p->v.origin[1]=0;

    printf("=== R: OpenMW's processing range, 7168 original units ===\n");
    fighter_at(a,-200,0);fighter_at(b,-200,1000);   /* b stays out of the fight until H */
    assert(AW_CombatTestEngage(a,0));
    tick(1);
    CHECK(music_on==1 && AW_PlayerInCombat(),"R0 control: a fighter 800 units away: the battle music plays at once");
    fighter_at(a,-200,0);player_at(a,7160);
    CHECK(AW_PlayerInCombat(),"R1 a fighter 7160 units away counts (within OpenMW's actors processing range)");
    player_at(a,7180);
    CHECK(!AW_PlayerInCombat() && AW_CombatHostiles()==1,"R2 one 7180 units away does not count; its fight goes on (its slot)");
    player_at(a,12000);off0=music_off;music_end_line[0]=0;
    tick(1);
    printf("  readout: %s",music_end_line[0]?music_end_line:"(none)\n");
    CHECK(music_off==off0+1,"R3 the player taken 12,000 units away (a dbg tp): the battle music ends in the next frame");
    p->v.origin[0]=0;p->v.origin[1]=0;fighter_at(a,-200,0);on0=music_on;
    tick(1);
    CHECK(music_on==on0+1 && AW_PlayerInCombat(),"R4 back within the range: the battle music plays again");
    CHECK(strstr(music_end_line,"1 still fighting you, 1 beyond 7168 units, 0 fled")!=NULL,
          "R5 the readout says why it ended: the fighter is beyond the range");

    printf("=== H: the hold: two fighters that cannot reach you ===\n");
    run("aw_combat_cmd calm");tick(1);
    fighter_at(a,-300,0);fighter_at(b,-300,120);p->v.origin[0]=p->v.origin[1]=0;
    assert(AW_CombatTestEngage(a,0) && AW_CombatTestEngage(b,0));
    on0=music_on;tick(1);
    CHECK(music_on==on0+1 && AW_CombatHostiles()==2,"H0 control: two fighters 1200 and 1290 units away: the battle music plays");
    walled=1;                                    /* the fixture's walls: no step of theirs succeeds */
    last=both_fled(a,b,3000);
    printf("  both fled by %.2f s (fixture clock)\n",last);
    CHECK(last>0 && AW_CombatHostiles()==2,"H1a both cannot reach you and flee, and keep their fight");
    music_end_line[0]=0;
    ended=music_ends_after(last,1000);
    printf("  the battle music ended %.2f s after the later flight\n  readout: %s",ended,music_end_line[0]?music_end_line:"(none)\n");
    CHECK(ended>=9.99 && ended<=10.05,"H1 the battle music ends 10 s after the later flight (the hold's default)");
    CHECK(AW_PlayerInCombat() && AW_CombatHostiles()==2,
          "H2 the fight goes on as OpenMW's: both still count for books, saves and waiting");
    CHECK(strstr(music_end_line,"2 still fighting you, 0 beyond 7168 units, 2 fled 10 s ago")!=NULL,
          "H3 the readout says why it ended: both fled 10 s ago");
    on0=music_on;tick(250);
    CHECK(music_on==on0,"H4 and stays off while they go on failing to reach you (5 s more)");

    printf("=== D: dbg combat music ===\n");
    log_clear();run("aw_combat_cmd music");
    printf("%s",log_text);
    CHECK(strstr(log_text,"Battle music: not playing (aw_combat_music on); 0 of the 2 fighting you hold it, 0 beyond 7168 "
                 "units, 2 fled long ago; hold 10 s")!=NULL,"D1 dbg combat music: the state, the counts and the hold");
    CHECK(count_of(log_text," units away, fled ")==2 && count_of(log_text,": no longer holds the music")==2,
          "D2 and each fighter: its distance, since when and why it fled, and that it no longer holds the music");

    printf("=== S: a blow or a spell between you and a fighter that fled ===\n");
    on0=music_on;
    AW_CombatSpellHit(a,AW_CombatFighter(a)->health,1);   /* the player's harmful spell reaches it: a hit attempt */
    tick(1);
    CHECK(music_on==on0+1,"S1 your harmful spell reaches one: it holds the battle music again");
    /* its next flight: it stands out its last one first (a flight's 3 s), then chases and finds no way again */
    for(i=0;i<1000 && AW_CombatActorFleeing(a);i++)tick(1);
    last=-1;for(i=0;i<1000 && last<0;i++){tick(1);if(AW_CombatActorFleeing(a))last=sv.time;}
    ended=music_ends_after(last,1000);
    printf("  it fled again at %.2f s; the battle music ended %.2f s later\n",last,ended);
    CHECK(last>0 && ended>=9.99 && ended<=10.05,"S2 still unable to reach you, it flees again: the music ends 10 s after");

    printf("=== A: fighters that come nearer ===\n");
    walled=0;on0=music_on;swings0=AW_CombatStats()->npc_swings;
    for(i=0;i<1000 && music_on==on0;i++)tick(1);
    printf("  the battle music again after %.2f s; their swings so far %lu\n",i*host_frametime,AW_CombatStats()->npc_swings-swings0);
    CHECK(music_on==on0+1 && AW_CombatStats()->npc_swings==swings0,
          "A1 the walls gone, they come at you: the battle music plays again before their first swing");
    off0=music_off;for(i=0;i<500;i++)tick(1);
    CHECK(music_off==off0 && AW_CombatStats()->npc_swings>swings0,"A2 control: and plays on while they fight you (10 s)");

    printf("=== K: dead fighters ===\n");
    off0=music_off;
    AW_CombatSpellHit(a,0,1);tick(1);
    CHECK(music_off==off0 && AW_CombatHostiles()==1,"K1 control: one dies: the other holds the battle music");
    AW_CombatSpellHit(b,0,1);tick(1);
    CHECK(music_off==off0+1 && AW_CombatHostiles()==0 && !AW_PlayerInCombat(),"K2 control: the last dies: the battle music ends");

    printf("=== C: a door ===\n");
    for(k=2;k<=3;k++){edict_t *e=&edicts[k];e->v.solid=SOLID_BBOX;}
    aw_combat_scene();fighter_at(a,-200,0);
    assert(AW_CombatTestEngage(a,0));on0=music_on;tick(1);
    CHECK(music_on==on0+1,"C0 control: a new fight plays the battle music");
    off0=music_off;aw_combat_scene();
    CHECK(music_off==off0+1 && AW_CombatHostiles()==0,"C1 control: a door's new map ends it at once");

    printf("=== O: dbg combat music hold 0, OpenMW's rule alone ===\n");
    run("aw_combat_cmd music hold 0");tick(1);
    fighter_at(a,-300,0);fighter_at(b,-300,120);p->v.origin[0]=p->v.origin[1]=0;
    for(k=2;k<=3;k++){edict_t *e=&edicts[k];e->v.solid=SOLID_BBOX;}
    assert(AW_CombatTestEngage(a,0) && AW_CombatTestEngage(b,0));
    on0=music_on;off0=music_off;tick(1);walled=1;
    last=both_fled(a,b,3000);
    tick(750);
    CHECK(last>0 && music_on==on0+1 && music_off==off0,
          "O1 control: two fighters that cannot reach you keep the battle music 15 s after their flight, as OpenMW's");
    log_clear();run("aw_combat_cmd music");
    CHECK(strstr(log_text,"Battle music: playing (aw_combat_music on); 2 of the 2 fighting you hold it")!=NULL &&
          strstr(log_text,"hold 0 s (0: OpenMW's rule")!=NULL,"O2 dbg combat music says hold 0 is OpenMW's rule");
    log_clear();run("aw_combat_cmd music hold 9999");
    CHECK(strstr(log_text,"hold 600 s")!=NULL,"O3 the hold is at most 600 s");
    run("aw_combat_cmd music hold 10");walled=0;

    printf("VERDICT: %d passed, %d failed\n",passes,failures);
    return failures!=0;
}
