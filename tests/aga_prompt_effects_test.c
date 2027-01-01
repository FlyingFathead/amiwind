/* SPDX-License-Identifier: GPL-2.0-or-later
 * SOUND-PROMPT-EFFECTS-LONG-LEAD-79: a short sound is heard a tenth of a second after it starts, however far ahead the
 * sound is prepared, and is gone as soon when it is stopped (snd_prompt.h). The real mixer (snd_dma.c, snd_mix.c) and
 * the real speech tracks (aw_speech.c), built for the 8-bit ring of Paula; tests/test_prompt_effects.py builds it and
 * lets it store longwords in the target's byte order.
 *
 * The device here plays the ring and keeps what it read. Every check holds that against what one full 16-bit mix of the
 * music and of each sound, begun and ended where it should be, gives for the same moment: equal to the bit where no
 * effect lies, at most one 8-bit step beside it under an effect that lies over the prepared music. */
#include "quakedef.h"
#include <assert.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern int soundtime,paintedtime;
extern cvar_t _snd_mixahead;
void S_Update_(void);
void S_LoadingUpdate(void);
void S_SoundInfo_f(void);
void SND_InitScaletable(void);
int AW_SpeechTrack(int k,int *entity,int *channel,const char **sound,int *source,int *count,int *index,int *level);
/* not in a tree before this change: the cases then show what it gets wrong */
extern cvar_t aw_prompt_effects __attribute__((weak));
extern void S_PromptInit(void) __attribute__((weak));
/* counted by the build: samples of sounds mixed, sample pairs of music, of the full mix written out, of effects
 * written over the bed, of one 8-bit effect alone, of the bed copied, tables of a volume made */
long count_sound,count_pairs,count_out,count_over,count_one,count_copy,count_table;

#define RATE 11025
#define RING 16384
#define NEAR 1102                       /* a tenth of a second */
#define HEARD (RATE*120)
client_static_t cls;client_state_t cl;entity_t cl_entities[MAX_EDICTS];
int using_ahi;
static dma_t device;
static int words[RING*2/4];             /* the ring: the left half, then the right half */
static signed char heard[2][HEARD];static byte fresh[HEARD];
static int played,base,dry,movie,refuse,step_delay;
static double music_gain=1;
static char printed[4096];

static int hardware_frames;
int SNDDMA_GetSamples(void){return hardware_frames;}
int SNDDMA_GetDMAPos(void){return (hardware_frames*2)&32767;}
void SNDDMA_Submit(void){}
qboolean SNDDMA_Init(void){return true;}
void SNDDMA_Shutdown(void){}
double Sys_FloatTime(void){return 1+(double)hardware_frames/RATE;}
void CDAudio_Update(void){}
void SCR_LoadingUpdate(void){}
void AW_AudioLate(int n){dry+=n;}
void Q_memset(void *p,int value,int n){memset(p,value,n);}
int COM_FOpenFile(char *path,FILE **file){*file=NULL;return -1;}
int AW_MovieActive(void){return movie;}
int AW_MovieDebugActive(void){return 0;}
int AW_MovieDebugPending(void){return 0;}
unsigned long AW_MusicSilentSpans(void){return 0;}
void AW_MusicLoadPump(void){}
void Con_Printf(char *fmt,...)
{
    char line[512];va_list ap;
    va_start(ap,fmt);vsnprintf(line,sizeof line,fmt,ap);va_end(ap);
    if(strlen(printed)+strlen(line)<sizeof printed)strcat(printed,line);
}
void *__real_malloc(size_t n);
void *__wrap_malloc(size_t n){return refuse && n==RING*2?NULL:__real_malloc(n);}
void *AllocMem(unsigned long n,unsigned long flags){return __real_malloc(n);}
void FreeMem(void *p,unsigned long n){free(p);}

/* the music of sample T, noise over two slow waves: 16 bits, as the mixer adds it */
static int music(int t,int side)
{
    unsigned n=(unsigned)t*2654435761u+side*40503u;int a=t%441,b=(t+side*97)%1700;
    n^=n>>13;
    return (int)(music_gain*((a<220?a:441-a)*60-6600+(b<850?b:1700-b)*12-5100+(int)((n>>7)&4095)-2048));
}
static void paint_music(portable_samplepair_t *p,int n)
{
    int i;count_pairs+=n;
    for(i=0;i<n;i++){p[i].left+=music(paintedtime+i,0);p[i].right+=music(paintedtime+i,1);}
}
void AW_MusicPaint(portable_samplepair_t *p,int n){paint_music(p,n);}
void AW_MoviePaint(portable_samplepair_t *p,int n,int start){assert(movie);paint_music(p,n);}

/* the sounds: 8-bit as the game's are, or 16-bit; in memory until a case puts one out of it */
#define SOUNDS 24
static sfx_t sounds[SOUNDS];
static struct {sfxcache_t head;byte room[RATE*8];} store[SOUNDS];
static int loads;
sfxcache_t *S_LoadSound(sfx_t *s)
{
    assert(!aw_loading_music);          /* a load reads no sample: that would overwrite what it is loading */
    if(!s->cache.data){loads++;s->cache.data=&store[s-sounds].head;}
    return (sfxcache_t *)s->cache.data;
}
void *Cache_Check(cache_user_t *c){return c->data;}
static sfx_t *sound(int slot,const char *name,int length,int width)
{
    sfxcache_t *sc=&store[slot].head;int i;unsigned n=slot*7919+1;
    assert(length*width<RATE*8);
    memset(&sounds[slot],0,sizeof sounds[slot]);strcpy(sounds[slot].name,name);sounds[slot].cache.data=sc;
    sc->length=length;sc->loopstart=-1;sc->speed=RATE;sc->width=width;sc->stereo=0;
    for(i=0;i<length;i++){
        int v;n=n*1103515245u+12345u;v=(int)((n>>16)&255)-128;
        if(width==1)((signed char *)sc->data)[i]=v;else ((short *)sc->data)[i]=v*256+(int)((n>>8)&255);
    }
    return &sounds[slot];
}
static int sample(const sfx_t *s,int pos,int vol)
{
    const sfxcache_t *sc=&store[s-sounds].head;
    if(sc->width==1)return ((const signed char *)sc->data)[pos]*((vol>255?255:vol)>>3)*8;
    return (((const short *)sc->data)[pos]*vol)>>8;
}

static void hardware(int frames){hardware_frames=frames;}
static void begin(int at,double setting)
{
    memset(&device,0,sizeof device);device.channels=2;device.samplebits=8;device.samples=RING*2;device.speed=RATE;
    device.buffer=(byte *)words;shm=&device;sound_started=1;volume.value=.7;effectsvolume.value=.75;
    dialoguevolume.value=1;_snd_mixahead.value=setting;total_channels=NUM_AMBIENTS+MAX_DYNAMIC_CHANNELS;
    aw_loading_music=false;movie=0;dry=0;cl.viewentity=1;SND_InitScaletable();
    played=base=at;hardware(at);
    if(S_PromptInit)S_PromptInit();
}
static void play(int count)
{
    byte *ring=(byte *)words;
    for(;count>0;count--,played++){
        int k=played-base,at=played&(RING-1);
        assert(k<HEARD);
        heard[0][k]=ring[at];heard[1][k]=ring[at+RING];fresh[k]=played<paintedtime;
    }
    hardware(played);
}
static void mix(void){S_Update(vec3_origin,vec3_origin,vec3_origin,vec3_origin);}
static void frame(int ms){play(RATE*ms/1000);mix();}
static void settle(int frames,int ms){while(frames-->0)frame(ms);}
static long ms(long samples){return (samples*1000+RATE/2)/RATE;}
/* Play at FRAME_MS a picture for a while, slow play with two pictures of 2.5 times that in it: most of what they ask for
 * is still ready when the next short picture comes. Returns where the checks begin. */
static int ready(int frame_ms)
{
    begin(0,.3);settle(24,frame_ms);
    if(frame_ms>100){settle(2,frame_ms*5/2);settle(3,frame_ms);assert(paintedtime-soundtime>RATE*9/10);}
    dry=0;return played;
}

/* what should be heard: a sound from FIRST on, its samples from SKIP on, until END (or its own end) */
typedef struct {sfx_t *s;int first,end,vol,lies,skip;} part_t;
static part_t part[64];static int parts;
static part_t *expect(sfx_t *s,int first)
{
    part_t *p=&part[parts++];assert(parts<=64);
    p->s=s;p->first=first;p->end=first+store[s-sounds].head.length;p->vol=(int)(255*.75f);p->lies=1;p->skip=0;
    return p;
}
typedef struct {int checked,under,off,most,beside,softer,louder;} found_t;
/* every sample the device played from FROM to TO against the one full mix; those it played again are left out */
static found_t compare(int from,int to)
{
    found_t f;int t,side,k,snd_vol=(int)(volume.value*256);
    memset(&f,0,sizeof f);
    for(t=from;t<to;t++)for(side=0;side<2;side++){
        int v,d,any=0;
        if(!fresh[t-base])continue;
        v=music(t,side);
        for(k=0;k<parts;k++)if(t>=part[k].first && t<part[k].end){
            v+=sample(part[k].s,t-part[k].first+part[k].skip,part[k].vol);any|=part[k].lies;}
        v=(v*snd_vol)>>16;if(v>127)v=127;if(v<-128)v=-128;
        d=heard[side][t-base]-v;f.checked++;f.under+=any;
        if(d && !any){
            if(!f.beside)printf("sample %d side %d, no effect there: heard %d, should be %d\n",t,side,heard[side][t-base],v);
            f.beside++;
        }
        if(d<0?v>0:v<0)f.softer+=d!=0;else f.louder+=d!=0;
        d=abs(d);if(d>1)f.off++;if(d>f.most)f.most=d;
    }
    return f;
}
static void right(const char *what,int from)
{
    found_t f=compare(from,played);
    printf("%s: %d samples, %d under an effect; %d beside it where none lies, %d more than one step off, %d at the most\n",
        what,f.checked,f.under,f.beside,f.off,f.most);
    assert(!f.beside && !f.off && f.checked>RATE && f.under);
}
static int start(int entity,int channel,sfx_t *s){S_StartSound(entity,channel,s,vec3_origin,1,0);return 0;}
/* where a sound started just before the mix that has just run has to begin */
static int joins(void){return soundtime+NEAR;}

/* A sound started in a long lead: heard a tenth of a second after the next mix, whole, through the end of what was
 * prepared and on; the music under it is the full mix's, and untouched beside it. FRAME ms a picture. */
static void joined(int frame_ms,int length,int width)
{
    sfx_t *s=sound(0,"door.wav",length,width);int i,lead,from=ready(frame_ms),until;
    for(i=0;i<4;i++){
        play(RATE*frame_ms/1000);lead=paintedtime-played;start(1,4,s);mix();
        assert(lead>2*NEAR);expect(s,joins());
        until=played+length+RATE/2;while(played<until)frame(frame_ms);
    }
    printf("a sound of %ld ms with %ld ms ready: heard 100 ms after the mix\n",ms(length),ms(lead));
    right("four of them",from);
}
/* Stopped while most of what is heard of it is still to come: gone a tenth of a second later, and the music after that is
 * the one without it, sample by sample. */
static void stopped(void)
{
    sfx_t *s=sound(0,"door.wav",RATE,1),*other=sound(1,"step.wav",RATE/2,1);int from;
    from=ready(300);
    play(3307);start(7,4,s);start(8,4,other);mix();expect(s,joins());expect(other,joins());
    play(1500);S_StopSound(7,4);mix();part[0].end=joins();
    settle(10,300);
    right("a stopped sound beside one that goes on",from);
}
/* The same entity and channel again, as a menu's clicks and a second swing: the first ends where the second begins. */
static void replaced(void)
{
    sfx_t *a=sound(0,"click.wav",RATE/2,1),*b=sound(1,"click2.wav",RATE/3,1);int from;
    from=ready(300);
    play(3307);start(cl.viewentity,-1,a);mix();expect(a,joins());
    play(900);start(cl.viewentity,-1,b);mix();part[0].end=joins();expect(b,joins());
    play(900);start(cl.viewentity,-1,a);mix();part[1].end=joins();expect(a,joins());
    settle(8,300);
    right("three clicks one after the other",from);
}
/* A sound that is out of earshot for one mix and then goes on: what was prepared of it before is still heard when the next
 * sound has that stretch written again. */
static void out_of_earshot(void)
{
    sfx_t *a=sound(0,"door.wav",RATE*2,1),*b=sound(1,"click.wav",551,1);int from=ready(300),i,back;channel_t *ch=NULL;
    play(3307);start(7,4,a);mix();expect(a,joins());
    for(i=NUM_AMBIENTS;i<NUM_AMBIENTS+MAX_DYNAMIC_CHANNELS;i++)if(channels[i].sfx==a)ch=&channels[i];
    assert(ch);part[0].end=paintedtime;
    ch->dist_mult=100;ch->origin[0]=4000;play(900);mix();
    ch->dist_mult=0;VectorCopy(vec3_origin,ch->origin);back=paintedtime;play(900);mix();
    expect(a,back-(part[0].end-part[0].first));part[1].end=ch->end;
    play(200);start(1,0,b);mix();expect(b,joins());
    part[1].lies=1;part[1].first=back;part[1].skip=part[0].end-part[0].first;
    settle(8,300);
    right("a sound that was out of earshot for a moment",from);
}
/* More sounds than the eight channels, all of them wholly prepared: a channel that is free again and taken by another
 * sound does not take the first one's remainder with it, and each can still be stopped. */
static void crowd(void)
{
    sfx_t *s[16];int i,from;char name[16];
    for(i=0;i<16;i++){sprintf(name,"s%d.wav",i);s[i]=sound(i,name,2600+i*50,1);}
    from=ready(400);effectsvolume.value=.1f;
    play(4410);for(i=0;i<8;i++)start(20+i,3,s[i]);mix();for(i=0;i<8;i++)expect(s[i],joins())->vol=25;
    play(300);for(i=8;i<16;i++)start(20+i,3,s[i]);mix();for(i=8;i<16;i++)expect(s[i],joins())->vol=25;
    play(300);S_StopSound(22,3);S_StopSound(30,3);mix();part[2].end=part[10].end=joins();
    settle(8,300);
    right("sixteen sounds at once",from);
}
/* A map change: the world's sounds end a tenth of a second into the load, the music goes on without a break, and no
 * sample is read while it loads, not even when one sound alone is stopped and its stretch written again. Then the next
 * map's first sound is as prompt. */
static void map_change(void)
{
    sfx_t *s=sound(0,"shout.wav",RATE,1),*other=sound(1,"step.wav",RATE,1);int i,from;
    from=ready(300);
    play(3307);start(7,2,s);start(8,2,other);mix();expect(s,joins());expect(other,joins());
    play(700);aw_loading_music=true;S_StopSound(7,2);S_LoadingUpdate();part[0].end=part[1].end=joins();
    play(300);S_StopAllSounds(true);S_LoadingUpdate();
    for(i=0;i<12;i++){play(RATE/5);S_LoadingUpdate();}
    aw_loading_music=false;settle(3,300);
    play(3307);start(7,2,s);mix();expect(s,joins());settle(8,300);
    assert(!dry);right("a sound cut off by a load, and one after it",from);
}
/* A load that stands still for two seconds, longer than the ring, and a picture as long in play: what was prepared comes
 * round again, as ever, and after it the sound of that moment is whole. */
static void longer_than_ring(void)
{
    sfx_t *s=sound(0,"door.wav",RATE,1);int from;
    from=ready(300);
    play(700);start(7,2,s);mix();expect(s,joins());
    play(500);aw_loading_music=true;S_StopAllSounds(true);S_LoadingUpdate();part[0].end=joins();
    play(RATE*2);S_LoadingUpdate();play(RATE/5);S_LoadingUpdate();aw_loading_music=false;settle(3,300);
    play(RATE*2);start(7,2,s);mix();expect(s,soundtime);part[1].lies=1;
    settle(8,300);play(900);start(7,2,s);mix();expect(s,joins());settle(8,300);
    assert(dry>0);right("a load and a picture longer than the ring",from);
}
/* stopsound, a disconnect, a message box: the ring is silent at once, and the next sound lies over silence, not over the
 * music that was there. */
static void cleared(void)
{
    sfx_t *s=sound(0,"click.wav",551,1),*long_one=sound(1,"door.wav",RATE,1);int i,from,quiet,was;
    ready(300);
    play(3307);start(7,2,long_one);mix();play(700);S_StopAllSounds(true);from=played;quiet=paintedtime;
    start(1,0,s);mix();was=joins();assert(was+551<quiet);
    play(quiet-played);mix();
    for(i=from;i<quiet;i++){
        int want=i<was || i>=was+551?0:(sample(s,i-was,(int)(255*.75f))*(int)(.7f*256)+32768)>>16;
        assert(heard[0][i-base]==want && heard[1][i-base]==want);
    }
    settle(4,300);puts("after stopsound: silence, one click over it, no music of before");
    from=quiet;{found_t f=compare(from,played);assert(!f.beside && !f.most && f.checked>RATE);}
}
/* The setting's own 0.1 at 60, 30 and 15 pictures a second, with sounds, stops, a loop and a voice: every sample is the
 * one of the code before (the sum was taken from it with this fixture). OFF: 0.3 and slow pictures with the switch off,
 * or with no memory for the second copy: the same sum as the code before gives for it. */
static unsigned long sum_of(int from)
{
    unsigned long sum=2166136261UL;int i,side;
    for(i=from-base;i<played-base;i++)for(side=0;side<2;side++)
        sum=((sum^(unsigned char)heard[side][i])*16777619UL)&0xffffffffUL;
    return sum;
}
static unsigned long busy(const int *frames,int n,int each)
{
    sfx_t *step=sound(0,"step.wav",1500,1),*hit=sound(1,"hit.wav",700,2),*door=sound(2,"door.wav",9000,1),
          *bolt=sound(3,"bolt.wav",2000,1),*line=sound(4,"npc/line.wav",6000,1);
    int i,k;
    store[3].head.loopstart=0;
    for(k=0;k<n;k++)for(i=0;i<each;i++){
        play(RATE*frames[k]/1000);
        if(i%11==0)start(1,4,step);
        if(i%17==3)S_StartSound(3,1,hit,vec3_origin,.5f,1);
        if(i%23==5)start(5,3,door);
        if(i%23==9)S_StopSound(5,3);
        if(i%29==7)start(6,2,line);
        if(i%31==2)start(9,1,bolt);
        if(i%31==12)S_StopSound(9,1);
        mix();
    }
    return sum_of(base);
}
static void unchanged(unsigned long want)
{
    static const int frames[3]={16,33,66};unsigned long sum;
    begin(5,.1);mix();sum=busy(frames,3,90);
    printf("0.1 at 60, 30 and 15 pictures a second: %d samples, sum %08lx, dry %d\n",played-base,sum,dry);
    assert(sum==want);
}
static void as_before(unsigned long want,int memory)
{
    static const int frames[3]={100,250,400};unsigned long sum;
    refuse=!memory;printed[0]=0;begin(5,.3);refuse=0;
    if(memory && &aw_prompt_effects)aw_prompt_effects.value=0;
    mix();sum=busy(frames,3,40);
    printf("0.3 and slow pictures, %s: %d samples, sum %08lx\n",memory?"switched off":"no memory for the copy",
        played-base,sum);
    assert(sum==want);
    if(!memory && S_PromptInit){printf("%s",printed);assert(strstr(printed,"no 32768 bytes"));}
}
/* The switch in the running game: off, the next sound waits for all that is ready; on again, the one after the first
 * tenth is prompt; what plays meanwhile is heard to its end either way. */
static void switched(void)
{
    sfx_t *s=sound(0,"door.wav",RATE/2,1);int from,after;part_t *p;
    assert(&aw_prompt_effects);
    from=ready(300);
    play(3307);start(7,4,s);mix();expect(s,joins());
    aw_prompt_effects.value=0;play(600);start(8,4,s);after=paintedtime;mix();expect(s,after);
    settle(6,300);
    aw_prompt_effects.value=1;play(600);start(7,4,s);after=paintedtime;mix();expect(s,after);
    settle(6,300);play(600);start(8,4,s);mix();p=expect(s,joins());
    settle(6,300);assert(p->first<paintedtime);
    right("off and on again",from);
}
/* A cry on the voice channel of a speaker with talk poses: the mouth and the time left begin with its first heard
 * sample. */
static void mouth(void)
{
    static model_t talker;sfx_t *s=sound(0,"vo/cry.wav",RATE,1);
    int k,entity,channel,source,count,index,level,seen=0,i;const char *name;
    strcpy(talker.name,"progs/np_test.mdl");talker.numframes=21;cl_entities[7].model=&talker;
    ready(300);play(3307);start(7,2,s);mix();i=joins();
    while(played<i+RATE){
        play(73);mix();
        for(k=0;k<4;k++)if(AW_SpeechTrack(k,&entity,&channel,&name,&source,&count,&index,&level) && entity==7){
            seen++;
            assert(index==(soundtime<i?-1:(soundtime-i)*25/RATE));
        }
    }
    assert(seen>100);puts("a cry's mouth begins with its first heard sample");
}
/* A spoken line of the opening, a loop and the switch's own rule for them: after all that is ready, as before. */
static void others_wait(void)
{
    sfx_t *line=sound(0,"npc/line.wav",RATE/2,1),*bolt=sound(1,"bolt.wav",RATE*3,1),*hit=sound(2,"hit.wav",900,1);
    int from,after;
    store[1].head.loopstart=0;
    from=ready(300);
    play(3307);start(7,2,line);start(8,1,bolt);after=paintedtime;mix();
    expect(line,after)->vol=255;expect(bolt,after);part[0].lies=part[1].lies=0;
    play(600);start(9,0,hit);mix();expect(hit,joins());
    settle(3,300);S_StopSound(8,1);part[1].end=paintedtime;settle(6,300);
    right("a spoken line and a loop, with a hit over the music before them",from);
}
/* The sample of a sound that is still heard has left the cache: it is read again, as the mixer does for any sound. */
static void evicted(void)
{
    sfx_t *a=sound(0,"door.wav",RATE/2,1),*b=sound(1,"click.wav",551,1);int from;
    from=ready(300);
    play(3307);start(7,4,a);mix();expect(a,joins());
    a->cache.data=NULL;loads=0;play(600);assert(!S_SfxFree(a));start(1,0,b);mix();expect(b,joins());
    assert(loads==1);settle(6,300);assert(!a->cache.data || loads==1);
    right("a sound whose sample left the cache",from);
}
/* The device's clock begins again: nothing of the old clock's sounds or music comes back. */
static void clock_again(void)
{
    sfx_t *s=sound(0,"door.wav",RATE,1);int from;
    ready(300);play(3307);start(7,4,s);mix();play(300);
    played=base=40;hardware(40);mix();assert(soundtime==40);
    from=played;settle(6,300);play(3307);start(7,4,s);mix();expect(s,joins());settle(8,300);
    right("the clock begins again",from);
}
/* Loud and quiet music, one, two and four sounds at once, each volume at the game's and at its most: how far what is
 * heard is from the full mix, under the sounds and beside them. */
static void loudness(void)
{
    static const double gains[3]={.5,1.4,2.6};static const int together[3]={1,2,4};
    int g,n,v,k,i,width;unsigned seed=3;
    for(v=0;v<2;v++)for(width=1;width<3;width++)for(g=0;g<3;g++)for(n=0;n<3;n++){
        found_t f;int from;char name[16];
        parts=0;music_gain=gains[g];ready(300);
        if(v){volume.value=1;effectsvolume.value=1;}
        for(k=0;k<together[n];k++){sprintf(name,"fx%d.wav",k);sound(k,name,RATE*2/5,width);}
        settle(5,300);from=played;
        for(i=0;i<8;i++){
            seed=seed*1103515245u+12345u;play(RATE/8+(int)((seed>>16)&2047));
            for(k=0;k<together[n];k++)start(20+k,3,&sounds[k]);
            mix();for(k=0;k<together[n];k++)expect(&sounds[k],joins())->vol=v?255:(int)(255*.75f);
            settle(2,300);
        }
        f=compare(from,played);
        printf("%s volume, %d-bit, music %s, %d at once: %.1f %% one step beside, %.3f %% more, %d at the most, beside the "
            "sounds %d\n",v?"full":"game's",width*8,g==0?"quiet":g==1?"loud":"over the top",together[n],
            100.0*(f.softer+f.louder-f.off)/f.under,100.0*f.off/f.under,f.most,f.beside);
        assert(!f.beside);
        if(g<2)assert(f.most<=(width==1 || n<2?1:2));
    }
}
/* What a mix costs, in samples: the recorded session's frames (aga_recorded_frames.h) with a click, a hit, a door or a
 * step now and then. */
#include "aga_recorded_frames.h"
/* Rough cycles of a 68040, counted in the target's code: the music 60 a sample pair, a sound 14, the full mix written out
 * 69 before this change and 66 now, an effect over the bed 30, the bed copied 3, a volume's table 1900. */
#define CYCLES (count_pairs*60+count_sound*14+count_out*(&aw_prompt_effects?66:69)+(count_over+count_one)*30+count_copy*3+\
    count_table*1900)
static void cost(void)
{
    sfx_t *s[4];int i,k,from,n=0;long was,worst=0;double seconds;
    s[0]=sound(0,"click.wav",551,1);s[1]=sound(1,"hit.wav",3307,1);s[2]=sound(2,"door.wav",13230,1);
    s[3]=sound(3,"step.wav",1800,1);
    begin(0,.3);mix();from=played;count_pairs=count_sound=count_out=count_over=count_one=count_copy=count_table=0;
    for(i=0;i<(int)(sizeof session/sizeof session[0]);i++){
        was=CYCLES;
        if(i%3==1){start(1+i%2,3+i%4,s[n&3]);n++;}
        for(k=0;k<5;k++){
            int gap=session[i][k<2?k:2];
            if(!gap)continue;
            play(RATE*gap/1000);if(k<4)S_ExtraUpdate();else mix();
        }
        if(CYCLES-was>worst)worst=CYCLES-was;
    }
    seconds=(double)(played-from)/RATE;
    printf("%d frames, %.1f s, %d sounds; a second: %.0f pairs of music, %.0f samples of sounds, %.0f pairs written out, "
        "%.0f over the bed, %.0f of one sound, %.0f copied, %.1f tables; %.0f thousand cycles a second, %ld thousand in the worst frame\n",i,seconds,n,
        count_pairs/seconds,count_sound/seconds,count_out/seconds,count_over/seconds,count_one/seconds,count_copy/seconds,count_table/seconds,
        CYCLES/seconds/1000,worst/1000);
    assert(count_pairs==count_out && CYCLES/seconds<1.05*1459000 && worst<=2185000);
}
static void info(void)
{
    sfx_t *s=sound(0,"click.wav",551,1);
    ready(300);play(3307);start(1,0,s);mix();printed[0]=0;S_SoundInfo_f();
    printf("%s",strstr(printed,"mixer:")?strstr(printed,"mixer:"):printed);
    assert(strstr(printed,"effects: 100 ms after they start; 1 joined, 49 ms written again, 99 ms before it played"));
}

int main(int argc,char **argv)
{
    const char *c=argv[1];
    assert(argc==2);setvbuf(stdout,NULL,_IONBF,0);
    if(!strcmp(c,"joined-click"))joined(300,551,1);
    else if(!strcmp(c,"joined-door"))joined(300,13230,1);
    else if(!strcmp(c,"joined-16-bit"))joined(300,6615,2);
    else if(!strcmp(c,"joined-60"))joined(16,6615,1);
    else if(!strcmp(c,"joined-2"))joined(500,13230,1);
    else if(!strcmp(c,"stopped"))stopped();
    else if(!strcmp(c,"replaced"))replaced();
    else if(!strcmp(c,"out-of-earshot"))out_of_earshot();
    else if(!strcmp(c,"crowd"))crowd();
    else if(!strcmp(c,"map-change"))map_change();
    else if(!strcmp(c,"longer-than-ring"))longer_than_ring();
    else if(!strcmp(c,"cleared"))cleared();
    else if(!strcmp(c,"switched"))switched();
    else if(!strcmp(c,"mouth"))mouth();
    else if(!strcmp(c,"others-wait"))others_wait();
    else if(!strcmp(c,"evicted"))evicted();
    else if(!strcmp(c,"clock-again"))clock_again();
    else if(!strcmp(c,"loudness"))loudness();
    else if(!strcmp(c,"cost"))cost();
    else if(!strcmp(c,"info"))info();
    else if(!strcmp(c,"unchanged"))unchanged(0xbfb5351bUL);
    else if(!strcmp(c,"switched-off"))as_before(0xe2196e3eUL,1);
    else if(!strcmp(c,"no-memory"))as_before(0xe2196e3eUL,0);
    else return 2;
    return 0;
}
