/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_aimat.c: the console's aw_aim actor [NAME] and aw_aim follow [NAME] / off (PARADE-CAMERA-FACES-FIGHTER-69), the
 * engine's half of aw_aimat_rules.c (aw_aimat.h).
 *   aw_aim actor [NAME]   the view turned once to that actor's aim point (NAME: its shown name or record id, any case;
 *                         none: the nearest live actor), as aw_aim YAW PITCH turns it: a person at three quarters of
 *                         its drawn height, a creature at the middle of its drawn body (aw_aimpoint.h);
 *   aw_aim follow [NAME]  the same, then kept on it every frame until aw_aim follow off, or until the actor is gone
 *                         or dead (the follow stops and says so);
 *   aw_aim follow off     stops it.
 * An actor is any live aw_npc edict the game draws (people and creatures, the combat playground's fighters, residents,
 * indoors and outdoors). Only the view's angles change, as the mouse changes them (the input hook in aw_debug.c, before
 * the move is sent): the player keeps walking, colliding and being the target; no actor's behaviour is touched. While
 * a follow is off the frame costs the hook's one test of aw_aimat_follow.on. */
#include "quakedef.h"
#include "aw_actors.h"
#include "aw_reset.h"
#include "aw_aimat.h"
#include "aw_actorhealth.h"   /* ACTOR-HEALTH-STATES-74: an actor's health and death, one reading */
#include "aw_actor_clip.h"   /* a creature's own box and contact height (CREATURE-RACER-BODY-ABOVE-POSITION-69) */
#include "aw_aimpoint.h"     /* the one aim point of the automated aims (AIM-LEVEL-WALK-CENTRE-MASS-74) */
/* aw_actor_clip.c: the scale an actor is drawn at and its creature record's own share (CREATURE-SCALE-NOT-HELD-66;
 * declared where they are called, not in aw_actor_clip.h, which the CHIM world stages key) */
float AW_ActorDrawnScale(const edict_t *e);
float AW_ActorRecordScale(const edict_t *e);

aw_aimat_follow_t aw_aimat_follow;
/* TOOLKIT-LIVE-TEST-VIEW-73: dbg watchpace (aw_watchpace.c) while it is on, NULL off (the default): a command that set
 * the view at once (aw_aim actor here, aw_aim YAW PITCH in aw_debug.c) hands it the view before it, and the view turns
 * from there at a player's rate. aw_aim follow's frames run in the move hook, which the watch pace paces itself. */
void (*aw_watchpace_turned)(const float *from);

static edict_t *aimat_player(void){
    if(!sv.active || svs.maxclients!=1 || !svs.clients || cls.state!=ca_connected)return NULL;
    return svs.clients[0].edict;
}
static const char *aimat_record_id(edict_t *e){
    eval_t *v=GetEdictFieldValue(e,"aw_source_id");
    return v && v->string?pr_strings+v->string:"";
}
/* E as the rules see it: 1 when it is an actor the game draws (an aw_npc edict with a model) */
static int aimat_actor(edict_t *e,edict_t *p,aw_aimat_actor_t *out){
    if(e->free || !e->v.classname || strcmp(pr_strings+e->v.classname,"aw_npc") || e->v.modelindex<=0)return 0;
    VectorCopy(e->v.origin,out->origin);
    out->name=e->v.netname?pr_strings+e->v.netname:"";
    out->id=aimat_record_id(e);
    out->player=e==p;
    out->dead=AW_ActorIsDead(e);
    return 1;
}
static int aimat_each(void *ctx,int i,aw_aimat_actor_t *out){
    if(i<1 || i>=sv.num_edicts)return 0;
    return aimat_actor(EDICT_NUM(i),(edict_t *)ctx,out);
}
static void aimat_eye(edict_t *p,float eye[3]){
    eye[0]=p->v.origin[0]+p->v.view_ofs[0];eye[1]=p->v.origin[1]+p->v.view_ofs[1];eye[2]=p->v.origin[2]+p->v.view_ofs[2];
}
/* the view from the player's eye to E's aim point, the one rule of the automated aims (aw_aimpoint.c AW_AimPointOf,
 * AIM-LEVEL-WALK-CENTRE-MASS-74): a person at three quarters of its drawn height above its feet (its race's height,
 * its own scale), a creature at the middle of its drawn body, else of its own box (aw_actor_clip.c, CREATURE-RACER-
 * BODY-ABOVE-POSITION-69: the cliff racer's body high above its point), else of its box. AIMED (when given): the point
 * and its words. */
static float aimat_view(edict_t *p,edict_t *e,aw_aimpoint_t *aimed,float *yaw,float *pitch){
    float eye[3];aw_aimpoint_t own;
    if(!aimed)aimed=&own;
    AW_AimPointOf(e,aimed);
    aimat_eye(p,eye);
    return AW_AimAtView(eye,aimed->point,yaw,pitch);
}
int AW_AimAtCommand(void){
    char want[96],*word;const char *verb;int follow,i,used,n,slot;edict_t *p,*e;aw_aimat_actor_t a;float eye[3],d,yaw,pitch;
    aw_aimpoint_t aimed;
    if(Cmd_Argc()<2)return 0;
    word=Cmd_Argv(1);
    if(!Q_strcasecmp(word,"actor"))follow=0;
    else if(!Q_strcasecmp(word,"follow"))follow=1;
    else return 0;
    verb=follow?"follow":"actor";
    if(follow && Cmd_Argc()==3 && !Q_strcasecmp(Cmd_Argv(2),"off")){
        if(aw_aimat_follow.on)Con_Printf("aw_aim follow: off (it was on %s).\n",aw_aimat_follow.name[0]?aw_aimat_follow.name:aw_aimat_follow.id);
        else Con_Printf("aw_aim follow: off (it was not on).\n");
        AW_AimAtFollowStop(&aw_aimat_follow);return 1;
    }
    if(!(p=aimat_player())){Con_Printf("aw_aim %s: start the local scene first.\n",verb);return 1;}
    /* NAME: the words after actor / follow, one name (a quoted one or several words) */
    want[0]=0;used=0;
    for(i=2;i<Cmd_Argc();i++){
        n=(int)strlen(Cmd_Argv(i));
        if(used+n+2>(int)sizeof(want)){Con_Printf("aw_aim %s: the name is too long.\n",verb);return 1;}
        if(used)want[used++]=' ';
        memcpy(want+used,Cmd_Argv(i),(size_t)n);used+=n;want[used]=0;
    }
    aimat_eye(p,eye);
    slot=AW_AimAtPick(aimat_each,p,sv.num_edicts,eye,want,NULL);
    if(slot<0){
        if(want[0])Con_Printf("aw_aim %s: no live actor named %s here.\n",verb,want);
        else Con_Printf("aw_aim %s: no live actor here.\n",verb);
        return 1;
    }
    e=EDICT_NUM(slot);memset(&a,0,sizeof(a));aimat_actor(e,p,&a);
    yaw=cl.viewangles[1];d=aimat_view(p,e,&aimed,&yaw,&pitch);
    /* as aw_aim YAW PITCH turns it */
    {float before[3];VectorCopy(cl.viewangles,before);
     V_StopPitchDrift();cl.viewangles[0]=pitch;cl.viewangles[1]=yaw;cl.viewangles[2]=0;
     p->v.angles[0]=pitch;p->v.angles[1]=yaw;p->v.angles[2]=0;p->v.fixangle=1;
     if(aw_watchpace_turned)aw_watchpace_turned(before);}   /* dbg watchpace: it turns there at a player's rate */
    if(follow)AW_AimAtFollowStart(&aw_aimat_follow,slot,a.name,a.id);
    Con_Printf("aw_aim %s: %s (%s) at %d units, yaw %.1f pitch %.1f%s\n",verb,a.name[0]?a.name:"no name",
               a.id[0]?a.id:"no record id",(int)(d+.5f),(double)yaw,(double)pitch,
               follow?"; the view follows it until aw_aim follow off":"");
    {   /* AIM-LEVEL-WALK-CENTRE-MASS-74: what it is aimed at, in plain words; CREATURE-RACER-BODY-ABOVE-POSITION-69: its
         * box and its melee contact height, by number */
        char words[160];float lo[3],hi[3];int own=AW_CreatureOwnBox(e,lo,hi);
        AW_AimPointWords(&aimed,words,sizeof(words));
        Con_Printf("aw_aim %s: aimed at %.1f %.1f %.1f: %s\n",verb,(double)aimed.point[0],(double)aimed.point[1],
                   (double)aimed.point[2],words);
        if(!own){VectorCopy(e->v.mins,lo);VectorCopy(e->v.maxs,hi);}
        /* CREATURE-SCALE-NOT-HELD-66: and the scale it is drawn at, its record's own share apart */
        Con_Printf("aw_aim %s: its box %s z %.1f..%.1f, contact height %.1f, drawn at scale %.2f (its record's %.2f)\n",
                   verb,own?"own":"given",(double)lo[2],(double)hi[2],(double)AW_CreatureContactHeight(e),
                   (double)AW_ActorDrawnScale(e),(double)AW_ActorRecordScale(e));
    }
    return 1;
}
void AW_AimAtFrame(void){
    edict_t *p,*e=NULL;aw_aimat_actor_t a;int present=0,state;float yaw,pitch;const char *who;
    memset(&a,0,sizeof(a));
    p=!sv.active || !svs.clients?NULL:svs.clients[0].edict;
    if(p && aw_aimat_follow.slot>0 && aw_aimat_follow.slot<sv.num_edicts){
        e=EDICT_NUM(aw_aimat_follow.slot);present=aimat_actor(e,p,&a);
    }
    state=AW_AimAtFollowCheck(&aw_aimat_follow,present,&a);
    who=aw_aimat_follow.name[0]?aw_aimat_follow.name:aw_aimat_follow.id;
    if(state==AW_AIMAT_GONE){Con_Printf("aw_aim follow: %s is gone; the follow is off.\n",who);return;}
    if(state==AW_AIMAT_DEAD){Con_Printf("aw_aim follow: %s is dead; the follow is off.\n",who);return;}
    if(state!=AW_AIMAT_KEEP)return;
    yaw=cl.viewangles[1];aimat_view(p,e,NULL,&yaw,&pitch);
    V_StopPitchDrift();cl.viewangles[0]=pitch;cl.viewangles[1]=yaw;cl.viewangles[2]=0;
}
/* New Game and dbg restartgame: no follow (aw_reset.h) */
static void aimat_reset(int new_game){(void)new_game;memset(&aw_aimat_follow,0,sizeof(aw_aimat_follow));}
static unsigned long aimat_digest(void){return AW_ResetHash(AW_RESET_SEED,&aw_aimat_follow,sizeof(aw_aimat_follow));}
void AW_AimAtInit(void){AW_ResetRegister("view follow",aimat_reset,aimat_digest);}
