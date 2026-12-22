/* SPDX-License-Identifier: GPL-2.0-or-later
 * MODEL-CACHE-LRU-PROMOTED-BY-UNSEEN-ACTORS-75: the real hunk and LRU cache (zone.c). Synthetic sizes only.
 * Cache_Resident at aw_cache_peek 1 tells whether a block is in memory and changes nothing: the LRU's order stays as it
 * was, and a block not in memory is NULL with nothing allocated. At 0 it is Cache_Check, the same LRU order call for
 * call. Then a frame as the engine runs it: the send looks at every actor's model (aw_animkit.c AW_AnimPickPreSend:
 * Cache_Resident, then at 0 table_of's Mod_Extradata, a second Cache_Check), then the view draws its four (the renderer's
 * Mod_Extradata: Cache_Check, read from the file when absent). Twelve actors nobody sees and five the view needs, two
 * views taking turns, a cache of sixteen: at 0 the unseen actors stay ahead of the models drawn a frame ago and the view
 * reads its own models again every frame; at 1 one read, then none. With seventeen models all drawn, neither setting
 * makes room that is not there. */
#include <assert.h>
#include "../engine/aga/src/zone.c"
/* Diagnostic logs (aw_log.c); without a bound switch they are written live. */
#include "../engine/aga/src/aw_log.c"
static union {long double align;byte bytes[1<<20];} arena;
void Q_memset(void *p,int c,int n){memset(p,c,n);}
void Q_memcpy(void *d,void *s,int n){memcpy(d,s,n);}
void Q_strncpy(char *d,char *s,int n){strncpy(d,s,n);}
void Q_strcpy(char *d,char *s){strcpy(d,s);}
void Con_Printf(char *fmt,...){(void)fmt;}
void Cmd_AddCommand(char *name,xcommand_t fn){(void)name;(void)fn;}
void Sys_Error(char *fmt,...){va_list a;va_start(a,fmt);vfprintf(stderr,fmt,a);va_end(a);fputc('\n',stderr);assert(0 && "Sys_Error");}
#define BLOCK 4096          /* one model's block, header included */
#define SLOTS 16            /* the cache holds this many */
#define USERS 24
static cache_user_t users[USERS];
static int reads;
static void reset(void){
    memset(arena.bytes,0,sizeof arena.bytes);hunk_base=arena.bytes;hunk_size=SLOTS*BLOCK;
    hunk_low_used=hunk_high_used=0;hunk_tempactive=false;hunk_tempmark=0;mainzone=NULL;
    memset(&cache_head,0,sizeof cache_head);Cache_Init();
    aw_cache_bytes=aw_cache_peak=0;aw_cache_pinned_bytes=0;aw_cache_preserve_free=0;AW_HeapAuditBegin();
    memset(users,0,sizeof users);reads=0;
}
/* a model read from its file into the cache (the loaders' Cache_Alloc), its first byte its number */
static void load(int u){
    byte *p=Cache_Alloc(&users[u],BLOCK-(int)sizeof(cache_system_t),"model");
    p[0]=(byte)u;reads++;
}
/* the LRU list from its head (most recent) to its tail, as user numbers; returns the count */
static int order(int *out){
    cache_system_t *cs;int n=0;
    for(cs=cache_head.lru_next;cs!=&cache_head;cs=cs->lru_next){assert(n<USERS);out[n++]=(int)(cs->user-users);}
    return n;
}
static int same(const int *a,int na,const int *b,int nb){return na==nb && !memcmp(a,b,sizeof(int)*(size_t)na);}
/* the send's look at actor U's model, as AW_AnimPickPreSend makes it */
static void send_look(int u){
    if(!Cache_Resident(&users[u]))return;          /* not in memory: skipped, nothing loaded */
    if(aw_cache_peek.value<=0)(void)Cache_Check(&users[u]);   /* 0: table_of's Mod_Extradata, a hit */
    else assert(users[u].data && ((byte *)users[u].data)[0]==(byte)u);   /* 1: the header read at once */
}
/* the view drawing model U (the renderer's Mod_Extradata) */
static void draw(int u){if(!Cache_Check(&users[u]))load(u);}
/* F0..F4 = users 0..4 (the view's), I0..I11 = users 5..16 (behind a wall); the send looks at them in that order */
static int frames_reads(float peek,int frames,int every){
    static const int views[2][4]={{0,1,2,3},{4,1,2,3}};
    int f,i,u,before;
    reset();aw_cache_peek.value=peek;
    for(u=5;u<17;u++)load(u);                       /* the residents came in first */
    for(u=0;u<4;u++)load(u);                        /* the cache is full: F4 is not in memory yet */
    for(u=0;u<USERS;u++)if(users[u].data)assert(((byte *)users[u].data)[0]==(byte)u);
    before=reads;
    for(f=0;f<frames;f++){
        for(u=0;u<17;u++)send_look(u);
        if(every)for(u=0;u<17;u++)draw(u);          /* all seventeen drawn: more than the cache holds */
        else for(i=0;i<4;i++)draw(views[f&1][i]);
    }
    return reads-before;
}
int main(void){
    int a[USERS],b[USERS],na,nb,u,bytes,i;
    static const int sequence[]={3,1,4,1,5,0,2,5};
    cache_user_t none={0};
    assert(aw_cache_peek.value==0 && !strcmp(aw_cache_peek.string,"1") && aw_cache_peek.archive);   /* saved, 1 */
    /* 1: whether it is in memory, nothing moved */
    reset();aw_cache_peek.value=1;
    for(u=0;u<6;u++)load(u);
    na=order(a);
    for(i=0;i<(int)(sizeof sequence/sizeof sequence[0]);i++)assert(Cache_Resident(&users[sequence[i]])==users[sequence[i]].data);
    nb=order(b);assert(na==6 && same(a,na,b,nb));
    Cache_Pin(&users[2],1);na=order(a);               /* a kept block is in no LRU list: still found */
    assert(Cache_Resident(&users[2])==users[2].data);nb=order(b);assert(same(a,na,b,nb));
    Cache_Pin(&users[2],0);
    bytes=aw_cache_bytes;i=reads;na=order(a);
    assert(!Cache_Resident(&none) && !none.data);      /* not in memory: NULL, nothing allocated or moved */
    nb=order(b);assert(aw_cache_bytes==bytes && reads==i && same(a,na,b,nb));
    /* 0: Cache_Check itself, the same order call for call */
    reset();aw_cache_peek.value=0;
    for(u=0;u<6;u++)load(u);
    for(i=0;i<(int)(sizeof sequence/sizeof sequence[0]);i++)assert(Cache_Resident(&users[sequence[i]])==users[sequence[i]].data);
    na=order(a);assert(a[0]==5 && a[1]==2 && a[2]==0);   /* the last ones asked are the newest */
    reset();
    for(u=0;u<6;u++)load(u);
    for(i=0;i<(int)(sizeof sequence/sizeof sequence[0]);i++)assert(Cache_Check(&users[sequence[i]])==users[sequence[i]].data);
    nb=order(b);assert(same(a,na,b,nb));
    assert(!Cache_Resident(&none) && reads==6);
    /* the frames: two views taking turns, twelve unseen actors */
    {
        int at0=frames_reads(0,120,0),at1=frames_reads(1,120,0);
        int all0=frames_reads(0,40,1),all1=frames_reads(1,40,1);
        printf("two views, 120 frames: %d reads at aw_cache_peek 0, %d at 1; seventeen drawn, 40 frames: %d at 0, %d at 1\n",
               at0,at1,all0,all1);
        assert(at1==1);                 /* F4 once: the oldest unseen actor's model makes room */
        assert(at0>=120);               /* at 0 the view reads its own models again every frame */
        /* seventeen in sixteen: from the first frame's first miss on, every draw a read, either way */
        assert(all0>=39*17 && all1>=39*17 && all0==all1);
    }
    aw_cache_peek.value=1;
    return 0;
}
