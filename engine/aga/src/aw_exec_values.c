/* SPDX-License-Identifier: GPL-2.0-or-later */
/* The game's state a step's condition reads (aw_exec.h THE GAME'S STATE A CONDITION READS; CONSOLE-HOST-CHANNEL-FAST-73):
 * only what a player can see or learn in the game: the bars (health, magicka, fatigue of the character sheet), the
 * bounty (the stats window), an item's count (the inventory), a quest's stage (the journal), a skill or an attribute
 * as the stats window shows it (its own sheet, aw_statswin.c AW_StatsSheet), whether an actor is dead,
 * whether someone fights the player, the name of the actor under the crosshair, and what the use key would take
 * (focus, DBG-INTERACT-FIND-LADDER-75; and the events a script's handlers answer, at the end). Each answer says what it
 * read. No float formatting (ENGINE-FPU-UNIMPL-31): numbers are written with integers. */
#include <ctype.h>
#include <stdlib.h>
#include "quakedef.h"
#include "aw_state.h"
#include "aw_actorstate.h"
#include "aw_character.h"
#include "aw_combat.h"
#include "aw_pcstanding.h"
#include "aw_statswin.h"
#include "aw_exec.h"
#include "aw_interact.h"

/* V with one decimal when it has one ("37", "37.5") */
static const char *number_text(char *out,int size,double v)
{
    long n=(long)(v*10.0+(v<0?-0.5:0.5));
    if(n%10==0)snprintf(out,size,"%ld",n/10);
    else snprintf(out,size,"%s%ld.%ld",n<0?"-":"",labs(n)/10,labs(n)%10);
    return out;
}

/* 1 when A and B name the same thing: letters in either case, spaces, '-' and '_' not counted ("light_armor" is the
 * stats window's "Light Armor", "handtohand" its "Hand-to-hand") */
static int same_name(const char *a,const char *b)
{
    for(;;){
        while(*a==' ' || *a=='-' || *a=='_')a++;
        while(*b==' ' || *b=='-' || *b=='_')b++;
        if(!*a || !*b)return !*a && !*b;
        if(tolower((unsigned char)*a)!=tolower((unsigned char)*b))return 0;
        a++;b++;
    }
}
/* a skill (SKILL 1) or an attribute by its name in the stats window (aw_statswin.c): its number, -1 none */
static int stat_index(int is_skill,const char *name)
{
    int i,n=is_skill?27:8;
    for(i=0;i<n;i++)if(same_name(name,is_skill?AW_StatsSkillName(i):AW_StatsAttributeName(i)))return i;
    return -1;
}

/* NEEDLE in HAY, letters in either case */
static int has(const char *hay,const char *needle)
{
    int i,j;
    if(!*needle)return 1;
    for(i=0;hay[i];i++){
        for(j=0;needle[j] && hay[i+j] && tolower((unsigned char)hay[i+j])==tolower((unsigned char)needle[j]);j++);
        if(!needle[j])return 1;
    }
    return 0;
}

static int game_value(int cond,const char *arg,double *value,char *seen,int size)
{
    static const char *const bar[3]={"health","magicka","fatigue"};
    char a[24],b[24];int row,dead;edict_t *e;
    switch(cond){
    case AW_EXEC_W_HEALTH:case AW_EXEC_W_MAGICKA:case AW_EXEC_W_FATIGUE:
        row=cond-AW_EXEC_W_HEALTH;
        if(!aw_character.valid){snprintf(seen,size,"no character yet");return 0;}
        *value=aw_character.current[row];
        snprintf(seen,size,"%s %s of %s",bar[row],number_text(a,sizeof(a),*value),
                 number_text(b,sizeof(b),aw_character.maximum[row]));
        if(*arg=='%'){   /* health OP N%: in percent of the player's own maximum, as it is now; 100 exactly when full */
            if(!(aw_character.maximum[row]>0))return 0;
            *value=*value/aw_character.maximum[row]*100.0;
        }
        return 1;
    case AW_EXEC_W_BOUNTY:
        *value=AW_StandingCrime();
        snprintf(seen,size,"bounty %ld",(long)*value);
        return 1;
    case AW_EXEC_W_ITEM:
        *value=AW_StateGet(&aw_state,AW_ITEM,arg);
        snprintf(seen,size,"item %s: %ld carried",arg,(long)*value);
        return 1;
    case AW_EXEC_W_JOURNAL:
        *value=AW_StateGet(&aw_state,AW_JOURNAL,arg);
        snprintf(seen,size,"journal %s: stage %ld",arg,(long)*value);
        return 1;
    case AW_EXEC_W_SKILL:case AW_EXEC_W_ATTRIBUTE:   /* as the stats window shows them (GAME-RECORDER-61) */
        {aw_stats_sheet_t sheet;int is_skill=cond==AW_EXEC_W_SKILL,i=stat_index(is_skill,arg);   /* (on the stack, as
                                                                                          aw_security.c reads it) */
         if(i<0){snprintf(seen,size,"no %s %s (the stats window's names)",is_skill?"skill":"attribute",arg);return 0;}
         if(!AW_StatsSheet(&sheet)){snprintf(seen,size,"no character yet");return 0;}
         *value=is_skill?sheet.skills[i]:sheet.attributes[i];
         snprintf(seen,size,"%s %s",is_skill?AW_StatsSkillName(i):AW_StatsAttributeName(i),
                  number_text(a,sizeof(a),*value));
         return 1;}
    case AW_EXEC_W_DEAD:case AW_EXEC_W_ALIVE:
        if(!AW_ActorStateReady()){snprintf(seen,size,"the actors' table is not open");return 0;}
        if((row=AW_ActorFind(arg))<0){snprintf(seen,size,"no actor %s in the game",arg);return 0;}
        dead=AW_ActorDeadCount(row);
        *value=cond==AW_EXEC_W_DEAD?dead>0:dead==0;
        snprintf(seen,size,"%s: %s (dead count %d)",arg,dead>0?"dead":"alive",dead);
        return 1;
    case AW_EXEC_W_HOSTILE:
        *value=AW_PlayerInCombat()?1:0;
        snprintf(seen,size,"%d fighting the player%s",AW_CombatHostiles(),*value?"":" (no fight)");
        return 1;
    case AW_EXEC_W_TARGET:
        if(!sv.active || !sv_player){snprintf(seen,size,"no player in a world");return 0;}
        e=AW_NPCTarget(sv_player,sv_player->v.v_angle);
        *value=e && has(pr_strings+e->v.netname,arg);
        snprintf(seen,size,"target %s",e?pr_strings+e->v.netname:"none");
        return 1;
    case AW_EXEC_W_FOCUS:
        /* DBG-INTERACT-FIND-LADDER-75 (aw_interact.h AW_InteractFocusIs): the use key's own focus in its own order, the
         * same reading dbg focus prints; "target" above reads a person's name only */
        return AW_InteractFocusIs(arg,value,seen,size);
    default:
        return 0;
    }
}

/* THE EVENTS (aw_exec.h EVENTS): the screens the remote console's state file names (aw_remote.c: the dialogue window,
 * the level-up box, a message box), the player's death (AW_PlayerDead, quakedef.h) and a guard's arrest talk
 * (aw_crime.c, once for each new one) */
unsigned long AW_CrimeArrests(void);   /* aw_crime.c */
static unsigned game_events(void)
{
    static unsigned long arrests_seen;static int arrests_known;
    const char *screen=AW_RemoteScreen();unsigned bits=0;unsigned long arrests=AW_CrimeArrests();
    if(!strcmp(screen,"messagebox"))bits|=1u<<AW_EXEC_EV_MESSAGEBOX;
    if(!strcmp(screen,"levelup"))bits|=1u<<AW_EXEC_EV_LEVELUP;
    if(!strcmp(screen,"dialogue"))bits|=1u<<AW_EXEC_EV_DIALOGUE;
    /* only once the player is in the world: while a map loads (sv_main.c clears spawned until host_cmd.c's spawn sets
     * it) the new edict's health is still 0, and a door-less load (map, the gym) sets it from aw_character later
     * (aw_scene.c), so a map's first frames read as a death (EXEC-DEATH-EVENT-ON-MAP-LOAD-73) */
    if(AW_PlayerDead() && svs.clients[0].spawned)bits|=1u<<AW_EXEC_EV_DEATH;
    if(arrests_known && arrests!=arrests_seen)bits|=1u<<AW_EXEC_EV_ARREST;
    arrests_seen=arrests;arrests_known=1;
    return bits;
}

void AW_ExecValuesInit(void){aw_exec_value=game_value;aw_exec_events=game_events;}
