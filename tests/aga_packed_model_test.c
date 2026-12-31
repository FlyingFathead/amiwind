/* SPDX-License-Identifier: GPL-2.0-or-later
 * Packed models (STORAGE-AUDIT-SINGLE-PARTITION-77, aw_blockfile.h): the model loaders give for a packed model exactly what
 * they give for the plain one, and refuse a damaged one. ARGUMENTS: a list, the folder the game's paths start in, the bytes
 * that lie before each model in its file. The list's lines: "= PLAIN PACKED NAME" (the same model, under that name in the
 * game: one past 2,000 vertices is admitted by its name) "! PACKED" (refused), "? PACKED" (the same, of a
 * kind the stream may leave to the whole-file loader) or "- PACKED" (sound, but a shared part of it is missing); a tab between two. */
#define main old_residency_main
#include "aga_alias_residency_test.c"
#undef main
#define AW_MODELPACK_LENGTH_USED
#include "aw_blockfile.h"
qboolean aw_loading_music=false;
int Mod_TryStreamAlias(model_t *);
model_t *Mod_LoadModel(model_t *mod,qboolean crash);
extern int (*aw_alias_skel_link)(aliashdr_t *h,byte *block,long size,int verts,int *frames);
int AW_SkelLinkAlias(aliashdr_t *h,byte *block,long size,int verts,int *frames);
int com_filesize;
texture_t *r_notexture_mip;
static short word(short v){return v;}
short (*LittleShort)(short)=word;
int Q_strncmp(char *a,char *b,int n){return strncmp(a,b,n);}
void R_InitSky(texture_t *mt){(void)mt;}
/* the last way of the loader, a raw read of the file, ends the program on a bad block or without memory: never for a packed one */
byte *COM_LoadStackFile(char *path,void *buffer,int bufsize){
    (void)path;(void)buffer;(void)bufsize;assert(0 && "a packed model read as it lies");return NULL;
}
static jmp_buf session;static int expect_end;
void Host_Error(char *fmt,...){
    va_list a;
    if(expect_end)longjmp(session,1);
    va_start(a,fmt);vfprintf(stderr,fmt,a);va_end(a);fputc('\n',stderr);abort();
}
void *AW_AliasFileImage(const char *name,int *bytes);
extern cvar_t aw_alias_single_pass;
extern void (*aw_load_audio_tick)(void);
static const char *member,*root,*called="progs/stream.mdl";
static int before,files_open,ticks,move_at;
static model_t *loading;

int __real_fclose(FILE *f);
static FILE *opened[8];              /* the models' own, their skins' and shapes'; an animation table's may stay open */
int __wrap_fclose(FILE *f){
    int i;
    for(i=0;i<8;i++)if(opened[i]==f){opened[i]=NULL;files_open--;}
    return __real_fclose(f);
}
int COM_FOpenFile(char *name,FILE **f){
    char path[600];const char *use=member;long n,skip=before;
    if(strcmp(name,called)){sprintf(path,"%.400s/%.150s",root,name);use=path;skip=0;}
    *f=fopen(use,"rb");if(!*f)return -1;
    if(use==member || !strncmp(name,"progs/skins/",12) || !strncmp(name,"progs/shapes/",13)){
        int i;
        for(i=0;opened[i];i++)assert(i<7);
        opened[i]=*f;files_open++;
    }
    assert(!fseek(*f,0,SEEK_END));n=ftell(*f)-skip;assert(n>=0 && !fseek(*f,skip,SEEK_SET));return (int)n;
}
void COM_FileBase(char *name,char *out){strcpy(out,"stream");}
void Draw_BeginDisc(void){}
void Cvar_RegisterVariable(cvar_t *v){v->value=(float)atof(v->string);}
void Cvar_SetValue(char *name,float value){(void)name;(void)value;}
void Cvar_Set(char *name,char *value){(void)name;(void)value;}
void Draw_EndDisc(void){}
/* the loading music's service may move the cache block of the model being read */
static void tick(void){
    ticks++;
    if(move_at && loading && loading->cache.data && !--move_at)Cache_Move((cache_system_t *)loading->cache.data-1);
}
static byte *image(const char *path,int *n){
    member=path;*n=0;
    return (byte *)AW_AliasFileImage(called,n);
}
/* 1 and what the cache holds, or 0 when the stream leaves the model to the file loader */
static int stream(const char *path,int pass,int move,model_t *m,byte **held,int *n){
    int got;
    member=path;*held=NULL;*n=0;memset(m,0,sizeof(*m));reset();strcpy(m->name,called);
    aw_alias_single_pass.value=pass;loading=m;move_at=move;
    got=Mod_TryStreamAlias(m);loading=NULL;move_at=0;
    assert(!files_open);
    if(!got){assert(!m->cache.data);return 0;}
    *n=((cache_system_t *)m->cache.data-1)->size-(int)sizeof(cache_system_t);
    *held=(byte *)malloc((size_t)*n);assert(*held);memcpy(*held,m->cache.data,(size_t)*n);Cache_Free(&m->cache);
    return 1;
}
static long length_of(const char *path,int *stored){
    FILE *f=NULL;long n;
    member=path;*stored=COM_FOpenFile((char *)called,&f);assert(f);
    n=AW_ModelpackLength(f,*stored);fclose(f);return n;
}
/* A packed model whose bytes cannot be had: neither way in gives a model, and neither ends the program (Sys_Error asserts);
 * the loader the engine asks (Mod_LoadModel), with either pixel size, gives none or, where the model is required, ends the
 * session. LEFT: the stream may leave this kind to the whole-file loader. */
static void not_had(const char *packed,int left){
    static model_t m;static int n,got;byte *p;
    for(n=0;n<2;n++){
        member=packed;memset(&m,0,sizeof(m));reset();strcpy(m.name,called);aw_alias_single_pass.value=n;m.needload=1;
        assert(!expect_error);got=Mod_TryStreamAlias(&m);
        assert((got==-1 || (left && !got)) && !m.cache.data && m.needload==1 && !files_open);
    }
    p=image(packed,&got);assert(!p && !files_open);
    for(n=0;n<4;n++){
        member=packed;memset(&m,0,sizeof(m));reset();strcpy(m.name,called);m.needload=1;r_pixbytes=n&1?2:1;expect_end=n>>1;
        if(!setjmp(session)){
            assert(!Mod_LoadModel(&m,expect_end) && !expect_end && "no model, and a required one ends the session");
        }
        expect_end=0;r_pixbytes=1;assert(!m.cache.data && m.needload==1 && !files_open);
    }
}
static void without_unpacker(const char *packed){
    aw_modelpack=NULL;not_had(packed,0);aw_modelpack=&aw_modelpack_files;
}
/* a good model with no memory at all: before the unpacker has its ROOM; after it, one the stream leaves to the other loader */
static void without_memory(const char *packed,int room){
    fail_malloc=1;not_had(packed,room);fail_malloc=0;
    assert(aw_blockfile_count.failed==(room?0u:7u));aw_blockfile_count.failed=0;
}
/* what the engine's own way in puts into the cache */
static byte *loaded(const char *path,int pixbytes,int *n){
    static model_t m;byte *held;
    member=path;memset(&m,0,sizeof(m));reset();strcpy(m.name,called);m.needload=1;r_pixbytes=pixbytes;
    assert(Mod_LoadModel(&m,true)==&m && m.type==mod_alias && !m.needload && m.cache.data && !files_open);r_pixbytes=1;
    *n=((cache_system_t *)m.cache.data-1)->size-(int)sizeof(cache_system_t);
    held=(byte *)malloc((size_t)*n);assert(held);memcpy(held,m.cache.data,(size_t)*n);Cache_Free(&m.cache);return held;
}
static void loads_the_same(const char *plain,const char *packed,int pixbytes){
    int n,k;byte *p=loaded(plain,pixbytes,&n),*q=loaded(packed,pixbytes,&k);
    assert(n==k && !memcmp(p,q,(size_t)n));free(p);free(q);
}
static int same(const char *plain,const char *packed){
    model_t a,b;byte *p,*q;int n,k,pass,move,streamed=0,stored,length;unsigned long unpacked=aw_blockfile_count.unpacked;
    assert(length_of(plain,&length)==length);
    assert(length_of(packed,&stored)==length && stored<length);
    without_unpacker(packed);
    for(pass=0;pass<2;pass++)for(move=0;move<3;move++){
        streamed=stream(plain,pass,0,&a,&p,&n);
        assert(stream(packed,pass,move*2,&b,&q,&k)==streamed);
        if(!streamed)continue;
        assert(n==k && !memcmp(p,q,(size_t)n));free(p);free(q);
        assert(a.type==b.type && a.flags==b.flags && a.synctype==b.synctype && a.numframes==b.numframes && a.radius==b.radius &&
               !memcmp(a.mins,b.mins,sizeof(a.mins)) && !memcmp(a.maxs,b.maxs,sizeof(a.maxs)) && b.needload==0);
    }
    p=image(plain,&n);q=image(packed,&k);
    assert(!files_open && !p==!q);
    if(p || streamed)loads_the_same(plain,packed,1);
    if(p)loads_the_same(plain,packed,2);
    if(p){assert(n==k && !memcmp(p,q,(size_t)n));free(p);free(q);}
    /* the plain form of a model neither loader takes still has the whole-file way (COM_LoadStackFile), a packed one has none */
    else if(!streamed){fprintf(stderr,"no loader takes %s\n",plain);assert(0 && "a model that must stay plain");}
    assert(aw_blockfile_count.unpacked>unpacked && !aw_blockfile_count.failed);
    return streamed;
}
static void refused(const char *packed,int left){
    unsigned long failed=aw_blockfile_count.failed;
    not_had(packed,left);
    assert(aw_blockfile_count.failed>failed);
    aw_blockfile_count.failed=0;
    without_unpacker(packed);
}
int main(int argc,char **argv){
    static char line[1300];char *a,*b,*c;FILE *list;int taken=0,left=0,bad=0;
    assert(argc==4);root=argv[2];before=atoi(argv[3]);aw_load_audio_tick=tick;Mod_Init();
    aw_alias_skel_link=AW_SkelLinkAlias;                        /* as at the game's start (aw_skel_release.c) */
    /* without the reader a packed model is no model: said, not read as one */
    assert(!aw_modelpack);aw_modelpack=&aw_modelpack_files;
    list=fopen(argv[1],"r");assert(list);
    while(fgets(line,sizeof(line),list)){
        line[strcspn(line,"\r\n")]=0;a=line+2;
        if(line[0]=='='){
            b=strchr(a,'\t');assert(b);*b++=0;c=strchr(b,'\t');
            if(c){*c++=0;assert(strlen(c)<MAX_QPATH);called=c;}
            if(!taken && !left)without_memory(b,0);
            if(same(a,b))taken++;
            else if(++left==1)without_memory(b,1);  /* a streamed one needs no memory once the room is there */
            called="progs/stream.mdl";
        }else if(line[0]=='!' || line[0]=='?'){refused(a,line[0]=='?');bad++;}
        else if(line[0]=='-'){not_had(a,0);assert(!aw_blockfile_count.failed);bad++;}
        else assert(0 && "a line of the list");
    }
    assert(!ferror(list));fclose(list);assert(!files_open);
    printf("packed models: %d streamed, %d by the file loader, %d damaged refused; %lu blocks unpacked, %lu as they are, "
           "%lu reads from kept blocks; ticks %d\n",taken,left,bad,aw_blockfile_count.unpacked,aw_blockfile_count.plain,
           aw_blockfile_count.kept,ticks);
    return 0;
}
