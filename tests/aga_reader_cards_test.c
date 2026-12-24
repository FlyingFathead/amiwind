/* SPDX-License-Identifier: GPL-2.0-or-later
 * READING-PAPER-BACKGROUNDS-75 (D3) with BOOK-PICTURE-MARKER-SHOWN-67: a picture's card on the paper, the real reader
 * (aw_reader.c) with stubs that record what it draws (synthetic texts and pictures written here; no game data). Up to
 * the two were joined (v0.0.75-dev13) a card had one place, on the one white page: x 40, 240 wide, from row 37 + 14 a
 * line; on the open book it would have crossed the gutter, and the page halves (D3: a click turns the pages) were not
 * there to take its click. One case a run, the argument (tests/test_book_pictures.py runs each):
 *  left    a card on a book's left page: framed in the left page's column (x 22, 127 wide) from 2 pixels above its
 *          first row's letters, 26 high, its text and "Tab: View" in its two rows, the next line two rows below it; Tab
 *          shows its picture on the game's palette (the reader's palette hook answers none while a picture is shown,
 *          the paper's again back on the page);
 *  right   a card on the right page (x 171, 129 wide): one whose second row would pass the left page's last row starts
 *          the right page whole; Tab with the screen's only card on the right page shows it, and so does a click on it,
 *          which turns no page;
 *  scroll  a card on a scroll (the books.awb scroll flag: x 25, 271 wide, from row 31, one page a screen): one whose
 *          second row would pass the scroll's last row starts the next page whole;
 *  click   a card on each page: Tab shows the left page's, Page Down then the right page's; a click on a card on either
 *          page shows that card (to its frame's last pixel, not one past it), a click in the view goes back to the same
 *          pages, a click on a page half outside the cards turns two pages, a click on a button is the button's.
 * Since v0.0.76-dev3 no book or scroll shows its name above its text (READER-TITLE-SHOWN-TWICE-76): a first page's
 * lines start at its first line's row, and each case has the one line more that keeps its card from fitting. */
#include "quakedef.h"
#include "aw_inventory.h"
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
byte *(*aw_reader_palette)(void);   /* aw_ui.c's; the reader sets it at its first draw */
int AW_PlayerInCombat(void){return 0;}
int AW_LevelupBookRead(const char *id){(void)id;return 0;}
void IN_AWClearButtons(void){}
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
/* the console: every line since the last command */
static char said[2048];
void Con_Printf(char *fmt,...){
    va_list a;size_t n=strlen(said);
    va_start(a,fmt);vsnprintf(said+n,sizeof(said)-n,fmt,a);va_end(a);
}
static xcommand_t reader_handler;static char *words[3];static int word_count;
void Cmd_AddCommand(char *name,xcommand_t function){if(!strcmp(name,"aw_reader"))reader_handler=function;}
int Cmd_Argc(void){return word_count;}
char *Cmd_Argv(int arg){return arg<word_count?words[arg]:"";}
static void dbg_reader(char *word){words[0]="aw_reader";words[1]=word;word_count=2;said[0]=0;assert(reader_handler);reader_handler();}
int AW_PlacedBook(unsigned reference,char *id,int *owned){(void)reference;(void)id;(void)owned;return 0;}
int AW_PlacedTake(unsigned reference){(void)reference;return 1;}

/* ---- what the reader draws ---- */
int AW_UIColor(int r,int g,int b){return (r*3+g*5+b*7)%251;}
typedef struct {int x,y,w,h;char s[64];} drawn_t;
static drawn_t fills[512],boxes[32],lines[128];static int fills_n,boxes_n,lines_n;
void AW_UIFill(int x,int y,int w,int h,int c){
    (void)c;
    if(fills_n<512){fills[fills_n].x=x;fills[fills_n].y=y;fills[fills_n].w=w;fills[fills_n].h=h;fills_n++;}
}
void AW_UITextBox(int x,int y,int w,int h,const char *s,int c){
    (void)c;assert(boxes_n<32);
    boxes[boxes_n].x=x;boxes[boxes_n].y=y;boxes[boxes_n].w=w;boxes[boxes_n].h=h;
    snprintf(boxes[boxes_n].s,sizeof(boxes[0].s),"%s",s);boxes_n++;
}
void AW_UIText(int x,int y,const char *s,int c){
    (void)c;assert(lines_n<128);
    lines[lines_n].x=x;lines[lines_n].y=y;snprintf(lines[lines_n].s,sizeof(lines[0].s),"%s",s);lines_n++;
}
static int book_depth,book_pairs;
void AW_UIBookBegin(void){assert(!book_depth);book_depth=1;book_pairs++;}
void AW_UIBookEnd(void){assert(book_depth==1);book_depth=0;}
#define BASE 9
int AW_UIBaseline(void){return BASE;}
/* the font: 6 pixels a letter (aw_ui.c AW_UILine's rule, with that advance) */
const char *AW_UILine(const char *text,int width,char *out,int capacity){
    const char *p=text,*space=NULL;int used=0,pixels=0,word_used=0;
    if(capacity<2)return text;
    while(*p && *p!='\n' && used<capacity-1){if(pixels+6>width && used)break;
        if(*p==' '){space=p;word_used=used;} out[used++]=*p++;pixels+=6;}
    if(*p && *p!='\n' && space && word_used>0){used=word_used;p=space+1;}
    out[used]=0; if(*p=='\n')p++;else while(*p==' ')p++; return p;
}
void AW_ConsoleCharacter(int x,int y,int c){(void)x;(void)y;(void)c;}
int AW_ConsoleCharWidth(void){return 8;}
int AW_UICursor(int x,int y){(void)x;(void)y;return 1;}
void AW_UIInksShown(const unsigned long *rgb,int n){(void)rgb;(void)n;}
/* the paper: its art and bank (no word pictures: the buttons are their text) */
static int paper_open;
int AW_UIPaperOpen(void){paper_open=1;return 1;}
void AW_UIPaperClose(void){paper_open=0;}
int AW_UIPaperArt(const char *name,int x,int y){(void)name;(void)x;(void)y;return paper_open;}
int AW_UIPaperButton(const char *name,int state,int x,int y,int *w,int *h){
    (void)name;(void)state;(void)x;(void)y;(void)w;(void)h;return 0;
}
byte *AW_UIPaperPaletteInto(byte *out,const unsigned long *rgb,int n){(void)rgb;(void)n;return paper_open?out:NULL;}

static int drawn_pairs;
static void draw(void){
    fills_n=boxes_n=lines_n=0;book_pairs=0;
    AW_ReaderDraw();
    drawn_pairs=book_pairs;
}
/* at most one book font pair for the screen last drawn (checked after its places) */
static void one_pair(void){assert(!book_depth && drawn_pairs<=1);}
static const drawn_t *line(const char *s){int k;for(k=0;k<lines_n;k++)if(!strcmp(lines[k].s,s))return &lines[k];return NULL;}
static void line_at(const char *s,int x,int base){
    const drawn_t *d=line(s);
    if(!d || d->x!=x || d->y!=base-BASE)fprintf(stderr,"%s: want %d,%d got %d,%d\n",s,x,base,d?d->x:-1,d?d->y+BASE:-1);
    assert(d && d->x==x && d->y==base-BASE);
}
static int filled(int x,int y,int w,int h){
    int k;for(k=0;k<fills_n;k++)if(fills[k].x==x && fills[k].y==y && fills[k].w==w && fills[k].h==h)return 1;
    return 0;
}
static int boxed(const char *s,int x,int y,int w){
    int k;for(k=0;k<boxes_n;k++)if(!strcmp(boxes[k].s,s) && boxes[k].x==x && boxes[k].y==y && boxes[k].w==w)return 1;
    return 0;
}
/* a card TEXT framed at X, Y, W wide (26 high): the four sides, its text in its first row and the view key in its
 * second */
static void card_at(const char *text,int x,int y,int w){
    int ok=filled(x,y,w,1) && filled(x,y+25,w,1) && filled(x,y,1,26) && filled(x+w-1,y,1,26) &&
           boxed(text,x,y+1,w) && boxed("Tab: View",x,y+13,w);
    if(!ok){
        int k;fprintf(stderr,"card %s: want %d,%d,%d; boxes:",text,x,y,w);
        for(k=0;k<boxes_n;k++)fprintf(stderr," %s@%d,%d,%d",boxes[k].s,boxes[k].x,boxes[k].y,boxes[k].w);
        fputc('\n',stderr);
    }
    assert(ok);
}
static void mouse_to(int x,int y){AW_ReaderMouse(-1000,-1000);AW_ReaderMouse(x,y);}
static void key(int k){assert(AW_ReaderKey(k));}
static void put32(unsigned char *p,unsigned long v){p[0]=v&255;p[1]=(v>>8)&255;p[2]=(v>>16)&255;p[3]=(v>>24)&255;}
static void write_file(const char *name,const void *data,size_t size){
    FILE *f=fopen(name,"wb");
    assert(f && fwrite(data,1,size,f)==size);fclose(f);
}
/* books.awb as tools/prepare_books.py writes it: one text, ID, its entry's scroll flag (the length's top bit) SCROLL */
static void write_book(const char *id,const char *text,int scroll){
    static unsigned char out[4096];size_t at=8+32+40,n=strlen(text);
    memset(out,0,sizeof(out));
    memcpy(out,"AWB1",4);put32(out+4,1);memcpy(out+8,"Take",4);memcpy(out+24,"Close",5);
    strcpy((char *)out+40,id);put32(out+72,(unsigned long)at);put32(out+76,(unsigned long)n|(scroll?0x80000000UL:0));
    assert(at+n<sizeof(out));memcpy(out+at,text,n);
    write_file("books.awb",out,at+n);
}
/* picture NUMBER's original art: an AWI1 picture of 64 x 32 */
static void write_picture(int number){
    byte p[8+64*32];char name[24];
    memset(p,number+1,sizeof(p));memcpy(p,"AWI1",4);p[4]=64;p[5]=0;p[6]=32;p[7]=0;
    sprintf(name,"bookart/%03d.awi",number);write_file(name,p,sizeof(p));
}
/* a body of COUNT numbered lines PREFIX01 ... at O in OUT */
static int numbered(char *out,int size,int o,const char *prefix,int first,int count){
    int i;for(i=first;i<first+count;i++)o+=snprintf(out+o,size-o,"%s%02d\n",prefix,i);
    return o;
}

static void left_page(void){
    /* no title (Atlas), Intro at 26, the card's rows 40 and 54 (its frame from 40 - 9 - 2 = 29), After at 68 */
    write_book("bk_left","Atlas\nIntro\n\x1c" "000Map: The Empire\nAfter",0);
    assert(aw_worldui_read("bk_left"));draw();
    card_at("Map: The Empire",22,29,127);
    assert(!line("Atlas"));line_at("Intro",22,26);line_at("After",22,68);one_pair();
    assert(aw_reader_palette && aw_reader_palette());   /* the paper's palette on the page */
    dbg_reader("status");assert(strstr(said,"reader: picture 1 of the page: \"Map: The Empire\" (picture 000)\n"));
    /* Tab: the picture, on the game's palette; Esc: the same page, the paper's palette again */
    key(K_TAB);dbg_reader("status");assert(strstr(said,"reader: shown: picture 000, original art 64x32 at 0,0\n"));
    assert(!aw_reader_palette());
    draw();assert(screen[(100-7)*320+160]==1);one_pair();   /* the picture's pixels on the screen */
    key(K_ESCAPE);assert(AW_ReaderActive() && aw_reader_palette());
    draw();card_at("Map: The Empire",22,29,127);one_pair();
    dbg_reader("close");assert(!AW_ReaderActive());
}

static void right_page(void){
    static char text[1024];int o;
    /* the left page: L01 at 26 .. L10 at 152; the card would take 166 and 180, past the last row (166), so it starts
     * the right page whole: its rows 26 and 40 (frame from 15), R01 at 54 .. R09 at 166; R10 .. R20 on page 3
     * (26 .. 166), R21 on page 4 */
    o=snprintf(text,sizeof(text),"Second\n");o=numbered(text,sizeof(text),o,"L",1,10);
    o+=snprintf(text+o,sizeof(text)-o,"\x1c" "001Picture\n");o=numbered(text,sizeof(text),o,"R",1,21);
    write_book("bk_right",text,0);
    assert(aw_worldui_read("bk_right"));draw();
    card_at("Picture",171,15,129);
    line_at("L01",22,26);line_at("L10",22,152);line_at("R01",171,54);line_at("R09",171,166);assert(!line("R10"));
    one_pair();
    {int k;for(k=0;k<fills_n;k++)assert(!(fills[k].x==22 && fills[k].w==127));}   /* no card on the left page */
    dbg_reader("status");assert(strstr(said,"page 1 of 4") && strstr(said,"picture 1 of the page: \"Picture\" (picture 001)"));
    /* Tab: the screen's first card, the right page's */
    key(K_TAB);dbg_reader("status");assert(strstr(said,"shown: picture 001"));
    key(K_ESCAPE);
    /* a click on it shows it, and turns no page (the right page's half turns on outside the card) */
    mouse_to(235,27);key(K_MOUSE1);dbg_reader("status");assert(strstr(said,"page 1 of 4") && strstr(said,"shown: picture 001"));
    key(K_ESCAPE);dbg_reader("status");assert(strstr(said,"page 1 of 4") && !strstr(said,"shown:"));
    dbg_reader("close");assert(!AW_ReaderActive());
}

static void scroll_page(void){
    static char text[1024];int o;
    /* the scroll's rows: no title (Scroll), S01 at 31, the card's at 45 and 59 (frame from 34), S02 at 73 .. S07 at
     * 143; the next card would take 157 and 171, past the last row (158): page 2 starts with it (rows 31 and 45, frame
     * from 20), S08 at 59 */
    o=snprintf(text,sizeof(text),"Scroll\nS01\n\x1c" "000Map: The Empire\n");o=numbered(text,sizeof(text),o,"S",2,6);
    o+=snprintf(text+o,sizeof(text)-o,"\x1c" "002Picture\nS08");
    write_book("sc_cards",text,1);
    assert(aw_worldui_read("sc_cards"));draw();
    assert(!line("Scroll"));line_at("S01",25,31);line_at("S02",25,73);line_at("S07",25,143);assert(!line("S08"));
    card_at("Map: The Empire",25,34,271);one_pair();
    dbg_reader("status");assert(strstr(said,"page 1 of 2") && !strstr(said,"picture 2 of the page"));
    key(K_RIGHTARROW);draw();   /* one page a screen */
    card_at("Picture",25,20,271);line_at("S08",25,59);assert(!line("S07"));one_pair();
    key(K_TAB);dbg_reader("status");assert(strstr(said,"page 2 of 2") && strstr(said,"shown: picture 002"));
    key(K_PGUP);dbg_reader("status");assert(strstr(said,"shown: picture 002"));   /* the page's only picture */
    key(K_ESCAPE);dbg_reader("close");assert(!AW_ReaderActive());
}

static void clicks(void){
    static char text[1024];int o;
    /* the left page: a card at 26 and 40 (frame 22,15 to 148,40), L01 at 54 .. L08 at 152; the next card starts the
     * right page (frame 171,15 to 299,40), R01 at 54 .. R09 at 166; R10 .. R20 page 3, R21 .. R24 page 4 */
    o=snprintf(text,sizeof(text),"Both\n\x1c" "000Map: The Empire\n");o=numbered(text,sizeof(text),o,"L",1,8);
    o+=snprintf(text+o,sizeof(text)-o,"\x1c" "001Picture\n");o=numbered(text,sizeof(text),o,"R",1,24);
    write_book("bk_both",text,0);
    assert(aw_worldui_read("bk_both"));draw();
    card_at("Map: The Empire",22,15,127);card_at("Picture",171,15,129);line_at("L08",22,152);line_at("R09",171,166);
    one_pair();
    dbg_reader("status");assert(strstr(said,"picture 1 of the page: \"Map: The Empire\"") &&
                                strstr(said,"picture 2 of the page: \"Picture\""));
    /* Tab: the screen's first card, the left page's; Page Down: the right page's */
    key(K_TAB);dbg_reader("status");assert(strstr(said,"shown: picture 000"));
    key(K_PGDN);dbg_reader("status");assert(strstr(said,"shown: picture 001"));
    key(K_ESCAPE);dbg_reader("status");assert(strstr(said,"page 1 of 4") && !strstr(said,"shown:"));
    /* a click on the left card, at its frame's last pixel, shows it; a click in the view goes back to the same pages */
    mouse_to(148,40);key(K_MOUSE1);dbg_reader("status");assert(strstr(said,"page 1 of 4") && strstr(said,"shown: picture 000"));
    key(K_MOUSE1);dbg_reader("status");assert(strstr(said,"page 1 of 4") && !strstr(said,"shown:"));
    /* one pixel past it is the left page's half: back, and there is no page before */
    mouse_to(149,40);key(K_MOUSE1);dbg_reader("status");assert(strstr(said,"page 1 of 4") && !strstr(said,"shown:"));
    mouse_to(148,41);key(K_MOUSE1);dbg_reader("status");assert(strstr(said,"page 1 of 4") && !strstr(said,"shown:"));
    /* a click on the right card shows it, at its frame's first pixel */
    mouse_to(171,15);key(K_MOUSE1);dbg_reader("status");assert(strstr(said,"page 1 of 4") && strstr(said,"shown: picture 001"));
    key(K_ESCAPE);
    /* the right page's half outside the card turns on, two pages; the left page's half back */
    mouse_to(235,41);key(K_MOUSE1);dbg_reader("status");assert(strstr(said,"page 3 of 4") && !strstr(said,"picture 1 of"));
    draw();line_at("R10",22,26);line_at("R21",171,26);one_pair();
    mouse_to(80,100);key(K_MOUSE1);dbg_reader("status");assert(strstr(said,"page 1 of 4"));
    /* a button's click is the button's: Close */
    mouse_to(200,180);key(K_MOUSE1);assert(!AW_ReaderActive());
}

int main(int argc,char **argv)
{
    vid.buffer=screen;vid.rowbytes=320;vid.width=320;vid.height=200;
    mkdir("bookart",0777);write_picture(0);write_picture(1);write_picture(2);
    AW_ReaderDraw();AW_ReaderInit();
    assert(argc==2);
    if(!strcmp(argv[1],"left"))left_page();
    else if(!strcmp(argv[1],"right"))right_page();
    else if(!strcmp(argv[1],"scroll"))scroll_page();
    else if(!strcmp(argv[1],"click"))clicks();
    else assert(!"a case: left, right, scroll or click");
    assert(!paper_open);
    printf("reader cards ok: %s\n",argv[1]);
    return 0;
}
