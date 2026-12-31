/* SPDX-License-Identifier: GPL-2.0-or-later
 * COM_LoadFile (common.c) on files packed as a whole (aw_blockfile.h, the sounds): argv[1] lists them, a line a check, a tab
 * between two: "= PLAIN PACKED" (every way to load gives both the same bytes, length and closing 0) or "! PACKED" (refused:
 * no file, or the engine's own stop). */
#include "../engine/aga/src/common.c"
#include "../engine/aga/src/aw_fopenbuf.c"
#include <assert.h>
#include <setjmp.h>

qboolean aw_loading_music;
void (*aw_load_audio_tick)(void);
static int ticks,inside,opened;
static jmp_buf stopped;static int expecting;
static void tick(void){assert(!inside);inside=1;ticks++;inside=0;}
void *AW_TryMalloc(int n){return malloc(n);}
void Con_Printf(char *fmt,...){(void)fmt;}
void Sys_Printf(char *fmt,...){(void)fmt;}
void Sys_Error(char *fmt,...){
    va_list a;va_start(a,fmt);
    if(!expecting){vfprintf(stderr,fmt,a);fputc('\n',stderr);abort();}
    va_end(a);longjmp(stopped,1);
}
static FILE *lengths;static int no_length;
int Sys_FileOpenRead(char *path,int *h){
    long n;
    if(!(lengths=fopen(path,"rb"))){*h=-1;return -1;}
    fseek(lengths,0,SEEK_END);n=ftell(lengths);*h=1;return no_length?-1:(int)n;
}
void Sys_FileClose(int h){assert(h==1);fclose(lengths);}
int Sys_FileTime(char *path){FILE *f=fopen(path,"rb");if(!f)return -1;fclose(f);return 1;}
int Sys_FileRead(int h,void *p,int n){(void)h;(void)p;(void)n;assert(0);return 0;}
void Sys_FileSeek(int h,int n){(void)h;(void)n;assert(0);}
int Sys_FileOpenWrite(char *path){(void)path;assert(0);return -1;}
int Sys_FileWrite(int h,void *p,int n){(void)h;(void)p;(void)n;assert(0);return 0;}
void Sys_mkdir(char *path){(void)path;assert(0);}
static byte *taken[8];static int ntaken;
static void *take(int n){assert(ntaken<8);return taken[ntaken++]=(byte *)calloc(1,(size_t)n);}
static void give(void){while(ntaken)free(taken[--ntaken]);}
void *Z_Malloc(int n){return take(n);}
void *Hunk_AllocName(int n,char *name){(void)name;return take(n);}
void *Hunk_TempAlloc(int n){return take(n);}
void *Cache_Alloc(cache_user_t *c,int n,char *name){(void)name;return c->data=take(n);}
void Draw_BeginDisc(void){}
void Draw_EndDisc(void){}
FILE *__real_fopen(const char *,const char *);
FILE *__wrap_fopen(const char *path,const char *mode){FILE *f=__real_fopen(path,mode);if(f)opened++;return f;}
int __real_fclose(FILE *);
int __wrap_fclose(FILE *f){opened--;return __real_fclose(f);}

/* WAY 0..3: COM_LoadFile's kinds, 4: the stack buffer of 1 KiB the sounds are loaded with (snd_mem.c) */
static byte *load(char *name,int way,byte *stack){
    static cache_user_t c;
    if(way==4)return COM_LoadStackFile(name,stack,1024);
    if(way<3)return COM_LoadFile(name,way);
    memset(&c,0,sizeof(c));COM_LoadCacheFile(name,&c);
    return (byte *)c.data;
}
static void same(char *plain,char *packed){
    int way,n,m;byte *a,*b,first[1024],second[1024];
    for(way=0;way<5;way++){
        const aw_modelpack_t *keep=aw_packed_whole;
        aw_packed_whole=NULL;a=load(plain,way,first);n=com_filesize;       /* as it lies, without the reader */
        aw_packed_whole=keep;b=load(packed,way,second);m=com_filesize;
        assert(a && b && n==m && !a[n] && !b[m] && !memcmp(a,b,(size_t)n));
        a=load(plain,way,first);                                            /* a plain file with the reader there */
        assert(a && com_filesize==n && !a[n] && !memcmp(a,b,(size_t)n));
        give();
    }
    assert(opened==0);
}
static void refused(char *packed){
    volatile int stops=0;byte *b=NULL,stack[1024];
    expecting=1;
    if(!setjmp(stopped))b=load(packed,4,stack);else stops=1;
    expecting=0;
    assert(!b);give();
    if(stops)opened=0;                      /* the engine ends there */
    assert(opened==0);
}
int main(int argc,char **argv){
    static searchpath_t path;static char text[1<<20];char *line,*next,*tab;int good=0,bad=0,length;FILE *f;
    assert(argc==2);
    com_searchpaths=&path;                      /* the root: the list names whole paths */
    f=__real_fopen(argv[1],"rb");assert(f);length=(int)fread(text,1,sizeof(text)-1,f);assert(length>0 && length<(int)sizeof(text)-1);
    __real_fclose(f);
    aw_load_audio_tick=tick;aw_packed_whole=&aw_modelpack_files;
    for(line=text;*line;line=next){
        next=strchr(line,'\n');assert(next);*next++=0;
        tab=strchr(line,'\t');
        if(*line=='='){assert(tab);*tab++=0;same(line+2,tab);good++;}
        else{assert(*line=='!' && !tab);refused(line+2);bad++;}
    }
    {byte stack[1024];assert(!COM_LoadStackFile("not-there.wav",stack,sizeof(stack)) && opened==0);}
    for(no_length=1,length=0;length<5;length++){   /* a file that opens but whose length cannot be told: no file, nothing taken */
        byte stack[1024];assert(!load(argv[1],length,stack) && !ntaken && opened==0);
    }
    printf("packed files: %d the same, %d damaged refused; %lu blocks unpacked, %lu as they are; %d ticks\n",good,bad,
           aw_blockfile_count.unpacked,aw_blockfile_count.plain,ticks);
    return 0;
}
