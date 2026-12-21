/* SPDX-License-Identifier: GPL-2.0-or-later
 * UI-FONT-BUFFERS-EXACT-75: the menu font and the reading screens' option 1 font (aw_ui.c font_storage, book_font) in
 * allocations of their files' own lengths (read_font), on synthetic fonts written here (no game data). ARGV[1]:
 *   exact      each font is one allocation of its file's length, none a whole 26,624-byte bank; a new menu font
 *              replaces the old one only once it is read and valid, and the old one is freed; an invalid, too long or
 *              unallocatable file keeps the font in use and holds nothing more; the readable fallback holds no font;
 *              the book font is read once, not per frame
 *   booknomem  no memory for the book font (nor for magic12.awf after it): said once, the menu font drawn, the file
 *              never read again per frame
 * Both fail on the engine of v0.0.75-dev12, where the two fonts were static 26,624-byte arrays. */
#include "aw_ui.c"
#ifndef FONT_MAX_BYTES
#define FONT_MAX_BYTES 26624   /* an engine before the limit had a name: the fixture still runs, and fails on it */
#endif
#include <assert.h>
#include <sys/stat.h>
#include <unistd.h>
#include <strings.h>

viddef_t vid; refdef_t r_refdef; keydest_t key_dest; double realtime, host_frametime=.02;
client_static_t cls; server_t sv; server_static_t svs; int scr_copyeverything;
static byte pal[768], glyph_sheet[16384], frame[64004];
byte *host_basepal=pal, *draw_chars=glyph_sheet;
static const char *directory;
static int warnings,book_opens,fail_size=-1,fail_all,live;
static char last_line[256];
/* the allocations asked for (every size, made or not) and the ones still held, by address */
static long asked[256];static int asks;
static struct {void *p;long size;} block[256];
void *__real_malloc(size_t size);
void __real_free(void *p);
void *__wrap_malloc(size_t size){
    void *p;int i;
    if(asks<256)asked[asks++]=(long)size;
    if(fail_all || (long)size==fail_size)return NULL;
    p=__real_malloc(size);
    if(p){
        for(i=0;i<256 && block[i].p;i++);
        if(i<256){block[i].p=p;block[i].size=(long)size;live++;}
    }
    return p;
}
void __wrap_free(void *p){
    int i;
    for(i=0;p && i<256;i++)if(block[i].p==p){block[i].p=NULL;live--;break;}
    __real_free(p);
}
static long held(const void *p){int i;for(i=0;p && i<256;i++)if(block[i].p==p)return block[i].size;return -1;}
static int was_asked(long size){int i;for(i=0;i<asks;i++)if(asked[i]==size)return 1;return 0;}
int COM_FOpenFile(char *name,FILE **f) {
    char p[1024]; int n;
    if(!strcmp(name,"gfx/book12.awf"))book_opens++;
    assert(snprintf(p,sizeof(p),"%s/%s",directory,name)<(int)sizeof(p));
    *f=fopen(p,"rb"); if(!*f)return -1;
    assert(!fseek(*f,0,SEEK_END)); n=ftell(*f); rewind(*f); return n;
}
void Con_Printf(char *fmt,...) {
    va_list a; va_start(a,fmt); vsnprintf(last_line,sizeof(last_line),fmt,a); va_end(a); warnings++;
}
void Cvar_RegisterVariable(cvar_t *c) { c->value=atof(c->string); }
void Cvar_SetValue(char *s,float v) {}
void Cvar_Set(char *s,char *v) {}
void Cmd_AddCommand(char *s,void(*f)(void)) {}
char *Cmd_Argv(int i) { return ""; }
int Cmd_Argc(void) { return 0; }
int Q_strcasecmp(char *a,char *b) { return strcasecmp(a,b); }
double AW_SpeechRemaining(void) { return 0; }
int AW_PhotoModeActive(void){return 0;}

/* an AWF1 font file NAME: SIZE-pixel letters on SIZE+2 lines, PIXELS bytes of pixels, 'A' 3 x 1 with ADVANCE;
 * BAD: a wrong name in its head. Returns its length. */
static int awf(const char *name,int size,int pixels,int advance,int bad){
    static byte raw[FONT_MAX_BYTES+1];char p[1024];FILE *f;int n=2056+pixels;
    assert(n<=(int)sizeof(raw));
    memset(raw,0,sizeof(raw));memcpy(raw,bad?"XWF1":"AWF1",4);raw[4]=(byte)size;raw[5]=(byte)(size+2);
    raw[6]=(byte)pixels;raw[7]=(byte)(pixels>>8);
    raw[8+'A'*8+2]=3;raw[8+'A'*8+3]=1;raw[8+'A'*8+6]=(byte)advance;raw[2056]=0x6c;
    assert(snprintf(p,sizeof(p),"%s/gfx/%s",directory,name)<(int)sizeof(p));
    f=fopen(p,"wb");assert(f);assert(fwrite(raw,1,n,f)==(size_t)n);assert(!fclose(f));
    return n;
}
static void gone(const char *name){
    char p[1024];assert(snprintf(p,sizeof(p),"%s/gfx/%s",directory,name)<(int)sizeof(p));unlink(p);
}
static void exact_case(int m14,int m12,int book){
    byte *old,keep[2056+7];int i,before,w;
    /* the menu font (aw_ui_font 14): one allocation of its file's length, drawn */
    assert(font==font_storage && held(font_storage)==m14 && font_bytes==m14);
    assert(AW_UIHeight()==16 && AW_UIWidth("AA")==6);
    /* the book font: read at the first reading or small screen, its own allocation; the same for every later frame */
    AW_UISmallBegin();assert(font==book_font && held(book_font)==book && AW_UIHeight()==14 && AW_UIWidth("AA")==8);
    AW_UISmallEnd();assert(font==font_storage && AW_UIHeight()==16);
    for(i=0;i<3;i++){AW_UISmallBegin();assert(font==book_font);AW_UISmallEnd();}
    assert(book_opens==1);
    /* another menu font: read and checked first, then the old one freed */
    old=font_storage;
    assert(AW_UISetFontSize(12));
    assert(font==font_storage && font_storage!=old && held(old)<0 && held(font_storage)==m12 && font_bytes==m12);
    assert(AW_UIHeight()==14 && AW_UIWidth("AA")==10);
    /* an invalid file: read into its own allocation, refused, freed; the font in use untouched */
    old=font_storage;memcpy(keep,old,sizeof(keep));before=live;w=warnings;
    assert(!AW_UISetFontSize(16));
    assert(was_asked(2056+9) && live==before && font_storage==old && held(old)==m12 && !memcmp(keep,old,sizeof(keep)));
    assert(font==old && AW_UIHeight()==14 && AW_UIWidth("AA")==10 && warnings==w);
    /* a file longer than any font: refused before anything is allocated */
    awf("magic16.awf",16,FONT_MAX_BYTES-2056+1,6,0);
    assert(!AW_UISetFontSize(16));
    assert(!was_asked(FONT_MAX_BYTES+1) && live==before && font_storage==old && AW_UIWidth("AA")==10);
    /* no memory for the new font: said, and the font in use kept */
    fail_size=m14;
    assert(!AW_UISetFontSize(14));
    assert(warnings==w+1 && strstr(last_line,"UI font 14: no memory for it; the font in use is kept."));
    assert(live==before && font_storage==old && held(old)==m12 && !memcmp(keep,old,sizeof(keep)) && AW_UIWidth("AA")==10);
    fail_size=-1;
    /* the readable fallback holds no font file */
    assert(AW_UISetFontSize(0));
    assert(!font_storage && !font && held(old)<0 && !font_bytes && live==before-1);
    assert(AW_UIHeight()==10 && AW_UIWidth("AA")==16);
    AW_UIText(20,20,"A",0);
    /* the reading screens keep their own font meanwhile, and the menu font comes back */
    AW_UISmallBegin();assert(font==book_font && AW_UIWidth("AA")==8);AW_UISmallEnd();assert(!font && !font_bytes);
    assert(AW_UISetFontSize(14));
    assert(font==font_storage && held(font_storage)==m14 && AW_UIHeight()==16 && AW_UIWidth("AA")==6);
    /* never a whole 26,624-byte bank */
    assert(!was_asked(FONT_MAX_BYTES));
    assert(book_opens==1);
}
static void booknomem_case(void){
    int i,w=warnings;
    assert(font==font_storage && font_bytes);
    fail_all=1;
    AW_UISmallBegin();
    assert(!book_font && !book_font_bytes && font==font_storage && AW_UIHeight()==16 && AW_UIWidth("AA")==6);
    AW_UISmallEnd();
    assert(warnings==w+1 && strstr(last_line,"Book font: no memory for it; the menu font is drawn."));
    for(i=0;i<3;i++){AW_UISmallBegin();assert(font==font_storage);AW_UISmallEnd();}
    assert(book_opens==1 && warnings==w+1);
    fail_all=0;
}
int main(int argc,char **argv) {
    char temporary[]="aw-uifont-XXXXXX",path[1024];int i,m14,m12,book;
    assert(argc==2);
    assert(mkdtemp(temporary));directory=temporary;
    assert(snprintf(path,sizeof(path),"%s/gfx",directory)<(int)sizeof(path));assert(!mkdir(path,0700));
    m14=awf("magic14.awf",14,5,3,0);m12=awf("magic12.awf",12,7,5,0);book=awf("book12.awf",12,11,4,0);
    awf("magic16.awf",16,9,6,1);
    for(i=0;i<256;i++)pal[i*3]=pal[i*3+1]=pal[i*3+2]=(byte)i;
    memset(frame,137,sizeof(frame));vid.width=320;vid.height=200;vid.rowbytes=320;vid.buffer=frame+2;
    AW_UIInit();
    initialize();   /* the fonts are read at the UI's first use, not at AW_UIInit */
    if(!strcmp(argv[1],"exact"))exact_case(m14,m12,book);
    else {assert(!strcmp(argv[1],"booknomem"));booknomem_case();}
    assert(frame[0]==137 && frame[1]==137 && frame[64002]==137 && frame[64003]==137);
    gone("magic14.awf");gone("magic12.awf");gone("magic16.awf");gone("book12.awf");
    assert(!rmdir(path));assert(!rmdir(directory));
    return 0;
}
