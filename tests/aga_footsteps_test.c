/* SPDX-License-Identifier: GPL-2.0-or-later
 * Every actor's footsteps, compiled natively with the real engine parts (PLAYER-FOOTSTEPS-OPTION-SILENT-70,
 * STEP-CUTS-BODY-CHANNEL-SOUNDS-70): aw_glut.c (the player's own steps: one every aw_player_footstep_stride units
 * walked on the ground, left and right in turn, by the boots' class and the water, from the voice table's named
 * slots), aw_anim.c (an NPC's steps from its layout's files, a creature's from its row of the voice table),
 * aw_door_audio.c (a load door's opening and closing sound, on the view entity's body channel) and snd_dma.c (the
 * eight entity channels: a sound replaces the one of the same entity and entity channel, SND_PickChannel).
 *   aga_footsteps_test TABLE DOORS DOOR CREATURE
 * TABLE: an AWGL2 voice table (the builder's fixture, or a build's id1/npc-voices.lut); DOORS: an AWSFX2
 * door-sounds.txt; DOOR: a load door reference of it with a closing sound; CREATURE: a creature id of the table whose
 * step moments have sounds. Every rule broken is named, then the run fails.
 * The walk is the dev4 session's: Arrille's Tradehouse from its door (-61 -3) to the bed (12 -95) and back, twice
 * (about 470 units), at the walk speed measured there (29 units a second) and 20 frames a second. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "quakedef.h"
#include "aw_anim.h"
#include "aw_combat.h"
#include "aw_glut.h"
#include "aw_character.h"

server_t sv;server_static_t svs;client_static_t cls;client_state_t cl;
entity_t cl_entities[MAX_EDICTS];
char *pr_strings;double realtime;
void (*aw_combat_voice)(edict_t *,int);
int (*aw_combat_sound_warm)(const char *path);
int (*aw_combat_sound_event)(int event,edict_t *e,int arg,char *what);   /* aw_combat.c's; AW_GlutInit sets it */
aw_character_t aw_character;aw_race_t aw_races[16];int aw_race_count;
static char strings[4096];static int string_at=1;
static edict_t edicts[8];
static eval_t source_field[8];
static const char *table_path,*doors_path;
static cvar_t *steps_cvar,*stride_cvar,*npc_steps_cvar;
static float water_z=-1e9f;          /* SV_PointContents: water below this height */
static unsigned long point_tests;    /* SV_PointContents calls (the cost of the medium) */
extern sfx_t *known_sfx;extern int num_sfx;
static sfx_t sfx_table[512];         /* snd_dma.c MAX_SFX */

/* what the mixer was asked to start (snd_dma.c S_StartSound hands every started sound on to the speech tracks) */
#define STARTS 256
static struct {int entity,channel;char name[MAX_QPATH];} started[STARTS];
static int starts;
void AW_SpeechStartPcm(int entity,int channel,const char *name,int painted,int length,int speed,int pos,const void *pcm,int width){
    (void)painted;(void)length;(void)speed;(void)pos;(void)pcm;(void)width;
    assert(starts<STARTS);
    started[starts].entity=entity;started[starts].channel=channel;
    strncpy(started[starts].name,name,MAX_QPATH-1);starts++;
}
void AW_SpeechStart(int a,int b,const char *c,int d,int e,int f,int g){(void)a;(void)b;(void)c;(void)d;(void)e;(void)f;(void)g;}
void AW_SpeechStop(int a,int b){(void)a;(void)b;}
int AW_Interior(void){return 0;}
/* the samples' lengths (11,025 Hz): a step about 0.45 s and a door's closing 1.39 s as the image has them; a landing
 * that lasts 2 s, so it still plays when the next step comes */
static struct {sfxcache_t c;unsigned char more[8];} sample_step,sample_door,sample_land;
sfxcache_t *S_LoadSound(sfx_t *s){
    if(!strncmp(s->name,"doors/",6))return &sample_door.c;
    if(!strncmp(s->name,"land/",5))return &sample_land.c;
    return &sample_step.c;
}
void *Cache_Check(cache_user_t *c){return c->data;}
void Cache_Free(cache_user_t *c){(void)c;}
int Q_strlen(char *s){return (int)strlen(s);}
int Q_strcmp(char *a,char *b){return strcmp(a,b);}
int Q_atoi(char *s){return atoi(s);}
void Cmd_AddCommand(char *name,xcommand_t f){(void)name;(void)f;}
float Cvar_VariableValue(char *name){(void)name;return 0;}
void Cvar_SetValue(char *name,float v){(void)name;(void)v;}
int Cmd_Argc(void){return 1;}
char *Cmd_Argv(int i){(void)i;return "";}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
const aw_fighter_t *AW_CombatPlayer(void){return NULL;}   /* no fighter: bare feet (boots class 0) */
void Cvar_RegisterVariable(cvar_t *c){
    c->value=(float)atof(c->string);
    if(!strcmp(c->name,"aw_player_footsteps"))steps_cvar=c;
    if(!strcmp(c->name,"aw_player_footstep_stride"))stride_cvar=c;
    if(!strcmp(c->name,"aw_npc_footsteps"))npc_steps_cvar=c;
}
int Hunk_LowMark(void){return 0;}
void Hunk_FreeToLowMark(int m){(void)m;}
byte *COM_LoadHunkFile(char *p){(void)p;return NULL;}
model_t *Mod_FindName(char *n){(void)n;return NULL;}
model_t *Mod_ForName(char *n,qboolean crash){(void)n;(void)crash;return NULL;}
void Con_Printf(char *f,...){(void)f;}
void Con_DPrintf(char *f,...){(void)f;}
void Sys_Error(char *f,...){fprintf(stderr,"Sys_Error: %s\n",f);abort();}
int AW_CombatHealthPercent(edict_t *e){(void)e;return -1;}
int AW_MwscriptActorFaction(const char *record,char *out,int capacity){(void)record;(void)capacity;out[0]=0;return 0;}
int AW_MwscriptNpcRank(edict_t *e){(void)e;return -1;}
void AW_ExpandDialogue(char *out,int capacity,const char *source){strncpy(out,source,(size_t)capacity-1);out[capacity-1]=0;}
void AW_TextDefinesPlayer(aw_textdef_values_t *v){memset(v,0,sizeof(*v));}
static int open_file(const char *path,FILE **f){
    long n;*f=fopen(path,"rb");if(!*f)return -1;
    fseek(*f,0,SEEK_END);n=ftell(*f);fseek(*f,0,SEEK_SET);return (int)n;
}
int COM_FOpenFile(char *p,FILE **f){
    *f=NULL;
    if(!strcmp(p,"npc-voices.lut"))return open_file(table_path,f);
    if(!strcmp(p,"door-sounds.txt"))return open_file(doors_path,f);
    return -1;
}
int SV_PointContents(vec3_t p){point_tests++;return p[2]<water_z?CONTENTS_WATER:CONTENTS_EMPTY;}
trace_t SV_Move(vec3_t a,vec3_t mi,vec3_t ma,vec3_t b,int t,edict_t *e){trace_t x;(void)a;(void)mi;(void)ma;(void)b;(void)t;(void)e;memset(&x,0,sizeof(x));x.fraction=1;return x;}
/* the server's sound message as the client plays it (cl_parse.c CL_ParseStartSoundPacket: the same entity channel) */
static int server_channel=-1,server_volume=-1;static float server_attenuation=-1;
void SV_StartSound(edict_t *e,int channel,char *sample,int volume,float attenuation){
    sfx_t *s=S_PrecacheSound(sample);
    assert(channel>=0 && channel<=7 && volume>=0 && volume<=255);   /* the protocol's three bits */
    server_channel=channel;server_volume=volume;server_attenuation=attenuation;
    if(s)S_StartSound(NUM_FOR_EDICT(e),channel,s,e->v.origin,volume/255.0f,attenuation);
}
edict_t *AW_NPCTargetReach(edict_t *p,vec3_t angles,float reach){(void)p;(void)angles;(void)reach;return NULL;}
edict_t *EDICT_NUM(int n){assert(n>=0 && n<8);return &edicts[n];}
int NUM_FOR_EDICT(edict_t *e){return (int)(e-edicts);}
eval_t *GetEdictFieldValue(edict_t *e,char *name){
    return !strcmp(name,"aw_source_id")?&source_field[NUM_FOR_EDICT(e)]:NULL;
}
static int add_string(const char *s){int at=string_at;strcpy(strings+at,s);string_at+=(int)strlen(s)+1;return at;}
/* a rule the game must keep: every broken one is named, then the run fails (asserts guard the fixture itself) */
static int failures;
#define CHECK(cond,...) do{if(!(cond)){fprintf(stderr,"FAIL: ");fprintf(stderr,__VA_ARGS__);fputc('\n',stderr);failures++;}}while(0)

/* ---- the frame and the walk ---- */
#define FPS 20
#define SPEED 29.0f                  /* units a second: the dev4 session's walk (117 units in 4 s) */
static void frame(void){
    if(aw_player_steps)aw_player_steps();
    paintedtime+=11025/FPS;realtime+=1.0/FPS;
}
static int walk_to(float x,float y){
    edict_t *p=&edicts[1];int frames=0;const float step=SPEED/FPS;
    for(;;){
        float dx=x-p->v.origin[0],dy=y-p->v.origin[1],d=(float)sqrt(dx*dx+dy*dy);
        if(d<=step){p->v.origin[0]=x;p->v.origin[1]=y;frame();return frames+1;}
        p->v.origin[0]+=dx/d*step;p->v.origin[1]+=dy/d*step;frame();frames++;
    }
}
static int steps_of(int entity,int from){int n=0,k;for(k=from;k<starts;k++)if(started[k].entity==entity)n++;return n;}
/* the channel a sound plays on now (its sample still running), -1 none */
static int playing(int entity,const char *name){
    int i;
    for(i=NUM_AMBIENTS;i<NUM_AMBIENTS+MAX_DYNAMIC_CHANNELS;i++)
        if(channels[i].sfx && channels[i].entnum==entity && !strcmp(channels[i].sfx->name,name) && channels[i].end>paintedtime)
            return channels[i].entchannel;
    return -1;
}
static unsigned char *slurp(const char *path,long *size){
    FILE *f=fopen(path,"rb");unsigned char *d;
    assert(f);fseek(f,0,SEEK_END);*size=ftell(f);fseek(f,0,SEEK_SET);
    d=(unsigned char *)malloc((size_t)*size);assert(d);
    assert((long)fread(d,1,(size_t)*size,f)==*size);fclose(f);
    return d;
}
/* the mixer's name of a named slot's sound ("pool/a<16 hex>.wav"), from the table itself */
static void slot_name(const aw_glut_t *g,int slot,char *out){
    char path[AW_GLUT_POOL_PATH];int s=AW_GlutSlotSound(g,slot);
    assert(s>=0 && AW_GlutSoundMapped(g,s) && AW_GlutPoolPath(g,s,path,sizeof(path)));
    strcpy(out,path+6);
}

int main(int argc,char **argv){
    long size,resident;unsigned char *data;aw_glut_t g;dma_t dma;
    char left[40],right[40],wade_left[40],wade_right[40],swim_right[40],creature_step[40];
    int i,before,legs,total_frames=0,player_channel=-1;float walked_units=0;
    assert(argc==5);
    table_path=argv[1];doors_path=argv[2];
    data=slurp(table_path,&size);resident=AW_GlutResidentSize(data,size);
    assert(resident>AW_GLUT_HEADER && AW_GlutOpen(&g,data,resident,size));
    slot_name(&g,AW_SLOT_FOOT_BARE_LEFT,left);slot_name(&g,AW_SLOT_FOOT_BARE_RIGHT,right);
    slot_name(&g,AW_SLOT_FOOT_WATER_LEFT,wade_left);slot_name(&g,AW_SLOT_FOOT_WATER_RIGHT,wade_right);
    slot_name(&g,AW_SLOT_SWIM_RIGHT,swim_right);
    /* the sound system as the engine starts it: stereo at 11,025 Hz, the dynamic channels, the view entity 1 */
    memset(&dma,0,sizeof(dma));dma.channels=2;dma.speed=11025;shm=&dma;sound_started=1;
    known_sfx=sfx_table;num_sfx=0;total_channels=NUM_AMBIENTS+MAX_DYNAMIC_CHANNELS;cl.viewentity=1;
    sample_step.c.length=4961;sample_step.c.loopstart=-1;sample_step.c.speed=11025;sample_step.c.width=1;
    sample_door.c=sample_step.c;sample_door.c.length=15292;
    sample_land.c=sample_step.c;sample_land.c.length=22050;   /* longer than the walk to the next step (0.9 s) */
    pr_strings=strings;cls.state=ca_connected;svs.maxclients=1;sv.active=true;
    edicts[1].v.health=100;edicts[1].v.max_health=100;edicts[1].v.flags=FL_ONGROUND;edicts[1].v.maxs[2]=32;
    edicts[1].v.origin[0]=-61;edicts[1].v.origin[1]=-3;edicts[1].v.origin[2]=64;
    AW_AnimInit();AW_GlutInit();AW_DoorAudioInit();
    assert(aw_player_steps && steps_cvar && stride_cvar && npc_steps_cvar);

    /* 1. the player's own steps are off by default and saved (the maintainer's rule: off unless switched on) */
    assert(steps_cvar->value==0 && steps_cvar->archive);
    before=starts;walk_to(12,-95);walk_to(-61,-3);
    assert(steps_of(1,before)==0);

    /* 2. on: the dev4 session's four walks play a step every stride walked, left and right in turn, bare feet */
    steps_cvar->value=1;before=starts;point_tests=0;
    for(legs=0;legs<4;legs++){
        float x=legs%2?-61:12,y=legs%2?-3:-95,dx=x-edicts[1].v.origin[0],dy=y-edicts[1].v.origin[1];
        walked_units+=(float)sqrt(dx*dx+dy*dy);total_frames+=walk_to(x,y);
    }
    {int n=steps_of(1,before),lo=(int)(walked_units/(stride_cvar->value+SPEED/FPS))-1,hi=(int)(walked_units/stride_cvar->value);
     printf("the player: %d steps in %.0f units walked over %d frames\n",n,walked_units,total_frames);
     CHECK(n>=lo && n<=hi,"%d steps in %.0f units, want %d..%d",n,walked_units,lo,hi);
     for(i=before;i<starts;i++){
         CHECK(!strcmp(started[i].name,left) || !strcmp(started[i].name,right),"step %d: %s, not a bare foot",i-before,
               started[i].name);
         if(i>before)CHECK(strcmp(started[i].name,started[i-1].name),"steps %d and %d: the same foot",i-before-1,i-before);
         /* STEP-CUTS-BODY-CHANNEL-SOUNDS-70: a step is not on the body channel (4), where the door, the landing,
            the drowning and the water sounds of the same actor play; every step on one channel */
         if(i==before)CHECK(started[i].channel!=4,"the player's steps are on the body channel 4");
         assert(player_channel<0 || started[i].channel==player_channel);player_channel=started[i].channel;
     }
     /* a step replaces only the actor's own step before it: at most one of the player's steps sounds at a time */
     {int k,sounding=0;for(k=NUM_AMBIENTS;k<NUM_AMBIENTS+MAX_DYNAMIC_CHANNELS;k++)
         if(channels[k].sfx && channels[k].entnum==1 && channels[k].end>paintedtime &&
            (!strcmp(channels[k].sfx->name,left) || !strcmp(channels[k].sfx->name,right)))sounding++;
      assert(sounding<=1);}
     /* the cost on the ground: the water is looked at only when a step is due (two point tests a step), never in
        the frames between (the maintainer asked whether the option costs frame time) */
     CHECK(point_tests==2UL*(unsigned long)n,"%lu point tests for %d steps over %d frames, want 2 a step",point_tests,n,
           total_frames);}

    /* 3. standing still with the option on: nothing plays, nothing is looked at */
    before=starts;point_tests=0;for(i=0;i<FPS*3;i++)frame();
    CHECK(steps_of(1,before)==0,"a step while standing still");
    CHECK(point_tests==0,"%lu point tests in %d frames standing still, want none",point_tests,FPS*3);

    /* 4. a load door's closing sound at the arrival (aw_scene.c plays it, aw_door_audio.c on the view entity's body
          channel) keeps playing when the player walks off at once: the next step does not cut it */
    {char door[MAX_QPATH];float seconds;
     before=starts;
     seconds=AW_DoorSound((unsigned)strtoul(argv[3],NULL,10),1);
     assert(seconds>1 && starts==before+1);strcpy(door,started[before].name);
     assert(!strncmp(door,"doors/",6) && playing(1,door)==4);
     while(steps_of(1,before+1)==0){edicts[1].v.origin[0]+=SPEED/FPS;frame();}
     CHECK(playing(1,door)>=0,"the door's closing sound was cut by the player's step");}

    /* 5. a landing (aw_fall.c: the body channel, on the actor) keeps playing through the next step */
    {sfx_t *land=S_PrecacheSound("land/a0000000000000001.wav");
     before=starts;S_StartSound(1,4,land,edicts[1].v.origin,1,1);
     while(steps_of(1,before+1)==0){edicts[1].v.origin[1]+=SPEED/FPS;frame();}
     CHECK(playing(1,"land/a0000000000000001.wav")>=0,"the player's landing was cut by his step");}

    /* 6. in the water: wading plays the water steps, swimming the swim strokes (by distance swum, in the air too) */
    water_z=edicts[1].v.origin[2]+4;before=starts;               /* the feet in the water, the chest above it */
    for(i=0;i<FPS*3;i++){edicts[1].v.origin[0]+=SPEED/FPS;frame();}
    CHECK(steps_of(1,before)>0,"no step wading");
    for(i=before;i<starts;i++)CHECK(!strcmp(started[i].name,wade_left) || !strcmp(started[i].name,wade_right),
                                    "wading plays %s, not a water step",started[i].name);
    water_z=edicts[1].v.origin[2]+100;edicts[1].v.flags=0;before=starts;    /* swimming: off the ground */
    for(i=0;i<FPS*3;i++){edicts[1].v.origin[0]+=SPEED/FPS;frame();}
    {int seen=0;for(i=before;i<starts;i++)seen|=!strcmp(started[i].name,swim_right);CHECK(seen,"no swim stroke swimming");}
    water_z=-1e9f;before=starts;                                 /* in the air, out of the water: no step */
    for(i=0;i<FPS*3;i++){edicts[1].v.origin[0]+=SPEED/FPS;frame();}
    CHECK(steps_of(1,before)==0,"a step in the air");
    edicts[1].v.flags=FL_ONGROUND;steps_cvar->value=0;

    /* 7. the NPCs' steps: on by default (aw_npc_footsteps 1, saved), from the layout's files (the boots decided by the
          builder), through the server's sound message at aw_npc_footstep_volume (0.6) with attenuation 2, on the same
          channel as the player's steps: a landing on the NPC's body channel keeps playing */
    {aw_anim_t a;const aw_anim_t *ap=&a;
     assert(npc_steps_cvar->value==1 && npc_steps_cvar->archive);
     assert(AW_AnimParse(&a,"idle:0:8:0.3333 walk:8:8:0.1250:38.52 @walk:1:right @walk:5:left "
                            "~left:aw/fx/footbareleft.wav:aw/fx/footwaterleft.wav:aw/fx/swimleft.wav "
                            "~right:aw/fx/footbareright.wav:aw/fx/footwaterright.wav:aw/fx/swimright.wav\n",16));
     memset(&edicts[3],0,sizeof(edicts[3]));edicts[3].v.health=100;
     edicts[3].v.origin[0]=40;edicts[3].v.origin[1]=0;edicts[3].v.origin[2]=0;
     S_StartSound(3,4,S_PrecacheSound("land/a0000000000000002.wav"),edicts[3].v.origin,1,1);
     before=starts;AW_AnimSounds(&edicts[3],ap,AW_ANIM_WALK,1ul<<1,AW_ANIM_DRY);
     assert(starts==before+1 && !strcmp(started[before].name,"aw/fx/footbareright.wav"));
     assert(server_volume==(int)(0.6f*255) && server_attenuation==2 && server_channel==started[before].channel);
     CHECK(server_channel!=4,"the NPC's step is on the body channel 4");
     CHECK(playing(3,"land/a0000000000000002.wav")>=0,"the NPC's landing was cut by its step");
     CHECK(server_channel==player_channel,"the NPC's step channel %d is not the player's %d",server_channel,player_channel);
     /* aw_npc_footsteps 0 silences the steps only */
     npc_steps_cvar->value=0;before=starts;AW_AnimSounds(&edicts[3],ap,AW_ANIM_WALK,1ul<<5,AW_ANIM_DRY);
     CHECK(starts==before,"aw_npc_footsteps 0 still plays a step");npc_steps_cvar->value=1;}

    /* 8. a creature's steps: its row of the voice table (the sound generator's left and right foot), the same channel */
    {aw_anim_t a;char gen[40];
     memset(&edicts[4],0,sizeof(edicts[4]));edicts[4].v.health=100;edicts[4].v.origin[0]=-40;
     source_field[4].string=add_string(argv[4]);
     assert(aw_creature_sound && aw_creature_sound(&edicts[4],AW_SNDG_RIGHT_FOOT,gen,sizeof(gen)));
     strcpy(creature_step,gen);
     assert(AW_AnimParse(&a,"idle:0:8:0.3333 walk:8:8:0.1250:38.52 @walk:1:right @walk:5:left\n",16));
     S_StartSound(4,4,S_PrecacheSound("land/a0000000000000003.wav"),edicts[4].v.origin,1,1);
     before=starts;AW_AnimSounds(&edicts[4],&a,AW_ANIM_WALK,1ul<<1,AW_ANIM_DRY);
     assert(starts==before+1 && !strcmp(started[before].name,creature_step) && started[before].entity==4);
     CHECK(started[before].channel!=4,"the creature's step is on the body channel 4");
     CHECK(playing(4,"land/a0000000000000003.wav")>=0,"the creature's landing was cut by its step");
     CHECK(started[before].channel==server_channel,"the creature's step channel %d is not the NPCs' %d",
           started[before].channel,server_channel);}   /* every actor's steps: one channel */
    free(data);
    if(failures){fprintf(stderr,"%d footstep rules broken\n",failures);return 1;}
    printf("footsteps ok\n");
    return 0;
}
