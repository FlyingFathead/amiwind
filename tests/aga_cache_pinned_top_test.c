/* SPDX-License-Identifier: GPL-2.0-or-later
 * FIGHT-FRAMES-REOPEN-MODELS-74: the real hunk and LRU cache (zone.c) with kept (pinned) blocks. Synthetic sizes only.
 * An area's models that fit the cache in all are each read once and stay while they are drawn, frame after frame, with
 * the player's kept parts pinned beside them: a pinned block never splits the room the LRU gives them. */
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
/* a request that makes a block of exactly BLOCK bytes (header included; BLOCK a multiple of 16) */
static int request(int block){assert(block%16==0);return block-(int)sizeof(cache_system_t);}
static int block_size(cache_user_t *c){return ((cache_system_t *)c->data-1)->size;}
static int pinned(cache_user_t *c){return CACHE_PINNED((cache_system_t *)c->data-1);}
static byte *region_top(void){return hunk_base+hunk_size-hunk_high_used;}
/* a model read from its file: the block filled with its own bytes (SEED), as a decoded model is */
static int opens;
static void load(cache_user_t *c,int block,const char *name,int seed){
    byte *p;int i,n=request(block);
    p=Cache_Alloc(c,n,(char *)name);opens++;
    for(i=0;i<n;i++)p[i]=(byte)(seed+i*7);
}
static int intact(cache_user_t *c,int block,int seed){
    const byte *p=c->data;int i,n=request(block);
    if(!p)return 0;
    for(i=0;i<n;i++)if(p[i]!=(byte)(seed+i*7))return 0;
    return 1;
}
static void reset(int size){
    memset(arena.bytes,0,sizeof arena.bytes);hunk_base=arena.bytes;hunk_size=size;
    hunk_low_used=hunk_high_used=0;hunk_tempactive=false;hunk_tempmark=0;mainzone=NULL;
    memset(&cache_head,0,sizeof cache_head);Cache_Init();
    aw_cache_bytes=aw_cache_peak=0;aw_cache_pinned_bytes=0;aw_cache_preserve_free=0;AW_HeapAuditBegin();opens=0;
}
/* The arrival: the previous area's models fill the cache, the player's two kept parts loaded between them and pinned
 * (the body and the arms assembled while the player walked there). The new area draws three actors every frame: 300 KB
 * of them beside 40 KB kept, in a 390 KB cache. Pinned where they loaded, the two parts split the cache into pieces of
 * 150, 150 and 50 KB, so the third actor never had room: the LRU evicted the one drawn first, and every frame read every
 * actor from its file again. Kept at the top, they leave the LRU 350 KB in one piece: each actor is read once. */
static void arrival(void){
    cache_user_t stale[3]={{0}},part[2]={{0}},actor[3]={{0}};int frame,i,actor_opens[3]={0,0,0};
    reset(390000);
    load(&stale[0],150000,"previous1",1);
    load(&part[0],20000,"arm",11);Cache_Pin(&part[0],1);
    load(&stale[1],150000,"previous2",2);
    load(&part[1],20000,"hand",12);Cache_Pin(&part[1],1);
    load(&stale[2],50000,"previous3",3);
    assert(aw_cache_pinned_bytes==40000 && pinned(&part[0]) && pinned(&part[1]));
    assert(intact(&part[0],20000,11) && intact(&part[1],20000,12));
    for(frame=0;frame<10;frame++){
        for(i=0;i<3;i++){
            static const char *names[3]={"actor1","actor2","actor3"};
            if(!Cache_Check(&actor[i])){load(&actor[i],100000,names[i],21+i);actor_opens[i]++;}
            assert(intact(&actor[i],100000,21+i));
        }
        /* the player's parts drawn too: still there, never read again */
        assert(Cache_Check(&part[0]) && Cache_Check(&part[1]) && pinned(&part[0]) && pinned(&part[1]));
    }
    printf("arrival: actor reads %d %d %d over 10 frames, evictions %lu, moves %lu, pinned %lu\n",
           actor_opens[0],actor_opens[1],actor_opens[2],aw_cache_evictions,aw_cache_moves,aw_cache_pinned_bytes);
    fflush(stdout);
    for(i=0;i<3;i++)assert(actor_opens[i]==1);   /* asked for ten times, read from its file once */
    /* the kept parts at the top end, one after the other */
    assert((byte *)part[0].data-sizeof(cache_system_t)+20000==region_top());
    assert((byte *)part[1].data-sizeof(cache_system_t)+20000==(byte *)part[0].data-sizeof(cache_system_t));
    assert(intact(&part[0],20000,11) && intact(&part[1],20000,12) && aw_cache_pinned_bytes==40000);
    assert(!stale[0].data && !stale[1].data);   /* the previous area's models gave the room (the third still fits) */
    assert(aw_cache_evictions==2);              /* and nothing drawn was ever evicted */
    Cache_Flush();assert(!aw_cache_pinned_bytes && !part[0].data && !part[1].data);
}
/* A block pinned with no room above it stays where it is (its pointer unchanged); unpinned it is the LRU's again. */
static void pinned_without_room(void){
    cache_user_t low={0},part={0},high={0};void *at;
    reset(200000);
    load(&low,80000,"low",1);load(&part,40000,"part",2);load(&high,80000,"high",3);
    at=part.data;Cache_Pin(&part,1);
    assert(part.data==at && pinned(&part) && aw_cache_pinned_bytes==40000 && intact(&part,40000,2));
    Cache_Pin(&part,0);assert(part.data==at && !pinned(&part) && !aw_cache_pinned_bytes);
    Cache_Flush();
}
/* The hunk's low side grows over a pinned block (a map load, a file read into the hunk): the block goes to the top end
 * (before, to the lowest place that held it, into the LRU's room). */
static void low_side_grows(void){
    cache_user_t low={0},part={0},high={0};
    reset(400000);
    load(&low,60000,"low",1);load(&part,40000,"part",2);load(&high,300000,"high",3);
    Cache_Pin(&part,1);   /* no room above it: it stays at 60000 */
    assert((byte *)part.data-sizeof(cache_system_t)==hunk_base+60000);
    Cache_Free(&high);    /* the LRU gives that room back */
    Hunk_AllocName(120000-(int)sizeof(hunk_t),"map");   /* the low side over both low blocks */
    assert(hunk_low_used==120000);
    assert(part.data && pinned(&part) && intact(&part,40000,2) && aw_cache_pinned_bytes==40000);
    assert((byte *)part.data-sizeof(cache_system_t)+40000==region_top());
    Cache_Flush();
}
/* The hunk's high side grows over the pinned blocks at the top end (a temporary file read): they move under the new
 * high mark, still pinned and whole, never into the room the high side takes. */
static void high_side_grows(void){
    cache_user_t low={0},part={0};int mark;
    reset(400000);
    load(&low,100000,"low",1);load(&part,40000,"part",2);Cache_Pin(&part,1);
    assert((byte *)part.data-sizeof(cache_system_t)+40000==region_top());
    mark=Hunk_HighMark();
    Hunk_HighAllocName(30000,"temp");
    assert(part.data && pinned(&part) && intact(&part,40000,2) && aw_cache_pinned_bytes==40000);
    assert((byte *)part.data-sizeof(cache_system_t)+40000<=region_top());
    assert((byte *)part.data-sizeof(cache_system_t)>=(byte *)low.data-sizeof(cache_system_t)+100000);
    Hunk_FreeToHighMark(mark);
    Cache_Flush();
}
int main(void){
    arrival();pinned_without_room();low_side_grows();high_side_grows();
    printf("cache-pinned-top: an area's actors read once beside kept parts; pinned blocks at the top end through pins and both hunk sides\n");
    return 0;
}
