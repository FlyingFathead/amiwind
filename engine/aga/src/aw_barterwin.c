/* SPDX-License-Identifier: GPL-2.0-or-later
 * BARTER-UI-ICONS-62: the Barter window (aw_barterwin.h, docs/BARTER_WINDOW.md): its drawing, its click test and its
 * keys. The caller's view in, the player's choice out; the trade itself stays in aw_dialwin.c. Laid out as OpenMW 0.53's
 * files/data/mygui/openmw_trade_window.layout (the tabs over the item view, the bottom pane: the total's word and Your
 * Gold, the offer and Seller Gold, then the buttons), the merchant's and the player's things side by side as the original
 * shows its trade window and inventory, in the inventory window's frame (aw_worldui.c inventory_draw) and the shared
 * layout's edge and button row (aw_layout.h); the text in the console font (3 x 5 letters every 4 pixels), the title in
 * the game's font in the title bar's plaque. The click test, the screen report's targets and the drawing use the same
 * places (places()). */
#include <stdio.h>
#include <string.h>
#include "quakedef.h"
#include "aw_layout.h"
#include "aw_barterwin.h"

/* ---- the places (320 x 200) ---- */
#define IN (aw_layout_metrics.edge+1)   /* a text's first pixel inside a pane: the frame's edge and one clear pixel */
#define CH (aw_layout_metrics.console_char)
static const int FRAME[4]={2,2,316,196},TITLE[4]={6,6,308,12};
#define TAB_X 6                          /* the tabs' row, under the title bar */
#define TAB_Y 19
#define TAB_H 11
#define TAB_GAP 2
#define HINT_X 162                       /* the window's keys, on the tabs' row over the player's grid */
#define PANE_Y 31                        /* the two grids' panes */
#define PANE_W 156
#define PANE_H 114
#define HEAD_Y (PANE_Y+IN)               /* a grid's name, the first line in its pane */
#define CELL_Y (HEAD_Y+7)                /* the cells under it */
#define CELL_W 33                        /* the 32 x 32 picture and a clear column */
#define CELL_H 32
#define SCROLL_H (AW_BW_ROWS_SHOWN*CELL_H)
#define ROW_A 147                        /* the bottom pane: the total's word and Your Gold */
#define ROW_B 160                        /* the offer and Seller Gold */
#define FIELD_H 11
#define BALANCE_X 25                     /* the offer's box (its + and - buttons at its left, from TAB_X) */
#define BALANCE_W 52
#define BUTTON_H 15
#define RIGHT_EDGE (FRAME[0]+FRAME[2]-IN) /* one past the last pixel a text may use */
static int pane_x(int side){return 4+side*PANE_W;}
static int cell_x0(int side){return pane_x(side)+IN;}
static int scroll_x(int side){return pane_x(side)+PANE_W-IN-10;}

/* ---- the words ---- */
static const char *const word_default[AW_BW_WORDS]={
    "All","Weapons","Apparel","Magic","Misc","Total Cost","Total Sold","Your Gold","Seller Gold","Offer","Cancel",
    "Max Sale","Price","Nothing to show","Enter take  -/= gold  O offer  M max"};
const char *AW_BarterWinWord(const aw_barterwin_t *w,int word){
    if(word<0 || word>=AW_BW_WORDS)return "";
    return w && w->v && w->v->word[word] && w->v->word[word][0]?w->v->word[word]:word_default[word];
}
#define WORD(n) AW_BarterWinWord(w,AW_BW_W_##n)

/* ---- the text: every line through these, so a text that does not fit whole is counted ---- */
/* A line of N console characters is 4N - 1 pixels of ink; a field WIDTH wide from its left edge holds WIDTH / 4 of
 * them, a text placed by its ink (right-aligned) (WIDTH + 1) / 4 (aw_console_glyphs.c AW_SmallStringColor) */
static int px_of(int chars){return chars>0?chars*CH-1:0;}
static int fits(int width){return width>0?width/CH:0;}
static int ink_fits(int width){return width>0?(width+1)/CH:0;}
static void text(aw_barterwin_t *w,int x,int y,int width,const char *s,int colour){
    int n=(int)strlen(s);
    if(!n)return;
    if(n>fits(width))w->cut++;
    AW_SmallStringColor(x,y,width,s,colour);
}
static void text_right(aw_barterwin_t *w,int right,int y,int width,const char *s,int colour){
    int n=(int)strlen(s);
    if(!n)return;
    if(n>ink_fits(width)){w->cut++;n=ink_fits(width);}
    if(n)AW_SmallStringColor(right-px_of(n),y,n*CH,s,colour);
}

/* ---- the colours ---- */
typedef struct {int gold,muted,grey,warn,sel,focus,offer,black,edge;} pal_t;
static void colours(pal_t *p){
    p->gold=AW_UIColor(223,199,144);p->muted=AW_UIColor(150,135,104);p->grey=AW_UIColor(118,110,96);
    p->warn=AW_UIColor(232,104,72);p->sel=AW_UIColor(44,36,20);p->focus=AW_UIColor(54,47,32);
    p->offer=AW_UIColor(150,220,120);p->black=AW_UIColor(0,0,0);   /* the offer's mark: the inventory's Equipped green */
    p->edge=AW_UIColor(120,109,87);   /* the pointer's cell: the thin box's unlit line (aw_ui.c AW_UIThinBox) */
}

/* ---- the tabs and the sort (OpenMW 0.53 mwgui/sortfilteritemmodel.cpp) ---- */
int AW_BarterWinInTab(int tab,int kind,int enchanted){
    switch(tab){
    case AW_BW_ALL:return 1;
    case AW_BW_WEAPONS:return kind==AW_BW_KIND_WEAPON;
    case AW_BW_APPAREL:return kind==AW_BW_KIND_ARMOR || kind==AW_BW_KIND_CLOTHING;
    case AW_BW_MAGIC:return kind==AW_BW_KIND_POTION || kind==AW_BW_KIND_INGREDIENT || enchanted;
    case AW_BW_MISC:return kind>=AW_BW_KIND_APPARATUS && kind<AW_BW_KINDS;
    }
    return 0;
}
/* BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: what a merchant with the Barter flags SERVICES buys (aw_barterwin.h
 * AW_BW_BUYS_*; OpenMW 0.53 Class::canSell of each mwclass, read, not copied) */
int AW_BarterWinBuys(unsigned long services,int kind,int enchanted,int never){
    unsigned long own;
    switch(kind){
    case AW_BW_KIND_WEAPON:own=AW_BW_BUYS_WEAPON;break;
    case AW_BW_KIND_ARMOR:own=AW_BW_BUYS_ARMOR;break;
    case AW_BW_KIND_CLOTHING:own=AW_BW_BUYS_CLOTHING;break;
    case AW_BW_KIND_BOOK:own=AW_BW_BUYS_BOOKS;break;
    case AW_BW_KIND_POTION:return (services&AW_BW_BUYS_POTIONS)!=0;
    case AW_BW_KIND_INGREDIENT:return (services&AW_BW_BUYS_INGREDIENTS)!=0;
    case AW_BW_KIND_APPARATUS:return (services&AW_BW_BUYS_APPARATUS)!=0;
    case AW_BW_KIND_LIGHT:return (services&AW_BW_BUYS_LIGHTS)!=0;
    case AW_BW_KIND_LOCKPICK:return (services&AW_BW_BUYS_PICKS)!=0;
    case AW_BW_KIND_PROBE:return (services&AW_BW_BUYS_PROBES)!=0;
    case AW_BW_KIND_REPAIR:return (services&AW_BW_BUYS_REPAIR)!=0;
    case AW_BW_KIND_MISC:return !never && (services&AW_BW_BUYS_MISC)!=0;   /* misc.cpp: never a key, never gold */
    default:return 0;
    }
    /* weapon, armour, clothing, book: its own flag, or Magic Items for an enchanted one */
    return (services&own)!=0 || (enchanted && (services&AW_BW_BUYS_MAGIC_ITEMS)!=0);
}
static int lower(int c){return c>='A' && c<='Z'?c+32:c;}
static int name_order(const char *a,const char *b){
    int x,y;
    for(;;a++,b++){
        x=lower((unsigned char)*a);y=lower((unsigned char)*b);
        if(x!=y || !x)return x-y;
    }
}
/* the Compare of sortfilteritemmodel.cpp: the kind's order, the name without case, an enchanted one first, the dearer
 * first (the condition and the charge it reads next are not in the view: things of one name stay in the caller's order) */
static int before(const aw_bw_item_t *a,int ia,const aw_bw_item_t *b,int ib){
    int c;
    /* the type first (mSortByType: Type_Equipped before Type_Normal): the player's worn things lead his grid
     * (BARTER-SELL-PAGE-HIDES-WORN-KIND-75) */
    if((a->worn!=0)!=(b->worn!=0))return a->worn!=0;
    if(a->kind!=b->kind)return a->kind<b->kind;
    if((c=name_order(a->name,b->name))!=0)return c<0;
    if(a->enchanted!=b->enchanted)return a->enchanted>b->enchanted;
    if(a->value!=b->value)return a->value>b->value;
    return ia<ib;
}
static void refilter(aw_barterwin_t *w,int side){
    const aw_bw_view_t *v=w->v;int i,j,n=0,count=v->count[side];short k;
    if(count>AW_BW_ROWS)count=AW_BW_ROWS;
    for(i=0;i<count;i++)
        if(v->item[side] && AW_BarterWinInTab(w->tab,v->item[side][i].kind,v->item[side][i].enchanted))w->shown[side][n++]=(short)i;
    for(i=1;i<n;i++){   /* by insertion: at most 256 things, at an open, a tab or a change only */
        k=w->shown[side][i];
        for(j=i;j>0 && before(&v->item[side][k],k,&v->item[side][w->shown[side][j-1]],w->shown[side][j-1]);j--)
            w->shown[side][j]=w->shown[side][j-1];
        w->shown[side][j]=k;
    }
    w->shown_count[side]=n;
}
static int rows_of(int count){return (count+AW_BW_COLUMNS-1)/AW_BW_COLUMNS;}
/* the selection inside the side's things, its row in view */
static void keep_shown(aw_barterwin_t *w,int side){
    int n=w->shown_count[side],row,last=rows_of(n)-AW_BW_ROWS_SHOWN;
    if(w->sel[side]>n-1)w->sel[side]=n-1;
    if(w->sel[side]<0)w->sel[side]=0;
    row=w->sel[side]/AW_BW_COLUMNS;
    if(w->top[side]>row)w->top[side]=row;
    if(row>=w->top[side]+AW_BW_ROWS_SHOWN)w->top[side]=row-AW_BW_ROWS_SHOWN+1;
    if(w->top[side]>last)w->top[side]=last;
    if(w->top[side]<0)w->top[side]=0;
}

void AW_BarterWinOpen(aw_barterwin_t *w,aw_bw_view_t *v){
    memset(w,0,sizeof(*w));
    /* no key yet: the info box waits for the pointer or a key (the selection's outline shows meanwhile) */
    w->v=v;w->tab=AW_BW_ALL;w->side=AW_BW_MERCHANT;w->px=w->py=-1;w->keys=0;w->info_side=w->info_index=-1;
    AW_BarterWinRefresh(w);
}
void AW_BarterWinRefresh(aw_barterwin_t *w){
    int s;
    if(!w || !w->v)return;
    w->typing=0;   /* the offer moved with the things: the next digit is typed over it */
    for(s=0;s<AW_BW_SIDES;s++){refilter(w,s);keep_shown(w,s);}
}
void AW_BarterWinOfferChanged(aw_bw_view_t *v,int merchant_offer,int any){
    if(!v)return;
    v->balance+=merchant_offer-v->merchant_offer;   /* updateOffer: the balance moves by the merchant's offer's change */
    v->merchant_offer=merchant_offer;
    if(!any)v->balance=0;                           /* updateLabels: nothing in the offer, no balance */
}
void AW_BarterWinStatus(aw_barterwin_t *w,const char *s,double until){
    if(!w)return;
    snprintf(w->status,sizeof(w->status),"%s",s?s:"");
    w->status_until=until;
}
int AW_BarterWinSelected(const aw_barterwin_t *w,int side){
    if(!w || side<0 || side>=AW_BW_SIDES || w->sel[side]<0 || w->sel[side]>=w->shown_count[side])return -1;
    return w->shown[side][w->sel[side]];
}
int AW_BarterWinCell(const aw_barterwin_t *w,int side,int place,int r[4]){
    int first,at;
    if(!w || side<0 || side>=AW_BW_SIDES || place<0 || place>=w->shown_count[side])return 0;
    first=w->top[side]*AW_BW_COLUMNS;at=place-first;
    if(at<0 || at>=AW_BW_CELLS)return 0;
    r[0]=cell_x0(side)+(at%AW_BW_COLUMNS)*CELL_W;r[1]=CELL_Y+(at/AW_BW_COLUMNS)*CELL_H;r[2]=AW_BW_PICTURE;r[3]=AW_BW_PICTURE;
    return 1;
}

/* ---- the places the pointer can act on (the drawing, the click test and the targets use these) ---- */
enum {P_TAB,P_CELL,P_SCROLL,P_BUTTON,P_BALANCE};
/* the buttons: the row's three (Offer, Cancel, Max Sale) and the offer's + and - (openmw_trade_window.layout
 * IncreaseButton and DecreaseButton, left of the total and of the offer) */
enum {B_OFFER,B_CANCEL,B_MAX,B_MORE,B_LESS,BUTTONS};
#define ROW_BUTTONS 3
#define SMALL_W 15
typedef struct {int kind,side,index,r[4];} place_t;
#define PLACES (AW_BW_TABS+2*AW_BW_CELLS+2+BUTTONS+5)
static void set4(int *r,int x,int y,int w,int h){r[0]=x;r[1]=y;r[2]=w;r[3]=h;}
static int in4(const int *r,int x,int y){return x>=r[0] && x<r[0]+r[2] && y>=r[1] && y<r[1]+r[3];}
static int tab_w(const aw_barterwin_t *w,int t){return px_of((int)strlen(AW_BarterWinWord(w,AW_BW_W_ALL+t)))+6;}
static void tab_box(const aw_barterwin_t *w,int t,int *r){
    int i,x=TAB_X;
    for(i=0;i<t;i++)x+=tab_w(w,i)+TAB_GAP;
    set4(r,x,TAB_Y,tab_w(w,t),TAB_H);
}
static const char *button_word(const aw_barterwin_t *w,int b){
    return b==B_OFFER?WORD(OFFER):b==B_CANCEL?WORD(CANCEL):b==B_MAX?WORD(MAX_SALE):b==B_MORE?"+":"-";
}
/* the buttons on the shared layout's button row (its height and bottom margin): Offer and Cancel at the right, Max Sale
 * at the left (as openmw_trade_window.layout's MaxSaleButton, the spacer, OfferButton, CancelButton); the offer's + and
 * - beside the total and the offer */
static void buttons_at(const aw_barterwin_t *w,int r[BUTTONS][4]){
    aw_layout_t l;int lw[ROW_BUTTONS],x=RIGHT_EDGE,i;
    for(i=0;i<ROW_BUTTONS;i++)lw[i]=px_of((int)strlen(button_word(w,i)));
    AW_LayoutBox(&l,FRAME[0],FRAME[1],FRAME[2],FRAME[3],0,ROW_BUTTONS,lw,BUTTON_H);
    for(i=B_CANCEL;i>=B_OFFER;i--){x-=l.button[i][2];set4(r[i],x,l.button[i][1],l.button[i][2],l.button[i][3]);x-=4;}
    set4(r[B_MAX],FRAME[0]+IN,l.button[B_MAX][1],l.button[B_MAX][2],l.button[B_MAX][3]);
    set4(r[B_MORE],TAB_X,ROW_A,SMALL_W,FIELD_H);
    set4(r[B_LESS],TAB_X,ROW_B,SMALL_W,FIELD_H);
}
static int places(const aw_barterwin_t *w,place_t *p,int max){
    int n=0,s,i,t,first,r[4],b[BUTTONS][4];
#define PLACE(K,S,I,X,Y,W_,H) do{if(n<max){p[n].kind=(K);p[n].side=(S);p[n].index=(I);set4(p[n].r,(X),(Y),(W_),(H));n++;}}while(0)
    if(!w->v)return 0;
    for(t=0;t<AW_BW_TABS;t++){tab_box(w,t,r);PLACE(P_TAB,-1,t,r[0],r[1],r[2],r[3]);}
    for(s=0;s<AW_BW_SIDES;s++){
        first=w->top[s]*AW_BW_COLUMNS;
        for(i=0;i<AW_BW_CELLS && first+i<w->shown_count[s];i++)
            PLACE(P_CELL,s,first+i,cell_x0(s)+(i%AW_BW_COLUMNS)*CELL_W,CELL_Y+(i/AW_BW_COLUMNS)*CELL_H,CELL_W,CELL_H);
        if(rows_of(w->shown_count[s])>AW_BW_ROWS_SHOWN)PLACE(P_SCROLL,s,0,scroll_x(s),CELL_Y,10,SCROLL_H);
    }
    PLACE(P_BALANCE,-1,0,BALANCE_X,ROW_B,BALANCE_W,FIELD_H);
    buttons_at(w,b);
    for(i=0;i<BUTTONS;i++)PLACE(P_BUTTON,-1,i,b[i][0],b[i][1],b[i][2],b[i][3]);
#undef PLACE
    return n;
}
/* the place under the pointer: the last one listed that holds it; -1 none */
static int hit(const aw_barterwin_t *w,int x,int y,place_t *out){
    place_t p[PLACES];int n=places(w,p,PLACES),i;
    for(i=n-1;i>=0;i--)if(in4(p[i].r,x,y)){if(out)*out=p[i];return i;}
    return -1;
}

/* ---- the drawing ---- */
static void outline(int x,int y,int width,int height,int colour){
    AW_UIFill(x,y,width,1,colour);AW_UIFill(x,y+height-1,width,1,colour);
    AW_UIFill(x,y,1,height,colour);AW_UIFill(x+width-1,y,1,height,colour);
}
static void button(aw_barterwin_t *w,const int *b,const char *label,int lit,int on,const pal_t *p){
    int ix,iy,iw,ih,n=(int)strlen(label);
    AW_UIButtonFocus(b[0],b[1],b[2],b[3],"",lit,p->gold);
    AW_UIButtonInner(b[0],b[1],b[2],b[3],&ix,&iy,&iw,&ih);
    if(n>ink_fits(iw)){w->cut++;n=ink_fits(iw);}
    AW_SmallStringColor(ix+(iw-px_of(n))/2,iy+(ih-5)/2,n*CH,label,on?p->gold:p->grey);
}
static void title(const aw_bw_draw_t *d,const char *s,const pal_t *p){
    AW_UISmallBegin();
    if(!d || !d->title || !d->title(TITLE[0],TITLE[1],TITLE[2],s))AW_UITextCentred(TITLE[0],TITLE[1],TITLE[2],TITLE[3],s,p->gold);
    AW_UISmallEnd();
}
static void draw_tabs(aw_barterwin_t *w,const place_t *hover,const pal_t *p){
    int t,r[4],lit;
    for(t=0;t<AW_BW_TABS;t++){
        tab_box(w,t,r);lit=t==w->tab;
        if(lit)AW_UIFill(r[0],r[1],r[2],r[3],p->focus);
        else if(hover && hover->kind==P_TAB && hover->index==t)AW_UIFill(r[0],r[1],r[2],r[3],p->sel);
        AW_UIThinBox(r[0],r[1],r[2],r[3],lit);
        text(w,r[0]+3,r[1]+3,r[2]-5,AW_BarterWinWord(w,AW_BW_W_ALL+t),lit?p->gold:p->muted);
    }
    text(w,HINT_X,TAB_Y+3,RIGHT_EDGE-HINT_X,WORD(HINT),p->grey);
}
/* a cell's picture: from the caller's cache, a read allowed while this frame has read fewer than AW_BW_READS_PER_FRAME */
static void cell_picture(aw_barterwin_t *w,const aw_bw_draw_t *d,int cell,const char *id,int worn,int x,int y){
    int got;
    if(!d || !d->item_icon){AW_LayoutRecord(AW_LAYOUT_PICTURE,x,y,AW_BW_PICTURE,AW_BW_PICTURE,id);return;}
    got=d->item_icon(d->ctx,cell,id,worn>0,x,y,w->reads<AW_BW_READS_PER_FRAME);
    if(got>0)w->reads++;
    else if(got<0)w->waiting++;
    AW_LayoutRecord(AW_LAYOUT_PICTURE,x,y,AW_BW_PICTURE,AW_BW_PICTURE,id);
}
static void draw_grid(aw_barterwin_t *w,const aw_bw_draw_t *d,int s,const place_t *hover,const pal_t *p){
    const aw_bw_view_t *v=w->v;int i,first=w->top[s]*AW_BW_COLUMNS,x,y,k;char c[24];
    AW_UIBox(pane_x(s),PANE_Y,PANE_W,PANE_H);
    text(w,cell_x0(s),HEAD_Y,scroll_x(s)-2-cell_x0(s),v->side_name[s],s==w->side?p->gold:p->muted);
    if(!w->shown_count[s])text(w,cell_x0(s),CELL_Y+4,scroll_x(s)-2-cell_x0(s),WORD(NOTHING),p->grey);
    for(i=0;i<AW_BW_CELLS && first+i<w->shown_count[s];i++){
        const aw_bw_item_t *it;
        k=w->shown[s][first+i];it=&v->item[s][k];
        x=cell_x0(s)+(i%AW_BW_COLUMNS)*CELL_W;y=CELL_Y+(i/AW_BW_COLUMNS)*CELL_H;
        cell_picture(w,d,s*AW_BW_CELLS+i,it->id,it->worn,x,y);
        /* BARTER-SELECTED-CELL-NO-ICON-75: the keys' cell and the pointer's are marked by an outline around the picture,
         * as OpenMW 0.53 marks the focused item (mwgui/itemwidget.cpp setControllerFocus: a border over the item, its
         * icon kept); before, a thin box was drawn over the cell, and that box fills its inside black (aw_ui.c
         * AW_UIThinBox), so the chosen thing showed as an empty frame */
        if(s==w->side && first+i==w->sel[s] && (w->keys || !hover))outline(x,y,AW_BW_PICTURE,AW_BW_PICTURE,p->gold);
        else if(hover && hover->kind==P_CELL && hover->side==s && hover->index==first+i)
            outline(x,y,AW_BW_PICTURE,AW_BW_PICTURE,p->edge);
        /* the count in the corner (the original's item view), "in the offer / carried" while some are in it */
        if(it->offered>0)snprintf(c,sizeof(c),"%d/%d",it->offered,it->count);
        else if(it->count>1)snprintf(c,sizeof(c),"%d",it->count);
        else c[0]=0;
        if(c[0]){
            int n=(int)strlen(c);
            if(n>ink_fits(AW_BW_PICTURE-2))n=ink_fits(AW_BW_PICTURE-2);
            AW_UIFill(x+AW_BW_PICTURE-1-px_of(n)-2,y+AW_BW_PICTURE-8,px_of(n)+2,7,p->black);
            text_right(w,x+AW_BW_PICTURE-1,y+AW_BW_PICTURE-7,AW_BW_PICTURE-2,c,it->offered>0?p->offer:p->gold);
        }
        if(it->offered>0)outline(x+1,y+1,AW_BW_PICTURE-2,AW_BW_PICTURE-2,p->offer);
    }
    if(rows_of(w->shown_count[s])>AW_BW_ROWS_SHOWN)
        AW_UIScrollbar(scroll_x(s),CELL_Y,SCROLL_H,rows_of(w->shown_count[s]),AW_BW_ROWS_SHOWN,w->top[s]);
}
static void draw_offer(aw_barterwin_t *w,const place_t *hover,const pal_t *p){
    const aw_bw_view_t *v=w->v;char s[64];int b[BUTTONS][4],i,lit,paying=v->balance<0;
    int amount=v->balance<0?-v->balance:v->balance;
    /* the total's word, the offer (TotalBalanceLabel, TotalBalance), the purses (PlayerGold, MerchantGold) */
    text(w,BALANCE_X,ROW_A+3,110,paying?WORD(TOTAL_COST):WORD(TOTAL_SOLD),p->muted);
    AW_UIThinBox(BALANCE_X,ROW_B,BALANCE_W,FIELD_H,1);
    snprintf(s,sizeof(s),"%d%s",amount,w->typing?"_":"");   /* typed: the cursor after it */
    text(w,BALANCE_X+3,ROW_B+3,BALANCE_W-5,s,paying && amount>v->player_gold?p->warn:p->gold);
    snprintf(s,sizeof(s),"%s %d",WORD(YOUR_GOLD),v->player_gold);
    text_right(w,RIGHT_EDGE,ROW_A+3,RIGHT_EDGE-160,s,p->gold);
    snprintf(s,sizeof(s),"%s %d",WORD(SELLER_GOLD),v->merchant_gold);
    text_right(w,RIGHT_EDGE,ROW_B+3,RIGHT_EDGE-160,s,!paying && amount>v->merchant_gold?p->warn:p->gold);
    buttons_at(w,b);
    for(i=0;i<BUTTONS;i++){
        lit=hover && hover->kind==P_BUTTON && hover->index==i;
        if(i==B_MORE || i==B_LESS){   /* the small + and -: a thin frame and the sign in it */
            AW_UIThinBox(b[i][0],b[i][1],b[i][2],b[i][3],lit);
            text(w,b[i][0]+(b[i][2]-px_of(1))/2,b[i][1]+3,CH,button_word(w,i),p->gold);
        }else button(w,b[i],button_word(w,i),lit,1,p);
    }
}
/* ---- the info box ---- */
#define LINE_PITCH 7                     /* a console line: 5 rows of letters and 2 between */
#define ICON 12                          /* an effect line's icon, its text this far right of it plus 2 */
#define ICON_ROW 13                      /* an effect line's first row: the icon and a pixel */
#define WRAP 80
static int is_space(int c){return c==' ' || c=='\t';}
/* TEXT in rows of at most CHARS characters broken between words (a word longer than a row inside it); at most MAX rows
 * into OUT; the number of rows the whole text needs */
static int wrap(const char *t,int chars,char out[][WRAP],int max){
    int n=0,len,cut;
    if(chars>WRAP-1)chars=WRAP-1;
    if(chars<1 || !t)return 0;
    while(is_space((unsigned char)*t))t++;
    while(*t){
        for(len=0;t[len];len++);
        cut=len;
        if(cut>chars){
            cut=chars;
            while(cut>0 && !is_space((unsigned char)t[cut]))cut--;
            if(!cut)cut=chars;
        }
        if(n<max){
            memcpy(out[n],t,(size_t)cut);out[n][cut]=0;
            while(cut>0 && out[n][cut-1]==' ')out[n][--cut]=0;
        }
        n++;
        t+=cut;while(is_space((unsigned char)*t))t++;
    }
    return n;
}
/* the thing the info box describes: SIDE and its PLACE among the side's shown things */
static int info_place(const aw_barterwin_t *w,int *side,int *place){
    place_t pl;int s;
    if(!w || !w->v)return 0;
    if(!w->keys){   /* the pointer: the thing under it, else none (the original's tooltip) */
        if(hit(w,w->px,w->py,&pl)<0 || pl.kind!=P_CELL)return 0;
        *side=pl.side;*place=pl.index;
        return 1;
    }
    s=w->side;   /* the keys: their cell */
    if(w->sel[s]<0 || w->sel[s]>=w->shown_count[s])return 0;
    *side=s;*place=w->sel[s];
    return 1;
}
int AW_BarterWinInfoThing(const aw_barterwin_t *w,int *side,int *index){
    int s,place;
    if(!info_place(w,&s,&place))return 0;
    *side=s;*index=w->shown[s][place];
    return 1;
}
/* the rows of line K of INFO at the box's text width TW: an effect line's rows beside its icon */
static int line_rows(const aw_bw_info_t *info,int k,int tw,char out[][WRAP],int max){
    int width=info->left[k]?tw-(info->icon[k]>=0?ICON+2:0):tw;
    return wrap(info->line[k],fits(width),out,max);
}
#define INFO_ROWS 6                      /* the rows one line or the caption may wrap into */
#define INFO_MIN_W 64                    /* the narrowest box (a short name and its price) */
/* the box's width: its widest row (the caption, a line, an effect line beside its icon) and the margins, at most a
 * grid's pane */
static int info_width(const aw_bw_info_t *info){
    int k,n,need=(int)strlen(info->caption)*CH;
    for(k=0;k<info->lines && k<AW_BW_INFO_LINES;k++){
        n=(int)strlen(info->line[k])*CH+(info->left[k] && info->icon[k]>=0?ICON+2:0);
        if(n>need)need=n;
    }
    need+=2*IN;
    return need<INFO_MIN_W?INFO_MIN_W:need>PANE_W?PANE_W:need;
}
/* the height the rows need at the text width TW (the caption in one or two rows, its rule, every line's rows); *C the
 * caption's rows into CAP */
static int info_height(aw_barterwin_t *w,const aw_bw_info_t *info,int tw,char cap[2][WRAP],int *c){
    char rows[INFO_ROWS][WRAP];int k,n,h;
    *c=wrap(info->caption,fits(tw),cap,2);
    if(*c>2){w->cut++;*c=2;}
    if(*c<1)*c=1;
    h=2*IN+*c*LINE_PITCH+3;
    for(k=0;k<info->lines && k<AW_BW_INFO_LINES;k++){
        n=line_rows(info,k,tw,rows,INFO_ROWS);
        if(n<1)n=1;
        h+=(info->left[k] && info->icon[k]>=0?ICON_ROW:LINE_PITCH)+(n-1)*LINE_PITCH;
    }
    return h;
}
/* WHERE THE BOX GOES (the info box covered the other grid's top rows, so a tab whose things all sat in that row looked
 * empty there: BARTER-TABS-HIDE-PLAYER-ITEMS-75): as the original's tooltip, beside the thing it describes, never over
 * that thing (OpenMW 0.53 mwgui/tooltips.cpp position: under the pointer, above it when it would leave the screen; with
 * the keys the pointer is put on the focused item, itemview.cpp updateControllerFocus), and here inside the thing's own
 * grid so the other grid stays in view: centred on the cell and held inside its pane; under the cell when it fits in the
 * pane, else above it in the pane, else under it down to the frame's edge (over the offer's row), and only a box taller
 * than that (a thing with many effects) over the other grid's column from its top, as before. X Y W H the box. */
static void info_at(const aw_barterwin_t *w,int side,int place,int bw,int need,int *x,int *y,int *h){
    int r[4],lo=pane_x(side),grid_bottom=PANE_Y+PANE_H,bottom=FRAME[1]+FRAME[3]-IN,below,above;
    *h=need;
    if(!AW_BarterWinCell(w,side,place,r)){   /* scrolled out of view by the wheel: the pane's top */
        r[0]=cell_x0(side);r[1]=PANE_Y-AW_BW_PICTURE-1;r[2]=r[3]=AW_BW_PICTURE;}
    *x=r[0]+r[2]/2-bw/2;
    if(*x+bw>lo+PANE_W)*x=lo+PANE_W-bw;
    if(*x<lo)*x=lo;
    below=r[1]+r[3]+1;above=r[1]-1-need;
    if(below+need<=grid_bottom){*y=below;return;}
    if(above>=PANE_Y){*y=above;return;}
    if(below+need<=bottom){*y=below;return;}
    *x=pane_x(side==AW_BW_MERCHANT?AW_BW_PLAYER:AW_BW_MERCHANT)+(PANE_W-bw)/2;*y=PANE_Y;   /* the other grid's column */
    if(*y+*h>bottom)*h=bottom-*y;
}
static void draw_info(aw_barterwin_t *w,const aw_bw_draw_t *d,const pal_t *p){
    int side,place,index,x,y,bw,tw,k,i,n,c,h,ry;char rows[INFO_ROWS][WRAP],cap[2][WRAP];
    const aw_bw_info_t *info;
    w->info_side=w->info_index=-1;w->info_shown=NULL;
    if(!d || !d->info || !info_place(w,&side,&place))return;
    index=w->shown[side][place];
    if(!(info=d->info(d->ctx,side,index)))return;
    bw=info_width(info);tw=bw-2*IN;
    info_at(w,side,place,bw,info_height(w,info,tw,cap,&c),&x,&y,&h);
    AW_UIFill(x,y,bw,h,p->black);AW_UIBox(x,y,bw,h);
    for(i=0;i<c;i++){n=(int)strlen(cap[i]);text(w,x+IN+(tw-px_of(n))/2,y+IN+i*LINE_PITCH,tw,cap[i],p->gold);}
    AW_UIFill(x+IN,y+IN+c*LINE_PITCH,tw,1,p->muted);
    ry=y+IN+c*LINE_PITCH+3;
    for(k=0;k<info->lines && k<AW_BW_INFO_LINES;k++){
        int effect=info->left[k] && info->icon[k]>=0,tx=x+IN+(effect?ICON+2:0),first=effect?ICON_ROW:LINE_PITCH;
        n=line_rows(info,k,tw,rows,INFO_ROWS);
        if(n>INFO_ROWS){w->cut++;n=INFO_ROWS;}
        if(ry+(effect?ICON:5)>y+h-IN){w->cut++;break;}   /* no room left: counted, never drawn over the edge */
        if(effect && d->effect_icon)d->effect_icon(d->ctx,info->icon[k],x+IN,ry);
        for(i=0;i<n;i++){
            int row_y=i?ry+first+(i-1)*LINE_PITCH:ry+(effect?3:0),m=(int)strlen(rows[i]);
            if(row_y+5>y+h-IN){w->cut++;break;}
            if(info->left[k])text(w,tx,row_y,x+IN+tw-tx,rows[i],p->gold);
            else text(w,x+IN+(tw-px_of(m))/2,row_y,tw,rows[i],p->gold);
        }
        ry+=first+(n>1?n-1:0)*LINE_PITCH;
    }
    w->info_side=side;w->info_index=index;w->info_shown=info;
    w->info_rect[0]=x;w->info_rect[1]=y;w->info_rect[2]=bw;w->info_rect[3]=h;
}
static void draw_status(aw_barterwin_t *w,const pal_t *p){
    int bw=280,bx=(320-bw)/2,by=PANE_Y+40,tw=bw-2*IN,n=(int)strlen(w->status);
    if(!w->status[0] || w->now>=w->status_until)return;
    AW_UIBox(bx,by,bw,2*IN+5+(n>fits(tw)?7:0));
    if(n>fits(tw)){   /* two lines at a space (the game's barter lines are short: one line, at most two) */
        char a[AW_BW_STATUS];int cut=fits(tw);
        while(cut>0 && w->status[cut]!=' ')cut--;
        if(!cut)cut=fits(tw);
        memcpy(a,w->status,(size_t)cut);a[cut]=0;
        text(w,bx+IN,by+IN,tw,a,p->gold);
        text(w,bx+IN,by+IN+7,tw,w->status+cut+(w->status[cut]==' '),p->gold);
    }else text(w,bx+IN,by+IN,tw,w->status,p->gold);
}
void AW_BarterWinDraw(aw_barterwin_t *w,const aw_bw_draw_t *d,double now){
    pal_t p;place_t hover;int on,s;
    if(!w || !w->v)return;
    w->cut=0;w->now=now;w->reads=0;w->waiting=0;
    colours(&p);
    /* the pointer's highlight only while the pointer was the last input */
    on=!w->keys && hit(w,w->px,w->py,&hover)>=0;
    AW_UIFill(0,0,320,200,p.black);AW_UIBox(FRAME[0],FRAME[1],FRAME[2],FRAME[3]);
    title(d,w->v->title,&p);
    draw_tabs(w,on?&hover:NULL,&p);
    /* the keys' grid first: its pictures read before the other's */
    draw_grid(w,d,w->side,on?&hover:NULL,&p);
    for(s=0;s<AW_BW_SIDES;s++)if(s!=w->side)draw_grid(w,d,s,on?&hover:NULL,&p);
    draw_offer(w,on?&hover:NULL,&p);
    draw_info(w,d,&p);   /* over the other grid: the thing pointed at stays in view */
    draw_status(w,&p);
}

/* ---- the input ---- */
static aw_bw_action_t act(int kind,int side,int index,int value,int click){
    aw_bw_action_t a;a.kind=kind;a.side=side;a.index=index;a.value=value;a.click=click;return a;
}
static aw_bw_action_t none(void){return act(AW_BW_NONE,-1,-1,0,0);}
/* the thing at place PLACE of SIDE chosen: into the offer, or out of it when some are in it; a thing of the player's the
 * merchant does not take is refused first, before any count box (BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: OpenMW 0.53
 * inventorywindow.cpp 304-322) */
static aw_bw_action_t choose(aw_barterwin_t *w,int side,int place){
    int k;const aw_bw_item_t *it;
    if(place<0 || place>=w->shown_count[side])return none();
    k=w->shown[side][place];it=&w->v->item[side][k];
    if(side==AW_BW_PLAYER && it->refused && it->offered<1)return act(AW_BW_REFUSE,side,k,it->refused,0);
    return act(it->offered>0?AW_BW_RETURN:AW_BW_TAKE,side,k,0,0);
}
/* ---- the offer's controls (OpenMW 0.53 tradewindow.cpp 537-576, 497-501) ---- */
#define AMOUNT_MAX 0x7FFFFFFE   /* never INT_MIN: its absolute value is not an int */
static aw_bw_action_t balance_now(aw_barterwin_t *w,int click){return act(AW_BW_BALANCE,-1,-1,w->v->balance,click);}
/* onIncreaseButtonTriggered / onDecreaseButtonTriggered: below 0 the amount paid grows (+) or shrinks (-), else the
 * amount asked */
static aw_bw_action_t step(aw_barterwin_t *w,int more,int click){
    int b=w->v->balance;
    w->typing=0;
    if(more){if(b<0){if(b>-AMOUNT_MAX)b--;}else if(b<AMOUNT_MAX)b++;}
    else b+=b<0?1:-1;
    w->v->balance=b;
    return balance_now(w,click);
}
/* onBalanceValueChanged: a digit typed (DIGIT 0..9; -1 Backspace) sets the amount, the sign kept: the offer's, or
 * while it is 0 the merchant's offer's (what the things in it ask) */
static aw_bw_action_t typed(aw_barterwin_t *w,int digit){
    int b=w->v->balance,amount=b<0?-b:b;
    if(!w->typing){w->sign=b<0 || (b==0 && w->v->merchant_offer<0)?-1:1;}
    if(digit<0)amount/=10;
    else if(!w->typing)amount=digit;
    else if(amount<=(AMOUNT_MAX - digit)/10)amount=amount*10+digit;   /* spaced: AMOUNT_MAX-d would read as one token */
    w->typing=1;
    w->v->balance=w->sign*amount;
    return balance_now(w,0);
}
/* onMaxSaleButtonClicked: the merchant's gold asked for */
static aw_bw_action_t max_sale(aw_barterwin_t *w,int click){
    w->typing=0;
    w->v->balance=w->v->merchant_gold>0?w->v->merchant_gold:0;
    return balance_now(w,click);
}
static aw_bw_action_t set_tab(aw_barterwin_t *w,int tab){
    int s;
    w->tab=tab;
    for(s=0;s<AW_BW_SIDES;s++){w->sel[s]=w->top[s]=0;refilter(w,s);keep_shown(w,s);}
    return act(AW_BW_TAB,-1,-1,tab,1);
}
static void scroll_to(aw_barterwin_t *w,int side,int py){
    int rows=rows_of(w->shown_count[side]),t,x=scroll_x(side);
    if(py<CELL_Y+10)py=CELL_Y+10;
    if(py>CELL_Y+SCROLL_H-11)py=CELL_Y+SCROLL_H-11;
    t=AW_UIScrollHit(x+2,py,x,CELL_Y,SCROLL_H,rows,AW_BW_ROWS_SHOWN,w->top[side]);
    if(t>=0)w->top[side]=t;
}
/* the side the pointer is over (its pane), else the keys' */
static int side_at(const aw_barterwin_t *w,int px,int py){
    int s;
    for(s=0;s<AW_BW_SIDES;s++)if(px>=pane_x(s) && px<pane_x(s)+PANE_W && py>=PANE_Y && py<PANE_Y+PANE_H)return s;
    return w->side;
}
static aw_bw_action_t click(aw_barterwin_t *w,int px,int py){
    place_t pl;
    if(hit(w,px,py,&pl)<0)return none();
    switch(pl.kind){
    case P_TAB:return pl.index!=w->tab?set_tab(w,pl.index):act(AW_BW_NONE,-1,-1,0,1);
    case P_CELL:w->side=pl.side;w->sel[pl.side]=pl.index;return choose(w,pl.side,pl.index);
    case P_SCROLL:w->drag=1+pl.side;scroll_to(w,pl.side,py);return none();
    case P_BALANCE:return none();   /* the offer takes the digits wherever the pointer is */
    case P_BUTTON:
        switch(pl.index){
        case B_OFFER:return act(AW_BW_OFFER,-1,-1,0,1);
        case B_MAX:return max_sale(w,1);
        case B_MORE:return step(w,1,1);
        case B_LESS:return step(w,0,1);
        }
        return act(AW_BW_CLOSE,-1,-1,0,1);
    }
    return none();
}
void AW_BarterWinDrag(aw_barterwin_t *w,int px,int py){
    if(!w || !w->v)return;
    w->px=px;w->py=py;
    if(w->drag>=1 && w->drag<=AW_BW_SIDES)scroll_to(w,w->drag-1,py);
}
void AW_BarterWinPointer(aw_barterwin_t *w,int px,int py){
    if(!w)return;
    if(px!=w->px || py!=w->py)w->keys=0;
    w->px=px;w->py=py;
}
/* the arrows across the two grids as one field of eight columns: Right off the merchant's last column (or his last
 * thing) goes to the player's grid on the same row in view, Left off the player's first column back */
static void cross(aw_barterwin_t *w,int to){
    int from=w->side,row=w->sel[from]/AW_BW_COLUMNS-w->top[from],n=w->shown_count[to],place;
    if(row<0)row=0;
    place=(w->top[to]+row)*AW_BW_COLUMNS+(to==AW_BW_MERCHANT?AW_BW_COLUMNS-1:0);
    if(place>n-1)place=n-1;
    if(place<0)place=0;
    w->side=to;w->sel[to]=place;keep_shown(w,to);
}
static void move(aw_barterwin_t *w,int key){
    int s=w->side,n=w->shown_count[s],sel=w->sel[s],col=sel%AW_BW_COLUMNS;
    switch(key){
    case K_LEFTARROW:
        if(n && col>0)sel--;
        else if(s==AW_BW_PLAYER){cross(w,AW_BW_MERCHANT);return;}
        break;
    case K_RIGHTARROW:
        if(s==AW_BW_MERCHANT && (!n || col==AW_BW_COLUMNS-1 || sel>=n-1)){cross(w,AW_BW_PLAYER);return;}
        if(sel<n-1 && col<AW_BW_COLUMNS-1)sel++;
        break;
    case K_UPARROW:case 'w':case 'W':if(sel>=AW_BW_COLUMNS)sel-=AW_BW_COLUMNS;break;
    case K_DOWNARROW:case 's':case 'S':
        if(rows_of(n)>sel/AW_BW_COLUMNS+1)sel=sel+AW_BW_COLUMNS<n?sel+AW_BW_COLUMNS:n-1;
        break;
    case K_PGUP:sel-=AW_BW_CELLS;if(sel<0)sel=0;break;
    case K_PGDN:sel+=AW_BW_CELLS;if(sel>n-1)sel=n-1;break;
    case K_HOME:sel=0;break;
    case K_END:sel=n-1;break;
    }
    w->sel[s]=sel;keep_shown(w,s);
}
aw_bw_action_t AW_BarterWinKey(aw_barterwin_t *w,int key,int px,int py){
    if(!w || !w->v)return none();
    w->status_until=0;   /* the player has read the line */
    if(key==K_MOUSE1){w->px=px;w->py=py;w->keys=0;w->drag=0;return click(w,px,py);}
    if(key==K_MWHEELUP || key==K_MWHEELDOWN){   /* the grid under the pointer, a row */
        int s=side_at(w,px,py),last=rows_of(w->shown_count[s])-AW_BW_ROWS_SHOWN;
        w->top[s]+=key==K_MWHEELUP?-1:1;
        if(w->top[s]>last)w->top[s]=last;
        if(w->top[s]<0)w->top[s]=0;
        return none();
    }
    w->keys=1;
    switch(key){
    case K_ESCAPE:return act(AW_BW_CLOSE,-1,-1,0,0);
    case K_TAB:return set_tab(w,(w->tab+1)%AW_BW_TABS);
    case K_ENTER:return choose(w,w->side,w->sel[w->side]);
    case 'o':case 'O':return act(AW_BW_OFFER,-1,-1,0,1);
    case 'm':case 'M':return max_sale(w,0);
    case '=':case '+':return step(w,1,0);
    case '-':return step(w,0,0);
    case K_BACKSPACE:return typed(w,-1);
    case K_LEFTARROW:case K_RIGHTARROW:case K_UPARROW:case K_DOWNARROW:case 'w':case 'W':case 's':case 'S':
    case K_PGUP:case K_PGDN:case K_HOME:case K_END:
        move(w,key);return none();
    }
    if(key>='0' && key<='9')return typed(w,key-'0');
    return none();
}

/* ---- the screen report's texts: the same places and words the drawing uses ---- */
static int add_text(aw_bw_text_t *out,int n,int max,const char *kind,int x,int y,int width,const char *s){
    if(n>=max || !s || !s[0])return n;
    snprintf(out[n].kind,sizeof(out[n].kind),"%s",kind);snprintf(out[n].text,sizeof(out[n].text),"%s",s);
    out[n].rect[0]=x;out[n].rect[1]=y;out[n].rect[2]=width;out[n].rect[3]=5;
    return n+1;
}
int AW_BarterWinTexts(const aw_barterwin_t *w,aw_bw_text_t *out,int max){
    const aw_bw_view_t *v;int n=0,s,amount;char t[64];
    if(!w || !(v=w->v) || !out)return 0;
    n=add_text(out,n,max,"title",TITLE[0],TITLE[1]+3,TITLE[2],v->title);
    for(s=0;s<AW_BW_SIDES;s++)n=add_text(out,n,max,"label",cell_x0(s),HEAD_Y,px_of((int)strlen(v->side_name[s])),v->side_name[s]);
    n=add_text(out,n,max,"label",BALANCE_X,ROW_A+3,110,v->balance<0?WORD(TOTAL_COST):WORD(TOTAL_SOLD));
    amount=v->balance<0?-v->balance:v->balance;snprintf(t,sizeof(t),"%d",amount);
    n=add_text(out,n,max,"value",BALANCE_X+3,ROW_B+3,px_of((int)strlen(t)),t);
    snprintf(t,sizeof(t),"%s %d",WORD(YOUR_GOLD),v->player_gold);
    n=add_text(out,n,max,"value",RIGHT_EDGE-px_of((int)strlen(t)),ROW_A+3,px_of((int)strlen(t)),t);
    snprintf(t,sizeof(t),"%s %d",WORD(SELLER_GOLD),v->merchant_gold);
    n=add_text(out,n,max,"value",RIGHT_EDGE-px_of((int)strlen(t)),ROW_B+3,px_of((int)strlen(t)),t);
    if(w->status[0] && w->now<w->status_until)n=add_text(out,n,max,"value",(320-280)/2+IN,PANE_Y+40+IN,280-2*IN,w->status);
    if(w->info_shown){   /* the info box: its caption, then its lines in order (their rows' places approximate) */
        const aw_bw_info_t *info=w->info_shown;int k,x=w->info_rect[0]+IN,y=w->info_rect[1]+IN,tw=w->info_rect[2]-2*IN;
        n=add_text(out,n,max,"info",x,y,tw,info->caption);
        for(k=0;k<info->lines && k<AW_BW_INFO_LINES;k++)n=add_text(out,n,max,"info",x,y+(k+1)*LINE_PITCH+3,tw,info->line[k]);
    }
    return n;
}

/* ---- the screen report's targets ---- */
static void lower_id(char *out,int size,const char *kind,const char *name){
    int n=0;const char *s;
    if(size<1)return;
    for(s=kind;*s && n<size-1;s++)out[n++]=*s;
    if(n<size-1)out[n++]=':';
    for(s=name;*s && n<size-1;s++)out[n++]=*s;
    out[n]=0;
    while(n-->0)out[n]=(char)lower((unsigned char)out[n]);
}
int AW_BarterWinTargets(const aw_barterwin_t *w,aw_bw_target_t *out,int max){
    place_t p[PLACES];int n,i,k=0,over;
    static const char *const side_kind[AW_BW_SIDES]={"merchant","player"};
    if(!w || !w->v || !out)return 0;
    n=places(w,p,PLACES);over=hit(w,w->px,w->py,NULL);
    for(i=0;i<n && k<max;i++){
        aw_bw_target_t *t=&out[k++];const place_t *q=&p[i];
        memset(t,0,sizeof(*t));memcpy(t->rect,q->r,sizeof(t->rect));
        t->on=1;t->hover=over==i;
        switch(q->kind){
        case P_TAB:strcpy(t->kind,"tab");lower_id(t->id,sizeof(t->id),"tab",word_default[AW_BW_W_ALL+q->index]);
            snprintf(t->label,sizeof(t->label),"%s",AW_BarterWinWord(w,AW_BW_W_ALL+q->index));
            t->sel=q->index==w->tab;strcpy(t->key,"Tab");break;
        case P_CELL:{
            const aw_bw_item_t *it=&w->v->item[q->side][w->shown[q->side][q->index]];
            strcpy(t->kind,"item");lower_id(t->id,sizeof(t->id),side_kind[q->side],it->name);
            snprintf(t->label,sizeof(t->label),"%s",it->name);snprintf(t->rec,sizeof(t->rec),"%s",it->id);
            t->sel=q->side==w->side && q->index==w->sel[q->side];strcpy(t->key,"Enter");
            break;
        }
        case P_SCROLL:strcpy(t->kind,"bar");lower_id(t->id,sizeof(t->id),"bar",side_kind[q->side]);break;
        case P_BALANCE:strcpy(t->kind,"field");strcpy(t->id,"field:offer");
            snprintf(t->label,sizeof(t->label),"%d",w->v->balance<0?-w->v->balance:w->v->balance);t->sel=w->typing;break;
        case P_BUTTON:{
            static const char *const id[BUTTONS]={"button:offer","button:cancel","button:max sale","button:more",
                                                  "button:less"};
            static const char *const key[BUTTONS]={"O","Esc","M","=","-"};
            strcpy(t->kind,"button");strcpy(t->id,id[q->index]);
            snprintf(t->label,sizeof(t->label),"%s",button_word(w,q->index));
            strcpy(t->key,key[q->index]);
            break;
        }
        }
    }
    return k;
}
