/* SPDX-License-Identifier: GPL-2.0-or-later */
/* Real scheduling/mixing, independently advanced synthetic playback clock. */
#define main original_loading_fixture_main
/* the lead cases below start real sounds: their own loader, and the real speech tracks (aw_speech.c) */
#define S_LoadSound original_loading_fixture_load
#define AW_SpeechStop original_loading_fixture_speech_stop
#define AW_SpeechShiftVoice original_loading_fixture_speech_shift
#include "aga_loading_audio_test.c"
#undef main
#undef S_LoadSound
#undef AW_SpeechStop
#undef AW_SpeechShiftVoice
extern int soundtime;
void S_Update_(void);
void AW_SpeechStop(int entity,int channel);
int AW_SpeechTrack(int k,int *entity,int *channel,const char **sound,int *source,int *count,int *index,int *level);
int AW_SpeechEnvelope(const void *pcm,int width,int length,int speed,byte *levels,int capacity);
static int hardware_frames,cancellations;
entity_t cl_entities[MAX_EDICTS];
int SNDDMA_GetSamples(void){return hardware_frames;}
int COM_FOpenFile(char *path,FILE **file){*file=NULL;return -1;}
sfxcache_t *S_LoadSound(sfx_t *s){return (sfxcache_t *)s->cache.data;}
void __real_S_CancelSceneVoice(void);
void __wrap_S_CancelSceneVoice(void){cancellations++;__real_S_CancelSceneVoice();}
static void hardware(int frames_now){hardware_frames=frames_now;position=(frames_now*2)&32767;}

/* ---- SOUND-BREAKS-UP-LOW-FPS-79: how far ahead the sound is prepared, and where a new sound begins --------------
 * The device below plays the ring sample by sample: what it reads is kept (heard) and the place is marked as played,
 * so a sample that is played a second time, because the mixer came too late, is counted and not worked out. */
#define RATE 11025
#define RING 16384                      /* sample pairs in the ring: 1.486 s */
#define TODAY 1102                      /* what the setting 0.1 prepares */
#define PLAYED 0x5757
#define MUSIC 321                       /* aga_loading_audio_test.c AW_MusicPaint */
#define HEARD (RATE*96)
static dma_t device;
static short ring[RING*2],heard[HEARD];
static int played,base,dry;             /* the device's position, where heard begins, samples played again */
static double fraction;                 /* the part of a sample a frame's length leaves over */

static void begin(int at)
{
    int i;
    memset(&device,0,sizeof device);device.channels=2;device.samplebits=16;
    device.samples=RING*2;device.speed=RATE;device.buffer=(byte *)ring;
    shm=&device;sound_started=1;volume.value=1;effectsvolume.value=dialoguevolume.value=1;_snd_mixahead.value=.1;
    total_channels=NUM_AMBIENTS+MAX_DYNAMIC_CHANNELS;aw_loading_music=false;movie=0;late=0;
    for(i=0;i<RING*2;i++)ring[i]=PLAYED;
    played=base=at;dry=0;fraction=0;hardware(at);
}
static void play(int count)
{
    for(;count>0;count--,played++){
        short *s=ring+(played&(RING-1))*2;
        if(s[0]==PLAYED && s[1]==PLAYED)dry++;
        assert(played-base<HEARD);
        heard[played-base]=s[0];s[0]=s[1]=PLAYED;
    }
    hardware(played);
}
static int length_at(double fps){double n=RATE/fps+fraction;int whole=(int)n;fraction=n-whole;return whole;}
static void mix(void){S_Update(vec3_origin,vec3_origin,vec3_origin,vec3_origin);}   /* the frame's last mix */
static void frame(double fps){play(length_at(fps));mix();}
static int lead(void){return paintedtime-soundtime;}
static long ms(long samples){return (samples*1000+RATE/2)/RATE;}
/* a quarter over a gap of steady frames, whose length is a whole number of samples or one more */
static int covers(int got,double fps){int gap=(int)(RATE/fps);return got==gap+gap/4 || got==gap+1+(gap+1)/4;}

/* a sound whose every sample tells its place in it */
static sfx_t sounds[4];
static struct {sfxcache_t head;short pcm[RATE*3];} store[4];
static short *pcm_of(sfx_t *s){return (short *)((sfxcache_t *)s->cache.data)->data;}
static int length_of(sfx_t *s){return ((sfxcache_t *)s->cache.data)->length;}
static sfx_t *effect(int slot,const char *name,int length)
{
    sfxcache_t *sc=&store[slot].head;int i;
    memset(&sounds[slot],0,sizeof sounds[slot]);strcpy(sounds[slot].name,name);sounds[slot].cache.data=sc;
    sc->length=length;sc->loopstart=-1;sc->speed=RATE;sc->width=2;sc->stereo=0;
    for(i=0;i<length;i++)pcm_of(&sounds[slot])[i]=(short)(4000+(i*16)%20011);
    return &sounds[slot];
}
/* how many samples of S the device played without a break from AT on, beginning with its first */
static int run(sfx_t *s,int at)
{
    int n=0;
    while(at+n<played && n<length_of(s) && heard[at+n-base]==MUSIC+((pcm_of(s)[n]*255)>>8))n++;
    return n;
}
/* where the first sample of S was heard, from AT on; -1: never */
static int onset(sfx_t *s,int at)
{
    for(;at<played;at++)if(run(s,at)>=8)return at;
    return -1;
}
static channel_t *channel_of(sfx_t *s)
{
    int i;for(i=NUM_AMBIENTS;i<NUM_AMBIENTS+MAX_DYNAMIC_CHANNELS;i++)if(channels[i].sfx==s)return &channels[i];
    return NULL;
}
static unsigned long sum=2166136261UL;
static void add(int v){int i;for(i=0;i<4;i++){sum=((sum^(unsigned)(v&255))*16777619UL)&0xffffffffUL;v>>=8;}}

/* A short sound whose mix comes late is heard whole, from the moment of that mix. STARTED: where in the gap of 250 ms it
 * starts, before the ring runs dry (100) or after (2000). */
static void late_start(int started,int length)
{
    sfx_t *s=effect(0,"click.wav",length);int at,was;
    begin(0);mix();assert(soundtime==0 && paintedtime==TODAY);
    play(started);S_StartSound(0,0,s,vec3_origin,1,1);
    play(2756-started);was=late;mix();
    assert(late-was==2756-TODAY);                       /* counted once, as before */
    while(played<2756+length+RATE/2)frame(60);
    at=onset(s,0);
    printf("a sound of %d samples started at %d, mixed at 2756: first heard at %d, %d samples of it\n",length,started,at,
        at<0?0:run(s,at));
    assert(at==2756 && run(s,at)==length);
}
/* SOUND-LOST-IN-LONG-FRAME-73: smooth play, one single frame of 700 ms (it reads a window's icons and the click's own
 * file) in which a menu row is pressed: the click is heard at its end, and the next press as promptly as ever. */
static void menu_click(void)
{
    sfx_t *click=effect(0,"menu_click.wav",TODAY);int i,at,pressed;
    begin(0);mix();for(i=0;i<60;i++)frame(60);
    pressed=played;play(200);S_StartSound(cl.viewentity,-1,click,vec3_origin,1,1);play(RATE*7/10-200);mix();
    for(i=0;i<60;i++)frame(60);
    at=onset(click,pressed);
    printf("a click in one frame of 700 ms: %s, %d ms after the press, %d of %d samples\n",at<0?"silent":"heard",
        at<0?0:(int)ms(at-pressed-200),at<0?0:run(click,at),TODAY);
    assert(at==pressed+RATE*7/10 && run(click,at)==TODAY && lead()==TODAY);
    pressed=played;S_StartSound(cl.viewentity,-1,click,vec3_origin,1,1);for(i=0;i<60;i++)frame(60);
    at=onset(click,pressed);assert(at==pressed+TODAY && run(click,at)==TODAY);
}
/* Two voices, one of them new in the gap: its deadline, mouth and remaining time begin with its first heard sample; the
 * one that was already playing keeps its own; a sound that had ended or was stopped does not come back. */
static void late_voice(void)
{
    static byte levels[64];static model_t talker;
    sfx_t *old=effect(0,"npc/old.wav",6000),*voice=effect(1,"npc/new.wav",5000),*ended=effect(2,"ended.wav",1500),
          *stopped=effect(3,"stopped.wav",3000);
    int i,k,entity,channel,source,count,index,level,tracks,first=-1,spoken=0,wanted,caption;const char *name;channel_t *ch;
    for(i=0;i<6000;i++)pcm_of(old)[i]=0;                /* silent, so that what is heard is the new voice */
    for(i=0;i<1500;i++)pcm_of(ended)[i]=0;
    for(i=0;i<5000;i++)pcm_of(voice)[i]=i/441%3==2?0:i%2?9000:-9000;     /* two loud bins of 40 ms, one silent */
    assert(AW_SpeechEnvelope(pcm_of(voice),2,5000,RATE,levels,64)==12 && levels[0]==3 && levels[1]==3 && levels[2]==0);
    strcpy(talker.name,"progs/np_test.mdl");talker.numframes=21;cl_entities[7].model=&talker;
    begin(0);S_StartSound(5,2,old,vec3_origin,1,1);S_StartSound(6,0,ended,vec3_origin,1,1);mix();
    assert(channel_of(old)->end==6000 && channel_of(ended)->end==1500);
    play(300);S_StartSound(7,2,voice,vec3_origin,1,1);S_StartSound(8,3,stopped,vec3_origin,1,1);S_StopSound(8,3);
    caption=played+(int)(AW_SpeechRemaining()*RATE+.5);  /* aw_ui.c takes a caption's end from this, once, now */
    play(2756-300);mix();
    ch=channel_of(voice);assert(ch && ch->end==2756+5000);
    assert(channel_of(old) && channel_of(old)->end==6000 && !channel_of(ended) && !channel_of(stopped));
    for(k=tracks=0;k<4;k++)if(AW_SpeechTrack(k,&entity,&channel,&name,&source,&count,&index,&level)){
        tracks++;
        if(entity==7)assert(index==0 && level==3);
        else assert(entity==5 && index==2756*25/RATE);
    }
    assert(tracks==2);
    assert(fabs(AW_SpeechRemaining()-5000.0/RATE)<.001); /* the newest line: all of it is still to come */
    while(played<2756+6000){
        play(97);mix();
        for(i=0;i<played && first<0;i++)if(heard[i]!=MUSIC && heard[i]!=PLAYED)first=i;
        if(first<0)continue;
        wanted=(soundtime-first)*25/RATE;
        if(soundtime-first<5000){
            assert(AW_SpeechPose(7,0,21,"progs/np_test.mdl")==8+levels[wanted]);
            spoken+=levels[wanted]>0;
        }
        else assert(AW_SpeechPose(7,13,21,"progs/np_test.mdl")==13);
    }
    assert(first==2756 && spoken>20 && AW_SpeechRemaining()==0);
    for(i=played-base-1;i>0 && heard[i]==MUSIC;i--)continue;
    assert(i>=2756+4410 && i<2756+5000);
    /* the caption's text and end are set once, when the line is asked for: on screen from before the first heard sample,
     * and gone before the voice ends by no more than the stretch that was missed (150 ms here) */
    printf("a late voice: deadline, mouth and remaining time begin at its first heard sample (%d); its caption is up by "
        "then and ends %ld ms before the voice\n",first,ms(2756+5000-caption));
    assert(caption>first && 2756+5000-caption<=2756-TODAY);
}
/* Play at 60, 30 and 15 frames a second with sounds on the way, and one single hitch of 400 ms: the amount painted at
 * every mix is the setting's, and every sample played is the one recorded from the code before the lead followed the
 * gaps (the two sums, taken from that code with this same fixture). */
static void on_time(int hitch)
{
    static const int rates[3]={60,30,15};
    sfx_t *step=effect(0,"step.wav",1500),*hit=effect(1,"hit.wav",700);int r,i;
    begin(5);mix();
    for(r=0;r<3;r++)for(i=0;i<rates[r]*4;i++){
        play(length_at(rates[r]));
        if(hitch && r==1 && i==40)play(RATE*4/10);
        mix();
        assert(lead()==TODAY);
        add(paintedtime);
        if(i%11==0)S_StartSound(0,0,step,vec3_origin,1,1);
        if(i%17==3)S_StartSound(3,1,hit,vec3_origin,.5f,1);
    }
    for(i=0;i<played-base;i++)add(heard[i]);
    printf("on time%s: %d samples, sum %08lx, late %d, dry %d\n",hitch?" with one hitch":"",played-base,sum,late,dry);
    assert(sum==(hitch?0x6bdae19dUL:0x4fdba21eUL));
}
/* Steady frames, one mix each (the worst case: a frame's work in one piece), for 20 seconds after three of settling:
 * the repeats the device played, and how long after its start a sound of LENGTH samples was heard. */
typedef struct {int dry,lead,delay,asked,whole,silent,settle;} steady_t;
static steady_t steady(double fps,int length)
{
    steady_t r;sfx_t *s=effect(0,"click.wav",length);int from,started[32],n=0,i,next;
    memset(&r,0,sizeof r);begin(0);mix();
    while(played<RATE*3)frame(fps);
    r.settle=dry;dry=0;from=played;next=from;
    while(played<from+RATE*20){
        if(played>=next && n<32){                       /* a press, 10 ms after a frame's mix */
            int whole=length_at(fps);
            play(110);started[n++]=played;S_StartSound(0,0,s,vec3_origin,1,1);
            play(whole-110);mix();next+=RATE*2;
        }
        else frame(fps);
        if(lead()>r.lead)r.lead=lead();
    }
    r.dry=dry;while(played<from+RATE*23)frame(fps);
    for(i=0;i<n;i++){
        int at=onset(s,started[i]);
        r.asked++;
        if(at<0 || at-started[i]>RATE*3/2){r.silent++;continue;}
        r.whole+=run(s,at)==length;
        if(at-started[i]>r.delay)r.delay=at-started[i];
    }
    return r;
}
static void numbers(double fps)
{
    static const int length[2]={551,6615};int i;
    for(i=0;i<2;i++){
        steady_t r;
        if(i){memset(channels,0,sizeof(channel_t)*MAX_CHANNELS);}
        r=steady(fps,length[i]);
        printf("%2.0f fps: dry %.1f ms of each second, %ld ms ahead; a sound of %ld ms: %d of %d silent, %d whole, heard "
            "after %ld ms at most\n",fps,r.dry*50.0/RATE,ms(r.lead),ms(length[i]),r.silent,r.asked,r.whole,
            r.silent==r.asked?-1:ms(r.delay));
    }
}
static void steady_case(double fps)
{
    steady_t r=steady(fps,551);
    printf("%.0f frames a second: dry %d, lead %d, delay %d, %d of %d silent, %d whole\n",fps,r.dry,r.lead,r.delay,
        r.silent,r.asked,r.whole);
    assert(r.asked>=10 && r.dry==0 && !r.silent && r.whole==r.asked);
    assert(fps>12?r.lead==TODAY:covers(r.lead,fps));    /* a quarter over the gap and no more, never under the setting */
    assert(r.delay<=r.lead);                            /* it waits for what is prepared, no longer */
}
/* Frames that vary by a fifth either way around 4 a second: after the settling, no more than one sample in 200 dry. */
static void varying(void)
{
    unsigned seed=7;int i;
    begin(0);mix();
    for(i=0;i<160;i++){
        if(i==12)dry=0;
        seed=seed*1103515245u+12345u;
        play((int)(RATE/4*(.8+.4*((seed>>16)&1023)/1023)));mix();
    }
    printf("varying frames: dry %ld ms in %ld s, %ld ms ahead\n",ms(dry),ms(played)/1000,ms(lead()));
    assert(dry*200<played);
}
/* A frame has several mixes (host.c, r_main.c, r_edge.c, S_Update): the lead follows the longest of its gaps, 200 ms of
 * these 500 ms frames, not the frame, and not the last few mixes alone. */
static void several_mixes(void)
{
    static const int part[5]={2205,551,1654,827,275};int i,k,seen=0;
    begin(0);mix();
    for(i=0;i<40;i++){
        for(k=0;k<4;k++){play(part[k]);S_ExtraUpdate();}
        play(part[4]);mix();
        if(i==3)seen=dry;
        if(i>3)assert(lead()==2205+2205/4);
    }
    assert(dry==seen);
    puts("five mixes a frame: the longest gap of the frame decides");
}
/* From 2 frames a second to 60: what is prepared holds for 29 frames and then goes down slowly, without a dry sample, to
 * the setting again. Judged by what is really left in the ring, not by what is asked for. */
static void shrink(void)
{
    int i,before,from,second=0;
    begin(0);mix();for(i=0;i<12;i++)frame(2);
    assert(covers(lead(),2));
    dry=0;from=played;before=lead();
    while(lead()>TODAY){
        frame(60);
        assert(lead()<=before && before-lead()<=184/4+1);       /* never a jump: a quarter of the time played */
        if(played-from<RATE*28/60)assert(lead()==before);
        assert(played-from<RATE*3);before=lead();
        if(played-from<RATE)second=lead();
    }
    assert(!dry && lead()==TODAY && second>RATE/3);
    printf("after one second of fast frames %ld ms ahead, back at the setting after %ld ms\n",ms(second),ms(played-from));
    for(i=0;i<300;i++){frame(60);assert(lead()==TODAY);}
}
/* One long gap alone leaves the next mixes of fast play as they are; the second within 29 frames moves the lead. */
static void lone_gap(void)
{
    int i;
    begin(0);mix();for(i=0;i<20;i++)frame(30);
    play(RATE*4/10);mix();assert(lead()==TODAY);
    for(i=0;i<40;i++){frame(30);assert(lead()==TODAY);}
    play(RATE*4/10);mix();assert(lead()==TODAY);for(i=0;i<27;i++){frame(30);assert(lead()==TODAY);}
    play(RATE*4/10);mix();assert(lead()==4410+4410/4);
    puts("one long gap changes nothing in fast play, two within 29 frames do");
}
/* A long frame in slow play: what it is longer than the lead is played again, once. It counts at once, for twice the
 * ordinary gap at the most, so the next one costs less and a third nothing. The ordinary frames here are 200 ms. */
static void long_in_slow(void)
{
    int i,k,gap=RATE/5,cost[3];
    begin(0);mix();for(i=0;i<20;i++)frame(5);
    assert(lead()==gap+gap/4);
    for(k=0;k<3;k++){
        dry=0;play(RATE);mix();cost[k]=dry;
        assert(lead()==(k?RATE+RATE/4:2*gap));
        for(i=0;i<12;i++){frame(5);assert(lead()==(k?RATE+RATE/4:2*gap));}
        assert(dry==cost[k]);
    }
    printf("three frames of 1000 ms in play at 5 a second: %ld, %ld and %ld ms played again\n",ms(cost[0]),ms(cost[1]),
        ms(cost[2]));
    assert(cost[0]==RATE-(gap+gap/4) && cost[1]==RATE-2*gap && !cost[2]);
}
/* Frames of 300 and 1200 ms in turn: after the second long one nothing is played again. */
static void in_turn(void)
{
    int i,seen=0;
    begin(0);mix();for(i=0;i<20;i++)frame(5);
    for(i=0;i<30;i++){
        play(RATE*3/10);mix();play(RATE*12/10);mix();
        if(i==1)seen=dry;
        if(i>1)assert(dry==seen && lead()==RING-RING/8);
    }
    printf("300 and 1200 ms in turn: %ld ms played again in the first two turns, none in the next %d\n",ms(seen),i-2);
}
/* Slow play in which a long frame comes only every few seconds, with quicker frames between: what the first two taught is
 * still there for the third, five and a half seconds later. */
static void long_now_and_then(void)
{
    int i,k;
    begin(0);mix();
    for(k=0;k<8;k++){
        for(i=0;i<6;i++)frame(2);
        if(k==2)dry=0;
        play(RATE*11/10);mix();
        for(i=0;i<6;i++)frame(4);
    }
    printf("a frame of 1100 ms every five seconds of slow play: %ld ms played again in the last six\n",ms(dry));
    assert(!dry);
}
#include "aga_recorded_frames.h"          /* session: 87 seconds of play, frame by frame */
static void recorded_play(void)
{
    int i,k,was,times=0,mixes=0,from=0;double ahead=0;
    begin(0);_snd_mixahead.value=.3;mix();
    for(i=0;i<(int)(sizeof session/sizeof session[0]);i++){
        if(i==13){dry=0;times=0;}
        for(k=0;k<5;k++){
            int gap=session[i][k<2?k:2];
            if(k==1 && !gap)continue;
            was=late;ahead+=(double)lead()*gap;from+=gap;play((int)((long)gap*RATE/1000));
            if(k<4)S_ExtraUpdate();else mix();
            times+=late>was;mixes++;
        }
    }
    printf("recorded play: %d of %d mixes late, %ld ms played again, %ld ms ahead on average\n",times,mixes,ms(dry),
        ms((long)(ahead/from)));
    assert(times<=3 && ms(dry)<=600);
}
/* One frame longer than the ring can cover (two seconds: a file read), in play at FPS: its rest is dry and counted once,
 * the next mix plays on from the present place. In fast play the lead is what it was before; in slow play it is twice the
 * ordinary gap, never what that frame would ask for. */
static void over_ring(double fps)
{
    sfx_t *s=effect(0,"voice.wav",3000);int i,before,after,at,was;
    begin(0);mix();for(i=0;i<24;i++)frame(fps);
    before=lead();dry=0;was=late;after=fps>12?TODAY:2*(int)(RATE/fps);
    play(500);if(fps<12)S_StartSound(0,0,s,vec3_origin,1,1);play(RATE*2-500);mix();at=played;
    printf("one frame of 2000 ms at %.0f frames a second: dry %ld ms, counted %ld ms, %ld ms ahead before it and %ld after\n",
        fps,ms(dry),ms(late-was),ms(before),ms(lead()));
    assert(dry==RATE*2-before && late-was==dry && (lead()==after || (fps<12 && lead()==after+2)));
    dry=0;was=late;after=lead();for(i=0;i<24;i++){frame(fps);assert(lead()==after);}
    assert(!dry && late==was);
    for(i=at;i<played;i++)assert(heard[i]!=PLAYED);
    if(fps<12)assert(onset(s,0)==at && run(s,at)==3000);      /* started in that frame: whole, from its end */
}
/* Two frames of 1.5 s close together are no longer one alone: the most is prepared, and it takes six seconds of normal
 * frames to come back to the setting. The price of the slow way down: until then a new sound is heard that much later. */
static void two_long_frames(void)
{
    int i,from,top;
    begin(0);mix();for(i=0;i<20;i++)frame(30);
    play(RATE*3/2);mix();assert(lead()==TODAY);frame(30);frame(30);play(RATE*3/2);mix();
    top=lead();from=played;assert(top==RING-RING/8);
    dry=0;while(lead()>TODAY){frame(30);assert(played-from<RATE*6);}
    printf("two frames of 1500 ms close together: %ld ms ahead, back at the setting after %ld ms\n",ms(top),ms(played-from));
    assert(!dry);
}
/* The player's own setting is the least: 1 second stays 1 second, and only a gap it cannot cover adds to it. Frames of
 * two seconds are more than the ring holds: the lead stops short of it, so what is playing is never written over. */
static void setting_and_ring(void)
{
    int i,n;
    begin(0);_snd_mixahead.value=1;mix();assert(lead()==RATE);
    for(i=0;i<60;i++){frame(60);assert(lead()==RATE);}
    for(i=0;i<20;i++){frame(5);assert(lead()==RATE);}
    for(i=0;i<6;i++)frame(1);
    assert(lead()==RATE+RATE/4);
    _snd_mixahead.value=.1;
    for(i=0;i<6;i++)frame(.5);
    assert(lead()==RING-RING/8);
    play(RATE/2);S_ExtraUpdate();                       /* behind the prepared part the played part still stands */
    assert(lead()==RING-RING/8);
    for(n=0,i=paintedtime;i<soundtime+RING;i++)n+=ring[(i&(RING-1))*2]!=PLAYED;
    assert(!n);
    _snd_mixahead.value=2;frame(2);assert(lead()==RING);                 /* the setting's own limit is the ring, as before */
    puts("the setting is the least, the ring less an eighth the most");
}
/* The first scene is prepared 1.25 s ahead, once, as before; slow frames from there on run dry in no frame. */
static void priming(double fps)
{
    static model_t world;int i;
    begin(0);mix();assert(lead()==TODAY);frame(60);
    cls.state=ca_connected;cl.worldmodel=&world;cls.signon=SIGNONS;
    play(100);mix();assert(lead()==RATE*5/4);
    for(i=0;i<(int)(fps*12);i++)frame(fps);
    printf("primed, then %.0f frames a second: dry %d, %d ahead\n",fps,dry,lead());
    assert(!dry && (fps>12?lead()==TODAY:covers(lead(),fps)));
}
/* A load keeps its second ahead and a film its setting, whatever their gaps, and neither teaches play a longer lead. */
static void load_and_film(void)
{
    int i;
    begin(0);mix();for(i=0;i<10;i++)frame(30);
    aw_loading_music=true;
    for(i=0;i<12;i++){play(RATE/2);S_Update_();assert(lead()==RATE);}
    aw_loading_music=false;
    for(i=0;i<60;i++)frame(30);
    assert(lead()==TODAY);
    movie=1;for(i=0;i<12;i++){frame(2);assert(lead()==TODAY);}
    movie=0;for(i=0;i<20;i++){frame(30);assert(lead()==TODAY);}
    puts("a load and a film keep their own lead and leave no trace");
}
/* Slow play, a load and a film, slow play: the lead is there again at the first mix. */
static void slow_again(void)
{
    int i;
    begin(0);mix();for(i=0;i<12;i++)frame(2);
    aw_loading_music=true;play(RATE/2);S_Update_();assert(lead()==RATE);aw_loading_music=false;
    movie=1;play(RATE*2);S_Update_();assert(lead()==TODAY);movie=0;
    dry=0;for(i=0;i<8;i++)frame(2);
    printf("slow play after a load and a film: dry %d\n",dry);
    assert(dry<=5513-TODAY);                            /* the film's own short lead runs out once, then no more */
}
/* The clock begins again (a long session, the device): old sounds end, no gap is read out of it, the lead holds. */
static void clock_reset(void)
{
    sfx_t *s=effect(0,"old.wav",9000);int i;
    begin(0);mix();for(i=0;i<12;i++)frame(2);
    S_StartSound(0,0,s,vec3_origin,1,1);assert(channel_of(s));
    played=base=40;hardware(40);dry=0;mix();
    assert(!channel_of(s) && soundtime==40 && covers(lead(),2));
    for(i=0;i<8;i++)frame(2);
    assert(!dry && onset(s,40)<0);
    puts("the clock begins again: the lead holds, the old sounds are gone");
}
static int lead_case(const char *name)
{
    if(!strcmp(name,"late-before"))late_start(100,1102);
    else if(!strcmp(name,"late-after"))late_start(2000,1102);
    else if(!strcmp(name,"late-tail"))late_start(100,2205);
    else if(!strcmp(name,"late-voice"))late_voice();
    else if(!strcmp(name,"menu-click"))menu_click();
    else if(!strcmp(name,"on-time"))on_time(0);
    else if(!strcmp(name,"on-time-hitch"))on_time(1);
    else if(!strncmp(name,"steady-",7))steady_case(atof(name+7));
    else if(!strncmp(name,"numbers-",8))numbers(atof(name+8));
    else if(!strcmp(name,"varying"))varying();
    else if(!strcmp(name,"several-mixes"))several_mixes();
    else if(!strcmp(name,"shrink"))shrink();
    else if(!strcmp(name,"lone-gap"))lone_gap();
    else if(!strcmp(name,"long-in-slow"))long_in_slow();
    else if(!strcmp(name,"in-turn"))in_turn();
    else if(!strcmp(name,"long-now-and-then"))long_now_and_then();
    else if(!strcmp(name,"recorded-play"))recorded_play();
    else if(!strncmp(name,"over-ring-",10))over_ring(atof(name+10));
    else if(!strcmp(name,"two-long-frames"))two_long_frames();
    else if(!strcmp(name,"setting-and-ring"))setting_and_ring();
    else if(!strncmp(name,"priming-",8))priming(atof(name+8));
    else if(!strcmp(name,"load-and-film"))load_and_film();
    else if(!strcmp(name,"slow-again"))slow_again();
    else if(!strcmp(name,"clock-reset"))clock_reset();
    else return 0;
    return 1;
}

int main(int argc,char **argv)
{
    dma_t dma;byte buffer[65536];sfx_t sound;int gap,was_painted,was_late,i;
    assert(argc==2);
    setvbuf(stdout,NULL,_IONBF,0);                      /* a failing case shows what it measured */
    if(lead_case(argv[1]))return 0;
    memset(&dma,0,sizeof dma);dma.channels=2;dma.samplebits=16;
    dma.samples=32768;dma.speed=11025;dma.buffer=buffer;
    shm=&dma;sound_started=1;volume.value=1;_snd_mixahead.value=.1;
    total_channels=0;aw_loading_music=false;hardware(0);S_Update_();
    assert(soundtime==0 && paintedtime==1102);
    if(!strcmp(argv[1],"reset") || !strcmp(argv[1],"epoch")){
        hardware(!strcmp(argv[1],"epoch")?1073739824:5000);S_Update_();
        channels[0].sfx=&sound;channels[0].end=paintedtime+100;
        memset(buffer,0x57,sizeof buffer);cancellations=0;
        /* Loading must not suppress reset clearing/cancellation. */
        aw_loading_music=true;hardware(200);S_Update_();
        assert(soundtime==200 && paintedtime==200+11025);
        assert(cancellations>0 && !channels[0].sfx);
        assert(((short*)buffer)[400]==321 && ((short*)buffer)[401]==-321);
        for(i=0;i<400;i++)assert(buffer[i]==0);
        puts("clock reset/epoch cancels old channels, clears old PCM and primes current cursor");
        return 0;
    }
    hardware(551);S_Update_();was_painted=paintedtime;was_late=late;
    gap=atoi(argv[1]);assert(gap>0 && gap<100000);
    memset(buffer,0x57,sizeof buffer);hardware(551+gap);S_Update_();
    assert(soundtime==551+gap && paintedtime==soundtime+1102);
    assert(late-was_late==(soundtime>was_painted?soundtime-was_painted:0));
    if(soundtime>=was_painted){
        assert(((short*)buffer)[position]==321 && ((short*)buffer)[(position+1)&32767]==-321);
    }
    printf("gap=%d, soundtime=%d, late=%d, current-cursor PCM repainted, mixahead=%d\n",
        gap,soundtime,late-was_late,paintedtime-soundtime);
    return 0;
}
