/* SPDX-License-Identifier: GPL-2.0-or-later
 * ENCHANT-WINDOW-73: the Enchanting window (aw_enchwin.h, docs/ENCHANTING_WINDOW.md): its drawing, its click test and
 * its keys. The caller's view in, the player's choice out; the enchanting itself stays in aw_dialwin.c. Every place is
 * laid out from the inventory window's frame and panes (aw_worldui.c inventory_draw) and the shared layout's edge and
 * button row (aw_layout.h); the text is the console font (3 x 5 letters every 4 pixels), the title the game's font in
 * the title bar's plaque. The click test, the screen report's targets and the drawing use the same places (places()). */
#include <stdio.h>
#include <string.h>
#include "quakedef.h"
#include "aw_layout.h"
#include "aw_listnav.h"
#include "aw_listbox.h"
#include "aw_ui_arrow.h"
#include "aw_enchwin.h"

/* ---- the places (320 x 200) ---- */
#define IN (aw_layout_metrics.edge+1)   /* a text's first pixel inside a pane: the frame's edge and one clear pixel */
#define CH (aw_layout_metrics.console_char)
#define LINE_PITCH 7                         /* a console line: 5 rows of letters and 2 between */
static const int FRAME[4]={2,2,316,196},TITLE[4]={6,6,308,12};
/* the main screen: the name and the two slots, the figures, the effects; the pickers and the editor: one pane */
static const int TOP[4]={4,18,206,66},STATS[4]={212,18,104,66},LIST[4]={4,86,312,84},FULL[4]={4,18,312,152};
#define BUTTON_H 15
#define SLOT 20                         /* an item or soul slot: a 16 x 16 picture inside a thin frame */
#define ROW_Y (LIST[1]+IN+9)            /* the Effects list: under its header and rule */
#define ROW_H 16                        /* two lines of the effect's sentence */
#define ROWS ((LIST[1]+LIST[3]-IN-ROW_Y)/ROW_H)
#define SCROLL_X (LIST[0]+LIST[2]-IN-10)
#define COST_R (SCROLL_X-3)             /* the cost column's right edge (one past its last pixel) */
#define COST_W (5*4-1)
#define TEXT_X (LIST[0]+IN+12+4)        /* after the effect's 12 x 12 icon */
#define TEXT_R (COST_R-COST_W-4)
/* a picker: the filter, the column header and its rule, the rows, the hint */
#define PICK_Y (FULL[1]+IN+23)
#define PICK_END (FULL[1]+FULL[3]-IN-10)
#define HINT_Y (FULL[1]+FULL[3]-IN-7)
#define FULL_R (FULL[0]+FULL[2]-IN)
/* the effect editor's rows: the label, the arrows, the bar (or the choice), the value */
#define FIELD_Y PICK_Y
#define FIELD_H 16
#define LESS_X 92
#define BAR_X 104
#define BAR_W 128
#define MORE_X (BAR_X+BAR_W+4)
#define VALUE_X (MORE_X+AW_UI_ARROW_DEPTH+5)

static int picker_row_h(int screen){return screen==AW_EW_EFFECTS?13:18;}
static int picker_rows(int screen){return (PICK_END-PICK_Y)/picker_row_h(screen);}

/* ---- the words ---- */
static const char *const word_default[AW_EW_WORDS]={
    "Enchanting","Select Item","Soul Gems with Souls","Magic Effects","Customize Effect","Name","Item",
    "no item: choose one","no soul gem: choose one","Effects","No effects yet: choose Add Effect","Cost","Enchantment",
    "Cast Cost","Charge","Chance","Price","Gold","Add Effect","Create","Buy",
    "Cancel","OK","Delete","Filter","Type to filter, Enter to choose, Esc to go back","Type","Enchant Pts",
    "Count","Soul","School","Base Cost","Range","Skill","Attribute",
    "Magnitude Min","Magnitude Max","Duration","Area","Effect Cost","Nothing to choose","Left/Right change, Enter OK, Esc Cancel",
    "Tab next, Enter choose"};
const char *AW_EnchWinWord(const aw_enchwin_t *w,int word){
    if(word<0 || word>=AW_EW_WORDS)return "";
    return w && w->v && w->v->word[word] && w->v->word[word][0]?w->v->word[word]:word_default[word];
}
#define WORD(n) AW_EnchWinWord(w,AW_EW_W_##n)

/* ---- the text: every line through these, so a text that does not fit whole is counted ---- */
/* A line of N console characters is 4N - 1 pixels of ink, and the console font draws a character only where its whole
 * 4-pixel advance fits the width it is given (aw_console_glyphs.c AW_SmallStringColor): a field WIDTH wide from its left
 * edge holds WIDTH / 4 of them (fits); a text placed by its ink (right-aligned, centred) holds (WIDTH + 1) / 4 (ink_fits). */
static int px_of(int chars){return chars>0?chars*CH-1:0;}
static int fits(int width){return width>0?width/CH:0;}
static int ink_fits(int width){return width>0?(width+1)/CH:0;}
static void text(aw_enchwin_t *w,int x,int y,int width,const char *s,int colour){
    int n=(int)strlen(s);
    if(!n)return;
    if(n>fits(width))w->cut++;
    AW_SmallStringColor(x,y,width,s,colour);
}
/* right-aligned: the text's last pixel just before RIGHT, its ink at most WIDTH pixels */
static void text_right(aw_enchwin_t *w,int right,int y,int width,const char *s,int colour){
    int n=(int)strlen(s);
    if(!n)return;
    if(n>ink_fits(width)){w->cut++;n=ink_fits(width);}
    if(n)AW_SmallStringColor(right-px_of(n),y,n*CH,s,colour);
}
static int is_space(int c){return c==' ' || c=='\n' || c=='\r' || c=='\t';}
#define WRAP 80
/* TEXT in lines of at most CHARS characters broken between words (a word longer than a line is broken inside it); at
 * most MAX lines into OUT; the number of lines the whole text needs */
static int wrap(const char *t,int chars,char out[][WRAP],int max){
    int n=0,len,cut,i;
    if(chars>WRAP-1)chars=WRAP-1;
    if(chars<1 || !t)return 0;
    while(is_space((unsigned char)*t))t++;
    while(*t){
        for(len=0;t[len];len++);
        cut=len;
        for(i=0;i<len && i<=chars;i++)if(t[i]=='\n' || t[i]=='\r'){cut=i;break;}
        if(cut>chars){
            cut=chars;
            while(cut>0 && !is_space((unsigned char)t[cut]))cut--;
            if(!cut)cut=chars;
        }
        if(n<max){
            memcpy(out[n],t,(size_t)cut);out[n][cut]=0;
            for(i=0;i<cut;i++)if(out[n][i]=='\t')out[n][i]=' ';
            while(cut>0 && out[n][cut-1]==' ')out[n][--cut]=0;
        }
        n++;
        t+=cut;while(is_space((unsigned char)*t))t++;
    }
    return n;
}
/* TEXT wrapped into WIDTH pixels, at most MAX lines from Y on; the lines drawn */
#define MOST_LINES 12
static int lines(aw_enchwin_t *w,int x,int y,int width,int max,const char *s,int colour){
    char out[MOST_LINES][WRAP];int n,i;
    if(max>MOST_LINES)max=MOST_LINES;
    n=wrap(s,fits(width),out,max);
    if(n>max){w->cut++;n=max;}
    for(i=0;i<n;i++)text(w,x,y+i*LINE_PITCH,width,out[i],colour);
    return n;
}
static int lines_needed(const char *s,int width){char out[1][WRAP];return wrap(s,fits(width),out,0);}

/* ---- the colours ---- */
typedef struct {int gold,muted,grey,warn,sel,focus,bar,black;} pal_t;
static void colours(pal_t *p){
    p->gold=AW_UIColor(223,199,144);p->muted=AW_UIColor(150,135,104);p->grey=AW_UIColor(118,110,96);
    p->warn=AW_UIColor(232,104,72);p->sel=AW_UIColor(44,36,20);p->focus=AW_UIColor(54,47,32);
    p->bar=AW_UIColor(120,100,60);p->black=AW_UIColor(0,0,0);
}

/* ---- the places the pointer can act on (the drawing, the click test and the targets use these) ---- */
enum {P_NAME,P_ITEM,P_SOUL,P_ROW,P_SCROLL,P_BUTTON,P_FILTER,P_FIELD,P_LESS,P_MORE,P_BAR};
enum {B_CAST,B_ADD,B_CREATE,B_CLOSE,B_BACK,B_OK,B_CANCEL,B_DELETE};
typedef struct {int kind,index,r[4];} place_t;
#define PLACES 48
static void set4(int *r,int x,int y,int w,int h){r[0]=x;r[1]=y;r[2]=w;r[3]=h;}
static int in4(const int *r,int x,int y){return x>=r[0] && x<r[0]+r[2] && y>=r[1] && y<r[1]+r[3];}
static int name_box(const aw_enchwin_t *w,int *r){
    int x=TOP[0]+IN+px_of((int)strlen(WORD(NAME)))+4;
    if(x>TOP[0]+IN+64)x=TOP[0]+IN+64;
    set4(r,x,TOP[1]+4,TOP[0]+TOP[2]-aw_layout_metrics.edge-1-x,11);
    return 1;
}
static void slot_box(int soul,int *r){set4(r,TOP[0]+IN,TOP[1]+17+(soul?SLOT+2:0),SLOT,SLOT);}
/* a picker's filter field, after its label */
static void filter_box(const aw_enchwin_t *w,int *r){set4(r,FULL[0]+IN+px_of((int)strlen(WORD(FILTER)))+4,FULL[1]+4,160,11);}
/* the editor's rows shown (OpenMW EditEffectDialog updateBoxes: no magnitude, no duration, the area only off Self) */
static int fields(const aw_ew_custom_t *c,int *out){
    int f,n=0;
    for(f=0;f<AW_EW_FIELDS;f++)if(c->shown[f])out[n++]=f;
    return n;
}
/* the button row: its labels and what each does */
static int button_row(const aw_enchwin_t *w,aw_layout_t *l,int *what,const char **label){
    int n=0,i,lw[4];const aw_ew_view_t *v=w->v;
    if(w->screen==AW_EW_MAIN){
        what[n]=B_CAST;label[n++]=v->cast[0]?v->cast:"-";
        what[n]=B_ADD;label[n++]=WORD(ADD);
        what[n]=B_CREATE;label[n++]=v->service?WORD(BUY):WORD(CREATE);
        what[n]=B_CLOSE;label[n++]=WORD(CANCEL);
    }else if(w->screen==AW_EW_CUSTOM){
        if(v->custom.editing){what[n]=B_DELETE;label[n++]=WORD(DELETE);}
        what[n]=B_OK;label[n++]=WORD(OK);
        what[n]=B_CANCEL;label[n++]=WORD(CANCEL);
    }else{what[n]=B_BACK;label[n++]=WORD(CANCEL);}
    for(i=0;i<n;i++)lw[i]=px_of((int)strlen(label[i]));
    AW_LayoutBox(l,FRAME[0],FRAME[1],FRAME[2],FRAME[3],0,n,lw,BUTTON_H);
    return n;
}
static int places(const aw_enchwin_t *w,place_t *p,int max){
    int n=0,i,k,what[4],count,rh,f[AW_EW_FIELDS];const char *label[4];aw_layout_t l;const aw_ew_view_t *v=w->v;
#define PLACE(K,I,X,Y,W_,H) do{if(n<max){p[n].kind=(K);p[n].index=(I);set4(p[n].r,(X),(Y),(W_),(H));n++;}}while(0)
    if(!v)return 0;
    if(w->screen==AW_EW_MAIN){
        int r[4];
        name_box(w,r);PLACE(P_NAME,0,r[0],r[1],r[2],r[3]);
        slot_box(0,r);PLACE(P_ITEM,0,r[0],r[1],TOP[0]+TOP[2]-IN-r[0],SLOT);
        slot_box(1,r);PLACE(P_SOUL,0,r[0],r[1],TOP[0]+TOP[2]-IN-r[0],SLOT);
        for(i=0;i<ROWS && (k=w->top+i)<v->effects;i++)PLACE(P_ROW,k,LIST[0]+IN-1,ROW_Y+i*ROW_H,SCROLL_X-1-(LIST[0]+IN-1),ROW_H);
        if(v->effects>ROWS)PLACE(P_SCROLL,0,SCROLL_X,ROW_Y,10,ROWS*ROW_H);
    }else if(w->screen==AW_EW_CUSTOM){
        count=fields(&v->custom,f);
        for(i=0;i<count;i++){
            int y=FIELD_Y+i*FIELD_H;
            PLACE(P_FIELD,f[i],FULL[0]+IN-1,y,FULL_R-(FULL[0]+IN-1),FIELD_H);
            PLACE(P_LESS,f[i],LESS_X-2,y,AW_UI_ARROW_DEPTH+4,FIELD_H);
            PLACE(P_MORE,f[i],MORE_X-2,y,AW_UI_ARROW_DEPTH+4,FIELD_H);
            if(f[i]!=AW_EW_F_RANGE && f[i]!=AW_EW_F_ARG)PLACE(P_BAR,f[i],BAR_X,y+2,BAR_W,11);
        }
    }else{
        int r[4];
        rh=picker_row_h(w->screen);
        filter_box(w,r);
        PLACE(P_FILTER,0,r[0],r[1],r[2],r[3]);
        for(i=0;i<picker_rows(w->screen) && (k=w->top+i)<w->shown_count;i++)
            PLACE(P_ROW,k,FULL[0]+IN-1,PICK_Y+i*rh,SCROLL_X-1-(FULL[0]+IN-1),rh);
        if(w->shown_count>picker_rows(w->screen))PLACE(P_SCROLL,0,SCROLL_X,PICK_Y,10,picker_rows(w->screen)*rh);
    }
    count=button_row(w,&l,what,label);
    for(i=0;i<count;i++)PLACE(P_BUTTON,what[i],l.button[i][0],l.button[i][1],l.button[i][2],l.button[i][3]);
#undef PLACE
    return n;
}
/* the place under the pointer: the last one listed that holds it (the arrows and bars over their row); -1 none */
static int hit(const aw_enchwin_t *w,int x,int y,place_t *out){
    place_t p[PLACES];int n=places(w,p,PLACES),i;
    for(i=n-1;i>=0;i--)if(in4(p[i].r,x,y)){if(out)*out=p[i];return i;}
    return -1;
}

/* ---- the picker's rows: the filter (the list boxes' own rule, AW_ListBoxMatches), by name ---- */
static int name_order(const char *a,const char *b){
    int x,y;
    for(;;a++,b++){
        x=(unsigned char)*a;y=(unsigned char)*b;
        if(x>='A' && x<='Z')x+=32;
        if(y>='A' && y<='Z')y+=32;
        if(x!=y || !x)return x-y;
    }
}
static void refilter(aw_enchwin_t *w){
    int i,j,k,n=0;const aw_ew_view_t *v=w->v;
    for(i=0;i<v->rows && i<AW_EW_ROWS;i++)if(AW_ListBoxMatches(v->row[i].name,w->filter))w->shown[n++]=i;
    for(i=1;i<n;i++){   /* by name, the caller's order kept between equal names */
        k=w->shown[i];
        for(j=i;j>0 && name_order(v->row[w->shown[j-1]].name,v->row[k].name)>0;j--)w->shown[j]=w->shown[j-1];
        w->shown[j]=k;
    }
    w->shown_count=n;
}
static void keep_shown(int *sel,int *top,int count,int visible){
    if(*sel>count-1)*sel=count-1;
    if(*sel<0)*sel=0;
    if(*top>*sel)*top=*sel;
    if(*sel>=*top+visible)*top=*sel-visible+1;
    if(*top>count-visible)*top=count-visible;
    if(*top<0)*top=0;
}

void AW_EnchWinOpen(aw_enchwin_t *w,aw_ew_view_t *v){
    memset(w,0,sizeof(*w));
    w->v=v;w->screen=AW_EW_MAIN;w->focus=AW_EW_FOCUS_NAME;w->px=w->py=-1;
    AW_EnchWinRefresh(w);
}
void AW_EnchWinRefresh(aw_enchwin_t *w){
    int f[AW_EW_FIELDS],n;
    if(!w || !w->v)return;
    if(w->screen==AW_EW_MAIN)keep_shown(&w->sel,&w->top,w->v->effects,ROWS);
    else if(w->screen==AW_EW_CUSTOM){
        n=fields(&w->v->custom,f);
        if(w->row>n-1)w->row=n-1;
        if(w->row<0)w->row=0;
    }else{refilter(w);keep_shown(&w->sel,&w->top,w->shown_count,picker_rows(w->screen));}
}
void AW_EnchWinShow(aw_enchwin_t *w,int screen){
    int was;
    if(!w || !w->v || screen<0 || screen>=AW_EW_SCREENS)return;
    was=w->screen;
    if(was==AW_EW_MAIN && screen!=AW_EW_MAIN){w->main_sel=w->sel;w->main_top=w->top;}
    w->screen=screen;w->drag=0;
    if(screen==AW_EW_MAIN){
        if(was!=AW_EW_MAIN){w->sel=w->main_sel;w->top=w->main_top;}
        /* back from a new effect's editor: the new effect (the last) is the one selected */
        if(was==AW_EW_CUSTOM && !w->v->custom.editing)w->sel=w->v->effects-1;
        if(was==AW_EW_CUSTOM && w->v->effects)w->focus=AW_EW_FOCUS_LIST;
    }else if(screen==AW_EW_CUSTOM)w->row=0;
    else{w->filter[0]=0;w->sel=w->top=0;}
    AW_EnchWinRefresh(w);
}
void AW_EnchWinStatus(aw_enchwin_t *w,const char *s,double until){
    if(!w)return;
    snprintf(w->status,sizeof(w->status),"%s",s?s:"");
    w->status_until=until;
}
const char *AW_EnchWinName(const aw_enchwin_t *w){
    static const char *const name[AW_EW_SCREENS]={"enchanting","enchant-item","enchant-soul","enchant-effect",
                                                  "enchant-customize"};
    return w && w->screen>=0 && w->screen<AW_EW_SCREENS?name[w->screen]:"";
}
void AW_EnchWinPaneChars(int *one,int *two){
    /* the original's Effects box (OpenMW files/data/mygui/openmw_enchanting_dialog.layout: 316 of the 530 pixels its two
     * lists span), at our list's 312 pixels, holding the same icon, cost column and scroll bar as ours */
    int pane=(LIST[2]*316+265)/530;
    if(one)*one=fits(TEXT_R-TEXT_X);
    if(two)*two=fits(pane-2*IN-(12+4)-(COST_W+4)-(10+3));
}

/* ---- the drawing ---- */
static void picture(int x,int y,int size,const char *what){AW_LayoutRecord(AW_LAYOUT_PICTURE,x,y,size,size,what);}
static void effect_icon(const aw_ew_draw_t *d,int effect,int large,int x,int y){
    if(d && d->effect_icon)d->effect_icon(d->ctx,effect,large,x,y);
    picture(x,y,large?16:12,"effect");
}
static void item_icon(const aw_ew_draw_t *d,int slot,const char *id,int x,int y){
    if(d && d->item_icon)d->item_icon(d->ctx,slot,id,x,y);
    picture(x,y,16,id);
}
/* a button with its label in the console font, centred in the frame's inside */
static void button(aw_enchwin_t *w,const int *b,const char *label,int lit,int on,const pal_t *p){
    int ix,iy,iw,ih,n=(int)strlen(label);
    AW_UIButtonFocus(b[0],b[1],b[2],b[3],"",lit,p->gold);
    AW_UIButtonInner(b[0],b[1],b[2],b[3],&ix,&iy,&iw,&ih);
    if(n>ink_fits(iw)){w->cut++;n=ink_fits(iw);}
    AW_SmallStringColor(ix+(iw-px_of(n))/2,iy+(ih-5)/2,n*CH,label,on?p->gold:p->grey);
}
static int button_on(const aw_enchwin_t *w,int what){
    const aw_ew_view_t *v=w->v;
    if(what==B_CAST)return v->cast_steps>1;
    if(what==B_CREATE)return v->effects>0 && v->item_id[0] && v->gem_id[0] && v->used<=v->capacity;
    return 1;
}
static int focus_of(int what){
    return what==B_CAST?AW_EW_FOCUS_CAST:what==B_ADD?AW_EW_FOCUS_ADD:what==B_CREATE?AW_EW_FOCUS_CREATE:
           what==B_CLOSE?AW_EW_FOCUS_CANCEL:-1;
}
static void buttons(aw_enchwin_t *w,const place_t *hover,const pal_t *p){
    aw_layout_t l;int what[4],n,i,lit;const char *label[4];
    n=button_row(w,&l,what,label);
    for(i=0;i<n;i++){
        lit=(hover && hover->kind==P_BUTTON && hover->index==what[i]) ||
            (w->screen==AW_EW_MAIN && focus_of(what[i])==w->focus);
        button(w,l.button[i],label[i],lit,button_on(w,what[i]),p);
    }
}
static void title(aw_enchwin_t *w,const aw_ew_draw_t *d,const char *s,const pal_t *p){
    AW_UISmallBegin();
    if(!d || !d->title || !d->title(TITLE[0],TITLE[1],TITLE[2],s))AW_UITextCentred(TITLE[0],TITLE[1],TITLE[2],TITLE[3],s,p->gold);
    AW_UISmallEnd();
    (void)w;
}
/* a slot: the picture in its frame, beside it what it is and the name (two lines at most), or a hint when empty */
static void slot(aw_enchwin_t *w,const aw_ew_draw_t *d,int soul,int lit,const char *id,const char *name,const pal_t *p){
    int r[4],x,width;
    slot_box(soul,r);x=r[0]+r[2]+4;width=TOP[0]+TOP[2]-IN-x;
    if(lit)AW_UIFill(x-2,r[1],width+2,r[3],p->focus);
    AW_UIThinBox(r[0],r[1],r[2],r[3],lit);
    if(id[0])item_icon(d,soul?1:0,id,r[0]+2,r[1]+2);
    text(w,x,r[1]+1,width,soul?WORD(SOUL):WORD(ITEM),p->muted);
    if(id[0])lines(w,x,r[1]+1+LINE_PITCH,width,2,name,p->gold);
    else text(w,x,r[1]+1+LINE_PITCH,width,soul?WORD(NO_SOUL):WORD(NO_ITEM),p->grey);
}
static void figure(aw_enchwin_t *w,int row,const char *label,const char *value,int colour,const pal_t *p){
    int x=STATS[0]+IN,right=STATS[0]+STATS[2]-IN,y=STATS[1]+IN+1+row*10,vw=px_of((int)strlen(value));
    text(w,x,y,right-x-vw-4,label,p->muted);
    text_right(w,right,y,right-x,value,colour);
}
static void draw_main(aw_enchwin_t *w,const aw_ew_draw_t *d,const place_t *hover,const pal_t *p){
    aw_ew_view_t *v=w->v;int r[4],i,k,y,row=0,lit;char s[48];
    AW_UIBox(TOP[0],TOP[1],TOP[2],TOP[3]);AW_UIBox(STATS[0],STATS[1],STATS[2],STATS[3]);AW_UIBox(LIST[0],LIST[1],LIST[2],LIST[3]);
    /* the name */
    name_box(w,r);
    text(w,TOP[0]+IN,r[1]+3,r[0]-(TOP[0]+IN),WORD(NAME),p->muted);
    lit=w->focus==AW_EW_FOCUS_NAME || (hover && hover->kind==P_NAME);
    AW_UIThinBox(r[0],r[1],r[2],r[3],lit);
    snprintf(s,sizeof(s),"%s%s",v->name,w->focus==AW_EW_FOCUS_NAME?"_":"");
    text(w,r[0]+3,r[1]+3,r[2]-5,s,p->gold);
    /* the item and the soul */
    slot(w,d,0,w->focus==AW_EW_FOCUS_ITEM || (hover && hover->kind==P_ITEM),v->item_id,v->item_name,p);
    slot(w,d,1,w->focus==AW_EW_FOCUS_SOUL || (hover && hover->kind==P_SOUL),v->gem_id,v->gem_label,p);
    /* the figures (OpenMW updateLabels: Enchantment used / capacity, Cast Cost, Charge, the chance or the price) */
    snprintf(s,sizeof(s),"%d/%d",v->used,v->capacity);
    figure(w,row++,WORD(ENCHANTMENT),s,v->used>v->capacity?p->warn:p->gold,p);
    snprintf(s,sizeof(s),"%d",v->cast_cost);figure(w,row++,WORD(CAST_COST),s,p->gold,p);
    snprintf(s,sizeof(s),"%d",v->charge);figure(w,row++,WORD(CHARGE),s,p->gold,p);
    if(v->service){
        snprintf(s,sizeof(s),"%d",v->price);figure(w,row++,WORD(PRICE),s,v->price>v->gold?p->warn:p->gold,p);
        snprintf(s,sizeof(s),"%d",v->gold);figure(w,row++,WORD(GOLD),s,p->gold,p);
    }else if(v->chance>=0){snprintf(s,sizeof(s),"%d%%",v->chance);figure(w,row++,WORD(CHANCE),s,p->gold,p);}
    text(w,STATS[0]+IN,STATS[1]+IN+1+5*10,STATS[2]-2*IN,WORD(MAIN_HINT),p->grey);
    /* the effects */
    y=LIST[1]+IN;
    text(w,LIST[0]+IN,y,COST_R-COST_W-8-(LIST[0]+IN),WORD(EFFECTS),p->gold);
    text_right(w,COST_R,y,COST_W+20,WORD(COST),p->muted);
    AW_UIFill(LIST[0]+IN,y+7,LIST[2]-2*IN,1,p->muted);
    if(!v->effects)text(w,TEXT_X,ROW_Y+2,TEXT_R-TEXT_X,WORD(NO_EFFECTS),p->grey);
    for(i=0;i<ROWS && (k=w->top+i)<v->effects;i++){
        int ry=ROW_Y+i*ROW_H;
        if(k==w->sel)AW_UIFill(LIST[0]+IN-1,ry,SCROLL_X-1-(LIST[0]+IN-1),ROW_H,w->focus==AW_EW_FOCUS_LIST?p->focus:p->sel);
        else if(hover && hover->kind==P_ROW && hover->index==k)AW_UIFill(LIST[0]+IN-1,ry,SCROLL_X-1-(LIST[0]+IN-1),ROW_H,p->sel);
        effect_icon(d,v->effect[k].effect,0,LIST[0]+IN,ry+2);
        lines(w,TEXT_X,ry+2,TEXT_R-TEXT_X,2,v->effect[k].line,p->gold);
        snprintf(s,sizeof(s),"%d",v->effect[k].cost);
        text_right(w,COST_R,ry+2,COST_W,s,p->gold);
    }
    if(v->effects>ROWS)AW_UIScrollbar(SCROLL_X,ROW_Y,ROWS*ROW_H,v->effects,ROWS,w->top);
}
/* the effect's box in the picker (OpenMW's tooltip of a known effect: its icon, name, school and description) */
static void describe(aw_enchwin_t *w,const aw_ew_draw_t *d,int pos,const pal_t *p){
    const aw_ew_row_t *row=&w->v->row[w->shown[pos]];const char *desc=d && d->describe?d->describe(d->ctx,row->effect):NULL;
    int bx=20,bw=280,tw=bw-2*IN,n=0,h,by,ry=PICK_Y+(pos-w->top)*picker_row_h(w->screen);
    /* the whole description: 12 lines of 67 characters hold 804, more than the caller's description buffer (640) */
    if(desc && desc[0]){n=lines_needed(desc,tw);if(n>MOST_LINES)n=MOST_LINES;}
    h=2*IN+16+(n?3+(n-1)*LINE_PITCH+5:0);
    /* under the row, or over it when it would reach the hint line (one clear line above the hint's letters) */
    by=ry+picker_row_h(w->screen)+1;
    if(by+h>HINT_Y-2)by=ry-h-1;
    if(by<FULL[1])by=FULL[1];
    AW_UIBox(bx,by,bw,h);
    effect_icon(d,row->effect,1,bx+IN,by+IN);
    text(w,bx+IN+20,by+IN+1,tw-20,row->name,p->gold);
    text(w,bx+IN+20,by+IN+8,tw-20,row->text,p->muted);
    if(n)lines(w,bx+IN,by+IN+19,tw,MOST_LINES,desc,p->gold);
}
static void draw_picker(aw_enchwin_t *w,const aw_ew_draw_t *d,const place_t *hover,const pal_t *p){
    aw_ew_view_t *v=w->v;int i,k,rh=picker_row_h(w->screen),rows=picker_rows(w->screen),r[4],x=FULL[0]+IN,y;
    char s[AW_EW_FILTER+8];
    AW_UIBox(FULL[0],FULL[1],FULL[2],FULL[3]);
    /* the filter and the count */
    filter_box(w,r);
    text(w,x,r[1]+3,r[0]-x,WORD(FILTER),p->muted);
    AW_UIThinBox(r[0],r[1],r[2],r[3],1);
    snprintf(s,sizeof(s),"%s_",w->filter);
    text(w,r[0]+3,r[1]+3,r[2]-5,s,p->gold);
    snprintf(s,sizeof(s),"%d/%d",w->shown_count,v->rows);
    text_right(w,FULL_R,r[1]+3,FULL_R-(r[0]+r[2]+4),s,p->muted);
    /* the column heads and their rule */
    y=PICK_Y-9;
    if(w->screen==AW_EW_ITEMS){
        text(w,x+20,y,136,WORD(NAME),p->muted);text(w,170,y,56,WORD(TYPE),p->muted);
        text_right(w,262,y,48,WORD(POINTS),p->muted);text_right(w,COST_R,y,30,WORD(COUNT),p->muted);
    }else if(w->screen==AW_EW_SOULS){
        text(w,x+20,y,128,WORD(NAME),p->muted);text(w,162,y,96,WORD(SOUL),p->muted);
        text_right(w,COST_R,y,36,WORD(CHARGE),p->muted);
    }else{
        text(w,x+16,y,140,WORD(NAME),p->muted);text(w,170,y,84,WORD(SCHOOL),p->muted);
        text_right(w,COST_R,y,40,WORD(BASE_COST),p->muted);
    }
    AW_UIFill(x,PICK_Y-2,FULL[2]-2*IN,1,p->muted);
    if(!w->shown_count)text(w,x+20,PICK_Y+3,FULL_R-x-20,WORD(NO_ROWS),p->grey);
    for(i=0;i<rows && (k=w->top+i)<w->shown_count;i++){
        const aw_ew_row_t *row=&v->row[w->shown[k]];int ry=PICK_Y+i*rh,n;
        if(k==w->sel)AW_UIFill(x-1,ry,SCROLL_X-x,rh,p->focus);
        else if(hover && hover->kind==P_ROW && hover->index==k)AW_UIFill(x-1,ry,SCROLL_X-x,rh,p->sel);
        if(w->screen==AW_EW_EFFECTS){
            effect_icon(d,row->effect,0,x,ry);
            text(w,x+16,ry+4,170-4-(x+16),row->name,p->gold);
            text(w,170,ry+4,84,row->text,p->muted);
            text_right(w,COST_R,ry+4,40,row->right,p->gold);
        }else{
            int name_w=w->screen==AW_EW_ITEMS?136:128;
            item_icon(d,2+i,row->id,x,ry+1);
            n=lines_needed(row->name,name_w);
            lines(w,x+20,n>1?ry+3:ry+6,name_w,2,row->name,p->gold);
            if(w->screen==AW_EW_ITEMS){
                text(w,170,ry+6,56,row->text,p->muted);
                text_right(w,262,ry+6,40,row->mid,p->gold);
                text_right(w,COST_R,ry+6,30,row->right,p->gold);
            }else{
                n=lines_needed(row->text,96);
                lines(w,162,n>1?ry+3:ry+6,96,2,row->text,p->muted);
                text_right(w,COST_R,ry+6,36,row->right,p->gold);
            }
        }
    }
    if(w->shown_count>rows)AW_UIScrollbar(SCROLL_X,PICK_Y,rows*rh,w->shown_count,rows,w->top);
    text(w,x,HINT_Y,FULL_R-x,WORD(PICKER_HINT),p->grey);
    /* the effect under the pointer, or the one the keys chose (HOVER is none while a key was the last input) */
    if(w->screen==AW_EW_EFFECTS){
        k=hover && hover->kind==P_ROW?hover->index:w->keys && w->shown_count?w->sel:-1;
        if(k>=0 && k<w->shown_count)describe(w,d,k,p);
    }
}
static void draw_custom(aw_enchwin_t *w,const aw_ew_draw_t *d,const place_t *hover,const pal_t *p){
    const aw_ew_custom_t *c=&w->v->custom;int f[AW_EW_FIELDS],n,i,x=FULL[0]+IN,y=FULL[1]+IN;char s[24];
    AW_UIBox(FULL[0],FULL[1],FULL[2],FULL[3]);
    /* the effect: its icon, name and school, its cost */
    effect_icon(d,c->effect,1,x,y);
    text_right(w,FULL_R,y+2,FULL_R-200,WORD(EFFECT_COST),p->muted);
    snprintf(s,sizeof(s),"%d",c->cost);text_right(w,FULL_R,y+9,40,s,p->gold);
    text(w,x+20,y+2,FULL_R-px_of((int)strlen(WORD(EFFECT_COST)))-8-(x+20),c->name,p->gold);
    text(w,x+20,y+9,150,c->school,p->muted);
    AW_UIFill(x,FIELD_Y-4,FULL[2]-2*IN,1,p->muted);
    n=fields(c,f);
    for(i=0;i<n;i++){
        int fy=FIELD_Y+i*FIELD_H,k=f[i],lit=i==w->row,choice=k==AW_EW_F_RANGE || k==AW_EW_F_ARG,less,more;
        const char *label=k==AW_EW_F_RANGE?WORD(RANGE):k==AW_EW_F_ARG?(c->arg_is_skill?WORD(SKILL):WORD(ATTRIBUTE)):
                          k==AW_EW_F_MIN?WORD(MIN):k==AW_EW_F_MAX?WORD(MAX):k==AW_EW_F_DURATION?WORD(DURATION):WORD(AREA);
        if(lit)AW_UIFill(x-1,fy,FULL_R-x+1,FIELD_H,p->focus);
        else if(hover && (hover->kind==P_FIELD || hover->kind==P_BAR) && hover->index==k)AW_UIFill(x-1,fy,FULL_R-x+1,FIELD_H,p->sel);
        text(w,x,fy+5,LESS_X-4-x,label,p->muted);
        less=choice?c->steps[k]>1:c->value[k]>c->low[k];
        more=choice?c->steps[k]>1:c->value[k]<c->high[k];
        AW_UIPageArrow(LESS_X,fy+1,AW_UI_ARROW_LEFT,!less?AW_UI_ARROW_GREYED:hover && hover->kind==P_LESS && hover->index==k?
                       AW_UI_ARROW_LIT:AW_UI_ARROW_ON);
        AW_UIPageArrow(MORE_X,fy+1,AW_UI_ARROW_RIGHT,!more?AW_UI_ARROW_GREYED:hover && hover->kind==P_MORE && hover->index==k?
                       AW_UI_ARROW_LIT:AW_UI_ARROW_ON);
        AW_UIThinBox(BAR_X,fy+2,BAR_W,11,lit);
        if(choice){
            int m=(int)strlen(c->text[k]),tw=px_of(m);
            if(tw>BAR_W-5)tw=BAR_W-5;
            text(w,BAR_X+(BAR_W-tw)/2,fy+5,BAR_W-5,c->text[k],p->gold);
        }else{
            int span=c->high[k]-c->low[k],fill=span>0?(BAR_W-4)*(c->value[k]-c->low[k])/span:0;
            if(fill>0)AW_UIFill(BAR_X+2,fy+4,fill,7,p->bar);
            text(w,VALUE_X,fy+5,FULL_R-VALUE_X,c->text[k],p->gold);
        }
    }
    text(w,x,HINT_Y,FULL_R-x,WORD(CUSTOM_HINT),p->grey);
}
static void draw_status(aw_enchwin_t *w,const pal_t *p){
    int n,bw=280,bx=(320-bw)/2,h,by,tw=bw-2*IN;
    if(!w->status[0] || w->now>=w->status_until)return;
    n=lines_needed(w->status,tw);if(n>3)n=3;if(n<1)n=1;
    h=2*IN+5+(n-1)*LINE_PITCH;by=LIST[1]+(LIST[3]-h)/2;
    AW_UIBox(bx,by,bw,h);
    lines(w,bx+IN,by+IN,tw,3,w->status,p->gold);
}
void AW_EnchWinDraw(aw_enchwin_t *w,const aw_ew_draw_t *d,double now){
    pal_t p;place_t hover;int on;const char *t;
    if(!w || !w->v)return;
    w->cut=0;w->now=now;
    colours(&p);
    /* the pointer's highlight only while the pointer was the last input: after a key the place under a resting pointer
     * is not lit beside the selection, and the effect box describes the row the keys are on */
    on=!w->keys && hit(w,w->px,w->py,&hover)>=0;
    AW_UIFill(0,0,320,200,p.black);AW_UIBox(FRAME[0],FRAME[1],FRAME[2],FRAME[3]);
    t=w->screen==AW_EW_MAIN?WORD(TITLE):w->screen==AW_EW_ITEMS?WORD(ITEMS):w->screen==AW_EW_SOULS?WORD(SOULS):
      w->screen==AW_EW_EFFECTS?WORD(PICK_EFFECT):WORD(CUSTOM);
    title(w,d,t,&p);
    if(w->screen==AW_EW_MAIN)draw_main(w,d,on?&hover:NULL,&p);
    else if(w->screen==AW_EW_CUSTOM)draw_custom(w,d,on?&hover:NULL,&p);
    else draw_picker(w,d,on?&hover:NULL,&p);
    buttons(w,on?&hover:NULL,&p);
    draw_status(w,&p);
}

/* ---- the input ---- */
static aw_ew_action_t act(int kind,int index,int field,int value,int click){
    aw_ew_action_t a;a.kind=kind;a.index=index;a.field=field;a.value=value;a.click=click;return a;
}
static aw_ew_action_t none(void){return act(AW_EW_NONE,-1,-1,0,0);}
static void back(aw_enchwin_t *w){AW_EnchWinShow(w,AW_EW_MAIN);}
static aw_ew_action_t press(aw_enchwin_t *w,int what){
    switch(what){
    case B_CAST:return w->v->cast_steps>1?act(AW_EW_STYLE,-1,-1,0,1):none();
    case B_ADD:return act(AW_EW_OPEN_EFFECTS,-1,-1,0,1);
    case B_CREATE:return act(AW_EW_CREATE,-1,-1,0,1);
    case B_CLOSE:return act(AW_EW_CLOSE,-1,-1,0,1);
    case B_BACK:back(w);return act(AW_EW_NONE,-1,-1,0,1);
    case B_OK:return act(AW_EW_OK,-1,-1,0,1);
    case B_CANCEL:return act(AW_EW_CANCEL,-1,-1,0,1);
    case B_DELETE:return act(AW_EW_DELETE,-1,-1,0,1);
    }
    return none();
}
/* a step of the editor's field K: a choice (range, skill) one on, a value one up or down within its limits */
static aw_ew_action_t change(aw_enchwin_t *w,int k,int step,int click){
    const aw_ew_custom_t *c=&w->v->custom;int v;
    if(k==AW_EW_F_RANGE || k==AW_EW_F_ARG)return c->steps[k]>1?act(AW_EW_STEP,-1,k,step,click):none();
    v=c->value[k]+step;
    if(v<c->low[k])v=c->low[k];
    if(v>c->high[k])v=c->high[k];
    return v!=c->value[k]?act(AW_EW_SET,-1,k,v,click):none();
}
static int bar_value(const aw_ew_custom_t *c,int k,int px){
    int span=c->high[k]-c->low[k],x=px-(BAR_X+2),v;
    if(span<=0)return c->low[k];
    if(x<0)x=0;
    if(x>BAR_W-4)x=BAR_W-4;
    v=c->low[k]+(x*span+(BAR_W-4)/2)/(BAR_W-4);
    return v<c->low[k]?c->low[k]:v>c->high[k]?c->high[k]:v;
}
static int field_row(const aw_enchwin_t *w,int k){
    int f[AW_EW_FIELDS],n=fields(&w->v->custom,f),i;
    for(i=0;i<n;i++)if(f[i]==k)return i;
    return 0;
}
/* the main screen's key stops in order; a stop that cannot act is passed over */
static int stop_on(const aw_enchwin_t *w,int f){
    if(f==AW_EW_FOCUS_LIST)return w->v->effects>0;
    if(f==AW_EW_FOCUS_CAST)return w->v->cast_steps>1;
    return 1;
}
static int next_stop(const aw_enchwin_t *w,int f,int step,int first,int last){
    int i,n=last-first+1;
    for(i=0;i<n;i++){
        f+=step;
        if(f>last)f=first;
        if(f<first)f=last;
        if(stop_on(w,f))return f;
    }
    return w->focus;
}
static void scroll_to(aw_enchwin_t *w,const place_t *pl,int py){
    int count=w->screen==AW_EW_MAIN?w->v->effects:w->shown_count,visible=w->screen==AW_EW_MAIN?ROWS:picker_rows(w->screen),t;
    if(py<pl->r[1]+10)py=pl->r[1]+10;
    if(py>pl->r[1]+pl->r[3]-11)py=pl->r[1]+pl->r[3]-11;
    t=AW_UIScrollHit(pl->r[0]+2,py,pl->r[0],pl->r[1],pl->r[3],count,visible,w->top);
    if(t>=0)w->top=t;
}
static aw_ew_action_t click(aw_enchwin_t *w,int px,int py){
    place_t pl;int k;
    if(hit(w,px,py,&pl)<0)return none();
    switch(pl.kind){
    case P_NAME:w->focus=AW_EW_FOCUS_NAME;return none();
    case P_ITEM:w->focus=AW_EW_FOCUS_ITEM;return act(AW_EW_OPEN_ITEMS,-1,-1,0,1);
    case P_SOUL:w->focus=AW_EW_FOCUS_SOUL;return act(AW_EW_OPEN_SOULS,-1,-1,0,1);
    case P_SCROLL:w->drag=1;scroll_to(w,&pl,py);return none();
    case P_BUTTON:return press(w,pl.index);
    case P_FILTER:return none();
    case P_ROW:
        w->sel=pl.index;
        if(w->screen==AW_EW_MAIN){w->focus=AW_EW_FOCUS_LIST;return act(AW_EW_EDIT,pl.index,-1,0,1);}
        k=w->shown[pl.index];
        return act(w->screen==AW_EW_ITEMS?AW_EW_PICK_ITEM:w->screen==AW_EW_SOULS?AW_EW_PICK_SOUL:AW_EW_ADD_EFFECT,k,-1,0,1);
    case P_FIELD:w->row=field_row(w,pl.index);return none();
    case P_LESS:w->row=field_row(w,pl.index);return change(w,pl.index,-1,1);
    case P_MORE:w->row=field_row(w,pl.index);return change(w,pl.index,1,1);
    case P_BAR:{
        int v=bar_value(&w->v->custom,pl.index,px);
        w->row=field_row(w,pl.index);w->drag=2+pl.index;
        return v!=w->v->custom.value[pl.index]?act(AW_EW_SET,-1,pl.index,v,0):none();
    }
    }
    return none();
}
aw_ew_action_t AW_EnchWinDrag(aw_enchwin_t *w,int px,int py){
    place_t p[PLACES];int n,i;
    if(!w || !w->v)return none();
    w->px=px;w->py=py;
    if(w->drag==1){
        n=places(w,p,PLACES);
        for(i=0;i<n;i++)if(p[i].kind==P_SCROLL){scroll_to(w,&p[i],py);break;}
    }else if(w->drag>=2 && w->screen==AW_EW_CUSTOM){
        int k=w->drag-2,v;
        if(k<AW_EW_FIELDS && w->v->custom.shown[k] && (v=bar_value(&w->v->custom,k,px))!=w->v->custom.value[k])
            return act(AW_EW_SET,-1,k,v,0);
    }
    return none();
}
void AW_EnchWinPointer(aw_enchwin_t *w,int px,int py){
    if(!w)return;
    if(px!=w->px || py!=w->py)w->keys=0;
    w->px=px;w->py=py;
}
static int printable(int key){return key>=32 && key<127;}
static aw_ew_action_t key_main(aw_enchwin_t *w,int key){
    aw_ew_view_t *v=w->v;
    if(key==K_ESCAPE)return act(AW_EW_CLOSE,-1,-1,0,0);
    if(key==K_TAB){w->focus=next_stop(w,w->focus,1,AW_EW_FOCUS_NAME,AW_EW_FOCUS_CANCEL);return none();}
    if(key==K_BACKSPACE || key==K_DEL){
        w->focus=AW_EW_FOCUS_NAME;
        return v->name[0]?act(AW_EW_NAME,-1,-1,-1,0):none();
    }
    if(key==K_ENTER){
        switch(w->focus){
        case AW_EW_FOCUS_NAME:w->focus=AW_EW_FOCUS_ITEM;return none();
        case AW_EW_FOCUS_ITEM:return act(AW_EW_OPEN_ITEMS,-1,-1,0,1);
        case AW_EW_FOCUS_SOUL:return act(AW_EW_OPEN_SOULS,-1,-1,0,1);
        case AW_EW_FOCUS_LIST:return v->effects?act(AW_EW_EDIT,w->sel,-1,0,1):none();
        case AW_EW_FOCUS_CAST:return press(w,B_CAST);
        case AW_EW_FOCUS_ADD:return press(w,B_ADD);
        case AW_EW_FOCUS_CREATE:return press(w,B_CREATE);
        case AW_EW_FOCUS_CANCEL:return press(w,B_CLOSE);
        }
        return none();
    }
    if((key==K_LEFTARROW || key==K_RIGHTARROW) && w->focus>=AW_EW_FOCUS_CAST){
        w->focus=next_stop(w,w->focus,key==K_RIGHTARROW?1:-1,AW_EW_FOCUS_CAST,AW_EW_FOCUS_CANCEL);
        return none();
    }
    /* typing names the item (printable keys always go to the name: 'w' and 's' too) */
    if(printable(key)){
        w->focus=AW_EW_FOCUS_NAME;
        return (int)strlen(v->name)<(int)sizeof(v->name)-1?act(AW_EW_NAME,-1,-1,key,0):none();
    }
    /* INVENTORY-ARROWS-SCROLL-62: the list keys move through the effects */
    if(v->effects && AW_ListNavKey(key,&w->sel,&w->top,v->effects,ROWS)){
        if(key!=K_MWHEELUP && key!=K_MWHEELDOWN)w->focus=AW_EW_FOCUS_LIST;
        return none();
    }
    return none();
}
static aw_ew_action_t key_picker(aw_enchwin_t *w,int key){
    int n=(int)strlen(w->filter);
    if(key==K_ESCAPE){back(w);return none();}
    if(key==K_ENTER){
        if(!w->shown_count)return none();
        return act(w->screen==AW_EW_ITEMS?AW_EW_PICK_ITEM:w->screen==AW_EW_SOULS?AW_EW_PICK_SOUL:AW_EW_ADD_EFFECT,
                   w->shown[w->sel],-1,0,1);
    }
    if(key==K_BACKSPACE || key==K_DEL){
        if(n){w->filter[n-1]=0;refilter(w);w->sel=w->top=0;}
        return none();
    }
    if(printable(key)){
        if(n<AW_EW_FILTER){w->filter[n]=(char)key;w->filter[n+1]=0;refilter(w);w->sel=w->top=0;}
        return none();
    }
    AW_ListNavKey(key,&w->sel,&w->top,w->shown_count,picker_rows(w->screen));
    return none();
}
static aw_ew_action_t key_custom(aw_enchwin_t *w,int key){
    int f[AW_EW_FIELDS],n=fields(&w->v->custom,f);
    if(key==K_ESCAPE)return act(AW_EW_CANCEL,-1,-1,0,0);
    if(key==K_ENTER)return act(AW_EW_OK,-1,-1,0,1);
    if(key==K_DEL)return w->v->custom.editing?act(AW_EW_DELETE,-1,-1,0,1):none();
    if((key==K_LEFTARROW || key==K_RIGHTARROW) && n)return change(w,f[w->row<n?w->row:0],key==K_RIGHTARROW?1:-1,0);
    if(n)AW_ListNavKey(key,&w->row,NULL,n,n);
    return none();
}
aw_ew_action_t AW_EnchWinKey(aw_enchwin_t *w,int key,int px,int py){
    if(!w || !w->v)return none();
    w->status_until=0;   /* the player has read the line */
    if(key==K_MOUSE1){w->px=px;w->py=py;w->keys=0;w->drag=0;return click(w,px,py);}
    if(key!=K_MWHEELUP && key!=K_MWHEELDOWN)w->keys=1;
    if(w->screen==AW_EW_MAIN)return key_main(w,key);
    if(w->screen==AW_EW_CUSTOM)return key_custom(w,key);
    return key_picker(w,key);
}

/* ---- the screen report's targets ---- */
/* KIND:NAME in lower case into OUT (SIZE bytes, always terminated; a longer one ends at the last byte) */
static void lower_id(char *out,int size,const char *kind,const char *name){
    int n=0;const char *s;
    if(size<1)return;
    for(s=kind;*s && n<size-1;s++)out[n++]=*s;
    if(n<size-1)out[n++]=':';
    for(s=name;*s && n<size-1;s++)out[n++]=*s;
    out[n]=0;
    while(n-->0)if(out[n]>='A' && out[n]<='Z')out[n]=(char)(out[n]+32);
}
static const char *field_word(const aw_enchwin_t *w,int k){
    return k==AW_EW_F_RANGE?WORD(RANGE):k==AW_EW_F_ARG?(w->v->custom.arg_is_skill?WORD(SKILL):WORD(ATTRIBUTE)):
           k==AW_EW_F_MIN?WORD(MIN):k==AW_EW_F_MAX?WORD(MAX):k==AW_EW_F_DURATION?WORD(DURATION):WORD(AREA);
}
int AW_EnchWinTargets(const aw_enchwin_t *w,aw_ew_target_t *out,int max){
    place_t p[PLACES];int n,i,k=0,over,what[4],nb,b;const char *label[4];aw_layout_t l;const aw_ew_view_t *v;
    char name[AW_EW_NAME_SIZE+16];
    if(!w || !w->v || !out)return 0;
    v=w->v;n=places(w,p,PLACES);over=hit(w,w->px,w->py,NULL);
    nb=button_row(w,&l,what,label);
    for(i=0;i<n && k<max;i++){
        aw_ew_target_t *t=&out[k++];const place_t *q=&p[i];
        memset(t,0,sizeof(*t));memcpy(t->rect,q->r,sizeof(t->rect));
        t->on=1;t->hover=over==i;
        switch(q->kind){
        case P_NAME:strcpy(t->kind,"field");strcpy(t->id,"field:name");snprintf(t->label,sizeof(t->label),"%s",v->name);
            t->sel=w->focus==AW_EW_FOCUS_NAME;break;
        case P_ITEM:strcpy(t->kind,"slot");strcpy(t->id,"slot:item");
            snprintf(t->label,sizeof(t->label),"%s",v->item_id[0]?v->item_name:WORD(NO_ITEM));
            snprintf(t->rec,sizeof(t->rec),"%s",v->item_id);t->sel=w->focus==AW_EW_FOCUS_ITEM;break;
        case P_SOUL:strcpy(t->kind,"slot");strcpy(t->id,"slot:soul");
            snprintf(t->label,sizeof(t->label),"%s",v->gem_id[0]?v->gem_label:WORD(NO_SOUL));
            snprintf(t->rec,sizeof(t->rec),"%s",v->gem_id);t->sel=w->focus==AW_EW_FOCUS_SOUL;break;
        case P_SCROLL:strcpy(t->kind,"bar");strcpy(t->id,"bar:list");break;
        case P_FILTER:strcpy(t->kind,"field");strcpy(t->id,"field:filter");snprintf(t->label,sizeof(t->label),"%s",w->filter);
            t->sel=1;break;
        case P_ROW:
            if(w->screen==AW_EW_MAIN){
                strcpy(t->kind,"effect");lower_id(t->id,sizeof(t->id),"effect",v->effect[q->index].name);
                snprintf(t->label,sizeof(t->label),"%s",v->effect[q->index].line);
                t->sel=q->index==w->sel;strcpy(t->key,"Enter");
            }else{
                const aw_ew_row_t *r=&v->row[w->shown[q->index]];
                const char *kind=w->screen==AW_EW_ITEMS?"item":w->screen==AW_EW_SOULS?"gem":"effect";
                strcpy(t->kind,kind);lower_id(t->id,sizeof(t->id),kind,r->name);
                snprintf(t->label,sizeof(t->label),"%s",r->name);snprintf(t->rec,sizeof(t->rec),"%s",r->id);
                t->sel=q->index==w->sel;strcpy(t->key,"Enter");
            }
            break;
        case P_FIELD:case P_LESS:case P_MORE:case P_BAR:{
            const aw_ew_custom_t *c=&v->custom;
            snprintf(name,sizeof(name),"%s%s",field_word(w,q->index),q->kind==P_LESS?" less":q->kind==P_MORE?" more":"");
            strcpy(t->kind,q->kind==P_FIELD?"field":q->kind==P_BAR?"bar":"arrow");
            lower_id(t->id,sizeof(t->id),t->kind,name);
            snprintf(t->label,sizeof(t->label),"%s",c->text[q->index]);
            t->sel=field_row(w,q->index)==w->row;
            if(q->kind==P_LESS){t->on=q->index==AW_EW_F_RANGE || q->index==AW_EW_F_ARG?c->steps[q->index]>1:c->value[q->index]>c->low[q->index];strcpy(t->key,"Left");}
            if(q->kind==P_MORE){t->on=q->index==AW_EW_F_RANGE || q->index==AW_EW_F_ARG?c->steps[q->index]>1:c->value[q->index]<c->high[q->index];strcpy(t->key,"Right");}
            break;
        }
        case P_BUTTON:{
            static const char *const id[8]={"button:cast","button:add effect","button:create","button:cancel","button:cancel",
                                            "button:ok","button:cancel","button:delete"};
            strcpy(t->kind,"button");snprintf(t->id,sizeof(t->id),"%s",id[q->index]);
            for(b=0;b<nb;b++)if(what[b]==q->index)snprintf(t->label,sizeof(t->label),"%s",label[b]);
            t->on=button_on(w,q->index);
            t->sel=w->screen==AW_EW_MAIN && focus_of(q->index)==w->focus;
            strcpy(t->key,q->index==B_CLOSE || q->index==B_BACK || q->index==B_CANCEL?"Esc":q->index==B_OK?"Enter":
                          q->index==B_DELETE?"Del":"");
            if(q->index==B_CREATE && v->service)strcpy(t->id,"button:buy");
            break;
        }
        }
    }
    return k;
}
