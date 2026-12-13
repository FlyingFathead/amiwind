/* SPDX-License-Identifier: GPL-2.0-or-later
 * The movement speed in the engine (aw_move.c with sv_user.c's SV_AirMove and
 * SV_WaterMove): superspeed gives exactly the old fixed speeds, the default
 * gives the original's speed from the LIVE character sheet (raising Athletics
 * or Speed raises it at once), the settings come from combat/settings.txt,
 * running and jumping cost fatigue, and the console command and variable are
 * registered (docs/PLAYER_MOVEMENT.md).
 */
#include "quakedef.h"
#include "aw_move.h"
#include "aw_character.h"
#include "aw_inventory.h"
#include <assert.h>

extern edict_t *sv_player;
extern float *velocity,*angles,*origin;
extern usercmd_t cmd;
extern float wishspeed;
extern void SV_AirMove(void);
extern void SV_WaterMove(void);
extern cvar_t sv_maxspeed,sv_accelerate;
extern void (*aw_move_after)(float seconds);
cvar_t sv_friction={"sv_friction","4"},sv_stopspeed={"sv_stopspeed","100"};
cvar_t cl_forwardspeed={"cl_forwardspeed","120"},cl_backspeed={"cl_backspeed","120"};
cvar_t cl_sidespeed={"cl_sidespeed","120"},cl_upspeed={"cl_upspeed","200"},cl_movespeedkey={"cl_movespeedkey","1.8"};
kbutton_t in_speed,in_sneak;
double host_frametime;
server_t sv;
server_static_t svs;
aw_character_t aw_character;
aw_race_t aw_races[16];
int aw_race_count;
/* ENCUMBRANCE-INCOMPLETE-61: the over-encumbered line (sNotifyMessage59; the image's text is not in this fixture, so the
 * engine's own copy of the game's line), the clock it is raised by, the inventory window's hook */
static char subtitle[128];static int subtitles;
void AW_UISubtitle(const char *name,const char *text,double seconds){(void)name;(void)seconds;strcpy(subtitle,text);subtitles++;}
int AW_LevelupGameText(const char *key,char *out,int size){(void)key;(void)out;(void)size;return 0;}
double realtime;
float (*aw_worldui_encumbrance)(float *capacity);
trace_t SV_Move(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,int type,edict_t *passedict)
{trace_t t;memset(&t,0,sizeof t);t.fraction=1;(void)start;(void)mins;(void)maxs;(void)end;(void)type;(void)passedict;return t;}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
void Con_Printf(char *fmt,...){va_list v;va_start(v,fmt);vprintf(fmt,v);va_end(v);}

/* The registry: what AW_MoveInit registers. */
static cvar_t *variables[4];static int variable_count;
static char commands[4][32];static xcommand_t handlers[4];static int command_count;
void Cvar_RegisterVariable(cvar_t *v){v->value=(float)atof(v->string);variables[variable_count++]=v;}
void Cvar_SetValue(char *name,float value){int i;for(i=0;i<variable_count;i++)if(!strcmp(variables[i]->name,name))variables[i]->value=value;}
void Cmd_AddCommand(char *name,xcommand_t f){strcpy(commands[command_count],name);handlers[command_count++]=f;}
static int argc;static char *argv[4];
int Cmd_Argc(void){return argc;}
char *Cmd_Argv(int i){return i<argc?argv[i]:"";}
static void run(const char *a,const char *b){
    int i;argc=0;argv[argc++]=(char *)a;if(b)argv[argc++]=(char *)b;
    for(i=0;i<command_count;i++)if(!strcmp(commands[i],a)){handlers[i]();return;}
    assert(0);
}

/* combat/settings.txt as the builder writes it (combat lines, then the move lines). */
static char settings_text[4096];
int COM_FOpenFile(char *name,FILE **file){
    FILE *f;int n=(int)strlen(settings_text);
    *file=NULL;
    if(strcmp(name,"combat/settings.txt") || !n)return -1;
    f=tmpfile();fwrite(settings_text,1,n,f);rewind(f);*file=f;return n;
}
/* The catalogue: one owned item, a cuirass of 30 (the item table's weight hook, aw_state.h) */
static int test_weight(const char *id,float *weight){
    if(strcmp(id,"cuirass"))return 0;
    *weight=30;return 1;
}
/* The player's fatigue as the combat module holds it. */
static float fatigue=200;static int knocked;
int AW_CombatPlayerKnocked(void){return knocked;}
float AW_CombatPlayerFatigue(float *maximum){if(maximum)*maximum=200;return fatigue;}
void AW_CombatPlayerFatigueLoss(float loss){fatigue=AW_MoveFatigueAfter(fatigue,loss);}
void AW_CombatPlayerFatigueFill(void){fatigue=200;}   /* DBG-SUPERSPEED-62: the maximum of this fixture */
/* aw_levelup.c (LEVEL-UP-58): the jumps and the seconds of running/swimming the movement reports. */
static int jumps_reported,falls_reported;static float run_reported,swim_reported;
/* Acrobatics (20): use 0 a jump, use 1 a landing that hurt without a knockdown (LEVEL-UP-INGAME-62) */
int AW_LevelupUse(int skill_index,int use,float scale){
    assert(skill_index==20 && (use==0 || use==1) && scale==1);
    if(use)falls_reported++;else jumps_reported++;
    return 0;
}
void AW_LevelupMoveSeconds(int running,int swimming,float seconds){
    if(swimming)swim_reported+=seconds;else if(running)run_reported+=seconds;
}

/* SCRIPTED-EVENT-FALLING-MAGE-61: the player's active effects (Slowfall, Jump, Levitate) and the world damage a landing
 * deals (aw_effects.c and aw_combat.c in the engine) */
#include "aw_effects.h"
static float slowfall_magnitude,jump_magnitude;static float hurt_total;static int hurts;
float AW_EffectsMagnitude(uint32_t owner,int effect,int arg){
    (void)arg;assert(owner==AW_ACTOR_PLAYER_REF);
    return effect==AW_EFFECT_SLOWFALL?slowfall_magnitude:effect==AW_EFFECT_JUMP?jump_magnitude:0;
}
int AW_EffectsCount(void){return slowfall_magnitude>0 || jump_magnitude>0;}
/* JUMP-LEVITATE-ICARIAN-PHYSICS-72: the end of a Levitate effect while levitation is disabled (none here: no Levitate) */
int AW_EffectsEnd(aw_actor_t *a,uint32_t owner,int number){(void)a;(void)owner;(void)number;return 0;}
/* DBG-LEVITATE-73: dbg levitate's effect entry, the player's record and the New Game registry (no game here: no record,
 * so nothing lands; the flight itself: tests/aga_jump_test.c with the real effect pool) */
#include "aw_reset.h"
static int debug_lands,resets;
int AW_EffectsHasFrom(uint32_t owner,int effect,int source){(void)owner;(void)effect;(void)source;return 0;}
int AW_EffectsLand(aw_actor_t *a,int effect,int arg,float magnitude,float seconds,int source)
{(void)a;(void)effect;(void)arg;(void)magnitude;(void)seconds;(void)source;debug_lands++;return 1;}
unsigned long AW_EffectsGeneration(void){return 1;}
int AW_EffectsRemoveSource(aw_actor_t *a,int source){(void)a;(void)source;return 0;}
aw_actor_t *AW_MwscriptPlayerRecord(void){return NULL;}
int AW_ResetRegister(const char *name,aw_reset_fn reset,aw_reset_digest_fn digest)
{assert(!strcmp(name,"debug levitate (dbg levitate)") && reset && digest);resets++;return 1;}
/* the player's hands (aw_hands.c): the goal 1 is a readied weapon, in werewolf form the claws (WEREWOLF-RUN-SPEED-63) */
static eval_t hand_goal;static int hand_goal_asks;
eval_t *GetEdictFieldValue(edict_t *ed,char *field){(void)ed;hand_goal_asks++;return !strcmp(field,"aw_hand_goal")?&hand_goal:NULL;}
int AW_CombatHurtPlayer(float damage,const char *cause){assert(!strcmp(cause,"a fall"));hurt_total+=damage;hurts++;return 0;}
/* the landing's sounds (LANDING-SOUND-SILENT-70): aw_glut.c AW_GlutLand (DefaultLand, DefaultLandWater) and aw_combat.c's
 * Health Damage (key 0, aw_combat.h AW_SND_HEALTH) */
static int lands,lands_water,health_sounds;
int AW_GlutLand(edict_t *e,int water){assert(e==sv_player);if(water)lands_water++;else lands++;return 1;}
int AW_CombatSoundPlay(int key){assert(key==0);health_sounds++;return 1;}
/* STORM-WALK-NOT-SLOWED-68: the weather at the player (aw_weather.c AW_WeatherStorm): a storm blowing toward WIND, or
 * none (the fixtures' default) */
static int storm_on;static float storm_wind[2];
int AW_WeatherStorm(float dir[2]){if(storm_on && dir){dir[0]=storm_wind[0];dir[1]=storm_wind[1];}return storm_on;}

static int near(float a,float b){return fabs(a-b)<=.002f*(fabs(b)>1?fabs(b):1);}
/* A fall of the player from Z0 to Z1 (engine units) in steps of 30 units a 1/20 s frame, then the landing frame. */
static edict_t player;
static void fall(float z0,float z1,int water_at_landing,int god){
    int flags=god?FL_GODMODE:0;
    player.v.origin[2]=z0;player.v.flags=flags;player.v.velocity[2]=-600;player.v.waterlevel=0;
    aw_move_after(.05f);
    while(player.v.origin[2]-30>=z1){player.v.origin[2]-=30;aw_move_after(.05f);}
    player.v.origin[2]=z1;player.v.flags=FL_ONGROUND|flags;player.v.velocity[2]=0;player.v.waterlevel=water_at_landing;
    aw_move_after(.05f);
    player.v.waterlevel=0;player.v.flags=FL_ONGROUND;
}
/* The wished ground speed for this command (SV_AirMove, airborne so only the wish is read). */
static float ground(float forward,float side,int shift){
    VectorCopy(vec3_origin,velocity);
    cmd.forwardmove=forward*(shift?cl_movespeedkey.value:1);cmd.sidemove=side*(shift?cl_movespeedkey.value:1);
    in_speed.state=shift?1:0;
    SV_AirMove();
    return wishspeed;
}
static float swim(float forward,int shift){
    int i;
    VectorCopy(vec3_origin,velocity);cmd.forwardmove=forward*(shift?cl_movespeedkey.value:1);cmd.sidemove=0;cmd.upmove=0;
    in_speed.state=shift?1:0;
    for(i=0;i<200;i++)SV_WaterMove();       /* the swimmer reaches the wished speed */
    return Length(velocity);
}

int main(void){
    client_t client;aw_move_settings_t originals;int i,n,l0,w0,h0;
    memset(&player,0,sizeof player);memset(&cmd,0,sizeof cmd);memset(&client,0,sizeof client);
    sv_player=&player;velocity=player.v.velocity;angles=player.v.angles;origin=player.v.origin;
    client.edict=&player;svs.clients=&client;svs.maxclients=1;sv.active=true;
    player.v.health=100;player.v.movetype=MOVETYPE_WALK;
    sv_friction.value=4;sv_maxspeed.value=320;sv_accelerate.value=10;host_frametime=.05;
    cl_forwardspeed.value=cl_backspeed.value=cl_sidespeed.value=120;cl_upspeed.value=200;cl_movespeedkey.value=1.8f;

    /* No hooks yet: the plain Quake wish, the old numbers: walk 120, run 216, diagonal walk 169.7. */
    assert(near(ground(120,0,0),120) && near(ground(120,0,1),216) && near(ground(120,120,0),169.706f));
    {float old_swim=swim(120,0);assert(near(old_swim,84));}        /* 120 x 0.7 */

    /* The settings file the builder writes: every move setting with the original's value, the race weights. */
    AW_MoveSettingsDefault(&originals);
    n=sprintf(settings_text,"AWCS1\nfFatigueBase 1.25\n");
    for(i=0;i<AW_MOVE_SETTING_COUNT;i++)n+=sprintf(settings_text+n,"move %s %g\n",AW_MoveSettingName(i),((float *)&originals)[i]);
    n+=sprintf(settings_text+n,"moverace 1 1 breton\nmoverace 1.25 1 nord\nmoverace 1 0.95 dark elf\nsound miss combat/miss.wav");

    /* Registration: three variables (aw_superspeed, default off, not saved; aw_sneak_toggle, default on, saved:
     * PLAYER-SNEAK-NOT-HELD-69; aw_jump_rules, default on, not saved: JUMP-LEVITATE-ICARIAN-PHYSICS-72) and three
     * commands (superspeed; aw_jump_status, the readout behind `dbg jump status`: MAGIC-EFFECTS-PARITY-TABLE-72;
     * aw_levitate, dbg levitate: DBG-LEVITATE-73, with its New Game reset; its flight: tests/aga_jump_test.c). */
    AW_MoveInit();
    assert(variable_count==3 && !strcmp(variables[0]->name,"aw_superspeed") && !variables[0]->archive);
    assert(variables[0]->value==0 && !AW_MoveSuperspeed());
    assert(!strcmp(variables[1]->name,"aw_sneak_toggle") && variables[1]->archive && variables[1]->value==1);
    assert(!strcmp(variables[2]->name,"aw_jump_rules") && !variables[2]->archive && variables[2]->value==1);
    assert(AW_MoveJumpRules());
    assert(command_count==3 && !strcmp(commands[0],"superspeed") && !strcmp(commands[1],"aw_jump_status") &&
           !strcmp(commands[2],"aw_levitate"));
    assert(resets==1);
    /* no game (no player record): dbg levitate lands nothing */
    run("aw_levitate","on");assert(!debug_lands);
    /* This fixture keeps the method before the jump rules (the game logic's jump, the fall's own Slowfall step, Quake's
     * air): aw_jump_rules 0. The rules themselves: tests/aga_jump_test.c. */
    Cvar_SetValue("aw_jump_rules",0);assert(!AW_MoveJumpRules());

    /* A fresh character: Nord male Barbarian, Speed 50, Strength 60, Athletics 35, Acrobatics 15. */
    strcpy(aw_races[0].id,"Breton");strcpy(aw_races[1].id,"Nord");strcpy(aw_races[2].id,"Dark Elf");aw_race_count=3;
    aw_character.valid=1;aw_character.race=1;aw_character.female=0;
    for(i=0;i<8;i++)aw_character.attributes[i]=40;
    aw_character.attributes[0]=50;aw_character.modifiers[0]=10;      /* Strength 60 */
    aw_character.attributes[4]=40;aw_character.modifiers[4]=10;      /* Speed 50 */
    for(i=0;i<27;i++)aw_character.skills[i]=5;
    aw_character.skills[8]=35;aw_character.skills[20]=15;
    {aw_move_inputs_t in;AW_MovePlayerInputs(&in);
     assert(in.speed==50 && in.strength==60 && in.athletics==35 && in.acrobatics==15 && in.scale==1.25f && in.carried==0);}

    /* The original's speeds: walk 46.875, run 98.4375 units/s; diagonal input is not faster. */
    assert(near(ground(120,0,0),46.875f) && near(ground(120,0,1),98.4375f));
    assert(near(ground(120,120,0),46.875f) && near(ground(-120,0,0),46.875f));
    assert(near(ground(0,120,0),35.15625f));                  /* sideways: x 0.75 */
    assert(near(ground(60,0,0),23.4375f));                    /* half input */
    assert(ground(0,0,0)==0);
    /* STORM-WALK-NOT-SLOWED-68 (OpenMW 0.53 movementsolver.cpp 179-186): in a storm the walk with the wind is x 1.25,
     * into it x 0.75, across it x 1 (fStromWalkMult: this fixture's data has no hud-settings line, so Morrowind.esm's
     * 0.25). The body faces +x (yaw 0), its right is -y. Fails on v0.0.69: no move felt the wind. */
    storm_on=1;storm_wind[0]=1;storm_wind[1]=0;
    assert(near(ground(120,0,0),46.875f*1.25f) && near(ground(-120,0,0),46.875f*.75f));
    assert(near(ground(0,120,0),35.15625f));                  /* sideways: across the wind */
    storm_wind[0]=0;storm_wind[1]=-1;                         /* blowing toward -y: the step right is with it */
    assert(near(ground(0,120,0),35.15625f*1.25f) && near(ground(0,-120,0),35.15625f*.75f) && near(ground(120,0,0),46.875f));
    storm_wind[0]=1;storm_wind[1]=0;
    assert(near(swim(120,0),25.078125f*1.25f) && near(swim(-120,0),25.078125f*.75f));   /* the swim too */
    /* the actors' steps through aw_walk.c's hook (AW_ActorStep): into the wind shorter, with it longer, flat */
    {extern float (*aw_walk_storm_factor)(const float *move);
     float into[3]={-2,0,0},with[3]={2,0,0},up_and_with[3]={2,0,5};
     assert(aw_walk_storm_factor && near(aw_walk_storm_factor(into),.75f) && near(aw_walk_storm_factor(with),1.25f));
     assert(near(aw_walk_storm_factor(up_and_with),1.25f));
     storm_on=0;assert(aw_walk_storm_factor(into)==1);}
    assert(near(ground(120,0,0),46.875f) && near(swim(120,0),25.078125f));   /* no storm: as before */
    /* WEREWOLF-RUN-SPEED-63 (v0.0.69; OpenMW 0.51 npc.cpp getMaxSpeed): in werewolf form the run is fWerewolfRunMult (1.3)
     * times a man's only with the claws put away (the draw state Nothing); readied, a man's run; the walk is never
     * faster. The hands' field is asked only while the form holds. Fails on the v0.0.63 rule: readied claws ran 1.3 times */
    {aw_move_inputs_t in;int asks=hand_goal_asks;
     AW_MovePlayerInputs(&in);assert(in.werewolf==0 && hand_goal_asks==asks);
     aw_move_werewolf=1;hand_goal._float=0;AW_MovePlayerInputs(&in);assert(in.werewolf==1);
     assert(near(ground(120,0,1),98.4375f*1.3f) && near(ground(120,0,0),46.875f));
     hand_goal._float=1;AW_MovePlayerInputs(&in);assert(in.werewolf==2);
     assert(near(ground(120,0,1),98.4375f));
     aw_move_werewolf=0;hand_goal._float=0;}
    /* Swimming: 150 x 0.535 x 1.25 x 0.25. */
    assert(near(swim(120,0),25.078125f));

    /* LIVE: the sheet changes, the speed follows on the next move. */
    aw_character.skills[8]=60;assert(near(ground(120,0,1),352.5f*1.25f*.25f));
    aw_character.modifiers[4]=30;assert(near(ground(120,0,0),170*1.25f*.25f));
    aw_character.damage[4]=20;assert(near(ground(120,0,0),46.875f));   /* Speed damaged back to 50 */
    aw_character.damage[4]=0;aw_character.modifiers[4]=10;aw_character.skills[8]=35;
    aw_character.female=1;assert(near(ground(120,0,0),37.5f));          /* Nord female weight 1 */
    aw_character.female=0;
    /* Load: the cuirass, 30 of 300 (5 x Strength 60): walk x (1 - 0.3 x 0.1). */
    aw_item_weight=test_weight;
    assert(AW_ItemAdd(&aw_state,"cuirass",1) && AW_ItemsBurden(&aw_state)==30);
    assert(near(ground(120,0,0),46.875f*.97f) && !subtitles);
    assert(AW_ItemAdd(&aw_state,"cuirass",10));                           /* 330 > 300: cannot move */
    realtime=10;assert(ground(120,0,0)==0);
    /* the game's line when he tries to move over the limit (OpenMW windowmanagerimp.cpp), kept up while he tries */
    assert(subtitles==1 && !strcmp(subtitle,"You are over-encumbered."));
    realtime=11;ground(120,0,0);assert(subtitles==1);                     /* still shown: not raised again yet */
    realtime=12.5;ground(0,0,0);assert(subtitles==1);                     /* not trying: nothing */
    realtime=13;ground(120,0,0);assert(subtitles==2);
    {float capacity;assert(AW_PlayerEncumbrance(&capacity)==330 && capacity==300);}
    assert(aw_worldui_encumbrance==AW_PlayerEncumbrance);
    /* DBG-NOBURDEN-62: with no burden the same 330 of 300 moves at the unloaded speed, no over-encumbered line; the
     * bar shows the real load over 999999; off again: stopped as before */
    {float capacity;int shown=subtitles;
     assert(!AW_MoveNoBurdenOn());AW_MoveNoBurdenSet(1);assert(AW_MoveNoBurdenOn());
     realtime=20;assert(near(ground(120,0,0),46.875f) && subtitles==shown);
     assert(AW_PlayerEncumbrance(&capacity)==330 && capacity==999999.0f);
     AW_MoveNoBurdenSet(0);realtime=30;assert(ground(120,0,0)==0 && subtitles==shown+1);}
    /* Burden and Feather (the spell effects' call, v061-magic): Feather 40 takes 330 to 290, moving again */
    AW_EncumbranceSetEffects(0,40);assert(near(ground(120,0,0),46.875f*(1-.3f*290/300.0f)));
    AW_EncumbranceSetEffects(100,0);assert(AW_ItemAdd(&aw_state,"cuirass",-10));   /* 30 + 100 Burden */
    assert(near(ground(120,0,0),46.875f*(1-.3f*130/300.0f)));
    player.v.flags=(float)((int)player.v.flags|FL_GODMODE);assert(near(ground(120,0,0),46.875f*.97f));   /* Burden ignored */
    player.v.flags=(float)((int)player.v.flags&~FL_GODMODE);
    AW_EncumbranceSetEffects(0,0);
    assert(AW_ItemAdd(&aw_state,"cuirass",-1) && AW_ItemsBurden(&aw_state)==0);
    assert(near(ground(120,0,0),46.875f));
    knocked=1;assert(ground(120,0,0)==0);knocked=0;

    /* Fatigue: one second of running costs 5, walking nothing; a jump 5; never below 0. */
    player.v.flags=FL_ONGROUND;aw_move_after(0);
    ground(120,0,1);aw_move_after(1);assert(near(fatigue,195));
    ground(120,0,0);aw_move_after(1);assert(near(fatigue,195));
    ground(0,0,0);player.v.flags=0;player.v.velocity[2]=200;player.v.button2=1;
    aw_move_after(0);assert(near(fatigue,190));
    aw_move_after(0);assert(near(fatigue,190));               /* still in the air: one jump, one cost */
    /* LEVEL-UP-58: one jump reported (Acrobatics), the second of running reported, walking not */
    assert(jumps_reported==1 && run_reported==1 && swim_reported==0);
    player.v.flags=FL_ONGROUND;player.v.velocity[2]=0;player.v.button2=0;aw_move_after(0);
    fatigue=3;ground(120,0,1);aw_move_after(1);assert(fatigue==0);
    fatigue=200;player.v.flags=FL_ONGROUND|FL_GODMODE;ground(120,0,1);aw_move_after(1);assert(fatigue==200);
    player.v.flags=FL_ONGROUND;

    /* PLAYER-SNEAK-NOT-HELD-69: the sneak key toggles by default (aw_sneak_toggle 1): one press (the key down, then up
     * again) sneaks until the next press (OpenMW 0.53 playercontrols.lua ToggleSneak); the key held alone, without a
     * press, is no sneak. Until this fix the sneak ended as soon as the key was let go. */
    assert(!AW_MoveSneaking() && !AW_MoveSneakOn());
    in_sneak.state=1;assert(!AW_MoveSneaking());in_sneak.state=0;
    in_sneak.state=1;AW_MoveSneakPress();in_sneak.state=0;
    assert(AW_MoveSneaking() && AW_MoveSneakOn());
    /* SNEAK-58: sneaking: walk x fSneakSpeedMultiplier (0.75), Shift does not run, one second of sneaking
     * costs fFatigueSneakBase (1.5; nothing carried); swimming stands up (no sneak, no sneak cost). */
    {extern float (*aw_view_sneak)(void);assert(aw_view_sneak && aw_view_sneak()==1);}   /* the lowered eye */
    assert(near(ground(120,0,0),46.875f*originals.fSneakSpeedMultiplier));
    assert(near(ground(120,0,1),46.875f*originals.fSneakSpeedMultiplier));
    fatigue=200;ground(120,0,0);aw_move_after(1);assert(near(fatigue,200-originals.fFatigueSneakBase));
    fatigue=200;ground(0,0,0);aw_move_after(1);assert(fatigue==200);       /* standing still: no cost */
    /* in water he stands up; out of it the toggled sneak goes on */
    player.v.waterlevel=2;assert(!AW_MoveSneaking());player.v.waterlevel=0;assert(AW_MoveSneaking());
    /* in debug noclip the key is fast flight: no sneak, and a press there changes nothing */
    player.v.movetype=MOVETYPE_NOCLIP;assert(!AW_MoveSneaking());AW_MoveSneakPress();assert(AW_MoveSneakOn());
    player.v.movetype=MOVETYPE_WALK;assert(AW_MoveSneaking());
    /* the second press: standing, the walk again */
    in_sneak.state=1;AW_MoveSneakPress();in_sneak.state=0;
    assert(!AW_MoveSneaking() && !AW_MoveSneakOn() && near(ground(120,0,0),46.875f));
    /* New Game's reset (aw_loadfail.c) sets the toggled state */
    AW_MoveSneakSet(1);assert(AW_MoveSneaking());AW_MoveSneakSet(0);assert(!AW_MoveSneaking());
    /* aw_sneak_toggle 0: sneak while the key is held, as since SNEAK-58 (a press leaves no toggled state) */
    Cvar_SetValue("aw_sneak_toggle",0);
    in_sneak.state=1;AW_MoveSneakPress();assert(AW_MoveSneaking() && !AW_MoveSneakOn());
    assert(near(ground(120,0,0),46.875f*originals.fSneakSpeedMultiplier));
    in_sneak.state=0;assert(!AW_MoveSneaking() && near(ground(120,0,0),46.875f));
    Cvar_SetValue("aw_sneak_toggle",1);assert(!AW_MoveSneaking());
    fatigue=200;

    /* Falls (SCRIPTED-EVENT-FALLING-MAGE-61; OpenMW 0.51 character.cpp, mtphysics.cpp, physicssystem.cpp): Acrobatics
     * 15, full fatigue (term 1.25). 600 engine units = 2,400 original: (2400 - 400 - 22.5) x 0.07 x 1.1 = 152.2675,
     * the health lost x (1 - 0.25 x 1.25). */
    ground(0,0,0);hurts=0;hurt_total=0;l0=lands;w0=lands_water;h0=health_sounds;
    /* LANDING-SOUND-SILENT-70 (OpenMW 0.53 character.cpp 2241-2290): every landing plays DefaultLand, or
     * DefaultLandWater with the feet in water; one that costs health plays Health Damage too (not in god mode) */
    fall(1000,400,0,0);assert(hurts==1 && near(hurt_total,152.2675f*.6875f));
    assert(lands==l0+1 && health_sounds==h0+1);
    fall(1000,950,0,0);assert(hurts==1);                        /* 200 units: under fFallDamageDistanceMin 400 */
    assert(lands==l0+2 && health_sounds==h0+1);
    fall(1000,400,1,0);assert(hurts==1);                        /* into water: nothing */
    assert(lands==l0+2 && lands_water==w0+1 && health_sounds==h0+1);
    fall(1000,400,0,1);assert(hurts==1);                        /* god mode: nothing */
    assert(lands==l0+3 && health_sounds==h0+1);
    slowfall_magnitude=10;fall(1000,400,0,0);assert(hurts==1);  /* any Slowfall: the height never grows */
    assert(lands==l0+4 && health_sounds==h0+1);
    /* Slowfall slows the fall: the factor (1 - 10 x 0.005) once each 1/60 s of falling */
    player.v.origin[2]=410;player.v.flags=0;player.v.velocity[2]=-100;aw_move_after(1/60.0f);
    assert(near(player.v.velocity[2],-95));
    player.v.velocity[2]=-100;aw_move_after(.05f);assert(near(player.v.velocity[2],-100*.95f*.95f*.95f));
    player.v.velocity[2]=50;aw_move_after(.05f);assert(near(player.v.velocity[2],50));    /* rising: kept */
    slowfall_magnitude=0;player.v.flags=FL_ONGROUND;player.v.velocity[2]=0;aw_move_after(.05f);
    /* a Jump magnitude of 20 takes 20 units off the height */
    hurt_total=0;fall(1000,400,0,0);fall(1000,400,0,0);assert(hurts==3 && near(hurt_total,2*152.2675f*.6875f));
    jump_magnitude=20;hurt_total=0;fall(1000,400,0,0);
    assert(hurts==4 && near(hurt_total,(2400-400-22.5f-20)*.07f*1.1f*.6875f));
    jump_magnitude=0;
    /* a teleport or a new map: no fall from where the player was */
    player.v.origin[2]=5000;player.v.flags=0;aw_move_after(.05f);player.v.origin[2]=0;aw_move_after(.05f);
    player.v.flags=FL_ONGROUND;aw_move_after(.05f);assert(hurts==4);
    /* the Slowfall landing, three more falls; the teleports land nowhere */
    assert(lands==l0+8 && lands_water==w0+1 && health_sounds==h0+4);
    /* LEVEL-UP-INGAME-62: the falls above knock the player down (damage over Acrobatics 15 x 1.25): no Acrobatics use;
     * 150 units (600 original, 13.7 damage) hurts without a knockdown: one Acrobatics_Fall use */
    assert(falls_reported==0);
    fall(1000,850,0,0);assert(hurts==5 && falls_reported==1);
    fatigue=200;
    /* SKILL-RAISE-NOT-SEEN-62: a TAPPED jump: the think on the ground carries the key, the next one (already in the
     * air) does not; it still counts as one jump with its fatigue */
    {int before=jumps_reported;
     player.v.flags=FL_ONGROUND;player.v.velocity[2]=0;player.v.button2=0;aw_move_after(0);
     ground(0,0,0);player.v.button2=1;aw_move_after(0);
     player.v.flags=0;player.v.velocity[2]=200;player.v.button2=0;aw_move_after(0);
     assert(jumps_reported==before+1 && near(fatigue,195));
     aw_move_after(0);assert(jumps_reported==before+1);
     player.v.flags=FL_ONGROUND;player.v.velocity[2]=0;aw_move_after(0);}
    fatigue=200;

    /* Superspeed: exactly the old numbers and no fatigue cost; the words; off restores the rules. */
    run("superspeed","on");assert(AW_MoveSuperspeed());
    assert(near(ground(120,0,0),120) && near(ground(120,0,1),216) && near(ground(120,120,0),169.706f));
    assert(near(swim(120,0),84));
    aw_character.skills[8]=100;assert(near(ground(120,0,1),216));   /* stats do not change it */
    aw_character.skills[8]=35;
    ground(120,0,1);aw_move_after(1);assert(fatigue==200);
    run("superspeed","off");assert(!AW_MoveSuperspeed() && near(ground(120,0,0),46.875f));
    run("superspeed","TRUE");assert(AW_MoveSuperspeed());
    run("superspeed","0");assert(!AW_MoveSuperspeed());
    run("superspeed","1");assert(AW_MoveSuperspeed());
    run("superspeed","false");assert(!AW_MoveSuperspeed());
    run("superspeed","maybe");assert(!AW_MoveSuperspeed());          /* refused, unchanged */
    /* DBG-SUPERSPEED-62: the bare command turns it the other way and back; endless stamina: 30 s of running and a jump
     * every second leave the fatigue at its maximum (a loss from elsewhere, a swing, is filled at the next move);
     * Speed, Athletics, Acrobatics read as 100, the sheet untouched; off: the real values and the costs again */
    run("superspeed",NULL);assert(AW_MoveSuperspeed());
    {aw_move_inputs_t in;int s;
     AW_MovePlayerInputs(&in);assert(in.speed==100 && in.athletics==100 && in.acrobatics==100);
     assert(aw_character.skills[8]==35);
     fatigue=200;player.v.flags=FL_ONGROUND;
     for(s=0;s<30;s++){ground(120,0,1);player.v.button2=1;aw_move_after(1);AW_CombatPlayerFatigueLoss(7);aw_move_after(0);}
     assert(fatigue==200);
     player.v.button2=0;
     run("superspeed",NULL);assert(!AW_MoveSuperspeed());
     AW_MovePlayerInputs(&in);assert(in.speed!=100 && in.athletics==35);
     player.v.flags=FL_ONGROUND;aw_move_after(0);ground(120,0,1);aw_move_after(1);assert(fatigue<=195);}
    return 0;
}
