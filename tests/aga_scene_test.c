/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "quakedef.h"
#include <assert.h>
#include "aw_story.h"
#include "aw_character.h"
#include "aw_region.h"
#include "aw_world.h"
#include "chim/chim.h"
#include "aw_harvest_runtime.h"
#include "aw_loaderr.h"
#include "aw_links.h"      /* AW_SceneMapDoor: the map's door markers */
#include "aw_activate.h"   /* AW_SceneFocusKind and its kinds */
#include "aw_travel.h"     /* the travel services' rows and fares (BALMORA-STRIDER-TOWN-TABLE-ONLY-75) */
aw_character_t aw_character;
/* SCENE-LOAD-FAIL-FALLBACK-67: the check before leaving (aw_loadfail.c in the game): a map refused as too big for this
 * start's memory (balmora) or with a short file (census) */
static int precheck_hook(const char *map,aw_loaderr_t *e){
 if(!strcmp(map,"balmora")){e->kind=AW_LOADERR_MEMORY;e->need=20000L*1024;e->have=9000L*1024;strcpy(e->arena,"map");return 1;}
 if(!strcmp(map,"census")){
  e->kind=AW_LOADERR_BROKEN;e->broken=AW_BROKEN_SHORT;e->lump=7;e->offset=4096;e->file_bytes=4096;
  strcpy(e->file,"maps/census.bsp");strcpy(e->detail,"a lump runs past the end of the file (checked before leaving)");return 1;
 }
 return 0;
}
/* AW-RECOVER: the newest autosave (aw_save.c in the game, through aw_loadfail.c): its load queued as a saved game's is,
 * here of census; and a saved game's failed load dropped */
static int fixture_autosaves,fixture_drops;
static int fixture_autosave(char *label,int size){
 fixture_autosaves++;snprintf(label,size,"Autosave 2");Cbuf_InsertText("map census\n");return 1;
}
static void fixture_save_drop(void){fixture_drops++;}
/* MEMORY-EMERGENCY-PURGE-64: the emergency purge (aw_loadfail.c in the game): counted, for which place, and the bytes it
 * says it gave back (-1: switched off) */
static int fixture_purges;static long fixture_purge_given;static char fixture_purge_map[32];
static long fixture_purge(const char *map){fixture_purges++;snprintf(fixture_purge_map,sizeof(fixture_purge_map),"%s",map);return fixture_purge_given;}
void AW_HeapAuditReport(const char *scene){}
qboolean noclip_anglehack;
kbutton_t in_mlook;
static float door_duration;static int audio_open,audio_close;
float AW_DoorSound(unsigned ref,int close){if(close)audio_close++;else audio_open++;return door_duration;}
/* DBG-HORS0-SCRIPTED-STATE-73: which writer of the after-census state each call took, counted: the engine's preset
 * (AW_CharacterHors, with Sellus Gravius's duties), or Hors without them and the generated script AW_AfterCensus */
static int hors_presets,hors_census_presets,after_census_starts;
int AW_CharacterHors(void){hors_presets++;aw_character.valid=1;strcpy(aw_story.name,"Hors");return 1;}
/* DBG-HORS-AFTER-CENSUS-67: the bare 'dbg aw hors' (the script host and New Game's reset are not in this fixture) */
int AW_CharacterHorsCensus(void){hors_census_presets++;aw_character.valid=1;strcpy(aw_story.name,"Hors");return 1;}
int AW_MwscriptAfterCensus(void){after_census_starts++;return 0;}
/* DBG-AW-ENDGAME-START-72: 'dbg aw nerevarine' (the script host's AW_EndgameStart and the levelling module are not in
 * this fixture): counted; the sheet's health as a level-30 Hors's (aw_levelup.c AW_LevelupEndgame) */
static int endgame_scripts,endgame_sheets,endgame_level;
int AW_MwscriptEndgameStart(void){endgame_scripts++;return 1;}
int AW_LevelupEndgame(int level){endgame_sheets++;endgame_level=level;aw_character.current[0]=390;return 1;}
void (*aw_game_reset)(int new_game);
static int preset_calls,preset_female;static char preset_race[32];
int AW_CharacterPreset(const char *race,const char *clas,const char *birth,int female,const char *name){
 preset_calls++;preset_female=female;strcpy(preset_race,race);(void)clas;(void)birth;
 aw_character.valid=1;strcpy(aw_story.name,name);return 1;
}
keydest_t key_dest=key_game;double realtime;
#define ORIGINAL_STRINGS "\0aw_npc\0Fargoth\0worldspawn\0Darvame Hleran\0Selvil Sareloth\0progs/v_nord.mdl"
char *pr_strings=ORIGINAL_STRINGS "\0func_wall\0*1";
static int harvest_fixture,section_doors;
/* TREES-DEPTH-56 (HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47): the eye's sight (aw_scenery.c aw_sight; here the hook
 * stubs' stand-in) that aw_scene.c's harvest wrappers set around the plant's aim: the traces made with it set and those
 * made with it clear, the ones set that are not the plant's view ray or its point test, and an owned plant (its theft's
 * witnesses must look with it clear: the theft hook below) */
extern int aw_sight;
extern void (*aw_harvest_theft)(const char *owner,const char *id,int count);
static int sight_traces,sight_clear,sight_wrong,harvest_owned,thefts,theft_sight;
static void fixture_theft(const char *owner,const char *id,int count){(void)owner;(void)id;(void)count;thefts++;theft_sight|=aw_sight;}
/* ROOM-ARRIVAL-STAND-NO-SPOT-67 (v0.0.68): Seyda Neen's doors into the flooded fixture room, as the Forgotten Sewer's
 * trap door leads into its hall once a crank has flooded it: a marker in the water closed above, one in the pillar */
static int flooded_doors;
/* DOOR-LOAD-DISABLED-STILL-USED-68: Seyda Neen's door bank with two load doors in one doorway, as Skaal Village's
 * Rigmor's Hut (Ex_S_door_rigmor, 8398850) and The Blodskaal's House (Ex_S_door_rigmor2, 8418049); the references a
 * script has switched off (the world change list's answer, aw_mwhost.c AW_ObjectDisabled) */
static int twin_doors;static unsigned door_off_a,door_off_b;
static int fixture_door_disabled(unsigned reference){return reference && (reference==door_off_a || reference==door_off_b);}
static eval_t harvest_reference;
static model_t harvest_world,harvest_model;
static char object_name[80];
static cvar_t *names_option;
static edict_t target;static int target_trace;
/* TELEKINESIS-EFFECT-73: the player's Telekinesis in feet (aw_combat.c's effect pool in the game); the load doors' state
 * (aw_hinged_door.c AW_DoorFocus: 1 locked, 2 trapped), their lock (AW_HingedDoorLoadLock: 1 refused; the use it was
 * asked as) and the glows of a door used at range (aw_magic.c AW_MagicGlow) */
extern float (*aw_combat_effect_magnitude)(struct edict_s *actor,int effect);
extern int (*aw_door_focus)(unsigned reference,int *level);
extern int (*aw_load_door_lock)(unsigned reference,int use);
extern int (*aw_scene_glow)(const float mins[3],const float maxs[3],int mgef,float seconds);
/* the person's distance along the view (0: half the ray, as the fixture always had it; below 0: not there) and an item
 * aimed at that distance (aw_inventory.c in the game; -1: none) */
static float tk_actor,tk_item=-1,tk_inv_extra;static int tk_item_uses;
/* the item is aimed within the activation distance (48) plus what Telekinesis gives aw_inventory.c this moment */
static int tk_item_aimed(void){return tk_item>=0 && tk_item<=48+tk_inv_extra;}
void AW_InventoryReachExtra(float extra){tk_inv_extra=extra;}
float AW_InventoryAimDistance(void){return tk_item_aimed()?tk_item:-1;}
int AW_InventoryUse(void){if(!tk_item_aimed())return 0;tk_item_uses++;return 1;}
static float tk_feet;static int tk_flags,tk_refused,tk_use=-1,tk_glows,tk_glow_mgef;static float tk_glow_lo[3],tk_glow_hi[3];
static float tk_magnitude(struct edict_s *actor,int effect){(void)actor;return effect==59?tk_feet:0;}
static int tk_door_focus(unsigned reference,int *level){(void)reference;if(level)*level=tk_flags&1?50:0;return tk_flags;}
static int tk_lock(unsigned reference,int use){(void)reference;tk_use=use;return tk_refused;}
static int tk_glow(const float mins[3],const float maxs[3],int mgef,float seconds){
 int k;tk_glows++;tk_glow_mgef=mgef;assert(seconds==1.0f);
 for(k=0;k<3;k++){tk_glow_lo[k]=mins[k];tk_glow_hi[k]=maxs[k];}
 return 24;
}
static int voice_aim,prompt,travel_trace;
static char drawn[2048];
static char hint[80];
static eval_t role,voice;
static ddef_t deadline_global;
static float globals[1];float *pr_globals=globals;
viddef_t vid;refdef_t r_refdef;int scr_copyeverything;
/* This fixture's harvest representation is inline brush only. */
qboolean Mod_CanFindName(const char *name){(void)name;assert(0);return false;}
model_t *Mod_ForName(char *name,qboolean crash){(void)name;(void)crash;assert(0);return NULL;}
edict_t *EDICT_NUM(int n){return &target;}
ddef_t *ED_FindGlobal(char *name){return &deadline_global;}
int host_framecount; /* npc_target caches its result per frame: each call below is a new frame */
#define AW_SceneTargetName() (host_framecount++,AW_SceneTargetName())
#define AW_SceneDraw() (host_framecount++,AW_SceneDraw())
#define AW_SceneUse() (host_framecount++,AW_SceneUse())
int AW_UISpeakerAtRight(void){return 0;}
/* the dialogue table (aw_glut.c): no NPC has a dialogue row here, so a travel provider's use key opens its menu */
int AW_GlutNpcOf(struct edict_s *e){(void)e;return -1;}
void AW_UIObjectName(const char *name,int style){if(name)strcpy(object_name,name);}
void S_LocalSound(char *name){}
int AW_IntroUse(void){return 0;}
static int opening_hint;   /* INFO-BOX-TEXT-CUT-62: an activator of the opening (the identification papers) */
int AW_OpeningHint(const char **name,const char **action){
 if(!opening_hint)return 0;
 *name="Identification papers";*action="E: Read";return 1;   /* PROMPT-KEYS-BOUND-75: key first (aw_opening.c) */
}
/* A placed item or container the crosshair is on (aw_inventory.c) and the box drawn over the view (aw_ui.c) */
static int focus_kind,box_calls;static char box_name[80],box_line2[48],box_line3[48];
void AW_UIFocusBox(const char *name,const char *line2,const char *line3,int owned){
 box_calls++;strcpy(box_name,name);strcpy(box_line2,line2?line2:"");strcpy(box_line3,line3?line3:"");
}
/* FOCUS-BOX-NO-TRAPPED-WORD-75: the basket's lock and trap (bit 1 locked at level 50, bit 2 trapped) in the lines
 * aw_inventory.c's AW_PlacedFocus gives a container and its AW_PlacedFocusState (tests/aga_focus_pickup_test.c checks
 * the real ones, and the status line's words); the quill's weight and value lines */
static int box_state,box_flags;
/* AIM-BOX-NO-WEIGHT-VALUE-72: the quill's lines in the words AW_PlacedFocus writes ("%s: %s" of the weight as
 * aw_inventory.c weight_text gives it, "%s: %d" of the value), and whether taking it is theft */
static const char *item_weight="Weight: 0.1",*item_value="Value: 1";static int item_steal;
int AW_PlacedFocus(const char **name,char *weight_line,char *value_line,int line_size,int *owned){
 box_flags=0;
 if(!focus_kind && !tk_item_aimed())return 0;   /* TELEKINESIS-EFFECT-73: the quill at range */
 *name=focus_kind!=2?"Quill Pen":"Basket";weight_line[0]=value_line[0]=0;*owned=0;
 if(focus_kind==2){
  if(box_state&1)snprintf(weight_line,line_size,"Lock Level: 50");
  if(box_state&2)snprintf(value_line,line_size,"Trapped");
  box_flags=box_state&3;
 }else if(box_state&4){snprintf(weight_line,line_size,"%s",item_weight);snprintf(value_line,line_size,"%s",item_value);}
 return 1;
}
int AW_PlacedFocusState(int *level){*level=box_flags&1?50:0;return box_flags;}
int AW_FocusStateLine(int flags,int level,char *line,int size){
 snprintf(line,size,"%s%s",flags&1?"Locked, level 50":"",flags&2?(flags&1?", trapped":"Trapped"):"");
 assert(!(flags&1) || level==50);
 return line[0]!=0;
}
/* LOCK-TRAP-PROMPT-WORDS-75: the basket's action line, locked or not, is "E: Open" with nothing readied (aw_inventory.c
 * container_prompt; its words in tests/aga_focus_pickup_test.c) */
int AW_ItemPrompt(char *line,int size,int *steal){
 if(!focus_kind && !tk_item_aimed())return 0;
 strcpy(line,focus_kind==2?"E: Open":item_steal?"E: Steal":"E: Take");*steal=focus_kind!=2 && item_steal;return 1;
}
/* LOCK-TRAP-PROMPT-WORDS-75: aw_security.c's action line of a lock (its rules in tests/aga_security_test.c, the readied
 * tool and the keys as bound in tests/aga_security_glue_test.c): LOCK_TOOL the tool readied (1 a lockpick, 2 a probe) */
#include "aw_security.h"
/* PROMPT-KEYS-BOUND-75: aw_textdef.c's use prompt (checked itself in tests/aga_textdef_keys_test.c): USE_KEY the key
 * bound to the use command now */
static const char *use_key="E";
int AW_TextUsePrompt(const char *word,char *out,int size){snprintf(out,size,"%s: %s",use_key,word);return 1;}
static int lock_tool,lock_prompts;
int AW_SecurityLockPrompt(int locked,int trapped,int key,const char *word,char *line,int size){
 int a=locked && key?AW_LOCK_ACT_UNLOCK:locked && lock_tool==1?AW_LOCK_ACT_PICK:trapped && lock_tool==2?AW_LOCK_ACT_DISARM:
       AW_LOCK_ACT_OPEN;
 lock_prompts++;
 if(a==AW_LOCK_ACT_OPEN || a==AW_LOCK_ACT_UNLOCK)snprintf(line,size,"%s: %s",use_key,a==AW_LOCK_ACT_OPEN?word:"Unlock");
 else snprintf(line,size,"%s",a==AW_LOCK_ACT_PICK?"Mouse1: Pick lock":"Mouse1: Disarm trap");
 return a;
}
/* and a door's (aw_inventory.c AW_DoorFocusLines, checked in tests/aga_focus_pickup_test.c): its flags as
 * aw_hinged_door.c AW_DoorFocus gives them, bit 1 locked with its level, bit 2 trapped */
int AW_DoorFocusLines(int flags,int level,char *lock_line,char *trap_line,int size){
 lock_line[0]=trap_line[0]=0;
 if((flags&1) && level>0)snprintf(lock_line,size,"Lock Level: %d",level);
 if(flags&2)snprintf(trap_line,size,"Trapped");
 return lock_line[0] || trap_line[0];
}
static int hinged_door;
extern int (*aw_hinged_hint)(const char **name,const char **action);
static int door_hint(const char **name,const char **action){
 if(!hinged_door)return 0;
 *name="Door";*action="E: Open";return 1;   /* LOCK-TRAP-PROMPT-WORDS-75 (aw_hinged_door.c AW_HingedDoorHint) */
}
/* HUD-TEXTS-OVERLAP-67: the hinged door's distance along the view, weighed in the one focus a frame */
extern float (*aw_hinged_aim)(void);
static float door_aim_at(void){return hinged_door?30:-1;}
int AW_ConsoleCharHeight(void){return 8;}
/* AIM-BOX-NO-WEIGHT-VALUE-72: the console font's width, 8 (aw_console_size normal) or 4 (the small font, the default) */
static int console_cw=8;
int AW_ConsoleCharWidth(void){return console_cw;}
static int hint_x[80],hint_y[80],hint_red[80];   /* where each character of HINT was drawn, and whether in red */
void AW_ConsoleCharacter(int x,int y,int c){int n=strlen(hint);assert(n<79);hint_x[n]=x;hint_y[n]=y;hint_red[n]=0;hint[n]=c;hint[n+1]=0;}
void AW_ConsoleCharacterRed(int x,int y,int c,int red){(void)red;AW_ConsoleCharacter(x,y,c);hint_red[strlen(hint)-1]=1;}
/* and the active-effect icons' box this frame (aw_fxrow.c): FX_BOX when FX_BOX_ON */
extern int (*aw_fx_hud_box)(int *box);
static int fx_box[4],fx_box_on;
static int fx_box_now(int *box){if(!fx_box_on)return 0;memcpy(box,fx_box,sizeof(fx_box));return 1;}
int AW_UIMode(void){return 2;}
int AW_UIColor(int r,int g,int b){return (r+g+b)%256;}
void AW_UIFill(int x,int y,int w,int h,int c){assert(x>=0 && y>=0 && x+w<=320 && y+h<=200);}
void AW_UIBox(int a,int b,int c,int d){}
void AW_UISmallBegin(void){}
void AW_UISmallEnd(void){}
/* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: the texts drawn in a colour of their own (the travel box's lit row), and it */
static char lit_drawn[512];static int lit_colour=-1;
void AW_UITextBox(int a,int b,int c,int d,const char *s,int e){
 strcat(drawn,s);strcat(drawn,"|");
 if(e>=0 && strlen(lit_drawn)+strlen(s)+2<sizeof(lit_drawn)){strcat(lit_drawn,s);strcat(lit_drawn,"|");lit_colour=e;}
}
/* the menus' pointer (aw_menu.c) the travel box has, set by the test; the world windows' pointer (aw_worldui.c, the
 * conversation's) the box's opening puts it on; the Menu Click of a row's press (aw_worldui.c's sound hook) */
static int menu_px=160,menu_py=63,world_px=150,world_py=88,placed,clicks;
int AW_MenuPointer(int *x,int *y){*x=menu_px;*y=menu_py;return 1;}
void AW_MenuPointerPlace(int x,int y){menu_px=x;menu_py=y;placed++;}
void AW_WorldUIPointer(int *x,int *y){*x=world_px;*y=world_py;}
extern int (*aw_worldui_sound)(const char *id);
static int click_sound(const char *id){if(!strcmp(id,"Menu Click"))clicks++;return 1;}
int AW_IntroPromptActive(void){return prompt;}
int AW_UIVoiceAimOnly(void){return voice_aim;}
int AW_CharacterActive(void){return 0;}
void AW_GallerySpawn(edict_t *p){AW_RegionWorldModel(sv.name,0);}
void AW_StreamTick(const char *path){}
float AW_StreamLookahead(void){return 1.5f;}
int AW_CellChangeMethod(void){return 1;}
void AW_StreamTransitionBegin(void){}
void AW_StreamTransitionReady(void){}
int AW_CharacterLoad(void){return 0;}
float AW_CharacterEyeHeight(void){return 0;}
int AW_ReaderActive(void){return 0;}
int AW_RegionLoadingFrozen(void){return 1;}
void AW_SetNextLoadingStyle(aw_loading_style_t style){}
static int requested_loading_delays;
void AW_SetNextLoadingDelay(void){requested_loading_delays++;}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
void Cvar_SetValue(char *s,float v){if(names_option && !strcmp(s,names_option->name))names_option->value=v;}
server_t sv;server_static_t svs;
/* Use the real client reset, final signon and pitch-drift routines. */
entity_t cl_temp_entities[MAX_TEMP_ENTITIES];beam_t cl_beams[MAX_BEAMS];
double host_frametime=.02;
cvar_t cl_forwardspeed={"cl_forwardspeed","200",false,false,200};
extern cvar_t v_centermove,v_centerspeed;
extern void V_DriftPitch(void);
static int signon_finished;
static int scene_voice_begins,scene_voice_ends,scene_voice_cancels,scene_voice_armed;
void S_BeginSceneVoice(void){scene_voice_begins++;scene_voice_armed=1;}
void S_EndSceneVoice(void){assert(scene_voice_armed);scene_voice_ends++;scene_voice_armed=0;}
void S_CancelSceneVoice(void){scene_voice_cancels++;scene_voice_armed=0;}
void Host_ClearMemory(void){}
void R_ClearEfrags(qboolean preserve){}
void SZ_Clear(sizebuf_t *buf){buf->cursize=0;}
void MSG_WriteByte(sizebuf_t *buf,int value){}
void MSG_WriteString(sizebuf_t *buf,char *value){}
void Cache_Report(void){}
void *Cache_Check(cache_user_t *c){(void)c;return NULL;}   /* the actor aim's frame box: whole-model bounds here */
void SCR_EndLoadingPlaque(void){signon_finished++;}
void Con_DPrintf(char *fmt,...){}
char *va(char *fmt,...){return "";}
/* Legacy spawn angle packets arrive before final signon. Model their actual
 * integer/byte round trip, including signed yaw, then call real client signon. */
static void finish_signon(edict_t *p){
 int i;
 for(i=0;i<3;i++)cl.viewangles[i]=(signed char)(((int)p->v.angles[i]*256/360)&255)*(360.0f/256);
 cls.signon=3;CL_SignonReply();
 cls.signon=SIGNONS;CL_SignonReply();
}
static char queued[64];static eval_t goal,torch,hand_state,hand_started,attack_latched;static int clear_buttons,events,occluded;
static void (*start_demo)(void),(*teleport)(void),(*scene)(void),(*shroompicker)(void);static cvar_t *demo_option;
/* DAGOTH-UR-CAVERN-VANISHES-72: 'dbg aw hors' (aw_debug_hors), the place's unload capture (AW_SaveLeave, aw_save.c in
 * the game) and the followers taken along (aw_mwhost.c in the game), counted; New Game's reset as the registry runs the
 * scene's module (aw_loadfail.c game_reset -> reset_scene) */
static void (*hors)(void);static int save_leaves,followers_taken,fixture_resets;
/* DBG-AW-ENDGAME-START-72: 'dbg aw nerevarine' (aw_debug_nerevarine); endgame_doors: the Facility Cavern's door bank
 * holds its exit door 258122 into the Lower Facility (Morrowind.esm; the built bank's line), else this fixture's
 * general bank without it */
static void (*nerevarine)(void);static int endgame_doors;
/* DBG-TRAVEL-SERVICE-75: 'dbg travel' (aw_travel), its lines (travel_said) and the key handler it presses the menu's
 * keys through: a key down goes to the travel menu first, as keys.c Key_Event gives it */
static void (*travel_cmd)(void);static char travel_said[1024];
void Key_Event(int key,qboolean down){if(down)AW_TravelKey(key);}
#ifdef STRIDER_OWN_ROWS
/* BALMORA-STRIDER-TOWN-TABLE-ONLY-75: the image's travel services table (travel.txt, tools/prepare_travel.py) with both
 * town striders' own records, their destinations from the records' DODT/DNAM as the image's build resolves them; the
 * strider is named by his record id (aw_source_id, here his name) */
static const char strider_rows[]=
    "AWT1|4000.000|16000.000|10\n"
    "D|darvame hleran|0|balmora|10.000|-20.500|56.875|90.000|-21319.0|-18232.0|1178.0|15|3|Balmora\n"
    "D|darvame hleran|0|vf0402|1.000|2.000|3.000|180.000|-86000.0|91000.0|1000.0|44|11|Gnisis\n"
    "D|darvame hleran|0|vf1450|4.000|5.000|6.000|0.000|52000.0|-48000.0|900.0|17|4|Suran\n"
    "D|darvame hleran|0|vf0147|7.000|8.000|9.000|270.000|32207.0|-72224.0|1006.0|11|2|Vivec\n"
    "D|selvil sareloth|0|vf0801|12.000|-4.000|40.000|90.000|-16000.0|52000.0|2000.0|18|4|Ald-ruhn\n"
    "D|selvil sareloth|0|seyda|-5.000|35.000|77.000|90.000|-11000.0|-71000.0|200.0|15|3|Seyda Neen\n"
    "D|selvil sareloth|0|vf1450|4.000|5.000|6.000|0.000|52000.0|-48000.0|900.0|21|4|Suran\n"
    "D|selvil sareloth|0|vf0147|7.000|8.000|9.000|270.000|32207.0|-72224.0|1006.0|21|4|Vivec\n";
static eval_t source_id;
#endif
static void fixture_followers(edict_t *player,int leave){(void)player;if(leave>0)followers_taken++;}
static void fixture_game_reset(int new_game){(void)new_game;fixture_resets++;AW_SceneLoadReset();}
static int command_argc;static char *command_args[8];
static int opening_track=-1,ship_available=1,narrow_room;
static int world_map_unavailable,map_place_calls,map_place_blocked;static vec3_t last_map_arrival;
static int picker_file_mode,picker_file_reads,picker_list_rows;
static char notice[96];
/* A partial-area build's notice file (aw_miniwind.c) and its missing rooms. */
#include "aw_miniwind.h"
static int miniwind_fixture,miniwind_rooms_missing,miniwind_pure_exterior,miniwind_direct;static void (*quick)(void);
extern const char *(*aw_chim_town_map)(const char *town);
static const char *balmora_frame(const char *town){return strcmp(town,"balmora")?NULL:"maps/balmora-chim.bsp";}
void AW_UISubtitle(const char *name,const char *text,double duration){strcpy(notice,text);}
void AW_UIPickupNotice(const char *text,double duration){AW_UISubtitle("",text,duration);}
static cvar_t *labels_option;
void Cvar_RegisterVariable(cvar_t *c){if(!strcmp(c->name,"aw_target_names"))names_option=c;else if(!strcmp(c->name,"aw_name_labels"))labels_option=c;else demo_option=c;c->value=atof(c->string);}
/* dbg door roulette: the rooms this fixture's disk holds (bmcaius, census; 2 also mi5b8154939f7aa without a start) */
static int roulette_fixture;
/* DBG-TP-LORDVIVEC-69: this disk's teleport-names.txt holds two being places (lordvivec, nobody) */
static int names_fixture;
/* dbg door roulette [SEED] as the console routes it (aw_console.c): aw_teleport roulette [SEED]; the test sets
 * command_args[1..] as the roulette's own arguments */
static void roulette(void){
 char *saved[8];int n=command_argc,i;
 for(i=0;i<8;i++)saved[i]=command_args[i];
 command_args[0]="aw_teleport";command_args[1]="roulette";
 for(i=1;i<n && i+1<8;i++)command_args[i+1]=saved[i];
 command_argc=n+1;teleport();
 for(i=0;i<8;i++)command_args[i]=saved[i];
 command_argc=n;
}
void Cmd_AddCommand(char *name,void(*fn)(void)){if(!strcmp(name,"aw_demo_start"))start_demo=fn;else if(!strcmp(name,"aw_teleport"))teleport=fn;else if(!strcmp(name,"aw_scene"))scene=fn;else if(!strcmp(name,"aw_shroompicker"))shroompicker=fn;else if(!strcmp(name,"aw_quick_start"))quick=fn;else if(!strcmp(name,"aw_debug_hors"))hors=fn;else if(!strcmp(name,"aw_debug_nerevarine"))nerevarine=fn;else if(!strcmp(name,"aw_travel"))travel_cmd=fn;}
int Cmd_Argc(void){return command_argc;}
char *Cmd_Argv(int i){return i<command_argc?command_args[i]:"";}
/* dbg travel WORDS as the console routes it (aw_console.c: aw_travel WORDS); its lines collected in travel_said */
static void travel_run(char *a,char *b,char *c){
 travel_said[0]=0;command_args[0]="aw_travel";command_args[1]=a;command_args[2]=b;command_args[3]=c;
 command_argc=c?4:b?3:2;travel_cmd();command_argc=0;
}
/* dbg tp TEXT through the list (aw_tpplaces.c AW_TpPlacesFind, here instead of the stub): the text the list is asked
 * for; these two names it takes (DBG-TP-ROOM-NAME-COMMA-67, DBG-TP-ALL-NAMED-PLACES-68), every other it does not hold */
static char list_asked[160];
int AW_TpPlacesFind(const char *text){
 snprintf(list_asked,sizeof(list_asked),"%s",text);
 return !strcmp(text,"Bamz-Amschend, Hall of Wails") || !strcmp(text,"thirsk");
}
int AW_MusicStartTrack(int id){opening_track=id;return 1;}
static int excluded_interiors;
/* CHIM-ROOM-16MB-REFUSAL-48: two CHIM room maps, one marked by the builder for 32 MB of Fast RAM; Extra RAM. */
static int room_maps,autoram=1;static char refused_first[96],refused_second[48];
/* CHIM-32MB-SAVE-ENTRY-48: the census office's room map, marked for 32 MB like bigroom (a map dbg tp can reach) */
static int census_marked;
float Cvar_VariableValue(char *name){return !strcmp(name,"aw_autoram")?(float)autoram:0;}
/* CHIM-AUTO-BANK-CLIFF-51: the CHIM cache this start took (chim_world.c Memory op 4, KiB; -1 not decided) */
static int cache_kib=-1;
static int memory_hook(int op,char *first,char *second,int size){(void)first;(void)second;(void)size;return op==4?cache_kib:0;}
int (*aw_chim_memory)(int op,char *first,char *second,int size)=memory_hook;
void AW_UIRoomRefused(const char *first,const char *second){
 if(!first){refused_first[0]=0;return;}
 strcpy(refused_first,first);strcpy(refused_second,second);
}
static int room_map(const char *name,FILE **f){
 /* A BSP29 header (version, then lump 0: offset 124 and the entity text's length) and the worldspawn. */
 /* CHIM-FRAME-16MB-REFUSAL-48: a region frame map marked for 32 MB (bigframe) and one without a mark */
 const char *text=!strcmp(name,"maps/bigroom.chim")?
  "{\n\"classname\" \"worldspawn\"\n\"_chim_world\" \"chimi\"\n\"_chim_room\" \"bigroom\"\n\"_chim_room_fast_mb\" \"32\"\n}\n"
  "{\n\"classname\" \"info_player_start\"\n\"_chim_room_fast_mb\" \"64\"\n}\n":
  !strcmp(name,"maps/bigframe.chim")?
  "{\n\"classname\" \"worldspawn\"\n\"_chim_world\" \"chimi\"\n\"_chim_frame\" \"-7 -4\"\n\"_chim_frame_fast_mb\" \"32\"\n}\n":
  !strcmp(name,"maps/smallframe.chim")?
  "{\n\"classname\" \"worldspawn\"\n\"_chim_world\" \"chimi\"\n\"_chim_frame\" \"-6 -4\"\n}\n":
  "{\n\"classname\" \"worldspawn\"\n\"_chim_world\" \"chimi\"\n\"_chim_room\" \"smallroom\"\n}\n";
 unsigned char h[124];long n=(long)strlen(text);
 memset(h,0,sizeof(h));h[0]=29;h[4]=124;h[8]=(unsigned char)n;h[9]=(unsigned char)(n>>8);
 *f=tmpfile();assert(*f);fwrite(h,1,sizeof(h),*f);fputs(text,*f);rewind(*f);return (int)(124+n);
}
int COM_FOpenFile(char *name,FILE **f){
#ifdef AW_DOOR_ENGINE_CHECK
 /* tools/door_engine_check.c: the files of a built image instead of this fixture's (DOOR-ENTRANCE-AUDIT-51), the
  * rows files of the lands with a store of their own among them (DOOR-CHECK-MODULE-FRAME-MAPS-67) */
 return door_check_open(name,f);
#endif
 if(!strcmp(name,"world/regions-sl.awr")){*f=NULL;return -1;}   /* no Solstheim rows on this disk */
 if(!strcmp(name,"world/regions-mh.awr")){*f=NULL;return -1;}   /* no Mournhold rows on this disk */
 if(roulette_fixture){
  /* room maps with a worldspawn and a start (BSP29 header, entity lump), the only maps on this disk */
  const char *text=!strcmp(name,"maps/bmcaius.bsp")?
   "{\n\"classname\" \"worldspawn\"\n\"message\" \"Caius Cosades' House\"\n\"_aw_cell_int\" \"187\"\n"
   "\"_aw_cell_id\" \"Balmora, Caius Cosades' House\"\n}\n"
   "{\n\"classname\" \"info_player_start\"\n\"origin\" \"40.5 -57.25 64.875\"\n\"angle\" \"-90\"\n}\n":
   !strcmp(name,"maps/census.bsp")?
   "{\n\"classname\" \"worldspawn\"\n\"message\" \"Census and Excise Office\"\n}\n"
   "{\n\"classname\" \"info_player_start\"\n\"origin\" \"12 34 77\"\n}\n":
   roulette_fixture==2 && !strcmp(name,"maps/mi5b8154939f7aa.bsp")?"{\n\"classname\" \"worldspawn\"\n}\n":
   /* CONSOLE-TP-ROOM-NAME-63: the Andrano tomb, no door bank of this disk leads in; its start = its door's arrival */
   roulette_fixture==3 && !strcmp(name,"maps/ri8c361151ce.bsp")?
   "{\n\"classname\" \"worldspawn\"\n\"message\" \"Andrano Ancestral Tomb\"\n}\n"
   "{\n\"classname\" \"info_player_start\"\n\"origin\" \"24 -40 64\"\n\"angle\" \"180\"\n}\n":NULL;
  unsigned char h[124];long n;
  if(!strncmp(name,"maps/",5)){
   if(!text){*f=NULL;return -1;}
   n=(long)strlen(text);memset(h,0,sizeof(h));h[0]=29;h[4]=124;h[8]=(unsigned char)n;h[9]=(unsigned char)(n>>8);
   *f=tmpfile();assert(*f);fwrite(h,1,sizeof(h),*f);fputs(text,*f);rewind(*f);return (int)(124+n);
  }
 }
 if(room_maps && census_marked && !strcmp(name,"maps/census.chim"))return room_map("maps/bigroom.chim",f);
 if(room_maps &&(!strcmp(name,"maps/bigroom.chim") || !strcmp(name,"maps/smallroom.chim") ||
                  !strcmp(name,"maps/bigframe.chim") || !strcmp(name,"maps/smallframe.chim")))return room_map(name,f);
 if(!strcmp(name,"miniwind.txt")){
  const char *s=miniwind_direct?
   "AWMW1\ntown balmora\ntitle ATTENTION: THIS IS A QUICK TEST BUILD\nfeatures DIRECT TO: Caius Cosades House\n"
   "start map bmcaius 22 44 77 90\ncharacter Dark Elf|Battlemage|Charioteer|f|Ilmeni\n":
   "AWMW1\ntown balmora\ntitle ATTENTION: THIS IS A MINIWIND PLAYTEST BUILD\n"
   "features FEATURES ONLY: Balmora exterior (CHIM)\n";
  if(!miniwind_fixture){*f=NULL;return -1;}
  *f=tmpfile();assert(*f);fputs(s,*f);rewind(*f);return strlen(s);
 }
 if(miniwind_rooms_missing && !strcmp(name,"maps/bmcaius.bsp")){*f=NULL;return -1;}
 /* The exterior scope on a pure CHIM image: no Balmora legacy maps, no rooms; only the frame map. */
 if(miniwind_pure_exterior && (!strncmp(name,"maps/bm",7) || !strcmp(name,"maps/balmora.bsp"))){*f=NULL;return -1;}
 if(!strcmp(name,"shroompicker.txt")){
  int i,size;long start;picker_file_reads++;
  if(picker_file_mode==1){*f=NULL;return -1;}
  *f=tmpfile();assert(*f);
  if(picker_file_mode==6)fputs("PAK prefix and another member\n",*f);
  start=ftell(*f);fputs("AWSP1\n",*f);
  for(i=1;i<=10;i++)fprintf(*f,"%d %d %d %s %s %d %.2f %.2f Test mushroom %d\n",
   picker_file_mode==2 && i==2?1:i,i==1,i==1?0:42,
   picker_file_mode==5?"vf0000":"seyda",picker_file_mode==3?"nan":"-10920",
   i==2?-75080:-75120,i==2?17.25:4.,i==2?60.5:64.,i);
  size=ftell(*f)-start;
  if(picker_file_mode==6)fputs("Following PAK member must not be read\n1 1 0 seyda 0 0 0 0 invalid duplicate\n",*f);
  if(picker_file_mode==7)size-=4; /* Member ends within label despite trailing file bytes. */
  if(picker_file_mode==8)size+=40; /* Advertised member extends beyond actual EOF. */
  assert(!fseek(*f,start,SEEK_SET));return picker_file_mode==4?5000:size;
 }
 if(flooded_doors && !strcmp(name,"doors-seyda.txt")){
  const char *s="AWD3\nseyda census 474499 -5 35 25 5 45 35 -12.5 -31 -60 90\tFlooded hall\n"
                "seyda census 474500 -5 35 25 5 45 35 120 -30 7.625 90\tPillar\n";
  *f=tmpfile();assert(*f);fputs(s,*f);rewind(*f);return strlen(s);
 }
 if(twin_doors && !strcmp(name,"doors-seyda.txt")){
  const char *s="AWD3\nseyda census 8398850 -5 35 25 5 45 35 12 34 77 90\tRigmor's Hut\n"
                "seyda census 8418049 -5 35 25 5 45 35 22 44 77 90\tThe Blodskaal's House\n";
  *f=tmpfile();assert(*f);fputs(s,*f);rewind(*f);return strlen(s);
 }
 if(endgame_doors && !strcmp(name,"doors-ri71c3339d8b.txt")){
  /* a door of the cavern that leads elsewhere first (258101 into the Inner Facility), then the exit */
  const char *s="AWD3\nri71c3339d8b rifa4ef181ed 258101 -5 35 25 5 45 35 -24 320 472.875 90\tDagoth Ur, Inner Facility\n"
                "ri71c3339d8b ri504cc05f5e 258122 991.95 1393.41 3561.99 1025.59 1406.65 3607.83 32.75 -841.00 87.375 90.00"
                "\tDagoth Ur, Lower Facility\n";
  *f=tmpfile();assert(*f);fputs(s,*f);rewind(*f);return strlen(s);
 }
 if(section_doors && (!strcmp(name,"doors-vf0000.txt") || !strcmp(name,"doors-mi5b8154939f7aa.txt"))){
  const char *s=!strcmp(name,"doors-vf0000.txt")?
   "AWD3\nvf0000 mi5b8154939f7aa 222000 -5 35 25 5 45 35 -380 758 77 90\tMine entrance\n":
   "AWD3\nmi5b8154939f7aa vf0000 221950 -5 35 25 5 45 35 12 34 77 180\tOriginal exterior exit\n";
  *f=tmpfile();assert(*f);fputs(s,*f);rewind(*f);return strlen(s);
 }
 if(!strcmp(name,"interior-sections.txt")){
  const char *s="AWIS1 2 1\nmi5b8154939f7aa -600 600 -600 320 1600 300\n"
   "mi5b8154939f7ab -300 600 -600 1000 1600 300\n"
   "mi5b8154939f7aa mi5b8154939f7ab 0 -128 16 -192 960 -256 -64 1216 -128\n";
  *f=tmpfile();assert(*f);fputs(s,*f);rewind(*f);return strlen(s);
 }
 if(!strcmp(name,"harvest-vf0000.txt") && harvest_fixture){
  /* TREES-DEPTH-56: harvest_owned adds an owner (HARVEST-INTERIOR-PICK-47: the label's tab and the owner's id) */
  const char *s=harvest_owned?"AWH2 1 1 1\n0 0 0 0 0 original_item\tOriginal item name\n0 0 2\n"
    "aw:h:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa 42 *1 11 0 1 40 0 30 0 0 0 Luminous Russula\tfargoth\n":
    "AWH2 1 1 1\n0 0 0 0 0 original_item\tOriginal item name\n0 0 2\n"
    "aw:h:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa 42 *1 11 0 1 40 0 30 0 0 0 Luminous Russula\n";
  *f=tmpfile();assert(*f);fputs(s,*f);rewind(*f);return strlen(s);
 }
 /* DBG-TP-LORDVIVEC-69: named places that are beings (the map "being", the label the record id) */
 if(names_fixture && !strcmp(name,"teleport-names.txt")){
  const char *s="AWTN1\n# a person or creature: the label is its record id\n"
                "lordvivec|being|0 0 0|0|vivec_god\nnobody|being|0 0 0|0|no_such_being\n";
  *f=tmpfile();assert(*f);fputs(s,*f);rewind(*f);return strlen(s);
 }
 if(!strcmp(name,"world/regions.awr")) {
  unsigned count=1;float town0[7]={-2816,-17920,0,-1024,-1024,1024,1024};
  float town1[7]={-5120,-3072,0,-1024,-1024,1024,1024};
  float region[11]={-512,-17920,0,-256,-1024,1024,1024,-1920,-1920,1920,1920};
  *f=tmpfile();assert(*f);fwrite("AWR2",1,4,*f);fwrite(&count,4,1,*f);
  fwrite(town0,sizeof(town0),1,*f);fwrite(town1,sizeof(town1),1,*f);
  fwrite("vf0000\0\0",1,8,*f);fwrite(region,sizeof(region),1,*f);rewind(*f);return 116;
 }
 if(!strcmp(name,"maps/seyda.bsp") && world_map_unavailable){*f=NULL;return -1;}
 if(!strcmp(name,"excluded-content.txt")){
  /* A quick test build without interiors (tools/build_exclusions.py marker). */
  const char *s="AWX1\ninteriors the interiors\n";
  if(!excluded_interiors){*f=NULL;return -1;}
  *f=tmpfile();assert(*f);fputs(s,*f);rewind(*f);return strlen(s);
 }
#ifdef STRIDER_OWN_ROWS
 if(!strcmp(name,"travel.txt")){*f=tmpfile();assert(*f);fputs(strider_rows,*f);rewind(*f);return (int)strlen(strider_rows);}
#endif

 const char *s="AWD3\nprison seyda 1 -5 35 25 5 45 35 0 0 77 90\tSeyda Neen\nprison evil;quit 2 -5 35 25 5 45 35 0 0 77 90\tInvalid\nprison seyda 3 nan 35 25 5 45 35 0 0 77 90\tInvalid\nseyda - 4 -5 35 25 5 45 35 0 0 0 90\tCensus and Excise Office\nseyda census 474482 -5 235 25 5 245 35 0 0 77 90\tOther doorway\nseyda census 113893 -5 235 25 5 245 35 12 34 77 90\tRegistration entrance\n";
 if(!strcmp(name,"seyda-regions.txt"))s="AWBR1 2 96 540 0 0 77 90 0 0 77 90\nsn000 -1024 -1024 1024 1024 -2048 -2048 2048 2048\nsn001 1024 -1024 2048 1024 128 -2048 2944 2048\n";
 if(!strcmp(name,"doors-balmora.txt") || !strcmp(name,"scene-doors-balmora.txt"))s="AWD3\nbalmora bmcaius 42 -5 35 25 5 45 35 22 44 77 90\tCaius Cosades House\n";
 if(!strcmp(name,"maps/prison.bsp") && !ship_available){*f=NULL;return -1;}
#ifdef BALMORA_AVAILABLE
 if(!strcmp(name,"balmora-regions.txt"))s="AWBR1 1 96 540 0 0 77 90 0 0 77 90\nbm000 -1024 -1024 1024 1024 -2048 -2048 2048 2048\n";
#endif
 *f=tmpfile();assert(*f);fputs(s,*f);rewind(*f);return strlen(s);
}
/* DBG-TP-LORDVIVEC-69: the being route (aw_tpplaces.c AW_TpBeingByIdGo) as this fixture's list answers it: the id
 * asked; vivec_god is a row of the list, any other id is not */
static char being_asked[32];static int being_calls;
int AW_TpBeingByIdGo(const char *id){
 being_calls++;snprintf(being_asked,sizeof(being_asked),"%s",id);
 return !strcmp(id,"vivec_god");
}
static int door_arrival_lines;   /* DBG-TP-DOORLIST-NO-ARRIVAL-LINE-63: "ROOM: at its door's arrival X Y Z." */
static int arrival_steps,arrival_no_room;   /* DOOR-ARRIVAL-INSIDE-ACTOR-66: the arrival's step off an actor */
/* DBG-TP-DURING-LOAD-66: a dbg tp typed during a load: held, replaced, refused, run on arrival, dropped */
static int held_lines,held_replaced,held_refused,held_runs,held_dropped;
void Con_Printf(char *fmt,...){if(!strcmp(fmt,"%ld: %s [%s]\n"))picker_list_rows++;
 if(!strncmp(fmt,"travel: ",8)){size_t n=strlen(travel_said);va_list ap;va_start(ap,fmt);
  vsnprintf(travel_said+n,sizeof(travel_said)-n,fmt,ap);va_end(ap);}
 if(!strncmp(fmt,"Arrival: %s (ref %ld) stood on the arrival point",48))arrival_steps++;
 if(!strncmp(fmt,"Arrival: %s (ref %ld) stands on the arrival point",49))arrival_no_room++;
 if(!strcmp(fmt,"%s: at its door's arrival %ld %ld %ld.\n"))door_arrival_lines++;
 if(!strcmp(fmt,"dbg tp: a load is in progress (%s); %s runs when it has arrived.\n"))held_lines++;
 if(!strcmp(fmt,"dbg tp: %s replaces the held %s.\n"))held_replaced++;
 if(!strcmp(fmt,"dbg tp: a load is in progress; try again when it has arrived.\n"))held_refused++;
 if(!strcmp(fmt,"dbg tp: the load has arrived; %s runs now.\n"))held_runs++;
 if(!strcmp(fmt,"dbg tp: the held %s is dropped: %s.\n") ||
    !strcmp(fmt,"dbg tp: the held %s is dropped: no game is running.\n"))held_dropped++;}
void Sys_Error(char *fmt,...){abort();}
void Cbuf_AddText(char *s){strcpy(queued,s);}
void Cbuf_InsertText(char *s){strcpy(queued,s);}
void IN_AWClearButtons(void){clear_buttons++;}
void AW_MusicSceneEvent(const char *s){events++;}
void AW_MusicPlayBegins(void){}
double Sys_FloatTime(void){return 1;}
int Hunk_LowMark(void){return 1000;}
int Hunk_HighMark(void){return 0;}
static double torch_offset;
static int torch_restores;
double AW_TorchAnimationTime(void){return cl.time+torch_offset;}
void AW_TorchRestoreAnimation(double time){torch_offset=time-cl.time;torch_restores++;}
void AW_TorchResetAnimation(void){torch_offset=0;}
char *ED_NewString(char *text){
 const char *hands="progs/v_nord.mdl";char *at=pr_strings+1;
 assert(!strcmp(text,hands));
 while(strcmp(at,hands))at+=strlen(at)+1;
 return at;
}
eval_t *GetEdictFieldValue(edict_t *p,char *name){
 if(!strcmp(name,"aw_ref") && harvest_fixture){harvest_reference._float=42;return &harvest_reference;}
 if(!strcmp(name,"aw_hand_goal"))return &goal;
 if(!strcmp(name,"aw_hand_state"))return &hand_state;
 if(!strcmp(name,"aw_hand_started"))return &hand_started;
 if(!strcmp(name,"aw_attack_latched"))return &attack_latched;
 if(!strcmp(name,"aw_torch"))return &torch;
 if(!strcmp(name,"aw_intro_role"))return &role;
 if(!strcmp(name,"aw_voice"))return &voice;
#ifdef STRIDER_OWN_ROWS
 if(!strcmp(name,"aw_source_id")){source_id.string=p->v.netname;return &source_id;}
#endif
 return NULL;
}
static int recover_chim,recover_legacy,recover_primes;
static vec3_t recover_last;
int Chim_Active(void){return recover_chim;}
static void recover_prime(vec3_t v){recover_primes++;VectorCopy(v,recover_last);}
qboolean AW_PlacePlayer(edict_t *p,vec3_t v){recover_legacy++;return false;}
void SV_LinkEdict(edict_t *p,qboolean touch){}
static int all_solid,water_feet,calls_mark;
/* The door wall trace (MOVE_NOMONSTERS): its ends, to see which map's coordinates it ran in. */
static int door_traces;static vec3_t door_trace_from,door_trace_to;
/* DOOR-USE-BLOCKED-53: a surface this far before the door's use box on the wall trace (the doorway it is set in) */
static float door_wall;
/* A streamed crossing (type 1): CHIM moved its window, the running map stays (aw_chim_world.c's hook). */
static int stream_crossings;
static int stream_cross_hook(const float *origin,int *cx,int *cy){(void)origin;*cx=-2;*cy=-9;stream_crossings++;return 1;}
/* MOURNHOLD-BAZAAR-UNDER-WATER-67: the Great Bazaar's arrival in its frame map mh0002, as the v0.0.67-dev3 image's own
 * collision has it (traced on tools/chim/collision.py FrameScene, the standing hull, heights of the player's origin): the
 * gate from the Plaza (4218705) and dbg tp greatbazaar put the player at local 1018.26052 -659.99921, 13 units north of
 * the district's own gate to the Plaza. The street (4202246) is level at 90.83 everywhere around, a slab from 57; the
 * gate's wall (4219413) holds the standing box at the point from the slab up to a steep top at 144.82, west of it to
 * 176.77 and south of it to 263.88, and 16 units east of the point it has a flat ledge at 122.5 (empty under it down
 * to the street). Under the district: nothing down to its floor at -495.38, and the water at 0. BZ_SHIFT moves the
 * whole scene (a teleport's own coordinates). Traced in 1/1024 steps like tests/aga_spawn_test.c. */
static int bazaar,bz_nostreet;static vec3_t bz_shift;
static int bazaar_box(const vec3_t q,float *top_normal){
 float x=q[0],y=q[1],z=q[2];
 if(z<-495.38f){*top_normal=1;return 1;}
 if(x>=1028 && x<1042 && y>=-668 && y<-652 && z>=100 && z<=122.5f){*top_normal=1;return 1;}      /* the ledge */
 if(x>=1008 && x<1028 && y>=-668 && y<-652 && z>=57 && z<=144.82f){*top_normal=.13f;return 1;}   /* the wall at the point */
 if(x>=994 && x<1008 && y>=-668 && y<-652 && z>=57 && z<=176.77f){*top_normal=.13f;return 1;}   /* west of it */
 if(x>=990 && x<1050 && y>=-690 && y<-668 && z>=57 && z<=263.88f){*top_normal=.13f;return 1;}   /* the gate, south */
 if(!bz_nostreet && z>=57 && z<=90.83f){*top_normal=1;return 1;}                                 /* the street */
 return 0;
}
static int bazaar_solid(const vec3_t p,float *n){vec3_t q;VectorSubtract(p,bz_shift,q);return bazaar_box(q,n);}
/* a standing box's trace through a fixture's solid (heights of the player's origin), in 1/1024 steps */
static trace_t sampled_move(vec3_t a,vec3_t b,int (*solid)(const vec3_t,float *)){
 trace_t t;int i;float u,previous=0,n=1;vec3_t p;
 memset(&t,0,sizeof t);t.fraction=1;VectorCopy(b,t.endpos);
 t.startsolid=t.allsolid=solid(a,&n);
 for(i=0;i<=1024;i++){
  u=i/1024.f;p[0]=a[0]+u*(b[0]-a[0]);p[1]=a[1]+u*(b[1]-a[1]);p[2]=a[2]+u*(b[2]-a[2]);
  if(!solid(p,&n))t.allsolid=false;
  else if(i && !t.startsolid){
   t.fraction=previous;t.endpos[0]=a[0]+previous*(b[0]-a[0]);t.endpos[1]=a[1]+previous*(b[1]-a[1]);
   t.endpos[2]=a[2]+previous*(b[2]-a[2]);t.plane.normal[2]=n;break;
  }
  previous=u;
 }
 if(t.allsolid){t.fraction=0;VectorCopy(a,t.endpos);}
 return t;
}
static trace_t bazaar_move(vec3_t a,vec3_t b){return sampled_move(a,b,bazaar_solid);}
/* WET-ARRIVAL (v0.0.68): "Sotha Sil, Outer Flooded Halls" (map ri60b45e81e3) as the v0.0.67 image bd761b8's own
 * collision has it (tools/chim/room_scene.py RoomScene, the standing hull, heights of the player's origin): the room
 * box -200.27 -484.18 -119.94 to 1376 548.87 249.4,
 * its edge solid, the water at 0 over the whole box; the hall's floor (4206802) a shell the standing box meets from
 * 0.83 (its top: the feet at -15.8, under the water) down to -32.83 (its underside); the hall's vault from 49.18 (under
 * it) up to 82.82 (its top, outside the hall: where AW_MapPlace stood the player, GetPos 331.425 for the line's -37).
 * SothaSilTeleport's point -12.5 -31 7.625 (the feet at -37 original) and the room's start, the door's arrival from the
 * Inner Flooded Halls, 1256.24 32.79 20.875. Added for the cases: a pillar solid at every height, a pit with no floor
 * down to the edge, and a dry landing whose top is at 20. */
static int flooded;static model_t flooded_world;
static int flooded_box(const vec3_t q,float *top_normal){
 float x=q[0],y=q[1],z=q[2];
 *top_normal=1;
 if(x<=-200.27f+7.32f || x>=1376.0f-7.32f || y<=-484.18f+7.12f || y>=548.87f-7.12f ||
    z<=-119.94f+16.625f || z>=249.4f-16.625f)return 1;                                   /* the room's edge */
 if(x>=100 && x<140 && y>=-50 && y<-10){*top_normal=.13f;return 1;}                      /* a pillar */
 if(x>=1100 && x<1200 && y>=-50 && y<50 && z>=-32.83f && z<=20)return 1;                 /* a dry landing */
 if(!(x>=600 && x<700 && y>=-100 && y<0) && z>=-32.83f && z<=.83f)return 1;             /* the floor; a pit */
 if(z>=49.18f && z<=82.82f)return 1;                                                     /* the vault */
 return 0;
}
int SV_PointContents(vec3_t p){
 if(flooded)return p[2]<0?CONTENTS_WATER:CONTENTS_EMPTY;              /* the room's water plane at 0 */
 if(bazaar)return p[2]-bz_shift[2]<0?CONTENTS_WATER:CONTENTS_EMPTY;   /* the district's water surface at 0 */
 return water_feet?CONTENTS_WATER:CONTENTS_EMPTY;}
/* DOOR-ARRIVAL-INSIDE-ACTOR-66: one actor's box (its origin at its feet) that the position tests see, and world.c's
 * overlap query for it; the console lines of the arrival's step */
static int body_on;static edict_t body;
static int body_overlaps(const vec3_t o,const vec3_t mins,const vec3_t maxs){
 int k;
 for(k=0;k<3;k++)if(o[k]+mins[k]>=body.v.origin[k]+body.v.maxs[k] || o[k]+maxs[k]<=body.v.origin[k]+body.v.mins[k])return 0;
 return 1;
}
edict_t *AW_BodyOverlapping(edict_t *e){return body_on && e!=&body && body_overlaps(e->v.origin,e->v.mins,e->v.maxs)?&body:NULL;}
trace_t SV_Move(vec3_t a,vec3_t mins,vec3_t maxs,vec3_t b,int type,edict_t *p){
 trace_t t;
 /* TREES-DEPTH-56: set only for the plant's view ray (72 units from the eye) and its point test, both MOVE_NORMAL */
 if(aw_sight){
  float d=(b[0]-a[0])*(b[0]-a[0])+(b[1]-a[1])*(b[1]-a[1])+(b[2]-a[2])*(b[2]-a[2]);
  sight_traces++;if(type!=MOVE_NORMAL || (d>.01f && fabs(d-72*72)>.1f))sight_wrong++;
 }else sight_clear++;
 if(flooded)return sampled_move(a,b,flooded_box);
 if(bazaar)return bazaar_move(a,b);
 memset(&t,0,sizeof(t));t.fraction=1;VectorCopy(b,t.endpos);
 /* a position test meets the actor's box (bodies count in MOVE_NORMAL, never in MOVE_NOBODIES) */
 if(body_on && type==MOVE_NORMAL && VectorCompare(a,b) && body_overlaps(a,mins,maxs)){t.startsolid=t.allsolid=true;t.fraction=0;return t;}
 if(all_solid==1 || (all_solid==2 && fabs(a[0])<100 && fabs(a[1])<100)){t.startsolid=t.allsolid=true;t.fraction=0;return t;}
 if(travel_trace){t.fraction=.5;t.ent=occluded?NULL:&target;return t;}
 /* FOCUS-NPC-OVERRIDES-ITEM-62: the use key's choice also asks the plant aim, whose point test (a zero-length move)
  * finds no solid here */
 if(target_trace && VectorCompare(a,b))return t;
 /* HUD-TEXTS-OVERLAP-67: the one focus a frame also asks the load doors (their wall trace, MOVE_NOMONSTERS, below) */
 if(target_trace && type==MOVE_NORMAL){
  float d=(b[0]-a[0])*(b[0]-a[0])+(b[1]-a[1])*(b[1]-a[1])+(b[2]-a[2])*(b[2]-a[2]),tk=72+tk_feet*5.5f;
  assert(fabs(d-72*72)<.1 || fabs(d-tk*tk)<.1);   /* TELEKINESIS-EFFECT-73: the reach with the effect too */
  if(tk_actor<0 || (tk_actor>0 && tk_actor>=sqrt(d)))return t;   /* not there, or past this ray */
  t.fraction=tk_actor>0?tk_actor/sqrt(d):.5;t.ent=occluded?NULL:&target;return t;}
 if(harvest_fixture && occluded){t.fraction=.1f;return t;}
 if(type==MOVE_NOMONSTERS){door_traces++;VectorCopy(a,door_trace_from);VectorCopy(b,door_trace_to);if(occluded)t.fraction=.3f;
  else if(door_wall>0){vec3_t d;VectorSubtract(b,a,d);t.fraction=1-door_wall/Length(d);}
  return t;}
 if(narrow_room){
  if(a[2]>88 || a[2]<66){t.startsolid=t.allsolid=true;t.fraction=0;return t;}
  if(b[2]<66){t.fraction=(a[2]-66)/(a[2]-b[2]);t.endpos[2]=66;t.plane.normal[2]=1;}
  return t;
 }
 if(a[2]>80){t.startsolid=t.allsolid=true;t.fraction=0;return t;}
 if(b[2]<50 && a[2]>=50){t.fraction=(a[2]-50)/(a[2]-b[2]);t.endpos[2]=50;t.plane.normal[2]=1;}
 return t;
}
int main(void){
 int i;edict_t p;client_t client;vec3_t arrival={0,0,77};memset(&p,0,sizeof(p));memset(&client,0,sizeof(client));
 sv.active=true;svs.maxclients=1;svs.clients=&client;client.edict=&p;strcpy(sv.name,"prison");
 sv.model_precache[1]="progs/v_nord.mdl";
 cls.state=ca_connected;p.v.movetype=MOVETYPE_WALK;p.v.health=100;p.v.view_ofs[2]=30;goal._float=1;cl.viewangles[1]=90;
 torch._float=1;assert(AW_Interior());
 cl.viewangles[1]=0;assert(!AW_SceneUse());cl.viewangles[1]=90;
 p.v.origin[1]=-100;assert(!AW_SceneUse());p.v.origin[1]=0;
 occluded=1;assert(!AW_SceneUse());occluded=0;
 /* TELEKINESIS-EFFECT-73: the prison's load door (its box 35 to 45 units ahead of the eye) seen from 100 units back: its
  * face 135 out, past the door's own reach (56). With 20 feet of Telekinesis (110: the reach 166) a plain load door
  * (unlocked, untrapped) is no focus and E does nothing (OpenMW 0.53 mwclass/door.cpp 247-253: no travel at range). A
  * locked one is the focus: E glows it in the effect's colour for 1 second (door.cpp 125-139), asks its lock as a use at
  * range (2: a trap goes off at the door) and takes no one through, refused or not (door.cpp 184-192). Trapped alike.
  * 10 feet (the reach 111) does not reach it; 50 (331) does. At hand with the effect the use is as before (1, no
  * glow). The effect ending mid-reach: nothing again. Fails on the code before: the load doors' reach was 56 alone. */
 aw_combat_effect_magnitude=tk_magnitude;aw_scene_glow=tk_glow;
 p.v.origin[1]=-100;tk_feet=20;
 host_framecount++;assert(AW_SceneFocusKind()==AW_FOCUS_NONE);
 assert(!AW_SceneUse() && !queued[0] && tk_glows==0);
 aw_door_focus=tk_door_focus;aw_load_door_lock=tk_lock;tk_flags=1;tk_refused=1;
 host_framecount++;assert(AW_SceneFocusKind()==AW_FOCUS_DOOR);
 assert(AW_SceneUse() && tk_use==2 && tk_glows==1 && tk_glow_mgef==59 && !queued[0]);
 assert(tk_glow_lo[0]==-5 && tk_glow_hi[0]==5 && tk_glow_lo[1]==35 && tk_glow_hi[1]==45 && tk_glow_lo[2]==25 && tk_glow_hi[2]==35);
 tk_refused=0;tk_use=-1;assert(AW_SceneUse() && tk_use==2 && tk_glows==2 && !queued[0]);   /* the key: still no travel */
 tk_flags=2;tk_use=-1;host_framecount++;assert(AW_SceneFocusKind()==AW_FOCUS_DOOR);
 assert(AW_SceneUse() && tk_use==2 && tk_glows==3 && !queued[0]);
 tk_flags=1;tk_refused=1;tk_feet=10;tk_use=-1;
 assert(!AW_SceneUse() && tk_use==-1 && tk_glows==3);
 tk_feet=50;assert(AW_SceneUse() && tk_use==2 && tk_glows==4 && !queued[0]);
 p.v.origin[1]=0;tk_feet=20;tk_use=-1;assert(AW_SceneUse() && tk_use==1 && tk_glows==4 && !queued[0]);
 p.v.origin[1]=-100;tk_feet=0;tk_use=-1;
 assert(!AW_SceneUse() && tk_use==-1 && tk_glows==4 && !queued[0]);
 printf("telekinesis: load doors at range ok\n");
 aw_door_focus=NULL;aw_load_door_lock=NULL;tk_flags=tk_refused=0;p.v.origin[1]=0;host_framecount++;
 /* DOOR-USE-BLOCKED-53: the doorway's own collision 8 units before the door still lets the use through (the Daedric
  * shrines, the fort and ship doors); a wall 24 units before it does not */
 door_wall=24;assert(!AW_SceneUse());door_wall=8;
 door_duration=.4f;realtime=10;
 assert(AW_SceneUse());assert(!queued[0] && !clear_buttons && audio_open==1);door_wall=0;
 assert(AW_SceneUse());assert(audio_open==1); /* held use during opening */
 realtime=10.39;AW_SceneTick();assert(!queued[0]);
 realtime=10.41;AW_SceneTick();assert(!strcmp(queued,"map seyda\n") && clear_buttons==1);
 door_duration=0;
 assert(AW_SceneUse());assert(clear_buttons==1); /* held use cannot queue twice */
 strcpy(sv.name,"seyda");p.v.health=0;goal._float=0;torch._float=0;AW_SceneSpawn(&p);
 assert(torch._float==1); /* Equipped torch follows the raised hands through a door. */
 cls.signon=SIGNONS;AW_SceneTick();assert(audio_close==1);AW_SceneTick();assert(audio_close==1);
 assert(p.v.health==100 && goal._float==1 && events==2);assert(p.v.origin[2]>50 && p.v.origin[2]<51);
 assert(p.v.angles[1]==90 && p.v.fixangle);assert(!AW_Interior());
 finish_signon(&p);assert(cl.viewangles[0]==0 && cl.viewangles[1]==90);
 assert(!cl.nodrift); /* A door keeps the authored arrival policy. */
 assert(AW_InteriorPlace(&p,arrival));assert(p.v.origin[2]>50 && p.v.origin[2]<51);
 /* DOOR-ARRIVAL-INSIDE-ACTOR-66: an actor that joins onto the door's arrival point after the arrival's check (the
  * Seyda Neen guard 128967 stood 8 units from it) steps the player once to the clear spot beside it, away from the
  * actor; nothing moves while nobody overlaps, with aw_arrival_clear 0, or once the player has walked on (walking out
  * is then the body rule's, world.c AW_BodyOverlap). */
 {
  extern cvar_t aw_arrival_clear;
  static vec3_t pmins={-7.32f,-7.12f,-16.625f},pmaxs={7.32f,7.12f,16.625f};
  vec3_t at;int k,steps,buttons=clear_buttons;
  memset(&body,0,sizeof(body));body.v.solid=SOLID_SLIDEBOX;
  body.v.mins[0]=-7.32f;body.v.mins[1]=-7.12f;body.v.maxs[0]=7.32f;body.v.maxs[1]=7.12f;body.v.maxs[2]=33.25f;
  VectorCopy(pmins,p.v.mins);VectorCopy(pmaxs,p.v.maxs);
  for(k=0;k<3;k++){
   strcpy(sv.name,"prison");p.v.origin[0]=p.v.origin[1]=p.v.origin[2]=0;p.v.movetype=MOVETYPE_WALK;p.v.health=100;
   cl.viewangles[1]=90;queued[0]=0;assert(AW_SceneUse());if(!queued[0])AW_SceneTick();
   assert(!strcmp(queued,"map seyda\n"));
   strcpy(sv.name,"seyda");AW_SceneSpawn(&p);VectorCopy(p.v.origin,at);assert(at[2]>50 && at[2]<51);
   body.v.origin[0]=at[0]+2;body.v.origin[1]=at[1]+8;body.v.origin[2]=at[2]-16.875f+.03125f;
   steps=arrival_steps;
   AW_SceneTick();assert(VectorCompare(p.v.origin,at) && arrival_steps==steps);   /* nobody there yet: actors join later */
   if(k==1)aw_arrival_clear.value=0;
   if(k==2)p.v.origin[0]+=5;   /* the player walked on first */
   body_on=1;AW_SceneTick();
   if(k==0){
    assert(arrival_steps==steps+1 && !arrival_no_room);
    assert(p.v.origin[0]==at[0] && p.v.origin[1]==at[1]-16 && fabs(p.v.origin[2]-at[2])<.01f);
    assert(!AW_BodyOverlapping(&p));
    VectorCopy(p.v.origin,at);AW_SceneTick();assert(arrival_steps==steps+1 && VectorCompare(p.v.origin,at));   /* once */
   }else{
    assert(arrival_steps==steps && !arrival_no_room && AW_BodyOverlapping(&p));
    if(k==1)assert(VectorCompare(p.v.origin,at));
   }
   body_on=0;aw_arrival_clear.value=1;
  }
  VectorCopy(vec3_origin,p.v.mins);VectorCopy(vec3_origin,p.v.maxs);clear_buttons=buttons;
 }
 /* CHIM recovery reuses dry standing clearance; failure preserves the player
  * and re-primes the old ring. The legacy exterior path remains unchanged. */
 {
  edict_t q;vec3_t dest={32,32,77};memset(&q,0,sizeof(q));
  q.v.origin[0]=150;q.v.origin[2]=50;q.v.movetype=MOVETYPE_NOCLIP;q.v.health=37;
  recover_chim=1;aw_chim_spawn=recover_prime;
  assert(AW_RecoverPlace(&q,dest));assert(recover_primes==1 && q.v.origin[0]==32);
  assert(q.v.movetype==MOVETYPE_NOCLIP && q.v.health==37);
  q.v.origin[0]=150;all_solid=1;
  assert(!AW_RecoverPlace(&q,dest));assert(recover_primes==3 && recover_last[0]==150 && q.v.origin[0]==150);
  all_solid=0;water_feet=1;
  assert(!AW_RecoverPlace(&q,dest));assert(recover_primes==5 && q.v.origin[0]==150);
  water_feet=0;recover_chim=0;aw_chim_spawn=NULL;recover_legacy=0;
  assert(!AW_RecoverPlace(&q,dest));assert(recover_legacy==1);
 }

 p.v.origin[0]=p.v.origin[1]=p.v.origin[2]=0;queued[0]=0;
 /* SCENE-LOAD-FAIL-FALLBACK-67: a door whose room is not in the build: the OK box names it (LF2), nothing loads */
 while(AW_SceneLoadBoxTake());
 assert(AW_SceneUse());assert(AW_SceneLoadBoxTake()==1);
 assert(strstr(AW_SceneLoadBoxText(),"Map Census and Excise Office was not found.\nIt is not on this disk. Code LF2.\nYou are in "));
 assert(!queued[0] && clear_buttons==1 && p.v.health==100); /* no transition or state loss */
 /* Quick test build without interiors: a friendly line instead of the repair message (no box). */
 excluded_interiors=1;AW_ExcludedReset();
 assert(AW_SceneUse());assert(!strcmp(notice,"Area unavailable in this quick test build."));
 assert(!queued[0] && p.v.health==100 && !AW_SceneLoadBoxTake());
 excluded_interiors=0;AW_ExcludedReset();
 assert(AW_SceneUse());assert(AW_SceneLoadBoxTake()==1 && strstr(AW_SceneLoadBoxText(),"Code LF2."));
 occluded=1;assert(!AW_SceneUse());occluded=0;
 p.v.movetype=MOVETYPE_NOCLIP;assert(!AW_SceneUse());
 AW_SceneInit();assert(start_demo && demo_option && demo_option->value==1);
 assert(!strcmp(demo_option->name,"early_game_demo_start_1"));
 start_demo();assert(!strcmp(queued,"map seyda\n"));assert(opening_track==4);
 demo_option->value=0;opening_track=-1;start_demo();
 assert(!strcmp(queued,"map prison\n"));assert(opening_track==-1);
 ship_available=0;start_demo();assert(!strcmp(queued,"map seyda\n"));
 target_trace=1;target.v.classname=1;target.v.netname=8;target.v.modelindex=1;
 p.v.movetype=MOVETYPE_WALK;voice.string=8;
 /* HUD-TEXTS-OVERLAP-67: the view turned off the census door the use above opened: with the one focus a frame, that
  * door (nearer than this fixture's person, whose hit stands at any angle) would take the focus from him */
 cl.viewangles[1]=0;
 assert(names_option->value==1);names_option->value=0;assert(!AW_SceneTargetName());names_option->value=1;
 names_option->value=0;voice_aim=1;assert(!AW_SceneTargetName());
 names_option->value=1;voice_aim=0;
 /* OPENING-REGRESSION-64: no names on the ship and the pier; a person's name from the census office on */
 aw_story.stage=AW_STAGE_SHIP;assert(!AW_SceneTargetName());aw_story.stage=AW_STAGE_REVIEW;assert(!strcmp(AW_SceneTargetName(),"Fargoth"));
 voice_aim=1;assert(!AW_SceneTargetName());
 prompt=1;assert(!AW_SceneTargetName());prompt=0;voice_aim=0;
 aw_story.stage=AW_STAGE_PAPERS;assert(!strcmp(AW_SceneTargetName(),"Fargoth"));
 occluded=1;assert(!AW_SceneTargetName());occluded=0;
 target.free=1;assert(!AW_SceneTargetName());target.free=0;
 target.v.classname=16;assert(!AW_SceneTargetName());target.v.classname=1;
 key_dest=key_menu;assert(!AW_SceneTargetName());key_dest=key_game;
 names_option->value=0;assert(!AW_SceneTargetName());target_trace=0;
 narrow_room=1;arrival[2]=84;
 assert(AW_InteriorPlace(&p,arrival));assert(p.v.origin[2]>66 && p.v.origin[2]<67);
 travel_trace=1;narrow_room=0;target.v.netname=27;
 p.v.movetype=MOVETYPE_WALK;key_dest=key_game;aw_story.stage=AW_STAGE_RELEASED;
 AW_StateSet(&aw_state,AW_GLOBAL,"CharGenState",-1);
 AW_StateSet(&aw_state,AW_ITEM,"gold_001",87);
 vid.width=320;vid.height=200;r_refdef.vrect.height=152;
 globals[0]=100;sv.time=0;hint[0]=0;AW_SceneDraw();
 assert(!strcmp(hint,"(E: Talk)")); /* Service survives greeting cooldown. */
 hint[0]=0;occluded=1;AW_SceneDraw();assert(!hint[0]);occluded=0;
 /* A nearby facing actor without a direct hit must not produce a prompt.
  * The name and Talk action become available together on a clear hit. */
 travel_trace=0;target.v.netname=8;voice.string=8;role._float=0;
 target.v.origin[0]=40;target.v.origin[1]=0;p.v.origin[0]=p.v.origin[1]=p.v.origin[2]=0;
 cl.viewangles[1]=0;sv.num_edicts=2;globals[0]=0;
 hint[0]=0;AW_SceneDraw();assert(!hint[0] && !AW_SceneTargetName());
 target_trace=1;names_option->value=1;
 hint[0]=0;AW_SceneDraw();assert(!strcmp(hint,"(E: Talk)") && !strcmp(AW_SceneTargetName(),"Fargoth"));
 /* TELEKINESIS-EFFECT-73: a person past his own reach (72) is no focus with Telekinesis: the ray meets him first and
  * then nothing has it, an item behind him included: no name, no Talk (OpenMW 0.53 mwclass/actor.cpp 60-63,
  * worldimp.cpp 938-943). He stands 91 out: without the effect nobody is met; with 20 feet (the ray 182) he is met and
  * nobody has the focus, the item 120 out behind him neither (its reach with the effect 158); without him the item is
  * the focus. 60 out (within his reach) with the effect: as without it. */
 tk_actor=91;hint[0]=0;AW_SceneDraw();assert(!hint[0] && !AW_SceneTargetName());
 tk_feet=20;hint[0]=0;AW_SceneDraw();assert(!hint[0] && !AW_SceneTargetName());
 tk_item=120;host_framecount++;assert(AW_SceneFocusKind()==AW_FOCUS_NONE && tk_inv_extra==0);
 hint[0]=object_name[0]=0;AW_SceneDraw();assert(!hint[0] && !object_name[0] && !AW_SceneTargetName());
 assert(!AW_SceneUse() && !tk_item_uses);
 tk_actor=-1;host_framecount++;assert(AW_SceneFocusKind()==AW_FOCUS_THING && tk_inv_extra==110);
 hint[0]=object_name[0]=0;AW_SceneDraw();assert(!strcmp(hint,"(E: Take)") && !strcmp(object_name,"Quill Pen"));
 assert(AW_SceneUse() && tk_item_uses==1);
 tk_feet=0;host_framecount++;assert(AW_SceneFocusKind()==AW_FOCUS_NONE && tk_inv_extra==0);   /* the effect ended */
 assert(!AW_SceneUse() && tk_item_uses==1);tk_feet=20;tk_item_uses=0;
 tk_item=-1;tk_actor=60;hint[0]=0;AW_SceneDraw();assert(!strcmp(hint,"(E: Talk)") && !strcmp(AW_SceneTargetName(),"Fargoth"));
 tk_actor=0;tk_feet=0;printf("telekinesis: a person at range ok\n");
 /* OPENING-SHIP-DOCK-ACTORS-ROLE-EXCLUDED-69: a person with a part in the opening shows its name like anyone, but
  * never the talk action (its own script refuses the use key in the original) */
 role._float=1;hint[0]=0;AW_SceneDraw();assert(!hint[0] && !strcmp(AW_SceneTargetName(),"Fargoth"));role._float=0;
 globals[0]=100;hint[0]=0;AW_SceneDraw();assert(!strcmp(hint,"(E: Talk)") && !strcmp(AW_SceneTargetName(),"Fargoth"));globals[0]=0;
 occluded=1;hint[0]=0;AW_SceneDraw();assert(!hint[0]);occluded=0;
 target_trace=0;travel_trace=1;target.v.netname=27;
 occluded=1;assert(!AW_SceneUse());occluded=0;
#ifdef STRIDER_OWN_ROWS
 /* BALMORA-STRIDER-TOWN-TABLE-ONLY-75: a strider with rows of his own in the travel services' table offers those
  * through the travel window, with the record's prices and hours from where the player stands (AW_TravelCost), as
  * every other caravaner does (OpenMW apps/openmw/mwgui/travelwindow.cpp); the town table's ride is only for a strider
  * with none (the builds of this fixture without this define). Fails on the code before: the town table was asked
  * first, so Seyda Neen's strider listed the town table's Balmora, Gnisis, Suran and Vivec (only the first going
  * anywhere, for no fare) and Balmora's strider the one row back to Seyda Neen. */
 {char want[160];aw_travel_t t;int k,price[AW_TRAVEL_ROWS],hours[AW_TRAVEL_ROWS];float local[3],source[3],*at=NULL;
  static const char *const seyda_rows[]={"Balmora","Gnisis","Suran","Vivec"},*const seyda_maps[]={"balmora","vf0402","vf1450","vf0147"};
  static const char *const balmora_rows[]={"Ald-ruhn","Seyda Neen","Suran","Vivec"},*const balmora_maps[]={"vf0801","seyda","vf1450","vf0147"};
  assert(AW_SceneTravelOffers(&target));
  assert(AW_SceneUse() && key_dest==key_menu);
  drawn[0]=0;assert(AW_TravelDraw());
  assert(strstr(drawn,"Travel: Darvame Hleran") && !strstr(drawn,"Silt Strider:") && strstr(drawn,"Cancel"));
  VectorCopy(p.v.origin,local);if(AW_WorldToSource(sv.name,local,source))at=source;
  assert(AW_TravelParse(strider_rows,"Darvame Hleran",&t)==4);
  travel_run("status",NULL,NULL);
  assert(strstr(travel_said,"travel: open: Travel: Darvame Hleran, 4 destinations, gold 87, row 1 selected\n"));
  for(k=0;k<4;k++){
   AW_TravelCost(&t,k,at,&price[k],&hours[k]);assert(price[k]>0);
   sprintf(want,"%s - %dgp",seyda_rows[k],price[k]);assert(strstr(drawn,want));
   sprintf(want,"travel: row %d: \"%s\" (map %s), %d gold, %d hour%s\n",k+1,seyda_rows[k],seyda_maps[k],price[k],hours[k],
           hours[k]==1?"":"s");
   assert(strstr(travel_said,want));
  }
  assert(strstr(travel_said,"travel: row 5: Cancel\n"));
  /* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: the box takes the pointer: it is up (the HUD leaves it the screen) and the menus'
   * pointer started where the conversation's was; the row under the pointer is drawn in a colour of its own (the
   * original's over colour, stepped off the row's gold) and no other row is; the keys' row keeps its mark; beside the
   * rows nothing is lit and a click does nothing; a click on a row is Enter on that row with Menu Click on the press:
   * Cancel closes, a destination rides with its fare. Fails on the code before: no hover, the click ignored. */
  assert(AW_TravelBoxUp() && placed==1 && menu_px==world_px && menu_py==world_py);
  menu_px=160;menu_py=61+18+9;lit_drawn[0]=drawn[0]=0;assert(AW_TravelDraw());   /* row 2: style 2's rows of 18 from 61 */
  sprintf(want,"  %s - %dgp|",seyda_rows[1],price[1]);assert(!strcmp(lit_drawn,want));
  assert(lit_colour==(223+201+159)%256);   /* the over colour (this fixture's palette: the sum's low byte) */
  sprintf(want,"|> %s - %dgp|",seyda_rows[0],price[0]);assert(strstr(drawn,want));
  menu_px=39;lit_drawn[0]=0;assert(AW_TravelDraw() && !lit_drawn[0]);   /* one pixel left of the rows */
  menu_px=40;menu_py=61;lit_drawn[0]=0;assert(AW_TravelDraw());   /* the first row's corner */
  sprintf(want,"> %s - %dgp|",seyda_rows[0],price[0]);assert(!strcmp(lit_drawn,want));
  menu_px=279;menu_py=61+5*18-1;lit_drawn[0]=0;assert(AW_TravelDraw() && !strcmp(lit_drawn,"  Cancel|"));   /* Cancel's */
  menu_py=61+5*18;lit_drawn[0]=0;assert(AW_TravelDraw() && !lit_drawn[0]);   /* under the last row */
  clicks=0;aw_worldui_sound=click_sound;
  assert(AW_TravelKey(K_MOUSE1) && key_dest==key_menu && AW_TravelBoxUp() && !clicks);   /* beside them: nothing */
  travel_run("status",NULL,NULL);assert(strstr(travel_said," row 1 selected\n"));
  menu_py=61+4*18+9;assert(AW_TravelKey(K_MOUSE1) && key_dest==key_game && !AW_TravelBoxUp() && clicks==1);
  assert(AW_StateGet(&aw_state,AW_ITEM,"gold_001")==87 && !AW_TravelDraw());   /* Cancel: closed, nothing paid */
  assert(AW_SceneUse() && key_dest==key_menu && placed==2);   /* the use key again (a click ride: at the end) */
  /* the ride through the window: the menu's own Enter, the fare paid, the clock, the arrival */
  queued[0]=0;travel_run("ride","balmora",NULL);
  sprintf(want,"travel: ride: done: \"Balmora\" (map balmora), %d gold paid, %d hour%s: the arrival loads\n",price[0],
          hours[0],hours[0]==1?"":"s");
  assert(!strcmp(travel_said,want));
  assert(!strcmp(queued,"map balmora\n") && key_dest==key_game);
  assert(AW_StateGet(&aw_state,AW_ITEM,"gold_001")==87-price[0]);
  AW_StateSet(&aw_state,AW_ITEM,"gold_001",87);
  /* Balmora's strider: his four destinations, Ald-ruhn to the north among them, not the town table's one row back */
  strcpy(sv.name,"balmora");AW_SceneSpawn(&p);
  target.v.netname=27+strlen(pr_strings+27)+1;
  occluded=1;assert(!AW_SceneUse());occluded=0;   /* another actor aimed at: his rows are looked up afresh */
  assert(AW_SceneTravelOffers(&target));
  assert(AW_SceneUse() && key_dest==key_menu);
  drawn[0]=0;assert(AW_TravelDraw());
  assert(strstr(drawn,"Travel: Selvil Sareloth") && !strstr(drawn,"Silt Strider:"));
  VectorCopy(p.v.origin,local);at=AW_WorldToSource(sv.name,local,source)?source:NULL;
  assert(AW_TravelParse(strider_rows,"Selvil Sareloth",&t)==4);
  travel_run("status",NULL,NULL);
  assert(strstr(travel_said,"travel: open: Travel: Selvil Sareloth, 4 destinations, gold 87, row 1 selected\n"));
  for(k=0;k<4;k++){
   AW_TravelCost(&t,k,at,&price[k],&hours[k]);assert(price[k]>0);
   sprintf(want,"%s - %dgp",balmora_rows[k],price[k]);assert(strstr(drawn,want));
   sprintf(want,"travel: row %d: \"%s\" (map %s), %d gold, %d hour%s\n",k+1,balmora_rows[k],balmora_maps[k],price[k],
           hours[k],hours[k]==1?"":"s");
   assert(strstr(travel_said,want));
  }
  queued[0]=0;travel_run("ride","seyda","neen");
  sprintf(want,"travel: ride: done: \"Seyda Neen\" (map seyda), %d gold paid, %d hour%s: the arrival loads\n",price[1],
          hours[1],hours[1]==1?"":"s");
  assert(!strcmp(travel_said,want));
  assert(!strcmp(queued,"map seyda\n") && AW_StateGet(&aw_state,AW_ITEM,"gold_001")==87-price[1]);
  /* too little gold: refused in the window, nothing paid or loaded */
  strcpy(sv.name,"balmora");AW_SceneSpawn(&p);AW_StateSet(&aw_state,AW_ITEM,"gold_001",0);
  occluded=1;assert(!AW_SceneUse());occluded=0;
  assert(AW_SceneUse() && key_dest==key_menu);
  queued[0]=0;travel_run("ride","ald","ruhn");
  assert(!strcmp(travel_said,"travel: ride: FAILED: \"Ald-ruhn\": You do not have enough gold.\n") && !queued[0]);
  travel_run("close",NULL,NULL);assert(key_dest==key_game);
  /* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: a click on a destination rides it as Enter does: Balmora's strider again, the
   * pointer on row 2 (Seyda Neen): its fare paid, the arrival loads, Menu Click on the press */
  AW_StateSet(&aw_state,AW_ITEM,"gold_001",87);
  assert(AW_SceneUse() && key_dest==key_menu && AW_TravelBoxUp());
  queued[0]=0;menu_px=200;menu_py=61+18+1;assert(AW_TravelKey(K_MOUSE1) && clicks==2);
  assert(!strcmp(queued,"map seyda\n") && key_dest==key_game && !AW_TravelBoxUp());
  assert(AW_StateGet(&aw_state,AW_ITEM,"gold_001")==87-price[1]);
  aw_worldui_sound=NULL;
  printf("strider: own travel rows ok\n");
 }
 return 0;
#endif
 assert(AW_SceneUse() && key_dest==key_menu);
 drawn[0]=0;assert(AW_TravelDraw());assert(strstr(drawn,"Balmora") && strstr(drawn,"Gnisis") && strstr(drawn,"Suran") && strstr(drawn,"Vivec") && strstr(drawn,"Cancel"));
 /* DBG-TRAVEL-SERVICE-75: dbg travel status lists the strider's rows as the menu draws them; a ride to no row of it is
  * refused with the menu left open; close presses Escape, and the menu opens again by the use key */
 assert(travel_cmd);travel_run("status",NULL,NULL);
 assert(strstr(travel_said,"travel: open: Silt Strider: ") && strstr(travel_said,", 4 destinations, gold ") &&
        strstr(travel_said," row 1 selected\n") && strstr(travel_said,"\"Balmora\" (silt strider)\n") &&
        strstr(travel_said,"\"Vivec\" (silt strider)\n") && strstr(travel_said,"travel: row 5: Cancel\n"));
 travel_run("ride","nowhere",NULL);assert(!strncmp(travel_said,"travel: ride: FAILED: ",22) && key_dest==key_menu);
 travel_run("close",NULL,NULL);assert(!strcmp(travel_said,"travel: close: done\n") && key_dest==key_game);
 travel_run("status",NULL,NULL);assert(!strcmp(travel_said,"travel: closed\n"));
 travel_run("ride","balmora",NULL);assert(!strcmp(travel_said,"travel: ride: FAILED: the travel menu is not open\n"));
 assert(AW_SceneUse() && key_dest==key_menu);
#ifdef BALMORA_AVAILABLE
 /* SCENE-LOAD-FAIL-FALLBACK-67: the check before leaving refuses the ride (its world too big for this start's
  * memory): nothing loads, the menu closes, the OK box names it (LF5); then the ride without the refusal */
 {extern int (*aw_load_precheck)(const char *,aw_loaderr_t *);
  while(AW_SceneLoadBoxTake());
  aw_load_precheck=precheck_hook;queued[0]=0;
  assert(AW_TravelKey(K_ENTER) && !queued[0] && key_dest==key_game && AW_StateGet(&aw_state,AW_ITEM,"gold_001")==87);
  assert(AW_SceneLoadBoxTake()==1);
  assert(!strncmp(AW_SceneLoadBoxText(),"Not enough memory to load ",26));
  assert(strstr(AW_SceneLoadBoxText()," (needs 20000 KiB, 9000 KiB available). Code LF5.\nYou are in "));
  aw_load_precheck=NULL;assert(AW_SceneUse() && key_dest==key_menu);}
 /* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: the town table's rows under the pointer too (the keys' row keeps its mark) */
 menu_px=160;menu_py=61+3*18+9;lit_drawn[0]=0;assert(AW_TravelDraw() && !strcmp(lit_drawn,"  Vivec|"));
 drawn[0]=0;assert(AW_TravelDraw() && strstr(drawn,"> Balmora|"));
 assert(AW_TravelKey(K_ENTER));assert(!strcmp(queued,"map balmora\n"));
 assert(key_dest==key_game && AW_StateGet(&aw_state,AW_ITEM,"gold_001")==87);
 strcpy(notice,"Old room greeting");
 strcpy(sv.name,"balmora");AW_SceneSpawn(&p);assert(!AW_Interior());assert(!notice[0]);
 target.v.netname=27+strlen(pr_strings+27)+1;
 assert(AW_SceneUse());drawn[0]=0;assert(AW_TravelDraw());assert(strstr(drawn,"Seyda Neen"));
 /* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: Balmora's strider has two rows (the one back, Cancel): under the second nothing
  * is lit; a click on Cancel closes the menu, the use key opens it again */
 menu_px=160;menu_py=61+18+9;lit_drawn[0]=0;assert(AW_TravelDraw() && !strcmp(lit_drawn,"  Cancel|"));
 menu_py=61+2*18+9;lit_drawn[0]=0;assert(AW_TravelDraw() && !lit_drawn[0]);
 menu_py=61+18+9;assert(AW_TravelKey(K_MOUSE1) && key_dest==key_game && !AW_TravelBoxUp());
 assert(AW_SceneUse() && key_dest==key_menu);
 /* DBG-TRAVEL-SERVICE-75: the ride by dbg travel, the menu's own Enter: Balmora's strider has the one row back */
 queued[0]=0;travel_run("ride","seyda","neen");
 assert(!strcmp(travel_said,"travel: ride: done: \"Seyda Neen\" (silt strider): the arrival loads\n"));
 assert(!strcmp(queued,"map seyda\n"));
 assert(AW_StateGet(&aw_state,AW_ITEM,"gold_001")==87);
#else
 {int i;for(i=0;i<4;i++){
   queued[0]=0;assert(AW_TravelKey(K_ENTER));drawn[0]=0;assert(AW_TravelDraw());
   assert(strstr(drawn,"Destination not found."));assert(!queued[0]);
   assert(AW_StateGet(&aw_state,AW_ITEM,"gold_001")==87);AW_TravelKey(K_DOWNARROW);
 }}
 assert(AW_TravelKey(K_ENTER) && key_dest==key_game);
 assert(!AW_TravelDraw());assert(AW_SceneUse());AW_TravelKey(K_ESCAPE);assert(key_dest==key_game);
 /* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73, the town table's ride: the same rows under the pointer; a click on a row is Enter
  * on it (row 2 goes nowhere in this fixture: the menu says so and stays, row 2 now its row), a click on Cancel closes */
 assert(AW_SceneUse() && key_dest==key_menu && AW_TravelBoxUp());
 menu_px=160;menu_py=61+3*18+9;lit_drawn[0]=0;assert(AW_TravelDraw() && !strcmp(lit_drawn,"  Vivec|"));
 menu_px=300;lit_drawn[0]=0;assert(AW_TravelDraw() && !lit_drawn[0]);
 menu_px=160;menu_py=61+18+9;assert(AW_TravelKey(K_MOUSE1) && key_dest==key_menu);
 drawn[0]=0;assert(AW_TravelDraw() && strstr(drawn,"> Gnisis|") && strstr(drawn,"Destination not found."));
 menu_py=61+4*18+9;assert(AW_TravelKey(K_MOUSE1) && key_dest==key_game && !AW_TravelBoxUp());
#endif
 /* Teleport aliases share the checked scene path; no New Game/state reset. */
 travel_trace=target_trace=occluded=0;
 assert(teleport && scene);strcpy(sv.name,"seyda");AW_SceneSpawn(&p);ship_available=1;
 command_args[0]="aw_teleport";command_argc=1;queued[0]=0;teleport();
 assert(!strcmp(queued,"aw_scene_menu\n"));
 sv.active=false;queued[0]=0;teleport();assert(!queued[0]);sv.active=true;
 command_argc=2;command_args[1]="SeYdAnEeN";p.v.health=73;goal._float=1;teleport();
 assert(!strcmp(queued,"map seyda\n"));p.v.health=0;AW_SceneSpawn(&p);assert(p.v.health==73);
 assert(AW_StateGet(&aw_state,AW_ITEM,"gold_001")==87);
 command_args[1]="prisonship";teleport();assert(!strcmp(queued,"map prison\n"));
 strcpy(sv.name,"prison");AW_SceneSpawn(&p);
 queued[0]=0;ship_available=0;teleport();assert(!queued[0]);ship_available=1;
 command_args[1]="balmora;quit";teleport();assert(!queued[0]);
 command_args[1]="missing";teleport();assert(!queued[0]);
 command_argc=3;command_args[1]="seydaneen";command_args[2]="extra";teleport();assert(!queued[0]);
 assert(!strcmp(list_asked,"seydaneen extra"));
 /* a room's name with a comma, typed in words as the list shows it (DBG-TP-ROOM-NAME-COMMA-67): the words joined as
  * the name and asked of the list, which takes it; nothing else is queued */
 command_argc=5;command_args[1]="Bamz-Amschend,";command_args[2]="Hall";command_args[3]="of";command_args[4]="Wails";
 list_asked[0]=0;teleport();assert(!queued[0] && !strcmp(list_asked,"Bamz-Amschend, Hall of Wails"));
 /* one word no map, town or named place takes (dbg tp thirsk): asked of the list (DBG-TP-ALL-NAMED-PLACES-68) */
 command_argc=2;command_args[1]="thirsk";list_asked[0]=0;teleport();assert(!queued[0] && !strcmp(list_asked,"thirsk"));
 command_argc=2;command_args[1]="census";strcpy(sv.name,"balmora");
 door_arrival_lines=0;
 scene();assert(!strcmp(queued,"map census\n")); /* Destination catalogue, not Balmora's empty links. */
 assert(door_arrival_lines==1);   /* a room through a door list says its arrival, as a room start does */
 /* GODMODE-LAVA-DEATH-62 round three: god mode is put back on the fresh player edict of a map change */
 p.v.flags=0;aw_godmode_kept=1;
 strcpy(sv.name,"census");AW_SceneSpawn(&p);assert(p.v.origin[0]==12 && p.v.origin[1]==34);
 assert((int)p.v.flags&FL_GODMODE);aw_godmode_kept=0;p.v.flags=0;
 command_args[1]="bmcaius";scene();assert(!strcmp(queued,"map bmcaius\n"));assert(door_arrival_lines==2);
 strcpy(sv.name,"bmcaius");AW_SceneSpawn(&p);assert(p.v.origin[0]==22 && p.v.origin[1]==44);
#ifdef BALMORA_AVAILABLE
 command_args[1]="BaLmOrA";teleport();assert(!strcmp(queued,"map balmora\n"));
 strcpy(sv.name,"balmora");AW_SceneSpawn(&p);
#endif
 /* Coordinate arguments use the same checked transition and preserve state. */
 command_argc=3;command_args[0]="aw_teleport";command_args[1]="-11264";command_args[2]="-71680";
 /* The optional Hors fixture has no populated current-health preset. Check
  * the real dead-player rejection, then establish an alive gameplay request. */
 p.v.health=0;queued[0]=0;teleport();assert(!queued[0]);p.v.health=73;
 queued[0]=0;teleport();assert(!strcmp(queued,"map seyda\n"));
 calls_mark=map_place_calls;strcpy(sv.name,"seyda");AW_SceneSpawn(&p);assert(map_place_calls==calls_mark+1 && last_map_arrival[0]==0 && last_map_arrival[1]==0);
 assert(p.v.health==73 && AW_StateGet(&aw_state,AW_ITEM,"gold_001")==87);
 {const char *badcoords[]={"nan","inf","1junk","0x10","1e9999","1e-9999","2000001","--1","1 2",""};unsigned i;
 for(i=0;i<sizeof(badcoords)/sizeof(badcoords[0]);i++) {
  command_args[1]=(char *)badcoords[i];queued[0]=0;teleport();
  assert(!queued[0] && p.v.health==73);
 }
 command_args[1]="-11264";command_args[2]="-71680";world_map_unavailable=1;
 queued[0]=0;teleport();assert(!queued[0] && p.v.health==73);
 world_map_unavailable=0;command_argc=4;command_args[3]="extra";
 queued[0]=0;teleport();assert(!queued[0] && p.v.health==73);
 }
 assert(requested_loading_delays==0); /* Explicit travel stays immediate. */
 assert(!scene_voice_begins && !scene_voice_ends && !scene_voice_cancels);
 /* An automatic sub-cell transition preserves held input and player goals.
  * Ordinary doors/teleports above must still clear input deliberately. */
 strcpy(sv.name,"seyda");p.v.movetype=MOVETYPE_NOCLIP;p.v.health=73;
 goal._float=1;torch._float=1;key_dest=key_game;cls.signon=SIGNONS;
 hand_state._float=2;hand_started._float=.25f;attack_latched._float=1;sv.time=121; /* Raised for over60s. */
 p.v.weaponmodel=ED_NewString("progs/v_nord.mdl")-pr_strings;p.v.weaponframe=3;
 aw_character.current[1]=33;aw_character.current[2]=44;aw_character.level=7;
 aw_story.stage=AW_STAGE_RELEASED;p.v.origin[0]=0;p.v.origin[1]=300;
 assert(AW_RegionSelect("seyda",p.v.origin,0));AW_RegionWorldModel("seyda",0);
 p.v.origin[0]=1200;p.v.velocity[0]=42;p.v.v_angle[0]=12;p.v.v_angle[1]=34;
 cl.viewangles[0]=12.625f;cl.viewangles[1]=359.875f;cl.viewangles[2]=0;
 cl.time=120;cl.laststop=119.5;cl.nodrift=true;cl.pitchvel=0;cl.driftmove=.075f;
 queued[0]=0;
 {int before=clear_buttons;AW_SceneTick();
  assert(!strcmp(queued,"map seyda\n") && clear_buttons==before);
  assert(requested_loading_delays==1);
  CL_ClearState();assert(cl.viewangles[0]==0 && !cl.nodrift);
  p.v.health=100;goal._float=0;torch._float=0;p.v.movetype=MOVETYPE_WALK;
  hand_state._float=hand_started._float=attack_latched._float=0;
  p.v.weaponmodel=p.v.weaponframe=0;sv.time=2;
  VectorCopy(vec3_origin,p.v.v_angle);
  AW_SceneSpawn(&p);
  assert(p.v.health==73 && goal._float==1 && torch._float==1);
  assert(hand_state._float==2 && attack_latched._float==1 && hand_started._float== -118.75f);
  assert(p.v.weaponframe==3 && !strcmp(pr_strings+p.v.weaponmodel,"progs/v_nord.mdl"));
  assert(aw_character.current[1]==33 && aw_character.current[2]==44 && aw_character.level==7);
  assert(AW_StateGet(&aw_state,AW_ITEM,"gold_001")==87);
  assert(p.v.movetype==MOVETYPE_NOCLIP && p.v.velocity[0]==42);
  assert(p.v.origin[0]==1200 && p.v.angles[0]==12.625f && p.v.angles[1]==359.875f);
  assert(p.v.v_angle[0]==12.625f && p.v.v_angle[1]==359.875f);
  cl.time=2;finish_signon(&p);assert(AW_TorchAnimationTime()==120);
  assert(cl.viewangles[0]==12.625f && cl.viewangles[1]==359.875f);
  assert(cl.nodrift && cl.pitchvel==0 && cl.driftmove==.075f && cl.laststop==1.5);
  /* With no new mouse event, the loaded view must not begin recentering. */
  v_centermove.value=.15f;v_centerspeed.value=500;cl.onground=true;
  V_DriftPitch();V_DriftPitch();assert(cl.viewangles[0]==12.625f && cl.pitchvel==0);
  /* A later mouse delta is not overwritten by a repeated ready notification. */
  cl.viewangles[0]+=1;cl.viewangles[1]-=2;AW_SceneSignon();
  assert(cl.viewangles[0]==13.625f && cl.viewangles[1]==357.875f);
 }
 /* Repeated reverse crossings preserve arbitrary fractional/wrapped headings,
  * both walking/noclip and an explicitly active pitch-centering policy. */
 {static float views[6][2]={{-69.875f,.125f},{79.875f,181.375f},
    {-23.0625f,-.375f},{.375f,720.875f},{42.125f,265.625f},{-.625f,91.0625f}};
  int i,before=clear_buttons;
  for(i=0;i<6;i++){
   p.v.origin[0]=i%2?1200:0;p.v.origin[1]=300;
   p.v.movetype=i%2?MOVETYPE_NOCLIP:MOVETYPE_WALK;
   p.v.v_angle[0]=p.v.v_angle[1]=0;
   cl.viewangles[0]=views[i][0];cl.viewangles[1]=views[i][1];
   cl.time=90;cl.laststop=90;cl.nodrift=i!=5;cl.pitchvel=i==5?25:0;cl.driftmove=.05f;
   queued[0]=0;AW_SceneTick();assert(!strcmp(queued,"map seyda\n"));
   CL_ClearState();VectorCopy(vec3_origin,p.v.v_angle);AW_SceneSpawn(&p);
   cl.time=4;finish_signon(&p);
   assert(cl.viewangles[0]==views[i][0] && cl.viewangles[1]==views[i][1]);
   assert(p.v.v_angle[0]==views[i][0] && p.v.v_angle[1]==views[i][1]);
   assert(p.v.movetype==(i%2?MOVETYPE_NOCLIP:MOVETYPE_WALK));
   assert(cl.nodrift==(i!=5) && cl.pitchvel==(i==5?25:0));
   assert(cl.driftmove==.05f && cl.laststop==4 && clear_buttons==before);
  }
 }
 /* Legacy centering already in progress remains active after loading when opted in. */
 extern cvar_t aw_auto_center;
 aw_auto_center.value=1;cl.onground=true;cl.idealpitch=0;noclip_anglehack=false;
 V_DriftPitch();assert(cl.viewangles[0]==-.125f && cl.pitchvel==35);
 aw_auto_center.value=0;
 /* The exterior-world route rebases coordinates; view preservation is the same
  * in both directions as for a same-name town subdivision. */
 p.v.origin[0]=2200;p.v.origin[1]=300;
 cl.viewangles[0]=-31.125f;cl.viewangles[1]=287.625f;cl.nodrift=true;
 queued[0]=0;AW_SceneTick();assert(!strcmp(queued,"map vf0000\n"));
 CL_ClearState();strcpy(sv.name,"vf0000");AW_SceneSpawn(&p);finish_signon(&p);
 assert(p.v.origin[0]==-104 && p.v.origin[1]==300);
 assert(cl.viewangles[0]==-31.125f && cl.viewangles[1]==287.625f);
 p.v.origin[0]=-1500;queued[0]=0;AW_SceneTick();assert(!strcmp(queued,"map seyda\n"));
 CL_ClearState();strcpy(sv.name,"seyda");AW_SceneSpawn(&p);finish_signon(&p);
 assert(p.v.origin[0]==804 && p.v.origin[1]==300);
 assert(cl.viewangles[0]==-31.125f && cl.viewangles[1]==287.625f);
 /* CHIM-FRAME-16MB-REFUSAL-48: the crossing into a CHIM frame the builder marked for 32 MB of Fast RAM, on less
  * (16 MB found, or Extra RAM off): the player goes back to the last spot inside the scene he stands in (the tick
  * keeps it), nothing loads, the refused-room screen says "this area" the first time, then the message box every
  * 3 seconds. With 32 MB, or a frame without the mark, the crossing goes on. */
 {
  extern int AW_SceneFrameRefuse(edict_t *p,const char *target);
  extern int aw_chim_world;
  p.v.origin[0]=0;p.v.origin[1]=300;queued[0]=0;AW_SceneTick();assert(!queued[0]);   /* inside seyda: the spot */
  room_maps=1;aw_chim_world=1;realtime=200;
  assert(AW_SceneFrameFastMb("bigframe")==32 && AW_SceneFrameFastMb("smallframe")==0);
  assert(AW_SceneRoomFastMb("bigframe")==0 && AW_SceneFrameFastMb("bigroom")==0);   /* two marks, never mixed */
  aw_fast_ram_found_mb=0;autoram=1;p.v.origin[0]=2200;
  assert(!AW_SceneFrameRefuse(&p,"bigframe") && p.v.origin[0]==2200);                 /* 32 MB: crosses */
  aw_fast_ram_found_mb=16;
  assert(!AW_SceneFrameRefuse(&p,"smallframe") && p.v.origin[0]==2200 && key_dest==key_game);
  p.v.velocity[0]=200;p.v.velocity[1]=50;p.v.velocity[2]=-10;clear_buttons=0;
  assert(AW_SceneFrameRefuse(&p,"bigframe") && p.v.origin[0]==0 && p.v.origin[1]==300 && p.v.oldorigin[0]==0);
  assert(p.v.velocity[0]==0 && p.v.velocity[1]==0 && p.v.velocity[2]==-10);
  assert(key_dest==key_menu && AW_SceneRoomRefused() && clear_buttons==1 && !queued[0]);
  assert(AW_TravelDraw() && !strcmp(refused_first,"Sorry, but this area cannot be run with 16MB of Fast RAM."));
  assert(!strcmp(refused_second,"Press ENTER to return."));
  assert(AW_TravelKey(K_ENTER) && key_dest==key_game && !AW_SceneRoomRefused());
  /* again into the same frame: held, no screen; the message box once per 3 seconds */
  notice[0]=0;p.v.origin[0]=2200;realtime=201;
  assert(AW_SceneFrameRefuse(&p,"bigframe") && p.v.origin[0]==0 && key_dest==key_game && !notice[0]);
  p.v.origin[0]=2200;realtime=203.5;
  assert(AW_SceneFrameRefuse(&p,"bigframe") && p.v.origin[0]==0 && key_dest==key_game);
  assert(!strcmp(notice,"Sorry, but this area cannot be run with 16MB of Fast RAM."));
  /* Extra RAM off on a big machine: the 16 MB baseline */
  aw_fast_ram_found_mb=0;autoram=0;p.v.origin[0]=2200;
  assert(AW_SceneFrameRefuse(&p,"bigframe") && p.v.origin[0]==0);
  /* a new scene forgets the spot and the screen: refused again with the screen, no spot to return to */
  autoram=1;aw_chim_world=0;CL_ClearState();AW_SceneSpawn(&p);finish_signon(&p);aw_chim_world=1;
  aw_fast_ram_found_mb=16;p.v.origin[0]=2200;
  assert(AW_SceneFrameRefuse(&p,"bigframe") && p.v.origin[0]==2200 && key_dest==key_menu);
  assert(AW_TravelKey(K_ENTER) && key_dest==key_game);
  aw_fast_ram_found_mb=0;room_maps=0;aw_chim_world=0;p.v.origin[0]=804;p.v.origin[1]=300;
 }
 /* An explicit named teleport following a crossing keeps its destination yaw
  * and level pitch. It must not inherit the saved streaming camera. */
 command_argc=2;command_args[0]="aw_teleport";command_args[1]="census";teleport();
 assert(!strcmp(queued,"map census\n"));CL_ClearState();
 strcpy(sv.name,"census");AW_SceneSpawn(&p);finish_signon(&p);
 assert(cl.viewangles[0]==0 && cl.viewangles[1]==90 && !cl.nodrift);
 /* A failed/mismatched arrival discards the implicit camera snapshot. */
 strcpy(sv.name,"seyda");p.v.origin[0]=0;p.v.origin[1]=300;
 assert(AW_RegionSelect("seyda",p.v.origin,0));AW_RegionWorldModel("seyda",0);
 p.v.origin[0]=1200;cl.viewangles[0]=22.5f;cl.viewangles[1]=121.75f;
 queued[0]=0;AW_SceneTick();assert(!strcmp(queued,"map seyda\n"));
 CL_ClearState();strcpy(sv.name,"prison");AW_SceneSpawn(&p);
 cl.viewangles[0]=-10;cl.viewangles[1]=75;AW_SceneSignon();
 assert(cl.viewangles[0]==-10 && cl.viewangles[1]==75);
 assert(signon_finished>=11);
 assert(scene_voice_begins==10 && scene_voice_ends==9 && scene_voice_cancels==1);
 assert(!scene_voice_armed);
 /* A deliberate scene restart invalidates queued hand/equipment restoration. */
 strcpy(sv.name,"seyda");p.v.origin[0]=0;p.v.origin[1]=300;
 assert(AW_RegionSelect("seyda",p.v.origin,0));AW_RegionWorldModel("seyda",0);
 p.v.origin[0]=1200;cls.signon=SIGNONS;goal._float=1;torch._float=1;
 hand_state._float=2;hand_started._float=(float)sv.time;AW_SceneTick();
 AW_SceneCancelTransition();
 goal._float=torch._float=hand_state._float=attack_latched._float=0;
 p.v.weaponmodel=p.v.weaponframe=0;AW_SceneSpawn(&p);finish_signon(&p);
 assert(!goal._float && !torch._float && !hand_state._float && !p.v.weaponmodel);
 assert(AW_TorchAnimationTime()==cl.time && torch_restores>0);
 /* Internal original-cell section switches use the proven automatic handoff,
  * with exact view/equipment/voice preservation and no extra door interaction. */
 {
  int before=clear_buttons,begins=scene_voice_begins,ends=scene_voice_ends,j;
  narrow_room=0;AW_SceneCancelTransition();aw_story.stage=AW_STAGE_RELEASED;
  strcpy(sv.name,"mi5b8154939f7aa");p.v.movetype=MOVETYPE_WALK;
  p.v.origin[0]=-112;p.v.origin[1]=1088;p.v.origin[2]=-192;p.v.health=77;
  cls.signon=SIGNONS;queued[0]=0;AW_SceneTick();assert(!queued[0]);
  for(j=0;j<4;j++){
   p.v.origin[0]=j%2?-145:-111;p.v.velocity[0]=j%2?-34:34;
   cl.viewangles[0]=17.125f;cl.viewangles[1]=278.625f;cl.nodrift=true;
   goal._float=torch._float=1;hand_state._float=2;
   queued[0]=0;AW_SceneTick();assert(!strcmp(queued,j%2?"map mi5b8154939f7aa\n":"map mi5b8154939f7ab\n"));
   CL_ClearState();strcpy(sv.name,j%2?"mi5b8154939f7aa":"mi5b8154939f7ab");
   goal._float=torch._float=hand_state._float=0;AW_SceneSpawn(&p);finish_signon(&p);
   assert(p.v.origin[0]==(j%2?-145:-111) && p.v.origin[1]==1088 && p.v.origin[2]==-192);
   assert(p.v.velocity[0]==(j%2?-34:34) && p.v.health==77);
   assert(goal._float==1 && torch._float==1 && hand_state._float==2);
   assert(cl.viewangles[0]==17.125f && cl.viewangles[1]==278.625f && cl.nodrift);
   queued[0]=0;AW_SceneTick();assert(!queued[0]);
  }
  assert(clear_buttons==before && scene_voice_begins==begins+4 && scene_voice_ends==ends+4);
 }
 /* Authored exterior and original exit banks are explicit interactions, not
  * transparent internal connectors: held input clears and voice isn't carried. */
 {
  int before=clear_buttons,begins=scene_voice_begins;
  section_doors=1;door_duration=0;occluded=target_trace=travel_trace=0;
  AW_SceneCancelTransition();strcpy(sv.name,"vf0000");memset(p.v.origin,0,sizeof(p.v.origin));
  p.v.view_ofs[2]=30;p.v.movetype=MOVETYPE_WALK;cl.viewangles[0]=0;cl.viewangles[1]=90;
  cls.state=ca_connected;cls.signon=SIGNONS;queued[0]=0;
  assert(AW_SceneUse() && !strcmp(queued,"map mi5b8154939f7aa\n"));
  CL_ClearState();strcpy(sv.name,"mi5b8154939f7aa");AW_SceneSpawn(&p);finish_signon(&p);
  assert(p.v.origin[0]==-380 && p.v.origin[1]==758 && cl.viewangles[1]==90);
  memset(p.v.origin,0,sizeof(p.v.origin));cl.viewangles[0]=0;cl.viewangles[1]=90;
  cls.state=ca_connected;queued[0]=0;
  assert(AW_SceneUse() && !strcmp(queued,"map vf0000\n"));
  CL_ClearState();strcpy(sv.name,"vf0000");AW_SceneSpawn(&p);finish_signon(&p);
  assert(p.v.origin[0]==12 && p.v.origin[1]==34);
  assert(clear_buttons==before+2 && scene_voice_begins==begins);section_doors=0;
 }
 /* DOOR-BANK-STREAMED-FRAME-51: after a streamed crossing (type 1) the running map stays seyda while the player
  * stands in vf0000. The doors are the logical frame's (vf0000's table, not seyda's), picked in vf0000's coordinates
  * (the eye shifted by the crossing's offset), the wall trace runs from the eye to the hit shifted back into the
  * running map, and a timed door opens because its ready check asks the same frame. Before the fix the running
  * map's table was read with unshifted coordinates: 830 of 1,102 exterior entrances were dead after walking in. */
 {
  extern int (*aw_chim_cross)(const float *origin,int *cx,int *cy);
  float arrival[3],offset[3];char target_map[32];int k;
  section_doors=1;door_duration=0;occluded=target_trace=travel_trace=0;
  AW_SceneCancelTransition();CL_ClearState();strcpy(sv.name,"seyda");AW_SceneSpawn(&p);finish_signon(&p);
  memset(p.v.origin,0,sizeof(p.v.origin));p.v.origin[1]=300;p.v.movetype=MOVETYPE_WALK;p.v.health=100;
  assert(AW_RegionSelect("seyda",p.v.origin,0));AW_RegionWorldModel("seyda",0);
  p.v.origin[0]=2200;
  assert(AW_WorldDestination("seyda",p.v.origin,target_map,arrival) && !strcmp(target_map,"vf0000"));
  aw_chim_cross=stream_cross_hook;cls.state=ca_connected;cls.signon=SIGNONS;key_dest=key_game;
  /* a use with no door in reach, before the crossing: seyda's table is the one read last */
  queued[0]=0;assert(!AW_SceneUse() && !queued[0]);
  queued[0]=0;AW_SceneTick();
  assert(stream_crossings==1 && !queued[0] && !strcmp(sv.name,"seyda") && !strcmp(AW_SceneName(),"vf0000"));
  /* A script's Activate on a load door (aw_mwhost.c object_activate) with no pick since the crossing: vf0000's
   * table, read for it, and only vf0000's rows. Before the fix it looped over the table read last (seyda's): its
   * Registration entrance (113893) opened from vf0000 and vf0000's own mine entrance (222000) was no door. */
  door_duration=.4f;realtime=300;audio_open=0;
  assert(!AW_SceneActivate(113893) && audio_open==0 && !queued[0]);
  assert(AW_SceneActivate(222000) && audio_open==1 && !queued[0]);
  AW_SceneCancelTransition();audio_open=0;   /* the timed door's ready check is the pick's below */
  for(k=0;k<3;k++)offset[k]=p.v.origin[k]-arrival[k];
  assert(offset[0]!=0);   /* the frames' coordinates differ: an unshifted pick misses */
  /* At vf0000's (0,0,0), facing its mine entrance (y 35..45, z 25..35) from 35 units away. */
  VectorCopy(offset,p.v.origin);p.v.view_ofs[2]=30;cl.viewangles[0]=0;cl.viewangles[1]=90;
  door_traces=0;door_duration=.4f;realtime=400;audio_open=0;
  assert(AW_SceneUse() && !queued[0] && audio_open==1);
  assert(door_traces>0);
  for(k=0;k<3;k++)assert(fabs(door_trace_from[k]-(p.v.origin[k]+p.v.view_ofs[k]))<.01);   /* the running map's eye */
  assert(fabs(door_trace_to[1]-(offset[1]+35))<.01 && fabs(door_trace_to[0]-offset[0])<.01);   /* hit, shifted back */
  assert(door_trace_to[2]>=offset[2]+25 && door_trace_to[2]<=offset[2]+35);
  realtime=401;AW_SceneTick();assert(!strcmp(queued,"map mi5b8154939f7aa\n"));   /* the same frame's ready check */
  /* The same eye in seyda's own coordinates (no crossing) picks no vf0000 door. */
  AW_SceneCancelTransition();CL_ClearState();strcpy(sv.name,"seyda");AW_SceneSpawn(&p);finish_signon(&p);
  VectorCopy(offset,p.v.origin);cls.state=ca_connected;queued[0]=0;door_duration=0;
  assert(!AW_SceneUse() || !strstr(queued,"mi5b8154939f7aa"));
  aw_chim_cross=NULL;section_doors=0;door_duration=0;
  AW_SceneCancelTransition();CL_ClearState();strcpy(sv.name,"vf0000");AW_SceneSpawn(&p);finish_signon(&p);
 }
 /* Original plant FNAM and the Talk-style action row share actual pickup
  * eligibility, and vanish after the transaction. */
 harvest_fixture=1;target_trace=travel_trace=0;occluded=0;narrow_room=0;
 memset(&target,0,sizeof(target));memset(&harvest_model,0,sizeof(harvest_model));
 strcpy(harvest_world.name,"maps/vf0000.bsp");sv.worldmodel=&harvest_world;
 sv.models[1]=&harvest_model;harvest_model.type=mod_brush;
 for(i=0;i<3;i++){harvest_model.mins[i]=-2;harvest_model.maxs[i]=2;}
 target.v.classname=sizeof(ORIGINAL_STRINGS);target.v.model=sizeof(ORIGINAL_STRINGS)+10;
 target.v.modelindex=1;target.v.origin[0]=40;target.v.origin[2]=30;
 memset(p.v.origin,0,sizeof(p.v.origin));p.v.view_ofs[2]=30;p.v.movetype=MOVETYPE_WALK;
 memset(cl.viewangles,0,sizeof(cl.viewangles));cls.state=ca_connected;sv.num_edicts=2;
 key_dest=key_game;names_option->value=1;aw_story.stage=AW_STAGE_RELEASED;
 AW_StateReset();AW_HarvestBegin();AW_HarvestSpawn();
 hint[0]=object_name[0]=0;AW_SceneDraw();
 assert(!strcmp(hint,"(E: Pick)") && !strcmp(object_name,"Luminous Russula"));
 assert(!strcmp(AW_SceneTargetName(),"Luminous Russula"));
 /* PROMPT-KEYS-BOUND-75: the use key moved to F: the pick's line names it (before, a fixed "E: Pick") */
 use_key="F";hint[0]=0;AW_SceneDraw();assert(!strcmp(hint,"(F: Pick)"));use_key="E";
 /* a plant under the Morrowind style: the box only, nothing below the view (INFO-BOX-TEXT-CUT-62) */
 labels_option->value=0;box_calls=0;hint[0]=object_name[0]=0;AW_SceneDraw();
 assert(box_calls==1 && !strcmp(box_name,"Luminous Russula") && !hint[0] && !object_name[0]);labels_option->value=1;
 occluded=1;hint[0]=0;AW_SceneDraw();assert(!hint[0] && !AW_SceneTargetName());occluded=0;
 /* Existing named NPC targeting wins without consuming the plant. */
 target.v.classname=1;target.v.netname=8;target_trace=1;voice.string=8;role._float=0;
 hint[0]=0;AW_SceneDraw();assert(!strcmp(hint,"(E: Talk)"));assert(!AW_SceneUse());
 use_key="F";hint[0]=0;AW_SceneDraw();assert(!strcmp(hint,"(F: Talk)"));use_key="E";   /* PROMPT-KEYS-BOUND-75 */
 /* an actor under the Morrowind style: the box with the name only, no action line below the view */
 labels_option->value=0;box_calls=0;hint[0]=object_name[0]=0;AW_SceneDraw();
 assert(box_calls==1 && !strcmp(box_name,"Fargoth") && !hint[0] && !object_name[0]);labels_option->value=1;
 target_trace=0;target.v.classname=sizeof(ORIGINAL_STRINGS);target.v.netname=0;
 assert(AW_SceneUse());assert(!strcmp(notice,"Picked up 2 Original item name."));
 hint[0]=object_name[0]=0;AW_SceneDraw();assert(!hint[0] && !AW_SceneTargetName());
 /* TREES-DEPTH-56 (HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47): aw_scene.c's harvest wrappers set the eye's sight for the
  * plant's aim alone and put the old value back when the call returns. The draw (the one focus and the hint), the name
  * and the use leave it clear, and so does a pick that finds nothing (AW_HarvestUse's early return); only the plant's
  * view ray and its point test are made with it set; an owned plant's theft is told with it clear (its witnesses look
  * through the whole collision); a value set before a call is there after it (a nested call leaves nothing behind). */
 {
  harvest_owned=1;target.v.modelindex=1;AW_StateReset();AW_HarvestBegin();AW_HarvestSpawn();aw_harvest_theft=fixture_theft;
  sight_traces=sight_clear=sight_wrong=thefts=theft_sight=0;
  hint[0]=object_name[0]=0;AW_SceneDraw();assert(hint[0] && aw_sight==0 && sight_traces>0 && !sight_wrong);
  sight_traces=0;assert(!strcmp(AW_SceneTargetName(),"Luminous Russula") && aw_sight==0 && sight_traces>0 && !sight_wrong);
  sight_traces=0;assert(AW_SceneUse() && aw_sight==0 && sight_traces>0 && !sight_wrong);
  assert(thefts==1 && !theft_sight && aw_harvest_theft==fixture_theft);
  sight_traces=0;assert(!AW_SceneUse() && aw_sight==0 && sight_traces>0 && !sight_wrong && thefts==1);   /* picked */
  hint[0]=0;AW_SceneDraw();assert(!hint[0] && aw_sight==0);
  aw_sight=5;assert(!AW_SceneTargetName() && aw_sight==5);aw_sight=0;
  harvest_owned=0;aw_harvest_theft=NULL;
 }
 /* INFO-BOX-TEXT-CUT-62: the name labels. AmiWind (the default, aw_name_labels 1): every kind of target the crosshair
  * can pick gives its title and an action line below the view and draws NO box over the view; Morrowind (0) also
  * draws the framed box. Actors ("(E: Talk)" and the name) and plants ("(E: Pick)") are checked above. */
 {
  static const char *want_name[]={"Quill Pen","Basket"},*want_action[]={"(E: Take)","(E: Open)"};int k;
  assert(labels_option && labels_option->value==1 && AW_SceneNameLabelsAmiWind());
  aw_hinged_hint=door_hint;aw_hinged_aim=door_aim_at;
  for(k=0;k<2;k++){
   focus_kind=k+1;box_calls=0;hint[0]=object_name[0]=0;AW_SceneDraw();   /* an item, a container */
   assert(!box_calls && !strcmp(object_name,want_name[k]) && !strcmp(hint,want_action[k]));
   /* the Morrowind style draws the box and nothing below the view: the two styles never show in one frame */
   labels_option->value=0;box_calls=0;hint[0]=object_name[0]=0;AW_SceneDraw();
   assert(box_calls==1 && !strcmp(box_name,want_name[k]) && !hint[0] && !object_name[0] && !AW_SceneNameLabelsAmiWind());
   labels_option->value=1;
  }
  focus_kind=0;
  hinged_door=1;box_calls=0;hint[0]=object_name[0]=0;AW_SceneDraw();     /* a door */
  assert(!box_calls && !strcmp(object_name,"Door") && !strcmp(hint,"(E: Open)"));
  labels_option->value=0;box_calls=0;hint[0]=object_name[0]=0;AW_SceneDraw();
  assert(box_calls==1 && !strcmp(box_name,"Door") && !hint[0] && !object_name[0]);labels_option->value=1;hinged_door=0;
  opening_hint=1;box_calls=0;hint[0]=object_name[0]=0;AW_SceneDraw();    /* an activator */
  assert(!box_calls && !strcmp(object_name,"Identification papers") && !strcmp(hint,"(E: Read)"));
  labels_option->value=0;box_calls=0;hint[0]=object_name[0]=0;AW_SceneDraw();
  assert(box_calls==1 && !strcmp(box_name,"Identification papers") && !hint[0] && !object_name[0]);labels_option->value=1;opening_hint=0;
  /* FOCUS-BOX-NO-TRAPPED-WORD-75: a trapped, a locked and a locked and trapped container and door. The Morrowind style's
   * box says "Lock Level: 50" and "Trapped" (the original's tooltip, OpenMW 0.53 mwclass/container.cpp 250-259 and
   * door.cpp 282-291); the AmiWind style says the same below the view, in brackets under the action line, as one status
   * line, right-aligned, one console row down, when it fits. An item's weight and value stay the box's. Fails on the
   * code before: a trapped container or door read "(E: Open)" or "(Open: E)" alone, a locked one "(Locked)" alone. */
  {
   static const int state[]={2,1,3};
   static const char *want_box[][2]={{"","Trapped"},{"Lock Level: 50",""},{"Lock Level: 50","Trapped"}};
   /* LOCK-TRAP-PROMPT-WORDS-75: the action line in the key-first words, "E: Open" with nothing readied */
   static const char *want_container[]={"(E: Open)(Trapped)","(E: Open)(Locked, level 50)",
                                        "(E: Open)(Locked, level 50, trapped)"};
   static const char *want_door[]={"(E: Open)(Trapped)","(E: Open)(Locked, level 50)","(E: Open)(Locked, level 50, trapped)"};
   int j,row,height=r_refdef.vrect.height;
   extern int (*aw_door_focus)(unsigned reference,int *level);
   aw_door_focus=tk_door_focus;
   for(k=0;k<6;k++){
    const char *want=k<3?want_container[k]:want_door[k-3];
    if(k<3){focus_kind=2;box_state=state[k];}else{focus_kind=0;tk_flags=state[k-3];hinged_door=tk_flags&1?2:1;}
    box_calls=0;hint[0]=object_name[0]=0;AW_SceneDraw();
    if(strcmp(hint,want))fprintf(stderr,"%s %d: %s\n",k<3?"container":"door",state[k%3],hint),assert(0);
    assert(!box_calls && !strcmp(object_name,k<3?"Basket":"Door"));
    /* each line right-aligned to the view's edge (6 pixels in), the action at 19 below the view, the next a row down */
    for(j=row=0;hint[j];j++){
     if(j && hint[j]=='(')row++;
     assert(hint_y[j]==152+19+row*8);
     if(hint[j]==')')assert(hint_x[j]==320-6-8);
    }
    labels_option->value=0;box_calls=0;hint[0]=object_name[0]=0;AW_SceneDraw();
    assert(box_calls==1 && !strcmp(box_name,k<3?"Basket":"Door") && !hint[0] && !object_name[0]);
    if(strcmp(box_line2,want_box[k%3][0]) || strcmp(box_line3,want_box[k%3][1]))
        fprintf(stderr,"box %d: %s / %s\n",k,box_line2,box_line3),assert(0);
    labels_option->value=1;
   }
   /* under the view only the room for the action line (28 pixels): the action line alone */
   r_refdef.vrect.height=200-28;hint[0]=0;AW_SceneDraw();assert(!strcmp(hint,"(E: Open)"));
   r_refdef.vrect.height=height;
   /* AIM-BOX-NO-WEIGHT-VALUE-72: an item's weight and value follow its action on the action row, weight first, the
    * weight with at least one decimal, a 0 left out, the action alone red when taking is theft; the row stays right
    * of the weapon and magic boxes (x 144) and of the active-effect icons in its band, a part that does not fit left
    * out whole from the end. Fails on the code before: the row was the action alone, "(E: Take)". */
   {
    static const struct {const char *weight,*value;int steal;const char *row;} rows[]={
     {"Weight: 0.1","Value: 1",0,"(E: Take)  Weight: 0.1  Value: 1"},
     {"Weight: 0.1","Value: 1",1,"(E: Steal)  Weight: 0.1  Value: 1"},
     {"Weight: 2","Value: 120",0,"(E: Take)  Weight: 2.0  Value: 120"},     /* a whole weight: one decimal */
     {"Weight: 0.25","Value: 3",0,"(E: Take)  Weight: 0.25  Value: 3"},     /* never rounded */
     {"Weight: 0","Value: 5",0,"(E: Take)  Value: 5"},                      /* a 0 left out, as the tooltip */
     {"Weight: 1.5","Value: 0",1,"(E: Steal)  Weight: 1.5"},
     {"Weight: 0","Value: 0",0,"(E: Take)"},
     {"","",0,"(E: Take)"}};                                                 /* no catalogue lines */
    int r,n;
    hinged_door=tk_flags=0;focus_kind=1;box_state=4;console_cw=4;aw_fx_hud_box=fx_box_now;fx_box_on=0;
    for(r=0;r<(int)(sizeof(rows)/sizeof(rows[0]));r++){
     item_weight=rows[r].weight;item_value=rows[r].value;item_steal=rows[r].steal;
     hint[0]=0;AW_SceneDraw();
     if(strcmp(hint,rows[r].row))fprintf(stderr,"item row %d: %s\n",r,hint),assert(0);
     n=strlen(hint);
     for(j=0;j<n;j++){
      assert(hint_y[j]==152+19 && hint_x[j]==320-6-4*(n-j));   /* one row, right-aligned at 6 pixels in */
      assert(hint_red[j]==(rows[r].steal && j<10));             /* "(E: Steal)" red, its weight and value not */
     }
    }
    /* the Morrowind style's box is as before: the same lines, nothing below the view */
    item_weight="Weight: 0.1";item_value="Value: 1";item_steal=0;
    labels_option->value=0;box_calls=0;hint[0]=0;AW_SceneDraw();
    assert(box_calls==1 && !strcmp(box_line2,"Weight: 0.1") && !strcmp(box_line3,"Value: 1") && !hint[0]);
    labels_option->value=1;
    /* the active-effect icons in the row's band (the debug HUD's three of the maintainer's still of 4 December 2026,
     * x 152 to 190): the row ends a character right of them, 30 characters: the value left out, whole */
    fx_box[0]=152;fx_box[1]=152+12;fx_box[2]=190;fx_box[3]=152+24;fx_box_on=1;
    hint[0]=0;AW_SceneDraw();assert(!strcmp(hint,"(E: Take)  Weight: 0.1"));
    /* the icons below the band (one row at the strip's bottom, y 186 to 197): the whole row */
    fx_box[1]=186;fx_box[3]=198;hint[0]=0;AW_SceneDraw();assert(!strcmp(hint,"(E: Take)  Weight: 0.1  Value: 1"));
    /* the band full of icons to the right edge: the action alone, as before */
    fx_box[1]=152+12;fx_box[2]=307;fx_box[3]=152+24;item_steal=1;hint[0]=0;AW_SceneDraw();
    assert(!strcmp(hint,"(E: Steal)") && hint_red[0] && hint_red[9]);
    fx_box_on=0;item_steal=0;
    /* the narrowest row: the console's 8-pixel font holds 21 characters between x 144 and the margin, and
     * "(E: Take)  Weight: 0.1" is 22: the action alone, its weight and value whole in the box */
    console_cw=8;hint[0]=0;AW_SceneDraw();assert(!strcmp(hint,"(E: Take)"));
    item_steal=1;hint[0]=0;AW_SceneDraw();assert(!strcmp(hint,"(E: Steal)") && hint_red[0] && hint_red[9]);
    item_steal=0;console_cw=4;
    /* a container's lines are its lock and trap, never a weight or a value: its rows as before, in the small font */
    focus_kind=2;
    for(r=1;r<=3;r++){
     static const char *want_small[]={"","(E: Open)(Locked, level 50)","(E: Open)(Trapped)","(E: Open)(Locked, level 50, trapped)"};
     box_state=r;hint[0]=0;AW_SceneDraw();
     if(strcmp(hint,want_small[r]))fprintf(stderr,"container %d: %s\n",r,hint),assert(0);
    }
    box_state=0;hint[0]=0;AW_SceneDraw();assert(!strcmp(hint,"(E: Open)"));
    focus_kind=1;box_state=4;console_cw=8;aw_fx_hud_box=NULL;
   }
   /* without a container's lines (neither locked nor trapped): its action line alone, as before */
   focus_kind=2;box_state=0;hint[0]=0;AW_SceneDraw();assert(!strcmp(hint,"(E: Open)"));
   focus_kind=box_state=0;aw_door_focus=NULL;
  }
  aw_hinged_hint=NULL;aw_hinged_aim=NULL;
 }
 /* One-command regression location uses checked teleport and does not reset
  * picked facts/inventory. Final signon must not quantize the requested aim. */
 {
  aw_state_t saved;int previous_calls=map_place_calls,mode,reads,listed;
  AW_StateSet(&aw_state,AW_GLOBAL,"CharGenState",-1);saved=aw_state;
  assert(shroompicker);AW_SceneCancelTransition();
  strcpy(sv.name,"seyda");p.v.health=73;p.v.movetype=MOVETYPE_WALK;
  cls.state=ca_connected;cls.signon=SIGNONS;aw_story.stage=AW_STAGE_RELEASED;
  /* dbg tp mark / dbg tp marker: without a map marker nothing moves ("no map marker set"); with one it is
   * the same teleport as dbg tp X Y to the marker's original coordinates (the map screen's saved globals). */
  {
   char by_mark[64],by_xy[64];
   command_args[0]="aw_teleport";command_argc=2;command_args[1]="mark";queued[0]=0;teleport();assert(!queued[0]);
   AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:map:marker:x",-9104);AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:map:marker:y",-72480);
   teleport();assert(!queued[0]); /* placed but not ready: still none */
   AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:map:marker:ready",1);
   command_args[1]="marker";queued[0]=0;teleport();strcpy(by_mark,queued);AW_SceneCancelTransition();
   command_argc=3;command_args[1]="-9104";command_args[2]="-72480";queued[0]=0;teleport();strcpy(by_xy,queued);
   AW_SceneCancelTransition();assert(by_mark[0] && !strcmp(by_mark,by_xy));
   command_argc=2;command_args[1]="mark";queued[0]=0;teleport();assert(!strcmp(queued,by_xy));AW_SceneCancelTransition();
   AW_StateSet(&aw_state,AW_GLOBAL,"amiwind:map:marker:ready",0);
   queued[0]=0;teleport();assert(!queued[0]);
   aw_state=saved;
  }
  command_args[0]="aw_shroompicker";command_args[1]="reset";command_argc=2;
  queued[0]=0;shroompicker();assert(!queued[0]);
  command_args[1]="0";shroompicker();assert(!queued[0]);
  command_args[1]="11";shroompicker();assert(!queued[0]);
  command_args[1]="list";reads=picker_file_reads;shroompicker();
  assert(!queued[0] && picker_file_reads==reads+1 && !memcmp(&aw_state,&saved,sizeof(saved)));
  command_argc=1;
  for(mode=1;mode<=5;mode++){picker_file_mode=mode;shroompicker();assert(!queued[0]);}
  for(mode=7;mode<=8;mode++){picker_file_mode=mode;shroompicker();assert(!queued[0]);}
  picker_file_mode=6;command_argc=2;command_args[1]="list";reads=picker_file_reads;listed=picker_list_rows;
  shroompicker();assert(!queued[0] && picker_file_reads==reads+1 && picker_list_rows==listed+10);
  command_argc=1;shroompicker();assert(!strcmp(queued,"map seyda\n"));
  AW_SceneCancelTransition();queued[0]=0;
  picker_file_mode=0;
  AW_StateSet(&aw_state,AW_GLOBAL,"CharGenState",0);shroompicker();assert(!queued[0]);
  AW_StateSet(&aw_state,AW_GLOBAL,"CharGenState",-1);
  command_argc=1;world_map_unavailable=1;shroompicker();assert(!queued[0]);
  world_map_unavailable=0;p.v.health=0;shroompicker();assert(!queued[0]);p.v.health=73;
  shroompicker();assert(!strcmp(queued,"map seyda\n"));
  CL_ClearState();AW_SceneSpawn(&p);finish_signon(&p);
  assert(map_place_calls==previous_calls+1 && last_map_arrival[0]==86 && last_map_arrival[1]==-860);
  assert(cl.viewangles[0]==64 && cl.viewangles[1]==4 && cl.nodrift);
  assert(p.v.v_angle[0]==64 && p.v.v_angle[1]==4 && p.v.health==73);
  assert(!memcmp(&aw_state,&saved,sizeof(saved)));
  command_argc=2;command_args[1]="2";queued[0]=0;shroompicker();assert(!strcmp(queued,"map seyda\n"));
  CL_ClearState();AW_SceneSpawn(&p);finish_signon(&p);
  assert(map_place_calls==previous_calls+2 && last_map_arrival[0]==86 && last_map_arrival[1]==-850);
  assert(cl.viewangles[0]==60.5 && cl.viewangles[1]==17.25 && cl.nodrift);
  assert(p.v.v_angle[0]==60.5 && p.v.v_angle[1]==17.25 && !memcmp(&aw_state,&saved,sizeof(saved)));
  command_args[1]="1";queued[0]=0;shroompicker();assert(!strcmp(queued,"map seyda\n"));
  CL_ClearState();AW_SceneSpawn(&p);finish_signon(&p);
  assert(cl.viewangles[0]==64 && cl.viewangles[1]==4 && !memcmp(&aw_state,&saved,sizeof(saved)));
  command_args[1]="2";queued[0]=0;shroompicker();assert(!strcmp(queued,"map seyda\n"));
  map_place_blocked=1;CL_ClearState();AW_SceneSpawn(&p);finish_signon(&p);map_place_blocked=0;
  assert(cl.viewangles[0]!=60.5 && !memcmp(&aw_state,&saved,sizeof(saved)));
  /* A cancelled shortcut cannot change a subsequent unrelated scene view. */
  shroompicker();AW_SceneCancelTransition();
  strcpy(sv.name,"prison");AW_SceneSpawn(&p);
  cl.viewangles[0]=-10;cl.viewangles[1]=75;AW_SceneSignon();
  assert(cl.viewangles[0]==-10 && cl.viewangles[1]==75);
 }
 /* VIVEC-ARENA-TP-ARRIVAL-32: a blocked arrival falls back to the scene spawn,
  * never to the frame origin, and no spot is ever under water. */
 {
  vec3_t spawn={300,200,77},blocked={0,0,77},wet={0,0,77};edict_t q;
  svs.clients[0].edict->v.health=73;memset(&q,0,sizeof(q));
  q.v.mins[2]=-16.625f;q.v.maxs[2]=16.625f;
  water_feet=1;assert(!AW_InteriorPlace(&q,wet));water_feet=0;   /* dry feet only */
  assert(AW_InteriorPlace(&q,wet));assert(q.v.origin[2]>50 && q.v.origin[2]<51);
  /* Arrival in solid everywhere, spawn clear: the town default is used. */
  command_argc=2;command_args[0]="aw_teleport";command_args[1]="seydaneen";queued[0]=0;teleport();assert(!strcmp(queued,"map seyda\n"));
  CL_ClearState();strcpy(sv.name,"seyda");
  VectorCopy(spawn,q.v.origin);memset(q.v.oldorigin,0,sizeof(q.v.oldorigin));
  all_solid=2;AW_SceneSpawn(&q);all_solid=0;
  assert(q.v.origin[0]==300 && q.v.origin[1]==200 && q.v.origin[2]>50 && q.v.origin[2]<51);
  /* Nothing clear and no map floor: stay at the spawn, which is also the
   * stuck-recovery anchor (oldorigin), never 0 0 0. */
  command_argc=2;command_args[0]="aw_teleport";command_args[1]="seydaneen";queued[0]=0;teleport();assert(!strcmp(queued,"map seyda\n"));
  CL_ClearState();map_place_blocked=1;
  VectorCopy(spawn,q.v.origin);memset(q.v.oldorigin,0,sizeof(q.v.oldorigin));
  all_solid=1;AW_SceneSpawn(&q);all_solid=0;map_place_blocked=0;
  assert(q.v.origin[0]==300 && q.v.origin[1]==200 && q.v.origin[2]==77);
  assert(q.v.oldorigin[0]==300 && q.v.oldorigin[1]==200 && q.v.oldorigin[2]==77);
  /* dbg unstuck: nearest clear spot below; nothing clear leaves the player. */
  q.v.movetype=MOVETYPE_NOCLIP;VectorCopy(blocked,q.v.origin);
  assert(AW_Unstuck(&q));assert(q.v.movetype==MOVETYPE_WALK && q.v.origin[2]>50 && q.v.origin[2]<51);
  q.v.movetype=MOVETYPE_NOCLIP;VectorCopy(blocked,q.v.origin);all_solid=1;
  assert(!AW_Unstuck(&q));all_solid=0;
  assert(q.v.movetype==MOVETYPE_NOCLIP && q.v.origin[2]==77);
  water_feet=1;assert(!AW_Unstuck(&q));water_feet=0;assert(q.v.origin[2]==77);
 }
 /* MOURNHOLD-BAZAAR-UNDER-WATER-67 (the v0.0.67-dev3 image: dbg tp greatbazaar stood on the gate wall's ledge, GetPos
  * 490, the street at 297), at the Great Bazaar's point (the fixture above, the real values). The gate from the Plaza
  * (its bank arrival 111.4471): the door's search takes the street 16 units north, before and after the fix. That
  * search (doors, rooms, beings, dbg unstuck) keeps its one pass: from the held height it still meets the ledge first
  * (1034 -660 122.75), as before; only the teleport below takes the preference. */
 {
  edict_t q;
  vec3_t held={1018.26052f,-659.99921f,102.572f+16.625f+1},door={1018.26052f,-659.99921f,111.44710f};
  memset(&q,0,sizeof(q));q.v.mins[0]=-7.32f;q.v.mins[1]=-7.12f;q.v.mins[2]=-16.625f;
  q.v.maxs[0]=7.32f;q.v.maxs[1]=7.12f;q.v.maxs[2]=16.625f;
  bazaar=1;VectorCopy(vec3_origin,bz_shift);
  assert(AW_InteriorPlace(&q,door));
  assert(fabs(q.v.origin[0]-1018.26052f)<.01f && fabs(q.v.origin[1]+643.99921f)<.01f && fabs(q.v.origin[2]-91.08f)<.1f);
  assert(AW_InteriorPlace(&q,held));
  assert(fabs(q.v.origin[0]-1034.26052f)<.01f && fabs(q.v.origin[1]+659.99921f)<.01f && fabs(q.v.origin[2]-122.75f)<.1f);
  bazaar=0;
 }
 /* dbg tp X Y Z (map_jump 2) to the Bazaar's point, the asked floor 102.572 of teleport-names.txt: the first search
  * lands on the water far under the asked height (the stub above, as the image's map_place did), and the arrival puts
  * the player on the street at the asked point at once, walking, nothing held. Before the fix: held at the asked point,
  * then set on the ledge 16 units east (the dev3 image's GetPos 490). With the street gone the ledge is the only spot,
  * and it is still taken (no arrival that found a spot before finds none now). */
 for(i=0;i<2;i++){
  vec3_t street;
  AW_SceneCancelTransition();strcpy(sv.name,"seyda");p.v.health=73;p.v.movetype=MOVETYPE_WALK;
  cls.state=ca_connected;cls.signon=SIGNONS;aw_story.stage=AW_STAGE_RELEASED;
  p.v.mins[0]=-7.32f;p.v.mins[1]=-7.12f;p.v.mins[2]=-16.625f;p.v.maxs[0]=7.32f;p.v.maxs[1]=7.12f;p.v.maxs[2]=16.625f;
  command_argc=4;command_args[0]="aw_teleport";command_args[1]="-11264";command_args[2]="-71680";command_args[3]="410.288";
  queued[0]=0;teleport();assert(!strcmp(queued,"map seyda\n"));
  bazaar=2;bz_nostreet=i;CL_ClearState();AW_SceneSpawn(&p);
  VectorSubtract(p.v.origin,bz_shift,street);
  if(!i)assert(fabs(street[0]-1018.26052f)<.01f && fabs(street[1]+643.99921f)<.01f && fabs(street[2]-91.08f)<.1f);
  else assert(fabs(street[0]-1034.26052f)<.01f && fabs(street[1]+659.99921f)<.01f && fabs(street[2]-122.75f)<.1f);
  assert(p.v.movetype==MOVETYPE_WALK);
  AW_SceneTick();VectorSubtract(p.v.origin,bz_shift,street);      /* no hold moves him afterwards */
  assert(fabs(street[2]-(i?122.75f:91.08f))<.1f && p.v.movetype==MOVETYPE_WALK);
  bazaar=bz_nostreet=0;VectorCopy(vec3_origin,bz_shift);
  VectorCopy(vec3_origin,p.v.mins);VectorCopy(vec3_origin,p.v.maxs);command_argc=1;
 }
 /* WET-ARRIVAL (v0.0.68): a room arrival whose point lies in the room's water is taken (the fixture above, the
  * Outer Flooded Halls' real heights). Before the fix the dry search refused every spot of the hall (its whole floor
  * is under the water), the room's start too, and AW_MapPlace stood the player on the vault's top (here: the stub
  * leaves him at the start, and it is called). Now: SothaSilTeleport's point (its feet in the water) is taken as it
  * is, the player wading there; the door's arrival (its feet in the air) stands on the submerged floor under it
  * (OpenMW's trace down); a point over a pit with no floor stays where it is (swimming); a point in a pillar, in the
  * void under the floor (water closed above it) or outside the room box falls back as before, and a dry arrival
  * takes its dry spot as before. */
 {
  static const struct {float at[3];int how;float z;} cases[]={
   {{-12.5f,-31.0f,7.625f},1,7.625f},         /* SothaSilTeleport (PMOV row 22): the point, wading */
   {{1256.24f,32.79f,20.875f},1,1.08f},       /* the door from the Inner Flooded Halls (feet dry, the floor wet) */
   {{650.0f,-50.0f,7.625f},1,7.625f},         /* over the pit: no floor within reach, at the point, swimming */
   {{120.0f,-30.0f,7.625f},0,0},              /* in the pillar: solid geometry */
   {{-12.5f,-31.0f,-60.0f},0,0},              /* under the floor: water closed above it */
   {{1500.0f,0.0f,7.625f},0,0},               /* outside the room box */
   {{1150.0f,0.0f,30.0f},2,20.25f}};          /* a dry landing: the dry search, unchanged */
  static const vec3_t start={1256.24f,32.79f,20.875f};
  extern int (*aw_load_precheck)(const char *,aw_loaderr_t *);
  model_t *world=sv.worldmodel;int k,calls;
  aw_load_precheck=NULL;flooded=1;sv.worldmodel=&flooded_world;
  flooded_world.mins[0]=-200.27f;flooded_world.mins[1]=-484.18f;flooded_world.mins[2]=-119.94f;
  flooded_world.maxs[0]=1376.0f;flooded_world.maxs[1]=548.87f;flooded_world.maxs[2]=249.4f;
  for(k=0;k<(int)(sizeof(cases)/sizeof(cases[0]));k++){
   AW_SceneCancelTransition();strcpy(sv.name,"seyda");p.v.health=73;p.v.movetype=MOVETYPE_WALK;
   cls.state=ca_connected;cls.signon=SIGNONS;aw_story.stage=AW_STAGE_RELEASED;
   p.v.mins[0]=-7.32f;p.v.mins[1]=-7.12f;p.v.mins[2]=-16.625f;p.v.maxs[0]=7.32f;p.v.maxs[1]=7.12f;p.v.maxs[2]=16.625f;
   queued[0]=0;assert(AW_SceneLoadRoom("census",cases[k].at,90) && !strcmp(queued,"map census\n"));
   strcpy(sv.name,"census");assert(AW_Interior());VectorCopy(start,p.v.origin);calls=map_place_calls;
   AW_SceneSpawn(&p);
   if(cases[k].how){
    assert(map_place_calls==calls && fabs(p.v.origin[0]-cases[k].at[0])<.01f && fabs(p.v.origin[1]-cases[k].at[1])<.01f);
    assert(fabs(p.v.origin[2]-cases[k].z)<.2f && p.v.movetype==MOVETYPE_WALK);
   }else assert(map_place_calls==calls+1 && VectorCompare(p.v.origin,start));
  }
  /* ROOM-ARRIVAL-STAND-NO-SPOT-67 (v0.0.68, the Forgotten Sewer's trap door once a crank has flooded the hall under
   * it): a load door's own marker in the water closed above is taken, as the original and OpenMW set the player at
   * the marker (the same point from a script's PositionCell, the case under the floor above, still falls back); a
   * marker in solid geometry still falls back. Before the fix the door's marker fell back to the room's start too. */
  {
   static const struct {unsigned ref;float at[3];int how;} doors[]={
    {474499,{-12.5f,-31.0f,-60.0f},1},          /* the flooded hall: in the water, closed above */
    {474500,{120.0f,-30.0f,7.625f},0}};         /* in the pillar */
   for(k=0;k<(int)(sizeof(doors)/sizeof(doors[0]));k++){
    AW_SceneCancelTransition();strcpy(sv.name,"prison");p.v.health=73;p.v.movetype=MOVETYPE_WALK;
    cls.state=ca_connected;cls.signon=SIGNONS;aw_story.stage=AW_STAGE_RELEASED;door_duration=0;
    p.v.mins[0]=-7.32f;p.v.mins[1]=-7.12f;p.v.mins[2]=-16.625f;p.v.maxs[0]=7.32f;p.v.maxs[1]=7.12f;p.v.maxs[2]=16.625f;
    assert(!AW_SceneActivate(999));                   /* another map's links read: the next read is seyda's own */
    flooded_doors=1;strcpy(sv.name,"seyda");queued[0]=0;
    assert(AW_SceneActivate(doors[k].ref) && !strcmp(queued,"map census\n"));
    flooded_doors=0;
    strcpy(sv.name,"census");assert(AW_Interior());VectorCopy(start,p.v.origin);calls=map_place_calls;
    AW_SceneSpawn(&p);
    if(doors[k].how)assert(map_place_calls==calls && VectorCompare(p.v.origin,doors[k].at) && p.v.movetype==MOVETYPE_WALK);
    else assert(map_place_calls==calls+1 && VectorCompare(p.v.origin,start));
   }
  }
  flooded=0;sv.worldmodel=world;AW_SceneCancelTransition();
  VectorCopy(vec3_origin,p.v.mins);VectorCopy(vec3_origin,p.v.maxs);
 }
 /* DOOR-LOAD-DISABLED-STILL-USED-68: two load doors in one doorway, one switched off by its script (Skaal Village's
  * rigmorDoorScript keeps Rigmor's Hut on while BM_SkaalAttack < 100 and The Blodskaal's House from 100 on). The use
  * key, the prompt and the map's door markers take the door that is on, and switching the pair swaps it; with both off
  * (a colony stage door of Raven Rock before its stage) nothing is aimed at and the use key loads nothing; without the
  * script host (the hook NULL) every door is on, the first row as before. Before the fix the first row of the doorway
  * was taken whatever its state: Rigmor's Hut after the attack too, and both markers on the map. A script's Activate
  * acts on the door it names, never the other one of the doorway, and asks no state (OpenMW 0.51 OpActivate). */
 {
  /* both doors lead into the census office here, each to its own arrival (x 12: Rigmor's Hut, x 22: The Blodskaal's
   * House), so the room the use key loads is told by where the player arrives */
  static const struct {unsigned off_a,off_b;int hooked;const char *title;float x;int markers;} cases[]={
   {8418049,0,1,"Rigmor's Hut",12,1},                 /* BM_SkaalAttack < 100 */
   {8398850,0,1,"The Blodskaal's House",22,1},        /* from 100 on: the pair swapped */
   {8418049,0,1,"Rigmor's Hut",12,1},                 /* and back */
   {8398850,8418049,1,NULL,0,0},                      /* both off */
   {0,0,1,"Rigmor's Hut",12,2},                       /* both on: the first row */
   {8398850,0,0,"Rigmor's Hut",12,2}};                /* no script host: every door on */
  static const struct {unsigned ref;float x;} activated[]={{8418049,22},{8398850,12}};
  edict_t saved_target=target;int harvest_was=harvest_fixture,k,n,markers,found;float point[3];const char *label;
  harvest_fixture=0;target.free=1;target_trace=travel_trace=occluded=0;door_duration=0;focus_kind=0;hinged_door=0;
  aw_story.stage=AW_STAGE_RELEASED;key_dest=key_game;
  AW_SceneCancelTransition();strcpy(sv.name,"prison");assert(!AW_SceneActivate(999));   /* the next read is seyda's own */
  twin_doors=1;
  for(k=0;k<(int)(sizeof(cases)/sizeof(cases[0]));k++){
   door_off_a=cases[k].off_a;door_off_b=cases[k].off_b;aw_scene_door_disabled=cases[k].hooked?fixture_door_disabled:NULL;
   AW_SceneCancelTransition();strcpy(sv.name,"seyda");memset(p.v.origin,0,sizeof(p.v.origin));p.v.view_ofs[2]=30;
   p.v.movetype=MOVETYPE_WALK;p.v.health=73;cl.viewangles[0]=0;cl.viewangles[1]=90;cl.viewangles[2]=0;
   cls.state=ca_connected;cls.signon=SIGNONS;
   hint[0]=object_name[0]=0;AW_SceneDraw();
   for(markers=found=i=0;(n=AW_SceneMapDoor(i,point,&label))>=0;i++)
    if(n){markers++;if(cases[k].title && !strcmp(label,cases[k].title))found++;}
   assert(markers==cases[k].markers && found==(cases[k].title?1:0));
   queued[0]=0;
   if(cases[k].title){
    assert(!strcmp(object_name,cases[k].title) && !strcmp(hint,"(E: Enter)"));   /* PROMPT-KEYS-BOUND-75: key first */
    assert(AW_SceneUse() && !strcmp(queued,"map census\n"));
    strcpy(sv.name,"census");AW_SceneSpawn(&p);assert(p.v.origin[0]==cases[k].x);
   }else{
    assert(!object_name[0] && !hint[0] && AW_SceneFocusKind()!=AW_FOCUS_DOOR);
    assert(!AW_SceneUse() && !queued[0]);
   }
  }
  /* LOCK-TRAP-PROMPT-WORDS-75 (the maintainer's wording, 18 December 2026): The Blodskaal's House (the door on) with
   * a lock and a trap of its own (aw_door_focus: bit 1 locked at 50, 2 trapped, 4 its key carried; aw_load_door_lock
   * refusing or not), its action line the key first and one word and the status line under it. Locked: "E: Open"; its
   * key carried: "E: Unlock"; a lockpick readied: the attack key's "Pick lock"; trapped and unlocked: "Enter: E", or with
   * a probe readied "Disarm trap"; a probe on a lock without a trap, a pick on a trap: the plain use. The player's use
   * asks the lock as use 1, a script's Activate as use 3 (no lockpick readied for it, no line). Fails on the code before:
   * a locked load door read "(Locked)" whatever was carried or readied, and a script's use was asked as the player's. */
  {static const struct {int flags,refused,tool;const char *hint;} words[]={
       {1,1,0,"(E: Open)(Locked, level 50)"},{5,1,0,"(E: Unlock)(Locked, level 50)"},
       {1,1,1,"(Mouse1: Pick lock)(Locked, level 50)"},{3,1,1,"(Mouse1: Pick lock)(Locked, level 50, trapped)"},
       {3,1,2,"(Mouse1: Disarm trap)(Locked, level 50, trapped)"},{1,1,2,"(E: Open)(Locked, level 50)"},
       {2,0,0,"(E: Enter)(Trapped)"},{2,0,2,"(Mouse1: Disarm trap)(Trapped)"},{2,0,1,"(E: Enter)(Trapped)"},
       {0,0,2,"(E: Enter)"}};
   door_off_a=8398850;door_off_b=0;aw_scene_door_disabled=fixture_door_disabled;
   AW_SceneCancelTransition();strcpy(sv.name,"seyda");memset(p.v.origin,0,sizeof(p.v.origin));p.v.view_ofs[2]=30;
   p.v.movetype=MOVETYPE_WALK;cl.viewangles[0]=0;cl.viewangles[1]=90;cl.viewangles[2]=0;
   aw_door_focus=tk_door_focus;aw_load_door_lock=tk_lock;
   for(k=0;k<(int)(sizeof(words)/sizeof(words[0]));k++){
    tk_flags=words[k].flags;tk_refused=words[k].refused;lock_tool=words[k].tool;
    hint[0]=object_name[0]=0;AW_SceneDraw();
    if(strcmp(hint,words[k].hint) || strcmp(object_name,"The Blodskaal's House"))
        fprintf(stderr,"load door %d: %s %s, wanted %s\n",k,object_name,hint,words[k].hint),assert(0);
   }
   /* PROMPT-KEYS-BOUND-75: the use key moved to F: the door's line names F, open or locked (before, a fixed E after
    * the action: "(Enter: E)") */
   use_key="F";tk_flags=0;tk_refused=0;lock_tool=0;hint[0]=0;AW_SceneDraw();assert(!strcmp(hint,"(F: Enter)"));
   tk_flags=1;tk_refused=1;hint[0]=0;AW_SceneDraw();assert(!strcmp(hint,"(F: Open)(Locked, level 50)"));
   use_key="E";
   /* the uses, the lock refusing: the player's (1) and a script's Activate (3); nothing loads */
   tk_flags=1;tk_refused=1;lock_tool=0;tk_use=-1;queued[0]=0;assert(AW_SceneUse() && tk_use==1 && !queued[0]);
   tk_use=-1;assert(AW_SceneActivate(8418049) && tk_use==3 && !queued[0]);
   aw_door_focus=NULL;aw_load_door_lock=NULL;tk_flags=tk_refused=0;tk_use=-1;
   printf("load door lock words ok\n");}
  /* a script's Activate: the door it names, switched off or not */
  door_off_a=8398850;door_off_b=0;aw_scene_door_disabled=fixture_door_disabled;
  for(k=0;k<2;k++){
   AW_SceneCancelTransition();strcpy(sv.name,"seyda");queued[0]=0;
   assert(AW_SceneActivate(activated[k].ref) && !strcmp(queued,"map census\n"));
   strcpy(sv.name,"census");AW_SceneSpawn(&p);assert(p.v.origin[0]==activated[k].x);
  }
  /* INTERACT-AIMS-UNMEASURED-PLACED-POINT-74: dbg goto and dbg interact measure a load door by its row's box, the box
   * the use key tests (door_hit), in the running map's units: the door that is on; none for the one a script has
   * switched off, a reference no row of this map holds, or reference 0; every door on without the script host. Before,
   * they aimed at the door's placed point and walked to the use reach of it: outside Andrano Ancestral Tomb the
   * doorway held the player 42 from that point (the reach less its margin is 40) while the use key took the door 50
   * from it, so the walk gave way to the teleport. */
  {
   extern int AW_SceneLoadDoorBox(unsigned reference,float lo[3],float hi[3]);   /* aw_security.h */
   float lo[3],hi[3];
   AW_SceneCancelTransition();strcpy(sv.name,"seyda");
   assert(AW_SceneLoadDoorBox(8418049,lo,hi));
   assert(lo[0]==-5 && lo[1]==35 && lo[2]==25 && hi[0]==5 && hi[1]==45 && hi[2]==35);
   assert(!AW_SceneLoadDoorBox(8398850,lo,hi));                 /* switched off by its script */
   assert(!AW_SceneLoadDoorBox(999,lo,hi) && !AW_SceneLoadDoorBox(0,lo,hi));
   aw_scene_door_disabled=NULL;
   assert(AW_SceneLoadDoorBox(8398850,lo,hi) && lo[0]==-5 && hi[2]==35);   /* no script host: every door on */
   strcpy(sv.name,"census");assert(!AW_SceneLoadDoorBox(8418049,lo,hi));  /* a door of another map */
  }
  door_off_a=door_off_b=0;aw_scene_door_disabled=NULL;
  AW_SceneCancelTransition();strcpy(sv.name,"prison");assert(!AW_SceneActivate(999));twin_doors=0;   /* seyda's own bank next */
  target=saved_target;harvest_fixture=harvest_was;queued[0]=0;
 }
#ifdef BALMORA_AVAILABLE
 /* A partial-area build (aw_miniwind.c, tools/miniwind.py): the logo and New
  * Game quick-start in its town with the notice; exits to areas it does not
  * hold say "Area unavailable"; a normal build is unchanged. */
 {
  edict_t q;int before;
  assert(!AW_MiniwindActive() && quick);
  /* A normal build (no notice file): a missing room names itself in the OK box (LF2, SCENE-LOAD-FAIL-FALLBACK-67) */
  harvest_fixture=0;AW_SceneCancelTransition();strcpy(sv.name,"balmora");sv.active=true;cls.state=ca_connected;cls.signon=SIGNONS;
  key_dest=key_game;target_trace=travel_trace=occluded=0;door_duration=0;miniwind_rooms_missing=1;
  memset(p.v.origin,0,sizeof(p.v.origin));p.v.view_ofs[2]=30;p.v.movetype=MOVETYPE_WALK;p.v.health=73;
  cl.viewangles[0]=0;cl.viewangles[1]=90;queued[0]=0;
  while(AW_SceneLoadBoxTake());
  assert(AW_SceneUse() && !queued[0] && AW_SceneLoadBoxTake()==1);
  assert(strstr(AW_SceneLoadBoxText(),"Map bmcaius (Caius Cosades House) was not found.\nIt is not on this disk. Code LF2."));
  miniwind_fixture=1;AW_MiniwindInit();assert(AW_MiniwindActive());
  /* The same door in the partial-area build. */
  assert(AW_SceneUse() && !strcmp(notice,"Area unavailable") && !queued[0]);
  miniwind_rooms_missing=0;
  /* The silt strider back to Seyda Neen, which the build does not hold. */
  world_map_unavailable=1;travel_trace=1;target.free=0;target.v.modelindex=1;
  target.v.netname=27+strlen(pr_strings+27)+1;target.v.classname=1;
  assert(AW_SceneUse() && key_dest==key_menu);queued[0]=0;
  assert(AW_TravelKey(K_ENTER));drawn[0]=0;assert(AW_TravelDraw());
  assert(strstr(drawn,"Area unavailable") && !queued[0]);
  AW_TravelKey(K_ESCAPE);assert(key_dest==key_game);travel_trace=0;world_map_unavailable=0;
  /* The quick start (after the logo, New Game): Hors at Balmora's arrival, then the notice. */
  sv.active=false;aw_character.current[0]=40;command_argc=1;command_args[0]="aw_quick_start";queued[0]=0;
  quick();assert(!strcmp(queued,"map balmora\n") && aw_character.valid && key_dest==key_game);
  command_argc=2;command_args[1]="atlantis";queued[0]=0;quick();assert(!queued[0]);command_argc=1;
  sv.active=true;memset(&q,0,sizeof(q));q.v.mins[2]=-16.625f;q.v.maxs[2]=16.625f;q.v.movetype=MOVETYPE_WALK;
  VectorCopy(vec3_origin,q.v.origin);q.v.origin[2]=77;notice[0]=0;
  CL_ClearState();strcpy(sv.name,"balmora");AW_SceneSpawn(&q);
  assert(q.v.health==40 && q.v.origin[2]>50 && q.v.origin[2]<51);
  assert(!strcmp(notice,"FEATURES ONLY: Balmora exterior (CHIM)"));
  notice[0]=0;AW_SceneSpawn(&q);assert(!notice[0]);   /* once, not on every arrival */
  /* The CHIM frame's edge: held inside, "Area unavailable", no crossing. */
  aw_chim_town_map=balmora_frame;strcpy(sv.modelname,"maps/balmora-chim.bsp");
  svs.clients[0].edict=&q;cls.signon=SIGNONS;key_dest=key_game;realtime=100;
  q.v.origin[0]=500;q.v.origin[1]=0;queued[0]=0;notice[0]=0;AW_SceneTick();
  assert(!queued[0] && !notice[0] && q.v.origin[0]==500);
  q.v.origin[0]=1010;q.v.velocity[0]=320;AW_SceneTick();
  assert(q.v.origin[0]==500 && q.v.velocity[0]==0 && !strcmp(notice,"Area unavailable") && !queued[0]);
  notice[0]=0;q.v.origin[0]=1010;realtime=101;AW_SceneTick();assert(q.v.origin[0]==500 && !notice[0]);
  realtime=104;q.v.origin[0]=1010;AW_SceneTick();assert(!strcmp(notice,"Area unavailable"));
  /* Noclip is never held; the legacy region maps (chim_towns 0) are not either. */
  q.v.movetype=MOVETYPE_NOCLIP;q.v.origin[0]=1010;AW_SceneTick();assert(q.v.origin[0]==1010);
  q.v.movetype=MOVETYPE_WALK;aw_chim_town_map=NULL;strcpy(sv.modelname,"maps/bm000.bsp");
  before=(int)q.v.origin[0];notice[0]=0;AW_SceneTick();assert((int)q.v.origin[0]==before && strcmp(notice,"Area unavailable"));
  svs.clients[0].edict=&p;
  /* --miniwind-scope exterior on a pure CHIM image: the image step removed balmora.bsp
   * and every bm*.bsp (the region table stays) and ships no room. The quick start, the
   * doors and the frame edge work from the frame map alone. */
  miniwind_pure_exterior=1;aw_chim_town_map=balmora_frame;
  AW_SceneCancelTransition();strcpy(sv.name,"balmora");strcpy(sv.modelname,"maps/balmora-chim.bsp");
  sv.active=true;cls.state=ca_connected;cls.signon=SIGNONS;key_dest=key_game;
  target_trace=travel_trace=occluded=0;door_duration=0;
  memset(p.v.origin,0,sizeof(p.v.origin));p.v.view_ofs[2]=30;p.v.movetype=MOVETYPE_WALK;p.v.health=73;
  cl.viewangles[0]=0;cl.viewangles[1]=90;queued[0]=0;notice[0]=0;
  assert(AW_SceneUse() && !strcmp(notice,"Area unavailable") && !queued[0]);
  sv.active=false;command_argc=1;command_args[0]="aw_quick_start";queued[0]=0;
  quick();assert(!strcmp(queued,"map balmora\n") && key_dest==key_game);
  sv.active=true;memset(&q,0,sizeof(q));q.v.mins[2]=-16.625f;q.v.maxs[2]=16.625f;q.v.movetype=MOVETYPE_WALK;
  VectorCopy(vec3_origin,q.v.origin);q.v.origin[2]=77;notice[0]=0;
  CL_ClearState();strcpy(sv.name,"balmora");AW_SceneSpawn(&q);
  assert(!strcmp(notice,"FEATURES ONLY: Balmora exterior (CHIM)"));
  svs.clients[0].edict=&q;cls.signon=SIGNONS;key_dest=key_game;realtime=200;
  q.v.origin[0]=500;q.v.origin[1]=0;AW_SceneTick();q.v.origin[0]=1010;q.v.velocity[0]=320;notice[0]=0;queued[0]=0;
  AW_SceneTick();assert(q.v.origin[0]==500 && !strcmp(notice,"Area unavailable") && !queued[0]);
  svs.clients[0].edict=&p;miniwind_pure_exterior=0;aw_chim_town_map=NULL;
  /* A direct start (tools/direct_start.py --direct-to-game-map, --quick-character): the
   * builder's map, spot and heading, and its ready-made character, instead of the town's
   * arrival and the Hors preset; the notice on arrival names the start. */
  miniwind_direct=1;AW_MiniwindInit();assert(AW_MiniwindActive());
  AW_SceneCancelTransition();sv.active=false;command_argc=1;command_args[0]="aw_quick_start";queued[0]=0;
  preset_calls=0;aw_character.valid=0;aw_character.current[0]=61;
  quick();assert(!strcmp(queued,"map bmcaius\n") && key_dest==key_game);
  assert(preset_calls==1 && preset_female==1 && !strcmp(preset_race,"Dark Elf") && !strcmp(aw_story.name,"Ilmeni"));
  assert(aw_character.valid);
  sv.active=true;memset(&q,0,sizeof(q));q.v.mins[2]=-16.625f;q.v.maxs[2]=16.625f;q.v.movetype=MOVETYPE_WALK;
  VectorCopy(vec3_origin,q.v.origin);notice[0]=0;
  CL_ClearState();strcpy(sv.name,"bmcaius");strcpy(sv.modelname,"maps/bmcaius.bsp");AW_SceneSpawn(&q);
  assert(q.v.health==61 && q.v.movetype==MOVETYPE_WALK);
  assert(fabs(q.v.origin[0]-22)<17 && fabs(q.v.origin[1]-44)<17 && q.v.angles[1]==90);
  assert(!strcmp(notice,"DIRECT TO: Caius Cosades House"));
  /* An explicit town still wins (aw_quick_start balmora). */
  sv.active=false;command_argc=2;command_args[1]="balmora";queued[0]=0;quick();
  assert(!strcmp(queued,"map balmora\n"));command_argc=1;
  miniwind_direct=0;AW_MiniwindInit();
 }
#endif
 /* CHIM-ROOM-16MB-REFUSAL-48: a room the builder marked for 32 MB of Fast RAM is refused at its door before
  * anything loads when this start has less (16 MB found, or Extra RAM off); the screen on the loading art says
  * so, ENTER returns to the game where the player stood. With 32 MB the same door goes on as usual. */
 {
  extern int aw_chim_world;
  room_maps=1;aw_chim_world=1;key_dest=key_game;queued[0]=0;
  assert(AW_SceneRoomFastMb("bigroom")==32);            /* the worldspawn's mark, not the next entity's */
  assert(AW_SceneRoomFastMb("smallroom")==0 && AW_SceneRoomFastMb("nosuchroom")==0);
  /* 32 MB or more found (0: no shortfall), Extra RAM on: every room loads, nothing is read */
  aw_fast_ram_found_mb=0;autoram=1;
  assert(!AW_SceneRoomRefuse("bigroom") && !AW_SceneRoomRefused() && key_dest==key_game);
  /* 16 MB found: the marked room is refused, the other is not */
  aw_fast_ram_found_mb=16;
  assert(!AW_SceneRoomRefuse("smallroom") && key_dest==key_game);
  clear_buttons=0;
  assert(AW_SceneRoomRefuse("bigroom") && AW_SceneRoomRefused() && key_dest==key_menu && clear_buttons==1);
  assert(!queued[0]);                                   /* no map command: nothing loads */
  drawn[0]=0;assert(AW_TravelDraw());
  assert(!strcmp(refused_first,"Sorry, but this interior cannot be run with 16MB of Fast RAM."));
  assert(!strcmp(refused_second,"Press ENTER to return."));
  /* other keys are held by the screen; ENTER returns to the game */
  assert(AW_TravelKey('e') && AW_TravelKey(K_ESCAPE) && key_dest==key_menu && AW_SceneRoomRefused());
  assert(AW_TravelKey(K_ENTER) && key_dest==key_game && !AW_SceneRoomRefused() && !AW_TravelDraw());
  assert(!queued[0]);
  /* Extra RAM off on a big machine: the 16 MB baseline, refused too */
  aw_fast_ram_found_mb=0;autoram=0;
  assert(AW_SceneRoomRefuse("bigroom") && key_dest==key_menu);
  assert(AW_TravelKey(K_ENTER) && key_dest==key_game);
  /* CHIM-AUTO-BANK-CLIFF-51: 32 MB found and Extra RAM on, but the start took no CHIM cache bank (0 KiB): the
   * marked room is refused as on 16 MB; with a bank (7 MiB) or not decided (-1) it loads */
  autoram=1;cache_kib=0;
  assert(!AW_SceneRoomRefuse("smallroom") && key_dest==key_game);
  assert(AW_SceneRoomRefuse("bigroom") && key_dest==key_menu && !queued[0]);
  assert(AW_TravelKey(K_ENTER) && key_dest==key_game);
  cache_kib=7168;
  assert(!AW_SceneRoomRefuse("bigroom") && key_dest==key_game);
  cache_kib=-1;
  assert(!AW_SceneRoomRefuse("bigroom") && key_dest==key_game);
  room_maps=0;aw_chim_world=0;
 }
 /* CHIM-32MB-SAVE-ENTRY-48: every other way into a marked place goes through the same check and screen before
  * anything loads: a save's scene (aw_save.c, through AW_SceneSaveEntryRefuse; the frame holding its position too),
  * a quick start, dbg tp / aw_scene, a raw "map". A load or a start returns to the main menu after ENTER; a console
  * jump during play returns to the game where the player stood. With 32 MB nothing changes. */
 {
  extern int aw_chim_world;float none[3]={0,0,0};
  room_maps=1;aw_chim_world=1;census_marked=1;key_dest=key_game;queued[0]=0;
  AW_SceneCancelTransition();sv.active=true;cls.state=ca_connected;cls.signon=SIGNONS;strcpy(sv.name,"seyda");
  svs.clients[0].edict=&p;p.v.health=73;p.v.movetype=MOVETYPE_WALK;aw_story.stage=AW_STAGE_RELEASED;
  /* 32 MB: no check stops anything */
  aw_fast_ram_found_mb=0;autoram=1;
  assert(!AW_SceneSaveEntryRefuse("bigroom",none) && !AW_SceneSaveEntryRefuse("bigframe",none));
  assert(!AW_SceneMapRefuse("census") && !AW_SceneRoomRefused() && key_dest==key_game);
  /* 16 MB: a save in a marked room, the screen says "interior"; ENTER: the main menu, even during play */
  aw_fast_ram_found_mb=16;clear_buttons=0;
  assert(!AW_SceneSaveEntryRefuse("smallroom",none) && !AW_SceneSaveEntryRefuse("smallframe",none) && key_dest==key_game);
  assert(AW_SceneSaveEntryRefuse("bigroom",none) && AW_SceneRoomRefused() && key_dest==key_menu && clear_buttons==1);
  assert(AW_TravelDraw() && !strcmp(refused_first,"Sorry, but this interior cannot be run with 16MB of Fast RAM."));
  assert(!strcmp(refused_second,"Press ENTER to return.") && !queued[0]);
  assert(AW_TravelKey(K_ESCAPE) && key_dest==key_menu && !queued[0]);
  assert(AW_TravelKey(K_ENTER) && key_dest==key_game && !AW_SceneRoomRefused());
  assert(!strcmp(queued,"disconnect\naw_main_menu\n"));
  /* a save in a marked frame: the screen says "area" */
  queued[0]=0;assert(AW_SceneSaveEntryRefuse("bigframe",none) && key_dest==key_menu);
  assert(AW_TravelDraw() && !strcmp(refused_first,"Sorry, but this area cannot be run with 16MB of Fast RAM."));
  assert(AW_TravelKey(K_ENTER) && !strcmp(queued,"disconnect\naw_main_menu\n"));
  /* Extra RAM off on a big machine: the 16 MB baseline, refused too */
  aw_fast_ram_found_mb=0;autoram=0;queued[0]=0;
  assert(AW_SceneSaveEntryRefuse("bigroom",none) && AW_TravelKey(K_ENTER) && !strcmp(queued,"disconnect\naw_main_menu\n"));
  aw_fast_ram_found_mb=16;autoram=1;
  /* dbg tp / aw_scene to a marked room during play: nothing loads, ENTER returns to the game where he stood */
  p.v.origin[0]=5;p.v.origin[1]=6;p.v.origin[2]=7;queued[0]=0;
  command_args[0]="aw_teleport";command_argc=2;command_args[1]="census";teleport();
  assert(!queued[0] && !AW_SceneStarting() && key_dest==key_menu && AW_SceneRoomRefused());
  assert(AW_TravelKey(K_ENTER) && key_dest==key_game && !queued[0]);
  assert(p.v.origin[0]==5 && p.v.origin[1]==6 && p.v.origin[2]==7 && p.v.health==73 && !strcmp(sv.name,"seyda"));
  /* a raw "map census" (host_cmd.c Host_Map_f / changelevel): refused before the game is left */
  assert(AW_SceneMapRefuse("census") && key_dest==key_menu);
  assert(AW_TravelKey(K_ENTER) && key_dest==key_game && !queued[0]);
  assert(!AW_SceneMapRefuse("seyda") && key_dest==key_game);
  /* the same from the main menu (no game running): ENTER goes back to the main menu */
  sv.active=false;assert(AW_SceneMapRefuse("census") && key_dest==key_menu);
  assert(AW_TravelKey(K_ENTER) && !strcmp(queued,"disconnect\naw_main_menu\n"));
  /* a quick start (New Game with --skip-census, a direct start) into a marked room: nothing starts, the main menu */
  command_args[0]="aw_quick_start";command_args[1]="map";command_args[2]="census";command_args[3]="12";
  command_args[4]="34";command_args[5]="77";command_args[6]="90";
  command_argc=7;queued[0]=0;quick();
  assert(!AW_SceneStarting() && key_dest==key_menu && AW_SceneRoomRefused() && !queued[0]);
  assert(AW_TravelKey(K_ENTER) && !strcmp(queued,"disconnect\naw_main_menu\n"));
  /* with 32 MB the same quick start goes on */
  aw_fast_ram_found_mb=0;command_argc=7;queued[0]=0;quick();
  assert(AW_SceneStarting() && !strcmp(queued,"map census\n") && key_dest==key_game);
  /* while that start is pending its own "map census" passes Host_Map_f's check even on 16 MB */
  aw_fast_ram_found_mb=16;assert(!AW_SceneMapRefuse("census") && key_dest==key_game);
  AW_SceneCancelTransition();
  sv.active=true;aw_fast_ram_found_mb=0;room_maps=0;aw_chim_world=0;census_marked=0;command_argc=1;
 }
 /* dbg door roulette [SEED] (v0.0.53, the maintainer): one random room of the disk, loaded at the room's own start
  * (its info_player_start), the same seed the same room; a room whose map is missing or has no start is never
  * drawn; a bad seed or no game loads nothing. */
 {
  char first[32],seed_text[16],caius_seed[16]="";int seed,seen_caius=0,seen_census=0;
  assert(teleport);roulette_fixture=1;occluded=target_trace=travel_trace=0;door_duration=0;
  AW_SceneCancelTransition();CL_ClearState();strcpy(sv.name,"seyda");sv.active=true;AW_SceneSpawn(&p);finish_signon(&p);
  p.v.movetype=MOVETYPE_WALK;p.v.health=73;cls.state=ca_connected;key_dest=key_game;
  command_args[0]="dbg";command_args[1]="1234";command_argc=2;queued[0]=0;roulette();
  assert(!strcmp(queued,"map bmcaius\n") || !strcmp(queued,"map census\n"));strcpy(first,queued);
  AW_SceneCancelTransition();queued[0]=0;roulette();assert(!strcmp(queued,first));   /* the same seed, the same room */
  for(roulette_fixture=1;roulette_fixture<=2;roulette_fixture++)for(seed=0;seed<64;seed++){
   sprintf(seed_text,"%d",seed);command_args[1]=seed_text;AW_SceneCancelTransition();queued[0]=0;roulette();
   assert(!strcmp(queued,"map bmcaius\n") || !strcmp(queued,"map census\n"));   /* never the room without a start */
   if(!strcmp(queued,"map bmcaius\n")){seen_caius++;if(!caius_seed[0])strcpy(caius_seed,seed_text);}else seen_census++;
  }
  assert(seen_caius && seen_census);
  /* the arrival is the room's start, facing its angle */
  roulette_fixture=1;command_args[1]=caius_seed;AW_SceneCancelTransition();queued[0]=0;roulette();
  assert(!strcmp(queued,"map bmcaius\n"));
  CL_ClearState();strcpy(sv.name,"bmcaius");AW_SceneSpawn(&p);finish_signon(&p);
  assert(p.v.origin[0]==40.5f && p.v.origin[1]==-57.25f && p.v.angles[1]==270 && p.v.health==73);
  /* bad seeds, extra words, no game: nothing loads */
  {const char *bad[]={"12x","-5","","12345678901"," 7"};unsigned i;
   for(i=0;i<sizeof(bad)/sizeof(bad[0]);i++){
    command_args[1]=(char *)bad[i];command_argc=2;AW_SceneCancelTransition();queued[0]=0;roulette();assert(!queued[0]);
   }}
  command_argc=3;command_args[1]="1";command_args[2]="2";queued[0]=0;roulette();assert(!queued[0]);
  sv.active=false;command_argc=1;queued[0]=0;roulette();assert(!queued[0]);sv.active=true;
  /* no seed: one of its own, a room all the same */
  command_argc=1;AW_SceneCancelTransition();queued[0]=0;roulette();
  assert(!strcmp(queued,"map bmcaius\n") || !strcmp(queued,"map census\n"));
  AW_SceneCancelTransition();roulette_fixture=0;command_argc=1;
 }
 /* CONSOLE-TP-ROOM-NAME-63 / DEBUG-TP-ROOM-ENTRANCE-50: dbg tp ROOM whose door is in no door bank of the disk (the
  * Andrano tomb's door stands in a cell without a frame): the room loads at its own start (its door's arrival),
  * never "no entrance"; a room in a bank still takes that door's arrival (Caius Cosades from Balmora). */
 {
  assert(scene);roulette_fixture=3;occluded=target_trace=travel_trace=0;door_duration=0;
  AW_SceneCancelTransition();CL_ClearState();strcpy(sv.name,"seyda");sv.active=true;AW_SceneSpawn(&p);finish_signon(&p);
  p.v.movetype=MOVETYPE_WALK;p.v.health=73;cls.state=ca_connected;key_dest=key_game;
  command_args[0]="aw_scene";command_args[1]="ri8c361151ce";command_argc=2;queued[0]=0;scene();
  assert(!strcmp(queued,"map ri8c361151ce\n"));
  CL_ClearState();strcpy(sv.name,"ri8c361151ce");AW_SceneSpawn(&p);finish_signon(&p);
  assert(p.v.origin[0]==24 && p.v.origin[1]==-40 && p.v.angles[1]==180);
  AW_SceneCancelTransition();roulette_fixture=0;command_argc=1;
 }
 /* DBG-TP-DURING-LOAD-66 (the v0.0.66-dev2 smoke hops): a dbg tp typed while a load still runs was lost (Balmora typed
  * during Seyda Neen's load did nothing; Ald'ruhn during Vivec's said no map holds the point; the Arena Pit printed its
  * name and stayed). It is held and runs once that load has arrived and the player is in play: one held, a newer one
  * replaces it, a refused argument is never held, dbg scene the same, New Game and a game that is gone drop it. The
  * console's open (key_console) keeps the scene tick's crossing checks out of the way. */
 {
  int lines,runs,dropped;
  assert(teleport && scene);occluded=target_trace=travel_trace=0;door_duration=0;ship_available=1;roulette_fixture=0;
  AW_SceneCancelTransition();CL_ClearState();strcpy(sv.name,"seyda");sv.active=true;AW_SceneSpawn(&p);finish_signon(&p);
  p.v.movetype=MOVETYPE_WALK;p.v.health=73;cls.state=ca_connected;key_dest=key_console;
  /* in play: it runs at once, as before */
  command_args[0]="aw_teleport";command_args[1]="prisonship";command_argc=2;queued[0]=0;lines=held_lines;teleport();
  assert(!strcmp(queued,"map prison\n") && held_lines==lines);
  /* typed during that load: held, nothing loads yet */
  queued[0]=0;command_args[1]="seydaneen";teleport();assert(!queued[0] && held_lines==lines+1);
  /* an argument that could end the line is refused, not held: the held one stays */
  command_args[1]="balmora;quit";teleport();assert(!queued[0] && held_refused==1 && held_replaced==0);
  runs=held_runs;AW_SceneTick();assert(!queued[0] && held_runs==runs);          /* the load has not arrived */
  CL_ClearState();cls.signon=0;strcpy(sv.name,"prison");AW_SceneSpawn(&p);
  AW_SceneTick();assert(!queued[0] && held_runs==runs);                        /* arrived; the client not in play */
  finish_signon(&p);AW_SceneTick();assert(!strcmp(queued,"aw_teleport \"seydaneen\"\n") && held_runs==runs+1);
  queued[0]=0;AW_SceneTick();assert(!queued[0] && held_runs==runs+1);          /* once */
  /* the run itself goes the normal way: in play now, it loads */
  command_args[1]="seydaneen";teleport();assert(!strcmp(queued,"map seyda\n"));
  /* a newer one replaces the held one; dbg scene (aw_scene) is held the same way */
  queued[0]=0;command_args[1]="prisonship";teleport();assert(!queued[0] && held_lines==lines+2);
  command_args[0]="aw_scene";command_args[1]="census";scene();assert(!queued[0] && held_replaced==1);
  CL_ClearState();cls.signon=0;strcpy(sv.name,"seyda");AW_SceneSpawn(&p);finish_signon(&p);
  AW_SceneTick();assert(!strcmp(queued,"aw_scene \"census\"\n") && held_runs==runs+2);
  /* coordinates keep their words; New Game drops the held one */
  command_args[0]="aw_teleport";command_args[1]="prisonship";command_argc=2;queued[0]=0;teleport();
  assert(!strcmp(queued,"map prison\n"));
  command_argc=3;command_args[1]="-11264";command_args[2]="-71680";queued[0]=0;teleport();
  assert(!queued[0] && held_lines==lines+3);
  {int voice_cancels=scene_voice_cancels;dropped=held_dropped;AW_SceneLoadReset();scene_voice_cancels=voice_cancels;}
  assert(held_dropped==dropped+1);AW_SceneTick();assert(!queued[0] && held_runs==runs+2);
  /* a held one whose game is gone is dropped, not run */
  CL_ClearState();strcpy(sv.name,"seyda");sv.active=true;AW_SceneSpawn(&p);finish_signon(&p);p.v.health=73;
  command_argc=2;command_args[1]="prisonship";queued[0]=0;teleport();assert(!strcmp(queued,"map prison\n"));
  queued[0]=0;command_args[1]="seydaneen";teleport();assert(!queued[0] && held_lines==lines+4);
  sv.active=false;AW_SceneTick();assert(!queued[0] && held_dropped==dropped+2 && held_runs==runs+2);sv.active=true;
  AW_SceneCancelTransition();key_dest=key_game;command_argc=1;
 }
 /* DBG-TP-LORDVIVEC-69: dbg tp lordvivec, a named place that is a being (teleport-names.txt map "being", the label
  * the record id vivec_god) takes the teleport list's own row of that being (AW_TpBeingByIdGo: beside him, facing him,
  * as choosing him under Beings does), never a map load of its own; the name in any case. A being place whose id the
  * disk's list does not hold says so and goes through the one dbg tp refusal path (LF2, the box): nothing queued,
  * nothing loading, the player where he was. */
 {
  vec3_t at;int calls;
  assert(teleport);occluded=target_trace=travel_trace=0;door_duration=0;ship_available=1;roulette_fixture=0;
  AW_SceneCancelTransition();CL_ClearState();strcpy(sv.name,"seyda");sv.active=true;AW_SceneSpawn(&p);finish_signon(&p);
  strcpy(cl.levelname,"Seyda Neen");
  p.v.movetype=MOVETYPE_WALK;p.v.health=73;cls.state=ca_connected;key_dest=key_game;
  p.v.origin[0]=11;p.v.origin[1]=22;p.v.origin[2]=33;VectorCopy(p.v.origin,at);
  while(AW_SceneLoadBoxTake());
  names_fixture=1;calls=being_calls;being_asked[0]=0;
  command_args[0]="aw_teleport";command_args[1]="lordvivec";command_argc=2;queued[0]=0;teleport();
  assert(being_calls==calls+1 && !strcmp(being_asked,"vivec_god"));
  assert(!queued[0] && !AW_SceneStarting() && !AW_SceneLoadBoxTake() && VectorCompare(p.v.origin,at));
  command_args[1]="LordVivec";being_asked[0]=0;teleport();
  assert(being_calls==calls+2 && !strcmp(being_asked,"vivec_god") && !queued[0] && !AW_SceneLoadBoxTake());
  /* not in this disk's list: said, the box, nothing moved */
  command_args[1]="nobody";being_asked[0]=0;teleport();
  assert(being_calls==calls+3 && !strcmp(being_asked,"no_such_being"));
  assert(!queued[0] && !AW_SceneStarting() && VectorCompare(p.v.origin,at) && p.v.health==73);
  assert(AW_SceneLoadBoxTake()==1 && !AW_SceneLoadBoxTake());
  assert(!strcmp(AW_SceneLoadBoxText(),
                 "Map nobody (no_such_being) was not found.\nIt is not on this disk. Code LF2.\nYou are in Seyda Neen."));
  /* without the names file, the being route is never asked */
  names_fixture=0;command_args[1]="lordvivec";teleport();assert(being_calls==calls+3);
  while(AW_SceneLoadBoxTake());
  AW_SceneCancelTransition();command_argc=1;
 }
 /* SCENE-LOAD-FAIL-FALLBACK-67 / DBG-TP-NOT-FOUND-BOX-67: one catcher for every way into a place. A dbg tp refusal (a
  * name not found, a map this build leaves out, a point no map holds) leaves the player where he is and asks for the OK
  * box naming the error (LF1-LF3); the check before leaving refuses a damaged map (LF4) without loading; a load that
  * fails after leaving (a door here) goes back, and the box names the cause the load noted with "You are in <place>";
  * a way back that fails as well, and a saved game's load with no place to stay, ask for the load menu with the error
  * on its notice line; an error with no load in flight asks for nothing. */
 {
  const char *box;aw_loaderr_t e;vec3_t at;extern int (*aw_load_precheck)(const char *,aw_loaderr_t *);
  AW_SceneLoadReset();   /* no last good position or previous map from the blocks above (AW-RECOVER) */
  assert(teleport && scene);occluded=target_trace=travel_trace=0;door_duration=0;ship_available=1;roulette_fixture=0;
  aw_story.stage=AW_STAGE_RELEASED;door_wall=0;
  AW_SceneCancelTransition();CL_ClearState();strcpy(sv.name,"seyda");sv.active=true;AW_SceneSpawn(&p);finish_signon(&p);
  strcpy(cl.levelname,"Seyda Neen");
  p.v.movetype=MOVETYPE_WALK;p.v.health=73;cls.state=ca_connected;key_dest=key_game;
  p.v.origin[0]=11;p.v.origin[1]=22;p.v.origin[2]=33;VectorCopy(p.v.origin,at);
  while(AW_SceneLoadBoxTake());   /* nothing left over from the blocks above */
  /* a name not found: LF1; nothing queued, the player unchanged */
  command_args[0]="aw_teleport";command_args[1]="nowhere";command_argc=2;queued[0]=0;teleport();
  assert(!queued[0] && !AW_SceneStarting() && VectorCompare(p.v.origin,at) && p.v.health==73);
  assert(AW_SceneLoadBoxTake()==1 && !AW_SceneLoadBoxTake());
  box=AW_SceneLoadBoxText();
  assert(!strcmp(box,"Map nowhere was not found. Code LF1.\nYou are in Seyda Neen."));
  /* a map of the game this build leaves out (the ship's map not on the disk): LF2 */
  ship_available=0;command_args[1]="prisonship";queued[0]=0;teleport();
  assert(!queued[0] && AW_SceneLoadBoxTake()==1);
  assert(!strcmp(AW_SceneLoadBoxText(),"Map prison was not found.\nIt is not on this disk. Code LF2.\nYou are in Seyda Neen."));
  ship_available=1;
  /* a point no map holds: LF3 */
  command_argc=3;command_args[1]="1900000";command_args[2]="-1900000";queued[0]=0;teleport();
  assert(!queued[0] && AW_SceneLoadBoxTake()==1);
  assert(!strcmp(AW_SceneLoadBoxText(),"No map holds the point 1900000 -1900000. Code LF3.\nYou are in Seyda Neen."));
  /* the check before leaving: a map whose file ends before its lumps do (LF4), refused, nothing loads */
  aw_load_precheck=precheck_hook;command_argc=2;command_args[1]="census";queued[0]=0;teleport();
  assert(!queued[0] && !AW_SceneStarting() && AW_SceneLoadBoxTake()==1);
  box=AW_SceneLoadBoxText();
  assert(!strncmp(box,"Map census",10));
  assert(strstr(box,"was found but could not be loaded.\nBroken map file (short read). Code LF4.\nYou are in Seyda Neen."));
  aw_load_precheck=NULL;
  /* a door's load that fails after leaving (the Hunk full while the room loads): back where the door was used, the box */
  p.v.origin[0]=0;p.v.origin[1]=200;p.v.origin[2]=0;VectorCopy(p.v.origin,at);cl.viewangles[0]=0;cl.viewangles[1]=90;
  queued[0]=0;assert(AW_SceneUse() && !strcmp(queued,"map census\n") && AW_SceneStarting());
  AW_SceneMapBegin("census");assert(AW_SceneLoadInFlight());
  memset(&e,0,sizeof(e));e.kind=AW_LOADERR_MEMORY;e.need=300000;e.have=120000;strcpy(e.arena,"hunk");e.lump=-1;e.offset=-1;
  AW_SceneLoadNote(&e);
  e.kind=AW_LOADERR_BROKEN;AW_SceneLoadNote(&e);       /* the first cause counts */
  queued[0]=0;AW_SceneLoadFailed("Not enough memory for the load: hunk edicts needs 300000 bytes, 120000 free");
  assert(!strcmp(queued,"map seyda\n") && AW_SceneStarting() && !AW_SceneLoadBoxTake());   /* going back: no box yet */
  AW_SceneMapBegin("seyda");CL_ClearState();strcpy(cl.levelname,"Seyda Neen");strcpy(sv.name,"seyda");
  AW_SceneSpawn(&p);finish_signon(&p);
  assert(!AW_SceneStarting() && !AW_SceneLoadInFlight());
  assert(fabs(p.v.origin[0]-at[0])<1 && fabs(p.v.origin[1]-at[1])<1 && fabs(p.v.origin[2]-at[2])<1 && p.v.health==73);
  assert(AW_SceneLoadBoxTake()==1);
  box=AW_SceneLoadBoxText();
  /* MEMORY-EMERGENCY-PURGE-64: the maintainer's text; no purge here (the fixture sets none), the Hunk's memory anyway */
  assert(!strncmp(box,"Not enough memory to load ",26));
  assert(strstr(box," (needs 293 KiB, 118 KiB available). Code LF5.\nOK returns you to Seyda Neen, where you came in."));
  /* MEMORY-EMERGENCY-PURGE-64: the emergency purge, the one retry of the same load and its arrival; a retry that does
   * not fit either takes the way back and the box; the purge switched off, a purge with nothing to give back and the
   * Hunk's memory go to the way back at once; the test aid's shortage is tried again even with nothing given back */
  {
   extern long (*aw_scene_memory_purge)(const char *);extern int aw_scene_purge_test,aw_scene_mem_retries,aw_scene_mem_retry_loads;
   int retries=aw_scene_mem_retries,loads=aw_scene_mem_retry_loads;
   aw_scene_memory_purge=fixture_purge;
   /* 1. a room's models do not fit (the Fast RAM): the purge gives back 2 MiB, the same load once more, it arrives */
   fixture_purge_given=2048L*1024;fixture_purges=0;
   p.v.origin[0]=0;p.v.origin[1]=200;p.v.origin[2]=0;VectorCopy(p.v.origin,at);cl.viewangles[0]=0;cl.viewangles[1]=90;
   queued[0]=0;assert(AW_SceneUse() && !strcmp(queued,"map census\n") && AW_SceneStarting());
   AW_SceneMapBegin("census");
   memset(&e,0,sizeof(e));e.kind=AW_LOADERR_MEMORY;e.need=18130L*1024;e.have=14783L*1024;strcpy(e.arena,"room");
   e.lump=-1;e.offset=-1;AW_SceneLoadNote(&e);
   queued[0]=0;AW_SceneLoadFailed("Not enough memory for the load: room rifa4ef181ed needs 18565120 bytes, 15137792 free");
   assert(fixture_purges==1 && !strcmp(fixture_purge_map,"census"));   /* the purge first, for that place */
   assert(!strcmp(queued,"map census\n") && AW_SceneStarting());       /* the same load again, not the way back */
   assert(aw_scene_mem_retries==retries+1 && !AW_SceneLoadBoxTake());
   AW_SceneMapBegin("census");CL_ClearState();strcpy(cl.levelname,"Census and Excise Office");strcpy(sv.name,"census");
   AW_SceneSpawn(&p);finish_signon(&p);
   assert(!AW_SceneStarting() && !AW_SceneLoadInFlight() && !AW_SceneLoadBoxTake());   /* arrived: no box */
   assert(aw_scene_mem_retry_loads==loads+1);
   /* back to Seyda Neen for the next cases (a plain load) */
#define AT_SEYDA_DOOR() do{CL_ClearState();strcpy(cl.levelname,"Seyda Neen");strcpy(sv.name,"seyda");AW_SceneSpawn(&p); \
   finish_signon(&p);p.v.origin[0]=0;p.v.origin[1]=200;p.v.origin[2]=0;VectorCopy(p.v.origin,at);cl.viewangles[0]=0; \
   cl.viewangles[1]=90;queued[0]=0;}while(0)
   AT_SEYDA_DOOR();
   /* 2. the retry does not fit either: one purge only, then the way back and the box in his words */
   fixture_purges=0;
   assert(AW_SceneUse() && !strcmp(queued,"map census\n"));
   AW_SceneMapBegin("census");AW_SceneLoadNote(&e);
   queued[0]=0;AW_SceneLoadFailed("Not enough memory for the load: room rifa4ef181ed needs 18565120 bytes, 15137792 free");
   assert(!strcmp(queued,"map census\n") && fixture_purges==1);
   AW_SceneMapBegin("census");AW_SceneLoadNote(&e);
   queued[0]=0;AW_SceneLoadFailed("Not enough memory for the load: room rifa4ef181ed needs 18565120 bytes, 15137792 free");
   assert(fixture_purges==1 && !strcmp(queued,"map seyda\n") && !AW_SceneLoadBoxTake());   /* the way back */
   AW_SceneMapBegin("seyda");CL_ClearState();strcpy(cl.levelname,"Seyda Neen");strcpy(sv.name,"seyda");
   AW_SceneSpawn(&p);finish_signon(&p);
   assert(fabs(p.v.origin[0]-at[0])<1 && fabs(p.v.origin[1]-at[1])<1 && fabs(p.v.origin[2]-at[2])<1);   /* where he came in */
   assert(AW_SceneLoadBoxTake()==1);
   assert(!strncmp(AW_SceneLoadBoxText(),"Not enough memory to load ",26));
   assert(strstr(AW_SceneLoadBoxText()," (needs 18130 KiB, 14783 KiB available). Code LF5.\n"
                                       "OK returns you to Seyda Neen, where you came in."));
   /* 3. the purge switched off (dbg mempurge off: -1), 4. nothing given back, 5. the Hunk's memory: the way back at once */
   {
    long given[3]={-1,0,4096L*1024};const char *arena[3]={"room","room","hunk"};int k;
    for(k=0;k<3;k++){
     fixture_purge_given=given[k];fixture_purges=0;strcpy(e.arena,arena[k]);
     AT_SEYDA_DOOR();assert(AW_SceneUse() && !strcmp(queued,"map census\n"));
     AW_SceneMapBegin("census");AW_SceneLoadNote(&e);
     queued[0]=0;AW_SceneLoadFailed("Not enough memory for the load");
     assert(fixture_purges==1 && !strcmp(queued,"map seyda\n"));
     AW_SceneMapBegin("seyda");CL_ClearState();strcpy(cl.levelname,"Seyda Neen");strcpy(sv.name,"seyda");
     AW_SceneSpawn(&p);finish_signon(&p);
     assert(AW_SceneLoadBoxTake()==1 && !strncmp(AW_SceneLoadBoxText(),"Not enough memory to load ",26));
    }
   }
   /* 6. the test aid's shortage (dbg mempurge test): tried again although the purge gave nothing back */
   fixture_purge_given=0;fixture_purges=0;strcpy(e.arena,"fast");
   AT_SEYDA_DOOR();assert(AW_SceneUse() && !strcmp(queued,"map census\n"));
   AW_SceneMapBegin("census");aw_scene_purge_test=1;AW_SceneLoadNote(&e);
   queued[0]=0;AW_SceneLoadFailed("Not enough memory for the load: fast dbg mempurge test needs 65536 bytes, 0 free");
   assert(fixture_purges==1 && !strcmp(queued,"map census\n") && !aw_scene_purge_test);
   AW_SceneMapBegin("census");CL_ClearState();strcpy(cl.levelname,"Census and Excise Office");strcpy(sv.name,"census");
   AW_SceneSpawn(&p);finish_signon(&p);
   assert(!AW_SceneLoadBoxTake() && aw_scene_mem_retry_loads==loads+2);
   /* a load that fails for another reason is never tried again (no purge) */
   fixture_purges=0;AT_SEYDA_DOOR();assert(AW_SceneUse() && !strcmp(queued,"map census\n"));
   AW_SceneMapBegin("census");queued[0]=0;AW_SceneLoadFailed("map census: forced load failure (aw_load_fail_test)");
   assert(!fixture_purges && !strcmp(queued,"map seyda\n"));
   AW_SceneMapBegin("seyda");CL_ClearState();strcpy(cl.levelname,"Seyda Neen");strcpy(sv.name,"seyda");
   AW_SceneSpawn(&p);finish_signon(&p);while(AW_SceneLoadBoxTake());
   aw_scene_memory_purge=NULL;
#undef AT_SEYDA_DOOR
   /* the cases below start where the block above left the player: at the door, as after its way back */
   p.v.origin[0]=0;p.v.origin[1]=200;p.v.origin[2]=0;VectorCopy(p.v.origin,at);p.v.health=73;
  }
  /* the way back fails as well: the load menu, the error on its notice line */
  command_argc=2;command_args[0]="aw_teleport";command_args[1]="prisonship";queued[0]=0;teleport();
  assert(!strcmp(queued,"map prison\n"));
  AW_SceneMapBegin("prison");queued[0]=0;AW_SceneLoadFailed("map prison: forced load failure (aw_load_fail_test)");
  assert(!strcmp(queued,"map seyda\n"));
  AW_SceneMapBegin("seyda");AW_SceneLoadFailed("map seyda: forced load failure (aw_load_fail_test)");
  assert(!AW_SceneStarting() && !AW_SceneLoadInFlight() && AW_SceneLoadBoxTake()==2);
  assert(!strcmp(AW_SceneLoadBoxText(),"Map prison was found but could not be loaded, and the way back to seyda failed as well."
                 "\nLoad error: forced failure (dbg loadfail). Code LF9.\nLoad a saved game to go on."));
  assert(!strcmp(AW_SceneLoadNoticeText(),"LF9: map prison did not load; no way back."));
  /* a saved game's load (no scene load started it): no place to go back to; a missing file names itself (LF8) */
  sv.active=true;cls.state=ca_connected;
  AW_SceneMapBegin("balmora");AW_SceneLoadFailed("Model progs/missing.mdl not found");
  assert(AW_SceneLoadBoxTake()==2);
  assert(!strcmp(AW_SceneLoadNoticeText(),"LF8: map balmora did not load."));
  assert(strstr(AW_SceneLoadBoxText(),"A file it needs is missing (Model progs/missing.mdl not found). Code LF8."));
  /* an error with no load in flight: nothing asked for (the session ends as before) */
  AW_SceneLoadFailed("an error in play");assert(!AW_SceneLoadBoxTake() && !AW_SceneLoadInFlight());
  AW_SceneCancelTransition();command_argc=1;
 }
 /* AW-RECOVER (the maintainer, 2026-11-17: no error in play ends the game): an error in play loads the place again at
  * the last good position and the box says so; the same error within a minute of that: the newest autosave; again:
  * the previous map at its last good position; again: the load menu. A load whose way back fails takes the autosave,
  * a failing autosave (dropped, never applied later) the previous map. Every error counted, the forced ones apart. */
 {
  vec3_t at,census_at;int errors,forced;
  AW_SceneLoadReset();while(AW_SceneLoadBoxTake());
  aw_scene_autosave_load=fixture_autosave;aw_scene_save_drop=fixture_save_drop;
  occluded=target_trace=travel_trace=0;door_duration=0;ship_available=1;roulette_fixture=0;door_wall=0;
  aw_story.stage=AW_STAGE_RELEASED;realtime=1000;
  /* in play in the prison, then in seyda: the prison is the previous map */
  AW_SceneCancelTransition();CL_ClearState();strcpy(sv.name,"prison");sv.active=true;cls.state=ca_connected;key_dest=key_game;
  AW_SceneSpawn(&p);finish_signon(&p);strcpy(cl.levelname,"Prison Ship");
  p.v.movetype=MOVETYPE_WALK;p.v.health=73;p.v.origin[0]=1;p.v.origin[1]=2;p.v.origin[2]=3;
  queued[0]=0;AW_SceneTick();assert(!queued[0] && AW_SceneInPlay());
  CL_ClearState();strcpy(sv.name,"seyda");AW_SceneSpawn(&p);finish_signon(&p);strcpy(cl.levelname,"Seyda Neen");
  p.v.movetype=MOVETYPE_WALK;p.v.health=73;p.v.origin[0]=11;p.v.origin[1]=22;p.v.origin[2]=33;VectorCopy(p.v.origin,at);
  queued[0]=0;AW_SceneTick();assert(!queued[0] && AW_SceneInPlay());
  /* 1: the place again at the last good position; the box once he is there */
  errors=aw_scene_errors;forced=aw_scene_errors_forced;
  sv.active=false;queued[0]=0;   /* Host_Error has shut the server down before it calls the scene */
  AW_SceneHostError("The reliable message to the screen side overflowed (16380 bytes)");
  assert(!strcmp(queued,"map seyda\n") && AW_SceneStarting() && !AW_SceneInPlay());
  assert(aw_scene_errors==errors+1 && aw_scene_errors_forced==forced && !AW_SceneLoadBoxTake());
  sv.active=true;AW_SceneMapBegin("seyda");CL_ClearState();strcpy(cl.levelname,"Seyda Neen");strcpy(sv.name,"seyda");
  p.v.origin[0]=p.v.origin[1]=p.v.origin[2]=0;AW_SceneSpawn(&p);finish_signon(&p);
  assert(!AW_SceneStarting() && fabs(p.v.origin[0]-at[0])<1 && fabs(p.v.origin[1]-at[1])<1 && fabs(p.v.origin[2]-at[2])<1);
  assert(p.v.health==73 && AW_SceneLoadBoxTake()==1);
  assert(!strcmp(AW_SceneLoadBoxText(),"An error stopped the game in seyda; it was loaded again.\n"
                 "Error: The reliable message to the screen side overflowed (16380 bytes). Code LF9.\nYou are in Seyda Neen."));
  /* 2: the same place again within a minute: the newest autosave (aw_save.c in the game: a saved game's load) */
  realtime+=20;p.v.movetype=MOVETYPE_WALK;queued[0]=0;AW_SceneTick();assert(!queued[0]);
  sv.active=false;queued[0]=0;AW_SceneHostError("forced error in a script step (dbg hosterror script)");
  assert(fixture_autosaves==1 && !strcmp(queued,"map census\n") && !AW_SceneStarting());
  assert(aw_scene_errors==errors+1 && aw_scene_errors_forced==forced+1);
  sv.active=true;AW_SceneMapBegin("census");CL_ClearState();strcpy(cl.levelname,"Census and Excise Office");
  strcpy(sv.name,"census");p.v.origin[0]=40;p.v.origin[1]=50;p.v.origin[2]=60;AW_SceneSpawn(&p);finish_signon(&p);
  assert(AW_SceneLoadBoxTake()==1);
  assert(!strcmp(AW_SceneLoadBoxText(),"An error stopped the game in seyda again soon after.\n"
                 "Error: forced error in a script step (dbg hosterror script). Code LF9.\n"
                 "The last autosave (Autosave 2) was loaded. You are in Census and Excise Office."));
  /* 3: again within a minute, now in census: the previous map, seyda, at its last good position */
  realtime+=20;p.v.movetype=MOVETYPE_WALK;VectorCopy(p.v.origin,census_at);queued[0]=0;AW_SceneTick();assert(!queued[0]);
  sv.active=false;queued[0]=0;AW_SceneHostError("forced error in play (dbg hosterror now)");
  assert(!strcmp(queued,"map seyda\n") && AW_SceneStarting() && fixture_autosaves==1);
  sv.active=true;AW_SceneMapBegin("seyda");CL_ClearState();strcpy(cl.levelname,"Seyda Neen");strcpy(sv.name,"seyda");
  p.v.origin[0]=p.v.origin[1]=p.v.origin[2]=0;AW_SceneSpawn(&p);finish_signon(&p);
  assert(fabs(p.v.origin[0]-at[0])<1 && fabs(p.v.origin[1]-at[1])<1 && AW_SceneLoadBoxTake()==1);
  assert(!strcmp(AW_SceneLoadBoxText(),"An error stopped the game in census again soon after.\n"
                 "Error: forced error in play (dbg hosterror now). Code LF9.\n"
                 "The previous map, seyda, was loaded. You are in Seyda Neen."));
  /* 4: again within a minute: nothing left, the load menu */
  realtime+=20;p.v.movetype=MOVETYPE_WALK;queued[0]=0;AW_SceneTick();assert(!queued[0]);
  sv.active=false;queued[0]=0;AW_SceneHostError("forced error in play (dbg hosterror now)");
  assert(!queued[0] && !AW_SceneStarting() && AW_SceneLoadBoxTake()==2 && !AW_SceneInPlay());
  assert(!strncmp(AW_SceneLoadBoxText(),"An error stopped the game in seyda again soon after.\n",53));
  assert(strstr(AW_SceneLoadBoxText(),"\nLoad a saved game to go on."));
  assert(!strcmp(AW_SceneLoadNoticeText(),"LF9: an error stopped the game in seyda."));
  /* at the menus (no game in play): an error asks for nothing, as before */
  queued[0]=0;AW_SceneHostError("an error at the menus");assert(!queued[0] && !AW_SceneLoadBoxTake());
  /* a teleport's load in play that fails, its way back failing too: the autosave, whose load fails as well (dropped,
   * never applied later): the previous map, census, at its last good position */
  sv.active=true;realtime+=100;AW_SceneMapBegin("seyda");CL_ClearState();strcpy(cl.levelname,"Seyda Neen");
  strcpy(sv.name,"seyda");AW_SceneSpawn(&p);finish_signon(&p);
  p.v.movetype=MOVETYPE_WALK;p.v.health=73;p.v.origin[0]=0;p.v.origin[1]=200;p.v.origin[2]=0;
  cl.viewangles[0]=0;cl.viewangles[1]=90;queued[0]=0;AW_SceneTick();assert(!queued[0]);
  command_argc=2;command_args[0]="aw_teleport";command_args[1]="prisonship";queued[0]=0;teleport();
  assert(!strcmp(queued,"map prison\n"));
  AW_SceneMapBegin("prison");queued[0]=0;AW_SceneLoadFailed("map prison: forced load failure (aw_load_fail_test)");
  assert(!strcmp(queued,"map seyda\n"));
  AW_SceneMapBegin("seyda");queued[0]=0;AW_SceneLoadFailed("map seyda: forced load failure (aw_load_fail_test)");
  assert(fixture_autosaves==2 && !strcmp(queued,"map census\n") && !AW_SceneStarting());
  AW_SceneMapBegin("census");queued[0]=0;AW_SceneLoadFailed("map census: forced load failure (aw_load_fail_test)");
  assert(fixture_drops==1 && !strcmp(queued,"map census\n") && AW_SceneStarting());
  AW_SceneMapBegin("census");CL_ClearState();strcpy(cl.levelname,"Census and Excise Office");strcpy(sv.name,"census");
  p.v.origin[0]=p.v.origin[1]=p.v.origin[2]=0;AW_SceneSpawn(&p);finish_signon(&p);
  assert(fabs(p.v.origin[0]-census_at[0])<1 && fabs(p.v.origin[1]-census_at[1])<1 && AW_SceneLoadBoxTake()==1);
  assert(!strcmp(AW_SceneLoadBoxText(),"Map prison was found but could not be loaded, and the way back to seyda failed as well.\n"
                 "Load error: forced failure (dbg loadfail). Code LF9.\nThe last autosave did not load either.\n"
                 "The previous map, census, was loaded. You are in Census and Excise Office."));
  assert(aw_scene_errors==errors+1);   /* the forced ones apart */
  aw_scene_autosave_load=NULL;aw_scene_save_drop=NULL;AW_SceneLoadReset();while(AW_SceneLoadBoxTake());
  AW_SceneCancelTransition();command_argc=1;
 }
 /* DAGOTH-UR-CAVERN-VANISHES-72 (the maintainer's v0.0.72-dev1 game: Dagoth Ur's first form killed in the Facility
  * Cavern, then 'dbg aw hors 0' there, then dbg tp back: he greeted, was laid down and vanished). 'dbg aw hors 0' and the
  * bare 'dbg aw hors' in play run New Game's reset while the place the player stands in is still loaded; the load that
  * follows leaves that place without its unload capture (the place's actor rows and change-list rows, aw_save.c
  * AW_SaveLeave: a fight's dead of the last game got a dead row in the new game's emptied list) and without followers.
  * The new game's own places are captured on leaving as before; a reset with no place loaded (New Game from the main
  * menu) marks nothing; every arrival clears the mark. On the code before, the hors loads ran the capture. */
 {
  int leaves,taken,resets;unsigned long kept;char map[32];extern unsigned long aw_scene_last_game_leaves;
  AW_SceneLoadReset();while(AW_SceneLoadBoxTake());
  assert(teleport && hors);occluded=target_trace=travel_trace=0;door_duration=0;ship_available=1;roulette_fixture=0;
  aw_story.stage=AW_STAGE_RELEASED;door_wall=0;aw_scene_followers=fixture_followers;aw_game_reset=fixture_game_reset;
  AW_SceneCancelTransition();CL_ClearState();strcpy(sv.name,"seyda");sv.active=true;AW_SceneSpawn(&p);finish_signon(&p);
  strcpy(cl.levelname,"Seyda Neen");p.v.movetype=MOVETYPE_WALK;p.v.health=73;cls.state=ca_connected;key_dest=key_game;
  /* the control: a teleport in play captures the place it leaves and takes its followers along */
  leaves=save_leaves;taken=followers_taken;
  command_argc=2;command_args[0]="aw_teleport";command_args[1]="prisonship";queued[0]=0;teleport();
  assert(!strcmp(queued,"map prison\n") && save_leaves==leaves+1 && followers_taken==taken+1);
  CL_ClearState();strcpy(sv.name,"prison");AW_SceneSpawn(&p);finish_signon(&p);p.v.movetype=MOVETYPE_WALK;p.v.health=73;
  command_argc=2;command_args[0]="aw_debug_hors";command_args[1]="super";queued[0]=0;hors();
  assert(!strcmp(queued,"load"));
  command_args[1]="supergear";queued[0]=0;hors();assert(!strcmp(queued,"gear"));
  /* dbg aw hors 0 in play: the reset, then Seyda Neen; the prison is the last game's: not captured, nobody along */
  leaves=save_leaves;taken=followers_taken;resets=fixture_resets;kept=aw_scene_last_game_leaves;
  command_argc=2;command_args[0]="aw_debug_hors";command_args[1]="0";queued[0]=0;hors();
  assert(fixture_resets==resets+1 && !strcmp(queued,"map seyda\n"));
  assert(save_leaves==leaves && followers_taken==taken && aw_scene_last_game_leaves==kept+1);
  /* arrived: Seyda Neen is the new game's, captured when it is left */
  CL_ClearState();strcpy(sv.name,"seyda");AW_SceneSpawn(&p);finish_signon(&p);p.v.movetype=MOVETYPE_WALK;p.v.health=73;
  command_argc=2;command_args[0]="aw_teleport";command_args[1]="prisonship";queued[0]=0;teleport();
  assert(!strcmp(queued,"map prison\n") && save_leaves==leaves+1 && followers_taken==taken+1);
  CL_ClearState();strcpy(sv.name,"prison");AW_SceneSpawn(&p);finish_signon(&p);p.v.movetype=MOVETYPE_WALK;p.v.health=73;
  /* the bare dbg aw hors (the census office's exit, or Seyda Neen's centre on a disk without it): the same */
  leaves=save_leaves;taken=followers_taken;resets=fixture_resets;kept=aw_scene_last_game_leaves;
  command_argc=1;command_args[0]="aw_debug_hors";queued[0]=0;hors();
  assert(fixture_resets==resets+1 && !strncmp(queued,"map ",4) && strlen(queued)>5 && strlen(queued)<sizeof(map)+4);
  assert(save_leaves==leaves && followers_taken==taken && aw_scene_last_game_leaves==kept+1);
  strcpy(map,queued+4);map[strlen(map)-1]=0;
  CL_ClearState();strcpy(sv.name,map);AW_SceneSpawn(&p);finish_signon(&p);p.v.movetype=MOVETYPE_WALK;p.v.health=73;
  command_argc=2;command_args[0]="aw_teleport";command_args[1]="prisonship";queued[0]=0;teleport();
  assert(!strcmp(queued,"map prison\n") && save_leaves==leaves+1);
  CL_ClearState();strcpy(sv.name,"prison");AW_SceneSpawn(&p);finish_signon(&p);p.v.movetype=MOVETYPE_WALK;p.v.health=73;
  /* a reset in play whose next map comes another way (dbg restartgame, then a saved game): the arrival clears the mark */
  AW_SceneLoadReset();CL_ClearState();strcpy(sv.name,"seyda");AW_SceneSpawn(&p);finish_signon(&p);
  p.v.movetype=MOVETYPE_WALK;p.v.health=73;leaves=save_leaves;kept=aw_scene_last_game_leaves;
  command_argc=2;command_args[0]="aw_teleport";command_args[1]="prisonship";queued[0]=0;teleport();
  assert(!strcmp(queued,"map prison\n") && save_leaves==leaves+1 && aw_scene_last_game_leaves==kept);
  CL_ClearState();strcpy(sv.name,"prison");AW_SceneSpawn(&p);finish_signon(&p);p.v.movetype=MOVETYPE_WALK;p.v.health=73;
  /* a reset with no place loaded (New Game from the main menu disconnects first): nothing marked */
  sv.active=false;AW_SceneLoadReset();sv.active=true;leaves=save_leaves;
  command_argc=2;command_args[0]="aw_teleport";command_args[1]="seydaneen";queued[0]=0;teleport();
  assert(!strcmp(queued,"map seyda\n") && save_leaves==leaves+1 && aw_scene_last_game_leaves==kept);
  aw_scene_followers=NULL;aw_game_reset=NULL;AW_SceneLoadReset();while(AW_SceneLoadBoxTake());
  AW_SceneCancelTransition();command_argc=1;
 }
 /* DBG-HORS0-SCRIPTED-STATE-73 (the maintainer, 2026-12-13: 'dbg aw hors 0' is the game's own "census office cleared"
  * state): both forms make the state the one way, New Game's reset, Hors without the engine's own duties
  * (AW_CharacterHorsCensus) and the generated AW_AfterCensus, and differ only in the place: the census office's exit
  * door (this fixture's census bank has no door 119659: its fallback, Seyda Neen's centre) or Seyda Neen's centre. From
  * the main menu both take the quick start (its character only until the run in play resets it), then on arrival run
  * again in play in the form given. On the code before, 'hors 0' took the engine's preset (AW_CharacterHors, with
  * Sellus Gravius's duties) and never the script, and its arrival from the menu ran nothing. */
 {
  int presets,census,starts,resets;
  AW_SceneLoadReset();while(AW_SceneLoadBoxTake());AW_SceneCancelTransition();
  assert(hors);svs.clients[0].edict=&p;aw_game_reset=fixture_game_reset;aw_story.stage=AW_STAGE_RELEASED;
  ship_available=1;door_wall=0;
  CL_ClearState();strcpy(sv.name,"seyda");sv.active=true;AW_SceneSpawn(&p);finish_signon(&p);
  strcpy(cl.levelname,"Seyda Neen");p.v.movetype=MOVETYPE_WALK;p.v.health=73;cls.state=ca_connected;key_dest=key_game;
  presets=hors_presets;census=hors_census_presets;starts=after_census_starts;resets=fixture_resets;
  /* in play, the 0 form: the reset, the census state, then Seyda Neen's centre; nothing runs again on arrival */
  command_argc=2;command_args[0]="aw_debug_hors";command_args[1]="0";queued[0]=0;hors();
  assert(fixture_resets==resets+1 && hors_census_presets==census+1 && after_census_starts==starts+1);
  assert(hors_presets==presets && !strcmp(queued,"map seyda\n") && AW_SceneStarting());
  CL_ClearState();strcpy(sv.name,"seyda");queued[0]=0;AW_SceneSpawn(&p);finish_signon(&p);
  assert(!AW_SceneStarting() && !queued[0] && p.v.movetype==MOVETYPE_WALK);
  /* in play, the bare form: the same calls, the same count; only the place differs */
  command_argc=1;queued[0]=0;hors();
  assert(fixture_resets==resets+2 && hors_census_presets==census+2 && after_census_starts==starts+2);
  assert(hors_presets==presets && !strncmp(queued,"map ",4) && strlen(queued)>5 && strlen(queued)<sizeof(sv.name)+4);
  {char map[64];strcpy(map,queued+4);map[strlen(map)-1]=0;
   CL_ClearState();strcpy(sv.name,map);queued[0]=0;AW_SceneSpawn(&p);finish_signon(&p);}
  assert(!queued[0]);
  /* from the main menu, the 0 form: the quick start first (no reset, no state yet), then the 0 form again in play */
  sv.active=false;command_argc=2;command_args[1]="0";queued[0]=0;hors();
  assert(!strcmp(queued,"map seyda\n") && AW_SceneStarting() && fixture_resets==resets+2);
  assert(hors_census_presets==census+2 && after_census_starts==starts+2);
  CL_ClearState();strcpy(sv.name,"seyda");sv.active=true;queued[0]=0;AW_SceneSpawn(&p);finish_signon(&p);
  assert(!strcmp(queued,"aw_debug_hors 0\n"));
  presets=hors_presets;queued[0]=0;hors();
  assert(fixture_resets==resets+3 && hors_census_presets==census+3 && after_census_starts==starts+3);
  assert(hors_presets==presets && !strcmp(queued,"map seyda\n"));
  CL_ClearState();strcpy(sv.name,"seyda");queued[0]=0;AW_SceneSpawn(&p);finish_signon(&p);
  assert(!queued[0]);
  /* from the main menu, the bare form: on arrival the bare form again */
  sv.active=false;command_argc=1;queued[0]=0;hors();
  assert(!strcmp(queued,"map seyda\n") && AW_SceneStarting());
  CL_ClearState();strcpy(sv.name,"seyda");sv.active=true;queued[0]=0;AW_SceneSpawn(&p);finish_signon(&p);
  assert(!strcmp(queued,"aw_debug_hors\n"));
  /* New Game drops a pending one: the next quick start's arrival brings nothing */
  sv.active=false;command_argc=2;command_args[1]="0";queued[0]=0;hors();assert(AW_SceneStarting());
  AW_SceneLoadReset();AW_SceneCancelTransition();
  CL_ClearState();strcpy(sv.name,"seyda");sv.active=true;queued[0]=0;AW_SceneSpawn(&p);finish_signon(&p);
  assert(strcmp(queued,"aw_debug_hors 0\n"));
  aw_game_reset=NULL;AW_SceneLoadReset();while(AW_SceneLoadBoxTake());AW_SceneCancelTransition();command_argc=1;
 }
 /* DBG-AW-ENDGAME-START-72 (the maintainer, 2026-12-05: a debug character at the door of Dagoth Ur's first chamber,
  * properly equipped): 'dbg aw nerevarine' runs New Game's reset, Hors, the census office's end state, the endgame
  * script (AW_EndgameStart) and the level-30 sheet, then loads the Lower Facility at the arrival of the Facility
  * Cavern's exit door 258122, turned round to face the chamber's door. Arguments print the usage; a disk whose cavern
  * bank has no such door changes nothing; from the main menu a quick start to that place, then the command again on
  * arrival; New Game drops a pending one. On the code before, there was no such command (nerevarine stays NULL). */
 {
  int resets,scripts,sheets;float pt[3];const char *nm;
  AW_SceneLoadReset();while(AW_SceneLoadBoxTake());AW_SceneCancelTransition();
  assert(nerevarine);
  svs.clients[0].edict=&p;aw_game_reset=fixture_game_reset;aw_story.stage=AW_STAGE_RELEASED;ship_available=1;door_wall=0;
  CL_ClearState();strcpy(sv.name,"seyda");sv.active=true;AW_SceneSpawn(&p);finish_signon(&p);
  strcpy(cl.levelname,"Seyda Neen");p.v.movetype=MOVETYPE_WALK;p.v.health=73;cls.state=ca_connected;key_dest=key_game;
  /* the usage: nothing reset, nothing loaded */
  resets=fixture_resets;scripts=endgame_scripts;sheets=endgame_sheets;
  command_argc=2;command_args[0]="aw_debug_nerevarine";command_args[1]="1";queued[0]=0;nerevarine();
  assert(fixture_resets==resets && endgame_scripts==scripts && endgame_sheets==sheets && !queued[0]);
  /* a disk whose Facility Cavern bank has no door 258122: refused before anything changes */
  endgame_doors=0;command_argc=1;queued[0]=0;nerevarine();
  assert(fixture_resets==resets && endgame_scripts==scripts && endgame_sheets==sheets && !queued[0] && p.v.health==73);
  /* in play: the reset, the scripts, the sheet, then the Lower Facility (another map's bank read first, so the
   * cavern's is read again with its exit) */
  AW_SceneMapDoor(0,pt,&nm);
  endgame_doors=1;queued[0]=0;nerevarine();
  assert(fixture_resets==resets+1 && endgame_scripts==scripts+1 && endgame_sheets==sheets+1 && endgame_level==30);
  assert(!strcmp(queued,"map ri504cc05f5e\n") && AW_SceneStarting());
  CL_ClearState();strcpy(sv.name,"ri504cc05f5e");p.v.origin[0]=p.v.origin[1]=p.v.origin[2]=0;queued[0]=0;
  AW_SceneSpawn(&p);finish_signon(&p);
  assert(!AW_SceneStarting() && p.v.angles[1]==270 && p.v.health==390 && p.v.movetype==MOVETYPE_WALK);
  assert(fabs(p.v.origin[0]-32.75)<1 && fabs(p.v.origin[1]+841)<1 && strcmp(queued,"aw_debug_nerevarine\n"));
  /* from the main menu: the quick start to the same place, then the command again in play on arrival */
  sv.active=false;resets=fixture_resets;scripts=endgame_scripts;queued[0]=0;nerevarine();
  assert(!strcmp(queued,"map ri504cc05f5e\n") && AW_SceneStarting() && fixture_resets==resets && endgame_scripts==scripts);
  CL_ClearState();strcpy(sv.name,"ri504cc05f5e");sv.active=true;queued[0]=0;AW_SceneSpawn(&p);finish_signon(&p);
  assert(!strcmp(queued,"aw_debug_nerevarine\n") && p.v.angles[1]==270);
  queued[0]=0;nerevarine();
  assert(fixture_resets==resets+1 && endgame_scripts==scripts+1 && !strcmp(queued,"map ri504cc05f5e\n"));
  CL_ClearState();strcpy(sv.name,"ri504cc05f5e");queued[0]=0;AW_SceneSpawn(&p);finish_signon(&p);
  assert(p.v.angles[1]==270 && p.v.health==390 && strcmp(queued,"aw_debug_nerevarine\n"));
  /* New Game (the scene's reset module) drops a pending run from the menu: the next quick start brings nothing */
  sv.active=false;queued[0]=0;nerevarine();assert(AW_SceneStarting());
  AW_SceneLoadReset();
  command_argc=2;command_args[0]="aw_debug_hors";command_args[1]="0";queued[0]=0;hors();
  assert(!strcmp(queued,"map seyda\n"));
  CL_ClearState();strcpy(sv.name,"seyda");sv.active=true;queued[0]=0;AW_SceneSpawn(&p);finish_signon(&p);
  assert(strcmp(queued,"aw_debug_nerevarine\n"));
  aw_game_reset=NULL;endgame_doors=0;AW_SceneLoadReset();while(AW_SceneLoadBoxTake());
  AW_SceneCancelTransition();command_argc=1;
 }
 puts("scene, real client reset/signon, exact streaming view, drift policy, reverse/world crossings and explicit arrivals passed");
 return 0;
}

void AW_IntroSpawn(void){}

void AW_OpeningSpawn(void){}
int AW_SaveCapture(void){return 1;}
int AW_SaveLeave(void){save_leaves++;return 1;}
void AW_SaveSpawn(void){}
int AW_SaveHorsPreset(int gear){strcpy(queued,gear?"gear":"load");return 1;}
void AW_SaveReset(void){}

qboolean AW_MapPlace(edict_t *p,const float *xy){map_place_calls++;VectorCopy(xy,last_map_arrival);return !map_place_blocked;}
qboolean AW_MapPlaceBelow(edict_t *p,const float *point){map_place_calls++;VectorCopy(point,last_map_arrival);
 /* MOURNHOLD-BAZAAR-UNDER-WATER-67: the Bazaar scene around the asked point, and the first search's landing there as
  * the image's map_place made it (aw_spawn.c: its clear start stepped down through the street, the fall onto the water
  * surface at 0: "102 below the asked height 102") */
 if(bazaar==2){
  bz_shift[0]=point[0]-1018.26052f;bz_shift[1]=point[1]+659.99921f;bz_shift[2]=point[2]-102.572f;
  p->v.origin[0]=point[0];p->v.origin[1]=point[1];p->v.origin[2]=bz_shift[2]-p->v.mins[2]+.25f;return true;
 }
 return !map_place_blocked;}
const char *aw_map_place_failure="";
