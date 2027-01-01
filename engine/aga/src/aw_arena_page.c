/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_arena_page.c: the Duel page of Extras > Vivec Arena (MULTIPLAYER-ARENA-DUEL-76): the approved picture of the page,
 * version 3.1, full screen, with its four buttons. The picture is id1/arena-duel.awb (config/arena-duel.awb: "AWB2",
 * 320, 200, 256 colours, one byte a pixel), shown as it is: with Host Duel selected the screen is the file's 64,000
 * pixels, nothing drawn over them but the pointer (the recorder's line waits: AW_ArenaPageDrawn). For the other
 * buttons the light moves as the picture's own drawing module moves it: the pixels of the button are looked up in the
 * picture again, in the pens of the lit and the unlit lettering, always from the clean picture.
 * tests/test_arena_page.py compares every one of the four screens with that module's. The grey network socket and its
 * TCP/IP label are part of the picture and no button.
 *
 * The picture has colours of its own. While it is shown the screen goes through its palette (AW_ArenaPagePalette, asked
 * by aw_ui.c AW_UIMenuPalette), so nothing of the interface is drawn over it and the pointer's colours are matched to it.
 * The frame in which the screen changes between the picture and anything else goes through black: the old pixels are
 * still on the display when the new palette is loaded, and the picture's first colour is a light one.
 *
 * Memory: one block (the file and three tables, 65,547 bytes) from the page's opening to its closing; nothing before and
 * after but the pointer to it. An image without the file, a damaged one or no memory: the page does not open, the console
 * says why, and the menu's rows start the duel without it (aw_menu.c). */
#include "quakedef.h"
#include "aw_tryalloc.h"
#include "aw_arena_menu.h"

#define PAGE_FILE "arena-duel.awb"
#define PAGE_W 320
#define PAGE_H 200
#define PAGE_HEAD 8
#define PAGE_BYTES (PAGE_HEAD+768+PAGE_W*PAGE_H)

int AW_UICursorColours(byte *used);                        /* aw_ui.c: the colours the pointer's art uses */
int AW_UICursorMapped(int x,int y,const byte *colours);    /* ... and the pointer drawn through a table of them */
byte *AW_UIBlackPalette(void);                             /* ... and 256 times black */

typedef struct{
    byte file[PAGE_BYTES];
    byte idle[256],active[256],cursor[256];   /* the picture's colour of each: unlit, lit, and the pointer's */
    byte black,gold,light;
} arena_page_t;
static arena_page_t *page;
static int above;             /* the upper button the keys come back to from the lower two */
static int shown,changed;     /* the last frame drawn was the picture; the frame that changed it (host_framecount) */
static int drawn;             /* the picture is on the screen this frame: cleared before anything is drawn, set by the draw */

/* Host Duel, Join Duel, Setup, Back: where the picture has them */
static const short buttons[AW_ARENA_BUTTONS][4]={{4,152,155,22},{161,152,155,22},{203,179,53,16},{261,179,54,16}};

/* the picture's colour nearest to R G B, the first of equals */
static int nearest(int r,int g,int b){
    const byte *p=page->file+PAGE_HEAD;int i,d,k,at=0,best=0x7fffffff;
    for(i=0;i<256;i++,p+=3){
        d=p[0]-r;k=d*d;if(k>=best)continue;
        d=p[1]-g;k+=d*d;if(k>=best)continue;
        d=p[2]-b;k+=d*d;
        if(k<best){best=k;at=i;if(!k)break;}
    }
    return at;
}
static void mark(byte *used,int button,int x,int y,int w,int h){
    const byte *p=page->file+PAGE_HEAD+768;int i,j;
    if(button>=0){x=buttons[button][0];y=buttons[button][1];w=buttons[button][2];h=buttons[button][3];}
    for(j=y;j<y+h;j++)for(i=x;i<x+w;i++)used[p[j*PAGE_W+i]]=1;
}
/* The pens of the two kinds of lettering, for the colours that lie under it (the lettering of Host Duel, which goes out,
 * and the other three buttons, which light up), and the pointer's colours. */
static void tables(void){
    byte used[256];const byte *p;int i,l,d;
    memset(used,0,sizeof(used));mark(used,-1,48,155,75,16);
    for(i=0;i<256;i++)if(used[i]){
        p=page->file+PAGE_HEAD+i*3;l=p[0]+p[1]+p[2];d=(l-114)*100/458;
        if(d<0)d=0;
        if(d>100)d=100;
        page->idle[i]=(byte)nearest(d*200/100,d*137/100,d*88/100);
    }
    memset(used,0,sizeof(used));for(i=1;i<AW_ARENA_BUTTONS;i++)mark(used,i,0,0,0,0);
    for(i=0;i<256;i++)if(used[i]){
        p=page->file+PAGE_HEAD+i*3;d=(p[0]+p[1]+p[2])*100/426;
        if(d>100)d=100;
        page->active[i]=(byte)nearest(48+d*202/100,36+d*161/100,22+d*118/100);
    }
    memset(used,0,sizeof(used));
    if(AW_UICursorColours(used) && host_basepal)for(i=0;i<256;i++)if(used[i])
        page->cursor[i]=(byte)nearest(host_basepal[i*3],host_basepal[i*3+1],host_basepal[i*3+2]);
    page->black=(byte)nearest(0,0,0);page->gold=(byte)nearest(242,176,82);page->light=(byte)nearest(255,220,140);
}
int AW_ArenaPageHeld(void){return page!=NULL;}
int AW_ArenaPageOpen(void){
    static const byte head[PAGE_HEAD]={'A','W','B','2',PAGE_W&255,PAGE_W>>8,PAGE_H,0};
    FILE *f=NULL;int n;const char *why=NULL;
    if(page)return 1;
    if((int)vid.width!=PAGE_W || (int)vid.height!=PAGE_H || !vid.buffer)why="the screen is not 320 by 200";
    else{
        n=COM_FOpenFile(PAGE_FILE,&f);
        if(!f)why="this image has no " PAGE_FILE;
        else if(n!=PAGE_BYTES)why=PAGE_FILE " is damaged";
        else if((page=(arena_page_t *)AW_TryMalloc(sizeof(*page)))==NULL)why="no memory for it";
        else if(fread(page->file,1,PAGE_BYTES,f)!=PAGE_BYTES || memcmp(page->file,head,PAGE_HEAD)){
            free(page);page=NULL;why=PAGE_FILE " is damaged";
        }
        if(f)fclose(f);
    }
    if(!page){Con_Printf("Vivec Arena: the Duel page is not shown: %s.\n",why);return 0;}
    tables();return 1;
}
void AW_ArenaPageClose(void){if(page){free(page);page=NULL;}}
void AW_ArenaPageCovered(void){shown=changed=0;}
int AW_ArenaPageDrawn(void){return drawn;}

void AW_ArenaPageButton(int button,int *x,int *y,int *w,int *h){
    const short *b=buttons[button];*x=b[0];*y=b[1];*w=b[2];*h=b[3];
}
int AW_ArenaPageHit(int x,int y){
    int i;
    for(i=0;i<AW_ARENA_BUTTONS;i++){
        const short *b=buttons[i];
        if(x>=b[0] && x<b[0]+b[2] && y>=b[1] && y<b[1]+b[3])return i;
    }
    return -1;
}
int AW_ArenaPageMove(int button,int key){
    if(button<2)above=button;
    if(key==K_UPARROW || key==K_DOWNARROW)return button<2?2:above;
    if(key==K_LEFTARROW || key==K_RIGHTARROW)return button^1;
    return (button+1)%AW_ARENA_BUTTONS;   /* Tab */
}
static void fill(int x,int y,int w,int h,int c){
    for(;h>0;h--,y++)memset(vid.buffer+y*(int)vid.rowbytes+x,c,(size_t)w);
}
/* the marks of a lit small button: a triangle with its gold base at X, pointing left (-1) or right (1) */
static void arrow(int x,int y,int side){
    int i;for(i=0;i<3;i++)fill(x+side*i,y-2+i,1,5-2*i,i?page->light:page->gold);
}
void AW_ArenaPageDraw(int button){
    const byte *from,*art=page->file+PAGE_HEAD+768;byte *to;const short *b;int i,j;
    drawn=1;
    for(j=0;j<PAGE_H;j++)memcpy(vid.buffer+j*(int)vid.rowbytes,art+j*PAGE_W,PAGE_W);
    if(button<=0 || button>=AW_ARENA_BUTTONS)return;   /* as painted: Host Duel */
    /* Host Duel goes out: its frame is Join Duel's (157 to the right), its lettering in the unlit pens */
    b=buttons[0];
    for(j=b[1];j<b[1]+b[3];j++){
        from=art+j*PAGE_W;to=vid.buffer+j*(int)vid.rowbytes;
        for(i=b[0];i<b[0]+b[2];i++){
            if(j<155 || j>170 || i<7 || i>156)to[i]=from[i+157];
            else to[i]=i>=48 && i<=122?page->idle[from[i]]:page->black;
        }
    }
    /* the chosen one lights up: Join Duel in Host Duel's painted frame, the small ones with the two marks */
    b=buttons[button];
    for(j=b[1];j<b[1]+b[3];j++){
        from=art+j*PAGE_W;to=vid.buffer+j*(int)vid.rowbytes;
        for(i=b[0];i<b[0]+b[2];i++)
            to[i]=button==1 && (i<200 || i>278 || j<155 || j>170)?from[i-157]:page->active[from[i]];
    }
    if(button>1){arrow(b[0]+5,186,-1);arrow(b[0]+b[2]-6,186,1);}
}
void AW_ArenaPageCursor(int x,int y){
    if(AW_UICursorMapped(x,y,page->cursor))return;
    AW_UIFill(x,y,2,6,page->light);AW_UIFill(x,y,6,2,page->light);   /* AmiWind's own, as the menu draws it */
}
void AW_ArenaPageFrame(int on){
    on=on && page;drawn=0;
    if(on!=shown)changed=host_framecount+1;
    shown=on;
}
byte *AW_ArenaPagePalette(void){
    if(changed==host_framecount+1)return AW_UIBlackPalette();
    return shown && page?page->file+PAGE_HEAD:NULL;
}
