/* SPDX-License-Identifier: GPL-2.0-or-later
 * The player's movement by the original's rules: the engine side of aw_move.h
 * (docs/PLAYER_MOVEMENT.md "Movement speed").
 *
 * Every frame the player's inputs are read from the LIVE character sheet
 * (Speed, Strength, Athletics, Acrobatics as they are now: levelling, skill
 * gains, scripted changes and later Fortify/Drain effects take effect at once),
 * the carried weight and the race's weight; nothing is baked at build time or
 * at character creation. The game settings come from the image's
 * combat/settings.txt "move" lines (tools/prepare_combat.py, from the user's
 * own master file).
 *
 * Superspeed (aw_superspeed, dbg superspeed / superspeed on|off; default off,
 * not saved; the maintainer's debugging request, 23 October 2026) leaves the
 * Quake movement exactly as it was before: cl_forwardspeed, cl_movespeedkey and
 * sv_maxspeed alone, and no movement fatigue cost.
 */
#include "quakedef.h"
#include "aw_debuguse.h"
#include "aw_move.h"
#include "aw_vanish.h"
#include "aw_character.h"
#include "aw_levelup.h"
#include "aw_combat.h"
#include "aw_inventory.h"
#include "aw_effects.h"
#include "aw_weather.h"   /* AW_WeatherStorm: a storm's wind on the move (STORM-WALK-NOT-SLOWED-68) */
#include "aw_story.h"     /* AW_ControlAllowed: the scripts' levitation switch (JUMP-LEVITATE-ICARIAN-PHYSICS-72) */
#include "aw_reset.h"     /* DBG-LEVITATE-73: New Game ends dbg levitate */

#define SKILL_ATHLETICS 8       /* original skill order (aw_character.c skills[]) */
#define SKILL_ACROBATICS 20
#define RACES 16

static cvar_t superspeed={"aw_superspeed","0"};
static aw_move_settings_t settings;
static int settings_state;      /* 0 not read, 1 from the image, 2 the original's values (image has none) */
static struct {char id[64];float male,female;} races[RACES];
static int race_count;
static float last_factor;       /* the last move's input 0..1 (fatigue cost scale) */
static int last_swimming,last_running,last_sneaking,prev_ground,prev_jump;
static float effect_burden,effect_feather;   /* AW_EncumbranceSetEffects */
static double over_shown;                     /* when the over-encumbered line was last raised */
/* JUMP-LEVITATE-ICARIAN-PHYSICS-72 (aw_move.h): the switch, the player's air inertia (AmiWind units/s, x and y; its up
 * part is the edict's own velocity), the last move's direction on the map (for a moving jump), and the counts */
static cvar_t jump_rules={"aw_jump_rules","1"};
static float air_xy[2],last_dir[2];
static unsigned long jumps_made,levitate_removed;static float jump_last;
/* MAGIC-EFFECTS-PARITY-TABLE-72: the last jump for the readout (AW_MoveJumpLast, dbg jump); JUMP_FLYING while its flight
 * is measured, JUMP_START the game time of the take-off */
static aw_move_jump_record_t jump_record;static int jump_flying;static double jump_start;
/* DBG-LEVITATE-73 (v0.0.73): dbg levitate, the player's own Levitate until it is switched off: ON, its MAGNITUDE, the
 * effect pool's GENERATION when it landed (a load or a New Game moves it: the command ends), LANDED how often its entry
 * was put on the player (again after something took it off) */
#define DEBUG_LEVITATE_DEFAULT 10   /* ours, not a record's; the command prints the fly speed it gives */
#define DEBUG_LEVITATE_MAX 100      /* the spellmaking window's magnitude limit is not checked: ours too */
static struct {int on;float magnitude;unsigned long generation,landed;} dbg_lev;

extern void (*aw_move_ground)(float *forwardmove,float *sidemove);
extern int (*aw_move_water)(float forwardmove,float sidemove,float upmove,float *wishspeed);
extern void (*aw_move_after)(float seconds);
extern int (*aw_move_air)(float forwardmove,float sidemove,int onground);
extern int (*aw_walk_fall)(edict_t *p,float *move_vz,float *end_vz);
extern int (*aw_walk_levitating)(edict_t *p);

int AW_MoveSuperspeed(void) {return superspeed.value!=0;}
/* SNEAK-58: the sneak key held (+aw_sneak, Left Ctrl) by a player on foot in the game: not swimming (the original
 * and OpenMW 0.51 stand up in water), not in noclip (there the key is fast flight), not knocked down or dead. */
/* MWSCRIPT-GAP-FUNCTIONS-62: a script's ForceSneak on the player (OpenMW creaturestats.cpp getStance: the forced flag
 * or the key); ClearForceSneak clears it (aw_mwhost.c) */
int aw_move_force_sneak;
int aw_move_force_run;   /* MWSCRIPT-GAPS-63: ForceRun on the player; ClearForceRun clears it (aw_mwhost.c) */
int aw_move_force_jump,aw_move_force_move_jump;   /* v0.0.63: ForceJump / ForceMoveJump on the player (aw_mwhost.c) */
int AW_MovePlayerRunning(void){return last_factor>0 && last_running && !last_sneaking && !last_swimming;}
int aw_move_werewolf;    /* WEREWOLF-RUN-SPEED-63: the player's werewolf form (aw_mwhost.c) */
/* PLAYER-SNEAK-NOT-HELD-69: the sneak key toggles. aw_sneak_toggle 1 (saved; AmiWind's default, after the maintainer's
 * play report of 26 November 2026) = one press of the key starts sneaking, the next press ends it; 0 = sneak while the
 * key is held, as the key has worked since it was added (SNEAK-58, v0.0.58) and as the original's PC default. Rule from
 * OpenMW 0.53 files/data/scripts/omw/input/playercontrols.lua (the ToggleSneak trigger flips the sneak on each press
 * while movement is allowed; without the setting the sneak follows the held key) and settings.lua (toggleSneak), read
 * not copied. The toggled state lives here: a menu or a lost window focus clears the held key (cl_input.c
 * IN_AWClearButtons), never the toggled sneak; New Game clears it (aw_loadfail.c). In debug noclip the key is the
 * fast-flight key and a press there changes nothing. Options > Controls "Sneak key" and the console show the same value. */
static cvar_t sneak_toggle={"aw_sneak_toggle","1",true};
static int sneak_on;
void AW_MoveSneakPress(void) {
    edict_t *p=sv.active && svs.clients?svs.clients[0].edict:NULL;
    if(!sneak_toggle.value){sneak_on=0;return;}
    if(p && AW_VanishMovetype(p)==MOVETYPE_NOCLIP)return;   /* dbg vanish flies as noclip (DBG-VANISH-72) */
    sneak_on=!sneak_on;
}
int AW_MoveSneakOn(void) {return sneak_on;}
void AW_MoveSneakSet(int on) {sneak_on=on!=0;}
/* the sneak key's state: the toggled sneak, or the key held (aw_sneak_toggle 0) */
static int sneak_key(void) {return sneak_toggle.value?sneak_on:(in_sneak.state&1)!=0;}
int AW_MoveSneaking(void) {
    edict_t *p=sv.active && svs.clients?svs.clients[0].edict:NULL;
    /* menus clear the held key (cl_input.c IN_AWClearButtons); the toggled sneak stays */
    return p && (sneak_key() || aw_move_force_sneak) && AW_VanishMovetype(p)==MOVETYPE_WALK && p->v.waterlevel<2 &&
           p->v.health>0 && !AW_CombatPlayerKnocked();
}
/* DBG-INTERACT-PLACE-POINT-CROUCH-74 (aw_move.h): the drawn eye's drop under the server's while the player sneaks */
float AW_MoveEyeDrop(const struct edict_s *p) {
    const edict_t *player=sv.active && svs.clients?svs.clients[0].edict:NULL;
    return p && p==player && AW_MoveSneaking()?AW_MOVE_SNEAK_EYE_DROP*(p->v.view_ofs[2]-p->v.mins[2]):0;
}

/* combat/settings.txt: "move NAME VALUE" and "moverace MALE FEMALE RACE ID" lines.
 * Honours COM_FOpenFile's member size (the file may sit inside a pak). */
static void load_settings(void) {
    FILE *f=NULL;char line[128],name[64];int left,n=0,c,count=0;float a,b;
    if(settings_state)return;
    AW_MoveSettingsDefault(&settings);race_count=0;
    left=COM_FOpenFile("combat/settings.txt",&f);
    if(f){
        while(left>0){
            c=fgetc(f);left--;
            if(c==EOF)break;
            if(c!='\n' && c!='\r'){if(n<(int)sizeof(line)-1)line[n++]=(char)c;if(left>0)continue;}
            line[n]=0;n=0;
            if(!strncmp(line,"move ",5)){if(Q_sscanf(line+5,"%63s %f",name,&a)==2 && AW_MoveSettingSet(&settings,name,a))count++;}
            else if(!strncmp(line,"moverace ",9) && race_count<RACES &&
                    Q_sscanf(line+9,"%f %f",&a,&b)==2 && a>0 && b>0 && a<10 && b<10){
                char *id=line+8;int field;
                for(field=0;field<2 && *id;field++){while(*id==' ')id++;while(*id && *id!=' ')id++;}
                while(*id==' ')id++;
                if(*id && strlen(id)<sizeof(races[0].id)){
                    strcpy(races[race_count].id,id);races[race_count].male=a;races[race_count].female=b;race_count++;
                }
            }
        }
        fclose(f);
    }
    settings_state=count==AW_MOVE_SETTING_COUNT?1:2;
    if(settings_state==2)Con_Printf("Movement settings: %ld of %ld in this image; the original's values are used.\n",
                                    (long)count,(long)AW_MOVE_SETTING_COUNT);
}
/* The carried weight: the item table's running total (aw_state.h, ENCUMBRANCE-INCOMPLETE-61): the records' weights
 * x counts, changed when items come and go, never summed here. */
static float carried(void) {return AW_ItemsBurden(&aw_state);}
void AW_EncumbranceSetEffects(float burden,float feather) {
    effect_burden=burden>0?burden:0;effect_feather=feather>0?feather:0;
}
/* DBG-NOBURDEN-62 (aw_move.h): the debug mode, not saved; New Game turns it off (aw_loadfail.c registers the reset) */
static int noburden;
int AW_MoveNoBurdenOn(void) {return noburden;}
void AW_MoveNoBurdenSet(int on) {noburden=on!=0;}
float AW_PlayerEncumbrance(float *capacity) {
    aw_move_inputs_t in;float weight;
    AW_MovePlayerInputs(&in);
    if(capacity)*capacity=AW_MoveCapacity(&settings,&in);
    weight=in.carried-in.feather+(in.godmode?0:in.burden);
    /* no burden: the bar shows the real load over the largest capacity it shows (the rules see no load) */
    if(noburden){if(capacity)*capacity=AW_MOVE_NOBURDEN_SHOWN;weight=carried()-effect_feather+(in.godmode?0:effect_burden);}
    return weight>0?weight:0;
}
/* The player tried to move or jump while over the limit (OpenMW mwgui/windowmanagerimp.cpp: getEncumbrance >
 * getCapacity): the game's own line, sNotifyMessage59, kept up while he keeps trying (raised again every 2 s). */
static void over_encumbered(const aw_move_inputs_t *in,int trying) {
    static char line[96];float capacity=AW_MoveCapacity(&settings,in);
    float weight=in->carried-in->feather+(in->godmode?0:in->burden);
    if(!trying || !(weight>capacity) || in->dead || in->werewolf || realtime-over_shown<2)return;   /* a werewolf carries nothing */
    if(!line[0] && !AW_LevelupGameText("sNotifyMessage59",line,sizeof(line)))strcpy(line,"You are over-encumbered.");
    AW_UISubtitle("",line,3);over_shown=realtime;
}
static float attribute(int i) {
    /* the modified value, never below 0 (OpenMW 0.53 stat.cpp AttributeValue::getModified 126-129; MAGIC-STAT-EFFECTS-IN-
     * RULES-72: a Drain Speed past the base gave a negative speed) */
    int v=aw_character.attributes[i]+aw_character.modifiers[i]-aw_character.damage[i];
    return (float)(v>0?v:0);
}
/* The player's magnitude of EFFECT: the active effects and the always-active spells of his list by the combat layer's
 * effect hook (as the breath asks Water Breathing, aw_breath.c), else the active effects alone; none looked up while no
 * effect is active anywhere and there is no hook. P may be NULL (no server): the active effects. */
static float player_effect(edict_t *p,int effect) {
    if(aw_combat_effect_magnitude && p)return aw_combat_effect_magnitude(p,effect);
    return AW_EffectsCount()?AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,effect,AW_EFFECT_NO_ARG):0;
}
/* JUMP-LEVITATE-ICARIAN-PHYSICS-72: 1 while the original's jump, air and flight rules move the player P: aw_jump_rules on,
 * superspeed off, P walking (not noclip, not dbg vanish, not held by a scene) and alive */
int AW_MoveJumpRules(void) {return jump_rules.value!=0;}
static int rules_on(edict_t *p) {
    return jump_rules.value && !AW_MoveSuperspeed() && p && AW_VanishMovetype(p)==MOVETYPE_WALK && p->v.health>0;
}
/* MAGIC-PARALYZE-DOES-NOT-HOLD-72: a Paralyze magnitude above 0 holds the living player P, never in god mode (OpenMW 0.53
 * creaturestats.cpp isParalyzed; dbg vanish counts as god, DBG-VANISH-72): no speed and no jump (aw_move_rules.c), no
 * flight (worldimp.cpp isFlying: false while paralysed, so he falls; physicssystem.cpp 673: inert, gravity only). The
 * input lock that takes his keys is aw_combat.c's (AW_CombatPlayerParalyzed). */
static int paralyzed(edict_t *p) {
    return p && p->v.health>0 && !(AW_VanishFlags(p)&FL_GODMODE) && player_effect(p,AW_EFFECT_PARALYZE)>0;
}
/* the player flies: a Levitate magnitude over 0 while the scripts allow levitation and nothing paralyses him
 * (worldimp.cpp isFlying). DBG-LEVITATE-73: dbg levitate flies where the scripts disable levitation too (the switch
 * itself untouched); a Paralyze still holds him, as it holds a spell's flight. */
static int levitation_allowed(void) {return AW_ControlAllowed(AW_CONTROL_LEVITATION) || dbg_lev.on;}
static int levitating(edict_t *p) {
    return rules_on(p) && levitation_allowed() && player_effect(p,AW_EFFECT_LEVITATE)>0 && !paralyzed(p);
}
/* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75 (aw_move.h): the move's own test, for dbg goto ... fly */
int AW_MoveLevitating(float *speed,const char **why) {
    edict_t *p=sv.active && svs.clients?svs.clients[0].edict:NULL;aw_move_inputs_t in;
    if(levitating(p)){
        if(speed){
            AW_MovePlayerInputs(&in);
            *speed=AW_MoveCurrentSpeed(&settings,&in,1,0)*AW_MOVE_UNIT_SCALE;   /* ground()'s, the forward key held */
        }
        return 1;
    }
    if(why)*why=!p?"no game":!rules_on(p)?"the jump rules are off, or superspeed, noclip or dbg vanish is on":
                player_effect(p,AW_EFFECT_LEVITATE)<=0?"no Levitate effect on him":
                !levitation_allowed()?"the scripts disable levitation here (DisableLevitation)":"he is paralysed";
    return 0;
}
int AW_MoveDebugLevitate(void) {return dbg_lev.on;}
void AW_MoveAirInertia(float xy[2]) {xy[0]=air_xy[0];xy[1]=air_xy[1];}
void AW_MoveAirReset(void) {air_xy[0]=air_xy[1]=0;jump_flying=0;}   /* a New Game's place is not a landing */
void AW_MovePlayerInputs(aw_move_inputs_t *in) {
    edict_t *p=sv.active && svs.clients?svs.clients[0].edict:NULL;int i;
    load_settings();
    memset(in,0,sizeof(*in));
    if(aw_character.valid){
        in->speed=attribute(AW_SPD);in->strength=attribute(AW_STR);
        /* the modified skills (aw_character.h: a Fortify or Drain counted), never below 0 (stat.cpp getModified 23-28) */
        in->athletics=aw_character.skills[SKILL_ATHLETICS]>0?aw_character.skills[SKILL_ATHLETICS]:0;
        in->acrobatics=aw_character.skills[SKILL_ACROBATICS]>0?aw_character.skills[SKILL_ACROBATICS]:0;
    }else{
        /* No character yet (test maps): the combat sheet's defaults (AW_CombatPlayerSheet). */
        in->speed=in->strength=50;in->athletics=in->acrobatics=30;
    }
    in->carried=carried();
    in->scale=1;
    if(aw_character.valid && aw_character.race>=0 && aw_character.race<aw_race_count)
        for(i=0;i<race_count;i++)if(!Q_strcasecmp(races[i].id,aw_races[aw_character.race].id)){
            in->scale=aw_character.female?races[i].female:races[i].male;break;}
    /* MWSCRIPT-GAPS-63: a script's ForceRun on the player runs him (OpenMW character.cpp: the forced flag or the key) */
    in->running=(in_speed.state&1)!=0 || aw_move_force_run;
    /* WEREWOLF-RUN-SPEED-63: 1 in the form with the claws put away, 2 with them readied (npc.cpp getMaxSpeed: the draw
     * state Nothing; the hands' goal 1 is a readied weapon, here the claws). The field is read only while the form holds */
    if(aw_move_werewolf){
        eval_t *goal=p?GetEdictFieldValue(p,"aw_hand_goal"):NULL;
        in->werewolf=goal && goal->_float==1?2:1;
    }
    in->sneaking=AW_MoveSneaking();
    in->knocked=AW_CombatPlayerKnocked();
    in->dead=p && p->v.health<=0;
    in->godmode=p && (AW_VanishFlags(p)&FL_GODMODE);   /* dbg vanish counts as god: no burden, no fatigue (DBG-VANISH-72) */
    in->fatigue=AW_CombatPlayerFatigue(&in->fatigue_max);
    in->burden=effect_burden;in->feather=effect_feather;   /* AW_EncumbranceSetEffects */
    if(noburden)AW_MoveNoBurden(in);                        /* DBG-NOBURDEN-62: no load in any rule */
    /* DBG-SUPERSPEED-62: superspeed reads Speed, Athletics and Acrobatics at the game's maximum, 100 (the character
     * sheet itself untouched, so off gives the real values back at once) */
    if(AW_MoveSuperspeed())in->speed=in->athletics=in->acrobatics=AW_MOVE_SUPERSPEED_STAT;
    /* JUMP-LEVITATE-ICARIAN-PHYSICS-72: Levitate (the fly speed, AW_MoveMaxSpeed, while the scripts allow levitation),
     * Jump (getJump, the fall's height) and Slowfall from the player's effects. MAGIC-PARALYZE-DOES-NOT-HOLD-72: a
     * Paralyze holds him (paralyzed above): no speed, no jump, no flight.
     * Water Walking is not a speed: the walk reads it (aw_walk.c, water_walking below).
     * MAGIC-SWIFT-SWIM-NO-EFFECT-72: Swift Swim raises the swim speed by its magnitude in percent (OpenMW 0.53
     * mwclass/actor.hpp getSwimSpeedImpl: x (1 + 0.01 x SwiftSwim), AW_MoveSwimSpeed), the effects and the always-active
     * spells of his list by the combat layer's hook, as Water Walking. */
    in->paralyzed=paralyzed(p);
    in->levitate=rules_on(p) && !in->paralyzed?player_effect(p,AW_EFFECT_LEVITATE):0;   /* aw_jump_rules 0: no flight, as before */
    in->swift_swim=player_effect(p,AW_EFFECT_SWIFT_SWIM);
    in->jump=player_effect(p,AW_EFFECT_JUMP);
    in->slowfall=player_effect(p,AW_EFFECT_SLOWFALL);
    in->levitation_enabled=levitation_allowed();   /* DBG-LEVITATE-73: dbg levitate flies where the scripts disable it */
}
/* WATER-WALKING-NOT-ON-SURFACE-68: the player's Water Walking magnitude for the walk (aw_walk.c aw_walk_water_walking,
 * asked only while his feet are in the water): the active effects and the always-active spells of his list by the
 * combat layer's effect hook, as the breath asks Water Breathing (aw_breath.c); without it the active effects alone.
 * ACTOR-WATER-WALKING-NOT-APPLIED-75: the actors' steps ask it too, for their own edicts: the combat layer's hook answers
 * any actor (its effects and its always-active spells: Sinnammu Mirpal's ability); the fallback without it knows the
 * player's effects only, so an actor has none there (never the player's). */
extern float (*aw_walk_water_walking)(edict_t *p);
static float water_walking(edict_t *p) {
    if(aw_combat_effect_magnitude)return aw_combat_effect_magnitude(p,AW_EFFECT_WATER_WALKING);
    if(p && sv_player && p!=sv_player)return 0;
    return AW_EffectsCount()?AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,AW_EFFECT_WATER_WALKING,AW_EFFECT_NO_ARG):0;
}
/* STORM-WALK-NOT-SLOWED-68 (v0.0.70; aw_move.h AW_MoveStormFactor): fStromWalkMult from gfx/hud-settings.txt as the
 * builder writes it (tools/prepare_icons.py hud_settings; the combat/settings.txt move lines come from
 * tools/prepare_combat.py, which half the builder's stages read), read once; data built before it lacks the line:
 * Morrowind.esm's value. */
static float storm_walk_mult(void) {
    static float mult=-1;FILE *f=NULL;char text[512],*p;int n;float value;
    if(mult>=0)return mult;
    mult=AW_MOVE_STORM_WALK_MULT;
    n=COM_FOpenFile("gfx/hud-settings.txt",&f);
    if(f){
        if(n>0 && n<(int)sizeof(text) && fread(text,1,n,f)==(size_t)n){
            text[n]=0;
            if((p=strstr(text,"fStromWalkMult ")) && Q_sscanf(p+15,"%f",&value)==1 && value>=0 && value<=10)mult=value;
        }
        fclose(f);
    }
    return mult;
}
/* The storm's factor on a move VELOCITY (map x, y, up) while the weather at the player is a storm (aw_weather.c: only
 * outdoors, as OpenMW worldimp.cpp isInStorm), else 1. */
static float storm_factor(const float *velocity) {
    float wind[2];
    if(!AW_WeatherStorm(wind))return 1;
    return AW_MoveStormFactor(wind,velocity,storm_walk_mult());
}
/* the actors' steps (aw_walk.c AW_ActorStep): the step is the move, flat */
extern float (*aw_walk_storm_factor)(const float *move);
static float actor_storm_factor(const float *move) {
    float flat[3];flat[0]=move[0];flat[1]=move[1];flat[2]=0;
    return storm_factor(flat);
}
/* The command's input as a fraction of full input on each axis (Shift scales
 * the command by cl_movespeedkey, so it is divided out). */
static float axis(float move,float full) {return full>0?move/full:0;}
static void ground(float *forwardmove,float *sidemove) {
    aw_move_inputs_t in;float x,y,len,speed,run;
    last_factor=0;
    if(AW_MoveSuperspeed())return;
    AW_MovePlayerInputs(&in);
    run=in.running?cl_movespeedkey.value:1;
    y=axis(*forwardmove,(*forwardmove>=0?cl_forwardspeed.value:cl_backspeed.value)*run);
    x=axis(*sidemove,cl_sidespeed.value*run);
    len=sqrt(x*x+y*y);
    over_encumbered(&in,len>0 || (sv_player && sv_player->v.button2));
    last_dir[0]=last_dir[1]=0;
    if(len<=0){*forwardmove=*sidemove=0;return;}
    last_factor=len>1?1:len;last_swimming=0;last_running=in.running;last_sneaking=in.sneaking;
    /* JUMP-LEVITATE-ICARIAN-PHYSICS-72: the move's direction on the map by the body's yaw alone (movementsolver.cpp turns
     * the move by the yaw), for a moving jump */
    if(sv_player){
        vec3_t yaw,f,r,u;
        yaw[0]=yaw[2]=0;yaw[1]=sv_player->v.angles[1];AngleVectors(yaw,f,r,u);
        last_dir[0]=f[0]*y+r[0]*x;last_dir[1]=f[1]*y+r[1]*x;
    }
    speed=AW_MoveCurrentSpeed(&settings,&in,last_factor,AW_MoveStrafing(y,x))*AW_MOVE_UNIT_SCALE;
    /* STORM-WALK-NOT-SLOWED-68: the storm's wind on the move, by the direction sv_user.c SV_AirMove gives it (the body's
     * angles, nothing upward on foot) */
    if(sv_player){
        vec3_t f,r,u,wish;int i;
        AngleVectors(sv_player->v.angles,f,r,u);
        for(i=0;i<2;i++)wish[i]=f[i]*y+r[i]*x;
        wish[2]=0;speed*=storm_factor(wish);
    }
    *forwardmove=y/len*speed;*sidemove=x/len*speed;
}
static int water(float forwardmove,float sidemove,float upmove,float *wishspeed) {
    aw_move_inputs_t in;float x,y,z,len,run;
    last_factor=0;
    if(AW_MoveSuperspeed())return 0;
    AW_MovePlayerInputs(&in);in.swimming=1;in.sneaking=0;
    run=in.running?cl_movespeedkey.value:1;
    y=axis(forwardmove,(forwardmove>=0?cl_forwardspeed.value:cl_backspeed.value)*run);
    x=axis(sidemove,cl_sidespeed.value*run);
    z=axis(upmove,cl_upspeed.value*run);
    len=sqrt(x*x+y*y+z*z);
    over_encumbered(&in,len>0);
    last_factor=len>1?1:len;last_swimming=1;last_running=in.running;last_sneaking=0;
    *wishspeed=AW_MoveCurrentSpeed(&settings,&in,last_factor,AW_MoveStrafing(y,x))*AW_MOVE_UNIT_SCALE;
    /* STORM-WALK-NOT-SLOWED-68: the storm's wind on the swim too (OpenMW scales the effective velocity whatever the
     * medium), by the direction sv_user.c SV_WaterMove gives it (the view's angles, the up command added) */
    if(sv_player && len>0){
        vec3_t f,r,u,wish;int i;
        AngleVectors(sv_player->v.v_angle,f,r,u);
        for(i=0;i<3;i++)wish[i]=f[i]*forwardmove+r[i]*sidemove;
        wish[2]+=upmove;*wishspeed*=storm_factor(wish);
    }
    return 1;
}
/* Falls (aw_move.h, SCRIPTED-EVENT-FALLING-MAGE-61): the health a landing from HEIGHT original units costs, with the
 * image's game settings. */
float AW_MoveFallLoss(float height,float acrobatics,float jump,float fatigue,float fatigue_max,int *knockdown) {
    aw_move_inputs_t in;float damage,term;
    load_settings();
    memset(&in,0,sizeof(in));in.fatigue=fatigue;in.fatigue_max=fatigue_max;
    term=AW_MoveFatigueTerm(&settings,&in);
    damage=AW_MoveFallDamage(&settings,height,acrobatics,jump);
    if(knockdown)*knockdown=AW_MoveFallKnockdown(damage,acrobatics,term);
    return AW_MoveFallHealthLoss(damage,term);
}
/* The player's fall (OpenMW 0.51 mtphysics.cpp and character.cpp, aw_move.h): the drop while in the air adds to the
 * fall height, which starts again on the ground, in water, while levitating and while any Slowfall is on; the landing
 * costs the health of AW_MoveFallLoss (not in god mode, not in water). Slowfall slows the fall as OpenMW's physics
 * step does (the factor once each 1/60 s of falling). With aw_jump_rules 0 the engine's own gravity stays Quake's
 * (PHYSICS-GRAVITY-SCALE-36) and this function applies the factor itself.
 * Knockdown on a hard landing: not yet for the player (no knockdown entry outside a fight).
 * THE LANDING'S SOUNDS (LANDING-SOUND-SILENT-70, SFX-ALL-MAPPED-73; OpenMW 0.53 character.cpp 2198-2290, read, not
 * copied): the player is "in a jump" while off the ground, not swimming, not flying (levitating); the frame he no longer
 * is, without flying, he has landed: on the ground, or in water deep enough to swim. That landing plays DefaultLandWater
 * with his feet in the water, else DefaultLand (aw_glut.c AW_GlutLand); a landing that costs health plays Health Damage
 * as well (the fall damage is applied in the same step, not in god mode). */
static float fall_height,fall_z,fall_landed_height;static int fall_air,land_air;
static unsigned long falls_hurt;static float fall_last;
/* GYM-FALL-STATION-74 (STATS-GYM-73, the stats gym's fall shaft, aw_gym.c): every landing that is judged (in the air
 * with a fall height, not in water, not in god mode) told to the gym with what the rule took in and gave out: the height
 * (original units), the Acrobatics and the Jump the rule read, the fatigue and its maximum, the health lost, the
 * knockdown, the health before; called after the hurt and its sound and before the Acrobatics use. Declared here and by
 * the gym, not in aw_move.h (the CHIM world stage keys that header); NULL while the gym does not listen: one pointer test
 * a landing (DEBUG-ZERO-COST-DEFAULT-73). */
void (*aw_move_fall_seen)(float height,float acrobatics,float jump,float fatigue,float fatigue_max,float loss,int knockdown,
                          float health_before);
int AW_GlutLand(edict_t *e,int water);   /* aw_glut.c; declared here, not in aw_glut.h (the CHIM world stage keys it) */
/* RULES (JUMP-LEVITATE-ICARIAN-PHYSICS-72): the original's gravity moves the player (aw_walk_fall below), which applies
 * Slowfall in its own steps; the fall height is the same either way. Levitate stops the fall's height only while the
 * scripts allow levitation then (without it the player falls, worldimp.cpp isFlying). */
static void player_fall(edict_t *p,float seconds,int ground_now,int rules) {
    float slow,z=p->v.origin[2];
    int water=p->v.waterlevel>=1,levitate;
    static void *fall_map;
    /* a new map, a teleport or a door: no fall from where the player was (sv_maxvelocity 2000 units/s at most) */
    if(fall_map!=(void *)sv.worldmodel || fabs(z-fall_z)>64+2000*seconds){fall_map=(void *)sv.worldmodel;
        fall_height=0;fall_air=0;land_air=0;fall_z=z;return;}
    if(p->v.movetype!=MOVETYPE_WALK || p->v.health<=0){fall_height=0;fall_air=0;land_air=0;fall_z=z;return;}
    /* the effects are looked up only while any is active (a frame without: no look at the effect list) */
    if(rules){slow=AW_MoveSlowFallFactor(player_effect(p,AW_EFFECT_SLOWFALL));levitate=levitating(p);}
    else{
        slow=AW_EffectsCount()?AW_MoveSlowFallFactor(AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,AW_EFFECT_SLOWFALL,AW_EFFECT_NO_ARG)):1;
        levitate=AW_EffectsCount() && AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,AW_EFFECT_LEVITATE,AW_EFFECT_NO_ARG)>0;
    }
    if(!ground_now){
        if(!rules && slow<1 && p->v.velocity[2]<0){
            int steps=(int)(seconds*60+.5f);
            if(steps<1)steps=1;
            if(steps>15)steps=15;
            while(steps-->0)p->v.velocity[2]*=slow;
        }
        if(slow<1 || p->v.waterlevel>=2 || levitate)fall_height=0;
        else if(z<fall_z)fall_height+=(fall_z-z)/AW_MOVE_UNIT_SCALE;
        fall_air=1;
    }else{
        if(fall_air && slow>=1 && !water && z<fall_z)fall_height+=(fall_z-z)/AW_MOVE_UNIT_SCALE;
        if(fall_air && fall_height>0 && !water && !((int)p->v.flags&FL_GODMODE)){
            aw_move_inputs_t in;float loss,jump,before=p->v.health;int knockdown=0;
            AW_MovePlayerInputs(&in);
            jump=rules?in.jump:AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,AW_EFFECT_JUMP,AW_EFFECT_NO_ARG);
            loss=AW_MoveFallLoss(fall_height,in.acrobatics,jump,in.fatigue,in.fatigue_max,&knockdown);
            fall_landed_height=fall_height;
            if(loss>0){falls_hurt++;fall_last=loss;AW_CombatHurtPlayer(loss,"a fall");
                AW_CombatSoundPlay(AW_SND_HEALTH);   /* character.cpp: Health Damage on the fall damage */
            }
            if(aw_move_fall_seen)aw_move_fall_seen(fall_height,in.acrobatics,jump,in.fatigue,in.fatigue_max,loss,knockdown,
                                                   before);
            if(loss>0){
                /* LEVEL-UP-INGAME-62: a hurting landing that does not knock the player down is an Acrobatics_Fall
                 * use (OpenMW 0.51 character.cpp, after the fall damage) */
                if(!knockdown)AW_LevelupUse(AW_LU_ACROBATICS,AW_USE_FALL,1);}
        }
        fall_height=0;fall_air=0;
    }
    /* the landing's sound (the header above): in a jump = off the ground, not swimming, not flying */
    {int in_jump=!ground_now && p->v.waterlevel<2 && !levitate;
        if(land_air && !in_jump && !levitate && p->v.health>0)AW_GlutLand(p,water);
        land_air=in_jump;}
    fall_z=z;
}
/* JUMP-LEVITATE-ICARIAN-PHYSICS-72: the player's jump by the original's rules (aw_move.h; OpenMW 0.53 character.cpp
 * 2198-2238, read, not copied), in the move's own step: on the ground, not swimming (deep lava is walked on, docs/LAVA.md),
 * not sneaking, not flying, with getJump over 0 (AW_MoveJumpVelocity: the live Acrobatics with its Fortify and Drain, the
 * load, the fatigue before the jump's cost, a Jump effect). Standing it goes straight up at getJump; moving, 0.707 of it
 * up and 0.707 of it along the move (the level part x the race's weight, as character.cpp 2507-2508 scales the move).
 * The jump key is taken off the game code's pre-think on the ground (world.qc PlayerPreThink, its fixed 150 units/s);
 * in deep water it stays there (the swim up). The velocity becomes the air inertia (movementsolver.cpp 172-174). 1 when
 * the player jumped. */
static int engine_jump(edict_t *p,int ground_now) {
    aw_move_inputs_t in;aw_move_jump_terms_t terms;float v,out[3],scale;int want;
    if(!ground_now)return 0;
    air_xy[0]=air_xy[1]=0;                                  /* on the ground the inertia is 0 (movementsolver.cpp 430-431) */
    if(p->v.waterlevel>=2 && p->v.watertype!=CONTENTS_LAVA)return 0;
    want=p->v.button2 || aw_move_force_jump || (aw_move_force_move_jump && last_factor>0);
    p->v.button2=0;
    if(!want || levitating(p))return 0;
    AW_MovePlayerInputs(&in);
    if(in.sneaking)return 0;
    AW_MoveJumpTerms(&settings,&in,&terms);v=terms.velocity;
    if(!(v>0))return 0;                                     /* over the limit, knocked down, dead */
    scale=in.scale>0?in.scale:1;
    AW_MoveJumpVector(v*AW_MOVE_UNIT_SCALE,last_factor>0?last_dir[0]:0,last_factor>0?last_dir[1]:0,out);
    p->v.velocity[0]=air_xy[0]=out[0]*scale;p->v.velocity[1]=air_xy[1]=out[1]*scale;p->v.velocity[2]=out[2];
    p->v.flags=(int)p->v.flags&~FL_ONGROUND;
    jumps_made++;jump_last=v;
    /* MAGIC-EFFECTS-PARITY-TABLE-72: what the readout shows of this jump; its flight is measured by jump_track */
    memset(&jump_record,0,sizeof(jump_record));
    jump_record.terms=terms;jump_record.scale=scale;
    jump_record.carried=in.carried;jump_record.burden=in.burden;jump_record.feather=in.feather;
    jump_record.capacity=AW_MoveCapacity(&settings,&in);jump_record.fatigue=in.fatigue;jump_record.fatigue_max=in.fatigue_max;
    jump_record.running=in.running!=0;jump_record.moving=last_factor>0;
    VectorCopy(p->v.velocity,jump_record.velocity);
    VectorCopy(p->v.origin,jump_record.from);VectorCopy(p->v.origin,jump_record.to);jump_record.peak=p->v.origin[2];
    jump_record.end=AW_MOVE_JUMP_END_AIR;jump_flying=1;jump_start=sv.time;
    return 1;
}
/* MAGIC-EFFECTS-PARITY-TABLE-72: the last jump's flight, in the after-move step before a new jump: the highest point, and
 * where and when it ends (on the ground, in deep water, flying) */
static void jump_track(edict_t *p,int ground_now) {
    int end;
    if(!jump_flying)return;
    if(p->v.origin[2]>jump_record.peak)jump_record.peak=p->v.origin[2];
    end=ground_now?AW_MOVE_JUMP_END_GROUND:p->v.waterlevel>=2?AW_MOVE_JUMP_END_WATER:
        levitating(p)?AW_MOVE_JUMP_END_FLYING:AW_MOVE_JUMP_END_AIR;
    if(end==AW_MOVE_JUMP_END_AIR)return;
    jump_flying=0;jump_record.end=end;VectorCopy(p->v.origin,jump_record.to);jump_record.air=(float)(sv.time-jump_start);
}
int AW_MoveJumpLast(aw_move_jump_record_t *r) {
    if(!jumps_made)return 0;
    *r=jump_record;
    return 1;
}
/* spelleffects.cpp 965-977 (read, not copied): while the scripts disable levitation (DisableLevitation) a Levitate
 * effect on the player is taken off, with the game's line sLevitateDisabled. The pool's effects only: an always-active
 * spell's Levitate stays on its list and simply does not fly (levitating() asks the switch). */
/* DBG-LEVITATE-73: dbg levitate's entry is not one of them: it stays, with no line (put back at once when the spells'
 * entries are taken off). */
static int debug_levitate_land(void);
static void debug_levitate_keep(void);
static void levitation_forbidden(void) {
    static char line[96];
    if(AW_ControlAllowed(AW_CONTROL_LEVITATION) || !AW_EffectsCount() ||
       !(AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,AW_EFFECT_LEVITATE,AW_EFFECT_NO_ARG)>(dbg_lev.on?dbg_lev.magnitude:0)))return;
    if(AW_EffectsEnd(NULL,AW_ACTOR_PLAYER_REF,AW_EFFECT_LEVITATE)<=0)return;
    if(dbg_lev.on)debug_levitate_land();
    levitate_removed++;
    /* the line from the user's own master (tools/prepare_levelup.py TEXTS); the fallback's wording is not checked
     * against the master */
    if(!line[0] && !AW_LevelupGameText("sLevitateDisabled",line,sizeof(line)))strcpy(line,"Levitation magic does not work here.");
    AW_UISubtitle("",line,3);
}
void AW_MoveJumpStatus(unsigned long *jumps,float *last_jump,float *landed_height,unsigned long *removed) {
    if(jumps)*jumps=jumps_made;
    if(last_jump)*last_jump=jump_last;
    if(landed_height)*landed_height=fall_landed_height;
    if(removed)*removed=levitate_removed;
}
/* After the move: running, swimming and sneaking cost fatigue per second of
 * input (character.cpp), a jump costs its own (physicssystem.cpp). The jump is
 * seen as leaving the ground upwards with the jump button held. */
/* WEREWOLF-PLAYER-NO-ATTACK-73 (aw_move.h AW_MoveWolfRun): the WolfRun rule for this move, read before the move's state
 * is cleared below; out of the form nothing is read */
static int wolf_run;
int AW_MoveWolfRun(void) {return wolf_run;}
static int wolf_run_now(edict_t *p) {
    aw_move_inputs_t in;
    if(!p || !aw_move_werewolf || last_factor<=0)return 0;
    AW_MovePlayerInputs(&in);in.swimming=last_swimming;in.running=last_running;in.sneaking=last_sneaking;
    return AW_MoveWolfRunSound(&in,1);
}
static void after(float seconds) {
    edict_t *p=sv_player;aw_move_inputs_t in;float loss;int ground_now,jumped,rules;
    wolf_run=wolf_run_now(p);
    if(!p)return;
    if(dbg_lev.on)debug_levitate_keep();   /* DBG-LEVITATE-73: off, this one test */
    /* DBG-SUPERSPEED-62: endless stamina while superspeed is on: whatever spent fatigue (a run, a jump, a swing, a block,
     * a blow taken) is filled again every move */
    if(AW_MoveSuperspeed())AW_CombatPlayerFatigueFill();
    ground_now=((int)p->v.flags&FL_ONGROUND)!=0;
    rules=rules_on(p);
    player_fall(p,seconds,ground_now,rules);
    jump_track(p,ground_now);
    if(rules){
        /* JUMP-LEVITATE-ICARIAN-PHYSICS-72: the jump is made here, so it is seen in the frame it is made */
        levitation_forbidden();
        jumped=engine_jump(p,ground_now);
        prev_ground=ground_now && !jumped;prev_jump=0;
        if(p->v.waterlevel>=2 || levitating(p))air_xy[0]=air_xy[1]=0;   /* swimming, flying: no inertia */
    }else{
        /* aw_jump_rules 0, superspeed, noclip, dbg vanish: the method before (the game code's jump, Quake's air) */
        air_xy[0]=air_xy[1]=0;
        /* SKILL-RAISE-NOT-SEEN-62: the jump itself happens after this think (the game code's pre-think), so the frame
         * that first sees the player off the ground carries the NEXT command: a tapped jump key is already up there. The
         * button of the frame before counts too, else only a held key was ever a jump (no Acrobatics use, no jump
         * fatigue). */
        jumped=prev_ground && !ground_now && p->v.velocity[2]>0 && (p->v.button2 || prev_jump);
        prev_ground=ground_now;prev_jump=p->v.button2!=0;
        /* v0.0.63 (MWSCRIPT-GAPS-63): ForceJump holds the jump button; ForceMoveJump while the player moves (OpenMW
         * controlextensions.cpp Flag_ForceJump, Flag_ForceMoveJump); the game code's next think jumps from the ground */
        if(ground_now && (aw_move_force_jump || (aw_move_force_move_jump && last_factor>0)))p->v.button2=1;
    }
    if(AW_MoveSuperspeed() || (last_factor<=0 && !jumped)){last_factor=0;return;}
    AW_MovePlayerInputs(&in);in.swimming=last_swimming;in.running=last_running;in.sneaking=last_sneaking;
    loss=AW_MoveMaxSpeed(&settings,&in)>0?AW_MoveFatigueRate(&settings,&in)*last_factor*seconds:0;
    if(jumped)loss+=AW_MoveJumpFatigue(&settings,&in);
    /* LEVEL-UP-58: Acrobatics_Jump at the jump, Athletics per second of running on the ground (not sneaking) or of
     * swimming (OpenMW character.cpp) */
    if(jumped)AW_LevelupUse(AW_LU_ACROBATICS,AW_USE_JUMP,1);
    if(last_factor>0)AW_LevelupMoveSeconds(in.running && ground_now && !in.sneaking,in.swimming,seconds);
    last_factor=0;
    if(loss>0)AW_CombatPlayerFatigueLoss(loss);
}
/* JUMP-LEVITATE-ICARIAN-PHYSICS-72, sv_user.c SV_AirMove (aw_move_air): the player's move off the ground under the rules.
 * FORWARDMOVE and SIDEMOVE are the move ground() made (the original's speed, AmiWind units/s). Flying: along the view,
 * pitch and yaw, no inertia, nothing else (movementsolver.cpp 162-167). In the air: the move by the body's yaw x the air
 * factor of the live Acrobatics (character.cpp 2217-2224), plus the jump's inertia (movementsolver.cpp 175-176); the up
 * part is the edict's own and gravity's (aw_walk_fall). 0 = Quake's own move (on the ground, the rules off). */
static int air(float forwardmove,float sidemove,int onground) {
    edict_t *p=sv_player;vec3_t f,r,u,yaw;float factor;int i;
    if(!rules_on(p))return 0;
    if(levitating(p)){
        air_xy[0]=air_xy[1]=0;
        AngleVectors(p->v.v_angle,f,r,u);
        for(i=0;i<3;i++)p->v.velocity[i]=f[i]*forwardmove+r[i]*sidemove;
        return 1;
    }
    if(onground)return 0;
    factor=AW_MoveAirFactor(&settings,!aw_character.valid?30:aw_character.skills[SKILL_ACROBATICS]>0?
                            (float)aw_character.skills[SKILL_ACROBATICS]:0);   /* modified, never below 0 */
    yaw[0]=yaw[2]=0;yaw[1]=p->v.angles[1];AngleVectors(yaw,f,r,u);
    for(i=0;i<2;i++)p->v.velocity[i]=air_xy[i]+(f[i]*forwardmove+r[i]*sidemove)*factor;
    return 1;
}
/* the player, as SV_Physics_Client walks him (aw_walk.c; an actor's trial step passes another edict) */
static int walk_player(edict_t *p) {return p && sv.active && svs.clients && p==svs.clients[0].edict;}
/* aw_walk.c AW_WalkPlayer (aw_walk_levitating): 1 while the player flies (no gravity, no hold on the ground) */
static int walk_levitating(edict_t *p) {return walk_player(p) && levitating(p);}
/* aw_walk.c AW_WalkPlayer (aw_walk_fall): the player off the ground under the rules, the frame's seconds (host_frametime,
 * as SV_AddGravity reads them) of the original's gravity by OpenMW's physics steps (AW_MoveFlightSteps, in AmiWind units:
 * GravityUnits and MaxFallSpeed x 0.25, Slowfall's factor on the up part while falling and on the inertia). *MOVE_VZ: the
 * up speed that moves the player as those steps do in those seconds; *END_VZ: the inertia's up part after them. A dead
 * player falls so too. 0 = Quake's sv_gravity. */
static int walk_fall(edict_t *p,float *move_vz,float *end_vz) {
    float vz,moved,seconds=(float)host_frametime;
    if(!walk_player(p) || !jump_rules.value || AW_MoveSuperspeed() || AW_VanishMovetype(p)!=MOVETYPE_WALK || !(seconds>0))
        return 0;
    vz=p->v.velocity[2];
    moved=AW_MoveFlightSteps(&vz,air_xy,seconds,AW_MOVE_GRAVITY*AW_MOVE_UNIT_SCALE,
                             AW_MoveSlowFallFactor(player_effect(p,AW_EFFECT_SLOWFALL)),
                             AW_MOVE_MAX_FALL_SPEED*AW_MOVE_UNIT_SCALE);
    *move_vz=moved/seconds;*end_vz=vz;
    return 1;
}
/* view.c: the lowered eye while sneaking (SNEAK-58) */
extern float (*aw_view_sneak)(void);
static float view_sneak(void) {return AW_MoveSneaking()?1.0f:0.0f;}
static int toggle_word(char *text) {
    if(!Q_strcasecmp(text,"on") || !Q_strcasecmp(text,"true") || !strcmp(text,"1"))return 1;
    if(!Q_strcasecmp(text,"off") || !Q_strcasecmp(text,"false") || !strcmp(text,"0"))return 0;
    return -1;
}
/* superspeed / dbg superspeed [on/off, true/false or 1/0]; no argument turns it the other way (DBG-SUPERSPEED-62: a
 * bare dbg superspeed only printed the state before), then the state and the speeds. */
static void superspeed_command(void) {
    aw_move_inputs_t in;int on=-1;
    if(Cmd_Argc()>2 || (Cmd_Argc()==2 && (on=toggle_word(Cmd_Argv(1)))<0)){
        Con_Printf("Usage: superspeed [on/off, true/false or 1/0]; no argument turns it the other way (not saved).\n");return;}
    Cvar_SetValue(superspeed.name,Cmd_Argc()==2?on:!AW_MoveSuperspeed());
    if(AW_MoveSuperspeed()){
        AW_DebugUse(AW_DEBUG_USE_STATS);   /* SAVE-ANCESTRY-75: the debug-use mark */
        Con_Printf("superspeed ON: the old fixed fast speeds, walk %ld, run %ld units/s; endless stamina; Speed, Athletics and Acrobatics read as 100\n",
                   (long)cl_forwardspeed.value,(long)(cl_forwardspeed.value*cl_movespeedkey.value));return;}
    AW_MovePlayerInputs(&in);
    {float scale=(in.scale>0?in.scale:1)*AW_MOVE_UNIT_SCALE;
     Con_Printf("superspeed OFF: the original's speeds, walk %ld, run %ld, swim %ld units/s\n",
                (long)(AW_MoveWalkSpeed(&settings,&in)*scale+.5f),(long)(AW_MoveRunSpeed(&settings,&in)*scale+.5f),
                (long)(AW_MoveSwimSpeed(&settings,&in)*scale+.5f));
     Con_Printf(" (Speed %ld, Athletics %ld, load %ld of %ld)\n",(long)in.speed,(long)in.athletics,
                (long)(in.carried+.5f),(long)(AW_MoveCapacity(&settings,&in)+.5f));}
}
/* MAGIC-EFFECTS-PARITY-TABLE-72: dbg jump [status] (aw_jump_status): the last jump the rules made and the jump now, with
 * getJump's terms (OpenMW npc.cpp getJump: the skill, a Jump effect, the load, the run key, the fatigue), the race's
 * weight that scales a moving jump's level part (character.cpp 2507-2508), the take-off velocity, and the flight as
 * measured: from the take-off to where it ended, along the ground and up, in original units, and its seconds. */
static void jump_terms_print(const aw_move_jump_terms_t *t) {
    Con_Printf("  getJump %.1f orig/s = ((skill %.3f + Jump %.1f) x load %.3f x run %.2f x fatigue %.4f + %.1f) / 3\n",
               t->velocity,t->skill_term,t->jump_term,t->load_term,t->run_term,t->fatigue_term,AW_MOVE_GRAVITY);
    Con_Printf("  Acrobatics %.0f, load %.3f of the limit, air move x %.3f\n",t->acrobatics,t->load,t->air_factor);
}
static void jump_status_command(void) {
    static const char *ends[]={"still in the air","landed","in deep water","flying"};
    const aw_move_jump_record_t *r=&jump_record;aw_move_inputs_t in;aw_move_jump_terms_t now;
    if(Cmd_Argc()>2 || (Cmd_Argc()==2 && Q_strcasecmp(Cmd_Argv(1),"status"))){
        Con_Printf("Usage: dbg jump [status]: the last jump and the jump now, with getJump's terms\n");return;}
    Con_Printf("Jump rules: %s; jumps made by them %lu\n",jump_rules.value?"the original's (aw_jump_rules 1)":
               "the method before (aw_jump_rules 0)",jumps_made);
    if(jumps_made){
        float dx=r->to[0]-r->from[0],dy=r->to[1]-r->from[1],level=(float)sqrt((double)(dx*dx+dy*dy));
        float along=(float)sqrt((double)(r->velocity[0]*r->velocity[0]+r->velocity[1]*r->velocity[1]));
        float seconds=r->end==AW_MOVE_JUMP_END_AIR?(float)(sv.time-jump_start):r->air;
        Con_Printf("The last jump (%s%s):\n",r->moving?"moving":"standing",r->running?", running":"");
        jump_terms_print(&r->terms);
        Con_Printf("  race weight %.3f, carried %.1f + Burden %.1f - Feather %.1f of %.1f, fatigue %.1f of %.1f\n",
                   r->scale,r->carried,r->burden,r->feather,r->capacity,r->fatigue,r->fatigue_max);
        Con_Printf("  take-off: up %.1f, along %.1f orig/s\n",r->velocity[2]/AW_MOVE_UNIT_SCALE,along/AW_MOVE_UNIT_SCALE);
        Con_Printf("  flight: %s after %.2f s; %.1f along, top %.1f up, end %.1f up, orig units\n",ends[r->end],seconds,
                   level/AW_MOVE_UNIT_SCALE,(r->peak-r->from[2])/AW_MOVE_UNIT_SCALE,(r->to[2]-r->from[2])/AW_MOVE_UNIT_SCALE);
        Con_Printf("  from %.1f %.1f %.1f to %.1f %.1f %.1f (map units)\n",r->from[0],r->from[1],r->from[2],
                   r->to[0],r->to[1],r->to[2]);
    }
    AW_MovePlayerInputs(&in);AW_MoveJumpTerms(&settings,&in,&now);
    Con_Printf("A jump now (%s):\n",in.running?"running":"walking");
    jump_terms_print(&now);
    Con_Printf("  race weight %.3f, carried %.1f + Burden %.1f - Feather %.1f of %.1f, fatigue %.1f of %.1f\n",
               in.scale>0?in.scale:1,in.carried,in.burden,in.feather,AW_MoveCapacity(&settings,&in),in.fatigue,in.fatigue_max);
}
/* DBG-LEVITATE-73 (v0.0.73): dbg levitate [on [MAGNITUDE] / off / MAGNITUDE / status] (aw_levitate). The player's own
 * Levitate: a constant entry of the effect pool on his record with the debug source (aw_effects.h
 * AW_EFFECT_SOURCE_DEBUG), so the flight, its speed by the magnitude (AW_MoveMaxSpeed), the fall it stops, the scripts'
 * GetEffect and the HUD's icon (aw_fxrow.c, its source shown as the debug command) are the effect's own, with no clock
 * until it is switched off. Not refused, and the scripts' levitation switch never changed, where they disable it
 * (levitation_allowed; levitation_forbidden leaves this entry on). Never saved (AW_EffectsExport leaves it out): a load
 * moves the pool's generation and the command ends with a line; New Game ends it (aw_reset.h). No sound: the record's
 * sounds (MGEF cast, bolt, hit, area) are a cast's, OpenMW plays them only when a spell is cast and hits
 * (mwmechanics/spellcasting.cpp 497-515); this lands no spell. Off: one test a frame (after); on: one look over the
 * player's pool entries a frame, the entry put back when something took it off (a script's RemoveEffects). */
aw_actor_t *AW_MwscriptPlayerRecord(void);   /* aw_mwhost.c (aw_cast.h) */
int AW_EffectsHasFrom(uint32_t owner,int effect,int source);   /* aw_effects.c (not in aw_effects.h: world stages key it) */
static int debug_levitate_entry(void) {
    return AW_EffectsHasFrom(AW_ACTOR_PLAYER_REF,AW_EFFECT_LEVITATE,AW_EFFECT_SOURCE_DEBUG);
}
static int debug_levitate_land(void) {
    aw_actor_t *a=AW_MwscriptPlayerRecord();
    if(!a || !AW_EffectsLand(a,AW_EFFECT_LEVITATE,AW_EFFECT_NO_ARG,dbg_lev.magnitude,AW_EFFECT_CONSTANT,AW_EFFECT_SOURCE_DEBUG))
        return 0;
    dbg_lev.generation=AW_EffectsGeneration();dbg_lev.landed++;
    return 1;
}
static void debug_levitate_off(const char *why) {
    aw_actor_t *a=dbg_lev.on?AW_MwscriptPlayerRecord():NULL;
    if(a)AW_EffectsRemoveSource(a,AW_EFFECT_SOURCE_DEBUG);
    if(dbg_lev.on && why)Con_Printf("dbg levitate: off (%s)\n",why);
    dbg_lev.on=0;
}
/* every move while on (after): a load or a New Game ends it; a taken entry is put back */
static void debug_levitate_keep(void) {
    if(AW_EffectsGeneration()!=dbg_lev.generation){dbg_lev.on=0;Con_Printf("dbg levitate: off (a game was loaded or started)\n");return;}
    if(!debug_levitate_entry() && !debug_levitate_land())debug_levitate_off("its entry could not be put back on the player");
}
/* New Game (aw_reset.h): off, the pool's own reset takes the entry */
static void debug_levitate_reset(int new_game) {(void)new_game;dbg_lev.on=0;}
static unsigned long debug_levitate_digest(void) {return (unsigned long)dbg_lev.on;}
static void levitate_status(edict_t *p) {
    aw_move_inputs_t in;float scale;
    if(!dbg_lev.on){Con_Printf("dbg levitate: off\n");return;}
    AW_MovePlayerInputs(&in);scale=(in.scale>0?in.scale:1)*AW_MOVE_UNIT_SCALE;
    Con_Printf("dbg levitate ON: Levitate %ld pts on the player from this command, no end until off; not saved (landed %lu times)\n",
               (long)(dbg_lev.magnitude+.5f),dbg_lev.landed);
    if(levitating(p))Con_Printf(" flying: %ld units/s along the view (Speed %ld + Levitate %ld in all)%s\n",
                                (long)(AW_MoveMaxSpeed(&settings,&in)*scale+.5f),(long)in.speed,(long)(in.levitate+.5f),
                                AW_ControlAllowed(AW_CONTROL_LEVITATION)?"":"; the scripts disable levitation here, this one flies anyway");
    else Con_Printf(" not flying now: %s\n",!p?"no game":!rules_on(p)?"jump rules off, superspeed, noclip or dbg vanish":
                    paralyzed(p)?"paralysed":"no Levitate magnitude");
}
static void levitate_command(void) {
    edict_t *p=sv.active && svs.clients?svs.clients[0].edict:NULL;char *a=Cmd_Argc()>1?Cmd_Argv(1):"";
    int on=-1,n=Cmd_Argc();char *end;float m=dbg_lev.on?dbg_lev.magnitude:DEBUG_LEVITATE_DEFAULT;long v;
    if(n>3 || (n==3 && Q_strcasecmp(a,"on"))){
        Con_Printf("Usage: dbg levitate [on [MAGNITUDE] / off / MAGNITUDE / status]; no argument toggles (1..%d, default %d; not saved)\n",
                   DEBUG_LEVITATE_MAX,DEBUG_LEVITATE_DEFAULT);return;}
    if(!Q_strcasecmp(a,"status")){levitate_status(p);return;}
    if(n==1)on=!dbg_lev.on;
    else if(!Q_strcasecmp(a,"on"))on=1;
    else if(!Q_strcasecmp(a,"off"))on=0;
    if(n>1 && on<0){a=Cmd_Argv(1);on=1;}else if(n==3)a=Cmd_Argv(2);else a="";
    if(*a){
        v=strtol(a,&end,10);
        if(*end || v<1 || v>DEBUG_LEVITATE_MAX){Con_Printf("dbg levitate: the magnitude is a whole number 1..%d\n",DEBUG_LEVITATE_MAX);return;}
        m=(float)v;
    }
    if(!on){if(!dbg_lev.on)Con_Printf("dbg levitate: off\n");else debug_levitate_off("switched off");return;}
    if(!p || !AW_MwscriptPlayerRecord()){Con_Printf("dbg levitate: no game running\n");return;}
    if(dbg_lev.on)debug_levitate_off(NULL);   /* a new magnitude: the old entry goes first */
    dbg_lev.magnitude=m;dbg_lev.on=1;
    AW_DebugUse(AW_DEBUG_USE_WORLD);   /* SAVE-ANCESTRY-75: the debug-use mark: a forced effect */
    if(!debug_levitate_land()){dbg_lev.on=0;Con_Printf("dbg levitate: the player's effects are full (%d)\n",AW_EFFECTS_PLAYER);return;}
    levitate_status(p);
}
extern float (*aw_worldui_encumbrance)(float *capacity);   /* aw_worldui.c: the inventory window's burden bar */
void AW_MoveInit(void) {
    aw_worldui_encumbrance=AW_PlayerEncumbrance;
    Cvar_RegisterVariable(&superspeed);
    Cvar_RegisterVariable(&sneak_toggle);   /* PLAYER-SNEAK-NOT-HELD-69 */
    Cvar_RegisterVariable(&jump_rules);     /* JUMP-LEVITATE-ICARIAN-PHYSICS-72 */
    Cmd_AddCommand("superspeed",superspeed_command);
    Cmd_AddCommand("aw_jump_status",jump_status_command);   /* MAGIC-EFFECTS-PARITY-TABLE-72: dbg jump */
    Cmd_AddCommand("aw_levitate",levitate_command);          /* DBG-LEVITATE-73: dbg levitate */
    AW_ResetRegister("debug levitate (dbg levitate)",debug_levitate_reset,debug_levitate_digest);
    aw_move_ground=ground;aw_move_water=water;aw_move_after=after;aw_view_sneak=view_sneak;
    aw_move_air=air;aw_walk_fall=walk_fall;aw_walk_levitating=walk_levitating;
    aw_walk_water_walking=water_walking;
    aw_walk_storm_factor=actor_storm_factor;   /* STORM-WALK-NOT-SLOWED-68: the actors' steps */
}
