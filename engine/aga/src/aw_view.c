/* SPDX-License-Identifier: GPL-2.0-or-later
 * The player's view in the engine (aw_view.h, docs/THIRD_PERSON.md):
 * first/third person on Quake's chase camera, the held Toggle POV orbit, the
 * idle (vanity) orbit, the wheel zoom, the player's body, and the death
 * scene with the original's choices and the AmiWind quick retry.
 *
 * Quake first: chase.c's chase_active makes the client draw the player's own
 * entity (cl_main.c) and R_DrawViewModel skip the hands; Chase_Update's view
 * placement is replaced while this view owns the camera (behind the player at
 * the original's distance, pulled in front of walls by a point trace through
 * the server's world, as chase.c traces its look point). The body is a
 * client-side copy of the view entity with the player's race/sex body model
 * (tools/prepare_player_view.py) and the animation kit's groups (aw_anim.c).
 *
 * Previous methods stay: aw_view_death 0 keeps the first-person death view
 * (Quake's dead roll); aw_player_body 0 draws no body (third person is then
 * refused); chase_active set by hand still runs Chase_Update.
 *
 * Cost: one point trace per frame in third person; the body one frame step
 * per frame; the body model is loaded on first use (Mod_ForName, cache).
 */
#include "quakedef.h"
#include "aw_view.h"
#include "aw_anim.h"
#include "aw_animkit.h"
#include "aw_character.h"
#include "aw_save.h"
#include "aw_savelist.h"   /* the head of the save the death question names */
#include "aw_combat.h"
#include "aw_story.h"
#include "aw_torch.h"
#include "aw_items.h"
#include "aw_inventory.h"
#include "aw_inspect.h"
#include "aw_hand_models.h"
#include "aw_player_parts.h"
#include "aw_skel.h"
#include "aw_animpick.h"
#include "aw_move.h"       /* the sneak for the body's sneak groups (PLAYER-ANIM-GROUPS-NOT-PLAYED-66) */
#include "aw_msgbox.h"     /* the death box's button rectangles (MSGBOX-NO-CURSOR-62) */
#include "aw_screen.h"     /* the death box's part of the screen report (DBG-SCREEN-NO-DEATH-BOX-74) */
#include "aw_tryalloc.h"   /* dbg camera held's measure, allocated per call (CONFIRMED-LOOKBOOK-67) */
#include "aw_cam.h"        /* the camera shots' timeline (dbg cam pan, dbg cam track; aw_cam_rules.c) */
#include "aw_weather.h"    /* the storm and its pose's clock for the body (ACTOR-STORM-POSE-51) */
#include "aw_vanish.h"     /* dbg vanish: no body drawn, no death by dbg camera die (DBG-VANISH-72) */
#include "aw_were_view.h"  /* the werewolf's first-person view (WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69) */
#include "aw_icons.h"      /* which picture the HUD's hand-to-hand box showed in the form (dbg werewolf) */
#include "aw_look.h"       /* the player's look range, the third-person camera's (PLAYER-LOOK-RANGE-ORIGINAL-76) */
#define AW_MODELPACK_LENGTH_USED
#include "aw_blockfile.h"

extern cvar_t chase_active;
/* The hooks (defined beside their callers, NULL in fixtures without this file). */
extern int (*aw_death_input_locked)(void);
extern void (*aw_view_frame)(void);
extern int (*aw_view_camera)(void);
extern entity_t *(*aw_view_body)(entity_t *ent);
extern entity_t *(*aw_view_held)(entity_t *ent);
extern int (*aw_view_hide_hands)(void);
extern void (*aw_view_input)(int key,int down);
extern int (*aw_view_key)(int key);
extern void (*aw_view_draw)(void);
extern void (*aw_combat_scene)(void);
extern int (*aw_view_fullscreen)(void);
extern int (*aw_view_orbiting)(void);
extern void (*aw_view_turned)(void);   /* cl_parse.c: the server set the view (svc_setangle) */
extern int (*aw_hand_parts_apply)(const char *race,int female,int stance,int frame);   /* aw_hand_models.c */
extern struct model_s *(*aw_view_hand_part)(int i);                                     /* r_main.c */
int AW_ArenaActive(void);
void AW_MusicDeath(void);
void IN_AWClearButtons(void);

/* aw_view_third 1 = third person (not saved: the original starts in first person) */
static cvar_t view_cvar={"aw_view_third","0"};
static cvar_t distance_cvar={"aw_view_distance","48",true};
static cvar_t vanity_cvar={"aw_view_vanity","1",true};
/* aw_vanity_fullview 1 (default, saved): the vanity orbit shows the world alone, full screen, no HUD
 * (photo mode's view without its own notices); 0 = the orbit inside the normal HUD. */
static cvar_t fullview_cvar={"aw_vanity_fullview","1",true};
static cvar_t death_cvar={"aw_view_death","1",true};
/* DEATH-VIEW-FULL-SCREEN-79: the seconds the player lies there after the fall, the world going on, before the question
 * (0 to 10, saved; 0: at once, as the original) */
static cvar_t death_pause_cvar={"aw_death_pause","1.5",true};
/* and the death camera looks down after the falling body, so it is seen on the ground (saved; 0: it keeps the player's own
 * pitch, as the original's, and a body that falls towards it leaves the picture) */
static cvar_t death_follow_cvar={"aw_death_follow","1",true};
/* The AmiWind quick retry after a lost fight: a build-config switch (--death-retry on|off,
 * default on); an off build writes aw_death_retry 0 into default-game.cfg. */
static cvar_t retry_cvar={"aw_death_retry","1"};
static cvar_t body_cvar={"aw_player_body","1",true};
/* PLAYER-GEAR-VISUAL-59: 1 (default, saved) = the body assembled from parts by what is worn (view/parts.txt,
 * aw_player_parts.h); 0 = the baked body of the race and sex in the starting clothes (the previous method). A carried
 * torch and swimming keep their baked companions in both. */
static cvar_t parts_cvar={"aw_player_body_parts","1",true};

static aw_view_rules_t rules;
/* the image's fVanityDelay (dbg vanitycamera delay N changes rules.vanity_delay for a test, not saved) */
static float vanity_delay_setting=30;
/* dbg vanitycamera on: an orbit started by hand runs until any input, also with the automatic orbit off */
static int vanity_forced;
static aw_view_t view;
/* dbg cam orbit, pan and track (the orbit section below): the one camera owner. KIND: AW_VIEW_CAM_ORBIT, PAN,
 * TRACK or FIXED; a shot (pan, track) moves from FROM to TO and turns START_ANGLES by TURN along SHOT's timeline; the
 * NPC gallery's still camera (FIXED, AW_ViewFixedStart) holds FROM and START_ANGLES; BODY: the player's body stays drawn
 * (a shot started in third person, the camera outside it). */
static struct {
    int active,photo,edict,pending,pending_photo,anglehack,kind,body;double pending_since;
    vec3_t point,offset,origin,angles,view;float yaw,pitch,distance,rate,pending_rate,movetype,flags;
    aw_cam_shot_t shot;vec3_t from,to,start_angles,turn;
} orbit;
/* dbg cam fight (the fight section below, DBG-COMBAT-CAMERA-73): ACTIVE, PHOTO (no HUD), SIDE of the line the camera
 * stands on (aw_cam.h AW_CamFightGoal), TARGET the enemy's entity framed now (0: none), FRAMED how many enemies it took
 * in turn, FLIPS how often a wall turned it to the other side, MIN_DISTANCE the least distance asked, NOW the camera
 * easing toward its goal (PLACED once the first goal is set), PULLED_NOW: the last view was pulled in by a wall to under
 * half its distance; PULLED the seconds it has been (below 0: the wait after a flip) */
static struct {
    int active,photo,side,target,placed,pulled_now;unsigned long framed,flips;float min_distance,pulled;aw_cam_fight_t now;
} fight;
static aw_death_t death;
static int death_mouse_x=-1,death_mouse_y=-1;   /* the death box's pointer (MSGBOX-NO-CURSOR-62) */
/* DEATH-VIEW-FULL-SCREEN-79: the picture's rectangle in the last death's first frame and in the first one after it (dbg camera) */
static vrect_t death_rect[2];
static int death_over;   /* a death has ended: the next frame of a living player is the second one */
static int ready,pov_down,pov_tapped,input_seen,owned,last_view=-1,warned,death_arena,acted;
static vec3_t anchor,last_angles,death_angles;
/* VIEW-VANITY-UNDOES-SET-VIEW-67: the game turned the player since the last frame (cl_parse.c svc_setangle) */
static int view_forced;
static void view_turned(void) {view_forced=1;}
static char load_text[160]="The most recent Save Game is '%s'. \nWould you like to load it?";
static char yes_text[16]="Yes",no_text[16]="No";
static char save_label[64];
static int save_slot=-1;

/* ---- settings from the image (view/settings.txt, tools/prepare_player_view.py) ---- */
static void unescape(char *s) {
    char *o=s;
    while(*s){if(s[0]=='\\' && s[1]=='n'){*o++='\n';s+=2;}else *o++=*s++;}
    *o=0;
}
static void load_settings(void) {
    FILE *f=NULL;char line[200],*value;float v;
    AW_ViewRulesDefault(&rules);ready=1;
    if(COM_FOpenFile("view/settings.txt",&f)<0 || !f)return;
    if(!fgets(line,sizeof(line),f) || strncmp(line,"AWVS1",5)){fclose(f);return;}
    while(fgets(line,sizeof(line),f)){
        line[strcspn(line,"\r\n")]=0;
        value=strchr(line,' ');if(!value)continue;*value++=0;
        if(!strcmp(line,"fVanityDelay")){v=Q_atof(value);if(v>0 && v<=3600)rules.vanity_delay=vanity_delay_setting=v;}
        else if(!strcmp(line,"sLoadLastSaveMsg") && strlen(value)<sizeof(load_text) && strstr(value,"%s") &&
                !strchr(strstr(value,"%s")+2,'%')){strcpy(load_text,value);unescape(load_text);}
        else if(!strcmp(line,"sYes") && strlen(value)<sizeof(yes_text))strcpy(yes_text,value);
        else if(!strcmp(line,"sNo") && strlen(value)<sizeof(no_text))strcpy(no_text,value);
    }
    fclose(f);
}

static edict_t *local_player(void) {
    if(!sv.active || svs.maxclients!=1 || !svs.clients || cls.state!=ca_connected || cls.signon!=SIGNONS)return NULL;
    return svs.clients[0].edict;
}

/* ---- the body ---- */
#define BODIES 32
static struct {char race[32],path[48];int female;} bodies[BODIES];
static int body_count=-1,body_race=-2,body_female=-1,body_index=-1;
static model_t *body_model;
static model_t *held_model;
static int body_torch,body_water,torch_failed,water_failed,held_visible;
static aw_view_torch_t body_emitter;
static char held_path[64];   /* the admitted held torch alias, for its re-admission */
static double held_next;      /* AW_ViewHeldRetry's clock */
static entity_t held_body;
static aw_anim_t body_anim;
static aw_anim_play_t body_play;
static aw_anim_air_t body_air;
static aw_view_layers_t body_layers;
static entity_t body;
/* ---- the assembled body (PLAYER-GEAR-VISUAL-59, aw_player_parts.h) ----
 * The parts of what the player wears, assembled from the recipe when the race, sex, head, hair or a worn item changes
 * (the recipe is read then and let go: nothing of it stays in memory), each part one shared model drawn at the
 * body's table frame; the body entity draws the first, view_held the rest. The bones are posed once per table frame
 * for all parts (r_alias.c), the vertices per part. */
static aw_parts_body_t parts;
static model_t *part_models[AW_PARTS_MAX];
static const aw_skel_table_t *parts_table;
static aw_anim_t parts_anim;
static entity_t part_ents[AW_PARTS_MAX];
static char parts_sig[AW_PARTS_ITEMS*64+256];   /* what the parts were assembled for */
static int body_parts,parts_failed,parts_built;   /* the body is the assembled one; assembly failed (said once); count */
static double parts_ms;                          /* the last assembly's time, dbg camera */
static void body_layers_read(const char *text,int frames) {
    if(!AW_ViewLayersParse(&body_layers,text,frames))return;
    if(!AW_ViewLayersBind(&body_layers,&body_anim))memset(&body_layers,0,sizeof(body_layers));
}
static void load_bodies(void) {
    byte *raw;int mark=Hunk_LowMark();char *p,*e,race[32],path[48];int female;
    body_count=0;
    raw=COM_LoadHunkFile("view/bodies.txt");
    if(raw && !strncmp((char *)raw,"AWPB1",5)){
        for(p=(char *)raw;p && *p && body_count<BODIES;p=e){
            e=strchr(p,'\n');if(e)*e++=0;
            /* RACE<TAB>0|1<TAB>PATH (no scanf: it pulls in FPU-emulated number parsing) */
            {char *t1=strchr(p,'\t'),*t2=t1?strchr(t1+1,'\t'):NULL;size_t n;
             if(!t1 || !t2 || t2!=t1+2 || (t1[1]!='0' && t1[1]!='1'))continue;
             n=(size_t)(t1-p);if(!n || n>=sizeof(race))continue;memcpy(race,p,n);race[n]=0;
             female=t1[1]-'0';n=strcspn(t2+1,"\r\t ");if(!n || n>=sizeof(path))continue;memcpy(path,t2+1,n);path[n]=0;}
            if(!strncmp(path,"progs/body/",11) && !strstr(path,"..") && strlen(path)>15 && !strcmp(path+strlen(path)-4,".mdl")){
                strcpy(bodies[body_count].race,race);strcpy(bodies[body_count].path,path);bodies[body_count].female=female;body_count++;
            }
        }
    }
    Hunk_FreeToLowMark(mark);
}
/* ---- the assembled body's parts ---- */
/* The parts forgotten, not freed: they stay in the model cache as any model does until it needs the room (its LRU),
 * so the parts the next outfit keeps (the skin, the head, an unchanged piece) need no disk read. */
static void parts_release(void) {
    memset(part_models,0,sizeof(part_models));
}
/* 0 = no assembled body now (the baked one draws); 1 = the parts are those of what is worn; 2 = assembled again now
 * (the race, sex, head, hair or a worn item changed). */
/* ARRIVAL-LONG-FRAME-DEV6-59: an assembly loads its part models over several frames, PARTS_FRAME_BUDGET seconds of
 * loading per frame at most (at least one part), never all of them inside one frame (about 28 parts took 12-15 s of
 * the first frame after arriving); -1 while it is under way (no body drawn yet; the previous one stays until the new
 * one is complete when one was assembled before) */
#define PARTS_FRAME_BUDGET .04
/* aw_player_cache 1 (the default, id1/default-game.cfg): this way; 0 = the previous way for an A/B on the same image
 * (every part in the frame that needs the body, the parts left to the cache's LRU) */
static cvar_t player_cache_cvar={"aw_player_cache","1"};
/* NPC-WEREWOLF-NO-MODEL-66 (v0.0.68): the turned NPCs draw the werewolf body too (below): a model they draw stays pinned
 * when a set of the player's lets it go, and is released by the last one out */
static int npc_were_holds(const model_t *m);
static void part_pin(model_t *m,int on){if(m)Cache_Pin(&m->cache,(on || npc_were_holds(m)) && player_cache_cvar.value);}
/* FP-ARMS-NO-MODEL-SLOT-67 (the maintainer, 2026-11-18: swapping races and sexes unloads what was before): a part model
 * that leaves its set (the body's or the first-person arms', on a race, sex or outfit change) is released at once
 * (Mod_ReleaseAlias: its data freed, its slot in the engine's model table free for the next model), unless the other
 * set draws it. Before, the old sets were only unpinned: each kept its slot, optional models are admitted only below
 * the table's static base or into a released slot (model.c Mod_CanFindName), and after six race and sex changes in one
 * place the Khajiit's arm parts found no slot, the arms fell back to the legacy hand model and the held light was not
 * drawn. dbg race also releases both sets at the swap (AW_ViewPartsUnload). */
static unsigned long parts_released;
static void part_drop(model_t *m);
/* model.c's NL_UNREFERENCED (its loader states are private there; model.c and model.h are not changed here: their
 * bytes key the world stages): a released slot (tests/test_fp_hands_per_race.py checks the two agree) */
#define VIEW_NL_UNREFERENCED 2
/* the one place every race or sex change passes (the maintainer, 2026-11-18: dbg race, dbg set race, aw_quickchar_set,
 * the character menus, New Game, a load): the body and the arms read the race and sex each frame they are drawn;
 * a change since the last assembly releases both old sets at once (AW_ViewPartsUnload) before the new ones load */
static char parts_race_seen[64];
static int parts_female_seen=-1;
static void parts_race_check(const char *race,int female);
static aw_parts_body_t pend;
static model_t *pend_models[AW_PARTS_MAX];
static char pend_sig[sizeof(parts_sig)];
static int pend_on,pend_next,pend_count,pend_frames;
static unsigned long pend_loads;
static double pend_t;
extern unsigned long aw_file_finds;   /* aw_spike.c: files looked up by name (a part read from disk: 3 lookups) */
static int parts_in_use(const model_t *m){int i;for(i=0;i<AW_PARTS_MAX;i++)if(part_models[i]==m)return 1;return 0;}
/* ---- WEREWOLF-BODY-63 (v0.0.68): the werewolf's look ----
 * While the robe slot holds the werewolf robe (the change of form puts it there, aw_were_rules.h, whichever route ran
 * it; or dbg give werewolfrobe and wearing it), the third-person body and the first-person arms are the werewolf of the
 * recipes (aw_player_parts.h AW_PARTS_WEREWOLF_RACE: its own skeleton and table, its body as its skin, no head, hair or
 * worn item), as the original draws a werewolf (OpenMW 0.51 mwrender/npcanimation.cpp updateNpcBase 469-519 and
 * getBodyParts 1160-1195, read not copied). The race the sets are assembled for changes with the look, so the race
 * check below releases the previous set at once both ways (parts_race_check -> AW_ViewPartsUnload,
 * FP-ARMS-NO-MODEL-SLOT-67). Nothing is held: no weapon, shield or light is drawn on it (parts_draws), in either view.
 * An image without the werewolf's rows in both recipes keeps the player's own body and arms (said once): never an
 * invisible body. Asked per sex once (one read of each recipe), then a string compare a frame. */
static int were_rows=-1,were_rows_female=-1;   /* both recipes hold the werewolf for that sex: -1 not asked, 0 no, 1 yes */
static int parts_were,hparts_were;            /* the body / the arms in use are the werewolf's */
static int body_were;                         /* the body drawn last was the werewolf's (its play restarts on a change) */
static unsigned long were_looks;              /* changes of look into the werewolf (dbg werewolf) */
static int were_has_rows(int female){
    static const char *const files[2]={"view/parts.txt","view/parts_1st.txt"};
    aw_parts_body_t probe;byte *text;int mark,k,have[2];
    if(were_rows>=0 && were_rows_female==(female?1:0))return were_rows;
    for(k=0;k<2;k++){
        mark=Hunk_LowMark();text=COM_LoadHunkFile((char *)files[k]);
        have[k]=text && AW_PartsAssemble((const char *)text,com_filesize,AW_PARTS_WEREWOLF_RACE,female,NULL,NULL,NULL,0,&probe);
        Hunk_FreeToLowMark(mark);
    }
    were_rows=have[0] && have[1];were_rows_female=female?1:0;
    if(!were_rows)Con_Printf("Werewolf form: the werewolf models are not in this image (no werewolf rows in %s%s%s): "
                             "the player's own body and arms draw.\n",have[0]?"":files[0],!have[0] && !have[1]?" and ":"",
                             have[1]?"":files[1]);
    return were_rows;
}
/* 1 while the look is the werewolf's: its robe worn and the image has it */
static int were_look(int female){return AW_PartsWerewolfWorn(aw_state.inventory.equipped[AW_SLOT_ROBE]) && were_has_rows(female);}
/* WEREWOLF-RACE-SCALE-68 (v0.0.68): the werewolf drawn at the player's own race and sex's size, as the original scales
 * any character, in werewolf form too (OpenMW 0.51 mwclass/npc.cpp adjustScale 1082-1115, read not copied: the race's
 * weight on x and y, its height on z, after the pose); the werewolf's rows carry 1 (one body for every race). Read once
 * from the body recipe's race rows (one read of view/parts.txt) when the look is the werewolf's and the race or sex is
 * not the one read last; never a frame. 1 and *WEIGHT, *HEIGHT the race's; 0 none (the unit size). */
static struct {char race[AW_PARTS_RACE];int female,state;float weight,height;unsigned long reads;} were_own;
static int were_own_scale(float *weight,float *height) {
    static aw_parts_race_scale_t rows[32];   /* the recipe's race rows while they are read (off the stack) */
    const char *race;int female,mark;byte *text;
    if(!aw_character.valid || aw_character.race<0 || aw_character.race>=aw_race_count)return 0;
    race=aw_races[aw_character.race].id;female=aw_character.female?1:0;
    if(!were_own.state || were_own.female!=female || Q_strcasecmp(were_own.race,(char *)race)){
        snprintf(were_own.race,sizeof(were_own.race),"%s",race);were_own.female=female;were_own.state=-1;
        mark=Hunk_LowMark();text=COM_LoadHunkFile("view/parts.txt");
        if(text && AW_PartsRaceScaleFind(rows,AW_PartsRaceScales((const char *)text,com_filesize,rows,32),race,female,
                                         &were_own.weight,&were_own.height))were_own.state=1;
        Hunk_FreeToLowMark(mark);were_own.reads++;
        if(were_own.state<0)Con_Printf("Werewolf form: no %s row of the race %s in view/parts.txt: the werewolf is drawn "
                                       "at the unit size.\n",female?"female":"male",race);
    }
    if(were_own.state<0)return 0;
    *weight=were_own.weight;*height=were_own.height;
    return 1;
}
/* WEREWOLF-TABLES-STAY-LOADED-68 (v0.0.68): the werewolf's two animation tables (its body's and its arms', from the
 * recipes) given back when the look leaves the werewolf (AW_ViewPartsUnload, after its part models are released), and
 * loaded again by the next change's assembly (AW_SkelTableFor). Before, the table store kept both for the session after
 * the first change: their indexes (about 20 KB), the frames played and two open files. A table a loaded model still
 * points into is kept and tried again at the next change back (said). */
extern long AW_SkelTableRelease(const char *name,int (*in_use)(const aw_skel_table_t *t));   /* aw_skel_load.c */
static char were_tables[2][AW_PARTS_PATH];   /* the tables the werewolf's body [0] and arms [1] were assembled on */
static unsigned long were_tables_released,were_tables_kept;   /* given back, kept (dbg werewolf) */
/* the race the body and the arms are assembled for */
static const char *look_race(const char *race,int female){return race && were_look(female)?AW_PARTS_WEREWOLF_RACE:race;}
static int parts_ready(const char *race,int female) {
    const char *items[AW_PARTS_ITEMS],*head=NULL,*hair=NULL;char sig[sizeof(parts_sig)];
    aw_parts_body_t next;int n=0,s,i,ok,mark,were;byte *text;double t0,start;
    race=look_race(race,female);were=race && !strcmp(race,AW_PARTS_WEREWOLF_RACE);   /* WEREWOLF-BODY-63 */
    parts_race_check(race,female);
    if(!parts_cvar.value || parts_failed)return 0;
    if(aw_character.valid && !were){   /* the werewolf: no head or hair of the race (its body has its own head) */
        if(aw_character.head>=0 && aw_character.head<aw_part_count)head=aw_parts[aw_character.head].id;
        if(aw_character.hair>=0 && aw_character.hair<aw_part_count)hair=aw_parts[aw_character.hair].id;
    }
    /* what is worn: the clothing and armour slots (helmet .. robe), their ids straight from the state (asked every
     * frame: no catalogue read, which is a disk read per item); rings, amulets and belts show nothing on the
     * original body, the weapon and shield are held items (parts_draws); the werewolf wears nothing (its body is its
     * robe's part, the race's skin in its recipe) */
    for(s=AW_SLOT_HELMET;s<=AW_SLOT_ROBE && n<AW_PARTS_ITEMS && !were;s++)
        if(aw_state.inventory.equipped[s][0])items[n++]=aw_state.inventory.equipped[s];
    snprintf(sig,sizeof(sig),"%s|%d|%s|%s",race,female,head?head:"",hair?hair:"");
    for(i=0;i<n;i++){size_t used=strlen(sig);snprintf(sig+used,sizeof(sig)-used,"|%s",items[i]);}
    if(body_parts && parts.count && parts_table && !strcmp(sig,parts_sig))return 1;
    start=Sys_FloatTime();
    if(!pend_on || strcmp(sig,pend_sig)){
        /* a new assembly: the recipe read once (one file), its parts loaded over the next frames */
        mark=Hunk_LowMark();text=COM_LoadHunkFile("view/parts.txt");
        ok=text && AW_PartsAssemble((const char *)text,com_filesize,race,female,head,hair,items,n,&next);
        Hunk_FreeToLowMark(mark);
        if(!ok){
            parts_failed=1;pend_on=0;
            Con_Printf("Assembled player body unavailable (%s, %s): the baked body draws.\n",
                text?"no recipe for this race and sex":"no view/parts.txt in this image",race);
            return 0;
        }
        if(!AW_SkelTableFor(next.table)){parts_failed=1;pend_on=0;Con_Printf("Assembled player body: no table %s.\n",next.table);return 0;}
        /* an assembly left unfinished: its parts no longer kept (those the body in use draws stay pinned) */
        for(i=0;i<pend_count;i++)if(pend_models[i] && !parts_in_use(pend_models[i])){
            model_t *old=pend_models[i];
            pend_models[i]=NULL;part_pin(old,0);part_drop(old);
        }
        pend=next;strcpy(pend_sig,sig);pend_on=1;pend_next=pend_count=pend_frames=0;pend_t=0;
        pend_loads=aw_file_finds;
        memset(pend_models,0,sizeof(pend_models));
    }
    {
        const aw_skel_table_t *table=AW_SkelTableFor(pend.table);
        while(pend_next<pend.count){
            model_t *m=Mod_ForName(pend.model[pend_next],false);
            aliashdr_t *h=m && m->type==mod_alias?(aliashdr_t *)Mod_Extradata(m):NULL;
            if(!h || !h->aw_skel || (const void *)h->aw_skel_table!=(const void *)table)
                Con_Printf("Assembled player body: part %s (slot %d) not drawn: %s.\n",pend.model[pend_next],pend.slot[pend_next],
                    !m?"not in this image":!h?"not a model":"not on the body's table");
            else{
                part_pin(m,1);     /* kept from now on: no lack of room evicts it */
                pend_models[pend_count]=m;
                if(pend_count!=pend_next){strcpy(pend.model[pend_count],pend.model[pend_next]);pend.slot[pend_count]=pend.slot[pend_next];}
                pend_count++;
            }
            pend_next++;
            if(pend_next<pend.count && player_cache_cvar.value && Sys_FloatTime()-start>=PARTS_FRAME_BUDGET){
                pend_t+=Sys_FloatTime()-start;pend_frames++;
                return body_parts && parts.count && parts_table?1:-1;   /* the rest in the next frames */
            }
        }
        pend_t+=Sys_FloatTime()-start;
        t0=Sys_FloatTime()-pend_t;      /* parts_ms below: the loading time in all, over its frames */
        pend_on=0;pend_frames++;
        /* the parts of the body in use that the new one does not keep: unpinned, and released once the new set is the
         * body's (FP-ARMS-NO-MODEL-SLOT-67) */
        {
            model_t *gone[AW_PARTS_MAX];int k,g=0;
            for(i=0;i<AW_PARTS_MAX;i++)if(part_models[i]){
                int kept=0;
                for(k=0;k<pend_count;k++)if(pend_models[k]==part_models[i])kept=1;
                if(!kept){part_pin(part_models[i],0);gone[g++]=part_models[i];}
            }
            parts_table=table;
            parts_release();
            parts=pend;parts.count=s=pend_count;
            memcpy(part_models,pend_models,sizeof(part_models));
            memset(pend_models,0,sizeof(pend_models));pend_count=0;
            for(k=0;k<g;k++)part_drop(gone[k]);
        }
        Con_Printf("Assembled player body: %d parts, %lu file lookups, %.0f ms over %d frames (%lu KB kept).\n",
            s,aw_file_finds-pend_loads,pend_t*1000,pend_frames,aw_cache_pinned_bytes/1024);
    }
    mark=Hunk_LowMark();text=COM_LoadHunkFile(parts.anm);
    ok=s>0 && text && AW_AnimParse(&parts_anim,(const char *)text,parts_table->frames);
    Hunk_FreeToLowMark(mark);
    if(!ok){
        parts_release();parts.count=0;parts_failed=1;
        Con_Printf("Assembled player body unavailable (%s): the baked body draws.\n",s?"its animation layout did not load":"no part loaded");
        return 0;
    }
    strcpy(parts_sig,sig);parts_built++;parts_ms=(Sys_FloatTime()-t0)*1000;
    if(were && !parts_were)were_looks++;
    parts_were=were;
    if(were)snprintf(were_tables[0],sizeof(were_tables[0]),"%s",parts.table);   /* WEREWOLF-TABLES-STAY-LOADED-68 */
    return 2;
}
/* aw_worldui.c (INVENTORY-PREVIEW-STALE-61): 1 while a changed outfit's parts are still loading, so the inventory
 * picture waits for them instead of keeping the previous outfit */
extern int (*aw_inventory_preview_pending)(void);
static int parts_pending(void){return pend_on && parts_cvar.value && !parts_failed;}
/* EQUIP-ACTION-REGRESSION-62: the player is a beast race when the race's recipe is on the beast skeleton (the
 * builder takes the skeleton from the race's Beast flag, tools/prepare_player_parts.py race_rows): the assembled
 * body's own answer, or the one being assembled */
static int player_beast(void){return (pend_on && pend.beast) || (body_parts && parts.count && parts.beast);}
/* ---- the first-person arms from parts (PLAYER-GEAR-VISUAL-59, docs/THIRD_PERSON.md "First-person arms") ----
 * The same recipe reader on view/parts_1st.txt (tools/prepare_player_fp_parts.py): the race's arm skin and the arm
 * parts of what is worn (gloves, gauntlets, bracers, sleeves; a robe's own first-person sleeves), each one shared
 * skeletal model on the first-person table (progs/humanoid_1st.awsk: 28 frames per stance in the baked hands' frame
 * contract, already in the view's space). Assembled only when the race, sex or a worn item changes (the recipe read
 * then and let go: nothing of it kept, no catalogue read per frame); drawn as the view model at the hands' frame of
 * the stance (aw_hand_models.c), the further parts by the renderer at the same frame (r_main.c R_DrawViewModel).
 * aw_hand_parts 0 (dbg camera hands off) = the baked arms of the race and sex, the previous method; the carried torch
 * and the shield guard keep their baked arms in both. */
static cvar_t hand_parts_cvar={"aw_hand_parts","1",true};
#define HAND_PART_FRAMES 28     /* aw_hand_models.c: the hands' frame contract */
/* bare hands, then AW_HandStance's six (an older table: the first four), then the held light (v0.0.61,
 * HELD-LIGHT-OWN-MODEL-61: aw_hand_models.h AW_HAND_LIGHT_STANCE; an older table has no such frames) */
/* then the spell stance by range (v0.0.66, PLAYER-CASTING-59: aw_hand_models.h AW_HAND_SPELL_STANCE + self, touch,
 * target; an older table has no such frames: the bare hands) */
/* then a lockpick's or probe's (v0.0.73, PICKPROBE-HELD-MODEL-70: aw_hand_models.h AW_HAND_PICKPROBE_STANCE, the
 * original's pickprobe group; an older table has no such frames: the one-handed stance holds it) */
/* then, in the werewolf's table only, its sneak's two (v0.0.74, WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74:
 * aw_hand_models.h AW_HAND_WERE_SNEAK_STANCE; the player's own table and an older werewolf table have no such frames:
 * nothing is shown while sneaking, hand_were_sneak): AW_HAND_WERE_SNEAK_STANCE + AW_HAND_WERE_SNEAK_STANCES */
#define HAND_PART_STANCES 14
#define HAND_PART_MELEE 4       /* the stances every table has */
static aw_parts_body_t hparts;
static model_t *hpart_models[AW_PARTS_MAX];
static const aw_skel_table_t *hparts_table;
static char hparts_sig[sizeof(parts_sig)];
static int hparts_failed,hparts_built,hparts_shown,hparts_frame;
static double hparts_ms;
/* FP-ARMS-NO-MODEL-SLOT-67: the race, sex and outfit whose arm parts all found no model slot: the baked arms draw for
 * it, and the parts are tried again at the next change (before, hparts_failed held them off for the session) */
static char hparts_noslot_sig[sizeof(parts_sig)];
static int hparts_in_use(const model_t *m){int i;for(i=0;i<AW_PARTS_MAX;i++)if(hpart_models[i]==m)return 1;return 0;}
static int pend_in_use(const model_t *m){int i;for(i=0;i<pend_count;i++)if(pend_models[i]==m)return 1;return 0;}
/* M, a part model that left its set: released now unless a set still draws it (FP-ARMS-NO-MODEL-SLOT-67) */
static void part_drop(model_t *m) {
    if(!m || m->type!=mod_alias || m->needload==VIEW_NL_UNREFERENCED || strncmp(m->name,"progs/parts/",12) ||
       parts_in_use(m) || hparts_in_use(m) || pend_in_use(m) || npc_were_holds(m))return;
    part_pin(m,0);Mod_ReleaseAlias(m);parts_released++;
}
static model_t *hold_models[AW_PARTS_MAX];   /* the arms' set being replaced (hand_parts_ready) */
static void hparts_drop_old(void) {
    int i;
    for(i=0;i<AW_PARTS_MAX;i++){model_t *m=hold_models[i];hold_models[i]=NULL;part_drop(m);}
}
extern int mod_numknown;   /* model.c: the slots of the loaded-model table (ENGINE-MODEL-TABLE-58) */
/* the model table's slots in use (not released) and how many of them are the player's part models (progs/parts/) */
static int model_slots_in_use(int *part_slots) {
    int i,used=0,parts_n=0;
    for(i=0;i<mod_numknown;i++){
        model_t *m=Mod_Known(i);
        if(m->needload==VIEW_NL_UNREFERENCED)continue;
        used++;if(!strncmp(m->name,"progs/parts/",12))parts_n++;
    }
    if(part_slots)*part_slots=parts_n;
    return used;
}
/* WEREWOLF-TABLES-STAY-LOADED-68: 1 while a loaded model points into T (its header in memory: a model released or
 * pushed out of the cache points nowhere; the cache's order is not touched) */
static int table_in_use(const aw_skel_table_t *t) {
    int i;
    for(i=0;i<mod_numknown;i++){
        model_t *m=Mod_Known(i);const aliashdr_t *h;
        if(m->type!=mod_alias || m->needload==VIEW_NL_UNREFERENCED || !(h=(const aliashdr_t *)m->cache.data) || !h->aw_skel)
            continue;
        if((const void *)h->aw_skel_table==(const void *)t)return 1;
    }
    return 0;
}
static int npc_were_holds_table(const char *name);
static void were_tables_release(void) {
    int k,let=0;long given;unsigned long bytes=0;
    for(k=0;k<2;k++){
        if(!were_tables[k][0])continue;
        /* NPC-WEREWOLF-NO-MODEL-66: turned NPCs still draw on it: theirs now, given back by the last of them */
        if(npc_were_holds_table(were_tables[k])){were_tables[k][0]=0;continue;}
        if((given=AW_SkelTableRelease(were_tables[k],table_in_use))<0){
            were_tables_kept++;
            Con_Printf("Werewolf form: its table %s kept: a loaded model still uses it (tried again at the next change "
                       "back).\n",were_tables[k]);
            continue;
        }
        if(given>0){let++;bytes+=(unsigned long)given;were_tables_released++;}
        were_tables[k][0]=0;
    }
    if(let)Con_Printf("Werewolf tables let go: %d (%lu KB of index and frames read); loaded again at the next change.\n",
                      let,bytes/1024);
}
/* ---- NPC-WEREWOLF-NO-MODEL-66 (v0.0.68): the NPCs a script turned, drawn with the player's werewolf set ----
 * The original draws a turned NPC as it draws the player in werewolf form (OpenMW 0.51 mwrender/npcanimation.cpp
 * updateNpcBase 469-531 and getBodyParts 1160-1195 for any NPC, mwmechanics/mechanicsmanagerimp.cpp setWerewolf
 * 1880-1908 for any actor; read, not copied): on the werewolf's skeleton with its animation, its skin as the body,
 * nothing held. So a turned NPC (aw_mwhost.c were_npc: a script's BecomeWerewolf on it) is drawn with the werewolf body
 * of the body recipe's werewolf row (the male row: both rows name the same skin) on its table: ONE model and ONE table
 * for all of them and the player. At each server send aw_animkit.c AW_AnimPickPreSend names the turned NPCs on the map
 * (AW_ViewWereNpcSend) and picks their frames on that table; the renderer draws the werewolf body for exactly the
 * entities named at the last send (aw_npc_lod.c AW_NpcLodModel through aw_npc_were_model, a render-only swap:
 * collision, scripts and the entity's own model stay; a frame is on the table only while it is drawn on it). The set
 * comes in with the first turned NPC on the map (one recipe read, one model lookup) and goes when none is, unless the
 * player draws it: one count of who draws the werewolf set (the player's body and arms, the turned NPCs), and the
 * last one out releases it (part_pin, part_drop and were_tables_release ask npc_were_holds*). A death keeps the form
 * (its reference stays turned: the werewolf's death group, then its last frame), as the original. */
#define WERE_NPC_BYTES ((MAX_EDICTS+7)/8)
static struct {
    model_t *model;                    /* the werewolf body the turned NPCs draw (the player's werewolf body part) */
    const aw_skel_table_t *table;      /* its table */
    char table_name[AW_PARTS_PATH];    /* held for them: given back by the last one out (unless the player holds it) */
    unsigned char drawn[WERE_NPC_BYTES];   /* the entities drawn as the werewolf at the last send, by number */
    int count,seen,seen_now;           /* drawn at the last send; turned NPCs on the map at the last send and this one */
    int failed;                        /* not in this image or no model slot: said once, asked again at the next map */
    unsigned long loads,releases,kept; /* dbg werewolf */
} npc_were;
/* WEREWOLF-RACE-SCALE-68 (v0.0.68): each turned NPC drawn at its own race's size, as the original scales any character
 * by its record's race and sex, whatever its form (OpenMW 0.51 mwclass/npc.cpp adjustScale 1082-1115, read not copied:
 * the weight on x and y, the height on z); the werewolf body is built at the unit size. The recipe's race rows are kept
 * from the set's one read of view/parts.txt (AW_ViewWereNpcTable; at most WERE_RACES, about 1 KB); each NPC's race and
 * sex is asked of the script host once while it is drawn as the werewolf (aw_view_were_race, aw_mwhost.c: its record's
 * row, kept there per record), at most WERE_RACE_ASKS new ones a send, so a crowd turned at once is spread over a few
 * frames (drawn at the unit size until then); an entity no send names any more is forgotten (about 1 KB for
 * WERE_SCALES). A NULL hook (the native tests without a host) or an unknown race: the unit size. */
#define WERE_RACES 32
#define WERE_SCALES 64
#define WERE_RACE_ASKS 4
int (*aw_view_were_race)(int entity,char *race,int capacity,int *female);
static aw_parts_race_scale_t npc_were_races[WERE_RACES];static int npc_were_race_count;
static struct {int entity,seen;float weight,height;} npc_were_scales[WERE_SCALES];
static int npc_were_scale_count,npc_were_asks;static unsigned long npc_were_scale_asks,npc_were_scale_unknown;
static int npc_were_scale_index(int entity) {
    int i;for(i=0;i<npc_were_scale_count;i++)if(npc_were_scales[i].entity==entity)return i;
    return -1;
}
/* a send names ENTITY drawn as the werewolf: its race's size kept, or asked now (at most WERE_RACE_ASKS a send) */
static void npc_were_scale_named(int entity) {
    char race[AW_PARTS_RACE];int i=npc_were_scale_index(entity),female=0;float w=1,h=1;
    if(i>=0){npc_were_scales[i].seen=1;return;}
    if(npc_were_scale_count>=WERE_SCALES || npc_were_asks>=WERE_RACE_ASKS)return;
    npc_were_asks++;npc_were_scale_asks++;
    if(!aw_view_were_race || !aw_view_were_race(entity,race,sizeof(race),&female) ||
       !AW_PartsRaceScaleFind(npc_were_races,npc_were_race_count,race,female,&w,&h)){w=h=1;npc_were_scale_unknown++;}
    i=npc_were_scale_count++;
    npc_were_scales[i].entity=entity;npc_were_scales[i].seen=1;npc_were_scales[i].weight=w;npc_were_scales[i].height=h;
}
/* a send's end: the entities it did not name forgotten, the asks of the next send counted afresh */
static void npc_were_scale_sweep(void) {
    int i,k=0;
    for(i=0;i<npc_were_scale_count;i++)
        if(npc_were_scales[i].seen){npc_were_scales[i].seen=0;npc_were_scales[k++]=npc_were_scales[i];}
    npc_were_scale_count=k;npc_were_asks=0;
}
/* aw_npc_lod.c (aw_npc_were_scale): the weight and height ENTITY's werewolf body is drawn at; 0 none known yet */
static int npc_were_scale(int entity,float *weight,float *height) {
    int i=npc_were_scale_index(entity);
    if(i<0)return 0;
    *weight=npc_were_scales[i].weight;*height=npc_were_scales[i].height;
    return 1;
}
static int npc_were_holds(const model_t *m){return m && m==npc_were.model;}
static int npc_were_holds_table(const char *name){return name && npc_were.table_name[0] && !strcmp(name,npc_were.table_name);}
/* the set let go: the model released unless the player's sets draw it, the table given back unless his look holds it */
static void npc_were_release(void) {
    model_t *m=npc_were.model;long given;
    npc_were.model=NULL;npc_were.table=NULL;
    if(m && !parts_in_use(m) && !hparts_in_use(m) && !pend_in_use(m))part_pin(m,0);
    part_drop(m);
    if(npc_were.table_name[0] && strcmp(npc_were.table_name,were_tables[0]) && strcmp(npc_were.table_name,were_tables[1])){
        if((given=AW_SkelTableRelease(npc_were.table_name,table_in_use))<0){
            npc_were.kept++;
            Con_Printf("Werewolf NPCs: the table %s kept: a loaded model still uses it.\n",npc_were.table_name);
        }
    }
    if(m)npc_were.releases++;
    npc_were.table_name[0]=0;
    npc_were_race_count=npc_were_scale_count=npc_were_asks=0;   /* WEREWOLF-RACE-SCALE-68: read again with the set */
}
/* ANIM-ALL-CHARACTERS-57 (aw_animkit.c dbg animkit modes): the table of the player's third-person body and of the
 * first-person hands as loaded now; NULL while none is */
const aw_skel_table_t *AW_ViewBodyTable(void);
const aw_skel_table_t *AW_ViewHandsTable(void);
const aw_skel_table_t *AW_ViewBodyTable(void) {return body_parts && parts.count?parts_table:NULL;}
const aw_skel_table_t *AW_ViewHandsTable(void) {return hparts.count?hparts_table:NULL;}
/* aw_animkit.c AW_AnimPickPreSend: the werewolf's table for the turned NPCs' frames, the set loaded at the first one on
 * the map; NULL: not in this image (said once) */
const aw_skel_table_t *AW_ViewWereNpcTable(void);
void AW_ViewWereNpcSend(int what,int entity);
const aw_skel_table_t *AW_ViewWereNpcTable(void) {
    aw_parts_body_t row;byte *text;int mark,ok;model_t *m;const aliashdr_t *h;const aw_skel_table_t *t=NULL;
    unsigned long finds=aw_file_finds;
    if(npc_were.model && npc_were.table)return npc_were.table;
    if(npc_were.failed)return NULL;
    mark=Hunk_LowMark();text=COM_LoadHunkFile("view/parts.txt");
    ok=text && AW_PartsAssemble((const char *)text,com_filesize,AW_PARTS_WEREWOLF_RACE,0,NULL,NULL,NULL,0,&row) &&
       row.count==1;
    /* WEREWOLF-RACE-SCALE-68: the races' sizes from the same read */
    npc_were_race_count=ok?AW_PartsRaceScales((const char *)text,com_filesize,npc_were_races,WERE_RACES):0;
    npc_were_scale_count=npc_were_asks=0;
    Hunk_FreeToLowMark(mark);
    if(!ok || !(t=AW_SkelTableFor(row.table))){
        npc_were.failed=1;
        Con_Printf("Werewolf NPCs: %s: the turned NPCs keep their own bodies.\n",!text?"no view/parts.txt in this image":
                   !ok?"no werewolf row of one part in view/parts.txt":"no werewolf table");
        return NULL;
    }
    snprintf(npc_were.table_name,sizeof(npc_were.table_name),"%s",row.table);
    m=Mod_CanFindName(row.model[0])?Mod_ForName(row.model[0],false):NULL;
    h=m && m->type==mod_alias?(const aliashdr_t *)Mod_Extradata(m):NULL;
    if(!h || !h->aw_skel || (const void *)h->aw_skel_table!=(const void *)t){
        npc_were.failed=1;
        Con_Printf("Werewolf NPCs: the werewolf body %s not drawn (%s): the turned NPCs keep their own bodies.\n",
                   row.model[0],!m?"no model slot or not in this image":!h?"not a model":"not on the werewolf's table");
        npc_were_release();
        return NULL;
    }
    part_pin(m,1);
    npc_were.model=m;npc_were.table=t;npc_were.loads++;
    Con_Printf("Werewolf NPCs: the werewolf set in for the turned NPCs (%s on %s, %lu file lookups, %lu KB pinned).\n",
               m->name,row.table,aw_file_finds-finds,aw_cache_pinned_bytes/1024);
    return t;
}
/* aw_animkit.c AW_AnimPickPreSend: WHAT 0 a send begins; 1 turned NPC ENTITY is on the map (the set held while one is);
 * 2 it is drawn as the werewolf (its frame on the table); 3 the send ends: the set let go when no turned NPC is on the
 * map (the player's sets keep what they draw) */
void AW_ViewWereNpcSend(int what,int entity) {
    if(what==0){
        if(npc_were.count)memset(npc_were.drawn,0,sizeof(npc_were.drawn));
        npc_were.count=npc_were.seen_now=0;
    }else if(what==1)npc_were.seen_now++;
    else if(what==2){
        if(entity>0 && entity<MAX_EDICTS && npc_were.model && !(npc_were.drawn[entity>>3]&(1<<(entity&7)))){
            npc_were.drawn[entity>>3]|=(unsigned char)(1<<(entity&7));npc_were.count++;
            npc_were_scale_named(entity);   /* WEREWOLF-RACE-SCALE-68: at its race's size */
        }
    }else{
        npc_were.seen=npc_were.seen_now;
        npc_were_scale_sweep();
        if(!npc_were.seen && (npc_were.model || npc_were.table_name[0]))npc_were_release();
    }
}
/* aw_npc_lod.c (aw_npc_were_model): the model ENTITY is drawn with: the werewolf body when it was named at the last
 * send, else NULL (its own) */
static model_t *npc_were_model(int entity) {
    if(!npc_were.count || entity<=0 || entity>=MAX_EDICTS || !(npc_were.drawn[entity>>3]&(1<<(entity&7))))return NULL;
    return npc_were.model;
}
/* WEREWOLF-BODY-63 (v0.0.68): once a frame (AW_ViewFrame), the look the player has now against the sets in memory,
 * whether or not the body or the arms are drawn this frame, so every change of form, by whichever route (dbg werewolf,
 * a script's BecomeWerewolf or UndoWerewolf, the console's, the robe worn or taken off by hand), lets the previous set
 * go at the next frame. Before, only a frame that drew the assembled body or the arms from parts asked: with a torch
 * carried (its baked body and arms) the werewolf's set stayed pinned after the robe came off by hand until the torch
 * went. Before a character exists the body and the arms ask with their own defaults; nothing is asked here then. */
static void were_look_frame(void) {
    int female=aw_character.valid && aw_character.female?1:0;
    if(!aw_character.valid || aw_character.race<0 || aw_character.race>=aw_race_count)return;
    parts_race_check(look_race(aw_races[aw_character.race].id,female),female);
}
/* ---- VIEW-FIRST-PERSON-OWN-BODY-SHOWN-72 (v0.0.72): the first-person arms kept through every map change ----
 * The race's own arms and every worn piece they show (gloves, gauntlets, bracers, the sleeves of a shirt, robe or
 * cuirass: the set hand_parts_ready assembles from view/parts_1st.txt) are the player's for as long as the race, the
 * form and what is worn on the arms stay the same; a map change or a view switch never changes them. A new map's flush
 * (host.c Host_ClearMemory -> model.c Mod_ClearAll) marks every model slot handed back, its name kept (and its data
 * only while pinned, as the arms' parts are: the area's own models are freed there, AREA-CHANGE-MEMORY-64); once
 * the session has loaded as many models as the table's static base (256), model.c Mod_FindName gives every new name
 * the first handed-back slot and frees its data. Since the arms came from parts (3ee42e944, v0.0.59-dev5) they kept
 * their slot pointers through the flush without claiming them again (AW_ViewSceneSpawn lets the body's parts go, not
 * the arms'): after a map change and a full table, a later model (the body's own parts looked up again for the third
 * person or the vanity orbit, an NPC's part) took an arm slot, first person drew that model at the arms' frame in the
 * view (a block of a body at a fixed place on screen) and the weapon rode the arms' bone with no arms, until a race
 * change assembled them again (AW_ViewPartsUnload). Now sv_main.c SV_SpawnServer claims them again right after the
 * flush (AW_ViewPartsKeep: Mod_ForName on each part's own name finds its own slot, its data still in memory: no disk
 * read; a part whose data went is read again there, inside the load), and every frame that draws them asks each held
 * slot by name first (hparts_hold): a slot that no longer holds its part is let go of (never released or unpinned: it
 * is another model's now) and the set is assembled again by name. */
static unsigned long hparts_keeps,hparts_kept,hparts_lost;   /* map flushes kept through, parts claimed, parts lost */
/* 1 while held part I is still that part in its slot: its own name, an alias model, not handed back */
static int hpart_holds(int i) {
    const model_t *m=hpart_models[i];
    return m && m->type==mod_alias && m->needload!=VIEW_NL_UNREFERENCED && !strcmp(m->name,hparts.model[i]);
}
/* the held set before it is drawn: 1 = every part in its own slot; 0 = a part lost (let go of; assembled again) */
static int hparts_hold(void) {
    int i,lost=0;
    for(i=0;i<hparts.count;i++){
        if(hpart_holds(i))continue;
        if(hpart_models[i])Con_Printf("First-person arms: part %s no longer in its model slot (%s): assembled again.\n",
            hparts.model[i],hpart_models[i]->needload==VIEW_NL_UNREFERENCED?"handed back":hpart_models[i]->name);
        hpart_models[i]=NULL;lost++;
    }
    if(lost){hparts_lost+=(unsigned long)lost;hparts_sig[0]=0;}
    return !lost;
}
/* the held set is the one for SIG (race, sex and what is worn on the arms) and every part is in its own slot */
static int hparts_current(const char *sig) {
    return hparts.count && hparts_table && !strcmp(sig,hparts_sig) && hparts_hold();
}
/* sv_main.c SV_SpawnServer, right after Host_ClearMemory: the held arms claim their slots again before the new map
 * loads a model (declared there, not in a header a world stage keys) */
void AW_ViewPartsKeep(void);
void AW_ViewPartsKeep(void) {
    int i,kept=0,lost=0;
    if(!hparts.count || !hparts_table)return;
    for(i=0;i<hparts.count;i++){
        model_t *m=hpart_models[i],*again;const aliashdr_t *h;
        if(!m)continue;
        if(m->type!=mod_alias || strcmp(m->name,hparts.model[i])){hpart_models[i]=NULL;lost++;continue;}  /* not ours */
        again=Mod_ForName(hparts.model[i],false);   /* its own slot by its name: present again (no read while in memory) */
        h=again && again->type==mod_alias?(const aliashdr_t *)Mod_Extradata(again):NULL;
        if(!h || !h->aw_skel || (const void *)h->aw_skel_table!=(const void *)hparts_table){hpart_models[i]=NULL;lost++;continue;}
        part_pin(again,1);   /* kept as before; a part read again here is pinned again */
        hpart_models[i]=again;kept++;
    }
    hparts_keeps++;hparts_kept+=(unsigned long)kept;
    if(lost){hparts_lost+=(unsigned long)lost;hparts_sig[0]=0;}   /* assembled again by name at the next drawn frame */
}
/* 0 = no arms from parts now (the baked arms draw); 1 = the parts are those of what is worn; 2 = assembled now */
static int hand_parts_ready(const char *race,int female) {
    const char *items[AW_PARTS_ITEMS];char sig[sizeof(hparts_sig)];aw_parts_body_t next;int n=0,s,i,ok,mark,noslot=0,were;
    byte *text;double t0;
    race=look_race(race,female);were=race && !strcmp(race,AW_PARTS_WEREWOLF_RACE);   /* WEREWOLF-BODY-63 */
    parts_race_check(race,female);
    if(!hand_parts_cvar.value || hparts_failed || !race)return 0;
    /* what is worn, as the body asks it (parts_ready): ids straight from the state, a string compare per frame; the
     * werewolf's arms wear nothing */
    for(s=AW_SLOT_HELMET;s<=AW_SLOT_ROBE && n<AW_PARTS_ITEMS && !were;s++)
        if(aw_state.inventory.equipped[s][0])items[n++]=aw_state.inventory.equipped[s];
    snprintf(sig,sizeof(sig),"%s|%d",race,female);
    for(i=0;i<n;i++){size_t used=strlen(sig);snprintf(sig+used,sizeof(sig)-used,"|%s",items[i]);}
    /* VIEW-FIRST-PERSON-OWN-BODY-SHOWN-72: the same set, every part still in its own slot (else assembled again) */
    if(hparts_current(sig))return 1;
    if(hparts_noslot_sig[0] && !strcmp(sig,hparts_noslot_sig))return 0;
    t0=Sys_FloatTime();
    mark=Hunk_LowMark();text=COM_LoadHunkFile("view/parts_1st.txt");
    ok=text && AW_PartsAssemble((const char *)text,com_filesize,race,female,NULL,NULL,items,n,&next);
    Hunk_FreeToLowMark(mark);
    /* ARRIVAL-LONG-FRAME-DEV6-59: the arms' parts are kept (pinned) while worn; the old set back to the LRU (a part
     * the new set keeps is pinned again below, still in memory: no disk read) */
    /* the set in use: unpinned; released below once the new set is loaded (those it keeps stay: no disk read); a slot
     * another model has taken is let go of untouched (VIEW-FIRST-PERSON-OWN-BODY-SHOWN-72) */
    for(i=0;i<hparts.count;i++)if(hpart_models[i] && strcmp(hpart_models[i]->name,hparts.model[i]))hpart_models[i]=NULL;
    memcpy(hold_models,hpart_models,sizeof(hold_models));
    for(i=0;i<AW_PARTS_MAX;i++)if(hpart_models[i] && !parts_in_use(hpart_models[i]))part_pin(hpart_models[i],0);
    hparts.count=0;memset(hpart_models,0,sizeof(hpart_models));
    if(!ok){
        hparts_drop_old();
        hparts_failed=1;
        Con_Printf("First-person arms from parts unavailable (%s, %s): the baked arms draw.\n",
            text?"no recipe for this race and sex":"no view/parts_1st.txt in this image",race);
        return 0;
    }
    if(!(hparts_table=AW_SkelTableFor(next.table)) || hparts_table->frames<HAND_PART_FRAMES*HAND_PART_MELEE){
        hparts_drop_old();
        hparts_failed=1;Con_Printf("First-person arms from parts: no usable table %s: the baked arms draw.\n",next.table);
        return 0;
    }
    hparts=next;
    for(i=0,s=0;i<next.count;i++){
        model_t *m;aliashdr_t *h;
        if(!Mod_CanFindName(next.model[i])){
            noslot++;
            Con_Printf("First-person arms from parts: no model slot for %s (slot %d).\n",next.model[i],next.slot[i]);
            continue;
        }
        m=Mod_ForName(next.model[i],false);
        h=m && m->type==mod_alias?(aliashdr_t *)Mod_Extradata(m):NULL;
        if(!h || !h->aw_skel || (const void *)h->aw_skel_table!=(const void *)hparts_table){
            Con_Printf("First-person arms from parts: part %s (slot %d) not drawn: %s.\n",next.model[i],next.slot[i],
                !m?"not in this image":!h?"not a model":"not on the first-person table");
            continue;
        }
        part_pin(m,1);
        hpart_models[s]=m;strcpy(hparts.model[s],next.model[i]);hparts.slot[s]=next.slot[i];s++;
    }
    hparts.count=s;
    hparts_drop_old();
    if(!s){
        /* every part refused a slot: this outfit only (tried again at the next change); any other cause: the session */
        if(noslot==next.count)strcpy(hparts_noslot_sig,sig);else hparts_failed=1;
        Con_Printf("First-person arms from parts: no part loaded%s: the baked arms draw.\n",
            noslot==next.count?" (no model slot; tried again at the next change)":"");
        return 0;
    }
    hparts_noslot_sig[0]=0;
    strcpy(hparts_sig,sig);hparts_built++;hparts_ms=(Sys_FloatTime()-t0)*1000;hparts_were=were;
    if(were)snprintf(were_tables[1],sizeof(were_tables[1]),"%s",hparts.table);   /* WEREWOLF-TABLES-STAY-LOADED-68 */
    Con_Printf("First-person arms from parts: %d parts in %.0f ms (%lu KB kept).\n",s,hparts_ms,aw_cache_pinned_bytes/1024);
    return 2;
}
/* aw_hand_models.c (aw_hand_parts_apply): the view model becomes the first part at the hands' FRAME (0..27) of
 * STANCE (0 bare hands, 1 one-handed, 2 two-handed close, 3 two-handed wide, 4 bow, 5 crossbow, 6 thrown; the last three
 * only in a table that has them, FIRST-PERSON-WEAPONS-56). 1 = drawn from parts. */
/* READY-MAGIC-SHOWS-WEAPON-65: the spell stance (magic ready, R) shows the empty hands in first person */
static int weapon_hidden(void) {return aw_magic_readied;}
/* READY-MAGIC-SHOWS-WEAPON-65 (v0.0.66): the left hand's torch or light put away while magic is ready (aw_torch.h
 * aw_torch_put_away; aw_hand_models.h AW_HandCarriesLeft) */
/* LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67: and while a two-handed weapon is drawn (2), as the original (OpenMW 0.51,
 * read not copied: mwrender/actoranimation.cpp updateCarriedLeftVisible hides the carried-left item for a TwoHanded
 * weapon type; a one-handed weapon or the fists keep it) */
static int left_put_away(void);
/* LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67: the left arm of the arms drawn this frame on the light stance's frame (its
 * table frame, -1 none), from the left arm's root (hand_parts_left_light, below) */
static int hparts_left_layer=-1,hparts_left_root=-1;
static const aw_skel_table_t *hparts_left_table;
static int hand_parts_apply(const char *race,int female,int stance,int frame) {
    hparts_shown=0;hparts_left_layer=-1;
    if(stance<0 || stance>=HAND_PART_STANCES || !hand_parts_ready(race,female) ||
       hparts_table->frames<(stance+1)*HAND_PART_FRAMES)return 0;
    if(frame<0)frame=0;
    if(frame>=HAND_PART_FRAMES)frame=HAND_PART_FRAMES-1;
    hparts_frame=stance*HAND_PART_FRAMES+frame;
    /* ATTACK-TYPE-ANIMS-62 (v0.0.76): a melee stance's swing plays the slash or the thrust the fight chose
     * (hand_swing_frame below; aw_hand_models.h AW_HandSwingFrame); the weapon and every held item ride this frame */
    if(aw_hand_swing_frame)hparts_frame=aw_hand_swing_frame(stance,frame,hparts_frame);
    cl.viewent.model=hpart_models[0];cl.viewent.frame=hparts_frame;
    hparts_shown=1;return 1;
}
/* LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67: the left arm of the arms applied this frame on the light stance, as the
 * third-person body holds a light beside a weapon (parts_light_layer): a one-handed weapon in the right hand and the
 * light in the left at once. The root looked up once per table (aw_skel.c AW_SkelLeftArmRoot; measured on the
 * v0.0.68-dev1 image: bone 2 of 42, and the layered pose keeps the weapon bone 0.000 units off its own stance over all
 * 28 frames). */
static int hand_parts_left_light(int frame) {
    hparts_left_layer=-1;
    if(!hparts_shown || !hparts_table || hparts_table->frames<(AW_HAND_LIGHT_STANCE+1)*HAND_PART_FRAMES)return 0;
    if(hparts_left_table!=hparts_table){
        hparts_left_table=hparts_table;
        hparts_left_root=AW_SkelLeftArmRoot(hparts_table,hparts.shield_bone,hparts.weapon_bone);
    }
    if(hparts_left_root<0)return 0;
    if(frame<0)frame=0;
    if(frame>=HAND_PART_FRAMES)frame=HAND_PART_FRAMES-1;
    hparts_left_layer=AW_HAND_LIGHT_STANCE*HAND_PART_FRAMES+frame;
    return 1;
}
/* r_main.c (aw_view_hand_part): the further parts (I from 1) of the arms drawn this frame, NULL after the last. */
static struct model_s *hand_part(int i) {
    /* only while the view model drawn is this frame's first part (a torch or the guard drawn instead: none) */
    if(!hparts_shown || cl.viewent.model!=hpart_models[0] || cl.viewent.frame!=hparts_frame)return NULL;
    return i>0 && i<hparts.count?hpart_models[i]:NULL;
}
/* aw_hand_models.c (aw_hand_parts_bone_tag; HELD-LIGHT-OWN-MODEL-61, FP-TORCH-HAND-REGRESSION-67): the bone of HAND
 * (AW_HAND_LEFT the shield bone, AW_HAND_RIGHT the weapon bone) of the arms drawn now, at this frame's table frame, as a
 * tag in the view model's space (the table's root carries the view: tools/prepare_player_fp_parts.py): the one place
 * every held item of first person rides */
/* the table of the bones posed last (at file scope since v0.0.76: forgotten when its slot takes another table,
 * AW_ViewTableForget below) */
static const aw_skel_table_t *tag_posed_table;
static int hand_parts_bone_tag(int hand,float tag[6]) {
    static float world[AW_SKEL_MAX_BONES][3][4];static int posed_frame=-1,posed_layer=-1;
    float scale[3],w=hparts.weight>0?hparts.weight:1,h=hparts.height>0?hparts.height:1;
    int bone=hand==AW_HAND_LEFT?hparts.shield_bone:hparts.weapon_bone;
    if(!hparts_shown || !hparts_table || bone<0 || bone>=hparts_table->bones)return 0;
    /* LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67: posed as the renderer draws the arms, the left arm on its light layer */
    if(tag_posed_table!=hparts_table || posed_frame!=hparts_frame || posed_layer!=hparts_left_layer){
        if(hparts_left_layer>=0)
            AW_SkelPoseLayer(hparts_table,(float)hparts_frame,(float)hparts_left_layer,hparts_left_root,world);
        else AW_SkelPose(hparts_table,(float)hparts_frame,world);
        tag_posed_table=hparts_table;posed_frame=hparts_frame;posed_layer=hparts_left_layer;
    }
    scale[0]=scale[1]=w*.25f;scale[2]=h*.25f;
    AW_SkelBoneTag((const float (*)[4])world[bone],scale,tag);
    return 1;
}
/* ---- ATTACK-TYPE-ANIMS-62 (v0.0.76): the arms' slash and thrust, and the swing's line ----
 * The arms from parts play the attack the fight chose (aw_hand_models.h AW_HandSwingFrame): a melee stance's swing
 * frames come from its table's slash or thrust group (tools/prepare_player_fp_parts.py SWING_STANCES), looked up by
 * name once per table (swing_table; forgotten with the table, AW_ViewTableForget), the attack the one the damage and
 * the body take (aw_combat.c AW_CombatPlayerAttackType, fixed at the swing's start). A table without the group (an
 * older image, the werewolf's) plays the stance's own chop, as before.
 * dbg camera swings on (not saved; off by default: one test a frame) prints one line per swing: the attack and what
 * chose it, the arms' group and table frames drawn (first person) and the body's group, first key and frames (third
 * person), each with whether it follows the attack (docs/COMBAT.md "First-person attacks"). */
static const aw_skel_table_t *swing_table;
static int swing_first[AW_HAND_SWING_STANCES*AW_HAND_SWING_ATTACKS];
static int swings_on;
static const char *const swing_attack_names[AW_HAND_SWING_ATTACKS]={"chop","slash","thrust"};
static struct {
    int open,attack,arms,arms_from,arms_to,arms_mixed,body,body_from,body_to,body_mixed;float started;
    char arms_group[AW_SKEL_NAME],body_group[AW_PICK_NAME],body_start[AW_PICK_KEY];
} swing;
int AW_CombatSwingChoice(float *fwd,float *side);   /* aw_combat.c (not in aw_combat.h: the CHIM world stage keys it) */
/* 1 when the body's or the arms' group NAME / start key START plays ATTACK: a slash or thrust group of the arms ends
 * "-slash" / "-thrust" (a stance's own group: the chop); the body's first key is "<attack> start" */
static int swing_follows(int attack,const char *arms,const char *start) {
    const char *dash;
    if(attack<0 || attack>=AW_HAND_SWING_ATTACKS)return 0;
    if(start)return !strncmp(start,swing_attack_names[attack],strlen(swing_attack_names[attack])) &&
                    start[strlen(swing_attack_names[attack])]==' ';
    dash=strrchr(arms,'-');
    return dash?attack>0 && !strcmp(dash+1,swing_attack_names[attack]):attack==0;
}
/* the line, one Con_Printf (a log or the console stream takes it whole) */
static void swing_print(void) {
    char line[512],arms[96],body_text[128],frames[96],why[80];float fwd=0,side=0;int best=AW_CombatSwingChoice(&fwd,&side);
    const char *name=swing.attack>=0 && swing.attack<AW_HAND_SWING_ATTACKS?swing_attack_names[swing.attack]:"?";
    if(swing.arms)snprintf(arms,sizeof(arms),"arms %s %s",swing.arms_group,
                           !swing.arms_mixed && swing_follows(swing.attack,swing.arms_group,NULL)?
                           "follows the attack":"does NOT follow the attack");
    else snprintf(arms,sizeof(arms),"arms not drawn");
    if(swing.body)snprintf(body_text,sizeof(body_text),"body %s %s %s",swing.body_group,swing.body_start,
                           !swing.body_mixed && swing_follows(swing.attack,NULL,swing.body_start)?
                           "follows the attack":"does NOT follow the attack");
    else snprintf(body_text,sizeof(body_text),"body not drawn");
    snprintf(frames,sizeof(frames),"frames: arms %d..%d (drawn %d times%s), body %d..%d (drawn %d times%s)",
             swing.arms?swing.arms_from:-1,swing.arms?swing.arms_to:-1,swing.arms,swing.arms_mixed?", two groups":"",
             swing.body?swing.body_from:-1,swing.body?swing.body_to:-1,swing.body,swing.body_mixed?", two groups":"");
    if(best)snprintf(why,sizeof(why),"chosen by the best attack (aw_combat_best_attack 1)");
    else snprintf(why,sizeof(why),"chosen by the movement at its start: forward %.2f, side %.2f",fwd,side);
    snprintf(line,sizeof(line),"Swing: %s; %s; %s; %s; %s",name,arms,body_text,frames,why);
    Con_Printf("%s\n",line);
}
/* the swing of the hands now (their punch, aw_hands.c state 3, from its start): 1 open; a swing that has ended (or a
 * new one started) printed first */
static int swing_track(void) {
    edict_t *p=local_player();eval_t *v;int state=0;float started=-1;
    if(p && (v=GetEdictFieldValue(p,"aw_hand_state")))state=(int)v->_float;
    if(p && (v=GetEdictFieldValue(p,"aw_hand_started")))started=v->_float;
    if(swing.open && (state!=3 || started!=swing.started)){swing_print();swing.open=0;}
    if(state==3 && !swing.open){
        memset(&swing,0,sizeof(swing));swing.open=1;swing.started=started;swing.attack=AW_CombatPlayerAttackType();
    }
    return swing.open;
}
static void swing_note_arms(int drawn) {
    aw_skel_group_t gg;int g;char name[AW_SKEL_NAME]="?";
    if(!swing_track() || !hparts_table)return;
    for(g=0;g<hparts_table->groups;g++){
        AW_SkelGroupAt(hparts_table,g,&gg);
        if((int)gg.first<=drawn && drawn<=(int)gg.last){memcpy(name,gg.name,sizeof(name));name[sizeof(name)-1]=0;break;}
    }
    if(!swing.arms++){swing.arms_from=drawn;memcpy(swing.arms_group,name,sizeof(name));}
    else if(strcmp(swing.arms_group,name))swing.arms_mixed=1;
    swing.arms_to=drawn;
}
static void swing_note_body(const char *group,const char *start,int frame) {
    if(!swing_track())return;
    if(!swing.body++){
        swing.body_from=frame;
        snprintf(swing.body_group,sizeof(swing.body_group),"%s",group);
        snprintf(swing.body_start,sizeof(swing.body_start),"%s",start);
    }else if(strcmp(swing.body_group,group) || strcmp(swing.body_start,start))swing.body_mixed=1;
    swing.body_to=frame;
}
/* aw_hand_models.c (aw_hand_swing_frame): the arms' table frame for the stance's FRAME, AT its own */
static int hand_swing_frame(int stance,int frame,int at) {
    int s,a,g,drawn;aw_skel_group_t gg;
    if(!hparts_table || frame<AW_HAND_SWING_FIRST || frame>=AW_HAND_SWING_FIRST+AW_HAND_SWING_FRAMES)return at;
    if(swing_table!=hparts_table){
        for(s=0;s<AW_HAND_SWING_STANCES;s++)for(a=0;a<AW_HAND_SWING_ATTACKS;a++){
            const char *name=AW_HandSwingGroup(s,a);
            swing_first[s*AW_HAND_SWING_ATTACKS+a]=-1;
            if(!name || (g=AW_SkelGroup(hparts_table,name))<0)continue;
            AW_SkelGroupAt(hparts_table,g,&gg);
            if(gg.last+1-gg.first==AW_HAND_SWING_FRAMES && (int)gg.last<hparts_table->frames)
                swing_first[s*AW_HAND_SWING_ATTACKS+a]=(int)gg.first;
        }
        swing_table=hparts_table;
    }
    drawn=AW_HandSwingFrame(stance,frame,AW_CombatPlayerAttackType(),swing_first);
    if(swings_on)swing_note_arms(drawn);
    return drawn;
}
static int body_find(const char *race,int female) {
    int i;
    for(i=0;i<body_count;i++)if(bodies[i].female==female && !Q_strcasecmp(bodies[i].race,(char *)race))return i;
    for(i=0;i<body_count && bodies[i].female!=female;i++);
    return i<body_count?i:-1;
}
/* ARENA-LOADOUT-WEAPON-LOST-78 (aw_inventory.c): what a hand fights with, a practice loadout's item before his own */
extern int AW_InventoryHeldItem(int slot,aw_inventory_item_t *out),AW_InventoryHeldWeaponType(void),AW_InventoryLoadoutOn(void);
extern const char *AW_InventoryHeldId(int slot);
/* LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67 (left_put_away, declared above): a drawn two-handed weapon too (2); the
 * weapon's row asked here only (the parts' readers take no catalogue row). The weapon he fights with: with a practice
 * loadout on, his own claymore put the light away under a drawn longsword, and his own longsword held it beside a
 * drawn claymore (v0.0.78). A practice loadout's shield takes the left hand from his own light, drawn or not (3): the
 * shield stopped blows while the torch stood in its place (seen in play, LOADOUT-LIGHT-AND-ARENA-RETURN-78). */
static int left_put_away(void) {
    edict_t *p=local_player();eval_t *goal;aw_inventory_item_t left,right;
    if(!AW_HandCarriesLeft(aw_magic_readied))return 1;
    if(AW_InventoryLoadoutOn() && AW_InventoryHeldItem(AW_SLOT_LEFT,&left))return 3;
    goal=p?GetEdictFieldValue(p,"aw_hand_goal"):NULL;
    return goal && goal->_float==1 && AW_InventoryHeldItem(AW_SLOT_RIGHT,&right) && right.category==AW_INV_WEAPON &&
           right.weapon>0 && AW_TWO_HANDED(right.weapon)?2:0;
}
/* The body of the character's race and sex (the original's player record, a Dark Elf man,
 * before a character exists). 1 = a body is ready. */
static int body_ready(void) {
    const char *race="dark elf";int female=0,i,mark,carried,swimming,changed,were;char anm[64],path[64],held[64];byte *text;size_t n;
    edict_t *player=local_player();
    if(!body_cvar.value)return 0;
    if(body_count<0)load_bodies();
    if(!body_count)return 0;
    if(aw_character.valid && aw_character.race>=0 && aw_character.race<aw_race_count){
        race=aw_races[aw_character.race].id;female=aw_character.female?1:0;
    }
    changed=body_race!=(aw_character.valid?aw_character.race:-1) || body_female!=female;
    if(changed)torch_failed=water_failed=0;
    swimming=player && player->v.health>0 && player->v.waterlevel>=2 && death.stage==AW_DEATH_NONE && !water_failed;
    carried=AW_TorchEquipped() && player && player->v.waterlevel<2 && death.stage==AW_DEATH_NONE && !torch_failed;
    /* WEREWOLF-BODY-63: the werewolf keeps its own body with a torch carried (none is drawn on it) and in water (its
     * table's swim groups, else its walk and idle: aw_anim.c), never the race's baked companions */
    were=were_look(female);
    if(were)carried=0;
    /* the assembled body (the default): without a torch, on land and in water (SWIM-BAKED-CLOTHES-60: the image's
     * layout has the table's swim groups, so the swimmer wears what is worn); a carried torch keeps its baked
     * companion (its own pose), and so does swimming in an image whose layout has no swim groups (the previous
     * method) */
    if(!carried && (i=parts_ready(race,female))<0)return 0;   /* parts still loading (ARRIVAL-LONG-FRAME-DEV6-59) */
    if(!carried && i!=0 && ((!swimming || AW_AnimSwims(&parts_anim)) || (were && parts_were))){
        if(!body_parts || changed || (i==2 && parts_were!=body_were)){
            /* WEREWOLF-BODY-63: into or out of the werewolf, the play starts again on the other table's groups */
            if(body_model && body_model->type==mod_alias && body_model->cache.data && !body_parts)Cache_Free(&body_model->cache);
            if(held_model && held_model->type==mod_alias && held_model->cache.data)Cache_Free(&held_model->cache);
            held_model=NULL;body_emitter.count=0;held_visible=0;held_path[0]=0;
            memset(&body_play,0,sizeof(body_play));body_play.group=255;memset(&body_air,0,sizeof(body_air));
        }
        body_model=part_models[0];body_parts=1;body_anim=parts_anim;memset(&body_layers,0,sizeof(body_layers));
        body_race=aw_character.valid?aw_character.race:-1;body_female=female;body_torch=body_water=0;
        body_index=body_find(race,female);body_were=parts_were;
        return 1;
    }
    if(body_parts){
        /* leaving the assembled body (torch, water, aw_player_body_parts 0): the baked one loads below */
        body_parts=0;body_model=NULL;
        memset(&body_play,0,sizeof(body_play));body_play.group=255;memset(&body_air,0,sizeof(body_air));
    }
    if(body_model && !changed && body_torch==carried && body_water==swimming)return 1;
    /* These player-only aliases are alternatives, not three resident bodies.
     * Relinking has discarded last frame's draw list before this switch. */
    if(body_model && body_model->type==mod_alias && body_model->cache.data)Cache_Free(&body_model->cache);
    if(held_model && held_model->type==mod_alias && held_model->cache.data)Cache_Free(&held_model->cache);
    body_model=NULL;held_model=NULL;body_emitter.count=0;held_visible=0;held_path[0]=0;
    body_race=aw_character.valid?aw_character.race:-1;body_female=female;body_torch=body_water=0;
    for(i=0;i<body_count;i++)if(bodies[i].female==female && !Q_strcasecmp(bodies[i].race,(char *)race))break;
    if(i==body_count)for(i=0;i<body_count && bodies[i].female!=female;i++);
    if(i==body_count)return 0;
    body_index=i;
    strcpy(path,bodies[i].path);n=strlen(path);
    if(swimming){
        model_t *candidate;aw_anim_t water_anim;
        strcpy(path+n-4,"_w.mdl");candidate=Mod_ForName(path,false);
        strcpy(anm,path);strcpy(anm+strlen(anm)-4,".anm");
        mark=Hunk_LowMark();text=COM_LoadHunkFile(anm);
        if(candidate && candidate->type==mod_alias && Cache_Check(&candidate->cache) && text &&
           AW_AnimParse(&water_anim,(const char *)text,candidate->numframes) &&
           water_anim.g[AW_ANIM_SWIM].present && water_anim.g[AW_ANIM_SWIMIDLE].present){
            body_model=candidate;body_water=1;
        }
        Hunk_FreeToLowMark(mark);
        if(!body_water){
            if(candidate && candidate->type==mod_alias && candidate->cache.data)Cache_Free(&candidate->cache);
            water_failed=1;strcpy(path,bodies[i].path);
            Con_Printf("Player swim companion unavailable; original body retained.\n");
        }
    }
    if(carried){
        model_t *candidate,*equipment;extern int hunk_size,hunk_low_used,hunk_high_used;
        strcpy(path+n-4,"_t.mdl");strcpy(held,bodies[i].path);strcpy(held+n-4,"_h.mdl");
        candidate=equipment=NULL;
        /* Same bounded optional-alias admission used by guard equipment. */
        if(hunk_size-hunk_low_used-hunk_high_used>=2*1024*1024){
            candidate=Mod_ForName(path,false);equipment=Mod_ForName(held,false);
        }
        strcpy(anm,path);strcpy(anm+strlen(anm)-4,".awt");
        mark=Hunk_LowMark();text=COM_LoadHunkFile(anm);
        if(candidate && equipment && candidate->type==mod_alias && equipment->type==mod_alias &&
           candidate->numframes==equipment->numframes && Cache_Check(&candidate->cache) && Cache_Check(&equipment->cache) &&
           AW_ViewTorchParse(&body_emitter,text,com_filesize,candidate->numframes)){
            body_model=candidate;held_model=equipment;body_torch=1;strcpy(held_path,held);held_next=0;
        }
        Hunk_FreeToLowMark(mark);
        if(!body_torch){
            torch_failed=1;strcpy(path,bodies[i].path);
            Con_Printf("Player torch companion unavailable; original body retained.\n");
        }
    }
    if(!body_model)body_model=Mod_ForName(path,false);
    if(!body_model || body_model->type!=mod_alias){body_model=NULL;return 0;}
    n=strlen(path);memcpy(anm,path,n-4);strcpy(anm+n-4,".anm");
    mark=Hunk_LowMark();text=COM_LoadHunkFile(anm);
    if(!text || !AW_AnimParse(&body_anim,(const char *)text,body_model->numframes)){
        AW_AnimDefault(&body_anim,body_model->numframes);memset(&body_layers,0,sizeof(body_layers));
    }else body_layers_read((const char *)text,body_model->numframes);
    Hunk_FreeToLowMark(mark);
    if(changed){
        memset(&body_play,0,sizeof(body_play));body_play.group=255;
        memset(&body_air,0,sizeof(body_air));
    }
    return 1;
}
/* PLAYER-TORCH-THIRDPERSON-38: 1 = the held torch alias is in the cache now.
 * It is an optional model admitted once with its torch body; any later alias,
 * map chunk or hunk load can evict it from the cache. The torch body survives
 * that (the alias renderer reloads its own entity through Mod_Extradata), but
 * the held torch was only ever drawn when Cache_Check found it, so after one
 * eviction the raised arm stayed and the torch never came back. Load it again
 * under its first admission's free-memory rule, at most once a second; the
 * same slot (Mod_ForName finds it by name) and the body's frame count. */
static int held_ready(void) {
    extern int hunk_size,hunk_low_used,hunk_high_used;model_t *m;int cached;
    if(!body_torch || !held_model || !body_model || !held_path[0])return 0;
    cached=Cache_Check(&held_model->cache)!=NULL;
    if(!AW_ViewHeldRetry(cached,hunk_size-hunk_low_used-hunk_high_used,realtime,&held_next))return cached;
    m=Mod_ForName(held_path,false);
    return m==held_model && m->type==mod_alias && m->numframes==body_model->numframes &&
        Cache_Check(&m->cache)!=NULL;
}
/* Modal-only alias: original inventory frames do not replace locomotion or
 * advance its animation clock. One optional model, released on panel close. */
static model_t *inventory_model;
static char inventory_body_path[64];
static int inventory_failed,inventory_left=1;
void AW_ViewInventoryClear(void){
    if(inventory_model && inventory_model->type==mod_alias && inventory_model->cache.data)
        Cache_Free(&inventory_model->cache);
    inventory_model=NULL;inventory_body_path[0]=0;inventory_failed=0;inventory_left=1;
    AW_ItemsAliasClear();
}
static entity_t inventory_held[2];
static entity_t *held_draws[AW_PARTS_MAX+2];
static int held_cursor,held_draw_count;
int AW_ViewEquipmentReady(void){
    if(!body_ready() || body_water)return 0;
    /* the assembled body holds items on its table's weapon bone (parts_draws), the baked one by its tag rows */
    if(body_parts)return parts_table && parts.weapon_bone>=0 && parts.weapon_bone<parts_table->bones;
    return AW_ItemsAliasTag(body_model,-1,0,NULL);
}
/* ---- the inventory picture of the assembled body (INVENTORY-PREVIEW-BAKED-BODY-59) ----
 * The picture draws what the third-person view draws: the same parts (the recipe assembled for the race, sex, head,
 * hair and what is worn: parts_ready, again only when one of them changes) on the same table, posed at the start of
 * the original's inventory group for the weapon in the right hand (AW_PartsInventoryGroups), the weapon and shield on
 * the table's item bones. The picture follows the body's switch (no setting of its own: the resident registry's
 * budget): aw_player_body_parts 0 draws the race's baked inventory companion (the _i.mdl beside each baked body, its
 * own starting outfit), the previous method; the carried torch keeps its torch body in both. */
static int inventory_parts_frame=-1,inventory_parts_said;
/* the table frame of the group's start key (its first frame when it has no such key), -1 when the table has neither
 * group */
static int parts_inventory_frame(int type,int *left){
    const char *g[2];int n=AW_PartsInventoryGroups(type,g,left),i,group,frame;aw_skel_group_t at;
    for(i=0;i<n;i++){
        if((group=AW_SkelGroup(parts_table,g[i]))<0)continue;
        frame=AW_SkelKeyFrame(parts_table,group,"start");
        if(frame<0){AW_SkelGroupAt(parts_table,group,&at);frame=(int)at.first;}
        if(frame>=0 && frame<parts_table->frames)return frame;
    }
    return -1;
}
/* aw_head.c: the picture's further parts (the first is AW_ViewInventoryBody's model) and the race's scale (x y by
 * weight, z by height, as the third-person view scales them after posing); -1 when the picture is not the assembled
 * body. */
int AW_ViewInventoryParts(model_t **models,int max,float scale[3]){
    int i,n=0;
    if(inventory_parts_frame<0 || !body_parts || !parts_table)return -1;
    for(i=1;i<parts.count && n<max;i++)if(part_models[i])models[n++]=part_models[i];
    scale[0]=scale[1]=parts.weight;scale[2]=parts.height;
    return n;
}
/* the weapon and the shield on the item bones of the table posed at the picture's frame (as parts_draws) */
static int parts_inventory_items(int frame,model_t *models[2],float origins[2][3],float angles[2][3]){
    static float world[AW_SKEL_MAX_BONES][3][4];
    int kind,n=0,bone,posed=0;aw_inventory_item_t item;float tag[6],scale[3];
    scale[0]=scale[1]=parts.weight*.25f;scale[2]=parts.height*.25f;
    for(kind=0;kind<2;kind++){
        const aw_held_light_t *light=NULL;
        bone=kind?parts.shield_bone:parts.weapon_bone;
        if(bone<0 || bone>=parts_table->bones || (kind && !inventory_left))continue;
        if(!AW_InventoryEquippedItem(kind?AW_SLOT_LEFT:AW_SLOT_RIGHT,&item) || !item.model[0])continue;
        /* LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67: a carried light in the left hand is in the picture too, as itself at
         * its carried place on the shield bone (OpenMW 0.51 characterpreview.cpp shows the carried-left item, read not
         * copied); before, only a shield was, and a light beside a weapon was missing from the equipped picture */
        if(kind && (item.flags&AW_INV_LIGHT))light=AW_HeldLightCarried();
        if(kind && !light && (item.category!=AW_INV_ARMOUR || item.subtype!=8))continue;
        models[n]=Mod_ForName(light?(char *)light->model:item.model,false);
        if(!models[n] || models[n]->type!=mod_alias || !Cache_Check(&models[n]->cache))continue;
        if(!posed){AW_SkelPose(parts_table,(float)frame,world);posed=1;}
        AW_SkelBoneTag((const float (*)[4])world[bone],scale,tag);
        if(light){
            /* the carried place on the bone (AW_BlockCompose takes and gives alias angles: the pitch negated) */
            float base[3]={-tag[3],tag[4],tag[5]};
            AW_BlockCompose(tag,base,light->offset,origins[n],angles[n]);angles[n][0]=-angles[n][0];
        }else{memcpy(origins[n],tag,3*sizeof(float));memcpy(angles[n],tag+3,3*sizeof(float));}
        n++;
    }
    return n;
}
int AW_ViewInventoryEquipment(model_t *models[2],float origins[2][3],float angles[2][3]){
    int kind,n=0,frame;model_t *actual;aw_inventory_item_t item;float tag[6];
    if(!AW_ViewInventoryBody(&actual,&frame))return 0;
    if(inventory_parts_frame>=0 && body_parts && parts_table && actual==part_models[0])
        return parts_were?0:parts_inventory_items(frame,models,origins,angles);   /* WEREWOLF-BODY-63: it holds nothing */
    if(!AW_ItemsAliasTag(actual,-1,0,NULL))return 0;
    for(kind=0;kind<2;kind++){
        int slot=kind?AW_SLOT_LEFT:AW_SLOT_RIGHT;
        if(kind && !inventory_left)continue;
        if(!AW_InventoryEquippedItem(slot,&item) || !item.model[0] ||
           (kind && (item.category!=AW_INV_ARMOUR || item.subtype!=8)))continue;
        models[n]=Mod_ForName(item.model,false);
        if(!models[n] || models[n]->type!=mod_alias || !Cache_Check(&models[n]->cache) ||
           !AW_ItemsAliasTag(actual,frame,kind,tag))continue;
        memcpy(origins[n],tag,3*sizeof(float));memcpy(angles[n],tag+3,3*sizeof(float));n++;
    }
    return n;
}
/* The carried torch in the inventory picture (PLAYER-TORCH-THIRDPERSON-38; rule from
 * OpenMW characterpreview.cpp InventoryPreview::update: a light in the carried-left slot
 * plays the torch group on the left arm and npcanimation.cpp showCarriedLeft shows its
 * mesh). The torch body is already the picture's pose; its frame-aligned held alias is
 * drawn at the same frame and placement. 1 = draw MODEL at FRAME with the body. */
int AW_ViewInventoryHeld(model_t **model,int *frame){
    model_t *actual;int shown;
    if(!model || !frame || !AW_ViewInventoryBody(&actual,&shown) || !body_torch || actual!=body_model ||
       !held_ready() || shown<0 || shown>=held_model->numframes)return 0;
    *model=held_model;*frame=shown;return 1;
}
static cvar_t aw_inventory_preview_reserve={"aw_inventory_preview_reserve","0",true};
static const char *unavailable_reason="the pose model did not load";
/* UI-INVENTORY-PREVIEW-STILL-42: 0 (default) = the original still picture, rendered once per
 * equipment change (aw_worldui.c); 1 = the old live preview, drawn every frame and turnable. */
static cvar_t aw_inventory_preview_live={"aw_inventory_preview_live","0",true};
int AW_ViewInventoryLive(void){return aw_inventory_preview_live.value!=0;}
/* Bytes the pose model's load needs (see AW_ViewInventoryBody); -1 when it is absent. */
static int inventory_need(const char *path){
    FILE *f=NULL;int size=COM_FOpenFile((char *)path,&f);
    if(!f)return -1;
    size=AW_ModelpackLength(f,size);
    fclose(f);
    if(aw_inventory_preview_reserve.value>0)return (int)(aw_inventory_preview_reserve.value*1024*1024);
    return 3*size+256*1024;
}
/* Ten companion frames: unarmed, then original melee weapon types 0..8.
 * The builder samples each original inventory group at its START key. */
int AW_ViewInventoryBody(model_t **model,int *frame){
    aw_inventory_item_t item;char path[64];int type=-1;
    extern int hunk_size,hunk_low_used,hunk_high_used;
    inventory_parts_frame=-1;
    if(!model || !frame || !body_ready() || body_index<0)return 0;
    inventory_left=1;
    /* Torch preview retains its existing companion until its dedicated
     * inventory left-arm layer and held resource are converted together. */
    if(body_torch){
        *model=body_model;*frame=body.model==body_model?body.frame:0;
        if(*frame<0 || *frame>=body_model->numframes)*frame=0;
        return 1;
    }
    if(AW_InventoryEquippedItem(AW_SLOT_RIGHT,&item)){
        if(item.category!=AW_INV_WEAPON || item.subtype<0 || item.subtype>11)return 0;
        type=item.subtype;
    }
    /* a bow, crossbow or thrown weapon: the one-handed pose (OpenMW characterpreview.cpp: a ranged weapon's own group,
     * else the one-handed fallback); a bow or crossbow hides the shield (two-handed) */
    {int ranged=type>=9,left_shown=type!=2 && type!=4 && type!=5 && type!=6 && type!=8 && type!=9 && type!=10;
    if(ranged)type=1;
    inventory_left=left_shown;
    if(body_parts && parts_table && part_models[0]){
        int f=parts_inventory_frame(type,&inventory_left);
        if(ranged)inventory_left=left_shown;
        /* WEREWOLF-BODY-63: the werewolf's table has no inventory group: its first frame, never the race's baked
         * companion (the player's own body in his starting clothes) */
        if(f<0 && parts_were)f=0;
        if(f>=0){inventory_parts_frame=f;*model=part_models[0];*frame=f;return 1;}
        if(!inventory_parts_said){
            inventory_parts_said=1;
            Con_Printf("Inventory picture: the table %s has no inventory pose; the baked companion draws.\n",parts.table);
        }
    }
    strcpy(path,bodies[body_index].path);strcpy(path+strlen(path)-4,"_i.mdl");
    if(strcmp(path,inventory_body_path)){
        AW_ViewInventoryClear();strcpy(inventory_body_path,path);
        inventory_left=left_shown;
    }
    }
    if(inventory_failed)return 0;
    if(!inventory_model || !Cache_Check(&inventory_model->cache)){
        /* UI-INVENTORY-PREVIEW-GAP-41: admit the load by what it needs, not a blanket 2 MiB:
         * Mod_ForName holds the file as a temporary (high hunk), unpacks it on the low hunk and
         * copies it into the cache, so at most three times the file size, plus a 256 KiB margin.
         * The old fixed rule refused every area leaving under 2 MiB (Seyda Neen CHIM: 1.96 MiB);
         * aw_inventory_preview_reserve 2 brings it back (DON'T DELETE ANY METHOD). */
        int need=inventory_need(path),gap=hunk_size-hunk_low_used-hunk_high_used;
        if(need<0){unavailable_reason="no inventory pose model in this image";goto unavailable;}
        if(gap<need){unavailable_reason="not enough free memory in this area";goto unavailable;}
        inventory_model=Mod_ForName(path,false);
        if(!inventory_model || inventory_model->type!=mod_alias ||
           inventory_model->numframes!=10 || !Cache_Check(&inventory_model->cache))goto unavailable;
    }
    *model=inventory_model;*frame=type+1;return 1;
 unavailable:
    if(inventory_model && inventory_model->type==mod_alias && inventory_model->cache.data)
        Cache_Free(&inventory_model->cache);
    inventory_model=NULL;inventory_failed=1;
    Con_Printf("Original inventory poses unavailable: %s (%s).\n",unavailable_reason,path);
    return 0;
}
static float death_seconds(void) {
    const aw_anim_group_t *g=&body_anim.g[AW_ANIM_DEATH];
    if(body_model && g->present && g->count>1)return (g->count-1)*g->step;
    return 1.5f;    /* AmiWind: no death animation; the original waits for it to finish */
}
static float death_pause(void) {
    float s=death_pause_cvar.value;
    return s>0?s<10?s:10:0;
}
/* The body's height under the player's origin: the player's hull floor (world.qc setsize). */
static float feet(void) {
    edict_t *p=local_player();
    return p && p->v.mins[2]<0?-p->v.mins[2]:16.625f;
}
/* The body's shield block (COMBAT-BLOCKING-36): the block group (base_anim "shield: block start" ..
 * "block stop", hit key "block hit"; OpenMW plays it on a block, character.cpp refreshHitRecoilAnims).
 * While the player guards (aw_combat_block 1, an AmiWind extension) the shield rises to the hit key
 * and stays up; after a blocked blow the rest of the clip plays. -1 = no block frame now. */
static float guard_time;
static int body_block_frame(float dt) {
    const aw_anim_group_t *g=&body_anim.g[AW_ANIM_BLOCK];int hold,i;float left;
    if(!g->present || g->count<1){guard_time=0;return -1;}
    /* Compact player block pairs are START/HIT, not two uniform clip
     * samples. STEP*COUNT remains the authored clip duration; X is its
     * original hit fraction. Retain larger legacy groups below. */
    if(g->count==2 && g->x>0 && g->x<1){
        if(AW_CombatGuarding()){
            guard_time+=dt;
            return g->base+(guard_time>=g->x*g->step*g->count?1:0);
        }
        guard_time=0;
        return AW_CombatBlockShown()>0?g->base+1:-1;
    }
    hold=g->x>0 && g->x<1?(int)(g->x*(g->count-1)+.5f):g->count/2;
    if(AW_CombatGuarding()){
        guard_time+=dt;i=(int)(guard_time/g->step);
        if(g->x>0 && g->x<1){
            if(guard_time>=g->x*g->step*g->count)i=hold;
            else if(i>=hold)i=hold>0?hold-1:0;
        }
        if(i>hold)i=hold;
        return g->base+i;
    }
    guard_time=0;left=AW_CombatBlockShown();
    if(!(left>0))return -1;
    i=g->count-1-(int)(left/g->step);if(i<hold)i=hold;if(i>g->count-1)i=g->count-1;
    return g->base+i;
}
static int body_fists_ready(edict_t *p) {
    eval_t *v;
    if(!p || p->v.health<=0 || p->v.waterlevel>=2)return 0;
    v=GetEdictFieldValue(p,"aw_hand_goal");if(!v || v->_float!=1)return 0;
    v=GetEdictFieldValue(p,"aw_hand_state");
    if(!v || (v->_float!=2 && v->_float!=3))return 0;
    /* The baked torch body's pose is separate; do not show two fists around a missing torch. A held light of its own on
     * the assembled body rides the fists' stance with its left arm on the torch group (LIGHT-AND-WEAPON-REPLACE-EACH-
     * OTHER-67). Attack overlays and carried equipment are separate. */
    return !body_torch;
}
static int body_hand_layer(edict_t *p,int frame) {
    eval_t *v;int state;float started,duration,fraction;
    if(!AW_ANIMKIT || !aw_anim_kit_enabled || !body_layers.count || !p || p->v.health<=0 ||
       p->v.waterlevel>=2 || p->v.movetype!=MOVETYPE_WALK)return -1;
    v=GetEdictFieldValue(p,"aw_hand_state");if(!v || (v->_float!=1 && v->_float!=3 && v->_float!=4))return -1;
    state=(int)v->_float;
    if(body_torch)return -1;     /* the baked torch body's own pose (LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67) */
    v=GetEdictFieldValue(p,"aw_hand_started");if(!v)return -1;started=v->_float;
    duration=AW_HandDuration(state==1?AW_HAND_DRAW:state==3?AW_HAND_PUNCH:AW_HAND_LOWER,0);
    if(!(duration>0 && duration<=60))return -1;
    /* The authoritative QuakeC state owns this clock; never restart it when
     * switching camera, gait or landing. The legs retain their own frame. */
    fraction=((float)sv.time-started)/duration;
    if(fraction>1)fraction=1;
    return AW_ViewLayerFrame(&body_layers,state,frame,fraction);
}
/* ---- the weapon's stance on the assembled body (WEAPONS-57) ----
 * With a weapon drawn the body plays the original's groups for that weapon from its shared table, as the NPCs do
 * (aw_animkit.c): drawing "equip", putting away "unequip", a swing the weapon's chop/slash/thrust to its large follow,
 * else the stance's idle, walk, run (forward, back, left, right) and jump (AW_AnimPick: OpenMW 0.51 character.cpp,
 * weapontype.cpp). The draw, swing and put-away follow the first-person hand clock, so both views and the strike's hit
 * key stay together. The table is the one the body already uses: no new data, a group looked up by name only when the
 * state changes. aw_player_stances 0 (saved) = the previous way: the fixed layout (the bare-hand poses) with the weapon
 * on the hand bone. */
static cvar_t stances_cvar={"aw_player_stances","1",true};
/* REGRESSION PLAYER-READY-MOVEMENT-39: broke in v0.0.66-dev4 by ec909e212, 26075634f; fixed in v0.0.71-dev1 (dfcf8aa99, 30de50c93); guarded by tests/test_tp_stances.py; a change here must keep that test passing */
/* PLAYER-READY-MOVEMENT-39 (v0.0.71): one pick of the body's table: the group, its keys' frames, the upper body's group
 * under a legs-only group (aw_pick_t upper) and the state it was picked for (picked again only when that changes) */
typedef struct {
    aw_pick_state_t last;int picked,ok,gi,from,to,lfrom,lto,loop,ugi,ufrom,uto,ulfrom,ulto;const aw_skel_table_t *table;
    char group[AW_PICK_NAME],upper[AW_PICK_NAME];const char *rule;
    char start[AW_PICK_KEY];   /* ATTACK-TYPE-ANIMS-62: its first key ("slash start"), for the swing's line */
} stance_pick_t;
/* body: the body's state; legs: the legs' own group under a draw, a swing or a put-away (AW_PickPlayerLegs). clock and
 * upper: the clocks of the groups played round (AW_PickLoopStep: one per group, kept across the picks of other groups;
 * PLAYER-READY-MOVEMENT-39). hit_over: the hit whose recovery has played (the fight answers it for as long as the
 * player's fight sheet lives). rate: the moving group's last play rate (dbg camera; PLAYER-SNEAK-NOT-HELD-69). */
static struct {
    stance_pick_t body,legs;aw_pick_clock_t clock,upper;float rate,hit_over;int hit_seen,torso;
    unsigned long changes,resets,legs_layered;
} stance;
/* PLAYER-READY-MOVEMENT-39: a group of the body's table by name, a woman's own first (the table's "f:" groups: her walk
 * and idles from base_anim_female.nif, which the original layers over base_anim.nif; the layout's walk took it already),
 * -1 none */
static int stance_group(const aw_skel_table_t *t,const char *name){
    char own[AW_SKEL_NAME];int g;
    if(!t)return -1;
    if(aw_character.valid && aw_character.female && strlen(name)+2<sizeof(own)){
        own[0]='f';own[1]=':';strcpy(own+2,name);
        if((g=AW_SkelGroup(t,own))>=0)return g;
    }
    return AW_SkelGroup(t,name);
}
static int stance_has(void *c,const char *name){return stance_group((const aw_skel_table_t *)c,name)>=0;}
static int stance_key(const aw_skel_table_t *t,int g,const char *key){
    aw_skel_group_t gg;char name[AW_SKEL_NAME+4];int k,i,n;
    AW_SkelGroupAt(t,g,&gg);
    if(!strcmp(key,"start"))return (int)gg.first;
    if(!strcmp(key,"stop"))return (int)gg.last;
    if((k=AW_SkelKeyFrame(t,g,key))>=0)return k;
    /* PLAYER-READY-MOVEMENT-39: the same key in the group's later places (spellcast_2: the beast file's second spellcast,
     * as aw_animkit.c key_frame reads it for every actor); a beast player's cast played its whole draw group */
    for(i=2;i<=4;i++){
        n=snprintf(name,sizeof(name),"%s_%d",gg.name,i);
        if(n<0 || n>=(int)sizeof(name) || (n=AW_SkelGroup(t,name))<0)break;
        if((k=AW_SkelKeyFrame(t,n,key))>=0)return k;
    }
    return -1;
}
/* P picked for state S (again only when S or the table changed): 1 when the table has its group */
static int stance_pick(stance_pick_t *p,const aw_pick_state_t *s){
    aw_pick_t o;int gi;aw_skel_group_t gg;
    if(p->picked && p->table==parts_table && !memcmp(s,&p->last,sizeof(*s)))return p->ok;
    p->last=*s;p->picked=1;p->ok=0;p->table=parts_table;p->gi=p->ugi=-1;p->group[0]=p->upper[0]=p->start[0]=0;p->rule=NULL;
    if(!AW_AnimPick(s,stance_has,(void *)parts_table,&o) || (gi=stance_group(parts_table,o.group))<0)return 0;
    p->gi=gi;stance.changes++;
    p->from=stance_key(parts_table,gi,o.start);p->to=stance_key(parts_table,gi,o.stop);
    /* PICKPROBE-HELD-MODEL-70: a pickprobe group without the draw's or the put-away's keys gives them from the one-handed
     * long blade's group (as the first-person table's clips do, tools/prepare_player_fp_parts.py TOOL_CLIPS), never the
     * whole pickprobe group in their place */
    if((p->from<0 || p->to<p->from) && !strcmp(o.group,"pickprobe") && strcmp(o.start,"start")){
        int one=stance_group(parts_table,"weapononehand");
        if(one>=0 && (p->from=stance_key(parts_table,one,o.start))>=0 && (p->to=stance_key(parts_table,one,o.stop))>=p->from){
            p->gi=gi=one;snprintf(o.group,sizeof(o.group),"%s","weapononehand");
        }else{p->from=stance_key(parts_table,gi,o.start);p->to=stance_key(parts_table,gi,o.stop);}
    }
    if(p->from<0 || p->to<p->from){AW_SkelGroupAt(parts_table,gi,&gg);p->from=(int)gg.first;p->to=(int)gg.last;}
    p->lfrom=o.loop_start[0]?stance_key(parts_table,gi,o.loop_start):-1;
    p->lto=o.loop_stop[0]?stance_key(parts_table,gi,o.loop_stop):-1;
    memcpy(p->group,o.group,sizeof(p->group));p->rule=o.rule;p->loop=o.loop;
    memcpy(p->start,o.start,sizeof(p->start));p->start[sizeof(p->start)-1]=0;
    if(o.upper[0] && (gi=stance_group(parts_table,o.upper))>=0){
        AW_SkelGroupAt(parts_table,gi,&gg);
        p->ugi=gi;memcpy(p->upper,o.upper,sizeof(p->upper));p->ufrom=(int)gg.first;p->uto=(int)gg.last;
        p->ulfrom=stance_key(parts_table,gi,"loop start");p->ulto=stance_key(parts_table,gi,"loop stop");
        if(p->ufrom<0 || p->uto>=parts_table->frames){p->ugi=-1;p->upper[0]=0;}
    }
    p->ok=p->from>=0 && p->to<parts_table->frames;
    return p->ok;
}
/* REGRESSION PLAYER-READY-MOVEMENT-39 end */
static float hand_fraction(edict_t *p,int clip){
    eval_t *v=GetEdictFieldValue(p,"aw_hand_started");float d=AW_HandDuration(clip,0),f;
    if(!v || !(d>0 && d<=60))return 1;
    f=((float)sv.time-v->_float)/d;
    return f<0?0:f>1?1:f;
}
/* PLAYER-ANIM-GROUPS-NOT-PLAYED-66: turning on the spot (OpenMW character.cpp: any turn while standing, held 0.05 s
 * after the last one: mTurnAnimationThreshold); the view's yaw a frame before */
static struct {float yaw,hold;int dir,seen;} turn;
static int body_turn(int move,float dt){
    float d=cl.viewangles[YAW]-turn.yaw;
    while(d>180)d-=360;
    while(d<-180)d+=360;
    if(!turn.seen){turn.seen=1;d=0;}
    turn.yaw=cl.viewangles[YAW];
    if(move==AW_PM_NONE && (d>.01f || d<-.01f)){turn.dir=d>0?AW_PM_TURNLEFT:AW_PM_TURNRIGHT;turn.hold=.05f;}
    else if((turn.hold-=dt)<=0 || move!=AW_PM_NONE){turn.dir=0;turn.hold=0;}
    return turn.dir;
}
/* REGRESSION PLAYER-READY-MOVEMENT-39: broke in v0.0.66-dev4 by ec909e212, 26075634f; fixed in v0.0.71-dev1 (dfcf8aa99, 30de50c93); guarded by tests/test_tp_stances.py; a change here must keep that test passing */
/* PLAYER-READY-MOVEMENT-39: a moving group's play rate: the speed over the layout's own speed of its gait (the walk or
 * the run as the run key says, the raised hands' when a stance is up, the swim in water: OpenMW 0.51 character.cpp,
 * speedMult = speed / the group's velocity, capped at 10), a sneak gait's at the sneak animation's own speed
 * (AW_PickSneakRate, PLAYER-SNEAK-NOT-HELD-69); a turn and a standing group at their own time. Every direction and
 * stance of a gait takes its forward group's own speed (the layout keeps those only). */
static float stance_rate(const aw_pick_state_t *s,float speed){
    const aw_anim_group_t *g;int up;float r;
    if(s->move==AW_PM_NONE || s->move==AW_PM_TURNLEFT || s->move==AW_PM_TURNRIGHT)return 1;
    if(s->sneak)return AW_PickSneakRate(speed)*aw_anim_kit_speed;
    up=s->weapon!=AW_PW_NONE && body_anim.g[AW_ANIM_READYWALK].present && body_anim.g[AW_ANIM_READYRUN].present;
    g=&body_anim.g[s->swim?AW_ANIM_SWIM:s->run?(up?AW_ANIM_READYRUN:AW_ANIM_RUN):(up?AW_ANIM_READYWALK:AW_ANIM_WALK)];
    if(!g->present || !(g->x>0))return aw_anim_kit_speed;
    r=speed/g->x;
    if(r<.25f)r=.25f;
    if(r>10)r=10;
    return r*aw_anim_kit_speed;
}
/* PLAYER-READY-MOVEMENT-39: a group played round on its own clock (a gait, a turn, a standing group), and the stance's
 * standing group on the upper body under a legs-only gait (*TORSO, NULL: not asked) */
static int stance_round(const stance_pick_t *sp,const aw_pick_state_t *s,float dt,float speed,int *torso){
    float rate=stance_rate(s,speed);
    stance.rate=rate;
    if(torso && sp->upper[0])
        *torso=AW_PickLoopStep(&stance.upper,sp->upper,sp->ufrom,sp->ulfrom,sp->ulto,sp->uto,parts_table->rate,dt);
    return AW_PickLoopStep(&stance.clock,sp->group,sp->from,sp->lfrom,sp->lto,sp->to,parts_table->rate,dt*rate);
}
/* PLAYER-READY-MOVEMENT-39: the jump group's takeoff, or its landing, by the body's air state (AW_AnimAirFrame: the
 * progress through its jump or land group, a fall from an edge at the held air pose), AW_PickJumpFrame */
static int stance_jump(const stance_pick_t *sp,float dt,int *torso){
    const aw_anim_group_t *g;float progress=1;
    if(body_air.play.group<AW_ANIM_GROUPS && (g=&body_anim.g[body_air.play.group])->present && g->count>1)
        progress=body_air.play.phase/(float)(g->count-1);
    if(torso && sp->upper[0])
        *torso=AW_PickLoopStep(&stance.upper,sp->upper,sp->ufrom,sp->ulfrom,sp->ulto,sp->uto,parts_table->rate,dt);
    return AW_PickJumpFrame(sp->from,sp->lfrom,sp->lto,sp->to,!body_air.airborne && body_air.landing,progress);
}
/* PICKPROBE-HELD-MODEL-70: 1 = a lockpick or probe is in the right hand (the held items' kept row, parts_hand_item: no
 * catalogue read per frame; the same test as aw_security.c tool_in_hand and aw_inventory.c inv_weapon_item) */
static const aw_inventory_item_t *parts_hand_item(int kind);
static int body_right_tool(void){
    const aw_inventory_item_t *right=parts_hand_item(0);
    return right && (right->flags&AW_INV_TOOL) && (right->tool_kind==AW_TOOL_PICK || right->tool_kind==AW_TOOL_PROBE);
}
/* The body's frame for its state (PLAYER-READY-MOVEMENT-39: every state of the assembled body, one mapping: nothing
 * drawn, the fists, every weapon, the spell stance; walking, running, sneaking, turning, standing, jumping, swimming),
 * or -1 (the baked body, its torch pose, no group in the table: the body's own layout). *TORSO: the upper body's frame
 * when it plays apart from the legs (a draw, swing or put-away over a gait, a jump or a sneak; a stance's standing group
 * over a legs-only gait), -1 none. SPEED: the body's ground speed (units/s). */
static int body_stance_frame(edict_t *p,int group,float dt,float speed,int *torso){
    eval_t *v;aw_pick_state_t s,legs;aw_pick_player_t in;stance_pick_t *sp=&stance.body;
    int hand,goal,move=AW_PM_NONE,run=0,react,roll,swim,frame;float age,hit_at=-1;
    *torso=-1;
    if(!stances_cvar.value || !body_parts || !parts_table || !p || p->v.health<=0)return -1;
    /* LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67: a lit light no longer takes the weapon's stance away: the body holds the
     * weapon's stance and its left arm the light (parts_light_layer, on the renderer's pose), as the original layers the
     * torch group on the left arm over the rest (OpenMW 0.51 character.cpp, BlendMask_LeftArm, read not copied); only
     * the baked torch body (body_torch: a torch without its own held model) keeps its own pose. Since the assembled
     * body's stances (WEAPONS-57) a lit light (aw_torch 1) dropped the stance: the weapon hung in an idle arm. */
    if(body_torch)return -1;
    hand=(v=GetEdictFieldValue(p,"aw_hand_state"))?(int)v->_float:0;
    goal=(v=GetEdictFieldValue(p,"aw_hand_goal"))?(int)v->_float:0;
    swim=p->v.waterlevel>=2;
    if(group==AW_ANIM_WALK || group==AW_ANIM_RUN || group==AW_ANIM_READYWALK || group==AW_ANIM_READYRUN ||
       group==AW_ANIM_SWIM){
        /* the motion against the facing, as aw_animkit.c drive() reads an NPC's; the player's own velocity (the copy the
         * screen side gets is in steps of 16 units: PLAYER-GAIT-RATE-VELOCITY-STEPS-69) */
        float yaw=cl.viewangles[YAW]*(float)M_PI/180,fx=Q_CosRad(yaw),fy=Q_SinRad(yaw);
        float fwd=p->v.velocity[0]*fx+p->v.velocity[1]*fy,side=p->v.velocity[0]*fy-p->v.velocity[1]*fx;
        if(side*side>fwd*fwd)move=side>0?AW_PM_RIGHT:AW_PM_LEFT;else move=fwd>=0?AW_PM_FORWARD:AW_PM_BACK;
        /* PLAYER-READY-MOVEMENT-39: walk or run as the run key says (OpenMW character.cpp: isRunning), not by the speed:
         * a fast walker (Speed 100: 50 units a second) showed the run. In water the swim walk (the layout has no own
         * speed of the swim run groups yet). */
        run=!swim && ((in_speed.state&1)!=0 || aw_move_force_run);
    }
    /* READY-MAGIC-SHOWS-WEAPON-65 / PLAYER-CASTING-59 (v0.0.66): the spell stance holds no weapon: the original's spell
     * groups (idlespell, spellcast equip / unequip, the cast by the selected spell's first range) */
    /* PLAYER-ANIM-GROUPS-NOT-PLAYED-66 (v0.0.66): with the stance, the sneak (the key or ForceSneak), the turn on the
     * spot and the reaction to the last blow (hit1..5, knockdown, knockout: AW_CombatPlayerReaction) */
    memset(&in,0,sizeof(in));
    in.weapon=aw_magic_readied?AW_PW_SPELL:AW_InventoryHeldWeaponType();
    /* PICKPROBE-HELD-MODEL-70 (v0.0.73): a lockpick or probe in the right hand is the original's PickProbe type (OpenMW
     * 0.51 weapontype.cpp getActiveWeapon, read not copied): its stance is the one-handed short group's (idle1h, the
     * one-handed gaits), its use the pickprobe group (aw_animpick_rules.inc AW_PE_USE), drawn in the hand (parts_draws) */
    if(!aw_magic_readied && body_right_tool())in.weapon=AW_PW_PICKPROBE;
    /* PLAYER-PUNCH-THIRDPERSON-39 / TP-DRAW-WEAPON-LAGS-67: the bare hands rising, striking or lowering play the
     * original's handtohand group (equip, the attack by type, unequip) on the hands' clock, as a drawn weapon plays
     * its own; the ready fists keep their move groups (idlehh, walkforwardhh, runforwardhh: body_fists_ready). Since
     * the assembled body (61b64c83f, v0.0.59-dev5) the baked body's hand layers were not there and the stance pick
     * took real weapons only: in third person the fists had no draw, punch or lower (the swing heard, the body
     * still; the raised fists only after the draw clip had run out). */
    /* PLAYER-READY-MOVEMENT-39: the fists up with nothing in the right hand, ready too (HAND 2), are the hand-to-hand
     * stance of the one mapping (idlehh, walkbackhh, runlefthh, sneakrighthh, turnlefthh, jumphh); before, the ready
     * fists kept the body's own layout (idlehh, walkforwardhh, runforwardhh), forward only */
    if(in.weapon==AW_PW_NONE && (hand==1 || hand==3 || hand==4 || (hand==2 && goal==1)))in.weapon=AW_PW_HANDTOHAND;
    in.hand=hand;in.goal=goal;in.move=move;in.run=run;in.attack=AW_CombatPlayerAttackType();in.swim=swim;
    /* PLAYER-READY-MOVEMENT-39: in the air, and landing while standing (a gait takes over from a landing, OpenMW
     * character.cpp: a move state clears the jump state) */
    in.air=body_air.airborne || (body_air.landing && move==AW_PM_NONE);
    in.sneak=AW_MoveSneaking() || aw_move_force_sneak;in.turn=body_turn(move,dt);
    react=AW_CombatPlayerReaction(&age,&roll);
    /* PLAYER-READY-MOVEMENT-39: a hit's recovery plays once (OpenMW refreshHitRecoilAnims: the hit state ends with its
     * group). The fight answers a hit for as long as the player's fight sheet lives, its age growing; the hit whose
     * group has ended is not picked again. Before, it was picked every frame, found over, and the stance picked after
     * it: the stance's clock went back to its start twice a frame, so every gait of a drawn weapon showed its first frame
     * (the body glided) from the first blow taken until the fight sheet ended. */
    if(react==1){
        hit_at=(float)sv.time-age;
        if(stance.hit_seen && hit_at-stance.hit_over<.01f && stance.hit_over-hit_at<.01f)react=0;
    }
    in.react=react==1?AW_PE_HIT:react==2?AW_PE_KNOCKDOWN:react==3?AW_PE_KNOCKOUT:0;in.roll=roll;
again:
    if(!AW_PickPlayerBody(&in,&s)){sp->picked=0;return -1;}
    if(aw_magic_readied)s.range=(unsigned char)(aw_magic_cast_range>=0 && aw_magic_cast_range<3?aw_magic_cast_range:AW_PR_TARGET);
    if(!stance_pick(sp,&s)){
        /* no hit group in the table: the stance (and this hit counts as played) */
        if(in.react==AW_PE_HIT){stance.hit_over=hit_at;stance.hit_seen=1;in.react=0;goto again;}
        return -1;
    }
    if(s.event==AW_PE_HIT || s.event==AW_PE_KNOCKDOWN || s.event==AW_PE_KNOCKOUT){
        /* the reaction from the moment of the blow (or of going down), at the table's rate: a hit plays once and then
         * gives way to the stance; a knockdown holds its last frame until the player gets up; a knockout loops from its
         * "loop start" while the player is out */
        float f=(float)sp->from+age*(parts_table->rate>0?parts_table->rate:15);
        if(s.event==AW_PE_HIT && f>(float)sp->to){stance.hit_over=hit_at;stance.hit_seen=1;in.react=0;goto again;}
        if(s.event==AW_PE_KNOCKOUT && sp->lfrom>sp->from && sp->lfrom<sp->to && f>(float)sp->to)
            f=(float)(sp->lfrom+(int)(f-(float)sp->lfrom)%(sp->to-sp->lfrom));   /* whole frames: no libm */
        return f>(float)sp->to?sp->to:(int)f;
    }
    switch(s.event){
    case AW_PE_EQUIP:case AW_PE_UNEQUIP:case AW_PE_ATTACK:
        frame=sp->from+(int)((s.event==AW_PE_EQUIP?hand_fraction(p,AW_HAND_DRAW):s.event==AW_PE_UNEQUIP?
                              hand_fraction(p,AW_HAND_LOWER):hand_fraction(p,AW_HAND_PUNCH))*(float)(sp->to-sp->from)+.5f);
        /* ATTACK-TYPE-ANIMS-62: the body's swing for its line (dbg camera swings; one test a frame while off) */
        if(s.event==AW_PE_ATTACK && swings_on)swing_note_body(sp->group,sp->start,frame);
        /* PLAYER-READY-MOVEMENT-39: over a gait, a turn, a sneak or a jump the draw, swing or put-away is the upper body's;
         * the legs go on with their own group (AW_PickPlayerLegs). Before, the swing posed the whole body: the legs
         * stopped while the body went on */
        if(AW_PickPlayerLegs(&in,&s,&legs) && stance_pick(&stance.legs,&legs)){
            *torso=frame;stance.legs_layered++;
            return legs.event==AW_PE_JUMP?stance_jump(&stance.legs,dt,NULL):stance_round(&stance.legs,&legs,dt,speed,NULL);
        }
        return frame;
    case AW_PE_JUMP:return stance_jump(sp,dt,torso);
    default:return stance_round(sp,&s,dt,speed,torso);
    }
}
/* REGRESSION PLAYER-READY-MOVEMENT-39 end */
/* ---- the body's animation state across camera and control changes (PLAYER-VANITY-WALK-STUCK-67) ----
 * The maintainer, 18 November 2026, on the v0.0.67-dev2 image: after the idle vanity orbit (also after view switches,
 * perhaps noclip) the player's walk and run no longer played in third person (the body glided, small jerks, as if the
 * group restarted every frame) while attacks, the sneak and swimming still played; a map load brought them back. A
 * load re-makes the body's animation state; a camera or control change did not. Now every change of what that state
 * lives through (aw_view.h aw_view_body_sig_t: the view mode, noclip, swimming, a menu or dialogue over play, the body
 * drawn or not) restarts it as a load does: the move group, the jump and landing state, the weapon stance's pick and
 * clock, the turn on the spot. The restarts, and the move group's and the air state's changes a second (a group
 * restarted every frame shows there), are in "dbg camera". */
static aw_view_body_sig_t body_sig;
static int body_restart_on=1;   /* dbg camera motion restart on/off (not saved): off = the earlier way, for comparison */
static struct {unsigned long restarts,switches,air_flips,window_switches,window_air,rate_switches,rate_air;double window;
               int last_group,last_air;float speed;char why[24];} motion;
static void body_motion_restart(const char *why) {
    AW_ViewBodyRestart(&body_play,&body_air);
    /* the picks and their clocks (PLAYER-READY-MOVEMENT-39); the hit already played stays played */
    memset(&stance.body,0,sizeof(stance.body));memset(&stance.legs,0,sizeof(stance.legs));
    memset(&stance.clock,0,sizeof(stance.clock));memset(&stance.upper,0,sizeof(stance.upper));stance.resets++;
    memset(&turn,0,sizeof(turn));
    motion.restarts++;strncpy(motion.why,why,sizeof(motion.why)-1);motion.why[sizeof(motion.why)-1]=0;
}
/* once a frame, after the view's own changes (AW_ViewFrame): a change of the signature restarts the body's animation */
static void body_motion_check(edict_t *p) {
    aw_view_body_sig_t now,was=body_sig;
    memset(&now,0,sizeof(now));
    now.valid=1;now.mode=view.mode;now.movetype=p?(int)p->v.movetype:-1;now.swimming=p && p->v.waterlevel>=2;
    now.playing=key_dest==key_game && !con_forcedup;now.drawn=owned;
    /* DEATH-VIEW-FULL-SCREEN-79: the fall that is drawn plays on through a menu, the console or the water: the question and
     * the Arena's result count from the body that lies, and it stays down. The signature is kept up to date, and the change
     * back to a living player's view restarts the animation as ever. */
    if(AW_ViewBodySigChanged(&body_sig,&now) && body_restart_on &&
       !(death.stage!=AW_DEATH_NONE && body_play.group==AW_ANIM_DEATH))
        body_motion_restart(!was.valid?"map":was.mode!=now.mode?"view":was.movetype!=now.movetype?"movetype":
                            was.swimming!=now.swimming?"water":was.playing!=now.playing?"menu":"drawn");
}
/* the body's move group and air state, counted a second at a time (the diagnosis of a group restarted every frame) */
static void body_motion_count(int air,float speed) {
    if(body_play.group!=motion.last_group){motion.switches++;motion.window_switches++;motion.last_group=body_play.group;}
    if((air>=0)!=motion.last_air){motion.air_flips++;motion.window_air++;motion.last_air=air>=0;}
    motion.speed=speed;
    if(realtime-motion.window>=1 || realtime<motion.window){
        motion.rate_switches=motion.window_switches;motion.rate_air=motion.window_air;
        motion.window_switches=motion.window_air=0;motion.window=realtime;
    }
}
/* the assembled body's drawn weight and height: the race's of its recipe, the werewolf's at the player's own race's
 * (WEREWOLF-RACE-SCALE-68, were_own_scale) */
static void body_scale(float *weight,float *height) {
    *weight=parts.weight;*height=parts.height;
    if(parts_were)(void)were_own_scale(weight,height);
}
float AW_ViewRaceHeight(void) {
    float w,h;body_scale(&w,&h);
    return body_parts && h>.5f && h<2?h:1;
}
/* ACTOR-STORM-POSE-51 (v0.0.70): the player's own body in third person shields its eyes in a storm as every person does
 * (aw_animkit.c storm_step, the same rule: aw_weather.h AW_WeatherStormPoseStep): its clock stepped with the body's
 * frame (AW_ViewBody), its frame read by the renderer (player_storm_layer, aw_items.c aw_items_player_storm) and by the
 * held items (parts_draws), so a light or a shield on the left arm stays in the hand. Not yet in first person (the
 * original's first-person arms have the group too, xbase_anim.1st.kf), not with a weapon or a spell ready, swimming,
 * dead or on the werewolf. 12 bytes, no game state. */
static aw_storm_pose_t body_storm;static int body_storm_frame=-1;
int AW_ItemsStormFrame(const void *skel_table,int frame);   /* aw_items.c */
static int body_storm_roots(int roots[3]) {
    int neck;
    if(!parts_table)return 0;
    roots[0]=AW_SkelLeftArmRoot(parts_table,parts.shield_bone,parts.weapon_bone);
    roots[1]=AW_SkelRightArmRoot(parts_table,parts.shield_bone,parts.weapon_bone);
    if(roots[0]<0 || roots[1]<0 || (neck=parts_table->parent[roots[0]])<0 || neck!=parts_table->parent[roots[1]] ||
       parts_table->parent[neck]<=0)return 0;
    roots[2]=parts_table->parent[neck];
    return 1;
}
/* the table the storm group's keys were looked up on (at file scope since v0.0.76, as tag_posed_table) */
static const aw_skel_table_t *storm_keyed_table;
static void body_storm_step(edict_t *p,float dt) {
    static int k[4]={-1,-1,-1,-1};   /* the group's keys, looked up once a table */
    float dir[2];int g,want,roots[3],storm;eval_t *goal;aw_skel_group_t gg;
    body_storm_frame=-1;
    storm=AW_WeatherStorm(dir);
    if(!storm && !body_storm.on)return;   /* no storm and no pose to finish: nothing looked up (the usual frame) */
    if(!body_parts || !parts_table || parts_were || !body_storm_roots(roots)){body_storm.on=0;return;}
    if(storm_keyed_table!=parts_table){
        storm_keyed_table=parts_table;k[0]=-1;
        if((g=AW_SkelGroup(parts_table,"idlestorm"))>=0){
            AW_SkelGroupAt(parts_table,g,&gg);
            k[0]=(int)gg.first;k[3]=(int)gg.last;
            if((k[1]=AW_SkelKeyFrame(parts_table,g,"loop start"))<0)k[1]=k[0];
            if((k[2]=AW_SkelKeyFrame(parts_table,g,"loop stop"))<0)k[2]=k[3];
        }
    }
    if(k[0]<0){body_storm.on=0;return;}
    goal=p?GetEdictFieldValue(p,"aw_hand_goal"):NULL;
    if(!chase_active.value || death.stage!=AW_DEATH_NONE || !p || p->v.health<=0 || p->v.waterlevel>=2 ||
       (goal && goal->_float==1) || aw_magic_readied || !AW_ItemsStormFrame(parts_table,body.frame))want=AW_STORM_POSE_CUT;
    else want=storm && AW_WeatherFacesStorm(body.angles[YAW]+90,dir)?AW_STORM_POSE_PLAY:AW_STORM_POSE_END;
    body_storm_frame=AW_WeatherStormPoseStep(&body_storm,want,dt,k[0],k[1],k[2],k[3],parts_table->rate);
}
/* aw_items.c aw_items_player_storm: the body's parts in the storm pose while it plays */
static int player_storm_layer(const model_t *m,const void *skel_table,int frame,float *layer_frame,int roots[3]) {
    if(body_storm_frame<0 || !body_parts || !parts_table || skel_table!=(const void *)parts_table || !m ||
       !parts_in_use(m) || frame!=body.frame || !body_storm_roots(roots))return 0;
    *layer_frame=(float)body_storm_frame;
    return 1;
}
/* PLAYER-READY-MOVEMENT-39: the body's upper half on its own frame (stance.torso: a draw, swing or put-away over the
 * legs' gait, a stance's standing group over a legs-only gait), asked by the renderer for every skeletal entity it draws
 * (r_alias.c R_AliasTorsoLayer, through aw_animkit.c torso_render): the body and its parts drawn this frame, the root
 * the torso (Bip01 Spine2, the bone both arms' roots hang from: OpenMW's upper body from Bip01 Spine1, whose lean our
 * stick figure's Spine2 carries); the held items are posed the same way (parts_draws) */
static int player_torso_layer(const entity_t *e,float *layer_frame,int *root) {
    int roots[3];
    if(stance.torso<0 || !body_parts || !parts_table || stance.torso>=parts_table->frames || !e ||
       (e!=&body && (e<part_ents || e>=part_ents+AW_PARTS_MAX)) || e->frame!=body.frame || !body_storm_roots(roots))
        return 0;
    *layer_frame=(float)stance.torso;*root=roots[2];
    return 1;
}
entity_t *AW_ViewBody(entity_t *ent) {
    float speed=0,rate=1,dt=(float)host_frametime;int group,block=-1,air,fists,layer;edict_t *p=local_player();
    held_visible=0;held_cursor=held_draw_count=0;
    /* the orbit: the player is not there; a shot started in third person keeps the body standing in its view */
    if(!owned || !body_ready() || (orbit.active && !orbit.body))return NULL;
    if(AW_Vanished(p))return NULL;   /* dbg vanish: no body and so no shadow in any view (DBG-VANISH-72) */
    fists=body_fists_ready(p);
    if(dt<0)dt=0;
    if(dt>.25f)dt=.25f;
    if(death.stage!=AW_DEATH_NONE)group=AW_ANIM_DEATH;
    else{
        /* PLAYER-GAIT-RATE-VELOCITY-STEPS-69: the body's speed is the local player's own velocity (the server edict).
         * cl.velocity is the copy the server sends in steps of 16 units, truncated (sv_main.c velocity/16 in a byte,
         * cl_parse.c x16): a sneak at 40.7 read as 32, a walk at 54.3 as 48, so every gait played a tenth to a fifth too
         * slowly for the ground covered. The copy only when there is no local edict. */
        const float *v=p?p->v.velocity:cl.velocity;
        speed=(float)sqrt(v[0]*v[0]+v[1]*v[1]+(p && p->v.waterlevel>=2?v[2]*v[2]:0));
        group=AW_AnimPlayerMoveGroup(&body_anim,speed,p && p->v.waterlevel>=2,fists,&rate);
    }
    body=*ent;body.model=body_model;
    body.frame=AW_AnimPlayerAdvance(&body_anim,&body_play,group,dt,rate);
    air=AW_AnimAirFrame(&body_anim,&body_air,
        death.stage==AW_DEATH_NONE && p && p->v.movetype==MOVETYPE_WALK && p->v.waterlevel<2,
        p && !((int)p->v.flags&FL_ONGROUND),p && p->v.velocity[2]>0,fists,dt);
    if(air>=0)body.frame=air;
    body_motion_count(air,speed);
    if(death.stage==AW_DEATH_NONE && (layer=body_hand_layer(p,body.frame))>=0)body.frame=layer;
    /* PLAYER-READY-MOVEMENT-39: the stance's frame, and its upper body's when it plays apart (player_torso_layer) */
    stance.torso=-1;
    if(death.stage!=AW_DEATH_NONE || (layer=body_stance_frame(p,group,dt,speed,&stance.torso))<0)stance.torso=-1;
    else body.frame=layer;
    if(death.stage==AW_DEATH_NONE && (block=body_block_frame(dt))>=0){body.frame=block;stance.torso=-1;}
    /* the assembled body's frame is a frame of its table (every part draws it); the baked body's one of its own */
    if(body.frame<0 || body.frame>=(body_parts && parts_table?parts_table->frames:body_model->numframes))body.frame=0;
    /* Converted characters face local +Y; Quake yaw 0 is +X (world.qc aw_npc_idle). */
    body.angles[PITCH]=0;body.angles[ROLL]=0;
    body.angles[YAW]=(death.stage!=AW_DEATH_NONE?death_angles[YAW]:view.mode==AW_VIEW_PREVIEW || view.mode==AW_VIEW_VANITY?anchor[YAW]:cl.viewangles[YAW])-90;
    body_storm_step(p,dt);   /* ACTOR-STORM-POSE-51: on the frame and the facing just set */
    body.origin[2]=ent->origin[2]-feet();
    body.colormap=vid.colormap;body.skinnum=0;body.efrag=NULL;body.topnode=NULL;body.aw_sprite_scale=1;
    body.effects&=~AW_EF_ALIAS_SCALE;body.aw_alias_zscale=0;
    if(body_parts){
        /* the parts are built at the unit scale; the race's own weight (x, y) and height (z) here, after posing, as
         * the original scales the whole actor (aw_skel.h: a non-uniform scale does not commute with the bones); the
         * werewolf at the player's own race's (WEREWOLF-RACE-SCALE-68) */
        float w,h;body_scale(&w,&h);
        body.effects|=AW_EF_ALIAS_SCALE;body.aw_sprite_scale=w;body.aw_alias_zscale=h;
    }
    return &body;
}

/* The assembled body's other parts and its held items: the weapon in the right hand while it is drawn, the shield on
 * the left arm whenever one is worn, except while a two-handed weapon is drawn (rule from OpenMW
 * actoranimation.cpp updateCarriedLeftVisible, read not copied: no sheathing by default; the original shows no
 * weapon at the hip). Each item on its bone of the table posed at the body's frame (AW_SkelBoneTag, as the skeletal
 * NPCs' items: aw_items.c skel_rows). */
/* The held items' rows, read from the catalogue only when the id in a hand changes (a catalogue read is a disk
 * read: per frame it cost the frame rate and set off the emulator's disk stall). */
static struct {char id[64];int have;aw_inventory_item_t item;} parts_hand[2];
static const aw_inventory_item_t *parts_hand_item(int kind) {
    const char *id=AW_InventoryHeldId(kind?AW_SLOT_LEFT:AW_SLOT_RIGHT);
    if(strcmp(parts_hand[kind].id,id)){
        Q_strncpy(parts_hand[kind].id,(char *)id,63);parts_hand[kind].id[63]=0;
        parts_hand[kind].have=id[0] && AW_InventoryHeldItem(kind?AW_SLOT_LEFT:AW_SLOT_RIGHT,&parts_hand[kind].item);
    }
    return parts_hand[kind].have?&parts_hand[kind].item:NULL;
}
/* HELD-LIGHT-OWN-MODEL-61: a held candle, candlestick or lantern on the assembled body: the left arm on the table's
 * "torch" group (as a skeletal guard holds his torch, aw_items.c AW_ItemsTorchLayer: the group's frames in turn with
 * the body's), the light's own item model on the shield bone at its carried-light place, its flames from it. */
/* the table the arm's root and the torch group were looked up on (at file scope since v0.0.76, as tag_posed_table) */
static const aw_skel_table_t *light_seen_table;
static int parts_light_layer(int frame,float *layer_frame,int *root) {
    /* the arm's root and the group's frames looked up once per table (asked for every part drawn) */
    static int arm=-1,first,span;
    if(!parts_table)return 0;
    if(light_seen_table!=parts_table){
        aw_skel_group_t g;int i;
        light_seen_table=parts_table;span=0;
        arm=AW_SkelLeftArmRoot(parts_table,parts.shield_bone,parts.weapon_bone);
        if(arm>=0 && (i=AW_SkelGroup(parts_table,"torch"))>=0){
            AW_SkelGroupAt(parts_table,i,&g);first=(int)g.first;span=(int)(g.last-g.first)+1;
        }
    }
    if(arm<0 || span<1)return 0;
    *root=arm;
    *layer_frame=(float)(first+(unsigned)(frame<0?0:frame)%(unsigned)span);
    return 1;
}
/* aw_items.c aw_items_player_layer: the renderer poses the body's parts so while the light is held in third person */
static int player_light_layer(const model_t *m,const void *skel_table,int frame,float *layer_frame,int *root) {
    extern int r_framecount;
    static int asked=-1,held;      /* the held light asked once a frame, not once per drawn part */
    /* LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67: the first-person arms with a one-handed weapon and the light: their left
     * arm on the light stance (hand_parts_left_light), every part of them at the frame drawn */
    if(m && skel_table && skel_table==(const void *)hparts_table && hparts_shown && hparts_left_layer>=0 &&
       hparts_left_root>=0 && frame==hparts_frame && hparts_in_use(m)){
        *layer_frame=(float)hparts_left_layer;*root=hparts_left_root;return 1;
    }
    if(!body_parts || !parts_table || skel_table!=(const void *)parts_table || !m || !chase_active.value ||
       !parts_in_use(m) || parts_were)return 0;   /* WEREWOLF-BODY-63: no light is held on the werewolf */
    /* the light in the hand, lit or put out (LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67) */
    if(asked!=r_framecount){asked=r_framecount;held=AW_HeldLightShown()!=NULL;}
    return held && parts_light_layer(frame,layer_frame,root);
}
static model_t *held_light_model;            /* the held light's model drawn this frame (NULL none) */
static float held_light_place[6];            /* its origin and alias angles */
/* the host frame (realtime) it was placed in: the body's items are placed when the client relinks its entities, before
 * the frame's render, so the render's own counter is one ahead of it by then */
static double held_light_time=-1;
/* The body's bones as the renderer draws them this frame (r_alias.c AW_SkelEntityKey): a held light's layer on the left
 * arm (LAYERED: LAYER from ROOT), the storm pose's on the torso and the right arm (ACTOR-STORM-POSE-51), or the upper
 * body on its own frame (PLAYER-READY-MOVEMENT-39: player_torso_layer; a draw is upper-body work, which stops the storm
 * pose), for the held items and the light's measure (dbg camera held) */
static void parts_pose(float world[][3][4],int layered,float layer,int root) {
    int sroots[3];
    if((stance.torso>=0 || body_storm_frame>=0) && body_storm_roots(sroots)){
        float layers[AW_SKEL_LAYERS];int roots[AW_SKEL_LAYERS];
        if(stance.torso>=0){
            layers[0]=layered?layer:0;roots[0]=layered?root:-1;layers[1]=0;roots[1]=-1;
            layers[2]=(float)stance.torso;roots[2]=sroots[2];
        }else{
            /* shielding its eyes the body is drawn with idlestorm on its torso and right arm (player_storm_layer), so
             * the items are posed so too: the left arm keeps the light's layer, else the body's own frame */
            layers[0]=layered?layer:(float)body.frame;roots[0]=layered?root:sroots[0];
            layers[1]=layers[2]=(float)body_storm_frame;roots[1]=sroots[1];roots[2]=sroots[2];
        }
        AW_SkelPoseLayers(parts_table,(float)body.frame,AW_SKEL_LAYERS,layers,roots,world);
    }
    else if(layered)AW_SkelPoseLayer(parts_table,(float)body.frame,layer,root,world);
    else AW_SkelPose(parts_table,(float)body.frame,world);
}
/* the table of the body's bones posed last for its items (at file scope since v0.0.76, as tag_posed_table) */
static const aw_skel_table_t *parts_posed_table;
/* the animation table store's slot T about to hold another table (aw_skel_release.c AW_SkelRebound, v0.0.76; NULL every
 * slot): what was looked up, posed or picked on it is not the new table's. The body's and the arms' tables themselves
 * (parts_table, hparts_table) are in use while their parts are pinned, so their slots are never given to another. */
void AW_ViewTableForget(const void *t);
void AW_ViewTableForget(const void *t) {
    if(!t || (const void *)tag_posed_table==t)tag_posed_table=NULL;
    if(!t || (const void *)storm_keyed_table==t)storm_keyed_table=NULL;
    if(!t || (const void *)light_seen_table==t)light_seen_table=NULL;
    if(!t || (const void *)parts_posed_table==t)parts_posed_table=NULL;
    if(!t || (const void *)hparts_left_table==t)hparts_left_table=NULL;
    if(!t || (const void *)swing_table==t)swing_table=NULL;   /* ATTACK-TYPE-ANIMS-62: its swing groups looked up again */
    if(!t || (const void *)stance.body.table==t){stance.body.picked=0;stance.body.table=NULL;}
    if(!t || (const void *)stance.legs.table==t){stance.legs.picked=0;stance.legs.table=NULL;}
}
static void parts_draws(edict_t *p) {
    static float world[AW_SKEL_MAX_BONES][3][4];static int posed_frame=-1;
    static float posed_layer=-1;static int posed_storm=-1;   /* ACTOR-STORM-POSE-51: the storm frame posed with */
    static int posed_torso=-1;                               /* PLAYER-READY-MOVEMENT-39: the upper body's frame */
    eval_t *goal;int i,kind,drawn,bone,root=-1,layered=0;float tag[6],scale[3],layer=-1;
    const aw_inventory_item_t *right,*item;const aw_held_light_t *light;
    held_light_model=NULL;
    for(i=1;i<parts.count && held_draw_count<AW_PARTS_MAX;i++){
        part_ents[i]=body;part_ents[i].model=part_models[i];
        held_draws[held_draw_count++]=&part_ents[i];
    }
    /* WEREWOLF-BODY-63: nothing is held on the werewolf (the change takes every item off; with the robe worn by hand,
     * dbg give werewolfrobe, a weapon or light still equipped is not drawn either) */
    if(!p || p->v.health<=0 || p->v.waterlevel>=2 || !parts_table || parts_were)return;
    goal=GetEdictFieldValue(p,"aw_hand_goal");
    drawn=goal && AW_HandShowsWeapon(goal->_float==1,aw_magic_readied);   /* the spell stance: no weapon in the hand */
    right=parts_hand_item(0);
    scale[0]=scale[1]=parts.weight*.25f;scale[2]=parts.height*.25f;
    /* LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67: the light in the left hand while it is held, lit or put out (its flames
     * and light only when lit), beside the weapon in the right */
    light=AW_HeldLightShown();
    if(light)layered=parts_light_layer(body.frame,&layer,&root);
    for(kind=0;kind<2;kind++){
        model_t *model;entity_t *out=&inventory_held[kind];
        bone=kind?parts.shield_bone:parts.weapon_bone;
        if(bone<0 || bone>=parts_table->bones)continue;
        if(kind && light){
            model=Mod_ForName((char *)light->model,false);
            if(!model || model->type!=mod_alias || !Cache_Check(&model->cache))continue;
        }else{
            if(!kind){if(!drawn || !right)continue;item=right;}
            /* READY-MAGIC-SHOWS-WEAPON-65 (v0.0.66): the shield is put away while magic is ready, as for a drawn
             * two-handed weapon (AW_HandCarriesLeft; OpenMW: the spell is a two-handed draw) */
            else if(!(item=parts_hand_item(1)) || item->category!=AW_INV_ARMOUR || item->subtype!=8 ||
                    !AW_HandCarriesLeft(aw_magic_readied) || (drawn && right && AW_TWO_HANDED(right->weapon)))continue;
            if(!item->model[0])continue;
            model=Mod_ForName((char *)item->model,false);
            if(!model || model->type!=mod_alias || !Cache_Check(&model->cache))continue;
        }
        if(parts_posed_table!=parts_table || posed_frame!=body.frame || posed_layer!=(layered?layer:-1) ||
           posed_storm!=body_storm_frame || posed_torso!=stance.torso){
            parts_pose(world,layered,layer,root);   /* as the renderer draws the body (ACTOR-STORM-POSE-51, PLAYER-READY-MOVEMENT-39) */
            parts_posed_table=parts_table;posed_frame=body.frame;posed_layer=layered?layer:-1;posed_storm=body_storm_frame;
            posed_torso=stance.torso;
        }
        AW_SkelBoneTag((const float (*)[4])world[bone],scale,tag);
        *out=body;out->model=model;out->frame=0;out->effects&=~AW_EF_ALIAS_SCALE;out->aw_alias_zscale=0;out->aw_sprite_scale=1;
        AW_ItemsPose(tag,body.origin,body.angles[YAW],out->origin,out->angles);
        if(kind && light){
            float origin[3],angles[3];
            VectorCopy(out->origin,origin);VectorCopy(out->angles,angles);
            AW_BlockCompose(origin,angles,light->offset,out->origin,out->angles);
            held_light_model=model;
            memcpy(held_light_place,out->origin,3*sizeof(float));memcpy(held_light_place+3,out->angles,3*sizeof(float));
            held_light_time=realtime;
        }
        held_draws[held_draw_count++]=out;
    }
}
/* aw_torch.h aw_view_held_flames / aw_view_held_light: the third-person held light's flames and light place */
/* placed in this host frame (the flames), or in the previous one too (SLACK: the light, set before this frame's relink) */
static int held_light_placed(int slack) {
    return held_light_model && held_light_time>=0 && (held_light_time==realtime || (slack && realtime-held_light_time<.25));
}
static int view_held_flames(vec3_t out[AW_HELD_FLAMES]) {
    const aw_held_light_t *light=AW_HeldLight();vec3_t forward,right,up,angles;int i,j;
    if(!light || !owned || !chase_active.value || !held_light_placed(0))return 0;
    memcpy(angles,held_light_place+3,3*sizeof(float));angles[PITCH]=-angles[PITCH];
    AngleVectors(angles,forward,right,up);
    for(i=0;i<light->flames && i<AW_HELD_FLAMES;i++)
        for(j=0;j<3;j++)out[i][j]=held_light_place[j]+light->flame[i][0]*forward[j]-light->flame[i][1]*right[j]+
                                  light->flame[i][2]*up[j];
    return i;
}
static int view_held_light(vec3_t out) {
    const aw_held_light_t *light;vec3_t forward,right,up,angles;edict_t *p=local_player();trace_t t;int j;
    if(!p || !(light=AW_HeldLight()) || !owned || !chase_active.value || !held_light_placed(1))return 0;
    /* from its first flame; a light without one (the paper lantern) from its model's place */
    memcpy(out,held_light_place,3*sizeof(float));
    if(light->flames){
        memcpy(angles,held_light_place+3,3*sizeof(float));angles[PITCH]=-angles[PITCH];
        AngleVectors(angles,forward,right,up);
        for(j=0;j<3;j++)out[j]+=light->flame[0][0]*forward[j]-light->flame[0][1]*right[j]+light->flame[0][2]*up[j];
    }
    if(SV_PointContents(out)!=CONTENTS_EMPTY)return 0;
    t=SV_Move(p->v.origin,vec3_origin,vec3_origin,out,MOVE_NOMONSTERS,p);
    return !t.startsolid && !t.allsolid && t.fraction==1;
}
static entity_t *view_held(entity_t *draw) {
    edict_t *p=local_player();eval_t *goal;int kind;float tag[6];aw_inventory_item_t item,right;
    if(draw!=&body)return NULL;
    if(!held_cursor && body_parts){held_draw_count=0;parts_draws(p);}
    else if(!held_cursor){
        held_draw_count=0;
        goal=p?GetEdictFieldValue(p,"aw_hand_goal"):NULL;
        if(p && goal && AW_HandShowsWeapon(goal->_float==1,aw_magic_readied) && p->v.health>0 && p->v.waterlevel<2 && AW_ViewEquipmentReady()){
            int have_right=AW_InventoryHeldItem(AW_SLOT_RIGHT,&right);   /* as the assembled body (parts_hand_item) */
            for(kind=0;kind<2 && held_draw_count<2;kind++){
                model_t *model;entity_t *out=&inventory_held[kind];
                if(kind && (body_torch || !have_right || AW_TWO_HANDED(right.weapon)))continue;
                if(!AW_InventoryHeldItem(kind?AW_SLOT_LEFT:AW_SLOT_RIGHT,&item) || !item.model[0] ||
                   !AW_ItemsAliasTag(body_model,body.frame,kind,tag))continue;
                model=Mod_ForName(item.model,false);
                if(!model || model->type!=mod_alias || !Cache_Check(&model->cache))continue;
                *out=body;out->model=model;out->frame=0;
                AW_ItemsPose(tag,body.origin,body.angles[YAW],out->origin,out->angles);
                held_draws[held_draw_count++]=out;
            }
        }
        /* The body needs no cache test here: the renderer reloads it itself, and the
         * held torch only copies its frame and placement (PLAYER-TORCH-THIRDPERSON-38). */
        if(held_draw_count<2 && body_torch && held_model && AW_TorchEquipped() && held_ready() &&
           body.frame>=0 && body.frame<body_emitter.count && body.frame<held_model->numframes){
            held_body=body;held_body.model=held_model;
            held_body.frame=body.frame;
            VectorCopy(body.origin,held_body.origin);VectorCopy(body.angles,held_body.angles);
            held_visible=1;held_draws[held_draw_count++]=&held_body;
        }
    }
    if(held_cursor>=held_draw_count){held_cursor=AW_PARTS_MAX+2;return NULL;}
    return held_draws[held_cursor++];
}

static int view_torch_emitter(vec3_t out) {
    vec3_t forward,right,up;int j;edict_t *p=local_player();
    if(!owned || !chase_active.value || !held_visible || !body_torch || !p || p->v.waterlevel>=2 ||
       !AW_TorchEquipped() || !body.model || !held_model ||
       !Cache_Check(&held_model->cache) || body.frame<0 || body.frame>=body_emitter.count)return 0;
    AngleVectors(body.angles,forward,right,up);
    for(j=0;j<3;j++)out[j]=body.origin[j]+body_emitter.point[body.frame][0]*forward[j]-
        body_emitter.point[body.frame][1]*right[j]+body_emitter.point[body.frame][2]*up[j];
    return 1;
}
static int view_torch_light(vec3_t out) {
    edict_t *p=local_player();trace_t t;
    if(!p || !view_torch_emitter(out) || SV_PointContents(out)!=CONTENTS_EMPTY)return 0;
    t=SV_Move(p->v.origin,vec3_origin,vec3_origin,out,MOVE_NOMONSTERS,p);
    return !t.startsolid && !t.allsolid && t.fraction==1;
}

/* ---- the camera ---- */
static void trace(vec3_t from,vec3_t to,vec3_t out,float *fraction) {
    edict_t *p=local_player();
    if(p){
        trace_t t=SV_Move(from,vec3_origin,vec3_origin,to,MOVE_NOMONSTERS,p);
        *fraction=t.allsolid?0:t.fraction;VectorCopy(t.endpos,out);return;
    }
    {extern void TraceLine(vec3_t,vec3_t,vec3_t);vec3_t d;float a,b;
     TraceLine(from,to,out);VectorSubtract(out,from,d);a=Length(d);VectorSubtract(to,from,d);b=Length(d);
     *fraction=b>0?a/b:1;}
}
/* ---- dbg cam orbit (aw_cam.c, docs/CAMERA_MARKS.md "Orbit") ----
 * The vanity camera turned on another centre: the same placement (chase_active, the point
 * trace and obstacle pull-in below, the full view without HUD), around the entity under the
 * crosshair (followed as it moves, by its drawn frame box), an entity by its original
 * reference, or a point, at a set speed in degrees a second. While it runs the player is
 * detached from the world: noclip, Quake's god mode and notarget (combat and idle voices
 * check notarget: aw_combat.c, pr_cmds.c), hidden, held in place, and every game key goes to
 * the orbit (+/- speed, 0 holds, wheel distance, right click or Esc ends); the end restores
 * the position, view, movement and flags as they were. */
#define ORBIT_MIN_DISTANCE 8
#define ORBIT_MAX_DISTANCE 1024
int AW_ViewOrbitActive(void) {return orbit.active;}
static void orbit_focal(vec3_t out) {
    if(orbit.edict>0 && orbit.edict<cl.num_entities && cl_entities[orbit.edict].model){
        VectorAdd(cl_entities[orbit.edict].origin,orbit.offset,out);
    }else{VectorCopy(orbit.point,out);}
}
static float orbit_seconds(void) {return orbit.rate?360.0f/(orbit.rate<0?-orbit.rate:orbit.rate):0;}
static void orbit_say(void) {
    if(orbit.rate)Con_Printf("Orbit: %.0f degrees a second (one orbit %.1f s), distance %.0f.\n",orbit.rate,orbit_seconds(),orbit.distance);
    else Con_Printf("Orbit: held (speed 0), distance %.0f.\n",orbit.distance);
}
void AW_ViewOrbitSpeed(float rate) {
    if(rate<-360)rate=-360;
    if(rate>360)rate=360;
    orbit.rate=rate;if(orbit.active)orbit_say();
}
/* The camera owner's detachment, for the orbit and the shots alike: the player's state kept when no camera move runs
 * yet (AW_ViewOrbitEnd puts it back), then noclip, god, notarget, no velocity, nothing touched (SV_LinkEdict without
 * triggers) and no button held. */
static void camera_detach(edict_t *p) {
    if(!orbit.active){
        VectorCopy(p->v.origin,orbit.origin);VectorCopy(p->v.angles,orbit.angles);VectorCopy(cl.viewangles,orbit.view);
        orbit.movetype=p->v.movetype;orbit.flags=p->v.flags;orbit.anglehack=noclip_anglehack;
    }
    p->v.movetype=MOVETYPE_NOCLIP;noclip_anglehack=true;
    p->v.flags=(float)((int)p->v.flags|FL_GODMODE|FL_NOTARGET);
    VectorCopy(vec3_origin,p->v.velocity);SV_LinkEdict(p,false);
    IN_AWClearButtons();
}
/* Start (or move) the orbit: around edict EDICT (0: the fixed point) whose centre is FOCAL now,
 * the camera starting on the side the view is, at that distance (DISTANCE > 0: at DISTANCE, the gallery's turn
 * framing its whole model, NPCGALLERY-TURN-FRAMING-70). 0 = not now. */
int AW_ViewOrbitStart(int edict,const float *focal,int photo,float rate,float distance) {
    edict_t *p=local_player();vec3_t d;float flat;
    if(!p || death.stage!=AW_DEATH_NONE || p->v.health<=0){Con_Printf("Orbit: not now (no live player in a running scene).\n");return 0;}
    AW_ViewFightEnd(1);    /* one camera owner: the fight camera gives way (DBG-COMBAT-CAMERA-73) */
    camera_detach(p);      /* detached: noclip, god, notarget; the state kept unless a camera move already runs */
    orbit.kind=AW_VIEW_CAM_ORBIT;orbit.body=0;
    orbit.edict=edict>0 && edict<cl.num_entities?edict:0;
    VectorCopy(focal,orbit.point);
    if(orbit.edict){VectorSubtract(focal,cl_entities[orbit.edict].origin,orbit.offset);}else{VectorCopy(vec3_origin,orbit.offset);}
    VectorSubtract(focal,r_refdef.vieworg,d);
    orbit.distance=distance>0?distance:Length(d);
    if(orbit.distance<ORBIT_MIN_DISTANCE)orbit.distance=ORBIT_MIN_DISTANCE*4;
    if(orbit.distance>ORBIT_MAX_DISTANCE)orbit.distance=ORBIT_MAX_DISTANCE;
    flat=(float)sqrt(d[0]*d[0]+d[1]*d[1]);
    orbit.yaw=flat>.01f?(float)(Q_atan2(d[1],d[0])*180/M_PI):cl.viewangles[YAW];
    orbit.pitch=(float)(Q_atan2(-d[2],flat>.01f?flat:1)*180/M_PI);
    if(orbit.pitch>80)orbit.pitch=80;
    if(orbit.pitch<-80)orbit.pitch=-80;
    orbit.photo=photo;orbit.rate=rate;orbit.pending=0;orbit.active=1;
    orbit_say();
    Con_Printf("Orbit keys: + / - speed, 0 holds, mouse wheel distance, mouse turns, right click or Esc ends.\n");
    return 1;
}
/* ---- dbg cam pan and dbg cam track (aw_cam.c, docs/CAMERA_MARKS.md "Pan" and "Track") ----
 * Camera shots for video and demo reels, on the orbit's camera owner: one writer of the view (orbit_camera), the
 * player detached as for the orbit (camera_detach) and everything put back at the end (AW_ViewOrbitEnd). A fixed
 * camera: the view's own point and angles when the shot starts (the player's eye in first person; the camera behind
 * the player in third person, where the player's body stays drawn, standing where it was). Then the opening frame
 * held, the move along aw_cam_rules.c's timeline (an eased start and stop, a constant speed between, a function of the
 * shot's own clock), the closing frame held, and the end. The pan turns the view about its own point, as a tripod pan:
 * the position fixed, the pitch as it was; the track glides the camera along a straight line, through walls (noclip
 * for the camera only, the player stays), its heading held or turning to a camera mark's view. The clock runs while the
 * game is played (not paused, the console closed): a shot typed in the console starts when the console closes; a
 * session's command starts at once. Nothing is printed on the screen over a shot: its lines go to the console and the
 * log only (shot_say). Esc or right click ends it early. No per-frame cost when no shot runs; nothing allocated. */
extern int con_notify_quiet;
static void shot_say(const char *text) {con_notify_quiet=1;Con_Printf("%s",text);con_notify_quiet=0;}
static const char *shot_name(int kind) {return kind==AW_VIEW_CAM_PAN?"pan":"track";}
/* KIND from the view now: to TO (NULL: where it is) and turned by VIEW_TURN (pitch and yaw; NULL: held), DISTANCE
 * (degrees or units) at SPEED a second, HOLD seconds on each end frame. */
static int shot_start(int kind,const float *to,const float *view_turn,float distance,float speed,float hold,int photo) {
    edict_t *p=local_player();aw_cam_shot_t shot;char line[200];
    int keep_body=orbit.active?orbit.body:owned && view.mode!=AW_VIEW_FIRST && body_ready();
    if(!p || death.stage!=AW_DEATH_NONE || p->v.health<=0){
        Con_Printf("Camera %s: not now (no live player in a running scene).\n",shot_name(kind));return 0;
    }
    if(!AW_CamShotBegin(&shot,distance,speed,hold)){Con_Printf("Camera %s: nothing to move.\n",shot_name(kind));return 0;}
    AW_ViewFightEnd(1);    /* one camera owner: the fight camera gives way (DBG-COMBAT-CAMERA-73) */
    camera_detach(p);
    orbit.kind=kind;orbit.shot=shot;orbit.body=keep_body;
    VectorCopy(r_refdef.vieworg,orbit.from);
    VectorCopy(r_refdef.viewangles,orbit.start_angles);orbit.start_angles[ROLL]=0;
    if(orbit.start_angles[PITCH]>80)orbit.start_angles[PITCH]=80;
    if(orbit.start_angles[PITCH]<-80)orbit.start_angles[PITCH]=-80;
    if(to){VectorCopy(to,orbit.to);}else{VectorCopy(orbit.from,orbit.to);}
    orbit.turn[PITCH]=view_turn?view_turn[0]:0;orbit.turn[YAW]=view_turn?view_turn[1]:0;orbit.turn[ROLL]=0;
    orbit.photo=photo;orbit.rate=0;orbit.pending=0;orbit.active=1;
    snprintf(line,sizeof(line),"Camera %s: %.2f s held, %.2f s moving, %.2f s held: %.2f s in all; Esc or right click "
             "ends it.\n",shot_name(kind),shot.hold,AW_CamShotMoveSeconds(&shot),shot.hold,AW_CamShotSeconds(&shot));
    shot_say(line);
    return 1;
}
/* DEGREES > 0 pans to the right (clockwise seen from above), < 0 to the left. */
int AW_ViewPanStart(float degrees,float speed,float hold,int photo) {
    float view_turn[2];
    view_turn[0]=0;view_turn[1]=-degrees;  /* Quake's yaw grows to the left */
    return shot_start(AW_VIEW_CAM_PAN,NULL,view_turn,degrees<0?-degrees:degrees,speed,hold,photo);
}
int AW_ViewTrackStart(const float *to,const float *view_turn,float speed,float hold,int photo) {
    vec3_t d;
    VectorSubtract(to,r_refdef.vieworg,d);
    return shot_start(AW_VIEW_CAM_TRACK,to,view_turn,Length(d),speed,hold,photo);
}
/* NPC-FACE-GALLERY-RANKED-73: the still camera of the NPC gallery's views (aw_gallery.c): the orbit's camera owner, the
 * view held at one point and angles (shot_camera reads them as a shot that never moves), no line, no clock. */
int AW_ViewFixedStart(const float *origin,const float *angles,int photo) {
    edict_t *p=local_player();int i;
    if(!p || death.stage!=AW_DEATH_NONE || p->v.health<=0)return 0;
    if(!orbit.active || orbit.kind!=AW_VIEW_CAM_FIXED){
        camera_detach(p);
        memset(&orbit.shot,0,sizeof(orbit.shot));
        orbit.kind=AW_VIEW_CAM_FIXED;orbit.body=0;orbit.rate=0;orbit.pending=0;
    }
    for(i=0;i<3;i++){orbit.from[i]=orbit.to[i]=origin[i];orbit.start_angles[i]=angles[i];orbit.turn[i]=0;}
    orbit.photo=photo;orbit.active=1;
    return 1;
}
int AW_ViewCameraMove(void) {return orbit.active?orbit.kind:AW_VIEW_CAM_NONE;}
static void set_chase(int on);
void AW_ViewOrbitEnd(int say) {
    edict_t *p=local_player();int kind=orbit.kind,shot=orbit.active && (kind==AW_VIEW_CAM_PAN || kind==AW_VIEW_CAM_TRACK);
    int done=shot && AW_CamShotDone(&orbit.shot);char line[160];
    orbit.pending=0;
    if(!orbit.active)return;
    orbit.active=0;orbit.kind=AW_VIEW_CAM_NONE;orbit.body=0;
    if(p){
        VectorCopy(orbit.origin,p->v.origin);VectorCopy(vec3_origin,p->v.velocity);
        p->v.movetype=orbit.movetype;p->v.flags=orbit.flags;noclip_anglehack=orbit.anglehack;
        VectorCopy(orbit.view,cl.viewangles);VectorCopy(orbit.angles,p->v.angles);p->v.fixangle=1;
        SV_LinkEdict(p,false);
    }
    IN_AWClearButtons();
    set_chase(AW_ViewBehind(&view));
    if(kind==AW_VIEW_CAM_FIXED)return;      /* the gallery's still camera: its owner says what ended (aw_gallery.c) */
    if(say && !shot)Con_Printf("Orbit ended: position, view, movement and flags restored.\n");
    else if(say){
        snprintf(line,sizeof(line),"Camera %s %s: position, view, movement and flags restored.\n",shot_name(kind),
                 done?"ended":"stopped early");
        shot_say(line);
    }
}
/* dbg cam orbit mark NAME: start on what the mark's shot shows once it has arrived. */
void AW_ViewOrbitPending(int photo,float rate) {
    orbit.pending=1;orbit.pending_photo=photo;orbit.pending_rate=rate;orbit.pending_since=realtime;
}
int AW_SceneStarting(void);
static int playing(void);
/* A shot's frame: the player's view is held (the mouse does not move a shot), the clock runs while the game is played,
 * and the shot ends by itself after its closing hold. */
static void shot_frame(float dt) {
    VectorCopy(orbit.view,cl.viewangles);
    if(playing())AW_CamShotStep(&orbit.shot,dt);
    if(AW_CamShotDone(&orbit.shot))AW_ViewOrbitEnd(1);
}
/* FORCED: the game turned the player since the last frame (svc_setangle): that is the heading the end restores
 * (VIEW-VANITY-UNDOES-SET-VIEW-67), and no turn of the orbit. */
static void orbit_frame(float dt,int forced) {
    if(orbit.active && forced){VectorCopy(cl.viewangles,orbit.view);orbit.angles[YAW]=cl.viewangles[YAW];}
    /* the gallery's still camera: the player's view held, nothing moves and nothing ends it but its owner or Esc */
    if(orbit.active && orbit.kind==AW_VIEW_CAM_FIXED){VectorCopy(orbit.view,cl.viewangles);return;}
    if(orbit.active && orbit.kind!=AW_VIEW_CAM_ORBIT){shot_frame(dt);return;}
    if(orbit.pending && !orbit.active){
        int n;vec3_t focal;
        if(AW_SceneStarting() || cls.signon!=SIGNONS){orbit.pending_since=realtime;return;}
        if(realtime-orbit.pending_since<1.5)return;          /* the arrival view has been drawn */
        orbit.pending=0;
        if(AW_InspectTarget(&n,focal)>0)AW_ViewOrbitStart(n,focal,orbit.pending_photo,orbit.pending_rate,0);
        else Con_Printf("Orbit: nothing under the crosshair of the mark's shot.\n");
        return;
    }
    if(!orbit.active)return;
    /* the mouse turns the orbit; the player's own view stays as it was */
    orbit.yaw+=cl.viewangles[YAW]-orbit.view[YAW];orbit.pitch+=cl.viewangles[PITCH]-orbit.view[PITCH];
    VectorCopy(orbit.view,cl.viewangles);
    if(!cl.paused)orbit.yaw+=orbit.rate*dt;
    orbit.yaw-=360.0f*(float)floor(orbit.yaw/360.0f);
    if(orbit.pitch>80)orbit.pitch=80;
    if(orbit.pitch<-80)orbit.pitch=-80;
}
static int orbit_key(int key) {
    if(!orbit.active || key_dest!=key_game)return 0;
    /* a shot: right click or Esc ends it early; every other game key does nothing */
    if(orbit.kind!=AW_VIEW_CAM_ORBIT){if(key==K_ESCAPE || key==K_MOUSE2)AW_ViewOrbitEnd(1);return 1;}
    /* the step (aw_cam_rules.c AW_CamOrbitStep) the model gallery's - and + take too (aw_gallery.c) */
    if(key=='+' || key=='=')AW_ViewOrbitSpeed(AW_CamOrbitStep(orbit.rate,1));
    else if(key=='-')AW_ViewOrbitSpeed(AW_CamOrbitStep(orbit.rate,0));
    else if(key=='0')AW_ViewOrbitSpeed(0);
    else if(key==K_MWHEELUP || key==K_MWHEELDOWN){
        orbit.distance*=key==K_MWHEELUP?.9f:1.1f;
        if(orbit.distance<ORBIT_MIN_DISTANCE)orbit.distance=ORBIT_MIN_DISTANCE;
        if(orbit.distance>ORBIT_MAX_DISTANCE)orbit.distance=ORBIT_MAX_DISTANCE;
    }
    else if(key==K_ESCAPE || key==K_MOUSE2)AW_ViewOrbitEnd(1);
    return 1;                                                  /* every other game key: nothing */
}
/* A shot's view: the point and the angles the share of the distance covered puts it at (AW_CamShotTravel). */
static int shot_camera(void) {
    float f=AW_CamShotTravel(&orbit.shot)/orbit.shot.distance;int i;
    for(i=0;i<3;i++){
        r_refdef.vieworg[i]=orbit.from[i]+(orbit.to[i]-orbit.from[i])*f;
        r_refdef.viewangles[i]=orbit.start_angles[i]+orbit.turn[i]*f;
    }
    return 1;
}
/* The camera owner's one writer of the view: the orbit around its centre, or a shot. */
static int orbit_camera(void) {
    vec3_t focal,angles,forward,right,up,end,hit;float fraction,d;
    if(orbit.kind==AW_VIEW_CAM_FIXED){VectorCopy(orbit.from,r_refdef.vieworg);VectorCopy(orbit.start_angles,r_refdef.viewangles);return 1;}
    if(orbit.kind!=AW_VIEW_CAM_ORBIT)return shot_camera();
    orbit_focal(focal);
    angles[PITCH]=orbit.pitch;angles[YAW]=orbit.yaw;angles[ROLL]=0;
    AngleVectors(angles,forward,right,up);
    VectorMA(focal,-orbit.distance,forward,end);
    trace(focal,end,hit,&fraction);
    d=AW_ViewObstacle(orbit.distance,fraction,rules.obstacle);
    VectorMA(focal,-d,forward,r_refdef.vieworg);
    VectorCopy(angles,r_refdef.viewangles);
    return 1;
}
/* ---- dbg cam fight (aw_cam.c, aw_cam.h, docs/CAMERA_MARKS.md "Fight"; DBG-COMBAT-CAMERA-73) ----
 * An observer's camera on the player's fight, on the third-person view's placement (chase_active, the trace and the
 * obstacle pull-in) and the orbit's ownership of the view (one camera at a time: an orbit, pan or track ends it, it ends
 * them). Unlike them it detaches nothing: the player keeps his movement, keys, mouse, flags and place; the camera writes
 * the drawn view alone (r_refdef), so what he hits, sees and aims at is the server's as before (his aim follows his own
 * view angles, which the mouse turns as ever; the crosshair is hidden, as it would point from the camera). The enemy is
 * the combat state's (aw_combat.c): the actor the enemy health bar shows (AW_CombatEnemyNow), else the actor in a fight
 * slot whose target is the player, the one framed before while it fights on, else the nearest; none: the player alone.
 * Its goal and ease are aw_cam_rules.c's (AW_CamFightGoal, AW_CamFightFollow); a wall that holds the camera in to under
 * half its distance for FIGHT_FLIP_SECONDS turns it to the other side, then not again for FIGHT_FLIP_HOLD seconds.
 * Ends with dbg cam fight off, an orbit, pan or track, the player's death, a new map (New Game, a load and a door to
 * another map among them), the story taking the view to first person.
 * Off: one test a frame in first person (AW_ViewFrame; the camera, the crosshair and the HUD's checks below read the
 * flag only when the view is drawn from outside the player, one test each); nothing allocated. */
#define FIGHT_FLIP_SECONDS 1.0f
#define FIGHT_FLIP_HOLD 2.0f
#define FIGHT_PULLED_SHARE .5f
edict_t *AW_CombatEnemyNow(void);   /* aw_combat.c (not in aw_combat.h: the CHIM world stage keys that header) */
int AW_ViewFightActive(void) {return fight.active;}
/* the middle of entity N's (edict E's) box as drawn (the client's origin when it has a model, else the server's) and
 * the half of its box's diagonal */
static void fight_body(int n,edict_t *e,vec3_t centre,float *radius) {
    vec3_t half;int i;
    if(n>0 && n<cl.num_entities && cl_entities[n].model){VectorCopy(cl_entities[n].origin,centre);}
    else{VectorCopy(e->v.origin,centre);}
    for(i=0;i<3;i++){half[i]=(e->v.maxs[i]-e->v.mins[i])*.5f;centre[i]+=(e->v.maxs[i]+e->v.mins[i])*.5f;}
    *radius=(float)sqrt(DotProduct(half,half));
}
static edict_t *fight_enemy(edict_t *p) {
    edict_t *e=AW_CombatEnemyNow(),*all[32],*best=NULL;int i,n,fights;float best_d=0,d;vec3_t v;
    if(e)return e;
    n=AW_CombatFighterEdicts(all,32);
    for(i=0;i<n;i++){
        if(AW_CombatActorState(all[i])!=1)continue;
        (void)AW_CombatTargetOf(all[i],&fights);
        if(!fights)continue;
        if(NUM_FOR_EDICT(all[i])==fight.target)return all[i];   /* the one framed stays while it fights the player */
        VectorSubtract(all[i]->v.origin,p->v.origin,v);d=DotProduct(v,v);
        if(!best || d<best_d){best=all[i];best_d=d;}
    }
    return best;
}
static const char *fight_name(int n) {
    edict_t *e;
    if(n<=0 || !sv.active || n>=sv.num_edicts || (e=EDICT_NUM(n))->free || !e->v.netname)return "";
    return pr_strings+e->v.netname;
}
int AW_ViewFightStart(float distance,int photo) {
    edict_t *p=local_player();
    if(!p || death.stage!=AW_DEATH_NONE || p->v.health<=0){
        Con_Printf("Camera fight: not now (no live player in a running scene).\n");return 0;
    }
    if(!AW_StoryViewAllowed()){Con_Printf("Camera fight: not now (the story holds the first-person view).\n");return 0;}
    if(orbit.active)AW_ViewOrbitEnd(1);
    if(!fight.active){
        fight.side=1;fight.target=0;fight.placed=fight.pulled_now=0;fight.framed=fight.flips=0;fight.pulled=0;
        fight.active=1;
    }
    fight.min_distance=distance>0?distance:AW_CAM_FIGHT_DISTANCE;fight.photo=photo;
    Con_Printf("Camera fight: on, at least %.0f units from the fight%s; the player plays on; dbg cam fight off ends it.\n",
               fight.min_distance,photo?", no HUD":"");
    return 1;
}
void AW_ViewFightEnd(int say) {
    if(!fight.active)return;
    fight.active=fight.placed=0;
    if(say)Con_Printf("Camera fight: off, the view as before.\n");
}
void AW_ViewFightStatus(void) {
    const char *name;
    if(!fight.active){Con_Printf("Camera fight: not running.\n");return;}
    name=fight_name(fight.target);
    if(fight.target)Con_Printf("Camera fight: framing the player and entity %d%s%s%s\n",fight.target,*name?" (":"",name,*name?")":"");
    else Con_Printf("Camera fight: no enemy in the combat state: the player alone, from behind\n");
    Con_Printf(" camera %.0f units from the middle, yaw %.0f, pitch %.0f, the %s side; least distance %.0f%s\n",
               fight.now.distance,fight.now.yaw,fight.now.pitch,fight.side>0?"right":"left",fight.min_distance,
               fight.photo?", no HUD":"");
    Con_Printf(" enemies framed %lu, turned by a wall %lu times\n",fight.framed,fight.flips);
}
/* every frame while it runs (the end of AW_ViewFrame): the enemy, the goal, the ease, the side. 1 = it runs on (the
 * view drawn from outside the player); 0 = it ended (the player died). It counts as the player's input for the next
 * frame's idle check, so no idle (vanity) orbit takes the view from under it. */
static int fight_frame(edict_t *p,float dt) {
    edict_t *e;vec3_t you,them,d;float ry,re=0,yaw;int n;aw_cam_fight_t goal;
    if(p->v.health<=0 || death.stage!=AW_DEATH_NONE){AW_ViewFightEnd(1);return 0;}
    input_seen=1;
    e=fight_enemy(p);n=e?NUM_FOR_EDICT(e):0;
    if(n!=fight.target){if(n)fight.framed++;fight.target=n;}
    fight_body(cl.viewentity,p,you,&ry);
    VectorCopy(vec3_origin,them);VectorCopy(vec3_origin,d);
    if(e){fight_body(n,e,them,&re);VectorSubtract(them,you,d);}
    yaw=e && d[0]*d[0]+d[1]*d[1]>.01f?(float)(Q_atan2(d[1],d[0])*180/M_PI):cl.viewangles[YAW];
    /* the view's half width at distance 1 as the renderer projects it, its half height by the engine's own tangent
     * (mathlib.c Q_TanRad), as the gallery's framing (aw_cam.c AW_CamOrbitEntity) */
    if(!AW_CamFightGoal(you,e?them:NULL,yaw,ry,re,fight.side,fight.min_distance,r_refdef.horizontalFieldOfView*.5f,
                        Q_TanRad(r_refdef.fov_y*(float)(M_PI/360)),&goal))return 1;   /* a value not a number: held */
    if(!fight.placed){fight.now=goal;fight.placed=1;return 1;}
    if(!cl.paused)AW_CamFightFollow(&fight.now,&goal,dt);
    if(e && fight.pulled_now){
        fight.pulled+=dt;
        if(fight.pulled>FIGHT_FLIP_SECONDS){fight.side=-fight.side;fight.flips++;fight.pulled=-FIGHT_FLIP_HOLD;}
    }else if(fight.pulled>0)fight.pulled=0;
    else if(fight.pulled<0 && (fight.pulled+=dt)>0)fight.pulled=0;
    return 1;
}
/* the fight camera's view: from the eased goal, pulled in by a wall as the third-person view is */
static int fight_camera(void) {
    vec3_t angles,forward,right,up,focal,end,hit;float fraction,d;
    if(!fight.placed)return 0;
    VectorCopy(fight.now.focal,focal);
    angles[PITCH]=fight.now.pitch;angles[YAW]=fight.now.yaw;angles[ROLL]=0;
    AngleVectors(angles,forward,right,up);
    VectorMA(focal,-fight.now.distance,forward,end);
    trace(focal,end,hit,&fraction);
    d=AW_ViewObstacle(fight.now.distance,fraction,rules.obstacle);
    fight.pulled_now=d<fight.now.distance*FIGHT_PULLED_SHARE;
    VectorMA(focal,-d,forward,r_refdef.vieworg);
    VectorCopy(angles,r_refdef.viewangles);
    return 1;
}
/* the steepest look down of the death camera, with a wall close behind the player: past it the world turns over the body */
#define DEATH_LOOK_DOWN 75
/* DEATH-VIEW-FULL-SCREEN-79: the pitch from EYE down to the middle of the body as it is drawn: the mean of its bones, or
 * the floor under a body without them (the baked one). The distance is the one ahead of the camera: a body beside it or
 * past it (the camera pulled in by a wall behind the player) gives the steepest look down. */
static float death_body_pitch(const vec3_t eye) {
    float world[AW_SKEL_MAX_BONES][3][4],w,h,x=0,y=0,z=0,ahead;vec3_t at,heading,side,right,up;int i;
    VectorCopy(cl_entities[cl.viewentity].origin,at);at[2]-=feet();
    heading[PITCH]=heading[ROLL]=0;heading[YAW]=death_angles[YAW]-90;   /* the body's own heading (AW_ViewBody) */
    AngleVectors(heading,side,right,up);
    if(body_parts && parts.count && parts_table && body.frame>=0 && body.frame<parts_table->frames){
        AW_SkelPose(parts_table,(float)body.frame,world);
        for(i=0;i<parts_table->bones;i++){x+=world[i][0][3];y+=world[i][1][3];z+=world[i][2][3];}
        body_scale(&w,&h);
        w*=.25f/parts_table->bones;h*=.25f/parts_table->bones;
        for(i=0;i<2;i++)at[i]+=side[i]*x*w-right[i]*y*w;
        at[2]+=z*h;
    }
    VectorSubtract(at,eye,at);
    ahead=-(at[0]*right[0]+at[1]*right[1]);   /* the look's own way: the body's heading and 90 */
    return (float)(Q_atan2(-at[2],ahead>1?ahead:1)*180/M_PI);
}
/* how much of its fall the body has played, 0 to 1. Its own animation: it runs in a round of the Arena too, whose death has
 * no question and so no death.time, and the camera is never ahead of the pose that is drawn: it waits for the fall's
 * second pose. */
static float death_fallen(void) {
    const aw_anim_group_t *g=&body_anim.g[AW_ANIM_DEATH];
    if(body_play.group!=AW_ANIM_DEATH)return 0;
    if(!(g->count>1))return 1;
    return body_play.index?body_play.phase/(g->count-1):0;
}
/* what the picture shows of the fall, for the question after it (aw_view.h AW_DeathStep) */
static int death_body(void) {
    if(body_play.group!=AW_ANIM_DEATH)return AW_DEATH_BODY_NONE;
    return AW_AnimDone(&body_anim,&body_play)?AW_DEATH_BODY_LIES:AW_DEATH_BODY_FALLS;
}
int AW_ViewCamera(void) {
    vec3_t focal,angles,forward,right,up,end,hit;float fraction,d;entity_t *ent;
    if(!owned)return 0;
    if(orbit.active)return orbit_camera();
    if(fight.active && fight_camera())return 1;   /* DBG-COMBAT-CAMERA-73 */
    ent=&cl_entities[cl.viewentity];
    /* camera.cpp: the focal point mHeight above the feet (124 x 0.25), not the eye's bob */
    VectorCopy(ent->origin,focal);focal[2]+=rules.height-feet();
    if(death.stage!=AW_DEATH_NONE){VectorCopy(death_angles,angles);}
    else if(view.mode==AW_VIEW_PREVIEW || view.mode==AW_VIEW_VANITY){
        angles[PITCH]=anchor[PITCH]+view.orbit_pitch;angles[YAW]=anchor[YAW]+view.orbit_yaw;angles[ROLL]=0;
    }else{VectorCopy(cl.viewangles,angles);}
    /* PLAYER-LOOK-RANGE-ORIGINAL-76: the player's own look range (aw_look.h), as OpenMW's third-person camera takes the
     * player's pitch within its one limit (camera.cpp setPitch); 80 either way before, short of the range now */
    angles[PITCH]=AW_LOOK_CLAMP(angles[PITCH]);
    angles[ROLL]=0;
    AngleVectors(angles,forward,right,up);
    VectorMA(focal,-view.distance,forward,end);
    trace(focal,end,hit,&fraction);
    d=AW_ViewObstacle(view.distance,fraction,rules.obstacle);
    VectorMA(focal,-d,forward,r_refdef.vieworg);
    /* the death camera only: with aw_view_death 0 a player seen from behind keeps the third-person view as it is */
    if(view.mode==AW_VIEW_DEATH && death_follow_cvar.value){
        float fallen=death_fallen(),to=fallen>0?death_body_pitch(r_refdef.vieworg):0;
        if(to>DEATH_LOOK_DOWN)to=DEATH_LOOK_DOWN;
        /* never up from where the player looked: the body lies on the ground */
        if(to>angles[PITCH])angles[PITCH]=AW_DeathPitch(angles[PITCH],to,fallen,1);
    }
    VectorCopy(angles,r_refdef.viewangles);
    return 1;
}
void AW_ViewRoll(void) {if(owned)r_refdef.viewangles[ROLL]=0;}
/* The vanity orbit's full view (screen.c): only while it orbits; any input ends the orbit and brings the HUD back.
 * DEATH-VIEW-FULL-SCREEN-79: the death camera has the same view, whatever aw_vanity_fullview says: no bars and no strip
 * below the picture, from its first frame until a load, a retry or the main menu ends the death. The first-person death
 * view (aw_view_death 0, or no body in the image) keeps them, as before. The screen asks before this frame's camera step
 * (AW_ViewFrame, inside V_RenderView), so the answer is the state after that step: a dead player with no death scene yet
 * gets one in it, a living one with a scene left loses it. */
/* Whether a death that begins in this host frame gets the death camera. The screen asks before it sizes the picture and
 * begin_death in the camera step after it: worked out once a host frame, so the picture and the camera agree from the
 * first frame. A body whose parts are still loading (parts_ready gives a frame 40 ms of them) is loaded to its end here,
 * once a death: before, that death stayed in the first-person view with its bars. */
static int death_camera_frame=-1,death_camera_on;
static int death_camera(void) {
    int left=AW_PARTS_MAX;
    if(death_camera_frame!=host_framecount){
        death_camera_frame=host_framecount;
        death_camera_on=death_cvar.value!=0 && body_ready();
        while(!death_camera_on && death_cvar.value && parts_pending() && left-->0)death_camera_on=body_ready();
    }
    return death_camera_on;
}
int AW_ViewVanityFullscreen(void) {
    if(local_player() && AW_PlayerDead() && AW_StoryViewAllowed())
        return death.stage==AW_DEATH_NONE?death_camera():view.mode==AW_VIEW_DEATH;
    if(owned && orbit.active)return orbit.photo;
    if(owned && fight.active)return fight.photo;   /* dbg cam fight photo (DBG-COMBAT-CAMERA-73) */
    return owned && view.mode==AW_VIEW_VANITY && death.stage==AW_DEATH_NONE && fullview_cvar.value!=0;
}
int AW_ViewThirdPerson(void) {return owned;}
/* view.c (PHOTO-CROSSHAIR-51): the camera turns around a centre (vanity, the Toggle POV orbit, dbg cam orbit): no crosshair.
 * dbg cam fight too: its crosshair would point from the camera, not along the player's aim (DBG-COMBAT-CAMERA-73). */
static int AW_ViewOrbiting(void) {
    return owned && (orbit.active || fight.active || view.mode==AW_VIEW_VANITY || view.mode==AW_VIEW_PREVIEW);
}

/* ---- the death scene ---- */
int AW_DeathLocked(void) {return death.stage!=AW_DEATH_NONE || AW_PlayerDead();}
/* the player is dead and his body has not lain there for its pause yet */
int AW_DeathFalling(void) {return death.stage==AW_DEATH_FALLING || (death.stage==AW_DEATH_NONE && AW_PlayerDead());}
static int death_prompt_active(void) {return death.stage==AW_DEATH_ASK && !acted && key_dest==key_game;}
/* the question after a death with the save named NAME, and whether the box draws all of it: AW_UICenteredLines draws
 * three lines, 16 pixels narrower than its width (AW_ViewDraw gives it the box's less 12) */
static void death_question(const char *name,char *text,int size) {
    const char *at=strstr(load_text,"%s");
    if(at)snprintf(text,(size_t)size,"%.*s%s%s",(int)(at-load_text),load_text,name,at+2);
    else snprintf(text,(size_t)size,"%s",load_text);
}
static int death_question_fits(const char *name) {
    char text[240],line[256];const char *p=text;int n=0;
    if(strlen(load_text)+strlen(name)>=sizeof(text))return 0;
    death_question(name,text,sizeof(text));
    while(*p && n<4){p=AW_UILine(p,AW_DEATHBOX_W-12-16,line,sizeof(line));n++;}
    return n<4;
}
/* the save the question names, by the save list's name, never its map's internal ID (DEATH-BOX-SAVE-MAP-ID-79): its slot
 * and its head as a whole read found it; generation -1: a save is there, none of it checked yet (no memory, a disk
 * error), and the question has the character's name */
static aw_save_head_t death_save;
/* the question names a save its drawing has not shown yet: the keys and clicks of one input poll all come before the next
 * drawing, so a second Y or the second click of a double click would load a save the player has not read the name of */
static int death_unseen;
/* the most recent save looked up for the question: 1 when one was checked and named; 0 leaves what the question holds */
static int death_find_save(void) {
    aw_save_head_t head;char name[sizeof(save_label)];
    int slot=AW_SaveProfile()?AW_SaveLatest(AW_SaveProfile(),NULL,0):-1;
    if(slot<0)return 0;
    if(save_slot<0)save_slot=slot;
    if(!AW_SaveSlotName(AW_SaveProfile(),slot,death_question_fits,name,sizeof(name),&head) || head.generation<0)return 0;
    save_slot=slot;death_save=head;death_unseen=1;
    snprintf(save_label,sizeof(save_label),"%s",name);
    return 1;
}
static void begin_death(void) {
    int retry,saved;
    death_arena=AW_ArenaActive();
    save_slot=-1;death_save.generation=-1;death_unseen=1;snprintf(save_label,sizeof(save_label),"%s",aw_story.name);
    death_find_save();
    saved=save_slot>=0 && !death_arena;
    retry=retry_cvar.value && !death_arena && AW_CombatRetryAvailable();
    VectorCopy(cl.viewangles,death_angles);death_angles[ROLL]=0;   /* the player's own pitch (OpenMW reference frames) */
    body_play.group=255;
    /* character.cpp playRandomDeath -> useDeathCamera: third person for the death animation */
    view.orbit_yaw=view.orbit_pitch=0;
    if(death_camera())view.mode=AW_VIEW_DEATH;
    AW_DeathBegin(&death,death_seconds(),death_pause(),retry,saved);acted=0;death_mouse_x=death_mouse_y=-1;
    /* the death track (music.lua playerDied); combat plays it for a death in a fight */
    if(!AW_CombatDeathMusicPlayed())AW_MusicDeath();
    IN_AWClearButtons();
    AW_UISubtitle("","",0);      /* no speaker name or line stays on screen */
    Con_Printf("You have died.%s\n",death_arena?" (Arena)":"");
}
static void end_death(void) {
    if(death.stage!=AW_DEATH_NONE)death_over=1;
    AW_DeathEnd(&death);
    if(view.mode==AW_VIEW_DEATH)view.mode=view.primary;
}
static void choose(int choice) {
    acted=1;
    if(choice==AW_DEATH_RETRY){
        if(AW_CombatRetry()){Con_Printf("Try again: the fight restarts.\n");end_death();return;}
        Con_Printf("The fight cannot restart; choose again.\n");acted=0;return;
    }
    if(choice==AW_DEATH_LOAD){
        /* only the save the question named (aw_save.h). It changed, it is gone, or none was checked yet: the most recent
         * one is looked up and named, and that name wants a yes of its own, once it is on the screen. Never on to the
         * main menu below. */
        if(death_unseen){acted=0;return;}
        if(death_save.generation>=0 && AW_SaveReadChecked(AW_SaveProfile(),save_slot,&death_save)>0)return;
        Con_Printf(death_find_save()?"The question names the most recent save as it is now.\n":
                   "No saved game could be read now. Yes tries again.\n");
        acted=0;return;
    }
    /* No: the main menu (the menu's own "Return to main menu") */
    key_dest=key_game;Cbuf_AddText("disconnect\naw_main_menu\n");
}
/* The death box's pointer (MSGBOX-NO-CURSOR-62): shown over the box, a button under it is the selection, a click
 * chooses it; the box's geometry as AW_ViewDraw draws it. */
static int death_button_at(int px,int py) {
    return death.count<1?-1:AW_DeathBoxButtonAt(death.count,vid.width,vid.height,px,py);
}
int AW_ViewDeathMouse(int dx,int dy) {
    int i;
    if(death.stage!=AW_DEATH_ASK || key_dest!=key_game)return 0;
    if(death_mouse_x<0){death_mouse_x=vid.width/2;death_mouse_y=vid.height/2;}
    death_mouse_x+=dx;death_mouse_y+=dy;
    if(death_mouse_x<0)death_mouse_x=0;
    if(death_mouse_x>(int)vid.width-1)death_mouse_x=(int)vid.width-1;
    if(death_mouse_y<0)death_mouse_y=0;
    if(death_mouse_y>(int)vid.height-1)death_mouse_y=(int)vid.height-1;
    if((dx || dy) && (i=death_button_at(death_mouse_x,death_mouse_y))>=0)death.selection=i;
    return 1;
}
int AW_ViewKey(int key) {
    int k=0,c;
    if(orbit_key(key))return 1;
    if(death.stage!=AW_DEATH_ASK || acted || key_dest!=key_game)return 0;
    if(key==K_MOUSE1){
        int i=death_button_at(death_mouse_x,death_mouse_y);
        if(i<0)return 1;          /* a click outside the buttons does nothing */
        death.selection=i;k=3;
    }
    else if(key==K_LEFTARROW || key=='a' || key=='A')k=1;
    else if(key==K_RIGHTARROW || key==K_TAB || key=='d' || key=='D')k=2;
    else if(key==K_ENTER || key==K_SPACE || key=='e' || key=='E')k=3;
    else if(key=='y' || key=='Y')k=4;
    else if(key=='n' || key=='N')k=5;
    if(!k)return 0;
    c=AW_DeathKey(&death,k);
    if(c>=0)choose(c);
    return 1;
}
static const char *choice_label(int c) {
    if(death.count==2 && death.choice[0]==AW_DEATH_RETRY)return c==AW_DEATH_RETRY?yes_text:no_text;
    return c==AW_DEATH_LOAD?yes_text:c==AW_DEATH_MENU?no_text:"Retry fight";
}
/* the box while it is drawn (AW_ViewDraw's own test), and its frame: centred, AW_DEATHBOX_W x _H */
int AW_DeathBoxShown(void) {return death.stage==AW_DEATH_ASK && key_dest==key_game;}
static void death_box_frame(int r[4]) {
    r[2]=AW_DEATHBOX_W;r[3]=AW_DEATHBOX_H;r[0]=((int)vid.width-r[2])/2;r[1]=((int)vid.height-r[3])/2;
}
void AW_ViewDraw(void) {
    char text[240];int i,w,x,y,h,r[4],f[4],gold=AW_UIColor(223,199,144),grey=AW_UIColor(150,130,100);
    extern int scr_copyeverything;
    if(!AW_DeathBoxShown())return;
    scr_copyeverything=1;
    death_box_frame(f);x=f[0];y=f[1];w=f[2];h=f[3];
    if(death.choice[0]==AW_DEATH_RETRY)strcpy(text,"Try the fight again?");      /* AmiWind: no save to offer */
    else death_question(save_label,text,sizeof(text));
    AW_UIBox(x,y,w,h);
    AW_UICenteredLines(x+6,y+4,w-12,h-40,text);   /* above the buttons (UI-NO-SHARED-LAYOUT-67: they rose 2 rows) */
    death_unseen=0;
    for(i=0;i<death.count;i++){
        AW_DeathBoxButtonRect(death.count,i,vid.width,vid.height,r);   /* the pointer's rectangles too */
        AW_UIBox(r[0],r[1],r[2],r[3]);
        if(i==death.selection)AW_UIFill(r[0]+3,r[1]+3,r[2]-6,18,AW_UIColor(70,52,30));
        AW_UITextBox(r[0],r[1],r[2],r[3],choice_label(death.choice[i]),i==death.selection?gold:grey);
    }
    if(death_mouse_x<0){death_mouse_x=vid.width/2;death_mouse_y=vid.height/2;}
    if(!AW_UICursor(death_mouse_x,death_mouse_y)){
        AW_UIFill(death_mouse_x,death_mouse_y,2,6,gold);AW_UIFill(death_mouse_x,death_mouse_y,6,2,gold);
    }
}
/* DBG-SCREEN-NO-DEATH-BOX-74 (aw_screen.h, docs/DEBUG_SCREEN_REPORT.md): the death box in the screen report while it is
 * drawn, as window "death" (before, nothing named it: the report and the state file's screen line read "game", and the
 * step executor's "in play", while it asked whether to load the most recent save). Its frame, each button with the
 * rectangle a click takes (AW_DeathBoxButtonRect, the drawing's and death_button_at's), its label as drawn, an id by
 * what it does (button:load, button:menu, button:retry, whatever the game's words), its key (Y the first choice, N the
 * menu: AW_DeathKey), lit when the pointer is on it, selected when Enter would press it, off once a choice is made; and
 * the box's pointer. Its text comes from what the frame drew. Read only when a report is made. */
extern qboolean keydown[256];
void AW_DeathBoxPointer(int *x,int *y) {
    *x=death_mouse_x<0?(int)vid.width/2:death_mouse_x;*y=death_mouse_x<0?(int)vid.height/2:death_mouse_y;
}
unsigned long AW_DeathBoxScreenMark(void) {
    return AW_DeathBoxShown()?1UL|(unsigned long)(acted!=0)<<1|(unsigned long)death.count<<2:0UL;
}
void AW_DeathBoxScreen(const aw_screen_sink_t *k) {
    int r[4],f[4],i,px,py,under,c;const char *name,*key;
    if(!AW_DeathBoxShown())return;
    death_box_frame(f);
    if(k->window(k->report,"death",NULL,1,f)<0)return;
    AW_DeathBoxPointer(&px,&py);
    k->pointer(k->report,"death",px,py,keydown[K_MOUSE1]!=0);
    under=death_button_at(px,py);
    for(i=0;i<death.count && i<AW_DEATH_CHOICES;i++){
        c=death.choice[i];
        name=c==AW_DEATH_LOAD?"load":c==AW_DEATH_MENU?"menu":"retry";
        key=i==0?"Y":c==AW_DEATH_MENU?"N":NULL;
        AW_DeathBoxButtonRect(death.count,i,vid.width,vid.height,r);
        k->target(k->report,"death","button","button",name,r,choice_label(c),NULL,!acted,i==under,i==death.selection,key);
    }
}

/* ---- WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69 (v0.0.74): the werewolf's first-person view ----
 * As the original (aw_were_view.h, OpenMW 0.51 player.cpp 469-482): while the player is a werewolf in his own first
 * person the view is drawn with Morrowind.ini's Werewolf FOV (screen.c asks view_fov) and the werewolf's overlay over it
 * (screen.c calls view_overlay right after the world is drawn); the eye is the werewolf's first-person Camera height in
 * the form, in either view (the third person's focal point is the actor's height either way, camera.cpp). The two
 * numbers come from combat/settings.txt ("werewolf General_Werewolf_FOV", "werewolf eye_1st_ratio",
 * tools/werewolf_view.py), read at the first frame in the form; the overlay's map (gfx/werewolf-overlay.awo, 4,108 bytes)
 * is read at its first frame and kept. Nothing is read, held or drawn before the first change of form.
 * aw_werewolf_overlay 0 draws no overlay (OpenMW's [GUI] werewolf overlay setting). dbg werewolf prints all of it. */
static cvar_t were_overlay_cvar={"aw_werewolf_overlay","1",true};
extern int r_framecount;                          /* r_misc.c: the world's frame, one more each time it is drawn */
extern const unsigned char *r_texel_palette;      /* r_sky.c: the shared palette while a palette set shows another */
static struct {
    int read,fov_line,ratio_line;         /* combat/settings.txt read; its two lines found */
    float fov,ratio;                      /* the werewolf's field of view (0: none) and eye ratio (0: own eye) */
    int map_state;                        /* 0 not asked, 1 loaded, -1 not in the image */
    aw_were_overlay_t *map;
    int last_frame,texel_said,eye_in;
    unsigned long overlay_frames,eye_moves;
    long last_pixels;
    float last_ms,fov_drawn;
} were_view;
static void were_view_read(void) {
    FILE *f=NULL;char line[128],name[64];float value;
    were_view.read=1;were_view.fov=AW_WERE_VIEW_FOV_SHIPPED;were_view.ratio=0;
    if(COM_FOpenFile("combat/settings.txt",&f)<0 || !f)return;
    while(fgets(line,sizeof(line),f)){
        if(Q_sscanf(line,"werewolf %63s %f",name,&value)!=2)continue;
        if(!Q_strcasecmp(name,"General_Werewolf_FOV")){were_view.fov=value;were_view.fov_line=1;}
        else if(!Q_strcasecmp(name,"eye_1st_ratio") && value>.25f && value<4){were_view.ratio=value;were_view.ratio_line=1;}
    }
    fclose(f);
}
static int were_overlay_load(void) {
    FILE *f=NULL;int size;unsigned char *raw;aw_were_overlay_t *map;
    if(were_view.map_state)return were_view.map_state>0;
    were_view.map_state=-1;
    size=COM_FOpenFile("gfx/werewolf-overlay.awo",&f);
    if(!f)return 0;
    if(size<AW_WERE_OVERLAY_HEAD || size>AW_WERE_OVERLAY_HEAD+AW_WERE_OVERLAY_MAX*AW_WERE_OVERLAY_MAX){fclose(f);return 0;}
    raw=AW_TryMalloc(size);map=AW_TryMalloc(sizeof(*map));
    if(raw && map && fread(raw,1,size,f)==(size_t)size && AW_WereOverlayParse(raw,size,map)){were_view.map=map;map=NULL;}
    fclose(f);
    if(raw)free(raw);
    if(map)free(map);
    if(!were_view.map){Con_Printf("Werewolf overlay: gfx/werewolf-overlay.awo is not a werewolf overlay (rebuild the image).\n");return 0;}
    were_view.map_state=1;
    return 1;
}
/* 1 while the view is the werewolf's own first person */
static int were_first(void) {
    edict_t *p;
    if(!aw_move_werewolf)return 0;
    p=local_player();
    return p && AW_WereViewFirstPerson(1,owned,AW_Vanished(p),AW_ViewCameraMove()!=AW_VIEW_CAM_NONE || AW_PhotoModeActive());
}
static const char *were_first_why(void) {
    edict_t *p=local_player();
    if(!aw_move_werewolf)return "not in the form";
    if(!p)return "no game running";
    if(owned)return "the third-person camera holds the view";
    if(AW_Vanished(p))return "vanished (dbg vanish)";
    if(AW_ViewCameraMove()!=AW_VIEW_CAM_NONE)return "a debug camera holds the view";
    if(AW_PhotoModeActive())return "photo mode";
    return "the werewolf's first person";
}
/* screen.c aw_view_fov: the field of view the view is drawn with */
static float view_fov(float fov) {
    int first=were_first();
    if(first && !were_view.read)were_view_read();
    return were_view.fov_drawn=AW_WereViewFov(fov,first,were_view.fov);
}
/* screen.c aw_view_overlay: the overlay over the view just drawn, once per frame of the world */
static void view_overlay(void) {
    int first=were_first(),texel=r_texel_palette!=NULL,x,y,w,h;double t0;
    if(!first || !were_overlay_cvar.value)return;
    if(!AW_WereViewOverlayOn(first,1,were_overlay_load(),texel,r_framecount,were_view.last_frame)){
        if(texel && !were_view.texel_said){
            were_view.texel_said=1;
            Con_Printf("Werewolf overlay: not drawn while a palette set shows a palette of its own (the light table is the "
                       "shared palette's).\n");
        }
        return;
    }
    were_view.last_frame=r_framecount;
    x=r_refdef.vrect.x;y=r_refdef.vrect.y;w=r_refdef.vrect.width;h=r_refdef.vrect.height;
    if(x<0 || y<0 || x+w>(int)vid.width || y+h>(int)vid.height)return;
    t0=Sys_FloatTime();
    were_view.last_pixels=AW_WereOverlayDraw(vid.buffer,vid.rowbytes,x,y,w,h,were_view.map,host_colormap);
    were_view.last_ms=(float)((Sys_FloatTime()-t0)*1000);
    were_view.overlay_frames++;
}
/* AW_ViewFrame: the eye height of the form, set once when the view offset stands at the other form's eye */
static void were_eye_frame(edict_t *p) {
    float own,out,d;
    if(!aw_move_werewolf && !were_view.eye_in)return;
    if(!were_view.read)were_view_read();
    own=AW_CharacterEyeHeight();
    if(AW_WereViewEyeFix(p->v.view_ofs[2],own,p->v.mins[2],aw_move_werewolf!=0,were_view.ratio,&out)){
        p->v.view_ofs[2]=out;were_view.eye_moves++;
    }
    /* out of the form it is asked until the own eye stands (a knockdown's fall across the change ends first) */
    d=p->v.view_ofs[2]-(own+p->v.mins[2]);
    if(aw_move_werewolf)were_view.eye_in=1;
    else if(!(own>0) || (d<.01f && d>-.01f))were_view.eye_in=0;
}
/* dbg werewolf: the lines of the first-person view */
static void were_view_status(void) {
    extern cvar_t scr_fov;
    int first=were_first(),hud=AW_IconsWerewolfHand();edict_t *p=local_player();
    float own=AW_CharacterEyeHeight();
    if(!were_view.read)were_view_read();
    Con_Printf("  field of view: %g in the werewolf's first person (%s), the setting's %g otherwise; drawn now with %g "
               "(%s)\n",(double)AW_WereViewFov(scr_fov.value,1,were_view.fov),were_view.fov_line?
               "Morrowind.ini's Werewolf FOV, from the image":"no line in the image: Morrowind.ini's shipped 100",
               (double)scr_fov.value,(double)AW_WereViewFov(scr_fov.value,first,were_view.fov),were_first_why());
    Con_Printf("  overlay: %s; aw_werewolf_overlay %g; its picture %s; drawn over %lu frames, %ld pixels the last (%.1f ms)\n",
               !first?"off (not the werewolf's first person)":!were_overlay_cvar.value?"off (the setting)":
               were_view.map_state<0?"off (no picture in this image)":r_texel_palette?
               "off (a palette set shows a palette of its own)":"on",(double)were_overlay_cvar.value,
               were_view.map_state>0?"loaded (gfx/werewolf-overlay.awo)":were_view.map_state<0?
               "not in this image (gfx/werewolf-overlay.awo)":"not read yet",were_view.overlay_frames,were_view.last_pixels,
               (double)were_view.last_ms);
    if(were_view.map_state>0)
        Con_Printf("    the picture: %d x %d cells, colour %d %d %d (left out), %u bytes held\n",were_view.map->w,
                   were_view.map->h,were_view.map->rgb[0],were_view.map->rgb[1],were_view.map->rgb[2],
                   (unsigned)sizeof(*were_view.map));
    Con_Printf("  eye: own %.2f above the feet, in the form %.2f (%s); the view offset now %.2f above the feet; moved "
               "%lu times\n",(double)own,(double)AW_WereViewEye(own,1,were_view.ratio),were_view.ratio_line?
               "x the werewolf's first-person Camera height over the player's, from the image":
               "no line in the image: the own eye",p?(double)(p->v.view_ofs[2]-p->v.mins[2]):0.0,were_view.eye_moves);
    if(were_view.ratio_line)Con_Printf("    the ratio: %.6f\n",(double)were_view.ratio);
    Con_Printf("  HUD hand-to-hand box in the form: %s\n",hud<0?"not drawn in the form yet":hud?
               "the werewolf's hand (hud:werewolf)":"the player's own hand (this image has no hud:werewolf picture)");
}

/* ---- the frame ---- */
static void set_chase(int on) {
    if(on && !owned){owned=1;Cvar_SetValue("chase_active",1);}
    else if(!on && owned){owned=0;memset(&body_air,0,sizeof(body_air));Cvar_SetValue("chase_active",0);}
}
static int playing(void) {
    return key_dest==key_game && !cl.paused && !con_forcedup && !AW_IntroUse();
}
void AW_ViewFrame(void) {
    float dt=(float)host_frametime;int input,dead,mode_before,forced=view_forced;edict_t *p;
    view_forced=0;      /* a turn the game made counts in this frame only */
    if(!ready)load_settings();
    were_look_frame();  /* WEREWOLF-BODY-63: a change of form lets the previous set go at once, drawn or not */
    if(dt<0)dt=0;
    if(dt>.25f)dt=.25f;
    p=local_player();
    if(!p){if(death.stage!=AW_DEATH_NONE)end_death();orbit.active=fight.active=0;set_chase(0);return;}
    if(swings_on)swing_track();   /* ATTACK-TYPE-ANIMS-62: a swing that has ended prints its line (dbg camera swings) */
    were_eye_frame(p);  /* WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69: the werewolf's eye height in the form, the own one out of it */
    orbit_frame(dt,forced);
    if(orbit.active){if(p->v.health<=0)AW_ViewOrbitEnd(0);else{set_chase(1);return;}}
    /* Story permission is separate from the saved camera preferences and
     * body availability. Clear pending input so locked Tab taps cannot fire
     * when registration ends, and cancel an orbit carried across new game. */
    if(!AW_StoryViewAllowed()){
        if(fight.active){fight.active=fight.placed=0;Con_Printf("Camera fight: off (the story holds the first-person view).\n");}
        view.mode=view.primary=AW_VIEW_FIRST;view.idle=view.pov_held=0;
        view.orbit_yaw=view.orbit_pitch=0;vanity_forced=0;
        pov_down=pov_tapped=input_seen=0;last_view=0;
        VectorCopy(cl.viewangles,last_angles);set_chase(0);return;
    }
    if(distance_cvar.value>=rules.min_distance && distance_cvar.value<=rules.max_distance && distance_cvar.value!=view.distance &&
       view.mode!=AW_VIEW_DEATH)view.distance=distance_cvar.value;
    /* aw_view_third set from the console or a config: the primary mode */
    if((int)view_cvar.value!=last_view && AW_ViewLockedMode(&view)>=0){
        /* dbg setpov: the lock holds; the setting follows it */
        int third=AW_ViewLockedMode(&view)==AW_VIEW_THIRD;
        if((int)view_cvar.value!=third)Cvar_SetValue(view_cvar.name,(float)third);
        last_view=third;
    }
    if((int)view_cvar.value!=last_view){
        int want=view_cvar.value?AW_VIEW_THIRD:AW_VIEW_FIRST;
        if(last_view>=0 && view.mode!=AW_VIEW_DEATH){
            if(want==AW_VIEW_THIRD && !body_ready()){
                if(!warned)Con_Printf("No player body in this image (--player-body on builds it): first person only.\n");
                warned=1;want=AW_VIEW_FIRST;
            }
            view.primary=view.mode=want;
        }
        last_view=(int)view_cvar.value;
    }
    dead=p->v.health<=0;
    if(dead && death.stage==AW_DEATH_NONE){
        begin_death();
        death_rect[0]=r_refdef.vrect;death_rect[1].width=death_rect[1].height=death_rect[1].x=death_rect[1].y=0;death_over=0;
    }else if(!dead && death.stage!=AW_DEATH_NONE)end_death();
    /* from the frame after the death: the time before it is no part of the fall. A round of the Arena has the same wait and no
     * question: its result comes when the body lies (aw_arena.c, AW_DeathFalling). While a window holds the world the body is
     * not drawn on, and the wait stands with it. */
    else if(dead && !acted && !(death.stage==AW_DEATH_FALLING && AW_ModalWorldFrozen()) &&
            AW_DeathStep(&death,dt,death_body())==AW_DEATH_MAIN_MENU && !death_arena)choose(AW_DEATH_MENU);
    if(!dead && death_over){death_over=0;death_rect[1]=r_refdef.vrect;}
    if(death.stage!=AW_DEATH_NONE){
        VectorCopy(death_angles,cl.viewangles);   /* no turning while dead */
    }else if(playing()){
        int turned=cl.viewangles[YAW]!=last_angles[YAW] || cl.viewangles[PITCH]!=last_angles[PITCH];
        mode_before=view.mode;
        /* a script's DisablePlayerViewSwitch (MWSCRIPT-PLAYER-CONTROL-62): the view stays as it is, the key does
         * nothing (OpenMW camera.lua updatePOV reads the ViewMode switch) */
        if(!AW_ControlAllowed(AW_CONTROL_VIEWSWITCH))pov_down=pov_tapped=0;
        if(pov_tapped && !pov_down)AW_ViewPOVTap(&view,&rules);
        else AW_ViewPOV(&view,&rules,pov_down,dt);
        if(view.mode!=AW_VIEW_FIRST && !body_ready()){
            if(!warned)Con_Printf("No player body in this image (--player-body on builds it): first person only.\n");
            warned=1;view.mode=view.primary=AW_VIEW_FIRST;
        }
        if(view.mode==AW_VIEW_PREVIEW || view.mode==AW_VIEW_VANITY){
            /* the mouse turns the camera, not the player (camera.lua Preview); a turn the game made is the player's
             * new heading and stays (VIEW-VANITY-UNDOES-SET-VIEW-67: it counts as input, so the vanity orbit ends
             * there; before, the anchor was copied back over it) */
            AW_ViewOrbitHold(&view,cl.viewangles,anchor,mode_before!=view.mode,forced);
        }else if(mode_before==AW_VIEW_PREVIEW){
            /* leaving the orbit: the player turns to the camera's heading (OpenMW turns the
             * character gradually, deferredPreviewRotation; AmiWind turns at once) */
            cl.viewangles[YAW]=anchor[YAW]+view.orbit_yaw;
            view.orbit_yaw=view.orbit_pitch=0;
        }
        input=input_seen || pov_down || pov_tapped || turned || cl.velocity[0] || cl.velocity[1] || cl.velocity[2];
        mode_before=view.mode;
        /* DisableVanityMode: no idle orbit, and a running one ends (camera.lua updateVanity); none either while dbg
         * vanish photo holds the view, unless started by hand (DBG-VANISH-PHOTO-MODE-72) */
        AW_ViewIdle(&view,&rules,input,AW_ViewVanityAllowed(AW_ViewVanityEnabled(vanity_cvar.value!=0,vanity_forced,
                    AW_VANISH_PHOTO_HELD()),body_ready(),AW_ArenaActive()) && AW_ControlAllowed(AW_CONTROL_VANITY),dt);
        if(view.mode!=AW_VIEW_VANITY)vanity_forced=0;
        if(mode_before==AW_VIEW_VANITY && view.mode!=AW_VIEW_VANITY)view.orbit_yaw=view.orbit_pitch=0;
        else if(mode_before!=AW_VIEW_VANITY && view.mode==AW_VIEW_VANITY)VectorCopy(cl.viewangles,anchor);
        if((view.primary==AW_VIEW_THIRD)!=(view_cvar.value!=0)){Cvar_SetValue(view_cvar.name,view.primary==AW_VIEW_THIRD);last_view=(int)view_cvar.value;}
        if(view.distance!=distance_cvar.value)Cvar_SetValue(distance_cvar.name,view.distance);
    }
    input_seen=pov_tapped=0;VectorCopy(cl.viewangles,last_angles);
    /* dbg cam fight draws from outside the player in any view mode (DBG-COMBAT-CAMERA-73: off, this one test) */
    if(fight.active && fight_frame(p,dt))set_chase(1);
    else set_chase(AW_ViewBehind(&view));
    body_motion_check(p);   /* PLAYER-VANITY-WALK-STUCK-67: a camera or control change restarts the body's animation */
}
/* WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73 (aw_view.h AW_ViewBodyJoin): the frame's list was made before this frame's camera
 * was decided (cl_main.c CL_RelinkEntities skips the player while chase_active is 0; AW_ViewFrame runs after it, from
 * V_RenderView), so on the frame the camera moves out of the player (the death camera's start, a switch to third person,
 * an orbit) the body was not drawn for that frame. The body and its parts and items join the list now, as the list's own
 * loop adds them. */
static unsigned long body_joins,body_join_last;
static void *join_draw(void *ctx) {return AW_ViewBody((entity_t *)ctx);}
static void *join_further(void *ctx,void *drawn) {(void)ctx;return view_held((entity_t *)drawn);}
static int join_add(void *ctx,void *entry) {
    (void)ctx;
    if(cl_numvisedicts>=MAX_VISEDICTS){AW_VisedictDropped();return 0;}
    cl_visedicts[cl_numvisedicts++]=(entity_t *)entry;
    return 1;
}
/* The way back (aw_view.h AW_ViewBodyLeave): on the frame the camera moves into the player after the list was made (the
 * death camera's end on a retry, a switch back to first person) the list holds the body, which would be drawn from the
 * first-person eye beside the hands; the view's own entities are taken out of that frame's list. They are the body, its
 * parts, its held items and its torch (view_held hands out no other). */
static unsigned long body_leaves,body_leave_last;
static int own_entity(const entity_t *e) {
    return e==&body || e==&held_body || (e>=part_ents && e<part_ents+AW_PARTS_MAX) ||
           (e>=inventory_held && e<inventory_held+2);
}
static int leave_own(void *ctx,int i) {(void)ctx;return own_entity(cl_visedicts[i]);}
static void leave_move(void *ctx,int to,int from) {(void)ctx;cl_visedicts[to]=cl_visedicts[from];}
/* dbg drawlist (aw_view.h AW_DrawListDue, WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73): one frame's draw list written out, every
 * entity in it, to the console and drawlist.txt in the remote folder, for the next frame or for the frame the death
 * camera starts. The renderer calls the writer after it drew the entities (r_main.c aw_drawlist_hook), so the list is
 * the one drawn, the NPCs' copies from parts in it, and a skeletal model's box is its pose of that frame. Least memory:
 * a few numbers kept, nothing allocated; a write uses one 2 KB buffer on the stack, appended to the file when full. */
extern void (*aw_drawlist_hook)(void);   /* r_main.c */
extern const entity_t *(*aw_talk_original)(const entity_t *e);   /* aw_talkpack.c: the entity an NPC's copy stands for */
void AW_RemoteAppend(const char *name,const char *data,int len);   /* aw_remote.c (declared in aw_exec.h) */
void AW_RemotePath(char *out,int size,const char *name);
#define DRAWLIST_FILE "drawlist.txt"
static int drawlist_mode,drawlist_due,drawlist_why,drawlist_relink_end,drawlist_join_end,drawlist_last_count;
static unsigned long drawlist_written;
static long drawlist_last_frame;
typedef struct {char buf[2048];int len;} drawlist_out_t;
static void drawlist_flush(drawlist_out_t *o) {if(o->len>0)AW_RemoteAppend(DRAWLIST_FILE,o->buf,o->len);o->len=0;}
static void drawlist_put(drawlist_out_t *o,const char *line) {
    int n=(int)strlen(line);
    Con_Printf("%s\n",line);
    if(o->len+n+1>(int)sizeof(o->buf))drawlist_flush(o);
    if(n+1>(int)sizeof(o->buf))return;
    memcpy(o->buf+o->len,line,n);o->len+=n;o->buf[o->len++]='\n';
}
/* what the entry is: a client entity by number, a static, a temporary one, the player's body, an NPC's copy drawn
 * from parts (by the entity it stands for), or another module's own (a guard's torch pair, scenery, placed objects) */
static void drawlist_who(char *out,int size,const entity_t *listed,const entity_t *drawn) {
    const entity_t *o;
    if(listed>=cl_entities && listed<cl_entities+MAX_EDICTS)
        snprintf(out,size,"entity %d%s",(int)(listed-cl_entities),
                 listed==&cl_entities[cl.viewentity]?" (the player's: not drawn)":"");
    else if(listed>=cl_static_entities && listed<cl_static_entities+MAX_STATIC_ENTITIES)
        snprintf(out,size,"static %d",(int)(listed-cl_static_entities));
    else if(listed>=cl_temp_entities && listed<cl_temp_entities+MAX_TEMP_ENTITIES)
        snprintf(out,size,"temporary %d",(int)(listed-cl_temp_entities));
    else if(own_entity(listed))
        snprintf(out,size,"%s",listed==&body?"the player's body":"the player's body part or item");
    else if(aw_talk_original && (o=aw_talk_original(listed))!=NULL)
        snprintf(out,size,"an NPC's copy from parts for entity %d",
                 o>=cl_entities && o<cl_entities+MAX_EDICTS?(int)(o-cl_entities):-1);
    else if(!drawn)snprintf(out,size,"a guard's torch pair, not drawn (its models left the cache)");
    else if(drawn!=listed)snprintf(out,size,"a guard's torch pair, its entity %d drawn (its models left the cache)",
                                   drawn>=cl_entities && drawn<cl_entities+MAX_EDICTS?(int)(drawn-cl_entities):-1);
    else snprintf(out,size,"a module's own entity");
}
/* its model: name, kind, frames, a released slot or data out of the cache, and an alias model's drawn box (its own
 * space, scaled: r_alias.c R_AliasEntityBox, the pose of this frame for a skeletal one) */
static void drawlist_model(char *out,int size,const entity_t *e) {
    const model_t *m=e?e->model:NULL;const aliashdr_t *h;float lo[3],hi[3];int n;
    if(!e){snprintf(out,size,"nothing drawn");return;}
    if(!m){snprintf(out,size,"no model");return;}
    h=m->type==mod_alias?(const aliashdr_t *)m->cache.data:NULL;
    n=snprintf(out,size,"%s (%s, %d frames%s%s)",m->name,
               m->type==mod_alias?(h && h->aw_skel?"skeletal":"alias"):m->type==mod_brush?"brush":"sprite",m->numframes,
               m->needload==VIEW_NL_UNREFERENCED?", its slot released":"",m->type==mod_alias && !h?", not in the cache":"");
    if(n>0 && n<size && m->type==mod_alias && R_AliasEntityBox(e,lo,hi))
        snprintf(out+n,size-n,", box %.0f %.0f %.0f .. %.0f %.0f %.0f",lo[0],lo[1],lo[2],hi[0],hi[1],hi[2]);
}
static void drawlist_frame(void) {
    drawlist_out_t out;char line[512],who[96],what[256],path[MAX_OSPATH];int i,from[3]={0,0,0};
    const entity_t *player=cl.viewentity>0 && cl.viewentity<MAX_EDICTS?&cl_entities[cl.viewentity]:NULL;
    if(!drawlist_due)return;
    drawlist_due=0;out.len=0;
    for(i=0;i<cl_numvisedicts;i++)from[AW_DrawListFrom(i,drawlist_relink_end,drawlist_join_end)]++;
    AW_RemotePath(path,sizeof path,DRAWLIST_FILE);
    snprintf(line,sizeof line,"Draw list (dbg drawlist), frame f%ld, %s: %d entries (%d from the relink, %d from the body "
             "join, %d later in the frame; %d at most); map %s; camera %.0f %.0f %.0f, facing %.0f, tilt %.0f; the player "
             "at %.0f %.0f %.0f; written to %s",(long)host_framecount,drawlist_why==AW_DRAWLIST_DEATH?
             "the death camera's first frame":"the next frame asked",cl_numvisedicts,from[AW_DRAWN_RELINK],from[AW_DRAWN_JOIN],
             from[AW_DRAWN_LATER],MAX_VISEDICTS,cl.worldmodel?cl.worldmodel->name:"none",r_refdef.vieworg[0],
             r_refdef.vieworg[1],r_refdef.vieworg[2],r_refdef.viewangles[YAW],r_refdef.viewangles[PITCH],
             player?player->origin[0]:0,player?player->origin[1]:0,player?player->origin[2]:0,path);
    drawlist_put(&out,line);
    for(i=0;i<cl_numvisedicts;i++){
        entity_t *listed=cl_visedicts[i],*drawn;const entity_t *e;int k;
        if(!listed){snprintf(line,sizeof line,"#%d (empty)",i);drawlist_put(&out,line);continue;}
        drawn=AW_GuardTorchEntity(listed);   /* what the renderer draws for it (r_main.c R_DrawEntitiesOnList) */
        e=drawn?drawn:listed;
        drawlist_who(who,sizeof who,listed,drawn);
        drawlist_model(what,sizeof what,drawn);
        k=snprintf(line,sizeof line,"#%d %s, %s: %s; origin %.0f %.0f %.0f, angles %.0f %.0f %.0f, frame %d, skin %d",i,
                   AW_DrawListFrom(i,drawlist_relink_end,drawlist_join_end)==AW_DRAWN_RELINK?"relink":
                   AW_DrawListFrom(i,drawlist_relink_end,drawlist_join_end)==AW_DRAWN_JOIN?"body join":"later",
                   who,what,e->origin[0],e->origin[1],e->origin[2],e->angles[0],e->angles[1],e->angles[2],e->frame,e->skinnum);
        if(k>0 && k<(int)sizeof line && (e->effects&AW_EF_ALIAS_SCALE))
            snprintf(line+k,sizeof line-k,", scale %.2f, height %.2f",e->aw_sprite_scale,e->aw_alias_zscale);
        drawlist_put(&out,line);
    }
    snprintf(line,sizeof line,"Draw list end: %d entries.",cl_numvisedicts);
    drawlist_put(&out,line);
    drawlist_flush(&out);
    drawlist_written++;drawlist_last_count=cl_numvisedicts;drawlist_last_frame=(long)host_framecount;
}
static void drawlist_command(void) {
    char *a=Cmd_Argc()>1?Cmd_Argv(1):"",path[MAX_OSPATH];
    AW_RemotePath(path,sizeof path,DRAWLIST_FILE);
    if(!Q_strcasecmp(a,"next"))drawlist_mode=AW_DRAWLIST_NEXT;
    else if(!Q_strcasecmp(a,"death"))drawlist_mode=AW_DRAWLIST_DEATH;
    else if(!Q_strcasecmp(a,"off"))drawlist_mode=AW_DRAWLIST_OFF;
    else if(a[0]){
        Con_Printf("dbg drawlist [next / death / off; no argument: the status]: one frame's draw list to the console and "
                   "%s\n",path);
        return;
    }
    Con_Printf("Draw list: %s; written %lu times",drawlist_mode==AW_DRAWLIST_NEXT?"armed for the next frame":
               drawlist_mode==AW_DRAWLIST_DEATH?"armed for the frame the death camera starts (with dbg camera death on)":
               "not armed",drawlist_written);
    if(drawlist_written)Con_Printf(" (the last: frame f%ld, %d entries)",drawlist_last_frame,drawlist_last_count);
    Con_Printf(", to the console and %s\n",path);
}
static void view_frame(void) {
    int behind_at_list=owned,death_at_list=view.mode==AW_VIEW_DEATH,n,count;entity_t *ent=NULL;
    AW_ViewFrame();
    if(cl.viewentity>0 && cl.viewentity<cl.num_entities)ent=&cl_entities[cl.viewentity];
    n=AW_ViewBodyJoin(behind_at_list,owned,ent && ent->model && ent->msgtime==cl.mtime[0],join_draw,join_further,join_add,ent);
    if(n){body_joins++;body_join_last=(unsigned long)n;}
    count=AW_ViewBodyLeave(behind_at_list,owned,cl_numvisedicts,leave_own,leave_move,NULL);
    if(count<cl_numvisedicts){body_leaves++;body_leave_last=(unsigned long)(cl_numvisedicts-count);cl_numvisedicts=count;}
    /* dbg drawlist: this frame's marks, and whether its list is written after the entities are drawn */
    drawlist_join_end=cl_numvisedicts;drawlist_relink_end=cl_numvisedicts-n;drawlist_why=drawlist_mode;
    drawlist_due=AW_DrawListDue(&drawlist_mode,view.mode==AW_VIEW_DEATH && !death_at_list);
}
void AW_ViewInput(int key,int down) {
    (void)key;
    /* game keys only: the console's own keys (typing a command, closing the console) are not play input */
    if(down && key_dest==key_game)input_seen=1;
}
/* WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74: the werewolf's sneak paws' clock (hand_were_sneak, below), the client time
 * it last stepped at (-1 none) and the frame the last draw asked for (dbg werewolf; -1 none) */
static aw_were_sneak_t were_sneak={-1,0,0};
static double were_sneak_at=-1;
static int were_sneak_frame=-1;
void AW_ViewSceneSpawn(void) {
    /* a new map ends an orbit (the arrival places the player); its detachment goes with it */
    if(orbit.active){
        edict_t *p=sv.active && svs.clients?svs.clients[0].edict:NULL;
        orbit.active=0;
        if(p){p->v.flags=(float)(((int)p->v.flags&~(FL_GODMODE|FL_NOTARGET))|((int)orbit.flags&(FL_GODMODE|FL_NOTARGET)));
              if(p->v.movetype==MOVETYPE_NOCLIP && orbit.movetype!=MOVETYPE_NOCLIP){p->v.movetype=orbit.movetype;noclip_anglehack=orbit.anglehack;}}
        set_chase(0);
    }
    /* and the fight camera (DBG-COMBAT-CAMERA-73): its enemy was the last map's */
    if(fight.active){fight.active=fight.placed=0;Con_Printf("Camera fight: off (a new map).\n");}
    AW_ViewInventoryClear();
    AW_ItemsAliasClear();held_cursor=held_draw_count=0;
    memset(&body_air,0,sizeof(body_air));
    body_sig.valid=0;   /* PLAYER-VANITY-WALK-STUCK-67: the new map's first frame restarts the body's animation */
    /* WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74: the werewolf's sneak paws start again from idlesneak's start */
    were_sneak.move=-1;were_sneak_at=-1;were_sneak_frame=-1;
    if(death.stage!=AW_DEATH_NONE)end_death();
    body_model=held_model=NULL;body_race=-2;body_torch=body_water=held_visible=torch_failed=water_failed=0;body_emitter.count=0;
    held_path[0]=0;held_next=0;
    /* a new map flushes the models: the parts are looked up again (the recipe read again at the first draw) */
    memset(part_models,0,sizeof(part_models));parts.count=0;parts_sig[0]=0;parts_table=NULL;body_parts=0;parts_failed=0;
    parts_were=0;
    hparts_noslot_sig[0]=0;     /* FP-ARMS-NO-MODEL-SLOT-67: the flush frees slots: the arms are tried again */
    /* NPC-WEREWOLF-NO-MODEL-66: the flush forgets the turned NPCs' werewolf body too (looked up again by the first one
     * on the new map); its table stays named, so the first send with none on the map gives it back */
    npc_were.model=NULL;npc_were.table=NULL;npc_were.count=0;npc_were.failed=0;
    memset(npc_were.drawn,0,sizeof(npc_were.drawn));
    npc_were_race_count=npc_were_scale_count=npc_were_asks=0;   /* WEREWOLF-RACE-SCALE-68: the new map's entities */
}
/* aw_view.h (FP-ARMS-NO-MODEL-SLOT-67, DBG-RACE-SWAP-67): a race or sex swap releases what the old one wore at once:
 * the body's and the first-person arms' part models are unpinned and released, and both sets are assembled again for
 * the new race and sex at the next frame that draws them. Prints the model table before and after, by number. */
void AW_ViewPartsUnload(void) {
    int i,before_parts,after_parts,before=model_slots_in_use(&before_parts),after;
    model_t *gone[3*AW_PARTS_MAX];int g=0;
    for(i=0;i<AW_PARTS_MAX;i++){
        if(part_models[i])gone[g++]=part_models[i];
        /* VIEW-FIRST-PERSON-OWN-BODY-SHOWN-72: an arm slot another model has taken is not ours to unpin or release */
        if(hpart_models[i] && i<hparts.count && !strcmp(hpart_models[i]->name,hparts.model[i]))gone[g++]=hpart_models[i];
        if(i<pend_count && pend_models[i])gone[g++]=pend_models[i];
    }
    for(i=0;i<g;i++)part_pin(gone[i],0);
    memset(part_models,0,sizeof(part_models));parts.count=0;parts_sig[0]=0;body_parts=0;pend_on=0;
    memset(pend_models,0,sizeof(pend_models));pend_count=0;
    memset(hpart_models,0,sizeof(hpart_models));hparts.count=0;hparts_sig[0]=0;hparts_shown=0;hparts_noslot_sig[0]=0;
    parts_failed=hparts_failed=0;        /* a refusal of the old race's data is not the new one's */
    parts_were=hparts_were=0;            /* WEREWOLF-BODY-63: neither set is the werewolf's until assembled again */
    parts_table=hparts_table=NULL;       /* neither set's table until assembled again (a table may be given back below) */
    for(i=0;i<g;i++)part_drop(gone[i]);
    /* WEREWOLF-TABLES-STAY-LOADED-68: out of the werewolf, its tables go with its parts */
    if(!were_look(aw_character.valid && aw_character.female?1:0))were_tables_release();
    if(aw_character.valid && aw_character.race>=0 && aw_character.race<aw_race_count){
        snprintf(parts_race_seen,sizeof(parts_race_seen),"%s",aw_races[aw_character.race].id);
        parts_female_seen=aw_character.female?1:0;
    }
    after=model_slots_in_use(&after_parts);
    Con_Printf("Player parts released: model table %d slots in use (%d player parts) before, %d (%d) after; "
               "%lu released in all.\n",before,before_parts,after,after_parts,parts_released);
}
static void parts_race_check(const char *race,int female) {
    if(!race)return;
    if(parts_female_seen>=0 && (parts_female_seen!=(female?1:0) || Q_strcasecmp(parts_race_seen,(char *)race)))
        AW_ViewPartsUnload();
    snprintf(parts_race_seen,sizeof(parts_race_seen),"%s",race);parts_female_seen=female?1:0;
}
/* aw_view.h (DBG-RACE-SWAP-67): 1 = RACE (a race id) and sex are a beast race by the body recipe's skeleton row (the
 * builder writes it from the race's Beast flag, tools/prepare_player_parts.py race_rows), 0 not, -1 unknown (no recipe
 * for it). One file read; nothing kept. */
int AW_ViewRaceBeast(const char *race,int female) {
    aw_parts_body_t next;byte *text;int mark,ok;
    if(!race)return -1;
    mark=Hunk_LowMark();text=COM_LoadHunkFile("view/parts.txt");
    ok=text && AW_PartsAssemble((const char *)text,com_filesize,race,female,NULL,NULL,NULL,0,&next);
    Hunk_FreeToLowMark(mark);
    return ok?(next.beast?1:0):-1;
}
/* aw_hand_models.c (aw_hand_werewolf, WEREWOLF-BODY-63): the first-person arms are the werewolf's now */
static int hand_werewolf(void){return were_look(aw_character.valid && aw_character.female?1:0);}
/* aw_hand_models.c and aw_hands.c (aw_hand_were_sneak, WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74, v0.0.74): the
 * werewolf's sneak paws' frame, -1 none. Shown while the look is the werewolf's, the player sneaks (AW_MoveSneaking), the
 * hands are put away (state 0, not wanted up), the view is first person and the werewolf's arms' table holds the sneak
 * stances (an older image's has none: nothing is shown, as before). The movement and the gait's rate from the player's
 * own velocity against the view's heading, as the third-person body reads them (body_stance_frame, AW_PickSneakRate);
 * the clock steps once per client time (ADVANCE 1, the view model's draw) and starts again whenever the paws were not
 * shown (and at a new map, AW_ViewSceneSpawn). The clock: were_sneak (above AW_ViewSceneSpawn). */
static int hand_were_sneak(int advance) {
    const char *race="nord";int female=0,move;float yaw,fwd,side,speed,dt;edict_t *p=local_player();eval_t *v;
    if(aw_character.valid && aw_character.race>=0 && aw_character.race<aw_race_count){
        race=aw_races[aw_character.race].id;female=aw_character.female?1:0;
    }
    if(!p || owned || !were_look(female) || !AW_MoveSneaking() || !(v=GetEdictFieldValue(p,"aw_hand_state")) ||
       (int)v->_float!=0 || ((v=GetEdictFieldValue(p,"aw_hand_goal")) && v->_float!=0) ||
       !hand_parts_ready(race,female) ||
       hparts_table->frames<(AW_HAND_WERE_SNEAK_STANCE+AW_HAND_WERE_SNEAK_STANCES)*HAND_PART_FRAMES){
        were_sneak.move=-1;were_sneak_at=-1;
        if(advance)were_sneak_frame=-1;
        return -1;
    }
    yaw=cl.viewangles[YAW]*(float)M_PI/180;
    fwd=p->v.velocity[0]*Q_CosRad(yaw)+p->v.velocity[1]*Q_SinRad(yaw);
    side=p->v.velocity[0]*Q_SinRad(yaw)-p->v.velocity[1]*Q_CosRad(yaw);
    speed=(float)sqrt(p->v.velocity[0]*p->v.velocity[0]+p->v.velocity[1]*p->v.velocity[1]);
    move=AW_HandWereSneakMove(fwd,side,speed);
    if(!advance){
        /* the server only asks: the frame the clock shows now, without a step */
        aw_were_sneak_t c=were_sneak;
        return AW_HandWereSneakStep(&c,c.move<0?move:c.move,0,1);
    }
    dt=were_sneak_at<0?0:(float)(cl.time-were_sneak_at);
    were_sneak_at=cl.time;
    were_sneak_frame=AW_HandWereSneakStep(&were_sneak,move,dt,AW_PickSneakRate(speed));
    return were_sneak_frame;
}
/* aw_view.h (WEREWOLF-BODY-63, dbg werewolf): the look and its sets by number */
void AW_ViewWerewolfStatus(void) {
    int female=aw_character.valid && aw_character.female?1:0,slots,part_slots,i,look=were_look(female),up;
    unsigned long held,disk,index;edict_t *p=local_player();eval_t *goal=p?GetEdictFieldValue(p,"aw_hand_goal"):NULL;
    slots=model_slots_in_use(&part_slots);
    AW_SkelTablesBytes(&held,&disk,&index);
    up=goal && goal->_float!=0;
    Con_Printf("Werewolf look: robe slot %s; the werewolf's rows in this image: %s; the look %s (%lu times into it).\n",
               aw_state.inventory.equipped[AW_SLOT_ROBE][0]?aw_state.inventory.equipped[AW_SLOT_ROBE]:"empty",
               were_rows<0?"not asked yet":were_rows?"yes":"no",look?"is the werewolf":"is the player's own",
               were_looks);
    /* WEREWOLF-BODY-63 (v0.0.68): a set is named only when it is assembled; the arms are assembled the first time the
     * hands are up in first person after a change (claws or fists readied, F), as the original shows nothing in
     * first person with them put away. Before, "arms: 0 parts on - (own)" read as the player's own arms drawn on the
     * werewolf (the v0.0.68 dev9 line session's second change, whose claws were never readied). */
    if(body_parts && parts.count && parts_table)
        Con_Printf("  body: %d parts on %s (%s)%s\n",parts.count,parts.table,parts_were?"the werewolf":"own",
                   parts_were!=look?"; the look changed: its own set is assembled at the next frame":"");
    else Con_Printf("  body: none assembled now (assembled at the next frame the body is drawn)\n");
    if(hparts.count && hparts_table)
        Con_Printf("  arms: %d parts on %s (%s)%s\n",hparts.count,hparts.table,hparts_were?"the werewolf":"own",
                   hparts_were!=look?"; the look changed: its own arms are assembled at the next first-person frame":"");
    else Con_Printf("  arms: none assembled now (%s)\n",up?"the hands are up: assembled at the next first-person frame":
                    "the hands are put away: assembled when the claws or fists are readied in first person, or when it "
                    "sneaks in first person");
    /* WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73, WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73 (v0.0.73): what each
     * view draws now, for a session that switches views and dies in the form: the view and the hands, the view model
     * the server sends, what the last first-person frame drew, and the body the third person draws */
    /* the death camera only when it runs (begin_death: aw_camera death on and a body); with it off the dead player
     * stays in first person and the line says so (WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73, the session with it off) */
    {eval_t *state=p?GetEdictFieldValue(p,"aw_hand_state"):NULL;
     Con_Printf("  view: %s (mode %d)%s; the hands %s (state %d); the server's view model %s\n",owned?"third person":
                "first person",view.mode,death.stage==AW_DEATH_NONE?"":view.mode==AW_VIEW_DEATH?", the death camera":
                ", dead without the death camera",up?"up":"put away",
                state?(int)state->_float:-1,p && p->v.weaponmodel?pr_strings+p->v.weaponmodel:"none");
     Con_Printf("  the last first-person frame: %s (frame %d); the arms assembled %d times, %lu parts lost from their "
                "slots in all\n",hparts_shown?"the arms from parts":"not the arms from parts",hparts_frame,hparts_built,
                hparts_lost);
     /* WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74 (v0.0.74): the paws while it sneaks with the claws put away, the
      * original's group and frame they are on, or why none are shown */
     if(were_sneak_frame>=0){
         static const char *const gaits[4]={"sneakforward","sneakback","sneakleft","sneakright"};
         int f=were_sneak_frame,g=(f-AW_HAND_WERE_SNEAK_IDLE_FRAMES)/(AW_HAND_WERE_SNEAK_LEAD_FRAMES+
                                                                      AW_HAND_WERE_SNEAK_LOOP_FRAMES),
             in=(f-AW_HAND_WERE_SNEAK_IDLE_FRAMES)%(AW_HAND_WERE_SNEAK_LEAD_FRAMES+AW_HAND_WERE_SNEAK_LOOP_FRAMES);
         Con_Printf("  sneaking with the claws put away: the paws on %s%s, sneak frame %d (stance %d, frame %d)\n",
                    f<AW_HAND_WERE_SNEAK_IDLE_FRAMES?"idlesneak":gaits[g&3],f<AW_HAND_WERE_SNEAK_IDLE_FRAMES?"":
                    in<AW_HAND_WERE_SNEAK_LEAD_FRAMES?" (its lead-in)":" (its loop)",f,
                    AW_HAND_WERE_SNEAK_STANCE+f/HAND_PART_FRAMES,f%HAND_PART_FRAMES);
     }else
         Con_Printf("  sneaking with the claws put away: no paws drawn now (sneaking %s; the werewolf's arms' table %s)\n",
                    AW_MoveSneaking()?"yes":"no",!hparts_table || !hparts_were?"not assembled":
                    hparts_table->frames>=(AW_HAND_WERE_SNEAK_STANCE+AW_HAND_WERE_SNEAK_STANCES)*HAND_PART_FRAMES?
                    "holds the sneak stances":"has no sneak stances (an older image)");
     Con_Printf("  the body third person draws: %s%s\n",body_model?body_model->name:"none",
                body_model?(body_parts?" (assembled)":" (baked)"):"");}
    /* WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69 (v0.0.74): the field of view, the overlay, the eye and the HUD's box */
    were_view_status();
    Con_Printf("  the werewolf's tables held now: %s%s%s; given back %lu times, kept %lu times\n",
               were_tables[0][0]?were_tables[0]:"",were_tables[0][0] && were_tables[1][0]?", ":"",
               were_tables[0][0] || were_tables[1][0]?were_tables[1]:"none",were_tables_released,were_tables_kept);
    /* NPC-WEREWOLF-NO-MODEL-66: the turned NPCs on this map drawn with the werewolf set, by name, record and frame */
    Con_Printf("  turned NPCs on this map: %d, drawn as the werewolf: %d; their set: %s%s%s; in %lu times, let go %lu "
               "times, a table kept %lu times\n",npc_were.seen,npc_were.count,npc_were.model?npc_were.model->name:"none",
               npc_were.model?" on ":"",npc_were.model?npc_were.table_name:"",npc_were.loads,npc_were.releases,
               npc_were.kept);
    if(sv.active){
        int n=0;
        for(i=1;i<MAX_EDICTS && i<sv.num_edicts;i++){
            edict_t *e;eval_t *src;
            if(!(npc_were.drawn[i>>3]&(1<<(i&7))))continue;
            if(++n>16){Con_Printf("    ...\n");break;}
            e=EDICT_NUM(i);src=GetEdictFieldValue(e,"aw_source_id");
            {float w=1,h=1;int known=npc_were_scale(i,&w,&h);
             Con_Printf("    %s (%s), entity %d, the werewolf's frame %d, drawn at %s %.2f x %.2f\n",
                        e->v.netname?pr_strings+e->v.netname:"?",src && src->string?pr_strings+src->string:"?",i,
                        cl_entities[i].frame,known?"its race's":"the unit",(double)w,(double)h);}
        }
    }
    /* WEREWOLF-RACE-SCALE-68: the races' sizes, the asks of the host, the player's own race's */
    {float w=1,h=1;int own=parts_were && were_own_scale(&w,&h);
     Con_Printf("  race sizes: %d rows kept, %d turned NPCs sized, %lu asked (%lu unknown: the unit size); the player's "
                "werewolf at %s %.2f x %.2f (%lu reads)\n",npc_were_race_count,npc_were_scale_count,npc_were_scale_asks,
                npc_were_scale_unknown,own?"his race's":parts_were?"the unit":"(not a werewolf)",(double)w,(double)h,
                were_own.reads);}
    for(i=0;i<parts.count && body_parts;i++)if(part_models[i])Con_Printf("  body part %s (slot %d)\n",part_models[i]->name,parts.slot[i]);
    for(i=0;i<hparts.count;i++)if(hpart_models[i])Con_Printf("  arm part %s (slot %d)%s\n",hparts.model[i],hparts.slot[i],
                                                             hpart_holds(i)?"":": no longer in its model slot");
    Con_Printf("  model table %d slots in use (%d player parts), %lu KB pinned, %lu part models released in all; "
               "animation tables %lu KB index + %lu KB frames held\n",slots,part_slots,aw_cache_pinned_bytes/1024,
               parts_released,index/1024,held/1024);
}
/* aw_quickchar.c aw_race_swapped (dbg race, DBG-RACE-SWAP-67): after a race or sex swap, the new race's equip rules at
 * once (a beast race: nothing over the head, nothing on the feet, AW_InventoryBeastRefusal; each such piece back into
 * the inventory, one line per item) and the old race's body and arm parts released (AW_ViewPartsUnload). Returns the
 * items unequipped; *BEAST: 1 a beast race, 0 not, -1 unknown. */
extern int (*aw_race_swapped)(int *beast);
static int race_swapped(int *beast) {
    int s,dropped=0,b=-1;
    if(aw_character.valid && aw_character.race>=0 && aw_character.race<aw_race_count)
        b=AW_ViewRaceBeast(aw_races[aw_character.race].id,aw_character.female?1:0);
    for(s=0;s<AW_INVENTORY_SLOTS && b>0;s++){
        aw_inventory_item_t it;const char *why;
        if(!AW_InventoryEquippedItem(s,&it) || !(why=AW_InventoryBeastRefusal(&it,1)))continue;
        if(AW_InventoryUnequip(&aw_state,it.id)){
            dropped++;
            Con_Printf("Race swap: %s (%s) back into the inventory: the new race cannot wear it (%s).\n",it.name,it.id,why);
        }
    }
    AW_ViewPartsUnload();
    if(beast)*beast=b;
    return dropped;
}

/* The vanity orbit now, until any input (dbg vanitycamera on, dbg camera vanity now). */
/* dbg setpov (aw_view.h AW_ViewLock; FP-TORCH-HAND-REGRESSION-67): the view locked in a mode for the test stills, with a
 * message on the screen and in the console; nothing else switches it until dbg setpov off */
static const char *mode_name(int m);
static int pov_locked_say(void) {
    if(AW_ViewLockedMode(&view)<0)return 0;
    Con_Printf("POV locked: %s (dbg setpov off unlocks it).\n",mode_name(AW_ViewLockedMode(&view)));return 1;
}
/* the view as dbg setpov's number: 1 first person, 2 the vanity camera, 3 third person; 0 another (orbit, death) */
static int pov_number(int mode) {
    return mode==AW_VIEW_FIRST?1:mode==AW_VIEW_VANITY?2:mode==AW_VIEW_THIRD?3:0;
}
static void setpov_command(void) {
    const char *a=Cmd_Argc()>1?Cmd_Argv(1):"";int mode=-2;char line[96];
    if(!ready)load_settings();
    if(!*a){
        int locked=AW_ViewLockedMode(&view);
        Con_Printf("POV: %s (setpov %d), primary %s; %s%s\n",mode_name(view.mode),pov_number(view.mode),
                   mode_name(view.primary),locked<0?"not locked":"locked: ",locked<0?"":mode_name(locked));
        return;
    }
    /* the maintainer's numbers (2026-11-18): 1 first person, 2 the vanity camera, 3 third person; the words alias them */
    if(!strcmp(a,"1") || !Q_strcasecmp((char *)a,"first"))mode=AW_VIEW_FIRST;
    else if(!strcmp(a,"2") || !Q_strcasecmp((char *)a,"vanity"))mode=AW_VIEW_VANITY;
    else if(!strcmp(a,"3") || !Q_strcasecmp((char *)a,"third"))mode=AW_VIEW_THIRD;
    else if(!Q_strcasecmp((char *)a,"off"))mode=-1;
    if(mode==-2){Con_Printf("Usage: dbg setpov [1 first | 2 vanity | 3 third | off]\n");return;}
    if(mode==-1){
        if(AW_ViewLockedMode(&view)<0){Con_Printf("POV is not locked.\n");return;}
        AW_ViewLock(&view,-1);
        if(death.stage==AW_DEATH_NONE)view.mode=view.primary;   /* the death camera stays until the death ends */
        snprintf(line,sizeof(line),"POV unlocked: %s",mode_name(view.mode));
    }else{
        if(mode!=AW_VIEW_FIRST && !body_ready()){Con_Printf("No player body in this image: first person only.\n");return;}
        if(death.stage!=AW_DEATH_NONE){Con_Printf("POV: not while the death camera runs.\n");return;}
        if(orbit.active)AW_ViewOrbitEnd(0);
        if(mode==AW_VIEW_VANITY)VectorCopy(cl.viewangles,anchor);
        AW_ViewLock(&view,mode);vanity_forced=mode==AW_VIEW_VANITY;
        Cvar_SetValue(view_cvar.name,(float)(view.primary==AW_VIEW_THIRD));last_view=(int)view_cvar.value;
        snprintf(line,sizeof(line),"POV locked: %s (setpov %d)",mode_name(mode),pov_number(mode));
    }
    Con_Printf("%s.\n",line);AW_UISubtitle("",line,4);
}
static void vanity_start(void) {
    if(!ready)load_settings();
    if(!AW_StoryViewAllowed()){Con_Printf("Vanity camera: character registration is not complete.\n");return;}
    if(!AW_ControlAllowed(AW_CONTROL_VANITY)){Con_Printf("Vanity camera: a script has switched it off.\n");return;}
    if(!body_ready()){Con_Printf("No player body in this image (--player-body on builds it): no vanity camera.\n");return;}
    if(death.stage!=AW_DEATH_NONE || !local_player()){Con_Printf("Vanity camera: not now.\n");return;}
    if(pov_locked_say())return;
    view.idle=rules.vanity_delay+1;VectorCopy(cl.viewangles,anchor);
    view.mode=AW_VIEW_VANITY;view.orbit_yaw=view.orbit_pitch=0;vanity_forced=1;
    Con_Printf("Vanity camera: orbiting until any input.\n");
}
/* dbg vanitycamera (alias dbg vanitycam): auto = the original (orbit after fVanityDelay seconds without input,
 * 3 degrees a second; aw_view_vanity 1, the default), off = never (aw_view_vanity 0, saved), on/now = orbit now
 * until any input; delay N = a test delay in seconds (not saved; "delay default" = the game's own setting). */
static void vanity_command(void) {
    char *a=Cmd_Argv(1);float d;
    if(!ready)load_settings();
    if(Cmd_Argc()==1){
        Con_Printf("Vanity camera: %s; delay %.1f s (game setting fVanityDelay %.1f s)%s; turn %.0f deg/s; idle %.1f s now; orbiting %s; full view %s%s\n",
            vanity_cvar.value?"auto (the original)":"off",rules.vanity_delay,vanity_delay_setting,
            rules.vanity_delay!=vanity_delay_setting?" [test delay, not saved]":"",rules.vanity_rate,view.idle,
            view.mode==AW_VIEW_VANITY?"yes":"no",fullview_cvar.value?"on":"off",
            AW_VANISH_PHOTO_HELD()?"; held off by dbg vanish photo":"");
        return;
    }
    if(Cmd_Argc()==2 && (!Q_strcasecmp(a,"on") || !Q_strcasecmp(a,"now"))){vanity_start();return;}
    if(Cmd_Argc()==2 && !Q_strcasecmp(a,"auto")){Cvar_SetValue(vanity_cvar.name,1);Con_Printf("Vanity camera: auto (the original).\n");return;}
    if(Cmd_Argc()==2 && !Q_strcasecmp(a,"off")){
        Cvar_SetValue(vanity_cvar.name,0);vanity_forced=0;
        if(view.mode==AW_VIEW_VANITY){view.mode=view.primary;view.orbit_yaw=view.orbit_pitch=0;}
        Con_Printf("Vanity camera: off.\n");return;
    }
    if(Cmd_Argc()==3 && !Q_strcasecmp(a,"fullview")){
        int on;
        if(!Q_strcasecmp(Cmd_Argv(2),"on"))on=1;else if(!Q_strcasecmp(Cmd_Argv(2),"off"))on=0;
        else{Con_Printf("Usage: dbg vanitycamera fullview on|off\n");return;}
        Cvar_SetValue(fullview_cvar.name,(float)on);
        Con_Printf("Vanity full view: %s (aw_vanity_fullview %d, saved).\n",on?"on: no HUD, full screen":"off: the orbit inside the HUD",on);
        return;
    }
    if(Cmd_Argc()==3 && !Q_strcasecmp(a,"delay")){
        if(!Q_strcasecmp(Cmd_Argv(2),"default"))d=vanity_delay_setting;else d=Q_atof(Cmd_Argv(2));
        if(d<.5f || d>3600){Con_Printf("Vanity delay: 0.5 to 3600 seconds, or default.\n");return;}
        rules.vanity_delay=d;
        Con_Printf("Vanity delay %.1f s (test value, not saved; the original is the game setting fVanityDelay, %.1f s).\n",d,vanity_delay_setting);
        return;
    }
    Con_Printf("Usage: dbg vanitycamera [auto | off | on (now) | delay N/default | fullview on/off]\n");
}

/* aw_scene.c: a scene spawned; the combat layer's hook first */
static void (*combat_scene)(void);
static void scene_spawn(void) {if(combat_scene)combat_scene();AW_ViewSceneSpawn();}

/* ---- commands ---- */
static void pov_press(void) {if(key_dest==key_game)pov_down=pov_tapped=1;}
static void pov_release(void) {pov_down=0;}
static void zoom_command(void) {
    float clicks=Cmd_Argc()>1?Q_atof(Cmd_Argv(1)):0;
    if(key_dest!=key_game || death.stage!=AW_DEATH_NONE)return;
    if(clicks<0 && view.mode==AW_VIEW_FIRST && !body_ready()){
        if(!warned)Con_Printf("No player body in this image (--player-body on builds it): first person only.\n");
        warned=1;return;
    }
    AW_ViewZoom(&view,&rules,clicks*rules.zoom_step);
    input_seen=1;
}
/* ---- dbg camera held (CONFIRMED-LOOKBOOK-67, FP-TORCH-OUT-OF-HAND-67): the light in the left hand against the hand
 * it is drawn in, by number, for the look book's page HELD-LIGHT-IN-HAND (docs/LOOKBOOK.md). Read only, on demand:
 * the vertices of the arms (first person) or of the body (third person) that hang on the left hand (the shield bone's
 * parent and the bones under it, the shield bone left out), posed and placed as the renderer draws them, against the
 * light's drawn place and every one of its own vertices. Nothing is kept (memory note: debug tools take the least
 * memory): the hand's point list of at most HELD_POINTS (7 KB) and the posed bones (3 KB) are allocated for the call and
 * freed after it; the light's vertices are measured as they are placed, none stored. */
#define HELD_POINTS 600
static float (*held_hand_points)[3],(*held_world)[3][4];
static int held_under(const aw_skel_table_t *t,int bone,int root) {
    int i;
    for(i=0;i<AW_SKEL_MAX_BONES && bone>=0 && bone<t->bones;i++){if(bone==root)return 1;bone=t->parent[bone];}
    return 0;
}
/* a point of a model's own space as the alias renderer places it (the tag composition the held items use) */
static void held_place(const float origin[3],const float angles[3],const float p[3],float out[3]) {
    float tag[6],a[3];
    tag[0]=p[0];tag[1]=p[1];tag[2]=p[2];tag[3]=tag[4]=tag[5]=0;
    AW_BlockCompose(origin,angles,tag,out,a);
}
/* the vertices of the part M (on table T, posed as WORLD) that hang on HAND or a bone under it and not on SKIP, as
 * drawn: the pose quantised into the model's bytes and read back by its scale and origin, times the axis SCALE, placed
 * at ORIGIN and ANGLES; appended to the hand points from N; the new count */
static int held_hand(model_t *m,const aw_skel_table_t *t,const float world[][3][4],int hand,int skip,const float origin[3],
                     const float angles[3],const float scale[3],int n) {
    aliashdr_t *h;mdl_t *pmdl;aw_skel_block_t block;const unsigned char *v;int i,j,k;
    if(!m || m->type!=mod_alias || !(h=(aliashdr_t *)Mod_Extradata(m)) || !h->aw_skel)return n;
    pmdl=(mdl_t *)((byte *)h+h->model);
    if(!AW_SkelBlockHead((byte *)h+h->aw_skel,AW_SKEL_BLOCK_HEAD+(long)pmdl->numverts*AW_SKEL_VERT_BYTES,pmdl->numverts,
                         &block))return n;
    for(i=0,v=block.data;i<pmdl->numverts && n<HELD_POINTS;i++,v+=AW_SKEL_VERT_BYTES){
        int b=v[0];float in[3],pos,p[3];
        if(b>=t->bones || b==skip || !held_under(t,b,hand))continue;
        for(k=0;k<3;k++)in[k]=(float)(short)((v[4+2*k]<<8)|v[5+2*k])*block.rest_scale;
        for(k=0;k<3;k++){
            pos=world[b][k][3];
            for(j=0;j<3;j++)pos+=world[b][k][j]*in[j];
            p[k]=block.pose_step[k]!=0?((pos-block.pose_origin[k])/block.pose_step[k]*pmdl->scale[k]+pmdl->scale_origin[k])*
                 scale[k]:0;
        }
        held_place(origin,angles,p,held_hand_points[n++]);
    }
    return n;
}
static float held_nearest(const float a[3],int n);
/* every vertex of the light model's one frame placed at ORIGIN and ANGLES, against the N hand points: the nearest
 * distance into *GAP (-1 none); the vertex count (all of them: nothing is stored per vertex) */
static int held_item(model_t *m,const float origin[3],const float angles[3],int n,float *gap) {
    aliashdr_t *h;mdl_t *pmdl;trivertx_t *v;int i,k;float p[3],at[3],d;
    *gap=-1;
    if(!m || m->type!=mod_alias || !(h=(aliashdr_t *)Mod_Extradata(m)))return 0;
    pmdl=(mdl_t *)((byte *)h+h->model);v=(trivertx_t *)((byte *)h+h->frames[0].frame);
    for(i=0;i<pmdl->numverts;i++){
        for(k=0;k<3;k++)p[k]=v[i].v[k]*pmdl->scale[k]+pmdl->scale_origin[k];
        held_place(origin,angles,p,at);
        if((d=held_nearest(at,n))>=0 && (*gap<0 || d<*gap))*gap=d;
    }
    return pmdl->numverts;
}
static float held_nearest(const float a[3],int n) {
    float best=-1,d,x,y,z;int i;
    for(i=0;i<n;i++){
        x=a[0]-held_hand_points[i][0];y=a[1]-held_hand_points[i][1];z=a[2]-held_hand_points[i][2];d=x*x+y*y+z*z;
        if(best<0 || d<best)best=d;
    }
    return best<0?-1:(float)sqrt(best);
}
static void held_measure(void);
static void held_report(void) {
    unsigned long bytes=(unsigned long)HELD_POINTS*sizeof(float[3])+AW_SKEL_MAX_BONES*sizeof(float[3][4]);
    void *block=AW_TryMalloc(bytes);
    if(!block){Con_Printf("held light: no memory for the measure (%lu bytes)\n",bytes);return;}
    held_world=(float (*)[3][4])block;
    held_hand_points=(float (*)[3])(held_world+AW_SKEL_MAX_BONES);
    held_measure();
    free(block);held_hand_points=NULL;held_world=NULL;
}
static void held_measure(void) {
    float (*world)[3][4]=held_world;
    const aw_held_light_t *l=AW_HeldLight();const char *id=aw_state.inventory.equipped[AW_SLOT_LEFT];
    float origin[3],angles[3],scale[3]={1,1,1},attach,gap=-1;int n=0,items,i,hand,third=chase_active.value!=0;model_t *lm;
    if(!l){
        Con_Printf("held light: none lit in the left hand (%s)%s\n",id[0]?id:"nothing equipped there",
                   AW_TorchEquipped()?"; the carried torch's baked arms are drawn (the torch and the hand one model)":"");
        return;
    }
    if(third){
        if(!body_parts || !parts_table || parts.shield_bone<0 || parts.shield_bone>=parts_table->bones){
            Con_Printf("held light: third person, %s: the body is not assembled from parts; not measured\n",id);return;
        }
        if(!held_light_placed(1)){Con_Printf("held light: third person, %s: not placed in the last frames\n",id);return;}
        memcpy(origin,held_light_place,sizeof(origin));memcpy(angles,held_light_place+3,sizeof(angles));
        hand=parts_table->parent[parts.shield_bone];
        {
            float layer=0;int root=-1,layered=parts_light_layer(body.frame,&layer,&root);
            parts_pose(world,layered,layer,root);   /* posed as drawn (PLAYER-READY-MOVEMENT-39: the upper body's own frame) */
        }
        scale[0]=scale[1]=parts.weight>0?parts.weight:1;scale[2]=parts.height>0?parts.height:1;
        for(i=0;i<parts.count;i++)
            n=held_hand(part_models[i],parts_table,(const float (*)[3][4])world,hand,parts.shield_bone,body.origin,
                        body.angles,scale,n);
    }else{
        if(!hparts_shown || !hparts_table || hparts.shield_bone<0 || hparts.shield_bone>=hparts_table->bones){
            Con_Printf("held light: first person, %s: the arms are not drawn from parts; not measured\n",id);return;
        }
        if(!aw_hand_held_light || !aw_hand_held_light(origin,angles)){
            Con_Printf("held light: first person, %s: not drawn in the last frame\n",id);return;
        }
        hand=hparts_table->parent[hparts.shield_bone];
        /* posed as drawn: with a one-handed weapon the left arm on the light stance (LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67) */
        if(hparts_left_layer>=0)
            AW_SkelPoseLayer(hparts_table,(float)hparts_frame,(float)hparts_left_layer,hparts_left_root,world);
        else AW_SkelPose(hparts_table,(float)hparts_frame,world);
        for(i=0;i<hparts.count;i++)
            n=held_hand(hpart_models[i],hparts_table,(const float (*)[3][4])world,hand,hparts.shield_bone,
                        cl.viewent.origin,cl.viewent.angles,scale,n);
    }
    if(hand<0 || !n){Con_Printf("held light: %s person, %s: no vertex hangs on the left hand (bone %d)\n",third?"third":"first",
                                id,hand);return;}
    lm=Mod_ForName((char *)l->model,false);
    items=held_item(lm,origin,angles,n,&gap);
    attach=held_nearest(origin,n);
    Con_Printf("held light: %s person, %s (%s); left hand bone %d, %d hand vertices, %d light vertices; attach point "
               "%.1f units from the hand, nearest vertex %.1f units from the hand\n",third?"third":"first",id,l->model,hand,
               n,items,attach,gap);
}
static const char *mode_name(int m) {
    return m==AW_VIEW_THIRD?"third person":m==AW_VIEW_PREVIEW?"orbit (Toggle POV held)":m==AW_VIEW_VANITY?"vanity orbit":
           m==AW_VIEW_DEATH?"death camera":"first person";
}
static void command(void) {
    char *a=Cmd_Argv(1);int on;
    if(!ready)load_settings();
    if(Cmd_Argc()==1){
        Con_Printf("View: %s (primary %s), distance %.1f (%.1f..%.1f), vanity %s after %.0f s idle (%.1f s now), death camera %s, retry %s\n",
            mode_name(view.mode),mode_name(view.primary),view.distance,rules.min_distance,rules.max_distance,
            vanity_cvar.value?"on":"off",rules.vanity_delay,view.idle,death_cvar.value?"on":"off",retry_cvar.value?"on":"off");
        Con_Printf("Body: %s%s\n",body_ready()?body_model->name:"none",body_cvar.value?"":" (aw_player_body 0)");
        if(body_parts){
            int i;
            Con_Printf("Assembled body: %d parts (scale %.3f x %.3f), table %s, assembled %d times, last %.1f ms; slots",
                parts.count,parts.weight,parts.height,parts.table,parts_built,parts_ms);
            for(i=0;i<parts.count;i++)Con_Printf(" %d",parts.slot[i]);
            Con_Printf("\n");
        }else Con_Printf("Assembled body: off (%s)\n",!parts_cvar.value?"aw_player_body_parts 0":parts_failed?"unavailable in this image":
            body_torch?"torch carried":body_water?"swimming":"not drawn now");
        if(hparts.count && hand_parts_cvar.value && !hparts_failed){
            int i;
            Con_Printf("First-person arms: %d parts, table %s, frame %d, assembled %d times, last %.1f ms; slots",
                hparts.count,hparts.table,hparts_frame,hparts_built,hparts_ms);
            for(i=0;i<hparts.count;i++)Con_Printf(" %d",hparts.slot[i]);
            Con_Printf("\n");
            /* VIEW-FIRST-PERSON-OWN-BODY-SHOWN-72: each part in its own model slot, by name (a part's name with "!" is
             * not: another model took its slot) */
            {int held=0;for(i=0;i<hparts.count;i++)held+=hpart_holds(i);
             Con_Printf("First-person arms' model slots: %d of %d held by name; kept through %lu map changes (%lu parts "
                        "claimed again), %lu parts lost and assembled again; parts",held,hparts.count,hparts_keeps,
                        hparts_kept,hparts_lost);
             for(i=0;i<hparts.count;i++)Con_Printf(" %s%s",hpart_models[i]?hpart_models[i]->name:hparts.model[i],
                                                    hpart_holds(i)?"":"!");
             Con_Printf("\n");}
        }else Con_Printf("First-person arms: the baked arms (%s)\n",!hand_parts_cvar.value?"aw_hand_parts 0":
            hparts_failed?"parts unavailable in this image":hparts_noslot_sig[0]?"no model slot for this outfit":
            "parts not drawn yet");
        /* PICKPROBE-HELD-MODEL-70: the right hand's item model first person drew last, its stance and its place */
        {   int st,on_bone;const char *m=AW_HandWeaponDrawn(&st,&on_bone);
            if(m[0])Con_Printf("First-person right hand: %s, stance %d%s, %s\n",m,st,
                               st==AW_HAND_PICKPROBE_STANCE?" (a lockpick or probe: pickprobe)":
                               body_right_tool()?" (a lockpick or probe: the one-handed stance, no pickprobe in this "
                               "image's table)":"",on_bone?"on the arms' weapon bone":"on the baked arms' tag");
            else Con_Printf("First-person right hand: no item model drawn%s\n",body_right_tool()?
                            " (a lockpick or probe is in the hand: drawn while readied in first person)":"");
        }
        {   /* FP-ARMS-NO-MODEL-SLOT-67: the model table by number (the player's parts of old sets are released) */
            int part_slots,used=model_slots_in_use(&part_slots);
            Con_Printf("Model table: %d slots in use of %d known, %d of them player parts; %lu player parts released\n",
                used,mod_numknown,part_slots,parts_released);
        }
        /* FP-FOREARMS-BELOW-VIEW-61: the first-person model's own view (view.c) */
        if(aw_fp_view.value)Con_Printf("First-person view: the original's (aw_fp_view 1): its own field %.0f degrees "
            "high, the arms turn %.2f of the pitch; view pitch %.1f, arms pitch %.1f\n",V_FP_FOV,V_FP_NECK,
            cl.viewangles[PITCH],-cl.viewent.angles[PITCH]);
        else Con_Printf("First-person view: the world's projection, the arms follow the whole pitch (aw_fp_view 0)\n");
        /* HELD-LIGHT-OWN-MODEL-61: the held light's state, for the in-game checks */
        {
            const aw_held_light_t *l=AW_HeldLight();vec3_t at;int lroot;float lframe;
            if(!l)Con_Printf("Held light: none lit (chase %d, owned %d)\n",(int)chase_active.value,owned);
            else{
                int lit=view_held_light(at);
                Con_Printf("Held light: %s, reach %.0f, %s, %d flames; third person placed %.2f s ago at %.1f %.1f %.1f "
                    "(player %.1f %.1f %.1f), light from it %d; layer %d\n",l->model,l->radius,l->flicker?"flickering":"steady",
                    l->flames,held_light_time>=0?realtime-held_light_time:-1.0,held_light_place[0],held_light_place[1],
                    held_light_place[2],body.origin[0],body.origin[1],body.origin[2],lit,
                    parts_table?parts_light_layer(body.frame,&lframe,&lroot):-1);
            }
        }
        if(body_model){
            edict_t *p=local_player();
            Con_Printf("Body animation: frame %d/%d, group %d, layers %d, kit %d, water %d, torch %d\n",
                body.frame,body_model->numframes,body_play.group,body_layers.count,
                aw_anim_kit_enabled,body_water,body_torch);
            Con_Printf("Weapon stance: %s (aw_player_stances %d), group %s (%s), frames %d..%d, %lu picks\n",
                stance.body.picked && stance.body.group[0]?"playing":"not now",(int)stances_cvar.value,
                stance.body.group[0]?stance.body.group:"-",stance.body.rule?stance.body.rule:"-",stance.body.from,
                stance.body.to,stance.changes);
            /* PLAYER-READY-MOVEMENT-39: the clock of the group played round (its frame in the first round or the loop),
             * the upper body apart (a draw or swing over the legs' group, a stance's standing group over a legs-only
             * gait), the legs' own group under it, the hit whose recovery has played, the restarts */
            Con_Printf("Stance clock: %s at %.2f s (%s), upper body %s (frame %d), legs %s (%lu layered), hit played %s, "
                "restarts %lu\n",stance.clock.group[0]?stance.clock.group:"-",stance.clock.t,
                stance.clock.inner?"loop":"first round",stance.body.upper[0]?stance.body.upper:stance.torso>=0?"the event":"-",
                stance.torso,stance.torso>=0 && stance.legs.group[0]?stance.legs.group:"-",stance.legs_layered,
                stance.hit_seen?"yes":"no",stance.resets);
            /* PLAYER-SNEAK-NOT-HELD-69: the moving group's play rate (1 = its own time; a sneak gait: the speed over
             * the sneak animation's own, AW_PICK_SNEAK_SPEED) and the sneak state */
            Con_Printf("Stance rate: %.2f, sneaking %d (toggled %d, aw_sneak_toggle %d, forced %d)\n",stance.rate,AW_MoveSneaking(),
                AW_MoveSneakOn(),(int)Cvar_VariableValue("aw_sneak_toggle"),aw_move_force_sneak);
            if(p)Con_Printf("Player state: waterlevel %.0f, movetype %.0f, velocity %.1f %.1f %.1f\n",
                p->v.waterlevel,p->v.movetype,p->v.velocity[0],p->v.velocity[1],p->v.velocity[2]);
            /* PLAYER-VANITY-WALK-STUCK-67: walking, the move group changes a few times a second at most and the air
             * state not at all; a group restarted every frame shows as one change per frame */
            Con_Printf("Body motion: speed %.1f, on ground %d, air %s, group changes %lu in the last second (%lu in all), "
                "air changes %lu (%lu), restarts %lu (last: %s)%s\n",motion.speed,p?((int)p->v.flags&FL_ONGROUND)!=0:-1,
                body_air.airborne?"jumping":body_air.landing?"landing":"no",motion.rate_switches,motion.switches,
                motion.rate_air,motion.air_flips,motion.restarts,motion.why[0]?motion.why:"none",
                body_restart_on?"":" [restart off: dbg camera motion restart on]");
            /* WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73: the body put into the frame's list when the camera moved out */
            Con_Printf("Body at a camera's move out of the player: put into that frame's list %lu times (%lu entries the "
                       "last)\n",body_joins,body_join_last);
            Con_Printf("Body at a camera's move into the player: taken out of that frame's list %lu times (%lu entries "
                       "the last)\n",body_leaves,body_leave_last);
        }
        if(death_rect[0].width)
            Con_Printf("Death view: the last death's first frame drew %d x %d at %d %d, the first one after it %d x %d "
                       "at %d %d (screen %d x %d, viewsize %.0f)\n",death_rect[0].width,death_rect[0].height,
                       death_rect[0].x,death_rect[0].y,death_rect[1].width,death_rect[1].height,death_rect[1].x,
                       death_rect[1].y,(int)vid.width,(int)vid.height,scr_viewsize.value);
        return;
    }
    if(!Q_strcasecmp(a,"held")){held_report();return;}   /* CONFIRMED-LOOKBOOK-67: the grip by number */
    /* ATTACK-TYPE-ANIMS-62: the swing's line (swing_print), on/off (not saved); alone it turns the other way
     * (DBG-SUPERSPEED-62, as every plain debug switch); each answer prints the state and the arms' table's slash and
     * thrust groups */
    if(!Q_strcasecmp(a,"swings") && Cmd_Argc()<=3){
        int s,at,groups=0,stances=0;
        if(Cmd_Argc()==3){
            if((on=AW_CompanionToggleWord(Cmd_Argv(2)))<0){Con_Printf("dbg camera swings [on/off]\n");return;}
        }else on=!swings_on;
        swings_on=on;if(!on)swing.open=0;
        for(s=0;s<AW_HAND_SWING_STANCES;s++){
            int here=0;
            for(at=1;at<AW_HAND_SWING_ATTACKS;at++)
                if(hparts_table && AW_SkelGroup(hparts_table,AW_HandSwingGroup(s,at))>=0){groups++;here=1;}
            stances+=here;
        }
        Con_Printf("Swing lines: %s (dbg camera swings on/off, not saved). First-person arms' table: %s, %d slash and "
                   "thrust groups for %d of %d melee stances%s\n",swings_on?"on":"off",hparts_table?hparts.table:"none drawn yet",
                   groups,stances,AW_HAND_SWING_STANCES,
                   !hparts_table?"":groups?"":" (the stances' own chop plays for every attack: an older image or the werewolf's)");
        return;
    }
    if((!Q_strcasecmp(a,"first") || !Q_strcasecmp(a,"third") || !Q_strcasecmp(a,"toggle")) && pov_locked_say())return;
    if(!Q_strcasecmp(a,"first")){view.primary=view.mode=AW_VIEW_FIRST;Cvar_SetValue(view_cvar.name,0);last_view=0;return;}
    if(!Q_strcasecmp(a,"third")){Cvar_SetValue(view_cvar.name,1);return;}
    if(!Q_strcasecmp(a,"toggle")){Cvar_SetValue(view_cvar.name,view.primary==AW_VIEW_FIRST);return;}
    if(!Q_strcasecmp(a,"distance") && Cmd_Argc()==3){
        float d=Q_atof(Cmd_Argv(2));
        if(d<rules.min_distance)d=rules.min_distance;
        if(d>rules.max_distance)d=rules.max_distance;
        Cvar_SetValue(distance_cvar.name,d);view.distance=d;return;
    }
    if(!Q_strcasecmp(a,"vanity") && Cmd_Argc()==3 && !Q_strcasecmp(Cmd_Argv(2),"now")){vanity_start();return;}
    if(!Q_strcasecmp(a,"die") && Cmd_Argc()==2){
        /* test the death scene: world damage through the combat layer (as lava, aw_lava.c) */
        /* GODMODE-LAVA-DEATH-62: god mode keeps the player alive here too */
        if(sv_player && ((int)sv_player->v.flags&FL_GODMODE))Con_Printf("God mode is on: no death (dbg god off first).\n");
        else if(AW_Vanished(sv_player))Con_Printf("Vanish is on: no death (dbg vanish off first).\n");   /* DBG-VANISH-72 */
        else if(!AW_CombatHurtPlayer(100000,"dbg camera die"))Con_Printf("Not in a game, or already dead.\n");
        return;
    }
    if(!Q_strcasecmp(a,"deathpause") && Cmd_Argc()<=3){
        if(Cmd_Argc()==3)Cvar_SetValue(death_pause_cvar.name,(float)Q_atof(Cmd_Argv(2)));
        Con_Printf("Death question: %.1f s after the fall (aw_death_pause, 0 to 10, saved).\n",death_pause());
        return;
    }
    /* FP-WEAPON-SWAY-61: dbg camera sway [1|2|groove|stiff|bench] (view.c aw_fp_sway, saved) */
    if(!Q_strcasecmp(a,"sway") && Cmd_Argc()<=3){
        extern cvar_t aw_fp_sway;extern double V_SwayBench(int n);static char none[1];char *w=Cmd_Argc()==3?Cmd_Argv(2):none;
        if(!Q_strcasecmp(w,"bench")){
            double us=V_SwayBench(2000);
            Con_Printf("Weapon sway arithmetic: %.2f us a frame (2000 rounds: bob, gun angle, idle; table sines).\n",us);
            return;
        }
        if(!strcmp(w,"1") || !Q_strcasecmp(w,"groove"))Cvar_SetValue(aw_fp_sway.name,1);
        else if(!strcmp(w,"2") || !Q_strcasecmp(w,"stiff"))Cvar_SetValue(aw_fp_sway.name,2);
        else if(w[0]){Con_Printf("dbg camera sway [1 groove | 2 stiff | bench]\n");return;}
        Con_Printf("Weapon sway: %s (aw_fp_sway %d, saved).\n",aw_fp_sway.value==2?"Morrowind stiff (still hands)":
            "AmiWind groove (the hands sway with the stride)",aw_fp_sway.value==2?2:1);
        return;
    }
    /* residents drawn from parts (aw_npc_parts.c, NPC-PARTS-RUNTIME-59): npcs = the counters, npcs on/off */
    if(!Q_strcasecmp(a,"npcs") && Cmd_Argc()==2){AW_NpcPartsStatus();return;}
    if(Cmd_Argc()==3 && (on=AW_CompanionToggleWord(Cmd_Argv(2)))>=0){
        if(!Q_strcasecmp(a,"npcs")){AW_NpcPartsSet(on);AW_NpcPartsStatus();return;}
        if(!Q_strcasecmp(a,"vanity")){Cvar_SetValue(vanity_cvar.name,(float)on);return;}
        if(!Q_strcasecmp(a,"death")){Cvar_SetValue(death_cvar.name,(float)on);return;}
        if(!Q_strcasecmp(a,"deathfollow")){Cvar_SetValue(death_follow_cvar.name,(float)on);return;}
        if(!Q_strcasecmp(a,"retry")){Cvar_SetValue(retry_cvar.name,(float)on);return;}
        if(!Q_strcasecmp(a,"body")){Cvar_SetValue(body_cvar.name,(float)on);body_model=NULL;body_race=-2;return;}
        /* the assembled body (on, the default) or the baked one (off, the previous method) */
        if(!Q_strcasecmp(a,"parts")){
            Cvar_SetValue(parts_cvar.name,(float)on);parts_failed=0;parts_sig[0]=0;
            Con_Printf("Player body: %s (aw_player_body_parts %d, saved).\n",on?"assembled from what is worn":"the baked body",on);
            return;
        }
        /* the drawn weapon's stance on the assembled body (on, the default) or the fixed layout (off, the previous way) */
        if(!Q_strcasecmp(a,"stances")){
            Cvar_SetValue(stances_cvar.name,(float)on);stance.body.picked=stance.legs.picked=0;
            Con_Printf("Weapon stances in third person %s (aw_player_stances %d, saved).\n",on?"on":"off: the fixed layout",on);
            return;
        }
        /* FP-FOREARMS-BELOW-VIEW-61: the original's first-person view (on, the default) or the world's projection with
         * the arms following the whole pitch (off, the previous method) */
        if(!Q_strcasecmp(a,"fpview")){
            Cvar_SetValue(aw_fp_view.name,(float)on);
            Con_Printf("First-person view: %s (aw_fp_view %d, saved).\n",on?"the original's: its own field of view, "
                "the arms lag the pitch":"the world's projection, the arms follow the whole pitch",on);
            return;
        }
        /* the first-person arms from parts (on, the default) or the baked arms (off, the previous method) */
        if(!Q_strcasecmp(a,"hands")){
            Cvar_SetValue(hand_parts_cvar.name,(float)on);hparts_failed=0;hparts_sig[0]=0;hparts.count=0;
            Con_Printf("First-person arms: %s (aw_hand_parts %d, saved).\n",on?"assembled from what is worn":"the baked arms",on);
            return;
        }
    }
    /* PLAYER-VANITY-WALK-STUCK-67: the restart of the body's animation on camera and control changes, off for a
     * before/after comparison (not saved) */
    if(!Q_strcasecmp(a,"motion") && Cmd_Argc()==4 && !Q_strcasecmp(Cmd_Argv(2),"restart")){
        body_restart_on=!Q_strcasecmp(Cmd_Argv(3),"on");
        Con_Printf("Body motion restart on camera and control changes: %s\n",
                   body_restart_on?"on (the default)":"off (the earlier way, for a comparison; not saved)");
        return;
    }
    Con_Printf("Usage: dbg camera [first | third | toggle | distance N | vanity on/off/now | death on/off | deathpause N | deathfollow on/off | retry on/off | body on/off | parts on/off | stances on/off | hands on/off | fpview on/off | sway 1/2/bench | npcs [on/off] | held | swings [on/off] | motion restart on/off | die]\n");
}
extern model_t *(*aw_npc_were_model)(int entity);   /* aw_npc_lod.c (NPC-WEREWOLF-NO-MODEL-66) */
extern int (*aw_npc_were_scale)(int entity,float *weight,float *height);   /* aw_npc_lod.c (WEREWOLF-RACE-SCALE-68) */
void AW_ViewInit(void) {
    Cvar_RegisterVariable(&view_cvar);Cvar_RegisterVariable(&distance_cvar);Cvar_RegisterVariable(&vanity_cvar);
    Cvar_RegisterVariable(&death_cvar);Cvar_RegisterVariable(&death_pause_cvar);Cvar_RegisterVariable(&death_follow_cvar);Cvar_RegisterVariable(&retry_cvar);Cvar_RegisterVariable(&body_cvar);
    Cvar_RegisterVariable(&parts_cvar);Cvar_RegisterVariable(&hand_parts_cvar);Cvar_RegisterVariable(&player_cache_cvar);
    Cvar_RegisterVariable(&stances_cvar);
    aw_hand_weapon_hidden=weapon_hidden;aw_hand_parts_apply=hand_parts_apply;aw_view_hand_part=hand_part;aw_inventory_preview_pending=parts_pending;
    aw_hand_swing_frame=hand_swing_frame;   /* ATTACK-TYPE-ANIMS-62: the arms' slash and thrust */
    aw_hand_werewolf=hand_werewolf;   /* WEREWOLF-BODY-63: the werewolf's arms, the bare hands' stance */
    aw_hand_were_sneak=hand_were_sneak;   /* WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74: its paws while sneaking */
    aw_npc_were_model=npc_were_model;   /* NPC-WEREWOLF-NO-MODEL-66: the turned NPCs drawn with the werewolf set */
    aw_npc_were_scale=npc_were_scale;   /* WEREWOLF-RACE-SCALE-68: each at its own race's size */
    aw_torch_put_away=left_put_away;   /* READY-MAGIC-SHOWS-WEAPON-65: the carried light put away while magic is ready */
    aw_hand_parts_left_light=hand_parts_left_light;   /* LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67: weapon and light at once */
    aw_hand_light_down=AW_HeldLightDown;   /* HELD-LIGHT-NOT-IN-HAND-65: the light held with nothing readied */
    aw_inventory_player_beast=player_beast;aw_race_swapped=race_swapped;
    Cvar_RegisterVariable(&fullview_cvar);Cvar_RegisterVariable(&aw_inventory_preview_reserve);Cvar_RegisterVariable(&aw_inventory_preview_live);
    AW_ViewRulesDefault(&rules);AW_ViewReset(&view,&rules);
    Cmd_AddCommand("+aw_pov",pov_press);Cmd_AddCommand("-aw_pov",pov_release);
    Cmd_AddCommand("aw_view_zoom",zoom_command);Cmd_AddCommand("aw_camera",command);
    Cmd_AddCommand("aw_vanitycam",vanity_command);
    Cmd_AddCommand("aw_setpov",setpov_command);   /* dbg setpov: the view locked for the test stills */
    Cmd_AddCommand("aw_drawlist",drawlist_command);aw_drawlist_hook=drawlist_frame;   /* dbg drawlist */
    aw_death_input_locked=AW_DeathLocked;
    aw_death_mouse=AW_ViewDeathMouse;   /* the death box's pointer (MSGBOX-NO-CURSOR-62) */
    aw_death_prompt_active=death_prompt_active;
    {extern int (*aw_death_box_up)(void);aw_death_box_up=AW_DeathBoxShown;}   /* the screen line's "death" (aw_remote.c) */
    aw_view_frame=view_frame;aw_view_camera=AW_ViewCamera;aw_view_body=AW_ViewBody;aw_view_hide_hands=AW_ViewThirdPerson;
    aw_view_held=view_held;aw_view_torch_emitter=view_torch_emitter;aw_view_torch_light=view_torch_light;
    /* HELD-LIGHT-OWN-MODEL-61: the held light's place, flames and arm pose in both views */
    aw_view_held_flames=view_held_flames;aw_view_held_light=view_held_light;aw_hand_parts_bone_tag=hand_parts_bone_tag;
    aw_items_player_layer=player_light_layer;
    {extern int (*aw_items_player_storm)(const model_t *m,const void *skel_table,int frame,float *layer_frame,int roots[3]);
     aw_items_player_storm=player_storm_layer;}   /* ACTOR-STORM-POSE-51: the body's storm pose (aw_items.c) */
    {extern int (*aw_animkit_player_torso)(const entity_t *e,float *layer_frame,int *root);
     aw_animkit_player_torso=player_torso_layer;}   /* PLAYER-READY-MOVEMENT-39: the body's upper half apart (aw_animkit.c) */
    if(!R_AliasTorchLayer)R_AliasTorchLayer=AW_ItemsTorchLayer;
    aw_view_input=AW_ViewInput;aw_view_key=AW_ViewKey;aw_view_draw=AW_ViewDraw;aw_view_fullscreen=AW_ViewVanityFullscreen;
    aw_view_orbiting=AW_ViewOrbiting;aw_view_turned=view_turned;
    /* WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69: the werewolf's field of view and overlay (screen.c) */
    {extern float (*aw_view_fov)(float fov);extern void (*aw_view_overlay)(void);
     Cvar_RegisterVariable(&were_overlay_cvar);aw_view_fov=view_fov;aw_view_overlay=view_overlay;}
    combat_scene=aw_combat_scene;aw_combat_scene=scene_spawn;   /* after AW_CombatInit (aw_debug.c) */
}
