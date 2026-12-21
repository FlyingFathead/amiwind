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
int AW_PlayerInCombat(void);   /* aw_combat.c: a hostile fighter fights the player */
static char text[8192],title[96];
static unsigned short pages[512];
static int page_count,page,active,action,result;
/* BOOK-READER-58: a book read where it lies. Its text (id1/books.awb, tools/prepare_books.py AWB1) is read on
 * demand by record id into BOOK, allocated on open and freed on close: nothing is resident beyond the open book. */
#define BOOK_TEXT 40000       /* bytes per book: tools/prepare_books.py MAX_TEXT */
#define BOOK_ID 32
#define BOOK_LABEL 16
#define BOOK_PAGES 512
#define READER_LINES 8
#define BOOK_ACTION 4         /* action: a placed book, E takes it */
#define BOOK_BUTTON_Y 170     /* the buttons' row (320x200): "E: Take"/"E: Steal" and "Esc: Close" */
#define BOOK_BUTTON_H 22
#define BOOK_BUTTON_W 116
#define BOOK_TAKE_X 36
#define BOOK_CLOSE_X 168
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
#define PAGE_CARDS (READER_LINES/CARD_LINES)
#define CARD_X 40             /* the card's frame on the page (320x200): its lines' rows, inside the text column */
#define CARD_W 240
#define CARD_Y(line) (37+(line)*14)
#define CARD_H 26
#define VIEW_SIDE 1024        /* the largest side of a picture: tools/book_pictures.py ART_SIDE */
#define VIEW_STEP 40          /* an arrow key's or a wheel step's move of a picture larger than the screen: the
                               * original's scroll step (OpenMW mwgui/scrollwindow.cpp, 40 pixels) */
#define VIEW_HINT 14          /* the keys' line at the foot of the screen */
#define VIEW_HINT_FRAMES 60   /* frames the lettered view names its keys for when it opens */
typedef struct{int number,line;char text[CARD_TEXT+1];}card_t;
static byte *view;            /* the picture shown full screen (AWI1), or NULL: the page is shown */
static int view_number,view_lettered,view_map,view_card,view_x,view_y,view_frames,view_refused=-1,view_why;
/* The card line at P: its number into *NUMBER, its text into LABEL (CARD_TEXT+1), the text after it returned; NULL
 * when P is no card line */
static const char *card_at(const char *p,int *number,char *label)
{
    int i;
    if(p[0]!=READER_CARD || p[1]<'0' || p[1]>'9' || p[2]<'0' || p[2]>'9' || p[3]<'0' || p[3]>'9')return NULL;
    for(i=0;i<CARD_TEXT && p[4+i]>=32 && p[4+i]<=126;i++)label[i]=p[4+i];
    if(!i || (p[4+i] && p[4+i]!='\n'))return NULL;
    label[i]=0;*number=(p[1]-'0')*100+(p[2]-'0')*10+(p[3]-'0');
    return p+4+i+(p[4+i]=='\n');
}
/* the information box shows a card as its text in brackets (INVENTORY-ITEM-INFO-67) */
static void cards_as_text(char *s)
{
    char card[CARD_TEXT+1];int number;size_t n;
    while((s=strchr(s,READER_CARD))!=NULL){
        if(!card_at(s,&number,card)){s++;continue;}
        n=strlen(card);s[0]='[';memcpy(s+1,card,n);s[1+n]=']';
        memmove(s+2+n,s+4+n,strlen(s+4+n)+1);s+=2+n;
    }
}
static void view_free(void){if(view){free(view);view=NULL;}}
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
 * memory (the view is closed then) */
static int view_load(int number,int lettered)
{
    FILE *f=NULL;char path[24];byte head[8],*p;int n,w,h;
    view_free();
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
/* Show card K of the page's N CARDS: its lettered view when the image has one, else its original art. As view_load;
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
static void card_draw(const card_t *c,int ink)
{
    int y=CARD_Y(c->line);
    AW_UIFill(CARD_X,y,CARD_W,1,ink);AW_UIFill(CARD_X,y+CARD_H-1,CARD_W,1,ink);
    AW_UIFill(CARD_X,y,1,CARD_H,ink);AW_UIFill(CARD_X+CARD_W-1,y,1,CARD_H,ink);
    AW_UITextBox(CARD_X,y+1,CARD_W,12,c->text,ink);
    AW_UITextBox(CARD_X,y+13,CARD_W,12,view_refused!=c->number?"Tab: View":view_why<0?"No memory to show it":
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
int AW_ReaderOpen(const char *stem,int on_take)
{
    char path[64],raw[8192],*body;
    int n,i;
    if(strlen(stem)>32)return 0;
    for(i=0;stem[i];i++)if(!((stem[i]>='a' && stem[i]<='z') || (stem[i]>='0' && stem[i]<='9') || stem[i]=='_'))return 0;
    sprintf(path,"reading/%s.txt",stem);n=read_asset(path,(byte *)raw,sizeof(raw));
    if(n<2 || raw[n-1] || memchr(raw,0,n-1))return 0;
    body=strchr(raw,'\n');if(!body || body-raw>95)return 0;
    *body++=0;book_free();strcpy(title,raw);expand(text,sizeof(text),body);
    if(!paginate(text))return 0;
    strcpy(book_id,stem);book_reference=0;book_owned=0;
    page=0;active=1;action=on_take;result=0;IN_AWClearButtons();return 1;
}
static void book_free(void){view_free();view_refused=-1;if(book){free(book);book=NULL;}}
static unsigned long u32le(const byte *p){return (unsigned long)p[0]|((unsigned long)p[1]<<8)|((unsigned long)p[2]<<16)|((unsigned long)p[3]<<24);}
static void book_word(char *out,int size,const byte *raw,const char *fallback){
    int i;
    for(i=0;i<BOOK_LABEL && raw[i];i++)if(raw[i]<32 || raw[i]>126)break;
    if(i==BOOK_LABEL || !i || raw[i]){strcpy(out,fallback);return;}
    memcpy(out,raw,i);out[i]=0;(void)size;
}
/* Lay BODY out into pages of READER_LINES lines at the reader's width; a form feed starts a new page, a card
 * (BOOK-PICTURE-MARKER-SHOWN-67) takes CARD_LINES lines and is never split over two pages. */
static int paginate(const char *body)
{
    const char *p=body,*before,*next;char line[128],card[CARD_TEXT+1];int lines,number;
    page_count=0;AW_UIBookBegin();
    while(*p && page_count<BOOK_PAGES){
        pages[page_count++]=(unsigned short)(p-body);
        for(lines=0;lines<READER_LINES && *p;){
            if(*p=='\f'){p++;break;}
            if((next=card_at(p,&number,card))!=NULL){
                if(lines && lines+CARD_LINES>READER_LINES)break;
                p=next;lines+=CARD_LINES;continue;
            }
            before=p;p=AW_UILine(p,274,line,sizeof(line));lines++;
            if(p==before){AW_UIBookEnd();return 0;}
        }
    }
    AW_UIBookEnd();
    if(*p)return 0;
    if(!page_count){pages[0]=0;page_count=1;}
    return 1;
}
/* The page shown, line by line as paginate laid it out: its cards into CARDS (at most PAGE_CARDS; NULL: none), their
 * count returned; with INK >= 0 the page's lines and cards are drawn (between AW_UIBookBegin and AW_UIBookEnd) */
static int page_walk(card_t *cards,int ink)
{
    const char *p=body_text()+pages[page],*end=page+1<page_count?body_text()+pages[page+1]:NULL,*next;
    char line[128];card_t c;int i=0,n=0;
    while(i<READER_LINES && *p && *p!='\f' && p!=end){
        if((next=card_at(p,&c.number,c.text))!=NULL){
            c.line=i;
            if(ink>=0)card_draw(&c,ink);
            if(cards && n<PAGE_CARDS)cards[n++]=c;
            i+=CARD_LINES;p=next;continue;
        }
        p=AW_UILine(p,274,line,sizeof(line));
        if(ink>=0)AW_UIText(22,39+i*14,line,ink);
        i++;
    }
    return n;
}
static int page_cards(card_t *cards){int n;AW_UIBookBegin();n=page_walk(cards,-1);AW_UIBookEnd();return n;}
/* the card of the page's N CARDS under the mouse, or -1 */
static int card_under(const card_t *cards,int n)
{
    int k;
    for(k=0;k<n;k++)if(mouse_x>=CARD_X && mouse_x<CARD_X+CARD_W && mouse_y>=CARD_Y(cards[k].line) &&
                       mouse_y<CARD_Y(cards[k].line)+CARD_H)return k;
    return -1;
}
/* a key while a picture is shown: Esc, Enter or a click goes back to the page; Tab switches between a map's
 * lettered view and its original art; the arrows (and W A S D) and the wheel move a picture larger than the screen;
 * Page Up and Page Down show the page's other pictures. Every key stays here. */
static int view_key(int key)
{
    card_t cards[PAGE_CARDS];int n,r,was;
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
    card_t cards[PAGE_CARDS];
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
    if(!size || size>BOOK_TEXT || offset+size>(unsigned long)length || !(book=(char *)AW_TryMalloc(size+1))){fclose(f);return 0;}
    if(fseek(f,base+(long)offset,SEEK_SET) || fread(book,1,size,f)!=size){fclose(f);book_free();return 0;}
    fclose(f);book[size]=0;
    if(memchr(book,0,size) || !(nl=strchr(book,'\n')) || nl-book>95){book_free();return 0;}
    *nl=0;strcpy(title,book);memmove(book,nl+1,strlen(nl+1)+1);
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
/* 1, or with TAKE what the placed take answered (0: refused) */
static int close_reader(int take)
{
    unsigned reference=book_reference;int was_book=book!=NULL;
    active=0;book_free();book_reference=0;IN_AWClearButtons();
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
        else{active=0;book_free();IN_AWClearButtons();}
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
    result=action;active=0;book_free();IN_AWClearButtons();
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
/* BOOK-PICTURE-MARKER-SHOWN-67: dbg reader view [N] shows the page's Nth picture (1, the first, by default) as Tab or
 * a click on its card does, original switches a shown map to its original art (Tab), back returns to the page (Esc) */
static void view_command(char *word)
{
    card_t cards[PAGE_CARDS];int n,k,r;const char *which=Cmd_Argc()>2?Cmd_Argv(2):"1";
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
    card_t cards[PAGE_CARDS];
    unsigned reference=book_reference;int owned=book_owned,where_it_lies=action==BOOK_ACTION,take,r,n,k;
    if(!Q_strcasecmp(word,"status")){
        if(!active){Con_Printf("reader: closed\n");return;}
        Con_Printf("reader: open: \"%s\" (%s, reference %lu), page %ld of %ld; %s\n",title,book_id,
                   (unsigned long)reference,(long)page+1,(long)page_count,
                   where_it_lies?(!take_allowed()?"Close only (no Take before the Inventory window)":owned?"Steal or Close":
                           "Take or Close"):action==1?"Take or Close":action==2?"Duties or Close":
                   action==3?"Accept or Close":"Close only");
        n=page_cards(cards);
        for(k=0;k<n;k++)Con_Printf("reader: picture %ld of the page: \"%s\" (picture %03ld)\n",(long)k+1,cards[k].text,
                                   (long)cards[k].number);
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
    end=page+1<page_count?body_text()+pages[page+1]:p+strlen(p);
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
int AW_ReaderKey(int key)
{
    card_t cards[PAGE_CARDS];int n,k;
    if(!active || key_dest!=key_game)return 0;
    /* BOOK-PICTURE-MARKER-SHOWN-67: a picture shown takes every key; Tab (the page's first picture) or a click on a
     * card shows it */
    if(view)return view_key(key);
    if(key==K_TAB || key==K_MOUSE1){
        n=page_cards(cards);k=key==K_MOUSE1?card_under(cards,n):n?0:-1;
        if(k>=0){view_open(cards,n,k);return 1;}
    }
    if(action==BOOK_ACTION){
        /* a placed book: arrows and page keys turn pages, E (or Enter) takes it, Esc closes; the mouse clicks the
         * buttons (BOOK_BUTTON_Y) or the page arrows at either side. PROMPT-KEYS-BOUND-75: the key bound to the use
         * command takes it too (the button names that key) */
        if(key!=K_MOUSE1 && AW_TextKeyIs(key,"+aw_use"))key='e';
        if(key==K_MOUSE1){
            if(mouse_y<BOOK_BUTTON_Y)key=mouse_x<160?K_LEFTARROW:K_RIGHTARROW;
            else if(mouse_x>=BOOK_TAKE_X && mouse_x<BOOK_TAKE_X+BOOK_BUTTON_W)key='e';
            else if(mouse_x>=BOOK_CLOSE_X && mouse_x<BOOK_CLOSE_X+BOOK_BUTTON_W)key=K_ESCAPE;
            else return 1;
        }
        if((key==K_LEFTARROW || key==K_UPARROW || key==K_PGUP || key=='a' || key=='A') && page>0)page--;
        else if((key==K_RIGHTARROW || key==K_DOWNARROW || key==K_PGDN || key==K_SPACE || key=='d' || key=='D') &&
                page+1<page_count)page++;
        else if((key=='e' || key=='E' || key==K_ENTER) && take_allowed())close_reader(1);
        else if(key==K_ESCAPE)close_reader(0);
        return 1;
    }
    if(key=='a' || key=='A')key=K_LEFTARROW;
    if(key=='d' || key=='D')key=K_RIGHTARROW;
    if(key=='w' || key=='W')key=K_LEFTARROW;
    if(key=='s' || key=='S')key=K_RIGHTARROW;
    if(key==K_MOUSE1){
        if(mouse_y>=168)key=mouse_x<106?K_LEFTARROW:mouse_x>212?K_RIGHTARROW:K_ENTER;
        else return 1;
    }
    if(key==K_LEFTARROW && page>0)page--;
    if((key==K_RIGHTARROW || key==K_SPACE) && page+1<page_count)page++;
    if(key==K_ENTER || key=='t' || key==K_ESCAPE){
        if(key!=K_ESCAPE)result=action;
        active=0;book_free();IN_AWClearButtons();
    }
    return 1;
}
void AW_ReaderDraw(void)
{
    int ink;char line[128];
    /* switch "E: Read" on: the inventory's hook to this reader (aw_inventory.c AW_ItemPrompt, placed_use) */
    if(!aw_book_reader)aw_book_reader=book_open;
    if(!aw_worldui_read)aw_worldui_read=carried_open;
    if(!aw_worldui_in_combat)aw_worldui_in_combat=AW_PlayerInCombat;   /* BOOK-READ-IN-COMBAT-70: no carried book in a fight */
    if(!aw_worldui_book_text)aw_worldui_book_text=book_text;   /* INVENTORY-ITEM-INFO-67 */
    if(!active || key_dest!=key_game)return;
    if(view){view_draw();return;}   /* BOOK-PICTURE-MARKER-SHOWN-67: a picture full screen */
    AW_UIBox(2,2,316,196);
    /* Texture noise and curled edges obscure small text at 320x200. Keep the
     * converted artwork available, but use a full, clear reading surface. */
    AW_UIFill(10,10,300,180,AW_UIColor(255,255,255));
    ink=AW_UIColor(0,0,0);AW_UIBookBegin();
    AW_UITextBox(18,13,284,20,title,ink);
    page_walk(NULL,ink);   /* the page's lines and its pictures' cards */
    AW_UIBookEnd();
    if(action==BOOK_ACTION){
        /* BOOK-READER-58: the page count, then the two buttons; Take is white, Steal red (it belongs to someone) */
        sprintf(line,"< %ld/%ld >",(long)page+1,(long)page_count);
        AW_UIBookBegin();AW_UITextBox(10,152,300,16,line,ink);AW_UIBookEnd();
        if(take_allowed()){     /* PRISON-SHIP-ITEMS-TAKEABLE-65: no Take before the Inventory window is allowed */
            AW_UIBox(BOOK_TAKE_X,BOOK_BUTTON_Y,BOOK_BUTTON_W,BOOK_BUTTON_H);
            /* PROMPT-KEYS-BOUND-75: the key bound to the use command (it takes here too), never a fixed E */
            if(!AW_TextUsePrompt(book_owned?"Steal":book_take,line,sizeof(line)))
                Q_snprintf(line,sizeof(line),"%s",book_owned?"Steal":book_take);
            AW_UITextBox(BOOK_TAKE_X,BOOK_BUTTON_Y,BOOK_BUTTON_W,BOOK_BUTTON_H,line,
                         book_owned?AW_UIColor(220,40,40):AW_UIColor(255,255,255));
        }
        AW_UIBox(BOOK_CLOSE_X,BOOK_BUTTON_Y,BOOK_BUTTON_W,BOOK_BUTTON_H);
        Q_snprintf(line,sizeof(line),"Esc: %s",book_close);
        AW_UITextBox(BOOK_CLOSE_X,BOOK_BUTTON_Y,BOOK_BUTTON_W,BOOK_BUTTON_H,line,AW_UIColor(255,255,255));
        if(!AW_UICursor(mouse_x,mouse_y)){AW_UIFill(mouse_x,mouse_y,2,6,ink);AW_UIFill(mouse_x,mouse_y,6,2,ink);}
        return;
    }
    sprintf(line,"< %ld/%ld >  Enter: %s  Esc: close",(long)page+1,(long)page_count,
            action==1?"Take":action==2?"Duties":action==3?"Accept":"Close");
    AW_UIBookBegin();AW_UITextBox(10,168,300,22,line,ink);AW_UIBookEnd();
    if(!AW_UICursor(mouse_x,mouse_y)){AW_UIFill(mouse_x,mouse_y,2,6,ink);AW_UIFill(mouse_x,mouse_y,6,2,ink);}
}
