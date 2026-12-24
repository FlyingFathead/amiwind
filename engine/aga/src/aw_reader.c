/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "quakedef.h"
#include "aw_story.h"
#include "aw_character.h"
#include "aw_inventory.h"
#include "aw_tryalloc.h"
#include "aw_textdef.h"
#include "aw_levelup.h"
#include "aw_iteminfo.h"
#include "aw_menudelay.h"     /* TOOLKIT-LIVE-TEST-VIEW-73: dbg reader take and close wait dbg watchpace's reading pause */
#include "aw_dial_links.h"    /* READER-BUTTON-WORDS-ILLEGIBLE-76: the dialogue's three golds, the scroll's buttons' */
#include "aw_layout.h"       /* DBG-SCREEN-REPORT-73: the line of keys into the frame's record while one is made */
#include "aw_screen.h"        /* DBG-SCREEN-REPORT-73: the reader's part of the screen report (AW_ReaderScreen) */
int AW_PlayerInCombat(void);   /* aw_combat.c: a hostile fighter fights the player */
/* READING-PAPER-BACKGROUNDS-75 (D3): the original's book and scroll paper (aw_ui.c "THE READING SCREENS' PAPER") */
int AW_UIPaperOpen(void);
void AW_UIPaperClose(void);
int AW_UIPaperArt(const char *name,int x,int y);
int AW_UIPaperButton(const char *name,int state,int x,int y,int *w,int *h);
byte *AW_UIPaperPaletteInto(byte *out,const unsigned long *rgb,int n);
int AW_UIBaseline(void);
void AW_UIInksShown(const unsigned long *rgb,int n);
/* READER-BUTTON-WORDS-ILLEGIBLE-76: the window inks and the reading letters at 13 to 15 (aw_ui.c) */
int AW_UIInk(int k);
byte *AW_UIInkPaletteInto(byte *out,const unsigned long *rgb,int n);
int AW_UIReadingMeasure(int size,const char *text,int *ink_left,int *ink_width);
int AW_UIReadingText(int size,int x,int base,const char *text,int color);
extern qboolean keydown[256];              /* keys.c: a button held */
extern byte *(*aw_reader_palette)(void);   /* aw_ui.c AW_UIMenuPalette asks it */
static char text[8192],title[96];
static unsigned short pages[512];
static int page_count,page,active,action,result;
/* READER-TITLE-SHOWN-TWICE-76: 1 when the first page shows TITLE above the text: only the words of someone speaking
 * (AW_ReaderOpen: the old opening's two lines of the captain under his name, as the original's dialogue window names
 * whom it shows). Never for a book or a scroll of the game (books.awb, and a note made from a book record,
 * AW_ReaderOpenRecord): the original's book and scroll windows draw the text only (OpenMW 0.53 mwgui/bookwindow.cpp
 * setPtr and scrollwindow.cpp setPtr pass the record's text, never its name), and 143 of the base game's 501 texts
 * begin with their own name as their first line, so a heading of the name showed it twice (counted on the
 * v0.0.76-dev2 build's books.awb, case and markup ignored: 123 of its 319 books and 20 of its 182 scrolls; 18 more
 * begin with the name and more words, or with a part of it; 5 have it as a line among their next three, 14 somewhere
 * else, and 321 nowhere). A text without its name in it loses nothing the original shows: the name stays on the
 * pointer's prompt, in the inventory and in dbg reader status. */
static int title_shown;
/* READING-PAPER-BACKGROUNDS-75 (D3): the open text's paper: a book's two facing pages on the original's open book
 * (reading/spread.awi), or a scroll's or a note's one page on the original's scroll (reading/scroll.awi): the books.awb
 * entry's scroll flag (AWB_SCROLL, the record's BKDT), and every note of the generic reader (AW_ReaderOpen) */
static int scroll;
/* BOOK-READER-58: a book read where it lies. Its text (id1/books.awb, tools/prepare_books.py AWB1) is read on
 * demand by record id into BOOK, allocated on open and freed on close: nothing is resident beyond the open book. */
#define BOOK_TEXT 40000       /* bytes per book: tools/prepare_books.py MAX_TEXT */
#define BOOK_ID 32
#define BOOK_LABEL 16
#define BOOK_PAGES 512
#define BOOK_ACTION 4         /* action: a placed book, E takes it */
/* AWB1's index entry: the length's top bit marks a scroll (tools/prepare_books.py SCROLL_FLAG). A file written before
 * it has the bit clear (every text is at most BOOK_TEXT bytes), so its texts open as books. */
#define AWB_SCROLL 0x80000000UL
/* READING-PAPER-BACKGROUNDS-75 (D3): the text's places, the journal's (aw_worldui.c, the maintainer's mockup's margins).
 * Up to v0.0.75-dev12 a book, a scroll and a note were one white page, 8 lines of 274 pixels from x 22, on the window
 * frame, the buttons boxed below it.
 *  - A book: two facing pages on spread.awi, the left page's text from x 22 wrapped at 127, the right page's from 171
 *    at 129 (the journal's v5 pages: 9 pixels inside the left page's paper, x 13 to 154, and 8 inside the right page's,
 *    165 to 308, on the v0.0.75-dev11 palette); the rows the journal's dated pages' (book_rows).
 *  - A scroll or a note: one page on scroll.awi. Its paper runs from x 16 to 304 and from row 17 to 166 (the first and
 *    last column or row at least halfway from the back's brightness to the page's, the median over the text's rows or
 *    columns; measured as the book's pages were): 3 pixels narrower on the left and 4 on the right than the open book,
 *    so the text keeps the book's margins from its own paper: from x 25 (16 + 9) wrapped at 271 (to 296, 304 - 8), the
 *    rows 5 pixels lower and the last 8 higher than the book's as its paper is (scroll_rows).
 *  - The buttons: on a book the original's word pictures (reading/btn_*.awi) where the journal has them, Prev and Next
 *    only when there is a page that way; their text where the image has no picture, or for a word without one (Steal,
 *    Duties, Accept). On a scroll their words in the reading letters (scroll_button). The keys under them in the
 *    console's letters.
 *  - A picture's card (BOOK-PICTURE-MARKER-SHOWN-67) in its page's text column, on either page of a book and on a
 *    scroll (card_draw). */
#define READER_LEFT_X 22
#define READER_LEFT_W 127
#define READER_RIGHT_X 171
#define READER_RIGHT_W 129
#define SCROLL_X 25
#define SCROLL_W 271
#define READER_BUTTON_Y 174
typedef struct {short first_heading,first_text,last,text,heading,blank;} reader_rows_t;
/* a page's baselines (aw_questbook.h aw_jv_spacing_t): the title at FIRST_HEADING on the first page, a page's first
 * line at FIRST_TEXT, TEXT apart, HEADING from the title to the text, BLANK more after a blank line (a new paragraph),
 * none past LAST; book_rows is the journal's dated_spacing */
static const reader_rows_t book_rows={21,26,166,14,19,9},scroll_rows={26,31,158,14,19,9};
enum {RB_PREV,RB_ACT,RB_CLOSE,RB_NEXT,RB_COUNT};
/* the buttons' boxes and pictures: the journal's Prev, Topics, Close and Next places (aw_worldui.c journal_buttons) */
static const struct {short x,y,w,h;const char *word,*text;} reader_buttons[RB_COUNT]={
    {14,READER_BUTTON_Y,36,16,"prev","Prev"},{60,READER_BUTTON_Y,40,16,"take","Take"},
    {196,READER_BUTTON_Y,36,16,"close","Close"},{270,READER_BUTTON_Y,32,16,"next","Next"}};
/* READER-BUTTON-WORDS-ILLEGIBLE-76: THE SCROLL'S BUTTONS. The scroll and the book draw the same word pictures at the
 * same size in the same boxes (btn_take 27x11, 66 pixels of ink; btn_close 28x12, 76; btn_next 26x11, 74; btn_prev
 * 26x11, 71: v0.0.76-dev2's reading art), but under the scroll's boxes there is no paper: the scroll's paper ends at
 * row 166 and rows 168 to 199 are its dark back (entry 208, 25,23,17; the boxes' mean luminance 0.009, against 0.49 to
 * 0.54 for the book's, whose four boxes all lie on its pages). The pictures are the original's brown letters with light
 * edges mixed toward the book's page, so on the back they read as hollow outlines. The original's scroll has no such
 * row: its Take and Close lie on the scroll's own art at the top (OpenMW 0.53 openmw_scroll.layout). So on a scroll
 * each button is its word in the reading letters at 13 (the journal's Cancel and Back), its ink centred in the
 * unchanged box, its baseline at 183 (every letter at 13 from 11 rows above it to 4 below: rows 172 to 187, above the
 * keys' line at 188), in the dialogue window's three golds, the maintainer's pick for text on a dark window
 * (aw_dial_links.h): unlit the original's color_normal 202,165,96, under the pointer 238,221,170, held
 * color_normal_pressed 243,237,221 (contrast against the back: 7.7, 13.3 and 15.3 to 1; the text buttons' old 103,65,27
 * was 2.0). Steal, unlit, is the original's color_negative 200,60,30 (3.5 to 1; the book's red 170,32,18 is 2.5
 * there). Of the four only 238,221,170 is in the game palette (entry 254, the menus' cream); the others' nearest
 * entries are 41, 54 and 86 units away (a grey, the cream and a brown), so they are the window inks while a scroll is
 * shown (reader_palette). Without the reading letters at 13 the word is drawn at 12, centred the same way. */
#define SCROLL_BUTTON_SIZE 13
#define SCROLL_BUTTON_BASE 183
#define SCROLL_NEGATIVE_RGB 0xc83c1eUL     /* 200,60,30: Morrowind.ini [FontColor] color_negative */
enum {SCROLL_INK_UNLIT,SCROLL_INK_PRESSED,SCROLL_INK_STEAL,SCROLL_INKS};
static const unsigned long scroll_inks[SCROLL_INKS]={AW_DIAL_GOLD_UNLIT,AW_DIAL_GOLD_PRESSED,SCROLL_NEGATIVE_RGB};
static char *book,book_take[24],book_close[24];
static char book_id[BOOK_ID+1];   /* the open book's record id, or the generic reader's file stem (dbg reader) */
static unsigned book_reference;
static int book_owned;
static const char *body_text(void){return book?book:text;}
static void book_free(void);
static int paginate(const char *body);
static int close_reader(int take);
static int mouse_x=160,mouse_y=90;
static byte sign[10760];
static int sign_index=-1;
static int read_asset(char *path,byte *out,int capacity)
{
    FILE *f=NULL;int n=COM_FOpenFile(path,&f),ok;
    if(!f)return 0;
    ok=n>0 && n<=capacity && fread(out,1,n,f)==(size_t)n;
    fclose(f);return ok?n:0;
}
static int valid_art(const byte *p,int n,int w,int h)
{
    return n==8+w*h && !memcmp(p,"AWI1",4) && p[4]+(p[5]<<8)==w && p[6]+(p[7]<<8)==h;
}
static void draw_art(const byte *p,int x,int y,int w,int h)
{
    int row;
    if(x<0 || y<0 || x+w>(int)vid.width || y+h>(int)vid.height)return;
    for(row=0;row<h;row++)memcpy(vid.buffer+(y+row)*vid.rowbytes+x,p+8+row*w,w);
}
/* BOOK-PICTURE-MARKER-SHOWN-67: the pictures of the books. tools/prepare_books.py writes a picture as a card line of
 * its own (READER_CARD, the picture's number as three digits, the card's text: "Map: The Empire", "Picture"); the
 * page shows the card (CARD_LINES lines, framed: its text and the view key), and Tab or a click on it shows the picture
 * full screen (PROMPT-KEYS-BOUND-75: a key the window takes by its name, never a fixed letter): a map its table
 * letters as its lettered view (bookart/NNN.awm, 320x200, the place names set at screen
 * resolution: tools/book_pictures.py THE MAP VIEW), Tab switching to and from the original art (bookart/NNN.awi, the
 * texture at its own size on the game palette; the arrow keys move a picture larger than the screen); every other
 * picture as its original art. The picture is read when it is shown and freed when the view or the book closes:
 * nothing is resident beyond the picture shown. The view takes every key (a key held when it closes sends no second
 * press: keys.c Key_Event drops a held key's repeats before the reader), and the page and its focus stay as they
 * were. */
#define READER_CARD 28        /* a card line's first byte: tools/book_pictures.py MARK */
#define CARD_LINES 2          /* the lines a card takes: tools/book_pictures.py CARD_LINES */
#define CARD_TEXT 40          /* its text, bytes: tools/book_pictures.py CARD_TEXT */
/* BOOK-PICTURE-MARKER-SHOWN-67, v0.0.76-dev3: a picture small enough for the page at its tag's size is DRAWN IN THE
 * TEXT, where the original draws it (the maintainer's design of 2026-12-20: the 96x96 seal of the writs drawn as it
 * is; OpenMW 0.53 formatting.cpp ImageElement: at the tag's width and height, as a block of the text, aligned by the
 * DIV or P before it). tools/prepare_books.py writes it as an inline line of its own (READER_PICTURE, the number, the
 * width and the height on the page as three digits each, L, C or R, the card's text: tools/book_pictures.py inline)
 * only when it fits every page at that size, and tools/build_aga.py install_books writes it for the page as
 * bookart/NNN.awd (AWI1 at that size, READER_CLEAR where the paper shows through, never the paper's entries). On the
 * page it takes inline_rows of its page's rows from 2 pixels above its first row's letters, as a card (whose 26 pixels
 * take 2), keeps a card's 4 pixels to the next line's letters, and one that does not fit below the page's last line
 * starts the next page, whole (the original's ImageElement::pageSplit); one wider than its column or taller than a page
 * is a card. It is read when its page is drawn and freed when the page turns, a picture is shown full screen or the
 * book closes (inline_free): nothing is resident beyond the pictures of the pages shown. Tab and a click on it show
 * its original art full screen, as a card's. */
#define READER_PICTURE 29     /* an inline line's first byte: tools/book_pictures.py INLINE_MARK */
#define READER_CLEAR 255      /* an inline picture's transparent entry: tools/book_pictures.py TRANSPARENT */
/* READING-PAPER-BACKGROUNDS-75 (D3) with BOOK-PICTURE-MARKER-SHOWN-67: on the paper a card takes CARD_LINES of its
 * page's rows (book_rows, scroll_rows: 14 apart) in its page's text column, the left or right page of a book or a
 * scroll's one (reader_page): its frame from 2 pixels above its first row's letters, CARD_H high (two rows less 2),
 * the column's width. Up to v0.0.75-dev12 a card had one place on the one white page (x 40, 240 wide, from row 37 + 14
 * a line), so on the open book it would have crossed the gutter. A page holds at most 11 rows (a book's 26 to 166, a
 * scroll's 31 to 157, 14 apart), so at most 5 cards; a screen shows at most two pages (SCREEN_CARDS: the pictures of a
 * screen kept for Tab, a click and the inline pictures read; no book of the game has more than 4 on one screen, and a
 * further inline picture there would be drawn as its frame and text). Every card text
 * the label table writes fits the narrowest column (the left page's 127 pixels): the widest, "Map: Red Mountain", is
 * 95 pixels in the image's book font and the card's longest second line, "No memory to show it", 113 (measured on the
 * v0.0.75-dev12 image). */
#define CARD_H 26
#define PAGE_CARDS 5
#define SCREEN_CARDS (2*PAGE_CARDS)
#define VIEW_SIDE 1024        /* the largest side of a picture: tools/book_pictures.py ART_SIDE */
#define VIEW_STEP 40          /* an arrow key's or a wheel step's move of a picture larger than the screen: the
                               * original's scroll step (OpenMW mwgui/scrollwindow.cpp, 40 pixels) */
#define VIEW_HINT 14          /* the keys' line at the foot of the screen */
#define VIEW_HINT_FRAMES 60   /* frames the lettered view names its keys for when it opens */
/* a picture of the pages shown: X, Y, W, H its card's frame (the column's width, CARD_H high) or, DRAWN, the inline
 * picture's own place and size */
typedef struct{int number,x,y,w,h,drawn;char text[CARD_TEXT+1];}card_t;
static byte *view;            /* the picture shown full screen (AWI1), or NULL: the page is shown */
static int view_number,view_lettered,view_map,view_card,view_x,view_y,view_frames,view_refused=-1,view_why;
/* The picture line at P, a card line or an inline line: its number and text into C, its size on the page into *W and
 * *H and its alignment ('L', 'C', 'R') into *ALIGN (0, 0 and 'L' for a card); the text after it returned; NULL when P
 * is no picture line */
static const char *picture_at(const char *p,card_t *c,int *w,int *h,int *align)
{
    int i,digits=p[0]==READER_CARD?3:p[0]==READER_PICTURE?9:0,v[9];
    if(!digits)return NULL;
    for(i=0;i<digits;i++){if(p[1+i]<'0' || p[1+i]>'9')return NULL;v[i]=p[1+i]-'0';}
    *w=*h=0;*align='L';p+=1+digits;
    if(digits==9){
        if(*p!='L' && *p!='C' && *p!='R')return NULL;
        *w=v[3]*100+v[4]*10+v[5];*h=v[6]*100+v[7]*10+v[8];*align=*p++;
        if(!*w || !*h)return NULL;
    }
    for(i=0;i<CARD_TEXT && p[i]>=32 && p[i]<=126;i++)c->text[i]=p[i];
    if(!i || (p[i] && p[i]!='\n'))return NULL;
    c->text[i]=0;c->number=v[0]*100+v[1]*10+v[2];
    return p+i+(p[i]=='\n');
}
/* the information box shows a card, and an inline picture, as its text in brackets (INVENTORY-ITEM-INFO-67) */
static void cards_as_text(char *s)
{
    card_t c;int w,h,align;size_t n,head;const char *next;
    for(;*s;s++){
        if((*s!=READER_CARD && *s!=READER_PICTURE) || !(next=picture_at(s,&c,&w,&h,&align)))continue;
        n=strlen(c.text);head=(size_t)(next-s)-(next[-1]=='\n');   /* the line but its break */
        s[0]='[';memcpy(s+1,c.text,n);s[1+n]=']';
        memmove(s+2+n,s+head,strlen(s+head)+1);s+=1+n;
    }
}
static void view_free(void){if(view){free(view);view=NULL;}}
/* the inline pictures read for the pages shown (bookart/NNN.awd): their numbers, their pictures (NULL: not read) and
 * why (1 read, 0 not in this image, -1 no memory), in the order the pages draw them */
static byte *inline_pictures[SCREEN_CARDS];
static int inline_numbers[SCREEN_CARDS],inline_why[SCREEN_CARDS],inline_count;
static void inline_free(void)
{
    int k;
    for(k=0;k<inline_count;k++)if(inline_pictures[k]){free(inline_pictures[k]);inline_pictures[k]=NULL;}
    inline_count=0;
}
/* Read inline picture NUMBER, W x H on the page, into a fresh allocation in *OUT: 1; 0 when the image has no such file
 * or it is not that picture, -1 when there is no memory (*OUT NULL then) */
static int inline_read(int number,int w,int h,byte **out)
{
    FILE *f=NULL;char path[24];byte head[8],*p;int n;
    *out=NULL;
    sprintf(path,"bookart/%03d.awd",number%1000);
    n=COM_FOpenFile(path,&f);
    if(!f)return 0;
    if(n!=8+w*h || fread(head,1,8,f)!=8 || memcmp(head,"AWI1",4) || head[4]+(head[5]<<8)!=w ||
       head[6]+(head[7]<<8)!=h){fclose(f);return 0;}
    if(!(p=(byte *)AW_TryMalloc((size_t)n))){fclose(f);return -1;}
    memcpy(p,head,8);
    if(fread(p+8,1,(size_t)(n-8),f)!=(size_t)(n-8)){fclose(f);free(p);return 0;}
    fclose(f);*out=p;return 1;
}
#define INLINE_UNREAD (-2)    /* inline_picture's why: not read yet (dbg reader status before the page is drawn) */
#define INLINE_PAST 2         /* past the SCREEN_CARDS pictures a screen keeps: drawn as its frame and text */
/* the inline picture C of the pages shown, read at its first draw while the pages are shown: its picture or NULL, why
 * into *WHY (inline_read's, INLINE_UNREAD, INLINE_PAST); READ 0 only looks (dbg reader status) */
static const byte *inline_picture(const card_t *c,int read,int *why)
{
    int k;
    for(k=0;k<inline_count;k++)if(inline_numbers[k]==c->number){*why=inline_why[k];return inline_pictures[k];}
    *why=!read?INLINE_UNREAD:INLINE_PAST;
    if(!read || inline_count>=SCREEN_CARDS)return NULL;
    inline_numbers[k]=c->number;inline_why[k]=inline_read(c->number,c->w,c->h,&inline_pictures[k]);inline_count++;
    *why=inline_why[k];return inline_pictures[k];
}
/* why an inline picture is not drawn, for its frame and dbg reader status; NULL when it is or it was not tried */
static const char *inline_refusal(int why){return why==-1?"No memory to show it":!why?"Not in this image":NULL;}
/* the inline picture C drawn where the page shows it, its READER_CLEAR pixels leaving the paper; one not read is its
 * card's frame at its place in INK, its text and why */
static void inline_draw(const card_t *c,int ink)
{
    int why,row,col,x,y;const byte *p=inline_picture(c,1,&why),*line;const char *refusal;
    if(!p){
        AW_UIFill(c->x,c->y,c->w,1,ink);AW_UIFill(c->x,c->y+c->h-1,c->w,1,ink);
        AW_UIFill(c->x,c->y,1,c->h,ink);AW_UIFill(c->x+c->w-1,c->y,1,c->h,ink);
        AW_UITextBox(c->x,c->y+1,c->w,12,c->text,ink);
        if((refusal=inline_refusal(why))!=NULL && c->h>=CARD_H)AW_UITextBox(c->x,c->y+13,c->w,12,refusal,ink);
        return;
    }
    for(row=0;row<c->h;row++){
        y=c->y+row;
        if(y<0 || y>=(int)vid.height)continue;
        line=p+8+row*c->w;
        for(col=0;col<c->w;col++){
            x=c->x+col;
            if(x>=0 && x<(int)vid.width && line[col]!=READER_CLEAR)vid.buffer[y*vid.rowbytes+x]=line[col];
        }
    }
}
static int view_width(void){return view[4]+(view[5]<<8);}
static int view_height(void){return view[6]+(view[7]<<8);}
/* the screen the picture is shown in: all of it for the lettered view, above the keys' line for the original */
static void view_area(int *w,int *h){*w=(int)vid.width;*h=(int)vid.height-(view_lettered?0:VIEW_HINT);}
/* move the shown picture by DX, DY within its bounds */
static void view_move(int dx,int dy)
{
    int sw,sh,mx,my;
    view_area(&sw,&sh);mx=view_width()-sw;my=view_height()-sh;
    view_x+=dx;view_y+=dy;
    if(view_x>mx)view_x=mx;
    if(view_y>my)view_y=my;
    if(view_x<0)view_x=0;
    if(view_y<0)view_y=0;
}
/* Read picture NUMBER (LETTERED: its lettered view, else its original art) into a fresh allocation in place of the one
 * shown, centred: 1 when it is shown; 0 when the image has no such file or it is not a picture, -1 when there is no
 * memory (the view is closed then). The inline pictures of the pages go first: the view hides the pages, and they are
 * read again when the pages are drawn again. */
static int view_load(int number,int lettered)
{
    FILE *f=NULL;char path[24];byte head[8],*p;int n,w,h;
    view_free();inline_free();
    sprintf(path,"bookart/%03d.%s",number%1000,lettered?"awm":"awi");
    n=COM_FOpenFile(path,&f);
    if(!f)return 0;
    if(n<8 || fread(head,1,8,f)!=8){fclose(f);return 0;}
    w=head[4]+(head[5]<<8);h=head[6]+(head[7]<<8);
    if(memcmp(head,"AWI1",4) || !w || !h || w>VIEW_SIDE || h>VIEW_SIDE || n!=8+w*h ||
       (lettered && (w!=320 || h!=200))){fclose(f);return 0;}
    if(!(p=(byte *)AW_TryMalloc((size_t)n))){fclose(f);return -1;}
    memcpy(p,head,8);
    if(fread(p+8,1,(size_t)(n-8),f)!=(size_t)(n-8)){fclose(f);free(p);return 0;}
    fclose(f);
    view=p;view_number=number;view_lettered=lettered;view_frames=0;
    view_area(&n,&h);view_x=(w-n)/2;view_y=(view_height()-h)/2;view_move(0,0);
    return 1;
}
/* Show card K of the N CARDS of the pages shown: its lettered view when the image has one, else its original art. As view_load;
 * a refusal is named on the card. */
static int view_open(const card_t *cards,int n,int k)
{
    int r;
    if(k<0 || k>=n)return 0;
    view_card=k;view_refused=-1;
    r=view_load(cards[k].number,1);
    view_map=r>0;
    if(r<=0)r=view_load(cards[k].number,0);
    if(r<=0){view_refused=cards[k].number;view_why=r;}
    return r;
}
/* the card C, framed in INK, its text and the view key (or why its picture is not shown) on its two rows */
static void card_draw(const card_t *c,int ink)
{
    AW_UIFill(c->x,c->y,c->w,1,ink);AW_UIFill(c->x,c->y+CARD_H-1,c->w,1,ink);
    AW_UIFill(c->x,c->y,1,CARD_H,ink);AW_UIFill(c->x+c->w-1,c->y,1,CARD_H,ink);
    AW_UITextBox(c->x,c->y+1,c->w,12,c->text,ink);
    AW_UITextBox(c->x,c->y+13,c->w,12,view_refused!=c->number?"Tab: View":view_why<0?"No memory to show it":
                 "Not in this image",ink);
}
void AW_BirthArt(int index,int x,int y)
{
    char path[40];int n;
    if(index<0 || index>=aw_birth_count)return;
    if(sign_index!=index){
        sprintf(path,"reading/birth%02ld.awi",(long)index);n=read_asset(path,sign,sizeof(sign));
        if(!valid_art(sign,n,96,112)){sign_index=-1;return;}
        sign_index=index;
    }
    draw_art(sign,x,y,96,112);
}
/* The text defines (%PCName, %PCRace, %Cell, %GameHour ...) through the one getter table (aw_textdef.c,
 * BOOK-TEXT-MACROS-58), outside dialogue: the speaker's defines are filled before (aw_glut.c, aw_dialwin.c). */
static void expand(char *out,int capacity,const char *source)
{
    aw_textdef_values_t v;
    if(capacity<=0)return;
    AW_TextDefinesPlayer(&v);
    AW_TextDefines(out,capacity,source,&v);
}
void AW_ExpandDialogue(char *out,int capacity,const char *source)
{
    if(capacity>0)expand(out,capacity,source);
}
#define BOOK_DEFINE_ROOM 1024   /* bytes a book may grow by its defines (a name is at most 31 for 7 of %PCName) */
/* A placed book's text with its defines filled, in a fresh allocation that replaces BOOK (BOOK-TEXT-MACROS-58: the
 * placed-book path showed %PCName raw). 0 when there is no memory: the book is not opened. */
static int book_defines(void)
{
    size_t size;char *filled;
    if(!book)return 0;
    if(!strchr(book,'%') && !strchr(book,'^') && !strchr(book,AW_TEXTDEF_CODE) && !strchr(book,AW_TEXTDEF_GLOBAL))return 1;
    size=strlen(book)+BOOK_DEFINE_ROOM;
    if(!(filled=(char *)AW_TryMalloc(size)))return 0;
    expand(filled,(int)size,book);
    free(book);book=filled;
    return 1;
}
/* a note of the generic reader (reading/STEM.txt: its title line, then its text), its first line shown as the first
 * page's heading when SAID (READER-TITLE-SHOWN-TWICE-76: title_shown) */
static int note_open(const char *stem,int on_take,int said)
{
    char path[64],raw[8192],*body;
    int n,i;
    if(strlen(stem)>32)return 0;
    for(i=0;stem[i];i++)if(!((stem[i]>='a' && stem[i]<='z') || (stem[i]>='0' && stem[i]<='9') || stem[i]=='_'))return 0;
    sprintf(path,"reading/%s.txt",stem);n=read_asset(path,(byte *)raw,sizeof(raw));
    if(n<2 || raw[n-1] || memchr(raw,0,n-1))return 0;
    body=strchr(raw,'\n');if(!body || body-raw>95)return 0;
    *body++=0;book_free();strcpy(title,raw);expand(text,sizeof(text),body);
    scroll=1;   /* D3: a note, on the scroll */
    title_shown=said;
    if(!paginate(text))return 0;
    strcpy(book_id,stem);book_reference=0;book_owned=0;
    AW_UIPaperOpen();   /* READING-PAPER-BACKGROUNDS-75 (D3): its paper, closed with it (reader_shut) */
    page=0;active=1;action=on_take;result=0;IN_AWClearButtons();return 1;
}
int AW_ReaderOpen(const char *stem,int on_take){return note_open(stem,on_take,1);}
int AW_ReaderOpenRecord(const char *stem,int on_take){return note_open(stem,on_take,0);}
static void book_free(void){view_free();inline_free();view_refused=-1;if(book){free(book);book=NULL;}}
/* every way the reader closes: the text and a picture shown, the paper (READING-PAPER-BACKGROUNDS-75 D3: its bank, art
 * and letters go with it, and the palette hook gives the game's palette back), the held buttons */
static void reader_shut(void){active=0;book_free();AW_UIPaperClose();AW_UIInksShown(NULL,0);IN_AWClearButtons();}
/* the pages a screen shows: a book's two facing ones, a scroll's one */
static int reader_step(void){return scroll?1:2;}
static unsigned long u32le(const byte *p){return (unsigned long)p[0]|((unsigned long)p[1]<<8)|((unsigned long)p[2]<<16)|((unsigned long)p[3]<<24);}
static void book_word(char *out,int size,const byte *raw,const char *fallback){
    int i;
    for(i=0;i<BOOK_LABEL && raw[i];i++)if(raw[i]<32 || raw[i]>126)break;
    if(i==BOOK_LABEL || !i || raw[i]){strcpy(out,fallback);return;}
    memcpy(out,raw,i);out[i]=0;(void)size;
}
/* READING-PAPER-BACKGROUNDS-75 (D3): page K of the open text from P (its first byte), laid out as it is drawn: its
 * side's place and width (a book's even pages on the left, odd on the right; a scroll's at SCROLL_X), every line at its
 * baseline by the rows (book_rows, scroll_rows, as aw_questbook.c AW_JournalViewLineY places the journal's), the title
 * as the first page's heading only for a speaker's words (title_shown: READER-TITLE-SHOWN-TWICE-76; every book and scroll
 * starts at its first line's row); a blank line at the top of a page is left out, one that does not fit ends the page,
 * and a form feed at a line's start ends it too. A card line (BOOK-PICTURE-MARKER-SHOWN-67) takes CARD_LINES rows and
 * an inline picture inline_rows (its height), neither ever split: one whose last row does not fit starts the next page,
 * whole (one first on a page always fits: an inline picture taller than the page, or wider than its column, is laid out
 * as a card). Draws the lines, cards and inline pictures in INK when INK is 0 or more; adds the page's pictures to
 * CARDS (NULL: none kept) at *N, at most SCREEN_CARDS. Where the next page starts; NULL when a line cannot be laid
 * out. */
/* the rows a picture H pixels high takes on a page of the rows S: tools/book_pictures.py inline_rows */
static int inline_rows(const reader_rows_t *s,int h){return (h+2+s->text-1)/s->text;}
static const char *reader_page(const char *p,int k,int ink,card_t *cards,int *n)
{
    const reader_rows_t *s=scroll?&scroll_rows:&book_rows;
    int left=scroll || !(k&1),x=scroll?SCROLL_X:left?READER_LEFT_X:READER_RIGHT_X,
        w=scroll?SCROLL_W:left?READER_LEFT_W:READER_RIGHT_W,y=0,top=1,heading=0,blank=0,at,base=AW_UIBaseline(),
        pw,ph,align,rows;
    char line[160];const char *t,*before,*next;card_t c;
    if(!k && title_shown)for(t=title;*t;){   /* a speaker's name, wrapped at the page's width */
        before=t;t=AW_UILine(t,w,line,sizeof(line));
        if(t==before)return NULL;
        at=top?s->first_heading:y+s->text;
        if(ink>=0)AW_UIText(x,at-base,line,ink);
        y=at;top=0;heading=1;
    }
    while(*p){
        if(*p=='\f'){p++;if(top)continue;break;}
        if((next=picture_at(p,&c,&pw,&ph,&align))!=NULL){
            at=top?s->first_text:y+(blank?s->blank:heading?s->heading:s->text);
            /* drawn in the text when it fits its column and a page; else (or a card line) a card */
            c.drawn=pw>0 && pw<=w && s->first_text+(inline_rows(s,ph)-1)*s->text<=s->last;
            rows=c.drawn?inline_rows(s,ph):CARD_LINES;
            if(!top && at+(rows-1)*s->text>s->last)break;
            c.y=at-base-2;
            if(c.drawn){c.w=pw;c.h=ph;c.x=x+(align=='C'?(w-pw)/2:align=='R'?w-pw:0);}
            else{c.x=x;c.w=w;c.h=CARD_H;}
            if(ink>=0){if(c.drawn)inline_draw(&c,ink);else card_draw(&c,ink);}
            if(cards && *n<SCREEN_CARDS)cards[(*n)++]=c;
            y=at+(rows-1)*s->text;top=0;heading=0;blank=0;p=next;
            continue;
        }
        before=p;p=AW_UILine(p,w,line,sizeof(line));
        if(p==before)return NULL;
        if(top && !line[0])continue;
        at=top?s->first_text:y+(blank?s->blank:heading?s->heading:s->text);
        if(at>s->last){if(line[0])p=before;break;}
        if(ink>=0 && line[0])AW_UIText(x,at-base,line,ink);
        y=at;top=0;heading=0;blank=!line[0];
    }
    return p;
}
/* Lay BODY out into pages (reader_page); 0 when a line cannot be laid out or it needs more than BOOK_PAGES. */
static int paginate(const char *body)
{
    const char *p=body,*next;
    page_count=0;AW_UIBookBegin();
    do{
        if(page_count>=BOOK_PAGES || !(next=reader_page(p,page_count,-1,NULL,NULL)) || (next==p && page_count)){
            AW_UIBookEnd();return 0;
        }
        pages[page_count++]=(unsigned short)(p-body);
        p=next;
    }while(*p);
    AW_UIBookEnd();
    return 1;
}
/* the cards of the pages shown (a book's left page's, then its right page's; a scroll's) into CARDS (SCREEN_CARDS),
 * their count returned */
static int page_cards(card_t *cards)
{
    int k,n=0;
    AW_UIBookBegin();
    for(k=page;k<page+reader_step() && k<page_count;k++)reader_page(body_text()+pages[k],k,-1,cards,&n);
    AW_UIBookEnd();
    return n;
}
/* the card or inline picture of the N CARDS shown under the mouse (to its last pixel), or -1 */
static int card_under(const card_t *cards,int n)
{
    int k;
    for(k=0;k<n;k++)if(mouse_x>=cards[k].x && mouse_x<cards[k].x+cards[k].w && mouse_y>=cards[k].y &&
                       mouse_y<cards[k].y+cards[k].h)return k;
    return -1;
}
/* a key while a picture is shown: Esc, Enter or a click goes back to the pages; Tab switches between a map's
 * lettered view and its original art; the arrows (and W A S D) and the wheel move a picture larger than the screen;
 * Page Up and Page Down show the other pictures of the pages shown. Every key stays here. */
static int view_key(int key)
{
    card_t cards[SCREEN_CARDS];int n,r,was;
    if(key==K_ESCAPE || key==K_ENTER || key==K_MOUSE1){view_free();return 1;}
    if(key==K_TAB && view_map){
        n=view_number;was=view_lettered;r=view_load(n,!was);
        if(r<=0 && view_load(n,was)<=0){view_refused=n;view_why=r;}   /* back to the one shown, or to the page */
        return 1;
    }
    if(key==K_PGUP || key==K_PGDN){
        n=page_cards(cards);r=view_card+(key==K_PGDN?1:-1);
        if(r>=0 && r<n)view_open(cards,n,r);
        return 1;
    }
    if(key==K_LEFTARROW || key=='a' || key=='A')view_move(-VIEW_STEP,0);
    else if(key==K_RIGHTARROW || key=='d' || key=='D')view_move(VIEW_STEP,0);
    else if(key==K_UPARROW || key=='w' || key=='W' || key==K_MWHEELUP)view_move(0,-VIEW_STEP);
    else if(key==K_DOWNARROW || key=='s' || key=='S' || key==K_MWHEELDOWN)view_move(0,VIEW_STEP);
    return 1;
}
static void view_draw(void)
{
    card_t cards[SCREEN_CARDS];
    int w=view_width(),h=view_height(),sw,sh,cw,ch,x,y,row,n;char line[96];
    view_area(&sw,&sh);
    cw=w<sw?w:sw;ch=h<sh?h:sh;x=(sw-cw)/2;y=(sh-ch)/2;
    AW_UIFill(0,0,(int)vid.width,(int)vid.height,AW_UIColor(255,255,255));
    if(cw>0 && ch>0)for(row=0;row<ch;row++)memcpy(vid.buffer+(y+row)*vid.rowbytes+x,view+8+(view_y+row)*w+view_x,cw);
    if(view_lettered && view_frames>=VIEW_HINT_FRAMES)return;
    view_frames++;n=page_cards(cards);
    Q_snprintf(line,sizeof(line),"%s%s%sEsc: Back",view_lettered?"Tab: Original  ":view_map?"Tab: Map  ":"",
               !view_lettered && (w>cw || h>ch)?"Arrows: Move  ":"",n>1?"PgUp/PgDn: Pictures  ":"");
    AW_UIFill(0,(int)vid.height-VIEW_HINT,(int)vid.width,VIEW_HINT,AW_UIColor(0,0,0));
    AW_UITextBox(0,(int)vid.height-VIEW_HINT,(int)vid.width,VIEW_HINT,line,AW_UIColor(255,255,255));
}
/* Find ID in books.awb and read its text into a fresh allocation; 1 when the book is open. */
static int book_load(const char *id)
{
    FILE *f=NULL;byte head[8+2*BOOK_LABEL],entry[BOOK_ID+8];long base;int length=COM_FOpenFile("books.awb",&f),lo,hi,mid,c;
    unsigned long count,offset,size;char *nl;
    if(!f)return 0;
    base=ftell(f);
    if(length<(int)sizeof(head) || fread(head,1,sizeof(head),f)!=sizeof(head) || memcmp(head,"AWB1",4)){fclose(f);return 0;}
    count=u32le(head+4);
    if(count>65535 || sizeof(head)+count*sizeof(entry)>(unsigned long)length){fclose(f);return 0;}
    book_word(book_take,sizeof(book_take),head+8,"Take");book_word(book_close,sizeof(book_close),head+8+BOOK_LABEL,"Close");
    for(lo=0,hi=(int)count-1,offset=size=0;lo<=hi;){
        mid=(lo+hi)/2;
        if(fseek(f,base+(long)sizeof(head)+mid*(long)sizeof(entry),SEEK_SET) || fread(entry,1,sizeof(entry),f)!=sizeof(entry)){fclose(f);return 0;}
        c=strncmp(id,(const char *)entry,BOOK_ID);
        if(!c){offset=u32le(entry+BOOK_ID);size=u32le(entry+BOOK_ID+4);break;}
        if(c>0)lo=mid+1;else hi=mid-1;
    }
    scroll=(size&AWB_SCROLL)!=0;size&=~AWB_SCROLL;   /* D3: the scroll flag, clear in a file written before it */
    if(!size || size>BOOK_TEXT || offset+size>(unsigned long)length || !(book=(char *)AW_TryMalloc(size+1))){fclose(f);return 0;}
    if(fseek(f,base+(long)offset,SEEK_SET) || fread(book,1,size,f)!=size){fclose(f);book_free();return 0;}
    fclose(f);book[size]=0;
    if(memchr(book,0,size) || !(nl=strchr(book,'\n')) || nl-book>95){book_free();return 0;}
    *nl=0;strcpy(title,book);memmove(book,nl+1,strlen(nl+1)+1);
    title_shown=0;   /* READER-TITLE-SHOWN-TWICE-76: the text only, as the original's book and scroll windows */
    return 1;
}
/* The aw_book_reader hook (aw_inventory.c): E on a readable placed book. Reading is free; Take or Steal (owned, red)
 * and Close are the reader's buttons. 1 when the reader opened. */
static int book_open(unsigned reference)
{
    char id[BOOK_ID+1];int owned=0;
    if(active || !AW_PlacedBook(reference,id,&owned))return 0;
    book_free();
    if(!book_load(id))return 0;
    if(!book_defines() || !paginate(book)){book_free();return 0;}
    strcpy(book_id,id);book_reference=reference;book_owned=owned;
    AW_UIPaperOpen();   /* READING-PAPER-BACKGROUNDS-75 (D3): its paper, closed with it (reader_shut) */
    page=0;active=1;action=BOOK_ACTION;result=0;IN_AWClearButtons();
    AW_LevelupBookRead(id);     /* SKILL-BOOKS-MISSING-62: a skill book's first read raises its skill */
    return 1;
}
/* EQUIP-ACTION-REGRESSION-62 (the item classes): a carried book or scroll read from the inventory window (OpenMW
 * mwclass/book.cpp use: ActionRead); the generic reader with Close only. A skill book read here the first time
 * raises its skill as a placed one does (SKILL-BOOKS-MISSING-62: OpenMW 0.53 mwworld/actionread.cpp makes no
 * difference between the two; a book bought, given, taken from a container or picked up is read here). 1 when the
 * reader opened. */
static int carried_open(const char *id)
{
    if(active || !id || strlen(id)>BOOK_ID)return 0;
    book_free();
    if(!book_load(id))return 0;
    if(!book_defines() || !paginate(book)){book_free();return 0;}
    strcpy(book_id,id);book_reference=0;book_owned=0;
    AW_UIPaperOpen();   /* READING-PAPER-BACKGROUNDS-75 (D3): its paper, closed with it (reader_shut) */
    page=0;active=1;action=0;result=0;IN_AWClearButtons();
    AW_LevelupBookRead(id);     /* SKILL-BOOKS-MISSING-62: the first read raises its skill, from the inventory too */
    return 1;
}
/* INVENTORY-ITEM-INFO-67 (aw_iteminfo.h aw_worldui_book_text): a carried book's or scroll's text for the item
 * information box, its defines filled as the reader fills them, in a fresh allocation the caller frees; NULL when it
 * is not in books.awb, there is no memory, or the reader is open (its book is not touched then). One read of
 * books.awb (the index's binary search, then the text). */
static char *book_text(const char *id)
{
    char *taken;
    if(active || !id || strlen(id)>BOOK_ID)return NULL;
    book_free();
    if(!book_load(id) || !book_defines()){book_free();return NULL;}
    taken=book;book=NULL;cards_as_text(taken);
    return taken;
}
/* DBG-INTERACT-FIND-LADDER-75: the open book's or scroll's placement, 0 none open or a carried one (aw_interact.c: a
 * book read where it lies is proven by the placement the reader opened, not by a reader being open) */
unsigned AW_ReaderReference(void);
unsigned AW_ReaderReference(void){return active?book_reference:0;}
/* BOOK-PICTURE-MARKER-SHOWN-67: the open book's, note's or scroll's record id, NULL none open (aw_winkeys.h: dbg
 * inventory use reads a carried book's use by it) */
const char *AW_ReaderOpenId(void);
const char *AW_ReaderOpenId(void){return active?book_id:NULL;}
/* 1, or with TAKE what the placed take answered (0: refused) */
static int close_reader(int take)
{
    unsigned reference=book_reference;int was_book=book!=NULL;
    book_reference=0;reader_shut();
    return was_book && take?AW_PlacedTake(reference):1;
}
/* PRISON-SHIP-ITEMS-TAKEABLE-65: a placed book is read before the Inventory window is allowed, but not taken: the
 * original's book and scroll windows hide Take until then (OpenMW 0.53 mwgui/bookwindow.cpp 133-137 and
 * scrollwindow.cpp 103-107 setInventoryAllowed) */
static int take_allowed(void){return !aw_inventory_allowed || aw_inventory_allowed();}
/* DBGSCRIPT-READER-CLOSE-TAKE-75: dbg reader [status / take / close]. A debug script presses no key, so a book or note
 * the use key opened (a quest note read where it lies) held the scripted run: no save while it is open (aw_save.c).
 * take is the reader's own Take (E, or Steal on an owned book; the generic reader's Enter button), close its Close
 * (Esc); each refuses what the reader itself refuses and prints one line a script waits for. */
/* dbg reader take (TAKE 1) or close (0) on the open book or scroll, its done or FAILED line */
static void reader_act(int take)
{
    unsigned reference=book_reference;int owned=book_owned,where_it_lies=action==BOOK_ACTION;
    if(!take){
        if(where_it_lies)close_reader(0);
        else reader_shut();
        Con_Printf("reader: close: done: \"%s\" (%s)\n",title,book_id);
        return;
    }
    if(where_it_lies){
        if(!take_allowed()){Con_Printf("reader: take: FAILED: no Take before the Inventory window is allowed\n");return;}
        if(!close_reader(1)){Con_Printf("reader: take: FAILED: \"%s\" (%s, reference %lu) was not taken\n",title,
                                        book_id,(unsigned long)reference);return;}
        Con_Printf("reader: take: done: \"%s\" (%s, reference %lu) %s\n",title,book_id,(unsigned long)reference,
                   owned?"stolen":"taken");
        return;
    }
    if(!action){Con_Printf("reader: take: FAILED: \"%s\" has Close only\n",title);return;}
    result=action;reader_shut();
    Con_Printf("reader: take: done: \"%s\" (%s) %s\n",title,book_id,action==1?"Take":action==2?"Duties":"Accept");
}
/* TOOLKIT-LIVE-TEST-VIEW-73: with dbg watchpace on, a take or close waits the page's reading pause in dbg menudelay's
 * queue (AW_ScriptRead) and runs then: 2 a take waits, 1 a close, 0 none */
static int reader_pending;
static void reader_read(int tag)
{
    int take=reader_pending==2;
    (void)tag;
    if(!reader_pending)return;
    reader_pending=0;
    if(!active){Con_Printf("reader: %s: FAILED: the book or scroll was closed during its reading pause\n",take?"take":"close");return;}
    reader_act(take);
}
/* BOOK-PICTURE-MARKER-SHOWN-67: dbg reader view [N] shows the Nth picture of the pages shown (1, the first, by
 * default) as Tab or a click on its card does, original switches a shown map to its original art (Tab), back returns
 * to the pages (Esc) */
static void view_command(char *word)
{
    card_t cards[SCREEN_CARDS];int n,k,r;const char *which=Cmd_Argc()>2?Cmd_Argv(2):"1";
    if(!active){Con_Printf("reader: %s: FAILED: no book or scroll is open\n",word);return;}
    if(!Q_strcasecmp(word,"view")){
        n=page_cards(cards);k=which[0]>='1' && which[0]<='9' && !which[1]?which[0]-'0':0;
        if(k<1 || k>n){Con_Printf("reader: view: FAILED: no picture %s on page %ld (%ld there)\n",which,
                                  (long)page+1,(long)n);return;}
        r=view_open(cards,n,k-1);
        if(r<=0){Con_Printf("reader: view: FAILED: picture %03ld \"%s\": %s\n",(long)cards[k-1].number,cards[k-1].text,
                            r<0?"no memory to show it":"not in this image");return;}
    }
    else if(!view){Con_Printf("reader: %s: FAILED: no picture is shown\n",word);return;}
    else if(!Q_strcasecmp(word,"back")){
        view_free();
        Con_Printf("reader: back: done: page %ld of %ld\n",(long)page+1,(long)page_count);return;
    }
    else if(view_lettered){
        n=view_number;r=view_load(n,0);
        if(r<=0){
            if(view_load(n,1)<=0){view_refused=n;view_why=r;}
            Con_Printf("reader: original: FAILED: picture %03ld: %s\n",(long)n,r<0?"no memory to show it":"not in this image");
            return;
        }
    }
    Con_Printf("reader: %s: done: picture %03ld, %s %ldx%ld at %ld,%ld\n",word,(long)view_number,
               view_lettered?"lettered map":"original art",(long)view_width(),(long)view_height(),(long)view_x,
               (long)view_y);
}
static void reader_command(void)
{
    char *word=Cmd_Argc()>1?Cmd_Argv(1):"status";
    card_t cards[SCREEN_CARDS];
    unsigned reference=book_reference;int owned=book_owned,where_it_lies=action==BOOK_ACTION,take,r,n,k;
    if(!Q_strcasecmp(word,"status")){
        if(!active){Con_Printf("reader: closed\n");return;}
        Con_Printf("reader: open: \"%s\" (%s, reference %lu), page %ld of %ld; %s\n",title,book_id,
                   (unsigned long)reference,(long)page+1,(long)page_count,
                   where_it_lies?(!take_allowed()?"Close only (no Take before the Inventory window)":owned?"Steal or Close":
                           "Take or Close"):action==1?"Take or Close":action==2?"Duties or Close":
                   action==3?"Accept or Close":"Close only");
        n=page_cards(cards);
        for(k=0;k<n;k++){
            int why;
            if(!cards[k].drawn){
                Con_Printf("reader: picture %ld of the page: \"%s\" (picture %03ld)\n",(long)k+1,cards[k].text,
                           (long)cards[k].number);
                continue;
            }
            /* an inline picture: its place and size in the text, and whether it is drawn there */
            (void)inline_picture(&cards[k],0,&why);
            Con_Printf("reader: picture %ld of the page: \"%s\" (picture %03ld), in the text %ldx%ld at %ld,%ld, %s\n",
                       (long)k+1,cards[k].text,(long)cards[k].number,(long)cards[k].w,(long)cards[k].h,(long)cards[k].x,
                       (long)cards[k].y,why==1?"drawn":why==INLINE_UNREAD?"not drawn yet":
                       why==-1?"not drawn: no memory to show it":!why?"not drawn: not in this image":
                       "not drawn: past the pictures a screen keeps");
        }
        if(view)Con_Printf("reader: shown: picture %03ld, %s %ldx%ld at %ld,%ld\n",(long)view_number,
                           view_lettered?"lettered map":"original art",(long)view_width(),(long)view_height(),
                           (long)view_x,(long)view_y);
        return;
    }
    if(!Q_strcasecmp(word,"view") || !Q_strcasecmp(word,"original") || !Q_strcasecmp(word,"back")){
        view_command(word);return;
    }
    if(Q_strcasecmp(word,"take") && Q_strcasecmp(word,"close")){
        Con_Printf("reader: usage: dbg reader [status / take / close / view N / original / back]\n");return;
    }
    if(!active){Con_Printf("reader: %s: FAILED: no book or scroll is open\n",word);return;}
    take=Q_strcasecmp(word,"close")!=0;
    r=AW_ScriptRead(AW_SI_READER);   /* 1 at once: dbg watchpace off (the default) or the page read */
    if(r<0){Con_Printf("reader: %s: FAILED: the scripted input queue is full\n",word);return;}
    if(!r){
        reader_pending=take?2:1;AW_ScriptOnDone(AW_SI_READER,reader_read);
        Con_Printf("reader: %s: waits for the page's reading pause (dbg watchpace)\n",word);
        return;
    }
    reader_act(take);
}
void AW_ReaderInit(void);
void AW_ReaderInit(void){Cmd_AddCommand("aw_reader",reader_command);}
int AW_ReaderActive(void){return active;}
/* TOOLKIT-LIVE-TEST-VIEW-73, dbg watchpace (aw_watchpace.c): the page shown now, its text into *OUT and its length
 * returned; -1 and "" while none is open */
int AW_ReaderPageText(const char **out);
int AW_ReaderPageText(const char **out)
{
    const char *p,*end;
    *out="";
    if(!active || page<0 || page>=page_count)return -1;
    p=body_text()+pages[page];
    end=page+reader_step()<page_count?body_text()+pages[page+reader_step()]:p+strlen(p);   /* D3: a book's two pages */
    *out=p;
    return (int)(end-p);
}
int AW_ReaderResult(void){int r=result;result=0;return r;}
void AW_ReaderMouse(int dx,int dy)
{
    mouse_x+=dx;mouse_y+=dy;
    if(mouse_x<0)mouse_x=0;
    if(mouse_x>319)mouse_x=319;
    if(mouse_y<0)mouse_y=0;
    if(mouse_y>199)mouse_y=199;
}
/* READING-PAPER-BACKGROUNDS-75 (D3): button K shown now: Prev and Next while there is a page that way, the action's
 * button while it has one (a placed book's Take once the Inventory window is allowed; the generic reader's Take, Duties
 * or Accept), Close always */
static int reader_button_shown(int k)
{
    if(k==RB_PREV)return page>0;
    if(k==RB_NEXT)return page+reader_step()<page_count;
    if(k==RB_ACT)return action==BOOK_ACTION?take_allowed():action!=0;
    return 1;
}
static int reader_button_at(int k)
{
    return reader_button_shown(k) && mouse_x>=reader_buttons[k].x && mouse_x<reader_buttons[k].x+reader_buttons[k].w &&
           mouse_y>=reader_buttons[k].y && mouse_y<reader_buttons[k].y+reader_buttons[k].h;
}
/* button K's word picture (NULL: its text only) and its text: an owned book's Take is Steal, in red; the game's own
 * words for Take and Close (GMST sTake, sClose, from books.awb) */
static const char *reader_button_word(int k,const char **words)
{
    *words=reader_buttons[k].text;
    if(k==RB_ACT){
        if(action==BOOK_ACTION && book_owned){*words="Steal";return NULL;}
        if(action==2 || action==3){*words=action==2?"Duties":"Accept";return NULL;}
        if(book_take[0])*words=book_take;
    }
    if(k==RB_CLOSE && book_close[0])*words=book_close;
    return reader_buttons[k].word;
}
/* button K's state: 0 unlit, 1 under the pointer, 2 held there (the left button down: READER-BUTTON-WORDS-ILLEGIBLE-76,
 * the pictures' third row and the scroll's third gold). A click acts when pressed (AW_ReaderKey), so a page button
 * shows held while the button stays down after its page turned; Take and Close have closed the reader by then. */
static int reader_button_state(int k){return !reader_button_at(k)?0:keydown[K_MOUSE1]?2:1;}
/* draws a book's button K: its picture centred in its box in its state, else its text in COLOUR (Steal in the journal
 * index's hover red, 170,32,18: a fixed entry of the paper's bank, exact while the paper is shown) */
static void reader_button(int k,int colour)
{
    const char *words,*word=reader_button_word(k,&words);int w,h;
    if(word && AW_UIPaperButton(word,-1,0,0,&w,&h)){
        AW_UIPaperButton(word,reader_button_state(k),reader_buttons[k].x+(reader_buttons[k].w-w)/2,reader_buttons[k].y,
                         NULL,NULL);
        return;
    }
    AW_UIText(reader_buttons[k].x,reader_buttons[k].y+2,words,k==RB_ACT && action==BOOK_ACTION && book_owned?
              AW_UIColor(170,32,18):colour);
}
/* READER-BUTTON-WORDS-ILLEGIBLE-76: draws a scroll's button K, its word in the reading letters at SCROLL_BUTTON_SIZE,
 * its ink centred in its box, on SCROLL_BUTTON_BASE, in its state's gold (Steal unlit in color_negative); else the word
 * at 12, centred the same way by its pen width */
static void scroll_button(int k)
{
    const char *words;int state=reader_button_state(k),colour,left,width;
    (void)reader_button_word(k,&words);
    colour=state==2?AW_UIInk(SCROLL_INK_PRESSED):
           state==1?AW_UIColor((int)(AW_DIAL_GOLD_OVER>>16)&255,(int)(AW_DIAL_GOLD_OVER>>8)&255,(int)AW_DIAL_GOLD_OVER&255):
           AW_UIInk(k==RB_ACT && action==BOOK_ACTION && book_owned?SCROLL_INK_STEAL:SCROLL_INK_UNLIT);
    if(AW_UIReadingMeasure(SCROLL_BUTTON_SIZE,words,&left,&width) &&
       AW_UIReadingText(SCROLL_BUTTON_SIZE,reader_buttons[k].x+(reader_buttons[k].w-width)/2-left,SCROLL_BUTTON_BASE,
                        words,colour))return;
    AW_UIText(reader_buttons[k].x+(reader_buttons[k].w-AW_UIWidth(words))/2,SCROLL_BUTTON_BASE-AW_UIBaseline(),words,
              colour);
}
static int reader_key(int key);
/* a key while the reader is open (reader_key); a page turn frees the inline pictures of the pages it leaves */
int AW_ReaderKey(int key)
{
    int was=page,r=reader_key(key);
    if(page!=was)inline_free();
    return r;
}
static int reader_key(int key)
{
    card_t cards[SCREEN_CARDS];int n,k;
    if(!active || key_dest!=key_game)return 0;
    /* BOOK-PICTURE-MARKER-SHOWN-67: a picture shown takes every key; Tab (the first picture of the pages shown: a
     * book's left page's before its right page's) or a click on a card shows it. READING-PAPER-BACKGROUNDS-75 (D3): the
     * cards come before the buttons and the page halves below, so a click on a card on either page is the card's and
     * never turns the page; with no card on the pages shown Tab does what it did before the cards (nothing here). */
    if(view)return view_key(key);
    if(key==K_TAB || key==K_MOUSE1){
        n=page_cards(cards);k=key==K_MOUSE1?card_under(cards,n):n?0:-1;
        if(k>=0){view_open(cards,n,k);return 1;}
    }
    /* PROMPT-KEYS-BOUND-75: on a placed book the key bound to the use command takes it too (the line of keys names
     * that key); a click is never that key */
    if(action==BOOK_ACTION && key!=K_MOUSE1 && AW_TextKeyIs(key,"+aw_use"))key='e';
    /* D3: a click on a button is its key; on the page, its left half turns back and its right half on */
    if(key==K_MOUSE1){
        for(k=0;k<RB_COUNT && !reader_button_at(k);k++);
        if(k==RB_PREV)key=K_LEFTARROW;
        else if(k==RB_NEXT)key=K_RIGHTARROW;
        else if(k==RB_ACT)key=action==BOOK_ACTION?'e':K_ENTER;
        else if(k==RB_CLOSE)key=K_ESCAPE;
        else if(mouse_y<READER_BUTTON_Y)key=mouse_x<160?K_LEFTARROW:K_RIGHTARROW;
        else return 1;
    }
    if(action==BOOK_ACTION){
        /* a placed book: arrows and page keys turn pages (a book's two at a time), E (or Enter) takes it, Esc closes */
        if((key==K_LEFTARROW || key==K_UPARROW || key==K_PGUP || key=='a' || key=='A') && page>0)page-=reader_step();
        else if((key==K_RIGHTARROW || key==K_DOWNARROW || key==K_PGDN || key==K_SPACE || key=='d' || key=='D') &&
                page+reader_step()<page_count)page+=reader_step();
        else if((key=='e' || key=='E' || key==K_ENTER) && take_allowed())close_reader(1);
        else if(key==K_ESCAPE)close_reader(0);
        return 1;
    }
    if(key=='a' || key=='A')key=K_LEFTARROW;
    if(key=='d' || key=='D')key=K_RIGHTARROW;
    if(key=='w' || key=='W')key=K_LEFTARROW;
    if(key=='s' || key=='S')key=K_RIGHTARROW;
    if(key==K_LEFTARROW && page>0)page-=reader_step();
    if((key==K_RIGHTARROW || key==K_SPACE) && page+reader_step()<page_count)page+=reader_step();
    if(key==K_ENTER || key=='t' || key==K_ESCAPE){
        if(key!=K_ESCAPE)result=action;
        reader_shut();
    }
    return 1;
}
/* READING-PAPER-BACKGROUNDS-75 (D3): the reader's screen palette (aw_ui.c AW_UIMenuPalette, view.c V_UpdatePalette):
 * the palette in use with the paper's bank written in while the reader shows a page in the game, NULL otherwise (the
 * console, a menu; a book in an image without the paper): the game's own palette is never written. A scroll's also has
 * its buttons' three inks (READER-BUTTON-WORDS-ILLEGIBLE-76: scroll_inks), with the paper or without it. A picture
 * shown full screen (BOOK-PICTURE-MARKER-SHOWN-67) is on the game's palette: tools/book_pictures.py original_art may use
 * any entry but the window inks, the bank's 225-253 among them, so under the paper's colours its pixels there would
 * show paper. */
static byte reader_palette_bytes[768];
static byte *reader_palette(void)
{
    static const unsigned long no_inks[1]={0};byte *p;
    if(!active || view || key_dest!=key_game)return NULL;
    if(!scroll)return AW_UIPaperPaletteInto(reader_palette_bytes,no_inks,0);
    p=AW_UIPaperPaletteInto(reader_palette_bytes,scroll_inks,SCROLL_INKS);
    return p?p:AW_UIInkPaletteInto(reader_palette_bytes,scroll_inks,SCROLL_INKS);
}
/* D3: the paper, else (an image made before it) plain pages of the same shape */
static void reader_background(void)
{
    int paper;
    if(AW_UIPaperArt(scroll?"scroll":"spread",0,0))return;
    AW_UIFill(0,0,320,200,AW_UIColor(29,23,17));paper=AW_UIColor(232,217,179);
    if(scroll){AW_UIFill(16,17,288,150,paper);return;}
    AW_UIFill(5,5,153,190,paper);AW_UIFill(162,5,153,190,paper);AW_UIFill(158,5,4,190,AW_UIColor(92,70,43));
}
void AW_ReaderDraw(void)
{
    int k,ink;char line[96],keys[160];
    /* switch "E: Read" on: the inventory's hook to this reader (aw_inventory.c AW_ItemPrompt, placed_use) */
    if(!aw_book_reader)aw_book_reader=book_open;
    if(!aw_worldui_read)aw_worldui_read=carried_open;
    if(!aw_worldui_in_combat)aw_worldui_in_combat=AW_PlayerInCombat;   /* BOOK-READ-IN-COMBAT-70: no carried book in a fight */
    if(!aw_worldui_book_text)aw_worldui_book_text=book_text;   /* INVENTORY-ITEM-INFO-67 */
    if(!aw_reader_palette)aw_reader_palette=reader_palette;   /* READING-PAPER-BACKGROUNDS-75 (D3) */
    if(!active || key_dest!=key_game)return;
    if(view){view_draw();return;}   /* BOOK-PICTURE-MARKER-SHOWN-67: a picture full screen */
    /* READING-PAPER-BACKGROUNDS-75 (D3): the paper, the page or the two facing pages shown with their cards, the
     * buttons (one book font pair for the screen) */
    reader_background();
    /* a book has no window ink of its own: the letters' edges mix toward the paper as it is shown; a scroll's buttons'
     * golds are its inks (READER-BUTTON-WORDS-ILLEGIBLE-76), set before any letter as the journal sets its own */
    if(scroll)AW_UIInksShown(scroll_inks,SCROLL_INKS);
    else AW_UIInksShown(NULL,0);
    ink=AW_UIColor(0,0,0);
    AW_UIBookBegin();
    for(k=page;k<page+reader_step() && k<page_count;k++)reader_page(body_text()+pages[k],k,ink,NULL,NULL);
    for(k=0;k<RB_COUNT;k++)if(reader_button_shown(k)){
        if(scroll)scroll_button(k);
        else reader_button(k,AW_UIColor(103,65,27));
    }
    AW_UIBookEnd();
    /* the keys under the buttons in the console's letters (as the journal's line): the screen, Take or Steal by the
     * use key, the action's Enter, Close */
    line[0]=0;
    if(action==BOOK_ACTION){
        if(take_allowed()){     /* PRISON-SHIP-ITEMS-TAKEABLE-65: no Take before the Inventory window is allowed */
            /* PROMPT-KEYS-BOUND-75: the key bound to the use command (it takes here too), never a fixed E */
            if(!AW_TextUsePrompt(book_owned?"Steal":book_take,line,sizeof(line)))
                Q_snprintf(line,sizeof(line),"%s",book_owned?"Steal":book_take);
        }
    }else if(action)Q_snprintf(line,sizeof(line),"Enter: %s",action==1?"Take":action==2?"Duties":"Accept");
    Q_snprintf(keys,sizeof(keys),"Page %ld/%ld%s%s  Esc: %s",(long)page/reader_step()+1,
               (long)(page_count+reader_step()-1)/reader_step(),line[0]?"  ":"",line,book_close[0]?book_close:"Close");
    AW_UIFill(5,188,310,12,AW_UIColor(29,23,17));
    for(k=0;keys[k] && 8+(k+1)*AW_ConsoleCharWidth()<=314;k++)AW_ConsoleCharacter(8+k*AW_ConsoleCharWidth(),190,(unsigned char)keys[k]);
    /* DBG-SCREEN-REPORT-73: the line as drawn, one text, while the screen report records the frame (NULL in play) */
    if(AW_LayoutRecording && k){keys[k]=0;AW_LayoutRecord(AW_LAYOUT_TEXT,8,190,k*AW_ConsoleCharWidth(),AW_ConsoleCharHeight(),keys);}
    if(!AW_UICursor(mouse_x,mouse_y)){AW_UIFill(mouse_x,mouse_y,2,6,ink);AW_UIFill(mouse_x,mouse_y,6,2,ink);}
}
/* DBG-SCREEN-REPORT-73 (aw_screen.h, docs/DEBUG_SCREEN_REPORT.md): the reader's part of the screen report: the screen
 * (book, the paper over the whole screen; its title the text's), its pointer, and its targets from the rectangles
 * AW_ReaderKey tests: the buttons shown (button:prev, the action's button by its word: button:take, button:steal,
 * button:duties, button:accept; button:close, button:next, with the keys that do the same) and the picture cards of the
 * pages shown (card:N, N the card's number; Tab opens the first), an inline picture as one at its own place and size
 * (BOOK-PICTURE-MARKER-SHOWN-67: a click on it shows it full screen as a card's). A click on a page's left or right
 * half turns the page
 * as Prev and Next do; those halves are not targets (a card lies on them). While a picture is shown full screen it takes
 * every key and click back to the pages: no target. The page lines and the buttons' words are the frame's own texts. */
static int reader_pointer_in(const int r[4]){
    return mouse_x>=r[0] && mouse_x<r[0]+r[2] && mouse_y>=r[1] && mouse_y<r[1]+r[3];}
void AW_ReaderScreen(const aw_screen_sink_t *k)
{
    static const int full[4]={0,0,320,200};
    card_t cards[SCREEN_CARDS];int i,n,r[4];const char *words,*key;char id[24],number[8];
    if(!active || k->window(k->report,"book",title[0]?title:NULL,1,full)<0)return;
    k->pointer(k->report,"book",mouse_x,mouse_y,0);
    if(view || key_dest!=key_game)return;
    for(i=0;i<RB_COUNT;i++){
        if(!reader_button_shown(i))continue;
        reader_button_word(i,&words);
        Q_snprintf(id,sizeof(id),"%s",i==RB_PREV?"prev":i==RB_NEXT?"next":i==RB_CLOSE?"close":words);
        key=i==RB_PREV?"Left":i==RB_NEXT?"Right":i==RB_CLOSE?"Esc":"Enter";
        r[0]=reader_buttons[i].x;r[1]=reader_buttons[i].y;r[2]=reader_buttons[i].w;r[3]=reader_buttons[i].h;
        k->target(k->report,"book","button","button",id,r,words,NULL,1,reader_button_at(i),0,key);
    }
    n=page_cards(cards);
    for(i=0;i<n;i++){
        r[0]=cards[i].x;r[1]=cards[i].y;r[2]=cards[i].w;r[3]=cards[i].h;   /* card_under: to its last pixel */
        Q_snprintf(number,sizeof(number),"%d",cards[i].number);
        k->target(k->report,"book","card","card",number,r,cards[i].text,NULL,1,reader_pointer_in(r),0,i?NULL:"Tab");
    }
}
/* its change mark for the push: the page, the buttons shown, a picture shown */
unsigned long AW_ReaderScreenMark(void)
{
    unsigned long m=2166136261UL;int v[7],i;
    if(!active)return 0;
    v[0]=page;v[1]=page_count;v[2]=action;v[3]=view!=NULL;v[4]=view?view_number:0;v[5]=book_owned;
    v[6]=action==BOOK_ACTION && take_allowed();
    for(i=0;i<7;i++)m=(m^(unsigned long)v[i])*16777619UL;
    return m|1UL;
}
