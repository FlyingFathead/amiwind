/* SPDX-License-Identifier: GPL-2.0-or-later
 * READING-PAPER-BACKGROUNDS-75 (D3): the book and scroll reader (aw_reader.c) on the original's paper, the real reader
 * with stubs that record what it draws (synthetic texts written here; no game data). Up to v0.0.75-dev12 a book, a
 * scroll and a note were one white page, 8 lines of 274 pixels from x 22, on the window frame, with boxed text buttons
 * and no palette of their own. Checked here:
 *  - a book of a books.awb written before the scroll flag (no bit set) opens on the open book (spread): its text on the
 *    left page from x 22, wrapped at 127, the next page on the right from x 171, wrapped at 129, every line at the
 *    journal's baselines (a page's first line at 26, 14 apart, 9 more after a blank line, none past 166), two pages a
 *    screen, the arrows and the page halves two pages at a time;
 *  - READER-TITLE-SHOWN-TWICE-76: no book or scroll shows its name above its text (the original's windows draw the text
 *    only), nor a note made from a book record (AW_ReaderOpenRecord); a speaker's note (AW_ReaderOpen) keeps the name
 *    over its text (at 26, the text 19 below it); dbg reader status still names the text;
 *  - an entry with the scroll flag, and a note of the generic reader, open on the scroll: from x 25, wrapped at 271, a
 *    page's first line at 31, none past 158, one page a screen; a blank line that does not fit is left out and none
 *    starts a page;
 *  - the book's buttons: the word pictures centred in the journal's boxes (over while the pointer is on one, pressed
 *    while the left button is held there), their text where there is no picture, Steal always text in the index's
 *    hover red; Prev and Next only with a page that way;
 *  - READER-BUTTON-WORDS-ILLEGIBLE-76: the scroll's buttons, never a word picture (on the scroll's dark back they read
 *    as outlines): the word in the reading letters at 13, its ink centred in the unchanged box, baseline 183, unlit,
 *    over and held in the dialogue's three golds (two of them window inks, 238,221,170 the palette's own), Steal unlit
 *    in color_negative; the three inks in the scroll's palette (with the paper and without it) and shown to the reading
 *    tables before any letter, cleared at the close; without the letters the word at 12, centred;
 *  - the paper opened on every opening and closed on every closing (Esc, Take, dbg reader close and take, the generic
 *    reader's Enter and Esc), the palette hook non-NULL only while a text is open, one book font pair a screen;
 *  - the line of keys in the console letters: the screen of screens, the use key's Take, Esc's Close. */
#include "quakedef.h"
#include "aw_inventory.h"
#include "aw_textdef.h"
#include <assert.h>
#include <stdarg.h>
#include <sys/stat.h>

keydest_t key_dest=key_game;
qboolean keydown[256];   /* the left button held (a button's pressed state) */
viddef_t vid;   /* the picture view's screen (BOOK-PICTURE-MARKER-SHOWN-67); no picture is shown here */
int (*aw_book_reader)(unsigned reference);
int (*aw_worldui_read)(const char *id);
int (*aw_worldui_in_combat)(void);
int AW_PlayerInCombat(void){return 0;}
int AW_LevelupBookRead(const char *id){(void)id;return 0;}
void IN_AWClearButtons(void){}
void AW_ReaderInit(void);
void AW_ReaderMouse(int dx,int dy);
int AW_ReaderPageText(const char **out);
extern byte *(*aw_reader_palette)(void);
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
void Con_Printf(char *fmt,...){va_list a;va_start(a,fmt);vsnprintf(said,sizeof(said),fmt,a);va_end(a);}
static xcommand_t reader_handler;static char *words[3];static int word_count;
void Cmd_AddCommand(char *name,xcommand_t function){if(!strcmp(name,"aw_reader"))reader_handler=function;}
int Cmd_Argc(void){return word_count;}
char *Cmd_Argv(int arg){return arg<word_count?words[arg]:"";}
static void dbg_reader(char *word){words[0]="aw_reader";words[1]=word;word_count=word?2:1;said[0]=0;reader_handler();}
/* placed texts: 1 the long book, 2 the scroll, 3 the long book owned by someone, 4 the scroll owned by someone */
int AW_PlacedBook(unsigned reference,char *id,int *owned){
    if(reference<1 || reference>4)return 0;
    strcpy(id,reference==2 || reference==4?"sc_note":"bk_long");*owned=reference>=3;return 1;
}
static int taken;
int AW_PlacedTake(unsigned reference){(void)reference;taken++;return 1;}

/* ---- what the reader draws ---- */
int AW_UIColor(int r,int g,int b){return (r*3+g*5+b*7)%251;}
void AW_UIFill(int x,int y,int w,int h,int c){(void)x;(void)y;(void)w;(void)h;(void)c;}
static int text_boxes;
void AW_UITextBox(int x,int y,int w,int h,const char *s,int c){(void)x;(void)y;(void)w;(void)h;(void)s;(void)c;text_boxes++;}
static int book_depth,book_pairs;
void AW_UIBookBegin(void){assert(!book_depth);book_depth=1;book_pairs++;}
void AW_UIBookEnd(void){assert(book_depth==1);book_depth=0;}
#define BASE 9
int AW_UIBaseline(void){return BASE;}
/* the font: 6 pixels a letter, an 'i' 2, an 'l' 1 (aw_ui.c AW_UILine's own rule, with these advances) */
static int advance(int c){return c=='i'?2:c=='l'?1:6;}
static int measure(const char *s){int w=0;while(*s)w+=advance((unsigned char)*s++);return w;}
int AW_UIWidth(const char *s){return measure(s);}
const char *AW_UILine(const char *text,int width,char *out,int capacity){
    const char *p=text,*space=NULL;int used=0,pixels=0,word_used=0,a;
    if(capacity<2)return text;
    while(*p && *p!='\n' && used<capacity-1){a=advance((unsigned char)*p);if(pixels+a>width && used)break;
        if(*p==' '){space=p;word_used=used;} out[used++]=*p++;pixels+=a;}
    if(*p && *p!='\n' && space && word_used>0){used=word_used;p=space+1;}
    out[used]=0; if(*p=='\n')p++;else while(*p==' ')p++; return p;
}
typedef struct {int x,y,c;char s[160];} drawn_t;
static drawn_t drawn[128];static int drawn_n;
void AW_UIText(int x,int y,const char *s,int c){
    assert(book_depth==1);   /* every line and button word inside the screen's one book font pair */
    assert(drawn_n<128);drawn[drawn_n].x=x;drawn[drawn_n].y=y;drawn[drawn_n].c=c;
    snprintf(drawn[drawn_n].s,sizeof(drawn[0].s),"%s",s);drawn_n++;
}
static const drawn_t *find(const char *s){int k;for(k=0;k<drawn_n;k++)if(!strcmp(drawn[k].s,s))return &drawn[k];return NULL;}
static char keys[256];
void AW_ConsoleCharacter(int x,int y,int c){int n=strlen(keys);(void)x;assert(y==190 && n<255);keys[n]=(char)c;keys[n+1]=0;}
int AW_ConsoleCharWidth(void){return 8;}
int AW_UICursor(int x,int y){(void)x;(void)y;return 1;}
static int inks_cleared,inks_shown_n;static unsigned long inks_shown[3];
void AW_UIInksShown(const unsigned long *rgb,int n){
    int k;
    if(!rgb || !n){inks_cleared++;inks_shown_n=0;return;}
    assert(n<=3);inks_shown_n=n;for(k=0;k<n;k++)inks_shown[k]=rgb[k];
}
/* the window inks: aw_ui.c's entries 240, 236, 253 */
int AW_UIInk(int k){static const int e[3]={240,236,253};return k>=0 && k<3?e[k]:-1;}
/* the scroll's three inks (READER-BUTTON-WORDS-ILLEGIBLE-76): the dialogue's unlit and held golds, color_negative */
static const unsigned long want_inks[3]={0xcaa560UL,0xf3edddUL,0xc83c1eUL};
#define OVER_GOLD AW_UIColor(238,221,170)
static int inks_are(const unsigned long *rgb,int n){return n==3 && rgb && !memcmp(rgb,want_inks,sizeof(want_inks));}
/* the palettes asked for: with the paper's bank (AW_UIPaperPaletteInto) or without it (AW_UIInkPaletteInto), the inks
 * passed */
static int palette_inks_n=-1,palette_inks_ok,ink_palettes;
byte *AW_UIInkPaletteInto(byte *out,const unsigned long *rgb,int n){palette_inks_n=n;palette_inks_ok=inks_are(rgb,n);ink_palettes++;return out;}
/* the reading letters at 13 (aw_ui.c AW_UIReadingMeasure and AW_UIReadingText) when HAVE_LETTERS: 7 pixels a letter,
 * its ink from the pen's second pixel to the word's last but one */
static int have_letters=1;
typedef struct {int size,x,base,c;char s[32];} lettered_t;
static lettered_t lettered[8];static int lettered_n;
int AW_UIReadingMeasure(int size,const char *text,int *ink_left,int *ink_width){
    int n=(int)strlen(text);
    assert(book_depth==1);
    if(!have_letters || size!=13 || !n)return 0;
    if(ink_left)*ink_left=1;
    if(ink_width)*ink_width=7*n-2;
    return 7*n;
}
int AW_UIReadingText(int size,int x,int base,const char *text,int color){
    int pen=AW_UIReadingMeasure(size,text,NULL,NULL);
    if(!pen)return 0;
    assert(lettered_n<8);lettered[lettered_n].size=size;lettered[lettered_n].x=x;lettered[lettered_n].base=base;
    lettered[lettered_n].c=color;snprintf(lettered[lettered_n].s,sizeof(lettered[0].s),"%s",text);lettered_n++;
    return pen;
}
static const lettered_t *word_at(const char *s){int k;for(k=0;k<lettered_n;k++)if(!strcmp(lettered[k].s,s))return &lettered[k];return NULL;}
/* WORD at 13 in its box (left X, width W): its ink (from the pen's x + 1, 7 a letter less 2) centred, baseline 183 */
static void scroll_word(const char *s,int x,int w,int colour){
    const lettered_t *d=word_at(s);int ink=7*(int)strlen(s)-2;
    if(!d || d->x!=x+(w-ink)/2-1 || d->base!=183 || d->size!=13 || d->c!=colour)
        fprintf(stderr,"%s: want %d,183 size 13 colour %d got %d,%d size %d colour %d\n",s,x+(w-ink)/2-1,colour,
                d?d->x:-1,d?d->base:-1,d?d->size:-1,d?d->c:-1);
    assert(d && d->x==x+(w-ink)/2-1 && d->base==183 && d->size==13 && d->c==colour);
}
/* the paper: HAVE_PAPER the art and bank, HAVE_BUTTONS the word pictures (30 x 14) */
static int have_paper=1,have_buttons=0,paper_open,opens,closes;
static char art[16];
typedef struct {char word[16];int state,x,y;} button_t;
static button_t buttons[8];static int buttons_n;
int AW_UIPaperOpen(void){assert(!paper_open);paper_open=1;opens++;return have_paper;}
void AW_UIPaperClose(void){paper_open=0;closes++;}
int AW_UIPaperArt(const char *name,int x,int y){
    assert(paper_open && x==0 && y==0);
    if(!have_paper)return 0;
    snprintf(art,sizeof(art),"%s",name);return 1;
}
int AW_UIPaperButton(const char *name,int state,int x,int y,int *w,int *h){
    assert(paper_open);
    if(!have_paper || !have_buttons)return 0;
    if(w)*w=30;
    if(h)*h=14;
    if(state>=0){assert(buttons_n<8);snprintf(buttons[buttons_n].word,16,"%s",name);
        buttons[buttons_n].state=state;buttons[buttons_n].x=x;buttons[buttons_n].y=y;buttons_n++;}
    return 1;
}
static const button_t *button(const char *w){int k;for(k=0;k<buttons_n;k++)if(!strcmp(buttons[k].word,w))return &buttons[k];return NULL;}
/* the bank's palette whenever the image has one: as if another screen held the paper open, so the reader's hook itself
 * must say when it has none (only while a text is open in the game) */
byte *AW_UIPaperPaletteInto(byte *out,const unsigned long *rgb,int n){
    palette_inks_n=n;palette_inks_ok=inks_are(rgb,n);return have_paper?out:NULL;
}

static void draw(void){
    drawn_n=0;buttons_n=0;keys[0]=0;art[0]=0;book_pairs=0;lettered_n=0;
    AW_ReaderDraw();
    assert(!book_depth && book_pairs==1);   /* one book font pair a screen */
}
static void put32(unsigned char *p,unsigned long v){p[0]=v&255;p[1]=(v>>8)&255;p[2]=(v>>16)&255;p[3]=(v>>24)&255;}
static void write_file(const char *name,const void *data,size_t size){
    FILE *f=fopen(name,"wb");
    assert(f && fwrite(data,1,size,f)==size);fclose(f);
}
/* books.awb as tools/prepare_books.py writes it: entries with FLAGS[i] in their length's top bit */
static char long_text[2048],note_text[512],wide_text[2048];
static void write_books(int with_flags){
    const char *ids[3]={"bk_long","bk_wide","sc_note"},*texts[3]={long_text,wide_text,note_text};
    static unsigned char out[8192];size_t at=8+32+3*40;int i;
    memset(out,0,sizeof(out));
    memcpy(out,"AWB1",4);put32(out+4,3);memcpy(out+8,"Take",4);memcpy(out+24,"Close",5);
    for(i=0;i<3;i++){
        unsigned char *row=out+40+i*40;size_t n=strlen(texts[i]);
        strcpy((char *)row,ids[i]);put32(row+32,(unsigned long)at);
        put32(row+36,(unsigned long)n|(with_flags && i==2?0x80000000UL:0));
        assert(at+n<sizeof(out));memcpy(out+at,texts[i],n);at+=n;
    }
    write_file("books.awb",out,at);
}
static void line_at(const char *s,int x,int base){
    const drawn_t *d=find(s);
    if(!d || d->x!=x || d->y!=base-BASE)fprintf(stderr,"%s: want %d,%d got %d,%d\n",s,x,base,d?d->x:-1,d?d->y+BASE:-1);
    assert(d && d->x==x && d->y==base-BASE);
}
/* three five-letter words (102 pixels), a space and 19, 20, 21 or 22 pixels of i and l: 127 to 130 */
static const char *const wide_lines[4]={"wordy wordy wordy iiiiiiiiil","wordy wordy wordy iiiiiiiiill",
                                        "wordy wordy wordy iiiiiiiiilll","wordy wordy wordy iiiiiiiiillll"};
/* seven words (246), a space and 19 or 20: 271 and 272 */
static const char *const scroll_lines[2]={"wordy wordy wordy wordy wordy wordy wordy iiiiiiiiil",
                                          "wordy wordy wordy wordy wordy wordy wordy iiiiiiiiill"};
/* the widest drawn line at X above the buttons' row */
static int widest(int x,int last){
    int k,w=0;
    for(k=0;k<drawn_n;k++)if(drawn[k].y+BASE<=last){
        assert(drawn[k].x==x || (x==22 && drawn[k].x==171) || (x==171 && drawn[k].x==22));
        if(drawn[k].x==x && measure(drawn[k].s)>w)w=measure(drawn[k].s);
    }
    return w;
}
static void closed_cleanly(void){
    assert(!AW_ReaderActive() && !paper_open && opens==closes);
    assert(!aw_reader_palette || !aw_reader_palette());
}

int main(void)
{
    int i,o;const drawn_t *d;const char *page_text;
    mkdir("reading",0777);
    /* the long book: L01, a new paragraph, L02, another, L03..L30: the left page ends at L09 (156; L10 would be 170) */
    o=snprintf(long_text,sizeof(long_text),"Long Title\n");
    for(i=1;i<=30;i++)o+=snprintf(long_text+o,sizeof(long_text)-o,"%sL%02d",i==1?"":i<=3?"\n\n":"\n",i);
    /* the wide book: lines of 127, 128, 129 and 130 pixels: the left page keeps the first whole, the right the first
     * three (wide_lines) */
    o=snprintf(wide_text,sizeof(wide_text),"Wide\n");
    for(i=0;i<24;i++)o+=snprintf(wide_text+o,sizeof(wide_text)-o,"%s%s",i?"\n":"",wide_lines[i%4]);
    /* the scroll: S01, a new paragraph, S02..S09 (152; S10 would be 166), a blank line that does not fit, S10, S11, a
     * new paragraph, S12..S18 (152 again; S19 would be 166), S19 */
    o=snprintf(note_text,sizeof(note_text),"A Note\n");
    for(i=1;i<=19;i++)o+=snprintf(note_text+o,sizeof(note_text)-o,"%sS%02d",i==1?"":i==2 || i==10 || i==12?"\n\n":"\n",i);
    AW_ReaderInit();

    /* 1. a books.awb of before the flag: every text a book, on the open book */
    write_books(0);
    AW_ReaderDraw();assert(aw_book_reader && aw_worldui_read && aw_reader_palette && !aw_reader_palette());
    assert(aw_book_reader(1) && AW_ReaderActive() && paper_open && opens==1);
    assert(aw_reader_palette()!=NULL && palette_inks_n==0);    /* the paper's palette while it is open, no ink */
    draw();
    assert(!strcmp(art,"spread") && inks_cleared>0 && !inks_shown_n && !text_boxes);
    /* READER-TITLE-SHOWN-TWICE-76: the text only, from the first page's first row, as the original's book window */
    assert(!find("Long Title"));
    line_at("L01",22,26);line_at("L02",22,49);line_at("L03",22,72);line_at("L09",22,156);
    line_at("L10",171,26);line_at("L11",171,40);line_at("L20",171,166);
    assert(!find("L21"));
    dbg_reader("status");assert(strstr(said,"reader: open: \"Long Title\" (bk_long, reference 1), page 1 of 3"));
    /* the buttons' text: Take, Close and Next in the journal's boxes; no Prev on the first screen */
    line_at("Take",60,176+BASE);line_at("Close",196,176+BASE);line_at("Next",270,176+BASE);assert(!find("Prev"));
    assert(find("Close")->c==AW_UIColor(103,65,27) && !lettered_n);
    assert(strstr(keys,"Page 1/2") && strstr(keys,"E: Take") && strstr(keys,"Esc: Close"));
    /* two pages a screen: the arrow turns both */
    {char shown_text[512];int n=AW_ReaderPageText(&page_text);
     assert(n>0 && n<(int)sizeof(shown_text));memcpy(shown_text,page_text,n);shown_text[n]=0;
     assert(strstr(shown_text,"L01") && strstr(shown_text,"L20") && !strstr(shown_text,"L21"));}
    assert(AW_ReaderKey(K_RIGHTARROW));draw();
    line_at("L21",22,26);line_at("L30",22,152);assert(!find("L20") && !find("Long Title") && find("Prev") && !find("Next"));
    assert(strstr(keys,"Page 2/2"));
    assert(AW_ReaderKey(K_RIGHTARROW));draw();assert(find("L21"));   /* no page beyond */
    assert(AW_ReaderKey(K_LEFTARROW));draw();assert(find("L01") && find("L10"));
    /* the page's right half turns on, its left half back (the pointer starts at 160,90) */
    AW_ReaderMouse(40,0);assert(AW_ReaderKey(K_MOUSE1));draw();assert(find("L21"));
    AW_ReaderMouse(-120,0);assert(AW_ReaderKey(K_MOUSE1));draw();assert(find("L01"));
    /* Esc closes it: the paper with it, the palette the game's */
    assert(AW_ReaderKey(K_ESCAPE));closed_cleanly();
    /* the old file's would-be scroll opens as a book too (its text only) */
    assert(aw_book_reader(2));draw();assert(!strcmp(art,"spread"));assert(!find("A Note"));line_at("S01",22,26);
    assert(AW_ReaderKey(K_ESCAPE));closed_cleanly();

    /* 2. the wide book: the left page's lines wrapped at 127, the right page's at 129, exactly */
    assert(aw_worldui_read("bk_wide"));draw();
    assert(widest(22,166)==127 && widest(171,166)==129);
    /* a carried text has Close only: no Take, Enter takes nothing */
    assert(!find("Take") && !strstr(keys,"Take"));
    dbg_reader("close");closed_cleanly();

    /* 3. the scroll flag: the scroll, one page a screen; the blank line that does not fit is left out */
    write_books(1);
    assert(aw_book_reader(2));draw();
    assert(!strcmp(art,"scroll"));
    assert(!find("A Note"));   /* READER-TITLE-SHOWN-TWICE-76: as the original's scroll window */
    line_at("S01",25,31);line_at("S02",25,54);line_at("S09",25,152);assert(!find("S10"));
    assert(strstr(keys,"Page 1/3"));
    /* READER-BUTTON-WORDS-ILLEGIBLE-76: its buttons in the reading letters at 13, centred in the unchanged boxes on the
     * dark back's row, unlit gold; no word at 12; the three inks shown to the reading tables and in its palette */
    scroll_word("Take",60,40,AW_UIInk(0));scroll_word("Close",196,36,AW_UIInk(0));scroll_word("Next",270,32,AW_UIInk(0));
    assert(!word_at("Prev") && !find("Take") && !find("Close") && !find("Next") && lettered_n==3);
    assert(inks_shown_n==3 && inks_are(inks_shown,3));
    assert(aw_reader_palette()!=NULL && palette_inks_ok);
    /* under the pointer the lighter gold (the palette's own 238,221,170), held there the pressed gold */
    AW_ReaderMouse(285-80,180-90);draw();   /* the pointer from 80,90 onto Next (285,180) */
    scroll_word("Next",270,32,OVER_GOLD);scroll_word("Take",60,40,AW_UIInk(0));
    keydown[K_MOUSE1]=1;draw();scroll_word("Next",270,32,AW_UIInk(1));scroll_word("Close",196,36,AW_UIInk(0));
    keydown[K_MOUSE1]=0;AW_ReaderMouse(80-285,90-180);
    assert(AW_ReaderKey(K_RIGHTARROW));draw();line_at("S10",25,31);line_at("S11",25,45);line_at("S12",25,68);
    line_at("S18",25,152);assert(!find("S19") && strstr(keys,"Page 2/3"));
    scroll_word("Prev",14,36,AW_UIInk(0));scroll_word("Next",270,32,AW_UIInk(0));
    assert(AW_ReaderKey(K_RIGHTARROW));draw();line_at("S19",25,31);assert(strstr(keys,"Page 3/3"));
    assert(word_at("Prev") && !word_at("Next"));
    /* Take (E) takes it: closed with its paper, its inks let go */
    i=taken;assert(AW_ReaderKey('e'));assert(taken==i+1);closed_cleanly();assert(!inks_shown_n);
    /* an owned scroll: Steal, unlit in color_negative (the third ink), under the pointer the lighter gold */
    assert(aw_book_reader(4));draw();
    scroll_word("Steal",60,40,AW_UIInk(2));assert(!find("Steal"));
    AW_ReaderMouse(70-80,180-90);draw();scroll_word("Steal",60,40,OVER_GOLD);
    AW_ReaderMouse(80-70,90-180);
    assert(AW_ReaderKey(K_ESCAPE));closed_cleanly();
    /* without the reading letters at 13: the word at 12, centred by its width, on the same baseline and gold */
    have_letters=0;
    assert(aw_book_reader(2));draw();
    line_at("Take",60+(40-measure("Take"))/2,183);line_at("Close",196+(36-measure("Close"))/2,183);
    assert(find("Take")->c==AW_UIInk(0) && !lettered_n);
    assert(AW_ReaderKey(K_ESCAPE));closed_cleanly();
    have_letters=1;
    /* the scroll's lines wrap at 271, exactly */
    {static char saved[sizeof(note_text)];
     memcpy(saved,note_text,sizeof(saved));
     o=snprintf(note_text,sizeof(note_text),"Wide Note\n");
     for(i=0;i<6;i++)o+=snprintf(note_text+o,sizeof(note_text)-o,"%s%s",i?"\n":"",scroll_lines[i%2]);
     write_books(1);assert(aw_worldui_read("sc_note"));draw();
     assert(widest(25,158)==271);
     dbg_reader("close");closed_cleanly();
     memcpy(note_text,saved,sizeof(saved));write_books(1);}

    /* 4. the book's word pictures: centred in the journal's boxes, over under the pointer, pressed while held there;
     * Steal stays text, in red */
    have_buttons=1;
    assert(aw_book_reader(3));draw();
    assert(button("close") && button("close")->x==196+(36-30)/2 && button("close")->y==174 && !find("Close"));
    assert(button("next") && button("next")->x==270+(32-30)/2 && !button("prev") && !button("take"));
    d=find("Steal");assert(d && d->x==60 && d->c==AW_UIColor(170,32,18));
    assert(button("close")->state==0 && !lettered_n);
    AW_ReaderMouse(200-80,180-90);draw();   /* the pointer from 80,90 onto Close (200,180) */assert(button("close")->state==1 && button("next")->state==0);
    keydown[K_MOUSE1]=1;draw();assert(button("close")->state==2 && button("next")->state==0);keydown[K_MOUSE1]=0;
    /* the next screen: Prev's picture in its box as the others */
    assert(AW_ReaderKey(K_RIGHTARROW));draw();
    assert(button("prev") && button("prev")->x==14+(36-30)/2 && button("prev")->y==174 && button("prev")->state==0 &&
           !button("next"));
    /* a click on Close closes, nothing taken */
    i=taken;assert(AW_ReaderKey(K_MOUSE1));assert(taken==i);closed_cleanly();
    /* the pointer on Take's box: dbg reader take on a placed book takes it, closed */
    assert(aw_book_reader(1));draw();assert(button("take") && button("take")->x==60+(40-30)/2);
    dbg_reader("take");assert(taken==i+1);closed_cleanly();
    /* a scroll draws no word picture, its words in the reading letters (READER-BUTTON-WORDS-ILLEGIBLE-76) */
    assert(aw_book_reader(2));draw();assert(!buttons_n);scroll_word("Take",60,40,AW_UIInk(0));
    scroll_word("Close",196,36,OVER_GOLD);   /* the pointer is still on Close */
    assert(AW_ReaderKey(K_ESCAPE));closed_cleanly();
    AW_ReaderMouse(160-200,90-180);

    /* 5. a note of the generic reader: the scroll; Enter its action, Esc none */
    have_buttons=0;
    /* (a form feed ends a page; the blank line after it does not start the next) */
    write_file("reading/note.txt","Orders\nReport to the office.\n\f\nSecond page.",sizeof("Orders\nReport to the office.\n\f\nSecond page."));
    /* a speaker's words: his name over them */
    assert(AW_ReaderOpen("note",1) && paper_open);draw();
    assert(!strcmp(art,"scroll"));line_at("Orders",25,26);line_at("Report to the office.",25,45);
    scroll_word("Take",60,40,AW_UIInk(0));scroll_word("Close",196,36,AW_UIInk(0));scroll_word("Next",270,32,AW_UIInk(0));
    assert(strstr(keys,"Page 1/2") && strstr(keys,"Enter: Take") && !find("Second page."));
    assert(AW_ReaderKey(K_RIGHTARROW));draw();line_at("Second page.",25,31);
    assert(AW_ReaderKey(K_ENTER));assert(AW_ReaderResult()==1);closed_cleanly();
    assert(AW_ReaderOpen("note",2));draw();scroll_word("Duties",60,40,AW_UIInk(0));
    assert(AW_ReaderKey(K_ESCAPE));assert(AW_ReaderResult()==0);closed_cleanly();
    /* READER-TITLE-SHOWN-TWICE-76: a note made from a book record: its text only, the name still in dbg reader status */
    assert(AW_ReaderOpenRecord("note",1) && paper_open);draw();
    assert(!find("Orders"));line_at("Report to the office.",25,31);scroll_word("Take",60,40,AW_UIInk(0));
    dbg_reader("status");assert(strstr(said,"reader: open: \"Orders\" (note, reference 0), page 1 of 2; Take or Close"));
    assert(AW_ReaderKey(K_ENTER));assert(AW_ReaderResult()==1);closed_cleanly();

    /* 6. an image without the paper: the same places on the plain pages; a book on the game's palette, a scroll on the
     * game's with its three inks */
    have_paper=0;
    assert(aw_book_reader(1));assert(!aw_reader_palette());draw();
    assert(!art[0] && !find("Long Title"));line_at("L10",171,26);line_at("Close",196,176+BASE);
    assert(AW_ReaderKey(K_ESCAPE));closed_cleanly();
    i=ink_palettes;
    assert(aw_book_reader(2));assert(aw_reader_palette()!=NULL && ink_palettes==i+1 && palette_inks_ok);draw();
    assert(!art[0]);scroll_word("Take",60,40,AW_UIInk(0));assert(inks_shown_n==3);
    assert(AW_ReaderKey(K_ESCAPE));closed_cleanly();
    have_paper=1;
    puts("reader paper ok: books on the open book (x 22 at 127 and 171 at 129, the journal's rows), scrolls and notes "
         "on the scroll (x 25 at 271), no name over a book's or a scroll's text, the book's word pictures or their text "
         "in three states, the scroll's words at 13 in the dialogue's golds, the paper and its palette only while open");
    return 0;
}
