/* SPDX-License-Identifier: GPL-2.0-or-later
 * The 8-bit mix's scale table at 16 bits (snd_mix.c snd_scaletable, ENGINE-STATIC-BUFFER-AUDIT-75), run with the
 * real mixer (snd_mix.c; tests/test_sound_scaletable.py builds it):
 *   table  every one of the 8,192 entries equals the sample byte times the volume step times 8, read as the 16-bit
 *          entries sound.h declares (a 32-bit table read this way gives other values: the check fails on it);
 *   paint  SND_PaintChannelFrom8 adds exactly those values, as int, for every byte at every volume step, four
 *          channels summed past the 16-bit range;
 *   mix    S_PaintChannels and the output transfer for eight channels (all 32 steps on both sides, a looping sample,
 *          a saturated round of eight full channels of the lowest and of the highest byte): it prints a hash of the
 *          output buffer per round and format, which the test compares with the hashes the 32-bit table gave. */
#include "quakedef.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern short snd_scaletable[32][256];
extern portable_samplepair_t paintbuffer[];
void SND_PaintChannelFrom8(channel_t *ch,sfxcache_t *sc,int count);
void S_PaintChannels(int endtime);

/* what snd_dma.c owns (not linked here) */
channel_t channels[MAX_CHANNELS];int total_channels;int paintedtime,soundtime,sound_started=1;
volatile dma_t *shm;
cvar_t volume={"volume","1",true,false,1};
/* no second copy of the prepared sound (snd_prompt.h): every sound goes into the one mix, as with its switch off */
signed char *snd_bed;int snd_bed_from=0x7fffffff;
struct {void *sfx;int rest[8];} prompt_voices[1];
qboolean S_PromptMixed(channel_t *ch,int time,int end){(void)ch;(void)time;(void)end;assert(0);return false;}
cvar_t effectsvolume={"effectsvolume","1",true,false,1},dialoguevolume={"dialoguevolume","1",true,false,1};
qboolean aw_loading_music;
#ifdef AMIGA
#include <exec/memory.h>   /* the test's stand-in: ULONG, AllocMem, FreeMem */
int using_ahi;
void *AllocMem(ULONG bytes,ULONG flags){(void)flags;return malloc(bytes);}
void FreeMem(void *p,ULONG bytes){(void)bytes;free(p);}
#endif
/* the movie and the music are off: the channels alone reach the paint buffer */
int AW_MovieDebugActive(void){return 0;}
int AW_MovieActive(void){return 0;}
void AW_MoviePaint(portable_samplepair_t *p,int n,int start){(void)p;(void)n;(void)start;assert(0);}
void AW_MusicPaint(portable_samplepair_t *p,int n){(void)p;(void)n;}
void Q_memset(void *p,int value,int n){memset(p,value,n);}

#define SAMPLE 4096
static struct {sfxcache_t head;byte room[SAMPLE];} store;   /* the samples run on past the header's data field */
#define DATA ((byte *)store.head.data)
static sfx_t effect;
sfxcache_t *S_LoadSound(sfx_t *s){assert(s==&effect);return &store.head;}

static unsigned long long fnv(const unsigned char *p,size_t n){
    unsigned long long h=1469598103934665603ULL;size_t i;
    for(i=0;i<n;i++){h^=p[i];h*=1099511628211ULL;}
    return h;
}
static int expected(int byte,int vol){return ((signed char)byte)*(vol>>3)*8;}

static int check_table(void){
    int i,j,bad=0;
    SND_InitScaletable();
    for(i=0;i<32;i++)for(j=0;j<256;j++){
        int want=((signed char)j)*i*8;
        assert(want>=-32768 && want<=32767);   /* every entry fits a signed 16-bit word */
        if(snd_scaletable[i][j]!=want){if(bad<5)printf("entry [%d][%d] is %d, not %d\n",i,j,snd_scaletable[i][j],want);bad++;}
    }
    printf("table: %d of 8192 entries differ; lowest %d, highest %d\n",bad,snd_scaletable[31][128],snd_scaletable[31][127]);
    return bad==0;
}

static int check_paint(void){
    static int want_left[256],want_right[256];
    int v,k,c,bad=0;channel_t ch;
    SND_InitScaletable();
    store.head.width=1;store.head.length=256;store.head.loopstart=-1;store.head.stereo=0;store.head.speed=11025;
    for(k=0;k<256;k++)DATA[k]=(byte)k;
    for(v=0;v<32;v++){
        memset(paintbuffer,0,256*sizeof(portable_samplepair_t));
        memset(want_left,0,sizeof want_left);memset(want_right,0,sizeof want_right);
        for(c=0;c<4;c++){   /* four channels summed: the sums leave the 16-bit range */
            memset(&ch,0,sizeof ch);
            ch.leftvol=v*8+((v+c)&7);ch.rightvol=255-ch.leftvol;
            if(c==3){ch.leftvol=255;ch.rightvol=v*8;}
            for(k=0;k<256;k++){want_left[k]+=expected(k,ch.leftvol);want_right[k]+=expected(k,ch.rightvol);}
            SND_PaintChannelFrom8(&ch,&store.head,256);
            assert(ch.pos==256);
        }
        for(k=0;k<256;k++)
            if(paintbuffer[k].left!=want_left[k] || paintbuffer[k].right!=want_right[k]){
                if(bad<5)printf("step %d byte %d: painted %d/%d, want %d/%d\n",v,k,paintbuffer[k].left,paintbuffer[k].right,
                                want_left[k],want_right[k]);
                bad++;
            }
    }
    printf("paint: %d of 8192 sums differ\n",bad);
    return bad==0;
}

/* one round: eight channels of one sample through S_PaintChannels and the transfer into a fresh output buffer */
static void mix_round(const char *label,int round,int bits,int out_channels,int ahi){
    static int words[4096];   /* the output ring, word aligned (the transfers store whole longwords) */
    byte *buffer=(byte *)words;dma_t dma;int c,k;
    memset(&dma,0,sizeof dma);dma.channels=out_channels;dma.samplebits=bits;dma.speed=11025;
    dma.samples=(int)(sizeof words/(bits/8));dma.buffer=buffer;shm=&dma;
#ifdef AMIGA
    using_ahi=ahi;
#else
    (void)ahi;
#endif
    memset(buffer,0x55,sizeof words);
    SND_InitScaletable();
    store.head.width=1;store.head.length=SAMPLE;store.head.loopstart=round==1?SAMPLE/2:-1;store.head.stereo=0;
    store.head.speed=11025;
    for(k=0;k<SAMPLE;k++)DATA[k]=(byte)(round<2?(k*37+(k>>8))&255:(round==2?0x80:0x7f));
    memset(channels,0,sizeof channels);total_channels=8;paintedtime=1000;
    strcpy(effect.name,"misc/round.wav");
    for(c=0;c<8;c++){
        channels[c].sfx=&effect;channels[c].pos=c*61;channels[c].end=paintedtime+SAMPLE-channels[c].pos;
        if(round<2){channels[c].leftvol=(round*16+c)*8+(c&7);channels[c].rightvol=(round*16+8+c)*8+(7-(c&7));}
        else channels[c].leftvol=channels[c].rightvol=255;
    }
    S_PaintChannels(paintedtime+6000);   /* past every channel's end: the stops and round 1's loop are painted */
    printf("hash %s %016llx\n",label,fnv(buffer,sizeof words));
}

int main(int argc,char **argv){
    assert(argc==2);
    if(!strcmp(argv[1],"table"))return check_table()?0:1;
    if(!strcmp(argv[1],"paint"))return check_paint()?0:1;
    if(!strcmp(argv[1],"mix")){
        int round;char label[64];
        for(round=0;round<4;round++){
#ifdef AMIGA
            sprintf(label,"amiga-ahi16-r%d",round);mix_round(label,round,16,2,1);
            sprintf(label,"amiga-paula8-r%d",round);mix_round(label,round,8,2,0);
#else
            sprintf(label,"s16-r%d",round);mix_round(label,round,16,2,0);
            sprintf(label,"u8-r%d",round);mix_round(label,round,8,2,0);
            sprintf(label,"mono16-r%d",round);mix_round(label,round,16,1,0);
#endif
        }
        return 0;
    }
    return 2;
}
