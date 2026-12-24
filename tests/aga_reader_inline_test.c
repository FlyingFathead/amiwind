/* SPDX-License-Identifier: GPL-2.0-or-later
 * BOOK-PICTURE-MARKER-SHOWN-67 (v0.0.76-dev3): a picture drawn in the text, the real reader (aw_reader.c) with stubs
 * that record what it draws (synthetic texts and pictures written here; no game data). The maintainer's design of
 * 2026-12-20: on the page a framed card for a picture that does not fit at its own size, and a small one (the writs'
 * 96x96 seal) drawn as it is. Up to v0.0.76-dev2 every picture was a card, so the seal was never drawn on the page. An
 * inline line (tools/book_pictures.py inline: the number, the width and height on the page, L, C or R, the card's
 * text) and its picture for the page, bookart/NNN.awd (AWI1 at that size, 255 where the paper shows through), as
 * tools/prepare_books.py and tools/build_aga.py install_books write them. One case a run, the argument
 * (tests/test_book_pictures.py runs each):
 *  layout  on a scroll: the seal centred in the column (x 25 + (271 - 96) / 2), from 2 pixels above its first row's
 *          letters, its clear pixels leaving the screen as it was, no frame and no text of its own; its 96 pixels take
 *          7 rows, the next line's letters 4 pixels below it; the next picture right-aligned and one left-aligned on
 *          the next page; one whose last row does not fit below the page's last line starts the next page, whole;
 *          dbg reader status names each with its place and size and whether it is drawn; the information box shows
 *          it as its text in brackets; the screen report's target is the picture's own rectangle;
 *  memory  the picture is read at the first draw of its page and freed when the page turns, a picture is shown full
 *          screen and the book closes (nothing held beyond the pictures of the pages shown); Tab and a click on it
 *          show its original art (bookart/NNN.awi) full screen, to its last pixel and not one past it;
 *  refused a picture the image does not have, a file that is not that picture and a refused allocation each leave its
 *          frame at its place with its text and why, the page laid out the same; one wider than its column or taller
 *          than a page is laid out as a card. */
#include "quakedef.h"
#include "aw_inventory.h"
#include "aw_textdef.h"
#include "aw_iteminfo.h"
#include "aw_screen.h"
#include <assert.h>
#include <stdarg.h>
#include <sys/stat.h>

keydest_t key_dest=key_game;
static byte screen[320*200];
viddef_t vid;
int (*aw_book_reader)(unsigned reference);
int (*aw_worldui_read)(const char *id);
int (*aw_worldui_in_combat)(void);
byte *(*aw_reader_palette)(void);
int AW_PlayerInCombat(void){return 0;}
int AW_LevelupBookRead(const char *id){(void)id;return 0;}
void IN_AWClearButtons(void){}
void AW_ReaderInit(void);
void AW_ReaderMouse(int dx,int dy);
void AW_ReaderScreen(const aw_screen_sink_t *k);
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
/* the allocations: every one counted; FAIL_AT > 0 refuses one of exactly that many bytes (an inline picture's), as
 * AW_TryMalloc refuses when exec has no block for it */
void *__real_malloc(size_t size);
static long live;static size_t fail_at;
void *__wrap_malloc(size_t size){
    if(fail_at && size==fail_at)return NULL;
    live++;return __real_malloc(size);
}
void __real_free(void *p);
void __wrap_free(void *p){if(p)live--;__real_free(p);}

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

/* ---- the screen report's targets ---- */
static struct {char kind[16],id[16];int rect[4];} targets[16];static int targets_n;
static int sink_window(void *r,const char *name,const char *title,int modal,const int *rect){
    (void)r;(void)name;(void)title;(void)modal;(void)rect;targets_n=0;return 0;
}
static int sink_text(void *r,const char *win,const char *kind,const int rect[4],const char *text){
    (void)r;(void)win;(void)kind;(void)rect;(void)text;return 0;
}
static int sink_target(void *r,const char *win,const char *kind,const char *id_kind,const char *id_name,
                       const int rect[4],const char *label,const char *rec,int on,int hover,int sel,const char *key){
    (void)r;(void)win;(void)kind;(void)label;(void)rec;(void)on;(void)hover;(void)sel;(void)key;
    assert(targets_n<16);
    snprintf(targets[targets_n].kind,16,"%s",id_kind);snprintf(targets[targets_n].id,16,"%s",id_name?id_name:"");
    memcpy(targets[targets_n].rect,rect,sizeof(targets[0].rect));targets_n++;return 0;
}
static void sink_pointer(void *r,const char *win,int x,int y,int down){(void)r;(void)win;(void)x;(void)y;(void)down;}

#define SENTINEL 77
static void draw(void){
    fills_n=boxes_n=lines_n=0;book_pairs=0;memset(screen,SENTINEL,sizeof(screen));
    AW_ReaderDraw();
    assert(!book_depth && book_pairs<=1);   /* one book font pair for the screen: the pictures are read inside it */
}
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
/* a frame X, Y, W x H with TEXT in its first row and WHY (NULL: none) in its second */
static void frame_at(const char *text,const char *why,int x,int y,int w,int h){
    int ok=filled(x,y,w,1) && filled(x,y+h-1,w,1) && filled(x,y,1,h) && filled(x+w-1,y,1,h) && boxed(text,x,y+1,w) &&
           (!why || boxed(why,x,y+13,w)) && boxes_n==1+(why!=NULL);
    if(!ok){
        int k;fprintf(stderr,"frame %s: want %d,%d,%d,%d; boxes:",text,x,y,w,h);
        for(k=0;k<boxes_n;k++)fprintf(stderr," %s@%d,%d,%d",boxes[k].s,boxes[k].x,boxes[k].y,boxes[k].w);
        fputc('\n',stderr);
    }
    assert(ok);
}
static void said_is(const char *want){
    if(!strstr(said,want))fprintf(stderr,"want: %s\ngot:  %s\n",want,said);
    assert(strstr(said,want));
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
/* picture NUMBER's pixel (X, Y) for the page: 255 (clear) where (X + Y) % 5 is 0, else an entry of its own */
static byte pixel(int number,int x,int y){return (x+y)%5?(byte)((number*11+x*3+y*7)%200+1):255;}
/* bookart/NNN.EXT, an AWI1 picture W x H of NUMBER's pixels (BYTES > 0: that many bytes, not a picture) */
static void write_picture(int number,const char *ext,int w,int h,int bytes){
    byte *p=(byte *)malloc(8+(size_t)w*h);int x,y;char name[24];   /* malloc: counted as free() is */
    assert(p);memcpy(p,"AWI1",4);p[4]=w&255;p[5]=w>>8;p[6]=h&255;p[7]=h>>8;
    for(y=0;y<h;y++)for(x=0;x<w;x++)p[8+y*w+x]=pixel(number,x,y);
    sprintf(name,"bookart/%03d.%s",number,ext);write_file(name,p,bytes?(size_t)bytes:8+(size_t)w*h);free(p);
}
/* picture NUMBER, W x H, on the screen from X, Y: its pixels, the screen as it was where it is clear */
static int drawn_at(int number,int x,int y,int w,int h){
    int i,j;
    for(j=0;j<h;j++)for(i=0;i<w;i++){
        byte want=pixel(number,i,j);
        if(screen[(y+j)*320+x+i]!=(want==255?SENTINEL:want))return 0;
    }
    return 1;
}
/* no pixel of the screen changed in X, Y, W x H */
static int untouched(int x,int y,int w,int h){
    int i,j;for(j=0;j<h;j++)for(i=0;i<w;i++)if(screen[(y+j)*320+x+i]!=SENTINEL)return 0;
    return 1;
}
/* "Writ" its title (not shown); the scroll's rows: W01 at 31; the seal's 7 rows from 45 (its top 45 - 9 - 2 = 34, x
 * 112, 96 x 96, to row 129); W02 at 143, the seal's last pixel row 4 above its letters' top (134); a form feed; page 2:
 * R01 at 31, a right-aligned 64 x 32 (3 rows, 45 to 73, its top 34, x 25 + 271 - 64 = 232), R02 at 87 .. R06 at 143;
 * the seal again would take 157 to 241, past the last row (158): page 3 starts with it (its top 31 - 11 = 20), then a
 * left-aligned 40 x 30 from 129 (3 rows to 157, its top 118, x 25) */
static const char writ[]="Writ\nW01\n\x1d" "019096096CPicture\nW02\n\fR01\n\x1d" "020064032RSeal\nR02\nR03\nR04\n"
                         "R05\nR06\n\x1d" "019096096CPicture\n\x1d" "021040030LMark";
static void layout(void){
    int k;aw_screen_sink_t sink={NULL,sink_window,sink_text,sink_target,sink_pointer};char *info;
    write_book("sc_writ",writ,1);
    assert(aw_worldui_read("sc_writ"));
    dbg_reader("status");
    said_is("page 1 of 3");
    said_is("reader: picture 1 of the page: \"Picture\" (picture 019), in the text 96x96 at 112,34, not drawn yet\n");
    draw();
    line_at("W01",25,31);line_at("W02",25,143);assert(!line("Picture") && !line("Writ"));
    assert(drawn_at(19,112,34,96,96));
    assert(untouched(0,0,320,34) && untouched(0,130,320,70) && untouched(0,34,112,96) && untouched(208,34,112,96));
    assert(!boxes_n);for(k=0;k<fills_n;k++)assert(!(fills[k].x==112 && fills[k].w==96));   /* no frame, no text */
    dbg_reader("status");
    said_is("reader: picture 1 of the page: \"Picture\" (picture 019), in the text 96x96 at 112,34, drawn\n");
    /* the screen report: its own rectangle */
    AW_ReaderScreen(&sink);
    for(k=0;k<targets_n && strcmp(targets[k].kind,"card");k++);
    assert(k<targets_n && !strcmp(targets[k].id,"19") && targets[k].rect[0]==112 && targets[k].rect[1]==34 &&
           targets[k].rect[2]==96 && targets[k].rect[3]==96);
    /* page 2: right-aligned; page 3: the seal that did not fit below R06 starts it, whole, then a left-aligned one */
    key(K_RIGHTARROW);draw();
    line_at("R01",25,31);line_at("R02",25,87);line_at("R06",25,143);assert(drawn_at(20,232,34,64,32));
    dbg_reader("status");said_is("page 2 of 3");
    said_is("reader: picture 1 of the page: \"Seal\" (picture 020), in the text 64x32 at 232,34, drawn\n");
    assert(!strstr(said,"picture 2 of"));
    key(K_RIGHTARROW);draw();
    assert(drawn_at(19,112,20,96,96));assert(drawn_at(21,25,118,40,30));assert(!line("R06") && !line("W01"));
    dbg_reader("status");said_is("page 3 of 3");
    said_is("reader: picture 1 of the page: \"Picture\" (picture 019), in the text 96x96 at 112,20, drawn\n");
    said_is("reader: picture 2 of the page: \"Mark\" (picture 021), in the text 40x30 at 25,118, drawn\n");
    dbg_reader("close");assert(!AW_ReaderActive());
    /* the information box: each as its text in brackets, on its own line */
    info=aw_worldui_book_text("sc_writ");
    assert(info && strstr(info,"W01\n[Picture]\nW02") && strstr(info,"R01\n[Seal]\nR02\n") &&
           strstr(info,"R06\n[Picture]\n[Mark]"));
    assert(!strchr(info,29) && !strchr(info,28));
    free(info);
}

static void memory(void){
    long before=live;
    write_book("sc_writ",writ,1);
    assert(aw_worldui_read("sc_writ"));assert(live==before+1);    /* the text */
    draw();assert(live==before+2);                                  /* and the seal, at the first draw */
    draw();assert(live==before+2);                                  /* read once */
    key(K_RIGHTARROW);assert(live==before+1);                       /* the page turned: freed */
    draw();assert(live==before+2);                                  /* page 2's */
    key(K_LEFTARROW);assert(live==before+1);draw();assert(live==before+2 && drawn_at(19,112,34,96,96));
    /* Tab: its original art full screen, the page's picture freed while the pages are hidden */
    key(K_TAB);dbg_reader("status");said_is("reader: shown: picture 019, original art 128x128 at 0,0\n");
    assert(live==before+2);                                         /* the text and the view */
    key(K_ESCAPE);assert(live==before+1);draw();assert(live==before+2 && drawn_at(19,112,34,96,96));
    /* a click on it, to its last pixel, shows it; one past it is the page's half (back: no page before) */
    mouse_to(112+95,34+95);key(K_MOUSE1);dbg_reader("status");said_is("shown: picture 019");
    key(K_ESCAPE);draw();
    mouse_to(111,50);key(K_MOUSE1);dbg_reader("status");assert(!strstr(said,"shown:"));said_is("page 1 of 3");
    mouse_to(112,34+96);key(K_MOUSE1);dbg_reader("status");assert(!strstr(said,"shown:"));said_is("page 1 of 3");
    /* closing the book frees it all */
    draw();assert(live==before+2);
    dbg_reader("close");assert(!AW_ReaderActive() && live==before);
    /* closed while a picture is shown full screen */
    assert(aw_worldui_read("sc_writ"));draw();key(K_TAB);key(K_ESCAPE);key(K_ESCAPE);
    assert(!AW_ReaderActive() && live==before);
}

static void refused(void){
    long before=live;
    /* no file for 021, a file that is not 020 at its size: their frames at their places, their text and why */
    write_book("sc_refused","Gone\nG01\n\x1d" "021040030LMark\n\x1d" "020064032RSeal\nG02",1);
    write_picture(20,"awd",64,31,0);
    assert(aw_worldui_read("sc_refused"));draw();
    line_at("G01",25,31);line_at("G02",25,31+14*7);   /* each kept its 3 rows */
    assert(untouched(0,0,320,200));
    {   /* both frames: 021 at 25,34 and 020 at 232,76 */
        int ok=filled(25,34,40,1) && filled(25,63,40,1) && boxed("Mark",25,35,40) && boxed("Not in this image",25,47,40) &&
               filled(232,76,64,1) && filled(232,107,64,1) && boxed("Seal",232,77,64) &&
               boxed("Not in this image",232,89,64);
        assert(ok);
    }
    dbg_reader("status");
    said_is("reader: picture 1 of the page: \"Mark\" (picture 021), in the text 40x30 at 25,34, not drawn: not in this "
            "image\n");
    said_is("reader: picture 2 of the page: \"Seal\" (picture 020), in the text 64x32 at 232,76, not drawn: not in this "
            "image\n");
    assert(live==before+1);
    dbg_reader("close");assert(live==before);
    /* no memory for it: its frame and why; the page as it was */
    write_picture(20,"awd",64,32,0);
    write_book("sc_refused","Gone\nG01\n\x1d" "020064032RSeal\nG02",1);
    fail_at=8+64*32;
    assert(aw_worldui_read("sc_refused"));draw();
    frame_at("Seal","No memory to show it",232,34,64,32);line_at("G02",25,31+14*4);
    dbg_reader("status");said_is("(picture 020), in the text 64x32 at 232,34, not drawn: no memory to show it\n");
    assert(live==before+1);
    dbg_reader("close");assert(live==before);
    fail_at=0;   /* opened again with the memory there: drawn */
    assert(aw_worldui_read("sc_refused"));draw();assert(drawn_at(20,232,34,64,32));
    dbg_reader("status");said_is("(picture 020), in the text 64x32 at 232,34, drawn\n");
    dbg_reader("close");assert(live==before);
    /* wider than the book's left page (127) and taller than a scroll's page (10 rows): laid out as cards */
    write_book("bk_wide","Wide\nB01\n\x1d" "022128010CWide\nB02",0);
    assert(aw_worldui_read("bk_wide"));draw();
    frame_at("Wide","Tab: View",22,26+14-BASE-2,127,26);line_at("B02",22,26+14*3);
    dbg_reader("status");said_is("reader: picture 1 of the page: \"Wide\" (picture 022)\n");
    dbg_reader("close");
    write_book("sc_tall","Tall\nS01\n\x1d" "023010139CTall\nS02",1);
    assert(aw_worldui_read("sc_tall"));draw();
    frame_at("Tall","Tab: View",25,31+14-BASE-2,271,26);line_at("S02",25,31+14*3);
    dbg_reader("close");assert(live==before);
}

int main(int argc,char **argv)
{
    vid.buffer=screen;vid.rowbytes=320;vid.width=320;vid.height=200;
    assert(argc==2);
    mkdir("bookart",0777);
    write_picture(19,"awd",96,96,0);write_picture(19,"awi",128,128,0);
    write_picture(20,"awd",64,32,0);write_picture(20,"awi",64,32,0);
    write_picture(21,"awi",40,30,0);
    if(strcmp(argv[1],"refused"))write_picture(21,"awd",40,30,0);   /* the refused case's 021 is not in the image */
    AW_ReaderDraw();AW_ReaderInit();
    if(!strcmp(argv[1],"layout"))layout();
    else if(!strcmp(argv[1],"memory"))memory();
    else if(!strcmp(argv[1],"refused"))refused();
    else assert(!"a case: layout, memory or refused");
    assert(!paper_open);
    printf("reader inline pictures ok: %s\n",argv[1]);
    return 0;
}
