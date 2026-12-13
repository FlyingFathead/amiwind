/* SPDX-License-Identifier: GPL-2.0-or-later
 * LOOT-WINDOW-GAME-NOT-PAUSED-72: every window holds the world, as in the original, by ONE rule (aw_ui.c
 * AW_ModalWorldFrozen): the container window (a container, a body, a companion's share), the inventory, the dialogue
 * window, the character windows, the console, and the ship's name entry and movement box (SHIP-PROMPTS-WORLD-NOT-
 * HELD-72: CharGenNameNPC's name window, CharGenWalkNPC's box with its Ok button). While one is open, N frames of the
 * real host frame (host.c) advance
 * no actor (SV_Physics: the QuakeC world, where the actors walk, think and greet), no game clock (AW_WaitTick), no
 * scene or opening step, no script time, and the world's clock for the actors' animation (AW_WorldClock) stands; the
 * screen, the sound, the music, the commands and the network are serviced every frame; the container window and the
 * console keep the frozen view drawn behind them. Before the fix the container window held nothing (the bystander
 * walked and greeted over a looted body) and the console held only Quake's own part of it.
 * MENU_CLIENT runs the real CL_ReadFromServer with the real aw_speech.c: the client clock and the entities stand under
 * every window, but a voice line already playing moves its speaker's mouth (NPC-TALK-MOUTH-STILL-69, the census
 * officer over the class questions, a dialogue window's speaker), as OpenMW keeps the say sound and its head animation
 * in a paused frame (mwrender/npcanimation.cpp HeadAnimationTime; read, not copied). */
#include "quakedef.h"
#include <assert.h>

server_t sv;server_static_t svs;keydest_t key_dest=key_game;
viddef_t vid;refdef_t r_refdef;int scr_fullupdate,scr_copyeverything;
byte *draw_chars;
static cvar_t *freeze,*black;
static int character,inventory,strip,talking,clears;

int AW_CharacterActive(void){return character;}
int AW_ReaderActive(void){return 0;}
int AW_GalleryModal(void){return 0;}
int AW_MovieActive(void){return 0;}
int AW_InventoryActive(void){return inventory;}
void IN_AWClearButtons(void){clears++;}
void Con_Printf(char *s,...){}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
void Cvar_RegisterVariable(cvar_t *c){c->value=atof(c->string);if(!strcmp(c->name,"aw_modal_freeze"))freeze=c;else if(!strcmp(c->name,"aw_modal_black"))black=c;}
void Cvar_SetValue(char *s,float value){(void)s;(void)value;}
void Cmd_AddCommand(char *s,void(*fn)(void)){}
char *Cmd_Argv(int n){return "";}
int Cmd_Argc(void){return 0;}
int COM_FOpenFile(char *s,FILE **f){*f=NULL;return -1;}
void AW_RemotePoll(void){}
int AW_PhotoModeActive(void){return 0;}
double AW_WorldClock(void);

/* the windows, each as the game opens it: the container window keeps key_dest on the game (aw_cstrip.c), the
 * inventory and the dialogue window are world windows (aw_worldui.c: key_menu), the character windows have their own
 * owner (aw_character.c), the console is Quake's; the ship's name entry and the guard's movement box are the opening's
 * own (aw_intro.c prompt 1 and 2, key_dest on the game; SHIP-PROMPTS-WORLD-NOT-HELD-72) */
enum {W_CONTAINER,W_INVENTORY,W_DIALOGUE,W_CHARGEN,W_CONSOLE,W_SHIPNAME,W_SHIPMOVE,W_COUNT};
static const char *window_name[W_COUNT]={"container","inventory","dialogue","chargen","console","ship's name",
    "ship's movement box"};
static int ship_prompt;
int AW_IntroPromptActive(void){return ship_prompt;}
static int strip_open(void){return strip;}
static int dialogue_open(void){return talking;}
static void window(int w,int open){
    strip=inventory=talking=character=ship_prompt=0;key_dest=key_game;
    if(!open)return;
    switch(w){
    case W_CONTAINER:strip=1;break;
    case W_INVENTORY:inventory=1;key_dest=key_menu;break;
    case W_DIALOGUE:talking=1;key_dest=key_menu;break;
    case W_CHARGEN:character=1;break;
    case W_CONSOLE:key_dest=key_console;break;
    case W_SHIPNAME:ship_prompt=1;break;
    case W_SHIPMOVE:ship_prompt=2;break;
    }
}
/* drawn over the frozen view, never over black: the container window, the console and the ship's two windows */
static int over_view(int w){return w==W_CONTAINER || w==W_CONSOLE || w==W_SHIPNAME || w==W_SHIPMOVE;}
static void rule(void){
    int w;
    AW_UIInit();assert(freeze && freeze->value==1 && black && black->value==1);
    aw_cstrip_open_now=strip_open;aw_ui_dialogue_backdrop=dialogue_open;
    sv.active=true;svs.maxclients=1;cls.state=ca_connected;cls.signon=SIGNONS;
    assert(!AW_ModalWorldFrozen());
    for(w=0;w<W_COUNT;w++){
        window(w,1);
        if(!AW_ModalWorldFrozen()){fprintf(stderr,"the %s window does not hold the world\n",window_name[w]);assert(0);}
        /* the container window, the console and the ship's windows are drawn over the frozen view, never over black */
        if(over_view(w))assert(!AW_ModalWorldHidden());
        else assert(AW_ModalWorldHidden());
        window(w,0);assert(!AW_ModalWorldFrozen());
    }
    /* one rule: the saved switch aw_modal_freeze 0 lets the container window hold nothing, as it lets the other
     * windows keep only Quake's own pause; the title screen and a demo are never held */
    freeze->value=0;window(W_CONTAINER,1);assert(!AW_ModalWorldFrozen());freeze->value=1;
    sv.active=false;assert(!AW_ModalWorldFrozen());sv.active=true;
    cls.demoplayback=true;assert(!AW_ModalWorldFrozen());cls.demoplayback=false;
    /* the hook unset (a build without the container window): the rule stands on the other windows */
    aw_cstrip_open_now=NULL;assert(!AW_ModalWorldFrozen());aw_cstrip_open_now=strip_open;
    window(W_CONTAINER,0);
}

#ifdef MENU_CLIENT
/* ---- the client: the clock and the entities stand, the speaker's mouth moves ---- */
double host_frametime=.02,realtime;byte *host_basepal;
cvar_t chase_active;
int soundtime;
double S_SceneVoiceRemaining(void){return 0;}
static int packets,parsed,scenery,harvest,tempents,magic;
void Host_Error(char *s,...){assert(0);}
int CL_GetMessage(void){if(packets){packets--;return 1;}return 0;}
#define SPEAKER 5
#define STANDER 4
/* the server's frame message: every actor on its own frame 0, the bystander a step further on in every message (were
 * the client to relink him he would be drawn there), the speaker where he is */
void CL_ParseServerMessage(void){
    int i;parsed++;cl.mtime[1]=cl.mtime[0];cl.mtime[0]=sv.time;
    for(i=STANDER;i<=SPEAKER;i++){entity_t *e=&cl_entities[i];e->msgtime=cl.mtime[0];e->frame=0;e->forcelink=false;}
    cl_entities[STANDER].msg_origins[1][0]=cl_entities[STANDER].msg_origins[0][0]=100+parsed;
}
void AW_SceneryLink(void){scenery++;}
void AW_HarvestLink(void){harvest++;}
void CL_UpdateTEnts(void){tempents++;}
void AW_MagicUpdate(void){magic++;}
void R_RemoveEfrags(entity_t *e){}
int aw_visedicts_dropped,aw_visedicts_dropped_frame;
void AW_VisedictDropped(void){}
void R_EntityParticles(entity_t *e){}
void R_RocketTrail(vec3_t a,vec3_t b,int kind){}
extern cvar_t aw_speech_envelope;
void AW_SpeechStartPcm(int,int,const char *,int,int,int,int,const void *,int);
/* 2 s at 11025: the line's loudness changes every 0.04 s (one mouth bin): silence, quiet, louder, loud */
static signed char pcm[22050];
int main(void){
    static model_t talk;int w,i,f,seen[4],kinds;float stander_x;
    rule();
    for(i=0;i<22050;i++){int amp=(i/441)%4*40;pcm[i]=(signed char)(i%2?amp:-amp);}
    strcpy(talk.name,"progs/np_census.mdl");talk.numframes=21;
    cl.num_entities=SPEAKER+1;cl_entities[STANDER].model=cl_entities[SPEAKER].model=&talk;
    aw_speech_envelope.value=1;
    for(w=0;w<W_COUNT;w++){
        double clock,now;
        /* the speaker starts his line in the world, the window opens over it */
        soundtime=100000;sv.time=cl.time=cl.mtime[0]=7;
        AW_SpeechStartPcm(SPEAKER,2,"pool/census_line.wav",soundtime,22050,11025,0,pcm,1);
        packets=1;CL_ReadFromServer();
        stander_x=cl_entities[STANDER].origin[0];now=cl.time;assert(stander_x>100);
        window(w,1);clock=AW_WorldClock();
        memset(seen,0,sizeof(seen));scenery=harvest=tempents=magic=0;
        for(f=0;f<40;f++){
            realtime+=host_frametime;soundtime+=11025/50;packets=1;CL_ReadFromServer();
            assert(cl.time==now && cl.oldtime==now);                   /* the client clock stands */
            assert(cl_entities[STANDER].origin[0]==stander_x);          /* nobody moves */
            assert(cl_entities[STANDER].frame==0);                      /* the bystander says nothing: his frame */
            i=(int)cl_entities[SPEAKER].frame;
            if(i<8 || i>11){fprintf(stderr,"%s: the speaker's frame %d is no talk pose\n",window_name[w],i);assert(0);}
            seen[i-8]=1;
            assert(AW_WorldClock()==clock);                             /* the actors' animation clock stands */
        }
        for(kinds=i=0;i<4;i++)kinds+=seen[i];
        if(kinds<3){fprintf(stderr,"%s: the speaker's mouth showed %d levels over a moving line\n",window_name[w],kinds);assert(0);}
        assert(!scenery && !harvest && !tempents && !magic);
        /* closed: the world goes on from where it stood, one frame later */
        window(w,0);sv.time=7.02;realtime+=host_frametime;packets=1;CL_ReadFromServer();
        assert(fabs(cl.time-7.02)<.00001 && scenery==1 && harvest==1 && tempents==1 && magic==1);
        assert(cl_entities[STANDER].origin[0]!=stander_x);
        AW_SpeechStop(-1,-1);
    }
    return 0;
}
#else
/* ---- the host frame: nothing of the world runs, everything of the machine does ---- */
client_static_t cls;client_state_t cl;
globalvars_t globals,*pr_global_struct=&globals;
vec3_t r_origin,vpn,vright,vup;
void _Host_Frame(float time);
static int physics,network,commands,presentation,audio,music,intro,waits,saves,scenes,extra_audio,rests;
static int steps,greetings;static double script_time;
void Sys_SendKeyEvents(void){}
void IN_Commands(void){}
void Cbuf_Execute(void){commands++;}
void Cbuf_AddText(char *s){assert(0);}
char *Sys_ConsoleInput(void){return NULL;}
void NET_Poll(void){network++;}
void CL_SendCmd(void){}
void SV_ClearDatagram(void){}
void SV_CheckForNewClients(void){}
void SV_RunClients(void){}
void SV_SendClientMessages(void){}
/* the QuakeC world: a bystander walks a step each frame and greets the player on his fifth (world.qc aw_greet) */
void SV_Physics(void){physics++;steps++;if(steps==5)greetings++;sv.time+=host_frametime;}
int CL_ReadFromServer(void){return 0;}
void SCR_UpdateScreen(void){presentation++;}
void S_Update(vec3_t a,vec3_t b,vec3_t c,vec3_t d){audio++;}
void S_ExtraUpdate(void){extra_audio++;}
void CDAudio_Update(void){music++;}
void CL_DecayLights(void){}
int AW_MovieDebugActive(void){return 0;}
void AW_MovieUpdate(void){}
void AW_StreamPresented(void){}
void AW_Mark(int n){}
void AW_EndMark(int n){}
void AW_IntroTick(void){intro++;}
void AW_WaitTick(void){waits++;}          /* the game clock (aw_wait.c) */
void AW_RestTick(void){rests++;}          /* a rest's hours pass under its own window (GETPCSLEEP-NOT-CARRIED-OUT-67) */
void AW_MwscriptTick(float dt){script_time+=dt;}   /* the scripts' timers advance by dt */
void AW_SaveTick(void){saves++;}
void AW_SceneTick(void){scenes++;}
void AW_ProfileFrame(void){}
void AW_FpuCountFrame(void){}
void AW_FpuCountInit(void){}
double Sys_FloatTime(void){return realtime;}
/* GAME-RECORDER-WORLD-CLOCK-73: while the gameplay recorder records or plays, the world's clock is the recorder's (the
 * game time of the frames it kept or played, aw_recorder.c AW_RecorderClock), from where it stood: a playback's
 * animation follows the recorded frames, not the wall clock; when the recorder lets go, realtime goes on from there.
 * Fails on the clock before: it read realtime under the recorder too (5 s of wall clock for 0.25 s of frames). */
static int recorder_on;static double recorder_time;
int AW_RecorderClock(double *t){if(!recorder_on)return 0;*t=recorder_time;return 1;}
static void recorder_clock(void){
    double from;
    window(W_CONTAINER,0);
    from=AW_WorldClock();
    recorder_on=1;recorder_time=0;
    assert(AW_WorldClock()==from);                       /* it begins where the clock stood */
    realtime+=5;recorder_time=.25;
    assert(fabs(AW_WorldClock()-(from+.25))<1e-9);       /* the recorded frames' time, not the 5 s of wall clock */
    window(W_CONSOLE,1);realtime+=2;                     /* a hold: the recorder's clock stands, and so does this */
    assert(fabs(AW_WorldClock()-(from+.25))<1e-9);
    window(W_CONSOLE,0);realtime+=1;recorder_time=.5;
    assert(fabs(AW_WorldClock()-(from+.5))<1e-9);
    recorder_on=0;
    assert(fabs(AW_WorldClock()-(from+.5))<1e-9);        /* let go: it goes on from there */
    realtime+=1;
    assert(fabs(AW_WorldClock()-(from+1.5))<1e-9);       /* by realtime again */
}
int main(void){
    int w,i;
    rule();
    recorder_clock();
    sv.time=7;
    for(w=0;w<W_COUNT;w++){
        int p=presentation,a=audio,m=music,c=commands,n=network,x=extra_audio;double t=sv.time,clock,resumed;
        /* the world runs before the window opens */
        _Host_Frame(.02f);assert(physics && script_time>0);
        physics=steps=greetings=intro=waits=scenes=0;script_time=0;t=sv.time;
        window(w,1);clock=AW_WorldClock();
        for(i=0;i<50;i++){_Host_Frame(.02f);assert(AW_WorldClock()==clock);}
        if(physics || steps || greetings || sv.time!=t || waits || intro || scenes || script_time!=0){
            fprintf(stderr,"the %s window: %d actor frames, %d steps, %d greetings, clock %d, opening %d, scene %d, "
                    "script time %.2f\n",window_name[w],physics,steps,greetings,waits,intro,scenes,script_time);
            assert(0);
        }
        assert(presentation-p==51 && audio-a==51 && extra_audio-x==51 && music-m==102);
        assert(commands-c==51 && network-n==51);
        /* closed: one frame on, never the second spent in the window */
        window(w,0);_Host_Frame(.02f);_Host_Frame(.02f);
        assert(physics==2 && fabs(sv.time-t-.04)<.00001 && waits==2 && scenes==2 && script_time>0);
        resumed=AW_WorldClock()-clock;assert(resumed>0 && resumed<.05);
    }
    assert(rests>0 && saves>0);
    return 0;
}
#endif
