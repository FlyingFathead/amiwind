/* SPDX-License-Identifier: GPL-2.0-or-later
 * MODEL-CACHE-LRU-PROMOTED-BY-UNSEEN-ACTORS-75: the counts dbg rcount's "mc" field shows, on the real model loader
 * (model.c Mod_LoadModel: the streamed read and the whole-file one) and the real hunk/LRU cache (zone.c). Synthetic
 * data only.
 * aw_alias_reads counts each model read from its file into the cache, by either loader and whatever its passes, never a
 * refused one or one still in the cache; aw_cache_evicted counts every block the cache threw out for room, the same
 * blocks as aw_cache_evictions, and keeps counting across a map load (AW_HeapAuditBegin), where aw_cache_evictions
 * starts again. */
#include <assert.h>
#include "../engine/aga/src/zone.c"
/* Diagnostic logs (aw_log.c); without a bound switch they are written live. */
#include "../engine/aga/src/aw_log.c"
extern unsigned long aw_alias_reads;
model_t *Mod_LoadModel(model_t *mod,qboolean crash);
static union {long double align;byte bytes[2*1024*1024];} arena;
static byte raw[200000];
static int raw_bytes,opens;
int r_pixbytes=1;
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
/* the whole-file loader's fallback read: the synthetic files are only behind COM_FOpenFile */
byte *COM_LoadStackFile(char *path,void *buffer,int bufsize){(void)path;(void)buffer;(void)bufsize;return NULL;}
void Sys_Error(char *fmt,...){va_list a;va_start(a,fmt);vfprintf(stderr,fmt,a);va_end(a);fputc('\n',stderr);abort();}
void Host_Error(char *fmt,...){va_list a;va_start(a,fmt);vfprintf(stderr,fmt,a);va_end(a);fputc('\n',stderr);abort();}
/* every model file: the synthetic model in a temporary file */
int COM_FOpenFile(char *name,FILE **file){
    (void)name;opens++;*file=tmpfile();
    if(!*file)return -1;
    assert(fwrite(raw,1,(size_t)raw_bytes,*file)==(size_t)raw_bytes);rewind(*file);
    return raw_bytes;
}
/* A single-skin, single-frame-type model: 900 vertices, 300 triangles, 8 frames, a 256 x 256 skin (about 110 KB). */
static void make_alias(void){
    mdl_t *m=(mdl_t *)raw;byte *p;int i,j;dtriangle_t *tri;daliasframe_t *f;
    memset(raw,0,sizeof raw);m->ident=IDPOLYHEADER;m->version=ALIAS_VERSION;
    m->numskins=1;m->skinwidth=256;m->skinheight=256;
    m->numverts=900;m->numtris=300;m->numframes=8;m->size=1;
    for(i=0;i<3;i++){m->scale[i]=.25;m->scale_origin[i]=-2;}
    p=raw+sizeof(*m);((daliasskintype_t *)p)->type=ALIAS_SKIN_SINGLE;p+=sizeof(daliasskintype_t);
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
int main(void){
    unsigned long reads,evicted,evictions;int i,resident,before;char name[MAX_QPATH];
    reset();make_alias();memset(models,0,sizeof models);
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
