/* SPDX-License-Identifier: GPL-2.0-or-later
 * The area sounds (SOUND-MARKERS-58) and the 2D sources on the same budget (WEATHER-SOUNDS-MISSING-68): the rules, the
 * budget and the memory are in aw_arealoop.h. */
#include "quakedef.h"
#include "aw_arealoop.h"
#include <math.h>

int (*aw_arealoop_gone)(unsigned int reference);
void (*aw_arealoop_before)(float dt);
int (*aw_arealoop_paused)(void);
void (*aw_arealoop_report)(void);
/* snd_dma.c and snd_mix.c call the route through these (NULL until AW_AreaLoopInit: the native mixer tests) */
extern void (*S_AreaUpdateHook)(const vec3_t listener,const vec3_t right);
extern void (*S_AreaSilenceHook)(void);
extern int (*S_AreaUsesHook)(const sfx_t *sfx);
extern void (*S_AreaPaintHook)(int start,int end);
/* the mixer's paint buffer (snd_mix.c); its 8-bit volume table is declared in sound.h, 16-bit entries
 * (ENGINE-STATIC-BUFFER-AUDIT-75) */
extern portable_samplepair_t paintbuffer[];

static cvar_t area_sounds={"aw_area_sounds","1",true,false,1};
int AW_AreaLoopOn(void){return area_sounds.value!=0;}
typedef struct {
    unsigned key,reference;sfx_t *sfx;vec3_t origin;float volume,near_units,far_units;
    unsigned char used,gone;
} source_t;
static source_t sources[AW_AREALOOP_SOURCES];
static int high;                        /* sources[0..high) may be used */
/* a mix channel: one sound, the sum of its sources heard now; level (0..2 a side, Quake's pan) moves to target;
 * once: 0 a loop, else 1 + the one-shot slot it plays (aw_arealoop.h, the 2D sources); ended: that one-shot's sample
 * was painted to its end */
typedef struct {sfx_t *sfx;int pos;float left,right,target_left,target_right;unsigned char once,ended;} mix_t;
static mix_t mix[AW_AREALOOP_MIX];
/* the 2D sources (WEATHER-SOUNDS-MISSING-68): the loops, the one-shots, the held samples and those released while
 * a channel still plays them (freed once none does) */
static struct {sfx_t *sfx;float level;} flat[AW_AREALOOP_FLAT];
/* a one-shot: 2D, or placed (origin, near, far: ACTIVATOR-OWN-SOUND-SILENT-70); serial: its token's other half */
typedef struct {
    sfx_t *sfx;float level;vec3_t origin;float near_units,far_units;unsigned short serial;
    unsigned char used,started,placed;
} once_t;
static once_t once_src[AW_AREALOOP_ONCE];
static unsigned short once_serial;
typedef char once_slots_fit_a_token[AW_AREALOOP_ONCE<16?1:-1];
/* the timed one-shots of the map (ACTIVATOR-OWN-SOUND-SILENT-70): next, the seconds to the next key */
typedef struct {
    unsigned key,reference;sfx_t *sfx;vec3_t origin;float volume,near_units,far_units,period,next;
    unsigned char gone;
} pulse_t;
static pulse_t pulses[AW_AREALOOP_PULSES];static int npulses;
static sfx_t *held[AW_AREALOOP_HELD];
static sfx_t *releasing[2*AW_AREALOOP_HELD];static int nreleasing;
static sfx_t *previous[AW_AREALOOP_SOURCES];static int nprevious;   /* the last map's samples (AW_AreaLoopSettle) */
static float gone_clock;
static int refused_said;
static aw_arealoop_stats_t stats;
/* the measured cost (dbg areasounds): the time in the frame's choice and in the painting, and the samples painted,
 * since the last dbg areasounds reset (the system clock, a few reads a frame) */
static double update_seconds,paint_seconds;static unsigned long update_frames,painted_samples;

/* 10^((V/255*3348-3348)/2000) is R^(255-V) with R = 10^(-3348/510000): worked out by squaring, never pow (the 68040's
 * FPU has no instruction for it: the engine build refuses code that reaches one, fpu-unimplemented.json) */
#define VOLUME_STEP 0.9849978762491597
float AW_AreaLoopRecordVolume(int volume_byte){
    double r=VOLUME_STEP,out=1;int n;
    if(volume_byte<0)volume_byte=0;
    if(volume_byte>255)volume_byte=255;
    for(n=255-volume_byte;n;n>>=1){if(n&1)out*=r;r*=r;}
    return (float)out;
}
float AW_AreaLoopFalloff(float d,float near_units,float far_units){
    if(near_units<0.25f)near_units=0.25f;          /* OpenMW: min at least 1 game unit */
    if(far_units<near_units)far_units=near_units;  /* ... and max at least min */
    if(d>=far_units)return 0;
    if(d<=near_units)return 1;
    return near_units/d;
}
static int sample_bytes(const sfxcache_t *sc){return sc?(int)sizeof(*sc)+sc->length*sc->width:0;}
const aw_arealoop_stats_t *AW_AreaLoopStats(void){
    int i;
    stats.sources=stats.heard=stats.mixed=stats.lights=stats.scripts=0;
    stats.flat=stats.once=stats.held=0;stats.held_bytes=0;stats.pulses=npulses;
    for(i=0;i<high;i++)if(sources[i].used){
        stats.sources++;
        if(AW_AREALOOP_KIND(sources[i].key)==2)stats.lights++;else stats.scripts++;
    }
    for(i=0;i<AW_AREALOOP_MIX;i++)if(mix[i].sfx){stats.mixed++;if(mix[i].target_left>0 || mix[i].target_right>0)stats.heard++;}
    for(i=0;i<AW_AREALOOP_FLAT;i++)if(flat[i].sfx && flat[i].level>0)stats.flat++;
    for(i=0;i<AW_AREALOOP_ONCE;i++)if(once_src[i].used)stats.once++;
    for(i=0;i<AW_AREALOOP_HELD;i++)if(held[i]){
        stats.held++;stats.held_bytes+=(unsigned long)sample_bytes((sfxcache_t *)Cache_Check(&held[i]->cache));
    }
    return &stats;
}
static int find(unsigned key){
    int i;for(i=0;i<high;i++)if(sources[i].used && sources[i].key==key)return i;
    return -1;
}
static void remember(sfx_t *sfx){
    int i;
    if(!sfx)return;
    for(i=0;i<nprevious;i++)if(previous[i]==sfx)return;
    if(nprevious<AW_AREALOOP_SOURCES)previous[nprevious++]=sfx;
}
void AW_AreaLoopReset(void){
    int i;
    for(i=0;i<high;i++)if(sources[i].used)remember(sources[i].sfx);
    for(i=0;i<npulses;i++)remember(pulses[i].sfx);
    for(i=0;i<AW_AREALOOP_MIX;i++)remember(mix[i].sfx);
    memset(sources,0,sizeof(sources));high=0;
    memset(pulses,0,sizeof(pulses));npulses=0;   /* the timed one-shots are the map's too */
    for(i=0;i<AW_AREALOOP_ONCE;i++)if(once_src[i].used && once_src[i].placed){remember(once_src[i].sfx);once_src[i].used=0;}
    memset(mix,0,sizeof(mix));
    refused_said=0;gone_clock=0;
}
int AW_AreaLoopStart(unsigned key,sfx_t *sfx,const vec3_t origin,float level,float near_units,float far_units,
                     unsigned reference){
    int i=find(key);source_t *s;
    if(!sfx)return 0;
    if(i<0){
        for(i=0;i<high;i++)if(!sources[i].used)break;
        if(i==high){
            if(high==AW_AREALOOP_SOURCES){
                stats.refused++;
                if(!refused_said){refused_said=1;Con_Printf("Area sounds: %d sources on this map, the rest silent.\n",AW_AREALOOP_SOURCES);}
                return 0;
            }
            high++;
        }
        stats.started++;
    }
    s=&sources[i];
    s->used=1;s->key=key;s->sfx=sfx;s->reference=reference;
    s->origin[0]=origin[0];s->origin[1]=origin[1];s->origin[2]=origin[2];
    s->volume=level<0?0:level>1?1:level;
    s->near_units=near_units;s->far_units=far_units;
    s->gone=reference && aw_arealoop_gone?(unsigned char)(aw_arealoop_gone(reference)!=0):0;
    {int k=0;for(i=0;i<high;i++)k+=sources[i].used;if((unsigned long)k>stats.peak_sources)stats.peak_sources=k;}
    return 1;
}
void AW_AreaLoopStop(unsigned key){
    int i=find(key);
    if(i<0)return;
    sources[i].used=0;stats.stopped++;
    while(high>0 && !sources[high-1].used)high--;
}
int AW_AreaLoopPlaying(unsigned key){return find(key)>=0;}
int AW_AreaLoopPulse(unsigned key,sfx_t *sfx,const vec3_t origin,float level,float near_units,float far_units,
                     unsigned reference,float period,float offset){
    pulse_t *q;
    if(!sfx || !origin || !(period>=.05f))return 0;
    if(npulses>=AW_AREALOOP_PULSES){
        stats.refused++;
        if(!refused_said){refused_said=1;Con_Printf("Area sounds: %d timed sounds on this map, the rest silent.\n",AW_AREALOOP_PULSES);}
        return 0;
    }
    q=&pulses[npulses++];memset(q,0,sizeof(*q));
    q->key=key;q->reference=reference;q->sfx=sfx;
    q->origin[0]=origin[0];q->origin[1]=origin[1];q->origin[2]=origin[2];
    q->volume=level<0?0:level>1?1:level;q->near_units=near_units;q->far_units=far_units;
    q->period=period;q->next=offset>0?offset:0;
    q->gone=reference && aw_arealoop_gone?(unsigned char)(aw_arealoop_gone(reference)!=0):0;
    stats.started++;
    return 1;
}
void AW_AreaLoopMove(unsigned key,const vec3_t origin){
    int i=find(key);
    if(i>=0){sources[i].origin[0]=origin[0];sources[i].origin[1]=origin[1];sources[i].origin[2]=origin[2];}
}
static sfxcache_t *load(sfx_t *sfx,int preload){
    sfxcache_t *sc=Cache_Check(&sfx->cache);
    if(sc)return sc;
    sc=S_LoadSound(sfx);
    if(sc){if(preload)stats.preloaded++;else stats.loads++;stats.load_bytes+=sample_bytes(sc);}
    return sc;
}
/* a mix channel, a placed source, a 2D source or the held table names SFX */
static int in_use(const sfx_t *sfx){
    int i;
    for(i=0;i<AW_AREALOOP_MIX;i++)if(mix[i].sfx==sfx)return 1;
    for(i=0;i<high;i++)if(sources[i].used && sources[i].sfx==sfx)return 1;
    for(i=0;i<npulses;i++)if(pulses[i].sfx==sfx)return 1;
    for(i=0;i<AW_AREALOOP_FLAT;i++)if(flat[i].sfx==sfx)return 1;
    for(i=0;i<AW_AREALOOP_ONCE;i++)if(once_src[i].used && once_src[i].sfx==sfx)return 1;
    for(i=0;i<AW_AREALOOP_HELD;i++)if(held[i]==sfx)return 1;
    return 0;
}
int AW_AreaLoopUses(const sfx_t *sfx){
    int i;
    if(!sfx)return 0;
    if(in_use(sfx))return 1;
    for(i=0;i<nreleasing;i++)if(releasing[i]==sfx)return 1;   /* still to be freed: its name stays its own */
    return 0;
}
static int playing_elsewhere(const sfx_t *sfx){
    int i;
    if(sfx->keep)return 1;
    for(i=0;i<total_channels;i++)if(channels[i].sfx==sfx)return 1;
    return 0;
}
/* a sample nothing of the route uses any more: freed, unless an entity channel plays it too */
static void free_sample(sfx_t *sfx){
    sfxcache_t *sc;
    if(playing_elsewhere(sfx))return;
    if((sc=Cache_Check(&sfx->cache))!=NULL){stats.freed++;stats.freed_bytes+=sample_bytes(sc);Cache_Free(&sfx->cache);}
}
static void settle_releasing(void){
    int i,k=0;
    for(i=0;i<nreleasing;i++){
        if(in_use(releasing[i])){releasing[k++]=releasing[i];continue;}
        free_sample(releasing[i]);
    }
    nreleasing=k;
}
void AW_AreaLoopFlat(int slot,sfx_t *sfx,float level){
    if(slot<0 || slot>=AW_AREALOOP_FLAT)return;
    if(!(level>0) || !sfx)level=0;   /* a NaN too */
    if(level>1)level=1;
    flat[slot].sfx=sfx;flat[slot].level=level;
}
/* a one-shot's token: its serial in the high bits, its slot + 1 in the low four (never 0) */
static int once_token(int i){return (int)(((unsigned)once_src[i].serial<<4)|(unsigned)(i+1));}
static int once_add(sfx_t *sfx,float level,const float *origin,float near_units,float far_units){
    int i;
    if(!sfx || !(level>=1.0f/512))return 0;
    if(level>1)level=1;
    for(i=0;i<AW_AREALOOP_ONCE;i++)if(!once_src[i].used){
        memset(&once_src[i],0,sizeof(once_src[i]));
        once_src[i].used=1;once_src[i].sfx=sfx;once_src[i].level=level;
        if(origin){
            once_src[i].placed=1;once_src[i].near_units=near_units;once_src[i].far_units=far_units;
            once_src[i].origin[0]=origin[0];once_src[i].origin[1]=origin[1];once_src[i].origin[2]=origin[2];
        }
        if(++once_serial>=1u<<12)once_serial=1;   /* twelve bits: the token keeps it above the slot's four */
        once_src[i].serial=once_serial;
        return once_token(i);
    }
    stats.once_refused++;
    return 0;
}
int AW_AreaLoopOnce(sfx_t *sfx,float level){return once_add(sfx,level,NULL,0,0);}
int AW_AreaLoopOnceAt(sfx_t *sfx,const vec3_t origin,float level,float near_units,float far_units){
    return origin?once_add(sfx,level,origin,near_units,far_units):0;
}
int AW_AreaLoopOncePlaying(int token){
    int i=(token&15)-1;
    return token>0 && i>=0 && i<AW_AREALOOP_ONCE && once_src[i].used &&
           once_src[i].serial==(unsigned short)((unsigned)token>>4);
}
int AW_AreaLoopHold(sfx_t *sfx){
    int i,slot=-1;
    if(!sfx)return 0;
    for(i=0;i<AW_AREALOOP_HELD;i++){
        if(held[i]==sfx){slot=i;break;}
        if(!held[i] && slot<0)slot=i;
    }
    if(slot<0)return 0;
    held[slot]=sfx;
    for(i=0;i<nreleasing;i++)if(releasing[i]==sfx){releasing[i]=releasing[--nreleasing];break;}
    load(sfx,0);   /* read now (in play: a weather that starts), never in the mixer */
    return 1;
}
void AW_AreaLoopRelease(sfx_t *sfx){
    int i;
    if(!sfx)return;
    for(i=0;i<AW_AREALOOP_HELD;i++)if(held[i]==sfx)held[i]=NULL;
    for(i=0;i<nreleasing;i++)if(releasing[i]==sfx)return;
    if(!in_use(sfx)){free_sample(sfx);return;}
    if(nreleasing<(int)(sizeof(releasing)/sizeof(releasing[0])))releasing[nreleasing++]=sfx;
}
void AW_AreaLoopSettle(void){
    int i,j,seen;
    /* the previous map's samples this one does not use: freed at once (nothing else plays them) */
    for(i=0;i<nprevious;i++){
        sfxcache_t *sc;
        if(AW_AreaLoopUses(previous[i]) || playing_elsewhere(previous[i]))continue;
        if((sc=Cache_Check(&previous[i]->cache))!=NULL){
            stats.freed++;stats.freed_bytes+=sample_bytes(sc);Cache_Free(&previous[i]->cache);
        }
    }
    nprevious=0;
    /* this map's: read now, during the map change, not when the player first comes near one */
    for(i=0;i<high;i++){
        if(!sources[i].used)continue;
        for(seen=0,j=0;j<i && !seen;j++)seen=sources[j].used && sources[j].sfx==sources[i].sfx;
        if(!seen)load(sources[i].sfx,1);
    }
    for(i=0;i<npulses;i++){   /* and its timed one-shots' (load reads a sample once: the cache keeps it) */
        for(seen=0,j=0;j<i && !seen;j++)seen=pulses[j].sfx==pulses[i].sfx;
        if(!seen)load(pulses[i].sfx,1);
    }
}
void AW_AreaLoopSilence(void){
    int i;for(i=0;i<AW_AREALOOP_MIX;i++)memset(&mix[i],0,sizeof(mix[i]));
}
static float approach(float now,float target,float step){
    if(now<target){now+=step;return now>target?target:now;}
    now-=step;return now<target?target:now;
}
#define HEARD (AW_AREALOOP_SOURCES+AW_AREALOOP_FLAT+AW_AREALOOP_ONCE)
void AW_AreaLoopUpdate(const vec3_t listener,const vec3_t right,float dt){
    /* once: 0 a loop (placed or 2D: one sound summed onto one channel), else 1 + the one-shot slot (its own channel) */
    static struct {sfx_t *sfx;float left,right,loud;unsigned char chosen,once;} heard[HEARD];
    int nheard=0,i,k,on=area_sounds.value!=0;float step;
    if(dt<0)dt=0;
    if(dt>.25f)dt=.25f;   /* a long frame (a load) fades no further than a short one */
    step=AW_AREALOOP_FADE*dt;
    /* a placement taken or disabled (a torch picked off the wall) goes silent; looked at twice a second */
    gone_clock-=dt;
    if(gone_clock<=0 && aw_arealoop_gone){
        gone_clock=.5f;
        for(i=0;i<high;i++)if(sources[i].used && sources[i].reference)
            sources[i].gone=(unsigned char)(aw_arealoop_gone(sources[i].reference)!=0);
        for(i=0;i<npulses;i++)if(pulses[i].reference)
            pulses[i].gone=(unsigned char)(aw_arealoop_gone(pulses[i].reference)!=0);
    }
    /* the timed one-shots (an animated object's sound keys): their clocks run while the game runs (a paused game holds
     * OpenMW's animations); a key that comes due plays once at its place, and a long frame plays it once, never a
     * burst. Not played: the object taken or disabled, the area sounds off */
    if(!(aw_arealoop_paused && aw_arealoop_paused()))for(i=0;i<npulses;i++){
        pulse_t *q=&pulses[i];
        q->next-=dt;
        if(q->next>0)continue;
        while(q->next<=0)q->next+=q->period;
        if(on && !q->gone && AW_AreaLoopOnceAt(q->sfx,q->origin,q->volume,q->near_units,q->far_units))stats.pulses_fired++;
        else stats.pulses_silent++;
    }
    for(i=0;on && i<high;i++){
        source_t *s=&sources[i];float d[3],d2,dist,gain,pan;
        if(!s->used || s->gone || !s->sfx)continue;
        d[0]=s->origin[0]-listener[0];d[1]=s->origin[1]-listener[1];d[2]=s->origin[2]-listener[2];
        d2=d[0]*d[0]+d[1]*d[1]+d[2]*d[2];
        if(d2>=s->far_units*s->far_units)continue;      /* past its max: not heard, not mixed */
        dist=(float)sqrt(d2);
        gain=s->volume*AW_AreaLoopFalloff(dist,s->near_units,s->far_units);
        if(gain<1.0f/512)continue;
        pan=dist>.001f?(right[0]*d[0]+right[1]*d[1]+right[2]*d[2])/dist:0;   /* Quake's stereo (SND_Spatialize) */
        for(k=0;k<nheard && heard[k].sfx!=s->sfx;k++);
        if(k==nheard){heard[k].sfx=s->sfx;heard[k].left=heard[k].right=0;heard[k].chosen=heard[k].once=0;nheard++;}
        heard[k].left+=gain*(1-pan);heard[k].right+=gain*(1+pan);
    }
    /* the 2D loops: no place, centred (no pan) at their level; a sound also placed nearby is one channel with it */
    for(i=0;on && i<AW_AREALOOP_FLAT;i++){
        if(!flat[i].sfx || flat[i].level<1.0f/512)continue;
        for(k=0;k<nheard && heard[k].sfx!=flat[i].sfx;k++);
        if(k==nheard){heard[k].sfx=flat[i].sfx;heard[k].left=heard[k].right=0;heard[k].chosen=heard[k].once=0;nheard++;}
        heard[k].left+=flat[i].level;heard[k].right+=flat[i].level;
    }
    /* the one-shots: each on a channel of its own, from its own start (never summed); a placed one heard as a placed
     * source is, from its place, its level following the listener; one not heard where it starts is not played */
    for(i=0;on && i<AW_AREALOOP_ONCE;i++){
        once_t *o=&once_src[i];float to_left=o->level,to_right=o->level;
        if(!o->used)continue;
        if(o->placed){
            float d[3],d2,dist,gain=0,pan=0;
            d[0]=o->origin[0]-listener[0];d[1]=o->origin[1]-listener[1];d[2]=o->origin[2]-listener[2];
            d2=d[0]*d[0]+d[1]*d[1]+d[2]*d[2];
            if(d2<o->far_units*o->far_units){
                dist=(float)sqrt(d2);
                gain=o->level*AW_AreaLoopFalloff(dist,o->near_units,o->far_units);
                pan=dist>.001f?(right[0]*d[0]+right[1]*d[1]+right[2]*d[2])/dist:0;
            }
            if(gain<1.0f/512 && !o->started)continue;   /* out of its hearing where it starts: not played */
            to_left=gain*(1-pan);to_right=gain*(1+pan);
        }
        k=nheard++;
        heard[k].sfx=o->sfx;heard[k].left=to_left;heard[k].right=to_right;
        heard[k].chosen=0;heard[k].once=(unsigned char)(i+1);
    }
    /* the loudest AW_AREALOOP_MIX sounds at the player are mixed; the others are not */
    for(k=0;k<nheard;k++)heard[k].loud=heard[k].left>heard[k].right?heard[k].left:heard[k].right;
    for(i=0;i<AW_AREALOOP_MIX;i++){mix[i].target_left=mix[i].target_right=0;}
    for(i=0;i<AW_AREALOOP_MIX && i<nheard;i++){
        int best=-1,m,free_slot=-1;
        for(k=0;k<nheard;k++)if(!heard[k].chosen && (best<0 || heard[k].loud>heard[best].loud))best=k;
        if(best<0)break;
        heard[best].chosen=1;
        for(m=0;m<AW_AREALOOP_MIX && (mix[m].sfx!=heard[best].sfx || mix[m].once!=heard[best].once);m++);
        if(m==AW_AREALOOP_MIX){
            /* a one-shot whose channel went (a load silenced every channel) does not start again */
            if(heard[best].once && once_src[heard[best].once-1].started)continue;
            /* a new sound: a free channel, else the quietest one fading out */
            for(m=0;m<AW_AREALOOP_MIX;m++){
                if(!mix[m].sfx){free_slot=m;break;}
                if(mix[m].target_left<=0 && mix[m].target_right<=0 &&
                   (free_slot<0 || mix[m].left+mix[m].right<mix[free_slot].left+mix[free_slot].right))free_slot=m;
            }
            if(free_slot<0)continue;
            m=free_slot;
            memset(&mix[m],0,sizeof(mix[m]));mix[m].sfx=heard[best].sfx;mix[m].once=heard[best].once;
            if(mix[m].once){
                /* a one-shot starts at its level from the start of its sample, at once (OpenMW plays it so) */
                mix[m].left=heard[best].left;mix[m].right=heard[best].right;
                once_src[mix[m].once-1].started=1;stats.once_played++;
            }
        }
        mix[m].target_left=heard[best].left;mix[m].target_right=heard[best].right;
    }
    /* a one-shot that got no channel (six louder sounds, or the area sounds off) is not played */
    for(i=0;i<AW_AREALOOP_ONCE;i++)if(once_src[i].used && !once_src[i].started){once_src[i].used=0;stats.once_dropped++;}
    for(i=0;i<AW_AREALOOP_MIX;i++){
        mix_t *m=&mix[i];
        if(!m->sfx)continue;
        if(m->ended){m->sfx=NULL;continue;}   /* a one-shot played to its end */
        m->left=approach(m->left,m->target_left,step);m->right=approach(m->right,m->target_right,step);
        if(m->left<=0 && m->right<=0 && m->target_left<=0 && m->target_right<=0){m->sfx=NULL;continue;}
        if(m->target_left>0 || m->target_right>0)load(m->sfx,0);   /* evicted since the map change: read again */
    }
    /* a one-shot whose channel is gone (played out, faded out, silenced by a load) frees its slot */
    for(i=0;i<AW_AREALOOP_ONCE;i++){
        if(!once_src[i].used || !once_src[i].started)continue;
        for(k=0;k<AW_AREALOOP_MIX && !(mix[k].sfx && mix[k].once==i+1);k++);
        if(k==AW_AREALOOP_MIX)once_src[i].used=0;
    }
    if(nreleasing)settle_releasing();   /* the released samples no channel plays any more: freed now */
}
static void paint_span(const sfxcache_t *sc,int pos,int left,int right,int offset,int n){
    int j;
    if(sc->width==1){
        const short *ls=snd_scaletable[left>>3],*rs=snd_scaletable[right>>3];   /* widened to int as added */
        const unsigned char *data=(const unsigned char *)sc->data+pos;
        portable_samplepair_t *out=paintbuffer+offset;
        for(j=0;j<n;j++){out[j].left+=ls[data[j]];out[j].right+=rs[data[j]];}
    }else{
        const signed short *data=(const signed short *)sc->data+pos;
        portable_samplepair_t *out=paintbuffer+offset;
        for(j=0;j<n;j++){out[j].left+=(data[j]*left)>>8;out[j].right+=(data[j]*right)>>8;}
    }
}
/* the area channels' samples into the paint buffer, looping at the sample's end (or its loop start); a one-shot plays
 * to its end once; the gain is the effects volume, as for the other sounds of the world (snd_mix.c) */
void AW_AreaLoopPaint(int start,int end){
    int i,any=0;double t0=0;
    if(end<=start)return;
    for(i=0;i<AW_AREALOOP_MIX && !any;i++)any=mix[i].sfx!=NULL;
    if(!any)return;     /* nothing mixed: no clock read either */
    t0=Sys_FloatTime();
    for(i=0;i<AW_AREALOOP_MIX;i++){
        mix_t *m=&mix[i];sfxcache_t *sc;int left,right,offset=0,count=end-start,n;float gain=effectsvolume.value;
        if(!m->sfx || m->ended)continue;
        if(!(gain>0))gain=0;
        if(gain>1)gain=1;
        left=(int)(m->left*gain*255);right=(int)(m->right*gain*255);
        if(left>255)left=255;
        if(right>255)right=255;
        if(left<0)left=0;
        if(right<0)right=0;
        if(!(sc=Cache_Check(&m->sfx->cache)) || sc->length<=0)continue;   /* never read from disk in the mixer */
        if(m->once){
            /* its time runs while it is mixed, heard or not, so a quiet one-shot still ends */
            if(m->pos<0)m->pos=0;
            n=sc->length-m->pos;
            if(n>count)n=count;
            if(n>0 && (left>0 || right>0))paint_span(sc,m->pos,left,right,0,n);
            if(n>0)m->pos+=n;
            if(m->pos>=sc->length)m->ended=1;
            if(left>0 || right>0){stats.mixes_painted++;painted_samples+=(unsigned long)(end-start);}
            continue;
        }
        if(left<=0 && right<=0)continue;
        while(count>0){
            if(m->pos<0 || m->pos>=sc->length)m->pos=sc->loopstart>=0 && sc->loopstart<sc->length?sc->loopstart:0;
            n=sc->length-m->pos;
            if(n>count)n=count;
            paint_span(sc,m->pos,left,right,offset,n);
            m->pos+=n;offset+=n;count-=n;
        }
        stats.mixes_painted++;painted_samples+=(unsigned long)(end-start);
    }
    paint_seconds+=Sys_FloatTime()-t0;
}
static void status(void){
    const aw_arealoop_stats_t *s=AW_AreaLoopStats();int i;
    Con_Printf("Area sounds %s (aw_area_sounds, saved): %d sources on this map (%d scripts' loops, %d lights), "
               "%d sounds mixed now (at most %d), %lu refused (table of %d)\n",area_sounds.value?"on":"off",
               s->sources,s->scripts,s->lights,s->heard,AW_AREALOOP_MIX,s->refused,AW_AREALOOP_SOURCES);
    Con_Printf("samples: %lu read at map changes, %lu read in play, %lu bytes in all; %lu freed at map changes "
               "(%lu bytes); session: %lu started, %lu stopped, peak %lu sources\n",s->preloaded,s->loads,
               s->load_bytes,s->freed,s->freed_bytes,s->started,s->stopped,s->peak_sources);
    /* the 2D sources (WEATHER-SOUNDS-MISSING-68: the weather's loops and its thunder) */
    Con_Printf("2D sources: %d loops sounding, %d one-shots playing; session: %lu one-shots played, %lu not played "
               "(louder sounds), %lu refused; %d samples held (%lu bytes)\n",s->flat,s->once,s->once_played,
               s->once_dropped,s->once_refused,s->held,s->held_bytes);
    /* ACTIVATOR-OWN-SOUND-SILENT-70: the animated objects' sound keys */
    Con_Printf("timed sounds (the animated objects' keys): %d on this map (table of %d); session: %lu played, %lu silent "
               "(the object gone, the sounds off, no slot)\n",s->pulses,AW_AREALOOP_PULSES,s->pulses_fired,
               s->pulses_silent);
    if(aw_arealoop_report)aw_arealoop_report();   /* REGION-AMBIENT-SOUNDS-SILENT-70: the region's sounds */
    /* the measured cost since the last dbg areasounds (then started again) */
    Con_Printf("cost: %lu frames, the choice %.1f ms in all (%.0f us a frame), the painting %.1f ms in all (%.0f us a "
               "frame, %lu channel samples)\n",update_frames,update_seconds*1000,
               update_frames?update_seconds*1e6/update_frames:0.0,paint_seconds*1000,
               update_frames?paint_seconds*1e6/update_frames:0.0,painted_samples);
    update_seconds=paint_seconds=0;update_frames=painted_samples=0;
    for(i=0;i<AW_AREALOOP_MIX;i++)if(mix[i].sfx){
        sfxcache_t *sc=Cache_Check(&mix[i].sfx->cache);
        Con_Printf("  %s: left %d right %d%s%s%s\n",mix[i].sfx->name,(int)(mix[i].left*255),(int)(mix[i].right*255),
                   mix[i].once?" (once)":"",sc?"":" (not in memory)",
                   mix[i].target_left<=0 && mix[i].target_right<=0?" (fading out)":"");
    }
}
/* dbg areasounds: on/off, or typed bare the other way (DBG-SUPERSPEED-62), then what plays; status: what plays alone */
static void command(void){
    const char *a=Cmd_Argc()>1?Cmd_Argv(1):"";
    if(!Q_strcasecmp((char *)a,"on") || !strcmp(a,"1") || !Q_strcasecmp((char *)a,"true"))Cvar_SetValue("aw_area_sounds",1);
    else if(!Q_strcasecmp((char *)a,"off") || !strcmp(a,"0") || !Q_strcasecmp((char *)a,"false"))Cvar_SetValue("aw_area_sounds",0);
    else if(!*a)Cvar_SetValue("aw_area_sounds",area_sounds.value?0:1);
    else if(Q_strcasecmp((char *)a,"status")){
        Con_Printf("dbg areasounds: on/off, no argument toggles (the area sounds: sound markers, the objects' loops, "
                   "the lights' own sounds, the animated objects' sounds and the regions' random sounds; default on, "
                   "saved); status: what plays and what it costs\n");return;}
    status();
}
/* the mixer's frame call: the time since the last one from the system clock (a frame's own time is not the mixer's);
 * the 2D sources' owner first (the weather, aw_weathersnd.c), inside the measured time */
static void frame_update(const vec3_t listener,const vec3_t right){
    static double last;double now=Sys_FloatTime();float dt=last>0 && now>last?(float)(now-last):0;
    last=now;
    if(aw_arealoop_before)aw_arealoop_before(dt);
    AW_AreaLoopUpdate(listener,right,dt);
    update_seconds+=Sys_FloatTime()-now;update_frames++;
}
void AW_AreaLoopInit(void){
    Cvar_RegisterVariable(&area_sounds);
    Cmd_AddCommand("aw_areasounds_cmd",command);
    S_AreaUpdateHook=frame_update;S_AreaSilenceHook=AW_AreaLoopSilence;
    S_AreaUsesHook=AW_AreaLoopUses;S_AreaPaintHook=AW_AreaLoopPaint;
}
