/* SPDX-License-Identifier: GPL-2.0-or-later
 * MODEL-CACHE-LRU-PROMOTED-BY-UNSEEN-ACTORS-75: the counts dbg rcount's "mc" field shows, on the real model loader
 * (model.c Mod_LoadModel: the streamed read and the whole-file one) and the real hunk/LRU cache (zone.c). Synthetic
 * data only.
 * aw_alias_reads counts each model read from its file into the cache, by either loader and whatever its passes, never a
 * refused one or one still in the cache; aw_cache_evicted counts every block the cache threw out for room, the same
 * blocks as aw_cache_evictions, and keeps counting across a map load (AW_HeapAuditBegin), where aw_cache_evictions
 * starts again. */
#include <assert.h>
#include <limits.h>
#include <setjmp.h>
#include "../engine/aga/src/zone.c"
/* Diagnostic logs (aw_log.c); without a bound switch they are written live. */
#include "../engine/aga/src/aw_log.c"
#include "aw_blockfile.h"
extern unsigned long aw_alias_reads;
model_t *Mod_LoadModel(model_t *mod,qboolean crash);
static union {long double align;byte bytes[2*1024*1024];} arena;
static byte raw[800*1024];
static int raw_bytes,opens;
int r_pixbytes=1;
static int fail_malloc;
void *__real_malloc(size_t n);
void *__wrap_malloc(size_t n){return fail_malloc?NULL:__real_malloc(n);}
unsigned short d_8to16table[256];
qboolean aw_loading_music;   /* the stream loader's reader asks it (snd_mix.c's) */
int com_filesize;
texture_t *r_notexture_mip;
static int integer(int v){return v;}static float real(float v){return v;}static short word(short v){return v;}
int (*LittleLong)(int)=integer;float (*LittleFloat)(float)=real;short (*LittleShort)(short)=word;
void Q_memset(void *p,int c,int n){memset(p,c,n);}
void Q_memcpy(void *d,void *s,int n){memcpy(d,s,n);}
void Q_strncpy(char *d,char *s,int n){strncpy(d,s,n);}
void Q_strcpy(char *d,char *s){strcpy(d,s);}
int Q_strncmp(char *a,char *b,int n){return strncmp(a,b,n);}
void Con_Printf(char *fmt,...){(void)fmt;}
void Cmd_AddCommand(char *name,xcommand_t fn){(void)name;(void)fn;}
void COM_FileBase(char *in,char *out){(void)in;strcpy(out,"synthetic");}
void Draw_BeginDisc(void){}
void Draw_EndDisc(void){}
void R_InitSky(texture_t *mt){(void)mt;}
/* the whole-file loader's fallback read: the synthetic files are only behind COM_FOpenFile, unless WHOLE is set. It ends the
 * program on a bad block or without memory, so a model known for a packed one must never come here (FORBID_WHOLE) */
static int whole,forbid_whole,refuse_open;
/* the opens of one load, and the one of them that is refused, or whose file ends inside the header (0: none) */
static int opened,refuse_nth,short_nth;
byte *COM_LoadStackFile(char *path,void *buffer,int bufsize){
    assert(!forbid_whole);(void)path;(void)buffer;(void)bufsize;com_filesize=raw_bytes;return whole?raw:NULL;
}
static long unable(FILE *f,long base,long stored){(void)f;(void)base;(void)stored;return 0;}
static const aw_modelpack_t no_unpacker={unable};
/* an unpacker whose every read can be made to fail: PLAIN's bytes behind the header, the READS_LEFT-th read refused */
static byte plain[sizeof raw];static int plain_bytes,reads_left,unpacking,model_files;
static cache_user_t *watched;static int failed_before,failed_after;
static long give_open(FILE *f,long base,long stored){(void)f;(void)base;(void)stored;assert(!unpacking);unpacking=1;return plain_bytes-AW_MODELPACK_HEAD;}
static int give_read(long at,void *out,long bytes){
    assert(unpacking && at>=0 && bytes>0 && at+bytes<=plain_bytes-AW_MODELPACK_HEAD);
    if(--reads_left<=0){if(watched && watched->data)failed_after++;else failed_before++;return 0;}
    memcpy(out,plain+AW_MODELPACK_HEAD+at,(size_t)bytes);return 1;
}
static void give_close(void){assert(unpacking);unpacking=0;}
static const char *give_why(void){return "a test";}
static const aw_modelpack_t giving={give_open,give_read,give_close,give_why};
int __real_fclose(FILE *f);
static FILE *last_file;
int __wrap_fclose(FILE *f){if(f==last_file){last_file=NULL;model_files--;}return __real_fclose(f);}
void Sys_Error(char *fmt,...){va_list a;va_start(a,fmt);vfprintf(stderr,fmt,a);va_end(a);fputc('\n',stderr);abort();}
static jmp_buf session;static int expect_end;
void Host_Error(char *fmt,...){
    va_list a;
    if(expect_end)longjmp(session,1);
    va_start(a,fmt);vfprintf(stderr,fmt,a);va_end(a);fputc('\n',stderr);abort();
}
/* every model file: the synthetic model in a temporary file */
int COM_FOpenFile(char *name,FILE **file){
    (void)name;opens++;*file=NULL;if(++opened==refuse_nth || refuse_open)return -1;
    *file=tmpfile();
    if(!*file)return -1;
    assert(!last_file);last_file=*file;model_files++;      /* one model file at a time, and each is closed */
    if(opened==short_nth){assert(fwrite(raw,1,40,*file)==40);rewind(*file);return raw_bytes;}
    assert(fwrite(raw,1,(size_t)raw_bytes,*file)==(size_t)raw_bytes);rewind(*file);
    return raw_bytes;
}
/* A single-skin, single-frame-type model: 900 vertices, 300 triangles, 8 frames, a 256 x 256 skin (about 110 KB).
 * GROUPED: the skin in a group of one, a kind the stream leaves to the whole-file loader. */
static void make_alias(int grouped){
    mdl_t *m=(mdl_t *)raw;byte *p;int i,j;dtriangle_t *tri;daliasframe_t *f;
    memset(raw,0,sizeof raw);m->ident=IDPOLYHEADER;m->version=ALIAS_VERSION;
    m->numskins=1;m->skinwidth=256;m->skinheight=256;
    m->numverts=900;m->numtris=300;m->numframes=8;m->size=1;
    for(i=0;i<3;i++){m->scale[i]=.25;m->scale_origin[i]=-2;}
    p=raw+sizeof(*m);((daliasskintype_t *)p)->type=grouped?ALIAS_SKIN_GROUP:ALIAS_SKIN_SINGLE;p+=sizeof(daliasskintype_t);
    if(grouped){((daliasskingroup_t *)p)->numskins=1;p+=sizeof(daliasskingroup_t);
        ((daliasskininterval_t *)p)->interval=.2f;p+=sizeof(daliasskininterval_t);}
    for(i=0;i<256*256;i++)p[i]=(byte)i;
    p+=256*256;
    p+=900*sizeof(stvert_t);tri=(dtriangle_t *)p;
    for(i=0;i<300;i++){tri[i].facesfront=1;tri[i].vertindex[0]=i*3;tri[i].vertindex[1]=i*3+1;tri[i].vertindex[2]=i*3+2;}
    p+=300*sizeof(*tri);
    for(j=0;j<8;j++){
        ((daliasframetype_t *)p)->type=ALIAS_SINGLE;p+=sizeof(daliasframetype_t);
        f=(daliasframe_t *)p;strcpy(f->name,"synthetic");p+=sizeof(*f);
        memset(p,17+j,900*sizeof(trivertx_t));p+=900*sizeof(trivertx_t);
    }
    assert(p-raw<(long)sizeof raw);raw_bytes=(int)(p-raw);
}
static void reset(void){
    memset(arena.bytes,0,sizeof arena.bytes);hunk_base=arena.bytes;hunk_size=sizeof arena.bytes;
    hunk_low_used=hunk_high_used=0;hunk_tempactive=false;hunk_tempmark=0;mainzone=NULL;
    memset(&cache_head,0,sizeof cache_head);Cache_Init();
    aw_cache_bytes=aw_cache_peak=0;aw_cache_preserve_free=0;AW_HeapAuditBegin();
}
#define MODELS 40
static model_t models[MODELS];
#define NL_NEEDS_LOADED 1   /* model.c's own */
/* a model's read as the engine asks for one (Mod_ForName gives its slot by name, marked to be loaded): STREAM 0 = the
 * whole-file loader (r_pixbytes 2 is one the stream leaves to it), 1 = the stream */
static model_t *load(int i,const char *name,int stream){
    model_t *m;
    strcpy(models[i].name,name);models[i].needload=NL_NEEDS_LOADED;
    r_pixbytes=stream?1:2;m=Mod_LoadModel(&models[i],false);r_pixbytes=1;
    return m;
}
/* A packed model that cannot be had, asked for in both ways, each with ARM reads left: an optional load gives none, a required one
 * ends the session, and neither ends the program (Sys_Error aborts here) nor reads the packed file as it lies; nothing of it
 * stays open, held or in the cache. */
static int arm=INT_MAX;
static void not_had(int stream){
    static int at;at=stream;reads_left=arm;opened=0;
    assert(!load(2,"progs/packed.mdl",at) && !models[2].cache.data && models[2].needload==NL_NEEDS_LOADED && !model_files && !unpacking);
    assert(arm==INT_MAX || reads_left<=0);
    expect_end=1;r_pixbytes=at?1:2;reads_left=arm;opened=0;
    if(!setjmp(session)){Mod_LoadModel(&models[2],true);assert(0 && "the session goes on");}
    r_pixbytes=1;expect_end=0;assert(!models[2].cache.data && models[2].needload==NL_NEEDS_LOADED && !model_files && !unpacking);
    assert(arm==INT_MAX || reads_left<=0);
}
static void had(int stream){
    static unsigned long before;before=aw_alias_reads;reads_left=INT_MAX;opened=0;
    assert(load(2,"progs/packed.mdl",stream)==&models[2] && models[2].type==mod_alias && models[2].cache.data);
    assert(aw_alias_reads==before+1 && !model_files && !unpacking);
}
extern cvar_t aw_alias_single_pass;
/* RAW as a packed model: one the stream decodes, or one it leaves to the whole-file loader (DEFERRED, a grouped skin) */
static void packed_models(int deferred){
    static const int cuts[]={88,89,111,112,113,513*1024,sizeof raw};
    static int i,k,n,pass,stream,reads,looks;static float single;
    single=aw_alias_single_pass.value;
    memcpy(plain,raw,sizeof plain);plain_bytes=raw_bytes;
    memcpy(raw+AW_MODELPACK_HEAD,"SFB1",4);forbid_whole=1;
    /* no unpacker, and one that cannot open it (no memory for it, damaged): a whole file, one cut anywhere behind the mark, and
     * one longer than the loaders take */
    for(i=0;i<2;i++)for(k=-1;k<(int)(sizeof(cuts)/sizeof(cuts[0]));k++){
        aw_modelpack=i?&no_unpacker:NULL;raw_bytes=k<0?plain_bytes:cuts[k];
        not_had(0);not_had(1);
    }
    raw_bytes=plain_bytes;
    /* the loaders' own looks at it fail, so nothing knew it for a packed one, and the last read works: still no model */
    aw_modelpack=&giving;forbid_whole=0;whole=refuse_open=1;not_had(0);not_had(1);whole=refuse_open=0;forbid_whole=1;
    /* opened, then refused at each of its reads in turn, before the cache block is taken and after; the good load that follows
     * reads the model whole */
    watched=&models[2].cache;
    for(pass=0;pass<2;pass++)for(stream=0;stream<2;stream++){
        aw_alias_single_pass.value=pass;failed_before=failed_after=0;
        had(stream);reads=INT_MAX-reads_left;assert(reads>0);
        for(n=1;n<=reads;n++){
            Cache_Free(&models[2].cache);arm=n;not_had(stream);arm=INT_MAX;had(stream);
        }
        assert(failed_before+failed_after==2*reads && !failed_after==(!stream || deferred));
        if(!stream || deferred){                    /* the whole-file way needs memory for the file */
            Cache_Free(&models[2].cache);fail_malloc=1;not_had(stream);fail_malloc=0;had(stream);
        }
        /* one of the load's looks at the file refused: the next loader has it. The last one of a model the stream has seen for
         * a packed one and left to the whole-file loader, refused or ending inside the header: not had, and not read as it lies */
        if(stream){
            Cache_Free(&models[2].cache);had(stream);looks=opened;assert(looks>1);
            for(n=1;n<=looks;n++){
                Cache_Free(&models[2].cache);refuse_nth=n;
                if(deferred && n==looks)not_had(stream);else had(stream);
                assert(opened>=n);refuse_nth=0;
            }
            if(deferred){had(stream);Cache_Free(&models[2].cache);short_nth=looks;not_had(stream);short_nth=0;had(stream);}
        }
        printf("%s skin, %s, pass %d: %d reads, refused in turn: %d before the cache block, %d after\n",deferred?"grouped":"single",
               stream?"stream":"whole file",pass,reads,failed_before,failed_after);
        Cache_Free(&models[2].cache);
    }
    aw_modelpack=NULL;forbid_whole=0;watched=NULL;aw_alias_single_pass.value=single;memcpy(raw,plain,sizeof raw);
}
int main(void){
    unsigned long reads,evicted,evictions;static int i,resident,before;char name[MAX_QPATH];
    reset();make_alias(0);memset(models,0,sizeof models);
    /* both loaders: one read each, whatever their passes over the file (the stream checks it, then decodes it) */
    reads=aw_alias_reads;
    assert(load(0,"progs/file.mdl",0)==&models[0] && models[0].type==mod_alias && models[0].cache.data);
    assert(aw_alias_reads==reads+1);
    before=opens;
    assert(load(1,"progs/streamed.mdl",1)==&models[1] && models[1].type==mod_alias && models[1].cache.data);
    assert(opens>before && aw_alias_reads==reads+2);
    /* a refused file (too short for a header; no alias model at all) reads nothing into the cache: not counted */
    before=raw_bytes;raw_bytes=16;
    assert(!load(2,"progs/short.mdl",1) && !models[2].cache.data && aw_alias_reads==reads+2);
    raw_bytes=before;
    /* a packed model that cannot be unpacked (aw_blockfile.h; no memory for it, or damaged) is no model: said, never the end
     * of the program; without a reader for packed models (aw_modelpack NULL) the same */
    assert(aw_alias_reads==reads+2);packed_models(0);make_alias(1);packed_models(1);make_alias(0);reads=aw_alias_reads-2;
    /* a model still in the cache is not read again: the count moves only with a read */
    assert(Mod_LoadModel(&models[0],false)==&models[0] && Mod_LoadModel(&models[1],false)==&models[1]);
    assert(aw_alias_reads==reads+2);
    /* more models than the 2 MiB cache holds: the LRU throws the oldest out; both counts move together */
    memset(&models[2],0,sizeof models[2]);
    evicted=aw_cache_evicted;evictions=aw_cache_evictions;
    for(i=2;i<MODELS;i++){
        sprintf(name,"progs/m%d.mdl",i);
        assert(load(i,name,!(i&1)) && models[i].cache.data);
    }
    for(resident=0,i=0;i<MODELS;i++)resident+=models[i].cache.data!=NULL;
    printf("reads %lu evicted %lu evictions %lu resident %d\n",aw_alias_reads-reads,aw_cache_evicted-evicted,
           aw_cache_evictions-evictions,resident);
    assert(aw_alias_reads==reads+MODELS);
    assert(aw_cache_evicted-evicted==(unsigned long)(MODELS-resident) && resident<MODELS);
    assert(aw_cache_evicted-evicted==aw_cache_evictions-evictions);
    /* one thrown out is read again by the next ask, and counted again */
    for(i=0;models[i].cache.data;i++);
    evictions=aw_alias_reads;strcpy(name,models[i].name);
    assert(load(i,name,1)==&models[i] && models[i].cache.data && aw_alias_reads==evictions+1);
    /* a map load starts aw_cache_evictions again (heap-audit.log's count); the rcount count keeps on */
    evicted=aw_cache_evicted;AW_HeapAuditBegin();
    assert(aw_cache_evictions==0 && aw_cache_evicted==evicted);
    /* the hunk growing over the cache: a block with no place to move to is thrown out, counted the same way */
    evictions=aw_cache_evictions;
    (void)Hunk_AllocName(hunk_size/2,"grow");
    for(resident=0,i=0;i<MODELS;i++)resident+=models[i].cache.data!=NULL;
    printf("after the hunk grew: evicted %lu evictions %lu resident %d\n",aw_cache_evicted-evicted,
           aw_cache_evictions-evictions,resident);
    assert(aw_cache_evicted-evicted==aw_cache_evictions-evictions && aw_cache_evicted>evicted);
    return 0;
}
