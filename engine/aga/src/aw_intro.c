/* SPDX-License-Identifier: GPL-2.0-or-later
 * Small native adapter for the original introductory ship scripts. Original
 * voices, subtitles and navigation are supplied only by private conversion.
 */
#include "quakedef.h"
#include "aw_save.h"
#include "aw_story.h"
#include "aw_character.h"
#include "aw_region.h"
#include "aw_miniwind.h"
#include "aw_quickchar.h"
#include "aw_debuguse.h"
static int active,pending,jiub_state,guard_state,upper_state,prompt,unlocked,failed;
static int prompt_opened;   /* counts the openings of a window, for the view kept behind it (still_opening) */
/* AUDIO-03: the opening track starts only after the ship scene has loaded and
 * settled; music started before 'map prison' crackled under the load. */
#define OPENING_MUSIC_SETTLE_FRAMES 4
#define OPENING_MUSIC_SETTLE_SECONDS 0.25
static int opening_music_pending,opening_music_frames;
static double opening_music_since;
/* The opening scene fades in from black: Quake's palette colour shift (the
 * bonus slot, black), rolled from full to none, so no pixel costs more. */
#define OPENING_FADE_SECONDS 1.5
static double opening_fade_start=-1;
static void opening_fade(void) {
    double t;int k;
    if(opening_fade_start<0)return;
    t=(realtime-opening_fade_start)/OPENING_FADE_SECONDS;
    for(k=0;k<3;k++)cl.cshifts[CSHIFT_BONUS].destcolor[k]=0;
    if(!(t<1)){cl.cshifts[CSHIFT_BONUS].percent=0;opening_fade_start=-1;return;}
    cl.cshifts[CSHIFT_BONUS].percent=(int)(255*(1-(t<0?0:t)));
}
/* Hold the intro script until the opening music is running; returns 1 while held. */
static int opening_music_hold(void) {
    if(!opening_music_pending)return 0;
    if(cls.state!=ca_connected || cls.signon!=SIGNONS){opening_music_frames=0;return 1;}
    if(!opening_music_frames++){opening_music_since=opening_fade_start=realtime;opening_fade();return 1;}
    if(opening_music_frames<OPENING_MUSIC_SETTLE_FRAMES || realtime-opening_music_since<OPENING_MUSIC_SETTLE_SECONDS)return 1;
    opening_music_pending=0;
    /* A quick test build without music says so once instead (aw_excluded.c). */
    if(!AW_MusicStartTrack(4) && !AW_ContentExcludedSay("music",0))Con_Printf("Selected opening track unavailable.\n");
    return 0;
}
static double elapsed,jiub_timer,guard_timer,upper_timer,deck_timer;
static int deck_state;
/* Named test entry points, not arbitrary map/command strings. Add future
 * transports here with their own setup and regression fixture. */
typedef struct {const char *name,*map;} debug_scene_t;
static const debug_scene_t debug_scenes[]={{"headselection","seyda"},{NULL,NULL}};
static const debug_scene_t *debug_scene;
static int debug_scene_ready;
#define player_name aw_story.name
static edict_t *roles[9];
int (*aw_intro_census_legacy)(void);   /* aw_opening.c AW_CensusLegacy, set in aw_debug.c */
static edict_t *player(void){return svs.clients[0].edict;}
/* Region loads can drop actors outside the new sub-cell and compact the edict
 * table after AW_IntroSpawn bound the roles. Clear any role that no longer
 * points at a live edict of the current map before it is used. */
static void validate_roles(void) {
    int i;long b;
    for(i=0;i<9;i++){
        edict_t *e=roles[i];
        if(!e)continue;
        b=((byte *)e-(byte *)sv.edicts)/pr_edict_size;
        if((byte *)e<(byte *)sv.edicts || b<1 || b>=sv.num_edicts || e->free)roles[i]=NULL;
    }
}
static float distance(edict_t *a,edict_t *b){vec3_t d;VectorSubtract(a->v.origin,b->v.origin,d);return Length(d);}
static void face(edict_t *actor){vec3_t d;VectorSubtract(player()->v.origin,actor->v.origin,d);actor->v.angles[1]=Q_atan2(d[1],d[0])*180/M_PI-90;}
/* NPC-CONVERSATION-FACING-23 (the maintainer's rule, 4 December 2026: a speaker who talks to the player faces him while
 * it talks): the opening's speaker turns toward the player for as long as its line plays, not only at its start (face()
 * above, the only turn since v0.0.19: a player who moved during a line saw the ship's deck guard talk to the place he
 * had left). The original's turn: OpenMW 0.51 apps/openmw/mwmechanics/actors.cpp turnActorToFacePlayer, aimed again at
 * each greeting update while the greeting lasts, turns an actor that stands toward the player at its turning speed
 * (steering.cpp zTurn; steering.hpp getAngularVelocity: at least 15 degrees a frame at 60 frames a second, 900 a
 * second). A speaker that walks keeps the walk's facing (aw_nav.c sets aw_moving: the hold guard's and the dock guard's
 * routes), and the dock guard after the race form keeps his own (his walk, then the slow turn at his post,
 * PIER-GUARD-POST-STUCK-67, aw_opening.c). */
#define AW_SPEAKER_TURN 900.0f
static int speaker_role;static double speaker_left;
static void speaker_face(double dt) {
    edict_t *actor;eval_t *moving;
    if(!speaker_role)return;
    speaker_left-=dt;
    actor=speaker_role>0 && speaker_role<9?roles[speaker_role]:NULL;
    if(!actor || speaker_left<=0 || AW_SpeechRemaining()<=0){speaker_role=0;return;}
    if(speaker_role==5 && aw_story.dock==-1)return;
    moving=GetEdictFieldValue(actor,"aw_moving");
    if(moving && moving->_float)return;
    AW_ActorTurnToward(actor,player()->v.origin,AW_SPEAKER_TURN,dt);
}
static int say(int role,const char *stem) {
    FILE *f=NULL;char path[96],text[2048],expanded[2048];int n;sfx_t *sound;edict_t *actor;double duration;
    validate_roles();actor=role>0 && role<9?roles[role]:NULL;
    if(!actor || AW_SpeechRemaining()>0)return 0;
    sprintf(path,"intro/%s.txt",stem);n=COM_FOpenFile(path,&f);
    if(!f)return -1;
    if(n<1 || n>(int)sizeof(text) || fread(text,1,n,f)!=(size_t)n || text[n-1]){fclose(f);return -1;}fclose(f);
    sprintf(path,"intro/%s.wav",stem);sound=S_PrecacheSound(path);if(!sound)return -1;
    face(actor);S_StartSound(NUM_FOR_EDICT(actor),2,sound,actor->v.origin,.9,1);
    duration=AW_SpeechRemaining();if(duration<=0)return -1;
    speaker_role=role;speaker_left=duration;   /* NPC-CONVERSATION-FACING-23: turned to the player while it plays */
    AW_ExpandPlayerName(expanded,sizeof(expanded),text);
    AW_UIVoiceSubtitle(pr_strings+actor->v.netname,expanded,duration);
    Con_Printf("Intro speech: %s (%ld ms)\n",stem,(long)(duration*1000));return 1;
}
static void failure(const char *reason) {
    failed=1;unlocked=1;prompt=0;
    AW_ControlSet(AW_CONTROL_PLAYER,1);   /* the scripts' Controls switch too (OPENING-FIGHTING-ON-BEFORE-PAPERS-66) */
    Con_Printf("Intro stopped: %s. Movement unlocked for inspection.\n",reason);
    AW_UISubtitle("Intro checkpoint",reason,12);
}
int AW_IntroSpeak(int role,const char *stem) {
    int result=say(role,stem);if(result<0)failure("Required speech asset unavailable");return result>0;
}
/* CHARGEN-CLASS-CHOICE-NOT-ORIGINAL-71: the officer (role 6, CharGenClassNPC's speaker) reads a class question aloud when
 * it opens (OpenMW 0.51 showClassQuestionDialog: say the question's sound; the original's CharGen QA<N> lines, converted
 * by tools/prepare_chargen.py), through his own speech path (the line, its subtitle, his mouth); a line the image lacks is
 * no failure of the registration: the question shows without its voice. Answered, the reading stops at once
 * (onClassQuestionChosen: stopSay). aw_character.c calls them through aw_chargen_voice / aw_chargen_voice_stop. */
static int question_spoken;
static int class_question_voice(const char *stem) {
    int result=say(6,stem);
    question_spoken=result>0;
    if(result<0)Con_Printf("Class question voice unavailable: %s\n",stem);
    return result>0;
}
static void class_question_voice_stop(void) {
    edict_t *actor;
    if(!question_spoken)return;
    question_spoken=0;actor=AW_IntroRole(6);
    if(actor)S_StopSound(NUM_FOR_EDICT(actor),2);
    AW_UISubtitle("","",0);
}
edict_t *AW_IntroRole(int role){validate_roles();return role>0 && role<9?roles[role]:NULL;}
static int travel(float x,float y,float z) {
    vec3_t goal;goal[0]=x*.25;goal[1]=y*.25;goal[2]=z*.25;
    if(!AW_NavStart(roles[2],goal)){failure("No connected guard route");return 0;}return 1;
}
/* NEWGAME-STATE-RESET-62: New Game resets every registered game state (aw_reset.h, set by aw_loadfail.c); without the
 * registry (host tests) the three resets it holds */
void (*aw_game_reset)(int new_game);
void AW_IntroBegin(void) {
    debug_scene=NULL;debug_scene_ready=0;
    if(aw_game_reset)aw_game_reset(1);
    else {AW_StoryReset(1);AW_CharacterReset();AW_SaveReset();}
    pending=1;active=0;deck_state=0;deck_timer=0;IN_AWClearButtons();key_dest=key_game;
    opening_music_pending=1;opening_music_frames=0;AW_MusicHold();
    AW_EndLoadingStyle();
    AW_SetNextLoadingStyle(AW_LOADING_BLANK);
    /* A screen update can happen before the queued map command runs. Select
     * black now as well as throughout the subsequent reconnect/sign-on. */
    AW_BeginLoadingStyle();
    Cbuf_AddText("map prison\n");
}
/* dbg completegamerestart (OPENING-PLAYED-FROM-RESTART-75; the command in aw_loadfail.c): 1 intro skipped, 2 intro
 * played, 3 the disk has no intro video; its result line once the ship's opening has started (AW_IntroSpawn) or failed
 * there, then 0. The restart's own request, carried through the New Game it starts to the ship's first frame, so it is
 * no state of the reset registry (whose New Game reset runs inside that New Game); a menu New Game clears it. */
static int complete_restart;
static void complete_restart_end(const char *why) {
    static const char *const how[4]={"","intro skipped","intro played","no intro video on this disk"};
    int k=complete_restart;
    complete_restart=0;
    if(k<1 || k>3)return;
    if(why)Con_Printf("dbg completegamerestart: FAILED: %s (%s)\n",why,how[k]);
    else Con_Printf("dbg completegamerestart: new game started (%s)\n",how[k]);
}
const char *AW_IntroOpeningMissing(void) {
    FILE *f=NULL;
    if(AW_MiniwindActive())return "this partial-area build has no ship opening (its New Game is the quick start)";
    if(AW_SkipCensus())return "this build starts without the ship (its New Game is the quick character screen)";
    if(COM_FOpenFile("intro/chargenname1.txt",&f)<0 || !f)return "the opening's converted assets are not on this disk";
    fclose(f);return NULL;
}
/* after the running game has ended (aw_loadfail.c): New Game's own path, the intro video first unless SKIP_INTRO */
void AW_IntroCompleteRestart(int skip_intro) {
    debug_scene=NULL;debug_scene_ready=0;active=prompt=pending=0;
    /* a movie or the Fast RAM box still up (the main menu's logo, a debug video) ends without its own next step */
    AW_MovieCancel();
    IN_AWClearButtons();key_dest=key_game;
    if(skip_intro){complete_restart=1;AW_IntroBegin();return;}
    complete_restart=2;
    if(!AW_MovieStart()){complete_restart=3;AW_IntroBegin();}
}
static void new_game(void) {
    FILE *f=NULL;
    complete_restart=0;   /* a menu New Game is no complete restart */
    /* A partial-area build has no ship opening: New Game is its quick start (aw_miniwind.c). */
    if(AW_MiniwindActive()){Cbuf_AddText("aw_quick_start\n");return;}
    /* --skip-census: the quick character screen in Seyda Neen, no ship (aw_scene.c). */
    if(AW_SkipCensus()){Cbuf_AddText("aw_quick_start\n");return;}
    if(COM_FOpenFile("intro/chargenname1.txt",&f)<0 || !f){Con_Printf("Convert owned introductory assets before starting a new game.\n");return;}
    fclose(f);debug_scene=NULL;debug_scene_ready=0;active=prompt=pending=0;CL_Disconnect();
    IN_AWClearButtons();key_dest=key_game;
    if(!AW_MovieStart())AW_IntroBegin();
}
static void debug_scene_command(void) {
    const debug_scene_t *scene;char path[48],command[48];int size;
    vec3_t dock={587.5f,-353.25f,31.5f};
    if(cmd_source!=src_command)return; /* Never accept a remote client request. */
    if(Cmd_Argc()==1 || (Cmd_Argc()==2 && !Q_strcasecmp(Cmd_Argv(1),"list"))){
        Con_Printf("dbg tpscene <scene>: transport to a fresh test scene. Unsaved progress is reset.\n");
        for(scene=debug_scenes;scene->name;scene++)Con_Printf(" %s\n",scene->name);
        return;
    }
    for(scene=debug_scenes;scene->name;scene++)if(!Q_strcasecmp(Cmd_Argv(1),(char *)scene->name))break;
    if(Cmd_Argc()!=2 || !scene->name){Con_Printf("Unknown scene; use dbg tpscene list.\n");return;}
    if(cls.state==ca_dedicated || cls.demoplayback || svs.maxclients!=1 ||
       (cls.state==ca_connected && !sv.active) || AW_MovieActive() ||
       AW_ReaderActive() || AW_GalleryModal()){
        Con_Printf("Use tpscene from the local main menu or game, outside video/reader/gallery playback.\n");return;
    }
    size=AW_SceneMapSize(scene->map,path,sizeof(path));
    if(size<124 || !AW_CharacterLoad()){
        Con_Printf("Debug scene needs the converted map and character catalogue; current game retained.\n");return;
    }
    if(!AW_RegionSelect(scene->map,dock,1)){
        Con_Printf("Debug dock region unavailable; current game retained.\n");return;
    }
    AW_SceneCancelTransition();
    AW_StoryReset(1);AW_CharacterReset();AW_SaveReset();
    strcpy(player_name,"Scene Tester");
    AW_DebugUse(AW_DEBUG_USE_TELEPORT);   /* SAVE-ANCESTRY-75: the debug-use mark: a test scene, after the reset */
    AW_StoryTransition(AW_STAGE_DOCK);aw_story.dock=30;
    active=pending=prompt=failed=deck_state=0;deck_timer=0;unlocked=1;
    debug_scene=scene;debug_scene_ready=0;
    IN_AWClearButtons();key_dest=key_game;
    /* Host_Map_f preserves the existing soundtrack; no movie/music restart. */
    AW_EndLoadingStyle();AW_SetNextLoadingStyle(AW_LOADING_BLANK);AW_BeginLoadingStyle();
    sprintf(command,"map %s",scene->map);
    Cmd_ExecuteString(command,src_command);
    if(!sv.active){debug_scene=NULL;debug_scene_ready=0;aw_story.dock=-1;
        Con_Printf("Debug scene map load failed; no scene acceptance claimed.\n");}
}
static int debug_scene_spawn(void) {
    vec3_t start;edict_t *guard=roles[5];
    if(!debug_scene)return 0;
    debug_scene_ready=0;
    if(strcmp(sv.name,debug_scene->map) || !guard || !AW_BarrierLoad() || !AW_NavLoad(sv.name))goto failed;
    /* Anchor to the converted dock guard, not an unrelated town-centre spawn.
     * The ordinary hull/ground check validates this nearby test viewpoint. */
    VectorCopy(guard->v.origin,start);start[0]+=32;
    start[2]+=guard->v.mins[2]-player()->v.mins[2];
    if(!AW_InteriorPlace(player(),start))goto failed;
    player()->v.angles[0]=0;player()->v.angles[1]=180;player()->v.angles[2]=0;
    player()->v.fixangle=1;debug_scene_ready=1;
    return 1;
failed:
    debug_scene=NULL;aw_story.dock=-1;
    failure("Debug scene requires the dock guard, navigation, barriers and a clear arrival");
    return 1;
}
void AW_IntroSpawn(void) {
    int i,role;edict_t *e;eval_t *v;vec3_t start={15.25,-33.75,22.875};
    /* Entity pointers belong to the current map. Rebind even after the ship
     * adapter ends; keep the deck guard's local state across door round trips. */
    memset(roles,0,sizeof(roles));
    for(i=1;i<sv.num_edicts;i++){e=EDICT_NUM(i);if(e->free)continue;v=GetEdictFieldValue(e,"aw_intro_role");role=v?(int)v->_float:0;
        /* CENSUS-INTRO-SCRIPTS-62: Sellus Gravius is an ordinary speaker (the dialogue window, his own greetings and
         * result scripts); role 7 stays bound, by his record id once the field is cleared, for the distance rules */
        /* (the clerk, role 6, and the door guard, role 8, too: their own scripts and the dialogue window) */
        if(role>=6 && role<=8 && !(aw_intro_census_legacy && aw_intro_census_legacy()) && v)v->_float=0;
        if(!role){eval_t *id=GetEdictFieldValue(e,"aw_source_id");const char *s=id && id->string?pr_strings+id->string:"";
            role=!Q_strcasecmp((char *)s,(char *)"chargen class")?6:!Q_strcasecmp((char *)s,(char *)"chargen captain")?7:
                 !Q_strcasecmp((char *)s,(char *)"chargen door guard")?8:0;}
        if(role>0 && role<9)roles[role]=e;}
    if(debug_scene_spawn())return;
    if(!pending){
        active=aw_story.stage==AW_STAGE_SHIP && !strcmp(sv.name,"prison");prompt=0;
        AW_NavLoad(sv.name);
        if(!strcmp(sv.name,"seyda") && aw_story.stage==AW_STAGE_SHIP){
            AW_StoryTransition(AW_STAGE_DOCK);
            /* OPENING-FIGHTING-ON-BEFORE-PAPERS-66: the ship left before the guard's movement box (only a console map
             * change can: the hatch is behind it): the ship's scripts end there, so the controls their walk would
             * have switched on are on, and the pier's own hold takes over */
            if(!unlocked)AW_ControlSet(AW_CONTROL_PLAYER,1);
        }
        return;
    }
    pending=0;active=1;jiub_state=guard_state=upper_state=prompt=unlocked=failed=0;elapsed=jiub_timer=guard_timer=upper_timer=0;
    player_name[0]=0;
    if(!AW_BarrierLoad()){failure("Required authored barriers unavailable");complete_restart_end("the ship's barriers");return;}
    if(strcmp(sv.name,"prison") || !roles[1] || !roles[2] || !AW_NavLoad("prison")){
        failure("Required ship actors or path grid unavailable");complete_restart_end("the ship's actors or path grid");return;}
    if(!AW_InteriorPlace(player(),start)){failure("Original starting position blocked");complete_restart_end("the start blocked");return;}
    player()->v.angles[0]=0;player()->v.angles[1]=110;player()->v.angles[2]=0;player()->v.fixangle=1;
    Con_Printf("Ship intro started: original name/escort script adapter.\n");
    complete_restart_end(NULL);   /* dbg completegamerestart's last line (OPENING-PLAYED-FROM-RESTART-75) */
}
void AW_IntroTick(void) {
    double dt;int result;
    if(!sv.active || sv.paused || key_dest!=key_game || AW_CharacterActive())return;
    validate_roles();
    dt=host_frametime;if(dt>.1)dt=.1;
    speaker_face(dt);   /* NPC-CONVERSATION-FACING-23: before every step below that may return */
    if(debug_scene){
        if(!debug_scene_ready || cls.state!=ca_connected || cls.signon!=SIGNONS)return;
        debug_scene=NULL;debug_scene_ready=0;
        if(strcmp(sv.name,"seyda") || !AW_CharacterOpen(1)){
            aw_story.dock=-1;failure("Debug head-selection preview unavailable");return;
        }
        AW_StoryTransition(AW_STAGE_RACE);aw_story.dock=40;aw_story.dock_timer=0;
        Con_Printf("Debug scene headselection ready. Accept to continue the dock registration flow.\n");
        return;
    }
    opening_fade();
    if(AW_OpeningTick())return;
    if(opening_music_hold())return;
    if(!strcmp(sv.name,"seyda") && roles[4] && !aw_story.ship_disabled){
        /* CharGenBoatNPC: timer advances only nearby, after speech ends. */
        if(distance(roles[4],player())<45 && AW_SpeechRemaining()<=0){
            if(!deck_state){if(say(4,"chargenboat1")>0){deck_state=10;deck_timer=0;}}
            else {
                deck_timer+=host_frametime;
                if(deck_timer>6 && say(4,"chargenboat2")>0)deck_timer=0;
            }
        }
        return;
    }
    if(!active || failed || strcmp(sv.name,"prison") || prompt)return;
    dt=host_frametime;if(dt>.1)dt=.1;elapsed+=dt;
    /* the repeat lines' timers advance only while the player is near, as the scripts' do (CharGenNameNPC state -1
     * within 150, CharGenWalkNPC state -1 within 150, CharGenBoatWomen within 180 and its last line done; v0.0.63,
     * the tracker's parity check, config/mwscript-counterparts.json); the timers of the other steps run as before */
    jiub_timer+=jiub_state!=50 || distance(roles[1],player())<37.5?dt:0;
    guard_timer+=guard_state!=70 || distance(roles[2],player())<37.5?dt:0;
    upper_timer+=roles[3] && distance(roles[3],player())<45 && AW_SpeechRemaining()<=0?dt:0;
    if(jiub_state==0 && jiub_timer>=1 && AW_IntroSpeak(1,"chargenname1")){jiub_state=10;jiub_timer=0;}
    else if(jiub_state==10 && AW_SpeechRemaining()<=0){prompt=1;prompt_opened++;IN_AWClearButtons();}
    else if(jiub_state==20 && jiub_timer>=1 && AW_IntroSpeak(1,"chargenname2")){jiub_state=40;jiub_timer=0;}
    else if(jiub_state==40 && distance(roles[1],roles[2])<=100 && AW_IntroSpeak(1,"chargenname3")){jiub_state=50;jiub_timer=5;}
    else if(jiub_state==50 && jiub_timer>14 && distance(roles[1],player())<37.5 && AW_IntroSpeak(1,"chargenname4"))jiub_timer=0;
    if(guard_state==0 && guard_timer>8 && travel(90,-90,-88)){guard_state=10;guard_timer=0;}
    else if(guard_state==10 || guard_state==50 || guard_state==57){
        result=AW_NavStep(dt,guard_state==50);
        if(result<0){failure("Guard route blocked; inspect collision before continuing");return;}
        if(result>0){if(guard_state==10)guard_state=20;
            else if(guard_state==50){if(travel(185,174,170))guard_state=57;}
            else guard_state=60;}
    }else if(guard_state==20 && AW_IntroSpeak(2,"chargenwalk1"))guard_state=30;   /* arrived: his line (CharGenWalkNPC
                                                                                 * state 20; OPENING-SHIP-GUARD-STEPS-63) */
    else if(guard_state==30 && AW_SpeechRemaining()<=0){prompt=2;prompt_opened++;IN_AWClearButtons();}
    else if(guard_state==60 && distance(roles[2],player())<=50 && AW_IntroSpeak(2,"chargenwalk2")){guard_state=70;guard_timer=0;}
    else if(guard_state==70 && guard_timer>6 && distance(roles[2],player())<37.5 && AW_IntroSpeak(2,"chargenwalk3"))guard_timer=0;
    if(unlocked && roles[3] && distance(roles[3],player())<45 && (!upper_state || upper_timer>6) &&
       AW_IntroSpeak(3,upper_state?"chargenwoman2":"chargenwoman1")){upper_state=1;upper_timer=0;}
}
/* aw_combat.c: the player is knocked down or out (controls locked). Defined
 * here, beside its callers, NULL in fixtures without the combat layer. */
int (*aw_combat_input_locked)(void);
/* aw_view.c: the player is dead (PLAYER-DEATH-LIMBO-35): no talk, activate, attack or movement. */
int (*aw_death_input_locked)(void);
static int dead_locked(void){return aw_death_input_locked && aw_death_input_locked();}
/* Character panels: the census menus and the quick character screen (aw_quickchar.c). */
static int character_modal(void){return AW_CharacterActive() || AW_QuickCharActive();}
/* On-demand only: bind a failed physical-input report to its actual gates. */
void AW_IntroInputReport(void) {
    Con_Printf("Input gates: combat %d death %d intro %d failed %d unlocked %d opening %d character %d quickchar %d debug %d story %d fighting %d restricted %d scripts-off %d\n",
        aw_combat_input_locked && aw_combat_input_locked(),dead_locked(),
        active,failed,unlocked,AW_OpeningLocked(),AW_CharacterActive(),AW_QuickCharActive(),
        AW_DebugTestInputActive(),aw_story.stage,AW_StoryFighting(),AW_StoryRestricted(),AW_ControlsDisabled());
}
/* The scripts' control switches (aw_story.h, MWSCRIPT-PLAYER-CONTROL-62), after the opening's own rule: OpenMW 0.51
 * playercontrols.lua (Controls off: no movement, jump, attack or readying; Jumping off: no jump; Fighting off: the
 * weapon is not drawn) and mousemanager.cpp (Looking off: the mouse and keys do not turn the player). Disabling the
 * looking sets the player's rotation to 0 first, as controlswitch.cpp set() does (also when a save loads with it off). */
static int looking_was_off;static float looking_angles[3];
static void script_looking(void){
    if(AW_ControlAllowed(AW_CONTROL_LOOKING)){looking_was_off=0;return;}
    if(!looking_was_off){looking_was_off=1;looking_angles[0]=looking_angles[1]=looking_angles[2]=0;}
    cl.viewangles[0]=looking_angles[0];cl.viewangles[1]=looking_angles[1];cl.viewangles[2]=looking_angles[2];
}
void AW_IntroMove(usercmd_t *cmd) {
    if((aw_combat_input_locked && aw_combat_input_locked()) || dead_locked()){cmd->forwardmove=cmd->sidemove=cmd->upmove=0;return;}
    if(AW_DebugTestInputActive() && !character_modal())return;
    script_looking();
    if((active && !failed && !unlocked) || AW_OpeningLocked() || character_modal() || !AW_ControlAllowed(AW_CONTROL_PLAYER)){
        cmd->forwardmove=cmd->sidemove=cmd->upmove=0;}
}
int AW_IntroButtons(int bits){
    if((aw_combat_input_locked && aw_combat_input_locked()) || dead_locked())return 0;
    if(AW_DebugTestInputActive() && !character_modal())return bits;
    if((active && !failed) || AW_OpeningLocked() || character_modal() || !AW_ControlAllowed(AW_CONTROL_PLAYER))return 0;
    if(!AW_StoryFighting() || !AW_ControlAllowed(AW_CONTROL_FIGHTING))bits&=~1;
    if(AW_StoryRestricted() || !AW_ControlAllowed(AW_CONTROL_JUMPING))bits&=~2;
    return bits;
}
int AW_IntroImpulse(int impulse){
    if((aw_combat_input_locked && aw_combat_input_locked()) || dead_locked())return 0;
    if(AW_DebugTestInputActive() && !character_modal())return impulse;
    return ((active && !failed) || !AW_StoryFighting() || AW_OpeningLocked() || character_modal() ||
            !AW_ControlAllowed(AW_CONTROL_PLAYER|AW_CONTROL_FIGHTING)) && impulse==202?0:impulse;
}
int AW_IntroUse(void){return (active && !failed && !unlocked) || AW_OpeningLocked() || character_modal() || dead_locked();}
int AW_IntroPromptActive(void){return prompt!=0;}
/* aw_ui.c aw_ui_still_opening: which opening of a window is in front while nothing in the view behind it moves. 0 while a
 * voice line plays: its speaker's mouth goes on in the held world (NPC-TALK-MOUTH-STILL-69). */
extern int (*aw_ui_still_opening)(void);
static int still_opening(void){return prompt && AW_SpeechRemaining()<=0?prompt_opened:0;}
/* The original name entry's editing, shared by the ship's prompt and the quick
 * character screen's name page (aw_quickchar.c): 1 when Enter accepts a name. */
int AW_NameEdit(char *name,int capacity,int key) {
    int n=strlen(name);
    if(key==K_BACKSPACE && n)name[n-1]=0;
    else if(key>=32 && key<127 && n<capacity-1){name[n]=key;name[n+1]=0;}
    else if(key==K_ENTER && n)return 1;
    return 0;
}
/* The name line and its caret. Original font punctuation can be ornamental:
 * the input caret is geometry. */
void AW_NameDraw(int x,int y,const char *name) {
    int caret_height;
    AW_UIText(x,y,name,-1);
    caret_height=AW_UIFontSize();if(!caret_height)caret_height=8;
    AW_UIFill(x+1+AW_UIWidth(name),y,1,caret_height,AW_UIColor(223,199,144));
}
/* CONTAINER-WINDOW-59: the container strip's keys and drawing (aw_cstrip.c sets them; NULL: no strip) */
int (*aw_cstrip_key)(int key);
/* EnableNameMenu (v0.0.63, MWSCRIPT-GAPS-63; OpenMW guiextensions.cpp OpShowDialogue GM_Name): the name window, the
 * same prompt the ship's hand-written steps open; a script's opening leaves the steps' own state alone. 1 opened. */
static int name_scripted;
int AW_IntroNamePrompt(void) {
    if(!active || prompt)return 0;
    prompt=1;prompt_opened++;name_scripted=1;IN_AWClearButtons();
    return 1;
}
int AW_IntroNamePromptOpen(void) {return prompt==1;}
void (*aw_cstrip_draw)(void);
/* OPENING-TUTORIAL-KEYS-65 (aw_textdef.c sets it): SOURCE's text defines filled in with the player's values and bound
 * keys into OUT; 1 when done (NULL in fixtures without the text defines) */
int (*aw_intro_hint_text)(const char *source,char *out,int capacity);
int AW_IntroKey(int key) {
    if(AW_ReaderKey(key) || (aw_cstrip_key && aw_cstrip_key(key)) || AW_CharacterKey(key) || AW_QuickCharKey(key))return 1;
    if(!active || !prompt || key_dest!=key_game)return 0;
    if(key==K_ESCAPE)return 0;
    if(prompt==1){
        if(AW_NameEdit(player_name,sizeof(player_name),key)){
            prompt=0;Con_Printf("Player name accepted.\n");
            if(!name_scripted){jiub_state=20;jiub_timer=0;}   /* the script's own wait goes on (CharGenNameNPC) */
            name_scripted=0;
        }
    }else if(prompt==2 && key==K_ENTER){
        /* CharGenWalkNPC's step 40: EnablePlayerControls after the movement box, then the escort; the switch CharGen
         * turned off at the new game's start goes on with it (OPENING-FIGHTING-ON-BEFORE-PAPERS-66) */
        prompt=0;unlocked=1;AW_ControlSet(AW_CONTROL_PLAYER,1);if(travel(195,100,170))guard_state=50;}
    return 1;
}
void AW_IntroDraw(void) {
    int y;extern int scr_copyeverything;
    if(key_dest==key_game && (character_modal() || AW_ReaderActive() || prompt))scr_copyeverything=1;
    AW_CharacterDraw();AW_QuickCharDraw();AW_ReaderDraw();if(aw_cstrip_draw)aw_cstrip_draw();
    if(!prompt || key_dest!=key_game)return;
    y=r_refdef.vrect.y+r_refdef.vrect.height;
    if(prompt==1){AW_UIBox(0,y,vid.width,vid.height-y);AW_UIText(10,y+4,"Name (Enter to accept)",-1);AW_NameDraw(10,y+22,player_name);}
    /* CharGenWalkNPC's own hint, with AmiWind's keys for its key names (OPENING-SHIP-GUARD-STEPS-63); the panel rises
     * over the view when its lines need the room (UI-TEXT-BOX-CLEARANCE-64: the last line touched the bottom edge) */
    else{
        /* OPENING-TUTORIAL-KEYS-65: the player's bound movement keys (the script's own ^Action defines, filled in by the
         * text defines when the engine has them, aw_textdef.c), the fixed letters only without them */
        static char hint[256];
        const char *text="W and S move forward and back. A and D move side to side, and the mouse looks around.\nEnter: Ok";
        if(aw_intro_hint_text && aw_intro_hint_text("^ActionForward and ^ActionBack move forward and back. "
           "^ActionSlideLeft and ^ActionSlideRight move side to side, and the mouse looks around.\nEnter: Ok",hint,sizeof(hint)))
            text=hint;
        AW_UITextPanel(0,vid.height,vid.width,vid.height-y,text,3);
    }
}
static void status(void){
    /* PIER-GUARD-POST-STUCK-67: "aw_intro_status fixed|direct" (dbg opening dock) chooses the dock guard's walk first */
    if(Cmd_Argc()>1 && !AW_OpeningDockRouteArg(Cmd_Argv(1))){
        Con_Printf("aw_intro_status [fixed / direct]: the dock guard's walk (fixed: the pier's centre line, the default; "
                   "direct: the earlier walk); no argument prints the opening's state\n");return;}
    Con_Printf("Intro active %ld / Jiub %ld / guard %ld / prompt %ld / unlocked %ld / failed %ld\n",
    (long)active,(long)jiub_state,(long)guard_state,(long)prompt,(long)unlocked,(long)failed);
    Con_Printf("Deck guard state %ld / nearby timer %ld ms\n",(long)deck_state,(long)(deck_timer*1000));
    /* NPC-CONVERSATION-FACING-23: the speaker's facing, for a session that checks it turns after the player: the
     * degrees between its facing and the player, and while a line plays its role and the line's time left */
    if(sv.active && svs.clients && player()){
        static const int shown[2]={4,5};   /* the deck guard, the dock guard */
        int i;
        validate_roles();
        for(i=0;i<2;i++){
            int k=shown[i];edict_t *a=roles[k];float off;
            if(!a)continue;
            off=(float)(Q_atan2(player()->v.origin[1]-a->v.origin[1],player()->v.origin[0]-a->v.origin[0])*180/M_PI-90)-
                a->v.angles[1];
            while(off>180)off-=360;
            while(off<-180)off+=360;
            Con_Printf("Speaker role %ld at %ld %ld / facing %ld degrees off the player\n",(long)k,(long)a->v.origin[0],
                       (long)a->v.origin[1],(long)(off<0?-off:off));
        }
        Con_Printf("Speaking: role %ld / %ld ms left\n",(long)speaker_role,(long)(speaker_role?speaker_left*1000:0));
    }
    Con_Printf("Opening %ld / dock %ld / census %ld / hall %ld / captain %ld\n",
        (long)aw_story.stage,(long)aw_story.dock,(long)aw_story.census,(long)aw_story.hall,(long)aw_story.captain);
    Con_Printf("CharGenState %ld / FindSpymaster %ld / papers %ld / ring %ld / package %ld\n",
        (long)AW_StateGet(&aw_state,AW_GLOBAL,"CharGenState"),
        (long)AW_StateGet(&aw_state,AW_JOURNAL,"A1_1_FindSpymaster"),
        (long)AW_Papers(),(long)AW_Ring(),(long)AW_Package());
    AW_OpeningDockStatus();}
void AW_IntroInit(void){AW_MovieInit();Cmd_AddCommand("aw_new_game",new_game);Cmd_AddCommand("aw_intro_status",status);Cmd_AddCommand("aw_tpscene",debug_scene_command);
    aw_chargen_voice=class_question_voice;aw_chargen_voice_stop=class_question_voice_stop;aw_ui_still_opening=still_opening;}
