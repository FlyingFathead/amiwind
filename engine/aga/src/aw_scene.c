/* SPDX-License-Identifier: GPL-2.0-or-later
 * Bounded local scene links, converted from owned door records. One BSP at a
 * time. This is not inventory, quest persistence or original opening logic.
 */
#include "quakedef.h"
#include "aw_links.h"
#include "aw_inventory.h"
#include "aw_hand_state.h"
#include <errno.h>
#include "aw_save.h"
#include "aw_maps.h"
#include "aw_story.h"
#include "aw_region.h"
#include "aw_town.h"
#include "aw_section.h"
#include "aw_mappath.h"
#include "aw_world.h"
#include "chim/chim.h"
#include "aw_character.h"
#include "aw_harvest_runtime.h"
#include "aw_miniwind.h"
#include "aw_quickchar.h"
#include "aw_testbox.h"
#include "aw_travel.h"
#include "aw_glut.h"
#include "aw_clock.h"
#include "aw_rest.h"       /* a paid ride's hours slept (AW_RestPass, TRANSACTIONS-AS-ORIGINAL-75) */
#include "aw_dial.h"       /* the fare into the provider's gold (AW_MwscriptMerchantPaid, TRANSACTIONS-AS-ORIGINAL-75) */
#include "aw_tryalloc.h"
#include "aw_listbox.h"
#include "aw_activate.h"
#include "aw_security.h"
#include "aw_textdef.h"     /* AW_TextUsePrompt: the prompts name the bound use key (PROMPT-KEYS-BOUND-75) */
#include "aw_actors.h"     /* AW_CombatSlotState: a body's use box (FOCUS-NPC-OVERRIDES-ITEM-62) */
#include "aw_actor_clip.h" /* a creature's own aim box (CREATURE-RACER-BODY-ABOVE-POSITION-69) */
#include "aw_move.h"       /* the drawn eye while sneaking (DBG-INTERACT-PLACE-POINT-CROUCH-74) */
#include "aw_mapmarks.h"
#include "aw_loaderr.h"
#include "aw_landing.h"    /* what a load asked for, recorded for dbg landing (LANDING-SANITY-75) */
#include "aw_look.h"       /* a mushroom spot's view: the player's look range (PLAYER-LOOK-RANGE-ORIGINAL-76) */
/* STATS-GYM-73 (aw_gym.c sets it; NULL elsewhere): the gym's arrival and the return from it, after the gallery's */
void (*aw_gym_spawn)(edict_t *p);
/* Ordinary hinged doors (aw_hinged_door.c sets these; NULL: none). */
int (*aw_hinged_use)(void);
int (*aw_hinged_hint)(const char **name,const char **action);
void (*aw_hinged_spawn)(void);
void (*aw_hinged_tick)(double seconds);
int (*aw_hinged_locked_sound)(void);
/* aw_objpose.c AW_ObjPoseTick (MWSCRIPT-PLAYGROUP-ACTORS-ONLY-68: the end poses of the scripts' groups on placed
 * objects); NULL in fixtures without it */
void (*aw_objpose_tick)(void);
/* aw_hinged_door.c AW_HingedDoorLoadLock (DEBUG-GOD-LOCKED-DOORS-51); NULL in fixtures without it: no locks. USE 1 the
 * player's use, 2 the player's use at range (TELEKINESIS-EFFECT-73). */
int (*aw_load_door_lock)(unsigned reference,int use);
/* TELEKINESIS-EFFECT-73: the reach the player's Telekinesis adds to the use's, given with the frame's one focus to the
 * modules that aim: aw_inventory.c (items, containers, activators; declared there and here, not in aw_inventory.h,
 * which CHIM world stages key) and aw_hinged_door.c (ordinary doors: it sets aw_hinged_reach; NULL without it). The
 * outdoor harvest's plants keep their reach (aw_harvest_runtime.c, which CHIM world stages key). aw_scene_glow
 * (aw_mwhost.c: aw_magic.c AW_MagicGlow; NULL in fixtures): a load door used at range glows. */
void AW_InventoryReachExtra(float extra);
void (*aw_hinged_reach)(float extra);
int (*aw_scene_glow)(const float mins[3],const float maxs[3],int mgef,float seconds);
extern float (*aw_combat_effect_magnitude)(struct edict_s *actor,int effect);   /* aw_combat.c (aw_combat.h) */
/* DOOR-TRAPS-NOT-SPRUNG-55: aw_hinged_door.c AW_DoorFocus (what a door's box says: locked with its level, trapped;
 * REFERENCE 0 the hinged door the frame's hint named) and aw_inventory.c's lines of it (the words of a container's box);
 * NULL in fixtures without the doors: the door's box holds its name alone, as before */
int (*aw_door_focus)(unsigned reference,int *level);
int AW_DoorFocusLines(int flags,int level,char *lock_line,char *trap_line,int size);
/* aw_talk.c AW_CanTalk (TALK-PROMPT-RULES): the prompt, E (pr_cmds.c #79) and the caravaners; NULL without it. */
int (*aw_can_talk)(edict_t *e);
/* DOOR-LOAD-DISABLED-STILL-USED-68: 1 when a script has switched the load door REFERENCE off (aw_mwhost.c sets it to
 * AW_ObjectDisabled; NULL in fixtures without the script host: every door is on). OpenMW 0.51 World::disable takes a
 * disabled reference out of the scene, so the player's use ray never meets it, and World::getDoorMarkers leaves it off
 * the map. Two doors in one doorway are told apart by it alone: Skaal Village's Rigmor's Hut (Ex_S_door_rigmor,
 * 8398850) and The Blodskaal's House (Ex_S_door_rigmor2, 8418049), switched by rigmorDoorScript on BM_SkaalAttack,
 * and the colony stage doors of Raven Rock (ColonyState). Before, the pick took the first bank row of the doorway
 * whatever its state, and a stage door led into its room before its building stood. */
int (*aw_scene_door_disabled)(unsigned reference);
#include "amiwind_version.h"
#include "aw_debuguse.h"

/* CHIM rooms that need more Fast RAM than this start has (CHIM-ROOM-16MB-REFUSAL-48). The builder marks each
 * room map whose store set does not fit the 16 MB baseline's zone with "_chim_room_fast_mb" "32" in its
 * worldspawn (tools/chim/heap.py require_room_map_heap). At the door, before anything loads, a marked room is
 * refused when this start runs on less: Fast RAM found under the safe minimum (sys_amiga.c sets
 * aw_fast_ram_found_mb; 0 = the minimum or more) or Options > Video > Extra RAM off (aw_autoram 0: the built
 * heap and no cache bank, the 16 MB baseline). The player stays at the door; a screen on the loading art says
 * why, and ENTER returns to the game. */
long aw_fast_ram_found_mb;
/* the census office's exit door into Seyda Neen (Morrowind.esm placement 119659, CharGen Exit Door, whose script
 * CharGenDoorExitCaptain ends the registration; the release below names it as 119659): the bare 'dbg aw hors' arrival
 * (DBG-HORS-AFTER-CENSUS-67) */
#define CENSUS_EXIT_DOOR 119659u
#define ROOM_FAST_KEY "\"_chim_room_fast_mb\""
#define ROOM_REFUSED_FIRST "Sorry, but this interior cannot be run with 16MB of Fast RAM."
#define ROOM_REFUSED_SECOND "Press ENTER to return."
/* CHIM region frames the builder marked for 32 MB of Fast RAM (CHIM-FRAME-16MB-REFUSAL-48; tools/chim/heap.py
 * FRAME_FAST_KEY: a frame whose ring is over the 16 MB baseline's zone or within FRAME_NEAR_BYTES of it):
 * "_chim_frame_fast_mb" "32" in its frame map's worldspawn. At the crossing into such a frame, on less Fast RAM (as
 * for the rooms), the player stays at the last spot inside the frame he is in: the first time the same screen as a
 * refused room says why (ENTER returns), then the message box every 3 seconds while he walks into it. Nothing of the
 * frame is loaded. */
#define FRAME_FAST_KEY "\"_chim_frame_fast_mb\""
#define FRAME_REFUSED_FIRST "Sorry, but this area cannot be run with 16MB of Fast RAM."
static int room_refused;
static const char *refused_text=ROOM_REFUSED_FIRST;
/* 1 when this start decided on no CHIM cache at all (chim_world.c Memory op 4: 0 KiB); 0 with a cache or when it
 * is not known (no CHIM, or not decided yet). */
static int no_cache_bank(void){
    return aw_chim_memory && aw_chim_memory(4,NULL,NULL,0)==0;
}
/* The reason a refused place names: Extra RAM off, the Fast RAM found, or no cache bank taken. */
static void refused_reason(char *out,int size,long mb){
    if(!Cvar_VariableValue("aw_autoram"))
        snprintf(out,size,"Extra RAM is off (Options > Video), the 16 MB baseline");
    else if(aw_fast_ram_found_mb>0)snprintf(out,size,"this machine has %ld MB",aw_fast_ram_found_mb);
    else snprintf(out,size,"this start took no CHIM cache bank (not enough extra Fast RAM; %ld MB counts on one)",mb);
}
/* The Fast RAM a marked room may count on in this start, in MB: 0 when every room loads (enough Fast RAM or
 * not known), else 16. */
static int room_fast_have(void){
    if(!Cvar_VariableValue("aw_autoram"))return 16;
    if(aw_fast_ram_found_mb>0)return 16;
    /* a marked place counts on the CHIM cache bank of the 32 MB minimum: a start that took none (not enough free
     * Fast RAM beyond the margin) holds what the 16 MB baseline holds (CHIM-AUTO-BANK-CLIFF-51: the v0.0.50 32 MB
     * start took none and Akulakhan's Chamber ended the game at its load) */
    return no_cache_bank()?16:0;
}
/* The Fast RAM the map of TARGET needs, in MB, from its worldspawn's mark; 0 for every map without one (BSP room
 * maps, frame maps, the census office). Reads the map's header and the start of its entity lump only. */
static int map_fast_mb(const char *target,const char *key);
int AW_SceneRoomFastMb(const char *target){return map_fast_mb(target,ROOM_FAST_KEY);}
/* The same for a CHIM frame map's FRAME_FAST_KEY mark. */
int AW_SceneFrameFastMb(const char *target){return map_fast_mb(target,FRAME_FAST_KEY);}
static int map_fast_mb(const char *target,const char *key){
    char path[MAX_QPATH+24],text[1024],*p,*end;FILE *f=NULL;unsigned char h[12];long base,at,len;int n,mb=0;
    if(AW_SceneMapSize(target,path,sizeof(path))<124 || !AW_MapPathChim(path))return 0;
    if(COM_FOpenFile(path,&f)<0 || !f)return 0;
    base=ftell(f);
    if(fread(h,1,12,f)==12){
        at=(long)h[4]|((long)h[5]<<8)|((long)h[6]<<16)|((long)h[7]<<24);
        len=(long)h[8]|((long)h[9]<<8)|((long)h[10]<<16)|((long)h[11]<<24);
        if(at>=124 && len>0 && !fseek(f,base+at,SEEK_SET)){
            n=(int)fread(text,1,len<(long)sizeof(text)-1?(size_t)len:sizeof(text)-1,f);text[n<0?0:n]=0;
            if((end=strchr(text,'}'))!=NULL)*end=0;        /* the worldspawn only */
            if((p=strstr(text,key))!=NULL && Q_sscanf(p+strlen(key)," \"%d\"",&mb)!=1)mb=0;
        }
    }
    fclose(f);
    return mb>0 && mb<=2048?mb:0;   /* Fast RAM in MB, as the -heapmb bound */
}
/* 1 when the door to TARGET is refused here (the screen is up). */
int AW_SceneRoomRefuse(const char *target){
    int have=room_fast_have(),mb;
    char why[128];
    if(!have || (mb=AW_SceneRoomFastMb(target))<=have)return 0;
    refused_reason(why,sizeof(why),(long)mb);
    Con_Printf("CHIM room %s needs %ld MB of Fast RAM (its build mark); %s: refused at the door, nothing loaded.\n",
        target,(long)mb,why);
    if(aw_hinged_locked_sound)aw_hinged_locked_sound();
    AW_UIRoomRefused(NULL,NULL);
    refused_text=ROOM_REFUSED_FIRST;room_refused=1;key_dest=key_menu;IN_AWClearButtons();
    return 1;
}
int AW_SceneRoomRefused(void){return room_refused;}
/* Every other way into a marked place (CHIM-32MB-SAVE-ENTRY-48): loading a save, a new/quick start, the console's
 * dbg tp / aw_scene / raw "map" and "changelevel", the silt strider and a door out of a room all go through
 * AW_SceneEntryRefuse before anything is left or loaded. The mark is the room's or the frame's on TARGET's own map, or,
 * with POINT (a save's position in TARGET's coordinates), the frame that holds the point when it lies past TARGET's
 * own core (a save written after a streamed crossing). On less Fast RAM the same screen as at a door says why; ENTER
 * returns to the previous place when a game runs and TO_MENU is 0 (a console jump), else to the main menu (a load
 * or a start: there is no previous place, or it is a death screen). 1 when refused. */
static int refused_to_menu;
static int entry_mark(const char *target,const float *point,int *room){
    char other[16];float arrival[3];int mb;
    *room=1;if((mb=AW_SceneRoomFastMb(target))>0)return mb;
    *room=0;if((mb=AW_SceneFrameFastMb(target))>0)return mb;
    if(point && AW_WorldDestination(target,point,other,arrival) && (mb=AW_SceneFrameFastMb(other))>0)return mb;
    return 0;
}
int AW_SceneEntryRefuse(const char *target,const float *point,int to_menu){
    int have=room_fast_have(),mb,room;
    char why[128];
    if(!have || !target || !*target || (mb=entry_mark(target,point,&room))<=have)return 0;
    refused_reason(why,sizeof(why),(long)mb);
    Con_Printf("CHIM %s %s needs %ld MB of Fast RAM (its build mark); %s: refused, nothing loaded.\n",
        room?"room":"area",target,(long)mb,why);
    AW_UIRoomRefused(NULL,NULL);
    refused_text=room?ROOM_REFUSED_FIRST:FRAME_REFUSED_FIRST;room_refused=1;refused_to_menu=to_menu || !sv.active;
    key_dest=key_menu;IN_AWClearButtons();
    return 1;
}
/* A save's scene and position (aw_save.c AW_SaveRead, through aw_save_entry_refuse): ENTER goes to the main menu. */
int AW_SceneSaveEntryRefuse(const char *scene,const float *position){return AW_SceneEntryRefuse(scene,position,1);}
/* The crossing into a marked CHIM frame (FRAME_FAST_KEY) on less Fast RAM: the player P goes back to the last spot
 * inside the frame he stands in (frame_last, AW_SceneTick), the screen the first time per frame, else the message
 * box. 1 when refused. The mark is read once per target map (cached until the next scene). */
static vec3_t frame_last;static int frame_last_ok;static double frame_said=-10;
static char frame_refused[16],frame_mark_map[16];static int frame_mark_mb;
int AW_SceneFrameRefuse(edict_t *p,const char *target){
    int have=room_fast_have(),mb;
    if(!have || !target || !*target)return 0;
    if(strcmp(frame_mark_map,target)){
        strncpy(frame_mark_map,target,sizeof(frame_mark_map)-1);frame_mark_map[sizeof(frame_mark_map)-1]=0;
        frame_mark_mb=AW_SceneFrameFastMb(target);
    }
    if((mb=frame_mark_mb)<=have)return 0;
    if(frame_last_ok){
        VectorCopy(frame_last,p->v.origin);VectorCopy(frame_last,p->v.oldorigin);
        p->v.velocity[0]=p->v.velocity[1]=0;SV_LinkEdict(p,false);
    }
    if(strcmp(frame_refused,target)){
        strncpy(frame_refused,target,sizeof(frame_refused)-1);frame_refused[sizeof(frame_refused)-1]=0;
        if(!Cvar_VariableValue("aw_autoram"))
            Con_Printf("CHIM frame %s needs %ld MB of Fast RAM (its build mark); Extra RAM is off (Options > Video), the 16 MB baseline: the player stays out, nothing loaded.\n",
                target,(long)mb);
        else Con_Printf("CHIM frame %s needs %ld MB of Fast RAM (its build mark); this machine has %ld MB: the player stays out, nothing loaded.\n",
                target,(long)mb,aw_fast_ram_found_mb);
        AW_UIRoomRefused(NULL,NULL);
        refused_text=FRAME_REFUSED_FIRST;room_refused=1;key_dest=key_menu;IN_AWClearButtons();
        frame_said=realtime;
    }else if(realtime>=frame_said+3 || realtime<frame_said){frame_said=realtime;AW_UISubtitle("",FRAME_REFUSED_FIRST,3);}
    return 1;
}
/* CHIM: the harvest catalogue of the region the player is in while a town
 * runs its frame map; 0 on a legacy map. */
static int harvest_follow(edict_t *p,int arrival){return AW_HarvestFollow(AW_RegionAt,p->v.origin,arrival);}
typedef struct {char source[16],target[16],label[96];vec3_t point,arrival,mins,maxs;float yaw;int bounds;unsigned reference;} aw_scene_link_t;
/* One door bank: the doors of one map (all of Vivec in one CHIM frame holds 157 load doors; tools/town_interiors.py
 * BANK_ROWS follows this, IMPORT-DOORBANK-LIMIT-32). */
#define AW_SCENE_LINKS 256
static aw_scene_link_t links[AW_SCENE_LINKS];static int count,loaded,pending;
static aw_scene_link_t next;
/* A raw "map" / "changelevel" (host_cmd.c), before the running game is left (CHIM-32MB-SAVE-ENTRY-48). A scene
 * change this file started (load_scene, the quick start) was checked there, a region crossing by the tick: those
 * pass. 1 when refused. */
int AW_SceneMapRefuse(const char *name){
    if(!name || (pending && !strcmp(next.target,name)))return 0;
    return AW_SceneEntryRefuse(name,NULL,0);
}
static char links_map[16];
/* The frame whose door table the player uses, and the shift from the running map's coordinates into its own: after a
 * streamed crossing the logical frame (DOOR-BANK-STREAMED-FRAME-51: its doors were never read, 830 of 1,102 exterior
 * entrances dead after walking in), else the running map with no shift. */
static const char *door_scene(void);
static void door_shift(vec3_t shift);
/* A script's Activate after a streamed crossing: only the logical frame's own rows (1 for every row otherwise). */
static int door_in_frame(const aw_scene_link_t *r);
static double door_ready;
static aw_scene_link_t opening_door;
static unsigned door_close;
/* MARK-RECALL-73: the game's Recall held until its sounds have played (AW_SceneSpellRecall); 0 = none held */
static double recall_ready;
static struct {float global[3],point[3],yaw,pitch;int outdoors;char map[32],scene[MAX_QPATH];} recall_held;
static int recall_held_tick(void);
static float health;
static aw_hand_snapshot_t hand_snapshot;
static double hand_torch_time;
static int hand_clock_ready;
static double started;
static int region_crossing,map_jump;
static const edict_t *travel_rows_for;   /* the travel services' looked-up provider (travel_service, below) */
/* A partial-area build (aw_miniwind.c): what an exit to an area it does not
 * hold says, and the quick start's notice still to show on arrival. */
#define AREA_UNAVAILABLE "Area unavailable"
static int quick_notice;
/* A quick start with aw_skip_census: the quick character screen opens on arrival. */
static int quick_screen;
/* The sandbox's own setup (miniwind.txt "boot", docs/MINIWIND.md: e.g. "dbg companion test;dbg combat on"), once per
 * arrival of the quick start. */
static void miniwind_boot(void) {
    if(AW_Miniwind()->boot[0]){
        char line[AW_MINIWIND_BOOT+2];int i;
        for(i=0;AW_Miniwind()->boot[i] && i<AW_MINIWIND_BOOT;i++)line[i]=AW_Miniwind()->boot[i]==';'?'\n':AW_Miniwind()->boot[i];
        line[i++]='\n';line[i]=0;Cbuf_AddText(line);
    }
}
/* The partial-area notice and the sandbox's setup wait for the quick character screen to close (they were lost
 * behind it: the combat playground's duel never started, v0.0.54-dev1). */
static void quick_screen_done(int accepted) {
    (void)accepted;
    if(AW_MiniwindActive()){AW_UISubtitle(AW_Miniwind()->title,AW_Miniwind()->features,15);miniwind_boot();}
}
static vec3_t area_last;static int area_last_ok;static double area_said=-10;
static int area_hold(edict_t *p);
/* 1: requested, 2: checked spawn awaiting the final signon angle packet. */
static int shroompicker_view;
static float shroompicker_pitch,shroompicker_yaw;
static vec3_t crossing_angles,crossing_velocity;
static float crossing_movetype;
/* Local camera state outlives CL_ClearState during an implicit map handoff.
 * Restore after the legacy signon angle packets, which round to byte angles. */
static int crossing_view_ready;
static qboolean crossing_nodrift;
static float crossing_pitchvel,crossing_driftmove;
static double crossing_laststop;
static cvar_t early_game_demo_start_1={"early_game_demo_start_1","1"};
static cvar_t intro_docks_variant={"intro_docks_variant","2",true};
static cvar_t target_names={"aw_target_names","1",true};
static cvar_t label_style={"aw_interaction_label_style","1",true};
static cvar_t target_style={"aw_target_name_style","1",true};
/* Name labels (INFO-BOX-TEXT-CUT-62): 1 = AmiWind (the default): the title and the way to use the target
 * (doors, actors, items, containers, plants, activators) only below the viewport, on the right, never a
 * box over the view; 0 = Morrowind: also the original's framed box over the view, sized from its text. */
static cvar_t name_labels={"aw_name_labels","1",true};
/* DBG-NOCLIP-USE-PROMPT-HIDDEN-75: dbg noclip use on|off, the use line (the aimed thing's name and its action line) in
 * noclip; 0 by default, the debug flight's own look (no use line); not saved (AW_SceneDraw, AW_UseLineShown) */
static cvar_t noclip_use={"aw_noclip_use","0"};
int AW_SceneUIOption(int option,int change) {
    cvar_t *c=option==0?&target_names:option==1?&target_style:option==3?&name_labels:&label_style;int value;
    value=option==0||option==3?(c->value!=0):(int)c->value;
    if(option!=0 && option!=3 && (value<1 || value>3))value=1;
    if(change){value=option==0||option==3?!value:(value-1+change+3)%3+1;Cvar_SetValue(c->name,value);}
    return value;
}
int AW_SceneNameLabelsAmiWind(void){return name_labels.value!=0;}
static void name_labels_command(void) {
    char *s=Cmd_Argv(1);int value=-1;
    if(!Q_strcasecmp(s,"amiwind") || !strcmp(s,"1"))value=1;
    if(!Q_strcasecmp(s,"morrowind") || !Q_strcasecmp(s,"original") || !strcmp(s,"0"))value=0;
    if(Cmd_Argc()==2 && value>=0)Cvar_SetValue(name_labels.name,(float)value);
    else Con_Printf("dbg ui namelabels amiwind/morrowind (now %s)\n",name_labels.value?"amiwind":"morrowind");
}
static void set_label_style(cvar_t *setting) {
    char *s=Cmd_Argv(1);
    if(Cmd_Argc()==2 && (!Q_strcasecmp(s,"below") || !strcmp(s,"1")))Cvar_SetValue(setting->name,1);
    else if(Cmd_Argc()==2 && (!Q_strcasecmp(s,"topright") || !strcmp(s,"2")))Cvar_SetValue(setting->name,2);
    else if(Cmd_Argc()==2 && (!Q_strcasecmp(s,"hudleft") || !strcmp(s,"3")))Cvar_SetValue(setting->name,3);
    else Con_Printf("%s: below/topright/hudleft (1/2/3)\n",setting->name);
}
static void label_style_command(void){set_label_style(&label_style);}
static void target_style_command(void){set_label_style(&target_style);}
static void target_names_command(void) {
    char *s=Cmd_Argv(1);int value=-1;
    if(!Q_strcasecmp(s,"on") || !strcmp(s,"1") || !Q_strcasecmp(s,"true"))value=1;
    if(!Q_strcasecmp(s,"off") || !strcmp(s,"0") || !Q_strcasecmp(s,"false"))value=0;
    if(Cmd_Argc()==2 && value>=0)Cvar_SetValue(target_names.name,value);
    else Con_Printf("dbg ui targetnames on/off (after character creation)\n");
}
static const char *npc_hint(void);
static edict_t *travel_target(void);
/* CHIM streams its collision with the player (the ring): an actor spawned
 * where the ground is not collidable yet finds nothing under it and stayed in
 * the air for good (COMBAT-CHASE-CHIM-STUCK-46). Such a miss is kept and the
 * same bounded snap tried again (AW_NPCFloorRetry, from AW_SceneTick) until the
 * ground arrives (once a second), or the actor moves or goes. At most 64
 * kept. Legacy maps (no CHIM world): unchanged. */
#define FLOOR_RETRY_MAX 64
static struct {edict_t *e;vec3_t origin;double since;} floor_retry[FLOOR_RETRY_MAX];
static int floor_retries,floor_retrying;static double floor_retry_next;
static void floor_retry_add(edict_t *e) {
    int i;
    if(floor_retrying || !Chim_Active())return;
    for(i=0;i<floor_retries;i++)if(floor_retry[i].e==e){VectorCopy(e->v.origin,floor_retry[i].origin);return;}
    if(floor_retries>=FLOOR_RETRY_MAX)return;
    floor_retry[floor_retries].e=e;VectorCopy(e->v.origin,floor_retry[floor_retries].origin);
    floor_retry[floor_retries].since=sv.time;floor_retries++;
}
/* Once a second of server time: returns how many actors it put on the ground. */
int AW_NPCFloorRetry(void) {
    int i,landed=0,drop;edict_t *e;
    if(!floor_retries)return 0;
    if(!sv.active || !Chim_Active() || sv.time<floor_retry_next-2 || sv.time<floor_retry[0].since){floor_retries=0;floor_retry_next=0;return 0;} /* gone, or a new server */
    if(sv.time<floor_retry_next)return 0;
    floor_retry_next=sv.time+1;floor_retrying=1;
    for(i=0;i<floor_retries;){
        e=floor_retry[i].e;
        drop=e->free || !VectorCompare(e->v.origin,floor_retry[i].origin);
        if(!drop && AW_NPCFloor(e)){landed++;drop=1;}
        if(drop)floor_retry[i]=floor_retry[--floor_retries];else i++;
    }
    floor_retrying=0;
    return landed;
}
/* Resolve the authored feet point against linked world/architectural brushes.
 * Balmora's ground conversion leaves source feet up to 18 units above paving.
 * Bound correction to 32 units so a missing floor cannot move actors a storey. */
/* aw_fall.c (SCRIPTED-EVENT-FALLING-MAGE-61): 1 while E is an actor held on an object a script will remove (the
 * builder's HELD rows): it stays where the game data placed it, never on the ground under it. NULL: none. */
int (*aw_fall_held)(edict_t *e);
/* CREATURE-FLOATING-62: the placement drop of a walking creature without a baked ground point (the actor table's
 * levelled picks and room creatures: the reference's own position). Rule from OpenMW 0.51 World::adjustPosition (our
 * own code): an actor that neither flies nor swims is put a little above its position (20 original units, 5 here) and
 * traced down by up to one cell (8192 original units, 2048 here) onto what is under it. The game data places 942 of
 * the island's 5,082 levelled creature references more than 128 original units above the LAND surface (the 32-unit
 * bound below), so their creatures stood in the air. "chim actors ambient drop on|off" (default on,
 * id1/default-game.cfg; no cvar of its own: the resident registry budget); off = the bound of every actor (the method
 * before v0.0.63). NPCs keep the bound (a missing floor never moves them a storey). */
/* aw_ambient.c sets it (the actor record: a creature that neither flies nor swims, and the drop on); NULL: no actor
 * records (tests, builds without the scripts), every actor keeps the bound */
int (*aw_actor_walks)(edict_t *e);
static int walking_creature(edict_t *e) {
    return aw_actor_walks && aw_actor_walks(e);
}
int AW_NPCFloor(edict_t *e) {
    vec3_t start,end;trace_t tr;eval_t *mode,*valid,*baked;int k;float up=8,reach=32;
    mode=GetEdictFieldValue(e,"aw_ground_mode");if(mode && mode->_float)return 0;
    if(aw_fall_held && aw_fall_held(e))return 0;
    if(!AW_RegionGroundCoverage(e->v.origin))return 0;
    /* The host fitted the actual rendered soles. A second origin-only snap
     * would destroy that result. Preserve only the exact baked initial position;
     * moved/restored legacy actors still use the bounded runtime fallback. */
    valid=GetEdictFieldValue(e,"aw_ground_valid");baked=GetEdictFieldValue(e,"aw_ground_baked");
    if(valid && valid->_float==1 && baked){
        for(k=0;k<3;k++)if(!isfinite(baked->vector[k]) || !isfinite(e->v.origin[k]) ||
            fabs(e->v.origin[k]-baked->vector[k])>.001f)break;
        if(k==3){e->v.flags=(int)e->v.flags|FL_ONGROUND;SV_LinkEdict(e,false);return 1;}
    }
    if(!(valid && valid->_float==1) && walking_creature(e)){up=5;reach=2048;}
    VectorCopy(e->v.origin,start);VectorCopy(start,end);start[2]+=up;end[2]-=reach;
    tr=SV_Move(start,vec3_origin,vec3_origin,end,MOVE_NOMONSTERS,e);
    if(reach>32 && (tr.startsolid || tr.allsolid)){
        /* a reference inside the ground (63 of them below it by more than 8 units): OpenMW first lifts the position
         * onto the terrain; here the trace starts 64 units (256 original) higher instead */
        start[2]+=64;
        tr=SV_Move(start,vec3_origin,vec3_origin,end,MOVE_NOMONSTERS,e);
    }
    if(!tr.startsolid && !tr.allsolid && tr.fraction>=1)floor_retry_add(e);
    if(tr.startsolid || tr.allsolid || tr.fraction>=1 || tr.plane.normal[2]<AW_WALKABLE_Z)return 0;
    VectorCopy(tr.endpos,e->v.origin);e->v.origin[2]+=0.25f;
    e->v.flags=(int)e->v.flags|FL_ONGROUND;
    if(tr.ent)e->v.groundentity=EDICT_TO_PROG(tr.ent);
    SV_LinkEdict(e,false);return 1;
}
/* Shared with the QC greeting builtin. A visible head can be above the fixed
 * walking hull. Intersect the resident alias bounds in model space, retaining
 * the exact crosshair and world/brush occlusion rather than a facing cone. */
void (*aw_companion_scene)(edict_t *);   /* aw_companion.c: a scene spawned */
void (*aw_combat_scene)(void);           /* aw_combat.c: a scene spawned (before the arena spawns its fight) */
edict_t *AW_NPCTarget(edict_t *p,vec3_t angles) {return AW_NPCTargetReach(p,angles,72);}
/* FOCUS-NPC-OVERRIDES-ITEM-62: where the view ray enters and leaves the box of the actor the last AW_NPCTargetReach
 * returned (map units from the eye); -1 when it returned none. */
static float npc_aim_near=-1,npc_aim_far=-1;
/* FOCUS-NPC-OVERRIDES-ITEM-62: the use box of E (aw_activate.h AW_ActorUseBox) from the stored box MINS..MAXS of a model
 * storing FRAMES frames (0 not known): a person with one stored frame by his body, a body lying low, a creature as
 * stored. A creature by aw_ambient.c's slot (its row's or its record's creature flag; -1 when E has no slot), else an
 * outdoor creature of the actor library by its model (progs/c_*); a room creature (progs/a_*) without a slot is taken
 * for a person (no file is read here). A few compares an actor, only for the actors the reach precheck lets through. */
int (*aw_actor_creature)(edict_t *e);
int AW_ActorIsDead(edict_t *e);   /* aw_actorhealth.c: declared here, not in a header a stage keys */
static int use_box_creature(edict_t *e) {
    int c=aw_actor_creature?aw_actor_creature(e):-1;
    if(c>=0)return c;
    return e->v.model && !strncmp(pr_strings+e->v.model,"progs/c_",8);
}
static int actor_use_box(edict_t *e,int frames,const float *mins,const float *maxs,float *out_mins,float *out_maxs) {
    eval_t *scale;
    /* CREATURE-RACER-BODY-ABOVE-POSITION-69: a creature with its own box (its model's Bounding Box node, the box the
     * original aims it in; aw_actor_clip.c) is aimed at in it: the cliff racer's body high above its point */
    if(AW_CreatureOwnBox(e,out_mins,out_maxs))return AW_USEBOX_STORED;
    if(frames!=1 || !AW_ActorPersonHull(e->v.mins,e->v.maxs) || use_box_creature(e))
        return AW_ActorUseBox(frames,0,0,1,mins,maxs,out_mins,out_maxs);
    scale=GetEdictFieldValue(e,"aw_scale");
    /* CORPSE-LOOT-ONCE-ONLY-78: a body lying low by its actor's death (aw_actorhealth.c), a body whose fight slot was
     * let go too, never by the slot alone */
    return AW_ActorUseBox(frames,AW_ActorIsDead(e),1,scale?scale->_float:1,mins,maxs,out_mins,out_maxs);
}
/* NPC-STRIP-ALL-72: an actor's edict: a person or creature (aw_npc), or a body placed dead at the start (aw_corpse), aimed
 * at in the same box as a fight's body (it is dead: aw_combat.c placed_dead; searched by the use key, aw_corpse.c, as
 * OpenMW 0.51 mwclass/npc.cpp activate opens a dead actor's inventory) */
static int actor_edict(edict_t *e) {
    const char *c=e->v.classname?pr_strings+e->v.classname:"";
    return !strcmp(c,"aw_npc") || !strcmp(c,"aw_corpse");
}
/* The same test with a longer reach (dbg pickcompanion: 384 units). */
edict_t *AW_NPCTargetReach(edict_t *p,vec3_t angles,float reach) {
    edict_t *e,*best=NULL;model_t *m;int i,j,index;float limit,lo,hi,o;
    vec3_t eye,end,forward,right,up,delta,local,ray,fmins,fmaxs;trace_t tr;
    npc_aim_near=npc_aim_far=-1;
    AW_FPUCOUNT(AW_FPU_NPCTARGET);
    if(!p || p->v.movetype!=MOVETYPE_WALK)return NULL;
    AW_FPUCOUNT(AW_FPU_NPCSCAN);
    VectorAdd(p->v.origin,p->v.view_ofs,eye);eye[2]-=AW_MoveEyeDrop(p);AngleVectors(angles,forward,right,up);
    VectorMA(eye,reach,forward,end);
    tr=SV_Move(eye,vec3_origin,vec3_origin,end,MOVE_NORMAL,p);e=tr.ent;
    /* Keep direct physical hits, including legacy assets without bounds. A creature aimed at in its own box
     * (CREATURE-RACER-BODY-ABOVE-POSITION-69) is not one: its collision box can stand where nothing of it is drawn
     * (the cliff racer's, under its body), so the ray goes on to the world and the boxes below decide. */
    limit=reach;
    if(!tr.startsolid && !tr.allsolid && tr.fraction<1 &&
       !(e && !e->free && actor_edict(e) && AW_CreatureOwnBox(e,NULL,NULL))){
        limit=tr.fraction*reach;
        if(e && !e->free && e->v.modelindex && e->v.netname && actor_edict(e)){best=e;npc_aim_near=npc_aim_far=limit;}
    }else{
        tr=SV_Move(eye,vec3_origin,vec3_origin,end,MOVE_NOMONSTERS,p);
        if(tr.startsolid || tr.allsolid)return NULL;
        limit=tr.fraction*reach;
    }
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);index=(int)e->v.modelindex;
        if(e==p || e->free || !e->v.netname || index<=0 || index>=MAX_MODELS || !actor_edict(e))continue;
        m=sv.models[index];if(!m || m->type!=mod_alias)continue;
        VectorSubtract(eye,e->v.origin,delta);
        /* Distance precheck: the bounds lie within the sum of their largest
         * extents of the origin, so an NPC farther than limit plus that sum
         * cannot meet the ray (no direction vectors needed). */
        for(o=0,j=0;j<3;j++)o+=fabs(m->mins[j])>fabs(m->maxs[j])?fabs(m->mins[j]):fabs(m->maxs[j]);
        /* a creature's own box may reach past its drawn poses (the cliff racer's top, 110 against 90 drawn) */
        if(AW_CreatureOwnBox(e,fmins,fmaxs))
            for(j=0;j<3;j++)o+=fabs(fmins[j])>fabs(fmaxs[j])?fabs(fmins[j]):fabs(fmaxs[j]);
        if(DotProduct(delta,delta)>(limit+o)*(limit+o))continue;
        AW_FPUCOUNT(AW_FPU_NPCTEST);
        /* The drawn frame's box (CORPSE-INVENTORY-NOT-OPENABLE-59), as aw_inspect.c model_hit: the whole model's
         * bounds enclose every frame, the lying death pose too, so a standing resident's box reached about a body's
         * length around him and held the crosshair over a body beside him, and a body's box stood a man's height
         * over it. Cache_Check never loads: an evicted model keeps the whole-model bounds.
         * FOCUS-NPC-OVERRIDES-ITEM-62: a person's model stores ONE frame since v0.0.52 (skeletal actors) whose box
         * encloses every pose, so the drawn frame's box never narrowed him: his use box is his body's (actor_use_box),
         * evicted too once a resident look has seen the one frame (AW_MODEL_ONE_STORED_FRAME, aw_activate.h). */
        {aliashdr_t *h=(aliashdr_t *)Cache_Check(&m->cache);mdl_t *md;maliasframedesc_t *fd;int f,frames;
         VectorCopy(m->mins,fmins);VectorCopy(m->maxs,fmaxs);
         frames=(m->flags&AW_MODEL_ONE_STORED_FRAME)?1:0;
         if(h && (md=(mdl_t *)((byte *)h+h->model))->numframes>0){
            f=(int)e->v.frame;if(f<0 || f>=md->numframes)f=0;fd=&h->frames[f];frames=md->numframes;
            m->flags=(m->flags&~AW_MODEL_ONE_STORED_FRAME)|(frames==1?AW_MODEL_ONE_STORED_FRAME:0);
            for(j=0;j<3;j++){fmins[j]=fd->bboxmin.v[j]*md->scale[j]+md->scale_origin[j];
                             fmaxs[j]=fd->bboxmax.v[j]*md->scale[j]+md->scale_origin[j];}
         }
         actor_use_box(e,frames,fmins,fmaxs,fmins,fmaxs);}
        AngleVectors(e->v.angles,local,right,up);
        ray[0]=DotProduct(forward,local);ray[1]=-DotProduct(forward,right);ray[2]=DotProduct(forward,up);
        end[0]=DotProduct(delta,local);end[1]=-DotProduct(delta,right);end[2]=DotProduct(delta,up);
        /* the ray against the box (aw_activate_rules.c), its exit kept: an item inside the box is not behind him */
        if(AW_RayBox(end,ray,fmins,fmaxs,&lo,&hi) && lo<limit){limit=lo;best=e;npc_aim_near=lo;npc_aim_far=hi;}
    }
    return best;
}
/* PLAYER-MELEE-MISSES-LOW-CREATURE-73: the box actor E of model M is aimed at in, as AW_NPCTargetReach takes it: the drawn
 * frame's box (Cache_Check never loads: an evicted model keeps its whole bounds), narrowed by actor_use_box (a creature's
 * own box, a person's body) */
static void actor_aim_box(edict_t *e,model_t *m,float *mins,float *maxs) {
    aliashdr_t *h=(aliashdr_t *)Cache_Check(&m->cache);mdl_t *md;maliasframedesc_t *fd;int f,j,frames;
    VectorCopy(m->mins,mins);VectorCopy(m->maxs,maxs);
    frames=(m->flags&AW_MODEL_ONE_STORED_FRAME)?1:0;
    if(h && (md=(mdl_t *)((byte *)h+h->model))->numframes>0){
        f=(int)e->v.frame;if(f<0 || f>=md->numframes)f=0;fd=&h->frames[f];frames=md->numframes;
        m->flags=(m->flags&~AW_MODEL_ONE_STORED_FRAME)|(frames==1?AW_MODEL_ONE_STORED_FRAME:0);
        for(j=0;j<3;j++){mins[j]=fd->bboxmin.v[j]*md->scale[j]+md->scale_origin[j];
                         maxs[j]=fd->bboxmax.v[j]*md->scale[j]+md->scale_origin[j];}
    }
    actor_use_box(e,frames,mins,maxs,mins,maxs);
}
/* DBG-NPCLOOT-BODY-NOT-OPENED-76 (aw_fight.c, the automated body search): the middle of the box the use key's ray meets
 * actor E in (actor_aim_box: a body by its lying box, its top AW_BODY_TOP over its floor; a person by his body; a
 * creature as stored or in its own box), turned by E's angles as AW_NPCTargetReach turns its ray, in the world. 0, OUT
 * untouched, when E is no actor with a model here. A few multiplies; nothing is kept. Declared here and by its caller,
 * not in a header a CHIM stage keys. */
int AW_SceneActorAimMiddle(edict_t *e,float *out);
int AW_SceneActorAimMiddle(edict_t *e,float *out) {
    model_t *m;int index,j;vec3_t mins,maxs,mid,forward,right,up;
    if(!e || e->free || !out || !actor_edict(e))return 0;
    index=(int)e->v.modelindex;
    if(index<=0 || index>=MAX_MODELS || !(m=sv.models[index]) || m->type!=mod_alias)return 0;
    actor_aim_box(e,m,mins,maxs);
    for(j=0;j<3;j++)mid[j]=(mins[j]+maxs[j])*.5f;
    AngleVectors(e->v.angles,forward,right,up);
    /* the box's frame: x along FORWARD, y along -RIGHT, z along UP (AW_NPCTargetReach's ray turned into it) */
    for(j=0;j<3;j++)out[j]=e->v.origin[j]+forward[j]*mid[0]-right[j]*mid[1]+up[j]*mid[2];
    return 1;
}
/* PLAYER-MELEE-MISSES-LOW-CREATURE-73, DBG-FIGHT-AIMS-FROM-FILM-CAMERA-79 (aw_actor_clip.h): the player's own eye and view,
 * for his blow and for the automated fight's crosshair. The eye is DROP lower while sneaking (view.c sneak_drop lowers
 * the camera and never the server's eye); the view is the local player's own (cl.viewangles, as the focus takes it: the
 * server's v_angle arrives cut to whole degrees and then to 1.4-degree steps, always toward the level, common.c
 * MSG_WriteAngle), else v_angle. Never the drawn view (r_refdef): an observer's camera and the third person stand
 * elsewhere. */
void AW_PlayerBlowView(edict_t *p,float drop,float *eye,float *angles) {
    VectorCopy(p->v.v_angle,angles);
    if(sv.active && svs.maxclients==1 && svs.clients && p==svs.clients[0].edict && cls.state==ca_connected)
        VectorCopy(cl.viewangles,angles);
    VectorAdd(p->v.origin,p->v.view_ofs,eye);eye[2]-=drop;
}
/* PLAYER-MELEE-MISSES-LOW-CREATURE-73 (aw_actor_clip.h): the player's melee target in the exact hit mode (aw_combat.c
 * melee_target), from his own eye along his own view (AW_PlayerBlowView, DROP lower while sneaking). Each actor near
 * enough is tested in its own box frame (AW_MeleeColumn), the nearest entry taken when the line from the eye to its
 * point in the body meets no wall, closed door or ground (the world without the actors). */
edict_t *AW_NPCMeleeTarget(edict_t *p,float drop,float limit,float reach,float angle_z,int (*dead)(edict_t *e),
                           float *near_hit,int large) {
    edict_t *e,*best=NULL;model_t *m;int i,j,index;float near,aim[2],best_near=0,o,flat;aw_melee_aim_t a;trace_t tr;
    vec3_t eye,angles,forward,right,up,delta,local,lright,lup,mins,maxs,at;
    if(near_hit)*near_hit=-1;
    if(!p || p->v.movetype!=MOVETYPE_WALK)return NULL;
    AW_PlayerBlowView(p,drop,eye,angles);
    AngleVectors(angles,forward,right,up);
    flat=(float)sqrt(forward[0]*forward[0]+forward[1]*forward[1]);
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);index=(int)e->v.modelindex;
        if(e==p || e->free || !e->v.netname || index<=0 || index>=MAX_MODELS || !actor_edict(e))continue;
        m=sv.models[index];if(!m || m->type!=mod_alias)continue;
        VectorSubtract(eye,e->v.origin,delta);
        /* the distance precheck along the ground, as AW_NPCTargetReach's: the box lies within its largest extents */
        for(o=0,j=0;j<3;j++)o+=fabs(m->mins[j])>fabs(m->maxs[j])?fabs(m->mins[j]):fabs(m->maxs[j]);
        if(AW_CreatureOwnBox(e,mins,maxs)){
            for(j=0;j<3;j++)o+=fabs(mins[j])>fabs(maxs[j])?fabs(mins[j]):fabs(maxs[j]);
        }else if(large)continue;
        if(delta[0]*delta[0]+delta[1]*delta[1]>(limit+o)*(limit+o))continue;
        if(dead && dead(e))continue;                    /* a body: the blow passes it by */
        actor_aim_box(e,m,mins,maxs);
        AngleVectors(e->v.angles,local,lright,lup);
        a.eye[0]=DotProduct(delta,local);a.eye[1]=-DotProduct(delta,lright);a.eye[2]=DotProduct(delta,lup);
        a.dir[0]=DotProduct(forward,local);a.dir[1]=-DotProduct(forward,lright);a.dir[2]=DotProduct(forward,lup);
        a.feet=p->v.origin[2]+p->v.mins[2]-e->v.origin[2];a.top=p->v.origin[2]+p->v.maxs[2]-e->v.origin[2];
        a.limit=limit;a.reach=reach;a.angle_z=angle_z;
        if(large){
            float point[3];
            if(!AW_LargeMeleeColumn(&a,mins,maxs,&near,point) || (best && near>=best_near))continue;
            for(j=0;j<3;j++)at[j]=e->v.origin[j]+local[j]*point[0]-lright[j]*point[1]+lup[j]*point[2];
        }else{
            if(!AW_MeleeColumn(&a,mins,maxs,&near,aim) || (best && near>=best_near))continue;
            at[0]=eye[0];at[1]=eye[1];at[2]=e->v.origin[2]+aim[1];
            if(flat>.001f){at[0]+=forward[0]/flat*aim[0];at[1]+=forward[1]/flat*aim[0];}
        }
        tr=SV_Move(eye,vec3_origin,vec3_origin,at,MOVE_NOMONSTERS,p);
        if(tr.fraction<1 || tr.startsolid || tr.allsolid)continue;
        best=e;best_near=near;
    }
    if(best && near_hit)*near_hit=best_near;
    return best;
}
/* TREES-DEPTH-56 (HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47): the plant's aim looks with the eye's sight (aw_scenery.c
 * aw_sight): the view ray of aw_harvest_runtime.c target() passes the flora collision a solid sprite tree keeps for
 * walking (chim/chim_room.c's sight clip), so a mushroom or fungus beside the tree's picture is aimed at and picked;
 * walls, closed doors, drawn models, the ground and a collision-only wall still stop it. Each wrapper sets the sight
 * for its one call and puts the old value back when the call returns (an early return of the call included), so no
 * other trace (walking, shots, the other aims) sees it set; during the pick, a theft's witnesses (aw_crime.c, through
 * aw_harvest_theft) look with it clear, through the whole collision as before. Every harvest call of this file goes
 * through these three (tests/test_tree_sight.py). Declared here, not in a header a CHIM stage keys. */
extern int aw_sight;
static float sight_plant_aim(void){int was=aw_sight;float d;aw_sight=1;d=AW_HarvestAimDistance();aw_sight=was;return d;}
static const char *sight_plant_hint(void){
    int was=aw_sight;const char *s;aw_sight=1;s=AW_HarvestHint();aw_sight=was;return s;}
static void (*sight_theft_next)(const char *owner,const char *id,int amount);
static void sight_theft(const char *owner,const char *id,int amount){
    int was=aw_sight;aw_sight=0;if(sight_theft_next)sight_theft_next(owner,id,amount);aw_sight=was;}
static int sight_plant_use(void){
    int was=aw_sight,done;void (*theft)(const char *,const char *,int)=aw_harvest_theft;
    sight_theft_next=theft;if(theft)aw_harvest_theft=sight_theft;
    aw_sight=1;done=AW_HarvestUse();aw_sight=was;
    aw_harvest_theft=theft;return done;}
/* FOCUS-NPC-OVERRIDES-ITEM-62: the actor the use key acts on (talk, search a body), NULL when none or when an item or
 * plant is aimed at before him or inside his box (aw_activate.h): the nearest thing along the view ray wins, as in
 * OpenMW 0.51, never the nearest actor. aw_activate_last keeps the numbers for `aw_placed aim`. */
aw_activate_aim_t aw_activate_last;
static int focus_kind(void);
static edict_t *focus_actor;
edict_t *AW_ActivateActor(edict_t *p,vec3_t angles) {
    edict_t *e=AW_NPCTarget(p,angles);
    aw_activate_last.actor_near=npc_aim_near;aw_activate_last.actor_far=npc_aim_far;
    aw_activate_last.item=e?AW_InventoryAimDistance():-1;
    aw_activate_last.plant=e?sight_plant_aim():-1;
    aw_activate_last.item_first=e && AW_ActivateItemFirst(AW_ActivateNearest(aw_activate_last.item,aw_activate_last.plant),
                                                          npc_aim_near,npc_aim_far);
    /* HUD-TEXTS-OVERLAP-67: the player of this game gets the frame's ONE focus (focus_kind), the one the title and the
     * action line show, so E talks to the person shown and to nobody when a door or an item is shown */
    if(sv.active && svs.maxclients==1 && svs.clients && p==svs.clients[0].edict && cls.state==ca_connected)
        return focus_kind()==AW_FOCUS_ACTOR?focus_actor:NULL;
    return aw_activate_last.item_first?NULL:e;
}
/* HUD-TEXTS-OVERLAP-67 / FOCUS-NPC-OVERRIDES-ITEM-62: ONE focus a frame. What the view ray meets within reach, by kind (an
 * actor's box, an item or plant, a load door, a hinged door), goes to AW_FocusChoose (aw_activate_rules.c, host tested):
 * the nearest along the ray takes the focus, alone: the title and the action line (AW_SceneDraw) and the use key
 * (AW_SceneUse, and QC's aw_interact through AW_ActivateActor). A person's box no longer reaches past a nearer door or
 * item, and a door behind him is not aimed at: before, the person's name and the door's were drawn on one spot and E
 * opened the door. The scene draw asks several times a frame (name, travel, hints, speaker): computed once per host
 * frame, stamped the way Quake stamps visframe, and again only if the view turned or the actor went away. */
static int aimed_door(void);
static float door_aim=-1;                 /* where aimed_door met its door (map units from the eye), -1 none */
static int door_aim_row=-1;               /* and its row (TELEKINESIS-EFFECT-73: locked or trapped?), -1 none */
float (*aw_hinged_aim)(void);             /* aw_hinged_door.c: the aimed hinged door's distance, -1 none */
static int focus_held_kind;
/* PLANT-BOX-AIM-69: 1 when the thing of this frame's focus is the plant to pick (aw_harvest_runtime.c), not the item or
 * container (AW_PlantFirst): the use, the title and the action line go to the plant */
static int focus_plant_first;
static double focus_actor_seen;
aw_focus_aim_t aw_focus_last;             /* the numbers of the last choice, for `aw_placed aim` */
/* the ray against TARGET's whole model's box (every frame's bounds) within the reach of the talk, a wall in front ends it;
 * a person whose model stores one frame by his body's box (FOCUS-NPC-OVERRIDES-ITEM-62, actor_use_box) */
static int actor_whole_box(edict_t *p,edict_t *target,float *lo,float *hi) {
    vec3_t eye,forward,right,up,delta,local,ray,end,wmins,wmaxs;model_t *m;int index=(int)target->v.modelindex;trace_t tr;
    if(index<=0 || index>=MAX_MODELS || !(m=sv.models[index]) || m->type!=mod_alias)return 0;
    VectorAdd(p->v.origin,p->v.view_ofs,eye);eye[2]-=AW_MoveEyeDrop(p);AngleVectors(cl.viewangles,forward,right,up);
    VectorMA(eye,72,forward,end);
    /* the talk test's own trace: it stops at him (then he is in front) or at a wall or another body before his box */
    tr=SV_Move(eye,vec3_origin,vec3_origin,end,MOVE_NORMAL,p);
    if(tr.startsolid || tr.allsolid)return 0;
    VectorSubtract(eye,target->v.origin,delta);AngleVectors(target->v.angles,local,right,up);
    ray[0]=DotProduct(forward,local);ray[1]=-DotProduct(forward,right);ray[2]=DotProduct(forward,up);
    end[0]=DotProduct(delta,local);end[1]=-DotProduct(delta,right);end[2]=DotProduct(delta,up);
    actor_use_box(target,(m->flags&AW_MODEL_ONE_STORED_FRAME)?1:0,m->mins,m->maxs,wmins,wmaxs);
    return AW_RayBox(end,ray,wmins,wmaxs,lo,hi) && (tr.ent==target || *lo<tr.fraction*72);
}
/* NAMED-ACTIVATOR-FOCUS-66 (aw_inventory.c): the last placed aim is a named activator. Declared here and by its maker,
 * not in a header a CHIM stage keys. */
int AW_PlacedAimNamed(void);
static int focus_stamp=-1;                /* the host frame focus_kind last computed in (-1: compute it again) */
/* TELEKINESIS-EFFECT-73: each kind's own reach, without the effect (map units from the eye): a person or creature
 * AW_NPCTarget's, a load door aimed_door's, a hinged door aw_hinged_door.c's HD_REACH, an item, container or activator
 * the activation distance, a plant of the outdoor harvest its pick's (aw_harvest_runtime.c target) */
#define USE_ACTOR_REACH 72.0f
#define USE_DOOR_REACH 56.0f
#define USE_PLANT_REACH 72.0f
static float use_extra;                   /* the map units the player's Telekinesis adds this frame, 0 without it */
static int use_extra_frame=-1;
/* this frame's (read once a host frame: one look at the effect pool), given to the modules that aim */
static float telekinesis_extra(edict_t *p) {
    if(use_extra_frame==host_framecount)return use_extra;
    use_extra_frame=host_framecount;
    use_extra=aw_combat_effect_magnitude?AW_TelekinesisReach(aw_combat_effect_magnitude(p,AW_EFFECT_TELEKINESIS)):0;
    AW_InventoryReachExtra(use_extra);
    if(aw_hinged_reach)aw_hinged_reach(use_extra);
    return use_extra;
}
/* no game running (a load, the menu, New Game): the reach back to the use's own, read again with the next focus */
static void telekinesis_clear(void) {
    use_extra_frame=-1;
    if(!use_extra)return;
    use_extra=0;AW_InventoryReachExtra(0);
    if(aw_hinged_reach)aw_hinged_reach(0);
}
/* DBG-INTERACT-REACH-IGNORES-TELEKINESIS-75: the map units Telekinesis adds to the use's reach this frame, the focus's
 * own reading, for dbg interact (aw_interact.c use_reach): it judged a place by the reach without the effect (read on
 * v0.0.75-dev12), so it could call a target out of reach that the use key has. Declared here and by its caller, not in a
 * header a CHIM stage keys. */
float AW_SceneUseExtra(void);
float AW_SceneUseExtra(void) {
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !svs.clients[0].edict || cls.state!=ca_connected)return 0;
    return telekinesis_extra(svs.clients[0].edict);
}
/* the kind's own reach (TELEKINESIS-EFFECT-73) */
static float focus_base(int kind) {
    switch(kind){
    case AW_FOCUS_ACTOR:return USE_ACTOR_REACH;
    case AW_FOCUS_THING:return focus_plant_first?USE_PLANT_REACH:AW_ActivateDistance();
    case AW_FOCUS_DOOR:case AW_FOCUS_HINGED:return USE_DOOR_REACH;
    }
    return 0;
}
/* 1 when the load door of row I is unlocked and untrapped (its box would say neither; a row of the old links file
 * without a reference, or no door state in this build: taken as such) */
static int door_open_way(int i) {
    return i<0 || i>=count || !links[i].reference || !aw_door_focus || !aw_door_focus(links[i].reference,NULL);
}
static int focus_kind(void) {
    static int cached_count;static edict_t *cached_player,*cached_edicts;static vec3_t cached_angles;static float cached_extra;
    edict_t *p,*e;aw_focus_aim_t aim;float extra;
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !svs.clients[0].edict || cls.state!=ca_connected){
        focus_held_kind=AW_FOCUS_NONE;focus_actor=NULL;focus_plant_first=0;telekinesis_clear();return AW_FOCUS_NONE;}
    p=svs.clients[0].edict;
    extra=telekinesis_extra(p);
    /* same frame, player, view, Telekinesis and edict table (a scene load replaces it) */
    if(focus_stamp==host_framecount && cached_player==p && cached_edicts==sv.edicts && cached_count==sv.num_edicts &&
       VectorCompare(cached_angles,cl.viewangles) && cached_extra==extra && (!focus_actor || !focus_actor->free))
        return focus_held_kind;
    e=AW_NPCTarget(p,cl.viewangles);aim.actor_near=npc_aim_near;aim.actor_far=npc_aim_far;
    /* TELEKINESIS-EFFECT-73: none within his own reach: a person or creature farther, within the longer one, is met too:
     * the ray meets him first, and then nothing has the focus (below) */
    if(!e && extra>0){
        e=AW_NPCTargetReach(p,cl.viewangles,USE_ACTOR_REACH+extra);aim.actor_near=npc_aim_near;aim.actor_far=npc_aim_far;}
    /* the hold: the actor of the frame before whose drawn frame's box the ray just slipped out of (his animation moves
     * it) stays aimed for a moment while the ray still meets his whole model's box */
    if(e)focus_actor_seen=realtime;
    else if(focus_actor && focus_held_kind==AW_FOCUS_ACTOR && cached_edicts==sv.edicts && !focus_actor->free &&
            realtime>focus_actor_seen && realtime-focus_actor_seen<AW_FOCUS_HOLD_SECONDS &&
            actor_whole_box(p,focus_actor,&aim.actor_near,&aim.actor_far))
        e=focus_actor;
    if(!e)aim.actor_near=aim.actor_far=-1;
    aim.door=aimed_door()>=0?door_aim:-1;
    aim.hinged=aw_hinged_aim?aw_hinged_aim():-1;
    /* PLANT-BOX-AIM-69: the item or container and the plant to pick, the nearer of them (AW_PlantFirst: a plant met
     * inside a container's measured box is in it and wins too); a person or a door the ray meets inside the measured
     * box of the container aimed at stands in it, so the box gives way (AW_PlacedAimHolds: a bush's box reaches past
     * the person beside it) */
    {float item=AW_InventoryAimDistance(),plant=sight_plant_aim();
     focus_plant_first=AW_PlantFirst(item,plant,plant>=0 && item>=0 && AW_PlacedAimHolds(plant));
     aim.thing=focus_plant_first?plant:item;
     if(!focus_plant_first && item>=0 && ((aim.actor_far>=0 && AW_PlacedAimHolds(aim.actor_near)) ||
                                          (aim.door>=0 && AW_PlacedAimHolds(aim.door)) ||
                                          (aim.hinged>=0 && AW_PlacedAimHolds(aim.hinged))))
         aim.thing=-1;
     /* NAMED-ACTIVATOR-FOCUS-66: a named activator (a sign, a shrine, a banner, a bed) takes part as a thing, but one the
      * ray meets inside a person's box and not before it stands behind or beside his body: the person keeps the focus
      * (the priest before his shrine, the trader before his banner) */
     aim.thing=AW_FocusThingBesideActor(aim.thing,!focus_plant_first && AW_PlacedAimNamed(),aim.actor_near,aim.actor_far);}
    focus_held_kind=AW_FocusChoose(&aim,focus_held_kind);
    /* TELEKINESIS-EFFECT-73: past its own reach a person or creature, or a load door unlocked and untrapped, is no focus,
     * and nothing behind it is (OpenMW 0.53 worldimp.cpp 938-943): the modules that aim have their own reach again for
     * the rest of this frame, so no title, prompt or use reaches the item or door behind it (anything within that reach
     * would have been nearer, and the focus) */
    if(extra>0)focus_held_kind=AW_FocusTelekinesis(focus_held_kind,AW_FocusDistance(&aim,focus_held_kind),
                                                  focus_base(focus_held_kind),door_open_way(door_aim_row));
    if(extra>0 && focus_held_kind==AW_FOCUS_NONE){AW_InventoryReachExtra(0);if(aw_hinged_reach)aw_hinged_reach(0);}
    focus_actor=focus_held_kind==AW_FOCUS_ACTOR?e:NULL;aw_focus_last=aim;
    focus_stamp=host_framecount;cached_player=p;cached_edicts=sv.edicts;cached_count=sv.num_edicts;cached_extra=extra;
    VectorCopy(cl.viewangles,cached_angles);
    return focus_held_kind;
}
/* DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74 (aw_tpplaces.c, dbg tp id's standing spot): the frame's ONE focus
 * (focus_kind) as the use key would find it with the player standing at ORIGIN and looking along ANGLES (pitch, yaw):
 * its kind (AW_FOCUS_*), -1 when none can be read now (no game, the client not connected). *REFERENCE the placement it
 * holds (the aimed placed row of an item, plant, container or named activator; the load door's or the hinged door's),
 * *ACTOR the person or creature. A fresh look: no hold of the frame before (AW_FocusChoose's previous kind, the actor's
 * hold). The player's origin, both views (the server's v_angle, which the placed rows are aimed by; the client's
 * viewangles, which the actors and doors are) and the frame's focus are put back as they were, and the next ask
 * computes it again from where he stands; meanwhile the placed rows stay those read for where he stands
 * (AW_PlacedFocusPin). A debug aid: nothing of the game's state is written. Declared here and by its caller, not in a
 * header a CHIM stage keys. */
unsigned AW_PlacedAimReference(void);    /* aw_inventory.c: the aimed placed row's reference */
void AW_PlacedFocusPin(int on);          /* aw_inventory.c: the focus table kept as read for where he stands */
int AW_SceneFocusFrom(const float *origin,const float *angles,unsigned *reference,edict_t **actor);
int AW_SceneFocusFrom(const float *origin,const float *angles,unsigned *reference,edict_t **actor) {
    edict_t *p,*held_actor;vec3_t was_origin,was_v_angle,was_view;int kind,held_kind,held_plant;double held_seen;
    aw_focus_aim_t held_last;unsigned r=0;
    if(reference)*reference=0;
    if(actor)*actor=NULL;
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !(p=svs.clients[0].edict) || cls.state!=ca_connected)return -1;
    VectorCopy(p->v.origin,was_origin);VectorCopy(p->v.v_angle,was_v_angle);VectorCopy(cl.viewangles,was_view);
    held_kind=focus_held_kind;held_actor=focus_actor;held_plant=focus_plant_first;held_seen=focus_actor_seen;
    held_last=aw_focus_last;
    AW_PlacedFocusPin(1);        /* the rows of where he stands, not of a spot past an outdoor cell's edge */
    VectorCopy(origin,p->v.origin);
    p->v.v_angle[0]=cl.viewangles[0]=angles[0];p->v.v_angle[1]=cl.viewangles[1]=angles[1];p->v.v_angle[2]=cl.viewangles[2]=0;
    focus_held_kind=AW_FOCUS_NONE;focus_actor=NULL;focus_stamp=-1;
    kind=focus_kind();
    if(kind==AW_FOCUS_ACTOR){if(actor)*actor=focus_actor;}
    else if(kind==AW_FOCUS_THING)r=AW_PlacedAimReference();
    else if(kind==AW_FOCUS_DOOR)AW_SceneAimedLoadDoor(&r,NULL,NULL,0);
    else if(kind==AW_FOCUS_HINGED)AW_HingedDoorAimed(&r,NULL,NULL,0,NULL,NULL,NULL);
    if(reference)*reference=r;
    VectorCopy(was_origin,p->v.origin);VectorCopy(was_v_angle,p->v.v_angle);VectorCopy(was_view,cl.viewangles);
    AW_PlacedFocusPin(0);
    focus_held_kind=held_kind;focus_actor=held_actor;focus_plant_first=held_plant;focus_actor_seen=held_seen;
    aw_focus_last=held_last;focus_stamp=-1;
    return kind;
}
/* the person under the crosshair when he has the focus (the use key would talk to him), else NULL */
static edict_t *npc_target(void) {return focus_kind()==AW_FOCUS_ACTOR?focus_actor:NULL;}
int AW_SceneFocusKind(void) {return focus_kind();}
/* 1 when a person is under the crosshair within reach (the use key would talk to him) */
int AW_SceneNpcAimed(void) {return npc_target()!=NULL;}
const char *AW_SceneTargetName(void) {
    edict_t *driver;
    if(!target_names.value || key_dest!=key_game || pending || AW_PlayerDead() || AW_CharacterActive() ||
       AW_ReaderActive() || AW_IntroPromptActive())return NULL;
    driver=travel_target();if(driver)return pr_strings+driver->v.netname;
    {const char *npc=npc_hint(),*item;
     /* OPENING-REGRESSION-64: a person's name shows over the talk prompt from the census office on (the clerk's
      * "Talk" had no name); before it, and for objects until the papers, the opening shows none, as before */
     if(aw_story.stage!=AW_STAGE_DEMO && aw_story.stage<AW_STAGE_OFFICE)return NULL;
     if(aw_story.stage!=AW_STAGE_DEMO && aw_story.stage<AW_STAGE_PAPERS){
         /* during the registration a line in the speech box names its speaker already */
         return npc && !AW_UIVoiceAimOnly()?npc:NULL;
     }
     if(npc)return npc;
     /* HUD-TEXTS-OVERLAP-67: an item's or plant's name never beside a door that has the frame's focus */
     {int kind=focus_kind();if(kind==AW_FOCUS_DOOR || kind==AW_FOCUS_HINGED)return NULL;}
     item=focus_plant_first?NULL:AW_InventoryHint();return item?item:sight_plant_hint();}   /* PLANT-BOX-AIM-69 */
}
const char *AW_SceneWorldModel(const char *name) {
    FILE *f=NULL;const char *region;
    region=AW_RegionWorldModel(name,intro_docks_variant.value==2 && aw_story.stage>=AW_STAGE_SHIP && aw_story.stage<=AW_STAGE_OFFICE);
    if(region)return region;
    if(!strcmp(name,"seyda") && intro_docks_variant.value==2 &&
       aw_story.stage>=AW_STAGE_SHIP && aw_story.stage<=AW_STAGE_OFFICE){
        static char docks[AW_MAP_PATH_SIZE];
        AW_MapPath("intro_docks",docks,sizeof(docks));
        if(COM_FOpenFile(docks,&f)>=0 && f){fclose(f);return docks;}
        if(f)fclose(f);
        Con_Printf("Intro docks variant missing; retaining full exterior.\n");
    }
    return NULL;
}
/* the test rooms count as rooms: the torch room, the light test corridor and the stats gym (STATS-GYM-73, aw_gym.h) */
const char *AW_SceneLoadTarget(void) {return pending?next.target:NULL;}   /* quakedef.h */
int AW_Interior(void) {return sv.active && (!strcmp(sv.name,"torchtest") || !strcmp(sv.name,"lighttest") || !strcmp(sv.name,"gym") || (AW_MapId(sv.name)>=0 && AW_TownFind(sv.name)<0 && AW_TerrainId(sv.name)<0));}
/* ENGINE-SCENE-NAME-BOUND-35: map names go into 16-byte fields; copy bounded. */
static void copy_name(char *out,size_t size,const char *in){Q_strcpy_bounded(out,in,size);}
static int map_valid(const char *name) {return AW_MapId(name)>=0;}
/* DOOR-PRISON-MARKER-65 (aw_crime.c sets it): 1 when a bank row's reference is a prison marker, never a door to use;
 * NULL in fixtures without the crime layer */
int (*aw_door_is_marker)(unsigned long ref);
static void read_links_for(const char *map) {
    FILE *f=NULL;char line[384],extra,path[64];aw_scene_link_t r;int n,i,version;
    if(!map_valid(map))return;
    if(loaded && !strcmp(links_map,map))return;
    copy_name(links_map,sizeof(links_map),map);loaded=1;count=0;
    sprintf(path,"doors-%s.txt",map);
    COM_FOpenFile(path,&f);
    if(!f){sprintf(path,"scene-doors-%s.txt",map);COM_FOpenFile(path,&f);}
    if(!f && AW_MapId(map)<AW_MAP_COUNT && !AW_TownFlag(map,AW_TOWN_OWN_DOORS))COM_FOpenFile("scene-doors.txt",&f);
    if(f) {
        if(!fgets(line,sizeof(line),f)){fclose(f);return;}
        version=!strcmp(line,"AWD3\n")?3:!strcmp(line,"AWD2\n")?2:!strcmp(line,"AWD1\n")?1:0;
        if(!version){fclose(f);return;}
        while(count<AW_SCENE_LINKS && fgets(line,sizeof(line),f)) {
            memset(&r,0,sizeof(r));
            if(version==3)n=Q_sscanf(line,"%15s %15s %u %f %f %f %f %f %f %f %f %f %f %95[^\r\n]",r.source,r.target,&r.reference,
                &r.mins[0],&r.mins[1],&r.mins[2],&r.maxs[0],&r.maxs[1],&r.maxs[2],
                &r.arrival[0],&r.arrival[1],&r.arrival[2],&r.yaw,r.label);
            else n=Q_sscanf(line,version==2?"%15s %15s %f %f %f %f %f %f %f %f %f %f %95[^\r\n]":"%15s %15s %f %f %f %f %f %f %f %f %f %f %c",r.source,r.target,
                &r.mins[0],&r.mins[1],&r.mins[2],&r.maxs[0],&r.maxs[1],&r.maxs[2],
                &r.arrival[0],&r.arrival[1],&r.arrival[2],&r.yaw,version==2?r.label:&extra);
            if(n!=(version==3?14:version==2?13:12) || !map_valid(r.source) ||
                (!map_valid(r.target) && !(version>=2 && !strcmp(r.target,"-"))))continue;
            if(version>=2){for(i=0;r.label[i];i++)if((unsigned char)r.label[i]<32)break;if(r.label[i])continue;}
            for(i=0;i<3;i++)if(!(fabs(r.mins[i])<32768 && fabs(r.maxs[i])<32768 &&
                r.maxs[i]>=r.mins[i] && r.maxs[i]-r.mins[i]<=256 && fabs(r.arrival[i])<32768))break;
            if(i!=3 || !(r.yaw>=0 && r.yaw<360))continue;
            if(version==3 && aw_door_is_marker && aw_door_is_marker(r.reference)){
                Con_DPrintf("Door bank %s: reference %u is a prison marker, not a door\n",path,r.reference);continue;
            }
            r.bounds=1;links[count++]=r;
        }
        fclose(f);return;
    }
    if(AW_TownFlag(map,AW_TOWN_OWN_DOORS) || AW_MapId(map)>=AW_MAP_COUNT)return;
    if(COM_FOpenFile("scene-links.txt",&f)<0 || !f)return;
    while(count<AW_SCENE_LINKS && fgets(line,sizeof(line),f)) {
        memset(&r,0,sizeof(r));
        n=Q_sscanf(line,"%15s %15s %f %f %f %f %f %f %f %c",r.source,r.target,
            &r.point[0],&r.point[1],&r.point[2],&r.arrival[0],&r.arrival[1],&r.arrival[2],&r.yaw,&extra);
        if(n!=9 || !map_valid(r.source) || !map_valid(r.target))continue;
        for(i=0;i<3;i++)if(!(fabs(r.point[i])<32768 && fabs(r.arrival[i])<32768))break;
        if(i!=3 || !(r.yaw>=0 && r.yaw<360))continue;
        links[count++]=r;
    }
    fclose(f);
}
void (*aw_scene_followers)(edict_t *player,int leave);   /* aw_mwhost.c (v0.0.62): the followers through a door */
static int no_followers;
/* DAGOTH-UR-CAVERN-VANISHES-72: the loaded place belongs to the last game. A game reset in play ('dbg aw hors' and
 * 'dbg aw hors 0' run New Game's reset, aw_loadfail.c game_reset) empties the world change list, the actor records and
 * the scripts while the place the player stands in is still loaded; the load that follows used to run that place's
 * unload capture (AW_SaveLeave) into the emptied lists, so the last game's actors came back in the new one: a fight's
 * dead (Dagoth Ur's first form killed in the Facility Cavern) got a dead row, was laid down as a body on the next
 * arrival there, his OnDeath branch ran again and disabled him after his greeting. Set by the scene's reset
 * (AW_SceneLoadReset) while a place is loaded; the next load_scene leaves that place without its capture and without
 * followers, and says so; every arrival (AW_SceneSpawn) clears it. A New Game from the main menu disconnects first. */
static int place_of_last_game;
unsigned long aw_scene_last_game_leaves;   /* the loads that left the last game's place uncaptured (dbg readout, tests) */
/* A load that fails (HEART-CHAMBER-LOAD-HANG-62): the place the player left, taken when the load starts, so a
 * failed load (Host_Error, Host_EndGame, a map that does not spawn) brings the player back there, game running,
 * and a message box says why, with OK (stay) and Load Game. kind: 0 door, 1 debug teleport, 2 script. */
#define AW_LOAD_DOOR 0
#define AW_LOAD_TELEPORT 1
#define AW_LOAD_SCRIPT 2
static struct {
    int valid,kind,movetype;char map[16];vec3_t origin,angles;float health;
} load_from;
static int tp_cmd;              /* a dbg tp / aw_scene console command is running */
/* DBG-TP-DURING-LOAD-66: a dbg tp (aw_teleport) or dbg scene (aw_scene) typed while a load still runs (the scene's
 * load pending, or the client not yet in play) was lost. load_scene returns at once while a load is pending and
 * map_teleport refuses, so a town name (balmora) fell through to the town route and did nothing, a place of
 * teleport-names.txt (aldruhn) said "no map on this disk holds that point", and a room (arenapit) printed its name
 * and stayed where it was. Typed in the middle of a load, it is now held (one command; a newer one replaces it, said)
 * and runs once that load has arrived and the player is in play (AW_SceneTick); a failed load or New Game drops it,
 * said. Held: the command and its arguments, each quoted, as Cbuf runs it. */
#define TP_HELD_SIZE 160
static char tp_held[TP_HELD_SIZE];
static int tp_loading(void) {
    return sv.active && (pending || cls.state!=ca_connected || cls.signon!=SIGNONS);
}
/* 1 when COMMAND (its arguments are the console's) was held or refused because a load runs; 0: run it now */
static int tp_hold(const char *command) {
    char line[TP_HELD_SIZE];int i,used;
    if(!tp_loading())return 0;
    used=snprintf(line,sizeof(line),"%s",command);
    for(i=1;i<Cmd_Argc() && used>0 && used<(int)sizeof(line);i++){
        const char *a=Cmd_Argv(i);
        if(strpbrk(a,"\";\r\n")){used=-1;break;}   /* nothing that could end the quoted argument or the line */
        used+=snprintf(line+used,sizeof(line)-used," \"%s\"",a);
    }
    if(used<=0 || used>=(int)sizeof(line)){
        Con_Printf("dbg tp: a load is in progress; try again when it has arrived.\n");return 1;
    }
    if(tp_held[0])Con_Printf("dbg tp: %s replaces the held %s.\n",line,tp_held);
    else Con_Printf("dbg tp: a load is in progress (%s); %s runs when it has arrived.\n",pending?next.target:sv.name,line);
    memcpy(tp_held,line,(size_t)used+1);return 1;
}
/* each frame (AW_SceneTick): a held dbg tp runs once the load has arrived and the player is in play */
static void tp_held_tick(void) {
    char line[TP_HELD_SIZE+2];
    if(!tp_held[0] || tp_loading())return;
    if(!sv.active)Con_Printf("dbg tp: the held %s is dropped: no game is running.\n",tp_held);
    else{
        Con_Printf("dbg tp: the load has arrived; %s runs now.\n",tp_held);
        snprintf(line,sizeof(line),"%s\n",tp_held);Cbuf_AddText(line);
    }
    tp_held[0]=0;
}
static void tp_held_drop(const char *why) {
    if(tp_held[0])Con_Printf("dbg tp: the held %s is dropped: %s.\n",tp_held,why);
    tp_held[0]=0;
}
static int load_recovering;     /* the way back is loading */
static int load_box_wanted;     /* 1: the OK box, 2: the load menu (no place to stay); aw_loadfail.c shows it */
static char load_reason[160];
/* SCENE-LOAD-FAIL-FALLBACK-67 / DBG-TP-NOT-FOUND-BOX-67: ONE CATCHER for every way into a place. Every scene load
 * passes load_scene (dbg tp, doors and load doors, travel, a script's Position / PositionCell / Activate, a region
 * crossing, dbg cam recall, the door roulette) and every map load passes Host_Map_f (AW_SceneMapBegin). A refusal
 * before anything is left, and a load that fails after it (Host_Error, Host_EndGame, a map that does not spawn, a
 * broken map file, not enough memory, a load that does not finish), end here: the console gets one debug block
 * (aw_loaderr.c AW_LoadErrConsole), the player stays or is put back where he was, and the game's own message box
 * says what went wrong with one OK button (aw_loadfail.c). With no place to stay the load menu names the error.
 * lerr: the error the box shows (the first failure of the load); lcause: what the map load in flight noted
 * (AW_SceneLoadNote: a broken file, the memory, a missing file, the time limit); map_loading: Host_Map_f started a
 * map that has not spawned yet. */
static aw_loaderr_t lerr,lcause;
static int map_loading;
static char map_loading_name[AW_LOADERR_MAP];
static char via_next[96],load_via[96];   /* how the next / the running load started (the console block's command) */
/* aw_loadfail.c: the check before anything is left (the map file's header and the memory its world needs), and the
 * machine's free Fast (0) or Chip (1) RAM in bytes; NULL in the host fixtures: no check, not known. */
int (*aw_load_precheck)(const char *map,aw_loaderr_t *e);
long (*aw_load_memory_free)(int chip);
/* MEMORY-EMERGENCY-PURGE-64 (the maintainer, 2026-11-10 and 2026-11-24: an emergency clean-up when memory fills, then
 * the box and the way back to where the player came in): aw_loadfail.c's emergency purge, asked once a scene load has
 * failed for lack of memory, before the way back: every re-makeable cache given back with one console line of figures;
 * the bytes it gave back, -1 while it is switched off (dbg mempurge off); NULL in the host fixtures that do not set it
 * (no purge, no retry). aw_scene_purge_test: dbg mempurge test forced this shortage, which the retry cures (taken once).
 * mem_retry: the load in flight is that one retry. The counts for dbg mempurge. */
long (*aw_scene_memory_purge)(const char *map);
int aw_scene_purge_test,aw_scene_mem_retries,aw_scene_mem_retry_loads;
static int mem_retry;
static void load_from_capture(edict_t *p,int kind) {
    if(load_recovering || !p || !sv.active || !map_valid(sv.name)){if(!load_recovering)load_from.valid=0;return;}
    load_from.valid=1;load_from.kind=kind;copy_name(load_from.map,sizeof(load_from.map),sv.name);
    VectorCopy(p->v.origin,load_from.origin);VectorCopy(p->v.v_angle,load_from.angles);
    load_from.movetype=(int)p->v.movetype;load_from.health=p->v.health;
}
/* The dbg tp / dbg scene command as typed (the console routes dbg tp to aw_teleport, dbg scene to aw_scene). */
static void typed_command(char *out,int size) {
    int i,used;const char *name=Cmd_Argv(0);
    used=snprintf(out,size,"%s",!strcmp(name,"aw_teleport")?"dbg tp":!strcmp(name,"aw_scene")?"dbg scene":
                  !strcmp(name,"aw_dbgrecall")?"dbg recall":name);
    for(i=1;i<Cmd_Argc() && used>0 && used<size;i++)used+=snprintf(out+used,size-used," %s",Cmd_Argv(i));
}
/* The place's name the HUD shows (the map's worldspawn message, as %Cell: the part after the last "/"). */
static void place_name(char *out,int size) {
    const char *slash=strrchr(cl.levelname,'/');
    copy_name(out,size,slash?slash+1+(slash[1]==' '):cl.levelname);
}
/* LF5-BOX-DESTINATION-MAP-NAME-68: the place's name a map FILE gives (its worldspawn's message, the part after the last
 * "/" as place_name above takes it), for a load that names only the map (a saved game, a start, a typed map, the game
 * code's changelevel): the box then says "Balmora", not the file's "balmora". The rule between the markers reads only
 * the entity text: tests/test_load_place_name.py compiles it on its own. 0 (OUT "") without a message. */
/* AW-PLACE-TITLE-RULE-BEGIN */
static int worldspawn_place(const char *text,char *out,int size){
    const char *end=strchr(text,'}'),*p=text,*q,*s,*slash;int n;
    if(size<1)return 0;
    out[0]=0;
    if(!end)return 0;
    while((p=strstr(p,"\"message\""))!=NULL && p<end){
        p+=9;
        while(*p==' ' || *p=='\t')p++;
        if(*p!='"')continue;
        q=strchr(++p,'"');
        if(!q || q>end)return 0;
        for(slash=NULL,s=p;s<q;s++)if(*s=='/')slash=s;
        if(slash)p=slash+1+(slash[1]==' ');
        n=(int)(q-p);
        if(n<=0)return 0;
        if(n>=size)n=size-1;
        memcpy(out,p,n);out[n]=0;
        return 1;
    }
    return 0;
}
/* AW-PLACE-TITLE-RULE-END */
static int map_place(const char *map,char *out,int size){
    static char text[1024];char path[MAX_QPATH+24];FILE *f=NULL;unsigned char h[12];long base,at,len;int n=0;
    if(size>0)out[0]=0;
    if(!map || !*map || !map_valid(map) || AW_SceneMapSize(map,path,sizeof(path))<124)return 0;
    if(COM_FOpenFile(path,&f)<0 || !f)return 0;
    base=ftell(f);
    if(fread(h,1,12,f)==12){
        at=(long)h[4]|((long)h[5]<<8)|((long)h[6]<<16)|((long)h[7]<<24);
        len=(long)h[8]|((long)h[9]<<8)|((long)h[10]<<16)|((long)h[11]<<24);
        if(at>=124 && len>0 && !fseek(f,base+at,SEEK_SET))
            n=(int)fread(text,1,len<(long)sizeof(text)-1?(size_t)len:sizeof(text)-1,f);
    }
    fclose(f);text[n<0?0:n]=0;
    return worldspawn_place(text,out,size);
}
/* Where the player is now, into E (here_*). */
static void error_here(aw_loaderr_t *e) {
    edict_t *p=sv.active && svs.clients?svs.clients[0].edict:NULL;
    e->here_ok=0;e->here_map[0]=e->here_place[0]=0;
    if(!p || !sv.active)return;
    copy_name(e->here_map,sizeof(e->here_map),sv.name);place_name(e->here_place,sizeof(e->here_place));
    VectorCopy(p->v.origin,e->here);e->here_ok=1;
}
/* A fresh record of KIND for MAP (its place's name PLACE): the command, the free memory. */
static void error_begin(aw_loaderr_t *e,int kind,const char *map,const char *place) {
    memset(e,0,sizeof(*e));e->kind=kind;e->lump=-1;e->offset=-1;e->file_bytes=-1;e->fast_free=e->chip_free=-1;
    copy_name(e->map,sizeof(e->map),map?map:"");copy_name(e->place,sizeof(e->place),place?place:"");
    if(load_via[0])copy_name(e->command,sizeof(e->command),load_via);
    if(aw_load_memory_free){e->fast_free=aw_load_memory_free(0);e->chip_free=aw_load_memory_free(1);}
}
/* The cause fields of S into D (the kind, the file, the bad lump, the memory, the engine's message). */
static void error_cause(aw_loaderr_t *d,const aw_loaderr_t *s) {
    d->kind=s->kind;copy_name(d->file,sizeof(d->file),s->file);d->file_bytes=s->file_bytes;
    d->broken=s->broken;d->lump=s->lump;d->offset=s->offset;d->need=s->need;d->have=s->have;
    copy_name(d->arena,sizeof(d->arena),s->arena);copy_name(d->detail,sizeof(d->detail),s->detail);
}
/* The console's debug block for the error (one per failure). It is a line to act on: console.c sets the hook to print
 * it at every level of the console stream (DEBUG-TEXT-STREAM-SWITCH-73). Host_Error's own line (host.c, a plain print)
 * the stream drops when off or silent: console.c's second hook prints it again then, once (AW_SceneHostError). */
void (*aw_scene_error_console)(const char *block);
void (*aw_scene_host_error_line)(const char *why);
static void error_print(const aw_loaderr_t *e) {
    char block[1536];
    if(!AW_LoadErrConsole(e,block,sizeof(block)))return;
    if(aw_scene_error_console)aw_scene_error_console(block);else Con_Printf("%s",block);
}
/* A refusal before anything is left: the console block, the box in the next game frame; the player stays. */
static void refusal_show(void) {
    lerr.way=AW_WAY_NONE;error_here(&lerr);error_print(&lerr);load_box_wanted=1;
}
/* A dbg tp refusal (one path for every form): KIND for what was typed or asked (MAP, its place's name PLACE; POINT the
 * original x y of a coordinate teleport). The console line that said it stays; the player is unchanged. */
static void tp_refused(int kind,const char *map,const char *place,const float *point,const char *detail) {
    char typed[96];
    typed_command(typed,sizeof(typed));
    copy_name(load_via,sizeof(load_via),typed);
    error_begin(&lerr,kind,map,place);
    if(point){lerr.x=point[0];lerr.y=point[1];}
    if(detail)copy_name(lerr.detail,sizeof(lerr.detail),detail);
    refusal_show();load_via[0]=0;
}
/* A dbg tp list row whose place this image does not hold (aw_tpplaces.c chosen, AW_TP_ABSENT,
 * DBG-TP-ALL-NAMED-PLACES-68): the same refusal as a place this build leaves out; the player stays. */
void AW_SceneTpAbsent(const char *place);
void AW_SceneTpAbsent(const char *place) {
    tp_refused(AW_LOADERR_NOT_ON_DISK,place?place:"","",NULL,"not in this build yet: this image does not hold its cells");
}
/* Host_Map_f (host_cmd.c), once a map load starts, the refusals passed: in flight until the spawn (AW_SceneSpawn). */
void AW_SceneMapBegin(const char *name) {
    map_loading=1;copy_name(map_loading_name,sizeof(map_loading_name),name?name:"");memset(&lcause,0,sizeof(lcause));
    /* a map no scene load started: a saved game, a start, a typed map */
    if(!pending)snprintf(load_via,sizeof(load_via),"map %s (a saved game, a start or a typed map)",map_loading_name);
}
int AW_SceneLoadInFlight(void){return pending || map_loading;}
/* DBG-INTERACT-FIND-LADDER-75: how the last load started ("door 182002", "script Position", "region crossing", ...;
 * "" none yet), for aw_interact.c: a load door is proven used by its own load, not by a load */
const char *AW_SceneLoadVia(void);
const char *AW_SceneLoadVia(void){return load_via;}
/* What the map load in flight met (aw_loadfail.c: the memory, a broken file, the time limit; Host_Map_f: the map not
 * found or not spawned); the first one counts. */
void AW_SceneLoadNote(const aw_loaderr_t *e) {
    if(!e || lcause.kind || !AW_SceneLoadInFlight())return;
    error_cause(&lcause,e);
}
/* The engine's message (Host_Error) as the kind when nothing more exact was noted. */
static void cause_from_message(aw_loaderr_t *e,const char *why) {
    if(lcause.kind){error_cause(e,&lcause);return;}
    e->kind=AW_LOADERR_ERROR;
    if(why && strstr(why,"forced load failure"))copy_name(e->detail,sizeof(e->detail),"forced failure (dbg loadfail)");
    else{
        if(why && (strstr(why," not found") || strstr(why,"missing")))e->kind=AW_LOADERR_MISSING_FILE;
        copy_name(e->detail,sizeof(e->detail),why?why:"");
    }
}
const char *AW_SceneLoadBoxText(void) {
    static char text[1024];
    AW_LoadErrBox(&lerr,text,sizeof(text));
    return text;
}
const char *AW_SceneLoadNoticeText(void) {
    static char text[80];
    AW_LoadErrNotice(&lerr,text,sizeof(text));
    return text;
}
/* AW-RECOVER: NO ERROR IN PLAY ENDS THE GAME (the maintainer, 2026-11-17, SCENE-LOAD-FAIL-FALLBACK-67). Every
 * Host_Error in play (host.c, AW_SceneHostError below), every load that fails (AW_SceneLoadFailed) and an allocation
 * that fails in play (aw_loadfail.c) go down one chain until the player is in play again, each step only when the one
 * before it failed:
 *   1 the map loaded again at the last good position (where he stood; for a failed load, where it started),
 *   2 the newest autosave (aw_save.c through aw_scene_autosave_load, which aw_loadfail.c binds),
 *   3 the previous map, at the last good position he had there,
 * and only when all three fail, the load menu. The same error again within a minute of a recovery in the same map
 * starts at the step after the one that recovered (a place that fails every time is not loaded for good). The box
 * says what happened and where he is now; the console, and DEBUG.TXT with it (its copy), gets one line per step and
 * the error's block. Each error is counted (aw_remote.c's state file: errors, errors_forced): the engine smoke fails a
 * run with an error a test aid did not force, so causes are still found and fixed. */
typedef struct {int valid,movetype;char map[16];vec3_t origin,angles;float health;} spot_t;
static spot_t play_spot,prev_spot;   /* the last good position in play, and the last one in the map before it */
static int play_now;                 /* the player is in play (a frame of play since the map arrived; 0 at the menus) */
static int recover_step;             /* the step whose load runs now: 0 none, 1, 2 or 3 */
static struct {int step;char map[16];double at;} recovered;   /* the last recovery that arrived: step, map, time */
int aw_scene_errors,aw_scene_errors_forced,aw_scene_error_forced;
int (*aw_scene_autosave_load)(char *label,int size);
void (*aw_scene_save_drop)(void);
/* Each frame of play (AW_SceneTick): the last good position; a new map keeps the last one of the map before. */
static void play_spot_take(edict_t *p) {
    if(!map_valid(sv.name))return;
    if(play_spot.valid && strcmp(play_spot.map,sv.name))prev_spot=play_spot;
    play_spot.valid=1;play_now=1;copy_name(play_spot.map,sizeof(play_spot.map),sv.name);
    VectorCopy(p->v.origin,play_spot.origin);VectorCopy(p->v.v_angle,play_spot.angles);
    play_spot.movetype=(int)p->v.movetype;play_spot.health=p->v.health;
}
int AW_SceneInPlay(void){return play_now && play_spot.valid && !AW_SceneLoadInFlight() && !recover_step;}
/* an error the chain takes: counted, apart when a test aid forced it (dbg loadfail, dbg hosterror) */
static void error_count(const char *why) {
    if(aw_scene_error_forced || (why && strstr(why,"forced")))aw_scene_errors_forced++;else aw_scene_errors++;
    aw_scene_error_forced=0;
}
/* A load of S's map with the player put at S's position and view (steps 1 and 3; the scene's own way back). */
static void recover_load_spot(const spot_t *s) {
    char command[32];
    load_from.valid=1;load_from.kind=AW_LOAD_SCRIPT;copy_name(load_from.map,sizeof(load_from.map),s->map);
    VectorCopy(s->origin,load_from.origin);VectorCopy(s->angles,load_from.angles);
    load_from.movetype=s->movetype;load_from.health=s->health;
    memset(&next,0,sizeof(next));copy_name(next.target,sizeof(next.target),s->map);
    VectorCopy(s->origin,next.arrival);next.yaw=s->angles[1];
    map_jump=3;region_crossing=0;crossing_movetype=s->movetype;health=s->health;
    shroompicker_view=0;load_recovering=1;pending=1;started=Sys_FloatTime();
    sprintf(command,"map %s\n",s->map);Cbuf_InsertText(command);
}
/* The chain from step FROM on (SPOT: the last good position for step 1). The first error stays the box's. */
static void recover_from(int from,const spot_t *spot) {
    char label[32];
    mem_retry=0;   /* MEMORY-EMERGENCY-PURGE-64: the chain's loads are never the purge's retry */
    if(from<=1 && spot && spot->valid){
        recover_step=1;lerr.way=AW_WAY_BACK;copy_name(lerr.back_map,sizeof(lerr.back_map),spot->map);
        Con_Printf("Recovery 1 of 3: %s again at %ld %ld %ld, the last good position.\n",spot->map,(long)spot->origin[0],
            (long)spot->origin[1],(long)spot->origin[2]);
        recover_load_spot(spot);return;
    }
    /* from here no scene load stays pending: the autosave's load is a saved game's (aw_save.c) */
    pending=region_crossing=map_jump=0;load_recovering=0;load_from.valid=0;AW_StreamTransitionReady();
    if(from<=2){
        label[0]=0;
        if(aw_scene_autosave_load && aw_scene_autosave_load(label,sizeof(label))){
            recover_step=2;lerr.way=AW_WAY_AUTOSAVE;copy_name(lerr.save_label,sizeof(lerr.save_label),label);
            Con_Printf("Recovery 2 of 3: the last autosave (%s).\n",label);
            return;
        }
        Con_Printf("Recovery 2 of 3: no autosave to load.\n");
    }
    if(from<=3 && prev_spot.valid && strcmp(prev_spot.map,lerr.map) && strcmp(prev_spot.map,lerr.from_map)){
        recover_step=3;lerr.way=AW_WAY_PREVIOUS;copy_name(lerr.previous_map,sizeof(lerr.previous_map),prev_spot.map);
        Con_Printf("Recovery 3 of 3: the previous map, %s, at %ld %ld %ld.\n",prev_spot.map,(long)prev_spot.origin[0],
            (long)prev_spot.origin[1],(long)prev_spot.origin[2]);
        recover_load_spot(&prev_spot);return;
    }
    /* nothing left: the load menu, a saved game the way on (aw_loadfail.c) */
    recover_step=0;play_now=0;
    lerr.way=lerr.back_failed?AW_WAY_FAILED:AW_WAY_NOWHERE;
    Con_Printf("Recovery: nothing left to load; the load menu.\n");
    load_box_wanted=2;
}
/* A recovery's load arrived (AW_SceneSpawn): the box in the next game frame says where he is. */
static void recover_arrived(edict_t *p) {
    recovered.step=recover_step?recover_step:1;copy_name(recovered.map,sizeof(recovered.map),sv.name);recovered.at=realtime;
    Con_Printf("Recovery: in play again in %s at %ld %ld %ld (%s).\n",sv.name,(long)p->v.origin[0],(long)p->v.origin[1],
        (long)p->v.origin[2],recovered.step==2?"the last autosave":recovered.step==3?"the previous map":"the last good position");
    recover_step=0;error_here(&lerr);load_box_wanted=1;
}
/* MEMORY-EMERGENCY-PURGE-64: a scene load that failed for lack of memory (lerr, LF5), before the way back. The server
 * and the client are already down (Host_Error), as when a room grows (chim_world.c Chim_RoomGrow), so the emergency
 * purge gives back every re-makeable cache (aw_scene_memory_purge), and when that can change the answer
 * (AW_LoadErrPurgeRetry) the same load runs once more: the place left, the arrival and the followers stay those of the
 * first try. A retry that fails as well takes the way back and the box (his text, aw_loaderr.c). 1 = the retry is
 * queued (no way back, no box). */
static int mem_retry_after_purge(void) {
    char command[32];long given;int test=aw_scene_purge_test;
    aw_scene_purge_test=0;
    if(mem_retry){
        mem_retry=0;
        Con_Printf("Memory: %s did not fit on the retry after the purge either (needs %ld KiB, %ld KiB available).\n",
            next.target,(lerr.need+1023)/1024,(lerr.have+1023)/1024);
        return 0;
    }
    given=aw_scene_memory_purge?aw_scene_memory_purge(next.target):-1;
    if(!AW_LoadErrPurgeRetry(&lerr,0,given,test)){
        if(given>=0)Con_Printf("Memory: %s is not tried again: %s.\n",next.target,given?"the purge does not grow that memory (the Hunk's)":
            "the purge had nothing to give back");
        return 0;
    }
    mem_retry=1;aw_scene_mem_retries++;
    Con_Printf("Memory: %s needs %ld KiB, %ld KiB available (%s); tried once more after the purge.\n",next.target,
        (lerr.need+1023)/1024,(lerr.have+1023)/1024,lerr.arena[0]?lerr.arena:"?");
    started=Sys_FloatTime();
    sprintf(command,"map %s\n",next.target);Cbuf_InsertText(command);
    return 1;
}
/* Host_Error / Host_EndGame (host.c, before the longjmp) and Host_Map_f when the map does not spawn. */
void AW_SceneLoadFailed(const char *why) {
    int was_loading=map_loading;spot_t back;
    map_loading=0;
    if(!pending){
        /* a map load no scene load started (a saved game, a start, a typed map, the game code's changelevel), or the
         * autosave's load of the chain (AW-RECOVER). No load at all: nothing (an error in play: AW_SceneHostError). */
        if(!was_loading && recover_step!=2)return;
        tp_held_drop("the load failed");
        if(why && why[0])Q_strcpy_bounded(load_reason,why,sizeof(load_reason));
        if(aw_scene_save_drop)aw_scene_save_drop();   /* a saved game whose load failed is never applied later */
        if(recover_step==2){
            Con_Printf("Recovery: the last autosave did not load: %s.\n",load_reason);
            lerr.save_failed=1;recover_from(3,NULL);error_print(&lerr);
            return;
        }
        error_count(why);
        {
            char place[64];   /* LF5-BOX-DESTINATION-MAP-NAME-68: the map's own place name, not its file label */
            map_place(map_loading_name,place,sizeof(place));
            error_begin(&lerr,AW_LOADERR_ERROR,map_loading_name,place);
        }
        cause_from_message(&lerr,why);
        /* in play (a save loaded from the game's menu, a changelevel) the chain from the last good position; with no
         * game in play (the main menu) the load menu names the error, as before */
        back=play_spot;back.valid=back.valid && play_now;
        if(back.valid){
            copy_name(lerr.from_map,sizeof(lerr.from_map),back.map);VectorCopy(back.origin,lerr.from);lerr.from_ok=1;
            recover_from(1,&back);
        }else{lerr.way=AW_WAY_NOWHERE;recover_step=0;play_now=0;load_box_wanted=2;}
        error_print(&lerr);
        return;
    }
    tp_held_drop("the load failed");   /* DBG-TP-DURING-LOAD-66 */
    if(why && why[0]){Q_strcpy_bounded(load_reason,why,sizeof(load_reason));}
    if(load_recovering){
        /* a step of the chain failed as well (the way back, the place again, the previous map): the next step; the
         * first error stays the box's */
        Con_Printf("Load failed: %s; %s failed as well.\n",load_reason,recover_step==3?"the previous map":"the way back");
        if(recover_step==3)lerr.previous_failed=1;else lerr.back_failed=1;
        lerr.here_ok=0;load_recovering=0;
        recover_from(recover_step+1,NULL);error_print(&lerr);
        return;
    }
    error_count(why);
    error_begin(&lerr,AW_LOADERR_ERROR,next.target,next.label);cause_from_message(&lerr,why);
    if(lerr.kind==AW_LOADERR_MEMORY && mem_retry_after_purge())return;   /* MEMORY-EMERGENCY-PURGE-64 */
    if(!load_from.valid){
        /* there was no place to go back to: the rest of the chain */
        Con_Printf("Load failed: %s; no earlier place to return to.\n",load_reason);
        recover_from(2,NULL);error_print(&lerr);
        return;
    }
    copy_name(lerr.from_map,sizeof(lerr.from_map),load_from.map);VectorCopy(load_from.origin,lerr.from);lerr.from_ok=1;
    Con_Printf("Load failed: %s. Returning to %s at %ld %ld %ld.\n",load_reason,load_from.map,
        (long)load_from.origin[0],(long)load_from.origin[1],(long)load_from.origin[2]);
    back.valid=1;copy_name(back.map,sizeof(back.map),load_from.map);VectorCopy(load_from.origin,back.origin);
    VectorCopy(load_from.angles,back.angles);back.movetype=load_from.movetype;back.health=load_from.health;
    recover_from(1,&back);error_print(&lerr);
}
/* NET-VIVEC-ENTITY-PACKET-OVERFLOW-66 and AW-RECOVER (the maintainer, 2026-11-17: no error in play ends the game):
 * Host_Error (host.c) in play, no load running: the chain from the last good position ("An error stopped the game in
 * <map>; it was loaded again.", LF9). A load in flight, or a step of the chain still loading, goes on there
 * (AW_SceneLoadFailed); with no game in play (the menus) the error ends the session as before. */
void AW_SceneHostError(const char *why) {
    spot_t spot;int from=1;
    if(aw_scene_host_error_line)aw_scene_host_error_line(why?why:"");   /* a line to act on at every stream level */
    if(pending || map_loading || recover_step){AW_SceneLoadFailed(why);return;}
    if(!play_now || !play_spot.valid)return;
    spot=play_spot;
    tp_held_drop("an error stopped the game");
    error_count(why);
    error_begin(&lerr,AW_LOADERR_ERROR,spot.map,"");lerr.in_play=1;
    copy_name(lerr.detail,sizeof(lerr.detail),why?why:"");
    copy_name(lerr.command,sizeof(lerr.command),"play (no load running)");
    copy_name(lerr.from_map,sizeof(lerr.from_map),spot.map);VectorCopy(spot.origin,lerr.from);lerr.from_ok=1;
    Q_strcpy_bounded(load_reason,why?why:"",sizeof(load_reason));
    if(recovered.step && realtime-recovered.at<60 && realtime>=recovered.at && !strcmp(recovered.map,spot.map)){
        /* the same place failing again soon after a recovery: the step after the one that recovered */
        from=recovered.step+1;lerr.again=1;
        Con_Printf("Error in play: %s; it came again within a minute of the recovery in %s.\n",load_reason,spot.map);
    }else Con_Printf("Error in play: %s.\n",load_reason);
    play_now=0;
    recover_from(from,&spot);error_print(&lerr);
}
/* On the way back's arrival (AW_SceneSpawn): the view as it was; the box opens in the next game frame. */
static void load_recovered(edict_t *p) {
    if(!load_recovering)return;
    load_recovering=0;load_from.valid=0;
    VectorCopy(load_from.angles,p->v.angles);VectorCopy(load_from.angles,p->v.v_angle);p->v.fixangle=1;
    p->v.movetype=load_from.movetype;noclip_anglehack=p->v.movetype==MOVETYPE_NOCLIP;
    Con_Printf("Back at %s %ld %ld %ld after the failed load (%s): %s\n",sv.name,(long)p->v.origin[0],(long)p->v.origin[1],
        (long)p->v.origin[2],AW_LoadErrCode(lerr.kind),load_reason);
    recover_arrived(p);
}
/* aw_loadfail.c: what to show after a failed load or a refusal (1 the OK box, 2 the load menu, 0 nothing), taken
 * once; and the state dropped (dbg restartgame). */
int AW_SceneLoadBoxTake(void) {
    int w=load_box_wanted;
    if(w==1 && (pending || !sv.active || cls.state!=ca_connected || cls.signon!=SIGNONS))return 0;  /* not arrived yet */
    load_box_wanted=0;return w;
}
void (*aw_loadfail_tick)(void);   /* aw_loadfail.c, each frame from AW_SceneTick */
/* How the next load_scene starts, for the console block ("door 113893", "travel", "script PositionCell"). */
static void via(const char *how,unsigned long number) {
    if(number)snprintf(via_next,sizeof(via_next),"%s %lu",how,number);else copy_name(via_next,sizeof(via_next),how);
}
/* A region crossing whose map failed the check before leaving: refused once per map (the box once), the player held
 * at the last spot inside the map he is in (AW_SceneTick's frame_last). */
static char crossing_refused[16];
static char prechecked[16];   /* a map that just passed the check (a ride checks before the fare): not read again */
/* The check before anything is left (aw_load_precheck): 1 when LINK's map is refused (the box is up). HOW: the way
 * the load starts ("" when not known). One file open and its 124-byte header per load. */
static int precheck_refused(const aw_scene_link_t *link,const char *how) {
    aw_loaderr_t e;
    if(!aw_load_precheck)return 0;
    if(prechecked[0] && !strcmp(prechecked,link->target)){prechecked[0]=0;return 0;}
    if(region_crossing && !strcmp(crossing_refused,link->target))return 1;
    memset(&e,0,sizeof(e));e.lump=-1;e.offset=-1;e.file_bytes=-1;
    if(!aw_load_precheck(link->target,&e)){copy_name(prechecked,sizeof(prechecked),link->target);return 0;}
    prechecked[0]=0;
    error_begin(&lerr,e.kind,link->target,link->label);error_cause(&lerr,&e);
    copy_name(lerr.command,sizeof(lerr.command),how && how[0]?how:region_crossing?"region crossing":"door");
    if(tp_cmd)typed_command(lerr.command,sizeof(lerr.command));
    if(region_crossing)copy_name(crossing_refused,sizeof(crossing_refused),link->target);
    refusal_show();
    return 1;
}
static void load_scene(aw_scene_link_t *link,int immediate) {
    edict_t *p=svs.clients[0].edict;char command[32],how[96];
    copy_name(how,sizeof(how),via_next);via_next[0]=0;   /* the caller's way (via), for this load only */
    if(pending || !map_valid(link->target))return;
    mem_retry=0;   /* MEMORY-EMERGENCY-PURGE-64: a new load has its own one retry */
    /* a marked room or frame on less Fast RAM (CHIM-32MB-SAVE-ENTRY-48): the strider, a door out of a room, dbg tp;
     * a region crossing was checked by the tick (AW_SceneFrameRefuse) */
    if(!region_crossing && AW_SceneEntryRefuse(link->target,link->arrival,0))return;
    /* SCENE-LOAD-FAIL-FALLBACK-67: a damaged map file or one too big for this start's memory, refused before leaving */
    if(precheck_refused(link,how))return;
    prechecked[0]=0;
    if(how[0])copy_name(load_via,sizeof(load_via),how);
    else if(tp_cmd)typed_command(load_via,sizeof(load_via));
    else copy_name(load_via,sizeof(load_via),region_crossing?"region crossing":no_followers?"script Position":"door");
    if(!AW_RegionSelect(link->target,link->arrival,intro_docks_variant.value==2 &&
       aw_story.stage>=AW_STAGE_SHIP && aw_story.stage<=AW_STAGE_OFFICE))return;
    if(region_crossing){
        AW_SetNextLoadingStyle(AW_RegionLoadingFrozen()?AW_LOADING_FROZEN:AW_LOADING_BLANK);
        AW_SetNextLoadingDelay();
    }
    shroompicker_view=0;travel_rows_for=NULL;   /* edicts are reused by the next map: look the provider up again */
    /* SAVE-ANCESTRY-75: the load of a debug teleport (dbg tp, dbg scene, dbg recall: tp_cmd) marks the save */
    if(tp_cmd)AW_DebugUse(AW_DEBUG_USE_TELEPORT);
    load_from_capture(p,tp_cmd?AW_LOAD_TELEPORT:no_followers?AW_LOAD_SCRIPT:AW_LOAD_DOOR);
    next=*link;pending=1;started=Sys_FloatTime();AW_StreamTransitionBegin();
    {int last_game=place_of_last_game;place_of_last_game=0;
    if(!last_game)AW_SaveLeave();   /* the place unloads: its actors' rows and change-list rows first (SAVE-ACTOR-ROWS-256-66) */
    else{
        /* DAGOTH-UR-CAVERN-VANISHES-72: the last game's place, after a reset in play: nothing of it into the new game */
        aw_scene_last_game_leaves++;
        Con_Printf("New game: %s is left as the last game had it; nothing of it is kept.\n",sv.name);
    }
    /* the player's followers go along (v0.0.62; OpenMW ActionTeleport teleports them with the player at a door, a
     * travel and here a region map's load too); not on a coordinate teleport (dbg tp, Position), not the last game's */
    if(aw_scene_followers && !no_followers && !last_game)aw_scene_followers(p,1);}
    health=p->v.health;
    if(!AW_HandSnapshotCapture(&hand_snapshot,p,sv.time))
        Con_Printf("Hand transition state unavailable; destination rules will initialize hands.\n");
    hand_torch_time=AW_TorchAnimationTime();hand_clock_ready=0;
    /* Automatic residency changes retain live held controls. Key releases and
     * focus-loss clearing still run through the normal input path. Doors and
     * explicit teleports keep their deliberate input boundary. */
    if(!region_crossing)IN_AWClearButtons();
    AW_MusicSceneEvent("scene-leave");
    Con_Printf("Loading AmiWind v" AMIWIND_VERSION ": %s...\n",next.target);
    sprintf(command,"map %s\n",next.target);
    if(region_crossing)S_BeginSceneVoice();
    if(immediate)Cbuf_InsertText(command);else Cbuf_AddText(command);
}
/* A teleport to original-game coordinates: the town or region whose map holds
 * the point (a CHIM town's frame map on a CHIM disk, AW_WorldMapTarget), the
 * ring there loaded before the ground is searched (aw_chim_spawn). With a
 * height (dbg tp X Y Z) the player lands on the first surface at or below it,
 * else on the highest one; a blocked target falls back to the scene spawn. */
/* LOADED_MAP (DEBUG-TP-MINIWIND-36): dbg tp only; on a disk without the open-world table (a MiniWind) a point inside
 * the loaded map resolves to that map (AW_WorldLoadedTarget). Scripts (Position) and the other callers keep the
 * table's answer alone. */
/* Why the last map_teleport returned 0 (the dbg tp refusal's box only for a point no map holds): 1 a load runs, no
 * game, the player is dead or the story holds him; 2 no map on this disk holds the point; 3 the load was refused
 * before leaving (its own screen or box is up). */
static int teleport_refused;
static int map_teleport(const float *source_position,int use_height,int loaded_map) {
    aw_scene_link_t r;edict_t *p;float local[3];
    teleport_refused=1;
    if(pending || !sv.active || svs.maxclients!=1 || !svs.clients ||
       !(p=svs.clients[0].edict) || cls.state!=ca_connected || p->v.health<=0 ||
       AW_StoryRestricted())return 0;
    memset(&r,0,sizeof(r));
    teleport_refused=2;
    if(!AW_WorldMapTarget(source_position,r.target,r.arrival) &&
       !(loaded_map && AW_WorldLoadedTarget(sv.name,source_position,r.target,r.arrival)))return 0;
    if(use_height){
        /* The target map's own units: the shared conversion answers for a region map, or for the CHIM frame map only
         * while it is the loaded one (a frame map not yet loaded has no frame to ask: its height then comes from the
         * region table's row of that town, or the teleport is refused, as before; CHIM-FRAME-SOURCE-CONVERSION-59). */
        if(!AW_SourceToWorld(r.target,source_position,local) || !(fabs(local[2])<AW_COORD_BOUND))return 0;
        r.arrival[2]=local[2];
    }
    r.yaw=p->v.v_angle[1];region_crossing=0;door_ready=0;door_close=0;
    crossing_movetype=p->v.movetype;
    teleport_refused=3;
    no_followers=1;load_scene(&r,1);no_followers=0;
    if(!pending)return 0;
    teleport_refused=0;
    map_jump=use_height?2:1;return 1;
}
/* A coordinate teleport of dbg tp that found no map for the point: the refusal's box (LF3). */
static void point_refused(const float *source) {
    if(teleport_refused==2)tp_refused(AW_LOADERR_NO_POINT,"","",source,NULL);
}
int AW_MapTeleportAt(const float *source_position,int use_height) {return map_teleport(source_position,use_height,0);}
int AW_MapTeleport(const float *source_position) {return AW_MapTeleportAt(source_position,0);}
/* The view of a shot, as aw_aim sets it (dbg cam recall, aw_cam.c). */
static void shot_view(edict_t *p,float yaw,float pitch) {
    V_StopPitchDrift();cl.viewangles[0]=pitch;cl.viewangles[1]=yaw;cl.viewangles[2]=0;
    p->v.angles[0]=pitch;p->v.angles[1]=yaw;p->v.angles[2]=0;p->v.fixangle=1;
}
/* dbg cam recall (aw_cam.c): a named shot. GLOBAL: the teleport of dbg tp X Y
 * [Z] (the same route, placement and checks; HAS_Z as its Z); a second recall
 * that finds the player already on that map within 48 units of the point only
 * sets the view. Else MAP at the local POINT exactly, noclip: on the current
 * map at once (no reload, SV_LinkEdict without touching triggers), on another
 * map through the debug teleport's map load. The view is applied on arrival
 * after the signon angles (the mushroom picker's view). 0 = unavailable,
 * player state unchanged; 1 = placed now; 2 = loading. */
int AW_SceneShot(int global,const char *map,const float *point,int has_z,float yaw,float pitch) {
    aw_scene_link_t r;edict_t *p;float local[3];
    if(pending || !sv.active || svs.maxclients!=1 || !svs.clients ||
       !(p=svs.clients[0].edict) || cls.state!=ca_connected || p->v.health<=0 ||
       AW_StoryRestricted())return 0;
    memset(&r,0,sizeof(r));
    if(global){
        if(!AW_WorldMapTarget(point,r.target,r.arrival))return 0;
        if(!strcmp(r.target,sv.name) && fabs(p->v.origin[0]-r.arrival[0])<48 && fabs(p->v.origin[1]-r.arrival[1])<48 &&
           (!has_z || (AW_SourceToWorld(r.target,point,local) && p->v.origin[2]<=local[2]+48))){
            shot_view(p,yaw,pitch);return 1;
        }
        if(!AW_MapTeleportAt(point,has_z))return 0;
    }else{
        if(!map_valid(map) || !(fabs(point[0])<AW_COORD_BOUND && fabs(point[1])<AW_COORD_BOUND &&
                                fabs(point[2])<AW_COORD_BOUND))return 0;
        if(!strcmp(map,sv.name)){
            VectorCopy(point,p->v.origin);VectorCopy(vec3_origin,p->v.velocity);
            p->v.movetype=MOVETYPE_NOCLIP;noclip_anglehack=true;
            shot_view(p,yaw,pitch);SV_LinkEdict(p,false);return 1;
        }
        copy_name(r.target,sizeof(r.target),map);VectorCopy(point,r.arrival);
        r.yaw=yaw;region_crossing=0;door_ready=0;door_close=0;
        crossing_movetype=MOVETYPE_NOCLIP;
        via("dbg cam recall",0);load_scene(&r,1);
        if(!pending)return 0;
        map_jump=3;
    }
    next.yaw=yaw;shroompicker_pitch=pitch;shroompicker_yaw=yaw;shroompicker_view=1;
    return 2;
}
/* Ray/slab intersection with converted model bounds. The model origin may
 * be buried in the ceiling or far from the visible handle/hatch surface.
 * REACH: the use's 56; a Target spell's bolt asks the whole of its flight (OPEN-SPELL-TARGET-BOLT-LOCKS-70), where a
 * row with no box (its point alone, met within the use's cone) has no shape the bolt could meet. */
static int door_hit(aw_scene_link_t *r,vec3_t eye,vec3_t forward,vec3_t hit,float reach) {
    int axis;float near=0,far=reach,a,b,t;vec3_t delta;
    if(!r->bounds){
        if(reach>56)return 0;
        VectorSubtract(r->point,eye,delta);t=Length(delta);
        if(t>56 || t<1 || DotProduct(delta,forward)/t<.45f)return 0;
        VectorCopy(r->point,hit);return 1;
    }
    for(axis=0;axis<3;axis++) {
        if(fabs(forward[axis])<.00001f){if(eye[axis]<r->mins[axis] || eye[axis]>r->maxs[axis])return 0;continue;}
        a=(r->mins[axis]-eye[axis])/forward[axis];b=(r->maxs[axis]-eye[axis])/forward[axis];
        if(a>b){t=a;a=b;b=t;}if(a>near)near=a;if(b<far)far=b;if(near>far)return 0;
    }
    if(far<0 || near>reach)return 0;
    for(axis=0;axis<3;axis++)hit[axis]=eye[axis]+forward[axis]*near;
    return 1;
}
/* The doorway a door is set in (DOOR-USE-BLOCKED-53): the use ray may meet a surface this near before the door's use
 * box and still reach the door. The converted collision of an entrance (the Daedric shrines' oval doorways, the fort
 * and ship doors) closes the doorway 1 to 11 units in front of the door model; the original activates the door
 * there. 21 region-frame entrances were refused at 1 unit (tools/door_engine_check.py reads this value). */
#define DOOR_USE_SLACK 16.0f
/* DOOR-LOAD-DISABLED-STILL-USED-68: a bank row whose door a script has switched off (a row of the old links file has no
 * reference: on). Asked only for a row the view ray meets, one binary search of the world change list. */
static int door_off(const aw_scene_link_t *r) {
    return r->reference && aw_scene_door_disabled && aw_scene_door_disabled(r->reference);
}
/* the load door the view ray from the player's eye meets first within REACH (door_hit), with a clear line to it; -1
 * none; *CLOSEST where (the use asks 56, a Target spell's bolt the whole of its flight: OPEN-SPELL-TARGET-BOLT-LOCKS-70).
 * POINT_REACH: the reach for a row with no box (its point alone): the use's own 56 whatever Telekinesis adds
 * (TELEKINESIS-EFFECT-73: a point has no shape to meet farther away), the bolt's flight as before. */
static int door_along(float reach,float point_reach,float *closest) {
    int i,best=-1;edict_t *p;vec3_t eye,local,shift,delta,hit,forward,right,up;float distance;trace_t tr;
    *closest=reach+1;
    if(!sv.active || svs.maxclients!=1 || cls.state!=ca_connected)return -1;
    p=svs.clients[0].edict;if(p->v.movetype!=MOVETYPE_WALK)return -1;
    read_links_for(door_scene());door_shift(shift);
    VectorAdd(p->v.origin,p->v.view_ofs,eye);eye[2]-=AW_MoveEyeDrop(p);
    VectorSubtract(eye,shift,local);AngleVectors(cl.viewangles,forward,right,up);
    for(i=0;i<count;i++) {
        if(aw_story.ship_disabled && !strcmp(links[i].target,"prison"))continue;
        if(strcmp(door_scene(),links[i].source) ||
           !door_hit(&links[i],local,forward,hit,links[i].bounds?reach:point_reach))continue;
        /* a switched-off door is not in the scene: the other door of its doorway, or none, is aimed at */
        if(door_off(&links[i]))continue;
        VectorAdd(hit,shift,hit);       /* back into the running map for the wall trace */
        VectorSubtract(hit,eye,delta);distance=Length(delta);if(distance>=*closest)continue;
        tr=SV_Move(eye,vec3_origin,vec3_origin,hit,MOVE_NOMONSTERS,p);
        if(tr.startsolid || (1-tr.fraction)*distance>(links[i].bounds?DOOR_USE_SLACK:12.0f))continue;
        *closest=distance;best=i;
    }
    return best;
}
static int aimed_door(void) {
    float closest;int best=door_along(USE_DOOR_REACH+use_extra,USE_DOOR_REACH,&closest);   /* TELEKINESIS-EFFECT-73 */
    door_aim=best>=0?closest:-1;   /* HUD-TEXTS-OVERLAP-67: weighed against the actor's box (focus_kind) */
    door_aim_row=best;
    return best;
}
/* OPEN-SPELL-TARGET-BOLT-LOCKS-70 (aw_security.h): the load door in the line of the view within REACH, for a Target
 * spell's bolt: as AW_SceneAimedLoadDoor, without the frame's focus (the bolt weighs the kinds by distance itself) */
int AW_SceneLoadDoorInLine(float reach,float *distance,unsigned *reference,float origin[3],char *name,int size) {
    int i;float closest;vec3_t shift;
    if((i=door_along(reach,reach,&closest))<0 || !links[i].reference)return 0;
    door_shift(shift);
    if(distance)*distance=closest;
    if(reference)*reference=links[i].reference;
    if(origin)VectorAdd(links[i].point,shift,origin);
    if(name && size>0)Q_strcpy_bounded(name,links[i].label,(size_t)size);
    return 1;
}
/* LOCKPICK-OPEN-67 (aw_security.h): the load door of this frame's focus, for a pick, a probe or a Touch Open: its
 * reference, where it is (the running map's units) and its name; 0 when the focus is not a load door */
int AW_SceneAimedLoadDoor(unsigned *reference,float origin[3],char *name,int size) {
    int i;vec3_t shift;
    if(focus_kind()!=AW_FOCUS_DOOR || (i=aimed_door())<0 || !links[i].reference)return 0;
    door_shift(shift);
    if(reference)*reference=links[i].reference;
    if(origin)VectorAdd(links[i].point,shift,origin);
    if(name && size>0)Q_strcpy_bounded(name,links[i].label,(size_t)size);
    return 1;
}
/* INTERACT-AIMS-UNMEASURED-PLACED-POINT-74 (aw_security.h; aw_interact.c, dbg goto and dbg interact): the use box of
 * load door REFERENCE in this map, its door bank row's box (the one door_hit tests for the use key), in the running
 * map's units; 0 when no row of this map is that door, its row has no box (the old links file) or a script has
 * switched it off. Before, the commands aimed at a load door's placed point and walked to the use reach of it: outside
 * Andrano Ancestral Tomb the doorway held the player 42 from that point while the use key took the door from 50. */
int AW_SceneLoadDoorBox(unsigned reference,float lo[3],float hi[3]) {
    int i;vec3_t shift;
    if(!reference)return 0;
    read_links_for(door_scene());door_shift(shift);
    for(i=0;i<count;i++){
        if(links[i].reference!=reference || !links[i].bounds || strcmp(door_scene(),links[i].source) ||
           door_off(&links[i]))continue;
        VectorAdd(links[i].mins,shift,lo);VectorAdd(links[i].maxs,shift,hi);
        return 1;
    }
    return 0;
}
/* Travel stays unavailable until the destination has a validated arrival
 * and map registration. A stray BSP file alone must never enable a paid ride. */
static int travel_open,travel_choice;
static int travel_return,travel_count=5,travel_town=-1;
static const char *travel_names[]={"Balmora","Gnisis","Suran","Vivec","Cancel"};
static const char *travel_message;
/* The town table names each town's strider (travel_npc) and where it goes:
 * Seyda's Darvame Hleran to Balmora's arrival, Balmora's Selvil Sareloth
 * back to Seyda through Balmora's return point. Since v0.0.75 only for a
 * strider with no row in the travel services' table below
 * (BALMORA-STRIDER-TOWN-TABLE-ONLY-75, travel_town_ride). */
/* The travel services of the game data (TRAVEL-SERVICES-CHIM-51; aw_travel.h): id1/travel.txt, read once; the rows of
 * the provider in front of the player are looked up by its record id (aw_source_id) and kept until another actor is
 * aimed at. travel_services: 1 while the open menu is such a provider's (else the town table's ride above). */
static char *travel_text;static int travel_text_read;
static aw_travel_t travel_rows;static int travel_services;
static int travel_price[AW_TRAVEL_ROWS],travel_hours[AW_TRAVEL_ROWS];
static const char *travel_table(void) {
    FILE *f;int size;
    if(travel_text_read)return travel_text;
    travel_text_read=1;
    if((size=COM_FOpenFile("travel.txt",&f))<0 || !f)return NULL;
    if(size>0 && size<262144 && (travel_text=AW_TryMalloc(size+1))!=NULL){
        if((int)fread(travel_text,1,size,f)==size)travel_text[size]=0;else{free(travel_text);travel_text=NULL;}
    }
    fclose(f);
    if(travel_text && AW_TravelParse(travel_text,NULL,&travel_rows)<0){
        Con_Printf("travel.txt is not a travel table (AWT1); travel services off.\n");free(travel_text);travel_text=NULL;
    }
    return travel_text;
}
static int travel_service(const edict_t *e) {
    eval_t *v;const char *text;
    if(e==travel_rows_for)return travel_rows.count>0;
    travel_rows_for=e;travel_rows.count=0;
    v=GetEdictFieldValue((edict_t *)e,"aw_source_id");
    if(!v || !v->string || !pr_strings[v->string] || !(text=travel_table()))return 0;
    return AW_TravelParse(text,pr_strings+v->string,&travel_rows)>0;
}
/* the dialogue window's Travel (aw_dialwin.c): the menu of the speaker, opened once the window has closed */
static edict_t *travel_from,*travel_pending;
/* OpenMW: using a travel provider opens the conversation and Travel is chosen there (aw_dialwin.c); the menu opens
 * straight away only for a provider with no dialogue row (an image without the dialogue table) */
static int travel_by_talk(void) {
    edict_t *e=travel_target();
    return e && AW_GlutNpcOf(e)>=0;
}
/* BALMORA-STRIDER-TOWN-TABLE-ONLY-75: 1 when E is this town's strider of the town table (aw_town_table.h travel_npc).
 * Which ride a caravaner offers: its own travel record first (its destinations in travel.txt, with the record's prices
 * and hours), as every provider's in OpenMW (apps/openmw/mwgui/travelwindow.cpp: the actor's own transport list); the
 * town table's two-town ride stays only for a strider with no row in that table (an image without travel.txt). Before
 * v0.0.75 the town table was asked first, so Seyda Neen's and Balmora's striders never offered their own destinations. */
static int travel_town_ride(const edict_t *e) {
    const aw_town_t *town=AW_Town(AW_TownFind(sv.name));
    return town && town->travel_npc[0] && !strcmp(pr_strings+e->v.netname,town->travel_npc);
}
int AW_SceneTravelOffers(edict_t *e) {
    if(!e)return 0;
    if(travel_service(e))return 1;   /* its own travel record first (BALMORA-STRIDER-TOWN-TABLE-ONLY-75) */
    return travel_town_ride(e);
}
void AW_SceneTravelWith(edict_t *e) {travel_pending=e;}
static edict_t *travel_target(void) {
    edict_t *e;
    if(key_dest!=key_game || AW_StoryRestricted())return NULL;
    e=travel_from?travel_from:npc_target();if(!e){travel_rows_for=NULL;return NULL;}
    /* a caravaner in a fight (or dead) offers no ride: the talk rule (aw_talk.c), for the town table's ride and the
     * travel services alike */
    if(aw_can_talk && !aw_can_talk(e))return NULL;
    if(travel_service(e))return e;   /* its own travel record first (BALMORA-STRIDER-TOWN-TABLE-ONLY-75) */
    if(travel_town_ride(e))return e;   /* the town table's ride: a strider with no row of its own */
    return NULL;
}
/* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: the travel menu takes the pointer as the game's other windows do (the form of
 * INVENTORY-ROW-NO-HOVER-73): the menus' own pointer (aw_menu.c, the one key_menu moves; never a second one) is drawn over
 * the box, the row under it is lit in the original's over colour, and a left click on a row chooses it as Enter on that
 * row does (OpenMW 0.51 mwgui/travelwindow.cpp: each destination a button, a click travels; mwinput/mousemanager.cpp
 * 178-185: Menu Click on the press of a button). The maintainer asked for the status bars not to show behind the list:
 * while the box is up aw_ui.c AW_UIHud paints the strip under the view and draws nothing on it, and aw_hud.c Sbar_Draw
 * draws no names (both ask AW_TravelBoxUp). Declared here and by their callers: quakedef.h is keyed by the CHIM world
 * stages. */
int AW_MenuPointer(int *x,int *y);        /* aw_menu.c: where the menus' pointer is (1: shown since its last move) */
void AW_MenuPointerPlace(int x,int y);    /* aw_menu.c: the menus' pointer put there */
void AW_WorldUIPointer(int *x,int *y);    /* aw_worldui.c: where the world windows' pointer is (the conversation's) */
int AW_UIClickSound(void);                /* aw_ui.c: the menus' click sound on (UI-CLICK-SOUND-TOGGLE-73) */
int AW_TravelBoxUp(void);
void AW_TravelHoverReport(void);
/* 1 while the travel box is drawn (AW_TravelDraw below: open, in the menu, its route known, no refused room's screen) */
int AW_TravelBoxUp(void){
    return travel_open && !room_refused && key_dest==key_menu && (travel_services || AW_Town(travel_town));
}
/* row I's rectangle, the one rule the box's drawing and its click both use: UI style 2 framed rows of 18 from y 61, style
 * 1 rows of 17 from y 63, each 240 wide from x 40 */
static void travel_row_rect(int i,int *x,int *y,int *w,int *h){
    *x=40;*w=240;
    if(AW_UIMode()==2){*y=61+i*18;*h=18;}else{*y=63+i*17;*h=17;}
}
/* the row under the menus' pointer, found with the SAME rectangles the box draws, so the row that lights up is the row a
 * click picks; -1 when none, WHY says why (no box up, or the pointer beside the rows) */
static int travel_hover(const char **why){
    int i,x,y,w,h,px,py;
    if(why)*why="no travel menu open";
    if(!AW_TravelBoxUp())return -1;
    AW_MenuPointer(&px,&py);
    for(i=0;i<travel_count;i++){
        travel_row_rect(i,&x,&y,&w,&h);
        if(px>=x && px<x+w && py>=y && py<y+h){if(why)*why=NULL;return i;}
    }
    if(why)*why="the pointer is beside the rows";
    return -1;
}
/* the original's hover colour for text (Morrowind.ini [FontColor] color_normal_over 223,201,159; OpenMW's SandTextButton
 * highlighted), stepped toward white until it is another palette entry than the row's own gold (the rule of aw_worldui.c
 * inventory_lit, DIALOGUE-HOVER-COLOURS-MISSING-73), so the lit row shows on the screen */
static int travel_lit(int below,int r,int g,int b){
    int t,c=AW_UIColor(r,g,b);
    for(t=1;c==below && t<=4;t++)c=AW_UIColor(r+(255-r)*t/4,g+(255-g)*t/4,b+(255-b)*t/4);
    return c;
}
static int travel_built(const char *map,void *ctx) {(void)ctx;return map_valid(map) && AW_SceneTargetBuilt(map);}
static int travel_use(void) {
    edict_t *e=travel_target();int i;float local[3],source[3],*player=NULL;
    if(!e)return 0;
    travel_town=AW_TownFind(sv.name);
    /* the town table's ride only for a strider with no row of its own (BALMORA-STRIDER-TOWN-TABLE-ONLY-75) */
    if(!travel_service(e) && travel_town_ride(e)){
        travel_services=0;
        travel_return=AW_Town(travel_town)->travel_return;
        travel_count=travel_return?2:5;
    }else{
        /* the price from where the player stands (original coordinates), else the provider's own placement */
        VectorCopy(svs.clients[0].edict->v.origin,local);
        if(AW_WorldToSource(sv.name,local,source))player=source;
        {   /* destinations this image does not hold (an expansion layer not built) are not offered, as OpenMW's
             * travel window leaves out an unknown cell (apps/openmw/mwgui/travelwindow.cpp): logged, not listed */
            char skipped[AW_TRAVEL_MAP];int left=AW_TravelKeepBuilt(&travel_rows,travel_built,NULL,skipped,sizeof(skipped));
            if(left)Con_Printf("Travel: %d destination(s) not in this build left out (first: %s).\n",left,skipped);
            if(!travel_rows.count){travel_rows_for=NULL;AW_UISubtitle("","No destination of this ride is in this build.",3);return 1;}
        }
        {   /* TRANSACTIONS-AS-ORIGINAL-75 (OpenMW travelwindow.cpp addDestination, lines 59-83): the distance's price,
             * the fare for the followers who come along (the ones the ride's load carries: aw_mwscript_followers, as
             * load_scene's aw_scene_followers takes them), then the provider's barter offer at the disposition of the
             * conversation that chose Travel (aw_dialwin.c AW_DialTravelOffers: the persuasion's change for the talk
             * in it). Before, the price was the distance's alone: companions rode free and an Admire changed nothing. */
            edict_t *company[8];int followers=aw_mwscript_followers?aw_mwscript_followers(svs.clients[0].edict,company,8):0;
            for(i=0;i<travel_rows.count;i++){
                AW_TravelCost(&travel_rows,i,player,&travel_price[i],&travel_hours[i]);
                travel_price[i]=AW_TravelFare(travel_price[i],followers);
            }
            if(!AW_DialTravelOffers(e,travel_price,travel_rows.count))
                Con_Printf("Travel: no conversation chose Travel: the fares without the barter offer.\n");
            Con_Printf("Travel: %d follower(s) along; fare of row 1: %d gold.\n",followers,travel_rows.count?travel_price[0]:0);
        }
        travel_services=1;travel_count=travel_rows.count+1;
    }
    /* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: one pointer: the menus' pointer starts where the world windows' was (the
     * conversation's Travel row the player clicked), not where a menu last left it */
    {int x,y;AW_WorldUIPointer(&x,&y);AW_MenuPointerPlace(x,y);}
    travel_open=1;travel_choice=0;travel_message=NULL;
    key_dest=key_menu;IN_AWClearButtons();return 1;
}
/* DBG-GOLD-TRANSACTION-LOG-75: a fare's words for dbg transactionlog's line (aw_state.h AW_TX_CAUSE): where to, the
 * provider and its gold before and after the fare goes into it; called only while the log is on */
static void travel_cause(const char *where,int price){
    eval_t *id=travel_rows_for?GetEdictFieldValue((edict_t *)travel_rows_for,"aw_source_id"):NULL;
    eval_t *ref=travel_rows_for?GetEdictFieldValue((edict_t *)travel_rows_for,"aw_ref"):NULL;
    const char *who=id && id->string?pr_strings+id->string:"";unsigned long at=ref?(unsigned long)ref->_float:0;
    long gold=who[0]?(long)AW_MwscriptMerchantGold(who,at):0;
    if(who[0])AW_TxCause("travel fare to %s from %s (reference %lu), %d gold; the provider's gold %ld -> %ld",where,who,
                           at,price,gold,gold+price);
    else AW_TxCause("travel fare to %s, %d gold",where,price);
}
/* A ride of the travel services: paid, the clock moved by the ride's hours (none from an interior), then the
 * destination loaded as a door's link would be. */
static void travel_ride(int i) {
    aw_scene_link_t r;const aw_travel_row_t *row=&travel_rows.rows[i];long gold=AW_StateGet(&aw_state,AW_ITEM,"gold_001");
    char path[40];
    if(gold<travel_price[i]){travel_message="You do not have enough gold.";return;}
    if(!map_valid(row->map) || AW_SceneMapSize(row->map,path,sizeof(path))<0 || !AW_SceneTargetBuilt(row->map)){
        travel_message=AW_MiniwindActive()?AREA_UNAVAILABLE:"Destination not in this build.";return;
    }
    memset(&r,0,sizeof(r));copy_name(r.target,sizeof(r.target),row->map);
    VectorCopy(row->arrival,r.arrival);r.yaw=row->yaw;
    if(AW_SceneEntryRefuse(r.target,r.arrival,0)){travel_open=0;return;}
    /* SCENE-LOAD-FAIL-FALLBACK-67: a damaged or too big destination is refused before the fare is paid (the box) */
    copy_name(r.label,sizeof(r.label),row->label);
    if(precheck_refused(&r,"travel")){travel_open=0;key_dest=key_game;return;}
    if(aw_tx_item){AW_TxDealOpen();travel_cause(row->label,travel_price[i]);}   /* DBG-GOLD-TRANSACTION-LOG-75 */
    if(!AW_ItemAdd(&aw_state,"gold_001",-travel_price[i])){
        AW_TX_SERVICE_END();travel_message="You do not have enough gold.";prechecked[0]=0;return;}
    AW_TX_SERVICE_END();
    if(travel_rows_for){   /* TRANSACTIONS-AS-ORIGINAL-75: the fare into the provider's gold (travelwindow.cpp 197) */
        eval_t *id=GetEdictFieldValue((edict_t *)travel_rows_for,"aw_source_id"),*ref=GetEdictFieldValue((edict_t *)travel_rows_for,"aw_ref");
        if(id && id->string && !AW_MwscriptMerchantPaid(pr_strings+id->string,ref?(unsigned long)ref->_float:0,travel_price[i]))
            Con_Printf("Travel: no memory to keep the provider's gold.\n");
    }
    /* TRANSACTIONS-AS-ORIGINAL-75 (TRAINING-TRAVEL-HOURS-NO-REST-75): the ride's hours are slept, as OpenMW's
     * travelwindow.cpp lines 213-214 (MechanicsManager::rest(hours, true), then the clock): health, magicka and
     * fatigue come back and the timed effects run, hour by hour (aw_wait.c AW_RestPass, the jail's rest). Before, only
     * the clock moved. */
    if(travel_hours[i]>0)AW_RestPass(travel_hours[i]>720?720:travel_hours[i],1);
    travel_open=0;key_dest=key_game;region_crossing=0;door_ready=0;door_close=0;via("travel",0);load_scene(&r,0);
}
int AW_TravelKey(int key) {
    /* The refused room's screen (AW_SceneRoomRefuse): ENTER returns the player to the game at the door; it holds the
     * other keys. */
    if(room_refused){
        if(key_dest!=key_menu){room_refused=refused_to_menu=0;return 0;}
        if(key==K_ENTER){
            room_refused=0;key_dest=key_game;IN_AWClearButtons();
            /* a refused load or start (CHIM-32MB-SAVE-ENTRY-48): the main menu, as the death screen's "No" */
            if(refused_to_menu){refused_to_menu=0;Cbuf_AddText("disconnect\naw_main_menu\n");}
        }
        return 1;
    }
    if(!travel_open)return 0;
    if(!sv.active || key_dest!=key_menu){travel_open=0;return 0;}
    /* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: a left click on a row chooses it, as Enter on that row (a ride, or Cancel);
     * beside the rows it does nothing (the box holds the click). A row is a button: Menu Click on its press, while the
     * menus' click sound is on. */
    if(key==K_MOUSE1){
        int row=travel_hover(NULL);
        if(row<0)return 1;
        if(aw_worldui_sound && AW_UIClickSound())(void)aw_worldui_sound("Menu Click");
        travel_choice=row;travel_message=NULL;key=K_ENTER;
    }
    if(key==K_ESCAPE || (key==K_ENTER && travel_choice==travel_count-1)){
        travel_open=0;key_dest=key_game;IN_AWClearButtons();return 1;
    }
    if(key==K_UPARROW || key=='w'){travel_choice=(travel_choice+travel_count-1)%travel_count;travel_message=NULL;}
    if(key==K_DOWNARROW || key=='s'){travel_choice=(travel_choice+1)%travel_count;travel_message=NULL;}
    if(key==K_ENTER && travel_services){travel_ride(travel_choice);return 1;}
    if(key==K_ENTER){
        aw_scene_link_t r;const aw_town_t *town=AW_Town(travel_town);memset(&r,0,sizeof(r));
        if(travel_choice==0 && town && AW_TownArrival(travel_return?town->name:town->travel_target,travel_return,r.arrival,&r.yaw)){
            copy_name(r.target,sizeof(r.target),town->travel_target);
            travel_open=0;key_dest=key_game;via("silt strider",0);load_scene(&r,0);
        }else travel_message=AW_MiniwindActive()?AREA_UNAVAILABLE:"Destination not found.";
    }
    return 1;
}
int AW_TravelDraw(void) {
    int i,x,y,w,h,hover,over=-1;char line[96];const aw_town_t *town=AW_Town(travel_town),*home;
    if(room_refused && key_dest==key_menu){AW_UIRoomRefused(refused_text,ROOM_REFUSED_SECOND);return 1;}
    if(!travel_open || key_dest!=key_menu || (!town && !travel_services))return 0;
    home=travel_services?NULL:AW_Town(AW_TownFind(town->travel_target));
    /* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: the row under the pointer in the over colour (the keys' row keeps its mark) */
    hover=travel_hover(NULL);
    if(hover>=0)over=travel_lit(AW_UIColor(223,199,144),223,201,159);
    AW_UIBox(18,18,284,170);AW_UISmallBegin();
    if(travel_services)sprintf(line,"Travel: %.60s",travel_rows_for?pr_strings+travel_rows_for->v.netname:"");
    else sprintf(line,"Silt Strider: %.60s",town->travel_npc);
    AW_UITextBox(26,23,268,20,line,-1);
    sprintf(line,"Your gold: %ld",(long)AW_StateGet(&aw_state,AW_ITEM,"gold_001"));
    AW_UITextBox(26,44,268,16,line,-1);
    for(i=0;i<travel_count;i++){
        if(travel_services){
            /* the original's line: the destination, then its price in gold (sgp) */
            if(i<travel_rows.count)sprintf(line,"%s%.44s - %ldgp",i==travel_choice?"> ":"  ",travel_rows.rows[i].label,
                (long)travel_price[i]);
            else sprintf(line,"%sCancel",i==travel_choice?"> ":"  ");
        }else sprintf(line,"%s%.60s",i==travel_choice?"> ":"  ",travel_return?(i?"Cancel":home?home->title:"?"):travel_names[i]);
        travel_row_rect(i,&x,&y,&w,&h);
        if(AW_UIMode()==2){
            AW_UIBox(x,y,w,h);
            if(i==travel_choice)AW_UIFill(x+3,y+3,w-6,12,AW_UIColor(54,47,32));
            AW_UITextBox(x+4,y,w-8,h,line,i==hover?over:-1);
        }else AW_UITextBox(x,y,w,h,line,i==hover?over:-1);
    }
    AW_UITextBox(26,153,268,16,travel_message?travel_message:"Arrows: select  Enter: choose",-1);
    AW_UITextBox(26,170,268,14,"Esc: cancel",-1);
    AW_UISmallEnd();return 1;
}
/* DBG-TRAVEL-SERVICE-75 (docs/FS-UAE-DEVELOPMENT.md "Travelling by script"): dbg travel [status / ride ROW / close] for
 * a debug script, which presses no key. status lists the open menu's rows as AW_TravelDraw draws them, with each
 * destination's map, price and hours; ride and close press the menu's own keys through Key_Event, as the keyboard gives
 * them (the Down arrow to the row, then Enter; Escape), so a ride is the menu's own: its row, its price paid, the clock,
 * the game's fade and the arrival (travel_ride, load_scene). Never a teleport, never a row set directly. Each prints
 * one done: or FAILED: line a script waits for. */
static const char *travel_label(int i) {
    const aw_town_t *town=AW_Town(travel_town),*home;
    if(i>=travel_count-1)return "Cancel";
    if(travel_services)return travel_rows.rows[i].label;
    if(!travel_return)return travel_names[i];
    home=town?AW_Town(AW_TownFind(town->travel_target)):NULL;
    return home?home->title:"?";
}
/* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: dbg pointer over the travel box (aw_dialwin.c pointer_report): the row under the
 * pointer, numbered as dbg travel numbers them, with its rectangle (x y w h, the screen's 320 x 200), or why none */
void AW_TravelHoverReport(void){
    const char *why;int row=travel_hover(&why),x,y,w,h;
    if(row<0){Con_Printf("Travel hover: none (%s)\n",why);return;}
    travel_row_rect(row,&x,&y,&w,&h);
    Con_Printf("Travel hover: row %d \"%s\" (%d %d %d %d)\n",row+1,travel_label(row),x,y,w,h);
}
static void travel_press(int key) {Key_Event(key,true);Key_Event(key,false);}
static void travel_command(void) {
    char *word=Cmd_Argc()>1?Cmd_Argv(1):"status";const char *who;
    const aw_town_t *town=AW_Town(travel_town);int i;
    who=travel_services?(travel_rows_for?pr_strings+travel_rows_for->v.netname:""):town?town->travel_npc:"";
    if(!Q_strcasecmp(word,"status")){
        if(!travel_open){
            Con_Printf("travel: closed%s\n",travel_pending?" (the conversation's Travel opens it at the next frame)":"");
            return;
        }
        Con_Printf("travel: open: %s %s, %d destination%s, gold %ld, row %d selected%s\n",
                   travel_services?"Travel:":"Silt Strider:",who,travel_count-1,travel_count==2?"":"s",
                   (long)AW_StateGet(&aw_state,AW_ITEM,"gold_001"),travel_choice+1,
                   key_dest==key_menu?"":"; the console or a window is over it");
        for(i=0;i<travel_count;i++){
            if(i==travel_count-1)Con_Printf("travel: row %d: Cancel\n",i+1);
            else if(travel_services)
                Con_Printf("travel: row %d: \"%s\" (map %s), %d gold, %d hour%s\n",i+1,travel_rows.rows[i].label,
                           travel_rows.rows[i].map,travel_price[i],travel_hours[i],travel_hours[i]==1?"":"s");
            else Con_Printf("travel: row %d: \"%s\" (silt strider)\n",i+1,travel_label(i));
        }
        return;
    }
    if(Q_strcasecmp(word,"ride") && Q_strcasecmp(word,"close")){
        Con_Printf("travel: usage: dbg travel [status / ride ROW / close] (ROW: its number or its destination)\n");return;
    }
    if(!travel_open){
        Con_Printf("travel: %s: FAILED: the travel menu is not open%s\n",word,
                   travel_pending?" yet (it opens at the next frame)":"");
        return;
    }
    if(key_dest!=key_menu){
        Con_Printf("travel: %s: FAILED: the console or a window is over the travel menu (it takes no key)\n",word);return;
    }
    if(!Q_strcasecmp(word,"close")){
        travel_press(K_ESCAPE);
        if(travel_open)Con_Printf("travel: close: FAILED: the menu stayed open after Escape\n");
        else Con_Printf("travel: close: done\n");
        return;
    }
    {
        char words[160],why[160],label[AW_TRAVEL_LABEL],map[AW_TRAVEL_MAP];const char *labels[AW_TRAVEL_ROWS+4];
        int want,presses,before,price=0,hours=0;long gold;
        words[0]=0;
        for(i=2;i<Cmd_Argc() && strlen(words)+strlen(Cmd_Argv(i))+2<sizeof(words);i++){
            if(words[0])strcat(words," ");
            strcat(words,Cmd_Argv(i));
        }
        for(i=0;i<travel_count-1 && i<AW_TRAVEL_ROWS+4;i++)labels[i]=travel_label(i);
        if((want=AW_TravelPick(words,labels,i,why,sizeof(why)))<0){Con_Printf("travel: ride: FAILED: %s\n",why);return;}
        Q_snprintf(label,sizeof(label),"%s",labels[want]);
        Q_snprintf(map,sizeof(map),"%s",travel_services?travel_rows.rows[want].map:"");
        if(travel_services){price=travel_price[want];hours=travel_hours[want];}
        /* the Down arrow to the row, as the menu wraps (AW_TravelKey), each press checked */
        presses=(want-travel_choice+travel_count)%travel_count;
        for(i=0;i<presses;i++){
            before=travel_choice;travel_press(K_DOWNARROW);
            if(!travel_open || travel_choice!=(before+1)%travel_count){
                Con_Printf("travel: ride: FAILED: the Down arrow did not move the menu's row (row %d of %d, the menu %s)\n",
                           travel_choice+1,travel_count,travel_open?"open":"closed");
                return;
            }
        }
        gold=AW_StateGet(&aw_state,AW_ITEM,"gold_001");
        travel_press(K_ENTER);
        if(travel_open){
            Con_Printf("travel: ride: FAILED: \"%s\": %s\n",label,travel_message?travel_message:"the menu stayed open after Enter");
            return;
        }
        if(!travel_services){Con_Printf("travel: ride: done: \"%s\" (silt strider): the arrival loads\n",label);return;}
        if(gold-AW_StateGet(&aw_state,AW_ITEM,"gold_001")!=price){
            Con_Printf("travel: ride: FAILED: \"%s\" (map %s): refused before the fare was paid (the box says why)\n",label,map);
            return;
        }
        Con_Printf("travel: ride: done: \"%s\" (map %s), %d gold paid, %d hour%s: the arrival loads\n",label,map,price,hours,
                   hours==1?"":"s");
    }
}
/* aw_debug_torch.c: the player leaves the census office (the opening hands over control). */
void (*aw_scene_census_exit)(void);
/* Object state (v0.0.51, aw_mwhost.c sets it; NULL without the scripts): 1 when a script that reads OnActivate
 * takes the use of the object REFERENCE (the original's rule); the door then waits for the script's Activate. */
int (*aw_scene_intercept)(unsigned reference);
/* CORPSE-LOOT-60: aw_corpse.c sets them (aw_inventory.h) */
int (*aw_corpse_prompt)(char *line,int size,const char **name);
int (*aw_corpse_use)(void);
/* WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69 (aw_crime.c): 1 = refused to the player in werewolf form, the game's line shown.
 * Declared here and by its maker, not in a header a stage keys. */
int AW_CrimeWerewolfRefuse(const char *what);
/* INVISIBILITY-NEVER-BROKEN-75 (gamerules75): the player's activation ends his Invisibility (aw_cast.c
 * break_invisibility sets it; NULL, as in a fixture: nothing ends). Declared here and where it is set, not in a header
 * a stage keys. */
void (*aw_scene_invisibility_break)(struct edict_s *actor,const char *cause);
static int use_link(int i,int far);
int AW_SceneUse(void) {
    int i,kind;
    if(AW_PlayerDead())return 1;   /* dead: nothing is used (the key is spent) */
    i=0;
    if(pending || door_ready || recall_ready)return 1;
    /* HUD-TEXTS-OVERLAP-67: E acts on the frame's one focus, the thing the title and the action line show: a person
     * (his body, his ride, else QC's talk after this returns 0), an item or plant, a load door, a hinged door */
    kind=focus_kind();
    /* INVISIBILITY-NEVER-BROKEN-75 (gamerules75): an activation ends the player's Invisibility, whatever it then does (a
     * door, locked or not; a container; a person talked to, a body searched, a ride; an activator; an item or a plant;
     * a script that takes the use; a werewolf's refusal); E with nothing aimed at does not (OpenMW 0.53
     * activationhandlers.lua 46 removes it before every standard activation, player.cpp 188-206 only with a focus
     * object; read, not copied) */
    if(kind!=AW_FOCUS_NONE){
        const char *act=kind==AW_FOCUS_ACTOR?"a person or creature activated":kind==AW_FOCUS_THING?"an object activated":
                        "a door used";
        if(aw_scene_invisibility_break)aw_scene_invisibility_break(NULL,act);
    }
    if(aw_corpse_use && aw_corpse_use())return 1;    /* CORPSE-LOOT-60: a dead actor's body opens its inventory */
    if(!travel_by_talk() && travel_use())return 1;
    /* PRISON-SHIP-ITEMS-TAKEABLE-65: a plant is a container too (OpenMW 0.53 Container::activate refuses its harvest
     * while the Inventory window is not allowed) */
    /* WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69: a plant of the outdoor harvest that E would pick (the nearer one, or the only
     * thing aimed) is a container of the original: the player in werewolf form picks nothing, the game's refusal line
     * shown (aw_crime.c AW_CrimeWerewolfRefuse; the items, the rooms' containers and plants refuse in aw_inventory.c) */
    if(!npc_hint() && kind!=AW_FOCUS_DOOR && kind!=AW_FOCUS_HINGED && (!aw_inventory_allowed || aw_inventory_allowed()) &&
       sight_plant_aim()>=0 && (focus_plant_first || AW_InventoryAimDistance()<0) &&
       AW_CrimeWerewolfRefuse("container"))return 1;
    /* PLANT-BOX-AIM-69: a plant to pick nearer than the item or container (or inside its measured box) first */
    if(!npc_hint() && kind!=AW_FOCUS_DOOR && kind!=AW_FOCUS_HINGED &&
       (focus_plant_first?((!aw_inventory_allowed || aw_inventory_allowed()) && sight_plant_use()) || AW_InventoryUse():
        AW_InventoryUse() || ((!aw_inventory_allowed || aw_inventory_allowed()) && sight_plant_use())))return 1;
    i=kind==AW_FOCUS_DOOR?aimed_door():-1;
    /* an ordinary hinged door (aw_hinged_door.c), else nothing here */
    if(i<0)return kind==AW_FOCUS_HINGED && aw_hinged_use?aw_hinged_use():0;
    if(aw_scene_intercept && aw_scene_intercept(links[i].reference))return 1;
    return use_link(i,AW_UseAtRange(door_aim,USE_DOOR_REACH));   /* TELEKINESIS-EFFECT-73: at range */
}
static int script_use;   /* LOCK-TRAP-PROMPT-WORDS-75: the load door's use of this moment is a script's Activate */
/* A script's Activate on a load door of this map (aw_mwhost.c): the door's own use, as if the player used it. 0 when
 * REFERENCE is no door here. The row is the one the script names, never another door of the same doorway; its state
 * is not asked, as OpenMW 0.51 does not (mwscript/miscextensions.cpp OpActivate, InterpreterContext::executeActivation:
 * a script may activate a door it has switched off; DOOR-LOAD-DISABLED-STILL-USED-68). */
int AW_SceneActivate(unsigned reference) {
    int i;
    if(AW_PlayerDead() || pending || door_ready || recall_ready)return 0;
    /* the table of the frame the player stands in, not the one read last (DOOR-BANK-STREAMED-FRAME-51) */
    read_links_for(door_scene());
    for(i=0;i<count;i++)if(links[i].reference==reference && door_in_frame(&links[i])){
        /* never the player's refusal at a lock (LOCK-TRAP-PROMPT-WORDS-75: aw_load_door_lock's use 3); use_link reads
         * it once and clears it */
        script_use=1;
        return use_link(i,0);   /* a script's Activate: at hand (TELEKINESIS-EFFECT-73) */
    }
    return 0;
}
/* TELEKINESIS-EFFECT-73: the glow of a load door used at range, over its box (its point's surroundings without one) */
static void door_glow(const aw_scene_link_t *r) {
    vec3_t shift,lo,hi;int k;
    if(!aw_scene_glow)return;
    door_shift(shift);
    for(k=0;k<3;k++){lo[k]=(r->bounds?r->mins[k]:r->point[k]-8)+shift[k];hi[k]=(r->bounds?r->maxs[k]:r->point[k]+8)+shift[k];}
    aw_scene_glow(lo,hi,AW_EFFECT_TELEKINESIS,1.0f);
}
/* FAR (TELEKINESIS-EFFECT-73): the player's use past the use's own reach, through Telekinesis (only a locked or trapped
 * load door is aimed so): the door glows in the effect's colour for a second, its lock and trap act as at hand (a trap
 * going off at the door), and it takes no one through (OpenMW 0.53 mwclass/door.cpp 125-139, 184-192) */
static int use_link(int i,int far) {
    float duration;char path[40];int script=script_use;
    script_use=0;   /* LOCK-TRAP-PROMPT-WORDS-75: this use's alone (AW_SceneActivate sets it) */
    if(far)door_glow(&links[i]);
    if(!AW_StoryDoor(links[i].reference)){AW_UISubtitle("",links[i].reference==119513?"Finish registration and leave through the courtyard.":links[i].reference==113889?"Check the barrel beside the door first.":"Ask the captain about your duties first.",4);return 1;}
    if(AW_StoryRestricted() && !strcmp(links[i].target,"census") && aw_story.stage<AW_STAGE_OFFICE){AW_UISubtitle("","Speak to the dock guard first.",4);return 1;}
    /* a locked load door (DEBUG-GOD-LOCKED-DOORS-51): the key or god mode goes through, else the LockedDoor sound */
    /* LOCK-TRAP-PROMPT-WORDS-75: a script's Activate asks it as use 3 (no lockpick readied for it) */
    if(aw_load_door_lock && (script?aw_load_door_lock(links[i].reference,3):
                             aw_load_door_lock(links[i].reference,far?2:1)))return 1;
    if(far)return 1;   /* TELEKINESIS-EFFECT-73: no travel at range (door.cpp 184-192: a FailedAction, no sound) */
    if(!map_valid(links[i].target) || AW_SceneMapSize(links[i].target,path,sizeof(path))<0){
        /* A quick test build without interiors (aw_excluded.c): a friendly line, not a repair message. */
        if(AW_ContentExcludedSay("interiors",1)){AW_UISubtitle("","Area unavailable in this quick test build.",3);return 1;}
        if(AW_MiniwindActive()){AW_UISubtitle("",AREA_UNAVAILABLE,3);return 1;}
        /* SCENE-LOAD-FAIL-FALLBACK-67: a full build's door whose map is missing: the OK box names it (LF2) */
        Con_Printf("Door %u to %s: interior not found.\n",links[i].reference,links[i].target);
        via("door",links[i].reference);copy_name(load_via,sizeof(load_via),via_next);via_next[0]=0;
        /* "-": the bank's door to a room the build did not convert: named by its label */
        if(!strcmp(links[i].target,"-"))error_begin(&lerr,AW_LOADERR_NOT_ON_DISK,links[i].label,"");
        else error_begin(&lerr,map_valid(links[i].target)?AW_LOADERR_NOT_ON_DISK:AW_LOADERR_NOT_FOUND,links[i].target,
            links[i].label);
        refusal_show();load_via[0]=0;
        return 1;
    }
    if(!AW_SceneTargetBuilt(links[i].target)){
        /* the unbuilt-target guard: the map is here but its CHIM store (an expansion this build did not select) is
         * not, so nothing loads; said in game, never a load that stops the game */
        Con_Printf("Door to %s: its area is not in this build.\n",links[i].target);
        AW_UISubtitle("",AW_MiniwindActive()?AREA_UNAVAILABLE:"Area not in this build.",3);return 1;
    }
    if(AW_SceneRoomRefuse(links[i].target))return 1;   /* a CHIM room this start's Fast RAM cannot hold: nothing loads */
    if(AW_StoryRestricted() && links[i].reference==119659 && AW_StoryTransition(AW_STAGE_RELEASED) && aw_scene_census_exit)
        aw_scene_census_exit();
    duration=AW_DoorSound(links[i].reference,0);
    if(duration>0){
        opening_door=links[i];door_ready=realtime+(duration>1?1:duration);
    }else {door_close=links[i].reference;via("door",links[i].reference);load_scene(&links[i],0);}
    return 1;
}
/* Identity remains visible during speech; cooldown only controls playback. */
static const char *npc_hint(void)
{
    edict_t *e;
    e=npc_target();if(!e)return NULL;
    /* OPENING-SHIP-DOCK-ACTORS-ROLE-EXCLUDED-69: a person with a part in the opening shows its name like anyone (the
     * original shows a name for every person looked at); the talk prompt stays off for it through the talk rule
     * (aw_talk.c AW_TalkFacts), as its own script refuses the use key. Before, the role gave no name here. */
    return pr_strings+e->v.netname;
}
/* CONTAINER-WINDOW-59: 1 while the container strip is open (aw_cstrip.c sets it): no prompt or box under it */
int (*aw_cstrip_open_now)(void);
/* npc_interaction_layout_template_001: Morrowind name, console action below. */
/* HUD-TEXTS-OVERLAP-67: the one place the focus title is drawn under the view (or at the upper right, style 2) */
static void focus_title_draw(const char *title,int style) {
    if(title && *title && (!AW_UISpeakerAtRight() || style!=2))AW_UIObjectName(title,style);
}
/* PLANT-PICK-DIRECT-DEFAULT-69: the aimed plant the AmiWind pick takes (aw_inventory.c), NULL none */
const char *AW_PlacedPlantHint(int *owned);
/* LOCK-TRAP-PROMPT-WORDS-75 (the maintainer's wording, 18 December 2026): the action line of load door REFERENCE,
 * locked now (LOCKED 1) or not: by the lock's rules (aw_security.c AW_SecurityLockPrompt; the door's trap and its key
 * carried from aw_door_focus, aw_hinged_door.c AW_DoorFocus bits 2 and 4): a locked one "E: Open", "E: Unlock" with
 * its key, the attack key's "Pick lock" with a lockpick readied; a trapped one the attack key's "Disarm trap" with a
 * probe readied; else "E: Enter". Before, a locked one read "Locked". PROMPT-KEYS-BOUND-75: the key first, the one
 * bound to the use command (aw_textdef.c AW_TextUsePrompt); before, "Enter: E" with a fixed E. */
static const char *load_door_line(unsigned reference,int locked) {
    static char line[48];int flags=aw_door_focus?aw_door_focus(reference,NULL):0;const char *word=locked?"Open":"Enter";
    if(!locked && !(flags&2))return AW_TextUsePrompt(word,line,sizeof(line))?line:word;
    return AW_SecurityLockPrompt(locked,(flags&2)!=0,locked && (flags&4),word,line,sizeof(line))>=0?line:word;
}
/* PROMPT-KEYS-BOUND-75: a use prompt of WORD into the frame's buffer LINE ("E: Pick", "E: Talk": the bound use key),
 * WORD alone when it does not fit */
static const char *use_line(const char *word,char *line,int size){return AW_TextUsePrompt(word,line,size)?line:word;}
/* AIM-BOX-NO-WEIGHT-VALUE-72 (the maintainer's layout, 4 December 2026): in the AmiWind style the action row of an
 * aimed item carries its weight and value after the action, bottom right: "(E: Take)  Weight: 1.0  Value: 5", the
 * weight first, then the value, as the original's tooltip lists them (OpenMW 0.53 apps/openmw/mwclass/misc.cpp
 * getToolTipInfo 158-160), in the words of the Morrowind style's box (aw_inventory.c AW_InventoryFocus and
 * AW_PlacedFocus: sWeight, sValue). The weight keeps at least one decimal ("1.0"; 0.25 stays 0.25, never rounded); a
 * weight or a value of 0 is left out, as the tooltip leaves it out (apps/openmw/mwgui/tooltips.cpp getWeightString
 * 661-666, getValueString 675-680). Only the action is red when taking is a crime. A person's, a door's and a
 * container's rows are as before. */
/* the active-effect icons' box on the HUD this frame (aw_fxrow.c AW_FxRowInit binds it; screen.c draws the HUD before
 * the scene's lines): left, top, right and bottom in screen pixels, right and bottom one past the last; 0 when no icon
 * was drawn this frame */
int (*aw_fx_hud_box)(int *box);
#define ROW_LEFT 144   /* aw_hud.c HUD_RIGHT_X: the column right of the weapon and magic boxes */
/* the number of a focus line ("Weight: 0.25": "0.25"), NULL for none */
static const char *row_number(const char *line){
    const char *n=line?strrchr(line,' '):NULL;
    return n && n[1]?n+1:NULL;
}
static int row_zero(const char *n){for(;*n;n++)if(*n!='0' && *n!='.')return 0;return 1;}
/* The characters the row may hold at AT: from the right margin (vid.width-6, where the action ends) to ROW_LEFT, the
 * column the HUD's right-aligned rows keep to (aw_hud.c column_limit), or to one character right of the active-effect
 * icons when they share the row's band this frame (the debug HUD puts them under the name line: aw_fxrow.c hud_draw) */
static int row_columns(int at,int cw,int ch){
    int box[4],left=ROW_LEFT,room;
    if(aw_fx_hud_box && aw_fx_hud_box(box) && box[1]<at+ch && box[3]>at && box[2]+cw>left)left=box[2]+cw;
    room=(int)vid.width-6-left;
    return cw>0 && room>0?room/cw:0;
}
/* The item's parts after its action in ROW, each as "  PART", in turn while the row stays within COLUMNS: the first
 * that does not fit is left out whole with every part after it, as the status line below is left out whole when it
 * does not fit below the view (a number cut short would read as another number). The action itself is drawn as it
 * always was. WEIGHT and VALUE are the focus row's lines. */
static void row_parts(char *row,int size,int columns,const char *weight,const char *value){
    char part[2][56];const char *n;int i,k=0,len=(int)strlen(row),add;
    if((n=row_number(weight))!=NULL && !row_zero(n))Q_snprintf(part[k++],sizeof(part[0]),"%s%s",weight,strchr(n,'.')?"":".0");
    if((n=row_number(value))!=NULL && !row_zero(n))Q_snprintf(part[k++],sizeof(part[0]),"%s",value);
    for(i=0;i<k;i++){
        add=2+(int)strlen(part[i]);
        if(len+add>columns || len+add>=size)return;
        Q_snprintf(row+len,(size_t)(size-len),"  %s",part[i]);len+=add;
    }
}
void AW_SceneDraw(void) {
    /* the pick's action line, the mushrooms' and the plants' (PLANT-PICK-DIRECT-DEFAULT-69) */
    static char pick_action[24],talk_action[24];
    static int red=-1;int i,y,w,cw,npc=0,steal=0,ami=AW_SceneNameLabelsAmiWind(),focus_owned=0,kind,placed=0,k,lines,level=0;
    int item_row=0,acted;   /* AIM-BOX-NO-WEIGHT-VALUE-72: the action row is an item's; the action's characters */
    const char *state[2];
    /* DOOR-TRAPS-NOT-SPRUNG-55: the door whose name is the frame's title (1 a load door, REF; 2 the hinged door the hint
     * named), for its box's lock and trap lines */
    int door_box=0,door_level=0;unsigned door_ref=0;
    char line[80],take[48],focus_weight[48],focus_value[48];edict_t *driver;const char *name=NULL,*action=NULL,*focus_title=NULL;extern int scr_copyeverything;
    const char *who;
    focus_weight[0]=focus_value[0]=0;
    /* The two name-label styles are exclusive (INFO-BOX-TEXT-CUT-62): AmiWind draws only the title and the action
     * below the view, Morrowind only the framed box. HUD-TEXTS-OVERLAP-67: ONE title a frame, the frame's focus's:
     * WHO is the person's (or the item's, the plant's) name; an object's own title (a door, a placed item) replaces it,
     * never beside it on the same spot. */
    who=ami?AW_SceneTargetName():NULL;
    /* OPENING-REGRESSION-64: no use prompt or focus box while a script holds the player (DisablePlayerControls) */
    /* DBG-NOCLIP-USE-PROMPT-HIDDEN-75: none in noclip either unless dbg noclip use on (AW_UseLineShown); the use there
     * reaches containers, items and plants, as the line then shows (a door's and a person's aim is the walk's only:
     * door_along, aimed_in, AW_NPCTargetReach) */
    if(key_dest!=key_game || pending || AW_IntroUse() || !AW_ControlAllowed(AW_CONTROL_PLAYER) || AW_PlayerDead() || !sv.active || (aw_cstrip_open_now && aw_cstrip_open_now()) ||
       svs.maxclients!=1 || !svs.clients || cls.state!=ca_connected ||
       !AW_UseLineShown(svs.clients[0].edict->v.movetype==MOVETYPE_WALK,svs.clients[0].edict->v.movetype==MOVETYPE_NOCLIP,
                        noclip_use.value!=0)){focus_title_draw(who,(int)target_style.value);return;}
    kind=focus_kind();
    driver=travel_target();
    /* FOCUS-BOX-58: an aimed ground item or door within the activation distance gets the original's framed box.
     * FOCUS-BOX-NO-ACTORS-58: a creature or a person gets none: their name already shows under the view; aimed at
     * one, no item box shows either. */
    /* INFO-BOX-TEXT-CUT-62: the box is the Morrowind name-label style only (aw_name_labels 0), for every kind of
     * target and then instead of the title and action below the view; the AmiWind style (the default) shows the
     * aimed item's or container's title below the view with its action line and draws no box. */
    {
        const char *focus_name;
        /* HUD-TEXTS-OVERLAP-67: a door that has the focus takes the title; no placed thing's beside it */
        /* PLANT-BOX-AIM-69: nor the container's when the plant to pick is the focus (its name is the plant's) */
        if(!driver && !npc_hint() && kind!=AW_FOCUS_DOOR && kind!=AW_FOCUS_HINGED && !focus_plant_first &&
           (AW_InventoryFocus(&focus_name,focus_weight,focus_value,sizeof(focus_weight),&focus_owned) ||
            (placed=AW_PlacedFocus(&focus_name,focus_weight,focus_value,sizeof(focus_weight),&focus_owned))))
            focus_title=focus_name;
    }
    if(!driver && aw_corpse_prompt && aw_corpse_prompt(take,sizeof(take),&name)){action=take;npc=1;}   /* CORPSE-LOOT-60 */
    else if(driver){name=pr_strings+driver->v.netname;action=use_line("Talk",talk_action,sizeof(talk_action));npc=1;}
    /* STEAL-PROMPT-58: an aimed takeable item (its name is in the focus box): "E: Take", or "E: Steal" in red */
    else if(!npc_hint() && kind!=AW_FOCUS_DOOR && kind!=AW_FOCUS_HINGED && !focus_plant_first &&
            AW_ItemPrompt(take,sizeof(take),&steal)){
        /* the AmiWind style puts the item's or container's title with its action line below the view */
        if(focus_title && (!ami || !AW_InventoryHint())){name=focus_title;npc=0;}else{name="";npc=1;}
        action=take;
        /* AIM-BOX-NO-WEIGHT-VALUE-72: an item's weight and value lines go on its row; a container's lines are its lock
         * and trap (AW_PlacedFocus gives the weight and value to an item alone), kept for its status line */
        item_row=focus_title && !(placed && AW_PlacedFocusState(&level));
    }
    /* PLANT-PICK-DIRECT-DEFAULT-69: a plant the AmiWind pick takes (aw_inventory.c plant_pick): its name as an object's
     * title (the focus box in the Morrowind style), the mushrooms' action line, red when picking it is theft */
    else if(!npc_hint() && kind!=AW_FOCUS_DOOR && kind!=AW_FOCUS_HINGED && !focus_plant_first &&
            (name=AW_PlacedPlantHint(&steal))!=NULL){
        if(focus_title)name=focus_title;
        action=use_line("Pick",pick_action,sizeof(pick_action));npc=0;}
    else if(!npc_hint() && kind!=AW_FOCUS_DOOR && kind!=AW_FOCUS_HINGED && (!aw_inventory_allowed || aw_inventory_allowed()) &&
            (name=sight_plant_hint())!=NULL){
        action=use_line("Pick",pick_action,sizeof(pick_action));npc=1;}
    else if(!AW_OpeningHint(&name,&action)){
        i=kind==AW_FOCUS_DOOR?aimed_door():-1;   /* HUD-TEXTS-OVERLAP-67: never a door behind the person shown */
        if(i>=0){
            name=links[i].label[0]?links[i].label:!strcmp(links[i].target,"seyda")?"Seyda Neen":"Imperial Prison Ship";
            action=!AW_StoryDoor(links[i].reference)?"Locked - finish duties":
                AW_StoryRestricted() && !strcmp(links[i].target,"census") && aw_story.stage<AW_STAGE_OFFICE?"Speak to dock guard":
                aw_load_door_lock && aw_load_door_lock(links[i].reference,0)?load_door_line(links[i].reference,1):
                !map_valid(links[i].target)?(AW_ContentExcluded("interiors")?"Area unavailable":"Interior unavailable"):
                load_door_line(links[i].reference,0);
            door_box=1;door_ref=links[i].reference;
        }else if(kind==AW_FOCUS_HINGED && aw_hinged_hint && aw_hinged_hint(&name,&action)){
            door_box=2;
        }else{ name=npc_hint();if(name){
            eval_t *voice;edict_t *target=npc_target();npc=1;
            voice=target?GetEdictFieldValue(target,"aw_voice"):NULL;
            /* TALK-PROMPT-RULES: the name stays; the talk option only when the actor can be talked to (aw_talk.c,
             * the same rule as E) */
            if(aw_can_talk?target && aw_can_talk(target):voice && voice->string && pr_strings[voice->string])
                action=use_line("Talk",talk_action,sizeof(talk_action));
            /* OPENING-SHIP-DOCK-ACTORS-ROLE-EXCLUDED-69: a person with a part in the opening has its name here, never
             * the talk action (the talk rule refuses it; this also holds without that rule, in a fixture) */
            if(action && target && (voice=GetEdictFieldValue(target,"aw_intro_role"))!=NULL && voice->_float)
                action=NULL;
        } }
    }
    if(!name && focus_title)name=focus_title;   /* a placed thing with no action of its own: its title still shows */
    /* HUD-TEXTS-OVERLAP-67: the person's (the item's, the plant's) name, unless an object's own title replaces it below */
    if(ami && (npc || !name || !*name))focus_title_draw(who,(int)target_style.value);
    if(!name)return;
    if(!ami){
        /* Morrowind: the box only (the item's or container's weight, value and lock lines when it is the focus row) */
        const char *shown=*name?name:focus_title;
        if(shown && *shown){
            if(focus_title && shown==focus_title)AW_UIFocusBox(shown,focus_weight,focus_value,focus_owned);
            else{
                /* DOOR-TRAPS-NOT-SPRUNG-55: a door's box says its lock level while it is locked and that it is trapped
                 * (OpenMW 0.53 mwclass/door.cpp getToolTipInfo 282-291), with the words of a container's box; any
                 * other title alone */
                /* the door's state asked first, its level then passed (FOCUS-BOX-NO-TRAPPED-WORD-75: both in one call's
                 * arguments, the level was read before the call that sets it, 0, and a locked door's box lacked its
                 * lock level line) */
                int flags=door_box && aw_door_focus?aw_door_focus(door_box==1?door_ref:0,&door_level):0;
                lines=flags && AW_DoorFocusLines(flags,door_level,focus_weight,focus_value,sizeof(focus_weight));
                AW_UIFocusBox(shown,lines?focus_weight:NULL,lines?focus_value:NULL,0);
            }
        }
        return;
    }
    y=r_refdef.vrect.y+r_refdef.vrect.height;
    if((int)vid.height-y<20+AW_ConsoleCharHeight())return;
    if(!npc && *name)focus_title_draw(name,(int)label_style.value);   /* the object's title: WHO was not drawn */
    /* FOCUS-BOX-NO-TRAPPED-WORD-75: below the action line, in brackets, what the Morrowind style's box says of a locked
     * or trapped container or door besides its name (OpenMW 0.53 mwclass/container.cpp getToolTipInfo 250-259, door.cpp
     * 282-291: the lock level while locked, Trapped while trapped, no Security needed to see either), as one status
     * line in the game's words (AW_FocusStateLine): "(Locked, level 50)", "(Trapped)", "(Locked, level 50, trapped)"
     * (the maintainer's wording, 18 December 2026); before, a trapped one said only its action. An item's weight and
     * value follow its action on the action row (AIM-BOX-NO-WEIGHT-VALUE-72, row_parts). */
    lines=0;
    if(placed && focus_title && name==focus_title)lines=AW_PlacedFocusState(&level);
    else if(door_box && aw_door_focus)lines=aw_door_focus(door_box==1?door_ref:0,&level);
    k=0;
    if(action)state[k++]=action;
    if(lines && AW_FocusStateLine(lines,level,focus_weight,sizeof(focus_weight)))state[k++]=focus_weight;
    if(!k)return;
    cw=AW_ConsoleCharWidth();
    if(steal && red<0)red=AW_UIColor(220,40,40);   /* the focus box's red name (aw_ui.c AW_UIFocusBox) */
    for(lines=0;lines<k;lines++){
        int at=y+19+lines*AW_ConsoleCharHeight();
        if(lines && at+AW_ConsoleCharHeight()>(int)vid.height)break;   /* the status line when it fits below the view */
        Q_snprintf(line,sizeof(line),"(%s)",state[lines]);acted=(int)strlen(line);
        if(item_row && state[lines]==action)
            row_parts(line,sizeof(line),row_columns(at,cw,AW_ConsoleCharHeight()),focus_weight,focus_value);
        w=strlen(line)*cw;
        for(i=0;line[i];i++){
            /* the action red when using the target is a crime (STEAL-PROMPT-58); its state lines and the item's weight
             * and value never */
            if(steal && state[lines]==action && i<acted)AW_ConsoleCharacterRed(vid.width-w-6+i*cw,at,(unsigned char)line[i],red);
            else AW_ConsoleCharacter(vid.width-w-6+i*cw,at,(unsigned char)line[i]);
        }
    }
    scr_copyeverything=1;
}
static void door_status(void) {
    int i;vec3_t eye,local,shift,forward,right,up,hit,delta;trace_t tr;edict_t *p;
    if(!sv.active)return;
    read_links_for(door_scene());door_shift(shift);p=svs.clients[0].edict;
    VectorAdd(p->v.origin,p->v.view_ofs,eye);eye[2]-=AW_MoveEyeDrop(p);
    VectorSubtract(eye,shift,local);AngleVectors(cl.viewangles,forward,right,up);
    Con_Printf("Doors %ld of %s / aimed %ld / eye %ld %ld %ld / pitch %ld\n",(long)count,door_scene(),
        (long)aimed_door(),(long)eye[0],(long)eye[1],(long)eye[2],(long)cl.viewangles[0]);
    for(i=0;i<count;i++)if(!strcmp(door_scene(),links[i].source)) {
        /* the use's reach, Telekinesis's included for a door with a box (TELEKINESIS-EFFECT-73, aimed_door) */
        if(!door_hit(&links[i],local,forward,hit,links[i].bounds?USE_DOOR_REACH+use_extra:USE_DOOR_REACH)){
            Con_Printf("Door %ld outside aim/reach\n",(long)i);continue;}
        if(door_off(&links[i])){Con_Printf("Door %ld (%lu) switched off by a script\n",(long)i,(unsigned long)links[i].reference);continue;}
        VectorAdd(hit,shift,hit);
        VectorSubtract(hit,eye,delta);tr=SV_Move(eye,vec3_origin,vec3_origin,hit,MOVE_NOMONSTERS,p);
        Con_Printf("Door %ld hit %ld %ld %ld distance100 %ld clear1000 %ld solid %ld\n",
            (long)i,(long)hit[0],(long)hit[1],(long)hit[2],(long)(Length(delta)*100),
            (long)(tr.fraction*1000),(long)tr.startsolid);
    }
}
/* Narrow interior landings need a local floor test, not the exterior's wide
 * four-direction square. Source door destinations may start above their floor;
 * allow a bounded downward search when the standing head intersects a hatch. */
/* The standing-spot search shared by arrivals and dbg unstuck; the same rule as
 * tools/arrival_spot.py, which checks every town arrival at build time. A spot
 * needs a walkable floor, a clear standing hull and dry feet (never water). */
/* One spot of that rule: the floor under PREFERRED moved by DX DY, searched from 8 above to 24 below it lowered by
 * DROP; 1 with POINT filled when that floor is walkable, the standing hull clear (of bodies too) and the feet dry. */
static int standing_try(edict_t *p,const vec3_t preferred,float dx,float dy,int drop,vec3_t point) {
    vec3_t top,bottom,feet;trace_t tr;
    VectorCopy(preferred,top);top[0]+=dx;top[1]+=dy;top[2]+=8-drop;
    VectorCopy(top,bottom);bottom[2]-=32;
    tr=SV_Move(top,p->v.mins,p->v.maxs,bottom,MOVE_NORMAL,p);
    if(tr.startsolid || tr.allsolid || tr.fraction==1 || tr.plane.normal[2]<AW_WALKABLE_Z)return 0;
    VectorCopy(tr.endpos,point);point[2]+=.25f;
    tr=SV_Move(point,p->v.mins,p->v.maxs,point,MOVE_NORMAL,p);
    if(tr.startsolid || tr.allsolid)return 0;
    VectorCopy(point,feet);feet[2]+=p->v.mins[2]+1;
    return SV_PointContents(feet)==CONTENTS_EMPTY;
}
/* MOURNHOLD-BAZAAR-UNDER-WATER-67 (the v0.0.67-dev3 image): BELOW, for a teleport whose first landing was far under
 * its asked height (arrival_hold_begin), a first pass takes no spot BESIDE the asked point that is higher than the
 * asked height: there that is a wall top, a roof or an arch ridge, never where the player was put. The Great Bazaar's
 * arrival (mh0002 local 1018 -660, 13 units from the district's gate to the Plaza) has the standing box inside the
 * gate's wall at every height from the street up, and the search's first spot was the 16-unit try east at drop 0, the
 * flat top of that wall at 122.75 (GetPos 490), while the street lies 16 units north at 91.08 (GetPos 364, the street
 * at 297). The original sets the player at the marker and he comes down onto the floor under it (OpenMW 0.51
 * World::adjustPosition: a trace down from just above the position). The asked point itself keeps the 8 units above
 * it; when the first pass finds nothing the search takes any spot, as before. Every other arrival (a door, a room, a
 * being, dbg unstuck) keeps the one pass: there a floor a few units above the asked point beside it is common and
 * right (the A/B on the dev3 image's 6,210 room arrivals: the first pass for all of them moved 58, and yurt arrivals
 * of 3 people under their floor), and tools/arrival_spot.py, which the build's checks use, is that one pass. */
static int standing_search(edict_t *p,const vec3_t preferred,vec3_t point,int below) {
    int i,drop,pass;
    static int offsets[9][2]={{0,0},{16,0},{-16,0},{0,16},{0,-16},{16,16},{-16,16},{16,-16},{-16,-16}};
    for(pass=below?0:1;pass<2;pass++)for(drop=0;drop<=64;drop+=8)for(i=0;i<9;i++)
        if(standing_try(p,preferred,(float)offsets[i][0],(float)offsets[i][1],drop,point) &&
           (pass || !i || point[2]<=preferred[2]))return 1;
    return 0;
}
static int standing_spot(edict_t *p,const vec3_t preferred,vec3_t point) {
    return standing_search(p,preferred,point,0);
}
static void install_spot(edict_t *p,const vec3_t point) {
    VectorCopy(point,p->v.origin);VectorCopy(point,p->v.oldorigin);VectorCopy(vec3_origin,p->v.velocity);
    p->v.flags=(int)p->v.flags&~FL_ONGROUND;SV_LinkEdict(p,false);
}
/* DOOR-ARRIVAL-INSIDE-ACTOR-66: an arrival never leaves the player inside an actor. The arrival's own check above
 * keeps clear of the bodies that stand there at that moment, but outdoors (CHIM) the scene's actors join after it:
 * queued with the arrival ring, spawned over the next ticks, then each moved to where the save's changes left it
 * (aw_actors.c SpawnOne, ApplyLoaded). So a wandering guard left by the census office's street door in Seyda Neen
 * (reference 128967, 8 units from its arrival point 266 36 55) came back onto the player. For a few seconds after a
 * door, a teleport or a crossing, while the player still stands where it arrived, each frame asks whether a body
 * overlaps the player's box; the first one found steps the player once to the nearest clear standing spot beside the
 * point: the standing-spot rule above, 16 then 32 units out, the directions away from the body first, on the same
 * side of every wall (a straight sweep of the standing box from the point, bodies left out, meets nothing). The
 * original and OpenMW 0.51 put the player on the marker and leave the overlap to the physics, which the body rule
 * (world.c AW_BodyOverlap) follows too, so the player could walk out anyway; this step is AmiWind's, so the view
 * never starts inside the actor. aw_arrival_clear 0: no step (the overlap stays, walkable out). Not saved. */
cvar_t aw_arrival_clear={"aw_arrival_clear","1",false,false,1};
#define ARRIVAL_WATCH_SECONDS 3
static struct {int on;vec3_t at;double until;} arrival_watch;
static int arrival_step_off(edict_t *p,const edict_t *body,vec3_t point) {
    static const float dirs[8][2]={{1,0},{-1,0},{0,1},{0,-1},{.7071f,.7071f},{-.7071f,.7071f},{.7071f,-.7071f},
                                   {-.7071f,-.7071f}};
    vec3_t from;float away[2],score[8];int order[8],i,j,k,r,drop;trace_t tr;
    VectorCopy(p->v.origin,from);
    away[0]=from[0]-body->v.origin[0];away[1]=from[1]-body->v.origin[1];
    for(i=0;i<8;i++){score[i]=dirs[i][0]*away[0]+dirs[i][1]*away[1];order[i]=i;}
    for(i=1;i<8;i++)for(j=i;j>0 && score[order[j]]>score[order[j-1]];j--){k=order[j];order[j]=order[j-1];order[j-1]=k;}
    for(r=16;r<=32;r+=16)for(drop=0;drop<=16;drop+=8)for(i=0;i<8;i++){
        k=order[i];
        if(!standing_try(p,from,dirs[k][0]*r,dirs[k][1]*r,drop,point))continue;
        tr=SV_Move(from,p->v.mins,p->v.maxs,point,MOVE_NOBODIES,p);
        if(tr.startsolid || tr.allsolid || tr.fraction<1)continue;
        return 1;
    }
    return 0;
}
/* every frame (AW_SceneTick): nothing unless an arrival is being watched, then one pass over the edicts' boxes */
static void arrival_clear_tick(void) {
    edict_t *p,*body;vec3_t point;eval_t *ref;
    if(!arrival_watch.on)return;
    if(pending || !sv.active || svs.maxclients!=1 || !svs.clients || !(p=svs.clients[0].edict) || p->free ||
       !aw_arrival_clear.value || p->v.movetype!=MOVETYPE_WALK || p->v.health<=0 || sv.time>arrival_watch.until ||
       fabs(p->v.origin[0]-arrival_watch.at[0])>4 || fabs(p->v.origin[1]-arrival_watch.at[1])>4){
        arrival_watch.on=0;return;   /* moved on: walking out is the body rule's */
    }
    if(!(body=AW_BodyOverlapping(p)))return;
    arrival_watch.on=0;
    ref=GetEdictFieldValue(body,"aw_ref");
    if(arrival_step_off(p,body,point)){
        install_spot(p,point);
        Con_Printf("Arrival: %s (ref %ld) stood on the arrival point; the player stands beside it at %ld %ld %ld.\n",
            body->v.netname?pr_strings+body->v.netname:"a body",ref?(long)ref->_float:0L,
            (long)point[0],(long)point[1],(long)point[2]);
    }else Con_Printf("Arrival: %s (ref %ld) stands on the arrival point and no clear spot is beside it; the player can "
        "walk out.\n",body->v.netname?pr_strings+body->v.netname:"a body",ref?(long)ref->_float:0L);
}
/* MOURNHOLD-BAZAAR-UNDER-WATER-67: an arrival by coordinates with a height (a named outdoor place, dbg tp X Y Z,
 * Position) lands on the first surface at or below that height (AW_MapPlaceBelow). The asked height names the floor,
 * so a landing more than ARRIVAL_HOLD_DROP below it is wrong. In Mournhold's Great Bazaar (dbg tp greatbazaar, mh0002
 * local 1018 -660, asked 102) the standing box at the asked point is inside the district's gate wall from the street
 * up, so the first search's clear start steps down through the street (its top at 91, the first clear start at 56)
 * and the player falls through the empty space under the district onto the water surface at 0 (v0.0.67-dev2: under
 * the water; measured on the dev3 image's own collision, tools/chim/collision.py FrameScene: the same landing with
 * every frame loaded, so not a floor that comes late). Such a landing first asks the standing-spot search at the
 * asked point (the search a door's arrival uses, with the first pass BELOW above: never a wall top beside the point
 * while a floor not above the asked height is there), and its spot sets the player down at once: the Bazaar's street
 * 16 units north, 1018 -644 91 (GetPos 364, the street at 297 and 67 over it; the dev3 hold had set him on the wall
 * top). Without a spot the player is held at the asked point (no gravity), each frame asks that search again (a
 * floor that comes with the ring), and the first answer sets him down. After ARRIVAL_HOLD_SECONDS without
 * one the player is put back where the first search had found a surface and let go (the placement as it was before:
 * a point over open water or deep ground keeps its landing, a few seconds later). A landing at the asked floor is
 * never touched (every settlement of the teleport picker). aw_arrival_hold 0: no hold. Not saved. */
cvar_t aw_arrival_hold={"aw_arrival_hold","1",false,false,1};
#define ARRIVAL_HOLD_DROP 64
#define ARRIVAL_HOLD_SECONDS 8
static struct {int on;vec3_t first;double until;} arrival_hold;
static void arrival_hold_begin(edict_t *p,const vec3_t asked) {
    vec3_t at,point,first;
    if(!aw_arrival_hold.value || p->v.movetype!=MOVETYPE_WALK)return;
    if(p->v.origin[2]+p->v.mins[2]>=asked[2]-ARRIVAL_HOLD_DROP)return;   /* landed at the asked floor */
    VectorCopy(p->v.origin,first);
    at[0]=asked[0];at[1]=asked[1];at[2]=asked[2]-p->v.mins[2]+1;
    if(standing_search(p,at,point,1)){
        install_spot(p,point);
        Con_Printf("Arrival: the first surface under %ld %ld is %ld below the asked height %ld; the player stands on the "
            "floor at the asked point, %ld %ld %ld.\n",(long)asked[0],(long)asked[1],
            (long)(asked[2]-(first[2]+p->v.mins[2])),(long)asked[2],(long)point[0],(long)point[1],(long)point[2]);
        return;
    }
    VectorCopy(first,arrival_hold.first);
    install_spot(p,at);p->v.movetype=MOVETYPE_NONE;
    arrival_hold.on=1;arrival_hold.until=sv.time+ARRIVAL_HOLD_SECONDS;
    Con_Printf("Arrival: the first surface under %ld %ld is %ld below the asked height %ld; holding the player there "
        "until the floor is loaded.\n",(long)asked[0],(long)asked[1],
        (long)(asked[2]-(arrival_hold.first[2]+p->v.mins[2])),(long)asked[2]);
}
static void arrival_hold_tick(void) {
    edict_t *p;vec3_t point;
    if(!arrival_hold.on)return;
    if(pending || !sv.active || svs.maxclients!=1 || !svs.clients || !(p=svs.clients[0].edict) || p->free ||
       p->v.movetype!=MOVETYPE_NONE){arrival_hold.on=0;return;}
    if(standing_search(p,p->v.origin,point,1)){
        arrival_hold.on=0;install_spot(p,point);p->v.movetype=MOVETYPE_WALK;
        Con_Printf("Arrival: the floor is loaded; the player stands at %ld %ld %ld.\n",
            (long)point[0],(long)point[1],(long)point[2]);
        return;
    }
    if(sv.time<=arrival_hold.until)return;
    arrival_hold.on=0;install_spot(p,arrival_hold.first);p->v.movetype=MOVETYPE_WALK;
    Con_Printf("Arrival: no floor came under the asked point in %ld seconds; the player is at the first surface "
        "found, %ld %ld %ld.\n",(long)ARRIVAL_HOLD_SECONDS,(long)arrival_hold.first[0],(long)arrival_hold.first[1],
        (long)arrival_hold.first[2]);
}
int AW_InteriorPlace(edict_t *p,vec3_t preferred) {
    vec3_t point;
    if(standing_spot(p,preferred,point)) {
        install_spot(p,point);
        Con_Printf("Interior spawn: %ld %ld %ld\n",(long)point[0],(long)point[1],(long)point[2]);return 1;
    }
    Con_Printf("Interior spawn blocked; use dbg noclip to inspect.\n");return 0;
}
/* Debug recovery uses CHIM's checked arrival floor, after loading its ring.
 * A refused destination restores collision residency around the unchanged player. */
int AW_RecoverPlace(edict_t *p,vec3_t preferred) {
    if(Chim_Active()) {
        if(aw_chim_spawn)aw_chim_spawn(preferred);
        if(AW_InteriorPlace(p,preferred))return 1;
        if(aw_chim_spawn)aw_chim_spawn(p->v.origin);
        return 0;
    }
    if(AW_Interior())return AW_InteriorPlace(p,preferred);
    return AW_PlacePlayer(p,preferred);
}
/* dbg unstuck: the nearest clear standing spot below or beside the player
 * (then one storey up); never into a wall or water, otherwise nothing moves. */
int AW_Unstuck(edict_t *p) {
    vec3_t point,above;
    if(!p)return 0;
    VectorCopy(p->v.origin,above);above[2]+=32;
    if(!standing_spot(p,p->v.origin,point) && !standing_spot(p,above,point)) {
        Con_Printf("No clear standing spot near here; fly clear in noclip or use dbg recover.\n");return 0;
    }
    install_spot(p,point);p->v.movetype=MOVETYPE_WALK;noclip_anglehack=false;
    Con_Printf("Unstuck: %ld %ld %ld\n",(long)point[0],(long)point[1],(long)point[2]);return 1;
}
/* WET-ARRIVAL (v0.0.68; SothaSilTeleport on the v0.0.67 image bd761b8): a room arrival whose point lies in the
 * room's water. The standing-spot search wants dry feet, and the whole floor of "Sotha Sil, Outer Flooded Halls"
 * lies under its water (the floor at feet -15.8, the water at 0), so the script's PositionCell point, the door from
 * the Inner Flooded Halls and dbg tp to a being there all fell through to AW_MapPlace, which stood the player on the
 * top of the hall's own mesh, outside the hall (GetPos 331 for the line's -37). The original sets the player at the
 * marker; OpenMW 0.51 (World::adjustPosition, forced for the player by PositionCell) brings him down onto the floor
 * under it, through the water; a door does that only while the player is not swimming there. So in a room the point
 * is taken, when the dry search finds nothing there and: it lies in the room's box; the standing box is clear there
 * (not in solid geometry); its feet are in water (then the point itself: the player wades or swims there, as the
 * original sets him), or, its feet in the air, the walkable floor the box meets within the dry search's own reach
 * under it (WET_REACH) has its feet in water (then that floor: the door marker over a flooded floor); and that water
 * is open to the air (the box swept straight up reaches a height where its head is out of the water: never the void
 * under a floor). Bodies do not count here (an actor on the point is the arrival watch's,
 * DOOR-ARRIVAL-INSIDE-ACTOR-66). A point in solid
 * geometry, outside the room box, in dry air over no floor, or in water closed above still falls back as before;
 * every arrival with a dry spot is unchanged (the dry search runs first). Outdoors this does not apply: there a
 * teleport with a height whose standing box has its feet in the water swims at the point (aw_spawn.c water_place,
 * SWIM-PLAYER-DOES-NOT-STAY-AT-DEPTH-68), and one over the water keeps the surface rule. The build's mirror:
 * tools/arrival_spot.py wet_spot, tools/tp_arrivals.py in-water. */
#define WET_REACH 88    /* standing_try's deepest floor under the point: 24 under the last drop of 64 */
static int wet_arrival(edict_t *p,const vec3_t arrival,vec3_t point) {
    vec3_t at,low,feet,high;trace_t tr;int k;
    if(!AW_Interior() || !sv.worldmodel)return 0;
    for(k=0;k<3;k++)if(!(arrival[k]>sv.worldmodel->mins[k] && arrival[k]<sv.worldmodel->maxs[k]))return 0;
    VectorCopy(arrival,at);
    tr=SV_Move(at,p->v.mins,p->v.maxs,at,MOVE_NOBODIES,p);
    if(tr.startsolid || tr.allsolid)return 0;
    VectorCopy(at,point);VectorCopy(at,feet);feet[2]+=p->v.mins[2]+1;
    if(SV_PointContents(feet)!=CONTENTS_WATER){
        VectorCopy(at,low);low[2]-=WET_REACH;
        tr=SV_Move(at,p->v.mins,p->v.maxs,low,MOVE_NOBODIES,p);
        if(tr.fraction>=1 || tr.plane.normal[2]<AW_WALKABLE_Z)return 0;
        VectorCopy(tr.endpos,point);point[2]+=.25f;
        VectorCopy(point,feet);feet[2]+=p->v.mins[2]+1;
        if(SV_PointContents(feet)!=CONTENTS_WATER)return 0;
    }
    VectorCopy(point,high);high[2]=sv.worldmodel->maxs[2];
    tr=SV_Move(point,p->v.mins,p->v.maxs,high,MOVE_NOBODIES,p);
    if(tr.startsolid || tr.allsolid)return 0;
    VectorCopy(tr.endpos,high);high[2]+=p->v.maxs[2]-1;
    return SV_PointContents(high)==CONTENTS_EMPTY;
}
/* ROOM-ARRIVAL-STAND-NO-SPOT-67, a load door into water closed above (v0.0.68; Old Mournhold: Forgotten Sewer: once a
 * crank has raised the water to 400 the trap door's marker lies in the flooded hall under the other trap door, and the
 * player was set back at the room's spawn beside the same trap door). The original and OpenMW 0.51 put the player at
 * the door's marker (ActionTeleport; World::adjustPosition is skipped while the player swims there). WET-ARRIVAL above
 * also asks that the water is open to the air, because a script's point or a dbg tp point may lie in the void under a
 * floor, where a CHIM room's world is water everywhere under its plane. A load door's own marker is the game's data,
 * set where a player can be: it is taken in the water, open to the air or not, when it lies in the room box, the
 * standing box is clear there (not in solid geometry) and its feet are in water. Only a door's link (next.reference,
 * the door bank's row); a script's PositionCell and dbg tp keep the open-water rule. */
static int door_wet_arrival(edict_t *p,const vec3_t arrival,vec3_t point) {
    vec3_t at,feet;trace_t tr;int k;
    if(!next.reference || !AW_Interior() || !sv.worldmodel)return 0;
    for(k=0;k<3;k++)if(!(arrival[k]>sv.worldmodel->mins[k] && arrival[k]<sv.worldmodel->maxs[k]))return 0;
    VectorCopy(arrival,at);
    tr=SV_Move(at,p->v.mins,p->v.maxs,at,MOVE_NOBODIES,p);
    if(tr.startsolid || tr.allsolid)return 0;
    VectorCopy(at,feet);feet[2]+=p->v.mins[2]+1;
    if(SV_PointContents(feet)!=CONTENTS_WATER)return 0;
    VectorCopy(at,point);
    return 1;
}
/* A scene arrival tries the requested point, then (a room's water, WET-ARRIVAL above) the point in the water, then
 * the scene's own spawn point (the town default), then the highest clear floor at the requested XY (a map
 * teleport tries that first). If all fail the player stays at the spawn point,
 * which is also the stuck-recovery anchor: never the frame origin under the
 * sea (VIVEC-ARENA-TP-ARRIVAL-32). */
static int arrival_place(edict_t *p,const vec3_t arrival,int jump) {
    vec3_t spawn,point;int dry;
    VectorCopy(p->v.origin,spawn);
    if(jump && AW_MapPlace(p,arrival))return 1;
    dry=standing_spot(p,arrival,point);
    if(!dry && !jump && wet_arrival(p,arrival,point)) {
        install_spot(p,point);
        Con_Printf("Interior spawn: %ld %ld %ld (in the room's water: no dry floor at the arrival)\n",
            (long)point[0],(long)point[1],(long)point[2]);return 1;
    }
    if(!dry && !jump && door_wet_arrival(p,arrival,point)) {
        install_spot(p,point);
        Con_Printf("Interior spawn: %ld %ld %ld (the door's marker, in the room's water closed above)\n",
            (long)point[0],(long)point[1],(long)point[2]);return 1;
    }
    if(dry ||
       ((spawn[0]!=arrival[0] || spawn[1]!=arrival[1] || spawn[2]!=arrival[2]) && standing_spot(p,spawn,point))) {
        install_spot(p,point);
        Con_Printf("Interior spawn: %ld %ld %ld\n",(long)point[0],(long)point[1],(long)point[2]);return 1;
    }
    if(!jump && AW_MapPlace(p,arrival))return 1;
    install_spot(p,spawn);
    Con_Printf("Arrival blocked: staying at the scene spawn; use dbg unstuck or dbg noclip.\n");return 0;
}
/* An explicit debug scene restart owns no old door/cell arrival or voice tail. */
void AW_SceneCancelTransition(void) {
    pending=region_crossing=map_jump=crossing_view_ready=shroompicker_view=0;
    door_ready=0;door_close=0;recall_ready=0;S_CancelSceneVoice();arrival_watch.on=0;arrival_hold.on=0;
    memset(&hand_snapshot,0,sizeof(hand_snapshot));hand_clock_ready=0;
    AW_TorchResetAnimation();
}
void AW_SceneSignon(void) {
    /* COMBAT-MUSIC-PLAYGROUND-SILENT-69: a game map is signed on, so play begins: the menu's title music ends here */
    if(sv.active && !cls.demoplayback)AW_MusicPlayBegins();
    if(shroompicker_view==2){
        shroompicker_view=0;
        if(sv.active && svs.maxclients==1 && svs.clients && svs.clients[0].edict &&
           cls.state==ca_connected && !cls.demoplayback && cls.signon==SIGNONS &&
           !strcmp(sv.name,next.target)){
            edict_t *p=svs.clients[0].edict;
            /* Apply after signon, not as a queued aw_aim that map loading can
             * consume too early. Keep the exact tested downward viewing angle. */
            cl.viewangles[0]=shroompicker_pitch;cl.viewangles[1]=shroompicker_yaw;cl.viewangles[2]=0;
            VectorCopy(cl.viewangles,p->v.angles);VectorCopy(cl.viewangles,p->v.v_angle);
            V_StopPitchDrift();
        }
    }
    if(hand_clock_ready){
        hand_clock_ready=0;
        if(sv.active && svs.maxclients==1 && svs.clients && svs.clients[0].edict &&
           cls.state==ca_connected && !cls.demoplayback && cls.signon==SIGNONS &&
           !strcmp(sv.name,next.target))AW_TorchRestoreAnimation(hand_torch_time);
        else AW_TorchResetAnimation();
    }
    if(!crossing_view_ready)return;
    crossing_view_ready=0;
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !svs.clients[0].edict ||
       cls.state!=ca_connected || cls.demoplayback || cls.signon!=SIGNONS ||
       strcmp(sv.name,next.target)){S_CancelSceneVoice();return;}
    VectorCopy(crossing_angles,cl.viewangles);
    cl.nodrift=crossing_nodrift;cl.pitchvel=crossing_pitchvel;
    cl.driftmove=crossing_driftmove;cl.laststop=cl.time+crossing_laststop;
    S_EndSceneVoice();
}
/* CHIM: the chunk ring around the arrival point is loaded before the
 * clearance search (chim/chim_world.c sets it only when its data exists). */
void (*aw_chim_spawn)(vec3_t);
/* Type 1 cell crossings (CHIM's window of region frames, "chim crossing 1";
 * docs/chim/CELL_CROSSINGS.md): a crossing between two region frames the
 * window holds streams instead of loading the next map. The running map keeps
 * its name and its coordinates (the session's); the frame the player stands
 * in is the logical scene: its region map name and the offset from its own
 * coordinates to the session's. Every other crossing (towns, doors, dbg tp,
 * a frame the window does not hold) changes the level as before. */
int (*aw_chim_cross)(const float *origin,int *cx,int *cy);
int (*aw_chim_recentre)(int cx,int cy,const float *d,int apply);
static char logical_map[16];
static vec3_t logical_offset;
static int logical_used;		/* a streamed crossing since the map started */
/* The scene the player stands in: the logical frame after a streamed
 * crossing, else the running map (aw_remote.c's state file). */
const char *AW_SceneName(void){return logical_map[0]?logical_map:sv.active?sv.name:"none";}
static const char *door_scene(void){return logical_map[0]?logical_map:sv.name;}
static void door_shift(vec3_t shift){
    if(logical_map[0]){VectorCopy(logical_offset,shift);}
    else {VectorCopy(vec3_origin,shift);}
}
static int door_in_frame(const aw_scene_link_t *r){return !logical_map[0] || !strcmp(logical_map,r->source);}
/* The walk log's map column (aw_profile.c) after a streamed crossing:
 * maps/<scene>; NULL: the client's world model as before. */
const char *AW_SceneWalkModel(void){
    static char path[MAX_QPATH+8];
    if(!logical_used || !sv.active)return NULL;
    sprintf(path,"maps/%s",AW_SceneName());return path;
}
/* A recentre ("chim crossing recentre 1", a test setting; design note weak
 * point 5): the server's and the client's positions move by d first
 * (aw_debug.c AW_SessionShift, set by the engine at start-up), then CHIM's own
 * (aw_chim_recentre). NULL: no recentre. */
void (*aw_session_shift)(const float *d);
static int world_destination(const float *origin,char *target,float *arrival){
    float local[3];int k;
    for(k=0;k<3;k++)local[k]=origin[k]-logical_offset[k];
    return AW_WorldDestination(logical_map[0]?logical_map:sv.name,local,target,arrival);
}
static int stream_cross(edict_t *p,aw_scene_link_t *r){
    int cx,cy,k,how,moved=0;double t0=Sys_FloatTime();float d[3];
    if(!aw_chim_cross || AW_TerrainId(r->target)<0 || !(how=aw_chim_cross(p->v.origin,&cx,&cy)))return 0;
    copy_name(logical_map,sizeof(logical_map),r->target);logical_used=1;
    for(k=0;k<3;k++)logical_offset[k]=p->v.origin[k]-r->arrival[k];
    VectorCopy(logical_offset,d);d[2]=0;
    if(how==2 && aw_session_shift && aw_chim_recentre && aw_chim_recentre(cx,cy,d,0)){
        /* The entered frame's coordinates become the session's (CHIM agreed on the offset): the
         * map's name follows (saves, doors and the crossing checks read its coordinates from here on). */
        aw_session_shift(d);
        if((moved=aw_chim_recentre(cx,cy,d,1))!=0){
            copy_name(sv.name,sizeof(sv.name),r->target);
            logical_map[0]=0;VectorCopy(vec3_origin,logical_offset);
        }
    }
    Con_Printf("Scene ready: %s, 0 ms, streamed crossing (type 1%s), CHIM frame %ld %ld, %ld us\n",r->target,
        moved?", recentred":"",(long)cx,(long)cy,(long)((Sys_FloatTime()-t0)*1e6));
    return 1;
}
/* GODMODE-LAVA-DEATH-62 round three (the v0.0.64-dev1 check: tgm, then dbg tp into the Red Mountain lava pool, and
 * the player died): a map change spawns a fresh player edict whose flags the game code sets, so god mode was lost on
 * every teleport, door and load. The switch is kept here (Host_God_f sets it) and put back on each spawn; New Game
 * clears it (aw_debug.c registers the reset). Not saved, as before. */
int aw_godmode_kept;
void (*aw_tp_being_arrive)(void);   /* aw_tpplaces.c AW_TpBeingArrive (bound by AW_TpPlacesInit) */
/* aw_tpplaces.c being_tick (DBG-TP-BEING-RESIDENT-NOT-FOUND-69): a being arrival that waits for its being to join */
void (*aw_tp_being_tick)(void);
/* DBG-HORS-AFTER-CENSUS-67: the bare 'dbg aw hors' from the main menu runs again in play once its quick start has
 * arrived (hors_command); New Game drops it (the scene module's reset below). DBG-HORS0-SCRIPTED-STATE-73: 'dbg aw hors
 * 0' too: 1 the bare form, 2 the 0 form */
static int hors_after_start;
/* DBG-AW-ENDGAME-START-72: the same for 'dbg aw nerevarine' (nerevarine_command) */
static int nerevarine_after_start;
/* LANDING-SANITY-75 (aw_landing.c, dbg landing): each spawn's arrival, as the load asked for it (aw_landing.h
 * AW_LAND_ASKED_) and where the spawn placed the player (before a being arrival's step beside its being), for the
 * landing check to judge once he has settled. Why: up to v0.0.75-dev12 a load that set him at the scene's spawn, on a
 * floor above or far under the asked point said so only in its console line at the spawn ("placed ... instead",
 * "Arrival blocked"), and nothing looked at where he ended once he had settled; the maintainer decided on 2026-12-21
 * (v0.0.75-dev11) that an unusual landing is a warning with its place, never a failure. Recorded only while the check
 * is on (its frame hook set): off, one pointer test a spawn and one a frame. Nothing here moves him. */
void (*aw_landing_tick)(void);   /* aw_landing.c: each frame (AW_SceneTick) while dbg landing is on, else NULL */
static struct {unsigned long count;int kind;vec3_t asked,placed;char via[96];} arrived;
static void arrival_record(edict_t *p,int kind) {
    if(!aw_landing_tick)return;
    arrived.count++;arrived.kind=kind;
    if(kind==AW_LAND_ASKED_NONE){VectorCopy(p->v.origin,arrived.asked);}   /* VectorCopy is a braced macro */
    else {VectorCopy(next.arrival,arrived.asked);}
    VectorCopy(p->v.origin,arrived.placed);
    copy_name(arrived.via,sizeof(arrived.via),load_via[0]?load_via:"no way recorded");
}
/* the count of spawns recorded so far, and the last one's arrival (any pointer may be NULL) */
unsigned long AW_SceneArrival(int *kind,float asked[3],float placed[3],char *via,int size) {
    if(kind)*kind=arrived.kind;
    if(asked)VectorCopy(arrived.asked,asked);
    if(placed)VectorCopy(arrived.placed,placed);
    if(via && size>0)copy_name(via,size,arrived.via);
    return arrived.count;
}
void AW_SceneSpawn(edict_t *p) {
    int placed=0;float eye;
    arrival_watch.on=0;arrival_hold.on=0;
    map_loading=0;crossing_refused[0]=0;   /* the map arrived (SCENE-LOAD-FAIL-FALLBACK-67) */
    place_of_last_game=0;   /* DAGOTH-UR-CAVERN-VANISHES-72: the place now loaded is this game's */
    aw_scene_error_forced=0;   /* AW-RECOVER: a test aid's failure that did not come is not kept for a later error */
    aw_scene_purge_test=0;     /* MEMORY-EMERGENCY-PURGE-64: the same for dbg mempurge test */
    if(mem_retry && pending && !strcmp(sv.name,next.target)){
        mem_retry=0;aw_scene_mem_retry_loads++;
        Con_Printf("Memory: %s loaded on the retry after the emergency purge.\n",sv.name);
    }
    if(aw_godmode_kept)p->v.flags=(float)((int)p->v.flags|FL_GODMODE);
    area_last_ok=0;frame_last_ok=0;frame_refused[0]=frame_mark_map[0]=0;
    logical_map[0]=0;VectorCopy(vec3_origin,logical_offset);logical_used=0;
    /* Quake's stuck recovery returns to oldorigin, which a fresh client edict
     * leaves at the frame origin; anchor it at the scene spawn instead. */
    VectorCopy(p->v.origin,p->v.oldorigin);
    /* the draw distance at the arrival point first, so the CHIM ring is primed at it (REGIONAL-DRAW-DISTANCE-68) */
    AW_DrawDistanceArrive(pending && !strcmp(sv.name,next.target)?next.arrival:p->v.origin);
    if(aw_chim_spawn)aw_chim_spawn(pending && !strcmp(sv.name,next.target)?next.arrival:p->v.origin);
    if(region_crossing && (!pending || strcmp(sv.name,next.target)))S_CancelSceneVoice();
    crossing_view_ready=0;hand_clock_ready=0;door_ready=0;recall_ready=0;
    if(!region_crossing)AW_UISubtitle("","",0);
    if(pending && !strcmp(sv.name,next.target)) {
        /* LANDING-SANITY-75: what this load asked for (map_jump is cleared below): a camera mark or a region crossing
         * the very place, a teleport with a height its first floor at or below, one without the highest floor at x y,
         * any other load (a door, travel, a room's point) its marker */
        int asked=map_jump==3 || (!map_jump && region_crossing)?AW_LAND_ASKED_EXACT:map_jump==2?AW_LAND_ASKED_HEIGHT:
                  map_jump==1?AW_LAND_ASKED_XY:AW_LAND_ASKED_MARKER;
        if(map_jump){
            extern const char *aw_map_place_failure;
            /* 3: a camera mark on its map (AW_SceneShot): the exact point, noclip. */
            if(map_jump==3){
                VectorCopy(next.arrival,p->v.origin);VectorCopy(next.arrival,p->v.oldorigin);
                VectorCopy(vec3_origin,p->v.velocity);SV_LinkEdict(p,false);placed=1;
            }else
            placed=(map_jump==2 && AW_MapPlaceBelow(p,next.arrival)) || arrival_place(p,next.arrival,1);
            /* Said when the player did not land at the asked XY (the fallbacks
             * use the scene spawn), with why the map placement failed. */
            if(placed && (fabs(p->v.origin[0]-next.arrival[0])>48 || fabs(p->v.origin[1]-next.arrival[1])>48))
                Con_Printf("Debug teleport: %s at %ld %ld (map %s); placed at %ld %ld %ld instead.\n",
                    (char *)(aw_map_place_failure[0]?aw_map_place_failure:"no standing spot"),(long)next.arrival[0],(long)next.arrival[1],
                    sv.name,(long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2]);
            if(!placed){
                Con_Printf("Debug teleport target has no clear standing surface; using scene spawn.\n");
                AW_UISubtitle("DEBUG TELEPORT","Target blocked; using scene spawn.",5);
            }
            p->v.movetype=crossing_movetype==MOVETYPE_NOCLIP?MOVETYPE_NOCLIP:MOVETYPE_WALK;
            noclip_anglehack=p->v.movetype==MOVETYPE_NOCLIP;
            /* a height was asked and the landing is far below it: held until the floor is loaded */
            if(map_jump==2 && placed)arrival_hold_begin(p,next.arrival);
            map_jump=0;
        }else if(region_crossing){
            VectorCopy(next.arrival,p->v.origin);VectorCopy(next.arrival,p->v.oldorigin);
            VectorCopy(crossing_angles,p->v.angles);VectorCopy(crossing_velocity,p->v.velocity);
            p->v.movetype=crossing_movetype;p->v.fixangle=1;SV_LinkEdict(p,false);placed=1;
        }else placed=arrival_place(p,next.arrival,0);
        arrival_record(p,asked);   /* dbg landing: where the spawn placed him, before a being arrival's step */
        p->v.angles[0]=0;p->v.angles[1]=next.yaw;p->v.angles[2]=0;p->v.fixangle=1;
        shroompicker_view=shroompicker_view && placed?2:0;
        if(shroompicker_view){
            p->v.angles[0]=shroompicker_pitch;p->v.angles[1]=shroompicker_yaw;
            VectorCopy(p->v.angles,p->v.v_angle);
        }
        if(region_crossing){
            VectorCopy(crossing_angles,p->v.angles);
            VectorCopy(crossing_angles,p->v.v_angle);
            crossing_view_ready=1;
        }
        p->v.health=health;
        /* Host_Spawn_f serializes weapon model/frame immediately after this
         * callback, before the first visible arrival or QC player tick. */
        if(AW_HandSnapshotRestore(&hand_snapshot,p,sv.time))hand_clock_ready=1;
        else {AW_TorchResetAnimation();Con_Printf("Hand transition state not restored.\n");}
        memset(&hand_snapshot,0,sizeof(hand_snapshot));
        Con_Printf("Scene ready: %s, %ld ms, %ld hunk bytes, arrival %s\n",sv.name,
            (long)((Sys_FloatTime()-started)*1000),(long)(Hunk_LowMark()+Hunk_HighMark()),placed?"checked":"blocked");
#ifdef AMIGA
        /* CHIM-SEYDA-BALMORA-LOAD-HANG-43: the memory line at Scene ready (E6) and the load trace's dump (when on) */
        {extern void AW_LoadTraceSceneReady(const char *);AW_HeapAuditPhase(sv.name,"scene-ready");AW_LoadTraceSceneReady("scene ready");}
#endif
        AW_MusicSceneEvent("scene-enter");pending=0;AW_StreamTransitionReady();
        arrival_watch.on=placed;    /* DOOR-ARRIVAL-INSIDE-ACTOR-66: the point is taken at the end of the spawn */
        load_recovered(p);load_from.valid=0;
        if(aw_scene_followers)aw_scene_followers(p,0);    /* the followers that came along arrive beside the player */
        if(aw_tp_being_arrive)aw_tp_being_arrive();       /* dbg tp to a being: beside it, facing it (DBG-TP-TO-NPC-66) */
        if(hors_after_start){   /* DBG-HORS-AFTER-CENSUS-67; the form given (DBG-HORS0-SCRIPTED-STATE-73) */
            Cbuf_AddText(hors_after_start==2?"aw_debug_hors 0\n":"aw_debug_hors\n");hors_after_start=0;
        }
        if(nerevarine_after_start){nerevarine_after_start=0;Cbuf_AddText("aw_debug_nerevarine\n");}   /* DBG-AW-ENDGAME-START-72 */
    } else {
        if(aw_scene_followers)aw_scene_followers(p,-1);   /* another map loaded (a load, a restart): none come along */
        pending=shroompicker_view=0;memset(&hand_snapshot,0,sizeof(hand_snapshot));AW_TorchResetAnimation();
        load_recovering=0;load_from.valid=0;
        /* PLAYER-HEALTH-OVER-MAX-63: the game's own spawn gives Quake's 100; the player's health is the sheet's (a new
         * sheet starts at its maximum, (Strength + Endurance) / 2), never above that maximum; a load sets its own
         * after this (AW_SaveSpawn) and an arrival through a door keeps what it had (above) */
        if(aw_character.valid && aw_character.maximum[0]>0)
            p->v.health=aw_character.current[0]>0 && aw_character.current[0]<=aw_character.maximum[0]?
                aw_character.current[0]:aw_character.maximum[0];
        if(AW_Interior() || AW_TownFlag(sv.name,AW_TOWN_GROUND_PLACE) || AW_TerrainId(sv.name)>=0)AW_InteriorPlace(p,p->v.origin);
        else AW_PlacePlayer(p,p->v.origin);
        arrival_record(p,AW_LAND_ASKED_NONE);   /* dbg landing: a saved game sets his place after this; nothing asked */
    }
    AW_IntroSpawn();AW_OpeningSpawn();if(aw_hinged_spawn)aw_hinged_spawn();AW_SaveSpawn();AW_InventorySpawn();if(!harvest_follow(p,1))AW_HarvestSpawn();
    if(recover_step==2 && !pending)recover_arrived(p);   /* AW-RECOVER: the autosave's map arrived, its position set */
    if(aw_combat_scene)aw_combat_scene();
    AW_GallerySpawn(p);if(aw_companion_scene)aw_companion_scene(p);region_crossing=map_jump=0;
    if(aw_gym_spawn)aw_gym_spawn(p);   /* STATS-GYM-73: the gym's arrival and the return from it, after the gallery's */
    if(AW_CharacterLoad() && (eye=AW_CharacterEyeHeight())>0)p->v.view_ofs[2]=eye+p->v.mins[2];
    /* The partial-area build's notice, in the game's own message box, once the
     * quick start has arrived (the build's data file, aw_miniwind.c). */
    if(quick_screen){
        quick_screen=0;
        if(AW_QuickCharOpen(AW_QC_ALL|AW_QC_VOICE,quick_screen_done))quick_notice=0;
    }
    if(quick_notice && AW_MiniwindActive()){
        quick_notice=0;AW_UISubtitle(AW_Miniwind()->title,AW_Miniwind()->features,15);
        miniwind_boot();
    }
    if(arrival_watch.on){VectorCopy(p->v.origin,arrival_watch.at);arrival_watch.until=sv.time+ARRIVAL_WATCH_SECONDS;}
    AW_HeapAuditReport(sv.worldmodel?sv.worldmodel->name:sv.name);
}
void AW_SceneTick(void) {
    if(travel_pending && key_dest==key_game){
        edict_t *e=travel_pending;travel_pending=NULL;
        if(!e->free){travel_from=e;travel_use();travel_from=NULL;}
    }
    aw_scene_link_t r;edict_t *p;
    if(!sv.active)play_now=0;   /* AW-RECOVER: no game running (the main menu): an error is no error in play */
    if(aw_loadfail_tick)aw_loadfail_tick();
    tp_held_tick();     /* DBG-TP-DURING-LOAD-66: a dbg tp typed during the load runs now that it has arrived */
    arrival_hold_tick();    /* MOURNHOLD-BAZAAR-UNDER-WATER-67: an arrival held until its floor is loaded */
    arrival_clear_tick();   /* DOOR-ARRIVAL-INSIDE-ACTOR-66: an actor that joined onto the arrival point */
    if(aw_landing_tick)aw_landing_tick();   /* dbg landing (LANDING-SANITY-75): NULL while off, the default */
    if(aw_tp_being_tick)aw_tp_being_tick();   /* dbg tp to a being that joins after the arrival (outdoors) */
    AW_NPCFloorRetry();
    if(!pending && aw_hinged_tick)aw_hinged_tick(host_frametime);   /* nothing unless a door turns */
    if(!pending && aw_objpose_tick)aw_objpose_tick();   /* nothing unless a room loads or a group's end waits */
    if(!pending && sv.active && cls.state==ca_connected && cls.signon==SIGNONS &&
       key_dest==key_game && svs.maxclients==1 && svs.clients && (p=svs.clients[0].edict))
        AW_StreamTick(AW_CellChangeMethod()==2?AW_RegionAhead(p->v.origin,p->v.velocity,
            intro_docks_variant.value==2 && aw_story.stage>=AW_STAGE_SHIP && aw_story.stage<=AW_STAGE_OFFICE,AW_StreamLookahead()):NULL);
    if(door_ready){
        if(!sv.active || strcmp(door_scene(),opening_door.source)){door_ready=0;return;}
        if(realtime>=door_ready){
            door_ready=0;door_close=opening_door.reference;via("door",opening_door.reference);load_scene(&opening_door,0);
        }
        return;
    }
    if(recall_ready && recall_held_tick())return;   /* MARK-RECALL-73: a Recall held for its sounds, as a door */
    if(door_close && !pending && cls.state==ca_connected && cls.signon==SIGNONS){
        AW_DoorSound(door_close,1);door_close=0;
    }
    if(pending || !sv.active || cls.state!=ca_connected || cls.signon!=SIGNONS || key_dest!=key_game ||
       svs.maxclients!=1 || !svs.clients || !(p=svs.clients[0].edict) ||
       p->v.health<=0 || (p->v.movetype!=MOVETYPE_WALK && p->v.movetype!=MOVETYPE_NOCLIP))return;
    play_spot_take(p);  /* where an error in play loads the place again (AW_SceneHostError) */
    harvest_follow(p,0);
    if(area_hold(p))return;
    memset(&r,0,sizeof(r));
    if(AW_SectionDestination(sv.name,p->v.origin,r.target)){
        VectorCopy(p->v.origin,r.arrival);
    }else if(AW_StoryRestricted() || !world_destination(p->v.origin,r.target,r.arrival)){
        VectorCopy(p->v.origin,frame_last);frame_last_ok=1;   /* inside the scene: where a refused crossing returns */
        if(!AW_RegionCrossing(p->v.origin,intro_docks_variant.value==2 && aw_story.stage>=AW_STAGE_SHIP && aw_story.stage<=AW_STAGE_OFFICE))return;
        copy_name(r.target,sizeof(r.target),sv.name);VectorCopy(p->v.origin,r.arrival);
    }else if(AW_SceneFrameRefuse(p,r.target))return;   /* a CHIM frame this start's Fast RAM cannot hold */
    else if(stream_cross(p,&r))return;
    r.yaw=p->v.angles[1];
    /* The displayed local view can differ from the last rounded movement
     * packet. Preserve it and its drift policy across the client-state reset. */
    VectorCopy(cl.viewangles,crossing_angles);
    crossing_nodrift=cl.nodrift;crossing_pitchvel=cl.pitchvel;
    crossing_driftmove=cl.driftmove;crossing_laststop=cl.laststop-cl.time;
    VectorCopy(p->v.velocity,crossing_velocity);crossing_movetype=p->v.movetype;
    region_crossing=1;
    load_scene(&r,1);
    /* a crossing refused before leaving (a damaged or too big map, SCENE-LOAD-FAIL-FALLBACK-67): the player stays at
     * the last spot inside the map he is in; the box said why once */
    if(!pending && crossing_refused[0] && !strcmp(crossing_refused,r.target) && frame_last_ok){
        VectorCopy(frame_last,p->v.origin);VectorCopy(frame_last,p->v.oldorigin);
        p->v.velocity[0]=p->v.velocity[1]=0;SV_LinkEdict(p,false);
    }
    if(!pending)region_crossing=0;
}
/* A partial-area build holds the player inside the town's CHIM frame: past
 * the union of its region cores (the frame's edge, AW_RegionAt) lies an area
 * the build does not hold. The player stays at the last spot 32 units clear of
 * the edge and the message box says so. Normal builds, legacy region maps,
 * interiors and noclip are never held. Returns 1 while holding. */
static int area_inside(const float *o) {
    static const float step[4][2]={{32,0},{-32,0},{0,32},{0,-32}};float q[3];int i;
    for(i=0;i<4;i++){
        q[0]=o[0]+step[i][0];q[1]=o[1]+step[i][1];q[2]=o[2];
        if(AW_RegionAt(q,-1,NULL,0)==-1)return 0;
    }
    return 1;
}
static int area_hold(edict_t *p) {
    if(!AW_MiniwindActive() || p->v.movetype!=MOVETYPE_WALK || AW_RegionAt(p->v.origin,-1,NULL,0)==-2)return 0;
    if(area_inside(p->v.origin)){VectorCopy(p->v.origin,area_last);area_last_ok=1;return 0;}
    if(area_last_ok){
        VectorCopy(area_last,p->v.origin);VectorCopy(area_last,p->v.oldorigin);
        p->v.velocity[0]=p->v.velocity[1]=0;SV_LinkEdict(p,false);
    }
    if(realtime>=area_said+3 || realtime<area_said){area_said=realtime;AW_UISubtitle("",AREA_UNAVAILABLE,3);}
    return 1;
}
/* Help line built from the town table, so new teleport towns appear without
 * editing this text (DEBUG-TP-TOWN-NAMES-32). */
static void scene_help(void) {
    char names[256];
    /* Only what this disk has: a pure-CHIM disk offers its CHIM towns. */
    if(AW_TeleportDestinations(names,sizeof(names)))
        Con_Printf("During play: dbg tp %s/<map name>, dbg tp X Y [Z] (original coordinates); dbg tp opens the menu.\n",names);
    else Con_Printf("During play: dbg tp <map name> or dbg tp X Y [Z] (original coordinates); no town on this disk.\n");
}
/* dbg tp NAME for a place no town name reaches: teleport-names.txt in the game data (config/teleport-names.txt,
 * checked by the builder), one "name|map|x y z|yaw|label" per line; the arrival is where the game's own door into the
 * place puts the player. A map of "global" is an outdoor place: x y z are original Morrowind global coordinates, z the
 * height to land at or below (the route of dbg tp X Y Z). A map of "-" is a place this image does not hold (the
 * expansions' arrivals, tools/expansion_arrivals.py, DBG-TP-EXPANSION-ARRIVALS-66): its label says why and the caller
 * moves nothing. A map of "being" is a person or creature (DBG-TP-LORDVIVEC-69: dbg tp lordvivec): the label is its
 * record id, x y z and the yaw are unused, and the caller takes the list's own Beings row of that id (beside it,
 * facing it). 1 with R filled when NAME is listed and its map is valid (or "-", "global" or "being"). */
static int named_place(const char *name,aw_scene_link_t *r) {
    FILE *f;char line[192],key[24],map[16],label[96];float x,y,z,yaw;int found=0;
    COM_FOpenFile("teleport-names.txt",&f);
    if(!f)return 0;
    if(!fgets(line,sizeof(line),f) || (strcmp(line,"AWTN1\n") && strcmp(line,"AWTN1\r\n"))){fclose(f);return 0;}
    while(!found && fgets(line,sizeof(line),f)) {
        if(line[0]=='#')continue;
        if(Q_sscanf(line,"%23[^|]|%15[^|]|%f %f %f|%f|%95[^\r\n]",key,map,&x,&y,&z,&yaw,label)!=7)continue;
        if(Q_strcasecmp(key,(char *)name) ||
           (strcmp(map,"being") && strcmp(map,"global") && strcmp(map,"-") && !map_valid(map)))continue;
        memset(r,0,sizeof(*r));copy_name(r->target,sizeof(r->target),map);copy_name(r->label,sizeof(r->label),label);
        r->arrival[0]=x;r->arrival[1]=y;r->arrival[2]=z;r->yaw=yaw;found=1;
    }
    fclose(f);return found;
}
static int roulette_room(const char *name,aw_scene_link_t *r,char *title,int size,long *cell);
/* DBG-TP-DOORLIST-NO-ARRIVAL-LINE-63: a room reached through a town's door list says where the player arrives, as
 * the room-start path below does (its title from the map's header, else the map name) */
static void door_list_arrival(const char *s,const aw_scene_link_t *l) {
    aw_scene_link_t t;char title[96];long cell;
    if(!roulette_room(s,&t,title,sizeof(title),&cell))copy_name(title,sizeof(title),s);
    Con_Printf("%s: at its door's arrival %ld %ld %ld.\n",title,(long)l->arrival[0],(long)l->arrival[1],(long)l->arrival[2]);
}
static void scene_command(void) {
    aw_scene_link_t r;const char *s=Cmd_Argv(1);char path[40];int i,size;
    if(!Q_strcasecmp((char *)s,"seydaneen") || !Q_strcasecmp((char *)s,"seyda") ||
       !Q_strcasecmp((char *)s,"town"))s="town";
    else if(!Q_strcasecmp((char *)s,"ship") || !Q_strcasecmp((char *)s,"prisonship"))s="ship";
    /* Short names (DEBUG-TP-TOWN-NAMES-32): "vivec" is the whole city when this disk holds it
     * (vivec_city, one CHIM frame), else the Arena canton; "arena" is the Arena canton. */
    else if(!Q_strcasecmp((char *)s,"vivec") && AW_TownFind("vivec_city")>=0 &&
            AW_SceneMapSize("vivec_city",NULL,0)>=124)s="vivec_city";
    else if((!Q_strcasecmp((char *)s,"vivec") || !Q_strcasecmp((char *)s,"arena")) &&
            AW_TownFind("vivec_arena")>=0)s="vivec_arena";
    else{
        for(i=0;i<AW_MAP_COUNT;i++)if(!Q_strcasecmp((char *)s,(char *)AW_MapName(i))){s=AW_MapName(i);break;}
        if(i==AW_MAP_COUNT)for(i=0;i<AW_TOWN_COUNT;i++)if(!Q_strcasecmp((char *)s,(char *)AW_Town(i)->name)){s=AW_Town(i)->name;break;}
    }
    /* A test build without a game yet (main menu, boot console): a town loads as the quick start. */
    if(!sv.active && Cmd_Argc()==2 && AW_MiniwindActive() && AW_TownFind(s)>=0 && (AW_Town(AW_TownFind(s))->flags&AW_TOWN_TELEPORT)){
        Cbuf_AddText((char *)va("aw_quick_start town %s\n",s));return;
    }
    if(!sv.active && Cmd_Argc()==2){
        Con_Printf("dbg tp needs a game running: New Game first%s.\n",AW_MiniwindActive()?", or aw_quick_start":"");return;
    }
    /* a named place (teleport-names.txt: dbg tp heartchamber) */
    /* listed there, a town's map name too takes its street arrival (balmora: the map start was a roof edge,
     * TPNAMES-HEIGHTS-56); a map name not listed loads its map as before */
    if(sv.active && Cmd_Argc()==2 && strcmp(s,"ship") && strcmp(s,"town") && named_place(s,&r)){
        /* a person or creature (DBG-TP-LORDVIVEC-69: dbg tp lordvivec, Vivec in his palace): the label is its record
         * id; its Beings row of the list is taken as the box takes it (aw_tpplaces.c AW_TpBeingByIdGo: beside it,
         * facing it). A disk whose list has no such row says so through the one dbg tp refusal path; nothing moves. */
        if(!strcmp(r.target,"being")){
            if(AW_TpBeingByIdGo(r.label))return;
            Con_Printf("dbg tp %s: %s is not in this disk's teleport list; player state unchanged.\n",s,r.label);
            tp_refused(AW_LOADERR_NOT_ON_DISK,s,r.label,NULL,"the being is not in this disk's teleport list");return;
        }
        /* a place this image does not hold: the expansion is not in the build, or the place not yet; nothing moves.
         * The refusal goes through the one dbg tp refusal path (the box), as a place this build leaves out. */
        if(!strcmp(r.target,"-")){
            Con_Printf("%s\n",r.label);
            tp_refused(AW_LOADERR_NOT_ON_DISK,s,"",NULL,r.label);return;
        }
        if(!strcmp(r.target,"global")){
            if(AW_MapTeleportAt(r.arrival,1)){Con_Printf("%s\n",r.label);return;}
            /* no map holds the point (a MiniWind, DEBUG-TP-MINIWIND-36): a town's own map still loads, as before */
            if(!map_valid(s)){Con_Printf("%s: no map on this disk holds that point; player state unchanged.\n",r.label);
                if(teleport_refused==2)tp_refused(AW_LOADERR_NO_POINT,s,r.label,r.arrival,NULL);
                return;
            }
        }
        else{
            if(AW_SceneMapSize(r.target,path,sizeof(path))<124){
                Con_Printf("Destination not on this disk: %s.\n",r.label);
                tp_refused(AW_LOADERR_NOT_ON_DISK,r.target,r.label,NULL,NULL);return;
            }
            door_ready=0;door_close=0;Con_Printf("%s\n",r.label);load_scene(&r,1);return;
        }
    }
    if(!sv.active || Cmd_Argc()!=2 || (strcmp(s,"ship") && strcmp(s,"town") && !map_valid(s))) {
        /* a place's name as the list shows it (dbg tp "Mournhold, Royal Palace: Reception Area", dbg tp reception):
         * the row the box would find, chosen as there (aw_tpplaces.c AW_TpPlacesFind, DBG-TP-EXPANSION-ARRIVALS-66) */
        if(sv.active && Cmd_Argc()==2 && AW_TpPlacesFind(Cmd_Argv(1)))return;
        if(sv.active && Cmd_Argc()==2){
            Con_Printf("Unknown destination: %s.\n",Cmd_Argv(1));
            tp_refused(AW_LOADERR_NOT_FOUND,Cmd_Argv(1),"",NULL,NULL);
        }
        scene_help();return;
    }
    door_ready=0;door_close=0;
    size=AW_SceneMapSize(!strcmp(s,"ship")?"prison":!strcmp(s,"town")?"seyda":s,path,sizeof(path));
    if(size<124){
        Con_Printf("Destination not on this disk: %s.\n",s);
        tp_refused(AW_LOADERR_NOT_ON_DISK,!strcmp(s,"ship")?"prison":!strcmp(s,"town")?"seyda":s,"",NULL,NULL);
        scene_help();return;
    }
    if(map_valid(s)){
        if(AW_TownFlag(s,AW_TOWN_TELEPORT)){
            memset(&r,0,sizeof(r));copy_name(r.target,sizeof(r.target),s);
            if(AW_TownArrival(s,0,r.arrival,&r.yaw)){
                if(!aw_character.valid || !aw_story.name[0]){
                    if(!AW_CharacterHors()){Con_Printf("Hors preset: character catalogue unavailable.\n");return;}
                    AW_SaveReset();svs.clients[0].edict->v.health=aw_character.current[0];
                    svs.clients[0].edict->v.movetype=MOVETYPE_WALK;noclip_anglehack=false;
                    Con_Printf("Created Hors: Nord, Barbarian, The Steed; after Census.\n");
                    AW_DebugUse(AW_DEBUG_USE_STATS);   /* SAVE-ANCESTRY-75: the debug-use mark, after the reset */
                }
                load_scene(&r,1);
            }
            else{
                Con_Printf("%s conversion not found.\n",AW_Town(AW_TownFind(s))->title);
                tp_refused(AW_LOADERR_ERROR,s,AW_Town(AW_TownFind(s))->title,NULL,"its arrival point is not in the town table");
            }
            return;
        }
        /* Select the destination area's entrance catalogue. Appended Balmora
         * interior IDs must not fall back to Seyda's unrelated door bank; a
         * town interior uses its own town's bank. */
        i=AW_MapId(s)-AW_TOWN_INTERIOR_BASE;
        if(i>=0 && AW_TownInteriorTown(i)>=0)read_links_for(AW_Town(AW_TownInteriorTown(i))->name);
        else read_links_for(AW_MapId(s)>AW_MapId("balmora")?"balmora":"seyda");
        /* The catalogue's first Census entry is a separate upper doorway.
         * Debug arrival uses the inspected registration entrance from the pier. */
        if(!strcmp(s,"census"))for(i=0;i<count;i++)
            if(links[i].reference==113893 && !strcmp(links[i].target,s)){
                door_list_arrival(s,&links[i]);load_scene(&links[i],1);return;
            }
        for(i=0;i<count;i++)if(!strcmp(links[i].target,s)){door_list_arrival(s,&links[i]);load_scene(&links[i],1);return;}
        /* No door of that bank leads in (a room entered from a region frame, another town or a cell with no frame,
         * CONSOLE-TP-ROOM-NAME-63, DEBUG-TP-ROOM-ENTRANCE-50): the room's own start, which the builder puts at the
         * first original door's arrival (tools/chim_room_batches.py, prepare_area.spawn_entrance), the place a
         * player walking in through that door arrives; read from the map's entity lump, as the door roulette does. */
        {char title[96];long cell;
         if(roulette_room(s,&r,title,sizeof(title),&cell)){
             Con_Printf("%s: at its door's arrival %ld %ld %ld.\n",title,(long)r.arrival[0],(long)r.arrival[1],(long)r.arrival[2]);
             load_scene(&r,1);return;
         }}
        Con_Printf("No entrance or start found for %s.\n",s);
        tp_refused(AW_LOADERR_ERROR,s,"",NULL,"no door leads in and the map has no start");return;
    }
    memset(&r,0,sizeof(r));copy_name(r.target,sizeof(r.target),!strcmp(s,"ship")?"prison":"seyda");
    if(!strcmp(s,"ship")){r.arrival[1]=-35;r.arrival[2]=-4;r.yaw=90;}
    else {r.arrival[0]=0;r.arrival[1]=0;r.arrival[2]=64;r.yaw=90;}
    load_scene(&r,1);
}
static int quick_character(void);
static void quick_go(aw_scene_link_t *r,const char *title);
extern void (*aw_game_reset)(int new_game);   /* aw_intro.c, bound by aw_loadfail.c: New Game's own reset */
/* DBG-HORS-AFTER-CENSUS-67: the bare 'dbg aw hors' (the maintainer, 2026-11-17): everything a New Game resets, through
 * New Game's own reset (NEWGAME-STATE-RESET-62); then Hors; then the state of a player who has walked out of the census
 * office, read from the game's own scripts (the generated AW_AfterCensus: the clerk's, the doors', the barrels' and the
 * papers' end states, the menus and controls switched on, CharGenState -1, the dagger taken, Sellus Gravius's results:
 * the papers handed in, the journal entry, the package, the directions, the disbursal, the topics); Fargoth's ring from
 * the courtyard barrel; and the player at the census office's exit door into Seyda Neen, facing out, as its door brings
 * a player out. Until v0.0.73 'dbg aw hors 0' kept its own start (HORS-FROM-MENU-58), in play with the same New Game
 * reset first (HORS-IN-PLAY-NO-NEW-GAME-RESET-67).
 * DBG-HORS0-SCRIPTED-STATE-73 (the maintainer, 2026-12-13: 'dbg aw hors 0' is the game's own "census office cleared"
 * state): 'dbg aw hors 0' is this same state, the one writer of it (no second preset, Sellus Gravius's duties once, by
 * his own results in AW_AfterCensus), only placed at Seyda Neen's centre (at_centre). Until then it ran the engine's own
 * preset (AW_CharacterHors with AW_CaptainDuties) without the script, so the opening's message scripts kept their start
 * values and their boxes came again near the census office: the courtyard barrel's map hint, the street door's journal
 * hint, inside the clerk's registration and Sellus Gravius's talk hint. */
static void hors_census(int at_centre) {
    aw_scene_link_t r;int i,scripts;
    if(aw_game_reset)aw_game_reset(1);   /* bound at start-up (aw_loadfail.c); NULL only in the host fixtures */
    else AW_SaveReset();
    if(!AW_CharacterHorsCensus()){Con_Printf("Hors preset: character catalogue unavailable.\n");return;}
    /* SAVE-ANCESTRY-75: after New Game's reset, the debug-use mark of a preset character, its scripted story and
     * its place */
    AW_DebugUse(AW_DEBUG_USE_STATS);AW_DebugUse(AW_DEBUG_USE_QUEST);AW_DebugUse(AW_DEBUG_USE_TELEPORT);
    scripts=AW_MwscriptAfterCensus();
    door_ready=0;door_close=0;
    svs.clients[0].edict->v.health=aw_character.current[0];
    svs.clients[0].edict->v.movetype=MOVETYPE_WALK;noclip_anglehack=false;
    Con_Printf("Created Hors: Nord, Barbarian, The Steed; walked out of the census office%s%s.\n",
               at_centre?", at Seyda Neen's centre":"",
               scripts?"":" (this disk's scripts have no AW_AfterCensus: the preset alone)");
    if(!at_centre){
        read_links_for("census");
        for(i=0;i<count;i++)if(links[i].reference==CENSUS_EXIT_DOOR && map_valid(links[i].target)){
            via("dbg aw hors",0);load_scene(&links[i],1);return;
        }
        Con_Printf("dbg aw hors: the census exit door is not in this disk's door bank; Seyda Neen's centre instead.\n");
    }
    memset(&r,0,sizeof(r));copy_name(r.target,sizeof(r.target),"seyda");r.arrival[2]=64;r.yaw=90;
    via("dbg aw hors",0);load_scene(&r,1);
}
static void hors_command(void) {
    aw_scene_link_t r;int at_centre;
    if(Cmd_Argc()==2 && (!Q_strcasecmp(Cmd_Argv(1),"super") || !Q_strcasecmp(Cmd_Argv(1),"supergear"))){
        int gear=!Q_strcasecmp(Cmd_Argv(1),"supergear");
        if(pending){Con_Printf("Hors: wait for the scene to load.\n");return;}
        if(!AW_SaveHorsPreset(gear))Con_Printf("Hors preset unavailable. Check hors-super.aws and the active game.\n");
        else if(gear)Con_Printf("Hors stats, inventory, equipped items and spells applied in place.\n");
        return;
    }
    /* 'dbg aw hors 0': the same state at Seyda Neen's centre (the bare command arrived there too until v0.0.67;
     * before that it printed this usage and left the player where they stood, HORS-AFTER-HALLOWEEN-STAYS-ARENA-58) */
    if(Cmd_Argc()>2 || (Cmd_Argc()==2 && strcmp(Cmd_Argv(1),"0"))){
        Con_Printf("dbg aw hors [super | supergear | 0]: super loads Tyravel Manor, supergear changes gear in play. Default: a new game as Hors who has walked out of the census office (the game's own scripts "
                   "run to their end, Sellus Gravius's duties done), at its exit door (0: at Seyda Neen's centre); in "
                   "play or from the main menu\n");return;
    }
    if(pending){Con_Printf("dbg aw hors: a scene is still loading; try again when it has arrived.\n");return;}
    at_centre=Cmd_Argc()==2;
    /* in play, both forms (DBG-HORS0-SCRIPTED-STATE-73): New Game's reset (HORS-IN-PLAY-NO-NEW-GAME-RESET-67), Hors,
     * the census office's end state from the game's scripts, then the place */
    if(sv.active && svs.clients){hors_census(at_centre);return;}
    /* From the main menu (HORS-FROM-MENU-58): a fresh game straight to that point of the story, the census skip's own
     * quick start to Seyda Neen, so a test needs no game started first; on its arrival the command runs again in play
     * (AW_SceneSpawn), in the form it was given, for the state above (DBG-HORS-AFTER-CENSUS-67) */
    if(!quick_character()){Con_Printf("Hors preset: character catalogue unavailable.\n");return;}
    memset(&r,0,sizeof(r));copy_name(r.target,sizeof(r.target),"seyda");r.arrival[2]=64;r.yaw=90;
    hors_after_start=at_centre?2:1;
    Con_Printf("dbg aw hors: a quick start first; Hors and the census office's end state follow on arrival.\n");
    quick_go(&r,"Seyda Neen");
    if(!pending)hors_after_start=0;   /* refused at the door: nothing follows */
}
/* DBG-AW-ENDGAME-START-72: the place 'dbg aw nerevarine' starts at. Morrowind.esm's "Dagoth Ur, Facility Cavern"
 * (ri71c3339d8b), the first chamber, where Dagoth Ur's first form stands (dagoth_ur_1, reference 258093), has one way
 * out, door 258122, into "Dagoth Ur, Lower Facility" (ri504cc05f5e); that door's arrival is where a player leaving the
 * chamber stands (the original's 131 -3364 282, this map's 32.75 -841 87.375), 31 map units (124 of the original's) in
 * front of the chamber's door 257763 (door_cavern_doors10), facing away from it. Turned round, the player faces that
 * door. The cavern's own door bank holds the link, so a disk without it changes nothing (the command refuses). */
#define ENDGAME_CAVERN "ri71c3339d8b"
#define ENDGAME_CAVERN_EXIT 258122u
#define ENDGAME_LEVEL 30
static int endgame_door(aw_scene_link_t *out) {
    int i;
    read_links_for(ENDGAME_CAVERN);
    if(strcmp(links_map,ENDGAME_CAVERN))return 0;   /* this disk has no such map */
    for(i=0;i<count;i++)if(links[i].reference==ENDGAME_CAVERN_EXIT && !strcmp(links[i].source,ENDGAME_CAVERN) &&
                           map_valid(links[i].target)){
        *out=links[i];out->yaw=out->yaw>=180?out->yaw-180:out->yaw+180;
        return 1;
    }
    return 0;
}
/* In play: everything a New Game resets, through New Game's own reset (as 'dbg aw hors'); Hors; the census office's
 * end state (AW_AfterCensus); the main quest up to its last step from the game's records (AW_EndgameStart, aw_mwhost.c:
 * the stages, Vivec's gift, Sunder, Keening, the gear put on once its items are there); the sheet of a level-30
 * character (aw_levelup.c AW_LevelupEndgame); then the place above. */
static void nerevarine_start(aw_scene_link_t *door) {
    int census,endgame,sheet;
    if(aw_game_reset)aw_game_reset(1);   /* bound at start-up (aw_loadfail.c); NULL only in the host fixtures */
    else AW_SaveReset();
    if(!AW_CharacterHorsCensus()){Con_Printf("dbg aw nerevarine: character catalogue unavailable.\n");return;}
    census=AW_MwscriptAfterCensus();
    endgame=AW_MwscriptEndgameStart();
    sheet=AW_LevelupEndgame(ENDGAME_LEVEL);
    /* SAVE-ANCESTRY-75: after New Game's reset, the debug-use mark of the endgame preset */
    AW_DebugUse(AW_DEBUG_USE_STATS);AW_DebugUse(AW_DEBUG_USE_QUEST);AW_DebugUse(AW_DEBUG_USE_ITEMS);
    AW_DebugUse(AW_DEBUG_USE_TELEPORT);
    door_ready=0;door_close=0;
    svs.clients[0].edict->v.health=aw_character.current[0];
    svs.clients[0].edict->v.movetype=MOVETYPE_WALK;noclip_anglehack=false;
    Con_Printf("dbg aw nerevarine: Hors, level %d%s; the main quest up to its last step%s%s; at %s, facing the door of "
               "Dagoth Ur's first chamber.\n",sheet?ENDGAME_LEVEL:1,sheet?"":" (no levelling settings on this disk)",
               endgame?"":" (this disk's scripts have no AW_EndgameStart: no stages, no items)",
               census?"":" (no AW_AfterCensus)",door->label[0]?door->label:door->target);
    via("dbg aw nerevarine",0);load_scene(door,1);
}
/* 'dbg aw nerevarine' (the maintainer, 2026-12-05): a strong character at the door of Dagoth Ur's first chamber with
 * the main quest done up to its last step, to play the ending through; in play or from the main menu. */
static void nerevarine_command(void) {
    aw_scene_link_t r;
    if(Cmd_Argc()>1){
        Con_Printf("dbg aw nerevarine: a new game as Hors at level %d with the main quest done up to its last step, "
                   "equipped, at the door of Dagoth Ur's first chamber; in play or from the main menu\n",ENDGAME_LEVEL);
        return;
    }
    if(pending){Con_Printf("dbg aw nerevarine: a scene is still loading; try again when it has arrived.\n");return;}
    if(!endgame_door(&r)){
        Con_Printf("dbg aw nerevarine: Dagoth Ur's Facility Cavern (%s) or its door %u is not on this disk; nothing "
                   "changed.\n",ENDGAME_CAVERN,ENDGAME_CAVERN_EXIT);
        return;
    }
    if(sv.active && svs.clients){nerevarine_start(&r);return;}
    /* from the main menu (as 'dbg aw hors'): the quick start to that place, then the command again in play */
    if(!quick_character()){Con_Printf("dbg aw nerevarine: character catalogue unavailable.\n");return;}
    nerevarine_after_start=1;
    Con_Printf("dbg aw nerevarine: a quick start first; the endgame state follows on arrival.\n");
    quick_go(&r,r.label[0]?r.label:r.target);
    if(!pending)nerevarine_after_start=0;   /* refused at the door (a marked place on less Fast RAM): nothing follows */
}
static int teleport_coordinate(const char *text,float *result) {
    char *end;double value;const char *p;
    if(!text || !*text || strlen(text)>32)return 0;
    for(p=text;*p;p++)if(!((*p>='0' && *p<='9') || *p=='+' || *p=='-' ||
                         *p=='.' || *p=='e' || *p=='E'))return 0;
    errno=0;value=Q_strtod(text,&end);
    if(end==text || *end || errno==ERANGE || !isfinite(value) || fabs(value)>2000000)return 0;
    *result=(float)value;return isfinite(*result);
}
typedef struct {int slot,verified;unsigned reference;char map[16],label[96];float x,y,yaw,pitch;} shroompicker_spot_t;
static int shroompicker_line(char *line,shroompicker_spot_t *spot) {
    int end=0,i;size_t length=strlen(line);
    if(!length || line[length-1]!='\n')return 0;
    line[--length]=0;
    if(length && line[length-1]=='\r')line[--length]=0;
    if(Q_sscanf(line,"%d %d %u %15s %f %f %f %f %95[^\r\n]%n",&spot->slot,&spot->verified,
       &spot->reference,spot->map,&spot->x,&spot->y,&spot->yaw,&spot->pitch,spot->label,&end)!=9 ||
       end!=(int)length || spot->slot<1 || spot->slot>10 || spot->verified<0 || spot->verified>1 ||
       (!spot->reference && spot->slot!=1) || !map_valid(spot->map) ||
       !isfinite(spot->x) || !isfinite(spot->y) || fabs(spot->x)>2000000 || fabs(spot->y)>2000000 ||
       !isfinite(spot->yaw) || spot->yaw<0 || spot->yaw>=360 ||
       !isfinite(spot->pitch) || !AW_LOOK_WITHIN(spot->pitch))return 0;   /* the look range (aw_look.h) */
    for(i=0;spot->label[i];i++)if((unsigned char)spot->label[i]<32)return 0;
    return 1;
}
static int shroompicker_getline(FILE *f,int *left,char *line,int capacity) {
    int c,i=0;
    while(*left>0 && i<capacity-1){
        c=fgetc(f);if(c==EOF)return 0;--*left;line[i++]=(char)c;
        if(c=='\n'){line[i]=0;return 1;}
    }
    return 0; /* An unterminated/oversized line cannot escape the member. */
}
static int shroompicker_read(int wanted,int list,shroompicker_spot_t *selected) {
    FILE *f=NULL;char line[256];shroompicker_spot_t row;int size,left,seen=0,ok=1;long start;
    size=COM_FOpenFile("shroompicker.txt",&f);
    if(!f || size<8 || size>4096){if(f)fclose(f);return 0;}
    start=ftell(f);left=size;
    if(start<0 || !shroompicker_getline(f,&left,line,sizeof(line)) ||
       (strcmp(line,"AWSP1\n") && strcmp(line,"AWSP1\r\n")))ok=0;
    while(ok && left>0){
        if(!shroompicker_getline(f,&left,line,sizeof(line)) || !shroompicker_line(line,&row) ||
           (seen&(1<<(row.slot-1)))){ok=0;break;}
        seen|=1<<(row.slot-1);if(row.slot==wanted)*selected=row;
    }
    if(ferror(f) || seen!=1023)ok=0;
    if(ok && list){
        left=size;
        if(fseek(f,start,SEEK_SET) || !shroompicker_getline(f,&left,line,sizeof(line)))ok=0;
        while(ok && left>0){
            if(!shroompicker_getline(f,&left,line,sizeof(line)) || !shroompicker_line(line,&row)){ok=0;break;}
            Con_Printf("%ld: %s [%s]\n",(long)row.slot,row.label,
                row.verified?"playtested":"source checked; native unverified");
        }
    }
    fclose(f);return ok;
}
static void shroompicker_command(void) {
    vec3_t source,arrival;char target[16];shroompicker_spot_t spot;int slot=1,list=0;
    if(Cmd_Argc()==2){
        const char *arg=Cmd_Argv(1);
        if(!strcmp(arg,"list"))list=1;
        else if(!strcmp(arg,"10"))slot=10;
        else if(arg[0]>='1' && arg[0]<='9' && !arg[1])slot=arg[0]-'0';
        else slot=0;
    }
    if(Cmd_Argc()>2 || !slot){Con_Printf("Usage: dbg shroompicker [1-10|list]\n");return;}
    if(!shroompicker_read(slot,list,&spot)){Con_Printf("Mushroom destinations missing or invalid: shroompicker.txt.\n");return;}
    if(list)return;
    source[0]=spot.x;source[1]=spot.y;source[2]=0;
    if(!AW_WorldMapTarget(source,target,arrival) || strcmp(target,spot.map)){
        Con_Printf("Mushroom destination map is missing or its source route changed.\n");return;
    }
    /* Use the normal checked global-XY route. Never reset the character,
     * inventory, harvest seed or picked facts just to make a test plant appear. */
    if(!AW_MapTeleport(source)){
        Con_Printf("Mushroom test teleport unavailable; start unrestricted play first.\n");return;
    }
    next.yaw=spot.yaw;shroompicker_pitch=spot.pitch;shroompicker_yaw=spot.yaw;shroompicker_view=1;
    AW_DebugUse(AW_DEBUG_USE_TELEPORT);   /* SAVE-ANCESTRY-75: the debug-use mark */
    {char pick[24];   /* PROMPT-KEYS-BOUND-75: the bound use key */
     Con_Printf("Mushroom spot %ld: %s [%s]. Aim and %s.\n",(long)slot,spot.label,
        spot.verified?"playtested":"source checked; native unverified",use_line("Pick",pick,sizeof(pick)));}
    Con_Printf("Standing surface checked on arrival. Picked/empty plants remain absent; dbg shroomtracker counts picks.\n");
}
/* dbg tp mark / dbg tp marker: the user map marker, by the same route as dbg tp X Y: the map that holds the point (a
 * CHIM frame on a CHIM disk) and the highest standing surface there. MAP-MULTI-MARKERS-66: the hot marker, else
 * marker 1 of the list (aw_mapmarks.c), else an older save's single marker (the globals, MAP-MARKER-29) not yet
 * carried into the list. 0: no marker. */
int AW_SceneMapMarker(float *source) {
    const aw_mapmark_t *m=AW_MapMark(0);
    if(AW_MapHotGet(&source[0],&source[1])){source[2]=0;return 1;}
    if(m){source[0]=m->x;source[1]=m->y;source[2]=0;return 1;}
    if(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:map:marker:ready")!=1)return 0;
    source[0]=(float)AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:map:marker:x");
    source[1]=(float)AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:map:marker:y");
    source[2]=0;return 1;
}
/* MAP-ORIGINAL-POI-66 stage 3: the I-th teleport door of the loaded scene for the map's door markers (OpenMW
 * MapWindow: a marker per door with a destination, named after where it leads). POINT gets the door's middle in the
 * running map's units; NAME its destination's name (the bank's label, else the target map). 1 a door of this scene,
 * 0 a row of another scene, a prison marker or a door a script has switched off (OpenMW World::getDoorMarkers leaves a
 * disabled door out; DOOR-LOAD-DISABLED-STILL-USED-68), -1 past the last row. */
int AW_SceneMapDoor(int i,float *point,const char **name) {
    vec3_t shift;int k;
    if(i==0)read_links_for(door_scene());
    if(i<0 || i>=count)return -1;
    if(strcmp(door_scene(),links[i].source) || !strcmp(links[i].target,"-") || door_off(&links[i]))return 0;
    door_shift(shift);
    for(k=0;k<3;k++)point[k]=(links[i].bounds?(links[i].mins[k]+links[i].maxs[k])*.5f:links[i].point[k])+shift[k];
    *name=links[i].label[0]?links[i].label:links[i].target;
    return 1;
}
static void roulette_command(int first);
/* DEBUG-TP-MINIWIND-36: after a refused coordinate teleport, which maps this disk holds (the town list of dbg tp) and,
 * on a disk without the open world (a MiniWind), that the loaded map takes points inside it, with where you stand. */
static void disk_maps_note(void) {
    char names[256];float here[3];int open=AW_WorldHasDirectory();
    AW_TeleportDestinations(names,sizeof(names));
    Con_Printf("This disk holds %s%s%s.\n",open?"the open world":"no open world",names[0]?"; towns: ":"",names);
    if(!open && sv.active && svs.clients && svs.clients[0].edict &&
       AW_WorldToSource(sv.name,svs.clients[0].edict->v.origin,here))
        Con_Printf("dbg tp X Y takes points inside the loaded map %s (you stand at %ld %ld).\n",
            sv.name,(long)here[0],(long)here[1]);
}
/* dbg tp WORDS that are no coordinates: a place's name in several words, as the list shows it (dbg tp reception area),
 * the words joined with spaces and found as the box would (AW_TpPlacesFind, DBG-TP-EXPANSION-ARRIVALS-66); 1 when the
 * list took it */
static int place_words(void) {
    char text[128];int i,n,used=0;
    if(!sv.active)return 0;
    for(i=1;i<Cmd_Argc();i++){
        n=(int)strlen(Cmd_Argv(i));
        if(used+n+2>(int)sizeof(text))return 0;
        if(used)text[used++]=' ';
        memcpy(text+used,Cmd_Argv(i),(size_t)n);used+=n;
    }
    text[used]=0;
    return AW_TpPlacesFind(text);
}
/* MSQ-ASSISTED-LANE-75 (aw_interact.c): dbg tp X Y Z's runs so far and the last refused one. The assisted lane takes
 * dbg tp X Y Z to a road point whose walk stopped (a point has no record for dbg tp id): it waits for its own run by
 * the count, as dbg goto waits for dbg tp id's (AW_TpIdBusy), and names a refusal at once instead of waiting out the
 * teleport's time. Two numbers; nothing else of the teleport changes. */
static unsigned long coordinate_runs,coordinate_refused;
int AW_SceneTpRefused(unsigned long *runs);
int AW_SceneTpRefused(unsigned long *runs){
    if(runs)*runs=coordinate_runs;
    return coordinate_runs && coordinate_refused==coordinate_runs;
}
static void teleport_command(void) {
    vec3_t source;
    if(Cmd_Argc()>=2 && !strcmp(Cmd_Argv(1),"roulette")){roulette_command(2);return;}   /* dbg door roulette [SEED] */
    if(Cmd_Argc()>=3 && !teleport_coordinate(Cmd_Argv(1),&source[0]) && place_words())return;
    if(Cmd_Argc()==2 && (!strcmp(Cmd_Argv(1),"mark") || !strcmp(Cmd_Argv(1),"marker"))) {
        if(!AW_SceneMapMarker(source)){Con_Printf("no map marker set\n");return;}
        if(!map_teleport(source,0,1)){
            Con_Printf("Map marker teleport unavailable (no map on this disk holds %ld %ld); player state unchanged.\n",
                (long)source[0],(long)source[1]);
            disk_maps_note();point_refused(source);
        }
        else Con_Printf("Teleport to the map marker: %ld %ld.\n",(long)source[0],(long)source[1]);
        return;
    }
    if(Cmd_Argc()==2 && (!strcmp(Cmd_Argv(1),"tel_uvirith") || !strcmp(Cmd_Argv(1),"teluvirith"))) {
        /* Recorded exterior approach; reuse the checked coordinate route and
         * standing-surface placement rather than resetting the character. */
        source[0]=85676;source[1]=11440;source[2]=1852;
        if(!AW_MapTeleportAt(source,1)){
            Con_Printf("Tel Uvirith teleport unavailable; start play on a disk containing this location.\n");
            point_refused(source);
        }
        return;
    }
    if(Cmd_Argc()==3 || Cmd_Argc()==4) {
        if(!teleport_coordinate(Cmd_Argv(1),&source[0]) ||
           !teleport_coordinate(Cmd_Argv(2),&source[1]) ||
           (Cmd_Argc()==4 && !teleport_coordinate(Cmd_Argv(3),&source[2]))) {
            Con_Printf("Usage: dbg tp X Y [Z] (original Morrowind global coordinates)\n");return;
        }
        if(Cmd_Argc()==3)source[2]=0;
        coordinate_runs++;   /* MSQ-ASSISTED-LANE-75: AW_SceneTpRefused */
        if(!map_teleport(source,Cmd_Argc()==4,1)){
            coordinate_refused=coordinate_runs;
            Con_Printf("Coordinate teleport unavailable (no map on this disk holds that point); player state unchanged.\n");
            disk_maps_note();point_refused(source);
        }
        return;
    }
    if(Cmd_Argc()>4) {
        Con_Printf("Usage: dbg tp X Y [Z], dbg tp <name>, or dbg tp map\n");return;
    }

    /* no argument: the settlements box (aw_tpplaces.c, TP-PICKER-57); a disk without its table: the scene picker */
    if(Cmd_Argc()==1 && sv.active){if(!AW_TpPlacesOpen())Cbuf_InsertText("aw_scene_menu\n");return;}
    scene_command();
}
/* dbg door roulette [SEED] (the maintainer, v0.0.53: random tests of interior loading): one random room of this
 * disk, loaded straight away at the room's own start (its info_player_start), the way a door loads it; the console
 * says which (its name, map id and cell number) and the seed, which repeats the same choice. The rooms are every
 * interior the engine names (aw_maps.h: the fixed rooms, the room maps, the town interiors, the room batches) whose
 * map is on this disk and has a start; one draw at a time, a room missing from the disk is drawn again. */
static int roulette_total(void){return AW_MAP_COUNT+AW_INTERIOR_MAP_COUNT+AW_TOWN_INTERIOR_COUNT+AW_ROOM_BATCH_COUNT;}
static const char *roulette_name(int k){
    if(k<AW_MAP_COUNT)return AW_TownFind(AW_MapName(k))>=0?"":AW_MapName(k);   /* a town is no room */
    k-=AW_MAP_COUNT;if(k<AW_INTERIOR_MAP_COUNT)return AW_InteriorMapName(k);
    k-=AW_INTERIOR_MAP_COUNT;if(k<AW_TOWN_INTERIOR_COUNT)return AW_TownInteriorName(k);
    return AW_RoomBatchName(k-AW_TOWN_INTERIOR_COUNT);
}
/* A key's value in one entity's text (START..END), copied into OUT; 0 without it. */
static int entity_value(const char *start,const char *end,const char *key,char *out,int size){
    const char *p=start,*q;int n;
    while((p=strstr(p,key))!=NULL && p<end){
        p+=strlen(key);while(*p==' ' || *p=='\t')p++;
        if(*p!='"')continue;
        q=strchr(++p,'"');if(!q || q>end)return 0;
        n=(int)(q-p);if(n>=size)n=size-1;
        memcpy(out,p,n);out[n]=0;return 1;
    }
    return 0;
}
/* Room NAME's start (its map's info_player_start: origin and angle) into R, its title (the worldspawn's
 * _aw_cell_id, else message, else NAME) and cell number (_aw_cell_int, -1 without); 0 when the map is not on this
 * disk or has no start. Reads the map's header and the start of its entity lump only. */
static int roulette_room(const char *name,aw_scene_link_t *r,char *title,int size,long *cell){
    static char text[2048];char path[MAX_QPATH+24],value[96];FILE *f=NULL;unsigned char h[12];long base,at,len;int n=0;
    const char *world_end,*start,*start_end;
    if(!name || !*name || !map_valid(name) || AW_SceneMapSize(name,path,sizeof(path))<124)return 0;
    if(COM_FOpenFile(path,&f)<0 || !f)return 0;
    base=ftell(f);
    if(fread(h,1,12,f)==12){
        at=(long)h[4]|((long)h[5]<<8)|((long)h[6]<<16)|((long)h[7]<<24);
        len=(long)h[8]|((long)h[9]<<8)|((long)h[10]<<16)|((long)h[11]<<24);
        if(at>=124 && len>0 && !fseek(f,base+at,SEEK_SET))
            n=(int)fread(text,1,len<(long)sizeof(text)-1?(size_t)len:sizeof(text)-1,f);
    }
    fclose(f);text[n<0?0:n]=0;
    if(!(world_end=strchr(text,'}')) || !(start=strstr(world_end,"\"info_player_start\"")))return 0;
    if(!(start_end=strchr(start,'}')))return 0;
    memset(r,0,sizeof(*r));copy_name(r->target,sizeof(r->target),name);
    if(!entity_value(start,start_end,"\"origin\"",value,sizeof(value)) ||
       Q_sscanf(value,"%f %f %f",&r->arrival[0],&r->arrival[1],&r->arrival[2])!=3 ||
       !(fabs(r->arrival[0])<32768 && fabs(r->arrival[1])<32768 && fabs(r->arrival[2])<32768))return 0;
    if(!entity_value(start,start_end,"\"angle\"",value,sizeof(value)) || Q_sscanf(value,"%f",&r->yaw)!=1 ||
       !(r->yaw>-36000 && r->yaw<36000))r->yaw=0;
    while(r->yaw<0)r->yaw+=360;
    while(r->yaw>=360)r->yaw-=360;
    if(!entity_value(text,world_end,"\"_aw_cell_id\"",title,size) && !entity_value(text,world_end,"\"message\"",title,size))
        copy_name(title,size,name);
    if(!entity_value(text,world_end,"\"_aw_cell_int\"",value,sizeof(value)) || Q_sscanf(value,"%ld",cell)!=1)*cell=-1;
    copy_name(r->label,sizeof(r->label),title);
    return 1;
}
/* A script's PositionCell of the player into a room (aw_mwhost.c, v0.0.54): room map MAP loaded the way a door loads
 * it, the player put at ARRIVAL (the map's own units, as a door's arrival) facing YAW. 0 when no game runs, a load is
 * pending, the story holds the player, or the map is not on this disk; the player is unchanged then. */
int AW_SceneLoadRoom(const char *map,const float *arrival,float yaw) {
    aw_scene_link_t r;edict_t *p;char path[MAX_QPATH+24];
    if(pending || !sv.active || svs.maxclients!=1 || !svs.clients || !(p=svs.clients[0].edict) ||
       cls.state!=ca_connected || p->v.health<=0 || AW_StoryRestricted())return 0;
    if(!map || !*map || !map_valid(map) || AW_SceneMapSize(map,path,sizeof(path))<124)return 0;
    if(!(fabs(arrival[0])<32768 && fabs(arrival[1])<32768 && fabs(arrival[2])<32768))return 0;
    memset(&r,0,sizeof(r));copy_name(r.target,sizeof(r.target),map);VectorCopy(arrival,r.arrival);
    r.yaw=yaw;region_crossing=0;door_ready=0;door_close=0;crossing_movetype=p->v.movetype;
    via("script PositionCell",0);load_scene(&r,1);
    return pending!=0;
}
/* dbg recall (aw_dbgmark.c, DBG-MARK-RECALL-73): a debug mark's place by the debug teleport's own routes, nobody taken
 * along. GLOBAL (outdoors): the route of dbg tp X Y Z to the original coordinates of the feet (the map that holds them,
 * the first floor at or below them); else MAP loaded the way a door loads it, the player put at POINT (the map's own
 * units). The view on arrival: YAW and PITCH (the mushroom picker's view, as dbg cam recall). HOW names the load in the
 * console block ("dbg recall 3"); the load counts as a debug teleport (a failed one brings the player back). It casts
 * nothing and leaves the scripts' no-teleport switch, the clock, the headlamp and the fog as they are. 0 = unavailable
 * (no game, a load runs, the player is dead or the story holds him, the map is not on this disk, the point is out of
 * range), the player unchanged; 1 = loading.
 * MARK-RECALL-73: the game's Recall (aw_spellmark.c, AW_SceneSpellRecall) takes the same two routes with TYPED 0: the
 * load counts as a script's (no followers, as OpenMW's Recall: ActionTeleport(dest, pos, false)), named "spell Recall". */
static int recall_to(const float *global,const char *map,const float *point,float yaw,float pitch,const char *how,int typed) {
    aw_scene_link_t r;edict_t *p;char path[MAX_QPATH+24];int ok=0;
    if(pending || !sv.active || svs.maxclients!=1 || !svs.clients || !(p=svs.clients[0].edict) ||
       cls.state!=ca_connected || p->v.health<=0 || AW_StoryRestricted())return 0;
    tp_cmd=typed;via(how,0);
    if(global)ok=map_teleport(global,1,0);
    else if(map && map_valid(map) && AW_SceneMapSize(map,path,sizeof(path))>=124 && fabs(point[0])<AW_COORD_BOUND &&
            fabs(point[1])<AW_COORD_BOUND && fabs(point[2])<AW_COORD_BOUND){
        memset(&r,0,sizeof(r));copy_name(r.target,sizeof(r.target),map);VectorCopy(point,r.arrival);
        r.yaw=yaw;region_crossing=0;door_ready=0;door_close=0;crossing_movetype=p->v.movetype;
        no_followers=1;load_scene(&r,1);no_followers=0;
        ok=pending!=0;
    }
    tp_cmd=0;via_next[0]=0;   /* a refusal before load_scene leaves no label for the next load */
    if(!ok)return 0;
    next.yaw=yaw;shroompicker_pitch=pitch;shroompicker_yaw=yaw;shroompicker_view=1;
    return 1;
}
int AW_SceneDebugRecall(const float *global,const char *map,const float *point,float yaw,float pitch,const char *how) {
    return recall_to(global,map,point,yaw,pitch,how,1);
}
/* MARK-RECALL-73: the Recall's sounds (its school's cast and hit) start as it lands, and the loading plaque stops every
 * sound (screen.c SCR_BeginLoadingPlaque), so with the magic looks on (aw_magic_fx, which plays them) the load waits
 * RECALL_SOUND_HOLD, as a door's load waits for its own sound (door_ready, at most 1 s); OpenMW keeps the player's own
 * sounds over the cell change (soundmanagerimp.cpp stopSound(cell) spares the player), so they are heard there. The
 * Mysticism hit the image plays is 1.02 s. Refused at once on what recall_to refuses now (1 = held); the held Recall
 * is dropped, said, when the scene changes first; no door is used meanwhile. Off (aw_magic_fx 0): no sound, no wait. */
#define RECALL_SOUND_HOLD 1.0
int AW_SceneSpellRecall(const float *global,const char *map,const float *point,float yaw,float pitch) {
    edict_t *p;
    if(!Cvar_VariableValue("aw_magic_fx"))return recall_to(global,map,point,yaw,pitch,"spell Recall",0);
    if(pending || door_ready || recall_ready || !sv.active || svs.maxclients!=1 || !svs.clients ||
       !(p=svs.clients[0].edict) || cls.state!=ca_connected || p->v.health<=0 || AW_StoryRestricted() ||
       (!global && (!map || !map_valid(map))))return 0;
    memset(&recall_held,0,sizeof(recall_held));
    recall_held.outdoors=global!=NULL;
    if(global)VectorCopy(global,recall_held.global);
    if(map)copy_name(recall_held.map,sizeof(recall_held.map),map);
    VectorCopy(point,recall_held.point);recall_held.yaw=yaw;recall_held.pitch=pitch;
    copy_name(recall_held.scene,sizeof(recall_held.scene),door_scene());
    recall_ready=realtime+RECALL_SOUND_HOLD;
    return 1;
}
/* the held Recall, each frame while one is held (the scene tick): dropped, said, when the scene changed first; else it
 * leaves once RECALL_SOUND_HOLD has passed. 1 = the scene tick waits this frame, as it waits for a door. */
static int recall_held_tick(void) {
    if(!sv.active || strcmp(door_scene(),recall_held.scene)){
        recall_ready=0;Con_DPrintf("Spell: Recall dropped: the scene changed before it left\n");return 1;}
    if(realtime<recall_ready)return 1;
    recall_ready=0;
    if(!recall_to(recall_held.outdoors?recall_held.global:NULL,recall_held.map,recall_held.point,recall_held.yaw,
                  recall_held.pitch,"spell Recall",0))
        Con_DPrintf("Spell: Recall not possible when it left (map %s)\n",recall_held.map);
    return 1;
}
/* dbg recall typed while a load runs: held and run once it has arrived, as dbg tp (DBG-TP-DURING-LOAD-66); 1 = held or
 * refused (said), 0 = run it now. COMMAND: the console command, its arguments the console's. */
int AW_SceneTpHold(const char *command) {return tp_hold(command);}
/* FIRST: the argument index of the seed (aw_teleport roulette [SEED], routed from dbg door roulette by aw_console.c,
 * so the roulette needs no resident command of its own). */
static void roulette_command(int first){
    unsigned long seed=0,state;int total=roulette_total(),tries;aw_scene_link_t r;char title[96];long cell;
    const char *arg=Cmd_Argv(first),*p;
    if(Cmd_Argc()>first+1){Con_Printf("Usage: dbg door roulette [SEED] (a number; the same seed loads the same room)\n");return;}
    if(Cmd_Argc()==first+1){
        for(p=arg;*p;p++)if(*p<'0' || *p>'9' || p-arg>=10)break;
        if(*p || !*arg){Con_Printf("Usage: dbg door roulette [SEED] (a number; the same seed loads the same room)\n");return;}
        for(p=arg;*p;p++)seed=(seed*10+(unsigned long)(*p-'0'))&0xffffffffUL;
    }else seed=((unsigned long)(Sys_FloatTime()*1000.0)^(unsigned long)(realtime*7919.0))&0xffffffffUL;
    if(!sv.active || pending || svs.maxclients!=1 || !svs.clients || !svs.clients[0].edict){
        Con_Printf("dbg door roulette needs a game running: New Game first.\n");return;}
    state=seed;
    for(tries=0;tries<total*4;tries++){
        state=(state*1103515245UL+12345UL)&0xffffffffUL;
        if(roulette_room(roulette_name((int)((state>>8)%(unsigned long)total)),&r,title,sizeof(title),&cell)){
            door_ready=0;door_close=0;
            Con_Printf("Door roulette (seed %lu): %s [%s, cell %ld]\n",seed,title,r.target,cell);
            load_scene(&r,1);return;
        }
    }
    Con_Printf("Door roulette (seed %lu): no room of this disk found.\n",seed);
}
/* aw_quick_start [town] [NAME] | map MAP X Y Z YAW: a fresh game straight in a town
 * (default: the partial-area build's town or start line, aw_miniwind.c), as the
 * Hors preset dbg tp creates, at the town's directory arrival, placed as a door
 * arrival is; or on a map at a local point and heading (the start line's format).
 * A partial-area build runs it after the startup logo and for New Game; a normal
 * build with aw_skip_census runs it for New Game (Seyda Neen after the census).
 * With aw_skip_census the quick character screen opens on arrival, unless a test
 * already set the character (aw_quickchar_set). */
/* The build's ready-made character (a direct start's character line), else the Hors
 * preset; a character a test set with aw_quickchar_set is kept over either. */
static int quick_character(void) {
    char race[32],clas[32],birth[32],name[32],kept_name[32];int female,ok,scripted=AW_QuickCharScripted();
    aw_character_t kept;
    kept=aw_character;strcpy(kept_name,aw_story.name);
    if(AW_MiniwindActive() && AW_MiniwindCharacter(AW_Miniwind(),race,clas,birth,&female,name,sizeof(name)))
        ok=AW_CharacterPreset(race,clas,birth,female,name);
    else ok=AW_CharacterHors();
    if(ok && scripted){aw_character=kept;if(kept_name[0])strcpy(aw_story.name,kept_name);}
    return ok;
}
int AW_SceneStarting(void){return pending;}
static void quick_go(aw_scene_link_t *r,const char *title) {
    char command[48];
    if(AW_SceneEntryRefuse(r->target,r->arrival,1))return;   /* a start in a marked place: the main menu after ENTER */
    AW_SaveReset();AW_SceneCancelTransition();
    health=aw_character.current[0];next=*r;pending=1;started=Sys_FloatTime();
    quick_notice=1;
    quick_screen=AW_SkipCensus() && !AW_QuickCharScripted();
    IN_AWClearButtons();key_dest=key_game;
    Con_Printf("Quick start: %s as %s%s.\n",title,aw_story.name,quick_screen?"; quick character screen on arrival":"");
    sprintf(command,"map %s\n",r->target);Cbuf_AddText(command);
}
static void quick_start(void) {
    aw_scene_link_t r;const char *s="";int town,n=Cmd_Argc();aw_quick_start_t start;
    memset(&r,0,sizeof(r));memset(&start,0,sizeof(start));
    if(n==7 && !strcmp(Cmd_Argv(1),"map")){
        /* The start line's own format and checks (aw_miniwind.c AW_MiniwindStart). */
        aw_miniwind_t line;memset(&line,0,sizeof(line));
        if(snprintf(line.start,sizeof(line.start),"map %s %s %s %s %s",Cmd_Argv(2),Cmd_Argv(3),Cmd_Argv(4),
                    Cmd_Argv(5),Cmd_Argv(6))>=(int)sizeof(line.start) || !AW_MiniwindStart(&line,&start)){
            Con_Printf("Usage: aw_quick_start map MAP X Y Z YAW (local units, yaw 0..359)\n");return;
        }
    }
    /* A direct-start build's start line (tools/direct_start.py): a town, or a map at a spot
     * the builder checked (a door arrival, or the arrival search on its collision). */
    else if(n==1 && AW_MiniwindActive())AW_MiniwindStart(AW_Miniwind(),&start);
    if(start.kind==2){
        if(!map_valid(start.map) || AW_SceneMapSize(start.map,NULL,0)<0 || !quick_character()){
            Con_Printf("Quick start: %s or the character catalogue not found.\n",start.map);
            if(!sv.active)Cbuf_AddText("aw_main_menu\n");
            return;
        }
        copy_name(r.target,sizeof(r.target),start.map);VectorCopy(start.point,r.arrival);r.yaw=start.yaw;
        quick_go(&r,start.map);
        return;
    }
    if(n==1 && !AW_MiniwindActive() && AW_SkipCensus()){
        /* A normal build with --skip-census: Seyda Neen after the census, where dbg aw hors 0 arrives. */
        if(!quick_character()){
            Con_Printf("Quick start: character catalogue not found.\n");
            if(!sv.active)Cbuf_AddText("aw_main_menu\n");
            return;
        }
        copy_name(r.target,sizeof(r.target),"seyda");r.arrival[2]=64;r.yaw=90;
        quick_go(&r,"Seyda Neen");
        return;
    }
    if(n==3 && !strcmp(Cmd_Argv(1),"town"))s=Cmd_Argv(2);
    else if(n==2)s=Cmd_Argv(1);
    else if(n==1)s=start.kind==1?start.map:AW_MiniwindActive()?AW_Miniwind()->town:"";
    town=AW_TownFind(s);
    if(n>3 || town<0 || !(AW_Town(town)->flags&AW_TOWN_TELEPORT)){
        Con_Printf("Usage: aw_quick_start [town] <town with an arrival point, e.g. balmora> | map MAP X Y Z YAW\n");return;
    }
    memset(&r,0,sizeof(r));copy_name(r.target,sizeof(r.target),AW_Town(town)->name);
    if(!AW_TownArrival(r.target,0,r.arrival,&r.yaw) || !quick_character()){
        Con_Printf("Quick start: %s or the character catalogue not found.\n",AW_Town(town)->title);
        if(!sv.active)Cbuf_AddText("aw_main_menu\n");
        return;
    }
    quick_go(&r,AW_Town(town)->title);
}
static void demo_start(void) {
    FILE *f;
    pending=0;AW_StoryReset(0);AW_SaveReset();
    if(early_game_demo_start_1.value) {
        Con_Printf("early_game_demo_start_1: Seyda Neen town center, track 04.\n");
        if(!AW_MusicStartTrack(4))
            Con_Printf("Track 04 unavailable in exploration playlist; using normal music selection.\n");
        /* The exterior's info_player_start is the town-center point. Its
         * normal spawn path still checks the standing hull and nearby exits. */
        Cbuf_AddText("map seyda\n");
    } else {
        char prison[AW_MAP_PATH_SIZE];
        if(COM_FOpenFile(AW_MapPath("prison",prison,sizeof(prison)),&f)>=0 && f) {
            fclose(f);Cbuf_AddText("map prison\n");
        } else Cbuf_AddText("map seyda\n");
    }
}
static void scene_entry(void) {if(tp_hold("aw_scene"))return;tp_cmd=1;scene_command();tp_cmd=0;}
static void teleport_entry(void) {if(tp_hold("aw_teleport"))return;tp_cmd=1;teleport_command();tp_cmd=0;}
/* The game-state reset's "scene loads" module (aw_loadfail.c): the scene's state dropped, the followers left behind.
 * OPENING-VANITY-CAMERA-64: the story and the save state are modules of their own, reset before this one; this reset
 * reset them again in their dbg restartgame form (AW_StoryReset(0)), so a New Game's opening lost its stage and its
 * CharGenState and ran as an unrestricted game (the idle orbit and the view switch on the ship and the pier). */
void AW_SceneLoadReset(void) {
    tp_held_drop("a new game starts");   /* DBG-TP-DURING-LOAD-66: a held dbg tp is session state (New Game resets it) */
    hors_after_start=0;                  /* DBG-HORS-AFTER-CENSUS-67: a pending bare 'dbg aw hors' from the menu */
    nerevarine_after_start=0;            /* DBG-AW-ENDGAME-START-72: and a pending 'dbg aw nerevarine' */
    AW_SceneCancelTransition();
    load_recovering=0;load_from.valid=0;load_box_wanted=0;travel_pending=NULL;
    /* SCENE-LOAD-FAIL-FALLBACK-67: the load error, the map load in flight and the refusal memos are session state */
    memset(&lerr,0,sizeof(lerr));memset(&lcause,0,sizeof(lcause));map_loading=0;
    via_next[0]=load_via[0]=crossing_refused[0]=prechecked[0]=0;
    memset(&play_spot,0,sizeof(play_spot));   /* the spot of play an error loads again (NET-VIVEC-ENTITY-PACKET-OVERFLOW-66) */
    /* AW-RECOVER: the previous map's spot, the chain's step and the last recovery are session state */
    memset(&prev_spot,0,sizeof(prev_spot));memset(&recovered,0,sizeof(recovered));play_now=recover_step=0;
    mem_retry=aw_scene_purge_test=0;   /* MEMORY-EMERGENCY-PURGE-64: the one retry and the test aid's shortage */
    if(aw_scene_followers && sv.active && svs.clients && svs.clients[0].edict)aw_scene_followers(svs.clients[0].edict,-1);
    /* DAGOTH-UR-CAVERN-VANISHES-72: a place still loaded is the last game's: its next load keeps nothing of it */
    place_of_last_game=sv.active && svs.clients && svs.clients[0].edict?1:0;
}
void AW_SceneInit(void) {
    AW_HarvestInit();
    Cmd_AddCommand("aw_debug_hors",hors_command);
    Cmd_AddCommand("aw_debug_nerevarine",nerevarine_command);   /* DBG-AW-ENDGAME-START-72 */
    Cvar_RegisterVariable(&intro_docks_variant);
    Cvar_RegisterVariable(&aw_arrival_clear);   /* DOOR-ARRIVAL-INSIDE-ACTOR-66 (default 1) */
    Cvar_RegisterVariable(&aw_arrival_hold);    /* MOURNHOLD-BAZAAR-UNDER-WATER-67 (default 1) */
    Cvar_RegisterVariable(&target_style);Cmd_AddCommand("aw_target_place",target_style_command);
    Cvar_RegisterVariable(&label_style);Cmd_AddCommand("aw_label_style",label_style_command);
    Cvar_RegisterVariable(&target_names);Cmd_AddCommand("aw_target_names_set",target_names_command);
    Cvar_RegisterVariable(&name_labels);Cmd_AddCommand("aw_name_labels_set",name_labels_command);
    Cvar_RegisterVariable(&noclip_use);   /* DBG-NOCLIP-USE-PROMPT-HIDDEN-75 (default 0) */
    Cmd_AddCommand("aw_door_status",door_status);
    Cmd_AddCommand("aw_travel",travel_command);   /* dbg travel: the travel menu's own keys for a script (DBG-TRAVEL-SERVICE-75) */
    Cvar_RegisterVariable(&early_game_demo_start_1);
    Cmd_AddCommand("aw_scene",scene_entry);
    Cmd_AddCommand("aw_teleport",teleport_entry);
    Cmd_AddCommand("aw_shroompicker",shroompicker_command);
    Cmd_AddCommand("aw_demo_start",demo_start);
    Cmd_AddCommand("aw_quick_start",quick_start);
    /* aw_debug.c binds aw_save.c's aw_save_entry_refuse to AW_SceneSaveEntryRefuse (CHIM-32MB-SAVE-ENTRY-48) */
}
