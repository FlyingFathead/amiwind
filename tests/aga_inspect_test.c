/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "quakedef.h"
#include "aw_inspect.h"
#include "aw_combat.h"
#include "aw_actor_clip.h"
#include "aw_move.h"
#include <assert.h>
client_state_t cl;
client_static_t cls;
server_t sv;
server_static_t svs;
refdef_t r_refdef;
viddef_t vid;
keydest_t key_dest;
entity_t cl_static_entities[MAX_STATIC_ENTITIES];
entity_t cl_entities[MAX_EDICTS];
char *pr_strings;
int scr_copyeverything;
int (*aw_inspect_buttons)(int);
int (*aw_inspect_crosshair)(void);
void (*aw_inspect_reset)(void);
const char *(*aw_inspect_hint)(void);
int (*aw_inspect_strip)(char lines[][AW_INSPECT_LINE],int max,int width);
int (*aw_inspect_key)(int key);
int con_notify_quiet;
static int quiet_prints;
/* console.c: a reply asked for prints with the console stream off too (DEBUG-TEXT-STREAM-SWITCH-73) */
int con_asked_reply;static int asked_prints;
void AW_InspectOff(void);
static edict_t entities[5];
static model_t alias,world;
static struct {aliashdr_t header;maliasframedesc_t extra;mdl_t mdl;} model_cache;
static client_t local;
static eval_t ids[5],refs[5];
static int argc=2,traces,draws,characters;
static float wall=1,all;
static char *arg="on",output[4096],strings[512];
static int used=1;
static float overlay;
static void (*hud)(void),(*ent)(void);
edict_t *EDICT_NUM(int i){assert(i>=0 && i<5);return &entities[i];}
int NUM_FOR_EDICT(edict_t *e){return (int)(e-entities);}
eval_t *GetEdictFieldValue(edict_t *e,char *field){
 int n=NUM_FOR_EDICT(e);
 if(!strcmp(field,"aw_ref"))return &refs[n];
 if(!strcmp(field,"aw_source_id"))return &ids[n];
 return NULL;
}
int Cmd_Argc(void){return argc;}
char *Cmd_Argv(int i){return i?arg:"aw_debug_hud";}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
void Con_Printf(char *fmt,...){va_list args;size_t n=strlen(output);quiet_prints+=con_notify_quiet;asked_prints+=con_asked_reply>0;va_start(args,fmt);vsnprintf(output+n,sizeof(output)-n,fmt,args);va_end(args);}
void Cmd_AddCommand(char *name,void (*fn)(void)){
 if(!strcmp(name,"aw_debug_hud"))hud=fn;else if(!strcmp(name,"aw_inspect"))ent=fn;else assert(0);
}
void Cvar_SetValue(char *name,float value){if(!strcmp(name,"_aw_debug_all"))overlay=value;else assert(!strcmp(name,"_aw_debug_coords"));}
void *Cache_Check(cache_user_t *cache){return cache->data;}
float R_SpriteEntityScale(const entity_t *e){return e->aw_sprite_scale>0?e->aw_sprite_scale:1;}
int AW_DebugOverlaysEnabled(void){return overlay!=0;}
int AW_CharacterActive(void){return characters;}
int AW_ReaderActive(void){return 0;}
int AW_IntroPromptActive(void){return 0;}
int AW_WorldToSource(const char *map,const float *p,float *out){int i;if(strcmp(map,"seyda"))return 0;for(i=0;i<3;i++)out[i]=p[i]*4;return 1;}
void Draw_Fill(int x,int y,int w,int h,int color){assert(x>=0 && y>=0 && w>=0 && x+w<=vid.width && y+h<=vid.height);}
void AW_SmallString(int x,int y,const char *s){assert(x+(int)strlen(s)*4<=vid.width-8 && y+7<vid.height-22);draws++;}
trace_t SV_Move(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,int type,edict_t *pass){
 trace_t tr;memset(&tr,0,sizeof(tr));traces++;assert(type==MOVE_NOMONSTERS && pass==entities+1);
 tr.fraction=wall;tr.ent=wall<1?entities:NULL;tr.allsolid=all!=0;return tr;
}
/* DBG-FIGHT-AIMS-FROM-FILM-CAMERA-79: the player's own eye and view as aw_scene.c AW_PlayerBlowView gives them to his blow
 * (its text is checked in tests/test_melee_reach.py), and how far the eye sinks while he sneaks */
static float eye_drop;
float AW_MoveEyeDrop(const edict_t *p){assert(p==entities+1);return eye_drop;}
void AW_PlayerBlowView(edict_t *p,float drop,float *eye,float *angles){
 assert(p==entities+1);VectorCopy(cl.viewangles,angles);VectorAdd(p->v.origin,p->v.view_ofs,eye);eye[2]-=drop;
}
static int chim_hit;static float chim_fraction;
static int chim_pick(const float *start,const float *end,aw_chim_pick_t *out){
 memset(out,0,sizeof(*out));if(!chim_hit)return 0;
 out->fraction=chim_fraction;out->pid=4242;out->ref=172013;out->model=77;out->cell_x=2;out->cell_y=-10;
 out->origin[0]=-3968;out->origin[1]=3099;out->origin[2]=167;out->yaw=90;strcpy(out->name,"flora_emp_parasol_03");return 1;
}
/* CREATURE-HOSTILE-FLEES-67: an actor's own health. Entity 2 ("eloroth", row 7) may fight; entity 3 ("ordinator
 * wander", row 9, reference 201385) has a live record; an id the table does not hold is no actor. */
static aw_fighter_t fighter;static aw_actor_t record;static int fighting,has_record=1;
const aw_fighter_t *AW_CombatFighter(struct edict_s *e){return fighting && e==entities+2?&fighter:NULL;}
int AW_ActorFind(const char *id){return !strcmp(id,"eloroth")?7:!strcmp(id,"ordinator wander")?9:AW_ACTOR_NONE;}
aw_actor_t *AW_ActorGet(uint32_t reference,int row,int create){
 assert(!create);return has_record && reference==201385 && row==9?&record:NULL;
}
int AW_ActorBase(int row,aw_actor_base_t *out){
 memset(out,0,sizeof(*out));if(row!=7 && row!=9)return 0;out->health=(unsigned short)(row==7?40:120);return 1;
}
/* Strip lines from the inspect module, as aw_hud.c asks for them under the view. */
static char lines[4][AW_INSPECT_LINE];
static int strip_lines(int max,int width){int i,n=aw_inspect_strip(lines,max,width);
 for(i=0;i<n;i++)assert((int)strlen(lines[i])<=width);return n;}
static int string(char *s){int n=used;strcpy(strings+n,s);used+=(int)strlen(s)+1;return n;}
static void command(char *s){arg=s;argc=2;output[0]=0;hud();}
static void click(void){aw_inspect_buttons(0);output[0]=0;assert(aw_inspect_buttons(3)==2);}
/* GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74: the v0.0.74-dev2 play, in the order the game made it (the stats gym, dbg hud
 * on, dbg gym ring strike 8 with fists): the ring takes the button (aw_gym.c arm, at its start), then its own queued dbg
 * ready fists runs the stance request (aw_fight.c stance_ask, its frame and stance_end, each through arm and owner_now
 * with no fight and no autoheal of its own), then the ring presses the attack key and lets it go at each blow. There every
 * press was a pin (three snapshots of entity 4, 0 of 8 blows): the stance request wrote "no owner" over the ring's name.
 * Here every press reaches the hands and nothing is pinned; a fight or autoheal that starts and ends inside the ring and
 * a reset of the fights leave the ring the button; when the ring ends, a real click pins again. */
static const char ring_name[]="dbg gym ring",fight_name[]="dbg npcattack",heal_name[]="dbg autoheal";
static const char *fight_mine;
/* FIGHTALL-CORPSE-HOLDS-CROSSHAIR-74: the automated fight's pass (aw_fight.c body_in_line: a dead actor not its target) */
static edict_t *body_a,*body_b;static int passes;
static int pass_bodies(edict_t *e){passes++;return e==body_a || e==body_b;}
/* DBG-FIGHT-AIMS-FROM-FILM-CAMERA-79: under dbg cam fight the picture is drawn from a place beside the fight, 60 degrees off
 * the line between the two and 96 from its middle, looking at that middle. The fight's question is answered on the
 * player's own line: the enemy before him (entity 3, 40 ahead), not the one the camera's crosshair shows (entity 2,
 * behind the middle as the camera sees it); the HUD's pin and the orbit keep showing what is under the picture's own */
static void film_camera(void){
 int n=-1,i;float focal[3];vec3_t right,up,dir;
 static const float middle[3]={20,0,0};
 cl_entities[2].origin[0]=34.1f;cl_entities[2].origin[1]=24.4f;cl_entities[2].origin[2]=-10.3f;
 r_refdef.viewangles[PITCH]=20;r_refdef.viewangles[YAW]=60;
 AngleVectors(r_refdef.viewangles,dir,right,up);
 for(i=0;i<3;i++)r_refdef.vieworg[i]=middle[i]-96*dir[i];
 assert(AW_InspectTarget(&n,focal)==1 && n==2);
 assert(AW_InspectTargetPast(&n,focal,NULL)==1 && n==3 && focal[0]>39 && focal[0]<41);
 command("on");aw_inspect_buttons(0);click();assert(strstr(output,"entity 2"));aw_inspect_buttons(0);command("off");
 aw_inspect_buttons(0);
 /* the two changed over: the enemy under the camera's crosshair is not on his line, so no blow is his to strike */
 cl_entities[3].origin[1]=30;assert(AW_InspectTargetPast(&n,focal,NULL)==0 && n==0);
 /* his own view turned to it: his aim again, the camera as it stands */
 cl.viewangles[YAW]=36.87f;assert(AW_InspectTargetPast(&n,focal,NULL)==1 && n==3);
 cl.viewangles[YAW]=0;cl_entities[3].origin[1]=0;
 /* the eye as high as his blow's: five lower while he sneaks, under a body four high */
 eye_drop=5;assert(AW_InspectTargetPast(&n,focal,NULL)==0 && n==0);
 entities[1].v.view_ofs[2]=5;assert(AW_InspectTargetPast(&n,focal,NULL)==1 && n==3);
 entities[1].v.view_ofs[2]=eye_drop=0;
 for(i=0;i<3;i++)r_refdef.vieworg[i]=r_refdef.viewangles[i]=0;
 cl_entities[2].origin[0]=20;cl_entities[2].origin[1]=cl_entities[2].origin[2]=0;
}
static void corpse_in_front(void){
 int n=-1;float focal[3];
 /* Vivec, Black Shalk Cornerclub (v0.0.74-dev9 ladder rung 10): the dead Favel Gobor (entity 2 here, 20 ahead) lay in
  * the view in front of Urven Davor (entity 3, 40 ahead); every frame the confirmation read "crosshair on entity 4, not
  * it" and no swing came. The pick without a pass, the HUD's pin, still names the nearer one */
 assert(AW_InspectTarget(&n,focal)==1 && n==2);
 assert(AW_InspectTargetPast(&n,focal,NULL)==1 && n==2);
 /* the fight's pass: the body is looked through and the actor behind it holds the crosshair */
 body_a=entities+2;body_b=NULL;passes=0;
 assert(AW_InspectTargetPast(&n,focal,pass_bodies)==1 && n==3 && focal[0]>39 && focal[0]<41);
 assert(passes==2);                                  /* asked of the two the ray met, nothing else */
 /* a body behind the target changes nothing; two bodies and no one else: the world, no actor */
 body_a=entities+3;assert(AW_InspectTargetPast(&n,focal,pass_bodies)==1 && n==2);
 body_a=entities+2;body_b=entities+3;assert(AW_InspectTargetPast(&n,focal,pass_bodies)==0 && n==0);
 /* a wall in front still holds the line, body or not; the ray beside both asks the pass nothing (his own
  * ray: he stands 20 to the side) */
 body_b=NULL;wall=10/2048.0f;assert(AW_InspectTargetPast(&n,focal,pass_bodies)==1 && n==0);wall=1;
 entities[1].v.origin[1]=20;passes=0;assert(AW_InspectTargetPast(&n,focal,pass_bodies)==0 && n==0 && !passes);
 entities[1].v.origin[1]=0;
 /* the HUD's own pin still names the body, to search it */
 command("on");aw_inspect_buttons(0);click();assert(strstr(output,"entity 2"));aw_inspect_buttons(0);command("off");
 aw_inspect_buttons(0);
}
static void ring_strike_under_the_hud(void){
 int prior,i;
 command("on");aw_inspect_buttons(0);
 AW_InspectAttackOwn(ring_name,1);                          /* ring_start: arm() */
 for(i=0;i<4;i++)AW_InspectAttackSwap(&fight_mine,NULL);    /* dbg ready fists: stance_ask, frame, stance_end: arm() */
 prior=traces;output[0]=0;
 for(i=0;i<3;i++){assert(aw_inspect_buttons(1)==1);assert(aw_inspect_buttons(0)==0);}   /* +attack; -attack at the blow */
 assert(traces==prior && !strstr(output,"Inspect snapshot") && AW_InspectAttackOwner()==ring_name);
 assert(strstr(aw_inspect_hint(),"fight"));
 /* an automated fight and autoheal inside the ring: the newest player holds the button; each lets go of its own only */
 AW_InspectAttackSwap(&fight_mine,fight_name);assert(AW_InspectAttackOwner()==fight_name);
 AW_InspectAttackSwap(&fight_mine,heal_name);assert(AW_InspectAttackOwner()==heal_name);
 AW_InspectAttackSwap(&fight_mine,NULL);assert(AW_InspectAttackOwner()==ring_name);
 assert(aw_inspect_buttons(1)==1 && aw_inspect_buttons(0)==0 && traces==prior);
 /* the same name taken twice is held once; the reset of the fights (fight_reset) lets go of nothing of the ring's */
 AW_InspectAttackOwn(ring_name,1);AW_InspectAttackSwap(&fight_mine,NULL);assert(AW_InspectAttackOwner()==ring_name);
 /* a name never taken, let go of, changes nothing */
 AW_InspectAttackOwn(fight_name,0);assert(AW_InspectAttackOwner()==ring_name);
 /* the ring ends (ring_end: arm()): no name is left and the HUD's own click pins again */
 AW_InspectAttackOwn(ring_name,0);assert(!AW_InspectAttackOwner());
 click();assert(strstr(output,"Inspect snapshot"));
 aw_inspect_buttons(0);command("off");aw_inspect_buttons(0);
}
int main(void){
 edict_t before[5];int prior,j;
 pr_strings=strings;sv.edicts=entities;sv.num_edicts=4;sv.active=true;
 svs.clients=&local;svs.maxclients=1;local.edict=entities+1;local.edict->v.health=100;
 cls.state=ca_connected;key_dest=key_game;strcpy(sv.name,"seyda");
 alias.type=mod_alias;strcpy(alias.name,"progs/test.mdl");
 alias.mins[0]=alias.mins[1]=alias.mins[2]=-4;alias.maxs[0]=alias.maxs[1]=alias.maxs[2]=4;
 alias.cache.data=&model_cache;model_cache.header.model=(int)((byte *)&model_cache.mdl-(byte *)&model_cache);
 model_cache.mdl.numframes=2;
 for(j=0;j<3;j++){
  model_cache.mdl.scale[j]=1;model_cache.mdl.scale_origin[j]=-40;
  model_cache.header.frames[0].bboxmin.v[j]=36;model_cache.header.frames[0].bboxmax.v[j]=44;
  model_cache.extra.bboxmin.v[j]=36;model_cache.extra.bboxmax.v[j]=44;
 }
 model_cache.extra.bboxmin.v[1]=0;model_cache.extra.bboxmax.v[1]=80;
 world.type=mod_brush;strcpy(world.name,"maps/seyda.bsp");sv.models[1]=&world;sv.models[2]=&alias;
 entities[0].v.modelindex=1;entities[0].v.classname=string("worldspawn");
 entities[2].v.modelindex=entities[3].v.modelindex=2;
 entities[2].v.classname=entities[3].v.classname=string("aw_npc");
 entities[2].v.netname=string("Eloroth");ids[2].string=string("eloroth");refs[2]._float=201388;
 entities[3].v.netname=string("Ordinator");ids[3].string=string("ordinator wander");refs[3]._float=201385;
 entities[2].v.origin[0]=20;entities[3].v.origin[0]=40;
 cl.num_entities=4;cl_entities[2].model=cl_entities[3].model=&alias;
 cl_entities[2].origin[0]=20;cl_entities[3].origin[0]=40;
 vid.width=320;vid.height=200;
 AW_InspectInit();assert(hud && ent && aw_inspect_reset);
 assert(aw_inspect_buttons(3)==3 && !aw_inspect_crosshair());assert(!aw_inspect_hint() && !strip_lines(3,76) && !traces);
 aw_inspect_buttons(0);command("on");assert(aw_inspect_crosshair() && overlay==1);
 memcpy(before,entities,sizeof(before));click();assert(strstr(output,"201388") && strstr(output,"eloroth"));
 assert(!memcmp(before,entities,sizeof(before))); /* selection never changes actors */
 assert(strstr(output,"entity 2") && strstr(output,"bounds pick") && strstr(output,"80.0 0.0 0.0"));
 prior=traces;aw_inspect_buttons(3);aw_inspect_buttons(3);assert(traces==prior); /* hold selects once */
 /* INSPECT-OVER-VIEWPORT-42: the hint is one coordinate row (it fits the 42 characters right of
  * the HUD boxes, with room for the cell), the pin is packed into the strip under the view. */
 assert(aw_inspect_hint() && strlen(aw_inspect_hint())+11<=42 && strstr(aw_inspect_hint(),"right"));
 {int n=strip_lines(3,76);assert(n>=1 && n<=3 && strstr(lines[0],"entity 2") && traces==prior); /* drawing does not trace */
  n=strip_lines(1,76);assert(n==1 && strstr(lines[0],"...") && strlen(lines[0])<=76);}
 assert(quiet_prints>0); /* the pin's console rows are no notify lines over the view */
 /* the click asked for them: an asked reply, kept with the console stream off (DEBUG-TEXT-STREAM-SWITCH-73) */
 assert(asked_prints==quiet_prints && !con_asked_reply);
 /* dbg all off turns the debug HUD off (aw_hud.c); off already: nothing more */
 AW_InspectOff();assert(!aw_inspect_crosshair() && !overlay);AW_InspectOff();assert(!aw_inspect_crosshair());command("on");
 /* Off during a held click must not punch until release and a fresh press. */
 command("off");assert(aw_inspect_buttons(3)==2);aw_inspect_buttons(0);assert(aw_inspect_buttons(3)==3);
 aw_inspect_buttons(0);command("TRUE");click();command("false");assert(!aw_inspect_crosshair());
 aw_inspect_buttons(0);command("1");assert(aw_inspect_crosshair());command("0");assert(!aw_inspect_crosshair());
 command("garbage");assert(!aw_inspect_crosshair());command("on");
 /* Wall at ten units occludes both NPCs; no invented original static ref. */
 wall=10/2048.0f;click();assert(strstr(output,"entity 0") && strstr(output,"source ref: unavailable") && !strstr(output,"201388"));
 wall=1;all=1;click();assert(strstr(output,"camera inside collision"));all=0;
 /* The camera's ray controls selection (e.g. displaced third-person view). */
 r_refdef.vieworg[1]=20;click();assert(strstr(output,"no target"));
 r_refdef.vieworg[1]=0;entities[2].free=true;click();assert(strstr(output,"201385"));entities[2].free=false;
 /* A background actor's death envelope must not beat the visible standing
  * foreground actor. Client pose/frame is authoritative, not server pose. */
 alias.mins[1]=-40;alias.maxs[1]=40;
 cl_entities[3].origin[0]=12;cl_entities[3].origin[1]=12;
 click();assert(strstr(output,"201388") && !strstr(output,"201385"));
 cl_entities[3].frame=1;click();assert(strstr(output,"201385") && strstr(output,"server runtime: frame 0") && strstr(output,"server local XYZ: 40.0 0.0 0.0"));
 /* CREATURE-HOSTILE-FLEES-67: the health shown is the actor's own (its live record, else its actor table row), never
  * Quake's v.health, which the engine keeps for the player only (it read 0.0 for every living creature) */
 record.dyn_cur[0]=87.5f;record.dyn_base[0]=120;
 click();assert(strstr(output,"health 87.5 of 120 (record)") && !strstr(output,"health 0.0"));
 has_record=0;click();assert(strstr(output,"health 120.0 of 120 (actor table)"));has_record=1;
 cl_entities[3].frame=99;click();assert(strstr(output,"201388")); /* renderer falls back to frame zero */
 assert(strstr(output,"health 40.0 of 40 (actor table)"));
 fighting=1;fighter.health=12.5f;fighter.health_max=40;click();assert(strstr(output,"health 12.5 of 40 (fight)"));fighting=0;
 cl_entities[3].frame=0;cl_entities[3].origin[0]=40;cl_entities[3].origin[1]=0;
 /* No I/O or whole-model fallback when frame data is no longer resident. */
 alias.cache.data=NULL;click();assert(strstr(output,"no target"));alias.cache.data=&model_cache;
 /* Stale/disappeared client entities cannot borrow live server identities. */
 cl_entities[2].msgtime=-1;click();assert(strstr(output,"201385"));cl_entities[2].msgtime=0;
 /* Alias pitch sign and per-entity scale match the renderer. */
 entities[3].free=true;cl_entities[2].angles[PITCH]=90;r_refdef.vieworg[2]=10;
 model_cache.header.frames[0].bboxmin.v[0]=40;model_cache.header.frames[0].bboxmax.v[0]=60;
 model_cache.header.frames[0].bboxmin.v[2]=39;model_cache.header.frames[0].bboxmax.v[2]=41;
 click();assert(strstr(output,"201388"));
 cl_entities[2].angles[PITCH]=0;r_refdef.vieworg[2]=0;
 for(j=0;j<3;j++){model_cache.header.frames[0].bboxmin.v[j]=36;model_cache.header.frames[0].bboxmax.v[j]=44;}
 r_refdef.vieworg[1]=6;click();assert(strstr(output,"no target"));
 cl_entities[2].aw_sprite_scale=2;click();assert(strstr(output,"201388"));
 cl_entities[2].aw_sprite_scale=0;r_refdef.vieworg[1]=0;entities[3].free=false;
 /* Static aliases have model/position, no made-up edict/reference. */
 cl.num_statics=1;cl_static_entities[0].model=&alias;cl_static_entities[0].origin[0]=10;
 click();assert(strstr(output,"static 0") && strstr(output,"source id: unavailable"));cl.num_statics=0;
 /* Scene reset clears even a same-name/same-pointer map, holding an attack. */
 aw_inspect_reset();prior=traces;assert(aw_inspect_buttons(1)==0 && traces==prior);
 assert(!strip_lines(3,76));click();assert(strstr(output,"201388"));
 /* No selection behind menus, during character UI, or while dead. */
 key_dest=key_menu;prior=traces;click();assert(traces==prior && !aw_inspect_crosshair());key_dest=key_game;
 characters=1;click();assert(traces==prior);characters=0;
 entities[1].v.health=0;click();assert(traces==prior && !aw_inspect_crosshair());entities[1].v.health=100;
 /* Missing field and narrow HUD stay safe; full identity is in the console. */
 ids[2].string=0;refs[2]._float=0;click();assert(strstr(output,"source id: unavailable"));
 assert(strip_lines(3,36)>=1);assert(!strip_lines(3,4));
 /* INSPECT-CHIM-PLACEMENT-UNNAMED-42: a CHIM placement under the crosshair (it collides as the world)
  * is named from its placement record; a pick at another distance is the terrain, not it. */
 r_refdef.vieworg[1]=20; /* beside both actors: the ray reaches the world */
 aw_chim_pick=chim_pick;wall=100/2048.0f;chim_hit=1;chim_fraction=wall;click();
 assert(strstr(output,"CHIM placement 4242") && strstr(output,"flora_emp_parasol_03") && strstr(output,"172013 / cell 2,-10"));
 assert(!strstr(output,"worldspawn"));
 chim_fraction=wall*0.5f;click();assert(!strstr(output,"CHIM placement") && strstr(output,"worldspawn"));
 chim_hit=0;click();assert(strstr(output,"worldspawn"));aw_chim_pick=NULL;wall=1;r_refdef.vieworg[1]=0;
 /* INSPECT-NO-RIGHT-CLICK-EXIT-42: the right (Amiga K_MOUSE3) or middle button leaves inspect mode
  * like dbg hud off: pin cleared, overlays off, no block/attack leak; ignored while off. */
 command("on");click();assert(aw_inspect_key('a')==0 && aw_inspect_crosshair());
 assert(aw_inspect_key(K_MOUSE3)==1 && !aw_inspect_crosshair() && overlay==0 && !strip_lines(3,76) && !aw_inspect_hint());
 assert(aw_inspect_key(K_MOUSE3)==0);
 command("on");assert(aw_inspect_key(K_MOUSE2)==1 && !aw_inspect_crosshair());
 assert(aw_inspect_buttons(1)==0);aw_inspect_buttons(0);command("on");
 command("off");output[0]=0;ent();assert(strstr(output,"entity 2") && !aw_inspect_crosshair());
 /* DBG-NPCATTACK-NO-SWINGS-73: dbg npcattack ran with the HUD on (dbg hud on), and each of its attack presses became a
  * pin (1200 snapshots in 80 s, 0 swings). While an automated fight plays the button, its presses reach the hands with
  * the HUD on, held as they are held, and nothing is pinned; the HUD's own click comes back after it. */
 command("on");aw_inspect_buttons(0);prior=traces;output[0]=0;AW_InspectAttackSwap(&fight_mine,fight_name);
 assert(aw_inspect_buttons(1)==1 && aw_inspect_buttons(1)==1 && aw_inspect_buttons(0)==0 && aw_inspect_buttons(3)==3);
 assert(traces==prior && !strstr(output,"Inspect snapshot") && strstr(aw_inspect_hint(),"fight"));
 aw_inspect_buttons(0);AW_InspectAttackSwap(&fight_mine,NULL);click();assert(strstr(output,"Inspect snapshot"));
 assert(strstr(aw_inspect_hint(),"right"));
 /* the fight let go with the button held: no pin and no punch until a fresh press, as the HUD's own rule */
 aw_inspect_buttons(0);AW_InspectAttackSwap(&fight_mine,fight_name);aw_inspect_buttons(1);
 AW_InspectAttackSwap(&fight_mine,NULL);
 prior=traces;assert(aw_inspect_buttons(1)==0 && traces==prior);aw_inspect_buttons(0);
 /* the HUD off, a fight's button passes as before */
 command("off");AW_InspectAttackSwap(&fight_mine,fight_name);assert(aw_inspect_buttons(1)==1);
 AW_InspectAttackSwap(&fight_mine,NULL);aw_inspect_buttons(0);
 ring_strike_under_the_hud();
 corpse_in_front();
 film_camera();
 return 0;
}
