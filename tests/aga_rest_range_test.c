/* SPDX-License-Identifier: GPL-2.0-or-later
 * REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75, WAIT-DURING-COMBAT-36: a rest or a wait is refused for enemies by the
 * original's rule, through the one check every rest and wait asks.
 *
 * Built by tests/test_rest_range.py the way tests/test_combat_music.py builds aga_combat_music_test.c (the same
 * sources, defines and flags, around aga_combat_test.c's synthetic server, included below with its main renamed), with
 * the real rest window (aw_wait.c AW_RestOpen: T and the wait window open it, and so do dbg rest and dbg wait; a bed
 * opens it with its reference) and the rest rules (aw_rest_rules.c). The console's lines are kept here.
 *
 * The original's rule (OpenMW 0.51, read): worldimp.cpp canRest 2281-2310 sets Rest_EnemiesAreNearby from
 * player.cpp enemiesNearby 234-236 (T and the wait window: waitdialog.cpp setPtr 88-108, sNotifyMessage2), and a bed
 * asks the same before anything but the werewolf's refusal (mechanicsmanagerimp.cpp sleepInBed 927-939). That is
 * actors.cpp getEnemiesNearby 2297-2318: every actor within the actors processing range (getObjectsInRange 2125-2134:
 * the whole 3D distance, the range counted; 7168 original units, settings-default.cfg), not dead, not a pure water
 * creature (tested before anything else: CHANGELOG bug #3542), that fights the player (aisequence.cpp isInCombat:
 * a fleeing fighter keeps its combat package, aicombat.cpp 201-204 and 345-354) or that would attack him (combat.cpp
 * isAggressive 623-647: its Fight term, getFightTerm 556-565, of 100 or more, never a follower by that). The game's
 * settings: iFightDistanceBase 20, fFightDistanceMultiplier 0.005, fFightDispMult 0.2 (Morrowind.esm), iWerewolfFightMod
 * 100 (Tribunal.esm, Bloodmoon.esm). The engine's distances are a quarter of the original's: 7168 original units are
 * 1792 of the engine's.
 *
 * Only functions the engine had before the change are called (AW_RestOpen, AW_RestWake, the combat fixture's), so this
 * file also builds against the engine before it (AMIWIND_RUNTIME_SOURCE) and fails there by its checks: there a fighter
 * at any distance refused (AW_CombatHostiles()>0), a pure water creature's fight too, and the console named no fighter.
 */
#include <stdarg.h>
#define main aga_combat_main
#define Con_Printf aga_combat_con_printf      /* the base fixture's counter: replaced below by one that keeps the text */
#include "aga_combat_test.c"
#undef Con_Printf
#undef main
#include "aw_actors.h"                        /* AW_CombatTestEngage */
#include "aw_actorstate.h"                    /* AWR_SWIMS */
#include "aw_rest.h"
#include "aw_state.h"
#include "aw_move.h"

static char log_text[16384],subtitle[256];static int log_len;
void Con_Printf(char *f,...){
    char line[1024];va_list ap;int n;
    va_start(ap,f);n=vsnprintf(line,sizeof(line),f,ap);va_end(ap);
    printed++;
    if(n<0)return;
    n=(int)strlen(line);
    if(log_len+n<(int)sizeof(log_text)){memcpy(log_text+log_len,line,(size_t)n+1);log_len+=n;}
}
static void log_clear(void){log_len=0;log_text[0]=0;}

/* the engine around the rest window (aw_wait.c), as aga_wait_test.c stands it in: no story lock, no reader, the clock
 * running, the window's date line, the player's carried load, no birthsign, no faction, the subtitle kept */
void IN_AWClearButtons(void){}
void Con_ToggleConsole_f(void){}
int AW_StoryRestricted(void){return 0;}
int AW_StoryMenus(void){return 0;}
int AW_CharacterActive(void){return 0;}
int AW_ReaderActive(void){return 0;}
int AW_ClockEnsure(void){return 1;}
void AW_ClockDate(int *year,int *month,int *day,int *hour,int *minute){*year=427;*month=8;*day=16;*hour=9;*minute=0;}
int AW_ClockDays(void){return 0;}
int AW_DateNameSet(const char *key,const char *text){(void)key;(void)text;return 1;}
int AW_DateText(int form,int32_t days,int hour,int minute,char *out,int capacity){
    (void)form;(void)days;(void)hour;(void)minute;snprintf(out,(size_t)capacity,"16 Last Seed");return 1;}
void AW_MovePlayerInputs(aw_move_inputs_t *in){memset(in,0,sizeof(*in));in->strength=50;}
aw_birth_t aw_births[16];int aw_birth_count;
aw_state_t aw_state;
int32_t AW_StateGet(const aw_state_t *state,int kind,const char *id){(void)state;(void)kind;(void)id;return 0;}
int AW_StandingRank(const char *faction){(void)faction;return -1;}
void AW_UISubtitle(const char *a,const char *b,double d){(void)a;(void)d;snprintf(subtitle,sizeof(subtitle),"%s",b);}
/* a rest's end (aw_wait.c rest_finish: no rest runs here): the level-up after it (aw_levelup.c) and dbg events box's
 * hook (aw_msgbox.c) */
int AW_LevelupRested(void){return 0;}
/* the Vivec Arena duel's refusal of Wait and Rest (aw_wait.c, aw_arena.c) asks aga_combat_test.c's own AW_ArenaActive: no
 * duel runs here */
void (*aw_event_box)(const char *who,const char *text,const char *const *buttons,int count);

/* An actor near the player who fights nobody, as aw_ambient.c's slots hold it, read with the rule the slots' reading
 * ends in (aw_rest_rules.c AW_RestEnemyNear on its Fight term, aw_combat_rules.c AW_CombatFightRating with the game's
 * settings): the golden saint of Ald Daedroth's Antechamber (reference 299040, Fight 90, a creature: disposition 50),
 * SAINT original units from the player, none when SAINT is below 0. aw_ambient.c's own reading of each actor (its
 * distance, Fight now, disposition, the aggro distance, follower, pure water) is pinned in tests/test_levelup.py. */
static float saint=-1;
int AW_AmbientEnemiesNearby(edict_t *p,char *first,int size){
    static const float values[AW_COMBAT_AI_COUNT]={20,.005f,.2f,7,.3f,2,1};
    aw_combat_ai_t ai;aw_rest_actor_t a;int i;
    (void)p;if(first && size>0)first[0]=0;
    if(saint<0)return 0;
    memset(&ai,0,sizeof(ai));
    for(i=0;i<AW_COMBAT_AI_COUNT;i++)AW_CombatAiSet(&ai,AW_CombatAiName(i),values[i]);
    memset(&a,0,sizeof(a));a.distance=saint;a.rating=AW_CombatFightRating(&ai,90,50,saint);
    if(!AW_RestEnemyNear(&a))return 0;
    if(first && size>0)snprintf(first,(size_t)size,"Golden Saint (reference 299040, Fight term %d at %.0f units)",a.rating,
                                (double)saint);
    return 1;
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
/* T (and the wait window, dbg rest, dbg wait), or a bed with the reference BED: 1 when the window opened (then closed
 * again), 0 when refused; the console's lines of it kept in log_text */
static int rest_opens(unsigned long bed){
    int opened;
    subtitle[0]=0;log_clear();
    opened=AW_RestOpen(bed);
    if(opened){assert(key_dest==key_menu && AW_RestWake() && key_dest==key_game);}
    else printf("  refused: %s\n  console: %s",subtitle,log_text[0]?log_text:"(nothing)\n");
    return opened;
}
static int refused_for_enemies(unsigned long bed){
    return !rest_opens(bed) && strstr(subtitle,"You can't rest here enemies are nearby.")!=NULL;
}
static void calm(void){run("aw_combat_cmd calm");tick(1);assert(!AW_CombatHostiles());}

int main(void){
    edict_t *p=&edicts[1],*a=&edicts[2],*b=&edicts[3],*c=&edicts[4];int i,k;
    setvbuf(stdout,NULL,_IONBF,0);
    /* the base fixture's data files (aga_combat_test.c main), in the folder the test module runs this in */
    strcpy(dir,"data");mkdir(dir,0700);
    {char sub[96];sprintf(sub,"%s/combat",dir);mkdir(sub,0700);sprintf(sub,"%s/levelup",dir);mkdir(sub,0700);}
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
    /* the rest data (tools/prepare_levelup.py rest_text's form): the settings, no lines of its own (the window then
     * shows the game's words as the engine keeps them), no no-sleep cell */
    write_file("levelup/rest.txt","AWRS1\nset fRestMagicMult 0.15\nset fEndFatigueMult 0.04\nset fFatigueReturnBase 2.5\n"
        "set fFatigueReturnMult 0.02\nset fSleepRandMod 0.25\nset fSleepRestMod 0.3\nset fEncumbranceStrMult 5\n");
    write_actors();
    {char from[160],to[160];sprintf(from,"%s/actors.txt",dir);sprintf(to,"%s/combat/actors.txt",dir);assert(!rename(from,to));}
    pr_strings=strings;progs=&program;program.entityfields=sizeof(entvars_t)/4;
    sv.active=1;sv.edicts=edicts;sv.num_edicts=8;sv.models[1]=&model;model.numframes=31;sv.time=1;
    svs.maxclients=1;svs.clients=&client;client.edict=p;client.active=client.spawned=1;cls.state=ca_connected;key_dest=key_game;
    fields[0][2]._float=.9f;
    p->v.origin[2]=16.625f;p->v.mins[2]=-16.625f;p->v.maxs[0]=7.32f;p->v.health=60;
    p->v.flags=(float)(FL_GODMODE|FL_ONGROUND);      /* the player lives through every case, on the ground */
    p->v.movetype=MOVETYPE_WALK;p->v.waterlevel=0;
    aw_character.valid=1;for(i=0;i<8;i++)aw_character.attributes[i]=50;for(i=0;i<27;i++)aw_character.skills[i]=30;
    aw_character.current[0]=aw_character.maximum[0]=60;aw_character.current[2]=aw_character.maximum[2]=200;
    a->v.classname=add_string("aw_npc");a->v.netname=add_string("Mevil Molor");a->v.modelindex=1;
    a->v.solid=SOLID_BBOX;a->v.nextthink=2;a->v.think=7;
    a->v.mins[0]=-7.32f;a->v.mins[1]=-7.12f;a->v.maxs[0]=7.32f;a->v.maxs[1]=7.12f;a->v.maxs[2]=33.25f;
    fields[2][3].string=add_string("mevil molor");
    AW_CombatInit();aw_combat_result=result;aw_combat_voice=bark;
    run("aw_combat_cmd seed 777");
    for(k=2;k<=4;k++){
        edict_t *e=&edicts[k];
        if(k>2){*e=edicts[2];fields[k][3].string=fields[2][3].string;}
        e->free=0;fields[k][4]._float=(float)(1000+k);   /* aw_ref: references 1002, 1003, 1004 */
    }
    c->v.netname=add_string("Slaughterfish");
    p->v.origin[0]=p->v.origin[1]=0;

    printf("=== C: controls ===\n");
    CHECK(rest_opens(0),"C1 control: no one near: T opens the rest window");
    CHECK(rest_opens(999),"C2 control: no one near: a bed opens it");

    printf("=== R: a fighter of the player's, within and beyond the actors processing range (7168 original units) ===\n");
    fighter_at(a,-200,0);
    assert(AW_CombatTestEngage(a,0));
    player_at(a,800);
    CHECK(refused_for_enemies(0),"R1 a fighter 800 units away: T is refused with the game's line");
    CHECK(strstr(log_text,"Rest refused: enemies near: Mevil Molor (reference 1002, fighting you at 800 units)\n")!=NULL,
          "R2 the console names the fighter, its reference and its distance");
    CHECK(refused_for_enemies(999),"R3 a bed is refused the same");
    player_at(a,7160);
    CHECK(refused_for_enemies(0) && refused_for_enemies(999),"R4 one 7160 units away still refuses T and a bed");
    player_at(a,7180);
    CHECK(AW_CombatHostiles()==1 && rest_opens(0),"R5 one 7180 units away does not refuse T; its fight goes on (its slot)");
    CHECK(rest_opens(999),"R6 nor a bed");
    player_at(a,12000);
    CHECK(rest_opens(0) && rest_opens(999),"R7 one 12,000 units away (a dbg tp) refuses neither");

    printf("=== N: the nearest of two fighters is named ===\n");
    fighter_at(b,a->v.origin[0]-500,0);   /* 2000 original units behind it, on the line from the player */
    assert(AW_CombatTestEngage(b,0));
    player_at(a,800);
    CHECK(refused_for_enemies(0) && strstr(log_text,"Mevil Molor (reference 1002, fighting you at 800 units)")!=NULL,
          "N1 two fighters, 800 and about 2800 units away: the nearer is named");
    player_at(a,12000);
    CHECK(rest_opens(0),"N2 both beyond the range: T opens");
    calm();

    printf("=== F: a fighter that fled keeps its fight, within the range ===\n");
    fighter_at(a,-300,0);p->v.origin[0]=p->v.origin[1]=0;
    assert(AW_CombatTestEngage(a,0));
    walled=1;                              /* the fixture's walls: no step of its succeeds, so it cannot reach you */
    for(i=0;i<3000 && !AW_CombatActorFleeing(a);i++)tick(1);
    printf("  it fled after %d frames\n",i);
    CHECK(AW_CombatActorFleeing(a) && AW_CombatHostiles()==1,"F1 it cannot reach you, flees and keeps its fight");
    player_at(a,1000);
    CHECK(refused_for_enemies(0),"F2 fleeing 1000 units away: T is refused");
    player_at(a,7180);
    CHECK(AW_CombatActorFleeing(a) && rest_opens(0),"F3 fleeing 7180 units away: T opens");
    walled=0;calm();

    printf("=== W: a pure water creature's fight ===\n");
    memset(&kinds_record,0,sizeof(kinds_record));kinds_record.kind=1;kinds_record.record_flags=AWR_SWIMS;kinds_actor=c;
    fighter_at(c,-200,0);p->v.origin[0]=p->v.origin[1]=0;
    assert(AW_CombatTestEngage(c,0));
    player_at(c,800);
    CHECK(AW_PlayerInCombat() && AW_CombatHostiles()==1,
          "W1 control: a creature that only swims fights you 800 units away: it counts as a fight (music, books, saves)");
    CHECK(rest_opens(0) && rest_opens(999),"W2 it does not stop T or a bed (getEnemiesNearby skips a pure water creature)");
    kinds_actor=NULL;calm();

    printf("=== A: an actor near who would attack and is not fighting (the golden saint, Fight 90) ===\n");
    p->v.origin[0]=p->v.origin[1]=0;
    saint=2000;
    CHECK(refused_for_enemies(0) && strstr(log_text,"Rest refused: enemies near: Golden Saint (reference 299040, Fight "
          "term 100 at 2000 units)\n")!=NULL,"A1 2000 units away (Fight term 100): T is refused, and the console names it");
    CHECK(refused_for_enemies(999),"A2 a bed the same");
    saint=2001;
    CHECK(rest_opens(0) && rest_opens(999),"A3 2001 units away (Fight term 99): T and a bed open");
    fighter_at(a,-200,0);assert(AW_CombatTestEngage(a,0));player_at(a,7180);
    CHECK(rest_opens(0),"A4 with a fighter beyond the range as well: T opens");
    saint=1500;
    CHECK(refused_for_enemies(0) && strstr(log_text,"Golden Saint (reference 299040, Fight term 102 at 1500 units)")!=NULL,
          "A5 the saint 1500 units away and the fighter beyond the range: refused, the saint named");
    player_at(a,3000);
    CHECK(refused_for_enemies(0) && strstr(log_text,"Mevil Molor (reference 1002, fighting you at 3000 units)")!=NULL,
          "A6 a fighter within the range is named before an actor who would attack");
    saint=-1;calm();

    printf("=== D: the dead ===\n");
    fighter_at(a,-200,0);assert(AW_CombatTestEngage(a,0));player_at(a,800);
    AW_CombatSpellHit(a,0,1);tick(1);
    CHECK(rest_opens(0),"D1 control: a fighter killed 800 units away does not refuse T");

    printf("VERDICT: %d passed, %d failed\n",passes,failures);
    return failures!=0;
}
