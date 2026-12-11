/* SPDX-License-Identifier: GPL-2.0-or-later
 * DBG-HELP-WINDOW-73 (aw_helpwin.h): the console help window. dbg help opens it by default (aw_console_help_displaystyle
 * 2; 1 keeps the console listing), dbg help win always: drawn like the inventory window, in the console's place while
 * the console is down. The title "AmiWind Console Help" in the original title bar (the game's font, as every window
 * title); everything else in the console font (aw_console_glyphs.c): the group titles, two columns (the command words
 * in one colour, what they do in another, wrapped at the words) and, under a bar at the bottom, the grey line saying
 * Esc leaves it. The list keys of every list window scroll it (aw_listnav.h, INVENTORY-ARROWS-SCROLL-62: Up/Down, W/S,
 * the wheel, Page Up/Down, Home/End); Esc closes it and the console is there again.
 * ONE SOURCE: the rows are those of the command table as aw_console.c walks it (AW_ConsoleHelpWalk), the same walk the
 * console listing prints; nothing of a command's text is kept here.
 * DEBUG COSTS NOTHING BY DEFAULT: nothing is held or done while it is closed (one pointer, tested when the console is
 * drawn and when it takes a key). Opening reads the table once and keeps its text (at most the table's 64 KiB and the
 * marks) and one 12-byte entry per row until it closes; the open line on the console says how much. */
#include "quakedef.h"
#include "aw_tryalloc.h"
#include "aw_listnav.h"
#include "aw_helpwin.h"

#define HW_TITLE "AmiWind Console Help"
#define HW_FOOTER "Esc to exit AmiWind console help"
#define HW_TOP 22                       /* the first row's letters (the list box from y 18, as the active effects list) */
#define HW_ROW 8
#define HW_VISIBLE 19
#define HW_X 10
#define HW_CMD 19                       /* the command column in letters (4 pixels each): the longest words today, 18 */
#define HW_TEXT_X (HW_X+(HW_CMD+1)*4)   /* the explanation column, one letter after the commands */
#define HW_TEXT 52                      /* its letters: to x 298, before the scroll bar */
#define HW_WIDE 72                      /* a group title, a note or words too long for their column: the whole row */
#define HW_SCROLL_X 304
#define HW_BAND_X (HW_X-2)              /* a row's band (a group title's background, a row's place in the report) */
#define HW_BAND_W (HW_SCROLL_X-4-HW_BAND_X)
#define HW_BAR_Y 181                    /* the bar under the list box; the grey line under it ends by y 188 */
#define HW_FOOTER_Y 183
#define HW_POOL (AW_DEBUG_CATALOGUE_BYTES+8192L)  /* the table's text (aw_helpwin.h's cap at most) and the marks */

typedef struct {unsigned char kind,len,space,unused;long words,text;} hw_row_t;
typedef struct {
    char *pool;long used;int cut;       /* the walked text: tag byte, string, NUL (G/g group, C words + A text, N note) */
    hw_row_t *row;int rows,last;
    int top,start,mode,found,entries,groups;
    char word[32],group[32];
    unsigned long filter;
    int c_group,c_band,c_cmd,c_text,c_note,c_grey,c_bar,c_gold,c_black;
} hw_t;
static hw_t *hw;

int AW_HelpWinActive(void){return hw!=NULL;}
void AW_HelpWinClose(void){
    if(!hw)return;
    if(hw->row)free(hw->row);
    if(hw->pool)free(hw->pool);
    free(hw);hw=NULL;
}
/* the walk's rows into the pool: mode 0 every row and the notes, 1 the rows whose words start with the word, 2 every
 * row and the notes, the first group the word names marked (its title is where the view opens) */
static void put(hw_t *w,char tag,const char *a,const char *b){
    long n=(long)strlen(a),m=(long)strlen(b);
    if(w->cut || w->used+n+m+2>HW_POOL){w->cut=1;return;}
    w->pool[w->used++]=tag;memcpy(w->pool+w->used,a,n);memcpy(w->pool+w->used+n,b,m);
    w->used+=n+m;w->pool[w->used++]=0;
}
static void collect(void *ctx,const char *group,const char *words,const char *arguments,const char *mark){
    hw_t *w=(hw_t *)ctx;int named;
    if(!group){if(w->mode!=1)put(w,'N',arguments,"");return;}
    if(w->mode==1 && !AW_ConsoleHelpPrefix(words,w->word))return;
    if(w->cut || w->used+(long)strlen(words)+(long)strlen(arguments)+(long)strlen(mark)+(long)strlen(group)+8>HW_POOL){
        w->cut=1;return;
    }
    if(strcmp(w->group,group)){
        named=w->mode==2 && !w->found && AW_ConsoleHelpGroup(group,w->word);
        strncpy(w->group,group,sizeof(w->group)-1);w->group[sizeof(w->group)-1]=0;
        put(w,named?'g':'G',group,"");w->groups++;
        if(named)w->found=1;
    }
    put(w,'C',words,"");put(w,'A',arguments,mark);w->entries++;
}
/* the rows: counted (FILL 0), then written */
static int add(hw_t *w,int fill,int n,int kind,long words,long text,int len,int space){
    if(fill && n<w->rows){
        hw_row_t *r=&w->row[n];
        r->kind=(unsigned char)kind;r->len=(unsigned char)len;r->space=(unsigned char)space;r->unused=0;
        r->words=words;r->text=text;
    }
    w->last=kind;return n+1;
}
/* TEXT wrapped at the words into rows of at most WIDTH letters (a word longer than a row is cut); the first row is
 * FIRST (with WORDS), the others NEXT. A space at a wrap is left out and the next row says so (its SPACE); a space
 * that ends the text is kept as a row of its own, so the rows give the text back exactly. */
static int wrap(hw_t *w,int fill,int n,int first,int next,long words,long text,int width){
    const char *t=w->pool+text;int len,rest,space=0,kind=first;
    do{
        rest=(int)strlen(t);
        if(rest<=width)len=rest;
        else{
            for(len=width;len>0 && t[len]!=' ';len--);
            if(!len)len=width;
        }
        n=add(w,fill,n,kind,kind==first?words:-1L,(long)(t-w->pool),len,space);
        t+=len;space=0;kind=next;
        if(*t==' ' && t[1]){t++;space=1;}
    }while(*t);
    return n;
}
static int layout(hw_t *w,int fill){
    long at=0,words=-1,s;int n=0,len;char tag;
    w->last=0;
    while(at<w->used){
        tag=w->pool[at++];s=at;at+=(long)strlen(w->pool+s)+1;
        if(tag=='G' || tag=='g'){
            if(n)n=add(w,fill,n,AW_HELP_BLANK,-1L,s,0,0);
            if(tag=='g')w->start=n;
            len=(int)strlen(w->pool+s);
            n=add(w,fill,n,AW_HELP_GROUP,-1L,s,len<HW_WIDE?len:HW_WIDE,0);
        }else if(tag=='N'){
            if(n && w->last!=AW_HELP_NOTE)n=add(w,fill,n,AW_HELP_BLANK,-1L,s,0,0);
            n=wrap(w,fill,n,AW_HELP_NOTE,AW_HELP_NOTE,-1L,s,HW_WIDE);
        }else if(tag=='C')words=s;
        else if(tag=='A' && words>=0){
            /* words longer than their column take the row alone; what they do starts on the next */
            if((int)strlen(w->pool+words)>HW_CMD){
                n=add(w,fill,n,AW_HELP_COMMAND,words,s,0,0);
                if(w->pool[s])n=wrap(w,fill,n,AW_HELP_MORE,AW_HELP_MORE,-1L,s,HW_TEXT);
            }else n=wrap(w,fill,n,AW_HELP_COMMAND,AW_HELP_MORE,words,s,HW_TEXT);
            words=-1;
        }
    }
    return n;
}
static int walk(hw_t *w,int mode){
    w->used=0;w->cut=w->found=w->entries=w->groups=0;w->group[0]=0;w->mode=mode;
    return AW_ConsoleHelpWalk(collect,w,mode!=1);
}
int AW_HelpWinOpen(const char *word){
    hw_t *w;int rows,i,last;
    AW_HelpWinClose();
    if(!(w=(hw_t *)AW_TryCalloc(1,sizeof(*w))))return -1;
    if(!(w->pool=(char *)AW_TryMalloc((unsigned long)HW_POOL))){free(w);return -1;}
    w->filter=2166136261UL;
    if(word && *word){
        for(i=0;word[i] && i<(int)sizeof(w->word)-1;i++)w->word[i]=word[i];
        w->word[i]=0;
        for(i=0;w->word[i];i++)w->filter=(w->filter^(unsigned char)w->word[i])*16777619UL;
        if(!walk(w,1)){free(w->pool);free(w);return -1;}
        if(!w->entries){
            if(!walk(w,2)){free(w->pool);free(w);return -1;}
            if(!w->found){free(w->pool);free(w);return 0;}
        }
    }else if(!walk(w,0)){free(w->pool);free(w);return -1;}
    rows=layout(w,0);
    if(rows<1 || !(w->row=(hw_row_t *)AW_TryMalloc((unsigned long)rows*sizeof(hw_row_t)))){free(w->pool);free(w);return -1;}
    w->rows=rows;layout(w,1);
    last=w->rows-HW_VISIBLE;if(last<0)last=0;
    w->top=w->mode==2?w->start:0;
    if(w->top>last)w->top=last;
    w->c_group=AW_UIColor(255,224,128);w->c_band=AW_UIColor(48,39,22);w->c_cmd=AW_UIColor(223,199,144);
    w->c_text=AW_UIColor(196,196,196);w->c_note=AW_UIColor(150,135,104);w->c_grey=AW_UIColor(144,144,144);
    w->c_bar=AW_UIColor(150,135,104);w->c_gold=AW_UIColor(223,199,144);w->c_black=AW_UIColor(0,0,0);
    hw=w;
    Con_Printf("Help window: %d commands in %d groups, %d rows (%ld bytes while open); Esc closes it\n",w->entries,
               w->groups,w->rows,(long)(sizeof(*w)+HW_POOL+(long)w->rows*(long)sizeof(hw_row_t)));
    if(w->cut)Con_Printf("Help window: not every command fitted; dbg help here lists them all\n");
    return 1;
}
int AW_HelpWinKey(int key){
    int last;
    if(!hw)return 0;
    if(key==K_ESCAPE){AW_HelpWinClose();return 1;}
    /* the view scrolls a row at a time: the list rule's selection is the first row shown, over every place it can take */
    last=hw->rows-HW_VISIBLE;if(last<0)last=0;
    AW_ListNavKey(key,&hw->top,NULL,last+1,HW_VISIBLE);
    return 1;   /* every other key is the window's while it is open: the input line under it stays as it was */
}
int AW_HelpWinRows(void){return hw?hw->rows:0;}
int AW_HelpWinTop(void){return hw?hw->top:0;}
int AW_HelpWinVisible(void){return HW_VISIBLE;}
static void row_text(const hw_row_t *r,char *out,int capacity){
    int n=r->len<capacity-1?r->len:capacity-1;
    memcpy(out,hw->pool+r->text,(size_t)n);out[n]=0;
}
int AW_HelpWinRow(int i,int *kind,const char **words,char *text,int capacity,int *space){
    const hw_row_t *r;
    if(!hw || i<0 || i>=hw->rows || capacity<1)return 0;
    r=&hw->row[i];
    if(kind)*kind=r->kind;
    if(words)*words=r->kind==AW_HELP_COMMAND?hw->pool+r->words:NULL;
    row_text(r,text,capacity);
    if(space)*space=r->space;
    return 1;
}
unsigned long AW_HelpWinScreenMark(void){
    unsigned long m;
    if(!hw)return 0;
    m=((unsigned long)hw->top*2654435761UL)^((unsigned long)hw->rows<<11)^hw->filter^(unsigned long)hw->mode;
    return m?m:1;
}
int AW_HelpWinDraw(void){
    int i,n,y,len;const hw_row_t *r;const char *words;char piece[HW_WIDE+1];
    if(!hw)return 0;
    if(key_dest!=key_console){AW_HelpWinClose();return 0;}   /* the console went up (toggled, a menu, a window) */
    AW_UIFill(0,0,320,200,hw->c_black);AW_UIBox(2,2,316,196);
    AW_UISmallBegin();
    if(!aw_title_bar || !aw_title_bar(6,6,308,HW_TITLE))AW_UITextCentred(6,6,308,12,HW_TITLE,hw->c_gold);
    AW_UISmallEnd();
    AW_UIBox(4,18,312,160);
    for(i=0;i<HW_VISIBLE && (n=hw->top+i)<hw->rows;i++){
        r=&hw->row[n];y=HW_TOP+i*HW_ROW;row_text(r,piece,sizeof(piece));
        if(r->kind==AW_HELP_GROUP){
            AW_UIFill(HW_BAND_X,y-1,HW_BAND_W,HW_ROW-1,hw->c_band);
            AW_SmallStringColor(HW_X,y,HW_WIDE*4,piece,hw->c_group);
        }else if(r->kind==AW_HELP_COMMAND){
            words=hw->pool+r->words;len=(int)strlen(words);
            AW_SmallStringColor(HW_X,y,(len>HW_CMD?HW_WIDE:HW_CMD)*4,words,hw->c_cmd);
            if(r->len)AW_SmallStringColor(HW_TEXT_X,y,HW_TEXT*4,piece,hw->c_text);
        }else if(r->kind==AW_HELP_MORE)AW_SmallStringColor(HW_TEXT_X,y,HW_TEXT*4,piece,hw->c_text);
        else if(r->kind==AW_HELP_NOTE && r->len)AW_SmallStringColor(HW_X,y,HW_WIDE*4,piece,hw->c_note);
    }
    if(hw->rows>HW_VISIBLE)AW_UIScrollbar(HW_SCROLL_X,HW_TOP,HW_VISIBLE*HW_ROW,hw->rows,HW_VISIBLE,hw->top);
    AW_UIFill(8,HW_BAR_Y,304,1,hw->c_bar);
    len=(int)strlen(HW_FOOTER)*4;
    AW_SmallStringColor((320-len)/2,HW_FOOTER_Y,len,HW_FOOTER,hw->c_grey);
    scr_copyeverything=1;
    return 1;
}

/* DBG-SCREEN-REPORT-73 (aw_screen.h, docs/DEBUG_SCREEN_REPORT.md, schema aw-screen 1): the window in the screen report,
 * called only while a report is made; it reads the window, never changes it. The window "dbghelp" (modal: it takes the
 * keys), its frame and title; each row shown as drawn (the same rectangles the console letters cover, so the frame's
 * own record of them is the same text): a group's title "heading", a command's words "label", what it does "line", a
 * note and the grey line at the bottom "text"; then the targets: each command row shown (id row:WORDS, its band; the
 * window takes no clicks and the console has no pointer, so "on" is false and there is no pointer), the scroll bar
 * while the list scrolls (its key Page Down) and Close (the grey line, its key Esc).
 * Compiled once the screen report is in the tree (aw_screen.h); aw_screen.c calls it. */
#if defined(__has_include)
#if __has_include("aw_screen.h")
#include "aw_screen.h"
#endif
#endif
#ifdef AW_SCREEN_H
void AW_HelpWinScreen(const aw_screen_sink_t *k);
static void hw_rect(int r[4],int x,int y,int w,int h){r[0]=x;r[1]=y;r[2]=w;r[3]=h;}
void AW_HelpWinScreen(const aw_screen_sink_t *k){
    static const int frame[4]={2,2,316,196};
    int i,n,y,len,r[4];const hw_row_t *row;const char *words;char piece[HW_WIDE+1];
    if(!hw || key_dest!=key_console || k->window(k->report,"dbghelp",HW_TITLE,1,frame)<0)return;
    for(i=0;i<HW_VISIBLE && (n=hw->top+i)<hw->rows;i++){
        row=&hw->row[n];y=HW_TOP+i*HW_ROW;row_text(row,piece,sizeof(piece));len=(int)strlen(piece);
        if(row->kind==AW_HELP_GROUP && len){hw_rect(r,HW_X,y,4*len-1,5);k->text(k->report,"dbghelp","heading",r,piece);}
        else if(row->kind==AW_HELP_COMMAND){
            int wl;words=hw->pool+row->words;wl=(int)strlen(words);
            if(wl>HW_WIDE)wl=HW_WIDE;
            hw_rect(r,HW_X,y,4*wl-1,5);k->text(k->report,"dbghelp","label",r,words);
            if(len){hw_rect(r,HW_TEXT_X,y,4*len-1,5);k->text(k->report,"dbghelp","line",r,piece);}
        }else if(row->kind==AW_HELP_MORE && len){hw_rect(r,HW_TEXT_X,y,4*len-1,5);k->text(k->report,"dbghelp","line",r,piece);}
        else if(row->kind==AW_HELP_NOTE && len){hw_rect(r,HW_X,y,4*len-1,5);k->text(k->report,"dbghelp","text",r,piece);}
    }
    len=(int)strlen(HW_FOOTER);hw_rect(r,(320-4*len)/2,HW_FOOTER_Y,4*len-1,5);
    k->text(k->report,"dbghelp","text",r,HW_FOOTER);
    for(i=0;i<HW_VISIBLE && (n=hw->top+i)<hw->rows;i++){
        row=&hw->row[n];if(row->kind!=AW_HELP_COMMAND)continue;
        words=hw->pool+row->words;hw_rect(r,HW_BAND_X,HW_TOP+i*HW_ROW-1,HW_BAND_W,HW_ROW-1);
        k->target(k->report,"dbghelp","row","row",words,r,words,NULL,0,0,0,NULL);
    }
    if(hw->rows>HW_VISIBLE){
        hw_rect(r,HW_SCROLL_X,HW_TOP,10,HW_VISIBLE*HW_ROW);
        k->target(k->report,"dbghelp","bar","bar","list",r,"",NULL,1,0,0,"PgDn");
    }
    len=(int)strlen(HW_FOOTER)*4;hw_rect(r,(320-len)/2,HW_BAR_Y,len,8);
    k->target(k->report,"dbghelp","button","button","close",r,HW_FOOTER,NULL,1,0,0,"Esc");
}
#endif
