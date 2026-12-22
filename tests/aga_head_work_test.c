/* SPDX-License-Identifier: GPL-2.0-or-later
 * The character screen's head preview (aw_head.c), its workspace (ENGINE-STATIC-BUFFER-AUDIT-75): one block taken by
 * the first load after a clear, kept while faces and hair are cycled (no allocation there, none in a draw), given back
 * by the clear; refused memory makes the load fail and say so with nothing opened or lost; the picture drawn is the
 * same as the static buffers drew (its hash from the base commit). Synthetic meshes only. The fixture sees malloc and
 * free (linked with --wrap=malloc,--wrap=free). */
#include "quakedef.h"
#include "aw_character.h"
#include <assert.h>
#include <stdarg.h>
viddef_t vid;
static byte screen[200*320];
static int opens,bad_header,boxes;
static byte asset[6+480*82];
/* a head file: N faces, each 3 corners (x y z, 1/512 units) then 8x8 texels, from the id */
static int make(int id,int n)
{
    int i,j;unsigned v=(unsigned)id*2654435761u+12345u;
    memcpy(asset,bad_header?"BAD!":"AWH1",4);asset[4]=(byte)(n&255);asset[5]=(byte)(n>>8);
    for(i=0;i<n;i++){
        byte *p=asset+6+i*82;
        for(j=0;j<9;j++){short s;v=v*1103515245u+12345u;s=(short)((int)((v>>16)%8192)-4096+(j%3==2?id*64:0));
            p[j*2]=(byte)(s&255);p[j*2+1]=(byte)((unsigned short)s>>8);}
        for(j=0;j<64;j++){v=v*1103515245u+12345u;p[18+j]=(byte)(16+(v>>24)%200);}
    }
    return 6+n*82;
}
int COM_FOpenFile(char *path,FILE **file){
    int id=-1,size;assert(sscanf(path,"character/h%d.awh",&id)==1 && id>=0 && id<384);
    opens++;*file=tmpfile();assert(*file);
    size=make(id,40+id%7*60);
    assert(fwrite(asset,1,size,*file)==(size_t)size);rewind(*file);
    return size;
}
void CDAudio_Update(void){}
void S_ExtraUpdate(void){}
static char said[256];
void Con_Printf(char *fmt,...){va_list ap;va_start(ap,fmt);vsnprintf(said,sizeof said,fmt,ap);va_end(ap);}
int AW_UIColor(int r,int g,int b){return (r+g+b)&255;}
void AW_UIFill(int x,int y,int w,int h,int c){int i,j;for(j=0;j<h;j++)for(i=0;i<w;i++)screen[(y+j)*320+x+i]=(byte)c;}
void AW_UITextBox(int x,int y,int w,int h,const char *t,int c){(void)x;(void)y;(void)w;(void)h;(void)c;
    assert(!strcmp(t,"Preview unavailable"));boxes++;}

void *__real_malloc(size_t n);void __real_free(void *p);
static void *held[4];static size_t held_size[4];static int live,asked,refusing;
void *__wrap_malloc(size_t n){
    void *p;int i;
    if(n<4096)return __real_malloc(n);
    asked++;if(refusing)return NULL;
    p=__real_malloc(n);
    for(i=0;p && i<4;i++)if(!held[i]){held[i]=p;held_size[i]=n;live++;break;}
    return p;
}
void __wrap_free(void *p){int i;for(i=0;p && i<4;i++)if(held[i]==p){held[i]=NULL;live--;}__real_free(p);}

static unsigned long picture(void)
{
    unsigned long h=2166136261ul;int x,y;
    for(y=34;y<34+122;y++)for(x=201;x<201+108;x++)h=(h^screen[y*320+x])*16777619ul&0xfffffffful;
    return h;
}
static unsigned long draw(float angle)
{
    memset(screen,0,sizeof screen);boxes=0;AW_HeadDraw(201,34,108,122,angle);return picture();
}

int main(int argc,char **argv)
{
    unsigned long first,second;int asked_then;
    vid.buffer=screen;vid.rowbytes=320;vid.width=320;vid.height=200;
    if(argc>1 && !strcmp(argv[1],"picture")){   /* the pictures alone (run on the base commit for the hashes) */
        assert(AW_HeadLoad(3,10));first=draw(.7f);second=draw(2.1f);
        printf("head picture %08lx %08lx\n",first,second);return 0;
    }
    /* no preview: the box says so, nothing is taken */
    draw(0);assert(boxes==1 && live==0 && asked==0);
    /* the first load takes the one block: the depth buffer and both slots at their largest */
    assert(AW_HeadLoad(3,10) && opens==2 && live==1 && asked==1);
    assert(held_size[0]==108*122*sizeof(short)+2*(6+480*82));
    first=draw(.7f);assert(!boxes && asked==1);
    second=draw(2.1f);assert(!boxes && asked==1 && second!=first);
    printf("head picture %08lx %08lx\n",first,second);
    /* the same pictures as the static buffers drew on the base commit 336e02e83 (this fixture's "picture" run there) */
    assert(first==0xd5d171f1ul && second==0xf7da8e74ul);
    /* cycling faces and hair: files read, nothing allocated; the same face again reads nothing */
    assert(AW_HeadLoad(5,10) && AW_HeadLoad(5,11) && AW_HeadLoad(6,12) && opens==6 && asked==1 && live==1);
    assert(AW_HeadLoad(6,12) && opens==6);
    /* memory gone while the screen is up: cycling still works (nothing to allocate), the shown preview is the new one */
    refusing=1;assert(AW_HeadLoad(3,10) && opens==8 && asked==1);assert(draw(.7f)==first);refusing=0;
    /* a bad file: that slot is empty, as before; the workspace stays */
    bad_header=1;assert(!AW_HeadLoad(4,10) && live==1);bad_header=0;draw(0);assert(boxes==1);
    /* the clear gives it back, and a draw then takes nothing */
    AW_HeadClear();assert(live==0);draw(0);assert(boxes==1 && asked==1);
    /* refused memory: the load says so and fails, nothing opened; the memory back: it loads */
    refusing=1;said[0]=0;asked_then=asked;opens=0;
    assert(!AW_HeadLoad(3,10) && !opens && asked==asked_then+1 && live==0 && strstr(said,"no memory") && strstr(said,"105084"));
    draw(0);assert(boxes==1);
    refusing=0;assert(AW_HeadLoad(3,10) && opens==2 && live==1);assert(draw(.7f)==first);
    /* a decode with nothing held takes the workspace; a refused one fails */
    AW_HeadClear();make(9,100);assert(AW_HeadDecode(0,asset,6+100*82) && live==1);
    AW_HeadClear();refusing=1;assert(!AW_HeadDecode(0,asset,6+100*82) && live==0);refusing=0;
    AW_HeadClear();assert(live==0);
    puts("head preview workspace passed");
    return 0;
}
