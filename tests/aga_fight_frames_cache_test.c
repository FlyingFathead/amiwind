/* SPDX-License-Identifier: GPL-2.0-or-later
 * FIGHT-FRAMES-REOPEN-MODELS-74: the real hunk and LRU cache (zone.c) and the held items' table rule (aw_items.c
 * AW_ItemsBonesTable, its pure part). Synthetic sizes only.
 * Every fight frame poses every fighter's held set, the fallen fighters' too (aw_combat.c AW_CombatPhysics), and the
 * pose asked the actor's model for its animation table through Mod_Extradata: a model nobody saw was made the newest in
 * the cache and read from its file again whenever the cache had let it go. After the fighters fell, with the view on the
 * last attacker, the fallen fighters' models and the view's models were more than the cache held: every frame read them
 * all again (at 32 MB the Black Shalk Cornerclub in Vivec, about a hundred file lookups a frame).
 * 1. The fight after the deaths: six fallen fighters nobody sees, sixteen models the view draws, a cache of sixteen. At
 *    aw_cache_peek 1 a frame after the first performs no model file lookup: the pose takes the table of a model in
 *    memory without making it the newest, else the table it was posed on last, never a load. At 0 (Classic) the pose
 *    loads as before.
 * 2. Seventeen models drawn every frame, a cache of sixteen: with the frame marks (zone.c Cache_FrameBegin, every frame)
 *    only what does not fit is read again; without them (Classic) every draw is a read.
 * 3. Classic is the old cache byte for byte: the same calls with and without the frame calls leave the same arena,
 *    the same blocks freed, and every block freed is the LRU's tail, oldest first. Marks left in the list by a switch
 *    from 1 to 0 are passed over.
 * 4. At 1 a block this frame has used is never freed while a block it has not used is in memory; a block of the
 *    previous frame only when none older is left.
 * Against an engine without the rule the checks of 1 and 2 fail, and the test with them: its zone.c has no frame call
 * (tests/aga_hook_stubs.c then gives the empty stand-in) and its aw_items.c no table rule (a weak symbol, NULL). */
#include <assert.h>
#include <math.h>
void Cache_FrameBegin(void);
int AW_ItemsBonesTable(const void *header,const void *header_table,const void **kept,int kept_live,const void **out)
    __attribute__((weak));
#include "../engine/aga/src/zone.c"
/* Diagnostic logs (aw_log.c); without a bound switch they are written live. */
#include "../engine/aga/src/aw_log.c"
float Q_SinRad(float r){return (float)sin(r);}      /* aw_items.c's pure part */
float Q_CosRad(float r){return (float)cos(r);}
static union {long double align;byte bytes[1<<20];} arena;
static byte arena_seen[1<<16];
void Q_memset(void *p,int c,int n){memset(p,c,n);}
void Q_memcpy(void *d,void *s,int n){memcpy(d,s,n);}
void Q_strncpy(char *d,char *s,int n){strncpy(d,s,n);}
void Q_strcpy(char *d,char *s){strcpy(d,s);}
void Con_Printf(char *fmt,...){(void)fmt;}
void Cmd_AddCommand(char *name,xcommand_t fn){(void)name;(void)fn;}
void Sys_Error(char *fmt,...){va_list a;va_start(a,fmt);vfprintf(stderr,fmt,a);va_end(a);fputc('\n',stderr);assert(0 && "Sys_Error");}
#define BLOCK 4096          /* one model's block, header included */
#define SLOTS 16            /* the cache holds this many */
#define USERS 40
static cache_user_t users[USERS];
static int reads,failed;
static int store[USERS];    /* the animation table store: model U's table is &store[U] (never in the cache) */
static int live[USERS];     /* the store still holds it */
static const void *kept[USERS];   /* the table each model's held set was posed on last (aw_items.c table[t].bones) */
#define CHECK(c,...) do{if(!(c)){failed++;fprintf(stderr,"FAILED: ");fprintf(stderr,__VA_ARGS__);fputc('\n',stderr);}}while(0)
static void reset(int slots){
    memset(arena.bytes,0,sizeof arena.bytes);hunk_base=arena.bytes;hunk_size=slots*BLOCK;
    hunk_low_used=hunk_high_used=0;hunk_tempactive=false;hunk_tempmark=0;mainzone=NULL;
    memset(&cache_head,0,sizeof cache_head);Cache_Init();
    aw_cache_bytes=aw_cache_peak=0;aw_cache_pinned_bytes=0;aw_cache_preserve_free=0;AW_HeapAuditBegin();
    memset(users,0,sizeof users);reads=0;
    memset(kept,0,sizeof kept);
    {int u;for(u=0;u<USERS;u++)live[u]=1;}
}
/* a model read from its file into the cache (the loaders' Cache_Alloc), BLOCKS blocks, its first byte its number */
static void load_size(int u,int blocks){
    byte *p=Cache_Alloc(&users[u],blocks*BLOCK-(int)sizeof(cache_system_t),"model");
    p[0]=(byte)u;reads++;
}
static void load(int u){load_size(u,1);}
/* a frame of the engine (host.c _Host_Frame): the cache's frame call, where the engine has one */
static void frame_begin(void){Cache_FrameBegin();}
/* the renderer drawing model U (Mod_Extradata: Cache_Check, read from the file when absent) */
static void draw(int u){if(!Cache_Check(&users[u]))load(u);}
/* the fight's pose of the set U holds (aw_items.c skel_rows through bones_table). Classic, and an engine without the
 * rule: the model's header through Mod_Extradata, read when absent. With the rule at 1: AW_ItemsBonesTable, with the
 * header only when the model is in memory (Cache_Resident). Returns 1 posed, -1 kept where it was posed. */
static int pose(int u){
    const void *out=NULL;void *h;int r;
    if(!AW_ItemsBonesTable || aw_cache_peek.value<=0){
        draw(u);kept[u]=&store[u];return 1;
    }
    h=Cache_Resident(&users[u]);
    r=AW_ItemsBonesTable(h,h?&store[u]:NULL,&kept[u],kept[u] && live[u],&out);
    CHECK(r!=0,"model %d has a table: never 0",u);
    if(r>0)CHECK(out==&store[u],"model %d posed on its own table",u);
    return r;
}
/* the LRU list from its head (most recent) to its tail, as user numbers, the frame marks passed over */
static int order(int *out){
    cache_system_t *cs;int n=0;
    for(cs=cache_head.lru_next;cs!=&cache_head;cs=cs->lru_next){
        if(!cs->user)continue;                      /* a frame mark */
        assert(n<USERS);out[n++]=(int)(cs->user-users);
    }
    return n;
}
static int marks_in_list(void){
    cache_system_t *cs;int n=0;
    for(cs=cache_head.lru_next;cs!=&cache_head;cs=cs->lru_next)if(!cs->user)n++;
    return n;
}

/* 1. after the deaths: fallen fighters 0..5 (posed every frame, unseen), the view's models 6..21 (as many as the
 * cache holds) */
static void fight_after_deaths(float peek,int frames,int per_frame[]){
    int f,u,before;
    reset(SLOTS);aw_cache_peek.value=peek;
    /* the fight: the fighters drawn and posed while in view, then the room behind them */
    for(f=0;f<3;f++){
        frame_begin();
        for(u=0;u<6;u++)(void)pose(u);
        for(u=0;u<6;u++)draw(u);
        for(u=6;u<12;u++)draw(u);
    }
    for(u=0;u<6;u++)CHECK(kept[u]==&store[u],"fighter %d posed on its table while in view (peek %g)",u,peek);
    /* they fall; the view turns to the last attacker: sixteen models drawn, the fallen out of view */
    for(f=0;f<frames;f++){
        before=reads;
        frame_begin();
        for(u=0;u<6;u++)(void)pose(u);
        for(u=6;u<22;u++)draw(u);
        per_frame[f]=reads-before;
    }
}
/* 2. seventeen models, all drawn every frame, sixteen slots */
static int seventeen(float peek,int frames,int per_frame[]){
    int f,u,before,total=0;
    reset(SLOTS);aw_cache_peek.value=peek;
    for(f=0;f<frames;f++){
        before=reads;
        frame_begin();
        for(u=0;u<17;u++)draw(u);
        per_frame[f]=reads-before;
        if(f>=2)total+=per_frame[f];
    }
    return total;
}
/* 3. one run of cache calls, the same for every caller: pseudo-random models of one to three blocks */
#define STEPS 3000
static unsigned seed;
static unsigned roll(void){seed=seed*1103515245u+12345u;return (seed>>16)&0x7fff;}
static int sizes[USERS];
static int gone_log[STEPS*4],gone_n;
static void classic_run(int frames,int early_marks,int check_tail){
    int s,u,a[USERS],na,i,j,k,gone[USERS],ng;
    reset(SLOTS);seed=74;gone_n=0;
    for(u=0;u<USERS;u++)sizes[u]=1+(int)(roll()%3);
    if(early_marks){aw_cache_peek.value=1;frame_begin();frame_begin();aw_cache_peek.value=0;}
    else aw_cache_peek.value=0;
    for(s=0;s<STEPS;s++){
        if(frames && s%7==0)frame_begin();
        u=(int)(roll()%USERS);
        switch(roll()%8){
        case 0:if(users[u].data)Cache_Free(&users[u]);break;      /* given back */
        case 1:(void)Cache_Resident(&users[u]);break;             /* the passes' look (at 0: Cache_Check) */
        default:
            if(Cache_Check(&users[u]))break;
            na=order(a);
            load_size(u,sizes[u]);
            ng=0;
            for(i=0;i<na;i++)if(!users[a[i]].data)gone[ng++]=a[i];   /* freed by the load, newest first */
            for(i=0;i<ng;i++)gone_log[gone_n++]=gone[i];
            if(check_tail)   /* Quake's rule: the freed blocks are the list's last NG, the oldest the first freed */
                for(i=0,j=na-1;i<ng;i++,j--){
                    for(k=0;k<ng && gone[k]!=a[j];k++);
                    CHECK(k<ng,"step %d: block %d freed is not the LRU tail",s,a[j]);
                }
        }
    }
}

int main(void){
    int per0[60],per1[60],f,u,total0,total1,worst1,n;
    printf("held items' table rule: %s\n",AW_ItemsBonesTable?"present":"absent");
    CHECK(AW_ItemsBonesTable!=NULL,"aw_items.c AW_ItemsBonesTable is missing (the old pose: Mod_Extradata)");

    /* the rule itself */
    if(AW_ItemsBonesTable){
        const void *k=NULL,*out=(const void *)1;int h=1,t=2;
        CHECK(AW_ItemsBonesTable(&h,&t,&k,0,&out)==1 && out==&t && k==&t,"in memory: its header's table, kept");
        CHECK(AW_ItemsBonesTable(NULL,NULL,&k,1,&out)==1 && out==&t,"out of memory: the table kept while live");
        CHECK(AW_ItemsBonesTable(NULL,NULL,&k,0,&out)==-1 && !out && k==&t,"the store gave it back: kept as posed");
        k=NULL;CHECK(AW_ItemsBonesTable(NULL,NULL,&k,1,&out)==-1 && !out,"never posed: kept as it is");
        CHECK(AW_ItemsBonesTable(&h,NULL,&k,1,&out)==0 && !out && !k,"a model without a table: 0, nothing kept");
    }

    /* 1 */
    fight_after_deaths(1,40,per1);
    total1=0;for(f=1;f<40;f++)total1+=per1[f];
    fight_after_deaths(0,40,per0);
    total0=0;for(f=1;f<40;f++)total0+=per0[f];
    printf("after the deaths, 40 frames: lookups after the first frame %d at aw_cache_peek 1 (first frame %d), "
           "%d at 0 (%d a frame)\n",total1,per1[0],total0,per0[39]);
    CHECK(total1==0,"a frame after a death performs no model file lookup: %d lookups in frames 2-40",total1);
    CHECK(per0[39]==22 && total0==39*22,"Classic as before: every model read every frame (%d, %d)",per0[39],total0);
    /* the fallen fighters' models went; their sets were posed on the tables kept, nothing read for them */
    fight_after_deaths(1,4,per1);
    n=0;for(u=0;u<6;u++)if(!users[u].data)n++;
    CHECK(n==6,"the fallen fighters' models left the cache for the view's (%d of 6)",n);
    for(u=0;u<6;u++)CHECK(pose(u)==1,"fighter %d posed on the table kept",u);
    /* the store gave a table back (a room took the Fast RAM): that set stays where it was posed, still nothing read */
    live[2]=0;f=reads;
    CHECK(pose(2)==-1 && reads==f,"a table given back: the set kept as posed, no lookup");

    /* 2 */
    total1=seventeen(1,40,per1);
    total0=seventeen(0,40,per0);
    worst1=0;for(f=2;f<40;f++)if(per1[f]>worst1)worst1=per1[f];
    printf("seventeen drawn in sixteen, frames 3-40: %d reads at aw_cache_peek 1 (at most %d a frame), %d at 0\n",
           total1,worst1,total0);
    CHECK(worst1<=2,"with the frame marks only what does not fit is read again: %d in one frame",worst1);
    CHECK(total0==38*17,"Classic: every draw a read (%d)",total0);

    /* 3 */
    {
        static int gone_a[STEPS*4];int gone_an,data_a[USERS];
        classic_run(0,0,1);
        memcpy(gone_a,gone_log,sizeof(int)*(size_t)gone_n);gone_an=gone_n;
        memcpy(arena_seen,arena.bytes,sizeof arena_seen);
        for(u=0;u<USERS;u++)data_a[u]=users[u].data?(int)((byte *)users[u].data-arena.bytes):-1;
        printf("Classic, %d calls: %d blocks freed\n",STEPS,gone_an);
        CHECK(gone_an>200,"the run frees blocks (%d)",gone_an);
        classic_run(1,0,1);
        CHECK(gone_n==gone_an && !memcmp(gone_log,gone_a,sizeof(int)*(size_t)gone_n),
              "Classic with the frame calls frees the same blocks in the same order");
        CHECK(!memcmp(arena_seen,arena.bytes,sizeof arena_seen),"Classic with the frame calls: the arena byte for byte");
        CHECK(!marks_in_list(),"Classic: no mark in the list");
        for(u=0;u<USERS;u++)
            CHECK((users[u].data?(int)((byte *)users[u].data-arena.bytes):-1)==data_a[u],"block %d in the same place",u);
        classic_run(0,1,1);     /* switched from 1 to 0 with no frame since: the marks are passed over */
        CHECK(marks_in_list()==2,"the marks stay until the next frame (%d in the list)",marks_in_list());
        CHECK(gone_n==gone_an && !memcmp(gone_log,gone_a,sizeof(int)*(size_t)gone_n),
              "marks left by a switch to Classic: the same blocks freed");
        for(u=0;u<USERS;u++)
            CHECK((users[u].data?(int)((byte *)users[u].data-arena.bytes):-1)==data_a[u],"block %d in the same place",u);
        frame_begin();
        CHECK(!marks_in_list(),"the next frame at 0 takes the marks out");
    }

    /* 4 */
    {
        static int used_now[USERS],used_before[USERS];int fr,i,a[USERS],na,j,s;
        reset(SLOTS);aw_cache_peek.value=1;seed=75;
        for(fr=0;fr<300;fr++){
            memcpy(used_before,used_now,sizeof used_now);memset(used_now,0,sizeof used_now);
            frame_begin();
            for(s=0;s<6+(int)(roll()%20);s++){
                u=(int)(roll()%24);
                if(!Cache_Check(&users[u])){
                    int older=0,prev_only=0,victim=-1;
                    na=order(a);
                    for(i=0;i<na;i++){
                        if(!used_now[a[i]] && !used_before[a[i]])older++;
                        else if(!used_now[a[i]])prev_only++;
                    }
                    load(u);
                    for(i=0;i<na;i++)if(!users[a[i]].data){victim=a[i];break;}
                    for(j=i+1;j<na;j++)CHECK(users[a[j]].data,"one block freed for one block's room");
                    if(victim>=0){
                        CHECK(!used_now[victim] || (!older && !prev_only),
                              "frame %d: block %d of this frame freed while others were in memory",fr,victim);
                        CHECK(used_now[victim] || !used_before[victim] || !older,
                              "frame %d: block %d of the previous frame freed while an older one was in memory",fr,victim);
                    }
                }
                used_now[u]=1;
            }
        }
    }
    aw_cache_peek.value=1;
    if(failed)fprintf(stderr,"%d checks failed\n",failed);
    return failed?1:0;
}
