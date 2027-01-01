/* SPDX-License-Identifier: GPL-2.0-or-later
 * Exercise the real arena allocator/cache lookup. OLD_CACHE also runs the
 * unchanged four-pointer implementation as an output-equivalence control. */
#include <assert.h>
#include <stddef.h>
#include <time.h>
#include "quakedef.h"
#include "d_local.h"
#include "r_local.h"
int r_framecount=1,c_surf,d_lightstylevalue[256];
qboolean msg_suppress_1=true;
drawsurf_t r_drawsurf;
static texture_t textures[2];
static int animated;
static unsigned random_state=23129,draws;
static unsigned long long digest=1469598103934665603ULL;
static msurface_t *map_surfaces;
static mtexinfo_t texinfo;
static union {double alignment;byte data[32772];} arena;
static union {double alignment;byte data[2048*1024];} large;    /* the size the builds ship */
static byte *arena_at;
#ifdef RING_CACHE   /* the cache before SURFACE-CACHE-TOO-SMALL-SHIP-79 (bf58c0514e), the control: says what it does not meet */
qboolean d_roverwrapped;surfcache_t *d_initial_rover;
#define EXPECT(x) do{if(!(x))printf("  NOT MET line %d: %s\n",__LINE__,#x);}while(0)
#else
#define EXPECT(x) assert(x)
#endif
extern surfcache_t *sc_base;
extern int sc_size;
extern surfcache_t *D_SCAlloc(int width,int size);
void Sys_Error(char *fmt,...){va_list a;va_start(a,fmt);vfprintf(stderr,fmt,a);va_end(a);abort();}
void Con_Printf(char *fmt,...){(void)fmt;}
texture_t *R_TextureAnimation(texture_t *base){(void)base;return &textures[animated];}
static unsigned next_random(void){random_state=random_state*1664525U+1013904223U;return random_state;}
static int cache_mip(surfcache_t *c){
#ifdef OLD_CACHE
    int mip;for(mip=0;mip<MIPLEVELS;mip++)if(c->mipscale==1.0/(1<<mip))return mip;return -1;
#else
    return c->mip;
#endif
}
static byte pixel(msurface_t *s,int mip,int i){return (byte)((s-map_surfaces)*7+mip*17+i*3+animated*47+d_lightstylevalue[s->styles[0]]+(s->dlightframe==r_framecount?91:0));}
void R_DrawSurface(void){int i,n=r_drawsurf.surfwidth*r_drawsurf.surfheight;draws++;for(i=0;i<n;i++)r_drawsurf.surfdat[i]=pixel(r_drawsurf.surf,r_drawsurf.surfmip,i);}
static void validate(void)
{
    int i,mip,mask,count,blocks=0,total=0,owned=0,listed=0;surfcache_t *c;
    for(c=sc_base;c;c=c->next){assert(++blocks<1000);assert((byte *)c>=arena_at && (byte *)c<arena_at+sc_size);assert(c->size>0);total+=c->size;if(c->owner){assert(*c->owner==c);owned++;}}
    assert(total==sc_size);
    for(i=0;i<128;i++){
#ifdef OLD_CACHE
        for(mip=0;mip<MIPLEVELS;mip++){c=map_surfaces[i].cachespots[mip];if(c){assert(c->owner==&map_surfaces[i].cachespots[mip]);assert(cache_mip(c)==mip);listed++;}}
#else
        surfcache_t **owner=&map_surfaces[i].cachehead;mask=0;count=0;
        for(c=map_surfaces[i].cachehead;c;c=c->surface_next){
            assert(++count<=MIPLEVELS);assert(c->owner==owner);assert(*owner==c);
            mip=cache_mip(c);
            assert(mip<MIPLEVELS && !(mask&(1<<mip)));mask|=1<<mip;
            owner=&c->surface_next;listed++;
        }
#endif
    }
    assert(owned==listed);
}
/* the block of surface n at MIP, without drawing it; NULL when the cache holds none */
static surfcache_t *held(int n,int mip)
{
#ifdef OLD_CACHE
    return map_surfaces[n].cachespots[mip];
#else
    surfcache_t *c;for(c=map_surfaces[n].cachehead;c;c=c->surface_next)if(cache_mip(c)==mip)return c;
    return NULL;
#endif
}
static void sample(int n,int mip)
{
    int i,count=(map_surfaces[n].extents[0]>>mip)*(map_surfaces[n].extents[1]>>mip);surfcache_t *c=D_CacheSurface(&map_surfaces[n],mip);
    assert(cache_mip(c)==mip);assert(c->texture==&textures[animated]);
    for(i=0;i<count;i++){assert(c->data[i]==pixel(&map_surfaces[n],mip,i));digest^=c->data[i];digest*=1099511628211ULL;}
}
static void new_map(void)
{
    int i;D_FlushCaches();if(map_surfaces){validate();free(map_surfaces);}map_surfaces=calloc(128,sizeof(*map_surfaces));assert(map_surfaces);
    for(i=0;i<128;i++){map_surfaces[i].texinfo=&texinfo;map_surfaces[i].extents[0]=map_surfaces[i].extents[1]=32;map_surfaces[i].styles[0]=i%16;map_surfaces[i].styles[1]=map_surfaces[i].styles[2]=map_surfaces[i].styles[3]=255;}
}
#ifndef OLD_CACHE
/* SURFACE-CACHE-TOO-SMALL-SHIP-79: n surfaces in the same order in every frame, the camera still; the most painted in
 * one of the last eight frames, and the number of frames until nothing was painted (-1: never). */
static int still_view(int first,int n,int mixed,int *settled)
{
    int f,i,most=0;unsigned before=0;*settled=-1;
    for(f=0;f<16;f++){
        r_framecount++;r_cache_thrash=false;before=draws;
        for(i=0;i<n;i++)sample(first+i,mixed && i%3==0?1:0);
        validate();if(draws==before && *settled<0)*settled=f;
        if(f>=8 && (int)(draws-before)>most)most=(int)(draws-before);
    }
    return most;
}
/* A view that fits, while the free room lies in two pieces, each too small for one of its surfaces: X is drawn once and
 * leaves, then A and B take the newest block from each other. BEFORE: surfaces drawn in every frame ahead of them. */
static void in_pieces(int before)
{
    int f,i,last[24],need=0;unsigned at;
    new_map();animated=0;r_framecount+=10;
    for(i=0;i<before;i++)map_surfaces[10+i].extents[0]=map_surfaces[10+i].extents[1]=256;
    if(before){map_surfaces[9+before].extents[0]=128;map_surfaces[9+before].extents[1]=240;}
    map_surfaces[1].extents[0]=map_surfaces[1].extents[1]=64;                                   /* X */
    map_surfaces[2].extents[0]=map_surfaces[2].extents[1]=128;                                  /* A */
    map_surfaces[3].extents[0]=128;map_surfaces[3].extents[1]=96;                               /* B */
    for(i=0;i<before+2;i++){msurface_t *s=i<before?&map_surfaces[10+i]:&map_surfaces[2+i-before];
        need+=(int)((offsetof(surfcache_t,data)+s->extents[0]*s->extents[1]+3)&~3);}
    assert(need<=sc_size);
    for(f=0;f<24;f++){
        r_framecount++;r_cache_thrash=false;at=draws;
        for(i=0;i<before;i++)sample(10+i,0);
        if(!f)sample(1,0);else{sample(2,0);sample(3,0);}
        validate();last[f]=(int)(draws-at);
    }
    printf("PIECES %d of %d bytes, painted per frame:",need,sc_size);for(f=0;f<24;f++)printf(" %d",last[f]);printf("\n");
    for(f=11;f<24;f++)EXPECT(last[f]==0);
    EXPECT(!r_cache_thrash);
}
/* N surfaces from FIRST, each SHAPE {width, height, mip}, in the same order in every frame, with surface AGAIN asked for
 * once more at the end (-1: none): the last frame that painted anything, and what each of the first 24 painted. */
static int shapes(const char *name,int first,int n,int shape[][3],int again)
{
    int f,i,need=0,last=-1;unsigned at;
    for(i=0;i<n;i++){map_surfaces[first+i].extents[0]=shape[i][0]<<shape[i][2];map_surfaces[first+i].extents[1]=shape[i][1]<<shape[i][2];
        need+=(int)((offsetof(surfcache_t,data)+shape[i][0]*shape[i][1]+3)&~3);}
    assert(need<=sc_size);
    printf("STILL %s, %d of %d bytes, painted per frame:",name,need,sc_size);
    for(f=0;f<24;f++){
        r_framecount++;r_cache_thrash=false;at=draws;
        for(i=0;i<n;i++)sample(first+i,shape[i][2]);
        if(again>=0)sample(first+again,shape[again][2]);
        validate();printf(" %d",(int)(draws-at));if(draws!=at)last=f;
    }
    printf("\n");return last;
}
/* The reviewer's cases: what the last block leaves must not vanish in it (a), a surface asked for twice in one view (b),
 * and two surfaces that take turns in the last place of a full cache (c). BIG: the cache the builds ship. */
static void corners(int big)
{
    static int tail[40][3],turn[40][3];int i,n=0,f,most=0;unsigned at;
    int ab[3][3]={{128,128,0},{128,96,0},{64,64,0}};
    new_map();animated=0;r_framecount+=10;
    if(big){for(i=0;i<31;i++){tail[n][0]=tail[n][1]=256;n++;}tail[n][0]=256;tail[n][1]=240;n++;tail[n][0]=16;tail[n][1]=offsetof(surfcache_t,data)>70?64:112;n++;}
    else{tail[n][0]=128;tail[n][1]=240;n++;tail[n][0]=32;tail[n][1]=48;n++;}
    for(i=0;i<2;i++){tail[n][0]=12;tail[n][1]=8;tail[n][2]=2;n++;}
    i=shapes("a full cache with two small surfaces last",0,n,tail,-1);EXPECT(i<=9);EXPECT(!r_cache_thrash);
    if(!big){
        new_map();r_framecount+=10;r_framecount++;map_surfaces[1].extents[0]=map_surfaces[1].extents[1]=64;sample(1,0);
        i=shapes("one surface asked for twice",2,2,ab,0);EXPECT(i<=9);EXPECT(!r_cache_thrash);
    }
    /* (c) one place too few for the two of them, in turns: one is painted in each frame, never the whole view */
    new_map();r_framecount+=10;n=big?30:6;
    for(i=0;i<n+2;i++){int side=big?256:64;map_surfaces[i].extents[0]=map_surfaces[i].extents[1]=side;turn[i][0]=side;}
    if(!big)map_surfaces[n-1].extents[1]=64;
    for(f=0;f<40;f++){
        r_framecount++;at=draws;
        for(i=0;i<n;i++)sample(i,0);
        sample(n+(f&1),0);
        validate();if(f>=8 && (int)(draws-at)>most)most=(int)(draws-at);
    }
    printf("TURNS %d surfaces and two in turns: at most %d painted in a frame\n",n,most);EXPECT(most<=2);
    /* a new map in the same frame: nothing of the old one is counted or kept */
    new_map();at=draws;sample(0,0);sample(0,0);assert(draws==at+1);validate();
}
/* Any view that fits comes to rest, whatever lay in the cache: 400 views of random sizes, filled to the last surface that
 * fits, after a random draw of them and of eight others. The frames it took, at most. */
static void any_view(void)
{
    static int shape[128][3];int v,n,need,size,f,i,k,last,worst=0,never=0;unsigned at;
    for(v=0;v<400;v++){
        new_map();animated=0;
        for(n=0,need=0,f=0;n<120 && f<60;f++){
            shape[n][2]=(next_random()>>20)%3;shape[n][0]=8<<((next_random()>>20)%4);shape[n][1]=8*(1+(next_random()>>20)%12);
            size=(int)((offsetof(surfcache_t,data)+shape[n][0]*shape[n][1]+3)&~3);
            if(need+size<=sc_size){need+=size;n++;}
        }
        for(i=120;i<128;i++){shape[i][2]=0;shape[i][0]=32<<((next_random()>>20)%3);shape[i][1]=32<<((next_random()>>20)%3);}
        for(i=0;i<128;i++)if(i<n || i>=120){map_surfaces[i].extents[0]=shape[i][0]<<shape[i][2];map_surfaces[i].extents[1]=shape[i][1]<<shape[i][2];}
        for(k=(next_random()>>20)%40;k>0;k--){
            i=(next_random()>>20)&1?120+(next_random()>>20)%8:(next_random()>>20)%n;
            if(!((next_random()>>20)%5))r_framecount++;
            sample(i,shape[i][2]);
        }
        validate();last=-1;
        for(f=0;f<24;f++){
            r_framecount++;r_cache_thrash=false;at=draws;
            for(i=0;i<n;i++)sample(i,shape[i][2]);
            validate();if(draws!=at)last=f;
        }
        if(last>=20)never++;else if(last>worst)worst=last;
    }
    printf("ANY 400 random views that fit: %d never come to rest, the others after frame %d at the latest\n",never,worst);
    EXPECT(never==0);EXPECT(worst<=10);
}
static void views(void)
{
    int fit,n,settled,painted;
    new_map();animated=0;r_framecount+=10;
    for(fit=0;fit<128;fit++){r_framecount++;r_cache_thrash=false;sample(fit,0);}   /* only the counter moves */
    fit=(sc_size)/(int)((1024+offsetof(surfcache_t,data)+3)&~3);assert(fit>20 && fit<60);
    /* a view that fits is painted once, whatever lay in the cache before */
    EXPECT(still_view(0,fit-2,0,&settled)==0);EXPECT(settled>=1 && settled<=3);assert(!r_cache_thrash);
    /* another view that fits takes the cache over */
    EXPECT(still_view(64,fit-2,0,&settled)==0);EXPECT(settled>=1 && settled<=3);assert(!r_cache_thrash);
    /* one to six surfaces too many: the ring painted every one of them in every frame */
    for(n=fit+1;n<=fit+6;n++){
        painted=still_view(0,n,0,&settled);EXPECT(settled<0);EXPECT(r_cache_thrash);
        printf("VIEW %d of %d places: %d painted in each frame\n",n,fit,painted);EXPECT(painted<=(n-fit)+3);
    }
    /* blocks of two sizes, a tenth too much */
    painted=still_view(0,fit*3/2,1,&settled);printf("VIEW mixed sizes: %d of %d painted in each frame\n",painted,fit*3/2);
    EXPECT(painted<fit*3/4);
    /* and back to a view that fits */
    EXPECT(still_view(70,fit-3,0,&settled)==0);EXPECT(settled>=1 && settled<=4);assert(!r_cache_thrash);
}
#endif
int main(int argc,char **argv)
{
    int i,j,n,mip;unsigned before,histogram[5]={0};clock_t start;double elapsed;
    arena_at=arena.data;D_InitCaches(arena.data,sizeof(arena.data));new_map();for(i=0;i<256;i++)d_lightstylevalue[i]=256;
    /* All four mip levels coexist, repeated requests are true hits. */
    for(i=0;i<4;i++)sample(0,i);before=draws;for(j=0;j<10;j++)for(i=0;i<4;i++)sample(0,i);assert(draws==before);validate();
    /* Lighting and animated textures reuse the block but invalidate pixels. */
    animated=1;sample(0,2);assert(draws==before+1);d_lightstylevalue[0]++;sample(0,2);assert(draws==before+2);
    map_surfaces[0].dlightframe=r_framecount;sample(0,2);sample(0,2);assert(draws==before+4);r_framecount++;sample(0,2);assert(draws==before+5);sample(0,2);assert(draws==before+5);validate();
    /* Force eviction of middle, head and tail mips and adjacent coalescing. */
    for(i=0;i<4;i++){
        surfcache_t *victim;
        for(j=0;j<4;j++)sample(0,j);
        r_framecount+=3;                        /* out of view: a block in use is passed over */
        victim=held(0,i);assert(victim);sc_rover=victim;assert(D_SCAlloc(32,1024)==victim);assert(!held(0,i));validate();
        before=draws;sample(0,i);assert(draws==before+1);validate();
    }
    sc_rover=sc_base;D_SCAlloc(0,16384);validate();
    for(i=0;i<24000;i++){
        unsigned r=next_random();n=(r>>8)%128;mip=(r>>20)%4;
        if(i%43==0)animated^=1;
        if(i%67==0)d_lightstylevalue[(r>>16)%16]++;
        if(i%17==0)r_framecount++;
        if(i%13==0)map_surfaces[n].dlightframe=r_framecount;
        sample(n,mip);validate();
        if(i%239==0){D_SCAlloc(0,16384);validate();}
        if(i%997==0){D_FlushCaches();validate();}
        if(i%4001==0)new_map();
    }
    printf("OUTPUT %016llx\n",digest);
#ifndef OLD_CACHE
    views();
    in_pieces(0);corners(0);any_view();
    /* the same on 2 MiB, behind 31 large surfaces and one of 128 x 240: 99.8 % of the cache */
    new_map();arena_at=large.data;D_InitCaches(large.data,sizeof(large.data));in_pieces(32);corners(1);
    new_map();arena_at=arena.data;D_InitCaches(arena.data,sizeof(arena.data));
#endif
    new_map();animated=0;for(i=0;i<4;i++)sample(0,i);before=draws;
    for(i=0;i<4;i++){
        surfcache_t *c;int probes=0;mip=i&3;
#ifdef OLD_CACHE
        probes=1;
#else
        for(c=map_surfaces[0].cachehead;c;c=c->surface_next){probes++;if(cache_mip(c)==mip)break;}
#endif
        histogram[probes]+=1000000;
    }
    start=clock();
    for(i=0;i<4000000;i++){
        surfcache_t *c;mip=i&3;c=D_CacheSurface(&map_surfaces[0],mip);assert(c->data[0]==pixel(&map_surfaces[0],mip,0));
    }
    elapsed=(double)(clock()-start)/CLOCKS_PER_SEC;assert(draws==before);
    printf("LOOKUP host_seconds=%.6f probes=%u,%u,%u,%u,%u calls=4000000\n",elapsed,histogram[0],histogram[1],histogram[2],histogram[3],histogram[4]);
    D_FlushCaches();validate();free(map_surfaces);map_surfaces=NULL;
    /* Flushing an already empty arena after map storage is gone is safe. */
    D_FlushCaches();D_SCAlloc(0,16384);D_FlushCaches();
    puts("PASS four mips, hits, animation, styles, dynamic lights, head/middle/tail eviction, coalescing, wrap, flush and seven map lifetimes");return 0;
}
