/* SPDX-License-Identifier: GPL-2.0-or-later
 * BARTER-UI-ICONS-62: the Barter window's choices and places (engine/aga/src/aw_barterwin.c, docs/BARTER_WINDOW.md),
 * host tested without the engine. The drawing calls are stand-ins (counted); this test asks every key and click what it
 * gives the caller and checks: the tabs filter both grids as OpenMW's SortFilterItemModel (Weapons; Apparel = armour and
 * clothing; Magic = potions, ingredients and anything enchanted; Misc = the rest), the grids are sorted as its Compare
 * (the kind's order, the name without case, an enchanted one first, the dearer first), the arrows move across the two
 * grids as one field of eight columns, Enter or a click puts a thing into the offer or takes it out, O is Offer, Esc and
 * Cancel close, the offer follows the merchant's offer (updateOffer) and is 0 with nothing in it (updateLabels), a frame
 * reads at most AW_BW_READS_PER_FRAME pictures (the rest wait for the next frames), no text is cut, and every target of
 * the screen report is the place the click test uses, inside the window, none on top of another. The merchant's Barter
 * flags buy what OpenMW's Class::canSell says, kind by kind, and a thing of the player's he does not take is a cell of
 * the player's grid that Enter or a click refuses (BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75). */
#include "quakedef.h"
#include <assert.h>
#include "aw_layout.h"
#include "aw_barterwin.h"

/* ---- the drawing: stand-ins ---- */
static int fills,boxes,texts;
/* BARTER-SELECTED-CELL-NO-ICON-75: the fills and the pictures of a drawing in their order, so a test can ask whether a
 * cell's picture was painted over after it was drawn (kind 0 a fill, 1 a picture) */
#define DRAWN 4096
static int drawn_n,drawn_kind[DRAWN],drawn_r[DRAWN][4];
static void drawn(int kind,int x,int y,int w,int h){
    if(drawn_n>=DRAWN)return;
    drawn_kind[drawn_n]=kind;drawn_r[drawn_n][0]=x;drawn_r[drawn_n][1]=y;drawn_r[drawn_n][2]=w;drawn_r[drawn_n][3]=h;
    drawn_n++;
}
int AW_UIColor(int r,int g,int b){return (r+g+b)&255;}
void AW_UIFill(int x,int y,int w,int h,int c){(void)c;fills++;drawn(0,x,y,w,h);}
void AW_UIBox(int x,int y,int w,int h){(void)x;(void)y;(void)w;(void)h;boxes++;}
/* as aw_ui.c's AW_UIThinBox: its inside filled black, then its four lines */
void AW_UIThinBox(int x,int y,int w,int h,int lit){(void)lit;boxes++;AW_UIFill(x,y,w,h,0);}
void AW_UIButtonFocus(int x,int y,int w,int h,const char *t,int f,int c){(void)x;(void)y;(void)w;(void)h;(void)t;(void)f;(void)c;boxes++;}
void AW_UIButtonInner(int x,int y,int w,int h,int *ix,int *iy,int *iw,int *ih){*ix=x+4;*iy=y+4;*iw=w-8;*ih=h-8;}
void AW_UIScrollbar(int x,int y,int height,int total,int visible,int top){(void)x;(void)y;(void)height;(void)total;(void)visible;(void)top;}
/* the bar's rule as aw_ui.c's (scroll_metrics, AW_UIScrollHit) */
int AW_UIScrollHit(int mx,int my,int x,int y,int height,int total,int visible,int top){
    int rail=height-20,range=total-visible,thumb,travel,position;
    if(mx<x || mx>=x+10 || my<y || my>=y+height || range<=0 || visible<1 || height<32)return -1;
    if(my<y+10)return top>0?top-1:0;
    if(my>=y+height-10)return top<range?top+1:range;
    thumb=rail*visible/total;if(thumb<8)thumb=8;if(thumb>rail)thumb=rail;
    travel=rail-thumb;position=my-y-10-thumb/2;if(position<0)position=0;if(position>travel)position=travel;
    return travel?(position*range+travel/2)/travel:0;
}
void AW_UISmallBegin(void){}
void AW_UISmallEnd(void){}
void AW_UITextCentred(int x,int y,int w,int h,const char *t,int c){(void)x;(void)y;(void)w;(void)h;(void)t;(void)c;texts++;}
void AW_SmallStringColor(int x,int y,int w,const char *t,int c){(void)x;(void)y;(void)w;(void)t;(void)c;texts++;}

static int failures;
#define CHECK(c) do{if(!(c)){printf("FAIL %s:%d %s\n",__FILE__,__LINE__,#c);failures++;}}while(0)

static aw_bw_item_t merchant[14],mine[5];static aw_bw_view_t v;static aw_barterwin_t w;static aw_bw_target_t tg[64];
static void item(aw_bw_item_t *it,const char *id,const char *name,int kind,int enchanted,int value,int count){
    memset(it,0,sizeof(*it));strcpy(it->id,id);strcpy(it->name,name);
    it->kind=kind;it->enchanted=enchanted;it->value=value;it->count=count;it->price=value;
}
static void fill(void){
    item(&merchant[0],"iron dagger","Iron Dagger",AW_BW_KIND_WEAPON,0,10,1);
    item(&merchant[1],"chitin dagger","Chitin Dagger",AW_BW_KIND_WEAPON,0,8,1);
    item(&merchant[2],"steel longsword","Steel Longsword",AW_BW_KIND_WEAPON,0,50,1);
    item(&merchant[3],"fireblade","Fireblade",AW_BW_KIND_WEAPON,1,300,1);
    item(&merchant[4],"netch_leather_boots","Netch Leather Boots",AW_BW_KIND_ARMOR,0,20,1);
    item(&merchant[5],"common_shirt_01","Common Shirt",AW_BW_KIND_CLOTHING,0,5,2);
    item(&merchant[6],"p_restore_health_s","Potion of Restore Health",AW_BW_KIND_POTION,0,20,5);
    item(&merchant[7],"ingred_scrib_jerky_01","Scrib Jerky",AW_BW_KIND_INGREDIENT,0,1,5);
    item(&merchant[8],"apparatus_a_mortar_01","Mortar and Pestle",AW_BW_KIND_MISC,0,20,1);
    item(&merchant[9],"bk_lustyargonianmaid","The Lusty Argonian Maid",AW_BW_KIND_BOOK,0,50,1);
    item(&merchant[10],"pick_apprentice_01","Lockpick",AW_BW_KIND_MISC,0,10,3);
    item(&merchant[11],"sc_vigor","scroll of Vigor",AW_BW_KIND_BOOK,1,40,2);
    item(&merchant[12],"iron dagger_b","Iron Dagger",AW_BW_KIND_WEAPON,0,12,1);
    item(&merchant[13],"iron dagger_e","iron dagger",AW_BW_KIND_WEAPON,1,5,1);
    item(&mine[0],"common_shoes_01","Common Shoes",AW_BW_KIND_CLOTHING,0,4,1);
    item(&mine[1],"iron dagger","Iron Dagger",AW_BW_KIND_WEAPON,0,10,1);
    item(&mine[2],"ingred_scrib_jerky_01","Scrib Jerky",AW_BW_KIND_INGREDIENT,0,1,3);
    item(&mine[3],"ingred_bread_01","Bread",AW_BW_KIND_INGREDIENT,0,1,1);
    item(&mine[4],"misc_com_bucket_01","Ashes Bucket",AW_BW_KIND_MISC,0,1,1);
    memset(&v,0,sizeof(v));
    strcpy(v.title,"Barter: Arrille");strcpy(v.side_name[0],"Arrille");strcpy(v.side_name[1],"Inventory");
    v.item[0]=merchant;v.count[0]=14;v.item[1]=mine;v.count[1]=5;v.player_gold=87;v.merchant_gold=2147483647;
}
static int shown_is(int side,const int *want,int n){
    int i;
    if(w.shown_count[side]!=n)return 0;
    for(i=0;i<n;i++)if(w.shown[side][i]!=want[i])return 0;
    return 1;
}
static aw_bw_action_t key(int k){return AW_BarterWinKey(&w,k,-1,-1);}
static int targets(void){return AW_BarterWinTargets(&w,tg,64);}
static const aw_bw_target_t *target(const char *id){
    int n=targets(),i;
    for(i=0;i<n;i++)if(!strcmp(tg[i].id,id))return &tg[i];
    return NULL;
}
static aw_bw_action_t click(const char *id){
    const aw_bw_target_t *t=target(id);
    assert(t);
    return AW_BarterWinKey(&w,K_MOUSE1,t->rect[0]+t->rect[2]/2,t->rect[1]+t->rect[3]/2);
}
/* the pictures: a cache per cell, as aw_dialwin.c's (a read only when the cell's thing changed and reading is allowed) */
static char cell_id[2*AW_BW_CELLS][AW_BW_ID];static int disk_reads;
static int worn_drawn;   /* BARTER-SELL-PAGE-HIDES-WORN-KIND-75: cells asked for with the worn picture */
static int icon(void *ctx,int cell,const char *id,int worn,int x,int y,int read){
    (void)ctx;
    drawn(1,x,y,AW_BW_PICTURE,AW_BW_PICTURE);
    if(worn)worn_drawn++;
    assert(cell>=0 && cell<2*AW_BW_CELLS);
    if(!strcmp(cell_id[cell],id))return 0;
    if(!read)return -1;
    strcpy(cell_id[cell],id);disk_reads++;
    return 1;
}

/* the info box's lines (the caller's), the asks and the effect icons drawn */
static const aw_bw_info_t *info_plain,*info_magic;static int info_asks,asked_side=-1,asked_index=-1,icons_drawn;
static const aw_bw_info_t *info(void *ctx,int side,int index){
    (void)ctx;info_asks++;asked_side=side;asked_index=index;
    return side==0 && index==3?info_magic:info_plain;   /* the Fireblade is the enchanted one */
}
static void effect_icon(void *ctx,int icon,int x,int y){(void)ctx;(void)x;(void)y;assert(icon>=0 && icon<8);icons_drawn++;}

/* BARTER-SELECTED-CELL-NO-ICON-75: the picture drawn last at X Y still shows: no fill after it covers its middle (the
 * count's corner and the outlines leave it) */
static int picture_kept(int x,int y){
    int i,last=-1,mx=x+AW_BW_PICTURE/2,my=y+AW_BW_PICTURE/2;
    for(i=0;i<drawn_n;i++)if(drawn_kind[i]==1 && drawn_r[i][0]==x && drawn_r[i][1]==y)last=i;
    if(last<0)return 0;   /* never drawn */
    for(i=last+1;i<drawn_n;i++)
        if(!drawn_kind[i] && mx>=drawn_r[i][0] && mx<drawn_r[i][0]+drawn_r[i][2] && my>=drawn_r[i][1] &&
           my<drawn_r[i][1]+drawn_r[i][3])return 0;
    return 1;
}
static int overlaps(const int *a,const int *b){return a[0]<b[0]+b[2] && b[0]<a[0]+a[2] && a[1]<b[1]+b[3] && b[1]<a[1]+a[3];}
/* BARTER-TABS-HIDE-PLAYER-ITEMS-75: the info box of the last drawing beside its thing: inside that thing's own pane
 * (x 4 or 160, 156 wide), not on its cell, on no cell in view of the other grid */
static int box_beside(void){
    int r[4],k,other=1-w.info_side,place=-1;
    if(w.info_side<0)return 0;
    if(w.info_rect[0]<4+w.info_side*156 || w.info_rect[0]+w.info_rect[2]>4+(w.info_side+1)*156)return 0;
    for(k=0;k<w.shown_count[w.info_side];k++)if(w.shown[w.info_side][k]==w.info_index)place=k;
    if(place>=0 && AW_BarterWinCell(&w,w.info_side,place,r) && overlaps(r,w.info_rect))return 0;
    for(k=0;k<w.shown_count[other];k++)if(AW_BarterWinCell(&w,other,k,r) && overlaps(r,w.info_rect))return 0;
    return 1;
}

int main(void){
    int i,j,n;aw_bw_action_t a;aw_bw_draw_t d;
    fill();AW_BarterWinOpen(&w,&v);
    /* ---- the sort (sortfilteritemmodel.cpp Compare) and the tabs (Category_*) ---- */
    {   static const int all[14]={1,3,13,12,0,2,4,5,6,7,11,9,10,8},weapons[6]={1,3,13,12,0,2},apparel[2]={4,5},
                         magic[5]={3,13,6,7,11},misc[4]={11,9,10,8},mine_all[5]={1,0,3,2,4};
        CHECK(w.tab==AW_BW_ALL && w.side==AW_BW_MERCHANT && w.sel[0]==0 && w.top[0]==0);
        CHECK(shown_is(0,all,14));CHECK(shown_is(1,mine_all,5));
        a=key(K_TAB);CHECK(a.kind==AW_BW_TAB && a.value==AW_BW_WEAPONS && a.click);CHECK(shown_is(0,weapons,6));
        a=key(K_TAB);CHECK(a.value==AW_BW_APPAREL);CHECK(shown_is(0,apparel,2));
        a=key(K_TAB);CHECK(a.value==AW_BW_MAGIC);CHECK(shown_is(0,magic,5));
        a=key(K_TAB);CHECK(a.value==AW_BW_MISC);CHECK(shown_is(0,misc,4));
        a=key(K_TAB);CHECK(a.value==AW_BW_ALL);CHECK(shown_is(0,all,14));
        a=click("tab:magic");CHECK(a.kind==AW_BW_TAB && a.value==AW_BW_MAGIC && a.click && w.tab==AW_BW_MAGIC);
        CHECK(shown_is(0,magic,5));
        a=click("tab:magic");CHECK(a.kind==AW_BW_NONE && a.click);   /* the tab shown: a click, nothing else */
        a=click("tab:all");CHECK(w.tab==AW_BW_ALL);
        CHECK(AW_BarterWinInTab(AW_BW_MAGIC,AW_BW_KIND_WEAPON,1) && !AW_BarterWinInTab(AW_BW_MAGIC,AW_BW_KIND_WEAPON,0));
        CHECK(AW_BarterWinInTab(AW_BW_MISC,AW_BW_KIND_PROBE,0) && !AW_BarterWinInTab(AW_BW_MISC,AW_BW_KIND_INGREDIENT,0));
    }
    /* ---- the arrows across the two grids ---- */
    key(K_RIGHTARROW);key(K_RIGHTARROW);key(K_RIGHTARROW);CHECK(w.side==0 && w.sel[0]==3);
    key(K_RIGHTARROW);CHECK(w.side==AW_BW_PLAYER && w.sel[1]==0);           /* off the merchant's last column */
    key(K_LEFTARROW);CHECK(w.side==AW_BW_MERCHANT && w.sel[0]==3);          /* off the player's first, back */
    key(K_DOWNARROW);CHECK(w.sel[0]==7);key(K_DOWNARROW);CHECK(w.sel[0]==11 && w.top[0]==0);
    key(K_DOWNARROW);CHECK(w.sel[0]==13 && w.top[0]==1);                     /* the last row is shorter: its last */
    key(K_UPARROW);CHECK(w.sel[0]==9 && w.top[0]==1);
    key(K_HOME);CHECK(w.sel[0]==0 && w.top[0]==0);
    key(K_END);CHECK(w.sel[0]==13 && w.top[0]==1);
    key(K_RIGHTARROW);CHECK(w.side==AW_BW_PLAYER && w.sel[1]==4);           /* off his last thing: the row in view, clamped */
    key(K_RIGHTARROW);CHECK(w.side==AW_BW_PLAYER && w.sel[1]==4);           /* the player's last: no further */
    key(K_LEFTARROW);CHECK(w.side==AW_BW_MERCHANT && w.sel[0]==11 && w.top[0]==1);   /* row 1 in view, column 3 */
    key(K_PGUP);CHECK(w.sel[0]==0 && w.top[0]==0);
    key(K_PGDN);CHECK(w.sel[0]==12 && w.top[0]==1);
    key('w');CHECK(w.sel[0]==8);key('s');CHECK(w.sel[0]==12);
    key(K_HOME);
    /* the wheel scrolls the grid under the pointer, a row */
    {   int r[4];
        CHECK(AW_BarterWinCell(&w,0,0,r));
        AW_BarterWinKey(&w,K_MWHEELDOWN,r[0]+4,r[1]+4);CHECK(w.top[0]==1);
        AW_BarterWinKey(&w,K_MWHEELDOWN,r[0]+4,r[1]+4);CHECK(w.top[0]==1);   /* four rows, three in view */
        AW_BarterWinKey(&w,K_MWHEELUP,r[0]+4,r[1]+4);CHECK(w.top[0]==0);
        CHECK(AW_BarterWinCell(&w,1,0,r));
        AW_BarterWinKey(&w,K_MWHEELDOWN,r[0]+4,r[1]+4);CHECK(w.top[1]==0 && w.top[0]==0);   /* the player's: two rows */
    }
    /* ---- into the offer and out of it ---- */
    key(K_HOME);
    a=key(K_ENTER);CHECK(a.kind==AW_BW_TAKE && a.side==0 && a.index==1 && !a.click);   /* the Chitin Dagger */
    merchant[1].offered=1;AW_BarterWinRefresh(&w);
    a=key(K_ENTER);CHECK(a.kind==AW_BW_RETURN && a.side==0 && a.index==1);
    a=click("player:scrib jerky");CHECK(a.kind==AW_BW_TAKE && a.side==1 && a.index==2 && w.side==1 && w.sel[1]==3);
    a=key('o');CHECK(a.kind==AW_BW_OFFER && a.click);a=key('O');CHECK(a.kind==AW_BW_OFFER);
    a=click("button:offer");CHECK(a.kind==AW_BW_OFFER && a.click);
    a=click("button:cancel");CHECK(a.kind==AW_BW_CLOSE && a.click);
    a=key(K_ESCAPE);CHECK(a.kind==AW_BW_CLOSE && !a.click);
    /* the offer follows the merchant's offer (updateOffer), and is 0 with nothing in it (updateLabels) */
    AW_BarterWinOfferChanged(&v,-12,1);CHECK(v.balance==-12 && v.merchant_offer==-12);
    v.balance=-10;   /* the player haggled two gold off */
    AW_BarterWinOfferChanged(&v,-20,1);CHECK(v.balance==-18 && v.merchant_offer==-20);
    AW_BarterWinOfferChanged(&v,5,1);CHECK(v.balance==7);
    AW_BarterWinOfferChanged(&v,0,0);CHECK(v.balance==0 && v.merchant_offer==0);
    /* ---- the pictures: at most AW_BW_READS_PER_FRAME read in one frame, the rest in the next ones ---- */
    memset(&d,0,sizeof(d));d.item_icon=icon;
    key(K_HOME);w.top[0]=0;
    disk_reads=0;AW_BarterWinDraw(&w,&d,1.0);
    CHECK(w.reads==AW_BW_READS_PER_FRAME && disk_reads==AW_BW_READS_PER_FRAME && w.waiting==12+5-AW_BW_READS_PER_FRAME);
    for(i=0;i<8 && w.waiting;i++)AW_BarterWinDraw(&w,&d,1.0);
    CHECK(!w.waiting && disk_reads==17 && i==4);   /* 17 cells in view: 4 frames after the first */
    AW_BarterWinDraw(&w,&d,1.0);CHECK(w.reads==0 && w.waiting==0 && w.cut==0);
    /* the keys' grid reads first: a scroll of the merchant's grid reads its new row before the player's */
    w.side=AW_BW_MERCHANT;key(K_END);CHECK(w.top[0]==1);AW_BarterWinDraw(&w,&d,1.0);CHECK(w.reads>0);
    /* ---- BARTER-SELECTED-CELL-NO-ICON-75: the keys' cell and the pointer's keep their pictures, an outline round them
     * (OpenMW 0.53 itemwidget.cpp setControllerFocus: a border, the icon kept); the thin box drawn over them before
     * filled them black (aw_ui.c AW_UIThinBox), so the chosen thing showed as an empty frame ---- */
    {   int r[4];
        key(K_HOME);for(i=0;i<8;i++)AW_BarterWinDraw(&w,&d,1.0);   /* every picture in view read */
        drawn_n=0;AW_BarterWinDraw(&w,&d,1.0);
        CHECK(AW_BarterWinCell(&w,0,w.sel[0],r) && picture_kept(r[0],r[1]));   /* the keys' cell */
        CHECK(AW_BarterWinCell(&w,0,1,r) && picture_kept(r[0],r[1]));           /* a plain one beside it */
        CHECK(AW_BarterWinCell(&w,1,2,r));
        AW_BarterWinPointer(&w,r[0]+4,r[1]+4);   /* the pointer on one of the player's: its hover outline */
        drawn_n=0;AW_BarterWinDraw(&w,&d,1.0);CHECK(picture_kept(r[0],r[1]));
        merchant[w.shown[0][0]].offered=1;AW_BarterWinRefresh(&w);   /* chosen and in the offer: its green mark too */
        key(K_HOME);drawn_n=0;AW_BarterWinDraw(&w,&d,1.0);
        CHECK(AW_BarterWinCell(&w,0,0,r) && picture_kept(r[0],r[1]));
        merchant[w.shown[0][0]].offered=0;AW_BarterWinRefresh(&w);
    }
    /* ---- the status line goes with the next key ---- */
    AW_BarterWinStatus(&w,"You cannot afford this transaction.",5.0);CHECK(w.status_until==5.0);
    key(K_HOME);CHECK(w.status_until==0);
    /* ---- nothing cut with the game's words and long names; every target in the window, none on another ---- */
    strcpy(merchant[9].name,"The Lusty Argonian Maid, Volume 2 (a long one)");v.player_gold=2147483647;v.balance=-2147483647;
    AW_BarterWinStatus(&w,"I cannot afford this transaction. This line is long on purpose so that it needs two lines.",9.0);
    AW_BarterWinDraw(&w,&d,1.0);CHECK(w.cut==0);
    /* five tabs, twelve and five cells, the merchant's bar, the offer's field, Offer, Cancel, Max Sale, + and - */
    n=targets();CHECK(n==5+12+5+1+1+5);
    for(i=0;i<n;i++){
        const int *r=tg[i].rect;
        CHECK(r[0]>=6 && r[1]>=6 && r[0]+r[2]<=314 && r[1]+r[3]<=194);   /* inside the frame's edge */
        for(j=0;j<i;j++){
            const int *q=tg[j].rect;
            if(r[0]<q[0]+q[2] && q[0]<r[0]+r[2] && r[1]<q[1]+q[3] && q[1]<r[1]+r[3]){
                printf("FAIL overlap %s and %s\n",tg[i].id,tg[j].id);failures++;}
        }
        /* THE CLICK TEST IS THE TARGETS: the middle of each is that target under the pointer */
        AW_BarterWinPointer(&w,r[0]+r[2]/2,r[1]+r[3]/2);
        {   aw_bw_target_t t2[64];int m=AW_BarterWinTargets(&w,t2,64),k,hovered=0;
            for(k=0;k<m;k++)if(t2[k].hover){hovered++;CHECK(!strcmp(t2[k].id,tg[i].id));}
            CHECK(hovered==1);
        }
    }
    CHECK(target("bar:merchant") && !target("bar:player"));
    CHECK(target("item:x")==NULL && target("merchant:chitin dagger") && target("player:bread"));
    /* a scroll bar held follows the pointer */
    {   const aw_bw_target_t *b=target("bar:merchant");
        AW_BarterWinKey(&w,K_MOUSE1,b->rect[0]+2,b->rect[1]+b->rect[3]-3);CHECK(w.drag==1 && w.top[0]==1);
        AW_BarterWinDrag(&w,b->rect[0]+2,b->rect[1]+2);CHECK(w.top[0]==0);
    }
    /* ---- the offer's controls (slice 3; OpenMW tradewindow.cpp 497-576) ---- */
    fill();AW_BarterWinOpen(&w,&v);
    AW_BarterWinOfferChanged(&v,-12,1);CHECK(v.balance==-12);   /* a purchase of 12 */
    a=key('=');CHECK(a.kind==AW_BW_BALANCE && a.value==-13 && v.balance==-13);   /* + pays one more */
    a=key('-');key('-');CHECK(v.balance==-11);                                     /* - one less */
    a=key('4');CHECK(v.balance==-4 && w.typing);                                    /* typed over the shown amount */
    a=key('2');CHECK(v.balance==-42);a=key(K_BACKSPACE);CHECK(v.balance==-4);
    a=key('0');CHECK(v.balance==-40);a=key(K_BACKSPACE);key(K_BACKSPACE);CHECK(v.balance==0);
    a=key('7');CHECK(v.balance==-7);   /* typed after 0: still a purchase (the typing's sign kept) */
    AW_BarterWinOfferChanged(&v,-24,1);AW_BarterWinRefresh(&w);CHECK(!w.typing && v.balance==-19);   /* a thing more */
    a=key('3');CHECK(v.balance==-3);                                                /* the next digit types over it */
    v.balance=0;v.merchant_offer=30;w.typing=0;
    a=key('5');CHECK(v.balance==5);                                                 /* a sale's offer: positive */
    a=key('-');CHECK(v.balance==4 && !w.typing);key('-');key('-');key('-');key('-');CHECK(v.balance==0);
    key('-');CHECK(v.balance==-1);   /* below nothing: the player would pay one (OpenMW's decrease) */
    v.merchant_gold=750;a=key('m');CHECK(a.kind==AW_BW_BALANCE && v.balance==750);   /* Max Sale */
    v.balance=-0x7FFFFFFE;key('=');CHECK(v.balance==-0x7FFFFFFE);                  /* never past the bound */
    for(i=0;i<9;i++)key('9');CHECK(v.balance<0 && v.balance>=-0x7FFFFFFE);
    v.balance=-12;
    a=click("button:more");CHECK(a.kind==AW_BW_BALANCE && a.click && v.balance==-13);
    a=click("button:less");CHECK(a.click && v.balance==-12);
    a=click("button:max sale");CHECK(a.click && v.balance==750);
    a=click("field:offer");CHECK(a.kind==AW_BW_NONE);
    CHECK(target("button:max sale")->rect[0]<target("button:offer")->rect[0]);   /* Max Sale left, Offer and Cancel right */
    CHECK(target("button:offer")->rect[0]<target("button:cancel")->rect[0]);
    v.balance=-0x7FFFFFFE;w.typing=1;AW_BarterWinDraw(&w,&d,1.0);CHECK(w.cut==0);   /* the longest offer fits its box */
    /* ---- the info box (slice 2): the thing under the pointer, or after a key the keys' cell, beside it in its own
     * grid (BARTER-TABS-HIDE-PLAYER-ITEMS-75: before, over the other grid's top rows) ---- */
    {   static aw_bw_info_t plain,magic;aw_bw_text_t tx[AW_BW_TEXTS];int m,k,infos;
        memset(&plain,0,sizeof(plain));memset(&magic,0,sizeof(magic));
        strcpy(plain.caption,"Iron Dagger");
        strcpy(plain.line[0],"Type: Short Blade, One Handed");strcpy(plain.line[1],"Chop: 4 - 6");
        strcpy(plain.line[2],"Slash: 4 - 6");strcpy(plain.line[3],"Thrust: 4 - 6");strcpy(plain.line[4],"Condition: 300/300");
        strcpy(plain.line[5],"Weight: 3");strcpy(plain.line[6],"Value: 10");strcpy(plain.line[7],"Price: 12");
        plain.lines=8;for(k=0;k<plain.lines;k++)plain.icon[k]=-1;
        strcpy(magic.caption,"Fireblade, a long enchanted name that takes two rows");
        strcpy(magic.line[0],"Cast When Strikes");
        for(k=1;k<=8;k++){   /* the first wraps into a second row under its text, the others take one row each */
            if(k==1)strcpy(magic.line[k],"Fire Damage 1 to 6 pts for 5 secs on Touch, in two rows");
            else snprintf(magic.line[k],sizeof(magic.line[k]),"Fire Damage %d to %d pts on Touch",k,k+5);
            magic.left[k]=1;magic.icon[k]=(signed char)(k-1);
        }
        strcpy(magic.line[9],"Charge: 400/400");strcpy(magic.line[10],"Price: 225");magic.lines=11;
        magic.icon[0]=magic.icon[9]=magic.icon[10]=-1;
        info_plain=&plain;info_magic=&magic;
        d.info=info;d.effect_icon=effect_icon;
        fill();AW_BarterWinOpen(&w,&v);
        info_asks=0;AW_BarterWinDraw(&w,&d,1.0);
        CHECK(w.info_side==-1 && !info_asks);   /* at the open: no pointer on a thing, no key yet */
        {   const aw_bw_target_t *t=target("merchant:chitin dagger");int sx,si;
            AW_BarterWinPointer(&w,t->rect[0]+4,t->rect[1]+4);
            CHECK(AW_BarterWinInfoThing(&w,&sx,&si) && sx==0 && si==1);
            AW_BarterWinDraw(&w,&d,1.0);
            CHECK(w.info_side==0 && w.info_index==1 && asked_side==0 && asked_index==1);
            /* under its cell (the first of the top row), in the merchant's pane, as wide as its widest line ("Type:
             * Short Blade, One Handed", 29 letters of 4 pixels and the margins) */
            CHECK(box_beside() && w.info_rect[0]==4 && w.info_rect[1]==t->rect[1]+32+1 && w.info_rect[2]==29*4+10);
            CHECK(w.info_rect[1]+w.info_rect[3]<=194 && w.cut==0);
            m=AW_BarterWinTexts(&w,tx,AW_BW_TEXTS);
            for(k=infos=0;k<m;k++)if(!strcmp(tx[k].kind,"info"))infos++;
            CHECK(infos==1+8);
            infos=info_asks;AW_BarterWinDraw(&w,&d,1.0);CHECK(info_asks==infos+1);   /* the caller's cache answers again */
        }
        {   const aw_bw_target_t *t=target("player:bread");
            AW_BarterWinPointer(&w,t->rect[0]+4,t->rect[1]+4);AW_BarterWinDraw(&w,&d,1.0);
            CHECK(w.info_side==1 && w.info_index==3 && w.info_rect[0]>=160 && box_beside());   /* in the player's grid */
        }
        {   const aw_bw_target_t *t=target("tab:all");   /* the pointer off every thing: no box */
            AW_BarterWinPointer(&w,t->rect[0]+2,t->rect[1]+2);AW_BarterWinDraw(&w,&d,1.0);CHECK(w.info_side==-1);
        }
        key(K_RIGHTARROW);AW_BarterWinDraw(&w,&d,1.0);   /* a key: the keys' cell, the Fireblade (shown 1) */
        CHECK(w.info_side==0 && w.info_index==3 && asked_index==3);
        CHECK(icons_drawn==8 && w.cut==0 && w.info_rect[1]+w.info_rect[3]<=194);   /* every effect with its icon */
        /* taller than the room under its cell (159 rows: eight effects, two of the caption): the other grid's column,
         * whole, as before */
        CHECK(w.info_rect[0]>=160 && w.info_rect[1]==31);
        magic.lines=AW_BW_INFO_LINES;   /* more than the window holds: counted, never drawn past the frame */
        for(k=11;k<AW_BW_INFO_LINES;k++){strcpy(magic.line[k],"Fire Damage 1 to 2 pts on Touch");magic.left[k]=1;magic.icon[k]=0;}
        AW_BarterWinDraw(&w,&d,1.0);CHECK(w.cut>0 && w.info_rect[1]+w.info_rect[3]<=194);
    }
    /* ---- BARTER-TABS-HIDE-PLAYER-ITEMS-75: ONE rule for both grids, OpenMW 0.53 sortfilteritemmodel.cpp filterAccepts
     * (Weapon the weapons; Apparel armour and clothing; Magic potions, ingredients and anything enchanted; Misc books,
     * notes and scrolls among them, apparatus, lights, picks, probes, repair tools and the rest), and every thing a tab
     * keeps on the grid the keys are not in stays in view while the info box describes the keys' thing. On v0.0.75-dev9
     * the box lay over the other grid's top rows, so the player's things of a tab, all in that row, looked missing:
     * his ring under Magic, his notes under Misc, his clothes under Apparel ---- */
    {   static aw_bw_item_t kinds[2][8];
        static const int tab_all[8]={5,7,0,3,4,1,2,6},tab_weapons[1]={5},tab_apparel[2]={7,0},tab_magic[4]={0,3,4,2},
                         tab_misc[3]={1,2,6};
        static const int *const want[AW_BW_TABS]={tab_all,tab_weapons,tab_apparel,tab_magic,tab_misc};
        static const int wants[AW_BW_TABS]={8,1,2,4,3};
        int s,t,k,r[4],seen;
        for(s=0;s<2;s++){
            item(&kinds[s][0],"ring_keley","Engraved Ring of Healing",AW_BW_KIND_CLOTHING,1,60,1);
            item(&kinds[s][1],"bk_a1_1_directionscaiuscosades","Directions to Caius Cosades",AW_BW_KIND_BOOK,0,0,1);
            item(&kinds[s][2],"sc_vigor","Scroll of Vigor",AW_BW_KIND_BOOK,1,40,2);
            item(&kinds[s][3],"p_restore_health_s","Potion of Restore Health",AW_BW_KIND_POTION,0,20,1);
            item(&kinds[s][4],"ingred_scrib_jerky_01","Scrib Jerky",AW_BW_KIND_INGREDIENT,0,1,3);
            item(&kinds[s][5],"chargen dagger","Iron Dagger",AW_BW_KIND_WEAPON,0,10,1);
            item(&kinds[s][6],"pick_apprentice_01","Apprentice's Lockpick",AW_BW_KIND_LOCKPICK,0,10,1);
            item(&kinds[s][7],"iron_cuirass","Iron Cuirass",AW_BW_KIND_ARMOR,0,90,1);
        }
        v.item[0]=kinds[0];v.count[0]=8;v.item[1]=kinds[1];v.count[1]=8;AW_BarterWinOpen(&w,&v);
        for(t=0;t<AW_BW_TABS;t++){
            if(t)key(K_TAB);
            CHECK(w.tab==t && shown_is(0,want[t],wants[t]) && shown_is(1,want[t],wants[t]));   /* both grids alike */
            for(s=0;s<2;s++){   /* the keys in grid S, the box of its first thing; the other grid's things in view */
                if(s){key(K_RIGHTARROW);key(K_RIGHTARROW);key(K_RIGHTARROW);key(K_RIGHTARROW);}
                else key(K_HOME);
                CHECK(w.side==s);
                AW_BarterWinDraw(&w,&d,1.0);
                CHECK(w.info_side==s && box_beside());
                for(k=seen=0;k<w.shown_count[1-s];k++)
                    if(AW_BarterWinCell(&w,1-s,k,r) && !overlaps(r,w.info_rect))seen++;
                if(seen!=wants[t])printf("tab %d grid %d: %d of %d in view\n",t,1-s,seen,wants[t]);
                CHECK(seen==wants[t]);
            }
            for(k=0;k<8 && w.side==1;k++)key(K_LEFTARROW);   /* back to the merchant's grid */
            CHECK(w.side==0);
        }
    }
    /* ---- BARTER-SELL-PAGE-HIDES-WORN-KIND-75: the player's worn copies, a cell of their own, first in his grid
     * (sortfilteritemmodel.cpp Compare: Type_Equipped before the others), drawn with the inventory's worn picture; taken
     * off as offered, the plain picture in the same place (the keys' and a script's cell does not move) ---- */
    {   static aw_bw_item_t worn_mine[3];static const int order[3]={1,2,0};int before_draw;
        item(&worn_mine[0],"iron dagger","Iron Dagger",AW_BW_KIND_WEAPON,0,10,2);
        item(&worn_mine[1],"iron dagger","Iron Dagger",AW_BW_KIND_WEAPON,0,7,1);worn_mine[1].worn=1;
        item(&worn_mine[2],"misc_com_bucket_01","Ashes Bucket",AW_BW_KIND_MISC,0,1,1);worn_mine[2].worn=1;
        v.item[1]=worn_mine;v.count[1]=3;AW_BarterWinOpen(&w,&v);
        CHECK(shown_is(1,order,3));
        before_draw=worn_drawn;AW_BarterWinDraw(&w,&d,1.0);CHECK(worn_drawn==before_draw+2);
        worn_mine[1].worn=-1;worn_mine[1].offered=1;AW_BarterWinRefresh(&w);
        CHECK(shown_is(1,order,3));
        before_draw=worn_drawn;AW_BarterWinDraw(&w,&d,1.0);CHECK(worn_drawn==before_draw+1);
    }
    /* ---- BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: what a merchant's Barter flags buy, kind by kind (OpenMW 0.53
     * Class::canSell of each mwclass): weapons, armour, clothing and books by their own flag or, enchanted, by Magic
     * Items; potions, ingredients, apparatus, lights, lockpicks, probes and repair tools by their own flag only; misc by
     * Misc, never a key or gold. Before, one rule lumped every misc kind under any of six flags, so a merchant who buys
     * lockpicks only showed and bought apparatus, lights and keys too ---- */
    {   static const struct {int kind;unsigned long own;int magic;} rule[]={
            {AW_BW_KIND_WEAPON,AW_BW_BUYS_WEAPON,1},{AW_BW_KIND_ARMOR,AW_BW_BUYS_ARMOR,1},
            {AW_BW_KIND_CLOTHING,AW_BW_BUYS_CLOTHING,1},{AW_BW_KIND_BOOK,AW_BW_BUYS_BOOKS,1},
            {AW_BW_KIND_POTION,AW_BW_BUYS_POTIONS,0},{AW_BW_KIND_INGREDIENT,AW_BW_BUYS_INGREDIENTS,0},
            {AW_BW_KIND_APPARATUS,AW_BW_BUYS_APPARATUS,0},{AW_BW_KIND_LIGHT,AW_BW_BUYS_LIGHTS,0},
            {AW_BW_KIND_LOCKPICK,AW_BW_BUYS_PICKS,0},{AW_BW_KIND_PROBE,AW_BW_BUYS_PROBES,0},
            {AW_BW_KIND_REPAIR,AW_BW_BUYS_REPAIR,0},{AW_BW_KIND_MISC,AW_BW_BUYS_MISC,0}};
        const unsigned long every=0x37FFUL;   /* every flag the record has (bits 0-10, Magic Items, Potions) */
        int r2,e;
        CHECK((int)(sizeof(rule)/sizeof(rule[0]))==AW_BW_KINDS);
        for(r2=0;r2<AW_BW_KINDS;r2++)for(e=0;e<2;e++){
            const int kind=rule[r2].kind;
            CHECK(AW_BarterWinBuys(rule[r2].own,kind,e,0));                                  /* its own flag */
            CHECK(!AW_BarterWinBuys(every&~rule[r2].own&~AW_BW_BUYS_MAGIC_ITEMS,kind,e,0));  /* every other, no */
            CHECK(AW_BarterWinBuys(AW_BW_BUYS_MAGIC_ITEMS,kind,e,0)==(rule[r2].magic && e));   /* Magic Items */
            CHECK(!AW_BarterWinBuys(0,kind,e,0));
        }
        CHECK(!AW_BarterWinBuys(every,AW_BW_KIND_MISC,0,1));   /* a key, gold: never, whatever the flags */
        CHECK(!AW_BarterWinBuys(every,AW_BW_KINDS,0,0));
    }
    /* ---- the player's things the merchant does not take are cells of his grid (OpenMW 0.53 inventorywindow.cpp 173:
     * the trade model without a merchant, so nothing of his is left out), sorted and filtered as any other; Enter or a
     * click on one gives AW_BW_REFUSE with the reason (the caller's Down sound and line, sBarterDialog9 or
     * sBarterDialog4) before any count, nothing into the offer; his other things go in as before ---- */
    {   static aw_bw_item_t mine2[5];static const int order[5]={0,2,4,3,1},misc_tab[3]={4,3,1};int place[5],k;
        item(&mine2[0],"bound_dagger","Bound Dagger",AW_BW_KIND_WEAPON,1,1,1);mine2[0].refused=AW_BW_REFUSE_SUMMONED;
        item(&mine2[1],"gold_001","Gold",AW_BW_KIND_MISC,0,1,87);mine2[1].refused=AW_BW_REFUSE_NOT_BOUGHT;
        item(&mine2[2],"iron dagger","Iron Dagger",AW_BW_KIND_WEAPON,0,10,1);
        item(&mine2[3],"key_arrilles_shop","Arrille's Key",AW_BW_KIND_MISC,0,0,1);mine2[3].refused=AW_BW_REFUSE_NOT_BOUGHT;
        item(&mine2[4],"apparatus_a_mortar_01","Apprentice's Mortar and Pestle",AW_BW_KIND_APPARATUS,0,20,1);
        mine2[4].refused=AW_BW_REFUSE_NOT_BOUGHT;
        fill();v.item[1]=mine2;v.count[1]=5;AW_BarterWinOpen(&w,&v);
        CHECK(shown_is(1,order,5));   /* all five, in the kinds' order: the weapons, apparatus, then Misc by name */
        for(k=0;k<5;k++)place[w.shown[1][k]]=k;
        w.side=AW_BW_PLAYER;
        w.sel[1]=place[1];a=key(K_ENTER);   /* the gold: refused, not bought, no count box though it is 87 */
        CHECK(a.kind==AW_BW_REFUSE && a.side==AW_BW_PLAYER && a.index==1 && a.value==AW_BW_REFUSE_NOT_BOUGHT && !a.click);
        a=click("player:bound dagger");   /* summoned, by a click */
        CHECK(a.kind==AW_BW_REFUSE && a.index==0 && a.value==AW_BW_REFUSE_SUMMONED);
        a=click("player:arrille's key");CHECK(a.kind==AW_BW_REFUSE && a.index==3 && a.value==AW_BW_REFUSE_NOT_BOUGHT);
        a=click("player:iron dagger");CHECK(a.kind==AW_BW_TAKE && a.index==2);   /* the rest as before */
        for(k=0;k<5;k++)CHECK(mine2[k].offered==0);
        a=click("merchant:chitin dagger");CHECK(a.kind==AW_BW_TAKE && a.side==AW_BW_MERCHANT);   /* his side never refused */
        key(K_TAB);key(K_TAB);key(K_TAB);key(K_TAB);CHECK(w.tab==AW_BW_MISC && shown_is(1,misc_tab,3));
    }
    if(failures){printf("aga_barterwin_test: %d failure(s)\n",failures);return 1;}
    printf("aga_barterwin_test: ok\n");
    return 0;
}
