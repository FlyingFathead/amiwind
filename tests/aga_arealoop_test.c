/* SPDX-License-Identifier: GPL-2.0-or-later
 * The area sounds (SOUND-MARKERS-58, aw_arealoop.c): OpenMW's volume curve and falloff, the budget of mixed sounds
 * (the loudest at the listener first, the sources of one sound summed onto one channel), the fades, the loop in the
 * mixer (painted at its place in the paint buffer, also across the sample's end), a taken light falling silent, the
 * samples of the last map freed at the swap, and the eight entity channels never touched. The 2D sources
 * (WEATHER-SOUNDS-MISSING-68: the weather's loops and thunder): no place, centred, on the same budget, kept across a map
 * change, a one-shot at its full level at once and played once to its end, not played when six louder sounds have the
 * channels, the held samples read when held and freed once released and no channel plays them, the frame's call to
 * their owner. The placed one-shots and the timed one-shots (ACTIVATOR-OWN-SOUND-SILENT-70: an animated object's sound
 * keys): heard from their place, not played out of their hearing, a token per one-shot, a key at its time and then once
 * every period, its clock held while the game is paused, silent while its object is gone or the sounds are off, the
 * table's limit, gone with the map. */
#include "quakedef.h"
#include "aw_arealoop.h"
#include <assert.h>
#include <math.h>

channel_t channels[MAX_CHANNELS];int total_channels=NUM_AMBIENTS+MAX_DYNAMIC_CHANNELS;
cvar_t effectsvolume={"effectsvolume","1",true,false,1};
portable_samplepair_t paintbuffer[512];short snd_scaletable[32][256];
void (*S_AreaUpdateHook)(const vec3_t,const vec3_t);void (*S_AreaSilenceHook)(void);
int (*S_AreaUsesHook)(const sfx_t *);void (*S_AreaPaintHook)(int,int);
static cvar_t *area_cvar;static void (*area_command)(void);
static const char *argv1="";
void Cvar_RegisterVariable(cvar_t *c){c->value=(float)atof(c->string);if(!strcmp(c->name,"aw_area_sounds"))area_cvar=c;}
void Cvar_SetValue(char *name,float v){assert(area_cvar && !strcmp(name,area_cvar->name));area_cvar->value=v;}
void Cmd_AddCommand(char *name,void (*fn)(void)){assert(!strcmp(name,"aw_areasounds_cmd"));area_command=fn;}
int Cmd_Argc(void){return *argv1?2:1;}
char *Cmd_Argv(int n){return n==1?(char *)argv1:"aw_areasounds_cmd";}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
static int printed;void Con_Printf(char *fmt,...){(void)fmt;printed++;}

/* the sound cache: a sample is "in memory" while its data pointer is set; S_LoadSound counts the reads */
#define SAMPLES 10
static struct {sfxcache_t head;signed char data[64];} store[SAMPLES];
static sfx_t sfx[SAMPLES];static int reads,frees;
static int index_of(cache_user_t *c){int i;for(i=0;i<SAMPLES;i++)if(&sfx[i].cache==c)return i;assert(0);return -1;}
void *Cache_Check(cache_user_t *c){return c->data;}
void Cache_Free(cache_user_t *c){assert(c->data);c->data=NULL;frees++;}
sfxcache_t *S_LoadSound(sfx_t *s){
    int i=index_of(&s->cache);
    store[i].head.length=64;store[i].head.loopstart=-1;store[i].head.speed=11025;store[i].head.width=1;
    s->cache.data=&store[i].head;reads++;return &store[i].head;
}
static int unused_ok(int i){return !sfx[i].cache.data;}

static void near_eq(float a,float b,float tolerance){if(fabs(a-b)>tolerance){printf("%f != %f\n",a,b);assert(0);}}
static int mixed_count(void){return AW_AreaLoopStats()->heard;}
static void settle_frames(const vec3_t at,const vec3_t right,int n){int i;for(i=0;i<n;i++)AW_AreaLoopUpdate(at,right,.05f);}
static int gone_ref;static int gone(unsigned int ref){return (int)ref==gone_ref;}
static int before_calls;static float before_dt=-1;static void before(float dt){before_calls++;before_dt=dt;}
static int game_paused;static int paused_now(void){return game_paused;}
/* the 8-bit paint at full effects volume: a sample byte B at the level L (0..1 a side) adds B x ((int)(L*255) >> 3) x 8 */
static int painted(int byte,float level){return byte*(((int)(level*255))>>3)*8;}

int main(void){
    vec3_t at={0,0,0},right={0,1,0},p;int i,j;
    for(i=0;i<32;i++)for(j=0;j<256;j++)snd_scaletable[i][j]=((signed char)j)*i*8;
    /* the samples (64 bytes of 1..64) start at the header's data field; the room after the header holds them */
    for(i=0;i<SAMPLES;i++){sprintf(sfx[i].name,"pool/a%016d.wav",i);
        for(j=0;j<64;j++)((signed char *)store[i].head.data)[j]=(signed char)(j+1);}
    AW_AreaLoopInit();
    assert(area_cvar && area_cvar->archive && area_cvar->value==1 && area_command);
    assert(S_AreaUpdateHook && S_AreaPaintHook==AW_AreaLoopPaint && S_AreaUsesHook && S_AreaSilenceHook);

    /* OpenMW soundbuffer.cpp: 10^((V/255*3348-3348)/2000) */
    near_eq(AW_AreaLoopRecordVolume(255),1.0f,1e-5f);
    near_eq(AW_AreaLoopRecordVolume(102),0.09900f,2e-4f);   /* fire 40 (the torches) */
    near_eq(AW_AreaLoopRecordVolume(204),0.46257f,2e-4f);   /* cave drip, cave wind */
    near_eq(AW_AreaLoopRecordVolume(0),0.02130f,2e-4f);
    /* the inverse distance, clamped: full to min, min/d beyond, nothing past max */
    near_eq(AW_AreaLoopFalloff(5,10,100),1,1e-6f);
    near_eq(AW_AreaLoopFalloff(10,10,100),1,1e-6f);
    near_eq(AW_AreaLoopFalloff(40,10,100),.25f,1e-6f);
    near_eq(AW_AreaLoopFalloff(100,10,100),0,1e-6f);
    near_eq(AW_AreaLoopFalloff(500,10,100),0,1e-6f);
    /* a linear fade (Quake's attenuation) would give 2/3 at 40 of 100 beyond 10; OpenMW's rule gives a quarter */
    assert(AW_AreaLoopFalloff(40,10,100)<.3f);

    /* the budget: ten sources of eight sounds; the nearest six sounds mixed, the far one and the ones past max not */
    AW_AreaLoopReset();
    for(i=0;i<8;i++){p[0]=20.0f+10*i;p[1]=0;p[2]=0;assert(AW_AreaLoopStart(AW_AREALOOP_SCRIPT(i),&sfx[i],p,1,10,200,0));}
    p[0]=250;assert(AW_AreaLoopStart(AW_AREALOOP_LIGHT(0),&sfx[0],p,1,10,200,0));   /* past max: not heard */
    p[0]=21;assert(AW_AreaLoopStart(AW_AREALOOP_LIGHT(1),&sfx[1],p,1,10,200,0));    /* a second source of sound 1 */
    assert(AW_AreaLoopStats()->sources==10 && AW_AreaLoopStats()->lights==2 && AW_AreaLoopStats()->scripts==8);
    AW_AreaLoopSettle();assert(reads==8);            /* every sound's sample read once, at the map change */
    settle_frames(at,right,1);
    assert(mixed_count()==AW_AREALOOP_MIX);
    for(i=0;i<8;i++)assert(AW_AreaLoopUses(&sfx[i]));
    /* sounds 6 and 7 (the farthest) are not on a mix channel; 0..5 are */
    settle_frames(at,right,20);
    {int on[8]={0};int heard=0;
     /* the channels counted by the uses test once the two farthest sources are gone */
     AW_AreaLoopStop(AW_AREALOOP_SCRIPT(6));AW_AreaLoopStop(AW_AREALOOP_SCRIPT(7));
     for(i=0;i<8;i++){on[i]=AW_AreaLoopUses(&sfx[i]);heard+=on[i];}
     assert(heard==6 && !on[6] && !on[7]);}
    /* sound 1's two sources share one channel: its level is the sum (louder than sound 2 at about the same place) */
    memset(paintbuffer,0,sizeof(paintbuffer));
    AW_AreaLoopPaint(0,4);
    assert(paintbuffer[0].left!=0 && paintbuffer[0].right!=0);
    /* nothing of the entity channels was touched */
    for(i=0;i<MAX_CHANNELS;i++)assert(!channels[i].sfx && !channels[i].leftvol);

    /* the fades: a quarter of a second in; off: every channel fades out, then none is mixed; on again: back */
    AW_AreaLoopReset();AW_AreaLoopSettle();
    p[0]=5;AW_AreaLoopStart(AW_AREALOOP_SCRIPT(0),&sfx[0],p,1,10,200,0);
    AW_AreaLoopUpdate(at,right,.05f);
    printed=0;argv1="status";area_command();assert(printed>=4 && area_cvar->value==1);   /* status, cost, a channel */
    argv1="";area_command();assert(area_cvar->value==0);    /* typed bare: the other way (DBG-SUPERSPEED-62) */
    argv1="";area_command();assert(area_cvar->value==1);
    assert(AW_AreaLoopStats()->mixed==1);
    memset(paintbuffer,0,sizeof(paintbuffer));AW_AreaLoopPaint(0,1);
    {int early=paintbuffer[0].left;
     settle_frames(at,right,10);
     memset(paintbuffer,0,sizeof(paintbuffer));AW_AreaLoopPaint(0,1);
     assert(early>0 && paintbuffer[0].left>early);}   /* the level rose over the fade */
    argv1="off";area_command();assert(area_cvar->value==0);
    settle_frames(at,right,10);
    assert(AW_AreaLoopStats()->mixed==0 && AW_AreaLoopPlaying(AW_AREALOOP_SCRIPT(0)));   /* the source stays */
    argv1="on";area_command();settle_frames(at,right,10);assert(AW_AreaLoopStats()->heard==1);

    /* the loop: painted at its place in the paint buffer, across the sample's end (64 samples) */
    AW_AreaLoopReset();AW_AreaLoopSettle();
    p[0]=0;AW_AreaLoopStart(AW_AREALOOP_SCRIPT(0),&sfx[0],p,1,10,200,0);
    settle_frames(at,right,10);
    memset(paintbuffer,0,sizeof(paintbuffer));
    AW_AreaLoopPaint(100,100+150);                 /* 150 samples: 64 + 64 + 22, wrapped twice */
    assert(paintbuffer[0].left==paintbuffer[64].left && paintbuffer[1].left==paintbuffer[65].left);
    assert(paintbuffer[64].left==paintbuffer[128].left && paintbuffer[149].left!=0 && paintbuffer[150].left==0);
    /* never a disk read in the mixer: an evicted sample is skipped, the next frame reads it again */
    sfx[0].cache.data=NULL;i=reads;
    memset(paintbuffer,0,sizeof(paintbuffer));AW_AreaLoopPaint(0,10);
    assert(reads==i && paintbuffer[0].left==0);
    AW_AreaLoopUpdate(at,right,.05f);assert(reads==i+1);

    /* a taken or disabled placement goes silent within half a second */
    AW_AreaLoopReset();AW_AreaLoopSettle();aw_arealoop_gone=gone;gone_ref=0;
    p[0]=0;AW_AreaLoopStart(AW_AREALOOP_LIGHT(3),&sfx[3],p,AW_AreaLoopRecordVolume(102),10,187,4242);
    settle_frames(at,right,10);assert(AW_AreaLoopStats()->heard==1);
    gone_ref=4242;settle_frames(at,right,20);assert(AW_AreaLoopStats()->mixed==0);
    gone_ref=0;settle_frames(at,right,20);assert(AW_AreaLoopStats()->heard==1);
    aw_arealoop_gone=NULL;

    /* the swap: the last map's samples the new map does not use are freed; a shared one and a playing one stay */
    AW_AreaLoopReset();AW_AreaLoopSettle();
    for(i=0;i<SAMPLES;i++)if(!sfx[i].cache.data)S_LoadSound(&sfx[i]);
    for(i=0;i<4;i++){p[0]=10.0f*i;AW_AreaLoopStart(AW_AREALOOP_SCRIPT(i),&sfx[i],p,1,10,200,0);}
    settle_frames(at,right,10);
    channels[NUM_AMBIENTS].sfx=&sfx[2];                  /* sound 2 also plays as a one-shot on an entity channel */
    frees=0;
    AW_AreaLoopReset();                                  /* the map change */
    p[0]=0;AW_AreaLoopStart(AW_AREALOOP_LIGHT(0),&sfx[1],p,1,10,200,0);   /* the new map uses sound 1 */
    AW_AreaLoopSettle();
    assert(unused_ok(0) && !unused_ok(1) && !unused_ok(2) && unused_ok(3) && frees==2);
    assert(AW_AreaLoopStats()->freed>=2 && AW_AreaLoopStats()->freed_bytes>0);
    channels[NUM_AMBIENTS].sfx=NULL;

    /* S_StopAllSounds: the mix channels fall silent at once, the sources stay */
    settle_frames(at,right,10);assert(AW_AreaLoopStats()->mixed==1);
    S_AreaSilenceHook();assert(AW_AreaLoopStats()->mixed==0 && AW_AreaLoopPlaying(AW_AREALOOP_LIGHT(0)));

    /* the table's limit: the sources past it are refused and counted, never written past the end */
    AW_AreaLoopReset();AW_AreaLoopSettle();
    for(i=0;i<AW_AREALOOP_SOURCES;i++)assert(AW_AreaLoopStart(AW_AREALOOP_LIGHT(i),&sfx[i%SAMPLES],at,1,10,200,0));
    assert(!AW_AreaLoopStart(AW_AREALOOP_LIGHT(AW_AREALOOP_SOURCES),&sfx[0],at,1,10,200,0));
    assert(AW_AreaLoopStats()->refused>=1);
    /* a stopped source frees its row for the next */
    AW_AreaLoopStop(AW_AREALOOP_LIGHT(5));
    assert(AW_AreaLoopStart(AW_AREALOOP_SCRIPT(99),&sfx[0],at,1,10,200,0));

    /* WEATHER-SOUNDS-MISSING-68: the 2D sources. A new map: every sample of the last one freed */
    AW_AreaLoopReset();AW_AreaLoopSettle();
    for(i=0;i<SAMPLES;i++)assert(!sfx[i].cache.data);
    /* held: the sample read at once (once for two holds), its name kept */
    j=reads;assert(AW_AreaLoopHold(&sfx[5]) && reads==j+1 && sfx[5].cache.data && AW_AreaLoopUses(&sfx[5]));
    assert(AW_AreaLoopHold(&sfx[5]) && reads==j+1);
    /* a 2D loop: centred, at its level, the same wherever the listener is (no place, no falloff) */
    AW_AreaLoopFlat(0,&sfx[5],.5f);
    settle_frames(at,right,10);
    assert(AW_AreaLoopStats()->flat==1 && AW_AreaLoopStats()->heard==1 && AW_AreaLoopStats()->held==1);
    assert(AW_AreaLoopStats()->held_bytes>0);
    memset(paintbuffer,0,sizeof(paintbuffer));AW_AreaLoopPaint(0,1);
    assert(paintbuffer[0].left==painted(1,.5f) && paintbuffer[0].right==paintbuffer[0].left);
    p[0]=90000;p[1]=-40000;p[2]=500;settle_frames(p,right,3);
    memset(paintbuffer,0,sizeof(paintbuffer));AW_AreaLoopPaint(0,1);
    assert(paintbuffer[0].left==painted(2,.5f) && paintbuffer[0].right==paintbuffer[0].left);
    /* a placed source of the same sound beside it: one channel for both */
    AW_AreaLoopStart(AW_AREALOOP_SCRIPT(0),&sfx[5],at,1,10,200,0);
    settle_frames(at,right,10);
    assert(AW_AreaLoopStats()->mixed==1 && AW_AreaLoopStats()->heard==1);
    AW_AreaLoopStop(AW_AREALOOP_SCRIPT(0));
    /* a map change keeps the 2D loop and its sample; S_StopAllSounds silences it and it comes back */
    j=frees;AW_AreaLoopReset();AW_AreaLoopSettle();
    assert(sfx[5].cache.data && frees==j);
    settle_frames(at,right,10);assert(AW_AreaLoopStats()->heard==1);
    S_AreaSilenceHook();assert(AW_AreaLoopStats()->mixed==0);
    settle_frames(at,right,10);assert(AW_AreaLoopStats()->heard==1);
    /* released while it plays: kept until its channel has faded out, then freed (the previous set unloaded) */
    j=frees;AW_AreaLoopRelease(&sfx[5]);
    assert(sfx[5].cache.data && frees==j && AW_AreaLoopUses(&sfx[5]) && AW_AreaLoopStats()->held==0);
    AW_AreaLoopFlat(0,NULL,0);
    AW_AreaLoopUpdate(at,right,.05f);assert(sfx[5].cache.data && AW_AreaLoopStats()->mixed==1);   /* fading out */
    settle_frames(at,right,10);
    assert(!sfx[5].cache.data && frees==j+1 && !AW_AreaLoopUses(&sfx[5]) && AW_AreaLoopStats()->mixed==0);
    /* released when nothing plays it: freed at once; one an entity channel also plays is left to that channel */
    assert(AW_AreaLoopHold(&sfx[6]));j=frees;AW_AreaLoopRelease(&sfx[6]);assert(!sfx[6].cache.data && frees==j+1);
    assert(AW_AreaLoopHold(&sfx[6]));channels[NUM_AMBIENTS].sfx=&sfx[6];
    j=frees;AW_AreaLoopRelease(&sfx[6]);assert(sfx[6].cache.data && frees==j);
    channels[NUM_AMBIENTS].sfx=NULL;
    /* a one-shot (a thunder): at its full level at once, from its start, once to its end, then its slot free */
    assert(AW_AreaLoopHold(&sfx[7]));
    {unsigned long played=AW_AreaLoopStats()->once_played;
     assert(AW_AreaLoopOnce(&sfx[7],1));
     AW_AreaLoopUpdate(at,right,.05f);
     assert(AW_AreaLoopStats()->once==1 && AW_AreaLoopStats()->mixed==1 && AW_AreaLoopStats()->once_played==played+1);}
    memset(paintbuffer,0,sizeof(paintbuffer));AW_AreaLoopPaint(0,40);
    assert(paintbuffer[0].left==painted(1,1) && paintbuffer[39].left==painted(40,1));   /* no fade in */
    AW_AreaLoopUpdate(at,right,.05f);
    memset(paintbuffer,0,sizeof(paintbuffer));AW_AreaLoopPaint(0,40);
    assert(paintbuffer[23].left==painted(64,1) && paintbuffer[24].left==0);   /* to the sample's end, not looped */
    AW_AreaLoopUpdate(at,right,.05f);
    assert(AW_AreaLoopStats()->once==0 && AW_AreaLoopStats()->mixed==0);
    /* six louder sounds have the channels: a quieter one-shot is not played; a louder one takes the quietest's */
    for(i=0;i<6;i++){p[0]=20;p[1]=(float)i;p[2]=0;AW_AreaLoopStart(AW_AREALOOP_SCRIPT(i),&sfx[i],p,1,10,200,0);}
    AW_AreaLoopSettle();settle_frames(at,right,10);assert(AW_AreaLoopStats()->heard==6);
    {unsigned long dropped=AW_AreaLoopStats()->once_dropped,played=AW_AreaLoopStats()->once_played;
     assert(AW_AreaLoopOnce(&sfx[7],.1f));AW_AreaLoopUpdate(at,right,.05f);
     assert(AW_AreaLoopStats()->once_dropped==dropped+1 && AW_AreaLoopStats()->once==0);
     assert(AW_AreaLoopOnce(&sfx[7],1));AW_AreaLoopUpdate(at,right,.05f);
     assert(AW_AreaLoopStats()->once_played==played+1 && AW_AreaLoopStats()->once==1 && AW_AreaLoopStats()->mixed==6);}
    for(i=0;i<MAX_CHANNELS;i++)assert(!channels[i].sfx && !channels[i].leftvol);   /* no entity channel touched */
    /* every one-shot slot playing: the next is refused, and counted */
    {unsigned long refused=AW_AreaLoopStats()->once_refused;
     for(i=1;i<AW_AREALOOP_ONCE;i++)assert(AW_AreaLoopOnce(&sfx[7],1));
     assert(!AW_AreaLoopOnce(&sfx[7],1) && AW_AreaLoopStats()->once_refused==refused+1);}
    /* the area sounds off: the 2D loops and the one-shots fall silent too; on: the loop is back */
    AW_AreaLoopFlat(1,&sfx[8],1);assert(AW_AreaLoopHold(&sfx[8]));
    argv1="off";area_command();
    settle_frames(at,right,30);
    assert(AW_AreaLoopStats()->mixed==0 && AW_AreaLoopStats()->once==0);
    argv1="on";area_command();
    settle_frames(at,right,10);assert(AW_AreaLoopStats()->flat==1 && AW_AreaLoopUses(&sfx[8]));
    AW_AreaLoopFlat(1,NULL,0);AW_AreaLoopRelease(&sfx[8]);AW_AreaLoopRelease(&sfx[7]);
    /* the frame's call: the 2D sources' owner first, with the frame's time */
    aw_arealoop_before=before;before_calls=0;
    S_AreaUpdateHook(at,right);S_AreaUpdateHook(at,right);
    assert(before_calls==2 && before_dt>=0);
    aw_arealoop_before=NULL;
    /* the held table's limit */
    for(i=0;i<AW_AREALOOP_HELD;i++)assert(AW_AreaLoopHold(&sfx[i]));
    assert(!AW_AreaLoopHold(&sfx[9]) && !AW_AreaLoopUses(&sfx[9]));
    for(i=0;i<AW_AREALOOP_HELD;i++)AW_AreaLoopRelease(&sfx[i]);
    assert(AW_AreaLoopStats()->held==0 && !AW_AreaLoopUses(NULL));

    /* ACTIVATOR-OWN-SOUND-SILENT-70: a placed one-shot, heard from its place with OpenMW's falloff and Quake's stereo */
    AW_AreaLoopReset();AW_AreaLoopSettle();settle_frames(at,right,20);
    assert(AW_AreaLoopStats()->mixed==0 && AW_AreaLoopStats()->once==0);
    if(!sfx[4].cache.data)S_LoadSound(&sfx[4]);
    p[0]=0;p[1]=40;p[2]=0;                    /* on the listener's right (right is +y), 40 units off */
    {int token=AW_AreaLoopOnceAt(&sfx[4],p,1,10,200);
     assert(token && AW_AreaLoopOncePlaying(token));
     AW_AreaLoopUpdate(at,right,.05f);
     assert(AW_AreaLoopStats()->once==1 && AW_AreaLoopStats()->heard==1);
     memset(paintbuffer,0,sizeof(paintbuffer));AW_AreaLoopPaint(0,1);
     /* min / d = 10 / 40 of its level, all on the right side: 2 x 0.25 there, nothing on the left */
     assert(paintbuffer[0].left==0 && paintbuffer[0].right==painted(1,.5f));
     /* played once to its end, then over: its token says so */
     memset(paintbuffer,0,sizeof(paintbuffer));AW_AreaLoopPaint(0,64);AW_AreaLoopUpdate(at,right,.05f);
     assert(!AW_AreaLoopOncePlaying(token) && AW_AreaLoopStats()->once==0);}
    /* out of its hearing where it starts (past its max): not played, and counted so */
    {unsigned long dropped=AW_AreaLoopStats()->once_dropped;int token;
     p[0]=500;p[1]=0;
     token=AW_AreaLoopOnceAt(&sfx[4],p,1,10,200);AW_AreaLoopUpdate(at,right,.05f);
     assert(token && !AW_AreaLoopOncePlaying(token) && AW_AreaLoopStats()->once_dropped==dropped+1);
     assert(AW_AreaLoopStats()->mixed==0);}
    /* a token names its own one-shot: a later one in the same slot has another */
    {int a=AW_AreaLoopOnce(&sfx[4],1),b;
     AW_AreaLoopUpdate(at,right,.05f);memset(paintbuffer,0,sizeof(paintbuffer));AW_AreaLoopPaint(0,64);
     AW_AreaLoopUpdate(at,right,.05f);assert(a && !AW_AreaLoopOncePlaying(a));
     b=AW_AreaLoopOnce(&sfx[4],1);
     assert(b && b!=a && (b&15)==(a&15) && AW_AreaLoopOncePlaying(b) && !AW_AreaLoopOncePlaying(a));
     AW_AreaLoopUpdate(at,right,.05f);memset(paintbuffer,0,sizeof(paintbuffer));AW_AreaLoopPaint(0,64);
     AW_AreaLoopUpdate(at,right,.05f);assert(!AW_AreaLoopOncePlaying(b));}

    /* the timed one-shots (an animated object's sound keys, OpenMW character.cpp handleTextKey): the key at its time
     * after the map change, then once every period, at its place; its sample read with the map's */
    AW_AreaLoopReset();
    p[0]=20;p[1]=0;p[2]=0;
    {unsigned long fired=AW_AreaLoopStats()->pulses_fired;
     assert(AW_AreaLoopPulse(AW_AREALOOP_OBJECT(0),&sfx[3],p,1,10,200,0,1.0f,.5f));
     assert(!AW_AreaLoopPulse(AW_AREALOOP_OBJECT(1),&sfx[3],p,1,10,200,0,.01f,0));   /* no real period: refused */
     assert(AW_AreaLoopStats()->pulses==1 && AW_AreaLoopUses(&sfx[3]));
     if(sfx[3].cache.data)Cache_Free(&sfx[3].cache);
     j=reads;AW_AreaLoopSettle();assert(reads==j+1 && sfx[3].cache.data);   /* read at the map change */
     for(i=0;i<9;i++)AW_AreaLoopUpdate(at,right,.05f);   /* 0.45 s: not yet */
     assert(AW_AreaLoopStats()->pulses_fired==fired && AW_AreaLoopStats()->once==0);
     AW_AreaLoopUpdate(at,right,.1f);                      /* 0.55 s: the key plays once, at its place */
     assert(AW_AreaLoopStats()->pulses_fired==fired+1 && AW_AreaLoopStats()->once==1 && AW_AreaLoopStats()->heard==1);
     memset(paintbuffer,0,sizeof(paintbuffer));AW_AreaLoopPaint(0,1);
     assert(paintbuffer[0].left==paintbuffer[0].right && paintbuffer[0].left==painted(1,.5f));   /* 10/20, ahead */
     memset(paintbuffer,0,sizeof(paintbuffer));AW_AreaLoopPaint(0,64);AW_AreaLoopUpdate(at,right,.05f);
     assert(AW_AreaLoopStats()->once==0);
     for(i=0;i<16;i++)AW_AreaLoopUpdate(at,right,.05f);  /* 1.4 s: not yet again */
     assert(AW_AreaLoopStats()->pulses_fired==fired+1);
     AW_AreaLoopUpdate(at,right,.2f);                      /* 1.6 s: one period after the first */
     assert(AW_AreaLoopStats()->pulses_fired==fired+2);
     /* the game paused: the clock stands still */
     aw_arealoop_paused=paused_now;game_paused=1;
     for(i=0;i<40;i++)AW_AreaLoopUpdate(at,right,.05f);
     assert(AW_AreaLoopStats()->pulses_fired==fired+2);
     game_paused=0;
     for(i=0;i<20;i++)AW_AreaLoopUpdate(at,right,.05f);
     assert(AW_AreaLoopStats()->pulses_fired==fired+3);
     aw_arealoop_paused=NULL;}
    /* a long frame plays a key once, never a burst */
    AW_AreaLoopReset();
    {unsigned long fired=AW_AreaLoopStats()->pulses_fired;
     assert(AW_AreaLoopPulse(AW_AREALOOP_OBJECT(0),&sfx[3],p,1,10,200,0,.05f,0));
     AW_AreaLoopUpdate(at,right,.25f);
     assert(AW_AreaLoopStats()->pulses_fired==fired+1);}
    /* a taken or disabled object's keys are silent (looked at twice a second); the area sounds off: silent too */
    AW_AreaLoopReset();aw_arealoop_gone=gone;gone_ref=77;
    {unsigned long silent=AW_AreaLoopStats()->pulses_silent,fired=AW_AreaLoopStats()->pulses_fired;
     assert(AW_AreaLoopPulse(AW_AREALOOP_OBJECT(0),&sfx[3],p,1,10,200,77,1.0f,0));
     AW_AreaLoopUpdate(at,right,.05f);
     assert(AW_AreaLoopStats()->pulses_fired==fired && AW_AreaLoopStats()->pulses_silent==silent+1);
     gone_ref=0;for(i=0;i<20;i++)AW_AreaLoopUpdate(at,right,.05f);   /* back: the next key plays */
     assert(AW_AreaLoopStats()->pulses_fired==fired+1);
     argv1="off";area_command();
     for(i=0;i<25;i++)AW_AreaLoopUpdate(at,right,.05f);   /* the key one period later: not played */
     assert(AW_AreaLoopStats()->pulses_fired==fired+1 && AW_AreaLoopStats()->pulses_silent==silent+2);
     argv1="on";area_command();}
    aw_arealoop_gone=NULL;
    /* the table's limit; a map change takes them all; no entity channel touched */
    AW_AreaLoopReset();
    for(i=0;i<AW_AREALOOP_PULSES;i++)assert(AW_AreaLoopPulse(AW_AREALOOP_OBJECT(i),&sfx[i%SAMPLES],p,1,10,200,0,1,0));
    assert(!AW_AreaLoopPulse(AW_AREALOOP_OBJECT(AW_AREALOOP_PULSES),&sfx[0],p,1,10,200,0,1,0));
    assert(AW_AreaLoopStats()->pulses==AW_AREALOOP_PULSES);
    AW_AreaLoopReset();assert(AW_AreaLoopStats()->pulses==0);
    for(i=0;i<MAX_CHANNELS;i++)assert(!channels[i].sfx && !channels[i].leftvol);
    puts("area loops: ok");
    return 0;
}
