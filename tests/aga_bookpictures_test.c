/* SPDX-License-Identifier: GPL-2.0-or-later
 * BOOK-PICTURE-MARKER-SHOWN-67: a book's pictures in the real reader (aw_reader.c), with the image's files written here
 * as tools/prepare_books.py and tools/build_aga.py install_books write them: books.awb with card lines (MARK, the
 * picture's number as three digits, the card's text), bookart/NNN.awm (a map's lettered view, 320x200 AWI1) and
 * bookart/NNN.awi (the original art at its own size, AWI1). The page shows each card where its picture was and lays a
 * card out whole on one page; Tab or a click on a card shows its picture full screen (the lettered view first), Tab
 * switches a map between its lettered view and its original art, the arrows move a picture larger than the screen,
 * Page Up and Down show the page's other pictures, Esc, Enter or a click go back to the same page with the book
 * still open; the picture is read when it is shown and freed when the view or the book closes; a missing picture, a
 * file that is not one and a refused allocation each leave the page shown with the reason on the card; the
 * information box shows a card as its text in brackets; dbg reader status, view, original and back do the same for a
 * script.
 * READING-PAPER-BACKGROUNDS-75 (D3): since v0.0.75-dev13 the reader lays a book out on two facing pages a screen, in
 * the journal's rows (tests/aga_reader_paper_test.c), its lines drawn as lines (no title above them since v0.0.76-dev3,
 * READER-TITLE-SHOWN-TWICE-76) and its keys in the console's
 * letters, so the text boxes recorded here are the cards' and the view's alone; a click on a page outside the cards
 * turns the pages (its left half back). The cards on the paper, case by case: tests/aga_reader_cards_test.c. */
#include "quakedef.h"
#include "aw_character.h"
#include "aw_levelup.h"
#include "aw_inventory.h"
#include "aw_iteminfo.h"
#include "aw_textdef.h"
#include <assert.h>
#include <stdarg.h>
#include <sys/stat.h>

keydest_t key_dest=key_game;
static byte screen[320*200];
viddef_t vid;
int (*aw_book_reader)(unsigned reference);
int (*aw_worldui_read)(const char *id);
int (*aw_worldui_in_combat)(void);
int AW_PlayerInCombat(void){return 0;}
int AW_LevelupBookRead(const char *id){(void)id;return 0;}
void IN_AWClearButtons(void){}
int AW_UIColor(int r,int g,int b){return r==255 && g==255 && b==255?254:r+g+b?1:201;}
void AW_UIFill(int x,int y,int w,int h,int c){(void)x;(void)y;(void)w;(void)h;(void)c;}
/* the text boxes drawn since the last clear: the cards' lines and the view's key line */
static char boxes[1024];
void AW_UITextBox(int x,int y,int w,int h,const char *s,int c){
    (void)x;(void)y;(void)w;(void)h;(void)c;
    if(strlen(boxes)+strlen(s)+2<sizeof(boxes)){strcat(boxes,s);strcat(boxes,"|");}
}
void AW_UIBookBegin(void){}
void AW_UIBookEnd(void){}
const char *AW_UILine(const char *p,int width,char *out,int size){
    int n=0;(void)width;
    while(p[n] && p[n]!='\n' && p[n]!='\f' && n<size-1){out[n]=p[n];n++;}
    out[n]=0;p+=n;
    if(*p=='\n')p++;
    return p;
}
int AW_PlacedBook(unsigned reference,char *id,int *owned){
    if(reference!=1)return 0;
    strcpy(id,"bk_map");*owned=0;return 1;
}
static int taken;
int AW_PlacedTake(unsigned reference){(void)reference;taken++;return 1;}
void AW_ReaderInit(void);
void AW_ReaderMouse(int dx,int dy);
void AW_TextDefinesPlayer(aw_textdef_values_t *v){memset(v,0,sizeof(*v));}
int AW_TextDefines(char *out,int capacity,const char *source,const aw_textdef_values_t *v){
    (void)v;snprintf(out,capacity,"%s",source);return 1;
}
int COM_FOpenFile(char *name,FILE **file){
    FILE *f=fopen(name,"rb");long n;
    *file=NULL;
    if(!f)return -1;
    fseek(f,0,SEEK_END);n=ftell(f);fseek(f,0,SEEK_SET);
    *file=f;return (int)n;
}
static char said[512];
void Con_Printf(char *fmt,...){
    va_list a;va_start(a,fmt);vsnprintf(said,sizeof(said),fmt,a);va_end(a);fputs(said,stderr);
}
static xcommand_t reader_handler;static char *words[3];static int word_count;
void Cmd_AddCommand(char *name,xcommand_t function){if(!strcmp(name,"aw_reader"))reader_handler=function;}
int Cmd_Argc(void){return word_count;}
char *Cmd_Argv(int arg){return arg<word_count?words[arg]:"";}
static void dbg_reader(char *word,char *n){
    words[0]="aw_reader";words[1]=word;words[2]=n;word_count=n?3:word?2:1;said[0]=0;
    assert(reader_handler);reader_handler();
}
/* the allocations: every one counted; FAIL_OVER > 0 refuses one of that many bytes or more (a picture's, never a
 * book's), as AW_TryMalloc refuses when exec has no block for it */
void *__real_malloc(size_t size);
static long live;static size_t fail_over;
void *__wrap_malloc(size_t size){
    if(fail_over && size>=fail_over)return NULL;
    live++;return __real_malloc(size);
}
void __real_free(void *p);
void __wrap_free(void *p){if(p)live--;__real_free(p);}

static void write_file(const char *name,const void *data,size_t size){
    FILE *f=fopen(name,"wb");
    assert(f && fwrite(data,1,size,f)==size);fclose(f);
}
static void put32(unsigned char *p,unsigned long v){p[0]=v&255;p[1]=(v>>8)&255;p[2]=(v>>16)&255;p[3]=(v>>24)&255;}
/* books.awb: bk_map (a map, then a picture with no lettered view, on page 1; a third card that no longer fits on the
 * page after its lines starts the next page, whole), bk_gone (a card whose picture the image does not have).
 * READING-PAPER-BACKGROUNDS-75 (D3): on the open book page 1 (the left page) ends at Three (156) and page 2 (the right
 * page) holds Four to Thirteen (26 to 152), so the third card (its rows 166 and 180, past the last row 166) starts
 * page 3, the next screen's left page, whole: Eight to Twelve were added to fill page 2 as Seven filled it on the one
 * white page of 8 lines, and Thirteen since no title heads page 1 (READER-TITLE-SHOWN-TWICE-76: Intro line. at 26) */
static const char map_text[]="A Map\nIntro line.\n\n\x1c" "000Map: The Empire\n\nAfter the map.\n\x1c" "001Picture\n"
                             "One\nTwo\nThree\nFour\nFive\nSix\nSeven\nEight\nNine\nTen\nEleven\nTwelve\nThirteen\n\x1c"
                             "002Map: Balmora\nThe end.";
static const char gone_text[]="Gone\n\x1c" "007Picture\nBad\n\x1c" "008Picture";
static void write_books(void){
    static const char *ids[2]={"bk_gone","bk_map"};
    const char *texts[2]={gone_text,map_text};
    unsigned char out[2048];size_t at=8+32+2*40;int i;
    memset(out,0,sizeof(out));
    memcpy(out,"AWB1",4);put32(out+4,2);memcpy(out+8,"Take",4);memcpy(out+24,"Close",5);
    for(i=0;i<2;i++){
        unsigned char *row=out+40+i*40;size_t n=strlen(texts[i]);
        strcpy((char *)row,ids[i]);put32(row+32,(unsigned long)at);put32(row+36,(unsigned long)n);
        memcpy(out+at,texts[i],n);at+=n;
    }
    write_file("books.awb",out,at);
}
/* an AWI1 picture W x H whose pixel (x, y) is SEED + x * 3 + y * 7 (mod 256) */
static byte pixel(int seed,int x,int y){return (byte)(seed+x*3+y*7);}
static void write_picture(const char *name,int w,int h,int seed,int bytes){
    byte *p=(byte *)calloc(1,8+(size_t)w*h);int x,y;
    memcpy(p,"AWI1",4);p[4]=w&255;p[5]=w>>8;p[6]=h&255;p[7]=h>>8;
    for(y=0;y<h;y++)for(x=0;x<w;x++)p[8+y*w+x]=pixel(seed,x,y);
    write_file(name,p,bytes?(size_t)bytes:8+(size_t)w*h);free(p);
}
/* the screen shows picture SEED (W wide) from (X0, Y0) in a CW x CH window at (DX, DY) */
static int shows(int seed,int x0,int y0,int cw,int ch,int dx,int dy){
    int x,y;
    for(y=0;y<ch;y++)for(x=0;x<cw;x++)if(screen[(dy+y)*320+dx+x]!=pixel(seed,x0+x,y0+y))return 0;
    return 1;
}
static void draw(void){boxes[0]=0;memset(screen,0,sizeof(screen));AW_ReaderDraw();}
static void key(int k){assert(AW_ReaderKey(k));}
static void mouse_to(int x,int y){AW_ReaderMouse(-1000,-1000);AW_ReaderMouse(x,y);}

int main(void)
{
    long before;char *info;
    vid.buffer=screen;vid.rowbytes=320;vid.width=320;vid.height=200;
    mkdir("bookart",0777);write_books();
    write_picture("bookart/000.awm",320,200,11,0);    /* the Empire's lettered view */
    write_picture("bookart/000.awi",512,256,50,0);    /* its original art */
    write_picture("bookart/001.awi",64,32,90,0);      /* a picture smaller than the screen */
    write_picture("bookart/002.awm",320,200,13,0);
    write_picture("bookart/002.awi",512,256,70,0);
    write_picture("bookart/008.awi",64,32,1,100);     /* not a picture: its size is not its header's */
    AW_ReaderDraw();AW_ReaderInit();
    assert(aw_book_reader && aw_worldui_read && aw_worldui_book_text);
    before=live;

    /* 1. the pages: page 1 holds both cards of the first part (2 lines each); page 2 is full after its lines, so the
     *    third card does not fit after them and starts page 3 whole. D3: pages 1 and 2 are one screen, the arrow turns
     *    both, so the first one shows page 3 and the second has no page to go to */
    assert(aw_worldui_read("bk_map"));
    dbg_reader("status",NULL);assert(!strcmp(said,"reader: picture 2 of the page: \"Picture\" (picture 001)\n"));
    draw();assert(!strcmp(boxes,"Map: The Empire|Tab: View|Picture|Tab: View|"));
    key(K_RIGHTARROW);dbg_reader("status",NULL);
    assert(!strcmp(said,"reader: picture 1 of the page: \"Map: Balmora\" (picture 002)\n"));
    key(K_RIGHTARROW);dbg_reader("status",NULL);
    assert(!strcmp(said,"reader: picture 1 of the page: \"Map: Balmora\" (picture 002)\n"));
    draw();assert(!strcmp(boxes,"Map: Balmora|Tab: View|"));
    key(K_LEFTARROW);key(K_LEFTARROW);

    /* 2. Tab shows the page's first picture: the map's lettered view, the whole screen, nothing else; its keys named */
    key(K_TAB);dbg_reader("status",NULL);assert(!strcmp(said,"reader: shown: picture 000, lettered map 320x200 at 0,0\n"));
    assert(live==before+2);                            /* the book and the picture */
    draw();assert(shows(11,0,0,320,200,0,0));
    assert(!strcmp(boxes,"Tab: Original  PgUp/PgDn: Pictures  Esc: Back|"));
    /* Tab: its original art, centred, the keys' line under it; the arrows (40 pixels a press, the original's scroll
     * step) and the wheel move it to its edges and no further */
    key(K_TAB);dbg_reader("status",NULL);assert(!strcmp(said,"reader: shown: picture 000, original art 512x256 at 96,35\n"));
    assert(live==before+2);                            /* the lettered view freed before the original was read */
    draw();assert(shows(50,96,35,320,186,0,0));
    assert(!strcmp(boxes,"Tab: Map  Arrows: Move  PgUp/PgDn: Pictures  Esc: Back|"));
    key(K_RIGHTARROW);key('d');key(K_RIGHTARROW);key(K_RIGHTARROW);key(K_DOWNARROW);key('s');key(K_DOWNARROW);
    dbg_reader("status",NULL);assert(!strcmp(said,"reader: shown: picture 000, original art 512x256 at 192,70\n"));
    draw();assert(shows(50,192,70,320,186,0,0));
    key(K_LEFTARROW);key('w');dbg_reader("status",NULL);
    assert(!strcmp(said,"reader: shown: picture 000, original art 512x256 at 152,30\n"));
    key(K_MWHEELUP);dbg_reader("status",NULL);assert(!strcmp(said,"reader: shown: picture 000, original art 512x256 at 152,0\n"));
    key(K_MWHEELDOWN);dbg_reader("status",NULL);
    assert(!strcmp(said,"reader: shown: picture 000, original art 512x256 at 152,40\n"));
    key(K_TAB);dbg_reader("status",NULL);assert(!strcmp(said,"reader: shown: picture 000, lettered map 320x200 at 0,0\n"));
    /* Page Down: the page's next picture, which has no lettered view: its original art, centred on the page's colour;
     * Tab does nothing there; Page Down at the page's last picture stays */
    key(K_PGDN);dbg_reader("status",NULL);assert(!strcmp(said,"reader: shown: picture 001, original art 64x32 at 0,0\n"));
    draw();assert(shows(90,0,0,64,32,128,77));
    assert(!strcmp(boxes,"PgUp/PgDn: Pictures  Esc: Back|"));
    key(K_TAB);key(K_PGDN);dbg_reader("status",NULL);assert(strstr(said,"picture 001, original art 64x32"));
    key(K_PGUP);dbg_reader("status",NULL);assert(strstr(said,"picture 000, lettered map"));

    /* 3. Esc goes back to the same page with the book open and the picture freed; so do Enter and a click, which
     *    would take or close the book on the page; a letter is no view key (PROMPT-KEYS-BOUND-75), on the page or in
     *    the view */
    key(K_ESCAPE);assert(AW_ReaderActive() && live==before+1);
    dbg_reader("status",NULL);assert(!strcmp(said,"reader: picture 2 of the page: \"Picture\" (picture 001)\n"));
    key(K_TAB);key(K_ENTER);assert(AW_ReaderActive() && live==before+1);
    key('v');assert(AW_ReaderActive() && live==before+1);dbg_reader("status",NULL);assert(strstr(said,"picture 2 of"));
    key(K_TAB);key('v');key('V');assert(live==before+2);key(K_MOUSE1);assert(AW_ReaderActive() && live==before+1);
    /* a click on the second card shows it; a click on the page outside the cards does what it did. D3: the second card
     *    is on the left page, rows 100 and 114 (its frame 22,88 to 148,113 with this fixture's baseline of 10), and
     *    a click outside the cards on the left page's half turns back, which on page 1 is nothing */
    mouse_to(80,100);key(K_MOUSE1);dbg_reader("status",NULL);assert(strstr(said,"shown: picture 001"));
    key(K_ESCAPE);mouse_to(80,20);key(K_MOUSE1);assert(AW_ReaderActive());
    dbg_reader("status",NULL);assert(!strcmp(said,"reader: picture 2 of the page: \"Picture\" (picture 001)\n"));
    /* closing the book while a picture is shown frees both */
    key(K_TAB);key(K_ESCAPE);key(K_TAB);dbg_reader("close",NULL);assert(!AW_ReaderActive() && live==before);

    /* 4. a placed book: E still takes it, a click on a card shows the picture instead of turning the page. D3: the
     *    first card's rows are 49 and 63 (its frame 22,37 to 148,62) */
    assert(aw_book_reader(1));mouse_to(80,49);key(K_MOUSE1);
    dbg_reader("status",NULL);assert(strstr(said,"shown: picture 000"));
    key('e');assert(AW_ReaderActive() && !taken);       /* a key the view does not use: nothing */
    key(K_ESCAPE);dbg_reader("status",NULL);assert(strstr(said,"\"Picture\" (picture 001)"));
    key('e');assert(!AW_ReaderActive() && taken==1 && live==before);

    /* 5. refusals: no file, not a picture, no memory: the page stays, the card names why, nothing is held */
    assert(aw_worldui_read("bk_gone"));
    key(K_TAB);assert(AW_ReaderActive() && live==before+1);draw();
    assert(!strcmp(boxes,"Picture|Not in this image|Picture|Tab: View|"));   /* D3: the cards' boxes alone */
    dbg_reader("view","2");assert(!strcmp(said,"reader: view: FAILED: picture 008 \"Picture\": not in this image\n"));
    dbg_reader("view","3");assert(!strcmp(said,"reader: view: FAILED: no picture 3 on page 1 (2 there)\n"));
    dbg_reader("close",NULL);
    assert(aw_worldui_read("bk_map"));fail_over=60000;key(K_TAB);assert(AW_ReaderActive() && live==before+1);
    draw();assert(!strcmp(boxes,"Map: The Empire|No memory to show it|Picture|Tab: View|"));
    dbg_reader("view",NULL);assert(!strcmp(said,"reader: view: FAILED: picture 000 \"Map: The Empire\": no memory to show it\n"));
    /* the lettered view fits, the original does not: Tab keeps the lettered view */
    fail_over=100000;dbg_reader("view","1");assert(!strcmp(said,"reader: view: done: picture 000, lettered map 320x200 at 0,0\n"));
    key(K_TAB);dbg_reader("status",NULL);assert(strstr(said,"shown: picture 000, lettered map"));
    dbg_reader("original",NULL);assert(!strcmp(said,"reader: original: FAILED: picture 000: no memory to show it\n"));
    fail_over=0;

    /* 6. dbg reader view, original, back */
    dbg_reader("original",NULL);assert(!strcmp(said,"reader: original: done: picture 000, original art 512x256 at 96,35\n"));
    dbg_reader("back",NULL);assert(!strcmp(said,"reader: back: done: page 1 of 3\n") && live==before+1);
    dbg_reader("back",NULL);assert(!strcmp(said,"reader: back: FAILED: no picture is shown\n"));
    dbg_reader("view","2");assert(!strcmp(said,"reader: view: done: picture 001, original art 64x32 at 0,0\n"));
    dbg_reader("bogus",NULL);
    assert(!strcmp(said,"reader: usage: dbg reader [status / take / close / view N / original / back]\n"));
    dbg_reader("close",NULL);assert(!AW_ReaderActive() && live==before);
    dbg_reader("view",NULL);assert(!strcmp(said,"reader: view: FAILED: no book or scroll is open\n"));

    /* 7. the information box: a card as its text in brackets, on its own line */
    info=aw_worldui_book_text("bk_map");
    assert(info && strstr(info,"Intro line.\n\n[Map: The Empire]\n\nAfter the map.\n[Picture]\nOne\n"));
    assert(strstr(info,"\n[Map: Balmora]\nThe end.") && !strchr(info,28));
    free(info);assert(live==before);
    puts("book pictures ok: cards laid out whole, the lettered view, the original art moved to its edges, the other "
         "pictures, back to the same page, refusals named, nothing held after");
    return 0;
}
