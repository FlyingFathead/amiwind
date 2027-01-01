/* SPDX-License-Identifier: GPL-2.0-or-later
 * Local development console commands. No gameplay state/save format implied.
 */
#include "quakedef.h"
#include "aw_actors.h"
#include "aw_listbox.h"
#include "aw_placed.h"
#include "aw_links.h"
#include "aw_bounds.h"
#include "aw_actor_clip.h"
#include "aw_save.h"
#include "aw_region.h"
#include "aw_world.h"
#include "aw_log.h"
#include "aw_spike.h"
#include "aw_hinged_door.h"
#include "aw_talk.h"
#include "aw_mappath.h"
#include "aw_tryalloc.h"
#include "aw_skel.h"         /* the talk pack's renderer hooks take a skeletal block (NPC-TALK-MOUTH-STILL-69) */
#include "aw_skel16.h"       /* and the 16-bit posed frame (ACTOR-POSED-VERTS-16BIT-72) */
#include "aw_rigidhead.h"    /* and the rigid head's moves (NPC-FACE-POINTS-WOBBLE-IN-IDLE-72) */
#ifdef AMIGA
#include <proto/dos.h>
#endif
#include "chim/chim.h"
#include "chim/chim_local.h"   /* the window's slots and the frame's grid, read for the town seam (seam_slot_ground) */
#include "aw_miniwind.h"
#include "aw_quickchar.h"
#include "aw_testbox.h"
#include "aw_shotlog.h"
#include "aw_view.h"
#include "aw_inspect.h"
#include "aw_inventory.h"
#include "aw_story.h"
#include "aw_statswin.h"
#include "aw_fxrow.h"
#include "aw_spelllist.h"
#include "aw_textdef.h"
#include "aw_alchemy.h"
#include "aw_cycleitems.h"   /* dbg cycleitems, the item tester (DBG-CYCLEITEMS-67) */
#include "aw_gym.h"          /* dbg gym, the stats gym (STATS-GYM-73); after the alchemy's init (the item picture hook) */
#include "aw_glut.h"
#include "aw_dial.h"
#include "aw_winkeys.h"        /* dbg inventory use / equip, dbg magic select (DBG-WINDOW-KEYS-75) */
#include "aw_ambient.h"
#include "aw_move.h"
#include "aw_magic.h"
#include "aw_actorfx.h"       /* the skeletal actors' effect parts (HEART-OF-LORKHAN-LOOK-62) */
#include "aw_levelup.h"
#include "aw_reset.h"
#include "aw_aimat.h"         /* aw_aim actor / follow: the view to an actor (PARADE-CAMERA-FACES-FIGHTER-69) */
#include "aw_look.h"          /* aw_aim's and aw_view's pitch: the player's look range (PLAYER-LOOK-RANGE-ORIGINAL-76) */
#include "aw_corpse_rest.h"   /* a dead body rests on the ground where it lies (CORPSE-SINKS-INTO-GROUND-70) */
#include "aw_vanish.h"
#include "aw_facetrack.h"   /* dbg facetrack (DBG-FACETRACK-73) */        /* dbg vanish, through aw_godmode vanish (DBG-VANISH-72) */
#include "aw_events.h"        /* dbg events, the game's changes as console lines (DBG-GAME-EVENT-LINES-73) */
#include "aw_goldlog.h"       /* dbg gold, dbg transactionlog (DBG-GOLD-TRANSACTION-LOG-75) */
#include "aw_dbgmark.h"       /* dbg mark / dbg recall, the numbered debug marks (DBG-MARK-RECALL-73) */
#include "aw_fight.h"         /* dbg npcattack / npcloot / fightallhostiles / autoheal (DBG-FIGHTALLHOSTILES-73) */
#include "aw_debuguse.h"
void AW_CamInit(void);
extern trace_t SV_ClipMoveToEntity(edict_t *,vec3_t,vec3_t,vec3_t,vec3_t);
static edict_t *player(void) {
    if(!sv.active || svs.maxclients!=1 || cls.state!=ca_connected) {
        Con_Printf("AmiWind: start the local scene first.\n");return NULL;
    }
    return svs.clients[0].edict;
}
static void position(void) {
    edict_t *p=player();vec3_t global;if(!p)return;
    Con_Printf("position %ld %ld %ld / movement %ld\n",(long)p->v.origin[0],
        (long)p->v.origin[1],(long)p->v.origin[2],(long)p->v.movetype);
    if(AW_WorldToSource(sv.name,p->v.origin,global))
        Con_Printf("global %ld %ld %ld / scene %s / cell %ld,%ld\n",(long)global[0],
            (long)global[1],(long)global[2],sv.name,(long)floor(global[0]/8192),(long)floor(global[1]/8192));
    else Con_Printf("scene %s / no exterior coordinate transform\n",sv.name);
}
/* SESSION-AW-VIEW-IN-SOLID-54: a capture camera inside a booth wall drew blank frames that were first read as a room
 * fault. aw_view warns (it still places the camera: a capture may want it) when the eye point is in solid, or, in an
 * interior, open to nothing within 8192 units in one of the six axis directions (outside the room). */
static void view_check(edict_t *p) {
    static float dir[6][3]={{1,0,0},{-1,0,0},{0,1,0},{0,-1,0},{0,0,1},{0,0,-1}};
    static const char *toward[6]={"+x","-x","+y","-y","up","down"};
    vec3_t eye,end;trace_t tr;int i;
    VectorAdd(p->v.origin,p->v.view_ofs,eye);
    VectorCopy(eye,end);end[2]-=0.125f;
    tr=SV_Move(eye,vec3_origin,vec3_origin,end,MOVE_NOMONSTERS,p);
    if(tr.startsolid || tr.allsolid) {
        Con_Printf("aw_view WARNING: the camera at %ld %ld %ld is inside solid (a wall or outside the map): its frames show no room\n",
            (long)eye[0],(long)eye[1],(long)eye[2]);return;
    }
    if(!AW_Interior())return;
    for(i=0;i<6;i++) {
        VectorMA(eye,8192,dir[i],end);
        tr=SV_Move(eye,vec3_origin,vec3_origin,end,MOVE_NOMONSTERS,p);
        if(tr.fraction>=1) {
            Con_Printf("aw_view WARNING: the camera at %ld %ld %ld is outside the room: nothing toward %s within 8192 units\n",
                (long)eye[0],(long)eye[1],(long)eye[2],toward[i]);return;
        }
    }
}
/* Reproducible local camera placement for visual regression captures. */
static void walkto_command(void);
static void view(void) {
    edict_t *p=player();int i;float v[5];
    if(Cmd_Argc()>=2 && !Q_strcasecmp(Cmd_Argv(1),"walk")){walkto_command();return;}
    if(!p)return;
    if(p->v.movetype!=MOVETYPE_NOCLIP || Cmd_Argc()!=6) {
        Con_Printf("Enable noclip, then aw_view x y z yaw pitch\n");return;
    }
    for(i=0;i<5;i++){v[i]=Q_atof(Cmd_Argv(i+1));if(v[i]<-32768 || v[i]>32768)return;}
    if(!AW_LOOK_WITHIN(v[4]))return;   /* the player's look range (aw_look.h, PLAYER-LOOK-RANGE-ORIGINAL-76; 80 before) */
    for(i=0;i<3;i++)p->v.origin[i]=v[i];
    AW_DebugUse(AW_DEBUG_USE_TELEPORT);   /* SAVE-ANCESTRY-75: the debug-use mark */
    VectorCopy(vec3_origin,p->v.velocity);p->v.angles[0]=v[4];p->v.angles[1]=v[3];p->v.angles[2]=0;
    p->v.fixangle=1;SV_LinkEdict(p,false);view_check(p);
}
static void tcl(void) { if(player())Cbuf_AddText("noclip\n"); }
/* SAVE-ANCESTRY-75: the debug-use mark */
static void unstuck(void) { if(AW_Unstuck(player()))AW_DebugUse(AW_DEBUG_USE_TELEPORT); }
/* Camera-only diagnostic: preserve ordinary walking and collision. aw_aim actor [NAME] / follow [NAME] / follow off turn
 * the view to an actor once or keep it there (aw_aimat.c, PARADE-CAMERA-FACES-FIGHTER-69). */
extern void (*aw_watchpace_turned)(const float *from);   /* aw_aimat.c: dbg watchpace on, else NULL */
static void aim(void) {
    edict_t *p=player();float yaw,pitch,before[3];if(!p)return;
    if(AW_AimAtCommand())return;
    if(Cmd_Argc()!=3){Con_Printf("Usage: aw_aim yaw pitch | actor [NAME] | follow [NAME] | follow off (yaw 0..359; "
                                 "pitch -%d up to %d down, the player's own view range)\n",AW_LOOK_UP,AW_LOOK_DOWN);return;}
    yaw=Q_atof(Cmd_Argv(1));pitch=Q_atof(Cmd_Argv(2));
    /* OPENING-HATCH-OUT-OF-REACH-DEV1-76: the player's own range (aw_look.h: cl_input.c, in_amiga.c; 89 up and down
     * since PLAYER-LOOK-RANGE-ORIGINAL-76), said, never a silent no */
    if(!(yaw>=0 && yaw<360 && AW_LOOK_WITHIN(pitch))){
        Con_Printf("aw_aim: not turned: yaw 0..359 and pitch -%d (up) to %d (down), the player's own view range\n",
                   AW_LOOK_UP,AW_LOOK_DOWN);
        return;
    }
    VectorCopy(cl.viewangles,before);
    V_StopPitchDrift();cl.viewangles[0]=pitch;cl.viewangles[1]=yaw;
    p->v.angles[0]=pitch;p->v.angles[1]=yaw;p->v.angles[2]=0;p->v.fixangle=1;
    if(aw_watchpace_turned)aw_watchpace_turned(before);   /* dbg watchpace: it turns there at a player's rate */
}
static void help(void) {Cbuf_InsertText("debug help\n");}
static void recover(void) {
    edict_t *p=player(),*start=NULL;int i;
    if(!p)return;
    for(i=1;i<sv.num_edicts;i++) {
        start=EDICT_NUM(i);
        if(!strcmp(pr_strings+start->v.classname,"info_player_start"))break;
    }
    if(i==sv.num_edicts){Con_Printf("No spawn point in this scene.\n");return;}
    if(!AW_RecoverPlace(p,start->v.origin))return;
    AW_DebugUse(AW_DEBUG_USE_TELEPORT);   /* SAVE-ANCESTRY-75: the debug-use mark */
    p->v.movetype=MOVETYPE_WALK;noclip_anglehack=false;
    VectorCopy(start->v.angles,p->v.angles);p->v.fixangle=1;
    SV_LinkEdict(p,false);Con_Printf("Returned to scene spawn.\n");
}
/* Numbered recall entry point; 0 is the validated current Seyda Neen spawn.
 * Future points need scene identity and safe standing placement, not raw warps. */
static void reset_location(void) {
    if(Cmd_Argc()!=2 || strcmp(Cmd_Argv(1),"0")) {
        Con_Printf("Usage: amiwind_debug_reset_location 0 (Seyda Neen town)\n");return;
    }
    if(AW_Interior()){Cbuf_InsertText("aw_scene town\n");return;}
    recover();
}
/* Native floor scan uses the same swept hull as movement, with no teleport. */
static void probe(void) {
    FILE *f;edict_t *p=player();int x,y,n=0,missing=0;trace_t a,b;vec3_t top,bottom;
    if(!p)return;
    f=fopen("collision-probe.csv","w");if(!f){Con_Printf("Cannot write collision-probe.csv\n");return;}
    fprintf(f,"x,y,world_z100,scene_z100,world_startsolid,scene_startsolid,scene_allsolid,scene_fraction10000\n");
    for(y=-640;y<=640;y+=64)for(x=-640;x<=640;x+=64) {
        top[0]=bottom[0]=x;top[1]=bottom[1]=y;top[2]=400;bottom[2]=-505;
        a=SV_ClipMoveToEntity(sv.edicts,top,p->v.mins,p->v.maxs,bottom);
        b=SV_Move(top,p->v.mins,p->v.maxs,bottom,MOVE_NORMAL,p);
        if(a.fraction==1)missing++;
        fprintf(f,"%d,%d,%ld,%ld,%d,%d,%d,%ld\n",x,y,(long)(a.endpos[2]*100),
            (long)(b.endpos[2]*100),a.startsolid,b.startsolid,b.allsolid,(long)(b.fraction*10000));n++;
    }
    fclose(f);Con_Printf("Floor probe: %ld traces, %ld missing world hits.\n",(long)n,(long)missing);
}
static long field(edict_t *p,char *name) {
    eval_t *v=GetEdictFieldValue(p,name);return v?(long)v->_float:0;
}
static void eyeheight(void) {
    edict_t *p=player();float v;if(!p)return;
    if(Cmd_Argc()==2){v=Q_atof(Cmd_Argv(1));if(v>=4 && v<=24)p->v.view_ofs[2]=v;
        else {Con_Printf("Eye offset must be 4..24, above hull origin.\n");return;}}
    else if(Cmd_Argc()!=1){Con_Printf("Usage: dbg eyeheight [offset]\n");return;}
    Con_Printf("Eye offset %.3f / above feet %.3f; collision unchanged.\n",(double)p->v.view_ofs[2],(double)(p->v.view_ofs[2]-p->v.mins[2]));
}
/* Compare live standing and point sweeps. In a flat calibration room the
 * difference between their limits measures the effective physical box. */
static void dimensions(void) {
    edict_t *p=player();hull_t *h;vec3_t end;trace_t body,point;int axis,sign;
    if(!p || !sv.worldmodel)return;
    h=&sv.worldmodel->hulls[1];
    Con_Printf("Player dimensions %.3f %.3f %.3f; BSP hull %.3f %.3f %.3f\n",
        (double)(p->v.maxs[0]-p->v.mins[0]),(double)(p->v.maxs[1]-p->v.mins[1]),(double)(p->v.maxs[2]-p->v.mins[2]),
        (double)(h->clip_maxs[0]-h->clip_mins[0]),(double)(h->clip_maxs[1]-h->clip_mins[1]),(double)(h->clip_maxs[2]-h->clip_mins[2]));
    for(axis=0;axis<3;axis++)for(sign=-1;sign<=1;sign+=2){
        VectorCopy(p->v.origin,end);end[axis]+=sign*128;
        body=SV_Move(p->v.origin,p->v.mins,p->v.maxs,end,MOVE_NOMONSTERS,p);
        point=SV_Move(p->v.origin,vec3_origin,vec3_origin,end,MOVE_NOMONSTERS,p);
        Con_Printf("Dimension axis %ld sign %ld body %.5f point %.5f solid %ld/%ld\n",
            (long)axis,(long)sign,(double)body.endpos[axis],(double)point.endpos[axis],
            (long)body.startsolid,(long)point.startsolid);
    }
}
static void hands(void) {
    edict_t *p=player();if(!p)return;
    Con_Printf("hands state %ld goal %ld frame %ld torch %ld / time %ld\n",field(p,"aw_hand_state"),field(p,"aw_hand_goal"),(long)p->v.weaponframe,field(p,"aw_torch"),(long)(sv.time*1000));
    Con_Printf("attack button %ld latched %ld; health %ld water %ld movetype %ld; sent move %ld %ld %ld\n",
        (long)p->v.button0,field(p,"aw_attack_latched"),(long)p->v.health,
        (long)p->v.waterlevel,(long)p->v.movetype,
        (long)cl.cmd.forwardmove,(long)cl.cmd.sidemove,(long)cl.cmd.upmove);
    AW_IntroInputReport();
    {   /* HANDS-STATE-LOST-THROUGH-DOORS-67: the stance the hands keep through doors, read back in play */
        extern int aw_magic_readied;
        Con_Printf("hands stance: %s\n",aw_magic_readied?"magic ready":field(p,"aw_hand_goal")?"weapon or fists ready":"lowered");
    }
}
static void npcs(void) {
    int i;edict_t *p;if(!player())return;
    /* dbg npcs talk [ID]: Talk with the nearest NPC (or that record), the dialogue window (aw_dialwin.c) */
    if(Cmd_Argc()>1 && !Q_strcasecmp(Cmd_Argv(1),"talk")){AW_DialWindowTalk(Cmd_Argc()>2?Cmd_Argv(2):NULL);return;}
    /* dbg npcs talkcache on|off: the conversation's read cache, off to measure the open as it was */
    if(Cmd_Argc()>2 && !Q_strcasecmp(Cmd_Argv(1),"talkcache")){AW_DialWindowReadCache(Q_strcasecmp(Cmd_Argv(2),"off")!=0);return;}
    for(i=1;i<sv.num_edicts;i++) {
        p=EDICT_NUM(i);
        if(!p->free && !strcmp(pr_strings+p->v.classname,"aw_npc"))
            Con_Printf("NPC %s: %ld %ld %ld yaw %ld auto %ld E %ld armed %ld\n",pr_strings+p->v.netname,
                (long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2],(long)p->v.angles[1],
                field(p,"aw_hello_count"),field(p,"aw_manual_count"),(long)!field(p,"aw_hello_done"));
    }
}
/* Read-only release audit of live feet against current collision. Run after
 * settling, region re-entry and quickload. Exceptions are explicit metadata. */
static void npc_floors(void) {
    FILE *f;int i,index,bad=0,total=0,exempt;edict_t *e;eval_t *id;model_t *m;
    vec3_t start,end;trace_t tr;float feet,gap;const char *status;
    if(!player())return;
    f=fopen("npc-ground.tsv","a");if(!f){Con_Printf("Cannot write npc-ground.tsv\n");return;}
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);if(e->free || strcmp(pr_strings+e->v.classname,"aw_npc"))continue;
        total++;index=(int)e->v.modelindex;m=index>0 && index<MAX_MODELS?sv.models[index]:NULL;
        feet=e->v.origin[2]+(m?m->mins[2]:0);
        VectorCopy(e->v.origin,start);VectorCopy(start,end);start[2]+=8;end[2]-=64;
        tr=SV_Move(start,vec3_origin,vec3_origin,end,MOVE_NOMONSTERS,e);
        gap=feet-tr.endpos[2];exempt=field(e,"aw_ground_mode")!=0;
        status=exempt?"exempt":!AW_RegionGroundCoverage(e->v.origin)?"deferred-owner-core":tr.startsolid || tr.allsolid?"blocked":tr.fraction>=1?"unsupported":
            tr.plane.normal[2]<AW_WALKABLE_Z?"steep":gap<-.5f?"embedded":gap>1.0f?"floating":"grounded";
        if(!exempt && strcmp(status,"grounded") && strcmp(status,"deferred-owner-core"))bad++;
        id=GetEdictFieldValue(e,"aw_source_id");
        fprintf(f,"%s\t%ld\t%s\t%s\t%s\t%.5f\t%.5f\t%.5f\t%.5f\t%.5f\n",sv.name,
            field(e,"aw_ref"),id && id->string?pr_strings+id->string:"?",pr_strings+e->v.netname,status,
            (double)e->v.origin[0],(double)e->v.origin[1],(double)feet,(double)tr.endpos[2],(double)gap);
    }
    fclose(f);Con_Printf("NPC ground audit: %ld residents, %ld need review; npc-ground.tsv\n",(long)total,(long)bad);
}
/* On demand only: trace the actual standing hull, including scene broadphase. */
static void blockers(void) {
    static const float directions[8][2]={{1,0},{.7071,.7071},{0,1},{-.7071,.7071},
        {-1,0},{-.7071,-.7071},{0,-1},{.7071,-.7071}};
    edict_t *p=player();trace_t tr;vec3_t end;int i;if(!p)return;
    position();
    for(i=0;i<8;i++) {
        VectorCopy(p->v.origin,end);end[0]+=directions[i][0]*24;end[1]+=directions[i][1]*24;
        tr=SV_Move(p->v.origin,p->v.mins,p->v.maxs,end,MOVE_NORMAL,p);
        Con_Printf("dir %ld frac %ld solid %ld/%ld hit %s normal %ld %ld %ld\n",
            (long)i,(long)(tr.fraction*1000),(long)tr.startsolid,(long)tr.allsolid,
            tr.ent?pr_strings+tr.ent->v.model:"none",(long)(tr.plane.normal[0]*100),
            (long)(tr.plane.normal[1]*100),(long)(tr.plane.normal[2]*100));
    }
}
/* Diagnostic logs (aw_log.c, BOOT-VOLUME-NOT-VALIDATED-33): held in memory and
 * written at exit or with dbg savelogs; aw_logs_live 1 writes them as they
 * happen (benchmarks, diagnostics). Saved in config.cfg only once the player
 * has chosen it with dbg logs live; a --live-logs build sets it in
 * default-game.cfg. */
cvar_t aw_logs_live={"aw_logs_live","0",false};
static void log_folder(char *out,int size)
{
#ifdef AMIGA
    BPTR lock=Lock("",ACCESS_READ);
    if(lock){if(!NameFromLock(lock,out,size))out[0]=0;UnLock(lock);if(out[0])return;}
#endif
    snprintf(out,size,"the game folder");
}
static void logs_live_command(void)
{
    char *text=Cmd_Argv(1);
    if(Cmd_Argc()==1){
        Con_Printf("Diagnostic logs %s. Usage: dbg logs live on/off.\n",AW_LogLive()?"live (written as they happen)":
                   "in memory (written at Exit game or with dbg savelogs)");return;}
    if(Cmd_Argc()!=2 || (Q_strcasecmp(text,"on") && Q_strcasecmp(text,"off") && Q_strcasecmp(text,"true") &&
       Q_strcasecmp(text,"false") && strcmp(text,"1") && strcmp(text,"0"))){
        Con_Printf("Usage: dbg logs live on/off, true/false or 1/0.\n");return;}
    Cvar_SetValue(aw_logs_live.name,!Q_strcasecmp(text,"on") || !Q_strcasecmp(text,"true") || !strcmp(text,"1"));
    aw_logs_live.archive=true;
    Con_Printf("Diagnostic logs %s (saved).\n",aw_logs_live.value?"live: written as they happen":"in memory: written at Exit game or with dbg savelogs");
}
static void savelogs_command(void)
{
    char folder[256];int i,files;unsigned long dropped=0;
    for(i=0;i<AW_LOG_COUNT;i++)dropped+=AW_LogDroppedLines(i);
    files=AW_LogFlushAll();
    log_folder(folder,sizeof folder);
    if(AW_LogLive())Con_Printf("Diagnostic logs are live and already in %s.\n",folder);
    else Con_Printf("Saved %d diagnostic log files to %s (%lu older lines dropped from the memory logs).\n",files,folder,dropped);
}
/* dbg god / dbg godmode: Quake's god cheat (Host_God_f, FL_GODMODE, the HUD GOD
 * indicator) with the usual on/off, true/false or 1/0 words. Not saved. The
 * state lives only in the player's edict; this asks Quake's own "god" to flip it. */
/* GODMODE-LAVA-DEATH-62 round three: the switch kept across map changes (aw_scene.c aw_godmode_kept) starts off with
 * New Game and dbg restartgame (aw_reset.h) */
static void godmode_reset(int new_game){(void)new_game;aw_godmode_kept=0;}
static unsigned long godmode_digest(void){return AW_ResetHash(AW_RESET_SEED,&aw_godmode_kept,sizeof(aw_godmode_kept));}
static void godmode_command(void)
{
    char *text=Cmd_Argv(1);int on,now;
    if(AW_VanishCommand())return;   /* aw_godmode vanish [on/off]: dbg vanish (aw_vanish.c, DBG-VANISH-72) */
    if(Cmd_Argc()>2 || (Cmd_Argc()==2 && Q_strcasecmp(text,"on") && Q_strcasecmp(text,"off") &&
       Q_strcasecmp(text,"true") && Q_strcasecmp(text,"false") && strcmp(text,"1") && strcmp(text,"0"))){
        Con_Printf("Usage: dbg godmode [on/off, true/false or 1/0]; no argument toggles (not saved).\n");return;}
    if(!sv.active || !sv_player){Con_Printf("Godmode needs a running game.\n");return;}
    now=((int)sv_player->v.flags & FL_GODMODE)!=0;
    on=Cmd_Argc()==1?!now:(!Q_strcasecmp(text,"on") || !Q_strcasecmp(text,"true") || !strcmp(text,"1"));
    if(on!=now)Cbuf_AddText("god\n");   /* Host_God_f prints "godmode ON/OFF" */
    else Con_Printf("godmode %s\n",on?"ON":"OFF");
}
/* A recentre of the session's origin by d (CHIM's window, "chim crossing recentre 1", a test setting; design note
 * weak point 5), the server's and the client's half (aw_scene.c, before CHIM moves its own): every edict (its
 * links follow in CHIM's frame world rebuild), the client's entities (both interpolation ends and baselines),
 * static entities, dynamic lights, particles and sound channels. Engine modules keeping positions of their own
 * (paths, companions, combat) are not moved yet: the forced recentre is there to find exactly those. */
/* FIREPIT-FLAMES-62: the entity lump of cell (cx, cy)'s frame map (maps/<its map>.chim or .bsp), a NUL-terminated
 * malloc'd text the caller frees; NULL when it cannot be read. One open and one read of that lump (a crossing). */
static char *frame_map_entities(int cx,int cy){
    char name[48],path[AW_MAP_PATH_SIZE],*text;FILE *f=NULL;dheader_t h;long base,ofs,len;
    if(!AW_CellMap(cx,cy,name,sizeof(name)))return NULL;
    if(COM_FOpenFile(AW_MapPath(name,path,sizeof(path)),&f)<(int)sizeof(h) || !f){if(f)fclose(f);return NULL;}
    base=ftell(f);
    if(fread(&h,1,sizeof(h),f)!=sizeof(h) || LittleLong(h.version)!=BSPVERSION){fclose(f);return NULL;}
    ofs=LittleLong(h.lumps[LUMP_ENTITIES].fileofs);len=LittleLong(h.lumps[LUMP_ENTITIES].filelen);
    if(ofs<(long)sizeof(h) || len<=0 || len>1024*1024 || !(text=(char *)AW_TryMalloc((unsigned long)len+1))){fclose(f);return NULL;}
    if(fseek(f,base+ofs,SEEK_SET) || fread(text,1,(size_t)len,f)!=(size_t)len){free(text);fclose(f);return NULL;}
    fclose(f);text[len]=0;
    return text;
}
extern particle_t *active_particles;
static void AW_SessionShift(const float *d) {
    int i,k;edict_t *e;particle_t *pt;
    for(i=1,e=NEXT_EDICT(sv.edicts);i<sv.num_edicts;i++,e=NEXT_EDICT(e)){
        if(e->free)continue;
        for(k=0;k<2;k++){e->v.origin[k]-=d[k];e->v.oldorigin[k]-=d[k];e->baseline.origin[k]-=d[k];}
    }
    for(i=0;i<MAX_EDICTS;i++)for(k=0;k<2;k++){
        cl_entities[i].origin[k]-=d[k];cl_entities[i].msg_origins[0][k]-=d[k];cl_entities[i].msg_origins[1][k]-=d[k];
        cl_entities[i].baseline.origin[k]-=d[k];
    }
    for(i=0;i<cl.num_statics;i++)for(k=0;k<2;k++)cl_static_entities[i].origin[k]-=d[k];
    for(i=0;i<MAX_DLIGHTS;i++)for(k=0;k<2;k++)cl_dlights[i].origin[k]-=d[k];
    for(pt=active_particles;pt;pt=pt->next)for(k=0;k<2;k++)pt->org[k]-=d[k];
    for(i=0;i<total_channels;i++)for(k=0;k<2;k++)channels[i].origin[k]-=d[k];
    for(k=0;k<2;k++)listener_origin[k]-=d[k];
}
/* aw_view walk: a test aid for scripted runs (the opening from the ship to the office, INTRO-DOCK-GUARD-BLOCKS-DOOR-62),
 * kept under aw_view so the resident command registry does not grow. "aw_view walk X Y" walks the player to the
 * map-local point as held forward keys would; "aw_view walk role N" keeps walking after intro actor N (1 Jiub .. 8
 * the hall guard) to 40 units of him; "aw_view walk off" stops. It is ordinary input: every lock after it (the
 * opening, menus, the scripts' control switches) still holds the player. */
static int walk_mode,walk_role;static vec3_t walk_goal;
extern void (*aw_interact_frame)(usercmd_t *cmd);   /* aw_interact.c: a dbg goto or interact running, else NULL */
static void walkto_command(void){
    if(Cmd_Argc()>=3 && !Q_strcasecmp(Cmd_Argv(2),"off")){walk_mode=0;Con_Printf("Walk to: off.\n");return;}
    if(Cmd_Argc()>=4 && !Q_strcasecmp(Cmd_Argv(2),"role")){walk_role=Q_atoi(Cmd_Argv(3));
        if(walk_role<1 || walk_role>8){walk_mode=0;Con_Printf("Walk to: role 1..8.\n");return;}
        walk_mode=2;Con_Printf("Walk to: following role %d.\n",walk_role);return;}
    if(Cmd_Argc()<4){Con_Printf("aw_view walk X Y | role N | off\n");return;}
    walk_goal[0]=Q_atof(Cmd_Argv(2));walk_goal[1]=Q_atof(Cmd_Argv(3));walk_goal[2]=0;walk_mode=1;
    Con_Printf("Walk to: %ld %ld.\n",(long)walk_goal[0],(long)walk_goal[1]);
}
static void walkto_move(usercmd_t *cmd){
    vec3_t d;float range,stop=12;edict_t *p,*actor;
    if(aw_aimat_follow.on)AW_AimAtFrame();   /* aw_aim follow: the view kept on its actor; off, this one test a frame */
    if(aw_interact_frame)aw_interact_frame(cmd);   /* dbg goto / interact (aw_interact.c): NULL while none runs */
    if(!walk_mode || !sv.active || !svs.clients || !(p=svs.clients[0].edict))return;
    if(walk_mode==2){if(!(actor=AW_IntroRole(walk_role)) || !actor->v.modelindex)return;VectorCopy(actor->v.origin,walk_goal);stop=40;}
    VectorSubtract(walk_goal,p->v.origin,d);d[2]=0;range=(float)sqrt(d[0]*d[0]+d[1]*d[1]);
    if(range<stop){if(walk_mode==1){walk_mode=0;Con_Printf("Walk to: reached.\n");}return;}
    cl.viewangles[1]=Q_atan2(d[1],d[0])*180/M_PI;cl.viewangles[0]=0;
    cmd->forwardmove=200;cmd->sidemove=0;
}
/* dbg speech (NPC-TALK-MOUTH-STILL-69): the voice tracks playing now (aw_speech.c), each with its speaker, its sound,
 * where its mouth timing comes from, the level now and the speaker's pose frame; the session evidence beside a still */
extern cvar_t aw_speech_envelope;
static void speech_status(void) {
    extern int AW_SpeechTrack(int,int *,int *,const char **,int *,int *,int *,int *);
    extern void AW_SpeechCounts(unsigned long *,unsigned long *,unsigned long *,double *,double *);
    static const char *const sources[]={"none (mouth shut)","baked .lip","from its samples"};
    int k,live=0,entity,channel,source,count,index,level;const char *sound,*name;unsigned long baked,computed,bins;
    double ms_last,ms_max;const entity_t *e;
    AW_SpeechCounts(&baked,&computed,&bins,&ms_last,&ms_max);
    Con_Printf("Speech: aw_speech_envelope %d; envelopes so far %lu baked, %lu from samples (%lu bins; the last took "
               "%.1f ms, the longest %.1f ms)\n",(int)aw_speech_envelope.value,baked,computed,bins,ms_last,ms_max);
    for(k=0;k<4;k++){
        if(!AW_SpeechTrack(k,&entity,&channel,&sound,&source,&count,&index,&level))continue;
        live++;name="";e=entity>0 && entity<MAX_EDICTS?&cl_entities[entity]:NULL;
        if(sv.active && entity>0 && entity<sv.num_edicts){edict_t *d=EDICT_NUM(entity);if(!d->free && d->v.netname)name=pr_strings+d->v.netname;}
        Con_Printf("Speech track %d: %s (entity %d) channel %d %s; envelope %s, %d bins, now bin %d level %d; pose frame %d of %s\n",
                   k,name,entity,channel,sound,sources[source>=0 && source<=2?source:0],count,index,level,
                   e?e->frame:-1,e && e->model?e->model->name:"-");
    }
    if(!live)Con_Printf("Speech: no voice line plays\n");
    {extern void AW_TalkStatus(void);AW_TalkStatus();}
}
/* aw_talkpack.c's question (NPC-TALK-MOUTH-STILL-69): the record id of a client entity whose model is a skeletal
 * actor's, NULL otherwise (in single player its number is its server edict's) */
static const char *talk_record(int entity) {
    const entity_t *e;aliashdr_t *h;edict_t *d;eval_t *id;
    if(entity<=0 || entity>=MAX_EDICTS || !sv.active || entity>=sv.num_edicts)return NULL;
    e=&cl_entities[entity];
    if(!e->model || e->model->type!=mod_alias || !(h=(aliashdr_t *)Mod_Extradata(e->model)) || !h->aw_skel)return NULL;
    d=EDICT_NUM(entity);
    if(d->free || !(id=GetEdictFieldValue(d,"aw_source_id")) || !id->string)return NULL;
    return pr_strings+id->string;
}
/* THE TOWN SEAM (OUTDOOR-CREATURES-MISSING-66; aw_actors.c BandJoin, TownBand, SeamHeld): the ground the CHIM window's
 * slots and a town's frame show, read from their chunk grids as chim_chunks.c reads them (Layout, ChimChunks_Frozen).
 * Here and not in chim_chunks.c: that file is an input of the CHIM world's build stages, and reading its state changes
 * nothing in the world. A slot's ground is its cell and the band around it (tools/chim/regions.py TERRAIN_MARGIN), a
 * town frame's its core and its terrain margin (config/<town>.json); a grid cell without a chunk is no ground. */
static int seam_slot_has(const chim_slot_t *w,const float *origin){
    float g=(float)w->frame.grain;int lx,ly;
    if(g<=0 || !w->grid)return 0;
    lx=(int)floor((origin[0]-w->offset[0]-w->frame.low[0])/g);
    ly=(int)floor((origin[1]-w->offset[1]-w->frame.low[1])/g);
    return lx>=0 && ly>=0 && lx<w->frame.nx && ly<w->frame.ny && w->grid[ly*w->frame.nx+lx]>=0;
}
/* the window's slot of frame CX CY (joined, not leaving) has its own ground at ORIGIN (session coordinates) */
static int seam_slot_ground(int cx,int cy,const float *origin){
    int s;
    if(!chim_frame.window)return 0;
    for(s=0;s<CHIM_WINDOW_SLOTS;s++){
        const chim_slot_t *w=&chim_frame.slot[s];
        if(w->used && !w->leaving && w->cx==cx && w->cy==cy)return seam_slot_has(w,origin);
    }
    return 0;
}
/* a slot of the window other than frame CX CY's (joined, not leaving) has its ground at ORIGIN */
static int seam_held_ground(const float *origin,int cx,int cy){
    int s;
    if(!chim_frame.window)return 0;
    for(s=0;s<CHIM_WINDOW_SLOTS;s++){
        const chim_slot_t *w=&chim_frame.slot[s];
        if(w->used && !w->leaving && (w->cx!=cx || w->cy!=cy) && seam_slot_has(w,origin))return 1;
    }
    return 0;
}
/* the running frame of a map without a window (a town's) has its ground at ORIGIN (the map's coordinates) */
static int seam_frame_ground(const float *origin){
    float g=(float)chim_frame.frame.grain;
    if(chim_frame.window || !chim_frame.count || g<=0 || origin[0]<chim_frame.frame.low[0] ||
       origin[1]<chim_frame.frame.low[1])return 0;
    return ChimChunks_CellEntry((int)((origin[0]-chim_frame.frame.low[0])/g),
                                (int)((origin[1]-chim_frame.frame.low[1])/g))>=0;
}
void AW_DebugInit(void) {
    AW_InspectInit();
    Cvar_RegisterVariable(&aw_speech_envelope);Cmd_AddCommand("aw_speech_status",speech_status);   /* NPC-TALK-MOUTH-STILL-69 */
    {extern double (*aw_speech_clock)(void);aw_speech_clock=Sys_FloatTime;}
    /* the skeletal NPCs' mouths: the talk pack (aw_talkpack.c), asked by the speech tracks and the alias renderer */
    {extern cvar_t aw_talk_skeletal;extern const char *(*aw_talk_record)(int);extern double (*aw_talk_clock)(void);
     extern int (*aw_speech_talker)(int,int *);extern int AW_TalkTalker(int,int *);
     extern int (*R_AliasTalkLevel)(const entity_t *);extern int AW_TalkLevelOf(const entity_t *);
     extern int (*R_AliasTalkApply)(const entity_t *,const void *,const aw_skel_block_t *,const float [][3][4],unsigned char *);
     extern int AW_TalkApplyOf(const entity_t *,const void *,const aw_skel_block_t *,const float [][3][4],unsigned char *);
     /* the same on the 16-bit grid (ACTOR-POSED-VERTS-16BIT-72, aw_pose16 1) */
     extern int (*R_AliasTalkApply16)(const entity_t *,const void *,const aw_skel_block_t *,const float [][3][4],aw_trivertx16_t *);
     extern int AW_TalkApplyOf16(const entity_t *,const void *,const aw_skel_block_t *,const float [][3][4],aw_trivertx16_t *);
     Cvar_RegisterVariable(&aw_talk_skeletal);aw_talk_record=talk_record;aw_talk_clock=Sys_FloatTime;
     aw_speech_talker=AW_TalkTalker;R_AliasTalkLevel=AW_TalkLevelOf;R_AliasTalkApply=AW_TalkApplyOf;
     R_AliasTalkApply16=AW_TalkApplyOf16;
     {extern const int *aw_talk_edge;extern int aw_pose_talk_edge;aw_talk_edge=&aw_pose_talk_edge;}
     /* the moves of a speaking mouth or a lent face for the head drawn as one rigid piece (NPC-FACE-POINTS-WOBBLE-IN-IDLE-72,
      * aw_rigidhead 1) */
     {extern int (*R_AliasTalkRigid)(const entity_t *,const void *,const aw_skel_block_t *,int,aw_rigid_moves_t *);
      extern int AW_TalkRigidOf(const entity_t *,const void *,const aw_skel_block_t *,int,aw_rigid_moves_t *);
      R_AliasTalkRigid=AW_TalkRigidOf;}}
    {extern void (*aw_walkto_move)(usercmd_t *);aw_walkto_move=walkto_move;}
    Cvar_RegisterVariable(&aw_logs_live);Cmd_AddCommand("aw_logs_live_set",logs_live_command);Cmd_AddCommand("aw_savelogs",savelogs_command);Cmd_AddCommand("aw_godmode",godmode_command);
    AW_ResetRegister("god mode across maps",godmode_reset,godmode_digest);
    AW_AimAtInit();   /* aw_aim follow's New Game reset (PARADE-CAMERA-FACES-FIGHTER-69) */
    AW_VanishInit();  /* dbg vanish: its New Game reset, the load's end of it, the HUD mark (DBG-VANISH-72) */
    {void AW_ScreenInit(void);AW_ScreenInit();}   /* dbg screen: the screen report, nothing runs until asked (DBG-SCREEN-REPORT-73) */
    {void AW_ActorHealthDbgInit(void);AW_ActorHealthDbgInit();}   /* dbg actorstate: nothing runs until asked (ACTOR-HEALTH-STATES-74) */
    {void AW_PrintStatsInit(void);AW_PrintStatsInit();}   /* dbg printstats / printinventory: nothing runs until asked (DBG-PRINT-INVENTORY-STATS-77) */
    AW_EventsInit();  /* dbg events: the command; every hook NULL until it is on (DBG-GAME-EVENT-LINES-73) */
    AW_GoldLogInit(); /* dbg gold, dbg transactionlog: the commands; the gold hook NULL until on (DBG-GOLD-TRANSACTION-LOG-75) */
    {void AW_InteractInit(void);AW_InteractInit();}   /* dbg goto / interact: nothing runs until asked (DBG-INTERACT-ROUTES-73) */
    {void AW_DbgRouteInit(void);AW_DbgRouteInit();}   /* dbg route: the command; its frame hook NULL until a recording or a play (DBG-INTERACT-ROUTES-73) */
    AW_FightInit();   /* dbg npcattack, npcloot, fightallhostiles, autoheal: the commands; the frame hook NULL until one is on */
    AW_SmiteInit();   /* dbg smite: the command; its frame hook NULL until on (ROUTE-WALK-DEBUG-ASSIST-77) */
    {void AW_AutodialInit(void);AW_AutodialInit();}   /* dbg autodialogue: the command; the frame hook NULL until a run (DBG-AUTODIALOGUE-73) */
    AW_GalleryInit();AW_SweepInit();AW_WorldUIInit();AW_PlacedInit();AW_StatsWindowInit();AW_FxRowInit();AW_SpellListInit();AW_TextDefineInit();AW_AlchemyInit();{extern cvar_t aw_alchemy_layout;Cvar_RegisterVariable(&aw_alchemy_layout);aw_alchemy_item_picture=AW_IconItemSlot;aw_alchemy_frame=AW_UIThinBox;}   /* the alchemy window's picture layout: its setting and parts (ALCHEMY-WINDOW-V2-ICONS-74) */
    AW_DebugTorchInit();AW_CycleItemsInit();AW_GymInit();    AW_StreamInit();AW_PhotoInit();AW_SpikeInit();Chim_Init();
    /* CHIM's window (type 1 crossings) names a cell's region map through the world directory. */
    {extern int (*chim_cell_map)(int,int,char *,int);chim_cell_map=AW_CellMap;}
    /* OUTDOOR-CREATURES-MISSING-66: a town map's own cells take their creatures from the actor table. */
    {extern int (*aw_town_frame)(const char *,float *,float *);aw_town_frame=AW_TownFrame;}
    /* the town seam (OUTDOOR-CREATURES-MISSING-66): the creatures on the ground beside a town's core and a frame's cell */
    {extern int (*aw_actors_cell_map)(int,int,char *,int);extern int (*aw_actors_slot_ground)(int,int,const float *);
     extern int (*aw_actors_held_ground)(const float *,int,int);extern int (*aw_actors_frame_ground)(const float *);
     aw_actors_cell_map=AW_CellMap;aw_actors_slot_ground=seam_slot_ground;aw_actors_held_ground=seam_held_ground;
     aw_actors_frame_ground=seam_frame_ground;}
    {extern int (*aw_chim_window_slot)(int,int *,int *,float *);extern int (*aw_chim_map_frame)(const char *,int *,int *);
     extern char *(*aw_frame_map_entities)(int,int);   /* FIREPIT-FLAMES-62: every frame's flames (aw_guard_torch.c) */
     aw_chim_window_slot=Chim_WindowSlot;aw_chim_map_frame=Chim_MapFrame;aw_frame_map_entities=frame_map_entities;}
    {extern void (*aw_session_shift)(const float *);aw_session_shift=AW_SessionShift;}
    AW_MiniwindInit();AW_QuickCharInit();AW_TestBoxInit();
    {extern void AW_LoadTraceInit(void);AW_LoadTraceInit();}   /* dbg loadtrace, aw_loadtrace (LOAD-HANG-WATCHDOG-62) */
    {extern void AW_ExecInit(void);AW_ExecInit();}   /* dbg batch, aw_batch: the step executor (CONSOLE-HOST-CHANNEL-FAST-73) */
    {extern void AW_ScriptInit(void);AW_ScriptInit();}   /* dbgscript, dbg script: steps on the executor (DBG-SCRIPT-LOADFILE-73) */
    {extern void AW_ScriptMenuInit(void);AW_ScriptMenuInit();}   /* dbg scriptmenu: the script browser (DBG-SCRIPT-MENU-PLAYTHROUGH-76) */
    {extern void AW_ScriptEditorInit(void);AW_ScriptEditorInit();}
    AW_ShotLogInit();   /* dbg screenshot, dbg logtofile (MACRO-SHOT-AND-DONE-NOTIFY-74, DBG-LOGTOFILE-SEGMENTS-74) */
    {extern void AW_SaveCmdInit(void);AW_SaveCmdInit();}   /* dbg quicksave, quickload, savegame, loadgame (DBG-SAVE-LOAD-CONSOLE-75) */
    {extern void AW_ReaderInit(void);AW_ReaderInit();}   /* dbg reader: the reader's Take and Close (DBGSCRIPT-READER-CLOSE-TAKE-75) */
    Cvar_RegisterVariable(&aw_census_type);aw_intro_census_legacy=AW_CensusLegacy;   /* CENSUS-INTRO-SCRIPTS-62 */
    Cmd_AddCommand("aw_census_type_set",AW_CensusTypeCommand);       /* census type amiwind|legacy|original */
    Cmd_AddCommand("aw_census_legacy",AW_CensusLegacyCommand);       /* the older alias (OPENING-REGRESSION-64) */
    aw_census_take_refused=AW_OpeningTakeRefused;                    /* nothing taken during the registration */
    aw_inventory_allowed=AW_StoryInventoryAllowed;   /* no take, no container until EnableInventoryMenu (PRISON-SHIP-ITEMS-TAKEABLE-65) */
    aw_object_labels=AW_StoryObjectLabels;           /* no name or action line on placed objects before the papers */
    AW_NpcPartsInit();     /* aw_npc_tables_areas (NPC-RECIPES-PER-AREA-59) */
    AW_CamInit();AW_DbgMarkInit();AW_InputDebugInit();AW_BoundsInit();AW_ActorClipInit();AW_DoorAudioInit();AW_HingedDoorInit();aw_hinged_story=AW_OpeningHingedStory;AW_TalkInit();AW_MwscriptInit();AW_CompanionInit();AW_CombatInit();AW_AmbientInit();AW_MoveInit();AW_ActorsInit();AW_ViewInit();AW_LavaInit();AW_BreathInit();AW_MagicInit();AW_ActorFxInit();AW_AnimInit();AW_GlutInit();AW_DialWindowInit();AW_WinKeysInit();AW_AnimKitInit();AW_CorpseRestInit();AW_HalloweenInit();AW_DemoWindInit();AW_WaitInit();AW_LevelupInit();AW_ConsoleInit();AW_SceneInit();AW_TpPlacesInit();AW_LoadFailInit();AW_CensusInit();AW_UIInit();AW_IconsInit();AW_IntroInit();AW_SaveInit();AW_RecorderInit();
    AW_FaceTrackInit();   /* dbg facetrack (DBG-FACETRACK-73): after dbg vanish, whose load hook it chains */
    {void AW_KeyComboInit(void);AW_KeyComboInit();}   /* dbg sendkeycombo (SERIAL-CONSOLE-PLAIN-TERMINAL-78) */
    {void AW_PlayStateInit(void);AW_PlayStateInit();} /* dbg playstate: off, its hooks NULL, until asked (the same) */
    {void AW_MenuDelayInit(void);AW_MenuDelayInit();}   /* dbg menudelay (DBG-MENUSPEED-75): after them, it chains the load hook */
    {void AW_CharMenuInit(void);AW_CharMenuInit();}   /* dbg charactermenu (OPENING-PLAYED-FROM-RESTART-75): keys through dbg menudelay */
    {void AW_WatchPaceInit(void);AW_WatchPaceInit();}   /* dbg watchpace (TOOLKIT-LIVE-TEST-VIEW-73): after dbg menudelay, it chains the load hook */
    {void AW_StuckTestInit(void);AW_StuckTestInit();}   /* dbg stucktest (DBG-STUCK-TEST-75): auto from the start */
    {void AW_LandingInit(void);AW_LandingInit();}   /* dbg landing (LANDING-SANITY-75): off from the start */
    {void AW_SoundLogInit(void);AW_SoundLogInit();}   /* dbg soundlog (DBG-SOUND-PLAY-LOG-74): off from the start */
    aw_save_entry_refuse=AW_SceneSaveEntryRefuse;   /* a save in a 32 MB place on less Fast RAM (CHIM-32MB-SAVE-ENTRY-48) */
    /* a bad sprite (r_sprite.c) names the CHIM streamed static it belongs to (SPRITE-BAD-TYPE-THREADED-56) */
    {extern const char *(*aw_sprite_describe)(const entity_t *,char *,int);
     extern const char *ChimStatics_Describe(const entity_t *,char *,int);aw_sprite_describe=ChimStatics_Describe;}
    /* a placed rock or plant at a marked tree card's foot is ground for the card's base (r_main.c, TREE-VIEW-FLOAT-38) */
    {extern int (*r_flora_ground)(entity_t *,int);extern int ChimRoom_FloraGround(entity_t *,int);
     r_flora_ground=ChimRoom_FloraGround;}
    Cmd_AddCommand("amiwind_debug_reset_location",reset_location);
    Cmd_AddCommand("aw_hands",hands);Cmd_AddCommand("aw_eyeheight",eyeheight);
    Cmd_AddCommand("aw_dimensions",dimensions);
    Cmd_AddCommand("aw_npc_floors",npc_floors);
    Cmd_AddCommand("aw_blockers",blockers);
    Cmd_AddCommand("aw_npcs",npcs);Cmd_AddCommand("tcl",tcl);Cmd_AddCommand("aw_help",help);Cmd_AddCommand("help",help);
    Cmd_AddCommand("aw_view",view);Cmd_AddCommand("aw_recover",recover);Cmd_AddCommand("aw_unstuck",unstuck);Cmd_AddCommand("aw_pos",position);Cmd_AddCommand("aw_probe",probe);
    Cmd_AddCommand("aw_aim",aim);Cmd_AddCommand("aw_startup",AW_MovieStartup);
}
